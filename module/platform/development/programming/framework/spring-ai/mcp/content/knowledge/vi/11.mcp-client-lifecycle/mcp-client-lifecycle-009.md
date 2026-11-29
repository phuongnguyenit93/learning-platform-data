# Cấu hình thời gian chờ và hành vi khi server chưa sẵn sàng

> **Chương:** Xây dựng MCP Client và quản lý vòng đời  
> **Module:** SPRING_AI_MCP  
> **Bối cảnh:** Spring AI kết nối ứng dụng AI với MCP Server để truy cập công cụ, tài nguyên và prompt, có thể đưa tool callbacks vào `ChatClient`. Khi server khởi động chậm, mất kết nối hoặc chưa sẵn sàng nhận yêu cầu, việc chọn **timeout** và **chính sách suy giảm chức năng** quyết định ứng dụng sẽ khởi động thất bại, chờ quá lâu hay tiếp tục hoạt động an toàn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả vòng đời MCP Client từ cấu hình kết nối đến khởi tạo/khám phá khả năng, thực thi lời gọi, mất kết nối và đóng tài nguyên.
2. Phân biệt **connect timeout**, **MCP request timeout**, **giới hạn tổng lời gọi**, **timeout của proxy** và **timeout của yêu cầu `ChatClient`**.
3. Cấu hình `spring.ai.mcp.client.request-timeout`, `initialized` và các transport STDIO, Streamable HTTP theo đúng phiên bản Spring AI.
4. Hiểu sự khác nhau giữa client MCP **legacy** và HTTP **modern**, đặc biệt hành vi khi server chưa sẵn sàng tại thời điểm ứng dụng khởi động.
5. Thiết kế lựa chọn **fail-fast** cho dịch vụ bắt buộc hoặc **degrade gracefully** khi MCP Server là dependency tùy chọn.
6. Triển khai retry/backoff có giới hạn, tránh tự động gọi trùng những tool có tác dụng phụ.
7. Kiểm tra readiness, metrics và những trường hợp lỗi thực tế bằng MCP Client/`ChatClient`.

## 1. Tại sao thời gian chờ ảnh hưởng đến vòng đời MCP Client?

Xét một ứng dụng hỗ trợ khách hàng dùng `ChatClient` và hai MCP Server:

- `orders`: cung cấp tool `get_order_status`, cần thiết cho chức năng tra cứu đơn.
- `knowledge`: cung cấp resources và prompts để hỗ trợ giải đáp, có thể tạm thời không hoạt động.

Vào thời điểm ứng dụng Spring Boot khởi chạy, server `orders` có thể vẫn đang kết nối database, còn `knowledge` đang deploy một phiên bản mới. Nếu MCP Client cố gắng khởi tạo hai kết nối ngay lập tức, một server chưa sẵn sàng có thể làm chậm hoặc phá vỡ quá trình khởi động ứng dụng.

Ngược lại, nếu cấu hình bỏ qua khởi tạo hoặc nới mọi timeout thành rất dài, ứng dụng có thể đã mở cổng HTTP nhưng các lời gọi `ChatClient` treo lâu và không cho người dùng biết chức năng nào đang gặp sự cố.

**Hai câu hỏi thiết kế quan trọng:**

1. **Lúc startup:** MCP Server có phải dependency **bắt buộc** để ứng dụng được xem là sẵn sàng phục vụ không?
2. **Lúc runtime:** Nếu server mất kết nối sau khi đã hoạt động, client phải thử lại, từ chối yêu cầu, hay bỏ qua những tool không còn khả dụng?

Cấu hình tốt trả lời cả hai câu hỏi. Một giá trị `request-timeout` đơn lẻ không giải quyết được toàn bộ vòng đời.

## 2. Các trạng thái của một kết nối MCP

Có thể hình dung vòng đời một kết nối như sau:

~~~mermaid
stateDiagram-v2
    [*] --> Configured
    Configured --> Connecting: Bắt đầu liên hệ/khởi tạo
    Connecting --> Ready: Protocol hợp lệ, discovery thành công
    Connecting --> Unavailable: Lỗi mạng hoặc timeout
    Ready --> Unavailable: Server mất kết nối/response thất bại
    Unavailable --> Recovering: Theo retry/recovery policy
    Recovering --> Ready: Kiểm tra thành công
    Recovering --> Unavailable: Vẫn thất bại
    Ready --> Closed: Ứng dụng đóng
    Unavailable --> Closed: Ứng dụng đóng
    Closed --> [*]
~~~

Đây là **mô hình logic ứng dụng** để thiết kế và giám sát, không phải enum trạng thái tiêu chuẩn mà mọi Spring AI MCP SDK đều công bố.

| Trạng thái logic | Điều đang xảy ra | Hành động ứng dụng |
| --- | --- | --- |
| `Configured` | Có khai báo transport, endpoint hoặc command nhưng chưa kiểm chứng | Chưa quảng bá “MCP sẵn sàng” |
| `Connecting` | Đang mở kết nối và/hoặc thực hiện handshake/discovery | Áp dụng timeout có giới hạn |
| `Ready` | Có thể gửi request theo phiên bản MCP và capability đã xác định | Cho phép sử dụng những tính năng thật sự hỗ trợ |
| `Unavailable` | Không thể liên hệ, request timeout hoặc transport đã đóng | Báo trạng thái chính xác, áp dụng fallback theo chính sách |
| `Recovering` | Đang reconnect, khám phá lại hoặc thử theo lịch | Dùng backoff, giới hạn tần suất và quan sát tiến độ |
| `Closed` | Tài nguyên client và transport được giải phóng | Không tiếp tục phát request qua kết nối đó |

Cần phân biệt **trạng thái của kết nối** với **trạng thái của một tool**. Kết nối có thể hoạt động bình thường nhưng tool `get_order_status` trả lỗi nghiệp vụ `ORDER_NOT_FOUND`. Ngược lại, server có thể truy cập được nhưng không công bố tool mà client yêu cầu.

## 3. Hai nhánh phiên bản: MCP legacy và HTTP modern

Spring AI tích hợp MCP ở nhiều phiên bản. Trước khi chọn timeout hoặc chiến lược khởi động, hãy xác định **phiên bản giao thức** và **phiên bản thư viện**.

### 3.1. MCP legacy

Với những kết nối legacy (ví dụ STDIO hoặc Streamable HTTP theo protocol legacy):

1. Client tạo transport, kết nối tới server hoặc khởi chạy process con.
2. Client thực hiện `initialize` để thương lượng protocol version và capabilities nếu kết nối được cấu hình khởi tạo.
3. Client hoàn tất thủ tục khởi tạo theo hợp đồng (thường gồm `notifications/initialized`).
4. Client có thể gọi `tools/list`, `resources/list`, `prompts/list` và những request đã hỗ trợ.
5. Khi ứng dụng đóng, các tài nguyên transport/client được dọn.

Theo tài liệu Spring AI MCP Client Boot Starter, thuộc tính:

~~~yaml
spring:
  ai:
    mcp:
      client:
        initialized: true
~~~

cho phép **tự khởi tạo các legacy client khi tạo**; trong những dòng được tài liệu mô tả, đây là giá trị mặc định.

**Lưu ý rất quan trọng:** `initialized: false` chỉ thay đổi việc khởi tạo tự động. Nó **không tự động bổ sung retry**, không bảo đảm ứng dụng khởi động thành công trong mọi tình huống, và cũng không làm client trở thành một kết nối MCP đã sẵn sàng. Nếu vô hiệu hóa tự khởi tạo, ứng dụng phải có cách chủ động hoàn tất vòng đời trước khi gọi tool.

### 3.2. Streamable HTTP theo MCP modern

Trong Spring AI có hỗ trợ MCP protocol revision **2026-07-28 ("modern")**, một kết nối HTTP được đánh dấu:

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            tickets:
              url: http://localhost:8080
              protocol: MODERN
~~~

Đối với modern:

- Giao thức **stateless** và **không có handshake `initialize`** như legacy.
- Tạo client **không cần liên hệ server ngay lúc startup**.
- `spring.ai.mcp.client.initialized` **không áp dụng** cho kết nối modern.
- Mặc định không gửi request đến modern server lúc startup khi `listen=false`.
- Các tool của kết nối được khám phá khi request cần lấy danh sách tool; một server chưa sẵn sàng có thể khiến tool của riêng kết nối đó tạm thời không được đưa vào danh sách, theo cơ chế được SDK hỗ trợ.
- Có các thuộc tính modern dành riêng cho timeout tổng lời gọi và khoảng tạm ngừng hỏi lại server không truy cập được.

**Đừng áp dụng quy trình `initialize` của legacy cho modern** chỉ vì cả hai cùng dùng Streamable HTTP. Transport HTTP và phiên bản giao thức MCP là hai trục khác nhau. Ngược lại, trong dòng Spring AI này, các cấu hình `spring.ai.mcp.client.stdio.connections` vẫn tạo kết nối **legacy**; modern STDIO cần cách cung cấp transport khác qua API SDK.

### 3.3. Ma trận so sánh

| Tiêu chí | Legacy client | Modern HTTP client |
| --- | --- | --- |
| Khởi tạo giao thức | `initialize` và vòng đời legacy | Không có handshake `initialize` |
| `spring.ai.mcp.client.initialized` | Có tác dụng theo phiên bản hỗ trợ | Không áp dụng |
| Liên hệ server lúc tạo client | Có thể xảy ra do khởi tạo tự động | Không theo mặc định; ngoại lệ khi dùng listen stream |
| Khám phá tool | Gắn với client/session legacy | Có thể thực hiện theo mỗi lần cần resolve tools, tùy cache |
| Timeout cho một exchange | `spring.ai.mcp.client.request-timeout` | Dùng cùng thuộc tính |
| Giới hạn toàn bộ lời gọi | Phải thiết kế/kiểm tra theo SDK và ứng dụng | Có `spring.ai.mcp.client.modern.call-timeout` ở dòng được hỗ trợ |
| Phục hồi khi không liên hệ server | Không suy rằng tự có retry/reconnect cho mọi lỗi | Có `modern.unreachable-cool-down` cho cơ chế discovery cụ thể |
| Identity | Client legacy thường được chia sẻ | Có `PER_REQUEST`, `SHARED`, `CUSTOM` scope |
| Đóng tài nguyên | Đóng client/transport khi shutdown | Đóng client/transport/listen stream theo mô hình SDK |

**Cả hai nhánh** vẫn phải kiểm tra quyền truy cập, giới hạn timeout, kết quả tool và hành vi khi connection bị mất giữa lời gọi.

## 4. Phân biệt các timeout theo tầng

Tên các timeout có thể giống nhau nhưng đo những việc khác nhau.

| Giới hạn | Khi bắt đầu đếm | Kết thúc khi nào? | Nếu vượt thì sao? |
| --- | --- | --- | --- |
| **DNS/connect timeout** | Khi kết nối tới địa chỉ server | Thiết lập được kết nối mạng | Không tới được backend |
| **Protocol initialization timeout** | Khi client cần `initialize` legacy | Nhận và xử lý response khởi tạo | Client không ở trạng thái ready |
| **MCP request timeout** | Khi gửi một exchange MCP | Nhận response tương ứng | Request lỗi hoặc timeout |
| **Total call timeout** | Khi bắt đầu toàn bộ một tool call | Hoàn tất mọi exchange/wait của lời gọi | Hủy hoặc báo hết thời gian theo SDK |
| **Proxy read/idle timeout** | Khi reverse proxy chờ dữ liệu | Có dữ liệu/response trong khoảng cho phép | Proxy có thể đóng stream HTTP/SSE |
| **Model timeout** | Khi gọi LLM qua `ChatClient` | Model phản hồi hoặc streaming kết thúc | Cuộc gọi model bị timeout |
| **Application SLA deadline** | Khi HTTP/API request đi vào ứng dụng | Ứng dụng trả kết quả | Người dùng nhận timeout toàn hành trình |

Tăng `spring.ai.mcp.client.request-timeout` **không tự tăng** connect timeout của transport, timeout reverse proxy, hay timeout của model provider. Một API endpoint chỉ chờ 30 giây vẫn có thể cắt response dù một MCP tool được phép xử lý 2 phút.

### 4.1. `request-timeout` của Spring AI MCP Client

Ở các dòng Spring AI MCP Client Boot Starter có thuộc tính này:

~~~yaml
spring:
  ai:
    mcp:
      client:
        request-timeout: 25s
~~~

`25s` là **giá trị minh họa**, không phải khuyến nghị mặc định. Tài liệu Spring AI công bố mặc định `20s` cho `spring.ai.mcp.client.request-timeout`; nó điều khiển thời gian chờ một MCP request/exchange theo API phiên bản sử dụng.

Điều này ảnh hưởng đến các thao tác như khởi tạo/gọi công cụ/đọc resource khi chúng đi qua request tương ứng. Tuy nhiên, **không xem nó là giới hạn tổng thời lượng của mọi hoạt động đa bước**. Khi có nhiều exchange hoặc chờ tương tác, cần kiểm tra thêm chính sách thời gian của SDK và ứng dụng.

### 4.2. Connect timeout khác request timeout

Với **modern HTTP** trên MCP Java SDK dùng JDK HTTP transport, tài liệu Spring AI nêu connect timeout mặc định phía transport là khoảng **10 giây** và không có property Spring Boot tương đương trực tiếp.

Trong phiên bản Spring AI hỗ trợ loại builder này, ví dụ:

~~~java
import java.time.Duration;
import org.springframework.context.annotation.Bean;

// Thêm import McpClientCustomizer và HttpClientMcpTransport
// từ đúng phiên bản Spring AI/MCP Java SDK đang chạy.
@Bean
McpClientCustomizer<HttpClientMcpTransport.Builder>
connectTimeoutCustomizer() {
    return (connectionName, builder) ->
            builder.connectTimeout(Duration.ofSeconds(3));
}
~~~

Đây là **đoạn cấu hình theo API hiện đại được tài liệu Spring AI mô tả**, nhưng import package phải được đối chiếu với dependency đang dùng. Nó điều chỉnh **connect timeout**, không thay thế `request-timeout` và không tự bật retry. Nếu server không trả lời kết nối TCP, connect timeout quyết định thời gian chờ; nếu server kết nối được nhưng không phản hồi method MCP, request timeout mới là điều kiện liên quan.

Không giả định `McpClientCustomizer<HttpClientMcpTransport.Builder>` có trong mọi dòng Spring AI legacy/WebFlux; các loại transport và API customizer cần được xác minh riêng.

### 4.3. Timeout của cả cuộc gọi ở modern

Trong Spring AI modern có thuộc tính:

~~~yaml
spring:
  ai:
    mcp:
      client:
        modern:
          call-timeout: 90s
~~~

`modern.call-timeout` giới hạn **toàn bộ lời gọi**, gồm các exchange và thời gian chờ input mà giao thức yêu cầu. Khác với `request-timeout` chỉ giới hạn **một exchange**.

Ví dụ một tool có nhiều vòng hỏi thêm thông tin hoặc tương tác khác: `request-timeout: 20s` và `modern.call-timeout: 90s` có thể giới hạn lần lượt mỗi exchange và toàn bộ cuộc gọi. Nếu một exchange cần 35 giây nhưng không có phản hồi trung gian theo cách SDK chờ, nó vẫn có thể hết hạn tại 20 giây dù call-timeout là 90 giây.

Khi dùng legacy client hoặc một phiên bản Spring AI chưa hỗ trợ `modern.call-timeout`, đừng thêm thuộc tính này rồi cho rằng nó có tác dụng. Phải kiểm tra đường API thực tế và deadline của chính ứng dụng.

## 5. Cấu hình MCP Client legacy: khởi tạo có kiểm soát

Ví dụ Spring Boot dùng MCP Client legacy qua STDIO và Streamable HTTP:

~~~yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        name: customer-support
        type: SYNC
        initialized: true
        request-timeout: 20s
        toolcallback:
          enabled: true
        stdio:
          connections:
            knowledge:
              command: java
              args:
                - -jar
                - /opt/mcp/knowledge-server.jar
        streamable-http:
          connections:
            orders:
              url: http://localhost:8080
              endpoint: /mcp
~~~

**Giả định:** server `knowledge` tồn tại tại đường dẫn nêu trên và `orders` sử dụng giao thức legacy tương thích. Ví dụ là cấu hình để đọc hiểu, không phải một hệ thống hoàn chỉnh có thể chạy khi chưa có MCP Server thật.

| Thuộc tính | Vai trò |
| --- | --- |
| `client.enabled` | Bật/tắt chức năng MCP Client starter |
| `client.type` | Chọn SYNC hoặc ASYNC tùy cơ chế của dòng thư viện |
| `client.initialized` | Quyết định có khởi tạo tự động legacy client khi tạo |
| `client.request-timeout` | Giới hạn thời gian chờ request MCP |
| `client.toolcallback.enabled` | Công bố MCP tools qua cơ chế tool callback Spring AI nếu được bật |
| `stdio.connections.knowledge` | Chạy một MCP Server dưới dạng tiến trình con |
| `streamable-http.connections.orders` | Khai báo kết nối HTTP tới MCP Server |
| `endpoint` | Đường dẫn MCP của server phía HTTP |

### 5.1. Nếu STDIO Server mất nhiều thời gian khởi động

Với STDIO, client có thể spawn `java -jar knowledge-server.jar` rồi thực hiện khởi tạo. Những nguồn chậm phổ biến:

- JVM/Spring Boot khởi động chậm hoặc đang tải dependency.
- Server dùng database hoặc external API mà lúc startup chưa sẵn sàng.
- Command/working directory/sandbox không đúng, dẫn đến process chết ngay.
- Trên Windows, một command như `npx` là tập tin `.cmd` nhưng không được gọi qua `cmd.exe /c` khi ProcessBuilder yêu cầu.
- Server in banner/log ra stdout làm nhiễu JSON-RPC của STDIO.
- Thiếu quyền chạy chương trình hoặc biến môi trường cần thiết.

**Cách chẩn đoán:** thu log của process con qua stderr, bảo đảm stdout chỉ có JSON-RPC; kiểm tra exit code, thời điểm process bắt đầu, thời điểm server trả `initialize` và timeout thực tế. Nếu server không thể khởi động, nới timeout không giải quyết lỗi đường dẫn hoặc dependency.

### 5.2. Nếu muốn trì hoãn khởi tạo legacy

Bạn có thể thấy cấu hình:

~~~yaml
spring:
  ai:
    mcp:
      client:
        initialized: false
~~~

Đây **không phải công tắc “tự reconnect khi server online”**. Nó chỉ ngăn việc tự khởi tạo client khi tạo trong các dòng hỗ trợ. Ứng dụng phải chủ động thực hiện khởi tạo và quản lý lỗi/khả năng sẵn sàng trước khi dùng các chức năng MCP tương ứng.

Với hệ thống cần tùy chọn dependency, một thiết kế rõ ràng là tách phần MCP Client/ToolCallbackProvider ra khỏi đường xử lý bắt buộc lúc startup, thêm dịch vụ quản lý availability, chủ động kết nối theo chính sách và chỉ công bố tool khi thực sự sẵn sàng. Cách đăng ký bean hoặc tùy biến bootstrap cụ thể phụ thuộc SDK/phiên bản; **đừng tự giả định auto-configuration có tất cả hành vi fallback này**.

## 6. Cấu hình modern HTTP: không phụ thuộc server lúc startup

Ví dụ cho Spring AI có hỗ trợ MCP 2026-07-28 modern:

~~~yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 20s
        modern:
          call-timeout: 90s
          unreachable-cool-down: 30s
        streamable-http:
          connections:
            tickets:
              url: http://localhost:8080
              endpoint: /mcp
              protocol: MODERN
              client-scope: PER_REQUEST
              listen: false
~~~

Các điểm cần hiểu:

- `protocol: MODERN` phải tương thích với **MCP Server modern**. Nếu server chỉ nói legacy, connection không tự thương lượng một phiên bản khác theo kiểu `initialize` cũ.
- `PER_REQUEST` tạo client riêng theo lượt resolve tool; phù hợp để gắn danh tính cho từng lời gọi ứng dụng.
- `listen: false` không mở kênh theo dõi thay đổi lúc startup.
- `unreachable-cool-down: 30s` giúp tránh hỏi đi hỏi lại server không liên hệ được khi khám phá tool.
- `request-timeout` và `call-timeout` áp dụng cho **hai phạm vi thời gian khác nhau**.

**Quan trọng:** đây là chức năng dành cho **modern connections** có trong dòng thư viện hỗ trợ; các bản Spring AI cũ không có đủ thuộc tính `protocol`, `client-scope`, `modern.call-timeout` hoặc `unreachable-cool-down`.

### 6.1. Server chưa sẵn sàng: kết nối modern xử lý thế nào?

Theo tài liệu Spring AI modern:

1. Ứng dụng có thể khởi động mà **chưa liên hệ** server modern.
2. Khi `ChatClient` cần danh sách tools, client cố liên hệ server.
3. Nếu gặp lỗi kết nối, timeout, mất response, HTTP `5xx`, `408` hoặc `429`, server được đánh dấu tạm thời không thể liên hệ trong cơ chế khám phá; tools của nó có thể **tạm bị bỏ khỏi danh sách** trong khoảng `unreachable-cool-down`.
4. Tools từ những connection modern khác vẫn có thể được sử dụng.
5. Khi hết cool-down, client có thể thử lấy danh sách lại trong lần yêu cầu sau.

Trái lại, HTTP `401`, `403` hoặc `404` không được mặc định coi là cùng nhóm “server tạm không đến được” của cơ chế này: lỗi được chuyển cho caller để ứng dụng xử lý thông tin đăng nhập hoặc sửa cấu hình/đường dẫn. **Không nên nuốt lỗi xác thực thành “server đang offline”.**

`unreachable-cool-down` không phải retry policy chung cho mọi loại tool call. Khi một tool thực sự đang được gọi và gặp lỗi, chính sách retry và idempotency của ứng dụng vẫn cần xử lý phù hợp.

### 6.2. Bật listen khi cần tool list changes

Có thể cấu hình:

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            tickets:
              url: http://localhost:8080
              protocol: MODERN
              listen: true
~~~

Ở nhánh modern này, `listen=true` mở một stream nhận thông báo tool-list thay đổi sau startup. Nếu không kết nối được, việc mở stream **không làm startup thất bại**; client thử lại với độ giãn cách tăng dần có giới hạn.

Tuy nhiên, listen stream **không thay thế thao tác khám phá tool**, và server có thể không hỗ trợ stream đó. Cũng cần xem reverse proxy/SSE buffering, idle timeout và nguồn danh tính của kết nối listen: stream có thể được mở ngoài lời gọi người dùng, nên không tự có principal của request hiện tại.

Nếu không sử dụng danh sách tool được cache hoặc server không phát thay đổi, không nên bật listen một cách máy móc chỉ để “chữa server chưa sẵn sàng”.

### 6.3. Đường dẫn endpoint modern khác legacy

Tài liệu Spring AI modern mô tả `endpoint` được **nối vào `url`**; do đó:

~~~yaml
url: http://localhost:8080
endpoint: /mcp
~~~

trỏ đến `http://localhost:8080/mcp`.

Nếu nhầm đặt:

~~~yaml
url: http://localhost:8080/mcp
endpoint: /mcp
protocol: MODERN
~~~

client có thể gọi nhầm `/mcp/mcp`. Lỗi `404` từ cấu hình sai này **không phải chứng cứ server chưa sẵn sàng**, và tăng timeout sẽ không giải quyết được. Với legacy HTTP, cách resolve URL có thể khác; phải kiểm tra theo đúng transport đang dùng.

## 7. Chọn fail-fast hay graceful degradation

Không có một chính sách đúng cho mọi MCP Server. Hãy phân loại dependency theo tác động kinh doanh.

### 7.1. Dependency bắt buộc: fail-fast hoặc readiness không đạt

Ví dụ dịch vụ xử lý lệnh tài chính không được hoạt động nếu một MCP Server bắt buộc dùng để xác nhận trạng thái giao dịch không thể liên hệ.

**Chính sách hợp lý:**

- Nếu không thể xác minh dependency bắt buộc, từ chối những request cần nó.
- Có thể cho ứng dụng Boot tiếp tục chạy để trả health/diagnostics, nhưng readiness của tính năng hoặc instance phải phản ánh rằng nó chưa thể phục vụ đầy đủ.
- Nếu kiến trúc đòi startup thất bại hoàn toàn, kiểm tra availability trong giai đoạn startup có kiểm soát và fail theo chính sách rõ ràng.
- Không quảng bá “ready” chỉ vì cổng HTTP đã mở.

Cần phân biệt **liveness** và **readiness**. Một ứng dụng có thể còn sống, xử lý health endpoint bình thường, nhưng chưa đủ điều kiện phục vụ chức năng phụ thuộc MCP Server.

### 7.2. Dependency tùy chọn: hoạt động suy giảm có thông báo

Ví dụ server tài liệu kiến thức tạm tắt, nhưng ứng dụng vẫn có thể trả câu trả lời chung không dựa trên tài liệu nội bộ.

**Chính sách hợp lý:**

- Giữ các chức năng độc lập hoạt động.
- Ẩn hoặc vô hiệu các tool/resource MCP chưa sẵn sàng khỏi luồng gọi model nếu cơ chế client cho phép.
- Thông báo cho người dùng rằng một nguồn dữ liệu chưa khả dụng, **không suy diễn** kết quả tra cứu.
- Đừng tự tạo “kết quả thành công giả” cho tool `get_order_status` khi không liên hệ được.
- Khi server hoạt động lại, làm mới danh sách tool/resource và quay về chế độ đầy đủ.

~~~mermaid
flowchart TD
    A["Nhận yêu cầu người dùng"] --> B{"Chức năng này cần MCP Server?"}
    B -- "Không" --> C["Xử lý bình thường"]
    B -- "Có" --> D{"Dependency đã sẵn sàng?"}
    D -- "Có" --> E["Gọi tool/resource qua MCP Client"]
    D -- "Không" --> F{"Dependency bắt buộc?"}
    F -- "Có" --> G["Trả unavailable / yêu cầu thử lại sau"]
    F -- "Không" --> H["Chỉ dùng chức năng độc lập<br/>và nói rõ giới hạn"]
    E --> I["Trả kết quả đã xác minh"]
~~~

**Nguyên tắc:** graceful degradation không đồng nghĩa “bỏ qua mọi lỗi”. Nó phải bảo toàn quyền truy cập, tính chính xác và tính minh bạch về nguồn dữ liệu không có sẵn.

### 7.3. Health check không nên vô tình gây tác dụng phụ

Để xác định MCP Server đã sẵn sàng, có thể dùng một kiểm tra nhẹ phù hợp với capability/transport của server, chẳng hạn thao tác discover/list hoặc `ping` **nếu server thực sự hỗ trợ**, với timeout ngắn.

Không dùng `tools/call` ghi dữ liệu để làm health check. Tránh health check quá dày khiến dependency chậm thêm hoặc bắn request vào mọi server trong mỗi lần gọi readiness. Với modern, health check chủ động có thể làm thay đổi giả định “không liên hệ server lúc startup”; cần quyết định điều đó có chủ đích.

Spring Boot Actuator `/actuator/health` không tự động hiểu toàn bộ trạng thái MCP nếu ứng dụng chưa định nghĩa và nối health indicator/availability policy cần thiết.

## 8. Kết hợp MCP ToolCallbackProvider với ChatClient

Spring AI MCP starter có thể cung cấp `ToolCallbackProvider` từ những MCP tool mà client đã khám phá.

Ví dụ tích hợp theo dòng Spring AI hiện hỗ trợ:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

// Import SyncMcpToolCallbackProvider từ Spring AI version đang dùng.
@Configuration
class ChatWithMcpConfiguration {

    @Bean
    ChatClient customerChatClient(
            ChatModel chatModel,
            SyncMcpToolCallbackProvider toolCallbackProvider) {

        return ChatClient.builder(chatModel)
                .defaultToolCallbacks(toolCallbackProvider)
                .build();
    }
}
~~~

**Ý nghĩa:** đưa **provider** vào `ChatClient` để công cụ có thể được resolve theo cơ chế thích hợp. Với modern `PER_REQUEST`, danh sách/callback được tạo theo lượt yêu cầu, giúp phù hợp logic scope và trạng thái server.

Không lấy một snapshot bằng `toolCallbackProvider.getToolCallbacks()` **một lần lúc tạo bean**, rồi mặc định dùng nó mãi cho mọi request và mọi user. Ở modern, snapshot có thể bị ràng buộc với client/caller của lần resolve đầu tiên và không phản ánh việc server xuất hiện lại hoặc tool list đổi.

Ở dòng API khác, chữ ký của `ToolCallbackProvider`, tên bean và cách kết hợp `ChatClient` có thể khác. Đối chiếu với tài liệu và dependency được resolve trước khi copy code.

### 8.1. Nếu server mất giữa hai lần model gọi tool

Một kịch bản thường gặp:

1. Model nhận danh sách tool `get_order_status`.
2. Model quyết định gọi tool.
3. MCP Server bị restart ngay trước lúc `tools/call` tới.
4. Tool call thất bại với lỗi transport/timeout.

Đây là tình huống bình thường của hệ thống phân tán: danh sách tools ở thời điểm khám phá không bảo đảm server mãi online. Client cần phân loại lỗi, không tự trả kết quả nghiệp vụ giả, tránh retry vô hạn và xác định rõ điều gì sẽ nói với model/người dùng.

Một số lỗi công cụ có thể được Spring AI chuyển cho model trong nội dung lỗi, một số lỗi transport có thể ném exception trước tầng đó; **không mặc định mọi lỗi sẽ được model tự sửa hoặc thử lại**.

## 9. Retry, backoff và circuit breaker

Khi server chưa sẵn sàng, retry giúp phục hồi nhưng cũng có thể làm mọi thứ tệ hơn nếu quá nhiều client cùng kết nối.

### 9.1. Phân loại lỗi trước khi retry

| Lỗi/triệu chứng | Có thể thử lại? | Lý do |
| --- | --- | --- |
| Connection refused do server vừa khởi động | Có, với backoff giới hạn | Có thể chỉ là giai đoạn startup |
| DNS tạm thời không phân giải hoặc kết nối bị reset | Tùy điều kiện mạng | Có thể hồi phục |
| HTTP `503`, `502`, `504` | Có thể, theo chính sách và `Retry-After` nếu có | Backend tạm không sẵn sàng |
| HTTP `429` | Có thể chờ theo rate-limit policy | Tránh gửi dồn thêm |
| HTTP `401` | Không retry mù quáng | Thường cần xác thực lại |
| HTTP `403` | Không retry để vượt quyền | Phải giải quyết policy |
| HTTP `404` | Thường cần sửa endpoint/đường dẫn | Retry không chữa cấu hình sai |
| Tool trả `INVALID_ARGUMENT` | Không nếu input không đổi | Cần sửa tham số |
| Tool trả `INSUFFICIENT_STOCK` | Không nếu trạng thái nghiệp vụ chưa đổi | Không phải lỗi mạng |
| Timeout của tool có tác dụng phụ | **Không tự động** | Server có thể đã thực thi thành công |

**Không gộp lỗi quyền truy cập hoặc input sai vào nhóm “server chưa sẵn sàng”.** Làm như vậy che giấu cấu hình sai và có thể tạo áp lực không cần thiết lên server.

### 9.2. Backoff và jitter

Một chính sách retry minh họa cho **hoạt động khám phá/đọc không có tác dụng phụ**:

~~~text
Lần đầu: thử ngay
Lần thử 1 sau lỗi: chờ khoảng 1 giây + jitter
Lần thử 2: chờ khoảng 2 giây + jitter
Lần thử 3: chờ khoảng 4 giây + jitter
Sau đó: dừng retry đợt này, trả unavailable và hẹn vòng kiểm tra khác
~~~

`jitter` là độ trễ ngẫu nhiên nhỏ nhằm tránh nhiều instance đồng loạt gửi request khi server hồi phục. Số lần thử, tổng thời gian và khoảng đợi phải nằm trong budget của chức năng. Khi có nhiều client, dùng circuit breaker/giới hạn đồng thời để ngăn retry storm.

MCP modern có `unreachable-cool-down` cho hoạt động khám phá tool theo cơ chế của Spring AI; **không tự viết một vòng retry mới chồng lên cool-down** mà không hiểu nó tương tác thế nào. Với legacy, việc triển khai retry có thể cần service điều phối riêng và API lifecycle đúng phiên bản.

### 9.3. Chống gọi trùng tool ghi dữ liệu

Ví dụ tool `create_order` hoặc `charge_payment` được gửi đi, nhưng client timeout trước khi nhận phản hồi. Server có thể đã commit kết quả.

Không làm:

~~~text
try:
    call create_order()
except Timeout:
    call create_order()  // Nguy cơ tạo hai đơn
~~~

Thay vào đó, cần thiết kế idempotency key ổn định qua retry, lưu kết quả giao dịch theo khóa và cho phép kiểm trạng thái thao tác. Việc có `id` JSON-RPC không thay thế idempotency của domain.

Với tool chỉ đọc, retry thường ít rủi ro hơn nhưng vẫn cần giới hạn. Với tool ghi, xác minh **kết quả nghiệp vụ** trước khi gửi lại.

## 10. Thiết lập timeout theo ngân sách thời gian

Không dùng một con số tùy ý cho toàn bộ ứng dụng. Hãy dựa trên mức dịch vụ yêu cầu (SLA), độ trễ p95/p99 và tính chất các tool.

### 10.1. Minh họa một budget

Giả sử một API Chat có giới hạn end-to-end 120 giây:

| Thành phần | Ngân sách minh họa |
| --- | --- |
| Chuẩn bị/ngữ cảnh/validation | 5 giây |
| Model chọn tool | 25 giây |
| MCP tool gồm mạng và xử lý nghiệp vụ | 45 giây |
| Model tổng hợp câu trả lời | 25 giây |
| Dự phòng chuyển tiếp/ghi log | 20 giây |
| **Tổng** | **120 giây** |

Các giá trị trên chỉ để minh họa phương pháp cộng budget, không phải mặc định tối ưu. Một request có thể gọi nhiều tool hoặc nhiều model round, cần tính tổng quát hơn.

Nếu dự kiến tool `generate_report` mất 45 giây, cấu hình `request-timeout: 20s` có thể quá ngắn khi toàn bộ xử lý diễn ra trong một exchange không có response trung gian phù hợp. Tăng lên phải đi cùng việc kiểm tra client SLA, reverse proxy idle/total timeout và khả năng hủy công việc.

### 10.2. Timeout phải tuân theo chuỗi phụ thuộc

Một sơ đồ khái niệm:

~~~mermaid
flowchart LR
    A["Client web / API timeout"] --> B["Ứng dụng / ChatClient deadline"]
    B --> C["MCP client request/call timeout"]
    C --> D["Transport connect timeout"]
    C --> E["Proxy / LB idle timeout"]
    E --> F["MCP Server / tool processing"]
~~~

Điểm thực thi cuối có thể vẫn tiếp tục sau khi điểm gọi đã hết hạn; vì vậy timeout không phải cơ chế giao dịch/rollback tự động.

Khi server thực sự phát SSE events hoặc progress, proxy có thể giữ kết nối nếu cấu hình phù hợp; nhưng `request-timeout` của MCP Client vẫn có ngữ nghĩa riêng. **Không dựa vào heartbeat để né mọi giới hạn tổng thời gian.**

## 11. Chẩn đoán server chưa sẵn sàng trên từng transport

### 11.1. STDIO

| Triệu chứng | Kiểm tra | Khắc phục |
| --- | --- | --- |
| Spawn process thất bại | Đường dẫn `command`, quyền chạy, working directory | Sửa command/args, không chỉ tăng timeout |
| Process thoát ngay | Exit code và stderr | Sửa cấu hình JVM, dependency, biến môi trường |
| Client báo parse JSON-RPC | STDIO stdout có banner/log hay không | Đưa log sang stderr, tắt banner |
| `initialize` timeout | Thời điểm JVM khởi động, server tạo transport, lỗi init | Đo startup và điều chỉnh kiến trúc/timeout |
| Chạy trên Windows với `npx` không được | `npx.cmd` cần `cmd.exe /c` | Sử dụng wrapper đúng |
| Một lúc sau process chết | Server crash/out of memory, stdin đóng | Dọn kết nối, quyết định restart có giới hạn |

MCP Client sở hữu hoặc quản lý child process theo transport cụ thể, nên phải đóng process/stream khi ứng dụng kết thúc. Không cố giữ reference tới client/transport đã đóng rồi tiếp tục gửi request.

### 11.2. HTTP / Streamable HTTP

| Triệu chứng | Kiểm tra | Khắc phục |
| --- | --- | --- |
| Connection refused | Host/cổng chưa mở, server đang khởi động | Connect timeout + retry/backoff có giới hạn |
| Kết nối được nhưng request treo | MCP endpoint/capability, upstream chậm | Đo `request-timeout` và thời gian xử lý |
| HTTP 401/403 | Token hết hạn, scope/permission | Xử lý xác thực/quyền, không gọi là server offline |
| HTTP 404 | Sai path hoặc legacy/modern endpoint | Sửa route, `url` và `endpoint` |
| HTTP 502/503/504 | Gateway không tới backend hoặc timeout | Kiểm tra LB/ingress và readiness backend |
| SSE event đến trễ hoặc thành cụm | Buffering/encoding của proxy | Kiểm tra `proxy_buffering off` và các tầng trung gian |
| Có session nhưng các request sau lỗi | Header session/routing backend | Kiểm tra `Mcp-Session-Id` và sticky/session policy nếu cần |
| Mất tool chỉ trên một connection modern | Cool-down hoặc lỗi discovery | Kiểm tra lỗi thực tế và thời gian refresh |
| Tool list cũ sau khi deploy | TTL/listen/cơ chế invalidation | Làm mới danh sách đúng giao thức |

Khi dùng HTTP, cần phân biệt **connect timeout** với **request timeout**. Server có thể đã chấp nhận TCP nhưng đang startup ứng dụng/web route chưa phục vụ đầy đủ. Một HTTP 200 của health endpoint ngoài MCP cũng không tự khẳng định tool bên trong có thể gọi thành công.

## 12. Quan sát hệ thống và tín hiệu readiness

Để có thể xác định nguyên nhân và tác động của sự cố, nên đo:

| Metric/log | Giá trị |
| --- | --- |
| `mcp_connection_attempt_total` | Số lần thử liên hệ server |
| `mcp_connect_duration` | Độ trễ kết nối, nếu transport đo được |
| `mcp_initialize_duration` | Thời gian legacy initialization |
| `mcp_tool_list_duration` | Thời gian khám phá tool |
| `mcp_tool_call_duration` | Độ trễ thực thi tool |
| `mcp_request_timeout_total` | Số timeout MCP |
| `mcp_unavailable_duration` | Thời gian dependency ở trạng thái không khả dụng |
| `mcp_retry_total` | Số retry thực tế |
| `mcp_fallback_total` | Số lượt ứng dụng suy giảm chức năng |
| `mcp_last_success_at` | Thời điểm thành công gần nhất |

Đây là **tên metric gợi ý để tự instrument**, không phải cam kết Spring AI tự xuất những metric có tên như vậy.

Log tối thiểu nên có: tên connection, protocol/transport, method MCP (khi có), loại lỗi, latency, correlation ID và trạng thái retry. Không log raw API key, token, arguments nhạy cảm hoặc toàn bộ nội dung resource. Với STDIO, log phải đi ra stderr thay vì stdout.

### 12.1. Readiness cần theo yêu cầu nghiệp vụ

- **Ứng dụng vẫn sống:** liveness có thể `UP`.
- **Dịch vụ tra cứu đơn cần MCP orders để phục vụ:** readiness của route/tính năng đó không thể `UP` khi orders chưa khả dụng.
- **Dịch vụ hỏi đáp chung không bắt buộc MCP knowledge:** ứng dụng có thể ready nhưng công bố chế độ degraded.

Với nhiều MCP Server, không tự coi “chỉ một server lỗi” là “mọi chức năng hỏng”. Đánh giá availability theo chức năng và điều kiện bắt buộc của từng workflow.

## 13. Kiểm thử hành vi khi server chậm hoặc vắng mặt

Một bộ test tốt cần ghi **thời gian quan sát thực tế**, không chỉ kết quả thành công/thất bại.

| Mã | Điều kiện thử | Kỳ vọng |
| --- | --- | --- |
| L1 | Server legacy hoạt động trước client | Khởi tạo/capability và tools thành công |
| L2 | Legacy server không khởi động được | Không treo vô hạn; lỗi startup/init được phân loại |
| L3 | `initialized: false` | Không xem client đã ready nếu chưa khởi tạo |
| L4 | STDIO process in banner vào stdout | Phát hiện lỗi JSON-RPC thay vì chỉ tăng timeout |
| L5 | Server modern chưa chạy lúc ứng dụng startup | Ứng dụng vẫn tạo modern client theo cơ chế lazy được hỗ trợ |
| L6 | Modern server lỗi `503` lúc resolve tools | Tool connection đó tạm bị bỏ theo cool-down |
| L7 | Modern server hoạt động lại sau cool-down | Lượt discovery tiếp theo có thể nhận tools |
| L8 | Modern server trả `401` hoặc `403` | Caller nhận lỗi quyền, không coi đó là outage thông thường |
| L9 | Modern `url` chứa `/mcp` cộng `endpoint: /mcp` | Phát hiện sai đường dẫn thay vì retry vô hạn |
| L10 | Một tool chỉ đọc chạy chậm hơn `request-timeout` | Request timeout trong budget đã xác định |
| L11 | Tool ghi dữ liệu thực thi xong nhưng response timeout | Không tạo giao dịch trùng khi retry |
| L12 | Hai server, một server optional bị lỗi | Chức năng độc lập vẫn chạy với cảnh báo |
| L13 | Server bắt buộc không sẵn sàng | Route/readiness theo chính sách bắt buộc |
| L14 | Proxy cắt SSE trước khi tool xong | Nhận diện đúng timeout của tầng proxy |
| L15 | Tải nhiều request khi server khởi động lại | Không retry storm, có jitter/concurrency limit |
| L16 | Ứng dụng đóng khi retry đang chờ | Hủy tác vụ theo policy và dọn transport/process |
| L17 | Nâng Spring AI BOM/MCP SDK | Kiểm tra property, protocol, startup và error mapping |

### 13.1. Cách diễn tập một tình huống

1. Chạy một MCP Server có thể bật/tắt hoặc giả lập lỗi trong **môi trường thử nghiệm**, không thao tác với production.
2. Cấu hình MCP Client với `request-timeout` đã chọn; đo thời điểm khởi tạo, thời gian request và số lần thử kết nối.
3. Tắt server trước khi client khởi chạy, so sánh **legacy** và **modern HTTP**.
4. Với modern, gọi `ChatClient` để kích hoạt resolve tools, quan sát danh sách tool khi server chưa sẵn sàng.
5. Bật server lại, chờ chính sách cool-down phù hợp rồi thử yêu cầu mới; xác minh tool xuất hiện khi có thể.
6. Giả lập `401`, `403`, `404`, `503` và response chậm; ghi nhận lỗi và xem client có retry nhầm không.
7. Thử cả tool chỉ đọc và tool ghi có idempotency; xác minh database khi xảy ra timeout.
8. Bật nhiều request đồng thời, quan sát backoff/jitter/metrics và shutdown.

Không đánh giá chỉ từ `ChatClient` trả ra một đoạn văn trôi chảy: model có thể trả câu trả lời chung dù tool bị mất. Cần kiểm tra log/metric, tool callback thực tế và dữ liệu nghiệp vụ để biết request có được thực thi hay không.

## 14. Bài thực hành: hai MCP Server có độ sẵn sàng khác nhau

**Bối cảnh:** Một ứng dụng `support-chat` dùng Spring AI `ChatClient` và MCP Client để kết nối:

- Server `orders` (bắt buộc khi người dùng hỏi trạng thái đơn).
- Server `kb` (tùy chọn, cung cấp tài liệu hỗ trợ).

`orders` đôi lúc khởi động chậm 15–25 giây; `kb` có thể không hoạt động vài phút khi deploy. Yêu cầu API của `support-chat` là: người dùng không phải chờ vô hạn, không nhìn thấy trạng thái đơn giả và chức năng hỏi đáp chung vẫn sử dụng được khi `kb` lỗi.

**Nhiệm vụ:**

1. Chọn legacy hay modern cho mỗi kết nối theo khả năng server và phiên bản Spring AI đang triển khai; giải thích lý do.
2. Viết `application.yml` với `request-timeout` và transport phù hợp; nếu dùng modern, thêm `modern.call-timeout` và `modern.unreachable-cool-down`.
3. Chọn **policy bắt buộc/tùy chọn** và chỉ ra route nào phải trả unavailable, route nào được degrade.
4. Nếu dùng HTTP, thiết lập connect timeout theo SDK/transport được hỗ trợ; không coi nó là `request-timeout`.
5. Nếu dùng STDIO, đảm bảo đường chạy/args đúng, server không in log ra stdout và có cơ chế xử lý process exit.
6. Tích hợp `ToolCallbackProvider` theo cách không đóng băng danh sách tool của modern ở lần startup.
7. Đưa ra quy tắc retry/backoff và idempotency: tool đọc có thể retry có giới hạn; tool ghi không tự phát lại sau timeout.
8. Tạo metrics/tracing phân biệt lỗi connect, initialize, discover, tool call, auth và proxy.
9. Chạy các test L1–L17 phù hợp từng transport, chụp thời gian thực tế và kết quả dữ liệu.
10. Viết hướng dẫn cho người dùng khi server tùy chọn tạm lỗi: nói rõ tính năng không có sẵn thay vì tự suy diễn.

**Tiêu chí hoàn thành:** ứng dụng không treo vô hạn khi server vắng mặt; dependency bắt buộc được xử lý fail-fast/readiness đúng; dependency tùy chọn suy giảm an toàn; hiện tượng server hồi phục có thể quan sát; lỗi 401/403 không bị che thành outage; timeout không gây thao tác nghiệp vụ trùng.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** `spring.ai.mcp.client.request-timeout` có làm thay đổi TCP connect timeout không?  
**Trả lời:** Không mặc nhiên. Connect timeout do transport quyết định; modern HTTP có cách tùy biến connect timeout riêng theo API SDK.

**Câu 2.** Đặt `initialized: false` có tự động retry đến khi legacy server bật lại không?  
**Trả lời:** Không. Nó chỉ tác động tới việc tự khởi tạo; ứng dụng phải chủ động quản lý quá trình khởi tạo/phục hồi và readiness.

**Câu 3.** Với modern Streamable HTTP, MCP Client có bắt buộc gửi `initialize` lúc Spring Boot khởi động?  
**Trả lời:** Không. Modern không dùng handshake `initialize`; client được tạo mà chưa cần liên hệ server theo mặc định.

**Câu 4.** `modern.unreachable-cool-down` có giúp bỏ qua lỗi `401` và tự retry không?  
**Trả lời:** Không. Những lỗi như `401`, `403` hoặc `404` phải được chuyển cho ứng dụng xử lý xác thực/cấu hình; cool-down chủ yếu phục vụ server không đến được trong lúc khám phá tools.

**Câu 5.** Vì sao không nên lấy `getToolCallbacks()` một lần rồi cố định chúng cho modern `PER_REQUEST`?  
**Trả lời:** Các callbacks có thể gắn với client/scope tại lần resolve đầu tiên và không phản ánh danh tính hoặc trạng thái tool list của request sau. Nên truyền provider vào `ChatClient` theo API được hỗ trợ.

**Câu 6.** HTTP 503 và `INSUFFICIENT_STOCK` đều nên retry như nhau?  
**Trả lời:** Không. HTTP 503 có thể do server tạm không sẵn sàng; `INSUFFICIENT_STOCK` là điều kiện nghiệp vụ, retry cùng input thường không giải quyết được.

**Câu 7.** Khi MCP tool tạo đơn timeout, có thể khẳng định đơn chưa được tạo không?  
**Trả lời:** Không. Server có thể đã commit; cần idempotency key và kiểm tra trạng thái trước khi thử lại.

**Câu 8.** Nếu `kb` tạm offline nhưng `orders` vẫn chạy, phải tắt toàn bộ `support-chat` không?  
**Trả lời:** Không nhất thiết. Có thể suy giảm các chức năng phụ thuộc `kb` nếu chính sách cho phép, nhưng phải thông báo giới hạn và không giả tạo dữ liệu từ `kb`.

## Tài liệu tham khảo và giới hạn phiên bản

- Spring AI Reference — MCP Client Boot Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html
- Spring AI Reference — MCP Overview: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html
- Spring AI Reference — MCP Client Boot Starter dòng 1.0: https://docs.spring.io/spring-ai/reference/1.0/api/mcp/mcp-client-boot-starter-docs.html
- Model Context Protocol — Specification: https://modelcontextprotocol.io/specification/

Các đường dẫn trên dùng để đối chiếu cấu hình theo phiên bản. Các ví dụ `MODERN` và thuộc tính `modern.*` thuộc dòng Spring AI có hỗ trợ MCP 2026-07-28; không áp dụng máy móc vào dự án cũ. Code và thuộc tính phải được xác minh theo **Spring AI BOM, MCP Java SDK, transport và protocol version thực tế** trong dự án trước khi triển khai.

## Ghi nhớ

Quản lý MCP Client không chỉ là tăng một giá trị timeout. Trước hết, hãy xác định **MCP legacy hay modern**, **STDIO hay HTTP**, và **server bắt buộc hay tùy chọn**. `request-timeout` giới hạn thời gian chờ exchange, connect timeout thuộc transport, còn `modern.call-timeout` và `modern.unreachable-cool-down` phục vụ những mục đích riêng trong dòng giao thức được hỗ trợ. Với server chưa sẵn sàng, hãy chọn fail-fast/readiness hoặc graceful degradation có kiểm soát, dùng retry/backoff có giới hạn, không retry mù quáng tool có tác dụng phụ, và kiểm thử qua `ChatClient` cùng đường truyền thật. Chỉ công bố khả năng mà client đã xác minh; không biến lỗi kết nối thành kết quả nghiệp vụ giả.

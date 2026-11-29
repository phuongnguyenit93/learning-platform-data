# Tích hợp reverse proxy với streaming và thời gian chờ phù hợp

> **Chương:** Triển khai MCP Server qua HTTP  
> **Module:** SPRING_AI_MCP  
> **Bối cảnh:** Spring AI triển khai Model Context Protocol (MCP) để ứng dụng AI truy cập tools, resources và prompts. Khi MCP Server được công bố qua HTTP sau Nginx, ingress hoặc load balancer, cấu hình reverse proxy quyết định client có nhận được dữ liệu streaming đúng lúc, giữ được phiên làm việc và xử lý timeout đáng tin cậy hay không.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả đường đi của request/response giữa MCP Client, reverse proxy và MCP Server qua **Streamable HTTP**.
2. Phân biệt phản hồi JSON thông thường với **SSE (Server-Sent Events)** và giải thích vì sao proxy buffering có thể làm hỏng trải nghiệm streaming.
3. Thiết lập thời gian chờ kết nối, đọc dữ liệu, gửi dữ liệu và giới hạn phiên phù hợp với hành vi tool.
4. Cấu hình Nginx mẫu, hiểu cách kiểm thử khi ứng dụng chạy sau ingress hoặc load balancer.
5. Xử lý session, header, chuyển tiếp xác thực và các ranh giới an toàn khi công bố MCP Server.
6. Kiểm chứng bằng MCP Client và phép đo thời điểm nhận dữ liệu, bao gồm lỗi bị ngắt giữa luồng và tool chạy lâu.

## 1. Reverse proxy nằm ở đâu trong kiến trúc MCP HTTP?

Trong hệ thống thực tế, ứng dụng Java thường không trực tiếp mở cổng cho mọi MCP Client. Một reverse proxy như Nginx, gateway hoặc Kubernetes ingress nhận kết nối công khai và chuyển tiếp tới MCP Server.

~~~mermaid
flowchart LR
    U["Ứng dụng AI<br/>Spring AI ChatClient"] --> C["Spring AI MCP Client"]
    C -->|"HTTPS POST/GET"| P["Reverse proxy<br/>TLS, auth, routing, timeout"]
    P -->|"HTTP nội bộ"| S["Spring AI MCP Server"]
    S --> T["Tools, resources, prompts"]
    T --> S
    S -->|"JSON hoặc SSE"| P
    P -->|"JSON hoặc SSE"| C
~~~

Reverse proxy có thể cung cấp TLS, routing, giới hạn truy cập và quan sát lưu lượng. Nhưng nó cũng có thể:

- **Đệm response** trước khi chuyển cho client.
- Tự đóng kết nối nếu không nhận dữ liệu trong khoảng thời gian cấu hình.
- Thay đổi hoặc loại bỏ header liên quan đến session, content type hoặc ủy quyền.
- Chuyển request sang một backend khác trong khi session được lưu trong bộ nhớ của backend cũ.
- Nén hoặc biến đổi nội dung, khiến dữ liệu không được giao ngay khi server phát.

Đối với MCP, các lỗi này thường xuất hiện dưới dạng **tool call treo, stream đột ngột dừng, session không tồn tại, hoặc client báo timeout**. Chúng dễ bị nhầm thành lỗi Spring AI hoặc lỗi JSON-RPC.

## 2. Hiểu đúng Streamable HTTP và SSE

**Streamable HTTP** là một transport MCP trong đó client gửi JSON-RPC tới endpoint HTTP bằng request, điển hình là `POST`. Tùy loại thông điệp và khả năng server, response có thể là:

- **`application/json`**: một phản hồi JSON-RPC thông thường.
- **`text/event-stream`**: một chuỗi SSE có thể mang nhiều thông điệp JSON-RPC trong cùng response.
- **HTTP thành công không kèm response body** trong những tình huống giao thức quy định, chẳng hạn thông báo một chiều đã được chấp nhận.

Server có thể hỗ trợ `GET` để mở SSE stream nhận thông điệp từ server; khả năng này phụ thuộc bản MCP/server đang triển khai và **không phải mọi GET đều bắt buộc trả SSE**. Server có thể từ chối GET theo đặc tả. Client cần xử lý cả response JSON, SSE và các status hợp lệ của transport.

Một request khởi tạo minh họa:

~~~http
POST /mcp HTTP/1.1
Host: mcp.example.test
Content-Type: application/json
Accept: application/json, text/event-stream

{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "support-chat-client",
      "version": "1.0.0"
    }
  }
}
~~~

Phản hồi có thể là JSON:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-06-18","capabilities":{"tools":{}},"serverInfo":{"name":"orders","version":"1.0.0"}}}
~~~

Hoặc, khi server chọn streaming cho request thích hợp, phần body HTTP mang dạng SSE:

~~~text
event: message
data: {"jsonrpc":"2.0","id":12,"result":{"content":[{"type":"text","text":"Hoàn tất"}]}}

~~~

Trong SSE, một event kết thúc khi có **dòng trống**. `data:` mang nội dung; `id:` hoặc `event:` chỉ xuất hiện khi server có sử dụng. Ví dụ bên trên minh họa hình dạng SSE; client thực phải dựa vào parser và transport MCP thích hợp, không tự ghép dòng tùy tiện.

**Khác biệt quyết định:** một JSON response được hoàn tất rồi gửi về có thể chấp nhận một mức buffering nhất định. Với SSE, client cần nhận **từng event sớm sau khi server phát**, nên proxy buffering có thể phá vỡ tính streaming dù byte cuối cùng vẫn đúng.

### 2.1. Streaming không đồng nghĩa mọi tool trả kết quả từng phần

MCP Server có thể sử dụng SSE để gửi nhiều thông điệp, thông báo hoặc cập nhật tùy khả năng giao thức. Tuy nhiên, một tool Java trả về một giá trị cuối cùng sau 40 giây **không tự biến thành 40 giây nội dung SSE liên tục**. Để tránh idle timeout, cần xem client/server có thực sự phát event hoặc heartbeat hợp lệ trong thời gian chờ không.

Đừng tự in ký tự giữ kết nối hoặc JSON ngẫu nhiên vào luồng phản hồi từ Spring AI. Việc tạo heartbeat/event phải phù hợp với HTTP/SSE và MCP transport đang sử dụng.

## 3. Ba nguồn gây trễ thường gặp ở proxy

### 3.1. Response buffering

Nhiều reverse proxy có thể thu thập các chunk từ upstream vào bộ đệm rồi mới gửi xuống client. Điều này có lợi cho nội dung tĩnh, nhưng làm mất ưu điểm của SSE.

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant P as Reverse proxy
    participant S as MCP Server
    C->>P: POST /mcp (Accept: JSON, SSE)
    P->>S: Chuyển request
    S-->>P: SSE event A
    Note over P: Buffering bật: giữ event A
    S-->>P: SSE event B
    Note over P: Chờ đủ buffer hoặc kết thúc
    P-->>C: A + B đến muộn
~~~

Điều cần kiểm tra là **thời gian từ khi server flush event tới khi client nhận event**, không chỉ tổng thời gian request hoàn tất.

### 3.2. Idle timeout

Một proxy hoặc load balancer có thể chờ tối đa N giây **giữa hai lần nhận dữ liệu** từ phía upstream. Nếu tool xử lý lâu và không có dữ liệu truyền qua, thiết bị trung gian có thể cắt kết nối dù server vẫn đang tính toán.

Cần phân biệt:

| Loại timeout | Nó đo gì? | Rủi ro với MCP |
| --- | --- | --- |
| **Connect timeout** | Thời gian thiết lập kết nối proxy → backend | Backend khởi động chậm hoặc mất mạng gây lỗi kết nối |
| **Read/idle timeout** | Khoảng không có dữ liệu đọc từ backend | SSE bị cắt khi chưa có event tiếp theo |
| **Send timeout** | Khoảng chờ khi chuyển request đến backend/client tùy thiết bị | Request body hoặc client chậm dẫn tới đóng kết nối |
| **Request/total duration timeout** | Tổng thời gian tối đa của một request | Tool dài có thể bị ngắt dù có heartbeat |
| **Session timeout** | Thời gian session MCP không hoạt động hoặc không còn hợp lệ | Các request sau trả lỗi thiếu/hết session |
| **Client tool timeout** | Thời gian MCP Client chờ kết quả tool | Client hủy trước khi proxy/server hoàn tất |

Tên chính xác và cách đếm thời gian khác nhau giữa Nginx, ingress, CDN, gateway và MCP SDK. Ví dụ, `proxy_read_timeout` của Nginx là khoảng **giữa các lần đọc liên tiếp từ upstream**, không phải giới hạn tổng thời lượng response.

### 3.3. Chọn sai backend cho session

Nếu server dùng session trong bộ nhớ, request `initialize` có thể tới backend A, còn `tools/list` tới backend B. Backend B không biết `Mcp-Session-Id` đã tạo, dẫn đến lỗi phiên.

Giải pháp phải phù hợp kiến trúc: **routing có tính gắn phiên**, state chia sẻ có hỗ trợ thực sự, hoặc chế độ stateless nếu transport/server của phiên bản đó hỗ trợ và bài toán phù hợp. Không tự giả định đặt nhiều pod sau load balancer sẽ tự có session phân tán.

## 4. Ví dụ cấu hình Nginx cho MCP Server qua Streamable HTTP

Giả sử:

- Spring AI MCP Server lắng nghe ở `127.0.0.1:8080`, endpoint giả định `/mcp`.
- Nginx là reverse proxy ở phía trước.
- Cả hai tiến trình nằm trong mạng tin cậy của môi trường thử nghiệm.
- Ở môi trường công khai, TLS/xác thực được cấu hình thêm ở biên.

Ví dụ `nginx.conf` hoặc một server block tương đương:

~~~nginx
upstream spring_ai_mcp {
    server 127.0.0.1:8080;
    keepalive 16;
}

server {
    # Cổng HTTP minh họa cho môi trường thử nghiệm.
    # Khi công bố bên ngoài, dùng HTTPS và cấu hình TLS chuẩn.
    listen 8081;
    server_name localhost;

    location = /mcp {
        proxy_pass http://spring_ai_mcp;
        proxy_http_version 1.1;

        # Giữ thông tin host/protocol và chuỗi địa chỉ đã đi qua proxy.
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        # Không chuyển Connection: close/upgrade của client một cách tùy tiện.
        proxy_set_header Connection "";

        # Quan trọng khi upstream phản hồi bằng SSE.
        proxy_buffering off;
        proxy_cache off;
        gzip off;

        # Giá trị mẫu, phải điều chỉnh theo workload và giới hạn ở mọi tầng.
        proxy_connect_timeout 10s;
        proxy_read_timeout 600s;
        proxy_send_timeout 120s;
    }
}
~~~

**Ý nghĩa các chỉ thị chính:**

| Chỉ thị | Tác dụng | Điều cần nhớ |
| --- | --- | --- |
| `proxy_buffering off` | Giảm việc Nginx tích lũy response trước khi chuyển tiếp | Trọng tâm để SSE event tới client kịp thời |
| `proxy_cache off` | Không cache response MCP động | Tránh phát lại nội dung của session/request khác |
| `gzip off` | Tránh nén tại Nginx cho location này | Giảm nguy cơ giữ chunk trong buffer nén |
| `proxy_http_version 1.1` | Sử dụng HTTP/1.1 tới upstream | Client ngoài có thể kết nối frontend bằng HTTP/2; hai phía độc lập |
| `proxy_set_header Connection ""` | Không ép header `Connection` sai ở upstream | Không tự đặt `Connection: upgrade` cho SSE |
| `proxy_read_timeout 600s` | Cho phép khoảng yên lặng tới 600 giây khi đọc upstream | Không phải thời lượng tool tối đa; chọn dựa trên nghiệp vụ |
| `proxy_send_timeout 120s` | Giới hạn chờ giữa các lần gửi dữ liệu từ proxy đến upstream | Khác với thời gian chờ response |
| `proxy_connect_timeout 10s` | Giới hạn kết nối proxy tới backend | Cần phù hợp độ trễ mạng thực tế |

**Không copy các số timeout như giá trị chuẩn cho mọi hệ thống.** Chúng chỉ minh họa cách cấu hình. Hãy chọn dựa vào thời lượng tool thực, chu kỳ event/heartbeat và giới hạn của tất cả thiết bị trung gian. Một tầng CDN đóng kết nối ở 60 giây sẽ không được cứu chỉ bằng `proxy_read_timeout 600s` tại Nginx phía trong.

Một số MCP Server hoặc ứng dụng SSE có thể trả header `X-Accel-Buffering: no` để đề nghị Nginx không buffer response. Đây là tín hiệu bổ sung khi được hỗ trợ, không nên thay thế việc kiểm tra cấu hình proxy/ingress thật sự. **Không tự đặt các header HTTP tùy tiện thành thông điệp MCP.**

### 4.1. Khi nào cần tắt request buffering?

`proxy_request_buffering off` liên quan tới **body client gửi tới upstream**, khác với `proxy_buffering off` ở response. Với MCP Streamable HTTP thông thường, request JSON-RPC POST có kích thước hữu hạn, nên response buffering mới thường là trọng tâm. Chỉ cân nhắc tắt request buffering nếu có lý do cụ thể về luồng request body, sau khi đánh giá hiệu năng và rủi ro tài nguyên.

### 4.2. Không biến SSE thành WebSocket

SSE là HTTP response liên tục, **không cần** WebSocket upgrade. Không thêm `Upgrade: websocket` hay `Connection: upgrade` chỉ để “bật streaming”. Các header của WebSocket không giúp SSE và có thể làm proxy/server hiểu sai kết nối.

## 5. Tính thời gian chờ theo hành vi tool

Không tồn tại một timeout lý tưởng cho mọi MCP Server. Cần bắt đầu từ hai câu hỏi:

1. Tool nào có thời gian xử lý lâu nhất ở phần lớn các lần gọi? Ví dụ công cụ tìm tài liệu có thể nhanh, còn công cụ tổng hợp báo cáo có thể lâu.
2. Trong thời gian chờ, server có gửi event/heartbeat hợp lệ không, và các tầng trung gian cho phép một request tồn tại tối đa bao lâu?

### 5.1. Ví dụ định cỡ

Giả sử trong môi trường thử nghiệm:

- `lookup_order` thường dưới 2 giây.
- `generate_report` có thể mất 90 giây.
- Ở chế độ streaming phù hợp, server có thể gửi một event hợp lệ mỗi 20 giây trong lúc xử lý.
- Một load balancer ở phía trước đóng kết nối sau 60 giây **không nhận dữ liệu**.

Nếu heartbeat thực sự đến client **trước 60 giây**, kết nối có thể duy trì qua giới hạn idle của load balancer. Nhưng nếu `generate_report` chỉ tạo một response cuối ở giây 90 thì request có thể bị ngắt ở giây 60. Khi đó cần tăng giới hạn của tầng trung gian (nếu được phép) hoặc đổi thiết kế tác vụ dài, chẳng hạn trả mã công việc rồi cho client truy vấn trạng thái bằng tool khác.

Ví dụ lựa chọn theo giả định đã đo:

| Thành phần | Giá trị minh họa | Lý do |
| --- | --- | --- |
| Chu kỳ heartbeat/event | 20 giây | Nhỏ hơn idle timeout 60 giây, nếu server thực sự hỗ trợ |
| Idle timeout của load balancer | 60 giây | Giới hạn có sẵn của hạ tầng minh họa |
| Nginx `proxy_read_timeout` | 120 giây | Dự phòng khi event lệch nhịp; vẫn phải xem giới hạn của LB |
| MCP Client tool timeout | 150 giây | Có thể chờ tool 90 giây và thời gian mạng dự phòng |
| Tổng request timeout ở các tầng | Cần xác minh | Heartbeat không giúp nếu có giới hạn tổng không thể vượt |

Những con số này **không phải khuyến nghị mặc định**. Ngưỡng và thứ tự timeout phải được lựa chọn từ số liệu thực, chính sách API và tính chất tác vụ. Nếu request có tác dụng phụ, khi client timeout không nên tự phát lại ngay: server có thể đã xử lý thành công dù đường truyền kết quả bị mất.

### 5.2. Heartbeat phải thực sự đi qua mọi tầng

SSE có thể dùng comment event để giữ kết nối:

~~~text
: keep-alive

~~~

Đây là ví dụ **cú pháp SSE**, không phải một thông điệp JSON-RPC độc lập. Việc gửi heartbeat thuộc trách nhiệm của transport/server có hỗ trợ; không tự chèn comment vào body do Spring AI MCP SDK đang quản lý.

Nếu bật buffering, heartbeat có thể bị proxy giữ lại và **không đạt mục đích**. Vì vậy cần kiểm tra cả khả năng server flush và cấu hình proxy. Với backend không tạo heartbeat, đừng giả định client nhận các byte giữ kết nối chỉ vì cấu hình `proxy_read_timeout` lớn.

## 6. Header, session và hành vi HTTP cần được giữ nguyên

Một proxy có thể chuyển tiếp chính xác JSON nhưng làm mất ý nghĩa phiên hoặc xác thực. Khi triển khai Streamable HTTP, cần quan sát các header:

| Header | Mục đích | Cách xử lý qua proxy |
| --- | --- | --- |
| `Content-Type` | `application/json` hoặc `text/event-stream` tùy response | Giữ đúng; tránh ép mọi response thành JSON |
| `Accept` | Client có thể chấp nhận JSON và SSE | Chuyển tiếp đến backend |
| `Mcp-Session-Id` | ID session khi server dùng session | Chuyển cả chiều response và request trong các request tiếp theo |
| `MCP-Protocol-Version` | Báo phiên bản MCP trên những request sau khi khởi tạo theo đặc tả áp dụng | Giữ nguyên khi client gửi |
| `Authorization` | Thông tin xác thực khi triển khai dùng cơ chế này | Xử lý đúng chính sách auth và tin cậy của proxy |
| `Origin` | Hỗ trợ kiểm tra nguồn yêu cầu và chống DNS rebinding theo transport | Không bỏ qua kiểm tra Origin ở ranh giới bảo mật |
| `Last-Event-ID` | Phục vụ nối lại stream khi server hỗ trợ resumability | Chuyển tiếp nếu cơ chế resume được triển khai |

Tên và sự bắt buộc của một số header phụ thuộc **phiên bản MCP và chế độ server**. Không tự phát sinh `Mcp-Session-Id` giả hoặc giả định mọi MCP Server đều stateful.

### 6.1. Vòng đời session

Một phiên có thể bắt đầu khi client gửi `initialize`. Nếu server phát `Mcp-Session-Id`, client phải lưu giá trị đó và gửi lại trên các request tiếp theo theo đặc tả phiên bản đang dùng. Server có thể từ chối ID sai, hết hạn hoặc thiếu; proxy không được xóa header.

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant P as Reverse proxy
    participant S as MCP Server
    C->>P: POST initialize
    P->>S: POST initialize
    S-->>P: Kết quả + Mcp-Session-Id (nếu có)
    P-->>C: Chuyển nguyên header/session
    C->>P: POST tools/list + Mcp-Session-Id
    P->>S: Chuyển session chính xác
    S-->>P: JSON hoặc SSE
    P-->>C: JSON hoặc SSE
~~~

Nếu dùng nhiều instance, lựa chọn thường gặp:

- **Sticky routing** khi session được giữ riêng trong một tiến trình; phải có chiến lược khi pod bị thay thế.
- **Quản lý session chia sẻ** khi framework/server thực sự hỗ trợ; không tự gắn database vào session nếu SDK không có cơ chế tương ứng.
- **Stateless** trong những tình huống được transport và ứng dụng hỗ trợ; vẫn cần xác thực và kiểm soát công cụ.

Không dùng `Mcp-Session-Id` thay cho token phân quyền. Một ID session không chứng minh người gọi được phép thực hiện mọi tool.

### 6.2. Endpoint và đường dẫn

Ví dụ bài này dùng `/mcp`, nhưng đường dẫn thực tế phụ thuộc Spring AI starter, web stack và cấu hình server đã chọn. Nếu proxy thêm hoặc bỏ prefix, hãy xác minh `POST`, `GET` (nếu có), `DELETE` (nếu có) và các đường API liên quan đi đúng endpoint. Không tự đổi path chỉ ở proxy mà quên cấu hình client.

Đối với Streamable HTTP, thường cùng một MCP endpoint phục vụ các method của transport. Các transport HTTP/SSE cũ có thể dùng đường dẫn khác; **không coi cấu hình SSE cũ là tương đương Streamable HTTP** khi chưa kiểm tra phiên bản và tài liệu.

## 7. Tích hợp với Spring AI MCP Server

Spring AI MCP Server có thể chạy trên WebMVC hoặc WebFlux tùy starter và phiên bản. Khi dùng HTTP thay vì STDIO, bạn cần:

1. Chọn Spring AI/MCP starter có hỗ trợ **Streamable HTTP** ở dòng phát hành mục tiêu.
2. Cấu hình endpoint và các thuộc tính server/transport theo tài liệu **đúng phiên bản dependency**.
3. Đăng ký công cụ (ví dụ `get_order_status`), tài nguyên và prompt mà server có trách nhiệm công bố.
4. Thiết lập xác thực và phân quyền cho truy cập từ xa; kiểm tra quyền ở thời điểm gọi tool.
5. Cho reverse proxy chuyển tiếp HTTP/SSE theo đúng hợp đồng và đo hành vi thực.

Ví dụ một tool nghiệp vụ tối giản:

~~~java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderTools {

    @Tool(
        name = "get_order_status",
        description = "Tra cứu trạng thái đơn hàng."
    )
    public String getOrderStatus(
            @ToolParam(description = "Mã đơn hàng") String orderId) {
        return "Đơn " + orderId + " đang được giao.";
    }
}
~~~

Đoạn Java minh họa **logic công cụ**. Việc đăng ký bean/tool callback vào MCP Server và thuộc tính chọn HTTP/WebMVC/WebFlux cần dùng API của bản Spring AI thực tế. Đặc biệt, không thể suy từ một method Java thông thường rằng nó sẽ phát sự kiện SSE từng phần. Tool trên chỉ trả một kết quả khi hoàn tất.

Nếu server đặt sau Nginx hoặc ingress, cần quan sát cùng một request qua cả ba tầng: **MCP Client → proxy → MCP Server**. Lỗi streaming có thể không xuất hiện nếu chỉ chạy client trực tiếp tới địa chỉ backend nội bộ.

## 8. Kiểm thử bằng curl và MCP Client thật

### 8.1. Gửi request initialize qua proxy

Trong môi trường thử nghiệm được cấp quyền, có thể dùng curl để xem header, status và kiểu phản hồi:

~~~bash
curl --http1.1 --no-buffer -i \
  -X POST 'http://localhost:8081/mcp' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  --data-binary '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"proxy-diagnostic","version":"1.0.0"}}}'
~~~

Các điểm cần kiểm tra:

- Status HTTP và `Content-Type` của response.
- Body là **JSON** hoặc **SSE** theo kiểu mà server chọn.
- `protocolVersion` và capability mà server đã thương lượng.
- Header `Mcp-Session-Id` nếu server thực sự tạo session.
- Không xuất hiện trang HTML của proxy, banner, log hoặc response bị cache.

**Lưu ý:** khi một request tạo ra SSE stream dài, lệnh có thể tiếp tục giữ kết nối. `--no-buffer` chỉ hạn chế buffering phía **curl**; nó **không tự tắt buffering ở reverse proxy**.

Để hoàn tất vòng đời, MCP Client phải gửi notification `notifications/initialized` rồi thực hiện `tools/list` hoặc `tools/call`. Nếu server sử dụng session, các request tiếp theo cần kèm session ID trả về; tùy phiên bản, cũng cần header phiên bản MCP. Vì vậy curl đơn lẻ để xem initialize **chưa thay thế kiểm thử end-to-end**.

### 8.2. Thử SSE bằng GET khi server hỗ trợ

~~~bash
curl --http1.1 --no-buffer -i \
  -H 'Accept: text/event-stream' \
  'http://localhost:8081/mcp'
~~~

Nếu server yêu cầu `Mcp-Session-Id` và `MCP-Protocol-Version`, hãy bổ sung giá trị hợp lệ từ phiên đã khởi tạo. Nếu server không hỗ trợ GET SSE, một HTTP status từ chối phù hợp là hành vi có thể chấp nhận; **không được kết luận proxy sai chỉ vì GET không mở stream**.

### 8.3. Phân biệt buffering từ thời điểm nhận event

Đặt một MCP Server thử nghiệm có khả năng phát ít nhất hai SSE event hợp lệ cách nhau vài giây. Kiểm tra:

- **Kết nối trực tiếp** tới backend.
- **Kết nối qua reverse proxy** cùng endpoint, cùng request.
- Timestamp event được server ghi nhận và thời điểm client quan sát dữ liệu.

Nếu trực tiếp client thấy event đều nhưng qua proxy chỉ nhận một cụm cuối cùng, cần nghi ngờ response buffering, nén, CDN hoặc gateway. Đừng kết luận chỉ từ số byte cuối cùng: một response được gửi trễ vẫn có thể đúng nội dung JSON.

Với SSE, kiểm tra rằng mỗi event kết thúc bằng dòng trống và không bị thay đổi định dạng. Khi nhiều request đang xử lý, đối chiếu `id` JSON-RPC để xác định response nào thuộc request nào.

### 8.4. Ma trận kiểm thử thực tế

| Tình huống | Kỳ vọng |
| --- | --- |
| `initialize` qua proxy | Trả phiên bản/capability hợp lệ; session header được giữ nếu có |
| `tools/list` sau khởi tạo | Client nhìn thấy các tool được phép và không mất session |
| `tools/call` dưới 1 giây | Kết quả đúng, không bị cache sang phiên khác |
| Tool chạy lâu hơn idle timeout mặc định | Không bị cắt nếu kiến trúc đã bảo đảm streaming/timeout phù hợp |
| SSE có nhiều event | Client nhận các event đúng thứ tự và kịp thời |
| Không hỗ trợ GET SSE | Client xử lý HTTP status phù hợp, không gọi là lỗi streaming |
| Backend bị ngắt giữa stream | Client phát hiện lỗi và xử lý theo chính sách retry/resume phù hợp |
| Thiếu token hoặc thiếu quyền | Bị từ chối theo chính sách; không mở bypass ở proxy |
| Session ID sai/hết hạn | Lỗi rõ ràng; không chuyển tới session của người khác |
| Backend A/B đổi đích | Session không mất hoặc client nhận lỗi có thể chẩn đoán |
| Đường truyền chậm | Không mất event do buffer/timeout không phù hợp |
| Tool có tác dụng phụ bị timeout | Không tự chạy lại gây thao tác trùng |

## 9. Lỗi phổ biến và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Việc cần kiểm tra |
| --- | --- | --- |
| SSE đến thành một cụm khi kết thúc | Proxy buffering hoặc nén | `proxy_buffering`, gzip, CDN, timestamp event |
| Kết nối bị cắt sau một khoảng cố định | Idle/total timeout của một tầng trung gian | Nginx, ingress, load balancer, client timeout |
| Client nhận HTTP 502/504 | Backend lỗi hoặc proxy không chờ được | Upstream connectivity, proxy error log, timeout |
| Client nhận HTML thay vì JSON/SSE | Redirect, auth page, error page của gateway | Status, `Content-Type`, cấu hình route/auth |
| Client mất session sau `initialize` | Header bị bỏ hoặc routing backend không ổn định | `Mcp-Session-Id` hai chiều, load balancing |
| Client parse lỗi SSE | Proxy sửa body hoặc backend gửi event sai | `Content-Type`, framing, newline, compression |
| GET trả 405 hoặc status từ chối | Server không hỗ trợ GET stream | Kiểm tra đặc tả và transport của server |
| POST notification không có JSON response | Có thể là phản hồi hợp lệ của notification | Xem loại bản tin và HTTP status |
| `tools/call` thành công trực tiếp nhưng lỗi qua proxy | Khác header, session, auth hoặc timeout | So sánh request qua hai đường |
| `401`/`403` | Thiếu quyền hoặc token sai | Xác thực ở proxy và backend; scope của tool |

Trình tự chẩn đoán hữu ích:

~~~mermaid
flowchart TD
    A["Lỗi MCP HTTP / stream bị chậm"] --> B["Ghi status, headers và timeline"]
    B --> C{"Gọi backend trực tiếp có lỗi?"}
    C -- "Có" --> D["Kiểm tra MCP Server, tool và protocol"]
    C -- "Không" --> E["So sánh với đường proxy"]
    E --> F{"Event bị dồn hoặc đến muộn?"}
    F -- "Có" --> G["Kiểm tra buffering / compression"]
    F -- "Không" --> H{"Ngắt ở thời điểm cố định?"}
    H -- "Có" --> I["Kiểm tra idle/total timeout mọi tầng"]
    H -- "Không" --> J["Kiểm tra session, header và auth"]
    D --> K["Kiểm thử lại qua client thật"]
    G --> K
    I --> K
    J --> K
~~~

Cần xem **cả log proxy lẫn log MCP Server** nhưng che token và dữ liệu nhạy cảm. Ghi thời gian bắt đầu, thời gian gửi event, thời gian nhận ở client, backend xử lý, status, tool name và request ID hợp lệ. Không log toàn bộ arguments hoặc nội dung resource chứa bí mật.

## 10. Bảo mật khi MCP Server công bố qua HTTP

Reverse proxy là thành phần tiếp xúc mạng, nên ngoài streaming phải đảm bảo:

- **TLS/HTTPS:** bảo vệ trao đổi trên đường công khai; HTTP nội bộ chỉ phù hợp trong phạm vi tin cậy có kiểm soát.
- **Xác thực:** áp dụng cơ chế được sản phẩm sử dụng; không xóa `Authorization` theo cách khiến backend mất hoặc hiểu sai danh tính.
- **Phân quyền:** kiểm tra quyền thực thi tool và đọc resource ở backend, kể cả khi proxy đã xác thực.
- **Origin validation:** theo đặc tả và mô hình triển khai, kiểm tra `Origin` thích hợp để giảm nguy cơ DNS rebinding; không nới wildcard thiếu kiểm soát.
- **Giới hạn tài nguyên:** kiểm soát số stream đồng thời, kích thước body, rate limit, thời gian mở kết nối và chi phí công cụ.
- **Bảo vệ session:** không lấy session ID làm bằng chứng đủ về quyền; tránh lộ session trong log.
- **Không cache/biến đổi response động:** đặc biệt khi dữ liệu khác nhau theo người dùng, tenant và session.

Nếu backend chỉ có quyền phục vụ mạng nội bộ, không nên cho client vượt qua reverse proxy để truy cập trực tiếp. Đồng thời kiểm tra cách server xử lý các header `Forwarded` hoặc `X-Forwarded-*`: chỉ tin giá trị do proxy đáng tin cậy đặt, không tin tùy tiện dữ liệu client tự gửi.

## 11. Tình huống thực hành

Một ứng dụng `support-chat-client` dùng Spring AI `ChatClient` và MCP Client gọi MCP Server qua `https://mcp.example.test/mcp`. Server có tool `search_docs` trả kết quả nhanh và `compile_report` đôi lúc chạy 90 giây. Sau khi đặt Nginx ở phía trước, lời gọi nhanh vẫn thành công nhưng lời gọi dài bị ngắt ở khoảng 60 giây; client trực tiếp đến backend ít bị lỗi.

### Bài toán

1. Vẽ đường đi client → proxy → backend, chỉ rõ từng tầng có timeout riêng.
2. Kiểm tra proxy có đang buffer SSE hay nén response không, và ghi lại thời gian event đến client.
3. Đo xem `compile_report` phát event/heartbeat hợp lệ trong thời gian xử lý hay chỉ trả kết quả cuối.
4. Điều chỉnh `proxy_read_timeout` và các giới hạn của ingress/LB/client từ số liệu đo được; nếu LB có tổng thời gian cố định, đề xuất thiết kế tác vụ nền có công cụ truy vấn trạng thái.
5. Xác nhận `Mcp-Session-Id`, protocol version, authorization và routing nhiều backend hoạt động đúng qua proxy.
6. Thử timeout ở bước thực thi có tác dụng phụ; tránh retry khi chưa xác định thao tác đã hoàn thành hay chưa.
7. Kiểm thử `initialize`, `tools/list`, `tools/call` sau khi cập nhật, xác nhận client nhận event đúng lúc.

### Tiêu chí hoàn thành

Một bản cấu hình đạt yêu cầu khi: các request MCP hợp lệ vẫn hoạt động qua proxy; response SSE thực sự truyền dần nếu server phát event; header/session được bảo toàn; thời gian chờ phù hợp workload và hạ tầng; xác thực và phân quyền được duy trì; các tình huống ngắt luồng có thể chẩn đoán, phục hồi an toàn khi được hỗ trợ.

## 12. Tự kiểm tra

**Câu 1.** Vì sao gọi trực tiếp backend thấy SSE cập nhật đều nhưng qua Nginx nhận tất cả ở cuối?  
**Trả lời:** Nghi ngờ response buffering hoặc compression ở Nginx/một tầng trung gian. Kiểm tra `proxy_buffering off`, các tầng cache/nén và thời điểm nhận event.

**Câu 2.** `proxy_read_timeout 600s` có bảo đảm tool được chạy 600 giây không?  
**Trả lời:** Không. Nó chủ yếu giới hạn khoảng không có dữ liệu đọc từ upstream; còn timeout client, load balancer và tổng thời lượng request ở các tầng khác.

**Câu 3.** SSE có cần header `Upgrade: websocket`?  
**Trả lời:** Không. SSE là streaming trên HTTP response. Không cấu hình WebSocket upgrade cho SSE.

**Câu 4.** Proxy có thể bỏ `Mcp-Session-Id` vì token xác thực đã đủ chưa?  
**Trả lời:** Không, nếu server dùng session MCP thì client cần chuyển session ID đúng cách. Token xác thực và session phục vụ hai mục đích khác nhau.

**Câu 5.** Mọi MCP Server đều bắt buộc trả SSE khi GET `/mcp`?  
**Trả lời:** Không. Khả năng GET SSE phụ thuộc transport/phiên bản triển khai; một server có thể từ chối theo đặc tả.

**Câu 6.** Tool xử lý 90 giây, proxy idle timeout 60 giây, không có event nào. Chỉ tắt buffering có đủ không?  
**Trả lời:** Không. Tắt buffering chỉ giúp chuyển event đang có. Cần thay giới hạn timeout hợp lệ, có streaming/heartbeat đúng giao thức hoặc thiết kế tác vụ dài theo cách khác.

**Câu 7.** Sau timeout, client có nên gửi lại lệnh chuyển tiền/hủy đơn ngay?  
**Trả lời:** Không nên tự động. Timeout không chứng minh backend chưa thực thi. Cần xác minh trạng thái và dùng cơ chế idempotency phù hợp trước khi retry.

## Ghi nhớ

Trong mô hình **Spring AI MCP Server qua HTTP**, reverse proxy phải **chuyển tiếp JSON và SSE đúng thời điểm**, giữ nguyên header/session cần thiết, chọn timeout theo workload và giới hạn của **tất cả** các tầng mạng. Với Nginx, `proxy_buffering off` là điểm quan trọng cho streaming; `proxy_read_timeout` chỉ xử lý một loại chờ và không thay thế cấu hình client, ingress hay load balancer. Kiểm tra bằng MCP Client thật, so sánh đường trực tiếp và đường proxy, đồng thời duy trì HTTPS, xác thực, phân quyền và retry an toàn.

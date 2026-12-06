# RPC đơn lẻ, streaming và lựa chọn thời gian chờ

## 1. Vì sao một RPC có thể chạy lâu hơn timeout?

Nginx có thể đứng trước một dịch vụ gRPC để định tuyến lời gọi từ client tới một hay nhiều backend:

~~~mermaid
flowchart LR
    C["gRPC client"] -->|"HTTP/2 + gRPC"| N["Nginx\nHTTP/2 listener"]
    N -->|"gRPC over HTTP/2"| A["gRPC backend"]
    A --> S["Application / database"]
~~~

Một lời gọi RPC có thể là unary (một request, một response), server streaming (một request, nhiều response), client streaming (nhiều request, một response) hoặc bidirectional streaming (hai phía gửi nhiều message).

Các kiểu RPC có nhịp truyền dữ liệu và thời gian chờ khác nhau. Unary có thể đợi backend xử lý trong nhiều giây trước khi có response. Server stream có thể sống hàng phút nếu server gửi message định kỳ. Bidi stream có thể có những giai đoạn chỉ một phía phát dữ liệu.

Nginx gRPC module có các directive như `grpc_connect_timeout`, `grpc_send_timeout` và `grpc_read_timeout`. Chúng chủ yếu kiểm soát **khoảng chờ ở các giai đoạn I/O**, không đồng nghĩa với deadline tổng của một RPC theo nghiệp vụ.

Nếu đặt `grpc_read_timeout 10s`, điều đó không có nghĩa mọi RPC phải hoàn tất trong 10 giây. Nếu backend gửi dữ liệu đều đặn, một stream có thể kéo dài hơn 10 giây. Ngược lại, một RPC mới chạy 5 giây có thể bị timeout nếu Nginx không nhận được dữ liệu response trong khoảng thời gian cấu hình.

Bài thuộc chương **gRPC** của mô-đun **NETWORK_PROXY_NGINX**: thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS; đồng thời liên hệ cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt unary, server streaming, client streaming và bidirectional streaming.
2. Giải thích vai trò của `grpc_connect_timeout`, `grpc_send_timeout` và `grpc_read_timeout`.
3. Phân biệt timeout giữa các thao tác I/O với **RPC deadline/total deadline**.
4. Hiểu metadata `grpc-timeout`, cancellation và deadline propagation.
5. Phân biệt HTTP/2 PING, gRPC message và application heartbeat.
6. Cấu hình Nginx `grpc_pass`, HTTP/2 frontend, upstream, TLS và logging.
7. Hiểu vì sao HTTP status 200 chưa đủ chứng minh RPC thành công; cần kiểm tra `grpc-status` ở trailers.
8. Đánh giá retry, idempotency, streaming và khả năng hủy công việc khi deadline hết hạn.
9. Thực hành bằng Nginx, Node.js gRPC server và `grpcurl` để so sánh RPC chậm với stream có tiến triển đều.

## 2. Bốn kiểu RPC và hình dạng luồng dữ liệu

gRPC định nghĩa service và method trong Protocol Buffers. Ví dụ:

~~~protobuf
syntax = "proto3";

package timing;

service Timing {
  rpc UnaryDelay(DelayRequest) returns (DelayReply);
  rpc ServerStream(DelayRequest) returns (stream DelayReply);
  rpc ClientStream(stream DelayRequest) returns (DelayReply);
  rpc Bidi(stream DelayRequest) returns (stream DelayReply);
}

message DelayRequest {
  uint32 delay_ms = 1;
  uint32 interval_ms = 2;
  uint32 count = 3;
  string text = 4;
}

message DelayReply {
  string message = 1;
  uint32 sequence = 2;
}
~~~

### 2.1. Unary RPC: một request, một response

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as gRPC server
    C->>S: Unary request
    Note over S: Xử lý nghiệp vụ / chờ dependency
    S-->>C: Một response
    Note over C,S: RPC kết thúc với grpc-status trong trailers
~~~

Ví dụ: tra cứu đơn hàng, lấy hồ sơ người dùng, xác nhận giao dịch. Unary RPC có thể im lặng trong suốt thời gian backend xử lý. Nếu server chưa gửi response headers/message trong khoảng `grpc_read_timeout`, Nginx có thể kết thúc lời gọi trước khi application deadline của client hết hạn.

### 2.2. Server streaming: một request, nhiều response

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as gRPC server
    C->>S: Một request
    S-->>C: Message 1
    S-->>C: Message 2
    S-->>C: Message 3
    Note over C,S: Stream có thể kéo dài qua nhiều chu kỳ timeout
    S-->>C: Trailers + grpc-status
~~~

Ví dụ: nhận sự kiện, kết quả lớn theo từng phần, cập nhật trạng thái tiến trình. Nếu server gửi một message mỗi 4 giây và `grpc_read_timeout` là 15 giây, stream có thể kéo dài lâu hơn 15 giây. Nếu server ngừng gửi trong 20 giây, timeout đọc có thể kích hoạt dù stream chưa có ý định kết thúc.

### 2.3. Client streaming: nhiều request, một response

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as gRPC server
    C->>S: Message 1
    C->>S: Message 2
    C->>S: Message 3
    C->>S: Half-close request stream
    Note over S: Tổng hợp / xử lý
    S-->>C: Một response
    S-->>C: Trailers + grpc-status
~~~

Ví dụ: gửi nhiều điểm đo, tải dữ liệu theo lô hoặc tổng hợp các phần dữ liệu. Trong giai đoạn client gửi, Nginx phải chuyển request message tới upstream. `grpc_send_timeout` liên quan khoảng chờ giữa các lần ghi dữ liệu request tới server. Sau khi client kết thúc stream, server có thể xử lý lâu trước response; khi đó `grpc_read_timeout` mới là timeout quan trọng.

### 2.4. Bidirectional streaming: nhiều message hai chiều

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as gRPC server
    C->>S: Message A
    S-->>C: Reply A
    C->>S: Message B
    C->>S: Message C
    S-->>C: Reply B
    S-->>C: Reply C
    Note over C,S: Hai luồng message độc lập trong cùng RPC
    C->>S: Half-close request stream
    S-->>C: Trailers + grpc-status
~~~

Ví dụ: điều khiển thiết bị, đồng bộ trạng thái hoặc truyền dữ liệu realtime. Trong bidi streaming, một phía có thể tạm thời không gửi message trong khi phía kia vẫn hoạt động. Phải xác định **timeout đang bảo vệ chiều I/O nào** và liệu khoảng im lặng đó có hợp lệ theo giao thức ứng dụng.

| Kiểu RPC | Request từ client | Response từ server | Điểm có thể chờ lâu |
| --- | --- | --- | --- |
| Unary | Một message | Một message | Backend xử lý trước response. |
| Server streaming | Một message | Nhiều message | Khoảng nghỉ giữa các response message. |
| Client streaming | Nhiều message | Một response | Upload request; xử lý sau khi client half-close. |
| Bidirectional streaming | Nhiều message | Nhiều message | Một hoặc cả hai chiều có thể tạm ngừng phát message. |

**Loại RPC quyết định mô hình dữ liệu; deadline quyết định tổng ngân sách thời gian; timeout của Nginx bảo vệ các khoảng I/O cụ thể.** Ba khái niệm cần được thiết kế cùng nhau.

## 3. gRPC chạy trên HTTP/2

gRPC thông thường dùng HTTP/2 làm transport. Một lời gọi method có đường dẫn dạng:

~~~text
/timing.Timing/UnaryDelay
~~~

Request có thể mang các pseudo-header HTTP/2 như:

~~~text
:method: POST
:scheme: https
:path: /timing.Timing/UnaryDelay
:authority: grpc.example.com
content-type: application/grpc
te: trailers
grpc-timeout: 15000m
~~~

Các message gRPC được đóng khung bên trong HTTP/2 DATA frames. Khi RPC kết thúc, server thường gửi trailers chứa `grpc-status` và có thể có `grpc-message` hoặc metadata khác.

Một response thành công có thể có:

~~~text
:status: 200
content-type: application/grpc
...
grpc-status: 0
~~~

**HTTP 200 không tự nó có nghĩa RPC thành công.** gRPC client phải đọc `grpc-status` trong trailers. Một RPC có thể kết thúc với HTTP 200 nhưng `grpc-status: 4` (DEADLINE_EXCEEDED), `grpc-status: 14` (UNAVAILABLE) hoặc mã lỗi ứng dụng khác.

### 3.1. HTTP status và gRPC status khác nhau

| Tín hiệu | Lớp | Ý nghĩa |
| --- | --- | --- |
| HTTP/2 `:status: 200` | HTTP transport | HTTP response được trả về; chưa kết luận RPC thành công. |
| `grpc-status: 0` | gRPC | RPC kết thúc thành công. |
| `grpc-status: 4` | gRPC | DEADLINE_EXCEEDED. |
| `grpc-status: 14` | gRPC | UNAVAILABLE. |
| HTTP 502/503/504 do proxy tạo | HTTP/proxy | Có thể là lỗi kết nối hoặc xử lý transport trước khi nhận trailers hợp lệ. |

Nếu Nginx timeout khi chờ upstream, nó có thể tạo HTTP 504 thay vì nhận trailers kết thúc RPC từ application. gRPC client có thể biểu diễn trường hợp này như lỗi transport hoặc ánh xạ HTTP status theo thư viện. Không nhầm nó với `grpc-status` do server ứng dụng chủ động trả về.

### 3.2. Trailers quan trọng với streaming

Server streaming không hoàn tất chỉ vì client đã nhận message cuối mà server dự kiến gửi. Client còn cần trailers và trạng thái cuối cùng. Nếu stream bị cắt trước trailers, client có thể nhận một số message rồi vẫn kết thúc RPC bằng lỗi.

Điều này quan trọng với xử lý dữ liệu theo từng phần: **nhận được một phần response không chứng minh toàn bộ stream đã thành công**. Ứng dụng phải xử lý trạng thái cuối cùng, resume hoặc deduplicate nếu cần.

## 4. Ba timeout chính của Nginx gRPC module

Ví dụ:

~~~nginx
location /timing.Timing/ {
    grpc_pass grpc://grpc_backend;

    grpc_connect_timeout 3s;
    grpc_send_timeout 15s;
    grpc_read_timeout 30s;
}
~~~

| Directive | Giai đoạn | Ý nghĩa |
| --- | --- | --- |
| `grpc_connect_timeout` | Nginx mở kết nối tới gRPC upstream | Giới hạn thời gian thiết lập kết nối. |
| `grpc_send_timeout` | Nginx ghi request tới gRPC upstream | Khoảng chờ giữa các lần ghi liên tiếp tới upstream. |
| `grpc_read_timeout` | Nginx đọc response từ gRPC upstream | Khoảng chờ giữa các lần đọc liên tiếp từ upstream. |

Các giá trị mặc định của những directive này thường là 60 giây. Hãy xác minh theo phiên bản Nginx đang triển khai và cấu hình được kế thừa ở các context.

### 4.1. grpc_connect_timeout

Directive này liên quan giai đoạn kết nối TCP/TLS tới peer upstream. Nó không giới hạn thời gian server xử lý RPC sau khi kết nối thành công.

Ví dụ:

~~~nginx
grpc_connect_timeout 2s;
~~~

Nếu backend không lắng nghe cổng, kết nối có thể bị từ chối nhanh. Nếu firewall drop gói, Nginx có thể phải chờ đến timeout. DNS không phân giải được, route sai hoặc namespace mạng cũng có thể khiến upstream không thể kết nối; cần xem error log để phân loại.

### 4.2. grpc_send_timeout

`grpc_send_timeout` giới hạn khoảng chờ giữa các lần ghi liên tiếp khi Nginx gửi request tới gRPC server. Nó không có nghĩa toàn bộ client stream phải được gửi xong trong đúng số giây đó.

Một client-streaming RPC truyền một message mỗi 3 giây có thể kéo dài vài phút mà không vi phạm `grpc_send_timeout 10s`, nếu Nginx có thể ghi dữ liệu tiếp theo trong khoảng cho phép.

Nếu server không đọc request, socket bị backpressure và Nginx không thể ghi dữ liệu tiếp trong thời gian cấu hình, timeout có thể xảy ra. Đây là vấn đề chiều request Nginx → upstream, không phải server xử lý response quá lâu.

### 4.3. grpc_read_timeout

`grpc_read_timeout` giới hạn khoảng chờ giữa các lần đọc liên tiếp từ gRPC upstream. Đây là directive dễ gây ngắt server-streaming hoặc unary RPC khi server im lặng.

Ví dụ:

~~~nginx
grpc_read_timeout 10s;
~~~

- Unary server chờ 8 giây rồi mới trả response: có thể timeout nếu Nginx chưa nhận dữ liệu upstream trong hơn 10 giây.
- Server stream gửi một message mỗi 4 giây: có thể chạy lâu hơn 10 giây.
- Server stream gửi một message rồi im lặng 20 giây: có thể bị timeout sau khoảng 10 giây im lặng.
- Bidi stream có message client gửi liên tục nhưng server không trả gì: chiều client → server đang hoạt động không nhất thiết reset timeout đọc từ server.

**Đây là idle/gap timeout, không phải tổng deadline của RPC.**

### 4.4. Một RPC có thể kéo dài hơn timeout

Giả sử `grpc_read_timeout 5s`:

~~~text
t=0s    Server gửi message 1
t=2s    Server gửi message 2
t=4s    Server gửi message 3
t=6s    Server gửi message 4
...
t=20s   Server gửi message 11 và kết thúc
~~~

Tổng thời gian 20 giây lớn hơn 5 giây, nhưng mỗi khoảng nghỉ chỉ 2 giây. Stream có thể hoàn tất.

Ngược lại:

~~~text
t=0s    Server gửi message 1
t=1s    Server chưa gửi message mới
t=2s    Chưa có dữ liệu
...
t=5s    Hết khoảng chờ đọc
t=9s    Server dự định gửi message 2
~~~

Nginx có thể đã kết thúc stream trước khi message thứ hai tới.

## 5. RPC deadline: giới hạn tổng thời gian theo nghiệp vụ

Một **deadline** là thời điểm cuối cùng mà client muốn RPC hoàn tất. Nó khác idle timeout vì deadline tính từ thời điểm bắt đầu lời gọi, kể cả khi message vẫn được truyền đều.

Ví dụ client đặt deadline 8 giây:

~~~text
t=0s    RPC bắt đầu; deadline tại t=8s
t=2s    Server trả message
t=4s    Server trả message
t=6s    Server trả message
t=8s    Deadline hết hạn nếu RPC chưa hoàn tất
~~~

Dù server có gửi message mỗi 2 giây và Nginx không vượt `grpc_read_timeout 5s`, client vẫn có thể kết thúc RPC khi deadline 8 giây hết hạn.

### 5.1. Deadline được đặt ở client API

Các gRPC client library thường cung cấp deadline hoặc timeout trong API. Ví dụ khái niệm:

~~~javascript
const deadline = new Date(Date.now() + 8000);

client.unaryDelay(
  { delayMs: 15000 },
  new grpc.Metadata(),
  { deadline },
  (error, response) => {
    if (error) {
      console.error("RPC failed:", error.code, error.details);
      return;
    }
    console.log(response);
  }
);
~~~

Đây là ví dụ cho gRPC JavaScript client được tạo từ service definition; tên method/field cần khớp code sinh ra hoặc dynamic loader. Thư viện và ngôn ngữ khác có cú pháp riêng. Deadline thường được biểu diễn trong API như một thời điểm tuyệt đối, dù giá trị truyền trên wire là một thời lượng còn lại.

**Đặt deadline ở client không tự đảm bảo backend dừng công việc.** Khi client hủy RPC, server và các dependency phía sau cần xử lý cancellation để dừng truy vấn hoặc tác vụ khi có thể.

### 5.2. Metadata grpc-timeout

Trên wire, gRPC có thể biểu diễn thời lượng còn lại bằng metadata `grpc-timeout`. Ví dụ:

~~~text
grpc-timeout: 15000m
~~~

Giá trị trên biểu thị 15.000 milliseconds (15 giây). Đơn vị có thể là:

| Ký hiệu | Đơn vị |
| --- | --- |
| `H` | Giờ |
| `M` | Phút |
| `S` | Giây |
| `m` | Milliseconds |
| `u` | Microseconds |
| `n` | Nanoseconds |

Giá trị wire được giới hạn độ dài theo giao thức; client library chịu trách nhiệm tạo giá trị hợp lệ và xử lý thời gian còn lại. Thông thường không nên tự ghép `grpc-timeout` thủ công trong Nginx config. Đặt deadline bằng API gRPC để thư viện quản lý và truyền đúng metadata.

Nginx gRPC proxy chuyển tiếp giao thức/metadata, nhưng `grpc_read_timeout` không trở thành RPC deadline chỉ vì request có `grpc-timeout`. Nginx không tự thay thế logic deadline/cancellation của gRPC runtime.

### 5.3. Deadline propagation qua nhiều service

~~~mermaid
flowchart LR
    C["Client\nDeadline 8s"] --> A["API Gateway\nCòn 8s"]
    A --> B["Order Service\nCòn 6s"]
    B --> D["Inventory Service\nCòn 3s"]
    D --> E["Database"]
~~~

Nếu một API gọi tiếp nhiều service, nên truyền **ngân sách thời gian còn lại** thay vì mỗi service tự đặt một timeout mới dài hơn deadline ban đầu.

Ví dụ:

- Client đặt deadline 8 giây.
- Gateway đã dùng 2 giây, còn khoảng 6 giây.
- Order service gọi inventory với deadline còn lại phù hợp.
- Inventory không nên bắt đầu một công việc có thể kéo dài 10 giây khi toàn bộ request chỉ còn 3 giây.

Nhiều gRPC library có cơ chế truyền deadline/cancellation theo ngữ cảnh, nhưng hành vi cụ thể tùy ngôn ngữ và API. Phải xác minh trong runtime đang dùng; không giả định Nginx tự tính lại deadline cho mọi downstream call.

### 5.4. Nginx timeout và client deadline phải phối hợp

Một thiết kế minh họa:

~~~text
Client RPC deadline:              20s
Application processing budget:   16s
Nginx grpc_read_timeout (idle):    25s
Outer load balancer deadline:     23s
~~~

Các số chỉ để minh họa quan hệ. Vì `grpc_read_timeout` là idle timeout, nó có thể cho phép stream kéo dài hơn 25 giây nếu message tiếp tục đến. Deadline của client/ứng dụng vẫn là giới hạn tổng.

Nếu client deadline 20 giây nhưng Nginx read timeout 5 giây và server không gửi dữ liệu trong 6 giây đầu, Nginx có thể cắt RPC trước khi client deadline hết hạn. Ngược lại, Nginx có thể chờ lâu hơn client; client hết deadline và hủy stream trước khi Nginx hết idle timeout.

**Chọn timeout theo hai câu hỏi riêng:** server được phép im lặng tối đa bao lâu giữa dữ liệu? Và toàn bộ RPC được phép kéo dài tối đa bao lâu?

## 6. Cancellation khi deadline hết hạn

Khi deadline hết hạn, gRPC client thường hủy RPC. Trên HTTP/2, việc hủy stream được biểu diễn bằng reset/cancellation ở tầng stream, không nhất thiết đóng toàn bộ HTTP/2 connection.

Một server cần quan sát cancellation:

- Hủy truy vấn database nếu driver hỗ trợ.
- Hủy HTTP request tới dependency.
- Dừng timer và công việc nền liên quan.
- Giải phóng buffer, subscription và tài nguyên.
- Không tiếp tục tạo side effect sau khi client không còn chờ, trừ khi nghiệp vụ yêu cầu xử lý bền vững.

Nếu server bỏ qua cancellation, client có thể đã báo deadline exceeded nhưng backend vẫn tiếp tục tiêu thụ CPU, database connection và worker slot.

### 6.1. Cancellation không đồng nghĩa rollback

Một RPC tạo đơn hàng có thể đã commit dữ liệu trước khi client deadline hết hạn. Client không nhận được response nên không biết kết quả. Khi retry, ứng dụng có thể tạo đơn hàng thứ hai nếu không có idempotency key hoặc cơ chế tra cứu trạng thái.

Vì vậy:

- Deadline giới hạn thời gian chờ.
- Cancellation yêu cầu dừng công việc có thể dừng.
- Transaction/rollback phụ thuộc semantics ứng dụng và database.
- Idempotency/deduplication xử lý trường hợp kết quả không rõ ràng.

Không suy rằng client nhận `DEADLINE_EXCEEDED` thì chắc chắn backend chưa thực hiện nghiệp vụ.

## 7. HTTP/2 PING, gRPC message và heartbeat ứng dụng

Một gRPC stream có thể không có message trong một khoảng thời gian. Có ba cơ chế thường bị nhầm:

| Cơ chế | Tầng | Tác dụng | Có phải response message của RPC? |
| --- | --- | --- | --- |
| HTTP/2 PING | HTTP/2 connection | Kiểm tra/duy trì trạng thái connection ở transport. | Không. |
| gRPC application message | Stream/RPC | Dữ liệu request/response do service định nghĩa. | Có. |
| Application heartbeat message | Giao thức ứng dụng chạy trong gRPC stream | Báo tiến triển, trạng thái hoặc giữ hoạt động theo hợp đồng service. | Có, nếu được định nghĩa trong proto. |

HTTP/2 PING có thể hữu ích để phát hiện connection không còn đáp ứng, nhưng không nên giả định nó tương đương với một gRPC response message hoặc chắc chắn reset mọi idle timeout theo stream. `grpc_read_timeout` theo dõi thao tác đọc dữ liệu từ upstream; hãy kiểm thử hành vi thực tế của phiên bản Nginx và transport thay vì dựa vào PING connection-level.

### 7.1. Heartbeat message cho server streaming

Nếu stream có thể hợp lệ khi không có event nghiệp vụ, service có thể định nghĩa message heartbeat rõ ràng:

~~~protobuf
message StreamEvent {
  oneof payload {
    OrderUpdated order_updated = 1;
    Heartbeat heartbeat = 2;
  }
}

message Heartbeat {
  int64 sent_at_unix_ms = 1;
}
~~~

Server gửi heartbeat message theo chu kỳ ngắn hơn idle timeout ngắn nhất trong đường đi. Client phân biệt heartbeat với event nghiệp vụ và không hiển thị heartbeat như dữ liệu người dùng.

Không thêm heartbeat một cách máy móc cho mọi RPC. Unary call không thể gửi nhiều response heartbeat nếu contract chỉ cho phép một response; hãy dùng deadline và tiến trình ở application/backend. Với server/bidi streaming, heartbeat có thể là một phần của schema nếu hợp đồng service cần.

### 7.2. Heartbeat phải có tiến triển ở chiều upstream

Với server streaming, response heartbeat do server gửi tạo dữ liệu upstream → Nginx và giúp tránh khoảng im lặng đọc quá dài.

Với client streaming, client gửi request message liên tục không bảo đảm reset `grpc_read_timeout` vì timeout đọc áp dụng chiều upstream. Server phải trả response (nếu contract cho phép) hoặc client phải thiết kế RPC/stream phù hợp với nhu cầu phản hồi.

Với bidi streaming, hai phía có thể gửi độc lập; cần định nghĩa heartbeat/ACK theo từng chiều nếu yêu cầu liveness hai chiều.

## 8. Cấu hình Nginx làm reverse proxy gRPC

### 8.1. gRPC frontend cần HTTP/2

gRPC thông thường yêu cầu HTTP/2. Một HTTPS server block:

~~~nginx
server {
    listen 443 ssl http2;
    server_name grpc.example.com;

    ssl_certificate     /etc/nginx/tls/grpc.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc.key;

    location / {
        grpc_pass grpc://grpc_backend;

        grpc_connect_timeout 3s;
        grpc_send_timeout 15s;
        grpc_read_timeout 45s;
    }
}
~~~

Cú pháp bật HTTP/2 phụ thuộc phiên bản Nginx. Ở các bản mới, directive `http2 on;` có thể được dùng trong server context cùng listener SSL; cú pháp `listen ... http2` phổ biến ở các bản cũ hơn và có thể đã bị đánh dấu deprecated ở phiên bản mới. Kiểm tra tài liệu đúng phiên bản trước khi triển khai.

Nếu client kết nối qua TLS, ALPN cần thương lượng HTTP/2. Một endpoint HTTPS chỉ hỗ trợ HTTP/1.1 không đủ để phục vụ gRPC native thông thường.

### 8.2. Định nghĩa upstream và location

~~~nginx
upstream grpc_backend {
    server 10.0.2.21:50051;
    server 10.0.2.22:50051;
}

server {
    listen 443 ssl http2;
    server_name grpc.example.com;

    ssl_certificate     /etc/nginx/tls/grpc.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc.key;

    location /inventory.Inventory/ {
        grpc_pass grpc://grpc_backend;

        grpc_connect_timeout 3s;
        grpc_send_timeout 20s;
        grpc_read_timeout 60s;
    }
}
~~~

Đường dẫn RPC có dạng `/package.Service/Method`, nên location có thể match prefix package/service. Nginx chuyển tiếp gRPC method tương ứng tới backend.

Địa chỉ `10.0.2.21` và `10.0.2.22` chỉ là ví dụ. Các peer cần thực sự chạy gRPC trên HTTP/2 và cùng tương thích service/method, schema, authentication và version.

### 8.3. Không dùng proxy_pass cho gRPC native

Với gRPC module, dùng:

~~~nginx
grpc_pass grpc://grpc_backend;
~~~

Không thay bằng `proxy_pass http://grpc_backend;` và mong Nginx tự hiểu gRPC framing/trailers/HTTP2. HTTP proxy module và gRPC proxy module có directive riêng.

`grpc_pass` nhận upstream gRPC qua scheme phù hợp. `grpc://` dùng gRPC không TLS ở chặng upstream; `grpcs://` dùng TLS tới backend.

### 8.4. Chuyển tiếp metadata

Nginx gRPC module có directive `grpc_set_header` để đặt header gửi tới upstream:

~~~nginx
location /inventory.Inventory/ {
    grpc_pass grpc://grpc_backend;
    grpc_set_header Host $host;
}
~~~

Không dùng `proxy_set_header` trong location gRPC như thể đó là cùng module. Kiểm tra header/metadata được truyền theo chính sách ứng dụng; không ghi access token hoặc dữ liệu nhạy cảm vào log.

## 9. TLS phía client và TLS phía gRPC upstream

Có thể có hai chặng TLS độc lập:

~~~mermaid
flowchart LR
    C["gRPC client"] -->|"TLS + HTTP/2"| N["Nginx"]
    N -->|"grpcs:// + HTTP/2"| B["gRPC backend"]
~~~

TLS client → Nginx dùng `ssl_certificate`/`ssl_certificate_key` của server block. TLS Nginx → gRPC backend dùng các directive `grpc_ssl_*` của gRPC module.

Ví dụ:

~~~nginx
location /inventory.Inventory/ {
    grpc_pass grpcs://inventory.internal.example:50051;

    grpc_ssl_server_name on;
    grpc_ssl_name inventory.internal.example;

    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
    grpc_ssl_verify_depth 2;

    grpc_read_timeout 60s;
}
~~~

Ý nghĩa:

- `grpc_ssl_server_name on` bật gửi SNI tới backend TLS.
- `grpc_ssl_name` đặt tên dùng cho SNI/hostname verification.
- `grpc_ssl_verify on` bật xác minh certificate upstream.
- `grpc_ssl_trusted_certificate` cung cấp CA tin cậy cho việc xác minh.
- `grpc_ssl_verify_depth` giới hạn độ sâu chain theo cấu hình.

Không dùng `proxy_ssl_*` thay cho `grpc_ssl_*` trong một location dùng `grpc_pass`. TLS upstream gRPC có directive riêng.

Mặc định việc gửi SNI và verify certificate upstream có thể không được bật theo cấu hình mong muốn. **Mã hóa TLS không tự chứng minh Nginx đang nói chuyện với đúng backend**; hãy cấu hình trust và hostname verification tường minh khi cần bảo vệ danh tính peer.

## 10. Chọn timeout theo loại RPC

Không có một bộ timeout chung tối ưu cho mọi RPC. Hãy bắt đầu từ hành vi ứng dụng.

| Loại RPC | Hành vi thời gian | Cấu hình cần quan tâm |
| --- | --- | --- |
| Unary đọc nhanh | Một response, thời gian xử lý tương đối ngắn. | Deadline client/app, connect/read timeout. |
| Unary tính toán nặng | Backend có thể im lặng trước response. | Deadline tổng và `grpc_read_timeout` đủ cho khoảng chờ hợp lệ. |
| Server streaming có event đều | Nhiều response message liên tục. | `grpc_read_timeout` lớn hơn khoảng nghỉ tối đa giữa message; heartbeat nếu cần. |
| Server streaming thưa event | Có thể không có dữ liệu trong thời gian dài. | Idle timeout mọi hop, heartbeat message hoặc policy reconnect. |
| Client streaming upload | Client gửi nhiều request message. | `grpc_send_timeout`, flow control, client deadline và server processing budget. |
| Bidi streaming | Hai chiều độc lập, có thể im lặng theo từng phía. | Read/send gap timeout, heartbeat/ACK, stream lifetime và cancellation. |

### 10.1. Unary RPC

Giả sử client deadline 15 giây, backend xử lý 8 giây. Nếu `grpc_read_timeout` là 5 giây và server chưa gửi response trong thời gian đó, Nginx có thể timeout sớm.

Cấu hình read 20 giây có thể cho phép khoảng chờ 8 giây, nhưng client deadline vẫn nên được đặt theo SLO. Nếu client chỉ chờ 6 giây, backend không nên tiếp tục tính toán trong 8 giây mà không có cancellation.

### 10.2. Server streaming

Giả sử server gửi message mỗi 10 giây, tổng stream 10 phút. `grpc_read_timeout 15s` có thể phù hợp nếu không có tầng khác có idle timeout ngắn hơn.

Nếu server có thể không có event trong 1 phút, phải quyết định:

- Đây là khoảng im lặng hợp lệ? Khi đó dùng heartbeat message hoặc tăng idle timeout.
- Stream không cần sống khi không có event? Khi đó chủ động kết thúc và reconnect khi cần.
- Có hard lifetime cho stream? Khi đó quản lý riêng ở ứng dụng/client.

### 10.3. Client streaming

Client gửi request message mỗi 2 giây trong 1 phút. `grpc_send_timeout 10s` không có nghĩa tổng upload phải kết thúc trong 10 giây. Tuy nhiên client deadline tổng có thể kết thúc RPC trước phút thứ nhất; `grpc_connect_timeout` không liên quan sau khi kết nối đã được thiết lập.

### 10.4. Bidirectional streaming

Nếu client gửi message liên tục nhưng server không phản hồi, Nginx có thể hết `grpc_read_timeout`. Nếu server gửi message liên tục nhưng client không gửi, `grpc_send_timeout` không nhất thiết hết hạn chỉ vì không có request mới; nó liên quan thao tác ghi đang chờ. Hãy phân biệt **không có dữ liệu cần gửi** với **có dữ liệu cần ghi nhưng bị backpressure**.

## 11. Retry và idempotency cho gRPC

Nginx gRPC module có các directive retry tương ứng như:

~~~nginx
location /inventory.Inventory/ {
    grpc_pass grpc://grpc_backend;

    grpc_next_upstream error timeout;
    grpc_next_upstream_tries 2;
    grpc_next_upstream_timeout 3s;
}
~~~

Các directive này kiểm soát điều kiện và giới hạn khi Nginx có thể chuyển RPC sang upstream peer khác. Hành vi cụ thể phụ thuộc trạng thái request/response và phiên bản. Nginx không thể retry một RPC tùy ý sau khi đã gửi response tới client.

### 11.1. Retry không đồng nghĩa request chưa được xử lý

Giả sử Nginx gửi một RPC tạo giao dịch tới backend A:

1. Backend A nhận request.
2. A ghi giao dịch thành công.
3. Kết nối bị đứt trước khi Nginx nhận trailers.
4. Nginx thử lại trên backend B.
5. Backend B cũng tạo giao dịch.

Kết quả có thể là giao dịch trùng lặp dù client chỉ gửi một RPC.

Đối với RPC có side effect, cần:

- Idempotency key hoặc request ID ổn định.
- Deduplication ở backend hoặc datastore.
- Quy tắc xác định kết quả khi response bị mất.
- Chỉ retry theo policy được kiểm thử.
- Phân biệt method đọc và method ghi.

Không bật retry cho mọi lỗi một cách mù quáng. gRPC client cũng có thể có retry policy riêng; nhiều tầng retry chồng nhau có thể nhân số lần gọi và tạo retry storm.

### 11.2. Streaming khó retry hơn unary

Một server stream đã gửi một số message rồi mất kết nối không thể đơn giản bắt đầu lại từ đầu mà client không nhận message trùng. Một bidi stream đã trao đổi trạng thái ở cả hai phía càng khó khôi phục.

Nếu cần resume, schema ứng dụng nên có sequence ID, cursor hoặc event ID; server hỗ trợ replay từ vị trí đã xác nhận. Nginx không tự lưu trạng thái message để tiếp tục stream trên backend khác.

## 12. Flow control và backpressure

HTTP/2 và gRPC có flow control ở cấp connection/stream. Nếu client đọc chậm hoặc server gửi nhanh, flow control có thể làm việc truyền bị tạm dừng.

Điều này có thể khiến:

- Nginx đọc response từ upstream chậm hơn.
- Server bị backpressure và ngừng ghi.
- Một khoảng chờ đọc/ghi vượt timeout.
- Buffer hoặc queue ở application tăng.
- RPC bị deadline/cancel trong khi vẫn có message chưa được tiêu thụ.

Không xử lý bằng cách chỉ tăng mọi timeout. Cần kiểm tra kích thước message, tốc độ consumer, concurrency, queue limit, streaming API và flow control của client/server.

### 12.1. Message lớn và kích thước request

Một gRPC message lớn có thể cần nhiều HTTP/2 DATA frames. Nginx gRPC module có buffer/đường truyền riêng; giới hạn kích thước message ở gRPC library, giới hạn request body và memory ở proxy là những lớp khác nhau.

Đặt `client_max_body_size` không nên được coi là cách duy nhất kiểm soát mọi gRPC message trong HTTP/2. Hãy kiểm tra giới hạn message của client/server, Nginx module, buffer, memory và cách HTTP/2 framing được xử lý theo phiên bản.

### 12.2. Không dùng heartbeat để che consumer chậm

Nếu client không đọc message và server bị backpressure, gửi heartbeat thêm có thể không giải quyết vấn đề; nó có thể còn làm queue lớn hơn. Heartbeat dùng để phân biệt idle hợp lệ với peer chết, không thay thế capacity planning hoặc flow control.

## 13. Logging và quan sát RPC

Nginx có thể ghi thời gian và upstream peer:

~~~nginx
log_format grpc_trace
    'time=$time_iso8601 host=$host request="$request" '
    'status=$status request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time"';

server {
    listen 443 ssl http2;
    server_name grpc.example.com;

    access_log /var/log/nginx/grpc-access.log grpc_trace;
    error_log /var/log/nginx/grpc-error.log info;

    location / {
        grpc_pass grpc://grpc_backend;
        grpc_read_timeout 45s;
    }
}
~~~

Đây là mẫu log/route minh họa; upstream `grpc_backend` và certificate phải được định nghĩa đúng trong cấu hình hiệu lực.

| Trường | Ý nghĩa | Không thể kết luận |
| --- | --- | --- |
| `$status` | HTTP status Nginx gửi phía client. | Không phải gRPC status code cuối cùng trong trailers. |
| `$request_time` | Thời gian request tồn tại tới khi access log được ghi. | Không phải deadline do Nginx thực thi. |
| `$upstream_addr` | Peer được chọn/liên hệ. | Không nói RPC method đã hoàn tất nghiệp vụ. |
| `$upstream_status` | Status HTTP upstream theo lần thử. | Không thay thế `grpc-status` trong trailers. |
| `$upstream_connect_time` | Thời gian kết nối upstream. | Không phải thời gian server xử lý. |
| `$upstream_header_time` | Thời gian nhận response headers upstream. | Không phải thời gian đến trailers cuối cùng. |
| `$upstream_response_time` | Thời gian upstream response theo cách đo module. | Không phải latency của từng message hoặc từng stream event. |

Access log thường chỉ được ghi khi request/stream kết thúc. Với server streaming kéo dài nhiều phút, bạn có thể không thấy access log cho đến khi stream đóng. Cần thêm telemetry ở application: RPC method, gRPC status, deadline remaining, cancellation, message count, stream duration và trace ID.

### 13.1. HTTP 200 nhưng RPC lỗi

Nếu log Nginx ghi HTTP 200, vẫn cần xem gRPC client/server metrics để biết trailers có `grpc-status: 0` hay không. Một RPC có thể kết thúc với status lỗi ở tầng gRPC nhưng HTTP transport vẫn là 200.

Nếu Nginx trả HTTP 504 trước khi nhận trailers, hãy đối chiếu error log và upstream timing; không suy status HTTP thành `grpc-status` do ứng dụng trả.

### 13.2. Không log metadata bí mật

gRPC metadata có thể chứa authorization token, session, tenant ID hoặc dữ liệu nhạy cảm. Tránh dump toàn bộ request headers/trailers trong production. Log trace ID, method, status và thời gian đã được chọn lọc; redact credentials và tuân theo retention policy.

## 14. Lab: Nginx proxy tới gRPC server Node.js

Lab tái hiện ba tình huống:

- Unary RPC chờ lâu hơn `grpc_read_timeout` trước khi trả response.
- Server stream gửi message đều đặn, tổng thời gian dài hơn timeout nhưng vẫn hoàn tất.
- Server stream gửi một message rồi im lặng quá lâu và bị ngắt.

Mô hình:

~~~mermaid
flowchart LR
    G["grpcurl client"] -->|"TLS + HTTP/2\n127.0.0.1:18443"| N["Nginx"]
    N -->|"gRPC h2c\n127.0.0.1:50051"| S["Node.js gRPC server"]
~~~

**Điều kiện:** máy Linux lab có Node.js, npm, Nginx, OpenSSL và `grpcurl`; các cổng 18443 và 50051 chưa bị chiếm; có quyền tạo file lab, cài cấu hình Nginx thử nghiệm và reload đúng instance. Các lệnh sau là hướng dẫn người học chạy trong thư mục lab riêng, không tạo file khác trong workspace bài học.

### 14.1. Tạo thư mục và cài package

~~~bash
mkdir -p grpc-timeout-lab
cd grpc-timeout-lab
npm init -y
npm install @grpc/grpc-js @grpc/proto-loader
~~~

Cài `grpcurl` bằng package manager hoặc bản phát hành phù hợp với hệ điều hành. Xác nhận:

~~~bash
grpcurl -help
~~~

### 14.2. Định nghĩa service trong timing.proto

Tạo file `timing.proto`:

~~~protobuf
syntax = "proto3";

package timing;

service Timing {
  rpc UnaryDelay(DelayRequest) returns (DelayReply);
  rpc ServerStream(DelayRequest) returns (stream DelayReply);
  rpc ServerStreamIdle(DelayRequest) returns (stream DelayReply);
  rpc ClientStream(stream DelayRequest) returns (DelayReply);
  rpc Bidi(stream DelayRequest) returns (stream DelayReply);
}

message DelayRequest {
  uint32 delay_ms = 1;
  uint32 interval_ms = 2;
  uint32 count = 3;
  string text = 4;
}

message DelayReply {
  string message = 1;
  uint32 sequence = 2;
}
~~~

### 14.3. Tạo Node.js gRPC server

Tạo file `server.js`:

~~~javascript
const grpc = require("@grpc/grpc-js");
const protoLoader = require("@grpc/proto-loader");

const definition = protoLoader.loadSync("timing.proto", {
  keepCase: false,
  longs: String,
  enums: String,
  defaults: true,
  oneofs: true
});

const timing = grpc.loadPackageDefinition(definition).timing;
const server = new grpc.Server();

function bounded(value, fallback, min, max) {
  const n = Number(value || fallback);
  return Math.min(max, Math.max(min, n));
}

function unaryDelay(call, callback) {
  const delay = bounded(call.request.delayMs, 0, 0, 20000);
  const timer = setTimeout(() => {
    callback(null, {
      message: "unary complete after " + delay + "ms",
      sequence: 1
    });
  }, delay);

  call.on("cancelled", () => clearTimeout(timer));
}

function serverStream(call) {
  const count = bounded(call.request.count, 8, 1, 30);
  const interval = bounded(call.request.intervalMs, 2000, 100, 10000);
  let sequence = 0;

  const timer = setInterval(() => {
    sequence += 1;
    call.write({
      message: "stream chunk " + sequence,
      sequence
    });

    if (sequence >= count) {
      clearInterval(timer);
      call.end();
    }
  }, interval);

  call.on("cancelled", () => clearInterval(timer));
}

function serverStreamIdle(call) {
  call.write({ message: "first message", sequence: 1 });

  const timer = setTimeout(() => {
    call.write({ message: "message after idle gap", sequence: 2 });
    call.end();
  }, 8000);

  call.on("cancelled", () => clearTimeout(timer));
}

function clientStream(call, callback) {
  let count = 0;

  call.on("data", () => {
    count += 1;
  });

  call.on("end", () => {
    callback(null, {
      message: "received " + count + " request messages",
      sequence: count
    });
  });
}

function bidi(call) {
  call.on("data", (request) => {
    call.write({
      message: "echo: " + request.text,
      sequence: request.sequence
    });
  });

  call.on("end", () => call.end());
}

server.addService(timing.Timing.service, {
  unaryDelay,
  serverStream,
  serverStreamIdle,
  clientStream,
  bidi
});

server.bindAsync(
  "127.0.0.1:50051",
  grpc.ServerCredentials.createInsecure(),
  (error, port) => {
    if (error) {
      console.error("gRPC bind failed:", error);
      process.exit(1);
    }
    server.start();
    console.log("gRPC lab server listening on 127.0.0.1:" + port);
  }
);
~~~

Backend dùng gRPC không TLS chỉ vì listener bị giới hạn loopback trong lab. Không chuyển nguyên mô hình h2c này ra mạng production mà không đánh giá trust boundary và yêu cầu TLS.

Chạy:

~~~bash
node server.js
~~~

### 14.4. Tạo CA và certificate cho Nginx frontend

Client lab sẽ kết nối HTTPS/HTTP2 tới Nginx. Tạo CA riêng và certificate có SAN `grpc.lab.test`:

~~~bash
openssl req -x509 -newkey rsa:3072 -nodes \
  -keyout lab-ca.key -out lab-ca.crt -days 7 -sha256 \
  -subj "/CN=gRPC Timeout Lab CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

openssl req -new -newkey rsa:2048 -nodes \
  -keyout grpc-front.key -out grpc-front.csr \
  -subj "/CN=grpc.lab.test"

cat > grpc-front.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:grpc.lab.test
EOF

openssl x509 -req -in grpc-front.csr \
  -CA lab-ca.crt -CAkey lab-ca.key -CAcreateserial \
  -out grpc-front.crt -days 2 -sha256 \
  -extfile grpc-front.ext

chmod 600 lab-ca.key grpc-front.key
~~~

CA và key chỉ dùng trong lab. Không cài root CA này vào trust store production. Cài leaf certificate và private key ở nơi Nginx lab có quyền đọc; không copy private key của CA vào thư mục phục vụ Nginx.

Ví dụ:

~~~bash
sudo install -d -m 755 /etc/nginx/grpc-lab
sudo install -o root -g root -m 644 grpc-front.crt /etc/nginx/grpc-lab/front.crt
sudo install -o root -g root -m 600 grpc-front.key /etc/nginx/grpc-lab/front.key
~~~

### 14.5. Cấu hình Nginx gRPC proxy

Đặt cấu hình trong file được `http` include. Cú pháp listener HTTP/2 tùy phiên bản:

~~~nginx
upstream grpc_lab_backend {
    server 127.0.0.1:50051;
}

server {
    # Cú pháp listen ... http2 phù hợp nhiều bản Nginx cũ.
    listen 127.0.0.1:18443 ssl http2;
    server_name grpc.lab.test;

    ssl_certificate     /etc/nginx/grpc-lab/front.crt;
    ssl_certificate_key /etc/nginx/grpc-lab/front.key;

    access_log /var/log/nginx/grpc-lab-access.log;
    error_log  /var/log/nginx/grpc-lab-error.log info;

    location /timing.Timing/ {
        grpc_pass grpc://grpc_lab_backend;

        grpc_connect_timeout 2s;
        grpc_send_timeout 10s;
        grpc_read_timeout 5s;

        grpc_set_header Host $host;
    }
}
~~~

Ở bản mới hỗ trợ cú pháp `http2 on;`, có thể dùng listener SSL và bật HTTP/2 trong server context theo tài liệu của phiên bản. Không cấu hình cả hai dạng nếu chúng xung đột hoặc bị cảnh báo.

Điểm cần chú ý:

- Client → Nginx là TLS + HTTP/2.
- Nginx → Node backend là gRPC h2c trên loopback.
- `grpc_read_timeout 5s` được đặt thấp để thấy rõ timeout.
- Location prefix khớp service path `/timing.Timing/Method`.
- Không dùng `proxy_pass` cho gRPC native.

### 14.6. Kiểm tra cấu hình và listener

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

Chỉ reload khi `nginx -t` thành công. Nếu Nginx chưa chạy, dùng quy trình start của môi trường; trong container không dùng systemd, dùng cơ chế quản lý tương ứng.

Xác nhận Nginx lắng nghe `127.0.0.1:18443` và Node gRPC server lắng nghe `127.0.0.1:50051`. Nếu `nginx -t` báo unknown directive `grpc_pass`, kiểm tra gói/build/module thay vì thay directive bằng `proxy_pass`.

### 14.7. Gọi unary RPC chậm hơn grpc_read_timeout

~~~bash
grpcurl \
  -cacert lab-ca.crt \
  -authority grpc.lab.test \
  -proto timing.proto \
  -d '{"delay_ms":8000}' \
  127.0.0.1:18443 \
  timing.Timing/UnaryDelay
~~~

Backend đợi 8 giây trước response, trong khi Nginx có `grpc_read_timeout 5s`. Nginx có thể timeout trước khi server hoàn tất. Client thường báo lỗi transport/HTTP do upstream timeout; chi tiết hiển thị phụ thuộc grpcurl, Nginx và phiên bản.

Đọc error log để xác nhận timeout xảy ra khi Nginx đang chờ response upstream. Không coi đây là application-generated `grpc-status` nếu backend chưa có cơ hội kết thúc RPC.

### 14.8. Gọi server streaming có message đều đặn

~~~bash
grpcurl \
  -cacert lab-ca.crt \
  -authority grpc.lab.test \
  -proto timing.proto \
  -d '{"interval_ms":2000,"count":8}' \
  127.0.0.1:18443 \
  timing.Timing/ServerStream
~~~

Server gửi 8 message cách nhau khoảng 2 giây. Tổng stream kéo dài hơn 5 giây, nhưng mỗi khoảng đọc upstream ngắn hơn `grpc_read_timeout 5s`. Stream có thể kết thúc thành công với trailers `grpc-status: 0`.

Đây là phép thử quan trọng: **tổng thời gian RPC vượt timeout cấu hình không có nghĩa timeout bị bỏ qua**, vì directive bảo vệ khoảng im lặng giữa các lần đọc.

### 14.9. Gọi server stream có khoảng nghỉ dài

~~~bash
grpcurl \
  -cacert lab-ca.crt \
  -authority grpc.lab.test \
  -proto timing.proto \
  -d '{}' \
  127.0.0.1:18443 \
  timing.Timing/ServerStreamIdle
~~~

Backend gửi message đầu, rồi chờ 8 giây mới gửi message tiếp. Với `grpc_read_timeout 5s`, Nginx có thể cắt stream trước message thứ hai. Client có thể nhận message đầu rồi kết thúc bằng lỗi thay vì trailers thành công.

Nếu tăng timeout lên 10 giây, stream có thể hoàn tất. Nhưng trong production, nên chọn idle timeout theo khoảng nghỉ hợp lệ và cân nhắc heartbeat/application policy.

### 14.10. Đặt deadline tổng ở client

Nginx lab có read timeout 5 giây nên unary 8 giây ở trên bị Nginx cắt trước. Để quan sát deadline client độc lập, hãy tạo một client gRPC dùng deadline ngắn hơn timeout proxy hoặc gọi trực tiếp backend với deadline.

Ví dụ khái niệm với gRPC JavaScript:

~~~javascript
const deadline = new Date(Date.now() + 3000);

client.unaryDelay(
  { delayMs: 8000 },
  new grpc.Metadata(),
  { deadline },
  (error, response) => {
    if (error) {
      console.log("client deadline/call error:", error.code, error.details);
    } else {
      console.log(response);
    }
  }
);
~~~

Khi client deadline 3 giây hết hạn trước khi server trả response, client hủy RPC. Nếu Nginx/backend nhận cancellation, họ có thể đóng stream tương ứng; ứng dụng server cần hủy timer/công việc khi có thể.

Để quan sát riêng deadline client qua Nginx, tạm tăng `grpc_read_timeout` lên giá trị lớn hơn 8 giây, chạy `nginx -t` và reload, rồi gọi RPC với deadline 3 giây. Khi đó client deadline có thể kết thúc trước Nginx idle timeout.

### 14.11. Thử client streaming và bidi streaming

Client streaming nhận nhiều JSON message từ stdin; ví dụ dùng `grpcurl -d @` với dữ liệu JSON theo từng dòng:

~~~bash
printf '%s\n' '{"text":"one"}' '{"text":"two"}' '{"text":"three"}' \
  | grpcurl -cacert lab-ca.crt -authority grpc.lab.test \
      -proto timing.proto -d @ \
      127.0.0.1:18443 timing.Timing/ClientStream
~~~

Server trả một response tổng hợp số message nhận được.

Với bidi streaming, client và server có thể trao đổi message liên tục. `grpcurl` có thể dùng stdin cho request stream; hãy kiểm tra cú pháp phiên bản công cụ và thử trong terminal tương tác. Không giả định một lệnh unary đơn giản mô phỏng đầy đủ backpressure hoặc cancellation của bidi stream.

### 14.12. Đọc log Nginx và kết quả client

~~~bash
sudo tail -n 80 /var/log/nginx/grpc-lab-access.log
sudo tail -n 80 /var/log/nginx/grpc-lab-error.log
~~~

So sánh unary 8 giây với read timeout 5 giây, server stream tổng hơn 5 giây nhưng message cách nhau 2 giây, server stream có gap 8 giây giữa message và client deadline ngắn hơn Nginx read timeout.

Access log Nginx chủ yếu ghi HTTP status và thời gian request. Hãy dùng grpcurl output và application logs để xác định `grpc-status`, deadline và cancellation; không suy ra toàn bộ trạng thái RPC từ HTTP `$status`.

### 14.13. Dọn dẹp lab

- Gỡ server block thử nghiệm khỏi cấu hình được include.
- Chạy `nginx -t` và reload đúng instance.
- Dừng Node.js gRPC server.
- Xóa certificate/key/log/thư mục lab theo chính sách máy thử.
- Xác nhận không còn listener `127.0.0.1:18443` hoặc `127.0.0.1:50051`.
- Không cài `lab-ca.crt` làm root CA toàn hệ thống nếu không có nhu cầu lab rõ ràng.

## 15. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Client không kết nối được, handshake HTTP/2 thất bại | Frontend không bật HTTP/2/ALPN hoặc TLS sai. | Listener, ALPN, certificate, Nginx build. |
| HTTP 404 khi gọi method | Sai package/service/method path hoặc location không match. | Đường dẫn `/package.Service/Method` và proto descriptor. |
| HTTP 502 ngay lập tức | Upstream connect refused, TLS/HTTP2 upstream lỗi hoặc module config sai. | `grpc_connect_timeout`, peer, error log, h2c/grpcs. |
| HTTP 504 trước response | Nginx chờ upstream quá lâu hoặc timeout ở tầng ngoài. | `grpc_read_timeout`, backend timestamp, client deadline, LB. |
| HTTP 200 nhưng gRPC status khác 0 | Application trả trailers lỗi. | `grpc-status`, server logs, client status. |
| Unary xử lý lâu bị timeout | Server chưa gửi dữ liệu trong idle gap hoặc deadline quá ngắn. | grpc read timeout, RPC deadline và application trace. |
| Server stream tổng dài hơn timeout nhưng thành công | Message tới đều trước idle timeout. | Khoảng cách giữa message, không chỉ tổng duration. |
| Server stream nhận một phần rồi lỗi | Khoảng nghỉ quá dài, upstream reset hoặc client deadline. | Thời điểm message cuối, trailers, error logs. |
| Client streaming bị lỗi khi gửi body | Backpressure, client deadline hoặc grpc_send_timeout. | Tốc độ gửi, server read, flow control. |
| Bidi stream chỉ lỗi một chiều | Một hướng không có tiến triển hoặc ứng dụng không đọc/ghi. | Message timestamps hai chiều, flow control, timeout. |
| Client deadline hết nhưng backend vẫn làm việc | Server/dependency không xử lý cancellation. | Server cancellation handler, DB/HTTP client cancellation. |
| Retry tạo giao dịch trùng | RPC có side effect và retry sau kết quả không rõ ràng. | Idempotency key, dedupe, retry policy. |
| gRPC TLS upstream báo verify error | CA/SAN/SNI/chain sai. | `grpc_ssl_name`, `grpc_ssl_server_name`, CA trust, certificate. |
| Nginx không hiểu `grpc_pass` | Build/module không có gRPC proxy support. | `nginx -V`, package/module và tài liệu build. |
| HTTP/2 PING hoạt động nhưng RPC vẫn timeout | Connection-level liveness không có response message/progress cho stream. | gRPC message heartbeat và grpc_read_timeout. |
| Access log không có request dài đang mở | Request chưa kết thúc nên log chưa được ghi. | Metrics/traces live và backend logs. |

### 15.1. Phân biệt timeout Nginx với DEADLINE_EXCEEDED của gRPC

`DEADLINE_EXCEEDED` là trạng thái gRPC; `504 Gateway Timeout` là HTTP status có thể do Nginx tạo. Hai tín hiệu có thể xuất hiện trong cùng một tình huống nhưng không đồng nhất:

- Client deadline hết hạn: gRPC library thường báo `DEADLINE_EXCEEDED` và hủy RPC.
- Nginx idle read timeout: Nginx có thể tạo HTTP 504 trước khi client deadline hết hạn.
- Application tự kết thúc RPC với `grpc-status: 4`: đó là gRPC status từ server.
- Load balancer ngoài Nginx đóng kết nối: client có thể báo transport error hoặc status được ánh xạ theo library.

Hãy so timestamp ở client, Nginx, backend và gateway ngoài để xác định thành phần nào kết thúc RPC đầu tiên.

### 15.2. Không nhầm HTTP 200 với trailers thành công

Một gRPC server có thể trả HTTP 200 rồi kết thúc RPC bằng `grpc-status: 13` (INTERNAL). Điều này là hợp lệ ở lớp transport. Nếu client log chỉ ghi HTTP status mà bỏ trailers, quan sát sẽ thiếu thông tin quan trọng.

## 16. Thiết kế retry, deadline và timeout cùng nhau

Một request có thể đi qua:

~~~text
gRPC client
   → CDN / load balancer
   → Nginx grpc_pass
   → gRPC service
   → database / dependency
~~~

Mỗi tầng có thể có idle timeout và total deadline riêng. Ví dụ minh họa cho một unary RPC:

~~~text
Client deadline:                 12s
Application processing budget:  9s
Nginx grpc_read_timeout:         15s (idle gap)
Outer load balancer deadline:   14s
~~~

Ứng dụng có thể tự dừng trước khi client hết deadline. Nginx cho phép một khoảng chờ đọc hợp lệ dài hơn ngân sách xử lý dự kiến; deadline client và application vẫn giới hạn tổng. Các giá trị phải được chọn từ latency distribution, SLO và yêu cầu nghiệp vụ thực tế.

### 16.1. Không đặt idle timeout bằng deadline một cách máy móc

Nếu client deadline 30 giây và `grpc_read_timeout 30s`, unary RPC không có response byte trong 30 giây có thể bị Nginx timeout trước hoặc gần cùng lúc client hết deadline. Điều này khiến kết quả race phụ thuộc scheduler/network.

Một cách thiết kế là:

- Application deadline thấp hơn client deadline để có thời gian trả lỗi có kiểm soát.
- Nginx idle timeout cao hơn khoảng im lặng hợp lệ tối đa, có dư địa jitter.
- Outer load balancer timeout phù hợp với contract.
- Client deadline đủ để nhận kết quả hoặc lỗi cuối cùng.

Với stream dài, idle timeout phải dựa trên khoảng nghỉ giữa message; total stream lifetime là policy khác.

### 16.2. Retry window không phải tổng deadline

Nginx có thể giới hạn thời gian thử peer khác bằng `grpc_next_upstream_timeout` và số lần thử bằng `grpc_next_upstream_tries`. Đây là cửa sổ retry, không phải deadline tổng của toàn bộ RPC.

Retry có thể không an toàn nếu:

- Server đã nhận request và thực hiện side effect.
- Một phần stream response đã được gửi.
- Client đã nhận một số message và việc replay tạo duplicate.
- Client library cũng có retry policy riêng.
- Nhiều tầng cùng retry làm số lần gọi tăng theo cấp số nhân.

Thiết kế retry phải dựa trên semantics của method, idempotency và trạng thái đã gửi tới client.

## 17. Giới hạn tài nguyên và khả năng mở rộng

gRPC streaming có thể giữ HTTP/2 stream và connection lâu dài. Hệ thống cần quan tâm:

- Số HTTP/2 connection và số stream đồng thời trên mỗi connection.
- Worker connections và file descriptor Nginx.
- Số connection upstream tới từng backend.
- Bộ nhớ cho message, buffer, queue và flow-control window.
- CPU mã hóa/giải mã protobuf, TLS và compression.
- Thời gian giữ stream và số stream idle.
- Database/HTTP dependency concurrency.
- Reconnect storm khi backend hoặc Nginx restart.

Một client HTTP/2 connection có thể multiplex nhiều RPC stream. Không suy số RPC đồng thời bằng số TCP connections. Ngược lại, một stream dài có thể chiếm tài nguyên ở Nginx/backend lâu dù tần suất message thấp.

### 17.1. Giới hạn message và payload

Đặt giới hạn message ở gRPC client/server và validation ứng dụng. Kiểm soát payload trước khi decode/allocate lớn, và đặt queue/backpressure hợp lý. Không dùng một timeout lớn để giải quyết message quá lớn hoặc consumer chậm.

### 17.2. Rate limit và gRPC method

Nginx `limit_req` có thể giới hạn HTTP request đến các method path, nhưng một streaming RPC là một request HTTP/2 kéo dài, không phải một request mới cho từng message. Muốn rate limit message trong stream, cần thực thi ở gRPC server/interceptor theo user, tenant hoặc method.

Nên theo dõi riêng:
- RPC starts/success/failure theo method.
- gRPC status code.
- Deadline exceeded và cancellation.
- Active streams và stream duration.
- Message count/size/rate.
- Retry attempts và peer distribution.
- Upstream latency và queue depth.

## 18. gRPC-Web và các giao thức liên quan

gRPC native dùng HTTP/2 và gRPC framing/trailers. **gRPC-Web** là biến thể cho môi trường browser với framing/transport khác và thường cần proxy/gateway hỗ trợ chuyển đổi.

Không giả định:

~~~nginx
grpc_pass grpc://grpc_backend;
~~~

tự động chuyển gRPC-Web thành gRPC native. Nếu browser dùng gRPC-Web, cần một thành phần tương thích (ví dụ gateway hỗ trợ gRPC-Web) và cấu hình CORS/headers phù hợp.

Tương tự, WebSocket, SSE và gRPC streaming đều là kết nối dài nhưng semantics khác nhau:

- WebSocket dùng frames hai chiều sau HTTP Upgrade.
- SSE là HTTP response streaming một chiều.
- gRPC streaming dùng HTTP/2 và protobuf message với trailers/status.
- Timeout/heartbeat phải được thiết kế theo protocol cụ thể, không sao chép directive một cách máy móc.

## 19. Checklist vận hành gRPC qua Nginx

### Protocol và routing

1. Client → Nginx thương lượng HTTP/2 thành công (TLS ALPN nếu dùng HTTPS).
2. Build Nginx có gRPC proxy module và cấu hình đúng `grpc_pass`.
3. Location match đúng `/package.Service/Method`.
4. Backend thực sự hỗ trợ gRPC qua HTTP/2; scheme `grpc://` hay `grpcs://` đúng.
5. Không nhầm gRPC-Web với gRPC native.

### Timeout và deadline

6. Chọn `grpc_connect_timeout` theo network/connect SLO.
7. Chọn `grpc_send_timeout` theo khoảng chờ ghi request và backpressure.
8. Chọn `grpc_read_timeout` theo khoảng nghỉ tối đa giữa response data.
9. Đặt RPC deadline ở client/application theo tổng ngân sách nghiệp vụ.
10. Truyền deadline/cancellation qua các service và dependency khi có thể.
11. Với streaming, định nghĩa heartbeat/message progress nếu idle gap hợp lệ dài hơn proxy timeout.
12. Không coi HTTP/2 PING là response message hoặc bảo đảm reset mọi stream timeout.

### Retry và bảo mật

13. Chỉ retry khi semantics method cho phép; dùng idempotency/deduplication cho side effect.
14. Giới hạn số lần thử và retry window.
15. Với `grpcs://`, bật SNI/verify và CA trust phù hợp bằng `grpc_ssl_*`.
16. Không log authorization metadata hoặc dữ liệu nhạy cảm.

### Observability và rollout

17. Log HTTP status, upstream peer/timing và gRPC status từ application telemetry.
18. Theo dõi stream duration, active streams, message rate, deadline và cancellation.
19. Test unary chậm, stream có tiến triển, stream idle, client deadline và backend failure.
20. Chạy `nginx -t` trước reload và xác minh đúng instance/peer sau deploy.
21. Có graceful shutdown/drain và client reconnect/resume cho stream dài.

~~~mermaid
flowchart TD
    A["RPC chậm hoặc bị ngắt"] --> B{"Loại RPC?"}
    B -->|"Unary"| C["Đo thời gian chờ response"]
    B -->|"Streaming"| D["Đo khoảng nghỉ giữa message"]
    C --> E{"Nginx idle timeout hay client deadline?"}
    D --> E
    E -->|"Nginx"| F["grpc_read/send/connect timeout\nvà error log"]
    E -->|"Client/app"| G["grpc-timeout, deadline,\ncancellation"]
    F --> H["Kiểm tra backend, flow control,\nTLS và mạng"]
    G --> H
    H --> I["Kiểm tra trailers grpc-status,\nretry và idempotency"]
~~~

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Unary RPC khác server streaming RPC ở hình dạng request/response như thế nào?

**Câu 2.** `grpc_read_timeout 10s` có buộc một server stream kết thúc trong 10 giây không?

**Câu 3.** Backend xử lý unary 8 giây nhưng `grpc_read_timeout` là 5 giây. Vì sao Nginx có thể timeout trước khi client deadline hết?

**Câu 4.** Client gửi message mỗi 2 giây trong client-streaming RPC. Directive nào liên quan khoảng chờ ghi request tới upstream?

**Câu 5.** Server stream gửi một message rồi im lặng 20 giây, `grpc_read_timeout` là 10 giây. Điều gì có thể xảy ra?

**Câu 6.** Deadline 8 giây khác `grpc_read_timeout 8s` thế nào?

**Câu 7.** `grpc-timeout: 15000m` biểu thị khoảng thời gian nào?

**Câu 8.** Khi deadline hết hạn, gRPC client có thể làm gì với RPC đang mở?

**Câu 9.** Cancellation có bảo đảm transaction đã commit sẽ được rollback không?

**Câu 10.** Vì sao HTTP/2 PING không tương đương với một gRPC heartbeat response message?

**Câu 11.** Một response có HTTP 200 và `grpc-status: 4` có phải RPC thành công không?

**Câu 12.** Vì sao Nginx-generated HTTP 504 khác application-generated gRPC status?

**Câu 13.** `grpc_send_timeout` có phải tổng thời gian client streaming upload không?

**Câu 14.** Tại sao retry một RPC tạo đơn hàng có thể tạo đơn hàng trùng?

**Câu 15.** Khi server stream gửi 10 message cách nhau 2 giây với `grpc_read_timeout 5s`, tổng stream hơn 5 giây có nhất thiết lỗi không?

**Câu 16.** Một gRPC bidi stream chỉ nhận message client mà không có response server. Timeout nào có thể kích hoạt?

**Câu 17.** Nginx có thể chuyển một stream đang mở từ backend A sang B mà không làm client nhận lỗi không?

**Câu 18.** Vì sao access log Nginx có thể chưa xuất hiện trong lúc server stream vẫn đang hoạt động?

### Đáp án tham khảo

1. Unary có một request và một response; server streaming có một request và nhiều response message.
2. Không. Đây là khoảng chờ giữa các lần đọc từ upstream, không phải tổng thời gian stream.
3. Server im lặng trước response lâu hơn idle read timeout; Nginx có thể tạo lỗi trước khi client deadline hết.
4. `grpc_send_timeout`, vì Nginx đang ghi request message tới upstream.
5. Nginx có thể timeout stream khi khoảng nghỉ đọc vượt 10 giây, dù stream chưa chủ động kết thúc.
6. Deadline giới hạn tổng thời gian RPC; read timeout giới hạn khoảng im lặng giữa các lần đọc upstream.
7. 15.000 milliseconds, tức 15 giây.
8. Hủy/cancel RPC stream; server và dependency nên xử lý cancellation để dừng công việc có thể dừng.
9. Không. Cancellation không tự rollback side effect đã commit; cần idempotency và logic transaction.
10. HTTP/2 PING là control frame ở connection level, không phải message thuộc stream/service contract.
11. Không. `grpc-status: 4` là DEADLINE_EXCEEDED; HTTP 200 không khẳng định gRPC success.
12. 504 là HTTP response do proxy tạo; gRPC status là trạng thái RPC trong trailers từ service hoặc client runtime.
13. Không. Nó giới hạn khoảng chờ giữa các lần ghi request, không phải tổng upload duration.
14. Backend có thể đã commit nhưng response bị mất; retry khiến cùng nghiệp vụ chạy lần nữa nếu không deduplicate.
15. Không nhất thiết. Mỗi gap 2 giây nhỏ hơn timeout 5 giây.
16. `grpc_read_timeout` có thể kích hoạt vì Nginx chờ dữ liệu từ upstream; client traffic không tự reset chiều đọc đó.
17. Không. Stream gắn với peer đã chọn; client phải reconnect/resume theo thiết kế.
18. Access log thường được ghi khi request kết thúc; stream đang mở chưa hoàn tất để ghi dòng log cuối.

**Kết luận:** khi lựa chọn thời gian chờ cho gRPC, hãy tách ba câu hỏi: **Nginx có thể chờ bao lâu giữa các thao tác I/O? Client và nghiệp vụ cho phép toàn bộ RPC kéo dài bao lâu? Stream có thể im lặng hợp lệ bao lâu giữa các message?** `grpc_connect_timeout` bảo vệ giai đoạn kết nối, `grpc_send_timeout` và `grpc_read_timeout` bảo vệ khoảng chờ ghi/đọc, còn deadline/cancellation thuộc vòng đời RPC. Unary, streaming và retry có rủi ro khác nhau; cấu hình đúng cần kết hợp HTTP/2, trailers `grpc-status`, heartbeat ở tầng ứng dụng khi cần, idempotency, telemetry và kiểm thử theo đúng loại RPC.

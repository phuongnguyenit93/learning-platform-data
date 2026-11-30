# WebSocket, Server-Sent Events và trao đổi hai chiều, một chiều

Một ứng dụng web có thể cần cập nhật giao diện ngay khi máy chủ có dữ liệu mới: tin nhắn vừa đến, trạng thái đơn hàng thay đổi, tiến trình xử lý hoàn tất hoặc một người dùng khác chỉnh sửa tài liệu. Nếu trình duyệt chỉ gửi HTTP request khi người dùng bấm nút, máy chủ không có kênh chủ động báo sự kiện mới. WebSocket và Server-Sent Events (SSE) giải quyết nhu cầu này bằng cách duy trì một luồng giao tiếp lâu dài qua HTTP và mạng IP.

Hai công nghệ có hướng trao đổi khác nhau. **WebSocket hỗ trợ hai chiều**: trình duyệt và máy chủ đều có thể gửi thông điệp bất cứ lúc nào trên cùng một kết nối. **SSE hỗ trợ một chiều từ máy chủ tới trình duyệt**: máy chủ đẩy sự kiện qua một HTTP response đang mở; nếu trình duyệt cần gửi lệnh, nó dùng một HTTP request riêng. Chọn đúng mô hình giúp ứng dụng giảm độ trễ, tránh gửi request thăm dò liên tục và quản lý tài nguyên kết nối phù hợp.

## 1. Vì sao cần kết nối lâu dài?

Với HTTP request/response thông thường, trình duyệt gửi request, máy chủ trả response rồi kết thúc trao đổi đó. Khi cần cập nhật liên tục, ứng dụng có thể chọn một trong các cách sau:

- **Polling:** trình duyệt gửi request theo chu kỳ, chẳng hạn mỗi vài giây. Cách này dễ triển khai nhưng tạo request ngay cả khi không có dữ liệu mới và độ trễ phụ thuộc chu kỳ.
- **Long polling:** trình duyệt gửi request và máy chủ giữ request chờ đến khi có sự kiện hoặc hết thời gian chờ. Sau response, trình duyệt lập tức gửi request mới. Cách này giảm request rỗng nhưng vẫn tạo nhiều vòng request/response.
- **SSE:** trình duyệt mở một HTTP request; máy chủ giữ response và ghi thêm sự kiện khi có dữ liệu. Luồng chủ yếu đi từ máy chủ tới trình duyệt.
- **WebSocket:** hai phía thiết lập một kết nối và trao đổi thông điệp theo cả hai hướng trên kết nối đó.

Ví dụ, màn hình theo dõi tiến trình tải dữ liệu thường chỉ cần máy chủ báo phần trăm hoàn thành, nên SSE phù hợp. Ứng dụng trò chuyện cần gửi tin nhắn, trạng thái đang nhập và xác nhận từ cả hai phía, nên WebSocket thường phù hợp hơn.

## 2. WebSocket: một kết nối, hai chiều

WebSocket là giao thức trao đổi thông điệp hai chiều trên một kết nối lâu dài. Trong trình duyệt, API `WebSocket` cho phép gửi và nhận dữ liệu bất đồng bộ mà không phải mở một HTTP request mới cho mỗi thông điệp.

### 2.1. Thiết lập kết nối

Với HTTP/1.1, trình duyệt bắt đầu bằng một HTTP request có yêu cầu nâng cấp giao thức (`Upgrade`). Request chứa các header như `Upgrade: websocket`, `Connection: Upgrade`, `Sec-WebSocket-Version` và `Sec-WebSocket-Key`. Nếu máy chủ chấp nhận, nó trả `101 Switching Protocols` cùng `Sec-WebSocket-Accept`; từ đó hai phía trao đổi frame WebSocket trên kết nối đã được nâng cấp.

```text
Trình duyệt                         Máy chủ
    |                                 |
    |--- HTTP GET + Upgrade ---------->|
    |    Sec-WebSocket-Key             |
    |                                 |
    |<-- 101 Switching Protocols ------|
    |    Sec-WebSocket-Accept          |
    |                                 |
    |<==== WebSocket frames ==========>|
    |       thông điệp hai chiều       |
```

Đây là cách bắt tay phổ biến khi dùng HTTP/1.1. WebSocket qua HTTP/2 sử dụng cơ chế extended CONNECT thay vì HTTP/1.1 Upgrade; không nên giả định mọi kết nối WebSocket đều có response `101` theo cùng một cách.

Ứng dụng thường dùng `wss://` để mã hóa kết nối bằng TLS, tương tự HTTPS. `ws://` không mã hóa và chỉ phù hợp với môi trường phát triển hoặc mạng được kiểm soát. Trình duyệt thường chặn nội dung không an toàn khi một trang HTTPS cố mở kết nối `ws://`.

### 2.2. Frame và thông điệp

WebSocket truyền dữ liệu bằng frame. Một thông điệp có thể gồm một hoặc nhiều frame; dữ liệu có thể là văn bản UTF-8 hoặc nhị phân. Các frame điều khiển phục vụ việc duy trì và kết thúc kết nối:

- **Ping/Pong:** kiểm tra đầu kia còn phản hồi hay không. Máy nhận Ping phải phản hồi Pong theo giao thức.
- **Close:** bắt đầu quy trình đóng kết nối có trật tự. Frame Close có thể mang mã trạng thái và lý do.
- **Continuation:** nối các phần của một thông điệp bị phân mảnh thành nhiều frame.

Theo giao thức, frame do client gửi phải được masking; frame server gửi không bị masking. Đây là quy tắc định dạng và bảo vệ giao thức, không phải cơ chế mã hóa nội dung. Muốn bảo mật dữ liệu trên đường truyền vẫn cần `wss://`.

Một số mã đóng thường gặp:

| Mã | Ý nghĩa |
|---|---|
| `1000` | Kết thúc bình thường |
| `1001` | Một phía rời đi, chẳng hạn máy chủ đang tắt |
| `1002` | Lỗi giao thức |
| `1003` | Không hỗ trợ loại dữ liệu nhận được |
| `1007` | Payload không hợp lệ |
| `1008` | Vi phạm chính sách ứng dụng |
| `1009` | Thông điệp quá lớn |
| `1011` | Máy chủ gặp lỗi nội bộ |

Một số mã như `1005`, `1006` và `1015` được dành riêng để biểu diễn trạng thái cục bộ; ứng dụng không gửi chúng trong frame Close.

### 2.3. Ví dụ phía trình duyệt

Ví dụ sau mở kết nối, gửi một thông điệp JSON và nhận phản hồi. Trong ứng dụng thật, cần xử lý lỗi, xác thực dữ liệu và đóng kết nối khi thành phần giao diện không còn sử dụng.

```javascript
const socket = new WebSocket(
  "wss://example.com/realtime",
  "system-foundations.v1"
);

socket.addEventListener("open", () => {
  socket.send(JSON.stringify({
    type: "subscribe",
    channel: "order-42"
  }));
});

socket.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  console.log("Sự kiện mới:", message);
});

socket.addEventListener("error", (event) => {
  console.error("Lỗi WebSocket", event);
});

socket.addEventListener("close", (event) => {
  console.log("Kết nối đóng:", event.code, event.reason);
});

// Khi không còn cần kết nối:
// socket.close(1000, "Hoàn tất phiên làm việc");
```

Tham số thứ hai của constructor là danh sách subprotocol mà client hỗ trợ. Máy chủ chọn một subprotocol trong quá trình bắt tay nếu có thỏa thuận; điều này giúp hai phía thống nhất định dạng thông điệp hoặc phiên bản giao thức ứng dụng.

API trình duyệt không cung cấp phương thức gửi frame Ping điều khiển trực tiếp. Máy chủ có thể chủ động gửi Ping để kiểm tra client; ứng dụng cũng có thể định nghĩa thông điệp heartbeat ở tầng ứng dụng nếu cần đo trạng thái theo logic riêng. Không nên nhầm heartbeat với xác nhận rằng một nghiệp vụ đã được xử lý.

### 2.4. Ví dụ máy chủ Node.js với thư viện `ws`

Đoạn mã sau minh họa một WebSocket server tối giản. Cài thư viện `ws` trước khi chạy. Mã giới hạn kích thước payload và chỉ chấp nhận thông điệp JSON có kiểu `echo` để làm rõ bước kiểm tra đầu vào.

```javascript
const { WebSocketServer, WebSocket } = require("ws");

const server = new WebSocketServer({
  port: 8081,
  maxPayload: 64 * 1024
});

server.on("connection", (socket) => {
  socket.on("message", (raw, isBinary) => {
    if (isBinary) {
      socket.close(1003, "Chi ho tro van ban");
      return;
    }

    let message;
    try {
      message = JSON.parse(raw.toString());
    } catch {
      socket.close(1007, "JSON khong hop le");
      return;
    }

    if (message.type !== "echo") {
      socket.close(1008, "Loai thong diep khong duoc ho tro");
      return;
    }

    if (socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({
        type: "echo",
        data: message.data
      }));
    }
  });

  socket.on("error", (error) => {
    console.error("WebSocket error:", error);
  });
});

server.on("error", (error) => {
  console.error("Server error:", error);
});
```

Đây là ví dụ học tập. Máy chủ triển khai thật cần kiểm tra `Origin`, xác thực người dùng trong quá trình bắt tay, phân quyền từng hành động và áp dụng giới hạn tần suất. Không nên coi việc một client đã kết nối là bằng chứng rằng mọi thông điệp client gửi đều được phép thực hiện.

## 3. Server-Sent Events: luồng sự kiện từ máy chủ

SSE là cơ chế để máy chủ gửi một luồng sự kiện dạng văn bản tới trình duyệt qua một HTTP response có kiểu nội dung `text/event-stream`. Trình duyệt mở kết nối bằng `EventSource`; máy chủ giữ response mở và ghi thêm sự kiện khi có dữ liệu.

Luồng SSE đi theo một chiều: **máy chủ → trình duyệt**. Nếu người dùng cần gửi lệnh, ví dụ xác nhận đã đọc thông báo hoặc yêu cầu hủy một tác vụ, trình duyệt gửi một request HTTP riêng như `POST`.

### 3.1. Định dạng sự kiện

Mỗi sự kiện gồm các dòng trường và kết thúc bằng một dòng trống. Những trường phổ biến gồm:

- `data:` chứa dữ liệu sự kiện. Có thể có nhiều dòng `data:`; phía client ghép chúng bằng ký tự xuống dòng.
- `event:` đặt tên loại sự kiện. Nếu bỏ qua, sự kiện có tên mặc định là `message`.
- `id:` đặt định danh sự kiện để client gửi lại trong header `Last-Event-ID` khi kết nối lại.
- `retry:` gợi ý thời gian chờ trước khi trình duyệt thử kết nối lại, tính bằng mili giây.
- Dòng bắt đầu bằng `:` là comment; thường dùng làm heartbeat để giữ luồng hoạt động qua proxy.

Ví dụ một luồng:

```text
retry: 3000

: keep-alive

id: 105
event: order-update
data: {"orderId":"42","status":"shipping"}

id: 106
event: order-update
data: {"orderId":"42","status":"delivered"}

```

Sự kiện phải kết thúc bằng dòng trống. Nếu máy chủ chỉ ghi dữ liệu mà quên dòng trống, trình duyệt có thể chưa phát sự kiện cho mã JavaScript.

### 3.2. Ví dụ máy chủ SSE bằng Node.js

Ví dụ dùng HTTP server tích hợp sẵn của Node.js. Endpoint `/events` giữ response mở, gửi một sự kiện định kỳ và gửi comment heartbeat. Khi client ngắt kết nối, server dừng timer để tránh giữ tài nguyên không cần thiết.

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://localhost");

  if (url.pathname !== "/events") {
    res.writeHead(404).end("Not found");
    return;
  }

  res.writeHead(200, {
    "Content-Type": "text/event-stream; charset=utf-8",
    "Cache-Control": "no-cache, no-transform",
    "X-Accel-Buffering": "no"
  });

  res.write("retry: 3000\n\n");

  let sequence = 0;
  const eventTimer = setInterval(() => {
    const event = {
      sequence: ++sequence,
      status: "processing"
    };
    res.write(
      `id: ${event.sequence}\nevent: progress\ndata: ${JSON.stringify(event)}\n\n`
    );
  }, 5000);

  const heartbeatTimer = setInterval(() => {
    res.write(": keep-alive\n\n");
  }, 15000);

  res.on("close", () => {
    clearInterval(eventTimer);
    clearInterval(heartbeatTimer);
  });
});

server.listen(3000, () => {
  console.log("SSE server listening on port 3000");
});
```

Trong môi trường thật, sự kiện nên đến từ một nguồn dữ liệu hoặc hàng đợi sự kiện của ứng dụng, thay vì timer minh họa. Máy chủ cũng cần xử lý backpressure khi `res.write()` trả về `false`, nghĩa là bộ đệm ghi đang đầy và nên chờ sự kiện `drain` trước khi ghi tiếp.

### 3.3. Ví dụ phía trình duyệt

```javascript
const events = new EventSource("/events", {
  withCredentials: true
});

events.addEventListener("progress", (event) => {
  const progress = JSON.parse(event.data);
  console.log("Tiến trình:", progress.sequence, progress.status);
});

events.onerror = () => {
  // EventSource tự thử kết nối lại khi phù hợp.
  // Chỉ gọi events.close() nếu ứng dụng thực sự muốn dừng.
  console.log("Luồng sự kiện bị gián đoạn hoặc đang kết nối lại");
};

async function cancelTask(taskId) {
  await fetch(`/tasks/${taskId}/cancel`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ reason: "user-request" })
  });
}

// Khi rời màn hình theo dõi:
// events.close();
```

`EventSource` tự xử lý việc kết nối lại sau một số lỗi mạng. Nếu server đã gửi `id`, trình duyệt có thể gửi `Last-Event-ID` trong request tiếp theo. Tuy nhiên, header này chỉ giúp khôi phục luồng khi server có lưu hoặc có thể truy xuất lại sự kiện từ định danh đó. Một server chỉ phát sự kiện trực tiếp rồi bỏ đi sẽ không tự động phát lại các sự kiện đã lỡ trong thời gian client mất kết nối.

API `EventSource` gốc chỉ tạo GET request và không cung cấp tùy chọn đặt header tùy ý. Ứng dụng thường dùng cookie phiên để xác thực, hoặc dùng `fetch()` cùng `ReadableStream` khi cần kiểm soát header và request sâu hơn. Không nên đặt access token dài hạn trong query string vì URL có thể xuất hiện trong log, lịch sử hoặc hệ thống quan sát.

## 4. So sánh WebSocket và SSE

| Tiêu chí | WebSocket | Server-Sent Events |
|---|---|---|
| Hướng dữ liệu | Hai chiều trên cùng kết nối | Máy chủ gửi tới trình duyệt |
| Cách dùng trong trình duyệt | `WebSocket` | `EventSource` |
| Thiết lập | Bắt tay WebSocket; với HTTP/1.1 dùng Upgrade | HTTP GET và response `text/event-stream` |
| Định dạng | Text hoặc binary | Văn bản UTF-8 theo định dạng SSE |
| Kết nối lại | Ứng dụng thường tự triển khai | `EventSource` có cơ chế thử kết nối lại tích hợp |
| Phát lại sự kiện | Cần thiết kế ở tầng ứng dụng | Có thể dùng `id` và `Last-Event-ID`, nhưng server phải lưu/phát lại |
| Gửi lệnh từ client | Gửi trực tiếp qua WebSocket | Dùng HTTP request riêng |
| Trường hợp phù hợp | Chat, cộng tác trực tiếp, trò chơi, điều khiển thiết bị | Thông báo, tiến trình, log trực tiếp, bảng trạng thái |
| Quản lý hạ tầng | Cần hỗ trợ kết nối nâng cấp và kết nối lâu dài | Cần giữ response mở và tránh proxy buffer/timeout |

SSE có lợi thế khi luồng dữ liệu chủ yếu đi từ server tới client và ứng dụng muốn tận dụng HTTP thông thường, cơ chế tự kết nối lại của trình duyệt và định dạng sự kiện dễ đọc. WebSocket phù hợp khi hai phía cần trao đổi thường xuyên, độ trễ thấp và cùng duy trì trạng thái phiên giao tiếp.

Không có lựa chọn nào bảo đảm nghiệp vụ được thực hiện đúng một lần. TCP giữ thứ tự byte và truyền lại trong phạm vi kết nối còn hoạt động, nhưng khi kết nối đứt, client có thể không biết server đã xử lý thông điệp cuối cùng hay chưa. Ứng dụng cần mã yêu cầu, xác nhận ở tầng nghiệp vụ, cơ chế chống xử lý trùng và lưu cursor nếu cần phục hồi chính xác.

## 5. Kết nối lại, thứ tự và độ tin cậy

Kết nối lâu dài vẫn có thể bị ngắt do mạng chuyển vùng, thiết bị ngủ, proxy đóng kết nối nhàn rỗi, máy chủ triển khai phiên bản mới hoặc tiến trình phía client kết thúc. Ứng dụng phải xác định hành vi khi kết nối mất.

### WebSocket

Trình duyệt không tự kết nối lại một WebSocket đã đóng. Ứng dụng thường thực hiện các bước:

1. Lắng nghe sự kiện `close` và phân biệt đóng bình thường với lỗi.
2. Chờ một khoảng thời gian trước khi thử lại.
3. Tăng dần thời gian chờ theo exponential backoff và thêm jitter để nhiều client không đồng loạt kết nối lại.
4. Xác thực lại và đăng ký lại các kênh hoặc chủ đề cần nhận.
5. Yêu cầu phát lại sự kiện từ sequence/cursor cuối cùng đã xử lý nếu nghiệp vụ cần tránh bỏ sót.

Nếu gửi lại lệnh sau khi kết nối lại, nên kèm request ID duy nhất. Server lưu kết quả hoặc nhận biết ID đã xử lý để tránh thực hiện lặp một giao dịch. Với thông điệp có thứ tự, ứng dụng có thể dùng số thứ tự tăng dần và phát hiện khoảng trống.

### SSE

`EventSource` tự thử kết nối lại sau khi luồng bị ngắt, sử dụng khoảng chờ mặc định hoặc giá trị `retry` do server gửi. Nếu sự kiện có `id`, trình duyệt gửi `Last-Event-ID` trong lần kết nối tiếp theo. Server cần kiểm tra cursor, đọc các sự kiện còn thiếu từ kho lưu trữ và tiếp tục phát từ vị trí phù hợp.

Việc phát lại có thể tạo sự kiện trùng nếu client nhận được sự kiện nhưng mất kết nối trước khi ứng dụng ghi nhận trạng thái đã xử lý. Vì vậy, handler nên có tính idempotent hoặc lưu ID sự kiện đã áp dụng. Nếu server không lưu lịch sử, cần chấp nhận khả năng bỏ lỡ sự kiện và cung cấp API đồng bộ trạng thái hiện tại sau khi kết nối lại.

## 6. Backpressure và giới hạn tài nguyên

Một kết nối tồn tại lâu vẫn tiêu thụ tài nguyên. Server phải giữ socket, trạng thái phiên, bộ đệm và một phần bộ nhớ cho mỗi client. Hàng chục nghìn kết nối nhàn rỗi có thể khả thi với thiết kế phù hợp, nhưng lượng kết nối và tốc độ sự kiện tăng nhanh có thể gây áp lực lên file descriptor, bộ nhớ, CPU và băng thông.

**Backpressure** xảy ra khi producer tạo dữ liệu nhanh hơn tốc độ consumer nhận hoặc xử lý. Nếu server tiếp tục xếp thông điệp vào hàng đợi không giới hạn, một client chậm có thể làm bộ nhớ tăng liên tục. Ứng dụng nên:

- Giới hạn kích thước thông điệp và độ dài hàng đợi cho từng kết nối.
- Gộp các cập nhật trạng thái liên tiếp khi chỉ cần trạng thái mới nhất.
- Loại bỏ hoặc lấy mẫu dữ liệu không thiết yếu khi client tụt quá xa.
- Ngắt client chậm nếu vượt ngưỡng và cho phép nó đồng bộ lại bằng snapshot/cursor.
- Theo dõi số byte đang chờ gửi, độ sâu hàng đợi và thời gian xử lý thông điệp.

Trong trình duyệt, `WebSocket.bufferedAmount` cho biết số byte dữ liệu đang chờ được gửi. Client có thể tạm ngừng gửi khi giá trị này vượt ngưỡng. Ở server Node.js dùng thư viện `ws`, cần theo dõi trạng thái gửi và hàng đợi của ứng dụng; với SSE, `res.write()` trả `false` là dấu hiệu cần chờ `drain` trước khi ghi tiếp.

## 7. Proxy, load balancer và triển khai nhiều máy chủ

Kết nối lâu dài đi qua nhiều lớp: trình duyệt, mạng, reverse proxy, load balancer và ứng dụng. Mỗi lớp có thể có timeout riêng. Nếu proxy đóng kết nối sau một khoảng không có dữ liệu, client sẽ phải kết nối lại dù tiến trình ứng dụng vẫn chạy.

Với SSE, proxy có thể gom nhiều lần ghi thành một khối lớn trước khi chuyển tiếp. Khi đó trình duyệt không thấy sự kiện ngay. Cần cấu hình tắt response buffering cho endpoint SSE, gửi header phù hợp như `X-Accel-Buffering: no` khi hạ tầng hỗ trợ, và gửi comment heartbeat định kỳ. Khoảng heartbeat phải ngắn hơn timeout nhàn rỗi của các lớp trung gian liên quan; không có một con số đúng cho mọi hệ thống.

Với WebSocket, reverse proxy phải hỗ trợ nâng cấp kết nối hoặc cơ chế tương ứng trên giao thức HTTP đang dùng, chuyển tiếp đúng header và cho phép kết nối tồn tại đủ lâu. Heartbeat giúp phát hiện kết nối đã chết và giữ hoạt động qua một số thiết bị trung gian. Cần kiểm tra cấu hình timeout ở cả proxy và load balancer.

Khi chạy nhiều bản sao ứng dụng, kết nối của một client thường được gắn với một instance trong suốt vòng đời socket. Nếu trạng thái đăng ký kênh chỉ nằm trong bộ nhớ instance đó, server khác không biết client đang nhận chủ đề nào. Có thể dùng message broker hoặc pub/sub chung để phân phối sự kiện tới instance đang giữ kết nối. Sticky session có thể giúp định tuyến request liên quan, nhưng không thay thế việc chia sẻ trạng thái khi hệ thống cần khả năng mở rộng và chịu lỗi.

Khi triển khai phiên bản mới, máy chủ nên ngừng nhận kết nối mới, thông báo cho client hoặc đóng kết nối có kiểm soát, chờ một khoảng thời gian để tác vụ đang chạy hoàn tất và để client kết nối lại tới instance mới. Giao thức ứng dụng cần hỗ trợ khôi phục subscription và đồng bộ trạng thái sau sự kiện ngắt.

## 8. Bảo mật kết nối và thông điệp

Kết nối lâu dài tạo ra một phiên giao tiếp có thể tồn tại lâu hơn một HTTP request thông thường. Vì vậy, xác thực ở thời điểm bắt tay là cần thiết nhưng chưa đủ.

- **Mã hóa đường truyền:** dùng `wss://` cho WebSocket và HTTPS cho SSE để bảo vệ dữ liệu, cookie và thông tin phiên.
- **Kiểm tra Origin:** với WebSocket, kiểm tra header `Origin` theo danh sách nguồn được phép, đặc biệt khi dùng cookie phiên. Điều này giúp giảm nguy cơ website khác mở kết nối thay mặt người dùng đang đăng nhập.
- **Xác thực và phân quyền:** xác thực lúc thiết lập kết nối, sau đó kiểm tra quyền cho từng kênh, chủ đề và loại thông điệp. Quyền có thể thay đổi trong khi kết nối đang mở, vì vậy cần cơ chế hết hạn hoặc thu hồi phiên.
- **Kiểm tra dữ liệu:** xác thực schema, loại, kích thước và giá trị thông điệp; không tin dữ liệu chỉ vì nó đến từ một socket đã xác thực.
- **Giới hạn tốc độ:** giới hạn số kết nối, số thông điệp mỗi giây, kích thước payload và số subscription trên mỗi người dùng.
- **Quản lý bí mật:** tránh token dài hạn trong URL và log. Không ghi toàn bộ nội dung thông điệp nhạy cảm vào log vận hành.
- **Chống lạm dụng:** đóng kết nối vi phạm giao thức hoặc vượt giới hạn, đồng thời ghi nhận mã lỗi đủ để điều tra.

Với SSE cross-origin, server cần cấu hình CORS chính xác. Khi gửi cookie với `withCredentials`, server phải chỉ rõ origin được phép và cho phép credentials; không thể dùng wildcard `*` cho `Access-Control-Allow-Origin` trong trường hợp này. Cũng cần thiết lập chính sách cookie phù hợp với mô hình miền và SameSite.

## 9. Chọn mô hình cho một ứng dụng cụ thể

Hãy bắt đầu từ hướng dữ liệu và hành vi nghiệp vụ:

| Nhu cầu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Theo dõi tiến trình build hoặc tải tệp | SSE | Server gửi trạng thái theo thời gian; client ít gửi dữ liệu |
| Bảng giám sát log và cảnh báo | SSE | Luồng sự kiện chủ yếu đi từ server tới nhiều client |
| Chat hoặc cộng tác chỉnh sửa trực tiếp | WebSocket | Cả hai phía gửi sự kiện thường xuyên |
| Trò chơi nhiều người chơi thời gian thực | WebSocket | Trao đổi trạng thái hai chiều với độ trễ thấp |
| Thông báo đơn giản, cập nhật không liên tục | Polling hoặc SSE | Chọn theo yêu cầu độ trễ và chi phí kết nối |
| Client gửi lệnh nhưng chỉ cần nhận trạng thái theo luồng | HTTP POST kết hợp SSE | Tách lệnh khỏi kênh thông báo, dễ tận dụng HTTP |

Nếu chỉ cần cập nhật vài phút một lần, polling có thể đơn giản và rẻ hơn việc vận hành hàng nghìn kết nối mở. Nếu cần dữ liệu hai chiều nhưng chỉ thỉnh thoảng gửi lệnh, HTTP request riêng kết hợp SSE có thể giảm độ phức tạp của giao thức. Nếu hai phía trao đổi liên tục, WebSocket giúp tránh tạo request mới cho mỗi thông điệp.

## 10. Quan sát và kiểm thử

Kết nối lâu dài cần các chỉ số vận hành riêng. Ngoài số request HTTP, hãy theo dõi:

- Số kết nối đang mở và số kết nối mới theo thời gian.
- Tỷ lệ kết nối đóng bình thường, timeout và đóng do lỗi.
- Thời gian kết nối tồn tại, thời gian từ lúc sự kiện phát sinh đến lúc client nhận.
- Số byte và số thông điệp gửi/nhận trên mỗi kết nối.
- Độ sâu hàng đợi, số client chậm và số lần backpressure.
- Số lần reconnect, số sự kiện phát lại và số cursor bị mất hiệu lực.
- Tỷ lệ lỗi xác thực, từ chối Origin và thông điệp không hợp lệ.

Kiểm thử cần bao gồm mạng chậm, mất mạng ngắn, client ngủ rồi thức dậy, proxy đóng kết nối nhàn rỗi, server restart, client gửi thông điệp quá lớn và consumer đọc chậm. Với SSE, kiểm tra server có xử lý `Last-Event-ID` và phát lại đúng sự kiện hay không. Với WebSocket, kiểm tra backoff, khôi phục subscription và chống xử lý trùng sau reconnect.

Một hệ thống hoạt động tốt không chỉ là hệ thống mở được kết nối. Nó còn phải có cách xác định trạng thái phiên, khôi phục sau mất kết nối, giới hạn tài nguyên, bảo vệ thông điệp và quan sát được hành vi của từng phía. Khi yêu cầu dữ liệu chủ yếu đi từ máy chủ tới trình duyệt, SSE thường là mô hình gọn. Khi cả hai phía cần trao đổi liên tục, WebSocket cung cấp kênh hai chiều phù hợp hơn.

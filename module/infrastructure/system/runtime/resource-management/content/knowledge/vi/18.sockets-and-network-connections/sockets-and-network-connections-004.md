# Half-close, EOF và khác biệt giữa kết thúc đọc với đóng toàn bộ socket

## 1. Socket TCP có hai chiều dữ liệu độc lập

TCP cung cấp một luồng byte song công (full-duplex): hai đầu kết nối có thể gửi và nhận dữ liệu đồng thời. Mỗi chiều truyền có trạng thái đóng riêng. Vì vậy, một đầu có thể thông báo rằng nó sẽ không gửi thêm dữ liệu, trong khi vẫn tiếp tục nhận dữ liệu từ đầu kia.

Khả năng đóng một chiều như vậy được gọi là **half-close**. Trong Java, `Socket.shutdownOutput()` đóng chiều gửi của socket cục bộ; `Socket.shutdownInput()` kết thúc chiều nhận ở phía cục bộ. `Socket.close()` đóng toàn bộ socket và giải phóng tài nguyên kết nối ở phía process.

Phân biệt các thao tác này rất quan trọng với giao thức request-response. Ví dụ, client gửi xong request và dùng `shutdownOutput()` để báo server rằng request đã kết thúc. Server đọc đến EOF, xử lý request rồi vẫn có thể gửi response về client. Nếu client gọi `close()` ngay sau khi gửi request, nó cũng đóng chiều nhận và có thể không đọc được response.

## 2. Half-close ở mức TCP

TCP duy trì trạng thái gửi và nhận riêng cho mỗi chiều. Khi một endpoint gửi FIN, nó thông báo rằng không còn byte ứng dụng nào được gửi thêm từ chiều đó. Các byte đã gửi trước FIN vẫn được truyền theo thứ tự trước khi peer quan sát thấy kết thúc luồng.

Ví dụ:

```text
Client                                      Server
  | -------- request bytes ----------------> |
  | -------- FIN (shutdownOutput) ----------> |
  |                                          | đọc hết request
  | <------- response bytes ---------------- |
  | <------- FIN ---------------------------- |
  | đọc response đến EOF                     |
  |                                          |
  | close()                                  | close()
```

Sau khi client gửi FIN, chiều client → server kết thúc. Chiều server → client vẫn có thể truyền response. Khi server gửi FIN, client đọc hết các byte response đã đến trước FIN rồi nhận EOF. Mỗi đầu vẫn phải đóng socket cục bộ để giải phóng descriptor/handle và hoàn tất lifecycle.

FIN không phải một thông điệp ứng dụng có nội dung. Nó là tín hiệu điều khiển TCP cho biết chiều gửi đã kết thúc. TCP vẫn bảo đảm dữ liệu đã gửi trước FIN được giao theo thứ tự hoặc kết nối báo lỗi; FIN không thay thế xác nhận nghiệp vụ rằng server đã xử lý request.

## 3. EOF có nghĩa gì khi đọc socket?

Trong Java, khi đọc từ `InputStream`, giá trị trả về `-1` cho biết luồng đầu vào đã kết thúc. Với `BufferedReader.readLine()`, giá trị `null` cho biết đã đến EOF.

EOF là trạng thái của chiều đọc mà code đang quan sát. Nó không tự khẳng định toàn bộ socket đã đóng. Các nguyên nhân có thể gồm:

- Peer đã gửi FIN và tất cả byte trước FIN đã được đọc hết.
- Code cục bộ gọi `socket.shutdownInput()`; các lần đọc tiếp theo thấy end-of-stream.
- Một abstraction hoặc wrapper phía trên đã kết thúc luồng đầu vào.

Vì vậy, khi đọc `-1`, hãy hiểu rằng không còn byte nào có thể đọc từ luồng đó. Nếu cần biết nguyên nhân, phải kết hợp protocol state, trạng thái socket và log của hai đầu kết nối.

### 3.1. EOF khác với dữ liệu rỗng

Đọc được một buffer có length bằng 0 không giống EOF. Với `InputStream.read(byte[])`, giá trị `-1` là EOF; số dương là số byte đã đọc. Với `SocketChannel` ở chế độ non-blocking, `read()` có thể trả `0` khi hiện chưa có dữ liệu; `-1` mới là end-of-stream.

Với `BufferedReader.readLine()`:

- `""` là một dòng rỗng được kết thúc bằng newline.
- `null` là EOF.
- Một dòng cuối không có newline vẫn có thể được trả về trước khi lần đọc tiếp theo trả `null`.

Không dùng chuỗi rỗng hoặc buffer length 0 làm dấu hiệu kết thúc kết nối nếu protocol không định nghĩa rõ điều đó.

### 3.2. EOF không phải lúc nào cũng là ranh giới message

TCP là byte stream, không giữ ranh giới giữa các lần `write()` của sender. Một lần `read()` có thể trả một phần message, nhiều message hoặc kết hợp các phần tùy buffer và timing.

EOF chỉ có thể dùng làm delimiter của message nếu protocol quy định sender sẽ half-close chiều gửi sau khi gửi xong đúng một message/request. Với kết nối persistent hoặc nhiều request trên cùng socket, không thể dùng EOF để phân chia từng message; cần framing như:

- Length prefix: gửi độ dài trước payload.
- Delimiter: kết thúc record bằng ký tự/byte đã quy định và có escaping phù hợp.
- Fixed-size frame: mỗi record có kích thước cố định.
- Protocol framing riêng như HTTP message boundaries.

## 4. Khác biệt giữa shutdownInput, shutdownOutput và close

| API | Tác động ở phía cục bộ | Chiều còn có thể dùng? | Mục đích thường gặp |
|---|---|---|---|
| `shutdownOutput()` | Ngừng gửi thêm byte; TCP gửi FIN cho chiều gửi sau dữ liệu đã ghi | Vẫn đọc được input | Báo peer đã gửi xong request nhưng vẫn chờ response |
| `shutdownInput()` | Đặt chiều đọc cục bộ vào end-of-stream; dữ liệu đến sau đó bị loại bỏ theo semantics của socket | Vẫn có thể ghi output | Không còn muốn nhận dữ liệu, nhưng vẫn cần gửi thông tin cuối |
| `close()` | Đóng toàn bộ socket và stream liên quan ở phía cục bộ | Không | Kết thúc lifecycle kết nối và giải phóng tài nguyên |

`shutdownInput()` không phải cách yêu cầu peer ngừng gửi một cách có xác nhận ở tầng ứng dụng. Phía peer có thể vẫn gửi dữ liệu mà không biết ứng dụng cục bộ đã bỏ chiều nhận. Nếu muốn thông báo trạng thái nghiệp vụ, hãy gửi một message điều khiển trước khi shutdown hoặc close.

`shutdownOutput()` không đóng socket hoàn toàn. Sau khi gọi, các thao tác ghi tiếp theo sẽ thất bại; chiều đọc vẫn có thể hoạt động. `close()` đóng socket và các stream lấy từ socket đó. Không thể tiếp tục đọc response sau khi đã đóng socket.

## 5. Ví dụ client gửi request rồi half-close output

Trong ví dụ sau, client gửi toàn bộ request, gọi `shutdownOutput()` để báo hết request, rồi đọc response đến EOF. Socket được đóng bằng try-with-resources sau khi hoàn tất.

```java
byte[] exchange(InetSocketAddress address, byte[] request)
        throws IOException {
    try (Socket socket = new Socket()) {
        socket.connect(address, 2_000);
        socket.setSoTimeout(5_000);

        InputStream input = socket.getInputStream();
        OutputStream output = socket.getOutputStream();

        output.write(request);
        output.flush();
        socket.shutdownOutput();

        ByteArrayOutputStream response = new ByteArrayOutputStream();
        byte[] buffer = new byte[8 * 1024];
        int count;
        while ((count = input.read(buffer)) != -1) {
            response.write(buffer, 0, count);
        }
        return response.toByteArray();
    }
}
```

Không đóng riêng `input` hoặc `output` trước khi đọc xong response: đóng stream lấy từ `Socket` sẽ đóng socket liên quan. Để half-close một chiều, dùng `shutdownOutput()` hoặc `shutdownInput()` trên socket.

Ví dụ này giả định protocol định nghĩa EOF từ client là kết thúc request và server sẽ đóng chiều output sau khi gửi response. Nó cũng gom response vào heap nên chỉ phù hợp với response có giới hạn kích thước. Với payload lớn, hãy stream ra file hoặc consumer có giới hạn, đồng thời đặt maximum response bytes để tránh heap exhaustion.

`flush()` đẩy dữ liệu qua các lớp buffer của ứng dụng xuống socket stream; nó không chứng minh peer đã nhận hoặc xử lý dữ liệu. `shutdownOutput()` báo kết thúc chiều gửi ở TCP. Nếu cần xác nhận nghiệp vụ, protocol phải có acknowledgement từ server.

## 6. Ví dụ server đọc EOF rồi vẫn gửi response

Server có thể đọc request đến EOF, sau đó ghi response trên chiều ngược lại:

```java
void handle(Socket socket) throws IOException {
    try (Socket connection = socket) {
        InputStream input = connection.getInputStream();
        OutputStream output = connection.getOutputStream();

        byte[] request = readRequestWithLimit(input, 1_048_576);
        byte[] response = processRequest(request);

        output.write(response);
        output.flush();
        connection.shutdownOutput();
    }
}
```

`readRequestWithLimit()` là helper của ứng dụng, cần đọc đến `-1` và từ chối nếu request vượt giới hạn. Không dùng `readAllBytes()` không giới hạn trên socket do client kiểm soát: client có thể gửi vô hạn hoặc không gửi FIN, khiến server giữ socket, thread và buffer lâu dài.

Server vẫn có thể ghi response sau khi đọc EOF vì EOF chỉ kết thúc chiều client → server. Sau khi response được gửi, `shutdownOutput()` gửi FIN theo chiều server → client. Cuối cùng try-with-resources đóng toàn bộ socket.

Nếu server cần xử lý nhiều request trên một connection, protocol nên có framing rõ ràng thay vì đợi EOF cho từng request. Đợi EOF trên một kết nối persistent có thể khiến server chờ mãi trong khi client đang chờ response.

## 7. Tránh deadlock do chờ EOF sai giao thức

Một deadlock phổ biến xảy ra khi cả hai đầu đều chờ EOF trước khi gửi response:

```text
Client: gửi request -> chờ EOF để đọc response
Server: chờ EOF để biết request kết thúc -> mới gửi response
```

Nếu client không gọi `shutdownOutput()`, server không nhận được FIN và tiếp tục chờ. Client cũng không nhận response vì server chưa gửi. Hai bên đều chờ nhau.

Để tránh:

- Định nghĩa rõ cách kết thúc request: EOF/half-close, length prefix hoặc delimiter.
- Nếu dùng EOF, sender phải gọi `shutdownOutput()` sau khi gửi xong request.
- Đặt read timeout và deadline tổng để phát hiện peer không hoàn tất framing.
- Không dùng EOF cho từng message trên connection persistent.
- Ghi log protocol phase để biết đang chờ request body, response hay FIN.

## 8. Socket.close() và giải phóng tài nguyên

`Socket.close()` đóng socket cục bộ và các stream liên quan, giải phóng file descriptor/handle cùng tài nguyên network do process sở hữu. Đóng socket cũng là một cách hủy I/O đang chờ ở thread khác; thread đang đọc/ghi có thể nhận `SocketException` hoặc lỗi I/O tương ứng.

`close()` là thao tác kết thúc lifecycle của socket. Khi đã đóng, không dùng lại socket để gửi request mới. Một connection đã half-close cũng thường không phù hợp để đưa trở lại connection pool vì một chiều đã kết thúc và trạng thái protocol không còn là connection song công bình thường.

Một số lưu ý:

- Đóng socket trong `finally` hoặc try-with-resources.
- Đảm bảo chỉ owner của socket quyết định đóng toàn bộ connection.
- Nếu nhiều task dùng chung socket, cần coordination để không một task đóng socket trong khi task khác còn cần đọc/ghi.
- Không giữ socket mở sau khi request hoàn tất chỉ để chờ GC.
- Theo dõi số socket/FD đang mở, connection pool và thời gian giữ kết nối.

### 8.1. SO_LINGER ảnh hưởng đến close

`SO_LINGER` có thể thay đổi hành vi của `close()` khi còn dữ liệu chưa gửi. Với linger dương, `close()` có thể chờ một khoảng thời gian giới hạn để dữ liệu được gửi; với linger bằng 0, một số hệ điều hành thực hiện đóng kiểu abortive, thường khiến peer thấy reset thay vì FIN bình thường.

Không bật `SO_LINGER` tùy tiện để “bảo đảm gửi hết dữ liệu”. Nó có thể làm thread đóng socket bị block và ảnh hưởng latency shutdown. Nếu protocol cần xác nhận response đã được xử lý, hãy dùng acknowledgement ứng dụng thay vì dựa vào `close()` hoặc TCP FIN.

## 9. Phân biệt FIN, RST và EOF

| Sự kiện | Ý nghĩa thường gặp | Biểu hiện phía ứng dụng |
|---|---|---|
| FIN | Peer kết thúc chiều gửi một cách có trật tự | Đọc hết dữ liệu trước FIN rồi nhận EOF (`-1`) |
| RST | Kết nối bị reset/abort | Thường nhận `SocketException` hoặc lỗi I/O thay vì EOF bình thường |
| Local `shutdownInput()` | Ứng dụng cục bộ kết thúc chiều đọc | Các lần đọc sau trả EOF; dữ liệu đến sau bị bỏ theo semantics của socket |
| Local `close()` | Process đóng toàn bộ socket | I/O tiếp theo thất bại; tài nguyên socket được giải phóng |
| Read timeout | Không có dữ liệu trong thời gian chờ cấu hình | `SocketTimeoutException`; socket không nhất thiết đã đóng |

FIN là kết thúc có trật tự của một chiều byte stream. RST là reset bất thường. Tuy nhiên, chi tiết exception và thời điểm quan sát phụ thuộc OS, timing, buffer và API đang dùng. Không phân loại nguyên nhân chỉ từ một exception message; đối chiếu packet capture, log hai đầu và trạng thái connection.

## 10. Timeout: read timeout không phải EOF và không phải close

Với `Socket`, `setSoTimeout(milliseconds)` giới hạn thời gian chờ của một thao tác đọc blocking. Nếu hết thời gian mà chưa có dữ liệu, read ném `SocketTimeoutException`. Timeout này không tự gửi FIN, không tự đóng socket và không có nghĩa peer đã kết thúc luồng.

Sau `SocketTimeoutException`, socket thường vẫn có thể được dùng để đọc tiếp nếu protocol và trạng thái kết nối cho phép. Ứng dụng cần quyết định:

- Tiếp tục chờ nếu deadline tổng còn đủ và protocol cho phép.
- Gửi message cancel hoặc request timeout nếu protocol có hỗ trợ.
- Đóng socket nếu operation không còn hữu ích hoặc connection không còn an toàn để tái sử dụng.

`Socket.connect(endpoint, timeout)` giới hạn thời gian thiết lập kết nối. `SO_TIMEOUT` không phải write timeout cho classic blocking socket. Nếu cần deadline tổng cho gửi/nhận, hãy tính remaining budget bằng `System.nanoTime()` và dùng API/client có hỗ trợ timeout phù hợp; nếu operation hết hạn và không có cách hủy riêng, đóng socket theo ownership.

Không đặt timeout rất lớn rồi xem đó là quản lý lifecycle. Một peer có thể gửi một byte định kỳ để giữ read không timeout trong khi operation tổng đã quá deadline. Deadline tổng phải được kiểm tra độc lập.

## 11. SocketChannel cũng có half-close

`SocketChannel` cung cấp `shutdownInput()` và `shutdownOutput()` tương tự `Socket`. `read()` trả `-1` khi chiều đọc đã kết thúc. Trong non-blocking mode, `read()` có thể trả `0` nếu hiện không có byte để đọc; không được coi `0` là EOF.

```java
try (SocketChannel channel = SocketChannel.open()) {
    channel.configureBlocking(false);
    channel.connect(address);

    // Pseudocode: chờ OP_CONNECT và gọi finishConnect() khi có thể.
    // Sau khi kết nối hoàn tất, ghi hết request qua OP_WRITE;
    // write() có thể ghi một phần hoặc trả 0.
    // Chỉ sau khi buffer request đã hết:
    channel.shutdownOutput();

    // Đọc response qua OP_READ đến khi read() trả -1.
}
```

Đây là pseudocode/skeleton minh họa, không phải vòng lặp non-blocking hoàn chỉnh; code thực tế cần quản lý `Selector`, trạng thái connect/write/read, buffer chưa ghi hết và deadline. `shutdownOutput()` chỉ nên gọi sau khi toàn bộ buffer request đã được ghi xuống channel. Nếu còn byte trong application buffer, chúng sẽ không tự được gửi sau khi output đã shutdown.

Với `SocketChannel`, đóng channel sẽ đóng socket tương ứng. Không đóng channel chỉ vì một lần `read()` trả 0; đó là trạng thái chưa có dữ liệu tại thời điểm hiện tại.

## 12. Half-close trong connection pool và protocol persistent

Connection pool thường quản lý socket để tái sử dụng cho nhiều request. Half-close làm connection không còn hoạt động song công bình thường:

- Nếu output đã shutdown, connection không thể gửi request mới.
- Nếu input đã shutdown, connection không thể nhận response mới.
- Nếu peer gửi FIN, pool cần đánh dấu connection không còn phù hợp để tái sử dụng sau khi đã đọc hết dữ liệu hợp lệ.
- Nếu nhận RST hoặc lỗi I/O, loại connection khỏi pool và không trả về trạng thái idle khỏe mạnh.

Một pool cần phân biệt connection đang active, idle, half-closed, invalid và closed. Health check chỉ kiểm tra `Socket.isConnected()` là không đủ; method này cho biết socket đã từng kết nối thành công, không chứng minh connection hiện còn usable. Có thể kiểm tra `isClosed()`, `isInputShutdown()` và `isOutputShutdown()` để biết trạng thái local, nhưng thao tác I/O hoặc protocol health check mới xác nhận được khả năng trao đổi thực tế.

Với HTTP keep-alive hoặc giao thức persistent khác, việc đóng chiều gửi có thể kết thúc khả năng tái sử dụng connection. Hãy tuân theo framing và lifecycle của protocol thay vì tự áp dụng EOF cho từng request.

## 13. Cancellation: khi nào shutdownInput/Output, khi nào close?

Cancellation nên phản ánh mục tiêu cụ thể:

| Mục tiêu | Hành động có thể phù hợp | Lưu ý |
|---|---|---|
| Đã gửi xong request, vẫn chờ response | `shutdownOutput()` | Không đóng input; chờ response theo deadline |
| Không muốn gửi thêm dữ liệu nhưng vẫn cần nhận thông báo cuối | `shutdownOutput()` | Protocol phải định nghĩa trạng thái kết thúc gửi |
| Không cần nhận thêm dữ liệu nhưng vẫn muốn gửi dữ liệu cuối | `shutdownInput()` | Peer có thể không biết chiều nhận đã bị bỏ |
| Hủy toàn bộ operation và giải phóng socket | `close()` | I/O đang chờ có thể nhận exception; owner phải cleanup |
| Chỉ hết thời gian chờ một lần read | Xử lý `SocketTimeoutException` | Không tự đồng nghĩa phải close; quyết định theo deadline/protocol |

Nếu một task bị cancel khi đang đọc socket, `Thread.interrupt()` không phải lúc nào cũng đủ để giải phóng classic blocking socket I/O. Component sở hữu socket có thể cần đóng socket để unblock read, nhưng phải bảo đảm không ảnh hưởng task khác đang dùng chung connection.

## 14. Theo dõi socket và trạng thái kết nối

Trong service chạy dài, cần quan sát cả số socket lẫn giai đoạn protocol:

| Metric | Ý nghĩa |
|---|---|
| `open_sockets` | Số socket đang mở |
| `active_connections` | Số connection đang xử lý request |
| `idle_connections` | Số connection pool đang chờ tái sử dụng |
| `half_closed_connections` | Số connection có một chiều đã shutdown/EOF |
| `connection_close_total` | Số connection đã đóng |
| `connection_reset_total` | Số lỗi reset được nhận diện |
| `read_eof_total` | Số lần đọc kết thúc bằng EOF |
| `read_timeout_total` | Số lần read timeout |
| `socket_open_duration` | Thời gian giữ socket |
| `bytes_read` / `bytes_written` | Lưu lượng theo connection hoặc service |
| `connection_pool_pending` | Số borrower đang chờ connection |

Không dùng remote IP, user ID hoặc connection ID làm label metric có cardinality cao. Có thể đưa ID vào trace/log có sampling để điều tra từng connection.

Khi chẩn đoán, đối chiếu:

- Thread dump để tìm thread đang block trong read/write.
- FD/socket count của process.
- Connection pool active/idle/pending.
- FIN/RST và retransmission trong packet capture nếu có quyền thu thập.
- Log protocol phase: đang đọc header, body, chờ EOF hay gửi response.
- Timeout và deadline của request.

## 15. Các lỗi thiết kế thường gặp

- **Gọi `close()` sau khi gửi request nhưng trước khi đọc response:** đóng cả hai chiều. Dùng `shutdownOutput()` nếu protocol cần half-close.
- **Cho rằng EOF có nghĩa socket đã đóng hoàn toàn:** EOF chỉ cho biết chiều đọc đã kết thúc. Socket local có thể vẫn gửi được.
- **Chờ EOF trong protocol persistent:** peer không gửi FIN vì connection còn dùng cho request khác. Dùng message framing.
- **Cả hai bên cùng chờ EOF:** không bên nào gửi response. Định nghĩa rõ bên nào half-close và khi nào.
- **Đóng riêng InputStream/OutputStream để half-close:** stream lấy từ Socket khi đóng sẽ đóng socket liên quan. Dùng `shutdownInput/Output()`.
- **Coi read timeout là EOF:** timeout là không có dữ liệu trong khoảng chờ; socket không nhất thiết đã đóng.
- **Coi `flush()` là peer đã nhận dữ liệu:** flush không phải acknowledgement. Dùng response/ack ở tầng ứng dụng.
- **Đưa half-closed socket trở lại pool:** connection không còn đủ hai chiều cho request mới. Đánh dấu invalid/closed theo protocol.
- **Dựa vào `isConnected()` để health check:** socket có thể đã từng kết nối nhưng hiện đã đóng hoặc peer đã mất. Kiểm tra trạng thái và protocol.
- **Dùng EOF làm message delimiter nhưng không giới hạn payload:** peer có thể gửi vô hạn. Đặt maximum bytes và deadline.
- **Không đóng socket khi cancellation:** thread và FD có thể bị giữ lâu. Owner phải hủy I/O và close đúng lifecycle.

## 16. Checklist triển khai

- Protocol có quy định rõ framing và điều kiện kết thúc request không?
- EOF có thực sự được dùng làm delimiter hay chỉ là trạng thái kết thúc luồng?
- Nếu dùng half-close, đầu gửi có gọi `shutdownOutput()` sau khi gửi xong không?
- Đầu nhận có thể gửi response sau khi nhận EOF không?
- Code có phân biệt `shutdownInput()`, `shutdownOutput()` và `close()` không?
- Có đóng stream lấy từ Socket vô tình làm đóng toàn bộ connection không?
- Có giới hạn kích thước request/response và deadline tổng không?
- Có phân biệt EOF, RST, `SocketTimeoutException` và local close không?
- Cancellation có đóng socket khi cần unblock I/O và có owner rõ ràng không?
- Connection half-closed có bị loại khỏi pool không?
- Socket/FD count, read timeout, EOF, reset và connection duration có được theo dõi không?
- Đã kiểm thử peer gửi FIN, RST, không gửi FIN, gửi chậm và disconnect giữa chừng chưa?

## 17. Kết luận

Half-close cho phép kết thúc một chiều của TCP mà vẫn giữ chiều ngược lại hoạt động. Trong Java, `shutdownOutput()` thường được dùng để báo đã gửi xong request nhưng vẫn tiếp tục đọc response; EOF (`-1` từ `InputStream`) cho biết chiều đọc đã kết thúc, không chứng minh toàn bộ socket đã đóng. `shutdownInput()` kết thúc chiều nhận cục bộ, còn `close()` đóng cả socket và giải phóng tài nguyên.

Hãy dùng EOF làm ranh giới message chỉ khi protocol quy định sender half-close sau đúng một request; với connection persistent, cần framing riêng. Đặt timeout/deadline, giới hạn payload, quản lý ownership khi cancellation và loại connection half-closed khỏi pool tái sử dụng. Phân biệt FIN, RST, EOF và read timeout giúp ứng dụng xử lý đúng lifecycle socket, tránh deadlock chờ EOF và tránh giữ file descriptor hoặc connection không còn hữu ích.

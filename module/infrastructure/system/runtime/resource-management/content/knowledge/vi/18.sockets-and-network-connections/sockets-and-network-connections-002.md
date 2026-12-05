# Ownership của socket, input stream và output stream

## Mục tiêu

Một kết nối TCP trong Java thường được biểu diễn bằng Socket cùng hai luồng dữ liệu: InputStream để nhận byte và OutputStream để gửi byte. Ba đối tượng này có vẻ là ba tài nguyên riêng, nhưng vòng đời của chúng gắn chặt với nhau. Đóng một trong hai stream do Socket cung cấp sẽ đóng Socket; đóng Socket cũng đóng cả hai stream.

Nếu nhiều thành phần cùng nghĩ mình là owner, một thành phần có thể vô tình đóng kết nối khi thành phần khác vẫn đang đọc hoặc ghi. Ngược lại, nếu không ai nhận ownership rõ ràng, socket và file descriptor có thể bị giữ lại sau khi request hoàn tất, làm cạn cổng kết nối hoặc tài nguyên của process.

Sau bài học, người học có thể:

- Xác định owner của Socket và các stream gắn với nó.
- Hiểu quan hệ vòng đời giữa Socket, InputStream và OutputStream.
- Dùng try-with-resources mà không vô tình đóng kết nối quá sớm.
- Phân biệt close toàn socket với shutdownInput và shutdownOutput.
- Chuyển ownership của accepted socket sang worker một cách an toàn.
- Thiết kế API không để nhiều thành phần cùng đóng một kết nối.
- Xử lý timeout, lỗi I/O, cancellation và connection pool theo đúng ownership.

Các ví dụ tập trung vào TCP Socket trong Java. Một số API như HTTP client, TLS socket, SocketChannel hoặc connection pool có hợp đồng riêng; cần kiểm tra tài liệu của implementation trước khi áp dụng cách đóng tài nguyên.

## 1. Một Socket, hai luồng dữ liệu

Khi tạo kết nối TCP bằng Socket, ứng dụng có thể lấy:

- InputStream từ Socket.getInputStream() để đọc dữ liệu nhận được.
- OutputStream từ Socket.getOutputStream() để ghi dữ liệu gửi đi.

Hai stream cùng đại diện cho hai hướng truyền dữ liệu của một kết nối. Chúng không phải hai socket độc lập và cũng không có vòng đời độc lập.

~~~text
                 Socket
                    |
          +---------+---------+
          |                   |
          v                   v
     InputStream         OutputStream
       đọc byte             ghi byte
          |                   |
          +---------+---------+
                    |
              TCP connection
~~~

Một Socket owner chịu trách nhiệm kết thúc kết nối và bảo đảm cả hai hướng truyền được giải phóng. Các wrapper như BufferedInputStream, BufferedOutputStream, DataInputStream hoặc BufferedWriter chỉ bọc stream bên dưới; chúng không tạo ra một kết nối TCP mới.

## 2. Quy tắc close quan trọng của Socket

Java định nghĩa các quan hệ sau:

- Gọi Socket.close() đóng socket và các stream liên quan.
- Đóng InputStream được trả về từ Socket.getInputStream() cũng đóng socket liên quan.
- Đóng OutputStream được trả về từ Socket.getOutputStream() cũng đóng socket liên quan.
- Sau khi socket đóng, không thể tiếp tục sử dụng hai stream đó để giao tiếp.

Do đó, không thể coi việc đóng InputStream chỉ giải phóng hướng đọc còn OutputStream tiếp tục hoạt động. Nếu muốn ngừng một hướng truyền mà giữ hướng còn lại, phải dùng các phương thức half-close của Socket.

### Ví dụ đóng một stream làm đóng toàn kết nối

~~~java
Socket socket = new Socket(host, port);
InputStream input = socket.getInputStream();
OutputStream output = socket.getOutputStream();

input.close();

// Socket đã đóng; không thể tiếp tục ghi qua output.
output.write(data);
~~~

Sau input.close(), lời gọi ghi không còn hợp lệ vì socket đã đóng. Tương tự, output.close() cũng đóng socket và làm hướng đọc không còn sử dụng được.

Đây là nguồn lỗi phổ biến khi một helper method chỉ muốn giải phóng stream mà không biết stream đó thuộc về Socket do caller sở hữu.

## 3. Chọn một owner cho toàn bộ Socket

Một quy tắc đơn giản và dễ kiểm tra là: thành phần tạo hoặc nhận quyền sở hữu Socket chịu trách nhiệm đóng Socket đúng một lần ở ranh giới vòng đời.

Các thành phần khác có thể:

- Nhận Socket để thực hiện giao thức.
- Đọc và ghi qua stream được cung cấp.
- Dùng wrapper để buffer hoặc chuyển đổi byte.
- Báo lỗi cho owner khi không thể tiếp tục.

Nhưng các helper không được tự ý đóng stream gốc nếu hợp đồng không trao quyền đó cho chúng.

### Ownership trong một lời gọi đồng bộ

~~~java
public Response callServer(
        String host,
        int port,
        byte[] request) throws IOException {
    try (Socket socket = new Socket()) {
        socket.connect(
            new InetSocketAddress(host, port),
            3000
        );
        socket.setSoTimeout(5000);

        InputStream input =
            new BufferedInputStream(socket.getInputStream());
        OutputStream output =
            new BufferedOutputStream(socket.getOutputStream());

        output.write(request);
        output.flush();

        return readResponse(input);
    }
}
~~~

Socket là tài nguyên được quản lý bằng try-with-resources. Hai wrapper chỉ sống trong scope của socket; khi rời scope, socket đóng cả hai stream nền. Ví dụ này giả định readResponse() đọc xong response theo framing của giao thức và không đóng input.

Không khai báo cả Socket, InputStream và OutputStream thành ba tài nguyên độc lập trong try-with-resources nếu cần giữ kết nối full-duplex. Khi đóng wrapper output, nó đóng stream nền và kéo theo đóng Socket trước khi code có thể tiếp tục đọc response.

## 4. Wrapper stream kế thừa ownership của stream nền

Các wrapper thường gọi close() trên stream mà chúng bọc:

| Wrapper | Tác động khi close |
| --- | --- |
| BufferedInputStream | Đóng InputStream bên dưới |
| BufferedOutputStream | Đóng OutputStream bên dưới |
| DataInputStream | Đóng InputStream bên dưới |
| DataOutputStream | Đóng OutputStream bên dưới |
| InputStreamReader / BufferedReader | Đóng reader và stream bên dưới |
| OutputStreamWriter / BufferedWriter | Đóng writer và stream bên dưới |
| ObjectInputStream | Đóng stream đầu vào bên dưới |
| ObjectOutputStream | Đóng stream đầu ra bên dưới |
| PrintWriter | Đóng writer bên dưới; cần chú ý cách báo lỗi I/O |

Nếu stream nền đến từ Socket, đóng wrapper thường dẫn tới đóng Socket. Việc bọc stream không chuyển quyền sở hữu socket thành một tài nguyên độc lập.

### Helper không nên tự đóng stream mượn

Mẫu dễ gây lỗi:

~~~java
void writeMessage(OutputStream output, byte[] message)
        throws IOException {
    try (OutputStream owned = output) {
        owned.write(message);
    }
}
~~~

Phương thức này tự đóng stream mà caller truyền vào. Nếu stream thuộc về Socket session đang được dùng tiếp để đọc response, kết nối sẽ bị đóng ngoài dự kiến.

Mẫu tốt hơn khi helper chỉ mượn stream:

~~~java
void writeMessage(OutputStream output, byte[] message)
        throws IOException {
    output.write(message);
    output.flush();
}
~~~

Hợp đồng của phương thức cần nói rõ stream là borrowed resource: helper không đóng nó. Owner của Socket sẽ đóng kết nối khi toàn bộ giao dịch kết thúc.

Nếu một phương thức nhận tài nguyên và có trách nhiệm đóng, hãy thể hiện rõ bằng tên hoặc tài liệu API, ví dụ consumeAndClose() hoặc một abstraction AutoCloseable có ownership riêng.

## 5. Flush không giống close

BufferedOutputStream và BufferedWriter có thể giữ dữ liệu trong buffer ở phía ứng dụng. Gọi flush() đẩy dữ liệu đang buffer xuống stream bên dưới mà không đóng stream.

~~~java
BufferedOutputStream output =
    new BufferedOutputStream(socket.getOutputStream());

output.write(requestBytes);
output.flush();

// Vẫn có thể tiếp tục đọc response từ socket.
Response response = readResponse(socket.getInputStream());
~~~

Đối với giao thức request/response, flush thường cần thiết trước khi chờ response để dữ liệu request không còn nằm trong buffer của ứng dụng.

Flush không bảo đảm peer đã nhận, xử lý hoặc commit dữ liệu. Nó chỉ chuyển dữ liệu qua lớp stream bên dưới; trạng thái giao tiếp cuối cùng phải được xác nhận theo giao thức ứng dụng.

Không dùng close() chỉ để ép buffer được ghi nếu vẫn cần đọc hoặc ghi tiếp trên cùng socket. Gọi flush() cho buffer rồi tiếp tục phiên giao tiếp.

## 6. Half-close: đóng một hướng truyền

TCP hỗ trợ đóng độc lập hướng gửi và hướng nhận. Socket cung cấp:

- shutdownOutput(): ngừng gửi dữ liệu từ phía local; peer sẽ nhận EOF sau khi dữ liệu đã gửi trước đó được chuyển đi.
- shutdownInput(): ngừng nhận dữ liệu; các lần đọc tiếp theo trả EOF và dữ liệu đến sau đó bị loại bỏ.

Hai phương thức này khác với close(). Socket vẫn có thể được dùng theo hướng còn lại sau một half-close phù hợp.

### Gửi request, báo EOF rồi đọc response

Một số giao thức dùng EOF để báo rằng client đã gửi xong phần request:

~~~java
try (Socket socket = new Socket()) {
    socket.connect(new InetSocketAddress(host, port), 3000);
    socket.setSoTimeout(5000);

    BufferedOutputStream output =
        new BufferedOutputStream(socket.getOutputStream());
    InputStream input =
        new BufferedInputStream(socket.getInputStream());

    output.write(requestBytes);
    output.flush();
    socket.shutdownOutput();

    byte[] response = readUntilEof(input);
    processResponse(response);
}
~~~

Thứ tự rất quan trọng: flush buffer trước, sau đó shutdownOutput(). Client vẫn đọc response cho đến khi peer đóng hướng gửi của họ. Cuối cùng try-with-resources đóng toàn bộ Socket.

Nếu gọi output.close() thay cho shutdownOutput(), Socket sẽ bị đóng hoàn toàn theo hợp đồng của stream; client có thể mất khả năng đọc response.

### Khi nào dùng shutdownInput()?

shutdownInput() hữu ích khi ứng dụng quyết định không nhận thêm dữ liệu nhưng vẫn muốn giữ hướng gửi trong một khoảng thời gian. Nó không phải cách giải phóng riêng InputStream để tiếp tục dùng OutputStream bằng cách gọi input.close().

Hãy chỉ dùng half-close khi giao thức có ý nghĩa rõ ràng cho EOF hoặc việc ngừng một hướng truyền. Nhiều giao thức ứng dụng yêu cầu giữ cả hai hướng cho tới khi trao đổi hoàn tất.

## 7. Đóng Socket từ thread khác để hủy I/O

Một thread có thể đang block trong read() trong khi owner nhận yêu cầu cancellation. Với Socket cổ điển, đóng Socket từ owner thường làm thao tác I/O đang chờ kết thúc bằng IOException hoặc SocketException.

Ví dụ mô hình:

~~~text
Owner / lifecycle thread
       |
       | socket.close()
       v
     Socket ------------------+
       ^                      |
       |                      v
       +---------------- Reader thread
                              đang block read()
                              nhận IOException
                              chạy cleanup
~~~

Đây là một cách đánh thức worker đang chờ I/O, nhưng phải có ownership rõ ràng: owner được phép đóng Socket, worker biết rằng lỗi do cancellation có thể xảy ra và không báo nhầm thành lỗi giao thức thông thường.

Không để nhiều thành phần tùy tiện đóng cùng một Socket. Một owner duy nhất nên điều phối cancellation và close; các thành phần còn lại báo yêu cầu dừng hoặc kết thúc phần việc của mình.

## 8. Timeout cho kết nối và thao tác đọc

Một Socket có thể giữ tài nguyên rất lâu nếu connect hoặc read chờ vô hạn. Đặt timeout phù hợp với deadline của request.

### Connect timeout

~~~java
Socket socket = new Socket();
try {
    socket.connect(
        new InetSocketAddress(host, port),
        3000
    );
    communicate(socket);
} finally {
    socket.close();
}
~~~

Tham số timeout giới hạn thời gian chờ thiết lập kết nối. Nếu connect thất bại hoặc timeout, owner vẫn phải đóng Socket đã tạo.

### Read timeout

~~~java
socket.setSoTimeout(5000);
~~~

Read timeout áp dụng cho thao tác đọc từ Socket. Khi hết thời gian, read ném SocketTimeoutException. Socket vẫn còn mở; ứng dụng có thể quyết định retry, tiếp tục chờ hoặc đóng kết nối theo chính sách.

Timeout không tự đóng socket. Owner phải quyết định vòng đời sau timeout và bảo đảm không để connection nằm trong trạng thái không còn được quản lý.

### Timeout không phải deadline tổng

Nếu một giao dịch có nhiều lần đọc, mỗi lần đọc có thể tiêu thụ gần hết read timeout. Tổng thời gian giao dịch vì vậy có thể lớn hơn timeout cấu hình.

Nên tính deadline tổng bằng đồng hồ monotonic và đặt thời gian còn lại cho từng thao tác. Khi deadline hết, owner yêu cầu dừng, đóng socket nếu cần và chờ worker kết thúc trong giới hạn.

## 9. Client socket: đóng trên mọi đường thoát

Client thường mở một socket cho một giao dịch hoặc một phiên. Dùng try-with-resources để đóng socket khi thành công, lỗi giao thức, timeout hoặc exception:

~~~java
public Result request(
        String host,
        int port,
        byte[] payload) throws IOException {
    try (Socket socket = new Socket()) {
        socket.connect(
            new InetSocketAddress(host, port),
            2000
        );
        socket.setSoTimeout(4000);

        InputStream input = socket.getInputStream();
        OutputStream output = socket.getOutputStream();

        writeFrame(output, payload);
        output.flush();

        return readFrame(input);
    }
}
~~~

Socket là owner tài nguyên trong scope này. InputStream và OutputStream được mượn để thực hiện giao thức; chúng không được đóng độc lập giữa phiên.

Nếu cần retry, mỗi lần thử phải có vòng đời Socket riêng. Đừng giữ socket lỗi rồi tái sử dụng như thể nó vẫn ở trạng thái hợp lệ.

## 10. ServerSocket và accepted Socket là hai tài nguyên khác nhau

ServerSocket lắng nghe kết nối mới. Mỗi lần accept() thành công, server nhận một Socket riêng đại diện cho client đó.

Đóng ServerSocket:

- Ngừng listener và giải phóng cổng lắng nghe.
- Làm thao tác accept() đang block kết thúc bằng lỗi socket.
- Không tự động đóng tất cả các Socket đã accept trước đó.

Mỗi accepted Socket cần owner riêng, thường là worker hoặc connection handler. Vì vậy server cần quản lý cả listener lẫn tập các connection đang hoạt động.

~~~text
ServerSocket (listener owner)
       |
       +-- accept() --> Socket A --> Handler A
       |
       +-- accept() --> Socket B --> Handler B
       |
       +-- accept() --> Socket C --> Handler C
~~~

Listener và accepted sockets có vòng đời độc lập. Shutdown listener không thay thế việc đóng các connection handler đang chạy.

## 11. Chuyển ownership accepted Socket sang worker

Khi server submit accepted Socket sang executor, ownership phải được chuyển rõ ràng:

1. Accept loop tạo hoặc nhận Socket.
2. Accept loop chuyển quyền sở hữu cho handler bằng cách submit task.
3. Handler đóng Socket trong try-with-resources.
4. Nếu executor từ chối task, accept loop vẫn còn ownership và phải đóng Socket.

Ví dụ:

~~~java
Socket client = server.accept();

try {
    executor.execute(() -> {
        try (Socket ownedSocket = client) {
            handleClient(ownedSocket);
        } catch (IOException e) {
            recordClientFailure(e);
        }
    });
} catch (RejectedExecutionException e) {
    try {
        client.close();
    } catch (IOException closeError) {
        e.addSuppressed(closeError);
    }
    recordRejectedConnection(e);
}
~~~

Khi execute() thành công, handler chịu trách nhiệm đóng socket. Khi execute() thất bại, handler không chạy nên accept loop phải đóng socket. Nếu bỏ qua nhánh rejection, mỗi lần executor quá tải có thể làm rò rỉ một accepted socket.

Không đóng client ngay sau execute() thành công; điều đó sẽ làm handler nhận một socket đã đóng.

## 12. Server shutdown và connection đang hoạt động

Một server thường cần hai giai đoạn:

1. Dừng nhận kết nối mới bằng cách đóng ServerSocket.
2. Cho các handler hiện tại hoàn tất trong grace period; sau deadline thì yêu cầu hủy và đóng các socket còn lại.

Một registry connection có thể giúp owner theo dõi accepted sockets:

~~~java
private final Set<Socket> activeSockets =
    ConcurrentHashMap.newKeySet();
~~~

Handler đăng ký socket khi bắt đầu và gỡ khỏi registry khi kết thúc:

~~~java
void handleOwned(Socket socket) {
    activeSockets.add(socket);
    try (Socket owned = socket) {
        handleClient(owned);
    } catch (IOException e) {
        recordClientFailure(e);
    } finally {
        activeSockets.remove(socket);
    }
}
~~~

Khi shutdown hết grace period, lifecycle owner có thể đóng các socket còn lại để đánh thức handler đang block. Cần đồng bộ với bước đóng listener và tránh đóng socket mới sau khi registry đã chuyển sang trạng thái stopping.

Ví dụ chỉ minh họa ownership; triển khai production cần bảo vệ race giữa accept, đăng ký socket và shutdown. Một cách là dùng lifecycle lock hoặc trạng thái stopping kết hợp đăng ký atomically: nếu shutdown đã bắt đầu, socket mới accept phải được đóng ngay.

## 13. Connection pool: borrower sở hữu lease, pool sở hữu socket

Trong một connection pool, caller thường mượn một connection hoặc lease từ pool. Caller không nhất thiết sở hữu socket TCP vật lý.

Phân biệt:

- Pool tạo, lưu trữ, kiểm tra và đóng physical connection.
- Borrower sở hữu lease trong khoảng thời gian mượn.
- Borrower phải trả lease theo API của pool.
- Pool quyết định tái sử dụng hay loại bỏ physical connection.

Không tự đóng raw Socket hoặc stream bên dưới một connection đang được pool quản lý, trừ khi API pool quy định rõ điều đó. Làm vậy có thể khiến pool tưởng connection còn hợp lệ và cấp nó cho borrower tiếp theo.

~~~text
Connection Pool
  owns physical socket
       |
       | borrow
       v
Borrower owns lease
       |
       | use / return
       v
Pool validates and reuses or closes socket
~~~

### API lease có thể AutoCloseable

Một số client hoặc pool dùng close() trên logical connection để trả lease về pool thay vì đóng socket vật lý. Đây là hợp đồng của thư viện cụ thể; không suy luận chỉ từ tên phương thức close().

Đọc tài liệu API để biết:

- close() trả lease hay đóng physical socket?
- Stream lấy từ connection có thể đóng riêng không?
- Lỗi I/O làm connection bị đánh dấu invalid như thế nào?
- Ai chịu trách nhiệm validate và evict connection hỏng?
- Borrower có được giữ connection qua nhiều request không?

## 14. Không để stream thoát khỏi scope của connection

Một API trả InputStream có thể vô tình kéo dài vòng đời Socket:

~~~java
public InputStream openResponse() throws IOException {
    Socket socket = connect();
    return socket.getInputStream();
}
~~~

Caller chỉ nhận stream và không có handle rõ ràng để đóng Socket hoặc biết rằng đóng stream sẽ đóng toàn bộ connection. Nếu caller quên close, socket có thể bị leak.

Thiết kế tốt hơn là trả một session có ownership tường minh:

~~~java
try (SocketSession session = openSession()) {
    session.writeRequest(request);
    return session.readResponse();
}
~~~

SocketSession triển khai AutoCloseable và giữ Socket bên trong. Nó có thể cung cấp phương thức đọc/ghi thay vì trả raw stream cho nhiều caller. close() của session đóng Socket đúng một nơi.

Nếu cần trả stream, API phải nói rõ caller sở hữu stream và stream đó gắn với vòng đời connection; caller phải đóng nó trước khi session được giải phóng.

## 15. InputStream và OutputStream có thể được dùng đồng thời?

TCP hỗ trợ truyền hai chiều đồng thời. Một thread có thể đọc trong khi thread khác ghi trên cùng Socket, miễn là giao thức và cách dùng stream được đồng bộ đúng.

Tuy nhiên:

- Không để hai thread cùng đọc một InputStream nếu giao thức không có cơ chế phân chia frame rõ ràng.
- Nhiều thread ghi cùng OutputStream có thể trộn byte của các message; cần một writer thread hoặc lock theo frame.
- Một thread đóng stream sẽ đóng Socket và ảnh hưởng thread còn lại.
- Socket.close() từ owner có thể làm các thao tác đọc/ghi đang chờ kết thúc.

Ví dụ:

~~~java
ExecutorService ioWorkers = Executors.newFixedThreadPool(2);

Future<?> reader = ioWorkers.submit(() -> readLoop(socket));
Future<?> writer = ioWorkers.submit(() -> writeLoop(socket));
~~~

Nếu dùng hai worker như vậy, owner phải điều phối shutdown: yêu cầu dừng writer, đóng socket khi cần đánh thức reader, chờ cả hai worker kết thúc và chỉ sau đó báo session đã cleanup xong.

## 16. Đóng socket khi lỗi và giữ nguyên nguyên nhân chính

Try-with-resources giúp đóng Socket ngay cả khi đọc hoặc ghi ném IOException:

~~~java
try (Socket socket = connect()) {
    exchange(socket);
} catch (IOException e) {
    reportNetworkFailure(e);
}
~~~

Nếu close() cũng thất bại khi đang xử lý một exception khác, Java lưu lỗi đóng dưới dạng suppressed exception. Có thể xem bằng getSuppressed() khi điều tra.

Không thay thế lỗi gốc bằng lỗi close nếu nguyên nhân chính là lỗi đọc hoặc ghi. Ghi log nguyên nhân chính và suppressed exceptions để có đầy đủ bối cảnh.

### Không bỏ qua lỗi trong PrintWriter

PrintWriter thường không ném IOException từ các phương thức print/println/write; nó lưu trạng thái lỗi nội bộ. Nếu dùng PrintWriter trên Socket, cần gọi checkError() hoặc ưu tiên writer/stream có hợp đồng báo lỗi rõ ràng.

Đóng PrintWriter vẫn đóng writer và stream bên dưới, vì vậy có thể đóng Socket. Đừng để helper tạo PrintWriter rồi tự close khi session còn cần dùng.

## 17. SocketChannel và stream adapter

Java NIO có SocketChannel, một channel đại diện cho kết nối socket. Đóng SocketChannel sẽ đóng channel và socket liên quan.

Channels.newInputStream(channel) và Channels.newOutputStream(channel) tạo stream adapter cho channel. Các adapter này gắn với channel và có thể đóng channel khi close.

Nếu cùng một channel được bọc thành input và output adapter, đừng coi hai adapter là tài nguyên độc lập. Đóng một adapter có thể đóng channel và làm adapter còn lại không dùng được.

Hãy chọn một owner cho SocketChannel; các adapter là view hoặc wrapper mượn channel đó. Owner đóng channel khi phiên kết thúc.

## 18. Tài nguyên mạng ngoài file descriptor

Đóng Socket giải phóng tài nguyên của process, nhưng trạng thái TCP trong kernel có thể còn tồn tại một thời gian:

- Kết nối đóng bình thường có thể đi vào TIME_WAIT ở một đầu theo TCP state machine.
- TIME_WAIT không đồng nghĩa với Socket object hoặc file descriptor của ứng dụng vẫn đang mở.
- Nhiều kết nối ngắn có thể làm tăng áp lực lên ephemeral port và bảng trạng thái mạng.
- Kết nối không đóng hoặc giữ lâu có thể làm tăng số descriptor, memory kernel và connection state.

Không xử lý TIME_WAIT bằng cách bỏ qua close hoặc tùy tiện thay đổi cấu hình TCP. Trước hết xác định ứng dụng có giữ Socket ngoài ý muốn, mở quá nhiều kết nối ngắn hay thiếu connection reuse.

Connection pool hoặc keep-alive có thể giảm chi phí tạo kết nối, nhưng làm ownership và giới hạn số kết nối trở nên quan trọng hơn.

## 19. Các lỗi ownership thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Helper đóng InputStream được mượn | Socket đóng trước khi response được đọc | Quy định borrowed stream và không close trong helper |
| Đóng OutputStream để flush | Socket đóng, mất khả năng đọc tiếp | Gọi flush() |
| Dùng close() khi chỉ muốn báo đã gửi xong | Đóng cả hai hướng | Dùng shutdownOutput() sau khi flush |
| Tạo wrapper rồi quên close Socket owner | Giữ file descriptor và connection | Đặt Socket trong try-with-resources |
| Submit accepted Socket nhưng không xử lý rejection | Socket bị leak khi executor từ chối | Đóng socket trong nhánh rejection |
| Đóng ServerSocket và nghĩ accepted sockets tự đóng | Handler vẫn giữ connection | Theo dõi và dừng từng accepted Socket |
| Borrower đóng physical socket trong pool | Pool cấp lại connection hỏng | Trả lease theo API pool |
| Trả raw stream ra khỏi phương thức | Ownership mơ hồ và dễ leak | Trả session AutoCloseable hoặc ghi rõ transfer |
| Hai writer ghi cùng stream không đồng bộ | Byte của message có thể xen kẽ | Một writer hoặc lock theo frame |
| Bắt IOException rồi tiếp tục dùng socket | Dùng connection có thể đã hỏng | Đánh dấu invalid và đóng theo owner |

## 20. Kiểm thử vòng đời Socket

Kiểm thử ownership cần xác nhận cả hành vi giao thức và việc giải phóng tài nguyên:

1. Khi request thành công, socket được đóng đúng lúc.
2. Khi connect timeout, socket đã tạo được đóng.
3. Khi read timeout, chính sách retry hoặc close được thực hiện.
4. Khi helper ném IOException, owner vẫn đóng socket.
5. Khi accepted socket được submit thành công, handler đóng socket.
6. Khi executor từ chối, accept loop đóng accepted socket.
7. Khi server shutdown, accept() được đánh thức và listener đóng.
8. Khi handler đang block, owner có thể đóng socket để hủy I/O.
9. Khi dùng half-close, hướng còn lại vẫn hoạt động theo giao thức.
10. Khi dùng pool, lease được trả về dù có exception.

Có thể dùng loopback server trên cổng động trong test để tránh phụ thuộc dịch vụ bên ngoài. Đồng bộ test bằng latch hoặc barrier thay vì sleep tùy ý. Xác nhận socket đã đóng bằng Socket.isClosed() trên handle được test quản lý, đồng thời xác nhận server quan sát EOF hoặc lỗi kết nối theo giao thức.

Socket.isClosed() phản ánh trạng thái local của đối tượng Socket; nó không chứng minh peer đã nhận toàn bộ dữ liệu hay ứng dụng phía peer đã xử lý request. Dùng acknowledgement ở tầng giao thức nếu cần xác nhận điều đó.

## 21. Checklist ownership cho Socket và stream

- [ ] Mỗi Socket có một owner chịu trách nhiệm close.
- [ ] InputStream và OutputStream được xem là hai hướng của cùng Socket.
- [ ] Không đóng một stream mượn khi owner còn cần dùng kết nối.
- [ ] Wrapper stream không được coi là tài nguyên độc lập với Socket nền.
- [ ] Dùng flush() để đẩy buffer mà không đóng kết nối.
- [ ] Chỉ dùng shutdownInput()/shutdownOutput() khi giao thức yêu cầu half-close.
- [ ] Socket nằm trong try-with-resources hoặc lifecycle handle tương đương.
- [ ] Connect timeout và read timeout phù hợp với deadline.
- [ ] Accepted Socket được chuyển ownership cho handler rõ ràng.
- [ ] Executor rejection đóng accepted Socket chưa được giao.
- [ ] Server shutdown đóng listener và quản lý accepted sockets riêng.
- [ ] Borrower trả lease thay vì đóng physical socket của pool.
- [ ] SocketChannel và stream adapter có một owner chung.
- [ ] Cleanup chạy khi thành công, lỗi, timeout và cancellation.
- [ ] Test xác nhận local close, peer EOF và cleanup theo hợp đồng.

Socket sở hữu cả InputStream và OutputStream; đóng một stream do Socket cung cấp sẽ đóng toàn bộ kết nối. Vì vậy, hãy giao ownership cho một thành phần duy nhất, để các helper chỉ mượn stream, dùng flush khi cần đẩy buffer và dùng shutdownOutput hoặc shutdownInput khi giao thức cần half-close. Với server, accepted socket phải được chuyển cho handler hoặc được đóng nếu submit thất bại; với connection pool, borrower trả lease còn pool quản lý socket vật lý. Ownership rõ ràng giúp tránh đóng nhầm kết nối đang hoạt động và tránh rò rỉ file descriptor, socket hoặc cổng kết nối.

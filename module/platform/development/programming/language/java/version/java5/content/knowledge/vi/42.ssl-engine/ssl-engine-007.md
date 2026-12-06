# BUFFER_UNDERFLOW, BUFFER_OVERFLOW và điều chỉnh bộ đệm

## 1. Vì sao SSLEngine cần điều chỉnh buffer?

`SSLEngine` mã hóa và giải mã TLS theo kiểu non-blocking: ứng dụng tự cấp dữ liệu đầu vào và buffer đầu ra cho mỗi lần `wrap` hoặc `unwrap`. Kích thước dữ liệu TLS thay đổi theo record, handshake, certificate, cipher suite và dữ liệu ứng dụng. Một buffer được cấp ban đầu có thể không đủ cho lần xử lý tiếp theo.

Hai trạng thái cần xử lý đúng:

- `BUFFER_UNDERFLOW`: dữ liệu đầu vào hiện có chưa đủ để xử lý một đơn vị TLS tiếp theo. Ứng dụng thường phải giữ lại byte chưa tiêu thụ và đọc thêm.
- `BUFFER_OVERFLOW`: buffer đích không còn đủ chỗ để ghi kết quả. Ứng dụng cần giải phóng chỗ, tăng dung lượng hoặc xử lý dữ liệu đã tạo rồi thử tiếp.

Hai trạng thái này không tự động có nghĩa kết nối bị hỏng. Chúng là tín hiệu để ứng dụng điều chỉnh luồng I/O và dung lượng bộ đệm.

## 2. Bốn buffer trong mô hình SSLEngine

Một kết nối TLS non-blocking thường dùng bốn buffer:

| Buffer | Dữ liệu | Hướng |
| --- | --- | --- |
| `appOut` | Plaintext ứng dụng cần gửi | Ứng dụng ghi, `wrap` đọc |
| `netOut` | TLS ciphertext cần gửi qua socket | `wrap` ghi, socket ghi |
| `netIn` | TLS ciphertext nhận từ socket | Socket ghi, `unwrap` đọc |
| `appIn` | Plaintext sau giải mã | `unwrap` ghi, ứng dụng đọc |

`wrap` biến plaintext trong appOut thành TLS bytes trong netOut. `unwrap` biến TLS bytes trong netIn thành plaintext trong appIn.

Không dùng nhầm buffer đầu vào và đầu ra. Ví dụ, tăng appIn khi `wrap` bị overflow không giải quyết được vấn đề; target của `wrap` là netOut.

## 3. Buffer có hai chế độ: write và read

`ByteBuffer` dùng position, limit và capacity để quản lý dữ liệu:

- Write mode: ứng dụng ghi byte vào buffer; position tiến lên, limit thường bằng capacity.
- Read mode: ứng dụng đọc byte đã ghi; position bắt đầu từ đầu dữ liệu, limit đánh dấu cuối dữ liệu hợp lệ.
- `flip()` chuyển từ write mode sang read mode.
- `compact()` giữ lại byte chưa đọc và chuyển buffer về write mode.
- `clear()` bỏ trạng thái dữ liệu hiện tại và chuẩn bị ghi từ đầu; nó không xóa byte trong bộ nhớ.

Ví dụ:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(1024);

buffer.put(data);      // write mode
buffer.flip();         // read mode
consume(buffer);
buffer.compact();      // giữ byte chưa consume, quay lại write mode
~~~

Gọi `clear()` khi vẫn còn byte chưa xử lý sẽ làm mất dấu những byte đó. Trong TLS, byte ciphertext chưa tiêu thụ có thể là phần đầu của record tiếp theo; phải giữ chúng qua lần đọc socket kế tiếp.

## 4. Ý nghĩa chính xác của BUFFER_UNDERFLOW

`BUFFER_UNDERFLOW` thường xuất hiện từ `SSLEngine.unwrap` khi `netIn` chưa có đủ byte để xử lý TLS record tiếp theo.

Ví dụ, socket mới đọc được một phần header hoặc một phần record. Engine chưa thể hoàn thành việc giải mã nên yêu cầu thêm dữ liệu.

Hành động đúng:

1. Giữ lại byte còn lại trong netIn.
2. Chuyển netIn về write mode bằng `compact()`.
3. Đọc thêm byte từ socket vào phần còn trống.
4. Flip netIn và gọi unwrap lại.

Không xóa netIn khi underflow. Cũng không xem underflow là lỗi xác thực hay lỗi chứng thư; nó thường chỉ cho biết dữ liệu mạng đến chưa đầy đủ.

## 5. BUFFER_UNDERFLOW và buffer mạng quá nhỏ

Underflow có thể xảy ra vì hai nguyên nhân khác nhau:

- Dữ liệu TLS record chưa đến đủ qua mạng, dù buffer có capacity phù hợp.
- Capacity của netIn nhỏ hơn kích thước packet cần xử lý.

Có thể dùng `SSLSession.getPacketBufferSize()` làm kích thước gợi ý cho buffer TLS packet. Nếu capacity hiện tại nhỏ hơn giá trị gợi ý, hãy tăng netIn; nếu capacity đã đủ mà vẫn underflow, giữ dữ liệu và đọc thêm.

Kích thước packet là giá trị gợi ý theo session/provider, không phải cam kết rằng mọi dữ liệu nhận được trong một lần đọc socket sẽ vừa khít. Socket có thể trả một phần record hoặc nhiều record cùng lúc.

## 6. Quy trình đọc socket và unwrap

Một chu trình điển hình:

~~~java
int bytesRead = socketChannel.read(netIn);
if (bytesRead == -1) {
    try {
        engine.closeInbound();
    } catch (SSLException e) {
        handleTruncatedTlsStream(e);
    }
    return; // Không gọi unwrap sau EOF.
}

netIn.flip();
SSLEngineResult result = engine.unwrap(netIn, appIn);

// Sau khi xử lý result, giữ phần ciphertext chưa tiêu thụ.
netIn.compact();
~~~

Khi cần xử lý underflow, kiểm tra status trước khi đọc thêm. Nếu netIn đã ở read mode sau unwrap, gọi compact để giữ phần remaining. Sau đó socketChannel có thể ghi tiếp vào vùng còn trống.

Không gọi compact trước khi engine đọc dữ liệu trong lần unwrap hiện tại. Không flip buffer đang ở write mode rồi giả định dữ liệu vừa nhận đã nằm ở read mode; phải quản lý chuyển chế độ tại đúng ranh giới.

## 7. Mẫu xử lý underflow và đọc thêm

Ví dụ sau minh họa phần điều phối. Hàm `readMore` cần xử lý trường hợp socket non-blocking trả 0 và chỉ tiếp tục khi channel có thể đọc:

~~~java
netIn.flip();
SSLEngineResult result = engine.unwrap(netIn, appIn);

if (result.getStatus() == SSLEngineResult.Status.BUFFER_UNDERFLOW) {
    netIn.compact();

    int packetSize = engine.getSession().getPacketBufferSize();
    if (netIn.capacity() < packetSize || !netIn.hasRemaining()) {
        netIn = growWriteBuffer(netIn, packetSize);
    }

    // Đọc thêm vào netIn ở write mode.
    // Nếu channel.read trả 0, chờ OP_READ rồi thử lại.
} else {
    netIn.compact();
}
~~~

Nếu channel trả -1, đó là EOF ở tầng TCP. Ứng dụng cần xử lý trạng thái đóng TLS theo policy, ví dụ gọi `closeInbound()` và xử lý SSLException nếu peer đóng transport mà không gửi close_notify theo yêu cầu. Không lặp read vô hạn khi EOF.

## 8. Ý nghĩa chính xác của BUFFER_OVERFLOW

`BUFFER_OVERFLOW` xuất hiện khi buffer đích được truyền vào `wrap` hoặc `unwrap` không còn đủ chỗ để engine ghi kết quả.

Hai trường hợp:

| Lệnh | Buffer đích | Ý nghĩa overflow |
| --- | --- | --- |
| `engine.wrap(appOut, netOut)` | netOut | Không đủ chỗ chứa TLS bytes được tạo |
| `engine.unwrap(netIn, appIn)` | appIn | Không đủ chỗ chứa plaintext được giải mã |

Cần xử lý đúng buffer đích tương ứng. Với wrap, tăng hoặc xả netOut. Với unwrap, xử lý plaintext đã có trong appIn hoặc tăng appIn.

Không nhầm BUFFER_OVERFLOW của SSLEngine với socket write trả về 0. Socket write bằng 0 có nghĩa channel tạm thời không nhận thêm byte; buffer TLS vẫn có thể còn dung lượng.

## 9. Kích thước packet và application buffer

`SSLSession` cung cấp hai kích thước tham chiếu:

- `getPacketBufferSize()`: kích thước packet buffer cần thiết cho dữ liệu TLS.
- `getApplicationBufferSize()`: kích thước application buffer cần thiết cho dữ liệu plaintext.

Sử dụng:

~~~java
SSLSession session = engine.getSession();

int packetCapacity = session.getPacketBufferSize();
int applicationCapacity = session.getApplicationBufferSize();

ByteBuffer netIn = ByteBuffer.allocate(packetCapacity);
ByteBuffer netOut = ByteBuffer.allocate(packetCapacity);
ByteBuffer appIn = ByteBuffer.allocate(applicationCapacity);
ByteBuffer appOut = ByteBuffer.allocate(applicationCapacity);
~~~

Các giá trị này hữu ích để chọn capacity ban đầu và quyết định tăng buffer khi overflow/underflow. Chúng không thay thế việc kiểm tra status trả về từ engine.

## 10. Kích thước session có thể thay đổi

Thông tin session có thể thay đổi trong quá trình handshake hoặc khi trạng thái TLS thay đổi. Kích thước buffer nên được đọc lại từ session hiện tại tại các điểm cần thiết, thay vì giả định giá trị khởi tạo luôn phù hợp suốt vòng đời kết nối.

Sau handshake hoặc khi engine thông báo trạng thái chuyển đổi phù hợp, lấy lại `engine.getSession()` rồi đọc packet/application buffer size. Nếu giá trị gợi ý mới lớn hơn capacity hiện tại, tăng buffer theo chính sách.

Không tăng buffer vô hạn chỉ vì session trả kích thước lớn. Ứng dụng cần giới hạn tối đa theo resource budget và từ chối kết nối nếu yêu cầu vượt giới hạn cho phép.

## 11. Tăng buffer mà không làm mất dữ liệu

Khi buffer đang ở write mode, position đánh dấu cuối dữ liệu đã ghi. Để tăng capacity mà giữ dữ liệu:

1. Tạo buffer mới có capacity lớn hơn.
2. Flip buffer cũ để vùng đã ghi trở thành vùng đọc.
3. Put toàn bộ dữ liệu còn hợp lệ sang buffer mới.
4. Tiếp tục dùng buffer mới ở write mode.

~~~java
static ByteBuffer growWriteBuffer(
        ByteBuffer oldBuffer, int minimumCapacity) {
    long doubled = (long) oldBuffer.capacity() * 2L;
    long requested = Math.max(doubled, (long) minimumCapacity);
    if (requested <= oldBuffer.capacity()
            || requested > Integer.MAX_VALUE) {
        throw new IllegalArgumentException("Invalid buffer capacity");
    }

    int newCapacity = (int) requested;
    ByteBuffer newBuffer = oldBuffer.isDirect()
            ? ByteBuffer.allocateDirect(newCapacity)
            : ByteBuffer.allocate(newCapacity);

    newBuffer.order(oldBuffer.order());
    oldBuffer.flip();
    newBuffer.put(oldBuffer);
    return newBuffer;
}
~~~

Helper giả định oldBuffer đang ở write mode. Nó giữ toàn bộ byte từ đầu buffer đến position hiện tại và trả buffer mới ở write mode. Caller phải cập nhật reference; buffer cũ không còn được dùng cho lần wrap/unwrap tiếp theo.

Trong ứng dụng thực tế, cần đặt hard limit cho newCapacity và xử lý lỗi cấp phát bộ nhớ. Không để dữ liệu đầu vào từ peer điều khiển việc tăng buffer vô hạn.

## 12. Tăng netIn khi gặp underflow

Sau khi `unwrap` trả BUFFER_UNDERFLOW, netIn đang ở read mode. Gọi compact để giữ ciphertext chưa tiêu thụ và đưa buffer về write mode. Nếu capacity vẫn nhỏ hơn packet size gợi ý, dùng helper tăng write buffer:

~~~java
netIn.compact();

int packetSize = engine.getSession().getPacketBufferSize();
if (netIn.capacity() < packetSize || !netIn.hasRemaining()) {
    netIn = growWriteBuffer(netIn, packetSize);
}

// Tiếp tục đọc ciphertext vào netIn.
int count = socketChannel.read(netIn);
~~~

`compact()` giữ các byte remaining từ read mode và đặt chúng ở đầu buffer mới trong write mode. Helper growWriteBuffer sau đó flip buffer cũ và sao chép chính những byte đã giữ.

Nếu buffer đã đủ packet size, chỉ cần đọc thêm. Nếu không còn chỗ trống sau compact, tăng capacity trước khi đọc tiếp.

## 13. Tăng appIn khi unwrap overflow

Khi unwrap overflow, appIn là buffer đích và đang ở write mode. Dữ liệu plaintext đã ghi trước đó phải được giữ khi tăng capacity:

~~~java
SSLEngineResult result = engine.unwrap(netIn, appIn);

if (result.getStatus() == SSLEngineResult.Status.BUFFER_OVERFLOW) {
    int applicationSize =
            engine.getSession().getApplicationBufferSize();

    appIn = growWriteBuffer(appIn, applicationSize);
    // Thử unwrap lại với phần ciphertext còn lại trong netIn.
}
~~~

Không clear appIn trước khi tăng. Các plaintext đã được tạo ở lần unwrap hiện tại có thể chưa được ứng dụng tiêu thụ; helper sao chép chúng sang buffer mới.

Nếu appIn đã có dữ liệu từ lần unwrap trước, cần xử lý hoặc compact theo framing của giao thức ứng dụng trước khi gọi unwrap tiếp. Đừng ghi đè plaintext chưa xử lý.

## 14. Tăng netOut khi wrap overflow

Khi wrap overflow, netOut là buffer đích. Giữ TLS bytes đã tạo ra rồi tăng capacity:

~~~java
SSLEngineResult result = engine.wrap(appOut, netOut);

if (result.getStatus() == SSLEngineResult.Status.BUFFER_OVERFLOW) {
    int packetSize = engine.getSession().getPacketBufferSize();
    netOut = growWriteBuffer(netOut, packetSize);
    // Gọi wrap lại với phần plaintext appOut còn lại.
}
~~~

Không rewind appOut một cách tùy tiện. Engine có thể đã tiêu thụ một phần source; dựa vào position của appOut và `result.bytesConsumed()` để tiếp tục từ phần còn lại.

Không bỏ ciphertext đã có trong netOut khi tăng buffer. Những byte đó có thể là record handshake hoặc application data cần được gửi đúng thứ tự.

## 15. Phân biệt overflow với socket write partial

Sau khi wrap tạo ciphertext, ứng dụng chuyển netOut sang read mode và ghi ra SocketChannel:

~~~java
netOut.flip();

while (netOut.hasRemaining()) {
    int written = socketChannel.write(netOut);
    if (written == 0) {
        break; // Chờ OP_WRITE trong event loop.
    }
}

netOut.compact();
~~~

SocketChannel non-blocking có thể ghi một phần hoặc ghi 0 byte. Đây không phải BUFFER_OVERFLOW. Ciphertext còn lại phải được giữ trong netOut bằng compact và gửi tiếp khi channel sẵn sàng.

Trước khi gọi wrap tiếp, bảo đảm ciphertext cũ đã được gửi hoặc vẫn được giữ theo đúng thứ tự. Không ghi record mới vượt qua record cũ còn pending.

## 16. Retry wrap/unwrap mà không lặp dữ liệu

Khi buffer đích được tăng, gọi lại wrap/unwrap với các buffer đang giữ position do engine cập nhật:

- Source position cho biết byte nào đã được engine tiêu thụ.
- Destination position cho biết byte nào đã được engine tạo.
- `bytesConsumed()` và `bytesProduced()` giúp quan sát tiến độ của lần gọi.
- Không reset source về đầu nếu engine đã tiêu thụ một phần dữ liệu.

Ví dụ, nếu unwrap trả overflow sau khi đã tiêu thụ một phần ciphertext, phần source còn lại vẫn nằm trong netIn ở read mode. Tăng appIn rồi gọi unwrap lại trên phần remaining đó.

Retry chỉ có ý nghĩa sau khi nguyên nhân overflow/underflow đã được xử lý. Lặp lại cùng lời gọi với cùng capacity và cùng trạng thái buffer có thể tạo vòng lặp không tiến triển.

## 17. Kiểm tra SSLEngineResult.Status và HandshakeStatus

Mỗi lần wrap/unwrap trả về `SSLEngineResult`. Có hai loại trạng thái cần đọc riêng:

- `getStatus()`: kết quả xử lý buffer như OK, BUFFER_UNDERFLOW, BUFFER_OVERFLOW hoặc CLOSED.
- `getHandshakeStatus()`: công việc handshake tiếp theo như NEED_WRAP, NEED_UNWRAP, NEED_TASK, FINISHED hoặc NOT_HANDSHAKING.

BUFFER_OVERFLOW không có nghĩa handshake thất bại; engine có thể cần thêm capacity rồi tiếp tục. BUFFER_UNDERFLOW không có nghĩa peer bị từ chối; engine có thể cần thêm ciphertext.

Sau mỗi lần gọi, kiểm tra cả status lẫn bytesConsumed/bytesProduced để quyết định bước tiếp theo. Không chỉ nhìn handshake status rồi bỏ qua trạng thái buffer.

## 18. Tránh vòng lặp không tiến triển

Một vòng lặp xử lý TLS có thể bị kẹt nếu cứ gọi unwrap khi netIn không có byte mới, hoặc cứ gọi wrap khi netOut không có chỗ trống.

Theo dõi tiến độ:

~~~java
int consumed = result.bytesConsumed();
int produced = result.bytesProduced();

if (consumed == 0 && produced == 0
        && result.getStatus() == SSLEngineResult.Status.OK) {
    // Không lặp lại vô hạn; chờ I/O hoặc handshake event tiếp theo.
}
~~~

Khi BUFFER_UNDERFLOW, cần đọc thêm dữ liệu hoặc xử lý EOF. Khi BUFFER_OVERFLOW, cần tăng/giải phóng buffer đích. Khi CLOSED, chuyển sang quy trình đóng. Khi NEED_TASK, chạy delegated task; khi NEED_WRAP/NEED_UNWRAP, thực hiện bước handshake tương ứng.

Không dùng một vòng lặp spin liên tục trong event loop khi channel chưa sẵn sàng. Đăng ký OP_READ hoặc OP_WRITE theo trạng thái thực tế.

## 19. Giới hạn tăng trưởng và kiểm soát tài nguyên

Peer có thể gửi dữ liệu bất thường hoặc khiến ứng dụng phải cấp buffer lớn. Cần đặt giới hạn:

- Maximum capacity cho netIn/netOut/appIn/appOut.
- Giới hạn tổng bộ nhớ cho mỗi connection và toàn server.
- Giới hạn số connection handshake đồng thời.
- Timeout handshake và timeout chờ I/O.
- Giới hạn kích thước message ở tầng giao thức ứng dụng.
- Chính sách từ chối kết nối nếu packet/application size gợi ý vượt hard limit.

Nếu helper không thể cấp buffer lớn hơn do vượt limit, báo lỗi kết nối phù hợp và giải phóng tài nguyên. Không tiếp tục thử allocate vô hạn hoặc giữ connection ở trạng thái chờ không giới hạn.

Dùng direct buffer có thể hữu ích cho I/O native nhưng không phải lựa chọn mặc định cho mọi buffer. Đo hiệu năng và tính cả chi phí quản lý bộ nhớ native.

## 20. Buffer ownership theo từng kết nối

Mỗi SSLEngine và bộ buffer gắn với một kết nối cần có chủ sở hữu rõ ràng. Không để hai thread đồng thời gọi wrap/unwrap trên cùng engine hoặc thay đổi position/limit của cùng buffer.

Một event loop có thể sở hữu engine và bốn buffer của connection. Nếu ứng dụng chuyển plaintext sang worker khác, dùng queue có giới hạn và sao chép/transfer dữ liệu theo một giao thức ownership rõ ràng.

Không chia sẻ một ByteBuffer mutable giữa các connection. Position, limit và byte còn lại của kết nối A không được ảnh hưởng kết nối B.

## 21. Phân biệt lỗi buffer với lỗi TLS

| Hiện tượng | Ý nghĩa | Xử lý |
| --- | --- | --- |
| BUFFER_UNDERFLOW | Chưa đủ input để xử lý | Giữ remaining và đọc thêm |
| BUFFER_OVERFLOW | Destination không đủ capacity | Drain hoặc grow destination rồi retry |
| CLOSED | Engine đã đóng hướng xử lý tương ứng | Thực hiện close/cleanup |
| SSLException | Lỗi TLS/protocol/engine | Xử lý như lỗi kết nối |
| Socket read = 0 | Chưa có byte mới ở channel non-blocking | Chờ OP_READ |
| Socket write = 0 | Channel chưa nhận thêm ciphertext | Giữ remaining và chờ OP_WRITE |
| Socket read = -1 | TCP EOF | Xử lý đóng TLS/truncation theo policy |

Không biến mọi BUFFER_UNDERFLOW thành SSLException. Cũng không coi overflow là lỗi peer. Chỉ kết luận lỗi TLS khi engine hoặc I/O báo lỗi tương ứng hoặc trạng thái kết nối không thể tiếp tục theo protocol.

## 22. Ma trận kiểm thử buffer

Nên kiểm thử các tình huống riêng:

| Tình huống | Kết quả cần xác minh |
| --- | --- |
| netIn chỉ chứa một phần TLS record | unwrap trả underflow; byte remaining được giữ |
| netIn đủ packet size nhưng socket đọc từng đoạn | đọc bổ sung cho đến khi record xử lý được |
| netIn nhỏ hơn packet buffer size | tăng capacity mà không mất byte |
| appIn quá nhỏ | unwrap overflow; plaintext đã tạo được giữ |
| netOut quá nhỏ | wrap overflow; ciphertext đã tạo được giữ |
| SocketChannel ghi một phần | ciphertext chưa gửi được giữ lại |
| SocketChannel write trả 0 | chờ OP_WRITE, không spin |
| Session size thay đổi | cập nhật capacity theo session mới trong giới hạn |
| EOF giữa TLS record | xử lý closeInbound/truncation rõ ràng |
| Buffer chạm hard limit | từ chối hoặc đóng connection theo policy |
| Handshake cần delegated task | chạy task và tiếp tục handshake |
| Engine trả OK nhưng không tiến độ | không lặp vô hạn |

Kiểm thử nên dùng cả buffer heap và direct nếu ứng dụng hỗ trợ hai loại. Theo dõi position, limit, capacity, bytesConsumed và bytesProduced ở mỗi nhánh.

## 23. Ví dụ điều phối trạng thái rút gọn

Pseudocode sau cho thấy thứ tự quyết định; đây không phải một event loop hoàn chỉnh:

~~~text
on readable:
    read socket bytes into netIn
    flip netIn
    repeat unwrap:
        if BUFFER_UNDERFLOW:
            compact netIn
            grow netIn if below packet size or full
            wait for more socket bytes
            stop unwrap loop

        if BUFFER_OVERFLOW:
            grow appIn using application buffer size
            retry unwrap with remaining netIn
            continue

        if CLOSED:
            begin inbound close handling
            stop unwrap loop

        if OK:
            process/retain plaintext in appIn
            continue only if progress is possible
    compact netIn when returning to socket-read mode

on writable or handshake NEED_WRAP:
    ensure netOut has pending bytes sent in order
    wrap appOut into netOut
    if BUFFER_OVERFLOW:
        grow netOut and retry with remaining appOut
    otherwise:
        flip netOut, write to socket, compact unsent ciphertext
~~~

Trong code thật, event loop phải xử lý handshake status, delegated tasks, EOF, exception, cancellation và backpressure. Tách logic wrap/unwrap thành hàm nhỏ giúp kiểm thử từng trạng thái mà không tạo một vòng lặp lớn khó theo dõi.

## 24. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi BUFFER_UNDERFLOW là lỗi TLS | Đóng kết nối khi dữ liệu chỉ mới đến một phần | Giữ remaining và đọc thêm |
| Clear netIn sau underflow | Mất byte đầu của TLS record | Compact để bảo toàn remaining |
| Tăng appIn khi netIn underflow | Điều chỉnh sai buffer | Tăng/đọc thêm netIn |
| Tăng netIn khi unwrap overflow | Không giải quyết destination thiếu chỗ | Tăng appIn |
| Tăng appIn khi wrap overflow | Không giải quyết netOut thiếu chỗ | Tăng netOut |
| Grow rồi bỏ buffer cũ | Mất ciphertext/plaintext chưa xử lý | Flip và copy dữ liệu hợp lệ |
| Rewind source sau overflow | Xử lý trùng byte đã consumed | Dựa vào position và bytesConsumed |
| Gọi wrap khi netOut còn ciphertext cũ chưa gửi | Có thể làm sai thứ tự record | Giữ và gửi pending bytes theo thứ tự |
| Nhầm socket write 0 với BUFFER_OVERFLOW | Xử lý sai trạng thái non-blocking | Chờ OP_WRITE và giữ remaining |
| Dùng capacity khởi tạo mãi mãi | Không đáp ứng session/record lớn hơn | Đọc packet/application size và grow có giới hạn |
| Tăng buffer không giới hạn | DoS bộ nhớ | Đặt hard cap và budget theo connection |
| Lặp khi không có byteConsumed/Produced | CPU spin | Chờ I/O hoặc sự kiện handshake |
| Chia sẻ engine/buffer giữa thread | Race trên state và position | Một owner tuần tự cho mỗi connection |

## 25. Bài tập thực hành

**Bài tập 1 — Quan sát underflow.** Dùng SSLEngine client/server trong test, chia ciphertext thành các đoạn nhỏ và feed từng phần vào netIn. Ghi lại khi unwrap trả BUFFER_UNDERFLOW và xác minh remaining bytes không mất.

**Bài tập 2 — Buffer quá nhỏ.** Khởi tạo netIn nhỏ hơn packet buffer size, tạo tình huống underflow và tăng capacity. Kiểm tra byte đã nhận trước khi grow vẫn còn nguyên.

**Bài tập 3 — Unwrap overflow.** Cấp appIn nhỏ, tạo dữ liệu plaintext đủ lớn để buộc overflow. Tăng appIn và xác minh plaintext được ghép đúng một lần, không trùng hoặc mất byte.

**Bài tập 4 — Wrap overflow.** Cấp netOut nhỏ, thực hiện wrap trong test TLS. Grow netOut và kiểm tra ciphertext được gửi theo đúng thứ tự.

**Bài tập 5 — Partial write.** Dùng SocketChannel non-blocking để mô phỏng write một phần hoặc write 0. Xác minh compact giữ ciphertext chưa gửi và event loop chờ OP_WRITE.

**Bài tập 6 — Session sizing.** Ghi lại getPacketBufferSize và getApplicationBufferSize trước/sau handshake. Xác minh code đọc lại size khi cần và vẫn tuân thủ hard cap.

**Bài tập 7 — Không tiến triển.** Mô phỏng unwrap trả OK nhưng không consumed/produced byte. Đảm bảo event loop không spin mà chuyển sang chờ sự kiện phù hợp.

**Bài tập 8 — EOF giữa record.** Cắt kết nối khi netIn còn một phần record. Kiểm tra closeInbound và xử lý truncation/SSLException theo policy.

**Bài tập 9 — Ownership.** Tạo nhiều connection song song, xác minh mỗi connection có engine và buffer riêng, không chia sẻ ByteBuffer mutable giữa các connection.

## 26. Ghi nhớ

- BUFFER_UNDERFLOW thường có nghĩa netIn chưa chứa đủ ciphertext để unwrap; compact để giữ byte remaining rồi đọc thêm.
- BUFFER_OVERFLOW nghĩa buffer đích không đủ chỗ: unwrap cần appIn, wrap cần netOut.
- Phân biệt trạng thái SSLEngine với kết quả socket I/O: socket read/write trả 0 không phải BUFFER_UNDERFLOW/OVERFLOW.
- Dùng SSLSession.getPacketBufferSize và getApplicationBufferSize làm kích thước tham chiếu; đọc lại khi session thay đổi.
- Khi grow buffer ở write mode, flip buffer cũ rồi copy dữ liệu đã ghi sang buffer mới; giữ position/remaining đúng.
- Không clear hoặc rewind source tùy tiện sau wrap/unwrap; dựa vào buffer position và bytesConsumed/bytesProduced.
- Xử lý ciphertext pending trong netOut theo đúng thứ tự; partial write phải compact để giữ byte chưa gửi.
- Theo dõi SSLEngineResult.Status và HandshakeStatus; tránh vòng lặp không tiến triển.
- Đặt hard cap cho buffer, tổng memory, connection và thời gian handshake để chống DoS.
- Mỗi kết nối cần ownership tuần tự cho SSLEngine và các ByteBuffer mutable; không chia sẻ đồng thời.
- Các API SSLEngine, ByteBuffer và SSLSession được đưa vào từ Java 5 và vẫn áp dụng trong Java hiện đại.


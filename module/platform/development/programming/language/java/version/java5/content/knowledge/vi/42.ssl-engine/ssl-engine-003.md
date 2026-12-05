# ByteBuffer chứa dữ liệu ứng dụng và dữ liệu mạng

## 1. Bối cảnh và mục tiêu

`SSLEngine` là API TLS mức thấp của Java, được đưa vào từ Java 5. Nó mã hóa dữ liệu ứng dụng thành TLS records khi gửi và giải mã TLS records thành dữ liệu ứng dụng khi nhận. Khác với một socket TLS cấp cao, `SSLEngine` không tự đọc hoặc ghi socket; ứng dụng phải quản lý I/O, trạng thái handshake và các buffer.

Khi làm việc với `SSLEngine`, cần phân biệt hai loại dữ liệu:

- **Dữ liệu ứng dụng (plaintext):** nội dung mà ứng dụng muốn gửi hoặc nhận, ví dụ HTTP bytes, message hoặc payload của giao thức riêng.
- **Dữ liệu mạng (TLS records):** byte đã được `SSLEngine` tạo ra để gửi qua mạng hoặc byte nhận từ mạng để giải mã. Chúng có thể chứa handshake messages, application data records, alert và thông tin điều khiển TLS.

Thông thường, mỗi kết nối có bốn `ByteBuffer` chính:

| Buffer | Hướng dữ liệu | Nội dung |
| --- | --- | --- |
| `appOut` | Ứng dụng → `SSLEngine.wrap()` | Plaintext ứng dụng cần mã hóa. |
| `netOut` | `SSLEngine.wrap()` → socket/channel | TLS bytes đã mã hóa cần gửi. |
| `netIn` | Socket/channel → `SSLEngine.unwrap()` | TLS bytes nhận được, có thể còn record chưa đầy đủ. |
| `appIn` | `SSLEngine.unwrap()` → ứng dụng | Plaintext ứng dụng đã giải mã. |

Tách riêng bốn buffer giúp tránh nhầm plaintext với ciphertext, quản lý partial read/write và giữ lại dữ liệu chưa xử lý. Đây là nền tảng để xây dựng kết nối TLS không đồng bộ hoặc non-blocking bằng `SocketChannel`.

Sau bài học, bạn có thể:

- Phân biệt buffer dữ liệu ứng dụng và buffer dữ liệu mạng.
- Hiểu luồng dữ liệu outbound qua `wrap()` và inbound qua `unwrap()`.
- Chuyển đúng giữa write mode và read mode bằng `flip()`, `compact()`, `clear()`.
- Giữ lại dữ liệu khi socket chỉ đọc/ghi được một phần.
- Xử lý `BUFFER_UNDERFLOW` và `BUFFER_OVERFLOW` mà không làm mất byte.
- Chọn dung lượng ban đầu từ `SSLSession` và mở rộng buffer khi cần.
- Phân biệt TLS handshake/control records với application data.
- Quản lý buffer riêng cho từng kết nối và tránh truy cập đồng thời không an toàn.

## 2. Bản đồ dữ liệu của một kết nối

Luồng gửi:

~~~text
Ứng dụng
   |
   | plaintext
   v
 appOut (read mode)
   |
   | SSLEngine.wrap()
   v
 netOut (write mode)
   |
   | flip(), socket/channel write
   v
 Mạng: TLS records
~~~

Luồng nhận:

~~~text
Mạng: TLS records
   |
   | socket/channel read
   v
 netIn (write mode rồi flip)
   |
   | SSLEngine.unwrap()
   v
 appIn (write mode)
   |
   | flip(), ứng dụng đọc plaintext
   v
 Ứng dụng
~~~

`wrap()` nhận plaintext và tạo dữ liệu TLS để gửi. `unwrap()` nhận dữ liệu TLS và tạo plaintext. Tên phương thức thể hiện thao tác đóng gói/mở gói; chúng không tự thực hiện socket I/O.

Một lần gọi `wrap()` hoặc `unwrap()` có thể xử lý một phần dữ liệu, không tạo ra dữ liệu ứng dụng nào, hoặc yêu cầu ứng dụng thực hiện thêm bước handshake. Vì vậy, không giả định mỗi lần gọi tương ứng đúng một message ứng dụng hay một lần đọc/ghi socket.

## 3. ByteBuffer có hai mode làm việc

`ByteBuffer` không lưu một cờ mode riêng. Mode được thể hiện qua hai thuộc tính `position` và `limit`.

| Thao tác | Ý nghĩa | Trạng thái sau thao tác |
| --- | --- | --- |
| Ghi vào buffer | Ghi byte tại position, position tăng | Write mode thường có limit = capacity. |
| `flip()` | Chuẩn bị đọc phần vừa ghi | position = 0, limit = vị trí cũ. |
| Đọc buffer | Đọc đến limit, position tăng | Read mode. |
| `compact()` | Giữ phần chưa đọc và dồn về đầu | Write mode, position = số byte còn lại. |
| `clear()` | Bỏ trạng thái dữ liệu cũ, chuẩn bị ghi lại | position = 0, limit = capacity. |

Ví dụ:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(16);

buffer.put((byte) 10);
buffer.put((byte) 20);

buffer.flip();                 // Read mode: còn 2 byte
byte first = buffer.get();     // Đọc byte 10

buffer.compact();              // Giữ byte 20 ở đầu, quay về write mode
buffer.put((byte) 30);
~~~

Sau `compact()`, byte 20 chưa đọc được giữ lại. Nếu gọi `clear()` thay thế, byte 20 sẽ bị bỏ khỏi vùng dữ liệu có ý nghĩa. Đây là khác biệt rất quan trọng khi buffer còn dữ liệu TLS hoặc plaintext chưa xử lý.

### 3.1. Quy tắc nhớ nhanh

- Buffer nhận dữ liệu từ socket hoặc từ `wrap()/unwrap()` thường đang ở write mode.
- Trước khi đọc dữ liệu đã ghi, gọi `flip()`.
- Sau khi đọc xong toàn bộ dữ liệu, có thể gọi `clear()` để tái sử dụng.
- Nếu còn byte chưa đọc cần giữ lại, gọi `compact()` thay vì `clear()`.
- Trước khi truyền buffer cho socket write, phải ở read mode.

Không gọi `flip()` hai lần liên tiếp nếu chưa có lần ghi mới; lần thứ hai có thể đặt limit về 0 và làm buffer trông như rỗng.

## 4. Tạo bốn buffer theo kích thước phiên TLS

`SSLSession` cung cấp hai kích thước tham khảo:

- `getPacketBufferSize()`: dung lượng phù hợp để chứa dữ liệu TLS packet/record.
- `getApplicationBufferSize()`: dung lượng phù hợp cho dữ liệu ứng dụng sau khi giải mã.

Có thể dùng chúng làm dung lượng ban đầu:

~~~java
SSLSession session = engine.getSession();

ByteBuffer netIn = ByteBuffer.allocate(
        session.getPacketBufferSize());
ByteBuffer netOut = ByteBuffer.allocate(
        session.getPacketBufferSize());
ByteBuffer appIn = ByteBuffer.allocate(
        session.getApplicationBufferSize());
ByteBuffer appOut = ByteBuffer.allocate(
        session.getApplicationBufferSize());
~~~

Đây là điểm bắt đầu, không phải cam kết rằng mọi lần wrap/unwrap đều vừa buffer. Kết quả có thể yêu cầu dung lượng lớn hơn; ứng dụng phải xử lý `SSLEngineResult.Status.BUFFER_OVERFLOW` bằng cách mở rộng buffer phù hợp.

Sau khi session thay đổi trạng thái hoặc provider thương lượng thông số mới, hãy xem lại kích thước từ session hiện tại. Không hard-code một con số cố định dựa trên một TLS version hoặc một cipher suite cụ thể.

### 4.1. Heap buffer và direct buffer

`ByteBuffer.allocate()` tạo heap buffer; `ByteBuffer.allocateDirect()` tạo direct buffer. Direct buffer có thể phù hợp với một số đường I/O qua channel vì dữ liệu có thể được truyền với ít bước copy hơn, nhưng chi phí cấp phát và quản lý cũng khác.

Không mặc định direct buffer luôn nhanh hơn. Bắt đầu bằng heap buffer để đơn giản, sau đó đo đạc trên workload và provider thực tế trước khi chuyển sang direct buffer. Không giả định mọi direct buffer đều hỗ trợ `array()`; thao tác này có thể ném `UnsupportedOperationException`.

## 5. Dữ liệu gửi đi: appOut → wrap → netOut

Khi ứng dụng có plaintext cần gửi, ghi dữ liệu vào `appOut` trong write mode. Sau đó flip để `SSLEngine` đọc:

~~~java
appOut.put(messageBytes);
appOut.flip();

SSLEngineResult result = engine.wrap(appOut, netOut);
~~~

`wrap()` đọc byte từ `appOut` và ghi TLS bytes vào `netOut`. Sau khi gọi:

- `appOut.position()` tăng theo số plaintext đã được tiêu thụ.
- `netOut.position()` tăng theo số TLS bytes đã được tạo.
- `result.bytesConsumed()` và `result.bytesProduced()` cho biết lượng byte đã xử lý.

Không tự đặt lại position dựa trên phỏng đoán. Dùng position do API cập nhật và kiểm tra kết quả trả về.

### 5.1. Gửi TLS bytes qua channel

`netOut` đang ở write mode sau `wrap()`. Flip để socket/channel đọc:

~~~java
netOut.flip();
while (netOut.hasRemaining()) {
    int written = socketChannel.write(netOut);
    if (written == 0) {
        break; // Non-blocking channel: chờ lần writable tiếp theo
    }
}
netOut.compact();
~~~

Nếu channel ghi hết, `compact()` đưa buffer về write mode với position bằng 0. Nếu chỉ ghi được một phần, các byte chưa gửi được giữ lại ở đầu buffer để lần sau tiếp tục.

Với non-blocking channel, khi `write()` trả 0, không được bỏ phần còn lại hoặc gọi `clear()`. Giữ lại byte chưa gửi và đăng ký/chờ sự kiện writable theo event loop của ứng dụng. Không gọi `wrap()` vào một `netOut` đang ở read mode mà chưa compact hoặc chuyển trạng thái đúng cách.

### 5.2. Giữ plaintext chưa được wrap hết

Một lần `wrap()` có thể chỉ tiêu thụ một phần `appOut`. Sau khi gọi, `appOut` ở read mode và position đã tiến lên. Dùng `compact()` để giữ phần chưa tiêu thụ:

~~~java
SSLEngineResult result = engine.wrap(appOut, netOut);
appOut.compact();
~~~

Kết quả:

- Byte plaintext đã tiêu thụ được bỏ khỏi buffer.
- Byte plaintext còn lại được dồn về đầu.
- `appOut` trở lại write mode để ứng dụng có thể bổ sung dữ liệu sau đó.

Nếu ứng dụng đã cung cấp toàn bộ message và muốn giữ nguyên message cho tới khi wrap xong, phải quản lý hàng đợi plaintext riêng hoặc chỉ đánh dấu message đã gửi khi toàn bộ byte đã được `wrap()` tiêu thụ và TLS bytes tương ứng đã được gửi theo chính sách của ứng dụng.

## 6. Dữ liệu nhận vào: netIn → unwrap → appIn

Socket/channel đọc byte mạng vào `netIn`. Buffer đang ở write mode. Sau khi đọc, flip để `SSLEngine` xử lý:

~~~java
int bytesRead = socketChannel.read(netIn);
if (bytesRead == -1) {
    // Kênh đã EOF; xử lý đóng kết nối theo trạng thái TLS.
}

netIn.flip();
SSLEngineResult result = engine.unwrap(netIn, appIn);
~~~

`unwrap()` đọc TLS bytes từ `netIn` và ghi plaintext vào `appIn`. Một record TLS có thể chưa đến đủ; khi đó một phần byte trong `netIn` phải được giữ lại để chờ lần đọc socket tiếp theo.

Sau khi xử lý các kết quả unwrap, gọi `netIn.compact()` để giữ phần TLS bytes chưa tiêu thụ và trở về write mode:

~~~java
netIn.compact();
~~~

Nếu `unwrap()` đã tiêu thụ hết dữ liệu, compact đưa position về 0. Nếu còn byte chưa xử lý, chúng được dồn về đầu buffer để lần đọc tiếp theo nối thêm dữ liệu.

### 6.1. Đọc plaintext từ appIn

Sau khi `unwrap()` tạo plaintext, `appIn` đang ở write mode. Flip để ứng dụng đọc:

~~~java
appIn.flip();
while (appIn.hasRemaining()) {
    byte value = appIn.get();
    // Chuyển byte vào bộ giải mã message của ứng dụng.
}
appIn.compact();
~~~

Nếu ứng dụng tiêu thụ hết dữ liệu, compact làm buffer rỗng và sẵn sàng nhận plaintext tiếp. Nếu parser ứng dụng mới tiêu thụ một phần message, compact giữ phần còn lại.

TLS chỉ bảo vệ byte stream; nó không bảo đảm ranh giới message của giao thức ứng dụng. Một lần unwrap có thể tạo một phần message, nhiều message hoặc chỉ một phần byte. Ứng dụng phải tự quản lý framing, ví dụ length-prefix hoặc delimiter, trên plaintext stream.

## 7. Xử lý BUFFER_UNDERFLOW khi nhận mạng

`SSLEngineResult.Status.BUFFER_UNDERFLOW` cho biết dữ liệu nguồn hiện có chưa đủ để hoàn tất thao tác unwrap, thường vì chưa nhận đủ TLS record. Đây không nhất thiết là lỗi giao thức hay dữ liệu sai.

Quy trình:

1. Dừng vòng unwrap hiện tại.
2. Compact `netIn` để giữ byte TLS còn lại.
3. Đọc thêm dữ liệu từ socket/channel vào phần trống.
4. Flip `netIn` và gọi unwrap lại.

~~~java
netIn.flip();
SSLEngineResult result = engine.unwrap(netIn, appIn);

if (result.getStatus() == SSLEngineResult.Status.BUFFER_UNDERFLOW) {
    netIn.compact(); // Giữ phần record chưa đầy đủ
    // Đọc thêm dữ liệu mạng vào netIn
} else {
    netIn.compact();
}
~~~

Nếu `netIn` đã đầy và vẫn nhận BUFFER_UNDERFLOW, compact có thể không để lại chỗ trống. Khi đó cần mở rộng `netIn`, sao chép phần byte còn lại sang buffer lớn hơn rồi tiếp tục đọc. Không xóa byte đang chờ chỉ để tạo chỗ trống.

Không lặp unwrap vô hạn với cùng dữ liệu nếu kết quả không tiêu thụ byte nào và yêu cầu thêm dữ liệu. Hãy dựa vào status và số byte consumed/produced để quyết định chờ socket read, chạy delegated task hoặc xử lý trạng thái handshake.

## 8. Xử lý BUFFER_OVERFLOW khi buffer đích không đủ

`SSLEngineResult.Status.BUFFER_OVERFLOW` cho biết buffer đích không đủ chỗ cho kết quả của thao tác.

Hai trường hợp thường gặp:

| Thao tác | Buffer đích bị thiếu dung lượng | Cách xử lý |
| --- | --- | --- |
| `wrap(appOut, netOut)` | `netOut` không đủ chỗ chứa TLS bytes | Mở rộng `netOut`, giữ dữ liệu đã tạo và thử tiếp với plaintext còn lại. |
| `unwrap(netIn, appIn)` | `appIn` không đủ chỗ chứa plaintext | Mở rộng `appIn`, giữ plaintext đã tạo và thử tiếp với TLS bytes còn lại. |

Khi mở rộng, phải giữ byte đang có trong buffer. Không gọi `clear()` rồi bỏ dữ liệu đã được tạo hoặc chưa được tiêu thụ.

### 8.1. Mở rộng buffer đang ở write mode

Helper sau giả định buffer cũ đang ở write mode, nghĩa là dữ liệu hợp lệ nằm từ index 0 đến position:

~~~java
public static ByteBuffer growWriteBuffer(ByteBuffer oldBuffer,
                                         int minimumCapacity) {
    int newCapacity = oldBuffer.capacity() * 2;
    if (newCapacity < minimumCapacity) {
        newCapacity = minimumCapacity;
    }

    ByteBuffer bigger = ByteBuffer.allocate(newCapacity);
    oldBuffer.flip();
    bigger.put(oldBuffer);
    return bigger;
}
~~~

Sau khi helper trả về, buffer mới ở write mode và giữ nguyên các byte đã ghi. Cập nhật tham chiếu buffer của kết nối sang instance mới. Trong ứng dụng thực tế, cần kiểm tra overflow số nguyên khi nhân capacity và đặt giới hạn dung lượng tối đa để tránh cấp phát không kiểm soát.

Không dùng helper này cho buffer đang ở read mode nếu chưa chuyển đổi trạng thái đúng cách. Với `netIn` đang read mode sau underflow, trước hết compact để chuyển sang write mode; sau đó mới grow và tiếp tục đọc.

## 9. Kết hợp trạng thái buffer với SSLEngineResult

Sau mỗi lần gọi `wrap()` hoặc `unwrap()`, cần xem cả:

- `getStatus()`: trạng thái xử lý buffer.
- `getHandshakeStatus()`: bước tiếp theo của handshake.
- `bytesConsumed()`: số byte nguồn đã tiêu thụ.
- `bytesProduced()`: số byte đích đã tạo.

| Status | Ý nghĩa | Hành động với buffer |
| --- | --- | --- |
| `OK` | Thao tác hoàn tất phần dữ liệu hiện có. | Tiếp tục xử lý nếu còn dữ liệu và trạng thái handshake cho phép. |
| `BUFFER_UNDERFLOW` | Nguồn chưa đủ dữ liệu để unwrap. | Compact netIn, đọc thêm rồi thử lại. |
| `BUFFER_OVERFLOW` | Buffer đích không đủ chỗ. | Grow buffer đích, giữ nội dung và thử lại. |
| `CLOSED` | Engine đã đóng chiều xử lý tương ứng. | Hoàn tất dữ liệu đã tạo, xử lý đóng TLS và không tiếp tục gửi dữ liệu ứng dụng như bình thường. |

Đừng chỉ kiểm tra Status rồi bỏ qua HandshakeStatus. Ví dụ, engine có thể cần wrap một handshake message dù ứng dụng chưa có plaintext.

### 9.1. Tránh vòng lặp không tiến triển

Một vòng xử lý nên nhận biết trường hợp không byte nào được tiêu thụ hoặc tạo ra:

~~~java
if (result.bytesConsumed() == 0 && result.bytesProduced() == 0) {
    // Không gọi lại vô hạn với cùng buffer và cùng trạng thái.
    // Kiểm tra handshake status, cần thêm network input hay delegated task.
}
~~~

Nếu lặp lại cùng thao tác không có thay đổi trạng thái, ứng dụng có thể tạo busy loop. Chuyển sang chờ I/O, xử lý task hoặc thực hiện bước handshake được yêu cầu.

## 10. TLS handshake cũng sử dụng network buffers

`netIn` và `netOut` không chỉ chứa application data records. Trong handshake, engine có thể tạo hoặc nhận các TLS handshake messages và alert. Vì vậy:

- `wrap()` có thể cần được gọi khi `getHandshakeStatus()` là `NEED_WRAP`, kể cả khi `appOut` không có plaintext.
- `unwrap()` xử lý TLS bytes nhận vào khi engine cần `NEED_UNWRAP`.
- `NEED_TASK` yêu cầu ứng dụng lấy và chạy delegated task từ `getDelegatedTask()`.
- `FINISHED` báo handshake vừa hoàn tất; `NOT_HANDSHAKING` biểu thị engine hiện không ở bước handshake.

Ví dụ gọi wrap để tạo dữ liệu handshake với nguồn rỗng:

~~~java
ByteBuffer empty = ByteBuffer.allocate(0);
SSLEngineResult result = engine.wrap(empty, netOut);
~~~

TLS bytes được tạo vẫn đi vào `netOut` và phải được gửi qua socket/channel như các TLS bytes khác. Không đưa handshake bytes vào `appIn` như plaintext ứng dụng.

Không coi một lần `unwrap()` tạo 0 byte plaintext là lỗi ngay lập tức; dữ liệu nhận được có thể chỉ là handshake/control record. Hãy kiểm tra handshake status và status của kết quả.

## 11. Partial read/write và event loop non-blocking

Với `SocketChannel` non-blocking, một lần read/write có thể:

- Đọc/ghi toàn bộ byte đang sẵn sàng.
- Đọc/ghi một phần.
- Trả 0 khi hiện chưa thể tiến triển.
- Trả -1 ở phía read khi peer đã đóng luồng.

Do đó, buffer là nơi giữ trạng thái giữa các lần callback của event loop:

| Tình huống | Trạng thái cần giữ |
| --- | --- |
| Socket read chưa đủ TLS record | Byte còn lại trong `netIn`. |
| Unwrap chưa tiêu thụ hết network bytes | Phần còn lại của `netIn`. |
| Ứng dụng chưa xử lý hết plaintext | Phần còn lại của `appIn` hoặc hàng đợi message. |
| Wrap chưa tiêu thụ hết plaintext | Phần còn lại của `appOut`. |
| Socket write chưa gửi hết TLS bytes | Phần còn lại của `netOut`. |

Không xóa buffer khi channel trả 0. Giữ dữ liệu và chờ readiness event tiếp theo. Với socket blocking, vòng lặp read/write cũng cần xử lý EOF, exception và giới hạn thời gian theo chính sách ứng dụng.

## 12. Mỗi kết nối cần bộ buffer riêng

Các buffer trên chứa dữ liệu và position/limit thay đổi liên tục. Không chia sẻ cùng một bộ `appIn`, `appOut`, `netIn` hoặc `netOut` cho nhiều kết nối độc lập.

Một đối tượng quản lý kết nối có thể giữ:

~~~java
public final class TlsBuffers {
    public ByteBuffer appIn;
    public ByteBuffer appOut;
    public ByteBuffer netIn;
    public ByteBuffer netOut;

    public TlsBuffers(SSLEngine engine) {
        SSLSession session = engine.getSession();
        appIn = ByteBuffer.allocate(
                session.getApplicationBufferSize());
        appOut = ByteBuffer.allocate(
                session.getApplicationBufferSize());
        netIn = ByteBuffer.allocate(
                session.getPacketBufferSize());
        netOut = ByteBuffer.allocate(
                session.getPacketBufferSize());
    }
}
~~~

Ví dụ minh họa cấu trúc sở hữu buffer; code production nên đóng gói field, đồng bộ truy cập theo event loop và thay tham chiếu khi buffer được grow.

`SSLEngine` cũng không được thiết kế để nhiều thread gọi đồng thời các thao tác wrap/unwrap trên cùng instance. Thông thường một event loop hoặc một lock theo kết nối tuần tự hóa thao tác engine và quản lý bốn buffer tương ứng.

## 13. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| appOut chứa TLS ciphertext. | appOut chứa plaintext ứng dụng trước khi wrap. |
| netOut chứa plaintext. | netOut chứa TLS bytes đã được engine tạo ra. |
| netIn luôn có đủ một TLS record. | Socket có thể chỉ đọc được một phần; phải giữ byte và xử lý underflow. |
| appIn chỉ chứa đúng một message ứng dụng. | TLS cung cấp byte stream; framing message thuộc giao thức ứng dụng. |
| Có thể gọi clear() sau mọi lần đọc. | clear() bỏ phần chưa đọc; dùng compact() khi cần giữ byte còn lại. |
| BUFFER_UNDERFLOW là lỗi kết nối. | Thường chỉ có nghĩa cần thêm network bytes. |
| BUFFER_OVERFLOW có thể giải quyết bằng clear(). | Phải mở rộng buffer đích và giữ dữ liệu đã có. |
| Một lần wrap tiêu thụ hết appOut. | Engine có thể chỉ tiêu thụ một phần; dùng position và compact để giữ phần còn lại. |
| Một lần unwrap luôn tạo plaintext. | Nó có thể chỉ xử lý handshake/control record hoặc chưa đủ dữ liệu. |
| wrap/unwrap tự đọc/ghi socket. | Ứng dụng tự thực hiện I/O và quản lý các buffer. |
| Có thể dùng chung ByteBuffer giữa nhiều kết nối. | Position/limit và nội dung sẽ xung đột; mỗi kết nối cần buffer riêng. |
| Direct buffer luôn nhanh hơn và luôn có array(). | Hiệu năng tùy workload; direct buffer có thể không hỗ trợ array(). |

## 14. Bài tập tự kiểm tra

**Câu 1.** `appOut` và `netOut` khác nhau thế nào?

**Đáp án:** appOut giữ plaintext cần mã hóa; netOut giữ TLS bytes do wrap tạo ra để gửi.

**Câu 2.** `netIn` và `appIn` khác nhau thế nào?

**Đáp án:** netIn giữ TLS bytes nhận từ mạng; appIn giữ plaintext do unwrap tạo ra.

**Câu 3.** Vì sao phải gọi flip() trước khi wrap đọc appOut?

**Đáp án:** appOut được ứng dụng ghi ở write mode; flip đặt position về 0 và limit về cuối vùng dữ liệu đã ghi để engine đọc đúng phần đó.

**Câu 4.** Khi unwrap trả BUFFER_UNDERFLOW, cần làm gì với netIn?

**Đáp án:** Compact để giữ byte record chưa đầy đủ, đọc thêm dữ liệu mạng rồi flip và thử lại.

**Câu 5.** Khi wrap trả BUFFER_OVERFLOW do netOut quá nhỏ, có được clear netOut không?

**Đáp án:** Không. Cần grow buffer và giữ TLS bytes đã tạo trước khi thử tiếp.

**Câu 6.** Vì sao socket write trả 0 không cho phép bỏ netOut?

**Đáp án:** Vì các TLS bytes chưa được gửi vẫn còn trong buffer; phải giữ lại để ghi ở lần writable tiếp theo.

**Câu 7.** Handshake message có đi qua netIn/netOut không?

**Đáp án:** Có. Đây là TLS bytes trên mạng, không phải plaintext ứng dụng trong appIn/appOut.

## Ghi nhớ

Trong SSLEngine, appOut chứa plaintext gửi đi và appIn chứa plaintext nhận về; netOut chứa TLS bytes tạo bởi wrap và netIn chứa TLS bytes nhận để unwrap. Buffer thường được ghi ở write mode, flip trước khi đọc và compact khi cần giữ phần chưa xử lý. Socket có thể đọc/ghi một phần; BUFFER_UNDERFLOW yêu cầu thêm network input, BUFFER_OVERFLOW yêu cầu mở rộng buffer đích mà vẫn giữ byte hiện có. Handshake/control records cũng đi qua network buffers, còn framing message thuộc ứng dụng. Mỗi kết nối cần bộ buffer riêng và thao tác trên cùng SSLEngine phải được tuần tự hóa.

### Tài liệu tham khảo

- [Java SE API — SSLEngine](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html): wrap, unwrap, handshake và quản lý dữ liệu TLS.
- [Java SE API — SSLEngineResult](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngineResult.html): status, handshake status, bytes consumed và produced.
- [Java SE API — ByteBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html): position, limit, flip, compact và clear.
- [Java SE API — SSLSession](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLSession.html): kích thước packet buffer và application buffer.

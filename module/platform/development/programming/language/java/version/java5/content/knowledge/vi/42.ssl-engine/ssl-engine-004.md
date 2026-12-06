# wrap, unwrap và SSLEngineResult

## 1. SSLEngine giải quyết bài toán nào?

`javax.net.ssl.SSLEngine` là API JSSE cho phép ứng dụng xử lý giao thức TLS mà không gắn chặt việc mã hóa với một socket cụ thể. API nhận dữ liệu ứng dụng, tạo hoặc tiêu thụ bản ghi TLS và báo trạng thái của quá trình bắt tay, truyền dữ liệu hay đóng kết nối.

`SSLEngine` được đưa vào Java 5 và vẫn là API chuẩn trong JDK hiện đại. Nó đặc biệt hữu ích khi xây dựng server/client non-blocking với NIO, event loop hoặc transport tùy chỉnh.

Điểm quan trọng là `SSLEngine` không tự đọc hay ghi socket. Ứng dụng phải quản lý network I/O, các `ByteBuffer`, thời điểm gọi `wrap()` và `unwrap()`, cũng như các tác vụ bắt tay được engine giao lại.

Trong module `JAVA_VERSION_JAVA5`, bài học tập trung vào ba thành phần:

- `wrap()` chuyển dữ liệu ứng dụng thành dữ liệu TLS để gửi qua mạng.
- `unwrap()` giải mã dữ liệu TLS nhận từ mạng thành dữ liệu ứng dụng.
- `SSLEngineResult` báo kết quả của từng lần gọi, gồm trạng thái, trạng thái handshake và số byte đã tiêu thụ/tạo ra.

Sau bài học, bạn có thể:

1. Mô tả chiều dữ liệu của wrap và unwrap.
2. Đọc đúng `Status`, `HandshakeStatus`, `bytesConsumed()` và `bytesProduced()`.
3. Quản lý ByteBuffer theo read mode/write mode và xử lý I/O từng phần.
4. Phân biệt `BUFFER_UNDERFLOW`, `BUFFER_OVERFLOW`, `CLOSED` và `OK`.
5. Điều khiển TLS handshake, kể cả delegated task và các trạng thái cần wrap/unwrap tiếp.
6. Xử lý đóng TLS bằng `close_notify`.
7. Cấu hình TLS hiện đại, xác thực chứng thư và hostname đúng cách.
8. Tổ chức event loop không busy-spin, không làm mất dữ liệu và không gọi engine đồng thời.

## 2. Vị trí của SSLEngine trong luồng TLS

Một kết nối TLS có hai phía: client và server. Mỗi phía sở hữu một `SSLEngine` cùng các buffer của kết nối đó. Ứng dụng vận chuyển byte TLS giữa hai phía bằng socket, channel hoặc transport khác.

```mermaid
flowchart LR
    A["Ứng dụng gửi plaintext"] --> B["ByteBuffer nguồn"]
    B --> C["SSLEngine.wrap()"]
    C --> D["Network ByteBuffer"]
    D --> E["Socket / Channel"]
    E --> F["Network ByteBuffer phía nhận"]
    F --> G["SSLEngine.unwrap()"]
    G --> H["Plaintext ByteBuffer"]
    H --> I["Ứng dụng nhận dữ liệu"]
```

Chiều dữ liệu:

| API | Buffer nguồn | Buffer đích | Ý nghĩa |
| --- | --- | --- | --- |
| `wrap(src, dst)` | Plaintext của ứng dụng | TLS record để gửi | Mã hóa và đóng gói dữ liệu ứng dụng |
| `unwrap(src, dst)` | TLS record nhận từ mạng | Plaintext của ứng dụng | Phân tích record, giải mã và trả dữ liệu ứng dụng |

Trong handshake, engine cũng dùng `wrap()` và `unwrap()` để tạo/tiêu thụ các thông điệp TLS điều khiển. Vì vậy, không phải mọi byte do `wrap()` tạo ra đều là dữ liệu ứng dụng; có thể đó là handshake message hoặc alert.

`SSLEngine` không quản lý TCP connection, không tự flush channel và không quyết định thread nào đọc socket. Đây là trách nhiệm của lớp transport.

## 3. SSLEngineResult chứa những gì?

Mỗi lần gọi `wrap()` hoặc `unwrap()` trả về một `SSLEngineResult`. Kết quả có bốn thông tin chính:

| Method | Ý nghĩa |
| --- | --- |
| `getStatus()` | Trạng thái xử lý dữ liệu của lần gọi |
| `getHandshakeStatus()` | Trạng thái handshake sau lần gọi |
| `bytesConsumed()` | Số byte đã tiêu thụ từ buffer nguồn |
| `bytesProduced()` | Số byte đã ghi vào buffer đích |

Ví dụ:

```java
SSLEngineResult result = engine.wrap(applicationData, networkOut);

System.out.println("status = " + result.getStatus());
System.out.println("handshake = " + result.getHandshakeStatus());
System.out.println("consumed = " + result.bytesConsumed());
System.out.println("produced = " + result.bytesProduced());
```

Các bộ đếm là bằng chứng cụ thể cho biết engine đã tiến triển đến đâu. Không giả định một lần gọi xử lý hết buffer nguồn. Dữ liệu còn lại phải được giữ lại để lần sau tiếp tục.

`SSLEngineResult` là kết quả của một lần thao tác, không phải trạng thái kết nối lâu dài. Sau mỗi lần gọi, cần đọc kết quả và cập nhật trạng thái của event loop.

## 4. Status: kết quả xử lý buffer

`SSLEngineResult.Status` có bốn giá trị:

| Status | Ý nghĩa | Hướng xử lý thường gặp |
| --- | --- | --- |
| `OK` | Thao tác hoàn tất theo trạng thái hiện tại | Kiểm tra byte đã tiêu thụ/tạo và handshake status |
| `BUFFER_UNDERFLOW` | Dữ liệu nguồn chưa đủ để xử lý trọn đơn vị cần thiết | Giữ byte còn lại và đọc thêm dữ liệu mạng |
| `BUFFER_OVERFLOW` | Buffer đích không đủ chỗ | Tăng dung lượng buffer đích rồi thử tiếp phần dữ liệu còn lại |
| `CLOSED` | Engine đã đóng chiều tương ứng hoặc thao tác gặp trạng thái đóng | Xử lý dữ liệu cuối, alert và lifecycle đóng kết nối |

`BUFFER_UNDERFLOW` thường xuất hiện khi `unwrap()` nhận một phần TLS record. Đây không nhất thiết là lỗi giao thức; dữ liệu có thể chỉ đang đến theo nhiều lần đọc socket.

`BUFFER_OVERFLOW` có thể xảy ra khi `wrap()` cần thêm chỗ cho packet TLS hoặc `unwrap()` cần thêm chỗ cho plaintext. Dung lượng buffer ban đầu nên dựa vào `SSLSession.getPacketBufferSize()` và `getApplicationBufferSize()`, nhưng vẫn phải có cơ chế tăng buffer khi cần.

`CLOSED` không có nghĩa ứng dụng được bỏ qua các byte đã được tạo trong cùng kết quả. Hãy kiểm tra `bytesProduced()` và flush dữ liệu TLS cuối cùng trước khi đóng transport.

## 5. HandshakeStatus: engine muốn ứng dụng làm gì tiếp?

`SSLEngineResult.HandshakeStatus` mô tả bước tiếp theo của handshake:

| Giá trị | Ý nghĩa | Hành động của ứng dụng |
| --- | --- | --- |
| `NEED_WRAP` | Engine cần tạo dữ liệu TLS gửi ra | Gọi `wrap()`, sau đó ghi byte ra mạng |
| `NEED_UNWRAP` | Engine cần nhận dữ liệu TLS từ peer | Đọc mạng rồi gọi `unwrap()` |
| `NEED_TASK` | Engine có delegated task cần chạy | Lấy task bằng `getDelegatedTask()` và thực thi |
| `FINISHED` | Handshake vừa hoàn tất trong thao tác hiện tại | Chuyển kết nối sang trạng thái sẵn sàng dữ liệu khi kết quả xác nhận |
| `NOT_HANDSHAKING` | Hiện không có handshake cần xử lý | Có thể xử lý dữ liệu ứng dụng, nhưng vẫn theo dõi trạng thái sau mỗi thao tác |

Có một chi tiết API quan trọng: `FINISHED` được báo trong `SSLEngineResult.getHandshakeStatus()` của thao tác hoàn tất handshake; nó không được trả về từ `SSLEngine.getHandshakeStatus()`. Khi gọi getter trên engine sau đó, trạng thái thường là `NOT_HANDSHAKING`.

Trên JDK 9 trở lên có thêm `NEED_UNWRAP_AGAIN`. Trạng thái này có nghĩa engine cần tiếp tục unwrap dữ liệu đã có trong trạng thái nội bộ mà không cần chờ thêm byte từ socket. Event loop phải gọi `unwrap()` tiếp thay vì đăng ký chờ read mới.

Không suy luận handshake đã hoàn tất chỉ từ `Status.OK`. Một lần wrap có thể trả `OK` nhưng handshake vẫn cần task, unwrap hoặc wrap tiếp theo.

## 6. wrap(): mã hóa plaintext thành TLS record

`wrap()` nhận plaintext trong buffer nguồn và ghi dữ liệu TLS đã tạo vào buffer đích:

```java
ByteBuffer applicationOut = ByteBuffer.wrap(
        "hello".getBytes("UTF-8"));

ByteBuffer networkOut =
        ByteBuffer.allocate(engine.getSession().getPacketBufferSize());

SSLEngineResult result = engine.wrap(applicationOut, networkOut);

System.out.println("consumed = " + result.bytesConsumed());
System.out.println("produced = " + result.bytesProduced());
```

Sau khi gọi:

- Vị trí của source tiến lên theo số byte engine đã tiêu thụ.
- Vị trí của destination tiến lên theo số byte TLS đã tạo.
- Destination đang ở write mode và cần flip trước khi ghi ra channel.
- Source có thể còn dữ liệu chưa được tiêu thụ.

Trong handshake, ứng dụng cũng gọi `wrap()` với một source rỗng để engine tạo ClientHello, handshake message hoặc alert theo trạng thái của nó:

```java
ByteBuffer empty = ByteBuffer.allocate(0);
ByteBuffer networkOut =
        ByteBuffer.allocate(engine.getSession().getPacketBufferSize());

SSLEngineResult result = engine.wrap(empty, networkOut);
```

Khi `getHandshakeStatus()` là `NEED_WRAP`, thông thường phải ưu tiên tạo và gửi handshake bytes. Không tự đưa plaintext ứng dụng vào giữa handshake nếu state machine chưa cho phép.

## 7. unwrap(): giải mã TLS record thành plaintext

`unwrap()` nhận byte TLS từ mạng và ghi plaintext vào buffer đích:

```java
ByteBuffer networkIn = ByteBuffer.wrap(receivedTlsBytes);
ByteBuffer applicationIn =
        ByteBuffer.allocate(engine.getSession().getApplicationBufferSize());

SSLEngineResult result = engine.unwrap(networkIn, applicationIn);

System.out.println("consumed = " + result.bytesConsumed());
System.out.println("produced = " + result.bytesProduced());
```

Sau khi gọi:

- Source network tiến lên theo số byte TLS đã tiêu thụ.
- Destination application tiến lên theo số byte plaintext đã tạo.
- Destination cần flip để ứng dụng đọc plaintext.
- Một TLS record có thể chưa đầy đủ; engine có thể trả `BUFFER_UNDERFLOW` và để lại byte chưa tiêu thụ trong source.

Một lần unwrap cũng có thể tiêu thụ handshake message thay vì trả plaintext. Vì vậy, luôn xử lý cả `Status` lẫn `HandshakeStatus`.

Không chuyển trực tiếp byte trong network buffer cho tầng nghiệp vụ. Chỉ dữ liệu được engine giải mã thành công trong application buffer mới được chuyển tới parser hoặc protocol phía trên.

## 8. ByteBuffer: read mode và write mode

Phần lớn lỗi khi tích hợp `SSLEngine` đến từ việc dùng sai trạng thái `ByteBuffer`.

- **Write mode:** ghi dữ liệu vào buffer; position tăng, limit thường bằng capacity.
- **Read mode:** đọc dữ liệu đã ghi; gọi `flip()` để đặt limit bằng position và position về 0.
- **compact():** giữ lại phần chưa đọc, dời về đầu buffer và chuyển về write mode.
- **clear():** bỏ trạng thái dữ liệu hiện tại và chuẩn bị ghi từ đầu; chỉ dùng khi không cần giữ byte nào.

Bốn buffer thường có vòng đời:

| Buffer | Dữ liệu | Vòng đời phổ biến |
| --- | --- | --- |
| `applicationOut` | Plaintext chờ mã hóa | Ứng dụng ghi → flip → wrap → compact |
| `networkOut` | TLS bytes chờ gửi | wrap ghi → flip → channel write → compact nếu còn |
| `networkIn` | TLS bytes vừa nhận | channel read ghi → flip → unwrap → compact |
| `applicationIn` | Plaintext vừa giải mã | unwrap ghi → flip → ứng dụng đọc → compact/clear |

Ví dụ với buffer plaintext chờ gửi:

```java
applicationOut.flip();

SSLEngineResult result =
        engine.wrap(applicationOut, networkOut);

// Giữ lại plaintext chưa được wrap.
applicationOut.compact();
```

Ví dụ với buffer TLS nhận từ socket:

```java
networkIn.flip();

SSLEngineResult result =
        engine.unwrap(networkIn, applicationIn);

// Giữ lại TLS bytes chưa được tiêu thụ.
networkIn.compact();
```

Không gọi `clear()` lên network buffer còn byte TLS chưa xử lý hoặc buffer output còn byte chưa gửi. Làm vậy sẽ âm thầm làm mất dữ liệu của một record hoặc handshake.

## 9. Xử lý partial network I/O

Socket channel non-blocking có thể đọc hoặc ghi ít byte hơn yêu cầu. Một lần `write()` không bảo đảm gửi hết buffer; một lần `read()` không bảo đảm nhận đủ TLS record.

Với network output:

1. Sau wrap, gọi `flip()`.
2. Gọi channel write.
3. Nếu buffer còn byte, giữ lại và chờ channel sẵn sàng ghi tiếp.
4. Chỉ compact hoặc clear theo đúng số byte còn lại.

```java
networkOut.flip();

while (networkOut.hasRemaining()) {
    int written = socketChannel.write(networkOut);

    if (written == 0) {
        // Non-blocking channel chưa ghi thêm được.
        // Giữ buffer và chờ OP_WRITE.
        break;
    }
}

networkOut.compact();
```

Với network input, đọc thêm vào vùng trống của buffer đang ở write mode. Khi có dữ liệu, flip trước khi unwrap; sau khi unwrap, compact để giữ phần chưa tiêu thụ.

Không dùng vòng lặp chờ bận khi channel trả 0. Với NIO non-blocking, đăng ký readiness phù hợp rồi trả quyền điều khiển cho event loop.

## 10. BUFFER_UNDERFLOW: giữ dữ liệu và đọc thêm

`BUFFER_UNDERFLOW` cho biết dữ liệu hiện có trong source chưa đủ để engine hoàn thành thao tác unwrap. Ví dụ, một TLS record có thể bị chia thành nhiều TCP segment hoặc nhiều lần đọc.

Quy trình:

1. Kiểm tra `bytesConsumed()` và `bytesProduced()`.
2. Giữ lại mọi byte source chưa tiêu thụ.
3. Compact network input để dồn byte còn lại về đầu buffer.
4. Đọc thêm dữ liệu vào vùng trống.
5. Flip và gọi unwrap lại.

Nếu buffer đã đầy nhưng vẫn underflow, có thể cần tăng dung lượng vì record hoặc dữ liệu cần xử lý lớn hơn vùng trống hiện có. Dùng `SSLSession.getPacketBufferSize()` làm gợi ý kích thước, không xem nó là giới hạn duy nhất cho mọi tình huống.

Không bỏ byte chưa tiêu thụ rồi tiếp tục đọc record kế tiếp. TLS record stream phải được đưa vào engine theo đúng thứ tự byte.

Nếu socket trả EOF trước khi peer gửi TLS close_notify, cần xử lý như kết nối bị cắt bất thường theo chính sách ứng dụng; không mặc định đây là đóng TLS sạch.

## 11. BUFFER_OVERFLOW: mở rộng buffer đích

`BUFFER_OVERFLOW` có nghĩa destination không đủ dung lượng cho thao tác hiện tại. Cần mở rộng destination và tiếp tục với dữ liệu chưa được xử lý.

- Với `wrap()`, buffer đích là network output; tham khảo `session.getPacketBufferSize()`.
- Với `unwrap()`, buffer đích là application output; tham khảo `session.getApplicationBufferSize()`.

Khi tăng kích thước, phải giữ dữ liệu đã được ghi trong buffer cũ:

```java
private static ByteBuffer growWriteBuffer(
        ByteBuffer oldBuffer,
        int minimumCapacity) {

    int newCapacity = Math.max(
            oldBuffer.capacity() * 2,
            minimumCapacity);

    ByteBuffer larger = ByteBuffer.allocate(newCapacity);

    oldBuffer.flip();
    larger.put(oldBuffer);

    return larger;
}
```

Helper trên giả định buffer cũ đang ở write mode và dữ liệu từ position 0 đến position hiện tại cần được giữ. Nếu buffer ở read mode, phải thiết kế helper tương ứng và giữ phần chưa đọc; không dùng một helper mà không xét mode.

Sau khi mở rộng, tiếp tục thao tác với phần source còn lại. Luôn kiểm tra bộ đếm consumed/produced để tránh gửi lại byte đã được engine tiêu thụ hoặc bỏ mất byte đã tạo.

## 12. Handshake là một state machine

Trước khi trao đổi application data, hai phía phải thương lượng phiên TLS. Có thể khởi động chủ động bằng `beginHandshake()` sau khi cấu hình mode và SSL parameters.

State machine cơ bản:

```mermaid
stateDiagram-v2
    [*] --> NEED_WRAP
    NEED_WRAP --> NEED_UNWRAP: wrap và gửi TLS bytes
    NEED_UNWRAP --> NEED_TASK: unwrap yêu cầu delegated task
    NEED_UNWRAP --> NEED_WRAP: unwrap xong, engine cần gửi tiếp
    NEED_TASK --> NEED_WRAP: task hoàn tất và engine cần wrap
    NEED_TASK --> NEED_UNWRAP: task hoàn tất và engine cần unwrap
    NEED_UNWRAP --> NOT_HANDSHAKING: handshake hoàn tất
    NEED_WRAP --> NOT_HANDSHAKING: result báo FINISHED
    NOT_HANDSHAKING --> [*]
```

State thực tế phụ thuộc TLS version, role client/server, certificate authentication, provider và kết quả từng thao tác. Không hard-code một chuỗi bước cố định cho mọi handshake.

Vòng điều khiển nên đọc `engine.getHandshakeStatus()`, thực hiện đúng hành động được yêu cầu, rồi đọc lại trạng thái sau khi có kết quả. Nếu có delegated task bất đồng bộ, chỉ tiếp tục engine khi task đã hoàn tất.

## 13. Xử lý từng HandshakeStatus

Một event loop thường có nhánh xử lý tương ứng:

- `NEED_WRAP`: gọi `wrap()` với buffer rỗng để tạo handshake bytes, rồi ghi hết network output theo khả năng của channel.
- `NEED_UNWRAP`: nếu chưa có network bytes thì chờ đọc; nếu đã có, gọi `unwrap()`.
- `NEED_TASK`: lấy và chạy delegated task.
- `NEED_UNWRAP_AGAIN`: gọi `unwrap()` tiếp mà không chờ socket read mới.
- `NOT_HANDSHAKING`: handshake hiện không cần bước điều khiển; có thể xử lý application data và tiếp tục theo dõi engine.
- `FINISHED`: chỉ quan sát qua kết quả thao tác vừa hoàn tất, rồi đánh dấu handshake hoàn tất trong connection state.

`NEED_UNWRAP_AGAIN` được bổ sung từ Java 9. Code phải biên dịch trên runtime cũ hơn không thể tham chiếu enum constant này; khi chạy trên JDK hiện đại, cần xử lý trạng thái đó để tránh chờ network event không bao giờ cần thiết.

Không gọi unwrap khi chưa có byte chỉ vì trạng thái là NEED_UNWRAP; hãy chờ dữ liệu. Ngoại lệ là NEED_UNWRAP_AGAIN, nơi engine yêu cầu thử unwrap tiếp với trạng thái nội bộ hiện có.

## 14. Delegated task và NEED_TASK

Một số bước handshake cần công việc bổ sung như xác minh certificate chain hoặc xử lý tác vụ mật mã. Engine báo `NEED_TASK` và cung cấp Runnable qua `getDelegatedTask()`.

Ví dụ đơn giản:

```java
Runnable task;
while ((task = engine.getDelegatedTask()) != null) {
    task.run();
}
```

Trong server có event loop, không nên chạy tác vụ có thể tốn thời gian ngay trên thread I/O. Có thể gửi task sang executor có giới hạn; khi tất cả task hoàn tất, đánh thức connection/event loop để đọc lại handshake status.

Các nguyên tắc:

- Lấy tất cả task đang được engine cung cấp.
- Không bỏ qua task rồi tiếp tục wrap/unwrap như thể handshake đã sẵn sàng.
- Không để hàng đợi delegated task không giới hạn.
- Gắn task với đúng connection và không chạy đồng thời thao tác khác trên cùng engine khi state đang được task xử lý.
- Xử lý exception từ task theo lifecycle TLS của connection.

Task có thể liên quan tới xác thực chứng thư và có thể tốn CPU. Cần giới hạn concurrency để một lượng lớn handshake không chiếm hết worker pool.

## 15. Khởi tạo SSLEngine và cấu hình TLS hiện đại

`SSLEngine` được tạo từ `SSLContext`. Context cần được khởi tạo với KeyManager và TrustManager phù hợp với vai trò của ứng dụng.

Ví dụ phía client:

```java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLParameters;

SSLContext context = createConfiguredSslContext();

SSLEngine engine =
        context.createSSLEngine("api.example.com", 443);

engine.setUseClientMode(true);

SSLParameters parameters = engine.getSSLParameters();
parameters.setProtocols(new String[] {
        "TLSv1.3",
        "TLSv1.2"
});
parameters.setEndpointIdentificationAlgorithm("HTTPS");

engine.setSSLParameters(parameters);
engine.beginHandshake();
```

Đoạn ví dụ dùng API của JDK hiện đại. `setEndpointIdentificationAlgorithm("HTTPS")` yêu cầu JSSE kiểm tra hostname theo quy tắc HTTPS trong quá trình handshake. Chỉ kiểm tra certificate chain là chưa đủ nếu ứng dụng kết nối tới một hostname cụ thể.

Với server, gọi `setUseClientMode(false)` trước handshake. Nếu yêu cầu mutual TLS, cấu hình client authentication qua SSLParameters và TrustManager phù hợp. Không bật client authentication nếu contract không yêu cầu.

Chỉ cho phép TLS version và cipher suite theo chính sách bảo mật hiện hành của hệ thống. TLS 1.2 và TLS 1.3 là các lựa chọn phổ biến hiện nay; không bật SSLv3 hoặc TLS 1.0/1.1 cho hệ thống mới. Khả năng cụ thể phụ thuộc JDK, provider và cấu hình triển khai.

## 16. Dữ liệu ứng dụng sau handshake

Khi handshake hoàn tất, ứng dụng có thể trao đổi plaintext thông qua wrap và unwrap. Tuy nhiên, TLS 1.3 có thể có hoạt động post-handshake; không nên giả định mọi trạng thái handshake chỉ xuất hiện đúng một lần lúc kết nối bắt đầu.

Trước khi gửi dữ liệu:

1. Bảo đảm handshake đã hoàn tất theo kết quả engine.
2. Xác định network output không còn byte TLS cũ chưa gửi.
3. Đưa plaintext vào application output buffer.
4. Gọi wrap và giữ lại plaintext chưa tiêu thụ.
5. Gửi toàn bộ TLS bytes theo partial-write handling.

Khi nhận dữ liệu:

1. Đọc byte từ network vào network input buffer.
2. Gọi unwrap theo trạng thái engine.
3. Xử lý handshake status và các alert nếu có.
4. Chuyển plaintext đã tạo cho tầng protocol phía trên.
5. Giữ lại byte TLS chưa tiêu thụ để xử lý tiếp.

Một lần unwrap có thể tạo nhiều byte plaintext hoặc không tạo plaintext nào nếu chỉ xử lý handshake/control message. Không coi bytesProduced bằng 0 là lỗi nếu handshake vẫn có tiến triển.

## 17. Đóng kết nối TLS đúng cách

Đóng TCP socket ngay lập tức có thể bỏ mất TLS close alert. TLS có cơ chế đóng sạch bằng `close_notify`.

Để bắt đầu đóng chiều gửi:

```java
engine.closeOutbound();
```

Sau đó tiếp tục gọi `wrap()` với buffer rỗng khi engine cần tạo alert, rồi gửi hết network output trước khi đóng transport. Chỉ gọi closeOutbound mà không flush byte TLS tạo ra chưa hoàn tất quy trình đóng.

Chiều nhận cần theo dõi alert đóng từ peer. `closeInbound()` có thể ném `SSLException` nếu peer đóng transport mà không gửi close_notify theo kỳ vọng của engine. Hãy phân biệt đóng TLS sạch với TCP bị cắt đột ngột; dữ liệu cuối cùng có thể bị truncate.

Các method quan trọng:

| Method | Ý nghĩa |
| --- | --- |
| `closeOutbound()` | Bắt đầu đóng chiều gửi TLS |
| `isOutboundDone()` | Kiểm tra chiều gửi đã hoàn tất theo engine |
| `closeInbound()` | Đánh dấu chiều nhận đóng |
| `isInboundDone()` | Kiểm tra chiều nhận đã hoàn tất |
| `isDone()` trên result không có; dùng trạng thái engine và lifecycle connection | Tránh nhầm API kết quả với trạng thái engine |

`SSLEngine` không tự đóng socket/channel. Lớp transport quyết định thời điểm đóng sau khi TLS alert và dữ liệu đang chờ đã được xử lý.

## 18. Buffer sizing và quản lý bộ nhớ

`SSLSession` cung cấp kích thước gợi ý:

- `getPacketBufferSize()`: dung lượng cần thiết để chứa TLS packet/record.
- `getApplicationBufferSize()`: dung lượng gợi ý cho dữ liệu ứng dụng sau giải mã.

Có thể dùng các giá trị này để cấp phát ban đầu:

```java
SSLSession session = engine.getSession();

ByteBuffer networkIn =
        ByteBuffer.allocate(session.getPacketBufferSize());

ByteBuffer networkOut =
        ByteBuffer.allocate(session.getPacketBufferSize());

ByteBuffer applicationIn =
        ByteBuffer.allocate(session.getApplicationBufferSize());

ByteBuffer applicationOut =
        ByteBuffer.allocate(session.getApplicationBufferSize());
```

Đây là kích thước khởi đầu, không phải lý do bỏ cơ chế overflow. Kích thước session có thể thay đổi theo negotiated parameters hoặc provider. Luôn xử lý BUFFER_OVERFLOW bằng cách mở rộng buffer có bảo toàn dữ liệu.

Trong server nhiều kết nối, buffer direct có thể giảm copy ở một số đường I/O nhưng tiêu thụ native memory và cần đo đạc. Dùng pool chỉ khi có ownership rõ ràng, tránh tái sử dụng buffer trước khi connection cũ đã gửi/đọc xong.

Đặt giới hạn tổng buffer theo số kết nối và back-pressure. Nếu mỗi kết nối giữ nhiều buffer lớn, tổng heap/native memory có thể tăng nhanh dù từng buffer riêng lẻ hợp lệ.

## 19. Thread safety và event-loop integration

Không chia sẻ một `SSLEngine` cho nhiều thread gọi `wrap()`/`unwrap()` đồng thời. Trạng thái handshake, sequence number, buffer và trạng thái đóng gắn chặt với từng connection.

Một thiết kế dễ kiểm soát là mỗi connection có một owner event loop:

- Owner quản lý engine và bốn nhóm buffer.
- I/O readiness được đưa về owner.
- Delegated task chạy ở executor riêng.
- Khi task hoàn tất, owner được đánh thức để tiếp tục state machine.
- Application thread gửi plaintext qua queue bounded tới owner thay vì gọi wrap trực tiếp.

Không để delegated task giữ lock trong lúc chờ I/O hoặc gọi callback quay lại engine trên thread khác. Xác định rõ ai sở hữu engine và buffer ở từng thời điểm.

Khi channel không đọc/ghi được, đăng ký readiness và quay lại event loop. Không lặp vô hạn với bytesConsumed/bytesProduced bằng 0; nếu không có tiến triển và không có task cần chạy, phải chờ sự kiện phù hợp.

## 20. Xử lý lỗi và chẩn đoán

Các thao tác wrap/unwrap và handshake có thể ném `SSLException` hoặc subtype. Cần phân biệt lỗi giao thức, lỗi chứng thư, lỗi I/O và lỗi lập trình buffer.

Một số nhóm lỗi:

- `SSLHandshakeException`: handshake thất bại, ví dụ certificate hoặc protocol negotiation không thành công.
- `SSLPeerUnverifiedException`: danh tính peer chưa được xác minh hoặc không thể lấy thông tin xác thực.
- `SSLProtocolException`: dữ liệu hoặc trạng thái giao thức không hợp lệ.
- `SSLException`: lỗi TLS/JSSE tổng quát.

Ghi log đủ để vận hành nhưng không ghi plaintext nhạy cảm, private key, session secret hoặc toàn bộ packet. Các trường hữu ích gồm connection ID nội bộ, role, negotiated protocol/cipher sau handshake, result status, handshake status, bytes consumed/produced và loại exception.

Không hạ cấp TLS version hoặc tắt hostname/certificate verification chỉ để làm handshake thành công. Hãy tìm nguyên nhân từ trust store, hostname, certificate chain, thời gian hệ thống, protocol policy hoặc cấu hình server.

## 21. Kiểm thử wrap, unwrap và SSLEngineResult

Nên có unit/integration test cho cả state machine và buffer lifecycle.

| Tình huống | Điều cần xác minh |
| --- | --- |
| Handshake thành công | Client/server engine đạt trạng thái hoàn tất |
| Handshake cần task | Tất cả delegated task được chạy trước khi tiếp tục |
| Network record bị chia nhỏ | BUFFER_UNDERFLOW giữ byte và đọc thêm |
| Destination quá nhỏ | BUFFER_OVERFLOW mở rộng buffer mà không mất dữ liệu |
| Channel write một phần | Byte TLS còn lại được gửi ở lần tiếp theo |
| Nhiều record trong một lần read | Unwrap lặp cho tới khi hết dữ liệu hoặc cần read thêm |
| TLS 1.3 | State machine xử lý trạng thái hiện đại, gồm NEED_UNWRAP_AGAIN khi provider trả về |
| Peer gửi close_notify | Chiều nhận kết thúc sạch |
| Peer cắt TCP đột ngột | Phân biệt truncation với đóng TLS sạch |
| Certificate sai hostname | Handshake thất bại khi HTTPS endpoint identification bật |
| Nhiều connection đồng thời | Engine/buffer không bị dùng chéo giữa các connection |

Có thể tạo hai SSLEngine trong test, một client mode và một server mode, rồi chuyển byte network output của bên này sang network input của bên kia qua buffer trong bộ nhớ. Cách này giúp kiểm tra state machine mà không cần mở cổng mạng.

Integration test vẫn cần certificate test và trust chain hợp lệ. Không dùng TrustManager chấp nhận mọi certificate trong test rồi vô tình đưa cấu hình đó vào production.

Khi kiểm thử partial I/O, cố tình giới hạn số byte đọc/ghi mỗi lượt và chia TLS record thành các đoạn nhỏ. Điều này phát hiện lỗi mà test chỉ chuyển toàn bộ buffer thường không thấy.

## 22. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nghĩ SSLEngine tự đọc/ghi socket | Dữ liệu không được vận chuyển | Tự quản lý channel và network buffer |
| Đảo chiều wrap/unwrap | Dữ liệu sai luồng | wrap: plaintext → TLS; unwrap: TLS → plaintext |
| Không flip trước khi đọc hoặc unwrap | Engine nhìn thấy limit/position sai | Tuân thủ read/write mode |
| clear buffer còn byte chưa xử lý | Mất TLS record hoặc plaintext | Dùng compact và giữ phần còn lại |
| Nghĩ một lần write gửi hết | Byte TLS bị bỏ lại | Xử lý partial write và chờ OP_WRITE |
| Coi BUFFER_UNDERFLOW là lỗi fatal | Đóng kết nối dù record chỉ đến từng phần | Giữ byte, đọc thêm rồi unwrap lại |
| Coi BUFFER_OVERFLOW là lỗi giao thức | Hủy dữ liệu hợp lệ | Tăng destination buffer và retry |
| Chỉ kiểm tra Status.OK | Bỏ qua handshake cần tiếp tục | Kiểm tra cả HandshakeStatus |
| Bỏ qua NEED_TASK | Handshake bị treo hoặc thất bại | Chạy delegated task |
| Chờ socket read ở NEED_UNWRAP_AGAIN | Event loop có thể chờ vô hạn | Unwrap lại ngay theo trạng thái engine |
| Chia sẻ engine giữa nhiều thread | Race và hỏng trạng thái TLS | Một owner tuần tự hóa thao tác mỗi connection |
| Đóng TCP trước close_notify | Peer có thể thấy truncation | Flush TLS close alert trước khi đóng transport |
| Tắt hostname verification | Chấp nhận nhầm peer | Bật endpoint identification và trust đúng |
| Dùng TLS cũ để tương thích tùy tiện | Giảm bảo vệ kết nối | Theo chính sách TLS hiện hành của hệ thống |

## 23. Bài tập tự đánh giá

### Bài 1. Chiều dữ liệu

`wrap()` và `unwrap()` khác nhau thế nào?

**Đáp án:** wrap nhận plaintext ứng dụng và tạo TLS bytes để gửi; unwrap nhận TLS bytes và tạo plaintext cho ứng dụng.

### Bài 2. Bộ đếm

`bytesConsumed()` và `bytesProduced()` cho biết điều gì?

**Đáp án:** Số byte source đã được engine tiêu thụ và số byte destination đã được engine ghi trong lần gọi hiện tại.

### Bài 3. Underflow

`unwrap()` trả BUFFER_UNDERFLOW khi network buffer mới nhận một phần record. Ứng dụng nên làm gì?

**Đáp án:** Giữ byte chưa tiêu thụ bằng compact, đọc thêm vào vùng trống, flip rồi unwrap lại.

### Bài 4. Overflow

`wrap()` trả BUFFER_OVERFLOW. Buffer nào cần được xử lý?

**Đáp án:** Network destination buffer cần thêm dung lượng; bảo toàn dữ liệu đã tạo và tiếp tục với phần plaintext chưa tiêu thụ.

### Bài 5. Delegated task

Khi handshake status là NEED_TASK, có thể tiếp tục gọi wrap/unwrap ngay không?

**Đáp án:** Không. Lấy và chạy delegated task; chỉ tiếp tục state machine sau khi task hoàn tất.

### Bài 6. NEED_UNWRAP_AGAIN

Trên JDK hỗ trợ trạng thái này, vì sao không chờ socket read?

**Đáp án:** Engine có thể có dữ liệu nội bộ cần unwrap tiếp mà không cần byte mới từ mạng. Gọi unwrap lại theo yêu cầu engine.

### Bài 7. Hostname verification

Vì sao kiểm tra certificate chain chưa đủ cho HTTPS client?

**Đáp án:** Client còn phải xác minh danh tính trong certificate phù hợp hostname đích. Cấu hình endpoint identification algorithm HTTPS trước handshake.

### Bài 8. Đóng kết nối

Vì sao phải gửi close_notify trước khi đóng TCP sạch?

**Đáp án:** close_notify báo TLS peer rằng chiều gửi đã kết thúc có chủ đích. Đóng TCP đột ngột có thể bị xem là dữ liệu bị truncate.

## 24. Checklist production

1. SSLContext có KeyManager/TrustManager phù hợp với role không?
2. Client/server mode có được đặt trước beginHandshake không?
3. Protocol và cipher suite có theo chính sách TLS hiện hành không?
4. HTTPS client có bật hostname verification không?
5. Mỗi connection có engine và buffer state riêng không?
6. wrap/unwrap có dùng đúng chiều dữ liệu không?
7. ByteBuffer có flip/compact/clear đúng thời điểm không?
8. Có giữ byte chưa tiêu thụ sau partial I/O và underflow không?
9. Có tăng buffer đích an toàn khi overflow không?
10. Có kiểm tra Status, HandshakeStatus và byte counters sau mỗi lần gọi không?
11. Có xử lý NEED_TASK và NEED_UNWRAP_AGAIN trên JDK hỗ trợ không?
12. Event loop có tránh busy-spin khi channel không tiến triển không?
13. Delegated task có executor và queue giới hạn không?
14. Engine có được một owner tuần tự hóa thao tác không?
15. Output TLS còn chờ có được flush trước khi đóng channel không?
16. close_notify và truncation có được phân biệt không?
17. Có giới hạn buffer memory và số connection đồng thời không?
18. Test có bao phủ fragmented records, partial writes, overflow, underflow, handshake và close không?

## 25. Tài liệu tham khảo

- [Java SE 26 API — SSLEngine](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLEngine.html): wrap, unwrap, handshake, delegated task, buffer và lifecycle.
- [Java SE 26 API — SSLEngineResult](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLEngineResult.html): Status, HandshakeStatus, bytesConsumed và bytesProduced.
- [Java SE 26 API — SSLParameters](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLParameters.html): TLS protocol, client authentication và endpoint identification.
- [Java Secure Socket Extension (JSSE) Reference Guide](https://docs.oracle.com/en/java/javase/26/security/java-secure-socket-extension-jsse-reference-guide.html): kiến trúc JSSE, TLS context, certificate và cấu hình bảo mật.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): handshake, record protocol, alert và close_notify của TLS 1.3.

**Ghi nhớ:** wrap biến plaintext thành TLS bytes; unwrap biến TLS bytes thành plaintext. SSLEngineResult cho biết engine đã tiêu thụ/tạo bao nhiêu byte và cần bước handshake nào tiếp theo. Hãy giữ đúng trạng thái ByteBuffer, xử lý partial I/O, underflow/overflow, delegated task và close_notify; SSLEngine không thay thế transport, hostname verification hay chính sách TLS an toàn.

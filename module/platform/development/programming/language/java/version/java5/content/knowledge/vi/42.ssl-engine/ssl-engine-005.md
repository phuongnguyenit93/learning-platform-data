# Các trạng thái xử lý và trạng thái bắt tay

`SSLEngine` là API JSSE cho phép ứng dụng xử lý TLS theo kiểu non-blocking, tách việc mã hóa/giải mã TLS khỏi socket I/O. Ứng dụng đưa dữ liệu ứng dụng vào `wrap()` để tạo TLS records gửi đi, và đưa TLS records nhận được vào `unwrap()` để lấy dữ liệu ứng dụng. Trong quá trình này, engine trả về hai nhóm trạng thái: trạng thái của thao tác vừa thực hiện và trạng thái bắt tay cho biết bước tiếp theo.

Hai nhóm trạng thái không thể thay thế nhau:

- `SSLEngineResult.Status` mô tả kết quả của lần gọi `wrap()` hoặc `unwrap()`: thành công, thiếu dữ liệu, thiếu dung lượng buffer hoặc đã đóng.
- `SSLEngineResult.HandshakeStatus` mô tả tiến trình TLS handshake: cần wrap, cần unwrap, cần chạy delegated task, vừa hoàn tất hoặc hiện không bắt tay.

Hiểu đúng hai nhóm này là điều kiện để viết event loop TLS không bị treo, không bỏ sót dữ liệu và không xử lý ứng dụng trước khi handshake hoàn tất. `SSLEngine` có từ Java 5 và vẫn là API chuẩn cho TLS khi ứng dụng cần tự quản lý I/O non-blocking. Phiên bản TLS thực tế phụ thuộc JDK và provider đang chạy; cần dùng runtime hiện đại với các giao thức còn an toàn.

## 1. Vị trí của SSLEngine trong kết nối TLS

`SSLEngine` không mở socket, không tự đọc network và không tự gửi dữ liệu. Nó chỉ biến đổi dữ liệu giữa hai dạng:

- Plaintext application data.
- Encrypted TLS records.

Luồng gửi:

```text
Application bytes
      |
      v
  SSLEngine.wrap()
      |
      v
Encrypted TLS bytes
      |
      v
Socket / network write
```

Luồng nhận:

```text
Socket / network read
      |
      v
Encrypted TLS bytes
      |
      v
 SSLEngine.unwrap()
      |
      v
Application bytes
```

Ứng dụng chịu trách nhiệm:

- Tạo và cấu hình `SSLContext`, `SSLEngine`.
- Chọn client mode hoặc server mode trước khi handshake bắt đầu.
- Quản lý các buffer đầu vào/đầu ra.
- Chuyển trạng thái handshake theo kết quả engine.
- Đọc/ghi socket và xử lý partial read/write.
- Xử lý timeout, đóng kết nối và lỗi.

Nếu ứng dụng chỉ cần TLS socket thông thường và không cần tự quản lý event loop, `SSLSocket` hoặc HTTP client hiện đại thường đơn giản hơn. `SSLEngine` phù hợp với NIO framework, multiplexing hoặc kiến trúc cần tách TLS khỏi socket.

## 2. Hai nhóm trạng thái độc lập

Một lần gọi `wrap()` hoặc `unwrap()` trả về `SSLEngineResult`. Đối tượng này chứa:

| Thành phần | Ý nghĩa |
| --- | --- |
| `getStatus()` | Kết quả của thao tác vừa thực hiện |
| `getHandshakeStatus()` | Trạng thái handshake sau thao tác |
| `bytesConsumed()` | Số byte nguồn đã được engine tiêu thụ |
| `bytesProduced()` | Số byte đã được engine ghi vào buffer đích |

Ví dụ, một lần `unwrap()` có thể có:

- `Status.OK`: thao tác unwrap xử lý được dữ liệu.
- `HandshakeStatus.NEED_TASK`: sau thao tác đó, engine cần ứng dụng chạy delegated task.

Đây không phải mâu thuẫn. Một giá trị nói thao tác hiện tại đã xử lý được; giá trị kia nói engine cần làm gì tiếp theo.

Không chỉ kiểm tra `getStatus()` rồi bỏ qua handshake status. Event loop phải xử lý cả hai.

## 3. Các HandshakeStatus

Java 5 định nghĩa các trạng thái handshake cốt lõi sau:

| HandshakeStatus | Ý nghĩa | Hành động thường cần làm |
| --- | --- | --- |
| `NEED_WRAP` | Engine cần tạo TLS record gửi cho peer | Gọi `wrap()` và gửi các byte được tạo ra |
| `NEED_UNWRAP` | Engine cần nhận và xử lý TLS record từ peer | Đọc thêm network bytes nếu cần rồi gọi `unwrap()` |
| `NEED_TASK` | Engine có delegated task cần ứng dụng thực thi | Lấy task bằng `getDelegatedTask()` và chạy |
| `FINISHED` | Thao tác vừa thực hiện đã hoàn tất handshake | Đánh dấu handshake hoàn tất và chuyển sang xử lý application data |
| `NOT_HANDSHAKING` | Hiện engine không ở giữa handshake | Có thể xử lý application data nếu handshake đã hoàn tất |

Lưu ý quan trọng: `FINISHED` là trạng thái được trả về trong `SSLEngineResult` của lần `wrap()` hoặc `unwrap()` vừa hoàn tất handshake. `SSLEngine.getHandshakeStatus()` không trả `FINISHED`; sau khi handshake hoàn tất, phương thức này thường trả `NOT_HANDSHAKING`.

Một engine mới tạo cũng có thể trả `NOT_HANDSHAKING` trước khi handshake được khởi động. Vì vậy, không dùng riêng giá trị `NOT_HANDSHAKING` để kết luận kết nối đã xác thực và sẵn sàng. Ứng dụng nên tự theo dõi cờ handshake completion dựa trên kết quả `FINISHED` hoặc quy trình handshake được xác định rõ.

Các JDK mới có thể bổ sung trạng thái handshake ngoài tập Java 5, ví dụ `NEED_UNWRAP_AGAIN` trên runtime hỗ trợ trạng thái này. Khi gặp trạng thái đó, engine cần một lần unwrap tiếp theo với dữ liệu đã có trong buffer/engine, không nhất thiết phải chờ socket đọc thêm. Kiểm tra tài liệu runtime và xử lý trạng thái mới; không giả định enum hiện đại chỉ có đúng năm giá trị cũ.

## 4. Các Status của thao tác wrap/unwrap

`SSLEngineResult.Status` cho biết thao tác vừa gọi có xử lý được dữ liệu hay cần điều chỉnh buffer:

| Status | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| `OK` | Thao tác thành công theo trạng thái hiện tại | Kiểm tra bytesConsumed/bytesProduced và handshake status |
| `BUFFER_UNDERFLOW` | Buffer ciphertext đầu vào chưa đủ dữ liệu để unwrap một TLS record | Giữ dữ liệu còn lại, đọc thêm network bytes rồi thử lại |
| `BUFFER_OVERFLOW` | Buffer đích không đủ chỗ để ghi kết quả | Tăng dung lượng buffer đích rồi retry |
| `CLOSED` | Thao tác vừa thực hiện làm engine đóng, hoặc engine đã ở trạng thái đóng cho thao tác đó | Hoàn tất đóng TLS, gửi/nhận close_notify và kết thúc luồng phù hợp |

`Status` không cho biết bước handshake tiếp theo. Sau mỗi thao tác, luôn đọc cả `result.getHandshakeStatus()`.

## 5. Bắt đầu handshake

Trước khi handshake, ứng dụng phải cấu hình role và các tham số TLS:

```java
SSLContext context = SSLContext.getInstance("TLS");
context.init(keyManagers, trustManagers, secureRandom);

SSLEngine engine = context.createSSLEngine(
        "service.example.test", 443);
engine.setUseClientMode(true);

// Chọn protocol/cipher từ tập được runtime hỗ trợ và policy hiện hành.
engine.setEnabledProtocols(selectedProtocols);
engine.setEnabledCipherSuites(selectedCipherSuites);

engine.beginHandshake();
```

Các biến `keyManagers`, `trustManagers`, `secureRandom`, `selectedProtocols` và `selectedCipherSuites` được khởi tạo theo cấu hình ứng dụng. Hai mảng protocol/cipher phải là tập con của giá trị runtime hỗ trợ và policy bảo mật cho phép. Các method `setEnabledProtocols()` và `setEnabledCipherSuites()` phù hợp baseline Java 5; không dùng một danh sách TLS cũ chỉ vì nó có sẵn trên runtime. Client mode thường dùng khi kết nối tới máy chủ; server mode dùng khi nhận kết nối TLS.

`setUseClientMode()` phải được gọi trước khi handshake bắt đầu. Không đổi mode giữa một handshake đang diễn ra.

Có thể engine bắt đầu handshake khi ứng dụng gọi `beginHandshake()` một cách tường minh. Một số luồng sử dụng cũng có thể kích hoạt initial handshake khi gọi `wrap()` hoặc `unwrap()` lần đầu; với event loop rõ ràng, gọi `beginHandshake()` giúp xác định thời điểm bắt đầu và dễ theo dõi hơn.

## 6. NEED_WRAP: tạo dữ liệu TLS gửi đi

Khi handshake status là `NEED_WRAP`, engine cần tạo TLS record. Ở giai đoạn handshake, thường gọi wrap với buffer rỗng để engine tự tạo handshake message:

```java
ByteBuffer empty = ByteBuffer.allocate(0);
ByteBuffer networkOut = ByteBuffer.allocate(
        engine.getSession().getPacketBufferSize());

SSLEngineResult result = engine.wrap(empty, networkOut);

networkOut.flip();
int written = socketChannel.write(networkOut);
// Nếu còn byte, giữ networkOut trong outbound queue và chờ OP_WRITE.

if (result.getStatus() == SSLEngineResult.Status.BUFFER_OVERFLOW) {
    // Tăng networkOut rồi thực hiện lại thao tác phù hợp.
}
```

Ví dụ minh họa cách chuyển buffer sang chế độ đọc để gửi. Với non-blocking channel, `write()` có thể chỉ ghi một phần hoặc ghi 0 byte. Ứng dụng phải giữ phần còn lại trong outbound queue và tiếp tục khi channel sẵn sàng ghi; không được xóa hoặc tái sử dụng buffer trước khi gửi hết. Không lặp write trong một vòng while trên non-blocking channel khi write trả 0, vì có thể làm I/O thread quay bận.

Sau khi gửi các byte được tạo ra, đọc `result.getHandshakeStatus()` để quyết định bước tiếp theo. Có thể cần NEED_UNWRAP, NEED_TASK hoặc NEED_WRAP tiếp.

Trong ứng dụng thật, không tạo một buffer mới tùy tiện mỗi lần gọi. Dùng buffer pool hoặc buffer thuộc connection state, có chiến lược tăng dung lượng khi overflow.

## 7. NEED_UNWRAP: nhận TLS record từ peer

Khi status là `NEED_UNWRAP`, engine cần ciphertext từ mạng:

```java
ByteBuffer networkIn = ByteBuffer.allocate(
        engine.getSession().getPacketBufferSize());
ByteBuffer applicationOut = ByteBuffer.allocate(
        engine.getSession().getApplicationBufferSize());

// networkIn đang ở write mode sau khi socketChannel.read(networkIn).
networkIn.flip();
applicationOut.clear();
SSLEngineResult result = engine.unwrap(
        networkIn, applicationOut);
networkIn.compact();
applicationOut.flip();
```

Các thao tác buffer có ý nghĩa:

- Sau socket read, buffer ở write mode; `flip()` chuyển sang read mode để unwrap.
- `unwrap()` tiêu thụ phần ciphertext đã xử lý.
- `compact()` giữ lại byte chưa được tiêu thụ và đưa buffer về write mode để đọc nối tiếp.
- Application buffer chuyển sang read mode để handler xử lý plaintext đã tạo.

Nếu unwrap tạo application data, handler có thể đọc phần dữ liệu đó theo protocol của ứng dụng. Trong handshake, thông thường chưa xử lý application data cho tới khi handshake hoàn tất.

Nếu kết quả là `BUFFER_UNDERFLOW`, giữ lại ciphertext chưa tiêu thụ và đọc thêm. Không clear buffer vì thao tác đó sẽ xóa dữ liệu còn thiếu để ghép thành record hoàn chỉnh.

## 8. NEED_TASK: chạy delegated task

Một số bước TLS cần xử lý có thể tốn CPU hoặc thực hiện công việc như kiểm tra certificate. Engine giao những công việc này cho ứng dụng qua `getDelegatedTask()`:

```java
Runnable task;
while ((task = engine.getDelegatedTask()) != null) {
    task.run();
}

SSLEngineResult.HandshakeStatus status =
        engine.getHandshakeStatus();
```

Sau khi chạy hết task hiện có, kiểm tra lại handshake status. Engine có thể chuyển sang NEED_WRAP hoặc NEED_UNWRAP.

Trong event loop production:

- Không chạy delegated task nặng trên I/O thread nếu nó có thể chặn các connection khác.
- Có thể chuyển task sang executor và tạm dừng xử lý engine đó cho tới khi task hoàn tất.
- Không gọi wrap/unwrap đồng thời trên cùng engine khi delegated task đang chạy.
- Khi task xong, đánh thức connection state machine để đọc lại handshake status.

Không bỏ qua NEED_TASK. Nếu không chạy task, handshake có thể không tiến triển.

## 9. FINISHED và NOT_HANDSHAKING

`FINISHED` báo rằng lần wrap/unwrap vừa hoàn tất handshake. Ứng dụng nên:

1. Đánh dấu handshake của connection đã hoàn tất.
2. Kiểm tra thông tin session/certificate theo chính sách xác thực của ứng dụng.
3. Chuyển dữ liệu ứng dụng sang luồng wrap/unwrap bình thường.
4. Tiếp tục theo dõi các trạng thái TLS phát sinh sau handshake nếu protocol/runtime có hỗ trợ.

Sau khi hoàn tất, `engine.getHandshakeStatus()` thường trả `NOT_HANDSHAKING`. Nhưng engine mới tạo trước khi beginHandshake cũng có thể trả trạng thái này. Vì vậy cần lưu cờ riêng, chẳng hạn `handshakeComplete`, thay vì dùng một phép so sánh đơn lẻ:

```java
if (result.getHandshakeStatus()
        == SSLEngineResult.HandshakeStatus.FINISHED) {
    handshakeComplete = true;
}

if (handshakeComplete
        && engine.getHandshakeStatus()
            == SSLEngineResult.HandshakeStatus.NOT_HANDSHAKING) {
    // Có thể chuyển sang xử lý application data.
}
```

Với TLS hiện đại, một số hoạt động sau handshake như post-handshake authentication hoặc key update có thể tiếp tục tạo TLS records. Không nên giả định connection sau handshake sẽ không bao giờ quay lại xử lý handshake-related state.

## 10. BUFFER_UNDERFLOW: ciphertext chưa đủ

`BUFFER_UNDERFLOW` thường xảy ra khi buffer đầu vào có ít byte hơn mức engine cần để xử lý record kế tiếp. Đây thường là trạng thái chờ thêm dữ liệu, không nhất thiết là lỗi kết nối.

Quy trình:

1. Dùng `compact()` để giữ các byte chưa tiêu thụ.
2. Đọc thêm dữ liệu từ socket vào phần trống còn lại.
3. Nếu buffer hết chỗ mà vẫn underflow, tăng dung lượng theo packet buffer size của session.
4. Thử `unwrap()` lại khi có dữ liệu.

Không xóa phần ciphertext còn lại. Không lặp gọi unwrap liên tục khi chưa có byte mới, vì engine không thể tự tạo dữ liệu mạng còn thiếu.

Ví dụ:

```java
networkIn.compact();
int bytesRead = socketChannel.read(networkIn);

if (bytesRead == -1) {
    // Peer đã đóng transport; xử lý closeInbound/truncation.
} else if (bytesRead > 0) {
    networkIn.flip();
    SSLEngineResult result =
            engine.unwrap(networkIn, applicationOut);
    networkIn.compact();
}
```

Nếu socket là non-blocking, `read()` có thể trả 0. Khi đó chờ sự kiện readable, không coi 0 là EOF.

## 11. BUFFER_OVERFLOW: buffer đích không đủ

`BUFFER_OVERFLOW` xảy ra khi buffer đích không đủ dung lượng cho dữ liệu engine muốn tạo:

- Khi `wrap()`, buffer đích thường là network output buffer.
- Khi `unwrap()`, buffer đích thường là application output buffer.

Dung lượng khởi tạo có thể lấy từ session:

```java
int packetSize = engine.getSession().getPacketBufferSize();
int applicationSize =
        engine.getSession().getApplicationBufferSize();

ByteBuffer networkOut = ByteBuffer.allocate(packetSize);
ByteBuffer applicationOut =
        ByteBuffer.allocate(applicationSize);
```

Các giá trị này là gợi ý kích thước cho session hiện tại; ứng dụng vẫn cần xử lý trường hợp overflow. Khi tăng buffer:

- Giữ lại dữ liệu đã có nếu buffer đang chứa dữ liệu chưa gửi/chưa đọc.
- Tạo buffer mới đủ lớn, copy phần còn lại sang.
- Không bỏ dữ liệu đã được tạo hoặc ciphertext chưa tiêu thụ.
- Giới hạn dung lượng tối đa để tránh peer làm ứng dụng cấp phát bộ nhớ không giới hạn.

Sau khi có buffer đủ chỗ, lặp lại thao tác theo đúng position/limit hiện tại và kiểm tra kết quả mới.

## 12. CLOSED và đóng TLS có trật tự

`SSLEngineResult.Status.CLOSED` cho biết thao tác vừa thực hiện làm engine đóng, hoặc engine đã ở trạng thái đóng cho thao tác đó. Đóng TLS có trao đổi `close_notify`, khác với việc chỉ đóng socket TCP.

Đóng outbound:

```java
engine.closeOutbound();

while (!engine.isOutboundDone()) {
    networkOut.clear();
    SSLEngineResult result =
            engine.wrap(empty, networkOut);
    networkOut.flip();
    writeAllPending(networkOut);

    if (result.getStatus()
            == SSLEngineResult.Status.CLOSED) {
        break;
    }
}
```

Ứng dụng cần gửi hết byte close_notify được tạo ra trước khi đóng transport. Với non-blocking channel, giữ buffer lại cho đến khi ghi xong.

Khi nhận close_notify, `unwrap()` có thể trả CLOSED. Khi TCP EOF đến trước close_notify, việc gọi `closeInbound()` có thể ném `SSLException` để báo kết nối kết thúc không đúng quy trình TLS (truncation). Không bỏ qua lỗi này nếu ứng dụng cần bảo đảm dữ liệu nhận đã được kết thúc an toàn.

Các method `closeOutbound()`, `closeInbound()`, `isOutboundDone()` và `isInboundDone()` giúp theo dõi hai chiều đóng độc lập. Chỉ đóng socket sau khi chính sách ứng dụng đã xử lý xong dữ liệu TLS còn chờ.

## 13. Một vòng điều phối handshake

State machine ở mức khái niệm:

```text
beginHandshake()
      |
      v
getHandshakeStatus()
      |
      +-- NEED_WRAP ----> wrap -> flush network output --+
      |                                                  |
      +-- NEED_UNWRAP --> read -> unwrap ----------------+
      |                   |                              |
      |                   +-- UNDERFLOW: read more       |
      |                   +-- OVERFLOW: grow destination |
      |                                                  |
      +-- NEED_TASK -----> run delegated task -----------+
      |
      +-- FINISHED (in result) -> mark handshake complete
      |
      +-- NOT_HANDSHAKING -> application data (if complete)
```

Trong triển khai thực tế, event loop không nên là vòng lặp blocking duy nhất. Với NIO, mỗi connection giữ state và buffer riêng; khi socket readable/writable, event loop tiếp tục đúng bước đang chờ. Khi task chạy trên executor xong, connection được đánh thức để tiếp tục.

Pseudo-code tổng quát:

```java
void driveHandshake(Connection connection) throws Exception {
    SSLEngine engine = connection.engine;

    while (!connection.handshakeComplete) {
        SSLEngineResult.HandshakeStatus hs =
                engine.getHandshakeStatus();

        if (hs == SSLEngineResult.HandshakeStatus.NEED_TASK) {
            runDelegatedTasks(engine);
            continue;
        }

        if (hs == SSLEngineResult.HandshakeStatus.NEED_WRAP) {
            SSLEngineResult result = doHandshakeWrap(connection);
            if (result.getStatus()
                    == SSLEngineResult.Status.BUFFER_OVERFLOW) {
                growNetworkOutput(connection);
                continue;
            }
            if (result.getStatus()
                    == SSLEngineResult.Status.CLOSED) {
                throw new SSLException("Engine closed during handshake");
            }
            if (result.getHandshakeStatus()
                    == SSLEngineResult.HandshakeStatus.FINISHED) {
                connection.handshakeComplete = true;
            }
            continue;
        }

        if (hs == SSLEngineResult.HandshakeStatus.NEED_UNWRAP) {
            SSLEngineResult result = doHandshakeUnwrap(connection);
            if (result.getStatus()
                    == SSLEngineResult.Status.BUFFER_UNDERFLOW) {
                connection.waitForNetworkRead = true;
                return;
            }
            if (result.getStatus()
                    == SSLEngineResult.Status.BUFFER_OVERFLOW) {
                growApplicationOutput(connection);
                continue;
            }
            if (result.getStatus()
                    == SSLEngineResult.Status.CLOSED) {
                throw new SSLException("Peer closed during handshake");
            }
            if (result.getHandshakeStatus()
                    == SSLEngineResult.HandshakeStatus.FINISHED) {
                connection.handshakeComplete = true;
            }
            continue;
        }

        if (hs == SSLEngineResult.HandshakeStatus.NOT_HANDSHAKING) {
            return;
        }

        throw new SSLException("Unsupported handshake state: " + hs);
    }
}
```

Đây là pseudo-code minh họa state transitions của các trạng thái Java 5, không phải một implementation NIO hoàn chỉnh: các hàm `doHandshakeWrap`, `doHandshakeUnwrap`, flush và grow buffer phải giữ đúng position/limit, xử lý partial I/O, timeout, cancellation và trạng thái chờ của connection. Trên runtime có `NEED_UNWRAP_AGAIN`, cần bổ sung nhánh gọi unwrap lại trên dữ liệu sẵn có. Trong thực tế, `NEED_WRAP` có thể cần chờ socket writable; `NEED_UNWRAP` có thể cần chờ socket readable. Không block toàn bộ event loop để chờ một connection.

## 14. Client mode, server mode và xác thực peer

`SSLEngine` phải được cấu hình role:

| Mode | Hành vi |
| --- | --- |
| Client mode | Khởi tạo handshake phía client, thường xác thực chứng thư server theo trust configuration |
| Server mode | Chờ client handshake; có thể yêu cầu client certificate nếu policy quy định |

Ví dụ:

```java
SSLEngine clientEngine =
        sslContext.createSSLEngine("api.example.test", 443);
clientEngine.setUseClientMode(true);

SSLEngine serverEngine = sslContext.createSSLEngine();
serverEngine.setUseClientMode(false);
```

Tên host truyền vào `createSSLEngine(host, port)` cung cấp thông tin peer cho provider. Ứng dụng vẫn phải cấu hình xác thực hostname theo API/runtime phù hợp và bảo đảm trust manager không chấp nhận certificate tùy tiện. Việc handshake kết thúc không đồng nghĩa ứng dụng đã xác thực đúng danh tính service nếu policy xác thực chưa được áp dụng.

Không cài trust manager chấp nhận mọi certificate trong production. Cũng không tự tắt kiểm tra hostname chỉ để handshake chạy qua.

## 15. Phiên bản TLS và tính tương thích runtime

`SSLEngine` có từ Java 5, nhưng điều đó không có nghĩa Java 5 runtime hỗ trợ các phiên bản TLS hiện đại. TLS 1.2 và TLS 1.3 được hỗ trợ tùy JDK/provider; TLS 1.3 có trong các JDK hiện đại hơn.

Khi triển khai hiện nay:

- Dùng JDK còn được hỗ trợ và provider bảo mật được cập nhật.
- Chỉ bật protocol/cipher suite phù hợp policy bảo mật hiện hành.
- Tránh SSLv3, TLS 1.0 và TLS 1.1 đã lỗi thời.
- Không tự đặt danh sách cipher suite cố định từ tài liệu cũ; lấy cấu hình từ policy hiện hành và kiểm thử tương thích peer.
- Xử lý post-handshake message nếu runtime/protocol sử dụng.

Ví dụ cấu hình protocol cần chọn từ danh sách được runtime hỗ trợ và policy của tổ chức. Không giả định mọi tên protocol có mặt trên mọi JDK:

```java
String[] supportedProtocols = engine.getSupportedProtocols();
String[] selectedProtocols =
        chooseAllowedProtocols(supportedProtocols);
engine.setEnabledProtocols(selectedProtocols);

String[] supportedCipherSuites = engine.getSupportedCipherSuites();
String[] selectedCipherSuites =
        chooseAllowedCipherSuites(supportedCipherSuites);
engine.setEnabledCipherSuites(selectedCipherSuites);
```

`chooseAllowedProtocols()` và `chooseAllowedCipherSuites()` là hàm policy của ứng dụng; mỗi hàm chỉ được trả về giá trị nằm trong danh sách runtime hỗ trợ và được tổ chức cho phép. Không đưa protocol/cipher cũ vào chỉ để tương thích một peer không còn được hỗ trợ.

## 16. Buffer lifecycle và tính đồng thời

Một connection thường cần ít nhất:

| Buffer | Hướng dữ liệu | Vai trò |
| --- | --- | --- |
| networkIn | Socket → engine | Ciphertext nhận được, có thể chứa record chưa đủ |
| networkOut | Engine → socket | Ciphertext đang chờ gửi |
| applicationIn | Engine → application | Plaintext vừa unwrap |
| applicationOut | Application → engine | Plaintext chờ wrap |

Các buffer phải được quản lý theo position/limit rõ ràng. Sau read dùng flip trước khi unwrap; sau unwrap dùng compact để giữ phần chưa tiêu thụ. Sau wrap dùng flip để gửi ciphertext; sau khi gửi hết mới clear hoặc tái sử dụng.

Không gọi nhiều thao tác đồng thời trên cùng `SSLEngine`. Một connection nên có một luồng điều phối tuần tự cho wrap/unwrap/handshake state; delegated tasks được chuyển đi xử lý nhưng phải đồng bộ việc quay lại state machine sau khi hoàn tất.

Giới hạn số byte chờ gửi, số byte chưa unwrap, kích thước buffer tối đa và số connection đồng thời. Một peer có thể gửi record lớn hoặc không hoàn tất handshake để giữ tài nguyên; cần timeout và quota phù hợp.

## 17. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nhầm Status với HandshakeStatus | Chỉ xử lý kết quả wrap/unwrap mà bỏ bước handshake tiếp theo | Đọc cả hai trường của SSLEngineResult |
| Chờ FINISHED từ getHandshakeStatus() | State machine chờ vô hạn | FINISHED xuất hiện trong result; sau đó getHandshakeStatus thường là NOT_HANDSHAKING |
| Coi NOT_HANDSHAKING luôn là handshake đã xong | Engine mới tạo cũng có thể ở trạng thái này | Theo dõi cờ handshakeComplete riêng |
| Bỏ qua NEED_TASK | Handshake không tiến triển | Lấy và chạy mọi delegated task |
| Gọi wrap khi cần NEED_UNWRAP | Gửi sai bước hoặc state machine quay vòng | Làm theo HandshakeStatus hiện tại |
| Clear networkIn khi underflow | Mất ciphertext chưa đủ để tạo record | Compact và đọc thêm |
| Không tăng buffer khi overflow | Lặp lại cùng lỗi hoặc mất dữ liệu | Tăng destination buffer, giữ phần còn lại rồi retry |
| Giả định write luôn gửi hết | Ciphertext bị bỏ lại trong buffer | Xử lý partial write và giữ outbound queue |
| Chạy task nặng trên I/O thread | Chặn các connection khác | Dùng executor và resume đúng connection |
| Dùng một SSLEngine cho nhiều thread | Race condition và trạng thái TLS hỏng | Điều phối tuần tự theo connection |
| Đóng TCP mà không gửi close_notify | Peer có thể thấy kết thúc TLS bất thường | Gọi closeOutbound, wrap và flush close_notify |
| Bỏ qua SSLException từ closeInbound | Che giấu truncation hoặc peer đóng bất thường | Áp dụng policy lỗi kết thúc TLS |
| Tin handshake hoàn tất đồng nghĩa hostname hợp lệ | Có thể chấp nhận nhầm peer | Kiểm tra certificate chain và hostname theo policy |
| Chạy Java 5 runtime cho TLS production hiện nay | Thiếu protocol/cipher hiện đại và cập nhật bảo mật | Dùng JDK/provider còn được hỗ trợ |

## 18. Bài tập thực hành

### Bài 1 — Phân biệt hai nhóm trạng thái

Một lần unwrap trả `Status.OK` và `HandshakeStatus.NEED_TASK`. Có phải thao tác unwrap thất bại không?

**Đáp án:** không. Thao tác đã xử lý được theo Status.OK; engine yêu cầu ứng dụng chạy delegated task tiếp theo.

### Bài 2 — FINISHED xuất hiện ở đâu?

Ứng dụng gọi `engine.getHandshakeStatus()` liên tục nhưng không bao giờ thấy FINISHED. Vì sao?

**Đáp án:** FINISHED chỉ được trả trong SSLEngineResult của thao tác vừa hoàn tất handshake; getHandshakeStatus() sau đó trả NOT_HANDSHAKING.

### Bài 3 — NEED_WRAP

Khi handshake status là NEED_WRAP, ứng dụng cần làm gì với buffer đích?

**Đáp án:** gọi wrap để tạo TLS bytes, flip buffer và gửi hết dữ liệu; xử lý partial write nếu channel non-blocking.

### Bài 4 — BUFFER_UNDERFLOW

Unwrap trả BUFFER_UNDERFLOW. Có nên clear networkIn rồi đọc lại không?

**Đáp án:** không. Compact để giữ byte chưa tiêu thụ, đọc thêm dữ liệu rồi unwrap lại.

### Bài 5 — BUFFER_OVERFLOW

Unwrap trả BUFFER_OVERFLOW. Buffer nào cần được tăng?

**Đáp án:** application output buffer, vì đó là buffer đích của unwrap; giữ nguyên dữ liệu nguồn và retry sau khi tăng dung lượng.

### Bài 6 — NEED_TASK

Vì sao không nên gọi wrap/unwrap đồng thời khi delegated task đang chạy?

**Đáp án:** task là một phần của tiến trình handshake; tiếp tục thao tác engine trước khi task hoàn tất có thể làm sai thứ tự state transition.

### Bài 7 — Đóng kết nối

Khi chủ động đóng TLS outbound, cần gọi API nào và làm gì với byte được tạo?

**Đáp án:** gọi closeOutbound(), tiếp tục wrap để tạo close_notify và flush hết byte trước khi đóng transport.

### Bài 8 — NOT_HANDSHAKING

Một SSLEngine mới tạo trả NOT_HANDSHAKING. Có thể gửi application data ngay không?

**Đáp án:** không thể kết luận chỉ từ trạng thái đó. Engine có thể chưa bắt đầu handshake; theo dõi handshakeComplete riêng.

## Ghi nhớ

- SSLEngine tách TLS record processing khỏi socket I/O; ứng dụng tự quản lý network buffers, partial read/write và event loop.
- SSLEngineResult.Status mô tả thao tác; HandshakeStatus mô tả bước handshake tiếp theo.
- NEED_WRAP tạo TLS bytes để gửi; NEED_UNWRAP cần ciphertext từ peer; NEED_TASK yêu cầu chạy delegated task.
- FINISHED chỉ xuất hiện trong SSLEngineResult khi thao tác vừa hoàn tất handshake; getHandshakeStatus() sau đó thường trả NOT_HANDSHAKING.
- NOT_HANDSHAKING cũng có thể xuất hiện trước beginHandshake; theo dõi cờ handshake completion riêng.
- BUFFER_UNDERFLOW yêu cầu giữ dữ liệu và đọc thêm; BUFFER_OVERFLOW yêu cầu tăng buffer đích và retry.
- CLOSED cần xử lý đóng inbound/outbound và close_notify theo đúng chiều.
- Không chạy nhiều thao tác đồng thời trên cùng SSLEngine; delegated task phải hoàn tất trước khi tiếp tục state machine.
- Certificate chain và hostname phải được xác thực theo policy; handshake xong chưa tự chứng minh peer đúng danh tính.
- SSLEngine có từ Java 5 nhưng protocol TLS an toàn phụ thuộc JDK/provider hiện đại; tránh SSLv3, TLS 1.0 và TLS 1.1.

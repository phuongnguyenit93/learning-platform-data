# SSLEngineResult.HandshakeStatus.FINISHED và hoàn tất bắt tay

## 1. FINISHED đánh dấu thời điểm nào?

`SSLEngine` là API TLS cấp thấp trong Java, cho phép ứng dụng tự điều phối việc đọc và ghi dữ liệu mã hóa qua `wrap()` và `unwrap()`. API này hữu ích trong server hoặc client dùng non-blocking I/O, selector và socket channel.

Trong quá trình bắt tay TLS, engine trao đổi các thông điệp điều khiển để thương lượng phiên, xác thực peer và thiết lập khóa. Khi một lời gọi `wrap()` hoặc `unwrap()` làm cho handshake hoàn tất, `SSLEngineResult.getHandshakeStatus()` của kết quả đó có thể là `FINISHED`.

`FINISHED` là tín hiệu chuyển trạng thái: handshake vừa hoàn tất do thao tác I/O này. Ứng dụng có thể chuyển connection sang giai đoạn trao đổi application data sau khi đã xử lý hết dữ liệu đầu ra còn pending và các điều kiện xác thực cần thiết.

Một điểm rất quan trọng: `FINISHED` chỉ xuất hiện trên `SSLEngineResult` trả về từ `wrap()` hoặc `unwrap()`. `SSLEngine.getHandshakeStatus()` không trả về `FINISHED`; sau khi handshake hoàn tất, method này thường trả `NOT_HANDSHAKING`.

Bài học tập trung vào cách nhận biết tín hiệu hoàn tất, điều phối handshake trong vòng lặp non-blocking, xử lý delegated task và buffer, rồi chuyển an toàn sang trao đổi dữ liệu ứng dụng. `SSLEngine` được giới thiệu từ Java 5 và vẫn là API chuẩn trong các JDK hiện đại, nơi ứng dụng nên cấu hình TLS 1.2/1.3 và chính sách chứng thư phù hợp.

## 2. Phân biệt HandshakeStatus và Status

`SSLEngineResult` chứa hai trạng thái độc lập:

| Trạng thái | Enum | Trả lời câu hỏi |
| --- | --- | --- |
| Kết quả thao tác I/O | `SSLEngineResult.Status` | wrap/unwrap xử lý dữ liệu như thế nào? |
| Tiến trình handshake | `SSLEngineResult.HandshakeStatus` | Sau thao tác này, handshake cần làm gì tiếp theo? |

Các giá trị của `SSLEngineResult.Status`:

- `OK`: thao tác hoàn tất theo điều kiện hiện tại.
- `BUFFER_UNDERFLOW`: dữ liệu đầu vào chưa đủ để xử lý một TLS record.
- `BUFFER_OVERFLOW`: buffer đích không còn đủ chỗ.
- `CLOSED`: engine đã đóng hướng xử lý tương ứng.

Các giá trị handshake status cơ bản:

- `NEED_WRAP`: cần gọi `wrap()` để tạo dữ liệu TLS gửi cho peer.
- `NEED_UNWRAP`: cần nhận thêm dữ liệu TLS và gọi `unwrap()`.
- `NEED_TASK`: cần chạy delegated task do engine cung cấp.
- `FINISHED`: thao tác wrap/unwrap vừa làm handshake hoàn tất.
- `NOT_HANDSHAKING`: hiện không có handshake đang diễn ra.

Không nhầm `Status.OK` với `HandshakeStatus.FINISHED`. Một thao tác có thể trả `OK` nhưng handshake vẫn cần thêm bước. Tương tự, `CLOSED` mô tả tình trạng đóng, không phải tín hiệu handshake thành công.

## 3. FINISHED chỉ xuất hiện trên kết quả wrap/unwrap

Đoạn mã sau minh họa cách quan sát tín hiệu:

~~~java
SSLEngineResult result = engine.unwrap(
        encryptedInput, applicationOutput);

if (result.getHandshakeStatus()
        == SSLEngineResult.HandshakeStatus.FINISHED) {
    System.out.println("TLS handshake completed");
}
~~~

Nếu gọi tiếp:

~~~java
SSLEngineResult.HandshakeStatus current =
        engine.getHandshakeStatus();
~~~

thì sau khi handshake vừa hoàn tất, giá trị thường là `NOT_HANDSHAKING`. Không viết logic chờ `engine.getHandshakeStatus() == FINISHED` vì điều kiện đó sẽ không xảy ra theo hợp đồng API.

Hãy kiểm tra `getHandshakeStatus()` trên mọi kết quả `wrap()` và `unwrap()` trong lúc handshake có thể hoàn tất. Không chỉ kiểm tra sau `unwrap()`: tùy thứ tự thông điệp và provider, thao tác làm handshake hoàn tất có thể là `wrap()` hoặc `unwrap()`.

## 4. Bắt đầu handshake

Ứng dụng có thể chủ động gọi `beginHandshake()` sau khi đã cấu hình mode và SSL parameters:

~~~java
SSLEngine engine = sslContext.createSSLEngine(
        "service.example.test", 443);

engine.setUseClientMode(true);
engine.beginHandshake();

SSLEngineResult.HandshakeStatus status =
        engine.getHandshakeStatus();
~~~

Client/server mode và các cấu hình cần thiết phải được đặt trước khi handshake bắt đầu. Với server, engine thường được cấu hình server mode và có thể bật yêu cầu client certificate tùy chính sách.

`beginHandshake()` khởi động handshake tường minh. Một số luồng sử dụng engine có thể kích hoạt handshake ngầm qua thao tác I/O đầu tiên, nhưng chủ động bắt đầu giúp state machine dễ điều phối và kiểm thử hơn.

Sau `beginHandshake()`, không giả định status luôn là một giá trị cố định. Engine có thể yêu cầu wrap, unwrap hoặc delegated task tùy vai trò client/server, phiên TLS và provider.

## 5. Vòng đời handshake ở mức tổng quát

Handshake là một chuỗi trao đổi hai chiều, không phải một lời gọi duy nhất:

1. Ứng dụng bắt đầu handshake hoặc engine tự khởi động khi I/O bắt đầu.
2. Engine yêu cầu `NEED_WRAP` để tạo thông điệp TLS cần gửi.
3. Ứng dụng gửi toàn bộ byte đã tạo, kể cả khi channel chỉ ghi được một phần.
4. Engine yêu cầu `NEED_UNWRAP` để nhận và xử lý dữ liệu từ peer.
5. Engine có thể yêu cầu `NEED_TASK` để chạy công việc xác thực hoặc xử lý phụ trợ.
6. Các bước wrap, unwrap và task tiếp tục cho đến khi một kết quả báo `FINISHED`.
7. Ứng dụng ghi nhận handshake hoàn tất, kiểm tra session/chính sách peer và chuyển sang application data.

Một sơ đồ rút gọn:

~~~mermaid
flowchart TD
    A[beginHandshake] --> B{HandshakeStatus}
    B -->|NEED_WRAP| C[wrap tạo TLS bytes]
    C --> D[Gửi hết bytes còn pending]
    D --> F
    B -->|NEED_UNWRAP| E[Nhận bytes và unwrap]
    E --> F{Result.HandshakeStatus}
    F -->|FINISHED| H[Handshake hoàn tất]
    F -->|Khác| B
    B -->|NEED_TASK| G[Chạy delegated tasks]
    G --> B
    B -->|NOT_HANDSHAKING| I[Không có handshake đang chạy]
    H --> J[Kiểm tra session và chính sách peer]
    J --> K[Application data]
~~~

Sơ đồ mô tả ý tưởng. Vòng lặp thực tế còn phải xử lý buffer overflow/underflow, channel partial I/O, đóng kết nối và lỗi TLS.

## 6. NEED_WRAP: tạo dữ liệu TLS để gửi

Khi `getHandshakeStatus()` trả `NEED_WRAP`, ứng dụng gọi `wrap()`. Trong giai đoạn handshake, source application buffer thường là buffer rỗng vì engine đang tạo thông điệp TLS điều khiển:

~~~java
ByteBuffer emptyApplicationData = ByteBuffer.allocate(0);
ByteBuffer networkOutput = ByteBuffer.allocate(
        engine.getSession().getPacketBufferSize());

SSLEngineResult result = engine.wrap(
        emptyApplicationData, networkOutput);
~~~

`wrap()` đọc dữ liệu từ source buffer và ghi dữ liệu TLS đã mã hóa vào destination buffer. Sau khi gọi, buffer đầu ra ở write mode; cần `flip()` trước khi gửi qua channel.

~~~java
networkOutput.flip();

while (networkOutput.hasRemaining()) {
    int written = socketChannel.write(networkOutput);

    if (written == 0) {
        // Giữ networkOutput ở read mode và chờ channel sẵn sàng ghi.
        break;
    }
}

if (!networkOutput.hasRemaining()) {
    networkOutput.clear();
}
~~~

Đây là minh họa xử lý partial write. Với non-blocking channel, nếu còn byte chưa gửi thì phải giữ nguyên buffer ở read mode và đăng ký chờ sự kiện writable; không xóa buffer hoặc gọi wrap mới ghi đè lên dữ liệu TLS còn pending.

Sau mỗi lần wrap, kiểm tra cả `result.getStatus()` lẫn `result.getHandshakeStatus()`. Nếu handshake status của kết quả là `FINISHED`, ghi nhận handshake đã hoàn tất ngay cả khi tín hiệu xuất hiện trên thao tác wrap.

## 7. NEED_UNWRAP: nhận và giải mã dữ liệu TLS

Khi engine yêu cầu `NEED_UNWRAP`, ứng dụng cần có byte TLS từ peer và gọi `unwrap()`:

~~~java
networkInput.flip();

SSLEngineResult result = engine.unwrap(
        networkInput, applicationInput);

networkInput.compact();
~~~

Trước khi gọi `unwrap()`, network input phải ở read mode. Sau khi xử lý, `compact()` giữ lại các byte chưa được tiêu thụ và chuyển buffer về write mode để tiếp tục đọc dữ liệu mới.

Nếu `Status.BUFFER_UNDERFLOW`, dữ liệu hiện có chưa đủ để xử lý record. Giữ lại phần byte chưa tiêu thụ, đọc thêm từ channel rồi thử lại. Nếu buffer đã hết chỗ, tăng kích thước dựa trên session packet buffer size và bảo toàn byte đang có.

Nếu `Status.BUFFER_OVERFLOW`, destination application buffer không đủ chỗ cho plaintext được tạo ra. Tăng dung lượng buffer đích, giữ nội dung đang có nếu cần, rồi tiếp tục xử lý theo kết quả engine.

Khi `unwrap()` trả về `FINISHED` trong handshake status, handshake vừa hoàn tất do lần unwrap đó. Không bỏ qua tín hiệu này chỉ vì thao tác còn có dữ liệu plaintext hoặc trạng thái I/O khác cần xử lý.

## 8. NEED_TASK: chạy delegated task

Engine có thể trả `NEED_TASK` khi cần ứng dụng thực hiện công việc phụ trợ. Dùng `getDelegatedTask()` để lấy từng task:

~~~java
Runnable task;

while ((task = engine.getDelegatedTask()) != null) {
    task.run();
}
~~~

Các task có thể thực hiện công việc như kiểm tra chứng thư hoặc xử lý phụ thuộc provider. Phải chạy các task engine giao trước khi tiếp tục handshake theo status mới.

Ví dụ chạy inline phù hợp chương trình nhỏ hoặc demo. Trong server non-blocking, không nên chạy công việc có thể tốn thời gian trên selector thread vì sẽ chặn xử lý các connection khác. Có thể chuyển task sang executor, đánh dấu engine đang chờ và chỉ tiếp tục điều phối engine sau khi các task đã hoàn tất.

Không tự ý chạy các delegated task song song nếu không có bảo đảm thứ tự từ thiết kế/provider. Cách đơn giản và dễ dự đoán là thực thi theo thứ tự lấy ra, rồi đọc lại `engine.getHandshakeStatus()`.

## 9. Nhận biết FINISHED sau mọi thao tác engine

Một helper nhỏ giúp tập trung logic phát hiện:

~~~java
private boolean handshakeComplete;

private void processResult(
        SSLEngine engine,
        SSLEngineResult result) {

    if (result.getHandshakeStatus()
            == SSLEngineResult.HandshakeStatus.FINISHED) {

        handshakeComplete = true;

        SSLSession session = engine.getSession();
        System.out.println("Protocol: " + session.getProtocol());
        System.out.println("Cipher suite: " + session.getCipherSuite());
    }
}
~~~

Gọi helper sau mỗi lần `wrap()` hoặc `unwrap()`. Không gọi nó chỉ ở một nhánh vì handshake có thể hoàn tất ở thao tác còn lại.

Nếu ứng dụng chủ động khởi tạo một handshake mới theo khả năng của protocol/provider, phải reset cờ theo dõi trước khi bắt đầu chu kỳ đó. Với thiết kế ứng dụng hiện đại, thường ưu tiên tạo connection TLS mới thay vì dựa vào renegotiation để thay đổi danh tính hoặc chính sách.

Cờ boolean chỉ là ví dụ tối giản. Trong server thực tế, trạng thái handshake nên nằm trong state object riêng của từng connection và chỉ được cập nhật bởi thread đang sở hữu engine đó.

## 10. FINISHED không đồng nghĩa với mọi việc của connection đã xong

`FINISHED` xác nhận handshake hiện tại vừa hoàn tất. Nó không tự khẳng định:

- Ứng dụng đã xác thực danh tính ở tầng nghiệp vụ.
- Người dùng được phép gọi mọi API.
- Dữ liệu application đã được gửi hoặc nhận.
- Tất cả byte đầu ra đang nằm trong network buffer đã được ghi hết.
- Connection sẽ không bao giờ có thêm TLS control message.
- Ứng dụng đã xử lý xong mọi lỗi hoặc sự kiện đóng.

Sau FINISHED, cần hoàn tất việc gửi TLS bytes còn pending, kiểm tra các điều kiện bảo mật của ứng dụng, rồi mới chuyển trạng thái connection sang application-ready.

TLS xác thực peer dựa trên cấu hình TrustManager và chính sách chứng thư. Với client kết nối HTTPS, xác minh hostname cũng phải được bật đúng cách; không suy ra hostname đã được xác minh chỉ từ việc handshake thành công. Trên JDK hiện đại, cấu hình endpoint identification algorithm phù hợp, chẳng hạn `HTTPS`, qua SSLParameters trước khi handshake.

## 11. Đọc session sau khi handshake hoàn tất

Sau khi nhận FINISHED, `engine.getSession()` cung cấp session đã thương lượng:

~~~java
SSLSession session = engine.getSession();

String protocol = session.getProtocol();
String cipherSuite = session.getCipherSuite();

System.out.println("TLS protocol: " + protocol);
System.out.println("Cipher suite: " + cipherSuite);
~~~

Các thông tin này hữu ích cho log chẩn đoán có kiểm soát và metric vận hành. Không ghi dữ liệu nhạy cảm như khóa, secret hoặc toàn bộ chứng thư/định danh cá nhân vào log không cần thiết.

Nếu cần đọc peer certificates, API có thể ném `SSLPeerUnverifiedException` khi peer chưa được xác thực theo cấu hình phiên. Hãy xử lý trường hợp đó thay vì giả định mọi kết nối đều có client certificate.

Việc kiểm tra session nên theo chính sách ứng dụng: protocol được phép, cipher suite được phép, danh tính peer và các yêu cầu xác thực bổ sung. Không hardcode một cipher suite cũ chỉ vì nó xuất hiện trong ví dụ.

## 12. Xác thực chứng thư, hostname và quyền ứng dụng là các bước riêng

Handshake thành công cho biết TLS engine đã hoàn thành giao thức theo cấu hình hiện tại. Chất lượng xác thực phụ thuộc TrustManager, KeyManager, SSLParameters và cách ứng dụng tạo engine.

Với kết nối client:

- Dùng trust store và TrustManager có nguồn tin cậy được quản lý.
- Bật xác minh hostname theo mục đích giao thức, đặc biệt với HTTPS.
- Không tắt kiểm tra chứng thư để "sửa nhanh" lỗi handshake.
- Không coi địa chỉ IP/hostname truyền vào `createSSLEngine()` tự động là đã được xác minh nếu endpoint identification chưa cấu hình.

Với server yêu cầu xác thực client, cấu hình need-client-auth hoặc want-client-auth trước khi handshake theo chính sách. Sau handshake, tầng ứng dụng vẫn phải ánh xạ principal/chứng thư đã xác thực sang quyền truy cập. TLS authentication không thay thế authorization.

`SSLParameters.setEndpointIdentificationAlgorithm()` có trên JDK từ Java 7; khi biên soạn source tương thích Java 5, không gọi trực tiếp method này. Trên JDK hiện đại, hãy cấu hình nó trước khi bắt đầu handshake.

## 13. Phân biệt FINISHED với NOT_HANDSHAKING

Hai trạng thái có liên quan nhưng mang ý nghĩa khác:

| Giá trị | Nguồn | Ý nghĩa |
| --- | --- | --- |
| `FINISHED` | `SSLEngineResult.getHandshakeStatus()` | Lời gọi wrap/unwrap vừa hoàn tất handshake |
| `NOT_HANDSHAKING` | `SSLEngine.getHandshakeStatus()` hoặc result | Hiện không có handshake đang diễn ra |

`NOT_HANDSHAKING` cũng có thể xuất hiện trước khi handshake được khởi động. Vì vậy, chỉ nhìn vào trạng thái này không đủ để biết handshake đã từng thành công.

Ứng dụng nên theo dõi event FINISHED để biết chuyển trạng thái lần đầu. Khi cần phân biệt "chưa bắt đầu" với "đã hoàn tất", lưu trạng thái connection riêng, chẳng hạn `NEW`, `HANDSHAKING`, `APPLICATION_READY`, `CLOSING`, `CLOSED`.

Không dùng một biến duy nhất `getHandshakeStatus() == NOT_HANDSHAKING` để cho phép gửi dữ liệu nhạy cảm nếu ứng dụng chưa từng xác nhận FINISHED và chưa kiểm tra chính sách peer.

## 14. Buffer size và xử lý overflow/underflow

`SSLSession` cung cấp kích thước buffer gợi ý:

- `getPacketBufferSize()` cho buffer chứa TLS record được mã hóa.
- `getApplicationBufferSize()` cho buffer chứa plaintext sau unwrap.

Các kích thước này là gợi ý cho kích thước tối thiểu phù hợp với session hiện tại; ứng dụng vẫn phải xử lý kết quả overflow/underflow vì record, provider hoặc trạng thái giao thức có thể yêu cầu điều chỉnh.

Mẫu xử lý:

- Khi wrap trả BUFFER_OVERFLOW, tăng network output buffer, giữ dữ liệu cần thiết và thử lại.
- Khi unwrap trả BUFFER_UNDERFLOW, compact network input, đọc thêm byte rồi thử lại.
- Khi unwrap trả BUFFER_OVERFLOW, tăng application output buffer mà không làm mất plaintext đã tạo.
- Không giả định một lần read tương ứng đúng một TLS record.
- Không giả định một lần write gửi hết dữ liệu wrap tạo ra.

FINISHED là trạng thái handshake độc lập với các tình huống buffer này. Dù thao tác trả FINISHED, ứng dụng vẫn phải quản lý byte đầu ra còn lại đúng cách.

## 15. Partial I/O trong non-blocking channel

`SocketChannel.write()` có thể chỉ ghi một phần buffer hoặc trả 0. `SocketChannel.read()` có thể trả 0 khi hiện chưa có dữ liệu. Điều này bình thường trong non-blocking I/O.

Khi wrap tạo ra TLS bytes:

1. Flip network output buffer.
2. Ghi cho đến khi buffer hết hoặc channel không ghi thêm được.
3. Nếu còn byte, giữ buffer ở read mode và chờ OP_WRITE.
4. Chỉ clear/compact sau khi dữ liệu pending đã được gửi hết theo đúng quy tắc buffer.
5. Sau đó mới tiếp tục wrap nếu state machine yêu cầu.

Khi nhận TLS bytes:

1. Đọc vào network input buffer ở write mode.
2. Flip trước khi unwrap.
3. Unwrap và kiểm tra bytes consumed/produced.
4. Compact để giữ byte chưa tiêu thụ.
5. Nếu underflow, chờ thêm dữ liệu; nếu overflow, tăng buffer đích.

Không bỏ dữ liệu TLS chưa gửi khi nhận FINISHED. Handshake có thể hoàn tất về mặt giao thức trong khi một số byte do wrap tạo ra vẫn đang chờ channel ghi.

## 16. Chuyển từ handshake sang application data

Sau khi nhận FINISHED và hoàn tất các kiểm tra chính sách, engine có thể xử lý application data bằng cùng hai thao tác:

- Gửi plaintext qua `wrap()`, lấy TLS ciphertext từ network output.
- Nhận TLS ciphertext qua `unwrap()`, lấy plaintext từ application output.

Ví dụ gửi dữ liệu ứng dụng sau khi handshake hoàn tất:

~~~java
if (!handshakeComplete) {
    throw new IllegalStateException(
            "TLS handshake is not complete");
}

ByteBuffer applicationData = ByteBuffer.wrap(
        new byte[] { 80, 73, 78, 71 });

SSLEngineResult result = engine.wrap(
        applicationData, networkOutput);
~~~

Đây chỉ là phần lõi của thao tác wrap; vẫn phải xử lý status, handshake status, buffer và partial channel write như các phần trước.

Không gửi plaintext trực tiếp qua socket channel sau khi dùng SSLEngine. Mọi application data phải đi qua wrap/unwrap để được mã hóa/giải mã theo session TLS.

## 17. TLS 1.3 và thông điệp sau handshake

Trong JDK hiện đại, TLS 1.3 có một số thông điệp điều khiển có thể xuất hiện sau handshake ban đầu, ví dụ KeyUpdate hoặc post-handshake authentication trong các cấu hình hỗ trợ. Vì vậy, FINISHED đánh dấu hoàn tất handshake đang được xử lý; nó không có nghĩa engine sẽ không cần xử lý TLS control traffic trong suốt vòng đời connection.

JDK 9 bổ sung `SSLEngineResult.HandshakeStatus.NEED_UNWRAP_AGAIN`. Trạng thái này yêu cầu gọi unwrap tiếp mà không cần đợi thêm dữ liệu mạng, vì engine còn dữ liệu nội bộ cần xử lý. Đây là trạng thái bổ sung sau Java 5; code tương thích Java 5 không thể tham chiếu enum constant này, nhưng state machine chạy trên JDK hiện đại phải xử lý nó nếu provider trả về.

Khi cần hỗ trợ nhiều JDK, tách logic tương thích phiên bản hoặc dùng thư viện/protocol adapter phù hợp. Không coi `NOT_HANDSHAKING` sau FINISHED là lý do bỏ qua mọi thao tác TLS trong tương lai.

## 18. Đóng kết nối khác với handshake hoàn tất

`FINISHED` không phải trạng thái đóng. TLS connection thường được đóng có trật tự bằng `closeOutbound()` để yêu cầu gửi close_notify:

~~~java
engine.closeOutbound();

ByteBuffer empty = ByteBuffer.allocate(0);
SSLEngineResult closeResult = engine.wrap(
        empty, networkOutput);

// Flip và gửi hết networkOutput theo quy tắc partial write.
// Nếu cần tạo thêm close data, gọi wrap tiếp sau khi buffer đã được drain.
~~~

Khi nhận dữ liệu đóng từ peer, `unwrap()` có thể trả `SSLEngineResult.Status.CLOSED`. Ứng dụng cần hoàn tất xử lý inbound/outbound theo chính sách và đóng channel khi thích hợp.

Nếu peer đóng TCP đột ngột mà không gửi TLS close_notify, `closeInbound()` có thể báo `SSLException` tùy trạng thái. Không coi việc TCP socket đóng là bằng chứng rằng TLS shutdown đã hoàn tất an toàn.

Handshake hoàn tất, application data kết thúc và TLS close_notify là ba mốc khác nhau trong vòng đời connection.

## 19. Xử lý lỗi handshake

Handshake có thể thất bại do chứng thư không được tin cậy, protocol/cipher không tương thích, lỗi record, peer đóng kết nối hoặc delegated task thất bại.

Các nguyên tắc xử lý:

- Bắt `SSLException` quanh beginHandshake, wrap và unwrap.
- Không tiếp tục gửi application data sau lỗi handshake.
- Ghi nhận loại lỗi và trạng thái connection mà không log secret.
- Đóng connection theo cách phù hợp; không tái sử dụng engine đã lỗi như thể handshake vẫn hợp lệ.
- Không tắt xác minh chứng thư hoặc hạ protocol để bỏ qua lỗi.
- Phân biệt lỗi cấu hình trust/hostname với lỗi mạng và lỗi giao thức.

`SSLEngineResult.Status.CLOSED` không có nghĩa handshake thành công. Nếu engine đóng trước khi FINISHED, connection chưa đạt trạng thái application-ready.

## 20. Một state object đơn giản theo dõi handshake

Trong ứng dụng có nhiều connection, mỗi engine cần state riêng:

~~~java
public final class TlsConnectionState {
    private final SSLEngine engine;
    private boolean handshakeComplete;
    private boolean closing;

    public TlsConnectionState(SSLEngine engine) {
        this.engine = engine;
        this.handshakeComplete = false;
        this.closing = false;
    }

    public void begin() throws SSLException {
        handshakeComplete = false;
        engine.beginHandshake();
    }

    public void onEngineResult(SSLEngineResult result) {
        if (result.getHandshakeStatus()
                == SSLEngineResult.HandshakeStatus.FINISHED) {
            handshakeComplete = true;
        }

        if (result.getStatus() == SSLEngineResult.Status.CLOSED) {
            closing = true;
        }
    }

    public boolean isHandshakeComplete() {
        return handshakeComplete;
    }

    public boolean isClosing() {
        return closing;
    }
}
~~~

State object này chỉ minh họa việc ghi nhận event. Một implementation đầy đủ còn cần network buffers, delegated task scheduling, trạng thái channel read/write, lỗi, timeout và chính sách đóng kết nối.

Đặt state object theo từng connection giúp tránh một cờ handshake static dùng chung cho nhiều engine. Chỉ thread sở hữu connection nên cập nhật state hoặc phải đồng bộ hóa rõ ràng.

## 21. Thread safety và quyền sở hữu SSLEngine

`SSLEngine` không được thiết kế để nhiều thread gọi wrap/unwrap và thay đổi trạng thái đồng thời mà không đồng bộ hóa. Mẫu phổ biến là một event loop sở hữu engine và các buffer của connection.

Nếu delegated task chạy trên executor:

- Tạm dừng thao tác wrap/unwrap trên engine trong khi task đang chạy.
- Chờ task hoàn tất rồi tiếp tục đọc handshake status.
- Không để selector thread và worker thread cùng thao tác engine.
- Truyền kết quả hoàn tất về event loop để cập nhật state.
- Không chia sẻ mutable ByteBuffer giữa các thread nếu chưa có ownership/lock rõ ràng.

Không chạy đồng thời hai lần unwrap trên cùng engine. Không để một thread clear network buffer trong khi thread khác đang write. Tách delegated task và I/O event loop bằng hàng đợi hoặc callback hoàn tất có kiểm soát.

## 22. Timeout và tiến trình handshake bị treo

Handshake có thể không tiến triển nếu peer ngừng gửi dữ liệu, channel không được đăng ký đúng sự kiện hoặc delegated task không hoàn tất.

Ứng dụng production nên có:

- Handshake timeout theo connection.
- Giới hạn kích thước dữ liệu đầu vào và số lần retry.
- Theo dõi thời gian chờ delegated task.
- Giới hạn số connection đang handshake đồng thời.
- Backpressure khi network output còn pending.
- Metrics cho handshake success/failure và thời gian hoàn tất.
- Cleanup buffer, task và channel khi timeout.

Timeout không thay thế kiểm tra status. Khi hết thời gian, đánh dấu connection thất bại, hủy/đóng tài nguyên theo lifecycle và không chuyển nó sang application-ready.

## 23. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chờ `engine.getHandshakeStatus() == FINISHED` | Không bao giờ nhận được event theo cách đó | Kiểm tra `result.getHandshakeStatus()` |
| Nhầm `Status.OK` với handshake thành công | Chuyển sang application data quá sớm | Kiểm tra HandshakeStatus riêng |
| Chỉ kiểm tra FINISHED sau unwrap | Bỏ lỡ handshake hoàn tất trong wrap | Kiểm tra mọi kết quả wrap/unwrap |
| Coi NOT_HANDSHAKING là đã từng hoàn tất | Cho phép xử lý trước handshake | Theo dõi event FINISHED riêng |
| Gửi application data trước khi xác nhận FINISHED | Dữ liệu chạy sai giai đoạn | Chỉ chuyển application-ready sau handshake |
| Xóa network output khi channel ghi một phần | Mất TLS bytes | Giữ buffer pending đến khi gửi hết |
| Gọi unwrap khi input buffer ở write mode | Đọc sai vùng dữ liệu | Flip trước unwrap, compact sau |
| Bỏ qua BUFFER_UNDERFLOW | Mất byte record chưa đủ | Giữ byte và đọc thêm |
| Bỏ qua BUFFER_OVERFLOW | Mất dữ liệu hoặc lặp vô hạn | Tăng buffer đích rồi tiếp tục |
| Bỏ qua delegated task | Handshake không tiến triển | Chạy task và đọc lại status |
| Chạy task chậm trên selector thread | Chặn các connection khác | Offload và resume có kiểm soát |
| Nghĩ FINISHED xác thực hostname | Có thể chấp nhận sai peer | Bật endpoint identification phù hợp |
| Nghĩ FINISHED là TLS connection đã đóng | Sai vòng đời connection | Dùng close_notify và xử lý CLOSED riêng |
| Dùng chung SSLEngine giữa nhiều thread | Race condition và lỗi protocol | Một owner/event loop cho mỗi engine |
| Không xử lý trạng thái TLS hiện đại | Bỏ sót NEED_UNWRAP_AGAIN | Xử lý status bổ sung trên JDK hiện đại |

## 24. Bài tập thực hành

Một client dùng `SSLEngine` ở non-blocking mode để kết nối server TLS. Sau một số lần wrap/unwrap, engine trả `SSLEngineResult.Status.OK`, nhưng `getHandshakeStatus()` của result vẫn là `NEED_UNWRAP`. Ở lần unwrap tiếp theo, result báo `FINISHED`.

**Câu hỏi:**

1. Vì sao result đầu tiên có Status.OK nhưng handshake chưa hoàn tất?
2. FINISHED được lấy từ method nào?
3. Vì sao không chờ `engine.getHandshakeStatus()` trả FINISHED?
4. Có phải FINISHED chỉ xuất hiện sau unwrap không?
5. Cần làm gì khi engine trả NEED_WRAP?
6. Cần làm gì khi engine trả NEED_UNWRAP?
7. Khi nào cần chạy delegated task?
8. Vì sao phải giữ network output khi SocketChannel.write() ghi một phần?
9. BUFFER_UNDERFLOW và BUFFER_OVERFLOW khác nhau thế nào?
10. Sau FINISHED, nên kiểm tra thông tin session nào?
11. Vì sao handshake thành công chưa đủ để cho phép người dùng gọi mọi chức năng?
12. TLS close_notify khác FINISHED ở điểm nào?
13. Vì sao không chia sẻ một SSLEngine cho nhiều thread?
14. JDK 9 bổ sung NEED_UNWRAP_AGAIN có ý nghĩa gì?

### Đáp án định hướng

1. Status mô tả thao tác I/O; handshake status cho biết engine còn cần trao đổi thông điệp.
2. `SSLEngineResult.getHandshakeStatus()`.
3. `SSLEngine.getHandshakeStatus()` không trả FINISHED; sau handshake nó trả NOT_HANDSHAKING.
4. Không. FINISHED có thể xuất hiện từ kết quả wrap hoặc unwrap.
5. Gọi wrap, flip buffer và gửi hết byte TLS, giữ phần chưa ghi.
6. Đọc thêm dữ liệu vào network buffer, flip và gọi unwrap.
7. Khi handshake status là NEED_TASK; chạy các Runnable engine cung cấp.
8. Nếu clear buffer, dữ liệu TLS chưa gửi sẽ bị mất.
9. Underflow là input chưa đủ; overflow là destination buffer chưa đủ chỗ.
10. Protocol, cipher suite và thông tin peer theo chính sách xác thực.
11. Authorization tầng ứng dụng là quyết định riêng; TLS chỉ thiết lập kênh và xác thực theo cấu hình.
12. FINISHED là handshake hoàn tất; close_notify là thông điệp đóng TLS có trật tự.
13. Engine và buffer có trạng thái mutable, không thread-safe cho thao tác đồng thời tùy ý.
14. Engine cần unwrap thêm dữ liệu nội bộ mà không chờ thêm byte mạng.

## 25. Checklist xác nhận handshake hoàn tất

Trước khi cho connection chuyển sang application-ready, xác nhận:

1. **Start:** client/server mode và SSL parameters đã được cấu hình trước handshake?
2. **Progress:** state machine xử lý NEED_WRAP, NEED_UNWRAP và NEED_TASK?
3. **Event:** mọi kết quả wrap/unwrap đều được kiểm tra HandshakeStatus?
4. **FINISHED:** cờ hoàn tất chỉ được đặt khi result báo FINISHED?
5. **Current status:** không dùng engine.getHandshakeStatus() để chờ FINISHED?
6. **Buffers:** network input/output được flip, compact và giữ partial bytes đúng cách?
7. **Overflow/underflow:** buffer được tăng hoặc nhận thêm dữ liệu khi cần?
8. **Delegated tasks:** task được chạy xong trước khi tiếp tục engine?
9. **Session:** protocol và cipher suite đáp ứng chính sách?
10. **Peer identity:** trust và hostname verification được cấu hình đúng?
11. **Application gate:** chưa gửi/nhận application data trước khi handshake thành công?
12. **TLS lifecycle:** phân biệt FINISHED, CLOSED và close_notify?
13. **Concurrency:** mỗi engine có owner rõ ràng và buffer không bị truy cập đồng thời?
14. **Modern status:** JDK hiện đại có xử lý NEED_UNWRAP_AGAIN nếu provider trả về?
15. **Timeout:** handshake có timeout, cleanup và metrics?
16. **Tests:** có test hoàn tất qua wrap, hoàn tất qua unwrap, task, partial I/O và handshake failure?

`SSLEngineResult.HandshakeStatus.FINISHED` là event cho biết thao tác wrap hoặc unwrap vừa hoàn tất handshake TLS. Hãy kiểm tra giá trị này trên mọi kết quả engine, lưu trạng thái hoàn tất riêng cho connection và chỉ chuyển sang application data sau khi đã gửi hết TLS bytes pending cùng các bước xác thực cần thiết. `NOT_HANDSHAKING`, `Status.OK` và `CLOSED` có ý nghĩa riêng; phân biệt đúng các trạng thái này giúp state machine non-blocking hoạt động ổn định trong Java hiện đại.


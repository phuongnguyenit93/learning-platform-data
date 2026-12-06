# Đóng chiều gửi, chiều nhận và kết thúc phiên

`SSLEngine` quản lý TLS trên hai chiều dữ liệu độc lập. Khi ứng dụng muốn kết thúc phiên, nó phải đóng chiều gửi bằng `closeOutbound()` và phát TLS `close_notify`; chiều nhận chỉ được xem là kết thúc sạch khi đã nhận alert đóng tương ứng từ peer. Đóng socket TCP ngay sau khi gọi `closeOutbound()` có thể làm mất alert chưa được ghi hết hoặc khiến ứng dụng không nhận được dữ liệu cuối cùng của peer.

Với chính sách đóng hai chiều đầy đủ, ứng dụng hoàn tất dữ liệu cần gửi, phát hết `close_notify` của mình, nhận alert đóng của peer và xử lý hết các byte TLS đang nằm trong buffer/transport. Có trường hợp bên khởi tạo đóng không cần chờ alert đáp lại; quyết định này phụ thuộc giao thức ứng dụng và chính sách chấp nhận truncation. TCP EOF xuất hiện trước `close_notify` không tự chứng minh phiên đã đóng sạch.

Bài thuộc chương **SSLEngine** của module `JAVA_VERSION_JAVA5`. Module hệ thống hóa các nền tảng Java 5 còn thiết thực trong Java hiện đại; `SSLEngine` là API JSSE non-blocking được đưa vào từ Java 5. Nội dung tập trung vào vòng đời hai chiều, đóng TLS có trật tự, quản lý buffer và kiểm thử kết thúc phiên.

## 1. TLS có hai chiều đóng độc lập

Một kết nối TLS hai chiều có thể đóng chiều gửi trước trong khi chiều nhận vẫn hoạt động. Trong TLS 1.3, khi nhận `close_notify`, chiều gửi của peer đã kết thúc nhưng chiều gửi cục bộ vẫn là trạng thái độc lập; quy tắc phản hồi cụ thể khác với TLS 1.2. Vì vậy, trạng thái đóng không phải một cờ duy nhất:

| Chiều | API chính | Ý nghĩa |
| --- | --- | --- |
| Gửi (outbound) | `closeOutbound()` | Ứng dụng không gửi thêm TLS application data; engine cần phát `close_notify` |
| Nhận (inbound) | `closeInbound()` | Ứng dụng báo không còn nhận TLS data; nếu cần xác minh đóng sạch mà chưa nhận `close_notify`, engine báo lỗi |
| Trạng thái gửi | `isOutboundDone()` | Engine không còn dữ liệu outbound để tạo |
| Trạng thái nhận | `isInboundDone()` | Engine không còn dữ liệu inbound để xử lý |

Hai chiều có thể hoàn tất ở hai thời điểm khác nhau. Một phía gửi `close_notify` không tự động chứng minh phía kia đã gửi alert đóng của nó.

## 2. `close_notify` là gì?

TLS dùng alert `close_notify` để báo rằng sender sẽ không gửi thêm dữ liệu ứng dụng trên chiều TLS đó. Alert này là một bản ghi TLS được tạo và bảo vệ bởi engine, không phải một byte EOF của TCP.

Quy trình đóng sạch thông thường:

1. Ứng dụng ngừng tạo dữ liệu ứng dụng mới.
2. Gọi `engine.closeOutbound()`.
3. Tiếp tục gọi `wrap()` để engine tạo bản ghi `close_notify`.
4. Gửi hết ciphertext đã tạo qua socket.
5. Tiếp tục đọc và `unwrap()` dữ liệu từ peer.
6. Khi nhận `close_notify`, `unwrap()` báo trạng thái `CLOSED`.
7. Nếu chiều gửi của mình chưa đóng, gửi alert đóng đáp lại.
8. Chỉ đóng transport khi giao thức ứng dụng đã hoàn tất và dữ liệu TLS pending đã được xử lý.

`close_notify` bảo vệ việc kết thúc TLS khỏi bị nhầm với việc mất kết nối đột ngột. Nó không thay thế acknowledgment của giao thức ứng dụng cho một giao dịch nghiệp vụ.

## 3. Sơ đồ vòng đời đóng hai chiều

```text
Ứng dụng A                                      Ứng dụng B
    |                                                |
    |-- application data --------------------------->|
    |                                                |
    | closeOutbound()                                |
    | wrap() -> TLS close_notify                     |
    |-- ciphertext(close_notify) ------------------->|
    |                                                | unwrap()
    |                                                | nhận CLOSED
    |                                                | closeOutbound()
    |<---------------- TLS close_notify ciphertext --|
    | unwrap()                                       |
    | nhận CLOSED                                    |
    |                                                |
    | flush hết dữ liệu TLS pending                  |
    |<-------------- đóng transport ---------------->|
```

Hai phía có thể khởi tạo đóng gần như đồng thời. Khi đó mỗi phía vẫn phải xử lý alert nhận được và bảo đảm alert gửi đi đã được ghi hết.

## 4. Gọi `closeOutbound()` để bắt đầu đóng chiều gửi

`closeOutbound()` thông báo cho engine rằng ứng dụng không còn dữ liệu TLS application data để gửi. Method có tính idempotent: gọi nhiều lần không khởi tạo nhiều lần đóng:

```java
engine.closeOutbound();
```

Lệnh này khởi tạo quá trình đóng outbound; nó không tự ghi byte ra socket. Ứng dụng vẫn phải gọi `wrap()` để lấy TLS record chứa `close_notify`, rồi chuyển các byte được tạo sang transport.

Sau khi gọi `closeOutbound()`, không tiếp tục gửi application data mới qua engine. Các lần `wrap()` tiếp theo phục vụ việc hoàn tất dữ liệu điều khiển cần thiết cho quá trình đóng.

## 5. `wrap()` phát alert đóng

`SSLEngine` chỉ tạo dữ liệu outbound khi ứng dụng gọi `wrap()`. Khi outbound đã được đóng, gọi `wrap()` với source rỗng để engine phát dữ liệu điều khiển còn lại:

```java
engine.closeOutbound();

ByteBuffer empty = ByteBuffer.allocate(0);
ByteBuffer networkOut = ByteBuffer.allocate(
    engine.getSession().getPacketBufferSize()
);

while (!engine.isOutboundDone()) {
    networkOut.clear();
    SSLEngineResult result = engine.wrap(empty.duplicate(), networkOut);

    if (result.getStatus() == SSLEngineResult.Status.BUFFER_OVERFLOW) {
        networkOut = enlarge(networkOut);
        continue;
    }

    networkOut.flip();
    enqueueForSocketWrite(networkOut);
    runDelegatedTasksIfNeeded(engine, result.getHandshakeStatus());

    if (result.getStatus() == SSLEngineResult.Status.CLOSED) {
        break;
    }
    if (result.bytesConsumed() == 0 && result.bytesProduced() == 0
            && result.getHandshakeStatus()
                == SSLEngineResult.HandshakeStatus.NEED_UNWRAP) {
        return; // Chờ dữ liệu peer trong event loop, không lặp bận.
    }
}
```

`enlarge()` và `enqueueForSocketWrite()` là helper của tầng transport: helper đầu tăng dung lượng buffer mà vẫn giữ dữ liệu cần thiết; helper sau sao chép các byte còn lại trong buffer đã flip vào hàng đợi ghi socket. Đây là skeleton cho event loop, không phải một chương trình hoàn chỉnh có thể chạy độc lập. Nhánh `NEED_UNWRAP` trả quyền điều khiển về event loop để chờ dữ liệu peer thay vì lặp không tiến triển.

Không được bỏ `networkOut` sau `wrap()`. Nếu byte `close_notify` chưa được ghi hết mà ứng dụng đóng socket, peer có thể chỉ thấy TCP EOF và coi phiên bị cắt đột ngột.

## 6. Phân biệt `isOutboundDone()` với việc đã ghi hết socket

`isOutboundDone()` phản ánh trạng thái của `SSLEngine`: engine không còn dữ liệu outbound để tạo. Nó không chứng minh rằng mọi byte đã tạo đã được socket ghi tới peer.

Ví dụ với non-blocking `SocketChannel`, một lần `write()` có thể ghi một phần hoặc không ghi byte nào vì socket chưa sẵn sàng. Phần còn lại phải được giữ trong write queue và gửi tiếp khi channel writable.

Do đó, cần theo dõi riêng:

- Engine đã hoàn tất tạo `close_notify` hay chưa.
- Buffer ciphertext còn byte pending hay không.
- Transport đã ghi hết các byte TLS cần gửi hay chưa.

Chỉ khi cả engine và hàng đợi transport đã hoàn tất mới có thể coi chiều gửi đã được flush khỏi ứng dụng.

## 7. Nhận `close_notify` qua `unwrap()`

Peer gửi `close_notify` như một TLS record. Ứng dụng nhận byte từ socket, đưa vào network input buffer và gọi `unwrap()`:

```java
networkIn.flip();
SSLEngineResult result = engine.unwrap(networkIn, applicationIn);
networkIn.compact();

if (result.getStatus() == SSLEngineResult.Status.CLOSED) {
    // Peer đã đóng chiều gửi TLS.
    // Không chờ thêm application data từ peer.
}
```

Khi `unwrap()` trả `CLOSED`, engine đã nhận thông báo đóng inbound hợp lệ. Dừng xử lý application data mới từ peer. Nếu chiều outbound của mình chưa đóng, ứng dụng thường cần gọi `closeOutbound()` để gửi alert đáp lại trước khi kết thúc transport.

Không nhầm `CLOSED` với `BUFFER_UNDERFLOW`: underflow nghĩa là buffer hiện tại chưa đủ một TLS record để xử lý và cần thêm byte từ socket.

## 8. `closeInbound()` và ý nghĩa của EOF

`closeInbound()` báo cho engine rằng ứng dụng sẽ không nhận thêm dữ liệu TLS nào. Nếu engine chưa nhận `close_notify` từ peer, method ném `SSLException` để báo rằng chiều nhận kết thúc không sạch:

```java
try {
    engine.closeInbound();
} catch (SSLException e) {
    // Peer/transport kết thúc mà không có close_notify hợp lệ.
    // Ghi nhận truncation hoặc kết nối bị cắt theo chính sách ứng dụng.
}
```

Không gọi `closeInbound()` như một bước dọn dẹp vô điều kiện rồi bỏ qua exception. Nếu peer chưa gửi `close_notify`, lỗi này có thể cho biết dữ liệu ứng dụng đã bị cắt sau một phần thông điệp.

Khi `unwrap()` đã nhận alert và trả `CLOSED`, inbound đã được engine đánh dấu hoàn tất; không cần gọi `closeInbound()` để giả lập việc nhận alert. Method này cũng idempotent nếu inbound đã đóng.

## 9. TCP EOF không đồng nghĩa TLS `close_notify`

TCP EOF chỉ cho biết transport không còn byte để đọc. Nó không chứng minh peer đã kết thúc TLS đúng giao thức. Trước khi xử lý EOF, phải tiêu thụ mọi byte còn trong network input buffer và gọi `unwrap()` để xử lý record đầy đủ cuối cùng. Sau đó:

1. Kiểm tra `engine.isInboundDone()`.
2. Nếu inbound đã hoàn tất sau khi nhận `close_notify`, đây là kết thúc chiều nhận hợp lệ.
3. Nếu inbound chưa hoàn tất và chính sách yêu cầu xác minh peer close alert, gọi `closeInbound()` để engine xác nhận thiếu alert. Nếu ứng dụng đã khởi tạo đóng và đặc tả/giao thức cho phép không chờ alert đáp lại, áp dụng chính sách đó một cách tường minh.
4. Xử lý `SSLException` như lỗi đóng không sạch/truncation.
5. Không coi dữ liệu ứng dụng nhận được trước EOF là đầy đủ nếu giao thức chưa xác nhận framing hoặc tính toàn vẹn ở tầng ứng dụng.

Oracle JSSE ghi nhận rằng bên đã chủ động gọi `closeOutbound()` có thể, trong một số trường hợp theo đặc tả TLS, không cần chờ alert đóng tương ứng từ peer. Nếu ứng dụng chọn chính sách đó, cần ghi rõ đây là đóng một chiều theo giao thức và không báo cáo nó như bằng chứng đã nhận close alert từ peer. Nếu ứng dụng yêu cầu xác minh peer đóng sạch, hãy gọi `closeInbound()` sau khi xử lý hết byte đã nhận và coi `SSLException` là tín hiệu lỗi/truncation.

## 10. Đóng một chiều và tiếp tục chiều còn lại

TLS cho phép một chiều kết thúc trước chiều kia. Sau khi A gửi `close_notify`, B biết A sẽ không gửi thêm dữ liệu trên chiều gửi đó. Với TLS 1.3, chiều gửi của B vẫn độc lập và B có thể tiếp tục gửi nếu giao thức ứng dụng cho phép; dữ liệu nhận được sau alert đóng từ A phải bị bỏ qua. Với TLS 1.2, quy tắc đóng yêu cầu bên nhận phản hồi `close_notify` và đóng kết nối ngay, loại bỏ các ghi đang chờ.

Điều này hữu ích với giao thức request/response hoặc giao thức có thông điệp kết thúc một chiều. Tuy nhiên, ứng dụng phải phân biệt:

- TLS outbound đã đóng.
- TLS inbound đã đóng.
- Giao thức ứng dụng đã hoàn thành.
- TCP transport đã đóng.

Không dùng `isOutboundDone()` làm điều kiện duy nhất để giải phóng toàn bộ kết nối hai chiều.

## 11. Bảng trạng thái thường gặp

| `isOutboundDone()` | `isInboundDone()` | Diễn giải |
| --- | --- | --- |
| `false` | `false` | Hai chiều TLS còn hoạt động |
| `true` | `false` | Đã đóng chiều gửi; vẫn có thể nhận từ peer |
| `false` | `true` | Peer đã đóng chiều gửi; ứng dụng vẫn có thể gửi |
| `true` | `true` | Hai chiều TLS đã hoàn tất; kiểm tra thêm write queue trước khi đóng transport |

Đây là trạng thái của engine, không phải trạng thái nghiệp vụ. Ứng dụng còn phải tính đến dữ liệu application buffer chưa tiêu thụ, ciphertext chưa ghi và công việc nền đang chạy.

## 12. Các trạng thái `SSLEngineResult.Status`

Mỗi lần `wrap()` hoặc `unwrap()` trả về `SSLEngineResult`, cần xử lý status:

| Status | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| `OK` | Thao tác đã tiến triển hoặc hoàn tất hợp lệ | Kiểm tra số byte tiêu thụ/tạo và handshake status |
| `BUFFER_OVERFLOW` | Destination buffer không đủ chỗ | Tăng dung lượng destination và thử lại |
| `BUFFER_UNDERFLOW` | Source chưa đủ byte cho record tiếp theo (thường gặp ở `unwrap()`) | Đọc thêm dữ liệu vào network input buffer |
| `CLOSED` | Engine đã đóng chiều liên quan trong thao tác | Dừng application data ở chiều đó và hoàn tất alert/transport |

Không được xử lý mọi status như `OK`. Đặc biệt, bỏ qua `CLOSED` có thể khiến ứng dụng tiếp tục chờ dữ liệu không bao giờ hợp lệ.

## 13. Handshake status và delegated tasks khi đóng

`SSLEngineResult.getHandshakeStatus()` mô tả công việc TLS tiếp theo:

- `NEED_WRAP`: cần gọi `wrap()` để tạo TLS record điều khiển.
- `NEED_UNWRAP`: cần nhận thêm byte và gọi `unwrap()`.
- `NEED_TASK`: chạy các delegated task do engine cung cấp.
- `FINISHED`: handshake vừa hoàn tất trong thao tác hiện tại.
- `NOT_HANDSHAKING`: hiện không có bước handshake đang chờ.

Trong quá trình shutdown, xử lý handshake status theo state machine của event loop. Nếu engine yêu cầu delegated task, lấy task bằng `getDelegatedTask()` và chạy theo mô hình executor của ứng dụng. Không bỏ qua task rồi chờ `NEED_WRAP`/`NEED_UNWRAP` tự biến mất.

## 14. Đọc và ghi non-blocking

Với `SocketChannel` non-blocking, `read()` và `write()` có thể tiến triển một phần. Event loop phải duy trì buffer giữa các lần callback:

```text
Socket readable
   -> đọc byte vào networkIn
   -> flip networkIn
   -> engine.unwrap(...)
   -> compact networkIn
   -> xử lý applicationIn

Engine cần gửi record
   -> engine.wrap(...)
   -> flip networkOut
   -> đưa vào write queue

Socket writable
   -> ghi phần networkOut còn lại
   -> giữ buffer nếu write chưa hết
   -> chỉ bỏ buffer khi đã ghi hết
```

Khi bắt đầu đóng outbound, `close_notify` cũng đi qua cùng write queue. Không tạo một đường ghi riêng có thể đảo thứ tự alert với application data đã được wrap trước đó.

## 15. Không đóng socket trước khi flush alert

Một lỗi phổ biến:

```java
engine.closeOutbound();
channel.close(); // Sai: có thể làm mất close_notify chưa được ghi.
```

`closeOutbound()` chỉ thay đổi trạng thái engine. Alert cần được tạo bằng `wrap()` và ciphertext cần được ghi hết. Đóng channel ngay sau lời gọi này có thể biến một lần đóng dự kiến là graceful thành một lần kết thúc transport đột ngột.

## 16. Không gửi application data sau khi bắt đầu đóng outbound

Sau khi gọi `closeOutbound()`, không xếp thêm application data vào chiều gửi. Nếu ứng dụng vẫn cần gửi một thông điệp cuối, hãy gửi và wrap thông điệp đó trước khi khởi tạo shutdown.

Một thứ tự hợp lý:

1. Hoàn tất thông điệp cuối theo giao thức ứng dụng.
2. Wrap và xếp toàn bộ ciphertext của thông điệp vào write queue.
3. Gọi `closeOutbound()`.
4. Wrap `close_notify`.
5. Ghi write queue theo đúng thứ tự.

Thứ tự này giữ cho dữ liệu ứng dụng cuối cùng xuất hiện trước alert đóng trên cùng chiều TLS.

## 17. Peer gửi `close_notify` trước

Khi peer đóng chiều gửi trước, ứng dụng nhận `CLOSED` từ `unwrap()`. Sau đó:

- Không mong đợi thêm application data mới từ peer; bỏ qua dữ liệu đến sau alert đóng.
- Hoàn tất xử lý dữ liệu đã giải mã và còn trong application buffer.
- Theo phiên bản TLS và giao thức ứng dụng, quyết định khi nào đóng outbound; khi kết thúc chiều gửi cục bộ, gọi `closeOutbound()` để gửi alert của mình.
- Flush toàn bộ ciphertext pending.
- Đóng transport khi không còn dữ liệu hoặc công việc cần xử lý.

Không tiếp tục chờ một request mới trên chiều inbound đã đóng. Nếu ứng dụng cần kết nối mới, tạo kết nối TLS mới theo lifecycle riêng.

## 18. Ứng dụng chủ động đóng trước

Khi ứng dụng quyết định kết thúc:

1. Ngừng nhận thêm công việc ứng dụng cho connection.
2. Hoàn tất hoặc hủy có kiểm soát các response đang xử lý.
3. Gọi `closeOutbound()`.
4. Tiếp tục drive `wrap()` và flush alert.
5. Vẫn đọc socket để nhận dữ liệu cuối và `close_notify` của peer.
6. Khi inbound đóng hoặc hết thời gian chờ, áp dụng chính sách kết thúc.

Không block event loop để chờ peer nếu kiến trúc dùng một thread quản lý nhiều connection. Thay vào đó, lưu trạng thái shutdown và tiếp tục xử lý sự kiện readable/writable.

## 19. Timeout cho graceful shutdown

Peer có thể không gửi `close_notify`, bị treo hoặc mất kết nối. Ứng dụng nên có thời hạn chờ đóng:

- Bắt đầu timer khi gửi local `close_notify`.
- Tiếp tục đọc và xử lý TLS record trong thời gian chờ.
- Nếu nhận peer alert, đánh dấu inbound hoàn tất.
- Nếu hết thời gian mà inbound chưa đóng, ghi nhận shutdown timeout/truncation theo chính sách.
- Dọn transport và tài nguyên còn lại.

Timeout không biến một lần đóng thiếu alert thành graceful shutdown. Nó chỉ giới hạn thời gian giữ tài nguyên và giúp hệ thống phục hồi.

## 20. TLS 1.3 và việc đóng chiều gửi

TLS 1.3 dùng `close_notify` để báo rằng sender sẽ không gửi thêm thông điệp trên chiều gửi của mình. Alert này không tự đóng chiều gửi cục bộ của bên nhận; hai chiều là độc lập. Bên nhận có thể tiếp tục gửi theo giao thức ứng dụng, nhưng phải bỏ qua dữ liệu nhận được sau alert đóng từ peer và tự gửi `close_notify` trước khi đóng chiều gửi của mình.

TLS 1.2 có quy tắc khác: bên nhận `close_notify` phải phản hồi bằng `close_notify` của mình và đóng kết nối ngay, loại bỏ các ghi đang chờ. Vì vậy, không áp dụng hành vi đóng của TLS 1.2 cho TLS 1.3 hoặc ngược lại. Xác định phiên bản TLS thực tế đã thương lượng trước khi chọn chính sách shutdown.

Không nhầm `close_notify` với các alert warning khác hoặc với TCP FIN. Ứng dụng nên để `SSLEngine` tạo và xử lý alert thay vì tự đóng gói TLS record hay tự ghi byte alert vào socket.

## 21. Bảo toàn dữ liệu ứng dụng cuối cùng

TLS shutdown chỉ cho biết chiều gửi không còn dữ liệu TLS application data. Nó không tự xác nhận rằng thao tác nghiệp vụ cuối đã được xử lý thành công ở peer.

Nếu gửi một giao dịch, lệnh hoặc bản ghi cuối cùng, hãy dùng acknowledgment của giao thức ứng dụng trước khi đóng TLS khi nghiệp vụ yêu cầu xác nhận. Ví dụ:

- Gửi request.
- Nhận response/ack có correlation ID.
- Xác nhận kết quả nghiệp vụ.
- Sau đó mới bắt đầu TLS shutdown.

Điều này ngăn ứng dụng hiểu nhầm “đã ghi byte vào socket” là “peer đã xử lý giao dịch”.

## 22. Kiểm thử shutdown đúng cách

Một test suite cho `SSLEngine` nên có:

1. Client chủ động `closeOutbound()`, server nhận `CLOSED`.
2. Server gửi `close_notify` đáp lại, client nhận `CLOSED`.
3. Hai phía gọi `closeOutbound()` gần như đồng thời.
4. Với TLS 1.3, client đóng outbound nhưng vẫn tiếp tục đọc response cuối từ server nếu giao thức ứng dụng cho phép.
5. Buffer network output ghi một phần rồi tiếp tục ở lần writable sau.
6. Buffer destination quá nhỏ và `wrap()` trả `BUFFER_OVERFLOW`.
7. Network input thiếu record và `unwrap()` trả `BUFFER_UNDERFLOW`.
8. TCP EOF đến trước `close_notify`, `closeInbound()` báo `SSLException`.
9. Peer không phản hồi alert đóng và shutdown timeout kích hoạt.
10. Application data cuối được wrap trước `close_notify` và giữ đúng thứ tự.

Kiểm thử với hai `SSLEngine` trong memory có thể xác nhận state machine mà không cần mở socket thật. Tuy nhiên, vẫn cần integration test với `SocketChannel` để kiểm tra partial read/write, EOF và backpressure thực tế.

## 23. Mô hình test hai engine trong memory

Trong test, có thể nối ciphertext output của engine A vào network input của engine B và ngược lại:

```text
Engine A.wrap()  -> bytesAB -> Engine B.unwrap()
Engine B.wrap()  -> bytesBA -> Engine A.unwrap()
```

Sau khi handshake hoàn tất, lần lượt gọi `closeOutbound()` ở một phía, drive `wrap()` đến khi tạo alert, chuyển ciphertext sang peer và drive `unwrap()` đến khi nhận `CLOSED`. Lặp lại cho chiều còn lại.

Khi viết helper test, phải xử lý `BUFFER_OVERFLOW`, `BUFFER_UNDERFLOW`, `NEED_TASK` và buffer compact/flip như trong event loop production. Nếu helper chỉ giả định mỗi lần wrap/unwrap xử lý toàn bộ dữ liệu, test có thể bỏ sót lỗi buffer.

## 24. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gọi `closeOutbound()` rồi đóng socket ngay | Peer không nhận được `close_notify` | Wrap alert và flush ciphertext trước |
| Nghĩ `isOutboundDone()` nghĩa là socket đã ghi hết | Mất byte còn trong write queue | Theo dõi trạng thái engine và transport riêng |
| Chỉ chờ TCP EOF | Không xác minh được TLS close alert | Xử lý `CLOSED` từ unwrap và kiểm tra inbound |
| Bỏ qua `SSLException` từ `closeInbound()` | Có thể chấp nhận dữ liệu bị cắt | Phân loại truncation và áp dụng policy |
| Nhầm `BUFFER_UNDERFLOW` với `CLOSED` | Dừng đọc quá sớm | Underflow cần thêm byte; Closed là trạng thái đóng |
| Gửi application data sau `closeOutbound()` | Vi phạm thứ tự shutdown | Gửi dữ liệu cuối trước khi bắt đầu đóng |
| Không đọc peer alert sau khi đóng outbound | Kết nối không hoàn tất hai chiều | Tiếp tục drive inbound |
| Bỏ qua delegated task | Engine không tiến triển | Chạy task theo executor và tiếp tục state machine |
| Ghi một phần socket rồi bỏ buffer | TLS record bị cắt | Giữ phần còn lại trong write queue |
| Không đặt timeout shutdown | Connection giữ tài nguyên vô hạn | Dùng deadline và cleanup |
| Xem TLS alert là acknowledgment nghiệp vụ | Có thể mất giao dịch cuối | Dùng acknowledgment tầng ứng dụng |

## 25. Bài thực hành

### Bài 1: Đóng chiều gửi

**Câu hỏi:** Sau `engine.closeOutbound()`, vì sao vẫn phải gọi `wrap()`?

**Đáp án:** `closeOutbound()` chỉ khởi tạo trạng thái đóng. `wrap()` mới tạo ciphertext chứa TLS `close_notify` để gửi cho peer.

### Bài 2: Nhận alert

**Câu hỏi:** `unwrap()` trả `SSLEngineResult.Status.CLOSED` cho biết điều gì?

**Đáp án:** Engine đã nhận alert đóng inbound hợp lệ; peer sẽ không gửi thêm application data trên chiều đó.

### Bài 3: TCP EOF đột ngột

**Câu hỏi:** Socket EOF đến khi `isInboundDone()` vẫn false. Ứng dụng nên làm gì?

**Đáp án:** Gọi `closeInbound()` và xử lý `SSLException` nếu peer chưa gửi `close_notify`; không mặc định coi đó là đóng sạch.

### Bài 4: Hai chiều độc lập

**Câu hỏi:** Sau khi inbound đã đóng, ứng dụng có thể còn gửi dữ liệu không?

**Đáp án:** Có thể, nếu outbound chưa đóng và giao thức ứng dụng cho phép.

### Bài 5: Partial write

**Câu hỏi:** `isOutboundDone()` đã true nhưng `networkOut` vẫn còn byte. Đã được đóng socket chưa?

**Đáp án:** Chưa. Engine không còn tạo dữ liệu mới, nhưng ciphertext đã tạo phải được ghi hết.

### Bài 6: Alert và nghiệp vụ

**Câu hỏi:** Nhận `close_notify` có chứng minh request cuối đã được xử lý thành công không?

**Đáp án:** Không. Cần acknowledgment hoặc response theo giao thức ứng dụng.

## 26. Quy tắc áp dụng trong Java hiện đại

1. Xem inbound và outbound là hai trạng thái TLS độc lập.
2. Dùng `closeOutbound()` để bắt đầu đóng chiều gửi.
3. Tiếp tục `wrap()` để phát `close_notify`; không tự tạo TLS alert bằng byte thủ công.
4. Ghi hết ciphertext pending trước khi đóng transport.
5. Dùng `unwrap()` và status `CLOSED` để nhận biết peer đã đóng chiều gửi.
6. Nếu transport EOF trước alert, xác minh byte đã buffer; gọi `closeInbound()` và xử lý `SSLException` nếu chính sách yêu cầu peer close alert.
7. Không dùng `isOutboundDone()` thay cho trạng thái write queue của socket.
8. Xử lý `BUFFER_OVERFLOW`, `BUFFER_UNDERFLOW`, handshake status và delegated task trong event loop.
9. Đặt timeout cho graceful shutdown và dọn tài nguyên khi peer không phản hồi.
10. Không gửi application data sau khi outbound đã bắt đầu đóng.
11. Dùng acknowledgment tầng ứng dụng nếu cần xác nhận dữ liệu cuối đã được xử lý.
12. Kiểm thử đóng một chiều, đóng đồng thời, partial write, EOF đột ngột và timeout.

`SSLEngine` cho phép ứng dụng kiểm soát chi tiết vòng đời TLS, nhưng cũng yêu cầu ứng dụng phối hợp đúng engine state với buffer và transport state. Đóng từng chiều bằng `close_notify`, xác minh alert của peer và phân biệt TLS shutdown với TCP EOF giúp tránh mất dữ liệu cuối hoặc chấp nhận một phiên bị cắt giữa chừng.

## Tài liệu API tham khảo

- [SSLEngine — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html)
- [SSLEngineResult — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngineResult.html)
- [SSLSession — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLSession.html)
- [RFC 8446, mục 6.1 — TLS 1.3 Closure Alerts](https://www.rfc-editor.org/rfc/rfc8446.html#section-6.1)
- [RFC 5246, mục 7.2.1 — TLS 1.2 Closure Alerts](https://www.rfc-editor.org/rfc/rfc5246.html#section-7.2.1)

# NEED_WRAP, NEED_UNWRAP và NEED_TASK

## 1. SSLEngine điều khiển TLS theo trạng thái

`SSLEngine` là API trong `javax.net.ssl` cho phép ứng dụng thực hiện TLS mà không buộc phải dùng một socket blocking do thư viện quản lý. Ứng dụng đưa dữ liệu ứng dụng vào `wrap()` để tạo TLS record, đưa dữ liệu mạng nhận được vào `unwrap()` để lấy plaintext, đồng thời điều khiển handshake qua các trạng thái.

Ba trạng thái thường cần xử lý trong handshake:

- `NEED_WRAP`: engine cần tạo dữ liệu TLS để gửi ra mạng.
- `NEED_UNWRAP`: engine cần nhận thêm dữ liệu TLS từ peer.
- `NEED_TASK`: engine có công việc phụ trợ phải được chạy bằng delegated task trước khi tiếp tục.

Đây là các trạng thái điều phối, không phải mã lỗi. Chúng cho biết ứng dụng cần thực hiện hành động nào tiếp theo. Một vòng handshake có thể luân phiên nhiều lần giữa wrap, unwrap và task cho đến khi hoàn tất.

Bài thuộc chương **SSLEngine** của module `JAVA_VERSION_JAVA5`. `SSLEngine` được giới thiệu từ Java 5 và vẫn là API chuẩn cho TLS khi ứng dụng cần kiểm soát transport hoặc tích hợp với event loop. Nội dung tập trung vào state machine, buffer, delegated task, xử lý kết quả và các giới hạn vận hành. Các ví dụ dùng cú pháp Java 5; khả năng giao thức TLS thực tế phụ thuộc JDK và provider hiện đại.

## 2. Phân biệt SSLEngine với SSLSocket

`SSLSocket` kết hợp socket transport và TLS trong một abstraction hướng stream. `SSLEngine` chỉ xử lý TLS record và handshake; ứng dụng tự vận chuyển byte giữa hai peer.

| Thành phần | `SSLSocket` | `SSLEngine` |
| --- | --- | --- |
| TLS handshake | Thư viện điều phối trong các thao tác I/O | Ứng dụng điều phối qua trạng thái |
| Đọc/ghi mạng | Socket stream được tích hợp | Ứng dụng tự đọc/ghi channel hoặc transport |
| Buffer TLS | Phần lớn được thư viện quản lý | Ứng dụng quản lý ByteBuffer |
| Non-blocking event loop | Không phải abstraction chính | Phù hợp để tích hợp với NIO/event loop |
| Delegated task | Thường được che giấu trong I/O | Ứng dụng phải lấy và chạy task |
| Kiểm soát transport | Ít chi tiết hơn | Có thể tích hợp custom transport |

Dùng `SSLEngine` khi cần ghép TLS vào một kiến trúc đã có transport riêng, ví dụ `SocketChannel`, framework mạng hoặc giao thức multiplexing. Nếu chỉ cần một kết nối TLS thông thường và không cần điều khiển buffer/state machine, abstraction socket cấp cao thường đơn giản hơn.

`SSLEngine` không tự mở kết nối, không tự gửi byte và không tự đọc socket. Tạo engine thành công không có nghĩa là kết nối mạng đã được thiết lập.

## 3. Vòng đời cơ bản của một engine

Một kết nối TLS thường có các bước:

1. Tạo `SSLContext` đã được cấu hình KeyManager và TrustManager phù hợp.
2. Tạo một `SSLEngine` cho mỗi kết nối.
3. Chọn client mode hoặc server mode trước handshake.
4. Cấu hình protocol, cipher suite và xác minh danh tính peer theo yêu cầu.
5. Cấp phát buffer mạng và buffer ứng dụng.
6. Gọi `beginHandshake()`.
7. Lặp theo `HandshakeStatus`: wrap, unwrap hoặc chạy delegated task.
8. Khi handshake hoàn tất, truyền application data bằng wrap/unwrap.
9. Khi đóng kết nối, gửi TLS close notification và giải phóng transport.

Ví dụ tạo engine phía client:

```java
SSLContext context = SSLContext.getInstance("TLS");

// Trong ứng dụng thực tế, khởi tạo context bằng KeyManager
// và TrustManager được cấu hình cho môi trường triển khai.
context.init(keyManagers, trustManagers, secureRandom);

SSLEngine engine = context.createSSLEngine(
        "api.example.com",
        443
);

engine.setUseClientMode(true);
engine.beginHandshake();
```

`keyManagers`, `trustManagers` và `secureRandom` ở ví dụ là các biến đã được chuẩn bị. Không dùng TrustManager chấp nhận mọi certificate để làm cho handshake "dễ thành công"; việc đó vô hiệu hóa xác minh peer.

Phía server thường tạo engine không gắn peer host:

```java
SSLEngine engine = context.createSSLEngine();

engine.setUseClientMode(false);
engine.setNeedClientAuth(false);
engine.beginHandshake();
```

Nếu giao thức yêu cầu mutual TLS, server cấu hình client authentication và trust anchors phù hợp trước khi handshake.

## 4. HandshakeStatus và ý nghĩa từng trạng thái

`SSLEngineResult.HandshakeStatus` mô tả hành động tiếp theo của TLS engine.

| Trạng thái | Ý nghĩa | Hành động của ứng dụng |
| --- | --- | --- |
| `NEED_WRAP` | Cần tạo TLS record để gửi | Gọi `wrap()`, sau đó chuyển byte được tạo ra xuống transport |
| `NEED_UNWRAP` | Cần dữ liệu TLS từ peer | Đọc byte từ transport rồi gọi `unwrap()` |
| `NEED_TASK` | Có delegated task cần chạy | Lấy task bằng `getDelegatedTask()` và chạy đến khi hết |
| `FINISHED` | Handshake vừa hoàn tất trong lần wrap/unwrap | Kiểm tra trạng thái từ `SSLEngineResult` rồi chuyển sang application data |
| `NOT_HANDSHAKING` | Hiện không có handshake đang diễn ra | Có thể trao đổi application data hoặc chờ sự kiện tiếp theo |

Ở JDK mới hơn (Java 9 trở lên) còn có `NEED_UNWRAP_AGAIN`. Trạng thái này cho biết engine cần tiếp tục unwrap dữ liệu đã có trong nội bộ mà không cần chờ thêm byte mới từ transport. Ứng dụng chạy trên JDK có trạng thái này phải xử lý riêng, không được coi nó là `NEED_UNWRAP` thông thường.

### 4.1. FINISHED khác NOT_HANDSHAKING

`FINISHED` có ý nghĩa "handshake vừa hoàn thành" và chỉ xuất hiện trong `SSLEngineResult.getHandshakeStatus()` của một lần gọi wrap/unwrap làm handshake hoàn tất. Nó không phải trạng thái được trả về bởi `SSLEngine.getHandshakeStatus()`.

Sau khi handshake hoàn tất, `engine.getHandshakeStatus()` thường trả về `NOT_HANDSHAKING`. Vì vậy, ứng dụng nên quan sát cả kết quả của từng thao tác lẫn trạng thái hiện tại của engine.

### 4.2. Trạng thái không phải thứ tự cố định

Không giả định mọi handshake đều đi theo đúng một chuỗi cố định như:

```text
NEED_WRAP -> NEED_UNWRAP -> NEED_TASK -> FINISHED
```

Thứ tự thực tế phụ thuộc vai trò client/server, phiên bản TLS, certificate, provider và các extension được thương lượng. Engine có thể yêu cầu nhiều lần wrap/unwrap và task có thể xuất hiện ở các thời điểm khác nhau.

Hãy luôn đọc trạng thái mới sau mỗi thao tác thay vì mã hóa cứng một kịch bản duy nhất.

## 5. NEED_WRAP: tạo dữ liệu TLS để gửi

Khi trạng thái là `NEED_WRAP`, ứng dụng phải gọi `wrap()`. Phương thức này lấy plaintext từ source buffer và tạo TLS record trong destination buffer.

Trong handshake, ứng dụng thường chưa gửi application data. Khi đó có thể gọi wrap với buffer rỗng để engine tạo handshake record:

```java
ByteBuffer empty = ByteBuffer.allocate(0);
ByteBuffer networkOutput = ByteBuffer.allocate(
        engine.getSession().getPacketBufferSize()
);

SSLEngineResult result = engine.wrap(
        empty,
        networkOutput
);
```

Sau khi wrap, buffer đang ở write mode. Gọi `flip()` trước khi đọc byte để gửi:

```java
networkOutput.flip();

while (networkOutput.hasRemaining()) {
    channel.write(networkOutput);
}
```

Ví dụ trên mô tả channel blocking. Với channel non-blocking, `write()` có thể ghi một phần hoặc không ghi byte nào. Phải giữ buffer ở read mode và đăng ký sự kiện write tiếp theo cho đến khi gửi hết; không clear buffer rồi ghi đè dữ liệu TLS còn chưa gửi.

### 5.1. bytesConsumed và bytesProduced

`SSLEngineResult` cung cấp:

- `bytesConsumed()`: số byte source buffer đã được engine tiêu thụ.
- `bytesProduced()`: số byte TLS record được tạo trong destination buffer.
- `getStatus()`: kết quả xử lý buffer.
- `getHandshakeStatus()`: trạng thái handshake sau thao tác.

Không giả định một lần wrap luôn tiêu thụ hết plaintext hoặc tạo đúng một TLS record. Hãy cập nhật vị trí buffer theo kết quả và tiếp tục khi còn dữ liệu.

### 5.2. BUFFER_OVERFLOW khi wrap

Nếu destination buffer không đủ chỗ, wrap có thể trả `BUFFER_OVERFLOW`. Tăng kích thước network output buffer rồi thử lại với source còn lại.

Kích thước khởi tạo có thể lấy từ `engine.getSession().getPacketBufferSize()`. Đây là giá trị gợi ý cho kích thước TLS packet hiện tại; ứng dụng vẫn cần xử lý trường hợp buffer phải mở rộng.

Không bỏ dữ liệu source hoặc gửi buffer output chưa được tạo đầy đủ sau khi gặp overflow.

## 6. NEED_UNWRAP: nhận và giải mã dữ liệu TLS

Khi trạng thái là `NEED_UNWRAP`, engine cần byte TLS từ peer. Ứng dụng đọc byte từ transport vào network input buffer, sau đó gọi `unwrap()` để giải mã.

Ví dụ:

```java
ByteBuffer networkInput = ByteBuffer.allocate(
        engine.getSession().getPacketBufferSize()
);

ByteBuffer applicationInput = ByteBuffer.allocate(
        engine.getSession().getApplicationBufferSize()
);

// networkInput đang ở write mode sau khi đọc từ channel.
networkInput.flip();

SSLEngineResult result = engine.unwrap(
        networkInput,
        applicationInput
);

networkInput.compact();
```

`flip()` làm vùng byte vừa đọc trở thành dữ liệu có thể tiêu thụ. Sau unwrap, `compact()` giữ lại phần byte chưa được tiêu thụ để lần đọc tiếp theo nối thêm dữ liệu mới.

### 6.1. BUFFER_UNDERFLOW

`BUFFER_UNDERFLOW` có nghĩa engine chưa nhận đủ byte để xử lý TLS record tiếp theo. Đây không nhất thiết là lỗi TLS.

Cách xử lý:

1. Giữ lại byte chưa tiêu thụ bằng `compact()`.
2. Đọc thêm byte từ transport vào phần trống của buffer.
3. Gọi `flip()`.
4. Thử `unwrap()` lại.

Nếu buffer hiện tại nhỏ hơn kích thước packet cần thiết theo session, có thể phải tăng capacity. Không xóa byte đang chờ chỉ vì unwrap trả underflow.

### 6.2. BUFFER_OVERFLOW khi unwrap

`BUFFER_OVERFLOW` cho biết application destination buffer không đủ chỗ cho plaintext sắp được tạo. Tăng application buffer rồi gọi unwrap lại với network input còn nguyên phần chưa tiêu thụ.

Kích thước khởi tạo có thể lấy từ `engine.getSession().getApplicationBufferSize()`. Với dữ liệu ứng dụng lớn, hãy xử lý và drain plaintext thường xuyên thay vì giữ toàn bộ message không giới hạn trong bộ nhớ.

### 6.3. Dữ liệu plaintext sau unwrap

Khi unwrap tạo application data, destination buffer ở write mode. Gọi flip để đọc plaintext:

```java
applicationInput.flip();

while (applicationInput.hasRemaining()) {
    byte value = applicationInput.get();
    // Chuyển byte sang decoder hoặc tầng giao thức ứng dụng.
}

applicationInput.compact();
```

Nếu dữ liệu ứng dụng là text, dùng CharsetDecoder để xử lý UTF-8 hoặc charset được giao thức quy định. TLS chỉ bảo vệ byte; nó không tự xác định encoding của nội dung.

## 7. NEED_TASK: chạy delegated task

Một số công việc trong TLS handshake không được thực hiện trực tiếp bên trong wrap/unwrap. Khi engine trả `NEED_TASK`, ứng dụng lấy công việc qua `getDelegatedTask()`.

Ví dụ chạy task tuần tự trên worker thread:

```java
private static void runDelegatedTasks(SSLEngine engine) {
    Runnable task;

    while ((task = engine.getDelegatedTask()) != null) {
        task.run();
    }
}
```

Delegated task có thể thực hiện các công việc như kiểm tra certificate chain hoặc thao tác mật mã phụ trợ. Sau khi chạy hết task đang chờ, đọc lại handshake status và tiếp tục state machine.

### 7.1. Vì sao phải chạy task?

Nếu trạng thái là `NEED_TASK` mà ứng dụng cứ tiếp tục gọi wrap/unwrap hoặc chờ mạng, handshake có thể không tiến triển. Engine đã yêu cầu ứng dụng thực hiện công việc được giao trước khi tiếp tục.

Không bỏ qua task và không giả định task luôn có sẵn ngay trong cùng một lần gọi; lấy task cho đến khi `getDelegatedTask()` trả null.

### 7.2. Chạy task trên executor

Trong server nhiều kết nối, không nên chạy công việc certificate hoặc crypto dài ngay trên event-loop thread. Có thể gửi task sang executor:

```java
Runnable task;

while ((task = engine.getDelegatedTask()) != null) {
    delegatedTaskExecutor.execute(task);
}
```

Chạy các task theo đúng thứ tự mà engine cung cấp; không chạy đồng thời nhiều delegated task của cùng một lượt handshake nếu điều đó làm đảo thứ tự. Ứng dụng phải biết khi nào tất cả task của lượt đó đã hoàn tất trước khi tiếp tục sử dụng engine. Có thể đưa chuỗi task sang executor nhưng worker phải thực thi tuần tự và báo hoàn tất cho event loop bằng Future, latch hoặc callback.

Không gọi đồng thời wrap/unwrap trên cùng engine trong lúc delegated task của engine đó chưa hoàn tất. SSLEngine không phải đối tượng thread-safe cho phép nhiều thread điều khiển state machine cùng lúc.

### 7.3. Task không phải dữ liệu gửi qua mạng

Delegated task là Runnable nội bộ do engine cung cấp, không phải TLS record. Ứng dụng chạy task tại chỗ; không serialize hoặc gửi task cho peer.

## 8. NEED_UNWRAP_AGAIN trên JDK mới

Một số JDK hiện đại có trạng thái `NEED_UNWRAP_AGAIN`. Nó được bổ sung sau Java 5 để báo engine cần tiếp tục xử lý dữ liệu đã có sẵn bên trong mà không cần đợi transport đọc thêm.

Khác biệt thực hành:

| Trạng thái | Có cần chờ socket đọc thêm không? | Hành động |
| --- | --- | --- |
| `NEED_UNWRAP` | Thường cần byte mạng mới nếu buffer chưa đủ | Đọc transport rồi unwrap |
| `NEED_UNWRAP_AGAIN` | Không nhất thiết; engine đã có dữ liệu cần xử lý | Gọi unwrap tiếp theo quy tắc của JDK/provider |

Nếu ứng dụng chỉ xử lý ba trạng thái cũ mà không có nhánh cho trạng thái mới, event loop có thể bị kẹt hoặc báo trạng thái không hỗ trợ trên JDK hiện đại.

Đây là trạng thái bổ sung của runtime mới; không đưa nó vào mã phải compile với enum Java 5 nếu source target là Java 5. Ứng dụng build trên JDK mới nên xử lý enum này theo tài liệu của JDK mục tiêu.

## 9. Vòng điều phối handshake

Một state machine khái quát:

```mermaid
flowchart TD
    A["beginHandshake()"] --> B{"getHandshakeStatus()"}
    B -->|"NEED_WRAP"| C["wrap(empty hoặc app buffer)"]
    C --> D["Gửi TLS bytes"]
    D --> B
    B -->|"NEED_UNWRAP"| E["Đọc TLS bytes"]
    E --> F["unwrap(network buffer)"]
    F --> B
    B -->|"NEED_TASK"| G["Lấy delegated task"]
    G --> H["Chạy task và chờ hoàn tất"]
    H --> B
    B -->|"NOT_HANDSHAKING"| I["Handshake không còn hoạt động"]
    B -->|"NEED_UNWRAP_AGAIN (JDK mới)"| F
```

Sơ đồ thể hiện ý tưởng điều phối, không thay thế việc xử lý trạng thái buffer. Trong triển khai thực tế, mỗi bước còn phải xét `SSLEngineResult.Status`, byte đã tiêu thụ, byte đã tạo và trạng thái transport.

### 9.1. Pseudocode điều phối

```text
beginHandshake()

while handshake chưa hoàn tất:
    status = engine.getHandshakeStatus()

    nếu status == NEED_TASK:
        lấy và chạy tất cả delegated task
        chờ task hoàn tất
        tiếp tục vòng lặp

    nếu status == NEED_WRAP:
        wrap buffer rỗng hoặc dữ liệu được phép gửi
        xử lý BUFFER_OVERFLOW
        gửi toàn bộ TLS bytes đã tạo
        tiếp tục vòng lặp

    nếu status == NEED_UNWRAP:
        đọc thêm TLS bytes khi cần
        unwrap network buffer
        xử lý BUFFER_UNDERFLOW và BUFFER_OVERFLOW
        tiếp tục vòng lặp

    nếu status == NEED_UNWRAP_AGAIN:
        unwrap dữ liệu engine đang giữ theo API JDK mới
        tiếp tục vòng lặp

    nếu status == NOT_HANDSHAKING:
        handshake đã kết thúc hoặc chưa bắt đầu
        thoát theo trạng thái tác vụ

ngay sau mỗi wrap/unwrap:
    nếu result.getHandshakeStatus() == FINISHED:
        ghi nhận handshake vừa hoàn tất

nếu engine.getHandshakeStatus() == NOT_HANDSHAKING:
    chuyển sang xử lý application data
```

Điểm quan trọng là trạng thái phải được đọc lại sau mỗi thao tác. Không dùng một vòng lặp chỉ chờ socket readable vì `NEED_WRAP` và `NEED_TASK` không cần byte mạng mới để tiến triển.

## 10. Buffer lifecycle và chế độ ByteBuffer

`ByteBuffer` có hai chế độ thường gặp:

- **Write mode:** buffer nhận byte mới; position tăng sau khi put hoặc channel read.
- **Read mode:** buffer chứa byte sẵn sàng được tiêu thụ; limit xác định cuối vùng dữ liệu.

Quy trình thông dụng:

| Thao tác | Trước thao tác | Sau thao tác |
| --- | --- | --- |
| Channel read vào network input | Write mode | Write mode, position sau byte mới |
| Chuẩn bị unwrap | Gọi flip | Read mode |
| unwrap | Đọc byte TLS | Position tiến theo bytesConsumed |
| Giữ byte chưa dùng | Gọi compact | Write mode, dữ liệu dư được dồn về đầu |
| wrap vào network output | Write mode | Có TLS bytes tại vùng vừa ghi |
| Chuẩn bị gửi | Gọi flip | Read mode |
| Channel write | Read mode | Position tiến theo byte đã gửi |
| Gửi xong | Gọi clear trước lần wrap tiếp | Write mode |

Không gọi `clear()` trên network output khi còn byte chưa gửi. Với non-blocking channel, một lần write có thể chỉ gửi một phần dữ liệu.

### 10.1. Buffer overflow không phải lỗi kết nối ngay lập tức

Khi gặp `BUFFER_OVERFLOW`, kiểm tra buffer đích nào thiếu dung lượng và tăng đúng buffer đó:

- Wrap overflow: tăng network output buffer.
- Unwrap overflow: tăng application output buffer.

Tăng capacity có kiểm soát, có giới hạn tối đa theo chính sách ứng dụng. Không cho peer từ xa ép ứng dụng cấp phát buffer vô hạn.

### 10.2. Buffer underflow không phải lỗi chứng thư

`BUFFER_UNDERFLOW` nghĩa là chưa đủ byte cho record hiện tại. Nó không nói certificate sai hoặc handshake thất bại. Chỉ khi có SSLException hoặc trạng thái đóng/lỗi tương ứng mới kết luận có lỗi TLS.

## 11. Xử lý SSLEngineResult

Mỗi lần gọi `wrap()` hoặc `unwrap()` trả về `SSLEngineResult`. Cần xem cả Status và HandshakeStatus.

| Result Status | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| `OK` | Thao tác hoàn tất theo dữ liệu hiện có | Xét bytesConsumed/bytesProduced và handshake status |
| `BUFFER_OVERFLOW` | Buffer đích không đủ | Mở rộng buffer đích và thử lại |
| `BUFFER_UNDERFLOW` | Buffer nguồn chưa đủ dữ liệu | Giữ byte dư và đọc thêm |
| `CLOSED` | Hướng tương ứng đã đóng | Dừng thao tác hướng đó và xử lý close |

Ví dụ kiểm tra kết quả:

```java
SSLEngineResult result = engine.unwrap(
        networkInput,
        applicationInput
);

if (result.getStatus() == SSLEngineResult.Status.BUFFER_UNDERFLOW) {
    // Giữ lại byte chưa tiêu thụ và đọc thêm.
} else if (result.getStatus() == SSLEngineResult.Status.BUFFER_OVERFLOW) {
    // Tăng applicationInput rồi thử lại.
} else if (result.getStatus() == SSLEngineResult.Status.CLOSED) {
    // Xử lý đóng inbound/outbound theo trạng thái.
}

SSLEngineResult.HandshakeStatus handshakeStatus =
        result.getHandshakeStatus();
```

Không chỉ kiểm tra `getStatus()` rồi bỏ qua `getHandshakeStatus()`. Một lần unwrap có thể vừa xử lý record vừa làm handshake chuyển sang NEED_TASK hoặc NEED_WRAP.

## 12. Cấu hình TLS an toàn trên JDK hiện đại

`SSLEngine` là engine thực thi TLS, nhưng mức an toàn còn phụ thuộc SSLContext, trust material, protocol, cipher suite và xác minh danh tính peer.

Các nguyên tắc:

- Dùng `SSLContext` được khởi tạo với KeyManager/TrustManager tin cậy.
- Ưu tiên TLS 1.3 và TLS 1.2 nếu runtime/provider hỗ trợ.
- Không bật SSLv3, TLS 1.0 hoặc TLS 1.1.
- Giữ cipher suite mặc định an toàn của provider trừ khi có chính sách cấu hình được kiểm thử.
- Với client HTTPS, bật endpoint identification algorithm phù hợp để xác minh hostname.
- Không bỏ qua certificate validation hoặc hostname verification.
- Cập nhật JDK/provider và trust store theo vòng đời vận hành.

TLS 1.2 có trên các JDK từ Java 7; TLS 1.3 được hỗ trợ từ JDK 11. Vì vậy, `SSLEngine` có nguồn gốc Java 5 nhưng không có nghĩa runtime Java 5 có thể thương lượng các giao thức TLS hiện đại.

### 12.1. Chọn protocol theo khả năng runtime

Có thể lọc danh sách protocol được provider hỗ trợ thay vì giả định mọi JDK đều có cùng danh sách:

```java
private static String[] modernProtocols(SSLEngine engine) {
    String[] supported = engine.getSupportedProtocols();
    List<String> selected = new ArrayList<String>();

    for (int i = 0; i < supported.length; i++) {
        if ("TLSv1.3".equals(supported[i])
                || "TLSv1.2".equals(supported[i])) {
            selected.add(supported[i]);
        }
    }

    if (selected.isEmpty()) {
        throw new IllegalStateException(
                "No approved TLS protocol is available"
        );
    }

    return selected.toArray(new String[selected.size()]);
}
```

Áp dụng trước handshake:

```java
engine.setEnabledProtocols(modernProtocols(engine));
```

Ví dụ dùng cú pháp Java 5, nhưng chỉ chạy thành công trên runtime/provider hỗ trợ ít nhất một protocol trong allowlist. Nếu không có protocol được chấp thuận, fail closed thay vì bật lại giao thức cũ.

### 12.2. Xác minh hostname cho HTTPS

Tạo engine với peer host và port cung cấp thông tin peer cho provider, nhưng không nên suy ra rằng chỉ truyền host đã hoàn tất mọi kiểm tra danh tính HTTPS.

`SSLParameters` có từ Java 6; trên JDK hỗ trợ `setEndpointIdentificationAlgorithm` (Java 7 trở lên), cấu hình algorithm `HTTPS` trước handshake:

```java
SSLParameters parameters = engine.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(parameters);
```

API endpoint identification này có từ Java 7. Với ứng dụng HTTPS hiện đại, phải xác minh hostname khớp certificate và trust chain hợp lệ. Giao thức ứng dụng khác HTTPS cần chính sách xác minh danh tính tương ứng.

## 13. Handshake hoàn tất và application data

Khi handshake hoàn tất, ứng dụng có thể gửi plaintext qua `wrap()` và nhận plaintext qua `unwrap()`. TLS engine tự đóng gói record, mã hóa, xác thực và xử lý dữ liệu record theo session đã thương lượng.

Ví dụ gửi application data:

```java
ByteBuffer applicationOutput = ByteBuffer.wrap(
        "hello".getBytes("UTF-8")
);

ByteBuffer networkOutput = ByteBuffer.allocate(
        engine.getSession().getPacketBufferSize()
);

SSLEngineResult result = engine.wrap(
        applicationOutput,
        networkOutput
);

networkOutput.flip();
// Gửi networkOutput qua transport cho đến khi hết byte.
```

Ví dụ chỉ minh họa một lần wrap. Trong ứng dụng thực tế, phải lặp nếu source còn dữ liệu, xử lý BUFFER_OVERFLOW và giữ lại network output nếu channel chỉ ghi một phần.

Đối với dữ liệu nhận, unwrap có thể tạo một phần plaintext hoặc không tạo gì nếu mới nhận handshake/control record. Không giả định mỗi TLS record tương ứng một message ứng dụng; framing message thuộc trách nhiệm của giao thức ứng dụng.

## 14. Đóng kết nối TLS đúng cách

Đóng TCP transport ngay lập tức không thay thế TLS close notification. Ứng dụng nên yêu cầu engine đóng outbound:

```java
engine.closeOutbound();
```

Sau đó tiếp tục wrap cho đến khi engine tạo xong dữ liệu close notification, gửi hết byte được tạo ra rồi mới đóng transport theo chính sách. Kiểm tra `engine.isOutboundDone()` để biết outbound đã hoàn tất.

Khi peer gửi close notification, unwrap có thể trả trạng thái CLOSED. Ứng dụng cập nhật inbound state và kết thúc đọc.

Nếu transport EOF trước khi nhận TLS close notification, gọi `closeInbound()` có thể ném `SSLException` để báo kết nối bị cắt không đúng TLS protocol. Không âm thầm coi EOF đột ngột là một lần đóng TLS sạch vì có thể che giấu truncation.

## 15. Lỗi thường gặp khi điều phối handshake

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi NEED_WRAP là lỗi | Handshake dừng dù engine chỉ cần gửi record | Gọi wrap và gửi byte tạo ra |
| Coi NEED_UNWRAP là yêu cầu gọi wrap | Không nhận được handshake message từ peer | Đọc transport rồi unwrap |
| Bỏ qua NEED_TASK | Handshake không tiến triển hoặc thất bại | Chạy delegated task đến khi hết |
| Chạy delegated task trên event loop dài hạn | Chặn xử lý các kết nối khác | Chuyển task sang executor và chờ hoàn tất |
| Dùng engine đồng thời từ nhiều thread | Race condition trên state và buffer | Một luồng điều phối engine; đồng bộ task lifecycle |
| Không xử lý BUFFER_UNDERFLOW | Mất byte record chưa đầy đủ | Compact và đọc thêm |
| Không xử lý BUFFER_OVERFLOW | Bỏ dữ liệu hoặc lặp vô hạn | Mở rộng đúng destination buffer |
| Clear network output trước khi gửi hết | Mất TLS record chưa gửi | Giữ buffer đến khi drain hoàn tất |
| Giả định FINISHED từ getHandshakeStatus | Không nhận ra thời điểm handshake hoàn tất | Kiểm tra SSLEngineResult |
| Giả định handshake chỉ có ba trạng thái trên JDK mới | Có thể bỏ sót NEED_UNWRAP_AGAIN | Xử lý trạng thái bổ sung theo JDK mục tiêu |
| Nghĩ createSSLEngine tự mở socket | Không có byte nào được trao đổi | Tự quản lý transport |
| Bật mọi protocol/cipher suite được hỗ trợ | Có thể cho phép cấu hình yếu | Allowlist protocol hiện đại và chính sách cipher |
| Trust mọi certificate | Cho phép MITM | Dùng TrustManager và xác minh hostname đúng |
| Đóng TCP mà không close_notify | Peer có thể thấy TLS truncation | Thực hiện TLS shutdown trước khi đóng transport |

## 16. Checklist triển khai SSLEngine

- SSLContext đã được khởi tạo bằng KeyManager và TrustManager phù hợp chưa?
- Mỗi kết nối có một SSLEngine riêng chưa?
- Client/server mode đã được đặt trước beginHandshake chưa?
- Protocol allowlist chỉ chứa phiên bản TLS được chấp thuận chưa?
- Cipher suite có tuân theo chính sách bảo mật hiện hành không?
- Client HTTPS đã bật hostname verification chưa?
- NEED_WRAP có gọi wrap và gửi hết network output không?
- NEED_UNWRAP có đọc thêm dữ liệu và gọi unwrap không?
- NEED_TASK có chạy tất cả delegated task và chờ hoàn tất không?
- JDK mới có xử lý NEED_UNWRAP_AGAIN khi provider trả về không?
- FINISHED có được nhận diện từ SSLEngineResult không?
- BUFFER_UNDERFLOW có giữ byte chưa tiêu thụ không?
- BUFFER_OVERFLOW có mở rộng đúng buffer không?
- Non-blocking write có giữ buffer khi ghi một phần không?
- Engine có được điều khiển tuần tự bởi một luồng không?
- Có giới hạn kích thước buffer và số kết nối đồng thời không?
- TLS close notification có được gửi và nhận đúng cách không?
- Transport EOF bất thường có được ghi nhận như lỗi TLS không?

## 17. Bài tập tự kiểm tra

1. SSLEngine khác SSLSocket ở trách nhiệm nào?
2. NEED_WRAP yêu cầu ứng dụng thực hiện điều gì?
3. Vì sao NEED_UNWRAP phải đọc byte từ transport trước?
4. NEED_TASK đại diện cho công việc nào?
5. getDelegatedTask() trả về kiểu gì?
6. Vì sao phải chờ delegated task hoàn tất trước khi tiếp tục engine?
7. FINISHED được quan sát từ đâu?
8. NOT_HANDSHAKING có nghĩa gì?
9. BUFFER_UNDERFLOW khác SSLException như thế nào?
10. BUFFER_OVERFLOW yêu cầu tăng buffer nào khi wrap và unwrap?
11. Vì sao phải flip network input trước unwrap?
12. Vì sao compact network input sau unwrap?
13. Vì sao non-blocking write phải giữ lại network output chưa gửi?
14. NEED_UNWRAP_AGAIN khác NEED_UNWRAP ở điểm nào?
15. Vì sao một engine không nên được điều khiển đồng thời bởi nhiều thread?
16. SSLEngine có tự xác minh hostname HTTPS chỉ nhờ createSSLEngine(host, port) không?
17. TLS 1.2 và TLS 1.3 có mốc hỗ trợ JDK nào?
18. Vì sao closeOutbound phải được theo sau bởi việc wrap và gửi close notification?
19. Transport EOF trước close_notify có thể biểu thị vấn đề gì?
20. Vì sao không nên bật lại TLS 1.0/1.1 khi runtime không hỗ trợ TLS hiện đại?

**Gợi ý đáp án:**

1. SSLSocket tích hợp transport; SSLEngine chỉ xử lý TLS và ứng dụng tự vận chuyển byte.
2. Gọi wrap để tạo TLS record rồi gửi ra mạng.
3. Vì engine cần dữ liệu TLS từ peer để tiếp tục handshake.
4. Công việc phụ trợ do engine giao, ví dụ xác minh certificate hoặc thao tác mật mã.
5. Runnable hoặc null nếu không còn task.
6. Vì state machine cần hoàn tất công việc đó trước khi tiếp tục wrap/unwrap.
7. Từ SSLEngineResult.getHandshakeStatus() của lần wrap/unwrap hoàn tất handshake.
8. Hiện không có handshake đang diễn ra.
9. Underflow là thiếu byte cho record; SSLException biểu thị lỗi TLS.
10. Wrap tăng network output; unwrap tăng application output.
11. Để ByteBuffer chuyển sang read mode với vùng byte đã nhận.
12. Để giữ byte chưa tiêu thụ và mở chỗ cho lần đọc mới.
13. Vì channel có thể chỉ ghi một phần dữ liệu.
14. NEED_UNWRAP_AGAIN yêu cầu engine xử lý tiếp dữ liệu nội bộ mà không chờ byte mạng mới.
15. Vì engine và state/buffer không thread-safe.
16. Không. Cần cấu hình endpoint identification và trust validation phù hợp.
17. TLS 1.2 từ Java 7; TLS 1.3 từ JDK 11.
18. Để gửi TLS close notification theo protocol.
19. Kết nối có thể bị truncate hoặc đóng không đúng TLS.
20. Vì đó là các protocol cũ không còn đáp ứng chính sách bảo mật hiện đại.

## 18. Tài liệu tham khảo

- [Java SE API — SSLEngine](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html): wrap, unwrap, handshake lifecycle, delegated task và shutdown.
- [Java SE API — SSLEngineResult](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngineResult.html): Status, HandshakeStatus, bytesConsumed và bytesProduced.
- [Java SE API — SSLContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLContext.html): khởi tạo TLS context và tạo engine.
- [Java SE API — SSLParameters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html): protocol, cipher suite và endpoint identification.
- [Java SE API — ByteBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html): flip, compact, clear và quản lý vùng byte.
- [Java Secure Socket Extension (JSSE) Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html): mô hình TLS, trust/key managers và cấu hình bảo mật.

**Ghi nhớ:** `NEED_WRAP` yêu cầu tạo TLS bytes; `NEED_UNWRAP` yêu cầu nhận và giải mã TLS bytes; `NEED_TASK` yêu cầu chạy công việc phụ trợ do engine giao. Sau mỗi thao tác, đọc lại cả result status và handshake status, quản lý ByteBuffer đúng chế độ, giữ dữ liệu chưa gửi/chưa tiêu thụ, và chỉ chuyển sang application data khi handshake hoàn tất. SSLEngine không tự quản lý socket hoặc thay thế cấu hình xác minh danh tính peer.

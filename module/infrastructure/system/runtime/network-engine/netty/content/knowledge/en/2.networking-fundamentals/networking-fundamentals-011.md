# Phân biệt giao thức truyền tải với giao thức ứng dụng

## 1. Vì sao cần phân biệt hai tầng giao thức?

Khi viết một TCP server bằng Netty, lập trình viên thường gặp những khái niệm như **TCP**, **UDP**, **HTTP**, **WebSocket**, **DNS** và **giao thức nhị phân tự định nghĩa**. Chúng đều tham gia trao đổi dữ liệu qua mạng, nhưng giải quyết những câu hỏi khác nhau:

- **Giao thức truyền tải (transport protocol)** trả lời: *Dữ liệu được chuyển giữa các tiến trình trên hai máy như thế nào?* Có thiết lập kết nối không? Có bảo đảm thứ tự, truyền lại dữ liệu bị mất, kiểm soát lưu lượng hay bảo toàn ranh giới datagram không?
- **Giao thức ứng dụng (application protocol)** trả lời: *Các byte đó có ý nghĩa gì đối với hai bên?* Đâu là một yêu cầu hoàn chỉnh, nó có loại lệnh nào, cấu trúc thông điệp ra sao, phản hồi và mã lỗi có ý nghĩa gì?

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, việc phân biệt hai tầng này quyết định cách lựa chọn `Channel`, transport TCP/UDP, codec, pipeline handler, cách sử dụng `ByteBuf` và cơ chế backpressure. **Netty cung cấp công cụ xử lý dữ liệu trên mạng; ứng dụng vẫn phải định nghĩa hoặc triển khai đúng giao thức mà hai bên đã thỏa thuận.**

Ví dụ: TCP có thể giao đủ byte theo đúng thứ tự, nhưng TCP không biết chuỗi `LOGIN alice` là yêu cầu đăng nhập, không thể kiểm tra mật khẩu và cũng không biết lúc nào một thông điệp nghiệp vụ hoàn thành.

## 2. Đặt hai tầng vào mô hình mạng

Một cách nhìn đơn giản theo kiến trúc TCP/IP:

~~~text
Ứng dụng                         HTTP, DNS, MQTT, WebSocket,
                                giao thức nhị phân riêng, ...
             |
             v
Giao thức truyền tải             TCP hoặc UDP
             |
             v
Mạng                             IP (địa chỉ và định tuyến gói)
             |
             v
Liên kết mạng / vật lý            Ethernet, Wi-Fi, ...
~~~

Trong mô hình này:

1. **IP** hỗ trợ chuyển gói đến địa chỉ IP đích qua các mạng; IP tự nó không định nghĩa lệnh nghiệp vụ hay socket port.
2. **TCP/UDP** sử dụng **port** để phân biệt các endpoint ứng dụng trên host. Một TCP connection thường được xác định bằng bộ bốn địa chỉ IP nguồn, port nguồn, IP đích và port đích.
3. **Giao thức ứng dụng** sử dụng dữ liệu được truyền để trao đổi những thông điệp mà cả client và server hiểu.

Đường đi điển hình của một HTTP request với HTTP/1.1 hoặc HTTP/2:

~~~text
HTTP request (method, path, headers, body)
               |
          [TLS nếu HTTPS]
               |
        TCP byte stream
               |
              IP
               |
     Ethernet / Wi-Fi / ...
~~~

Phía nhận xử lý ngược lại: nhận gói mạng, tái tạo byte stream TCP, giải mã TLS nếu có, rồi mới phân tích cú pháp HTTP. Không có tầng nào “biết” thay tầng còn lại về tất cả các quy tắc.

**Giới hạn của sơ đồ:** đây là một cách mô tả thông dụng, không phải quy tắc tất cả giao thức ứng dụng đều chạy trực tiếp trên TCP/UDP. Chẳng hạn, HTTP/3 chạy trên **QUIC**, còn QUIC chạy trên UDP và tự cung cấp nhiều khả năng thường thấy ở tầng truyền tải. QUIC vì thế là trường hợp cần mô tả cụ thể hơn bằng sơ đồ nhiều tầng.

## 3. Giao thức truyền tải làm gì?

### 3.1. TCP: byte stream có thứ tự và độ tin cậy

TCP (Transmission Control Protocol) là giao thức truyền tải **hướng kết nối**. Những đặc tính quan trọng:

- Thiết lập kết nối trước khi trao đổi dữ liệu ứng dụng, thông thường qua quá trình bắt tay TCP.
- Cung cấp **luồng byte liên tục có thứ tự**: ở chiều nhận, ứng dụng đọc các byte đã được TCP sắp xếp theo thứ tự.
- Sử dụng cơ chế xác nhận, truyền lại và điều khiển nghẽn để hỗ trợ truyền dữ liệu đáng tin cậy trong khi kết nối còn hoạt động. Nếu xảy ra lỗi không thể phục hồi, kết nối có thể bị đóng hoặc báo lỗi; TCP **không bảo đảm mọi lần gửi đều thành công mãi mãi**.
- Có **flow control** để bên gửi không làm tràn bộ đệm nhận ở TCP và **congestion control** để điều tiết lượng dữ liệu đưa vào mạng.

TCP **không bảo đảm ranh giới thông điệp ứng dụng**. Giả sử client gọi ghi dữ liệu hai lần:

~~~text
write("HELLO")
write("WORLD")
~~~

Server có thể nhận kết quả dưới nhiều cách chia khác nhau:

~~~text
read() -> "HELLOWORLD"
hoặc
read() -> "HEL"
read() -> "LOWO"
read() -> "RLD"
hoặc một cách chia khác, miễn là thứ tự byte được giữ nguyên
~~~

Bởi vậy, ứng dụng phải tự biết một thông điệp kết thúc ở đâu: ký tự phân cách (ví dụ `\n`), kích thước cố định, tiền tố độ dài hoặc một định dạng tự mô tả.

> **Phân biệt quan trọng:** TCP ACK xác nhận việc TCP ở phía nhận đã nhận dữ liệu theo cơ chế giao thức. Nó không chứng minh rằng server đã giải mã, lưu vào database, xử lý thanh toán hay trả phản hồi nghiệp vụ thành công.

### 3.2. UDP: chuyển datagram với ít bảo đảm hơn

UDP (User Datagram Protocol) là giao thức truyền tải **không thiết lập kết nối kiểu TCP**. Đặc tính:

- Ứng dụng gửi từng **datagram** đến địa chỉ và port đích.
- UDP bảo toàn **ranh giới datagram** ở giao diện gửi/nhận: một datagram là một đơn vị, không trở thành byte stream liên tục như TCP.
- UDP tự nó **không bảo đảm** datagram đến đích, không bảo đảm thứ tự, không tự truyền lại dữ liệu bị mất và không tự loại bỏ trùng lặp.
- UDP không có các cơ chế kiểm soát nghẽn và độ tin cậy tổng quát như TCP; ứng dụng hoặc giao thức đặt trên UDP phải bổ sung khi cần.

Ví dụ client gửi ba datagram độc lập:

~~~text
send("A")   send("B")   send("C")
~~~

Server có thể nhận `A, B, C`; hoặc chỉ `A, C`; hoặc `B, A, C`; thậm chí có trùng lặp do các yếu tố của mạng hoặc tầng hệ thống khác. Không nên suy diễn “đã gọi send thì bên kia chắc chắn nhận”.

Khi gửi UDP, cần đặc biệt chú ý kích thước datagram, MTU, IP fragmentation và khả năng bị cắt ngắn nếu bộ đệm nhận quá nhỏ. UDP không mặc nhiên phù hợp cho “mọi gói dữ liệu lớn”. Trong Java NIO, `DatagramChannel` là một API để gửi/nhận datagram; trong Netty, có thể sử dụng `NioDatagramChannel` và `DatagramPacket`.

**Không có kết nối TCP** không có nghĩa API không có thao tác `connect()` cho UDP: thao tác này có thể cấu hình địa chỉ peer mặc định và lọc gói nhận theo peer, nhưng không tạo ra cơ chế bắt tay, độ tin cậy và byte stream của TCP.

### 3.3. So sánh nhanh TCP và UDP

| Đặc tính | TCP | UDP |
| --- | --- | --- |
| Mô hình dữ liệu | Luồng byte | Datagram |
| Thiết lập kết nối | Có | Không có bắt tay kết nối kiểu TCP |
| Thứ tự dữ liệu được giao | Theo thứ tự byte | Không bảo đảm thứ tự datagram |
| Truyền lại khi mất | Có cơ chế truyền lại | Không do UDP tự thực hiện |
| Ranh giới message | Không giữ ranh giới từ các lần `write()` | Giữ ranh giới datagram |
| Flow / congestion control | Có cơ chế tích hợp | Không có cơ chế tương ứng trong bản thân UDP |
| Đối tượng thường thấy trong Netty | `NioSocketChannel`, `NioServerSocketChannel` | `NioDatagramChannel`, `DatagramPacket` |
| Ví dụ sử dụng | HTTP/1.1, HTTP/2, SSH, giao thức TCP tự thiết kế | DNS truyền thống, telemetry UDP, thành phần truyền tải của QUIC |

Các đặc điểm trên không có nghĩa TCP luôn tốt hơn UDP. Chẳng hạn, một giao thức thời gian thực có thể chọn cơ chế xử lý mất gói riêng thay vì chờ TCP truyền lại byte cũ. Ngược lại, dịch vụ cần byte đầy đủ và có thứ tự thường phù hợp với TCP hoặc một giao thức truyền tải đáng tin cậy khác.

## 4. Giao thức ứng dụng làm gì?

**Giao thức ứng dụng** xác định cách hai bên biểu diễn và hiểu thông điệp. Tùy bài toán, nó mô tả một hoặc nhiều nội dung:

- **Cú pháp và cấu trúc:** message bắt đầu ở đâu, gồm các trường gì, kiểu dữ liệu, encoding, version và giới hạn độ dài.
- **Ngữ nghĩa:** lệnh `PING` khác `LOGIN` thế nào; `GET /orders/42` có ý nghĩa gì; mã `404` hoặc `401` nói lên điều gì.
- **Thứ tự tương tác:** client gửi yêu cầu nào trước; server có được gửi thông báo chủ động không; cơ chế bắt tay ở mức ứng dụng ra sao.
- **Lỗi nghiệp vụ:** request không hợp lệ, tài khoản không được phép, tài nguyên không tồn tại hoặc thao tác trùng lặp.
- **Định danh và tương quan:** request ID, correlation ID, session token, cơ chế xác nhận ở mức ứng dụng nếu cần.
- **Tương thích:** cách bổ sung field, thay đổi version và thương lượng khả năng hỗ trợ.

Ví dụ HTTP/1.1 định nghĩa phương thức, đường dẫn, header, status code và cách tổ chức thông điệp. TCP không biết gì về các khái niệm ấy.

~~~http
GET /products/42 HTTP/1.1
Host: shop.example
Accept: application/json

~~~

Đoạn trên chỉ minh họa **nội dung request ở tầng ứng dụng**. Khi truyền thật, dữ liệu HTTP được mã hóa thành byte, sau đó các tầng bên dưới vận chuyển. Với HTTP/1.1, request kết thúc header bằng CRLF trống; body và quy tắc xác định độ dài tuân theo định dạng HTTP tương ứng. TCP không tự hiểu dấu xuống dòng, status hay JSON.

Một giao thức ứng dụng có thể **tự thiết kế**. Ví dụ, hệ thống thiết bị định nghĩa:

~~~text
[4 byte payloadLength][1 byte messageType][payloadLength byte payload]
~~~

Định dạng trên là **quy ước của ứng dụng**, cho dù nó được truyền qua TCP. Nếu muốn dùng tiền tố độ dài biểu diễn tổng số byte chứa `messageType + payload`, cần nói rõ vì cách đếm khác nhau dẫn đến sai lệch codec.

### Không nên nhầm “giao thức ứng dụng” với “ứng dụng cụ thể”

HTTP là giao thức ứng dụng; website bán hàng là **ứng dụng sử dụng HTTP**. DNS là giao thức ứng dụng; chương trình DNS resolver là **phần mềm triển khai DNS**. Giao thức quy định cách trao đổi; thư viện, framework hay server là các **implementation** cụ thể.

## 5. Đối chiếu trách nhiệm: truyền tải và ứng dụng

| Câu hỏi | Giao thức truyền tải | Giao thức ứng dụng |
| --- | --- | --- |
| “Dữ liệu đi đến tiến trình nào?” | Dùng port và endpoint | Thường xác định dịch vụ, tài nguyên hoặc hành động trong endpoint đó |
| “Một message bắt đầu/kết thúc khi nào?” | TCP không biết; UDP giữ datagram | Quy định framing, parser và schema theo giao thức |
| “Dữ liệu mất phải làm gì?” | TCP có cơ chế truyền lại, UDP không | Có thể cần request retry, response timeout, idempotency, app-level ACK |
| “Lệnh này có hợp lệ không?” | Không biết lệnh | Kiểm tra syntax, version, field bắt buộc |
| “Người gửi có được làm việc này không?” | Không xác định quyền nghiệp vụ | Xác thực, phân quyền theo ứng dụng |
| “Đã thanh toán thành công chưa?” | Không biết | Phản hồi trạng thái nghiệp vụ và cơ chế bảo đảm tương ứng |
| “Người nhận chậm thì sao?” | TCP flow control; UDP không có cơ chế tương tự | Áp dụng giới hạn hàng đợi, rate limit, backpressure phù hợp |
| “Có mã hóa hay không?” | TCP/UDP cơ bản không tự mã hóa nội dung | Thường phối hợp TLS/DTLS/QUIC hoặc cơ chế mã hóa khác tùy thiết kế |

Như vậy, khi gặp câu “TCP đã bảo đảm tin cậy thì ứng dụng không cần retry”, phải hỏi rõ **tin cậy ở mức nào**. TCP có thể truyền dữ liệu tới TCP stack của peer nhưng ứng dụng ở peer có thể crash sau khi nhận byte và trước khi commit. Retry ở tầng ứng dụng đôi khi vẫn cần, đi kèm request ID và quy tắc idempotency để tránh thực hiện thao tác hai lần.

## 6. Quan hệ không nhất thiết là một-một

Một giao thức ứng dụng có thể chạy qua các phương thức truyền tải khác nhau, và một transport có thể phục vụ nhiều giao thức ứng dụng.

| Giao thức hoặc hệ sinh thái | Nền truyền tải thường gặp | Điều cần nhớ |
| --- | --- | --- |
| HTTP/1.1 | TCP (thường qua TLS nếu HTTPS) | HTTP quy định request/response; TCP chuyển byte |
| HTTP/2 | TCP (thường qua TLS trên Internet công cộng) | HTTP/2 có stream và frame ở tầng ứng dụng; vẫn phụ thuộc byte stream TCP |
| HTTP/3 | QUIC chạy trên UDP | QUIC cung cấp stream và độ tin cậy ở tầng riêng phía trên UDP |
| DNS truyền thống | UDP **và** TCP | Không thể kết luận “DNS chỉ dùng UDP”; còn có DoT, DoH theo cách triển khai khác |
| SSH | TCP | SSH bổ sung xác thực, mã hóa và kênh logic trên kết nối TCP |
| WebSocket | Thường chạy qua kết nối HTTP được nâng cấp trên TCP/TLS; có các cơ chế mở rộng với HTTP/2/3 | WebSocket định nghĩa message framing và tương tác hai chiều |
| gRPC Java thông dụng | HTTP/2 trên transport tương ứng (phổ biến là TCP/TLS) | Stub/RPC là API cấp cao; có thể dùng Netty làm nền |
| Giao thức nhị phân riêng | TCP hoặc UDP tùy thiết kế | Ứng dụng tự định nghĩa framing, message type và độ tin cậy cần thiết |

### TLS và QUIC nằm ở đâu?

Đây là hai nguồn nhầm lẫn phổ biến:

- **TLS** bảo vệ dữ liệu bằng mã hóa và xác thực các bên theo cấu hình. Ở mô hình HTTPS chạy trên TCP, TLS nằm **giữa HTTP và TCP**. TCP tự nó không cung cấp TLS, còn bật TLS không thay đổi việc HTTP là giao thức ứng dụng.
- **QUIC** chạy trên UDP nhưng cung cấp những khả năng của transport như kết nối bảo mật, stream, truyền lại, kiểm soát luồng và điều khiển nghẽn. QUIC tích hợp TLS 1.3 trong cơ chế bắt tay và bảo vệ dữ liệu của chính QUIC; không nên hình dung HTTP/3 như “HTTP/2 + TLS thông thường + TCP”. HTTP/3 sử dụng QUIC.

Có thể biểu diễn hai đường đi:

~~~text
HTTP/2  -> TLS (HTTPS) -> TCP -> IP
HTTP/3  -> QUIC (tích hợp TLS 1.3) -> UDP -> IP
~~~

Vì có nhiều giao thức và công nghệ triển khai ở vị trí trung gian, mục tiêu của mô hình phân tầng là **hiểu trách nhiệm**, không gán cứng mọi sản phẩm vào duy nhất một ô.

## 7. Liên hệ trực tiếp khi lập trình Netty

Netty là framework mạng hướng sự kiện. Khi dùng Netty để viết client/server bất đồng bộ, ta thường tách hai phần:

- **Transport và event loop:** loại `Channel` (TCP/UDP), kết nối, đăng ký I/O, đọc/ghi, vòng đời và backpressure.
- **Pipeline và protocol handler:** biến bytes/datagrams thành message ứng dụng, xác thực cấu trúc và thực hiện logic nghiệp vụ.

### 7.1. TCP channel cung cấp byte stream, decoder cung cấp message

Với Netty 4.x, hai lớp thường gặp:

- `NioServerSocketChannel`: nhận các kết nối TCP cho server.
- `NioSocketChannel`: channel cho một kết nối TCP đã được nhận hoặc mở từ client.

Khi channel đọc dữ liệu, ta thường nhận `ByteBuf`. Một lần `channelRead` **không tương đương** với một message ứng dụng; cần decoder phân khung trước khi xử lý.

Ví dụ giao thức tự thiết kế:

~~~text
Message:
[4 byte big-endian length = 4][4 byte UTF-8 "PING"]

Truyền qua TCP:
Lần đọc 1: [00 00 00 04 50 49]    (length + "PI")
Lần đọc 2: [4E 47]                ("NG")
~~~

Bộ giải mã cần chờ đủ bốn byte của nội dung rồi mới phát một message `PING`. Đối với Netty, `LengthFieldBasedFrameDecoder` có thể làm phần việc này.

### 7.2. Ví dụ Netty: nhận một message bị chia qua nhiều lần đọc

Đoạn sau minh họa bằng `EmbeddedChannel` để kiểm thử pipeline mà không tạo socket thật. Ví dụ sử dụng API Netty 4.x; các module Netty cần có mặt trong classpath.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;

public final class TcpFrameExample {
    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel(
            // maxFrameLength, lengthFieldOffset, lengthFieldLength,
            // lengthAdjustment, initialBytesToStrip
            new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4),
            new StringDecoder(StandardCharsets.UTF_8)
        );

        try {
            ByteBuf first = Unpooled.buffer();
            first.writeInt(4); // Nội dung dài 4 byte.
            first.writeBytes(new byte[] {'P', 'I'});
            channel.writeInbound(first);

            String premature = channel.readInbound();
            System.out.println(premature); // null: chưa có frame hoàn chỉnh.

            channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {'N', 'G'})
            );

            String message = channel.readInbound();
            System.out.println(message); // PING
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Trong cấu hình trên:

1. Tiền tố dài 4 byte ở offset 0; giá trị tiền tố là độ dài **payload**, không bao gồm chính tiền tố.
2. `initialBytesToStrip = 4` loại bỏ 4 byte độ dài trước khi chuyển frame cho `StringDecoder`.
3. Decoder ghép các mảnh đến từ các lần nhận khác nhau. Ứng dụng thấy `PING` **chỉ khi** đủ frame.
4. `EmbeddedChannel` xác minh hành vi codec/pipeline, **không mô phỏng đầy đủ cơ chế truyền lại hay điều khiển nghẽn của TCP**.
5. `ByteBuf` có thể dùng reference counting; ví dụ để decoder và `EmbeddedChannel` quản lý ownership của đầu vào theo chuỗi handler, sau cùng dọn các thông điệp tồn đọng bằng `finishAndReleaseAll()`.

Nếu dùng raw `SocketChannel` của Java NIO, nhóm phải tự lưu dữ liệu dở dang, đọc tiền tố, kiểm tra chiều dài, ghép payload và kiểm soát bộ nhớ của mỗi kết nối. Netty giúp tổ chức phần việc này qua decoder và pipeline; giao thức tiền tố độ dài vẫn do ứng dụng lựa chọn.

### 7.3. UDP channel giao nhận datagram, parser hiểu nội dung

Với Netty UDP, có thể dùng `Bootstrap` kết hợp `NioDatagramChannel`. Trong pipeline, handler có thể xử lý từng `DatagramPacket`:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;
import java.nio.charset.StandardCharsets;

public final class UdpAckHandler
        extends SimpleChannelInboundHandler<DatagramPacket> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {
        // Giải mã nội dung theo quy ước ứng dụng tự đặt.
        String request =
            packet.content().toString(StandardCharsets.UTF_8);

        ByteBuf payload = Unpooled.copiedBuffer(
            "ACK:" + request, StandardCharsets.UTF_8
        );

        ctx.writeAndFlush(
            new DatagramPacket(payload, packet.sender())
        );
    }
}
~~~

Đây là **handler minh họa**, cần gắn vào pipeline của UDP channel thích hợp mới hoạt động. Nó trả lại một datagram có nội dung `ACK:...` cho địa chỉ gửi, nhưng **không** tạo ra độ tin cậy tự động: response có thể bị mất, lặp hoặc đến sai thứ tự. Nếu đây là giao thức thật, ứng dụng cần giới hạn kích thước dữ liệu, kiểm tra nguồn gửi, chống lạm dụng, xác định request ID và quy tắc retry nếu cần.

Ở đây `SimpleChannelInboundHandler<DatagramPacket>` mặc định tự giải phóng message inbound sau khi `channelRead0()` hoàn tất. Handler chỉ đọc nội dung trong thời gian xử lý; buffer phản hồi là đối tượng mới được trao cho pipeline khi gọi `writeAndFlush()`.

### 7.4. Netty có thể triển khai cả giao thức chuẩn lẫn giao thức riêng

Nếu server sử dụng HTTP trên Netty, pipeline có thể có HTTP codec như `HttpServerCodec` và các handler tương ứng. Khi đó:

~~~text
NioServerSocketChannel (server TCP)
   |
NioSocketChannel (mỗi kết nối TCP)
   |
[SslHandler nếu HTTPS]
   |
HttpServerCodec / xử lý aggregation, framing theo HTTP
   |
HTTP handler nghiệp vụ (request -> response)
~~~

Trong pipeline này, **TCP** chuyển byte, **TLS** bảo vệ phiên trao đổi khi được bật, **HTTP codec** parse thông điệp HTTP và handler nghiệp vụ xử lý request. Việc chọn `NioSocketChannel` không tự động biến byte thành `HttpRequest`: cần thêm codec và cấu hình phù hợp.

Không nên sao chép cấu hình TCP/HTTP sang UDP channel và kỳ vọng vận hành được. Kiểu channel, kiểu message inbound/outbound, đặc tính message framing và cách xử lý lỗi đều khác nhau.

## 8. Những nhầm lẫn thường gặp

### Nhầm lẫn 1: “Dùng TCP thì không cần thiết kế cấu trúc message”

Sai. TCP không giữ ranh giới giữa các lần ghi. Một protocol TCP tự thiết kế vẫn cần framing, encoding, version và kiểm tra giới hạn. Nếu dùng `LengthFieldBasedFrameDecoder`, phải kiểm tra kích thước frame tối đa và cách tính trường độ dài để tránh đọc/giữ dữ liệu quá mức.

### Nhầm lẫn 2: “UDP không có kết nối nên mọi ứng dụng UDP đều không có session”

Sai. UDP không có kết nối theo mô hình TCP, nhưng giao thức ứng dụng vẫn có thể tự xây **session**, token, sequence number, timer, cơ chế chống trùng lặp hay trạng thái theo peer.

### Nhầm lẫn 3: “HTTP là giao thức truyền tải vì nó truyền dữ liệu”

Sai. HTTP là giao thức ứng dụng. Nó định nghĩa method, path, header, status và nội dung trao đổi; phần vận chuyển có thể là TCP (HTTP/1.1, HTTP/2) hoặc QUIC trên UDP (HTTP/3).

### Nhầm lẫn 4: “Chỉ cần TCP ACK là đủ xác nhận nghiệp vụ”

Sai. TCP ACK và response `200 OK` hoặc message `ORDER_COMMITTED` chứng minh những điều khác nhau. Với nghiệp vụ cần tránh trùng lặp, cần thiết kế idempotency key, mã giao dịch, retry timeout và trạng thái commit phù hợp.

### Nhầm lẫn 5: “Netty tự xử lý backpressure cho mọi bài toán”

Chưa đủ. TCP có flow control ở tầng truyền tải; Netty có `Channel.isWritable()`, `channelWritabilityChanged()` và write-buffer watermarks để ứng dụng biết channel đang chịu áp lực ghi. Ứng dụng vẫn phải quyết định giảm tốc đầu vào, giới hạn queue, phân luồng việc nặng và chính sách xử lý khi quá tải. Ở UDP, bản thân UDP không cung cấp flow control như TCP.

### Nhầm lẫn 6: “Giao thức ứng dụng quyết định socket có chặn hay không”

Sai. HTTP hay giao thức riêng mô tả ngữ nghĩa message; socket blocking, non-blocking hay mô hình `EventLoop` là lựa chọn triển khai I/O. Netty cho phép lập trình bất đồng bộ trên các transport và codec phù hợp. Handler không được vô tình chặn event loop bằng I/O đồng bộ lâu hoặc công việc nặng.

### Nhầm lẫn 7: “Có TCP hoặc UDP thì dữ liệu mặc nhiên được mã hóa”

Sai. TCP và UDP cơ bản không mã hóa nội dung payload. Khi cần bảo mật, thiết kế thêm lớp bảo vệ phù hợp, chẳng hạn TLS cho TCP, DTLS cho các tình huống UDP tương ứng hoặc QUIC có tích hợp cơ chế bảo mật của nó. Việc cấu hình trust, certificate, xác thực và phân quyền vẫn phải được kiểm tra riêng.

## 9. Chọn transport và thiết kế giao thức thế nào?

Xét hai yêu cầu khác nhau:

**Tình huống A — Gateway thiết bị gửi dữ liệu nhị phân có thứ tự.** Thiết bị mở TCP connection và gửi message theo mẫu `[length][type][payload]`. Có thể dùng Netty `NioServerSocketChannel`, frame decoder, codec, handler nghiệp vụ và cơ chế quản lý `ByteBuf`. Nếu message cần được xử lý đúng một lần ở nghiệp vụ, việc có TCP chưa đủ: cần request ID, kết quả xử lý, idempotency và cơ chế khôi phục.

**Tình huống B — Thiết bị gửi bản tin vị trí độc lập mỗi giây.** Nếu mất một bản tin cũ là chấp nhận được và điều kiện mạng cho phép, UDP có thể phù hợp. Có thể dùng `NioDatagramChannel` và parser datagram; ứng dụng tự xử lý timestamp, sequence number, nguồn gửi, giới hạn kích thước và chính sách bỏ gói cũ. Nếu phải nhận đủ tất cả bản tin, cần bổ sung độ tin cậy ở tầng trên hoặc chọn cơ chế truyền tải phù hợp hơn.

Trước khi thiết kế, nên trả lời theo thứ tự:

1. **Dữ liệu là byte stream hay các datagram độc lập?** Có cần bảo đảm thứ tự và độ tin cậy không?
2. **Một thông điệp ứng dụng gồm những gì?** Framing, schema, mã lệnh, version, encoding và giới hạn kích thước ra sao?
3. **Thành công được định nghĩa ở tầng nào?** Đã gửi vào socket, peer đã nhận byte, hay server đã xử lý và commit?
4. **Ai quản lý timeout và retry?** Chỉ transport, hay có retry nghiệp vụ, idempotency và chống trùng lặp?
5. **Phải xử lý bảo mật và tải như thế nào?** TLS/QUIC, xác thực, giới hạn tài nguyên, backpressure và tránh chặn event loop?

## 10. Tự kiểm tra

**Câu 1.** Client ghi hai message 100 byte qua TCP; server có chắc nhận đúng hai lần `read()`, mỗi lần 100 byte?

**Không.** TCP cung cấp luồng byte, không giữ ranh giới ghi của ứng dụng. Cần decoder/framing.

**Câu 2.** Một ứng dụng dùng UDP nhưng có sequence number, retry và ACK do ứng dụng định nghĩa. Nó có còn dùng UDP không?

**Có.** UDP vẫn là transport bên dưới. Những khả năng bổ sung thuộc logic của giao thức đặt trên UDP.

**Câu 3.** Truy cập HTTPS bằng HTTP/2 có phải HTTP là giao thức truyền tải không?

**Không.** HTTP/2 là giao thức ứng dụng, thường chạy trên TLS rồi TCP. TLS bảo vệ trao đổi; TCP vận chuyển byte.

**Câu 4.** Khi viết Netty TCP server, dùng `NioSocketChannel` đã đủ để nhận `HttpRequest` chưa?

**Chưa.** Cần HTTP decoder/codec phù hợp trong pipeline. Channel cung cấp kết nối và sự kiện I/O, codec cung cấp thông điệp HTTP.

**Câu 5.** TCP đã báo ghi thành công, có thể kết luận đơn hàng đã được lưu vào database ở server?

**Không.** Trạng thái ghi ở tầng I/O không tương đương xác nhận xử lý nghiệp vụ. Cần phản hồi ứng dụng và thiết kế retry/idempotency đúng yêu cầu.

**Ghi nhớ:** **Giao thức truyền tải quy định cách dữ liệu đi giữa các endpoint; giao thức ứng dụng quy định cách hai bên hiểu và xử lý dữ liệu đó.** Trong Netty, channel/event loop và transport giải quyết đường đi của dữ liệu, còn decoder/encoder và handler triển khai quy tắc message cùng nghiệp vụ. Phân biệt rõ hai tầng giúp tránh lỗi framing TCP, hiểu đúng tính chất UDP và thiết kế hệ thống bất đồng bộ đáng tin cậy, an toàn hơn.

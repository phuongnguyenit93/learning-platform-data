# Khoanh vùng lỗi ở DNS, TCP, TLS, codec hay nghiệp vụ

Khi một client Netty không kết nối được hoặc gửi request nhưng không nhận được response, nguyên nhân có thể nằm ở nhiều lớp khác nhau. DNS có thể không phân giải được tên máy; TCP có thể không thiết lập được kết nối; TLS có thể từ chối chứng thư; codec có thể ghép sai frame; hoặc thông điệp đã đến handler nhưng bị nghiệp vụ từ chối hay chờ một dịch vụ phía sau quá lâu.

Các lớp này nối tiếp nhau. Vì vậy, cách chẩn đoán hiệu quả là tìm **bước đầu tiên không hoàn thành**, dựa trên bằng chứng tại từng ranh giới. Một thông báo lỗi ở lớp trên đôi khi chỉ là hậu quả của lỗi ở lớp dưới. Ví dụ, codec báo thiếu dữ liệu có thể do peer đóng kết nối giữa frame; request nghiệp vụ hết hạn có thể do event loop bị chặn; lỗi TLS có thể thực chất là client đang kết nối nhầm cổng plaintext.

## 1. Nhìn request như một chuỗi bước

Một kết nối TCP có TLS thường đi qua chuỗi sau:

~~~mermaid
flowchart TD
    A["Tên máy và cổng"] --> B{"DNS phân giải được?"}
    B -- "Không" --> BD["Kiểm tra DNS, resolver, mạng và cấu hình tên"]
    B -- "Có" --> C{"TCP connect thành công?"}
    C -- "Không" --> CD["Kiểm tra listener, firewall, route và timeout"]
    C -- "Có" --> D{"TLS handshake thành công?"}
    D -- "Không" --> DD["Kiểm tra certificate, hostname, SNI, protocol và mTLS"]
    D -- "Có" --> E{"Frame và message decode đúng?"}
    E -- "Không" --> ED["Kiểm tra framing, codec, thứ tự pipeline và ByteBuf"]
    E -- "Có" --> F{"Handler nghiệp vụ xử lý xong?"}
    F -- "Không" --> FD["Kiểm tra validation, auth, state và dependency"]
    F -- "Có" --> G["Theo dõi encode response và ghi dữ liệu ra socket"]
~~~

Không phải ứng dụng nào cũng dùng TLS hoặc DNS hostname. Với kết nối IP trực tiếp, có thể bỏ qua bước DNS; với giao thức plaintext, bỏ qua TLS. Hãy điều chỉnh chuỗi theo cấu hình thực tế.

Các mốc Netty cần phân biệt:

| Mốc | Bằng chứng | Điều mốc đó xác nhận |
|---|---|---|
| Resolve hoàn tất | Có địa chỉ IP đã phân giải hoặc resolver future thành công | Tên máy đã được ánh xạ thành địa chỉ |
| Connect future thành công, channelActive được gọi | Channel đã kết nối | TCP đã thiết lập; chưa xác nhận TLS hay nghiệp vụ |
| SslHandler.handshakeFuture() thành công | TLS handshake hoàn tất | Hai đầu đã thương lượng TLS theo cấu hình hiện tại |
| Decoder tạo được message | Có object message hợp lệ | Frame và codec đã xử lý dữ liệu đầu vào |
| Handler nghiệp vụ hoàn tất | Có log hoặc metric theo request ID | Logic ứng dụng đã xử lý request đến một mốc xác định |
| Write future thành công | Future của thao tác write thành công | Netty đã xử lý thao tác ghi; không chứng minh peer đã nhận hoặc xử lý message |

Điểm cuối rất quan trọng: writeAndFlush() hoàn tất không đồng nghĩa server đã xử lý request. Muốn xác nhận kết quả đầu cuối, giao thức cần response, acknowledgement hoặc một tín hiệu nghiệp vụ tương ứng.

## 2. Thu thập bằng chứng trước khi thay đổi cấu hình

Với mỗi lần thử, ghi lại thời điểm và các thông tin đủ để ghép các log thuộc cùng một kết nối:

- Địa chỉ đích ban đầu, hostname, port và các IP resolver trả về.
- Địa chỉ local và remote của channel, channel ID, trạng thái active/inactive.
- Thời điểm bắt đầu resolve, connect, TLS handshake, gửi request và nhận response.
- Request ID hoặc correlation ID; loại message và kích thước message.
- Tên handler trong pipeline, exception đầy đủ cùng chuỗi cause.
- Phiên bản ứng dụng, Netty, JDK, cấu hình TLS và môi trường chạy như máy chủ, container hoặc pod.

Ghi exception cùng stack trace thay vì chỉ ghi cause.getMessage(). Một exception bọc bên ngoài có thể che nguyên nhân gốc. Đồng thời tránh ghi token, mật khẩu, private key, session cookie hoặc payload có dữ liệu cá nhân. Thường chỉ cần request ID, loại message, kích thước, mã kết quả và một số trường đã được phép ghi log.

Tách thời gian chờ theo từng giai đoạn:

| Timeout | Đang đo điều gì? | Ví dụ nguyên nhân |
|---|---|---|
| DNS | Thời gian phân giải tên | Resolver không phản hồi, cấu hình DNS sai |
| TCP connect | Thời gian bắt tay TCP | Server không nghe cổng, firewall drop gói |
| TLS handshake | Thời gian thương lượng TLS | Peer không phản hồi, xác thực chứng thư thất bại |
| Request/response | Thời gian xử lý một request | Handler chậm, queue đầy, dependency bị treo |
| Idle/read | Thời gian không có dữ liệu theo chính sách kết nối | Peer mất kết nối, keepalive ứng dụng không hoạt động |

CONNECT_TIMEOUT_MILLIS của Netty giới hạn giai đoạn thiết lập kết nối TCP. Nó không phải timeout tổng cho DNS, TLS và xử lý nghiệp vụ. Hãy cấu hình và quan sát từng khoảng thời gian riêng để tránh kết luận sai từ một con số timeout chung.

## 3. Khoanh vùng DNS

### Dấu hiệu

Các lỗi thường gặp gồm UnknownHostException, UnresolvedAddressException, lỗi resolver hoặc timeout khi truy vấn DNS. Nếu kết nối bằng IP thành công nhưng bằng hostname thất bại, DNS là một nghi vấn mạnh. Tuy nhiên, kết nối bằng IP có thể thay đổi hành vi SNI và xác minh hostname của TLS, vì vậy phép thử này chỉ giúp cô lập DNS; nó không thay thế kiểm tra TLS với hostname thật.

### Kiểm tra

Chạy lệnh trong đúng môi trường mà ứng dụng chạy. Kết quả trên máy phát triển không đại diện cho DNS trong container hoặc pod.

Trên Windows:

~~~powershell
Resolve-DnsName api.example.internal
Test-NetConnection api.example.internal -Port 8443
~~~

Trên Linux:

~~~bash
getent ahosts api.example.internal
dig +time=2 +tries=1 api.example.internal A
dig +time=2 +tries=1 api.example.internal AAAA
~~~

Đối chiếu các điểm sau:

1. Tên máy có đúng chính tả, suffix và search domain không?
2. Resolver đang dùng có phải DNS server dành cho mạng hiện tại không?
3. Bản ghi A và AAAA có trỏ đến địa chỉ phù hợp không? Một môi trường có thể truy cập IPv4 nhưng không có route IPv6, hoặc ngược lại.
4. Có khác biệt giữa máy host và container về /etc/resolv.conf, DNS policy, VPN hoặc split-horizon DNS không?
5. Bản ghi vừa thay đổi có còn bị cache theo TTL ở resolver hoặc trong tiến trình không?
6. DNS có trả về nhiều địa chỉ nhưng chỉ một số địa chỉ có thể truy cập không?

Nếu kết nối đến một IP cụ thể hoạt động, hãy so sánh IP đó với toàn bộ kết quả phân giải. Không nên khắc phục lâu dài bằng cách hard-code IP: cách này bỏ qua cân bằng tải, thay đổi hạ tầng và cơ chế failover.

### DNS trong ứng dụng Netty

Phân biệt việc gọi API phân giải tên đồng bộ với resolver mà Netty sử dụng. Không gọi thao tác có thể chặn như InetAddress.getByName() trực tiếp trên event loop. Nếu cần phân giải DNS bất đồng bộ và kiểm soát resolver, có thể cấu hình DnsAddressResolverGroup từ module netty-resolver-dns thông qua Bootstrap.resolver(...). Cấu hình cần phù hợp với phiên bản Netty, DNS server và chính sách mạng của môi trường.

Khi log lỗi connect, ghi rõ hostname ban đầu và exception gốc. Một connect future thất bại có thể thất bại trong giai đoạn resolve hoặc trong giai đoạn mở TCP socket; chỉ ghi “connect failed” sẽ không đủ để phân biệt hai trường hợp.

## 4. Khoanh vùng TCP

### Phân biệt các kiểu lỗi

| Dấu hiệu | Ý nghĩa thường gặp | Hướng kiểm tra |
|---|---|---|
| Connection refused | Đích có thể truy cập nhưng không có listener phù hợp hoặc thiết bị đích chủ động từ chối | Server có bind đúng IP/port không; service đã listen chưa |
| Connect timeout | Không nhận được phản hồi bắt tay trong thời hạn | Firewall, security group, route, NAT, server quá tải hoặc gói bị drop |
| NoRouteToHostException | Hệ điều hành không tìm được đường đi hoặc nhận tín hiệu unreachable | Route, subnet, gateway, network policy |
| Connection reset | Kết nối bị reset bởi peer hoặc thiết bị trung gian | Server đóng socket, proxy/load balancer, protocol mismatch |
| Kết nối thành công rồi đóng ngay | TCP đã thiết lập nhưng peer đóng sau đó | TLS, protocol, chính sách server, idle timeout hoặc lỗi ứng dụng |

Các thông báo trên là manh mối, không phải kết luận tuyệt đối. Firewall có thể trả RST hoặc âm thầm drop gói; proxy cũng có thể tạo ra lỗi giống như lỗi từ server.

### Kiểm tra từ client đến server

Trên Windows:

~~~powershell
Test-NetConnection 10.20.30.40 -Port 8443 -InformationLevel Detailed
~~~

Trên Linux:

~~~bash
nc -vz -w 3 10.20.30.40 8443
ip route get 10.20.30.40
~~~

Ở phía server, xác nhận tiến trình đang listen trên đúng địa chỉ và port. Ví dụ trên Linux:

~~~bash
ss -lntp
~~~

Một service chỉ bind vào 127.0.0.1 sẽ không nhận kết nối từ máy khác qua địa chỉ mạng. Cũng cần kiểm tra port thực tế sau khi cấu hình được nạp, firewall của host, network policy, security group, load balancer và NAT.

Nếu có quyền quan sát mạng, packet capture giúp xác định gói SYN có rời client hay không, server có trả SYN-ACK hoặc RST không, và kết nối bị reset ở thời điểm nào. Dùng bộ lọc hẹp theo IP và port để tránh thu thập lưu lượng không liên quan.

### Đọc trạng thái trong Netty

Bootstrap.connect(...) trả về ChannelFuture. Chỉ khi future thành công mới có thể kết luận TCP connect đã hoàn tất:

~~~java
bootstrap
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
    .connect(host, port)
    .addListener((ChannelFutureListener) future -> {
        if (future.isSuccess()) {
            log.info("TCP connected: channel={}, remote={}",
                future.channel().id().asShortText(),
                future.channel().remoteAddress());
        } else {
            log.warn("TCP connect failed: host={}, port={}",
                host, port, future.cause());
        }
    });
~~~

Đoạn code trên chỉ minh họa timeout và log kết quả TCP. Nếu cần timeout riêng cho DNS, TLS hoặc request, hãy đo và xử lý ở các giai đoạn tương ứng. Không dùng future.sync() hoặc await() trên event loop vì việc chờ đồng bộ có thể chặn chính thread cần xử lý I/O.

SO_KEEPALIVE có thể giúp hệ điều hành phát hiện một số kết nối TCP chết trong thời gian dài, nhưng không sửa được DNS sai, firewall chặn, server không listen hoặc request nghiệp vụ bị treo. Keepalive TCP cũng khác heartbeat ở tầng ứng dụng.

## 5. Khoanh vùng TLS

Nếu TCP connect thành công nhưng channel đóng trong lúc bắt tay, hãy kiểm tra TLS. Những dấu hiệu thường gặp là SSLHandshakeException, SSLException, lỗi xác thực certificate hoặc NotSslRecordException.

NotSslRecordException thường gợi ý rằng dữ liệu nhận được không phải TLS record hợp lệ: có thể client kết nối nhầm cổng plaintext, server đang chạy giao thức khác, hoặc hai đầu cấu hình TLS không thống nhất. Đừng vội thay truststore khi chưa xác nhận đúng endpoint và đúng protocol.

### Các điểm cần kiểm tra

- Certificate còn hạn, chuỗi certificate đầy đủ và CA gốc có nằm trong truststore được ứng dụng sử dụng không?
- Hostname mà client kết nối có khớp SAN của certificate không? Kết nối bằng IP yêu cầu certificate có SAN dạng IP tương ứng nếu chính sách xác minh hostname được bật.
- SNI có gửi đúng hostname khi server dùng virtual hosting không?
- Hai đầu có giao thức TLS và cipher suite chung không?
- Server có yêu cầu mutual TLS (mTLS) không? Nếu có, client đã nạp đúng certificate và private key chưa?
- Đồng hồ hệ thống có sai lệch khiến certificate bị xem là chưa có hiệu lực hoặc đã hết hạn không?
- Có proxy hoặc load balancer kết thúc TLS ở giữa đường truyền không? Certificate cần kiểm tra là certificate tại điểm TLS thực tế.

Có thể kiểm tra endpoint TLS bằng OpenSSL:

~~~bash
openssl s_client -connect api.example.internal:8443 \
  -servername api.example.internal -showcerts
~~~

Lệnh này giúp quan sát handshake, SNI và certificate server gửi. Để kiểm tra hostname và xác thực chain, dùng các tùy chọn xác minh phù hợp với phiên bản OpenSSL và CA bundle của môi trường, chẳng hạn -verify_return_error và -verify_hostname. Với mTLS, cần cung cấp certificate và key client theo cấu hình kiểm thử được phép.

### Kiểm tra SslHandler và thứ tự pipeline

Với kết nối TLS, SslHandler phải nằm trước các frame decoder và codec nghiệp vụ theo chiều inbound, để dữ liệu được giải mã TLS trước khi chuyển thành frame. Có thể theo dõi riêng handshake future:

~~~java
SslHandler sslHandler =
    sslContext.newHandler(channel.alloc(), host, port);

channel.pipeline().addLast("tls", sslHandler);
sslHandler.handshakeFuture().addListener(future -> {
    if (future.isSuccess()) {
        log.info("TLS handshake completed: channel={}",
            channel.id().asShortText());
    } else {
        log.warn("TLS handshake failed: channel={}",
            channel.id().asShortText(), future.cause());
    }
});
~~~

Đoạn code giả định sslContext, host, port và channel đã được chuẩn bị trong lúc khởi tạo pipeline. Hãy đăng ký handler trước khi channel bắt đầu trao đổi dữ liệu ứng dụng. Với client, cần cấu hình xác minh hostname theo chính sách bảo mật; việc mã hóa thành công không tự chứng minh server là đúng hostname. Không tắt kiểm tra certificate hoặc hostname để “sửa nhanh” lỗi trong production.

## 6. Khoanh vùng frame và codec

TCP cung cấp một luồng byte. Một lần channelRead không tương ứng với một message ứng dụng: một message có thể đến qua nhiều lần đọc, và nhiều message có thể nằm trong cùng một lần đọc. Vì vậy, decoder phải xử lý framing trước khi giải mã cấu trúc message.

### Kiểm tra framing

Với giao thức dùng trường độ dài ở đầu frame, cần xác nhận:

1. Vị trí và kích thước trường length có đúng không?
2. Length biểu diễn số byte payload hay tổng kích thước frame?
3. Có bao gồm chính trường length trong giá trị hay không?
4. Byte order là big-endian hay little-endian?
5. Giá trị length tối đa có được giới hạn để chống frame quá lớn không?
6. Decoder có xử lý trường hợp header hoặc payload mới đến một phần không?

Ví dụ, nếu bốn byte đầu là độ dài payload, frame decoder có thể được cấu hình như sau:

~~~java
pipeline.addLast("frameDecoder",
    new LengthFieldBasedFrameDecoder(
        1_048_576, // kích thước frame tối đa
        0,         // offset của trường length
        4,         // độ rộng trường length
        0,         // length không tính thêm header
        4          // bỏ bốn byte header khỏi frame đầu ra
    ));
~~~

Ví dụ này giả định trường length là số byte payload, không bao gồm bốn byte header. Nếu giao thức định nghĩa length bao gồm cả header, lengthAdjustment phải được điều chỉnh tương ứng. Cấu hình decoder phải xuất phát từ đặc tả wire format thực tế.

### Kiểm tra thứ tự pipeline

Inbound event đi từ đầu pipeline đến cuối pipeline. Outbound event đi theo chiều ngược lại, từ cuối về đầu. Với giao thức TLS có length field, decoder và encoder, một pipeline thường có dạng:

~~~java
pipeline.addLast("tls", sslHandler);
pipeline.addLast("frameDecoder", frameDecoder);
pipeline.addLast("messageDecoder", messageDecoder);
pipeline.addLast("messageEncoder", messageEncoder);
pipeline.addLast("business", businessHandler);
~~~

Theo chiều inbound, dữ liệu được TLS giải mã, tách frame, giải mã message rồi chuyển đến handler nghiệp vụ. Khi handler nghiệp vụ gọi write từ context của nó, outbound đi ngược qua encoder rồi TLS trước khi ra socket. Nếu thay đổi vị trí handler, hãy lần theo cả hai chiều; một pipeline có thể đọc được nhưng ghi sai hoặc ngược lại.

### Kiểm tra ByteBuf và quyền sở hữu bộ nhớ

Các lỗi codec thường đến từ việc đọc sai chỉ số hoặc quản lý reference count không đúng:

- Dùng readInt() hoặc readBytes() khi chưa đủ dữ liệu sẽ làm decoder lỗi; kiểm tra readableBytes() trước khi đọc.
- Không nhầm readerIndex, writerIndex và capacity. Chỉ vùng từ reader index đến writer index là dữ liệu có thể đọc.
- ByteToMessageDecoder quản lý cumulation để chờ các phần dữ liệu tiếp theo. Không giả định toàn bộ frame có mặt trong một lần gọi decode.
- Khi chuyển một ByteBuf qua ranh giới sở hữu, hiểu rõ handler nào chịu trách nhiệm release. Các decoder dạng MessageToMessageDecoder tự release message đầu vào sau khi decode; nếu giữ lại dữ liệu đầu vào, cần retain đúng cách.
- Không chia sẻ một decoder có state theo channel giữa nhiều channel nếu handler không được thiết kế để share.
- Kiểm tra charset, byte order, phiên bản protocol, enum chưa biết và trường optional.

Các exception như CorruptedFrameException, TooLongFrameException hoặc DecoderException giúp khoanh vùng, nhưng cần ghi thêm channel, tên decoder, kích thước frame và vị trí xử lý. Tránh ghi toàn bộ payload nếu dữ liệu có thể chứa bí mật.

### Kiểm thử codec độc lập

EmbeddedChannel cho phép kiểm tra decoder và encoder mà không cần mở socket:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(1_048_576, 0, 4, 0, 4),
    new MyMessageDecoder()
);

channel.writeInbound(Unpooled.wrappedBuffer(frameBytes));
MyMessage message = channel.readInbound();

// Assert các trường của message theo wire format.
channel.finishAndReleaseAll();
~~~

Test nên bao gồm frame hoàn chỉnh, header đến từng phần, payload đến từng phần, nhiều frame ghép chung, length bằng 0, length âm nếu kiểu biểu diễn cho phép, length vượt giới hạn, dữ liệu sai phiên bản và frame bị cắt khi channel đóng. Khi test trả về ByteBuf hoặc object có ownership riêng, giải phóng tài nguyên đúng cách.

Nếu EmbeddedChannel test thành công nhưng kết nối thật thất bại, hãy kiểm tra TLS, transport, pipeline thực tế và khác biệt cấu hình giữa test với runtime.

## 7. Khoanh vùng handler nghiệp vụ

Khi decoder đã tạo được message đúng cấu trúc, lỗi có thể nằm ở ứng dụng. Hãy đặt log hoặc metric tại các ranh giới:

1. Message được decoder tạo ra.
2. Handler nhận message và xác định request ID.
3. Xác thực, phân quyền và validation hoàn tất.
4. Request được chuyển đến service hoặc dependency.
5. Dependency trả kết quả hoặc timeout.
6. Handler tạo response và gọi write.
7. Client nhận được response tương ứng.

Nếu log ở bước 1 có nhưng bước 2 không có, xem lại pipeline, loại message mà handler chấp nhận và exception xảy ra giữa hai handler. Nếu bước 4 có nhưng bước 5 không có, kiểm tra dependency, queue, timeout và thread thực thi. Nếu bước 6 có nhưng client không nhận response, tiếp tục kiểm tra write future, channel state, kết nối bị đóng và logic ghép response theo request ID.

Một nguyên nhân phổ biến là chạy thao tác blocking trên event loop, ví dụ truy vấn database đồng bộ, gọi HTTP đồng bộ, đọc file hoặc chờ lock. Một event loop phục vụ nhiều channel; một handler bị chặn có thể làm chậm tất cả channel gắn với loop đó. Đo thời gian thực thi handler và kiểm tra độ trễ event loop trước khi tăng số thread.

Với công việc blocking, có thể chuyển handler sang DefaultEventExecutorGroup bằng overload pipeline.addLast(executorGroup, name, handler). Cần đánh giá thứ tự xử lý, truy cập state dùng chung và thread safety trước khi chuyển. Việc offload không làm dependency nhanh hơn và cũng không thay thế timeout, giới hạn queue hoặc backpressure.

Kiểm tra thêm:

- Request có đúng phiên bản schema và loại message server hỗ trợ không?
- Authentication và authorization có phân biệt rõ lỗi credential, hết hạn token và thiếu quyền không?
- Handler có phụ thuộc state theo channel hoặc thứ tự message không?
- Queue có đầy, task có bị từ chối hoặc bị xử lý trùng không?
- Dependency có timeout, retry và giới hạn concurrency phù hợp không?
- Retry có thể tạo side effect lặp lại không? Nếu có, cần idempotency key hoặc cơ chế chống xử lý trùng.
- Response có giữ đúng request ID để client ghép với request ban đầu không?

Không xem mọi trường hợp client timeout là server không xử lý request. Server có thể đã hoàn tất nghiệp vụ nhưng response bị mất trên đường truyền hoặc client đóng channel trước khi đọc. Với thao tác có side effect, cần thiết kế retry an toàn thay vì gửi lại vô điều kiện.

## 8. Một handler quan sát vòng đời channel

Một handler quan sát nhỏ có thể giúp xác định channel đã active, inactive hoặc gặp exception ở thời điểm nào:

~~~java
public final class ConnectionTraceHandler extends ChannelDuplexHandler {

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        log.info("channel active: id={}, remote={}",
            ctx.channel().id().asShortText(),
            ctx.channel().remoteAddress());
        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        log.info("channel inactive: id={}, remote={}",
            ctx.channel().id().asShortText(),
            ctx.channel().remoteAddress());
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        log.error("channel error: id={}, remote={}, pipeline={}",
            ctx.channel().id().asShortText(),
            ctx.channel().remoteAddress(),
            ctx.pipeline().names(),
            cause);
        ctx.close();
    }
}
~~~

Đây là ví dụ cho chính sách đóng channel khi có exception chưa được xử lý; ứng dụng cần điều chỉnh theo giao thức và chính sách phục hồi của mình. Đặt handler ở vị trí phù hợp để nó quan sát được các event cần thiết. Không thêm nhiều handler log payload vào production khi chưa đánh giá chi phí và dữ liệu nhạy cảm.

## 9. Bảng định hướng nhanh

| Quan sát đầu tiên | Lớp cần kiểm tra trước | Bằng chứng tiếp theo |
|---|---|---|
| Hostname không ra IP | DNS | Kết quả resolver trong đúng container/pod, A/AAAA, DNS server |
| Có IP nhưng không mở được socket | TCP | Connect future, listener, firewall, route, packet capture |
| TCP active rồi đóng khi bắt tay | TLS hoặc protocol | Handshake future, certificate, SNI, cổng TLS/plaintext |
| TLS thành công nhưng decoder báo lỗi | Framing/codec | Byte stream, length field, byte order, pipeline, ByteBuf |
| Decoder tạo message nhưng request thất bại | Nghiệp vụ | Validation, auth, state, dependency và exception trong handler |
| Server xử lý xong nhưng client chờ | Response path | Request ID, write future, channel state, timeout và response decoder |
| Nhiều channel cùng chậm | Event loop hoặc tài nguyên dùng chung | Event loop lag, blocking task, queue, CPU, GC và dependency |

## 10. Quy trình xử lý một sự cố thực tế

Thực hiện theo thứ tự sau để mỗi phép thử loại trừ được một nhóm nguyên nhân:

1. **Ghi lại một lần lỗi có thể tái hiện.** Lấy hostname, port, thời điểm, request ID, exception đầy đủ và môi trường chạy.
2. **Xác nhận DNS.** Phân giải hostname từ đúng runtime; so sánh A/AAAA và kiểm tra resolver. Chỉ thử IP để cô lập DNS, vẫn giữ hostname đúng khi kiểm tra TLS.
3. **Xác nhận TCP.** Kiểm tra listener ở server, thử mở port từ client và đọc connect future. Phân biệt refused, timeout và unreachable.
4. **Xác nhận TLS.** Quan sát handshake future, kiểm tra certificate chain, SAN, SNI, protocol và mTLS. Giữ xác minh certificate/hostname bật.
5. **Xác nhận codec.** Kiểm tra frame bytes theo đặc tả, thứ tự pipeline, giới hạn frame và quyền sở hữu ByteBuf; tái hiện bằng EmbeddedChannel.
6. **Xác nhận nghiệp vụ.** Theo request ID qua validation, handler, dependency và response; đo thời gian từng đoạn.
7. **Kiểm tra chiều trả dữ liệu.** Theo outbound encoder, TLS, write future, channel close và decoder phía client.
8. **Chỉ thay đổi một yếu tố mỗi lần.** Ghi lại cấu hình trước/sau và lặp lại cùng phép thử để biết thay đổi nào tạo ra khác biệt.

Sau khi tìm được nguyên nhân, bổ sung một kiểm thử hoặc metric ở đúng ranh giới đã lỗi. Ví dụ: kiểm thử resolver cho hostname nội bộ, kiểm thử handshake với certificate test, EmbeddedChannel test cho frame bị chia nhỏ, hoặc metric thời gian xử lý handler. Nhờ vậy, lần sự cố sau có thể được phát hiện và khoanh vùng sớm hơn.

## 11. Những cách xử lý dễ làm sai lệch kết quả

- Tăng timeout ngay khi gặp lỗi mà chưa xác định giai đoạn nào hết hạn.
- Dùng IP cố định để né DNS rồi quên kiểm tra hostname, SNI và certificate.
- Tắt xác minh TLS để kết nối thành công, khiến client có thể tin nhầm server.
- Cho rằng một lần channelRead là một message hoàn chỉnh.
- Bỏ qua readerIndex, writerIndex hoặc reference count khi sửa decoder.
- Ghi toàn bộ payload để debug và vô tình lưu token hoặc dữ liệu nhạy cảm.
- Gọi thao tác blocking hoặc chờ future trên event loop.
- Retry request có side effect mà không có idempotency hoặc cơ chế chống trùng.
- Coi write future thành công là bằng chứng server đã xử lý request.

Chẩn đoán tốt cần nối được triệu chứng với một mốc quan sát cụ thể. Khi biết DNS đã phân giải, TCP đã active, TLS đã handshake, codec đã tạo message và handler đã xử lý đến đâu, phạm vi tìm kiếm sẽ thu hẹp rõ rệt. Cách làm này cũng tạo ra log, metric và kiểm thử có giá trị lâu dài cho cả client lẫn server Netty.

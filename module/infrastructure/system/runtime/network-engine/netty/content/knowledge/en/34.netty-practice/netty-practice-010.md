# Bảo vệ kết nối bằng TLS và kiểm chứng hostname

TLS bảo vệ dữ liệu khi truyền qua mạng bằng mã hóa, kiểm tra tính toàn vẹn và xác thực danh tính của đầu bên kia. Với một ứng dụng Netty, thêm SslHandler vào pipeline mới chỉ là một phần của cấu hình. Client còn phải tin cậy chuỗi chứng thư của server và xác minh chứng thư đó được cấp cho đúng hostname mà ứng dụng định kết nối.

Bài học này xây dựng một kết nối TCP an toàn bằng Netty 4.1 và Java 11 trở lên, giải thích cách cấu hình client/server, theo dõi TLS handshake, kiểm thử lỗi chứng thư và xử lý các lỗi thường gặp. Ví dụ dùng API JDK TLS để thể hiện rõ hostname verification; nếu ứng dụng chọn native OpenSSL provider, cần xác nhận phiên bản Netty/provider hỗ trợ cùng cơ chế xác minh endpoint trước khi triển khai.

## 1. Mục tiêu bảo vệ và các lớp xác minh

Một phiên TLS đã được cấu hình đúng cung cấp ba thuộc tính chính:

- **Bí mật:** dữ liệu ứng dụng được mã hóa trên đường truyền, hạn chế việc bên thứ ba đọc nội dung.
- **Toàn vẹn:** các bản ghi TLS được bảo vệ để phát hiện sửa đổi trái phép.
- **Xác thực peer:** client có thể xác minh server qua chứng thư số; server cũng có thể xác minh client khi dùng mutual TLS (mTLS).

TLS không thay thế xác thực người dùng, phân quyền nghiệp vụ hay kiểm tra dữ liệu đầu vào. Chứng thư hợp lệ cho api.example.com chứng minh peer sở hữu danh tính TLS tương ứng theo chuỗi tin cậy; nó không tự chứng minh người đang gọi API có quyền đọc một tài khoản cụ thể.

Khi xác minh server, client cần thực hiện hai phép kiểm tra độc lập:

| Phép kiểm tra | Câu hỏi cần trả lời | Thành phần thường thực hiện |
|---|---|---|
| Xác minh chuỗi chứng thư | Chứng thư có nối được tới CA tin cậy, còn hạn và phù hợp mục đích sử dụng không? | TrustManager |
| Kiểm chứng hostname | Chứng thư có đại diện cho đúng hostname mà client muốn kết nối không? | Endpoint identification của TLS engine |

Chỉ kiểm tra chuỗi chứng thư là chưa đủ. Một chứng thư hợp lệ của other.example.com vẫn có thể được một CA tin cậy ký, nhưng không được dùng để giả danh api.example.com. Ngược lại, chỉ so sánh hostname với một chuỗi trong chứng thư mà bỏ qua chuỗi tin cậy cũng không tạo ra xác thực an toàn.

Hostname thường được kiểm tra dựa trên trường **Subject Alternative Name (SAN)**. Với hostname DNS, chứng thư cần có SAN kiểu DNS phù hợp. Với địa chỉ IP, chứng thư cần có SAN kiểu IP tương ứng; SAN DNS chứa chuỗi 127.0.0.1 không thay thế cho SAN IP. Wildcard như *.example.com chỉ khớp theo quy tắc wildcard của TLS và không nên được hiểu là khớp mọi cấp tên miền.

## 2. TLS nằm ở đâu trong Netty pipeline?

Netty biểu diễn một kết nối bằng Channel và xử lý dữ liệu qua chuỗi ChannelHandler. SslContext giữ cấu hình TLS có thể tái sử dụng; mỗi kết nối cần một SslHandler riêng để quản lý trạng thái TLS, handshake và mã hóa/giải mã của channel đó.

Đặt SslHandler trước các handler xử lý giao thức ứng dụng:

- Dữ liệu inbound đi từ đầu pipeline tới cuối pipeline. SslHandler nhận các byte TLS đã mã hóa, xử lý bản ghi và chuyển plaintext tới frame decoder hoặc handler tiếp theo.
- Dữ liệu outbound đi ngược từ handler phát dữ liệu về phía đầu pipeline. Các encoder tạo dữ liệu giao thức ứng dụng, sau đó SslHandler mã hóa trước khi ghi xuống socket.

~~~mermaid
flowchart LR
    A["TCP socket"] -->|"TLS records"| B["SslHandler"]
    B -->|"plaintext"| C["Frame decoder"]
    C --> D["Application handler"]
    D -->|"application message"| E["Frame encoder"]
    E --> F["SslHandler"]
    F -->|"encrypted TLS records"| A
~~~

Vì vậy, một pipeline TCP thông thường có thứ tự:

1. SslHandler
2. Frame decoder và các decoder giao thức.
3. Encoder giao thức.
4. Handler nghiệp vụ.

Không tự giải mã TLS lần nữa trong handler ứng dụng. Sau SslHandler, các handler phía sau làm việc với dữ liệu plaintext theo giao thức ứng dụng. Quy tắc sở hữu ByteBuf vẫn áp dụng: release đúng một lần khi handler chịu trách nhiệm giải phóng; nếu chuyển buffer sang tác vụ bất đồng bộ sau khi callback kết thúc, phải quản lý reference count phù hợp.

## 3. Tạo TLS context cho client

Nên tạo SslContext một lần khi khởi tạo ứng dụng rồi dùng lại cho nhiều kết nối. Việc tạo context liên quan đến nạp chứng thư, khóa và cấu hình provider; không nên thực hiện lặp lại trong mỗi lần nhận request hoặc trên event loop.

Ví dụ sau sử dụng truststore mặc định của JVM. Trust manager sẽ kiểm tra chuỗi chứng thư server dựa trên các CA mà runtime tin cậy:

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

import java.security.KeyStore;
import javax.net.ssl.TrustManagerFactory;

TrustManagerFactory trustManagerFactory =
        TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());

// null yêu cầu provider sử dụng truststore mặc định của JVM.
trustManagerFactory.init((KeyStore) null);

SslContext clientSslContext = SslContextBuilder.forClient()
        .sslProvider(SslProvider.JDK)
        .trustManager(trustManagerFactory)
        .protocols("TLSv1.3", "TLSv1.2")
        .build();
~~~

Nếu hệ thống dùng CA nội bộ, nạp CA hoặc truststore do tổ chức quản lý và truyền vào trustManager(...). Không đưa chứng thư tùy tiện của một server vào truststore dùng chung nếu chưa xác định rõ mô hình tin cậy. Việc tin cậy một CA gốc có phạm vi rộng hơn việc tin cậy một chứng thư đơn lẻ.

Ví dụ trên giới hạn giao thức ở TLS 1.3 và TLS 1.2. Chỉ bật các phiên bản được JDK và provider đang chạy hỗ trợ. Trong môi trường sản xuất, ưu tiên cấu hình mặc định an toàn của provider cho cipher suite; chỉ tự chỉ định danh sách cipher khi có yêu cầu tương thích hoặc chính sách bảo mật đã được đánh giá.

## 4. Bật hostname verification cho từng kết nối

Khi tạo handler cho client, truyền hostname dịch vụ mà ứng dụng mong đợi. Đây là danh tính cần kiểm tra trong chứng thư. Nó có thể khác địa chỉ IP mà tầng mạng dùng để mở socket, chẳng hạn DNS được phân giải thành IP nội bộ.

Với JDK SSLEngine, đặt endpoint identification algorithm thành HTTPS để yêu cầu engine kiểm tra danh tính endpoint trong quá trình handshake:

~~~java
import io.netty.buffer.ByteBufAllocator;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;

import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLEngine;

static SslHandler newVerifiedClientHandler(
        SslContext context,
        ByteBufAllocator allocator,
        String expectedHost,
        int port) {

    // expectedHost là hostname dịch vụ cần xác minh,
    // không nhất thiết là IP mà socket đã kết nối tới.
    SslHandler sslHandler =
            context.newHandler(allocator, expectedHost, port);

    SSLEngine engine = sslHandler.engine();
    SSLParameters parameters = engine.getSSLParameters();

    // Bật kiểm chứng danh tính endpoint trong TLS handshake.
    parameters.setEndpointIdentificationAlgorithm("HTTPS");
    engine.setSSLParameters(parameters);

    return sslHandler;
}
~~~

Đặt endpoint identification trước khi channel bắt đầu handshake. Trong ví dụ này, SslProvider.JDK giúp hành vi dựa trực tiếp trên cơ chế endpoint identification của JSSE. Nếu chuyển sang native provider, hãy xác minh bằng kiểm thử tích hợp rằng provider thực sự thực thi hostname verification với cấu hình tương ứng; không được mặc định rằng việc truyền expectedHost vào newHandler tự động bật kiểm chứng hostname.

expectedHost cũng giúp TLS engine có thông tin peer cần thiết cho SNI khi phù hợp. SNI cho server biết client đang yêu cầu hostname nào để server chọn chứng thư hoặc virtual host phù hợp. SNI và hostname verification phục vụ hai mục đích khác nhau: SNI hỗ trợ chọn cấu hình phía server, còn hostname verification quyết định client có chấp nhận danh tính trong chứng thư hay không.

Nếu client kết nối tới 192.0.2.10 nhưng dịch vụ được công bố là api.example.com, hãy dùng api.example.com làm expectedHost và giữ địa chỉ IP ở cấu hình kết nối socket. Không đổi expectedHost thành IP chỉ vì DNS đã được phân giải. Nếu ứng dụng thực sự dùng địa chỉ IP làm danh tính dịch vụ, chứng thư phải có SAN kiểu IP khớp chính xác.

## 5. Gắn SslHandler vào client pipeline

Ví dụ sau minh họa vị trí của TLS handler trong một client TCP dùng frame có trường độ dài 4 byte ở đầu:

~~~java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.ssl.SslHandler;

ChannelInitializer<SocketChannel> initializer =
        new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel channel) {
        SslHandler sslHandler = newVerifiedClientHandler(
                clientSslContext,
                channel.alloc(),
                "api.example.com",
                443);

        channel.pipeline().addLast("tls", sslHandler);
        channel.pipeline().addLast(
                "frameDecoder",
                new LengthFieldBasedFrameDecoder(
                        1_048_576, 0, 4, 0, 4));
        channel.pipeline().addLast(
                "frameEncoder",
                new LengthFieldPrepender(4));
        channel.pipeline().addLast(
                "application",
                new ClientApplicationHandler());

        // Handshake là bất đồng bộ. Đóng channel nếu handshake thất bại.
        sslHandler.handshakeFuture().addListener(future -> {
            if (!future.isSuccess()) {
                channel.close();
            }
        });
    }
};
~~~

Tên ClientApplicationHandler đại diện cho handler giao thức của ứng dụng. Giới hạn frame trong decoder phải phù hợp với giới hạn kích thước thông điệp của hệ thống. TLS bảo vệ bản ghi trên đường truyền nhưng không thay thế giới hạn kích thước, kiểm tra framing hay chống tiêu thụ bộ nhớ quá mức ở tầng giao thức.

Khi client gọi Bootstrap.connect(...), TCP connection và TLS handshake diễn ra bất đồng bộ. Chỉ gửi thông điệp nghiệp vụ sau khi handshake thành công. Có thể dùng listener của handshakeFuture() để cập nhật trạng thái kết nối hoặc kích hoạt bước tiếp theo. Không gọi sync(), await() hay chờ future theo cách chặn event loop.

Cần cấu hình handshake timeout phù hợp với phiên bản Netty đang dùng. Timeout giúp giải phóng kết nối khi peer không hoàn tất handshake. Khi handshake thất bại, giữ lại nguyên nhân lỗi để ghi log ở mức phù hợp và phục vụ chẩn đoán; tuyệt đối không ghi private key, mật khẩu truststore hoặc dữ liệu bí mật vào log.

## 6. Cấu hình TLS ở server và mutual TLS

Server cần chứng thư cùng private key tương ứng. Ví dụ cấu hình server với chứng thư PEM:

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

SslContext serverSslContext = SslContextBuilder
        .forServer(serverCertificateChainFile, serverPrivateKeyFile)
        .sslProvider(SslProvider.JDK)
        .protocols("TLSv1.3", "TLSv1.2")
        .build();
~~~

Trong ChannelInitializer của server, thêm handler TLS trước decoder và handler nghiệp vụ:

~~~java
SslHandler sslHandler = serverSslContext.newHandler(channel.alloc());
channel.pipeline().addLast("tls", sslHandler);
channel.pipeline().addLast("frameDecoder", frameDecoder);
channel.pipeline().addLast("frameEncoder", frameEncoder);
channel.pipeline().addLast("application", serverHandler);
~~~

Server phải bảo vệ quyền đọc private key, triển khai gia hạn và xoay vòng chứng thư, đồng thời phục vụ đầy đủ certificate chain cần thiết. Chứng thư server phải có SAN khớp hostname mà client sử dụng. Việc server gửi đúng chứng thư không giúp client an toàn nếu client bỏ qua xác minh chuỗi hoặc hostname.

**Mutual TLS (mTLS)** bổ sung xác thực client bằng chứng thư. Server yêu cầu client gửi chứng thư và kiểm tra chứng thư đó theo CA được cấu hình:

~~~java
import io.netty.handler.ssl.ClientAuth;

SslContext mutualTlsServerContext = SslContextBuilder
        .forServer(serverCertificateChainFile, serverPrivateKeyFile)
        .trustManager(clientCaCertificateFile)
        .clientAuth(ClientAuth.REQUIRE)
        .protocols("TLSv1.3", "TLSv1.2")
        .build();
~~~

Client mTLS cần cấu hình thêm certificate chain và private key của chính client bằng keyManager(...). Chỉ bật ClientAuth.REQUIRE khi đã cấp phát và quản lý danh tính chứng thư cho các client hợp lệ. Sau handshake, ứng dụng vẫn cần ánh xạ danh tính chứng thư sang principal hoặc quyền nghiệp vụ theo chính sách của hệ thống.

## 7. Theo dõi handshake và vòng đời kết nối

TLS handshake thương lượng phiên bản, cipher suite, khóa phiên và xác thực chứng thư trước khi ứng dụng trao đổi dữ liệu được bảo vệ. Trong Netty, SslHandler quản lý quy trình này và cung cấp handshakeFuture() để ứng dụng nhận kết quả bất đồng bộ.

Một vòng đời kết nối nên được tổ chức như sau:

1. Tạo hoặc lấy SslContext đã được cấu hình từ lúc khởi động ứng dụng.
2. Khi tạo channel, tạo một SslHandler mới cho channel đó và đặt đúng hostname cần xác minh.
3. Đưa SslHandler lên trước các handler giao thức.
4. Chờ kết quả handshakeFuture() bằng listener; chỉ đánh dấu kết nối sẵn sàng khi thành công.
5. Khi thất bại hoặc timeout, ghi nhận nguyên nhân và đóng channel theo chính sách retry của ứng dụng.
6. Khi đóng kết nối bình thường, để SslHandler xử lý TLS close notification theo vòng đời channel; tránh tự cắt socket đột ngột khi ứng dụng còn cần hoàn tất dữ liệu.

Không tạo một SslHandler rồi dùng chung cho nhiều channel. Handler này chứa trạng thái phiên và gắn với một channel cụ thể. Ngược lại, SslContext là cấu hình có thể tái sử dụng cho nhiều kết nối.

Các thao tác nạp file chứng thư, đọc secret hoặc tạo truststore nên hoàn thành ngoài event loop, thường trong giai đoạn khởi động. Handler không nên thực hiện I/O đồng bộ, truy cập file chậm hoặc chờ tác vụ bên ngoài. Giữ callback handshake ngắn để event loop tiếp tục phục vụ các channel khác.

## 8. Kiểm thử TLS và hostname verification

EmbeddedChannel hữu ích để kiểm tra thứ tự handler, việc một handler chuyển tiếp message và các quy tắc xử lý ByteBuf. Tuy nhiên, kiểm thử EmbeddedChannel đơn lẻ không chứng minh được toàn bộ quá trình bắt tay TCP/TLS, xác minh chuỗi CA, SNI và hostname của môi trường triển khai.

Với TLS, nên có kiểm thử tích hợp dùng server TCP loopback và bộ chứng thư test được tạo riêng. Có thể tạo CA test cùng chứng thư có SAN xác định để kết quả có thể lặp lại. Không dùng chứng thư test hoặc trust-all manager trong cấu hình production.

| Tình huống | Kết quả mong đợi | Điều được xác minh |
|---|---|---|
| Chứng thư có chuỗi tin cậy và SAN khớp hostname | Handshake thành công | Cấu hình TLS hợp lệ |
| Chứng thư được CA không tin cậy ký | Handshake thất bại | Trust manager từ chối chuỗi |
| Chứng thư hợp lệ nhưng SAN không khớp hostname | Handshake thất bại | Hostname verification đang bật |
| Chứng thư hết hạn | Handshake thất bại | Kiểm tra thời hạn chứng thư |
| Client dùng IP nhưng chứng thư chỉ có SAN DNS | Handshake thất bại | Quy tắc khớp danh tính IP |
| Server yêu cầu mTLS nhưng client không gửi chứng thư hợp lệ | Handshake thất bại | Xác thực client certificate |
| Gửi plaintext tới cổng chỉ nhận TLS | Kết nối bị từ chối hoặc handshake lỗi | Client/server dùng đúng chế độ và cổng |

Ngoài các ca lỗi, cần kiểm tra giao thức TLS và cipher suite thực tế được thương lượng, handshake timeout, đóng kết nối, tải đồng thời và hành vi retry. Khi kiểm thử hostname mismatch, giữ chuỗi CA hợp lệ để chứng minh lỗi đến từ hostname verification thay vì trust manager. Khi kiểm thử CA không tin cậy, dùng hostname đúng để tách biệt hai loại kiểm tra.

## 9. Chẩn đoán lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| PKIX path building failed | Thiếu CA tin cậy, server gửi thiếu intermediate certificate hoặc truststore sai | Kiểm tra truststore và certificate chain server gửi |
| No subject alternative DNS name matching ... | SAN không chứa hostname client yêu cầu | Kiểm tra SAN và giá trị expectedHost |
| Lỗi chứng thư hết hạn hoặc chưa có hiệu lực | Chứng thư quá hạn, chưa tới ngày hiệu lực hoặc đồng hồ hệ thống sai | Kiểm tra thời hạn chứng thư và đồng bộ thời gian |
| NotSslRecordException | Client gửi plaintext tới cổng TLS hoặc kết nối nhầm cổng | Kiểm tra cấu hình TLS hai phía và địa chỉ đích |
| handshake_failure hoặc lỗi protocol/cipher | Hai phía không có phiên bản hoặc cipher suite tương thích, hoặc chính sách xác thực không thỏa mãn | Kiểm tra phiên bản TLS, cipher, chứng thư và yêu cầu mTLS |
| Handshake timeout | Peer không phản hồi, bị chặn trên đường truyền hoặc xử lý handshake quá chậm | Kiểm tra network, timeout, tải server và log TLS |

Không nên xử lý lỗi bằng cách thay trust manager thành chế độ chấp nhận mọi chứng thư. Cách đó che mất lỗi cấu hình và cho phép kết nối tới peer giả mạo. Hãy sửa CA, chain, hostname hoặc chứng thư theo đúng nguyên nhân.

## 10. Các lỗi thiết kế cần tránh

- **Tin cậy mọi chứng thư:** InsecureTrustManagerFactory.INSTANCE bỏ qua kiểm tra chuỗi tin cậy. Chỉ dùng trong thử nghiệm cô lập nếu thật sự cần, không đưa vào cấu hình chạy thật.
- **Bỏ qua hostname verification:** kết nối mã hóa vẫn có thể tới nhầm server. Phải bật endpoint identification và kiểm thử ca hostname không khớp.
- **Nhầm SNI với xác minh hostname:** gửi SNI đúng không đồng nghĩa client đã xác minh chứng thư.
- **Tạo context trong mỗi request:** tăng chi phí tạo engine, đọc file và khởi tạo TLS; tái sử dụng SslContext, tạo SslHandler theo từng channel.
- **Chặn event loop để đợi handshake:** dùng listener và timeout; không gọi các phương thức chờ đồng bộ trên event loop.
- **Dùng TLS handler cho UDP:** SslHandler phục vụ TLS trên luồng byte của TCP. UDP cần giải pháp datagram phù hợp như DTLS hoặc một transport bảo mật tương ứng; không thể gắn TLS stream handler vào UDP rồi coi kết nối đã được bảo vệ.
- **Coi mTLS là phân quyền:** chứng thư client xác thực danh tính ở tầng transport. Ứng dụng vẫn phải áp dụng authorization cho từng thao tác.
- **Không có kế hoạch xoay vòng chứng thư:** theo dõi hạn dùng, phân phối chain mới và cập nhật truststore theo quy trình có kiểm soát.

## 11. Checklist trước khi đưa vào vận hành

- [ ] Client dùng trust manager dựa trên truststore được quản lý.
- [ ] Hostname verification được bật và dùng đúng hostname dịch vụ.
- [ ] Chứng thư có SAN DNS hoặc SAN IP khớp với danh tính client kiểm tra.
- [ ] TLS chỉ bật các phiên bản được runtime hỗ trợ và chính sách cho phép.
- [ ] SslContext được tái sử dụng; mỗi channel có SslHandler riêng.
- [ ] SslHandler đứng trước các handler giải mã giao thức ứng dụng.
- [ ] Handshake có timeout, listener xử lý thành công/thất bại và không chặn event loop.
- [ ] Có kiểm thử tích hợp cho CA không tin cậy, hostname sai, chứng thư hết hạn và mTLS nếu dùng.
- [ ] Private key và thông tin truststore được bảo vệ; log không chứa bí mật.
- [ ] Có quy trình gia hạn, thu hồi và xoay vòng chứng thư.

Khi hoàn thành các bước này, kết nối Netty có thể xác thực danh tính server theo cả chuỗi tin cậy và hostname, đồng thời duy trì mô hình xử lý bất đồng bộ của EventLoop. Đây là nền tảng để bảo vệ giao thức ứng dụng trước khi bổ sung các chính sách xác thực và phân quyền ở tầng nghiệp vụ.

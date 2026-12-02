# Kiểm soát đích kết nối khi xây dựng proxy hoặc client đa đích

## 1. Vì sao cần kiểm soát đích kết nối?

Trong ứng dụng Netty, một HTTP client có thể gửi yêu cầu đến nhiều máy chủ; một forward proxy có thể nhận địa chỉ đích từ client rồi mở kết nối TCP thay mặt client. Chức năng này tiện lợi nhưng tạo ra ranh giới tin cậy rất quan trọng: **người gửi yêu cầu có thể tác động đến nơi máy chủ của chúng ta kết nối**.

Ví dụ, một dịch vụ nhận yêu cầu tải tài liệu:

~~~http
POST /fetch HTTP/1.1
Content-Type: application/json

{"url":"https://api.partner.example/reports/42"}
~~~

Nếu dịch vụ chỉ lấy chuỗi URL và gọi hàm kết nối, kẻ tấn công có thể thử hướng yêu cầu đến địa chỉ loopback, dịch vụ nội bộ, cổng quản trị, điểm cuối metadata của hạ tầng cloud, hoặc một tên miền công khai có kết quả DNS thay đổi. Đây là một dạng **Server-Side Request Forgery (SSRF)**. Với HTTP CONNECT hoặc proxy TCP, tác động có thể lớn hơn vì người gọi có thể tạo cả đường hầm đến dịch vụ không được công khai.

Mục tiêu của bài học là xây dựng cơ chế **ủy quyền đích kết nối (destination authorization)** trong Netty: từ lúc nhận authority/URL, phân giải DNS, chọn địa chỉ IP, mở socket, xác minh TLS đến khi xử lý chuyển hướng và tái sử dụng kết nối.

Sau bài học, người học có thể:

- Phân biệt tên miền mà người dùng yêu cầu, địa chỉ IP DNS trả về và danh tính máy chủ được TLS xác thực.
- Chặn SSRF, DNS rebinding và cách vượt kiểm soát bằng IPv4/IPv6 hoặc cú pháp URL nhập nhằng.
- Dùng DNS bất đồng bộ của Netty, kiểm tra kết quả và **kết nối tới đúng IP đã phê duyệt**.
- Xác định thời điểm cần xét lại chính sách trong HTTP redirect, HTTP CONNECT, connection pool và proxy nhiều hop.
- Thiết kế kiểm thử, nhật ký và lớp phòng vệ mạng hỗ trợ chính sách ứng dụng.

## 2. Mô hình đe dọa và ba danh tính phải giữ nhất quán

Với một yêu cầu HTTPS, ba giá trị dưới đây có liên quan nhưng không thay thế được nhau:

| Giá trị | Ví dụ | Dùng để làm gì? | Rủi ro nếu nhầm lẫn |
|---|---|---|---|
| **Tên đích logic** (hostname/authority) | api.partner.example:443 | Áp dụng allowlist tên và cổng; thiết lập HTTP Host hoặc HTTP/2 :authority | Header do client đưa vào có thể không phản ánh đích thực sự |
| **Địa chỉ socket** | Một địa chỉ A/AAAA đã phân giải | Áp dụng chính sách mạng; mở TCP đến chính địa chỉ này | DNS có thể trả về IP nội bộ hoặc thay đổi giữa hai lần resolve |
| **Danh tính TLS** | Chứng chỉ hợp lệ cho api.partner.example | Kiểm tra chứng chỉ, hostname verification và SNI | Kết nối đến IP đúng nhưng chấp nhận nhầm máy chủ TLS |

Đừng xem việc kiểm tra URL hoặc Host header là đủ. Kết quả DNS và địa chỉ TCP cần được kiểm soát riêng; TLS tiếp tục xác minh máy chủ ở tầng mật mã.

Các nguồn đích không tin cậy thường gặp:

1. Tham số URL trong API tải ảnh, webhook tester, RSS fetcher, URL preview, callback checker.
2. Giá trị host:port trong HTTP CONNECT, SOCKS, reverse tunnel.
3. Host header, HTTP/2 :authority hoặc cấu hình upstream do tenant/người dùng cung cấp.
4. HTTP Location khi server từ xa trả về redirect.
5. Cấu hình proxy kế tiếp, cấu hình service discovery hoặc địa chỉ mới từ retry/failover.

**Nguyên tắc:** mọi đường dẫn mở kết nối outbound phải đi qua cùng một quyết định chính sách; chỉ kiểm tra tại API nhận đầu vào là chưa đủ.

## 3. Xác định chính sách trước khi triển khai

Chính sách đích cần có câu trả lời rõ ràng cho các câu hỏi sau:

| Thành phần | Chính sách mặc định nên áp dụng | Ví dụ ngoại lệ có kiểm soát |
|---|---|---|
| Scheme/protocol | Chỉ giao thức ứng dụng cần thiết, thường là HTTPS | HTTP cho một upstream test được định danh riêng |
| Hostname | Allowlist tên chính xác, không cho mọi hostname do client gửi | Mẫu subdomain có hậu tố ranh giới rõ ràng và tenant được ủy quyền |
| Port | Danh sách cổng cố định theo từng dịch vụ, ví dụ 443 | Cổng khác chỉ nếu ứng dụng có nhu cầu được duyệt |
| IP đích | Chỉ địa chỉ hoặc dải CIDR được cho phép; chặn các mạng đặc biệt trái chính sách | CIDR nội bộ cụ thể cho proxy vận hành nội bộ |
| DNS | Phân giải trong luồng được kiểm soát; kiểm tra tất cả A/AAAA được trả về | DNS riêng của tổ chức khi routing có kiểm soát |
| Redirect | Mỗi Location là một đích mới, phải kiểm tra lại | Tắt redirect tự động |
| TLS | Xác minh chuỗi chứng chỉ và hostname, giữ SNI là tên logic | mTLS với danh tính đã đăng ký |

**Allowlist ưu tiên hơn danh sách chặn (denylist).** Ví dụ, cho phép duy nhất api.partner.example:443 dễ kiểm định hơn chính sách “được gọi mọi website trừ IP nội bộ”. Tuy nhiên, allowlist tên miền vẫn cần kiểm tra IP vì một bản ghi DNS của tên được phép có thể bị chiếm quyền hoặc trả về địa chỉ không được phép.

Không mặc định coi tất cả IP công khai là an toàn cho mọi nghiệp vụ. Nếu chỉ cần kết nối tới một đối tác, danh sách CIDR của đối tác (nếu ổn định, xác thực được) và quy tắc egress network thích hợp sẽ thu hẹp phạm vi hơn nữa.

## 4. Chuẩn hóa URL và authority trước khi phân giải DNS

Chuỗi đầu vào phải được phân tích bằng **một bộ parser đáng tin cậy**, sau đó chuẩn hóa thành cấu trúc bất biến gồm scheme, host logic, port và thuộc tính ứng dụng cần dùng. Không tự tách địa chỉ bằng cách tìm dấu hai chấm hoặc lấy một phần chuỗi từ regex.

Với client HTTPS, một quy trình chặt chẽ gồm:

1. Giới hạn độ dài chuỗi, yêu cầu URL tuyệt đối và chỉ cho phép scheme mong muốn.
2. Từ chối URI không hợp lệ, thiếu hostname, chứa userinfo, hoặc chứa cú pháp authority mơ hồ; không tự sửa đầu vào lỗi theo cách khó dự đoán.
3. Chuẩn hóa chữ hoa/chữ thường, dấu chấm cuối tên miền và tên miền quốc tế (IDN/Punycode) bằng thư viện/cơ chế thống nhất. So sánh allowlist trên **giá trị hostname đã chuẩn hóa**.
4. Xác định port hiệu lực: HTTPS mặc định 443, rồi kiểm tra port theo từng hostname.
5. Không xem path, query hay fragment là phần chứng minh quyền kết nối đến host; nếu ứng dụng chỉ được gọi một API cụ thể, tiếp tục áp dụng allowlist đường dẫn ở tầng HTTP.

Với HTTP CONNECT, đầu vào là **authority host:port**, không phải URL. Cú pháp IPv6 có dấu ngoặc vuông, ví dụ [2001:db8::1]:443; tuyệt đối không tách tại dấu hai chấm đầu tiên. Proxy nên có parser riêng cho authority, áp dụng chính sách host và port, rồi tái sử dụng cùng bộ lọc DNS/IP trước khi mở tunnel.

Ví dụ các đầu vào cần cân nhắc:

| Đầu vào/hiện tượng | Hành động |
|---|---|
| https://api.partner.example/v1 | Cho qua bước kiểm tra hostname nếu khớp allowlist, tiếp tục kiểm tra IP |
| https://api.partner.example:8443/ | Từ chối nếu 8443 không có trong chính sách |
| https://api.partner.example.evil.example/ | Từ chối; không dùng phép kiểm tra chuỗi con |
| https://user:pass@api.partner.example/ | Từ chối userinfo trong chính sách proxy này |
| http://127.0.0.1:8080/ hoặc http://[::1]/ | Từ chối theo cả scheme/host/IP |
| URL chứa biểu diễn IP rút gọn, số nguyên, mã hóa hoặc dấu gạch chéo ngược | Từ chối cú pháp bất thường; không thử diễn giải theo nhiều parser khác nhau |
| Host có Unicode/IDN | Chuẩn hóa theo chính sách nhất quán hoặc từ chối nếu ứng dụng chỉ cho phép ASCII |

Nếu cho phép subdomain, phải kiểm tra đúng ranh giới nhãn DNS, chẳng hạn tên bằng example.com **hoặc** kết thúc bằng .example.com. Chuỗi notexample.com hay example.com.attacker.invalid không được phép. Một wildcard rộng vẫn có rủi ro khi người khác có thể tạo hoặc chiếm subdomain.

## 5. DNS là một bước của việc ra quyết định, không phải bằng chứng an toàn

Kiểm tra hostname trước DNS là cần thiết nhưng chưa đủ. Kẻ tấn công có thể khai thác:

- **DNS rebinding:** lần đầu hostname trả IP công khai để vượt kiểm tra; lần kết nối tiếp theo trả IP nội bộ.
- **Nhiều bản ghi:** A hợp lệ cùng với AAAA hoặc A không hợp lệ; client có thể chọn địa chỉ khác địa chỉ người kiểm tra đã xem.
- **CNAME và DNS động:** tên ban đầu hợp lệ nhưng chuỗi phân giải kết thúc tại đích không được phép.
- **TTL, retry, reconnect và connection pool:** mỗi lần mở socket mới có thể gặp kết quả DNS khác lần trước.

Cách triển khai an toàn với proxy có chính sách nghiêm ngặt:

1. Phân giải DNS bất đồng bộ từ hostname đã duyệt qua resolver do ứng dụng quản lý.
2. Lấy danh sách kết quả A/AAAA cần dùng, từ chối nếu kết quả rỗng hoặc có địa chỉ vi phạm. Với chính sách fail-closed chặt, **một IP bị cấm trong tập kết quả cũng làm cả lần kết nối thất bại**.
3. Chọn một **InetSocketAddress đã resolved** từ chính tập vừa kiểm tra.
4. Gọi connect đến địa chỉ đã chọn; không truyền hostname chưa phân giải cho Netty để phát sinh lần lookup thứ hai.
5. Khi mở socket mới do redirect, retry hoặc kết nối cũ chết, thực hiện lại quy trình.

Chính sách mạng nên xét cả IPv4 và IPv6. Những nhóm cần chặn trong proxy hướng internet thường bao gồm loopback (127.0.0.0/8, ::1), private/ULA (10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, fc00::/7), link-local (169.254.0.0/16, fe80::/10), multicast, unspecified, các dải dành riêng hoặc không định tuyến toàn cục, dải shared address như 100.64.0.0/10 và địa chỉ metadata trong môi trường vận hành. Cần đối chiếu thêm các dải special-purpose của IANA và dạng IPv4-mapped IPv6; không thể dựa vào vài hàm kiểm tra private IP để coi mọi địa chỉ còn lại đều an toàn.

Nếu thật sự cần đi tới mạng nội bộ, hãy cấp phép **từng dịch vụ/cổng/CIDR cụ thể**, tách vai trò caller, DNS và network egress. Không xóa bộ lọc chung chỉ để hỗ trợ một ngoại lệ.

## 6. Quy trình kết nối an toàn với Netty

~~~mermaid
flowchart TD
    A[Nhận URL hoặc CONNECT authority] --> B[Parse và chuẩn hóa]
    B --> C{Scheme, hostname, port<br/>được cho phép?}
    C -- Không --> X[Từ chối và ghi lý do]
    C -- Có --> D[Netty DNS resolveAll A/AAAA]
    D --> E{Mọi IP đều thỏa chính sách?}
    E -- Không hoặc lỗi --> X
    E -- Có --> F[Chọn InetSocketAddress đã resolved]
    F --> G[Bootstrap.connect đến IP đã duyệt]
    G --> H[Thiết lập SNI theo hostname logic<br/>và xác minh chứng chỉ TLS]
    H --> I{TLS handshake hợp lệ?}
    I -- Không --> X
    I -- Có --> J[Gửi HTTP với Host/:authority tương ứng]
    J --> K{Redirect hoặc mở socket mới?}
    K -- Có --> B
    K -- Không --> L[Trả kết quả và đóng/tái sử dụng đúng pool]
~~~

Điểm then chốt là **ràng buộc quyết định IP với chính lời gọi connect**. Sơ đồ cũng cho thấy HTTPS có hai đối tượng kiểm tra: IP cho mạng và tên miền cho chứng chỉ TLS.

### 6.1. Mẫu triển khai Java/Netty

Ví dụ sau minh họa client HTTPS đến một danh sách host cố định. Địa chỉ api.partner.example là tên mẫu cho bài học; khi triển khai cần thay bằng hostname thật. Giả sử Bootstrap nền đã có EventLoopGroup và channel factory, resolverGroup là một Netty DNS resolver được cấu hình cho ứng dụng, sslContext là context client dùng trust store thích hợp. Predicate allowedCidr kiểm tra địa chỉ thuộc **tập CIDR được phê duyệt**; predicate đó phải được xây dựng và kiểm thử riêng.

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoop;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;
import io.netty.resolver.AddressResolver;
import io.netty.resolver.AddressResolverGroup;
import io.netty.resolver.NoopAddressResolverGroup;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.FutureListener;
import io.netty.util.concurrent.Promise;

import javax.net.ssl.SSLParameters;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.function.Predicate;

public final class GuardedHttpsConnector {
    private static final Set<String> ALLOWED_HOSTS =
            Set.of("api.partner.example");

    private final Bootstrap baseBootstrap;
    private final AddressResolverGroup<InetSocketAddress> resolverGroup;
    private final SslContext sslContext;
    private final Predicate<InetAddress> allowedCidr;

    public GuardedHttpsConnector(
            Bootstrap baseBootstrap,
            AddressResolverGroup<InetSocketAddress> resolverGroup,
            SslContext sslContext,
            Predicate<InetAddress> allowedCidr) {
        this.baseBootstrap = baseBootstrap;
        this.resolverGroup = resolverGroup;
        this.sslContext = sslContext;
        this.allowedCidr = allowedCidr;
    }

    public Future<Channel> connect(String rawUrl, EventLoop eventLoop) {
        Promise<Channel> outcome = eventLoop.newPromise();
        final Target target;
        try {
            target = validateTarget(rawUrl);
        } catch (IllegalArgumentException ex) {
            outcome.tryFailure(ex);
            return outcome;
        }

        AddressResolver<InetSocketAddress> resolver =
                resolverGroup.getResolver(eventLoop);

        // DNS phải được thực hiện bất đồng bộ; không gọi InetAddress.getAllByName
        // trực tiếp trong EventLoop.
        Future<List<InetSocketAddress>> lookup = resolver.resolveAll(
                InetSocketAddress.createUnresolved(target.host, target.port));

        lookup.addListener((FutureListener<List<InetSocketAddress>>) dns -> {
            if (!dns.isSuccess()) {
                outcome.tryFailure(dns.cause());
                return;
            }

            List<InetSocketAddress> answers = dns.getNow();
            if (answers == null || answers.isEmpty()
                    || answers.stream().anyMatch(address ->
                    address.isUnresolved()
                    || !isPermittedIp(address.getAddress()))) {
                outcome.tryFailure(new SecurityException(
                        "DNS trả về địa chỉ đích không được cho phép"));
                return;
            }

            // Dùng chính địa chỉ đã xét duyệt, tránh DNS lookup lần hai.
            InetSocketAddress pinned = answers.get(0);
            Bootstrap client = baseBootstrap.clone();
            client.resolver(NoopAddressResolverGroup.INSTANCE);
            client.handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel channel) {
                    // Hostname logic phục vụ SNI và peer identity,
                    // còn TCP socket sẽ kết nối đến địa chỉ pinned.
                    SslHandler ssl = sslContext.newHandler(
                            channel.alloc(), target.host, target.port);
                    SSLParameters parameters = ssl.engine().getSSLParameters();
                    parameters.setEndpointIdentificationAlgorithm("HTTPS");
                    ssl.engine().setSSLParameters(parameters);
                    channel.pipeline().addLast(ssl);
                    // Sau TLS, gắn HTTP codec và handler phù hợp với ứng dụng.
                }
            });

            client.connect(pinned).addListener((ChannelFutureListener) tcp -> {
                if (!tcp.isSuccess()) {
                    outcome.tryFailure(tcp.cause());
                    return;
                }

                SslHandler ssl = tcp.channel().pipeline().get(SslHandler.class);
                ssl.handshakeFuture().addListener(
                        (FutureListener<Channel>) handshake -> {
                    if (handshake.isSuccess()) {
                        outcome.trySuccess(tcp.channel());
                    } else {
                        tcp.channel().close();
                        outcome.tryFailure(handshake.cause());
                    }
                });
            });
        });
        return outcome;
    }

    private boolean isPermittedIp(InetAddress ip) {
        if (ip.isAnyLocalAddress() || ip.isLoopbackAddress()
                || ip.isLinkLocalAddress() || ip.isSiteLocalAddress()
                || ip.isMulticastAddress()) {
            return false;
        }
        // Chỉ true khi thuộc CIDR được cấp phép và đã xử lý cả
        // IPv4/IPv6, mapped addresses, special-purpose ranges.
        return allowedCidr.test(ip);
    }

    private static Target validateTarget(String rawUrl) {
        URI uri = URI.create(rawUrl);
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException("URL HTTPS không hợp lệ");
        }
        // Ví dụ chỉ nhận hostname ASCII đã chuẩn hóa;
        // tên IDN phải có một quy trình canonicalization riêng.
        String host = uri.getHost().toLowerCase(Locale.ROOT);
        if (host.endsWith(".")) {
            host = host.substring(0, host.length() - 1);
        }
        int port = uri.getPort() == -1 ? 443 : uri.getPort();
        if (!ALLOWED_HOSTS.contains(host) || port != 443) {
            throw new IllegalArgumentException("Đích không được ủy quyền");
        }
        return new Target(host, port);
    }

    private static final class Target {
        final String host;
        final int port;

        Target(String host, int port) {
            this.host = host;
            this.port = port;
        }
    }
}
~~~

Các đặc điểm quan trọng của mẫu:

- **resolveAll** chạy bất đồng bộ trong Netty; EventLoop không bị chặn bởi lời gọi DNS đồng bộ của JDK.
- Tất cả địa chỉ trả về đều được kiểm tra trước khi chọn một IP. Chính sách có thể chọn cách khác tùy nghiệp vụ, nhưng không được vô tình kết nối đến một địa chỉ chưa duyệt.
- **NoopAddressResolverGroup** cùng địa chỉ socket đã resolved tránh bước phân giải lại trong Bootstrap. Nếu lớp tạo kết nối khác có proxy chaining hoặc custom resolver, phải bảo đảm lớp đó vẫn giữ ràng buộc IP.
- **SslContext.newHandler(alloc, host, port)** nhận hostname logic; endpoint identification bằng HTTPS buộc chứng chỉ phù hợp hostname. Context phải giữ kiểm tra certificate chain với trust manager đáng tin cậy, không cài trust-all.
- Future của connect chỉ thành công sau khi TLS handshake thành công; khi thất bại phải đóng channel. Ứng dụng cần xử lý timeout, hủy request, giới hạn tài nguyên và vòng đời resolver/SSL context.
- Ví dụ chỉ minh họa **kết nối HTTPS outbound**; parser CONNECT, HTTP codec, handler gửi request và CIDR policy là những thành phần phải triển khai theo chức năng thực tế.

Lưu ý: các phương thức JDK như isSiteLocalAddress chỉ chặn một phần mạng đặc biệt. Bộ so khớp CIDR và tập special-purpose phải được cập nhật, kiểm thử độc lập; không được triển khai allowedCidr bằng cách trả về true cho mọi IP còn lại.

### 6.2. Gắn HTTP request với đúng danh tính đã duyệt

Sau khi nối được channel, HTTP client cần tạo Host (HTTP/1.1) hoặc :authority (HTTP/2) từ **Target đã phê duyệt**, không lấy nguyên giá trị header tùy ý từ caller. HTTP/2 connection coalescing và pool phải tránh dùng một kết nối được duyệt cho origin A để gửi request đến origin B khi B chưa được ủy quyền và xác thực tương ứng.

Với HTTPS proxy dạng CONNECT, proxy cần quyết định rõ mô hình:

- **Tunnel thông thường:** proxy xác thực quyền sử dụng CONNECT, kiểm tra đích, DNS/IP và mở TCP; client cuối thực hiện TLS xuyên tunnel. Proxy không thể tự khẳng định danh tính chứng chỉ server bên trong khi không giải mã TLS.
- **Proxy chấm dứt TLS/upstream HTTP client:** proxy chủ động là TLS client đến upstream; phải xác minh chứng chỉ và hostname như ví dụ.

Phân biệt hai mô hình giúp tránh lời hứa bảo mật sai: chỉ lọc IP của một tunnel CONNECT không đồng nghĩa đã xác minh chứng chỉ của ứng dụng bên trong.

## 7. Chuyển hướng, retry, DNS cache và pool kết nối

Một đích hợp lệ có thể trả về HTTP 302 đến đích khác. Ví dụ, yêu cầu ban đầu gửi đến api.partner.example nhưng response chứa Location trỏ đến địa chỉ nội bộ. Nếu HTTP client tự động theo redirect mà không đi qua bộ kiểm soát, chính sách bị bỏ qua.

Quy tắc xử lý nên là:

1. Tắt automatic redirects mặc định, hoặc bọc redirect handler bằng cùng cơ chế validate → DNS → IP → connect.
2. Giới hạn số lần redirect và tổng thời gian, chống vòng lặp và lạm dụng tài nguyên.
3. Khi Location là URL tương đối, resolve theo origin hiện tại bằng parser chuẩn; sau đó lại kiểm tra scheme, host và port của đích kết quả.
4. Khi đổi origin, không tự chuyển Authorization, Cookie hoặc credential nhạy cảm sang origin mới.
5. Đối với retry mở socket mới, phân giải và kiểm tra lại; kết nối cũ còn sống có thể tái sử dụng nếu danh tính và phạm vi ủy quyền không đổi.

DNS cache không làm biến mất yêu cầu kiểm soát IP: ngay cả cache hit cũng phải đi qua chính sách địa chỉ trước mỗi kết nối mới. Tránh dùng một “đã duyệt hostname” làm vé vô thời hạn. Nếu policy thay đổi để thu hồi quyền, cần thiết kế cơ chế đóng hoặc loại bỏ connection pool phù hợp.

Pool nên có khóa theo **scheme + hostname logic + port + ngữ cảnh xác thực/tenant + chính sách kết nối**, và theo dõi địa chỉ IP đang dùng. Không dùng chung channel chỉ vì IP trùng nhau. Với HTTP/2, cơ chế coalescing giữa nhiều origin chỉ được bật khi cả hai origin đã được ủy quyền và các yêu cầu xác thực, chứng chỉ, isolation đều được đáp ứng.

## 8. Phòng vệ ở tầng mạng và vận hành

Ứng dụng chỉ là một lớp bảo vệ. Khi một logic kiểm tra bị lỗi hoặc xuất hiện giao thức không được bọc bởi helper, firewall hay egress gateway vẫn cần hạn chế khả năng chạm vào tài nguyên nhạy cảm.

- **Egress firewall / NetworkPolicy:** chặn các dải nội bộ, metadata service và những đích không nằm trong phạm vi proxy được phép; nếu hỗ trợ allowlist mạng thì ưu tiên giới hạn tương ứng.
- **DNS có kiểm soát:** xác định resolver đang sử dụng, timeout, TTL, xử lý A/AAAA, response lớn và thất bại; không để các nhánh code tự ý dùng resolver khác.
- **Quyền caller và tenant:** quyền gọi chức năng proxy và quyền gọi từng đích là hai quyết định riêng. Giới hạn concurrency, bytes, thời gian, số redirect, số connection và tốc độ DNS.
- **Quan sát:** ghi request ID, tenant/caller theo chính sách riêng tư, hostname/port đã chuẩn hóa, IP được chọn, mã lý do reject và kết quả TLS. Không ghi URL nguyên vẹn nếu query chứa token hoặc dữ liệu nhạy cảm.
- **Thay đổi chính sách:** phiên bản hóa allowlist và CIDR, đánh giá tác động đến các kết nối đang mở, có đường thu hồi và nhật ký kiểm toán.

Lỗi DNS, thiếu metadata của đích hoặc chính sách chưa tải được phải khiến lời gọi **từ chối an toàn**. Không fallback sang kết nối trực tiếp chưa kiểm tra để “giữ tính sẵn sàng”.

## 9. Các lỗi triển khai phổ biến

| Cách làm sai | Hệ quả | Cách sửa |
|---|---|---|
| Chỉ cấm chuỗi 127.0.0.1 | Bỏ lọt IPv6, tên alias, IP encoded, nhiều dải riêng | Kiểm tra địa chỉ nhị phân sau DNS theo chính sách đầy đủ |
| Chỉ kiểm tra URL trước DNS | Tên công khai có thể resolve về IP nội bộ | Kiểm tra toàn bộ địa chỉ trong kết quả DNS |
| Kiểm tra DNS rồi gọi connect(hostname) | Có thể phân giải lại và chọn IP khác | Kết nối bằng InetSocketAddress đã resolved |
| Chặn bằng endsWith("example.com") | Có thể khớp notexample.com | So sánh tên chính xác hoặc theo ranh giới nhãn |
| Dùng Host header làm nguồn quyết định | Header có thể khác SNI và socket | Sinh header từ Target được duyệt |
| Tắt xác minh TLS để dùng kết nối theo IP | Có nguy cơ MITM hoặc nhầm upstream | Giữ peerHost/SNI và xác minh chứng chỉ hostname logic |
| Tự động theo redirect không kiểm tra | Redirect tới đích trái phép | Kiểm tra mỗi hop như một request mới |
| Dùng InetAddress.getAllByName ngay trong handler | Chặn EventLoop, giảm thông lượng | Dùng DNS resolver async của Netty |
| Tin cậy mọi CIDR ngoài RFC1918 | Bỏ lọt địa chỉ đặc biệt hoặc mạng nhạy cảm | Allowlist CIDR và quản lý IANA special-purpose |

## 10. Kiểm thử bảo mật và tình huống thực hành

Nên tách bài kiểm tra parser/policy khỏi kiểm thử tích hợp Netty. Dùng DNS resolver giả hoặc máy chủ DNS test có thể điều khiển A/AAAA để chứng minh địa chỉ **được kiểm tra chính là địa chỉ được connect**, không phụ thuộc DNS của internet trong test.

| Ca kiểm thử | Kỳ vọng |
|---|---|
| Host thuộc allowlist, trả duy nhất IP đã cấp phép và chứng chỉ đúng | Kết nối HTTPS thành công |
| Host ngoài allowlist nhưng trả IP hợp lệ | Bị từ chối trước DNS |
| Host được phép, DNS trả IP loopback/private/link-local/metadata | Bị từ chối trước connect |
| DNS trả đồng thời A hợp lệ và AAAA bị cấm | Từ chối toàn bộ theo chính sách nghiêm ngặt |
| DNS lần 1 hợp lệ, lần 2 trả IP nội bộ khi reconnect | Kết nối mới bị từ chối |
| CNAME cuối cùng trỏ tới dải bị cấm | Bị từ chối sau phân giải |
| Chứng chỉ TLS đúng IP nhưng sai hostname logic | TLS handshake thất bại và đóng channel |
| HTTP 302 từ host hợp lệ tới đích không hợp lệ | Không theo redirect |
| URL dùng userinfo, suffix giả mạo, port trái phép, IPv6 lạ | Parser hoặc policy từ chối |
| DNS timeout, không có bản ghi, IP classification lỗi | Từ chối an toàn, không rơi về đường kết nối khác |
| HTTP CONNECT tới service nội bộ từ caller không có quyền | Không mở tunnel |
| Đổi policy khi connection pool đang giữ channel | Channel bị thu hồi hoặc không tái sử dụng ngoài quyền mới |

**Bài thực hành:** xây dựng một proxy Netty chỉ cho phép tải dữ liệu HTTPS từ hai hostname được chỉ định. Tạo interface DestinationPolicy để kiểm tra hostname, port và danh sách InetAddress; dùng resolver giả phát lần lượt các kết quả DNS hợp lệ, hỗn hợp hợp lệ/không hợp lệ và thay đổi theo thời gian. Gắn log cho cặp (hostname logic, IP socket), rồi chứng minh rằng không lời gọi Bootstrap.connect nào nhận IP chưa được phê duyệt. Sau đó bổ sung xử lý một HTTP 302 sang host trái phép và kiểm tra proxy trả lỗi thay vì tạo kết nối tiếp.

### Câu hỏi tự đánh giá

1. Vì sao allowlist hostname vẫn cần bộ lọc địa chỉ IP sau DNS?
2. Kiểm tra IP bằng cách resolve trước rồi gọi connect với hostname có tạo ra vấn đề gì?
3. Khi TCP kết nối theo IP đã duyệt, SNI và hostname verification nên dùng giá trị nào?
4. Với HTTP CONNECT tunnel, lớp proxy biết và không biết gì về TLS của client cuối?
5. Những thời điểm nào phải thực hiện lại quyết định ủy quyền đích khi có redirect, retry hoặc connection pool?

## 11. Ghi nhớ khi áp dụng

Một outbound connection đáng tin cậy cần đi trọn chuỗi: **đầu vào được parse nhất quán → hostname và port được ủy quyền → tất cả kết quả DNS được kiểm tra → TCP kết nối tới IP đã chọn → TLS xác minh hostname logic → các lần chuyển đích được kiểm tra lại**. Trong hệ thống Netty, DNS bất đồng bộ và kết nối bằng địa chỉ đã resolved vừa bảo vệ EventLoop, vừa khép kín khoảng cách giữa bước kiểm tra đích và bước mở socket.

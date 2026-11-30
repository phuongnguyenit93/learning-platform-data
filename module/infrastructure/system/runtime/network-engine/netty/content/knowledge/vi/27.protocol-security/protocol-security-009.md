# Bảo vệ HTTP parser và tính thống nhất khi qua proxy

> **Chương:** Bảo vệ giao thức  
> **Học phần:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Bối cảnh:** Xây dựng client/server bất đồng bộ bằng Netty, hiểu EventLoop, Channel, pipeline handler và codec; áp dụng giới hạn tài nguyên, quản lý ByteBuf và backpressure để xử lý HTTP an toàn khi hệ thống có reverse proxy, load balancer hoặc API gateway.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao reverse proxy và Netty origin **phải hiểu cùng một ranh giới HTTP request**.
2. Nhận biết các nhóm lỗi dẫn đến HTTP request smuggling, định tuyến sai, sai lệch cache hoặc vượt qua kiểm soát truy cập.
3. Đặt chính sách rõ ràng cho **Content-Length**, **Transfer-Encoding**, **Host**, request-target, forwarding headers và các header hop-by-hop.
4. Thiết kế pipeline Netty phù hợp với giao thức thực sự nhận được, chặn bản tin sai ngay từ tầng decode và giới hạn tài nguyên.
5. Kiểm thử ở mức **byte qua proxy tới backend**, kể cả đường chuyển đổi HTTP/2 → HTTP/1.1, để phát hiện bất đồng parser.

## 1. Vì sao HTTP parser là ranh giới bảo mật?

Một triển khai thường có nhiều thành phần độc lập cùng diễn giải HTTP:

~~~mermaid
flowchart LR
    U[Client không tin cậy] --> E[CDN / WAF / Reverse proxy]
    E --> G[Gateway / Load balancer]
    G --> N[Netty HTTP origin]
    N --> A[Handler nghiệp vụ / CSDL]
~~~

Mỗi hop có thể đọc dòng request, phân tích header, xác định độ dài body, chọn route và quyết định có tái sử dụng kết nối hay không. Khi **hai hop không đồng thuận**, proxy có thể cho rằng một chuỗi byte thuộc body của request A, trong khi origin cho rằng đó là đầu request B. Đây là nền tảng của **HTTP request smuggling** và nhiều lỗi liên quan.

Ví dụ ứng dụng:

- Proxy kiểm tra quyền truy cập và gửi request hợp lệ tới Netty.
- Proxy và Netty hiểu **khác nhau** về vị trí kết thúc request do các trường framing mâu thuẫn.
- Một phần byte mà proxy coi là body lại được Netty hiểu là request tiếp theo; request đó có thể đi qua đường kiểm soát khác với mong đợi.
- Kết quả có thể là trộn request, sai lệch response trên kết nối tái sử dụng, cache poisoning, truy cập route không được bảo vệ hoặc gắn sai người dùng với request.

Vì vậy, an toàn HTTP không chỉ là chống ký tự bất thường trong từng header. Hệ thống cần **đồng nhất cách tạo ranh giới request, diễn giải authority/path, xác định danh tính client và chuyển tiếp metadata** từ proxy tới origin.

**Nguyên tắc vận hành:** Edge phải áp dụng chính sách parse nghiêm ngặt; mỗi hop phải tạo thông điệp hợp lệ và nhất quán khi forward; origin phải tiếp tục xác thực tại ranh giới của mình. Một handler Netty chạy sau parser không thể sửa mọi sai lệch đã xảy ra trước đó.

## 2. HTTP/1.1 xác định ranh giới bản tin như thế nào?

Một request HTTP/1.1 trên TCP gồm dòng bắt đầu, các dòng header, dòng trống và body nếu có. TCP chỉ cung cấp **luồng byte**, không cung cấp sẵn ranh giới request.

~~~http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 17

{"cartId":"c-42"}
~~~

Các dòng trên được phân tách bằng **CRLF** trên wire; ví dụ hiển thị chúng bằng xuống dòng thông thường để dễ đọc. **Content-Length: 17** chỉ đúng khi body thực sự dài 17 byte theo encoding truyền tải (không phải 17 ký tự Unicode). Trong triển khai, cần dựa vào framing chuẩn thay vì đoán body từ lần đọc socket, dòng trắng trong dữ liệu hoặc thời điểm TCP FIN.

Theo HTTP/1.1, hai cơ chế quan trọng nhất để xác định body là:

- **Content-Length:** độ dài body theo byte khi không có Transfer-Encoding có quyền ưu tiên.
- **Transfer-Encoding:** mô tả transfer coding áp dụng với body; với framing HTTP/1.1 hợp lệ, mã hóa cuối **chunked** xác định điểm kết thúc body bằng cấu trúc chunk và chunk kết thúc.

Với request không có Transfer-Encoding và không có Content-Length, theo framing HTTP/1.1 thông thường độ dài body là **0**. Việc backend tự đọc thêm byte cho đến lúc socket đóng có thể phá vỡ ranh giới request tiếp theo khi dùng keep-alive.

| Tình huống trên wire | Rủi ro | Chính sách khuyến nghị |
| --- | --- | --- |
| Một Content-Length hợp lệ, phù hợp body | Framing dự đoán được | Cho phép trong hạn mức |
| Content-Length không phải số thập phân hợp lệ, âm hoặc tràn số | Độ dài bị hiểu khác nhau | Từ chối, đóng kết nối |
| Nhiều Content-Length, nhất là khác giá trị | Frontend/backend có thể chọn khác nhau | Từ chối tại edge; không tự chọn một giá trị |
| Content-Length xuất hiện cùng Transfer-Encoding | Hai nguồn xác định body, dễ lệch parser | Từ chối request mơ hồ trước khi forward |
| Transfer-Encoding lạ/không được hỗ trợ | Framing thiếu điểm kết thúc tin cậy | Từ chối, đóng kết nối |
| CRLF, header folding hoặc khoảng trắng cú pháp bất thường | Mỗi parser có thể chấp nhận khác nhau | Dùng parsing nghiêm ngặt, tránh sửa tùy tiện |
| Chunked hợp lệ | Cần parse chunk và trailer đúng | Chỉ cho phép khi toàn bộ chuỗi hỗ trợ đồng nhất |

**Lưu ý về tiêu chuẩn:** HTTP/1.1 quy định Transfer-Encoding có quyền ưu tiên so với Content-Length trong việc xác định framing; sự xuất hiện đồng thời là dấu hiệu đáng ngờ và không được chuyển nguyên trạng một cách mù quáng. Một số trường hợp Content-Length trùng nhau có thể được xử lý theo quy tắc chặt của tiêu chuẩn, nhưng chính sách phòng thủ đơn giản là **từ chối nhiều giá trị** ngay tại biên tiếp nhận. Chính sách này có thể khắt khe hơn khả năng chấp nhận của RFC và cần được kiểm tra với client hợp lệ.

## 3. Request smuggling: nơi hai parser bất đồng

### 3.1. Nhóm CL.TE, TE.CL và TE.TE

Tên nhóm thể hiện **proxy** và **backend** dựa trên quy tắc nào để kết thúc request:

- **CL.TE:** hop trước dùng Content-Length, hop sau dùng Transfer-Encoding.
- **TE.CL:** hop trước dùng Transfer-Encoding, hop sau dùng Content-Length.
- **TE.TE:** hai hop đều có xử lý Transfer-Encoding nhưng diễn giải khác nhau do cú pháp, token, duplicate header hoặc cách chuẩn hóa.

Ví dụ đầu vào mâu thuẫn, chỉ dùng để minh họa trạng thái cần loại bỏ:

~~~http
POST /checkout HTTP/1.1
Host: api.example.test
Content-Length: 5
Transfer-Encoding: chunked

...
~~~

Nếu hai parser chọn quy tắc không thống nhất, byte của cùng một TCP stream có thể bị chia thành các request khác nhau. Đặc biệt nguy hiểm khi proxy dùng một kết nối keep-alive đến origin để phục vụ nhiều người dùng: dữ liệu của một người có thể ảnh hưởng cách backend hiểu yêu cầu của người tiếp theo.

**Cách phòng thủ:**

1. Từ chối request có framing sai/mâu thuẫn trước khi đưa vào connection pool upstream.
2. Không forward nguyên văn các header framing đầu vào sau khi proxy đã giải mã body.
3. Proxy phải **tạo lại Content-Length** theo số byte thực sự chuyển tiếp, hoặc dùng một framing hợp lệ và được backend hỗ trợ.
4. Không cho bất kỳ hop nào “đoán cách sửa” một request mơ hồ theo quy tắc riêng.
5. Khi phát hiện lỗi parse hoặc framing, gửi phản hồi lỗi phù hợp và **đóng kết nối** để không tiếp tục diễn giải phần byte còn lại.

Một firewall kiểm tra keyword hoặc một regex ở tầng ứng dụng **không đủ** để ngăn request smuggling: parser đã có thể chia request sai trước khi regex chạy.

### 3.2. Vấn đề không giới hạn ở Content-Length

Các sai lệch khác cũng gây nguy hiểm:

- Chấp nhận **LF đơn lẻ** thay CRLF ở một hop nhưng hop khác chỉ chấp nhận CRLF.
- Cho phép whitespace trước dấu hai chấm trong tên header, ví dụ tên và dấu phân cách bị tách bằng khoảng trắng.
- Tiếp nhận header **obs-fold** (dòng tiếp theo bắt đầu bằng khoảng trắng) rồi gộp khác với backend.
- Gộp hay tách danh sách header không nhất quán; ví dụ một hop hiểu một chuỗi có dấu phẩy là hai giá trị Content-Length, hop khác coi là giá trị số duy nhất.
- Kiểm tra độ dài body theo ký tự Unicode thay vì **byte**, hoặc thay đổi mã hóa khi forward mà giữ nguyên Content-Length cũ.
- Chấp nhận đầu vào không hợp lệ rồi tiếp tục tái sử dụng kết nối và phân tích những byte chưa được tiêu thụ.

Đừng tự viết parser dựa trên chuỗi split theo CRLF để hỗ trợ HTTP/1.1. Sử dụng codec được duy trì, cấu hình parsing nghiêm ngặt và xác định chính xác hành vi của các proxy nằm trước nó.

## 4. Tính thống nhất về Host, authority và request-target

Framing đúng chưa đủ. Các thành phần có thể hiểu **đích của request** khác nhau.

HTTP/1.1 có các dạng request-target như:

- **origin-form:** /v1/orders?sort=recent, thường dùng với origin.
- **absolute-form:** https://api.example.test/v1/orders, thường thấy khi client nói chuyện với forward proxy.
- **authority-form:** host:port, dùng cho CONNECT.
- **asterisk-form:** *, dùng cho OPTIONS nhắm tới toàn server.

**Host** trong HTTP/1.1 và **:authority** trong HTTP/2 xác định authority cần được liên kết với route, virtual host, TLS/SNI và kiểm tra quyền. Nếu proxy định tuyến theo một authority nhưng Netty hoặc app kiểm tra một authority khác, có thể xảy ra host confusion, chuyển hướng sai, tạo URL đặt lại mật khẩu sai domain hoặc lách chính sách theo host.

Thiết lập hợp đồng ở ranh giới:

1. Xác định trước danh sách host/domain/port được phục vụ; từ chối authority trống, không hợp lệ hoặc không được phép.
2. Với HTTP/1.1, yêu cầu một Host hợp lệ theo chính sách origin; kiểm tra trường này cùng request-target. Không âm thầm chọn một trong nhiều Host.
3. Nếu reverse proxy chấp nhận absolute-form ở phía client, phải xác minh authority trong target phù hợp chính sách và chuyển sang origin-form hợp lệ khi đưa cho Netty origin.
4. Khi có TLS giữa client và proxy, kiểm soát sự phù hợp giữa SNI, host được chọn và chứng chỉ/quy tắc định tuyến; Netty có thể ở sau một kết nối TLS riêng hoặc kết nối nội bộ đã được bảo vệ.
5. Đảm bảo cache key, authorization policy, routing và application URL generation đều sử dụng **cùng cách biểu diễn authority chuẩn hóa**.

Không lấy Host chưa xác thực để tạo link tuyệt đối trong email hoặc redirect. Nếu app cần tên miền công khai, nên lấy từ cấu hình/allowlist hoặc metadata đã được proxy tin cậy kiểm soát.

## 5. Chuẩn hóa URI/path: thống nhất trước khi cấp quyền và định tuyến

Hãy xét một rule của proxy: chặn đường dẫn **/admin**, trong khi router phía Netty dùng một thư viện decode khác. Các biến thể như **%2F**, **%2e**, **%252e**, nhiều dấu gạch chéo, dấu chấm trong đường dẫn, UTF-8 không hợp lệ hoặc dấu phân cách được escape có thể bị hiểu thành các route khác nhau tùy thứ tự decode và normalization.

Các câu hỏi phải được giải quyết thành quy tắc chung:

| Thành phần | Cần thống nhất điều gì? |
| --- | --- |
| Percent-encoding | Decode bao nhiêu lần, ở tầng nào, xử lý escape không hợp lệ ra sao? |
| Slash và encoded slash | **%2F** có được biến thành dấu / trước khi match route hay bị từ chối? |
| Dot segment | **.**, **..**, **%2e** có được normalize trước authorization không? |
| Dấu / lặp và dấu \ | Có giữ nguyên, gộp hay từ chối? Backslash có được diễn giải là separator không? |
| Query string | Dấu + có là space trong context form, duplicate parameters xử lý thế nào? |
| UTF-8 | Có từ chối byte sequence không hợp lệ và Unicode normalization không thống nhất không? |
| HTTP method | Method có được chuẩn hóa bằng cùng quy tắc không? Case của method là có ý nghĩa |
| Dấu ? và # | Đâu là ranh giới path/query? Fragment không thuộc request-target gửi lên HTTP server |

**Quy trình an toàn:** định nghĩa một biểu diễn path thống nhất để route, xác thực và cấp quyền; thực hiện **cùng chuỗi bước** ở nơi đưa ra quyết định bảo mật và nơi xử lý request. Nếu proxy và origin không thể chia sẻ chính sách, hãy loại bỏ các dạng mơ hồ ở biên thay vì cố gắng “sửa” chúng theo hai cách khác nhau.

Đối với chữ ký HMAC, cần đặc biệt cẩn thận: chữ ký tính trên **byte gốc**, trên canonical URI hay trên request sau proxy rewrite? Client, proxy và origin phải thống nhất một phép canonicalization duy nhất; không ký theo một biểu diễn rồi cấp quyền theo một biểu diễn khác. Có thể lưu raw request-target và normalized route riêng cho chẩn đoán, nhưng tuyệt đối không dùng log để thay thế kiểm tra tại thời điểm request.

## 6. Forwarded headers và ranh giới tin cậy giữa proxy – Netty

Những header như **X-Forwarded-For**, **X-Forwarded-Host**, **X-Forwarded-Proto** và chuẩn **Forwarded** thường mô tả thông tin của client trước proxy. Chúng là **input không đáng tin cậy nếu client có thể tự gửi tới origin hoặc proxy không làm sạch chúng**.

Ví dụ:

~~~text
Client ngoài Internet
  └─ gửi X-Forwarded-For: 127.0.0.1
       └─ Reverse proxy
            └─ Netty kiểm tra IP như localhost => sai nếu tin trực tiếp
~~~

Biện pháp:

1. Chỉ chấp nhận kết nối trực tiếp đến origin từ **proxy được ủy quyền** (firewall/ACL, mạng riêng và xác thực kênh khi cần). Không dựa vào một header làm bằng chứng rằng request đã đi qua proxy.
2. Ở edge, **xóa hoặc tái tạo** các forwarded headers theo hợp đồng. Khi có nhiều proxy, xác định rõ thứ tự và danh sách hop đáng tin.
3. Ở origin, chỉ xử lý thông tin forwarded khi peer trực tiếp là proxy tin cậy; không lấy IP đầu tiên trong danh sách làm client thực nếu không có thuật toán nhận diện chuỗi hop hợp lệ.
4. Định nghĩa một nguồn chính thức cho scheme, host, client IP và request ID sau khi xác thực/chuẩn hóa; tránh nhiều middleware cùng sửa metadata.
5. Không sử dụng forwarded headers thô làm căn cứ duy nhất cho authentication, authorization, rate limit, callback URL hoặc chính sách HTTPS redirect.

Với kết nối HTTP nội bộ, **remoteAddress()** của Netty thường chỉ là IP proxy. Không được mặc nhiên coi đó là địa chỉ của end user. Với TLS offload tại edge, origin có thể nhận HTTP nội bộ; chỉ có thông tin scheme được proxy tin cậy xác nhận mới giúp app biết client ban đầu dùng HTTPS.

## 7. Hop-by-hop headers phải được tái tạo khi forward

Một số header chỉ có ý nghĩa trên **một kết nối HTTP**, không phải metadata end-to-end. Ví dụ gồm **Connection**, **Keep-Alive**, **Proxy-Connection** (header không chuẩn nhưng vẫn gặp), **Transfer-Encoding**, **TE**, **Trailer**, **Upgrade** cùng các header được liệt kê bằng token trong Connection.

Ví dụ:

~~~http
GET /v1/profile HTTP/1.1
Host: api.example.test
Connection: keep-alive, X-Internal-Role
X-Internal-Role: admin
~~~

Nếu proxy chỉ xóa tên **Connection** mà giữ nguyên các header được liệt kê trong đó, metadata ngoài ý muốn có thể lọt qua ranh giới tin cậy. Một proxy đúng phải hiểu và loại bỏ các field được khai báo là hop-by-hop **theo Connection** và chỉ thêm lại những field thật sự cần cho kết nối kế tiếp.

Đặc biệt:

- Đừng forward nguyên trạng **Transfer-Encoding** hoặc **Connection** từ request của client đến backend sau khi biến đổi body.
- Khi giải mã chunked, reframe body chuẩn bằng Content-Length mới hoặc framing hợp lệ khác đã được thống nhất.
- Nếu có **Upgrade**, WebSocket hoặc CONNECT, đây là **chế độ giao thức khác** với những trạng thái và ranh giới riêng. Chỉ cho phép trên route được cấu hình và có handshake hợp lệ; từ chối upgrade ngẫu nhiên.
- Trailer phải được hỗ trợ một cách có chủ ý. Không đưa dữ liệu từ trailer vào metadata bảo mật mà proxy/app không cùng quy tắc xử lý.

Sử dụng thư viện HTTP/proxy có hỗ trợ đúng semantics thay vì viết một vòng lặp copy mọi header giữa hai socket.

## 8. Thiết kế pipeline HTTP/1.1 ở Netty

Netty vận hành theo **EventLoop → Channel → ChannelPipeline → Handler**. Với HTTP/1.1, pipeline tối thiểu có thể gồm:

~~~mermaid
flowchart LR
    T[TLS nếu terminate tại Netty] --> C[HttpServerCodec]
    C --> V[FramingPolicyHandler]
    V --> A[HttpObjectAggregator]
    A --> R[Auth / route / business handler]
~~~

Ý nghĩa:

- **SslHandler** nếu Netty là nơi chấm dứt TLS; nếu reverse proxy offload TLS, phải bảo vệ chặng nội bộ bằng thiết kế mạng phù hợp.
- **HttpServerCodec** giải mã byte thành các đối tượng HttpRequest/HttpContent và mã hóa response.
- **FramingPolicyHandler** áp đặt chính sách bổ sung ngay sau decode, trước khi gom body.
- **HttpObjectAggregator** gom một request thành FullHttpRequest với giới hạn kích thước. Dùng khi API có body nhỏ/giới hạn rõ ràng; request lớn nên streaming có kiểm soát.
- Handler ứng dụng xác thực, chọn route và xử lý nghiệp vụ trên request **đã được chấp nhận theo chính sách giao thức**.

Ví dụ cấu hình minh họa bằng Netty 4.x:

~~~java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;

final class HttpOriginInitializer extends ChannelInitializer<SocketChannel> {
    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        // Thêm SslHandler ở đầu pipeline nếu Netty terminate TLS.
        p.addLast("http1-codec", new HttpServerCodec(
                4096,  // maxInitialLineLength, byte
                8192,  // maxHeaderSize, byte
                8192   // maxChunkSize, byte
        ));
        p.addLast("framing-policy", new StrictFramingHandler());
        p.addLast("aggregate", new HttpObjectAggregator(1_048_576));
        p.addLast("application", new ApplicationHandler());
    }
}
~~~

**Các con số chỉ là cấu hình minh họa**; phải điều chỉnh theo nhu cầu thực tế, hạn mức ở gateway và bộ kiểm thử thực tế. HttpObjectAggregator chỉ giới hạn **nội dung request được gom**, không thay thế hạn mức kết nối đồng thời, số header, header decoding timeout hay tốc độ gửi body.

### 8.1. Ví dụ chính sách HTTP/1.1 cho origin chỉ hỗ trợ Content-Length

Ứng dụng giả định đứng sau reverse proxy đáng tin, **chỉ nhận HTTP/1.1 với tối đa một Content-Length**; edge có trách nhiệm giải mã chunked từ client (nếu chấp nhận) rồi dựng request mới hợp lệ. Origin cố ý **không hỗ trợ Transfer-Encoding ở đầu vào** để giảm số kiểu framing cần đồng bộ.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http.*;
import io.netty.util.ReferenceCountUtil;
import java.util.List;

final class StrictFramingHandler extends ChannelInboundHandlerAdapter {
    private static final long MAX_BODY_BYTES = 1_048_576L;
    private boolean rejected;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (rejected) {
            ReferenceCountUtil.release(msg);
            return;
        }
        if (msg instanceof HttpRequest request && !allowed(request)) {
            rejected = true;
            ReferenceCountUtil.release(msg);

            FullHttpResponse response = new DefaultFullHttpResponse(
                    HttpVersion.HTTP_1_1,
                    HttpResponseStatus.BAD_REQUEST,
                    Unpooled.EMPTY_BUFFER
            );
            response.headers().set(HttpHeaderNames.CONTENT_LENGTH, 0);
            response.headers().set(
                    HttpHeaderNames.CONNECTION, HttpHeaderValues.CLOSE
            );
            ctx.writeAndFlush(response).addListener(ChannelFutureListener.CLOSE);
            return;
        }
        ctx.fireChannelRead(msg);
    }

    private boolean allowed(HttpRequest request) {
        if (!request.decoderResult().isSuccess()) return false;
        if (!HttpVersion.HTTP_1_1.equals(request.protocolVersion())) {
            return false;
        }

        HttpHeaders h = request.headers();
        List<String> hosts = h.getAll(HttpHeaderNames.HOST);
        if (hosts.size() != 1 || hosts.get(0).isBlank()) return false;

        // Chính sách của origin này chỉ chấp nhận framing Content-Length.
        if (h.contains(HttpHeaderNames.TRANSFER_ENCODING)) return false;

        List<String> lengths = h.getAll(HttpHeaderNames.CONTENT_LENGTH);
        if (lengths.size() > 1) return false;
        if (lengths.isEmpty()) return true; // request không có body

        String raw = lengths.get(0);
        if (!raw.matches("0|[1-9][0-9]*")) return false;
        try {
            return Long.parseLong(raw) <= MAX_BODY_BYTES;
        } catch (NumberFormatException e) {
            return false;
        }
    }
}
~~~

Đoạn mã chỉ là **minh họa lớp chính sách sau khi codec parse**, không phải một HTTP parser thay thế hoặc bản triển khai production đầy đủ. Cần bổ sung **Host/authority allowlist**, route validation, cấu hình chặn các cú pháp wire mơ hồ trong parser ở proxy, xử lý timeout và backpressure. Ví dụ yêu cầu Java hỗ trợ kiểu cú pháp hiện đại như pattern matching cho instanceof và phương thức String.isBlank.

Một số parser có thể gộp, từ chối hoặc chuẩn hóa header **trước khi handler nhìn thấy nó**. Vì vậy, việc gọi getAll(Content-Length) trong handler không chứng minh rằng wire ban đầu không có header trùng. Nếu chính sách yêu cầu từ chối trường hợp đó, **edge và decoder phải thực sự áp dụng chính sách trước khi mất thông tin wire**. Với phiên bản Netty đang sử dụng, cần kiểm tra tùy chọn validation và xử lý duplicate Content-Length của decoder/codec, rồi kiểm thử bằng byte thực tế.

**Quan trọng:** chính sách trong ví dụ cho phép chỉ một Content-Length, không đảm bảo handler tự phát hiện body thiếu byte; cơ chế decode và timeout phải chịu trách nhiệm phát hiện incomplete body. Các request có body nhưng không có Content-Length sẽ bị decoder hiểu là body 0 theo HTTP/1.1, vì vậy việc kiểm soát request smuggling vẫn đòi hỏi đồng nhất parser ở mọi hop.

### 8.2. Decode lỗi và quản lý ByteBuf

Đối tượng Netty có thể mang **decoderResult()** báo lỗi parse. Đừng giả định cứ nhận được HttpRequest là đầu vào hợp lệ. Nếu parse hỏng:

1. Ghi metric/log giới hạn thông tin nhạy cảm; tránh echo lại raw dữ liệu không đáng tin.
2. Trả 400 hoặc lỗi phù hợp khi còn có thể trả response đúng framing.
3. **Đóng Channel** để tránh tiếp tục parse phần luồng byte đã mất đồng bộ.
4. Giải phóng đúng những object đã nhận nhưng không chuyển tiếp, đặc biệt **HttpContent/ByteBuf**. Handler dùng SimpleChannelInboundHandler có cơ chế auto-release; ChannelInboundHandlerAdapter cần quản lý ownership rõ ràng khi drop message.

Không chuyển xử lý HTTP bằng JDBC hay thao tác I/O chặn vào EventLoop. Khi app xử lý bất đồng bộ, hãy copy dữ liệu cần giữ hoặc retain/release ByteBuf một cách chính xác. Không lưu ByteBuf trong queue vô hạn hoặc tái sử dụng buffer đã release.

## 9. HTTP/2, chuyển đổi protocol và lỗi downgrade

HTTP/2 dùng **frame có độ dài được chỉ rõ ở tầng protocol**, không dùng cú pháp chunked HTTP/1.1 trên wire. Một HTTP/2 frontend có thể chuyển request sang HTTP/1.1 backend:

~~~mermaid
flowchart LR
    C[Client HTTP/2] --> P[Proxy parse HEADERS + DATA]
    P --> D[Chuyển đổi thành HTTP/1.1]
    D --> O[Netty HttpServerCodec]
~~~

Rủi ro xuất hiện nếu proxy mang các field từ HTTP/2 sang HTTP/1.1 mà không tái dựng ranh giới body thống nhất:

- **H2.CL:** Content-Length khai báo trong HTTP/2 không khớp tổng DATA bytes, nhưng proxy vẫn forward độ dài sai cho H1.
- **H2.TE:** một field Transfer-Encoding không hợp lệ lọt qua gateway, khiến backend H1 chọn cơ chế framing khác.
- **Pseudo-header** như **:method**, **:scheme**, **:authority**, **:path** bị thiếu, trùng hoặc dịch sai thành Host/request-target.
- Header không hợp lệ hoặc không được phép của HTTP/2 bị chuyển thành header H1 với ý nghĩa khác.

HTTP/2 không cho phép tùy tiện dùng **Connection** và các connection-specific fields. Trường **TE** trong request HTTP/2, nếu dùng, chỉ có giá trị **trailers** theo quy tắc protocol; đây **không phải** sự cho phép forward nguyên trạng Transfer-Encoding của H1.

Quy tắc chuyển đổi an toàn:

1. Validate HTTP/2 frame, pseudo-header, trường cấm và quan hệ giữa Content-Length (nếu có) với số byte body thực nhận.
2. Chọn một authority/method/path thống nhất; không ghép nối bản sao header tùy ý.
3. Khi dựng HTTP/1.1, tạo lại framing từ **body đã được xác định rõ ranh giới**; không chuyển nguyên các field framing không hợp lệ.
4. Từ chối những request không thể chuyển đổi không nhập nhằng.
5. Kiểm thử cả **h2c** và TLS/ALPN nếu hệ thống có hỗ trợ; không đưa HTTP/2 frame vào HttpServerCodec cho HTTP/1.1.

Trong Netty, HTTP/2 cần pipeline chuyên dụng (ví dụ nhóm **Http2FrameCodec / Http2MultiplexHandler**), giới hạn stream, flow control và timeout tương ứng. Không giả định cấu hình HttpServerCodec và HttpObjectAggregator ở ví dụ H1 đã bảo vệ được toàn bộ đường H2.

## 10. Giới hạn tài nguyên cũng là bảo vệ parser

Parser có thể xử lý request hợp lệ về cú pháp nhưng vẫn làm cạn bộ nhớ/CPU:

| Tài nguyên | Kiểm soát |
| --- | --- |
| Dòng request và header | Giới hạn chiều dài initial line, kích thước header, số field, tên/value hợp lệ |
| Body | Giới hạn số byte sau khi decode; chọn aggregator hoặc streaming có quota |
| Chunked | Giới hạn tổng body, số chunk/trailer, timeout giữa các phần |
| Kết nối mở lâu | Idle timeout, header-read timeout, body-read timeout, giới hạn tốc độ tối thiểu khi cần |
| HTTP/2 | Giới hạn concurrent streams, header list size, flow-control window, frame size |
| Decompression | Giới hạn kích thước sau giải nén và tỷ lệ expansion; phát hiện zip bomb |
| Ứng dụng | Giới hạn pending task, DB pool, số request đồng thời, rate limit theo principal đã xác thực |
| Response output | Theo dõi Channel.isWritable(), write-buffer watermarks và backpressure |

**Slowloris** tận dụng việc gửi header/body cực chậm để giữ connection. Chỉ giới hạn kích thước không giải quyết được; cần deadline cho từng giai đoạn nhận dữ liệu. **IdleStateHandler** hữu ích để phát hiện nhàn rỗi, nhưng phải định nghĩa rõ nó có đủ cho mục tiêu “hoàn thành header trong X giây” hay không; một client cố ý gửi rất ít byte đều đặn có thể né timeout idle đơn giản. Đối với body lớn, ưu tiên streaming với hạn mức và cơ chế ngừng đọc/khôi phục đọc khi downstream không theo kịp.

Cũng cần phân biệt **Content-Length** trước giải nén với kích thước dữ liệu sau giải nén. Nếu proxy giải nén rồi forward, phải tái tạo đúng body framing và áp dụng hạn mức **sau biến đổi**.

## 11. Bảng hợp đồng nhất quán giữa các hop

Trước khi triển khai, các nhóm phụ trách gateway, proxy và Netty origin cần thống nhất bằng cấu hình có thể kiểm thử:

| Thuộc tính | Edge/proxy | Netty origin |
| --- | --- | --- |
| Phiên bản giao thức | H1/H2 được phép, điều kiện downgrade | Biết chính xác H1 hay H2 được nhận |
| Framing request | Từ chối CL/TE mâu thuẫn, decode và tái dựng body | Parse nghiêm ngặt, kiểm tra decoderResult, giới hạn body |
| Header không hợp lệ | Không tự “sửa” đầu vào mơ hồ rồi forward | Từ chối parser error, đóng Channel |
| Host và authority | Validate allowlist, đồng nhất Host/:authority/target | Kiểm tra route/authority dự kiến |
| URI/path | Canonicalization được định nghĩa thống nhất | Authorization và router dùng cùng chuẩn |
| Forwarded metadata | Xóa metadata client giả mạo; thiết lập từ kết nối đã biết | Chỉ tin khi peer là proxy ủy quyền |
| Hop-by-hop fields | Strip theo Connection và tạo field kết nối mới | Không dùng field chưa kiểm soát |
| Timeout/limits | Hạn chế ở biên và connection pool upstream | Hạn chế per-Channel, body, pending, EventLoop |
| Lỗi parse | 4xx và không gửi byte mơ hồ vào pool | Trả lỗi có kiểm soát và đóng kết nối lỗi |
| Observability | Correlation ID, loại reject, protocol/version | Metric parser/rejected, timeout, close reason |

**Thiết kế ưu tiên:** reverse proxy forward các request **đã được xác nhận ranh giới**, với framing mới và metadata tin cậy được xây dựng rõ ràng. Khi một request sai không thể được hiểu duy nhất, từ chối nó thay vì cố tương thích.

## 12. Kiểm thử qua proxy thật và EmbeddedChannel

Kiểm tra một handler Netty bằng **EmbeddedChannel** là hữu ích, nhưng **không đủ** để kết luận proxy và origin đồng nhất. Cần ít nhất hai lớp kiểm thử:

### 12.1. Test parser và pipeline Netty

Dùng EmbeddedChannel với HttpServerCodec và guard, đưa vào **ByteBuf chứa byte HTTP/1.1** để xác minh decoderResult, thông báo lỗi, hành vi đóng Channel và giải phóng buffer. Ví dụ skeleton:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.util.CharsetUtil;

// Trong test có assertion framework phù hợp:
EmbeddedChannel channel = new EmbeddedChannel(
        new HttpServerCodec(4096, 8192, 8192),
        new StrictFramingHandler()
);

// Input hợp lệ nhưng vi phạm chính sách origin: có Transfer-Encoding.
String raw = "POST /orders HTTP/1.1\r\n"
        + "Host: api.example.test\r\n"
        + "Transfer-Encoding: chunked\r\n"
        + "\r\n0\r\n\r\n";
channel.writeInbound(Unpooled.copiedBuffer(raw, CharsetUtil.US_ASCII));
channel.runPendingTasks();
channel.runScheduledPendingTasks();

// Kỳ vọng guard không forward request tới application;
// pipeline tạo 400 và đóng kết nối. Đọc outbound và giải phóng buffer.
channel.finishAndReleaseAll();
~~~

Sự kiện write outbound và close trong EmbeddedChannel có thể cần chạy pending/scheduled tasks; khi viết assertion thật, phải đọc response **trước** khi gọi finishAndReleaseAll và xác nhận trạng thái Channel tại checkpoint thích hợp. Ví dụ này là khung để bổ sung test, không khẳng định bản thân đã chạy hay đã pass.

Một guard sau codec **không được dùng làm bằng chứng duy nhất** rằng Netty đã từ chối toàn bộ cách viết header mơ hồ trên wire; phải kiểm tra codec bằng raw bytes và kết quả end-to-end.

### 12.2. Ma trận integration test: client → proxy → Netty

Mỗi case cần quan sát cả **status/connection close**, số request backend thực sự nhận, route được thực thi và ID/correlation giữa các hop. Dùng backend kiểm thử vô hại ghi counter thay cho thao tác nghiệp vụ thật.

| Case | Input / tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 1 | H1 request hợp lệ, Content-Length khớp body | Đến đúng route, đúng một request |
| 2 | Hai Content-Length khác nhau | Bị loại ở biên, không đến handler |
| 3 | Hai Content-Length giống nhau | Bị loại theo strict policy đã chọn |
| 4 | Content-Length kết hợp Transfer-Encoding | Bị từ chối, không giữ upstream connection lỗi |
| 5 | Transfer-Encoding sai hoặc không được hỗ trợ | Bị từ chối, kết nối đóng an toàn |
| 6 | Whitespace trước dấu : hoặc header folding bị cấm | Bị parser/proxy từ chối nhất quán |
| 7 | Host trùng, authority không khớp absolute-form | Bị từ chối hoặc normalize theo hợp đồng duy nhất, không định tuyến sai |
| 8 | Path có %2F, %2e, %252e, dấu / lặp | Proxy và origin chọn cùng route/policy hoặc cùng từ chối |
| 9 | Client tự gửi X-Forwarded-For/X-Forwarded-Proto | Metadata giả mạo không ảnh hưởng quyết định bảo mật |
| 10 | Connection liệt kê một header tùy chỉnh | Header hop-by-hop không lọt tới logic tin cậy |
| 11 | H2 có Content-Length khác số DATA bytes; downgrade sang H1 | Bị từ chối trước khi tạo request H1 |
| 12 | HTTP/2 có field cấm, pseudo-header bất thường | Parser hoặc gateway từ chối |
| 13 | Chunked hợp lệ ở edge, origin chỉ nhận CL | Proxy tái tạo Content-Length khớp body; origin chỉ xử lý một request |
| 14 | Gửi header rất chậm hoặc body quá hạn mức | Timeout/413 hoặc lỗi thích hợp, không ngốn tài nguyên vô hạn |
| 15 | Một request hỏng ngay trước request hợp lệ trên cùng TCP connection | Không tái sử dụng connection bị mất đồng bộ để xử lý phần đuôi |

Đối với ca có kỳ vọng đóng kết nối, cần kiểm tra **không còn byte thừa** được tái diễn giải thành request tiếp theo ở backend. Khi chạy nhiều proxy hoặc nhiều phiên bản thư viện, tạo một bộ test chạy định kỳ trên **cùng phiên bản và cấu hình production**; nâng cấp proxy, Netty hoặc HTTP/2 gateway đều có thể thay đổi hành vi parsing.

Đối với hệ thống cho phép chunked, thêm test chunk extensions, trailer, chunk size và các trường hợp truncated body. Đối với WebSocket hoặc CONNECT, kiểm thử riêng đường upgrade/tunnel để chắc chắn một protocol không bị diễn giải theo quy tắc protocol khác.

### 12.3. Quan sát và ứng cứu

Nên đo và gắn cảnh báo cho:

- Số request bị từ chối theo nhóm: **invalid framing, invalid header, invalid URI, authority mismatch, body limit**.
- Tỷ lệ 400/413/431/408 theo proxy và origin (mã trả thực tế tùy điều kiện).
- Sự cố connection close khi decode, số request mỗi upstream connection và độ lệch giữa proxy request count với origin request count.
- Tăng bất thường về request-target lạ, header trùng, downgrade failure hoặc số stream HTTP/2.
- Độ trễ EventLoop, pending tasks, direct memory/ByteBuf allocation và backpressure.

Log nên chứa request ID, route đã chuẩn hóa, peer proxy, loại lỗi và phiên bản protocol; **giới hạn/truncate và mã hóa an toàn** các phần trích từ request không đáng tin. Không log Authorization, cookie, token hay raw body nhạy cảm. Tránh để log ingestion tự trở thành nạn nhân của request có kích thước quá lớn.

## 13. Bài tập thực hành

**Bối cảnh:** Một API Netty cung cấp **POST /v1/payments** sau reverse proxy. Proxy nhận HTTP/2 từ Internet và chuyển về HTTP/1.1. App cấp quyền dựa trên route và địa chỉ client; một số request có body lớn và dùng chunked ở phía HTTP/1.1 client.

**Yêu cầu thiết kế:**

1. Viết bảng hợp đồng cho **Host/:authority**, URI, Content-Length, Transfer-Encoding, Forwarded và Connection. Nêu rõ hop nào được parse, tái tạo, cho phép hoặc từ chối mỗi field.
2. Vẽ pipeline Netty cho H1 origin, chỉ ra vị trí kiểm tra decoderResult, giới hạn header/body, authentication và xử lý business.
3. Nêu cách proxy chuyển HTTP/2 DATA sang H1 body mà không dùng lại Content-Length sai và cách xử lý request bị mâu thuẫn framing.
4. Lập test cho hai Content-Length, CL+TE, Host mismatch, spoofed X-Forwarded-For và path có encoded slash; mỗi test chỉ ra status, kết nối và counter phía backend.
5. Thiết kế timeout và backpressure cho client gửi body chậm để EventLoop không bị nghẽn hoặc giữ bộ nhớ vô hạn.

**Tiêu chí hoàn thành:** Không có request nào được origin xử lý theo ranh giới, route hay identity khác với kết quả mà proxy đã dùng để kiểm soát bảo mật. Request mơ hồ bị loại bỏ trước khi vào business handler, kết nối sai framing được đóng an toàn, và các giới hạn tài nguyên được kiểm chứng bằng test.

## 14. Ghi nhớ

Bảo vệ HTTP parser là bài toán **đồng nhất thông điệp qua mọi hop**. Cần parse HTTP nghiêm ngặt, từ chối framing mâu thuẫn, xác minh authority/path cùng một chính sách, tái tạo hop-by-hop/forwarded headers có kiểm soát và thiết kế riêng đường HTTP/2 downgrade. Trong Netty, codec, handler và EventLoop phải được đặt đúng vị trí để chặn lỗi sớm, giới hạn bộ nhớ và không chặn xử lý mạng.

**Tài liệu tiêu chuẩn để tra cứu khi triển khai:** RFC 9110 (HTTP Semantics), RFC 9112 (HTTP/1.1), RFC 9113 (HTTP/2), cùng tài liệu API chính thức của đúng phiên bản Netty/proxy đang dùng.

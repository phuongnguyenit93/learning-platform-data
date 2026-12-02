# Lợi ích, chi phí và trường hợp không cần dùng trực tiếp Netty

> **Chương: Tổng quan Netty.** Mục tiêu của bài này là biết **khi nào nên tự xây client/server mạng bằng Netty**, khi nào nên dùng framework hoặc thư viện cấp cao, và cần dự trù những trách nhiệm kỹ thuật nào nếu chọn Netty trực tiếp.

## 1. Câu hỏi kiến trúc cần trả lời

Netty là một bộ công cụ xây dựng ứng dụng mạng **bất đồng bộ, hướng sự kiện**, thường dùng để triển khai TCP server/client, UDP, giao thức tùy biến và những thành phần xử lý nhiều kết nối đồng thời. Netty cung cấp các khối xây dựng như `EventLoop`, `Channel`, `ChannelPipeline`, `ByteBuf`, codec và các handler. Ứng dụng vẫn phải quyết định giao thức, quản lý tài nguyên, kiểm soát tải và xử lý lỗi.

Cần phân biệt ba tình huống:

1. **Dùng Netty trực tiếp:** ứng dụng tự tạo `Bootstrap`/`ServerBootstrap`, `EventLoopGroup`, thiết lập pipeline và vòng đời `Channel`.
2. **Dùng Netty gián tiếp:** ứng dụng dùng một framework/SDK xây trên Netty (ví dụ Reactor Netty hoặc transport Netty của gRPC Java). Framework đã quản lý phần lớn hạ tầng mạng.
3. **Không dùng Netty:** ứng dụng dùng JDK networking, HTTP client, servlet container hoặc một công nghệ khác phù hợp với bài toán.

Quyết định không phải "Netty có nhanh không?" mà là **"Mức kiểm soát tầng mạng do Netty cung cấp có đủ giá trị để bù cho chi phí tự quản lý hay không?"**

Ví dụ: một dịch vụ REST chỉ nhận JSON và truy vấn cơ sở dữ liệu thường cần framework web, validation, authentication và transaction hơn là quyền tự định nghĩa `ChannelPipeline`. Ngược lại, một gateway giao tiếp với thiết bị theo giao thức TCP nhị phân riêng có thể cần kiểm soát từng khung tin, timeout, trạng thái kết nối và cơ chế điều tiết đọc/ghi mà Netty cung cấp.

## 2. Netty trực tiếp đem lại lợi ích gì?

### 2.1. Tổ chức nhiều kết nối với mô hình bất đồng bộ

Một `EventLoop` thường xử lý sự kiện I/O của nhiều `Channel` trên một luồng. Ứng dụng không cần cấp một luồng hệ điều hành riêng cho mỗi kết nối TCP. Các handler nhận sự kiện khi có dữ liệu, khi kết nối thay đổi trạng thái hoặc khi thao tác ghi hoàn tất.

**Giá trị thực tế:** phù hợp với server có nhiều kết nối kéo dài, lưu lượng không đều, hoặc có nhiều thời gian chờ I/O. Tuy nhiên, số kết nối lớn **không tự động đồng nghĩa** với thông lượng cao: CPU, băng thông, bộ nhớ, TLS, số byte đang chờ ghi và tốc độ xử lý nghiệp vụ vẫn quyết định giới hạn thực tế.

**Điều kiện:** không thực hiện tác vụ chặn lâu trên `EventLoop`. Ví dụ gọi JDBC đồng bộ, `Thread.sleep`, đọc tệp chặn hoặc gọi API đồng bộ bên trong `channelRead0` có thể khiến nhiều kết nối cùng luồng bị chậm. Tác vụ chặn phải được đưa sang executor thích hợp hoặc một thành phần xử lý ngoài event loop; kết quả được chuyển lại qua API bất đồng bộ với quy tắc quản lý thứ tự rõ ràng.

### 2.2. Xây pipeline xử lý giao thức thành nhiều lớp

`ChannelPipeline` cho phép ghép các `ChannelHandler` theo trách nhiệm:

~~~text
Dữ liệu TCP đến
    ↓
Giới hạn độ dài frame
    ↓
Tách frame → giải mã → xác thực/kiểm tra → nghiệp vụ
    ↓
Tạo phản hồi → mã hóa → ghép frame
    ↓
Dữ liệu TCP đi
~~~

Có thể thay codec, thêm timeout handler, logging hoặc TLS handler mà không phải viết lại toàn bộ vòng đọc socket. **Thứ tự handler có ý nghĩa:** đường inbound và outbound đi qua các handler theo hướng khác nhau.

**Giá trị thực tế:** đặc biệt hữu ích với giao thức nhị phân tự thiết kế, máy chủ proxy, gateway hoặc hệ thống cần nhiều bước chuyển đổi dữ liệu.

### 2.3. Kiểm soát bộ đệm và số lần sao chép

`ByteBuf` cung cấp API đọc/ghi byte, chỉ số reader/writer, slicing và vùng nhớ heap/direct. Một số đường truyền và thao tác có thể giảm sao chép không cần thiết khi được thiết kế đúng.

**Đổi lại:** `ByteBuf` có thể dùng **reference counting**. Một handler giữ lại buffer sau khi callback kết thúc cần quản lý `retain()`/`release()` chính xác. Rò rỉ direct memory có thể gây cạn tài nguyên dù heap Java trông vẫn bình thường. Không nên xem "zero-copy" là lời hứa không sao chép dữ liệu trong mọi tầng hoặc mọi hệ điều hành.

### 2.4. Kiểm soát transport và hành vi kết nối

Netty hỗ trợ các kiến trúc dựa trên TCP và UDP; những transport native như epoll/kqueue có thể được chọn khi môi trường triển khai hỗ trợ và được cấu hình phù hợp. Ứng dụng có thể điều chỉnh backlog, socket options, thời gian chờ, keepalive, logic tái kết nối, giới hạn frame và chiến lược đọc/ghi.

- **TCP:** là luồng byte có thứ tự; không giữ nguyên ranh giới từng lần `write` của bên gửi. Ứng dụng phải thiết kế framing (ví dụ length-prefix hoặc delimiter).
- **UDP:** giữ ranh giới datagram, nhưng gói có thể mất, đến sai thứ tự hoặc trùng. Nếu giao thức yêu cầu xác nhận, retry, chống trùng lặp, ứng dụng phải tự xử lý hoặc dùng giao thức/thư viện phù hợp.
- **TLS:** có thể tích hợp qua `SslHandler`, nhưng vẫn cần cấu hình chứng thư, trust, phiên bản/protocol và chính sách bảo mật thích hợp.

### 2.5. Có công cụ kiểm thử logic pipeline

`EmbeddedChannel` cho phép đưa dữ liệu inbound/outbound vào pipeline để kiểm tra decoder, encoder, handler và một phần hành vi sự kiện mà không cần mở socket thật. Việc này giúp phát hiện lỗi framing, thứ tự handler và quản lý buffer từ sớm.

**Giới hạn:** kiểm thử `EmbeddedChannel` không thay thế integration test với socket, TLS, tải cao, reconnect hoặc môi trường mạng thực.

## 3. Chi phí phải trả khi dùng Netty trực tiếp

Lợi ích kiểm soát đến cùng trách nhiệm. Chi phí lớn nhất thường nằm ở **mã hạ tầng, kiểm thử và vận hành lâu dài**, chứ không chỉ ở việc thêm dependency.

| Khoản chi phí | Vấn đề có thể xảy ra | Việc đội phát triển phải sở hữu |
|---|---|---|
| Vòng đời kết nối | Kết nối treo, đóng không sạch, tăng số file descriptor | Bind/connect/close, timeout, shutdown, quản lý tài nguyên |
| `EventLoop` | Một handler chặn làm chậm nhiều channel | Tách việc chặn, đo thời gian xử lý, giới hạn công việc mỗi sự kiện |
| Framing và codec | TCP chia/gộp dữ liệu; frame quá lớn hoặc bị lỗi | Giao thức rõ ràng, kiểm tra độ dài, xử lý đầu vào không hợp lệ |
| `ByteBuf` | Leak, đọc sai index, use-after-release | Quy ước sở hữu buffer, `retain`/`release`, kiểm thử lỗi |
| Backpressure | Bên gửi nhanh hơn bên nhận, queue phình to | Theo dõi khả năng ghi, giới hạn hàng đợi, dừng/tiếp tục đọc có kiểm soát |
| TLS và bảo mật | Cấu hình trust sai, handshake tốn tài nguyên | Chứng thư, cập nhật TLS, giới hạn kết nối/tin nhắn, giám sát lỗi |
| Quan sát hệ thống | Khó biết nghẽn ở decoder, I/O hay nghiệp vụ | Chỉ số đo, log theo kết nối, tracing, dashboard và cảnh báo |
| Nâng cấp và tích hợp | Thay đổi dependency, transport, hành vi codec | Kiểm tra tương thích, test tải/hồi quy, quy trình triển khai |

### 3.1. Chi phí bộ nhớ tăng theo số kết nối và lượng dữ liệu chờ

Một ước lượng có ích ở giai đoạn thiết kế là:

\[
M_{\text{ước lượng}} \approx N \times (B_{\text{đọc}} + B_{\text{ghi chờ}} + S_{\text{kết nối}}) + M_{\text{runtime}}
\]

Trong đó `N` là số kết nối, `B` là bộ nhớ/bộ đệm trung bình trên một kết nối, `S` là trạng thái giao thức và `M_runtime` gồm tài nguyên chung, TLS, GC/native memory cùng các phần khác. Đây là **mô hình dự trù**, không phải công thức chính xác của Netty.

Với hàng chục nghìn kết nối, chỉ cần mỗi kết nối tích tụ một lượng dữ liệu chờ ghi tương đối nhỏ, tổng bộ nhớ có thể trở thành nút thắt. Vì vậy, cần dự trù **đỉnh tải, khách hàng đọc chậm, packet lớn và lưu lượng không đều**, không chỉ đo lượng dữ liệu trung bình.

### 3.2. Backpressure không xuất hiện hoàn chỉnh chỉ nhờ dùng Netty

`Channel.isWritable()` và sự kiện `channelWritabilityChanged` hỗ trợ nhận biết trạng thái vùng đệm ghi theo ngưỡng cấu hình. Đây là **tín hiệu** để ứng dụng điều tiết nguồn phát, giới hạn queue hoặc quyết định tạm ngừng nhận thêm công việc; nó không tự biến mọi hàng đợi của ứng dụng thành hàng đợi có giới hạn.

Ví dụ, khi client đọc quá chậm, server có thể phải:

1. Ngừng tạo phản hồi không cần thiết, trả lỗi quá tải hoặc đóng kết nối theo chính sách.
2. Giới hạn số bản tin đang chờ và dữ liệu giữ trong memory.
3. Chỉ điều chỉnh `AUTO_READ`/`read()` khi đã thiết kế rõ cơ chế resume, tránh tự gây deadlock hoặc starvation.
4. Đo thời gian không writable, chiều dài queue và số lần từ chối yêu cầu.

### 3.3. Rủi ro lỗi khó thấy khi xử lý đa luồng và byte-level

Cùng một `Channel` thường được xử lý tuần tự trên event loop gắn với nó, nhưng handler dùng chung, executor phụ hoặc các callback từ luồng khác có thể làm xuất hiện lỗi cạnh tranh. Nếu đưa việc xử lý ra worker pool, phải định nghĩa rõ **thứ tự phản hồi, timeout, hủy tác vụ và giới hạn số tác vụ đang chờ**.

Với buffer, lỗi thường gặp là giữ tham chiếu vào `ByteBuf` đã bị giải phóng, giải phóng hai lần hoặc quên giải phóng khi exception. `SimpleChannelInboundHandler<ByteBuf>` mặc định tự giải phóng message đã xử lý; nếu chuyển quyền sở hữu message cho thành phần bất đồng bộ, cần `retain()` hoặc tạo bản sao theo hợp đồng rõ ràng. Ngược lại, khi dùng `ChannelInboundHandlerAdapter`, người viết handler thường phải tự chuyển tiếp hoặc giải phóng inbound message.

### 3.4. Tự triển khai giao thức nghĩa là tự chịu trách nhiệm về đầu vào độc hại

Không được tin độ dài frame, số lượng kết nối, trường nén, kiểu dữ liệu hoặc chuỗi ký tự từ client. Decoder cần giới hạn kích thước; kết nối cần timeout, chính sách xử lý malformed frame và giới hạn tài nguyên. Với dữ liệu nhạy cảm, cần cân nhắc TLS/mTLS, xác thực, phân quyền, chống replay và giới hạn tốc độ theo yêu cầu nghiệp vụ.

Các tiêu chuẩn HTTP, HTTP/2, WebSocket hoặc gRPC đã có hệ sinh thái triển khai và kiểm thử trưởng thành; tự xây tương đương bằng các handler thấp tầng sẽ làm tăng bề mặt lỗi.

## 4. Những trường hợp không cần dùng Netty trực tiếp

### 4.1. API HTTP thông thường, đặc biệt khi nghiệp vụ chủ yếu là database

Với REST/GraphQL tiêu chuẩn, xác thực, validation, ORM và transaction thường quan trọng hơn quyền kiểm soát TCP. Có thể chọn Spring MVC với servlet container, hoặc framework reactive khi luồng xử lý thực sự được thiết kế bất đồng bộ. Spring WebFlux có thể chạy trên Reactor Netty, nhưng ứng dụng vẫn lập trình ở mức HTTP thay vì tự quản lý `ChannelPipeline`.

Nếu xử lý nghiệp vụ dựa vào JDBC đồng bộ, đưa cùng đoạn logic vào Netty handler **không biến nó thành non-blocking**. Chạy một thử nghiệm đo p95/p99 latency, số luồng, CPU, bộ nhớ và độ phức tạp triển khai sẽ hữu ích hơn việc chọn Netty theo cảm giác.

### 4.2. Chỉ cần gọi HTTP API từ một dịch vụ khác

Dùng `java.net.http.HttpClient` của JDK (hoặc thư viện HTTP client có sẵn) để gọi REST API, quản lý redirect, TLS, timeout và connection pooling theo API cấp cao. Viết Netty HTTP client trực tiếp chỉ đáng cân nhắc nếu phải kiểm soát một phần transport hoặc codec mà HTTP client hiện hữu không đáp ứng.

### 4.3. Hệ thống đã có SDK hoặc protocol stack chuẩn

Với gRPC, Kafka, MQTT, AMQP hoặc các giao thức thông dụng, ưu tiên thư viện/SDK đã hỗ trợ protocol, retry, xác thực, quản lý kết nối và giám sát. Chẳng hạn, gRPC Java có Netty transport nhưng ứng dụng gRPC thông thường không cần trực tiếp lập trình `ChannelHandler`.

Tự viết lại các phần trên tạo thêm chi phí tương thích và bảo trì, đặc biệt khi SDK gốc đã đáp ứng yêu cầu.

### 4.4. Server TCP nhỏ, ít kết nối, luồng xử lý tuần tự dễ hiểu

Với công cụ nội bộ, prototype hoặc server TCP có quy mô nhỏ, `Socket`/`ServerSocket`, `DatagramSocket` hoặc API NIO của JDK có thể đủ. **Virtual threads (Java 21+)** là một lựa chọn để viết mã I/O kiểu blocking dễ hiểu hơn trong nhiều trường hợp; chúng không loại bỏ giới hạn băng thông, bộ nhớ, downstream hoặc nhu cầu backpressure.

Netty vẫn có ích nếu phải kiểm soát framing, nhiều pipeline handler hoặc rất nhiều kết nối, nhưng nên chọn sau khi chứng minh được lợi ích.

### 4.5. WebSocket hoặc streaming dùng giao thức chuẩn

Với ứng dụng chat qua WebSocket chuẩn, SSE hoặc HTTP streaming, framework web/WebSocket thường đã xử lý handshake, framing, routing và integration. Hãy dùng API cấp cao để tập trung vào authentication, broadcast, session, rate limit và lưu trữ. Chỉ dùng Netty trực tiếp khi có yêu cầu đặc biệt ở tầng transport hoặc kết hợp nhiều giao thức trong cùng gateway.

### 4.6. UDP đơn giản, gửi vài datagram hoặc đọc telemetry quy mô nhỏ

`DatagramSocket` của JDK thường đủ để gửi/nhận datagram đơn giản. Netty UDP có giá trị khi ứng dụng cần mô hình sự kiện, pipeline codec, cùng chiến lược xử lý/giám sát với TCP hoặc số lượng datagram lớn; không nên đưa Netty vào chỉ vì có từ khóa "UDP".

## 5. Ma trận lựa chọn thực tế

| Tình huống | Lựa chọn khởi đầu hợp lý | Lý do |
|---|---|---|
| REST API CRUD, xác thực, truy vấn SQL | Framework HTTP/Web + driver/ORM | Tập trung logic nghiệp vụ, tận dụng hệ sinh thái |
| Client gọi API HTTPS, không có protocol riêng | JDK `HttpClient`/HTTP client có sẵn | API cấp cao đã có pooling, timeout, TLS |
| Service RPC giữa các hệ thống | gRPC hoặc framework RPC phù hợp | Có sẵn schema, serialization, status, transport |
| Chat dùng WebSocket chuẩn | Framework WebSocket | Có sẵn handshake, framing, tích hợp HTTP |
| Công cụ TCP nội bộ vài client, logic đơn giản | Java `Socket` hoặc NIO/virtual threads | Chi phí triển khai/đào tạo thấp |
| Gateway kết nối lâu dài với nhiều thiết bị, frame nhị phân riêng | **Cân nhắc Netty trực tiếp** | Cần pipeline codec, quản lý kết nối và backpressure |
| TCP proxy có yêu cầu tùy biến sâu ở tầng byte | **Cân nhắc Netty trực tiếp** | Kiểm soát stream, buffering, timeout và forwarding |
| UDP protocol riêng có nhiều bước codec | **Cân nhắc Netty trực tiếp** | Có thể tái sử dụng pipeline, event loop và handler |
| Dịch vụ đã chạy ổn bằng Reactor Netty/gRPC | Tiếp tục API cấp cao | Đã hưởng hạ tầng Netty mà ít phải tự quản lý |

Đây là **định hướng ban đầu**, không phải tiêu chuẩn bắt buộc. Nếu quyết định ảnh hưởng lớn đến chi phí hoặc độ tin cậy, cần thử nghiệm trên workload đại diện.

### Sơ đồ ra quyết định

~~~mermaid
flowchart TD
    A["Bài toán cần giao tiếp mạng"] --> B{"Có framework/SDK đáp ứng giao thức và SLA?"}
    B -- "Có" --> C["Ưu tiên API cấp cao"]
    B -- "Không" --> D{"Cần codec/transport/điều tiết kết nối tùy biến?"}
    D -- "Không" --> E["Ưu tiên API mạng của JDK"]
    D -- "Có" --> F{"Đội ngũ có thể quản lý EventLoop, ByteBuf, TLS, backpressure và vận hành?"}
    F -- "Chưa" --> G["Thử prototype, đo tải, đào tạo hoặc tìm giải pháp sẵn có"]
    F -- "Có" --> H["Làm PoC Netty và so sánh với phương án đơn giản hơn"]
    H --> I{"PoC chứng minh lợi ích đủ lớn?"}
    I -- "Có" --> J["Chọn Netty trực tiếp"]
    I -- "Không" --> C
~~~

## 6. Hai ví dụ quyết định ở cấp hệ thống

### Ví dụ A: Gateway cho thiết bị IoT dùng TCP nhị phân

**Yêu cầu giả định:** nhiều thiết bị duy trì socket lâu dài; mỗi gói tin gồm 4 byte độ dài, mã thiết bị và payload nhị phân; gateway phải xác thực thiết bị, giới hạn frame, kiểm tra heartbeat và chuyển dữ liệu tới hệ thống xử lý phía sau.

**Vì sao Netty trực tiếp đáng thử:** ứng dụng thật sự cần kiểm soát framing, timeout, trạng thái kết nối, pipeline xác thực và queue theo từng client. Có thể đặt `LengthFieldBasedFrameDecoder` trước parser nghiệp vụ, điều tiết khi downstream chậm và dùng handler để quản lý kết nối.

**Rủi ro phải thiết kế trước:** khách hàng đọc chậm, thiết bị gửi frame sai, reconnection storm, direct memory tăng, TLS handshake spike, downstream nghẽn. Gửi dữ liệu tới một cơ sở dữ liệu đồng bộ ngay trong `EventLoop` là thiết kế dễ tạo nghẽn; nên có ranh giới bất đồng bộ và queue giới hạn giữa tầng I/O và xử lý nghiệp vụ.

**Điều kiện để chốt:** prototype chứng minh hoạt động đúng khi client ngắt giữa frame, gửi frame quá lớn, đọc chậm, mất kết nối hoặc reconnect đồng loạt; đo được memory, p99 latency và throughput ở tải mục tiêu.

### Ví dụ B: Dịch vụ quản lý đơn hàng qua HTTPS

**Yêu cầu giả định:** endpoint CRUD, OAuth2/JWT, truy cập PostgreSQL qua JDBC, cần logging, validation và metrics.

**Lựa chọn khởi đầu:** framework HTTP truyền thống (hoặc mô hình reactive khi toàn bộ đường xử lý có cơ sở để làm reactive). Tài nguyên kỹ thuật nên tập trung vào transaction, indexing, caching, authorization và observability.

**Vì sao không ưu tiên Netty trực tiếp:** ứng dụng không cần codec TCP riêng; tự dựng pipeline HTTP sẽ phải xử lý thêm nhiều chi tiết về bảo mật và vận hành mà framework đã cung cấp. Nếu framework nền dùng Netty, đây vẫn là **dùng Netty gián tiếp**, không đồng nghĩa cần viết handler thấp tầng.

## 7. Mã minh họa: những việc phải tự viết khi chọn Netty

Ví dụ dưới đây là TCP echo server đơn giản dùng **length-prefix**: phía gửi đặt 4 byte big-endian biểu thị số byte payload trước chuỗi UTF-8. Mã minh họa API Netty 4.1.x; cần khai báo dependency Netty tương thích trong dự án.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class FramedEchoServer {
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup acceptors = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(acceptors, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            // 4 byte length header nằm đầu frame.
                            .addLast(new LengthFieldBasedFrameDecoder(
                                MAX_PAYLOAD_BYTES + 4, 0, 4, 0, 4))
                            .addLast(new LengthFieldPrepender(4))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                    ChannelHandlerContext ctx, String message) {
                                    // Chỉ làm công việc rất ngắn trên EventLoop.
                                    ctx.writeAndFlush(message)
                                       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                public void exceptionCaught(
                                    ChannelHandlerContext ctx, Throwable cause) {
                                    // Production: log lỗi có kiểm soát trước khi đóng.
                                    ctx.close();
                                }
                            });
                    }
                });

            Channel listeningChannel = server.bind(9000).sync().channel();
            listeningChannel.closeFuture().sync();
        } finally {
            acceptors.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

Điều cần quan sát trong ví dụ:

- `LengthFieldBasedFrameDecoder` giải quyết việc TCP có thể chia/gộp byte tùy ý. Tham số `MAX_PAYLOAD_BYTES + 4` tính cả header; frame vượt ngưỡng bị decoder từ chối. Phía client phải dùng cùng quy ước chiều dài.
- `StringDecoder` chuyển payload đã tách frame sang `String`. `StringEncoder` và `LengthFieldPrepender` tạo phản hồi theo thứ tự outbound (được xử lý theo hướng ngược từ handler gửi).
- Handler echo chỉ xử lý chuỗi ngắn và không truy cập database, file hoặc dịch vụ chặn. `sync()` ở `main` dùng trong khởi tạo/chờ đóng server, **không** đặt bên trong callback chạy trên `EventLoop`.
- `SimpleChannelInboundHandler<String>` không phải tự giải phóng `ByteBuf` đầu vào vì decoder đã xử lý vòng đời các buffer trung gian. Khi chuyển sang handler nhận `ByteBuf` trực tiếp, phải kiểm soát ownership/release.
- Đây là ví dụ học tập. Server thực tế còn cần **TLS, xác thực, idle timeout, quota kết nối, giới hạn tổng memory, backpressure, metrics và quy trình shutdown/restart**.

### Một kiểm thử tối thiểu bằng EmbeddedChannel

Kiểm thử độc lập decoder để bảo đảm việc ghép hai mảnh TCP vẫn tạo đúng một message. Trong test thực tế, có thể dùng JUnit với ví dụ sau:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(1028, 0, 4, 0, 4));

ByteBuf first = Unpooled.buffer().writeInt(3).writeByte('A');
ByteBuf second = Unpooled.wrappedBuffer(new byte[] {'B', 'C'});

try {
    assertFalse(channel.writeInbound(first));  // Frame chưa đủ
    assertTrue(channel.writeInbound(second));  // Đã đủ 3 byte payload

    ByteBuf decoded = channel.readInbound();
    try {
        assertEquals("ABC", decoded.toString(StandardCharsets.US_ASCII));
    } finally {
        decoded.release();
    }
} finally {
    channel.finishAndReleaseAll();
}
~~~

Các import tương ứng gồm `EmbeddedChannel`, `Unpooled`, `ByteBuf`, `LengthFieldBasedFrameDecoder`, `StandardCharsets` và các assertion của JUnit. `readInbound()` chuyển quyền sở hữu buffer cho test nên phải `release()`. Nên bổ sung ca frame quá dài, độ dài âm, client đóng giữa chừng và lỗi decode. Test này minh họa **logic framing**, chưa chứng minh server an toàn hoặc đáp ứng mục tiêu hiệu năng.

## 8. Đánh giá bằng thử nghiệm thay vì khẩu hiệu hiệu năng

Để so sánh Netty trực tiếp với framework/JDK, thiết lập cùng protocol, cùng logic nghiệp vụ, cấu hình TLS và môi trường thử nghiệm tương đương. Đừng kết luận chỉ từ request/giây khi một phương án có ít chức năng hơn.

Các chỉ số nên thu thập:

| Nhóm | Cần đo |
|---|---|
| Độ trễ | p50/p95/p99 khi bình thường và khi quá tải; độ trễ event loop |
| Khả năng phục vụ | Kết nối đồng thời ổn định, thông lượng, lỗi/timeout |
| CPU/bộ nhớ | CPU, heap, direct memory, GC, buffer và queue cao điểm |
| Khả năng chịu tải | Client gửi nhanh/đọc chậm, frame sai, reconnect storm |
| Vận hành | Mức độ dễ truy vết lỗi, thời gian phát triển, độ phức tạp deploy |
| An toàn | Giới hạn frame, TLS, chứng thư, authentication, kiểm thử lỗi |

Một PoC nên có **ngưỡng chấp nhận xác định trước** (ví dụ SLA p99, dung lượng bộ nhớ tối đa, kết nối mục tiêu), thay vì chọn kết quả đẹp nhất của một lần benchmark. Không có kết quả benchmark nào được cung cấp trong bài này; các ví dụ là tình huống thiết kế để tự kiểm chứng.

## 9. Những ngộ nhận cần tránh

- **"Netty nhanh hơn mọi framework."** Sai. Nhiều framework đã dùng Netty bên dưới; hiệu năng còn tùy nghiệp vụ, workload, cấu hình và cách đo.
- **"Có EventLoop thì mọi code tự thành bất đồng bộ."** Sai. Một lời gọi blocking vẫn chặn luồng đang chạy nó.
- **"ByteBuf direct là zero-copy nên không có rủi ro bộ nhớ."** Sai. Vẫn có copy ở một số đường dữ liệu và có nghĩa vụ quản lý bộ nhớ/reference count.
- **"TCP đọc mỗi lần là một bản tin hoàn chỉnh."** Sai. TCP chỉ bảo đảm luồng byte có thứ tự; cần framing.
- **"Dùng Netty là tự có backpressure và TLS an toàn."** Sai. Netty cung cấp API/handler nền tảng; ứng dụng vẫn phải cấu hình và áp dụng chính sách.
- **"Số kết nối càng cao thì nên dùng Netty trực tiếp."** Không nhất thiết. Framework async hoặc virtual threads có thể đáp ứng tốt hơn về tổng chi phí nếu không cần kiểm soát transport chuyên sâu.

## 10. Câu hỏi tự kiểm tra quyết định

1. Giao thức có phải là HTTP/WebSocket/gRPC chuẩn mà một framework hiện có đã hỗ trợ đầy đủ không?
2. Có yêu cầu thật sự về TCP/UDP framing riêng, `ChannelPipeline` hoặc chính sách kết nối ở cấp byte không?
3. Có thể dùng client/server API cấp cao, NIO hoặc virtual threads để đạt SLA với ít mã hơn không?
4. Đội ngũ đã có chiến lược tránh chặn `EventLoop`, quản lý `ByteBuf` và kiểm soát backpressure chưa?
5. Đã kiểm thử frame lỗi, kết nối chậm, tải đỉnh, timeout, TLS và shutdown chưa?
6. Số liệu PoC có chứng minh lợi ích của Netty trực tiếp đủ lớn so với chi phí phát triển, vận hành và nâng cấp không?

**Kết luận áp dụng:** chọn Netty trực tiếp khi sản phẩm cần **quyền kiểm soát mạng thấp tầng** và có năng lực vận hành đi kèm. Với bài toán đã được framework/SDK chuẩn giải quyết tốt, ưu tiên lớp trừu tượng cao hơn; vẫn có thể tận dụng Netty gián tiếp khi framework sử dụng nó làm transport.

### Bài tập vận dụng

Hãy đánh giá hai yêu cầu: (a) API nội bộ cung cấp dữ liệu JSON và truy vấn PostgreSQL; (b) gateway nhận gói TCP nhị phân length-prefix từ thiết bị kết nối liên tục. Với mỗi yêu cầu, viết một đoạn quyết định kiến trúc gồm **lựa chọn công nghệ, hai lợi ích, ba chi phí/rủi ro, một cách kiểm thử, và điều kiện khiến bạn đổi lựa chọn**. Không dùng các khẳng định về tốc độ nếu chưa đo trên workload phù hợp.

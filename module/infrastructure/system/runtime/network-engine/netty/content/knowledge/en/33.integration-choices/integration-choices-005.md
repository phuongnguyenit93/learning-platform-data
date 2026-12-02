# Thư viện RPC sử dụng Netty và phần ứng dụng không nên tự thay

Trong hệ thống Java, một thư viện RPC có thể dùng Netty để gửi và nhận dữ liệu qua mạng. Điều đó không có nghĩa ứng dụng phải tự quản lý `EventLoopGroup`, `ChannelPipeline`, `ByteBuf` hoặc tự viết lại giao thức RPC. Netty thường là lớp vận chuyển bên dưới; thư viện RPC xây dựng các quy tắc gọi hàm từ xa ở phía trên; ứng dụng sử dụng API dịch vụ và cấu hình mà thư viện công bố.

Bài học này giúp phân biệt ba lớp đó, chọn thư viện RPC phù hợp, tích hợp thư viện dùng Netty và nhận biết khi nào cần viết Netty trực tiếp. Trọng tâm là giữ ranh giới giữa nghiệp vụ ứng dụng và phần vận chuyển do thư viện quản lý.

Sau bài học, bạn có thể:

- Giải thích Netty đảm nhiệm phần nào trong một lời gọi RPC.
- Nhận diện các điểm tích hợp Netty trong gRPC Java và Apache Dubbo.
- Chọn RPC framework hoặc Netty trực tiếp theo yêu cầu giao thức và vận hành.
- Cấu hình client/server, TLS, deadline và vòng đời kết nối qua API của framework.
- Tránh thay thế pipeline, event loop hoặc dependency Netty bên trong framework một cách tùy tiện.
- Kiểm thử đúng lớp: kiểm thử nghiệp vụ, kiểm thử RPC và kiểm thử handler Netty tùy chỉnh.

## 1. Netty nằm ở đâu trong kiến trúc RPC?

RPC (Remote Procedure Call) cho phép một thành phần gọi thao tác của thành phần khác qua mạng như một lời gọi dịch vụ. Để làm được điều đó, hệ thống phải thống nhất hợp đồng, định dạng thông điệp, cách ghép một phản hồi với lời gọi, xử lý lỗi, timeout, hủy yêu cầu và quản lý kết nối.

Netty cung cấp nền tảng I/O bất đồng bộ để đọc và ghi byte qua socket. Nó có `Channel`, `EventLoop`, pipeline handler, codec và cơ chế quản lý bộ đệm. Netty không tự quyết định một phương thức nghiệp vụ tên `getOrder` được biểu diễn thành RPC request như thế nào, lỗi từ xa có mã gì, hay client phải xử lý deadline ra sao. Các quy tắc đó thuộc thư viện RPC hoặc giao thức mà thư viện triển khai.

```mermaid
flowchart TB
    A[Ứng dụng: use case và nghiệp vụ] --> B[API RPC: stub, service, interceptor]
    B --> C[RPC framework: hợp đồng, serialization, deadline, lỗi, flow control]
    C --> D[Netty transport: Channel, EventLoop, pipeline, ByteBuf]
    D --> E[TCP/IP và mạng]
    E --> F[Netty transport phía máy chủ]
    F --> G[RPC framework phía máy chủ]
    G --> H[Service implementation và nghiệp vụ]
```

| Lớp | Trách nhiệm chính | Ví dụ thành phần |
|---|---|---|
| Ứng dụng | Quy tắc nghiệp vụ, xác thực ở mức dịch vụ, chính sách timeout và xử lý kết quả | `OrderUseCase`, cấu hình client, mã xử lý yêu cầu |
| RPC framework | Hợp đồng gọi từ xa, mã hóa/giải mã thông điệp, ghép request/response, trạng thái RPC, streaming và API mở rộng | gRPC stub/service, Dubbo proxy/filter |
| Netty transport | I/O socket bất đồng bộ, quản lý channel, event loop, pipeline và buffer | `Channel`, `EventLoop`, `ChannelHandler`, `ByteBuf` |
| Hệ điều hành và mạng | Truyền byte giữa các tiến trình và máy | TCP/IP, card mạng, routing |

Một thư viện RPC có thể dùng Netty, một transport khác hoặc cho phép chọn transport. Vì vậy, khi nói “ứng dụng dùng gRPC” hoặc “ứng dụng dùng Dubbo”, ta đang chọn API RPC và cách framework vận hành. Ta chỉ trực tiếp chọn và cấu hình Netty khi framework công bố đó là một điểm cấu hình cần thiết.

## 2. Những thư viện RPC thường tích hợp Netty

### 2.1. gRPC Java với Netty transport

gRPC định nghĩa mô hình RPC dựa trên service contract. Trong Java, mã service và client thường được sinh từ file Protocol Buffers (`.proto`). gRPC hỗ trợ unary RPC và các kiểu streaming; transport HTTP/2 đảm nhiệm multiplexing nhiều RPC trên một kết nối TCP.

gRPC Java cung cấp Netty transport. Hai artifact thường gặp là `grpc-netty` và `grpc-netty-shaded`. Bản shaded đóng gói các lớp Netty dưới namespace đã được relocate để giảm nguy cơ xung đột với một phiên bản Netty khác trên classpath. Việc chọn artifact phụ thuộc vào cách ứng dụng quản lý dependency và nhu cầu tích hợp thư viện Netty khác.

Khi sử dụng gRPC, ứng dụng thường làm việc với `ManagedChannel`, generated stub, `Server`, service implementation và interceptor. `NettyChannelBuilder` hoặc `NettyServerBuilder` là API cấu hình transport dành cho trường hợp cần chọn rõ Netty. Phần lớn mã nghiệp vụ không cần biết channel Netty nội bộ được tạo ra thế nào.

### 2.2. Apache Dubbo

Apache Dubbo là RPC framework cung cấp các cơ chế như proxy gọi dịch vụ, protocol, serialization, filter và tích hợp service registry. Nhiều cấu hình triển khai Dubbo sử dụng transport dựa trên Netty. Chi tiết transport, protocol và cách cấu hình phụ thuộc phiên bản Dubbo cùng lựa chọn triển khai.

Với Dubbo, ứng dụng thường tích hợp qua interface dịch vụ, cấu hình provider/consumer, filter hoặc SPI mà phiên bản đang dùng hỗ trợ. Nếu cần đổi serialization, protocol hay hành vi gọi dịch vụ, hãy tìm extension point tương ứng trong Dubbo. Tự thay Netty bên dưới có thể làm sai giả định về vòng đời kết nối hoặc không tương thích với transport mà framework mong đợi.

### 2.3. Cần xác định đúng transport đang chạy

Tên một RPC framework không đủ để kết luận transport thực tế. Hãy kiểm tra tài liệu của đúng phiên bản, artifact được khai báo, cấu hình runtime và dependency tree. Một framework có thể có nhiều transport; một ứng dụng cũng có thể dùng Netty ở một thành phần khác mà không liên quan đến RPC.

Khi điều tra, hãy trả lời lần lượt:

1. Framework và phiên bản RPC nào đang được sử dụng?
2. Transport/protocol nào được cấu hình cho endpoint này?
3. Artifact nào cung cấp transport đó: shaded hay non-shaded, Netty hay lựa chọn khác?
4. Framework công bố API nào để cấu hình TLS, executor, giới hạn thông điệp và kết nối?
5. Có dependency Netty trực tiếp nào đang ghi đè dependency mà framework yêu cầu không?

## 3. Vì sao ứng dụng không nên tự thay Netty bên trong RPC framework?

Một RPC framework không chỉ mở socket. Nó phối hợp nhiều thành phần có liên hệ chặt chẽ: framing, codec, trạng thái lời gọi, multiplexing, timeout, cancellation, flow control, TLS, keepalive, xử lý lỗi và vòng đời kết nối. Transport Netty của framework được xây dựng để đáp ứng các giả định này.

Tự tạo một `ChannelPipeline` khác hoặc ép framework dùng một phiên bản Netty không tương thích có thể gây lỗi khó phát hiện:

- **Sai giao thức trên dây:** framing, thứ tự thông điệp, mã hóa hoặc trạng thái stream không còn khớp với RPC framework.
- **Sai vòng đời tài nguyên:** buffer bị giải phóng sớm hoặc giữ quá lâu; channel và event loop bị đóng sai thời điểm.
- **Mất kiểm soát luồng:** producer gửi nhanh hơn khả năng tiêu thụ, làm hàng đợi và bộ nhớ tăng liên tục.
- **Sai hành vi bảo mật:** TLS, xác minh chứng thư, hostname verification hoặc mTLS bị cấu hình lệch khỏi endpoint RPC.
- **Mất tương thích dependency:** phiên bản `netty-*` bị ép khác với phiên bản framework đã kiểm thử.
- **Khó vận hành:** metrics, tracing, keepalive, graceful shutdown và xử lý lỗi không còn đi theo đường tích hợp được hỗ trợ.

Ranh giới trách nhiệm nên được giữ rõ:

| Việc cần làm | Nơi nên thực hiện |
|---|---|
| Định nghĩa request/response và service contract | API hoặc schema của RPC framework |
| Xử lý nghiệp vụ đơn hàng, thanh toán, người dùng | Service/use case của ứng dụng |
| Thêm metadata, xác thực, trace và audit cho lời gọi | Interceptor/filter được framework hỗ trợ |
| Thiết lập TLS, giới hạn message, keepalive và deadline | Cấu hình transport/RPC chính thức |
| Điều chỉnh executor cho tác vụ blocking | Cơ chế executor/scheduler được framework công bố |
| Thay framing hoặc viết protocol riêng | Netty trực tiếp, trong một endpoint do ứng dụng sở hữu |
| Quản lý `ByteBuf` trong handler tự viết | Handler Netty do ứng dụng sở hữu |

Ứng dụng vẫn có thể tùy biến hành vi RPC. Điểm quan trọng là dùng extension point ở đúng lớp. Ví dụ, gRPC có client/server interceptor; Dubbo có filter và SPI. Các API này cho phép bổ sung logic mà không cần chọc vào pipeline nội bộ của transport.

## 4. Chọn RPC framework hay Netty trực tiếp?

Hãy bắt đầu từ hợp đồng và yêu cầu vận hành, sau đó mới quyết định lớp vận chuyển.

| Tiêu chí | gRPC Java | Apache Dubbo | Netty trực tiếp |
|---|---|---|---|
| Hợp đồng | Thường dùng `.proto` và mã sinh | Interface/protocol và cơ chế serialization theo cấu hình | Tự thiết kế |
| Định dạng và framing | Do gRPC và HTTP/2 quy định | Do protocol/serialization được chọn quy định | Tự thiết kế và duy trì |
| Streaming | Unary và các dạng streaming của gRPC | Phụ thuộc protocol và phiên bản | Có thể tự xây dựng |
| Service discovery và governance | Tích hợp qua hệ sinh thái/cấu hình tương ứng | Là một phần quan trọng trong hệ sinh thái Dubbo | Tự tích hợp |
| Kiểm soát I/O | Qua API transport được hỗ trợ | Qua cấu hình và extension point của Dubbo | Kiểm soát trực tiếp EventLoop, Channel và pipeline |
| Chi phí tự chịu | Tập trung vào hợp đồng, nghiệp vụ và vận hành RPC | Tập trung vào hợp đồng, cấu hình và vận hành Dubbo | Phải tự xây dựng nhiều hành vi RPC và vận hành |

Chọn **gRPC Java** khi cần hợp đồng rõ ràng bằng Protobuf, giao tiếp đa ngôn ngữ, HTTP/2 và streaming theo mô hình gRPC. Chọn **Dubbo** khi hệ thống đã dùng hệ sinh thái Dubbo hoặc cần các khả năng service governance mà nền tảng đó cung cấp. Chọn **Netty trực tiếp** khi cần một protocol riêng, gateway/adapter ở mức byte, hoặc yêu cầu I/O đặc thù mà framework RPC hiện có không đáp ứng.

Không nên chọn Netty trực tiếp chỉ vì muốn giảm một dependency hoặc muốn “tối ưu hiệu năng” khi chưa có số đo. Khi tự triển khai RPC trên Netty, đội ngũ phải thiết kế và duy trì thêm định dạng thông điệp, request ID, tương quan phản hồi, timeout, cancellation, retry, tương thích phiên bản, bảo mật, backpressure, quan sát hệ thống và kiểm thử lỗi mạng.

Một quy tắc thực tế: nếu bài toán là gọi một phương thức dịch vụ từ tiến trình khác, hãy ưu tiên RPC framework. Nếu bài toán là truyền một protocol byte tùy chỉnh hoặc xây dựng một thành phần mạng chuyên biệt, Netty trực tiếp có thể phù hợp.

## 5. Ví dụ tích hợp gRPC Java dùng Netty

Ví dụ sau minh họa cách ứng dụng chọn Netty transport qua API của gRPC. Tên `OrderServiceGrpc`, `OrderRequest` và `OrderReply` giả định được sinh từ file `.proto` của dự án.

### 5.1. Quản lý dependency

Với Maven, nên quản lý các artifact gRPC bằng cùng một BOM để tránh trộn các phiên bản không tương thích. Ví dụ phần dependency có thể gồm:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.grpc</groupId>
      <artifactId>grpc-bom</artifactId>
      <version>${grpc.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.grpc</groupId>
    <artifactId>grpc-netty-shaded</artifactId>
  </dependency>
  <dependency>
    <groupId>io.grpc</groupId>
    <artifactId>grpc-protobuf</artifactId>
  </dependency>
  <dependency>
    <groupId>io.grpc</groupId>
    <artifactId>grpc-stub</artifactId>
  </dependency>
</dependencies>
```

`${grpc.version}` cần được định nghĩa tại nơi quản lý phiên bản của dự án. Dự án thực tế cũng cần cấu hình plugin sinh mã Protobuf phù hợp. Nếu chọn `grpc-netty` thay cho bản shaded, hãy kiểm tra toàn bộ cây dependency để bảo đảm các module Netty tương thích. Tránh thêm một phiên bản `netty-all` tùy ý hoặc loại bỏ dependency transport của framework chỉ để xử lý một lỗi classpath.

### 5.2. Khởi tạo server có TLS

```java
import io.grpc.Server;
import io.grpc.netty.shaded.io.grpc.netty.GrpcSslContexts;
import io.grpc.netty.shaded.io.grpc.netty.NettyServerBuilder;
import io.grpc.netty.shaded.io.netty.handler.ssl.SslContext;

import java.io.File;
import java.util.concurrent.TimeUnit;

public final class OrderRpcServer {
    public static void main(String[] args) throws Exception {
        SslContext tlsContext = GrpcSslContexts
                .forServer(new File("server.crt"), new File("server.key"))
                .build();

        Server server = NettyServerBuilder.forPort(8443)
                .sslContext(tlsContext)
                .addService(new OrderGrpcService())
                .build()
                .start();

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            server.shutdown();
            try {
                if (!server.awaitTermination(10, TimeUnit.SECONDS)) {
                    server.shutdownNow();
                }
            } catch (InterruptedException e) {
                server.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }));

        server.awaitTermination();
    }
}
```

`NettyServerBuilder` cấu hình transport Netty của gRPC. Ứng dụng cung cấp service implementation và thông tin TLS; gRPC/Netty quản lý socket, channel, pipeline và I/O. Trong môi trường thật, certificate chain và private key phải được cấp phát, bảo vệ và xoay vòng theo quy trình của hệ thống. Nếu dùng CA nội bộ hoặc mTLS, cấu hình trust roots và client certificate theo API bảo mật của gRPC.

### 5.3. Khởi tạo client và đặt deadline

```java
import io.grpc.ManagedChannel;
import io.grpc.netty.shaded.io.grpc.netty.NettyChannelBuilder;

import java.util.concurrent.TimeUnit;

public final class OrderRpcClient implements AutoCloseable {
    private final ManagedChannel channel;
    private final OrderServiceGrpc.OrderServiceBlockingStub baseStub;

    public OrderRpcClient() {
        this.channel = NettyChannelBuilder
                .forAddress("orders.internal", 8443)
                .useTransportSecurity()
                .build();

        this.baseStub = OrderServiceGrpc.newBlockingStub(channel);
    }

    public OrderReply getOrder(String orderId) {
        OrderRequest request = OrderRequest.newBuilder()
                .setOrderId(orderId)
                .build();

        return baseStub
                .withDeadlineAfter(800, TimeUnit.MILLISECONDS)
                .getOrder(request);
    }

    @Override
    public void close() throws InterruptedException {
        channel.shutdown();
        if (!channel.awaitTermination(5, TimeUnit.SECONDS)) {
            channel.shutdownNow();
        }
    }
}
```

Ví dụ dùng blocking stub nên `getOrder` chặn thread gọi cho đến khi có kết quả hoặc lỗi. Hãy gọi nó từ thread xử lý request của ứng dụng hoặc executor phù hợp, không gọi từ Netty event loop hay một callback I/O cần tiếp tục xử lý sự kiện. Với luồng xử lý bất đồng bộ, dùng async stub và phối hợp kết quả bằng callback hoặc API reactive phù hợp.

Trong ứng dụng chạy lâu dài, `ManagedChannel` thường được tạo và tái sử dụng theo vòng đời client/target, thay vì tạo mới cho từng RPC. Stub là đối tượng nhẹ có thể tạo từ channel hiện có; đặt deadline cho từng lời gọi theo ngân sách thời gian còn lại. `useTransportSecurity()` yêu cầu cấu hình trust phù hợp với chứng thư của server; không chuyển sang plaintext trong môi trường production để né lỗi chứng thư.

## 6. Những ranh giới cần giữ khi vận hành

### 6.1. Không chặn luồng I/O

Netty dùng event loop để xử lý sự kiện I/O. Nếu một handler chạy trên event loop thực hiện truy vấn database đồng bộ, gọi HTTP blocking hoặc chờ khóa lâu, event loop đó không thể xử lý kịp các channel khác được gán cho nó. Hậu quả có thể là tăng latency trên nhiều kết nối cùng lúc.

RPC framework thường có executor để dispatch lời gọi đến service implementation. Cách dispatch phụ thuộc framework và cấu hình; không nên giả định mọi callback nghiệp vụ đều chạy trên event loop, cũng không nên giả định chúng luôn chạy trên một pool riêng. Hãy đọc hợp đồng thread của API đang dùng. Đặc biệt, tránh cấu hình kiểu direct executor cho handler có I/O blocking nếu nó khiến handler chạy trên thread vận chuyển.

Nếu nghiệp vụ cần thao tác blocking, hãy chuyển công việc sang executor có giới hạn và có khả năng từ chối khi quá tải. Đặt giới hạn hàng đợi, timeout cho thao tác phụ thuộc và trả lỗi có kiểm soát khi hệ thống không còn năng lực nhận thêm việc. Không tạo một thread mới cho mỗi RPC.

### 6.2. Để framework quản lý ByteBuf nội bộ

Khi ứng dụng nhận một request đã được giải mã thành object Protobuf hoặc DTO, ứng dụng nên xử lý object đó qua API RPC. Không cần tìm cách lấy `ByteBuf` từ pipeline nội bộ để tối ưu một cách phỏng đoán.

Chỉ khi tự viết `ChannelHandler` Netty, bạn mới trực tiếp chịu trách nhiệm với reference counting của `ByteBuf`. Khi giữ một buffer sau khi callback hiện tại kết thúc, phải tuân thủ quy tắc `retain`/`release` của handler và bảo đảm mỗi reference được giải phóng đúng một lần. Một lỗi giải phóng sớm có thể gây lỗi truy cập bộ nhớ; giữ reference quá lâu có thể làm rò rỉ bộ nhớ direct.

Không truyền đối tượng buffer nội bộ của framework ra khỏi phạm vi API được tài liệu hỗ trợ. Nếu cần chuyển dữ liệu giữa lớp RPC và một protocol riêng, hãy chuyển qua DTO hoặc một abstraction có quyền sở hữu dữ liệu rõ ràng.

### 6.3. Tôn trọng backpressure và giới hạn thông điệp

HTTP/2 và gRPC có flow control ở tầng transport, nhưng ứng dụng vẫn phải kiểm soát tốc độ tạo dữ liệu. Với streaming, không nên phát dữ liệu vô hạn vào một consumer đang chậm. Các API streaming của gRPC có trạng thái sẵn sàng gửi như `isReady()` và callback `setOnReadyHandler()` ở các observer phía server; dùng chúng để chỉ gửi tiếp khi consumer có thể nhận. Cách dùng cụ thể cần theo loại observer và phiên bản API.

Đặt giới hạn kích thước message, số request đồng thời, kích thước hàng đợi và thời gian xử lý. Giới hạn ở transport không thay thế giới hạn nghiệp vụ. Một request nhỏ về byte vẫn có thể yêu cầu một truy vấn rất tốn tài nguyên.

### 6.4. Thiết kế deadline, retry và cancellation

Deadline là ngân sách thời gian tối đa cho một RPC. Đặt deadline ở client và cân nhắc ngân sách còn lại khi service gọi tiếp service khác. Nếu mỗi hop tự đặt timeout dài mà không tính thời gian đã tiêu thụ, một request tổng thể có thể tồn tại lâu hơn mức người gọi chấp nhận.

Retry chỉ phù hợp với lỗi tạm thời và thao tác có ngữ nghĩa an toàn khi lặp lại. Với thao tác ghi, cần idempotency key hoặc cơ chế chống thực hiện trùng. Tránh cấu hình retry đồng thời ở nhiều lớp vì số lần gọi thực tế có thể nhân lên. Cancellation phải được truyền tới công việc phía server khi API/framework hỗ trợ, để giảm tài nguyên cho request mà client không còn chờ.

### 6.5. Quản lý TLS và vòng đời kết nối qua framework

TLS cần xác minh danh tính server bằng trust chain và hostname; mTLS còn xác minh certificate của client. Dùng API credentials/TLS context chính thức của RPC framework. Không chèn thêm một TLS handler vào pipeline do framework sở hữu nếu tài liệu không cho phép.

Kết nối RPC thường được tái sử dụng. Hãy cấu hình keepalive, giới hạn kết nối, health checking và graceful shutdown theo khả năng của framework. Khi dừng ứng dụng, ngừng nhận request mới, cho request đang chạy một khoảng thời gian hoàn tất, sau đó đóng channel/server. Thời gian chờ cần hữu hạn để tiến trình có thể kết thúc trong điều kiện lỗi.

## 7. Mở rộng đúng cách ở lớp ứng dụng

Các yêu cầu tùy biến thường có thể giải quyết mà không cần thay transport:

- **Xác thực và phân quyền:** kiểm tra token, principal và quyền truy cập trong interceptor/filter hoặc lớp service phù hợp.
- **Tracing và correlation ID:** đọc/ghi metadata qua API RPC; kết nối trace giữa các hop.
- **Metrics:** đo số lời gọi, latency, mã lỗi, số request đang hoạt động và tình trạng pool/executor bằng instrumentation được hỗ trợ.
- **Audit:** ghi nhận hành động nghiệp vụ và danh tính đã xác thực; tránh ghi token hoặc dữ liệu nhạy cảm vào log.
- **Chuyển đổi dữ liệu:** ánh xạ generated request/response sang command/query của domain ở adapter service, giữ domain độc lập với giao thức mạng.
- **Chính sách gọi dịch vụ:** deadline, retry, circuit breaker và giới hạn đồng thời ở một lớp được xác định rõ.

Một cấu trúc dễ bảo trì là để adapter RPC nhận request, kiểm tra metadata cần thiết, gọi use case và ánh xạ kết quả về response. Domain không cần phụ thuộc `Channel`, `EventLoop`, `ByteBuf` hoặc lớp builder của transport.

```text
RPC client
    -> generated stub
    -> Netty transport do framework quản lý
    -> RPC service adapter
    -> application use case
    -> domain và repository
```

Nếu framework không có extension point cho yêu cầu đặc thù, hãy xác minh giới hạn đó bằng tài liệu và thử nghiệm. Khi phải thay transport, cần có thiết kế tương thích giao thức, kế hoạch nâng cấp, kiểm thử tải/lỗi mạng và chủ sở hữu vận hành rõ ràng.

## 8. Kiểm thử ở đúng lớp

Không phải mọi kiểm thử RPC đều cần khởi động Netty thật. Hãy chọn loại kiểm thử theo hành vi cần xác minh.

| Loại kiểm thử | Mục tiêu | Công cụ/cách tiếp cận |
|---|---|---|
| Unit test nghiệp vụ | Kiểm tra use case, validation và quy tắc domain | Gọi trực tiếp use case với dependency giả |
| Test adapter RPC | Kiểm tra ánh xạ request/response, metadata và lỗi | Gọi service implementation hoặc test utility của framework |
| In-process RPC test | Kiểm tra stub/service và semantics RPC mà không cần socket | In-process server/channel test utility của gRPC |
| Transport integration test | Kiểm tra Netty transport, cổng, TLS, chứng thư và kết nối thật | Khởi động server trên cổng khả dụng trong test, gọi bằng client thật |
| Netty handler test | Kiểm tra codec hoặc handler Netty do ứng dụng tự viết | `EmbeddedChannel` |
| Resilience test | Kiểm tra timeout, cancellation, quá tải, consumer chậm và shutdown | Fault injection hoặc test tích hợp có kiểm soát |

`EmbeddedChannel` phù hợp để kiểm thử handler/codec Netty do ứng dụng sở hữu. Nó không thay thế kiểm thử toàn bộ gRPC hay Dubbo transport. Ngược lại, in-process RPC test có thể xác minh semantics của service mà không chứng minh TLS, socket hoặc Netty transport đang chạy đúng. Khi thay đổi cấu hình transport, cần có ít nhất một kiểm thử tích hợp đi qua transport thực tế.

Các tình huống nên đưa vào kiểm thử tích hợp gồm: chứng thư không hợp lệ, server đóng kết nối giữa lời gọi, deadline hết hạn, message vượt giới hạn, client hủy request, consumer streaming đọc chậm, server quá tải và shutdown khi còn request đang chạy.

## 9. Quy trình lựa chọn và tích hợp

Có thể áp dụng quy trình sau khi đưa một RPC library vào service:

1. **Xác định hợp đồng:** liệt kê phương thức, kiểu dữ liệu, streaming, yêu cầu tương thích và client cần hỗ trợ.
2. **Chọn framework:** so sánh gRPC, Dubbo hoặc framework phù hợp với hệ sinh thái và khả năng vận hành của tổ chức.
3. **Xác minh transport:** đọc tài liệu đúng phiên bản, xác định Netty transport có được dùng không và artifact nào cung cấp nó.
4. **Khóa dependency nhất quán:** dùng BOM hoặc dependency management của framework; kiểm tra dependency tree trước khi ép phiên bản Netty.
5. **Cấu hình bảo mật và giới hạn:** TLS/mTLS, trust roots, message size, deadline, keepalive, concurrency và executor.
6. **Tích hợp ở lớp ứng dụng:** dùng generated stub/service, interceptor/filter và adapter; giữ domain không phụ thuộc transport.
7. **Kiểm thử và quan sát:** unit test, RPC test, transport test, metrics, tracing và log có correlation ID.
8. **Vận hành vòng đời:** tái sử dụng channel, xử lý lỗi có kiểm soát và graceful shutdown.

Trước khi phát hành, có thể tự rà soát:

- [ ] Framework, phiên bản và transport đang dùng đã được ghi rõ.
- [ ] Các artifact RPC dùng phiên bản tương thích; không có ghi đè Netty ngoài chủ đích.
- [ ] Ứng dụng dùng API công khai để cấu hình TLS, executor, deadline và giới hạn message.
- [ ] Không có I/O blocking trên Netty event loop hoặc callback vận chuyển.
- [ ] Streaming có backpressure; hàng đợi và số request đồng thời có giới hạn.
- [ ] Retry chỉ áp dụng cho lỗi phù hợp và thao tác an toàn khi lặp lại.
- [ ] Channel/server được tái sử dụng và đóng có graceful shutdown.
- [ ] Có kiểm thử transport thực tế khi thay đổi cấu hình mạng/TLS.
- [ ] Metrics, tracing và audit được nối qua extension point chính thức.

## 10. Tình huống áp dụng

Một hệ thống quản lý đơn hàng có ba service: Order, Inventory và Payment. Các service cần trao đổi request có schema rõ ràng, gọi đồng bộ một số thao tác và streaming sự kiện ở một luồng khác. Đội phát triển Java muốn dùng Netty vì đã biết `EventLoop` và `Channel`.

Trong tình huống này, nên bắt đầu bằng việc chọn RPC framework đáp ứng hợp đồng và streaming. Nếu hệ thống cần Protobuf, client đa ngôn ngữ và HTTP/2, gRPC Java là một lựa chọn phù hợp; Netty transport có thể đảm nhiệm I/O bên dưới. Ứng dụng định nghĩa `.proto`, triển khai service, cấu hình TLS, deadline và interceptor. Các use case Order/Inventory/Payment không cần tạo `Bootstrap` hoặc quản lý `ByteBuf`.

Nếu sau đó có một thiết bị gửi frame nhị phân theo protocol riêng mà RPC framework không hỗ trợ, có thể tạo một endpoint Netty riêng cho adapter đó. Adapter giải mã frame, kiểm tra giới hạn, chuyển thành command của ứng dụng rồi gọi use case. Việc có endpoint Netty riêng không phải lý do để thay pipeline bên trong các kết nối gRPC đang chạy.

Hãy đánh giá quyết định bằng các câu hỏi: protocol nào cần được hỗ trợ? Ai sở hữu tương thích wire format? Ai chịu trách nhiệm retry và timeout? Cách giới hạn tải được kiểm thử ra sao? Đội nào vận hành TLS, metrics và nâng cấp dependency? Nếu các câu trả lời đều nằm trong năng lực của RPC framework, hãy dùng framework và giữ Netty ở dưới lớp tích hợp của nó.

## 11. Lỗi tích hợp thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Thêm `netty-all` phiên bản tùy ý để chữa lỗi classpath | Có thể xung đột với module Netty mà RPC framework yêu cầu | Kiểm tra dependency tree, BOM và artifact shaded/non-shaded |
| Tạo channel mới cho từng lời gọi RPC | Tăng chi phí kết nối, TLS handshake và tài nguyên | Tái sử dụng `ManagedChannel` theo vòng đời client |
| Dùng blocking stub trong event loop | Chặn xử lý I/O và làm tăng latency nhiều kết nối | Chuyển sang executor ứng dụng hoặc async stub |
| Gửi streaming không giới hạn | Tăng bộ nhớ và tạo áp lực lên consumer | Tôn trọng readiness/flow control và giới hạn hàng đợi |
| Tự chèn handler vào pipeline nội bộ | Có thể phá framing, TLS hoặc lifecycle | Dùng interceptor/filter/SPI được tài liệu hỗ trợ |
| Retry mọi lỗi | Tạo tải lặp và thực hiện trùng thao tác ghi | Phân loại lỗi, giới hạn retry và bảo đảm idempotency |
| Chỉ dùng EmbeddedChannel để kết luận RPC transport đúng | Không kiểm tra socket, TLS và tích hợp framework | Bổ sung test RPC và transport integration test |

## 12. Câu hỏi tự kiểm tra

1. Netty giải quyết phần nào của một RPC call, và phần nào thuộc RPC framework?
2. Vì sao việc thay phiên bản Netty bên dưới framework có thể gây lỗi dù code nghiệp vụ không đổi?
3. Khi nào nên dùng interceptor/filter thay vì thêm `ChannelHandler` vào pipeline?
4. Vì sao blocking stub không nên được gọi từ event loop?
5. `EmbeddedChannel` chứng minh được điều gì và không chứng minh được điều gì trong kiểm thử gRPC?
6. Những điều kiện nào cần có trước khi quyết định tự xây protocol RPC trên Netty?

Bạn có thể tự đánh giá bằng cách giải thích một lời gọi từ generated stub đến socket rồi quay lại service implementation, chỉ rõ trách nhiệm của từng lớp. Nếu trong lời giải thích xuất hiện việc ứng dụng tự quản lý `ByteBuf` hoặc `EventLoopGroup` dù không có handler/protocol riêng, hãy kiểm tra xem phần tích hợp có đang vượt quá API mà RPC framework hỗ trợ hay không.

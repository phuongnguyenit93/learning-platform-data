# Phân biệt Netty với Reactor Netty và Spring WebFlux

Netty, Reactor Netty và Spring WebFlux thường xuất hiện cùng nhau trong ứng dụng Java xử lý nhiều kết nối mạng. Chúng liên quan chặt chẽ nhưng **không cùng vai trò**: **Netty là bộ công cụ I/O mạng**, **Reactor Netty là lớp tích hợp Reactive Streams trên Netty**, còn **Spring WebFlux là framework xây dựng ứng dụng web theo mô hình reactive**.

Trong mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, việc phân biệt ba lớp này giúp xác định chính xác nơi cần cấu hình EventLoop, Channel, pipeline handler, codec, TCP/UDP, ByteBuf, backpressure, TLS và kiểm thử. Một ứng dụng Spring WebFlux có thể dùng Reactor Netty để nhận HTTP, rồi Reactor Netty dùng Netty để đọc/ghi socket; tuy nhiên WebFlux cũng có thể chạy trên máy chủ khác.

## 1. Mô hình ba tầng

```mermaid
flowchart TB
    A["Ứng dụng HTTP: controller / router / WebClient"] --> B["Spring WebFlux<br/>Xử lý yêu cầu web, binding, codec, phản hồi"]
    B -->|"Adapter Reactor Netty"| C["Reactor Netty<br/>HttpServer / HttpClient, TcpServer / TcpClient,<br/>Mono / Flux, kết nối và tài nguyên I/O"]
    C --> D["Netty<br/>EventLoop, Channel, ChannelPipeline,<br/>ByteBuf, codec, transport TCP/UDP"]
    D --> E["Socket và hệ điều hành"]
    B -.->|"Adapter máy chủ khác"| F["Tomcat / Jetty / Servlet non-blocking I/O"]
```

Sơ đồ biểu diễn **một cách triển khai phổ biến**, không phải chuỗi phụ thuộc bắt buộc trong mọi ứng dụng. Có thể viết máy chủ Netty trực tiếp, dùng Reactor Netty mà không cần Spring, hoặc chạy Spring WebFlux trên một máy chủ không dựa vào Netty.

- **Netty trả lời:** Làm thế nào chấp nhận kết nối, nhận byte, giải mã frame, xử lý sự kiện kênh và ghi dữ liệu hiệu quả?
- **Reactor Netty trả lời:** Làm thế nào biểu diễn I/O dựa trên Netty thành chuỗi `Mono`/`Flux` và quản lý HTTP/TCP/UDP theo mô hình reactive?
- **Spring WebFlux trả lời:** Làm thế nào biến HTTP request thành lời gọi controller/handler, chuyển đổi dữ liệu, xác thực đầu vào, xử lý lỗi và tạo HTTP response?

**Reactive Streams** là hợp đồng giữa `Publisher` và `Subscriber`, trong đó subscriber yêu cầu số phần tử có thể tiếp nhận bằng `request(n)`. **Project Reactor** cung cấp `Mono` (tối đa một phần tử) và `Flux` (từ không đến nhiều phần tử). Reactor Netty sử dụng các kiểu này để tích hợp với I/O; Spring WebFlux xây dựng mô hình web ở tầng cao hơn. Bản thân Netty không yêu cầu lập trình bằng `Mono`/`Flux`.

## 2. Bảng so sánh theo trách nhiệm

| Tiêu chí | Netty | Reactor Netty | Spring WebFlux |
| --- | --- | --- | --- |
| Bản chất | Framework mạng bất đồng bộ hướng sự kiện | Thư viện mạng reactive xây trên Netty và Project Reactor | Framework web reactive thuộc hệ sinh thái Spring |
| Điểm tiếp xúc chính | `EventLoopGroup`, `Channel`, `ChannelPipeline`, `ChannelHandler` | `HttpServer`, `HttpClient`, `TcpServer`, `TcpClient`, `Mono`, `Flux` | `@RestController`, `@GetMapping`, `RouterFunction`, `WebHandler`, `WebClient` |
| Dữ liệu xử lý | Byte, frame, message và sự kiện kênh | Luồng byte/message và yêu cầu/phản hồi HTTP dưới dạng publisher | Yêu cầu/phản hồi HTTP, DTO, nghiệp vụ, stream/SSE, WebSocket |
| Giao thức | TCP, UDP và nhiều giao thức được hỗ trợ bởi codec | HTTP, TCP, UDP và WebSocket qua API tương ứng | Chủ yếu HTTP, SSE và WebSocket ở tầng ứng dụng web |
| Cách viết xử lý | Callback trong handler; `ChannelFuture`/`Promise` | Kết hợp publisher với toán tử Reactor; callback tại ranh giới I/O | Controller dùng annotation hoặc functional routing; trả giá trị/`Mono`/`Flux` |
| Pipeline | `ChannelPipeline` chứa các handler mã hóa/giải mã và xử lý sự kiện | Reactor pipeline kết hợp luồng I/O; phía dưới vẫn có pipeline Netty | Chuỗi WebFilter, handler mapping, codec và reactive operator |
| Backpressure | Điều tiết đọc/ghi ở mức kênh, buffer, watermark | Kết hợp tín hiệu nhu cầu Reactive Streams với I/O; vẫn cần giới hạn tài nguyên | Điều phối nhu cầu qua publisher và adapter HTTP; phụ thuộc giao thức, server và codec |
| Bộ nhớ | Có thể trực tiếp sở hữu `ByteBuf` được reference-count | Thường được lớp tích hợp quản lý; vẫn có API cấp thấp dùng `ByteBuf` | Phần lớn làm việc với đối tượng/`DataBuffer`; cần chú ý giải phóng buffer khi thao tác thủ công |
| TLS | Tích hợp `SslHandler` vào pipeline | Cấu hình `secure(...)` trên client/server | Cấu hình TLS của server dùng bên dưới, thường qua Spring Boot hoặc reverse proxy |
| Kiểm thử tiêu biểu | `EmbeddedChannel`, kiểm thử handler/codec | Client/server tích hợp, `StepVerifier` cho luồng Reactor | `WebTestClient`, kiểm thử controller/route và tích hợp HTTP |
| Phù hợp nhất | Giao thức tùy biến, server TCP/UDP, tối ưu sát socket | Dịch vụ hoặc client mạng reactive cần API gọn mà không cần toàn bộ Spring | API HTTP/WebSocket cần routing, validation, security và thành phần Spring |

Lưu ý: bảng mô tả **mức trừu tượng được thiết kế để sử dụng**. Netty có codec HTTP và có thể tự xây HTTP server. Reactor Netty cũng có HTTP routing cơ bản. Khác biệt chính là số việc ứng dụng phải tự tổ chức và mức kiểm soát mà mỗi lớp cung cấp.

## 3. Netty: điều khiển kết nối và pipeline

Netty là nền tảng cho cả ba khi ứng dụng WebFlux chạy trên Reactor Netty. Một `EventLoop` theo dõi và xử lý sự kiện I/O của các `Channel` được gán cho nó; `ChannelPipeline` xếp các handler để biến byte thành thông điệp và xử lý thông điệp đó. Đây là điểm xuất phát tự nhiên nếu đang xây giao thức TCP tùy biến, UDP server, codec nhị phân hoặc các cơ chế điều khiển socket đặc thù.

Ví dụ sau nhận `GET /hello` qua HTTP/1.1 ở cổng `8080`. Mã được rút gọn để minh họa sự khác nhau về tầng API; mỗi phản hồi đóng kết nối và chưa có phần xử lý lỗi phục vụ production.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.Unpooled;
import io.netty.channel.*;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.*;
import java.nio.charset.StandardCharsets;

public class NettyHello {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup worker = new NioEventLoopGroup();
        try {
            Channel server = new ServerBootstrap()
                .group(boss, worker)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                          .addLast(new HttpServerCodec())
                          .addLast(new HttpObjectAggregator(64 * 1024))
                          .addLast(new SimpleChannelInboundHandler<FullHttpRequest>() {
                              @Override
                              protected void channelRead0(
                                      ChannelHandlerContext ctx,
                                      FullHttpRequest request) {
                                  boolean found = request.method() == HttpMethod.GET
                                      && "/hello".equals(request.uri());
                                  byte[] body = (found
                                      ? "Xin chào từ Netty"
                                      : "Không tìm thấy")
                                      .getBytes(StandardCharsets.UTF_8);

                                  FullHttpResponse response =
                                      new DefaultFullHttpResponse(
                                          HttpVersion.HTTP_1_1,
                                          found ? HttpResponseStatus.OK
                                                : HttpResponseStatus.NOT_FOUND,
                                          Unpooled.wrappedBuffer(body));

                                  response.headers().set(
                                      HttpHeaderNames.CONTENT_TYPE,
                                      "text/plain; charset=UTF-8");
                                  response.headers().setInt(
                                      HttpHeaderNames.CONTENT_LENGTH, body.length);
                                  ctx.writeAndFlush(response)
                                     .addListener(ChannelFutureListener.CLOSE);
                              }
                          });
                    }
                })
                .bind("127.0.0.1", 8080)
                .sync()
                .channel();

            server.closeFuture().sync();
        } finally {
            worker.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

Ứng dụng phải tự thiết lập `ServerBootstrap`, EventLoop, pipeline HTTP codec, bộ gom request, handler và vòng đời tài nguyên. `HttpObjectAggregator` tập hợp các phần của request thành `FullHttpRequest` và đặt giới hạn kích thước 64 KiB trong ví dụ. `SimpleChannelInboundHandler` tự giải phóng thông điệp inbound kiểu `FullHttpRequest` sau khi xử lý; khi dùng `ChannelInboundHandlerAdapter` hoặc chuyển tiếp `ByteBuf` bất đồng bộ, lập trình viên phải hiểu rõ quyền sở hữu và quy tắc `retain()`/`release()`.

**Hệ quả:** Netty cho quyền kiểm soát chi tiết, đổi lại cần tự xây nhiều phần mà một framework web đã cung cấp sẵn, như định tuyến cao cấp, binding DTO, xử lý ngoại lệ và tích hợp bảo mật ứng dụng.

## 4. Reactor Netty: I/O mạng dưới dạng Mono/Flux

Reactor Netty sử dụng Netty cho socket, EventLoop và transport, đồng thời cung cấp API reactive cho HTTP client/server và các transport khác. Ứng dụng có thể cấu hình server, tuyến HTTP và nội dung phản hồi mà không cần trực tiếp tạo `ChannelInitializer` hay `HttpServerCodec`.

Cùng endpoint `GET /hello`, lần này ở cổng `8081`:

```java
import reactor.core.publisher.Mono;
import reactor.netty.DisposableServer;
import reactor.netty.http.server.HttpServer;

public class ReactorNettyHello {
    public static void main(String[] args) {
        DisposableServer server = HttpServer.create()
            .host("127.0.0.1")
            .port(8081)
            .route(routes -> routes.get("/hello",
                (request, response) -> response
                    .header("Content-Type", "text/plain; charset=UTF-8")
                    .sendString(Mono.just("Xin chào từ Reactor Netty"))))
            .bindNow();

        server.onDispose().block();
    }
}
```

`HttpServer` thiết lập server và xử lý HTTP ở mức thấp hơn Spring MVC/WebFlux. `sendString(Mono.just(...))` mô tả phần dữ liệu gửi đi theo hợp đồng publisher. `bindNow()` chờ khởi động hoàn thành, còn `onDispose().block()` giữ chương trình ví dụ chạy trong luồng `main`; **không** đặt những lệnh chờ kiểu này trong callback xử lý request trên EventLoop.

Reactor Netty vẫn cho truy cập cấu hình Netty khi cần, nhưng điểm làm việc thông thường là các API như `HttpClient`, `HttpServer`, `TcpClient`, `TcpServer`, kết nối và các publisher. Nó phù hợp với gateway gọn, dịch vụ HTTP nhỏ hoặc HTTP client có nhiều yêu cầu I/O đồng thời mà không cần toàn bộ bộ tính năng của Spring.

**Chú ý về ranh giới TCP:** TCP truyền **dòng byte**, không giữ ranh giới thông điệp của ứng dụng. Ví dụ dùng `TcpServer` và `receive().asString()` không tự động tạo từng "dòng" hay từng bản tin hoàn chỉnh. Giao thức TCP tùy biến vẫn cần framing bằng độ dài, dấu phân cách hoặc codec; Reactor Netty không loại bỏ yêu cầu thiết kế giao thức.

## 5. Spring WebFlux: framework HTTP ở tầng ứng dụng

Spring WebFlux nằm trên cơ chế xử lý HTTP reactive và cung cấp annotated controller, functional endpoint, converter/codec, validation, filter, xử lý lỗi cùng khả năng tích hợp những thành phần Spring như Spring Security. Khi dùng Spring Boot với `spring-boot-starter-webflux` trong cấu hình web reactive thông thường, máy chủ mặc định là Reactor Netty.

Ví dụ tương đương ở cổng `8082` (tạo ứng dụng Spring Boot có dependency `spring-boot-starter-webflux`):

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@SpringBootApplication
public class WebFluxHelloApplication {
    public static void main(String[] args) {
        SpringApplication.run(WebFluxHelloApplication.class, args);
    }
}

@RestController
class HelloController {
    @GetMapping(value = "/hello", produces = MediaType.TEXT_PLAIN_VALUE)
    Mono<String> hello() {
        return Mono.just("Xin chào từ Spring WebFlux");
    }
}
```

Đặt trong `application.properties`:

```properties
server.port=8082
```

Spring nhận HTTP request qua adapter của máy chủ, định tuyến đến `HelloController`, sử dụng codec thích hợp để ghi phản hồi, và quản lý vòng đời server. Code xử lý nghiệp vụ không cần biết `ChannelPipeline` hay buffer của Netty. Một API thực tế có thể trả `Mono<Dto>` để serialize JSON, `Flux<Dto>` cho dữ liệu streaming hoặc `Flux<ServerSentEvent<?>>` cho SSE.

**WebFlux không đồng nghĩa Reactor Netty:** Spring WebFlux hỗ trợ adapter cho Tomcat, Jetty và Servlet non-blocking I/O. Phụ thuộc runtime cụ thể quyết định I/O ở tầng dưới. `WebClient` là HTTP client cấp cao trong Spring WebFlux và có thể dùng Reactor Netty làm connector; dùng `WebClient` cũng không buộc server ứng dụng phải chạy trên Reactor Netty.

**WebFlux cũng không đồng nghĩa Spring MVC:** Cả hai đều hỗ trợ controller dùng annotation, nhưng WebFlux thiết kế cho luồng xử lý non-blocking và reactive. Việc thêm cả `spring-boot-starter-web` và `spring-boot-starter-webflux` vào một ứng dụng Spring Boot thường dẫn đến việc Boot chọn ứng dụng MVC theo mặc định, trừ khi được cấu hình khác.

## 6. Theo dõi một HTTP request qua các tầng

Khi Spring WebFlux dùng Reactor Netty, một HTTP request đi theo thứ tự khái quát:

1. **Netty** nhận byte trên socket, kích hoạt EventLoop và chạy các handler transport/HTTP trong `ChannelPipeline`.
2. **Reactor Netty** kết nối nguồn dữ liệu bất đồng bộ với các publisher và cung cấp ngữ cảnh request/response HTTP.
3. **WebFlux** dùng server adapter, `WebHandler`, handler mapping và codec để chọn controller/route, đọc body, tạo kết quả.
4. **Controller/handler** chạy logic ứng dụng và trả dữ liệu hoặc `Mono`/`Flux`. Tín hiệu hoàn thành/lỗi đi ngược theo chuỗi để tạo response.
5. **Reactor Netty và Netty** mã hóa dữ liệu trả về, điều tiết việc ghi theo trạng thái I/O và gửi ra socket.

```text
Client
  -> TCP socket
  -> Netty EventLoop + ChannelPipeline
  -> Reactor Netty HTTP bridge
  -> Spring WebFlux adapter + routing + controller
  -> Mono/Flux response
  -> Reactor Netty outbound
  -> Netty Channel -> Client
```

Vì thế, một lỗi `ByteBuf` leak có thể bắt nguồn từ phần Netty/custom codec, trong khi lỗi định tuyến hoặc serialize JSON thường cần xem WebFlux. Việc chọn tầng để gỡ lỗi giúp tránh chỉnh sai chỗ.

## 7. Backpressure, threading và bộ nhớ: các điểm dễ nhầm

### 7.1. Reactive Streams backpressure không thay thế giới hạn socket

`request(n)` cho phép subscriber điều tiết **số phần tử mà publisher phát ra**. Ở Reactor Netty và WebFlux, nhu cầu này có thể được lan truyền qua các bước xử lý reactive; lớp vận chuyển cố gắng phối hợp nhu cầu với hoạt động đọc/ghi mạng. Tuy nhiên, không thể suy ra rằng một socket TCP, peer ở xa hoặc HTTP client sẽ dừng gửi ngay khi consumer yêu cầu ít dữ liệu.

- **Netty:** quan sát `Channel.isWritable()`, sự kiện `channelWritabilityChanged()`, write-buffer watermarks và điều chỉnh `autoRead`/nhịp đọc khi thiết kế protocol handler.
- **Reactor Netty:** dùng publisher hợp lý và cấu hình giới hạn kết nối, timeout, pool, kích thước decoder/buffer; tránh ghép một chuỗi `onBackpressureBuffer` không giới hạn.
- **WebFlux:** truyền dữ liệu theo luồng khi phù hợp; đặt giới hạn dữ liệu được gộp vào bộ nhớ, xử lý đúng trường hợp upload lớn, client chậm hoặc downstream chậm.

**Tình huống:** một endpoint đọc request body 100 MiB rồi dùng `collectList()` hoặc gom toàn bộ vào một chuỗi sẽ phải lưu lượng dữ liệu lớn trong bộ nhớ, dù code có dùng `Flux`. Muốn giảm áp lực bộ nhớ phải giữ được hành vi streaming xuyên suốt và đặt giới hạn phù hợp.

### 7.2. Cả ba có thể chạy trên EventLoop: tránh chặn luồng I/O

Netty thường phục vụ nhiều Channel bằng số EventLoop hữu hạn; Reactor Netty dùng những EventLoop của Netty; controller WebFlux trên Reactor Netty có thể được gọi trên các luồng đó. Chèn `Thread.sleep()`, chờ Future đồng bộ, gọi JDBC/JPA blocking hoặc xử lý CPU rất nặng trực tiếp trên EventLoop sẽ làm chậm **nhiều** kết nối, không chỉ request hiện tại.

Nếu bắt buộc dùng API blocking trong một chuỗi Reactor, có thể chuyển công việc đó sang scheduler thích hợp:

```java
Mono<Result> result = Mono.fromCallable(() -> legacyRepository.load())
    .subscribeOn(Schedulers.boundedElastic());
```

Mã minh họa giả định đã có `Result`, `legacyRepository` và import Reactor cần thiết. `boundedElastic` là cách cô lập phần blocking có kiểm soát, **không biến JDBC thành I/O non-blocking** và không phù hợp để đẩy vô hạn tác vụ CPU. Với workload chủ yếu dựa trên thư viện blocking, hãy cân nhắc Spring MVC hoặc thay thế dependency theo hướng non-blocking trước khi chuyển cả hệ thống sang WebFlux.

### 7.3. Ai sở hữu ByteBuf?

- Trong **Netty**, `ByteBuf` là đối tượng thường có reference count. Handler cuối cùng tiêu thụ một buffer phải giải phóng nó theo hợp đồng sở hữu. Nếu chuyển tiếp cho handler kế tiếp, không được giải phóng sớm; nếu giữ buffer để xử lý trễ, có thể phải `retain()` rồi `release()` cân bằng.
- Trong **Reactor Netty**, các API như `receive()`, `send()` có thể đưa lập trình viên tiếp xúc với `ByteBuf`/`ByteBufFlux`. Khi dùng các thao tác cấp thấp như `retain()` hoặc lưu dữ liệu ngoài vòng đời ban đầu, vẫn phải kiểm soát reference count.
- Trong **WebFlux**, codec thông thường xử lý dữ liệu và tài nguyên ở phía framework. Nhưng khi thao tác trực tiếp với `DataBuffer` (đặc biệt buffer pooled) hoặc hủy luồng sớm, lập trình viên cần tuân thủ hợp đồng ownership và dùng `DataBufferUtils.release(...)` khi chính mình chịu trách nhiệm giải phóng.

Không nên gọi `release()` bừa bãi trên một buffer do framework đang sở hữu: **double release** cũng là lỗi, tương tự memory leak do quên release.

### 7.4. Mono/Flux không tự bảo đảm mọi thao tác đều bất đồng bộ

`Mono.just(blockingCall())` **gọi `blockingCall()` ngay lúc tạo Mono**. Mã vẫn chặn luồng đang thực thi. `Mono.fromCallable(...)` hoãn lời gọi cho đến lúc subscribe, nhưng nếu không bố trí scheduler phù hợp thì công việc có thể vẫn chạy trên EventLoop. Kiểu trả về reactive phải đi cùng lựa chọn thư viện, scheduler và cách tiêu thụ dữ liệu đúng.

## 8. Chọn công nghệ theo tình huống

| Nhu cầu | Lựa chọn khởi đầu | Vì sao |
| --- | --- | --- |
| Xây protocol nhị phân riêng qua TCP với framing và codec đặc thù | **Netty** | Kiểm soát chính xác Channel, pipeline, decoder, buffer và transport |
| Xử lý UDP datagram, cấu hình handler mạng chuyên biệt | **Netty** | API sát transport và vòng đời packet |
| Viết HTTP server/client non-blocking nhỏ, không cần Spring | **Reactor Netty** | Có API HTTP, quản lý kết nối và publisher gọn trên nền Netty |
| Xây REST API/WebSocket/SSE có routing, validation và security của Spring | **Spring WebFlux** | Cung cấp mô hình ứng dụng, còn server adapter xử lý HTTP I/O |
| Ứng dụng CRUD chủ yếu gọi JDBC/JPA blocking và không có yêu cầu streaming lớn | **Cân nhắc Spring MVC** | Mô hình thread và thư viện phù hợp với lối xử lý blocking hơn |
| Ứng dụng Spring MVC muốn gọi nhiều API ngoài đồng thời | **WebClient có thể dùng độc lập** | Không bắt buộc chuyển controller/server sang WebFlux để dùng HTTP client reactive |

Ba lớp có thể phối hợp: dùng WebFlux cho HTTP API, Reactor Netty cho cấu hình HTTP client, và Netty handler tùy biến ở nơi cần kiểm soát transport. Khi mở rộng xuống tầng thấp hơn, cần hiểu rõ tác động đến lifecycle, thread và ownership.

## 9. TLS, quan sát và kiểm thử ở đúng tầng

**TLS:** với Netty thuần, ứng dụng bố trí `SslHandler`/`SslContext` trong pipeline; với Reactor Netty, dùng API `secure(...)` để cấu hình TLS cho client/server; với Spring WebFlux, cấu hình HTTPS ở server runtime (ví dụ thuộc tính `server.ssl.*` khi dùng Spring Boot) hoặc tại reverse proxy. Xác thực người dùng và phân quyền ứng dụng thuộc tầng như Spring Security, không phải tính năng tự xuất hiện chỉ vì đã bật TLS.

**Quan sát:** lỗi kết nối, timeouts, ghi chậm và leak buffer nên kiểm tra ở tầng Netty/Reactor Netty. Các vấn đề định tuyến, trạng thái HTTP, serialization và nghiệp vụ nên đo tại WebFlux. Khi bật metrics/tracing, cần nối được dấu vết từ request HTTP tới kết nối I/O và downstream để chẩn đoán đúng nguyên nhân.

**Kiểm thử:** sử dụng `EmbeddedChannel` để đẩy sự kiện/bản tin vào handler và kiểm tra outbound ở Netty; kiểm thử tích hợp Reactor Netty bằng `HttpClient`/`HttpServer` trên cổng thử nghiệm cùng với `StepVerifier` khi cần xác nhận publisher; dùng `WebTestClient` cho endpoint WebFlux mà không nhất thiết phải mở socket thật, rồi bổ sung kiểm thử end-to-end với server thật cho TLS, timeout hoặc backpressure.

Ví dụ kiểm tra nhanh ba chương trình mẫu khi lần lượt chạy chúng:

```bash
curl -i http://127.0.0.1:8080/hello   # Netty
curl -i http://127.0.0.1:8081/hello   # Reactor Netty
curl -i http://127.0.0.1:8082/hello   # Spring WebFlux
```

Về chức năng, cả ba có thể trả `HTTP 200` và chuỗi "Xin chào"; khác biệt nằm ở **phần việc mà lập trình viên phải tự lập trình**. Hai ví dụ đầu yêu cầu thư viện Netty/Reactor Netty tương ứng; ví dụ cuối yêu cầu ứng dụng Spring Boot WebFlux. Hãy để công cụ quản lý dependency đồng bộ phiên bản tương thích qua BOM của hệ sinh thái đang dùng.

## 10. Bài thực hành phân biệt trách nhiệm

Giả sử cần thêm endpoint stream trạng thái cảm biến tới 5.000 kết nối. Trước khi chọn công nghệ, hãy xác định giao thức dữ liệu:

1. Nếu cảm biến phát gói **UDP nhị phân**, vẽ `ChannelPipeline` Netty: nhận datagram → kiểm tra kích thước → decode → xử lý. WebFlux không phải API UDP server.
2. Nếu trình duyệt nhận **SSE qua HTTP**, mô tả controller WebFlux trả `Flux<ServerSentEvent<...>>`, Reactor Netty đảm nhiệm transport và Netty ghi ra socket. Định rõ cách xử lý client chậm và số lượng kết nối.
3. Nếu một tiến trình Java gọi **HTTP downstream** với hàng nghìn request đồng thời, phân biệt `HttpClient` của Reactor Netty với `WebClient` của Spring, đặt connection-pool limits và đo độ trễ thay vì chỉ so số luồng.

Khi review một PR, có thể dùng ba câu hỏi để phát hiện nhầm tầng: **Ai sở hữu socket/ByteBuf? Ai định nghĩa luồng publisher và nhu cầu dữ liệu? Ai quyết định route HTTP và DTO?** Trả lời lần lượt là **Netty**, **Reactor Netty/Project Reactor**, và **Spring WebFlux** (khi ứng dụng dùng đủ ba tầng).

## Tài liệu chính thức

- [Netty — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [Reactor Netty — HTTP Server Reference](https://projectreactor.io/docs/netty/release/reference/http-server.html)
- [Reactor Netty — TCP Server Reference](https://projectreactor.io/docs/netty/release/reference/tcp-server.html)
- [Spring Framework — WebFlux Overview](https://docs.spring.io/spring-framework/reference/web/webflux/new-framework.html)
- [Spring Framework — WebFlux Reactive Core](https://docs.spring.io/spring-framework/reference/web/webflux/reactive-spring.html)

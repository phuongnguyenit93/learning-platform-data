# Spring WebFlux với Reactor Netty và ranh giới tùy biến

Spring WebFlux cung cấp mô hình lập trình HTTP bất đồng bộ cho ứng dụng Spring. Reactor Netty đảm nhiệm phần máy chủ và máy khách mạng bên dưới, còn Netty cung cấp các thành phần I/O như `EventLoop`, `Channel`, `ChannelPipeline` và bộ đệm. Khi kết hợp ba lớp này, ứng dụng có thể xử lý nhiều kết nối đồng thời, truyền dữ liệu theo luồng và tận dụng hệ sinh thái Spring mà không phải tự xây dựng toàn bộ giao thức HTTP.

Điều quan trọng là chọn đúng ranh giới để tùy biến. Hầu hết hành vi HTTP nên được triển khai ở tầng WebFlux. Các thiết lập kết nối, timeout, TLS và connection pool thường thuộc Reactor Netty. Chỉ nên đi xuống `ChannelPipeline` hoặc API Netty trực tiếp khi yêu cầu thực sự liên quan đến byte, giao thức hoặc một handler ở mức transport.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích đường đi của một request từ Netty qua Reactor Netty đến Spring WebFlux và ngược lại.
- Phân biệt trách nhiệm của Spring WebFlux, Reactor Netty và Netty.
- Chọn vị trí phù hợp để cấu hình server, WebClient, TLS, timeout, codec và handler.
- Nhận diện các lỗi thường gặp khi đưa mã blocking, thao tác `ByteBuf` hoặc logic backpressure vào ứng dụng reactive.
- Kiểm thử hành vi ở cả tầng HTTP của WebFlux và tầng `ChannelHandler` của Netty.

## 1. Ba lớp trong một ứng dụng WebFlux

### Spring WebFlux: mô hình xử lý HTTP của ứng dụng

WebFlux là web framework reactive của Spring. Nó cung cấp các thành phần quen thuộc như controller với annotation, functional endpoint, `WebFilter`, xử lý lỗi, content negotiation và bộ đọc/ghi message. Lập trình viên mô tả ứng dụng nhận request nào, kiểm tra điều kiện gì và trả response ra sao.

Các kiểu dữ liệu thường gặp là `Mono<T>` cho kết quả không hoặc một phần tử và `Flux<T>` cho một chuỗi phần tử. Chúng triển khai Reactive Streams thông qua Reactor Core. Luồng dữ liệu được thực thi khi có subscriber và có thể truyền tín hiệu demand ngược về upstream để điều tiết việc phát dữ liệu.

WebFlux không tự biến một lời gọi blocking thành non-blocking. Nếu controller gọi JDBC đồng bộ, đọc file đồng bộ hoặc gọi một thư viện chặn thread, thread thực thi vẫn bị giữ lại cho đến khi thao tác đó kết thúc. Mô hình reactive chỉ phát huy tác dụng khi các thao tác I/O trong đường đi chính cũng có API bất đồng bộ hoặc được cô lập trên scheduler phù hợp.

### Reactor Netty: cầu nối HTTP reactive với Netty

Reactor Netty cung cấp API HTTP client và server dựa trên Netty, đồng thời tích hợp với Reactor. Trong một ứng dụng Spring Boot dùng WebFlux, Reactor Netty thường là máy chủ mặc định khi dependency tương ứng có mặt trên classpath. Spring Boot quản lý vòng đời server và kết nối nó với HTTP handler của WebFlux.

Reactor Netty cũng cung cấp `HttpClient` để WebClient gửi request ra ngoài. Vì vậy, một ứng dụng có thể dùng Reactor Netty cho cả chiều vào và chiều ra, nhưng hai chiều này có cấu hình và tài nguyên riêng: server nhận request của người dùng; client quản lý kết nối tới dịch vụ phụ thuộc.

### Netty: nền tảng I/O và pipeline

Netty cung cấp các primitive ở mức mạng: `EventLoopGroup`, `EventLoop`, `Channel`, `ChannelPipeline`, codec và buffer. Một `Channel` đại diện cho một kết nối hoặc một kênh I/O; các handler trong pipeline xử lý sự kiện theo thứ tự. `EventLoop` thực hiện I/O và chạy các callback liên quan đến những channel được gán cho nó.

Reactor Netty dùng các primitive đó để xây dựng API reactive. Ứng dụng WebFlux thường không cần biết handler nội bộ nào đang nằm trong pipeline. Khi truy cập trực tiếp vào Netty, ứng dụng nhận thêm quyền kiểm soát nhưng cũng phải tự chịu trách nhiệm về thứ tự handler, thread affinity, quyền sở hữu buffer và vòng đời kết nối.

| Lớp | Câu hỏi mà lớp đó giải quyết | Ví dụ thành phần |
|---|---|---|
| Spring WebFlux | Request HTTP này có ý nghĩa gì và response được tạo ra như thế nào? | `@RestController`, router function, `WebFilter`, codec |
| Reactor Netty | Server/client HTTP reactive cần kết nối và truyền dữ liệu ra sao? | `HttpServer`, `HttpClient`, connection provider, TLS, timeout |
| Netty | Byte và sự kiện I/O được xử lý trong một channel như thế nào? | `EventLoop`, `Channel`, `ChannelPipeline`, `ByteBuf` |

## 2. Đường đi của request và response

Ở chiều vào, socket được Netty quản lý. Reactor Netty chuyển các sự kiện và dữ liệu mạng thành hoạt động HTTP reactive. Adapter của Spring nối HTTP handler đó với chuỗi xử lý WebFlux. Request đi qua các filter, được định tuyến đến controller hoặc handler function, sau đó kết quả `Mono`/`Flux` được encode thành response và gửi trở lại qua Reactor Netty.

```mermaid
flowchart TD
    A[Client và TCP socket] --> B[Netty Channel và EventLoop]
    B --> C[Reactor Netty HTTP server]
    C --> D[Spring WebFlux HttpHandler]
    D --> E[WebFilter chain]
    E --> F[DispatcherHandler hoặc RouterFunction]
    F --> G[Controller / Handler]
    G --> H[Mono hoặc Flux]
    H --> I[HttpMessageWriter và codec]
    I --> C
    C --> B
    B --> J[Response về client]
```

Sơ đồ mô tả ranh giới trách nhiệm. Chi tiết handler nội bộ và thứ tự các thành phần trong pipeline có thể thay đổi theo phiên bản Spring Boot và Reactor Netty; không nên dựa vào tên hoặc vị trí của handler nội bộ nếu không có hợp đồng API công khai.

Một request có thể được xử lý mà không cần tạo một thread riêng. Event loop đọc dữ liệu, kích hoạt callback và chuyển các tín hiệu reactive. Khi một thao tác I/O bất đồng bộ chưa hoàn tất, event loop có thể tiếp tục phục vụ channel khác. Khi kết quả sẵn sàng, chuỗi xử lý tiếp tục theo cơ chế callback và scheduler của Reactor.

Đặc điểm này tạo ra một quy tắc vận hành quan trọng: không được giữ event loop trong một thao tác kéo dài hoặc blocking. Một đoạn mã blocking trong handler có thể làm chậm mọi channel đang dùng chung event loop đó, kể cả những request không liên quan.

## 3. Tích hợp WebFlux với Reactor Netty

### Dependency và lựa chọn server

Với Spring Boot, dependency thông dụng là starter WebFlux. Starter đưa vào các thành phần cần thiết cho WebFlux và Reactor Netty theo cấu hình mặc định của hệ sinh thái Spring Boot.

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
```

Nên để Spring Boot dependency management chọn các phiên bản tương thích của Spring Framework, Reactor và Netty. Tự nâng riêng một vài artifact `io.netty` có thể tạo ra tập phiên bản không đồng bộ, dẫn đến lỗi linkage hoặc hành vi khó chẩn đoán.

Reactor Netty là lựa chọn mặc định phổ biến, nhưng WebFlux không đồng nghĩa bắt buộc phải dùng duy nhất Reactor Netty. Spring có các adapter cho những runtime reactive khác. Nếu ứng dụng cần một runtime khác, hãy kiểm tra adapter và dependency tương thích của đúng phiên bản Spring Boot đang dùng.

### Controller trả về kiểu reactive

Controller nên trả về `Mono` hoặc `Flux` khi kết quả có thể được tạo bất đồng bộ hoặc cần truyền theo luồng. Ví dụ dưới đây giữ nguyên kiểu reactive từ service đến tầng HTTP:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    public Mono<OrderDto> findById(@PathVariable String id) {
        return orderService.findById(id);
    }

    @GetMapping(produces = MediaType.APPLICATION_NDJSON_VALUE)
    public Flux<OrderDto> findAll() {
        return orderService.findAll();
    }
}
```

`OrderService` ở ví dụ này cần trả về publisher reactive thực sự. Nếu nó chỉ bọc một lời gọi blocking bằng `Mono.just(orderRepository.findById(id))`, lời gọi repository đã chạy trước khi `Mono` được tạo. Cách viết đó không làm thao tác blocking trở thành bất đồng bộ.

Với dữ liệu phát liên tục, hãy chọn định dạng response và chính sách flush phù hợp. `text/event-stream` thường được dùng cho Server-Sent Events; NDJSON phù hợp khi client xử lý từng JSON object theo dòng. Một `Flux` không mặc nhiên có nghĩa response sẽ được gửi từng phần trong mọi định dạng và mọi cấu hình; codec, content type và cách client đọc response đều ảnh hưởng đến hành vi streaming.

### WebClient dùng Reactor Netty ở chiều gọi ra

WebClient là API HTTP client reactive của Spring. Khi Reactor Netty có mặt, WebClient thường sử dụng Reactor Netty làm connector mặc định. Có thể cấu hình rõ client connector khi cần kiểm soát pool, timeout hoặc TLS.

```java
ConnectionProvider provider = ConnectionProvider.builder("inventory-api")
        .maxConnections(100)
        .pendingAcquireTimeout(Duration.ofSeconds(5))
        .maxIdleTime(Duration.ofSeconds(20))
        .build();

HttpClient httpClient = HttpClient.create(provider)
        .responseTimeout(Duration.ofSeconds(3));

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://inventory.internal")
        .clientConnector(new ReactorClientHttpConnector(httpClient))
        .build();
```

Các giá trị trong ví dụ chỉ là điểm khởi đầu minh họa. Giới hạn kết nối cần được chọn theo lưu lượng, độ trễ của dịch vụ đích, số instance ứng dụng và ngân sách tài nguyên. `pendingAcquireTimeout` giới hạn thời gian chờ lấy một connection từ pool; `responseTimeout` giới hạn khoảng thời gian chờ response theo cấu hình của Reactor Netty. Timeout ở client không thay thế timeout nghiệp vụ hoặc deadline xuyên suốt nhiều lời gọi.

Khi gọi dịch vụ phụ thuộc, giữ kết quả ở dạng reactive:

```java
public Mono<InventoryDto> getInventory(String sku) {
    return inventoryClient.get()
            .uri("/api/items/{sku}", sku)
            .retrieve()
            .bodyToMono(InventoryDto.class);
}
```

Trong ứng dụng thực tế, cần xử lý status lỗi, timeout, retry có giới hạn và correlation ID theo chính sách nghiệp vụ. Không retry mọi lỗi một cách mù quáng: retry request không idempotent có thể tạo tác dụng phụ lặp lại, còn retry quá nhanh có thể làm dịch vụ đang quá tải nặng hơn.

## 4. Chọn đúng ranh giới tùy biến

Khi một yêu cầu mới xuất hiện, hãy xác định nó mô tả nghiệp vụ HTTP, hành vi client/server, hay thao tác transport. Đặt logic ở lớp cao nhất có thể đáp ứng yêu cầu để giữ cho ứng dụng dễ kiểm thử và ít phụ thuộc vào chi tiết nội bộ.

| Nhu cầu | Ranh giới nên dùng trước | Khi nào cần đi sâu hơn |
|---|---|---|
| Xác thực, phân quyền, header chung, request correlation | `WebFilter` hoặc Spring Security reactive | Chỉ khi cần xử lý dữ liệu trước/sau tầng HTTP của WebFlux |
| Định tuyến và xử lý nghiệp vụ | Controller hoặc functional endpoint | Khi cần một giao thức riêng hoặc semantics không phải HTTP |
| JSON, NDJSON, streaming body | WebFlux codecs và `HttpMessageReader`/`HttpMessageWriter` | Khi định dạng byte hoặc framing đặc thù không biểu diễn được bằng codec hiện có |
| Timeout, compression, giới hạn kết nối, TLS của server | Thuộc tính Spring Boot và customizer của server factory | Khi cần API riêng của Reactor Netty chưa được cấu hình ở tầng Boot |
| Pool, timeout, proxy, TLS của HTTP client | `WebClient` và `ReactorClientHttpConnector` | Khi cần kiểm soát sâu `HttpClient` |
| Thao tác với `Channel`, giao thức nhị phân hoặc handler transport | Reactor Netty hook hoặc Netty trực tiếp | Khi thật sự cần đọc/ghi byte hoặc tích hợp handler mức thấp |

### Tùy biến server qua Spring Boot

Nếu chỉ cần điều chỉnh timeout nhàn rỗi hoặc bật compression, hãy dùng cấu hình được Spring Boot hỗ trợ trước. Khi cần một tùy chọn Reactor Netty chưa có thuộc tính tương ứng, có thể đăng ký customizer cho `NettyReactiveWebServerFactory`.

```java
@Configuration
public class NettyServerConfiguration {

    @Bean
    WebServerFactoryCustomizer<NettyReactiveWebServerFactory> nettyServerCustomizer() {
        return factory -> factory.addServerCustomizers(httpServer ->
                httpServer
                        .idleTimeout(Duration.ofSeconds(30))
                        .compress(true)
        );
    }
}
```

Customizer tác động đến `HttpServer` mà Spring Boot dùng để tạo server. Cách này giữ quyền quản lý vòng đời server ở Spring Boot và tránh việc ứng dụng vô tình mở thêm một server thứ hai. API cụ thể có thể thay đổi giữa các dòng Spring Boot/Reactor Netty; hãy biên dịch theo dependency management của dự án và kiểm tra tài liệu đúng phiên bản trước khi dùng một tùy chọn mới.

Không tạo `HttpServer.create().bindNow()` trong một bean chỉ để thêm một route bên cạnh WebFlux. Việc đó tạo một server độc lập, có cổng, lifecycle, metrics và chính sách TLS riêng. Nếu mục tiêu là thêm endpoint vào ứng dụng Spring, hãy thêm controller hoặc route function. Nếu mục tiêu là một server Netty độc lập, hãy quản lý rõ startup, shutdown, health check và tài nguyên của server đó.

### Tùy biến HTTP client

Đối với outbound request, giữ cấu hình Reactor Netty ở một bean hoặc factory dùng chung. Không tạo một `ConnectionProvider` mới cho từng request, vì pool mới sẽ làm mất khả năng tái sử dụng connection và có thể khiến số socket tăng nhanh.

Một cấu hình client nên xác định rõ:

- Giới hạn connection đồng thời và thời gian chờ lấy connection.
- Thời gian sống/nhàn rỗi của connection theo đặc tính dịch vụ đích.
- Timeout kết nối, timeout phản hồi và deadline nghiệp vụ.
- TLS trust material, proxy và xác thực khi cần.
- Metrics theo tên client hoặc dịch vụ đích, đồng thời tránh tag có cardinality cao như URL chứa ID người dùng.

Pool cần được sizing cùng với giới hạn concurrency của luồng reactive. Nếu `flatMap` cho phép hàng nghìn lời gọi đồng thời nhưng pool chỉ có vài connection, nhiều publisher sẽ xếp hàng chờ. Nếu pool quá lớn, ứng dụng có thể gây áp lực lên dịch vụ đích và hệ điều hành. Hãy đo thời gian chờ pool, số connection đang dùng và latency thực tế để điều chỉnh.

### Khi nào cần truy cập ChannelPipeline?

Một số tích hợp đặc thù cần quan sát hoặc xử lý dữ liệu ở tầng Netty. Reactor Netty cung cấp hook để cấu hình channel khi nó được khởi tạo. Ví dụ khái niệm dưới đây minh họa một handler quan sát sự kiện rồi chuyển tiếp message cho handler kế tiếp:

```java
HttpServer server = HttpServer.create()
        .doOnChannelInit((observer, channel, remoteAddress) ->
                channel.pipeline().addLast("request-observer",
                        new ChannelInboundHandlerAdapter() {
                            @Override
                            public void channelRead(ChannelHandlerContext ctx, Object msg)
                                    throws Exception {
                                // Chỉ quan sát metadata; không giữ hoặc tiêu thụ msg.
                                ctx.fireChannelRead(msg);
                            }
                        }));
```

Đây là ví dụ về vị trí tích hợp, không phải một vị trí pipeline phổ quát cho mọi xử lý HTTP. Handler được thêm vào thời điểm khởi tạo channel; loại message nó nhìn thấy phụ thuộc thứ tự các handler và giai đoạn codec. Trước khi triển khai, cần xác định handler nằm trước hay sau decoder/encoder, message là `ByteBuf`, `HttpObject` hay đối tượng khác, và ai chịu trách nhiệm giải phóng message.

Nếu handler chỉ quan sát, nó phải chuyển tiếp sự kiện đúng một lần và không được âm thầm giữ tham chiếu đến message. Nếu handler tiêu thụ message, nó phải tuân thủ quy tắc ownership và reference counting. Tránh sửa pipeline nội bộ của Reactor Netty dựa trên tên handler không được cam kết công khai; nâng phiên bản có thể thay đổi cấu trúc đó.

## 5. EventLoop, blocking và scheduler

Reactor Netty dùng event loop để xử lý I/O. Các callback chạy trên event loop cần ngắn và không chặn. Không gọi `.block()`, `Thread.sleep()`, truy vấn JDBC đồng bộ hoặc thao tác file blocking trực tiếp trong controller, filter hay callback chạy trên event loop.

Nếu phải tích hợp một API blocking chưa thể thay thế, cô lập phần blocking trên `Schedulers.boundedElastic()`:

```java
public Mono<Customer> findCustomer(String id) {
    return Mono.fromCallable(() -> legacyCustomerDao.findById(id))
            .subscribeOn(Schedulers.boundedElastic());
}
```

`fromCallable` trì hoãn việc gọi DAO đến lúc subscribe; `subscribeOn` chuyển việc thực thi nguồn sang scheduler phù hợp cho tác vụ blocking. Không nên dùng `publishOn` một cách máy móc để chữa mọi vấn đề: nó chuyển các tín hiệu downstream sau vị trí đặt toán tử, trong khi `subscribeOn` điều khiển nơi subscription và nguồn bắt đầu thực thi.

`boundedElastic` có giới hạn tài nguyên và phù hợp để cô lập một lượng tác vụ blocking có kiểm soát. Nếu lượng blocking tăng cao, hàng đợi và thread vẫn có thể cạn. Giải pháp lâu dài là dùng driver hoặc client bất đồng bộ, giới hạn concurrency và đặt timeout cho thao tác phụ thuộc.

Một số lưu ý khi điều tra event loop:

- Thread dump có nhiều thread mang tên event loop đang ở trạng thái chờ I/O thường là bình thường; cần tìm thread bị giữ lâu trong stack trace.
- Một request chậm có thể làm chậm các request khác nếu callback blocking chạy trên cùng event loop.
- Không tự tạo `EventLoopGroup` hoặc `LoopResources` cho từng request hay từng bean mà không có lý do rõ ràng.
- Nếu tạo tài nguyên Reactor Netty riêng, phải quản lý lifecycle và đóng tài nguyên khi ứng dụng dừng.
- Đặt timeout ở các điểm chờ mạng và ở nghiệp vụ để publisher không treo vô hạn.

## 6. Backpressure và streaming

Reactive Streams có cơ chế demand: subscriber yêu cầu số phần tử mà nó sẵn sàng nhận, và publisher có thể điều chỉnh tốc độ phát theo demand đó. Trong một chuỗi WebFlux, backpressure giúp phối hợp tốc độ giữa nguồn dữ liệu, xử lý ứng dụng và response writer.

Tuy nhiên, backpressure không tự động bảo vệ mọi tầng. Nó không thay thế giới hạn kích thước request, giới hạn connection, timeout, rate limit hay kiểm soát bộ đệm. Một toán tử gom toàn bộ dữ liệu vào bộ nhớ hoặc một queue không giới hạn vẫn có thể gây cạn heap.

Ví dụ giới hạn số lời gọi dịch vụ phụ thuộc chạy đồng thời:

```java
public Flux<EnrichedOrder> enrich(Flux<Order> orders) {
    return orders.flatMap(
            order -> inventoryClient.get()
                    .uri("/api/items/{sku}", order.sku())
                    .retrieve()
                    .bodyToMono(InventoryDto.class)
                    .map(inventory -> new EnrichedOrder(order, inventory)),
            32
    );
}
```

Tham số `32` giới hạn số inner publisher được subscribe đồng thời trong phép `flatMap` này. Con số phù hợp cần được xác định từ năng lực của dịch vụ phụ thuộc và connection pool. Nếu cần giữ thứ tự đầu ra, cân nhắc `concatMap` hoặc một chiến lược khác, vì `flatMap` có thể phát kết quả theo thứ tự hoàn tất thay vì thứ tự đầu vào.

Không thêm `onBackpressureBuffer()` mà không đặt giới hạn và chính sách xử lý khi đầy. Nếu buộc phải buffer, hãy xác định dung lượng tối đa, thời gian tồn tại, hành vi khi tràn và metrics theo dõi. Với HTTP streaming, hãy kiểm thử client đọc chậm hoặc ngắt kết nối để chắc chắn nguồn dữ liệu được hủy và tài nguyên được giải phóng.

## 7. ByteBuf, DataBuffer và quyền sở hữu bộ nhớ

Netty dùng `ByteBuf` có reference counting để tái sử dụng bộ nhớ hiệu quả. Một buffer có thể được giải phóng về pool khi reference count về 0. Vì vậy, handler giữ hoặc chuyển giao `ByteBuf` phải tuân thủ quy tắc retain/release và ownership của Netty.

Ở tầng WebFlux, ứng dụng thường làm việc với `DataBuffer`. Với Reactor Netty, `DataBuffer` có thể được hỗ trợ bởi buffer có reference counting. Khi chỉ dùng controller, WebClient và codec chuẩn, hãy để framework quản lý vòng đời buffer. Không tự gọi `release()` trên buffer mà ứng dụng không sở hữu.

Khi viết code xử lý `DataBuffer` ở mức thấp, cần xác định rõ code đang đọc, chuyển tiếp, giữ lại hay loại bỏ buffer. `DataBufferUtils` cung cấp các hàm hỗ trợ như `release` và `retain`; dùng chúng theo đúng ownership của luồng. Với operator có thể loại bỏ phần tử khi cancel hoặc filter, cân nhắc `doOnDiscard` để giải phóng tài nguyên bị loại bỏ.

Ví dụ sau minh họa việc giải phóng buffer sau khi tự xử lý nội dung đã được gom:

```java
Mono<DataBuffer> aggregated = DataBufferUtils.join(request.getBody());

return aggregated.map(buffer -> {
    try {
        // Đọc nội dung từ buffer trong phạm vi sở hữu hiện tại.
        return decodePayload(buffer);
    } finally {
        DataBufferUtils.release(buffer);
    }
});
```

`DataBufferUtils.join` gom các buffer thành một buffer tổng hợp, vì vậy không nên dùng cách này cho body lớn hoặc không có giới hạn. Cần đặt giới hạn dung lượng phù hợp ở cấu hình codec và xử lý payload theo luồng khi kích thước có thể lớn. Đoạn mã cũng giả định code này chịu trách nhiệm giải phóng buffer được trả về; nếu buffer được chuyển tiếp cho thành phần khác, quyền sở hữu phải được chuyển giao thay vì giải phóng ngay.

Khi viết `ChannelHandler`, hãy tuân thủ hợp đồng của handler: nếu chuyển tiếp message bằng `ctx.fireChannelRead(msg)`, không được giải phóng message như thể đã tiêu thụ nó. Nếu giữ message sau khi callback kết thúc, phải retain và release đúng lúc. Lỗi thiếu release thường gây rò rỉ bộ nhớ direct; release hai lần có thể gây lỗi reference count hoặc làm hỏng luồng xử lý.

## 8. TLS và bảo mật kết nối

Trong ứng dụng WebFlux chạy bằng Spring Boot, ưu tiên cấu hình TLS qua thuộc tính server SSL mà Spring Boot hỗ trợ. Cách này giữ cấu hình chứng thư, khóa và lifecycle server trong cùng cơ chế cấu hình ứng dụng. Với yêu cầu nâng cao chưa được thuộc tính hỗ trợ, có thể dùng customizer của Reactor Netty để cấu hình SSL context.

Ở chiều gọi ra, cấu hình trust store hoặc SSL context trên HTTP client dùng chung. Không tắt xác minh chứng thư trong môi trường production để khắc phục nhanh lỗi handshake. Cần kiểm tra chuỗi chứng thư, hostname verification, thời hạn chứng thư, trust anchor và sự tương thích TLS giữa hai đầu.

TLS termination tại load balancer hoặc ingress cũng là một lựa chọn kiến trúc. Khi đó, cần xác định rõ hop nào mã hóa dữ liệu, cách truyền thông tin scheme/client address đáng tin cậy và chính sách mã hóa giữa proxy với ứng dụng. Không tin các header như `X-Forwarded-Proto` từ nguồn tùy ý; chỉ chấp nhận chúng từ proxy được tin cậy.

## 9. Kiểm thử theo đúng tầng

Không phải mọi kiểm thử đều cần mở socket thật. Chọn công cụ theo ranh giới đang xác minh:

| Phạm vi | Công cụ phù hợp | Điều cần xác minh |
|---|---|---|
| Logic reactive của service | `StepVerifier` | Giá trị phát ra, thứ tự, completion, error, cancel và timeout |
| Controller/filter/codec của WebFlux | `WebTestClient` bind với application context | Status, header, body, validation, filter và encoding |
| Tích hợp server thật | `WebTestClient` hoặc HTTP client với server chạy trên cổng ngẫu nhiên | TLS, connection, timeout, streaming và cấu hình runtime |
| Một `ChannelHandler` Netty riêng | `EmbeddedChannel` | Sự kiện vào/ra, thứ tự handler, exception và giải phóng buffer |

Ví dụ kiểm thử endpoint bằng `WebTestClient`:

```java
webTestClient.get()
        .uri("/api/orders")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().contentTypeCompatibleWith(MediaType.APPLICATION_NDJSON)
        .expectBodyList(OrderDto.class)
        .hasSize(2);
```

Ví dụ kiểm thử publisher độc lập:

```java
StepVerifier.create(orderService.findById("order-42"))
        .expectNextMatches(order -> order.id().equals("order-42"))
        .verifyComplete();
```

Với `EmbeddedChannel`, hãy kiểm tra cả đường đi message và ownership. Sau khi kiểm thử, gọi `finishAndReleaseAll()` để dọn các message còn trong channel. Một bài test chỉ xác minh output đúng nhưng bỏ qua buffer còn tồn đọng có thể che giấu lỗi rò rỉ tài nguyên.

Các tình huống đáng kiểm thử thêm gồm client ngắt kết nối giữa stream, downstream đọc chậm, upstream phát lỗi, pool cạn, timeout khi lấy connection, TLS handshake thất bại và server shutdown khi còn request đang chạy.

## 10. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Nhiều request chậm cùng lúc dù CPU không cao | Có blocking call trên event loop hoặc pool thread bị giữ | Lấy thread dump, tìm JDBC, `block()`, sleep hoặc I/O đồng bộ trong stack trace |
| Request outbound chờ lâu trước khi gửi | Connection pool hết slot hoặc pending acquire timeout quá lớn | Đo active/idle/pending connection và giới hạn concurrency của `flatMap` |
| Heap/direct memory tăng khi stream tải lớn | Buffer không được release, gom body không giới hạn hoặc queue quá lớn | Theo dõi direct memory, kiểm tra ownership và giới hạn body/buffer |
| Client nhận response theo đợt lớn thay vì từng phần | Codec, buffering, proxy hoặc cách client đọc response | Kiểm tra content type, flush, proxy buffering và thử client đọc stream trực tiếp |
| Lỗi khi nâng phiên bản Netty | Các artifact Netty không đồng bộ hoặc code phụ thuộc pipeline nội bộ | Dùng dependency management thống nhất và rà soát custom handler |
| TLS handshake thất bại | Trust chain, hostname, chứng thư hết hạn hoặc cấu hình protocol/cipher | Kiểm tra chứng thư hai đầu và log handshake có kiểm soát |
| Server mở nhiều cổng ngoài dự kiến | Ứng dụng tự bind một `HttpServer` bên cạnh server do Spring Boot quản lý | Rà soát nơi gọi `bind`/`bindNow` và cấu hình lifecycle |

Khi bật wiretap hoặc log byte mạng, chỉ bật có thời hạn trong môi trường kiểm soát. Log payload có thể chứa token, thông tin cá nhân hoặc dữ liệu nghiệp vụ. Ưu tiên metrics và log metadata đã loại bỏ dữ liệu nhạy cảm.

## 11. Quy trình chọn giải pháp

Khi tích hợp một tính năng mới, có thể đi theo trình tự sau:

1. Xác định tính năng thuộc HTTP semantics, client/server transport hay giao thức mức byte.
2. Kiểm tra thuộc tính Spring Boot và API WebFlux hiện có trước khi thêm custom code.
3. Nếu cần cấu hình Reactor Netty, tạo customizer hoặc client bean dùng chung và quản lý lifecycle rõ ràng.
4. Chỉ thêm `ChannelHandler` khi cần hook mức thấp; ghi rõ vị trí pipeline, loại message và quy tắc ownership.
5. Kiểm thử tại tầng tương ứng, sau đó thêm một kiểm thử tích hợp cho đường đi thực tế.
6. Đo latency, throughput, pool, event loop và memory dưới tải đại diện trước khi chốt giá trị cấu hình.

### Bảng quyết định nhanh

| Tình huống | Lựa chọn phù hợp |
|---|---|
| API Spring thông thường, có streaming hoặc I/O reactive | WebFlux với Reactor Netty mặc định |
| Cần auth, filter, route hoặc codec tùy chỉnh | Giữ ở tầng WebFlux |
| Cần timeout, compression, pool hoặc TLS đặc thù | Tùy biến Reactor Netty qua cấu hình/customizer |
| Cần quan sát hoặc xử lý frame/byte ở channel | Hook Reactor Netty hoặc Netty `ChannelHandler` |
| Giao thức TCP/UDP riêng, không cần mô hình HTTP của Spring | Xây dựng server/client Netty trực tiếp có lifecycle riêng |
| Phần lớn thư viện nghiệp vụ đều blocking và không cần streaming reactive | Đánh giá Spring MVC hoặc thay thế dần các phụ thuộc blocking trước khi chọn WebFlux |

## Kết luận

Spring WebFlux giúp tổ chức logic HTTP theo mô hình reactive; Reactor Netty kết nối mô hình đó với server/client HTTP; Netty cung cấp nền tảng I/O và pipeline. Khi giữ đúng ranh giới, ứng dụng có thể tận dụng Spring ở tầng nghiệp vụ, Reactor Netty ở tầng kết nối và chỉ dùng Netty trực tiếp cho những yêu cầu thực sự cần kiểm soát channel hoặc byte.

Chất lượng của tích hợp phụ thuộc vào việc giữ event loop không bị blocking, giới hạn concurrency và buffer, quản lý đúng ownership của `ByteBuf`/`DataBuffer`, cấu hình timeout/TLS rõ ràng và kiểm thử đúng tầng. Những nguyên tắc này giúp ứng dụng vừa giữ được tính tiện dụng của WebFlux vừa duy trì khả năng kiểm soát cần thiết của một hệ thống chạy trên Netty.

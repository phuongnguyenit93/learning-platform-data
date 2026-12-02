# Reactor Netty bổ sung mô hình lập trình nào

Reactor Netty bổ sung **mô hình lập trình phản ứng (reactive programming)** lên trên khả năng I/O bất đồng bộ, hướng sự kiện của Netty. Thay vì phải tự tổ chức toàn bộ luồng xử lý bằng callback, `ChannelHandler` và `ChannelFuture`, ứng dụng có thể biểu diễn dữ liệu và kết quả mạng bằng `Mono` hoặc `Flux`, rồi kết hợp chúng bằng các toán tử như `map`, `flatMap`, `filter`, `timeout`, `retryWhen` và `onErrorResume`.

Mô hình này dựa trên Reactive Streams và Project Reactor. Nó giúp mô tả một luồng xử lý bất đồng bộ có thể kết hợp, truyền lỗi, hủy tác vụ và điều tiết nhu cầu dữ liệu (backpressure). Reactor Netty vẫn sử dụng Netty ở tầng vận chuyển: `EventLoop`, `Channel`, pipeline, socket và cơ chế quản lý bộ đệm vẫn là nền tảng thực thi bên dưới.

## 1. Từ API hướng sự kiện của Netty đến API phản ứng

Netty cung cấp nền tảng mạng bất đồng bộ hiệu năng cao. Một kết nối được đại diện bởi `Channel`; các sự kiện đọc, ghi, kết nối và đóng kênh được chuyển qua pipeline gồm nhiều `ChannelHandler`. Các thao tác I/O thường hoàn tất thông qua callback hoặc `ChannelFuture`.

Ví dụ, với API Netty mức thấp, một handler có thể nhận dữ liệu trong `channelRead`, xử lý `ByteBuf`, rồi gọi `writeAndFlush`. Cách làm này cho phép kiểm soát chi tiết pipeline và vòng đời tài nguyên, nhưng khi một nghiệp vụ cần gọi nhiều dịch vụ, ghép nhiều kết quả hoặc xử lý chuỗi dữ liệu dài, lập trình viên phải tự tổ chức callback, trạng thái, xử lý lỗi và việc phối hợp giữa các thao tác.

Reactor Netty cung cấp một lớp API phản ứng cho các giao thức và transport mà nó hỗ trợ. Ứng dụng mô tả kết quả hoặc luồng dữ liệu bằng các kiểu của Reactor; Reactor Netty chuyển các thao tác đó xuống Netty để thực hiện I/O.

```mermaid
flowchart TD
    A[Ứng dụng] --> B[Mono / Flux và toán tử Reactor]
    B --> C[Reactor Netty: HTTP, TCP và UDP client/server]
    C --> D[Netty: Channel, Pipeline, EventLoop, ByteBuf]
    D --> E[Socket và hệ điều hành]
```

Hai tầng có trách nhiệm khác nhau:

- **Netty** cung cấp cơ chế vận chuyển dữ liệu và khả năng điều khiển chi tiết kết nối, pipeline, bộ đệm và vòng đời `Channel`.
- **Reactor Core** cung cấp các kiểu dữ liệu phản ứng và toán tử để mô tả, kết hợp và điều tiết luồng bất đồng bộ.
- **Reactor Netty** nối hai phần đó lại, cung cấp API mạng trả về hoặc tiêu thụ các kiểu Reactive Streams.

Vì vậy, Reactor Netty không thay thế EventLoop hay Channel. Nó thay đổi cách tầng ứng dụng diễn đạt và phối hợp công việc mạng.

## 2. Reactive Streams là hợp đồng cốt lõi

Reactive Streams định nghĩa một giao thức bất đồng bộ giữa bên phát dữ liệu và bên tiêu thụ dữ liệu. Các thành phần quan trọng gồm:

| Thành phần | Vai trò |
| --- | --- |
| `Publisher<T>` | Phát ra một chuỗi tín hiệu chứa dữ liệu kiểu `T` hoặc kết thúc bằng lỗi. |
| `Subscriber<T>` | Nhận các tín hiệu từ publisher. |
| `Subscription` | Đại diện cho đăng ký giữa hai bên; subscriber dùng nó để yêu cầu dữ liệu hoặc hủy đăng ký. |
| `Processor<T, R>` | Vừa là subscriber của dữ liệu đầu vào, vừa là publisher của dữ liệu đầu ra. |

Một subscriber nhận `onSubscribe`, sau đó có thể gọi `request(n)` để báo số phần tử mình sẵn sàng tiếp nhận. Publisher gửi tối đa theo nhu cầu đã được yêu cầu, rồi phát `onComplete` khi hoàn tất hoặc `onError` khi có lỗi. Subscriber cũng có thể gọi `cancel()` để hủy việc nhận dữ liệu.

Hợp đồng này tạo cơ sở cho backpressure: bên tiêu thụ có thể điều tiết tốc độ dữ liệu đi vào phần xử lý của mình. Điều đó hữu ích khi một nguồn mạng phát dữ liệu nhanh hơn tốc độ mà ứng dụng có thể giải mã, ghi cơ sở dữ liệu hoặc chuyển tiếp đến dịch vụ khác.

## 3. `Mono` và `Flux` biểu diễn kết quả mạng

Project Reactor triển khai Reactive Streams bằng hai kiểu được sử dụng thường xuyên:

| Kiểu | Số phần tử | Trường hợp thường gặp |
| --- | --- | --- |
| `Mono<T>` | Không có hoặc có một phần tử | Một phản hồi HTTP, kết quả tra cứu, thao tác bind hoặc một kết quả nghiệp vụ. |
| `Flux<T>` | Không có, một hoặc nhiều phần tử | Luồng byte, nhiều bản ghi, sự kiện liên tục hoặc dữ liệu được truyền theo từng phần. |

Các kiểu này không phải là thread và cũng không tự tạo ra một thread cho mỗi yêu cầu. Chúng mô tả một chuỗi tín hiệu có thể được kết hợp trước khi thực thi. Khi một subscriber đăng ký, publisher mới bắt đầu hoặc kích hoạt công việc theo cách triển khai của nguồn dữ liệu.

Ví dụ, một client có thể biểu diễn phần thân phản hồi HTTP thành `Mono<String>`:

```java
Mono<String> greeting = HttpClient.create()
    .get()
    .uri("http://localhost:8080/hello")
    .responseContent()
    .aggregate()
    .asString();
```

`greeting` mô tả kết quả bất đồng bộ. Trong một ứng dụng phản ứng, phương thức gọi có thể trả tiếp `Mono<String>` cho tầng trên để ghép với nghiệp vụ khác, thay vì chặn luồng hiện tại để lấy ngay chuỗi kết quả.

Các toán tử giúp diễn đạt quan hệ giữa những thao tác:

```java
Mono<String> result = fetchProfile(userId)
    .flatMap(profile -> fetchPermissions(profile.id())
        .map(permissions -> format(profile, permissions)))
    .timeout(Duration.ofSeconds(3))
    .onErrorResume(TimeoutException.class,
        error -> Mono.just("Dữ liệu tạm thời chưa sẵn sàng"));
```

Trong ví dụ, thao tác lấy quyền chỉ chạy sau khi có hồ sơ; `map` biến đổi kết quả, `timeout` đặt giới hạn thời gian và `onErrorResume` cung cấp nhánh xử lý lỗi. Các phương thức `fetchProfile` và `fetchPermissions` ở đây đại diện cho những API trả về `Mono`; chúng có thể sử dụng Reactor Netty để giao tiếp qua mạng.

## 4. Backpressure kết nối nhu cầu ứng dụng với luồng I/O

Trong xử lý mạng, dữ liệu có thể đến liên tục. Nếu ứng dụng đọc nhanh từ socket nhưng xử lý chậm, dữ liệu có thể tích tụ trong các hàng đợi và bộ đệm, làm tăng độ trễ cũng như mức sử dụng bộ nhớ.

Với Reactive Streams, subscriber báo nhu cầu bằng `request(n)`. Các toán tử Reactor truyền và điều chỉnh nhu cầu đó dọc theo chuỗi xử lý. Reactor Netty phối hợp mô hình này với cơ chế đọc/ghi của Netty để kiểm soát việc đưa dữ liệu mạng vào và ra khỏi chuỗi phản ứng.

Ví dụ, khi nhận một luồng dữ liệu, ứng dụng có thể xử lý từng phần thay vì gom toàn bộ vào bộ nhớ:

```java
Flux<String> lines = inbound.receive()
    .asString()
    .map(String::trim)
    .filter(line -> !line.isEmpty());

return lines
    .concatMap(this::processLine)
    .then();
```

`concatMap` xử lý tuần tự từng phần tử theo thứ tự, phù hợp khi nghiệp vụ cần giữ thứ tự xử lý. Nếu nghiệp vụ cho phép xử lý đồng thời, có thể cân nhắc `flatMap` và giới hạn mức đồng thời phù hợp. Việc chọn toán tử ảnh hưởng đến thứ tự, mức song song và lượng công việc có thể đang chờ.

Backpressure là cơ chế điều tiết trong chuỗi xử lý. Nó không bảo đảm bên gửi từ xa dừng phát dữ liệu ngay lập tức: dữ liệu vẫn có thể nằm trong bộ đệm của hệ điều hành, TCP, Netty hoặc thiết bị mạng. Ứng dụng cần thiết kế giới hạn kích thước thông điệp, thời gian chờ và dung lượng hàng đợi phù hợp với giao thức thực tế.

Đối với dữ liệu đầu ra, các API như `send` và `sendString` nhận một publisher. Điều này cho phép tạo dữ liệu theo luồng và để tầng mạng tiêu thụ bất đồng bộ, thay vì bắt buộc tạo sẵn toàn bộ nội dung trong một mảng lớn.

## 5. Ví dụ: xây dựng HTTP server và client

Reactor Netty có thể được dùng độc lập để tạo HTTP server. Handler của route trả về một publisher biểu diễn công việc gửi phản hồi:

```java
import reactor.core.publisher.Mono;
import reactor.netty.DisposableServer;
import reactor.netty.http.server.HttpServer;

public class GreetingServer {
    public static void main(String[] args) {
        DisposableServer server = HttpServer.create()
            .host("0.0.0.0")
            .port(8080)
            .route(routes -> routes.get("/hello", (request, response) ->
                response.header("Content-Type", "text/plain; charset=UTF-8")
                    .sendString(Mono.just("Xin chào từ Reactor Netty"))))
            .bindNow();

        // Chờ server kết thúc trên luồng khởi chạy ứng dụng.
        server.onDispose().block();
    }
}
```

Handler không cần tự tạo thread cho mỗi kết nối. `sendString` nhận `Mono<String>` và trả về một publisher đại diện cho quá trình gửi phản hồi. `bindNow()` và `onDispose().block()` trong ví dụ thuộc phần khởi chạy, chờ vòng đời server trên luồng main; không đưa cách chặn này vào handler đang chạy trên EventLoop.

Một HTTP client có thể tạo publisher cho phần thân phản hồi:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.netty.http.client.HttpClient;

public class GreetingClient {
    static Mono<String> fetchGreeting() {
        return HttpClient.create()
            .get()
            .uri("http://localhost:8080/hello")
            .responseContent()
            .aggregate()
            .asString();
    }

    public static void main(String[] args) {
        // Chặn tại ranh giới chương trình dòng lệnh để in kết quả.
        String body = fetchGreeting().block(Duration.ofSeconds(5));
        System.out.println(body);
    }
}
```

Trong ứng dụng server hoặc ứng dụng dùng WebFlux, nên trả tiếp publisher để tầng gọi quyết định cách kết hợp và tiêu thụ kết quả. `block()` chỉ phù hợp ở ranh giới đồng bộ được kiểm soát, chẳng hạn chương trình dòng lệnh hoặc một điểm tích hợp bắt buộc phải gọi API đồng bộ. Không gọi `block()` trên EventLoop hoặc trong chuỗi xử lý request phản ứng.

Lưu ý: `aggregate()` gom toàn bộ phần thân vào một kết quả trước khi chuyển thành chuỗi. Cách này tiện với nội dung nhỏ, nhưng có thể tiêu tốn nhiều bộ nhớ với phản hồi lớn. Với dữ liệu lớn hoặc truyền liên tục, hãy xử lý theo từng phần tử của `Flux`.

## 6. EventLoop vẫn là nền tảng thực thi

Reactor Netty dựa vào mô hình EventLoop của Netty để phục vụ nhiều kết nối bằng số lượng luồng I/O có kiểm soát. Các callback và toán tử phản ứng thường tiếp tục chạy trên luồng phát tín hiệu hiện tại, trừ khi chuỗi được chuyển sang scheduler khác. Vì vậy, dùng `Mono` hoặc `Flux` không tự động làm cho một đoạn mã đồng bộ trở thành không chặn.

Những thao tác sau có thể làm nghẽn EventLoop nếu được thực hiện trực tiếp trong handler:

- Gọi API cơ sở dữ liệu hoặc HTTP đồng bộ và chờ kết quả.
- Đọc/ghi tệp đồng bộ với thời gian xử lý dài.
- Gọi `Thread.sleep`, `Future.get`, `CountDownLatch.await` hoặc `block()`.
- Thực hiện tính toán nặng trong một callback I/O.

Nếu phải tích hợp tạm thời một API đồng bộ, có thể chuyển phần gọi đó sang scheduler dành cho tác vụ có khả năng chặn:

```java
Mono<Result> result = Mono.fromCallable(() -> legacyService.load(id))
    .subscribeOn(Schedulers.boundedElastic());
```

Trong đó `Schedulers.boundedElastic()` dành cho công việc có khả năng chặn và có giới hạn tài nguyên. Với hệ thống mới, nên ưu tiên client cơ sở dữ liệu và client mạng có API bất đồng bộ hoặc phản ứng để giữ chuỗi xử lý không chặn từ đầu đến cuối.

Hai toán tử thường được dùng khi điều chỉnh scheduler là:

- `subscribeOn` ảnh hưởng nơi bắt đầu quá trình subscribe và thực thi nguồn ở phía upstream.
- `publishOn` chuyển việc xử lý các tín hiệu ở phía downstream kể từ vị trí đặt toán tử.

Chuyển scheduler có chi phí và ảnh hưởng đến thứ tự thực thi. Chỉ nên dùng khi có lý do rõ ràng, đặc biệt cần tách công việc chặn hoặc công việc CPU nặng khỏi EventLoop.

## 7. Lỗi, hủy và vòng đời tài nguyên

Trong chuỗi phản ứng, lỗi được truyền bằng tín hiệu `onError`. Ứng dụng có thể xử lý lỗi tại vị trí phù hợp bằng `onErrorResume`, biến đổi lỗi bằng `onErrorMap`, đặt giới hạn thời gian bằng `timeout` hoặc thử lại bằng `retryWhen`.

Thử lại cần dựa trên tính chất của thao tác. Một yêu cầu đọc có thể phù hợp để thử lại khi gặp lỗi tạm thời; một yêu cầu ghi hoặc thanh toán có thể gây tác dụng phụ lặp lại nếu phía server đã xử lý nhưng phản hồi bị mất. Với thao tác có tác dụng phụ, cần có khóa idempotency hoặc cơ chế bảo đảm nghiệp vụ trước khi cấu hình retry.

Khi subscriber hủy đăng ký, tín hiệu hủy được truyền ngược lên publisher để dừng công việc còn có thể dừng và giải phóng tài nguyên liên quan. Mức độ hủy được một thao tác mạng hoặc máy chủ từ xa tiếp nhận còn tùy giai đoạn thực thi và giao thức; không nên giả định rằng hủy ở client luôn đảo ngược được công việc phía server đã bắt đầu.

Reactor Netty vẫn sử dụng `ByteBuf` có reference counting của Netty. Khi làm việc qua các phép chuyển đổi cấp cao như `asString()`, phần lớn chi tiết bộ đệm được API quản lý. Nếu lấy `ByteBuf` ra khỏi chuỗi để lưu giữ hoặc chuyển sang nơi khác, cần hiểu rõ quyền sở hữu và vòng đời tham chiếu: chỉ `retain()` khi cần giữ thêm quyền sở hữu, và `release()` đúng số lần theo hợp đồng của API. Giữ buffer quá lâu hoặc giải phóng sai có thể gây rò rỉ bộ nhớ hay lỗi truy cập buffer đã được giải phóng.

## 8. Reactor Netty tích hợp với hệ sinh thái nào?

Reactor Netty có thể dùng trực tiếp qua các API HTTP, TCP và UDP để xây dựng client hoặc server. Với UDP, các API `UdpClient` và `UdpServer` cung cấp cách xử lý datagram theo luồng phản ứng. UDP không bảo đảm giao hàng, thứ tự hay loại bỏ bản sao như TCP; ứng dụng cần tự bổ sung xác nhận, đánh số thứ tự hoặc cơ chế phục hồi nếu nghiệp vụ yêu cầu những bảo đảm đó. Reactor Netty cũng là một lựa chọn transport phổ biến trong hệ sinh thái Spring phản ứng:

- **Spring WebFlux** cung cấp mô hình xây dựng ứng dụng web phản ứng. Reactor Netty thường được dùng làm runtime HTTP mặc định trong nhiều cấu hình WebFlux, nhưng WebFlux cũng có thể tích hợp các server/client khác.
- **WebClient** cung cấp API HTTP client phản ứng của Spring. Khi dùng connector Reactor Netty, WebClient tận dụng HTTP client và cơ chế I/O của Reactor Netty.
- **Project Reactor** cung cấp các toán tử và kiểu dữ liệu `Mono`/`Flux`, cho phép kết hợp lời gọi mạng với xử lý dữ liệu, cache, timeout và các nguồn bất đồng bộ khác.

Cần phân biệt các lớp trách nhiệm: WebFlux là mô hình web của Spring; Reactor Core là thư viện phản ứng; Reactor Netty là tầng mạng dựa trên Netty. Dùng Reactor Netty không bắt buộc phải xây ứng dụng bằng Spring, và dùng WebFlux cũng không đồng nghĩa mọi thành phần trong hệ thống đều phải dùng Reactor Netty.

## 9. Khi nào chọn Netty trực tiếp, khi nào chọn Reactor Netty?

| Tiêu chí | Netty trực tiếp | Reactor Netty |
| --- | --- | --- |
| Cách tổ chức mã | `ChannelHandler`, callback, `ChannelFuture` và pipeline. | `Mono`, `Flux`, toán tử và Reactive Streams. |
| Mức kiểm soát | Kiểm soát chi tiết pipeline, sự kiện, `ByteBuf` và vòng đời `Channel`. | Tập trung vào luồng dữ liệu và nghiệp vụ; vẫn dựa trên Netty ở tầng dưới. |
| Phối hợp nhiều thao tác bất đồng bộ | Tự tổ chức callback, trạng thái và xử lý lỗi. | Kết hợp các publisher bằng toán tử, với hợp đồng lỗi và hủy thống nhất. |
| Điều tiết dữ liệu | Sử dụng cơ chế đọc/ghi và watermarks của Netty theo cách triển khai. | Kết hợp nhu cầu Reactive Streams với cơ chế I/O của Netty. |
| Phù hợp khi | Xây giao thức tùy biến, cần kiểm soát sâu hoặc tích hợp trực tiếp handler hiện có. | Xây HTTP/TCP client-server hoặc xử lý datagram UDP theo luồng phản ứng. |

Có thể chọn Reactor Netty khi nghiệp vụ chủ yếu là trao đổi HTTP/TCP, xử lý datagram UDP, cần ghép nhiều lời gọi bất đồng bộ, muốn truyền dữ liệu theo luồng và muốn tích hợp với Project Reactor hoặc Spring WebFlux. Chọn Netty trực tiếp khi giao thức đòi hỏi xử lý rất đặc thù ở mức byte, cần kiểm soát pipeline chi tiết hoặc đội ngũ muốn làm việc trực tiếp với các abstraction của Netty.

Hai lựa chọn không loại trừ nhau ở cấp kiến trúc. Một hệ thống có thể dùng Reactor Netty cho HTTP client/server thông thường và dùng Netty trực tiếp cho một transport hoặc giao thức tùy biến. Quyết định nên dựa trên mức kiểm soát cần thiết, kiểu API mà phần còn lại của ứng dụng đang sử dụng và khả năng vận hành của đội ngũ.

## 10. Các lỗi thiết kế thường gặp

1. **Cho rằng reactive đồng nghĩa với đa luồng.** `Mono` và `Flux` mô tả tín hiệu; chúng không tự tạo thread. Cần hiểu scheduler và luồng phát tín hiệu thực tế.
2. **Chặn EventLoop.** Một lệnh `block()` hoặc lời gọi đồng bộ kéo dài trong handler có thể làm chậm nhiều kết nối đang dùng chung EventLoop.
3. **Gom luồng dữ liệu lớn vào bộ nhớ.** `aggregate()` tiện cho payload nhỏ; với luồng lớn cần xử lý từng phần và đặt giới hạn kích thước.
4. **Dùng `flatMap` mà không kiểm soát mức đồng thời.** Nhiều thao tác song song có thể gây áp lực lên dịch vụ phụ thuộc hoặc làm tăng số công việc đang chờ. Cần chọn mức concurrency và chiến lược xử lý lỗi phù hợp.
5. **Thử lại thao tác có tác dụng phụ một cách mù quáng.** Retry có thể thực hiện nghiệp vụ nhiều lần nếu không có cơ chế idempotency.
6. **Quản lý `ByteBuf` sai.** Việc giữ hoặc giải phóng buffer không đúng vòng đời reference counting có thể gây rò rỉ hoặc lỗi bộ nhớ.
7. **Tạo subscription rời rạc bên trong từng bước nghiệp vụ.** Gọi `subscribe()` tùy tiện làm tách chuỗi xử lý, khiến tầng gọi khó điều khiển lỗi, hủy và vòng đời. Thông thường nên trả publisher để tầng sở hữu luồng quyết định nơi subscribe.

## 11. Cách ghi nhớ mô hình

Netty cung cấp khả năng I/O bất đồng bộ hướng sự kiện. Reactor Core cung cấp mô hình Reactive Streams với `Mono`, `Flux`, tín hiệu lỗi, hủy và backpressure. Reactor Netty kết hợp hai phần đó để ứng dụng có thể mô tả hoạt động mạng như những luồng dữ liệu bất đồng bộ có thể kết hợp.

Khi thiết kế một ứng dụng dựa trên Reactor Netty, cần trả lời ba câu hỏi: dữ liệu có dạng một kết quả hay một luồng (`Mono` hay `Flux`); nhu cầu tiêu thụ và giới hạn bộ nhớ được kiểm soát ra sao; và phần xử lý nào có thể chạy trên EventLoop, phần nào cần chuyển sang scheduler khác. Trả lời rõ ba câu hỏi này giúp tận dụng mô hình phản ứng mà vẫn tôn trọng các nguyên tắc vận hành của Netty.

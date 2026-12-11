# Backpressure khi đọc response và giới hạn bảo vệ phía máy chủ

## 1. Bài toán: nhận dữ liệu nhanh hơn khả năng xử lý

Giả sử ứng dụng Java gọi `GET /events` từ một dịch vụ đối tác. Server trả dữ liệu NDJSON liên tục với tốc độ **8.000 sự kiện/giây**, nhưng hệ thống ghi dữ liệu của client chỉ xử lý được **1.000 sự kiện/giây**. Nếu client vẫn tiếp tục nhận và tích lũy các sự kiện mà không kiểm soát, mỗi giây có thêm khoảng 7.000 sự kiện tồn đọng. Sau một phút, hàng đợi có thể lên tới 420.000 sự kiện; nếu mỗi sự kiện cùng metadata chiếm 1 KiB, lượng dữ liệu giữ trong bộ nhớ đã ở quy mô hàng trăm MiB, chưa kể overhead của object và buffers.

Một tình huống ngược chiều cũng nguy hiểm: 500 request phía người dùng đồng thời khiến ứng dụng mở 500 HTTP calls tới một upstream chỉ chịu được 30 calls concurrent. Khi upstream chậm, số connection đang bận và thời gian chờ tăng; retries có thể làm tải càng lớn.

Hai vấn đề cần xử lý **đồng thời nhưng khác cơ chế**:

- **Backpressure lúc đọc response**: điều chỉnh tốc độ phát/tiêu thụ dữ liệu trong một luồng hoặc pipeline, hạn chế dữ liệu đệm, quyết định khi nào cần hủy.
- **Giới hạn bảo vệ máy chủ (upstream/server protection)**: giới hạn **bao nhiêu HTTP operations/attempts đồng thời hoặc mỗi giây** được gửi đến dịch vụ phụ thuộc, không để một khách hàng gây quá tải cho upstream.

Bài nằm trong chương **Đồng thời và tải** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module hướng tới thiết kế HTTP client đáng tin cậy: URI, headers, HTTP methods và responses, xác thực, timeout, retry, connection pooling, quan sát và kiểm thử các tình huống mạng bất thường. Nội dung bài tập trung vào response streaming và năng lực upstream, đồng thời kết nối các kiến thức đó với bảo vệ tài nguyên ở chính ứng dụng client.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích `Subscription.request(n)`, demand, buffering, cancellation và sự khác nhau giữa Reactive Streams demand với TCP/HTTP/2 flow control.
2. Chọn `bodyToFlux` hay `bodyToMono` đúng kiểu response; tránh `collectList()` không giới hạn.
3. Cấu hình pipeline Spring WebClient/Reactor xử lý chậm bằng bounded concurrency và prefetch có chủ đích.
4. Quản lý vòng đời `DataBuffer` và response body khi stream file, gặp lỗi hoặc hủy subscription.
5. Áp dụng bulkhead, rate limiter, connection pool caps, deadline, retry budget để bảo vệ downstream server.
6. Phân biệt giới hạn **per-process**, **per-host**, **per-route**, **per-upstream logical service** và **toàn cụm**.
7. Viết kiểm thử đo demand, số HTTP calls đồng thời, response buffering, 429/503, cancellation và resource cleanup.

**Phạm vi phiên bản:** Java 17, Spring Framework 6.x/Boot 3.x, Project Reactor 3.x, Reactor Netty 1.x và Resilience4j 2.x. Những ví dụ dùng `Mono`/`Flux`, chủ yếu giả định `WebClient` dùng Reactor Netty; phải kiểm tra adapter HTTP và phiên bản dependency thực tế trước production.

## 2. Bốn cơ chế dễ bị gọi chung là “backpressure”

| Cơ chế | Bảo vệ đơn vị gì? | Phương tiện phổ biến | Không tự bảo đảm |
|---|---|---|---|
| **Reactive Streams demand** | Số phần tử mà một Subscriber sẵn sàng nhận từ Publisher | `Subscription.request(n)` và operators Reactor | Server từ xa chỉ gửi n HTTP records |
| **TCP flow control** | Dòng byte giữa hai TCP endpoints | Receive window, send buffer, congestion behavior | Không mất memory ở mọi lớp application/codec |
| **HTTP/2 stream/connection flow control** | Số octets DATA frames được nhận theo stream và connection | `WINDOW_UPDATE` / flow-control windows | Số logical requests và nghiệp vụ đồng thời |
| **Admission/rate control** | Số call được nhận/gửi, concurrency hoặc request rate | Semaphore bulkhead, RateLimiter, gateway limits | Dừng tự động bytes đã in-flight trong một response |

**Backpressure** theo nghĩa Reactive Streams là quy tắc giữa các **đối tượng Publisher và Subscriber**: downstream biểu đạt demand và Publisher không được emit vượt số đã yêu cầu. Cơ chế này không tương đương với HTTP status 429, server queue limit hay một protocol command `GET n records`.

**Flow control** ở transport điều tiết bytes in-flight; còn **overload protection** quyết định có nhận thêm request hay không. Một hệ thống tin cậy cần phối hợp các tầng, không hy vọng một operator Reactor giải quyết tất cả.

### 2.1. Những điều backpressure không thể làm

- Không bắt một server bất kỳ thay đổi cách đọc database chỉ vì client gọi `request(1)`.
- Không bảo đảm server không xây sẵn toàn bộ JSON trong memory của nó.
- Không thay thế việc giới hạn số HTTP requests đang chạy.
- Không ép API HTTP/1.1 gửi chậm theo từng object trong JSON array.
- Không sửa được endpoint upload/download dùng blocking codec hoặc unbounded buffer.
- Không tạo ra quota toàn cluster khi mỗi instance có limiter riêng.

## 3. Đường đi của một streaming response

```mermaid
flowchart LR
    A["Upstream server producer"] --> B["HTTP serialization / network write"]
    B --> C["TCP / HTTP/2 flow control"]
    C --> D["Client HTTP transport"]
    D --> E["DataBuffer / decoder"]
    E --> F["Flux events"]
    F --> G["Async processing"]
    G --> H["DB / queue / file"]
    I["Admission / rate limit"] -. "Trước mỗi HTTP attempt" .-> D
    J["Demand: request(n)"] -. "Lan ngược lên Reactive pipeline" .-> F
    K["Timeout + cancellation"] -. "Dừng khi caller không cần" .-> D
```

Có thể có **buffer ở nhiều vị trí**: server response encoder, kernel send buffer, TLS, TCP receive buffer, Reactor Netty channel, pooled `ByteBuf`, decoder, `publishOn` queue, `flatMap` inner queue và downstream database pipeline.

Ngay cả nếu `Flux` tuân thủ demand, hệ thống vẫn có một số bytes đã in-flight hoặc đã được buffer ở tầng mạng. Vì vậy không tuyên bố “`request(1)` nghĩa là trong máy chỉ có tối đa một sự kiện nằm trong memory”. Cần thiết kế **toàn bộ ngân sách đệm**.

### 3.1. Khi client chậm hơn producer

Nếu server không dừng sản xuất khi network write bị chậm, dữ liệu có thể chất đống **ở phía server**. Backpressure trên client được truyền hữu hiệu qua transport chỉ khi server và các nguồn dữ liệu **thực sự phản ứng với áp lực**. Một service viết toàn bộ file ra memory rồi mới ghi socket vẫn có thể OOM trước khi TCP flow control kìm hãm.

Vì thế cụm từ “giới hạn bảo vệ phía máy chủ” bao gồm cả hành động của client **không gửi quá nhiều requests**, lẫn yêu cầu upstream có **bounded queues**, giới hạn work và khả năng từ chối quá tải.

## 4. Reactive Streams: request(n), demand và cancellation

Một `Publisher<T>` thường bắt đầu công việc khi có subscription. `Subscriber` gọi `Subscription.request(n)` để đề nghị tối đa n phần tử mới. Nếu `n <= 0`, đó là vi phạm Reactive Streams protocol và cần xử lý lỗi; không dùng `request(0)` để “tạm dừng mãi” sau khi đã subscribe.

Ví dụ minh họa:

```java
Flux<Integer> source = Flux.range(1, 5)
    .doOnRequest(n ->
        System.out.println("Upstream demand: " + n));

source.subscribe(new BaseSubscriber<Integer>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(1);
    }

    @Override
    protected void hookOnNext(Integer value) {
        System.out.println("Received: " + value);
        request(1);
    }
});
```

`BaseSubscriber` có trong Reactor Core, còn `Subscription` là `org.reactivestreams.Subscription`. Mã này thể hiện demand từng phần tử, **không phải thử nghiệm flow control TCP**.

Một dạng subscribe bằng lambda như:

```java
source.subscribe(value -> process(value));
```

thường yêu cầu demand **không giới hạn** qua `Long.MAX_VALUE` (tùy overload), không thể dùng để chứng minh backpressure có kiểm soát chỉ vì `process` làm chậm. Việc callback xử lý chậm trên event-loop còn nguy hiểm cho các connections khác.

### 4.1. Completion, error và cancel là ba kết cục khác nhau

- `onComplete`: publisher hoàn tất bình thường.
- `onError`: xử lý thất bại; downstream nhận exception.
- `cancel()`: downstream không cần thêm dữ liệu. Cancellation có thể dẫn tới đóng/reset stream/connection, nhưng không rollback work đã xảy ra ở server.

Mọi kết cục phải đi qua **resource cleanup**: body buffers, file handles, subscription, bulkhead permits và các temporary files.

## 5. Demand ở Reactor không phải giới hạn tốc độ byte/giây

Đơn vị của `request(1)` là **một phần tử T**, không phải một byte, một HTTP frame hay một request/giây.

Ví dụ:

- `Flux<BookEvent>`: demand n có thể là n events đã decode.
- `Flux<DataBuffer>`: demand n là n buffers; buffer có thể chứa lượng bytes khác nhau.
- `Flux<List<BookEvent>>`: demand n có thể là n lists, mỗi list có hàng nghìn events.
- `Flux<ByteBuffer>` hoặc `Flow.Publisher<List<ByteBuffer>>` (JDK) có contract demand ở đơn vị tương ứng.

Nếu một event có payload 1 KiB và một event khác 10 MiB, “tối đa 16 events đang chờ” **không đồng nghĩa** tổng memory tối đa 16 KiB.

### 5.1. limitRate chia demand thành batches

```java
Flux<EventDto> events = webClient.get()
    .uri("/api/events")
    .accept(MediaType.APPLICATION_NDJSON)
    .retrieve()
    .bodyToFlux(EventDto.class)
    .limitRate(16);
```

`limitRate(16)` tái định hình upstream demand thành các batch nhỏ hơn thay vì để một consumer downstream yêu cầu rất lớn. Với overload dạng `limitRate(highTide, lowTide)`, có thể chỉnh cách refill request; `lowTide=0` thường cho các batch nghiêm ngặt hơn.

**Nó không phải “16 HTTP requests/giây” hay “16 KiB/s”**. Nó cũng không áp trần tổng số phần tử được phép đi qua trong cả stream. Đơn vị vẫn là số phần tử và semantics demand còn chịu ảnh hưởng của các operators khác.

### 5.2. take(n) không tương đương limitRate(n)

```java
Flux<EventDto> first100 = events.take(100);
```

`take(100)` kết thúc stream sau 100 events rồi cancel upstream. Điều này có thể **cắt một stream giữa chừng**; phù hợp khi business thật sự chỉ cần 100 events, nhưng sai nếu phải tải đủ một bản báo cáo.

`limitRate(100)` vẫn có thể đọc **toàn bộ stream**, chỉ chia demand. Hai chính sách khác nhau về dữ liệu, không chỉ về hiệu năng.

## 6. Operators có thể làm demand thay đổi

Các operators trong Reactor thường có **prefetch** hoặc nội bộ buffering:

| Operator | Mục đích | Điều cần kiểm soát |
|---|---|---|
| `map` | Biến đổi đồng bộ nhanh | Không gọi DB/file blocking trên event-loop |
| `flatMap(mapper, concurrency, prefetch)` | Xử lý inner publishers đồng thời | Concurrency, prefetch, lỗi, thứ tự |
| `concatMap` | Tuần tự hóa inner publishers | Throughput giảm nếu một bước chậm |
| `publishOn(scheduler, prefetch)` | Chuyển scheduler downstream | Queue/prefetch, tránh memory phình |
| `buffer(n)` | Gom n phần tử thành một list | Demand biến thành demand về số lists |
| `window(n)` | Chia thành nhóm publishers | Số window và cách consume |
| `limitRate` | Chia upstream demand | Không phải rate limiter theo thời gian |
| `onBackpressureBuffer` | Đệm khi nguồn không theo kịp downstream | Bounded capacity và overflow policy |
| `onBackpressureDrop` | Bỏ phần tử khi downstream chậm | Chỉ khi contract cho phép mất dữ liệu |
| `onBackpressureLatest` | Chỉ giữ giá trị gần nhất | Không phù hợp giao dịch/chuỗi sự kiện phải đủ |
| `collectList` | Gom mọi phần tử đến complete | Dễ OOM với stream lớn/vô hạn |

Một số operators có giá trị `prefetch` mặc định có thể thay đổi theo Reactor version. Không giả định “Flux chỉ giữ đúng n event vì tôi đã viết `flatMap(..., 8)`”. Các hàng đợi khác vẫn có thể tồn tại trong network/decoder.

### 6.1. Không dùng unbounded buffer làm giải pháp mặc định

```java
Flux<EventDto> risky = events.onBackpressureBuffer();
```

Nếu producer nhanh hơn consumer trong thời gian dài, buffer không giới hạn có thể gây OOM. Kể cả buffer bounded, khi tràn bạn cần **quyết định**: fail, drop, giữ giá trị mới nhất hay pause nguồn. Với dữ liệu tài chính, transaction hoặc audit events, **âm thầm drop là vi phạm tính đúng đắn**.

Một ý tưởng có kiểm soát:

```java
Flux<EventDto> bounded = events
    .onBackpressureBuffer(
        128,
        dropped -> metrics.increment("event_buffer_overflow")
    );
```

Ví dụ này dùng overload bounded, overflow sẽ gây lỗi theo behavior của API/phiên bản; callback không được hiểu là “tự động cứu toàn bộ stream”. Nếu event source đã demand-aware thì ưu tiên bảo toàn backpressure tự nhiên, không thêm buffer chỉ vì muốn “mượt hơn”.

## 7. WebClient: chọn bodyToFlux cho stream, bodyToMono cho một object

### 7.1. GET JSON hữu hạn

```java
Mono<BookDto> book = catalogWebClient.get()
    .uri("/api/books/{id}", id)
    .retrieve()
    .bodyToMono(BookDto.class);
```

Phù hợp cho một JSON object có kích thước hợp lý. `Mono` emit tối đa một `BookDto` **không có nghĩa** toàn response body không được buffer; JSON decoder có thể cần gom các bytes của object trước khi parse.

### 7.2. NDJSON hoặc SSE có nhiều events

```java
Flux<BookEvent> stream = catalogWebClient.get()
    .uri("/api/events")
    .accept(MediaType.APPLICATION_NDJSON)
    .retrieve()
    .bodyToFlux(BookEvent.class);
```

Khi response thật là `application/x-ndjson`, decoder tương thích có thể emit từng record. Với `text/event-stream`, cần chọn model/decoder SSE phù hợp; không gán mọi streaming response vào cùng media type.

**Một HTTP response JSON array** không mặc định có cùng streaming behavior với NDJSON. Tùy codec và kiểu dữ liệu, JSON array có thể được giải mã từng phần tử hoặc cần buffer; phải test kích thước/behavior với Spring version thực. Không suy từ chữ `bodyToFlux` rằng toàn bộ codec không bao giờ lưu dữ liệu.

### 7.3. Tránh gom vô hạn

```java
// Không phù hợp với stream vô hạn hoặc JSON lines rất lớn:
Mono<List<BookEvent>> all = stream.collectList();
```

`collectList()` không đặt trần số items. Với API phân trang, ưu tiên pagination; với stream dài, xử lý từng bản ghi bằng pipeline có concurrency hữu hạn và storage backpressure. Nếu thật sự cần toàn danh sách, xác định maximum item count/body size trong contract.

## 8. Giới hạn decoder buffer và kích thước record

Spring WebFlux có giới hạn mặc định cho một số codec buffer (thường **256 KiB** trên Spring Framework 6.x) để tránh allocation không giới hạn; khi vượt có thể gặp `DataBufferLimitException`. Với streaming delimited records, giới hạn có thể áp **theo một record được buffer**, chứ không phải tổng bytes của toàn bộ stream.

Ví dụ cấu hình:

```java
@Bean
WebClient reportsWebClient(WebClient.Builder builder) {
    return builder
        .baseUrl("https://reports.example")
        .codecs(codecs ->
            codecs.defaultCodecs()
                .maxInMemorySize(512 * 1024))
        .build();
}
```

**Không** tăng lên hàng trăm MB chỉ để loại bỏ `DataBufferLimitException`. Trước hết cần hỏi API có đang trả một JSON object quá lớn, server không phân trang, một dòng NDJSON không có delimiter, hoặc Content-Type sai hay không.

Ngoài codec limit, cần giới hạn:

- **Tổng bytes** của download/upload khi hợp đồng có kích thước tối đa.
- **Số records** được phép xử lý trong một logical operation.
- **Kích thước record lớn nhất**, nhất là khi dữ liệu từ upstream không đáng tin hoàn toàn.
- **Độ sâu/cấu trúc JSON**, nếu parser hỗ trợ giới hạn.
- **Thời gian xử lý/deadline**, ngay cả khi bytes đến đều đặn.

Với dữ liệu cần lưu lượng lớn, ưu tiên định dạng framing rõ và có thể streaming; một JSON object 500 MB gửi một lần thường không phù hợp pipeline memory-constrained.

## 9. Xử lý event với concurrency có trần

Giả sử ghi từng `BookEvent` vào một storage API trả về `Mono<Void>` và **không block**.

```java
Mono<Void> consume = catalogWebClient.get()
    .uri("/api/events")
    .accept(MediaType.APPLICATION_NDJSON)
    .retrieve()
    .bodyToFlux(BookEvent.class)
    .flatMap(
        event -> eventRepository.storeAsync(event),
        8,  // Tối đa 8 inner publishers đang hoạt động
        16  // Prefetch cho mỗi inner publisher theo Reactor API
    )
    .then();
```

`eventRepository.storeAsync` là method giả định do ứng dụng định nghĩa. `flatMap` trả `Flux` với kết quả các inner publishers; nếu `storeAsync` trả `Mono<Void>`, `then()` hoàn tất khi tất cả jobs hoàn tất.

**Giới hạn 8 inner publishers không đồng nghĩa** tối đa tám network buffers hay tám request upstream toàn app. Muốn giới hạn **số HTTP calls đến server** cần bulkhead ở nơi bắt đầu request (phần sau). `flatMap` còn có prefetch và queues nội bộ: đo memory khi event source nhanh hơn storage.

### 9.1. Nếu yêu cầu đúng thứ tự

```java
Mono<Void> sequential = catalogWebClient.get()
    .uri("/api/events")
    .accept(MediaType.APPLICATION_NDJSON)
    .retrieve()
    .bodyToFlux(BookEvent.class)
    .concatMap(eventRepository::storeAsync)
    .then();
```

`concatMap` bảo toàn thứ tự xử lý các inner publishers khi publisher trả thành công, nhưng một record chậm có thể kéo dài toàn stream. Nếu server cũng cần ordering, xác định sequence/cursor và tính idempotent ở storage; không chỉ trông chờ network arrival order.

### 9.2. Đừng làm I/O blocking trên event-loop

Sai:

```java
Flux<BookEvent> bad = stream.map(event -> {
    legacyJdbcRepository.saveBlocking(event);
    return event;
});
```

Nếu downstream chạy trên event-loop, lệnh JDBC blocking giữ I/O thread và làm chậm nhiều connections khác. Khi không có API async, đưa blocking call sang scheduler phù hợp:

```java
Flux<BookEvent> boundedBlocking = stream.flatMap(event ->
    Mono.fromCallable(() -> {
        legacyJdbcRepository.saveBlocking(event);
        return event;
    }).subscribeOn(Schedulers.boundedElastic()),
    8
);
```

`boundedElastic()` có giới hạn threads/queue; không phải nguồn lực vô hạn. `flatMap(...,8)` kiểm soát số inner operations đang hoạt động trong pipeline, nhưng phải xem thêm giới hạn database connections và các request khác dùng chung scheduler.

## 10. DataBuffer là tài nguyên có lifecycle, không phải byte[] thông thường

Khi WebClient đọc binary body:

```java
Flux<DataBuffer> raw = fileWebClient.get()
    .uri("/api/files/{id}", id)
    .retrieve()
    .bodyToFlux(DataBuffer.class);
```

`DataBuffer` có thể được backed bởi Netty pooled/ref-counted `ByteBuf`. Nếu application tự nhận buffer, lưu, chuyển hoặc bỏ nó, cần quản lý quyền sở hữu. Spring cung cấp `DataBufferUtils.release(...)`/`retain(...)` và các utility có contract rõ.

**Không** giữ một `DataBuffer` trong cache lâu dài hay phát lại cùng object sau khi nó đã bị release. Nếu cần snapshot, chuyển thành bytes thuộc ownership application có giới hạn, rồi release buffer đúng nơi.

### 10.1. Một ví dụ đọc từng DataBuffer an toàn

Giả sử chỉ muốn đếm bytes; không cần tạo buffer lớn:

```java
Mono<Long> countBytes = fileWebClient.get()
    .uri("/api/files/{id}", id)
    .retrieve()
    .bodyToFlux(DataBuffer.class)
    .map(buffer -> {
        try {
            return (long) buffer.readableByteCount();
        } finally {
            DataBufferUtils.release(buffer);
        }
    })
    .reduce(0L, Long::sum);
```

Ở đây `map` chỉ thực hiện thao tác nhanh và ứng dụng release buffer khi không còn dùng. Nếu có operators **discard/drop/cancel** buffer trước khi callback chạy, phải bổ sung xử lý discard theo ownership và operator:

```java
.doOnDiscard(DataBuffer.class, DataBufferUtils::release)
```

Không gắn `release` trùng ở hai tầng đang cùng sở hữu một buffer. Với các codecs trả `BookEvent`/DTO, Spring thường quản lý buffer decode; **không** tự release một `DataBuffer` mà tầng khác vẫn cần đọc.

### 10.2. Các overload DataBufferUtils.write có contract khác nhau

- `DataBufferUtils.write(Publisher<DataBuffer>, OutputStream/Channel)` trả `Flux<DataBuffer>` và **không tự đóng OutputStream/channel hoặc release buffers**; caller cần quản lý đúng.
- `DataBufferUtils.write(Publisher<DataBuffer>, Path, OpenOption...)` trả `Mono<Void>` và quản lý file theo API Path; cần kiểm tra chính xác lifecycle/buffer ownership theo Spring version.
- Cancellation cần đóng file handle và dọn file tạm, ngay cả khi network đã dừng.

Không sao chép đoạn code `DataBufferUtils.write(...).subscribe()` rồi kết luận file đã hoàn chỉnh: không quan sát complete/error thì không biết khi nào kiểm tra checksum, đổi tên file hoặc báo thành công.

## 11. Tải file lớn: stream ra file, không gom byte array

Ví dụ dùng Path overload của Spring:

```java
Path temp = Paths.get("/data/downloads/report.partial");

Flux<DataBuffer> body = fileWebClient.get()
    .uri("/api/files/{id}", id)
    .retrieve()
    .bodyToFlux(DataBuffer.class);

Mono<Void> download = DataBufferUtils.write(
    body, temp,
    StandardOpenOption.CREATE,
    StandardOpenOption.TRUNCATE_EXISTING,
    StandardOpenOption.WRITE
);
```

`download` là publisher **chưa chạy** nếu không được subscribe; trong Spring WebFlux hãy return/combine publisher ở tầng quản lý request. Ghi file có thể tạo thêm I/O operation/scheduler và cần đo hiệu năng.

Production còn phải:

1. Giới hạn tổng số bytes/response và số download concurrent.
2. Kiểm tra HTTP status/Content-Type và expected size.
3. Ghi file tạm, verify EOF và checksum nếu contract có.
4. Chỉ publish/rename file khi `download` complete thành công.
5. Dọn partial file khi error/cancel.
6. Kiểm tra DataBuffer release nếu tự can thiệp vào pipeline hoặc đổi overload `write`.

**Không** truyền `DataBuffer` raw đến một queue không bounded; dữ liệu pooled có thể leak và memory không được giải phóng.

## 12. exchangeToFlux, status lỗi và body cleanup

Dùng `exchangeToFlux` khi cách đọc response phụ thuộc HTTP status:

```java
Flux<BookEvent> events = catalogWebClient.get()
    .uri("/api/events")
    .exchangeToFlux(response -> {
        if (response.statusCode().is2xxSuccessful()) {
            return response.bodyToFlux(BookEvent.class);
        }
        return response.createError().flux();
    });
```

Theo Spring Framework, sau khi `Flux` do callback trả về hoàn tất, phần body chưa được tiêu thụ sẽ được kiểm tra và release để tránh leak. **Không trả `ClientResponse` ra ngoài callback rồi cố đọc body sau**; phải decode trong callback. Nếu custom handler tự nhận `DataBuffer`, vẫn cần quản lý ownership/cancellation đúng cách.

Các status:

- 4xx như 400/422: không retry chỉ vì body decode thất bại.
- 401/403: không bỏ qua auth để tiếp tục stream.
- 429: cân nhắc `Retry-After` và quota.
- 503: có thể retry với backoff **nếu** operation/stream có cursor và replay semantics phù hợp.
- 200 nhưng response body sai schema hoặc bị cắt: coi là lỗi dữ liệu, không âm thầm drop record rồi trả success.

Một response đã nhận headers 200 nhưng stream còn kéo dài không được tính là **hoàn tất thành công** chỉ dựa vào status. Connection/HTTP2 stream vẫn đang có lifecycle mở.

## 13. Cancellation: đóng stream khi downstream không còn nhu cầu

Nếu caller không còn cần response (người dùng đóng trang, gateway timeout, client bị shutdown), phải hủy subscription hoặc đóng response theo đúng API. Nếu không, socket, HTTP/2 stream và các buffers có thể tiếp tục bị giữ trong khi dữ liệu không còn giá trị.

Ví dụ quan sát:

```java
Flux<BookEvent> events = catalogWebClient.get()
    .uri("/api/events")
    .retrieve()
    .bodyToFlux(BookEvent.class)
    .doFinally(signalType ->
        metrics.recordStreamClosed(signalType.name()));
```

`doFinally` có thể nhận `ON_COMPLETE`, `ON_ERROR` hoặc `CANCEL`. Nó phù hợp để ghi nhận vòng đời stream; không dùng để khẳng định upstream đã rollback hoặc không ghi sự kiện nữa.

### 13.1. Không truyền subscription sống ra ngoài không có owner

Không khuyến khích:

```java
public void startStreaming() {
    webClient.get()
        .uri("/api/events")
        .retrieve()
        .bodyToFlux(BookEvent.class)
        .subscribe(this::onEvent);

    // Không giữ Disposable, không gắn lifecycle/cleanup.
}
```

Đoạn code trên tạo subscription tách khỏi lifecycle request; có thể tiếp tục chạy sau khi người dùng rời phiên hoặc application context dừng. Với WebFlux controller, ưu tiên **trả publisher cho framework** thay vì tự `subscribe()`, để cancellation từ HTTP response phía caller có cơ hội lan xuống outbound call.

Nếu một background worker chủ ý subscribe, giữ `Disposable` hoặc quản lý qua `Lifecycle`/service shutdown, giới hạn số worker/streams và cancel khi cần.

### 13.2. Cancel không thay thế graceful drain

Khi deploy/shutdown:

1. Ngừng nhận stream/download mới.
2. Cho những operation hữu hạn còn đủ deadline cơ hội hoàn tất.
3. Cancel những streams dài hạn theo service policy.
4. Kiểm tra cleanup DataBuffer, file, connection và bulkhead permits.
5. Đóng resources do Spring ApplicationContext sở hữu.

Một cancellation có thể reset HTTP/2 stream hoặc đóng HTTP/1.1 connection; **không** buộc server đã hủy việc xử lý nghiệp vụ hoặc chắc chắn tái sử dụng socket được.

## 14. Blocking HTTP clients: backpressure có hình thức khác

`RestClient`, `RestTemplate`, Apache HttpClient classic, OkHttp `Call.execute()` và JDK `HttpClient.send()` là những cách gọi thường gắn với **blocking response reads**. Nếu chỉ đọc body theo từng block nhỏ khi storage sẵn sàng, TCP flow control có thể làm sender chậm lại khi receive buffers đầy. Nhưng không có Reactive Streams `Subscription.request(n)` tự động trên `InputStream`.

Ví dụ với JDK HttpClient:

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://files.example/api/export"))
    .timeout(Duration.ofSeconds(30))
    .GET()
    .build();

HttpResponse<InputStream> response = httpClient.send(
    request, HttpResponse.BodyHandlers.ofInputStream());

if (response.statusCode() != 200) {
    try (InputStream ignored = response.body()) {
        throw new IOException(
            "Unexpected status " + response.statusCode());
    }
}

try (InputStream in = response.body();
     OutputStream out = Files.newOutputStream(tempPath)) {
    byte[] block = new byte[64 * 1024];
    int size;
    while ((size = in.read(block)) != -1) {
        out.write(block, 0, size);
    }
}
```

Đoạn code lược bỏ imports/timeout stage và cleanup partial file. Từng call có thể giữ **một thread đang block** trong lúc đọc hoặc ghi; nếu 500 calls cùng chạy, bạn vẫn có nguy cơ cạn threads/file descriptors. Cần giới hạn concurrency bằng executor/bulkhead và read/overall timeout phù hợp.

### 14.1. So sánh JDK BodyHandlers

| BodyHandler | Đặc điểm | Rủi ro khi tải cao |
|---|---|---|
| `ofString()` | Gom body thành String | Heap tăng theo số response và kích thước |
| `ofByteArray()` | Gom bytes | OOM với file lớn |
| `ofInputStream()` | Cho caller đọc stream sau khi nhận response metadata | Cần đóng stream; mỗi reader blocking có chi phí |
| `ofFile(path)` | Ghi dữ liệu response ra file | Disk budget, quyền file, cleanup khi lỗi |
| `ofPublisher()` | Trả Java `Flow.Publisher<List<ByteBuffer>>` | Phải quản lý subscription/demand/cancel và ByteBuffer contract |

`Flow.Publisher` là abstraction reactive của Java nhưng **không** có nghĩa body được server “đếm” theo số Java objects. Nếu chọn `ofPublisher()` cần consumer tuân thủ `Flow.Subscription` và kiểm chứng cleanup; không chuyển đổi naive thành unbounded `List<ByteBuffer>` rồi lại gây memory pressure.

### 14.2. RestClient.exchange() với streaming

`RestClient` có `exchange((request,response) -> ...)` để đọc raw body trong callback. Khi callback thoát, Spring có thể đóng response; không được trả `InputStream` ra ngoài mà chưa quản lý ownership. Khi dùng `exchange()`, status handlers của `retrieve()` **không tự chạy**, nên phải kiểm tra HTTP status trong callback.

Dùng pool quản lý bởi Spring bean; không tạo một client/connection manager mới cho mỗi record hoặc từng chunk.

## 15. Backpressure một response không giới hạn số requests đồng thời

Đây là ranh giới quan trọng nhất của bài.

Giả sử mỗi HTTP response streaming có một pipeline tuyệt vời: bounded `flatMap`, decoder buffer nhỏ, consumer xử lý chậm sẽ không tích lũy vô hạn. Nhưng nếu có **1.000 callers** đồng thời khởi tạo **1.000 WebClient requests**, upstream vẫn phải xử lý 1.000 HTTP exchanges/sessions.

Để bảo vệ phía server, cần admission cap **trước khi phát HTTP call**, không phải chỉ `limitRate(16)` **sau khi** response đã bắt đầu.

```mermaid
flowchart TD
    A["Incoming logical operations"] --> B{"Admission / bulkhead"}
    B -->|Full| C["Fast fail / bounded wait / queue"]
    B -->|Accepted| D{"Rate limiter / quota"}
    D -->|Not permitted| E["429 / retry-after policy"]
    D -->|Permitted| F["HTTP client: pool acquire + send"]
    F --> G["Upstream server"]
    G --> H["Streaming response"]
    H --> I["Bounded decode + processing demand"]
    I --> J["Storage / caller"]
    K["Deadline + cancellation"] -. "Áp cho mọi pha" .-> F
```

Một **bulkhead theo logical upstream** giới hạn số calls đang hoạt động, có thể gồm cả thời gian đọc response body. Một **rate limiter** giới hạn requests/giây. Một **connection pool cap** giới hạn sockets/connection resources theo phạm vi của HTTP backend. Ba hạn mức không hoán đổi cho nhau.

## 16. Một bulkhead đơn giản cho WebClient

Với một singleton service, dùng `Semaphore.tryAcquire()` không blocking ở thời điểm subscription:

```java
@Service
public class PartnerGateway {
    private final WebClient webClient;
    private final Semaphore permits = new Semaphore(12, true);

    public PartnerGateway(
            @Qualifier("partnerWebClient") WebClient webClient) {
        this.webClient = webClient;
    }

    public Mono<PartnerDto> fetch(String id) {
        return Mono.defer(() -> {
            if (!permits.tryAcquire()) {
                return Mono.error(
                    new UpstreamBusyException("partner"));
            }

            return webClient.get()
                .uri("/api/partners/{id}", id)
                .retrieve()
                .bodyToMono(PartnerDto.class)
                .doFinally(signal -> permits.release());
        });
    }
}
```

`PartnerDto` và `UpstreamBusyException` là kiểu do ứng dụng định nghĩa. `tryAcquire()` từ chối ngay khi đầy, **không** block event-loop. `doFinally` release permit khi publisher kết thúc hoặc bị cancel.

**Giới hạn cần nắm:**

- `12` là tối đa **12 subscriptions đã acquire permit** đồng thời trong instance của gateway, không phải 12 TCP connections hoặc 12 requests/s.
- Nếu client chỉ nhận headers nhưng response body chưa được đọc xong, `bodyToMono` còn đang chờ; permit được giữ đến terminal signal.
- Nếu 10 replicas cùng cấu hình 12, tổng lý thuyết có thể đến 120 calls concurrent.
- Mọi code path gọi partner phải đi qua cùng gateway/limiter; bypass làm mất ý nghĩa cap.
- Production cần đặt policy ở bean/global registry rõ và kiểm tra cleanup khi lỗi xảy ra trong việc dựng pipeline.

Nếu ứng dụng đã dùng Resilience4j, có thể dùng `BulkheadOperator` của `resilience4j-reactor` cùng singleton `Bulkhead`; cần kiểm tra loại bulkhead, integration và lifecycle của permission trước khi thay thế pattern này.

### 16.1. Admission trước connection pool

Nếu pool chỉ cho 10 HTTP/1.1 connections nhưng có 10.000 requests vào, phần lớn có thể chờ acquire hoặc chiếm hàng đợi ở những tầng khác. Một bulkhead cap=10 có thể từ chối ngay tại service boundary, hạn chế request pending, memory/threads và áp lực retries.

**Không chỉ tăng maxConnections** để giải quyết pending khi upstream đã bão hòa: điều đó có thể khiến server chậm hơn, tăng 503, làm p99 xấu đi.

## 17. flatMap(concurrency) giới hạn khác với global bulkhead

Ví dụ một job nhận danh sách IDs rồi gọi upstream:

```java
Flux<PartnerDto> details = Flux.fromIterable(ids)
    .flatMap(
        id -> partnerWebClient.get()
            .uri("/api/partners/{id}", id)
            .retrieve()
            .bodyToMono(PartnerDto.class),
        6
    );
```

Trong **một subscription** vào `details`, operator `flatMap(..., 6)` giới hạn số inner publishers được subscribe đồng thời. Nó phù hợp batch job và thường là một tầng bảo vệ hữu ích.

Nhưng nếu **100 web requests** đồng thời mỗi request tạo pipeline trên, tổng có thể có **600 HTTP calls** đang hoạt động. Cần thêm global/per-upstream bulkhead shared bean nếu upstream chỉ chịu 20 calls concurrent.

Một lỗi khác là dùng:

```java
Flux.fromIterable(ids)
    .flatMap(id -> partnerWebClient.get()
        .uri("/api/partners/{id}", id)
        .retrieve()
        .bodyToMono(PartnerDto.class));
```

mà không xét mức concurrency/prefetch mặc định. Với vài chục nghìn IDs và nhiều users, số pending tasks và mạng có thể tăng không kiểm soát. Luôn quyết định concurrency theo capacity và đặt deadline cho toàn batch.

## 18. Rate limiter: quota requests/giây khác semaphore

Nếu partner chỉ cho 60 HTTP requests/giây, semaphore 12 slots không đủ: 12 requests hoàn tất trong 100 ms có thể tạo khoảng 120 requests/s khi liên tục có demand.

Với Resilience4j:

```java
RateLimiterConfig config = RateLimiterConfig.custom()
    .limitRefreshPeriod(Duration.ofSeconds(1))
    .limitForPeriod(60)
    .timeoutDuration(Duration.ZERO)
    .build();

RateLimiter partnerRateLimiter =
    RateLimiter.of("partner-outbound", config);
```

Đoạn code chỉ tạo limiter; cần áp ở **ranh giới từng HTTP attempt** bằng decorator/operator phù hợp. Nếu đặt limiter bên ngoài retry, một logical operation có thể được tính một permit nhưng phát nhiều attempts, vượt quota upstream.

### 18.1. Cần nhìn nhận 429/503 đúng ngữ nghĩa

| Kết quả | Thông điệp | Hành động client |
|---|---|---|
| **429 Too Many Requests** | Server/gateway đang áp rate/quota | Đọc `Retry-After` nếu có, backoff trong deadline, giảm tốc |
| **503 Service Unavailable** | Server không khả dụng/quá tải/bảo trì | Backoff/circuit breaker; không retry storm |
| **413 Content Too Large** | Body request vượt kích thước được cho phép | Giảm kích thước/chia chunk theo contract; không retry nguyên request |
| **408 Request Timeout** | Server chờ nhận request không đủ đúng hạn | Kiểm tra gửi body/upload và replayability |
| **Connection reset / timeout** | Có thể xảy ra trước hoặc sau server xử lý | Không suy status; phân loại pha, idempotency |

`Retry-After` có thể là số giây hoặc HTTP-date. Nếu thời gian chờ vượt remaining business deadline, dừng hoặc chuyển sang workflow xử lý sau thay vì giữ request thread vô hạn.

### 18.2. Retry phải chịu quota và budget

Mẫu thứ tự ý định:

```text
OverallDeadline(
  CircuitBreaker(
    Retry(
      RateLimiter(
        Bulkhead(
          HTTP call
        )
      )
    )
  )
)
```

Ở đây mỗi retry attempt dùng lại RateLimiter/Bulkhead trước khi gửi, tránh tăng tải mù. Khi breaker OPEN, không retry `CallNotPermittedException`. Khi Bulkhead từ chối, không retry ngay `BulkheadFullException`. Với POST có side effect, chỉ retry khi body repeatable, server hỗ trợ idempotency/reconciliation và chính sách thật cho phép.

## 19. Server-side protection: upstream cũng phải giới hạn tài nguyên

Mọi giới hạn từ client đều có **phạm vi**: một app, một pod hoặc một API key. Server cần tự bảo vệ vì còn những consumers khác, lỗi cấu hình và kẻ gọi không tuân thủ.

Một upstream có trách nhiệm:

1. **Giới hạn số requests đang xử lý** theo route/endpoint và tài nguyên.
2. **Giới hạn request rate** theo client credential, tenant, route hoặc SLA.
3. **Giới hạn queue/wait time** thay vì xếp hàng vô hạn.
4. **Giới hạn request body size** và từng multipart part.
5. **Giới hạn response representation size** khi API tạo report/snapshot; hỗ trợ pagination/streaming.
6. **Timeout và cancellation** cho công việc DB, network, file.
7. **Giới hạn số SSE/long-lived streams** và số HTTP/2 streams theo capacity.
8. **Trả tín hiệu quá tải chính xác**, như 429 hoặc 503 với `Retry-After` khi thích hợp.
9. **Hỗ trợ backpressure từ network write** hoặc dừng producer khi downstream không theo kịp.
10. **Metrics và health** phân biệt rejected, queued, active, timeouts và canceled.

**Không nên** cho server cứ đọc hàng triệu rows từ DB vào RAM trước rồi mới bắt đầu ghi response. Ngay cả client có request(n) rất nhỏ, server vẫn có thể cạn heap nếu tự sản xuất trước không giới hạn.

### 19.1. Server phải xử lý slow client

Một client nhận data rất chậm có thể giữ server resources lâu, dù không gửi nhiều requests/giây. Server cần:

- Thời hạn hoặc giới hạn lifetime của response stream (tùy endpoint).
- Bounded write queue, không tích lũy unlimited response buffers.
- Bảo vệ concurrency cho long-lived downloads.
- Heartbeat cho SSE; hủy producer khi remote client disconnect.
- Rate/progress policy cho slow reads nếu hợp đồng cho phép.
- Không block event-loop khi socket không writable.

Từ phía client, cũng phải tránh giữ những kết nối streaming không còn cần thiết; cancellation là một phần của quan hệ bảo vệ **cả hai phía**.

## 20. HTTP/1.1 so với HTTP/2: flow control không phải quota nghiệp vụ

### 20.1. HTTP/1.1

Một kết nối phổ biến xử lý một response active tại một thời điểm. Nếu client đọc chậm, receive buffer và TCP window có thể làm server `write` chậm theo thời gian. Tuy nhiên server có thể đã buffer rất nhiều bytes tại application layer.

Connection pool cap trong HTTP/1.1 có thể gián tiếp ảnh hưởng số requests concurrent, nhưng **không thay thế** logical bulkhead vì multiple pools, routes, streaming, redirects và retry layers khác nhau.

### 20.2. HTTP/2 multiplexing

HTTP/2 cho phép nhiều streams trên một connection. `WINDOW_UPDATE` và flow-control windows quản lý **DATA frames bytes** ở cấp stream và connection; không áp quota số HTTP requests/giây.

`SETTINGS_MAX_CONCURRENT_STREAMS` là hạn mức protocol về số concurrent streams mà peer công bố trong một connection, không phải giới hạn nghiệp vụ cho một khách hàng trên toàn server cluster. Một ứng dụng có 2 HTTP/2 connections vẫn có thể tạo rất nhiều concurrent logical requests.

**Quan trọng:** Reactive Streams demand không biến trực tiếp thành `WINDOW_UPDATE` theo công thức “n objects = n bytes”. HTTP transport, decoder và các buffer trung gian quyết định cách pressure truyền xuống protocol. Phải kiểm tra HTTP/2 behavior bằng integration test và metrics, không suy luận chỉ từ `request(1)`.

### 20.3. HTTP/2 flow control có thể ảnh hưởng các streams khác

Một consumer chậm có thể giữ memory/flow-control windows và tạo tương tác giữa streams trên cùng connection, tùy cấu hình transport. Kiểm tra:

- Stream-level latency/bytes và flow-control stalls.
- Connection-level memory và write queue.
- Per-route logical concurrency.
- Cancellation/reset đúng stream thay vì vô tình đóng mọi calls.
- Server `maxConcurrentStreams` và các giới hạn theo tenant/API key ở application/gateway.

## 21. Capacity planning: từ throughput đến concurrency và memory

Little's Law cho hệ thống ổn định:

\[
L = \lambda \times W
\]

- `L`: số công việc đang trong hệ thống trung bình.
- `\lambda`: throughput trung bình, tính operation/giây.
- `W`: thời gian trung bình mỗi operation tồn tại ở phạm vi đo.

Nếu upstream nhận 120 HTTP calls/giây, một call chiếm trung bình 0,25 giây, concurrency trung bình ≈ **30 calls**. Con số này **không trực tiếp là 30 TCP connections** nếu HTTP/2 multiplexing, và không đủ để chọn hard cap cho burst hoặc p99.

### 21.1. Tính tốc độ tăng của queue

Nếu một upstream producer phát 8.000 events/s trong khi consumer xử lý 1.000 events/s, backlog tăng xấp xỉ:

\[
8{,}000 - 1{,}000 = 7{,}000\ \text{events/s}
\]

Với queue cap 3.500 events, nếu không có backpressure thật, queue có thể đầy trong khoảng **0,5 giây**. Khi đầy phải có policy: dừng upstream, từ chối/khôi phục sau, disk spool có hạn, hoặc drop **chỉ khi contract cho phép**.

**Không** dùng một phép đo CPU thấp để kết luận hệ thống an toàn: queue có thể đang tăng và sẽ dẫn tới OOM sau vài phút.

### 21.2. Ước tính memory budget

Một mô hình sơ bộ:

\[
M_{\text{pending}} \approx N_{\text{streams}} \times
N_{\text{buffered items/stream}} \times
\text{average bytes/item}
\]

Nếu 200 streams, mỗi stream giữ 64 events và mỗi event sau parse chiếm 8 KiB:

\[
M \approx 200 \times 64 \times 8\ \mathrm{KiB}
= 100\ \mathrm{MiB}
\]

Đây mới là **memory của events ước tính**, chưa tính object headers, network/TLS buffers, DataBuffers, decoder state, FlatMap inner queues và GC. Event size có thể có heavy tail: chỉ dùng average size dễ đánh giá thấp peak.

**Giải pháp:** hạn chế số streams, prefetch, item size, queue count, total bytes và lường trước rare large items; theo dõi heap/direct memory và queue growth.

### 21.3. Chọn giới hạn theo tài nguyên thật

Không có một `maxConcurrentCalls=100` đúng cho mọi upstream. Cần đo:

- Maximum request rate mà server chịu được trước khi latency/error tăng mạnh.
- Max active requests theo endpoint loại ngắn vs streaming dài.
- TCP connection và HTTP/2 stream constraints.
- Số DB connections, CPU threads và storage throughput phía upstream.
- p50/p95/p99 của toàn operation và thời gian ở từng queue.
- Error 429/503, timeout, cancellation và retry attempts.
- Số replicas/autoscaling và quota toàn cụm.

Khi throughput không tăng nhưng p99 tăng theo concurrency, nên giảm admission/queue hoặc tối ưu server bottleneck, không tăng connections vô hạn.

## 22. Fairness: stream dài không được làm nghẽn request ngắn

Một hệ thống vừa phục vụ GET JSON nhanh vừa phục vụ download báo cáo 2 GB qua cùng upstream có thể gặp **noisy neighbor**:

- Mỗi download giữ network/body lifecycle trong nhiều phút.
- Tốc độ đọc chậm giữ connection/HTTP2 stream resources lâu.
- Nhiều file lớn chiếm bandwidth, queue và direct memory.
- Các GET nhỏ chờ lâu dù chỉ cần vài KB.

Một thiết kế có thể tách:

| Loại traffic | Chính sách |
|---|---|
| GET metadata ngắn | Concurrency cap tương đối cao, deadline ngắn |
| Batch API | Concurrency và rate riêng, pagination |
| Download file lớn | Cap stream thấp, byte size limit, streaming to file |
| SSE dài hạn | Cap số subscriptions, heartbeat/reconnect, cleanup |
| Payment POST | Quota nghiêm, idempotency, không retry mù |
| Health probe | Hạn mức nhỏ, không gây overload chính upstream |

Tách connection pool hoặc WebClient configuration **có thể** hữu ích, nhưng không tự tách total server capacity. Dùng logical bulkhead per upstream/traffic class và theo dõi tổng requests mà upstream chịu được.

### 22.1. Một client chậm có thể ảnh hưởng nhiều upstream?

Nếu các HTTP clients cùng sử dụng event-loop threads và code `map` vô tình gọi JDBC/file blocking, mọi kết nối cùng event-loop có thể bị chậm. Cách khắc phục là không block I/O threads, chuyển blocking work sang boundedElastic hoặc executor riêng có capacity policy, giới hạn concurrency và đo scheduler queues.

Không tạo event-loop riêng cho mỗi request; việc chia tài nguyên mạng cũng phải có lifecycle owner và socket/thread budget.

## 23. Retry và backpressure: tăng tải đúng lúc server yếu nhất

Giả sử 100 HTTP logical operations/giây, khi upstream chậm thì mỗi operation retry hai lần. Nếu lỗi kéo dài, upstream có thể nhận gần **300 HTTP attempts/giây**. Bên cạnh đó, body responses lâu hoàn tất khiến permits/streams bị giữ lâu hơn.

Các rủi ro:

- Retry làm tăng số request đang hoạt động.
- Backoff giữ nhiều pending logical operations trong bộ nhớ.
- Nếu Retry nằm ngoài RateLimiter, mỗi attempt phải đi qua quota; nếu limiter nằm ngoài Retry, quota outbound có thể bị vượt.
- Nếu Retry nằm trong logical Bulkhead, permits có thể bị giữ suốt backoff.
- Retry của 503 có thể gây `retry storm`, đẩy upstream vào vòng quá tải tự tăng.
- Một streaming response bị cắt rồi reconnect liên tục có thể nhân số subscriptions và tạo duplicate events nếu không có cursor.

Nguyên tắc:

1. Retry lỗi có khả năng phục hồi, trong **attempt budget và overall deadline**.
2. Chỉ retry request body replayable và thao tác an toàn/idempotent.
3. Dùng exponential backoff + jitter, tôn trọng `Retry-After` khi phù hợp.
4. Rate limit **mỗi outbound attempt** nếu upstream tính quota theo request.
5. Limit số retries/concurrent operations; không retry `BulkheadFullException` hoặc `CallNotPermittedException` ngay.
6. Với streaming, reconnect có cursor/resume contract, giới hạn số stream re-subscribe.
7. Hủy subscriptions cũ đúng lúc để không tồn tại nhiều streams song song vô tình.

**Backpressure trên một response không bảo vệ server khỏi hàng nghìn retry attempts khác.** Phải thiết kế resilience và admission như một hệ thống thống nhất.

## 24. Observability: phân biệt downstream chậm với upstream chậm

Các metrics nên có:

| Nhóm | Tín hiệu |
|---|---|
| Response stream | Items/s, bytes/s, time-to-headers, first-byte, body-complete |
| Demand | `doOnRequest` trong test, downstream lag, số items pending |
| Processing | Inflight `flatMap`, queue size, storage latency/error |
| Buffer | Decoder buffer limit errors, direct/heap memory, discarded items |
| HTTP clients | Active/idle/pending connections, pool-acquire time, timeouts |
| HTTP/2 | Active streams, stream resets, flow-control stalls khi instrument được |
| Admission | Bulkhead current/max, rejected, queue wait |
| Rate limiting | Permits granted/denied, wait, 429/Retry-After |
| Retry | Logical operations vs HTTP attempts, retry count, backoff |
| Server health | 503, queue occupancy, thread saturation, DB pool, p99 latency |
| Cancellation | Stream canceled, body incomplete, resource cleanup failure |

### 24.1. Các mẫu triệu chứng

| Quan sát | Giả thuyết | Kiểm tra |
|---|---|---|
| Heap tăng dần khi event processing chậm | Unbounded `collectList`/`onBackpressureBuffer` hoặc queues | Buffer sizes, downstream throughput |
| CPU event-loop cao, latency mọi calls tăng | Blocking work trên I/O thread | Thread dump, BlockHound trong test |
| Connection pool pending cao | Có quá nhiều concurrent operations | Bulkhead, response body cleanup, server p99 |
| Server 429 dù client limiter bật | Retry/quota nhiều pods, limiter sai scope | Actual attempts ở server, API key quotas |
| Server 503 tăng khi pool max tăng | Upstream capacity đã đầy | Throughput vs concurrency, DB saturation |
| Bytes đến đều nhưng không có decoded events | Incomplete record/decoder batching | Media type, framing, codec max |
| HTTP/2 connection count thấp, latency cao | Multiplexing/stream contention | Stream count, flow-control metrics |
| Stream dừng khi caller đóng trang nhưng server còn xử lý | Cancellation chưa propagated/producer không cooperative | Server disconnect handling, resource owner |

Không ghi token, cookie, raw URL query, user ID hoặc payload nhạy cảm thành metric label. Dùng upstream name, route template và response status class có cardinality hữu hạn.

## 25. Kiểm thử demand bằng StepVerifier

Reactive test đầu tiên kiểm tra backpressure **ở cấp Reactor**, không chứng minh TCP/HTTP flow control.

```java
AtomicLong requested = new AtomicLong();

Flux<Integer> source = Flux.range(1, 3)
    .doOnRequest(requested::addAndGet)
    .limitRate(1);

StepVerifier.create(source, 0)
    .expectSubscription()
    .thenRequest(1)
    .expectNext(1)
    .thenRequest(1)
    .expectNext(2)
    .thenRequest(1)
    .expectNext(3)
    .verifyComplete();
```

`StepVerifier` có trong `reactor-test`. Test thể hiện publisher hoạt động theo bounded demand từ subscriber. `requested` là metric minh họa: do `limitRate`, các operators có thể làm demand được phát về upstream theo các batch khác nhau; **không** assert tổng số request calls bằng số TCP reads.

### 25.1. Test giới hạn concurrency của flatMap

```java
AtomicInteger running = new AtomicInteger();
AtomicInteger peak = new AtomicInteger();

Flux<Integer> result = Flux.range(1, 40)
    .flatMap(i -> Mono.defer(() -> {
        int n = running.incrementAndGet();
        peak.accumulateAndGet(n, Math::max);

        return Mono.delay(Duration.ofMillis(20))
            .thenReturn(i)
            .doFinally(signal -> running.decrementAndGet());
    }), 4);

StepVerifier.create(result)
    .expectNextCount(40)
    .verifyComplete();

assertTrue(peak.get() <= 4);
```

Ví dụ dùng Reactor Test/JUnit và `Mono.delay` để mô phỏng công việc async không block event loop. Nó chứng minh `flatMap(...,4)` hạn chế inner publishers trong **một subscription**. Nó **không** chứng minh số HTTP requests của các service instances khác nhau đã bị giới hạn.

`doFinally` của từng inner publisher có thể chạy sau lúc downstream quan sát tín hiệu terminal; nếu muốn kiểm tra `running` đã về 0, hãy chờ điều kiện đó với test deadline hữu hạn, không assert tức thì sau `verifyComplete()` làm test dễ bị race.

### 25.2. Kiểm thử buffer overflow

Dùng một publisher phát nhanh **không tôn trọng demand** trong fixture riêng (ví dụ `TestPublisher` noncompliant) hoặc producer async với downstream được điều khiển. Gắn buffer bounded nhỏ rồi assert overflow/error hoặc drop outcome đúng policy.

Nếu cần không mất dữ liệu, assert **không có event nào biến mất**; đừng xem `onBackpressureDrop()` thành test PASS chỉ vì không OOM. Khi test trên `DataBuffer` raw, kiểm tra release/discard theo đúng buffer ownership.

## 26. Kiểm thử HTTP thực tế để bảo vệ server

Dùng MockWebServer/WireMock hoặc server stub có thể kiểm soát response delays, concurrent handlers và TCP/HTTP2. Chỉ mock WebClient trả `Mono.just(dto)` không đo được connection reuse, flow control và server overload.

### 26.1. Test bulkhead trước network

1. Cấu hình global/per-upstream bulkhead cap=2.
2. Stub server giữ hai responses ở trạng thái chưa hoàn tất bằng latch.
3. Bắt đầu 10 caller subscriptions đồng thời.
4. Assert tối đa 2 HTTP exchanges thực sự tới stub trong lúc latch còn đóng.
5. Những callers khác nhận fast-fail/queue đúng policy, không tự xuất thêm requests.
6. Mở latch, bảo đảm permits về trạng thái sẵn sàng và test kết thúc không treo.

**Đừng dùng sleep 100 ms làm chứng cứ duy nhất**; dùng latch và deadline có biên, count ở server và metrics permit ở client.

### 26.2. Test slow consumer streaming

1. Stub server trả NDJSON records theo nhiều chunks.
2. Client dùng `bodyToFlux`, xử lý bằng nonblocking sink có tốc độ kiểm soát.
3. Đo queue/buffer, throughput và memory pressure.
4. Kiểm tra không có unbounded growth, không drop khi contract yêu cầu đầy đủ.
5. Với HTTP/2, nếu server/transport hỗ trợ instrumentation, đo stream flow-control.
6. Cancel subscription giữa body, assert cleanup, không coi partial records là complete.

Một test “Reactor requested chỉ 1” không đủ để kết luận server đã dừng gửi từ database; cần server-side instrumentation hoặc metrics socket/writes.

### 26.3. Test download lớn

- Stream file lớn hơn heap budget vào temp file, không tạo `byte[]` của toàn body.
- Có limit tổng bytes và checksum.
- Khi server gửi body bị cắt, file tạm không được publish.
- Khi cancel, temp file và buffers được cleanup.
- Mọi response (2xx/4xx/5xx) có status policy và body-size limit.
- Nhiều downloads đồng thời không làm nghẽn các GET nhỏ vượt SLO.

### 26.4. Test 429/503 và retry amplification

- Stub 429 với `Retry-After`; client không gửi thêm attempts quá quota.
- Stub 503 sau khi đã giữ response body lâu; cần rate limiter và retry budget.
- Stub 400/422; không retry payload sai.
- Có 5 pods hoặc mô hình nhiều independent clients cùng credential; test quota tổng và cần distributed limiter khi hợp đồng áp toàn cluster.
- Assert metrics actual upstream attempts, không chỉ số lần decorator được gọi.

### 26.5. HTTP/2 nhiều streams

Kiểm tra tình huống một TCP connection có nhiều streams đồng thời; pool maxConnections thấp **không** chứng minh max 2 logical requests. Assert bulkhead logical cap, stream cancellation độc lập và metrics HTTP/2 nếu có.

## 27. Các sự cố minh họa

### 27.1. Hàng đợi tăng dù server truyền có flow control

**Hiện tượng:** client đọc NDJSON, callback chuyển mỗi event sang queue không giới hạn, consumer DB chậm, heap tăng theo thời gian.

**Nguyên nhân:** backpressure bị cắt đứt khi adapter nhận mọi event rồi `queue.offer`; downstream không còn áp demand hữu hiệu lên nguồn.

**Khắc phục:** nối downstream thành async publisher có bounded concurrency, hoặc queue capacity cố định và admission policy rõ. Không dùng một unbounded executor queue để giấu lỗi khỏi Reactor.

### 27.2. Server 503 sau khi nâng connection pool

**Hiện tượng:** tăng pool từ 20 lên 200 connections, throughput không tăng nhưng p99 tăng mạnh, upstream báo quá tải.

**Nguyên nhân:** server DB/CPU chỉ chịu 30 requests concurrent; connection pool lớn hơn chỉ cho phép các requests chất đống tại server.

**Khắc phục:** áp bulkhead cap theo capacity, giảm pending queue, tối ưu server bottleneck và load test theo concurrency, không chỉ socket count.

### 27.3. Cấu hình limitRate nhưng vẫn vượt quota đối tác

**Hiện tượng:** `limitRate(16)` trên response Flux, nhưng upstream tiếp tục trả HTTP 429.

**Nguyên nhân:** `limitRate` điều chỉnh **Reactive Streams elements demand trong response**, không giảm số HTTP requests được tạo hoặc request rate.

**Khắc phục:** thêm RateLimiter ở đầu mỗi outbound HTTP attempt, kiểm tra quota per API key và nhiều replicas. `limitRate` vẫn hữu ích để quản lý demand trong từng response.

### 27.4. File stream trả 200 nhưng không hoàn chỉnh

**Hiện tượng:** server gửi 200 và Content-Length lớn; client cancel khi người dùng đóng trang, file partial vẫn được hiển thị như file hoàn chỉnh.

**Nguyên nhân:** nhầm HTTP status/headers đã đến với body đã đọc đến EOF; thiếu atomic publish và cleanup.

**Khắc phục:** ghi file tạm, verify EOF/size/checksum, chỉ publish sau completion; on cancel xóa hoặc ghi trạng thái incomplete rõ.

### 27.5. HTTP/2 có ít sockets nhưng CPU cao

**Hiện tượng:** dashboard chỉ có 2 TCP connections nên cho rằng upstream không bận, trong khi có hàng trăm streams/calls concurrent.

**Nguyên nhân:** HTTP/2 multiplexing, connection count không đại diện logical concurrency.

**Khắc phục:** quan sát HTTP stream/request concurrency, decoder buffers, flow-control windows và CPU, dùng logical bulkhead thay vì chỉ maxConnections.

## 28. Những hiểu lầm cần tránh

1. **“`request(1)` bảo server chỉ trả một JSON object.”** Sai: demand là Reactive Streams, không phải HTTP API contract.
2. **“`limitRate(10)` nghĩa là 10 requests/giây.”** Sai: chia demand theo elements.
3. **“Một DataBuffer luôn là một HTTP frame hoặc JSON record.”** Sai: framing/decoder và network packet khác nhau.
4. **“`bodyToFlux` chắc chắn không buffer bất kỳ dữ liệu nào.”** Sai: decoder/network/operators vẫn có buffering.
5. **“`collectList()` an toàn với stream vô hạn.”** Sai: không có trần items.
6. **“`onBackpressureBuffer()` giải quyết chênh lệch tốc độ vĩnh viễn.”** Sai nếu buffer không giới hạn.
7. **“Drop events là chấp nhận được vì hệ thống không còn OOM.”** Sai với dữ liệu phải đầy đủ.
8. **“`flatMap(..., 8)` là quota 8 calls cho toàn ứng dụng.”** Sai: thường áp trong từng subscription.
9. **“Backend HTTP pool max=8 nghĩa là HTTP/2 chỉ có 8 requests.”** Sai: multiplexing.
10. **“Thread không block khi callback JDBC chậm.”** Sai nếu chạy blocking trên event-loop.
11. **“Giới hạn bytes của codec = giới hạn tổng response.”** Không nhất thiết; streaming record cap có scope khác.
12. **“Chỉ cần client backpressure, server không cần bounded queues.”** Sai: server có thể produce quá nhanh trước network.
13. **“429 luôn nên retry ngay.”** Sai: cần Retry-After, backoff và budget.
14. **“Bulkhead và RateLimiter là một.”** Sai: concurrency khác rate.
15. **“Tăng maxConnections luôn tăng throughput.”** Có thể làm server quá tải.
16. **“Cancel một Mono nghĩa là POST đã rollback.”** Sai: server có thể đã commit.
17. **“Nhận 200 headers nghĩa là stream đã hoàn tất.”** Sai: phải đọc body.
18. **“Một rate limiter trên pod bảo vệ quota toàn cụm.”** Sai khi có nhiều replicas.
19. **“Pooled DataBuffer tự an toàn khi lưu sang queue.”** Sai: ownership/release quan trọng.
20. **“Chỉ mock Flux.range chứng minh TCP flow control.”** Sai: phải test transport và server instrumentation.

## 29. Checklist triển khai production

- [ ] Xác định endpoint trả DTO ngắn, JSON array, NDJSON, SSE hay binary download.
- [ ] Phân biệt Reactive Streams demand, TCP/HTTP2 flow control và overload admission.
- [ ] Không dùng `collectList()` hoặc unbounded buffer với stream lớn/vô hạn.
- [ ] Đã đo số buffers/events có thể tồn tại đồng thời trên mọi tầng pipeline.
- [ ] `flatMap` concurrency và prefetch được chọn theo storage/CPU capacity.
- [ ] Blocking work không chạy trên Netty event-loop; executor/scheduler cũng có giới hạn.
- [ ] Codec maxInMemorySize và max record/body bytes rõ ràng.
- [ ] `DataBuffer` raw có ownership/release/cancel cleanup đúng.
- [ ] File download dùng streaming, temp file, checksum và atomic publish khi complete.
- [ ] `exchangeToFlux` giải mã body trong callback, không giữ ClientResponse sau completion.
- [ ] Có global/per-upstream bulkhead trước khi gửi outbound HTTP call.
- [ ] Có rate limiter theo mỗi HTTP attempt nếu upstream áp quota requests/giây.
- [ ] Giới hạn số stream dài hạn và băng thông khi cần; không làm nghẽn GET nhỏ.
- [ ] Connection pool, pending acquire, timeout và response body lifecycle được quản lý.
- [ ] Retry/redirect không nhân tải vượt quota; backoff + jitter + deadline.
- [ ] Tương tác HTTP/2 multiplexing/stream limits được test riêng.
- [ ] Quota per pod đã được quy đổi với replicas và quota toàn cluster.
- [ ] Upstream có bounded request/response queues, body size limits và policy 429/503.
- [ ] Cancellation lan đến network, file, buffers và storage operations.
- [ ] Metrics bao gồm throughput events/bytes, queues, permits, actual HTTP attempts và p99.
- [ ] Không ghi raw payload, token, cookie hoặc user ID thành metric labels.
- [ ] Có StepVerifier kiểm tra demand, integration test server slow/overload, load test concurrent.
- [ ] Đã test body bị cắt, 429 Retry-After, upstream 503 và download cancel.

## 30. Câu hỏi tự kiểm tra

1. Backpressure theo Reactive Streams khác với TCP receive window thế nào?
2. Vì sao `Subscription.request(1)` không phải lệnh HTTP yêu cầu server chỉ trả một record?
3. `limitRate(16)` và `take(16)` khác nhau gì?
4. Vì sao `Flux.buffer(10)` khiến upstream demand có thể tăng nhiều lần so với downstream request?
5. Khi nào `bodyToMono` thích hợp hơn `bodyToFlux`?
6. Một NDJSON có dòng 10 MB nhưng tổng stream 100 GB: codec limit theo record và total body limit khác nhau thế nào?
7. Vì sao `collectList()` là rủi ro với SSE?
8. `flatMap(..., 8)` có giới hạn calls của toàn JVM không?
9. Vì sao gọi JDBC trong `map` có thể làm tất cả Netty HTTP calls chậm?
10. Khi nào `onBackpressureDrop` được phép và khi nào mất dữ liệu là vi phạm nghiệp vụ?
11. Với `DataBufferUtils.write` vào OutputStream, ai đóng stream và release buffers?
12. Vì sao response nhận headers 200 chưa phải file download thành công?
13. Cách gắn cancellation của inbound WebFlux request với outbound WebClient publisher là gì?
14. Nếu 20 pods có bulkhead 10 permits/pod, tổng calls concurrent có thể đến bao nhiêu?
15. Bulkhead, RateLimiter và connection pool cap bảo vệ những giới hạn nào?
16. Nếu server chấp nhận tối đa 30 concurrent calls, tăng pool từ 30 lên 300 có thể làm gì?
17. HTTP/2 `WINDOW_UPDATE` khác `SETTINGS_MAX_CONCURRENT_STREAMS` thế nào?
18. Vì sao một HTTP/2 connection có thể chứa nhiều logical HTTP calls?
19. Tính queue growth với 8.000 events/s đầu vào và 1.000 events/s tiêu thụ.
20. Tính memory ước tính với 200 streams, 64 events buffer/stream, mỗi event 8 KiB.
21. Với 429 + Retry-After dài hơn deadline, nên retry ngay không?
22. Hãy mô tả một test với latch để chứng minh bulkhead cap=2 chặn request trước network.
23. Vì sao StepVerifier demand test chưa chứng minh upstream server sẽ ngừng đọc database?
24. Đề xuất policy kết hợp cho GET metadata, download file lớn và SSE để không chặn nhau.

## 31. Tài liệu tham khảo

- **Reactive Streams — JVM Specification:** quy tắc Publisher, Subscriber, Subscription và demand. https://www.reactive-streams.org/
- **Project Reactor — Backpressure & demand:** `request(n)`, `limitRate`, `buffer`, `flatMap` và prefetch. https://projectreactor.io/docs/core/release/reference/coreFeatures/simple-ways-to-create-a-flux-or-mono-and-subscribe-to-it.html
- **Project Reactor — Test:** `StepVerifier`, `TestPublisher` và virtual time. https://projectreactor.io/docs/core/release/reference/testing.html
- **Spring Framework — WebClient retrieve:** `bodyToMono`, `bodyToFlux` và error status. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-retrieve.html
- **Spring Framework — WebClient exchange:** `exchangeToMono`, `exchangeToFlux`, body release. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html
- **Spring Framework — WebClient Configuration:** `maxInMemorySize` và connector resources. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html
- **Spring Framework — Reactive Core:** Reactive Streams, codecs, per-object memory limits và streaming. https://docs.spring.io/spring-framework/reference/web/webflux/reactive-spring.html
- **Spring Framework — DataBufferUtils Javadoc:** lifecycle pooled buffers, release và file write overloads. https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html
- **Spring Framework — Data Buffers and Codecs:** pooled buffers, retain/release và decoding. https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html
- **Reactor Netty — HTTP Client:** connection pools, pending acquire, HTTP/2 và metrics. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **Resilience4j — Bulkhead:** concurrency cap, semaphore và thread-pool isolation. https://resilience4j.readme.io/docs/bulkhead
- **Resilience4j — RateLimiter:** permits per time period và waiting policy. https://resilience4j.readme.io/docs/ratelimiter
- **Java SE 17 — HttpResponse.BodyHandlers:** `ofString`, `ofInputStream` và `ofPublisher`. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html
- **RFC 9113 — HTTP/2:** DATA frames, multiplexing, flow control, WINDOW_UPDATE và stream limits. https://www.rfc-editor.org/rfc/rfc9113
- **RFC 9110 — HTTP Semantics:** 429/503, Retry-After, status và representation. https://www.rfc-editor.org/rfc/rfc9110

**Ghi nhớ:** Backpressure khi đọc response trả lời câu hỏi **“downstream nhận và xử lý dữ liệu nhanh đến đâu?”**; giới hạn bảo vệ server trả lời câu hỏi **“có bao nhiêu HTTP calls được gửi và chạy cùng lúc?”**. `request(n)` không tự làm rate limit HTTP và số TCP connections không đo được HTTP/2 concurrency. Một HTTP client đáng tin cậy cần phối hợp **bounded demand + bounded buffering + resource cleanup + admission/bulkhead + rate limiter + timeout/retry budget**, rồi chứng minh bằng metrics và kiểm thử HTTP thật.

# Giới hạn bộ nhớ codec và DataBuffer khi nhận dữ liệu lớn

Một endpoint có thể trả HTTP `200 OK` và JSON hoàn toàn hợp lệ, nhưng ứng dụng Spring `WebClient` vẫn ném `DataBufferLimitException: Exceeded limit on max bytes to buffer`. Ngược lại, tăng `maxInMemorySize` lên vài trăm MB có thể khiến một API tải file hoạt động trong thử nghiệm nhưng làm ứng dụng hết heap khi nhiều người dùng tải đồng thời. Nguyên nhân là phải phân biệt **giới hạn gom nội dung của codec**, **cách sở hữu và giải phóng `DataBuffer`**, **tổng kích thước response** và **số request được xử lý đồng thời**.

Bài thuộc chương **Spring WebClient** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`: thiết kế HTTP client tin cậy từ URI, headers, request/response đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường. Trọng tâm là cách `WebClient` nhận body nhỏ, body JSON lớn, luồng dữ liệu theo phần tử hoặc file lớn mà không làm rò rỉ bộ nhớ trực tiếp/off-heap.

> **Nguyên tắc quan trọng:** `maxInMemorySize` là giới hạn cho **các thao tác buffering của HTTP message codecs**, không phải cơ chế giới hạn **tổng số byte được tải xuống**, không phải quota heap toàn JVM và cũng không phải giới hạn concurrency. Với body lớn, hãy thiết kế API cho phân trang/streaming và xử lý `DataBuffer` đúng vòng đời, thay vì chỉ tăng giới hạn.

Ví dụ Java dùng Spring Framework 6.1+ / Reactor và Reactor Netty khi nói đến transport. Cần đối chiếu API và dependency theo phiên bản Spring thực tế của dự án; những mã minh họa chỉ mô tả một cách tích hợp, chưa thay thế chính sách bảo mật, quota và xử lý lỗi nghiệp vụ.

## 1. Nhìn đúng các lớp quản lý bộ nhớ

Một HTTP response đi từ socket đến đối tượng Java qua nhiều tầng:

```mermaid
flowchart TD
    A[Server hoặc gateway] -->|HTTP body chunks| B[Transport: Reactor Netty / connector]
    B --> C[ByteBuf và DataBuffer]
    C --> D[HttpMessageReader / Decoder]
    D --> E{Chế độ đọc body}
    E -->|Aggregation| F[bodyToMono DTO / String / byte array]
    E -->|Theo phần tử| G[bodyToFlux DTO]
    E -->|Byte streaming| H[bodyToFlux DataBuffer]
    F --> I[Đối tượng trong heap]
    G --> J[Tiêu thụ phần tử có backpressure]
    H --> K[Ghi file / stream / kiểm tra byte quota]
    I --> L[Logic nghiệp vụ]
    J --> L
    K --> L
```

| Thành phần | Vai trò | Rủi ro thường gặp |
| --- | --- | --- |
| **Reactor Netty / connector** | Đọc socket, nhận bytes, quản lý connection và các bộ đệm vận chuyển | Quá nhiều connection, direct memory, pending read, connection không được giải phóng |
| **`DataBuffer`** | Abstraction Spring để biểu diễn một vùng bytes nhận/ghi | Buffer tham chiếu bị giữ lâu; Netty pooled buffer không được release |
| **`HttpMessageReader` / codec** | Giải mã bytes thành String, JSON DTO, form, SSE, v.v. | Cần gom bytes cho một giá trị; chạm `maxInMemorySize` |
| **`bodyToMono(T.class)`** | Trả một kết quả T | Với body lớn, có thể gom nhiều bytes trước khi tạo T |
| **`bodyToFlux(T.class)`** | Cung cấp nhiều phần tử T qua Publisher | Mỗi phần tử vẫn có thể lớn; ứng dụng `collectList()` có thể giữ toàn bộ kết quả |
| **`bodyToFlux(DataBuffer.class)`** | Đọc theo chunk chưa chuyển thành DTO | Caller hoặc tiện ích tiêu thụ phải quản lý ownership/release và giới hạn tổng dữ liệu |
| **Logic phía ứng dụng** | Lọc, map, batch, lưu file, gọi DB | `collectList`, `cache`, buffer không giới hạn hoặc xử lý chậm có thể làm tăng RAM |

**Backpressure** giúp nguồn nhận biết nhu cầu của downstream trong luồng Reactive Streams. Nhưng backpressure không tạo **giới hạn byte tuyệt đối** cho một body, và một đoạn code dùng `collectList()` hoặc `onBackpressureBuffer()` không giới hạn vẫn có thể tích lũy lượng dữ liệu lớn.

### Phân biệt heap và direct memory

Khi dùng Reactor Netty, các buffer có thể được cấp phát ở vùng **direct/off-heap**, theo chính sách allocator và transport. Một JVM có thể có heap không quá lớn nhưng vẫn chịu áp lực bộ nhớ native vì buffer I/O chưa giải phóng. Ngược lại, sau khi decoder biến response thành chuỗi/collection/DTO trong Java, heap lại tăng. Vì vậy chỉ theo dõi một chỉ số heap **không đủ** để chẩn đoán mọi lỗi bộ nhớ khi tải file.

Cần theo dõi cả heap, direct memory, số `DataBuffer`/ByteBuf đang giữ, thời gian tải, concurrency, GC và trạng thái connection pool. Dấu hiệu `DataBufferLimitException` thường cho biết **đã chạm một giới hạn codec cụ thể**, không đồng nghĩa JVM đã thật sự hết bộ nhớ.

## 2. `maxInMemorySize` là giới hạn gì?

Các codec mặc định của Spring WebFlux có một giới hạn kích thước khi phải gom dữ liệu vào bộ nhớ để giải mã. Trong nhiều cấu hình Spring Framework 6.x, giá trị mặc định thường là khoảng **256 KiB (262.144 byte)** cho thao tác buffering liên quan; ứng dụng có thể đã override qua Spring Boot hoặc custom `ExchangeStrategies` nên **không suy ra giá trị thực chỉ từ ví dụ mặc định**.

Khi vượt giới hạn, Spring có thể ném `org.springframework.core.io.buffer.DataBufferLimitException`, chẳng hạn khi chuyển một body dài thành `String`, `byte[]` hoặc khi codec phải gom một JSON object lớn. Mức giới hạn và thao tác bị ảnh hưởng phụ thuộc codec cụ thể.

| Phương thức đọc | Có khả năng dùng buffering bị giới hạn? | Giải thích |
| --- | --- | --- |
| `bodyToMono(String.class)` | Có | Đọc body thành một chuỗi hoàn chỉnh |
| `bodyToMono(byte[].class)` | Có | Tạo một mảng byte từ toàn bộ body |
| `bodyToMono(MyDto.class)` | Có | JSON decoder có thể cần gom dữ liệu biểu diễn một đối tượng |
| `bodyToFlux(MyDto.class)` | Có, theo đơn vị giải mã | Với JSON array hoặc NDJSON được hỗ trợ, codec có thể giải mã từng phần tử; **mỗi phần tử** vẫn có thể vượt giới hạn |
| `bodyToFlux(DataBuffer.class)` | Không áp dụng trần codec aggregate theo cùng cách | Trả các vùng byte; **không tự giới hạn tổng response** |
| `DataBufferUtils.join(publisher, maxBytes)` | Có, theo `maxBytes` | Gom buffers và có giới hạn tổng tường minh |
| `bodyToFlux(MyDto.class).collectList()` | Codec có thể giới hạn phần tử, nhưng danh sách cuối do ứng dụng gom không bị giới hạn tổng bởi `maxInMemorySize` | Dễ khiến heap tăng theo số lượng phần tử |

**Hiểu sai thường gặp:** “Tôi đặt `maxInMemorySize = 1 MiB`, vậy chắc chắn mỗi request chỉ dùng tối đa 1 MiB RAM”. Thực tế còn decoder object graph, nhiều buffers đang bay trong pipeline, chunk nội bộ, object đã deserialize, retry, concurrency, và dữ liệu ứng dụng giữ lại. Một response được stream thành nhiều phần có thể tải hàng GB dù codec chỉ buffer một phần nhỏ tại mỗi thời điểm.

### Vì sao một response JSON array lớn đôi khi chạy được với `Flux`?

Nếu upstream trả một JSON array gồm hàng nghìn **object nhỏ**, Jackson streaming decoder có thể phát từng phần tử khi dùng `bodyToFlux(ItemDto.class)`; nó không nhất thiết gom cả array trước. Nhưng nếu **một object** chứa một field chuỗi cực lớn hoặc cấu trúc lồng sâu, codec vẫn có thể vượt giới hạn trong khi dựng một phần tử.

Một API trả **một JSON object lớn** không tự trở thành dữ liệu streaming tiết kiệm bộ nhớ chỉ bằng việc đổi `Mono<Object>` thành `Flux<Object>`. Cần phân tách đơn vị dữ liệu ở hợp đồng API, ví dụ pagination, JSON array có phần tử độc lập, NDJSON, SSE hoặc file.

## 3. Cấu hình giới hạn codec trên `WebClient`

Một cách thông dụng trong Spring Framework 6.x là cấu hình `ClientCodecConfigurer` qua `WebClient.Builder.codecs(...)`:

```java
import org.springframework.web.reactive.function.client.WebClient;

WebClient client = WebClient.builder()
        .baseUrl("https://inventory.example")
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(512 * 1024)) // 512 KiB
        .build();
```

Cấu hình này tăng giới hạn buffer cho những codec mặc định có hỗ trợ; **không** bật streaming cho một đoạn code vốn gọi `bodyToMono(byte[].class)`. Chọn giá trị dựa trên **response hợp lệ lớn nhất theo contract**, số lượng request đồng thời và phần dư bộ nhớ, không chỉ dựa trên lần lỗi đầu tiên.

Có thể cấu hình bằng `ExchangeStrategies` khi cần truyền strategies dùng chung:

```java
import org.springframework.web.reactive.function.client.ExchangeStrategies;
import org.springframework.web.reactive.function.client.WebClient;

ExchangeStrategies strategies = ExchangeStrategies.builder()
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(512 * 1024))
        .build();

WebClient client = WebClient.builder()
        .exchangeStrategies(strategies)
        .baseUrl("https://inventory.example")
        .build();
```

Hai đoạn trên là **hai cách thay thế**, không phải cấu hình cần áp dụng cùng lúc. Khi dùng Spring Boot, có thể dùng builder do framework cung cấp với các `WebClientCustomizer` hoặc property cấu hình codec (ví dụ `spring.codec.max-in-memory-size` trong những phiên bản Boot hỗ trợ). Kiểm tra builder thực tế đã nhận cấu hình mong muốn; property dành cho một loại codec không mặc nhiên điều chỉnh mọi WebClient được dựng thủ công.

**Không đặt toàn cục giới hạn quá lớn để sửa một endpoint tải file**. Nếu một API JSON nhỏ có contract tối đa 256 KiB nhưng API báo cáo có thể vài GB, nên dùng client/response path phù hợp, hoặc tách WebClient cấu hình theo nhóm API. Việc tăng giới hạn một cách rộng rãi làm tăng rủi ro khi server gửi payload lỗi hay bị tấn công làm cạn bộ nhớ.

### Bảng kiểm tra quyết định

| Dấu hiệu | Đặt `maxInMemorySize` cao hơn có giải quyết đúng bản chất? |
| --- | --- |
| Một JSON object hợp lệ 300 KiB, contract cho phép tối đa 512 KiB | Có thể, với giới hạn vừa đủ và đo memory/concurrency |
| Download ZIP/PDF 700 MiB | **Không nên** dùng `bodyToMono(byte[].class)` với trần 700 MiB; chuyển streaming |
| 100.000 object JSON nhỏ, code `collectList()` | **Không**; cần streaming tiêu thụ hoặc phân trang |
| Một object JSON có field chứa 20 MiB base64 | Cân nhắc tách dữ liệu binary thành endpoint streaming; tăng trần chỉ nếu đã chấp nhận chi phí |
| Body từ đối tác trả sai Content-Type | Chỉnh hợp đồng/codec phù hợp, không tăng bộ nhớ để chữa lỗi media type |
| Response là lỗi HTML khổng lồ | Cần giới hạn error body, tránh cố decode toàn bộ vào exception |
| Có leak pooled `DataBuffer` | **Không**; phải sửa ownership/release và huỷ đúng cách |

## 4. Nhận biết và phân loại `DataBufferLimitException`

Ví dụ một server trả JSON object có chuỗi dài hơn giới hạn codec. Code sau có thể thất bại ở bước giải mã:

```java
import org.springframework.core.io.buffer.DataBufferLimitException;
import reactor.core.publisher.Mono;

record ReportDto(String content) {}

Mono<ReportDto> report = client.get()
        .uri("/v1/reports/42")
        .retrieve()
        .bodyToMono(ReportDto.class)
        .onErrorMap(
                DataBufferLimitException.class,
                cause -> new IllegalStateException(
                        "Report exceeds the configured codec buffer limit",
                        cause));
```

`onErrorMap` không sửa nguyên nhân, chỉ ánh xạ lỗi để tầng trên phân biệt. Thông thường đây **không phải lỗi nên retry vô hạn**: cùng response lớn sẽ tiếp tục vượt giới hạn, thậm chí làm hệ thống quá tải hơn. Hãy đối chiếu API contract và chọn một trong các hướng: giới hạn JSON hợp lệ, tăng codec limit có kiểm soát, phân trang hoặc chuyển luồng file/bản ghi.

Cũng cần nhớ không phải tất cả lỗi buffer đều đến trực tiếp dưới cùng một lớp exception ở tầng cao nhất: có thể được bọc trong exception decoder/HTTP client khác. Khi điều tra, giữ `cause` và thông tin pipeline, nhưng không đưa nguyên payload vào log.

### Phân biệt với các lỗi khác

| Triệu chứng | Cách hiểu ban đầu |
| --- | --- |
| `DataBufferLimitException` | Codec hoặc thao tác join đã vượt mức bytes được phép buffer |
| `OutOfMemoryError: Java heap space` | JVM đã hết heap thực sự; có thể do object graph, collection, cache hoặc buffering |
| Direct buffer memory pressure | Tài nguyên native/Netty quá nhiều; có thể leak hoặc concurrency cao |
| `WebClientResponseException: 413` | Server/gateway từ chối kích thước **request** quá lớn; không phải trần decoder response |
| HTTP `502`/`504` | Response lỗi từ gateway; không chứng minh server upstream chưa xử lý |
| `DecodingException` hoặc JSON parse error | Dữ liệu sai schema/cú pháp; không mặc nhiên do kích thước |
| Read/response timeout | Không nhận response hoặc bytes đủ nhanh; không phải kết luận bộ nhớ bị thiếu |

Hãy gắn lỗi vào **đúng tầng**, tránh viết một `onErrorResume(Throwable.class, ...)` nuốt mọi lỗi và trả response rỗng/giả thành công. Với POST có side effect, timeout hoặc body response bị cắt **không chứng minh server chưa commit**; cần idempotency và đối soát khi chưa biết kết quả.

## 5. Backpressure không có nghĩa tổng bộ nhớ luôn bị giới hạn

Phân biệt ba ý:

1. **Theo chunk:** `Flux<DataBuffer>` biểu diễn các vùng byte được nhận theo thời gian, không phải một mảng chứa toàn bộ file.
2. **Theo phần tử:** `Flux<ItemDto>` có thể lần lượt giải mã các JSON item, nhưng mỗi item và pipeline xử lý vẫn chiếm bộ nhớ.
3. **Tổng số item:** nếu downstream gọi `collectList()`, toàn bộ item sẽ bị giữ đến khi nguồn kết thúc, dù các codec chưa từng vượt `maxInMemorySize`.

Ví dụ dễ gây bùng bộ nhớ:

```java
import reactor.core.publisher.Mono;
import java.util.List;

Mono<List<ItemDto>> all = client.get()
        .uri("/v1/items")
        .retrieve()
        .bodyToFlux(ItemDto.class)
        .collectList(); // Giữ toàn bộ các item của response.
```

Ví dụ xử lý theo phần tử với concurrency có giới hạn:

```java
import reactor.core.publisher.Flux;

Flux<Void> processed = client.get()
        .uri("/v1/items")
        .retrieve()
        .bodyToFlux(ItemDto.class)
        // saveAsync là hàm bất đồng bộ do ứng dụng triển khai,
        // trả Mono<Void> và có giới hạn tài nguyên.
        .flatMap(item -> saveAsync(item), 4);
```

Ở đoạn thứ hai, `flatMap(..., 4)` giới hạn số tác vụ lưu đang chạy đồng thời ở operator đó, nhưng **không** quy định tổng số bytes tải về, kích thước của từng item, hoặc giới hạn nội bộ của `saveAsync`. Cần xử lý lỗi từng item/batch, cancellation và duplicate theo nghiệp vụ; `Flux<Void>` ở đây là luồng kết quả sau khi lưu, không chứa tập dữ liệu sau cùng.

Tránh giải pháp như `onBackpressureBuffer()` không có dung lượng hoặc `cache()` trên một luồng vô hạn: chúng có thể lưu toàn bộ phần tử vào heap. Khi upstream trả một array khổng lồ và consumer chậm, thiết kế **pagination với cursor/limit**, hoặc NDJSON/streaming endpoint có backpressure rõ ràng thường tốt hơn so với một request khổng lồ.


## 6. Nhận file lớn bằng `Flux<DataBuffer>` thay vì `bodyToMono(byte[].class)`

Đối với CSV, ZIP, PDF hoặc dữ liệu binary lớn, không nên thực hiện:

```java
byte[] bytes = client.get()
        .uri("/v1/exports/monthly.zip")
        .retrieve()
        .bodyToMono(byte[].class)
        .block(); // Có thể gom toàn bộ file và chạm codec limit/heap.
```

Ngoài việc có thể vượt `maxInMemorySize`, việc giữ toàn bộ file trong mảng byte dẫn đến chi phí bộ nhớ nhân với số request chạy đồng thời. Cùng một API trả file 200 MiB, chỉ 10 response được gom cùng lúc đã tạo nhu cầu dữ liệu thô khoảng 2 GiB chưa kể buffers, object và overhead khác.

Thay vào đó, dùng `bodyToFlux(DataBuffer.class)` và ghi xuống file bằng tiện ích của Spring:

```java
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

WebClient client = WebClient.create("https://files.example");
Path target = Path.of("/data/downloads/monthly.zip");

// Một luồng bytes từ HTTP response.
Flux<DataBuffer> chunks = client.get()
        .uri("/v1/exports/monthly.zip")
        .retrieve()
        .bodyToFlux(DataBuffer.class);

// Ghi bất đồng bộ ra file, không gom toàn bộ ZIP thành byte[].
Mono<Void> written = DataBufferUtils.write(
        chunks,
        target,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING);
```

`Mono<Void>` vẫn **lazy**: cần được subscribe bởi runtime/caller để quá trình tải thực sự chạy. Mã trên minh họa cơ chế ghi và giả định thư mục đích đã tồn tại, có quyền ghi. **Chưa đủ cho production**, vì cần xử lý HTTP status, quota byte, timeout, tên file an toàn, file tạm, cleanup khi lỗi/hủy và xác minh nội dung.

Overload `DataBufferUtils.write(Publisher<DataBuffer>, Path, OpenOption...)` phục vụ trường hợp ghi file theo đường dẫn, khác các overload ghi vào `OutputStream`/`WritableByteChannel` vốn trả `Flux<DataBuffer>` để caller xử lý kết quả. Hãy kiểm tra hợp đồng release của **đúng overload và phiên bản Spring**; không thêm `release()` tùy tiện vào một buffer đang được bộ ghi bất đồng bộ sử dụng, cũng không để buffer do mình trực tiếp giữ mãi không giải phóng.

### Khi cần kiểm tra HTTP status trước khi ghi

Dùng `exchangeToMono` để kiểm soát status và tiêu thụ response trong đúng phạm vi:

```java
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Path tempPath = Path.of("/data/downloads/monthly.zip.part");

Mono<Path> download = client.get()
        .uri("/v1/exports/monthly.zip")
        .exchangeToMono(response -> {
            if (!response.statusCode().is2xxSuccessful()) {
                int status = response.statusCode().value();
                // Không gom error body lớn chỉ để lấy status.
                return response.releaseBody()
                        .then(Mono.error(new IllegalStateException(
                                "Export API HTTP " + status)));
            }

            return DataBufferUtils.write(
                    response.bodyToFlux(DataBuffer.class),
                    tempPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.TRUNCATE_EXISTING)
                    .thenReturn(tempPath);
        });
```

Khác với `retrieve()`, khi dùng `exchangeToMono(...)` ứng dụng tự quyết định cách xử lý mọi status. Callback trên chọn bỏ error body thay vì `bodyToMono(String.class)` để không gom hàng MB HTML/JSON lỗi vào bộ nhớ. Bởi API có thể trả `206 Partial Content` hoặc các semantics đặc thù khác, điều kiện `is2xxSuccessful()` phải được siết lại theo contract tải file: ví dụ chỉ chấp nhận `200` nếu không yêu cầu range, hoặc xác minh header `Content-Range` cho `206`.

**File `.part` chỉ là dữ liệu tạm.** Chỉ đổi tên sang đích chính thức khi stream hoàn tất, số byte/checksum hợp lệ; việc đổi tên/ghi metadata qua Java `Files` có thể block và nên đưa lên scheduler phù hợp như `Schedulers.boundedElastic()`. Khi lỗi/hủy, cần xóa file tạm bằng quy trình cleanup, kể cả khi download dừng giữa chừng. Không để người dùng đọc một file chưa hoàn tất rồi hiểu nhầm đó là kết quả thành công.

### Có thể dùng Resource thay vì DataBuffer?

`Resource` hữu ích với một số dạng response, nhưng đừng mặc định `bodyToMono(Resource.class)` luôn streaming và không buffer trong mọi codec/connector. Nếu mục tiêu là **ghi file lớn ổn định**, ưu tiên cơ chế stream với quyền sở hữu rõ ràng và đo bộ nhớ thực tế. Đối với HTTP client đồng bộ hoặc JDK `HttpClient`, cơ chế đọc/ghi body streaming khác; bài này tập trung vào WebClient và Spring `DataBuffer`.

## 7. Giới hạn **tổng số byte** khi streaming

`maxInMemorySize` không đặt quota cho toàn bộ `Flux<DataBuffer>`. Một server có thể giữ connection mở, gửi dữ liệu liên tục và khiến file đích tăng mãi. Phải kiểm tra tổng bytes thực nhận, nhất là khi nội dung đến từ nguồn không tin cậy.

Một operator giới hạn số byte theo **từng subscription**:

```java
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Flux;

final long MAX_BYTES = 100L * 1024 * 1024;

Flux<DataBuffer> limitedBody = Flux.defer(() -> {
    AtomicLong seen = new AtomicLong();

    return response.bodyToFlux(DataBuffer.class)
            .<DataBuffer>handle((buffer, sink) -> {
                int size = buffer.readableByteCount();

                // So sánh bằng phép trừ để tránh cộng tràn số.
                if (size > MAX_BYTES - seen.get()) {
                    // Chunk hiện tại sẽ không được chuyển cho downstream.
                    DataBufferUtils.release(buffer);
                    sink.error(new IllegalStateException(
                            "Download exceeds 100 MiB"));
                    return;
                }

                seen.addAndGet(size);
                sink.next(buffer);
            })
            // Nếu operator huỷ và bỏ DataBuffer chưa chuyển đi,
            // giải phóng buffer bị discard khi Reactor hỗ trợ hook này.
            .doOnDiscard(DataBuffer.class, DataBufferUtils::release);
});
```

Đoạn code giả định biến `response` thuộc một callback `exchangeToMono(...)`. `Flux.defer(...)` giúp tạo bộ đếm độc lập cho mỗi subscription; nếu một `AtomicLong` dùng chung giữa nhiều lượt tải, số bytes có thể bị cộng chéo và đưa ra kết luận sai. `handle(...)` release rõ chunk vượt quota **vì chunk đó không được chuyển tiếp**; downstream chịu trách nhiệm tiêu thụ/release các chunk đã được phát, tùy API ghi/đọc sử dụng.

Đưa `limitedBody` vào `DataBufferUtils.write(..., Path, ...)` để ghi ra đĩa. Nếu dùng một consumer tùy biến, nó phải hiểu rõ ai sở hữu buffer, giải phóng sau khi sử dụng và không release trước khi I/O bất đồng bộ hoàn tất.

**Giới hạn bằng bytes, không chỉ bằng số phần tử.** `take(1000)` chỉ giới hạn 1.000 DataBuffer, trong khi kích thước mỗi buffer có thể khác nhau; quota tổng vẫn cần theo dõi bằng `readableByteCount()`. Một downstream tiêu thụ chậm còn có thể kéo dài thời gian giữ connection, vì vậy phải có timeout và kiểm soát concurrency.

### Kiểm tra `Content-Length` là tối ưu sớm, không phải bằng chứng đủ

Có thể từ chối response ngay khi `Content-Length` hợp lệ và lớn hơn quota:

```java
long announcedLength =
        response.headers().contentLength().orElse(-1L);

if (announcedLength > MAX_BYTES) {
    return response.releaseBody()
            .then(Mono.error(new IllegalStateException(
                    "Content-Length exceeds download quota")));
}
```

Nhưng `Content-Length` **có thể vắng mặt**, phản ánh độ dài representation được mã hóa theo content coding, hoặc không đáng tin khi server có lỗi. HTTP chunked streaming có thể không có độ dài khai báo. Với gzip, số bytes trên dây và kích thước sau giải nén có thể khác nhau rất lớn. Vì vậy, kiểm tra header chỉ giúp từ chối sớm; **phải kiểm soát số byte thực nhận/ghi**, cùng quota lưu trữ và giới hạn dữ liệu sau giải nén nếu thực hiện giải nén.

## 8. Ai sở hữu `DataBuffer` và khi nào phải `release`?

Spring `DataBuffer` là giao diện trừu tượng cho bộ nhớ bytes. Khi dùng Reactor Netty, nhiều buffer là **pooled/reference-counted**; bộ nhớ có thể được tái sử dụng cho request khác sau khi reference count trở về 0. Bỏ qua release trong code tự xử lý có thể tạo memory leak; release hai lần hoặc release quá sớm có thể gây lỗi truy cập nội dung đã giải phóng.

| Trường hợp sử dụng | Hướng xử lý tài nguyên |
| --- | --- |
| `bodyToMono(MyDto.class)`, `bodyToFlux(MyDto.class)` | Message decoder và framework quản lý các buffers theo contract của API; ứng dụng tiêu thụ DTO, không tự release `DataBuffer` ẩn bên dưới |
| `bodyToFlux(DataBuffer.class)` và tự xử lý | Phải xác định ownership rõ ràng: subscriber/utility giữ buffer và release khi xử lý xong |
| `DataBufferUtils.join(...)` | Các nguồn buffer được ghép thành một kết quả có ownership; bên dùng kết quả join phải release buffer kết quả nếu thuộc loại cần release |
| `DataBufferUtils.write(..., Path, ...)` | Dùng đúng hợp đồng của overload ghi file theo phiên bản, xử lý completion/error/cancel |
| `DataBufferUtils.write(..., WritableByteChannel)` | Overload trả `Flux<DataBuffer>`, cần release các buffers phát tiếp sau khi đã ghi xong |
| Tự tạo `DataBuffer` từ pooled factory | Release khi không còn người giữ; dùng `retain` khi chuyển quyền sở hữu mà cần giữ reference |
| Chunk bị bỏ qua qua filter/map hoặc khi cancel | Bảo đảm release buffer không còn được downstream dùng; `doOnDiscard(...)` có thể giúp ở operator có hỗ trợ |

### Consumer tự đọc một chunk

Trong code trực tiếp tiêu thụ buffer, release thường đặt ở `finally`:

```java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;

void processBuffer(DataBuffer buffer) {
    try {
        int readable = buffer.readableByteCount();
        // Đọc/xử lý đúng readable bytes trong phạm vi còn giữ buffer.
        // Không lưu buffer vào cache sau khi thoát khỏi hàm.
        System.out.println("Received chunk bytes: " + readable);
    } finally {
        DataBufferUtils.release(buffer);
    }
}
```

Đây chỉ là mẫu **consumer có quyền sở hữu buffer**, không phải lời khuyên chèn `doOnNext(DataBufferUtils::release)` vào mọi pipeline. Nếu một operator ghi file bất đồng bộ vẫn cần bytes sau đó, release sớm sẽ phá dữ liệu. Trong pipeline Reactor, `doOnDiscard(DataBuffer.class, DataBufferUtils::release)` giúp xử lý một số trường hợp operator bỏ buffer, nhưng không tự thay thế trách nhiệm release của consumer nhận buffer bình thường.

### `DataBufferUtils.join` và giới hạn khi thật sự phải gom

Khi thật sự cần tập hợp một response nhỏ để kiểm tra signature hoặc tạo một payload duy nhất, dùng overload có trần:

```java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Mono;

Mono<Integer> totalBytes = DataBufferUtils.join(
        response.bodyToFlux(DataBuffer.class),
        512 * 1024)
        .map(joined -> {
            try {
                return joined.readableByteCount();
            } finally {
                DataBufferUtils.release(joined);
            }
        });
```

Lưu ý `join` **vẫn gom dữ liệu**; maxByteCount chỉ khiến thao tác từ chối khi vượt ngưỡng, không biến nó thành xử lý streaming. Với `DataBufferUtils.join(..., maxByteCount)`, các buffers đã tích lũy được xử lý theo hợp đồng thư viện nếu xuất hiện lỗi/hủy, nhưng **buffer kết quả** được giao cho consumer nên phải được release sau khi dùng. Dùng `DataBufferUtils.release(...)` thay vì tự gọi các API Netty `ByteBuf` nếu đang làm việc qua abstraction của Spring.

## 9. Cancellation, error và rò rỉ buffer ở luồng phản ứng

Reactive stream có thể kết thúc theo ba cách chính: **complete**, **error**, hoặc **cancel**. Một luồng tải file có thể bị cancel vì người dùng đóng trang, `timeout(...)`, hệ thống shutdown hoặc caller không còn cần dữ liệu. Trong cả ba trường hợp cần:

1. Ngừng tiêu thụ response và giải phóng connection/byte buffers theo contract.
2. Không để file tạm/metadata dở dang bị coi là thành công.
3. Không để bộ đếm, quota hay lock ở trạng thái giữ mãi.
4. Không tự động retry một POST có side effect nếu kết quả chưa rõ.

`doFinally(signal -> ...)` nhận thông tin `ON_COMPLETE`, `ON_ERROR` hoặc `CANCEL` để quan sát. Nhưng **không đặt trực tiếp lời gọi file I/O blocking trong callback trên Netty event loop**. Với cleanup file tạm, nên thiết kế cơ chế `usingWhen(...)`, một workflow cleanup bất đồng bộ/boundedElastic hoặc scheduler quản lý file tạm đã hết hạn.

Ví dụ logging tín hiệu cuối (không thực hiện blocking cleanup):

```java
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

Mono<Path> monitored = download.doFinally(signal -> {
    if (signal == SignalType.CANCEL) {
        System.err.println("Download cancelled");
    } else if (signal == SignalType.ON_ERROR) {
        System.err.println("Download failed");
    }
    // Một workflow riêng dọn file .part và trạng thái còn dở.
});
```

Nếu `exchangeToMono(...)` được dùng, hãy **tiêu thụ response body trong publisher được callback trả về**, không giữ một `ClientResponse` rồi cố đọc body sau khi phạm vi đó kết thúc. Các phương thức `exchangeToMono`/`exchangeToFlux` giúp tự release phần body còn lại sau khi publisher kết thúc, nhưng trách nhiệm với **buffer đã chuyển cho consumer tùy biến** vẫn phải theo đúng ownership contract.

**Đừng bắt lỗi rồi trả `Mono.empty()`** nếu tầng trên sẽ hiểu “không có lỗi, file hoàn tất”. Đối với download lớn, lỗi sau khi đã ghi 95% file vẫn là **download chưa thành công**. Không để file được đổi tên sang bản chính thức cho đến khi luồng kết thúc đầy đủ và các điều kiện kiểm tra đều pass.

## 10. JSON khối lớn: phân trang, NDJSON và SSE

Không phải API nào cũng có thể thay đổi thành file download. Đối với dữ liệu nghiệp vụ, lựa chọn format và cấu trúc response quyết định khả năng streaming.

| Kiểu API | Biểu diễn thường thấy | Cách tiêu thụ phù hợp |
| --- | --- | --- |
| JSON object duy nhất, vài KB | `application/json` | `bodyToMono(MyDto.class)` với codec limit nhỏ, validation |
| JSON object duy nhất, 30 MiB | `application/json` | Cân nhắc chia endpoint/field, trả file riêng hoặc tăng limit cục bộ có kiểm soát |
| Mảng JSON nhiều object nhỏ | `application/json` với `[...]` | `bodyToFlux(MyDto.class)` nếu decoder hỗ trợ đọc theo phần tử; đừng `collectList()` |
| NDJSON mỗi dòng một record | `application/x-ndjson` | `bodyToFlux(MyDto.class)` với decoder tương thích và xử lý từng record |
| Server-Sent Events | `text/event-stream` | `bodyToFlux(ServerSentEvent<MyDto>)`, lifecycle và reconnect policy |
| CSV/PDF/ZIP rất lớn | Media type text/binary thích hợp | `bodyToFlux(DataBuffer.class)` và ghi/stream có byte quota |
| Dữ liệu lịch sử hàng triệu bản ghi | Pagination/cursor | Nhiều request nhỏ có retry/backpressure rõ ràng và ngân sách tải |

### Ví dụ NDJSON xử lý từng record

Server gửi các dòng độc lập:

```http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson

{"id":"a1","status":"READY"}
{"id":"a2","status":"READY"}
{"id":"a3","status":"FAILED"}
```

Client:

```java
import org.springframework.http.MediaType;
import reactor.core.publisher.Mono;

record JobEvent(String id, String status) {}

Mono<Void> done = client.get()
        .uri("/v1/jobs/events")
        .accept(MediaType.parseMediaType("application/x-ndjson"))
        .retrieve()
        .bodyToFlux(JobEvent.class)
        .concatMap(event -> persistEventAsync(event))
        .then();
```

Ở ví dụ này `persistEventAsync(...)` là hàm của ứng dụng trả `Mono<Void>`. `concatMap` duy trì thứ tự xử lý và giới hạn mức concurrency tại bước này, nhưng hệ thống vẫn cần cơ chế chống dữ liệu trùng/replay nếu nguồn được kết nối lại. Mỗi dòng quá dài vẫn có thể vượt `maxInMemorySize`; cần giới hạn kích thước **record**, **tổng số record/thời gian** và lỗi dữ liệu sai schema.

### SSE và luồng vô hạn

Với SSE, response có thể chạy hàng giờ; mục tiêu không phải “đợi tải xong rồi collect thành danh sách”. Cần hủy có kiểm soát, retry/reconnect có giới hạn, xử lý event ID, tránh double processing và metric theo mức tải. Đặc biệt, không tăng `maxInMemorySize` để có thể gom toàn bộ SSE stream — một luồng vô hạn không có kích thước cuối để cấp phát trước.

**Tách streaming transport với transaction nghiệp vụ.** Một event đã được phát ra không có nghĩa downstream đã lưu thành công; cần consumer ack/replay semantics tùy hệ thống. Đây là vấn đề tích hợp dịch vụ, không phải chức năng codec tự giải quyết.


## 11. Transport, timeout và nén: những giới hạn nằm ngoài codec

Cấu hình `maxInMemorySize` không đặt trần số connection, không giới hạn file đích và cũng không bảo đảm server trả dữ liệu trong thời gian phù hợp. Với Reactor Netty — một transport thường dùng cùng `WebClient` — cần quản lý thêm connection pool và thời gian chờ.

Ví dụ cấu hình transport và codec theo hai lớp:

```java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("reports-http")
        .maxConnections(40)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .build();

HttpClient netty = HttpClient.create(provider)
        .responseTimeout(Duration.ofSeconds(15));

WebClient reportsClient = WebClient.builder()
        .baseUrl("https://reports.example")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();
```

Đây là **hai nhóm kiểm soát độc lập**:

- `maxConnections` giới hạn số connection mà provider quản lý theo cấu hình transport, **không giới hạn số bytes một response**.
- `pendingAcquireTimeout` giới hạn thời gian request phải chờ có connection rảnh, tránh hàng đợi quá dài.
- `responseTimeout` kiểm soát thời gian đợi phản hồi ở transport theo semantics Reactor Netty, **không phải tuyệt đối tổng thời gian tải hoàn thành một file lớn**.
- `maxInMemorySize` hạn chế buffering tại codec, không phải direct memory của Netty hoặc kích thước file.
- Một logical operation có thể có retry hoặc nhiều call; cần **deadline tổng** ở tầng ứng dụng cho cả chuỗi.

Quản lý lifecycle của `ConnectionProvider`, HTTP client và event-loop resources khi shutdown. Không tạo một provider mới cho từng request tải file, nếu không connection reuse mất tác dụng và khó giới hạn tổng tài nguyên. Nếu ứng dụng đã có cấu hình Reactor Netty/Boot, nên tái sử dụng bean/resource management hiện hữu thay vì tạo hai hệ connection pool không giám sát.

### Giới hạn thời gian tải tổng

Một server có thể gửi vài bytes mỗi giây trong nhiều giờ mà không vi phạm một số dạng read timeout. Với API có SLA, áp deadline cho toàn bộ pipeline:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

// download là Mono<Path> streaming/ghi file từ mục 6.
Mono<Path> boundedDuration = download
        .timeout(Duration.ofMinutes(2));
```

Timeout của Reactor **hủy subscription** khi vượt thời hạn; nó không tự xóa file tạm, không bảo đảm server ngừng gửi ngay tức khắc hoặc rollback một tác vụ nghiệp vụ. Phải kết hợp lifecycle cleanup như mục 9 và chọn deadline dựa trên kích thước file, băng thông thực tế và mục tiêu sản phẩm.

### Nén response có thể làm nổ kích thước sau giải nén

Nếu response gzip được giải nén tự động tại transport/codec, `Content-Length` trên đường truyền có thể phản ánh bản nén trong khi bytes gửi vào decoder hoặc ghi file là dữ liệu đã giải nén. Một file nén vài MB có thể phình ra hàng trăm MB sau giải nén; chỉ kiểm tra header Content-Length không đủ để hạn chế chi phí.

Thiết kế nên giới hạn:

1. Số byte được nhận hoặc ghi thực tế ở tầng phù hợp.
2. Kích thước sau giải nén nếu xử lý nội dung nén.
3. Số record, độ sâu JSON hoặc kích thước từng phần tử theo API contract.
4. Tổng concurrency, duration và tài nguyên lưu trữ.

Không tự ghi `Content-Encoding` hoặc thay đổi chính sách nén mà chưa hiểu connector đang làm transparent decompression. Khi đo metric, phân biệt bytes trên dây với bytes được ứng dụng xử lý.

## 12. Response lỗi cũng có thể rất lớn

Một endpoint báo cáo bình thường trả file 400 MiB nhưng khi lỗi gateway lại trả một trang HTML 30 MiB. Nếu client luôn gọi `retrieve().bodyToMono(String.class)` cho lỗi để ghi log, error path có thể làm tăng memory hoặc ném `DataBufferLimitException`, che mất HTTP status gốc.

Với endpoint tải file, lựa chọn đơn giản là **giữ status rồi bỏ response body lỗi**:

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Mono<Void> checked = reportsClient.get()
        .uri("/v1/exports/42")
        .exchangeToMono(response -> {
            int code = response.statusCode().value();

            if (code >= 400) {
                return response.releaseBody()
                        .then(Mono.error(new RemoteStatusException(code)));
            }
            return response.releaseBody();
        });
```

Trong ví dụ, `RemoteStatusException` là exception của ứng dụng có constructor nhận `int status`; code tập trung vào cách **bỏ body**, chưa phải đoạn xử lý download. Với API thật, status 3xx, 204, 206 và headers cần được diễn giải theo contract. Dùng `releaseBody()` để giải phóng response không cần đọc; đừng chỉ return `Mono.error(...)` mà bỏ quên body trong những code path tự quản lý response.

### Khi cần đọc một error body ngắn

Một API có thể cung cấp `application/problem+json` với mã lỗi ổn định. Khi ấy nên quy định giới hạn hợp đồng và đọc có kiểm soát, ví dụ chấp nhận tối đa 8 KiB bytes cho error payload. Nếu upstream vượt quota, ưu tiên trả thông tin **HTTP status + category** thay vì cố giải mã toàn bộ.

Có thể dùng `DataBufferUtils.join(body, 8 * 1024)` nếu thật sự cần gom error body có trần, rồi release buffer sau khi parse. Dữ liệu có thể bị nén hoặc chứa PII/token; không đưa raw body vào log. Với `retrieve()`, đường xử lý lỗi mặc định có thể tạo `WebClientResponseException` chứa error body; nếu cần policy giới hạn cụ thể, sử dụng `onStatus(...)`/`exchangeToMono(...)` thích hợp để kiểm soát.

**Đừng dùng lỗi codec để quyết định retry tự động.** Một API gửi lại đúng cùng một body lớn sẽ lại vượt codec limit. Với request có side effect, mất response sau khi server đã xử lý còn có thể khiến retry tạo thao tác trùng; phải kết hợp idempotency key và status lookup được server hỗ trợ.

## 13. Quan sát kích thước, thời gian và bộ nhớ

Một dashboard chỉ hiển thị `WebClient request count` và HTTP status không đủ để thấy bottleneck khi nhận dữ liệu lớn. Nên đo theo các trục sau:

| Nhóm metric | Gợi ý | Mục đích |
| --- | --- | --- |
| HTTP attempt | Method, route template, response status hoặc failure category | Phân biệt gateway lỗi, HTTP codec lỗi và transport lỗi |
| Body bytes | Số byte thực nhận, số byte ghi file, kích thước cuối | Xác định file tăng bất thường và quota |
| Thời gian | Connect/acquire, TTFB, tổng download, thời gian lưu xuống đĩa | Tìm bottleneck nằm ở network hay storage |
| Reactor Netty | Active/idle/pending connections, event-loop latency | Chẩn đoán pool và I/O |
| Bộ nhớ | Heap used, GC pause, direct/native memory (nếu có instrumentation) | Phân biệt aggregation, collection leak và pooled buffer leak |
| Codec | Số `DataBufferLimitException` theo endpoint | Phát hiện endpoint vượt hợp đồng kích thước |
| Reactive pipeline | Backpressure, số item/giây, concurrency và buffered elements | Phát hiện `collectList`/buffer không giới hạn |
| Download lifecycle | In progress, complete, cancelled, error, số file tạm quá hạn | Không để file dở bị hiểu là thành công |
| Business operation | Correlation ID, operation ID, số retry/reconciliation | Kết nối lỗi truyền tải với kết quả nghiệp vụ |

Dùng nhãn metric ổn định như tên dependency, route template, loại lỗi; **không dùng URL chứa ID ngẫu nhiên hay operation ID làm nhãn**, vì cardinality cao làm tăng tải hệ thống đo. Với log/traces, có thể giữ correlation ID và attempt ID sau khi bảo vệ dữ liệu nhạy cảm. Không log toàn bộ bytes của file, payload JSON, token, cookies hay dữ liệu cá nhân.

### Ba cách diễn giải sai cần tránh

- **“HTTP 200 nghĩa là download thành công.”** Nếu response bị ngắt khi đọc body, codec/parser/ghi file có thể thất bại sau khi đã nhận status 200.
- **“Không còn DataBufferLimitException nghĩa là đã hết nguy cơ OOM.”** `collectList()`, cache trong ứng dụng, direct memory leak và concurrency vẫn có thể gây OOM.
- **“Tăng memory limit thì server sẽ nhanh hơn.”** Tăng trần buffering chỉ cho phép gom nhiều bytes hơn; không thay đổi băng thông, thời gian phản hồi hay năng lực upstream.

Với request POST tạo một báo cáo ở upstream, nếu `202 Accepted` trả operation ID, trạng thái nghiệp vụ có thể là PENDING; việc tải file chỉ nên bắt đầu khi status API xác nhận artifact sẵn sàng. Mất response khi tạo job có thể để lại trạng thái UNKNOWN và cần idempotency/reconciliation. **Tách việc tạo job khỏi việc tải nội dung** giúp quản lý retry và tài nguyên rõ ràng hơn.


## 14. Kiểm thử giới hạn codec, DataBuffer và mạng bất thường

Kiểm thử cần chứng minh hai điều khác nhau: **aggregation vượt giới hạn sẽ bị từ chối**, còn **streaming bytes theo chunk có thể xử lý response lớn hơn giới hạn codec**, miễn consumer giải phóng buffer và có quota riêng. Dùng local HTTP server như MockWebServer hoặc WireMock để kiểm tra đường mạng, và Reactor `StepVerifier` để kiểm tra các toán tử `DataBuffer`.

### JUnit + MockWebServer: aggregation lỗi, streaming thành công

Ví dụ cho Spring WebFlux 6.x, MockWebServer 4.x và JUnit Jupiter:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;

class WebClientLargeBodyTest {
    @Test
    void aggregateFailsButStreamingCountsBytes() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            String payload = "a".repeat(700_000);
            server.enqueue(new MockResponse()
                    .addHeader("Content-Type", "text/plain")
                    .setBody(payload));
            server.enqueue(new MockResponse()
                    .addHeader("Content-Type", "text/plain")
                    .setBody(payload));
            server.start();

            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .codecs(configurer -> configurer.defaultCodecs()
                            .maxInMemorySize(64 * 1024))
                    .build();

            assertThrows(DataBufferLimitException.class,
                    () -> client.get().uri("/large").retrieve()
                            .bodyToMono(String.class)
                            .block(Duration.ofSeconds(5)));

            Long total = client.get().uri("/large").retrieve()
                    .bodyToFlux(DataBuffer.class)
                    .map(buffer -> {
                        try {
                            return (long) buffer.readableByteCount();
                        } finally {
                            // Consumer nhận buffer rồi giải phóng ngay.
                            DataBufferUtils.release(buffer);
                        }
                    })
                    .reduce(0L, Long::sum)
                    .block(Duration.ofSeconds(5));

            assertEquals(700_000L, total);
            assertEquals(2, server.getRequestCount());
        }
    }
}
```

`block(...)` trong ví dụ chỉ được dùng tại ranh giới **JUnit**, không phải trong Netty event-loop của ứng dụng reactive. Test cho thấy stream có thể đọc dữ liệu vượt 64 KiB mà không sử dụng cơ chế gom toàn bộ `String`; **nó chưa chứng minh** quota tổng, cleanup file, timeout hoặc cancellation. Một số phiên bản có thể bọc exception từ decoder; khi ấy test cần kiểm tra cause thay vì chỉ lớp lỗi ngoài cùng.

### Test `DataBufferUtils.join` có giới hạn

```java
import org.junit.jupiter.api.Test;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class BoundedJoinTest {
    @Test
    void rejectsSevenBytesWithFiveByteLimit() {
        var factory = new DefaultDataBufferFactory();
        DataBuffer first = factory.wrap(new byte[3]);
        DataBuffer second = factory.wrap(new byte[4]);

        StepVerifier.create(DataBufferUtils.join(
                        Flux.just(first, second), 5))
                .expectError(DataBufferLimitException.class)
                .verify();
    }
}
```

Khi tổng 7 byte vượt `maxByteCount=5`, thao tác join phải báo lỗi. Với buffer pooled, cần bổ sung test chứng minh các tham chiếu được giải phóng cả khi lỗi/hủy; ở đây dùng unpooled factory cho test logic giới hạn.

### Ma trận kiểm thử bắt buộc

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Body text 512 KiB, codec 64 KiB, `bodyToMono(String.class)` | Bị từ chối bởi giới hạn buffer |
| Cùng body qua `bodyToFlux(DataBuffer.class)` | Có thể đọc theo chunk và release buffer |
| JSON array rất dài, mỗi item nhỏ | Xử lý lần lượt; không vô tình `collectList()` |
| Một JSON item lớn hơn codec limit | Vẫn bị chặn ở bước giải mã phần tử |
| `Content-Length` vượt quota | Từ chối sớm, giải phóng response |
| Response chunked không có Content-Length | Quota theo byte thực nhận vẫn hoạt động |
| Gzip giải nén lớn bất thường | Hạn chế kích thước sau giải nén và lưu trữ |
| HTTP error trả HTML rất lớn | Không gom error body; giữ status |
| HTTP 200 nhưng socket đóng giữa body | Download thất bại, không publish file dở |
| Cancel subscription | Buffer/connection được giải phóng; file tạm được dọn |
| Nhiều tải đồng thời | Giới hạn concurrency, connection pool, disk quota |
| Server gửi stream chậm kéo dài | Deadline tổng ngắt công việc |
| POST tạo job bị mất response | Idempotency và đối soát ngăn tạo job trùng |

MockRestServiceServer thích hợp cho kiểm thử status và codec trong Spring, nhưng **truncated response, slow socket, connection pooling và cancellation** cần integration test với server HTTP thật hoặc proxy fault injection. Thử nhiều request song song và kiểm tra việc giải phóng tài nguyên, không chỉ assert status.

## 15. Tình huống thực hành: xuất báo cáo hai gigabyte

Hệ thống cho phép tải báo cáo doanh thu tới **2 GiB**, với 20 người tải đồng thời. API ban đầu trả một JSON array hàng triệu giao dịch; client sử dụng:

```java
Mono<List<SaleDto>> allSales = webClient.get()
        .uri("/reports/monthly")
        .retrieve()
        .bodyToFlux(SaleDto.class)
        .collectList();
```

Team tăng `maxInMemorySize` từ 256 KiB lên 256 MiB. Một số request hết lỗi `DataBufferLimitException`, nhưng heap tăng mạnh và nhiều lượt tải timeout.

### Phân tích

1. `maxInMemorySize` giới hạn buffering của decoder, không ngăn `collectList()` giữ hàng triệu `SaleDto`.
2. Với 20 lượt tải, bộ nhớ và connection có thể vượt tài nguyên dù một lần test đơn lẻ chạy được.
3. Nếu upstream trả **một object lớn duy nhất**, đổi thành `bodyToFlux(SaleDto.class)` không tự chia object thành nhiều đơn vị hợp lệ.
4. HTTP 200 không xác nhận toàn bộ file đã được ghi và checksum hợp lệ.
5. Nếu `POST /reports` là lệnh tạo job, timeout có thể xảy ra sau khi server đã tạo job; tự gửi lại với operation ID mới gây tác dụng phụ trùng.

### Thiết kế cải tiến

- Đổi API sang phân trang, NDJSON hoặc endpoint trả CSV/ZIP theo stream; tách tạo job và tải artifact.
- Nếu là binary, dùng `Flux<DataBuffer>` ghi vào file tạm, giới hạn **bytes thực nhận**, deadline và số download đồng thời.
- Nếu là records, dùng `bodyToFlux(SaleDto.class)` và xử lý tuần tự/theo batch có giới hạn thay vì `collectList()`.
- Giữ `maxInMemorySize` đủ cho **một đơn vị JSON hợp lệ**, không nâng theo tổng file 2 GiB.
- Theo dõi heap, direct memory, disk quota, pool Netty, p95/p99 download time và tỷ lệ bị hủy.
- Chỉ đổi tên file tạm sang file chính khi body đã hoàn tất và được kiểm tra; xóa file dở khi lỗi/hủy.
- Với lệnh tạo báo cáo có side effect, lưu operation ID/idempotency key và tra cứu trạng thái trước khi retry khi kết quả chưa xác định.

### Câu hỏi tự kiểm tra

1. Vì sao `bodyToFlux(DataBuffer.class)` không giới hạn tổng response ở `maxInMemorySize`?
2. `DataBufferLimitException` khác `OutOfMemoryError` thế nào?
3. Vì sao `bodyToFlux(SaleDto.class).collectList()` vẫn có thể dùng hàng GB heap?
4. Khi tự tiêu thụ pooled `DataBuffer`, ai chịu trách nhiệm release?
5. Vì sao không nên release buffer trước khi thao tác ghi bất đồng bộ hoàn tất?
6. Nếu Content-Length vắng mặt hoặc sai, quota phải căn cứ vào đâu?
7. Vì sao gzip có thể khiến kích thước trong bộ nhớ lớn hơn kích thước trên dây?
8. Khi download bị cancel, file `.part` đã có 95% bytes có được xem là thành công không?
9. `maxConnections` và `maxInMemorySize` kiểm soát hai tài nguyên nào?
10. `202 Accepted` có xác nhận artifact cuối đã sẵn sàng chưa?

**Đáp án gợi ý:** (1) Flux phát từng chunk; cần giới hạn bytes riêng. (2) Một bên là giới hạn codec, bên kia là JVM hết bộ nhớ thực. (3) `collectList` gom các DTO. (4) Consumer hoặc utility nắm ownership theo API contract. (5) Writer còn cần bytes. (6) Đếm bytes thực nhận. (7) Dữ liệu giải nén có thể phình lớn. (8) Không, phải cleanup. (9) Connection pool và bộ nhớ buffering của codec. (10) Không, cần tra cứu trạng thái job.

## 16. Checklist vận hành và tham khảo

- [ ] Phân biệt `maxInMemorySize`, quota tổng body, heap, direct memory và connection pool.
- [ ] Không tự nâng codec limit quá lớn khi tải file hoặc gom danh sách vô hạn.
- [ ] Với response nhỏ, chọn `bodyToMono(Dto.class)`; với phần tử độc lập, dùng `bodyToFlux(Dto.class)` mà không `collectList()` thiếu kiểm soát.
- [ ] Với file lớn, dùng `bodyToFlux(DataBuffer.class)`, xử lý streaming và vòng đời buffer rõ ràng.
- [ ] Kiểm tra ownership, release, cancellation và `doOnDiscard` khi tự xử lý pooled `DataBuffer`.
- [ ] Khi cần gom, dùng `DataBufferUtils.join` có `maxByteCount` và release kết quả.
- [ ] Giới hạn bytes thực nhận, bao gồm trường hợp không có Content-Length và gzip nở dữ liệu.
- [ ] Có file tạm, quota, checksum nếu hợp đồng hỗ trợ và cleanup khi lỗi/cancel.
- [ ] Cấu hình độc lập codec, connection pool, timeout và deadline tổng.
- [ ] Không gọi `block()` hoặc chạy file I/O blocking trực tiếp trên Netty event-loop.
- [ ] Xử lý error body với giới hạn nhỏ, không biến lỗi codec thành retry vô hạn.
- [ ] Phân loại lỗi HTTP, lỗi decode, lỗi transport và lỗi ghi file.
- [ ] Với POST có side effect, timeout hoặc mất response có thể là UNKNOWN; dùng idempotency/reconciliation.
- [ ] Theo dõi kích thước download, heap, direct memory, DataBufferLimitException, connection và file tạm quá hạn.
- [ ] Kiểm thử aggregation vượt limit, streaming, byte quota, chunked, gzip, socket reset, cancellation và concurrency.

### Tài liệu tham khảo

- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — xử lý request/response, codec và error handling.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html) — cấu hình codec và connector.
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html) — pooled buffers, `DataBuffer`, `join`, `release`.
- [Spring Framework — DataBufferUtils Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html) — overload `write`, `join`, `release` và ownership.
- [Spring Framework — DataBufferLimitException Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/io/buffer/DataBufferLimitException.html) — buffer limit exception.
- [Project Reactor Reference Guide](https://projectreactor.io/docs/core/release/reference/) — backpressure, cancellation và scheduling.
- [Reactor Netty HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — pool, timeout và I/O resources.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — content encoding, status và HTTP response.

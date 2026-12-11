# bodyToMono, bodyToFlux và kiểu dữ liệu generic

## 1. Bối cảnh và mục tiêu

Một HTTP client tích hợp dịch vụ cần hiểu **hình dạng dữ liệu của response** trước khi quyết định cách giải mã. API Tồn kho có thể trả một đối tượng:

```json
{"sku":"SKU-42","available":8}
```

Một API khác trả cả danh sách:

```json
[
  {"sku":"SKU-42","available":8},
  {"sku":"SKU-43","available":3}
]
```

Hoặc trả một cấu trúc có dữ liệu và metadata:

```json
{
  "data": [{"sku":"SKU-42","available":8}],
  "requestId": "req-77",
  "nextCursor": "cursor-2"
}
```

Nếu chọn sai kiểu đích, ứng dụng có thể nhận lỗi giải mã, làm mất metadata phân trang hoặc tệ hơn: mất thông tin kiểu phần tử do **Java type erasure**. Trong WebClient, hai lựa chọn quen thuộc là **`bodyToMono(...)`** và **`bodyToFlux(...)`**. Khi dữ liệu có dạng `List<Stock>` hay `ApiEnvelope<List<Stock>>`, phải chú ý **`ParameterizedTypeReference`**.

Bài học thuộc chương **Spring WebClient** của module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, hướng đến thiết kế HTTP client tin cậy: từ URI, headers, phương thức, response đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử tình huống mạng bất thường.

Sau bài học, bạn có thể:

- Chọn `Mono<T>`, `Mono<List<T>>` hoặc `Flux<T>` đúng theo contract HTTP và cách tiêu thụ dữ liệu.
- Giải mã response generic lồng nhau bằng `ParameterizedTypeReference<T>` thay vì dùng `List.class` rồi ép kiểu không an toàn.
- Hiểu **khi nào HTTP request thực sự bắt đầu**, khi nào body được tiêu thụ, và tác động của subscription/cancellation.
- Phân biệt giải mã JSON array, NDJSON và Server-Sent Events (SSE), kể cả giới hạn backpressure và bộ nhớ.
- Giữ status, headers, xử lý error body, timeout và retry theo hợp đồng thay vì chỉ “lấy được DTO”.
- Viết kiểm thử cho JSON object, collection generic, 204/404/429, body sai định dạng, streaming và hủy.

> **Phạm vi:** Ví dụ sử dụng Java 17+, Spring WebFlux/WebClient và Reactor. Các API như `ParameterizedTypeReference`, `retrieve()`, `exchangeToMono()` và `exchangeToFlux()` có mặt trong các dòng Spring hiện đại; kiểm tra phiên bản Spring/Jackson/Reactor Netty đang dùng khi triển khai. URL ví dụ là địa chỉ minh họa, không phải API đang hoạt động.

## 2. Mô hình của WebClient: reactive Publisher chứ không phải DTO tức thì

`WebClient` cung cấp API HTTP client reactive. Một lời gọi:

```java
Mono<Stock> result = webClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(Stock.class);
```

**Không trả ngay một `Stock`.** Nó xây một publisher `Mono<Stock>` biểu diễn quá trình gửi HTTP request, nhận response và giải mã body **khi có subscription**.

| Kiểu Reactor | Số phần tử tối đa | Phù hợp |
| --- | --- | --- |
| `Mono<T>` | 0 hoặc 1 | Một DTO, một wrapper, một danh sách, hoặc không có body |
| `Flux<T>` | 0 đến nhiều | Nhiều phần tử, có thể xử lý dần hoặc streaming |
| `Mono<List<T>>` | Một giá trị là danh sách (hoặc không có) | API trả một JSON array cần xử lý như một collection đầy đủ |
| `Mono<ResponseEntity<T>>` | Một response có status, headers và body | Cần metadata HTTP ngoài DTO |
| `Flux<DataBuffer>` | Nhiều khối byte | Streaming byte-level với quản lý buffer và backpressure chuyên biệt |

Sơ đồ:

```mermaid
flowchart TD
    A["Định nghĩa lời gọi WebClient"] --> B["Mono / Flux (publisher)"]
    B --> C["Subscriber đăng ký"]
    C --> D["HTTP request được gửi"]
    D --> E["Status + headers + response body"]
    E --> F["Codec giải mã dữ liệu"]
    F --> G["onNext: DTO hoặc phần tử"]
    F --> H["onComplete: kết thúc"]
    F --> I["onError: thất bại"]
```

**Lưu ý:** publisher của WebClient thường mang tính *cold*: mỗi subscription riêng có thể thực hiện **một HTTP request mới**. Gọi `subscribe()` hai lần hay dùng `retry()` có thể khiến server nhận nhiều request; cần thiết kế idempotency và số attempt, đặc biệt với POST.

### 2.1. Những việc Mono/Flux không tự làm

Mono/Flux **không tự chứng minh** dữ liệu hợp lệ về nghiệp vụ, không tự bảo vệ request ghi khỏi tác dụng phụ trùng, không tự cung cấp cache bền vững và không bảo đảm mọi đoạn code chạy trên thread tùy ý. I/O reactive không đồng nghĩa mọi phép tính sau đó là non-blocking.

## 3. Chọn kiểu theo response contract

| Response HTTP body | Media type thường gặp | Cách đọc đề xuất | Kết quả |
| --- | --- | --- | --- |
| Một JSON object | `application/json` | `bodyToMono(Stock.class)` | `Mono<Stock>` |
| Một JSON array | `application/json` | `bodyToMono(new ParameterizedTypeReference<List<Stock>>() {})` | `Mono<List<Stock>>` |
| JSON array muốn xử lý từng phần tử | `application/json` | `bodyToFlux(Stock.class)` | `Flux<Stock>` |
| Một wrapper chứa `List<Stock>` | `application/json` | `bodyToMono(new ParameterizedTypeReference<ApiEnvelope<List<Stock>>>() {})` | `Mono<ApiEnvelope<List<Stock>>>` |
| Nhiều JSON object, một object/dòng | `application/x-ndjson` | `bodyToFlux(Stock.class)` | `Flux<Stock>` |
| Luồng sự kiện SSE | `text/event-stream` | `bodyToFlux(ServerSentEvent<StockEvent>)` hoặc kiểu data phù hợp | `Flux<...>` |
| `204 No Content` | Không có body | `bodyToMono(Void.class)` / `toBodilessEntity()` | Mono rỗng hoặc entity không body |
| File nhị phân lớn | `application/octet-stream` | DataBuffer/file streaming theo contract | Không ép toàn bộ file vào một `String` |

**Không lựa chọn `Flux` chỉ vì JSON có nhiều dấu ngoặc nhọn**. Một JSON object có thể chứa mảng lồng nhau, còn một JSON array có thể đọc thành **một** `List<T>`. Lựa chọn còn phụ thuộc việc ứng dụng cần toàn bộ danh sách, metadata phân trang hay muốn xử lý phần tử dần.

## 4. Ví dụ nền tảng: một đối tượng với bodyToMono

Định nghĩa DTO:

```java
public record Stock(String sku, int available) {}
```

Tạo client dùng lại:

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient inventoryApi = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .defaultHeader("Accept", "application/json")
        .build();

Mono<Stock> stockMono = inventoryApi.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .bodyToMono(Stock.class);
```

Khi subscription xảy ra, WebClient gửi GET và chọn codec thích hợp theo response. Với `200` và JSON object đúng contract, publisher phát ra `Stock` rồi hoàn tất.

**Cần chú ý:**

1. `bodyToMono(Stock.class)` yêu cầu Jackson hoặc codec thích hợp cho JSON. Nếu không có codec, media type sai hoặc body trái schema, có thể phát sinh lỗi codec/decoding.
2. `bodyToMono` **không tự validate quy tắc nghiệp vụ** như `available >= 0`; cần bước kiểm tra riêng.
3. Nếu body rỗng hợp lệ, Mono có thể hoàn tất **không phát phần tử**, không có nghĩa Java nhận một `Stock` với các field `null`.
4. Trong pipeline reactive, trả `Mono<Stock>` cho caller/framework; không gọi `block()` trên event-loop chỉ để biến thành đối tượng đồng bộ.

### 4.1. Kiểm tra dữ liệu nghiệp vụ

```java
Mono<Stock> validated = stockMono.map(stock -> {
    if (stock.sku() == null || stock.sku().isBlank()
            || stock.available() < 0) {
        throw new IllegalArgumentException(
                "Inventory API trả dữ liệu trái hợp đồng");
    }
    return stock;
});
```

Lỗi validation ở trên là **lỗi dữ liệu/contract** dù server trả status `200`. Không gom nó vào nhóm “HTTP 500” hoặc lỗi kết nối.

## 5. Một JSON array: Mono<List<T>> hay Flux<T>?

Giả sử endpoint trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

[{"sku":"SKU-42","available":8},{"sku":"SKU-43","available":3}]
```

### 5.1. Muốn cả danh sách: Mono<List<Stock>>

```java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import reactor.core.publisher.Mono;

ParameterizedTypeReference<List<Stock>> stockListType =
        new ParameterizedTypeReference<List<Stock>>() {};

Mono<List<Stock>> stockListMono = inventoryApi.get()
        .uri("/v1/stocks")
        .retrieve()
        .bodyToMono(stockListType);
```

Kết quả là **một** giá trị `List<Stock>`. Thuận tiện khi cần kiểm tra kích thước, tổng hợp toàn bộ hoặc chuyển cho một thuật toán nhận collection. Tuy nhiên phải để ý **kích thước JSON và giới hạn bộ nhớ**.

### 5.2. Muốn xử lý từng item: Flux<Stock>

```java
import reactor.core.publisher.Flux;

Flux<Stock> stocks = inventoryApi.get()
        .uri("/v1/stocks")
        .retrieve()
        .bodyToFlux(Stock.class);

Flux<String> skuStream = stocks
        .filter(stock -> stock.available() > 0)
        .map(Stock::sku);
```

Với codec Jackson phù hợp, `Flux<Stock>` có thể phát các phần tử trong JSON array lần lượt, thay vì phải tạo một `List<Stock>` đầy đủ ở tầng ứng dụng. Tuy nhiên **không có bảo đảm mọi proxy/server/codec đều chuyển từng phần tử đến tức thì**; một hệ thống trung gian có thể buffer cả response trước khi gửi. Không suy ra “zero-copy” hoặc bộ nhớ luôn hằng số chỉ vì kiểu trả về là `Flux`.

### 5.3. Chuyển Flux thành List bằng collectList

```java
Mono<List<Stock>> collected = inventoryApi.get()
        .uri("/v1/stocks")
        .retrieve()
        .bodyToFlux(Stock.class)
        .collectList();
```

`collectList()` **tích lũy tất cả phần tử cho đến khi Flux hoàn tất**. Nó tiện cho danh sách hữu hạn, nhưng nếu response là **SSE/NDJSON kéo dài vô hạn**, publisher có thể không hoàn tất và bộ nhớ cứ tăng. Muốn giới hạn số item, áp dụng điều kiện dừng (`take(n)`), kích thước tổng và chính sách timeout tương ứng.

## 6. Java type erasure: vì sao List.class không đủ?

Java generic được xóa một phần thông tin ở runtime (**type erasure**). `List.class` chỉ đại diện cho class thô của `List`, không mang thông tin phần tử `Stock`.

Ví dụ không nên dùng:

```java
// Không giữ được kiểu Stock tại điểm giải mã.
Mono<List> rawList = inventoryApi.get()
        .uri("/v1/stocks")
        .retrieve()
        .bodyToMono(List.class);
```

Với JSON thông thường, các phần tử có thể trở thành `Map` như `LinkedHashMap`, không phải `Stock`. Ép kiểu:

```java
// SAI: generic cast không biến Map thành Stock.
@SuppressWarnings("unchecked")
List<Stock> stocks = (List<Stock>) rawList.block();
Stock first = stocks.get(0); // Có nguy cơ ClassCastException.
```

`ParameterizedTypeReference<List<Stock>>` lưu **Type** có generic arguments cho hệ thống codec:

```java
ParameterizedTypeReference<List<Stock>> type =
        new ParameterizedTypeReference<>() {};

Mono<List<Stock>> correct = inventoryApi.get()
        .uri("/v1/stocks")
        .retrieve()
        .bodyToMono(type);
```

Trong Java 17, kiểu của biến giúp suy luận tham số generic của anonymous subclass trong ví dụ. Nếu codebase khó đọc hoặc compiler/version không suy luận như mong muốn, khai báo tường minh `new ParameterizedTypeReference<List<Stock>>() {}`.

**Không dùng `Class<List<Stock>>`:** Java không có class token đại diện trực tiếp cho tham số `Stock` bên trong `List`. `Class<T>` phù hợp với `Stock.class`; `ParameterizedTypeReference<T>` phù hợp với `List<Stock>`, `Map<String, Stock>` hoặc wrapper generic.

## 7. Wrapper generic: ApiEnvelope<List<Stock>>

Nhiều API chuẩn hóa response:

```json
{
  "data": [
    {"sku":"SKU-42","available":8},
    {"sku":"SKU-43","available":3}
  ],
  "requestId": "req-77",
  "nextCursor": "cursor-2"
}
```

DTO:

```java
import java.util.List;

public record ApiEnvelope<T>(
        T data,
        String requestId,
        String nextCursor) {}

public record Stock(String sku, int available) {}
```

Giải mã đủ kiểu lồng nhau:

```java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import reactor.core.publisher.Mono;

ParameterizedTypeReference<ApiEnvelope<List<Stock>>> envelopeType =
        new ParameterizedTypeReference<
                ApiEnvelope<List<Stock>>>() {};

Mono<ApiEnvelope<List<Stock>>> page = inventoryApi.get()
        .uri("/v1/stocks?pageSize={size}", 20)
        .retrieve()
        .bodyToMono(envelopeType);

Mono<List<Stock>> values = page.map(ApiEnvelope::data);
```

Vì **`data` là `List<Stock>`**, code không phải ép từng phần tử từ `LinkedHashMap`. Đồng thời, giữ được `requestId` và `nextCursor` cho phân trang/quan sát.

### 7.1. Phân trang không giống streaming một response

Một API trả `nextCursor` yêu cầu caller **gửi request HTTP mới** để lấy trang tiếp theo. `bodyToFlux(Stock.class)` không tự đi theo cursor. Nếu muốn biến nhiều trang thành một Flux, phải thiết kế orchestration rõ:

```text
GET /v1/stocks?cursor=...
       -> ApiEnvelope<List<Stock>>
       -> đọc nextCursor
       -> request trang tiếp theo (nếu có)
       -> phát phần tử cho consumer
```

Cần giới hạn số trang, kiểm tra cursor lặp, timeout tổng thể và xử lý lỗi giữa chừng. Không nhầm **Flux phát nhiều phần tử trong cùng HTTP response** với **Flux được tạo từ nhiều HTTP request phân trang**.

## 8. Kiểu generic lồng nhau khác: Map<String, List<Stock>>

Đối với response nhóm theo kho:

```json
{
  "HCM": [{"sku":"SKU-42","available":8}],
  "HAN": [{"sku":"SKU-42","available":5}]
}
```

Sử dụng:

```java
import java.util.List;
import java.util.Map;
import org.springframework.core.ParameterizedTypeReference;
import reactor.core.publisher.Mono;

ParameterizedTypeReference<Map<String, List<Stock>>> groupedType =
        new ParameterizedTypeReference<
                Map<String, List<Stock>>>() {};

Mono<Map<String, List<Stock>>> byWarehouse = inventoryApi.get()
        .uri("/v1/stocks/grouped")
        .retrieve()
        .bodyToMono(groupedType);
```

`ParameterizedTypeReference` giúp giữ cấu trúc generic nhưng **không xác nhận bản chất nghiệp vụ của keys**. Ứng dụng vẫn phải validate mã kho, SKU, số lượng và những trường bắt buộc.

## 9. bodyToFlux cũng có overload cho kiểu generic

Không phải Flux lúc nào cũng chứa một DTO class thông thường. Giả sử response là NDJSON, mỗi dòng là một event có payload generic:

```json
{"eventType":"STOCK_CHANGED","payload":{"sku":"SKU-42","available":9}}
{"eventType":"STOCK_CHANGED","payload":{"sku":"SKU-43","available":2}}
```

Định nghĩa:

```java
public record StockEvent(String eventType, Stock payload) {}
public record EventEnvelope<T>(String eventType, T payload) {}
```

Đọc những phần tử generic:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import reactor.core.publisher.Flux;

ParameterizedTypeReference<EventEnvelope<Stock>> eventType =
        new ParameterizedTypeReference<EventEnvelope<Stock>>() {};

Flux<EventEnvelope<Stock>> changes = inventoryApi.get()
        .uri("/v1/stocks/changes")
        .accept(MediaType.APPLICATION_NDJSON)
        .retrieve()
        .bodyToFlux(eventType);
```

Contract phải quy định endpoint trả **`application/x-ndjson`** (hoặc media type tương ứng được Spring codec hỗ trợ). Đây là ví dụ về **nhiều JSON value nối tiếp nhau**, không phải một JSON array. Nếu server trả JSON array như `application/json`, `bodyToFlux(Stock.class)` có thể vẫn giải mã từng phần tử, nhưng semantics streaming trên đường truyền và buffering ở trung gian có thể khác.

## 10. NDJSON, JSON array và SSE không phải cùng một thứ

| Định dạng | Ví dụ trên wire | Thường dùng | Những rủi ro |
| --- | --- | --- | --- |
| JSON object | `{"sku":"SKU-42"}` | Một DTO | Body sai schema/media type |
| JSON array | `[{"sku":"SKU-42"}, ...]` | Một danh sách hữu hạn | Mảng quá lớn hoặc server/proxy buffer hết |
| NDJSON | Mỗi dòng là một JSON object riêng | Dòng dữ liệu liên tục hoặc lô lớn | Decoder/line framing, consumer chậm, stream không kết thúc |
| SSE | `data: {...}` với khung sự kiện SSE | Theo dõi sự kiện server-to-client | Reconnect, event ID, heartbeat, duplicate delivery |

**NDJSON** thường là những JSON value phân tách bằng newline; **SSE** có cú pháp `event:`, `id:`, `data:` và dấu xuống dòng để kết thúc sự kiện. Không dùng `bodyToFlux(Stock.class)` trên `text/event-stream` rồi giả định tự diễn giải toàn bộ event metadata (`id`, `event`). Nếu cần metadata SSE, dùng kiểu `ServerSentEvent<T>`.

### 10.1. Luồng có thể chưa kết thúc

Với endpoint stream vô hạn, `Flux<T>` có thể chỉ phát `onNext` đều đặn mà **không phát `onComplete`** trong thời gian ứng dụng còn đăng ký. Những toán tử như `collectList()` hoặc `blockLast()` khi không có giới hạn có thể giữ request mở quá lâu. Phải có điều kiện dừng/hủy, timeout hoặc chính sách reconnect và checkpoint theo contract.

## 11. SSE: đọc dữ liệu và metadata bằng ServerSentEvent<T>

Ví dụ response có SSE:

```text
event: stock-change
id: evt-1001
data: {"sku":"SKU-42","available":10}

event: stock-change
id: evt-1002
data: {"sku":"SKU-43","available":4}

```

Để giữ `id` và `event`:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;

ParameterizedTypeReference<ServerSentEvent<Stock>> sseType =
        new ParameterizedTypeReference<ServerSentEvent<Stock>>() {};

Flux<ServerSentEvent<Stock>> events = inventoryApi.get()
        .uri("/v1/stocks/events")
        .accept(MediaType.TEXT_EVENT_STREAM)
        .retrieve()
        .bodyToFlux(sseType);

Flux<Stock> dataOnly = events.<Stock>handle((event, sink) -> {
    Stock value = event.data();
    if (value != null) {
        sink.next(value);
    }
});
```

`data()` có thể `null`, ví dụ heartbeat hoặc comment event. Vì Reactor không cho phát `null` qua `onNext`, ví dụ dùng `handle` để **chỉ phát giá trị khác null** (không dùng `map(...).filter(nonNull)`, vì `map` đã lỗi khi trả null). Nếu ứng dụng cần resume sau mất kết nối, quản lý `id` và gửi `Last-Event-ID` **theo hợp đồng server**, không mặc định WebClient tự quản lý checkpoint/deduplication cho mọi API.

Không đưa `retryWhen(...)` vào SSE một cách mù quáng: reconnect có thể phát lại sự kiện, làm nghiệp vụ xử lý trùng. Thiết kế **event ID, checkpoint, deduplication và lịch reconnect** theo contract.

## 12. Mono/Flux và trạng thái HTTP: retrieve không chỉ là decode

Với `retrieve()`, WebClient **mặc định coi response 4xx/5xx là lỗi** và chuyển thành tín hiệu `onError`, thường với ngoại lệ `WebClientResponseException` thích hợp. Điều đó có nghĩa:

```java
Mono<Stock> stock = inventoryApi.get()
        .uri("/v1/stocks/{sku}", "MISSING")
        .retrieve()
        .bodyToMono(Stock.class);
```

Nếu server trả `404` với body lỗi, `stock` **không phát một `Stock`** chứa error JSON; nó thường phát `onError` theo chính sách mặc định.

Đừng nhầm các loại thất bại:

| Tình huống | Kết quả reactive có thể quan sát | Cách phân loại |
| --- | --- | --- |
| `200` + JSON hợp lệ | `onNext(Stock)` rồi `onComplete` | HTTP thành công, tiếp tục validate nghiệp vụ |
| `204` không body | `onComplete` không `onNext` | Response hợp lệ nhưng không có payload |
| `404`, `429`, `503` | `onError(WebClientResponseException...)` theo mặc định | Có HTTP status/headers và có thể error body |
| DNS/TLS/connect thất bại | `onError` với request/transport exception | Không có HTTP status thực nhận |
| `200` + JSON sai | `onError` khi decode, hoặc validation stage lỗi | Lỗi decoder/contract |
| `200` nhưng body bị ngắt | `onError` khi đọc body | Không coi response đã hoàn thành |

**`bodyToMono`/`bodyToFlux` không xác thực dữ liệu theo quy tắc nghiệp vụ** và không tự biến một response 2xx thành đúng chỉ vì parser hoàn tất.

## 13. onStatus: đọc error body và tạo lỗi có cấu trúc

`WebClient.ResponseSpec.onStatus(...)` cho phép chuyển một status thành ngoại lệ ứng dụng. Ví dụ xử lý riêng `429`:

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class RateLimitedException extends RuntimeException {
    private final String retryAfter;

    public RateLimitedException(String retryAfter) {
        super("Inventory API báo rate limit");
        this.retryAfter = retryAfter;
    }

    public String retryAfter() { return retryAfter; }
}

Mono<Stock> stock = inventoryApi.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .onStatus(
                status -> status.value() == 429,
                response -> Mono.just(new RateLimitedException(
                        response.headers().asHttpHeaders()
                                .getFirst("Retry-After"))))
        .bodyToMono(Stock.class);
```

`Retry-After` có thể là **số giây hoặc HTTP-date**; không dùng nó để retry vô hạn. Khi application cần nội dung lỗi theo `application/problem+json` hoặc schema riêng, đọc error body qua `response.bodyToMono(ErrorDto.class)` **trong handler**, kiểm soát kích thước và tránh log thông tin nhạy cảm.

### 13.1. Phân biệt lỗi HTTP và lỗi network

`WebClientResponseException` biểu thị một response HTTP được Spring coi là lỗi. Những lỗi trước khi nhận được response có thể đi qua `WebClientRequestException` hoặc ngoại lệ transport gốc tương ứng. Một số lỗi decode/body stream thuộc nhóm khác. Không viết logic bắt tất cả `Throwable` rồi gán status `500` như thể upstream đã trả `500`.

## 14. exchangeToMono và exchangeToFlux: tự kiểm soát status/headers/body

Khi cần tự diễn giải cả response 2xx và 4xx/5xx, `exchangeToMono(...)` hoặc `exchangeToFlux(...)` đưa vào callback một `ClientResponse`.

Ví dụ `404` nghĩa là “không tồn tại”, còn những status khác giữ quy tắc lỗi:

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Mono<Stock> maybeStock = inventoryApi.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .exchangeToMono(response -> {
            int status = response.statusCode().value();
            if (status == 404) {
                return Mono.empty();
            }
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(Stock.class);
            }
            return response.createException()
                    .flatMap(error -> Mono.<Stock>error(error));
        });
```

Chỗ khác biệt so với `retrieve()`: **application tự đặt chính sách status** trước khi chọn body decoder. Nếu response là `204`, `bodyToMono(Stock.class)` có thể hoàn tất rỗng; nếu nghiệp vụ cần phân biệt `204` và `404`, không được gộp chúng thành `Mono.empty()` mà không có dấu hiệu nào khác.

Với danh sách:

```java
Flux<Stock> activeStocks = inventoryApi.get()
        .uri("/v1/stocks")
        .exchangeToFlux(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToFlux(Stock.class);
            }
            return response.createException()
                    .flatMapMany(Flux::error);
        });
```

`exchangeToMono/Flux` quản lý lifecycle response tốt hơn cách bỏ mặc raw `ClientResponse`; sau khi publisher được callback trả về xử lý xong, tài nguyên body không dùng sẽ được Spring xem xét giải phóng. **Không tự trả một `ClientResponse` hoặc `DataBuffer` để sử dụng ngoài lifecycle nếu không có chiến lược ownership rõ ràng.**

### 14.1. Đọc metadata mà không làm mất body

Nếu cần HTTP status, headers và nội dung đã giải mã:

```java
import org.springframework.http.ResponseEntity;
import reactor.core.publisher.Mono;

Mono<ResponseEntity<Stock>> entity = inventoryApi.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .toEntity(Stock.class);
```

`retrieve().toEntity(...)` vẫn có **default error status handling**, nhưng giữ status/headers của response thành công. Đừng chọn `exchangeToMono` chỉ vì cần `ETag` của response `200`; `toEntity` thường đủ.

## 15. toEntityList và generic ResponseEntity

Muốn metadata và một danh sách:

```java
import java.util.List;
import org.springframework.http.ResponseEntity;
import reactor.core.publisher.Mono;

Mono<ResponseEntity<List<Stock>>> listEntity =
        inventoryApi.get()
                .uri("/v1/stocks")
                .retrieve()
                .toEntityList(Stock.class);
```

`toEntityList(Stock.class)` lưu response status/headers và giải mã body thành một danh sách `Stock`. Nếu response là một wrapper generic, có thể dùng overload nhận `ParameterizedTypeReference<T>`:

```java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.ResponseEntity;

ParameterizedTypeReference<ApiEnvelope<List<Stock>>> type =
        new ParameterizedTypeReference<>() {};

Mono<ResponseEntity<ApiEnvelope<List<Stock>>>> pageEntity =
        inventoryApi.get()
                .uri("/v1/stocks")
                .retrieve()
                .toEntity(type);
```

Lưu ý `toEntityList` vẫn có thể tập hợp toàn bộ phần tử vào bộ nhớ. Nếu cần xử lý hàng triệu item hoặc stream liên tục, cân nhắc `bodyToFlux` với khả năng dừng và giới hạn rõ ràng.

## 16. Generic reusable method: tránh mất kiểu T

Giả sử viết adapter tái sử dụng cho nhiều endpoint:

```java
public <T> Mono<T> getOne(String path, Class<T> bodyType) {
    return webClient.get()
            .uri(path)
            .retrieve()
            .bodyToMono(bodyType);
}
```

Phương thức trên phù hợp cho `Stock.class`, `Customer.class`, nhưng **không thể truyền `List<Stock>.class`**.

Để hỗ trợ generic lồng nhau, dùng overload:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class TypedHttpReader {
    private final WebClient webClient;

    public TypedHttpReader(WebClient webClient) {
        this.webClient = webClient;
    }

    public <T> Mono<T> get(
            String path,
            ParameterizedTypeReference<T> bodyType) {
        return webClient.get()
                .uri(path)
                .retrieve()
                .bodyToMono(bodyType);
    }
}
```

Sử dụng:

```java
TypedHttpReader reader = new TypedHttpReader(inventoryApi);

Mono<ApiEnvelope<List<Stock>>> response = reader.get(
        "/v1/stocks",
        new ParameterizedTypeReference<
                ApiEnvelope<List<Stock>>>() {});
```

**Giới hạn bảo mật:** ví dụ nhận `path` trực tiếp chỉ thích hợp khi caller **được tin cậy** và path thuộc tập endpoint xác định. Không cho đầu vào người dùng tự tạo URL/host hay redirect tùy ý; hạn chế SSRF và việc gửi credential sang upstream khác.

**Giới hạn thiết kế:** helper generic thuận tiện nhưng không nên tự quyết định mọi API có cùng cách xử lý `404`, `429` hay status `202`. Những ngữ nghĩa đó cần nằm ở **adapter theo hợp đồng endpoint**, không bị che bởi một hàm generic dùng chung.

## 17. Subscription, cancellation và sự khác nhau giữa Flux và danh sách

Một publisher có thể bị hủy khi client downstream đóng kết nối, timeout hoặc operator `take(n)` không còn cần thêm dữ liệu.

```java
Flux<Stock> firstTen = inventoryApi.get()
        .uri("/v1/stocks/stream")
        .retrieve()
        .bodyToFlux(Stock.class)
        .take(10);
```

Sau khi nhận mười phần tử, `take(10)` phát tín hiệu hủy upstream. Reactor/transport có thể cố dừng HTTP stream và giải phóng tài nguyên; **không bảo đảm server đã dừng xử lý tất cả dữ liệu**, nhất là khi dữ liệu đang được tạo hoặc truyền qua proxy.

### 17.1. Tín hiệu Reactive Streams

- `onNext(T)`: một phần tử hợp lệ, không được là `null`.
- `onComplete()`: publisher đã kết thúc bình thường.
- `onError(Throwable)`: publisher kết thúc vì lỗi.
- `cancel()`: subscriber không còn cần nhận dữ liệu; upstream được yêu cầu ngừng phát.

`Mono.empty()` và `Flux.empty()` thể hiện **không có phần tử**; chúng không tự nói HTTP status là `204` hay `404`. Nếu cần giữ sự khác nhau, tạo kết quả kiểu sum/variant hoặc `ResponseEntity` có status.

### 17.2. Không tự subscribe trong service

Anti-pattern:

```java
public void refreshStock() {
    inventoryApi.get()
            .uri("/v1/stocks/SKU-42")
            .retrieve()
            .bodyToMono(Stock.class)
            .subscribe(stock -> updateDatabase(stock));
}
```

Phương thức trên trả về `void` và biến việc xử lý thành **fire-and-forget**: caller khó biết lỗi, transaction/context có thể không được lan truyền như mong đợi, và `updateDatabase` có thể là I/O blocking chạy sai thread.

Ưu tiên **trả Mono/Flux** để caller sở hữu lifecycle:

```java
public Mono<Void> refreshStock() {
    return inventoryApi.get()
            .uri("/v1/stocks/SKU-42")
            .retrieve()
            .bodyToMono(Stock.class)
            .flatMap(stock -> reactiveRepository.save(stock))
            .then();
}
```

`reactiveRepository.save(stock)` là API minh họa trả `Mono<?>` và cần được ứng dụng định nghĩa; đoạn code không phải class độc lập. Nếu repository là blocking, không được giả định chỉ cần `flatMap` là nó trở thành non-blocking.

## 18. Backpressure không phải bộ nhớ vô hạn

Với `Flux<T>`, subscriber có thể yêu cầu số lượng phần tử qua Reactive Streams demand. Tuy nhiên, **backpressure trong pipeline không bảo đảm tất cả thành phần bên ngoài sẽ tôn trọng nhu cầu lập tức**:

- Server có thể gửi dữ liệu nhanh hoặc theo giao thức không hỗ trợ điều tiết từng item.
- HTTP transport, TLS, proxy và decoder có buffer.
- Một số operator như `collectList`, `buffer` và `cache` có thể tăng lượng dữ liệu giữ trong bộ nhớ.
- Nếu consumer xử lý chậm, có thể xuất hiện hàng đợi, tràn bộ nhớ hoặc tăng latency.

| Thao tác | Tác động | Cần cảnh giác |
| --- | --- | --- |
| `map` / `filter` | Chuyển đổi từng phần tử | Hàm callback không được chặn event-loop quá lâu |
| `take(n)` | Dừng sau n phần tử | Hủy upstream không rollback server |
| `limitRate(n)` | Điều chỉnh nhịp request demand xuống upstream | Không phải giới hạn số request HTTP/giây |
| `collectList()` | Gom tất cả phần tử | Không dùng vô điều kiện với Flux vô hạn |
| `buffer(n)` | Gom thành các lô | Có thể tăng memory; xác định size/queue |
| `flatMap(fn, concurrency)` | Cho phép nhiều publisher con chạy đồng thời | Nếu fn gọi HTTP mới, concurrency kiểm soát fan-out |

Ví dụ giới hạn fan-out khi gọi chi tiết tồn kho:

```java
Flux<String> skuIds = Flux.just("SKU-42", "SKU-43", "SKU-44");

Flux<Stock> details = skuIds.flatMap(
        sku -> inventoryApi.get()
                .uri("/v1/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(Stock.class),
        4 // Tối đa bốn publisher con đồng thời trong flatMap.
);
```

Giới hạn này áp dụng tại operator `flatMap`; hệ thống vẫn cần **quota, pool limits, retry budget và timeout tổng**. Mỗi subscription/fan-out có thể tạo request HTTP mới, không phải một JSON stream duy nhất.

## 19. Giới hạn giải mã và kích thước body

WebClient dùng codec cấu hình trong `ExchangeStrategies` hoặc builder. Với body JSON lớn, một decoder có thể phát sinh `DataBufferLimitException` khi vượt giới hạn buffer. Có thể cấu hình một giá trị phù hợp cho codec:

```java
import org.springframework.web.reactive.function.client.WebClient;

WebClient boundedClient = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();
```

Giới hạn 256 KiB là **minh họa**, không phải giá trị luôn đúng. Quan trọng hơn, `maxInMemorySize` **không phải một quota toàn bộ mọi dữ liệu trong ứng dụng**:

- Nó áp dụng cho những hoạt động buffer/codec có liên quan, theo cách decoder thực hiện; không phải giới hạn tổng mọi item trong `Flux`.
- `Flux<Stock>.collectList()` vẫn có thể tích lũy rất nhiều `Stock` dù từng item nhỏ.
- Một response từ upstream có thể nén; kích thước byte trên wire khác kích thước sau giải nén.
- Khi đọc file hoặc stream binary, nên dùng API streaming phù hợp và quản lý `DataBuffer` đúng cách, tránh rò buffer.

Giới hạn nên kết hợp ở nhiều tầng: `Content-Length` khi có, giới hạn byte thực đọc, schema constraints, số phần tử, concurrency và tổng deadline. Không tin `Content-Length` là bằng chứng body luôn có kích thước đúng như header.

## 20. Timeout, retry và idempotency trong pipeline reactive

WebClient không tự có một deadline nghiệp vụ chung cho mọi chuỗi gọi. Có ít nhất hai cấp:

1. **Transport timeout:** TCP connect, response timeout, pool acquisition hoặc TLS tùy connector (ví dụ Reactor Netty).
2. **Reactor pipeline timeout:** toán tử `timeout(Duration)` đặt giới hạn thời gian nhận tín hiệu từ publisher theo semantics của operator và vị trí trong chuỗi.

Ví dụ với Reactor Netty:

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient nettyClient = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
        .responseTimeout(Duration.ofSeconds(3));

WebClient webClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(nettyClient))
        .baseUrl("https://inventory.example.com")
        .build();

Mono<Stock> response = webClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(Stock.class)
        .timeout(Duration.ofSeconds(5));
```

`timeout(Duration)` có thể hủy subscription khi không nhận tín hiệu đúng hạn; **không bảo đảm server chưa thực hiện request**. Với `Mono` đại diện một kết quả, nó thường dùng để giới hạn thời gian chờ một giá trị/hoàn tất; với `Flux`, toán tử timeout có thể giám sát khoảng chờ giữa các tín hiệu, **không tự là deadline tuyệt đối cho toàn bộ stream liên tục phát dữ liệu**.

### 20.1. Retry trong Reactor có thể gửi lại HTTP request

`retry(n)` và `retryWhen(...)` resubscribe upstream khi lỗi. Với WebClient publisher thông thường, điều đó có thể tạo **request HTTP mới**, tương đương attempt khác. Không dùng:

```java
// NGUY HIỂM nếu đặt trên POST có side effect mà không có idempotency.
paymentClient.post()
        .uri("/v1/payments")
        .bodyValue(paymentCommand)
        .retrieve()
        .bodyToMono(PaymentResult.class)
        .retry(3);
```

Server có thể đã ghi giao dịch nhưng response bị mất. Khi publisher resubscribe, thanh toán có thể được thực hiện lại. Retry phải xét **idempotency key được API hỗ trợ, loại lỗi, Retry-After, backoff/jitter, số attempt và deadline toàn nghiệp vụ**; đồng thời biết gateway/service mesh có retry thêm hay không.

### 20.2. Timeout của các trang hoặc nhiều API

Nếu workflow đọc nhiều trang hoặc gọi nhiều API bằng `flatMap`/`concatMap`, deadline đặt trên **mỗi request** không tự giới hạn tổng workflow. Đặt giới hạn cấp operation, rồi truyền ngân sách còn lại xuống từng attempt khi có thể.

## 21. Quan sát và bảo mật khi đọc kiểu generic

Việc giải mã thành `List<T>` hay `ApiEnvelope<T>` không thay đổi nguyên tắc observability:

- Ghi **HTTP method, tên upstream, route chuẩn hóa và status** nếu có response.
- Phân biệt lỗi HTTP với **DNS/TLS/connect/timeout** không có response và với lỗi **decode/schema** sau khi nhận 2xx.
- Theo dõi độ trễ toàn operation, số attempt, số request in-flight, số item đã phát và lỗi `DataBufferLimitException`.
- Truyền `traceparent` hoặc request ID theo chính sách; không dùng ID duy nhất làm metric label có cardinality cao.
- Che `Authorization`, `Cookie`, `Set-Cookie`, API key, dữ liệu người dùng và payload nhạy cảm.
- Không log nguyên `ApiEnvelope<List<T>>` nếu chứa dữ liệu cá nhân hoặc danh sách lớn; log metadata/số phần tử an toàn là đủ.

**Generics không tạo biên giới bảo mật.** Một object được giải mã thành `ApiEnvelope<Stock>` vẫn có thể chứa dữ liệu độc hại, URL chưa tin cậy hoặc payload trái quy tắc nghiệp vụ. Hãy validate URI đầu vào, media type, dữ liệu, kích thước và quyền truy cập riêng biệt.

## 22. Kiểm thử bằng MockWebServer và StepVerifier

Một HTTP test server như **OkHttp MockWebServer** cho phép trả response theo kịch bản qua socket thật. **Reactor Test `StepVerifier`** xác nhận tín hiệu `onNext/onError/onComplete` mà không cần gọi `block()` trong code nghiệp vụ.

Ví dụ JUnit 5: kiểm tra JSON array được giải mã thành `List<Stock>`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.util.List;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class StockClientTest {

    record Stock(String sku, int available) {}

    @Test
    void decodesJsonArrayIntoTypedList() throws IOException {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody(
                            "[{\"sku\":\"SKU-42\",\"available\":8},"
                            + "{\"sku\":\"SKU-43\",\"available\":3}]"));

            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            Mono<List<Stock>> data = client.get()
                    .uri("/v1/stocks")
                    .retrieve()
                    .bodyToMono(
                            new ParameterizedTypeReference<List<Stock>>() {});

            StepVerifier.create(data)
                    .assertNext(stocks -> {
                        assertEquals(2, stocks.size());
                        assertEquals("SKU-42", stocks.get(0).sku());
                        assertEquals(8, stocks.get(0).available());
                    })
                    .verifyComplete();
            assertEquals(
                    "/v1/stocks",
                    server.takeRequest().getPath());
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new AssertionError("Test bị ngắt", error);
        }
    }
}
```

Phần ví dụ sử dụng kiểu package của **MockWebServer ở dòng OkHttp 4.x**; phiên bản MockWebServer mới có thể đổi artifact/package hoặc constructor, nên cần khóa dependency test tương thích. Nếu dự án không dùng MockWebServer, có thể dùng HTTP test server tương đương. `reactor-test` và thư viện JSON codec cần có trên test classpath.

### 22.1. So sánh bodyToFlux cho cùng JSON array

```java
Flux<Stock> stream = client.get()
        .uri("/v1/stocks")
        .retrieve()
        .bodyToFlux(Stock.class);

StepVerifier.create(stream)
        .expectNext(new Stock("SKU-42", 8))
        .expectNext(new Stock("SKU-43", 3))
        .verifyComplete();
```

Đoạn trên giả định `Stock` và `client` đã được tạo và server mock đã **enqueue một response riêng** cho request mới. Không dùng lại một response đã được tiêu thụ để kiểm thử subscription thứ hai.

## 23. Ma trận kiểm thử đầy đủ

| Kịch bản | Response/điều kiện | Kỳ vọng |
| --- | --- | --- |
| JSON object | `200` + `{"sku":"SKU-42","available":8}` | `bodyToMono(Stock.class)` phát một DTO |
| JSON array → list | `200` + `[... ]` | `bodyToMono(ParameterizedTypeReference<List<Stock>>)` giữ kiểu phần tử |
| JSON array → Flux | `200` + `[... ]` | `bodyToFlux(Stock.class)` phát đúng các item |
| Envelope generic | `200` + `ApiEnvelope<List<Stock>>` | Parse đúng wrapper, `nextCursor` và List |
| Map lồng nhau | `200` + `Map<String, List<Stock>>` | Không phải `LinkedHashMap` trong phần tử |
| Không có content | `204` | Mono/Flux hoàn tất rỗng hoặc giữ status bằng entity |
| Không tìm thấy | `404` | `retrieve` báo lỗi mặc định; `exchangeToMono` có thể trả NotFound theo contract |
| Rate limit | `429` + `Retry-After` | Phân loại status và header, không retry mù |
| Server lỗi | `503` + Problem Details | Không giải mã error body thành Stock |
| Sai content type | `200` + `text/html` | Báo lỗi hợp đồng/codec, không mặc định success |
| JSON bị cắt | `200`, mất kết nối giữa body | `onError`; không đánh dấu đã tải đủ |
| NDJSON | `application/x-ndjson` nhiều dòng | `Flux<T>` phát theo framing/decoder |
| SSE có metadata | `text/event-stream`, `id`, `data` | `Flux<ServerSentEvent<T>>` giữ metadata |
| Body rất lớn | Vượt giới hạn codec/ứng dụng | Dừng/giới hạn, không tràn bộ nhớ |
| Flux vô hạn | SSE stream không `onComplete` | Không gọi `collectList` vô hạn; quản lý cancellation |
| Nhiều subscriptions | Hai lần subscribe publisher cold | Kiểm tra server nhận hai HTTP request nếu không share/cache |
| Retry request | Upstream trả lỗi rồi thành công | Đếm attempt, áp idempotency và deadline |
| Timeout | Test server giữ im lặng | Phân biệt transport timeout và Reactor timeout |
| Hủy streaming | `take(n)`/cancel subscriber | Release resource, không coi server đã rollback |
| Fan-out | `flatMap` tạo nhiều HTTP call | Giới hạn concurrency, request count và quota |

**Không chỉ kiểm tra số DTO nhận được.** Nên xác nhận số HTTP request thực tới test server, headers, content type, status, số phần tử, tín hiệu error và liệu kết nối/tài nguyên có được giải phóng sau khi hủy hoặc lỗi.

## 24. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “`bodyToMono` chỉ dùng cho một JSON object.” | `Mono<List<T>>` hoặc `Mono<ApiEnvelope<T>>` vẫn là **một giá trị**. |
| “`bodyToFlux` nghĩa là gửi một HTTP request cho mỗi item.” | Một HTTP response có thể phát nhiều item; fan-out HTTP mới chỉ xảy ra khi pipeline tạo lời gọi mới. |
| “`List.class` tương đương `List<Stock>`.” | Runtime mất generic argument; cần `ParameterizedTypeReference<List<Stock>>`. |
| “Cast `List<Map>` thành `List<Stock>` sẽ convert từng phần tử.” | Cast không chuyển đổi đối tượng; có thể gây `ClassCastException`. |
| “`Flux` luôn tiêu thụ bộ nhớ hằng số.” | Decoder/buffer/operator như `collectList` có thể tăng bộ nhớ. |
| “Mọi Flux đều kết thúc để `collectList` hoàn tất.” | SSE/NDJSON có thể là luồng lâu dài hoặc vô hạn. |
| “JSON array và NDJSON giống nhau.” | JSON array là một cấu trúc JSON, NDJSON là nhiều JSON value theo dòng. |
| “`ServerSentEvent<T>` chỉ là DTO T.” | SSE còn có event ID, event type, retry metadata và heartbeat/comment. |
| “Không gọi subscribe vẫn gửi request ngay.” | Publisher WebClient thông thường cần subscription để kích hoạt I/O. |
| “Subscribe lại luôn dùng kết quả cũ.” | Publisher cold có thể gửi request mới; cần hiểu share/cache/retry semantics. |
| “HTTP 404 tự decode thành DTO lỗi.” | `retrieve` mặc định phát lỗi HTTP; dùng `onStatus` hoặc `exchangeToMono` có chủ đích. |
| “Mono rỗng luôn nghĩa là 204.” | Nó có thể do body rỗng, filter hoặc mapping 404 thành empty. |
| “`timeout` trên Flux là deadline tuyệt đối cho toàn stream.” | Thường liên quan thời gian giữa tín hiệu; cần deadline tổng riêng nếu yêu cầu. |
| “Cancel Mono/Flux là server rollback POST.” | Cancel dừng nhu cầu dữ liệu ở client, không bảo đảm trạng thái backend. |
| “`retry(3)` chỉ chạy lại parser JSON.” | Resubscription có thể gửi lại toàn bộ HTTP request. |
| “Giải mã generic thành công là dữ liệu đúng nghiệp vụ.” | Vẫn cần kiểm tra schema, field bắt buộc và quy tắc miền. |

## 25. Checklist trước khi triển khai

1. **Contract body:** response là object, array, wrapper generic, NDJSON, SSE hay không có body?
2. **Kiểu đích:** dùng `Stock.class` cho đơn thể; `ParameterizedTypeReference<List<Stock>>` hoặc wrapper cho generic lồng nhau?
3. **Mono hay Flux:** cần collection hoàn chỉnh, xử lý từng item, hay stream không kết thúc?
4. **Status và headers:** có cần `ETag`, `Location`, `Retry-After` hoặc phân biệt `204`/`404`? Nếu có, dùng `toEntity`/`exchangeToMono` phù hợp.
5. **Codec/media type:** codec có hỗ trợ `Content-Type`, charset, SSE framing và định dạng server thực trả không?
6. **Kích thước:** có giới hạn codec, body, số item và số trang? Có tránh `collectList` trên stream vô hạn?
7. **Concurrency:** `flatMap` gọi HTTP mới đã giới hạn song song, quota và pool chưa?
8. **Lifecycle:** publisher có subscriber phù hợp; cancellation, body consumption và release buffer được kiểm thử?
9. **Timeout/retry:** có deadline tổng, idempotency cho thao tác ghi, backoff và giới hạn số attempt?
10. **Observability:** có phân biệt HTTP status, transport exception và decode/business failure mà không log dữ liệu nhạy cảm?
11. **Test:** có mock response object/array/envelope, JSON sai, NDJSON/SSE, 204/404/429/503 và các sự cố mạng?

## 26. Tổng kết

**`bodyToMono(...)`** phù hợp khi cần **không quá một giá trị**, kể cả giá trị đó là `List<T>` hoặc `ApiEnvelope<List<T>>`. **`bodyToFlux(...)`** phù hợp khi response được diễn giải thành nhiều phần tử cần xử lý dần, bao gồm JSON array và định dạng streaming như NDJSON/SSE theo contract. Hai API đều dựa vào **codec, media type và subscription**; kiểu trả về Reactor không tự quyết định dữ liệu hợp lệ hay retry an toàn.

Vì Java có **type erasure**, phải dùng **`ParameterizedTypeReference<T>`** với collection/wrapper generic để giữ kiểu đích như `List<Stock>`, `Map<String, List<Stock>>` hoặc `ApiEnvelope<List<Stock>>`. Dùng `List.class` rồi cast không thể thay cho bước giải mã có đầy đủ type information.

Đối với HTTP client tích hợp tin cậy, hãy kết hợp lựa chọn kiểu với **status và headers**, giới hạn body/bộ nhớ, backpressure, cancellation, timeout và retry có idempotency. Khi biết rõ **server thực trả cấu trúc gì**, **subscriber cần dữ liệu theo cách nào** và **mỗi subscription có thể tạo request mới ra sao**, bạn sẽ dùng `WebClient` vừa đúng về kiểu dữ liệu vừa an toàn khi hệ thống chịu tải hoặc gặp lỗi mạng.

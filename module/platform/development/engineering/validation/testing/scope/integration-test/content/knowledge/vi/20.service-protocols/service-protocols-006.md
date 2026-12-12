# SSE, luồng dữ liệu dài và thời điểm đóng kết nối

## 1. Vì sao kiểm thử SSE khó hơn một HTTP request thông thường?

Trong một nền tảng học tập, người học khởi động một tác vụ xử lý tài liệu. Giao diện muốn hiển thị tiến độ `15% → 45% → 100%` mà không gửi liên tục các request polling. Ứng dụng cung cấp endpoint:

```http
GET /api/jobs/22222222-2222-4222-8222-222222222222/events HTTP/1.1
Accept: text/event-stream
```

Thay vì trả một JSON object rồi đóng ngay response, server giữ kết nối và phát nhiều sự kiện theo thời gian. Một client có thể nhận dữ liệu đầu tiên, tiếp tục chờ vài phút rồi chủ động đóng tab; trong thời gian ấy PostgreSQL, Kafka, thread pool, proxy và load balancer đều có thể tác động tới độ trễ hoặc trạng thái kết nối.

Những kiểm thử sau **chưa đủ**:

- Chỉ assert HTTP `200`: response có thể không bao giờ phát một event nào.
- Đọc duy nhất event đầu rồi kết thúc test: có thể bỏ qua bug tiếp tục gửi khi client đã hủy.
- Gọi trực tiếp method trả `Flux`: chứng minh logic publisher, nhưng chưa chứng minh `Content-Type` và framing qua HTTP.
- Chờ stream dài vô hạn bằng `collectList().block()`: test có thể treo mãi.
- Dùng `Thread.sleep` rồi kiểm tra số event: dễ flaky do scheduler, máy CI và độ trễ mạng.
- Server trả event cuối rồi `complete`: trình duyệt `EventSource` có thể **tự kết nối lại**, vì hoàn tất stream không đồng nghĩa client vĩnh viễn ngừng reconnect.

**Bài toán cốt lõi:** kiểm tra riêng **giao thức SSE**, **thứ tự/ý nghĩa sự kiện**, **vòng đời stream**, **điểm đóng kết nối**, **khả năng nối lại** và **giải phóng tài nguyên** ở đúng ranh giới.

Bài này thuộc chương **Giao thức dịch vụ** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Mục tiêu module là học cách thiết kế kiểm thử tích hợp giữa API, service, database, messaging và phụ thuộc bên ngoài; dùng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Đọc và tạo đúng khung `text/event-stream`, phân biệt `data`, `event`, `id`, `retry` và comment heartbeat.
2. Phân biệt **server complete**, **client cancel/close**, **idle timeout**, **lỗi mạng**, **HTTP 204** và reconnect.
3. Viết endpoint SSE bằng Spring WebFlux hoặc Spring MVC `SseEmitter` và nêu đúng giới hạn của mỗi cách.
4. Kiểm thử kết nối HTTP streaming thực bằng `WebClient`, `WebTestClient`/Reactor Test, JUnit và timeout hữu hạn.
5. Kiểm tra người tiêu thụ `Last-Event-ID`, replay, duplicate delivery và giới hạn retention.
6. Phát hiện rò rỉ subscription, thread, connection, queue và listener sau khi client ngắt.
7. Kết hợp SSE với PostgreSQL Testcontainers, Kafka, transaction và xử lý bất đồng bộ khi yêu cầu.
8. Thiết kế fixture, clock, observability và CI test không phụ thuộc thời gian ngủ tùy ý.

## 2. SSE là gì và khác gì với JSON response hoặc WebSocket?

**Server-Sent Events (SSE)** là cơ chế truyền **một chiều từ server tới client** qua một HTTP response có media type `text/event-stream`. Client mở request; server giữ response đang mở và gửi từng khung text theo thời gian.

| Giao thức/cách tiếp cận | Chiều dữ liệu | Vòng đời | Phù hợp |
| --- | --- | --- | --- |
| HTTP JSON thông thường | Request rồi response hữu hạn | Thường kết thúc sau body | CRUD, truy vấn một lần |
| Polling HTTP | Client liên tục request | Nhiều request độc lập | Dữ liệu ít thay đổi hoặc fallback |
| **SSE** | Chủ yếu server → client | Một response streaming kéo dài | Progress, notifications, timeline, realtime updates một chiều |
| WebSocket | Hai chiều, frame message | Kết nối nâng cấp riêng | Chat, collaboration, điều khiển realtime song phương |
| gRPC streaming | Stream theo HTTP/2 và protobuf/gRPC | Streaming có semantics gRPC | Service-to-service dùng contract gRPC |

SSE vận hành trên HTTP thông thường; browser có API `EventSource` hỗ trợ parse event và tự động reconnect. SSE không có client-to-server message channel trên cùng stream; nếu client cần gửi thao tác mới, vẫn dùng một HTTP request khác hoặc chọn giao thức hai chiều.

### Luồng tương tác

```mermaid
sequenceDiagram
    participant Browser as EventSource / WebClient
    participant Server as Spring SSE endpoint
    participant Source as Event source
    Browser->>Server: GET /api/jobs/{id}/events
    Server-->>Browser: 200 Content-Type: text/event-stream
    Source-->>Server: Progress 15%
    Server-->>Browser: id: 101 / event: progress / data: ...
    Source-->>Server: Progress 45%
    Server-->>Browser: id: 102 / event: progress / data: ...
    Server-->>Browser: : heartbeat
    Source-->>Server: Progress 100%
    Server-->>Browser: id: 103 / event: completed / data: ...
    Note over Browser,Server: Client close, server complete hoặc mất mạng
```

**Quan trọng:** không phải mọi HTTP response có nhiều JSON lines đều là SSE. Nếu server gửi NDJSON `{"id":1}\n{"id":2}\n` với `application/x-ndjson`, đó là streaming khác, không dùng parser SSE của `EventSource`.

## 3. Khung dữ liệu SSE: text/event-stream trên wire

Một stream minh họa có thể chứa:

```text
: connected

retry: 3000

id: 101
event: progress
data: {"jobId":"22222222-2222-4222-8222-222222222222","percent":15}

id: 102
event: progress
data: {"jobId":"22222222-2222-4222-8222-222222222222","percent":45}

id: 103
event: completed
data: {"jobId":"22222222-2222-4222-8222-222222222222","percent":100}

```

Một **dòng trống** kết thúc khung event và báo parser dispatch dữ liệu đã tích lũy. Nội dung được mã hóa UTF-8; các ví dụ dùng `LF`, parser hợp lệ cũng cần tuân thủ xử lý kết thúc dòng theo SSE specification.

| Trường | Ý nghĩa | Điều test nên kiểm tra |
| --- | --- | --- |
| `data:` | Nội dung event; nhiều dòng `data:` được nối bằng newline | Giá trị và encoding, không bị cắt/buffer sai |
| `event:` | Loại event do ứng dụng định nghĩa | `progress`, `completed`, `error` theo contract |
| `id:` | Last event ID dùng khi reconnect | ID đúng, nhất quán với nguồn replay |
| `retry:` | Gợi ý thời gian reconnect cho `EventSource` (milliseconds) | Giá trị hợp lệ, không giả định mọi HTTP client tự dùng |
| `: comment` | Comment line; thường dùng làm heartbeat | Không biến thành business event |
| Dòng trống | Kết thúc một frame để dispatch | Không gộp hai events thành một |

### 3.1. Data có nhiều dòng

```text
event: note
data: Dòng thứ nhất
data: Dòng thứ hai

```

Parser `EventSource` tạo `event.data` chứa hai dòng cách nhau bởi ký tự newline. Nếu test gộp tất cả text theo `split("\n")` rồi coi mỗi dòng là một event, nó sẽ phân tích sai. Dùng decoder SSE chuẩn hoặc parser đã được kiểm tra, không tự viết parser bằng một regex đơn giản cho production.

### 3.2. Comment heartbeat

```text
: keep-alive

```

Đây là **comment**, không phát một `message` event chứa chuỗi `keep-alive`. Nó có thể giúp kết nối không bị proxy coi là idle và giúp bên gửi phát hiện lỗi socket khi ghi. Nhưng heartbeat không bảo đảm mọi gateway sẽ giữ kết nối vô hạn và không thay thế ping/timeout policy rõ ràng.

### 3.3. ID không đồng nghĩa exactly-once

`id` được dùng để client báo vị trí khi reconnect. Nó không biến TCP/HTTP thành exactly-once delivery. Kết nối có thể ngắt sau khi client đã nhận event nhưng trước khi app xử lý xong; replay có thể giao lại sự kiện. Consumer nên deduplicate theo `id` hoặc thiết kế thao tác idempotent khi nghiệp vụ yêu cầu.

### 3.4. JSON bên trong SSE là một hợp đồng độc lập

`data:` có thể chứa JSON, text hoặc format do ứng dụng quy định. Với JSON, kiểm tra DTO schema, tên field, enum, timestamp, ID và Unicode bằng oracle độc lập. Một frame đúng cấu trúc nhưng `courseId` bị đảo thành `userId` vẫn vi phạm hợp đồng nghiệp vụ.

## 4. Năm cách stream có thể dừng và chúng khác nhau thế nào

Đây là trọng tâm của bài học.

| Trường hợp | Tác nhân | Điều thường xảy ra | Có tự reconnect ở browser `EventSource`? |
| --- | --- | --- | --- |
| **Server complete bình thường** | Publisher phát `onComplete` hoặc MVC `SseEmitter.complete()` | HTTP response kết thúc | **Có thể có**; EventSource thường tìm cách reconnect nếu chưa được đóng chủ động |
| **Client close/cancel** | Browser `eventSource.close()`, WebClient subscription `cancel`, đóng tab | Client ngừng nhận, server được thông báo hủy/đứt kết nối | Không nếu EventSource đã `close()` |
| **Network drop/reset** | Đứt mạng, proxy, process chết | Kết nối không còn truyền dữ liệu | Thường reconnect theo policy browser/client |
| **Idle/request timeout** | Server/proxy/client timeouts | Kết nối có thể bị chấm dứt | Phụ thuộc loại client/response |
| **HTTP 204 No Content** | Server quyết định ngừng SSE | Response mang status 204, không phải stream event | `EventSource` chuẩn được chỉ dẫn **dừng reconnect** |

**Không dùng** “server stream complete” như điều kiện đủ để chứng minh browser không bao giờ kết nối lại. Nếu muốn kết thúc một công việc và ngừng auto-reconnect, có thể phát một event nghiệp vụ `completed` và yêu cầu client gọi `eventSource.close()` sau khi xử lý; hoặc có endpoint trả `204` khi client reconnect mà job đã kết thúc.

### State machine khái niệm

```mermaid
stateDiagram-v2
    [*] --> CONNECTING
    CONNECTING --> OPEN: 200 text/event-stream
    OPEN --> OPEN: data/comment frames
    OPEN --> RECONNECTING: Network drop / stream closed
    RECONNECTING --> CONNECTING: Retry delay elapsed
    CONNECTING --> CLOSED: HTTP 204 or explicit close
    OPEN --> CLOSED: eventSource.close()
    RECONNECTING --> CLOSED: eventSource.close()
    CLOSED --> [*]
```

Sơ đồ mô tả hành vi Browser EventSource ở mức khái niệm; mọi HTTP client không tự có state machine này. `WebClient` đọc `Flux` có thể kết thúc khi server complete và **không tự reconnect**, trừ khi người phát triển gắn retry/reconnect logic.

## 5. Chọn ranh giới kiểm thử cho SSE

| Mức test | Điểm vào | Bằng chứng nhận được | Giới hạn |
| --- | --- | --- | --- |
| Unit test event mapper | Domain event → DTO | ID, event type, JSON fields đúng | HTTP framing và socket |
| Reactor component test | `Flux`/`Sink` trực tiếp với `StepVerifier` | Ordering, completion, cancellation trong JVM | HTTP codec, proxy và client reconnect |
| `@WebFluxTest`/`WebTestClient.bindToController` | HTTP handling không cần socket thật | Routing, media type, codec trong test setup | Network/embedded server semantics |
| **HTTP integration qua `RANDOM_PORT`** | HTTP client thực → server thật | Headers, SSE framing/decoding, close/cancel qua socket | Gateway/load balancer production |
| WebMVC `SseEmitter` test | Servlet/MVC async + HTTP client | Async lifecycle, send/complete/timeout | WebFlux reactive demand riêng |
| Database/Kafka SSE integration | DB/broker → event publisher → HTTP client | Sự kiện thật, commit/publish/replay | Những phần ngoài boundary được mock/stub |
| Browser/client E2E | Browser `EventSource` → deployment | Reconnect/CORS/credentials/UI close | Chậm, phải quản lý trình duyệt/tài nguyên |

**Quy tắc:** bài kiểm tra serializer không cần mở PostgreSQL, bài kiểm tra cancellation qua network nên dùng server thật, còn bài kiểm tra không phát event trước commit cần source/transaction thật. Không cố gói tất cả vào một test streaming dài vô hạn.

## 6. Hợp đồng ví dụ: tiến độ xử lý tài liệu

Giả sử nghiệp vụ có một job `jobId`. Sau khi gửi `POST /api/jobs`, client nhận ID và mở:

```http
GET /api/jobs/{jobId}/events HTTP/1.1
Accept: text/event-stream
Last-Event-ID: 100
```

Contract minh họa:

- HTTP `200 OK`, `Content-Type: text/event-stream` cho job còn có thể stream.
- Event `progress` có `id` tăng đơn điệu trong phạm vi job, `data` JSON chứa `jobId`, `percent` và `occurredAt`.
- Event `completed` đánh dấu job đã đạt `100%`, có ID cuối và dữ liệu đủ để UI chuyển sang trạng thái hoàn thành.
- Heartbeat comment phát khi không có data để giảm nguy cơ idle timeout.
- Khi reconnect, client có thể gửi `Last-Event-ID`; server phát **các sự kiện có ID lớn hơn cursor** nếu chúng còn trong retention.
- Nếu job không tồn tại/không có quyền, trả lỗi HTTP phù hợp **trước khi commit streaming response**.
- Nếu job đã hoàn tất và protocol yêu cầu client ngừng kết nối lại, client đóng sau `completed` hoặc server có thể trả `204` ở lần mở mới.

Đây là **contract giả định dùng để học**, không được coi là contract thật của một ứng dụng đã cung cấp. Chính sách ID, retention, lỗi `404/410` và thời gian heartbeat phải được thiết kế theo sản phẩm.

### DTO dùng record

```java
import java.time.Instant;
import java.util.UUID;

public record JobProgress(
    UUID jobId,
    int percent,
    Instant occurredAt
) {}

public record ProgressChange(
    String eventId,
    String eventType,
    JobProgress payload
) {}
```

SSE `id` nằm ở metadata của khung, còn `JobProgress` là JSON data. Đừng coi một field `eventId` chỉ có trong JSON là tự động kích hoạt cơ chế `Last-Event-ID` của browser: phải điền **`id:` trên SSE frame**.

## 7. WebFlux: triển khai SSE bằng Flux<ServerSentEvent<T>>

Spring WebFlux dùng reactive streams. Một endpoint có thể trả `Flux<ServerSentEvent<JobProgress>>` để tự xây id, event type, retry hint, comment và JSON data.

### 7.1. Source interface

```java
import java.util.UUID;
import reactor.core.publisher.Flux;

public interface JobProgressSource {
    // lastEventId null nghĩa client mở lần đầu.
    Flux<ProgressChange> eventsFor(UUID jobId, String lastEventId);
}
```

Implementation production có thể đọc log event đã commit, subscribe broker hoặc nhận sự kiện từ một bounded publisher. Một `Flux.never()` chỉ là fixture test cho stream không tự kết thúc; không phải implementation production.

### 7.2. Controller

```java
import java.time.Duration;
import java.util.UUID;

import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/jobs")
class JobProgressController {

    private final JobProgressSource source;

    JobProgressController(JobProgressSource source) {
        this.source = source;
    }

    @GetMapping(
        path = "/{jobId}/events",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    Flux<ServerSentEvent<JobProgress>> events(
            @PathVariable UUID jobId,
            @RequestHeader(
                value = "Last-Event-ID",
                required = false
            ) String lastEventId) {

        return source.eventsFor(jobId, lastEventId)
            .map(change -> ServerSentEvent
                .<JobProgress>builder()
                .id(change.eventId())
                .event(change.eventType())
                .retry(Duration.ofSeconds(3))
                .data(change.payload())
                .build());
    }
}
```

**Điều kiện áp dụng:** ví dụ giả định Java có record, Spring WebFlux/Project Reactor/JSON codecs và `JobProgressSource` được tạo bean trong Spring context. `@GetMapping` trả Flux không tự đợi cho tới khi toàn stream hoàn tất mới trả HTTP; runtime streaming gửi dữ liệu dần khi có demand/buffer flushing phù hợp.

`retry(Duration.ofSeconds(3))` tạo reconnect hint; nó **không khiến WebClient server-side tự retry**. Với browser EventSource, parser sử dụng hint theo hành vi reconnect của browser.

### 7.3. Heartbeat comment không phải business event

Có thể tạo heartbeat bằng:

```java
Flux<ServerSentEvent<JobProgress>> heartbeats =
    Flux.interval(Duration.ofSeconds(15))
        .map(tick -> ServerSentEvent
            .<JobProgress>builder()
            .comment("keep-alive")
            .build());
```

Nên dùng comment heartbeat thay vì gửi business event giả. Có thể merge heartbeat với data stream, nhưng phải suy xét **ordering, cancellation, scheduler và nguồn sự kiện**: comment không có event ID; các ID của business event vẫn phải phản ánh thứ tự thực và cursor replay.

Ví dụ:

```java
Flux<ServerSentEvent<JobProgress>> outbound =
    Flux.merge(businessStream, heartbeats);
```

Đây là **mẫu ghép luồng để giải thích**, không phải giải pháp hoàn chỉnh cho stream hữu hạn: `heartbeats` là `Flux.interval` vô hạn nên `outbound` **không tự complete khi chỉ `businessStream` kết thúc**. Production phải dừng/dispose heartbeat khi job đạt terminal state hoặc subscriber cancel và giữ thứ tự business events ngay ở nguồn phát. `Flux.merge` chỉ trộn tín hiệu theo thời điểm sẵn có, không cam kết thứ tự giữa hai publishers độc lập. Hạn chế dùng các scheduler blocking trong event loop.

### 7.4. Không khóa event-loop bằng JDBC blocking

Spring WebFlux dùng mô hình nonblocking. Nếu `JobProgressSource.eventsFor` gọi `JdbcTemplate` blocking hoặc `Thread.sleep` trên Netty event-loop, nhiều SSE connections có thể làm nghẽn server. Với PostgreSQL, chọn R2DBC hoặc cô lập JDBC blocking trên boundedElastic/worker pool có giới hạn khi phù hợp. **Test chức năng thông thường không đủ chứng minh không blocking**; cần test tải/observability riêng.

## 8. Vòng đời subscription: server complete và client cancel

Reactive Streams phân biệt ba kết thúc:

- `onComplete`: publisher thông báo nguồn đã hoàn thành bình thường.
- `onError`: publisher kết thúc do lỗi.
- `cancel`: subscriber/client không muốn nhận tiếp.

`Flux.doFinally(signal -> ...)` là nơi thuận tiện để đo giải phóng tài nguyên cho cả ba trường hợp, với signal `ON_COMPLETE`, `ON_ERROR` hoặc `CANCEL`.

```java
return source.eventsFor(jobId, lastEventId)
    .doOnSubscribe(s -> activeStreams.incrementAndGet())
    .doFinally(signal -> {
        activeStreams.decrementAndGet();
        streamMetrics.recordClosed(jobId, signal);
    })
    .map(this::toServerSentEvent);
```

Đây là mẫu đặt trong implementation có `activeStreams` và `streamMetrics` thật. Không phải field của controller ở mục 7. Nếu `source.eventsFor` là cold Flux, mỗi subscription là một stream riêng; callback close phải gắn **đúng subscription**. Không đưa một `AtomicInteger` static dùng chung toàn suite rồi quên reset, vì test order có thể tác động metric.

### Tại sao `doFinally(CANCEL)` quan trọng?

Người dùng đóng tab hoặc client unsubscribe không nhất thiết làm source gọi `onComplete`. Nếu ứng dụng chỉ cleanup trong `doOnComplete`, listener/DB cursor/queue có thể tiếp tục chạy sau khi không còn client. `doFinally` có thể xử lý cả CANCEL, nhưng **việc giải phóng resource thực tế vẫn cần code cụ thể** như unregister listener, dispose subscription, đóng cursor/connection và loại bỏ emitter khỏi registry.

**Không giả định server nhận biết disconnect ngay tức thì.** Với TCP, disconnect có thể được phát hiện khi có lần ghi tiếp theo hoặc khi runtime/keepalive xác nhận, tùy network và server.

## 9. JUnit + HTTP server thật: kiểm thử stream hữu hạn

Một test đơn giản, đủ ổn định để bắt đầu, là dùng **source deterministic hữu hạn**. Nó chứng minh Spring routing, HTTP media type, SSE codec, metadata và quá trình hoàn tất **qua socket thật**, không đòi PostgreSQL hoặc Kafka.

### 9.1. Dựng test source độc lập với business publisher

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import reactor.core.publisher.Flux;

@TestConfiguration
class DeterministicStreamConfig {
    @Bean
    @Primary
    JobProgressSource deterministicSource() {
        return (jobId, lastEventId) -> Flux.just(
            new ProgressChange(
                "101", "progress",
                new JobProgress(jobId, 15,
                    Instant.parse("2027-03-01T08:00:00Z"))
            ),
            new ProgressChange(
                "102", "progress",
                new JobProgress(jobId, 45,
                    Instant.parse("2027-03-01T08:01:00Z"))
            ),
            new ProgressChange(
                "103", "completed",
                new JobProgress(jobId, 100,
                    Instant.parse("2027-03-01T08:02:00Z"))
            )
        );
    }
}
```

Test này thay **event source boundary** bằng deterministic source, nhưng giữ controller, HTTP server và SSE codec thật. Vì vậy **không** dùng nó để kết luận Kafka/PostgreSQL đã được kiểm thử. Nếu production source đã là một bean khác, `@Primary` xác định bean test thay thế khi inject interface.

### 9.2. HTTP integration test bằng WebClient + StepVerifier

```java
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Import;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Import(DeterministicStreamConfig.class)
class JobProgressSseProtocolIT {

    @LocalServerPort int port;

    @Autowired WebClient.Builder builder;

    @Test
    void streamsThreeEventsThenCompletes() {
        UUID jobId = UUID.randomUUID();

        WebClient client = builder.clone()
            .baseUrl("http://localhost:" + port)
            .build();

        ParameterizedTypeReference<ServerSentEvent<JobProgress>> type =
            new ParameterizedTypeReference<>() {};

        Flux<ServerSentEvent<JobProgress>> events = client.get()
            .uri("/api/jobs/{id}/events", jobId)
            .accept(MediaType.TEXT_EVENT_STREAM)
            .retrieve()
            .bodyToFlux(type);

        StepVerifier.create(events)
            .expectNextMatches(e ->
                "101".equals(e.id())
                && "progress".equals(e.event())
                && e.data() != null
                && e.data().jobId().equals(jobId)
                && e.data().percent() == 15
            )
            .expectNextMatches(e ->
                "102".equals(e.id())
                && e.data() != null
                && e.data().percent() == 45
            )
            .expectNextMatches(e ->
                "103".equals(e.id())
                && "completed".equals(e.event())
                && e.data() != null
                && e.data().percent() == 100
            )
            .expectComplete()
            .verify(Duration.ofSeconds(10));
    }
}
```

**Điều kiện:** test thêm `reactor-test`, `spring-boot-starter-webflux` cùng dependencies của app và JSON codec phù hợp. Nếu application là Spring MVC với `SseEmitter`, có thể dùng WebClient làm test client độc lập; server được Boot chọn dựa trên classpath/web-application-type. Không dùng một `WebClient.Builder` bị cấu hình base URL ngoài ý muốn mà không kiểm tra.

Với stream hữu hạn, `expectComplete().verify(Duration.ofSeconds(10))` có nghĩa: client nhận ba khung business data và HTTP response khép lại theo publisher **trong thời gian giới hạn**. Nó **không chứng minh** browser EventSource sẽ ngừng reconnect. Tránh dạng xác minh không có timeout khi production có thể vô tình biến stream hữu hạn thành vô hạn.

### 9.3. Bảo vệ test bằng timeout hữu hạn

```java
StepVerifier.create(events)
    .expectNextCount(3)
    .expectComplete()
    .verify(Duration.ofSeconds(10));
```

Không gọi `collectList().block()` hoặc `blockLast()` lên stream **không có điều kiện kết thúc**. Với test stream hữu hạn, giới hạn thời gian là biện pháp bảo vệ CI quan trọng.

## 10. Kiểm tra HTTP status và Content-Type trước khi đọc data

Nếu test chỉ nhận DTO qua `bodyToFlux`, có thể bỏ qua một số điều kiện HTTP. Với `WebTestClient` hoặc `WebClient.exchangeToFlux`, kiểm tra status/media type trước khi đọc stream:

```java
Flux<ServerSentEvent<JobProgress>> events = client.get()
    .uri("/api/jobs/{id}/events", jobId)
    .accept(MediaType.TEXT_EVENT_STREAM)
    .exchangeToFlux(response -> {
        if (!response.statusCode().is2xxSuccessful()) {
            return response.createException()
                .flatMapMany(Flux::error);
        }

        MediaType type = response.headers()
            .contentType()
            .orElseThrow();
        if (!MediaType.TEXT_EVENT_STREAM.isCompatibleWith(type)) {
            return Flux.error(
                new AssertionError("Unexpected content type: " + type));
        }

        return response.bodyToFlux(
            new ParameterizedTypeReference<
                ServerSentEvent<JobProgress>>() {}
        );
    });
```

Code trên chỉ minh họa cách kiểm tra **header trước khi consume body**. Khi `exchangeToFlux` nhận callback trả Flux, việc tiêu thụ body thuộc trách nhiệm callback; đừng gọi `releaseBody` trước khi đọc hoặc bỏ quên response body khi tự điều khiển low-level client.

### Khi nào nên kiểm tra bytes thô?

Một test kiểu/DTO giúp khẳng định codec parse SSE nhưng có thể che khác biệt framing nếu codec cả hai phía cùng sai. Nếu ứng dụng phải tương thích **browser EventSource hoặc proxy cụ thể**, bổ sung test quan sát HTTP raw response (dùng client nhận text chunks) và assert `text/event-stream`, khung có `id:`, `event:`, `data:`, dòng trống. Không giả định mỗi network chunk tương ứng đúng một event; TCP có thể chia/gộp bytes tùy ý.

## 11. Kết nối dài không kết thúc: hủy subscription đúng cách

Với luồng event liên tục, bài test nên **nhận một số event rồi chủ động hủy**. Sau đó phải kiểm tra server nhận tín hiệu cancellation và giải phóng tài nguyên.

### 11.1. Chỉ nhận N event rồi cancel

```java
StepVerifier.create(liveEvents)
    .expectNextCount(2)
    .thenCancel()
    .verify(Duration.ofSeconds(10));
```

`thenCancel()` phát cancellation từ subscriber test. Nó không phải `onComplete` từ server. Nếu source có side effect cleanup ở `doFinally(CANCEL)`, hãy quan sát một dấu hiệu khác sau khi `verify(...)` trả về.

### 11.2. Test source có thể quan sát subscription và cancellation

```java
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;
import reactor.core.publisher.SignalType;

class ControllableProgressSource implements JobProgressSource {

    final Sinks.Many<ProgressChange> sink =
        Sinks.many().multicast().onBackpressureBuffer();

    final CountDownLatch subscriberReady = new CountDownLatch(1);
    final AtomicReference<SignalType> terminalSignal =
        new AtomicReference<>();

    @Override
    public Flux<ProgressChange> eventsFor(
            UUID jobId, String lastEventId) {
        return sink.asFlux()
            .doOnSubscribe(s -> subscriberReady.countDown())
            .doFinally(terminalSignal::set);
    }
}
```

Fixture này chủ ý dùng một sink do **một test sở hữu**. `multicast().onBackpressureBuffer()` có thể buffer khi chưa/không có downstream demand; **đừng dùng sink không giới hạn như một production solution cho hàng nghìn SSE connections**. Nếu cần nhiều test cùng class, tạo instance mới theo test hoặc reset mọi state và tránh parallel interference.

### 11.3. HTTP cancellation test có oracle server-side

```java
@Test
void cancellingHttpSubscriptionReleasesServerStream()
        throws Exception {
    UUID jobId = UUID.randomUUID();

    Flux<ServerSentEvent<JobProgress>> liveEvents =
        client.get()
            .uri("/api/jobs/{id}/events", jobId)
            .accept(MediaType.TEXT_EVENT_STREAM)
            .retrieve()
            .bodyToFlux(new ParameterizedTypeReference<
                ServerSentEvent<JobProgress>>() {});

    StepVerifier.create(liveEvents)
        .then(() -> {
            assertThat(source.subscriberReady.await(
                5, TimeUnit.SECONDS)).isTrue();

            source.sink.tryEmitNext(new ProgressChange(
                "501", "progress",
                new JobProgress(jobId, 10, Instant.now())
            ));
        })
        .expectNextMatches(e ->
            "501".equals(e.id())
            && e.data() != null
            && e.data().percent() == 10)
        .thenCancel()
        .verify(Duration.ofSeconds(10));

    await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
            assertThat(source.terminalSignal.get())
                .isEqualTo(SignalType.CANCEL));
}
```

Đây là mẫu phương thức nằm trong **lớp test riêng** inject `ControllableProgressSource source` làm `JobProgressSource` bean của controller, `WebClient client` và dependencies AssertJ/Awaitility. Cần bảo đảm test source đã được inject qua `@TestConfiguration/@Primary`; không dùng chung với `DeterministicStreamConfig` của test hữu hạn. `Instant.now()` chỉ tạo timestamp thử, không nên assert thời gian tuyệt đối.

**Hai lý do cần chờ có giới hạn:** subscription tới server được thiết lập bất đồng bộ, và tín hiệu client cancel có thể mất một khoảng ngắn mới lan tới server. Không chỉ assert `terminalSignal` ngay sau `thenCancel` nếu runtime chưa thông báo.

### 11.4. Phân biệt “cancel đã xảy ra” với “resource đã giải phóng”

Một `SignalType.CANCEL` chứng minh tín hiệu đã đến reactive publisher được bọc bởi `doFinally`. Để chứng minh không leak, cần thêm oracle:

- Listener được remove khỏi registry theo `jobId`/subscription ID.
- Counter active streams trở về giá trị ban đầu.
- Database cursor/connection trả về pool.
- Scheduled heartbeat task bị dispose.
- Queue của client bị hủy hoặc giới hạn, không tiếp tục giữ events.

Với HTTP client, cancel không nhất thiết làm browser `EventSource` tự đóng; đây là hai client API khác nhau. Nếu đang test browser UI, cần gọi `eventSource.close()` thật và quan sát reconnect logic.

## 12. Server hoàn tất: có cần ngăn reconnect không?

Với job hữu hạn, server có thể phát:

```text
id: 103
event: completed
data: {"jobId":"22222222-2222-4222-8222-222222222222","percent":100}

```

Rồi publisher `onComplete` và response HTTP kết thúc. `WebClient.bodyToFlux` có thể nhận `onComplete`. Nhưng trình duyệt `EventSource` theo cơ chế SSE thường thử kết nối lại khi stream đóng mà chưa được `close()`.

### Thiết kế client browser

```javascript
const source = new EventSource("/api/jobs/" + jobId + "/events", {
  withCredentials: true
});

source.addEventListener("progress", event => {
  const payload = JSON.parse(event.data);
  updateProgressBar(payload.percent);
});

source.addEventListener("completed", event => {
  const payload = JSON.parse(event.data);
  renderFinishedJob(payload);
  source.close(); // Ngừng auto-reconnect và giải phóng client.
});

source.onerror = () => {
  // Không luôn xem error là job thất bại:
  // browser có thể đang tự reconnect sau network drop.
};
```

`withCredentials` và CORS/cookie policy phải được thiết kế đúng nếu frontend và backend khác origin; ví dụ client-side này chỉ minh họa hành vi close. `EventSource` chuẩn không có API gửi arbitrary request headers; nếu hệ thống bắt buộc bearer token trong `Authorization`, phải dùng chiến lược xác thực phù hợp (cookie/session, proxy, client custom hỗ trợ headers hoặc phương án khác), **không nhét access token vào query string** như lựa chọn mặc định.

### Khi nào HTTP 204 có ích?

Nếu client vẫn reconnect với `Last-Event-ID` cuối của một job đã kết thúc, server có thể nhận ra không còn stream và trả `204 No Content` để thông báo browser EventSource **không thử reconnect nữa**. Đây là policy endpoint cần test, không phải tác dụng phụ tự động của việc phát `event: completed`.

### Chuyển trạng thái server/client đúng contract

| Trạng thái job | Server khi GET | Client nên làm |
| --- | --- | --- |
| Đang xử lý | `200 text/event-stream`, events/heartbeat | Giữ stream, tự reconnect nếu đứt |
| Đã xử lý xong nhưng vừa nhận completed | Event `completed` rồi stream có thể đóng | `EventSource.close()` sau xử lý |
| Client reconnect sau khi job hoàn tất | `204` hoặc replay completed theo policy | Ngừng reconnect khi 204, hoặc đóng sau completed |
| Job không có quyền | Auth error trước khi stream | Không coi là tiến độ; xử lý auth |
| Cursor quá cũ | Snapshot/resync/`410` theo contract | Tải snapshot, mở lại theo cursor mới |

**Không dùng** `event: done` hoặc chuỗi `[DONE]` như một quy tắc phổ quát của SSE: chúng là **quy ước ứng dụng**, không phải lệnh đặc biệt bắt buộc mà browser tự hiểu và đóng kết nối.

## 13. Reconnect, Last-Event-ID và phát lại dữ liệu

Khi browser `EventSource` đang mở một stream mà kết nối đứt, browser có thể tự tạo request mới. Nếu trước đó đã nhận:

```text
id: 101
event: progress
data: {"percent":15}

id: 102
event: progress
data: {"percent":45}

```

request reconnect có thể mang:

```http
GET /api/jobs/22222222-2222-4222-8222-222222222222/events HTTP/1.1
Accept: text/event-stream
Last-Event-ID: 102
```

**Contract cần định nghĩa:** server nên phát lại từ event **sau ID 102** (ví dụ 103), không bắt client nhớ một `offset` bí mật khác. Tuy nhiên, `Last-Event-ID` chỉ là dữ liệu client gửi: cần xác minh ID thuộc job/tenant/user được phép, có trong retention và không bị giả mạo để bỏ qua những sự kiện quan trọng.

### 13.1. Query từ event log bền vững

Một thiết kế đơn giản lưu mỗi event có sequence tăng theo job:

```sql
-- Schema minh họa; migration thực thuộc ứng dụng.
CREATE TABLE jobs (
    id UUID PRIMARY KEY,
    status TEXT NOT NULL
);

CREATE TABLE job_events (
    job_id UUID NOT NULL REFERENCES jobs(id),
    sequence BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    percent INTEGER NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (job_id, sequence)
);

CREATE INDEX idx_job_events_recent
    ON job_events (job_id, sequence);
```

Ví dụ query cho cursor số:

```sql
SELECT sequence, event_type, percent, occurred_at
FROM job_events
WHERE job_id = :jobId
  AND sequence > :lastSequence
ORDER BY sequence ASC;
```

Nếu server dùng `id: <sequence>`, test cần xác minh sequence tăng **theo đúng job** và query có điều kiện `job_id`; thiếu filter là lỗi rò dữ liệu giữa job. Không coi sequence toàn hệ thống luôn liên tục nếu DB phát số theo transaction có rollback; chỉ cần thứ tự phù hợp chính sách.

### 13.2. Race giữa replay và subscribe live

Một lỗi tinh vi:

1. Server query các event `>102` ở PostgreSQL, đến lúc đó có 103.
2. Event 104 commit.
3. Server **sau đó mới** subscribe Kafka/live source.
4. Event 104 không nằm trong query cũ và cũng không tới subscriber mới → **mất event**.

```mermaid
sequenceDiagram
    participant Client as Reconnect client
    participant API as SSE server
    participant DB as PostgreSQL
    participant Live as Live event source
    Client->>API: Last-Event-ID: 102
    API->>DB: SELECT sequence > 102
    DB-->>API: event 103
    Note over API,Live: Event 104 phát trong khoảng chuyển tiếp
    API->>Live: Subscribe live
    Live-->>API: event 105
    API-->>Client: 103, 105 (mất 104)
```

**Giải pháp cần thiết kế rõ:** dùng log/offset có thể đọc liên tục, subscribe live trước rồi đọc phần backlog với dedup theo sequence, hoặc nguồn phát hỗ trợ consumer offset/replay. Test phải tạo event ở ranh giới chuyển tiếp để chứng minh **không mất event 104 và không gửi trùng trái policy**.

### 13.3. Event cũ vượt retention

Nếu event 102 đã bị xóa:

- API có thể trả một snapshot trạng thái hiện tại rồi bắt đầu stream từ cursor mới.
- Hoặc trả `410 Gone`/mã lỗi đã quy định để client tải lại snapshot.
- Hoặc trả một event `resync-required` có dữ liệu hành động cho client.

Đừng trả im lặng `200` với stream không có event khiến người dùng bị kẹt ở 45% không biết cần tải lại. Chọn một policy, ghi thành contract và test.

### 13.4. Bài test Last-Event-ID

```java
Flux<ServerSentEvent<JobProgress>> resumed = client.get()
    .uri("/api/jobs/{id}/events", jobId)
    .header("Last-Event-ID", "102")
    .accept(MediaType.TEXT_EVENT_STREAM)
    .retrieve()
    .bodyToFlux(new ParameterizedTypeReference<
        ServerSentEvent<JobProgress>>() {});

StepVerifier.create(resumed)
    .expectNextMatches(e -> "103".equals(e.id()))
    .thenCancel()
    .verify(Duration.ofSeconds(10));
```

Test này yêu cầu test source/storage thực có event `103` sau cursor `102`; không dùng deterministic source ở mục 9 nếu nó bỏ qua `lastEventId` rồi tuyên bố replay đã được kiểm chứng.

### 13.5. Duplicate event và idempotent client

SSE reconnect có thể phát trùng event cuối do cursor chưa được cập nhật hoặc backend dùng at-least-once source. Với progress có thể áp dụng “chỉ nhận sequence mới hơn”; với event kích hoạt nghiệp vụ như trừ tiền, không được dùng UI event làm nơi duy nhất đảm bảo exactly-once. Server/business consumer cần idempotency ở nguồn sự thật.

## 14. Heartbeat và idle timeout: khi nào kết nối bị đóng?

Một SSE connection có thể im lặng nhiều phút. Server vẫn chạy, nhưng gateway coi HTTP response không có bytes là idle và đóng kết nối. Heartbeat comment có thể tránh một số loại **idle timeout**, nhưng phải tính nhiều tầng:

| Tầng | Timeout/giới hạn | Test cần chú ý |
| --- | --- | --- |
| Browser/HTTP client | Network/response read timeout | Có tự reconnect không? Có giới hạn backoff? |
| Reverse proxy/gateway | Idle timeout, response buffering | Heartbeat có thực sự đến client? |
| Web server | Async request timeout, connection idle timeout | Kết nối bị chấm dứt sau khoảng bao lâu |
| Load balancer | Idle connection timeout | Cần heartbeat nhỏ hơn ngưỡng có margin |
| Application | Job TTL, subscription timeout | Khi nào đóng stream theo nghiệp vụ |
| Kafka/DB source | Lag, consumer timeout, retention | Không tự coi mất event là HTTP timeout |

### 14.1. Đo theo hành vi, không theo từng millisecond

Một heartbeat mỗi 15 giây không bảo đảm mỗi 15.000 ms luôn có byte qua proxy: scheduler delay, buffering và congestion có thể xảy ra. Test nên kiểm tra **giới hạn cho phép và các điều kiện cuối**, thay vì assert chính xác timestamp.

Ví dụ oracle:

```text
Given: SSE connection đang mở nhưng job chưa có progress mới.
When: qua hơn một chu kỳ heartbeat đã định.
Then: network client vẫn đang nhận comment/bytes hoặc
      proxy không cắt connection trong điều kiện thử nghiệm.
And: không tạo business event giả hoặc đổi Last-Event-ID.
```

Nếu WebClient decoder chỉ trả `ServerSentEvent` chứa data, heartbeat comment có thể không hiện ra như một item nghiệp vụ; khi cần xác minh bytes heartbeat thực, dùng client xem raw stream hoặc instrumentation server.

### 14.2. Không ngộ nhận heartbeat thành bảo đảm live

Heartbeat comment chỉ chứng tỏ phía server *cố gắng* phát bytes. Đường truyền có thể half-open; server chưa phát hiện disconnect cho đến lần write/timeout. Hệ thống cần cleanup khi runtime thông báo cancel/error/timeout, đồng thời có giới hạn thời gian subscription và resource quotas.

### 14.3. Test lỗi mạng có kiểm soát

Khi cần đo ranh giới TCP/proxy thay vì chỉ Reactor cancellation:

1. Chạy embedded server cổng động.
2. Đặt proxy lỗi trong test (nếu thật sự cần) giữa WebClient và server.
3. Mở stream và nhận event đầu.
4. Ngắt network ở proxy hoặc đóng HTTP response phía client.
5. Xác minh client reconnect/fail theo policy; server giảm active subscription và không leak.

Không tự kết luận một `StepVerifier.thenCancel()` kiểm tra mọi dạng lỗi TLS, DNS, gateway hoặc network partition. Những trường hợp ấy là integration/soak test chuyên biệt.

## 15. Spring MVC SseEmitter: cùng hợp đồng, vòng đời khác WebFlux

Một ứng dụng Spring MVC/Servlet có thể dùng `SseEmitter` thay vì `Flux`:

```java
import java.io.IOException;
import java.util.UUID;

import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

@RestController
@RequestMapping("/api/jobs")
class MvcJobEventsController {

    private final JobEmitterRegistry registry;

    MvcJobEventsController(JobEmitterRegistry registry) {
        this.registry = registry;
    }

    @GetMapping(
        path = "/{jobId}/events",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    SseEmitter events(@PathVariable UUID jobId) {
        SseEmitter emitter = new SseEmitter(30_000L);

        registry.add(jobId, emitter);

        emitter.onCompletion(
            () -> registry.remove(jobId, emitter));

        emitter.onTimeout(() -> {
            registry.remove(jobId, emitter);
            emitter.complete();
        });

        emitter.onError(error ->
            registry.remove(jobId, emitter));

        return emitter;
    }
}
```

`JobEmitterRegistry` là component **giả định** do ứng dụng thiết kế, chẳng hạn lưu danh sách emitter theo job và có `add/remove` an toàn đa luồng. Code trên không tự phát events: một worker/registry sender gửi như sau:

```java
try {
    emitter.send(
        SseEmitter.event()
            .id("103")
            .name("progress")
            .data(
                new JobProgress(jobId, 45, Instant.now()),
                MediaType.APPLICATION_JSON
            )
    );
} catch (IOException | IllegalStateException ex) {
    registry.remove(jobId, emitter);
    emitter.completeWithError(ex);
}
```

Mẫu sender cũng giả định các biến `emitter`, `registry`, `jobId` nằm trong service có thật. Phải bảo đảm không gửi đồng thời vào cùng emitter theo cách không an toàn, không giữ emitter của client đã đóng trong registry.

### 15.1. Callback không tương đương

| Callback/call | Ý nghĩa | Điều test cần nhớ |
| --- | --- | --- |
| `emitter.send(...)` | Gửi một event hoặc comment tới response | Lỗi I/O có thể phát hiện client disconnect |
| `emitter.complete()` | Yêu cầu hoàn tất async response | Browser EventSource có thể reconnect |
| `emitter.completeWithError(...)` | Kết thúc do lỗi | Response có thể đã committed, không luôn đổi được status |
| `onCompletion(...)` | Request async hoàn thành | Cleanup registry |
| `onTimeout(...)` | Container báo async request timeout | Không đo exact milliseconds; cleanup |
| `onError(...)` | Async request gặp lỗi | Cleanup; callback có thể đến theo diễn tiến riêng |

Callback cleanup nên **idempotent** vì timeout, error, completion có thể liên quan cùng một request. Registry cần xử lý đồng thời an toàn. Với Servlet MVC, `SseEmitter` không tự cung cấp Reactive Streams backpressure như Flux; test tải và hạn chế queue/emitter càng quan trọng.

### 15.2. Timeout MVC không phải business completion

`new SseEmitter(30_000L)` cấu hình async timeout (có thể phụ thuộc container/config). Khi hết timeout, không được gửi một event `completed` giả nếu job thực chưa xong. Client có thể reconnect và yêu cầu `Last-Event-ID`. Phải phân biệt “timeout HTTP stream” với “job failed/finished”.

### 15.3. Test MVC async

`MockMvc` có `asyncStarted()` và `asyncDispatch(...)` hữu ích cho kiểm tra endpoint MVC async **hữu hạn**. Tuy nhiên, một SSE stream sống dài có thể không hoàn tất dispatch; nếu test luôn gọi `asyncDispatch` rồi chờ complete, nó có thể treo. Với lifecycle và disconnect, dùng HTTP client thật tới `RANDOM_PORT` thường rõ hơn.

```java
MvcResult result = mvc.perform(
        get("/api/jobs/{id}/events", jobId)
            .accept(MediaType.TEXT_EVENT_STREAM))
    .andExpect(request().asyncStarted())
    .andReturn();

// Chỉ asyncDispatch nếu controller/fixture thực sự được cho
// hoàn tất; không dùng cho một stream vô hạn.
```

## 16. Backpressure và slow client: không để stream ăn hết RAM

Một browser EventSource không cung cấp API application-level để gửi demand từng event cho server. Reactive Streams có backpressure trong pipeline server, nhưng **không tự bảo đảm** toàn hệ thống từ Kafka → DB → HTTP → browser có bộ nhớ hữu hạn.

Rủi ro:

- Source tạo 10.000 events/s nhưng client chỉ đọc 10 events/s.
- Ứng dụng buffer không giới hạn theo connection → OOM.
- Một client chậm giữ nhiều pending bytes trong Netty/Servlet buffer.
- Broadcast job events cho 2.000 clients tạo 2.000 queue/scheduler không được dọn.
- Client disconnect nhưng event source vẫn subscribe Kafka/listener.

### Chọn chiến lược rõ

| Loại dữ liệu | Chiến lược có thể phù hợp | Test đặc trưng |
| --- | --- | --- |
| Progress cập nhật liên tục | Chỉ giữ snapshot mới nhất hoặc `onBackpressureLatest` | Slow client nhận trạng thái mới, không ăn RAM vô hạn |
| Audit/event cần đủ bản ghi | Dùng event log bền vững + cursor/replay | Không mất event, retention rõ |
| Notifications có thể gộp | Coalesce theo key/time window | Đúng business semantics |
| Dữ liệu không được mất | Bounded buffer và signal lỗi/reconnect | Quá tải có backpressure/fail rõ |
| MVC SseEmitter registry | Giới hạn emitter, queue và cleanup | Client đóng, registry giảm đúng |

Một đoạn Reactor minh họa:

```java
Flux<ProgressChange> bounded = source.eventsFor(jobId, cursor)
    .onBackpressureBuffer(
        128,
        dropped -> metrics.recordOverflow(jobId),
        BufferOverflowStrategy.ERROR
    )
    .doFinally(signal -> subscriptions.remove(jobId));
```

Đây là **mẫu chiến lược**, cần import `BufferOverflowStrategy` và định nghĩa `metrics`/`subscriptions` thật. `onBackpressureBuffer` không giải quyết mọi buffer ở TCP/proxy và có thể không giới hạn được một source sinh dữ liệu mà không tôn trọng demand. Test tải/soak cần quan sát heap, connection count, queue size và CPU khi có slow subscribers.

### Bài test slow client cần assert gì?

1. Tạo source phát nhiều progress events nhanh, client đọc chậm có chủ đích.
2. Đo số item pending hoặc lag/queue qua metric ứng dụng.
3. Nếu policy là latest-only, assert event cuối phản ánh trạng thái mới; không đòi nhận mọi bước trung gian.
4. Nếu policy yêu cầu mọi event, assert không mất sequence; xử lý overflow bằng reconnect/replay hoặc lỗi rõ.
5. Cancel client, assert queue/subscription được giải phóng.

Không áp đặt `onBackpressureLatest` cho audit logs quan trọng nếu ứng dụng không được phép bỏ bất kỳ event nào.

## 17. Dữ liệu và transaction: SSE phải phản ánh trạng thái đã commit

Một anti-pattern: service gọi `sink.tryEmitNext(...)` **trước khi PostgreSQL commit**. SSE client thấy `completed`, nhưng transaction sau đó rollback. UI báo thành công sai sự thật.

```mermaid
sequenceDiagram
    participant S as Application service
    participant DB as PostgreSQL
    participant SSE as SSE subscriber
    S->>DB: BEGIN; UPDATE job=COMPLETED
    S-->>SSE: Emit completed (quá sớm)
    DB-->>S: Constraint failure
    S->>DB: ROLLBACK
    Note over SSE,DB: Client thấy completed nhưng DB không completed
```

### Hợp đồng nhất quán gợi ý

- Job status và event tương ứng được lưu cùng transaction trong PostgreSQL, khi yêu cầu atomic.
- Subscriber chỉ thấy event **sau khi commit** hoặc có quy tắc rõ cho tentative/provisional events.
- Khi client reconnect, có thể truy vấn event log/snapshot bền vững.
- Kafka/outbox publisher chạy hậu commit; không coi sự kiện vừa đưa vào memory sink là bền vững.

### Transactional outbox

```text
BEGIN PostgreSQL transaction
  UPDATE jobs SET status='COMPLETED' WHERE id=...
  INSERT job_events(..., sequence=103, event_type='completed')
  INSERT outbox_events(..., event_id=...)
COMMIT
  ↓
Publisher đọc outbox đã commit
  ↓
Kafka listener / local fan-out
  ↓
SSE client nhận completed
```

Một bài test repository đơn thuần chỉ chứng minh row được ghi/flush; một bài API-to-DB cần kiểm tra dữ liệu đã commit. Một bài SSE integration có thể kiểm tra **client không nhận completed trước commit**, nhưng cần phương tiện điều khiển transaction/worker một cách chắc chắn, không dùng `sleep` để đoán.

### `@TransactionalEventListener(AFTER_COMMIT)` có giới hạn

Spring có thể kích hoạt listener sau commit với `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)`. Nó giảm rủi ro phát sự kiện trước rollback, nhưng event in-memory có thể mất nếu process chết ngay sau DB commit và trước khi publish. Nếu cần delivery bền vững hoặc cross-instance, dùng outbox/Kafka/log sự kiện theo thiết kế.

**Đặc biệt với test:** `@Transactional` trên JUnit test có thể khiến application service `REQUIRED` join transaction của test rồi rollback mặc định; `AFTER_COMMIT` listener không chạy. Vì vậy, khi kiểm tra stream từ event hậu commit, nên **không bọc toàn bộ API/SSE test bằng test-managed transaction**.

## 18. PostgreSQL Testcontainers: kiểm chứng replay sau commit

Khi SSE contract có `Last-Event-ID` và DB là event log, dùng PostgreSQL container thật giúp kiểm tra schema, cursor, transaction và dữ liệu replay.

### 18.1. Cấu hình JUnit/Spring Boot

```java
import org.junit.jupiter.api.Tag;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Tag("integration")
@Tag("sse")
@Tag("database")
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("test")
class JobSseReplayIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    // @Autowired JdbcTemplate, @LocalServerPort, WebClient
    // và fixture methods ở các đoạn sau.
}
```

Ví dụ giả định Spring Boot/Spring JDBC/PostgreSQL driver, Testcontainers JUnit/PostgreSQL, Docker và Flyway/Liquibase migration của ứng dụng đã sẵn sàng. `@DynamicPropertySource` sử dụng host/port động của container, không hardcode `localhost:5432`.

### 18.2. Seed fixture đã commit

```java
UUID jobId = UUID.randomUUID();

jdbc.update(
    "INSERT INTO jobs(id, status) VALUES (?, 'RUNNING')",
    jobId
);

jdbc.update(
    """
    INSERT INTO job_events(
        job_id, sequence, event_type, percent, occurred_at
    ) VALUES (?, 101, 'progress', 15, ?),
             (?, 102, 'progress', 45, ?),
             (?, 103, 'completed', 100, ?)
    """,
    jobId, Timestamp.from(Instant.parse("2027-03-01T08:00:00Z")),
    jobId, Timestamp.from(Instant.parse("2027-03-01T08:01:00Z")),
    jobId, Timestamp.from(Instant.parse("2027-03-01T08:02:00Z"))
);
```

Đây là fixture code đặt trong test đã có `JdbcTemplate jdbc` và imports. Khi test method **không có `@Transactional`**, các JDBC updates thông thường được commit theo auto-commit/transaction configuration của project. Nếu dự án cấu hình khác, cần commit fixture tường minh trước HTTP request thread khác.

### 18.3. Bài test replay qua HTTP

```java
Flux<ServerSentEvent<JobProgress>> resumed = client.get()
    .uri("/api/jobs/{id}/events", jobId)
    .header("Last-Event-ID", "102")
    .accept(MediaType.TEXT_EVENT_STREAM)
    .retrieve()
    .bodyToFlux(new ParameterizedTypeReference<
        ServerSentEvent<JobProgress>>() {});

StepVerifier.create(resumed)
    .expectNextMatches(e ->
        "103".equals(e.id())
        && "completed".equals(e.event())
        && e.data() != null
        && e.data().jobId().equals(jobId)
        && e.data().percent() == 100)
    .thenCancel()
    .verify(Duration.ofSeconds(10));
```

**Giới hạn:** đây là một test đúng về replay nếu `JobProgressSource` implementation **thật sự đọc `job_events` từ PostgreSQL** và lọc `sequence > last`. Nó không kiểm tra Kafka live fan-out nếu phần đó không được chạy. Nếu stream hữu hạn tự complete ngay sau event 103, có thể dùng `expectComplete()` thay `thenCancel()` theo policy.

### 18.4. Kiểm tra rollback và không phát sự kiện sai

Một test độc lập có thể:

1. Tạo job đã commit, mở SSE và thiết lập subscriber readiness.
2. Dùng bean application thật bắt đầu transaction cập nhật job.
3. Sau khi insert event nhưng **trước commit**, tạo lỗi kiểm soát để rollback.
4. Đảm bảo `job_events` không có event giả sau rollback.
5. Đảm bảo subscriber không nhận event completed của transaction thất bại.

**Không** assert “không có event” ngay sau khi trigger lỗi nếu publisher/worker còn đang xử lý. Cần đồng bộ theo terminal signal của transaction/job, rồi kiểm tra. Với event không bao giờ đến, một assertion âm tính chỉ chứng minh **trong một khoảng/điều kiện đã biết**, không thể chứng minh “không bao giờ” trong thời gian vô hạn.

## 19. Kafka và SSE: mô hình fan-out cần thêm ranh giới

Khi nhiều Spring Boot instances cùng phục vụ SSE clients, events có thể đi:

```mermaid
flowchart LR
    Worker["Progress worker"] --> PG[("PostgreSQL job_events + outbox")]
    PG --> Pub["Outbox publisher"]
    Pub --> Kafka[("Kafka Testcontainer")]
    Kafka --> C1["Application instance A"]
    Kafka --> C2["Application instance B"]
    C1 --> SSE1["SSE client A"]
    C2 --> SSE2["SSE client B"]
    Replay["Reconnect client"] --> PG
```

**Lưu ý quan trọng về Kafka consumer groups:** nếu hai app instances nằm trong **cùng consumer group**, một record thuộc một partition thường chỉ được một consumer trong group xử lý; **không mặc định mỗi instance đều nhận cùng event để fan-out tới local SSE subscribers**. Muốn mọi node nhận sự kiện liên quan, phải thiết kế pub/sub topology (group khác nhau theo node, shared broker/cache, sticky routing, hoặc fan-out khác) đúng nhu cầu.

### Kiểm thử theo các lớp

| Kịch bản | Ranh giới thật | Oracle |
| --- | --- | --- |
| Event lưu sau commit | Service → PostgreSQL/outbox | Row và event payload đúng |
| Publish Kafka | Outbox publisher → Kafka container | Record key, topic, event ID |
| Kafka → SSE | Kafka listener → controller → WebClient | Frame SSE đúng event ID/type/data |
| Reconnect sau ngắt | `Last-Event-ID` → DB log → SSE | Replay không thiếu/gửi sai tenant |
| Hai instance | Broker/fan-out và hai server contexts | Subscribers ở hai node nhận đúng theo topology |

Với Kafka, dùng `eventId`/`jobId` riêng, correlation ID, consumer group/topic được cô lập. Chờ kết quả qua Awaitility/StepVerifier với timeout. Nếu cần khẳng định một record **không** gây event, phải biết listener đã xử lý/ack hoặc đưa tới DLQ trước khi kết luận.

### Client lag và retention

Nếu client ngắt quá lâu, Kafka và DB event retention có thể không đủ để replay. SSE cursor không giải quyết được nguồn đã xóa dữ liệu. Contract phải nói rõ lúc nào client phải tải snapshot mới và cách handle các event bị lược bỏ.

## 20. Authentication, CORS và bảo mật khi giữ stream lâu

Một HTTP GET stream có thể kéo dài hàng chục phút, dài hơn lifetime của access token hoặc quyền của người dùng.

### Các quyết định cần nêu rõ

- **Authentication ban đầu:** cookie/session, token hoặc cơ chế khác được trình duyệt/HTTP client hỗ trợ.
- **Authorization theo job/tenant:** không cho client tự chọn `jobId` của người khác.
- **CORS:** nếu frontend khác origin, thiết lập `Access-Control-Allow-Origin`/credentials đúng theo môi trường, không kết hợp wildcard với credentials tùy tiện.
- **Quyền thay đổi giữa chừng:** quyết định stream có bị revoke/close khi user mất quyền hay không.
- **Reconnect:** cần kiểm tra quyền lại cho request mới, không dựa vào quyền đã được kiểm tra ở kết nối cũ.
- **DoS/quota:** giới hạn số SSE connections theo user/IP/tenant, giới hạn buffer và timeout.
- **Logs:** không ghi raw access token, PII, signed URLs trong event logs hoặc metrics.

`EventSource` chuẩn trong browser **không có API native thêm arbitrary header**. Nếu backend yêu cầu `Authorization: Bearer ...` và client là native EventSource, cần cơ chế xác thực khác phù hợp hoặc một thư viện transport thay thế. Tránh truyền token dài hạn qua URL query vì dễ rò vào logs, history và proxies.

### Bài test an toàn dữ liệu

```text
Given: User A sở hữu job A; User B không có quyền.
When: User B gửi GET /api/jobs/{jobA}/events.
Then: Server từ chối trước khi mở stream có dữ liệu.
And: Không có progress của job A được gửi tới B.
When: User A nối lại bằng Last-Event-ID cũ.
Then: Server kiểm tra quyền tại reconnect.
```

Với Spring Security, test cần principal/token hợp lệ và filter chain thật nếu mục tiêu kiểm tra security boundary. Một `@WebFluxTest` loại bỏ security filters hoặc mock authorization có thể là unit/slice test đúng cho phần khác, nhưng không chứng minh stream an toàn.

## 21. Proxy, HTTP/1.1, HTTP/2 và response buffering

Một controller WebFlux phát event đúng nhưng browser sau gateway vẫn không thấy gì. Nguyên nhân có thể do **proxy buffer** hoặc timeouts.

### Những rủi ro thực tế

- Reverse proxy có thể gom response chunks đến một ngưỡng kích thước rồi mới flush.
- Gzip/compression/filter có thể làm thay đổi thời điểm phát bytes.
- HTTP/1.1 có giới hạn số kết nối đồng thời theo browser/origin; nhiều tab EventSource cùng origin có thể cạnh tranh connection slots.
- HTTP/2 multiplexing thay đổi giới hạn thực tế nhưng còn phụ thuộc cấu hình server/proxy.
- Gateway/server có thể đặt idle timeout nhỏ hơn heartbeat interval.
- Server có thể commit header `200` trước khi xảy ra lỗi về authorization/source; khi đó không còn khả năng dễ dàng đổi HTTP status.

### Chọn lớp test

1. **Local RANDOM_PORT:** chứng minh controller, codecs và socket streaming trong Spring Boot.
2. **Staging qua proxy thật:** chứng minh proxy không buffer vô hạn, heartbeat/timeout và HTTP/2 behavior phù hợp.
3. **Browser E2E:** xác minh EventSource reconnect, `close()`, credentials/CORS và hiển thị UI.

Không dùng một bài `MockMvc` duy nhất rồi kết luận production ingress đã xử lý response streaming đúng. Nếu proxy/gateway là ranh giới rủi ro, nó phải nằm trong đường test.

## 22. Khi nào có thể nói kết nối “đã đóng”?

Một sự nhầm lẫn phổ biến là test thấy client gọi `cancel()` rồi lập tức tuyên bố “server đã giải phóng mọi tài nguyên”. Thực tế có ít nhất năm mốc:

```text
T0  Client chủ động EventSource.close() / cancel subscription / đóng tab
    ↓
T1  HTTP transport nhận FIN/RST hoặc xử lý hủy đọc response
    ↓
T2  Runtime Spring/Servlet/Netty báo cancel, completion, timeout hoặc error
    ↓
T3  Application remove listener/emitter, dispose timers, giải phóng queue
    ↓
T4  Job/background processing được xử lý theo policy riêng
```

**Không đồng nhất T3 với T4:** người dùng đóng trang theo dõi tiến độ không nhất thiết có quyền hủy **job xử lý tài liệu** ở server. Job có thể tiếp tục chạy và ghi event log để người dùng reconnect. Nếu sản phẩm muốn “đóng SSE đồng nghĩa hủy job”, đó phải là một **business contract riêng**, cần authentication, quyền hủy và test riêng.

### 22.1. Oracle đúng cho thời điểm đóng

| Muốn chứng minh | Quan sát ở đâu? | Giới hạn |
| --- | --- | --- |
| Client đã ngừng consume | `Disposable.isDisposed()`, EventSource readyState/close, StepVerifier cancel | Chưa chứng minh server đã biết |
| Runtime server nhận hủy | WebFlux `doFinally(CANCEL)` hoặc servlet callbacks | Chưa chứng minh mọi resource đã release |
| Emitter/listener bị remove | Registry count theo subscription ID | Cần đảm bảo không remove nhầm subscriber khác |
| Heartbeat scheduler dừng | Disposable/active timer count | Không dừng job xử lý nền nếu không thuộc policy |
| Connection không leak | Metrics/pool/socket counts trước-sau với ngưỡng | Cần đợi cleanup hữu hạn, không assert tức thì |
| Job hoàn tất | PostgreSQL committed status / terminal event | Không đồng nghĩa HTTP socket đóng |
| Browser ngừng reconnect | Quan sát không có request reconnect sau `close()` hoặc HTTP 204 | Phải có thời gian quan sát và test client browser thật |

### 22.2. Test hai subscribers: đóng A không được ảnh hưởng B

Một bài integration có giá trị tạo **hai SSE connections** tới cùng `jobId`:

1. Client A và B cùng subscribe; dùng readiness signal để biết server đã đăng ký cả hai.
2. Phát event 101, cả A và B nhận.
3. Client A cancel; chờ registry count giảm từ 2 xuống 1.
4. Phát event 102; B vẫn nhận, A không được gửi thêm qua subscription đã hủy.
5. Client B cancel; chờ registry count bằng 0.

Nếu registry lưu một `SseEmitter` duy nhất theo `jobId` và cleanup của A xóa cả B, test này bắt bug. Với WebFlux, dùng counter/subscription identifier theo connection; tránh dùng một `AtomicReference` duy nhất làm oracle cho hai subscribers vì tín hiệu cancel của B có thể ghi đè A.

### 22.3. Không khẳng định “không gửi thêm” quá sớm

Nếu A đã `cancel`, một frame đã nằm trong socket buffer trước T0 vẫn có thể đang trên đường truyền; test không được đòi khôi phục frame đã gửi. Ý nghĩa cần kiểm tra là **server ngừng enqueue/send các sự kiện mới cho subscriber đã hủy sau khi hủy được quan sát** và giải phóng resource. Dùng event ID/correlation để phân biệt event mới phát **sau** T2 với bytes đã buffered từ trước.

### 22.4. Đo độ trễ cleanup có ngưỡng

```java
clientSubscription.dispose();

await()
    .atMost(Duration.ofSeconds(5))
    .pollInterval(Duration.ofMillis(50))
    .untilAsserted(() ->
        assertThat(subscriptionRegistry.activeFor(jobId))
            .isZero());
```

Đoạn code là skeleton: `clientSubscription`, `subscriptionRegistry` do ứng dụng/test xây dựng. Timeout 5 giây chỉ là **ngưỡng minh họa**; không dùng làm SLA production khi chưa đo thực tế. Assert count của **subscription riêng** tốt hơn tổng số active streams toàn server dùng chung vì test khác có thể mở kết nối đồng thời.

## 23. Kiểm tra các lỗi trong lúc stream đang mở

Một endpoint thông thường có thể trả HTTP 500 khi exception xảy ra trước khi gửi response. Với SSE dài, lỗi có thể xảy ra **sau khi server đã gửi header 200 và vài sự kiện**. Khi đó không thể đơn giản đổi HTTP status thành 500 như chưa có response.

### Những thời điểm lỗi cần phân biệt

| Thời điểm | Ví dụ | Hành vi và oracle |
| --- | --- | --- |
| Trước khi mở/commit stream | Job không tồn tại, không có quyền | Trả HTTP 404/403/401 phù hợp, không rò event |
| Ngay khi bắt đầu stream | Backend source khởi tạo lỗi | Status/error theo framework khi chưa commit, không mặc định mọi lỗi đều ra 500 JSON |
| Sau event 101 đã gửi | Kafka source mất kết nối | SSE error event nếu contract cho phép, hoặc HTTP stream error/close và reconnect |
| Khi client disconnect | `IOException` ở `SseEmitter.send` hoặc reactive cancel | Cleanup listener/queue, không log như business failure vô hạn |
| Khi heartbeat write fail | Socket/proxy đóng | Phát hiện lỗi và release resource |
| Sau terminal event | Stream chưa close/reconnect tiếp | Kiểm tra policy `completed`/`close()`/204 |

### Không nhầm `event: error` với HTTP status

```text
event: error
data: {"code":"SOURCE_UNAVAILABLE","retryable":true}

```

Đây là **một SSE business/application event** bên trong response HTTP có thể vẫn mang status `200`, không phải HTTP 500. Client có thể xử lý nội dung rồi đóng/reconnect theo contract. Cũng không nên phát chi tiết stack trace hoặc thông tin database nhạy cảm trong SSE `data`.

### Thử lỗi sau khi gửi một event

Một test source giả:

```java
Flux<ProgressChange> failingStream = Flux.concat(
    Flux.just(new ProgressChange(
        "101", "progress",
        new JobProgress(jobId, 10, fixedInstant)
    )),
    Flux.error(new IllegalStateException("source unavailable"))
);
```

Khi chạy qua HTTP thật, test nên assert:

1. Có thể nhận event `101` đầu tiên.
2. Sau đó stream dừng/error theo cách implementation xác định.
3. Server đã cleanup subscription.
4. Không phát `completed` giả.
5. Browser/consumer reconnect hay báo lỗi đúng policy.

Không assert một `500` mới được gửi **sau khi HTTP 200/header đã committed**. Test lỗi sớm và lỗi muộn phải tách riêng.

## 24. Thiết kế fixture, clock và timeout cho CI ổn định

### 24.1. Không dùng sleep làm bằng chứng ordering

Anti-pattern:

```java
Thread.sleep(2000);
assertThat(receivedEvents).hasSize(2);
```

Máy CI tải cao có thể xử lý chậm; ngược lại, hai events đến rất nhanh trước khi assert khiến test không phát hiện race. Dùng readiness latch, test-controlled source, `StepVerifier`, Awaitility và timeout hữu hạn.

### 24.2. Phân biệt virtual time với network time

`StepVerifier.withVirtualTime(...)` rất hữu ích để kiểm tra `Flux.interval`, timer, retry backoff **trong component Reactor được thiết kế hỗ trợ virtual scheduler**. Nó **không tua nhanh đồng hồ của Netty socket, browser, gateway hay PostgreSQL container**. Với HTTP streaming integration, dùng timeout thực đủ rộng và một source deterministic. Với logic scheduling, tách thành component test dùng virtual time để tránh chờ thật.

### 24.3. Data và clock có thể kiểm soát

- Dùng `UUID.randomUUID()` riêng cho `jobId`, `requestId`, `eventId`; tránh va chạm các lớp test.
- Dùng `Clock.fixed(...)` hoặc `Instant` cố định để assert timestamps trong DTO/golden JSON.
- Dùng sequence rõ `101,102,103` cho ordering; không dựa vào time resolution giữa hai event cùng millisecond.
- Dùng test publisher có method phát sự kiện sau readiness signal.
- Đừng để async source của test A tiếp tục phát vào server/consumer của test B.

### 24.4. Không để test transaction che commit

Với `@SpringBootTest(webEnvironment=RANDOM_PORT)`, HTTP server thường xử lý request ở thread khác; fixture trong test-managed `@Transactional` **chưa commit** có thể không nhìn thấy. Khi test SSE cần đọc `jobs`/`job_events` từ DB, seed và commit trước request. Cleanup sau test theo job ID riêng hoặc database/schema riêng.

Với `MockMvc` đồng bộ ở Spring MVC, method service `@Transactional(REQUIRED)` có thể join test transaction; một assertion đọc DB trong cùng thread có thể thấy dữ liệu chưa commit rồi rollback cuối test. Không dùng kiểu test đó để tuyên bố “SSE chỉ phát sau application commit”.

### 24.5. Context cache và container lifecycle

Spring TestContext cache `ApplicationContext` giữa test classes; Testcontainers `@Container static` thường được extension dừng sau class. Một cached context giữ datasource/connection cũ có thể trỏ đến container đã dừng. Dùng vòng đời container phù hợp với cache hoặc `@DirtiesContext` có chủ đích; không dùng nó như cleanup SSE event source mặc định.

### 24.6. Dọn subscriptions trước khi kết thúc test

Mỗi test streaming phải có cách kết thúc:

- Source hữu hạn hoàn tất `onComplete`.
- Test hủy subscription bằng `thenCancel()`/`dispose()`.
- Browser E2E gọi `EventSource.close()`.
- HTTP server/emitter registry được xác minh đã cleanup.

**Đừng để một test tạo stream vô hạn còn chạy trong JVM** rồi tiếp tục test kế tiếp; điều đó có thể làm suite treo, tăng thread/connection count và tạo event lạc.

## 25. Ma trận kiểm thử đầy đủ cho SSE

| # | Tình huống | Scope tối thiểu | Bằng chứng bắt buộc |
| --- | --- | --- | --- |
| 1 | HTTP 200 + media type đúng | HTTP server thật / WebTestClient | `text/event-stream` |
| 2 | Framing `id/event/data` và UTF-8 | HTTP/codec | 3 khung parse đúng, không gộp event |
| 3 | Nhiều dòng `data` | SSE parser/HTTP | Kết quả chứa newline đúng |
| 4 | Heartbeat comment | HTTP/raw/codec | Có bytes/comment; không thành business event |
| 5 | 3 events rồi server complete | WebClient + StepVerifier | Events đúng thứ tự, `onComplete` và cleanup |
| 6 | Stream sống dài, client cancel | HTTP integration | `CANCEL` tới server, listener được release |
| 7 | Hai subscribers, một đóng | HTTP integration | Subscriber còn lại tiếp tục nhận |
| 8 | Browser đóng sau `completed` | Browser/client E2E | Không reconnect tiếp |
| 9 | Server trả 204 trên reconnect | Browser/HTTP | EventSource dừng reconnect |
| 10 | Đứt mạng rồi reconnect | Browser/network test | `Last-Event-ID` được gửi/đọc theo policy |
| 11 | Replay từ cursor 102 | Source + PostgreSQL + HTTP | Chỉ nhận event ID lớn hơn 102 |
| 12 | Event đúng lúc hand-off replay/live | Concurrency integration | Không bỏ sót event giữa hai nguồn |
| 13 | Cursor hết retention | API/source | Snapshot/resync/410 theo contract |
| 14 | Source lỗi sau event đầu | HTTP lifecycle | Không gửi completed giả; cleanup |
| 15 | Idle timeout/gateway buffering | Staging/proxy test | Heartbeat được truyền và không bị buffer trái policy |
| 16 | Client không có quyền | Security + HTTP | Bị chặn trước khi lộ event |
| 17 | DB transaction rollback | PostgreSQL + source | Không phát terminal event đã rollback |
| 18 | Kafka fan-out | Kafka + SSE thật | Đúng topic/consumer topology, payload/cursor |
| 19 | Slow consumer | Performance/concurrency | Buffer hữu hạn, overflow theo policy |
| 20 | CI cleanup/isolation | Suite | Không leak thread, subscription, container, fixture |

**Không phải mọi test cần chạy mọi tầng.** Nên có nhiều test nhỏ cho source/parser/handler, vài integration test socket thật cho lifecycle quan trọng, và các bài staging/soak cho proxy/network khi rủi ro yêu cầu.

## 26. Anti-pattern khiến SSE integration test “xanh giả”

| Anti-pattern | Lỗ hổng bằng chứng | Cách sửa |
| --- | --- | --- |
| Chỉ assert HTTP 200 | Không biết event có đến không | Kiểm tra media type, id/type/data và thứ tự |
| Dùng `collectList().block()` với Flux vô hạn | Test treo | `take(n)` có cân nhắc hoặc `StepVerifier.thenCancel` |
| Gọi trực tiếp `controller.events()` rồi gọi đó là HTTP test | Chưa qua socket/HTTP codec | Dùng `RANDOM_PORT` khi cần network |
| Tạo business event bằng `Flux.just` rồi tuyên bố DB/Kafka đã được kiểm thử | Source là fake | Test riêng với PostgreSQL/Kafka thật |
| Để `@Transactional` trên test bao API MockMvc rồi assert event hậu commit | Test rollback, after-commit không chạy | Dùng application transaction thực |
| Coi server `onComplete` là client đóng vĩnh viễn | Browser có thể reconnect | Client `EventSource.close()` hoặc policy 204 |
| Chỉ cleanup ở `doOnComplete` | Client cancel không chạy callback ấy | `doFinally` và cleanup CANCEL/ERROR |
| Coi cancel client là server đã release resource ngay | Tín hiệu có độ trễ | Chờ registry/metric với timeout |
| Kiểm tra `Last-Event-ID` bằng source cố định bỏ qua cursor | Replay không thật | DB-backed source, assert event sau cursor |
| Không có test event giữa replay/live | Có thể mất event | Test race tại hand-off |
| Sleep cố định rồi assert không có event | Source có thể chưa hoàn tất | Terminal processing signal + bound |
| Dùng một registry/emitter cho mọi client cùng job | Đóng A xóa B | Hai subscribers test |
| `Flux` buffer không giới hạn | OOM dưới tải | Bounded policy và slow-consumer test |
| Coi heartbeat là business data | UI xử lý event giả | Comment heartbeat và parser đúng |
| Đòi status 500 sau khi HTTP 200 đã committed | Không thể đổi status như request thông thường | Kiểm tra SSE error/close/reconnect policy |
| Gửi event trước DB commit | UI thấy trạng thái bị rollback | Phát hậu commit/outbox và kiểm tra atomicity |
| Dùng một Kafka consumer group cho hai instance rồi kỳ vọng mỗi node nhận mọi record | Kafka load-balances trong group | Thiết kế fan-out topology đúng |
| Cleanup `TRUNCATE` trong DB chia sẻ | Xóa fixture test khác | UUID riêng, cleanup chọn lọc |
| Test chỉ chạy khi mở manual | CI không bảo vệ regression | Tag/task/test count trong pipeline |

## 27. Quy trình chẩn đoán khi SSE hỏng hoặc không đóng

```mermaid
flowchart TD
    A["SSE client thiếu event / stream bị treo"] --> B{"HTTP status & media type đúng?"}
    B -->|Không| C["Routing, security, Content-Type, codec"]
    B -->|Có| D{"Source có phát data?"}
    D -->|Không| E["Subscription readiness, DB commit, Kafka, backpressure"]
    D -->|Có| F{"Bytes tới client đúng lúc?"}
    F -->|Không| G["Proxy buffering, compression, heartbeat, flush"]
    F -->|Có| H{"Client parser/cursor đúng?"}
    H -->|Không| I["Frame, id, event, data, Last-Event-ID"]
    H -->|Có| J{"Stream cleanup khi close?"}
    J -->|Không| K["doFinally/CANCEL, SseEmitter callbacks, registry"]
    J -->|Có| L["Rà soát timing và assertion của test"]
```

### Bảng triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Bằng chứng ưu tiên |
| --- | --- | --- |
| `200` nhưng không nhận event | Source chưa subscribe, proxy buffer, không flush | Server emit metric và raw HTTP bytes |
| UI thấy event trùng sau reconnect | Replay at-least-once, cursor cũ | `Last-Event-ID`, event IDs, dedup policy |
| Mất event ngay khi reconnect | Race giữa query replay và live subscribe | Event log sequence, hand-off trace |
| Trình duyệt reconnect mãi sau completed | Client không gọi `close()`, server chỉ complete | Browser network requests, terminal handler |
| Không thấy heartbeat | Comment bị lọc ở decoder, scheduler không chạy, proxy buffer | Raw bytes/server logs |
| Stream đóng sau 60 giây | Gateway/server async/idle timeout | Timeout config theo từng hop |
| Dùng hết kết nối trong browser | Nhiều EventSource HTTP/1.1 cùng origin | Network tab, connection pooling |
| Active subscriptions không giảm | Cleanup chỉ ở complete, thiếu CANCEL | `doFinally`/registry metrics |
| Job bị hủy khi người dùng đóng trang dù không mong muốn | Nhầm lifecycle stream với business job | Domain cancellation policy |
| Test chạy riêng xanh, suite đỏ | Shared source, static counter, context cache, fixture | Correlation ID, per-test ownership |
| CI treo | Chờ Flux vô hạn hoặc test thiếu timeout | Thread dump, StepVerifier timeout |
| DB báo RUNNING nhưng UI thấy completed | Emit trước commit/rollback | Transaction logs và event source |
| Chỉ node A có event | Kafka consumer topology hoặc local fan-out | Topic/group/offset và per-node subscriber |
| Security test thấy dữ liệu job khác | Không filter tenant/job trên replay | Auth principal, query constraints |

### Theo dõi vận hành

Các metric hữu ích: số active SSE connections, số event gửi, tỷ lệ hoàn tất/cancel/error, duration, queue depth, subscriber lag, reconnect attempts, số cursor ngoài retention, lần source/Kafka lỗi và số stream bị gateway đóng. Tránh dùng `jobId` hoặc `userId` làm label metrics với cardinality không giới hạn; dùng trace/correlation ID trong logs có kiểm soát.

Khi lưu logs, không in raw token, PII hoặc toàn bộ `data` nếu chứa nội dung người dùng. Ghi thời điểm subscribe/cancel và sequence ID giúp phân tích race mà không cần đưa secrets vào báo cáo.

## 28. Bài thực hành: “ngắt xem, không ngắt job”

### Bối cảnh

Ứng dụng có endpoint `GET /api/jobs/{jobId}/events`, source đọc PostgreSQL event log và fan-out Kafka. Job chạy một phút, phát progress 10%, 30%, 70%, completed 100%. UI mở EventSource, đôi khi người dùng đóng tab rồi quay lại.

### Nhiệm vụ

1. Định nghĩa SSE contract `id/event/data/retry` với thứ tự ID và schema JSON.
2. Viết một HTTP integration test với source hữu hạn 3 events, verify media type, type/data/ID và completion.
3. Viết test client `thenCancel()` sau một event và assert server registry cleanup.
4. Mở hai subscribers; ngắt A và assert B vẫn nhận event tiếp theo.
5. Thiết kế replay query `sequence > Last-Event-ID`, kiểm tra ID 102 chỉ nhận 103/104.
6. Tạo test race khi event 104 xuất hiện giữa replay query và live subscribe.
7. Thử transaction rollback trước phát `completed`; client không được thấy completed sai.
8. Thử HTTP server hoàn tất rồi kiểm tra browser EventSource: nếu muốn không reconnect, UI gọi `close()` hoặc server trả 204 ở lần reconnect theo policy.
9. Thêm heartbeat comment và xác minh không bị coi là event nghiệp vụ.
10. Tạo một slow subscriber với buffer giới hạn và quan sát overflow/cleanup.

### Bộ test tối thiểu đề xuất

| Test name | Given | When | Then |
| --- | --- | --- | --- |
| `streamsFiniteEvents` | Deterministic source 101,102,103 | WebClient subscribe | Ba frames đúng, `onComplete` |
| `clientCancelReleasesRegistry` | Live source có subscriber | Nhận 101 rồi cancel | Registry count trở về 0 |
| `otherSubscriberContinues` | A và B cùng job | A disconnect, phát 102 | B nhận 102, A đã cleanup |
| `replaysAfterCursor` | PostgreSQL có events 101..103 | Request `Last-Event-ID: 102` | Chỉ nhận 103 theo contract |
| `doesNotEmitRolledBackCompletion` | Job RUNNING, transaction lỗi | Cố update completed rồi rollback | DB RUNNING, không completed event |
| `stopsReconnectingAfterCompleted` | Browser EventSource | Nhận terminal event | Client gọi close, không thêm GET |
| `releasesTimedOutEmitter` | MVC SseEmitter không phát data | Async timeout | Callback cleanup, emitter mất khỏi registry |
| `handlesExpiredCursor` | Retention đã xóa 101 | Reconnect với 101 | Snapshot/resync/410 theo policy |

### Bài thử sức phát hiện

Cố ý gây lần lượt các bug trong một nhánh thử nghiệm:

- Bỏ `id` khỏi khung SSE.
- Dùng `Flux.never()` nhưng test lại chờ `verifyComplete()`.
- Chỉ cleanup registry trong `doOnComplete`.
- Cho handler `completed` quên `eventSource.close()`.
- Replay từ `sequence >= last` thay vì `>` mà không có dedup.
- Query replay không filter theo `jobId` hoặc tenant.
- Phát completed trước khi transaction commit.
- Cho cả hai app instances dùng cùng Kafka consumer group nhưng lại đòi mọi node nhận record.

Mỗi bug cần khiến một test **thất bại ở assertion thể hiện invariant**, không phải chỉ vì test tự time out do thiết kế không có lối thoát. Khôi phục code sau khi thực hành.

### Câu hỏi tự đánh giá

1. SSE khác polling HTTP và WebSocket ở điểm nào?
2. Một SSE frame gồm các trường nào, dòng trống có vai trò gì?
3. Vì sao comment heartbeat không phải một business event?
4. `id:` khác field `eventId` bên trong JSON `data` ra sao?
5. Server `onComplete` có tự ngăn browser `EventSource` reconnect không?
6. HTTP `204` có ý nghĩa gì với EventSource reconnect?
7. `doOnComplete` và `doFinally(CANCEL)` khác nhau ở tình huống client đóng tab?
8. Một HTTP test có thể chứng minh server đã cleanup resources bằng những oracle nào?
9. Vì sao dùng `collectList()` trên luồng vô hạn là nguy hiểm?
10. Replay/query rồi subscribe live có thể làm mất event nào?
11. Khi client gửi `Last-Event-ID` quá cũ, server nên làm gì?
12. Khi dùng `SseEmitter`, cần đăng ký những callback cleanup nào?
13. Browser EventSource có backpressure ứng dụng tới server không?
14. Vì sao `@Transactional` trên test có thể che lỗi phát event trước/sau commit?
15. Vì sao dùng cùng consumer group Kafka không tự fan-out tới mọi application instance?
16. Muốn kiểm tra gateway buffering/idle timeout, `MockMvc` có đủ không?
17. Thế nào là event lỗi trong SSE khác với HTTP status 500?
18. Vì sao client cancel stream không đồng nghĩa phải hủy business job?

## 29. Checklist trước khi đưa SSE integration test vào CI

- [ ] Có hợp đồng rõ `text/event-stream`, event types, JSON schema, cursor, retention và terminal policy.
- [ ] Đã kiểm tra HTTP status/Content-Type trước khi consume stream.
- [ ] Test frame phân biệt `id`, `event`, `data`, `retry`, comment và dòng trống.
- [ ] Fixture dùng UUID/job IDs và sequence riêng, không phụ thuộc test khác.
- [ ] Test hữu hạn có `expectComplete` và timeout tổng hữu hạn.
- [ ] Test luồng dài dùng cancel/close đúng, không chờ vô hạn.
- [ ] Có oracle server-side cho cancellation và resource cleanup; không chỉ cancel client rồi kết luận.
- [ ] Hai subscribers cùng job: đóng một subscriber không đóng nhầm cái còn lại.
- [ ] Đã phân biệt HTTP stream hoàn tất với browser tự reconnect.
- [ ] Nếu client phải ngừng reconnect, có `EventSource.close()` hoặc policy HTTP 204.
- [ ] Có test reconnect với `Last-Event-ID` và replay event đúng theo cursor.
- [ ] Có xử lý cursor cũ quá retention, duplicate delivery và race replay/live.
- [ ] Heartbeat không tạo event nghiệp vụ giả hoặc thay đổi event ID.
- [ ] Timeout và proxy buffering được kiểm tra ở đúng ranh giới khi cần.
- [ ] Nếu dùng MVC `SseEmitter`, có callback completion/timeout/error và cleanup idempotent.
- [ ] Nếu dùng WebFlux, source không block event loop và có buffer/overflow policy.
- [ ] Đã xét slow client, connection quota và metrics active subscriptions.
- [ ] Events phản ánh DB commit thật; rollback không phát completed sai.
- [ ] Không dùng test-managed transaction để thay thế application commit trong API test.
- [ ] PostgreSQL Testcontainers chạy migration thật khi kiểm tra event log/replay.
- [ ] Kafka listener/producer đi qua broker thật nếu muốn chứng minh event delivery.
- [ ] Nếu có nhiều app instances, fan-out topology được test đúng theo Kafka consumer groups.
- [ ] Security/CORS kiểm tra quyền job/tenant và reconnect; không lộ bearer token qua URL/log.
- [ ] Test không tự tạo leak: tất cả subscriptions/emitter/executors được dừng và cleanup.
- [ ] Spring TestContext cache và Testcontainers lifecycle tương thích giữa các lớp.
- [ ] CI discover/execute đúng nhóm test, lưu test count, logs/metrics đã mask dữ liệu nhạy cảm.

## 30. Tổng kết

**SSE là một HTTP response sống lâu, vì vậy kết quả kiểm thử không thể chỉ là status 200 hay vài JSON objects đầu tiên.** Một bài kiểm thử tích hợp tốt phải xác định **ai sở hữu stream**, **frame được phát theo thứ tự và ID nào**, **điều gì xảy ra khi browser reconnect**, **khi nào server được phép đóng**, và **tài nguyên nào phải được giải phóng sau cancel, error hoặc timeout**.

Hãy tách những mức bằng chứng phù hợp: unit/component tests cho event mapping và Reactive Streams, HTTP integration tests cho `text/event-stream`/codec và cancellation, PostgreSQL/Kafka Testcontainers cho event hậu commit, cursor/replay và fan-out, browser/proxy tests cho `EventSource.close()`, CORS, timeout và buffering. Không nhầm `onComplete` của server với việc browser ngừng reconnect; không nhầm cancel subscription với kết thúc business job; không nhầm dữ liệu phát trước commit với sự kiện bền vững.

Kết hợp JUnit, Spring TestContext, WebClient/StepVerifier, Spring MVC `SseEmitter` hoặc WebFlux, Testcontainers, fixture độc lập, chờ điều kiện hữu hạn và oracle giải phóng tài nguyên sẽ giúp hệ thống kiểm thử được **cả nội dung stream lẫn đúng thời điểm kết nối kết thúc**, đồng thời duy trì bộ integration test tin cậy trong CI.

# Hủy yêu cầu và giới hạn thời gian cho từng công đoạn

Trong ứng dụng **SPRING_AI_RAG**, một yêu cầu có thể đi qua nhiều công đoạn trước khi trả lời: chuẩn bị truy vấn, tạo embedding, tìm tài liệu, xếp hạng lại, ghép ngữ cảnh, gọi chat model và kiểm tra trích dẫn. Mỗi công đoạn có độ trễ và cách hủy khác nhau. Nếu chỉ đặt một timeout chung ở HTTP endpoint, ứng dụng có thể ngừng chờ phản hồi nhưng các tác vụ phía dưới vẫn tiếp tục chạy, tiêu tốn tài nguyên hoặc phát sinh chi phí.

Cần thiết kế hai cơ chế phối hợp: **deadline tổng cho toàn request** và **timeout riêng cho từng công đoạn**. Deadline tổng giới hạn thời gian từ lúc nhận yêu cầu đến khi hoàn tất hoặc hủy. Timeout công đoạn giới hạn thời gian một bước được phép sử dụng trong ngân sách đó. Khi client ngắt kết nối hoặc request bị hủy, tín hiệu hủy cần được truyền xuống các bước đang chạy để dừng công việc có thể dừng, giải phóng tài nguyên và không khởi chạy các bước tiếp theo.

Bài học này trình bày cách phân bổ ngân sách thời gian, phân biệt timeout với cancellation, áp dụng trong pipeline Spring AI đồng bộ và reactive, xử lý streaming, retry, lỗi kỹ thuật và quan sát trạng thái hủy.

## 1. Vì sao cần timeout và cancellation ở nhiều tầng?

Một pipeline RAG có thể mất thời gian ở nhiều vị trí:

| Công đoạn | Ví dụ công việc | Nguyên nhân chậm |
|---|---|---|
| Tiếp nhận và xác thực | Kiểm tra token, tenant, quyền | Dịch vụ xác thực hoặc cơ sở dữ liệu chậm |
| Pre-retrieval | Chuẩn hóa, viết lại hoặc phân rã câu hỏi | Gọi chat model hoặc dịch vụ NLP |
| Embedding truy vấn | Tạo vector cho câu hỏi | Embedding provider, mạng hoặc giới hạn tốc độ |
| Retrieval | Tìm kiếm vector/keyword | Vector store, index, filter hoặc tải hệ thống |
| Reranking | Xếp hạng lại các chunk | Model reranker hoặc dịch vụ bên ngoài |
| Context assembly | Chọn, sắp xếp và nén bằng chứng | Xử lý văn bản, tokenizer hoặc model compression |
| Generation | Chat model tạo câu trả lời | Thời gian chờ model, độ dài đầu ra và tải provider |
| Citation/answer validation | Kiểm tra nguồn và cấu trúc đầu ra | Gọi model phụ hoặc truy vấn metadata |

Nếu không có giới hạn riêng, một công đoạn chậm có thể chiếm hết thời gian request. Ví dụ, reranker chờ 8 giây khiến generation không còn đủ thời gian, dù tổng SLA của endpoint chỉ là 10 giây.

Nếu chỉ dùng timeout ở controller hoặc gateway, request có thể trả lỗi cho client trong khi lệnh truy vấn vector store hoặc lời gọi model vẫn chạy. Tình trạng này tạo ra công việc mồ côi (orphan work), làm tăng số kết nối đang sử dụng, chiếm thread, GPU, quota provider và chi phí.

Một thiết kế tốt phải trả lời được:

- Request được phép chạy tối đa bao lâu?
- Mỗi stage có bao nhiêu thời gian?
- Khi stage hết giờ, có hủy được lời gọi bên dưới không?
- Khi client ngắt kết nối, những stage nào đang chạy được dừng?
- Có được retry không và còn bao nhiêu thời gian?
- Làm sao phân biệt request bị hủy với dịch vụ tự timeout?
- Kết quả một phần có được lưu hoặc trả về không?

## 2. Phân biệt deadline, timeout và cancellation

Ba khái niệm thường được dùng cùng nhau nhưng có ý nghĩa khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Deadline | Thời điểm muộn nhất mà toàn request phải hoàn thành | Trả lời trước 10 giây kể từ khi nhận request |
| Timeout | Giới hạn thời gian chờ của một thao tác hoặc một stage | Vector search không được chờ quá 800 ms |
| Cancellation | Tín hiệu yêu cầu dừng công việc đang chạy | Người dùng đóng trang hoặc hủy thao tác |

**Deadline tổng** là giới hạn xuyên suốt pipeline. Nếu một stage dùng nhiều thời gian hơn dự kiến, các stage còn lại phải dùng phần ngân sách còn lại, không được bắt đầu lại đồng hồ từ đầu.

**Timeout công đoạn** là giới hạn cục bộ. Nó có thể ngắn hơn deadline tổng để dành thời gian cho các bước sau. Khi timeout xảy ra, ứng dụng cần xác định đó là timeout của stage hay deadline toàn request đã hết.

**Cancellation** là hành động dừng công việc. Timeout thường kích hoạt cancellation, nhưng không phải mọi thao tác đều dừng được ngay. Một lời gọi HTTP đồng bộ có thể tiếp tục ở thread hoặc phía server nếu client library không hỗ trợ hủy. Một request đã gửi đến model provider cũng có thể tiếp tục được xử lý dù ứng dụng đã ngừng chờ.

Vì vậy, timeout ở tầng ứng dụng chỉ bảo đảm caller ngừng chờ theo giới hạn đã đặt. Muốn giảm công việc còn chạy, cần cấu hình timeout ở HTTP client/SDK, dùng API reactive có hỗ trợ cancellation, đóng stream hoặc connection và truyền tín hiệu hủy đến các tác vụ con.

## 3. Dùng deadline tổng cho toàn pipeline

Khi request bắt đầu, tạo một deadline duy nhất. Mỗi stage lấy thời gian còn lại từ deadline đó và giới hạn thời gian riêng của mình bằng giá trị nhỏ hơn.

```text
remaining_time = overall_deadline - current_time

stage_timeout = min(stage_budget, remaining_time)
```

Ví dụ ngân sách minh họa cho request có giới hạn 8 giây:

| Công đoạn | Ngân sách mục tiêu |
|---|---:|
| Xác thực và chuẩn bị truy vấn | 400 ms |
| Embedding truy vấn | 500 ms |
| Retrieval | 800 ms |
| Reranking | 700 ms |
| Context assembly | 300 ms |
| Generation | 4.200 ms |
| Citation validation | 500 ms |
| Phần dự phòng và trả response | 600 ms |
| **Tổng** | **8.000 ms** |

Đây chỉ là ví dụ để minh họa cách chia ngân sách. Thời gian thực tế phải dựa trên phân bố latency, SLA, model, vector store, kích thước context và tải của hệ thống. Một số integration thực hiện embedding bên trong thao tác vector search, nên không nhất thiết có thể tách hai stage thành hai lời gọi riêng.

### 3.1. Dùng đồng hồ monotonic

Để đo thời gian trôi qua, dùng đồng hồ monotonic như `System.nanoTime()`, không dùng đồng hồ lịch như `LocalDateTime.now()`. Đồng hồ hệ thống có thể được điều chỉnh bởi đồng bộ thời gian hoặc thay đổi cấu hình; điều đó không phù hợp để tính thời lượng còn lại.

Ví dụ một đối tượng deadline do ứng dụng định nghĩa:

```java
public record RequestDeadline(long expiresAtNanos) {

    public static RequestDeadline after(Duration budget) {
        return new RequestDeadline(
                System.nanoTime() + budget.toNanos());
    }

    public Duration remaining() {
        long nanos = expiresAtNanos - System.nanoTime();

        if (nanos <= 0) {
            return Duration.ZERO;
        }

        return Duration.ofNanos(nanos);
    }

    public boolean isExpired() {
        return expiresAtNanos - System.nanoTime() <= 0;
    }

    public Duration limit(Duration stageBudget) {
        Duration remaining = remaining();

        if (remaining.isZero()) {
            return Duration.ZERO;
        }

        return stageBudget.compareTo(remaining) < 0
                ? stageBudget
                : remaining;
    }
}
```

Đây là kiểu dữ liệu minh họa của ứng dụng. Có thể lưu deadline trong request context hoặc truyền tường minh qua các service. Không nên tạo deadline mới ở mỗi stage vì như vậy tổng thời gian có thể vượt SLA ban đầu.

### 3.2. Trừ thời gian đã dùng và giữ phần dự phòng

Nếu request còn 2 giây nhưng generation thường cần 3 giây, không nên bắt đầu generation rồi hy vọng nó hoàn thành. Ứng dụng có thể trả trạng thái quá hạn, dùng một phản hồi một phần đã được xác minh nếu chính sách cho phép, hoặc chuyển sang fallback có ngân sách nhỏ hơn.

Luôn dành thời gian cho:

- Xác thực và kiểm tra quyền trước khi gọi dịch vụ tốn kém.
- Kiểm tra citation và định dạng đầu ra.
- Ghi telemetry tối thiểu.
- Đóng stream, connection và tài nguyên.
- Serialize và gửi response.

Không dùng toàn bộ deadline cho generation. Nếu không còn thời gian xác thực trích dẫn, ứng dụng có thể tạo ra câu trả lời nhưng không nên trả nó như một kết quả đã được kiểm chứng.

## 4. Đặt timeout riêng cho từng công đoạn

Timeout cần được đặt tại lớp sở hữu thao tác và cả transport bên dưới khi có thể. Một timeout ứng dụng không thay thế timeout của kết nối mạng.

### 4.1. Timeout ở HTTP client hoặc SDK

Khi gọi embedding provider, chat model, reranker hoặc vector service qua HTTP, cần xem xét các giới hạn:

- **Connection-pool acquisition timeout:** thời gian chờ lấy connection từ pool.
- **Connect timeout:** thời gian thiết lập kết nối.
- **Response timeout:** thời gian chờ phản hồi theo định nghĩa của client.
- **Read timeout:** thời gian chờ dữ liệu đọc tiếp theo hoặc thao tác đọc.
- **Write timeout:** thời gian ghi request.
- **Request/call timeout:** giới hạn tổng thời gian của một lần gọi nếu client hỗ trợ.

Ý nghĩa và cách áp dụng khác nhau giữa Reactor Netty, JDK HttpClient, Apache HttpClient và SDK của nhà cung cấp. Với streaming, response/read timeout có thể được tính theo khoảng không có dữ liệu thay vì toàn bộ thời lượng stream. Hãy đọc tài liệu của transport cụ thể và kiểm tra bằng integration test.

### 4.2. Timeout ở stage orchestration

Ở tầng pipeline, đặt giới hạn cho từng công đoạn để các bước không vượt quá ngân sách dự kiến. Ví dụ, retrieval có thể có ngân sách 800 ms dù vector store client được cấu hình response timeout dài hơn cho các use case khác.

Timeout orchestration giúp bảo vệ SLA của request. Timeout transport giúp thao tác mạng thực sự kết thúc hoặc giải phóng tài nguyên sớm hơn. Cần phối hợp cả hai.

### 4.3. Timeout phía server và gateway

Các tầng có thể có timeout riêng:

- Browser hoặc mobile client.
- API gateway/load balancer.
- Ingress/reverse proxy.
- Servlet container hoặc WebFlux server.
- Application service.
- HTTP client gọi provider.
- Provider hoặc vector database.

Nên thiết kế để ứng dụng có cơ hội kết thúc có kiểm soát trước khi gateway đóng kết nối. Nếu gateway timeout ngắn hơn application deadline, client có thể chỉ nhận lỗi gateway trong khi ứng dụng tiếp tục làm việc. Nếu client timeout ngắn hơn server, ứng dụng cần phát hiện disconnect và hủy tác vụ nếu có thể.

## 5. Cancellation cần truyền xuyên suốt pipeline

Khi một request bị hủy, không nên chỉ ngừng gửi response. Cần truyền trạng thái hủy đến các stage đang chạy và ngăn các stage tiếp theo bắt đầu.

Các nguồn cancellation thường gặp:

- Người dùng bấm nút hủy.
- Client đóng tab hoặc ngắt kết nối.
- Gateway đóng request.
- Deadline tổng hết hạn.
- Quản trị viên hoặc hệ thống vận hành hủy tác vụ.
- Request mới thay thế request cũ trong một luồng tương tác.
- Ứng dụng shutdown hoặc mất tài nguyên cần thiết.

Có thể biểu diễn luồng hủy:

```mermaid
flowchart TD
    A["Request đang chạy"] --> B{"Có cancellation hoặc deadline?"}
    B -- "Không" --> C["Tiếp tục stage hiện tại"]
    C --> B
    B -- "Có" --> D["Đánh dấu request cancelled"]
    D --> E["Không khởi chạy stage mới"]
    E --> F["Hủy publisher/future hoặc đóng stream"]
    F --> G["Hủy truy vấn/HTTP call nếu được hỗ trợ"]
    G --> H["Giải phóng tài nguyên và ghi telemetry"]
    H --> I["Kết thúc với trạng thái phù hợp"]
```

Nên dùng một cancellation context hoặc token riêng của request. Token này không nên là biến mutable toàn cục hoặc field được chia sẻ trong singleton bean. Mỗi request có trạng thái hủy độc lập để tránh một người dùng hủy nhầm công việc của người khác.

### 5.1. Không khởi chạy stage tiếp theo sau khi đã hủy

Trước khi bắt đầu một thao tác tốn kém, kiểm tra deadline và cancellation. Ví dụ, nếu retrieval đã hết giờ, không tiếp tục gọi reranker hoặc chat model bằng danh sách rỗng chỉ để hoàn tất pipeline.

Các bước dọn dẹp cần chạy ngay cả khi request bị hủy: dừng timer, giải phóng semaphore, đóng response body, bỏ tác vụ khỏi hàng đợi nếu chưa chạy và ghi trạng thái kết thúc. Việc dọn dẹp nên ngắn và không chờ một dịch vụ bên ngoài khác.

### 5.2. Cancellation là best-effort

Một lệnh hủy không đồng nghĩa máy chủ từ xa đã dừng xử lý. Ví dụ:

- `Future.cancel(true)` yêu cầu hủy và có thể ngắt thread đang chạy, nhưng chỉ có tác dụng nếu tác vụ và thư viện bên dưới phản hồi với interruption.
- Hủy một Reactor subscription truyền tín hiệu cancellation upstream, nhưng nguồn phải hỗ trợ cancellation để dừng thực sự.
- Đóng HTTP response hoặc connection có thể ngừng đọc ở client; provider vẫn có thể đã nhận và tiếp tục xử lý request.
- Hủy một query có thể cần API cancel riêng của database driver hoặc dịch vụ.

Do đó, phải kết hợp cancellation với timeout ở transport, giới hạn tài nguyên và cơ chế đối soát. Không báo rằng provider đã dừng xử lý nếu chỉ biết ứng dụng đã ngừng chờ.

## 6. Xử lý thao tác đồng bộ và thread interruption

Một số API của Spring AI hoặc integration được gọi theo kiểu đồng bộ, ví dụ `VectorStore.similaritySearch(...)` hoặc `ChatClient.call()`. Nếu thao tác này chặn thread, cần đặt nó trên executor phù hợp và cấu hình timeout ở client thực hiện I/O.

Có thể bọc thao tác blocking trong Reactor:

```java
Mono<List<Document>> retrieval =
        Mono.fromCallable(() ->
                    vectorStore.similaritySearch(searchRequest))
            .subscribeOn(Schedulers.boundedElastic())
            .timeout(Duration.ofMillis(800));
```

Ví dụ trên minh họa cách giới hạn thời gian chờ ở reactive pipeline. Việc timeout/cancel publisher không bảo đảm một lệnh blocking đã bắt đầu sẽ dừng ngay. Tác vụ có thể tiếp tục chạy nếu driver hoặc HTTP client không hỗ trợ interruption/cancellation. Vì vậy:

- Cấu hình connect/read/response timeout trên client thật.
- Dùng pool có giới hạn, tránh tạo thread không giới hạn.
- Không chạy I/O blocking trên event-loop của WebFlux.
- Giới hạn số tác vụ blocking đồng thời bằng bulkhead/semaphore.
- Theo dõi tác vụ còn chạy sau khi caller đã timeout.
- Ưu tiên API reactive hoặc async của integration khi cần cancellation tốt hơn.

### 6.1. Không nuốt interruption

Nếu code bắt `InterruptedException`, phải giữ tín hiệu interruption hoặc truyền exception lên tầng gọi. Ví dụ:

```java
try {
    return blockingOperation();
}
catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new CancellationException(
            "Request processing was interrupted");
}
```

Không bắt exception rồi tiếp tục chạy các stage sau như thể request vẫn bình thường. Việc khôi phục cờ interrupt giúp các lớp phía trên nhận biết thread đã được yêu cầu dừng.

## 7. Dùng reactive cancellation với Spring AI

Trong WebFlux và các API reactive, cancellation được biểu diễn qua tín hiệu của Reactive Streams. Khi subscriber hủy subscription, tín hiệu cancellation có thể truyền ngược qua chuỗi publisher đến nguồn dữ liệu.

Với Spring AI, một số lời gọi chat có thể dùng streaming qua `ChatClient`:

```java
Flux<String> tokenStream = chatClient.prompt()
        .user(prompt)
        .stream()
        .content();
```

Khi controller trả trực tiếp publisher cho WebFlux, client disconnect có thể dẫn đến cancellation của subscription. Không nên gọi `subscribe()` bên trong service chỉ để tự chạy pipeline rồi tách công việc khỏi subscription của request. Cách đó làm mất đường truyền cancellation tự nhiên và dễ tạo tác vụ mồ côi.

Có thể đặt timeout chờ token hoặc khoảng không có tín hiệu:

```java
Flux<String> guardedStream = tokenStream
        .timeout(Duration.ofSeconds(4))
        .doFinally(signalType -> {
            // Ghi nhận COMPLETE, ERROR hoặc CANCEL.
            // Giải phóng tài nguyên thuộc request.
        });
```

Với Flux, timeout theo khoảng thời gian giữa các tín hiệu thường được dùng để phát hiện stream bị im lặng quá lâu; nó không đồng nghĩa giới hạn tổng thời lượng stream. Deadline tổng cần được quản lý riêng ở cấp request và phải hủy subscription khi hết hạn. Nếu cần phân biệt timeout tổng với client cancellation, lưu nguyên nhân hủy trong request context hoặc orchestration state.

### 7.1. Phân biệt time-to-first-token và inter-token timeout

Với generation streaming, có ít nhất hai chỉ số thời gian:

- **Time to first token (TTFT):** từ lúc bắt đầu gọi model đến khi nhận token đầu tiên.
- **Inter-token idle timeout:** khoảng tối đa được phép giữa hai token liên tiếp.
- **Total generation deadline:** giới hạn tổng thời gian generation hoặc toàn request.

Model có thể mất nhiều thời gian để chuẩn bị token đầu tiên nhưng sau đó stream đều; hoặc trả token đầu nhanh rồi ngừng giữa chừng. Một timeout duy nhất không mô tả được cả hai tình huống.

Có thể đặt TTFT và idle timeout riêng, đồng thời giữ deadline tổng. Khi deadline tổng hết hạn, hủy stream dù token vẫn đang được phát đều.

### 7.2. Không coi stream bị hủy là câu trả lời hoàn chỉnh

Nếu người dùng ngắt kết nối hoặc deadline hết hạn giữa generation, nội dung đã phát có thể chỉ là một phần. Không lưu nó vào cache như câu trả lời hoàn chỉnh, không đánh dấu tác vụ thành công và không tạo citation cuối cùng nếu bước xác thực chưa chạy.

Nếu sản phẩm có hỗ trợ kết quả một phần, cần đánh dấu rõ trạng thái `PARTIAL`, lưu metadata về lý do dừng và không khẳng định các kiểm tra cuối cùng đã hoàn tất.

## 8. Kết hợp timeout stage với deadline trong pipeline

Ví dụ sau minh họa cách mỗi stage dùng giới hạn nhỏ hơn giữa ngân sách riêng và thời gian còn lại. Các interface orchestration là thành phần do ứng dụng định nghĩa; code tập trung vào cách tổ chức deadline và timeout.

```java
public Mono<RagAnswer> answer(
        String question,
        RequestDeadline deadline) {

    return Mono.defer(() -> {
        Duration remaining = deadline.remaining();

        if (remaining.isZero()) {
            return Mono.error(
                    new TimeoutException("Request deadline exceeded"));
        }

        return Mono.defer(() -> preprocess(question, deadline))
                .flatMap(prepared ->
                        retrieve(prepared, deadline))
                .flatMap(evidence ->
                        rerank(evidence, deadline))
                .flatMap(context ->
                        generate(context, deadline))
                .flatMap(answer ->
                        validateCitations(answer, deadline))
                .timeout(remaining);
    });
}

private Mono<PreparedQuery> preprocess(
        String question,
        RequestDeadline deadline) {

    return Mono.defer(() ->
            preprocessor.prepare(question)
                    .timeout(deadline.limit(
                            Duration.ofMillis(300))));
}

private Mono<List<Document>> retrieve(
        PreparedQuery query,
        RequestDeadline deadline) {

    return Mono.defer(() ->
            retriever.retrieve(query)
                    .timeout(deadline.limit(
                            Duration.ofMillis(800))));
}

private Mono<RankedEvidence> rerank(
        List<Document> documents,
        RequestDeadline deadline) {

    return Mono.defer(() ->
            reranker.rerank(documents)
                    .timeout(deadline.limit(
                            Duration.ofMillis(700))));
}
```

Đây là ví dụ kiến trúc, không phải chữ ký API cố định của Spring AI. Các service được giả định trả về publisher. Với thao tác đồng bộ, cần bọc bằng executor phù hợp như phần trước và cấu hình timeout cho I/O thực tế.

Ở code thực tế, nên chuyển lỗi timeout thành lỗi có tên stage để telemetry và chính sách fallback phân biệt được. Ngoài timeout từng stage, deadline tổng cần được tạo một lần tại ingress và truyền xuyên suốt. Khi một stage timeout, pipeline phải quyết định dừng, thử lại trong ngân sách còn lại hoặc dùng fallback có giới hạn.

### 8.1. Tránh tính timeout quá sớm

Nếu tính `deadline.remaining()` khi dựng pipeline nhưng subscription chỉ bắt đầu sau một khoảng chờ dài, giá trị timeout có thể không còn chính xác. Dùng `Mono.defer(...)` hoặc cơ chế tương đương để tính thời gian còn lại ngay khi stage thực sự bắt đầu.

Đồng thời, không được khởi chạy stage mới nếu deadline đã hết. Một publisher có thể được tạo trước nhưng chỉ thực hiện I/O khi subscribe; cần hiểu rõ thời điểm thực thi của từng API để tránh tác vụ chạy sau khi request đã kết thúc.

## 9. Retry phải nằm trong ngân sách deadline

Retry có thể xử lý lỗi mạng tạm thời, HTTP 429 hoặc lỗi dịch vụ có thể phục hồi. Nhưng retry không được kéo dài request vượt deadline.

Trước mỗi lần thử:

1. Kiểm tra request chưa bị hủy.
2. Tính thời gian còn lại.
3. Trừ thời gian backoff dự kiến và phần dự phòng cho bước sau.
4. Chỉ retry nếu còn đủ thời gian cho một attempt có ý nghĩa.
5. Giới hạn số lần thử và dùng backoff có jitter.

Ví dụ, retrieval có ngân sách tối đa 800 ms. Attempt đầu dùng 500 ms rồi timeout, còn 300 ms. Nếu backoff cần 200 ms, attempt tiếp theo chỉ còn 100 ms. Có thể không đáng để retry vì khó hoàn thành truy vấn và không còn thời gian cho generation.

Không retry trong các trường hợp:

- Request đã bị client hủy.
- Deadline tổng đã hết.
- Lỗi xác thực hoặc lỗi quyền truy cập.
- Request không hợp lệ hoặc filter sai cú pháp.
- Lỗi nghiệp vụ không thể phục hồi bằng thử lại.
- Provider không hỗ trợ thao tác lặp an toàn và có nguy cơ tính phí hoặc tạo tác dụng phụ trùng.

### 9.1. Retry có thể làm tăng chi phí model

Một lần gọi chat model timeout không có nghĩa provider chưa xử lý request. Nếu ứng dụng gửi lại, có thể phát sinh hai lần inference và hai lần tính phí. Với tác vụ có side effect, cần idempotency key hoặc cơ chế đối soát trạng thái.

Với generation streaming, retry sau khi đã gửi một phần token cho client có thể tạo câu trả lời bị lặp hoặc ghép hai lần generation. Chỉ retry trước khi phát nội dung hoặc dùng giao thức có ID tác vụ và cơ chế resume được thiết kế rõ.

Không dùng retry để che một timeout quá ngắn hoặc một pool quá tải. Trước tiên cần phân tích p95/p99 latency, tỷ lệ lỗi và năng lực hệ thống.

## 10. Xử lý timeout theo chính sách sản phẩm

Timeout không phải lúc nào cũng cần trả cùng một phản hồi. Cần phân biệt stage bị timeout và mức độ quan trọng của stage đó.

| Stage timeout | Hành động có thể phù hợp |
|---|---|
| Query rewriting | Dùng câu hỏi gốc nếu việc bỏ rewriting vẫn an toàn |
| Embedding | Dừng retrieval hoặc dùng embedding cache hợp lệ nếu có |
| Retrieval | Thử một nguồn dự phòng đã được phê duyệt trong ngân sách còn lại |
| Reranking | Dùng thứ hạng retrieval ban đầu nếu chính sách chất lượng cho phép |
| Context compression | Dùng tập bằng chứng đã chọn nhưng chưa nén nếu vẫn trong token budget |
| Generation | Trả timeout hoặc kết quả một phần được đánh dấu rõ; không giả vờ hoàn tất |
| Citation validation | Không công bố câu trả lời như đã xác minh; có thể trả trạng thái chưa kiểm chứng |
| Telemetry | Dùng log/metrics không chặn; không giữ request vô thời hạn để ghi log |

Fallback phải giữ nguyên filter bảo mật, phiên bản và phạm vi. Ví dụ, reranker timeout có thể cho phép dùng thứ hạng vector ban đầu, nhưng không được bỏ kiểm tra tenant hoặc đưa tài liệu chưa xác minh vào prompt.

Không biến timeout thành empty retrieval. Nếu vector store timeout, ứng dụng không biết liệu tài liệu có tồn tại hay không. Trạng thái phải là lỗi kỹ thuật để người dùng và telemetry không hiểu nhầm là kho tri thức không có bằng chứng.

## 11. Giải phóng tài nguyên và ngăn công việc mồ côi

Khi request kết thúc do success, error, timeout hoặc cancellation, cần dọn dẹp:

- Hủy timer và scheduled task không còn cần thiết.
- Dispose subscription hoặc cancel future.
- Đóng response body, stream và connection nếu API yêu cầu.
- Trả semaphore/permit đã mượn.
- Hủy tác vụ đang chờ trong queue nếu chưa chạy.
- Không giữ reference đến request context hoặc dữ liệu lớn sau khi kết thúc.
- Ghi nhận stage nào đã dừng và stage nào vẫn chưa xác nhận được đã dừng ở phía remote.

Dùng `doFinally` hoặc cơ chế cleanup tương ứng để xử lý các đường kết thúc. Đảm bảo cleanup không chạy hai lần gây trả permit âm hoặc đóng tài nguyên đã được giải phóng.

Với executor blocking, theo dõi số task còn chạy sau khi caller đã timeout. Nếu con số này tăng, có thể client library không phản hồi interruption hoặc timeout transport chưa được cấu hình đúng. Tăng thread pool chỉ làm trì hoãn vấn đề và có thể khiến hệ thống quá tải nặng hơn.

## 12. Quan sát timeout và cancellation

Một request cần có correlation ID và deadline để nối các log từ ingress đến provider. Nên ghi nhận các trường:

- Request ID và loại endpoint.
- Deadline tổng và thời gian còn lại tại lúc bắt đầu mỗi stage.
- Tên stage, thời gian bắt đầu/kết thúc và timeout budget.
- Kết quả: success, error, stage timeout, deadline exceeded hoặc cancelled.
- Nguyên nhân hủy: client disconnect, user cancel, server deadline, shutdown hoặc superseded.
- Provider, model, vector store và phiên bản integration.
- Số lần retry, thời gian backoff và attempt.
- Số token, TTFT, inter-token gap và thời lượng generation.
- Tác vụ còn chạy sau khi caller đã timeout nếu đo được.
- Kết quả cuối: complete, partial, failed hoặc cancelled.

Các metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| Request deadline exceeded rate | Tỷ lệ request vượt deadline tổng |
| Stage timeout rate | Tỷ lệ timeout theo từng công đoạn |
| Cancellation rate | Tỷ lệ request bị hủy |
| Client disconnect rate | Tỷ lệ kết nối bị đóng trước khi hoàn tất |
| Orphan task count | Số tác vụ còn chạy sau khi request đã kết thúc |
| Provider timeout rate | Tỷ lệ timeout theo nhà cung cấp |
| Retry amplification | Số attempt trung bình trên mỗi request |
| TTFT | Thời gian nhận token đầu tiên |
| Inter-token gap | Khoảng thời gian giữa các token |
| Partial response rate | Tỷ lệ generation dừng trước khi hoàn tất |
| Resource saturation | Mức sử dụng thread, connection pool và semaphore |

Không ghi API key, prompt nhạy cảm hoặc nội dung tài liệu vào log chỉ để chẩn đoán timeout. Có thể dùng ID, stage, model, thời lượng, số token và trạng thái. Log cancellation cần phân biệt với lỗi để không làm sai tỷ lệ chất lượng hoặc cảnh báo vận hành.

## 13. Kiểm thử timeout và cancellation

Không chỉ kiểm tra rằng endpoint trả lỗi sau một khoảng thời gian. Cần kiểm tra tác vụ phía dưới có dừng, stage tiếp theo có bị ngăn khởi chạy và tài nguyên có được giải phóng không.

### 13.1. Unit test cho orchestration

Dùng fake service có thể điều khiển thời gian hoàn thành:

- Preprocessor trả kết quả ngay.
- Retriever cố ý chậm hơn stage budget.
- Reranker xác nhận không được gọi sau khi retrieval timeout.
- Generation bị hủy khi deadline tổng hết hạn.
- Citation validator không chạy nếu generation thất bại.
- Cleanup được gọi khi success, error, timeout và cancel.

### 13.2. Reactive test

Với pipeline Reactor, có thể dùng `StepVerifier` và virtual time để kiểm tra timeout, delay, retry và cancellation mà không phải chờ thời gian thực trong mọi unit test. Cần thêm integration test với HTTP client thật để xác minh connect/read/response timeout và hành vi đóng connection.

Kiểm tra các tín hiệu kết thúc:

- `ON_COMPLETE`: pipeline hoàn thành bình thường.
- `ON_ERROR`: pipeline kết thúc do lỗi.
- `CANCEL`: subscriber đã hủy subscription.

Không đồng nhất `CANCEL` với `ON_ERROR`. Một request client disconnect có thể tạo cancellation mà không phải lỗi nghiệp vụ.

### 13.3. Kiểm thử streaming và client disconnect

- Client nhận token đầu tiên rồi đóng kết nối.
- Model không phát token đầu tiên trong TTFT budget.
- Model đang stream thì có khoảng im lặng dài hơn idle timeout.
- Stream kéo dài vượt deadline tổng dù vẫn phát token đều.
- Deadline hết hạn trước khi citation validation hoàn tất.
- Tác vụ remote tiếp tục sau khi client hủy và được ghi nhận đúng.

Với các trường hợp này, kiểm tra publisher bị cancel, response stream được đóng, tác vụ tiếp theo không chạy và nội dung một phần không bị lưu như câu trả lời hoàn chỉnh.

### 13.4. Kiểm thử tải và sự cố

Thử tải đồng thời với vector store hoặc provider phản hồi chậm. Quan sát connection pool, bounded elastic scheduler, semaphore và số tác vụ mồ côi. Một timeout đúng ở mức đơn request nhưng không có giới hạn concurrency vẫn có thể dẫn đến quá tải khi nhiều request cùng chờ.

## 14. Những lỗi triển khai thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Mỗi stage tạo timeout mới không liên quan deadline tổng | Tổng request vượt SLA | Dùng một deadline xuyên suốt |
| Chỉ đặt timeout ở gateway | Tác vụ phía server vẫn chạy | Truyền cancellation và cấu hình timeout transport |
| Cho rằng `Future.cancel(true)` dừng mọi I/O | Thread hoặc remote call vẫn chạy | Xác minh interruption và client cancellation |
| Bọc blocking call bằng Reactor rồi coi là reactive hoàn toàn | Timeout có thể chỉ dừng caller | Dùng executor phù hợp và timeout ở HTTP/SDK |
| Chạy blocking I/O trên event-loop | Chặn các request khác | Dùng API reactive hoặc bounded elastic/executor |
| Dùng `subscribe()` tách pipeline khỏi request | Mất cancellation và deadline context | Trả publisher cho caller quản lý |
| Retry sau client disconnect | Tạo thêm tải và chi phí không cần thiết | Không retry khi cancellation đã xảy ra |
| Retry generation sau khi đã phát token | Câu trả lời trùng hoặc ghép sai | Chỉ retry trước khi stream hoặc dùng resume protocol |
| Timeout bị chuyển thành danh sách rỗng | Nhầm lỗi kỹ thuật với no-evidence | Giữ trạng thái timeout riêng |
| Dùng toàn bộ deadline cho generation | Không còn thời gian xác minh citation | Dành ngân sách cho validation và response |
| Không theo dõi orphan task | Quá tải tăng dù client đã nhận timeout | Đo tác vụ còn chạy và điều chỉnh transport/pool |

## 15. Quy trình triển khai thực tế

Có thể triển khai theo trình tự:

1. Xác định SLA end-to-end cho từng loại request, bao gồm cả streaming và non-streaming.
2. Đo p50, p95, p99 latency của từng stage trên tải thực tế.
3. Tạo deadline tổng một lần tại ingress và truyền qua request context.
4. Phân bổ ngân sách riêng cho preprocessing, embedding, retrieval, reranking, generation và validation.
5. Cấu hình timeout connection, pool acquisition, response/read và request ở từng client/SDK.
6. Dùng reactive cancellation hoặc API async khi có thể; với blocking call, dùng executor có giới hạn.
7. Khi client disconnect hoặc deadline hết hạn, hủy stage đang chạy và không khởi chạy stage mới.
8. Giới hạn retry theo thời gian còn lại, số attempt và tính idempotent.
9. Phân biệt timeout, cancellation, no-evidence và lỗi kỹ thuật trong trạng thái response.
10. Đo orphan task, stage timeout, TTFT, retry amplification và tài nguyên sau khi triển khai.

## 16. Checklist trước khi đưa timeout vào production

- [ ] Mỗi request có một deadline tổng duy nhất.
- [ ] Deadline dùng đồng hồ monotonic và được truyền xuyên suốt pipeline.
- [ ] Mỗi stage có ngân sách phù hợp với thời gian còn lại.
- [ ] Có phần dự phòng cho citation validation, cleanup và response.
- [ ] HTTP client/SDK có timeout kết nối và phản hồi phù hợp.
- [ ] Blocking I/O không chạy trên event-loop.
- [ ] Cancellation được truyền đến publisher, future hoặc tác vụ con.
- [ ] Đã xác minh thao tác hủy có dừng được I/O thật hay chỉ dừng caller.
- [ ] Client disconnect không làm pipeline tiếp tục vô ích.
- [ ] Retry bị giới hạn bởi deadline và không chạy sau cancellation.
- [ ] Timeout không bị chuyển nhầm thành empty retrieval.
- [ ] Stream bị dừng không được đánh dấu là câu trả lời hoàn chỉnh.
- [ ] Có metric riêng cho stage timeout, cancellation và orphan task.
- [ ] Có unit, reactive và integration test cho timeout/disconnect.

Trong RAG, timeout và cancellation là một phần của thiết kế độ tin cậy, không chỉ là cấu hình HTTP. Một deadline tổng giữ request trong SLA; timeout từng stage bảo vệ ngân sách của từng dịch vụ; cancellation giúp dừng công việc không còn cần thiết. Khi ba cơ chế được phối hợp với giới hạn ở transport, retry có kiểm soát và telemetry theo stage, ứng dụng Spring AI có thể phản hồi đúng hạn, giảm tác vụ mồ côi và hạn chế chi phí phát sinh từ các lời gọi đã không còn giá trị.

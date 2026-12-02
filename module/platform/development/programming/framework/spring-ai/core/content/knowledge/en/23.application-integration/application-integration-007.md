# Kết hợp nhiều lời gọi theo chuỗi hoặc song song có giới hạn

Một tính năng AI thực tế thường gồm nhiều bước thay vì một lần gọi model duy nhất. Ví dụ, quy trình xử lý hồ sơ có thể trích xuất dữ liệu, kiểm tra tính nhất quán, phân loại và cuối cùng tạo bản tóm tắt. Một số bước cần kết quả của bước trước nên phải chạy theo chuỗi; một số bước độc lập có thể chạy song song để giảm thời gian chờ.

Trong Spring AI, ứng dụng có thể kết hợp các lời gọi `ChatClient` hoặc `ChatModel` bằng Reactor (`Mono`, `Flux`) và các operator như `flatMap`, `concatMap`, `zip` và `flatMapSequential`. Tuy nhiên, gọi song song không có nghĩa là tạo concurrency không giới hạn. Provider có rate limit, quota và giới hạn kết nối; ứng dụng cần đặt giới hạn đồng thời, timeout, ngân sách và chính sách lỗi cho toàn bộ workflow.

Bài học này trình bày cách thiết kế dependency graph, chạy các bước tuần tự khi có phụ thuộc, phối hợp các bước độc lập song song có giới hạn, tổng hợp kết quả, xử lý lỗi/cancellation và kiểm thử workflow nhiều lời gọi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân tích workflow AI thành các bước và quan hệ phụ thuộc.
- Chọn cách kết hợp tuần tự hoặc song song theo dependency graph.
- Dùng `flatMap` để nối các bước phụ thuộc kết quả trước.
- Dùng `Mono.zip` để phối hợp các lời gọi độc lập.
- Dùng `concatMap`, `flatMap` có concurrency và `flatMapSequential` cho danh sách tác vụ.
- Bọc lời gọi blocking của `ChatClient.call()` đúng scheduler.
- Giới hạn concurrency, rate, token budget và thời gian toàn workflow.
- Xử lý lỗi từng nhánh, timeout, cancellation và kết quả một phần.
- Kiểm thử thứ tự, concurrency, lỗi và chi phí của workflow.

## 1. Phân tích workflow trước khi viết code

Hãy bắt đầu bằng việc xác định mỗi bước cần input nào và tạo output gì. Ví dụ quy trình xử lý ticket:

1. Chuẩn hóa nội dung ticket.
2. Phân loại chủ đề.
3. Trích xuất thực thể như mã đơn hàng và ngày tháng.
4. Đánh giá mức độ ưu tiên dựa trên kết quả phân loại và thực thể.
5. Tạo bản tóm tắt cho nhân viên hỗ trợ.

Trong ví dụ này, bước 2 và 3 chỉ cần nội dung ticket nên có thể chạy song song. Bước 4 cần kết quả của cả hai nên phải đợi. Bước 5 có thể phụ thuộc vào kết quả đánh giá ưu tiên.

```mermaid
flowchart TD
    A[Ticket input] --> B[Normalize]
    B --> C[Classify]
    B --> D[Extract entities]
    C --> E[Assess priority]
    D --> E
    E --> F[Generate summary]
    F --> G[Validate and return]
```

### Phân biệt dependency và thứ tự mong muốn

Hai bước có thể chạy song song nếu:

- Không cần output của nhau.
- Không ghi vào cùng một trạng thái mutable không được đồng bộ.
- Có thể thực hiện độc lập về quyền, dữ liệu và side effect.
- Ngân sách provider cho phép chạy đồng thời.

Hai bước phải chạy theo chuỗi nếu bước sau cần output của bước trước, hoặc có thứ tự side effect bắt buộc. Không chạy song song chỉ vì các bước có thể được viết thành hai method.

### Mô tả từng bước bằng hợp đồng rõ ràng

Với mỗi bước, xác định:

| Thuộc tính | Câu hỏi |
|---|---|
| Input | Bước nhận dữ liệu nào? Có cần kết quả bước trước không? |
| Output | Trả về kiểu dữ liệu nào? Có schema cố định không? |
| Model | Dùng `ChatClient`, `ChatModel` hay abstraction khác? |
| Side effect | Có ghi database, gọi tool hoặc phát sinh hành động bên ngoài không? |
| Timeout | Thời gian tối đa cho bước này là bao lâu? |
| Budget | Token, số lần gọi và chi phí tối đa là bao nhiêu? |
| Failure policy | Lỗi làm dừng toàn workflow hay chỉ đánh dấu nhánh lỗi? |

Hợp đồng typed giúp orchestration kiểm soát dữ liệu giữa các bước và giảm việc truyền chuỗi tự do qua toàn bộ workflow.

## 2. Tuần tự hóa các lời gọi phụ thuộc nhau

Khi bước sau cần output của bước trước, dùng `flatMap` để tạo publisher tiếp theo từ kết quả đã nhận. `flatMap` không chặn thread để chờ; nó compose publisher bất đồng bộ.

Ví dụ: trích xuất thông tin trước, sau đó dùng dữ liệu trích xuất để tạo nhận định:

```java
public Mono<CaseAssessment> assessCase(String documentText) {
    return extractCaseFacts(documentText)
        .flatMap(facts -> evaluateCase(facts));
}
```

Trong ví dụ, `evaluateCase(...)` chỉ được gọi khi `extractCaseFacts(...)` phát ra kết quả. Nếu bước đầu phát lỗi, bước sau không chạy trừ khi có xử lý lỗi riêng.

### Triển khai một bước gọi ChatClient dạng blocking

`ChatClient.call()` là API đồng bộ. Khi ghép vào reactive pipeline, không gọi trực tiếp trên event-loop thread. Có thể bọc lời gọi trong `Mono.fromCallable(...)` và chuyển sang `Schedulers.boundedElastic()`:

```java
private Mono<CaseFacts> extractCaseFacts(String documentText) {
    return Mono.fromCallable(() -> chatClient.prompt()
            .system("Trích xuất dữ kiện, không tự suy đoán.")
            .user(documentText)
            .call()
            .entity(CaseFacts.class))
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(30));
}

private Mono<CaseAssessment> evaluateCase(CaseFacts facts) {
    return Mono.fromCallable(() -> assessmentClient.prompt()
            .user(user -> user.text("Đánh giá hồ sơ sau: {facts}")
                .param("facts", facts.toString()))
            .call()
            .entity(CaseAssessment.class))
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(30));
}
```

Các record `CaseFacts` và `CaseAssessment` là kiểu dữ liệu do ứng dụng định nghĩa. Ví dụ dùng `.entity(...)` để minh họa structured output; cần xác thực object sau khi convert. `boundedElastic` dành cho công việc blocking có giới hạn tài nguyên; không tạo scheduler mới cho từng request.

### Nối nhiều bước bằng `flatMap`

```java
public Mono<CaseSummary> processCase(String documentText) {
    return extractCaseFacts(documentText)
        .flatMap(facts -> evaluateCase(facts)
            .map(assessment -> new CaseContext(facts, assessment)))
        .flatMap(context -> generateCaseSummary(context))
        .map(this::validateSummary);
}
```

Mỗi bước chỉ bắt đầu sau khi bước trước hoàn tất. Kiểu dữ liệu trung gian `CaseContext` giúp giữ kết quả có cấu trúc mà không phải ghép JSON hoặc chuỗi thủ công.

### Khi nào dùng `concatMap`?

Nếu có một chuỗi item và mỗi item cần xử lý lần lượt, `concatMap` giữ thứ tự và chỉ xử lý một inner publisher tại một thời điểm:

```java
Flux<ProcessedDocument> processInOrder(Flux<DocumentInput> documents) {
    return documents.concatMap(document -> processDocument(document));
}
```

Dùng `concatMap` khi thứ tự quan trọng, khi bước có side effect cần tuần tự hoặc khi chỉ muốn một tác vụ active trong pipeline. Nếu các item độc lập và có thể chạy đồng thời, hãy cân nhắc `flatMap` với giới hạn concurrency.

## 3. Chạy các lời gọi độc lập song song bằng `Mono.zip`

Khi nhiều tác vụ cùng cần một input và không phụ thuộc kết quả của nhau, có thể tạo các `Mono` riêng rồi kết hợp bằng `Mono.zip`.

Ví dụ phân tích ticket bằng hai tác vụ độc lập:

```java
public Mono<TicketAnalysis> analyzeTicket(String text) {
    Mono<SentimentResult> sentiment = analyzeSentiment(text);
    Mono<EntityResult> entities = extractEntities(text);

    return Mono.zip(sentiment, entities)
        .map(tuple -> new TicketAnalysis(
            tuple.getT1(),
            tuple.getT2()
        ));
}
```

`Mono.zip` subscribe vào các nguồn khi subscriber subscribe vào publisher tổng hợp. Nếu các nguồn là publisher cold như `Mono.fromCallable`, các lời gọi được khởi động khi subscribe và có thể tiến hành đồng thời. Không gọi `.block()` trước khi truyền vào `zip`, vì như vậy từng lời gọi đã chạy đồng bộ trước khi composition diễn ra.

### Ví dụ hai nhánh dùng ChatClient

```java
private Mono<SentimentResult> analyzeSentiment(String text) {
    return Mono.fromCallable(() -> sentimentClient.prompt()
            .user(text)
            .call()
            .entity(SentimentResult.class))
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(20));
}

private Mono<EntityResult> extractEntities(String text) {
    return Mono.fromCallable(() -> entityClient.prompt()
            .user(text)
            .call()
            .entity(EntityResult.class))
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(20));
}
```

Hai nhánh có thể dùng model khác nhau hoặc cùng một provider với profile khác nhau. Hãy tính tổng concurrency và quota trên provider, vì hai lời gọi độc lập vẫn tiêu thụ hai request.

### `zip` không có nghĩa mọi lỗi đều được giữ lại

Mặc định, nếu một nguồn trong `Mono.zip` phát lỗi, publisher tổng hợp thường phát lỗi và hủy các nguồn còn lại. Đây là hành vi fail-fast hữu ích khi kết quả cần đầy đủ. Nếu muốn chờ các nhánh kết thúc rồi mới tổng hợp lỗi, có thể cân nhắc `Mono.zipDelayError`.

Nếu từng nhánh có thể thất bại độc lập nhưng workflow vẫn trả kết quả một phần, hãy biểu diễn trạng thái từng nhánh thành kiểu dữ liệu rõ ràng thay vì nuốt lỗi và thay bằng giá trị giả.

## 4. Xử lý lỗi từng nhánh khi cần kết quả một phần

Một workflow có thể cho phép thiếu một phần thông tin. Ví dụ phân tích ticket vẫn có thể trả sentiment nếu entity extraction lỗi. Khi đó, mỗi nhánh có thể chuyển kết quả thành một wrapper thể hiện success/failure:

```java
public record BranchResult<T>(T value, String errorCode) {
    public boolean succeeded() {
        return errorCode == null;
    }
}

private <T> Mono<BranchResult<T>> capture(Mono<T> source) {
    return source
        .map(value -> new BranchResult<>(value, null))
        .onErrorResume(error -> Mono.just(
            new BranchResult<>(null, classifyError(error))));
}
```

Sau đó phối hợp:

```java
public Mono<TicketAnalysis> analyzeWithPartialResults(String text) {
    return Mono.zip(
        capture(analyzeSentiment(text)),
        capture(extractEntities(text))
    ).map(tuple -> new TicketAnalysis(
        tuple.getT1(),
        tuple.getT2()
    ));
}
```

`TicketAnalysis` trong ví dụ cần khai báo hai trường dạng `BranchResult<SentimentResult>` và `BranchResult<EntityResult>`. Không trả exception message thô cho client; `classifyError(...)` nên ánh xạ sang mã lỗi ổn định, không chứa secret hoặc dữ liệu nhạy cảm.

Không phải nhánh nào cũng nên cho phép kết quả một phần. Nếu thiếu nhánh kiểm tra quyền, moderation bắt buộc hoặc xác thực dữ liệu, workflow có thể phải dừng. Quyết định này thuộc policy của use case.

## 5. Xử lý danh sách với concurrency có giới hạn

Khi cần xử lý nhiều tài liệu, không nên gọi tất cả model cùng lúc bằng cách tạo một danh sách publisher không giới hạn. `flatMap` nhận tham số concurrency để giới hạn số inner publisher active.

```java
public Flux<DocumentSummary> summarizeDocuments(
        Flux<DocumentInput> documents) {
    return documents.flatMap(
        document -> summarizeDocument(document),
        4
    );
}
```

Ở đây tối đa bốn publisher inner được subscribe đồng thời trong operator này. Giá trị `4` chỉ là ví dụ; phải cấu hình theo giới hạn provider, scheduler, ngân sách và đặc điểm tác vụ.

### Giữ thứ tự đầu ra với `flatMapSequential`

`flatMap` cho phép kết quả hoàn tất theo thứ tự bất kỳ. Nếu cần concurrency nhưng muốn phát kết quả theo thứ tự đầu vào, dùng `flatMapSequential`:

```java
public Flux<DocumentSummary> summarizeInInputOrder(
        Flux<DocumentInput> documents) {
    return documents.flatMapSequential(
        document -> summarizeDocument(document),
        4
    );
}
```

Các inner publisher vẫn có thể chạy đồng thời, nhưng kết quả được phát theo thứ tự nguồn. Nếu một tài liệu xử lý lâu, kết quả của tài liệu hoàn tất sau có thể phải chờ trong buffer cho tới khi các phần tử trước được phát. Vì vậy, giữ thứ tự có thể tăng buffering và thời gian chờ quan sát được.

### Chọn operator theo yêu cầu

| Operator | Concurrency | Thứ tự output | Khi dùng |
|---|---:|---|---|
| `concatMap` | 1 inner tại một thời điểm | Giữ thứ tự | Có phụ thuộc/side effect tuần tự |
| `flatMap(mapper, n)` | Tối đa `n` inner | Có thể thay đổi | Tác vụ độc lập, ưu tiên throughput |
| `flatMapSequential(mapper, n)` | Tối đa `n` inner | Giữ thứ tự nguồn | Cần concurrency nhưng output có thứ tự |
| `Mono.zip` | Các nguồn độc lập cùng subscribe | Tuple theo vị trí khai báo | Kết hợp số lượng nhánh cố định |

## 6. Phân biệt giới hạn concurrency và rate limit

Concurrency giới hạn số request đang chạy cùng thời điểm. Rate limit giới hạn số request trong một khoảng thời gian. Hai giới hạn này khác nhau.

Ví dụ, concurrency bằng 4 có thể vẫn vượt 60 request/phút nếu mỗi request hoàn tất rất nhanh và nguồn dữ liệu liên tục phát item. Ngược lại, rate limit 60 request/phút không ngăn bốn request cùng chạy trong thời gian dài.

Một hệ thống thường cần kết hợp:

- **Concurrency limit**: giới hạn số request active.
- **Rate limiter**: giới hạn request/giây hoặc request/phút theo provider.
- **Token budget**: giới hạn input/output token theo request, tenant hoặc ngày.
- **Cost budget**: giới hạn chi phí dự kiến và chi phí đã dùng.
- **Queue bound**: giới hạn số tác vụ chờ xử lý.
- **Deadline**: giới hạn thời gian toàn workflow.

Đặt giới hạn ở tầng phù hợp. Nếu có nhiều instance ứng dụng, semaphore trong một JVM chỉ giới hạn concurrency của instance đó; quota toàn hệ thống cần cơ chế phân tán hoặc gateway/provider quota.

## 7. Xây dựng orchestrator trong Spring Boot

Nên tách orchestration khỏi controller. Controller nhận request, xác thực và trả publisher; service chịu trách nhiệm compose các bước và áp dụng policy.

```java
@Service
public class TicketOrchestrator {
    private final ChatClient sentimentClient;
    private final ChatClient extractionClient;
    private final ChatClient summaryClient;

    public TicketOrchestrator(
            @Qualifier("sentimentChatClient") ChatClient sentimentClient,
            @Qualifier("extractionChatClient") ChatClient extractionClient,
            @Qualifier("summaryChatClient") ChatClient summaryClient) {
        this.sentimentClient = sentimentClient;
        this.extractionClient = extractionClient;
        this.summaryClient = summaryClient;
    }

    public Mono<TicketReport> process(String ticketText) {
        Mono<SentimentResult> sentiment = callSentiment(ticketText);
        Mono<EntityResult> entities = callExtraction(ticketText);

        return Mono.zip(sentiment, entities)
            .flatMap(tuple -> callSummary(
                ticketText,
                tuple.getT1(),
                tuple.getT2()))
            .timeout(Duration.ofSeconds(60));
    }

    private Mono<SentimentResult> callSentiment(String text) {
        return Mono.fromCallable(() -> sentimentClient.prompt()
                .user(text)
                .call()
                .entity(SentimentResult.class))
            .subscribeOn(Schedulers.boundedElastic())
            .timeout(Duration.ofSeconds(20));
    }

    private Mono<EntityResult> callExtraction(String text) {
        return Mono.fromCallable(() -> extractionClient.prompt()
                .user(text)
                .call()
                .entity(EntityResult.class))
            .subscribeOn(Schedulers.boundedElastic())
            .timeout(Duration.ofSeconds(20));
    }

    private Mono<TicketReport> callSummary(
            String text,
            SentimentResult sentiment,
            EntityResult entities) {
        return Mono.fromCallable(() -> summaryClient.prompt()
                .user(user -> user.text("""
                    Ticket:
                    {text}
                    Sentiment: {sentiment}
                    Entities: {entities}
                    """)
                    .param("text", text)
                    .param("sentiment", sentiment.toString())
                    .param("entities", entities.toString()))
                .call()
                .entity(TicketReport.class))
            .subscribeOn(Schedulers.boundedElastic())
            .timeout(Duration.ofSeconds(25));
    }
}
```

Đây là skeleton minh họa; cần khai báo các record đầu ra, validate từng kết quả và thay `toString()` bằng serialization/context format có kiểm soát nếu object phức tạp. Đừng đưa object tùy ý vào prompt mà không giới hạn kích thước và lọc trường nhạy cảm.

Controller WebFlux có thể trả `Mono` trực tiếp:

```java
@PostMapping("/tickets/analyze")
public Mono<TicketReport> analyze(@RequestBody TicketRequest request) {
    return orchestrator.process(request.text());
}
```

Không gọi `.block()` trong controller WebFlux. Nếu ứng dụng dùng Spring MVC, cần hiểu cách framework thích nghi với reactive return type và không tự tạo subscription fire-and-forget.

## 8. Sử dụng streaming trong workflow nhiều bước

Một số bước có thể trả stream, ví dụ bước cuối tạo câu trả lời dần dần. Các bước phân tích trước đó thường cần kết quả hoàn chỉnh để quyết định bước tiếp theo.

Ví dụ: chạy hai bước phân tích độc lập, sau đó stream bản giải thích cuối:

```java
public Flux<String> streamReport(String input) {
    Mono<SentimentResult> sentiment = callSentiment(input);
    Mono<EntityResult> entities = callExtraction(input);

    return Mono.zip(sentiment, entities)
        .flatMapMany(tuple -> summaryClient.prompt()
            .user(buildSummaryPrompt(input, tuple.getT1(), tuple.getT2()))
            .stream()
            .content());
}
```

`flatMapMany` chuyển từ `Mono` tổng hợp sang `Flux` đầu ra. Cancellation từ subscriber có thể lan qua pipeline và hủy stream cuối; với các bước blocking đang chạy, việc dừng call provider phụ thuộc interrupt support và adapter/transport. Không giả định cancellation Reactor luôn dừng generation phía provider ngay lập tức.

Nếu client disconnect trước khi hai nhánh phân tích hoàn tất, subscriber có thể hủy pipeline. Cần xác nhận publisher nguồn hỗ trợ cancellation và không tự `subscribe()` bên trong service, nếu không công việc có thể tách khỏi vòng đời HTTP.

## 9. Timeout và deadline cho toàn workflow

Timeout từng bước và timeout tổng có vai trò khác nhau:

- **Per-step timeout** giới hạn thời gian một provider call.
- **Workflow deadline** giới hạn tổng thời gian từ lúc bắt đầu tới khi có kết quả.
- **Queue timeout** giới hạn thời gian chờ được cấp slot concurrency.
- **Provider timeout** giới hạn kết nối/đọc ở HTTP client hoặc SDK.

Ví dụ, ba bước mỗi bước timeout 30 giây không có nghĩa workflow nên được phép chạy 90 giây nếu SLA là 45 giây. Hãy đặt deadline tổng và truyền thời gian còn lại cho các bước tiếp theo nếu hệ thống cần kiểm soát chặt.

```java
return firstStep(input)
    .flatMap(this::secondStep)
    .flatMap(this::thirdStep)
    .timeout(Duration.ofSeconds(45));
```

Timeout ngoài cùng có thể hủy upstream khi deadline hết. Tuy nhiên, với lời gọi blocking đã gửi tới provider, thread interruption không đảm bảo remote generation bị dừng. Cần timeout ở HTTP client/SDK và xác minh adapter hỗ trợ cancellation.

## 10. Cancellation và quyền sở hữu subscription

Trong WebFlux, trả về `Mono`/`Flux` để framework quản lý subscription gắn với HTTP response. Nếu client ngắt kết nối, cancellation có thể được lan truyền qua pipeline.

Tránh cách làm sau trong request-response thông thường:

```java
// Không nên: tự subscribe và tách workflow khỏi caller.
public void processInBackground(String text) {
    callSentiment(text)
        .flatMap(result -> callSummary(text, result))
        .subscribe();
}
```

Nếu thực sự muốn chạy job nền độc lập với client, hãy thiết kế job có ID, trạng thái, persistence, timeout, retry và API theo dõi/hủy riêng. Không dùng `subscribe()` ngầm để biến một HTTP request thành tác vụ nền không được quản lý.

Khi dùng `flatMap` song song, lỗi hoặc cancellation từ downstream có thể làm hủy các inner publisher còn lại. Điều này hữu ích để tránh tiếp tục công việc không cần thiết, nhưng mức độ dừng provider phụ thuộc adapter và transport. Với side effect đã hoàn tất ở một nhánh, cancellation không tự rollback thay đổi bên ngoài.

## 11. Side effect và tính nhất quán giữa nhiều bước

Các lời gọi model thường tạo output, nhưng workflow có thể còn ghi database, cập nhật ticket hoặc gọi tool. Không có một transaction ACID chung bao trùm provider AI và hệ thống bên ngoài.

Hãy phân loại bước:

- **Pure/read-only**: phân loại, trích xuất, tóm tắt; có thể retry nếu idempotency và chi phí được kiểm soát.
- **Persist result**: lưu kết quả; cần idempotency key và transaction database phù hợp.
- **External side effect**: gửi email, hoàn tiền, cập nhật đơn hàng; cần authorization, xác nhận và cơ chế chống thực thi trùng.

Một pattern an toàn là hoàn thành các bước phân tích trước, validate kết quả, rồi mới thực hiện side effect ở bước riêng. Không cho model output trực tiếp kích hoạt hành động quan trọng mà không qua policy và backend authorization.

### Saga và compensation

Nếu workflow có nhiều side effect, có thể dùng saga: ghi nhận từng bước đã hoàn tất và định nghĩa hành động bù cho các bước có thể đảo ngược. Không phải mọi hành động đều có compensation hoàn hảo; ví dụ email đã gửi không thể thu hồi chắc chắn. Hãy thiết kế trạng thái workflow và xử lý thủ công cho các trường hợp không thể tự khôi phục.

### Idempotency

Khi retry hoặc client gửi lại request, cùng một tác vụ có thể tạo nhiều lần gọi model và side effect. Dùng operation ID/idempotency key để tránh lưu trùng hoặc thực hiện hành động nhiều lần. Cần phân biệt idempotency của nghiệp vụ với cache output model: model có thể sinh kết quả khác nhau cho cùng input.

## 12. Giới hạn concurrency theo provider và tenant

Một tham số `flatMap(..., 4)` chỉ giới hạn số inner publisher trong operator đó. Nếu nhiều request HTTP cùng chạy, tổng số lời gọi tới provider vẫn có thể lớn hơn nhiều.

Hãy quản lý concurrency ở nhiều cấp:

- Per workflow: số nhánh song song trong một tác vụ.
- Per application instance: số provider call active trên một instance.
- Per provider/model: quota và connection pool riêng.
- Per tenant: giới hạn sử dụng công bằng.
- Global: giới hạn tổng theo ngân sách và capacity.

Có thể dùng semaphore, bulkhead, rate limiter hoặc queue có giới hạn. Nếu cần giới hạn toàn cluster, dùng cơ chế phân tán hoặc gateway; semaphore trong JVM không kiểm soát các instance khác.

### Tránh queue không giới hạn

Nếu request đến nhanh hơn khả năng provider xử lý, queue sẽ tăng và latency kéo dài. Đặt queue bound, thời gian chờ tối đa và chính sách từ chối/backpressure. Với tác vụ batch, có thể đưa vào job queue và xử lý theo worker thay vì giữ HTTP connection chờ quá lâu.

## 13. Quản lý token và chi phí ở cấp workflow

Một workflow gồm nhiều lời gọi có tổng chi phí bằng tổng usage của từng attempt, kể cả nhánh lỗi hoặc fallback nếu provider đã xử lý request. Cần theo dõi từng call theo operation ID.

Các cách kiểm soát:

- Đặt token budget cho từng bước.
- Tránh gửi lại toàn bộ input nếu bước sau chỉ cần dữ kiện trích xuất.
- Dùng typed intermediate result thay vì lặp lại tài liệu dài.
- Giới hạn số bước và số lần lặp.
- Đặt cost budget cho toàn workflow.
- Cắt context theo mức liên quan và giới hạn output.
- Dừng sớm khi bước kiểm tra bắt buộc thất bại.

Ví dụ, nếu bước đầu trích xuất được `CaseFacts`, bước sau chỉ cần các trường liên quan thay vì gửi lại toàn bộ PDF text. Điều này giảm token nhưng cần giữ nguồn/độ tin cậy của dữ kiện.

## 14. Bảo mật dữ liệu giữa các bước

Khi kết hợp nhiều model/provider, dữ liệu có thể được gửi qua nhiều hệ thống. Hãy kiểm tra:

- Mỗi provider có được phép xử lý loại dữ liệu đó không.
- Có cần che hoặc loại bỏ dữ liệu cá nhân trước từng bước không.
- Fallback có tuân thủ cùng data residency và retention policy không.
- Intermediate result có chứa secret hoặc dữ liệu tenant khác không.
- Log/trace có lưu prompt hoặc response nhạy cảm không.
- Các tool call và side effect có được backend xác thực lại không.

Không truyền toàn bộ object từ bước trước sang mọi bước sau theo mặc định. Tạo DTO nhỏ nhất cần thiết, lọc trường và giới hạn kích thước. Đối với dữ liệu đa tenant, tenant scope phải được lấy từ identity đã xác thực và giữ xuyên suốt workflow.

## 15. Quan sát workflow nhiều lời gọi

Tạo một operation ID cho workflow và span riêng cho từng bước. Nên ghi nhận:

- Workflow type, version và operation ID.
- Bước bắt đầu/kết thúc, trạng thái và thời lượng.
- Model/provider/profile đã chọn cho từng bước.
- Input/output token usage và chi phí nếu có.
- Concurrency hiện tại, queue wait và rate limit.
- Retry, fallback, timeout, cancellation và lỗi từng nhánh.
- Kết quả một phần và lý do workflow không hoàn tất.

Không dùng prompt text, user ID hoặc operation ID làm metric label có cardinality cao. Dùng log/trace có kiểm soát cho định danh và giữ metric labels ở tập giá trị hữu hạn như task type, provider, outcome và model profile.

### Phân biệt lỗi nhánh và lỗi workflow

Một nhánh có thể timeout nhưng workflow vẫn hoàn tất nếu policy cho phép kết quả một phần. Vì vậy, cần có hai cấp trạng thái:

- **Step status**: `SUCCEEDED`, `FAILED`, `TIMED_OUT`, `CANCELLED`, `SKIPPED`.
- **Workflow status**: `COMPLETED`, `COMPLETED_WITH_WARNINGS`, `FAILED`, `CANCELLED`, `TIMED_OUT`.

Trạng thái workflow phải phản ánh policy nghiệp vụ, không chỉ là việc publisher đã phát `onComplete`.

## 16. Kiểm thử orchestration

### Unit test tuần tự

Dùng mock/fake publisher để xác nhận bước thứ hai chỉ chạy sau khi bước thứ nhất phát kết quả. Kiểm tra khi bước đầu lỗi thì bước sau không được gọi nếu policy là fail-fast.

### Unit test song song

Dùng publisher có thể điều khiển bằng `Sinks.One`, latch hoặc fake service để xác nhận hai nhánh độc lập được subscribe mà không phải chờ nhau. Tránh dùng `Thread.sleep()` để kiểm tra thứ tự vì test dễ chập chờn.

### Kiểm thử giới hạn concurrency

Tạo nguồn nhiều item và inner publisher cập nhật số tác vụ active tối đa. Xác nhận giá trị không vượt quá tham số concurrency đã cấu hình. Kiểm tra riêng `flatMap`, `flatMapSequential` và `concatMap` nếu thứ tự là yêu cầu.

### Kiểm thử lỗi và kết quả một phần

- Một nhánh lỗi trong `Mono.zip` mặc định.
- Dùng `zipDelayError` khi cần chờ các nguồn kết thúc.
- Nhánh được bọc `BranchResult` trả lỗi nhưng workflow vẫn tổng hợp.
- Nhánh bắt buộc lỗi làm workflow thất bại.
- Timeout một bước và timeout toàn workflow.
- Cancellation hủy các nhánh còn hoạt động ở mức publisher.

### Integration test

Mock provider hoặc dùng stub server để kiểm tra serialization, options, timeout và lỗi HTTP. Không phụ thuộc vào model thật cho unit test. Với evaluation model thật, dùng dữ liệu tổng hợp và giới hạn chi phí.

### Kiểm thử side effect

Xác nhận retry không tạo bản ghi trùng, tool không thực thi hai lần và compensation được gọi khi bước sau thất bại. Test cancellation sau khi một side effect đã hoàn tất để xác minh trạng thái workflow phản ánh đúng thực tế.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Chạy song song các bước có phụ thuộc | Dùng dữ liệu thiếu hoặc sai thứ tự | Dùng `flatMap` theo dependency |
| Dùng `block()` trước `Mono.zip` | Các lời gọi chạy tuần tự và chặn thread | Compose publisher, subscribe một lần ở boundary |
| Gọi blocking ChatClient trên event loop | Làm nghẽn các request khác | Bọc `fromCallable` và `boundedElastic` hoặc dùng API reactive |
| Dùng `flatMap` không giới hạn cho batch lớn | Vượt rate limit/quota và cạn tài nguyên | Đặt concurrency, rate và queue bound |
| Dùng `flatMap` nhưng giả định giữ thứ tự | Output có thể đảo thứ tự | Dùng `flatMapSequential` hoặc `concatMap` |
| Nuốt mọi lỗi bằng giá trị mặc định | Kết quả giả nhưng được coi là hợp lệ | Dùng kiểu partial result và trạng thái rõ ràng |
| Retry side effect không idempotent | Gửi email/cập nhật đơn hàng nhiều lần | Idempotency key và workflow state |
| Không có deadline tổng | Workflow kéo dài qua SLA | Đặt timeout tổng và timeout từng bước |
| Tự `subscribe()` trong service | Công việc tách khỏi vòng đời caller | Trả `Mono`/`Flux` cho caller compose |
| Chỉ theo dõi lỗi cuối workflow | Không xác định được nhánh gây lỗi | Trace từng bước và từng attempt |

## 18. Quy trình thiết kế workflow nhiều lời gọi

Khi triển khai một tính năng Spring AI gồm nhiều bước, có thể làm theo thứ tự:

1. Vẽ dependency graph và xác định bước nào độc lập.
2. Định nghĩa DTO input/output cho từng bước.
3. Chọn model/client phù hợp với capability và data policy của từng bước.
4. Dùng `flatMap` cho bước phụ thuộc, `Mono.zip` cho các nhánh độc lập cố định.
5. Dùng `concatMap`, `flatMap(..., concurrency)` hoặc `flatMapSequential` cho danh sách tác vụ.
6. Bọc lời gọi blocking trên scheduler phù hợp; không block event loop.
7. Đặt concurrency, rate limit, queue bound, token/cost budget và deadline.
8. Xác định nhánh bắt buộc, nhánh tùy chọn và cách biểu diễn partial result.
9. Tách side effect, thêm authorization, idempotency và compensation nếu cần.
10. Để cancellation lan qua pipeline và quản lý cleanup.
11. Theo dõi operation/step status, usage, latency, retry và lỗi.
12. Kiểm thử dependency, concurrency, order, failure, timeout, cancellation và side effect.

## Kết luận

Kết hợp nhiều lời gọi AI hiệu quả bắt đầu từ dependency graph. Dùng `flatMap` khi bước sau cần kết quả bước trước; dùng `Mono.zip` cho một nhóm lời gọi độc lập; dùng `concatMap` khi phải giữ thứ tự tuần tự; và dùng `flatMap`/`flatMapSequential` có concurrency giới hạn cho danh sách tác vụ.

Trong Spring AI, cần đặc biệt chú ý lời gọi đồng bộ `ChatClient.call()` khi đặt vào reactive pipeline: bọc nó trong `Mono.fromCallable` và scheduler phù hợp, hoặc dùng API streaming/reactive tương ứng. Giới hạn concurrency không thay thế rate limit, quota hay cost budget. Cuối cùng, hãy định nghĩa rõ lỗi từng nhánh, timeout, cancellation và side effect để workflow có trạng thái đáng tin cậy, dễ quan sát và kiểm thử.

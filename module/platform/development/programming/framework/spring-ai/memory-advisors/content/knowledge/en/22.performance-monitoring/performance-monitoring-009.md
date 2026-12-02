# Chọn hành vi khi repository hoặc kho vector không sẵn sàng

## 1. Mục tiêu và bối cảnh

Một trợ lý học Java tích hợp `ChatClient` với `MessageChatMemoryAdvisor` để nhớ những lượt chat gần đây và `QuestionAnswerAdvisor` để tìm kiến thức từ Vector Store. Người học hỏi: “Hãy tiếp tục từ ví dụ JDBC tôi vừa gửi và giải thích kết quả kiểm thử.” Đúng lúc đó, database chứa `ChatMemoryRepository` không phản hồi. Ở một yêu cầu khác, database lịch sử hoạt động nhưng kho vector lưu tài liệu Spring AI bị lỗi kết nối.

Ứng dụng có nên gửi câu hỏi đến model **mà không có lịch sử**, trả lỗi tạm thời, dùng cache, hay xếp hàng để xử lý sau? Câu trả lời phụ thuộc vào **nguồn dữ liệu bị lỗi, nghĩa vụ bảo toàn dữ liệu, mức độ phụ thuộc của câu hỏi vào nguồn đó và yêu cầu riêng tư**.

Bài thuộc chương **Hiệu năng và giám sát** của module **SPRING_AI_MEMORY_ADVISORS**, nơi quản lý ngữ cảnh hội thoại qua `ChatMemory`, `ChatMemoryRepository`, các Advisor gắn với `ChatClient`, giới hạn cửa sổ ngữ cảnh, Vector Store, chi phí và tính nhất quán.

Sau khi học, bạn có thể:

1. Phân biệt repository đọc lịch sử, repository ghi lịch sử, Vector Store truy xuất tri thức và Vector Store lưu ký ức ngữ nghĩa.
2. Chọn giữa **fail closed**, **degraded/stateless mode** và **deferred write** theo chính sách nghiệp vụ.
3. Không nhầm **không có lịch sử/tài liệu** với **không thể đọc lịch sử/tài liệu**.
4. Không đánh dấu một lượt chat “đã lưu” khi việc ghi memory thực sự thất bại.
5. Giới hạn timeout, retry và circuit breaker mà không vô tình nhân đôi model calls/tool side effects.
6. Thiết kế đường xử lý khi Vector Store lỗi nhưng nguồn tri thức bắt buộc phải có dẫn chứng.
7. Phân biệt cảnh báo “mất ngữ cảnh” với lời hứa “đã nhớ”, kiểm soát quyền và dữ liệu nhiều tenant.
8. Xây dashboard cho `ChatClient`, repository, Vector Store, độ trễ, lỗi và tình trạng hồi phục.
9. Kiểm thử tình huống hỏng trước/sau khi gọi model, streaming, cạnh tranh, reconnect và thao tác xóa.

> **Lưu ý phiên bản:** Trong Spring AI **2.1.0**, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` được đánh dấu **deprecated**, hướng chuyển là **Session Memory**; `VectorStoreChatMemoryAdvisor` không bị deprecated. Bài sử dụng các API truyền thống vì chúng vẫn gặp trong ứng dụng hiện hữu, đồng thời đối chiếu cách xử lý với `SessionRepository`. Các chiến lược degraded/failover ở đây là **chính sách do ứng dụng thiết kế**, không phải tính năng tự động được mọi Advisor bảo đảm.

## 2. Phân biệt các phụ thuộc và điểm có thể lỗi

~~~mermaid
flowchart TD
    U["Người dùng đã xác thực"] --> API["API: authorization + policy"]
    API --> ROUTE{"Chế độ hoạt động được phép?"}
    ROUTE --> MEM["ChatClient + Memory Advisor"]
    ROUTE --> STATELESS["ChatClient không Memory Advisor"]
    MEM --> REPO[("ChatMemoryRepository / SessionRepository")]
    MEM --> RAG["RAG Advisor / Semantic Memory"]
    RAG --> VECTOR[("Vector Store")]
    VECTOR --> EMB["EmbeddingModel"]
    MEM --> MODEL["ChatModel"]
    STATELESS --> MODEL
    REPO --> OBS["Metrics / Traces"]
    VECTOR --> OBS
    MODEL --> OBS
~~~

| Phụ thuộc | Hoạt động | Lỗi có thể xảy ra | Tác động |
|---|---|---|---|
| `ChatMemoryRepository` | `findByConversationId` / `saveAll` | Timeout, pool hết kết nối, DB failover | Không đọc được history hoặc không ghi được turn mới |
| `SessionRepository` | Đọc session events / append events | Timeout, xung đột phiên bản, DB không sẵn sàng | Không xác minh được view hoặc không commit được event |
| `VectorStore` của RAG | `similaritySearch` | Endpoint lỗi, index không sẵn sàng, embedding lỗi | Không lấy được tài liệu cần chứng minh câu trả lời |
| `VectorStore` của semantic memory | Tìm/ghi message dưới dạng Document | Query/add thất bại hoặc index chưa cập nhật | Không nhớ được dữ kiện xa, hoặc không lưu được ký ức |
| `EmbeddingModel` | Tạo vector từ query/document | Quota, timeout, credential lỗi | Truy xuất/ingest vector có thể thất bại dù DB vẫn chạy |
| `ChatModel` | Sinh phản hồi | Rate limit, streaming error, timeout | Không có câu trả lời đầy đủ, có thể vẫn phát sinh token |
| Tool service | Tra cứu/thực hiện hành động | Lỗi API, partial side effect | Cần idempotency và chính sách riêng của công cụ |

**Không quy mọi lỗi thành “Vector Store down”.** Một similarity search có thể thất bại vì embedding model, xác thực, index/schema, filter expression hoặc quyền tenant. Cũng không coi lỗi `IllegalArgumentException` vì thiếu conversation ID là lỗi hạ tầng có thể retry.

### 2.1. Phân biệt bốn trạng thái truy xuất

~~~text
FOUND:
    Kho truy cập được, có dữ liệu phù hợp và caller có quyền.

EMPTY:
    Kho truy cập được, truy vấn hợp lệ nhưng không có dữ liệu phù hợp.

UNAVAILABLE:
    Chưa có câu trả lời tin cậy từ kho vì timeout/network/backend failure.

FORBIDDEN:
    Caller không được phép truy xuất hoặc conversation/source bị chặn.
~~~

`EMPTY`, `UNAVAILABLE` và `FORBIDDEN` là **ba tình huống khác nhau**. Trả `List.of()` khi DB timeout sẽ biến sự cố thành “người dùng chưa từng trò chuyện”, khiến model có thể suy luận sai mà ứng dụng không phát hiện.

## 3. Ba chiến lược phải lựa chọn có chủ đích

### 3.1. Fail closed — từ chối hoặc tạm dừng yêu cầu

Không sinh câu trả lời khi không đọc được nguồn bắt buộc, hoặc không thể đáp ứng lời hứa lưu lịch sử.

**Phù hợp với:**

- Người dùng hỏi “Hãy làm đúng như quyết định trước đó” khi history không đọc được.
- Trợ lý thực hiện công việc cần trạng thái giao dịch hoặc thông tin bảo mật.
- Câu trả lời bắt buộc dựa trên chính sách nội bộ, phải có RAG evidence được phép.
- Không có cách an toàn xác minh owner/tenant, phiên bản dữ liệu hay trạng thái `DELETING`.
- Nghiệp vụ cam kết lượt chat **phải được lưu bền vững** mới tính là thành công.

**Hành vi:** trả `503 Service Unavailable` hoặc trạng thái phụ thuộc tương đương, kèm mã lỗi ổn định, thông điệp dễ hiểu và tùy chọn thử lại. Không log raw prompt. Không tự chèn lịch sử rỗng.

### 3.2. Degraded mode — trả lời hạn chế, công khai mất ngữ cảnh

Có thể trả lời **không dùng memory/RAG** khi tác vụ độc lập và không chứa yêu cầu cần thông tin cũ hoặc nguồn bắt buộc.

**Ví dụ phù hợp:** “Giải thích chung `@Bean` là gì?” trong chế độ học thử không lưu lịch sử, khi repository đang bảo trì.

Yêu cầu:

- Chính sách server xác nhận đây là tác vụ được phép chạy stateless.
- Client biết rõ **cuộc trò chuyện hiện tại không được truy xuất/không được lưu**.
- Dùng một `ChatClient` **không gắn Memory Advisor**, không chỉ đổi tham số `conversationId`.
- Không tự phát biểu “theo lịch sử trước đây” hoặc tạo trích dẫn RAG không tồn tại.
- Không dùng cache của user/tenant khác hoặc một bản history chưa xác minh quyền.

**Degraded** là một chế độ nghiệp vụ, không phải cách che lỗi bằng `catch(Exception)`.

### 3.3. Deferred write — chấp nhận nghiệp vụ rồi ghi bù

Áp dụng cho **dữ liệu phụ**, đặc biệt indexing semantic memory, khi nguồn sự thật đã được commit vào một kho bền vững khác và việc cập nhật vector có thể làm bất đồng bộ.

Ví dụ: transcript có event ID và version đã được lưu, còn `VectorStore.add(...)` không sẵn sàng. Một outbox bền vững ghi `PENDING_INDEX`, worker replay khi backend phục hồi.

**Không được dùng deferred write như lý do trả lời “đã lưu bền vững” nếu ngay cả bản ghi nguồn/outbox cũng không commit được**.

## 4. Ma trận chọn hành vi theo mức độ phụ thuộc

| Tình huống | Hành vi mặc định nên cân nhắc | Điều kiện/giới hạn |
|---|---|---|
| Repository **đọc** lỗi, câu hỏi phụ thuộc history | **Fail closed** | Không biến lỗi thành hội thoại mới |
| Repository **đọc** lỗi, câu hỏi độc lập và user chấp nhận stateless | **Degrade có thông báo** | Không dùng lịch sử, không hứa lưu vào memory |
| Repository **ghi** lỗi sau khi đã gọi model | **Báo chưa lưu/commit thất bại** | Không tự gọi lại model để “sửa” |
| Repository **ghi** lỗi trước khi nhận request | **Từ chối hoặc chuyển sang chế độ stateless đã cho phép** | Readiness không bảo đảm những lệnh ghi về sau sẽ thành công |
| RAG vector **đọc** lỗi, câu trả lời bắt buộc có tài liệu | **Fail closed / không đưa kết luận** | Không bịa evidence/citation |
| RAG vector **đọc** lỗi, chỉ là bổ trợ | **Degrade có tuyên bố giới hạn** | Chỉ nói kiến thức tổng quan, không nêu như đã kiểm chứng từ tài liệu |
| Vector semantic memory **tìm kiếm** lỗi | **Tạm ngừng ký ức dài hạn hoặc fail closed** | Tùy yêu cầu; không giả bộ nhớ được sở thích cũ |
| Vector semantic memory **ghi** lỗi, có nguồn sự thật riêng | **Outbox bền vững + ghi bù** | Stable IDs, phân quyền, retry và trạng thái chưa index |
| Lỗi authorization, filter tenant hoặc dữ liệu mâu thuẫn | **Fail closed** | Không phải transient error để fallback |
| Không đọc được trạng thái `DELETING/DELETED` | **Fail closed** | Không dùng cache cũ rồi vô tình tái sinh conversation |
| Tool thực hiện giao dịch bị timeout không rõ kết quả | **Reconcile; không retry mù** | Idempotency key và nguồn trạng thái của tool |
| Cả repository và vector đều lỗi | **Fail closed**, trừ tính năng độc lập đã được phép | Không có điều kiện tạo câu trả lời dựa trên ký ức hay tài liệu |

**Đây là ma trận khuyến nghị**, không phải hành vi mặc định của Spring AI. Quyết định cuối phải dựa trên hợp đồng sản phẩm, classification dữ liệu, tuân thủ và sự đồng ý của người dùng khi cần.

## 5. Quy tắc nền tảng: fail safe nhưng không nói sai sự thật

Dù chọn phương án nào, cần giữ các bất biến:

1. **Authorization trước hết:** lỗi kho memory/vector không cho phép bỏ qua kiểm tra quyền tenant, conversation hoặc source.
2. **“Không có” khác “không đọc được”:** giữ trạng thái lỗi rõ, không trả danh sách rỗng khi timeout.
3. **Không hứa đã lưu khi chưa commit:** model trả lời được không chứng minh repository đã ghi thành công.
4. **Không tạo trích dẫn giả:** RAG backend lỗi không cho phép model nói “theo tài liệu đã tìm thấy”.
5. **Không tự tái chạy tool side effect:** retry một model turn có thể gửi lại email hoặc tạo giao dịch.
6. **Không dùng shared in-memory fallback như durable storage:** RAM mất dữ liệu khi restart, khác dữ liệu có transaction/backup.
7. **Không nới lỏng phân quyền vì hiệu năng:** không dùng bản cache của conversation khác hoặc filter vector mặc định rộng hơn.
8. **Không làm mất trạng thái yêu cầu:** có attempt ID, mode thực thi và commit status để client hiểu chuyện gì xảy ra.

~~~mermaid
flowchart TD
    Q["Request + principal đã xác thực"] --> AUTH{"Authorization đầy đủ?"}
    AUTH -->|Không| DENY["403/404 theo chính sách"]
    AUTH -->|Có| TYPE{"Yêu cầu cần history/evidence?"}
    TYPE --> MODE["Chính sách sản phẩm: STRICT / OPTIONAL"]
    MODE --> HEALTH{"Repository / Vector Store sẵn sàng theo điều kiện cần?"}
    HEALTH -->|Có| FULL["ChatClient memory/RAG path"]
    HEALTH -->|Không| TYPE
    TYPE -->|Bắt buộc| FAIL["503: phụ thuộc chưa sẵn sàng"]
    TYPE -->|Không bắt buộc| OPT{"Degrade đã được phép?"}
    OPT -->|Không| FAIL
    OPT -->|Có| ALT["Stateless hoặc nguồn thay thế được kiểm chứng"]
    FULL --> COMMIT{"Đã commit đúng cam kết?"}
    COMMIT -->|Có| OK["Trả thành công có ghi trạng thái"]
    COMMIT -->|Không| FAILSAVE["Báo chưa lưu, không chạy lại model mù"]
    ALT --> DEG["Công khai chế độ suy giảm, không khẳng định có memory"]
~~~

Sơ đồ diễn giải **các quyết định**; trên hệ thống thật, trạng thái dependency có thể thay đổi **sau** khi kiểm tra. Cổng thực thi vẫn phải bắt lỗi đúng nguồn và bảo toàn ngữ nghĩa khi một bước fail giữa chừng.

## 6. Khi ChatMemoryRepository đọc lịch sử bị lỗi

Một Memory Advisor truyền thống dùng `ChatMemory` để lấy lịch sử của `conversationId` rồi bổ sung vào prompt. `MessageWindowChatMemory` có thể đọc qua `ChatMemoryRepository.findByConversationId(id)`.

Nếu lần đọc thất bại:

- Không nên trả `List.of()` như thể hội thoại mới bắt đầu.
- Không tự chuyển sang `conversationId` khác hoặc `default`.
- Nếu câu hỏi cần history, trả mã lỗi phụ thuộc chưa sẵn sàng.
- Nếu chế độ stateless đã được phê duyệt, xử lý **theo đường ChatClient không có Advisor**, không dùng dữ liệu cũ không chắc quyền.

### 6.1. Ví dụ nguy hiểm: repository giả lập “rỗng” khi lỗi

~~~java
// KHÔNG NÊN: ví dụ anti-pattern, cố tình lược bỏ các method khác.
@Override
public List<Message> findByConversationId(String conversationId) {
    try {
        return delegate.findByConversationId(conversationId);
    }
    catch (RuntimeException ex) {
        return List.of(); // Biến outage thành 'chưa từng nói gì'.
    }
}
~~~

Tác hại: người dùng hỏi “Theo hợp đồng ta đã thống nhất, bước tiếp theo là gì?”, model không thấy hợp đồng nhưng vẫn có thể trả một bước nghe hợp lý. Sự cố storage bị che khuất khỏi telemetry, không có cách phân biệt history rỗng với unavailable.

### 6.2. Thiết kế phân loại lỗi ở adapter

Nên phân loại ở **ranh giới hạ tầng**:

~~~text
RepositoryAdapter.findByConversationId(id):
    validate id and access scope
    call backend with bounded deadline
    if success:
        return FOUND(messages) or EMPTY([])
    if connection/timeout/resource unavailable:
        raise MemoryDependencyUnavailable(causeCategory)
    if invalid input / permission / corrupt data:
        raise the corresponding non-retryable error
~~~

`MemoryDependencyUnavailable` là **loại lỗi do ứng dụng định nghĩa**, không phải exception mặc định của mọi Spring AI repository. Các implementation JDBC, Redis, MongoDB có thể ném các loại lỗi khác nhau; adapter chỉ chuyển đổi những lỗi hạ tầng đã xác định.

**Đừng catch mọi `RuntimeException` và chuyển thành unavailable**: lỗi lập trình, filter tenant không hợp lệ hoặc dữ liệu bị hỏng cần được điều tra riêng và thường phải fail closed.

## 7. Khi repository ghi thất bại: nghiêm trọng hơn lỗi đọc

`ChatMemoryRepository.saveAll(conversationId, messages)` trong API truyền thống **thay thế danh sách message** của ID bằng danh sách mới. Đây không phải append nguyên tử có expectedVersion.

Có một tình huống khó:

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant S as Chat Service
    participant A as Memory Advisor
    participant M as ChatModel
    participant R as ChatMemoryRepository
    U->>S: 'Tiếp tục bài học'
    S->>A: Đọc history
    A->>R: findByConversationId
    R-->>A: History H
    A->>M: H + câu hỏi
    M-->>A: Assistant answer A
    A->>R: saveAll(H + user + A)
    R--xA: Timeout / lỗi kết nối
    Note over A,R: Có thể ghi chưa xong, hoặc đã commit nhưng mất ACK
    A-->>S: Lỗi lưu memory
    S-->>U: Trạng thái chưa xác nhận đã lưu
~~~

Nếu timeout **sau khi gửi lệnh ghi**, client có thể không biết transaction đã commit hay chưa. Không được tự khẳng định “chắc chắn chưa lưu” hay “chắc chắn đã lưu” chỉ từ exception; nên dùng trạng thái **UNKNOWN_COMMIT** và xác minh sau bằng transaction ID/event version nơi phù hợp.

### 7.1. Không tự retry toàn bộ lượt để sửa lỗi ghi

~~~java
// Nguy hiểm: retry toàn bộ ChatClient call có thể gọi lại model
// và thực thi tool side effects khi lỗi xảy ra sau khi sinh.
String result = retryTemplate.execute(ctx ->
    chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
            ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content()
);
~~~

`retryTemplate` trong ví dụ là đối tượng retry do ứng dụng cấu hình. Vấn đề không nằm ở tên thư viện mà ở **phạm vi retry**: một lỗi repository ở cuối chuỗi làm model bị gọi lại, tốn token, tạo đáp án khác, thậm chí gọi lại tool ghi dữ liệu.

Hướng đúng:

1. Tạo `attemptId`/`requestId` cho mỗi user turn.
2. Phân biệt lỗi **trước model** và lỗi **sau model**.
3. Khi ghi không rõ trạng thái, đối chiếu repository/event log và attempt theo quyền trước khi tiếp tục.
4. Nếu có kho sự kiện chính đã commit, phát một **write event bền vững** sang nơi đồng bộ.
5. Nếu không có nguồn sự thật/outbox bền vững, **đừng hứa sẽ nhớ lại**.
6. Lượt sau không dùng history cũ mà coi như đã bao gồm turn vừa thất bại.

### 7.2. In-memory fallback có phù hợp không?

`InMemoryChatMemoryRepository` thuận tiện cho demo nhưng dữ liệu nằm trong RAM và không tự được chia sẻ giữa các pod. Nếu chuyển sang RAM lúc DB outage rồi âm thầm gắn lại `conversationId` cũ:

- Người dùng có thể thấy những phần lịch sử “biến mất” sau restart.
- Hai pod có các bản history khác nhau.
- Khi DB phục hồi, việc trộn dữ liệu dựa trên snapshot cũ có thể gây lost update.
- DELETE một conversation tại DB chưa chắc xóa bản memory fallback.

Chỉ dùng chế độ memory tạm **khi đó là hợp đồng sản phẩm tường minh**, tách phạm vi/ID, thời hạn sống và hành vi khôi phục rõ ràng. Đối với dữ liệu quan trọng, **fail closed** thường an toàn hơn.

## 8. Khi Vector Store của RAG không trả lời

`QuestionAnswerAdvisor` truy vấn `VectorStore` để tìm `Document` rồi thêm evidence vào prompt của yêu cầu. Một request RAG có ít nhất ba kết quả:

- **Có bằng chứng**: retrieval thành công và tìm được tài liệu phù hợp đã được phân quyền.
- **Không có bằng chứng**: retrieval thành công nhưng không có tài liệu phù hợp.
- **Không thể truy xuất**: vector DB, embedding model hoặc tầng truy vấn thất bại.

Không đồng nhất “RAG trống” với “RAG outage”. Với `RetrievalAugmentationAdvisor`, một số cấu hình có cơ chế xử lý empty context và có tùy chọn `allowEmptyContext(true)`; **đó là chính sách cho kết quả truy xuất rỗng, không phải bộ xử lý tự động mọi lỗi kết nối**.

### 8.1. RAG bắt buộc có evidence

Ví dụ trợ lý trả lời **quy định an toàn nội bộ của công ty**. Nếu index chưa sẵn sàng:

- Không sinh một câu trả lời “theo tài liệu công ty” dựa trên kiến thức phổ biến của model.
- Trả lời rõ hệ thống **chưa thể xác minh bằng nguồn bắt buộc**.
- Không tạo đường link/citation tưởng tượng.
- Không đổi metadata filter sang truy vấn toàn index để “cố tìm thứ gì đó”.

### 8.2. RAG chỉ là bổ trợ

Ví dụ trợ lý dạy lý thuyết Java cơ bản, tài liệu retrieval chỉ dùng làm ví dụ bổ sung:

- Có thể dùng `ChatClient` không có RAG Advisor để giải thích khái niệm chung.
- Phải ghi rõ **chưa thể đối chiếu với tài liệu nội bộ**.
- Tránh đưa ra kết luận đặc thù về công ty, dự án hoặc người dùng.
- Không cố trả trích dẫn từ bản cache không còn quyền/phiên bản hợp lệ.

Lựa chọn degrade thuộc **tầng ứng dụng**; không nên sửa `QuestionAnswerAdvisor` bằng một `catch` bỏ mọi lỗi vector rồi truyền tài liệu rỗng mà không báo trạng thái.

## 9. Semantic memory qua VectorStoreChatMemoryAdvisor

`VectorStoreChatMemoryAdvisor` khác `QuestionAnswerAdvisor`: nó **đọc các thông điệp hội thoại tương đồng**, thêm ký ức vào system message và **ghi user/assistant message vào Vector Store**. Vì vậy outage có thể xảy ra khi **đọc** hoặc khi **ghi**.

| Hoạt động | Khi thất bại | Hướng hành xử |
|---|---|---|
| Truy xuất ký ức ngữ nghĩa | Không tìm được sở thích/sự kiện cũ | Với tác vụ cần nhớ: fail closed; tác vụ độc lập: chế độ không ký ức đã thông báo |
| Ghi ký ức mới | Lượt sau có thể không nhớ câu vừa nói | Không báo “đã lưu ký ức”; ghi bù chỉ khi có nguồn sự thật bền vững |
| Embedding query thất bại | Có thể lỗi dù Vector DB còn hoạt động | Quan sát dependency embedding riêng |
| Index chậm hoặc eventual consistency | Ký ức mới chưa xuất hiện ngay | Đối chiếu nguồn transcript/session đã commit khi cần read-your-writes |

**Không thay thế Vector Store bằng một repository ChatMemory rồi giả định hai cơ chế tương đương**: vector retrieval theo tương đồng, còn message window/session view theo thứ tự lượt. Thay đổi đường nhớ có thể làm model thấy nội dung khác, cần một chế độ được thiết kế và đánh giá riêng.

Cẩn trọng khi kết hợp cùng `MessageChatMemoryAdvisor`: cả hai nguồn có thể mang thông tin trùng ý. Trong degrade, tránh chuyển sang nguồn khác mà không kiểm tra phân quyền, độ mới và giới hạn token.

## 10. Thiết kế hai ChatClient riêng để điều hướng có kiểm soát

Một cách dễ kiểm chứng là có **ChatClient bình thường** với Memory Advisor và **ChatClient stateless** không gắn Advisor. Cấu hình ví dụ với Spring AI 2.1 (API Chat Memory truyền thống):

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatModesConfiguration {

    @Bean("statefulChatClient")
    ChatClient statefulChatClient(
            ChatModel chatModel, ChatMemory chatMemory) {
        return ChatClient.builder(chatModel)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
            )
            .build();
    }

    @Bean("statelessChatClient")
    ChatClient statelessChatClient(ChatModel chatModel) {
        // Không có Memory Advisor, không tự đọc/ghi repository.
        return ChatClient.builder(chatModel).build();
    }
}
~~~

Ví dụ lớp service điều hướng theo policy:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public final class ConversationModeService {

    public enum Policy { MEMORY_REQUIRED, STATELESS_ALLOWED }

    public record Reply(String content, String executionMode,
                        String storageState) {}

    public interface Access {
        // Actor đã được xác thực phía server.
        void requireWrite(String actorId, String conversationId);
    }

    public interface DependencyGate {
        // Tín hiệu cho phép/không cho phép vào dependency hiện tại.
        // KHÔNG bảo đảm lệnh sau đó sẽ thành công.
        boolean memoryPathAvailable();
    }

    private final ChatClient stateful;
    private final ChatClient stateless;
    private final Access access;
    private final DependencyGate dependencies;

    public ConversationModeService(
            @Qualifier("statefulChatClient") ChatClient stateful,
            @Qualifier("statelessChatClient") ChatClient stateless,
            Access access, DependencyGate dependencies) {
        this.stateful = stateful;
        this.stateless = stateless;
        this.access = access;
        this.dependencies = dependencies;
    }

    public Reply reply(String actorId, String conversationId,
                       String question, Policy policy) {

        access.requireWrite(actorId, conversationId);

        if (!dependencies.memoryPathAvailable()) {
            if (policy == Policy.MEMORY_REQUIRED) {
                throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "Conversation memory temporarily unavailable");
            }

            String answer = stateless.prompt()
                .system("Tra loi doc lap, khong gia vo biet lich su.")
                .user(question)
                .call()
                .content();

            // Không ghi memory; không được nói 'đã lưu'.
            return new Reply(answer, "STATELESS_DEGRADED",
                "NOT_STORED");
        }

        String answer = stateful.prompt()
            .user(question)
            .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, conversationId))
            .call()
            .content();

        return new Reply(answer, "STATEFUL",
            "MEMORY_PATH_RETURNED_NOT_AUDITED");
    }
}
~~~

**Điều kiện bắt buộc để hiểu ví dụ đúng:**

- `Access` và `DependencyGate` là interface do ứng dụng định nghĩa, **không phải tính năng Spring AI tự tạo**.
- `Policy` phải đến từ **quy tắc server/nhu cầu được người dùng chấp nhận**, không được client tự chuyển từ `MEMORY_REQUIRED` thành `STATELESS_ALLOWED` để bỏ qua kiểm soát.
- `memoryPathAvailable()` là tín hiệu **tư vấn trước request**, không phải bằng chứng backend sẽ sống tới cuối. Nếu `stateful.prompt().call()` lỗi **sau khi model đã sinh**, ứng dụng phải báo lỗi ghi/đối chiếu trạng thái, **không catch và tự chạy lại bằng stateless**.
- Trạng thái `MEMORY_PATH_RETURNED_NOT_AUDITED` chỉ nói đường ChatClient có Advisor đã trả kết quả, **không phải bằng chứng đã lưu bền vững**. `ChatClient.content()` tự nó không chứng minh persistence đúng yêu cầu trong mọi topology; khi sản phẩm có cam kết lưu, ứng dụng cần ghi nhận/đối chiếu trạng thái commit tại điểm ghi trước khi báo thành công.
- Câu trả lời `STATELESS_DEGRADED` nên được hiển thị rõ trên UI là **không sử dụng hoặc lưu lịch sử**. Không nối nó âm thầm vào một transcript chính thức rồi bảo đảm model nhớ ở lượt sau.
- Stateless client ở đây **không có RAG, tool hoặc memory Advisor**; nếu cần một số Advisor khác, cấu hình allowlist riêng và kiểm tra quyền/nguồn.

Ví dụ minh họa cơ chế chọn đường; production cần attempt tracking, timeout, telemetry, lưu nguồn sự thật và handling khi write fail.

## 11. Cổng truy xuất vector: giữ riêng EMPTY và UNAVAILABLE

Một thiết kế dễ kiểm thử là tách `VectorStore` khỏi quyết định sản phẩm. Lớp adapter truy xuất với **filter được tạo bởi server**, lớp chính sách quyết định có được trả lời khi không có evidence hay không.

### 11.1. Truy vấn được giới hạn theo tenant

Ví dụ Java với `VectorStore` và `SearchRequest`:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class TenantScopedVectorSearch {

    private final VectorStore store;

    public TenantScopedVectorSearch(VectorStore store) {
        this.store = store;
    }

    public List<Document> search(String tenantId, String question) {
        // tenantId phải đến từ Security principal đã xác thực,
        // không phải tham số do model hoặc client tự khai.
        var tenantFilter = new FilterExpressionBuilder()
            .eq("tenantId", tenantId)
            .build();

        return store.similaritySearch(
            SearchRequest.builder()
                .query(question)
                .topK(4)
                .filterExpression(tenantFilter)
                .build()
        );
    }
}
~~~

Đoạn mã trên chỉ minh họa **truy vấn có phạm vi**; cần cấu hình index, EmbeddingModel và xác minh backend hỗ trợ lọc metadata tương ứng. Không có bộ lọc ở vector query thì lớp quyết định failover phía sau **không bù được lỗi phân quyền**.

### 11.2. Chọn hành vi sau khi adapter phân loại lỗi

~~~java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

public final class EvidencePolicy {

    public enum Need { REQUIRED, OPTIONAL }

    public record Result(List<Document> documents, boolean degraded) {}

    public static final class VectorDependencyUnavailable
            extends RuntimeException {

        public VectorDependencyUnavailable(Throwable cause) {
            super("Vector retrieval unavailable", cause);
        }
    }

    public Result retrieve(
            TenantScopedVectorSearch search,
            String authenticatedTenantId,
            String question, Need need) {

        try {
            List<Document> docs =
                search.search(authenticatedTenantId, question);

            if (docs == null) {
                // Null không phải là 'không tìm thấy'.
                throw new IllegalStateException(
                    "VectorStore returned an invalid null result");
            }

            // EMPTY là một trạng thái hợp lệ riêng.
            return new Result(List.copyOf(docs), false);
        }
        catch (VectorDependencyUnavailable ex) {
            if (need == Need.REQUIRED) {
                throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "Required evidence is temporarily unavailable");
            }

            // Không gắn nhãn 'không có tài liệu' cho kết quả này.
            return new Result(List.of(), true);
        }
    }
}
~~~

**Phần bắt lỗi là điểm tích hợp quan trọng:** `VectorDependencyUnavailable` là **kiểu lỗi do ứng dụng định nghĩa**, và `TenantScopedVectorSearch` minh họa phía trên **chưa chuyển đổi các lỗi backend** thành kiểu đó. Khi triển khai, đặt một adapter hạ tầng ở giữa để nhận diện chính xác connection/timeout/overload rồi bọc thành `VectorDependencyUnavailable`; không catch `RuntimeException` chung cho mọi lỗi. Lỗi filter, dữ liệu hỏng, authentication hoặc phân quyền phải được xử lý riêng, thường fail closed.

Cũng cần xử lý `docs.isEmpty()`: nếu evidence là **bắt buộc**, không có kết quả truy xuất có thể khiến ứng dụng từ chối đưa ra kết luận vì **thiếu bằng chứng**; đó là quyết định khác với backend unavailable và có mã trạng thái/telemetry khác.

Nếu dùng `QuestionAnswerAdvisor` hoặc `RetrievalAugmentationAdvisor` để tự tìm kiếm, hãy thực thi chính sách **ở đúng tầng retrieval/Advisor** hoặc định tuyến sang `ChatClient` khác. **Đừng vừa tự search vừa để Advisor tự search lại** rồi tuyên bố đã áp dụng fallback trên lần truy xuất ấy.

### 11.3. Khi lựa chọn nguồn thay thế

Nguồn thay thế có thể là bản snapshot tài liệu đã được ký/phiên bản hóa, cache được phân quyền hoặc một dịch vụ tìm kiếm khác có hợp đồng chứng cứ tương đương.

Phải xác minh:

- Caller còn quyền truy cập dữ liệu, kể cả khi ACL vừa thay đổi.
- Dữ liệu không vượt `maxStaleness` phù hợp trường hợp sử dụng.
- Có `sourceId`, `revision`, thời điểm cập nhật và cơ chế kiểm chứng nguồn.
- Không dùng cache chung giữa các tenant/conversation.
- Không gọi dữ liệu quá hạn là “chính sách hiện hành”.

Nếu không có các điều kiện đó, **từ chối an toàn** tốt hơn là suy diễn từ tài liệu cũ.

## 12. Timeout, Retry, Circuit Breaker và Bulkhead

Các cơ chế khả dụng thường đến từ **ứng dụng, driver, HTTP client hoặc thư viện resilience như Resilience4j**; không phải `MessageChatMemoryAdvisor` mặc định bảo đảm chúng.

### 12.1. Timeout có giới hạn và ngân sách toàn lượt

Đặt một deadline cho HTTP request, rồi chia ngân sách cho các bước:

~~~text
Tổng ngân sách minh họa: 8.000 ms

Authorization             300 ms
Repository read           600 ms
Vector search            1.000 ms
ChatModel                5.000 ms
Repository write          500 ms
Buffer / overhead         600 ms
                        --------
Tổng                    8.000 ms
~~~

Các số trên chỉ là **ví dụ lập ngân sách**, không phải cấu hình mặc định. Trong thực tế phải dựa trên SLO, latency p95/p99 và thời gian model/tool.

Quy tắc:

- Đặt connection/read/write timeout ở **driver hoặc network client thực**, không chỉ tại controller.
- Khi dùng Reactor `timeout(...)`, upstream có thể nhận `cancel`, nhưng **không bảo đảm một JDBC call blocking đã dừng** hay provider đã ngừng tính phí.
- Nếu request đã timeout, worker cũ vẫn có thể hoàn thành và ghi memory. Cần attempt/version/fencing để từ chối stale writer khi cần.
- Không để hàng chục request chờ database vô hạn làm cạn connection pool, thread hoặc event loop.

### 12.2. Chỉ retry những thao tác thực sự an toàn

| Phép gọi | Có thể retry ngay? | Lưu ý |
|---|---|---|
| Đọc history thuần túy | Có, giới hạn số lần | Chỉ với lỗi transient; deadline và jitter |
| Vector similarity search | Có, giới hạn số lần | Không mở rộng filter; embedding cũng có chi phí |
| Ghi `saveAll` khi đã có timeout | **Không mặc định** | Có thể đã commit; cần reconcile/version |
| `VectorStore.add(...)` | Không mặc định | Có thể ghi một phần; phải có stable IDs/idempotency |
| Session `appendEvent` cùng event ID ổn định | Có điều kiện | Kiểm chứng hợp đồng idempotent của backend |
| Gọi toàn bộ `ChatClient.call()` | Không tự động | Model/tool/repository có side effects |
| Đặt lịch, gửi email qua tool | Không nếu chưa có idempotency | Timeout không chứng minh chưa thực thi |
| DELETE conversation | Chỉ với workflow được thiết kế idempotent | Cần trạng thái `DELETING` và chặn ghi muộn |

Đối với các truy vấn đọc, có thể dùng **exponential backoff có jitter**, giới hạn 1–2 lần retry và dừng khi vượt deadline. Không retry lỗi quyền, sai schema, credential, filter hoặc dữ liệu không hợp lệ.

### 12.3. Circuit breaker

Circuit breaker bảo vệ ứng dụng khi backend liên tục lỗi:

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Tỷ lệ lỗi qua ngưỡng
    OPEN --> HALF_OPEN: Hết thời gian chờ
    HALF_OPEN --> CLOSED: Probe thành công theo tiêu chí
    HALF_OPEN --> OPEN: Probe thất bại
~~~

- `CLOSED`: cho phép request đi tới backend.
- `OPEN`: từ chối nhanh và chuyển sang chính sách fail/degrade đã xác định; **không trả dữ liệu giả**.
- `HALF_OPEN`: chỉ cho vài probe để kiểm tra khôi phục.
- Nên có breaker **riêng theo dependency và loại operation** như `memoryRead`, `vectorQuery` và `vectorWrite`; một hệ hỏng ở đường ghi không nhất thiết đồng nghĩa đường đọc không dùng được.

Ví dụ cấu hình **Resilience4j** minh họa, cần có starter tương thích nếu dùng thực:

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      memoryRead:
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        waitDurationInOpenState: 10s
      vectorQuery:
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        waitDurationInOpenState: 10s
  retry:
    instances:
      vectorQuery:
        maxAttempts: 2
        waitDuration: 150ms
~~~

Các ngưỡng là **ví dụ để thảo luận**. Chỉ khai báo YAML chưa tự bọc `ChatMemoryRepository`/`VectorStore`: ứng dụng phải **gắn decorator, annotation hoặc programmatic wrapper** của thư viện. Cần đặt predicate lỗi rõ ràng để circuit breaker không tính `FORBIDDEN`/validation thành lỗi backend.

### 12.4. Bulkhead, rate limit và queue

- **Bulkhead** giới hạn số request đang dùng backend để tránh cạn tài nguyên.
- **Rate limit** kiểm soát tải theo actor/tenant, không dùng để bỏ qua authorization.
- **Queue có trần** phù hợp với việc phải xử lý tuần tự theo conversation ID; queue không được tăng vô hạn khi backend down.
- **Backpressure** cần thiết với streaming, nhưng không tự biến thao tác DB blocking thành non-blocking.
- Khi circuit breaker mở, nên từ chối sớm hoặc degrade theo policy, không ép mọi request chờ deadline tối đa.

**Không chia một breaker duy nhất cho mọi conversation nếu lỗi thực ra chỉ thuộc một tenant hoặc một collection/index cụ thể**, nhưng cũng không tạo breaker/metric có cardinality vô hạn theo từng conversation ID.

## 13. Khi nào có thể ghi bù Vector Store bằng Outbox?

Một cách tương đối an toàn để trì hoãn indexing là **transactional outbox**: commit dữ liệu nguồn và một công việc cần thực thi vào cùng transaction của kho bền vững.

~~~mermaid
sequenceDiagram
    participant S as Chat Service
    participant DB as Source DB + Outbox
    participant W as Index Worker
    participant VS as VectorStore
    S->>DB: Transaction: save transcript/event + outbox
    DB-->>S: COMMITTED
    S-->>S: Đánh dấu INDEX_PENDING
    W->>DB: Claim pending job + idempotency key
    W->>VS: Add/upsert document
    VS-->>W: ACK hoặc timeout
    W->>DB: Mark indexed hoặc schedule retry
    Note over W,VS: Nếu mất ACK, kiểm tra trước khi replay
~~~

### 13.1. Nội dung tối thiểu một outbox job

~~~text
vector_index_outbox:
  event_id            UUID, unique
  tenant_id           String
  conversation_id     String
  source_message_id   String
  source_revision     Long
  operation           UPSERT | DELETE
  status              PENDING | IN_PROGRESS | DONE | FAILED
  attempt_count       Int
  next_attempt_at     Timestamp
  created_at          Timestamp
  last_error_code     String nullable
~~~

Không nhất thiết lưu **toàn bộ raw text** trong outbox. Có thể lưu reference tới nguồn đã được phân quyền, rồi worker đọc dữ liệu và áp dụng policy trước embedding. Nếu phải lưu payload, mã hóa và áp dụng retention.

### 13.2. Các điều kiện để replay không nhân đôi

1. **ID ổn định:** cùng một sự kiện/index document có identity nhất quán.
2. **Upsert thực sự được backend hỗ trợ:** `VectorStore.upsert(...)` trong Spring AI là khả năng tùy chọn; implementation mặc định có thể ném `UnsupportedOperationException`. Không thay thế bằng `add` rồi mặc định idempotent.
3. **Kiểm tra revision:** không index lại phiên bản cũ sau khi nguồn đã đổi.
4. **Tombstone/DELETE trước:** không hồi sinh embedding của conversation đã xóa.
5. **Không bỏ qua phân quyền tenant:** worker cũng phải chọn đúng collection/filter.
6. **Giới hạn retry, backoff, dead-letter và cảnh báo lag**.
7. **Xử lý kết quả không chắc chắn:** timeout sau write có thể đã commit; nếu không có idempotent API, cần quy trình reconcile thay vì thêm bản sao.

**Outbox chỉ có ý nghĩa khi dữ liệu nguồn và job đã được commit bền vững.** Nếu nguồn sự thật chính cũng down, không thể tuyên bố “sẽ ghi bù” chỉ vì ứng dụng còn một queue RAM.

## 14. Cache và nguồn thay thế: hữu ích nhưng có điều kiện

Cache có thể giảm số lần truy xuất khi backend bận, nhưng cũng tạo rủi ro stale data và lộ quyền.

| Cache | Có thể dùng? | Điều kiện |
|---|---|---|
| Tài liệu Java công khai, có version | Thường được | TTL, source revision và nguồn kiểm chứng |
| Tài liệu nội bộ theo nhóm | Có điều kiện | Recheck ACL/tenant, encryption, TTL |
| Lịch sử hội thoại của người dùng | Rất thận trọng | Quyền owner, trạng thái DELETE, consistency và phạm vi instance |
| Quyết định hiện hành về quyền/hợp đồng | Thường không nên stale | Cần nguồn sự thật đáng tin, fail closed nếu không xác minh |
| Embedding cache | Có thể | Version embedding model, không chia chéo tenant và policy |
| Trạng thái “không có dữ liệu” | Có điều kiện | Không cache lỗi UNAVAILABLE thành EMPTY |

**Không lưu cache chung dưới khóa `conversationId` do client cung cấp mà không kiểm tra quyền**. Nếu authorization backend không sẵn sàng, không dùng cache lịch sử như một đường bypass.

Chiến lược `stale-while-revalidate` có thể phù hợp với tài liệu công khai, nhưng thường không phù hợp với dữ liệu người dùng vừa thay đổi hoặc quy định cần bản hiện hành. Nên đo `cache_age` và thể hiện chất lượng nguồn trong phản hồi.

## 15. Streaming: lỗi xảy ra sau khi đã gửi chunk đầu

Với `ChatClient.stream().content()`, HTTP/SSE có thể đã gửi status 200 và vài event `delta` trước khi lỗi lưu memory hoặc vector write xuất hiện.

~~~text
Client nhận:  "Hãy tạo bean ChatMemory..."
Client nhận:  "Sau đó đặt maxMessages..."
Server:       Repository write timeout
Client:       Đã thấy văn bản nhưng không biết đã lưu hay chưa
~~~

Không thể luôn đổi HTTP 200 thành 503 **sau khi headers đã gửi**. Vì vậy cần một hợp đồng giao thức:

- Mỗi generation có `attemptId` và state `STREAMING/COMPLETED/FAILED/CANCELLED/UNKNOWN_COMMIT`.
- Chỉ phát event `done` khi **điều kiện hoàn tất theo nghiệp vụ** được xác minh; không chỉ vì nguồn token tạm dừng.
- Nếu commit thất bại sau khi phát vài chunk, gửi event `error` được chuẩn hóa **nếu kết nối còn mở**; nếu đã ngắt, lưu trạng thái để client tra cứu lại.
- Không coi `onErrorResume(... Flux.empty())` là xử lý lỗi an toàn: nó có thể tạo một completion giả.
- `doFinally` nên dùng để metrics/cleanup nhẹ, không dùng làm nơi tự commit lại toàn bộ memory hoặc xóa conversation.
- Cancel không hoàn tác tool side effects, token provider hoặc những ghi chép đã xảy ra.

### 15.1. Ví dụ quan sát tín hiệu mà không sửa stream

~~~java
import reactor.core.publisher.Flux;

Flux<String> chunks = chatClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        MemoryAdvisor.CONVERSATION_ID, conversationId))
    .stream()
    .content()
    .doOnError(error -> recordFailureCategory(error))
    .doOnCancel(() -> recordCancellation())
    .doFinally(signal -> recordTerminalSignal(signal));
~~~

`recordFailureCategory`, `recordCancellation` và `recordTerminalSignal` là các callback ứng dụng, không phải API Spring AI. Chúng không nên log raw prompt/chunks hoặc thực hiện DB blocking trên Netty event loop.

Nếu tầng nghiệp vụ cần phân biệt memory read fail và write fail **ở bên trong Advisor**, nên instrument adapter/repository và generation state rõ ràng, không cố suy ra vị trí lỗi từ `Flux` terminal signal đơn lẻ.

## 16. Giám sát: biết hệ thống đang degrade hay mất dữ liệu

Spring AI hỗ trợ observability dựa trên Micrometer cho `ChatClient`, `ChatModel`, `EmbeddingModel` và `VectorStore`. Ví dụ tên observation:

- `gen_ai.chat.client.operation`: thời lượng ChatClient call/stream.
- `gen_ai.client.operation`: thao tác của model provider.
- `db.vector.client.operation`: truy vấn/thêm/xóa/upsert vector, khi backend được instrument.

Theo cấu hình exporter, tên Prometheus có thể là `gen_ai_chat_client_operation_seconds_count`, `gen_ai_client_operation_seconds_count` và `db_vector_client_operation_seconds_count`.

**Các metric built-in không tự nói “memory write đã commit đúng contract”**. Cần thêm chỉ số ở adapter/điểm điều phối nghiệp vụ.

### 16.1. Metrics cần có

| Metric gợi ý | Nhóm giá trị | Dùng để |
|---|---|---|
| `app.memory.read.failures` | `reason=timeout/unavailable` | Phát hiện mất khả năng đọc history |
| `app.memory.write.failures` | `reason=timeout/conflict` | Phát hiện commit lỗi/không chắc |
| `app.vector.query.failures` | `reason=backend/embedding` | Phân biệt lỗi retrieval |
| `app.vector.write.failures` | `reason=backend/index` | Phát hiện lỗi ingest semantic memory |
| `app.chat.degraded.requests` | `mode=stateless/no_rag` | Đo số request giảm chất lượng |
| `app.chat.rejected.requests` | `dependency=memory/vector` | Đo request fail closed |
| `app.chat.unknown_commit` | Không có raw ID label | Theo dõi trạng thái cần reconcile |
| `app.vector.outbox.pending` | Tổng số job | Biết backlog phải ghi bù |
| `app.vector.outbox.age.seconds` | Lag | Biết ký ức ngữ nghĩa trễ bao lâu |
| `app.dependency.circuit.state` | `closed/open/half_open` | Quan sát breaker và hồi phục |
| `app.memory.operation.latency` | read/write | Thấy p95/p99 và nghẽn pool |
| `app.chat.model.calls_per_turn` | Phân phối | Phát hiện retry gây nhân đôi model |
| `app.chat.permission.denied` | Count | Phát hiện truy cập bị chặn |

Đặt cảnh báo dựa trên **tỷ lệ lỗi + số lượng request + thời gian kéo dài**, không chỉ một lỗi đơn lẻ. Những ngưỡng dưới đây là ví dụ để thiết kế SLO:

~~~text
ALERT: memory read errors > 2% trong 5 phút và >= 100 requests
ALERT: memory write unknown-commit > 0 trong 5 phút
ALERT: vector query availability < 99% trong 10 phút
ALERT: outbox oldest pending > 15 phút
ALERT: degraded mode kéo dài hơn cửa sổ bảo trì đã công bố
~~~

Những ngưỡng này **không phải mặc định của Spring AI**; phải điều chỉnh theo criticality, traffic và tolerance của dịch vụ.

### 16.2. Ví dụ Micrometer counter tùy biến

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class MemoryFailureMetrics {

    private final Counter readUnavailable;
    private final Counter writeUnavailable;

    public MemoryFailureMetrics(MeterRegistry registry) {
        readUnavailable = Counter
            .builder("app.memory.read.failures")
            .tag("reason", "unavailable")
            .register(registry);

        writeUnavailable = Counter
            .builder("app.memory.write.failures")
            .tag("reason", "unavailable")
            .register(registry);
    }

    public void recordReadFailure() {
        readUnavailable.increment();
    }

    public void recordWriteFailure() {
        writeUnavailable.increment();
    }
}
~~~

Mã trên chỉ tạo custom counters, chưa bao gồm logic bắt lỗi từ adapter. Không đưa `conversationId`, user ID, email, prompt hoặc exception message vào metric tags; chúng có thể gây **high cardinality** và rò rỉ.

### 16.3. Log có ích mà không rò dữ liệu

Nên log:

~~~text
request_attempt=<opaque internal id>
dependency=memoryRepository
operation=saveAll
outcome=UNKNOWN_COMMIT
duration_ms=480
error_code=DB_TIMEOUT
mode=STATEFUL
~~~

Đây là mẫu event/field, **không phải yêu cầu phải log ID người dùng**. Không log raw conversation ID, toàn bộ list messages, RAG documents, tool results hoặc stack trace chứa dữ liệu nhạy cảm. Nội dung prompt/completion trong Spring AI Observability mặc định không được bật để xuất; kiểm tra cả proxy/APM/custom logger.

## 17. Phục hồi backend: tránh “đã healthy là lập tức chạy full”

Khôi phục service nên có một state machine vận hành rõ:

~~~text
HEALTHY
   |
   | lỗi tăng tới ngưỡng
   v
DEGRADED_OR_OPEN
   |
   | probe có giới hạn thành công
   v
RECOVERING
   |
   | xác minh dữ liệu và backlog ổn định
   v
HEALTHY
~~~

Ở trạng thái `RECOVERING`:

1. Kiểm tra connection pool, schema/index, embedding model và quyền truy cập.
2. Đảm bảo authorization/tenant filters không bị bỏ qua trong quá trình bảo trì.
3. Đối chiếu những lượt có `UNKNOWN_COMMIT`; đừng replay prompt đã gọi model khi chưa xác minh.
4. Xử lý outbox theo thứ tự/version với rate limit; ưu tiên DELETE/tombstone.
5. Đối chiếu tính nhất quán transcript–memory–vector; kiểm tra document không bị nhân đôi.
6. Kiểm tra request của conversation đã xóa **không thể tạo lại dữ liệu** từ worker cũ.
7. Cho phép một lượng nhỏ request bình thường trước khi mở traffic đầy đủ.
8. Quan sát error rate, lag, p95/p99, phiên bản schema và quality của kết quả.

**Heartbeat thành công không chứng minh mọi operation đều hoạt động.** Có thể đọc DB thành công nhưng ghi bị từ chối, hoặc vector query được nhưng index dimension sai ở đường ingest.

### Runbook sự cố cho on-call

| Bước | Câu hỏi kiểm tra |
|---|---|
| Detect | Lỗi xuất phát từ repository, vector DB, embedding hay ChatModel? |
| Scope | Bao nhiêu tenant, conversation, endpoint và operations bị ảnh hưởng? |
| Protect | Có cần mở breaker, giới hạn tải, tạm dừng tool ghi hoặc từ chối yêu cầu không? |
| Communicate | UI/API đã chỉ rõ degraded/unsaved cho người dùng chưa? |
| Recover | Backend đã đọc **và ghi** được theo schema/ACL hiện tại chưa? |
| Reconcile | Có pending outbox, UNKNOWN_COMMIT, duplicate hay stale index không? |
| Verify | Synthetic probe và test phân quyền/consistency đã pass chưa? |
| Close | Metrics/SLO ổn định, backlog về ngưỡng và bài học sự cố đã được ghi nhận chưa? |

Không đưa dữ liệu hội thoại thật vào báo cáo sự cố nếu không có quy trình được phê duyệt.

## 18. Kiểm thử bằng fault injection trước khi lên production

Không cần tắt database thật của mọi người dùng để thử resilience; có thể dùng fake repository/vector gateway hoặc môi trường test cô lập.

### 18.1. Ma trận thử nghiệm

| Trường hợp | Kỳ vọng tối thiểu |
|---|---|
| Memory read trả empty hợp lệ | Hội thoại mới/không có dữ liệu, không báo outage |
| Memory read timeout | Không biến thành lịch sử rỗng; policy strict báo 503 |
| Memory write timeout **trước** commit | Không hứa đã lưu; attempt trạng thái rõ |
| Memory write timeout **sau** commit | Không ghi trùng; reconcile `UNKNOWN_COMMIT` |
| Vector query rỗng | Phân biệt no evidence với backend failure |
| Vector query timeout, evidence required | Không sinh câu trả lời dựa trên nguồn không tồn tại |
| Vector query timeout, evidence optional | Có thể degrade nhưng phải gắn thông báo và không có citation giả |
| Embedding endpoint lỗi | Không quy tất cả thành vector DB down |
| Filter tenant invalid/unauthorized | Fail closed; không retry hoặc mở rộng truy vấn |
| Vector write thất bại, source commit OK | Outbox pending và replay idempotent khi phục hồi |
| Vector write thất bại, không có durable source | Không cam kết sẽ đồng bộ sau |
| Redis/DB phục hồi nhưng schema/index sai | Không coi hệ full healthy |
| Circuit open | Phản hồi nhanh theo policy, không gọi backend quá mức |
| Concurrent turns cùng conversation | Không lost update, không đảo thứ tự vô ý |
| HTTP stream mất kết nối | Attempt state rõ, không sinh lại vô điều kiện |
| DELETE đang chạy khi outbox replay | Không hồi sinh document của conversation đã xóa |
| User B giả conversation ID của A | Không đọc được memory hay evidence của A |

### 18.2. Unit test chính sách tách biệt trạng thái

Ví dụ kiểm tra chính sách thuần Java, **không phụ thuộc backend thật**:

~~~java
public final class DependencyDecision {

    public enum Availability { AVAILABLE, EMPTY, UNAVAILABLE }
    public enum Need { REQUIRED, OPTIONAL }
    public enum Action { USE_DATA, NO_EVIDENCE, DEGRADE, FAIL_CLOSED }

    public static Action choose(
            Availability availability, Need need) {

        return switch (availability) {
            case AVAILABLE -> Action.USE_DATA;
            case EMPTY -> Action.NO_EVIDENCE;
            case UNAVAILABLE ->
                need == Need.REQUIRED
                    ? Action.FAIL_CLOSED
                    : Action.DEGRADE;
        };
    }
}
~~~

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class DependencyDecisionTest {

    @Test
    void requiredSourceDownMeansFailClosed() {
        assertEquals(
            DependencyDecision.Action.FAIL_CLOSED,
            DependencyDecision.choose(
                DependencyDecision.Availability.UNAVAILABLE,
                DependencyDecision.Need.REQUIRED));
    }

    @Test
    void optionalSourceDownCanDegrade() {
        assertEquals(
            DependencyDecision.Action.DEGRADE,
            DependencyDecision.choose(
                DependencyDecision.Availability.UNAVAILABLE,
                DependencyDecision.Need.OPTIONAL));
    }

    @Test
    void emptyIsNotAnOutage() {
        assertEquals(
            DependencyDecision.Action.NO_EVIDENCE,
            DependencyDecision.choose(
                DependencyDecision.Availability.EMPTY,
                DependencyDecision.Need.REQUIRED));
    }
}
~~~

**Lưu ý:** `NO_EVIDENCE` không có nghĩa được phép đưa ra kết luận. Tầng nghiệp vụ còn phải quy định: câu hỏi yêu cầu tài liệu bắt buộc thì **báo không đủ bằng chứng**, không sinh câu trả lời tưởng tượng; tác vụ độc lập mới có thể trả lời chung.

### 18.3. Integration test có trạng thái ghi

- Fake `ChatMemoryRepository`: phương thức đọc lỗi, phương thức ghi lỗi hoặc ghi xong rồi ném timeout.
- Fake `VectorStore`/adapter: truy vấn trả empty, trả Document, timeout, nhận sai filter.
- Fake ChatModel có bộ đếm để chứng minh **không tự gọi lại** sau memory save failure.
- Kiểm tra các message thực trong repository và event/attempt DB, không chỉ HTTP status.
- Giả lập hai subscription vào cùng stream; đo số model calls và tác dụng phụ của tool.
- Kiểm tra fallback mode không sử dụng Memory Advisor và không ghi vào conversation chính thức.
- Thử race DELETE với outbox/index worker và các request đang chạy.

Nếu dùng `StepVerifier` cho stream, kiểm tra riêng `onComplete`, `onError` và `cancel`; một fallback `onErrorResume` không được làm nhầm trạng thái commit sang thành công.

## 19. Các lỗi triển khai thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| DB down nhưng chatbot tự nói “cuộc trò chuyện mới” | Catch lỗi read và trả `List.of()` | Giữ `UNAVAILABLE`, fail closed hoặc stateless rõ ràng |
| Model trả lời nhưng lượt sau không thấy câu đó | Memory write lỗi/timeout | Không hứa đã lưu, reconcile attempt |
| Retry làm gửi email hai lần | Retry cả ChatClient/tool loop | Stable attempt và tool idempotency |
| RAG outage mà model vẫn trích dẫn “tài liệu nội bộ” | Nuốt lỗi vector và dùng prompt gợi ý sai | Bắt buộc evidence thì fail closed |
| RAG query rỗng bị xem như outage | Trộn EMPTY và UNAVAILABLE | Phân loại kết quả riêng |
| Vector DB khỏe nhưng truy vấn vẫn lỗi | Embedding quota, schema hoặc filter | Quan sát các dependency/operation riêng |
| Circuit breaker mở mãi | Không có half-open probes hoặc predicate sai | Probe có giới hạn, loại validation/403 khỏi failure |
| Trả lời chậm vì retry quá nhiều | Thử lại liên tục trong deadline | Bounded retries, jitter, bulkhead |
| Cache lấy dữ liệu user khác | Cache key/filter không gồm owner/tenant | Xác minh quyền và scope trước retrieval |
| Chuyển sang RAM làm history rẽ nhánh | Mỗi instance giữ trạng thái khác nhau | Stateless có thông báo hoặc durable design |
| Outbox replay tạo duplicate vector | `add` bị hiểu nhầm là idempotent | Stable IDs + upsert hỗ trợ hoặc reconcile |
| DELETE rồi dữ liệu vector xuất hiện lại | Retry job cũ sau delete | Tombstone/revision check trước upsert |
| Log chỉ có HTTP 200 nhưng user bảo bị lỗi | Stream error sau khi gửi headers | Attempt status + error event |
| Lỗi quyền bị retry như outage | Catch quá rộng | Chặn/ghi nhận security error riêng |
| p95 bình thường nhưng người dùng chờ rất lâu | Chỉ đo completed requests, không đo pending/active | Theo dõi in-flight/queue và p99 |
| Báo healthy khi chỉ đọc được | Health probe không bao gồm write/index | Kiểm tra từng operation theo chính sách |

## 20. Bài tập thực hành

### Bài A — Ma trận quyết định

Chọn bốn tình huống: (1) user hỏi kiến thức Java độc lập, (2) user nhắc lại lời hứa trước đó, (3) user hỏi quy định nội bộ phải có trích dẫn, (4) user yêu cầu tiếp tục cuộc hội thoại đang xóa.

Đối với mỗi tình huống, chọn `FAIL_CLOSED`, `DEGRADE` hoặc `DEFERRED_WRITE` khi repository hoặc Vector Store lỗi. Giải thích dựa trên quyền truy cập, dữ liệu bắt buộc và tính chính xác.

**Tiêu chí đạt:** không biến dữ liệu unavailable thành empty; không dùng stateless cho câu trả lời đòi hỏi history bắt buộc.

### Bài B — ChatClient stateless fallback

Tạo hai ChatClient theo mục 10. Giả lập repository read outage. Với tác vụ được phép stateless, gọi client không memory và hiển thị thông báo “không dùng/không lưu lịch sử”. Với tác vụ cần history, trả 503. Sau khi backend phục hồi, xác nhận lượt stateless không tự xuất hiện trong ChatMemory.

**Tiêu chí đạt:** không có đường gọi chung làm Advisor đọc/ghi repository khi đang degrade.

### Bài C — Ghi thành công nhưng ACK bị mất

Fake repository ghi message vào RAM rồi ném một exception mô phỏng timeout. Ghi lại attempt ID, đối chiếu nội dung và xác nhận hệ thống **không gọi lại ChatModel**. So sánh với một fake repository thất bại trước khi ghi.

**Tiêu chí đạt:** phân biệt `COMMITTED`, `FAILED` và `UNKNOWN_COMMIT`; không báo sai rằng chưa lưu.

### Bài D — RAG bắt buộc hoặc tùy chọn

Tạo một gateway retrieval trả `FOUND`, `EMPTY`, `UNAVAILABLE`. Dùng tài liệu được phân quyền và một câu hỏi cần citation. Với required evidence, không sinh kết luận nếu backend lỗi hoặc không có tài liệu; với optional evidence, có thể trả kiến thức chung nhưng nêu rõ chưa kiểm chứng từ tài liệu.

**Tiêu chí đạt:** không bịa source ID, không nới rộng filter tenant và không gọi lại RAG Advisor khi đã lấy evidence bằng tay.

### Bài E — Circuit breaker và tải lớn

Giả lập 50 request đồng thời, Vector Store trả timeout trong 10 giây. Dùng breaker theo `vectorQuery`, giới hạn bulkhead, 1–2 retry có backoff. Đo in-flight, thời lượng và request fail-fast.

**Tiêu chí đạt:** ứng dụng không cạn thread/connection; sau khi backend phục hồi, half-open probe và việc mở lại traffic diễn ra có kiểm soát.

### Bài F — Outbox semantic memory

Ghi transcript/event đã được sanitize và một outbox job trong cùng transaction thử nghiệm. Cho Vector Store down, rồi phục hồi và replay. Thử replay trùng, phiên bản tài liệu cũ và DELETE conversation giữa lúc job còn pending.

**Tiêu chí đạt:** chỉ index sự kiện hợp lệ một lần theo backend đã chọn; không hồi sinh dữ liệu đã xóa.

### Bài G — Dashboard và cảnh báo

Thiết kế dashboard gồm latency của ChatClient, repository read/write failures, vector query/write failures, số request degraded/rejected, unknown commits, circuit state và độ tuổi outbox. Tạo một cảnh báo dựa trên error ratio có cửa sổ thời gian và min requests.

**Tiêu chí đạt:** từ dashboard có thể biết **backend nào** đang gặp lỗi và người dùng nhận câu trả lời ở chế độ nào; không log PII/conversation ID raw.

### Câu hỏi tự kiểm tra

1. Khi `findByConversationId` timeout, tại sao không trả list rỗng?
2. Khác nhau giữa fail closed và degraded stateless là gì?
3. Tại sao Memory Advisor hiện hữu không tự chuyển sang stateless chỉ bằng việc bỏ `conversationId`?
4. Lỗi saveAll sau khi model sinh xong có được retry toàn bộ ChatClient không?
5. Làm sao phân biệt commit thất bại với commit thành công nhưng mất ACK?
6. Kết quả similarity search rỗng khác Vector Store down như thế nào?
7. Khi nào RAG evidence là điều kiện bắt buộc phải có?
8. `VectorStoreChatMemoryAdvisor` khác `QuestionAnswerAdvisor` ở trách nhiệm ghi dữ liệu ra sao?
9. Vì sao cần kiểm tra `EmbeddingModel` khi vector query lỗi?
10. Circuit breaker có thay thế phân quyền và policy không?
11. Timeout Reactor có bảo đảm JDBC blocking call đã dừng không?
12. Vì sao không retry tool tạo giao dịch khi chưa có idempotency key?
13. `VectorStore.upsert` có chắc được mọi backend hỗ trợ không?
14. Outbox cần được commit như thế nào để có thể ghi bù?
15. Vì sao cache history quá hạn có thể nguy hiểm hơn không trả lời?
16. Khi SSE đã phát một phần câu trả lời, ứng dụng phải báo commit failure ra sao?
17. Vì sao health probe đọc thành công chưa đủ xác nhận đường ghi?
18. Những metric nào chỉ ra degrade kéo dài và pending index backlog?

## 21. Tổng kết

**Chọn hành vi khi repository hoặc kho vector không sẵn sàng** là quyết định về **đúng dữ liệu, quyền truy cập và độ tin cậy**, không chỉ là tối ưu hiệu năng.

- **Fail closed** khi cần history, evidence, authorization hoặc commit bền vững mà hệ thống không thể chứng minh điều kiện đã đạt.
- **Degrade có thông báo** chỉ với tác vụ thật sự độc lập và đường ChatClient không sử dụng nguồn phụ thuộc bị lỗi; không được giả rằng model biết lịch sử hoặc đã kiểm chứng RAG.
- **Deferred write** dùng khi nguồn sự thật và outbox đã commit, có idempotency/revision/DELETE handling và quy trình reconcile trước khi đồng bộ Vector Store.
- **Retry, circuit breaker, timeout và bulkhead** phải đặt theo operation; không được retry vô điều kiện toàn bộ lời gọi LLM/tool/memory.
- **Metrics và recovery** phải phân biệt đọc/ghi, empty/unavailable, backend/embedding, unknown commit, degraded mode, lag và quyền riêng tư.

Trong **SPRING_AI_MEMORY_ADVISORS**, `MessageChatMemoryAdvisor` và `VectorStoreChatMemoryAdvisor` hỗ trợ tích hợp bộ nhớ nhưng **không tự quyết định hợp đồng failover của ứng dụng**. Với Spring AI 2.1+, Session Memory đem đến event log và version-aware appends, nhưng vẫn cần chính sách khi backend không thể đọc/ghi.

Nguyên tắc cuối cùng: **thà nói rõ “chưa thể truy cập hoặc lưu dữ liệu” hơn là trả một câu nghe hợp lý nhưng dựa trên lịch sử giả, nguồn không kiểm chứng hoặc lời hứa persistence không có thật**.

### Tài liệu tham khảo

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): ChatMemoryRepository, MessageChatMemoryAdvisor, VectorStoreChatMemoryAdvisor và hướng Session Memory.
- [Spring AI Reference — RAG](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): QuestionAnswerAdvisor, RetrievalAugmentationAdvisor, tìm kiếm và empty evidence.
- [Spring AI Reference — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): VectorStore, embedding, metadata filter và khả năng upsert theo backend.
- [Spring AI Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): append-only log và active context view.
- [Spring AI API — SessionRepository](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/SessionRepository.html): appendEvents với expectedVersion và event IDs.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): ChatClient, ChatModel, Vector Store và metrics Micrometer.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): gọi `call()`, `stream()`, Advisor context và Conversation ID.
- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool loop và tác động của Memory Advisor.
- [Resilience4j User Guide](https://resilience4j.readme.io/docs): circuit breaker, retry, bulkhead, time limiter và cấu hình retry.
- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): timeout, error/cancel, streaming lifecycle.




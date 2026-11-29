# Điều kiện áp dụng bộ nhớ đệm và rủi ro lộ dữ liệu

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Xác định lớp dữ liệu nào trong ứng dụng Spring AI có thể hưởng lợi từ cache.
- Phân biệt cache embedding, kết quả retrieval và nội dung model sinh ra.
- Thiết kế cache key phản ánh model, prompt, options, tenant, conversation và quyền truy cập.
- Nhận diện nguy cơ lộ dữ liệu khi cache dùng chung giữa người dùng hoặc tenant.
- Lập chính sách TTL, invalidation, retention và giới hạn kích thước cache.
- Tránh cache kết quả có side effect, dữ liệu nhạy cảm hoặc output streaming chưa hoàn tất.
- Xử lý cache stampede, cache poisoning và kết quả lỗi thời.
- Tích hợp Spring Cache và kiểm thử cách ly dữ liệu trong môi trường nhiều người dùng.

## Vì sao ứng dụng Spring AI cần cân nhắc cache?

Một request AI có thể thực hiện nhiều bước tốn thời gian hoặc chi phí: tạo embedding, truy vấn vector store, gọi chat model, chuyển đổi structured output và xử lý kết quả. Nếu cùng một dữ liệu đầu vào được dùng lại nhiều lần, cache có thể giảm latency, giảm số lần gọi provider và giảm chi phí.

Tuy nhiên, kết quả AI thường phụ thuộc vào ngữ cảnh và quyền truy cập. Hai người cùng gửi một câu hỏi có thể có lịch sử hội thoại, tài liệu, tenant hoặc quyền khác nhau. Nếu cache chỉ dùng câu hỏi làm key, ứng dụng có thể trả cho người dùng B câu trả lời được tạo từ dữ liệu riêng của người dùng A.

Cache vì vậy vừa là tối ưu hiệu năng, vừa là một ranh giới dữ liệu cần thiết kế như database, vector store hoặc object storage. Không bật cache chỉ vì một endpoint được gọi nhiều lần. Trước hết cần xác định dữ liệu có thể tái sử dụng, thời hạn hợp lệ và phạm vi người được phép nhận kết quả.

## Các lớp có thể cache trong pipeline AI

Một ứng dụng Spring AI có thể cache ở nhiều tầng. Mỗi tầng có đặc tính và rủi ro riêng:

| Lớp | Dữ liệu có thể cache | Lợi ích | Điều kiện chính |
|---|---|---|---|
| Embedding | Vector của một đoạn text. | Tránh gọi embedding model lặp lại. | Cùng model/version, dimensions và preprocessing. |
| Retrieval | Danh sách document ID hoặc chunk được tìm thấy. | Giảm truy vấn vector store. | Query, index version, tenant và ACL phải tương thích. |
| Model response | Nội dung hoàn chỉnh từ chat model. | Giảm latency và chi phí generation. | Prompt, history, model, options và quyền dữ liệu phải tương đương. |
| Deterministic transformation | Parse, normalize hoặc tính toán thuần. | Tránh lặp công việc CPU. | Hàm thực sự xác định và không phụ thuộc trạng thái ngoài key. |
| Metadata/config | Model profile, prompt template version hoặc schema. | Giảm truy cập cấu hình lặp lại. | Có invalidation khi cấu hình thay đổi. |

Không phải cache nào cũng cần chứa nội dung câu trả lời. Ví dụ, cache retrieval có thể chỉ giữ document ID rồi tải nội dung qua repository có authorization. Cách này giúp kiểm tra quyền hiện tại trước khi đưa tài liệu vào prompt.

## Cache khác ChatMemory như thế nào?

`ChatMemory` giữ lịch sử message để model tiếp tục một cuộc hội thoại. Cache lưu kết quả tính toán để tái sử dụng khi đầu vào và phạm vi dữ liệu tương ứng.

Hai khái niệm này không thay thế nhau:

- Memory là một phần của ngữ cảnh hội thoại; mỗi lượt mới có thể làm lịch sử thay đổi.
- Cache là bản sao có thời hạn của kết quả; cần key và invalidation để xác định khi nào còn hợp lệ.
- Xóa cache không nhất thiết xóa lịch sử hội thoại.
- Xóa conversation cần xử lý memory và cả cache được tạo từ conversation đó.

Không cache câu trả lời chỉ theo `conversationId`. Cùng một conversation có nội dung thay đổi sau mỗi lượt. Nếu muốn tái sử dụng kết quả theo conversation, key cần phản ánh version hoặc hash của lịch sử đã dùng để tạo câu trả lời.

## Điều kiện để một kết quả có thể cache

Trước khi cache một kết quả AI, hãy trả lời các câu hỏi:

1. Cùng một key có luôn đại diện cho cùng một tập dữ liệu đầu vào không?
2. Kết quả có phụ thuộc vào user, tenant, conversation hoặc quyền truy cập không?
3. Kết quả có thay đổi khi model, prompt, schema hoặc options thay đổi không?
4. Dữ liệu nguồn có thể được cập nhật hoặc thu hồi quyền trong thời gian cache còn sống không?
5. Nội dung có nhạy cảm đến mức không được phép lưu trong cache không?
6. Nếu trả lại kết quả cũ, nghiệp vụ có chấp nhận không?
7. Có cách invalidation khi dữ liệu hoặc quyền thay đổi không?

Một kết quả chỉ nên được cache khi ứng dụng xác định được tính hợp lệ trong suốt TTL hoặc có cơ chế invalidation đủ tin cậy. Nếu không xác định được, hãy bỏ cache hoặc dùng TTL rất ngắn kèm kiểm tra quyền mỗi lần đọc.

## Cache key phải phản ánh toàn bộ đầu vào có ý nghĩa

Cache key là phần quan trọng nhất của cache correctness. Nếu thiếu một yếu tố ảnh hưởng đến kết quả, cache có thể trả sai nội dung dù không có lỗi kỹ thuật.

Với câu trả lời chat, các thành phần có thể ảnh hưởng gồm:

- Provider và model ID/revision.
- Phiên bản system prompt và prompt template.
- Nội dung user prompt sau chuẩn hóa.
- Lịch sử hội thoại hoặc conversation version.
- Model options như temperature, top-p, max output tokens và response format.
- Tool definitions và phiên bản logic tool nếu model có thể gọi tool.
- Locale, timezone hoặc định dạng đầu ra.
- Tenant, user/role scope và ACL version nếu nội dung phụ thuộc quyền.
- Tập tài liệu retrieval hoặc index version nếu dùng RAG.

Ví dụ, hai request có cùng câu hỏi “Tóm tắt hợp đồng” nhưng khác tài liệu được phép truy cập không thể dùng chung cache response. Tương tự, thay prompt version hoặc JSON schema có thể làm kết quả cũ không còn đáp ứng hợp đồng hiện tại.

### Tạo key ở server

Không nhận cache key tùy ý từ client. Server nên tạo key từ dữ liệu đã xác thực và các tham số đã chuẩn hóa:

```java
public record AnswerCacheContext(
    String tenantId,
    String userScope,
    String conversationVersion,
    String modelProfile,
    String promptVersion,
    String indexVersion,
    String aclVersion
) {}
```

```java
public String createAnswerKey(
    AnswerCacheContext context,
    String normalizedQuestion,
    String optionsFingerprint
) {
    String material = String.join("|",
        context.tenantId(),
        context.userScope(),
        context.conversationVersion(),
        context.modelProfile(),
        context.promptVersion(),
        context.indexVersion(),
        context.aclVersion(),
        optionsFingerprint,
        normalizedQuestion
    );
    return sha256(material);
}
```

`userScope` có thể là user ID, role group hoặc một phạm vi quyền được định nghĩa rõ. Chọn phạm vi hẹp nhất cần thiết. Hàm `sha256(...)` là tiện ích do ứng dụng định nghĩa; dùng hash giúp key ngắn và tránh đưa nguyên prompt nhạy cảm vào tên key hoặc dashboard cache.

Không đưa secret hoặc API key vào cache key. Nếu cache key chứa thông tin cá nhân hoặc prompt, cần coi key là dữ liệu nhạy cảm dù đã được hash; hash không làm dữ liệu gốc biến mất khỏi các log ở nơi khác.

## Cache embedding

Embedding là ứng viên cache phổ biến vì cùng một đoạn text được index hoặc embed lại nhiều lần có thể tạo ra cùng vector khi dùng cùng model và cấu hình.

Key của embedding nên bao gồm:

- Provider và embedding model/version.
- Dimensions hoặc cấu hình vector.
- Text sau preprocessing/normalization.
- Phiên bản pipeline tách đoạn hoặc chuẩn hóa nếu ảnh hưởng nội dung.
- Locale hoặc metadata đầu vào nếu embedding implementation dùng chúng.

Ví dụ, cùng câu “Spring AI hỗ trợ ChatClient” nhưng một pipeline thêm heading vào trước đoạn text còn pipeline khác không thêm heading có thể tạo vector khác nhau. Vì vậy, key phải đại diện đúng nội dung được embed chứ không chỉ đoạn text hiển thị.

Embedding cũng có thể tiết lộ chủ đề hoặc ngữ nghĩa của dữ liệu nguồn. Không mặc định vector là dữ liệu vô hại. Áp dụng cùng tenant scope, encryption, access control và retention phù hợp với tài liệu gốc.

## Cache kết quả retrieval

Một truy vấn vector store có thể được cache để tránh tìm kiếm lặp. Tuy nhiên, kết quả retrieval phụ thuộc vào:

- Query text và embedding model.
- Top-k, similarity threshold và metric.
- Metadata filter.
- Tenant/owner/ACL.
- Index version và trạng thái cập nhật tài liệu.
- Cấu hình reranker hoặc hybrid search nếu có.

Nếu cache chỉ lưu document IDs, khi cache hit hãy tải lại document qua repository có kiểm tra quyền. Điều này giúp phát hiện tài liệu đã bị xóa hoặc người dùng đã mất quyền.

Không cache một danh sách `Document` đầy đủ rồi trả trực tiếp sau nhiều giờ nếu ACL có thể thay đổi. Nếu cần cache nội dung, key phải phản ánh ACL version và hệ thống vẫn cần reauthorize trước khi sử dụng.

## Cache câu trả lời của ChatClient

Cache câu trả lời model có thể tiết kiệm chi phí rõ rệt, nhưng chỉ phù hợp khi nghiệp vụ chấp nhận tái sử dụng output cũ.

Một số use case phù hợp:

- FAQ công khai có câu trả lời đã được phê duyệt.
- Giải thích thuật ngữ hoặc nội dung không phụ thuộc user.
- Tóm tắt tài liệu bất biến trong một phiên bản cụ thể.
- Kết quả phân loại có đầu vào và model profile được cố định, nếu cache semantics được chấp nhận.

Một số use case thường không phù hợp:

- Trợ lý có lịch sử hội thoại thay đổi liên tục.
- Tư vấn phụ thuộc dữ liệu cá nhân hoặc quyền truy cập.
- Giá, tồn kho, trạng thái đơn hoặc dữ liệu thay đổi thường xuyên.
- Nội dung phụ thuộc thời điểm hiện tại, timezone hoặc dữ liệu bên ngoài.
- Model có tool call tạo side effect.
- Nội dung mà sản phẩm kỳ vọng mỗi lần sinh phải là một generation mới.

Temperature thấp không bảo đảm kết quả hoàn toàn xác định. Provider, model revision, backend, seed và trạng thái hệ thống có thể ảnh hưởng output. Cache response là quyết định sản phẩm về việc tái sử dụng kết quả, không phải cách biến model thành hàm thuần.

## Ví dụ cache service bằng Spring Cache

Spring cung cấp abstraction cache qua `CacheManager` và `Cache`. Có thể đặt cache quanh service method để kiểm soát chính xác key và điều kiện:

```java
@Service
public class CachedAnswerService {

    private final CacheManager cacheManager;
    private final AnswerCacheKeyFactory keyFactory;
    private final ChatClient chatClient;
    private final ConversationRepository conversations;

    public CachedAnswerService(
        CacheManager cacheManager,
        AnswerCacheKeyFactory keyFactory,
        ChatClient chatClient,
        ConversationRepository conversations
    ) {
        this.cacheManager = cacheManager;
        this.keyFactory = keyFactory;
        this.chatClient = chatClient;
        this.conversations = conversations;
    }

    public String answer(
        RequestIdentity identity,
        UUID conversationId,
        String question
    ) {
        Conversation conversation = conversations
            .findOwned(identity.tenantId(), identity.userId(), conversationId)
            .orElseThrow(ConversationNotFoundException::new);

        AnswerCacheContext context = buildContext(identity, conversation);
        String key = keyFactory.create(context, question);

        Cache cache = Objects.requireNonNull(
            cacheManager.getCache("aiAnswers")
        );

        return cache.get(key, () -> generate(question));
    }

    private String generate(String question) {
        return chatClient.prompt()
            .system("Trả lời ngắn gọn và nêu rõ khi thiếu thông tin.")
            .user(question)
            .call()
            .content();
    }
}
```

`RequestIdentity`, `AnswerCacheKeyFactory`, `AnswerCacheContext`, `buildContext(...)` và repository là kiểu/hàm do ứng dụng định nghĩa. Ví dụ đã xác minh owner/tenant trước khi truy cập conversation; trong ứng dụng thật, `generate(...)` cần dùng đúng context, memory và RAG đã được phân quyền. Nếu response phụ thuộc lịch sử, key phải chứa conversation version hoặc hash của history đã dùng.

`Cache.get(key, Callable)` cho phép tính giá trị khi cache miss. Khả năng chỉ cho một lần tính đồng thời cùng key phụ thuộc semantics của cache implementation; hãy kiểm tra provider đang dùng. Nếu nhiều instance ứng dụng dùng cache phân tán, cần xem xét stampede ở cấp cluster chứ không chỉ trong một JVM.

## Dùng `@Cacheable` khi phù hợp

Với service đơn giản, có thể dùng annotation:

```java
@Cacheable(
    cacheNames = "publicFaqAnswers",
    key = "#cacheKey",
    unless = "#result == null"
)
public String answerPublicFaq(String cacheKey, String question) {
    return chatClient.prompt()
        .user(question)
        .call()
        .content();
}
```

Chỉ truyền `cacheKey` được tạo ở server sau khi chuẩn hóa và xác định phạm vi dữ liệu. Không để client tự gửi key rồi gọi method này. Với method có quyền truy cập hoặc ngữ cảnh phức tạp, explicit cache access trong service thường giúp việc kiểm tra authorization và key rõ ràng hơn.

Spring Cache hoạt động qua proxy trong nhiều cấu hình. Self-invocation trong cùng bean có thể bỏ qua proxy và không kích hoạt annotation như mong đợi. Cần kiểm tra cách method được gọi, cache manager và provider. Không dùng annotation làm lý do bỏ qua authorization; kiểm tra quyền phải xảy ra cả khi cache hit.

## Cấu hình cache có giới hạn

Cache cần giới hạn kích thước và thời gian lưu. Ví dụ với Caffeine:

```java
@Configuration
@EnableCaching
public class AiCacheConfiguration {

    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
            "aiAnswers",
            "ragResults",
            "embeddings"
        );

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(10))
            .recordStats());

        return manager;
    }
}
```

Đây là cấu hình minh họa; cần có dependency Caffeine và Spring Cache phù hợp. Cấu hình trên áp dụng cùng chính sách cho các cache được khai báo trong manager. Production có thể cần cache manager hoặc cấu hình riêng cho từng loại dữ liệu, vì embedding, retrieval và answer có thời hạn hợp lệ khác nhau.

`maximumSize` giới hạn số entry chứ không nhất thiết giới hạn chính xác tổng byte. Với output lớn, cần cân nhắc `maximumWeight` và `weigher`, hoặc dùng cache phân tán có quota dung lượng. Không để một câu trả lời AI dài chiếm heap không kiểm soát.

## TTL và invalidation

TTL xác định thời gian một entry được xem là hợp lệ tối đa. TTL ngắn giảm nguy cơ dữ liệu lỗi thời nhưng làm tăng cache miss. TTL dài tăng hit rate nhưng làm tăng khoảng thời gian có thể trả nội dung cũ.

TTL nên dựa vào tốc độ thay đổi dữ liệu:

| Dữ liệu | Chính sách tham khảo |
|---|---|
| FAQ công khai ít thay đổi | TTL dài hơn, có invalidation khi nội dung được duyệt lại. |
| Kết quả retrieval từ index thay đổi thường xuyên | TTL ngắn hoặc key có index version. |
| Trạng thái đơn hàng/tồn kho | Thường đọc nguồn có thẩm quyền hoặc TTL rất ngắn. |
| Nội dung hội thoại cá nhân | Chỉ cache khi có conversation version và phạm vi quyền rõ. |
| Embedding của tài liệu bất biến | Có thể giữ lâu nếu model/pipeline version không đổi và retention cho phép. |
| Output có dữ liệu cá nhân | Không cache nếu chính sách không cho phép; nếu cho phép, cần scope, mã hóa và TTL chặt. |

TTL không thay thế invalidation. Khi tài liệu bị sửa, xóa hoặc quyền truy cập thay đổi, cache có thể cần xóa ngay thay vì đợi hết hạn.

### Những sự kiện cần invalidation

- Tài liệu nguồn được cập nhật hoặc xóa.
- Tenant hoặc owner thay đổi quyền truy cập.
- ACL hoặc classification thay đổi.
- Conversation có message mới hoặc bị xóa.
- Prompt template, system instruction hoặc output schema thay đổi.
- Model/provider profile hoặc options thay đổi.
- Vector index được re-embed hoặc thay version.
- Kết quả bị người dùng yêu cầu xóa theo chính sách retention.

Với hệ thống phân tán, có thể phát event invalidation qua outbox/broker để các instance xóa cache liên quan. Event cần mang ID/version cần thiết, không chứa prompt hoặc nội dung nhạy cảm nếu không cần.

## Rủi ro lộ dữ liệu giữa user và tenant

Một lỗi điển hình là dùng cache key như:

```java
String key = sha256(question);
```

Nếu câu hỏi giống nhau nhưng quyền khác nhau, kết quả có thể bị dùng chung. Ví dụ user A hỏi về hợp đồng của mình; user B gửi cùng câu hỏi nhưng không có quyền xem hợp đồng đó. Cache hit có thể trả lại nội dung của A.

Các lớp bảo vệ cần có:

1. Tạo user/tenant scope từ security context đã xác thực.
2. Xác minh quyền trên conversation, document hoặc job trước khi truy cập cache.
3. Đưa scope và version quyền vào key khi kết quả phụ thuộc dữ liệu riêng.
4. Reauthorize document/result trên cache hit nếu quyền có thể thay đổi trong TTL.
5. Invalidate khi ACL thay đổi hoặc nguồn bị xóa.
6. Không dùng cache dùng chung cho dữ liệu riêng tư nếu chưa có cách phân vùng và kiểm soát truy cập.

Không dùng UUID khó đoán làm thay thế authorization. Cache hit không được bỏ qua bước kiểm tra owner/tenant.

## Rủi ro từ cache poisoning

Cache poisoning xảy ra khi dữ liệu sai hoặc không đáng tin được lưu rồi tái sử dụng như kết quả hợp lệ. Trong ứng dụng AI, nguyên nhân có thể gồm:

- Người dùng đưa prompt độc hại để tạo một entry được dùng chung.
- Dữ liệu retrieval chứa prompt injection hoặc nội dung sai.
- Cache key không phân biệt model/prompt version, khiến output cũ được dùng với logic mới.
- Một request không được xác thực ghi vào namespace cache của tenant khác.
- Nội dung tool hoặc dữ liệu ngoài chưa được xác minh được cache như kết quả chuẩn.

Biện pháp:

- Chỉ cache sau khi output vượt qua validation cần thiết.
- Phân vùng cache theo trust boundary và tenant.
- Không để client kiểm soát cache key hoặc namespace.
- Version hóa prompt, schema, model profile và index.
- Không coi nội dung do model sinh là dữ liệu có thẩm quyền nếu chưa xác minh.
- Không cache kết quả của tool có side effect như thể đó là kết quả thuần.

Nếu cache một câu trả lời được duyệt bởi con người, lưu trạng thái phê duyệt và version nguồn; invalidation khi nội dung được thu hồi hoặc sửa.

## Cache stampede và tải đồng thời

Cache stampede xảy ra khi một entry hết hạn hoặc bị xóa, nhiều request cùng cache miss và đồng thời gọi model/provider. Kết quả là latency, chi phí và tải tăng đột ngột.

Các biện pháp có thể dùng:

- Single-flight hoặc synchronized loading theo key.
- Thêm jitter vào TTL để tránh nhiều entry hết hạn cùng lúc.
- Dùng stale-while-revalidate cho dữ liệu công khai khi nghiệp vụ chấp nhận kết quả cũ.
- Đặt rate limit và concurrency limit cho provider.
- Dùng background refresh cho các FAQ hoặc nội dung phổ biến.
- Giới hạn số request chờ cùng một key và timeout cho loader.

Không áp dụng stale-while-revalidate cho dữ liệu quyền truy cập đã bị thu hồi, trạng thái tài chính hoặc nội dung nhạy cảm nếu không có kiểm tra nguồn hiện tại. Dữ liệu stale có thể vi phạm quyền hoặc gây quyết định sai.

## Cache negative result

Có thể cache kết quả không tìm thấy để tránh truy vấn lặp, nhưng negative cache cũng có thể làm dữ liệu mới không xuất hiện ngay.

Ví dụ, query không tìm thấy tài liệu ở thời điểm T1; tài liệu được index ở T2 nhưng cache “không có kết quả” vẫn tồn tại đến T3. Vì vậy:

- Dùng TTL ngắn cho negative result.
- Invalidate khi ingestion thêm hoặc cập nhật document.
- Phân vùng theo tenant và index version.
- Không cache lỗi provider, timeout hoặc rate limit như thể đó là kết quả rỗng.

Phải phân biệt “không có tài liệu phù hợp” với “không thể truy vấn vector store”. Hai trạng thái này có ý nghĩa nghiệp vụ khác nhau.

## Không cache side effect và tool execution

Tool có thể tạo đơn, gửi email, thanh toán hoặc cập nhật dữ liệu. Không dùng cache response để quyết định có thực hiện lại side effect hay không.

Cache có thể trả lại một tool call hoặc kết quả cũ mà không phản ánh trạng thái hệ thống hiện tại. Ví dụ, cache kết quả “đơn hàng đã tạo” không chứng minh giao dịch hiện tại đã hoàn tất hoặc còn hiệu lực.

Với side effect, dùng operation ID, idempotency key, transaction record và kiểm tra trạng thái nghiệp vụ. Cache có thể hỗ trợ đọc một trạng thái đã xác minh với TTL phù hợp, nhưng không thay thế nguồn dữ liệu có thẩm quyền.

## Streaming và cache

Không nên cache `Flux<String>` hoặc từng chunk một cách mặc định. Một stream chỉ hoàn chỉnh khi publisher kết thúc bình thường. Nếu lỗi hoặc bị cancel, buffer có thể chỉ chứa một phần câu trả lời.

Nếu sản phẩm muốn cache kết quả streaming, hãy định nghĩa rõ:

- Chỉ cache nội dung sau khi stream hoàn tất bình thường.
- Không cache phần dở dang do error/cancel.
- Cache key phải chứa toàn bộ context và quyền như với response đầy đủ.
- Giới hạn kích thước nội dung tích lũy.
- Xác định cache hit sẽ trả toàn bộ response hay phát lại theo nhịp giả lập.
- Không dùng replay để lộ dữ liệu cho subscriber khác.

Một lựa chọn đơn giản là không cache streaming chat cá nhân. Nếu cần lưu lịch sử hoặc kết quả cuối, lưu theo conversation/job có quyền truy cập rõ ràng; đó là persistence, không nhất thiết là cache.

## Cache dữ liệu nhạy cảm

Prompt, transcript, tài liệu nội bộ và câu trả lời có thể chứa thông tin cá nhân hoặc bí mật. Trước khi cache, cần xác định:

- Dữ liệu có được phép lưu ở cache provider hoặc cache phân tán không?
- Cache nằm ở đâu, ai có quyền truy cập và có mã hóa hay không?
- Dữ liệu có được ghi xuống disk hoặc backup không?
- TTL và cơ chế xóa có đáp ứng chính sách retention không?
- Có cần cache dữ liệu đã giảm nhạy cảm hoặc chỉ cache ID tham chiếu không?
- Nhà cung cấp cache có lưu/telemetry dữ liệu theo điều khoản nào?

Không log cache value. Không đặt prompt hoặc transcript nguyên văn trong cache key. Với dữ liệu không được phép lưu, bỏ cache hoàn toàn dù lợi ích hiệu năng có hấp dẫn.

## Quan sát cache trong production

Các metric hữu ích:

- Hit rate và miss rate theo cache name.
- Latency của cache lookup và loader.
- Số lần gọi model tránh được ước tính.
- Eviction count và entry count.
- Kích thước bộ nhớ hoặc byte sử dụng nếu provider cung cấp.
- Số lần stampede hoặc loader đồng thời cùng key.
- Tỷ lệ invalidation và tuổi của entry khi bị dùng.
- Số cache hit bị từ chối do authorization hoặc version mismatch.

Không đưa prompt, transcript, document text, email hoặc user ID thô vào metric label. Dùng cache name, provider, model profile và tenant ID đã giả danh hóa khi thực sự cần phân tích theo tenant.

Nếu hit rate cao nhưng chất lượng câu trả lời giảm hoặc người dùng nhận dữ liệu cũ, cần xem lại key, TTL và invalidation. Tối ưu hit rate không phải mục tiêu độc lập; cache phải giữ đúng ngữ nghĩa và quyền truy cập.

## Kiểm thử cache và cách ly dữ liệu

Các tình huống nên kiểm tra:

1. Cùng một request hợp lệ trong cùng scope tạo cache hit.
2. Hai tenant cùng câu hỏi không dùng chung kết quả riêng tư.
3. Hai user trong cùng tenant nhưng ACL khác nhau không nhận cùng dữ liệu ngoài quyền.
4. Conversation có message mới làm thay đổi cache key hoặc invalidation.
5. Prompt/model/options/schema version thay đổi thì cache cũ không được dùng.
6. Index hoặc ACL version thay đổi thì retrieval cache được làm mới.
7. Tài liệu bị xóa hoặc thu hồi quyền không còn được trả từ cache.
8. Cache miss đồng thời không tạo số lượng model call vượt chính sách.
9. Loader lỗi không lưu error hoặc response một phần như kết quả thành công.
10. Streaming bị cancel không cache nội dung dở dang.
11. Tool có side effect không được thực thi dựa trên cache hit.
12. TTL/eviction và retention hoạt động như cấu hình.
13. Cache backend unavailable được xử lý theo chính sách: bypass hoặc fail closed tùy dữ liệu.

Với cache dữ liệu công khai, có thể kiểm tra behavior hit/miss bằng unit test. Với dữ liệu nhiều tenant, cần integration test có principal khác nhau và xác minh cả cache lẫn authorization.

## Xử lý khi cache backend không khả dụng

Không phải mọi cache failure đều nên làm request thất bại. Với cache chỉ là tối ưu, có thể bypass cache và gọi nguồn chính nếu còn ngân sách tải. Tuy nhiên, phải có giới hạn concurrency và rate limit để cache outage không làm provider quá tải.

Với dữ liệu nhạy cảm, nếu cache backend không thể bảo đảm phân vùng hoặc encryption theo chính sách, có thể cần fail closed thay vì fallback sang một cache không an toàn. Quyết định phụ thuộc loại dữ liệu và vai trò của cache.

Cache không phải nguồn dữ liệu có thẩm quyền. Nếu cache bị lỗi, ứng dụng cần quay về database, vector store hoặc provider theo một chính sách tải được kiểm soát. Không tự động dùng một cache namespace rộng hơn để thay thế.

## Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| User nhận câu trả lời của người khác | Key chỉ dựa vào question hoặc prompt. | Thêm tenant/user/ACL/conversation scope và kiểm tra quyền khi hit. |
| Kết quả cũ sau khi tài liệu bị sửa | Thiếu invalidation hoặc index version. | Phát event invalidation và version hóa index. |
| Output không đúng schema hiện tại | Key thiếu prompt/schema version. | Đưa prompt và schema version vào key. |
| Chi phí tăng mạnh khi cache hết hạn | Cache stampede. | Single-flight, jitter, refresh và concurrency limit. |
| Cache chứa lỗi provider | Loader cache mọi exception hoặc trả chuỗi lỗi như kết quả. | Chỉ cache thành công đã validate; không cache timeout/rate limit. |
| Dữ liệu nhạy cảm còn tồn tại quá lâu | TTL/retention không phù hợp hoặc cache không có delete. | Đánh giá cache backend, TTL, invalidation và deletion policy. |
| RAG trả tài liệu đã thu hồi quyền | Cache retrieval chứa document cũ và không reauthorize. | Recheck ACL trên cache hit và invalidation khi quyền đổi. |
| Tool thực hiện hành động lặp | Cache bị dùng thay cho idempotency. | Dùng operation record và idempotency key. |

## Checklist trước khi bật cache

- [ ] Xác định lớp dữ liệu được cache và lý do tái sử dụng.
- [ ] Xác định kết quả có phụ thuộc user, tenant, conversation hoặc ACL không.
- [ ] Cache key do server tạo và bao gồm mọi yếu tố ảnh hưởng kết quả.
- [ ] Key có model, prompt, options, schema và index version phù hợp.
- [ ] Kiểm tra quyền trước khi đọc cache và reauthorize dữ liệu khi cần.
- [ ] Định nghĩa TTL, invalidation, retention và xóa dữ liệu.
- [ ] Đặt giới hạn số entry/weight và dung lượng cache.
- [ ] Có chính sách cho cache stampede và cache backend unavailable.
- [ ] Không cache side effect, tool execution hoặc stream chưa hoàn tất.
- [ ] Không log prompt, transcript hoặc cache value nhạy cảm.
- [ ] Có test cross-user/tenant, ACL revocation và stale data.

## Ghi nhớ

- Cache có thể giảm chi phí embedding, retrieval và model generation, nhưng chỉ nên dùng khi kết quả còn hợp lệ trong phạm vi quyền đã xác định.
- Cache key phải phản ánh model, prompt, options, schema, conversation, tenant, ACL và index version khi chúng ảnh hưởng kết quả.
- `ChatMemory` là lịch sử hội thoại; cache là bản sao có thời hạn. Không dùng một conversation ID làm cache key duy nhất.
- Cache hit không được bỏ qua authorization. Reauthorize tài liệu/kết quả khi quyền có thể thay đổi.
- TTL không thay thế invalidation khi tài liệu, prompt, model hoặc quyền thay đổi.
- Không cache lỗi, output streaming dở dang hoặc tool có side effect như kết quả thuần.
- Giới hạn cache, chống stampede, bảo vệ dữ liệu nhạy cảm và kiểm thử truy cập chéo user/tenant.

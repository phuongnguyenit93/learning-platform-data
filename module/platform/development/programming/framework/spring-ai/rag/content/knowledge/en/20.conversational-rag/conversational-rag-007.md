# Thay đổi chủ đề và xử lý ngữ cảnh cũ không còn phù hợp

Trong RAG hội thoại, người dùng thường chuyển từ một chủ đề sang chủ đề khác ngay trong cùng cuộc trò chuyện. Họ có thể đang hỏi về cách chia chunk trong Spring AI rồi chuyển sang quy trình thu hồi quyền của nhân viên nghỉ việc. Nếu hệ thống tiếp tục dùng lịch sử của chủ đề trước để viết lại query hoặc đưa toàn bộ lịch sử vào prompt, câu hỏi mới có thể bị diễn giải sai, retrieval tìm nhầm tài liệu và câu trả lời mang theo giả định không còn phù hợp.

Một hệ thống conversational RAG tốt cần nhận diện khi nào lượt hỏi mới tiếp nối chủ đề đang hoạt động, khi nào mở một chủ đề mới, khi nào người dùng quay lại chủ đề cũ và khi nào cần hỏi lại để làm rõ. Sau đó, ứng dụng chọn đúng phần lịch sử, trạng thái tác vụ và bằng chứng cần dùng cho lượt hiện tại. Lịch sử hội thoại vẫn có thể được lưu để tra cứu hoặc kiểm toán; phần được đưa vào prompt và query retrieval phải phù hợp với mục tiêu hiện tại.

## 1. Vì sao ngữ cảnh cũ gây lỗi khi đổi chủ đề?

LLM không tự duy trì trạng thái hội thoại giữa các lần gọi. Ứng dụng phải cung cấp message history, memory, summary hoặc dữ liệu liên quan trong mỗi request. Nếu đưa quá nhiều lịch sử vào prompt, mô hình có thể coi những chi tiết cũ là điều kiện của câu hỏi mới.

Ví dụ, cuộc trò chuyện trước đang nói về Spring AI và Redis:

```text
Người dùng: Tôi đang dùng RedisVectorStore. Nên đặt topK bao nhiêu?
Trợ lý: Có thể bắt đầu với topK = 5 rồi đánh giá Recall@k.
Người dùng: Còn overlap nên để bao nhiêu?
Trợ lý: Với chunk khoảng 500 token, hãy thử overlap 50–75 token.
```

Lượt tiếp theo:

```text
Người dùng: Chuyển chủ đề nhé. Quy trình thu hồi quyền khi nhân viên nghỉ việc thế nào?
```

Nếu query transformer vẫn ghép câu hỏi mới với lịch sử Redis, truy vấn có thể trở thành một câu hỏi hỗn hợp về “overlap” và “thu hồi quyền”. Nếu prompt generation nhận nguyên lịch sử, LLM còn có thể nhắc lại topK, chunk hoặc Redis dù chúng không liên quan.

Các dạng lỗi thường gặp:

- **Topic bleed:** thuật ngữ, thực thể hoặc ràng buộc của chủ đề trước xuất hiện trong câu trả lời về chủ đề mới.
- **Query contamination:** query rewrite dùng đại từ hoặc entity từ lịch sử cũ dù lượt hiện tại đã mở chủ đề khác.
- **Stale constraint:** điều kiện cũ như phiên bản, môi trường, ngày hiệu lực hoặc đối tượng áp dụng tiếp tục được dùng sau khi người dùng thay đổi yêu cầu.
- **Evidence reuse:** citations hoặc tài liệu truy xuất ở lượt trước được dùng lại như bằng chứng cho câu hỏi mới.
- **Memory overload:** quá nhiều message và summary làm tăng token, độ trễ và khả năng mô hình chú ý nhầm thông tin.
- **False reset:** hệ thống nhận nhầm câu hỏi tiếp nối thành chủ đề mới, khiến các đại từ như “nó”, “trường hợp thứ hai” hoặc “còn thời hạn?” mất tham chiếu.

## 2. Phân biệt lịch sử hội thoại, trạng thái chủ đề và bằng chứng RAG

Không nên coi mọi dữ liệu đã xuất hiện trong cuộc trò chuyện là một loại context duy nhất. Một ứng dụng có thể quản lý các lớp sau:

| Lớp ngữ cảnh | Nội dung | Vòng đời và cách dùng |
|---|---|---|
| Chỉ dẫn hệ thống và chính sách | Vai trò trợ lý, quy tắc bảo mật, định dạng đầu ra | Áp dụng theo cấu hình của ứng dụng; không bị xóa khi đổi chủ đề |
| Lịch sử hội thoại | Toàn bộ lượt hỏi, trả lời và tương tác công cụ | Lưu theo chính sách lưu trữ; không nhất thiết đưa toàn bộ vào prompt |
| Trạng thái chủ đề đang hoạt động | Chủ đề, mục tiêu, thực thể, ràng buộc và việc còn dang dở | Chỉ áp dụng trong phạm vi chủ đề tương ứng |
| Ngữ cảnh lượt hiện tại | Câu hỏi mới, các lượt liên quan trực tiếp và dữ liệu cần làm rõ | Được chọn lại cho từng request |
| Bằng chứng retrieval | `Document`, chunk, source version và citations | Gắn với lần truy xuất hiện tại; cần truy xuất lại khi câu hỏi hoặc nguồn thay đổi |
| Phạm vi bảo mật | Tenant, người dùng, role, access scope và policy | Luôn do server xác định; không bị thay đổi bởi bộ phân loại chủ đề hoặc LLM |

Ví dụ: người dùng có thể giữ nguyên ngôn ngữ phản hồi tiếng Việt khi chuyển chủ đề, nhưng ràng buộc “đang dùng Redis” chỉ thuộc chủ đề triển khai vector store. Metadata `tenantId` và quyền truy cập là phạm vi bảo mật, phải tiếp tục được áp dụng dù chủ đề thay đổi.

Tách riêng các lớp này giúp hệ thống chỉ loại bỏ ngữ cảnh đã lỗi thời, đồng thời giữ lại những cấu hình và chính sách vẫn có hiệu lực.

## 3. Các kiểu chuyển động của hội thoại

Trước khi chọn lịch sử, hãy phân loại quan hệ giữa lượt hỏi mới và chủ đề trước đó.

| Quan hệ | Dấu hiệu | Cách xử lý |
|---|---|---|
| `CONTINUATION` — tiếp nối | Đại từ hoặc câu hỏi phụ thuộc vào entity/đáp án vừa nêu; cùng mục tiêu | Giữ các lượt liên quan và viết lại query thành câu độc lập |
| `NEW_TOPIC` — chủ đề mới | Người dùng báo đổi chủ đề hoặc đưa mục tiêu/thực thể độc lập rõ ràng | Tạo topic state mới; không đưa history của topic cũ vào query context |
| `RETURN_TO_TOPIC` — quay lại | Người dùng nói “quay lại phần Redis”, “tiếp tục kế hoạch trước” hoặc chỉ rõ topic cũ | Tải summary/trạng thái của đúng topic được gọi lại; kiểm tra tính còn hiệu lực |
| `AMBIGUOUS` — chưa rõ | Câu hỏi ngắn có thể thuộc nhiều chủ đề hoặc không có tham chiếu xác định | Hỏi lại trước khi retrieval nếu việc chọn sai chủ đề làm thay đổi câu trả lời |
| `MULTI_TOPIC` — nhiều chủ đề | Một lượt hỏi yêu cầu liên kết hai chủ đề hoặc so sánh các phạm vi khác nhau | Tách thành các phần có chủ đích, giữ mapping và hợp nhất bằng chứng |

Ví dụ về `CONTINUATION`:

```text
Người dùng: RedisVectorStore có hỗ trợ metadata filter không?
Trợ lý: Có, adapter hỗ trợ filter theo metadata.
Người dùng: Còn cách lọc theo tenant?
```

“Cách lọc theo tenant” tiếp nối câu hỏi về RedisVectorStore. Query cần được viết thành “Cách áp dụng metadata filter theo tenant khi dùng RedisVectorStore trong Spring AI là gì?”.

Ví dụ về `NEW_TOPIC`:

```text
Người dùng: Chuyển sang chủ đề bảo mật. Cần lưu audit log cho việc thu hồi quyền như thế nào?
```

Đây là mục tiêu mới. Không cần đưa các lượt về Redis vào query hoặc prompt của câu trả lời mới.

Ví dụ về `RETURN_TO_TOPIC`:

```text
Người dùng: Quay lại phần chunking lúc nãy, overlap 50 token có đủ không?
```

Ứng dụng có thể khôi phục topic state về chunking, nhưng nên kiểm tra lại các giả định như kích thước chunk, loại tài liệu và model đang dùng. Không nên lấy nguyên một summary cũ làm sự thật hiện hành nếu người dùng đã cập nhật cấu hình.

## 4. Nhận diện thời điểm đổi chủ đề

Không nên chỉ dùng độ tương đồng embedding giữa câu hỏi mới và các message cũ để quyết định. Hai câu hỏi có thể dùng từ ngữ gần nhau nhưng có mục tiêu khác nhau; ngược lại, một câu hỏi tiếp nối có thể rất ngắn và ít từ trùng với câu trước.

Hãy kết hợp nhiều tín hiệu:

### 4.1. Tín hiệu ngôn ngữ

- Chỉ dẫn rõ: “chuyển chủ đề”, “một câu hỏi khác”, “bây giờ nói về…”, “không liên quan đến phần trước”.
- Tham chiếu tiếp nối: “nó”, “cái đó”, “trường hợp thứ hai”, “còn cách kia thì sao?”.
- Tham chiếu quay lại: “quay lại phần…”, “tiếp tục vấn đề lúc nãy”, “với phương án B đã bàn”.
- Tín hiệu sửa đổi: “bỏ giả định trước”, “thực ra tôi dùng PostgreSQL”, “đổi môi trường sang production”.

### 4.2. Tín hiệu ngữ nghĩa và tác vụ

- Mục tiêu hiện tại có giống mục tiêu của topic đang hoạt động không?
- Entity chính, sản phẩm, tài liệu, người hoặc hệ thống có thay đổi không?
- Câu hỏi mới có thể được hiểu độc lập mà không cần lịch sử không?
- Ràng buộc cũ còn được nhắc lại hoặc có lý do nghiệp vụ để tiếp tục áp dụng không?
- Lượt mới có yêu cầu đầu ra khác hẳn như giải thích, lập kế hoạch, so sánh hoặc xử lý sự cố không?

### 4.3. Tín hiệu thời gian

Khoảng thời gian dài có thể làm giảm độ tin cậy của trạng thái tác vụ, nhưng thời gian trôi qua tự nó không chứng minh người dùng đã đổi chủ đề. Một câu hỏi tiếp nối sau vài ngày vẫn có thể thuộc cùng topic nếu người dùng nêu rõ tham chiếu. Ngược lại, hai câu hỏi gửi liên tiếp có thể là hai chủ đề khác nhau.

### 4.4. Phân loại theo confidence

Có thể dùng luật đơn giản cho các chỉ dẫn rõ ràng, sau đó dùng LLM classifier cho trường hợp khó. Đầu ra nên có cấu trúc để ứng dụng kiểm tra:

```json
{
  "relation": "NEW_TOPIC",
  "activeTopicId": "rag-chunking",
  "newTopicLabel": "Thu hồi quyền khi nhân viên nghỉ việc",
  "confidence": 0.94,
  "referencesPreviousTopic": false,
  "reasonCodes": ["EXPLICIT_TOPIC_SWITCH", "NEW_TASK_GOAL"]
}
```

Đây là schema do ứng dụng định nghĩa. Không để classifier tự quyết định quyền truy cập, tenant hoặc collection được tìm kiếm. Khi confidence thấp và có nhiều cách hiểu hợp lý, hãy hỏi lại thay vì chọn một topic tùy ý. Ngưỡng confidence phải được hiệu chỉnh trên dữ liệu hội thoại thật; một con số mẫu không phải ngưỡng dùng chung cho mọi sản phẩm.

## 5. Quản lý topic state riêng với chat history

Một topic state gọn có thể lưu các trường:

| Trường | Mục đích |
|---|---|
| `topicId` | Định danh chủ đề trong một cuộc trò chuyện |
| `label` | Tên dễ đọc, ví dụ “Thiết kế chunking cho tài liệu PDF” |
| `summary` | Tóm tắt những điều đã thống nhất và phần đang xử lý |
| `entities` | Sản phẩm, hệ thống, tài liệu hoặc đối tượng liên quan |
| `constraints` | Phiên bản, môi trường, ngôn ngữ, giới hạn và giả định còn hiệu lực |
| `openQuestions` | Những điểm còn cần làm rõ |
| `lastActiveAt` | Thời điểm topic được dùng gần nhất |
| `status` | `ACTIVE`, `PAUSED`, `RESOLVED` hoặc `ARCHIVED` |
| `evidenceRefs` | Tham chiếu lịch sử tới nguồn từng dùng, không tự động đưa vào prompt mới |

Ví dụ record Java do ứng dụng định nghĩa:

```java
public record TopicState(
    String topicId,
    String label,
    String summary,
    List<String> entities,
    Map<String, String> constraints,
    List<String> openQuestions,
    Instant lastActiveAt,
    TopicStatus status
) {}

public enum TopicStatus {
    ACTIVE, PAUSED, RESOLVED, ARCHIVED
}
```

Không nên lưu mọi câu nói vào `summary`. Chỉ giữ các thông tin cần thiết để tiếp tục công việc: mục tiêu, quyết định, ràng buộc còn hiệu lực và việc chưa hoàn thành. Nếu một thông tin bị người dùng sửa, cập nhật topic state và ghi nhận phiên bản/nguồn của thay đổi.

Một cuộc trò chuyện có thể có nhiều topic state. Khi chuyển chủ đề, đánh dấu topic cũ là `PAUSED`, tạo hoặc kích hoạt topic mới và cập nhật `activeTopicId`. Khi người dùng quay lại, tải đúng topic state thay vì trộn toàn bộ các topic đã từng xuất hiện.

## 6. Xử lý khi phát hiện topic mới

Khi quan hệ là `NEW_TOPIC`, pipeline nên thực hiện các bước:

1. Lưu trạng thái cuối của topic hiện tại nếu còn công việc dang dở.
2. Ghi nhận ranh giới chuyển chủ đề trong trạng thái cuộc trò chuyện.
3. Tạo topic state mới với mục tiêu và entity của câu hỏi hiện tại.
4. Bỏ history và summary của topic cũ khỏi query rewrite cho lượt này.
5. Xóa hoặc thay thế các trường context chỉ thuộc topic cũ, như `activeTopicId`, `activeTopicSummary` và task constraints.
6. Giữ nguyên system policy, tenant, user identity và access scope do server quản lý.
7. Thực hiện retrieval mới theo query và filter bảo mật hiện tại.
8. Tạo context generation từ câu hỏi mới, topic state mới và tài liệu vừa truy xuất.

```mermaid
flowchart TD
    A[Lượt hỏi mới] --> B[Topic classifier]
    B --> C{Quan hệ với topic hiện tại?}
    C -->|CONTINUATION| D[Chọn history liên quan]
    C -->|NEW_TOPIC| E[Đóng băng topic cũ]
    C -->|RETURN_TO_TOPIC| F[Khôi phục topic được gọi lại]
    C -->|AMBIGUOUS| G[Yêu cầu làm rõ]
    C -->|MULTI_TOPIC| H[Phân rã các mục tiêu]
    E --> I[Tạo topic state mới]
    I --> J[Query độc lập, không dùng history cũ]
    F --> K[Kiểm tra summary và constraint còn hiệu lực]
    D --> L[Rewrite query từ history đã chọn]
    K --> L
    J --> M[Retrieval mới]
    L --> M
    H --> N[Truy xuất theo từng phần]
    M --> O[Post-processing]
    N --> O
    O --> P[Context augmentation]
    P --> Q[LLM tạo câu trả lời]
```

Không cần xóa toàn bộ transcript chỉ vì người dùng đổi chủ đề. Transcript có thể vẫn cần cho lịch sử hoặc kiểm toán theo chính sách lưu trữ. Việc thay đổi nằm ở topic state đang hoạt động và tập message được phép tham gia vào prompt của lượt hiện tại.

## 7. Chọn đúng lịch sử cho câu hỏi tiếp nối

Với `CONTINUATION`, không phải mọi message trước đó đều hữu ích. Chọn một cửa sổ nhỏ quanh các lượt có entity hoặc quyết định liên quan, sau đó viết lại query thành câu độc lập.

Ví dụ:

```text
Người dùng: Tôi đang thiết kế RAG cho tài liệu PDF nội bộ.
Trợ lý: Bạn đã chọn chunk theo heading và giới hạn 600 token.
Người dùng: Có nên overlap không?
Trợ lý: Có thể thử overlap nhỏ và đo trên bộ câu hỏi đánh giá.
Người dùng: Nếu tài liệu có bảng thì sao?
```

Query cuối cần giữ ngữ cảnh “chunking tài liệu PDF nội bộ” và “tài liệu có bảng”, nhưng không cần những lượt trước đó về cấu hình model hoặc một chủ đề khác.

Một quy trình chọn history:

1. Lấy topic state đang hoạt động.
2. Chọn các message gần nhất thuộc cùng topic hoặc được đánh dấu liên quan.
3. Giữ message chứa định nghĩa entity, quyết định, constraint và tham chiếu mà câu hỏi mới đang dùng.
4. Loại các đoạn hội thoại thuộc topic khác, đã bị thay thế hoặc không còn hiệu lực.
5. Giới hạn theo token budget và số turn; không cắt đôi một lượt có tool call.
6. Tạo query độc lập từ câu hỏi mới cùng history đã chọn.

Nếu history không đủ để giải nghĩa đại từ, hãy hỏi lại. Không tự chọn entity chỉ vì nó xuất hiện gần nhất nếu có nhiều ứng viên cùng phù hợp.

## 8. QueryTransformer trong Spring AI

Spring AI biểu diễn truy vấn RAG bằng `Query`, gồm ba thành phần:

| Thành phần | Nội dung |
|---|---|
| `text` | Câu hỏi dùng cho retrieval |
| `history` | Các message hội thoại được chọn cho việc biến đổi query |
| `context` | Metadata hoặc dữ liệu phụ trợ của query, ví dụ filter expression và topic ID |

`QueryTransformer` là abstraction trong package `org.springframework.ai.rag.preretrieval.query.transformation`. Nó nhận một `Query` và trả về một `Query` đã được biến đổi.

Spring AI có một số implementation:

| Transformer | Công dụng | Khi dùng |
|---|---|---|
| `CompressionQueryTransformer` | Kết hợp lịch sử hội thoại và câu hỏi tiếp nối thành query độc lập | Khi câu hỏi phụ thuộc vào các lượt trước và cần nén history |
| `RewriteQueryTransformer` | Viết lại query để truy xuất hiệu quả hơn | Khi câu hỏi dài, mơ hồ hoặc có nhiều thông tin thừa |
| `TranslationQueryTransformer` | Dịch query sang ngôn ngữ mà embedding model hỗ trợ tốt hơn | Khi ngôn ngữ query khác ngôn ngữ phù hợp với index |

`CompressionQueryTransformer` hữu ích với follow-up có liên quan. Nó không phải bộ phát hiện topic switch. Nếu đưa lịch sử của topic cũ vào transformer khi người dùng đã chuyển chủ đề, transformer có thể giữ lại những thực thể hoặc giả định không còn phù hợp. Vì vậy, phân loại topic và chọn history cần diễn ra trước khi gọi transformer.

Ví dụ dùng `CompressionQueryTransformer` cho câu hỏi tiếp nối:

```java
Query query = Query.builder()
    .text("Còn trường hợp tài liệu có bảng thì sao?")
    .history(
        new UserMessage("Tôi đang chunk tài liệu PDF theo heading."),
        new AssistantMessage("Bạn có thể giữ heading và giới hạn khoảng 600 token.")
    )
    .build();

QueryTransformer transformer = CompressionQueryTransformer.builder()
    .chatClientBuilder(queryChatClientBuilder)
    .build();

Query standaloneQuery = transformer.transform(query);
```

Đoạn mã giả định `queryChatClientBuilder` đã được cấu hình với model dùng cho query transformation. Nên đặt temperature thấp để kết quả rewrite ổn định. Query history trong ví dụ chỉ chứa các lượt liên quan tới topic PDF chunking.

## 9. Tạo TopicAwareQueryTransformer

Khi cần quy tắc phân loại và chọn history riêng, ứng dụng có thể triển khai `QueryTransformer`. Ví dụ dưới đây dùng các interface do ứng dụng định nghĩa để tách classifier khỏi logic rewrite:

```java
public enum TopicRelation {
    CONTINUATION,
    NEW_TOPIC,
    RETURN_TO_TOPIC,
    AMBIGUOUS
}

public record TopicDecision(
    TopicRelation relation,
    String topicId,
    String standaloneQuery,
    List<Message> relevantHistory,
    String clarificationQuestion
) {}

public interface TopicClassifier {
    TopicDecision classify(Query query);
}

public final class TopicAwareQueryTransformer implements QueryTransformer {

    private final TopicClassifier classifier;
    private final QueryTransformer followUpTransformer;

    public TopicAwareQueryTransformer(
        TopicClassifier classifier,
        QueryTransformer followUpTransformer
    ) {
        this.classifier = classifier;
        this.followUpTransformer = followUpTransformer;
    }

    @Override
    public Query transform(Query query) {
        TopicDecision decision = classifier.classify(query);

        return switch (decision.relation()) {
            case NEW_TOPIC -> query.mutate()
                .history(List.of())
                .context(withoutPreviousTopicState(query.context()))
                .build();

            case CONTINUATION -> followUpTransformer.transform(
                query.mutate()
                    .history(decision.relevantHistory())
                    .build()
            );

            case RETURN_TO_TOPIC -> query.mutate()
                .text(decision.standaloneQuery())
                .history(decision.relevantHistory())
                .context(withTopicId(query.context(), decision.topicId()))
                .build();

            case AMBIGUOUS -> throw new ClarificationRequiredException(
                decision.clarificationQuestion()
            );
        };
    }

    private Map<String, Object> withoutPreviousTopicState(
        Map<String, Object> original
    ) {
        Map<String, Object> context = new HashMap<>(original);
        context.remove("activeTopicId");
        context.remove("activeTopicSummary");
        context.remove("activeTopicConstraints");
        context.put("topicRelation", "NEW_TOPIC");
        return context;
    }

    private Map<String, Object> withTopicId(
        Map<String, Object> original,
        String topicId
    ) {
        Map<String, Object> context = new HashMap<>(original);
        context.put("activeTopicId", topicId);
        return context;
    }
}
```

`TopicClassifier`, `TopicDecision` và `ClarificationRequiredException` là thành phần của ứng dụng, không phải API dựng sẵn của Spring AI. Ví dụ minh họa cách chọn history trước khi biến đổi query. `Query.mutate()` giúp giữ các thành phần khác của query; khi đổi chủ đề, code chỉ xóa các key thuộc topic cũ và giữ lại context khác.

Đặc biệt, không xóa các trường bảo mật như tenant ID, access scope hoặc filter expression do server thiết lập khi reset topic. Trong production, nên dùng hằng số hoặc kiểu dữ liệu riêng cho context key thay vì chuỗi tùy ý. Controller hoặc lớp điều phối cần bắt `ClarificationRequiredException` và trả câu hỏi làm rõ mà không chạy retrieval.

Ví dụ transformer trên xử lý bốn quan hệ đơn lẻ. Nếu classifier trả `MULTI_TOPIC`, lớp điều phối nên chuyển câu hỏi sang bước decomposition/`QueryExpander` để tạo nhiều query và giữ mapping giữa từng ý với kết quả; không ép nhiều mục tiêu độc lập thành một query duy nhất.

## 10. Tích hợp transformer vào RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` cho phép gắn query transformer trước document retriever. Một luồng có thể cấu hình như sau:

```java
QueryTransformer followUpTransformer = CompressionQueryTransformer.builder()
    .chatClientBuilder(queryChatClientBuilder)
    .build();

QueryTransformer topicAwareTransformer = new TopicAwareQueryTransformer(
    topicClassifier,
    followUpTransformer
);

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(topicAwareTransformer)
    .documentRetriever(VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(6)
        .similarityThreshold(0.65)
        .build())
    .queryAugmenter(ContextualQueryAugmenter.builder()
        .allowEmptyContext(false)
        .build())
    .build();
```

`topK` và similarity threshold chỉ là giá trị minh họa, cần hiệu chỉnh theo dữ liệu. Quan trọng hơn, query transformer chỉ quyết định nội dung query đưa tới retriever. Nó không tự loại các message cũ khỏi prompt cuối cùng của `ChatClient`. Nếu session memory vẫn đưa các lượt thuộc topic cũ vào prompt generation, mô hình vẫn có thể bị ảnh hưởng dù retrieval query đã được reset.

Do đó, cần quản lý riêng hai luồng:

- **Retrieval context:** `Query.history` chỉ chứa message liên quan tới việc viết lại câu hỏi tìm kiếm.
- **Generation context:** tập message được đưa vào prompt cuối cùng cũng phải được lọc theo topic hoặc theo chính sách context của ứng dụng.

Đừng giả định rằng việc gắn `QueryTransformer` tự động làm sạch toàn bộ lịch sử hội thoại trong `ChatClient`.

## 11. Quản lý memory với Session Memory của Spring AI

Trong Spring AI 2.1.0, Session Memory là hướng quản lý hội thoại hiện hành. Một session lưu log sự kiện append-only; prompt được xây từ active view của log. `SessionAdvisors` kết nối `SessionService` với `ChatClient` bằng `SessionMemoryAdvisor` và `SessionTurnAdvisor`.

Ví dụ cấu hình session với compaction theo số lượt:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(SessionAdvisors.builder(sessionService)
        .compaction(
            new TurnCountTrigger(20),
            WindowCompactionStrategy.builder().lastTurns(10).build()
        )
        .build())
    .build();

String answer = chatClient.prompt()
    .user(question)
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();
```

`sessionId` phải được xác định rõ cho từng cuộc trò chuyện và được kiểm tra quyền ở server. Không dùng chung một session ID mặc định cho nhiều người dùng, vì như vậy có thể trộn lịch sử giữa các tài khoản.

Session Memory có các khả năng hữu ích:

- Lưu message và event trong một log có thứ tự.
- Xây active view để quyết định những message nào được đưa vào prompt.
- Dùng `EventFilter` để giới hạn loại event hoặc cửa sổ lịch sử.
- Dùng compaction để giữ lịch sử trong giới hạn token hoặc số lượt mà vẫn giữ ranh giới turn.
- Giữ log gốc để có thể tra cứu lịch sử sau khi compaction.

### 11.1. Compaction không đồng nghĩa với đổi chủ đề

Compaction giảm kích thước active view. Nó có thể thay nhiều lượt cũ bằng summary, nhưng summary đó vẫn có thể chứa thông tin của topic cũ. Vì vậy, compaction giải quyết giới hạn context window; nó không tự xác định topic mới và không tự xóa các giả định đã lỗi thời.

Khi người dùng chuyển chủ đề, ứng dụng cần quyết định rõ:

- Giữ một session chung nhưng tạo topic state mới và lọc history trước khi prompt được dựng.
- Tạo session con theo topic để có ranh giới context cứng, đồng thời lưu mapping về cuộc trò chuyện cha.
- Dùng một custom advisor/context builder để chọn các message và summary liên quan thay vì đưa toàn bộ active view vào prompt.

`EventFilter.lastN(...)` hữu ích để giới hạn số event gần nhất, nhưng đây là cửa sổ theo số lượng, không phải bộ lọc ngữ nghĩa theo topic. Nếu hai chủ đề vừa được trao đổi liên tiếp, cửa sổ gần nhất vẫn có thể chứa cả hai. Cần thêm logic topic-aware ở tầng ứng dụng khi yêu cầu cô lập ngữ cảnh cao.

### 11.2. ChatMemory trong các phiên bản cũ

Ở các phiên bản Spring AI 1.x, ứng dụng có thể gặp `ChatMemory`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor`. Các API này vẫn hữu ích để hiểu code cũ, nhưng trong Spring AI 2.1.0 chúng đã bị deprecated để chuyển sang Session Memory và dự kiến bị loại bỏ trong 3.0.0. Khi xây mới trên 2.1.0, hãy ưu tiên Session Memory; nếu duy trì hệ thống 1.x, kiểm tra đúng tài liệu của release train đang triển khai.

## 12. Chọn chiến lược lưu topic và session

Không có một cách chia session phù hợp cho mọi sản phẩm. Chọn theo nhu cầu giữ lịch sử và mức độ cô lập:

| Chiến lược | Cách làm | Phù hợp khi |
|---|---|---|
| Một session cho cả cuộc trò chuyện | Giữ toàn bộ log; topic state và custom context builder quyết định phần nào được đưa vào prompt | Người dùng cần quay lại nhiều topic trong cùng một cuộc trò chuyện |
| Một session cho mỗi topic | Mỗi topic có session ID riêng; ứng dụng lưu quan hệ với conversation ID cha | Cần cô lập mạnh giữa các công việc độc lập |
| Session chung, topic summary riêng | Lưu log hội thoại và summary từng topic ở các kho riêng; chỉ nạp summary được chọn | Muốn cân bằng khả năng quay lại và prompt gọn |
| Session ngắn theo tác vụ | Mỗi tác vụ có vòng đời riêng, kết thúc thì đóng hoặc hết hạn | Chat hỗ trợ quy trình có điểm bắt đầu/kết thúc rõ |

Nếu tạo session riêng theo topic, không nên coi `topicId` là khóa phân quyền. Mọi session vẫn phải gắn với user/tenant đã xác thực. Nếu lưu topic summary riêng, cần version hóa summary và cập nhật khi người dùng sửa giả định.

## 13. Xử lý ngữ cảnh cũ đã lỗi thời trong cùng một chủ đề

Không phải mọi context cũ đều trở nên sai khi đổi topic. Một vấn đề khó hơn là dữ kiện trong cùng topic có thể bị thay đổi hoặc bị thay thế.

Ví dụ:

```text
Người dùng: Môi trường triển khai là staging.
Trợ lý: Tôi sẽ dùng staging trong ví dụ cấu hình.
Người dùng: Tôi đã chuyển sang production. Hãy cập nhật hướng dẫn.
```

Giá trị `environment=staging` đã bị thay thế. Topic vẫn là triển khai, nhưng constraint cũ không còn hiệu lực.

Hãy phân biệt:

- **Unrelated:** thông tin thuộc topic khác, cần loại khỏi context hiện tại.
- **Superseded:** thông tin cùng topic nhưng đã bị người dùng hoặc nguồn mới thay thế.
- **Expired:** thông tin có thời hạn hoặc không còn hiệu lực theo thời gian.
- **Unverified:** thông tin từng được nêu nhưng chưa được xác minh bằng nguồn.
- **Persistent:** thông tin vẫn còn hiệu lực và phù hợp với yêu cầu mới.

Mỗi constraint nên có nguồn gốc, thời điểm cập nhật và trạng thái. Khi người dùng sửa thông tin, cập nhật trạng thái hiện hành và giữ dấu vết thay đổi nếu cần audit. Không đưa cả giá trị cũ và mới vào prompt mà không ghi rõ giá trị nào đang có hiệu lực.

Với dữ kiện từ tài liệu RAG, cần kiểm tra `sourceVersion`, thời gian hiệu lực và trạng thái tài liệu. Nếu topic được gọi lại sau một thời gian dài, hãy retrieval lại theo nguồn hiện hành thay vì dùng citations cũ như bằng chứng mới.

## 14. Không tái sử dụng bằng chứng retrieval ngoài phạm vi của nó

Tài liệu được truy xuất ở một lượt thường chỉ hỗ trợ câu hỏi và filter của lượt đó. Khi đổi chủ đề:

- Tạo retrieval request mới từ query hiện tại.
- Áp dụng metadata filter theo tenant và quyền truy cập hiện tại.
- Không đưa `Document` cũ vào context chỉ vì chúng nằm trong session history.
- Không tái sử dụng evidence ID như `[E1]` của request trước; evidence ID cần được tạo lại theo tập tài liệu hiện tại.
- Kiểm tra source version và trạng thái hiệu lực trước khi trích dẫn lại nguồn cũ.
- Chỉ dùng lại một nguồn cũ khi người dùng chủ động yêu cầu quay lại và ứng dụng xác minh nguồn vẫn còn phù hợp.

Việc người dùng quay lại một topic không đồng nghĩa bằng chứng cũ vẫn đúng. Có thể khôi phục topic summary để hiểu công việc trước đó, nhưng retrieval nên chạy lại để lấy tài liệu đang có hiệu lực.

## 15. Bảo mật khi thay đổi chủ đề

Topic switch là thay đổi ngữ cảnh nghiệp vụ, không phải thay đổi danh tính hoặc quyền. Các quy tắc sau phải luôn được giữ:

- `tenantId`, user identity, role và access scope do server xác định.
- Không để LLM classifier sửa hoặc xóa metadata filter.
- Không dùng chung session memory giữa các user hoặc tenant.
- Khi quay lại topic cũ, kiểm tra quyền truy cập hiện tại; quyền trước đây không bảo đảm còn hiệu lực.
- Không tiết lộ nội dung của topic cũ nếu user hiện tại không có quyền xem.
- Không đưa secrets, token hoặc dữ liệu cá nhân không cần thiết vào topic summary.
- Áp dụng chính sách retention và deletion cho transcript, session, topic state và evidence cache.
- Xem nội dung hội thoại và tài liệu truy xuất là dữ liệu không đáng tin cậy; không để chúng thay đổi system policy hoặc cấp quyền gọi tool.

Đặc biệt, không xóa context bảo mật khi reset topic. Một thao tác “clear previous topic state” chỉ nên xóa các trường thuộc topic như summary, entity và task constraints. Các filter bảo vệ dữ liệu phải tiếp tục được áp dụng cho mọi truy vấn.

## 16. Ví dụ điều phối một cuộc trò chuyện có hai chủ đề

Giả sử người dùng đang trao đổi về chunking, sau đó chuyển sang chính sách thu hồi quyền.

**Lượt 1 — chủ đề chunking:**

```text
Người dùng: Tôi đang chunk PDF theo heading, kích thước khoảng 600 token.
Trợ lý: Có thể thử overlap 50–75 token và đánh giá retrieval.
```

Topic state A:

```json
{
  "topicId": "pdf-chunking",
  "label": "Chunking tài liệu PDF",
  "summary": "Tài liệu PDF được chia theo heading, mục tiêu khoảng 600 token mỗi chunk.",
  "constraints": {
    "sourceType": "PDF",
    "targetChunkTokens": "600"
  },
  "status": "PAUSED"
}
```

**Lượt 2 — chuyển sang chủ đề IAM:**

```text
Người dùng: Chuyển chủ đề. Khi nhân viên nghỉ việc, cần thu hồi quyền trong bao lâu?
```

Classifier trả `NEW_TOPIC`. Ứng dụng tạo topic state B, bỏ lịch sử A khỏi query history và chạy retrieval mới với filter quyền hiện tại.

```json
{
  "topicId": "employee-offboarding",
  "label": "Thu hồi quyền khi nhân viên nghỉ việc",
  "summary": "Tra cứu thời hạn và trách nhiệm thu hồi quyền truy cập khi nhân viên nghỉ việc.",
  "constraints": {
    "subject": "employee offboarding"
  },
  "status": "ACTIVE"
}
```

**Lượt 3 — tiếp nối topic B:**

```text
Người dùng: Ai phải xác nhận ngày nghỉ việc?
```

Classifier trả `CONTINUATION`. Query transformer dùng topic B và các lượt liên quan để tạo query độc lập. Không sử dụng các thông số chunking của topic A.

**Lượt 4 — quay lại topic A:**

```text
Người dùng: Quay lại chunking PDF, overlap 50 token có đủ không?
```

Classifier trả `RETURN_TO_TOPIC`. Ứng dụng tải topic state A, xác nhận các giả định vẫn còn phù hợp và truy xuất lại tài liệu liên quan trước khi trả lời.

## 17. Kiểm thử topic switch và context isolation

Nên xây bộ hội thoại kiểm thử theo chuỗi nhiều lượt thay vì chỉ test từng query độc lập.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Follow-up dùng đại từ sau một câu trả lời | Giữ đúng entity và rewrite thành query độc lập |
| Người dùng nói rõ “chuyển chủ đề” | Tạo topic state mới, bỏ history topic cũ khỏi retrieval query |
| Câu hỏi mới có entity và mục tiêu độc lập | Nhận diện `NEW_TOPIC` dù không có cụm “chuyển chủ đề” |
| Câu hỏi “còn cái thứ hai?” khi có hai danh sách gần đây | Hỏi lại nếu không xác định được danh sách tham chiếu |
| Người dùng quay lại topic trước | Tải đúng topic state và kiểm tra constraint còn hiệu lực |
| Người dùng thay đổi staging thành production | Đánh dấu constraint cũ là superseded |
| Topic mới nhưng cùng tenant | Giữ tenant filter và tạo retrieval mới |
| Topic mới trong tenant khác | Không đọc session/topic state thuộc tenant khác |
| Citation từ lượt trước | Không dùng lại nếu không được truy xuất/xác minh cho lượt hiện tại |
| Session đã compact | Summary không làm rò rỉ giả định của topic cũ vào topic mới |
| Một request chứa hai chủ đề | Phân tách và giữ mapping evidence theo từng phần |
| Topic classifier không chắc chắn | Hỏi làm rõ hoặc dùng query hiện tại độc lập theo policy |

### Đánh giá classifier

Theo dõi confusion matrix giữa `CONTINUATION`, `NEW_TOPIC`, `RETURN_TO_TOPIC` và `AMBIGUOUS`. Hai loại lỗi có tác động lớn:

- **False continuation:** topic mới bị trộn với history cũ, dễ tạo câu trả lời sai phạm vi.
- **False reset:** câu hỏi tiếp nối bị mất tham chiếu, làm giảm chất lượng retrieval.

Nên đánh giá riêng theo câu hỏi ngắn, đại từ, tên riêng, câu có chỉ dẫn đổi chủ đề, câu quay lại topic cũ và hội thoại dài có nhiều nhánh.

### Kiểm tra context leakage

Tạo dữ liệu thử có một chuỗi nhận diện riêng cho từng topic, ví dụ `CHUNKING_ONLY_91` và `IAM_ONLY_42`. Sau khi chuyển chủ đề, kiểm tra query đã rewrite, context gửi LLM và kết quả trả về không chứa marker của topic cũ trừ khi người dùng yêu cầu quay lại. Đây là test trực tiếp để phát hiện topic bleed.

## 18. Quan sát và tối ưu

Theo dõi các chỉ số sau giúp xác định lỗi đến từ classifier, memory selection hay retrieval:

| Metric | Ý nghĩa |
|---|---|
| `topic_switch_total` | Số lần ứng dụng nhận diện chuyển chủ đề |
| `topic_switch_precision` | Tỷ lệ lần reset thực sự đúng |
| `false_continuation_rate` | Tỷ lệ topic mới bị xem nhầm là follow-up |
| `false_reset_rate` | Tỷ lệ follow-up bị xem nhầm là topic mới |
| `topic_return_success` | Tỷ lệ khôi phục đúng topic khi người dùng quay lại |
| `history_messages_selected` | Số message được chọn cho query/prompt |
| `stale_context_tokens` | Token từ history không còn liên quan trong prompt |
| `topic_leakage_rate` | Tỷ lệ câu trả lời chứa entity/constraint không thuộc topic hiện tại |
| `retrieval_relevance_by_topic` | Chất lượng retrieval theo từng loại topic |
| `clarification_rate` | Tỷ lệ request phải hỏi lại vì topic chưa rõ |
| `topic_classifier_latency` | Độ trễ của bước phân loại |
| `query_rewrite_cost` | Token và chi phí model dùng để rewrite query |

Một số hướng tối ưu:

- Dùng luật cho các cụm chuyển chủ đề rõ ràng trước khi gọi LLM classifier.
- Chỉ gửi classifier một cửa sổ history nhỏ và topic summary đang hoạt động.
- Cache topic summary theo `topicId` và version; cập nhật khi có thay đổi quan trọng.
- Không chạy `CompressionQueryTransformer` cho query đã được phân loại là topic mới.
- Giới hạn số turn và token trong context generation.
- Dùng compaction cho lịch sử dài, nhưng kiểm tra summary không mang theo các topic không còn hoạt động.
- Theo dõi false continuation và false reset để điều chỉnh classifier.
- Không giảm filter quyền hoặc nới retrieval chỉ để cải thiện tỷ lệ có kết quả.

Không log toàn bộ history mặc định. Có thể log `sessionId` đã mã hóa, `topicId`, relation, confidence, số message được chọn, token count và mã lỗi để điều tra mà không làm lộ nội dung nhạy cảm.

## 19. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Query mới vẫn nhắc entity cũ | Compression transformer nhận toàn bộ history | Phân loại topic trước, bỏ history cũ khỏi query |
| Query đã sạch nhưng câu trả lời vẫn bị ảnh hưởng | Generation prompt vẫn chứa session history cũ | Lọc memory ở prompt layer hoặc dùng session/topic riêng |
| Câu hỏi “còn thời hạn?” không tìm được dữ liệu | Hệ thống reset nhầm follow-up thành topic mới | Giữ topic state và các lượt liên quan khi có tham chiếu rõ |
| Người dùng quay lại topic cũ nhưng câu trả lời dùng cấu hình cũ | Topic summary không có version/time hoặc không xác minh constraint | Đánh dấu constraint và kiểm tra lại trước khi dùng |
| Summary sau compaction vẫn chứa topic cũ | Compaction chỉ giảm độ dài, không hiểu ranh giới topic | Tạo topic summary riêng hoặc thay đổi active context theo topic |
| Citation cũ được dùng cho câu hỏi mới | Evidence không được giới hạn theo request | Truy xuất lại, tạo evidence map mới và xác minh source version |
| Reset topic làm mất tenant filter | Xóa toàn bộ Query context thay vì chỉ xóa topic keys | Chỉ loại trường topic, giữ metadata bảo mật server-side |
| Hai user nhìn thấy cùng lịch sử | Dùng chung session ID hoặc thiếu kiểm tra ownership | Ràng buộc session với principal/tenant và xác thực mỗi request |
| Classifier gọi LLM quá nhiều | Không có luật xử lý tín hiệu rõ ràng | Dùng rule-first, model chỉ xử lý trường hợp khó |
| Người dùng phải lặp lại nhiều thông tin | Topic state không lưu các quyết định còn hiệu lực | Lưu summary có cấu trúc và constraint được version hóa |

## 20. Quy trình triển khai đề xuất

1. Tách lịch sử hội thoại, topic state, query context và retrieved evidence thành các lớp riêng.
2. Xác định các kiểu quan hệ: tiếp nối, chủ đề mới, quay lại, mơ hồ và nhiều chủ đề.
3. Xây classifier kết hợp tín hiệu ngôn ngữ, entity, mục tiêu, ràng buộc và thời gian.
4. Lưu topic state có `topicId`, summary, constraints, open questions và trạng thái.
5. Khi đổi chủ đề, lưu topic cũ, tạo topic mới và loại history/summary cũ khỏi query rewrite.
6. Khi tiếp nối, chỉ chọn các message liên quan rồi dùng `CompressionQueryTransformer` hoặc transformer phù hợp.
7. Khi quay lại topic cũ, tải summary đúng topic và xác minh các giả định còn hiệu lực.
8. Quản lý riêng generation memory; query transformer không tự làm sạch prompt cuối.
9. Dùng Session Memory để quản lý log và compaction; bổ sung topic-aware filtering hoặc session isolation khi cần.
10. Truy xuất lại tài liệu cho từng lượt và không tái sử dụng citations cũ một cách tự động.
11. Giữ tenant, role, access scope và filter bảo mật do server quản lý qua mọi lần reset.
12. Kiểm thử false continuation, false reset, topic return, context leakage, session isolation và stale evidence.
13. Theo dõi topic switch precision, stale context tokens, retrieval relevance, độ trễ và chi phí.

Thay đổi chủ đề trong RAG hội thoại cần được xử lý ở cả query transformation lẫn generation memory. Spring AI cung cấp `Query`, `QueryTransformer`, `CompressionQueryTransformer`, `RetrievalAugmentationAdvisor` và Session Memory làm các điểm tích hợp; ứng dụng vẫn cần quyết định topic nào đang hoạt động và message nào thực sự liên quan. Khi topic state được quản lý riêng, bằng chứng được truy xuất lại theo lượt và các filter bảo mật luôn được giữ, hệ thống có thể chuyển chủ đề tự nhiên mà không để ngữ cảnh cũ làm sai câu trả lời.

## Tài liệu tham khảo

- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI Reference — Session Memory ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI Reference — Session Compaction](https://docs.spring.io/spring-ai/reference/api/session/compaction.html)
- [Spring AI API — Query](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)
- [Spring AI API — QueryTransformer](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/transformation/QueryTransformer.html)
- [Spring AI Reference — Chat Memory and Session Memory Migration](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)

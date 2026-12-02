# Kết hợp nhiều QueryTransformer theo thứ tự

Trong một ứng dụng Retrieval-Augmented Generation (RAG), câu hỏi người dùng không phải lúc nào cũng phù hợp để đưa thẳng vào vector search. Câu hỏi có thể phụ thuộc vào lượt hội thoại trước, chứa nhiều từ thừa, chưa nêu rõ đối tượng đang nói đến hoặc được viết bằng ngôn ngữ khác với kho tài liệu. Nếu truy xuất bằng nguyên văn câu hỏi, hệ thống có thể tìm thiếu bằng chứng dù tài liệu cần thiết đã có trong chỉ mục.

Spring AI cung cấp abstraction `QueryTransformer` để biến đổi câu hỏi trước bước retrieval. Mỗi transformer thực hiện một nhiệm vụ như làm rõ câu hỏi theo lịch sử hội thoại, viết lại câu truy vấn hoặc dịch sang ngôn ngữ của kho tri thức. Khi kết hợp nhiều transformer, thứ tự thực thi quyết định dữ liệu mà từng bước nhận được và chất lượng câu truy vấn cuối cùng.

Bài học thuộc chương **RAG mô đun** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Nội dung chú trọng đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Giải thích vai trò của `QueryTransformer` trong pipeline retrieval của Spring AI.
- Phân biệt các bước compression, rewrite và translation query.
- Thiết kế thứ tự thực thi nhiều transformer theo mục tiêu tìm kiếm.
- Tạo một transformer điều phối tuần tự và tích hợp vào luồng RAG.
- Giữ lại câu hỏi gốc, lịch sử hội thoại và metadata cần thiết.
- Đánh giá chất lượng truy xuất, độ trễ, chi phí và khả năng xử lý lỗi của chuỗi transformer.

## 1. Vì sao cần nhiều QueryTransformer?

Một câu hỏi tự nhiên có thể chưa phải là một truy vấn tốt cho vector store. Ví dụ, người dùng đang hỏi về hợp đồng A và tiếp tục bằng câu “Còn điều kiện miễn trừ thì sao?”. Câu thứ hai thiếu chủ thể và phụ thuộc vào ngữ cảnh trước đó. Nếu gửi nguyên câu này đến vector store, kết quả có thể không nhắc đến hợp đồng A.

Một số vấn đề thường gặp:

- **Thiếu ngữ cảnh:** đại từ như “nó”, “điều đó”, “trường hợp này” cần được làm rõ bằng lịch sử hội thoại.
- **Câu hỏi dài hoặc có nhiều phần không cần thiết:** phần xã giao, thông tin ngoài chủ đề hoặc nhiều lượt trao đổi có thể làm loãng nội dung truy xuất.
- **Cách diễn đạt chưa phù hợp:** câu hỏi hội thoại có thể cần viết lại thành truy vấn rõ ràng, tập trung vào khái niệm và thực thể quan trọng.
- **Khác ngôn ngữ:** người dùng hỏi bằng tiếng Việt nhưng kho tài liệu được lập chỉ mục bằng tiếng Anh, hoặc ngược lại.
- **Thuật ngữ không nhất quán:** người dùng dùng tên gọi thông thường trong khi tài liệu dùng thuật ngữ chuyên ngành.

Mỗi vấn đề có thể cần một phép biến đổi khác nhau. Một pipeline nhiều transformer giúp tách nhiệm vụ thành các bước nhỏ, có thể kiểm thử và thay đổi độc lập.

## 2. QueryTransformer trong Spring AI

`QueryTransformer` là abstraction nhận một `Query` và trả về một `Query` đã được biến đổi. `Query` có thể mang nội dung truy vấn cùng thông tin ngữ cảnh cần thiết cho bước xử lý tiếp theo, tùy phiên bản Spring AI.

Về mặt khái niệm:

```text
Query ban đầu
    -> QueryTransformer thứ nhất
    -> QueryTransformer thứ hai
    -> QueryTransformer thứ ba
    -> Query đã biến đổi
    -> DocumentRetriever / VectorStore
```

Mỗi transformer đọc kết quả từ bước trước và tạo ra đầu vào cho bước sau. Vì vậy, chuỗi transformer là một pipeline có thứ tự, không phải tập các phép biến đổi độc lập cùng chạy trên câu hỏi ban đầu.

Spring AI có các transformer dựng sẵn thường dùng trong RAG:

| Transformer | Mục tiêu | Ví dụ biến đổi |
|---|---|---|
| `CompressionQueryTransformer` | Kết hợp câu hỏi hiện tại với lịch sử liên quan để tạo truy vấn gọn, có thể hiểu độc lập | “Còn điều kiện miễn trừ thì sao?” → “Điều kiện miễn trừ trách nhiệm trong hợp đồng A là gì?” |
| `RewriteQueryTransformer` | Viết lại câu hỏi để cải thiện khả năng truy xuất | “Nó áp dụng lúc nào?” → “Các trường hợp áp dụng điều khoản miễn trừ trách nhiệm của hợp đồng A” |
| `TranslationQueryTransformer` | Chuyển câu truy vấn sang ngôn ngữ đích | Câu hỏi tiếng Việt → truy vấn tiếng Anh để tìm trong kho tài liệu tiếng Anh |

Tên lớp, builder và tùy chọn cấu hình có thể thay đổi theo release Spring AI. Hãy sử dụng đúng phiên bản được quản lý trong BOM của dự án và đối chiếu API tương ứng.

## 3. Hiểu rõ từng bước trước khi ghép chuỗi

### 3.1. CompressionQueryTransformer

Transformer nén truy vấn tập trung vào việc tạo một câu hỏi độc lập từ câu hỏi hiện tại và phần lịch sử hội thoại liên quan. Mục tiêu là giữ lại ý định và thực thể cần thiết, đồng thời bỏ những phần hội thoại không cần cho retrieval.

Ví dụ:

```text
Lượt trước:
Người dùng: Hợp đồng A quy định thế nào về trách nhiệm của nhà cung cấp?
Trợ lý: Điều khoản 8 mô tả trách nhiệm và các ngoại lệ.

Lượt hiện tại:
Người dùng: Còn trường hợp miễn trừ thì sao?

Truy vấn sau compression:
Các trường hợp miễn trừ trách nhiệm của nhà cung cấp trong hợp đồng A là gì?
```

Compression hữu ích khi câu hỏi phụ thuộc vào lịch sử. Nếu câu hỏi đã rõ và độc lập, transformer có thể không đem lại lợi ích đáng kể nhưng vẫn tạo thêm một lần gọi chat model.

### 3.2. RewriteQueryTransformer

Rewrite transformer viết lại truy vấn để phù hợp hơn với mục tiêu tìm kiếm. Nó có thể làm rõ thuật ngữ, loại bỏ từ ngữ không cần thiết và diễn đạt câu hỏi theo cách tập trung vào nội dung cần tìm.

Ví dụ:

```text
Trước rewrite:
Tôi muốn biết nhà cung cấp có phải chịu trách nhiệm trong mọi trường hợp không.

Sau rewrite:
Các giới hạn trách nhiệm và trường hợp miễn trừ trách nhiệm của nhà cung cấp.
```

Rewrite nên giữ nguyên ý định, thực thể, phạm vi và điều kiện quan trọng. Một truy vấn ngắn hơn chưa chắc tốt hơn nếu nó làm mất mốc thời gian, tên sản phẩm, loại hợp đồng hoặc điều kiện ngoại lệ.

### 3.3. TranslationQueryTransformer

Translation transformer dịch truy vấn sang ngôn ngữ đích để phù hợp với ngôn ngữ của corpus hoặc embedding model. Ví dụ, người dùng đặt câu hỏi bằng tiếng Việt trong khi tài liệu kỹ thuật được lập chỉ mục bằng tiếng Anh.

```text
Trước translation:
Các trường hợp miễn trừ trách nhiệm của nhà cung cấp trong hợp đồng A là gì?

Ngôn ngữ đích: English

Sau translation:
What are the supplier's liability exclusions under Contract A?
```

Chỉ nên dịch khi có lý do rõ ràng. Nếu embedding model hỗ trợ đa ngôn ngữ tốt và kho tài liệu có nhiều ngôn ngữ, giữ nguyên câu hỏi có thể cho kết quả tốt hơn. Dịch thuật ngữ pháp lý, y tế hoặc kỹ thuật cũng có thể làm thay đổi nghĩa nếu không có glossary hoặc quy tắc chuyên ngành.

## 4. Chọn thứ tự transformer

Thứ tự cần phản ánh phụ thuộc dữ liệu giữa các bước. Với một trợ lý hội thoại hỏi trên kho tài liệu đơn ngữ, chuỗi thường hợp lý là:

1. **Compression:** làm rõ đại từ, thực thể và ngữ cảnh từ lịch sử hội thoại.
2. **Rewrite:** tối ưu cách diễn đạt của câu hỏi độc lập cho mục tiêu retrieval.
3. **Translation:** chuyển truy vấn đã rõ sang ngôn ngữ của kho tài liệu nếu cần.

```mermaid
flowchart TD
    A[Câu hỏi hiện tại và lịch sử] --> B[CompressionQueryTransformer]
    B --> C[RewriteQueryTransformer]
    C --> D{Kho tài liệu khác ngôn ngữ?}
    D -->|Có| E[TranslationQueryTransformer]
    D -->|Không| F[Giữ ngôn ngữ hiện tại]
    E --> G[Query cuối cùng]
    F --> G
    G --> H[DocumentRetriever / VectorStore]
```

Ví dụ này đặt translation cuối để transformer trước làm việc với câu hỏi đã được làm rõ bằng ngôn ngữ người dùng, sau đó mới chuyển sang ngôn ngữ index. Tuy nhiên, đây không phải thứ tự bắt buộc cho mọi hệ thống.

| Tình huống | Thứ tự có thể phù hợp | Lý do |
|---|---|---|
| Câu hỏi nối tiếp hội thoại, corpus tiếng Anh | Compression → Rewrite → Translation | Làm rõ ý trước, tối ưu truy vấn rồi dịch |
| Câu hỏi độc lập, corpus cùng ngôn ngữ | Rewrite | Không cần chi phí compression hoặc translation |
| Rewrite model hoạt động tốt hơn bằng ngôn ngữ corpus | Compression → Translation → Rewrite | Dịch trước để rewrite bằng ngôn ngữ đích |
| Corpus đa ngôn ngữ và embedding đa ngôn ngữ tốt | Compression → Rewrite | Có thể không cần dịch |
| Câu hỏi ngắn, rõ ràng và có thuật ngữ chuẩn | Có thể bỏ qua transformer | Tránh biến đổi không cần thiết |

Không nên áp dụng tất cả transformer theo mặc định. Chọn đúng bước cần thiết thường giúp giảm độ trễ, chi phí và nguy cơ làm lệch nghĩa.

## 5. Vì sao thứ tự không thể hoán đổi tùy ý?

Các transformer không có tính giao hoán. Nghĩa là:

\[
T_2(T_1(q)) \neq T_1(T_2(q))
\]

Trong đó `q` là truy vấn ban đầu, `T1` và `T2` là hai transformer. Kết quả có thể khác nhau vì mỗi transformer nhận nội dung khác nhau.

Ví dụ, nếu dịch câu “Còn điều kiện miễn trừ thì sao?” trước khi compression, transformer dịch vẫn không biết “điều kiện miễn trừ” đang nói về hợp đồng A hay một chủ đề khác. Compression trước sẽ bổ sung thực thể còn thiếu; translation sau đó mới có đủ thông tin để dịch chính xác.

Ngược lại, nếu rewrite model chỉ hiểu tốt thuật ngữ trong ngôn ngữ corpus, dịch trước rewrite có thể tạo kết quả tốt hơn. Vì vậy, cần dựa vào đặc điểm của model, ngôn ngữ dữ liệu và bộ câu hỏi đánh giá để quyết định.

## 6. Tạo transformer điều phối tuần tự

Để đảm bảo các transformer được gọi theo đúng thứ tự, có thể viết một lớp điều phối triển khai `QueryTransformer`. Lớp này nhận danh sách các bước và truyền kết quả của bước trước cho bước tiếp theo.

```java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.QueryTransformer;

public final class SequentialQueryTransformer implements QueryTransformer {

    private final List<QueryTransformer> steps;

    public SequentialQueryTransformer(List<QueryTransformer> steps) {
        if (steps == null || steps.isEmpty()) {
            throw new IllegalArgumentException(
                "Cần ít nhất một QueryTransformer");
        }

        this.steps = List.copyOf(steps);
        this.steps.forEach(Objects::requireNonNull);
    }

    @Override
    public Query transform(Query query) {
        Query current = Objects.requireNonNull(query, "query");

        for (QueryTransformer step : steps) {
            current = Objects.requireNonNull(
                step.transform(current),
                "QueryTransformer không được trả về null");
        }

        return current;
    }
}
```

Lớp điều phối có một số đặc điểm:

- Giữ thứ tự transformer theo danh sách truyền vào.
- Truyền toàn bộ `Query` sang bước kế tiếp, không chỉ truyền một chuỗi text riêng lẻ.
- Từ chối danh sách rỗng hoặc transformer trả về `null` để lỗi cấu hình xuất hiện sớm.
- Không tự quyết định thứ tự; cấu hình của ứng dụng chịu trách nhiệm chọn thứ tự phù hợp.

Ví dụ giả định API `QueryTransformer` của release đang dùng có phương thức `transform(Query)` và trả về `Query`. Hãy kiểm tra package và chữ ký phương thức theo phiên bản Spring AI trong dự án.

## 7. Khởi tạo các transformer dựng sẵn

Các transformer dùng chat model thường cần một `ChatClient.Builder` để tạo lời gọi mô hình. Có thể tạo chúng trong cấu hình Spring:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.QueryTransformer;
import org.springframework.ai.rag.transformer.CompressionQueryTransformer;
import org.springframework.ai.rag.transformer.RewriteQueryTransformer;
import org.springframework.ai.rag.transformer.TranslationQueryTransformer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class QueryTransformerConfiguration {

    @Bean
    QueryTransformer sequentialQueryTransformer(
            ChatClient.Builder chatClientBuilder) {

        QueryTransformer compression = CompressionQueryTransformer.builder()
            .chatClientBuilder(chatClientBuilder)
            .build();

        QueryTransformer rewrite = RewriteQueryTransformer.builder()
            .chatClientBuilder(chatClientBuilder)
            .build();

        QueryTransformer translation = TranslationQueryTransformer.builder()
            .chatClientBuilder(chatClientBuilder)
            .targetLanguage("English")
            .build();

        return new SequentialQueryTransformer(
            List.of(compression, rewrite, translation));
    }
}
```

Ví dụ minh họa cách ghép ba transformer theo thứ tự Compression → Rewrite → Translation. Chỉ giữ `translation` khi corpus hoặc cấu hình embedding yêu cầu ngôn ngữ đích là English. Các builder option có thể khác theo release; một số phiên bản có thể yêu cầu cấu hình prompt template hoặc tham số bổ sung.

Không nên dùng cùng một `ChatClient.Builder` theo cách làm rò rỉ advisor mặc định giữa các luồng. Nếu builder đã có advisor, memory hoặc default option, hãy kiểm tra ảnh hưởng đến các lời gọi nội bộ của transformer. Có thể tạo builder chuyên dụng hoặc cấu hình rõ các thành phần mà transformer được phép sử dụng.

## 8. Gắn chuỗi vào RetrievalAugmentationAdvisor

Trong kiến trúc RAG mô đun của Spring AI, `RetrievalAugmentationAdvisor` có thể điều phối bước biến đổi query và bước truy xuất tài liệu. Có thể cung cấp chuỗi tuần tự như một `QueryTransformer` duy nhất cho advisor, để thứ tự nội bộ được quản lý trong lớp `SequentialQueryTransformer`.

Ví dụ cấu hình khái quát:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.QueryTransformer;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;

@Bean
RetrievalAugmentationAdvisor retrievalAugmentationAdvisor(
        VectorStore vectorStore,
        QueryTransformer sequentialQueryTransformer) {

    var documentRetriever = VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .build();

    return RetrievalAugmentationAdvisor.builder()
        .documentRetriever(documentRetriever)
        .queryTransformers(sequentialQueryTransformer)
        .build();
}

@Bean
ChatClient ragChatClient(
        ChatClient.Builder chatClientBuilder,
        RetrievalAugmentationAdvisor retrievalAugmentationAdvisor) {
    return chatClientBuilder
        .defaultAdvisors(retrievalAugmentationAdvisor)
        .build();
}
```

Đây là cấu hình minh họa theo API của Spring AI RAG module; tên package, builder và overload `queryTransformers(...)` cần được đối chiếu với release thực tế. Điểm chính là advisor nhận một `QueryTransformer` đã có thứ tự rõ ràng và dùng kết quả của nó cho `DocumentRetriever`.

Nếu release đang dùng nhận danh sách transformer thay vì một transformer đơn, có thể truyền danh sách theo đúng thứ tự đã chọn. Khi đó cần xác minh semantics của advisor: các phần tử được gọi tuần tự hay được xử lý theo cách khác. Không dựa vào thứ tự khai báo nếu API không cam kết thứ tự thực thi.

## 9. Giữ câu hỏi gốc tách biệt với truy vấn retrieval

Truy vấn sau biến đổi được tạo ra để tìm bằng chứng. Nó không nhất thiết là câu hỏi nên hiển thị cho người dùng hoặc câu hỏi nên dùng làm nội dung hội thoại cuối cùng.

Ví dụ:

| Dữ liệu | Nội dung |
|---|---|
| Câu hỏi gốc | “Còn điều kiện miễn trừ thì sao?” |
| Query sau compression | “Điều kiện miễn trừ trách nhiệm của nhà cung cấp trong hợp đồng A là gì?” |
| Query sau rewrite | “Các trường hợp và điều kiện miễn trừ trách nhiệm của nhà cung cấp theo hợp đồng A” |
| Query sau translation | “Supplier liability exclusions and applicable conditions under Contract A” |

Ứng dụng nên giữ riêng:

- `originalQuestion`: câu hỏi người dùng đã gửi.
- `retrievalQuery`: query cuối cùng sau chuỗi transformer.
- `conversationHistory`: lịch sử được phép dùng cho bước compression hoặc prompt hội thoại.
- `retrievedDocuments`: các tài liệu thực sự được truy xuất.

Khi tạo câu trả lời, mô hình cần nhận câu hỏi gốc cùng bằng chứng phù hợp. Nếu thay câu hỏi gốc bằng truy vấn đã dịch hoặc đã viết lại, câu trả lời có thể mất sắc thái hoặc không còn trực tiếp đáp ứng cách người dùng đặt câu hỏi. Trong luồng RAG mô đun, cần kiểm tra advisor đang giữ và sử dụng query gốc như thế nào khi dựng prompt cuối.

## 10. Bảo toàn lịch sử và metadata trong Query

Một transformer tuần tự không nên chỉ lấy `query.text()` rồi tạo một `Query` mới nếu việc đó làm mất history hoặc context. Một số transformer cần lịch sử để làm rõ câu hỏi; các bước sau có thể cần metadata như tenant, locale hoặc request ID.

Khi viết custom transformer:

- Chỉ thay đổi phần text cần biến đổi.
- Giữ history hoặc context nếu API `Query` cho phép và chúng còn cần cho bước sau.
- Không tự thêm tenant, role hoặc quyền truy cập từ nội dung câu hỏi.
- Không đưa credential, dữ liệu nhạy cảm hoặc thông tin không liên quan vào prompt rewrite.
- Nếu tạo một `Query` mới, sao chép các trường cần giữ theo API của release đang dùng.

Đặc biệt, metadata quyền truy cập không phải nội dung để transformer suy luận. Backend phải tạo filter dựa trên danh tính đã xác thực; QueryTransformer chỉ biến đổi câu truy vấn tìm kiếm.

## 11. Chọn transformer theo điều kiện thay vì chạy tất cả

Một pipeline có thể chọn transformer dựa trên đặc điểm request. Ví dụ:

| Điều kiện | Bước nên cân nhắc |
|---|---|
| Câu hỏi có đại từ hoặc phụ thuộc lượt trước | Compression |
| Câu hỏi dài, lặp ý hoặc chưa rõ mục tiêu tìm kiếm | Rewrite |
| Ngôn ngữ câu hỏi khác ngôn ngữ corpus đơn ngữ | Translation |
| Câu hỏi rõ, corpus đa ngôn ngữ và embedding hỗ trợ tốt | Có thể bỏ qua cả ba |
| Câu hỏi yêu cầu tìm nhiều khía cạnh độc lập | Cân nhắc query expansion hoặc nhiều truy vấn, không chỉ rewrite một câu |

Điều kiện lựa chọn nên dựa trên metadata request, locale, đặc điểm corpus hoặc một bộ phân loại có thể kiểm thử. Nếu dùng LLM để quyết định, cần giới hạn lựa chọn và có fallback rõ ràng. Không để một bước phân loại bỏ qua xác thực, ACL hoặc các kiểm soát bảo mật.

## 12. QueryTransformer khác QueryExpander và DocumentPostProcessor

Các thành phần trong pipeline retrieval có mục đích khác nhau:

| Thành phần | Đầu vào | Kết quả | Vai trò |
|---|---|---|---|
| `QueryTransformer` | Một query | Một query đã biến đổi | Làm rõ hoặc tối ưu câu truy vấn |
| Query expander / multi-query | Một query | Nhiều query tương đương hoặc bổ sung | Tăng độ bao phủ bằng cách tìm theo nhiều cách diễn đạt |
| `DocumentRetriever` | Query | Danh sách `Document` | Tìm tài liệu từ vector store hoặc nguồn khác |
| `DocumentPostProcessor` | Danh sách `Document` | Danh sách document đã lọc hoặc xếp hạng | Xử lý kết quả sau retrieval, ví dụ reranking |

Không nên nhầm việc chạy tuần tự nhiều `QueryTransformer` với việc mở rộng một câu hỏi thành nhiều truy vấn. Chuỗi transformer vẫn thường tạo ra một query cuối cùng. Nếu cần recall cao bằng nhiều cách diễn đạt, dùng query expansion hoặc multi-query retrieval theo thiết kế riêng, sau đó hợp nhất và loại trùng kết quả.

## 13. Kiểm soát lỗi và fallback

Các transformer dùng LLM có thể gặp timeout, rate limit, lỗi provider hoặc trả về nội dung không hợp lệ. Một pipeline cần xác định cách xử lý cho từng bước.

| Tình huống | Cách xử lý gợi ý |
|---|---|
| Compression thất bại | Có thể dùng câu hỏi gốc nếu câu hỏi độc lập; nếu phụ thuộc lịch sử, đánh dấu không đủ ngữ cảnh hoặc yêu cầu làm rõ |
| Rewrite thất bại | Dùng query sau compression hoặc query ban đầu theo chính sách |
| Translation thất bại | Dùng query trước translation nếu embedding model hỗ trợ đa ngôn ngữ; nếu không, báo lỗi hoặc chuyển sang luồng dịch dự phòng |
| Transformer trả chuỗi rỗng | Không gửi query rỗng đến vector store; fallback hoặc trả lỗi có kiểm soát |
| Transformer làm mất thực thể quan trọng | Phát hiện bằng kiểm tra rule hoặc đánh giá; bỏ kết quả biến đổi và dùng query an toàn hơn |
| Provider trả 429 hoặc 5xx | Retry có giới hạn, backoff và jitter; tránh retry vô hạn cho từng bước |

Fallback không nên âm thầm làm thay đổi ý nghĩa. Nếu query cuối không còn chứa thực thể, mốc thời gian, mã định danh hoặc điều kiện quan trọng của câu hỏi gốc, cần dừng hoặc quay về query trước đó.

Không dùng transformer để thực thi quyền. Dù mọi bước rewrite hoặc translation đều thành công, retrieval vẫn phải áp dụng tenant filter và ACL từ backend.

## 14. Đánh giá chất lượng của từng bước và toàn chuỗi

Để biết chuỗi transformer có cải thiện RAG hay không, cần so sánh với baseline không biến đổi query. Không chỉ đánh giá câu trả lời cuối vì một kết quả tốt có thể che giấu việc retrieval không ổn định hoặc chi phí tăng quá cao.

### 14.1. Kiểm tra tính đúng nghĩa của query

- Query cuối có giữ đúng ý định câu hỏi gốc không?
- Các thực thể, tên riêng, mã hợp đồng, ngày tháng và điều kiện có còn nguyên không?
- Đại từ đã được làm rõ bằng đúng lịch sử chưa?
- Bản dịch có giữ đúng thuật ngữ chuyên ngành không?
- Query có thêm giả định mà người dùng chưa nêu không?

### 14.2. Đánh giá retrieval

- `Recall@k`: bằng chứng cần thiết có nằm trong top-k không?
- `Precision@k`: kết quả trả về có liên quan không?
- `MRR` hoặc `nDCG`: tài liệu phù hợp có nằm ở thứ hạng tốt không?
- Tỷ lệ truy vấn không có kết quả và tỷ lệ truy vấn trả về tài liệu sai phiên bản.

### 14.3. Đánh giá hệ thống

- Độ trễ riêng của từng transformer và tổng thời gian retrieval.
- Số lần gọi chat model phát sinh do compression, rewrite và translation.
- Token đầu vào/đầu ra và chi phí theo request.
- Tỷ lệ lỗi, retry và fallback của từng bước.
- Chất lượng câu trả lời, faithfulness và độ chính xác citation.

Một transformer chỉ nên được giữ trong pipeline nếu mức cải thiện retrieval hoặc câu trả lời đủ bù độ trễ, chi phí và rủi ro làm sai lệch query.

## 15. Quan sát pipeline mà không lộ dữ liệu nhạy cảm

Để điều tra kết quả truy xuất, nên gắn trace ID và ghi nhận trạng thái qua từng bước:

```text
requestId
  originalQueryHash
  compression: success, duration, outputLength
  rewrite: success, duration, outputLength
  translation: success, duration, targetLanguage
  retrieval: resultCount, topK, duration
  generation: duration, inputTokens, outputTokens
```

Trong môi trường phát triển, có thể lưu nội dung query trước và sau từng bước trên bộ dữ liệu thử nghiệm không nhạy cảm. Trong production, ưu tiên log ID, hash, độ dài, ngôn ngữ, thời gian và mã lỗi. Nếu cần lưu nội dung để debug, phải có căn cứ, quyền truy cập, thời hạn lưu và cơ chế che dữ liệu phù hợp.

Không ghi toàn bộ lịch sử hội thoại hoặc prompt có thông tin cá nhân vào log mặc định. Query sau compression có thể chứa thông tin từ nhiều lượt trước; cần áp dụng chính sách bảo vệ tương tự dữ liệu hội thoại gốc.

## 16. Ví dụ xuyên suốt: trợ lý tra cứu hợp đồng

Giả sử người dùng đang hỏi về hợp đồng A, trong khi kho tri thức chứa tài liệu hợp đồng bằng tiếng Anh.

**Hội thoại:**

```text
Người dùng: Hợp đồng A quy định thế nào về trách nhiệm của nhà cung cấp?
Trợ lý: Hợp đồng có điều khoản về giới hạn trách nhiệm và các trường hợp ngoại lệ.
Người dùng: Còn điều kiện miễn trừ thì sao?
```

Pipeline có thể thực hiện:

1. `CompressionQueryTransformer` dùng câu hỏi hiện tại và lịch sử liên quan để tạo câu hỏi độc lập: “Điều kiện miễn trừ trách nhiệm của nhà cung cấp trong hợp đồng A là gì?”.
2. `RewriteQueryTransformer` tập trung truy vấn vào các khái niệm có khả năng xuất hiện trong tài liệu: “Supplier liability exclusions and conditions under Contract A” nếu rewrite được cấu hình theo ngôn ngữ đích, hoặc tạo truy vấn tiếng Việt rõ hơn trước bước dịch.
3. `TranslationQueryTransformer` dịch truy vấn cuối sang tiếng Anh nếu bước rewrite chưa thực hiện việc đó và corpus cần tiếng Anh.
4. `DocumentRetriever` tìm các đoạn hợp đồng A phù hợp trong vector store.
5. Chat model nhận câu hỏi gốc cùng các đoạn bằng chứng được truy xuất để trả lời.

Khi vận hành, cần kiểm tra query cuối vẫn giữ mã hợp đồng A và phạm vi “điều kiện miễn trừ”. Nếu transformer bỏ mất mã hợp đồng hoặc thay đổi chủ thể từ nhà cung cấp sang khách hàng, kết quả retrieval có thể sai dù câu query nghe tự nhiên.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Transformer nào cũng chạy trên câu hỏi gốc | Transformer sau nhận kết quả của transformer trước trong chuỗi tuần tự |
| Đổi thứ tự không ảnh hưởng kết quả | Các phép biến đổi thường không giao hoán; đầu vào khác nhau tạo kết quả khác nhau |
| Càng nhiều transformer càng tốt | Mỗi bước có thể tăng độ trễ, chi phí và nguy cơ lệch nghĩa |
| Compression và rewrite là một | Compression chủ yếu làm rõ ngữ cảnh hội thoại; rewrite tối ưu cách diễn đạt cho retrieval |
| Dịch query luôn cải thiện tìm kiếm | Embedding đa ngôn ngữ hoặc corpus đa ngôn ngữ có thể không cần dịch |
| Query đã biến đổi thay thế câu hỏi người dùng | Query biến đổi phục vụ retrieval; nên giữ câu hỏi gốc cho hội thoại và trả lời |
| QueryTransformer thực hiện phân quyền | ACL và tenant filter phải được backend thực thi trước khi đưa tài liệu vào context |
| Chuỗi transformer tương đương multi-query | Chuỗi thường tạo một query cuối; multi-query tạo nhiều truy vấn để tăng độ bao phủ |

## 18. Checklist triển khai

- [ ] Đã xác định vấn đề cần giải quyết: ngữ cảnh hội thoại, cách diễn đạt hay khác ngôn ngữ.
- [ ] Đã chọn transformer phù hợp thay vì bật tất cả theo mặc định.
- [ ] Đã thiết kế thứ tự dựa trên dữ liệu đầu vào của từng bước.
- [ ] Đã kiểm tra mỗi transformer nhận kết quả từ bước trước.
- [ ] Đã giữ câu hỏi gốc và lịch sử cần thiết.
- [ ] Đã bảo toàn thực thể, mã định danh, ngày tháng và điều kiện quan trọng.
- [ ] Đã cấu hình ngôn ngữ đích phù hợp với corpus và embedding model.
- [ ] Đã tích hợp chuỗi vào retrieval advisor hoặc luồng điều phối phù hợp với phiên bản Spring AI.
- [ ] Đã có timeout, retry giới hạn và fallback cho từng bước.
- [ ] ACL và tenant filter vẫn được thực thi từ backend, độc lập với query transformation.
- [ ] Đã đo Recall@k, Precision@k, MRR/nDCG, độ trễ, token và chi phí.
- [ ] Log và trace không làm lộ lịch sử hội thoại hoặc nội dung nhạy cảm.

Kết hợp nhiều `QueryTransformer` giúp chuẩn bị câu truy vấn phù hợp hơn trước khi tìm kiếm, nhưng hiệu quả phụ thuộc vào thứ tự và chất lượng của từng phép biến đổi. Một chuỗi thường bắt đầu bằng compression để làm rõ ngữ cảnh, tiếp theo là rewrite để tối ưu truy vấn và cuối cùng là translation nếu corpus yêu cầu ngôn ngữ đích. Hãy giữ câu hỏi gốc, kiểm tra query sau từng bước, tích hợp chuỗi vào retrieval của Spring AI và đánh giá bằng chất lượng truy xuất cùng chi phí thực tế.

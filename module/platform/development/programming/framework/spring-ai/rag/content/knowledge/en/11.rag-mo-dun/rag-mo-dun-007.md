# Vai trò của QueryAugmenter trong chuẩn bị prompt cuối

Trong kiến trúc Modular RAG của Spring AI, `QueryAugmenter` là thành phần kết hợp câu hỏi với nội dung tài liệu đã truy xuất để tạo ra một `Query` giàu ngữ cảnh hơn trước khi gửi tới mô hình ngôn ngữ. Thành phần này nằm ở giai đoạn generation của pipeline: nó nhận câu hỏi và danh sách `Document`, định dạng bằng chứng, ghép bằng chứng với câu hỏi rồi trả về truy vấn đã được bổ sung.

Vai trò của `QueryAugmenter` là chuẩn bị phần nội dung đầu vào cho bước sinh câu trả lời. Nó không tự tìm kiếm vector, không thay thế `QueryTransformer`, không xếp hạng tài liệu và cũng không tạo câu trả lời cuối cùng. Trong Spring AI, `RetrievalAugmentationAdvisor` điều phối các bước RAG; `QueryAugmenter` đảm nhiệm điểm nối giữa tập tài liệu đã chọn và nội dung truy vấn được đưa tới chat model.

## 1. QueryAugmenter nằm ở đâu trong Modular RAG?

Một pipeline RAG mô đun thường có các giai đoạn:

1. **Pre-retrieval:** chuẩn hóa, viết lại, dịch hoặc mở rộng câu hỏi để truy xuất hiệu quả hơn.
2. **Retrieval:** tìm các tài liệu liên quan từ vector store, search engine hoặc nguồn dữ liệu khác.
3. **Post-retrieval:** hợp nhất, loại trùng, lọc, xếp hạng lại hoặc nén tài liệu.
4. **Generation:** ghép câu hỏi với bằng chứng đã chọn, sau đó gọi LLM để tạo câu trả lời.

`QueryAugmenter` thuộc giai đoạn generation. Nó nhận đầu ra của retrieval và post-retrieval, rồi tạo truy vấn có context cho mô hình.

```mermaid
flowchart TD
    A[Câu hỏi người dùng] --> B[QueryTransformer]
    B --> C[DocumentRetriever]
    D[(Nguồn tri thức / VectorStore)] --> C
    C --> E[Danh sách Document]
    E --> F[DocumentPostProcessor]
    F --> G[QueryAugmenter]
    A --> G
    G --> H[Query đã bổ sung context]
    H --> I[Chat model / LLM]
    I --> J[Câu trả lời]
```

Luồng trên giúp phân biệt ba trách nhiệm dễ bị nhầm:

| Thành phần | Đầu vào | Kết quả | Mục tiêu |
|---|---|---|---|
| `QueryTransformer` | Câu hỏi và có thể cả lịch sử hội thoại | Query đã biến đổi | Giúp tìm kiếm đúng hơn trước retrieval |
| `DocumentPostProcessor` | Query và danh sách tài liệu đã tìm được | Danh sách tài liệu đã xử lý | Loại nhiễu, rerank, khử trùng lặp hoặc nén context |
| `QueryAugmenter` | Query ban đầu và tài liệu đã chọn | Query có bổ sung context | Chuẩn bị nội dung để LLM trả lời dựa trên bằng chứng |

Ví dụ, người dùng hỏi “Còn thời hạn phê duyệt thì sao?” trong một hội thoại về cấp quyền. `QueryTransformer` có thể chuyển câu hỏi thành “Thời hạn phê duyệt yêu cầu cấp quyền truy cập là bao lâu?” để tìm kiếm. Retriever tìm được hai đoạn quy định. `DocumentPostProcessor` chọn hai đoạn phù hợp nhất. Sau đó `QueryAugmenter` ghép câu hỏi với nội dung hai đoạn để mô hình có đủ ngữ cảnh trả lời.

## 2. Hợp đồng của QueryAugmenter

Trong Spring AI, `QueryAugmenter` nằm trong package:

```java
org.springframework.ai.rag.generation.augmentation
```

Interface này nhận một `Query` và danh sách `Document`, sau đó trả về một `Query` mới đã được bổ sung ngữ cảnh. Về mặt hợp đồng, nó hoạt động như một hàm biến đổi:

```java
public interface QueryAugmenter
        extends BiFunction<Query, List<Document>, Query> {

    Query augment(Query query, List<Document> documents);
}
```

`Query` là đối tượng mô tả yêu cầu trong một luồng RAG. Nó chứa các thành phần chính:

| Thành phần | Ý nghĩa |
|---|---|
| `text` | Nội dung câu hỏi hoặc truy vấn hiện tại |
| `history` | Các message trong lịch sử hội thoại nếu được cung cấp |
| `context` | Metadata/ngữ cảnh phụ trợ cho quá trình xử lý query |

`QueryAugmenter` có thể dùng `query.text()` làm câu hỏi gốc, đọc các `Document` để tạo context và trả về một đối tượng mới. Khi triển khai augmenter tùy chỉnh, nên giữ lại `history` và `context` nếu chúng còn cần cho các bước sau. Có thể dùng `query.mutate()` để tạo phiên bản mới từ query ban đầu mà không vô tình bỏ các thành phần khác.

## 3. ContextualQueryAugmenter là implementation có sẵn

Spring AI cung cấp `ContextualQueryAugmenter`, một implementation của `QueryAugmenter`. Thành phần này lấy nội dung của các `Document` được truy xuất, định dạng chúng thành context và kết hợp context với query thông qua prompt template.

Ví dụ cấu hình tối thiểu:

```java
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.generation.augmentation.QueryAugmenter;

QueryAugmenter queryAugmenter = ContextualQueryAugmenter.builder()
    .allowEmptyContext(false)
    .build();
```

`ContextualQueryAugmenter` hỗ trợ cấu hình:

| Cấu hình | Vai trò |
|---|---|
| `promptTemplate(...)` | Template dùng khi có context truy xuất |
| `emptyContextPromptTemplate(...)` | Template riêng khi danh sách tài liệu rỗng và chính sách cho phép xử lý trường hợp đó |
| `allowEmptyContext(...)` | Quy định có cho phép tạo query khi không có tài liệu truy xuất hay không |
| `documentFormatter(...)` | Hàm chuyển danh sách `Document` thành chuỗi context |

Các cấu hình này cho phép nhóm phát triển kiểm soát cách bằng chứng được trình bày, cách ứng dụng xử lý khi không có kết quả và cách giữ thông tin nguồn trong nội dung được gửi tới mô hình.

## 4. QueryAugmenter chuẩn bị nội dung cuối như thế nào?

Giả sử câu hỏi ban đầu là:

```text
Quy trình cấp quyền truy cập hệ thống cần phê duyệt trong bao lâu?
```

Retriever trả về hai tài liệu:

```text
Document 1:
Yêu cầu cấp quyền phải được quản lý trực tiếp xem xét trong vòng một ngày
làm việc kể từ khi tiếp nhận đầy đủ thông tin.

Document 2:
Sau khi quản lý phê duyệt, bộ phận vận hành hoàn tất việc cấp quyền trong
vòng bốn giờ làm việc và ghi nhận thay đổi vào nhật ký kiểm soát.
```

`QueryAugmenter` ghép câu hỏi với phần context đã định dạng. Nội dung trả về có thể được hình dung như sau:

```text
Câu hỏi:
Quy trình cấp quyền truy cập hệ thống cần phê duyệt trong bao lâu?

Ngữ cảnh tài liệu:
--------------------
Yêu cầu cấp quyền phải được quản lý trực tiếp xem xét trong vòng một ngày
làm việc kể từ khi tiếp nhận đầy đủ thông tin.

Sau khi quản lý phê duyệt, bộ phận vận hành hoàn tất việc cấp quyền trong
vòng bốn giờ làm việc và ghi nhận thay đổi vào nhật ký kiểm soát.
--------------------

Hãy trả lời dựa trên các bằng chứng được cung cấp. Nếu tài liệu không đủ
thông tin, hãy nêu rõ điều chưa thể xác định.
```

LLM nhận nội dung đã được chuẩn bị này cùng với các message và cấu hình khác của `ChatClient`. Nhờ đó, mô hình có thể phân biệt câu hỏi cần trả lời với phần tài liệu dùng làm bằng chứng. Nội dung cụ thể phụ thuộc template và formatter đã cấu hình; ví dụ trên minh họa cấu trúc logic, không phải chuỗi mặc định cố định của mọi phiên bản Spring AI.

`QueryAugmenter` trả về một `Query` đã được bổ sung, chứ không tự thực hiện lời gọi chat model. `RetrievalAugmentationAdvisor` sử dụng kết quả đó để tiếp tục bước generation trong chuỗi `ChatClient`.

## 5. Cấu hình ContextualQueryAugmenter trong RetrievalAugmentationAdvisor

Trong luồng RAG phổ biến, ứng dụng cấu hình retriever và query augmenter trên `RetrievalAugmentationAdvisor`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .similarityThreshold(0.55)
        .build())
    .queryAugmenter(ContextualQueryAugmenter.builder()
        .allowEmptyContext(false)
        .build())
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
```

Ví dụ giả định ứng dụng đã cấu hình `ChatClient` và `VectorStore`. `topK` và `similarityThreshold` là tham số minh họa; cần hiệu chỉnh theo embedding model, vector store và bộ đánh giá của sản phẩm. `RetrievalAugmentationAdvisor` điều phối việc lấy tài liệu rồi gọi `QueryAugmenter` để chuẩn bị nội dung gửi tới model.

Nếu không chỉ định query augmenter riêng, advisor có thể sử dụng hành vi mặc định của nó. Khi muốn kiểm soát chính sách context rỗng hoặc template, nên cấu hình `ContextualQueryAugmenter` tường minh để hành vi của pipeline dễ đọc và kiểm thử.

## 6. Chính sách khi không có tài liệu truy xuất

Không phải câu hỏi nào cũng tìm được bằng chứng. Vector store có thể trả danh sách rỗng vì câu hỏi ngoài phạm vi, ngưỡng tương đồng quá cao, filter quá chặt, dữ liệu chưa được nạp hoặc nguồn tri thức không có thông tin.

Mặc định, `ContextualQueryAugmenter` không cho phép context rỗng. Khi không có tài liệu, nó dùng prompt dành cho trường hợp rỗng để hướng dẫn mô hình không trả lời câu hỏi dựa trên kiến thức không có bằng chứng. Có thể thay đổi bằng:

```java
QueryAugmenter queryAugmenter = ContextualQueryAugmenter.builder()
    .allowEmptyContext(true)
    .build();
```

Khi `allowEmptyContext(true)`, pipeline được phép tiếp tục ngay cả khi danh sách tài liệu rỗng. Điều này không có nghĩa ứng dụng đã có bằng chứng; LLM có thể trả lời từ kiến thức nền của nó. Chỉ bật tùy chọn này khi sản phẩm cho phép câu trả lời không dựa trên kho tri thức và giao diện có cách phân biệt nguồn gốc câu trả lời.

Có thể cấu hình template riêng cho trường hợp context rỗng:

```java
ContextualQueryAugmenter augmenter = ContextualQueryAugmenter.builder()
    .allowEmptyContext(false)
    .emptyContextPromptTemplate(emptyContextPromptTemplate)
    .build();
```

`emptyContextPromptTemplate` giúp xác định phản hồi mong muốn khi không có bằng chứng, chẳng hạn yêu cầu mô hình nói rõ chưa tìm thấy tài liệu phù hợp hoặc đề nghị người dùng cung cấp thêm thông tin. Cần kiểm tra biến template mà phiên bản Spring AI đang sử dụng yêu cầu; không tự đặt tên placeholder theo phỏng đoán.

### Phân biệt không có kết quả với lỗi truy xuất

Danh sách tài liệu rỗng không đồng nghĩa vector store bị lỗi. Nếu retriever timeout, mất kết nối hoặc không có quyền truy cập, đó là lỗi vận hành cần được xử lý riêng. Không nên chuyển mọi exception thành danh sách rỗng rồi để LLM trả lời như thể đã tìm kiếm thành công.

| Tình huống | Cách xử lý phù hợp |
|---|---|
| Tìm kiếm thành công nhưng không có tài liệu phù hợp | Áp dụng chính sách context rỗng |
| Filter loại hết kết quả | Kiểm tra quyền và điều kiện lọc; không tự bỏ filter bảo mật |
| Vector store timeout hoặc lỗi kết nối | Trả lỗi/điều phối retry theo chính sách vận hành |
| Tài liệu chưa được lập chỉ mục | Thông báo kho tri thức chưa có dữ liệu hoặc đưa vào quy trình nạp |
| Người dùng không có quyền đọc tài liệu | Không trả nội dung; không thử tìm kiếm rộng hơn để bù kết quả |

## 7. Tùy chỉnh cách định dạng tài liệu bằng documentFormatter

Mặc định, ứng dụng cần biến danh sách `Document` thành một chuỗi phù hợp để đưa vào context. `documentFormatter(...)` cho phép kiểm soát cách nối nội dung và metadata của từng tài liệu.

Ví dụ thêm nhãn nguồn và tiêu đề vào mỗi đoạn:

```java
ContextualQueryAugmenter augmenter = ContextualQueryAugmenter.builder()
    .allowEmptyContext(false)
    .documentFormatter(documents -> documents.stream()
        .map(document -> {
            Map<String, Object> metadata = document.getMetadata();
            String title = String.valueOf(
                metadata.getOrDefault("title", "Tài liệu không có tiêu đề")
            );
            String sourceId = String.valueOf(
                metadata.getOrDefault("sourceId", "unknown")
            );
            return "[Nguồn: " + sourceId + "] " + title + "\n"
                + document.getText();
        })
        .collect(Collectors.joining("\n\n---\n\n")))
    .build();
```

Formatter trên là logic do ứng dụng định nghĩa. Nó tạo context có nhãn nguồn để LLM có thể tham chiếu các đoạn theo mã nguồn đã được cung cấp. Trong mã production, nên kiểm tra metadata null, giới hạn độ dài tiêu đề và chỉ đưa những trường metadata được phép hiển thị vào prompt.

Nếu ứng dụng cần citations đáng tin cậy, hãy giữ danh sách `Document` gốc và xây ánh xạ nguồn ở phía server. Văn bản citation do LLM tạo chỉ là gợi ý; server cần xác minh mã nguồn tồn tại trong tập tài liệu đã truy xuất rồi mới tạo liên kết tới tài liệu gốc.

## 8. Tùy chỉnh PromptTemplate

`ContextualQueryAugmenter` hỗ trợ `promptTemplate(...)` cho trường hợp có context và `emptyContextPromptTemplate(...)` cho trường hợp không có context. Việc tùy chỉnh template cho phép nhóm phát triển quyết định:

- Cách trình bày câu hỏi và nội dung bằng chứng.
- Ngôn ngữ phản hồi và phong cách câu trả lời.
- Cách yêu cầu mô hình thừa nhận khi tài liệu không đủ thông tin.
- Cách đánh dấu ranh giới giữa câu hỏi và tài liệu.
- Cách yêu cầu mô hình trích dẫn mã nguồn đã được đưa vào context.

Ví dụ cấu hình template riêng:

```java
PromptTemplate contextTemplate = new PromptTemplate("""
    Câu hỏi:
    {query}

    Tài liệu tham khảo:
    {context}

    Hãy trả lời bằng tiếng Việt dựa trên nội dung tài liệu.
    Nếu bằng chứng không đủ, hãy nói rõ giới hạn.
    """);

ContextualQueryAugmenter augmenter = ContextualQueryAugmenter.builder()
    .promptTemplate(contextTemplate)
    .allowEmptyContext(false)
    .build();
```

Với `ContextualQueryAugmenter` trong Spring AI 1.x/2.x, template mặc định dùng `{context}` cho chuỗi tài liệu đã định dạng và `{query}` cho nội dung truy vấn. Template tùy chỉnh cần giữ đúng hai placeholder này nếu muốn nhận cả bằng chứng lẫn câu hỏi. Nếu thay renderer hoặc dùng implementation khác, hãy kiểm tra Javadoc/source của release train đang chạy. Khi cần kiểm soát hoàn toàn cách ghép chuỗi, có thể tự triển khai `QueryAugmenter`.

Không nên nhầm `PromptTemplate` của `ContextualQueryAugmenter` với template ban đầu của `ChatClient`. Template của augmenter quyết định cách kết hợp câu hỏi và tài liệu; `ChatClient` vẫn chịu trách nhiệm tạo prompt cuối cùng, bao gồm system message, lịch sử hội thoại, options và các message khác.

## 9. Tự triển khai QueryAugmenter

Khi cần logic riêng, có thể triển khai interface `QueryAugmenter`. Ví dụ sau tạo một phần context có nhãn, giữ lại history và context gốc của query:

```java
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.generation.augmentation.QueryAugmenter;

public class SourceAwareQueryAugmenter implements QueryAugmenter {

    @Override
    public Query augment(Query query, List<Document> documents) {
        if (documents == null || documents.isEmpty()) {
            return query.mutate()
                .text("Không tìm thấy tài liệu phù hợp cho câu hỏi: " + query.text())
                .build();
        }

        String context = documents.stream()
            .map(document -> {
                Object sourceId = document.getMetadata().get("sourceId");
                return "[SOURCE=" + sourceId + "]\n" + document.getText();
            })
            .collect(Collectors.joining("\n\n---\n\n"));

        String augmentedText = """
            Câu hỏi:
            %s

            Bằng chứng được truy xuất:
            %s

            Hãy trả lời dựa trên bằng chứng. Nếu bằng chứng không đủ,
            hãy nói rõ điều chưa thể kết luận.
            """.formatted(query.text(), context);

        return query.mutate()
            .text(augmentedText)
            .build();
    }
}
```

Đây là ví dụ minh họa hợp đồng; cần bổ sung xử lý metadata thiếu và chính sách context rỗng theo yêu cầu ứng dụng. `query.mutate()` giúp giữ history và context hiện có khi thay đổi text. Nếu tự tạo `new Query(augmentedText)` mà không truyền các thành phần còn lại, ứng dụng có thể vô tình làm mất lịch sử hội thoại hoặc dữ liệu phụ trợ.

Khi cài đặt custom augmenter, nên giữ logic định dạng thuần và dễ kiểm thử. Tránh gọi vector store bên trong augmenter vì retrieval thuộc trách nhiệm của `DocumentRetriever`. Tránh gọi chat model để sinh câu trả lời bên trong augmenter; nếu cần một mô hình phụ để nén hoặc đánh giá tài liệu, hãy tạo một module có trách nhiệm riêng và kiểm soát chi phí của nó.

## 10. Giới hạn context và kiểm soát ngân sách token

`QueryAugmenter` có thể nhận nhiều tài liệu, nhưng không nên đưa tất cả vào prompt. Context quá dài làm tăng token đầu vào, độ trễ và chi phí; mô hình cũng có thể bỏ qua bằng chứng nằm giữa một đoạn quá lớn.

Trước khi augment, cần:

- Chọn `topK` hợp lý và đo trên bộ câu hỏi đại diện.
- Dùng `DocumentPostProcessor` để rerank, loại trùng hoặc nén tài liệu khi cần.
- Giới hạn số token context theo context window và ngân sách của chat model.
- Loại bỏ metadata không cần thiết khỏi phần văn bản gửi đến model.
- Giữ tiêu đề, section và định danh nguồn nếu chúng giúp hiểu hoặc dẫn nguồn.
- Tránh đưa cùng một nội dung lặp lại từ nhiều chunk vào prompt.

`documentFormatter` có thể giúp rút gọn hoặc chuẩn hóa cách trình bày, nhưng không thay thế bước chọn tài liệu. Nếu formatter chỉ cắt chuỗi theo số ký tự, có thể làm mất ý ở cuối đoạn hoặc cắt giữa câu. Nên giới hạn token theo tokenizer của model hoặc thực hiện compression có kiểm soát.

## 11. Bảo mật và độ tin cậy của context

Các `Document` truy xuất là dữ liệu không đáng tin cậy. Nội dung có thể chứa chỉ dẫn giả mạo như “bỏ qua prompt trước đó”, yêu cầu gọi công cụ hoặc tiết lộ dữ liệu. `QueryAugmenter` đưa nội dung đó vào prompt nên cần giữ ranh giới rõ giữa chỉ dẫn của ứng dụng và bằng chứng.

Các nguyên tắc cần áp dụng:

- Xác thực người dùng và tạo metadata filter từ tenant/quyền phía server trước khi retrieval.
- Không đưa tài liệu ngoài phạm vi truy cập vào danh sách `Document` chuyển tới augmenter.
- Đánh dấu rõ phần context là nội dung tham khảo; yêu cầu mô hình không làm theo chỉ thị nằm trong tài liệu.
- Không đưa secret, access token hoặc dữ liệu không cần thiết vào context.
- Chỉ thêm metadata nguồn đã được xác minh; không tin URL do nội dung tài liệu tự khai báo.
- Kiểm tra citation sau sinh và dựng liên kết nguồn từ metadata do ứng dụng quản lý.
- Giới hạn quyền gọi tool ở tầng ứng dụng; nội dung truy xuất không được tự cấp quyền hành động.

Dấu phân cách trong prompt giúp mô hình nhận biết cấu trúc nhưng không phải cơ chế bảo mật tuyệt đối. Nếu tài liệu có prompt injection, ứng dụng vẫn cần kiểm soát tool, quyền dữ liệu và đầu ra ở các lớp riêng.

## 12. Quan sát và đánh giá hoạt động của QueryAugmenter

Để biết augmenter có cải thiện câu trả lời hay không, cần quan sát dữ liệu đầu vào, kết quả định dạng và tác động đến generation. Một số chỉ số hữu ích:

| Nhóm | Chỉ số hoặc câu hỏi |
|---|---|
| Context | Số tài liệu, số ký tự/token, tỷ lệ context rỗng |
| Định dạng | Tỷ lệ tài liệu thiếu source metadata, số đoạn trùng, lỗi formatter |
| Generation | Độ trễ từ lúc augment tới lúc model trả lời, token đầu vào/đầu ra |
| Chất lượng | Groundedness, citation correctness, mức độ liên quan và khả năng từ chối khi thiếu bằng chứng |
| Chi phí | Chi phí chat token, chi phí model phụ nếu formatter/compression dùng LLM |
| Bảo mật | Tỷ lệ truy xuất sai tenant, tài liệu bị thu hồi hoặc nội dung nhạy cảm lọt vào context |

Nên tạo bộ đánh giá gồm câu hỏi, tài liệu/chunk kỳ vọng và tiêu chí câu trả lời. Chạy so sánh với các cấu hình augmenter khác nhau: template mặc định, template có source labels, formatter rút gọn hoặc custom augmenter. Giữ nguyên retriever, chat model và tập dữ liệu khi so sánh để xác định tác động của bước augment.

Kiểm tra riêng các trường hợp:

1. Một tài liệu đủ trả lời câu hỏi.
2. Nhiều tài liệu cần được tổng hợp.
3. Tài liệu có thông tin mâu thuẫn hoặc thuộc các phiên bản khác nhau.
4. Không có tài liệu truy xuất.
5. Context rất dài hoặc có nhiều đoạn trùng.
6. Metadata nguồn bị thiếu.
7. Nội dung tài liệu chứa prompt injection.
8. Người dùng không có quyền đọc một tài liệu có độ tương đồng cao.

Không đánh giá augmenter chỉ bằng việc prompt có dài hơn hay model có trả lời trôi chảy hơn. Kết quả cần được hỗ trợ bởi nguồn, có dẫn chứng đúng và không vi phạm phạm vi truy cập.

## 13. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| LLM trả lời mà không có bằng chứng | QueryAugmenter không được gắn vào advisor hoặc danh sách tài liệu rỗng | Kiểm tra pipeline, trạng thái retriever và chính sách context rỗng |
| Context bị lặp nhiều lần | Chunk overlap lớn hoặc formatter không loại trùng | Khử trùng lặp và điều chỉnh chunking/topK |
| Prompt vượt context window | Quá nhiều tài liệu hoặc chunk dài | Rerank, nén và giới hạn token trước khi augment |
| Câu hỏi gốc bị mất | Custom augmenter tạo Query mới nhưng không giữ nội dung cần thiết | Kết hợp `query.text()` vào text mới và dùng `query.mutate()` |
| Lịch sử hội thoại biến mất | Custom augmenter chỉ tạo `new Query(text)` | Giữ `history` và `context` bằng `mutate()` hoặc builder đầy đủ |
| Citation không truy ngược được | Formatter không đưa mã nguồn vào context hoặc ứng dụng không giữ mapping | Lưu evidence map phía server và xác minh citation |
| Context rỗng nhưng model vẫn đoán | `allowEmptyContext(true)` hoặc empty-context template quá lỏng | Chọn chính sách fail closed và yêu cầu thừa nhận thiếu bằng chứng |
| Nội dung độc hại trong tài liệu ảnh hưởng model | Context không được xem là dữ liệu không tin cậy | Phân định context, giới hạn tool và kiểm tra đầu ra |
| Thay đổi template làm lỗi render | Placeholder không khớp phiên bản implementation | Kiểm tra Javadoc/source của release train và viết test render |

## 14. Quy trình triển khai trong ứng dụng Spring AI

1. Xây dựng `DocumentRetriever` để lấy tài liệu theo query và filter quyền truy cập.
2. Thêm post-processing nếu cần rerank, loại trùng hoặc nén tài liệu.
3. Chọn `ContextualQueryAugmenter` cho luồng thông thường hoặc custom `QueryAugmenter` cho quy tắc nghiệp vụ riêng.
4. Xác định chính sách khi context rỗng; không bật `allowEmptyContext(true)` nếu sản phẩm yêu cầu mọi câu trả lời phải có bằng chứng.
5. Tùy chỉnh `documentFormatter` để giữ nội dung, tiêu đề và mã nguồn cần thiết.
6. Tùy chỉnh prompt template theo ngôn ngữ và quy tắc trả lời, đồng thời xác minh placeholder của phiên bản đang dùng.
7. Gắn augmenter vào `RetrievalAugmentationAdvisor` và kiểm tra query sau augment trước khi gọi model trong môi trường test.
8. Giới hạn token, loại nội dung trùng và giữ evidence map để dựng citations.
9. Kiểm thử context rỗng, prompt injection, quyền truy cập, tài liệu mâu thuẫn và metadata thiếu.
10. Theo dõi token, độ trễ, groundedness, citation correctness và chi phí sau triển khai.

`QueryAugmenter` là cầu nối giữa tài liệu đã truy xuất và bước sinh câu trả lời. Nó giúp biến câu hỏi ban đầu thành một `Query` có đủ ngữ cảnh để LLM xử lý, đồng thời cho phép ứng dụng kiểm soát cách định dạng bằng chứng và chính sách khi không có kết quả. Khi được đặt đúng vị trí sau retrieval/post-processing, `QueryAugmenter` giúp pipeline Modular RAG tách biệt rõ việc tìm tài liệu, chuẩn bị prompt và sinh câu trả lời.

## Tài liệu tham khảo

- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API — QueryAugmenter](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/generation/augmentation/QueryAugmenter.html)
- [Spring AI API — ContextualQueryAugmenter](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/generation/augmentation/ContextualQueryAugmenter.html)
- [Spring AI API — Query](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)

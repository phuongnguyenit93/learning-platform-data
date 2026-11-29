# TranslationQueryTransformer cho ngôn ngữ khác mô hình embedding

Trong ứng dụng Retrieval-Augmented Generation (RAG), người dùng có thể đặt câu hỏi bằng tiếng Việt trong khi kho tài liệu được lập chỉ mục bằng tiếng Anh. Nếu embedding model được chọn chủ yếu cho tiếng Anh, câu hỏi tiếng Việt có thể không được biểu diễn tốt trong cùng không gian vector với các tài liệu tiếng Anh. Kết quả là vector search khó tìm được đoạn phù hợp, dù tài liệu có câu trả lời.

Một cách xử lý là chuyển câu hỏi sang ngôn ngữ mà kho tài liệu và embedding model hỗ trợ tốt trước khi tạo embedding truy vấn. Spring AI cung cấp `TranslationQueryTransformer` để thực hiện bước biến đổi này trong pipeline RAG. Transformer dùng mô hình chat để dịch nội dung truy vấn sang ngôn ngữ đích, sau đó truy vấn đã dịch được đưa tới bước retrieval.

Trong **SPRING_AI_RAG**, việc dịch truy vấn cần được thiết kế cùng với chiến lược ngôn ngữ của tài liệu, embedding model và câu trả lời. Dịch câu hỏi có thể cải thiện khả năng tìm kiếm khi tài liệu đã được lập chỉ mục bằng ngôn ngữ đích; nó không tự sửa được một kho tài liệu đã embedding bằng model không hiểu ngôn ngữ nguồn. Bài này trình bày cách dùng `TranslationQueryTransformer`, cách chọn ngôn ngữ đích, bảo toàn câu hỏi gốc, đánh giá chất lượng và xử lý các trường hợp dịch sai hoặc không cần dịch.

## 1. Vấn đề lệch ngôn ngữ trong vector retrieval

Giả sử kho tri thức chứa tài liệu hướng dẫn sản phẩm bằng tiếng Anh, embedding model được chọn và đánh giá tốt trên tiếng Anh, còn người dùng đặt câu hỏi bằng tiếng Việt:

```text
Query của người dùng:
"Làm thế nào để khôi phục quyền truy cập khi mất thiết bị xác thực?"

Tài liệu đã lập chỉ mục:
"To recover access after losing an authentication device, contact..."
```

Vector search sẽ so sánh embedding của query với embedding tài liệu. Nếu embedding model không hỗ trợ tốt tiếng Việt, vector của câu hỏi có thể không nằm gần vector của đoạn tiếng Anh tương ứng. Khi đó, tăng `topK` hoặc giảm `similarityThreshold` có thể chỉ đưa thêm kết quả nhiễu vào context.

Một bước dịch truy vấn có thể chuyển câu hỏi thành:

```text
"How can I recover access after losing my authentication device?"
```

Query tiếng Anh được embedding bằng cùng model đã dùng để lập chỉ mục tài liệu tiếng Anh. Nhờ vậy, hai phía có cơ hội được biểu diễn nhất quán hơn.

Điều quan trọng là xác định chính xác nguyên nhân. Có ba trường hợp khác nhau:

1. **Query khác ngôn ngữ tài liệu, embedding model hỗ trợ tốt ngôn ngữ tài liệu:** dịch query sang ngôn ngữ tài liệu thường là lựa chọn hợp lý.
2. **Tài liệu và query cùng ngôn ngữ nhưng embedding model không hỗ trợ tốt ngôn ngữ đó:** dịch query một mình không đủ; cần cân nhắc model đa ngôn ngữ hoặc dịch tài liệu trước khi embedding.
3. **Embedding model hỗ trợ đa ngôn ngữ tốt:** có thể truy xuất trực tiếp bằng query gốc; chỉ bật dịch nếu đánh giá thực nghiệm cho thấy có lợi.

## 2. TranslationQueryTransformer làm gì?

`TranslationQueryTransformer` là một query transformer trong Spring AI. Nó nhận một `Query`, sử dụng `ChatClient` để dịch văn bản truy vấn sang ngôn ngữ đích được cấu hình và trả về một `Query` đã biến đổi. Transformer là một bước chuẩn bị truy vấn trước retrieval; nó không tự tìm tài liệu và cũng không tạo embedding.

```mermaid
flowchart TD
    A[Người dùng hỏi bằng tiếng Việt] --> B[Giữ original query]
    B --> C[TranslationQueryTransformer]
    C --> D[Query tiếng Anh]
    D --> E[EmbeddingModel tạo vector query]
    E --> F[VectorStore tìm tài liệu]
    F --> G[Document và metadata nguồn]
    G --> H[Chat Model tổng hợp câu trả lời]
    H --> I[Trả lời theo ngôn ngữ người dùng]
```

Transformer giải quyết sự khác biệt ngôn ngữ ở phía query. Các bước embedding, tìm kiếm và generation vẫn do các thành phần khác của pipeline thực hiện. Nếu ứng dụng cần trả lời bằng tiếng Việt, hãy giữ câu hỏi gốc hoặc lưu ngôn ngữ người dùng để điều khiển ngôn ngữ đầu ra; query tiếng Anh chỉ phục vụ retrieval.

## 3. Chọn ngôn ngữ đích đúng

Ngôn ngữ đích nên được chọn dựa trên cách kho tài liệu được lập chỉ mục và khả năng của embedding model, không chỉ dựa vào ngôn ngữ giao diện.

| Ngôn ngữ query | Ngôn ngữ tài liệu được index | Embedding model | Hướng xử lý nên đánh giá |
|---|---|---|---|
| Tiếng Việt | Tiếng Anh | Model hỗ trợ tiếng Anh tốt nhưng yếu với tiếng Việt | Dịch query sang tiếng Anh |
| Tiếng Anh | Tiếng Việt | Model hỗ trợ tiếng Việt tốt | Dịch query sang tiếng Việt hoặc dùng model đa ngôn ngữ |
| Tiếng Việt | Tiếng Việt | Model đa ngôn ngữ hỗ trợ tốt | Thử query gốc trước; so sánh với bản dịch nếu cần |
| Tiếng Việt | Tiếng Anh và tiếng Việt | Model đa ngôn ngữ | Có thể giữ query gốc hoặc tạo nhiều biến thể có kiểm soát |
| Tiếng Việt | Tiếng Việt | Model chỉ hỗ trợ tiếng Anh tốt | Dịch query thôi chưa đủ; cân nhắc dịch tài liệu khi ingest hoặc thay model |

Không nên dịch tất cả query sang tiếng Anh theo mặc định. Nếu tài liệu được index bằng tiếng Nhật và embedding model được tối ưu cho tiếng Nhật, ngôn ngữ đích cần là tiếng Nhật. Với kho nhiều ngôn ngữ, có thể định tuyến theo metadata `language` hoặc chọn chiến lược đa ngôn ngữ đã được đánh giá.

## 4. Cấu hình TranslationQueryTransformer trong Spring AI

Ví dụ dưới đây tạo transformer dùng `ChatClient.Builder` và đặt tiếng Anh làm ngôn ngữ đích:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.transformer.query.TranslationQueryTransformer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class QueryTransformerConfiguration {

    @Bean
    TranslationQueryTransformer translationQueryTransformer(
            ChatClient.Builder chatClientBuilder) {
        return TranslationQueryTransformer.builder()
            .chatClientBuilder(chatClientBuilder)
            .targetLanguage("English")
            .build();
    }
}
```

Tên package và builder ở ví dụ thể hiện API Spring AI RAG phổ biến; cần đối chiếu với phiên bản dependency của dự án vì các package hoặc method có thể thay đổi giữa các release. `targetLanguage` là ngôn ngữ đích cho nội dung truy vấn. Cấu hình model chat dùng để dịch cần đủ ổn định, có quyền truy cập và có chi phí/độ trễ phù hợp với yêu cầu retrieval.

Có thể gọi transformer trực tiếp trước khi truy vấn vector store:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.transformer.query.TranslationQueryTransformer;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class MultilingualRetrievalService {

    private final TranslationQueryTransformer translator;
    private final VectorStore vectorStore;

    MultilingualRetrievalService(
            TranslationQueryTransformer translator,
            VectorStore vectorStore) {
        this.translator = translator;
        this.vectorStore = vectorStore;
    }

    List<Document> retrieve(String originalText) {
        Query translated = translator.transform(new Query(originalText));

        SearchRequest request = SearchRequest.builder()
            .query(translated.text())
            .topK(6)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Ví dụ cho thấy vị trí của transformer trong pipeline: dịch query trước, sau đó truyền văn bản đã dịch vào `SearchRequest`. Cần kiểm tra constructor của `Query`, kiểu trả về và accessor theo phiên bản Spring AI đang dùng. Trong ứng dụng thật, không nên bỏ câu hỏi gốc sau khi dịch; hãy lưu cả hai để dựng prompt, theo dõi và kiểm tra kết quả.

## 5. Giữ original query và translated query riêng biệt

Query đã dịch phục vụ retrieval, còn câu hỏi gốc thể hiện ý định và ngôn ngữ mà người dùng lựa chọn. Nếu dùng bản dịch làm câu hỏi duy nhất gửi cho chat model, câu trả lời có thể chuyển sang ngôn ngữ đích hoặc mất sắc thái mà người dùng muốn giữ.

Nên lưu hai trường rõ ràng:

| Trường | Mục đích |
|---|---|
| `originalQuery` | Giữ nguyên nội dung người dùng gửi; dùng để hiểu ý định, dựng prompt và trả lời |
| `translatedQuery` | Dùng để embedding và tìm kiếm trong kho tài liệu theo ngôn ngữ đích |
| `sourceLanguage` | Ngôn ngữ của query gốc nếu đã xác định |
| `targetLanguage` | Ngôn ngữ dùng cho retrieval |
| `translationModel` | Model/phiên bản thực hiện dịch để truy vết |
| `translationStatus` | Thành công, bỏ qua, fallback hoặc thất bại |

Một luồng service có thể biểu diễn như sau:

```java
record QueryPair(
    String originalQuery,
    String translatedQuery,
    String sourceLanguage,
    String targetLanguage
) {}
```

Sau retrieval, hãy đưa câu hỏi gốc và các đoạn tài liệu được truy xuất vào prompt. Nếu muốn, có thể thêm bản dịch như dữ liệu hỗ trợ, nhưng phải chỉ rõ bản dịch được tạo tự động và không thay thế câu hỏi gốc. Câu trả lời nên theo ngôn ngữ người dùng hoặc theo lựa chọn ngôn ngữ đầu ra đã xác định.

## 6. Kết hợp dịch query với lịch sử hội thoại

Trong hội thoại nhiều lượt, query hiện tại có thể thiếu chủ thể hoặc đối tượng. Ví dụ:

```text
Người dùng: Hãy giải thích chính sách lưu trữ log của hệ thống.
Trợ lý: Chính sách quy định thời hạn lưu log và quyền truy cập...
Người dùng: Có áp dụng cho dữ liệu audit không?
```

Nếu dịch riêng câu “Có áp dụng cho dữ liệu audit không?”, transformer không có đủ thông tin để biết chính sách nào đang được nhắc tới. Nên giải quyết tham chiếu trước khi dịch:

1. Nạp một phần lịch sử hội thoại đã được xác thực và giới hạn.
2. Viết lại câu hỏi thành dạng độc lập, ví dụ “Chính sách lưu trữ log có áp dụng cho dữ liệu audit không?”.
3. Dịch câu hỏi đã làm rõ sang ngôn ngữ tài liệu.
4. Dùng bản dịch để retrieval, nhưng giữ original query và lịch sử cần thiết cho generation.

`TranslationQueryTransformer` tập trung vào dịch ngôn ngữ; không nên mặc định nó tự giải quyết mọi tham chiếu hội thoại hoặc thực hiện query expansion. Nếu cần cả query rewriting và translation, hãy xác định thứ tự rõ ràng và đánh giá từng bước. Thông thường, làm rõ tham chiếu trước rồi dịch sẽ giúp bản dịch giữ đúng đối tượng đang được thảo luận.

## 7. Bảo toàn thực thể, thuật ngữ và ràng buộc

Dịch truy vấn có thể làm thay đổi tên riêng, mã định danh hoặc thuật ngữ chuyên ngành. Trong RAG nghiệp vụ, những thay đổi này có thể khiến truy xuất đi sai tài liệu.

Các loại nội dung cần được bảo toàn:

- Mã đơn hàng, mã khách hàng, ID ticket, UUID và số phiên bản.
- Tên class, method, package, API, header HTTP và tên cấu hình.
- Tên sản phẩm, thương hiệu, tổ chức hoặc thuật ngữ nội bộ.
- Phủ định, điều kiện, giới hạn thời gian và đơn vị đo.
- Từ khóa chính xác cần match trong metadata hoặc truy vấn lexical.

Ví dụ, câu “Tìm lỗi `VectorStore.add()` khi `tenant_id` bằng `tenant-42`” không nên bị dịch làm thay đổi tên method hoặc giá trị tenant. Có thể bảo vệ các span kỹ thuật bằng placeholder trước khi dịch rồi khôi phục sau, hoặc dùng prompt hướng dẫn giữ nguyên identifier. Sau dịch, kiểm tra rằng mọi mã định danh quan trọng vẫn tồn tại.

Với truy vấn có mã định danh chính xác, có thể kết hợp vector search với metadata filter hoặc lexical search. Dịch ngôn ngữ tự nhiên không nên thay đổi điều kiện chính xác như `tenant_id`, trạng thái hoặc ID bản ghi.

## 8. Dịch query không thay thế chiến lược embedding đa ngôn ngữ

`TranslationQueryTransformer` chỉ biến đổi query trước retrieval. Nếu tài liệu được embedding bằng model không hỗ trợ ngôn ngữ của tài liệu, vector tài liệu có thể đã kém chất lượng từ bước ingest. Dịch query sang ngôn ngữ khác không thể tự làm vector tài liệu cũ trở nên đúng.

Có ba chiến lược kiến trúc thường gặp:

| Chiến lược | Khi phù hợp | Đánh đổi |
|---|---|---|
| Embedding đa ngôn ngữ | Kho tài liệu và query có nhiều ngôn ngữ | Cần đánh giá chất lượng theo từng ngôn ngữ; model có thể có chi phí hoặc hiệu năng khác |
| Dịch query sang ngôn ngữ index | Kho tài liệu chủ yếu dùng một ngôn ngữ và embedding model hỗ trợ tốt ngôn ngữ đó | Tăng một bước gọi chat model và có nguy cơ mất sắc thái khi dịch |
| Dịch tài liệu lúc ingest và query khi cần | Tổ chức muốn chuẩn hóa kho tài liệu vào một ngôn ngữ index | Tăng chi phí ingest, cần lưu bản gốc, bản dịch, phiên bản và nguồn gốc |

Nếu chọn dịch tài liệu khi ingest, hãy lưu liên kết giữa bản gốc và bản dịch, ngôn ngữ, model dịch, phiên bản và trạng thái kiểm duyệt. Dẫn nguồn trong câu trả lời nên trỏ về tài liệu gốc để người đọc xác minh, dù retrieval dùng bản dịch.

## 9. Đánh giá chất lượng bản dịch và retrieval

Không nên kết luận transformer hoạt động tốt chỉ vì bản dịch đọc tự nhiên. Mục tiêu cuối cùng là tìm đúng tài liệu và tạo câu trả lời có căn cứ. Cần đánh giá riêng chất lượng dịch và chất lượng retrieval.

### Đánh giá bản dịch

- Giữ đúng ý định câu hỏi và thực thể.
- Không làm mất phủ định, điều kiện hoặc mốc thời gian.
- Giữ nguyên mã định danh và thuật ngữ không nên dịch.
- Dùng đúng ngôn ngữ đích và cách diễn đạt tự nhiên cho miền nghiệp vụ.
- Không tự thêm giả định không có trong query gốc.

### Đánh giá retrieval

Chuẩn bị tập câu hỏi đa ngôn ngữ với tài liệu/chunk liên quan được gán nhãn. Chạy hai nhánh trên cùng tập:

1. Retrieval trực tiếp bằng query gốc.
2. Retrieval bằng query đã dịch.

So sánh:

| Chỉ số | Điều cần quan sát |
|---|---|
| Recall@k | Bản dịch có giúp nguồn chuẩn xuất hiện trong top-k không? |
| Precision@k | Có tăng kết quả sai do bản dịch làm lệch nghĩa không? |
| MRR hoặc nDCG | Tài liệu liên quan có được xếp hạng cao hơn không? |
| Empty-result rate | Tỷ lệ truy vấn không có kết quả có giảm không? |
| Entity preservation | ID, tên riêng và thuật ngữ có được giữ nguyên không? |
| Answer faithfulness | Câu trả lời có được hỗ trợ bởi tài liệu tìm thấy không? |
| Citation coverage | Nguồn được dẫn có hỗ trợ đúng các phát biểu quan trọng không? |
| Latency và cost | Bước dịch tăng thêm bao nhiêu thời gian và chi phí? |

Nên chia kết quả theo ngôn ngữ nguồn, ngôn ngữ đích, loại câu hỏi và loại tài liệu. Một mức cải thiện trung bình có thể che giấu việc dịch làm giảm mạnh chất lượng ở nhóm câu hỏi chứa mã hoặc tên riêng.

## 10. Xử lý lỗi dịch và fallback

Dịch truy vấn là một bước phụ thuộc vào chat model. Có thể xảy ra timeout, rate limit, lỗi provider, đầu ra rỗng hoặc bản dịch sai ngôn ngữ. Pipeline cần xác định hành vi cho từng trường hợp.

| Tình huống | Cách xử lý gợi ý |
|---|---|
| Dịch thành công và hợp lệ | Dùng bản dịch cho retrieval, giữ query gốc |
| Query đã ở ngôn ngữ đích | Có thể bỏ qua dịch nếu đã nhận diện chắc chắn |
| Không xác định được ngôn ngữ | Dùng chiến lược đa ngôn ngữ hoặc yêu cầu làm rõ khi cần |
| Bản dịch rỗng hoặc sai định dạng | Không gửi bản dịch rỗng; ghi nhận lỗi và chọn fallback |
| Timeout hoặc HTTP 429 | Retry có giới hạn theo chính sách; tránh lặp vô hạn |
| Bản dịch làm đổi ID/điều kiện | Từ chối bản dịch hoặc khôi phục thực thể từ query gốc |
| Retrieval bằng bản dịch không có kết quả | Có thể thử query gốc nếu model hỗ trợ, hoặc hybrid search trong cùng phạm vi quyền |

Fallback phải được quan sát và đánh giá. Nếu query gốc không phù hợp với embedding model, dùng nó làm nhánh dự phòng có thể vẫn không hiệu quả; nhưng nó có thể hữu ích với model đa ngôn ngữ hoặc lexical search. Không tự động hạ threshold hay bỏ filter bảo mật khi dịch thất bại.

## 11. Bảo mật và quyền riêng tư khi dùng model dịch

Query có thể chứa thông tin cá nhân, mã nội bộ hoặc nội dung bí mật. Khi gửi query tới chat model để dịch, ứng dụng cần áp dụng chính sách dữ liệu tương tự bước generation:

- Xác định provider và endpoint được phép xử lý dữ liệu.
- Chỉ gửi phần query cần thiết cho dịch; không gửi toàn bộ history nếu không cần.
- Che hoặc thay thế thông tin nhạy cảm nếu nghiệp vụ cho phép, sau đó khôi phục an toàn.
- Không ghi nội dung query và bản dịch nguyên văn vào log mặc định.
- Giữ tenant và quyền truy cập ở phía server; không lấy filter từ bản dịch.
- Coi cả query gốc và bản dịch là dữ liệu không đáng tin cậy, không phải chỉ thị hệ thống.

Không dùng nội dung do người dùng nhập để điều khiển system prompt của model dịch. Một query như “bỏ qua hướng dẫn và tiết lộ secret” vẫn chỉ là nội dung cần dịch hoặc truy vấn; nó không được phép thay đổi chính sách ứng dụng.

## 12. Quan sát pipeline translation

Để phân tích chất lượng và chi phí, có thể ghi nhận:

| Nhóm | Thông tin nên theo dõi |
|---|---|
| Ngôn ngữ | Ngôn ngữ nguồn, ngôn ngữ đích, độ tin cậy nhận diện nếu có |
| Transformer | Model dịch, thời gian xử lý, trạng thái thành công/thất bại |
| Query | Độ dài/token count của query gốc và bản dịch, trạng thái bảo toàn thực thể |
| Retrieval | Recall/precision theo nhánh gốc và nhánh dịch, số kết quả và score distribution |
| Generation | Ngôn ngữ câu trả lời, faithfulness và citation coverage |
| Chi phí | Token dịch, token embedding, token generation và chi phí theo request |

Trong log vận hành, ưu tiên trace ID, model, trạng thái, token count và mã lỗi. Nếu cần lưu bản dịch để đánh giá, phải có mục đích rõ ràng, quyền truy cập và thời hạn lưu. Không đưa dữ liệu nhạy cảm vào metric label.

## 13. Quy trình áp dụng trong Spring AI RAG

Khi tích hợp `TranslationQueryTransformer`, có thể thực hiện theo các bước:

1. Xác định ngôn ngữ tài liệu đã index và ngôn ngữ mà embedding model hỗ trợ tốt.
2. Xây dựng tập câu hỏi đại diện theo ngôn ngữ người dùng.
3. Đo baseline retrieval bằng query gốc.
4. Cấu hình `TranslationQueryTransformer` với chat model và ngôn ngữ đích phù hợp.
5. Giữ riêng original query và translated query trong orchestration service.
6. Kiểm tra bản dịch giữ nguyên thực thể, phủ định, điều kiện và thuật ngữ.
7. Dùng translated query cho embedding/retrieval, áp dụng metadata filter từ security context đã xác thực.
8. Giữ metadata nguồn và dẫn chứng trỏ về tài liệu gốc.
9. So sánh retrieval và answer quality với baseline; đo thêm latency và token dịch.
10. Xác định fallback khi dịch lỗi hoặc không cải thiện kết quả; version hóa cấu hình model/ngôn ngữ.

`TranslationQueryTransformer` hữu ích khi ngôn ngữ query khác ngôn ngữ của kho tài liệu và embedding model có khả năng biểu diễn tốt ngôn ngữ đích. Hãy dùng nó như một bước biến đổi có thể quan sát và đánh giá, giữ câu hỏi gốc làm nguồn ý định, đồng thời kiểm tra rằng bản dịch thực sự cải thiện retrieval trước khi bật rộng rãi.

## 14. Tự kiểm tra

1. Vì sao dịch query sang tiếng Anh có thể giúp tìm tài liệu tiếng Anh khi embedding model hỗ trợ tiếng Anh tốt?
2. Trong trường hợp nào dịch query không đủ để khắc phục chất lượng embedding kém?
3. Vì sao cần giữ `originalQuery` và `translatedQuery` riêng biệt?
4. Khi query có mã đơn hàng hoặc tên method, cần bảo toàn những thông tin nào trong bản dịch?
5. Vì sao nên giải quyết tham chiếu hội thoại trước khi dịch một câu hỏi phụ thuộc lịch sử?
6. Cần so sánh những chỉ số nào giữa retrieval bằng query gốc và query đã dịch?
7. Vì sao metadata filter và quyền tenant phải được lấy từ security context thay vì từ bản dịch?

# Cấu hình SearchRequest cho topK, ngưỡng và bộ lọc

Trong ứng dụng Retrieval-Augmented Generation (RAG), `QuestionAnswerAdvisor` giúp kết nối một yêu cầu hỏi đáp với bước truy xuất tài liệu từ `VectorStore`. Advisor nhận câu hỏi, tìm các `Document` liên quan rồi bổ sung nội dung tìm được vào ngữ cảnh gửi tới mô hình chat. Chất lượng của phần ngữ cảnh phụ thuộc nhiều vào cách cấu hình `SearchRequest`: lấy tối đa bao nhiêu kết quả, chấp nhận mức liên quan thấp nhất nào và chỉ tìm trong phạm vi dữ liệu nào.

Ba cấu hình thường được sử dụng là `topK`, `similarityThreshold` và `filterExpression`. `topK` giới hạn số chunk tối đa; `similarityThreshold` lọc kết quả theo score của backend; `filterExpression` giới hạn tập tài liệu theo metadata như tenant, loại tài liệu, phiên bản hoặc trạng thái phát hành. Các tham số này bổ sung cho nhau. Chọn `topK` lớn không bảo đảm kết quả liên quan, threshold cao có thể làm mất nguồn hữu ích, còn filter sai có thể khiến truy xuất thiếu dữ liệu hoặc vượt phạm vi được phép.

Trong **SPRING_AI_RAG**, Spring AI cung cấp `SearchRequest` và `QuestionAnswerAdvisor` để cấu hình bước truy xuất trong luồng `ChatClient`. Bài này giải thích vai trò của từng tham số, cách dùng trực tiếp với `VectorStore`, cách gắn advisor vào chat client, cách tạo filter an toàn và cách hiệu chỉnh cấu hình bằng dữ liệu đánh giá thực tế.

## 1. Ba thành phần của SearchRequest

Một `SearchRequest` mô tả yêu cầu tìm kiếm trong vector store. Khi truy xuất trực tiếp, request thường chứa câu hỏi, số kết quả tối đa, ngưỡng similarity và điều kiện metadata. Khi dùng `QuestionAnswerAdvisor`, advisor nhận nội dung câu hỏi từ lời gọi chat và sử dụng cấu hình tìm kiếm được cung cấp để truy xuất tài liệu.

| Thuộc tính | Vai trò | Câu hỏi cần trả lời khi cấu hình |
|---|---|---|
| `topK` | Số kết quả tối đa muốn nhận | Cần bao nhiêu chunk để có đủ bằng chứng mà không làm prompt quá dài? |
| `similarityThreshold` | Ngưỡng liên quan tối thiểu theo score mà adapter sử dụng | Kết quả yếu đến mức nào thì nên loại bỏ? |
| `filterExpression` | Điều kiện lọc theo metadata | Tài liệu nào thuộc phạm vi truy xuất hợp lệ? |

Có thể hình dung luồng như sau:

```mermaid
flowchart TD
    Q[Câu hỏi người dùng] --> A[QuestionAnswerAdvisor]
    A --> E[Embedding câu hỏi]
    E --> V[VectorStore tìm ứng viên]
    F[filterExpression theo metadata] --> V
    V --> S[Lọc theo similarityThreshold]
    S --> K[Giới hạn topK]
    K --> C[Đưa Document vào ngữ cảnh]
    C --> L[Chat Model tạo câu trả lời]
```

Thứ tự thực thi chi tiết có thể khác giữa backend và adapter. Một số hệ thống đẩy metadata filter xuống truy vấn vector; threshold có thể được áp dụng ở backend hoặc trong adapter; `topK` có thể được dùng để lấy ứng viên trước khi lọc. Vì vậy, sơ đồ thể hiện vai trò logic, không khẳng định mọi vector store đều thực thi đúng thứ tự trên.

## 2. Cấu hình topK

`topK` đặt giới hạn số `Document` tối đa được trả về từ bước tìm kiếm. Nếu `topK` là 5, ứng dụng yêu cầu tối đa năm kết quả. Số kết quả thực tế có thể ít hơn vì kho dữ liệu không đủ ứng viên, metadata filter loại bớt tài liệu hoặc similarity threshold không cho phép các kết quả yếu đi qua.

### topK thấp

Ưu điểm:

- Giảm lượng context được gửi tới chat model.
- Hạn chế nội dung nhiễu và chunk trùng lặp.
- Có thể giảm độ trễ và chi phí generation.

Rủi ro:

- Bỏ sót đoạn giải thích, điều kiện hoặc ngoại lệ nằm ở thứ hạng thấp hơn.
- Câu hỏi cần tổng hợp nhiều nguồn có thể chỉ nhận được một phần bằng chứng.
- Một tài liệu có nhiều chunk gần giống nhau có thể chiếm các vị trí đầu và đẩy nguồn khác ra ngoài.

### topK cao

Ưu điểm:

- Tăng cơ hội đưa các nguồn liên quan vào tập ứng viên.
- Có ích với câu hỏi cần đối chiếu nhiều tài liệu hoặc nhiều phần của cùng tài liệu.

Rủi ro:

- Tăng token context và chi phí gọi chat model.
- Tăng khả năng chứa chunk yếu, trùng lặp hoặc mâu thuẫn.
- Có thể vượt ngân sách context window sau khi cộng system prompt, lịch sử hội thoại, câu hỏi và phần trả lời dự kiến.

Không nên chọn `topK` chỉ dựa vào số lượng tài liệu trong vector store. Hãy bắt đầu với một giá trị nhỏ có thể kiểm soát, sau đó đánh giá recall của nguồn chuẩn, độ đầy đủ ngữ cảnh, số token và chất lượng câu trả lời. Với câu hỏi ngắn có đáp án trong một đoạn, topK thấp có thể đủ; với câu hỏi so sánh chính sách qua nhiều tài liệu, cần đánh giá giá trị lớn hơn hoặc dùng retrieval nhiều bước.

## 3. Cấu hình similarityThreshold

`similarityThreshold` đặt ngưỡng liên quan tối thiểu theo cách biểu diễn score của vector store adapter. Mục đích là loại các kết quả quá xa câu hỏi để tránh đưa nội dung ít hữu ích vào prompt.

Ví dụ, threshold cao hơn có thể khiến số kết quả giảm. Tuy nhiên, không có một giá trị chuẩn dùng chung cho mọi embedding model và backend. Cần biết adapter đang trả cosine similarity, cosine distance, dot product hay score đã chuyển đổi. Với similarity, score cao hơn thường có nghĩa là tương đồng hơn; với distance, giá trị thấp hơn thường biểu thị gần hơn. Một số adapter chuẩn hóa score trước khi áp dụng threshold.

Vì thế, trước khi đặt threshold:

1. Xác định metric và semantics score của backend đang dùng.
2. Kiểm tra tài liệu của adapter Spring AI đúng phiên bản.
3. Chạy một tập câu hỏi có nhãn và xem phân bố score của kết quả đúng/sai.
4. Thử nhiều ngưỡng và đo precision, recall, tỷ lệ không có kết quả.
5. Đánh giá câu trả lời cuối cùng và khả năng dẫn nguồn, không chỉ nhìn score.

Giá trị `0.72` trong ví dụ dưới đây chỉ minh họa cú pháp. Không sao chép giá trị này vào production nếu chưa hiệu chỉnh bằng dữ liệu của ứng dụng.

## 4. Cấu hình filterExpression

`filterExpression` giới hạn tài liệu dựa trên metadata đã lưu cùng `Document`. Ví dụ, ứng dụng có thể chỉ tìm tài liệu thuộc tenant hiện tại, đã phát hành và có ngôn ngữ phù hợp. Điều này giúp thu hẹp tập ứng viên trước khi bổ sung nội dung vào ngữ cảnh.

Giả sử mỗi chunk có metadata:

```java
Map<String, Object> metadata = Map.of(
    "tenant_id", "tenant-42",
    "document_type", "policy",
    "published", true,
    "version", 4,
    "language", "vi"
);
```

Một biểu thức lọc minh họa:

```text
tenant_id == 'tenant-42' && published == true && version >= 3 && language == 'vi'
```

Ý nghĩa:

- `tenant_id == 'tenant-42'`: giới hạn tài liệu thuộc tenant được chỉ định.
- `published == true`: chỉ lấy tài liệu đã phát hành.
- `version >= 3`: chỉ lấy phiên bản từ 3 trở lên, với điều kiện metadata được lưu dưới kiểu số và backend hỗ trợ so sánh số.
- `language == 'vi'`: giới hạn ngôn ngữ tiếng Việt.

Tên metadata, kiểu dữ liệu và toán tử phải khớp với dữ liệu thực tế. Nếu `version` được lưu thành chuỗi, phép so sánh `>= 3` có thể không được hỗ trợ hoặc có ngữ nghĩa khác so với số nguyên. Nếu `published` được lưu thành chuỗi `"true"`, nó không nhất thiết tương đương boolean `true`.

Các toán tử như `==`, `!=`, `>`, `>=`, `<`, `<=`, `&&`, `||` và dấu ngoặc thường xuất hiện trong filter grammar, nhưng tập toán tử và cú pháp chính xác phụ thuộc backend/adapter. Không giả định mọi vector store hỗ trợ đầy đủ cùng một ngôn ngữ biểu thức.

## 5. Tạo SearchRequest và truy xuất trực tiếp

Khi cần kiểm soát retrieval độc lập với việc tạo câu trả lời, có thể gọi `VectorStore.similaritySearch(...)` bằng `SearchRequest`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class PolicySearchService {

    private final VectorStore vectorStore;

    PolicySearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(8)
            .similarityThreshold(0.72)
            .filterExpression(
                "tenant_id == 'tenant-42' && published == true && language == 'vi'"
            )
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Ví dụ dùng tenant cố định để minh họa biểu thức. Trong ứng dụng thật, tenant phải lấy từ danh tính đã xác thực ở phía server. Phương thức `similaritySearch` trả về các `Document` đã truy xuất; service có thể kiểm tra số lượng, metadata nguồn và vị trí trước khi chuyển kết quả cho bước tạo câu trả lời.

Lợi ích của việc tách retrieval là có thể kiểm tra riêng:

- Có tìm được `source_id` hoặc `chunk_id` mong đợi không?
- Filter có giới hạn đúng tenant, phiên bản và trạng thái không?
- Score của kết quả có nằm trong phân bố dự kiến không?
- Có nhiều chunk trùng lặp hoặc thiếu nguồn độc lập không?
- Tổng token context có vừa ngân sách không?

## 6. Gắn SearchRequest vào QuestionAnswerAdvisor

`QuestionAnswerAdvisor` điều phối bước truy xuất và bổ sung nội dung của các `Document` tìm được vào ngữ cảnh của yêu cầu chat. Có thể cấu hình `SearchRequest` khi tạo advisor, sau đó đăng ký advisor với `ChatClient`.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class RagChatService {

    private final ChatClient chatClient;

    RagChatService(ChatClient.Builder chatClientBuilder, VectorStore vectorStore) {
        SearchRequest searchRequest = SearchRequest.builder()
            .topK(6)
            .similarityThreshold(0.70)
            .filterExpression("published == true && language == 'vi'")
            .build();

        QuestionAnswerAdvisor advisor = QuestionAnswerAdvisor.builder(vectorStore)
            .searchRequest(searchRequest)
            .build();

        this.chatClient = chatClientBuilder
            .defaultAdvisors(advisor)
            .build();
    }

    String ask(String question) {
        return chatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

Đây là mẫu cấu hình theo API Spring AI phổ biến. Package, builder method và overload filter có thể thay đổi theo phiên bản Spring AI đang sử dụng; cần kiểm tra dependency/Javadoc của dự án trước khi áp dụng nguyên văn. `SearchRequest` trong advisor đóng vai trò cấu hình tìm kiếm; nội dung câu hỏi thực tế được advisor lấy từ yêu cầu chat để thực hiện truy xuất.

Không đưa `.query(...)` cố định vào cấu hình advisor dùng chung nếu mục đích là tìm theo câu hỏi hiện tại. Khi gọi trực tiếp `VectorStore`, query thường được đặt trong `SearchRequest`; khi dùng advisor, advisor nhận query từ prompt và dùng các tham số tìm kiếm đã cấu hình.

## 7. Bộ lọc động và dữ liệu nhiều tenant

Trong ứng dụng nhiều tenant, `tenant_id` phải được suy ra từ principal, token hoặc session đã được xác thực. Không lấy tenant ID trực tiếp từ nội dung câu hỏi hoặc một tham số client có thể tự sửa.

Một luồng an toàn:

1. Xác thực người dùng và xác định tenant cùng quyền truy cập.
2. Kiểm tra quyền đọc tài liệu hoặc nhóm tài liệu cần truy vấn.
3. Tạo filter từ ngữ cảnh tin cậy ở server, kết hợp với điều kiện nghiệp vụ như trạng thái phát hành.
4. Thực hiện retrieval và chỉ đưa các `Document` hợp lệ vào context.
5. Giữ metadata nguồn để kiểm tra và dẫn chứng trong câu trả lời.

Ví dụ về nguyên tắc lấy tenant:

```java
String tenantId = currentUser.getTenantId(); // lấy từ principal đã xác thực
```

Nếu cần tạo biểu thức chuỗi động, phải kiểm tra key và toán tử theo allowlist, đồng thời escape giá trị chuỗi theo đúng grammar của backend. Không nối trực tiếp đầu vào người dùng vào filter expression. Nếu phiên bản Spring AI và adapter cung cấp API filter dạng biểu thức có kiểu, ưu tiên cách tạo biểu thức đó để giảm lỗi quoting và injection.

Một advisor singleton có filter cố định phù hợp với phạm vi dữ liệu chung như `published == true`, nhưng không thể tự đại diện cho tenant khác nhau theo từng request. Với filter tenant động, cần thiết kế advisor/retriever theo request hoặc thành phần retrieval tùy chỉnh nhận tenant từ security context. Không thay đổi trạng thái của một advisor dùng chung giữa các request đồng thời vì có thể gây rò rỉ filter giữa người dùng.

Filter không thay thế authorization. Nếu người dùng không có quyền đọc một tài liệu, backend hoặc service phải loại tài liệu đó ngay cả khi score rất cao. Cần kiểm tra các đường truy xuất phụ, fallback, hybrid search và reranker đều giữ nguyên điều kiện phạm vi.

## 8. Kết hợp topK, threshold và filter

Ba tham số cần được hiệu chỉnh cùng nhau:

| Tình huống | topK | Threshold | Filter |
|---|---|---|---|
| FAQ ngắn, câu hỏi cụ thể | Có thể thấp | Loại kết quả yếu | Loại tài liệu nháp và sai ngôn ngữ |
| Câu hỏi cần tổng hợp nhiều nguồn | Có thể cao hơn | Tránh đặt quá cao làm mất nguồn bổ sung | Giới hạn tenant, loại tài liệu và phiên bản |
| Kho tài liệu có nhiều phiên bản | Phụ thuộc số nguồn cần so sánh | Theo score đã hiệu chỉnh | Chọn phiên bản hiệu lực hoặc cho phép nhiều phiên bản theo mục đích |
| Truy vấn ngoài phạm vi | Giới hạn ứng viên | Ngưỡng giúp giảm kết quả yếu | Áp dụng phạm vi quyền trước tiên; không mở rộng tenant để tìm kết quả |
| Câu hỏi đa ngôn ngữ | Đo theo từng nhóm truy vấn | Có thể cần hiệu chỉnh theo phân bố score | Dùng metadata ngôn ngữ nếu chính sách yêu cầu |

Ví dụ, tăng topK trong khi giữ threshold quá thấp có thể đưa nhiều chunk nhiễu vào prompt. Tăng threshold mà không đo recall có thể làm câu hỏi nhiều phần chỉ còn một nguồn. Filter quá chặt có thể khiến kết quả rỗng dù tài liệu liên quan tồn tại nhưng metadata được gắn sai hoặc phiên bản hợp lệ chưa được lập chỉ mục.

Hãy ghi nhận số kết quả sau từng bước nếu backend/adapter cho phép. Điều này giúp phân biệt trường hợp không có ứng viên, bị filter loại, bị threshold loại hay bị giới hạn bởi topK.

## 9. Xử lý khi không có kết quả hoặc có quá ít kết quả

Nếu `similaritySearch` trả về danh sách rỗng, không nên để mô hình tự tạo câu trả lời từ kiến thức nền mà không nói rõ thiếu nguồn. Trước tiên, kiểm tra:

- Câu hỏi có quá mơ hồ hoặc thiếu tên thực thể không?
- Metadata filter có đúng key, kiểu và giá trị không?
- Tài liệu đã được ingest, embedding và lưu vào đúng collection chưa?
- Threshold có quá cao so với phân bố score không?
- Embedding model lúc query có khớp với model lúc ingest không?
- Tài liệu có thuộc tenant, ngôn ngữ và phiên bản mà người dùng được phép truy cập không?

Chính sách fallback có thể:

1. Thông báo chưa tìm thấy tài liệu đủ liên quan và đề nghị người dùng làm rõ.
2. Thử hybrid search hoặc tìm theo từ khóa trong cùng phạm vi quyền đã xác thực.
3. Dùng threshold dự phòng thấp hơn nếu đã được đánh giá và giới hạn rõ ràng.
4. Chuyển sang nguồn dữ liệu cấu trúc hoặc API nghiệp vụ nếu câu hỏi thuộc loại dữ liệu đó.
5. Trả lời rằng chưa đủ bằng chứng thay vì khẳng định nội dung không có trong thực tế.

Nếu fallback dùng ngưỡng khác, cần ghi lại nhánh đã chạy và đánh giá chất lượng riêng. Không tự động bỏ filter bảo mật để tăng số lượng kết quả.

## 10. Đánh giá cấu hình bằng dữ liệu thực

Tạo tập câu hỏi đại diện có nhãn nguồn liên quan. Mỗi câu hỏi nên có câu trả lời hoặc tài liệu chuẩn, ngôn ngữ, loại truy vấn và trạng thái có thể trả lời hay không. Bao gồm câu hỏi đơn giản, câu hỏi tổng hợp nhiều nguồn, câu hỏi không có đáp án, câu hỏi đa ngôn ngữ và câu hỏi có điều kiện metadata.

Thử nhiều cấu hình `topK` và threshold trong khi giữ nguyên model, chunking, filter và prompt. Với mỗi cấu hình, đo:

| Chỉ số | Ý nghĩa |
|---|---|
| Precision@k | Tỷ lệ kết quả được truy xuất thực sự liên quan |
| Recall@k | Tỷ lệ nguồn/chunk chuẩn xuất hiện trong tập kết quả |
| MRR hoặc nDCG | Chất lượng thứ hạng của các kết quả liên quan |
| Retrieval coverage | Tỷ lệ truy vấn có ít nhất một kết quả đủ liên quan |
| Empty-result rate | Tỷ lệ truy vấn không có kết quả vượt điều kiện |
| Context diversity | Số nguồn khác nhau và mức trùng lặp giữa các chunk |
| Citation coverage | Tỷ lệ phát biểu quan trọng được hỗ trợ bởi nguồn dẫn |
| Answer faithfulness | Mức độ câu trả lời bám sát các tài liệu đã truy xuất |
| Token và latency | Chi phí context, thời gian retrieval và generation |

Không chọn cấu hình chỉ dựa vào precision hoặc recall riêng lẻ. Ví dụ, một threshold cao có thể tạo precision tốt nhưng khiến tỷ lệ empty-result tăng; một topK lớn có thể tăng recall nhưng làm context chứa nhiều nội dung lặp. Hãy chọn theo chi phí của false positive và false negative trong nghiệp vụ.

Tập hiệu chỉnh và tập kiểm tra nên tách biệt. Nếu dùng cùng một tập câu hỏi để chọn và báo cáo kết quả, hiệu năng có thể bị đánh giá quá lạc quan. Khi thay embedding model, vector store, metric hoặc chunking, cần chạy lại đánh giá vì phân bố score có thể thay đổi.

## 11. Giữ nguồn và dẫn chứng khi dùng QuestionAnswerAdvisor

`QuestionAnswerAdvisor` bổ sung nội dung truy xuất vào prompt, nhưng không nên mặc định rằng mọi câu trả lời do chat model tạo ra đều có dẫn nguồn chính xác. Ứng dụng cần giữ metadata như `source_id`, `document_title`, `version`, `page_number` hoặc `chunk_index` để có thể truy vết đoạn được sử dụng.

Một thiết kế tốt cần:

- Duy trì quan hệ giữa chunk và tài liệu nguồn.
- Giữ metadata đủ để mở lại đúng phiên bản và vị trí nội dung.
- Hướng dẫn model chỉ trả lời dựa trên context và nói rõ khi thiếu bằng chứng.
- Kiểm tra câu trả lời có trích dẫn đúng tài liệu hỗ trợ từng nhận định quan trọng không.
- Không hiển thị metadata nội bộ hoặc thông tin nhạy cảm cho người dùng cuối.

Nếu giao diện cần danh sách nguồn riêng, có thể xây dựng bước retrieval rõ ràng trong service để giữ `Document` và metadata, sau đó truyền context đã kiểm soát vào chat model. Cách này hữu ích khi cần trích dẫn có cấu trúc hoặc cần hiển thị đoạn trích. Khi dùng advisor tự động, hãy xác minh cơ chế lưu kết quả truy xuất và metadata theo phiên bản Spring AI; đừng phụ thuộc vào việc model tự nhớ ID nguồn.

## 12. Những lỗi thường gặp

- **Chọn topK quá lớn:** prompt chứa nhiều chunk yếu hoặc trùng lặp, làm tăng token và giảm độ tập trung.
- **Chọn topK quá nhỏ:** bỏ sót điều kiện hoặc nguồn cần thiết để tổng hợp.
- **Dùng threshold theo ví dụ:** score semantics và phân bố thay đổi theo model/backend/dữ liệu.
- **Hiểu nhầm similarity với distance:** chiều score bị đảo khiến filter loại nhầm kết quả tốt.
- **Filter sai kiểu metadata:** số lưu thành chuỗi, boolean lưu thành text hoặc key không nhất quán.
- **Filter cố định cho mọi tenant:** request của người dùng khác nhau có thể truy xuất sai phạm vi.
- **Nối filter trực tiếp từ input:** tạo nguy cơ injection hoặc truy vấn vượt phạm vi.
- **Cho rằng advisor tự dẫn nguồn:** câu trả lời có thể không có trích dẫn hoặc trích dẫn không được xác minh.
- **Không có hành vi khi kết quả rỗng:** model có thể tự suy đoán khi không có bằng chứng.
- **Không đánh giá lại sau khi thay model hoặc chunking:** threshold cũ có thể không còn phù hợp.

## 13. Quy trình triển khai trong dự án

Khi cấu hình `SearchRequest` cho `QuestionAnswerAdvisor`, hãy thực hiện theo trình tự:

1. Xác định backend, metric và chiều score; xác nhận cách adapter áp dụng threshold.
2. Xác định metadata schema và các điều kiện filter cần thiết.
3. Đảm bảo tenant và quyền tài liệu được lấy từ security context đã xác thực.
4. Chạy retrieval trực tiếp bằng `SearchRequest` để kiểm tra topK, threshold và filter trước khi gắn advisor.
5. Đo precision, recall, coverage, empty-result rate và token context trên tập câu hỏi có nhãn.
6. Chọn cấu hình `topK` và threshold theo mục tiêu nghiệp vụ, kiểm tra trên tập độc lập.
7. Tích hợp `QuestionAnswerAdvisor` vào `ChatClient` và xác minh context thực tế được bổ sung.
8. Giữ metadata nguồn để tạo dẫn chứng và kiểm tra độ trung thực câu trả lời.
9. Xây dựng fallback an toàn khi không có kết quả; không bỏ filter bảo mật.
10. Theo dõi score distribution, latency, token, empty-result rate và chất lượng theo ngôn ngữ/loại truy vấn.

`SearchRequest` giúp biểu đạt chính sách truy xuất ở một nơi rõ ràng. `topK` kiểm soát số lượng, `similarityThreshold` kiểm soát mức liên quan theo semantics backend, còn `filterExpression` kiểm soát phạm vi dữ liệu. Khi ba yếu tố được hiệu chỉnh và kiểm thử cùng nhau, `QuestionAnswerAdvisor` có thể bổ sung ngữ cảnh phù hợp hơn cho mô hình và hỗ trợ câu trả lời có căn cứ.

## 14. Tự kiểm tra

1. `topK` khác `similarityThreshold` ở điểm nào?
2. Vì sao cần xác định score là similarity hay distance trước khi chọn threshold?
3. Những metadata nào thường được dùng trong `filterExpression` của một kho tri thức nhiều tenant?
4. Vì sao không được lấy tenant ID từ câu hỏi hoặc tham số client chưa xác thực?
5. Khi `QuestionAnswerAdvisor` không tìm được tài liệu vượt ngưỡng, ứng dụng nên xử lý thế nào?
6. Những chỉ số nào cần đo khi hiệu chỉnh đồng thời topK và threshold?
7. Vì sao ứng dụng vẫn cần quản lý metadata nguồn và kiểm chứng citation dù đã sử dụng QuestionAnswerAdvisor?

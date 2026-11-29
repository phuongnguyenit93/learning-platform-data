# Vị trí của truy xuất vector trong RAG và ranh giới với bước sinh câu trả lời

Trong một ứng dụng RAG (Retrieval-Augmented Generation), truy xuất vector có nhiệm vụ tìm những đoạn tài liệu liên quan đến câu hỏi hiện tại. Kết quả truy xuất được đưa vào ngữ cảnh của mô hình ngôn ngữ lớn (LLM), sau đó LLM mới tạo câu trả lời. Hai bước này phối hợp với nhau nhưng giải quyết hai bài toán khác nhau: **retrieval tìm bằng chứng**, còn **generation diễn giải bằng chứng để trả lời**.

Trong Spring AI, `EmbeddingModel` và `VectorStore` hỗ trợ phần biểu diễn và tìm kiếm dữ liệu theo ngữ nghĩa. Chúng không tự quyết định câu trả lời cuối cùng. Việc hiểu rõ ranh giới này giúp thiết kế pipeline RAG dễ kiểm thử, quan sát và tối ưu hơn.

## 1. Vì sao RAG cần một bước truy xuất?

LLM có kiến thức được học trong quá trình huấn luyện, nhưng kiến thức đó có thể không chứa dữ liệu nội bộ của doanh nghiệp, tài liệu vừa cập nhật hoặc trạng thái nghiệp vụ tại thời điểm người dùng đặt câu hỏi. Nếu chỉ gửi câu hỏi trực tiếp đến LLM, ứng dụng đang yêu cầu mô hình trả lời dựa trên kiến thức sẵn có của nó.

RAG bổ sung dữ liệu bên ngoài vào thời điểm truy vấn. Ứng dụng tìm các đoạn tài liệu có khả năng liên quan, ghép chúng vào prompt và yêu cầu LLM sử dụng phần ngữ cảnh đó để trả lời. Nhờ vậy, câu trả lời có thể dựa trên tài liệu mà ứng dụng quản lý, thay vì chỉ dựa vào tri thức tham số của mô hình.

Một pipeline RAG thường có hai luồng riêng:

- **Luồng chuẩn bị dữ liệu (ingestion):** lấy tài liệu, trích xuất nội dung, chia thành các chunk, tạo embedding và lưu vector cùng metadata vào kho vector.
- **Luồng xử lý câu hỏi (query-time):** nhận câu hỏi, tìm các chunk phù hợp, xây dựng context, gọi LLM và trả câu trả lời.

```mermaid
flowchart TB
    subgraph INGEST[Chuẩn bị dữ liệu]
        A[Tài liệu nguồn] --> B[Trích xuất và làm sạch]
        B --> C[Chia thành chunk]
        C --> D[EmbeddingModel tạo vector]
        D --> E[(VectorStore lưu vector, nội dung và metadata)]
    end

    subgraph QUERY[Truy vấn và sinh câu trả lời]
        Q[Câu hỏi người dùng] --> QE[Embedding câu hỏi]
        QE --> S[VectorStore tìm kiếm tương đồng]
        E -. Dữ liệu đã lập chỉ mục .-> S
        S --> R[Danh sách chunk liên quan]
        R --> P[Ghép context vào prompt]
        Q --> P
        P --> L[LLM sinh câu trả lời]
        L --> O[Câu trả lời]
    end
```

Sơ đồ cho thấy vector retrieval nằm giữa câu hỏi và bước chuẩn bị prompt. Nó cung cấp dữ liệu đầu vào cho generation; nó không phải chính bước generation.

## 2. Truy xuất vector nằm ở đâu trong vòng đời RAG?

### 2.1. Khi lập chỉ mục tài liệu

Ứng dụng thường không lưu cả một tài liệu dài thành một vector duy nhất. Nội dung được chia thành các đoạn nhỏ (chunk) để mỗi vector đại diện cho một phần nội dung có chủ đề tương đối tập trung. Mỗi chunk có thể đi kèm metadata như:

- Đường dẫn hoặc mã tài liệu nguồn.
- Trang, tiêu đề hoặc vị trí của đoạn trong tài liệu.
- Loại tài liệu, bộ phận sở hữu hoặc thời điểm cập nhật.
- Mã tenant, phạm vi dữ liệu hoặc thuộc tính dùng để lọc quyền truy cập.

`EmbeddingModel` biến nội dung văn bản của từng chunk thành một vector số. `VectorStore` lưu vector cùng nội dung và metadata cần thiết để có thể tìm lại chunk. Khi nội dung nguồn thay đổi, ứng dụng cần có chiến lược cập nhật hoặc xóa các vector cũ để kết quả tìm kiếm không trộn lẫn dữ liệu lỗi thời.

### 2.2. Khi người dùng đặt câu hỏi

Ứng dụng chuyển câu hỏi thành vector trong cùng không gian embedding với các chunk đã lập chỉ mục. VectorStore so sánh vector truy vấn với các vector được lưu, rồi trả về một số chunk có độ tương đồng phù hợp.

Ví dụ, người dùng hỏi: “Nhân viên có thể yêu cầu hoàn tiền trong trường hợp nào?”. Truy vấn vector có thể tìm được các đoạn trong chính sách hoàn tiền dù tài liệu dùng cách diễn đạt “điều kiện được trả lại khoản thanh toán”. Tìm kiếm theo ngữ nghĩa có thể nhận ra sự gần nhau về ý nghĩa ngay cả khi từ ngữ không trùng khớp hoàn toàn.

Kết quả ở giai đoạn này là các **ứng viên tài liệu**. Ứng dụng vẫn cần kiểm tra metadata, loại bỏ kết quả không được phép truy cập, có thể xếp hạng lại hoặc kết hợp với tìm kiếm từ khóa, rồi mới quyết định nội dung nào được đưa vào prompt.

### 2.3. Khi sinh câu trả lời

Sau khi có các chunk phù hợp, ứng dụng tạo context từ nội dung và thông tin nguồn. Context cùng câu hỏi được gửi đến LLM. LLM sử dụng đầu vào đó để tổng hợp, giải thích hoặc trình bày câu trả lời theo chỉ dẫn của prompt.

LLM không tự động biết rằng một đoạn tài liệu đã bị bỏ sót trong kết quả tìm kiếm. Nếu retrieval trả về tài liệu sai, thiếu hoặc lỗi thời, generation có thể tạo ra câu trả lời kém chất lượng dù mô hình ngôn ngữ hoạt động bình thường. Ngược lại, retrieval tốt cũng không bảo đảm câu trả lời đúng nếu prompt mơ hồ hoặc LLM diễn giải sai bằng chứng.

## 3. Ranh giới trách nhiệm giữa các thành phần Spring AI

| Thành phần | Trách nhiệm chính | Đầu ra hoặc vai trò | Không chịu trách nhiệm thay cho |
|---|---|---|---|
| `EmbeddingModel` | Chuyển văn bản thành vector embedding | Vector biểu diễn câu hỏi hoặc chunk | Lưu trữ, tìm kiếm, kiểm chứng sự thật hoặc sinh câu trả lời |
| `VectorStore` | Lưu và truy xuất các vector cùng dữ liệu liên quan | Danh sách `Document` phù hợp với truy vấn | Diễn giải tài liệu hoặc tạo câu trả lời tự nhiên |
| `Document` | Đóng gói nội dung và metadata của một đơn vị dữ liệu | Nội dung có thể đưa vào context và thông tin nguồn | Xếp hạng chất lượng tri thức hay xác thực quyền truy cập |
| `ChatClient` / LLM | Nhận prompt và sinh nội dung phản hồi | Câu trả lời theo chỉ dẫn và context được cung cấp | Tự bảo đảm rằng context đã đầy đủ hoặc được truy xuất chính xác |

Các vai trò này có thể được kết nối qua những abstraction của Spring AI, nhưng vẫn nên được quan sát và đánh giá riêng.

### `EmbeddingModel`: biểu diễn ý nghĩa thành vector

Embedding là một dãy số mô tả đặc trưng ngữ nghĩa của văn bản trong một không gian vector. Những văn bản có ý nghĩa gần nhau thường có vector gần nhau theo metric mà hệ thống sử dụng. Embedding không phải bản tóm tắt, câu trả lời hay nhãn phân loại có thể đọc trực tiếp.

Spring AI cung cấp abstraction `EmbeddingModel` để ứng dụng làm việc với mô hình embedding mà không phải gắn toàn bộ logic vào một nhà cung cấp cụ thể. Trong một luồng tùy biến, ứng dụng có thể gọi `embed` để tạo vector trực tiếp. Trong luồng dùng `VectorStore`, việc tạo embedding cho tài liệu và câu hỏi thường được adapter của kho vector thực hiện dựa trên `EmbeddingModel` đã cấu hình.

Vector của chunk và vector của câu hỏi phải tương thích về không gian biểu diễn. Vì vậy, cần dùng mô hình embedding phù hợp và nhất quán khi lập chỉ mục và truy vấn. Thay đổi mô hình embedding thường kéo theo việc đánh giá và lập chỉ mục lại dữ liệu; không nên trộn các vector sinh từ những mô hình không tương thích trong cùng một index.

### `VectorStore`: lưu trữ và tìm kiếm

`VectorStore` cung cấp abstraction để thêm tài liệu, xóa tài liệu và tìm kiếm tương đồng. Ứng dụng có thể chuyển sang backend lưu trữ vector khác mà vẫn giữ phần lớn logic nghiệp vụ ở mức abstraction.

Một kết quả tìm kiếm thường được biểu diễn bằng các `Document`. Tùy backend và cách tích hợp, hệ thống có thể cung cấp thêm điểm tương đồng hoặc thông tin khoảng cách. Điểm số này phản ánh mức phù hợp theo cách tính của index; nó không phải xác suất rằng tài liệu đúng, cũng không phải độ tin cậy của câu trả lời cuối cùng.

### `ChatClient` và LLM: tạo câu trả lời từ context

`ChatClient` là API phía ứng dụng để gửi prompt đến mô hình chat. Ở bước RAG, ứng dụng truyền câu hỏi cùng các đoạn tài liệu đã truy xuất vào prompt, kèm hướng dẫn về cách sử dụng nguồn, cách xử lý khi thiếu bằng chứng và định dạng phản hồi.

LLM có thể tổng hợp nhiều đoạn, giải thích thuật ngữ hoặc diễn đạt câu trả lời thân thiện. Tuy nhiên, LLM chỉ nhìn thấy dữ liệu mà ứng dụng gửi vào context và các thông tin khác trong prompt. Nó không thể bù đắp chắc chắn cho một bước truy xuất sai hoặc một tài liệu nguồn chưa được lập chỉ mục.

## 4. Minh họa luồng làm việc với Spring AI

Ví dụ sau minh họa cách thêm chunk vào kho vector và truy xuất tài liệu khi có câu hỏi. `VectorStore` trong ví dụ đã được cấu hình với backend phù hợp và `EmbeddingModel` tương ứng.

### 4.1. Thêm chunk và metadata vào VectorStore

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeIndexer {

    private final VectorStore vectorStore;

    public KnowledgeIndexer(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexRefundPolicy() {
        Document chunk = new Document(
            "Khách hàng có thể yêu cầu hoàn tiền trong vòng 30 ngày "
                + "kể từ ngày thanh toán nếu đáp ứng các điều kiện của chính sách.",
            Map.of(
                "source", "policies/refund-policy.md",
                "section", "Điều kiện hoàn tiền",
                "tenantId", "acme"
            )
        );

        vectorStore.add(List.of(chunk));
    }
}
```

Ở đây, `Document` giữ nội dung chunk và metadata. Khi gọi `add`, tích hợp VectorStore sử dụng cấu hình embedding của nó để biến nội dung thành vector và lưu vào backend. Chi tiết triển khai có thể khác giữa các adapter, nhưng mục tiêu của bước này là tạo index có thể truy xuất về sau.

Trong ứng dụng thực tế, chunk thường được tạo từ parser và splitter trước khi gọi `add`. Metadata nên giữ đủ thông tin để truy vết nguồn và áp dụng bộ lọc. Không nên xem metadata do client gửi lên là căn cứ duy nhất để cấp quyền truy cập.

### 4.2. Tìm các chunk liên quan đến câu hỏi

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeRetriever {

    private final VectorStore vectorStore;

    public KnowledgeRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> retrieve(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .filterExpression("tenantId == 'acme'")
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

`topK(5)` giới hạn số kết quả tối đa mà ứng dụng yêu cầu. Bộ lọc metadata trong ví dụ giới hạn tìm kiếm ở tenant `acme`. Cú pháp filter và các toán tử được hỗ trợ phụ thuộc vào abstraction và backend đang sử dụng. Trong hệ thống nhiều tenant, ứng dụng cần tạo filter từ tenant lấy ở ngữ cảnh đã xác thực, dùng cách biểu diễn/escape được backend hỗ trợ và không ghép trực tiếp dữ liệu tùy ý từ người dùng vào biểu thức filter.

Có thể thêm `similarityThreshold(...)` để loại kết quả dưới một ngưỡng. Ngưỡng phù hợp phải được xác định bằng dữ liệu đánh giá của ứng dụng. Không có một giá trị cố định áp dụng tốt cho mọi embedding model, metric, backend và loại câu hỏi.

### 4.3. Đưa kết quả truy xuất vào bước sinh câu trả lời

```java
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.document.Document;

public class RagAnswerService {

    private final KnowledgeRetriever retriever;
    private final ChatClient chatClient;

    public RagAnswerService(
        KnowledgeRetriever retriever,
        ChatClient chatClient
    ) {
        this.retriever = retriever;
        this.chatClient = chatClient;
    }

    public String answer(String question) {
        List<Document> documents = retriever.retrieve(question);

        if (documents.isEmpty()) {
            return "Tôi chưa tìm thấy tài liệu phù hợp để trả lời câu hỏi này.";
        }

        String context = documents.stream()
            .map(Document::getText)
            .collect(Collectors.joining("\n\n---\n\n"));

        String prompt = """
            Hãy trả lời câu hỏi dựa trên các tài liệu được cung cấp.
            Nếu tài liệu không đủ bằng chứng, hãy nói rõ điều còn thiếu.
            Không tự tạo ra chính sách, con số hoặc sự kiện không có trong tài liệu.

            Tài liệu tham khảo:
            %s

            Câu hỏi:
            %s
            """.formatted(context, question);

        return chatClient.prompt()
            .user(prompt)
            .call()
            .content();
    }
}
```

Đoạn mã thể hiện rõ điểm chuyển giao giữa hai giai đoạn: `retriever.retrieve(...)` trả về các tài liệu, còn `chatClient` nhận context đã ghép để tạo câu trả lời. Ví dụ đã xử lý trường hợp không có kết quả; hệ thống thật có thể trả trạng thái “không đủ bằng chứng”, yêu cầu làm rõ câu hỏi hoặc chuyển sang một chiến lược tìm kiếm khác.

Các package và chi tiết cấu hình có thể thay đổi theo phiên bản Spring AI và adapter được chọn. Khi tích hợp vào dự án, cần đối chiếu API với phiên bản dependency đang sử dụng.

## 5. Đọc đúng ý nghĩa của kết quả truy xuất

Vector retrieval trả lời câu hỏi: “Những đoạn nào có vẻ liên quan đến câu hỏi này theo biểu diễn embedding và cấu hình tìm kiếm hiện tại?”. Nó không trực tiếp trả lời các câu hỏi sau:

- Đoạn tài liệu có còn hiệu lực hay đã bị thay thế?
- Nội dung có đúng với thực tế nghiệp vụ hay không?
- Người dùng hiện tại có quyền xem tài liệu đó hay không?
- Các đoạn tìm được đã bao phủ đủ mọi điều kiện cần để trả lời chưa?
- Câu trả lời được LLM tạo ra có suy luận chính xác từ các đoạn đó hay không?

Những câu hỏi này cần được giải quyết bằng quản lý vòng đời tài liệu, kiểm tra quyền, metadata filter, quy tắc nghiệp vụ, reranking, prompt và đánh giá đầu ra. Không nên diễn giải điểm tương đồng thành “độ chắc chắn” của câu trả lời. Một đoạn có điểm cao vẫn có thể sai ngữ cảnh, lỗi thời hoặc không đủ điều kiện để kết luận.

Ví dụ, một câu hỏi về “chính sách hoàn tiền hiện hành” có thể truy xuất một chunk rất giống về ngữ nghĩa từ phiên bản chính sách cũ. Nếu index không lưu hoặc không lọc trạng thái hiệu lực, LLM có thể dùng nhầm nội dung cũ để trả lời. Vấn đề gốc nằm ở dữ liệu và retrieval policy; chỉ yêu cầu LLM “trả lời chính xác hơn” không sửa được index sai.

## 6. Các tham số retrieval ảnh hưởng đến generation như thế nào?

| Quyết định ở retrieval | Tác động đến context | Hệ quả có thể thấy ở generation |
|---|---|---|
| Kích thước chunk | Chunk quá lớn mang theo nhiều nội dung phụ; chunk quá nhỏ có thể mất ngữ cảnh | LLM nhận context nhiễu hoặc thiếu thông tin cần nối kết |
| `topK` | Số lượng chunk được đưa qua bước xử lý tiếp theo | Quá thấp có thể bỏ sót bằng chứng; quá cao có thể làm prompt dài và nhiều nhiễu |
| Similarity threshold | Loại các kết quả có điểm dưới ngưỡng | Quá cao có thể tạo context rỗng; quá thấp có thể đưa thêm tài liệu ít liên quan |
| Metadata filter | Giới hạn tài liệu theo tenant, loại, trạng thái hoặc phạm vi | Lọc sai có thể làm mất bằng chứng; lọc thiếu có thể đưa dữ liệu ngoài phạm vi vào prompt |
| Reranking hoặc hybrid search | Thay đổi thứ tự và tập kết quả cuối | Đặt bằng chứng quan trọng ở vị trí phù hợp hơn, nhưng vẫn cần đánh giá chất lượng |

Các lựa chọn này cần được điều chỉnh cùng dữ liệu thật. Tăng `topK` không phải lúc nào cũng cải thiện câu trả lời: thêm nhiều chunk không liên quan có thể làm LLM khó tập trung vào bằng chứng chính. Tương tự, đặt threshold cao không tự động làm hệ thống đáng tin cậy hơn nếu ngưỡng đó khiến nhiều câu hỏi hợp lệ không còn kết quả.

## 7. Đánh giá retrieval và generation riêng biệt

Vì retrieval và generation có đầu vào, đầu ra và mục tiêu khác nhau, nên cần bộ kiểm tra riêng cho từng bước.

**Với retrieval**, có thể tạo tập câu hỏi tham chiếu cùng các chunk hoặc tài liệu được xem là bằng chứng đúng. Các chỉ số thường dùng gồm:

- **Recall@K:** trong K kết quả đầu, hệ thống tìm được bao nhiêu bằng chứng liên quan đã biết.
- **Precision@K:** tỷ lệ kết quả trong K vị trí đầu thực sự liên quan.
- **MRR hoặc nDCG:** đánh giá thứ hạng của các kết quả phù hợp.
- **Empty-result rate:** tỷ lệ truy vấn không trả về tài liệu.
- **Latency và filter correctness:** thời gian tìm kiếm và khả năng giới hạn đúng phạm vi dữ liệu.

**Với generation**, cần đánh giá câu trả lời có đúng câu hỏi, bám sát tài liệu, trích dẫn đúng nguồn và biết từ chối kết luận khi bằng chứng không đủ hay không. Có thể kiểm tra thủ công theo rubric, dùng bộ dữ liệu đánh giá hoặc kết hợp evaluator tự động với kiểm tra của con người.

**Với toàn bộ ứng dụng RAG**, theo dõi thêm tỷ lệ giải quyết thành công, độ trễ từ đầu đến cuối, số token context và chi phí mỗi truy vấn. Khi câu trả lời sai, cần lưu đủ dấu vết để biết lỗi đến từ chunking, embedding, filter, thứ hạng retrieval, ghép prompt hay generation. Nếu chỉ đo chất lượng câu trả lời cuối cùng, nhóm phát triển sẽ khó xác định thành phần cần sửa.

## 8. Những lỗi thiết kế thường gặp

1. **Dùng embedding model khác nhau giữa lúc lập chỉ mục và truy vấn.** Hai phía có thể tạo vector không tương thích, khiến kết quả tìm kiếm suy giảm hoặc không dùng được. Cần quản lý phiên bản embedding model và kế hoạch re-index khi thay đổi.
2. **Xem một tài liệu dài là một đơn vị truy xuất duy nhất.** Vector của toàn bộ tài liệu có thể làm mờ các chủ đề nhỏ. Cần chọn chiến lược chunking phù hợp và giữ metadata để truy về tài liệu gốc.
3. **Đưa mọi kết quả tìm kiếm thẳng vào prompt.** Kết quả có thể trùng lặp, lỗi thời hoặc ngoài phạm vi. Nên lọc, loại trùng, giới hạn context và cân nhắc reranking trước generation.
4. **Dùng similarity score như một xác suất đúng.** Điểm số phụ thuộc model, metric và backend. Cần hiệu chỉnh bằng tập đánh giá thay vì diễn giải trực tiếp thành độ tin cậy.
5. **Bỏ qua quyền truy cập ở tầng retrieval.** Nếu tìm kiếm trước rồi mới lọc sơ sài ở tầng giao diện, context có thể chứa dữ liệu người dùng không được phép xem. Phạm vi tenant và quyền cần được áp dụng ở phía server trong quá trình truy xuất.
6. **Không đồng bộ index với nguồn dữ liệu.** Tài liệu bị sửa hoặc thu hồi nhưng vector cũ vẫn tồn tại có thể khiến câu trả lời dựa trên thông tin không còn hiệu lực. Cần xác định cách cập nhật, xóa và kiểm tra tính nhất quán của index.
7. **Chỉ kiểm tra câu trả lời mẫu mà không kiểm tra retrieval.** Một số câu hỏi có thể tình cờ được LLM trả lời đúng dù tài liệu truy xuất sai. Bộ đánh giá cần xác nhận cả bằng chứng được lấy ra lẫn câu trả lời được sinh.

Khi thiết kế một ứng dụng Spring AI, hãy xem `EmbeddingModel` là lớp biểu diễn văn bản, `VectorStore` là lớp lưu trữ và truy xuất bằng chứng, còn `ChatClient`/LLM là lớp tạo phản hồi dựa trên context. Ranh giới rõ ràng giúp nhóm phát triển thay đổi backend vector, cải thiện chiến lược tìm kiếm hoặc thay mô hình chat mà vẫn có thể xác định chính xác tác động của từng thay đổi.

# Chọn topK và hiểu giới hạn số kết quả trả về

Trong tìm kiếm tương đồng, topK là số lượng kết quả tối đa mà ứng dụng yêu cầu VectorStore trả về cho một truy vấn. Chọn topK ảnh hưởng trực tiếp đến khả năng tìm đủ tài liệu liên quan, lượng context đưa vào RAG, độ trễ và chi phí xử lý. Một giá trị quá nhỏ có thể bỏ sót bằng chứng; một giá trị quá lớn có thể đưa nhiều đoạn nhiễu hoặc trùng lặp vào bước sinh câu trả lời.

topK là giới hạn yêu cầu ở tầng tìm kiếm, không phải cam kết rằng hệ thống luôn trả đủ số Document đó. Số kết quả thực tế còn phụ thuộc dữ liệu đã lập chỉ mục, metadata filter, similarity threshold, giới hạn của backend, cách thực thi ANN và các giới hạn của dịch vụ. Vì vậy, cần hiểu sự khác nhau giữa số lượng yêu cầu, số ứng viên nội bộ và số Document cuối cùng.

Sau bài học, bạn có thể:

- Giải thích topK và phân biệt nó với tổng số bản ghi trong VectorStore.
- Hiểu vì sao số Document trả về có thể nhỏ hơn topK.
- Chọn K theo mục tiêu truy xuất, độ dài chunk và context budget.
- Cấu hình topK trong SearchRequest của Spring AI.
- Phân biệt số kết quả cuối cùng với số ứng viên dùng cho ANN hoặc reranking.
- Đánh giá lựa chọn K bằng retrieval metrics, latency và chi phí.

## 1. topK có nghĩa là gì?

K là số lượng kết quả tối đa mà ứng dụng muốn nhận sau bước similarity search. Nếu topK bằng 5, hệ thống yêu cầu tối đa năm Document phù hợp nhất theo metric, filter và threshold đang cấu hình.

Ví dụ, kho có 100.000 chunk và truy vấn yêu cầu topK = 5. VectorStore tìm các vector gần query vector rồi trả về tối đa năm Document. Điều đó không có nghĩa kho chỉ tìm trong năm bản ghi, cũng không có nghĩa năm kết quả chắc chắn đều liên quan.

Phân biệt các đại lượng:

| Đại lượng | Ý nghĩa |
|---|---|
| Corpus size | Tổng số vector/Document đã lưu trong kho |
| Requested topK | Số kết quả tối đa ứng dụng yêu cầu |
| Candidate count | Số ứng viên mà thuật toán tìm kiếm hoặc bước reranking xem xét |
| Returned count | Số Document thực tế được trả về |
| Context count | Số Document cuối cùng ứng dụng chọn để đưa vào prompt hoặc bước tiếp theo |

Thông thường, returned count không vượt quá requested topK, nhưng có thể nhỏ hơn. Context count cũng có thể nhỏ hơn returned count vì ứng dụng loại bản sao, gộp chunk, kiểm tra quyền hoặc áp dụng ngân sách token.

## 2. topK trong Spring AI SearchRequest

Với API VectorStore cấp cao, ứng dụng truyền query text và cấu hình số kết quả qua SearchRequest. VectorStore dùng EmbeddingModel đã được cấu hình để tạo query embedding rồi thực hiện similarity search.

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Làm thế nào để cấu hình quyền truy cập theo tenant?")
    .topK(5)
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

Trong ví dụ, topK là 5 nên danh sách trả về có tối đa năm Document. Ứng dụng có thể kiểm tra số kết quả thực tế bằng documents.size().

Có thể kết hợp topK với similarity threshold và metadata filter:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .similarityThreshold(0.72)
    .filterExpression("document_type == 'policy'")
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

Các giá trị 8 và 0.72 chỉ là ví dụ. Filter expression cần dùng cú pháp được VectorStore implementation hỗ trợ. Với ứng dụng nhiều tenant, filter quyền truy cập phải được xây dựng từ security context phía server, không lấy trực tiếp từ nội dung người dùng gửi lên.

### topK không thay thế threshold

topK giới hạn số lượng kết quả. Threshold loại kết quả có điểm tương đồng không đạt ngưỡng theo semantics của implementation. Hai tham số giải quyết hai vấn đề khác nhau:

- topK trả lời: lấy tối đa bao nhiêu kết quả?
- threshold trả lời: kết quả phải đạt mức liên quan tối thiểu nào mới được giữ?

Nếu yêu cầu topK = 10 nhưng chỉ có ba kết quả đạt threshold, hệ thống có thể chỉ trả ba Document. Không nên tự động hạ threshold chỉ để ép danh sách đủ mười phần tử.

### topK không phải phân trang

topK thường yêu cầu tập kết quả đầu tiên có thứ hạng cao nhất. Nó không mặc nhiên cung cấp cơ chế duyệt trang 1, trang 2, trang 3 ổn định như truy vấn quan hệ. Nhiều VectorStore không có pagination tổng quát cho similarity search trong abstraction cấp cao.

Nếu cần duyệt nhiều kết quả, phải kiểm tra API riêng của backend, chiến lược cursor hoặc cơ chế tìm kiếm mở rộng được hỗ trợ. Không nên tăng topK lên một con số rất lớn rồi coi đó là pagination.

## 3. Vì sao số kết quả thực tế có thể nhỏ hơn topK?

Giả sử ứng dụng yêu cầu topK = 10 nhưng chỉ nhận được bốn Document. Có nhiều nguyên nhân hợp lệ:

1. **Kho có ít dữ liệu phù hợp:** collection có ít hơn mười vector hoặc chỉ một số vector đáp ứng điều kiện.
2. **Metadata filter:** sau khi giới hạn tenant, loại tài liệu hoặc trạng thái, số bản ghi còn lại ít hơn K.
3. **Similarity threshold:** chỉ bốn vector đạt ngưỡng điểm đã cấu hình.
4. **Giới hạn backend/dịch vụ:** API, index hoặc deployment có giới hạn số kết quả trong một request.
5. **Tìm kiếm ANN:** thuật toán gần đúng hoặc tham số tìm kiếm có thể không tìm đủ ứng viên sau filter.
6. **Lỗi hoặc dữ liệu không hợp lệ:** một số bản ghi bị bỏ qua, không được đọc đầy đủ hoặc không thuộc collection đang truy vấn.
7. **Hậu xử lý của ứng dụng:** deduplication, giới hạn số chunk mỗi tài liệu hoặc kiểm tra quyền làm giảm số kết quả cuối cùng.

Không nên coi returned count nhỏ hơn topK là lỗi ngay lập tức. Hãy xác định tầng nào đã giảm số lượng.

### Phân biệt các tầng làm giảm kết quả

~~~mermaid
flowchart TD
    A[Corpus đã lập chỉ mục] --> B[Metadata filter]
    B --> C[ANN / nearest-neighbor candidates]
    C --> D[Similarity threshold]
    D --> E[Giới hạn requested topK]
    E --> F[Danh sách Document từ VectorStore]
    F --> G[Dedup, quyền và context budget]
    G --> H[Context cuối cùng]
~~~

Sơ đồ thể hiện các bước logic. Thứ tự thực thi thực tế có thể khác giữa backend. Một số backend lọc metadata trước khi tìm vector, một số dùng post-filter hoặc chiến lược kết hợp. ANN cũng có thể dùng số ứng viên và tham số tìm kiếm riêng.

## 4. Những giới hạn ảnh hưởng đến topK

Không có một giới hạn topK chung áp dụng cho mọi VectorStore. Giới hạn thực tế có thể đến từ:

| Nguồn giới hạn | Điều cần xác minh |
|---|---|
| Spring AI integration | API hỗ trợ topK ra sao, giá trị mặc định và validation trong phiên bản đang dùng |
| VectorStore backend | Số kết quả tối đa cho một truy vấn, kiểu truy vấn và collection |
| Provider API | Giới hạn response, payload hoặc số record trả về |
| ANN index | Số ứng viên, search effort và tham số tìm kiếm |
| Metadata filter | Số bản ghi còn lại sau điều kiện lọc |
| Similarity threshold | Số ứng viên vượt ngưỡng |
| Ứng dụng | Giới hạn nội bộ, context token budget và chính sách hậu xử lý |

Không nên hard-code một con số được cho là giới hạn tối đa của mọi backend. Hãy xác minh theo phiên bản Spring AI, server, SDK, loại index và cấu hình deployment đang chạy.

### 4.1. Giới hạn của ANN search

ANN (Approximate Nearest Neighbor) giảm thời gian tìm kiếm bằng cách xem xét một tập ứng viên thay vì tính chính xác khoảng cách với toàn bộ vector. Các index như HNSW hoặc IVFFlat có tham số điều khiển lượng công việc tìm kiếm.

Ví dụ:

- HNSW có tham số điều khiển số láng giềng khi xây index và mức độ tìm kiếm khi query.
- IVFFlat dùng số cụm được dò trong lúc truy vấn.
- Một số backend có tham số candidate count hoặc fetch count riêng.

Các tham số này ảnh hưởng đến recall của tìm kiếm gần đúng và latency. Chúng không đồng nghĩa với topK cuối cùng. Có thể yêu cầu topK = 10 nhưng hệ thống cần xem xét nhiều ứng viên hơn để tìm được mười kết quả tốt sau filter hoặc reranking.

### 4.2. Filter có thể làm giảm số kết quả

Nếu collection có nhiều dữ liệu nhưng filter chỉ cho phép một tenant hoặc một loại tài liệu, số bản ghi hợp lệ có thể thấp hơn K. Với pre-filter, ANN tìm trong tập đã lọc; với post-filter, backend có thể lấy ứng viên trước rồi mới loại các bản ghi không đạt điều kiện. Post-filter có thể trả ít hơn K dù còn các bản ghi phù hợp trong corpus.

Khi filter chọn lọc mạnh, hãy kiểm tra khả năng pre-filter, index metadata và cơ chế iterative scan hoặc mở rộng candidate set của backend. Không bỏ filter phân quyền để tăng số kết quả.

### 4.3. Threshold có thể loại phần lớn ứng viên

Threshold cao có thể khiến chỉ một vài kết quả được giữ. Điểm số có thể mang ý nghĩa similarity hoặc được chuyển đổi từ distance tùy implementation. Cần hiểu semantics trước khi so sánh điểm và chọn ngưỡng.

Không dùng threshold như một cách thay thế topK. Nếu muốn lấy nhiều kết quả hơn, điều chỉnh K; nếu muốn loại kết quả không liên quan, hiệu chỉnh threshold bằng tập đánh giá.

## 5. Chọn K theo mục tiêu truy xuất

Không có giá trị K tối ưu cho mọi ứng dụng. Hãy bắt đầu từ mục tiêu nghiệp vụ:

| Use case | Hướng chọn K ban đầu | Lý do |
|---|---|---|
| Câu hỏi đơn giản, cần một bằng chứng chính | K nhỏ | Giảm context nhiễu và độ trễ |
| Hỏi đáp cần tổng hợp nhiều tài liệu | K vừa phải | Tăng khả năng tìm đủ bằng chứng |
| Tìm kiếm khám phá cho người dùng | K lớn hơn, có phân trang nếu backend hỗ trợ | Người dùng muốn xem nhiều lựa chọn |
| Retrieval trước reranker | Candidate K lớn hơn final K | Reranker cần đủ ứng viên để sắp xếp |
| RAG có context window hạn chế | K phụ thuộc ngân sách token | Tránh vượt giới hạn prompt |
| Tài liệu có nhiều chunk gần nhau | K cần kết hợp giới hạn theo source | Tránh một tài liệu chiếm hết kết quả |

Các mức K trong bảng chỉ là hướng định tính, không phải cấu hình mặc định. Hãy đo trên dữ liệu của ứng dụng.

### 5.1. K nhỏ

Ưu điểm:

- Ít nội dung phải đọc và xử lý.
- Giảm chi phí token ở bước reranking hoặc sinh câu trả lời.
- Dễ kiểm soát context và latency.

Rủi ro:

- Có thể bỏ sót tài liệu hỗ trợ hoặc ngoại lệ quan trọng.
- Một tài liệu có nhiều chunk tương tự có thể chiếm toàn bộ kết quả.
- Recall giảm nếu câu hỏi cần tổng hợp nhiều nguồn.

### 5.2. K lớn

Ưu điểm:

- Tăng cơ hội tìm thấy tài liệu liên quan ở nhiều nguồn.
- Hữu ích khi retrieval là bước tạo candidate cho reranker.
- Phù hợp với giao diện tìm kiếm cho phép người dùng khám phá nhiều kết quả.

Rủi ro:

- Tăng dữ liệu phải đọc, truyền và xử lý.
- Context có thể chứa nhiều nội dung trùng hoặc ít liên quan.
- Tăng chi phí reranking và token đầu vào cho ChatModel.
- Kết quả kém liên quan có thể làm loãng bằng chứng tốt.

K lớn không tự động cải thiện chất lượng câu trả lời. Nếu retrieval xếp hạng chưa tốt, tăng K có thể đưa thêm nhiễu thay vì thêm bằng chứng.

## 6. Chọn K theo ngân sách context

Trong RAG, số Document không phải yếu tố duy nhất. Mỗi chunk có độ dài khác nhau, nên năm chunk ngắn có thể vừa context nhưng năm chunk dài có thể vượt ngân sách.

Có thể mô hình hóa ngân sách:

    tokens(system) + tokens(question) + tokens(context) + tokens(output reserve)
        <= model context window

Ngân sách context dành cho tài liệu cần trừ phần system prompt, câu hỏi, lịch sử hội thoại, hướng dẫn và vùng dự phòng cho câu trả lời. Vì vậy, topK cần được kết hợp với giới hạn token tổng.

Một chiến lược thực tế:

1. Lấy một tập ứng viên đủ rộng từ VectorStore.
2. Loại bản sao và áp dụng giới hạn theo source nếu cần.
3. Ước lượng token của từng Document.
4. Chọn các Document theo thứ hạng cho đến khi gần chạm context budget.
5. Giữ một phần ngân sách dự phòng cho câu hỏi và câu trả lời.

Ví dụ, nếu mỗi chunk có độ dài khác nhau, không nên giả định topK = 8 luôn tiêu thụ cùng số token. Có thể chọn 3 chunk dài và 5 chunk ngắn trong cùng ngân sách.

### Ví dụ giới hạn context theo token

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.document.Document;

public class ContextSelector {

    public List<Document> select(
            List<Document> rankedDocuments,
            int maxDocuments,
            int contextTokenBudget,
            TokenCounter tokenCounter) {

        List<Document> selected = new ArrayList<>();
        int usedTokens = 0;

        for (Document document : rankedDocuments) {
            if (selected.size() >= maxDocuments) {
                break;
            }

            int documentTokens = tokenCounter.count(document.getText());
            if (documentTokens <= 0) {
                continue;
            }
            if (usedTokens + documentTokens > contextTokenBudget) {
                continue;
            }

            selected.add(document);
            usedTokens += documentTokens;
        }

        return selected;
    }
}

interface TokenCounter {
    int count(String text);
}
~~~

TokenCounter là interface minh họa của ứng dụng. Trong thực tế, nên dùng tokenizer hoặc bộ đếm phù hợp với model sẽ nhận context. Nếu chỉ dùng ước lượng theo ký tự, cần đặt khoảng dự phòng đủ lớn. Ví dụ chọn tuần tự theo thứ hạng; có thể cần chiến lược khác nếu muốn tối ưu độ đa dạng hoặc mức độ liên quan trên mỗi token.

## 7. Phân biệt final topK và candidateK

Nhiều pipeline không đưa trực tiếp tất cả kết quả similarity search vào LLM. Chúng có thêm reranker hoặc bước hậu xử lý.

- **CandidateK:** số ứng viên ban đầu lấy từ VectorStore.
- **FinalK:** số Document giữ lại sau reranking, deduplication, giới hạn theo nguồn và context budget.

Ví dụ, VectorStore lấy 30 ứng viên; reranker xếp hạng lại và ứng dụng chỉ giữ 6 Document. Khi đó candidateK = 30 và finalK = 6. Hai tham số cần được đo riêng.

~~~mermaid
flowchart LR
    A[Query] --> B[VectorStore]
    B --> C[CandidateK documents]
    C --> D[Deduplicate / Reranker]
    D --> E[FinalK documents]
    E --> F[Context budget]
    F --> G[RAG]
~~~

CandidateK quá nhỏ có thể không đưa tài liệu đúng vào danh sách reranker. CandidateK quá lớn làm tăng latency và chi phí reranking. FinalK cần phù hợp với context budget và độ phức tạp của câu hỏi.

Không phải mọi VectorStore hoặc Spring AI integration đều có một tham số candidateK chung trong SearchRequest. Có thể cần cấu hình riêng cho backend ANN hoặc xây một tầng retrieval orchestration. Đừng nhầm candidate count nội bộ của index với topK mà ứng dụng nhận.

## 8. Triển khai cấu hình topK trong Spring

Không nên rải các giá trị topK cố định trong nhiều service. Có thể đưa cấu hình vào properties và giới hạn giá trị theo use case:

~~~yaml
app:
  retrieval:
    default-top-k: 8
    max-top-k: 30
    similarity-threshold: 0.70
~~~

Các giá trị chỉ là ví dụ. max-top-k là giới hạn nội bộ của ứng dụng; nó cần được chọn dựa trên backend, latency, context budget và đánh giá, không phải một giới hạn chung của Spring AI.

Ví dụ service:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class RetrievalService {

    private final VectorStore vectorStore;
    private final RetrievalProperties properties;

    public RetrievalService(
            VectorStore vectorStore,
            RetrievalProperties properties) {
        this.vectorStore = vectorStore;
        this.properties = properties;
    }

    public List<Document> search(String query, int requestedTopK) {
        if (query == null || query.isBlank()) {
            throw new IllegalArgumentException("Query must not be blank");
        }

        if (requestedTopK < 1) {
            throw new IllegalArgumentException("topK must be positive");
        }

        int effectiveTopK = Math.min(
            requestedTopK,
            properties.maxTopK()
        );

        SearchRequest request = SearchRequest.builder()
            .query(query.strip())
            .topK(effectiveTopK)
            .similarityThreshold(properties.similarityThreshold())
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

RetrievalProperties là cấu hình ứng dụng minh họa. Trong triển khai thực tế, cần khai báo và validate properties bằng cơ chế cấu hình của Spring Boot. Nếu requestedTopK lớn hơn maxTopK, service giới hạn về mức nội bộ cho phép và nên ghi nhận requested/effective K để quan sát.

Nếu ứng dụng có nhiều loại truy vấn, có thể định nghĩa profile riêng như FAQ, tra cứu chính sách, tìm kiếm khám phá hoặc RAG tổng hợp. Không nên tăng K cho mọi request chỉ vì một use case cần nhiều bằng chứng.

## 9. Đánh giá topK bằng dữ liệu thực tế

Chọn K bằng cảm tính thường dẫn đến cấu hình không phù hợp. Hãy chuẩn bị tập query đại diện và tài liệu liên quan đã gán nhãn, sau đó chạy cùng tập với nhiều giá trị K.

Các chỉ số hữu ích:

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| Recall@K | Trong K kết quả đầu, tìm được bao nhiêu tài liệu liên quan? |
| Precision@K | Bao nhiêu kết quả trong K thực sự liên quan? |
| MRR | Kết quả liên quan đầu tiên xuất hiện ở vị trí nào? |
| nDCG@K | Các kết quả liên quan có được xếp ở vị trí tốt không? |
| Latency p50/p95 | Tăng K ảnh hưởng thời gian phản hồi thế nào? |
| Context tokens | Tổng token tài liệu được đưa vào bước tiếp theo là bao nhiêu? |
| Cost per query | Chi phí embedding, reranking và sinh câu trả lời thay đổi ra sao? |

Ví dụ thiết kế thí nghiệm:

1. Chọn một tập câu hỏi gồm truy vấn đơn giản, truy vấn nhiều phần và câu hỏi không có đáp án.
2. Giữ nguyên model, chunking, metric, filter và threshold.
3. Chạy K = 3, 5, 8, 12, 20 hoặc các mức phù hợp với hệ thống.
4. Đo Recall@K, Precision@K, MRR, nDCG, latency và token context.
5. Kiểm tra thủ công các trường hợp K lớn trả thêm tài liệu nhiễu hoặc trùng.
6. Chọn điểm cân bằng theo yêu cầu nghiệp vụ và ngân sách vận hành.

Không so sánh các thí nghiệm nếu đồng thời thay model, threshold hoặc chunking mà không ghi nhận. Cần thay một yếu tố mỗi lần để hiểu tác động của K.

### Đánh giá theo loại câu hỏi

Một K cố định có thể không phù hợp với mọi query:

- Câu hỏi tìm một định nghĩa thường chỉ cần ít kết quả.
- Câu hỏi cần so sánh nhiều chính sách có thể cần nhiều nguồn.
- Truy vấn chứa mã lỗi thường cần một số kết quả nhỏ và chính xác.
- Câu hỏi tổng hợp quy trình có thể cần các đoạn từ nhiều tài liệu.
- Câu hỏi không có đáp án cần được trả về danh sách rỗng hoặc thông báo thiếu dữ liệu, không phải tăng K vô hạn.

Có thể dùng routing theo loại câu hỏi để chọn K khác nhau, nhưng cần đánh giá bộ phân loại và giới hạn tối đa để tránh chi phí tăng ngoài dự kiến.

## 10. Quan sát số kết quả trong production

Để hiểu vì sao kết quả ít hơn K, nên ghi nhận các số liệu theo từng request:

- requested_top_k và effective_top_k.
- returned_count từ VectorStore.
- context_count sau hậu xử lý.
- threshold và loại filter đã áp dụng.
- embedding profile, metric và backend/index.
- candidate count nếu backend cung cấp.
- latency của embedding, vector search và reranking.
- số token context và chi phí ước tính.

Không log nội dung câu hỏi, Document hoặc metadata nhạy cảm nếu không cần. Có thể dùng request ID, profile ID và số liệu tổng hợp để điều tra.

Một số tình huống chẩn đoán:

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| returned_count luôn bằng K | Tập dữ liệu đủ lớn, threshold thấp hoặc không có filter chọn lọc | Kiểm tra Precision@K và nhiễu trong topK |
| returned_count thấp bất thường | Filter, threshold, corpus hoặc ANN | So sánh truy vấn không filter trong môi trường kiểm thử được phép; kiểm tra log backend |
| tăng K nhưng Recall không tăng | Tài liệu đúng không nằm trong candidate set hoặc embedding/chunking kém | Kiểm tra embedding profile, ANN recall và dữ liệu ingestion |
| tăng K làm chất lượng câu trả lời giảm | Context có nhiều nhiễu hoặc trùng lặp | Kiểm tra reranking, dedup và token budget |
| latency tăng mạnh theo K | Backend đọc nhiều payload hoặc reranker xử lý quá nhiều ứng viên | Đo riêng search, fetch và reranking |

Không loại bỏ filter bảo mật để phục vụ chẩn đoán trên dữ liệu production. Nếu cần so sánh, dùng dữ liệu thử nghiệm và quyền truy cập được kiểm soát.

## 11. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Cho rằng topK là số kết quả chắc chắn trả về | Hiểu sai khi filter hoặc threshold làm giảm kết quả | Theo dõi requested và returned count |
| Đặt K quá thấp | Bỏ sót bằng chứng | Đo Recall@K và tăng có kiểm soát |
| Đặt K quá cao | Context nhiễu, latency và chi phí tăng | Giới hạn theo use case và token budget |
| Dùng K như pagination | Không duyệt được tập kết quả ổn định | Dùng API pagination/cursor riêng nếu backend hỗ trợ |
| Nhầm candidateK với finalK | Cấu hình reranker và VectorStore không rõ ràng | Định nghĩa và đo riêng hai tham số |
| Tăng K để sửa lỗi embedding | Tăng nhiễu nhưng không tìm được tài liệu đúng | Kiểm tra model, chunking, metric và ANN |
| Giảm threshold để đủ K | Trả thêm kết quả không liên quan | Hiệu chỉnh threshold độc lập |
| Bỏ filter để tăng số kết quả | Có thể truy xuất dữ liệu ngoài quyền | Giữ filter bảo mật ở server |
| Không kiểm soát context tokens | Prompt vượt ngân sách hoặc bị cắt | Chọn Document theo token budget |
| Không đo latency và chi phí | K tối ưu trên dev nhưng quá đắt ở production | Benchmark theo workload thực tế |

## Ghi nhớ

- topK là số Document tối đa được yêu cầu, không phải cam kết số kết quả thực tế.
- returned count có thể nhỏ hơn K do corpus, metadata filter, threshold, backend hoặc ANN.
- topK khác với corpus size, candidate count và số Document cuối cùng đưa vào context.
- Chọn K theo use case, độ dài chunk, context window, latency và chi phí.
- Với reranker, cần phân biệt candidateK và finalK.
- Không dùng topK thay cho pagination và không tăng K để bù cho embedding kém.
- SearchRequest của Spring AI cho phép cấu hình topK cùng threshold và metadata filter.
- Đánh giá bằng Recall@K, Precision@K, MRR, nDCG, latency, token context và cost per query.
- Theo dõi requested_top_k, effective_top_k, returned_count và context_count để chẩn đoán production.

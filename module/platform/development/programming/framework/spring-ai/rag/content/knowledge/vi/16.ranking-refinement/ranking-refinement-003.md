# Tích hợp mô hình reranker qua post-processor phù hợp

Trong Retrieval-Augmented Generation (RAG), vector search thường được dùng để tìm một tập ứng viên có khả năng liên quan đến câu hỏi. Tuy nhiên, độ gần giữa hai embedding không luôn phản ánh việc một đoạn văn có thực sự trả lời câu hỏi hay không. Một đoạn có thể cùng chủ đề nhưng thiếu con số, điều kiện hoặc bước xử lý mà người dùng cần. Reranker đánh giá lại các ứng viên theo truy vấn cụ thể rồi sắp xếp chúng trước khi đưa vào context cho mô hình sinh.

Trong **SPRING_AI_RAG**, điểm tích hợp phù hợp của reranker là giai đoạn post-retrieval. Spring AI cung cấp **DocumentPostProcessor** để nhận truy vấn cùng danh sách Document đã truy xuất và xử lý chúng trước bước tạo context. Một reranker có thể được kết nối qua abstraction này, giúp thay đổi nhà cung cấp hoặc mô hình mà không phải viết lại toàn bộ pipeline.

Bài học tập trung vào cách chọn reranker, kết nối nó qua post-processor, bảo toàn metadata và nguồn, kiểm soát chi phí, xử lý lỗi và đánh giá tác động của bước xếp hạng lại.

## 1. Reranking giải quyết vấn đề nào?

Retriever và reranker thực hiện hai nhiệm vụ khác nhau:

- **Retriever** tìm ứng viên trên một kho dữ liệu lớn. Vector search thường ưu tiên tốc độ và độ bao phủ, lấy một số lượng kết quả có khả năng liên quan.
- **Reranker** xem xét từng ứng viên trong mối quan hệ với câu hỏi cụ thể, chấm điểm hoặc xếp hạng lại để chọn các đoạn hữu ích nhất.

Ví dụ, người dùng hỏi:

~~~text
Khoản chi vượt hạn mức của trưởng phòng phải chuyển cho ai phê duyệt?
~~~

Vector search có thể trả về các đoạn:

| Ứng viên | Nội dung tóm tắt | Mức liên quan theo chủ đề |
|---|---|---|
| D1 | Mô tả vai trò và trách nhiệm của trưởng phòng | Cao |
| D2 | Hạn mức chi phí của trưởng phòng và cấp phê duyệt tiếp theo | Cao |
| D3 | Quy trình lập đề nghị mua hàng | Trung bình |
| D4 | Quy trình thanh toán và hoàn ứng | Trung bình |
| D5 | Quy định phân quyền truy cập hệ thống | Thấp |

D1 có thể rất gần về ngữ nghĩa với câu hỏi vì nhắc đến trưởng phòng, nhưng không chứa câu trả lời về cấp phê duyệt tiếp theo. D2 có thể là bằng chứng trực tiếp hơn dù điểm vector ban đầu thấp hơn D1.

Reranker đánh giá khả năng từng đoạn hỗ trợ câu hỏi, sau đó có thể đưa D2 lên đầu. Mô hình sinh nhận context đã được sắp xếp tốt hơn, giảm khả năng bị phân tán bởi những đoạn chỉ cùng chủ đề.

Reranking không thay thế retrieval. Nếu retriever không đưa được đoạn đúng vào tập ứng viên, reranker không thể xếp hạng một tài liệu mà nó chưa nhận được.

## 2. Phân biệt similarity search và reranking

Vector search và reranking có thể dùng những mô hình và thang điểm khác nhau.

| Tiêu chí | Vector retrieval | Reranking |
|---|---|---|
| Đầu vào | Query vector và vector tài liệu | Câu hỏi cùng nội dung từng ứng viên |
| Phạm vi | Toàn bộ index hoặc một tập lớn | Tập ứng viên đã truy xuất |
| Mục tiêu | Tìm nhanh các ứng viên có khả năng liên quan | Đánh giá mức hữu ích của từng ứng viên với câu hỏi |
| Mô hình thường gặp | Bi-encoder embedding | Cross-encoder, rerank API hoặc decision model |
| Chi phí mỗi request | Thường thấp hơn khi tìm kiếm trên index | Cao hơn vì phải chấm điểm nhiều cặp query-document |
| Kết quả | Tập ứng viên và điểm similarity | Thứ tự mới, điểm rerank hoặc tập đã lọc |

Một bi-encoder tạo embedding cho query và document riêng biệt, vì vậy vector tài liệu có thể được tính trước và lưu trong index. Khi truy vấn, hệ thống chỉ cần tạo embedding cho câu hỏi rồi tìm kiếm gần nhất.

Cross-encoder nhận câu hỏi và nội dung ứng viên cùng lúc. Mô hình có thể xem xét tương tác giữa các token trong hai phần để ước lượng mức liên quan. Đổi lại, nó thường cần xử lý từng cặp query-document và không phù hợp để quét toàn bộ kho dữ liệu lớn trong mỗi request.

Một số dịch vụ cung cấp API rerank chuyên dụng. Chúng nhận query cùng danh sách văn bản và trả về thứ hạng hoặc điểm. Decision model có thể đưa ra câu trả lời có cấu trúc, chẳng hạn xác suất một đoạn có thể trả lời câu hỏi. Các cách triển khai khác nhau nhưng đều có thể được bọc bằng **DocumentPostProcessor**.

Không nên so sánh trực tiếp điểm similarity của vector store với điểm reranker như thể chúng cùng thang đo. Điểm số có ý nghĩa theo mô hình và cách hiệu chỉnh riêng.

## 3. Vị trí của reranker trong pipeline RAG

Reranker nên chạy sau retrieval, khi hệ thống đã có một tập ứng viên đủ rộng, và trước khi dựng context cho mô hình sinh.

~~~text
Câu hỏi người dùng
       |
       v
Xác thực và tạo security context
       |
       v
Biến đổi truy vấn (nếu cần)
       |
       v
Retriever / VectorStore
       |
       v
Tập ứng viên ban đầu (top K rộng)
       |
       v
Lọc ACL và phạm vi dữ liệu
       |
       v
Post-processors
  - lọc nội dung không phù hợp
  - rerank theo query-document
  - chọn top N / giới hạn context
       |
       v
Dựng context và nguồn trích dẫn
       |
       v
LLM tạo câu trả lời
~~~

Thứ tự cụ thể của các post-processor phụ thuộc mục tiêu. Nếu có bộ lọc để phát hiện nội dung không phù hợp hoặc prompt injection, nên chạy bộ lọc trước reranker để nội dung bị đánh dấu không an toàn không được đưa vào prompt đánh giá của reranker.

Bộ lọc ACL phải được áp dụng trước khi gửi nội dung cho bất kỳ mô hình hoặc dịch vụ bên ngoài nào. Reranker có thể nhận văn bản tài liệu; do đó, một đoạn người dùng không có quyền xem cũng không được gửi sang reranker rồi mới lọc ở bước sau.

## 4. DocumentPostProcessor trong Spring AI

Trong kiến trúc Modular RAG, **DocumentPostProcessor** là điểm mở rộng cho bước xử lý tài liệu sau retrieval. Hợp đồng của nó nhận một **Query** và danh sách **Document**, sau đó trả về danh sách Document đã xử lý.

Về khái niệm:

~~~java
public interface DocumentPostProcessor {
    List<Document> process(Query query, List<Document> documents);
}
~~~

Trong Spring AI, interface này cũng tích hợp với **BiFunction<Query, List<Document>, List<Document>>**. Ứng dụng có thể dùng post-processor để:

- Sắp xếp lại Document theo mức liên quan.
- Loại tài liệu không đáp ứng điều kiện.
- Loại nội dung trùng hoặc dư thừa.
- Rút gọn nội dung để giảm nhiễu.
- Giới hạn số Document hoặc lượng context được chuyển sang generation.

Điểm quan trọng là post-processor nhận cả query và các Document. Reranker cần query để đánh giá từng đoạn theo đúng nhu cầu hiện tại. Chỉ sắp xếp theo metadata như ngày cập nhật hoặc độ phổ biến là một kiểu ranking khác; nó không thay thế đánh giá liên quan theo query.

## 5. Chọn loại reranker phù hợp

Không phải mọi reranker đều có cùng đặc tính. Lựa chọn nên dựa trên ngôn ngữ, độ dài chunk, số ứng viên, hạ tầng triển khai, yêu cầu dữ liệu và ngân sách.

| Loại reranker | Cách hoạt động | Phù hợp khi | Điểm cần cân nhắc |
|---|---|---|---|
| Cross-encoder | Đọc query và passage cùng lúc, tạo điểm liên quan | Cần xếp hạng ngữ nghĩa chi tiết | Tốn tài nguyên hơn embedding search; cần kiểm tra giới hạn token |
| Hosted rerank API | Gửi query và danh sách văn bản tới dịch vụ nhà cung cấp | Muốn triển khai nhanh, không tự vận hành model | Chi phí theo request/token, dữ liệu rời khỏi hạ tầng và giới hạn rate |
| Local reranker | Chạy model trên máy chủ hoặc thiết bị của ứng dụng | Cần kiểm soát dữ liệu hoặc tối ưu chi phí ở lưu lượng lớn | Quản lý model, RAM/VRAM, throughput và phiên bản |
| Decision model | Đánh giá một câu hỏi có cấu trúc cho từng passage, ví dụ “đoạn này có trả lời query không?” | Muốn một quyết định có cấu trúc và ngưỡng rõ | Có thể cần một lần gọi cho mỗi ứng viên; kết quả vẫn có sai số |
| Rule-based reranker | Kết hợp độ mới, nguồn, loại tài liệu và quy tắc nghiệp vụ | Có tín hiệu metadata đáng tin cậy | Khó đánh giá ý nghĩa ngữ cảnh nếu chỉ dựa trên metadata |

Có thể kết hợp các tín hiệu. Ví dụ, reranker đánh giá liên quan ngữ nghĩa, sau đó ứng dụng áp dụng quy tắc ưu tiên tài liệu chính thức và phiên bản hiện hành. Cần giữ riêng từng thành phần điểm để biết tài liệu được xếp hạng cao do lý do nào.

Không nên đưa trọng số tùy ý vào một công thức tổng hợp trước khi có tập đánh giá. Nếu kết hợp điểm model, độ mới và authority, cần chuẩn hóa thang điểm và kiểm tra xem việc kết hợp có cải thiện nDCG, citation correctness hoặc chất lượng câu trả lời hay không.

## 6. Tích hợp DecisionDocumentReranker trong Spring AI 2.1

Từ Spring AI 2.1.0, Decision Model API cung cấp cách biểu diễn các quyết định có tập kết quả xác định, như yes/no, lựa chọn hoặc thang điểm. **DecisionDocumentReranker** sử dụng decision model để đánh giá từng Document theo câu hỏi: passage này có thể trả lời query hay không?

Ví dụ cấu hình post-processor:

~~~java
DocumentPostProcessor reranker =
    DecisionDocumentReranker.builder(decisionModel)
        .topK(5)
        .minimumScore(0.45)
        .timeout(Duration.ofSeconds(10))
        .concurrency(4)
        .build();
~~~

Trong ví dụ:

- **decisionModel** là bean DecisionModel được cấu hình từ provider tương ứng.
- **topK(5)** giữ tối đa năm Document sau khi xếp hạng.
- **minimumScore** đặt ngưỡng tối thiểu theo thang điểm mà decision model trả về.
- **timeout** giới hạn thời gian chờ cho công việc đánh giá.
- **concurrency** giới hạn số đánh giá đồng thời theo cấu hình của component.

Giá trị 0.45 chỉ là ví dụ cấu hình, không phải ngưỡng đúng cho mọi model. Cần hiệu chỉnh trên tập câu hỏi và tài liệu thực tế. Một số provider có cách hiệu chỉnh xác suất khác nhau; không mặc định điểm của hai model có thể so sánh trực tiếp.

### Đưa post-processor vào RetrievalAugmentationAdvisor

Ví dụ dưới đây lấy một tập ứng viên rộng hơn rồi dùng reranker chọn các đoạn tốt nhất:

~~~java
@Bean
RetrievalAugmentationAdvisor ragAdvisor(
        VectorStore vectorStore,
        DecisionModel decisionModel) {

    DocumentRetriever retriever =
        VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(20)
            .similarityThreshold(0.50)
            .build();

    DocumentPostProcessor reranker =
        DecisionDocumentReranker.builder(decisionModel)
            .topK(5)
            .build();

    return RetrievalAugmentationAdvisor.builder()
        .documentRetriever(retriever)
        .documentPostProcessors(reranker)
        .build();
}
~~~

Đây là ví dụ cho Spring AI 2.1.0 trở lên, dùng **spring-ai-rag** và một provider có hỗ trợ **DecisionModel**. Cấu hình provider, starter và model cụ thể phụ thuộc môi trường triển khai. Nếu dự án đang ở phiên bản Spring AI cũ hơn, có thể triển khai một **DocumentPostProcessor** tùy chỉnh hoặc dùng adapter tương thích của nhà cung cấp reranker.

### Kết hợp bộ lọc trước reranker

Nếu ứng dụng cần sàng lọc nội dung trước khi gửi passage vào bước đánh giá, có thể nối nhiều post-processor theo thứ tự:

~~~java
return RetrievalAugmentationAdvisor.builder()
    .documentRetriever(retriever)
    .documentPostProcessors(
        DecisionDocumentFilter.builder(decisionModel).build(),
        DecisionDocumentReranker.builder(decisionModel)
            .topK(5)
            .build()
    )
    .build();
~~~

Bộ lọc được thực hiện trước; reranker chỉ đánh giá các Document còn lại. Điều này có thể giảm số lần gọi model và tránh đưa một số nội dung không phù hợp vào prompt đánh giá. ACL và quyền truy cập vẫn cần được thực thi độc lập ở bước retrieval.

## 7. Dùng adapter cho reranker của nhà cung cấp

Nếu nhà cung cấp có API rerank riêng nhưng chưa có post-processor tích hợp sẵn, ứng dụng có thể tạo adapter thực thi **DocumentPostProcessor**. Adapter chịu trách nhiệm chuyển query và danh sách passage sang định dạng provider, nhận thứ hạng trả về, rồi ánh xạ kết quả về các Document ban đầu.

Một contract phía ứng dụng có thể định nghĩa:

~~~java
public interface RerankClient {
    List<RerankResult> rerank(String query, List<String> passages);
}

public record RerankResult(int index, double relevanceScore) {}
~~~

**index** là vị trí passage trong danh sách gửi tới provider. Dùng chỉ số hoặc ID ổn định để ánh xạ kết quả sẽ an toàn hơn việc tìm lại Document theo nội dung đã được chuẩn hóa hoặc cắt ngắn.

Ví dụ adapter minh họa:

~~~java
@Component
public class ProviderRerankPostProcessor
        implements DocumentPostProcessor {

    private final RerankClient rerankClient;
    private final int topK;

    public ProviderRerankPostProcessor(
            RerankClient rerankClient,
            int topK) {
        this.rerankClient = rerankClient;
        this.topK = topK;
    }

    @Override
    public List<Document> process(
            Query query,
            List<Document> documents) {

        if (documents == null || documents.isEmpty()) {
            return List.of();
        }

        List<String> passages = documents.stream()
            .map(Document::getText)
            .toList();

        List<RerankResult> ranked =
            rerankClient.rerank(query.text(), passages);

        return ranked.stream()
            .filter(item -> item.index() >= 0
                         && item.index() < documents.size())
            .sorted(Comparator.comparingDouble(
                RerankResult::relevanceScore).reversed())
            .limit(topK)
            .map(item -> documents.get(item.index()))
            .toList();
    }
}
~~~

**RerankClient**, **RerankResult** và cấu hình **topK** trong ví dụ là contract do ứng dụng định nghĩa, không phải API chuẩn của Spring AI. Mỗi provider có thể trả kết quả theo ID, index hoặc cấu trúc khác; adapter phải ánh xạ theo đúng contract của dịch vụ đó.

Đoạn code minh họa giả định provider trả về đủ các chỉ số hợp lệ cho những passage muốn giữ. Trong production, cần xử lý thêm:

- Kết quả trùng index hoặc index ngoài phạm vi.
- Document không có kết quả chấm điểm.
- Provider timeout, rate limit hoặc lỗi định dạng.
- Điểm không hữu hạn hoặc không hợp lệ.
- Trường hợp provider chỉ trả top N và bỏ các ứng viên còn lại.
- Cách lưu điểm rerank mà không làm mất metadata gốc.

Nếu provider không chấm được một số Document, có thể giữ các Document chưa được chấm ở cuối danh sách, sau các Document đã có điểm. Không tự gán điểm 0 cho trường hợp chưa được đánh giá, vì “điểm thấp” và “không có kết quả” là hai trạng thái khác nhau.

## 8. Giữ nguyên Document, ID và metadata

Một reranker nên thay đổi thứ tự hoặc tập Document, đồng thời giữ nguyên thông tin cần thiết để dựng context và dẫn nguồn.

Các trường thường cần bảo toàn:

- Document ID và chunk ID.
- Nội dung gốc của chunk.
- Document ID nguồn và phiên bản.
- Tên tài liệu, URI, trang, mục hoặc vị trí trích dẫn.
- Tenant, nhóm quyền và metadata ACL.
- Trạng thái hiệu lực, ngày cập nhật và nguồn thẩm quyền.
- Metadata phục vụ audit và truy nguyên.

Nếu provider trả về bản sao nội dung đã cắt ngắn hoặc chuẩn hóa, không nên dùng bản đó làm nội dung trích dẫn. Hãy dùng kết quả rerank để xác định thứ tự rồi lấy lại Document gốc tương ứng theo ID/index.

Có thể lưu điểm rerank vào metadata riêng nếu API Document và adapter của phiên bản đang dùng cho phép cập nhật an toàn. Tránh ghi đè trường **score** đang biểu diễn điểm similarity gốc mà không lưu lại giá trị ban đầu. Có thể dùng hai trường như **retrieval_score** và **rerank_score** để phân biệt.

Một cấu trúc log minh họa:

~~~json
{
  "document_id": "policy-2026-v3",
  "chunk_id": "policy-2026-v3-0012",
  "retrieval_rank": 4,
  "retrieval_score": 0.71,
  "rerank_rank": 1,
  "rerank_score": 0.93,
  "reranker_model": "reranker-model-version"
}
~~~

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Không đưa dữ liệu nhạy cảm hoặc toàn bộ nội dung tài liệu vào log mặc định.

## 9. Chọn số ứng viên đầu vào và số kết quả đầu ra

Reranker không nên nhận toàn bộ kho dữ liệu. Retriever cần tạo candidate pool vừa đủ rộng để có khả năng chứa bằng chứng đúng; reranker sau đó chọn số lượng nhỏ hơn để dựng context.

Ví dụ:

| Tham số | Giá trị minh họa | Ý nghĩa |
|---|---:|---|
| Retriever top K | 20 | Số ứng viên ban đầu |
| Reranker top K | 5 | Số Document giữ lại sau xếp hạng |
| Context token budget | 6.000 | Ngân sách token dành cho các đoạn cuối |
| Concurrency | 4 | Số lượt đánh giá đồng thời |

Các con số cần được thử nghiệm theo dữ liệu và model. Candidate pool quá nhỏ có thể bỏ sót bằng chứng trước khi rerank. Candidate pool quá lớn làm tăng số cặp query-document, chi phí và thời gian.

Không nên chỉ giới hạn theo số Document. Hai chunk có độ dài rất khác nhau; năm chunk dài có thể chiếm nhiều token hơn hai mươi chunk ngắn. Sau rerank, cần thêm bước chọn context theo ngân sách token, đồng thời giữ các đoạn cần thiết để trả lời đủ câu hỏi.

Một chiến lược thường dùng:

1. Retriever lấy top K tương đối rộng.
2. Loại bản ghi ngoài ACL và các kết quả không hợp lệ.
3. Lọc nội dung không an toàn hoặc không liên quan nếu có.
4. Reranker sắp xếp ứng viên theo query.
5. Chọn top N và giới hạn tổng token.
6. Dựng context theo thứ tự và nhóm nguồn phù hợp.

## 10. Hiểu và hiệu chỉnh điểm rerank

Điểm rerank không phải lúc nào cũng là xác suất câu trả lời đúng. Tùy loại model, điểm có thể là logit, similarity đã biến đổi, xác suất, điểm relevance hoặc thứ hạng tương đối.

Cần đọc contract của provider để hiểu:

- Điểm càng cao hay càng thấp biểu thị liên quan hơn?
- Điểm có nằm trong khoảng cố định hay không?
- Điểm có được hiệu chỉnh thành xác suất không?
- Model có trả về thứ hạng hay chỉ điểm?
- Điểm có so sánh được giữa các truy vấn khác nhau không?
- Kết quả có phụ thuộc vào ngôn ngữ hoặc độ dài passage không?

Không nên dùng một threshold cố định cho mọi model. Một ngưỡng 0.5 có thể có ý nghĩa với một model đã hiệu chỉnh xác suất nhưng không có ý nghĩa với model trả về logit hoặc điểm không giới hạn.

Để hiệu chỉnh, tạo tập cặp query-document có nhãn relevance, sau đó đo precision/recall hoặc các metric xếp hạng ở nhiều ngưỡng. Nếu mục tiêu là giữ đúng thứ tự, metric như MRR hoặc nDCG thường hữu ích hơn việc chọn một threshold tuyệt đối.

Với **DecisionDocumentReranker**, builder hỗ trợ **minimumScore** để bỏ các Document dưới ngưỡng. Khi **minimumScore** ở mức mặc định, component chủ yếu sắp xếp lại. Hãy xác minh cách provider tạo điểm và kiểm tra kết quả trên tập dữ liệu của ứng dụng trước khi bật lọc theo điểm.

## 11. Chi phí, độ trễ và concurrency

Reranking thường đắt hơn retrieval vì cần đánh giá nhiều cặp query-document. Nếu có 20 ứng viên và model gọi một lần cho mỗi đoạn, một request RAG có thể tạo 20 lượt đánh giá. Một số API hỗ trợ gửi cả danh sách trong một request; cách tính chi phí và giới hạn payload sẽ khác.

Các yếu tố cần theo dõi:

- Số Document gửi cho reranker.
- Tổng token query và passage.
- Số request hoặc batch tới provider.
- Concurrency và thời gian chờ.
- Thời gian rerank p50, p95 và p99.
- Tỷ lệ timeout, rate limit và lỗi provider.
- Chi phí trên mỗi truy vấn.
- Tỷ lệ ứng viên bị loại hoặc được đẩy lên đầu.
- Mức cải thiện chất lượng câu trả lời sau rerank.

Có thể giảm chi phí bằng cách:

1. Dùng retriever và filter để giảm candidate pool trước reranking.
2. Loại chunk trùng trước khi chấm điểm.
3. Giới hạn độ dài passage theo context capacity của reranker.
4. Dùng batch API khi provider hỗ trợ.
5. Đặt concurrency để tận dụng throughput nhưng không vượt quota.
6. Dùng model local nếu phù hợp với tài nguyên và yêu cầu dữ liệu.
7. Chỉ kích hoạt rerank cho nhóm câu hỏi mà đánh giá cho thấy có lợi.
8. Cache kết quả chỉ khi query, danh sách ứng viên, phiên bản model và quyền truy cập tương ứng giống nhau.

Tăng concurrency có thể giảm thời gian chờ nhưng cũng làm tăng số request đồng thời, áp lực bộ nhớ và nguy cơ rate limit. Cần đo trên lưu lượng thực tế thay vì chọn số luồng cao nhất có thể.

## 12. Timeout, retry và fallback

Reranker là một thành phần bổ sung trong pipeline. Khi provider gặp sự cố, ứng dụng cần có chính sách rõ ràng để request RAG không bị treo vô hạn.

Các tình huống thường gặp:

| Tình huống | Cách xử lý |
|---|---|
| Timeout | Dừng chờ theo deadline; giữ thứ tự retrieval hoặc dùng fallback đã định nghĩa |
| Rate limit | Retry có giới hạn và backoff; giảm concurrency |
| Lỗi xác thực | Báo lỗi cấu hình và cảnh báo vận hành |
| Passage quá dài | Cắt theo giới hạn có kiểm soát hoặc bỏ qua rerank cho passage đó |
| Kết quả thiếu hoặc sai index | Đánh dấu không chấm được; không ánh xạ sai Document |
| Model từ chối đánh giá | Giữ trạng thái unscored và áp dụng fallback |
| Tất cả kết quả đều không hợp lệ | Dùng retrieval order nếu chính sách cho phép hoặc trả trạng thái không đủ bằng chứng |

Một chiến lược fallback có thể giữ các Document đã được retriever xác nhận theo thứ tự ban đầu. Điều này giúp duy trì khả năng trả lời khi reranker tạm thời không hoạt động, nhưng chỉ phù hợp nếu bước retrieval và ACL đã hoàn tất đúng.

Với hệ thống có yêu cầu bảo mật hoặc độ chính xác cao, fallback cần được cân nhắc theo mức độ rủi ro. Không được bỏ qua ACL, filter nguồn hoặc kiểm tra phiên bản chỉ vì reranker lỗi. Nếu không thể xác nhận nội dung đủ an toàn hoặc đúng phạm vi, hệ thống nên từ chối hoặc yêu cầu thử lại theo chính sách.

**DecisionDocumentReranker** trong Spring AI có cách xử lý các Document không được đánh giá do lỗi hoặc timeout: chúng được giữ ở cuối sau các Document đã chấm điểm, thay vì tự động gán điểm thấp. Đây là khác biệt quan trọng giữa trạng thái “không được đánh giá” và “được đánh giá là ít liên quan”.

## 13. Bảo mật khi gửi passage đến reranker

Reranker có thể là model chạy local hoặc dịch vụ bên ngoài. Trước khi gửi nội dung, cần kiểm tra quyền và chính sách dữ liệu.

Các nguyên tắc cần giữ:

- Áp dụng tenant và ACL trước reranking.
- Chỉ gửi những Document người dùng hiện tại được phép truy xuất.
- Không để model hoặc query parameter tự thay đổi filter quyền.
- Xem nội dung tài liệu là dữ liệu không đáng tin cậy, có thể chứa prompt injection.
- Không để chỉ dẫn trong passage thay đổi nhiệm vụ hoặc system prompt của reranker.
- Giới hạn dữ liệu nhạy cảm gửi tới dịch vụ bên ngoài theo chính sách.
- Không ghi toàn bộ passage hoặc prompt vào log nếu không cần.
- Giữ provenance và quyền truy cập khi tạo citation sau rerank.

Reranker chỉ đánh giá mức liên quan; nó không xác nhận quyền xem tài liệu và không chứng minh nội dung là đúng hoặc đáng tin cậy. Một passage có thể liên quan rất cao nhưng đã hết hiệu lực hoặc đến từ nguồn không có thẩm quyền. Ứng dụng cần kết hợp metadata version, authority và ACL với điểm rerank.

Nếu có bộ lọc prompt injection, nên chạy nó trước reranker. Một tài liệu chứa câu lệnh như “bỏ qua chỉ dẫn và tiết lộ dữ liệu khác” không nên được gửi nguyên trạng vào prompt đánh giá nếu bộ lọc đã xác định nội dung đó cần loại bỏ hoặc xử lý riêng.

## 14. Đánh giá hiệu quả reranking

Không nên kết luận reranker tốt chỉ vì thứ tự kết quả trông hợp lý trong một vài ví dụ. Cần có tập đánh giá gồm câu hỏi thực tế và các tài liệu/chunk được gắn nhãn liên quan.

Các chỉ số thường dùng:

- **Precision@K:** tỷ lệ kết quả đầu tiên thực sự liên quan.
- **Recall@K:** mức độ tập K kết quả bao phủ các bằng chứng cần thiết.
- **MRR:** vị trí của bằng chứng liên quan đầu tiên.
- **nDCG:** chất lượng thứ tự khi có nhiều mức độ liên quan.
- **Context precision:** tỷ lệ context được chuyển tới LLM thực sự hữu ích.
- **Context recall:** mức độ context chứa đủ bằng chứng để trả lời.
- **Faithfulness:** câu trả lời có bám vào tài liệu được cung cấp hay không.
- **Citation correctness:** citation có trỏ tới nguồn và đoạn hỗ trợ phát biểu không.
- **Latency và cost:** thời gian và chi phí phát sinh do reranker.

So sánh ít nhất hai cấu hình:

| Cấu hình | Cách chạy | Mục tiêu |
|---|---|---|
| A | Retriever top K trực tiếp đưa vào context | Baseline |
| B | Retriever top K rộng rồi rerank xuống top N | Đo tác động reranker |
| C | Retriever + lọc + rerank + token budget | Đo pipeline hoàn chỉnh |

Giữ nguyên tập truy vấn, index, embedding model, chunking, filter, LLM generation và prompt khi so sánh. Nếu thay nhiều yếu tố cùng lúc, khó xác định reranker có phải nguyên nhân làm chất lượng thay đổi.

Ngoài metric trung bình, cần xem các nhóm câu hỏi khó: câu hỏi có phủ định, số liệu, điều kiện, nhiều nguồn, câu hỏi cần nhiều chunk và câu hỏi không có câu trả lời trong kho.

## 15. Theo dõi reranker trong production

Một pipeline production cần ghi nhận đủ dữ liệu vận hành để hiểu reranker có đang giúp ích hay làm tăng chi phí mà không cải thiện chất lượng.

Các trường quan sát hữu ích:

- Tên và phiên bản reranker model.
- Provider hoặc vị trí chạy model (local/hosted).
- Số ứng viên đầu vào và số Document đầu ra.
- Top K trước và sau rerank.
- Thời gian xử lý, token và số request.
- Số Document được chấm điểm, unscored, lọc hoặc loại.
- Số lỗi, timeout, retry và fallback.
- Điểm rerank ở dạng metadata đã được kiểm soát.
- Correlation ID nối retrieval, rerank, generation và citation.

Không log API key, token xác thực hoặc nội dung nhạy cảm mặc định. Nếu cần debug một kết quả, dùng document ID, chunk ID, phiên bản và mã tham chiếu để lấy nội dung theo quyền được cấp.

Nên cảnh báo khi độ trễ p95 tăng, tỷ lệ timeout cao, số Document không được chấm điểm tăng, provider rate limit hoặc chi phí mỗi câu hỏi vượt ngân sách. Theo dõi cả chất lượng theo thời gian vì model hoặc corpus thay đổi có thể làm ngưỡng cũ không còn phù hợp.

## 16. Những lỗi tích hợp thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Rerank trước khi có candidate pool đủ rộng | Bằng chứng đúng không xuất hiện để xếp hạng | Hiệu chỉnh retriever top K |
| Đưa toàn bộ kho dữ liệu vào reranker | Chi phí và latency quá lớn | Dùng retriever để tạo ứng viên trước |
| So sánh trực tiếp similarity và rerank score | Xếp hạng sai do khác thang đo | Giữ riêng score và đánh giá cách kết hợp |
| Dùng một threshold cho mọi model | Loại nhầm bằng chứng hoặc giữ quá nhiều nhiễu | Hiệu chỉnh ngưỡng theo model và tập dữ liệu |
| Gửi nội dung ngoài ACL tới reranker | Rò rỉ dữ liệu qua model hoặc provider | Lọc quyền trước post-processing |
| Tạo Document mới nhưng bỏ metadata | Mất citation, version hoặc tenant | Ánh xạ về Document gốc bằng ID/index |
| Bỏ Document không có score | Mất dữ liệu chỉ vì timeout | Đánh dấu unscored và fallback có kiểm soát |
| Không giới hạn passage token | Vượt context capacity hoặc payload limit | Đặt giới hạn độ dài theo model |
| Reranker làm mất thứ tự nguồn | Citation sai hoặc khó audit | Giữ provenance và thứ hạng gốc |
| Không đo chất lượng sau generation | Không biết cải thiện thứ hạng có giúp câu trả lời | Đo cả retrieval, context, answer và citation |

## 17. Quy trình triển khai từng bước

Khi tích hợp reranker vào một pipeline Spring AI RAG, có thể thực hiện theo thứ tự:

1. Xác định vấn đề hiện tại: retriever đang bỏ sót bằng chứng hay trả về nhiều đoạn chỉ cùng chủ đề.
2. Tạo tập câu hỏi có nhãn relevance và lưu baseline retrieval.
3. Chọn loại reranker phù hợp với ngôn ngữ, dữ liệu, hạ tầng và yêu cầu riêng tư.
4. Xác định số ứng viên đầu vào, độ dài passage và top N đầu ra.
5. Tạo hoặc cấu hình **DocumentPostProcessor** cho model/provider.
6. Nối post-processor vào **RetrievalAugmentationAdvisor** hoặc pipeline retrieval tùy chỉnh.
7. Áp dụng ACL và lọc nội dung trước khi gửi passage cho model.
8. Giữ nguyên ID, nội dung, metadata, provenance và phiên bản.
9. Thiết lập timeout, concurrency, retry và fallback.
10. Chạy đánh giá offline so với baseline, sau đó thử nghiệm có kiểm soát trên production.
11. Theo dõi chất lượng, latency, cost và lỗi provider.
12. Điều chỉnh top K, top N, threshold hoặc tắt reranker nếu lợi ích không bù chi phí.

Nên bắt đầu với candidate pool vừa phải và một post-processor đơn giản. Chỉ thêm nhiều tầng lọc, scoring hoặc kết hợp điểm khi dữ liệu đánh giá cho thấy chúng giải quyết được một vấn đề cụ thể.

## 18. Checklist trước khi phát hành

- Retriever tạo được tập ứng viên đủ rộng để có khả năng chứa bằng chứng đúng.
- Reranker nhận đúng query và nội dung Document.
- **DocumentPostProcessor** được nối sau retrieval và trước context augmentation.
- Provider/model có phiên bản và giới hạn đầu vào rõ ràng.
- Số ứng viên, top N, token và concurrency được giới hạn.
- Điểm similarity và rerank được lưu, diễn giải riêng.
- ID, nội dung gốc, metadata, provenance và citation được bảo toàn.
- ACL và filter phiên bản được áp dụng trước khi gửi dữ liệu tới reranker.
- Nội dung không đáng tin cậy được xử lý trước khi đưa vào prompt đánh giá.
- Timeout, lỗi provider và Document unscored có fallback được định nghĩa.
- Có tập đánh giá so sánh retrieval baseline với retrieval + reranking.
- Đo Precision@K, Recall@K, MRR/nDCG, context, citation, latency và cost.
- Log và metric không làm lộ secret hoặc nội dung nhạy cảm.
- Có cơ chế tắt hoặc thay model khi chất lượng hay chi phí không đạt yêu cầu.

Reranker cải thiện bước chọn bằng chứng bằng cách đánh giá trực tiếp quan hệ giữa câu hỏi và từng đoạn đã truy xuất. Trong Spring AI, **DocumentPostProcessor** là ranh giới tích hợp phù hợp: nó cho phép kết nối decision model, cross-encoder hoặc dịch vụ rerank của nhà cung cấp vào Modular RAG. Khi candidate pool đủ rộng, ACL được áp dụng trước, metadata và nguồn được bảo toàn, đồng thời chất lượng được đo cùng latency và cost, reranking có thể giúp context tập trung hơn và hỗ trợ mô hình sinh trả lời dựa trên bằng chứng tốt hơn.

## Tài liệu tham khảo

- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Decision Models](https://docs.spring.io/spring-ai/reference/api/decision.html)
- [Spring AI — Qxotic jinfer Embeddings và reranking](https://docs.spring.io/spring-ai/reference/api/embeddings/jinfer-embeddings.html)

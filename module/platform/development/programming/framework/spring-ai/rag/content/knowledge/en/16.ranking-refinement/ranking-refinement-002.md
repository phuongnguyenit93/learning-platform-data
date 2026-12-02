# Phân biệt tìm ứng viên với xếp hạng lại theo câu hỏi

## Hai bước giải quyết hai bài toán khác nhau

Trong Retrieval-Augmented Generation (RAG), tìm kiếm tài liệu và chọn thứ tự tài liệu để đưa vào prompt là hai công việc khác nhau. Một hệ thống thường cần tìm được một tập ứng viên đủ rộng trước, rồi mới đánh giá kỹ hơn xem đoạn nào thực sự giúp trả lời câu hỏi.

**Tìm ứng viên (candidate retrieval)** tìm một tập tài liệu có khả năng liên quan từ kho dữ liệu lớn. Vector search, tìm kiếm từ khóa hoặc hybrid search thường đảm nhiệm bước này. Mục tiêu quan trọng là không bỏ sót bằng chứng cần thiết.

**Xếp hạng lại (reranking)** nhận câu hỏi cùng tập ứng viên đã tìm được, sau đó đánh giá từng ứng viên sát với yêu cầu cụ thể hơn và sắp xếp lại thứ tự. Một đoạn có thể nói đúng chủ đề nhưng không chứa câu trả lời; reranker giúp phân biệt hai trường hợp đó.

Ví dụ, người dùng hỏi: “Khi API key bị lộ, quy trình thu hồi khóa cũ và cấp khóa mới gồm những bước nào?”. Vector search có thể trả về tài liệu giới thiệu vòng đời API key ở vị trí đầu vì tài liệu dùng nhiều thuật ngữ giống câu hỏi. Một tài liệu khác mô tả chính xác các bước ứng phó khi khóa bị lộ có thể nằm thấp hơn. Reranker đánh giá mức độ từng đoạn trả lời đúng câu hỏi và có thể đưa tài liệu thứ hai lên đầu.

Trong module **SPRING_AI_RAG**, hai bước này phối hợp để chọn bằng chứng cho mô hình ngôn ngữ. Tìm ứng viên ảnh hưởng đến khả năng tìm thấy bằng chứng; reranking ảnh hưởng đến thứ tự và chất lượng tập bằng chứng cuối. Cần đo riêng hai bước để biết vấn đề nằm ở đâu.

## Tìm ứng viên: mở rộng khả năng tìm thấy bằng chứng

Candidate retrieval truy vấn một corpus lớn để lấy ra một tập con có khả năng liên quan. Với vector search, ứng dụng embedding câu hỏi rồi tìm các vector gần nhất trong vector store. Với keyword search, hệ thống tìm từ khóa, tên API, mã lỗi hoặc cụm từ chính xác. Hybrid search kết hợp tín hiệu ngữ nghĩa và tín hiệu từ khóa.

Ở giai đoạn này, hệ thống thường ưu tiên **recall**: tìm được càng nhiều tài liệu thực sự hữu ích càng tốt trong giới hạn tài nguyên. Một số đoạn có thể chưa phải lựa chọn tốt nhất để đưa thẳng vào prompt, nhưng vẫn nên được giữ làm ứng viên để bước sau đánh giá.

Các tham số thường gặp:

- **topK ứng viên:** số lượng Document tối đa retriever lấy từ vector store hoặc search engine.
- **similarity threshold:** ngưỡng điểm tương đồng tối thiểu nếu backend hỗ trợ.
- **metadata filter:** giới hạn tài liệu theo tenant, loại tài liệu, phiên bản, ngôn ngữ hoặc trạng thái.
- **chiến lược tìm kiếm:** vector, keyword, hybrid, nhiều truy vấn hoặc nhiều nguồn.

Ví dụ, ứng dụng có thể lấy 20 ứng viên từ vector store. Đây là tập để reranker đánh giá, không có nghĩa cả 20 đoạn đều được gửi đến mô hình trả lời. Số lượng cụ thể cần thử nghiệm theo corpus, độ trễ và chi phí.

## Reranking: chọn đoạn trả lời câu hỏi tốt hơn

Reranker đánh giá mức liên quan giữa một câu hỏi cụ thể và từng Document trong tập ứng viên. Tùy loại mô hình, nó có thể nhận đồng thời query và passage để tính điểm, hoặc dùng một decision model trả lời câu hỏi hẹp như “Đoạn này có cung cấp bằng chứng để trả lời truy vấn không?”.

Reranking tập trung vào **độ phù hợp với câu hỏi**, thay vì chỉ độ gần trong không gian embedding. Sau khi chấm điểm, hệ thống sắp xếp Document theo điểm mới và có thể chỉ giữ K đoạn đầu.

Một reranker có thể phát hiện rằng:

- Đoạn A nói về API key nói chung nhưng không nêu quy trình thu hồi.
- Đoạn B mô tả đúng các bước khóa credential bị lộ và cấp khóa thay thế.
- Đoạn C nói về tạo API key mới nhưng không đề cập sự cố lộ khóa.

Dù cả ba đoạn có thể gần với câu hỏi trong vector space, đoạn B có giá trị trả lời cao hơn. Reranker ưu tiên đoạn B.

Reranking không tìm kiếm lại toàn bộ kho dữ liệu. Nó chỉ sắp xếp hoặc lọc tập ứng viên đã nhận. Nếu bằng chứng quan trọng không xuất hiện trong tập đó, reranker không thể tự khôi phục tài liệu bị bỏ sót.

## So sánh candidate retrieval và reranking

| Tiêu chí | Tìm ứng viên | Xếp hạng lại |
|---|---|---|
| Đầu vào | Query và corpus/index lớn | Query và danh sách Document ứng viên |
| Mục tiêu | Tìm tập có khả năng chứa bằng chứng | Đưa Document trả lời tốt nhất lên đầu |
| Phạm vi | Toàn bộ corpus hoặc phạm vi đã lọc | Chỉ các ứng viên đã truy xuất |
| Tín hiệu phổ biến | Embedding similarity, BM25, metadata filter | Điểm query-passage, cross-encoder hoặc decision model |
| Ưu tiên đánh giá | Recall@N | MRR, nDCG@K, Precision@K |
| Số lượng kết quả | Tập ứng viên tương đối rộng | Tập nhỏ hơn để đưa vào context |
| Chi phí | Search và embedding truy vấn | Chấm điểm từng ứng viên, thường tốn hơn mỗi tài liệu |
| Giới hạn | Có thể bỏ sót bằng chứng | Không thể tìm lại tài liệu ngoài tập ứng viên |

Hai bước không cạnh tranh nhau. Candidate retrieval cung cấp nguyên liệu; reranking cải thiện thứ tự của nguyên liệu đó.

## Pipeline hai giai đoạn trong RAG

Một pipeline điển hình có thể tổ chức như sau:

~~~mermaid
flowchart TD
    Q[Câu hỏi người dùng] --> A[Xác thực và xác định phạm vi]
    A --> B[Candidate retrieval]
    B --> C[Vector / keyword / hybrid search]
    C --> D[Tập ứng viên top N]
    D --> E[Khử trùng lặp và kiểm tra an toàn]
    E --> F[Reranker chấm điểm theo query]
    F --> G[Sắp xếp và giữ top K]
    G --> H[Giới hạn context và tạo citation]
    H --> I[ChatModel]
    I --> J[Câu trả lời dựa trên bằng chứng]
~~~

Ở đây, filter quyền truy cập phải được áp dụng ngay trong candidate retrieval hoặc tại tầng dữ liệu có bảo đảm tương đương. Không được lấy toàn bộ dữ liệu rồi trông chờ reranker loại các tài liệu ngoài quyền.

Nếu reranker dùng mô hình bên ngoài hoặc decision model, nội dung ứng viên sẽ được gửi đến mô hình đó. Hãy xem nội dung truy xuất là dữ liệu không đáng tin cậy và cân nhắc sàng lọc prompt injection trước khi đưa passage vào prompt chấm điểm. Việc kiểm tra an toàn và việc xếp hạng mức liên quan là hai quyết định khác nhau.

## Ví dụ cấu hình candidate retrieval bằng Spring AI

Spring AI cung cấp `VectorStoreDocumentRetriever` để tìm Document theo vector similarity, hỗ trợ metadata filter, similarity threshold và topK. Có thể cấu hình số lượng ứng viên tương đối rộng để reranker có đủ lựa chọn.

~~~java
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;

var retriever = VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .similarityThreshold(0.45)
        .topK(20)
        .build();
~~~

Các giá trị 0.45 và 20 chỉ là ví dụ. Ngưỡng similarity phụ thuộc embedding model, metric và adapter của vector store. Cần xác minh semantics của backend và đánh giá bằng tập câu hỏi có nhãn. Nếu threshold quá cao, bằng chứng tốt có thể bị loại trước khi reranker nhìn thấy; nếu topK quá thấp, tập ứng viên có thể thiếu tài liệu cần thiết.

Trong ứng dụng đa tenant, thêm metadata filter được tạo từ security context đã xác thực. Không nhận tenant filter tùy ý từ người dùng và không trì hoãn phân quyền đến sau bước retrieval.

## Reranking trong RetrievalAugmentationAdvisor

Spring AI có abstraction `DocumentPostProcessor` cho bước xử lý Document sau retrieval và trước khi chuyển context cho mô hình. Component này nhận query cùng danh sách Document, rồi trả về danh sách đã được xử lý. Một cách sử dụng là chấm điểm và sắp xếp lại các ứng viên.

Với Spring AI 2.1.0 trở lên, `DecisionDocumentReranker` dùng `DecisionModel` để đánh giá từng passage bằng câu hỏi quyết định, mặc định tập trung vào việc passage có thể trả lời query hay không. Có thể đặt topK cuối sau khi rerank.

~~~java
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;

// decisionModel là một DecisionModel đã được cấu hình.
DocumentPostProcessor reranker =
        DecisionDocumentReranker.builder(decisionModel)
                .topK(5)
                .build();

var retriever = VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .similarityThreshold(0.45)
        .topK(20)
        .build();

var ragAdvisor = RetrievalAugmentationAdvisor.builder()
        .documentRetriever(retriever)
        .documentPostProcessors(reranker)
        .build();
~~~

Ví dụ minh họa API của Spring AI 2.1.0. `DecisionDocumentReranker` nằm trong RAG module và cần một `DecisionModel` provider được cấu hình. Với Spring AI 1.x hoặc 2.0.x, abstraction `DocumentPostProcessor` đã có, nhưng không nên giả định `DecisionDocumentReranker` của 2.1 có sẵn; có thể dùng integration reranker tương thích hoặc tự triển khai post-processor.

Để sử dụng advisor, gắn nó vào ChatClient:

~~~java
String answer = chatClient.prompt()
        .advisors(ragAdvisor)
        .user("Khi API key bị lộ, cần thu hồi và thay thế khóa như thế nào?")
        .call()
        .content();
~~~

Luồng xử lý gồm candidate retrieval lấy tối đa 20 Document, reranker chấm điểm và giữ tối đa 5 Document, sau đó advisor tạo ngữ cảnh cho ChatModel. Số lượng cuối cùng có thể ít hơn 5 nếu retriever không tìm đủ ứng viên hoặc một post-processor loại bớt kết quả.

## Reranker đánh giá điều gì?

Một reranker tốt cần được hướng dẫn đánh giá theo mục tiêu truy xuất của ứng dụng. “Cùng chủ đề” chưa chắc là “có thể trả lời câu hỏi”. Có thể thiết kế tiêu chí theo các khía cạnh:

- **Answer evidence:** passage có nêu dữ kiện trực tiếp hoặc bằng chứng cần thiết để trả lời không?
- **Specificity:** nội dung có đúng phiên bản, sản phẩm, môi trường hoặc loại đối tượng mà query hỏi không?
- **Coverage:** passage có bao phủ đủ các phần của câu hỏi không?
- **Authority and freshness:** nguồn có thẩm quyền và còn hiệu lực không, nếu nghiệp vụ cần xét các yếu tố này?
- **Contradiction:** passage có phản bác một giả định sai trong câu hỏi không?

Không phải mọi yếu tố đều nên gộp vào một điểm. Ví dụ, tài liệu cũ có thể vẫn cần thiết để trả lời câu hỏi lịch sử; tài liệu phản bác giả định của người dùng có thể là bằng chứng quan trọng. Hãy xác định tiêu chí theo nghiệp vụ và giữ lại thông tin nguồn để mô hình trả lời đúng ngữ cảnh.

Với reranker dạng cross-encoder, query và passage được đưa vào mô hình cùng lúc để tính mức liên quan. Với decision reranker, mô hình nhận câu hỏi có kết quả định trước, chẳng hạn yes/no, về việc passage có thể trả lời query. Hai cách này chi tiết hơn việc so sánh hai embedding độc lập, nhưng thường tốn tài nguyên hơn.

## Chọn kích thước tập ứng viên và topK cuối

Gọi N là số ứng viên được lấy ở bước retrieval và K là số Document giữ lại sau reranking. Thông thường N lớn hơn K:

`N > K`

Ví dụ, hệ thống có thể lấy 20 ứng viên rồi giữ 5 đoạn tốt nhất. N càng lớn thì cơ hội chứa bằng chứng đúng càng cao, nhưng reranker phải chấm nhiều passage hơn. K càng lớn thì context gửi đến ChatModel càng dài, có thể tăng chi phí và nhiễu.

| Thay đổi | Lợi ích có thể có | Chi phí hoặc rủi ro |
|---|---|---|
| Tăng N | Tăng khả năng đưa bằng chứng đúng vào tập ứng viên | Tăng thời gian và chi phí rerank |
| Giảm N | Giảm tải cho reranker | Có thể bỏ sót bằng chứng trước khi rerank |
| Tăng K | Đưa được nhiều bằng chứng vào context | Tăng token và nguy cơ thông tin trùng/nhiễu |
| Giảm K | Context ngắn, tập trung hơn | Có thể mất bằng chứng bổ sung cần cho câu hỏi nhiều phần |

Không có cặp N/K tối ưu chung. Nên bắt đầu từ cấu hình có thể vận hành, đo Recall@N và chất lượng topK, sau đó điều chỉnh theo câu hỏi thực tế. Câu hỏi cần tổng hợp nhiều nguồn có thể cần K lớn hơn câu hỏi tra cứu một dữ kiện.

## Giới hạn căn bản: reranker không cứu được candidate recall thấp

Giả sử tài liệu chứa câu trả lời đúng không xuất hiện trong 20 ứng viên. Dù reranker chấm điểm rất chính xác, nó vẫn chỉ sắp xếp 20 đoạn đang có. Vì vậy, chất lượng reranking bị giới hạn bởi chất lượng candidate retrieval.

Có thể dùng hai câu hỏi để chẩn đoán:

1. **Bằng chứng có nằm trong top N không?** Nếu không, cần xem embedding, query transformation, chunking, metadata filter, threshold, topN hoặc hybrid search.
2. **Nếu bằng chứng đã nằm trong top N, nó có được đưa lên top K không?** Nếu không, cần xem reranker, tiêu chí đánh giá, dữ liệu passage và cách xử lý điểm.

Phân tích này tránh việc thay reranker để sửa một lỗi thực chất nằm ở retriever. Tương tự, nếu candidate retrieval đã tốt nhưng topK cuối vẫn chứa đoạn chỉ cùng chủ đề, reranker có thể là bước cải thiện phù hợp.

## Sàng lọc, khử trùng lặp và reranking

Khi kết hợp nhiều nguồn retrieval, pipeline có thể nhận nhiều bản trùng hoặc nội dung không phù hợp. Cần quyết định thứ tự xử lý:

- Áp dụng quyền và metadata filter tại từng nguồn trước khi trả ứng viên.
- Ghép kết quả từ nhiều nhánh và khử trùng lặp theo ID ổn định.
- Nếu dùng mô hình để chấm passage, cân nhắc sàng lọc prompt injection trước khi gửi nội dung đến reranker.
- Rerank các ứng viên hợp lệ theo câu hỏi.
- Giới hạn topK và ngân sách token trước khi tạo prompt.

Spring AI hỗ trợ nhiều post-processor trong `RetrievalAugmentationAdvisor`. Với Spring AI 2.1, có thể đặt `DecisionDocumentFilter` trước `DecisionDocumentReranker` để sàng lọc nội dung rồi mới chấm điểm:

~~~java
var ragAdvisor = RetrievalAugmentationAdvisor.builder()
        .documentRetriever(retriever)
        .documentPostProcessors(
                DecisionDocumentFilter.builder(decisionModel).build(),
                DecisionDocumentReranker.builder(decisionModel)
                        .topK(5)
                        .build())
        .build();
~~~

Filter và reranker giải quyết hai việc khác nhau. Filter kiểm tra nội dung có nên được chuyển tiếp hay không, ví dụ phát hiện prompt injection hoặc nội dung không liên quan. Reranker sắp xếp các passage còn lại theo khả năng trả lời query. Không coi điểm relevance là cơ chế phân quyền; quyền truy cập phải được áp dụng trước đó.

Cần hiểu chính sách khi post-processor lỗi. Một số cấu hình mặc định có thể giữ Document chưa được đánh giá và ghi cảnh báo; nếu yêu cầu bảo mật bắt buộc phải sàng lọc thành công, cần chọn chế độ fail-closed phù hợp và chấp nhận rằng sự cố dịch vụ có thể làm context rỗng. Kiểm tra hành vi cụ thể của phiên bản và provider đang dùng.

## Đánh giá riêng retrieval và reranking

Để biết bước nào tạo ra cải thiện, hãy chuẩn bị tập câu hỏi có nhãn và đánh giá theo hai giai đoạn.

**Đánh giá candidate retrieval:**

- Recall@N: tỷ lệ bằng chứng đúng xuất hiện trong N ứng viên.
- Candidate coverage: tỷ lệ câu hỏi có ít nhất một bằng chứng đủ dùng trong tập ứng viên.
- Độ trễ và chi phí tìm kiếm.
- Tỷ lệ truy vấn rỗng và số ứng viên trung bình.

**Đánh giá reranking:**

- MRR: vị trí trung bình của bằng chứng liên quan đầu tiên.
- nDCG@K: chất lượng thứ hạng có xét mức độ liên quan.
- Precision@K: tỷ lệ đoạn hữu ích trong K đoạn cuối.
- Answer evidence rate: tỷ lệ topK chứa bằng chứng thực sự trả lời câu hỏi.
- Citation accuracy và groundedness ở bước sinh câu trả lời.

Có thể so sánh thứ hạng trước và sau reranking trên cùng một tập ứng viên. Nếu candidate set thay đổi giữa hai lần thử, khó xác định mức cải thiện đến từ reranker hay retriever.

Ví dụ bảng đánh giá:

| Query | Bằng chứng đúng trong top N? | Hạng trước rerank | Hạng sau rerank | Kết luận |
|---|---|---:|---:|---|
| Quy trình thu hồi khóa bị lộ | Có | 8 | 1 | Reranker cải thiện thứ hạng |
| Cấu hình timeout embedding | Có | 2 | 2 | Thứ hạng ổn định |
| Mã lỗi từ dịch vụ X | Không | — | — | Candidate retrieval cần cải thiện |
| Chính sách theo phiên bản cũ | Có | 5 | 7 | Reranker làm giảm thứ hạng, cần xem lại tiêu chí |

Bộ đánh giá cần bao gồm truy vấn ngắn, truy vấn nhiều điều kiện, identifier chính xác, ngôn ngữ khác nhau và các trường hợp tài liệu có nội dung mâu thuẫn. Khi thay model hoặc prompt reranker, chạy lại cùng bộ dữ liệu để kiểm tra hồi quy.

## Chi phí, độ trễ và vận hành

Reranking tăng một bước xử lý trước khi ChatModel nhận context. Nếu mỗi ứng viên được chấm bằng một lần gọi mô hình, số lần gọi có thể tỷ lệ với N. Một reranker chuyên dụng chạy theo batch có thể có cấu trúc chi phí khác; cần đo theo implementation cụ thể.

Theo dõi tối thiểu:

- Số ứng viên đầu vào và số Document sau rerank.
- Thời gian retrieval và thời gian rerank riêng biệt.
- Số lần gọi reranker, batch size, concurrency và timeout.
- Tỷ lệ passage được chấm thành công và số passage chưa có điểm.
- Phân bố điểm rerank và thay đổi thứ hạng.
- Số token context cuối, độ trễ đến token đầu tiên và tổng thời gian.
- Chi phí trên một câu trả lời đạt chất lượng mục tiêu.

Không so sánh trực tiếp similarity score của vector store với rerank score như thể chúng cùng một thang đo. Điểm của từng mô hình có semantics và phân bố riêng. Khi thay reranker, cần hiệu chỉnh lại ngưỡng lọc và đo chất lượng trên dữ liệu thật.

Với Spring AI 2.1 `DecisionDocumentReranker`, tài liệu tham chiếu mô tả việc chấm từng Document bằng decision model, có concurrency mặc định và timeout; Document không được chấm do lỗi hoặc timeout được giữ ở phía sau các Document đã chấm. Hành vi cụ thể cần được xác minh với phiên bản và provider của ứng dụng. Đừng xem một passage không có điểm do timeout là passage có điểm bằng 0.

## Những lỗi thường gặp

**Đưa quá ít ứng viên vào reranker.** Bằng chứng đúng bị loại ở bước đầu và không thể được phục hồi bằng xếp hạng. Đo Recall@N trước khi tăng độ phức tạp reranker.

**Dùng similarity score làm thứ hạng cuối.** Đoạn gần về chủ đề có thể không trả lời câu hỏi. Dùng reranker khi cần đánh giá quan hệ query-passage sâu hơn.

**Tăng N vô hạn.** Reranker phải xử lý nhiều passage hơn, làm tăng chi phí và độ trễ. Chọn N theo candidate recall và ngân sách.

**Giữ K quá lớn.** Context chứa nhiều đoạn kém liên quan, lặp lại và làm tăng token. Đánh giá Precision@K, nDCG@K và chất lượng câu trả lời.

**Dùng threshold retrieval để thay reranker.** Threshold chỉ loại ứng viên dưới mức similarity, không đánh giá passage có thực sự trả lời query hay không.

**So sánh trực tiếp hai loại score.** Similarity và rerank score không nhất thiết cùng thang đo. Hiệu chỉnh từng ngưỡng riêng.

**Đưa nội dung chưa sàng lọc vào LLM reranker.** Passage có thể chứa prompt injection. Kiểm tra an toàn phù hợp trước khi gửi nội dung đến mô hình chấm điểm.

**Không phân biệt lỗi chấm điểm với điểm thấp.** Timeout hoặc lỗi provider không phải bằng chứng tài liệu không liên quan. Theo dõi trạng thái chưa được chấm và định nghĩa fallback rõ ràng.

## Ghi nhớ

Candidate retrieval tìm một tập ứng viên đủ rộng từ corpus, thường tối ưu khả năng không bỏ sót bằng chứng. Reranking đánh giá query cùng từng passage trong tập đó để sắp xếp các đoạn có khả năng trả lời tốt lên trước và giới hạn topK cuối. Trong Spring AI, `VectorStoreDocumentRetriever` đảm nhiệm tìm ứng viên, còn `DocumentPostProcessor` là điểm mở rộng cho hậu xử lý; Spring AI 2.1 có `DecisionDocumentReranker` dựa trên `DecisionModel`. Hãy đo Recall@N trước, rồi đo MRR, nDCG@K, Precision@K, groundedness, độ trễ và chi phí sau rerank. Reranker chỉ cải thiện thứ tự của những gì retriever đã tìm thấy; chất lượng toàn pipeline phụ thuộc cả hai bước.

## Tài liệu tham khảo

- [Spring AI Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API: DocumentPostProcessor](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/postretrieval/document/DocumentPostProcessor.html)
- [Spring AI 2.1.0 GA release notes](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/)

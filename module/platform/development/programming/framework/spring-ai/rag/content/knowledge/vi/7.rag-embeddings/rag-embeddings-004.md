# Chọn mô hình theo ngôn ngữ và loại nội dung cần tìm

## Vì sao lựa chọn embedding ảnh hưởng đến chất lượng RAG?

Trong Retrieval-Augmented Generation (RAG), mô hình embedding chuyển văn bản thành vector để hệ thống tìm những đoạn có ý nghĩa gần với câu hỏi. Chất lượng của bước này ảnh hưởng trực tiếp đến tập tài liệu mà mô hình ngôn ngữ nhận được. Nếu embedding không biểu diễn tốt tiếng Việt, thuật ngữ kỹ thuật hoặc mã nguồn, retriever có thể bỏ sót bằng chứng cần thiết dù tài liệu đã được nạp đầy đủ.

Không có một mô hình embedding tốt nhất cho mọi kho tri thức. Một mô hình được huấn luyện chủ yếu trên văn bản phổ thông có thể làm tốt với câu hỏi hội thoại nhưng chưa chắc tìm chính xác tên API, đoạn code hoặc thuật ngữ chuyên ngành. Một mô hình đa ngôn ngữ có thể hỗ trợ câu hỏi tiếng Việt và tài liệu tiếng Anh, nhưng chất lượng giữa các cặp ngôn ngữ vẫn cần được kiểm chứng.

Với module **SPRING_AI_RAG**, việc chọn embedding cần gắn với dữ liệu thực tế, ngôn ngữ người dùng, cách đặt câu hỏi, loại tài liệu và yêu cầu vận hành. Mục tiêu là chọn được mô hình giúp truy xuất đúng bằng chứng với độ trễ, chi phí, dung lượng lưu trữ và yêu cầu bảo vệ dữ liệu phù hợp.

## Embedding model làm gì trong pipeline?

Embedding model nhận văn bản và tạo ra một vector số có nhiều chiều. Các đoạn văn có ý nghĩa gần nhau thường được huấn luyện để có biểu diễn gần nhau trong không gian vector theo một độ đo nhất định. Khi người dùng đặt câu hỏi, ứng dụng tạo embedding cho câu hỏi rồi tìm các vector tài liệu gần nhất trong vector store.

~~~mermaid
flowchart TD
    A[Tài liệu nguồn] --> B[Chuẩn hóa và chia chunk]
    B --> C[Embedding model]
    C --> D[(Vector store)]
    Q[Câu hỏi người dùng] --> E[Embedding model]
    E --> F[Vector truy vấn]
    F --> D
    D --> G[Top K chunk phù hợp]
    G --> H[Prompt có ngữ cảnh]
    H --> I[Chat model]
    I --> J[Câu trả lời có bằng chứng]
~~~

Trong cách triển khai thông thường với Spring AI, `VectorStore` được cấu hình cùng embedding model. Khi thêm Document, vector store dùng model để tạo embedding cho nội dung; khi tìm kiếm, nó dùng model đó để tạo embedding truy vấn rồi thực hiện tìm kiếm tương đồng. Cách tích hợp cụ thể phụ thuộc vector store và provider.

Embedding không phải là bản tóm tắt hoặc bản dịch của tài liệu. Vector không giữ nguyên văn nội dung để ứng dụng trích dẫn. Vì vậy, cần lưu Document hoặc nội dung tương ứng cùng metadata trong vector store hay kho dữ liệu liên kết để có thể đưa đoạn văn gốc vào prompt và tạo citation.

## Các tiêu chí chọn mô hình

### Khả năng xử lý ngôn ngữ

Mô hình phải biểu diễn tốt ngôn ngữ xuất hiện trong cả tài liệu và câu hỏi. Với kho tri thức tiếng Việt, cần đánh giá khả năng xử lý:

- Tiếng Việt có dấu, dấu câu và cách viết tự nhiên.
- Câu hỏi ngắn, câu hỏi dài, cách diễn đạt đồng nghĩa và lỗi chính tả thường gặp.
- Tên riêng, tên sản phẩm, từ viết tắt và thuật ngữ tiếng Anh xen trong câu tiếng Việt.
- Tài liệu tiếng Việt nhưng câu hỏi tiếng Anh, hoặc ngược lại, nếu ứng dụng có nhu cầu tìm kiếm xuyên ngôn ngữ.
- Văn bản có dấu tiếng Việt bị thiếu hoặc sai mã hóa, nếu nguồn ingest có thể gặp tình trạng đó.

Không nên chỉ dựa vào nhãn “multilingual” hoặc danh sách ngôn ngữ do nhà cung cấp công bố. Hãy thử bằng các câu hỏi và tài liệu thực tế của hệ thống. Với tiếng Việt kỹ thuật, một mô hình đa ngôn ngữ có thể tốt hơn mô hình chỉ tập trung một ngôn ngữ; cũng có trường hợp mô hình chuyên biệt hoặc mô hình được điều chỉnh theo miền dữ liệu cho kết quả tốt hơn. Cần dùng bộ đánh giá để xác định.

Nếu tài liệu chủ yếu bằng tiếng Anh nhưng người dùng hỏi bằng tiếng Việt, hãy kiểm tra khả năng ánh xạ ngữ nghĩa giữa hai ngôn ngữ. Một mô hình chỉ biểu diễn tốt từng ngôn ngữ riêng lẻ chưa chắc đặt câu hỏi tiếng Việt và đoạn tài liệu tiếng Anh vào vùng vector tương thích.

### Loại nội dung cần tìm

Embedding model được huấn luyện trên những loại dữ liệu khác nhau. Chọn model theo nội dung thường gặp trong kho tri thức:

| Loại nội dung | Đặc điểm truy vấn | Hướng lựa chọn |
|---|---|---|
| Tài liệu nghiệp vụ, hướng dẫn, FAQ | Câu hỏi diễn đạt tự nhiên, tìm theo ý nghĩa | Mô hình embedding văn bản đa ngôn ngữ hoặc mô hình phù hợp ngôn ngữ chính |
| Tài liệu kỹ thuật và API | Nhiều thuật ngữ, tên lớp, method, cấu hình và từ tiếng Anh | Mô hình đã được đánh giá trên văn bản kỹ thuật; kết hợp tìm kiếm từ khóa cho identifier |
| Mã nguồn | Tìm hàm, đoạn code, cách triển khai hoặc quan hệ giữa symbol | Mô hình chuyên cho code hoặc mô hình hỗ trợ cả code và văn bản |
| Log và thông báo lỗi | Chuỗi ngắn, mã lỗi, stack trace, tên dịch vụ | Tìm kiếm lai; ưu tiên lexical search cho mã và chuỗi chính xác |
| Bảng và dữ liệu có cấu trúc | Cần tìm giá trị, mã, trường hoặc quan hệ hàng/cột | Chuẩn hóa bảng thành văn bản có nhãn; kết hợp truy vấn có cấu trúc hoặc từ khóa |
| Tài liệu chứa hình ảnh hoặc sơ đồ | Cần tìm thông tin nằm trong ảnh | OCR hoặc trích xuất mô tả; nếu tìm trực tiếp hình ảnh thì cần mô hình embedding đa phương thức phù hợp |

Một mô hình embedding văn bản không tự hiểu nội dung pixel của hình ảnh. Nếu PDF chứa sơ đồ hoặc ảnh chụp màn hình, cần OCR, captioning hoặc một pipeline đa phương thức được thiết kế riêng. Văn bản OCR sau đó có thể được embedding bằng mô hình văn bản nếu nội dung đã được trích xuất đủ chính xác.

### Khả năng xử lý truy vấn và tài liệu

Một số mô hình được huấn luyện theo kiểu truy xuất bất đối xứng (asymmetric retrieval): văn bản tài liệu và câu hỏi có vai trò khác nhau. Model có thể yêu cầu chỉ dẫn hoặc tiền tố riêng cho query và passage, chẳng hạn đánh dấu đây là câu hỏi tìm kiếm hay đoạn văn tài liệu.

Nếu provider yêu cầu cách mã hóa riêng, phải tuân thủ đúng hướng dẫn của model và kiểm tra Spring AI integration có hỗ trợ cấu hình đó hay không. Không tự thêm tiền tố tùy ý vì có thể làm thay đổi ý nghĩa embedding. Với mô hình truy xuất đối xứng, cùng cách mã hóa thường được áp dụng cho cả câu hỏi và tài liệu.

Quan trọng là embedding truy vấn và embedding tài liệu phải thuộc cùng không gian vector tương thích. Không dùng model A để lập chỉ mục rồi model B để truy vấn chỉ vì cả hai đều trả về vector có cùng số chiều. Số chiều bằng nhau không chứng minh hai không gian embedding có thể so sánh trực tiếp.

### Giới hạn token và chất lượng tokenizer

Mỗi model có giới hạn đầu vào riêng. Nếu chunk vượt quá giới hạn, provider có thể từ chối request hoặc cắt bớt nội dung. Phần bị cắt có thể chính là điều kiện, ví dụ hoặc kết luận quan trọng.

Khi chọn model, cần xác minh:

- Số token tối đa cho mỗi input và giới hạn batch.
- Cách tokenizer xử lý tiếng Việt, từ ghép, dấu câu, code và ký hiệu.
- Model có tự chuẩn hóa hoặc cắt nội dung hay không.
- Khả năng xử lý nhiều đoạn trong một request và giới hạn tốc độ.
- Quy tắc tiền xử lý bắt buộc của model.

Kích thước chunk nên được quyết định cùng giới hạn model và chiến lược retrieval. Không nên chỉ dựa vào số ký tự vì số token thay đổi theo ngôn ngữ, tokenizer và nội dung. Một đoạn code, bảng hoặc văn bản tiếng Việt có thể có tỷ lệ token khác với đoạn tiếng Anh có cùng số ký tự.

### Số chiều vector và dung lượng lưu trữ

Vector nhiều chiều có thể tăng dung lượng lưu trữ, chi phí truyền dữ liệu và tài nguyên tính toán. Mô hình ít chiều hơn có thể tiết kiệm chi phí, nhưng chất lượng truy xuất cần được đánh giá trên cùng bộ câu hỏi.

Có thể ước lượng dung lượng vector thô theo công thức:

Dung lượng thô ≈ N × D × B

Trong đó:

- N là số chunk được lập chỉ mục.
- D là số chiều vector.
- B là số byte cho mỗi phần tử số, tùy kiểu lưu trữ.

Dung lượng thực tế còn gồm metadata, nội dung, chỉ mục ANN, bản sao dự phòng và overhead của vector store. Hãy kiểm tra model trả về số chiều nào và vector store được tạo với cấu hình dimension tương ứng. Nếu provider cho phép yêu cầu số chiều đầu ra tùy chỉnh, phải xác minh cách giảm chiều được hỗ trợ và đánh giá lại chất lượng.

### Độ trễ, thông lượng và chi phí

Embedding được gọi trong cả quá trình lập chỉ mục và khi người dùng truy vấn. Với kho tài liệu lớn, chi phí tạo embedding ban đầu có thể đáng kể; trong vận hành, số lượng câu hỏi, kích thước batch và giới hạn tốc độ ảnh hưởng đến độ trễ.

Cần xem xét:

- Giá tính theo token hoặc request và chi phí tạo lại toàn bộ index.
- Throughput khi embedding theo batch.
- Thời gian phản hồi cho một câu hỏi đơn lẻ.
- Giới hạn rate limit, quota và khả năng retry.
- Khả năng chạy nội bộ, mức tài nguyên CPU/GPU và chi phí vận hành.
- Khả năng mở rộng khi số tài liệu hoặc số người dùng tăng.

Mô hình rẻ nhất trên mỗi token chưa chắc có tổng chi phí thấp nhất. Nếu chất lượng thấp khiến hệ thống phải tăng topK, gọi reranker nhiều hơn hoặc sinh câu trả lời nhiều vòng, tổng chi phí có thể tăng. Hãy đánh giá chi phí trên một câu trả lời đạt chất lượng mục tiêu.

### Quyền riêng tư và điều kiện sử dụng

Khi dùng embedding service bên ngoài, nội dung tài liệu và câu hỏi có thể được gửi đến nhà cung cấp. Cần xác minh chính sách lưu giữ dữ liệu, vị trí xử lý, điều kiện sử dụng dữ liệu, quyền truy cập và yêu cầu pháp lý hoặc hợp đồng của tổ chức.

Với tài liệu nội bộ hoặc dữ liệu nhạy cảm, có thể cân nhắc model triển khai trong hạ tầng được kiểm soát. Khi đó cần đánh giá năng lực phần cứng, cập nhật model, bảo vệ endpoint và khả năng giám sát. Dù chạy nội bộ, vector và metadata vẫn có thể tiết lộ thông tin; cần kiểm soát quyền truy cập vector store.

## Chọn mô hình cho các tình huống thường gặp

### Kho tài liệu tiếng Việt và câu hỏi tiếng Việt

Bắt đầu với một mô hình embedding đa ngôn ngữ có hỗ trợ tiếng Việt rõ ràng. Tạo bộ câu hỏi đại diện gồm câu hỏi trực tiếp, diễn đạt lại, từ đồng nghĩa và cách viết thiếu dấu. Đánh giá xem các đoạn đúng có xuất hiện trong top K hay không.

Ví dụ, tài liệu có tiêu đề “Quản lý vòng đời khóa API” nhưng người dùng hỏi “Làm sao thu hồi key khi nhân viên nghỉ việc?”. Mô hình cần liên kết được khái niệm “thu hồi” với “vòng đời khóa”, dù câu chữ không trùng nhau.

### Tài liệu kỹ thuật tiếng Anh, người dùng hỏi tiếng Việt

Chọn mô hình có khả năng truy xuất xuyên ngôn ngữ. Bộ đánh giá nên có cặp câu hỏi tiếng Việt và đoạn tài liệu tiếng Anh tương ứng. Đặc biệt kiểm tra thuật ngữ Spring, tên class, annotation và tên cấu hình vì các chuỗi này thường được giữ nguyên tiếng Anh trong câu tiếng Việt.

Có thể thử thêm chiến lược viết lại hoặc dịch truy vấn, nhưng phải so sánh với truy vấn gốc. Dịch tự động có thể làm sai tên API, phiên bản hoặc sắc thái của câu hỏi. Nếu dùng cả hai truy vấn, cần kết hợp và khử trùng lặp kết quả có kiểm soát.

### Mã nguồn và tài liệu API

Nếu người dùng thường hỏi “Hàm nào kiểm tra quyền truy cập?” hoặc “Tìm nơi gọi refreshToken”, embedding văn bản phổ thông có thể không đủ chính xác. Cần thử model được huấn luyện cho code search hoặc kết hợp semantic retrieval với tìm kiếm lexical trên tên symbol.

Đối với tên class, method, package, mã lỗi và hằng số, tìm kiếm chính xác thường rất hữu ích. Có thể dùng hybrid search để kết hợp điểm vector với điểm BM25 hoặc full-text search, sau đó rerank nếu cần. Đừng yêu cầu embedding phải giải quyết mọi truy vấn có định danh chính xác.

### Log, mã lỗi và bảng dữ liệu

Log thường chứa timestamp, ID, exception class, mã trạng thái và chuỗi kỹ thuật. Khi câu hỏi chứa mã lỗi cụ thể, lexical search thường tìm được kết quả chính xác hơn. Embedding giúp khi người dùng mô tả triệu chứng bằng ngôn ngữ tự nhiên, ví dụ “dịch vụ bị từ chối kết nối sau khi hết thời gian chờ”.

Với bảng, cần giữ quan hệ giữa tên cột và giá trị khi chuyển thành text. Nếu truy vấn cần so sánh số liệu hoặc lọc theo khoảng thời gian, nên truy vấn dữ liệu có cấu trúc thay vì chỉ dựa vào embedding.

## Đánh giá mô hình bằng dữ liệu của chính ứng dụng

Không nên chọn model chỉ bằng một vài câu hỏi thử hoặc điểm benchmark tổng quát. Benchmark công khai giúp thu hẹp danh sách ứng viên, nhưng bộ dữ liệu thực tế mới phản ánh ngôn ngữ, thuật ngữ, cách viết và mức độ liên quan của kho tri thức.

Một quy trình đánh giá có thể thực hiện theo các bước:

1. **Lấy mẫu tài liệu:** chọn các nguồn đại diện cho ngôn ngữ, lĩnh vực, độ dài và loại nội dung của hệ thống.
2. **Tạo tập câu hỏi:** thu thập câu hỏi thực tế hoặc viết câu hỏi từ tài liệu, gồm câu hỏi dễ, khó, đa ngôn ngữ, có từ viết tắt và truy vấn chính xác.
3. **Gán nhãn bằng chứng:** xác định chunk hoặc tài liệu nào thực sự trả lời được từng câu hỏi; nếu có thể, ghi mức độ liên quan.
4. **Giữ cố định điều kiện thử:** dùng cùng corpus, chiến lược chunking, filter, topK và vector store cho các model để so sánh công bằng.
5. **Tính metric retrieval:** đo khả năng tìm đúng tài liệu và thứ hạng của kết quả.
6. **Đánh giá đầu cuối:** đưa kết quả vào prompt và kiểm tra độ chính xác, mức độ có căn cứ, citation và khả năng từ chối khi thiếu bằng chứng.
7. **Đo vận hành:** ghi nhận thời gian embedding, độ trễ truy xuất, throughput, dung lượng vector và chi phí.

Các metric thường dùng:

| Metric | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| Recall@K | Tỷ lệ bằng chứng liên quan được tìm thấy trong K kết quả đầu | Có tìm được tài liệu cần thiết không? |
| Precision@K | Tỷ lệ kết quả trong K vị trí đầu thực sự liên quan | Kết quả có nhiều nhiễu không? |
| MRR | Thứ hạng của kết quả liên quan đầu tiên, lấy trung bình theo truy vấn | Bằng chứng đầu tiên xuất hiện sớm đến đâu? |
| nDCG@K | Chất lượng thứ hạng có xét mức độ liên quan | Các kết quả quan trọng có được xếp lên trước không? |
| Citation accuracy | Mức độ citation trỏ đúng nguồn và hỗ trợ phát biểu | Người dùng có kiểm chứng được câu trả lời không? |

Metric retrieval và metric sinh câu trả lời cần được phân tích riêng. Nếu tài liệu đúng không nằm trong top K, nguyên nhân có thể nằm ở embedding, chunking, filter hoặc truy vấn. Nếu tài liệu đúng đã có trong ngữ cảnh nhưng câu trả lời sai, cần xem prompt, mô hình chat và cách tổng hợp bằng chứng.

Ví dụ một bộ đánh giá có thể chứa:

| Câu hỏi | Bằng chứng mong đợi | Loại thử nghiệm |
|---|---|---|
| “Làm thế nào thu hồi API key?” | Mục quản lý vòng đời và thu hồi khóa | Tiếng Việt, diễn đạt lại |
| “How does token rotation work?” | Tài liệu mô tả luân chuyển token | Truy xuất xuyên ngôn ngữ |
| “Annotation nào đánh dấu bean cấu hình?” | Tài liệu Spring về cấu hình bean | Thuật ngữ kỹ thuật |
| “Lỗi ORA-xxxxx xuất hiện ở đâu?” | Log hoặc tài liệu có mã lỗi cụ thể | Tìm kiếm định danh chính xác |

Bộ đánh giá nên được lưu phiên bản và cập nhật khi corpus, model hoặc cách chunking thay đổi. Tránh chỉ dùng câu hỏi mà nhóm phát triển đã biết rõ đáp án theo một cách diễn đạt duy nhất; điều đó dễ làm kết quả đánh giá lạc quan hơn tình huống thực tế.

## Tích hợp embedding model trong Spring AI

Trong Spring AI, ứng dụng thường cấu hình provider embedding thông qua dependency và các thuộc tính tương ứng. Khi provider tạo được `EmbeddingModel`, `VectorStore` có thể sử dụng model đó để embedding tài liệu và câu hỏi. Tên thuộc tính, model ID, số chiều và các tùy chọn phụ thuộc provider.

Ví dụ dưới đây minh họa cách thêm tài liệu và truy xuất qua VectorStore. Phần cấu hình provider được cấp từ môi trường để có thể thay model theo môi trường hoặc thử nghiệm có kiểm soát.

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void index(List<Document> chunks) {
        // VectorStore dùng EmbeddingModel đã được cấu hình.
        vectorStore.add(chunks);
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

Ví dụ này giả định `VectorStore` đã được cấu hình với embedding model phù hợp và backend đã được tạo với dimension tương ứng. Trong triển khai thực tế, cần bổ sung metadata nguồn, bộ lọc quyền truy cập và xử lý trường hợp không có kết quả. Giá trị `topK(5)` chỉ là tham số minh họa, không phải giá trị tối ưu chung.

Có thể kiểm tra trực tiếp số chiều đầu ra của model khi cần chẩn đoán:

~~~java
float[] vector = embeddingModel.embed("Cách cấu hình refresh token trong Spring Security?");
int dimensions = vector.length;
~~~

Không nên chỉ kiểm tra vector có độ dài đúng là kết luận model phù hợp. Vector hợp lệ về kiểu dữ liệu vẫn có thể có chất lượng ngữ nghĩa thấp đối với tiếng Việt hoặc miền kỹ thuật của ứng dụng.

## Những điều phải giữ nhất quán khi thay model

Vector được tạo bởi một model thuộc không gian embedding của model đó. Khi thay model hoặc thay cách tiền xử lý, không thể mặc định các vector cũ vẫn tương thích.

Một lần chuyển đổi cần có kế hoạch:

- Ghi lại tên model, phiên bản, dimension, cấu hình tokenizer và cách tiền xử lý đã dùng để lập chỉ mục.
- Tạo index hoặc collection mới cho model mới để tránh trộn vector từ các không gian khác nhau.
- Tạo lại embedding cho toàn bộ chunk từ nội dung nguồn đã lưu.
- Chạy lại bộ đánh giá retrieval và end-to-end trước khi chuyển traffic.
- So sánh chi phí, độ trễ, dung lượng và chất lượng trên cùng tập truy vấn.
- Chuyển đổi có kiểm soát và giữ khả năng quay lại index cũ trong thời gian cần thiết.
- Xóa index cũ theo chính sách lưu giữ sau khi xác nhận chuyển đổi thành công.

Cũng cần đồng bộ cấu hình độ đo. Cosine similarity, dot product và Euclidean distance có đặc tính khác nhau; một số model yêu cầu vector chuẩn hóa hoặc khuyến nghị một metric cụ thể. Cấu hình vector store phải phù hợp với cách model được huấn luyện và cách backend tính điểm. Ngưỡng similarity của model này không nên sao chép nguyên sang model khác vì phân bố điểm có thể thay đổi.

## Những sai lầm thường gặp

**Chọn model chỉ vì hỗ trợ nhiều ngôn ngữ.** Danh sách ngôn ngữ không chứng minh chất lượng trên tài liệu tiếng Việt chuyên ngành. Hãy đo bằng cặp câu hỏi và bằng chứng thực tế.

**Dùng embedding model khác nhau cho index và query.** Vector có cùng số chiều vẫn có thể không cùng không gian. Chỉ dùng cách mã hóa query/document khác nhau khi model được thiết kế cho việc đó và provider hướng dẫn rõ.

**Dùng embedding để thay thế tìm kiếm chính xác.** Mã lỗi, ID, tên class và method thường cần lexical search hoặc hybrid search.

**Không kiểm tra giới hạn token.** Nội dung bị cắt trước embedding có thể làm mất phần trả lời quan trọng. Hãy đo token theo tokenizer của model và điều chỉnh chunk.

**Chỉ đo chất lượng câu trả lời cuối.** Khi retrieval kém, mô hình chat có thể đoán hoặc bù bằng kiến thức trong trọng số. Cần đánh giá riêng Recall@K, thứ hạng, citation và độ trung thực với nguồn.

**Thay model nhưng giữ index cũ.** Vector cũ có thể không còn tương thích. Cần re-embed và đánh giá lại trước khi chuyển đổi.

**Bỏ qua chi phí lập chỉ mục lại.** Model mới có thể cải thiện chất lượng nhưng chi phí tạo embedding cho toàn corpus, lưu index mới và thời gian chuyển đổi cũng cần được tính vào quyết định.

## Ghi nhớ

Hãy chọn embedding model theo ngôn ngữ của câu hỏi và tài liệu, loại nội dung cần tìm, khả năng xử lý query/document, giới hạn token, số chiều, chi phí, độ trễ và yêu cầu bảo vệ dữ liệu. Với tiếng Việt và kho tri thức kỹ thuật, cần thử cả cách diễn đạt tự nhiên, thuật ngữ tiếng Anh, tên API và truy vấn xuyên ngôn ngữ. Dùng bộ câu hỏi có nhãn để so sánh Recall@K, thứ hạng, citation và chất lượng câu trả lời; khi thay model, hãy tạo index mới và embedding lại corpus để bảo đảm các vector cùng không gian biểu diễn.

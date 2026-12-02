# Vì sao truy vấn và tài liệu phải dùng không gian embeddings tương thích

Trong tìm kiếm ngữ nghĩa, hệ thống biến tài liệu và câu hỏi thành các vector rồi so sánh chúng để tìm nội dung liên quan. Phép so sánh chỉ có ý nghĩa khi vector của câu hỏi và vector của tài liệu thuộc những không gian embedding tương thích. Nếu tài liệu được mã hóa bằng một mô hình nhưng câu hỏi lại được mã hóa bằng một mô hình khác không tương thích, kết quả có thể sai lệch ngay cả khi hai vector có cùng số chiều và phép tính cosine hay Euclidean được thực hiện chính xác.

Với Spring AI, nguyên tắc này ảnh hưởng trực tiếp đến cách cấu hình EmbeddingModel và VectorStore. Khi nạp tài liệu và khi tìm kiếm, hai luồng phải sử dụng cùng mô hình embedding hoặc cặp encoder được thiết kế để làm việc cùng nhau. Khi thay đổi mô hình, phiên bản hoặc cách tiền xử lý, cần quản lý dữ liệu vector theo phiên bản và đánh giá lại chất lượng truy xuất.

Sau bài học, bạn có thể:

- Giải thích không gian embedding là gì và vì sao hai vector cần tương thích để so sánh.
- Phân biệt điều kiện cùng số chiều với điều kiện cùng không gian ngữ nghĩa.
- Nhận diện các yếu tố tạo nên tính tương thích giữa embedding tài liệu và embedding truy vấn.
- Thiết kế luồng ingestion và similarity search nhất quán với Spring AI.
- Lập kế hoạch thay đổi mô hình embedding mà không trộn lẫn các vector không tương thích.

## 1. Không gian embedding là gì?

Embedding model là một hàm biến đổi nội dung thành vector số. Có thể mô tả một mô hình embedding bằng hàm:

    f(text) -> vector trong R^d

Trong đó d là số chiều của vector. Mỗi thành phần là một tọa độ trong không gian nhiều chiều. Mô hình học cách đặt những nội dung có quan hệ ngữ nghĩa gần nhau ở những vị trí phù hợp theo mục tiêu huấn luyện.

Ví dụ, một mô hình có thể đặt hai câu “Cách đặt lại mật khẩu?” và “Tôi quên mật khẩu, cần khôi phục tài khoản” gần nhau hơn câu “Cách trồng cây cà chua?”. Hệ thống tìm kiếm dùng cosine similarity, dot product hoặc khoảng cách Euclidean để xếp hạng các vector.

Không gian embedding không chỉ là số chiều. Nó còn bao gồm cách mô hình gán ý nghĩa cho từng tọa độ và quan hệ hình học giữa các vector. Có thể hình dung mỗi mô hình tạo ra một hệ tọa độ riêng. Hai vector được tạo trong cùng hệ tọa độ có thể được so sánh theo metric đã chọn. Hai vector từ những hệ tọa độ độc lập không tự nhiên trở nên tương thích chỉ vì chúng có cùng số tọa độ.

### Ví dụ trực quan

Giả sử mô hình A tạo vector 768 chiều và mô hình B cũng tạo vector 768 chiều. Cả hai đều trả về một mảng gồm 768 số thực. Tuy nhiên, mô hình A và B được huấn luyện độc lập nên mỗi chiều có thể biểu diễn những đặc trưng khác nhau. Một vector câu hỏi từ B không thể mặc nhiên so sánh với vector tài liệu từ A.

Một phép biến đổi hình học nhất quán áp dụng cho toàn bộ vector trong cùng một tập có thể bảo toàn một số quan hệ khoảng cách. Nhưng khi chỉ áp dụng một mô hình cho tài liệu và mô hình khác cho truy vấn, không có bảo đảm rằng các tọa độ đã được căn chỉnh. Việc cùng có 768 chiều chỉ cho biết kích thước mảng phù hợp, không chứng minh ý nghĩa của các tọa độ tương ứng.

## 2. Vì sao tài liệu và truy vấn phải ở không gian tương thích?

Quy trình retrieval có hai thời điểm:

1. **Ingestion:** chia tài liệu thành các đoạn, tạo embedding cho từng đoạn và lưu vector cùng nội dung, metadata vào VectorStore.
2. **Query:** tạo embedding cho câu hỏi, so sánh vector câu hỏi với các vector đã lưu và lấy ra những đoạn gần nhất.

Khi hai luồng dùng không gian tương thích, metric có thể phản ánh mức liên quan mà mô hình đã học. Khi hai luồng không tương thích, điểm similarity vẫn được tính ra, nhưng con số đó không còn cơ sở ngữ nghĩa đáng tin cậy.

    Tài liệu -> Document chunks -> Document encoder ----+
                                                        |
                                                        v
                                                  VectorStore
                                                        ^
                                                        |
    Câu hỏi -> Query encoder ---------------------------+
                                                        |
                                                        v
                                             Similarity search -> Top-k

Điều cần bảo đảm là document encoder và query encoder tạo vector có quan hệ hình học đã được huấn luyện hoặc cấu hình để so sánh với nhau. Với mô hình embedding đối xứng, thường dùng cùng một mô hình và cùng cấu hình. Với mô hình truy xuất bất đối xứng, encoder tài liệu và encoder truy vấn có thể khác nhau có chủ đích, nhưng phải là cặp được nhà cung cấp hoặc quá trình huấn luyện thiết kế để tương thích.

### Hậu quả khi trộn hai không gian

Giả sử kho vector chứa tài liệu được embedding bằng mô hình A, còn ứng dụng triển khai phiên bản mới và tạo embedding câu hỏi bằng mô hình B. Nếu hai mô hình không tương thích:

- Tài liệu đúng có thể nhận điểm thấp vì vector truy vấn không nằm trong hệ tọa độ phù hợp.
- Tài liệu không liên quan có thể tình cờ nhận điểm cao.
- Thứ tự top-k thay đổi thất thường theo truy vấn.
- Ngưỡng similarity được hiệu chỉnh trước đây không còn đáng tin cậy.
- Kết quả RAG có thể thiếu bằng chứng cần thiết hoặc đưa ngữ cảnh sai vào ChatModel.

Đây là lỗi nguy hiểm vì truy vấn vẫn chạy thành công về mặt kỹ thuật. Cơ sở dữ liệu vẫn trả về các hàng, vector vẫn có số chiều hợp lệ và không nhất thiết phát sinh exception. Chỉ số chất lượng truy xuất và kiểm tra nội dung mới giúp phát hiện vấn đề.

## 3. Cùng số chiều chưa đủ để bảo đảm tương thích

Số chiều là một điều kiện kỹ thuật quan trọng. Nếu schema của kho vector yêu cầu vector có d chiều, vector đầu vào phải có đúng d thành phần. Tuy nhiên, điều kiện này chỉ bảo đảm phép lưu trữ và phép toán có thể thực hiện; nó không chứng minh hai vector cùng biểu diễn trong một không gian ngữ nghĩa.

| Kiểm tra | Điều nó bảo đảm | Điều nó không bảo đảm |
|---|---|---|
| Cùng số chiều | Mảng vector có kích thước phù hợp với schema | Các chiều có cùng ý nghĩa |
| Cùng kiểu số | Có thể lưu và tính toán theo kiểu dữ liệu đã chọn | Mô hình đã được căn chỉnh |
| Cùng metric | Các vector được so sánh bằng cùng một công thức | Hai vector thuộc không gian tương thích |
| Cùng chuẩn hóa L2 | Norm được đưa về cùng quy ước độ dài | Hai không gian embedding được căn chỉnh |
| Cùng model và revision tương thích | Có cơ sở mạnh để vector dùng chung hệ tọa độ | Mọi khác biệt tiền xử lý đều đã được loại bỏ |

Ví dụ, hai mô hình đều trả về vector 1536 chiều nhưng được huấn luyện độc lập. PostgreSQL và pgvector có thể lưu chúng trong cùng kiểu cột vector(1536), nhưng truy vấn cosine giữa vector của mô hình A và B không vì thế mà có ý nghĩa ngữ nghĩa.

Chuẩn hóa L2 cũng không giải quyết được vấn đề căn chỉnh. Nó thay đổi độ lớn của vector, không học phép biến đổi để đưa hai không gian khác nhau về cùng hệ tọa độ. Đổi cosine sang Euclidean hoặc inner product cũng không sửa được sự không tương thích đó.

## 4. Những yếu tố quyết định tính tương thích

Khi thiết kế pipeline, hãy quản lý nhiều yếu tố thay vì chỉ ghi lại tên mô hình.

### 4.1. Mô hình, trọng số và phiên bản

Ghi nhận chính xác nhà cung cấp, tên model, revision hoặc phiên bản trọng số. Một tên hiển thị có thể trỏ tới phiên bản mô hình thay đổi theo thời gian. Nếu nhà cung cấp cập nhật trọng số, cách tokenize hoặc cách pooling, vector tạo ra có thể thay đổi.

Không nên giả định rằng hai model cùng họ, cùng nhà cung cấp hoặc có cùng số chiều là tương thích. Chỉ dùng chung kho vector khi tài liệu mô hình cam kết tương thích hoặc kết quả đánh giá xác nhận điều đó.

### 4.2. Vai trò encoder tài liệu và encoder truy vấn

Một số mô hình dùng cùng encoder cho cả tài liệu và truy vấn. Một số mô hình retrieval bất đối xứng được huấn luyện với hai vai trò riêng:

- Document encoder tối ưu cho đoạn nội dung được lập chỉ mục.
- Query encoder tối ưu cho câu hỏi ngắn hoặc truy vấn tìm kiếm.

Hai encoder này có thể có tên hoặc cấu hình khác nhau nhưng được huấn luyện trong cùng một hệ thống để vector đầu ra có thể so sánh. Trong trường hợp đó, dùng cùng một hàm mã hóa cho cả hai phía có thể làm giảm chất lượng. Phải tuân theo cách sử dụng được mô hình quy định.

### 4.3. Prompt, instruction và task type

Một số dịch vụ embedding cho phép thêm chỉ dẫn hoặc tiền tố theo nhiệm vụ, chẳng hạn chỉ dẫn cho đoạn tài liệu và chỉ dẫn cho truy vấn. Những chỉ dẫn này có thể là một phần của hợp đồng mô hình.

Ví dụ minh họa:

- Nội dung tài liệu được đưa qua cấu hình dành cho passage/document.
- Câu hỏi được đưa qua cấu hình dành cho query/search.

Đây là khác biệt có chủ đích nếu mô hình được huấn luyện cho cặp tác vụ đó. Nếu mô hình yêu cầu cùng một cấu hình cho cả hai phía, tự ý thêm tiền tố khác nhau có thể làm thay đổi phân bố vector. Vì vậy, cần lưu lại prompt, instruction và task type được dùng cho từng vai trò.

### 4.4. Tiền xử lý và cách tạo đầu vào

Các bước trước khi gọi mô hình cũng ảnh hưởng đến vector:

- Chuẩn hóa Unicode, chữ hoa/thường và khoảng trắng.
- Loại bỏ HTML, ký tự điều khiển hoặc nội dung lặp.
- Cách ghép tiêu đề với phần thân tài liệu.
- Giới hạn token và chiến lược cắt nội dung.
- Tokenizer, pooling và tham số đầu ra do model cung cấp.
- Chunking: kích thước đoạn, overlap và quy tắc giữ ngữ cảnh.

Chunking không nhất thiết tạo ra một không gian embedding mới, nhưng nó quyết định nội dung nào được đưa vào encoder. Nếu cách chunking thay đổi, hệ thống đang lập chỉ mục các đơn vị nội dung khác trước đây. Cần quản lý phiên bản chunking và đánh giá lại retrieval.

### 4.5. Số chiều và phép biến đổi sau embedding

Ghi lại số chiều đầu ra, kiểu dữ liệu và mọi phép biến đổi như chuẩn hóa L2, cắt chiều hoặc chiếu vector. Nếu dùng Matryoshka embedding hoặc tính năng rút gọn chiều được mô hình hỗ trợ, hãy cấu hình nhất quán và theo đúng thứ tự được tài liệu quy định.

Hai vector có cùng số chiều sau khi cắt vẫn có thể không tương thích nếu chúng được cắt từ các mô hình hoặc cấu hình khác nhau. Tương tự, nếu một bên đã chuẩn hóa và bên kia chưa chuẩn hóa, kết quả dot product và Euclidean có thể thay đổi đáng kể.

### 4.6. Metric và index

Sau khi xác nhận vector tương thích, chọn metric phù hợp với mô hình và mục tiêu:

- Cosine similarity hoặc cosine distance tập trung vào góc giữa hai vector.
- Dot product/inner product chịu ảnh hưởng của cả hướng và độ lớn nếu vector chưa chuẩn hóa.
- Euclidean distance đo khoảng cách trong không gian tọa độ.

Metric phải thống nhất với cách VectorStore truy vấn và cấu hình index. Metric đúng không thể bù cho embedding không tương thích; metric chỉ định nghĩa cách so sánh các vector đầu vào.

## 5. Thiết kế luồng nhất quán với Spring AI

Spring AI cung cấp EmbeddingModel để biến văn bản thành vector và VectorStore để quản lý việc lưu trữ, tìm kiếm các tài liệu có embedding. Trong luồng thông thường, VectorStore sử dụng cấu hình embedding model của nó khi thêm tài liệu và khi nhận câu truy vấn cho similarity search.

Một dịch vụ ứng dụng có thể giữ cùng một VectorStore cho hai thao tác:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexDocuments(List<Document> documents) {
        // VectorStore dùng cấu hình EmbeddingModel đã được inject.
        vectorStore.add(documents);
    }

    public List<Document> search(String question) {
        // Query được embedding trong cùng cấu hình VectorStore.
        return vectorStore.similaritySearch(
            SearchRequest.builder()
                .query(question)
                .topK(5)
                .build()
        );
    }
}
~~~

Điểm quan trọng của ví dụ là hai thao tác đi qua cùng cấu hình VectorStore. Khi tạo VectorStore, ứng dụng cần gắn nó với EmbeddingModel và cấu hình metric tương ứng với backend. Cách khởi tạo cụ thể phụ thuộc phiên bản Spring AI và loại VectorStore đang sử dụng.

Nếu ứng dụng tự gọi EmbeddingModel rồi lưu vector qua API cấp thấp của backend, phải bảo đảm cả đường tạo embedding tài liệu và đường tạo embedding truy vấn đều dùng đúng cấu hình model/role. Không nên để một thành phần dùng model mặc định của ứng dụng trong khi thành phần khác dùng một model được cấu hình riêng mà không có kiểm soát.

### Sơ đồ hai luồng

~~~mermaid
flowchart TD
    A[Tài liệu nguồn] --> B[Chunking và tiền xử lý]
    B --> C[Document embedding configuration]
    C --> D[VectorStore: lưu vector và metadata]
    E[Câu hỏi người dùng] --> F[Query preprocessing]
    F --> G[Query embedding configuration]
    G --> H[Similarity search]
    D --> H
    H --> I[Top-k Documents]
    I --> J[Context cho RAG]
~~~

Trong mô hình đối xứng, C và G thường dùng cùng model và cấu hình. Trong mô hình bất đối xứng, chúng có thể dùng hai cấu hình theo vai trò nhưng phải thuộc cặp encoder tương thích đã được thiết kế cho retrieval.

## 6. Quản lý phiên bản embedding trong hệ thống

Một hệ thống chạy lâu dài cần lưu thông tin về cách vector được tạo ra. Có thể quản lý cấu hình ở cấp collection/index và lưu thêm metadata ở từng bản ghi để hỗ trợ truy vết.

Ví dụ một manifest cấu hình:

~~~yaml
embeddingProfile:
  profileId: support-search-v2
  provider: example-provider
  model: example-embedding-model
  modelRevision: revision-2026-01
  documentTask: passage
  queryTask: search_query
  dimensions: 1536
  normalization: l2
  metric: cosine
  preprocessingVersion: text-cleaning-v3
  chunkingVersion: support-chunks-v2
~~~

Đây là cấu trúc minh họa để quản lý cấu hình; tên model, task và số chiều phải thay bằng giá trị thật của nhà cung cấp đang dùng. Không đưa manifest minh họa này vào production nếu chưa xác minh thông số mô hình.

Những thông tin nên quản lý gồm:

| Thuộc tính | Mục đích |
|---|---|
| Profile ID | Định danh một cấu hình embedding có thể tái tạo |
| Provider, model, revision | Biết chính xác mô hình đã tạo vector |
| Document/query task | Ghi lại vai trò encoder và instruction tương ứng |
| Dimensions | Đối chiếu với schema vector |
| Normalization và metric | Bảo đảm cách so sánh nhất quán |
| Preprocessing version | Truy vết cách làm sạch và tạo đầu vào |
| Chunking version | Truy vết kích thước và cách chia đoạn |
| Created time | Biết thời điểm dữ liệu được embedding |

Metadata ở từng document có thể chứa profile ID, nguồn dữ liệu, phiên bản tài liệu và các thuộc tính nghiệp vụ khác. Tuy nhiên, metadata filter chỉ giúp tách hoặc chọn bản ghi; nó không biến vector thuộc hai không gian khác nhau thành tương thích.

## 7. Thay đổi mô hình embedding an toàn

Khi nâng cấp mô hình hoặc thay đổi cấu hình embedding, hãy xem đó là một thay đổi dữ liệu có ảnh hưởng đến toàn bộ chỉ mục.

Một quy trình chuyển đổi có kiểm soát:

1. **Định nghĩa profile mới:** ghi rõ model/revision, vai trò query/document, số chiều, preprocessing, normalization và metric.
2. **Tạo không gian lưu trữ mới:** tạo collection, bảng hoặc namespace riêng cho profile mới. Với PostgreSQL/pgvector, kiểm tra kiểu vector, số chiều và operator class/index phù hợp.
3. **Embedding lại tài liệu:** chạy ingestion với document encoder của profile mới. Giữ lại ID tài liệu, nguồn và metadata cần thiết để đối chiếu.
4. **Kiểm tra tính đầy đủ:** đếm số tài liệu và chunk, kiểm tra vector null, số chiều, norm và profile ID.
5. **Đánh giá truy xuất:** chạy cùng tập câu hỏi và nhãn liên quan trên profile cũ và mới; so sánh chất lượng, độ trễ và chi phí.
6. **Chuyển traffic:** chỉ chuyển truy vấn sang profile mới sau khi cả dữ liệu tài liệu và encoder truy vấn đã sẵn sàng.
7. **Giữ khả năng quay lui:** duy trì index cũ trong thời gian theo dõi, rồi mới lên lịch xóa theo chính sách lưu trữ.

Không chuyển riêng query encoder sang model mới trong khi kho vẫn chứa vector tài liệu cũ, trừ khi nhà cung cấp xác nhận rõ hai phiên bản tương thích. Nếu phải chạy song song, mỗi profile cần một đường truy vấn và kho vector riêng hoặc một cơ chế phân vùng bảo đảm truy vấn chỉ so sánh các vector tương thích.

### Ví dụ với PostgreSQL và pgvector

pgvector lưu vector trong cột có số chiều được xác định. Ví dụ bảng dùng vector 1536 chiều có thể được thiết kế riêng cho một profile:

~~~sql
CREATE TABLE support_chunks_v2 (
    id BIGSERIAL PRIMARY KEY,
    content TEXT NOT NULL,
    embedding VECTOR(1536) NOT NULL,
    embedding_profile VARCHAR(100) NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);
~~~

Tên kiểu dữ liệu VECTOR ở ví dụ đại diện cho kiểu vector của pgvector. Chọn số chiều theo model thực tế. Có thể tạo index phù hợp với metric đã chọn, ví dụ HNSW cho cosine distance:

~~~sql
CREATE INDEX support_chunks_v2_embedding_hnsw
ON support_chunks_v2
USING hnsw (embedding vector_cosine_ops);
~~~

Khi truy vấn, cần dùng query embedding từ profile tương ứng với bảng này. Điều kiện lọc embedding_profile có thể hỗ trợ kiểm soát dữ liệu, nhưng cách an toàn nhất vẫn là thiết kế ranh giới lưu trữ và cấu hình ứng dụng sao cho không thể vô tình so sánh chéo các profile không tương thích.

## 8. Kiểm tra và đánh giá tính tương thích

Không nên chỉ dựa vào việc ứng dụng khởi động thành công. Hãy kiểm tra từ lúc tạo vector đến chất lượng kết quả.

### Kiểm tra cấu trúc vector

- Số chiều của vector tài liệu khớp với schema.
- Số chiều của vector truy vấn khớp với profile đang tìm kiếm.
- Mọi thành phần là số hữu hạn, không chứa NaN hoặc vô cực.
- Norm phù hợp với quy ước đã chọn nếu pipeline yêu cầu chuẩn hóa.
- Model ID, revision và profile ID được ghi nhận đúng.
- Document encoder và query encoder là cùng model hoặc cặp encoder được thiết kế để tương thích.

### Kiểm tra hành vi truy xuất

Tạo một tập đánh giá gồm câu hỏi thực tế, các tài liệu liên quan đã gán nhãn và những tài liệu dễ gây nhầm lẫn. Với mỗi profile:

1. Chạy cùng tập truy vấn.
2. Kiểm tra tài liệu liên quan có xuất hiện trong top-k không.
3. Kiểm tra thứ tự của các tài liệu liên quan.
4. Xem xét một số kết quả similarity cao nhất để phát hiện nội dung bất thường.
5. Đo độ trễ và chi phí embedding/search.

Các chỉ số thường dùng:

| Chỉ số | Ý nghĩa |
|---|---|
| Recall@k | Tỷ lệ tài liệu liên quan được tìm thấy trong top-k |
| Precision@k | Tỷ lệ tài liệu trong top-k thực sự liên quan |
| MRR | Vị trí của kết quả liên quan đầu tiên |
| nDCG@k | Chất lượng thứ tự xếp hạng khi mức độ liên quan có nhiều cấp |
| Latency | Thời gian phản hồi của truy vấn |

Nếu profile mới có điểm similarity cao nhưng Recall@k hoặc nDCG giảm, không nên kết luận rằng mô hình mới tốt hơn chỉ dựa trên điểm số thô. Điểm cosine của hai model khác nhau cũng không nhất thiết có cùng phân bố hoặc cùng ngưỡng ý nghĩa.

### Kiểm tra canary và log vận hành

Trong giai đoạn triển khai, log nên ghi profile ID, model revision, số chiều, metric, top-k và thời gian truy vấn. Tránh ghi toàn bộ nội dung nhạy cảm của câu hỏi hoặc tài liệu nếu không cần thiết. Có thể theo dõi:

- Tỷ lệ truy vấn thất bại do sai số chiều hoặc cấu hình.
- Tỷ lệ truy vấn không tìm thấy kết quả đạt ngưỡng nghiệp vụ.
- Phân bố điểm similarity/distance theo profile.
- Thời gian embedding, thời gian truy vấn và chi phí theo lượt.
- Chất lượng phản hồi downstream trong các bộ đánh giá có kiểm soát.

Ngưỡng điểm cần được hiệu chỉnh riêng cho từng profile. Không sao chép nguyên ngưỡng từ model cũ sang model mới khi chưa đánh giá.

## 9. Lỗi thường gặp

| Lỗi | Vì sao xảy ra | Cách phòng tránh |
|---|---|---|
| Dùng model mới cho query nhưng giữ vector tài liệu cũ | Hai phía có thể ở hai không gian khác nhau | Re-embed tài liệu hoặc dùng cặp phiên bản được xác nhận tương thích |
| Cho rằng cùng số chiều là đủ | Số chiều chỉ mô tả kích thước mảng | Quản lý model/revision và profile |
| Chuẩn hóa để cố sửa hai model khác nhau | Chuẩn hóa chỉ thay đổi độ lớn, không căn chỉnh hệ tọa độ | Dùng encoder tương thích hoặc xây dựng quy trình alignment được đánh giá riêng |
| Dùng sai query/document instruction | Bỏ qua thiết kế asymmetric retrieval | Áp dụng đúng task type cho từng phía |
| Thay đổi chunking nhưng không đánh giá | Đơn vị nội dung được lập chỉ mục đã thay đổi | Version hóa chunking và chạy lại retrieval evaluation |
| Trộn nhiều profile trong cùng index | Similarity search so sánh vector khác không gian | Tách collection/index hoặc phân vùng có kiểm soát |
| Dùng lại ngưỡng similarity cũ | Phân bố điểm có thể khác giữa model | Hiệu chỉnh ngưỡng theo từng profile |
| Chỉ kiểm tra ứng dụng có chạy | Lỗi tương thích thường không tạo exception | Theo dõi chỉ số retrieval và kiểm tra kết quả mẫu |

## Ghi nhớ

- Embedding space bao gồm số chiều và cách mô hình gán ý nghĩa hình học cho các tọa độ.
- Cùng số chiều là điều kiện lưu trữ, không phải bằng chứng hai mô hình tương thích.
- Tài liệu và truy vấn phải dùng cùng mô hình/cấu hình hoặc cặp document-query encoder được thiết kế để làm việc cùng nhau.
- Prompt, task type, preprocessing, số chiều, normalization và metric đều cần được quản lý rõ ràng.
- Trong Spring AI, cấu hình VectorStore phải bảo đảm ingestion và similarity search dùng đúng embedding profile.
- Khi đổi mô hình hoặc pipeline, nên tạo profile/index mới, embedding lại tài liệu, đánh giá và chuyển traffic có kiểm soát.
- Theo dõi chất lượng top-k, độ trễ và chi phí thay vì chỉ nhìn điểm similarity hoặc việc truy vấn có chạy thành công.

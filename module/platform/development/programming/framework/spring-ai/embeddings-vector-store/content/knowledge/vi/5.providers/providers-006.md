# Phân biệt chế độ biểu diễn cho truy vấn và tài liệu khi mô hình hỗ trợ

Trong tìm kiếm ngữ nghĩa, ứng dụng thường biến cả câu hỏi của người dùng và các đoạn tài liệu thành vector embedding rồi so sánh chúng trong cùng một không gian vector. Tuy nhiên, một số mô hình được huấn luyện riêng cho bài toán truy xuất bất đối xứng (asymmetric retrieval): đầu vào là câu hỏi có thể cần cách mã hóa khác với đầu vào là đoạn tài liệu.

Các chế độ này thường được gọi là query/document, search_query/search_document hoặc retrieval_query/retrieval_document. Chọn đúng chế độ giúp mô hình tạo vector phù hợp với vai trò của văn bản trong quá trình truy xuất. Bài học này giải thích cách hoạt động, ví dụ từ các nhà cung cấp và cách đưa hai chế độ vào luồng Spring AI EmbeddingModel và VectorStore.

## 1. Vì sao truy vấn và tài liệu có thể cần hai chế độ?

Hãy xét một kho tài liệu kỹ thuật. Người dùng nhập câu hỏi ngắn: “Làm sao xoay vòng API key?”. Tài liệu trong kho có thể là một đoạn dài mô tả quy trình quản lý credentials, rotate token, cập nhật secret và khởi động lại dịch vụ.

Câu hỏi và đoạn tài liệu có hình thức rất khác nhau:

- Truy vấn thường ngắn, có thể là câu hỏi, cụm từ hoặc ý định tìm kiếm.
- Tài liệu thường dài hơn, có ngữ cảnh, thuật ngữ và nhiều thông tin liên quan.
- Mục tiêu của mô hình là đặt truy vấn gần những đoạn tài liệu có khả năng trả lời nó, dù cách diễn đạt không giống nhau.

Một mô hình embedding đối xứng dùng cùng cách mã hóa cho cả hai phía. Một mô hình truy xuất bất đối xứng có thể cung cấp chỉ dẫn hoặc task riêng cho truy vấn và tài liệu để tối ưu quan hệ giữa hai loại đầu vào.

~~~mermaid
flowchart TD
    A["Đoạn tài liệu"] --> B["Document mode"]
    B --> C["Document embedding"]
    D["Câu hỏi tìm kiếm"] --> E["Query mode"]
    E --> F["Query embedding"]
    C --> G["VectorStore"]
    F --> G
    G --> H["Xếp hạng các đoạn tài liệu"]
~~~

Điểm cốt lõi là hai chế độ có thể dùng cách mã hóa khác nhau nhưng vector đầu ra vẫn phải có ý nghĩa khi so sánh với nhau. Mô hình được huấn luyện cho retrieval sẽ học cách đưa query và document liên quan về gần nhau trong không gian chung.

## 2. Phân biệt symmetric và asymmetric embedding

**Symmetric embedding** dùng cùng cách biểu diễn cho mọi đầu vào. Nếu model không công bố chế độ riêng cho truy vấn và tài liệu, ứng dụng thường gửi cả hai loại văn bản theo cùng một quy trình.

**Asymmetric embedding** phân biệt vai trò của đầu vào. Model hoặc API có thể nhận một task type, input type, prompt hoặc prefix để biết văn bản đang là truy vấn hay tài liệu.

| Khía cạnh | Symmetric | Asymmetric |
|---|---|---|
| Đầu vào | Cùng một cách xử lý | Có thể có chế độ query và document riêng |
| Chỉ dẫn | Chung cho mọi văn bản | Phụ thuộc vai trò của văn bản |
| Vector đầu ra | Cùng không gian embedding | Phải tương thích trong không gian retrieval chung |
| Trường hợp dùng | So sánh câu với câu, nhóm nội dung tương đồng | Câu hỏi tìm đoạn tài liệu, search query tìm passage |
| Yêu cầu tích hợp | Một luồng embedding chung thường đủ | Phải chọn đúng chế độ ở cả lúc ghi và lúc truy vấn |

Không phải cứ có hai loại văn bản là phải dùng hai chế độ. Chỉ bật chế độ bất đối xứng khi model card hoặc tài liệu của model chỉ rõ cách sử dụng. Tự thêm prefix hoặc tự đặt task type không được model hỗ trợ có thể làm chất lượng embedding giảm.

## 3. Hai chế độ cần được dùng đúng thời điểm

Trong pipeline RAG, quá trình embedding diễn ra ở hai thời điểm khác nhau.

### Khi nạp tài liệu

Ứng dụng tải tài liệu, chia thành các chunk, làm sạch nội dung và tạo embedding cho từng chunk. Nếu model hỗ trợ document mode, mỗi chunk cần được gửi bằng chế độ dành cho tài liệu.

~~~text
Tài liệu nguồn
    -> Chunking
    -> Tiền xử lý
    -> Embedding với DOCUMENT mode
    -> Lưu vector và metadata vào VectorStore
~~~

Document mode giúp model hiểu đầu vào là nội dung có thể được truy xuất để trả lời câu hỏi. Với một số model, chế độ này còn định hướng cách biểu diễn đoạn văn dài hoặc passage.

### Khi tìm kiếm

Khi người dùng nhập câu hỏi, ứng dụng tạo embedding cho câu hỏi bằng query mode, sau đó gửi vector truy vấn đến VectorStore để tìm các vector tài liệu gần nhất.

~~~text
Câu hỏi người dùng
    -> Tiền xử lý theo quy tắc query
    -> Embedding với QUERY mode
    -> VectorStore tìm kiếm top-k
    -> Các chunk liên quan
~~~

Nếu dùng document mode cho câu hỏi hoặc query mode cho toàn bộ tài liệu, hệ thống đã bỏ qua cách huấn luyện mà model thiết kế cho tác vụ retrieval. Kết quả vẫn có thể trả về nhưng thứ hạng có thể kém hơn.

## 4. Ví dụ về chế độ riêng ở các nhà cung cấp và dòng model

Tên chế độ không giống nhau giữa các nhà cung cấp. Cần xem tài liệu của đúng model và đúng phiên bản API.

### Cohere: input_type

Một số model embedding của Cohere hỗ trợ trường **input_type** trong yêu cầu embedding:

- **search_document**: dùng khi tạo vector cho đoạn tài liệu được lập chỉ mục.
- **search_query**: dùng khi tạo vector cho câu truy vấn tìm kiếm.

Ví dụ về ý nghĩa của hai yêu cầu:

~~~json
{
  "texts": ["Quy trình xoay vòng API key và cập nhật secret."],
  "input_type": "search_document"
}
~~~

~~~json
{
  "texts": ["Làm sao xoay vòng API key?"],
  "input_type": "search_query"
}
~~~

Đây là ví dụ minh họa payload theo ý nghĩa API; cấu trúc request thực tế, tên trường và model được hỗ trợ cần kiểm tra trong tài liệu Cohere của phiên bản đang dùng. Không truyền search_query cho toàn bộ tài liệu chỉ vì ứng dụng gọi chung một endpoint embedding.

### Google Vertex AI: task type

Một số model embedding trên Vertex AI hỗ trợ task type để mô tả mục đích của văn bản. Hai giá trị quan trọng với retrieval là:

- **RETRIEVAL_DOCUMENT**: tạo embedding cho nội dung sẽ được lưu và tìm kiếm.
- **RETRIEVAL_QUERY**: tạo embedding cho câu hỏi hoặc truy vấn.

Các task type khác có thể phục vụ phân loại, gom cụm, tìm kiếm mã nguồn hoặc tác vụ ngôn ngữ khác. Chỉ sử dụng giá trị mà model cụ thể hỗ trợ. Không phải tất cả model embedding trên Vertex AI đều hỗ trợ mọi task type.

### E5: prefix theo vai trò

Một số model trong dòng E5 hướng dẫn ứng dụng thêm prefix vào văn bản trước khi mã hóa:

~~~text
passage: Cấu hình ứng dụng để đọc API key từ secret manager.
query: Làm sao để ứng dụng đọc API key an toàn?
~~~

Prefix passage được dùng cho nội dung tài liệu; prefix query được dùng cho câu truy vấn. Prefix là một phần của quy ước input mà model đã được huấn luyện, không phải metadata tùy ý. Chỉ áp dụng cho model yêu cầu prefix này.

### Model không có chế độ riêng

Một số model hoặc API chỉ cung cấp cách tạo embedding chung. Khi tài liệu của model không mô tả query/document task, hãy gửi cả hai loại văn bản theo cùng một quy trình. Không tự thêm trường input_type, task_type hoặc prefix của một model khác.

## 5. Giữ vector truy vấn và vector tài liệu tương thích

Dùng hai chế độ không có nghĩa là tạo hai kho vector không liên quan. Với model asymmetric retrieval, query encoder và document encoder được thiết kế để kết quả có thể so sánh trong cùng không gian retrieval.

Các điều kiện cần giữ:

1. **Cùng model hoặc cặp encoder tương thích:** query mode và document mode phải thuộc cùng bộ model được thiết kế cho retrieval.
2. **Cùng số chiều:** vector truy vấn phải có số chiều phù hợp với vector đã lưu trong VectorStore.
3. **Cùng phiên bản và cấu hình:** thay model, revision hoặc tham số ảnh hưởng embedding có thể làm thay đổi không gian vector.
4. **Đúng quy tắc tiền xử lý:** giữ nhất quán cách chuẩn hóa văn bản, ngôn ngữ, prefix, loại bỏ ký tự và xử lý nội dung.
5. **Metric phù hợp:** dùng cosine, dot product hoặc Euclidean theo khuyến nghị của model và cấu hình index.
6. **Không trộn profile embedding:** các vector trong cùng tập tìm kiếm phải thuộc cùng một profile tương thích.

Ví dụ, query embedding tạo bởi model E5 với prefix query có thể được so sánh với document embedding từ cùng model dùng prefix passage. Không nên so sánh trực tiếp với vector được tạo bởi một model khác chỉ vì hai vector cùng có 768 chiều.

Số chiều giống nhau chỉ bảo đảm kích thước mảng tương thích về mặt kỹ thuật. Nó không chứng minh hai vector thuộc cùng hệ tọa độ ngữ nghĩa.

## 6. Tích hợp hai chế độ vào Spring AI

Spring AI cung cấp các abstraction như EmbeddingModel và VectorStore. Luồng thông thường là:

- Khi gọi VectorStore.add(documents), ứng dụng tạo embedding cho các Document rồi lưu vector và metadata.
- Khi gọi VectorStore.similaritySearch(request), ứng dụng tạo embedding cho nội dung query rồi tìm các vector gần nhất.

Điểm cần kiểm tra là cách EmbeddingModel cụ thể được gọi ở hai đường đi này. Nhiều cấu hình VectorStore nhận một EmbeddingModel và dùng nó cho cả ghi tài liệu lẫn embedding truy vấn. Một thuộc tính task type cố định trên bean có thể khiến cả hai phía dùng cùng một chế độ.

Vì vậy, khi model yêu cầu hai chế độ, hãy kiểm tra adapter Spring AI của đúng phiên bản đang dùng:

1. Adapter có hỗ trợ task type hoặc input type riêng cho document và query hay không?
2. VectorStore gọi overload nào khi thêm một Document, thêm một batch tài liệu và tìm kiếm bằng query?
3. Adapter có thể xác định vai trò đầu vào ở từng lần gọi hay chỉ có một option dùng chung?
4. Có cách cấu hình chính thức để phân biệt hai chế độ mà không thay đổi cách mã hóa dữ liệu hay không?

Không giả định rằng một thuộc tính tên task-type hoặc input-type có thể tự đổi giá trị theo từng phương thức. Hãy xác minh behavior của adapter và test request thực tế.

### Thiết kế một cổng embedding phân biệt vai trò

Nếu adapter không cung cấp cách chọn task theo từng lần gọi, có thể tạo một abstraction ở tầng ứng dụng để thể hiện rõ hai thao tác:

~~~java
import java.util.List;

public interface RetrievalEmbeddingGateway {

    List<float[]> embedDocuments(List<String> documentChunks);

    float[] embedQuery(String query);
}
~~~

Đây là interface do ứng dụng định nghĩa, không phải interface có sẵn của Spring AI. Adapter triển khai interface này sẽ gọi provider với chế độ tương ứng:

~~~text
embedDocuments(chunks)
    -> provider embedding API
    -> DOCUMENT mode
    -> document vectors

embedQuery(query)
    -> provider embedding API
    -> QUERY mode
    -> query vector
~~~

Ở bước tích hợp, có hai hướng triển khai:

- Tạo một adapter tương thích với EmbeddingModel, phân biệt đường gọi dành cho Document và đường gọi dành cho query. Cần xử lý cả phương thức batch nếu VectorStore dùng batch embedding.
- Tùy biến lớp lưu trữ hoặc luồng truy xuất để gọi gateway đúng chế độ, sau đó ghi hoặc tìm kiếm bằng vector đã tạo.

Hướng đầu tiên giúp giữ lại cách sử dụng VectorStore quen thuộc nếu các điểm mở rộng của phiên bản Spring AI hỗ trợ phân biệt vai trò. Hướng thứ hai phù hợp khi backend cần nhận vector do ứng dụng tạo sẵn hoặc khi abstraction chuẩn không thể biểu diễn hai chế độ.

Mã triển khai cụ thể phụ thuộc vào provider SDK, phiên bản Spring AI và VectorStore. Không nên giả định một phương thức API chung cho mọi provider; adapter phải truyền đúng task type, input type hoặc prefix theo tài liệu model.

## 7. Ví dụ luồng xử lý trong ứng dụng

Giả sử ứng dụng lưu các đoạn hướng dẫn vận hành. Khi nạp dữ liệu, gateway dùng document mode cho từng chunk:

~~~java
List<String> chunks = List.of(
    "Cấu hình API key qua secret manager.",
    "Thiết lập quyền tối thiểu cho tài khoản PostgreSQL."
);

List<float[]> documentVectors =
        embeddingGateway.embedDocuments(chunks);
~~~

Khi người dùng đặt câu hỏi, gateway dùng query mode:

~~~java
String question = "Làm thế nào để bảo vệ API key?";

float[] queryVector =
        embeddingGateway.embedQuery(question);
~~~

Hai đoạn mã trên thể hiện ranh giới trách nhiệm của ứng dụng. Để lưu documentVectors và tìm kiếm bằng queryVector, cần tích hợp với API ghi/tìm kiếm vector của backend hoặc một adapter VectorStore phù hợp. Không truyền vector đã tạo vào một API vốn mong đợi văn bản query rồi để API đó embedding lần nữa.

Trong hệ thống thực tế, nên batch các chunk tài liệu theo giới hạn provider để giảm số request và chi phí. Query thường được embedding theo từng yêu cầu tìm kiếm. Dù batch hay đơn lẻ, task type phải được giữ nguyên cho toàn bộ đầu vào cùng vai trò trong request.

## 8. Kiểm thử để phát hiện dùng sai chế độ

Kiểm thử không chỉ xác nhận API trả về vector. Cần xác nhận đúng chế độ được gọi và chất lượng xếp hạng được cải thiện trên dữ liệu của ứng dụng.

Một bộ kiểm thử hữu ích có thể bao gồm:

| Kiểm thử | Điều cần xác nhận |
|---|---|
| Document ingestion | Mọi chunk được embedding bằng document mode |
| Query retrieval | Mỗi câu hỏi được embedding bằng query mode |
| Batch ingestion | Batch không bị đổi sang query mode |
| Vector dimensions | Query và document vectors có cùng số chiều |
| Model compatibility | Cùng model family/revision và cấu hình retrieval tương thích |
| Retrieval ranking | Tài liệu đúng xuất hiện trong top-k |
| Metadata filter | Bộ lọc tenant, quyền truy cập và trạng thái tài liệu vẫn được áp dụng |
| Error handling | Lỗi provider hoặc task type không hỗ trợ được báo rõ ràng |

Có thể dùng mock provider để kiểm tra tham số request. Ví dụ, khi nạp ba chunk, xác nhận adapter gửi ba nội dung với document mode; khi tìm kiếm, xác nhận câu hỏi được gửi với query mode. Đây là cách phát hiện lỗi dispatch mà chỉ nhìn vào vector đầu ra khó nhận ra.

Sau đó, đánh giá trên tập truy vấn có nhãn liên quan. So sánh Recall@k, MRR hoặc nDCG giữa cấu hình đúng chế độ và cấu hình dùng chung một chế độ. Nên kiểm tra cả truy vấn ngắn, câu hỏi dài, từ đồng nghĩa, thuật ngữ chuyên ngành và câu hỏi có nhiều cách diễn đạt.

Không kết luận chế độ bất đối xứng tốt hơn chỉ từ một vài ví dụ. Hiệu quả phụ thuộc vào model, ngôn ngữ, cách chunking, chất lượng dữ liệu và tập truy vấn thực tế.

## 9. Thay đổi chế độ và quản lý vòng đời vector

Nếu trước đây ứng dụng đã lưu tài liệu bằng chế độ chung, sau đó chuyển sang document mode, các vector cũ có thể không còn tương thích tối ưu với query mode mới. Cần tạo lại embedding cho tài liệu theo đúng chế độ và model profile.

Một quy trình chuyển đổi có kiểm soát:

1. Ghi nhận model, revision, dimensions, document mode, query mode, preprocessing và metric hiện tại.
2. Tạo profile embedding mới với model và hai chế độ được xác định rõ.
3. Tạo lại vector tài liệu vào collection hoặc bảng mới.
4. Chạy bộ truy vấn đánh giá trên collection mới, so sánh chất lượng và độ trễ.
5. Chuyển luồng tìm kiếm sang collection mới khi kết quả đạt yêu cầu.
6. Chỉ dọn collection cũ sau khi xác nhận quá trình chuyển đổi và thời gian rollback đã kết thúc.

Không thay đổi query mode trong khi document vectors vẫn được tạo bằng một quy ước không tương thích. Nếu provider thay model hoặc thay cách xử lý đầu vào, cần xem đó là thay đổi của embedding profile và đánh giá lại toàn bộ đường truy xuất.

Có thể lưu thông tin profile trong metadata hoặc bảng quản lý riêng:

| Trường | Ví dụ |
|---|---|
| embedding_provider | Nhà cung cấp đang sử dụng |
| embedding_model | Tên model |
| model_revision | Phiên bản hoặc revision |
| embedding_dimensions | Số chiều vector |
| document_task | search_document hoặc RETRIEVAL_DOCUMENT |
| query_task | search_query hoặc RETRIEVAL_QUERY |
| preprocessing_version | Phiên bản quy tắc chuẩn hóa/chunking |
| distance_metric | Metric truy xuất |

Giá trị cụ thể cần được ghi theo quy ước của provider. Metadata giúp truy vết và vận hành; nó không thay thế việc bảo đảm vector trong cùng index tương thích với nhau.

## 10. Các lỗi thường gặp

**Dùng cùng một task cho query và document.** Điều này bỏ qua hướng dẫn retrieval của model. Hãy xác minh chế độ được gửi ở cả hai thời điểm: ingestion và search.

**Đảo ngược hai task.** Nếu gửi câu hỏi bằng document mode và đoạn văn bằng query mode, ứng dụng đang dùng sai quy ước đầu vào. Hãy kiểm thử request ở tầng adapter thay vì chỉ kiểm tra kết quả cuối.

**Tự thêm prefix cho mọi model.** Prefix như query: và passage: chỉ có ý nghĩa với model được huấn luyện theo quy ước đó. Với provider dùng task type hoặc model đối xứng, prefix không phù hợp có thể làm giảm chất lượng.

**Cho rằng mọi Spring AI provider đều hỗ trợ chế độ riêng.** Abstraction chung không bảo đảm mọi adapter có cùng tham số. Kiểm tra tài liệu và API của đúng phiên bản trước khi thiết kế cấu hình.

**Chỉ đổi query mode mà không tạo lại document vectors.** Hai phía có thể mất tính tương thích với dữ liệu đã lập chỉ mục. Khi đổi embedding profile, cần lập kế hoạch re-embedding tài liệu.

**Trộn vector từ nhiều model trong một index.** Cùng số chiều không có nghĩa là cùng không gian ngữ nghĩa. Tách collection hoặc version dữ liệu khi model profile không tương thích.

**Không kiểm thử batch path.** Ingestion thường gửi nhiều chunk trong một request. Nếu chỉ override hoặc cấu hình đường gọi đơn lẻ, batch có thể đi qua chế độ mặc định và tạo dữ liệu sai.

**Đặt ngưỡng similarity mà không đánh giá lại.** Phân bố điểm có thể thay đổi khi chuyển task hoặc model. Hiệu chỉnh lại threshold và top-k trên tập truy vấn có nhãn.

## 11. Quy trình áp dụng

Khi tích hợp một model hỗ trợ query/document modes vào Spring AI, thực hiện theo trình tự:

1. Đọc model card để xác định model có hỗ trợ asymmetric retrieval hay không.
2. Ghi rõ chế độ, prefix hoặc task type cần dùng khi embedding tài liệu và truy vấn.
3. Kiểm tra Spring AI adapter có hỗ trợ truyền chế độ theo từng vai trò hay không.
4. Xác minh VectorStore gọi đường embedding nào khi add document, batch document và similarity search.
5. Nếu cần, xây adapter hoặc gateway để phân biệt document embedding và query embedding.
6. Tạo một tập tài liệu nhỏ, nạp bằng document mode và tìm kiếm bằng query mode.
7. Kiểm tra số chiều, metric, metadata filter và thứ hạng kết quả.
8. Đánh giá Recall@k, MRR hoặc nDCG trên tập dữ liệu đại diện.
9. Ghi lại embedding profile và lập kế hoạch re-embedding khi có thay đổi.

Khi model hỗ trợ hai chế độ, việc phân biệt đúng vai trò của đầu vào là một phần của hợp đồng dữ liệu giữa EmbeddingModel và VectorStore. Quản lý rõ hai đường embedding giúp hệ thống tìm kiếm tận dụng đúng cách huấn luyện của model, đồng thời giữ cho dữ liệu đã lập chỉ mục tương thích trong suốt vòng đời vận hành.

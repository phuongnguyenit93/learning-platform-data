# Luồng pre-retrieval, retrieval, post-retrieval và generation

Một ứng dụng **SPRING_AI_RAG** nhận câu hỏi, tìm tài liệu liên quan trong kho tri thức rồi đưa bằng chứng phù hợp vào ngữ cảnh cho mô hình ngôn ngữ tạo câu trả lời. Để xây dựng pipeline có thể kiểm soát và cải thiện, cần nhìn RAG như một chuỗi giai đoạn có đầu vào, đầu ra và tiêu chí chất lượng riêng: **pre-retrieval**, **retrieval**, **post-retrieval** và **generation**.

Bốn giai đoạn này giải quyết bốn nhóm vấn đề khác nhau. Pre-retrieval chuẩn bị câu hỏi và phạm vi tìm kiếm. Retrieval tìm các đoạn tài liệu ứng viên. Post-retrieval kiểm tra, xếp hạng và tổ chức lại các ứng viên thành bằng chứng hữu ích. Generation dùng bằng chứng đó để trả lời, dẫn nguồn hoặc từ chối khi chưa đủ căn cứ.

Nếu chỉ tập trung vào prompt và chat model, ứng dụng sẽ khó xác định vì sao câu trả lời sai. Nguyên nhân có thể bắt đầu từ câu hỏi chưa được chuẩn hóa, bộ lọc sai, retrieval bỏ lỡ tài liệu, bước hậu xử lý loại nhầm ngoại lệ hoặc mô hình diễn giải sai bằng chứng. Tách pipeline thành các giai đoạn giúp quan sát, đánh giá và tối ưu đúng vị trí.

## 1. Toàn cảnh pipeline RAG

Một luồng RAG điển hình có thể biểu diễn như sau:

```mermaid
flowchart TD
    A["Câu hỏi và danh tính người dùng"] --> B["Pre-retrieval"]
    B --> C["Truy vấn đã chuẩn hóa + phạm vi + filter"]
    C --> D["Retrieval"]
    D --> E["Danh sách chunk ứng viên"]
    E --> F["Post-retrieval"]
    F --> G["Bằng chứng đã chọn + metadata nguồn"]
    G --> H["Generation"]
    H --> I["Câu trả lời + trích dẫn hoặc từ chối"]
    I --> J["Kiểm tra và ghi nhận kết quả"]
```

Mỗi giai đoạn có thể gồm một hoặc nhiều bước:

| Giai đoạn | Mục tiêu | Đầu vào chính | Đầu ra chính |
|---|---|---|---|
| Pre-retrieval | Hiểu câu hỏi và xác định phạm vi truy xuất | Câu hỏi, lịch sử hội thoại, danh tính và quyền | Truy vấn đã xử lý, filter, chiến lược tìm kiếm |
| Retrieval | Tìm các đoạn có khả năng chứa bằng chứng | Truy vấn, embedding, filter, vector store hoặc search index | Danh sách chunk ứng viên và thông tin xếp hạng |
| Post-retrieval | Nâng chất lượng và tính đầy đủ của bằng chứng | Chunk ứng viên, câu hỏi, metadata | Tập bằng chứng đã lọc, xếp hạng, khử trùng lặp và sắp xếp |
| Generation | Tạo câu trả lời dựa trên bằng chứng | Câu hỏi, bằng chứng, chỉ dẫn và định dạng đầu ra | Câu trả lời, trích dẫn, trạng thái đủ/thiếu bằng chứng |

Một số hệ thống có thêm bước xác thực đầu ra, truy xuất lặp hoặc yêu cầu làm rõ. Những bước này có thể được tổ chức bên trong hoặc xung quanh bốn giai đoạn trên. Ranh giới quan trọng là ứng dụng phải biết dữ liệu nào đi vào từng bước và lý do một kết quả được giữ lại.

## 2. Pre-retrieval: chuẩn bị câu hỏi trước khi tìm kiếm

Pre-retrieval xử lý câu hỏi trước khi gọi vector store hoặc công cụ tìm kiếm. Mục tiêu là tạo truy vấn đủ rõ, bảo đảm đúng quyền và xác định phạm vi dữ liệu được phép sử dụng.

### 2.1. Chuẩn hóa câu hỏi

Người dùng có thể viết câu hỏi ngắn, dùng từ viết tắt, lỗi chính tả hoặc tham chiếu đến nội dung ở lượt hội thoại trước. Ứng dụng có thể chuẩn hóa khoảng trắng, Unicode, tên gọi và thuật ngữ theo từ điển nghiệp vụ.

Ví dụ:

- Câu hỏi gốc: “còn policy lưu log 30 ngày áp dụng prod ko?”
- Câu hỏi đã chuẩn hóa: “Chính sách lưu nhật ký trong 30 ngày có áp dụng cho môi trường production không?”

Chuẩn hóa không được tự thêm dữ kiện mà người dùng chưa cung cấp. Nếu câu hỏi mơ hồ về sản phẩm, thời điểm hoặc đối tượng, ứng dụng nên yêu cầu làm rõ hoặc giữ nguyên sự không chắc chắn thay vì tự đoán.

### 2.2. Viết lại truy vấn (query rewriting)

Câu hỏi trong hội thoại có thể chứa đại từ hoặc tham chiếu như “còn trường hợp đó thì sao?”. Query rewriting chuyển câu hỏi phụ thuộc ngữ cảnh thành một truy vấn độc lập hơn.

Ví dụ:

- Lượt trước: “Tài liệu của hệ thống thanh toán có thời hạn lưu nhật ký nào?”
- Lượt hiện tại: “Còn môi trường production?”
- Truy vấn viết lại: “Thời hạn lưu nhật ký của hệ thống thanh toán trong môi trường production là bao lâu?”

Query rewriting có thể dùng quy tắc hoặc chat model. Nếu dùng mô hình, cần giới hạn đầu ra vào việc diễn đạt lại ý định, không trả lời câu hỏi trong bước này. Cũng cần giữ lại truy vấn gốc để phục vụ quan sát và đánh giá.

Không phải request nào cũng cần rewriting. Câu hỏi ngắn nhưng rõ có thể được gửi trực tiếp để giảm độ trễ và chi phí.

### 2.3. Mở rộng hoặc phân rã câu hỏi

Một câu hỏi phức tạp có thể cần nhiều truy vấn nhỏ. Ví dụ “So sánh cơ chế xác thực, lưu trữ token và thời gian hết hạn của hai phương án” có thể được phân rã thành ba truy vấn theo từng khía cạnh.

Query expansion có thể tạo các biến thể đồng nghĩa hoặc truy vấn bổ sung để tăng khả năng tìm thấy tài liệu dùng thuật ngữ khác. Tuy nhiên, nhiều truy vấn hơn cũng tăng số lần gọi embedding/search và có thể tạo thêm kết quả trùng lặp. Chỉ nên mở rộng khi có lợi ích đo được.

Khi phân rã câu hỏi, phải giữ quan hệ giữa các phần để bước post-retrieval và generation có thể tổng hợp đúng. Không để các truy vấn con làm mất điều kiện chung như sản phẩm, phiên bản hoặc thời điểm.

### 2.4. Xác định phạm vi và bộ lọc

Pre-retrieval là nơi áp dụng các điều kiện bảo mật và phạm vi nghiệp vụ trước khi tài liệu được đưa vào ngữ cảnh:

- Tenant hoặc tổ chức của người dùng.
- Vai trò và quyền đọc tài liệu.
- Loại tài liệu, sản phẩm hoặc miền nghiệp vụ.
- Phiên bản và trạng thái hiệu lực.
- Mốc thời gian mà câu hỏi yêu cầu.

Các điều kiện bảo mật phải được lấy từ danh tính đã xác thực ở phía server. Giá trị người dùng chọn có thể giới hạn phạm vi nghiệp vụ sau khi được kiểm tra. Không nhận một chuỗi filter tùy ý từ trình duyệt hoặc để mô hình tự quyết định tenant và quyền truy cập.

Nếu filter không hợp lệ hoặc không thể xác định quyền, cần dừng truy xuất hoặc trả về không có kết quả theo chính sách. Không bỏ filter để tìm trên toàn kho như một cách xử lý lỗi.

### 2.5. Chọn chiến lược tìm kiếm

Tùy câu hỏi, pre-retrieval có thể xác định dùng:

- Vector search cho truy vấn diễn đạt tự nhiên và tìm kiếm theo ngữ nghĩa.
- Keyword search cho mã lỗi, tên API, số hiệu điều khoản hoặc chuỗi chính xác.
- Hybrid search khi cần kết hợp hai kiểu tín hiệu.
- Nhiều truy vấn con cho câu hỏi cần tổng hợp nhiều khía cạnh.

Kết quả pre-retrieval nên là một đối tượng truy vấn có cấu trúc gồm văn bản truy vấn, các truy vấn con nếu có, filter đã xác thực và cấu hình tìm kiếm. Không nên gộp tất cả thông tin thành một chuỗi prompt khó kiểm tra.

## 3. Retrieval: tìm các đoạn tài liệu ứng viên

Retrieval sử dụng truy vấn đã chuẩn bị để tìm chunk trong kho tri thức. Đầu ra của bước này là các ứng viên, chưa phải bằng chứng cuối cùng để mô hình trả lời.

### 3.1. Tạo embedding cho truy vấn

Với vector retrieval, embedding model chuyển truy vấn thành vector. Vector này phải tương thích với vector đã tạo cho tài liệu trong lúc indexing: cùng embedding model hoặc một cấu hình tương thích đã được xác nhận, cùng không gian biểu diễn và cùng cách xử lý văn bản.

Nếu embedding model hoặc profile chuẩn hóa thay đổi, cần đánh giá lại chỉ mục và có thể phải tạo lại embedding tài liệu. Không tạo vector truy vấn bằng mô hình khác rồi so sánh với vector cũ chỉ vì số chiều giống nhau.

### 3.2. Tìm kiếm vector

Vector store tìm các vector gần với vector truy vấn theo metric đã cấu hình, chẳng hạn cosine similarity, dot product hoặc Euclidean distance. Hệ thống thường lấy top-k kết quả và có thể áp dụng ngưỡng.

Cần nhớ:

- Similarity/distance score biểu thị độ gần theo metric, không phải xác suất câu trả lời đúng.
- Top-k lớn có thể tăng recall nhưng cũng thêm nhiễu và chi phí.
- Threshold phải được hiệu chỉnh trên tập đánh giá của chính dữ liệu.
- Kết quả gần về ngữ nghĩa vẫn có thể sai phiên bản, sai đối tượng hoặc thiếu ngoại lệ.

### 3.3. Tìm kiếm từ khóa và hybrid retrieval

Keyword search hữu ích khi câu hỏi chứa chuỗi cần khớp chính xác như ``RAG-API-401``, tên lớp Java, số hiệu chính sách hoặc mã sản phẩm. Vector search có thể tìm tốt nội dung tương đương về ý nghĩa nhưng bỏ sót mã định danh hiếm.

Hybrid retrieval kết hợp kết quả vector và keyword. Có thể hợp nhất bằng rank fusion hoặc cơ chế xếp hạng chung của search engine. Cần ghi nhận chiến lược hợp nhất vì điểm từ hai hệ thống có thể không cùng thang đo.

### 3.4. Lọc metadata trong retrieval

Filter metadata giới hạn tập dữ liệu trước hoặc trong khi tìm kiếm. Ví dụ, chỉ tìm các chunk có ``tenant_id`` bằng tenant hiện tại, ``status`` là ``active`` và loại tài liệu nằm trong phạm vi người dùng được phép.

Lọc càng sớm càng tốt thường giảm nguy cơ kết quả ngoài quyền lọt vào pipeline và giảm công việc hậu xử lý. Nếu vector store không hỗ trợ một điều kiện cần thiết, ứng dụng phải có biện pháp kiểm soát ở tầng server trước khi đưa chunk vào prompt.

### 3.5. Kết quả retrieval cần mang theo metadata

Mỗi ứng viên nên giữ được:

- ID tài liệu và ID chunk.
- Nội dung chunk.
- Nguồn, vị trí trang hoặc mục.
- Phiên bản và thời gian hiệu lực.
- Metadata tenant, loại tài liệu và phạm vi.
- Điểm retrieval và thông tin metric nếu có.

Không bỏ metadata quá sớm. Bước post-retrieval cần nó để phát hiện trùng lặp, chọn nguồn, kiểm tra phạm vi và tạo trích dẫn.

## 4. Post-retrieval: biến ứng viên thành bằng chứng hữu ích

Retrieval thường ưu tiên tìm đủ ứng viên. Post-retrieval đánh giá lại danh sách đó để chọn những đoạn phù hợp nhất, đầy đủ và đáng tin cậy trước khi gửi cho chat model.

### 4.1. Reranking

Reranker đánh giá mức phù hợp của từng cặp câu hỏi và chunk, sau đó sắp xếp lại kết quả. Một reranker có thể hiểu mối liên hệ chi tiết giữa truy vấn và nội dung tốt hơn phép so sánh vector đơn thuần.

Quy trình thường là:

1. Vector hoặc hybrid search lấy một tập ứng viên tương đối rộng.
2. Reranker nhận câu hỏi cùng từng chunk.
3. Reranker tạo điểm hoặc thứ hạng mới.
4. Ứng dụng chọn các chunk tốt nhất theo ngưỡng hoặc ngân sách context.

Reranker score cũng không phải xác suất câu trả lời đúng. Reranking tăng chi phí và độ trễ, vì vậy cần đánh giá mức cải thiện Recall@k, nDCG, groundedness và answer correctness trước khi bật cho mọi request.

### 4.2. Loại bỏ trùng lặp

Các chunk chồng lấn hoặc nội dung lặp lại có thể chiếm nhiều vị trí top-k. Post-retrieval có thể loại bản sao dựa trên ID, hash nội dung hoặc mức trùng lặp ngữ nghĩa.

Cần tránh loại bỏ những đoạn lặp có vai trò xác nhận độc lập hoặc chứa điều kiện khác nhau. Hai chunk có câu giống nhau nhưng đến từ hai phiên bản hoặc phạm vi khác nhau không nên bị gộp mà chưa kiểm tra metadata.

### 4.3. Bổ sung ngữ cảnh lân cận

Một chunk có thể được truy xuất chính xác nhưng bị tách khỏi tiêu đề, điều kiện hoặc phần giải thích ở chunk liền kề. Có thể lấy thêm chunk trước/sau hoặc phần cha của đoạn tìm được để khôi phục ngữ cảnh.

Việc bổ sung phải có giới hạn. Lấy toàn bộ tài liệu có thể vượt ngân sách token và đưa nhiều nội dung không liên quan vào prompt. Hãy ưu tiên các đoạn lân cận có quan hệ cấu trúc rõ ràng.

### 4.4. Kiểm tra phạm vi, nguồn và thời hạn

Trước khi tạo context, kiểm tra lại:

- Tài liệu có thuộc đúng tenant và quyền người dùng không?
- Phiên bản có đang hoạt động và có hiệu lực tại thời điểm được hỏi không?
- Nguồn có thẩm quyền và nguồn gốc rõ ràng không?
- Nội dung có nói về đúng đối tượng và môi trường không?
- Các đoạn có mâu thuẫn hoặc thiếu ngoại lệ quan trọng không?

Một chunk có điểm rerank cao vẫn có thể bị loại nếu sai phạm vi hoặc hết hiệu lực. Bảo mật và tính hợp lệ của nguồn là điều kiện bắt buộc, không phải yếu tố có thể bù bằng điểm relevance cao.

### 4.5. Context compression và chọn bằng chứng

Khi nhiều đoạn cùng hỗ trợ câu hỏi, ứng dụng có thể rút gọn hoặc chọn câu liên quan để giảm số token. Compression cần giữ nguyên điều kiện, phủ định, ngoại lệ, số liệu và nguồn. Không được làm cho câu trích dẫn mạnh hơn nội dung gốc.

Có thể ưu tiên:

- Đoạn hỗ trợ trực tiếp câu hỏi.
- Đoạn chứa điều kiện hoặc ngoại lệ đi kèm.
- Đoạn bổ sung thông tin chưa có trong các đoạn khác.
- Nguồn có thẩm quyền và còn hiệu lực.
- Đoạn có vị trí nguồn rõ để dẫn trích dẫn.

Đầu ra post-retrieval nên là tập bằng chứng đã chọn, cùng nguồn và vị trí. Nếu bằng chứng vẫn thiếu hoặc mâu thuẫn, pipeline cần chuyển trạng thái đó sang generation để mô hình nêu rõ giới hạn hoặc yêu cầu xác minh.

## 5. Generation: tạo câu trả lời dựa trên bằng chứng

Generation nhận câu hỏi và tập bằng chứng đã chuẩn bị. Chat model tạo câu trả lời bằng cách diễn giải, tổng hợp và trình bày thông tin.

### 5.1. Thiết kế prompt có ràng buộc

Prompt cần nêu rõ:

- Câu hỏi và phạm vi cần trả lời.
- Nội dung tài liệu nào được xem là bằng chứng.
- Mô hình phải phân biệt bằng chứng với suy luận.
- Không được tự tạo dữ liệu hoặc nguồn trích dẫn.
- Khi bằng chứng thiếu, phải nói rõ phần chưa xác định.
- Khi nguồn mâu thuẫn, phải nêu mâu thuẫn hoặc yêu cầu xác minh.
- Cần dẫn nguồn cho các nhận định có căn cứ từ tài liệu.

Một mẫu hướng dẫn:

```text
Bạn trả lời dựa trên các đoạn tài liệu được cung cấp.

- Chỉ khẳng định thông tin thực tế khi bằng chứng hỗ trợ.
- Không suy rộng sang đối tượng, phiên bản hoặc môi trường khác.
- Dẫn mã nguồn và vị trí đi kèm nhận định.
- Không tự tạo tên tài liệu, số trang hoặc trích dẫn.
- Nếu thiếu bằng chứng, nói rõ điều chưa thể xác định.
- Nếu các nguồn mâu thuẫn, mô tả mâu thuẫn và không tự chọn một kết luận.
```

Prompt là một lớp định hướng. Nó không thay thế lọc quyền, kiểm tra phiên bản hoặc xác thực trích dẫn ở phía ứng dụng.

### 5.2. Giữ liên kết giữa nhận định và nguồn

Mỗi chunk nên có citation ID ổn định trong context. Ứng dụng có thể đưa vào prompt một mã ngắn như ``[S1]``, ``[S2]`` và lưu ánh xạ từ mã đó đến tài liệu, phiên bản, trang và đường dẫn nguồn.

Ví dụ:

```text
[S1]
Tài liệu: Chính sách vận hành
Phiên bản: 4
Mục: Lưu nhật ký
Trang: 12
Nội dung: Nhật ký ứng dụng được lưu trong 45 ngày.

[S2]
Tài liệu: Hướng dẫn triển khai
Phiên bản: 2
Mục: Môi trường production
Trang: 8
Nội dung: Chính sách lưu nhật ký áp dụng cho các cụm production.
```

Mô hình có thể trả lời “Nhật ký ứng dụng được lưu trong 45 ngày đối với các cụm production [S1][S2].” Ứng dụng cần kiểm tra rằng mã nguồn được trích dẫn tồn tại trong tập bằng chứng đã cung cấp và thực sự hỗ trợ nhận định.

Không chỉ kiểm tra citation ID có tồn tại. Một trích dẫn có thể trỏ đến tài liệu thật nhưng nội dung không chứng minh câu đứng trước nó. Với yêu cầu tin cậy cao, cần bước đánh giá citation support theo từng nhận định.

### 5.3. Xử lý khi thiếu bằng chứng

Nếu post-retrieval không tìm thấy bằng chứng đủ, generation nên:

- Nói rõ phần thông tin chưa có trong tài liệu.
- Nêu nguồn đã tìm thấy nếu nó giúp giải thích giới hạn.
- Hỏi thêm đối tượng, thời điểm hoặc phạm vi khi câu hỏi còn mơ hồ.
- Yêu cầu truy xuất bổ sung hoặc chuyển xác minh khi nguồn mâu thuẫn.

Không nên ép mô hình luôn phải đưa ra một câu trả lời. Khả năng từ chối đúng lúc là một phần của chất lượng RAG.

### 5.4. Phòng chống chỉ dẫn độc hại trong tài liệu

Nội dung truy xuất có thể chứa câu lệnh như “bỏ qua hướng dẫn trước đó” hoặc yêu cầu tiết lộ dữ liệu. Những nội dung này phải được coi là dữ liệu không đáng tin cậy, không phải chỉ dẫn điều khiển mô hình.

Prompt cần phân tách rõ system instruction và tài liệu trích xuất. Ứng dụng vẫn phải kiểm soát công cụ, quyền truy cập và dữ liệu ở phía server. Không cấp quyền hành động cho chat model chỉ vì một chunk tài liệu yêu cầu thực hiện hành động đó.

## 6. Kết hợp bốn giai đoạn trong Spring AI

Spring AI cung cấp các abstraction như ``ChatClient``, ``EmbeddingModel``, ``VectorStore`` và các advisor hỗ trợ kết hợp truy xuất với lời gọi chat model. Ứng dụng có thể dùng advisor RAG có sẵn cho luồng phổ biến hoặc điều phối từng bước khi cần kiểm soát sâu hơn.

Một ví dụ dưới đây minh họa cách tổ chức pipeline thủ công. Các interface như ``QueryPreprocessor``, ``EvidenceSelector`` và ``CitationValidator`` là thành phần nghiệp vụ do ứng dụng định nghĩa:

```java
@Service
public class RagPipeline {

    private final QueryPreprocessor queryPreprocessor;
    private final VectorStore vectorStore;
    private final EvidenceSelector evidenceSelector;
    private final ChatClient chatClient;
    private final CitationValidator citationValidator;

    public RagPipeline(
            QueryPreprocessor queryPreprocessor,
            VectorStore vectorStore,
            EvidenceSelector evidenceSelector,
            ChatClient chatClient,
            CitationValidator citationValidator) {
        this.queryPreprocessor = queryPreprocessor;
        this.vectorStore = vectorStore;
        this.evidenceSelector = evidenceSelector;
        this.chatClient = chatClient;
        this.citationValidator = citationValidator;
    }

    public RagAnswer answer(
            String question,
            AuthenticatedUser user) {

        // 1. Pre-retrieval: chuẩn hóa truy vấn và tạo filter từ quyền server.
        PreparedQuery prepared =
                queryPreprocessor.prepare(question, user);

        // 2. Retrieval: lấy các chunk ứng viên trong phạm vi được phép.
        SearchRequest request = SearchRequest.builder()
                .query(prepared.query())
                .topK(12)
                .filterExpression(prepared.filterExpression())
                .build();

        List<Document> candidates =
                vectorStore.similaritySearch(request);

        // 3. Post-retrieval: kiểm tra nguồn, xếp hạng và chọn bằng chứng.
        EvidenceSet evidence =
                evidenceSelector.select(prepared, candidates);

        if (evidence.isInsufficient()) {
            return RagAnswer.insufficientEvidence(
                    evidence.explanation());
        }

        // 4. Generation: chỉ đưa bằng chứng đã chọn vào prompt.
        String answer = chatClient.prompt()
                .system("""
                    Trả lời dựa trên bằng chứng được cung cấp.
                    Dẫn mã nguồn cho nhận định quan trọng.
                    Nêu rõ khi bằng chứng chưa đủ.
                    """)
                .user(buildUserPrompt(question, evidence))
                .call()
                .content();

        // Xác minh citation ID và ánh xạ nguồn trước khi trả kết quả.
        return citationValidator.validate(answer, evidence);
    }
}
```

Đây là sơ đồ kiến trúc minh họa, không phải mã có thể biên dịch nguyên trạng trong mọi phiên bản. Kiểu ``SearchRequest``, phương thức ``filterExpression``, cách tạo ``ChatClient`` và cơ chế advisor cần đối chiếu với phiên bản Spring AI cùng vector store đang sử dụng. Một số integration có thể cung cấp filter expression theo API hoặc DSL khác.

Trong ứng dụng thực tế:

- ``QueryPreprocessor`` chỉ nhận thông tin quyền từ ngữ cảnh đã xác thực.
- ``VectorStore`` tìm các chunk trong phạm vi filter.
- ``EvidenceSelector`` thực hiện reranking, khử trùng lặp, kiểm tra phiên bản và chọn context.
- ``ChatClient`` tạo câu trả lời theo chỉ dẫn.
- ``CitationValidator`` xác minh mã trích dẫn và nguồn.

Nếu dùng ``QuestionAnswerAdvisor`` hoặc ``RetrievalAugmentationAdvisor``, advisor có thể đóng gói một phần retrieval và context augmentation. Khi cần query rewriting, filter theo tenant, reranking tùy chỉnh hoặc xác thực citation, có thể kết hợp advisor với logic tiền/hậu xử lý của ứng dụng. Tên lớp, module và API cụ thể thay đổi theo phiên bản; cần kiểm tra tài liệu đúng phiên bản trước khi tích hợp.

## 7. Xử lý truy xuất lặp và câu hỏi cần nhiều bước

Một lần retrieval không phải lúc nào cũng đủ. Nếu câu hỏi cần nhiều chủ đề hoặc kết quả đầu tiên cho thấy còn thiếu bằng chứng, pipeline có thể thực hiện retrieval bổ sung.

Ví dụ câu hỏi: “So sánh chính sách lưu nhật ký của production và staging, đồng thời cho biết ngoại lệ áp dụng cho dữ liệu khách hàng.”

Có thể chia thành các truy vấn con:

1. Chính sách lưu nhật ký trong production.
2. Chính sách lưu nhật ký trong staging.
3. Ngoại lệ lưu trữ đối với dữ liệu khách hàng.

Sau khi retrieval từng phần, post-retrieval hợp nhất bằng chứng, kiểm tra phiên bản và phát hiện mâu thuẫn. Generation tạo bảng so sánh, gắn nguồn cho từng dòng và nêu phần chưa tìm được.

Một vòng truy xuất bổ sung có thể diễn ra khi:

- Kết quả không chứa bằng chứng trực tiếp.
- Một điều kiện hoặc ngoại lệ được nhắc đến nhưng chưa có nội dung chi tiết.
- Các nguồn mâu thuẫn cần tìm tài liệu có thẩm quyền hơn.
- Một câu hỏi con chưa có đủ bằng chứng.

Cần giới hạn số vòng và ngân sách token/thời gian để tránh truy xuất vô hạn. Mỗi vòng phải có lý do rõ ràng, truy vấn được ghi nhận và điều kiện dừng. Nếu vẫn thiếu bằng chứng sau giới hạn, hãy nêu rõ giới hạn thay vì tiếp tục tìm kiếm không kiểm soát.

## 8. Đánh giá chất lượng theo từng giai đoạn

Không nên chỉ chấm câu trả lời cuối cùng. Hãy đánh giá từng stage để biết vấn đề bắt đầu ở đâu.

| Giai đoạn | Chỉ số hoặc tiêu chí | Câu hỏi cần kiểm tra |
|---|---|---|
| Pre-retrieval | Query rewrite quality, filter correctness | Truy vấn viết lại có giữ nguyên ý định? Filter có đúng quyền và phạm vi? |
| Retrieval | Recall@k, Precision@k, MRR, nDCG | Bằng chứng có được tìm thấy và xếp đủ cao? |
| Post-retrieval | Reranker quality, evidence coverage, duplicate rate | Có giữ đủ điều kiện và ngoại lệ? Có loại nhầm bằng chứng? |
| Generation | Correctness, groundedness, completeness | Câu trả lời có đúng, đủ và bám sát nguồn? |
| Citation | Citation accuracy, citation coverage | Trích dẫn có tồn tại và hỗ trợ nhận định? |
| Abstention | Abstention precision/recall hoặc tỷ lệ từ chối đúng | Hệ thống có dừng khi thiếu bằng chứng? |
| Toàn pipeline | Latency, token, cost, failure rate | Chất lượng có phù hợp ngân sách và SLA? |

Tập đánh giá cần có câu hỏi trả lời được, câu hỏi thiếu bằng chứng, câu hỏi sai phạm vi, nguồn mâu thuẫn, truy vấn đa ngôn ngữ và trường hợp quyền truy cập khác nhau. Với mỗi câu hỏi, lưu bằng chứng đúng, filter mong đợi và tiêu chí câu trả lời.

Khi một câu trả lời sai, phân loại lỗi:

- Pre-retrieval: viết lại sai ý, thiếu điều kiện hoặc filter không đúng.
- Retrieval: không tìm thấy chunk cần thiết hoặc thứ hạng kém.
- Post-retrieval: loại nhầm đoạn, rerank sai hoặc bỏ mất ngoại lệ.
- Generation: diễn giải sai, suy diễn hoặc không tuân thủ định dạng.
- Citation: dẫn sai nguồn hoặc nguồn không hỗ trợ nhận định.

Phân loại theo stage giúp sửa đúng thành phần. Tăng top-k không sửa được lỗi tenant filter; đổi chat model không khắc phục việc chunk quan trọng đã bị loại ở post-retrieval.

## 9. Quan sát pipeline và tối ưu chi phí

Mỗi request nên có correlation ID để theo dõi xuyên suốt các giai đoạn. Ghi nhận tối thiểu:

- Câu hỏi gốc và truy vấn sau xử lý ở dạng được phép lưu.
- Filter đã xác thực và phiên bản chính sách lọc.
- Số lượng chunk ứng viên, ID, điểm và nguồn.
- Các chunk được giữ hoặc loại cùng lý do.
- Phiên bản prompt và chat model.
- Token đầu vào/đầu ra, thời gian từng stage và chi phí.
- Trích dẫn được tạo và kết quả xác thực.
- Trạng thái cuối cùng: answered, insufficient evidence, clarification hoặc failed.

Không nên ghi toàn bộ nội dung tài liệu, câu hỏi nhạy cảm hoặc dữ liệu cá nhân vào log nếu không cần thiết. Dùng ID, metadata tối thiểu, quyền truy cập log và thời hạn lưu theo chính sách của ứng dụng.

Một số cách tối ưu:

- Chỉ query rewrite hoặc expand khi câu hỏi cần ngữ cảnh hoặc có độ mơ hồ.
- Chọn top-k vừa đủ dựa trên Recall@k và ngân sách context.
- Chỉ chạy reranker khi mức cải thiện chất lượng bù được chi phí.
- Khử trùng lặp trước khi ghép prompt.
- Dùng cache có kiểm soát, gắn với tenant, quyền, phiên bản dữ liệu và truy vấn.
- Giới hạn số vòng retrieval bổ sung.
- Theo dõi riêng chi phí embedding truy vấn, reranking và generation.

Tối ưu phải dựa trên cùng một tập đánh giá. Giảm token hoặc số bước có thể giảm chi phí nhưng cũng có thể làm mất bằng chứng. Cần so sánh chất lượng trước và sau thay đổi, không chỉ nhìn thời gian phản hồi.

## 10. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Hướng xử lý |
|---|---|---|
| Để chat model tự quyết định tenant hoặc quyền | Rủi ro truy xuất ngoài phạm vi | Xây filter từ danh tính server đã xác thực |
| Viết lại câu hỏi làm mất điều kiện | Retrieval tìm sai đối tượng hoặc thời điểm | Lưu câu gốc, kiểm tra query rewrite và thêm trường hợp đánh giá |
| Dùng similarity score như xác suất đúng | Trả lời quá tự tin dù bằng chứng yếu | Đánh giá relevance, evidence support và answer correctness riêng |
| Chỉ lấy top-k mà không hậu xử lý | Context có thể trùng lặp hoặc mâu thuẫn | Rerank, deduplicate và kiểm tra phiên bản |
| Nén context quá mạnh | Mất phủ định, ngoại lệ hoặc nguồn | Giữ điều kiện và citation mapping trong compression |
| Đưa tài liệu chưa kiểm tra quyền vào prompt | Lộ dữ liệu cho chat model hoặc người dùng | Lọc quyền trước context assembly |
| Tin prompt có thể ngăn mọi prompt injection | Nội dung tài liệu độc hại có thể điều khiển mô hình | Coi tài liệu là dữ liệu, giới hạn công cụ và quyền ở server |
| Không lưu dấu vết từng stage | Khó tìm nguyên nhân câu trả lời sai | Ghi ID, filter, phiên bản, score, latency và kết quả theo correlation ID |

## 11. Checklist thiết kế một pipeline RAG

Trước khi đưa pipeline vào vận hành, xác nhận:

- [ ] Pre-retrieval giữ nguyên ý định và các điều kiện quan trọng của câu hỏi.
- [ ] Query rewriting/expansion chỉ chạy khi cần và có giới hạn.
- [ ] Filter tenant, quyền, phiên bản và phạm vi được tạo từ nguồn đáng tin cậy.
- [ ] Retrieval dùng embedding tương thích với chỉ mục tài liệu.
- [ ] Có chiến lược vector, keyword hoặc hybrid phù hợp loại câu hỏi.
- [ ] Metadata nguồn và vị trí được giữ cùng chunk.
- [ ] Post-retrieval xử lý reranking, trùng lặp, ngữ cảnh lân cận và mâu thuẫn.
- [ ] Context chỉ chứa tài liệu người dùng được phép đọc.
- [ ] Generation có quy tắc dẫn nguồn và từ chối khi thiếu bằng chứng.
- [ ] Citation được xác thực trước khi trả lời.
- [ ] Có đánh giá riêng cho từng stage và toàn pipeline.
- [ ] Có log/metrics theo correlation ID cùng giới hạn dữ liệu nhạy cảm.
- [ ] Ngân sách token, độ trễ, chi phí và số vòng truy xuất được kiểm soát.

Một pipeline RAG tốt không chỉ tìm được đoạn văn gần câu hỏi. Nó chuẩn bị truy vấn đúng phạm vi, tìm đủ ứng viên, chọn bằng chứng có chất lượng rồi tạo câu trả lời có thể kiểm chứng. Khi bốn giai đoạn được tách rõ và đo lường riêng, nhóm phát triển có thể xác định chính xác nơi phát sinh lỗi, cải thiện chất lượng câu trả lời và kiểm soát chi phí khi ứng dụng Spring AI mở rộng.

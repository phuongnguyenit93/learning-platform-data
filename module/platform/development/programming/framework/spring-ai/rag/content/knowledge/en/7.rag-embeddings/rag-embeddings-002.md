# Dùng mô hình và cấu hình embedding nhất quán giữa lập chỉ mục và truy vấn

Trong một hệ thống RAG, tài liệu được chuyển thành vector embedding khi lập chỉ mục. Khi người dùng đặt câu hỏi, câu hỏi cũng được chuyển thành vector để tìm những đoạn tài liệu gần về mặt ngữ nghĩa. Hai vector chỉ có thể so sánh có ý nghĩa khi chúng thuộc cùng một không gian embedding tương thích.

Điều này nghe có vẻ đơn giản: dùng cùng một mô hình embedding cho tài liệu và câu hỏi. Nhưng trong ứng dụng thực tế, cấu hình còn bao gồm phiên bản mô hình, số chiều đầu ra, cách chuẩn hóa vector, tiền xử lý văn bản, chỉ dẫn riêng cho truy vấn và tài liệu, giới hạn token và metric tìm kiếm. Một thay đổi ở bất kỳ phần nào trong số đó cũng có thể làm kết quả truy xuất suy giảm.

Spring AI cung cấp abstraction EmbeddingModel và VectorStore để kết nối mô hình embedding với kho vector. Khi xây dựng pipeline, cần bảo đảm quá trình thêm Document và quá trình tìm kiếm bằng câu hỏi dùng cấu hình tương thích. Bài học này giải thích nguyên tắc đó, cách tổ chức cấu hình, cách thay đổi mô hình an toàn và cách đánh giá chất lượng truy xuất.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao vector tài liệu và vector truy vấn cần thuộc cùng không gian embedding.
- Phân biệt số chiều vector với khả năng tương thích ngữ nghĩa giữa hai mô hình.
- Xác định các cấu hình cần được giữ nhất quán khi lập chỉ mục và truy vấn.
- Nhận biết trường hợp mô hình retrieval dùng cách mã hóa riêng cho query và document.
- Tổ chức EmbeddingModel và VectorStore trong ứng dụng Spring AI.
- Lập kế hoạch tạo lại embedding khi đổi mô hình hoặc cấu hình.
- Đánh giá chất lượng truy xuất và theo dõi cấu hình embedding trong vận hành.

## Hai phía của phép tìm kiếm vector

### Lập chỉ mục tài liệu

Ở giai đoạn nạp dữ liệu, ứng dụng đọc tài liệu, chuẩn hóa, chia thành các chunk và tạo embedding cho từng chunk. Vector cùng nội dung và metadata được lưu trong vector store.

Ví dụ, một tài liệu có đoạn:

~~~text
Yêu cầu hoàn tiền trên 5.000.000 đồng cần trưởng bộ phận
phê duyệt trước khi chuyển đến bộ phận tài chính.
~~~

Ứng dụng gửi đoạn văn đã chuẩn bị đến embedding model. Kết quả là một vector có số chiều do mô hình và cấu hình đầu ra quyết định. Vector store lưu vector này cùng Document hoặc tham chiếu đến nội dung, cũng như metadata như tên tài liệu, mục, trang và phiên bản.

### Truy vấn bằng câu hỏi

Khi người dùng hỏi:

~~~text
Ai cần phê duyệt yêu cầu hoàn tiền trên 5 triệu đồng?
~~~

Ứng dụng chuyển câu hỏi thành vector truy vấn. Vector store so sánh vector truy vấn với các vector tài liệu, xếp hạng các bản ghi theo metric được cấu hình và trả về những Document phù hợp.

~~~mermaid
flowchart TD
    A["Tài liệu nguồn"] --> B["Đọc, chuẩn hóa và chia chunk"]
    B --> C["EmbeddingModel: document input"]
    C --> D[("VectorStore: document vectors")]

    Q["Câu hỏi người dùng"] --> E["Chuẩn hóa query"]
    E --> F["EmbeddingModel: query input"]
    F --> G["Query vector"]
    D --> H["So sánh trong cùng vector space"]
    G --> H
    H --> I["Top-k Document"]
    I --> J["Bổ sung ngữ cảnh cho LLM"]
    J --> K["Câu trả lời"]
~~~

Phép tìm kiếm dựa trên khoảng cách hoặc độ tương đồng giữa các vector. Nếu vector tài liệu được tạo bởi một mô hình và vector truy vấn được tạo bởi một mô hình khác không tương thích, việc so sánh có thể vẫn chạy về mặt kỹ thuật nhưng thứ hạng không còn đáng tin cậy.

## Cùng số chiều chưa đủ để bảo đảm tương thích

Vector có số chiều là số lượng phần tử trong mảng số. Ví dụ, một mô hình có thể tạo vector 768 chiều, một mô hình khác cũng tạo vector 768 chiều. Hai vector có cùng độ dài nên có thể được đưa vào phép tính cosine similarity hoặc dot product, nhưng điều đó không có nghĩa chúng biểu diễn ý nghĩa theo cùng một hệ tọa độ.

Hãy hình dung hai bản đồ cùng có 100 điểm đánh dấu nhưng dùng hệ tọa độ và tỷ lệ khác nhau. Hai điểm có cùng cặp số không nhất thiết chỉ cùng một địa điểm. Tương tự, vector của hai embedding model có cùng số chiều vẫn có thể nằm trong hai không gian ngữ nghĩa khác nhau.

| Tình huống | Có thể so sánh trực tiếp không? | Cách xử lý |
| --- | --- | --- |
| Cùng model, cùng phiên bản và cùng cấu hình | Thường có, nếu metric và preprocessing phù hợp | Dùng chung cấu hình cho index và query |
| Cùng họ model nhưng khác phiên bản | Không nên mặc định tương thích | Kiểm tra cam kết tương thích; thường cần đánh giá và lập chỉ mục lại |
| Hai model khác nhau nhưng cùng số chiều | Không thể kết luận tương thích | Không trộn vector; tạo chỉ mục riêng và kiểm thử |
| Cùng model nhưng một bên đổi số chiều đầu ra | Không tương thích với schema vector hiện tại | Tạo collection hoặc index mới với dimension phù hợp |
| Cùng model nhưng đổi cách tiền xử lý hoặc chỉ dẫn tác vụ | Có thể làm lệch phân bố vector | Đánh giá tác động; nếu thay đổi phía tài liệu thì tạo lại embedding |
| Model có encoder riêng cho query và document | Có thể tương thích nếu model được thiết kế như vậy | Dùng đúng hai chế độ mã hóa theo hướng dẫn của model |

Số chiều là điều kiện kỹ thuật cần đáp ứng với schema của vector store. Không nên dùng nó làm bằng chứng duy nhất cho tính tương thích. Quan trọng hơn là vector tài liệu và vector truy vấn được tạo theo cùng không gian mà mô hình retrieval định nghĩa.

## Những cấu hình cần được quản lý nhất quán

### Nhà cung cấp và định danh mô hình

Ghi nhận nhà cung cấp, tên model và phiên bản hoặc revision cụ thể nếu nhà cung cấp hỗ trợ. Một tên deployment hoặc alias có thể được nhà cung cấp trỏ sang phiên bản mới theo thời gian. Nếu ứng dụng âm thầm nhận phiên bản mới trong khi vector cũ vẫn nằm trong kho, chất lượng truy xuất có thể thay đổi mà không có thay đổi trong mã nguồn.

Đối với môi trường production, nên cố định phiên bản hoặc định danh deployment có thể kiểm soát. Khi nhà cung cấp không công bố revision bất biến, cần theo dõi thông tin model trả về, chạy bộ câu hỏi đánh giá định kỳ và coi việc thay đổi model phía nhà cung cấp là một thay đổi cần kiểm chứng.

### Số chiều embedding

Một số nhà cung cấp cho phép chọn số chiều đầu ra. Việc giảm chiều có thể tiết kiệm dung lượng lưu trữ và chi phí tính toán, nhưng có thể ảnh hưởng khả năng phân biệt các nội dung gần nghĩa.

Số chiều phải phù hợp với schema của vector store. Nếu collection được tạo cho vector 1.536 chiều, không thể ghi vector 768 chiều vào đó như thể chúng tương đương. Cần tạo index hoặc collection mới khi thay đổi dimension, sau đó tạo lại embedding cho toàn bộ tài liệu.

### Chuẩn hóa vector và metric tìm kiếm

Một số mô hình hoặc dịch vụ trả vector đã chuẩn hóa độ dài; một số cấu hình có thể yêu cầu ứng dụng hoặc vector store chuẩn hóa. Metric phổ biến gồm:

- **Cosine similarity:** so sánh góc giữa hai vector, thường được dùng để đo mức tương đồng hướng.
- **Dot product:** tính tích vô hướng; độ lớn vector có thể ảnh hưởng kết quả nếu vector không được chuẩn hóa.
- **Euclidean distance:** đo khoảng cách hình học giữa hai vector.

Metric và cách chuẩn hóa cần phù hợp với đặc tính đầu ra của model và cấu hình index. Không nên thay metric tùy tiện sau khi đã lập chỉ mục mà không đánh giá lại. Với vector đã chuẩn hóa, dot product có quan hệ với cosine similarity; với vector chưa chuẩn hóa, kết quả có thể khác đáng kể.

### Tiền xử lý văn bản

Nội dung dùng để tạo embedding cần được xử lý nhất quán về quy tắc làm sạch, chuẩn hóa Unicode, khoảng trắng, cách ghép tiêu đề và metadata vào text, cũng như cách cắt hoặc loại bỏ nội dung.

Không nhất thiết văn bản truy vấn phải trải qua cùng một phép biến đổi chi tiết như tài liệu. Một số model được huấn luyện theo cặp query-document và có hướng dẫn riêng cho từng loại đầu vào. Tuy nhiên, mọi khác biệt phải có chủ đích và tuân theo cách model được huấn luyện.

Ví dụ, nếu lúc lập chỉ mục ứng dụng thêm đường dẫn tiêu đề vào trước mỗi chunk, lúc truy vấn không cần thêm đường dẫn tài liệu vào câu hỏi của người dùng. Điều cần bảo đảm là hai loại đầu vào vẫn được mã hóa vào cùng không gian theo quy tắc mà model mong đợi.

### Chỉ dẫn tác vụ và mô hình retrieval bất đối xứng

Một số embedding model được tối ưu cho truy xuất bất đối xứng: văn bản tài liệu thường dài, còn câu hỏi thường ngắn. Model có thể yêu cầu tiền tố hoặc task instruction khác nhau cho document và query, hoặc cung cấp phương thức riêng cho hai loại đầu vào.

Ví dụ minh họa:

~~~text
document:passage: Nội dung điều khoản hoàn tiền...

query:query: Ai phê duyệt yêu cầu hoàn tiền?
~~~

Các tiền tố trên chỉ là ví dụ khái niệm; cần dùng chính xác chỉ dẫn của model đang triển khai. Việc dùng tiền tố khác nhau không phải là thiếu nhất quán nếu model được huấn luyện để đưa cả hai loại đầu vào vào cùng không gian retrieval. Ngược lại, tự thêm tiền tố không được model hỗ trợ có thể làm giảm chất lượng.

Quy tắc cần giữ là: **dùng cùng model retrieval và đúng chế độ document/query mà model quy định**. Không tự suy ra rằng query và document phải có chuỗi đầu vào giống hệt nhau.

### Tokenizer, giới hạn đầu vào và truncation

Mô hình embedding có giới hạn token đầu vào. Nếu chunk dài hơn giới hạn, nhà cung cấp hoặc thư viện có thể từ chối yêu cầu, cắt phần cuối hoặc áp dụng cách xử lý khác. Việc cắt âm thầm có thể làm mất điều kiện hoặc phần kết luận trong tài liệu.

Quy tắc chunking cần dựa trên tokenizer và giới hạn của model embedding thực tế. Cần theo dõi tỷ lệ đầu vào bị cắt, lỗi do vượt giới hạn và phân bố token của chunk. Query cũng cần được kiểm soát độ dài; với câu hỏi rất dài, có thể chuẩn hóa hoặc tóm tắt truy vấn có kiểm soát, nhưng phải giữ lại ý định và các điều kiện quan trọng.

## Tổ chức embedding nhất quán trong Spring AI

Spring AI cung cấp abstraction EmbeddingModel để chuyển văn bản hoặc Document thành vector. Các triển khai VectorStore tích hợp với embedding model để thêm tài liệu và tìm kiếm theo nội dung truy vấn. Cách cấu hình cụ thể phụ thuộc vector store và nhà cung cấp embedding đang dùng.

Về mặt kiến trúc, ứng dụng nên quản lý một cấu hình embedding dùng chung cho cả hai luồng:

| Luồng | Đầu vào | Thành phần thực hiện | Kết quả |
| --- | --- | --- | --- |
| Lập chỉ mục | Text của Document đã chuẩn hóa và chia chunk | EmbeddingModel được cấu hình cho index | Document vector được lưu trong VectorStore |
| Truy vấn | Câu hỏi đã chuẩn hóa theo quy tắc query | Cùng không gian embedding, đúng chế độ query nếu model yêu cầu | Query vector dùng để tìm Document |

### Ví dụ dùng cùng VectorStore cho hai luồng

Ví dụ dưới đây minh họa cách tách trách nhiệm lập chỉ mục và truy xuất trong ứng dụng. VectorStore được cấu hình bằng embedding model đã chọn; các chi tiết tạo bean và kết nối cơ sở dữ liệu phụ thuộc nhà cung cấp.

~~~java
@Service
class KnowledgeIndexer {

    private final VectorStore vectorStore;

    KnowledgeIndexer(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void index(List<Document> chunks) {
        vectorStore.add(chunks);
    }
}

@Service
class KnowledgeRetriever {

    private final VectorStore vectorStore;

    KnowledgeRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> retrieve(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

Trong cấu hình tích hợp thông thường, VectorStore sử dụng embedding model được cung cấp cho nó để tạo vector khi thêm Document và khi tìm kiếm bằng chuỗi query. Cần kiểm tra cấu hình của triển khai cụ thể để xác nhận cả hai đường đi dùng cùng model, cùng revision và cùng tùy chọn embedding.

Không nên tạo một embedding model riêng cho luồng truy vấn chỉ vì muốn tách service hoặc bean. Nếu cần hai bean cho các mục đích khác nhau, phải chứng minh chúng tạo vector tương thích và tuân theo đúng chế độ query/document của model. Cách đơn giản, dễ kiểm soát là dùng chung một cấu hình và để VectorStore quản lý việc embedding cho cả hai thao tác.

### Quản lý cấu hình theo môi trường

Không nên để tên model, số chiều hoặc tiền tố tác vụ rải rác trong nhiều lớp service. Hãy tập trung chúng vào cấu hình được quản lý, đồng thời ghi lại phiên bản cấu hình gắn với collection hoặc index.

Một bản mô tả cấu hình có thể gồm:

~~~yaml
embedding:
  provider: chosen-provider
  model: chosen-embedding-model
  revision: pinned-revision
  dimensions: 1536
  document-input: passage-mode
  query-input: query-mode
  normalization: provider-defined
  preprocessing-version: document-text-v2
  distance-metric: cosine
~~~

Đây là cấu trúc minh họa để quản lý cấu hình, không phải tên property chuẩn của Spring Boot hoặc Spring AI. Tên thuộc tính thực tế cần theo starter và provider được chọn. Điều quan trọng là các giá trị này được quản lý tập trung, có thể truy vết và được liên kết với index đã tạo.

## Điều gì xảy ra khi thay đổi embedding model?

Khi đổi mô hình, revision, số chiều hoặc quy tắc tạo embedding cho tài liệu, vector cũ có thể không còn tương thích với vector mới. Việc chỉ đổi cấu hình của ứng dụng để query bằng model mới trong khi giữ nguyên index cũ là một lỗi vận hành phổ biến.

Ví dụ:

- Index hiện tại được tạo bởi Model A, 1.536 chiều.
- Ứng dụng chuyển query sang Model B, cũng 1.536 chiều.
- Vector store vẫn nhận vector truy vấn và thực hiện cosine similarity.
- Kết quả có thể trả về những đoạn không liên quan vì hai model không dùng chung không gian vector.

Không thể khắc phục vấn đề này bằng cách đổi dimension, chuẩn hóa lại vector cũ hoặc chuyển đổi từng phần tử bằng một hệ số đơn giản. Cần tạo embedding mới từ nội dung gốc bằng model và cấu hình mới.

### Quy trình migration an toàn

1. **Ghi nhận cấu hình hiện tại:** model, revision, dimension, preprocessing, task instruction, metric và schema của vector store.
2. **Chọn cấu hình mới:** xác định model, revision và các tùy chọn; kiểm tra giới hạn token, ngôn ngữ và yêu cầu dữ liệu.
3. **Tạo collection hoặc index mới:** dùng schema đúng số chiều và metric phù hợp. Gắn nhãn phiên bản embedding để không trộn dữ liệu.
4. **Tạo lại embedding:** đọc lại tài liệu gốc hoặc bản chuẩn hóa có thể tái lập, chia chunk theo phiên bản pipeline và nạp vào index mới.
5. **Đánh giá song song:** chạy cùng bộ câu hỏi kiểm thử trên index cũ và mới; so sánh retrieval metrics, độ trễ và chi phí.
6. **Chuyển luồng truy vấn:** chỉ chuyển sang index mới khi kết quả đạt tiêu chí; giữ khả năng quay lại index cũ trong khoảng thời gian kiểm soát.
7. **Dọn dẹp có kiểm soát:** sau khi xác nhận migration thành công và hết thời gian rollback, mới xóa index cũ theo chính sách lưu trữ.

~~~mermaid
flowchart TD
    A["Index hiện tại: Model A"] --> B["Chọn Model B và cấu hình mới"]
    B --> C["Tạo collection mới"]
    C --> D["Đọc lại tài liệu và chunk"]
    D --> E["Tạo embedding bằng Model B"]
    E --> F["Nạp vào collection mới"]
    F --> G["Đánh giá cùng bộ query"]
    G --> H{"Đạt tiêu chí?"}
    H -->|Không| I["Điều chỉnh hoặc giữ index cũ"]
    H -->|Có| J["Chuyển truy vấn sang index mới"]
    J --> K["Theo dõi và giữ đường lui"]
    K --> L["Dọn index cũ theo chính sách"]
~~~

Không nên ghi vector từ Model A và Model B vào cùng một collection chỉ vì chúng có cùng số chiều. Nếu cần phục vụ nhiều phiên bản model song song, hãy dùng collection, namespace hoặc trường định tuyến riêng để bảo đảm mỗi query chỉ so sánh với vector tương thích.

### Cập nhật tài liệu cũng cần đúng cấu hình

Khi tài liệu mới được thêm hoặc một tài liệu cũ được sửa, embedding mới phải được tạo bằng đúng cấu hình đang gắn với index đích. Nếu một worker hoặc job nền vẫn dùng model cũ sau khi hệ thống đã chuyển model, collection có thể bị trộn vector từ hai không gian khác nhau.

Do đó, job nạp dữ liệu cần đọc phiên bản cấu hình của index, kiểm tra model và preprocessing trước khi ghi. Khi cấu hình không khớp, job nên dừng và phát cảnh báo thay vì tiếp tục ghi dữ liệu.

## Cache embedding và kiểm soát chi phí

Embedding tài liệu có thể chiếm phần đáng kể chi phí ban đầu, nhất là với kho tài liệu lớn. Có thể dùng batch, loại bỏ nội dung trùng và cache kết quả embedding để tránh gọi mô hình lặp lại. Tuy nhiên, cache phải nhận diện đầy đủ cấu hình đã tạo ra vector.

Khóa cache nên dựa trên ít nhất:

- Hash của nội dung đầu vào sau tiền xử lý.
- Provider, model và revision.
- Số chiều đầu ra.
- Chế độ query hoặc document và task instruction liên quan.
- Phiên bản preprocessing.

Nếu chỉ dùng hash văn bản làm khóa, cùng một đoạn có thể nhận nhầm vector đã tạo bởi model hoặc cấu hình cũ. Điều đó làm cho index âm thầm chứa dữ liệu không đồng nhất.

Các cách tối ưu khác:

- Gửi batch có kích thước phù hợp giới hạn của provider.
- Tránh embedding lại chunk không thay đổi.
- Dùng hash nội dung và version pipeline để phát hiện thay đổi.
- Giới hạn số lần retry và xử lý rate limit có backoff.
- Đánh giá trade-off giữa số chiều, dung lượng lưu trữ, độ trễ và chất lượng retrieval.
- Theo dõi chi phí riêng cho nạp tài liệu và truy vấn trực tuyến.

Không nên giảm số chiều chỉ để tiết kiệm dung lượng mà chưa kiểm tra chất lượng tìm kiếm trên dữ liệu thật. Mọi thay đổi làm vector khác đi cần được coi là một phiên bản index mới và đánh giá trước khi áp dụng.

## Đánh giá tính nhất quán và chất lượng truy xuất

Một pipeline có thể chạy không lỗi nhưng vẫn truy xuất kém. Cần kiểm tra cả cấu hình và chất lượng thực tế.

### Kiểm tra cấu hình

Trước khi nạp hoặc truy vấn, có thể xác minh:

- Provider và model identifier của hai luồng.
- Revision hoặc deployment version.
- Số chiều vector trả về và dimension của collection.
- Task instruction hoặc prefix dùng cho document và query.
- Quy tắc chuẩn hóa, preprocessing và giới hạn token.
- Metric tìm kiếm và cách chuẩn hóa vector.
- Phiên bản cấu hình index mà job đang ghi hoặc query đang đọc.

Kiểm tra số chiều giúp phát hiện lỗi schema, nhưng không phát hiện được mọi trường hợp hai vector có cùng dimension mà khác không gian ngữ nghĩa. Vì vậy cần kết hợp kiểm tra cấu hình với bộ câu hỏi chuẩn.

### Dùng bộ câu hỏi có bằng chứng mong đợi

Tạo tập câu hỏi đại diện cho cách người dùng thực tế tìm kiếm. Mỗi câu hỏi cần gắn với một hoặc nhiều Document chứa bằng chứng mong đợi. Tập kiểm thử nên có:

- Câu hỏi dùng đúng thuật ngữ trong tài liệu.
- Câu hỏi dùng từ đồng nghĩa hoặc cách diễn đạt tự nhiên.
- Câu hỏi tiếng Việt có từ viết tắt và thuật ngữ kỹ thuật.
- Câu hỏi cần kết hợp nhiều đoạn.
- Câu hỏi về mã định danh, con số hoặc tên chính xác.
- Câu hỏi không có câu trả lời trong kho tri thức.

### Chỉ số truy xuất

| Chỉ số | Ý nghĩa | Dùng để quan sát |
| --- | --- | --- |
| Recall@k | Tỷ lệ bằng chứng liên quan xuất hiện trong top-k | Hệ thống có tìm được đoạn cần thiết không |
| Precision@k | Tỷ lệ kết quả trong top-k thực sự liên quan | Kết quả có nhiều nhiễu không |
| MRR | Xếp hạng nghịch đảo của kết quả liên quan đầu tiên | Bằng chứng tốt có xuất hiện ở vị trí cao không |
| nDCG | Chất lượng xếp hạng có xét mức độ liên quan | Thứ tự kết quả có phù hợp mức độ liên quan không |

Khi so sánh hai model, cần dùng cùng tập câu hỏi, cùng quy tắc lọc, cùng chính sách top-k và cách đánh giá. Nếu thay đổi đồng thời model, chunking, filter và reranker, sẽ khó xác định yếu tố nào làm chất lượng tăng hoặc giảm.

## Quan sát pipeline trong môi trường vận hành

Nên ghi nhận phiên bản cấu hình embedding cùng mỗi lần chạy nạp dữ liệu và truy vấn. Các thông tin hữu ích gồm:

- Embedding model identifier và revision.
- Phiên bản preprocessing và chunking.
- Dimension và collection/index version.
- Số Document được thêm, cập nhật, bỏ qua hoặc thất bại.
- Số token đầu vào, thời gian gọi embedding và số lần retry.
- Thời gian truy vấn, top-k và tỷ lệ không có kết quả.
- Tỷ lệ lỗi do rate limit, timeout hoặc dimension không phù hợp.

Không ghi toàn bộ văn bản nhạy cảm hoặc vector vào log nếu không có nhu cầu và quyền phù hợp. Có thể dùng ID tài liệu, hash, metadata đã giảm nhạy cảm và trace ID để nối các bước trong pipeline. Vector embedding cũng cần được xem là dữ liệu có thể tiết lộ thông tin về nội dung nguồn và phải được bảo vệ theo chính sách dữ liệu của hệ thống.

## Các lỗi thường gặp

| Lỗi | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Index dùng Model A, query dùng Model B | Hai vector thuộc không gian khác nhau | Dùng cấu hình tương thích và tạo lại index khi đổi model |
| Chỉ kiểm tra dimension | Cùng số chiều bị hiểu nhầm là cùng không gian | Quản lý model, revision và pipeline version |
| Provider âm thầm cập nhật alias | Model thực tế thay đổi nhưng index chưa được tạo lại | Pin revision nếu có thể, theo dõi và chạy đánh giá định kỳ |
| Job nạp tài liệu dùng cấu hình cũ | Vector mới bị trộn vào collection hiện tại | Gắn index version và kiểm tra cấu hình trước khi ghi |
| Đổi preprocessing mà không lập chỉ mục lại | Query và document được biểu diễn khác cách dự kiến | Version hóa preprocessing và tạo lại vector tài liệu khi cần |
| Dùng sai query/document prefix | Model retrieval bất đối xứng nhận sai loại input | Dùng đúng task instruction theo tài liệu model |
| Đổi metric mà không đánh giá | Thứ hạng kết quả thay đổi | Chọn metric phù hợp và kiểm thử trên bộ query chuẩn |
| Cache chỉ theo nội dung | Vector cũ được tái sử dụng cho model mới | Đưa model, revision và preprocessing vào cache key |
| Truncation không được theo dõi | Phần nội dung quan trọng bị cắt trước embedding | Đo token và chia chunk theo giới hạn thực tế |

## Checklist trước khi triển khai

- [ ] Đã xác định provider, model và revision dùng cho embedding.
- [ ] Document và query được mã hóa trong cùng không gian retrieval tương thích.
- [ ] Nếu model dùng encoder hoặc prefix riêng, đã cấu hình đúng chế độ document và query.
- [ ] Dimension của vector khớp schema collection.
- [ ] Metric và quy tắc chuẩn hóa phù hợp với model.
- [ ] Preprocessing, chunking và tokenizer được version hóa.
- [ ] Job nạp dữ liệu và truy vấn dùng đúng phiên bản cấu hình index.
- [ ] Không trộn vector từ các model hoặc revision không tương thích.
- [ ] Cache key bao gồm model, revision và phiên bản preprocessing.
- [ ] Có bộ câu hỏi chuẩn và chỉ số retrieval để so sánh thay đổi.
- [ ] Có kế hoạch re-embedding, chuyển index và rollback khi đổi model.
- [ ] Log và vector được bảo vệ theo chính sách dữ liệu.

## Ghi nhớ

Lập chỉ mục và truy vấn là hai phía của cùng một phép tìm kiếm vector. Vector tài liệu và vector câu hỏi cần thuộc cùng không gian embedding tương thích. Cùng số chiều chỉ bảo đảm hình dạng dữ liệu phù hợp; nó không chứng minh hai mô hình có cùng hệ tọa độ ngữ nghĩa.

Hãy quản lý provider, model, revision, dimension, preprocessing, task instruction, normalization và metric như một cấu hình có phiên bản gắn với index. Trong Spring AI, dùng EmbeddingModel và VectorStore được cấu hình nhất quán cho thao tác thêm Document và tìm kiếm. Khi đổi mô hình hoặc cấu hình làm thay đổi vector tài liệu, tạo index mới, embedding lại dữ liệu và đánh giá trước khi chuyển truy vấn. Cách làm này giữ cho kết quả retrieval có thể kiểm chứng, tái lập và vận hành ổn định.

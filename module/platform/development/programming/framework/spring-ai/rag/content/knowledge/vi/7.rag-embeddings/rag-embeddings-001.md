# Vai trò của embedding tài liệu và embedding câu hỏi

Trong Retrieval-Augmented Generation (RAG), hệ thống cần chuyển nội dung tài liệu và câu hỏi của người dùng thành các vector để có thể tìm những đoạn văn có ý nghĩa liên quan. Hai phép biến đổi này thường được gọi là **embedding tài liệu** và **embedding câu hỏi**. Chúng diễn ra ở hai thời điểm khác nhau, phục vụ hai mục đích khác nhau nhưng phải tạo ra các vector có thể so sánh trong cùng một không gian biểu diễn.

Với module **SPRING_AI_RAG**, hiểu rõ hai phía embedding giúp thiết kế đúng pipeline nạp dữ liệu và truy xuất. Nếu vector tài liệu và vector câu hỏi không tương thích, tìm kiếm tương đồng sẽ cho kết quả kém dù vector store hoạt động bình thường. Nếu embedding được tạo đúng nhưng nội dung hoặc cách tiền xử lý không phù hợp, retriever vẫn có thể bỏ sót bằng chứng cần thiết.

## 1. Embedding là gì trong tìm kiếm RAG?

Embedding là biểu diễn một đoạn văn bản thành một vector số có nhiều chiều. Mô hình embedding học cách ánh xạ văn bản vào một không gian sao cho các nội dung có quan hệ ngữ nghĩa phù hợp với mục tiêu huấn luyện có thể nằm gần nhau theo một thước đo nhất định.

Ví dụ, hai câu sau sử dụng từ ngữ khác nhau:

- “Cách gửi yêu cầu nghỉ phép.”
- “Nhân viên cần thực hiện thủ tục xin nghỉ như thế nào?”

Một mô hình embedding phù hợp có thể biểu diễn hai câu bằng các vector gần nhau vì chúng đề cập đến cùng một nhu cầu thông tin. Tìm kiếm vector nhờ đó có thể tìm được tài liệu liên quan ngay cả khi câu hỏi không lặp lại chính xác từ ngữ trong tài liệu.

Vector chỉ là biểu diễn phục vụ tính toán. Nó không phải bản tóm tắt, bản dịch hay phần văn bản thay thế cho tài liệu. Khi tạo câu trả lời, mô hình ngôn ngữ thường cần nội dung gốc của các đoạn được truy xuất làm bằng chứng.

~~~text
Văn bản
   |
   v
Mô hình embedding
   |
   v
Vector nhiều chiều
   |
   v
So sánh với vector khác trong cùng không gian
   |
   v
Xếp hạng các nội dung có khả năng liên quan
~~~

Trong RAG, có hai loại văn bản chính cần chuyển thành vector:

- Nội dung tài liệu hoặc chunk được lập chỉ mục trước để phục vụ nhiều truy vấn sau này.
- Câu hỏi hoặc truy vấn được chuyển thành vector khi người dùng cần tìm thông tin.

## 2. Embedding tài liệu: chuẩn bị tri thức để tìm kiếm

**Embedding tài liệu** là vector được tạo từ nội dung tài liệu nguồn hoặc, phổ biến hơn trong RAG, từ từng chunk sau khi tài liệu đã được đọc, chuẩn hóa và chia nhỏ.

Embedding tài liệu thường được tạo trong luồng ingestion:

1. Đọc dữ liệu từ PDF, DOCX, trang web, cơ sở dữ liệu hoặc nguồn nội bộ.
2. Chuẩn hóa văn bản, loại bỏ nội dung không có giá trị truy xuất và giữ thông tin nguồn.
3. Chia tài liệu thành các chunk có ý nghĩa.
4. Đưa nội dung từng chunk vào mô hình embedding.
5. Lưu vector cùng nội dung chunk và metadata vào vector store.

Ví dụ, một tài liệu hướng dẫn nghỉ phép được chia thành ba chunk:

| Chunk | Nội dung | Mục đích truy xuất |
|---|---|---|
| C1 | Điều kiện và đối tượng được nghỉ | Tìm điều kiện áp dụng |
| C2 | Cách gửi yêu cầu và người phê duyệt | Tìm quy trình |
| C3 | Quy định về ngày nghỉ chưa sử dụng | Tìm cách xử lý số ngày còn lại |

Mỗi chunk được embedding riêng. Khi người dùng hỏi về quy trình gửi yêu cầu, vector của C2 có cơ hội được xếp hạng cao hơn C1 và C3. Nếu embedding toàn bộ tài liệu thành một vector duy nhất, hệ thống chỉ có một đơn vị tìm kiếm lớn, khó xác định chính xác phần nào chứa câu trả lời.

### Nội dung nào nên được đưa vào embedding tài liệu?

Nội dung dùng để tạo vector cần giữ những từ và quan hệ giúp mô hình nhận biết chủ đề. Một số yếu tố thường hữu ích:

- Tiêu đề hoặc đường dẫn mục, nếu phần thân không tự thể hiện rõ chủ đề.
- Định nghĩa và thuật ngữ nghiệp vụ.
- Nội dung của đoạn, điều khoản hoặc hàng dữ liệu.
- Đơn vị đo, tên cột hoặc ngữ cảnh cần thiết để hiểu giá trị.
- Thông tin mô tả ngắn giúp phân biệt các đoạn có nội dung tương tự.

Không phải metadata nào cũng nên nối vào văn bản embedding. Các trường như ID tenant, nhóm quyền, ID tài liệu hoặc thời điểm cập nhật thường được lưu dưới dạng metadata để lọc và quản lý. Nếu nối chúng vào văn bản một cách tùy tiện, vector có thể bị ảnh hưởng bởi các chuỗi định danh không mang ý nghĩa ngữ nghĩa. Quyết định này phụ thuộc vào mô hình và cách thiết kế truy vấn; các thuộc tính bảo mật vẫn phải được lưu riêng và thực thi bằng chính sách truy cập.

### Lưu vector cùng nội dung và nguồn

Một bản ghi được lập chỉ mục thường cần giữ ít nhất:

- Vector embedding.
- Nội dung chunk gốc hoặc tham chiếu để lấy lại nội dung.
- ID chunk và ID tài liệu nguồn.
- Metadata như trang, mục, phiên bản, loại tài liệu và phạm vi truy cập.
- Thông tin mô hình embedding hoặc phiên bản pipeline, nếu cần quản lý việc tái lập chỉ mục.

Khi truy xuất, vector giúp tìm ứng viên; nội dung và metadata giúp dựng context, dẫn nguồn, kiểm tra quyền và xác định phiên bản. Chỉ lưu vector mà không có cách lấy lại nội dung gốc sẽ không đủ để tạo câu trả lời có căn cứ.

## 3. Embedding câu hỏi: chuyển nhu cầu tìm kiếm thành vector

**Embedding câu hỏi** là vector được tạo từ câu hỏi hoặc truy vấn của người dùng tại thời điểm tìm kiếm. Nó biểu diễn nhu cầu thông tin cần đối chiếu với các vector tài liệu đã được lập chỉ mục.

Ví dụ, người dùng hỏi:

~~~text
Tôi phải gửi yêu cầu nghỉ phép cho ai?
~~~

Hệ thống đưa câu hỏi qua mô hình embedding tương thích với mô hình đã dùng khi lập chỉ mục tài liệu. Vector câu hỏi sau đó được dùng để tìm các vector chunk gần nhất trong vector store.

Luồng truy vấn có thể mô tả như sau:

~~~text
Câu hỏi của người dùng
        |
        v
Chuẩn hóa truy vấn nếu cần
        |
        v
Mô hình embedding truy vấn
        |
        v
Vector câu hỏi
        |
        v
Tìm kiếm vector trong vector store
        |
        v
Các chunk liên quan cùng nội dung và metadata
~~~

Embedding câu hỏi thường được tạo theo yêu cầu, thay vì tạo trước như embedding tài liệu. Một câu hỏi mới có thể tạo ra một vector mới; nếu người dùng hỏi lại cùng nội dung và hệ thống có cache phù hợp, ứng dụng có thể tái sử dụng vector trong giới hạn chính sách và thời gian lưu cache.

Câu hỏi không nhất thiết phải giống hình thức của tài liệu. Người dùng có thể hỏi bằng ngôn ngữ tự nhiên, dùng từ viết tắt hoặc diễn đạt theo ngữ cảnh hội thoại. Mô hình embedding giúp ánh xạ cách diễn đạt đó vào không gian tìm kiếm. Tuy vậy, embedding không bảo đảm hiểu đúng mọi truy vấn. Mã hợp đồng, số hóa đơn, tên riêng, ký hiệu sản phẩm hoặc điều kiện logic chính xác có thể cần kết hợp tìm kiếm từ khóa và bộ lọc metadata.

### Chuẩn bị câu hỏi trước khi embedding

Một ứng dụng có thể chuẩn hóa truy vấn để loại bỏ phần định dạng thừa, làm rõ đại từ dựa trên lịch sử hội thoại hoặc bổ sung thuật ngữ đã được xác định. Tuy nhiên, cần tránh biến đổi làm thay đổi ý định của người dùng.

Ví dụ:

- Câu hỏi gốc: “Còn hạn mức của trưởng phòng thì sao?”
- Truy vấn đã làm rõ từ lịch sử: “Hạn mức phê duyệt chi phí của trưởng phòng là bao nhiêu?”

Truy vấn đã làm rõ có thể dễ tìm kiếm hơn nếu hội thoại trước đó xác định rõ chủ đề là phê duyệt chi phí. Nếu không có căn cứ từ hội thoại, hệ thống không nên tự thêm ngữ cảnh nghiệp vụ mà người dùng chưa cung cấp.

Khi cần kiểm tra hoặc dẫn nguồn, nên giữ lại câu hỏi gốc cùng truy vấn đã chuẩn hóa để có thể giải thích cách hệ thống tạo ra kết quả.

## 4. Vì sao embedding tài liệu và câu hỏi phải tương thích?

Tìm kiếm vector so sánh các vector bằng những phép đo như cosine similarity, dot product hoặc khoảng cách Euclidean. Phép so sánh chỉ có ý nghĩa khi các vector được biểu diễn trong một không gian tương thích.

Nếu embedding tài liệu được tạo bởi mô hình A nhưng embedding câu hỏi được tạo bởi mô hình B không tương thích, hai vector có thể khác số chiều hoặc mang ý nghĩa tọa độ khác nhau. Dù vector store có thể lưu và nhận dữ liệu, kết quả gần xa sẽ không còn đáng tin cậy.

Cần bảo đảm các yếu tố sau:

1. Mô hình hoặc cặp mô hình được thiết kế để tạo vector trong cùng không gian tìm kiếm.
2. Số chiều vector tương thích với cấu hình collection hoặc index.
3. Cách tiền xử lý văn bản phù hợp giữa lúc lập chỉ mục và truy vấn.
4. Cách chuẩn hóa vector và thước đo tương đồng phù hợp với mô hình.
5. Phiên bản mô hình và cấu hình embedding được quản lý nhất quán.

### Mô hình đối xứng và mô hình bất đối xứng

Một số mô hình dùng cùng cách mã hóa cho tài liệu và câu hỏi. Một số mô hình được huấn luyện cho tìm kiếm bất đối xứng (asymmetric retrieval): phía tài liệu và phía truy vấn có thể dùng chỉ dẫn, tiền tố hoặc endpoint khác nhau nhưng vẫn tạo vector trong không gian được thiết kế để so sánh.

Ví dụ, mô hình có thể yêu cầu:

~~~text
Phía tài liệu:
search_document: Nội dung chính sách nghỉ phép...

Phía truy vấn:
search_query: Tôi cần gửi yêu cầu nghỉ phép cho ai?
~~~

Các tiền tố trên chỉ minh họa một kiểu hướng dẫn của một số mô hình. Không tự thêm tiền tố nếu nhà cung cấp mô hình không yêu cầu. Khi mô hình hỗ trợ chế độ riêng cho document và query, cần dùng đúng hướng dẫn của nhà cung cấp ở cả hai phía. Việc dùng hai cách mã hóa khác nhau không phải là lỗi nếu chúng được huấn luyện để đưa vector về cùng không gian tương thích.

### Thước đo tương đồng và chuẩn hóa vector

Các thước đo phổ biến có cách diễn giải khác nhau:

| Thước đo | Ý nghĩa khái quát | Lưu ý |
|---|---|---|
| Cosine similarity | So sánh hướng của hai vector | Ít phụ thuộc vào độ lớn vector |
| Dot product | Tích vô hướng của hai vector | Có thể chịu ảnh hưởng của độ lớn vector |
| Euclidean distance | Khoảng cách hình học giữa hai vector | Khoảng cách nhỏ thường biểu thị gần hơn |

Không nên mặc định điểm cosine, dot product hoặc distance là xác suất một tài liệu trả lời đúng câu hỏi. Điểm số phụ thuộc vào mô hình, dữ liệu và thước đo. Ngưỡng lọc cần được hiệu chỉnh trên bộ truy vấn thực tế.

Chuẩn hóa vector về độ dài đơn vị có thể làm thay đổi quan hệ giữa một số phép đo. Cần tuân theo cách mô hình được huấn luyện và yêu cầu của vector store; không nên chuẩn hóa tùy tiện ở một phía mà không xem xét phía còn lại.

## 5. Hai phía embedding phối hợp trong vector store

Trong một pipeline RAG, ứng dụng thường không cần tự lưu và so sánh vector bằng tay. Spring AI cung cấp các abstraction để làm việc với mô hình embedding và vector store.

- **EmbeddingModel** đại diện cho mô hình chuyển văn bản thành vector.
- **VectorStore** cung cấp thao tác thêm Document và tìm kiếm tương đồng.
- **Document** giữ nội dung cùng metadata.
- **SearchRequest** biểu diễn truy vấn tìm kiếm và các tùy chọn như số kết quả hoặc điều kiện lọc, tùy phiên bản API.

Trong cấu hình tích hợp thông thường, VectorStore được kết nối với EmbeddingModel. Khi thêm Document, vector store sử dụng mô hình để tạo embedding cho nội dung cần lập chỉ mục. Khi tìm kiếm bằng câu hỏi, nó cũng sử dụng mô hình tương thích để tạo embedding truy vấn rồi thực hiện tìm kiếm.

~~~text
NẠP DỮ LIỆU
Document / Chunk
      |
      v
EmbeddingModel
      |
      v
Document vector + nội dung + metadata
      |
      v
VectorStore


TRUY VẤN
Câu hỏi
      |
      v
EmbeddingModel tương thích
      |
      v
Query vector
      |
      v
VectorStore similarity search
      |
      v
Document / Chunk phù hợp
~~~

Ví dụ Java sau minh họa cách ứng dụng sử dụng abstraction của Spring AI. Cách khởi tạo bean, cấu hình provider và một số chi tiết API có thể thay đổi theo phiên bản Spring AI:

~~~java
// Nạp các Document đã được chia nhỏ.
List<Document> chunks = documentReaderAndSplitter.loadChunks();

// VectorStore được cấu hình với EmbeddingModel tương thích.
vectorStore.add(chunks);

// Khi người dùng đặt câu hỏi, VectorStore tạo embedding truy vấn
// bằng mô hình đã cấu hình rồi tìm các Document gần nhất.
SearchRequest request = SearchRequest.builder()
    .query(userQuestion)
    .topK(5)
    .build();

List<Document> matches = vectorStore.similaritySearch(request);

// Dùng nội dung và metadata của matches để dựng context.
String context = contextBuilder.build(matches);
~~~

Đoạn mã tập trung vào quan hệ giữa các thành phần. Trong ứng dụng thực tế, cần cấu hình chính xác provider, model, vector dimension, filter expression và chính sách truy cập. Không được bỏ qua metadata filter chỉ vì VectorStore đã tự tạo embedding truy vấn.

Nếu ứng dụng gọi EmbeddingModel trực tiếp để kiểm tra hoặc xử lý batch, hãy dùng đúng mô hình và cách mã hóa mà VectorStore dùng khi lập chỉ mục. Nếu hai đường xử lý có cấu hình khác nhau, cần xác minh vector đầu ra tương thích trước khi dùng chung index.

## 6. Ví dụ từ lúc lập chỉ mục đến khi trả lời

Giả sử kho tri thức có một đoạn trong sổ tay nhân viên:

~~~text
Nhân viên gửi yêu cầu nghỉ phép trên cổng nội bộ cho quản lý trực tiếp.
Quản lý kiểm tra thông tin và phê duyệt trước ngày nghỉ.
~~~

**Khi lập chỉ mục:**

1. Bộ đọc lấy nội dung từ tệp nguồn và tạo Document.
2. Bộ chia nhỏ xác định đoạn trên là một chunk có đủ thông tin về người nhận yêu cầu và bước phê duyệt.
3. EmbeddingModel tạo vector tài liệu từ nội dung chunk.
4. VectorStore lưu vector, nội dung, ID nguồn và metadata như tên tệp, trang, phiên bản và nhóm quyền.

**Khi truy vấn:**

Người dùng hỏi “Tôi gửi đơn nghỉ phép cho ai?”. Hệ thống tạo embedding câu hỏi bằng mô hình tương thích. VectorStore tìm các vector gần với vector câu hỏi và trả về chunk chứa thông tin gửi cho quản lý trực tiếp.

**Khi tạo câu trả lời:**

Ứng dụng đưa nội dung chunk cùng nguồn tham chiếu vào context. Mô hình ngôn ngữ có thể trả lời rằng người dùng cần gửi yêu cầu cho quản lý trực tiếp và nêu tài liệu nguồn. Câu trả lời dựa trên nội dung được truy xuất, không dựa vào vector số.

Ví dụ này cho thấy hai vector không cần giống nhau. Chúng cần được đặt trong không gian mà phép đo tương đồng có thể nhận ra mối liên hệ giữa câu hỏi và đoạn tài liệu.

## 7. Những lỗi thường gặp khi dùng hai loại embedding

| Lỗi | Biểu hiện | Hướng kiểm tra |
|---|---|---|
| Dùng mô hình khác nhau ở hai phía nhưng không tương thích | Kết quả tìm kiếm giảm mạnh hoặc không ổn định | Kiểm tra model ID, vector space, dimension và hướng dẫn provider |
| Thay mô hình embedding nhưng giữ vector cũ | Cùng truy vấn nhưng kết quả thay đổi bất thường | Quản lý phiên bản và lập chỉ mục lại bằng cấu hình tương thích |
| Tạo embedding tài liệu từ toàn bộ tệp quá dài | Vector đại diện nhiều chủ đề, khó tìm đoạn cụ thể | Chia tài liệu thành chunk theo cấu trúc trước khi embedding |
| Embedding câu hỏi còn nhiều nội dung hội thoại thừa | Vector truy vấn bị nhiễu | Chuẩn hóa truy vấn có kiểm soát, giữ ý định gốc |
| Tiền tố document/query không nhất quán | Chất lượng truy xuất thấp dù model đúng | Áp dụng đúng chế độ mã hóa theo tài liệu mô hình |
| Chỉ dựa vào cosine threshold cố định | Bỏ sót kết quả hoặc nhận nhiều kết quả yếu | Hiệu chỉnh ngưỡng theo tập đánh giá và mô hình |
| Chỉ tìm vector cho mã định danh chính xác | Không tìm được số hợp đồng hoặc mã sản phẩm | Kết hợp keyword search, metadata filter hoặc tìm kiếm lai |
| Metadata nguồn bị mất | Không dẫn nguồn được dù tìm thấy đúng nội dung | Giữ ID tài liệu, trang, mục và phiên bản trên mỗi chunk |

Một thay đổi mô hình embedding là thay đổi quan trọng của chỉ mục. Ngay cả khi số chiều vector mới giống số chiều cũ, tọa độ trong không gian có thể đã thay đổi. Không được giả định vector cũ và mới có thể so sánh chỉ vì chúng cùng kích thước. Nên tạo index hoặc collection mới, embedding lại dữ liệu, kiểm thử truy xuất rồi chuyển luồng đọc sang index mới theo kế hoạch triển khai.

## 8. Đánh giá chất lượng embedding và retrieval

Embedding tốt cần giúp hệ thống đưa các bằng chứng cần thiết vào tập kết quả đầu tiên. Không thể đánh giá chất lượng chỉ bằng cách nhìn vài vector hoặc kiểm tra một câu hỏi.

Hãy xây dựng tập truy vấn có đáp án hoặc đoạn bằng chứng chuẩn. Tập này nên bao gồm:

- Câu hỏi dùng từ đồng nghĩa với tài liệu.
- Câu hỏi diễn đạt ngắn, dài hoặc không theo thuật ngữ trong tài liệu.
- Truy vấn chứa tên riêng, mã, số hiệu và thuật ngữ chính xác.
- Câu hỏi cần kết hợp nhiều đoạn.
- Câu hỏi không có thông tin trong kho tri thức.
- Câu hỏi thuộc nhiều tenant hoặc nhóm quyền khác nhau nếu hệ thống có phân quyền.

Một số chỉ số có thể theo dõi:

- **Recall@K:** tỷ lệ câu hỏi mà tập K kết quả đầu tiên có chứa bằng chứng cần thiết.
- **Precision@K:** tỷ lệ kết quả trong K vị trí đầu thực sự liên quan.
- **MRR:** vị trí của kết quả phù hợp đầu tiên trong danh sách xếp hạng.
- **nDCG:** chất lượng thứ tự xếp hạng khi có nhiều mức độ liên quan.
- **Context precision và context recall:** mức độ context chứa nội dung hữu ích và bao phủ bằng chứng cần thiết.
- **Citation correctness:** nguồn trích dẫn có hỗ trợ đúng phát biểu trong câu trả lời hay không.
- **Latency và cost:** thời gian tạo embedding, truy xuất, số token context và chi phí gọi mô hình.

Khi so sánh mô hình hoặc cấu hình embedding, cần giữ cố định tập dữ liệu, chiến lược chunking, vector store, tham số retrieval và tập truy vấn nếu muốn cô lập tác động của mô hình. Nếu thay đổi đồng thời chunk size, model, top K và reranker, khó xác định yếu tố nào làm kết quả tốt hơn hoặc kém hơn.

### Phân biệt lỗi embedding và lỗi ở bước khác

Một câu trả lời sai không đồng nghĩa embedding sai. Cần quan sát từng bước:

1. Nếu chunk đúng không có trong index, kiểm tra bộ đọc, chia nhỏ và quá trình lập chỉ mục.
2. Nếu chunk đã có trong index nhưng không xuất hiện trong top K, kiểm tra embedding, thước đo, query và tham số tìm kiếm.
3. Nếu chunk đúng nằm trong kết quả nhưng bị loại bỏ, kiểm tra filter, reranking hoặc bước chọn context.
4. Nếu context đã có bằng chứng đúng nhưng câu trả lời sai, kiểm tra prompt, mô hình sinh và cách yêu cầu dẫn nguồn.
5. Nếu nguồn hoặc phiên bản không đúng, kiểm tra metadata và quy trình cập nhật index.

Việc lưu ID chunk, ID tài liệu, model version, query đã chuẩn hóa và danh sách kết quả giúp điều tra được nguyên nhân thay vì thay đổi embedding một cách phỏng đoán.

## 9. Bảo vệ dữ liệu và vòng đời embedding

Embedding là dữ liệu được suy ra từ nội dung gốc. Dù vector không hiển thị trực tiếp câu văn, không nên mặc định rằng vector luôn vô hại hoặc không thể tiết lộ thông tin. Tùy mô hình và dữ liệu, embedding có thể mang dấu vết ngữ nghĩa của nội dung nhạy cảm.

Cần áp dụng các nguyên tắc sau:

- Chỉ embedding nội dung mà hệ thống được phép xử lý theo chính sách dữ liệu.
- Bảo vệ kết nối tới dịch vụ embedding và vector store bằng cơ chế xác thực, phân quyền và mã hóa phù hợp.
- Giữ metadata tenant, nhóm quyền và phân loại trên từng chunk để truy xuất có thể áp dụng bộ lọc.
- Không dùng embedding để thay thế kiểm soát truy cập; quyền phải được xác định từ danh tính đã xác thực.
- Hạn chế ghi nội dung đầy đủ, vector hoặc prompt vào log nếu không có nhu cầu và chính sách rõ ràng.
- Khi xóa hoặc thu hồi dữ liệu, xử lý cả vector, nội dung, cache, index phụ và bản sao theo chính sách lưu giữ.

Cũng cần quản lý vòng đời model. Lưu tên hoặc mã phiên bản mô hình, số chiều, cách tiền xử lý và thời điểm lập chỉ mục giúp biết một vector được tạo ra như thế nào. Khi đổi mô hình, cần lập chỉ mục lại hoặc duy trì các index riêng cho từng phiên bản. Không trộn vector từ những không gian không tương thích trong cùng một phép tìm kiếm.

## 10. Checklist triển khai embedding cho RAG

Trước khi đưa pipeline vào sử dụng, hãy kiểm tra:

- Document đã được chuẩn hóa và chia thành chunk có ý nghĩa trước khi embedding.
- Mỗi chunk giữ nội dung gốc và metadata cần thiết để truy nguyên.
- Embedding tài liệu và embedding câu hỏi dùng mô hình hoặc cặp mô hình tương thích.
- Số chiều, chuẩn hóa vector và thước đo tương đồng khớp với cấu hình model và vector store.
- Các chỉ dẫn riêng cho document và query được áp dụng đúng theo tài liệu của nhà cung cấp.
- Mô hình và cấu hình embedding có phiên bản rõ ràng.
- Truy vấn chính xác như mã, tên riêng và số hiệu có chiến lược tìm kiếm bổ sung khi cần.
- Chất lượng được đo bằng tập câu hỏi đại diện và các chỉ số retrieval/context.
- Việc đổi model có kế hoạch tái lập chỉ mục và chuyển đổi index.
- Metadata quyền và chính sách bảo vệ dữ liệu được áp dụng ở mọi đường truy xuất.

Embedding tài liệu chuẩn bị kho tri thức để tìm kiếm; embedding câu hỏi biểu diễn nhu cầu tìm kiếm tại thời điểm người dùng đặt câu hỏi. Hai phía phối hợp qua vector store để tìm những đoạn có khả năng liên quan. Khi chúng dùng không gian vector tương thích, nội dung chunk được giữ nguyên, metadata được quản lý đầy đủ và kết quả được đánh giá bằng truy vấn thực tế, Spring AI RAG có nền tảng tốt để truy xuất bằng chứng trước khi mô hình ngôn ngữ tạo câu trả lời.

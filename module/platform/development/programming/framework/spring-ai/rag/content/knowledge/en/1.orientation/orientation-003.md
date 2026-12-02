# Các khái niệm: tài liệu, đoạn văn, embedding, retriever và ngữ cảnh

Trong ứng dụng Retrieval-Augmented Generation (RAG), mô hình ngôn ngữ trả lời câu hỏi dựa trên thông tin được truy xuất từ một kho tri thức. Spring AI cung cấp các thành phần để kết nối quá trình đọc tài liệu, chia nhỏ văn bản, tạo embedding, lưu trữ vector và đưa kết quả truy xuất vào lời nhắc gửi cho mô hình.

Trong module **SPRING_AI_RAG**, năm khái niệm tài liệu, đoạn văn, embedding, retriever và ngữ cảnh tạo thành nền tảng để xây dựng pipeline đó. Chúng liên kết với nhau nhưng đảm nhiệm những vai trò khác nhau. Hiểu đúng vai trò của từng thành phần giúp ta xác định lỗi nằm ở bước nạp dữ liệu, tìm kiếm hay tạo câu trả lời.

## 1. Nhìn toàn bộ luồng RAG

RAG thường có hai luồng xử lý liên kết với nhau:

- **Nạp tri thức (ingestion):** lấy dữ liệu từ nguồn, chuẩn hóa thành tài liệu, chia tài liệu thành các đoạn, tạo embedding và lưu các đoạn cùng metadata vào vector store.
- **Trả lời câu hỏi (retrieval và generation):** nhận câu hỏi, tìm những đoạn liên quan, chọn lọc và sắp xếp chúng, tạo ngữ cảnh rồi gửi câu hỏi cùng ngữ cảnh cho mô hình ngôn ngữ.

Có thể hình dung luồng tổng quát như sau:

~~~text
LUỒNG NẠP DỮ LIỆU
Tệp / cơ sở dữ liệu / nguồn nội bộ
        |
        v
Đọc và chuẩn hóa thành Document
        |
        v
Chia Document thành các Chunk
        |
        v
Embedding cho từng Chunk
        |
        v
Vector Store: vector + nội dung + metadata


LUỒNG TRẢ LỜI
Câu hỏi của người dùng
        |
        v
Tìm kiếm qua Retriever
        |
        v
Các Chunk phù hợp được truy xuất
        |
        v
Lọc, xếp hạng và ghép thành Context
        |
        v
Câu hỏi + Context + chỉ dẫn
        |
        v
Mô hình ngôn ngữ tạo câu trả lời
~~~

Luồng nạp dữ liệu thường chạy trước khi có câu hỏi và có thể chạy lại khi tri thức thay đổi. Luồng trả lời chạy mỗi khi người dùng đặt câu hỏi. Việc tách hai luồng giúp hệ thống không phải đọc và embedding lại toàn bộ tài liệu cho mỗi yêu cầu.

## 2. Tài liệu (Document)

**Tài liệu** là đơn vị biểu diễn nội dung được đưa vào pipeline RAG. Nguồn ban đầu có thể là PDF, DOCX, trang web, bản ghi cơ sở dữ liệu, nội dung wiki hoặc dữ liệu từ một hệ thống nghiệp vụ. Mỗi nguồn có cấu trúc và cách trích xuất riêng, nhưng pipeline cần chuẩn hóa chúng về một dạng có thể xử lý thống nhất.

Trong Spring AI, **Document** là một cấu trúc dữ liệu chứa nội dung văn bản và metadata đi kèm. Có thể xem nó như một bản ghi tri thức đã được chuẩn hóa, chứ không nhất thiết là toàn bộ tệp gốc. Một Document thường cần ba nhóm thông tin:

- **Định danh:** ID để phân biệt và quản lý bản ghi.
- **Nội dung:** văn bản được trích xuất và chuẩn hóa.
- **Metadata:** thông tin mô tả nguồn và ngữ cảnh của nội dung, chẳng hạn tên tệp, trang, tiêu đề, thời điểm cập nhật, nhóm quyền truy cập hoặc mã khách hàng.

Ví dụ một tài liệu được trích xuất từ sổ tay nhân viên:

~~~yaml
id: handbook-leave-page-12
text: >
  Nhân viên cần gửi yêu cầu nghỉ phép cho quản lý trực tiếp
  và chờ phê duyệt trước ngày nghỉ.
metadata:
  source: employee-handbook.pdf
  page: 12
  section: Nghỉ phép
  documentVersion: "2026-03"
  accessGroup: employees
~~~

Phần nội dung được dùng để tạo embedding và làm bằng chứng khi trả lời. Metadata hỗ trợ lọc kết quả, xác định nguồn, kiểm tra phiên bản và áp dụng quyền truy cập. Ví dụ, khi người dùng chỉ được xem tài liệu thuộc nhóm của mình, hệ thống có thể dùng metadata để giới hạn tập kết quả trước khi đưa chúng vào ngữ cảnh.

Cần phân biệt **tài liệu nguồn** với **Document trong pipeline**. Một tệp PDF có thể chứa nhiều trang, bảng và hình ảnh; sau khi đọc, hệ thống có thể tạo một hoặc nhiều Document từ tệp đó. Cách ánh xạ phụ thuộc vào bộ đọc và cấu trúc dữ liệu nguồn. Điều quan trọng là giữ được thông tin nguồn để có thể truy vết nội dung đã được dùng.

## 3. Đoạn văn (Chunk)

**Chunk** là một phần nhỏ được tách ra từ tài liệu để hệ thống lập chỉ mục và truy xuất ở mức chi tiết hơn. Nếu đưa cả một tài liệu dài vào tìm kiếm như một đơn vị duy nhất, kết quả có thể quá rộng: câu hỏi chỉ cần một điều khoản nhưng hệ thống lại trả về cả tập tài liệu nhiều trang.

Chia nhỏ giúp hệ thống tìm đúng phần có liên quan, giảm lượng văn bản phải đưa vào prompt và giữ câu trả lời tập trung. Mỗi chunk thường được biểu diễn bằng một Document mới, có nội dung riêng và kế thừa metadata cần thiết từ tài liệu nguồn.

Ví dụ, một quy định nghỉ phép có thể được chia thành:

| Chunk | Nội dung chính | Metadata cần giữ |
|---|---|---|
| Chunk 1 | Điều kiện được hưởng ngày nghỉ | Tệp nguồn, mục 2 |
| Chunk 2 | Cách gửi yêu cầu và quy trình phê duyệt | Tệp nguồn, mục 3 |
| Chunk 3 | Cách xử lý ngày nghỉ chưa sử dụng | Tệp nguồn, mục 4 |

Khi người dùng hỏi “Tôi phải gửi yêu cầu nghỉ phép trước bao lâu?”, hệ thống có cơ hội truy xuất Chunk 2 thay vì trả về toàn bộ quy định.

### Chọn kích thước và cách chia

Kích thước chunk ảnh hưởng trực tiếp đến khả năng truy xuất:

- **Chunk quá lớn:** chứa nhiều chủ đề, làm embedding kém tập trung và đưa nhiều nội dung thừa vào ngữ cảnh.
- **Chunk quá nhỏ:** có thể tách rời điều kiện, ngoại lệ hoặc phần giải thích cần thiết để hiểu một quy định.
- **Chunk có phần chồng lấn (overlap):** giữ lại một phần nội dung ở ranh giới giữa hai chunk để giảm nguy cơ mất ý khi câu hoặc đoạn bị cắt. Overlap quá lớn lại làm tăng dữ liệu trùng lặp và chi phí embedding.

Không có một kích thước phù hợp cho mọi loại dữ liệu. Tài liệu hướng dẫn có tiêu đề và đoạn văn rõ ràng nên ưu tiên chia theo cấu trúc đó. Bảng biểu, danh sách, mã nguồn và điều khoản pháp lý cần cách xử lý giữ được quan hệ giữa các dòng hoặc các mục. Khi chọn kích thước, nên cân nhắc giới hạn token của mô hình embedding và mô hình sinh, độ dài câu trả lời mong muốn, cũng như chất lượng truy xuất trên bộ câu hỏi mẫu.

Độ dài token thường hữu ích hơn số ký tự vì mô hình xử lý văn bản theo token. Một chunk ngắn theo số ký tự vẫn có thể có cấu trúc token khác nhau tùy ngôn ngữ và nội dung.

### Metadata của chunk

Mỗi chunk nên giữ đủ metadata để truy ngược về nguồn và hỗ trợ lọc. Ví dụ:

~~~yaml
source: employee-handbook.pdf
page: 12
section: Quy trình nghỉ phép
chunkIndex: 4
documentVersion: "2026-03"
accessGroup: employees
~~~

Nếu bỏ metadata trong lúc chia nhỏ, hệ thống có thể tìm được nội dung đúng nhưng không xác định được nội dung đến từ trang nào, phiên bản nào hoặc người dùng nào được phép xem. Với tài liệu có cập nhật, nên có chiến lược nhận diện phiên bản và loại bỏ hoặc thay thế các chunk cũ để tránh truy xuất tri thức lỗi thời.

## 4. Embedding

**Embedding** là biểu diễn một đoạn văn bản thành một vector số trong không gian nhiều chiều. Mô hình embedding chuyển văn bản thành dãy số sao cho những nội dung có ý nghĩa gần nhau thường có vị trí gần nhau theo một thước đo tương đồng nhất định.

Ví dụ, hai câu “Cách xin nghỉ phép” và “Quy trình gửi yêu cầu nghỉ” dùng từ khác nhau nhưng có thể mang ý nghĩa gần nhau. Embedding giúp hệ thống tìm được mối liên hệ ngữ nghĩa này, kể cả khi câu hỏi không lặp lại chính xác từ ngữ trong tài liệu.

~~~text
Văn bản
  "Nhân viên gửi yêu cầu nghỉ phép cho quản lý"
                 |
                 v
          Mô hình embedding
                 |
                 v
Vector
  [0.12, -0.08, 0.31, ..., 0.04]
~~~

Các con số trong ví dụ chỉ minh họa cấu trúc vector, không phải kết quả của một mô hình cụ thể. Số chiều, phân bố giá trị và chất lượng biểu diễn phụ thuộc vào mô hình embedding được chọn.

### Embedding được dùng ở hai phía

Trong RAG dùng tìm kiếm vector, hệ thống tạo embedding cho từng chunk khi nạp dữ liệu và tạo embedding cho câu hỏi khi truy vấn. Hai loại vector này phải nằm trong cùng không gian biểu diễn để phép so sánh có ý nghĩa. Vì vậy, cần dùng mô hình tương thích và quản lý phiên bản mô hình nhất quán giữa lúc lập chỉ mục và lúc truy vấn.

Vector store thường lưu vector cùng nội dung và metadata của chunk. Khi có câu hỏi, hệ thống so sánh vector câu hỏi với các vector đã lưu, rồi trả về những bản ghi có độ tương đồng phù hợp.

Embedding **không phải** bản tóm tắt của tài liệu và cũng không thay thế nội dung gốc. Vector hỗ trợ tìm kiếm; văn bản của chunk mới là phần thường được đưa vào ngữ cảnh để mô hình ngôn ngữ đọc và sử dụng làm căn cứ trả lời.

Một số giới hạn cần lưu ý:

- Hai nội dung có vẻ giống nhau về từ ngữ chưa chắc giống nhau về ý nghĩa trong nghiệp vụ.
- Embedding có thể không biểu diễn tốt mã định danh, số hợp đồng, chuỗi chính xác hoặc các điều kiện logic phức tạp. Các trường hợp này có thể cần tìm kiếm từ khóa hoặc bộ lọc metadata bổ sung.
- Thay mô hình embedding có thể làm thay đổi không gian vector. Khi đó cần đánh giá khả năng tương thích và thường phải tạo lại embedding cho dữ liệu đã lập chỉ mục.
- Vector có chi phí lưu trữ và tính toán. Kích thước vector, số chunk và tần suất cập nhật đều ảnh hưởng đến chi phí vận hành.

## 5. Retriever

**Retriever** là thành phần nhận câu hỏi hoặc truy vấn và tìm các đoạn tri thức có khả năng liên quan để cung cấp cho bước tạo câu trả lời. Retriever chịu trách nhiệm lấy bằng chứng từ kho dữ liệu; nó không phải mô hình tạo câu trả lời cuối cùng.

Với tìm kiếm vector, retriever thường thực hiện các bước:

1. Nhận câu hỏi và tạo embedding truy vấn.
2. Tìm các vector gần với vector truy vấn trong vector store.
3. Áp dụng điều kiện lọc, chẳng hạn loại tài liệu, phiên bản hoặc nhóm quyền truy cập.
4. Trả về một tập chunk phù hợp cùng nội dung và metadata.

Trong Spring AI, **VectorStore** cung cấp khả năng thêm tài liệu và tìm kiếm tương đồng. Kiến trúc ứng dụng có thể gọi chức năng tìm kiếm của VectorStore trực tiếp hoặc đặt nó sau một thành phần điều phối truy xuất. Tùy phiên bản và cách tích hợp, Spring AI còn cho phép kết nối truy xuất với luồng hội thoại thông qua các advisor hoặc cơ chế retrieval augmentation.

### Những lựa chọn ảnh hưởng đến kết quả truy xuất

- **Top K:** giới hạn số lượng kết quả được lấy về. K quá thấp có thể bỏ sót bằng chứng; K quá cao làm tăng nội dung thừa và chi phí token.
- **Ngưỡng tương đồng:** loại kết quả có điểm phù hợp thấp. Ngưỡng cần được hiệu chỉnh bằng dữ liệu đánh giá, vì điểm số không phải xác suất đúng.
- **Metadata filter:** giới hạn phạm vi tìm kiếm theo tenant, quyền truy cập, loại tài liệu hoặc phiên bản. Đây là một phần quan trọng của kiểm soát truy cập.
- **Hybrid search:** kết hợp tìm kiếm ngữ nghĩa với tìm kiếm từ khóa để xử lý tốt hơn các truy vấn chứa mã, tên riêng hoặc thuật ngữ chính xác.
- **Reranking:** đánh giá lại tập kết quả ban đầu bằng một mô hình hoặc bộ chấm điểm khác để đưa các đoạn hữu ích lên trước.

Retriever tốt cần cân bằng giữa độ bao phủ và độ chính xác. Nếu lấy thiếu, mô hình không có đủ bằng chứng. Nếu lấy quá nhiều, ngữ cảnh bị nhiễu và có thể khiến mô hình chú ý đến phần không liên quan.

## 6. Ngữ cảnh (Context)

**Ngữ cảnh** là phần thông tin được chuẩn bị và gửi cùng câu hỏi cho mô hình ngôn ngữ tại thời điểm tạo câu trả lời. Trong RAG, ngữ cảnh thường bao gồm các chunk được retriever chọn, thông tin nguồn của chúng và chỉ dẫn về cách sử dụng bằng chứng.

Ngữ cảnh có thể được ghép từ nhiều thành phần:

- Chỉ dẫn hệ thống về vai trò, phạm vi và cách trả lời.
- Câu hỏi hiện tại của người dùng.
- Các chunk truy xuất được, kèm tên nguồn, trang hoặc đường dẫn tham chiếu.
- Lịch sử hội thoại cần thiết để hiểu đại từ hoặc yêu cầu nối tiếp.

Cần phân biệt **ngữ cảnh truy xuất** với **lịch sử hội thoại**. Lịch sử hội thoại cho biết người dùng và hệ thống đã trao đổi điều gì. Ngữ cảnh truy xuất cung cấp bằng chứng từ kho tri thức. Một ứng dụng có thể sử dụng cả hai, nhưng không nên mặc định mọi nội dung trong lịch sử đều là sự thật đã được xác minh.

Ví dụ, với câu hỏi “Tôi cần gửi yêu cầu nghỉ phép như thế nào?”, retriever tìm được hai chunk: một chunk mô tả nơi gửi yêu cầu và một chunk mô tả bước phê duyệt. Bộ dựng ngữ cảnh có thể đưa nội dung và thông tin nguồn vào prompt theo cấu trúc:

~~~text
CÂU HỎI
Tôi cần gửi yêu cầu nghỉ phép như thế nào?

TÀI LIỆU THAM KHẢO
[Nguồn 1: employee-handbook.pdf, trang 12, mục Quy trình]
Nhân viên gửi yêu cầu nghỉ phép cho quản lý trực tiếp.

[Nguồn 2: employee-handbook.pdf, trang 13, mục Phê duyệt]
Yêu cầu cần được quản lý phê duyệt trước ngày nghỉ.

YÊU CẦU TRẢ LỜI
Trả lời dựa trên tài liệu tham khảo.
Nếu tài liệu không cung cấp đủ thông tin, hãy nói rõ phần chưa có căn cứ.
Nêu nguồn tương ứng để người đọc kiểm tra.
~~~

Mô hình có thể dựa vào ngữ cảnh để diễn đạt câu trả lời. Tuy nhiên, việc đưa tài liệu vào prompt không tự động bảo đảm câu trả lời chính xác. Chunk có thể không liên quan, nội dung có thể lỗi thời, hoặc mô hình có thể diễn giải sai. Vì vậy, hệ thống cần đánh giá chất lượng truy xuất và chất lượng câu trả lời riêng biệt.

### Giới hạn ngữ cảnh

Mỗi mô hình có giới hạn token đầu vào. Nếu ghép quá nhiều chunk, prompt có thể vượt giới hạn hoặc chiếm phần lớn ngân sách token, làm tăng độ trễ và chi phí. Bộ dựng ngữ cảnh nên:

- Loại bỏ kết quả trùng lặp hoặc gần như trùng lặp.
- Ưu tiên đoạn có liên quan và có nguồn đáng tin cậy.
- Giữ đủ phần điều kiện, ngoại lệ và định nghĩa cần thiết để không làm sai ý.
- Đặt giới hạn số chunk hoặc ngân sách token.
- Giữ thông tin nguồn để hỗ trợ dẫn chứng và kiểm tra sau này.

Nếu tài liệu truy xuất không chứa câu trả lời, ứng dụng nên hướng dẫn mô hình nêu rõ thiếu bằng chứng hoặc yêu cầu người dùng bổ sung thông tin. Không nên ép mô hình suy đoán để lấp khoảng trống.

## 7. Kết nối các khái niệm trong Spring AI

Có thể ánh xạ các khái niệm vào những vai trò thường gặp trong Spring AI như sau:

| Khái niệm | Vai trò trong pipeline | Thành phần hoặc dữ liệu liên quan trong Spring AI |
|---|---|---|
| Tài liệu | Biểu diễn nội dung đã đọc và metadata | Document; các bộ đọc tài liệu |
| Đoạn văn | Đơn vị nội dung nhỏ dùng lập chỉ mục và truy xuất | Document sau bước chia nhỏ; bộ tách văn bản |
| Embedding | Chuyển văn bản thành vector | EmbeddingModel |
| Lưu trữ vector | Lưu vector, nội dung và metadata; tìm kiếm tương đồng | VectorStore |
| Retriever | Điều phối việc tìm các đoạn liên quan | Chức năng tìm kiếm của VectorStore và thành phần truy xuất trong kiến trúc ứng dụng |
| Ngữ cảnh | Cung cấp bằng chứng cho mô hình sinh | Prompt, advisor hoặc cơ chế retrieval augmentation |

Ví dụ dưới đây mô tả luồng ở mức khái niệm. Đây là mã giả để làm rõ quan hệ giữa các thành phần; cách khởi tạo và tên API cụ thể cần đối chiếu với phiên bản Spring AI mà dự án sử dụng.

~~~java
// Nạp dữ liệu
List<Document> sourceDocuments = documentReader.read();
List<Document> chunks = textSplitter.split(sourceDocuments);
vectorStore.add(chunks);

// Truy xuất khi có câu hỏi
SearchRequest request = SearchRequest.builder()
    .query(userQuestion)
    .topK(5)
    .build();

List<Document> relevantChunks = vectorStore.similaritySearch(request);

// Chuẩn bị context từ nội dung và metadata của các chunk.
// Sau đó gửi câu hỏi cùng context cho ChatModel.
String context = contextBuilder.build(relevantChunks);
String answer = answerGenerator.generate(userQuestion, context);
~~~

Trong một tích hợp thực tế, VectorStore thường phối hợp với EmbeddingModel đã được cấu hình để tạo và tìm vector. Thành phần dựng prompt cần quyết định cách định dạng nội dung, đưa nguồn vào câu trả lời và xử lý trường hợp không tìm thấy bằng chứng. Việc phân chia trách nhiệm rõ ràng giúp thay thế bộ đọc, mô hình embedding hoặc vector store mà không phải viết lại toàn bộ logic hỏi đáp.

## 8. Ví dụ xuyên suốt: hỏi đáp từ quy định nội bộ

Giả sử ứng dụng lưu trữ quy định nghỉ phép của doanh nghiệp và người dùng hỏi: “Yêu cầu nghỉ phép có cần được duyệt trước ngày nghỉ không?”

1. **Tài liệu:** bộ đọc lấy nội dung từ tệp quy định và tạo Document chứa văn bản cùng metadata về tên tệp, phiên bản và số trang.
2. **Chunk:** bộ chia tách điều khoản về cách gửi yêu cầu và phê duyệt thành một hoặc nhiều chunk. Mỗi chunk giữ metadata nguồn.
3. **Embedding:** mô hình embedding chuyển nội dung các chunk thành vector và vector store lưu chúng cùng dữ liệu liên quan.
4. **Retriever:** câu hỏi được chuyển thành vector truy vấn. Retriever tìm các chunk gần nghĩa, có thể kết hợp bộ lọc để chỉ tìm trong phiên bản quy định đang có hiệu lực và tài liệu người dùng được phép xem.
5. **Context:** ứng dụng chọn các chunk phù hợp, ghép nội dung với số trang và tên nguồn, rồi đặt câu hỏi cùng chỉ dẫn trả lời vào prompt.
6. **Mô hình ngôn ngữ:** mô hình tạo câu trả lời dựa trên bằng chứng đã cung cấp. Ứng dụng hiển thị nguồn để người dùng kiểm tra.

Nếu câu trả lời sai, cần xác định sai lệch xuất hiện ở đâu. Tài liệu có thể được trích xuất thiếu; chunk có thể bị cắt mất câu chứa điều kiện; embedding có thể không phù hợp với truy vấn; retriever có thể chọn nhầm phiên bản; hoặc prompt có thể bỏ qua phần ngoại lệ. Chỉ nhìn vào câu trả lời cuối cùng sẽ khó xác định nguyên nhân.

## 9. Những điểm cần kiểm tra khi thiết kế

| Dấu hiệu quan sát | Thành phần nên kiểm tra | Hướng xử lý |
|---|---|---|
| Tìm thấy đoạn nói về chủ đề gần đúng nhưng thiếu điều khoản cần thiết | Chunk và retriever | Kiểm tra ranh giới chunk, overlap, top K và cách xếp hạng |
| Truy vấn có mã hoặc tên chính xác nhưng kết quả kém | Embedding và retriever | Bổ sung tìm kiếm từ khóa hoặc hybrid search |
| Kết quả đến từ tài liệu cũ | Document, metadata và bộ lọc | Quản lý phiên bản, trạng thái hiệu lực và quy trình cập nhật chỉ mục |
| Câu trả lời không thể dẫn về tài liệu nguồn | Metadata và context builder | Giữ định danh, trang, tiêu đề hoặc URL nguồn trong suốt pipeline |
| Người dùng nhận được nội dung ngoài quyền truy cập | Retriever và bộ lọc metadata | Áp dụng quyền truy cập ở phía truy xuất trước khi tạo context |
| Prompt quá dài hoặc chi phí tăng | Chunk và context builder | Điều chỉnh kích thước chunk, số kết quả, loại bỏ trùng lặp và giới hạn token |

Khi đánh giá hệ thống, nên lưu lại câu hỏi, các chunk đã truy xuất, điểm tìm kiếm nếu có, metadata nguồn, phiên bản embedding và nội dung context cuối cùng. Những dữ liệu này giúp tái hiện một lần truy vấn, tìm nguyên nhân khi câu trả lời sai và đo lường thay đổi sau khi điều chỉnh pipeline. Cần tránh ghi log dữ liệu nhạy cảm hoặc toàn bộ nội dung tài liệu nếu chính sách bảo vệ dữ liệu không cho phép.

Khi đã nắm được năm khái niệm và mối liên hệ của chúng, người học có thể đọc một pipeline Spring AI RAG và lần theo đường đi của dữ liệu: từ tài liệu nguồn, qua các chunk và vector, đến những bằng chứng được đưa vào context để mô hình tạo câu trả lời.

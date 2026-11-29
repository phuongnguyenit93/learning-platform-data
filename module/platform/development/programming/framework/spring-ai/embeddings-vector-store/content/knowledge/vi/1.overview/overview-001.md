# Embeddings là gì và vì sao cần biểu diễn dữ liệu bằng vector

Trong ứng dụng thực tế, dữ liệu thường tồn tại dưới dạng câu văn, tài liệu, đoạn hội thoại, mô tả sản phẩm hoặc nội dung hướng dẫn. Người dùng có thể hỏi cùng một vấn đề bằng nhiều cách diễn đạt khác nhau. Một hệ thống tìm kiếm chỉ so khớp từ khóa có thể bỏ lỡ tài liệu phù hợp nếu câu hỏi và tài liệu dùng những từ khác nhau.

Embedding giải quyết một phần vấn đề đó bằng cách chuyển nội dung thành một dãy số có thể so sánh về mặt toán học. Khi các nội dung có ý nghĩa gần nhau được biểu diễn gần nhau trong một không gian vector, hệ thống có thể tìm tài liệu theo mức tương đồng ngữ nghĩa thay vì chỉ dựa vào từ xuất hiện giống hệt nhau.

Trong Spring AI, EmbeddingModel cung cấp lớp trừu tượng để tạo embedding, còn VectorStore cung cấp cách lưu trữ và truy xuất các tài liệu cùng vector của chúng. Hiểu đúng embedding là nền tảng để thiết kế quy trình xử lý tài liệu, chia đoạn, lưu vector, tìm kiếm và đánh giá chất lượng truy xuất.

## 1. Bài toán khi tìm kiếm bằng từ khóa

Giả sử kho tri thức của một cửa hàng có tài liệu:

- “Khách hàng có thể yêu cầu hoàn tiền trong vòng bảy ngày kể từ khi nhận hàng.”
- “Sản phẩm bị lỗi được đổi mới theo điều kiện bảo hành.”

Người dùng hỏi: “Tôi muốn lấy lại tiền vì món hàng vừa mua có vấn đề, phải làm sao?”

Truy vấn chứa các cụm “lấy lại tiền” và “món hàng có vấn đề”, trong khi tài liệu dùng “hoàn tiền” và “sản phẩm bị lỗi”. Tìm kiếm từ khóa đơn giản có thể không tìm được tài liệu đầu tiên, dù nội dung của nó liên quan trực tiếp đến nhu cầu của người dùng.

Tìm kiếm từ khóa vẫn rất hữu ích khi cần khớp chính xác mã đơn hàng, tên riêng, mã sản phẩm, số hiệu điều khoản hoặc một cụm từ bắt buộc. Tuy nhiên, từ khóa không tự hiểu rằng hai cách diễn đạt khác nhau có thể cùng nói về một ý. Đây là lý do hệ thống cần thêm một cách biểu diễn nội dung dựa trên ngữ nghĩa.

## 2. Embedding là gì?

**Embedding** là biểu diễn một đối tượng dữ liệu thành một vector số trong không gian nhiều chiều. Với bài toán tìm kiếm tài liệu bằng văn bản, mô hình embedding nhận một đoạn văn bản và trả về một mảng số thực có độ dài cố định theo kiến trúc của mô hình.

Ví dụ minh họa, một câu có thể được biểu diễn bằng vector:

~~~text
[0.12, -0.08, 0.43, 0.17, -0.31, ...]
~~~

Các con số trên chỉ minh họa hình thức dữ liệu, không phải kết quả của một mô hình cụ thể. Một mô hình có thể tạo vector gồm hàng trăm hoặc hàng nghìn chiều. Số chiều được quy định bởi mô hình embedding; ứng dụng không nên tự thay đổi độ dài vector.

Mỗi chiều là một thành phần trong biểu diễn đã được mô hình học từ dữ liệu huấn luyện. Thông thường, ta không thể diễn giải đơn giản rằng “chiều thứ 12 là giá cả” hay “chiều thứ 40 là cảm xúc”. Ý nghĩa được phân bố trong toàn bộ vector và các quan hệ giữa những vector mới là điều hữu ích cho việc tìm kiếm.

Mô hình embedding học cách ánh xạ những nội dung có quan hệ về ngữ nghĩa vào các vùng gần nhau trong không gian vector. Vì vậy, hai câu có cách viết khác nhau nhưng cùng đề cập đến một nhu cầu thường có cơ hội nhận được vector gần nhau hơn hai câu nói về chủ đề không liên quan.

### 2.1. Embedding văn bản hoạt động ở mức nào?

Một mô hình ngôn ngữ thường xử lý văn bản qua các token và các lớp tính toán bên trong. Tùy kiến trúc, mô hình có thể tạo biểu diễn cho từng token rồi tổng hợp thành một vector đại diện cho cả đầu vào. Trong ứng dụng tìm kiếm, vector đại diện cho một câu, một đoạn văn hoặc một chunk tài liệu thường là thứ được lưu vào vector store.

Độ dài và nội dung đầu vào có ảnh hưởng đến vector. Nếu đưa cả một tài liệu rất dài vào một lần, vector kết quả có thể không làm nổi bật phần thông tin nhỏ mà người dùng cần tìm. Vì vậy, hệ thống xử lý tri thức thường chia tài liệu thành các đoạn có kích thước phù hợp trước khi tạo embedding.

Embedding không phải bản tóm tắt bằng ngôn ngữ tự nhiên, cũng không phải bản mã hóa có thể giải mã ngược để lấy lại nguyên văn đầu vào. Nó là biểu diễn số phục vụ các phép tính như đo khoảng cách và xếp hạng độ tương đồng.

### 2.2. Không gian vector

Có thể hình dung mỗi vector là một điểm trong không gian nhiều chiều. Với không gian hai chiều, một điểm có tọa độ (x, y); với embedding, điểm có thể có hàng trăm hoặc hàng nghìn tọa độ.

Ví dụ trực quan dưới đây dùng hai chiều giả lập để minh họa ý tưởng. Embedding thực tế thường có nhiều chiều hơn và không thể quan sát trực tiếp theo cách này.

~~~text
                 Chủ đề A
                    •  •
                 •

       •
  Chủ đề B

                         •       •
                           Chủ đề C
~~~

Các điểm gần nhau có thể đại diện cho nội dung tương đồng theo cách mô hình đã học. Khoảng cách gần không có nghĩa hai đoạn văn giống hệt nhau; chúng có thể dùng từ khác nhau, có độ dài khác nhau hoặc diễn đạt cùng một ý từ các góc nhìn khác nhau.

Không gian này phụ thuộc vào mô hình embedding. Hai mô hình khác nhau có thể tạo vector có số chiều khác nhau và tổ chức không gian theo cách khác nhau. Không nên lấy vector của một mô hình để so sánh trực tiếp với vector của mô hình khác, kể cả khi hai vector tình cờ có cùng số chiều.

## 3. Đo mức tương đồng giữa các vector

Sau khi chuyển truy vấn và tài liệu thành vector, hệ thống cần một phép đo để xác định vector nào gần với vector truy vấn nhất. Ba cách thường gặp là cosine similarity, dot product và Euclidean distance.

### 3.1. Cosine similarity

Cosine similarity đo cosin của góc giữa hai vector:

\[
\operatorname{cosine}(A,B)=
\frac{A\cdot B}{\|A\|\|B\|}
\]

Trong đó:

- \(A\cdot B\) là tích vô hướng của hai vector.
- \(\|A\|\) và \(\|B\|\) là độ dài của từng vector.

Cosine similarity tập trung vào hướng của vector. Với quy ước toán học tổng quát, giá trị nằm trong khoảng từ -1 đến 1; giá trị càng cao thường biểu thị hướng càng gần nhau. Các mô hình và hệ thống cụ thể có thể tạo ra phân bố điểm hẹp hơn.

### 3.2. Dot product

Dot product là tổng tích của các cặp thành phần tương ứng. Nếu vector đã được chuẩn hóa về độ dài bằng 1, dot product bằng cosine similarity. Nếu vector chưa chuẩn hóa, độ lớn của vector cũng ảnh hưởng đến kết quả.

### 3.3. Euclidean distance

Euclidean distance đo khoảng cách đường thẳng giữa hai điểm:

\[
d(A,B)=\sqrt{\sum_{i=1}^{n}(A_i-B_i)^2}
\]

Với khoảng cách này, giá trị càng nhỏ thì hai vector càng gần nhau. Vì cosine similarity thường được xếp theo điểm cao nhất còn Euclidean distance thường được xếp theo khoảng cách thấp nhất, cần hiểu đúng quy ước của vector store đang sử dụng.

| Phép đo | Ý nghĩa | Cách xếp hạng thường dùng |
|---|---|---|
| Cosine similarity | Mức gần nhau về hướng | Điểm cao hơn đứng trước |
| Dot product | Tích vô hướng, chịu ảnh hưởng độ lớn nếu chưa chuẩn hóa | Điểm cao hơn đứng trước |
| Euclidean distance | Khoảng cách giữa hai điểm | Khoảng cách thấp hơn đứng trước |

Không có một ngưỡng điểm tương đồng dùng đúng cho mọi mô hình và mọi bộ dữ liệu. Điểm 0,8 không có nghĩa là xác suất đúng 80%. Ngưỡng lọc cần được chọn bằng cách thử trên các truy vấn và tài liệu đại diện cho ứng dụng thực tế.

## 4. Embedding hỗ trợ tìm kiếm ngữ nghĩa như thế nào?

Quy trình tìm kiếm ngữ nghĩa thường có hai phía:

1. **Phía tài liệu:** chia tài liệu thành các đoạn phù hợp, tạo embedding cho từng đoạn và lưu vector cùng nội dung, định danh nguồn và metadata.
2. **Phía truy vấn:** nhận câu hỏi của người dùng, tạo embedding bằng mô hình tương thích, rồi tìm các vector gần nhất trong kho.

Khi người dùng hỏi “làm thế nào để lấy lại tiền?”, vector của câu hỏi có thể gần vector của đoạn nói về “hoàn tiền” hơn một đoạn nói về “bảo hành sản phẩm”, dù không có từ nào trùng khớp hoàn toàn. Vector store trả về các đoạn có điểm tương đồng tốt để ứng dụng tiếp tục hiển thị hoặc đưa vào ngữ cảnh cho mô hình ngôn ngữ.

Điều này không bảo đảm kết quả luôn đúng. Mô hình có thể đặt gần nhau những nội dung dùng từ tương tự nhưng khác ý, bỏ lỡ tên riêng hoặc không hiểu chính xác một quy định chuyên ngành. Chất lượng phụ thuộc vào mô hình, cách chia đoạn, chất lượng dữ liệu, cách tìm kiếm và cách đánh giá.

### 4.1. So sánh tìm kiếm từ khóa và tìm kiếm vector

| Tiêu chí | Tìm kiếm từ khóa | Tìm kiếm vector |
|---|---|---|
| Cơ sở so khớp | Từ, cụm từ hoặc trường dữ liệu | Mức gần nhau giữa các embedding |
| Khác biệt cách diễn đạt | Có thể bỏ lỡ nếu từ không trùng | Có thể tìm được nội dung gần nghĩa |
| Mã định danh chính xác | Rất phù hợp | Thường không phải thế mạnh |
| Kết quả | Dựa trên quy tắc khớp và xếp hạng văn bản | Dựa trên độ tương đồng vector |
| Rủi ro | Bỏ sót từ đồng nghĩa hoặc cách diễn đạt khác | Trả về nội dung gần chủ đề nhưng sai chi tiết |

Trong nhiều hệ thống, kết hợp tìm kiếm từ khóa và tìm kiếm vector đem lại kết quả tốt hơn chỉ dùng một cách. Tìm kiếm lai (hybrid search) có thể dùng vector để tìm nội dung gần nghĩa, đồng thời dùng từ khóa để giữ khả năng khớp chính xác với mã, tên hoặc thuật ngữ.

## 5. Vì sao ứng dụng cần biểu diễn dữ liệu bằng vector?

Embedding hữu ích khi ứng dụng cần so sánh nội dung theo ý nghĩa thay vì chỉ so sánh chuỗi ký tự.

- **Tìm kiếm ngữ nghĩa:** tìm đoạn tài liệu liên quan đến câu hỏi dù cách diễn đạt khác nhau.
- **RAG (Retrieval-Augmented Generation):** truy xuất các đoạn tri thức phù hợp rồi đưa chúng vào ngữ cảnh để mô hình ngôn ngữ tạo câu trả lời có căn cứ.
- **Gợi ý nội dung hoặc sản phẩm:** tìm các mục có mô tả gần với sở thích hoặc nội dung đang xem.
- **Phân nhóm và khám phá dữ liệu:** nhóm các đoạn văn bản có biểu diễn gần nhau để hỗ trợ phân loại hoặc phân tích.
- **Phát hiện nội dung tương tự:** tìm các tài liệu hoặc đoạn mô tả gần trùng lặp để hỗ trợ rà soát.

Embedding tạo ra một cách biểu diễn thuận tiện cho các tác vụ này, nhưng không tự thực hiện toàn bộ nghiệp vụ. Ví dụ, trong RAG, embedding và vector search giúp tìm ngữ cảnh; mô hình ngôn ngữ vẫn cần đọc ngữ cảnh, tổng hợp câu trả lời và tuân thủ quy tắc của ứng dụng.

## 6. EmbeddingModel và VectorStore trong Spring AI

Spring AI cung cấp các abstraction để ứng dụng làm việc với nhiều nhà cung cấp embedding và nhiều hệ lưu trữ vector thông qua một cách tích hợp thống nhất.

### 6.1. EmbeddingModel

EmbeddingModel đại diện cho mô hình chuyển nội dung thành vector. Ứng dụng gọi abstraction này thay vì phải tự viết logic giao tiếp riêng cho từng nhà cung cấp.

Ví dụ Java tối giản:

~~~java
@Service
public class TextEmbeddingService {

    private final EmbeddingModel embeddingModel;

    public TextEmbeddingService(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public float[] embed(String text) {
        return embeddingModel.embed(text);
    }
}
~~~

Đoạn mã minh họa cách sử dụng abstraction. Để chạy được, dự án cần khai báo starter hoặc dependency của nhà cung cấp embedding, cấu hình thông tin kết nối và tạo bean phù hợp theo phiên bản Spring AI đang dùng.

Kết quả float[] là vector số. Ứng dụng thường không cần tự tính vector cho mọi tài liệu nếu đang dùng VectorStore, vì vector store có thể phối hợp với embedding model được cấu hình để tạo embedding khi thêm tài liệu và khi tìm kiếm.

### 6.2. VectorStore

VectorStore là abstraction quản lý việc thêm tài liệu và tìm các tài liệu tương đồng. Trong Spring AI, nội dung thường được đóng gói dưới dạng Document, bao gồm phần văn bản và metadata. Vector store lưu trữ biểu diễn vector cùng dữ liệu cần thiết để trả lại tài liệu khi truy xuất.

Ví dụ luồng thêm và tìm tài liệu:

~~~java
Document document = new Document(
    "Khách hàng có thể yêu cầu hoàn tiền trong vòng bảy ngày.",
    Map.of("source", "refund-policy", "language", "vi")
);

vectorStore.add(List.of(document));

List<Document> results = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("Tôi muốn lấy lại tiền sau khi mua hàng.")
        .topK(5)
        .build()
);
~~~

Đây là ví dụ khái quát; cần có bean VectorStore đã cấu hình và các import tương ứng. Khi thêm tài liệu, vector store sử dụng embedding model được liên kết để tạo vector. Khi tìm kiếm, câu truy vấn cũng được chuyển thành vector để so sánh với các vector đã lưu.

Hai thành phần có vai trò khác nhau:

| Thành phần | Trách nhiệm chính |
|---|---|
| EmbeddingModel | Biến văn bản hoặc đầu vào được hỗ trợ thành vector |
| VectorStore | Lưu tài liệu và vector, tìm các tài liệu có vector gần truy vấn |
| Document | Mang nội dung và metadata của một đơn vị dữ liệu |
| SearchRequest | Mô tả truy vấn tìm kiếm, chẳng hạn câu hỏi và số kết quả cần lấy |

Việc dùng abstraction giúp ứng dụng thay đổi nhà cung cấp hoặc backend dễ hơn, nhưng không loại bỏ yêu cầu cấu hình tương thích. Mô hình embedding và cấu trúc vector trong kho phải thống nhất về số chiều và cách diễn giải vector.

## 7. Từ tài liệu đến kết quả truy xuất

Một hệ thống embeddings và vector store thường triển khai theo chuỗi bước sau:

1. **Nạp dữ liệu:** đọc PDF, HTML, trang hướng dẫn, bản ghi hoặc nguồn dữ liệu khác; trích xuất văn bản và thông tin nguồn.
2. **Làm sạch:** xử lý nội dung rỗng, ký tự thừa, tiêu đề lặp, lỗi trích xuất và các phần không cần tìm kiếm.
3. **Chunking:** chia tài liệu thành những đoạn đủ nhỏ để mỗi vector đại diện cho một chủ đề hoặc đơn vị thông tin tương đối rõ ràng.
4. **Gắn metadata:** lưu nguồn, tiêu đề, số trang, loại tài liệu, ngôn ngữ, tenant hoặc quyền truy cập cần thiết.
5. **Tạo embedding:** dùng cùng một cấu hình mô hình phù hợp để chuyển từng chunk thành vector.
6. **Lưu vector:** ghi nội dung, vector và metadata vào vector store.
7. **Tìm kiếm:** tạo embedding cho câu hỏi, tìm các vector gần nhất và áp dụng điều kiện lọc phù hợp.
8. **Đánh giá:** kiểm tra các đoạn được truy xuất có thực sự chứa câu trả lời hay không, sau đó điều chỉnh dữ liệu, chunking, mô hình và tham số tìm kiếm.

### 7.1. Vì sao cần chunking?

Một tài liệu có thể chứa nhiều chủ đề. Nếu tạo một vector cho toàn bộ tài liệu dài, thông tin của các phần khác nhau bị gộp vào cùng biểu diễn. Truy vấn về một chi tiết nhỏ có thể khó tìm đúng phần cần thiết.

Chia tài liệu thành chunk giúp vector đại diện cho những đoạn nội dung tập trung hơn. Tuy nhiên, chunk quá ngắn có thể mất ngữ cảnh, ví dụ một câu chứa “điều kiện này” nhưng không còn tiêu đề hoặc đoạn giải thích trước đó. Chunk quá dài lại làm nhiều chủ đề bị trộn với nhau.

Kích thước chunk và phần chồng lặp (overlap) cần được thử nghiệm theo cấu trúc tài liệu và loại câu hỏi. Nên giữ metadata như tiêu đề, đường dẫn, trang hoặc mã tài liệu để có thể truy vết đoạn kết quả về nguồn gốc.

### 7.2. Metadata và bộ lọc

Vector biểu diễn ngữ nghĩa của nội dung; metadata lưu các thuộc tính mô tả nội dung và ngữ cảnh sử dụng. Ví dụ:

~~~json
{
  "source": "refund-policy.pdf",
  "page": 3,
  "language": "vi",
  "documentType": "policy",
  "tenantId": "tenant-a"
}
~~~

Khi tìm kiếm, ứng dụng có thể kết hợp độ tương đồng vector với điều kiện metadata, chẳng hạn chỉ tìm tài liệu tiếng Việt, chỉ tìm trong nhóm chính sách hoặc giới hạn theo tenant của người dùng. Bộ lọc quyền truy cập cần được áp dụng ở phía máy chủ dựa trên danh tính và quyền đã xác thực; không nên tin metadata do người dùng tự gửi lên để quyết định họ được đọc tài liệu nào.

## 8. Lưu trữ vector với PostgreSQL và PGvector

Vector store có thể được triển khai trên các hệ quản trị hoặc dịch vụ chuyên lưu vector. Với PostgreSQL, extension pgvector bổ sung kiểu dữ liệu và các phép toán cần thiết để lưu, so sánh và lập chỉ mục vector.

Khi tích hợp PGvector với Spring AI, ứng dụng vẫn làm việc qua abstraction VectorStore. Phần cấu hình backend chịu trách nhiệm kết nối PostgreSQL, chuẩn bị schema, xác định số chiều vector và lựa chọn kiểu chỉ mục hoặc phép đo phù hợp.

Một bản ghi vector thường cần gắn kết các thông tin:

- Vector embedding của chunk.
- Nội dung chunk để trả về sau khi tìm kiếm.
- Metadata để lọc và truy vết nguồn.
- Định danh bản ghi hoặc tài liệu để cập nhật và xóa khi dữ liệu nguồn thay đổi.

Số chiều của cột vector phải khớp với số chiều mà embedding model tạo ra. Khi thay đổi sang mô hình có số chiều khác, cần có kế hoạch chuyển đổi schema và tạo lại embedding cho dữ liệu cũ. Không thể chỉ đổi cấu hình mô hình rồi tiếp tục so sánh vector cũ với vector mới.

Với dữ liệu lớn, chỉ mục vector có thể tăng tốc truy vấn gần đúng. Đổi lại, cấu hình chỉ mục có thể tạo ra đánh đổi giữa tốc độ, bộ nhớ, dung lượng và độ đầy đủ của kết quả. Cần đo trên quy mô dữ liệu và tải truy vấn thực tế trước khi chọn cấu hình vận hành.

## 9. Những giới hạn cần hiểu trước khi sử dụng

Embedding là công cụ biểu diễn và so sánh nội dung, không phải cơ chế bảo đảm hiểu đúng mọi văn bản.

- **Không bảo đảm sự thật:** hai đoạn sai nhưng diễn đạt giống nhau vẫn có thể có vector gần nhau.
- **Không thay thế tìm kiếm chính xác:** mã định danh, số liệu, tên riêng và điều khoản cần chiến lược khớp chính xác hoặc tìm kiếm lai.
- **Phụ thuộc dữ liệu và ngôn ngữ:** mô hình có thể xử lý không đồng đều giữa các ngôn ngữ, lĩnh vực và kiểu tài liệu. Cần kiểm tra chất lượng trên dữ liệu tiếng Việt và thuật ngữ chuyên ngành của ứng dụng.
- **Phụ thuộc mô hình:** không so sánh trực tiếp vector từ các mô hình hoặc phiên bản không tương thích. Khi đổi mô hình, cần đánh giá và thường phải tạo lại vector trong kho.
- **Phụ thuộc cách chia đoạn:** chunk mất tiêu đề, ngữ cảnh hoặc ranh giới nội dung có thể tạo ra kết quả khó hiểu.
- **Điểm tương đồng cần hiệu chỉnh:** điểm số là tín hiệu xếp hạng, không phải xác suất câu trả lời đúng. Chọn top-k và ngưỡng lọc bằng đánh giá thực nghiệm.
- **Có chi phí xử lý và lưu trữ:** tạo embedding tiêu tốn thời gian, tài nguyên hoặc chi phí API; lưu nhiều vector làm tăng dung lượng và chi phí truy vấn.
- **Có yêu cầu bảo vệ dữ liệu:** embedding không phải mã hóa hay ẩn danh dữ liệu. Không nên coi việc chuyển văn bản thành vector là đủ để bảo vệ thông tin nhạy cảm. Cần áp dụng kiểm soát truy cập, lọc theo tenant, chính sách lưu giữ và quy trình xóa dữ liệu phù hợp.

Một hệ thống tốt cần đo chất lượng truy xuất bằng các câu hỏi mẫu có đáp án hoặc tài liệu liên quan đã biết. Có thể kiểm tra liệu tài liệu đúng có xuất hiện trong top-k, thứ hạng của nó, mức độ bao phủ và độ chính xác của các đoạn được trả về. Sau đó mới điều chỉnh mô hình, chunking, metadata, phép đo, chỉ mục và tham số tìm kiếm.

## 10. Ví dụ tổng hợp

Giả sử ứng dụng lưu bộ hướng dẫn hỗ trợ khách hàng. Tài liệu nguồn có ba đoạn:

| Chunk | Nội dung |
|---|---|
| A | “Khách hàng có thể yêu cầu hoàn tiền trong vòng bảy ngày kể từ khi nhận hàng.” |
| B | “Sản phẩm bị lỗi được tiếp nhận để kiểm tra và đổi mới theo điều kiện bảo hành.” |
| C | “Đơn hàng được giao đến địa chỉ đã xác nhận trong thời gian dự kiến.” |

Hệ thống tạo embedding riêng cho A, B và C rồi lưu cùng metadata nguồn. Người dùng hỏi: “Tôi muốn lấy lại tiền vì vừa nhận hàng và đổi ý.”

Ứng dụng tạo embedding cho câu hỏi và tìm các vector gần nhất. Nếu mô hình biểu diễn tốt mối quan hệ giữa “lấy lại tiền” và “hoàn tiền”, chunk A có thể được xếp hạng cao. Chunk B có thể xuất hiện nếu truy vấn gợi đến sản phẩm có vấn đề, còn chunk C thường ít liên quan hơn.

Kết quả tìm kiếm chỉ là các đoạn ứng viên. Nếu dùng RAG, ứng dụng tiếp tục đưa chunk phù hợp vào ngữ cảnh của mô hình ngôn ngữ, yêu cầu câu trả lời dựa trên tài liệu và có thể dẫn nguồn để người dùng kiểm tra. Nếu kết quả không có đoạn nói về đúng trường hợp “đổi ý”, hệ thống nên thể hiện giới hạn của tài liệu thay vì suy diễn rằng chính sách chắc chắn cho phép hoàn tiền.

Ví dụ này cho thấy embedding giúp vượt qua khác biệt cách diễn đạt, còn chất lượng cuối cùng vẫn phụ thuộc vào nội dung nguồn, quy trình truy xuất và cách ứng dụng sử dụng kết quả.

## 11. Những nguyên tắc thiết kế ban đầu

Khi bắt đầu xây dựng chức năng embeddings và vector store với Spring AI, nên xác định rõ các điểm sau:

1. Chọn embedding model hỗ trợ ngôn ngữ và loại dữ liệu của ứng dụng; ghi nhận tên, phiên bản và số chiều.
2. Dùng cùng cấu hình embedding cho tài liệu và truy vấn trong một không gian vector.
3. Chia tài liệu theo cấu trúc và ngữ nghĩa; giữ metadata đủ để truy vết và lọc.
4. Chọn vector store dựa trên quy mô dữ liệu, khả năng lọc, vận hành, sao lưu và chi phí.
5. Đo chất lượng bằng tập truy vấn đại diện trước khi chọn top-k, ngưỡng tương đồng hoặc chỉ mục.
6. Thiết kế cập nhật, xóa và tái tạo embedding khi tài liệu nguồn hoặc mô hình thay đổi.
7. Kiểm soát quyền truy cập vào cả nội dung được lưu và kết quả truy xuất.

Embedding biến văn bản thành một biểu diễn số để máy tính có thể đo mức tương đồng ngữ nghĩa. Trong Spring AI, EmbeddingModel tạo biểu diễn đó và VectorStore giúp lưu, tìm các tài liệu liên quan. Khi kết hợp với chunking hợp lý, metadata, bộ lọc và đánh giá truy xuất, hai abstraction này tạo nền tảng cho tìm kiếm ngữ nghĩa và các ứng dụng RAG.

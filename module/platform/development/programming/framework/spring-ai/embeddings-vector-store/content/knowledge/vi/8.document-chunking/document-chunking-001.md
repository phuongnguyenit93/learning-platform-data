# Vì sao cần chia đoạn trước khi tạo embeddings

Một tài liệu dài có thể chứa nhiều chủ đề, quy trình, điều kiện và ví dụ. Nếu tạo một embedding duy nhất cho toàn bộ tài liệu, vector thu được phải đại diện cho tất cả nội dung cùng lúc. Khi người dùng hỏi một câu cụ thể, vector đó có thể không phản ánh đủ rõ phần thông tin cần tìm. Ngược lại, nếu chia tài liệu thành những đoạn quá nhỏ, mỗi đoạn có thể mất ngữ cảnh và không còn diễn đạt được một ý hoàn chỉnh.

Chia đoạn (chunking) là bước tách tài liệu thành các đơn vị nội dung nhỏ hơn trước khi tạo embedding và lưu vào `VectorStore`. Mục tiêu là tạo ra những đoạn đủ tập trung để truy xuất chính xác, đồng thời giữ đủ ngữ cảnh để đoạn văn vẫn có ý nghĩa khi được trả về cho ứng dụng hoặc mô hình ngôn ngữ.

Trong Spring AI, quy trình thường bắt đầu từ `Document`, dùng `TextSplitter` hoặc một chiến lược chia đoạn phù hợp để tạo danh sách `Document` con, sau đó đưa các đoạn này vào `VectorStore`. Kích thước chunk, ranh giới nội dung, overlap và metadata đều ảnh hưởng trực tiếp đến chất lượng tìm kiếm ngữ nghĩa, chi phí embedding và khả năng dựng lại câu trả lời.

## 1. Vì sao không embedding toàn bộ tài liệu thành một vector?

Giả sử một tài liệu hướng dẫn vận hành có 30 trang, gồm các phần:

- Cài đặt PostgreSQL.
- Cấu hình kết nối trong Spring Boot.
- Tạo index và tối ưu truy vấn.
- Sao lưu, phục hồi và xử lý sự cố.

Người dùng hỏi: “Làm thế nào để cấu hình JDBC URL trong Spring Boot?”. Nếu toàn bộ 30 trang được đưa vào một lần embedding, vector phải tóm lược tín hiệu từ tất cả chủ đề. Những đoạn nói về JDBC URL chỉ là một phần nhỏ trong biểu diễn chung. Khi truy vấn, hệ thống có thể trả về tài liệu này nhưng không chỉ ra chính xác trang hoặc đoạn chứa cấu hình cần tìm.

Nếu chia tài liệu thành các chunk theo từng mục, ví dụ chunk về `application.yml`, chunk về connection pool và chunk về backup, mỗi vector đại diện cho nội dung tập trung hơn. Truy vấn về JDBC URL có cơ hội khớp trực tiếp với chunk cấu hình kết nối. Kết quả cũng có thể mang theo số trang, tiêu đề và nguồn để ứng dụng hiển thị đúng vị trí.

Embedding toàn bộ tài liệu còn có thể gặp các vấn đề sau:

- **Lẫn nhiều chủ đề:** các ý không liên quan cùng ảnh hưởng tới một vector, khiến tín hiệu của chủ đề cần tìm yếu đi.
- **Vượt giới hạn đầu vào:** embedding model có giới hạn token hoặc kích thước request. Văn bản quá dài có thể bị từ chối, bị cắt hoặc phải xử lý theo quy tắc riêng của provider.
- **Khó xác định vị trí:** kết quả chỉ trỏ tới tài liệu lớn, buộc ứng dụng hoặc người dùng tự tìm lại đoạn phù hợp.
- **Khó cập nhật cục bộ:** thay đổi một mục nhỏ có thể buộc hệ thống tạo lại embedding của cả tài liệu.
- **Khó kiểm soát ngữ cảnh cho RAG:** đưa toàn bộ tài liệu vào prompt sẽ tốn token và có thể chứa nhiều phần không liên quan.

Chia đoạn giúp mỗi đơn vị được lập chỉ mục gần với đơn vị mà người dùng muốn tìm và đọc.

## 2. Vì sao không chia thành từng câu hoặc từng mẩu thật nhỏ?

Chunk nhỏ có thể làm truy xuất chính xác hơn khi mỗi chunk thể hiện một ý hoàn chỉnh. Nhưng nếu chia quá nhỏ, đoạn văn có thể mất chủ thể, điều kiện hoặc phần giải thích cần thiết.

Ví dụ, nếu tách một quy trình thành các câu độc lập:

| Chunk | Nội dung |
|---|---|
| 1 | Tạo một database mới. |
| 2 | Cấp quyền cho tài khoản ứng dụng. |
| 3 | Cập nhật JDBC URL trong cấu hình. |
| 4 | Khởi động lại service. |

Các câu này có thể cần nhau để giải thích một quy trình. Câu “Cấp quyền cho tài khoản ứng dụng” thiếu thông tin tài khoản nào, quyền gì và thuộc database nào. Một câu truy vấn về cấu hình kết nối có thể chỉ tìm được chunk 3, bỏ qua điều kiện quyền ở chunk 2.

Chunk quá nhỏ thường dẫn đến:

- **Mất ngữ cảnh:** đại từ, thuật ngữ, điều kiện và tham chiếu ở đoạn trước không còn đi cùng nội dung.
- **Tăng số vector:** cùng một tài liệu tạo ra nhiều bản ghi hơn, làm tăng dung lượng index và chi phí quản lý.
- **Tăng kết quả trùng hoặc rời rạc:** một câu hỏi có thể lấy nhiều câu đơn lẻ thay vì một lời giải thích hoàn chỉnh.
- **Tăng số lần truy xuất cần thiết:** ứng dụng phải ghép nhiều chunk để dựng lại một quy trình hoặc lập luận.

Đơn vị chunk tốt thường là một đoạn hoặc nhóm đoạn cùng chủ đề, một bước quy trình có đủ điều kiện, một mục tài liệu, hoặc một nhóm hàng dữ liệu có ngữ nghĩa hoàn chỉnh. Độ dài phải phù hợp với loại tài liệu và cách người dùng đặt câu hỏi.

## 3. Chunking cải thiện retrieval như thế nào?

Khi truy vấn, `EmbeddingModel` tạo vector cho câu hỏi. `VectorStore` tìm những vector tài liệu gần vector truy vấn theo độ đo được cấu hình. Nếu mỗi vector đại diện cho một đoạn tập trung, hệ thống có thể xếp hạng các phần nội dung cụ thể thay vì phải xếp hạng một tài liệu chứa nhiều chủ đề.

Chunking có thể cải thiện:

1. **Độ chính xác của kết quả đầu:** chunk tập trung làm giảm nội dung không liên quan trong một đơn vị truy xuất.
2. **Khả năng tìm đúng vị trí:** metadata có thể chỉ rõ tài liệu, trang, heading hoặc khoảng dòng.
3. **Khả năng đưa ngữ cảnh vào RAG:** ứng dụng chỉ gửi các đoạn liên quan vào prompt, giúp tiết kiệm context window.
4. **Khả năng cập nhật:** khi một phần tài liệu thay đổi, có thể tạo lại embedding cho những chunk chịu ảnh hưởng nếu hệ thống theo dõi phiên bản và định danh ổn định.
5. **Khả năng kiểm soát quyền:** metadata của từng chunk cho phép áp dụng tenant, trạng thái, phạm vi tài liệu hoặc quyền truy cập khi truy xuất.

Chunking không tự động bảo đảm kết quả tốt. Nếu chia sai cấu trúc, một chunk có thể tách tiêu đề khỏi nội dung, tách điều kiện khỏi quy tắc, hoặc gom nhiều chủ đề không liên quan. Chất lượng cần được đo bằng tập truy vấn và tài liệu thực tế.

## 4. Kích thước chunk ảnh hưởng thế nào?

Kích thước chunk là một trong những tham số quan trọng nhất. Chunk lớn chứa nhiều ngữ cảnh, nhưng vector có thể đại diện cho nhiều ý. Chunk nhỏ tập trung hơn, nhưng có nguy cơ mất thông tin cần để hiểu câu trả lời.

| Kích thước | Ưu điểm | Hạn chế | Ví dụ phù hợp |
|---|---|---|---|
| Nhỏ | Nội dung tập trung, định vị chi tiết tốt | Dễ mất ngữ cảnh, tăng số vector và kết quả rời rạc | FAQ ngắn, log theo sự kiện, đoạn code có chức năng độc lập |
| Trung bình | Cân bằng giữa ngữ cảnh và độ tập trung | Vẫn cần chọn ranh giới phù hợp | Hướng dẫn, tài liệu kỹ thuật, mục trong handbook |
| Lớn | Giữ được giải thích và quan hệ giữa nhiều đoạn | Vector có thể trộn nhiều chủ đề, tốn context khi đưa vào RAG | Phân tích dài, quy trình có nhiều điều kiện liên kết |

Không có một con số tối ưu cho mọi hệ thống. Có thể bắt đầu thử nghiệm với vài trăm token mỗi chunk, sau đó so sánh các mức nhỏ hơn và lớn hơn trên cùng tập dữ liệu. Kích thước cần nằm trong giới hạn đầu vào của embedding model, đồng thời phải đủ nhỏ để ứng dụng có thể đưa một số chunk vào context window của mô hình sinh câu trả lời.

### Phân biệt token và ký tự

Giới hạn của mô hình thường được tính bằng token, không phải số ký tự. Một từ tiếng Việt có dấu, một đoạn code, URL hoặc chuỗi định danh có thể được token hóa khác với cách đếm ký tự. Vì vậy, `chunkSize = 1000` không có ý nghĩa nếu chưa xác định đơn vị của tham số đó.

Khi cấu hình splitter, hãy đọc tài liệu của phiên bản đang dùng để biết kích thước tính theo token, ký tự hay một đơn vị nội bộ. Nếu cần bảo đảm không vượt giới hạn provider, nên dùng tokenizer tương thích với model hoặc đặt ngưỡng an toàn có kiểm tra trước khi gọi embedding API.

## 5. Overlap giúp giữ ngữ cảnh qua ranh giới chunk

Khi chia văn bản thành các đoạn liên tiếp, một ý có thể bắt đầu ở cuối chunk trước và kết thúc ở đầu chunk sau. Nếu hai chunk không có phần giao nhau, truy vấn chỉ khớp với một nửa ý có thể bỏ lỡ phần điều kiện hoặc kết luận còn lại.

Overlap là phần nội dung được lặp lại giữa hai chunk liền kề. Ví dụ, với chunk 500 token và overlap 80 token, chunk tiếp theo bắt đầu lùi lại để giữ lại khoảng 80 token cuối của chunk trước. Các giá trị chỉ mang tính minh họa; cần điều chỉnh theo cấu trúc tài liệu và giới hạn model.

```mermaid
flowchart LR
    A["Chunk 1: token 1-500"] --> B["Chunk 2: token 421-920"]
    B --> C["Chunk 3: token 841-1340"]
    A -. "Overlap 80 token" .-> B
    B -. "Overlap 80 token" .-> C
```

Overlap có ích khi:

- Một định nghĩa hoặc quy tắc kéo dài qua ranh giới đoạn.
- Một đoạn giải thích phụ thuộc vào câu ngay trước đó.
- Tài liệu có quy trình hoặc điều kiện được trình bày liên tục.
- Người dùng thường hỏi về một chi tiết nằm sát cuối mục.

Overlap quá lớn làm tăng nội dung trùng lặp, số vector, chi phí embedding và khả năng top-k trả về nhiều chunk gần như giống nhau. Nếu overlap chiếm phần lớn kích thước chunk, lợi ích của việc chia nhỏ giảm đi. Hãy dùng overlap vừa đủ và đánh giá số lượng kết quả trùng trong tập truy vấn.

## 6. Chọn ranh giới chunk theo cấu trúc nội dung

Không phải mọi tài liệu đều nên được chia bằng cách cắt sau một số token cố định. Ranh giới ngữ nghĩa và cấu trúc thường quan trọng hơn việc đạt một độ dài chính xác.

Ví dụ với tài liệu Markdown, nên ưu tiên:

1. Giữ heading cùng phần nội dung mà heading mô tả.
2. Tách giữa các mục lớn hoặc nhóm đoạn có chủ đề khác nhau.
3. Giữ danh sách điều kiện và các bước quy trình cùng nhau nếu chúng tạo thành một đơn vị hoàn chỉnh.
4. Không tách một bảng khỏi tiêu đề cột hoặc chú giải đơn vị.
5. Giữ đoạn code cùng phần giải thích, ngôn ngữ và tên file liên quan khi có thể.

Với tài liệu pháp lý hoặc chính sách, cần giữ điều khoản, ngoại lệ, định nghĩa và phạm vi áp dụng trong cùng ngữ cảnh. Với tài liệu API, nên giữ tên endpoint, HTTP method, tham số, kiểu dữ liệu và ví dụ request/response. Với log, có thể chia theo request ID, trace ID hoặc khoảng thời gian thay vì cắt theo số token đơn thuần.

### Các chiến lược chia đoạn thường gặp

| Chiến lược | Cách hoạt động | Ưu điểm | Rủi ro |
|---|---|---|---|
| Fixed-size | Cắt theo số token/ký tự mục tiêu, có thể có overlap | Đơn giản, dễ dự đoán số chunk | Có thể cắt ngang câu, bảng hoặc code block |
| Sentence-based | Gom câu thành nhóm có giới hạn độ dài | Giữ ranh giới câu tự nhiên | Một câu dài hoặc tham chiếu liên đoạn vẫn có thể bị tách |
| Recursive/structure-aware | Ưu tiên heading, đoạn, câu rồi mới cắt nhỏ hơn | Giữ cấu trúc và ý nghĩa tốt hơn | Cần parser hoặc quy tắc phù hợp từng định dạng |
| Semantic | Dùng tín hiệu ngữ nghĩa để phát hiện điểm chuyển chủ đề | Chunk có thể bám sát chủ đề | Tốn công xử lý, kết quả phụ thuộc embedding/heuristic và dữ liệu |
| Parent-child | Lưu chunk nhỏ để tìm kiếm, giữ đoạn cha lớn hơn để cung cấp ngữ cảnh | Truy xuất chi tiết nhưng có thể trả ngữ cảnh rộng | Cần quản lý quan hệ và ID giữa parent/child |

Có thể kết hợp các chiến lược. Ví dụ, parse Markdown theo heading trước, sau đó dùng token-based splitter cho mục quá dài. Với code, nên chia theo class, method hoặc khối logic thay vì cắt tùy ý giữa các dòng.

## 7. Quy trình chunking trong Spring AI

Spring AI cung cấp `Document` làm cấu trúc mang text và metadata, cùng các abstraction transformer/splitter để chuyển tài liệu thành các đơn vị nhỏ hơn. `TokenTextSplitter` là một lựa chọn cho trường hợp muốn chia văn bản theo giới hạn kích thước. Tên class, builder và các tùy chọn cụ thể cần được kiểm tra theo release Spring AI mà dự án sử dụng.

Ví dụ dưới đây minh họa một pipeline đơn giản với `TokenTextSplitter`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class DocumentIngestionService {

    private final VectorStore vectorStore;
    private final TokenTextSplitter textSplitter;

    DocumentIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
        this.textSplitter = TokenTextSplitter.builder()
                .withChunkSize(800)
                .withMinChunkSizeChars(350)
                .withMinChunkLengthToEmbed(5)
                .withMaxNumChunks(10000)
                .withKeepSeparator(true)
                .build();
    }

    void ingest(String text, String sourceId) {
        Document source = new Document(
                text,
                java.util.Map.of("sourceId", sourceId));

        List<Document> chunks = textSplitter.split(source);
        vectorStore.add(chunks);
    }
}
```

Các giá trị trong ví dụ chỉ là điểm khởi đầu. Hãy xác nhận builder API và ý nghĩa đơn vị của từng tham số theo phiên bản Spring AI đang dùng. `withChunkSize` thường biểu thị mục tiêu kích thước chunk theo cách splitter triển khai; không nên tự coi mọi tham số là token nếu tài liệu phiên bản không xác nhận điều đó.

Pipeline thực tế cần bổ sung kiểm tra đầu vào rỗng, giới hạn số chunk, metadata nguồn và xử lý tài liệu quá lớn. Nếu ứng dụng cần ranh giới theo heading hoặc bảng, hãy parse cấu trúc trước rồi mới áp dụng token splitter cho phần quá dài. Không nên để splitter mặc định làm mất thông tin trang, heading hoặc ID tài liệu.

## 8. Metadata phải đi cùng từng chunk

Khi một tài liệu được chia thành nhiều chunk, mỗi chunk cần giữ thông tin để truy ngược về tài liệu gốc và vị trí ban đầu. Nếu metadata chỉ tồn tại ở tài liệu cha nhưng không được sao chép hoặc liên kết đúng cách, kết quả tìm kiếm có thể không biết đến từ nguồn nào.

Các metadata thường hữu ích:

- `sourceId`: ID ổn định của tài liệu gốc.
- `sourceUri`: URI hoặc đường dẫn tới nguồn.
- `chunkIndex`: vị trí chunk trong tài liệu.
- `page`, `section`, `heading` hoặc `startLine`/`endLine`: vị trí trong nguồn.
- `documentVersion` hoặc `contentHash`: phiên bản nội dung.
- `tenantId`, `visibility`, `accessScope`: phạm vi dữ liệu và quyền truy cập.
- `chunkingVersion`: phiên bản thuật toán hoặc cấu hình chia đoạn.

Ví dụ, một kết quả có thể hiển thị “Hướng dẫn PostgreSQL, mục 3.2, trang 14” thay vì chỉ hiển thị một đoạn text không có nguồn. Metadata cũng cho phép lọc theo tenant, loại tài liệu hoặc trạng thái trước khi vector search trả về kết quả.

Với Spring AI, `Document` có metadata map. Hãy kiểm tra splitter đang dùng có giữ metadata của tài liệu nguồn trong các chunk hay không; nếu không, bổ sung metadata sau khi split. Tránh đưa toàn bộ nội dung metadata vào text để embedding, vì các trường vận hành như tenant ID hoặc URI thường nên dùng để lọc và truy nguồn thay vì ảnh hưởng vector ngữ nghĩa.

## 9. Định danh chunk và cập nhật tài liệu

Nếu mỗi lần ingest đều tạo ID ngẫu nhiên mới, việc cập nhật tài liệu có thể để lại chunk cũ trong vector store. Khi người dùng tìm kiếm, cả phiên bản cũ và mới có thể xuất hiện cùng lúc.

Một cách thiết kế là tạo định danh dựa trên tài liệu, phiên bản nội dung và chỉ số chunk, hoặc dùng hash ổn định của nội dung chunk kết hợp với source ID. Khi tài liệu thay đổi:

1. Tính lại content hash hoặc tăng document version.
2. Chạy lại parser và chunker với cấu hình được version hóa.
3. Tạo embedding cho chunk mới.
4. Ghi các chunk mới vào index generation mới hoặc cập nhật theo chiến lược idempotent.
5. Xóa hoặc đánh dấu hết hiệu lực các chunk cũ sau khi xác nhận dữ liệu mới đã sẵn sàng.

Nếu cấu hình chunking thay đổi, cùng một tài liệu có thể tạo ra số lượng và ranh giới chunk khác trước. Cần lưu `chunkingVersion` để có thể tái lập và đối chiếu index. Không nên chỉ xóa theo `chunkIndex` nếu thứ tự chunk có thể thay đổi; cần có document version hoặc generation để xác định chính xác tập chunk cần thay thế.

## 10. Đo ảnh hưởng của chunking tới chất lượng retrieval

Không nên chọn chunk size dựa trên cảm giác hoặc một ví dụ đơn lẻ. Hãy xây dựng một tập truy vấn đại diện và ghi lại những chunk được kỳ vọng là liên quan. Sau đó thử nhiều cấu hình chunking trên cùng dữ liệu.

Các chỉ số có thể dùng:

- **Precision@k:** trong `k` chunk đầu, tỷ lệ chunk liên quan. Giúp phát hiện kết quả bị nhiễu hoặc nhiều chunk trùng nhau.
- **Recall@k:** tỷ lệ chunk liên quan được tìm thấy trong `k` kết quả. Giúp phát hiện việc chia quá nhỏ hoặc quá lớn làm bỏ sót phần cần thiết.
- **MRR:** vị trí trung bình của chunk liên quan đầu tiên.
- **nDCG:** đánh giá thứ hạng khi có nhiều mức độ liên quan.
- **Context completeness:** liệu các chunk được trả về có đủ điều kiện, định nghĩa và phần giải thích để trả lời câu hỏi hay không.
- **Chi phí và hiệu năng:** số chunk trên tài liệu, số embedding request, thời gian ingest, dung lượng vector và latency truy vấn.

Một thử nghiệm đơn giản có thể so sánh ba cấu hình:

| Cấu hình | Chunk size mục tiêu | Overlap | Câu hỏi đánh giá |
|---|---:|---:|---|
| A | 300 token | 30 token | Có tìm được đoạn chi tiết và giữ đủ ngữ cảnh không? |
| B | 600 token | 60 token | Có cân bằng giữa độ tập trung và tính đầy đủ không? |
| C | 900 token | 90 token | Có giảm phân mảnh mà không làm giảm độ chính xác không? |

Các con số này là ví dụ để thiết kế thí nghiệm, không phải cấu hình mặc định cho mọi model. Cần dùng tokenizer và cách đếm nhất quán khi so sánh. Nếu dùng cùng một model embedding, cùng tập tài liệu và cùng tập truy vấn, kết quả sẽ giúp cô lập ảnh hưởng của chunking tốt hơn.

## 11. Chunking ảnh hưởng tới chi phí như thế nào?

Khi chia một tài liệu thành nhiều chunk, mỗi chunk thường cần được embedding và lưu thành một vector. Chunk càng nhỏ thì số vector càng tăng. Điều đó có thể làm tăng:

- Số lần gọi embedding hoặc số phần tử trong batch.
- Thời gian ingest và tổng thời gian tạo index.
- Dung lượng vector, metadata và index trong database.
- Chi phí API nếu provider tính phí theo token hoặc request.
- Chi phí vận hành khi cập nhật, xóa và tái lập chỉ mục.

Chunk quá lớn có thể làm giảm chất lượng retrieval và tăng lượng token phải đưa vào prompt khi RAG trả về các đoạn dài. Vì vậy, cần cân bằng chi phí embedding với chất lượng truy xuất và chi phí context ở bước sinh câu trả lời.

Một số biện pháp kiểm soát:

- Chỉ tạo embedding lại cho chunk có nội dung hoặc cấu hình thực sự thay đổi.
- Dùng content hash để phát hiện tài liệu không đổi.
- Batch các chunk khi provider hỗ trợ và kiểm soát kích thước batch.
- Loại bỏ chunk rỗng, chỉ chứa ký tự thừa hoặc quá ngắn để mang ý nghĩa.
- Giới hạn số chunk trên một tài liệu và phát hiện tài liệu bất thường.
- Theo dõi số chunk trung bình, phân vị độ dài, tỷ lệ chunk lỗi và số vector trùng.

## 12. Những lỗi thường gặp khi chia đoạn

- **Chọn chunk size chỉ theo số ký tự:** tokenizer của model có thể đếm khác, dẫn đến vượt giới hạn đầu vào.
- **Cắt ngang heading hoặc bảng:** chunk mất tiêu đề, tên cột, đơn vị hoặc ngữ cảnh của dữ liệu.
- **Overlap quá lớn:** tạo nhiều vector gần giống nhau và làm top-k bị chiếm bởi nội dung trùng lặp.
- **Chunk quá nhỏ:** mất điều kiện, chủ thể hoặc mối liên hệ giữa các câu.
- **Chunk quá lớn:** vector đại diện cho nhiều chủ đề và kết quả truy xuất thiếu tập trung.
- **Không giữ metadata:** không thể dẫn người dùng về đúng tài liệu, trang hoặc mục.
- **Không version hóa chunker:** khó giải thích vì sao cùng tài liệu lại tạo ra tập vector khác nhau sau lần ingest mới.
- **Không xóa chunk cũ:** kết quả tìm kiếm chứa đồng thời nội dung đã sửa và nội dung hiện hành.
- **Không đánh giá theo truy vấn thực:** tối ưu dựa trên kích thước mà không đo Precision@k, Recall@k hoặc tính đầy đủ ngữ cảnh.

## 13. Quy trình triển khai đề xuất

1. Xác định đơn vị nội dung mà người dùng cần tìm: đoạn giải thích, mục tài liệu, bước quy trình, bản ghi hay khối code.
2. Chọn parser phù hợp để giữ cấu trúc và vị trí nguồn.
3. Chọn chiến lược chunking theo định dạng: structure-aware, sentence-based, token-based hoặc kết hợp.
4. Chọn kích thước dựa trên giới hạn embedding model và nhu cầu của mô hình sinh câu trả lời.
5. Thêm overlap vừa đủ nếu nội dung có phụ thuộc qua ranh giới chunk.
6. Giữ metadata nguồn, vị trí, tenant, phiên bản và cấu hình chunker cho từng chunk.
7. Đưa các chunk vào `VectorStore` bằng cùng `EmbeddingModel` sẽ được dùng cho truy vấn.
8. Đánh giá retrieval trên tập truy vấn đại diện, đồng thời theo dõi chi phí, số vector và độ trễ.
9. Khi thay đổi chunking, version hóa index, tạo lại vector có kiểm soát và dọn các chunk cũ.

Chia đoạn trước khi tạo embedding giúp mỗi vector đại diện cho một phần nội dung đủ tập trung để tìm kiếm và đủ ngữ cảnh để sử dụng. Trong Spring AI, có thể bắt đầu với `TokenTextSplitter`, sau đó điều chỉnh ranh giới theo cấu trúc tài liệu, kích thước, overlap và metadata. Cấu hình tốt cần được xác nhận bằng chất lượng retrieval và chi phí trên chính dữ liệu của ứng dụng.

# Vì sao cần chia đoạn cho embedding và cửa sổ ngữ cảnh

Trong ứng dụng **SPRING_AI_RAG**, tài liệu nguồn thường dài hơn nhiều so với lượng văn bản mà một lần embedding hoặc một prompt có thể xử lý hiệu quả. Nếu biến cả tài liệu thành một vector duy nhất, vector đó phải đại diện cho nhiều chủ đề và các chi tiết quan trọng có thể bị hòa lẫn. Nếu đưa nguyên tài liệu vào prompt, ứng dụng dễ vượt giới hạn context, tăng chi phí và làm mô hình khó tập trung vào bằng chứng cần thiết.

Chia đoạn (chunking) giải quyết hai vấn đề liên quan nhưng khác nhau. Ở bước embedding, chunk tạo ra đơn vị ngữ nghĩa đủ nhỏ để vector biểu diễn một ý hoặc một chủ đề cụ thể. Ở bước truy xuất và sinh câu trả lời, chunk tạo ra đơn vị bằng chứng có thể chọn lọc, xếp hạng và đưa vào cửa sổ ngữ cảnh của mô hình. Thiết kế chunk tốt giúp tìm đúng thông tin và giữ đủ ngữ cảnh để hiểu thông tin đó.

## 1. Chunking nằm ở đâu trong pipeline RAG?

Pipeline nạp tài liệu thường đọc nguồn, chuẩn hóa nội dung, chia thành chunk, gắn metadata, tạo embedding rồi lưu nội dung cùng vector vào vector store. Khi người dùng đặt câu hỏi, hệ thống tạo embedding cho truy vấn, tìm các chunk gần nhất, hậu xử lý kết quả và chỉ đưa phần bằng chứng phù hợp vào prompt.

```mermaid
flowchart TD
    A[Tài liệu nguồn dài] --> B[Đọc và chuẩn hóa]
    B --> C[Chia theo cấu trúc và giới hạn token]
    C --> D[Chunk + metadata nguồn]
    D --> E[Tạo embedding từng chunk]
    E --> F[Vector store]
    Q[Câu hỏi] --> QE[Embedding truy vấn]
    QE --> R[Truy xuất ứng viên]
    F --> R
    R --> P[Lọc trùng và xếp hạng]
    P --> K[Chọn chunk trong ngân sách context]
    K --> L[Prompt và mô hình ngôn ngữ]
    L --> O[Câu trả lời có bằng chứng]
```

Chunking cần diễn ra trước khi tạo embedding cho các đoạn. Nếu thay đổi quy tắc chia đoạn sau khi đã lập chỉ mục, các vector cũ không còn tương ứng với đơn vị nội dung mới; cần tạo lại embedding và cập nhật index cho tập tài liệu bị ảnh hưởng.

## 2. Vì sao không embedding cả tài liệu thành một vector?

Embedding model biến một đoạn văn bản thành vector số để so sánh mức độ gần về ngữ nghĩa. Mỗi model có giới hạn đầu vào riêng tính theo token. Tài liệu dài có thể vượt giới hạn này, bị từ chối hoặc bị cắt bớt. Ngay cả khi tài liệu nằm trong giới hạn, một vector duy nhất vẫn phải tóm lược nhiều chủ đề thành một biểu diễn.

Ví dụ, một tài liệu hướng dẫn vận hành có các phần về xác thực, cấu hình mạng, xử lý lỗi và sao lưu. Người dùng hỏi về `Retry-After` khi API trả HTTP 429. Nếu chỉ có một vector cho toàn tài liệu, embedding của tài liệu phản ánh đồng thời nhiều chủ đề. Vector có thể không đủ phân biệt phần xử lý giới hạn tốc độ với các phần còn lại. Truy xuất theo một vector chung cũng chỉ trả về cả tài liệu hoặc một đơn vị lớn, khiến ứng dụng phải lấy nhiều nội dung không liên quan.

Chia tài liệu thành các chunk có chủ đề rõ ràng cho phép hệ thống lập chỉ mục riêng phần “xử lý HTTP 429”, phần xác thực và phần sao lưu. Truy vấn về `Retry-After` có thể tìm đúng chunk liên quan mà không cần đưa toàn bộ hướng dẫn vào prompt.

Embedding cả tài liệu vẫn có thể hữu ích như một tầng chỉ mục thô để tìm tài liệu ứng viên, hoặc khi tài liệu vốn rất ngắn và chỉ có một chủ đề. Với RAG cần dẫn nguồn đến đoạn cụ thể, vector ở cấp chunk thường phù hợp hơn.

## 3. Vì sao cần chunk cho cửa sổ ngữ cảnh?

Cửa sổ ngữ cảnh (context window) là lượng token mô hình có thể tiếp nhận trong một lượt xử lý. Giới hạn này phải chứa toàn bộ prompt đầu vào, gồm chỉ dẫn hệ thống, lịch sử hội thoại, câu hỏi, tài liệu truy xuất, định dạng đầu ra và đôi khi cả phần dành cho công cụ. Phần sinh câu trả lời cũng cần ngân sách token riêng theo giới hạn của model và API.

Nếu đưa nguyên tài liệu dài vào prompt, ứng dụng có thể:

- Vượt giới hạn context và nhận lỗi từ model provider.
- Bị cắt bớt nội dung, khiến bằng chứng quan trọng ở cuối tài liệu biến mất.
- Tăng số token đầu vào, độ trễ và chi phí cho mỗi request.
- Đưa quá nhiều đoạn không liên quan vào prompt, làm mô hình khó tập trung hoặc kết hợp nhầm các quy định khác nhau.
- Làm tăng rủi ro nội dung không đáng tin cậy trong tài liệu ảnh hưởng đến chỉ dẫn của mô hình.

Chunking cho phép truy xuất đúng một tập nhỏ các đoạn có khả năng trả lời câu hỏi. Hệ thống có thể xếp hạng, loại trùng, giới hạn độ dài và sắp xếp chúng trước khi tạo prompt.

Ví dụ về ngân sách context minh họa:

| Thành phần | Ngân sách token giả định |
| --- | ---: |
| System prompt và quy tắc đầu ra | 700 |
| Câu hỏi và lịch sử hội thoại | 500 |
| Phần trả lời dự kiến | 1.200 |
| Ngân sách cho nội dung truy xuất | 3.600 |
| **Tổng** | **6.000** |

Nếu mỗi chunk có khoảng 600 token, bốn chunk chiếm khoảng 2.400 token; sáu chunk chiếm khoảng 3.600 token. Khi đó, hệ thống phải tính thêm metadata, ký hiệu phân tách và token thực tế sau khi dựng prompt. Con số trên chỉ là ví dụ để lập ngân sách; context window, cách tokenizer đếm token và giới hạn output khác nhau theo model.

Vì vậy, không thể chỉ đặt `topK = 10` rồi giả định prompt luôn vừa. Cần kiểm soát đồng thời kích thước chunk, số chunk, phần token dành cho lịch sử và phần token dành cho câu trả lời.

## 4. Kích thước chunk ảnh hưởng đến chất lượng ra sao?

Kích thước chunk thường được tính theo token, không nên mặc định dùng số ký tự làm đại diện chính xác. Một chuỗi tiếng Việt, tiếng Anh, mã nguồn hoặc bảng có thể được tokenizer chia thành số token rất khác nhau dù có cùng số ký tự. Khi chọn kích thước, cần xét cả giới hạn embedding model và giới hạn context của chat model.

| Kích thước tương đối | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Nhỏ (khoảng 100–300 token) | Nội dung tập trung, truy xuất chính xác đến chi tiết nhỏ | Thiếu định nghĩa hoặc điều kiện đi kèm; tạo nhiều vector; tăng khả năng kết quả bị rời rạc |
| Trung bình (khoảng 300–800 token) | Thường cân bằng giữa chủ đề và ngữ cảnh | Vẫn có thể cắt ngang bảng, đoạn giải thích hoặc một bước quy trình |
| Lớn (khoảng 800–1.500 token trở lên) | Giữ được nhiều lập luận và ngữ cảnh xung quanh | Vector đại diện nhiều ý; truy xuất kém chính xác hơn; tốn token khi đưa vào prompt |

Đây là khoảng thử nghiệm ban đầu, không phải chuẩn bắt buộc. Một tài liệu FAQ có câu trả lời ngắn có thể dùng chunk nhỏ. Một quy trình nghiệp vụ có nhiều điều kiện và ngoại lệ có thể cần chunk lớn hơn để giữ nguyên ý nghĩa. Mã nguồn thường cần được chia theo class, method hoặc khối logic thay vì cắt tùy ý theo số token.

### Chunk quá nhỏ

Giả sử tài liệu viết: “Khi máy chủ trả HTTP 429, client phải chờ theo `Retry-After`; nếu header không có, client dùng exponential backoff với jitter và giới hạn số lần thử lại.” Nếu tách thành các chunk chỉ chứa một câu ngắn hoặc một cụm từ, truy xuất có thể trả về đoạn “dùng exponential backoff” nhưng bỏ mất điều kiện “khi header không có”. Mô hình có thể diễn giải sai thứ tự ưu tiên.

Chunk nhỏ còn làm tăng số vector phải lưu và số ứng viên cần xếp hạng. Nếu câu trả lời cần ghép nhiều đoạn liền nhau, ứng dụng phải tái hợp chúng trước khi đưa vào prompt.

### Chunk quá lớn

Nếu ghép cả chương hướng dẫn gồm xác thực, giới hạn tốc độ và xử lý sự cố thành một chunk, câu hỏi về một header cụ thể có thể truy xuất đoạn lớn chứa nhiều nội dung không liên quan. Khi đưa nhiều chunk lớn vào prompt, context nhanh chóng bị chiếm hết và phần bằng chứng quan trọng có thể bị chìm trong văn bản thừa.

### Cách chọn kích thước ban đầu

Có thể bắt đầu với khoảng 500–800 token cho tài liệu hướng dẫn dạng văn xuôi, sau đó thử các mức nhỏ hơn và lớn hơn trên một tập câu hỏi đại diện. Đặt kích thước nhỏ hơn giới hạn input của embedding model để còn khoảng dự phòng cho tokenizer, tiêu đề và metadata được ghép vào nội dung. Đo kết quả retrieval và answer trước khi quyết định.

## 5. Overlap giúp giữ ngữ cảnh ở ranh giới

Khi chia văn bản liên tục, một ý có thể bắt đầu ở cuối chunk trước và kết thúc ở đầu chunk sau. Overlap (phần chồng lấn) sao chép một đoạn ngắn từ cuối chunk trước sang đầu chunk tiếp theo để giữ các câu liên quan gần nhau.

Ví dụ, chunk 1 chứa token từ 1 đến 600; chunk 2 bắt đầu từ token 520 và kết thúc ở 1.120. Hai chunk chồng lấn 80 token. Nếu câu định nghĩa nằm ở cuối chunk 1 và điều kiện áp dụng nằm đầu chunk 2, overlap giúp cả hai chunk có cơ hội mang đủ ngữ cảnh hơn.

```text
Văn bản gốc:
[-------------------- chunk 1 --------------------]
                                      [-------------------- chunk 2 --------------------]
                                      <--- overlap --->

Ví dụ token:
Chunk 1: 1 -------------------------------------- 600
Chunk 2:                                      520 ------------------------------- 1120
                                             80 token dùng chung
```

Overlap quá nhỏ có thể không giữ được ranh giới ý nghĩa. Overlap quá lớn làm các chunk gần như lặp lại nhau, tăng dung lượng vector, chi phí embedding và số kết quả trùng lặp khi truy xuất. Một mức khởi đầu thường thử là 10–15% kích thước chunk, nhưng nên điều chỉnh theo cấu trúc tài liệu.

Không phải tài liệu nào cũng cần overlap. Khi chia theo heading, mục, class hoặc record có ranh giới rõ, có thể không cần overlap hoặc chỉ cần ghép một phần ngữ cảnh như tiêu đề cha. Tránh tạo overlap xuyên qua hai mục có ý nghĩa khác nhau nếu việc đó làm chunk chứa đồng thời hai quy định không liên quan.

## 6. Chia theo cấu trúc trước, giới hạn token sau

Chia theo một số token cố định rất dễ triển khai, nhưng có thể cắt ngang tiêu đề, câu, bảng hoặc code block. Một chiến lược thực tế là giữ cấu trúc tài liệu trước, sau đó áp dụng giới hạn token trong từng đơn vị cấu trúc.

Ví dụ với Markdown:

1. Tách theo tiêu đề cấp chương và mục (`#`, `##`, `###`).
2. Giữ đường dẫn tiêu đề, ví dụ `Vận hành > Xử lý lỗi > HTTP 429`, làm metadata hoặc phần đầu nội dung.
3. Trong mỗi mục, tách theo đoạn văn hoặc câu.
4. Nếu một đoạn vẫn quá dài, chia tiếp theo câu hoặc giới hạn token.
5. Nếu một mục quá ngắn, có thể ghép với mục liền kề cùng chủ đề, giữ lại tiêu đề và vị trí.

| Chiến lược | Cách hoạt động | Phù hợp với |
| --- | --- | --- |
| Fixed-size token | Cắt theo số token và overlap cố định | Văn bản thuần, dữ liệu có cấu trúc yếu |
| Recursive character/text | Thử chia theo dấu phân cách lớn trước, rồi mới chia nhỏ hơn | Markdown, HTML đã chuyển văn bản, tài liệu có đoạn rõ |
| Structure-aware | Dùng heading, trang, section, bảng, class hoặc method làm ranh giới | Tài liệu kỹ thuật, quy trình, code, hợp đồng |
| Semantic chunking | Chọn ranh giới dựa trên thay đổi chủ đề hoặc độ tương đồng giữa câu | Tài liệu dài có chủ đề chuyển tiếp tự nhiên |
| Parent-child | Index chunk con nhỏ, giữ chunk cha lớn để lấy thêm ngữ cảnh sau truy xuất | Kho tài liệu cần tìm chi tiết nhưng trả lời với ngữ cảnh rộng |

### Xử lý theo loại nội dung

- **Văn xuôi**: giữ nguyên câu và đoạn văn; tránh cắt giữa câu hoặc giữa một định nghĩa với điều kiện áp dụng.
- **Bảng**: giữ tiêu đề bảng, tên cột và các dòng liên quan trong cùng chunk. Nếu phải chia bảng dài, lặp lại header ở mỗi phần và giữ số thứ tự dòng.
- **Danh sách/quy trình**: không tách bước khỏi điều kiện, ngoại lệ hoặc ghi chú cảnh báo gắn với bước đó.
- **Code**: ưu tiên class, method hoặc khối logic; giữ package, class name, method signature và chú thích cần thiết.
- **PDF**: giữ page number, heading và thông tin vị trí để có thể dẫn nguồn. Tránh gộp nội dung ở hai cột hoặc hai trang theo thứ tự đọc sai.
- **HTML**: loại bỏ navigation và nội dung lặp trước khi chia; giữ tiêu đề, section và liên kết nguồn cần thiết.

## 7. Giữ metadata và khả năng truy nguyên sau khi chia

Sau khi chia, mỗi chunk phải có thể truy ngược về tài liệu nguồn và vị trí cụ thể. Các metadata hữu ích gồm:

| Field | Mục đích |
| --- | --- |
| `source_document_id` | Định danh tài liệu gốc |
| `chunk_index`, `chunk_count` | Vị trí chunk và tổng số chunk trong phiên bản |
| `heading_path` | Đường dẫn tiêu đề của mục chứa chunk |
| `page_start`, `page_end` | Vị trí trang trong PDF hoặc tài liệu phân trang |
| `document_version` | Phiên bản nguồn |
| `language` | Ngôn ngữ của chunk |
| `source_checksum` | Phát hiện nội dung nguồn đã thay đổi |

Metadata kiểm soát truy cập như `tenant_id`, nhóm quyền, trạng thái và thời điểm hiệu lực cũng phải được truyền đến từng chunk nếu chúng được dùng để lọc truy xuất. Các field này phải được tạo từ nguồn tin cậy phía máy chủ hoặc catalog tài liệu. Không lấy tenant hay trạng thái phát hành từ nội dung file người dùng tải lên.

ID chunk cần ổn định và duy nhất trong phạm vi index. Một quy ước có thể là `tenant:document:version:chunk-index`. Nếu quy tắc chunking thay đổi, checksum nội dung chunk hoặc revision của pipeline có thể được đưa vào ID để tránh ghi đè nhầm dữ liệu đã lập chỉ mục bằng cấu trúc khác.

## 8. Ví dụ chia tài liệu bằng Spring AI TokenTextSplitter

Spring AI cung cấp `TokenTextSplitter` để chia nội dung theo token. Ví dụ sau minh họa cách dùng splitter trước khi thêm chunk vào vector store. Các tham số là giá trị khởi đầu cho thí nghiệm, không phải cấu hình tối ưu cho mọi embedding model.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeIngestionService {

    private final TokenTextSplitter splitter;
    private final VectorStore vectorStore;

    public KnowledgeIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
        this.splitter = TokenTextSplitter.builder()
                .withChunkSize(700)
                .withChunkOverlap(70)
                .withMinChunkSizeChars(300)
                .withMinChunkLengthToEmbed(5)
                .withMaxNumChunks(10_000)
                .withKeepSeparator(true)
                .build();
    }

    public List<Document> splitAndIndex(Document sourceDocument) {
        List<Document> chunks = this.splitter.apply(List.of(sourceDocument));

        // Mỗi chunk cần giữ metadata nguồn và có ID riêng.
        this.vectorStore.add(chunks);
        return chunks;
    }
}
```

`TokenTextSplitter` là lựa chọn khởi đầu cho văn bản thông thường. Trong Spring AI 2.1.x, `withChunkOverlap(70)` cấu hình 70 token chồng lấn; phần chồng lấn được tính trong giới hạn `chunkSize`, và giá trị overlap phải nhỏ hơn kích thước chunk. Tokenizer mặc định của splitter là `CL100K_BASE`; nếu model dùng encoding khác, hãy chọn `withEncodingType(...)` phù hợp và kiểm tra giới hạn token thật của provider. Bộ đếm của splitter là công cụ chia đoạn, không thay thế việc xác minh giới hạn input của embedding model.

Với tài liệu Markdown, PDF hoặc code, nên kết hợp bước chia theo cấu trúc trước hoặc dùng transformer phù hợp để giữ ranh giới ngữ nghĩa. Kiểm tra tài liệu của đúng phiên bản Spring AI đang dùng để xác nhận builder options và hành vi giữ metadata/ID của splitter. [Spring AI ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)

Trong ứng dụng thực tế, hãy bảo đảm các chunk có ID riêng. Nếu splitter tạo ID mới hoặc không gắn metadata vị trí theo yêu cầu nghiệp vụ, ứng dụng cần bổ sung `source_document_id`, `chunk_index`, `chunk_count`, heading/page và phiên bản trước khi gọi `VectorStore.add(...)`. Cũng cần kiểm tra splitter đã loại bỏ đoạn quá ngắn hoặc đoạn rỗng theo cấu hình như thế nào.

## 9. Chunking và ngân sách embedding

Chunking tác động đến chi phí và hiệu năng của bước embedding:

- Chunk càng nhỏ thì số lượng vector thường càng lớn, làm tăng số bản ghi, dung lượng index và công việc quản trị.
- Chunk càng lớn thì mỗi request embedding tiêu thụ nhiều token hơn và có thể chạm giới hạn input của model.
- Overlap làm lặp lại token giữa các chunk, vì vậy tổng số token phải embedding thường lớn hơn số token trong văn bản nguồn.
- Batch embedding có thể giảm overhead mạng, nhưng mỗi batch vẫn phải tuân thủ giới hạn số item và token của provider.
- Khi tài liệu thay đổi, chỉ nên tạo lại embedding cho phần nội dung bị ảnh hưởng nếu pipeline có thể xác định chính xác revision và chunk cần thay thế.

Ví dụ, một tài liệu có 12.000 token. Nếu chia chunk 600 token với overlap 60 token, số chunk sẽ lớn hơn 20 vì mỗi chunk mới chỉ thêm khoảng 540 token nội dung mới. Nếu giảm chunk còn 300 token với overlap 30, số vector tăng đáng kể. Lợi ích có thể là truy xuất chi tiết hơn, nhưng index lớn hơn và cần nhiều công sức loại trùng khi truy vấn. Hãy đo bằng dữ liệu thực tế trước khi chọn.

## 10. Đánh giá cấu hình chunking

Không nên đánh giá chunking chỉ bằng cảm giác đọc vài đoạn. Hãy tạo tập câu hỏi có tài liệu nguồn, chunk hoặc vùng nội dung được xem là bằng chứng đúng. Thử nhiều tổ hợp kích thước và overlap, sau đó chạy cùng một tập truy vấn.

| Tầng đánh giá | Chỉ số/câu hỏi | Điều cần quan sát |
| --- | --- | --- |
| Chunk integrity | Chunk có giữ câu, bảng, tiêu đề và điều kiện liên quan không? | Tỷ lệ chunk cắt câu, mất header bảng, thiếu heading hoặc mất metadata vị trí |
| Embedding/retrieval | Bằng chứng đúng có xuất hiện trong top K không? | Recall@K, Precision@K, MRR, nDCG |
| Context construction | Các chunk được chọn có đủ ý và ít trùng lặp không? | Context precision, context recall, token count, tỷ lệ overlap lặp lại |
| Answer quality | Câu trả lời có dựa trên bằng chứng đầy đủ không? | Faithfulness, groundedness, citation correctness và đánh giá thủ công |
| Operations | Cấu hình có phù hợp vận hành không? | Số vector, dung lượng index, thời gian ingest, latency retrieval và chi phí embedding |

Một thử nghiệm có thể so sánh:

| Cấu hình | Chunk size | Overlap | Mục tiêu |
| --- | ---: | ---: | --- |
| A | 300 token | 30 token | Kiểm tra truy xuất chi tiết |
| B | 600 token | 60 token | Mốc cân bằng ban đầu |
| C | 900 token | 90 token | Kiểm tra khả năng giữ ngữ cảnh rộng |

Giữ cố định embedding model, vector store, query set, top K và reranker trong lượt so sánh đầu tiên để nhận biết tác động của chunking. Sau đó có thể tối ưu đồng thời kích thước chunk và top K theo ngân sách context. Không thay nhiều yếu tố trong một lần thử nếu mục tiêu là xác định nguyên nhân cải thiện hoặc suy giảm.

## 11. Lỗi chunking thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Tìm thấy đúng tài liệu nhưng không đúng đoạn | Chunk quá lớn hoặc chỉ có vector cấp tài liệu | Chia nhỏ theo heading/đoạn và đánh giá Recall@K |
| Truy xuất được câu nhưng thiếu điều kiện | Chunk quá nhỏ hoặc ranh giới cắt giữa các câu liên quan | Tăng kích thước, thêm overlap có chọn lọc hoặc dùng parent-child retrieval |
| Prompt chứa nhiều đoạn gần như giống nhau | Overlap quá lớn hoặc không loại chunk trùng | Giảm overlap, loại trùng theo ID/checksum và gộp đoạn liền kề |
| Bảng trả lời sai cột hoặc sai giá trị | Bảng bị cắt mất header hoặc tách dòng khỏi tiêu đề | Chia theo hàng có lặp header, giữ caption và metadata vị trí |
| Mã nguồn truy xuất thiếu phần khai báo | Cắt code theo số token thuần | Chia theo class/method và giữ tên class, signature, import cần thiết |
| Một số chunk không được embedding | Chunk rỗng, quá ngắn hoặc vượt giới hạn input | Kiểm tra chuẩn hóa, min chunk size và giới hạn model |
| Chi phí embedding tăng bất thường | Chunk nhỏ, overlap lớn hoặc nạp trùng revision | Đo số token thực tế, khử trùng lặp và lập chỉ mục idempotent |
| Đổi splitter làm kết quả retrieval giảm | Index chứa vector được tạo từ cấu trúc chunk cũ và mới lẫn nhau | Tạo revision/index mới, re-embed nhất quán và chuyển truy vấn có kiểm soát |

## 12. Quy trình thiết kế chunking cho ứng dụng RAG

1. Đo độ dài tài liệu và xác định giới hạn token của embedding model.
2. Phân loại nội dung: văn xuôi, Markdown, PDF, bảng, code hay dữ liệu dạng record.
3. Chọn ranh giới cấu trúc phù hợp trước khi áp dụng giới hạn token.
4. Chọn kích thước chunk ban đầu và overlap nhỏ để thử nghiệm.
5. Giữ metadata nguồn, phiên bản, ngôn ngữ, quyền truy cập và vị trí trên từng chunk.
6. Kiểm tra chunk rỗng, chunk quá ngắn, chunk quá dài, nội dung trùng và ranh giới bị cắt.
7. Tạo embedding và lập chỉ mục với ID chunk ổn định.
8. Đánh giá retrieval, context và answer bằng cùng một tập câu hỏi chuẩn.
9. Điều chỉnh chunk size, overlap, top K và cách gộp ngữ cảnh dựa trên số liệu.
10. Khi thay quy tắc chunking, tạo lại index nhất quán và theo dõi chất lượng sau khi phát hành.

Chunking không chỉ là thao tác cắt văn bản thành những phần có độ dài bằng nhau. Đó là quyết định về đơn vị ngữ nghĩa mà embedding sẽ đại diện và đơn vị bằng chứng mà mô hình sẽ đọc. Khi chunk giữ được ý nghĩa, cấu trúc và nguồn gốc, hệ thống RAG có thể truy xuất chính xác hơn, dùng context hiệu quả hơn và tạo câu trả lời có thể kiểm chứng.

## Tài liệu tham khảo

- [Spring AI Reference — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): document readers, transformers và text splitters trong pipeline nạp dữ liệu.
- [Spring AI API — TokenTextSplitter](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/transformer/splitter/TokenTextSplitter.html): cấu hình và API chia văn bản theo token.
- [Spring AI Reference — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): ghi `Document`, embedding và truy xuất qua `VectorStore`.

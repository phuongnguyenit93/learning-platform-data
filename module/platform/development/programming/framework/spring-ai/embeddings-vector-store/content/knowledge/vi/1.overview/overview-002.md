# Kho vector (vector store) là gì và khác cơ sở dữ liệu thông thường ở đâu

Khi xây dựng chức năng hỏi đáp trên tài liệu nội bộ, người dùng có thể hỏi “Tôi cần làm gì để xin nghỉ phép?” trong khi tài liệu lưu cụm từ “quy trình đăng ký ngày nghỉ”. Tìm kiếm theo từ khóa có thể bỏ lỡ kết quả vì câu hỏi và tài liệu dùng cách diễn đạt khác nhau. Kho vector giải quyết tình huống này bằng cách biểu diễn nội dung thành các vector embedding và tìm những nội dung gần nhau về mặt ngữ nghĩa.

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, kho vector là thành phần lưu trữ và truy xuất các biểu diễn vector cùng dữ liệu liên quan. Spring AI cung cấp `EmbeddingModel` để tạo embedding và `VectorStore` để làm việc với kho lưu trữ. Những thành phần này thường được dùng trong quy trình retrieval-augmented generation (RAG), nhưng bản thân kho vector chỉ đảm nhiệm lưu trữ và truy xuất; nó không tự hiểu câu hỏi như một mô hình ngôn ngữ và cũng không tự xác minh câu trả lời.

## 1. Kho vector là gì?

Embedding là một dãy số thực được mô hình embedding tạo ra từ văn bản, hình ảnh hoặc loại dữ liệu được mô hình hỗ trợ. Dãy số này mã hóa những đặc trưng mà mô hình học được, nhờ đó các nội dung có ý nghĩa gần nhau thường có vector nằm gần nhau trong không gian nhiều chiều.

Ví dụ, hai câu “Cách đặt lại mật khẩu tài khoản” và “Tôi quên mật khẩu, làm sao đăng nhập lại?” có thể có cách viết rất khác nhau nhưng vẫn có embedding tương đối gần nhau. Đây là cơ sở để tìm kiếm ngữ nghĩa thay vì chỉ so khớp chuỗi ký tự.

Một bản ghi trong kho vector thường gắn với một số thành phần:

- **ID:** định danh để cập nhật, xóa hoặc tham chiếu bản ghi.
- **Vector:** embedding được tạo từ nội dung bằng một mô hình cụ thể.
- **Nội dung hoặc tham chiếu nội dung:** văn bản gốc, đoạn tài liệu hoặc vị trí để lấy lại nội dung. Cách lưu phụ thuộc vào hệ thống được chọn.
- **Metadata:** thông tin mô tả như tên tài liệu, nguồn, loại nội dung, phòng ban, thời điểm cập nhật hoặc quyền truy cập.

Khi tìm kiếm, ứng dụng chuyển câu hỏi thành embedding bằng mô hình tương thích, sau đó yêu cầu kho vector tìm các vector gần với vector truy vấn. Kết quả thường được sắp xếp theo độ tương đồng hoặc khoảng cách và giới hạn ở một số lượng phần tử, thường gọi là `top-k`.

Các phép đo phổ biến gồm cosine similarity, inner product và Euclidean distance. Mỗi phép đo có cách diễn giải điểm số khác nhau; không nên mặc định điểm số của mọi hệ thống đều cùng thang đo hoặc đều có ý nghĩa “càng cao càng tốt”. Cần xem cấu hình và quy ước của backend đang dùng.

Để đáp ứng lượng dữ liệu lớn, nhiều hệ thống sử dụng chỉ mục tìm kiếm láng giềng gần đúng (approximate nearest neighbor – ANN), chẳng hạn HNSW hoặc IVF. Chỉ mục giúp tăng tốc truy vấn bằng cách giảm số vector phải so sánh, đổi lại kết quả có thể không hoàn toàn giống phép tìm kiếm chính xác trên toàn bộ tập dữ liệu. Việc chọn chỉ mục là một đánh đổi giữa độ trễ, bộ nhớ, chi phí xây dựng chỉ mục và chất lượng truy xuất.

## 2. Khác biệt với cơ sở dữ liệu thông thường

Cơ sở dữ liệu quan hệ thường tổ chức dữ liệu thành bảng, hàng và cột. Ứng dụng truy vấn bằng điều kiện xác định như mã khách hàng, trạng thái đơn hàng hoặc khoảng ngày. Kho vector tập trung vào việc tìm các nội dung có biểu diễn ngữ nghĩa gần với truy vấn. Hai cách tiếp cận giải quyết những dạng câu hỏi khác nhau.

| Khía cạnh | Cơ sở dữ liệu quan hệ truyền thống | Kho vector |
|---|---|---|
| Mục tiêu chính | Lưu và quản lý dữ liệu có cấu trúc, duy trì tính nhất quán và hỗ trợ truy vấn theo điều kiện | Lưu embedding và truy xuất nội dung theo độ gần trong không gian vector |
| Dữ liệu thường gặp | Bảng người dùng, đơn hàng, hóa đơn, trạng thái và quan hệ giữa các thực thể | Embedding của đoạn văn, tài liệu, mô tả sản phẩm, hình ảnh hoặc nội dung khác |
| Cách truy vấn | Điều kiện chính xác, phép so sánh, lọc, join và tổng hợp | Vector truy vấn, phép đo khoảng cách/độ tương đồng, xếp hạng và `top-k` |
| Kiểu kết quả | Các hàng thỏa điều kiện | Các mục gần truy vấn nhất theo cấu hình tìm kiếm |
| Chỉ mục điển hình | B-tree, hash và các chỉ mục phục vụ truy vấn theo cột | HNSW, IVF hoặc các chỉ mục vector khác tùy backend |
| Thế mạnh | Giao dịch, ràng buộc dữ liệu, quan hệ và truy vấn nghiệp vụ chính xác | Tìm kiếm ngữ nghĩa trên dữ liệu khó mô tả bằng điều kiện chính xác |

Ví dụ, truy vấn SQL có thể tìm chính xác tất cả đơn hàng của khách hàng `KH-1024` đang ở trạng thái `PENDING`. Kho vector phù hợp hơn khi cần tìm các đoạn hướng dẫn liên quan đến câu hỏi “Làm thế nào để hủy một đơn hàng đã đặt?”. Câu hỏi thứ hai không nhất thiết chứa đúng từ ngữ trong tài liệu, nên xếp hạng theo embedding có thể tìm được nội dung phù hợp hơn tìm kiếm chuỗi đơn thuần.

Khác biệt này không có nghĩa kho vector thay thế cơ sở dữ liệu quan hệ. Ứng dụng thường cần cả hai: cơ sở dữ liệu nghiệp vụ giữ dữ liệu chuẩn và xử lý giao dịch; kho vector tìm những đoạn nội dung có liên quan để cung cấp ngữ cảnh cho bước xử lý tiếp theo. Một số hệ quản trị quan hệ có thể mở rộng bằng khả năng lưu và tìm kiếm vector, giúp kết hợp hai kiểu truy vấn trong cùng một nền tảng.

## 3. Kho vector trong Spring AI

Spring AI tách việc tạo embedding khỏi cách lưu trữ để ứng dụng có thể làm việc với nhiều nhà cung cấp khác nhau. Ba khái niệm cần phân biệt là:

- **`EmbeddingModel`:** nhận nội dung đầu vào và tạo embedding. Mô hình này cần được chọn phù hợp với ngôn ngữ, loại dữ liệu, chất lượng mong muốn và chi phí.
- **`VectorStore`:** abstraction của Spring AI cho các thao tác thêm, xóa và tìm kiếm tài liệu bằng vector. Ứng dụng gọi API chung thay vì gắn toàn bộ logic với một backend cụ thể.
- **Backend lưu trữ:** hệ thống thực sự lưu vector, metadata và có thể cả nội dung. Ví dụ, PostgreSQL kết hợp extension **PGvector** có thể lưu vector trong cột chuyên dụng, tạo chỉ mục vector và tiếp tục sử dụng các khả năng quan hệ của PostgreSQL.

Trong Spring AI, dữ liệu thường được biểu diễn bằng `Document`, gồm nội dung, định danh và metadata. Khi thêm tài liệu vào một `VectorStore` được cấu hình với `EmbeddingModel`, tích hợp tương ứng sẽ tạo hoặc tiếp nhận embedding rồi ghi dữ liệu vào backend. Khi tìm kiếm, `VectorStore` thực hiện quy trình truy xuất theo cấu hình của nó và trả về các `Document` phù hợp. Chi tiết về lọc metadata, phép đo khoảng cách, chỉ mục và khả năng giao dịch vẫn phụ thuộc backend.

Ví dụ khái quát sau minh họa cách thêm tài liệu và tìm kiếm có lọc metadata. Đoạn mã giả định ứng dụng đã cấu hình một bean `VectorStore` hoạt động với backend và embedding model phù hợp:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

// vectorStore được Spring cấu hình và inject vào service.
List<Document> documents = List.of(
    new Document(
        "Nhân viên gửi yêu cầu nghỉ phép cho quản lý trực tiếp.",
        Map.of("department", "hr", "source", "leave-policy")
    )
);

// Thêm tài liệu vào kho; tích hợp sẽ xử lý embedding theo cấu hình.
vectorStore.add(documents);

// Tìm các đoạn gần nghĩa với câu hỏi và giới hạn theo metadata.
SearchRequest request = SearchRequest.builder()
    .query("Nhân viên cần làm gì để xin nghỉ phép?")
    .topK(5)
    .filterExpression("department == 'hr'")
    .build();

List<Document> matches = vectorStore.similaritySearch(request);
```

Ở ví dụ này, `query` là câu hỏi tự nhiên, `topK(5)` yêu cầu tối đa năm kết quả và `filterExpression` giới hạn phạm vi theo metadata. Cú pháp biểu thức lọc và những toán tử được hỗ trợ có thể khác nhau giữa các backend; cần kiểm tra khả năng tương thích khi chọn hệ lưu trữ.

## 4. Luồng dữ liệu tìm kiếm ngữ nghĩa

Một quy trình RAG cơ bản thường chia thành hai giai đoạn. Giai đoạn nạp dữ liệu diễn ra khi chuẩn bị tài liệu; giai đoạn truy xuất diễn ra khi người dùng đặt câu hỏi.

```mermaid
flowchart TD
    A[Tài liệu nguồn] --> B[Trích xuất và chia thành chunks]
    B --> C[EmbeddingModel tạo vector]
    C --> D[VectorStore lưu vector, nội dung và metadata]

    E[Câu hỏi người dùng] --> F[EmbeddingModel tạo vector truy vấn]
    F --> G[VectorStore tìm kiếm tương đồng]
    D --> G
    G --> H[Lọc metadata và lấy top-k]
    H --> I[Các đoạn liên quan]
    I --> J[LLM tạo câu trả lời có ngữ cảnh]
```

Chia tài liệu thành các đoạn (chunking) thường được thực hiện trước khi thêm dữ liệu vào kho. Nếu một tài liệu quá dài được biến thành một vector duy nhất, embedding có thể làm mờ những chủ đề khác nhau bên trong tài liệu. Chunking giúp truy xuất đến đoạn cụ thể hơn, nhưng kích thước đoạn và phần chồng lấn cần được điều chỉnh theo cấu trúc tài liệu và cách người dùng đặt câu hỏi.

Metadata giúp thu hẹp phạm vi tìm kiếm. Ví dụ, hệ thống có thể chỉ truy xuất tài liệu thuộc phòng ban `hr`, tài liệu đang hiệu lực hoặc tài liệu của một khách hàng cụ thể. Với dữ liệu nhiều tenant hoặc có phân quyền, ứng dụng phải xác thực người dùng và áp dụng điều kiện truy cập đáng tin cậy ở phía máy chủ. Metadata filter là một cơ chế truy xuất; nó không tự thay thế thiết kế kiểm soát quyền và kiểm tra quyền truy cập.

## 5. Khi nào nên dùng kho vector?

Kho vector hữu ích khi dữ liệu cần tìm chủ yếu là nội dung phi cấu trúc hoặc bán cấu trúc, và người dùng diễn đạt nhu cầu theo ngôn ngữ tự nhiên. Một số trường hợp thường gặp:

- Tìm đoạn phù hợp trong tài liệu hướng dẫn, quy trình và chính sách nội bộ.
- Truy xuất mô tả sản phẩm có ý nghĩa gần với nhu cầu khách hàng dù không trùng từ khóa.
- Tìm các đoạn mã hoặc tài liệu kỹ thuật liên quan đến một vấn đề được mô tả bằng lời.
- Lấy ngữ cảnh để cung cấp cho mô hình ngôn ngữ trong một ứng dụng RAG.

Nếu yêu cầu là tìm chính xác theo mã định danh, lọc trạng thái, cập nhật số dư hoặc thực hiện giao dịch nhiều bảng, cơ sở dữ liệu nghiệp vụ vẫn là lựa chọn phù hợp. Nếu một yêu cầu vừa cần điều kiện chính xác vừa cần tìm kiếm ngữ nghĩa, có thể kết hợp truy vấn quan hệ với vector search hoặc dùng backend hỗ trợ cả hai. Chẳng hạn, ứng dụng có thể lọc theo `tenant_id` và trạng thái tài liệu, sau đó xếp hạng các đoạn còn lại theo độ tương đồng vector.

## 6. Những điểm cần cân nhắc khi thiết kế

Chất lượng tìm kiếm phụ thuộc vào toàn bộ pipeline, không chỉ vào sản phẩm kho vector. Khi thiết kế, cần xem xét các yếu tố sau:

1. **Tính tương thích của embedding:** dùng mô hình và cấu hình nhất quán khi nạp dữ liệu và tạo vector truy vấn. Thay mô hình hoặc số chiều embedding thường đòi hỏi tạo lại vector và cập nhật chỉ mục tương ứng.
2. **Chunking và metadata:** đoạn quá dài có thể làm kết quả kém tập trung; đoạn quá ngắn có thể mất ngữ cảnh. Metadata cần đủ để lọc theo nguồn, phiên bản, tenant và quyền truy cập.
3. **`top-k` và ngưỡng tương đồng:** lấy quá ít kết quả có thể bỏ sót thông tin; lấy quá nhiều làm tăng chi phí xử lý và đưa thêm nội dung nhiễu vào prompt. Ngưỡng điểm cần được hiệu chỉnh bằng dữ liệu đánh giá thực tế.
4. **Chất lượng và độ trễ:** chọn phép đo, chỉ mục và cấu hình tìm kiếm dựa trên độ chính xác truy xuất, thời gian phản hồi, dung lượng bộ nhớ và quy mô dữ liệu.
5. **Vòng đời dữ liệu:** xác định cách cập nhật, xóa, xử lý tài liệu hết hiệu lực và đồng bộ khi tài liệu nguồn thay đổi. Kết quả truy xuất cần phản ánh đúng phiên bản dữ liệu mà người dùng được phép xem.
6. **Chi phí vận hành:** theo dõi chi phí tạo embedding, lưu trữ, xây dựng chỉ mục và truy vấn. Có thể tối ưu bằng cách tránh embedding lại dữ liệu không đổi, chọn kích thước chunk hợp lý và giới hạn `top-k` theo nhu cầu.

Không nên đánh giá kho vector chỉ bằng việc một vài câu hỏi mẫu trả về kết quả có vẻ hợp lý. Hãy chuẩn bị tập câu hỏi đại diện, xác định trước những tài liệu hoặc đoạn đúng, rồi đo các chỉ số như precision@k, recall@k, độ trễ và chi phí. Với ứng dụng RAG, cần đánh giá thêm câu trả lời cuối cùng có sử dụng đúng ngữ cảnh được truy xuất hay không.

## 7. Kết luận

Kho vector là thành phần lưu trữ và tìm kiếm embedding để tìm nội dung gần nhau về ngữ nghĩa. Cơ sở dữ liệu quan hệ phù hợp với dữ liệu nghiệp vụ có cấu trúc và điều kiện chính xác; kho vector phù hợp với truy xuất nội dung theo mức độ tương đồng. Trong Spring AI, `EmbeddingModel` tạo vector, `VectorStore` cung cấp API thao tác và backend như PGvector thực hiện lưu trữ, lập chỉ mục và tìm kiếm. Việc kết hợp đúng hai kiểu lưu trữ giúp ứng dụng vừa giữ được dữ liệu nghiệp vụ nhất quán vừa tìm được ngữ cảnh liên quan cho các tính năng tìm kiếm ngữ nghĩa và RAG.

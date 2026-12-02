# Phân biệt cấu hình dùng chung với thuộc tính riêng của từng nhà cung cấp

Khi tích hợp Spring AI, ứng dụng có thể dùng một `EmbeddingModel` để tạo vector và một `VectorStore` để lưu trữ, tìm kiếm các vector đó. Spring AI cung cấp abstraction chung để mã nghiệp vụ gọi các thành phần này theo cách nhất quán. Tuy nhiên, mỗi nhà cung cấp mô hình và mỗi backend lưu trữ vẫn có thông tin kết nối, tên mô hình, tùy chọn và giới hạn riêng. Nếu đặt tất cả thuộc tính vào một nhóm cấu hình chung, ứng dụng dễ gặp lỗi khi đổi nhà cung cấp hoặc khó xác định cấu hình nào thực sự có hiệu lực.

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, cần phân biệt ba lớp: cấu hình nền tảng và ứng dụng dùng chung; cấu hình riêng của nhà cung cấp embedding; và cấu hình riêng của backend `VectorStore`. Việc phân lớp này giúp quản lý cấu hình rõ ràng, triển khai theo môi trường và thay đổi thành phần lưu trữ hoặc mô hình với ít tác động hơn.

## 1. Cấu hình dùng chung có ý nghĩa gì?

Cấu hình dùng chung mô tả những quyết định thuộc ứng dụng hoặc thuộc nền tảng Spring Boot, không gắn với một dịch vụ embedding cụ thể. Ví dụ:

- **Kết nối cơ sở dữ liệu theo Spring Boot:** URL, username, password và pool kết nối thường được đặt trong `spring.datasource.*` khi backend sử dụng JDBC và datasource của Spring Boot.
- **Quy tắc xử lý tài liệu của ứng dụng:** kích thước chunk, phần chồng lấn, giới hạn kích thước đầu vào, cách chuẩn hóa nội dung và metadata cần lưu.
- **Chính sách truy xuất của ứng dụng:** số kết quả `top-k`, ngưỡng tương đồng, bộ lọc theo tenant, nguồn tài liệu hoặc trạng thái hiệu lực.
- **Cách ứng dụng sử dụng abstraction Spring AI:** inject `EmbeddingModel`, `VectorStore`, `Document` và các API tìm kiếm thay vì để logic nghiệp vụ phụ thuộc trực tiếp vào SDK của nhà cung cấp.
- **Cấu hình vận hành chung:** cách chia profile, biến môi trường, quản lý secret, logging, giám sát và chính sách retry ở những phần Spring AI hoặc Spring Boot có hỗ trợ.

“Dùng chung” không có nghĩa là mọi thuộc tính đều có cùng tên trong mọi phiên bản Spring AI. Cần phân biệt cấu hình thuộc Spring Boot, cấu hình chung do ứng dụng tự định nghĩa và các thuộc tính mà Spring AI cung cấp ở cấp abstraction. Ví dụ, `app.rag.retrieval.top-k` có thể là thuộc tính do chính ứng dụng đặt ra; nó không tự trở thành một property chuẩn của Spring AI.

Một nguyên tắc hữu ích là chỉ đưa vào nhóm dùng chung những quyết định có ý nghĩa ổn định khi thay provider. Nếu giá trị chỉ có ý nghĩa với một API hoặc một backend cụ thể, hãy đặt nó trong nhóm cấu hình của thành phần đó.

## 2. Thuộc tính riêng của nhà cung cấp embedding

`EmbeddingModel` là abstraction mà phần xử lý tài liệu và truy vấn có thể sử dụng. Nhà cung cấp đứng sau abstraction có thể là dịch vụ API bên ngoài, mô hình chạy cục bộ hoặc một nền tảng AI của tổ chức. Tùy provider, các thuộc tính cần cấu hình có thể gồm:

- **Thông tin kết nối và xác thực:** API key, endpoint, base URL, project, region, deployment hoặc thông tin xác thực theo cơ chế của nhà cung cấp.
- **Định danh mô hình:** model ID, tên deployment hoặc phiên bản mô hình cần gọi.
- **Tùy chọn embedding:** số chiều đầu ra nếu API cho phép chọn, loại tác vụ, chuẩn hóa vector, cách xử lý đầu vào hoặc các tham số riêng của mô hình.
- **Giới hạn dịch vụ:** giới hạn token, batch, tốc độ gọi, timeout và chính sách retry tương ứng với cách tích hợp.

Các thuộc tính này không thể mặc định chuyển nguyên trạng từ provider này sang provider khác. Một provider có thể yêu cầu API key và model ID; provider khác có thể cần địa chỉ máy chủ nội bộ, tên mô hình đã tải hoặc region. Ngay cả khi hai provider đều tạo ra vector có cùng số chiều, embedding của chúng vẫn có thể thuộc những không gian biểu diễn khác nhau.

Spring AI thường tổ chức property theo namespace của tích hợp cụ thể. Ví dụ minh họa với OpenAI:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        options:
          model: text-embedding-3-small
```

Trong cấu hình này, `spring.ai.openai.*` thuộc tích hợp OpenAI. Tên model và cách xác thực cần được đối chiếu với phiên bản Spring AI và API đang dùng. Khi chuyển sang một tích hợp khác, ứng dụng phải cấu hình namespace, credential, endpoint và tùy chọn mà tích hợp mới yêu cầu; không thể chỉ thay giá trị `model` rồi giả định các thuộc tính còn lại vẫn hợp lệ.

## 3. Thuộc tính riêng của VectorStore và backend

`VectorStore` là abstraction cho thao tác thêm, xóa và tìm kiếm tài liệu theo vector. Backend triển khai abstraction quyết định cách kết nối, lưu dữ liệu, lập chỉ mục và thực thi truy vấn. Với PGvector trên PostgreSQL, các thuộc tính đặc thù có thể gồm:

- Schema và tên bảng lưu vector.
- Số chiều của cột vector.
- Loại chỉ mục vector và phép đo khoảng cách.
- Có khởi tạo schema/bảng khi ứng dụng khởi động hay không.
- Kích thước batch khi ghi dữ liệu và các tùy chọn riêng của tích hợp.

Ví dụ, `spring.ai.vectorstore.pgvector.*` là namespace dành cho tích hợp PGvector. Thông tin kết nối PostgreSQL thường được cung cấp qua datasource của Spring Boot, trong khi cấu hình bảng và chỉ mục thuộc PGvector:

```yaml
spring:
  datasource:
    url: ${VECTOR_DB_URL:jdbc:postgresql://localhost:5432/knowledge}
    username: ${VECTOR_DB_USERNAME:knowledge_app}
    password: ${VECTOR_DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        initialize-schema: true
        dimensions: 1536
        index-type: HNSW
        distance-type: COSINE_DISTANCE
```

Đây là cấu hình minh họa cho môi trường phát triển. Giá trị `dimensions: 1536` chỉ phù hợp nếu mô hình embedding thực sự trả về vector 1536 chiều. `initialize-schema: true` có thể thuận tiện khi thử nghiệm hoặc khởi tạo môi trường mới; với production, nên quyết định rõ cách quản lý schema và migration để tránh việc ứng dụng tự thay đổi cấu trúc dữ liệu ngoài quy trình triển khai đã kiểm soát. Tên property và các giá trị enum được hỗ trợ phải khớp với phiên bản Spring AI cùng starter PGvector mà dự án sử dụng.

Nếu thay PGvector bằng một backend khác, nhóm thuộc tính kết nối, tên collection/index, partition, metric, index type hoặc chính sách ghi dữ liệu có thể thay đổi. API `VectorStore` giúp phần nghiệp vụ giữ cách gọi tương đối ổn định, nhưng không làm cho cấu hình vận hành của các backend trở nên giống nhau.

## 4. Bảng phân loại cấu hình

| Nhóm | Ví dụ | Nơi cấu hình thường gặp | Khi đổi provider/backend |
|---|---|---|---|
| Spring Boot và môi trường | datasource URL, pool kết nối, profile | `spring.datasource.*`, biến môi trường, secret manager | Giữ nếu nền tảng kết nối vẫn giống; thay khi chuyển loại database hoặc môi trường |
| Quy tắc nghiệp vụ RAG | chunk size, overlap, top-k, ngưỡng truy xuất | Namespace riêng của ứng dụng, ví dụ `app.rag.*` | Thường giữ được, nhưng cần đánh giá lại chất lượng và chi phí |
| Provider embedding | API key, endpoint, model ID, region, model options | Namespace provider, ví dụ `spring.ai.openai.*` | Phải cấu hình lại theo provider mới |
| VectorStore backend | bảng, schema, dimensions, index, distance metric | Namespace backend, ví dụ `spring.ai.vectorstore.pgvector.*` | Phải cấu hình theo backend mới; có thể cần migration dữ liệu |
| Cấu hình vận hành | retry, timeout, logging, metrics | Cấu hình Spring AI/Spring Boot hoặc cấu hình ứng dụng | Kiểm tra phạm vi hỗ trợ và hành vi của integration mới |

Không nên dựa vào tên nhóm để suy ra mọi property đều được Spring AI hỗ trợ tự động. Hãy kiểm tra tài liệu cấu hình của đúng starter, phiên bản và backend đang dùng; những giá trị như chunk size hay chính sách lọc metadata thường do pipeline ứng dụng quản lý.

## 5. Ví dụ tổ chức cấu hình theo lớp

Một ứng dụng dùng OpenAI để tạo embedding và PostgreSQL/PGvector để lưu vector có thể tách cấu hình thành ba phần trong cùng `application.yml`: datasource của Spring Boot, provider embedding và backend vector store. Các tham số RAG do ứng dụng tự quản lý được đặt dưới namespace riêng.

```yaml
spring:
  datasource:
    url: ${VECTOR_DB_URL}
    username: ${VECTOR_DB_USERNAME}
    password: ${VECTOR_DB_PASSWORD}
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        options:
          model: text-embedding-3-small
    vectorstore:
      pgvector:
        initialize-schema: false
        dimensions: 1536
        index-type: HNSW
        distance-type: COSINE_DISTANCE

app:
  rag:
    ingestion:
      chunk-size: 800
      chunk-overlap: 120
    retrieval:
      top-k: 5
      similarity-threshold: 0.72
```

Các giá trị chunk size, overlap, top-k và similarity threshold ở trên chỉ là ví dụ ban đầu. Cần điều chỉnh theo dữ liệu, mô hình, backend và kết quả đánh giá. Đặc biệt, điểm tương đồng có thể có thang đo và chiều sắp xếp khác nhau tùy phép đo và cách tích hợp; không nên áp dụng một ngưỡng cố định cho mọi hệ thống.

Có thể bind phần cấu hình riêng của ứng dụng bằng `@ConfigurationProperties` để mã xử lý tài liệu không phụ thuộc vào tên property của nhà cung cấp:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.rag")
public record RagProperties(
    Ingestion ingestion,
    Retrieval retrieval
) {
    public record Ingestion(int chunkSize, int chunkOverlap) {}

    public record Retrieval(int topK, double similarityThreshold) {}
}
```

Đăng ký cấu hình bằng `@ConfigurationPropertiesScan` hoặc cơ chế enable tương ứng trong ứng dụng. Service có thể nhận `RagProperties` qua constructor, còn `EmbeddingModel` và `VectorStore` được inject theo abstraction Spring AI. Nhờ vậy, chính sách chunking và truy xuất vẫn thuộc cấu hình ứng dụng; thông tin xác thực và tên mô hình vẫn thuộc provider; thông số bảng và chỉ mục vẫn thuộc backend.

## 6. Quản lý profile, biến môi trường và secret

Thông tin xác thực không nên được ghi trực tiếp vào file cấu hình được commit lên Git. Hãy dùng biến môi trường hoặc secret manager của nền tảng triển khai, ví dụ `OPENAI_API_KEY`, `VECTOR_DB_PASSWORD` và `VECTOR_DB_URL`. Giá trị mặc định chỉ nên dùng cho thông tin không nhạy cảm trong môi trường phát triển.

Profile giúp thay đổi các giá trị theo môi trường mà không phải sửa mã nguồn. Ví dụ, `application-local.yml` có thể bật khởi tạo schema và dùng database cục bộ; `application-prod.yml` có thể tắt khởi tạo tự động, lấy kết nối và credential từ secret manager, đồng thời dùng cấu hình pool và giám sát phù hợp tải thực tế. Không nên để profile production kế thừa một secret mẫu hoặc endpoint localhost ngoài ý muốn.

Khi cần nhiều provider hoặc backend trong cùng một ứng dụng, cần xác định rõ bean nào được dùng cho từng luồng. Nếu có nhiều `EmbeddingModel` hoặc `VectorStore`, hãy cấu hình bean, qualifier hoặc service riêng theo mục đích; tránh để việc chọn bean phụ thuộc vào thứ tự khởi tạo không rõ ràng. Đồng thời, không ghi API key, password hoặc header xác thực vào log khi chẩn đoán lỗi.

## 7. Lưu ý khi thay đổi nhà cung cấp

Thay provider embedding và thay backend vector store là hai thay đổi độc lập. Khi đổi provider embedding, cần kiểm tra:

1. Dependency/starter và cơ chế auto-configuration của tích hợp mới.
2. Credential, endpoint, model ID, region và các model options.
3. Kích thước vector đầu ra, giới hạn đầu vào, ngôn ngữ hỗ trợ, độ trễ và chi phí.
4. Chất lượng truy xuất trên tập câu hỏi kiểm thử đại diện.

Khi đổi backend vector store, cần kiểm tra dependency, kết nối, schema, tên bảng/collection, chỉ mục, phép đo khoảng cách, metadata filter, batch và quy trình backup/restore. Nếu backend mới không đọc được định dạng hoặc cấu trúc dữ liệu cũ, cần có kế hoạch export, nạp lại và xác minh số lượng bản ghi.

Đặc biệt, vector được tạo bởi hai embedding model khác nhau không mặc nhiên có thể so sánh với nhau. Ngay cả khi số chiều giống nhau, không gian vector có thể khác. Nếu thay mô hình embedding, cách an toàn thường là tạo lại embedding cho toàn bộ tài liệu bằng mô hình mới, ghi vào index tương ứng, kiểm thử kết quả rồi chuyển luồng truy vấn sang index mới. Nếu chỉ thay số chiều, schema và chỉ mục vector cũng phải được điều chỉnh tương ứng. Tránh trộn vector cũ và mới trong cùng một không gian tìm kiếm nếu chưa có thiết kế tương thích được kiểm chứng.

## 8. Quy trình kiểm tra cấu hình

Trước khi triển khai, có thể kiểm tra theo trình tự sau:

1. Xác nhận dependency hoặc starter đúng với provider embedding và backend vector store đã chọn.
2. Đối chiếu tên property với tài liệu của đúng phiên bản Spring AI đang được quản lý trong dự án.
3. Kiểm tra profile đang hoạt động và xác nhận các biến môi trường/secret đã được cấp.
4. Khởi động ứng dụng, xác nhận các bean `EmbeddingModel` và `VectorStore` được tạo đúng; xử lý lỗi thiếu bean, sai prefix hoặc cấu hình xung đột.
5. Tạo embedding thử và kiểm tra số chiều đầu ra; đối chiếu với cấu hình cột vector của backend.
6. Thêm một `Document` có metadata, tìm kiếm bằng câu hỏi gần nghĩa và kiểm tra kết quả, filter, top-k cùng thời gian phản hồi.
7. Kiểm tra cập nhật và xóa tài liệu, hành vi khi provider/backend tạm thời không sẵn sàng, cũng như log để chắc chắn không lộ secret.

Nếu ứng dụng không nhận một property, hãy kiểm tra lại tên namespace, dependency auto-configuration, phiên bản Spring AI và việc cấu hình thủ công có khiến auto-configuration tương ứng không còn được áp dụng hay không. Nếu ghi vector thất bại do sai số chiều, hãy so sánh embedding thực tế với schema của VectorStore thay vì chỉ sửa một con số trong file YAML.

## 9. Kết luận

Cấu hình dùng chung nên mô tả chính sách của ứng dụng và nền tảng; cấu hình provider embedding nên chứa thông tin kết nối, model ID và tùy chọn riêng của mô hình; cấu hình VectorStore nên mô tả backend, schema, chỉ mục và phép đo truy xuất. Trong Spring AI, `EmbeddingModel` và `VectorStore` tạo ranh giới abstraction hữu ích cho mã ứng dụng, còn property namespace của từng integration thể hiện khác biệt vận hành. Phân lớp cấu hình rõ ràng, quản lý secret theo môi trường và kiểm tra tương thích số chiều embedding giúp quá trình tích hợp, thay đổi nhà cung cấp và vận hành hệ thống dễ kiểm soát hơn.

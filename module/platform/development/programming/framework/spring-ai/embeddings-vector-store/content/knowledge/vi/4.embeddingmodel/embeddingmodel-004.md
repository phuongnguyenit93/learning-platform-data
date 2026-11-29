# EmbeddingOptions và sự khác nhau giữa tùy chọn mặc định với từng yêu cầu

Một ứng dụng Spring AI thường tạo embedding cho rất nhiều tài liệu và câu hỏi. Trong phần lớn trường hợp, ứng dụng muốn mọi lần gọi đều dùng cùng một mô hình và cùng quy tắc biểu diễn vector. Tuy nhiên, đôi khi một luồng xử lý cần truyền tùy chọn riêng cho một yêu cầu, chẳng hạn chọn model hoặc số chiều embedding mà provider hỗ trợ. Spring AI biểu diễn các thiết lập này qua `EmbeddingOptions` và các lớp tùy chọn chuyên biệt của từng nhà cung cấp.

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, việc hiểu rõ tùy chọn mặc định và tùy chọn theo từng yêu cầu giúp cấu hình `EmbeddingModel` có chủ đích, kiểm soát hành vi khi gọi API và giữ dữ liệu embedding tương thích với `VectorStore`. Một thay đổi nhỏ như đổi model hoặc số chiều có thể làm thay đổi không gian vector và ảnh hưởng đến toàn bộ dữ liệu đã lập chỉ mục.

## 1. EmbeddingOptions là gì?

`EmbeddingOptions` là abstraction mô tả những tùy chọn được dùng khi yêu cầu một mô hình tạo embedding. Nó giúp Spring AI truyền các thiết lập liên quan đến quá trình embedding qua API chung. Những thuộc tính phổ biến có thể gồm tên model và số chiều đầu ra; các thuộc tính thực tế phụ thuộc vào abstraction và provider cụ thể.

Một số nhà cung cấp có lớp options riêng, mở rộng hoặc bổ sung các tham số mà API của họ hỗ trợ. Ví dụ, tích hợp OpenAI có thể cung cấp `OpenAiEmbeddingOptions` để biểu diễn model, dimensions và các trường riêng của API. Các provider khác có thể có kiểu options và tập thuộc tính khác nhau.

Cần phân biệt ba khái niệm:

- **`EmbeddingModel`:** thành phần thực hiện yêu cầu embedding và trả về kết quả.
- **`EmbeddingOptions`:** tập tùy chọn được truyền cùng yêu cầu, ở mức abstraction chung.
- **Provider-specific options:** tùy chọn chuyên biệt của một integration, dùng khi cần điều khiển khả năng riêng của nhà cung cấp.

`EmbeddingOptions` không phải là nơi lưu nội dung văn bản và cũng không phải cấu hình của kho vector. Nội dung được gửi đến `EmbeddingModel`; tùy chọn quyết định cách provider xử lý yêu cầu; vector trả về sau đó mới được ứng dụng đưa vào `VectorStore` hoặc sử dụng trong bước tiếp theo.

## 2. Tùy chọn mặc định của EmbeddingModel

Tùy chọn mặc định là thiết lập mà ứng dụng muốn áp dụng cho các lần gọi embedding thông thường. Trong Spring Boot, các giá trị này thường được cấu hình trong namespace của provider đang sử dụng. Ví dụ với OpenAI:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        model: text-embedding-3-small
        dimensions: 1536
```

Trong ví dụ dành cho Spring AI 2.x, model và dimensions là lựa chọn mặc định cho tích hợp OpenAI. Với Spring AI 1.x, các property này thường nằm dưới `spring.ai.openai.embedding.options`, chẳng hạn `spring.ai.openai.embedding.options.model` và `spring.ai.openai.embedding.options.dimensions`. Khi nâng cấp lên 2.x, cấu trúc property đã được chuyển lên `spring.ai.openai.embedding.model` và `spring.ai.openai.embedding.dimensions`; hãy kiểm tra upgrade notes của đúng phiên bản trước khi đổi cấu hình. Nếu provider hoặc model không hỗ trợ chọn số chiều, không thể ép thay đổi kích thước đầu ra chỉ bằng cách thêm một property.

Khi ứng dụng gọi phương thức đơn giản như `embeddingModel.embed(text)` hoặc `embeddingModel.embed(documents)`, Spring AI tạo request với options rỗng ở mức lời gọi tắt; implementation của provider áp dụng cấu hình mặc định của model. Đây là lựa chọn phù hợp với pipeline nạp tài liệu và truy vấn thông thường, nơi mọi vector cần được tạo theo cùng một cấu hình.

Tùy chọn mặc định nên được xem là một phần của cấu hình triển khai. Khi thay model hoặc dimensions, cần đánh giá tác động tới vector đã lưu, schema của backend và kết quả truy xuất. Vì thế, nên quản lý những thay đổi này như một thay đổi phiên bản của embedding pipeline thay vì chỉnh một giá trị tùy ý trong môi trường đang chạy.

## 3. Tùy chọn riêng cho từng yêu cầu

Spring AI cho phép truyền options cùng một `EmbeddingRequest`. Khi đó, yêu cầu chứa nội dung cần embedding và tập tùy chọn áp dụng cho lần gọi đó. Với tích hợp OpenAI, runtime options trong request có thể ghi đè các giá trị mặc định của model. Cách này hữu ích khi một ứng dụng có nhiều luồng embedding, cần thử nghiệm model khác nhau hoặc cần sử dụng khả năng riêng của provider trong một tác vụ cụ thể.

Ví dụ khái quát với API options của OpenAI:

```java
import java.util.List;

import org.springframework.ai.embedding.EmbeddingRequest;
import org.springframework.ai.embedding.EmbeddingResponse;
import org.springframework.ai.openai.OpenAiEmbeddingOptions;

String text = "Tài liệu hướng dẫn sử dụng kho vector.";

var requestOptions = OpenAiEmbeddingOptions.builder()
    .model("text-embedding-3-small")
    .dimensions(1536)
    .build();

EmbeddingRequest request = new EmbeddingRequest(
    List.of(text),
    requestOptions
);

EmbeddingResponse response = embeddingModel.call(request);
```

Đoạn mã minh họa hình dạng của một yêu cầu có options riêng. Package và tên builder ở đây theo tích hợp OpenAI; API cụ thể vẫn cần được xác nhận theo phiên bản Spring AI đang dùng. Trong ứng dụng thực tế, `embeddingModel` là bean được inject và cấu hình bằng Spring.

Khi cần dùng options mặc định, gọi API đơn giản thường ngắn gọn hơn. Khi cần tùy chọn theo yêu cầu, tạo `EmbeddingRequest` rõ ràng để người đọc thấy model hoặc tham số nào được áp dụng. Không nên xây dựng một request riêng cho mọi đoạn văn nếu tất cả đều dùng cùng một cấu hình mặc định; điều đó làm tăng mã cần quản lý mà không đem lại lợi ích.

## 4. So sánh mặc định và theo từng yêu cầu

| Khía cạnh | Tùy chọn mặc định | Tùy chọn theo từng yêu cầu |
|---|---|---|
| Phạm vi | Áp dụng cho các lần gọi thông thường của model/integration đã cấu hình | Gắn với một `EmbeddingRequest` cụ thể |
| Nơi khai báo | Cấu hình ứng dụng, thường là `application.yml` hoặc profile | Khi tạo request trong mã ứng dụng |
| Cách gọi thường gặp | `embeddingModel.embed(text)` | `embeddingModel.call(request)` |
| Mục đích | Giữ hành vi nhất quán cho pipeline chính | Điều khiển một luồng hoặc yêu cầu đặc biệt |
| Quản lý thay đổi | Theo cấu hình môi trường và phiên bản pipeline | Theo logic tạo request và khả năng provider hỗ trợ |
| Rủi ro chính | Thay đổi có thể ảnh hưởng hàng loạt lần gọi và dữ liệu mới | Có thể tạo vector khác cấu hình của index hiện tại hoặc gây khó theo dõi nếu dùng tùy tiện |

Không nên hiểu tùy chọn theo yêu cầu luôn ghi đè mọi giá trị mặc định theo cùng một quy tắc cho tất cả provider. Tích hợp OpenAI công bố cơ chế runtime options để ghi đè cấu hình mặc định; các integration khác có thể hỗ trợ tập trường hoặc quy tắc hợp nhất khác nhau. Hãy kiểm tra tài liệu và thử nghiệm đúng provider, nhất là khi chỉ truyền một phần options.

Để tránh mơ hồ, nếu một request cần model hoặc dimensions cụ thể, hãy khai báo rõ các giá trị quan trọng trong request. Không dựa vào giả định rằng trường bị bỏ trống chắc chắn kế thừa từ cấu hình mặc định, trừ khi tài liệu của integration xác nhận hành vi đó.

## 5. Các loại tùy chọn thường gặp

### Model

Model xác định mô hình tạo embedding. Những model khác nhau có thể khác về ngôn ngữ hỗ trợ, chất lượng, độ trễ, giới hạn đầu vào, chi phí và không gian vector. Tên model thường là thuộc tính quan trọng nhất cần quản lý ổn định trong pipeline.

Khi nạp tài liệu, model dùng để tạo vector phải tương thích với model dùng để biến câu hỏi thành vector truy vấn. Nếu hai phía dùng model khác nhau, khoảng cách vector có thể không còn mang ý nghĩa phù hợp, kể cả khi số chiều đầu ra bằng nhau.

### Dimensions

Dimensions là số phần tử trong vector embedding. Một số API cho phép yêu cầu số chiều đầu ra trong một tập giá trị được hỗ trợ. Số chiều ảnh hưởng trực tiếp đến kích thước lưu trữ, bộ nhớ chỉ mục và khả năng tương thích với cột vector của backend.

Với OpenAI, tùy chọn `dimensions` chỉ được hỗ trợ bởi các model thuộc dòng `text-embedding-3` trở lên. Không nên mặc định property này có tác dụng với mọi model embedding.

Ví dụ, nếu cột PGvector được tạo cho vector 1536 chiều thì vector 1024 chiều không thể ghi vào cột đó như thể chúng cùng cấu trúc. Nếu provider hỗ trợ giảm số chiều, phải cấu hình schema và index tương ứng, đồng thời tạo embedding cho dữ liệu theo đúng số chiều đã chọn.

### Thuộc tính riêng của provider

Provider có thể hỗ trợ các tham số bổ sung như encoding format, user identifier, input type, task type, deployment hoặc endpoint. Những thuộc tính này không nhất thiết tồn tại trong `EmbeddingOptions` chung. Chỉ sử dụng chúng khi integration đang dùng công khai hỗ trợ và tài liệu xác nhận ý nghĩa.

Không đưa property riêng của một provider vào cấu hình chung của ứng dụng chỉ vì nó hữu ích trong một tình huống. Nếu ứng dụng cần chuyển đổi provider, hãy giữ phần logic nghiệp vụ độc lập và đặt tham số riêng ở cấu hình hoặc adapter của integration tương ứng.

## 6. Batch và tính nhất quán giữa các lần gọi

Embedding thường được tạo theo lô để giảm số lần gọi mạng và tận dụng giới hạn batch của provider. Một yêu cầu có thể chứa nhiều đoạn văn bản; provider trả về một embedding tương ứng cho mỗi phần tử đầu vào. Khi dùng batch, cần đảm bảo ánh xạ giữa văn bản đầu vào và kết quả trả về được giữ đúng thứ tự theo hợp đồng API.

Batch size cần căn cứ vào giới hạn số phần tử, tổng token, kích thước payload, timeout và rate limit của provider. Batch quá lớn có thể bị từ chối hoặc tăng thời gian chờ; batch quá nhỏ làm tăng số lần gọi và overhead. Những giới hạn này là đặc tính của provider và model, không thể suy ra chỉ từ `EmbeddingOptions` chung.

Trong một pipeline nhất quán, nên cố định model và dimensions cho từng tập dữ liệu/index. Nếu có nhiều model phục vụ các mục đích khác nhau, nên tách index hoặc namespace và lưu thông tin phiên bản pipeline trong metadata hay hệ thống quản lý dữ liệu. Cách làm này giúp biết vector được tạo từ model nào, cấu hình nào và có thể tái tạo khi cần.

## 7. Kết hợp options với VectorStore

`EmbeddingModel` chịu trách nhiệm tạo vector; `VectorStore` chịu trách nhiệm lưu và truy xuất vector cùng tài liệu/metadata. Hai thành phần có liên hệ qua số chiều và không gian embedding. `VectorStore` không tự biết một vector được tạo bằng model hay options nào nếu ứng dụng không quản lý thông tin đó.

Luồng nạp dữ liệu và truy vấn cần dùng cấu hình embedding tương thích:

```mermaid
flowchart TD
    A[Cấu hình model và dimensions] --> B[EmbeddingModel]
    B --> C[Vector của tài liệu]
    C --> D[VectorStore]
    E[Câu hỏi người dùng] --> F[EmbeddingModel với cấu hình tương thích]
    F --> G[Vector truy vấn]
    G --> D
    D --> H[Kết quả tìm kiếm]
```

Giả sử hệ thống đã lưu một triệu đoạn tài liệu bằng `text-embedding-3-small` với 1536 dimensions. Nếu một request đột ngột tạo vector truy vấn bằng model khác hoặc dùng dimensions khác, kết quả tìm kiếm có thể sai về ngữ nghĩa hoặc không tương thích về cấu trúc. Cần giữ cùng cấu hình embedding cho dữ liệu trong cùng index, hoặc chủ động chuyển đổi toàn bộ pipeline và dữ liệu sang một phiên bản mới.

Khi thay đổi model hoặc dimensions, một quy trình chuyển đổi có kiểm soát thường gồm:

1. Chọn model và dimensions mới; kiểm tra giới hạn, chất lượng, chi phí và khả năng hỗ trợ của provider.
2. Tạo index hoặc vùng lưu trữ mới có schema phù hợp.
3. Tạo lại embedding cho dữ liệu nguồn bằng cấu hình mới và nạp vào index mới.
4. Chạy bộ câu hỏi đánh giá, so sánh chất lượng truy xuất, độ trễ và chi phí.
5. Chuyển luồng truy vấn sang index mới sau khi xác minh; lưu lại phiên bản cấu hình để có thể truy vết.

## 8. Thực hành chọn phạm vi options

Hãy ưu tiên tùy chọn mặc định khi toàn bộ ứng dụng dùng một model và một kích thước vector cho cùng tập dữ liệu. Cách này giúp cấu hình đơn giản, dễ quan sát và tránh vô tình tạo ra các nhóm vector không tương thích.

Chỉ truyền options theo từng yêu cầu khi có lý do rõ ràng, ví dụ:

- Một tác vụ thử nghiệm cần so sánh hai model trên cùng tập câu hỏi.
- Một luồng độc lập dùng model khác và lưu kết quả sang index riêng.
- Một provider cho phép chọn dimensions theo request và ứng dụng đã thiết kế schema tương ứng.
- Một integration hỗ trợ thuộc tính riêng cần thiết cho một loại dữ liệu cụ thể.

Nếu ứng dụng chạy nhiều model, hãy làm rõ model nào phục vụ nạp dữ liệu, model nào phục vụ truy vấn và index nào tương ứng. Có thể đóng gói lựa chọn này trong các service hoặc bean được đặt tên rõ ràng thay vì truyền options tùy ý ở nhiều nơi trong mã nguồn.

## 9. Kiểm tra và chẩn đoán

Khi cấu hình embedding, nên kiểm tra các điểm sau:

1. Xác nhận model ID và provider đang được sử dụng ở môi trường hiện tại.
2. Ghi nhận dimensions thực tế từ kết quả embedding và so sánh với schema của `VectorStore`.
3. Thử gọi phương thức dùng mặc định, sau đó thử request có options riêng để xác nhận integration áp dụng các giá trị như mong đợi.
4. Kiểm tra giới hạn input, batch size, rate limit, timeout và cách xử lý lỗi của provider.
5. Đảm bảo tài liệu và câu hỏi truy vấn dùng cùng cấu hình embedding cho một index.
6. Đánh giá chất lượng truy xuất bằng tập câu hỏi có kết quả mong đợi, thay vì chỉ xác nhận API trả về vector thành công.

Một số lỗi thường gặp gồm model ID không hợp lệ, provider không hỗ trợ dimensions yêu cầu, thiếu credential, vượt giới hạn batch hoặc vector có số chiều khác schema. Nếu request-level options không có tác dụng như dự kiến, kiểm tra xem phương thức đang gọi có nhận `EmbeddingRequest` hay chỉ sử dụng default options, đồng thời xác nhận implementation có hỗ trợ trường đó hay không.

## 10. Kết luận

`EmbeddingOptions` mô tả cách một yêu cầu tạo embedding được thực hiện. Tùy chọn mặc định phù hợp với pipeline chính cần tính nhất quán và thường được khai báo trong cấu hình provider của Spring Boot. Tùy chọn theo từng yêu cầu được truyền qua `EmbeddingRequest` khi một luồng cần hành vi riêng và provider hỗ trợ. Dù chọn cách nào, model và dimensions phải nhất quán giữa bước nạp tài liệu, bước tạo vector truy vấn và schema của `VectorStore`. Quản lý options có phiên bản và đánh giá trước khi thay đổi giúp hệ thống tìm kiếm ngữ nghĩa duy trì chất lượng, khả năng tương thích và chi phí dự đoán được.

## Tài liệu tham khảo chính thức

- [Spring AI Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring AI OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html)
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

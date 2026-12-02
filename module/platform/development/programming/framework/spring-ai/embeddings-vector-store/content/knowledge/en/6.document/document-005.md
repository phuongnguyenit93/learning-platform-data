# Định dạng nội dung đưa vào embeddings bằng ContentFormatter và MetadataMode

Một `Document` trong Spring AI có thể chứa phần văn bản chính cùng metadata như tiêu đề, nguồn tài liệu, loại nội dung, phòng ban hoặc phiên bản. Khi tạo embedding, ứng dụng phải quyết định chuỗi văn bản nào sẽ được gửi đến mô hình. Chỉ dùng phần text có thể làm mất ngữ cảnh hữu ích; đưa toàn bộ metadata vào cũng có thể thêm mã kỹ thuật, dữ liệu nhạy cảm hoặc những giá trị không giúp tìm kiếm tốt hơn.

Spring AI cung cấp `ContentFormatter` để chuyển nội dung và metadata của `Document` thành một biểu diễn văn bản phù hợp cho AI. `MetadataMode` chọn nhóm metadata được phép tham gia vào biểu diễn đó. Hai thành phần này giúp ứng dụng kiểm soát cách tài liệu được đưa vào embedding và cách tài liệu được trình bày khi đưa vào ngữ cảnh suy luận.

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, cần nắm rõ `ContentFormatter`, `DefaultContentFormatter` và `MetadataMode` để tạo embedding có ngữ cảnh, giữ metadata phục vụ lọc trong `VectorStore`, và đảm bảo quy trình nạp tài liệu cùng truy vấn sử dụng cách định dạng nhất quán.

## 1. Từ Document đến chuỗi văn bản được embedding

`Document` là đối tượng mang dữ liệu qua pipeline xử lý tài liệu của Spring AI. Với tài liệu dạng văn bản, nó thường có ba thành phần chính:

- **ID:** định danh tài liệu hoặc đoạn tài liệu, dùng để cập nhật, xóa và truy vết.
- **Text:** nội dung chính cần xử lý, thường là văn bản của một chunk.
- **Metadata:** các cặp khóa/giá trị mô tả tài liệu, ví dụ `title`, `source`, `category`, `page`, `tenant_id` hoặc `chunk_id`.

Ví dụ, một đoạn trong chính sách nghỉ phép có thể được biểu diễn như sau:

```java
Document document = Document.builder()
    .id("leave-policy-0007")
    .text("Nhân viên gửi yêu cầu nghỉ phép cho quản lý trực tiếp.")
    .metadata("title", "Chính sách nghỉ phép")
    .metadata("source", "hr/leave-policy.pdf")
    .metadata("department", "hr")
    .metadata("page", 7)
    .metadata("chunk_id", "leave-policy-0007")
    .build();
```

Phần text trả lời câu hỏi “đoạn tài liệu nói gì?”. Metadata bổ sung thông tin để định vị, lọc, phân quyền hoặc trình bày kết quả. Không phải metadata nào cũng nên trở thành một phần của chuỗi embedding.

Để tương thích với nhiều vector database, metadata của `Document` nên dùng các giá trị đơn giản như chuỗi, số nguyên, số thực hoặc boolean. Với cấu trúc lồng nhau hoặc dữ liệu phức tạp, hãy chuyển đổi có chủ đích sang kiểu được backend hỗ trợ trước khi lưu.

Luồng xử lý có thể hình dung như sau:

```mermaid
flowchart TD
    A[Document: text + metadata] --> B[ContentFormatter]
    C[MetadataMode] --> B
    B --> D[Chuỗi văn bản đã định dạng]
    D --> E[EmbeddingModel]
    E --> F[Vector embedding]
    A --> G[VectorStore lưu ID và metadata]
    F --> G
```

`ContentFormatter` tạo ra chuỗi đầu vào cho mô hình. `VectorStore` vẫn có thể lưu metadata như những trường riêng để lọc hoặc trả về kết quả; việc đưa một metadata vào embedding không đồng nghĩa với việc metadata đó bị chuyển thành vector riêng.

## 2. ContentFormatter và DefaultContentFormatter

`ContentFormatter` là interface trong package `org.springframework.ai.document`. Nó định nghĩa phương thức:

```java
String format(Document document, MetadataMode mode);
```

Phương thức nhận một `Document` và chế độ metadata, sau đó trả về chuỗi văn bản đã định dạng. Spring AI cung cấp `DefaultContentFormatter` làm implementation mặc định. Lớp này cho phép cấu hình cách trình bày metadata, dấu phân cách giữa các metadata và nội dung chính, cùng các khóa metadata cần loại trừ cho từng mục đích.

Các điểm cấu hình thường dùng:

- `withMetadataTemplate(...)`: định dạng từng cặp metadata gồm khóa và giá trị.
- `withMetadataSeparator(...)`: đặt chuỗi phân cách giữa các cặp metadata.
- `withTextTemplate(...)`: định dạng kết hợp chuỗi metadata với phần text của tài liệu.
- `withExcludedEmbedMetadataKeys(...)`: loại các khóa không muốn đưa vào nội dung embedding.
- `withExcludedInferenceMetadataKeys(...)`: loại các khóa không muốn đưa vào nội dung gửi cho mô hình khi suy luận.

Ví dụ cấu hình formatter:

```java
import org.springframework.ai.document.DefaultContentFormatter;

DefaultContentFormatter formatter = DefaultContentFormatter.builder()
    .withMetadataTemplate("%s: %s")
    .withMetadataSeparator("\n")
    .withTextTemplate("%s\n\n%s")
    .withExcludedEmbedMetadataKeys(
        "chunk_id", "tenant_id", "internal_id"
    )
    .withExcludedInferenceMetadataKeys(
        "internal_id", "embedding_profile"
    )
    .build();
```

Trong các template trên, `%s` là placeholder theo thứ tự tham số của `String.format`: template metadata nhận khóa rồi giá trị; template text nhận chuỗi metadata đã ghép rồi phần text. Với cấu hình này, mỗi metadata được trình bày thành một dòng `key: value`, các dòng cách nhau bằng newline và phần nội dung chính nằm sau một dòng trống.

Nếu không cần tùy biến, có thể dùng `DefaultContentFormatter.defaultConfig()`. Khi thay template, cần kiểm tra chuỗi đầu ra thực tế để chắc chắn cả metadata lẫn nội dung chính đều được giữ lại theo đúng thứ tự mong muốn.

## 3. MetadataMode điều khiển metadata nào được đưa vào

`MetadataMode` là enum trong package `org.springframework.ai.document`. Nó xác định cách formatter lọc metadata trước khi tạo chuỗi đầu ra. Các giá trị gồm:

| Chế độ | Cách xử lý metadata | Trường hợp sử dụng |
|---|---|---|
| `EMBED` | Đưa metadata vào biểu diễn embedding, trừ các khóa nằm trong danh sách loại trừ dành cho embedding | Tạo vector có ngữ cảnh từ tiêu đề, chủ đề hoặc loại tài liệu |
| `INFERENCE` | Đưa metadata vào biểu diễn phục vụ suy luận, trừ các khóa loại trừ dành cho inference | Trình bày nguồn, tiêu đề hoặc thông tin liên quan trong ngữ cảnh gửi LLM |
| `ALL` | Bao gồm toàn bộ metadata theo formatter | Kiểm tra hoặc tạo biểu diễn nội bộ khi thực sự cần mọi trường |
| `NONE` | Không đưa metadata vào chuỗi; chỉ còn nội dung chính theo text template | Khi muốn embedding chỉ dựa trên nội dung văn bản |

Ví dụ, nếu metadata có `title`, `department`, `chunk_id` và `tenant_id`, formatter có thể cho phép `title` và `department` tham gia embedding, trong khi loại `chunk_id` và `tenant_id`. Những trường bị loại khỏi chuỗi embedding vẫn có thể nằm trong metadata của `Document` để `VectorStore` sử dụng cho filter hoặc truy vết.

`MetadataMode` là lựa chọn về cách tạo nội dung gửi tới mô hình. Nó không phải cơ chế phân quyền và không thay thế điều kiện lọc tenant ở phía truy vấn. Nếu một người dùng chỉ được xem tài liệu của phòng ban mình, ứng dụng vẫn phải xác thực và áp dụng metadata filter đáng tin cậy khi tìm kiếm.

## 4. Xem trước nội dung sau khi định dạng

`Document` cung cấp các phương thức `getFormattedContent(...)` để lấy chuỗi sau định dạng. Có thể dùng formatter tùy chỉnh trực tiếp hoặc gắn formatter vào document.

```java
import org.springframework.ai.document.Document;
import org.springframework.ai.document.MetadataMode;

document.setContentFormatter(formatter);

String embeddingText = document.getFormattedContent(MetadataMode.EMBED);
String inferenceText = document.getFormattedContent(MetadataMode.INFERENCE);

System.out.println("Embedding input:\n" + embeddingText);
System.out.println("Inference context:\n" + inferenceText);
```

Nếu muốn kiểm tra một formatter mà không thay formatter gắn với document, có thể truyền formatter vào helper:

```java
String preview = document.getFormattedContent(
    formatter,
    MetadataMode.EMBED
);
```

Lưu ý: `document.getFormattedContent()` không truyền mode sẽ dùng `MetadataMode.ALL`, tức đưa toàn bộ metadata vào biểu diễn. Khi nội dung được gửi tới embedding provider hoặc LLM bên ngoài, nên chọn mode tường minh để tránh vô tình đưa các trường nội bộ vào request.

Giả sử formatter không loại `title` và `department`, nhưng loại `chunk_id` và `tenant_id` khi embedding. Chuỗi đầu ra có thể có dạng:

```text
title: Chính sách nghỉ phép
source: hr/leave-policy.pdf
department: hr
page: 7

Nhân viên gửi yêu cầu nghỉ phép cho quản lý trực tiếp.
```

Ví dụ đầu ra trên minh họa cấu trúc; thứ tự metadata phụ thuộc thứ tự dữ liệu được formatter xử lý và template đang cấu hình. Hãy xem trước nội dung thực tế trong môi trường phát triển, đặc biệt khi metadata được lấy từ nhiều nguồn hoặc có giá trị do người dùng cung cấp.

## 5. Đưa ContentFormatter vào luồng embedding của VectorStore

Khi gọi `VectorStore.add(documents)`, vector store yêu cầu `EmbeddingModel` tạo vector cho các `Document` rồi lưu vector cùng tài liệu và metadata. Với những embedding model hỗ trợ `MetadataMode`, model có thể định dạng nội dung tài liệu trước khi gửi tới provider.

Ví dụ với tích hợp OpenAI trong Spring Boot:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        model: text-embedding-3-small
        metadata-mode: EMBED
```

`metadata-mode: EMBED` yêu cầu tích hợp sử dụng chế độ metadata dành cho embedding. Ứng dụng có thể gắn formatter tùy chỉnh vào từng `Document`, xem trước nội dung rồi thêm document vào vector store:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DefaultContentFormatter;
import org.springframework.ai.vectorstore.VectorStore;

DefaultContentFormatter formatter = DefaultContentFormatter.builder()
    .withMetadataTemplate("%s: %s")
    .withMetadataSeparator("\n")
    .withTextTemplate("%s\n\n%s")
    .withExcludedEmbedMetadataKeys("chunk_id", "tenant_id")
    .build();

Document document = Document.builder()
    .id("leave-policy-0007")
    .text("Nhân viên gửi yêu cầu nghỉ phép cho quản lý trực tiếp.")
    .metadata("title", "Chính sách nghỉ phép")
    .metadata("department", "hr")
    .metadata("chunk_id", "leave-policy-0007")
    .metadata("tenant_id", "internal")
    .build();

document.setContentFormatter(formatter);
String preview = document.getFormattedContent(
    org.springframework.ai.document.MetadataMode.EMBED
);

// vectorStore là bean đã được cấu hình với EmbeddingModel tương ứng.
vectorStore.add(List.of(document));
```

Trong luồng này, `preview` giúp kiểm tra chuỗi dự kiến. `vectorStore.add(...)` vẫn nhận `Document` gốc với metadata của nó; embedding model hỗ trợ metadata mode sẽ lấy nội dung theo `getEmbeddingContent(Document)` và formatter gắn với document. Vì vậy, `chunk_id` và `tenant_id` vẫn có thể được lưu làm metadata dù không xuất hiện trong chuỗi gửi tới embedding provider.

Tên property, cơ chế auto-configuration và khả năng hỗ trợ `MetadataMode` phụ thuộc phiên bản Spring AI cùng provider. Cần kiểm tra đúng integration mà ứng dụng đang dùng, vì không phải mọi `EmbeddingModel` đều hỗ trợ định dạng metadata giống nhau.

## 6. Metadata cho embedding và metadata cho inference

Một metadata hữu ích cho embedding chưa chắc hữu ích khi đưa nội dung truy xuất vào prompt. Ví dụ:

- `title`, `section`, `product_category` có thể giúp vector biểu diễn chủ đề và ngữ cảnh tốt hơn.
- `source_uri`, `page_number` có thể hữu ích khi hiển thị nguồn hoặc tạo trích dẫn sau khi truy xuất.
- `chunk_id`, `internal_id`, `tenant_id` thường cần cho quản lý, truy vấn hoặc phân quyền; không nhất thiết giúp mô hình hiểu ý nghĩa nội dung.
- `embedding_profile`, `vector_dimensions`, `ingested_at` thường phục vụ vận hành và kiểm toán; thường không cần gửi vào embedding hoặc prompt.

Vì vậy, `withExcludedEmbedMetadataKeys(...)` và `withExcludedInferenceMetadataKeys(...)` cho phép định nghĩa hai chính sách độc lập. Có thể một trường được giữ trong chuỗi embedding nhưng bị loại khỏi prompt, hoặc ngược lại, tùy mục tiêu ứng dụng.

Ví dụ cấu hình hai danh sách loại trừ:

```java
DefaultContentFormatter formatter = DefaultContentFormatter.builder()
    .withExcludedEmbedMetadataKeys(
        "chunk_id", "tenant_id", "source_uri", "ingested_at"
    )
    .withExcludedInferenceMetadataKeys(
        "chunk_id", "tenant_id", "embedding_profile", "vector_dimensions"
    )
    .build();
```

Danh sách trên chỉ minh họa. Nếu ứng dụng cần hiển thị nguồn tài liệu, có thể giữ `source_uri` trong nội dung inference hoặc trả về nó như metadata riêng để lớp trình bày tạo liên kết. Không nên nhúng mọi trường vào prompt chỉ vì chúng tồn tại trong metadata.

## 7. MetadataMode không thay thế metadata filter

Có hai thao tác khác nhau thường bị nhầm lẫn:

1. **Định dạng nội dung:** `ContentFormatter` và `MetadataMode` quyết định metadata nào được chuyển thành văn bản gửi tới embedding model hoặc LLM.
2. **Lọc kết quả:** metadata filter của `VectorStore` giới hạn tập tài liệu có thể được tìm kiếm dựa trên các trường metadata đã lưu.

Ví dụ, `tenant_id` có thể bị loại khỏi nội dung embedding để tránh làm vector bị chi phối bởi mã định danh tenant. Tuy nhiên, trường `tenant_id` vẫn cần được lưu và dùng trong điều kiện lọc khi truy vấn để tách dữ liệu giữa các tenant. Không được bỏ filter truy vấn với lý do đã loại metadata đó khỏi embedding.

Tương tự, `source_uri` có thể không cần tham gia vector nhưng vẫn cần để hiển thị nguồn. Hãy quyết định riêng trường nào tham gia embedding, trường nào tham gia inference và trường nào được giữ làm metadata để filter hoặc trình bày.

## 8. Chọn metadata có ích cho chất lượng embedding

Việc thêm metadata có thể cải thiện khả năng phân biệt nội dung, nhưng cũng làm tăng số token đầu vào và có thể đưa nhiễu vào vector. Trước khi đưa một trường vào embedding, hãy tự hỏi:

- Giá trị này có giúp xác định chủ đề hoặc ngữ cảnh của đoạn văn không?
- Nó có ổn định giữa các lần nạp lại dữ liệu không?
- Nó có trùng lặp với nội dung text đã có không?
- Giá trị có thể rất dài, thay đổi thường xuyên hoặc chứa mã ngẫu nhiên không?
- Có dữ liệu bí mật, dữ liệu cá nhân hoặc thông tin không nên gửi ra provider không?
- Việc đưa trường này vào embedding có làm tăng khả năng tìm đúng tài liệu trong tập đánh giá không?

Metadata như tiêu đề, tên mục hoặc loại sản phẩm thường có thể cung cấp ngữ cảnh hữu ích. Các trường như ID ngẫu nhiên, timestamp, đường dẫn kỹ thuật hoặc tenant key thường phù hợp hơn với filter và provenance. Không nên giả định một trường có ích chỉ vì nó có tên mô tả rõ ràng.

Đối với metadata do người dùng hoặc nguồn bên ngoài cung cấp, cần kiểm tra kiểu dữ liệu, độ dài và nội dung. `ContentFormatter` chỉ định dạng dữ liệu; nó không xác thực nguồn gốc, làm sạch dữ liệu độc hại hay bảo vệ khỏi prompt injection. Nếu metadata được đưa vào ngữ cảnh LLM, hãy xem nó như dữ liệu không đáng tin cậy và xử lý theo chính sách của ứng dụng.

## 9. Tác động đến token và chi phí

Embedding provider tính giới hạn hoặc chi phí theo lượng input, thường dựa trên token. Khi thêm metadata vào văn bản embedding, tổng input của mỗi chunk tăng lên. Điều này có thể:

- Tăng chi phí tạo embedding khi nạp dữ liệu và khi cập nhật tài liệu.
- Làm một số batch vượt giới hạn token hoặc kích thước request.
- Làm giảm tỷ lệ nội dung chính trong một cửa sổ token cố định.
- Tạo ra vector nhấn mạnh metadata lặp lại thay vì nội dung có ý nghĩa.

Hãy đo số token trước và sau khi định dạng, kiểm tra giới hạn batch của provider và đánh giá chất lượng truy xuất. Nếu nhiều chunk của cùng một tài liệu đều lặp lại metadata dài như mô tả toàn bộ nguồn, hãy cân nhắc chỉ đưa các trường ngắn và có ích vào embedding.

## 10. Lưu ý tương thích theo phiên bản Spring AI

API `ContentFormatter`, `DefaultContentFormatter` và `MetadataMode` đã có trong các nhánh Spring AI 1.x và 2.x, nhưng hành vi của đường gọi embedding theo batch và cách tích hợp provider có thể thay đổi giữa các phiên bản.

Đường `VectorStore.add(List<Document>)` thường dùng phương thức embedding theo batch. Ở một bản milestone sớm của Spring AI 2.0, đã có vấn đề khiến đường batch lấy trực tiếp `Document.getText()` và bỏ qua `MetadataMode`, trong khi đường embedding một `Document` lại định dạng metadata. API Spring AI hiện tại mô tả `EmbeddingModel.getEmbeddingContent(Document)` là điểm trích xuất nội dung và xác nhận đường batch mà vector store sử dụng gọi phương thức này. Khi dùng bản cũ hoặc một embedding provider tùy chỉnh, cần kiểm tra implementation có thực sự dùng `getEmbeddingContent(Document)` hay không.

Có thể kiểm tra bằng một tài liệu thử có text dễ nhận biết và metadata như `title=TEST_TITLE`. Ghi nhận chuỗi đầu vào thực tế được gửi tới embedding provider khi gọi riêng `embed(document)` và khi gọi `vectorStore.add(...)`. Hai đường đi cần tuân theo cùng chính sách định dạng nếu ứng dụng kỳ vọng kết quả nhất quán.

Ngoài ra, nếu tự viết `EmbeddingModel`, hãy triển khai `getEmbeddingContent(Document)` theo chính sách metadata của model và bảo đảm phương thức embedding theo batch dùng kết quả đó. Không chỉ kiểm tra trường hợp gọi đơn lẻ.

## 11. Quy trình kiểm tra formatter

Trước khi đưa formatter vào pipeline, có thể thực hiện các bước sau:

1. Tạo một `Document` mẫu có text, metadata hữu ích và một số trường cần loại trừ.
2. Gọi `getFormattedContent(MetadataMode.EMBED)` để xem chuỗi dành cho embedding.
3. Gọi `getFormattedContent(MetadataMode.INFERENCE)` để xem chuỗi dành cho prompt.
4. Xác nhận các trường bị loại khỏi chuỗi vẫn có trong `Document.getMetadata()` khi ứng dụng cần lưu hoặc filter.
5. Thử `VectorStore.add(...)` và xác nhận embedding provider nhận đúng chuỗi đã định dạng.
6. Thử truy vấn với metadata filter để chắc chắn việc loại trường khỏi embedding không làm mất khả năng lọc.
7. Đo token, độ trễ và chất lượng truy xuất trước/sau khi thay đổi template hoặc danh sách loại trừ.

Những lỗi thường gặp gồm cấu hình nhầm `MetadataMode`, dùng sai danh sách excluded keys, template làm rơi phần text, thêm metadata quá dài, hoặc nghĩ rằng metadata bị loại khỏi embedding cũng bị xóa khỏi vector store. Hãy kiểm tra cả chuỗi đầu vào mô hình và metadata được lưu để xác định chính xác vấn đề nằm ở bước nào.

## 12. Kết luận

`ContentFormatter` chuyển `Document` thành chuỗi văn bản phù hợp cho AI; `DefaultContentFormatter` cung cấp template, separator và danh sách metadata loại trừ; `MetadataMode` chọn metadata được đưa vào nội dung embedding hoặc inference. Khi tích hợp với Spring AI `EmbeddingModel` và `VectorStore`, cần kiểm tra đường gọi theo batch để bảo đảm formatter được áp dụng nhất quán. Hãy chọn metadata dựa trên giá trị ngữ nghĩa, giữ riêng các trường phục vụ filter và provenance, đồng thời kiểm soát token, dữ liệu nhạy cảm và chất lượng truy xuất.

## Tài liệu tham khảo chính thức

- [Spring AI Document API — ContentFormatter](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/ContentFormatter.html)
- [Spring AI Document API — DefaultContentFormatter](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/DefaultContentFormatter.html)
- [Spring AI Document API — MetadataMode](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/MetadataMode.html)
- [Spring AI Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring AI OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html)
- [Spring AI issue #5442 — MetadataMode in batched embedding path](https://github.com/spring-projects/spring-ai/issues/5442)

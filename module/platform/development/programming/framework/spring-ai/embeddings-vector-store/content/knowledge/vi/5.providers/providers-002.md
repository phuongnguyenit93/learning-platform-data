# Dùng dịch vụ embeddings từ xa qua các tích hợp Spring AI được hỗ trợ

Spring AI cung cấp abstraction `EmbeddingModel` để ứng dụng tạo vector từ văn bản mà không phải phụ thuộc trực tiếp vào API riêng của từng nhà cung cấp. Khi sử dụng dịch vụ embeddings từ xa, ứng dụng gửi nội dung đến API của nhà cung cấp như OpenAI, Google hoặc Amazon Bedrock, nhận vector trả về rồi chuyển vector cho `VectorStore` lưu trữ và tìm kiếm.

Trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, việc chọn provider ảnh hưởng đến chất lượng truy xuất, ngôn ngữ được hỗ trợ, số chiều vector, giới hạn đầu vào, độ trễ, chi phí và yêu cầu quản trị dữ liệu. Spring AI giúp thay thế implementation thông qua interface chung, nhưng mỗi provider vẫn có đặc điểm cấu hình và hành vi riêng cần được kiểm tra.

## 1. Luồng gọi một dịch vụ embedding từ xa

Một tích hợp provider thường gồm bốn phần:

1. **Starter hoặc thư viện provider:** thêm implementation của Spring AI vào classpath.
2. **Thông tin kết nối:** API key, endpoint, project, region hoặc thông tin xác thực của cloud.
3. **Tùy chọn mô hình:** model ID, số chiều, kiểu tác vụ, cách xử lý metadata và giới hạn request.
4. **`EmbeddingModel`:** bean được Spring Boot auto-configure hoặc được ứng dụng khởi tạo thủ công. Bean này thực hiện lời gọi API và chuyển kết quả về kiểu dữ liệu chung của Spring AI.

```mermaid
flowchart LR
    A["Ứng dụng Spring Boot"] --> B["EmbeddingModel"]
    B -->|"HTTPS + credentials"| C["Dịch vụ embeddings từ xa"]
    C -->|"Vector + metadata phản hồi"| B
    B --> D["VectorStore"]
    D --> E[("Kho vector")]
```

Ứng dụng có thể gọi `EmbeddingModel` trực tiếp để tạo vector. Trong luồng làm việc với `VectorStore`, vector store thường gọi `EmbeddingModel` để tạo embedding khi thêm tài liệu và khi nhận câu truy vấn. Nhờ vậy, phần xử lý tài liệu có thể phụ thuộc vào `VectorStore` và `EmbeddingModel` thay vì tự gọi HTTP API của từng hãng.

Ví dụ gọi abstraction chung:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Service;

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
```

`embed(String)` trả về vector số thực. Khi cần xử lý nhiều nội dung cùng lúc hoặc cần metadata phản hồi, có thể dùng `embedForResponse`, `EmbeddingRequest` và `EmbeddingResponse` theo API của phiên bản Spring AI đang sử dụng. Khả năng batch thực tế phụ thuộc vào implementation và giới hạn API của provider.

## 2. Các tích hợp dịch vụ từ xa thường dùng

Spring AI 2.1.x có các tích hợp embedding cho nhiều nền tảng. Bảng dưới đây nêu những lựa chọn tiêu biểu; danh sách starter, model ID và tính năng có thể thay đổi theo phiên bản.

| Provider / dịch vụ | Starter thường dùng | Đặc điểm cần xem xét |
|---|---|---|
| OpenAI | `spring-ai-starter-model-openai` | API key; các model embedding như `text-embedding-3-small` và `text-embedding-3-large`; có tùy chọn số chiều với dòng model hỗ trợ |
| Google GenAI (Gemini Developer API) | `spring-ai-starter-model-google-genai-embedding` | API key; cấu hình task type cho truy xuất tài liệu, truy vấn và các tác vụ khác; có model đa ngôn ngữ |
| Google Vertex AI | `spring-ai-starter-model-vertex-ai-embedding` | Google Cloud project, region và credentials; phù hợp khi quản trị model qua Google Cloud |
| Amazon Bedrock – Cohere | `spring-ai-starter-model-bedrock` | Dùng AWS credentials và region; có model multilingual; phân biệt loại input cho document và query |
| Amazon Bedrock – Titan | `spring-ai-starter-model-bedrock` | Dùng AWS credentials và region; có các model Titan text/image; một số implementation không hỗ trợ batch embedding |
| Mistral AI | `spring-ai-starter-model-mistral-ai` | API key; `mistral-embed` cho văn bản thông thường và `codestral-embed` cho tìm kiếm mã nguồn |
| Azure OpenAI / Microsoft Foundry | `spring-ai-starter-model-openai` | Dùng tích hợp OpenAI; cấu hình endpoint Azure và deployment tương ứng, không cần module Azure OpenAI riêng trong dòng Spring AI hiện hành |
| Dịch vụ tương thích OpenAI | `spring-ai-starter-model-openai` | Có thể dùng endpoint riêng bằng base URL nếu dịch vụ triển khai đúng API embeddings mà client cần |

Các provider khác có thể xuất hiện trong hệ sinh thái hoặc dưới dạng tích hợp do cộng đồng duy trì. Trước khi chọn, hãy kiểm tra trang Model Providers và trang embedding của đúng phiên bản Spring AI để xác định implementation, starter và trạng thái duy trì.

Ở Spring AI 2.1.x, một số auto-configuration được chọn bằng property cấp cao như `spring.ai.model.embedding` hoặc `spring.ai.model.embedding.text`. Ví dụ OpenAI dùng giá trị `openai`, Mistral dùng `mistral`, Bedrock dùng `bedrock-cohere` hoặc `bedrock-titan`, còn Google GenAI và Vertex AI dùng property `.text` với giá trị tương ứng. Hãy xem property của đúng provider và phiên bản; không suy ra tên property chỉ từ tên starter. Nếu cần đồng thời nhiều implementation cùng loại, hãy kiểm tra điều kiện auto-configuration và cân nhắc khai báo các bean riêng có tên rõ ràng.

## 3. Tích hợp OpenAI Embeddings

OpenAI cung cấp embedding model cho tìm kiếm ngữ nghĩa và các tác vụ so sánh văn bản. Spring AI hỗ trợ auto-configuration qua starter OpenAI.

Thêm dependency Maven, sau khi đã import Spring AI BOM:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
```

Cấu hình `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        model: text-embedding-3-small
        dimensions: 1536
        metadata-mode: EMBED
```

Các thuộc tính quan trọng:

- `spring.ai.openai.api-key`: API key dùng để xác thực. Có thể đặt key riêng cho embedding bằng `spring.ai.openai.embedding.api-key`.
- `spring.ai.openai.embedding.model`: model embedding được gọi.
- `spring.ai.openai.embedding.dimensions`: số chiều đầu ra, chỉ áp dụng cho các model hỗ trợ tham số này, chẳng hạn dòng `text-embedding-3`.
- `spring.ai.openai.embedding.metadata-mode`: xác định cách trích xuất nội dung `Document` trước khi gửi đi. `EMBED` là chế độ mặc định trong tài liệu Spring AI.
- `spring.ai.openai.embedding.base-url`: ghi đè endpoint riêng cho embedding nếu chat và embedding sử dụng endpoint khác nhau.

Không được giả định mọi model OpenAI có cùng số chiều. Nếu chọn `text-embedding-3-small` và yêu cầu 1.536 chiều như ví dụ, cấu hình cột vector của kho lưu trữ cũng phải tương thích với 1.536 chiều đó. Khi thay model hoặc dimensions, cần lập kế hoạch tái tạo embedding cho dữ liệu đã lập chỉ mục.

Ví dụ service sử dụng OpenAI không cần biết provider cụ thể:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIndexer {

    private final EmbeddingModel embeddingModel;
    private final VectorStore vectorStore;

    public KnowledgeIndexer(
            EmbeddingModel embeddingModel,
            VectorStore vectorStore) {
        this.embeddingModel = embeddingModel;
        this.vectorStore = vectorStore;
    }

    public void index(String text) {
        Document document = new Document(text);
        vectorStore.add(List.of(document));
    }

    public float[] previewEmbedding(String text) {
        return embeddingModel.embed(text);
    }
}
```

`VectorStore` sử dụng `EmbeddingModel` đã được cấu hình để tạo vector cho tài liệu và câu truy vấn. Ví dụ trên giả định ứng dụng chỉ có một bean `EmbeddingModel` và một bean `VectorStore` phù hợp.

## 4. Tích hợp Google GenAI và Vertex AI

Google có hai hướng tích hợp phổ biến trong Spring AI:

- **Google GenAI API:** có thể xác thực bằng API key của Gemini Developer API. Phù hợp cho thử nghiệm hoặc ứng dụng sử dụng API key.
- **Vertex AI:** sử dụng project, region và thông tin xác thực Google Cloud. Phù hợp khi tổ chức quản lý quyền truy cập và tài nguyên AI trên Google Cloud.

### Google GenAI qua API key

Thêm starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-google-genai-embedding</artifactId>
</dependency>
```

Cấu hình:

```yaml
spring:
  ai:
    google:
      genai:
        embedding:
          api-key: ${GOOGLE_API_KEY}
          text:
            model: text-embedding-004
            task-type: RETRIEVAL_DOCUMENT
            dimensions: 768
```

`task-type` mô tả mục đích sử dụng embedding. Các giá trị được hỗ trợ có thể gồm `RETRIEVAL_DOCUMENT`, `RETRIEVAL_QUERY`, `SEMANTIC_SIMILARITY`, `CLASSIFICATION`, `CLUSTERING`, `QUESTION_ANSWERING` và `FACT_VERIFICATION`. Hãy chọn đúng loại tác vụ theo tài liệu provider và kiểm tra khả năng cấu hình riêng cho tài liệu với câu truy vấn trong luồng `VectorStore`.

Model `text-multilingual-embedding-002` là một lựa chọn cần đánh giá khi dữ liệu có nhiều ngôn ngữ. Đừng kết luận model phù hợp tiếng Việt chỉ dựa trên tên multilingual; hãy kiểm thử bằng tập câu hỏi và tài liệu tiếng Việt của ứng dụng.

### Google Vertex AI

Thêm starter riêng:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-vertex-ai-embedding</artifactId>
</dependency>
```

Cấu hình project và region:

```yaml
spring:
  ai:
    vertex:
      ai:
        embedding:
          project-id: ${GOOGLE_CLOUD_PROJECT}
          location: ${GOOGLE_CLOUD_LOCATION}
          text:
            model: text-embedding-004
            task-type: RETRIEVAL_DOCUMENT
            output-dimensionality: 768
```

Ứng dụng cần được xác thực bằng Google Cloud credentials có quyền gọi Vertex AI. Trong môi trường phát triển có thể dùng Application Default Credentials. Trên môi trường triển khai, ưu tiên cơ chế danh tính dịch vụ phù hợp với nền tảng chạy ứng dụng; tránh đóng gói file service account chứa khóa riêng vào image hoặc repository.

Google GenAI API và Vertex AI có một số khái niệm model/task tương tự nhưng dùng starter và cấu hình kết nối khác nhau. Không sao chép nguyên property của một tích hợp sang tích hợp còn lại.

## 5. Tích hợp Amazon Bedrock: Cohere và Titan

Amazon Bedrock cho phép gọi các model embedding được cung cấp qua AWS. Spring AI dùng starter Bedrock và cho phép chọn model embedding bằng property cấp cao.

Thêm dependency:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-bedrock</artifactId>
</dependency>
```

### Cohere multilingual embeddings

Ví dụ cấu hình:

```yaml
spring:
  ai:
    model:
      embedding: bedrock-cohere
    bedrock:
      aws:
        region: ${AWS_REGION:ap-southeast-1}
      cohere:
        embedding:
          model: cohere.embed-multilingual-v3
          input-type: SEARCH_DOCUMENT
```

Spring AI có thể lấy credentials từ AWS credential provider chain, ví dụ profile cục bộ hoặc IAM role gắn với workload. Nếu môi trường cần dùng credentials tường minh, cấu hình chúng qua cơ chế quản lý secret được tổ chức chấp thuận. Không lưu access key và secret key trực tiếp trong `application.yml` đã commit.

Cohere hỗ trợ phân biệt loại văn bản đầu vào. Khi lập chỉ mục tài liệu, model có thể dùng `SEARCH_DOCUMENT`; khi embedding câu truy vấn, có thể cần `SEARCH_QUERY`. Đây là đặc điểm quan trọng của model retrieval: vector tài liệu và vector truy vấn phải được tạo theo cách tương thích mà nhà cung cấp quy định. Nếu tích hợp `VectorStore` không cho phép truyền hai loại options khác nhau cho hai giai đoạn, cần kiểm tra khả năng của implementation hoặc thiết kế adapter riêng.

### Amazon Titan embeddings

Titan được gọi qua cùng starter Bedrock nhưng chọn model khác:

```yaml
spring:
  ai:
    model:
      embedding: bedrock-titan
    bedrock:
      aws:
        region: ${AWS_REGION:ap-southeast-1}
      titan:
        embedding:
          model: amazon.titan-embed-text-v2:0
```

Một số model Titan có thể hỗ trợ loại nội dung khác nhau, gồm text hoặc image tùy model. Tài liệu Spring AI nêu rõ implementation Titan hiện hành không hỗ trợ batch embedding; điều này ảnh hưởng đến tốc độ nạp nhiều tài liệu và cách thiết kế hàng đợi. Hãy kiểm tra model ID, kiểu input và khả năng batch của model cụ thể trước khi triển khai.

`spring.ai.model.embedding` là property chọn implementation Bedrock trong ví dụ trên. Giá trị `bedrock-cohere` và `bedrock-titan` tương ứng với hai model integration khác nhau; không bật đồng thời bằng cách đặt hai giá trị cho cùng một property. Nếu cần sử dụng cả hai trong cùng ứng dụng, phải cấu hình các implementation thành bean riêng và inject có định danh rõ ràng.

## 6. Tích hợp Mistral AI

Spring AI cung cấp starter Mistral AI và cấu hình bằng API key. Hai model được tài liệu Mistral AI nêu bật là:

- `mistral-embed`: embedding tổng quát cho tài liệu và văn bản tự nhiên, vector 1.024 chiều.
- `codestral-embed`: tối ưu cho code search và nội dung mã nguồn, vector 1.536 chiều.

Thêm dependency:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-mistral-ai</artifactId>
</dependency>
```

Cấu hình văn bản thông thường:

```yaml
spring:
  ai:
    mistralai:
      api-key: ${MISTRALAI_API_KEY}
      embedding:
        model: mistral-embed
```

Nếu xây dựng hệ thống tìm kiếm code, có thể đánh giá `codestral-embed`:

```yaml
spring:
  ai:
    mistralai:
      api-key: ${MISTRALAI_API_KEY}
      embedding:
        model: codestral-embed
```

Hai model tạo vector có số chiều khác nhau. Nếu chuyển một kho từ `mistral-embed` sang `codestral-embed`, cần tạo lại embedding và cập nhật cấu hình vector store. Không trộn vector từ hai model trong cùng một chỉ mục nếu chúng không cùng không gian embedding.

## 7. Dùng Azure OpenAI và endpoint tương thích OpenAI

Trong dòng Spring AI hiện hành, các model OpenAI được triển khai trên Azure/Microsoft Foundry được truy cập qua module OpenAI. Không còn module Azure OpenAI riêng trong dòng tích hợp này. Ứng dụng cần cấu hình endpoint, thông tin xác thực và tên deployment theo hướng dẫn của Azure cùng cấu hình OpenAI Embeddings của Spring AI.

Với dịch vụ bên thứ ba hoặc máy chủ suy luận có API tương thích OpenAI, có thể dùng OpenAI starter nếu endpoint thực sự hỗ trợ API embeddings theo định dạng mà client Spring AI sử dụng. Ví dụ cấu hình endpoint riêng:

```yaml
spring:
  ai:
    openai:
      embedding:
        base-url: ${EMBEDDING_API_BASE_URL}
        api-key: ${EMBEDDING_API_KEY}
        model: ${EMBEDDING_MODEL_NAME}
```

`base-url` phải là endpoint gốc theo yêu cầu của client, không tùy ý thêm đường dẫn `/embeddings` nếu thư viện tự nối path. Một endpoint tương thích OpenAI cho chat chưa chắc đã hỗ trợ embeddings. Cần xác nhận server có route embedding, tên model hợp lệ, định dạng request/response, cách xác thực và giới hạn đầu vào.

Các property `spring.ai.openai.embedding.base-url` và `spring.ai.openai.embedding.api-key` có thể ghi đè cấu hình OpenAI dùng chung. Cách này hữu ích khi chat model và embedding model sử dụng hai endpoint hoặc hai tài khoản khác nhau.

## 8. Chọn provider theo yêu cầu của hệ thống

Không nên chọn provider chỉ theo số chiều vector hoặc kết quả một vài câu hỏi thử. Hãy lập một tập đánh giá đại diện cho dữ liệu thực tế, sau đó so sánh các model trên cùng quy trình chunking và cùng tiêu chí.

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Ngôn ngữ | Model có truy xuất tốt với tiếng Việt, tiếng Anh và thuật ngữ pha trộn không? |
| Chất lượng | Recall@k, MRR hoặc nDCG trên tập truy vấn kiểm thử đạt mức nào? |
| Kích thước vector | Số chiều có phù hợp với giới hạn và chi phí lưu trữ của vector database không? |
| Ngữ cảnh đầu vào | Giới hạn token mỗi input và khả năng xử lý chunk dài ra sao? |
| Batch | API có nhận nhiều input trong một request không; giới hạn số item và token là bao nhiêu? |
| Độ trễ | Thời gian phản hồi p50/p95 khi tải bình thường và tải cao? |
| Chi phí | Giá theo token/request, quota, giới hạn tốc độ và chi phí retry? |
| Khu vực dữ liệu | Request được xử lý ở region nào; có đáp ứng yêu cầu lưu trú và xử lý dữ liệu không? |
| Vận hành | Cơ chế xác thực, IAM, rotation credentials, SLA và hỗ trợ sự cố như thế nào? |
| Khả năng thay thế | Có thể đổi model và tái lập chỉ mục với thời gian downtime chấp nhận được không? |

Đối với nội dung tiếng Việt, nên tạo các cặp câu hỏi và đoạn tài liệu có cách diễn đạt khác nhau. Ví dụ, tài liệu có cụm “đăng ký tài khoản” nhưng truy vấn dùng “tạo user mới”; tập đánh giá cần kiểm tra model có xếp đúng đoạn tài liệu lên đầu hay không. Thêm cả truy vấn không có kết quả phù hợp để kiểm tra hệ thống không trả về các đoạn chỉ có điểm gần tương đối.

Các metric hữu ích gồm:

- **Recall@k:** trong top-k kết quả có bao nhiêu tài liệu liên quan đã được tìm thấy.
- **MRR:** thứ hạng trung bình của kết quả liên quan đầu tiên.
- **nDCG:** đánh giá chất lượng thứ hạng khi có nhiều mức độ liên quan.
- **Latency và cost per query:** đo thời gian và chi phí cho một truy vấn ở tải thực tế.

Điểm tương đồng do provider trả về không phải xác suất đúng. Cần đánh giá kết quả truy xuất bằng nhãn liên quan và kiểm tra chất lượng câu trả lời ở tầng ứng dụng nếu hệ thống dùng RAG.

## 9. Quản lý model, dimensions và vòng đời chỉ mục

Một kho vector phải lưu thông tin về model và cấu hình embedding đã dùng để tạo vector. Ít nhất nên ghi nhận:

- Provider và model ID.
- Số chiều vector.
- Phiên bản hoặc ngày thay đổi cấu hình.
- Kiểu tác vụ/input type nếu provider có phân biệt document và query.
- Cấu hình metadata mode và quy tắc chuẩn hóa văn bản.

Khi đổi provider, model, task type hoặc cách tiền xử lý, hãy xem đó là một phiên bản embedding mới. Các vector cũ có thể không còn tương thích về không gian biểu diễn, ngay cả khi hai model có cùng số chiều. Quy trình chuyển đổi thường gồm tạo chỉ mục mới, embedding lại tài liệu, kiểm thử truy xuất, chuyển traffic và sau đó mới dọn chỉ mục cũ.

Không nên thay model production bằng một property mới rồi tiếp tục truy vấn trên vector cũ mà không đánh giá. Nếu model mới có số chiều khác, vector database có thể từ chối insert/query hoặc cần schema mới. Nếu số chiều giống nhau, phép toán vẫn chạy nhưng kết quả tìm kiếm có thể sai về mặt ngữ nghĩa vì vector thuộc hai không gian khác nhau.

Với hệ thống có nhiều provider, hãy gắn mỗi `VectorStore` với một `EmbeddingModel` cụ thể và đặt tên bean rõ ràng. Dùng `@Qualifier` để tránh inject nhầm model. Mỗi chỉ mục cần duy trì cùng một quy ước embedding từ lúc nạp dữ liệu đến lúc truy vấn.

## 10. Vận hành an toàn và kiểm soát chi phí

Vì mỗi lần embedding từ xa tạo một request mạng, cần thiết kế cách gọi phù hợp với giới hạn dịch vụ:

- **Bảo vệ credentials:** lấy API key từ environment hoặc secret manager, giới hạn quyền và rotation định kỳ. Không commit key vào Git, log hoặc exception message.
- **Batch theo giới hạn provider:** gộp nhiều chunk trong một request nếu model hỗ trợ, nhưng phải tuân thủ giới hạn item, token và kích thước payload.
- **Retry có kiểm soát:** retry lỗi tạm thời như timeout hoặc HTTP 429 theo exponential backoff và jitter. Không retry vô hạn hoặc retry mọi lỗi 4xx như sai API key, sai model ID hay input không hợp lệ.
- **Timeout và concurrency:** đặt timeout, giới hạn số request đồng thời và dùng queue cho tác vụ indexing lớn để tránh làm nghẽn ứng dụng.
- **Cache có phiên bản:** có thể cache embedding theo nội dung đã chuẩn hóa, model ID và cấu hình embedding. Khi đổi model hoặc preprocessing, phải thay cache key.
- **Quan sát chi phí:** đo số input, token, batch size, retry, latency, lỗi theo provider và chi phí ước tính. Không ghi nội dung nhạy cảm của tài liệu vào log chỉ để debug.
- **Bảo vệ dữ liệu:** xác định dữ liệu nào được phép gửi đến nhà cung cấp bên ngoài, region xử lý, chính sách retention và điều khoản dịch vụ trước khi lập chỉ mục dữ liệu nội bộ.

Spring AI có cấu hình retry chung với các thuộc tính `spring.ai.retry.*`; provider cũng có thể có timeout, retry hoặc connection options riêng. Cần đọc tài liệu của implementation cụ thể để tránh cấu hình chồng lặp giữa retry ở SDK, Spring AI và tầng HTTP. Retry nên dựa trên tính chất lỗi và khả năng request được thực hiện idempotently.

## 11. Ví dụ kiểm tra provider trước khi kết nối VectorStore

Trước khi nạp hàng nghìn tài liệu, hãy gọi thử model với một câu tiếng Việt và kiểm tra vector trả về. Có thể viết một bài kiểm tra tích hợp nhỏ:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class EmbeddingProviderSmokeTest {

    @Autowired
    EmbeddingModel embeddingModel;

    @Test
    void shouldCreateVietnameseEmbedding() {
        float[] vector = embeddingModel.embed(
            "Chính sách cấp quyền truy cập cho nhân viên"
        );

        assertThat(vector).isNotEmpty();
        for (float value : vector) {
            assertThat(Float.isFinite(value)).isTrue();
        }
    }
}
```

Đây là smoke test có gọi dịch vụ thật, vì vậy cần credentials hợp lệ, quyền sử dụng model, kết nối mạng và quota. Khi chạy test trong CI, nên dùng tài khoản/model dành riêng cho kiểm thử và quản lý chi phí phát sinh. Kiểm tra thêm số chiều thực tế và so sánh với cấu hình vector store trước khi ghi dữ liệu.

Sau smoke test, hãy thử lập chỉ mục một nhóm tài liệu nhỏ, truy vấn bằng cách diễn đạt khác với tài liệu gốc và xem kết quả top-k. Chỉ khi chất lượng, chi phí và độ trễ đáp ứng yêu cầu mới mở rộng sang toàn bộ tập dữ liệu.

## Tài liệu tham khảo

- [Spring AI – Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring AI – OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html)
- [Spring AI – Google GenAI Text Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/google-genai-embeddings-text.html)
- [Spring AI – Google Vertex AI Text Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/vertexai-embeddings-text.html)
- [Spring AI – Amazon Bedrock Cohere Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/bedrock-cohere-embedding.html)
- [Spring AI – Amazon Bedrock Titan Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/bedrock-titan-embedding.html)
- [Spring AI – Mistral AI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/mistralai-embeddings.html)
- [Spring AI – Model Providers](https://docs.spring.io/spring-ai/reference/integrations/models/index.html)
- [Spring AI – Azure and Microsoft Foundry](https://docs.spring.io/spring-ai/reference/integrations/models/openai/azure.html)

# Đọc số chiều, thông tin mô hình và mức sử dụng token từ phản hồi

Khi ứng dụng tạo embeddings, vector trả về chỉ là một phần của kết quả. Để vận hành tìm kiếm ngữ nghĩa ổn định và kiểm soát chi phí, ứng dụng còn cần biết vector có bao nhiêu chiều, mô hình nào đã xử lý yêu cầu và nhà cung cấp báo cáo mức sử dụng token ra sao.

Trong Spring AI, **EmbeddingModel** cung cấp API tạo vector. Các phương thức tiện ích như **embed(String)** trả về trực tiếp vector; khi cần đọc thêm thông tin của lần gọi, ứng dụng có thể dùng **embedForResponse(List<String>)** để nhận **EmbeddingResponse**. Phản hồi này chứa danh sách **Embedding** và **EmbeddingResponseMetadata**, nơi có thể đọc tên mô hình cùng dữ liệu usage do provider cung cấp.

Những thông tin này có liên hệ trực tiếp với chất lượng và chi phí của module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**. Số chiều phải khớp với cấu hình lưu trữ vector, tên mô hình giúp truy vết thay đổi embedding, còn token usage hỗ trợ ước tính chi phí khi nạp tài liệu theo lô hoặc xử lý truy vấn.

## 1. Luồng yêu cầu và phản hồi của EmbeddingModel

Ứng dụng gửi văn bản đến **EmbeddingModel**. Spring AI chuyển yêu cầu đến implementation tương ứng với provider đã cấu hình, nhận vector và metadata rồi đóng gói trong **EmbeddingResponse**.

~~~mermaid
flowchart TD
    A["Danh sách văn bản đầu vào"] --> B["EmbeddingModel"]
    B --> C["EmbeddingRequest"]
    C --> D["Provider embedding"]
    D --> E["Vector cho từng văn bản"]
    D --> F["Thông tin model và usage"]
    E --> G["EmbeddingResponse"]
    F --> G
    G --> H["Embedding.getOutput()"]
    G --> I["EmbeddingResponseMetadata"]
    H --> J["Số chiều và dữ liệu vector"]
    I --> K["Model name và token usage"]
~~~

### 1.1. Các cách gọi phổ biến

**EmbeddingModel** có những phương thức phục vụ các nhu cầu khác nhau:

| Phương thức | Kết quả | Khi nên dùng |
|---|---|---|
| **embed(String)** | Một mảng **float[]** | Chỉ cần vector của một văn bản |
| **embed(List<String>)** | Danh sách vector | Cần xử lý nhiều văn bản và không cần metadata phản hồi |
| **embed(Document)** | Một mảng **float[]** | Cần tạo vector từ nội dung của một Document |
| **embedForResponse(List<String>)** | **EmbeddingResponse** | Cần cả vector, thông tin mô hình và usage |
| **call(EmbeddingRequest)** | **EmbeddingResponse** | Cần điều khiển request bằng EmbeddingOptions cụ thể |

Các phương thức **embed(...)** thuận tiện cho luồng nghiệp vụ chỉ cần vector. Tuy nhiên, khi kiểm tra thông tin mô hình hoặc mức sử dụng token, nên dùng phản hồi đầy đủ. Nếu chỉ giữ lại mảng **float[]**, ứng dụng sẽ không còn đối tượng response để đọc metadata của lần gọi đó.

### 1.2. Những thành phần trong EmbeddingResponse

Một **EmbeddingResponse** có danh sách kết quả và metadata chung của phản hồi. Mỗi phần tử **Embedding** tương ứng với một đầu vào trong request batch.

| Thành phần | Thông tin | Cách sử dụng |
|---|---|---|
| **response.getResults()** | Danh sách Embedding | Duyệt kết quả của từng văn bản |
| **embedding.getOutput()** | Mảng số thực của vector | Đọc vector và tính số chiều |
| **embedding.getIndex()** | Vị trí đầu vào tương ứng | Ghép kết quả với văn bản trong batch |
| **embedding.getMetadata()** | Metadata riêng của kết quả nếu có | Đọc thông tin bổ sung theo implementation |
| **response.getMetadata()** | EmbeddingResponseMetadata | Đọc thông tin chung của lần gọi |
| **metadata.getModel()** | Tên mô hình provider báo cáo | Ghi log và truy vết model |
| **metadata.getUsage()** | Usage của provider | Theo dõi token được báo cáo |

Không phải provider nào cũng trả về đầy đủ mọi trường. Ứng dụng cần xử lý trường hợp metadata hoặc usage không có dữ liệu.

## 2. Đọc số chiều của vector

Số chiều (dimensionality) là số phần tử trong mảng vector. Nếu một embedding có dạng:

~~~text
[0.12, -0.08, 0.31, 0.44]
~~~

thì vector đó có bốn chiều. Trong Java, có thể lấy số chiều bằng thuộc tính **length** của mảng:

~~~java
float[] vector = embedding.getOutput();
int dimensions = vector.length;
~~~

Đây là số chiều thực tế của vector đã được tạo trong lần gọi đó. Khi xử lý batch, nên kiểm tra các vector trong cùng batch có cùng số chiều hay không. Với một model và cấu hình embedding nhất quán, các vector thường phải có cùng kích thước để có thể lưu vào cùng một cột vector và so sánh trong cùng không gian.

### 2.1. Phân biệt số chiều và số token

Số chiều vector và số token đầu vào là hai đại lượng khác nhau:

- **Số chiều** là độ dài của mảng vector đầu ra. Nó phụ thuộc vào kiến trúc hoặc cấu hình embedding model.
- **Số token** là lượng đơn vị mà tokenizer của mô hình dùng để biểu diễn văn bản đầu vào. Nó phụ thuộc vào nội dung và tokenizer.

Một văn bản dài hơn thường có thể tiêu thụ nhiều token hơn, nhưng điều đó không làm vector đầu ra dài thêm theo tỷ lệ tương ứng. Ví dụ, hai văn bản có độ dài khác nhau có thể cùng tạo ra vector 1.536 chiều nếu mô hình và cấu hình đầu ra giống nhau.

Không thể lấy số phần tử trong vector để suy ra số token đã tính phí. Tương tự, không thể lấy số token để suy ra số chiều.

### 2.2. Dùng EmbeddingModel.dimensions()

Spring AI cung cấp phương thức **EmbeddingModel.dimensions()** để lấy số chiều của vector. Tuy nhiên, implementation mặc định có thể gọi endpoint embedding với một chuỗi thử nghiệm để xác định kích thước. Nếu kích thước đã biết, implementation có thể ghi đè phương thức này để trả về giá trị mà không cần gọi endpoint.

Vì vậy:

- Khi đã có response, dùng **embedding.getOutput().length** để đọc số chiều thực tế của vector vừa tạo.
- Có thể dùng **embeddingModel.dimensions()** khi cần kiểm tra cấu hình model, nhưng cần biết implementation cụ thể có phát sinh request hay không.
- Không gọi phương thức xác định số chiều lặp lại trên từng request nghiệp vụ nếu không cần thiết.

### 2.3. Vì sao số chiều quan trọng với VectorStore?

Vector store cần biết kích thước vector để lưu trữ và xây dựng index. Với PostgreSQL và PGvector, cột vector thường được khai báo với số chiều cụ thể, ví dụ **vector(1536)**. Nếu model trả về vector có số chiều khác với schema, thao tác ghi hoặc truy vấn có thể thất bại.

Khi đổi model hoặc cấu hình số chiều, cần kiểm tra đồng thời:

1. Kích thước vector do model thực tế trả về.
2. Kiểu và kích thước cột vector trong database.
3. Cấu hình index và metric của vector store.
4. Vector cũ đã lưu có thuộc cùng không gian biểu diễn với vector mới hay không.

Nếu số chiều thay đổi, chỉ sửa cấu hình ứng dụng là chưa đủ. Thường cần tạo schema hoặc index phù hợp và tạo lại embeddings cho dữ liệu cũ. Không trộn vector của hai model hoặc hai không gian không tương thích trong cùng index chỉ vì chúng có cùng số chiều.

## 3. Đọc thông tin mô hình từ metadata

**EmbeddingResponseMetadata** cung cấp thông tin chung do implementation/provider gắn vào phản hồi. Trường model có thể được đọc qua:

~~~java
String modelName = response.getMetadata().getModel();
~~~

Tên mô hình trong metadata giúp xác định implementation hoặc model mà provider báo cáo đã xử lý request. Đây là thông tin hữu ích khi điều tra chất lượng truy xuất, so sánh chi phí hoặc xác định thay đổi sau một lần nâng cấp.

### 3.1. Tên model cấu hình và tên model phản hồi

Ứng dụng có thể cấu hình một tên model, deployment hoặc alias. Provider có thể trả lại tên model thực tế trong metadata, hoặc không cung cấp trường này. Vì vậy nên phân biệt:

- **Model cấu hình:** giá trị ứng dụng yêu cầu trong cấu hình hoặc EmbeddingOptions.
- **Model phản hồi:** giá trị **getModel()** mà provider trả về trong metadata.
- **Phiên bản triển khai:** thông tin phiên bản hoặc revision nếu nền tảng cung cấp riêng.

Không nên giả định **getModel()** luôn chứa đầy đủ phiên bản hoặc revision. Với deployment alias, tên phản hồi có thể chỉ xác định deployment mà không cho biết chính xác trọng số model. Nếu cần tái lập kết quả, hãy ghi nhận thêm cấu hình ứng dụng, phiên bản dependency, provider, endpoint/deployment và thời điểm triển khai theo cách phù hợp.

### 3.2. Metadata chung và metadata riêng của provider

Spring AI tạo abstraction chung để ứng dụng đọc thông tin mô hình và usage. Một số provider còn trả về metadata riêng như mã request, chi tiết token hoặc thông tin bổ sung khác. Có thể truy cập phần native usage qua **Usage.getNativeUsage()** khi cần phân tích sâu.

Metadata riêng phụ thuộc SDK và provider. Nếu ép kiểu sang lớp riêng của một provider, mã ứng dụng sẽ phụ thuộc nhiều hơn vào implementation đó. Chỉ nên làm vậy khi thực sự cần trường thông tin không có trong API chung và cần bảo vệ đoạn code bằng kiểm tra kiểu.

## 4. Đọc mức sử dụng token

Trong Spring AI, **EmbeddingResponseMetadata.getUsage()** trả về đối tượng **Usage** nếu implementation cung cấp dữ liệu sử dụng. Các trường thường gặp gồm:

| Phương thức | Ý nghĩa |
|---|---|
| **getPromptTokens()** | Số token đầu vào được báo cáo |
| **getTotalTokens()** | Tổng token được báo cáo cho request |
| **getCompletionTokens()** | Token sinh ra trong phần completion, thường không phải đại lượng chính của embedding |
| **getNativeUsage()** | Đối tượng usage gốc của provider nếu có |

Với embedding, mô hình tạo vector thay vì sinh đoạn văn trả lời. Vì vậy, phần usage quan trọng thường là token của văn bản đầu vào. Tuy nhiên, tên trường chung của Spring AI được thiết kế để dùng qua nhiều loại model; cách provider ánh xạ usage vào các trường có thể khác nhau.

### 4.1. Usage có thể không có

Không phải mọi implementation đều báo cáo token usage. Tùy provider, phiên bản API và loại triển khai, **getUsage()** có thể trả về **null**, hoặc một số trường bên trong usage có thể không có giá trị.

Khi đọc usage, cần kiểm tra null trước khi sử dụng. Không mặc định giá trị null có nghĩa là request tiêu thụ zero token. Nó có thể có nghĩa là provider không gửi số liệu hoặc adapter không ánh xạ số liệu đó vào abstraction chung.

### 4.2. Token usage của batch

Khi gửi nhiều văn bản trong một request, metadata usage thường mô tả mức sử dụng của request hoặc batch theo cách provider báo cáo. Không nên chia tổng token cho số văn bản rồi xem kết quả là số token chính xác của từng văn bản.

Nếu cần biết chi phí theo tài liệu, có thể:

- Gửi batch có kích thước được kiểm soát và ghi lại tổng token cùng danh sách đầu vào.
- Dùng tokenizer tương thích để ước lượng token của từng văn bản trước khi gửi.
- Gửi từng văn bản riêng khi thật sự cần số usage theo từng input và chấp nhận chi phí request tăng lên.
- Đối chiếu tổng usage với hóa đơn hoặc dashboard của provider.

Ước lượng bằng tokenizer hữu ích cho phân bổ nội bộ, nhưng số liệu provider trả về hoặc hóa đơn mới là căn cứ phù hợp để đối soát chi phí thực tế.

### 4.3. Usage không đồng nghĩa chi phí

Token usage là một đầu vào để tính chi phí, không phải số tiền phải trả. Chi phí còn phụ thuộc bảng giá tại thời điểm sử dụng, model, loại tài khoản, khu vực, batch, mức chiết khấu hoặc chính sách riêng của provider.

Để tính chi phí, ứng dụng cần kết hợp token usage với bảng giá có phiên bản và ghi rõ đơn vị tiền tệ. Không gắn một mức giá cố định vào code nếu giá có thể thay đổi. Với model chạy nội bộ, chi phí còn có thể gồm CPU/GPU, bộ nhớ, điện năng và vận hành hạ tầng thay vì hóa đơn token API.

## 5. Ví dụ: đọc vector dimension, model và token usage

Ví dụ sau dùng **embedForResponse(...)** để lấy phản hồi đầy đủ cho một batch. Mã kiểm tra số chiều của từng vector, đọc model name và xử lý trường hợp provider không trả về usage.

~~~java
import java.util.List;

import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.embedding.Embedding;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.embedding.EmbeddingResponse;
import org.springframework.stereotype.Service;

@Service
public class EmbeddingDiagnosticsService {

    private final EmbeddingModel embeddingModel;

    public EmbeddingDiagnosticsService(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public void inspect(List<String> texts) {
        if (texts == null || texts.isEmpty()) {
            return;
        }

        EmbeddingResponse response = embeddingModel.embedForResponse(texts);
        var metadata = response.getMetadata();

        System.out.println("Reported model: " + metadata.getModel());

        Integer dimensions = null;
        for (Embedding embedding : response.getResults()) {
            float[] vector = embedding.getOutput();
            int currentDimensions = vector.length;

            if (dimensions == null) {
                dimensions = currentDimensions;
            } else if (dimensions != currentDimensions) {
                throw new IllegalStateException(
                        "Embedding vectors in one batch have different dimensions");
            }

            System.out.printf(
                    "Input index: %s, dimensions: %d%n",
                    embedding.getIndex(),
                    currentDimensions
            );
        }

        Usage usage = metadata.getUsage();
        if (usage == null) {
            System.out.println("Token usage is not available in this response.");
            return;
        }

        System.out.println("Reported input tokens: " + usage.getPromptTokens());
        System.out.println("Reported total tokens: " + usage.getTotalTokens());
    }
}
~~~

Trong ví dụ:

1. **embedForResponse(texts)** gửi một batch và trả về **EmbeddingResponse**.
2. **response.getMetadata().getModel()** đọc tên model mà provider báo cáo.
3. **getResults()** trả về từng embedding. **getOutput().length** cho biết số chiều thực tế.
4. **getIndex()** giúp xác định vị trí đầu vào tương ứng trong batch.
5. **getUsage()** lấy số liệu usage. Nếu không có dữ liệu, service ghi nhận trạng thái không khả dụng thay vì coi usage bằng zero.

Đoạn code dùng **System.out** để minh họa. Trong ứng dụng thực tế, nên dùng logger và hệ thống metrics để ghi nhận model, dimensions, token usage, thời gian xử lý và số lượng input. Tránh ghi toàn bộ vector hoặc văn bản nhạy cảm vào log.

## 6. Dùng thông tin phản hồi để vận hành VectorStore

Các trường trong response có thể được dùng để kiểm soát pipeline nạp dữ liệu và truy xuất.

### 6.1. Kiểm tra tương thích schema

Trước khi ghi dữ liệu vào vector store, ứng dụng hoặc quy trình triển khai nên xác nhận số chiều vector khớp với schema. Với PGvector, kiểu **vector(n)** cần dùng cùng kích thước mà model trả về. Nếu có nhiều model, nên quản lý collection hoặc bảng riêng cho từng không gian vector tương thích.

### 6.2. Theo dõi thay đổi model

Ghi nhận model cấu hình và model phản hồi cùng thời điểm tạo embeddings. Khi model hoặc revision thay đổi, có thể so sánh chất lượng truy xuất trước và sau thay đổi. Nếu vector cũ và mới không tương thích, lập kế hoạch tái tạo embeddings và xây dựng lại index.

### 6.3. Theo dõi token và chi phí theo batch

Mỗi batch có thể ghi nhận số văn bản, tổng token provider báo cáo, model, thời gian xử lý và trạng thái thành công. Từ dữ liệu đó, nhóm phát triển có thể:

- Ước tính chi phí nạp tài liệu theo nguồn hoặc đợt import.
- Phát hiện tài liệu bất thường có lượng token cao.
- So sánh chi phí giữa các model hoặc cấu hình.
- Điều chỉnh kích thước batch để cân bằng throughput, giới hạn request và khả năng retry.
- Theo dõi xu hướng tăng của dữ liệu và ngân sách embedding.

Nếu provider không trả token usage, có thể lưu số token ước lượng từ tokenizer và đánh dấu rõ nguồn số liệu là **estimated**. Không gộp số liệu ước lượng với usage thực tế mà không phân biệt.

### 6.4. Không làm lộ dữ liệu trong log

Vector và văn bản đầu vào có thể chứa dữ liệu nghiệp vụ hoặc dữ liệu cá nhân. Log phục vụ vận hành thường chỉ cần model, số chiều, token usage, số input, thời gian xử lý, request ID và mã nguồn tài liệu đã được kiểm soát. Không nên ghi API key, nội dung đầy đủ hoặc vector thô nếu không có nhu cầu và chính sách bảo vệ phù hợp.

## 7. Những lỗi thường gặp khi đọc metadata

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không thấy model name | Provider không trả trường model hoặc adapter không ánh xạ | Ghi nhận model cấu hình và kiểm tra native metadata nếu cần |
| Usage bằng null | Provider không hỗ trợ hoặc không trả token usage cho endpoint | Đánh dấu unavailable; dùng tokenizer để ước lượng nếu cần |
| Token count thấp hơn dự kiến | Provider báo usage theo request, batch hoặc quy tắc riêng | Đối chiếu payload, tokenizer và dashboard provider |
| Các vector trong batch khác số chiều | Model/options không nhất quán hoặc phản hồi bất thường | Dừng ghi batch và kiểm tra cấu hình/model |
| Lỗi khi ghi vào PGvector | Kích thước vector khác với **vector(n)** trong schema | Đối chiếu vector thực tế và schema/index |
| Đổi model nhưng tìm kiếm kém | Vector cũ và mới không cùng không gian biểu diễn | Re-embedding và xây dựng lại index phù hợp |
| Chi phí không khớp số token | Dùng nhầm số chiều, token ước lượng hoặc bảng giá cũ | Tách nguồn số liệu và đối soát với provider |

Khi có lỗi, nên kiểm tra response gốc và metadata đã ánh xạ trước khi kết luận. Không suy ra usage từ số chiều, không suy ra phiên bản chính xác chỉ từ tên model, và không coi thiếu metadata là giá trị bằng zero.

## 8. Checklist triển khai

- Dùng **embedForResponse(...)** hoặc **call(EmbeddingRequest)** ở nơi cần đọc metadata.
- Lấy số chiều thực tế từ **Embedding.getOutput().length**.
- Kiểm tra các vector trong batch có cùng số chiều trước khi ghi vào kho.
- Đối chiếu số chiều với schema và index của vector store.
- Đọc tên model qua **EmbeddingResponseMetadata.getModel()** và ghi nhận cả cấu hình ứng dụng.
- Đọc usage qua **EmbeddingResponseMetadata.getUsage()** sau khi kiểm tra null.
- Phân biệt token usage provider báo cáo với số token ước lượng bằng tokenizer.
- Không chia đều usage batch để khẳng định số token chính xác cho từng tài liệu.
- Tính chi phí từ usage, model và bảng giá có phiên bản.
- Ghi log metadata cần thiết nhưng không lưu vector hoặc nội dung nhạy cảm không cần thiết.

## 9. Kết luận

Phản hồi của **EmbeddingModel** chứa nhiều thông tin có ích ngoài vector. **Embedding.getOutput().length** cho biết số chiều thực tế; **EmbeddingResponseMetadata.getModel()** cho biết tên model provider báo cáo; **EmbeddingResponseMetadata.getUsage()** cung cấp usage nếu implementation hỗ trợ.

Số chiều cần khớp với schema và index của vector store. Model metadata giúp truy vết cấu hình và thay đổi model. Token usage giúp theo dõi mức tiêu thụ và ước tính chi phí, nhưng cần lưu ý phạm vi batch, khả năng hỗ trợ của provider và sự khác biệt giữa usage với giá tiền.

Khi ứng dụng đọc, kiểm tra và ghi nhận các trường này có hệ thống, nhóm phát triển có thể phát hiện sớm lỗi không tương thích vector, theo dõi thay đổi mô hình và quản lý chi phí embedding đáng tin cậy hơn.

## Tài liệu tham khảo

- [Spring AI – Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring AI – EmbeddingResponseMetadata API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/embedding/EmbeddingResponseMetadata.html)
- [Spring AI – Usage API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/metadata/Usage.html)
- [Spring AI – OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html)

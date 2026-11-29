# Kiểm tra đầu vào rỗng, giới hạn token và tính hợp lệ của vector đầu ra

`EmbeddingModel` chuyển văn bản thành vector số để ứng dụng lập chỉ mục và tìm kiếm theo ngữ nghĩa. Chất lượng của vector phụ thuộc trực tiếp vào nội dung được gửi, giới hạn mà mô hình hỗ trợ và tính đúng đắn của kết quả nhận về. Một chuỗi rỗng, một chunk vượt giới hạn token hoặc một vector sai số chiều đều có thể làm hỏng quá trình lập chỉ mục hay khiến truy xuất trả về kết quả không đáng tin cậy.

Trong ứng dụng Spring AI, cần kiểm tra dữ liệu ở cả ba thời điểm: trước khi gọi mô hình, khi chia lô đầu vào và sau khi nhận embedding. Việc kiểm tra này đặc biệt quan trọng khi nội dung đến từ file người dùng, bộ thu thập dữ liệu tự động hoặc pipeline xử lý tài liệu số lượng lớn.

## 1. Ba nhóm điều kiện cần bảo vệ

| Thời điểm | Điều kiện cần kiểm tra | Hậu quả nếu bỏ qua |
|---|---|---|
| Trước khi gọi model | Nội dung `null`, rỗng, chỉ có khoảng trắng hoặc không có ý nghĩa sau tiền xử lý | Gọi API vô ích, lỗi từ provider hoặc lưu vector đại diện cho nội dung không có giá trị |
| Trước và trong khi chia lô | Số token của từng input và tổng token của một request nằm trong giới hạn model/provider | Request bị từ chối, bị cắt cụt hoặc phải gửi lại nhiều lần |
| Sau khi nhận kết quả | Response có đủ số vector; vector không rỗng, đúng số chiều và chứa các giá trị hữu hạn | Lỗi khi lưu vector, sai phép đo khoảng cách hoặc kết quả tìm kiếm không chính xác |

Các điều kiện này có liên quan nhưng không thay thế nhau. Một văn bản hợp lệ vẫn có thể quá dài; một request hợp lệ vẫn có thể nhận response lỗi; một vector có đúng số chiều vẫn có thể được tạo từ sai model hoặc sai không gian embedding.

## 2. Kiểm tra đầu vào trước khi embedding

### Phân biệt `null`, chuỗi rỗng và chuỗi chỉ có khoảng trắng

Ba trường hợp sau có ý nghĩa khác nhau ở tầng Java:

```java
String missing = null;
String empty = "";
String whitespace = "   \t\n  ";
```

- `null` cho biết không có giá trị chuỗi.
- `""` là chuỗi có độ dài bằng 0.
- `isBlank()` trả về `true` với chuỗi rỗng hoặc chỉ chứa whitespace.

Không nên gửi các trường hợp này đến embedding provider. Với tài liệu được trích xuất từ PDF, HTML hoặc Office, nội dung rỗng có thể xuất hiện khi trang chỉ có hình ảnh, parser không đọc được text layer hoặc bước làm sạch đã xóa toàn bộ nội dung. Hãy bỏ qua chunk rỗng và ghi nhận nguyên nhân để có thể xử lý lại tài liệu nguồn.

Spring AI cung cấp các shortcut như `EmbeddingModel.embed(String)` và `embed(List<String>)`. Trong implementation mặc định, `embed(String)` kiểm tra chuỗi khác `null`, còn `embed(List<String>)` kiểm tra danh sách khác `null`. Những kiểm tra đó không thay thế validation nghiệp vụ cho chuỗi trắng, danh sách rỗng, số token hoặc giới hạn riêng của provider. Vì vậy, ứng dụng nên xác thực trước khi gọi model.

### Quy tắc kiểm tra đầu vào

Một hàm validation cơ bản có thể thực hiện các bước sau:

1. Từ chối danh sách `null` hoặc không có phần tử.
2. Từ chối phần tử `null`.
3. Loại bỏ hoặc từ chối chuỗi chỉ có whitespace theo chính sách của ứng dụng.
4. Chuẩn hóa nội dung theo quy tắc đã thống nhất, chẳng hạn bỏ khoảng trắng thừa ở đầu/cuối và chuẩn hóa newline.
5. Kiểm tra giới hạn ký tự để bảo vệ API và tài nguyên ứng dụng trước khi ước lượng token.
6. Ước lượng token bằng tokenizer phù hợp với embedding model trước khi gửi request.

Không nên tự động nối các chuỗi rỗng vào văn bản lân cận mà không lưu lại ranh giới chunk. Với pipeline tài liệu, mỗi chunk cần có nguồn và vị trí để truy vết khi embedding thất bại.

Ví dụ validation ở tầng service:

```java
import java.util.List;

public final class EmbeddingInputValidator {

    private EmbeddingInputValidator() {
    }

    public static void validate(List<String> texts) {
        if (texts == null || texts.isEmpty()) {
            throw new IllegalArgumentException(
                "Danh sách văn bản embedding không được rỗng"
            );
        }

        for (int i = 0; i < texts.size(); i++) {
            String text = texts.get(i);

            if (text == null) {
                throw new IllegalArgumentException(
                    "Văn bản tại vị trí " + i + " không được null"
                );
            }

            if (text.isBlank()) {
                throw new IllegalArgumentException(
                    "Văn bản tại vị trí " + i + " không được rỗng hoặc chỉ có khoảng trắng"
                );
            }
        }
    }
}
```

Đây là lớp kiểm tra cơ bản, chưa kiểm tra token count hoặc kích thước request. Với API nhận dữ liệu từ người dùng, nên thực hiện kiểm tra kích thước tối đa trước khi đưa văn bản vào hàng đợi embedding để tránh giữ các payload quá lớn trong bộ nhớ.

## 3. Hiểu đúng giới hạn token của embedding model

### Token không phải là ký tự hay từ

Provider tính giới hạn đầu vào bằng token theo tokenizer của model. Một từ có thể tách thành nhiều token; dấu câu, mã nguồn, URL, số và văn bản tiếng Việt có dấu cũng ảnh hưởng đến số token. Vì thế, giới hạn 8.000 token không tương đương 8.000 ký tự hoặc 8.000 từ.

Không nên dùng `String.length()` để xác định văn bản có vượt giới hạn model hay không. Số ký tự vẫn hữu ích cho giới hạn payload hoặc kiểm tra dữ liệu đầu vào, nhưng không thay thế được bộ ước lượng token.

### Giới hạn có thể khác nhau theo model và provider

Mỗi embedding model có giới hạn riêng cho một input. Provider cũng có thể quy định số input tối đa, tổng token tối đa của một request, giới hạn tốc độ và giới hạn dung lượng payload. Những giới hạn này có thể thay đổi theo model hoặc phiên bản API.

Ví dụ, tài liệu Spring AI hiện mô tả `TokenCountBatchingStrategy` với giới hạn mặc định dựa trên mức 8.191 token của nhóm OpenAI embedding model và dành 10% dự phòng. Ngưỡng thực tế để gom batch theo cấu hình mặc định là:

\[
8191 \times (1 - 0.1) \approx 7371 \text{ tokens}
\]

Đây là giá trị cấu hình mặc định của chiến lược batching trong Spring AI, không phải giới hạn chung cho mọi embedding model. Khi dùng Ollama, Bedrock, Vertex AI, Mistral hoặc một endpoint tương thích OpenAI, phải kiểm tra giới hạn của model thực tế và chọn tokenizer/ước lượng phù hợp.

### Phân biệt giới hạn của một input và giới hạn của batch

Giả sử có ba chunk lần lượt chứa 2.000, 2.500 và 3.000 token. Mỗi chunk có thể nằm dưới giới hạn riêng của model, nhưng tổng 7.500 token có thể vượt ngân sách batch đang cấu hình. Ngược lại, một chunk chứa 9.000 token có thể vượt giới hạn đơn lẻ dù nó là phần tử duy nhất trong request.

Do đó cần quản lý hai mức:

- **Per-input limit:** số token tối đa của một văn bản riêng lẻ.
- **Per-request/batch limit:** tổng token hoặc số phần tử tối đa trong một lần gửi, theo quy định của provider và cấu hình batching.

## 4. Chia lô bằng TokenCountBatchingStrategy

Spring AI có abstraction `BatchingStrategy` để chia danh sách `Document` thành các batch nhỏ. `TokenCountBatchingStrategy` ước lượng số token của từng document, sau đó gom chúng thành các nhóm không vượt ngân sách token đã cấu hình. Chiến lược này cũng phát hiện một document riêng lẻ vượt giới hạn được đặt ra và có thể ném `IllegalArgumentException`.

Với Spring Boot auto-configuration, vector store được cấu hình để dùng chiến lược `TokenCountBatchingStrategy` mặc định. Nếu model của ứng dụng có tokenizer hoặc giới hạn khác, có thể cung cấp một bean `BatchingStrategy` tùy chỉnh.

Ví dụ dưới đây minh họa cấu hình dành cho một model sử dụng tokenizer tương thích với `CL100K_BASE`:

```java
import com.knuddels.jtokkit.api.EncodingType;
import org.springframework.ai.embedding.BatchingStrategy;
import org.springframework.ai.embedding.TokenCountBatchingStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EmbeddingBatchConfiguration {

    @Bean
    BatchingStrategy embeddingBatchingStrategy() {
        return new TokenCountBatchingStrategy(
            EncodingType.CL100K_BASE,
            8191,
            0.1
        );
    }
}
```

Với cấu hình trên, chiến lược giữ khoảng 10% ngân sách dự phòng và chia các document thành batch theo ước lượng token. Tokenizer `CL100K_BASE` và giới hạn 8.191 được chọn theo ví dụ OpenAI; không nên sao chép nguyên cấu hình này cho một model có tokenizer khác. Hãy cấu hình `TokenCountEstimator` hoặc `BatchingStrategy` phù hợp khi provider có cách đếm token riêng.

Một điểm cần chú ý: `EmbeddingModel.embed(List<String>)` là shortcut gửi một `EmbeddingRequest` cho danh sách chuỗi. Không nên mặc định rằng lời gọi trực tiếp này sẽ tự chia danh sách theo `BatchingStrategy` của vector store. Khi xử lý danh sách chuỗi lớn, ứng dụng cần chia thành các batch có giới hạn rõ ràng. Với luồng `Document` và vector store, dùng batching strategy mà tích hợp Spring AI hỗ trợ.

### Chọn giữa chunking và truncation

Khi một document vượt giới hạn, có hai hướng xử lý:

| Cách xử lý | Cách hoạt động | Tác động |
|---|---|---|
| Chunking | Chia nội dung thành nhiều đoạn nhỏ trước khi embedding | Giữ lại toàn bộ nội dung, tạo nhiều vector có thể truy xuất độc lập |
| Truncation | Cắt bỏ phần vượt giới hạn theo quy tắc của model/provider | Giảm lỗi request nhưng có thể làm mất thông tin ở cuối tài liệu |

Đối với RAG, chunking thường phù hợp hơn vì ứng dụng cần truy xuất được bằng chứng nằm ở bất kỳ phần nào của tài liệu. Truncation chỉ nên dùng khi đã hiểu rõ nội dung nào có thể bị bỏ và chấp nhận được hậu quả đó. Một số provider hỗ trợ auto-truncation; hành vi này phụ thuộc adapter và cấu hình model.

Nếu chunking, cần cân bằng độ dài với tính trọn vẹn ngữ nghĩa. Chunk quá ngắn làm mất chủ thể hoặc điều kiện của câu; chunk quá dài làm tăng token và đưa nhiều nội dung không liên quan vào cùng vector. Có thể dùng overlap vừa phải để giữ mạch nội dung qua ranh giới chunk, nhưng cần tránh overlap quá lớn gây trùng lặp và tăng chi phí.

### Metadata cũng có thể tiêu thụ token

`EmbeddingModel.getEmbeddingContent(Document)` quyết định nội dung được gửi để tạo embedding. Mặc định phương thức lấy `Document.getText()`, nhưng implementation hỗ trợ `MetadataMode` có thể định dạng thêm metadata vào nội dung gửi đến provider.

Vì vậy, nếu cấu hình model để embed cả metadata, số token cần ước lượng phải tính trên nội dung sau định dạng, gồm cả metadata được đưa vào prompt embedding. Chỉ đếm phần text gốc có thể đánh giá thấp kích thước thực tế của request.

## 5. Kiểm tra vector đầu ra

Một embedding là mảng số thực, thường được biểu diễn bằng `float[]` trong Spring AI. Ứng dụng không nên mặc định rằng mọi response đều có cấu trúc hợp lệ chỉ vì lời gọi provider không ném exception.

### Các điều kiện cơ bản

| Kiểm tra | Điều kiện hợp lệ | Lý do |
|---|---|---|
| Response | Khác `null` | Bảo đảm có kết quả để xử lý |
| Số lượng kết quả | Bằng số input đã gửi | Tránh ghép nhầm vector với tài liệu nguồn |
| Vector | Khác `null` và có ít nhất một phần tử | Vector rỗng không thể dùng để tính tương đồng |
| Số chiều | Bằng số chiều đã cấu hình cho model/index | Backend vector thường yêu cầu kích thước cố định |
| Giá trị phần tử | Mỗi phần tử là số hữu hạn, không phải `NaN` hoặc vô cực | Tránh làm hỏng phép tính khoảng cách và xếp hạng |
| Không gian embedding | Cùng model/phiên bản và cách xử lý với dữ liệu đã lập chỉ mục | Cùng số chiều không có nghĩa là cùng không gian vector |

Một số API hoặc vector store có thể tự từ chối vector rỗng hay chứa `NaN`/infinity. Tuy nhiên, hành vi kiểm tra khác nhau giữa adapter và backend; validation ở tầng ứng dụng giúp lỗi được phát hiện sớm, dễ giải thích và không phụ thuộc hoàn toàn vào nơi lưu trữ.

### Vì sao phải kiểm tra số chiều?

Số chiều (dimensions) là số phần tử của vector. Nếu embedding model trả về vector 1.536 chiều nhưng cột vector của PGvector được tạo với 3.072 chiều, thao tác ghi hoặc truy vấn có thể thất bại do không tương thích kiểu dữ liệu.

Khi dùng OpenAI `text-embedding-3` và các model mới hơn hỗ trợ tùy chỉnh dimensions, giá trị `spring.ai.openai.embedding.dimensions` có thể thay đổi kích thước vector đầu ra. Cấu hình này phải thống nhất với chiều của vector column/index và phải được giữ nhất quán giữa embedding tài liệu và embedding câu hỏi.

`EmbeddingModel.dimensions()` cung cấp số chiều của model. Implementation mặc định có thể gọi endpoint embedding với một chuỗi thử để xác định số chiều; không nên gọi phương thức này cho mỗi request. Hãy xác định trước hoặc đọc một lần khi khởi động, sau đó so sánh mọi vector với giá trị đã cấu hình. Khi đổi model hoặc dimensions, cần có kế hoạch tạo index mới hoặc lập chỉ mục lại dữ liệu.

### Kiểm tra giá trị số

Trong Java, `Float.isFinite(value)` trả về `false` nếu giá trị là `NaN`, dương vô cực hoặc âm vô cực. Các giá trị này có thể xuất hiện do lỗi chuyển đổi dữ liệu, phép tính số hoặc adapter không xử lý đúng response. Cần từ chối vector có bất kỳ phần tử không hữu hạn nào trước khi lưu.

Không nên tự động chuẩn hóa mọi vector bằng cách chia cho norm. Việc chuẩn hóa phụ thuộc model và metric được dùng trong vector store. Nếu model đã trả về vector chuẩn hóa, chuẩn hóa lại có thể không cần thiết; nếu model yêu cầu giữ nguyên magnitude, thao tác này làm thay đổi dữ liệu. Chỉ kiểm tra norm hoặc áp dụng normalization theo hợp đồng cụ thể của model và cấu hình tìm kiếm.

## 6. Ví dụ service kiểm tra input và output với Spring AI

Ví dụ dưới đây dùng `EmbeddingModel.embedForResponse(...)` để giữ lại `EmbeddingResponse`, kiểm tra số lượng kết quả và từng vector trước khi trả về cho tầng lưu trữ. Số chiều được truyền qua cấu hình để khớp với embedding model và vector index.

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.embedding.Embedding;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.embedding.EmbeddingResponse;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

@Service
public class ValidatedEmbeddingService {

    private final EmbeddingModel embeddingModel;
    private final int expectedDimensions;

    public ValidatedEmbeddingService(
        EmbeddingModel embeddingModel,
        @Value("${app.embedding.dimensions}") int expectedDimensions
    ) {
        if (expectedDimensions <= 0) {
            throw new IllegalArgumentException(
                "app.embedding.dimensions phải lớn hơn 0"
            );
        }

        this.embeddingModel = embeddingModel;
        this.expectedDimensions = expectedDimensions;
    }

    public List<float[]> embed(List<String> texts) {
        validateInputs(texts);

        EmbeddingResponse response = embeddingModel.embedForResponse(texts);
        if (response == null || response.getResults() == null) {
            throw new IllegalStateException("Embedding provider trả response rỗng");
        }

        List<Embedding> results = response.getResults();
        if (results.size() != texts.size()) {
            throw new IllegalStateException(
                "Số vector trả về không khớp số input: "
                    + results.size() + " / " + texts.size()
            );
        }

        List<float[]> vectors = new ArrayList<>(results.size());
        for (int i = 0; i < results.size(); i++) {
            Embedding result = results.get(i);
            if (result == null) {
                throw new IllegalStateException(
                    "Embedding result tại vị trí " + i + " là null"
                );
            }

            Integer resultIndex = result.getIndex();
            if (resultIndex != null && resultIndex != i) {
                throw new IllegalStateException(
                    "Embedding index không đúng thứ tự tại vị trí " + i
                );
            }

            float[] vector = result.getOutput();
            validateVector(vector, i);
            vectors.add(vector);
        }

        return List.copyOf(vectors);
    }

    private static void validateInputs(List<String> texts) {
        if (texts == null || texts.isEmpty()) {
            throw new IllegalArgumentException("Danh sách input không được rỗng");
        }

        for (int i = 0; i < texts.size(); i++) {
            String text = texts.get(i);
            if (text == null || text.isBlank()) {
                throw new IllegalArgumentException(
                    "Input tại vị trí " + i + " phải có nội dung"
                );
            }
        }
    }

    private void validateVector(float[] vector, int inputIndex) {
        if (vector == null || vector.length == 0) {
            throw new IllegalStateException(
                "Vector tại vị trí " + inputIndex + " rỗng"
            );
        }

        if (vector.length != expectedDimensions) {
            throw new IllegalStateException(
                "Sai số chiều tại vị trí " + inputIndex + ": mong đợi "
                    + expectedDimensions + ", nhận được " + vector.length
            );
        }

        for (int dimension = 0; dimension < vector.length; dimension++) {
            if (!Float.isFinite(vector[dimension])) {
                throw new IllegalStateException(
                    "Vector chứa giá trị không hữu hạn tại input "
                        + inputIndex + ", chiều " + dimension
                );
            }
        }
    }
}
```

Ví dụ cấu hình số chiều:

```yaml
app:
  embedding:
    dimensions: 1536 # Ví dụ; phải khớp model và vector index thực tế
```

Service trên kiểm tra hợp đồng cơ bản giữa input và output. Việc kiểm tra token count nên được thực hiện trước khi gọi phương thức `embedForResponse`, bằng tokenizer tương ứng và chiến lược chia lô phù hợp. Với danh sách lớn, không truyền tất cả input vào một lần gọi như ví dụ; hãy chia thành các batch đã được giới hạn theo model/provider.

## 7. Đảm bảo vector tài liệu và vector truy vấn tương thích

Một lỗi khó phát hiện là vector tài liệu và vector truy vấn có cùng số chiều nhưng được tạo bởi hai embedding model khác nhau. Backend vẫn có thể lưu và tính khoảng cách, nhưng kết quả không còn phản ánh quan hệ ngữ nghĩa đúng vì hai vector thuộc hai không gian biểu diễn khác nhau.

Để giữ tính nhất quán, cần quản lý:

- Tên model và phiên bản model embedding.
- Kích thước vector và các tùy chọn dimensions.
- Tokenizer, cách làm sạch văn bản và quy tắc chuẩn hóa input.
- `MetadataMode` hoặc cách metadata được ghép vào nội dung embedding.
- Phiên bản chunking và cấu trúc metadata nguồn.

Có thể ghi các thông tin này trong metadata của document hoặc bảng quản lý index. Khi thay model, thay dimensions hoặc thay đáng kể cách tiền xử lý, hãy đánh giá lại retrieval và lập chỉ mục lại khi không còn bảo đảm cùng không gian embedding.

## 8. Xử lý lỗi và vận hành an toàn

Không phải lỗi embedding nào cũng nên retry. Lỗi input rỗng, vượt giới hạn token, sai cấu hình dimensions hoặc sai định dạng request thường là lỗi xác định; gửi lại cùng dữ liệu không giải quyết được nguyên nhân. Hãy sửa dữ liệu hoặc cấu hình trước khi thử lại.

Lỗi timeout, mất kết nối hoặc rate limit có thể tạm thời. Có thể retry có giới hạn với exponential backoff và jitter, đồng thời tuân thủ hướng dẫn retry của provider. Không retry vô hạn vì điều đó làm tăng chi phí và có thể khiến hàng đợi ingestion bị nghẽn.

Khi ghi log, nên lưu các trường phục vụ điều tra như model/version, số lượng input, số token ước lượng, dimensions, thời gian xử lý, số kết quả, loại lỗi và request ID của provider nếu có. Tránh ghi API key hoặc toàn bộ nội dung tài liệu nhạy cảm vào log. Nếu cần truy vết nội dung, ưu tiên document ID, chunk ID và mã nguồn dữ liệu.

### Bảng lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Provider báo input rỗng | Parser tạo chunk rỗng hoặc chuỗi chỉ có whitespace | Kiểm tra `null`/`isBlank()`, ghi nhận chunk bị bỏ qua |
| Request vượt giới hạn token | Chunk quá dài hoặc batch vượt ngân sách | Ước lượng token, chia chunk hoặc giảm batch size |
| Request bị cắt cụt nhưng không báo lỗi rõ | Model/provider bật auto-truncation | Kiểm tra cấu hình truncation và log; ưu tiên chunking nếu cần giữ đủ nội dung |
| Số vector khác số input | Response bất thường, lỗi mapping hoặc adapter | Kiểm tra `EmbeddingResponse`, index và thứ tự kết quả |
| Lỗi dimension khi lưu PGvector | Kích thước vector không khớp column/index | Đồng bộ cấu hình model và dimensions của vector store; tạo lại index nếu cần |
| Truy xuất trả kết quả vô nghĩa dù không có lỗi | Dữ liệu và query dùng model hoặc preprocessing khác nhau | Kiểm tra model/version, dimensions, metadata mode và quy tắc chuẩn hóa |
| Phép đo khoảng cách trả NaN | Vector có giá trị `NaN` hoặc infinity | Kiểm tra từng phần tử trước khi lưu và loại vector lỗi |

## 9. Checklist trước khi lưu embedding

- [ ] Input không `null`, không rỗng và không chỉ có whitespace.
- [ ] Văn bản đã được làm sạch theo quy tắc nhất quán, không xóa nhầm nội dung có ý nghĩa.
- [ ] Token count được ước lượng bằng tokenizer phù hợp với model.
- [ ] Mỗi input và tổng batch đều nằm trong giới hạn của model/provider.
- [ ] Document quá dài đã được chunk theo ranh giới ngữ nghĩa hoặc xử lý truncation có chủ đích.
- [ ] Số lượng vector trong response bằng số input đã gửi và mapping index đúng.
- [ ] Vector không rỗng, đúng số chiều và mọi phần tử đều hữu hạn.
- [ ] Model/version và dimensions tương thích với index hiện tại.
- [ ] Lỗi xác định không bị retry vô ích; lỗi tạm thời có retry giới hạn.
- [ ] Log có đủ thông tin vận hành mà không làm lộ nội dung nhạy cảm hoặc API key.

Kiểm tra đầu vào, quản lý token và xác thực vector đầu ra là một phần của hợp đồng dữ liệu giữa ứng dụng và embedding provider. Khi thực hiện đầy đủ các bước này, pipeline Spring AI có thể phát hiện lỗi ngay tại ranh giới tích hợp, bảo vệ vector store khỏi dữ liệu không hợp lệ và duy trì tính nhất quán giữa embedding của tài liệu với embedding của câu truy vấn.

## 10. Tài liệu tham khảo

- [Spring AI — Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html): `EmbeddingModel`, `EmbeddingRequest`, `EmbeddingResponse`, `Embedding` và `dimensions()`.
- [Spring AI — Vector Databases và Batching Strategy](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `BatchingStrategy`, `TokenCountBatchingStrategy`, giới hạn token, auto-truncation và các lưu ý khi lưu vector.
- [Spring AI — TokenCountBatchingStrategy API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/embedding/TokenCountBatchingStrategy.html): cách cấu hình giới hạn token và phần dự phòng.
- [Spring AI — OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html): cấu hình model, dimensions và request options của OpenAI.

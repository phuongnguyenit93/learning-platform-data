# Tạo vector từ chuỗi, Document và danh sách văn bản

Trong Spring AI, `EmbeddingModel` cung cấp các phương thức để chuyển văn bản thành vector embedding. Bạn có thể truyền một chuỗi khi cần xử lý một nội dung đơn lẻ, truyền một `Document` khi nội dung đi kèm metadata, hoặc truyền danh sách chuỗi để tạo nhiều vector trong một lần gọi API. Kết quả thường là `float[]`, trong đó mỗi phần tử là một tọa độ của vector trong không gian embedding.

Module `SPRING_AI_EMBEDDINGS_VECTOR_STORE` sử dụng embedding làm đầu vào cho tìm kiếm ngữ nghĩa. Khi nạp tài liệu, ứng dụng tạo vector cho các đoạn nội dung; khi tìm kiếm, ứng dụng tạo vector cho câu hỏi bằng mô hình tương thích rồi so sánh với vector đã lưu. `EmbeddingModel` phụ trách tạo vector. `VectorStore` thường kết hợp bước embedding với lưu trữ và tìm kiếm, vì vậy cần phân biệt lúc nào bạn cần gọi model trực tiếp và lúc nào nên giao việc đó cho vector store.

## 1. EmbeddingModel nhận gì và trả về gì?

`EmbeddingModel` là abstraction của Spring AI dành cho các mô hình embedding. Ứng dụng làm việc với giao diện này thay vì phụ thuộc trực tiếp vào SDK riêng của từng nhà cung cấp. Nhờ đó, phần nghiệp vụ có thể giữ cách gọi tương tự khi thay đổi nhà cung cấp, dù cấu hình, giới hạn và một số tùy chọn vẫn phụ thuộc implementation.

Các phương thức thường dùng:

| Phương thức | Đầu vào | Kết quả | Khi sử dụng |
|---|---|---|---|
| `embed(String text)` | Một chuỗi văn bản. | Một `float[]`. | Tạo vector cho một câu hỏi hoặc một đoạn nội dung. |
| `embed(Document document)` | Một `Document` của Spring AI. | Một `float[]`. | Tạo vector từ nội dung tài liệu, khi muốn giữ dữ liệu ở dạng Document trong luồng xử lý. |
| `embed(List<String> texts)` | Danh sách chuỗi. | Một `List<float[]>`. | Tạo vector cho nhiều câu hoặc chunk. |
| `embedForResponse(List<String> texts)` | Danh sách chuỗi. | Một `EmbeddingResponse`. | Khi cần cả danh sách vector và metadata phản hồi do model/provider trả về. |
| `call(EmbeddingRequest request)` | Request embedding gồm danh sách input và options. | Một `EmbeddingResponse`. | Khi cần kiểm soát request/options ở mức API model. |

Một vector có số chiều cố định theo model và cấu hình embedding đang sử dụng. Nếu model trả về vector có 1.536 chiều, chẳng hạn, thì mỗi kết quả của cùng cấu hình đó phải có đúng 1.536 phần tử. Con số cụ thể phụ thuộc model và có thể thay đổi khi đổi model hoặc cấu hình đầu ra.

## 2. Chuẩn bị EmbeddingModel trong Spring service

Thông thường, Spring AI auto-configure một bean `EmbeddingModel` khi ứng dụng có starter và cấu hình provider phù hợp. Service nghiệp vụ chỉ cần inject abstraction này bằng constructor injection.

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Service;

@Service
public class TextEmbeddingService {

    private final EmbeddingModel embeddingModel;

    public TextEmbeddingService(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }
}
```

Ví dụ tập trung vào cách gọi API. Bean thực tế được tạo bởi cấu hình Spring AI của provider mà ứng dụng chọn; tên properties, model id, thông tin xác thực và dependency starter thay đổi theo provider và phiên bản Spring AI.

## 3. Tạo vector từ một chuỗi

Khi đầu vào chỉ là một câu hoặc đoạn văn bản, gọi `embed(String)`:

```java
public float[] embedText(String text) {
    if (text == null || text.isBlank()) {
        throw new IllegalArgumentException("Text must not be blank");
    }

    return embeddingModel.embed(text);
}
```

Kết quả là một mảng số thực. Ví dụ minh họa rút gọn:

```text
Input:  "Spring AI hỗ trợ tạo embedding cho văn bản."

Output: [0.0182, -0.2041, 0.7315, ..., 0.0927]
         |       |        |             |
         +-------+--------+-------------+-- các chiều của vector
```

Các số trên chỉ minh họa hình dạng dữ liệu; vector thực tế do model trả về và không nên tự tạo hoặc chỉnh sửa bằng cách thay các phần tử tùy ý.

Một số điểm cần nhớ:

- `embed(String)` trả vector, không trả chuỗi đã được tóm tắt hay nhãn phân loại.
- Không thể đọc trực tiếp một chiều riêng lẻ để suy ra từ hoặc chủ đề cụ thể. Ý nghĩa được thể hiện qua quan hệ giữa các vector theo metric phù hợp.
- Chuỗi rỗng hoặc chỉ có khoảng trắng không có giá trị nghiệp vụ để embedding; nên kiểm tra đầu vào trước khi gọi provider.
- Văn bản quá dài có thể vượt giới hạn token của model. Cần chia tài liệu thành chunk trước khi tạo embedding.
- Mỗi lần gọi có thể phát sinh độ trễ, giới hạn tốc độ và chi phí từ provider. Tránh gọi lặp lại cho cùng nội dung nếu có thể tái sử dụng vector hợp lệ.

## 4. Tạo vector từ Document

`Document` là kiểu dữ liệu của Spring AI để biểu diễn nội dung cùng metadata. Ví dụ, một chunk có thể chứa nội dung văn bản và metadata xác định tài liệu nguồn, trang, mục hoặc tenant.

```java
import java.util.Map;

import org.springframework.ai.document.Document;

public float[] embedDocument() {
    Document document = new Document(
        "PGvector mở rộng PostgreSQL để lưu trữ và tìm kiếm vector.",
        Map.of(
            "sourceId", "postgres-guide",
            "page", 12,
            "section", "vector-search"
        )
    );

    return embeddingModel.embed(document);
}
```

Về mặt nghiệp vụ, `Document` giúp bạn giữ nội dung và thông tin nguồn trong cùng một đối tượng. Tuy nhiên, metadata không mặc nhiên trở thành một phần của văn bản embedding trong mọi implementation. Theo API mặc định, nội dung embedding được lấy từ `Document.getText()`. Một số implementation hỗ trợ `MetadataMode` có thể định dạng metadata vào nội dung gửi đến model theo cấu hình tương ứng. Vì vậy, hãy xác minh hành vi của provider và chế độ metadata đang dùng.

Điều này tạo ra một phân biệt quan trọng:

- **Nội dung được embedding:** phần văn bản mà model thực sự nhận để chuyển thành vector.
- **Metadata dùng để quản lý:** thuộc tính phục vụ lọc, phân quyền, truy vết và hiển thị nguồn.

Ví dụ, `tenantId`, `sourceId` hoặc `page` thường được lưu để lọc và truy ngược nguồn. Không nên nối tất cả metadata vào văn bản embedding một cách tùy tiện. Nếu cần model hiểu một thuộc tính ngữ cảnh, hãy chủ động thiết kế định dạng nội dung đầu vào và đánh giá ảnh hưởng của nó đến chất lượng vector.

## 5. Tạo vector từ danh sách văn bản

Khi có nhiều câu hoặc chunk, dùng `embed(List<String>)` thay vì viết vòng lặp gọi `embed(String)` cho từng phần tử:

```java
import java.util.List;

public List<float[]> embedTexts(List<String> texts) {
    if (texts == null || texts.isEmpty()) {
        throw new IllegalArgumentException("Texts must not be empty");
    }

    if (texts.stream().anyMatch(text -> text == null || text.isBlank())) {
        throw new IllegalArgumentException("Texts must not contain blank values");
    }

    return embeddingModel.embed(texts);
}
```

Ví dụ:

```java
List<String> chunks = List.of(
    "Embedding chuyển văn bản thành vector số.",
    "VectorStore lưu vector cùng nội dung và metadata.",
    "PGvector hỗ trợ truy vấn láng giềng gần nhất trong PostgreSQL."
);

List<float[]> vectors = embeddingModel.embed(chunks);

System.out.println("Số văn bản: " + chunks.size());
System.out.println("Số vector: " + vectors.size());
System.out.println("Số chiều vector đầu tiên: " + vectors.get(0).length);
```

Với một request hợp lệ, số vector trả về cần tương ứng với số input. Mỗi vector trong danh sách được ghép với văn bản đầu vào tương ứng theo thứ tự của batch. Nếu ứng dụng tự xử lý `EmbeddingResponse`, có thể kiểm tra `Embedding` result và index của từng phần tử khi cần đối chiếu chi tiết.

Batch giúp giảm overhead so với việc gọi provider riêng cho từng văn bản, nhưng không có nghĩa provider nhận được số lượng văn bản không giới hạn trong một request. Nhà cung cấp thường đặt giới hạn về số input, token mỗi input, tổng token, kích thước request hoặc thời gian xử lý.

### 5.1. Giữ quan hệ giữa văn bản và vector

Không nên chỉ lưu danh sách vector rồi đánh mất quan hệ với văn bản nguồn. Hãy giữ cấu trúc ghép cặp rõ ràng, ví dụ:

```java
record EmbeddedChunk(String text, float[] vector, int position) {}

List<String> chunks = List.of(
    "Chunk thứ nhất",
    "Chunk thứ hai",
    "Chunk thứ ba"
);

List<float[]> vectors = embeddingModel.embed(chunks);

List<EmbeddedChunk> embeddedChunks = java.util.stream.IntStream
    .range(0, chunks.size())
    .mapToObj(index -> new EmbeddedChunk(
        chunks.get(index),
        vectors.get(index),
        index
    ))
    .toList();
```

Trong ví dụ, `position` giữ vị trí của chunk trong batch. Hệ thống thực tế thường cần thêm `documentId`, `chunkId`, phiên bản nguồn và metadata để có thể cập nhật, xóa hoặc truy vết dữ liệu.

### 5.2. Xử lý batch lớn

Nếu danh sách có hàng chục nghìn chunk, không nên gửi tất cả trong một request duy nhất. Hãy chia thành batch phù hợp với giới hạn provider và theo dõi tổng token, độ trễ, retry và rate limit.

```java
import java.util.ArrayList;
import java.util.List;

public List<float[]> embedInBatches(List<String> texts, int batchSize) {
    if (texts == null || texts.isEmpty()) {
        return List.of();
    }
    if (batchSize <= 0) {
        throw new IllegalArgumentException("batchSize must be positive");
    }

    List<float[]> allVectors = new ArrayList<>(texts.size());

    for (int start = 0; start < texts.size(); start += batchSize) {
        int end = Math.min(start + batchSize, texts.size());
        List<String> batch = texts.subList(start, end);
        allVectors.addAll(embeddingModel.embed(batch));
    }

    return allVectors;
}
```

`batchSize` trong ví dụ là tham số minh họa. Trong production, nên chọn batch theo cả số lượng input và giới hạn token của provider. Nếu một batch thất bại, cần xác định có thể retry toàn batch hay chỉ những input lỗi; dùng retry có backoff và giới hạn số lần thử để tránh gửi request liên tục khi provider đang quá tải.

Khi chạy nhiều batch song song, hãy giới hạn concurrency. Gửi quá nhiều request cùng lúc có thể vượt rate limit, làm tăng timeout hoặc khiến hệ thống phải retry nhiều hơn. Cũng cần lưu checkpoint hoặc trạng thái ingestion để có thể tiếp tục sau lỗi mà không tạo bản ghi trùng lặp.

## 6. Khi cần EmbeddingResponse thay vì chỉ lấy vector

Các phương thức `embed(String)`, `embed(Document)` và `embed(List<String>)` thuận tiện khi phần nghiệp vụ chỉ cần vector. Nếu cần thông tin bổ sung từ lần gọi model, dùng `embedForResponse(List<String>)` hoặc gọi trực tiếp `call(EmbeddingRequest)`.

```java
import java.util.List;

import org.springframework.ai.embedding.Embedding;
import org.springframework.ai.embedding.EmbeddingResponse;

public EmbeddingResponse embedWithResponse(List<String> texts) {
    EmbeddingResponse response = embeddingModel.embedForResponse(texts);

    for (Embedding result : response.getResults()) {
        float[] vector = result.getOutput();
        Integer index = result.getIndex();

        System.out.printf(
            "Input index=%s, dimensions=%d%n",
            index,
            vector.length
        );
    }

    return response;
}
```

`EmbeddingResponse` bao gồm các kết quả embedding và metadata ở cấp response. Mỗi `Embedding` đại diện cho một vector và có thể mang index cùng metadata kết quả. Thông tin usage hoặc model-specific metadata phụ thuộc provider; không nên giả định mọi provider trả cùng trường hoặc cùng mức chi tiết.

Chọn API theo nhu cầu:

- Chỉ cần một vector: `embed(String)` hoặc `embed(Document)`.
- Cần nhiều vector: `embed(List<String>)`.
- Cần metadata của response hoặc index kết quả: `embedForResponse(List<String>)`.
- Cần tùy chỉnh request/options ở mức thấp: `call(EmbeddingRequest)` với `EmbeddingOptions` tương ứng phiên bản và provider.

## 7. Kiểm tra vector sau khi tạo

Sau khi gọi model, ứng dụng nên kiểm tra những thuộc tính cơ bản trước khi lưu hoặc sử dụng vector.

```java
public void validateVector(float[] vector, int expectedDimensions) {
    if (vector == null || vector.length == 0) {
        throw new IllegalStateException("Embedding vector is empty");
    }

    if (vector.length != expectedDimensions) {
        throw new IllegalStateException(
            "Unexpected embedding dimensions: " + vector.length
        );
    }

    for (float value : vector) {
        if (!Float.isFinite(value)) {
            throw new IllegalStateException("Embedding contains a non-finite value");
        }
    }
}
```

`expectedDimensions` phải lấy từ cấu hình model hoặc schema vector đã thống nhất. Nếu dùng `EmbeddingModel.dimensions()`, hãy kiểm tra cách implementation cung cấp giá trị; ở một số implementation mặc định, việc xác định dimension có thể cần gọi model. Không nên gọi phương thức này lặp lại cho từng văn bản.

Ngoài dimension, cần kiểm tra:

- Số vector trả về có khớp số input không.
- Thứ tự vector có còn tương ứng với thứ tự văn bản không.
- Văn bản đầu vào đã được chuẩn hóa và chia chunk đúng chưa.
- Model, phiên bản, cấu hình và preprocessing có thống nhất giữa lúc nạp và lúc truy vấn không.
- Schema và kiểu vector ở database có cùng số chiều với kết quả model không.

## 8. Gọi EmbeddingModel trực tiếp hay dùng VectorStore?

Hai abstraction phục vụ hai mức trách nhiệm khác nhau.

| Nhu cầu | Cách dùng phù hợp | Giải thích |
|---|---|---|
| Muốn kiểm tra vector của một chuỗi | `EmbeddingModel.embed(text)` | Nhận trực tiếp vector để kiểm tra, tính toán hoặc dùng trong luồng riêng. |
| Muốn tạo vector từ một `Document` | `EmbeddingModel.embed(document)` | Giữ nội dung trong kiểu Document của Spring AI. |
| Muốn tự quản lý việc lưu vector | `EmbeddingModel` kết hợp persistence phù hợp | Ứng dụng chịu trách nhiệm giữ vector, nội dung, metadata và vòng đời bản ghi. |
| Muốn nạp tài liệu vào kho vector | `VectorStore.add(documents)` | Vector store thường gọi embedding model đã cấu hình rồi lưu vector cùng Document. |
| Muốn tìm theo câu hỏi tự nhiên | `VectorStore.similaritySearch(request)` | Vector store nhận truy vấn và thực hiện embedding/tìm kiếm theo backend đã cấu hình. |

Ví dụ nạp tài liệu qua `VectorStore`:

```java
List<Document> documents = List.of(
    new Document(
        "Embedding biểu diễn văn bản thành vector.",
        Map.of("sourceId", "guide-01", "section", "embedding")
    ),
    new Document(
        "PGvector lưu vector trong PostgreSQL.",
        Map.of("sourceId", "guide-02", "section", "database")
    )
);

vectorStore.add(documents);
```

Trong luồng này, bạn thường không cần gọi `embeddingModel.embed` trước rồi lại truyền các Document đó vào `vectorStore.add`. Vector store sẽ tạo embedding theo cấu hình của nó. Gọi embedding trước chỉ hợp lý khi ứng dụng thực sự cần sử dụng vector riêng, hoặc đang tự triển khai quy trình lưu trữ có kiểm soát.

## 9. Các lỗi thường gặp

- **Gọi model cho từng phần tử trong vòng lặp:** tạo quá nhiều request nhỏ, tăng overhead và nguy cơ vượt rate limit. Dùng `embed(List<String>)` hoặc batch có giới hạn.
- **Gửi batch quá lớn:** provider từ chối do giới hạn input/token hoặc request timeout. Chia batch theo giới hạn thực tế và theo dõi kích thước token.
- **Không kiểm tra nội dung rỗng:** request không có giá trị hoặc bị provider từ chối. Xác thực dữ liệu trước khi gọi.
- **Cho rằng metadata luôn được embedding:** metadata có thể chỉ được lưu cùng Document. Kiểm tra `getEmbeddingContent` và `MetadataMode` của implementation đang dùng.
- **Mất ánh xạ giữa input và output:** vector không còn gắn với đúng chunk nguồn. Giữ thứ tự batch, ID và index kết quả.
- **Dùng model khác khi truy vấn:** vector query và vector dữ liệu nằm trong các không gian embedding không tương thích. Dùng cùng model/cấu hình hoặc re-embed dữ liệu khi thay đổi.
- **Lưu vector sai dimension:** schema database không khớp số chiều model. Kiểm tra dimension trước khi ghi và trong migration.
- **Embedding lại nội dung không đổi:** làm tăng chi phí và thời gian ingestion. Cân nhắc cache theo nội dung chuẩn hóa cùng model/version/config.
- **Tạo embedding trước khi gọi VectorStore.add:** vô tình gọi model hai lần. Chọn một nơi chịu trách nhiệm tạo embedding trong luồng ingestion.

## 10. Checklist tự đánh giá

- [ ] Giải thích được vai trò của `EmbeddingModel` trong Spring AI.
- [ ] Gọi được `embed(String)` và giải thích kiểu dữ liệu `float[]`.
- [ ] Tạo được vector từ `Document` và phân biệt nội dung với metadata.
- [ ] Gọi được `embed(List<String>)` để xử lý nhiều văn bản.
- [ ] Giữ được ánh xạ giữa từng input, vector và metadata nguồn.
- [ ] Biết khi nào cần `EmbeddingResponse` và `embedForResponse`.
- [ ] Chia batch theo giới hạn provider, xử lý retry và giới hạn concurrency.
- [ ] Kiểm tra số chiều, giá trị vector và số kết quả trước khi lưu.
- [ ] Phân biệt gọi `EmbeddingModel` trực tiếp với nạp tài liệu qua `VectorStore.add`.
- [ ] Bảo đảm model và cấu hình embedding tương thích giữa ingestion và retrieval.

## Tài liệu tham khảo

- [Spring AI Reference: Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring AI API: EmbeddingModel](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/embedding/EmbeddingModel.html)

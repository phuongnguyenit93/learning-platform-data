# BatchingStrategy và TokenCountBatchingStrategy trong bước tạo embeddings

Khi một tài liệu đã được đọc và chia thành các `Document` nhỏ, ứng dụng cần chuyển nội dung của chúng thành vector embedding. Nếu gửi hàng nghìn document trong một request, tổng số token có thể vượt giới hạn của embedding provider. Nếu gửi từng document một, ứng dụng lại tạo nhiều request nhỏ, tăng overhead và khó tận dụng khả năng xử lý theo lô của API.

Spring AI giải quyết bước này bằng `BatchingStrategy`. Chiến lược nhận danh sách `Document` và chia thành các nhóm con để `EmbeddingModel` xử lý lần lượt. `TokenCountBatchingStrategy` là implementation có sẵn, gom document theo ngân sách token ước lượng. Các vector store được Spring AI hỗ trợ sử dụng chiến lược này mặc định khi gọi `VectorStore.add(...)`.

Trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, cần hiểu rõ batching ở tầng embedding để tránh nhầm nó với chunking tài liệu, giới hạn số request mỗi phút hoặc xử lý song song. Batching kiểm soát kích thước từng lô document được gửi tới embedding model; nó là một phần của ingestion pipeline và ảnh hưởng đến độ ổn định, throughput cũng như chi phí vận hành.

## 1. Batching giải quyết vấn đề gì?

Giả sử một tài liệu đã được chia thành 1.000 chunk. Mỗi chunk có độ dài khác nhau: có chunk chỉ vài chục token, có chunk gần một nghìn token. Nếu ứng dụng gửi tất cả 1.000 chunk trong một lần gọi embedding API, tổng token của request có thể vượt giới hạn provider. Nếu gửi từng chunk riêng lẻ, ứng dụng phải tạo tới 1.000 request, tăng overhead mạng và có thể sử dụng API kém hiệu quả.

Batching gom nhiều document vào một request nhưng vẫn giữ tổng token trong ngân sách cấu hình:

```mermaid
flowchart TD
    A[Danh sách Document sau chunking] --> B[BatchingStrategy]
    B --> C[Batch 1: tổng token trong giới hạn]
    B --> D[Batch 2: tổng token trong giới hạn]
    B --> E[Batch 3: tổng token trong giới hạn]
    C --> F[EmbeddingModel]
    D --> F
    E --> F
    F --> G[Danh sách vector theo thứ tự Document]
    G --> H[VectorStore lưu vector và metadata]
```

Ví dụ, có 6 document với số token ước lượng lần lượt là 1.200, 2.000, 900, 1.500, 2.100 và 700. Với ngân sách 4.000 token, chiến lược có thể tạo các nhóm như sau:

| Batch | Document | Tổng token ước lượng |
|---|---|---:|
| 1 | D1, D2 | 3.200 |
| 2 | D3, D4 | 2.400 |
| 3 | D5, D6 | 2.800 |

Các nhóm cụ thể phụ thuộc thuật toán và thứ tự đầu vào. Mục tiêu là giữ tổng token mỗi batch dưới ngưỡng, không phải làm cho mọi batch có số document bằng nhau.

## 2. Phân biệt chunking, batching và concurrency

Ba khái niệm này giải quyết ba bài toán khác nhau:

| Khái niệm | Đơn vị xử lý | Mục tiêu | Ví dụ |
|---|---|---|---|
| Chunking | Nội dung của một tài liệu | Tạo đoạn có ý nghĩa để embedding và truy xuất | Chia PDF dài thành chunk 700 token |
| Batching | Nhiều `Document` đã có | Gom document vào request không vượt ngân sách token | Gom 4 chunk có tổng 3.500 token vào một request |
| Concurrency | Nhiều request hoặc tác vụ | Xử lý đồng thời để tăng throughput | Gửi tối đa 3 request embedding cùng lúc |

Chunking thay đổi ranh giới nội dung. Batching chỉ thay đổi cách nhóm các document đã tồn tại để gọi model. Concurrency điều khiển số tác vụ chạy cùng thời điểm.

Không nên dùng batching để thay thế chunking. Nếu một document đơn lẻ vượt giới hạn model, chiến lược batching không thể tự chia nội dung đó thành các đoạn ngữ nghĩa; `TokenCountBatchingStrategy` sẽ báo lỗi khi document vượt ngưỡng cấu hình. Cần xử lý tài liệu quá dài bằng splitter trước khi tạo batch.

Batching cũng không phải rate limiter. Một batch nằm trong giới hạn token vẫn có thể vượt giới hạn số input mỗi request, số request mỗi phút, token mỗi phút hoặc concurrency của provider. Các giới hạn đó cần được quản lý riêng bằng cấu hình model, rate limiter, queue hoặc cơ chế retry phù hợp.

## 3. BatchingStrategy trong Spring AI

`BatchingStrategy` nằm trong package `org.springframework.ai.embedding`. Đây là interface nhỏ với một phương thức:

```java
package org.springframework.ai.embedding;

import java.util.List;
import org.springframework.ai.document.Document;

public interface BatchingStrategy {

    List<List<Document>> batch(List<Document> documents);
}
```

Đầu vào là danh sách document cần embedding. Đầu ra là danh sách các batch, mỗi batch lại là một danh sách document. `EmbeddingModel` dùng kết quả này để gọi provider theo từng nhóm.

### Yêu cầu quan trọng: giữ nguyên thứ tự

Thứ tự document phải được bảo toàn trong toàn bộ các batch. Spring AI ánh xạ vector trả về theo thứ tự document đầu vào. Nếu một chiến lược tùy chỉnh sắp xếp lại, loại bỏ hoặc nhân đôi document, vector có thể bị ghép nhầm với nội dung hoặc metadata nguồn.

Ví dụ, đầu vào là `[D1, D2, D3, D4]`, chiến lược có thể trả về `[[D1, D2], [D3], [D4]]`. Khi ghép kết quả, thứ tự vector phải tương ứng `[V1, V2, V3, V4]`. Chiến lược không nên trả `[[D3, D1], [D2, D4]]` trừ khi tầng gọi có cơ chế định danh và khôi phục thứ tự rõ ràng.

`BatchingStrategy` chỉ định cách phân nhóm. Nó không tự gọi provider, không tạo embedding, không lưu vector và không quyết định cách chia một tài liệu dài thành chunk.

## 4. TokenCountBatchingStrategy hoạt động như thế nào?

`TokenCountBatchingStrategy` là implementation mặc định dựa trên số token ước lượng. Chiến lược dùng một `TokenCountEstimator` để ước lượng nội dung của từng `Document`, sau đó gom document theo tổng token của batch.

Quy trình khái quát:

1. Nhận danh sách `Document` theo thứ tự ban đầu.
2. Xác định nội dung sẽ được tính token và ước lượng số token cho từng document.
3. Tính ngân sách token thực tế từ giới hạn đầu vào và tỷ lệ dự phòng.
4. Duyệt lần lượt các document. Nếu thêm document tiếp theo khiến tổng token vượt ngân sách, đóng batch hiện tại và bắt đầu batch mới.
5. Nếu một document riêng lẻ vượt giới hạn được cấu hình, ném `IllegalArgumentException` vì không thể đặt document đó vào batch hợp lệ.
6. Trả về danh sách batch theo đúng thứ tự đầu vào.

Điều này có nghĩa một batch có thể chứa nhiều document ngắn, trong khi batch khác chỉ có một hoặc hai document dài. Chiến lược quan tâm đến tổng token, không cân bằng số lượng document giữa các batch.

## 5. Giới hạn token và tỷ lệ dự phòng

Tài liệu Spring AI hiện mô tả cấu hình mặc định của `TokenCountBatchingStrategy` dựa trên giới hạn input 8.191 token của nhóm OpenAI embedding model và dành 10% làm phần dự phòng.

Công thức tính ngân sách thực tế:

\[
T_{batch}=T_{max}\times(1-r)
\]

Trong đó:

- `T_max` là `maxInputTokenCount` được cấu hình.
- `r` là `reservePercentage`, biểu diễn dưới dạng tỷ lệ từ 0 đến 1.
- `T_batch` là ngân sách token mà chiến lược dùng để gom document.

Với cấu hình mặc định được tài liệu hóa:

\[
8191\times(1-0.1)=7371.9\approx7371\text{ tokens}
\]

Khoảng 10% dự phòng giúp giảm nguy cơ request vượt giới hạn do sai khác trong ước lượng token, formatter hoặc overhead không được tính đầy đủ. Con số 8.191 và 7.371 là cấu hình tham khảo gắn với OpenAI, không phải giới hạn chung cho mọi embedding provider.

Nếu provider đang dùng chỉ cho phép 2.048 token trên mỗi input hoặc có tổng token mỗi request thấp hơn, cần cấu hình theo giới hạn thực tế của provider. Đồng thời, kiểm tra giới hạn số phần tử trong một request; token budget không thay thế giới hạn số input.

### Phân biệt giới hạn một document và giới hạn toàn batch

Hai trường hợp cần được xử lý riêng:

- **Một document quá dài:** bản thân document vượt ngân sách cho phép. `TokenCountBatchingStrategy` có thể ném `IllegalArgumentException`. Cần chia nhỏ document trước bằng `TokenTextSplitter` hoặc một chiến lược chunking phù hợp.
- **Nhiều document cộng lại quá dài:** từng document riêng lẻ vẫn hợp lệ nhưng tổng token vượt ngân sách. Chiến lược đóng batch hiện tại và bắt đầu batch mới.

Ví dụ với ngân sách 7.000 token:

| Document | Token ước lượng | Kết quả |
|---|---:|---|
| D1 | 2.000 | Có thể thêm vào batch hiện tại |
| D2 | 2.500 | Tổng 4.500, vẫn hợp lệ |
| D3 | 2.800 | Tổng 7.300, phải chuyển sang batch mới |
| D4 | 7.500 | Vượt ngân sách một mình, cần chunk lại hoặc xử lý theo chính sách riêng |

## 6. Token estimator và encoding

Token count phụ thuộc tokenizer. Cùng một đoạn văn có thể được chia thành số token khác nhau giữa các model hoặc encoding. `TokenCountBatchingStrategy` có constructor nhận `EncodingType` và dùng `JTokkitTokenCountEstimator` để ước lượng token.

Một số encoding thường gặp trong JTokkit là `CL100K_BASE`, `P50K_BASE` và `O200K_BASE`. Chọn encoding gần với tokenizer của embedding model. Nếu provider dùng tokenizer khác hoặc giới hạn được tính theo cách riêng, có thể truyền implementation `TokenCountEstimator` tùy chỉnh.

Không nên dùng số ký tự hoặc số từ làm đại diện cho token count. Tiếng Việt có dấu, URL, mã nguồn, số liệu, ký hiệu và từ ghép có thể được tokenizer tách thành số token khác nhau. Ước lượng không đúng có thể khiến batch vượt giới hạn dù cấu hình trông có vẻ an toàn.

### Metadata và nội dung được tính token

`TokenCountBatchingStrategy` hỗ trợ các tham số `ContentFormatter` và `MetadataMode` trong constructor đầy đủ. Chúng quyết định cách định dạng nội dung và cách xử lý metadata khi ước lượng token. Constructor ba tham số dùng formatter mặc định của `Document` và `MetadataMode.NONE`.

Điểm cần kiểm tra là nội dung được chiến lược đếm token phải gần với nội dung mà embedding adapter thực sự gửi đến provider. Nếu ứng dụng đưa metadata vào embedding text, nhưng batching chỉ đếm phần text, ngân sách ước lượng có thể thấp hơn payload thực. Hãy cấu hình formatter/mode tương ứng và xác minh hành vi của adapter theo phiên bản Spring AI đang dùng. Việc đặt `MetadataMode` trong batching strategy chỉ điều chỉnh cách đếm; bản thân nó không bảo đảm metadata sẽ được gửi đến provider nếu embedding model không thực hiện điều đó.

## 7. Cấu hình TokenCountBatchingStrategy trong Spring Boot

Trong ứng dụng Spring Boot dùng auto-configuration, các vector store được Spring AI hỗ trợ sử dụng `TokenCountBatchingStrategy` mặc định. Có thể cung cấp một bean `BatchingStrategy` để thay thế cấu hình mặc định.

Ví dụ sau đặt giới hạn gốc 8.000 token, dự phòng 10% và dùng encoding `CL100K_BASE`:

```java
import com.knuddels.jtokkit.api.EncodingType;
import org.springframework.ai.embedding.BatchingStrategy;
import org.springframework.ai.embedding.TokenCountBatchingStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EmbeddingBatchingConfiguration {

    @Bean
    BatchingStrategy embeddingBatchingStrategy() {
        return new TokenCountBatchingStrategy(
            EncodingType.CL100K_BASE,
            8_000,
            0.1
        );
    }
}
```

Ngân sách thực tế của ví dụ là khoảng 7.200 token. Giá trị này chỉ phù hợp nếu model và endpoint đang dùng hỗ trợ giới hạn tương ứng. Nếu model có giới hạn thấp hơn, hãy giảm `maxInputTokenCount`.

Khi bean này xuất hiện trong Spring context, auto-configuration của vector store sẽ dùng chiến lược tùy chỉnh thay cho chiến lược mặc định. Theo tài liệu Spring AI, bean dùng chung này được áp dụng cho các vector store auto-configured trong application context. Nếu ứng dụng có nhiều vector store sử dụng các model với giới hạn khác nhau, không nên dùng một ngân sách chung thiếu phân biệt; hãy cấu hình từng vector store thủ công.

## 8. Gắn batching strategy khi tự tạo VectorStore

Nếu ứng dụng tự tạo `PgVectorStore`, có thể truyền chiến lược trực tiếp vào builder:

```java
import javax.sql.DataSource;

import org.springframework.ai.embedding.BatchingStrategy;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PgVectorStoreConfiguration {

    @Bean
    VectorStore vectorStore(
        DataSource dataSource,
        EmbeddingModel embeddingModel,
        BatchingStrategy batchingStrategy
    ) {
        JdbcTemplate jdbcTemplate = new JdbcTemplate(dataSource);

        return PgVectorStore.builder(jdbcTemplate, embeddingModel)
            .batchingStrategy(batchingStrategy)
            .build();
    }
}
```

Builder của các vector store hỗ trợ phương thức `batchingStrategy(...)`. Cách này hữu ích khi muốn đặt chiến lược riêng cho một store hoặc khi không dùng auto-configuration. Cần tránh đồng thời tạo nhiều bean `VectorStore` và `BatchingStrategy` không có qualifier rõ ràng, vì Spring có thể không xác định được bean phù hợp.

Nếu các vector store sử dụng embedding model khác nhau, hãy tạo mỗi store cùng một chiến lược tương ứng ngay trong cấu hình của nó. Giới hạn token của model A không nên được dùng mặc định cho model B chỉ vì cả hai cùng triển khai `EmbeddingModel`.

## 9. Tự kiểm tra cách chia batch

Có thể gọi trực tiếp `batch(...)` để kiểm tra cách chiến lược phân nhóm trước khi kết nối với provider:

```java
import java.util.List;
import java.util.Map;

import com.knuddels.jtokkit.api.EncodingType;
import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.TokenCountBatchingStrategy;

public class BatchingPreview {

    public static void main(String[] args) {
        TokenCountBatchingStrategy strategy =
            new TokenCountBatchingStrategy(
                EncodingType.CL100K_BASE,
                8_000,
                0.1
            );

        List<Document> documents = List.of(
            new Document("Nội dung tài liệu thứ nhất", Map.of("id", "D1")),
            new Document("Nội dung tài liệu thứ hai", Map.of("id", "D2")),
            new Document("Nội dung tài liệu thứ ba", Map.of("id", "D3"))
        );

        List<List<Document>> batches = strategy.batch(documents);

        for (int i = 0; i < batches.size(); i++) {
            List<String> ids = batches.get(i).stream()
                .map(document -> (String) document.getMetadata().get("id"))
                .toList();

            System.out.printf("Batch %d: %s%n", i + 1, ids);
        }
    }
}
```

Các document trong ví dụ ngắn nên có thể cùng nằm trong một batch. Để kiểm tra ngưỡng, hãy tạo dữ liệu mẫu với độ dài token khác nhau bằng tokenizer phù hợp, sau đó xác minh:

- Tổng token ước lượng của mỗi batch không vượt ngân sách.
- Một document riêng lẻ vượt ngưỡng tạo lỗi rõ ràng.
- Không có document nào bị bỏ hoặc lặp lại.
- Thứ tự document sau khi ghép các batch giống thứ tự đầu vào.
- Kết quả vẫn đúng khi metadata được bật/tắt trong nội dung embedding.

Không nên kiểm tra chỉ bằng `String.length()`, vì số ký tự không tương đương số token.

## 10. Khi nào cần TokenCountEstimator tùy chỉnh?

Encoding có sẵn phù hợp khi tokenizer của model tương ứng với một encoding mà JTokkit hỗ trợ. Nếu provider sử dụng tokenizer riêng, một cách đếm token khác hoặc formatter đặc thù, có thể triển khai `TokenCountEstimator` rồi truyền vào constructor đầy đủ:

```java
import org.springframework.ai.document.Document;
import org.springframework.ai.document.MetadataMode;
import org.springframework.ai.embedding.TokenCountBatchingStrategy;
import org.springframework.ai.tokenizer.TokenCountEstimator;

TokenCountEstimator estimator = new ProviderTokenCountEstimator();

TokenCountBatchingStrategy strategy = new TokenCountBatchingStrategy(
    estimator,
    4_000,
    0.1,
    Document.DEFAULT_CONTENT_FORMATTER,
    MetadataMode.NONE
);
```

`ProviderTokenCountEstimator` trong ví dụ là implementation do ứng dụng cung cấp, không phải class có sẵn của Spring AI. Implementation này cần đếm đúng nội dung mà model nhận được. Với provider có API đếm token từ xa, không nên gọi endpoint đếm token cho từng document nếu điều đó làm tăng độ trễ hoặc chi phí đáng kể; cân nhắc tokenizer local, cache kết quả hoặc quy tắc ước lượng có khoảng dự phòng.

Một `BatchingStrategy` tùy chỉnh cũng có thể áp dụng thêm giới hạn số document mỗi batch, nhóm theo model hoặc xử lý các quy tắc nghiệp vụ riêng. Dù chọn cách nào, cần giữ thứ tự đầu vào và bảo đảm mọi document được trả về đúng một lần.

## 11. Auto-truncation và trường hợp ngoại lệ

Một số embedding provider hỗ trợ tự cắt nội dung vượt giới hạn, ví dụ `autoTruncate`. Khi bật, provider có thể cắt phần văn bản vượt giới hạn rồi vẫn trả embedding. Trong trường hợp đó, `TokenCountBatchingStrategy` vẫn có thể chặn document trước khi provider nhận request nếu giới hạn của batching strategy thấp hơn độ dài document.

Tài liệu Spring AI mô tả một cách cấu hình đặc biệt: khi chủ động dùng auto-truncation, đặt `maxInputTokenCount` của batching strategy cao hơn nhiều so với giới hạn model để chiến lược không từ chối document trước, rồi để provider tự cắt. Đây là cấu hình ngoại lệ và chỉ nên dùng khi đã chấp nhận việc nội dung bị mất.

Ví dụ minh họa của tài liệu Spring AI dùng giới hạn batching 132.900 token cho model Vertex AI có giới hạn thực tế 20.000 token khi `autoTruncate(true)` được bật. Không sao chép các con số này sang provider khác. Cần kiểm tra chính xác giới hạn model và khả năng truncation của adapter đang dùng.

Auto-truncation có thể làm mất phần cuối của tài liệu mà không tạo lỗi rõ ràng. Với RAG cần bảo toàn bằng chứng, nên chunk tài liệu trước khi embedding. Nếu vẫn dùng truncation, hãy theo dõi cảnh báo, đánh giá nội dung bị cắt và ghi rõ chính sách trong cấu hình vận hành.

## 12. Những điều BatchingStrategy không giải quyết

`BatchingStrategy` là một thành phần nhỏ trong pipeline. Nó không thay thế các cơ chế sau:

| Nhu cầu | Cơ chế phù hợp |
|---|---|
| Tài liệu dài vượt giới hạn một input | `TokenTextSplitter` hoặc chunker theo cấu trúc/ngữ nghĩa |
| Giới hạn số request mỗi phút | Rate limiter hoặc quota controller |
| Giới hạn số request chạy đồng thời | Concurrency limiter, worker pool hoặc queue |
| Retry khi timeout hoặc rate limit tạm thời | Retry policy với backoff và jitter |
| Tránh embedding lại cùng nội dung | Checksum, cache hoặc idempotent ingestion |
| Cập nhật/xóa vector theo phiên bản tài liệu | Quản lý ID, metadata filter và lifecycle index |
| Đánh giá chất lượng embedding và retrieval | Bộ dữ liệu truy vấn, Recall@K, Precision@K và kiểm tra citation |

Không nên tăng ngân sách token của batch chỉ để giảm số lần gọi API nếu điều đó vượt giới hạn provider. Batch lớn có thể giảm overhead, nhưng cũng làm tăng kích thước request, thời gian chờ, rủi ro lỗi và số document bị ảnh hưởng khi request thất bại.

## 13. Xử lý lỗi và quan sát vận hành

Các lỗi thường gặp:

| Hiện tượng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| `IllegalArgumentException` khi chia batch | Một document vượt ngân sách token | Kiểm tra token count và chia document trước khi batching |
| Provider báo request quá lớn | Tokenizer ước lượng không khớp, metadata không được tính hoặc provider có giới hạn khác | Dùng tokenizer phù hợp, giảm ngân sách và xác nhận payload thực tế |
| HTTP 429 / rate limit | Tốc độ hoặc số request vượt quota | Thêm rate limiter, queue và retry có backoff; giảm concurrency |
| Timeout ở batch lớn | Request chứa nhiều document hoặc provider phản hồi chậm | Giảm ngân sách, theo dõi latency và điều chỉnh concurrency |
| Vector bị ghép sai document | Custom strategy đổi thứ tự hoặc loại document | Bảo toàn thứ tự, kiểm tra ID và mapping sau từng batch |
| Embedding thiếu nội dung metadata | Nội dung đếm token khác nội dung model thực sự nhận | Kiểm tra `ContentFormatter`, `MetadataMode` và hành vi adapter |
| Một batch thất bại làm ingestion dừng | Không có cơ chế ghi nhận trạng thái theo batch | Lưu batch ID, document ID và trạng thái để có thể tiếp tục an toàn |

Nên ghi nhận các chỉ số sau trong ingestion:

- Số document đầu vào và số document được phân vào batch.
- Số batch tạo ra và số document trong mỗi batch.
- Token ước lượng mỗi document và tổng token mỗi batch.
- Thời gian xử lý, số lần retry, loại lỗi và mã request của provider nếu có.
- Token usage thực tế do provider trả về, nếu adapter cung cấp.
- Số document thành công, thất bại và đang chờ xử lý lại.

Không ghi API key hoặc toàn bộ nội dung tài liệu nhạy cảm vào log. Dùng document ID, chunk ID và batch ID để truy vết.

## 14. Checklist chọn và triển khai batching strategy

- [ ] Đã xác định model/provider và giới hạn token thực tế.
- [ ] Đã phân biệt giới hạn token mỗi input, tổng token mỗi request và số input mỗi request.
- [ ] Đã chọn tokenizer hoặc `TokenCountEstimator` phù hợp.
- [ ] Đã đặt `maxInputTokenCount` thấp hơn hoặc bằng giới hạn model, có khoảng dự phòng.
- [ ] Đã kiểm tra nội dung được tính token có khớp với nội dung gửi đến provider hay không.
- [ ] Đã xác nhận document quá dài được chunk trước khi batching.
- [ ] Custom strategy giữ nguyên thứ tự và không bỏ/lặp document.
- [ ] Đã kiểm thử batch bằng dữ liệu có độ dài token khác nhau.
- [ ] Đã cấu hình riêng nếu nhiều vector store dùng các model có giới hạn khác nhau.
- [ ] Đã tách batching khỏi rate limit, concurrency và retry policy.
- [ ] Đã có log/metrics để theo dõi batch size, token, latency, lỗi và token usage.
- [ ] Đã đánh giá chi phí, throughput và tỷ lệ thất bại trên dữ liệu ingestion thực tế.

`BatchingStrategy` cung cấp điểm mở rộng để Spring AI chia danh sách document thành các nhóm phù hợp trước khi gọi embedding model. `TokenCountBatchingStrategy` là lựa chọn mặc định hữu ích khi tokenizer và giới hạn model tương thích với cấu hình của nó. Hãy điều chỉnh ngân sách token theo provider, giữ thứ tự document, xử lý riêng document quá dài và theo dõi giới hạn request/rate/concurrency để ingestion pipeline ổn định.

## 15. Tài liệu tham khảo

- [Spring AI — Vector Databases: Batching Strategy](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): cơ chế batching, cấu hình mặc định, tùy chỉnh, auto-truncation và tích hợp với vector store.
- [Spring AI — Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html): `EmbeddingModel`, `embed(List<Document>, EmbeddingOptions, BatchingStrategy)` và `EmbeddingResponse`.
- [Spring AI — BatchingStrategy API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/BatchingStrategy.html): hợp đồng `batch(List<Document>)` và yêu cầu giữ thứ tự.
- [Spring AI — TokenCountBatchingStrategy API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/embedding/TokenCountBatchingStrategy.html): constructor, token estimator, giới hạn và tỷ lệ dự phòng.
- [Spring AI — VectorStore.Builder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.Builder.html): cấu hình `batchingStrategy(...)` khi tự tạo vector store.
- [Spring AI — Embedding Model implementations](https://docs.spring.io/spring-ai/reference/api/embeddings.html#_available_implementations): các provider có thể dùng với `EmbeddingModel`.

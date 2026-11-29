# Chuẩn bị collection Qdrant với số chiều và phép đo tương thích

Trước khi đưa embedding vào Qdrant, bạn cần tạo collection có cấu hình vector phù hợp với `EmbeddingModel` của ứng dụng. Hai thông số quan trọng nhất là **số chiều (vector size)** và **phép đo khoảng cách (distance metric)**. Số chiều phải bằng độ dài vector mà model thực sự trả về; metric phải phù hợp với cách model được huấn luyện và cách ứng dụng muốn xếp hạng kết quả.

Nếu collection được tạo với sai số chiều, Qdrant sẽ từ chối vector có độ dài không khớp. Nếu chọn sai metric, thao tác ghi và truy vấn vẫn có thể chạy nhưng thứ tự kết quả không còn phản ánh đúng mục tiêu ngữ nghĩa. Với module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, hãy xác định model, kiểm tra vector mẫu, tạo collection, đọc lại cấu hình và sau đó mới kết nối `QdrantVectorStore`.

## 1. Collection, point, vector và payload

Qdrant tổ chức dữ liệu theo collection. Một collection là tập hợp các point; mỗi point có ID, một hoặc nhiều vector và payload tùy chọn.

```mermaid
flowchart TD
    A["Qdrant instance"] --> B["Collection: knowledge_chunks"]
    B --> C["Point 1"]
    B --> D["Point 2"]
    B --> E["Point N"]
    C --> F["Vector: 1536 dimensions"]
    C --> G["Payload: text, sourceId, tenantId..."]
    D --> H["Vector: 1536 dimensions"]
    D --> I["Payload"]
```

Với collection chỉ có một dense vector không đặt tên, các vector trong collection phải có cùng số chiều và được so sánh bằng metric đã chọn khi tạo collection. Payload giữ nội dung tài liệu hoặc metadata như `sourceId`, `tenantId`, `category`, `page` và `chunkIndex`; payload không làm thay đổi số chiều của vector.

Spring AI ánh xạ `Document` sang point của Qdrant. Nội dung được lưu trong payload field (mặc định là `doc_content`), metadata được lưu kèm, còn embedding được lưu trong vector field. ID của `Document` được dùng làm định danh point theo implementation của `QdrantVectorStore`.

## 2. Vector size là gì?

Vector size là số phần tử số thực trong embedding. Nếu model trả về:

```text
[0.12, -0.08, 0.31, 0.44, ...]
```

và mảng có 1.536 phần tử, vector size là `1536`. Số chiều không phải số ký tự, số từ, số chunk hoặc kích thước payload.

Ví dụ, một embedding model có thể trả vector 384 chiều, model khác 768 hoặc 1.536 chiều. Cùng một họ model cũng có thể cung cấp nhiều cấu hình kích thước đầu ra. Vì vậy, không lấy một con số quen thuộc từ ví dụ trên mạng rồi mặc định đó là dimension của model đang dùng.

Trong collection single-vector, Qdrant kiểm tra số chiều của vector khi ghi và khi tìm kiếm bằng vector. Mỗi vector gửi lên phải có đúng số phần tử đã khai báo trong cấu hình collection.

## 3. Xác định số chiều từ EmbeddingModel

Spring AI định nghĩa `EmbeddingModel.dimensions()` để lấy số chiều embedding. API mặc định có thể gọi endpoint embedding để xác định kích thước nếu implementation không biết trước dimension; các implementation biết trước có thể override phương thức này.

```java
import org.springframework.ai.embedding.EmbeddingModel;

public int getEmbeddingDimensions(EmbeddingModel embeddingModel) {
    return embeddingModel.dimensions();
}
```

Khi tích hợp với provider có tùy chọn giảm số chiều đầu ra, hãy bảo đảm `EmbeddingModel` đã được cấu hình đúng tùy chọn đó trước khi đọc dimension. Ví dụ, nếu model gốc có 3.072 chiều nhưng ứng dụng yêu cầu output dimension 1.536, collection phải khai báo 1.536 và query cũng phải dùng cùng cấu hình output.

### 3.1. Kiểm tra bằng vector mẫu

Một cách kiểm tra trực tiếp là tạo một embedding thử rồi đo độ dài mảng:

```java
import org.springframework.ai.embedding.EmbeddingModel;

public void verifyEmbeddingDimensions(
        EmbeddingModel embeddingModel,
        int expectedDimensions) {

    float[] probe = embeddingModel.embed("Qdrant vector dimension check");

    if (probe.length != expectedDimensions) {
        throw new IllegalStateException(
            "Embedding dimension mismatch: expected " + expectedDimensions
                + " but model returned " + probe.length
        );
    }
}
```

Đây là kiểm tra một lần khi khởi tạo hoặc trong integration test, không phải thao tác cần lặp lại cho mỗi request. Gọi model để tạo vector mẫu có thể phát sinh request và chi phí; trong môi trường production, có thể dùng dimension đã được xác nhận từ cấu hình model và chỉ kiểm tra lại khi thay model/version.

### 3.2. Không nhầm dimension với model identity

Hai model có thể cùng trả vector 1.536 chiều nhưng vẫn tạo ra hai không gian embedding khác nhau. Số chiều bằng nhau chỉ xác nhận hình dạng dữ liệu tương thích, không bảo đảm vector có thể so sánh ngữ nghĩa.

Hãy quản lý cùng nhau các thông tin:

- Nhà cung cấp, tên model và revision/model snapshot.
- Output dimension hoặc tùy chọn giảm chiều.
- Cấu hình preprocessing và loại input (document/query) nếu model phân biệt.
- Metric mà model được huấn luyện hoặc khuyến nghị sử dụng.
- Quy tắc chuẩn hóa vector nếu ứng dụng tự xử lý.

Nếu đổi model nhưng giữ nguyên dimension, bạn vẫn cần đánh giá lại retrieval và thường phải tạo lại embedding. Không trộn vector từ hai model không tương thích chỉ vì chúng có cùng số phần tử.

## 4. Distance metric quyết định cách Qdrant so sánh vector

Metric được khai báo trong vector configuration của collection. Qdrant hỗ trợ các metric dense phổ biến sau:

| Metric Qdrant | Ý nghĩa | Đặc điểm |
|---|---|---|
| `Cosine` | Độ tương đồng theo góc giữa hai vector. | Ít nhạy với độ lớn vector; thường được dùng cho text embedding. Qdrant chuẩn hóa vector khi nạp để tối ưu tìm kiếm cosine. |
| `Dot` | Tích vô hướng (dot product). | Xét cả hướng và độ lớn; có thể hiệu quả khi model tạo vector unit-normalized và được huấn luyện cho dot product. |
| `Euclid` | Khoảng cách Euclidean/L2. | Đo khoảng cách hình học tuyệt đối, nhạy với độ lớn vector. |
| `Manhattan` | Tổng trị tuyệt đối chênh lệch theo từng chiều (L1). | Phù hợp khi cách huấn luyện/model được thiết kế cho L1. |

Không chọn metric chỉ vì một metric nghe có vẻ phổ biến hoặc cho score dễ đọc. Ưu tiên tài liệu của embedding model và kết quả đánh giá trên bộ truy vấn đại diện.

### 4.1. Cosine

Cosine đo góc giữa vector query và vector lưu trữ. Với nhiều sentence embedding model, hướng vector mang thông tin ngữ nghĩa nên cosine là lựa chọn thông dụng.

Qdrant triển khai cosine bằng dot product trên các vector đã chuẩn hóa. Vector được tự động chuẩn hóa khi upload vào collection cosine. Vì thế, không cần tự chuẩn hóa lần nữa nếu không có yêu cầu riêng của model hoặc pipeline.

### 4.2. Dot product

Dot product tính tổng tích từng cặp thành phần. Độ lớn vector có ảnh hưởng đến kết quả. Nếu model tạo vector có norm bằng 1 và được huấn luyện để dùng dot product, thứ tự có thể tương đương cosine; nhưng không nên tự giả định điều đó cho mọi model.

### 4.3. Euclid

Euclidean distance đo khoảng cách L2. Hai vector càng gần nhau thì khoảng cách càng nhỏ. Metric này nhạy với scale và norm của vector; hãy dùng khi model được huấn luyện hoặc tài liệu khuyến nghị dùng L2.

### 4.4. Manhattan

Manhattan distance cộng trị tuyệt đối chênh lệch ở từng chiều. Đây là metric L1, đôi khi phù hợp với mô hình hoặc dữ liệu được huấn luyện cho cách đo này. Qdrant hỗ trợ `Manhattan` từ phiên bản 1.7.

## 5. Chọn metric theo embedding model

Quy trình lựa chọn nên dựa trên hợp đồng của model:

1. Đọc tài liệu model để xác định metric được khuyến nghị hoặc dùng trong huấn luyện.
2. Kiểm tra model có chuẩn hóa vector đầu ra hay không.
3. Xác nhận query embedding và document embedding dùng cùng model/version và cấu hình.
4. Tạo một tập query có nhãn relevance, chạy thử các metric khả thi nếu tài liệu model cho phép.
5. So sánh Recall@K, nDCG@K, Precision@K và latency.
6. Chọn metric rồi tạo collection; ghi lại quyết định cùng model/version.

Với một model sentence embedding thông dụng, có thể bắt đầu thử `Cosine`. Với model được huấn luyện cho dot product hoặc L2, hãy dùng metric tương ứng. Metric không thay thế bước đánh giá retrieval.

## 6. Tạo collection bằng REST API

Giả sử model trả vector 1.536 chiều và tài liệu model khuyến nghị cosine. Có thể tạo collection qua HTTP API của Qdrant:

```bash
curl -X PUT "http://localhost:6333/collections/knowledge_chunks" \
  -H "Content-Type: application/json" \
  -d '{
    "vectors": {
      "size": 1536,
      "distance": "Cosine"
    }
  }'
```

`1536` chỉ là số minh họa. Thay bằng dimension đã xác minh từ `EmbeddingModel`. Nếu dùng Qdrant Cloud hoặc instance có bật API key, thêm header `api-key` theo hướng dẫn bảo mật của môi trường.

REST API thường được expose ở cổng HTTP `6333`; Spring AI Qdrant client mặc định kết nối gRPC ở cổng `6334`. Cần phân biệt cổng dùng để tạo/kiểm tra collection qua REST với cổng mà ứng dụng Spring AI dùng để giao tiếp gRPC.

## 7. Tạo collection bằng Qdrant Java client

Qdrant Java client có thể tạo collection trực tiếp qua gRPC:

```java
import io.qdrant.client.QdrantClient;
import io.qdrant.client.QdrantGrpcClient;
import io.qdrant.client.grpc.Collections.Distance;
import io.qdrant.client.grpc.Collections.VectorParams;

public class QdrantCollectionSetup {

    public void createKnowledgeCollection() throws Exception {
        QdrantClient client = new QdrantClient(
            QdrantGrpcClient.newBuilder("localhost", 6334, false).build()
        );

        client.createCollectionAsync(
            "knowledge_chunks",
            VectorParams.newBuilder()
                .setSize(1536)
                .setDistance(Distance.Cosine)
                .build()
        ).get();
    }
}
```

Ví dụ giả định Qdrant đang chạy local không bật TLS và model thực sự trả vector 1.536 chiều. Khi kết nối Qdrant Cloud hoặc môi trường production, cấu hình TLS, API key, timeout và quản lý vòng đời client theo hướng dẫn của phiên bản Java client đang dùng.

Không chạy lệnh tạo collection lặp lại một cách mù quáng trong mọi lần khởi động. Trong ứng dụng thật, cần kiểm tra collection đã tồn tại và xác minh cấu hình của nó; nếu đã tồn tại thì không tạo mới hoặc xóa dữ liệu chỉ để làm cho startup thành công.

## 8. Đọc lại collection info để xác minh

Sau khi tạo collection, gọi API:

```bash
curl "http://localhost:6333/collections/knowledge_chunks"
```

Trong response, kiểm tra `config.params.vectors.size` và `config.params.vectors.distance`. Ví dụ cấu hình mong đợi:

```json
{
  "result": {
    "config": {
      "params": {
        "vectors": {
          "size": 1536,
          "distance": "Cosine"
        }
      }
    },
    "status": "green"
  },
  "status": "ok"
}
```

Response trên được rút gọn để minh họa; Qdrant còn trả các thông tin như HNSW config, optimizer config, số shard và payload schema. `green` cho biết collection sẵn sàng; khi dữ liệu mới đang được tối ưu, trạng thái có thể tạm thời là `yellow`. Trạng thái `red` biểu thị lỗi cần điều tra.

Đừng dùng `points_count` hoặc `indexed_vectors_count` như số đếm chính xác ngay sau mỗi lần ghi. Qdrant mô tả các trường này là số liệu gần đúng và có thể thay đổi trong quá trình tối ưu nội bộ.

## 9. Cấu hình QdrantVectorStore trong Spring AI

Spring AI 2.1 cung cấp starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-qdrant</artifactId>
</dependency>
```

Quản lý phiên bản bằng Spring AI BOM phù hợp với phiên bản Spring Boot của dự án. Cấu hình kết nối trong `application.yml`:

```yaml
spring:
  ai:
    vectorstore:
      qdrant:
        host: localhost
        port: 6334
        collection-name: knowledge_chunks
        content-field-name: doc_content
        use-tls: false
        initialize-schema: false
        dimensions: 1536
```

Các trường quan trọng:

| Property | Vai trò |
|---|---|
| `host` | Hostname/IP của Qdrant. |
| `port` | Cổng gRPC; mặc định `6334`. |
| `collection-name` | Tên collection Spring AI sẽ sử dụng. |
| `content-field-name` | Payload field chứa nội dung; mặc định `doc_content`. |
| `use-tls` | Bật TLS cho kết nối phù hợp với môi trường. |
| `initialize-schema` | Cho phép Spring AI tự tạo collection khi cần. Mặc định hiện hành là `false`. |
| `dimensions` | Dimension của collection; dùng khi initialize schema và để kiểm tra vector trong một số luồng upsert. |

Trong ví dụ, collection đã được tạo thủ công với `size=1536` và `distance=Cosine`, vì vậy `initialize-schema` đặt `false`. Giá trị `dimensions` phải khớp với collection và model.

### 9.1. Khi nào bật initialize-schema?

Spring AI có thể tự khởi tạo schema nếu `initialize-schema=true` trong properties hoặc `.initializeSchema(true)` trong builder. Khi collection chưa tồn tại, `QdrantVectorStore` tạo collection bằng cosine similarity và dimension đã cấu hình; nếu không cấu hình dimension, implementation có thể lấy từ `EmbeddingModel`.

Khả năng tự tạo schema thuận tiện cho demo hoặc môi trường cần khởi tạo tự động với cosine. Nếu model yêu cầu `Dot`, `Euclid` hoặc `Manhattan`, hãy tạo collection trước bằng Qdrant API với metric chính xác rồi kết nối Spring AI tới collection hiện có. Đừng bật auto initialization với giả định nó sẽ tự suy ra metric từ model; cấu hình hiện hành của Spring AI dùng `Cosine` khi tự tạo collection.

Trong Spring AI 2.1, schema initialization đã chuyển sang opt-in và mặc định là `false`; các phiên bản cũ có thể có hành vi mặc định khác. Luôn kiểm tra tài liệu đúng phiên bản BOM của dự án.

### 9.2. Dùng QdrantVectorStore trong service

Sau khi cấu hình bean `EmbeddingModel` và Qdrant, service có thể dùng interface chung:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeVectorService {

    private final VectorStore vectorStore;

    public KnowledgeVectorService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void index() {
        vectorStore.add(List.of(
            new Document(
                "qdrant-intro-001",
                "Qdrant lưu vector trong collection và tìm kiếm theo distance metric.",
                Map.of("sourceId", "qdrant-guide", "section", "intro")
            )
        ));
    }

    public List<Document> search(String question) {
        return vectorStore.similaritySearch(
            SearchRequest.builder()
                .query(question)
                .topK(5)
                .build()
        );
    }
}
```

Khi gọi `add`, Spring AI dùng `EmbeddingModel` đã cấu hình để tạo vector cho `Document`, rồi gửi point vào collection. Khi tìm kiếm bằng query text, model tương ứng tạo query vector. Hai luồng phải dùng embedding space tương thích với vector đã lưu.

## 10. Kiểm tra dimension trước khi ghi dữ liệu

Một quy trình startup hoặc deployment check có thể xác minh cấu hình theo ba phía:

1. Dimension khai báo trong cấu hình ứng dụng.
2. Dimension trả về từ embedding model hoặc vector mẫu.
3. Dimension đọc từ collection info của Qdrant.

Ví dụ bảng kiểm:

| Nguồn | Giá trị ví dụ | Kết quả mong đợi |
|---|---:|---|
| `spring.ai.vectorstore.qdrant.dimensions` | 1536 | Giá trị đã thống nhất trong cấu hình. |
| `embeddingModel.dimensions()` | 1536 | Khớp dimension dự kiến. |
| `embeddingModel.embed(text).length` | 1536 | Vector mẫu có đúng độ dài. |
| Qdrant `config.params.vectors.size` | 1536 | Collection chấp nhận vector model. |

Nếu bất kỳ giá trị nào khác nhau, dừng indexing và xử lý cấu hình. Không cố ép vector bằng cách thêm số 0, cắt bớt phần tử hoặc padding để vừa collection; thao tác đó làm thay đổi biểu diễn mà model tạo ra.

Nếu dùng named vectors, kiểm tra dimension theo từng vector name. Không chỉ kiểm tra một `size` chung cho toàn collection.

## 11. Named vectors khi cần nhiều embedding trong một point

Qdrant hỗ trợ named vectors. Mỗi vector name trong cùng point có thể có dimension và metric riêng. Tính năng này hữu ích khi một point cần nhiều biểu diễn, ví dụ vector văn bản, vector hình ảnh hoặc hai embedding model phục vụ hai kiểu truy vấn.

Ví dụ tạo collection có hai dense named vectors:

```json
{
  "vectors": {
    "text_v1": {
      "size": 1536,
      "distance": "Cosine"
    },
    "image_v1": {
      "size": 768,
      "distance": "Dot"
    }
  }
}
```

Mỗi point có thể chứa vector theo tên tương ứng. Khi query bằng Qdrant API, request phải chọn vector name phù hợp. Không thể lấy vector text 1.536 chiều rồi tìm trong cấu hình `image_v1` 768 chiều.

Spring AI `QdrantVectorStore` abstraction trong ví dụ cơ bản hướng tới một vector space được cấu hình cho store. Nếu cần lựa chọn named vector hoặc truy vấn nhiều vector theo cách riêng của Qdrant, hãy kiểm tra capability của đúng phiên bản Spring AI; nếu adapter không expose tùy chọn đó, dùng Qdrant native client trong một adapter chuyên biệt thay vì giả định `VectorStore` tự chọn vector name.

## 12. Dimension hoặc metric thay đổi: cần kế hoạch migration

Với một collection single-vector hiện có, không thể đơn giản gửi vector có dimension khác hoặc yêu cầu metric khác rồi mong Qdrant tự đổi schema. Vector size và distance là một phần của cấu hình vector đã tạo.

Nếu model mới thay dimension hoặc metric, có hai hướng phổ biến:

### 12.1. Tạo collection mới và chuyển bằng alias

1. Tạo collection mới với dimension và metric đúng cho model mới.
2. Re-embed dữ liệu nguồn và ghi vào collection mới.
3. Chạy bộ truy vấn đánh giá để xác nhận chất lượng và latency.
4. Cập nhật alias trỏ từ collection cũ sang collection mới bằng thao tác alias của Qdrant.
5. Theo dõi sau chuyển đổi, giữ collection cũ trong khoảng rollback rồi mới xóa.

Ví dụ tạo alias:

```json
{
  "actions": [
    {
      "create_alias": {
        "collection_name": "knowledge_chunks_v2",
        "alias_name": "knowledge_chunks_current"
      }
    }
  ]
}
```

Qdrant hỗ trợ cập nhật alias theo thao tác nguyên tử. Ứng dụng có thể dùng alias ổn định thay vì gắn cứng tên collection version cụ thể.

### 12.2. Thêm named vector mới nếu phiên bản Qdrant hỗ trợ

Từ Qdrant 1.18.0, có thể thêm hoặc xóa named vector trong schema collection hiện có. Cách này hỗ trợ migration model: thêm vector name mới với dimension/metric mới, re-embed các point vào vector mới, chuyển query sang vector mới rồi xóa vector cũ khi hoàn tất.

Điều này không có nghĩa sửa dimension/metric của vector cũ tại chỗ. Bạn đang thêm một vector space mới bên cạnh vector hiện tại. Cần bảo đảm tất cả point đã được nạp vector mới trước khi chuyển query; những point chưa được re-embed sẽ không có giá trị cho named vector mới.

## 13. Các lỗi thường gặp khi tạo collection

- **Hardcode dimension từ ví dụ:** model thực tế có thể trả số chiều khác. Đo vector từ `EmbeddingModel` và đọc collection info.
- **Lấy dimension từ tên model:** model có nhiều biến thể hoặc output dimension tùy chỉnh. Kiểm tra cấu hình runtime thực tế.
- **Chọn metric theo cảm tính:** metric không phù hợp với cách model huấn luyện có thể làm ranking kém. Theo tài liệu model và benchmark retrieval.
- **Bật initialize-schema rồi kỳ vọng tự chọn metric:** Spring AI tạo collection với cosine khi tự khởi tạo. Tạo collection trước nếu cần metric khác.
- **Bật initialize-schema cho collection hiện hữu:** có thể dẫn tới hành vi khởi tạo không mong muốn theo phiên bản/implementation. Đặt `false` khi collection đã được quản lý riêng.
- **Dùng sai cổng:** REST API thường ở `6333`, Spring AI client mặc định dùng gRPC `6334`. Kiểm tra endpoint và TLS.
- **Model indexing và query không đồng nhất:** vector có cùng dimension nhưng khác embedding space. Dùng cùng model/version và cấu hình.
- **Đổi dimension nhưng giữ collection cũ:** Qdrant từ chối vector không đúng size. Tạo collection mới hoặc thêm named vector mới theo quy trình migration.
- **Nhầm payload field với vector field:** `content-field-name` chỉ cấu hình field chứa text, không thay đổi dimension hoặc metric.
- **Tạo nhiều collection không cần thiết:** mỗi collection có overhead quản lý và tài nguyên. Đánh giá payload-based multitenancy trước khi tách collection theo tenant.
- **Không xác minh collection sau khi tạo:** cấu hình thực tế có thể khác file properties. Gọi collection info và so sánh `size`/`distance`.

## 14. Checklist trước khi ingestion

- [ ] Đã xác định embedding provider, model, revision và output dimension.
- [ ] Đã xác minh dimension bằng `EmbeddingModel.dimensions()` hoặc vector mẫu.
- [ ] Đã đọc tài liệu model để chọn cosine, dot, Euclid hoặc Manhattan.
- [ ] Đã thống nhất model/version và metric giữa indexing với query.
- [ ] Đã tạo collection với `vectors.size` và `vectors.distance` chính xác.
- [ ] Đã gọi `GET /collections/{name}` để kiểm tra cấu hình sau tạo.
- [ ] Đã cấu hình `collection-name`, gRPC port, TLS và API key đúng môi trường.
- [ ] Đã đặt `initialize-schema=false` nếu collection được tạo/quản lý bên ngoài Spring AI.
- [ ] Đã cấu hình `dimensions` khớp model và collection khi dùng Spring AI 2.1.
- [ ] Đã xác nhận `content-field-name` khớp payload schema nếu dùng collection có sẵn.
- [ ] Đã quyết định có cần named vectors hay chỉ một dense vector.
- [ ] Đã có kế hoạch reindex/alias nếu model, dimension hoặc metric thay đổi.
- [ ] Đã chạy thử add/search với một vài Document trước khi ingest toàn bộ corpus.

Collection Qdrant là hợp đồng lưu trữ cho vector: số chiều xác định hình dạng vector được chấp nhận, còn distance metric xác định cách xếp hạng. Khi hai thông số này khớp với embedding model và được xác minh trước khi ingestion, Spring AI có thể thêm và truy xuất `Document` ổn định mà không phải xử lý lỗi schema giữa một đợt nạp dữ liệu lớn.

## Tài liệu tham khảo

- [Qdrant Documentation: Collections](https://qdrant.tech/documentation/manage-data/collections/)
- [Qdrant Documentation: Vectors](https://qdrant.tech/documentation/manage-data/vectors/)
- [Qdrant Documentation: Distance Metrics](https://qdrant.tech/course/beginners/module-2/distance-metrics/)
- [Qdrant API: Create Collection](https://api.qdrant.tech/api-reference/collections/create-collection)
- [Spring AI Reference: Qdrant Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html)
- [Spring AI API: EmbeddingModel](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingModel.html)

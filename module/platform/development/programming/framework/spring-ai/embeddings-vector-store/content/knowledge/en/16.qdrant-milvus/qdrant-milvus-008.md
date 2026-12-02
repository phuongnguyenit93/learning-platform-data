# Đối chiếu thao tác ghi, tìm kiếm và xóa trên cùng bộ dữ liệu

Spring AI cung cấp abstraction `VectorStore` để ứng dụng ghi `Document`, tìm kiếm theo độ tương đồng và xóa dữ liệu mà không phải gọi trực tiếp API của từng vector database. Qdrant và Milvus đều triển khai abstraction này, nhưng cách lưu bản ghi, tạo chỉ mục, xử lý ghi lặp, tìm kiếm và bảo đảm khả năng nhìn thấy dữ liệu sau khi cập nhật có những khác biệt quan trọng.

Muốn so sánh công bằng, cần đưa cùng một tập document, cùng embedding model, cùng dimensions, metadata, metric và câu hỏi vào hai backend. Sau đó đo kết quả retrieval, latency và hành vi cập nhật/xóa. Việc chỉ gọi cùng một phương thức Java không có nghĩa hai backend có cùng ngữ nghĩa vận hành.

Bài học này sử dụng Spring AI 2.1.0 làm mốc cho phần tích hợp và đối chiếu với API Qdrant, Milvus hiện hành. Các khác biệt phụ thuộc phiên bản được ghi rõ để tránh nhầm hành vi của database native với hành vi adapter Spring AI.

## 1. Cùng VectorStore API nhưng khác mô hình lưu trữ

Ở tầng ứng dụng, cả hai backend đều có thể được sử dụng qua các phương thức chung:

| Nhu cầu | Spring AI API |
|---|---|
| Ghi document và tạo embedding | `vectorStore.add(List<Document>)` |
| Tìm kiếm tương đồng | `vectorStore.similaritySearch(SearchRequest)` |
| Xóa theo ID | `vectorStore.delete(List<String>)` |
| Xóa theo metadata filter | `vectorStore.delete(Filter.Expression)` |
| Ghi với embedding đã được tạo trước | `vectorStore.upsert(...)` nếu implementation hỗ trợ |

Qdrant tổ chức dữ liệu thành **point**. Một point gồm ID, một hoặc nhiều vector và payload tùy chọn. Payload thường chứa text cùng metadata của document. Collection định nghĩa vector và cấu hình tìm kiếm.

Milvus tổ chức dữ liệu thành **entity** trong collection có schema. Một entity thường gồm primary key, content, metadata JSON và vector field. Collection định nghĩa kiểu dữ liệu, dimensions, index và metric; partition có thể dùng để giới hạn phạm vi thao tác.

```mermaid
flowchart TD
    A[Document trong Spring AI] --> B[EmbeddingModel]
    B --> C[VectorStore API]
    C --> D[QdrantVectorStore]
    C --> E[MilvusVectorStore]
    D --> F[Qdrant collection]
    F --> G[Point: ID + vector + payload]
    E --> H[Milvus collection]
    H --> I[Entity: primary key + fields]
```

Hai backend lưu cùng nội dung logic nhưng không chia sẻ chung một collection vật lý. Khi benchmark, hãy sao chép cùng dataset sang một collection Qdrant và một collection Milvus riêng biệt.

## 2. Cấu hình hai VectorStore trong Spring AI

Spring AI 2.1.0 có starter riêng cho từng backend:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-qdrant</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-milvus</artifactId>
</dependency>
```

Quản lý phiên bản các starter bằng Spring AI BOM. Cả hai store đều cần một `EmbeddingModel` bean để tạo vector khi gọi `add(...)` và tạo query embedding khi gọi `similaritySearch(...)`.

Ví dụ cấu hình kết nối và schema riêng cho từng backend:

```yaml
spring:
  ai:
    vectorstore:
      qdrant:
        host: localhost
        port: 6334
        collection-name: knowledge-qdrant
        content-field-name: doc_content
        initialize-schema: true
        dimensions: 1536
      milvus:
        client:
          host: localhost
          port: 19530
          username: root
          password: ${MILVUS_PASSWORD}
        database-name: default
        collection-name: knowledge-milvus
        partition-name: knowledge-v1
        embedding-dimension: 1536
        index-type: IVF_FLAT
        metric-type: COSINE
        initialize-schema: true
```

Các điểm cần chú ý:

| Cấu hình | Qdrant | Milvus |
|---|---|---|
| Namespace dữ liệu | Collection | Database + collection, có thể thêm partition |
| Dimensions | Phải khớp vector collection | Phải khớp vector field trong schema |
| Metric trong ví dụ | Cosine là mặc định khi Spring AI tạo collection | `COSINE` |
| Index mặc định Spring AI | HNSW | IVF_FLAT |
| Schema initialization | `initialize-schema` mặc định `false` | `initialize-schema` mặc định `false` |
| Phạm vi partition | Không có property partition tương đương trong cấu hình cơ bản | `partition-name` có thể giới hạn insert, delete và search |

Qdrant khuyến nghị tạo collection trước với dimensions và cấu hình phù hợp; nếu chưa có collection và cho phép khởi tạo schema, adapter có thể tạo collection với cosine similarity. Milvus cần collection có schema tương ứng; cấu hình mặc định của Spring AI dùng `IVF_FLAT`, `COSINE`, dimensions 1536 và index parameters `nlist=1024`.

Trong production, nên quản lý schema/index bằng migration hoặc quy trình triển khai có kiểm soát và đặt `initialize-schema: false`. Không để nhiều instance ứng dụng đồng thời tự tạo hoặc thay đổi schema ngoài kế hoạch.

### Tạo hai bean tường minh khi cần benchmark đồng thời

Nếu ứng dụng cần ghi và tìm trên cả hai backend trong cùng một tiến trình, hãy đăng ký hai bean có tên riêng. Ví dụ dưới đây minh họa manual configuration; `QdrantClient`, `MilvusServiceClient` và `EmbeddingModel` cần được cấu hình riêng trong Spring context.

```java
import io.milvus.client.MilvusServiceClient;
import io.milvus.param.IndexType;
import io.milvus.param.MetricType;
import io.qdrant.client.QdrantClient;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.milvus.MilvusVectorStore;
import org.springframework.ai.vectorstore.qdrant.QdrantVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DualVectorStoreConfiguration {

    @Bean("qdrantVectorStore")
    VectorStore qdrantVectorStore(
        QdrantClient qdrantClient,
        EmbeddingModel embeddingModel
    ) {
        return QdrantVectorStore.builder(qdrantClient, embeddingModel)
            .collectionName("knowledge-qdrant")
            .initializeSchema(true)
            .build();
    }

    @Bean("milvusVectorStore")
    VectorStore milvusVectorStore(
        MilvusServiceClient milvusClient,
        EmbeddingModel embeddingModel
    ) {
        return MilvusVectorStore.builder(milvusClient, embeddingModel)
            .databaseName("default")
            .collectionName("knowledge-milvus")
            .embeddingDimension(1536)
            .metricType(MetricType.COSINE)
            .indexType(IndexType.IVF_FLAT)
            .autoId(false)
            .initializeSchema(true)
            .build();
    }
}
```

Tên enum hoặc cấu hình builder cần khớp chính xác phiên bản starter đang dùng. Với collection có sẵn, đặt `initializeSchema(false)` và bảo đảm schema hiện hữu khớp `content-field-name`, `metadata-field-name`, ID field, vector field và dimensions.

## 3. Chuẩn bị cùng một dataset để đối chiếu

Một phép so sánh có ý nghĩa cần giữ các biến đầu vào giống nhau:

- Cùng nội dung text và cùng thứ tự chunk.
- Cùng `EmbeddingModel`, model revision, dimensions và cấu hình embedding.
- Cùng metadata, đặc biệt là `tenant_id`, `source_id`, `language` và `document_version`.
- Cùng distance metric, `topK`, threshold và điều kiện filter.
- Cùng tập query và cùng thời điểm dữ liệu được xác nhận sẵn sàng tìm kiếm.

Mỗi chunk cần có ID ổn định. Ví dụ dùng UUID để phù hợp với point ID của Qdrant và kiểu `VARCHAR` primary key mà schema mặc định của Spring AI Milvus tạo ra (độ dài tối đa 36 ký tự):

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

List<Document> documents = List.of(
    Document.builder()
        .id("550e8400-e29b-41d4-a716-446655440000")
        .text("Khách hàng có thể yêu cầu hoàn tiền trong vòng 30 ngày kể từ ngày thanh toán.")
        .metadata(Map.of(
            "tenant_id", "tenant-a",
            "source_id", "refund-policy-2026",
            "language", "vi",
            "document_version", "2026-01",
            "chunk_index", 1
        ))
        .build(),
    Document.builder()
        .id("550e8400-e29b-41d4-a716-446655440001")
        .text("Yêu cầu hoàn tiền cần kèm mã giao dịch và lý do hoàn tiền.")
        .metadata(Map.of(
            "tenant_id", "tenant-a",
            "source_id", "refund-policy-2026",
            "language", "vi",
            "document_version", "2026-01",
            "chunk_index", 2
        ))
        .build()
);
```

Qdrant hỗ trợ point ID kiểu UUID hoặc số nguyên unsigned 64-bit. Milvus hỗ trợ primary key `VARCHAR` hoặc `INT64`; schema mặc định Spring AI Milvus dùng `VARCHAR` cho document ID và `auto-id=false`. Nếu bật `auto-id`, adapter không gửi ID do ứng dụng cung cấp khi insert, vì vậy không phù hợp cho phép đối chiếu cần đối chiếu cùng ID giữa hai backend.

## 4. Ghi cùng document vào Qdrant và Milvus

Sau khi có hai bean, có thể dùng cùng `Document` list:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class DualVectorStoreWriter {

    private final VectorStore qdrant;
    private final VectorStore milvus;

    public DualVectorStoreWriter(
        @Qualifier("qdrantVectorStore") VectorStore qdrant,
        @Qualifier("milvusVectorStore") VectorStore milvus
    ) {
        this.qdrant = qdrant;
        this.milvus = milvus;
    }

    public void writeToBoth(List<Document> documents) {
        qdrant.add(documents);
        milvus.add(documents);
    }
}
```

`add(...)` là API chung, nhưng không tạo một transaction phân tán giữa Qdrant và Milvus. Nếu Qdrant ghi thành công rồi Milvus lỗi, hai collection sẽ lệch trạng thái. Ingestion production nên ghi nhận kết quả riêng theo backend, dùng outbox/job có thể tiếp tục và có bước reconciliation để tìm document chưa được ghi ở một bên.

### Khác biệt quan trọng về ghi lặp và ID

| Tình huống | Qdrant | Milvus với Spring AI |
|---|---|---|
| Ghi point/entity mới | Upsert point hoặc ghi point mới | `MilvusVectorStore.add(...)` gọi thao tác insert |
| Ghi lại cùng ID | Qdrant upsert ghi đè point hiện có; thao tác point có tính idempotent | Implementation `MilvusVectorStore.doAdd(...)` gọi `milvusClient.insert(...)`; native Milvus insert không kiểm tra duplicate primary key |
| Retry sau timeout | Có thể gửi lại cùng ID để đạt trạng thái cuối cùng mong muốn | Không tự động retry `add(...)` với cùng ID nếu chưa xác định lần insert trước có thành công; duplicate PK có thể tạo nhiều entity |
| Cập nhật bản ghi hiện có | Upsert cùng ID thay thế point; có thể dùng update payload/vector cho cập nhật từng phần | Dùng native Milvus `upsert` nếu cần semantics cập nhật theo primary key; không giả định `VectorStore.add(...)` là upsert |

Qdrant mô tả các API ghi point là idempotent: gửi lại cùng ID sẽ ghi đè point. Trong khi đó, Milvus phân biệt `insert` và `upsert`; `insert` tiêu chuẩn không kiểm tra primary key trùng và có thể tạo entity trùng ID. Source của Spring AI `MilvusVectorStore.doAdd(...)` gọi `milvusClient.insert(...)`. Vì vậy, cùng một đoạn code `vectorStore.add(...)` không mang cùng semantics ghi lặp ở hai backend.

Nếu cần cập nhật nội dung trong Milvus, có thể dùng native Milvus upsert qua client phù hợp hoặc xây dựng quy trình delete-then-insert có kiểm soát. Delete-then-insert không nguyên tử và có thể tạo khoảng trống dữ liệu; với dữ liệu quan trọng, nên dùng generation/collection mới rồi chuyển traffic sau khi xác minh. Native Milvus upsert có chế độ override và, từ Milvus 2.6.2, có thêm merge mode cho cập nhật từng field trong những điều kiện được hỗ trợ.

## 5. Tìm kiếm bằng cùng SearchRequest

Với cùng query, topK, threshold và metadata filter, cả hai backend đều có thể dùng API chung:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public record SearchComparison(
    List<Document> qdrantResults,
    List<Document> milvusResults
) {
}

public class DualVectorStoreSearch {

    private final VectorStore qdrant;
    private final VectorStore milvus;

    public DualVectorStoreSearch(
        @org.springframework.beans.factory.annotation.Qualifier("qdrantVectorStore") VectorStore qdrant,
        @org.springframework.beans.factory.annotation.Qualifier("milvusVectorStore") VectorStore milvus
    ) {
        this.qdrant = qdrant;
        this.milvus = milvus;
    }

    public SearchComparison searchBoth(String question, String tenantId) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        var filter = b.and(
            b.eq("tenant_id", tenantId),
            b.eq("language", "vi")
        ).build();

        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(10)
            .similarityThreshold(0.70)
            .filterExpression(filter)
            .build();

        List<Document> qdrantResults = qdrant.similaritySearch(request);
        List<Document> milvusResults = milvus.similaritySearch(request);

        return new SearchComparison(qdrantResults, milvusResults);
    }
}
```

`FilterExpressionBuilder` tạo một filter portable. Spring AI chuyển biểu thức đó thành filter native của từng backend. Với cùng metadata và cùng điều kiện, cả hai store đều chỉ tìm trong phạm vi `tenant_id` và `language` tương ứng.

Không nên chỉ so sánh text của kết quả. Hãy giữ lại ID, thứ hạng và score để đánh giá xem hai backend có trả cùng các chunk liên quan hay không. Score của các metric hoặc adapter có thể có quy ước khác nhau; không so sánh raw score giữa hai backend nếu chưa xác nhận cùng metric và cùng cách chuẩn hóa score.

## 6. Khác biệt về thuật toán và tham số tìm kiếm

Spring AI 2.1.0 có các mặc định khác nhau:

| Thuộc tính | Qdrant | Milvus |
|---|---|---|
| Vector index mặc định | HNSW | IVF_FLAT |
| Metric mặc định | Cosine | COSINE |
| Tham số truy vấn đáng chú ý | HNSW search parameters, filter và score threshold | `nprobe` với IVF_FLAT, metric và native filter expression |
| Metadata filter | Payload filter của Qdrant | Scalar/JSON filter expression của Milvus |

### Qdrant

Qdrant dùng HNSW cho vector search. Payload filter có thể kết hợp điều kiện trên metadata với truy vấn vector. Spring AI chuyển `Filter.Expression` thành biểu thức filter riêng của Qdrant.

Ví dụ filter portable:

```java
var filter = new FilterExpressionBuilder().and(
    new FilterExpressionBuilder().eq("tenant_id", "tenant-a"),
    new FilterExpressionBuilder().eq("status", "published")
).build();

SearchRequest request = SearchRequest.builder()
    .query("Điều kiện hoàn tiền")
    .topK(10)
    .filterExpression(filter)
    .build();
```

Khi cần tính năng riêng của Qdrant, có thể lấy `QdrantClient` qua `QdrantVectorStore.getNativeClient()` và dùng các tham số native. Không nên đưa logic native vào service nghiệp vụ nếu API chung đã đáp ứng yêu cầu.

### Milvus

Milvus dùng `IVF_FLAT` mặc định trong cấu hình Spring AI 2.1.0. Với IVF_FLAT, `nprobe` xác định số cluster được xét khi tìm kiếm. Giá trị mặc định 1 có thể làm recall thấp hoặc thậm chí không có kết quả phù hợp trong một số workload. Cần tune `nprobe` theo dữ liệu và yêu cầu latency.

Spring AI cung cấp `MilvusSearchRequest` để truyền tham số riêng:

```java
import org.springframework.ai.vectorstore.milvus.MilvusSearchRequest;

MilvusSearchRequest request = MilvusSearchRequest.milvusBuilder()
    .query("Điều kiện hoàn tiền")
    .topK(10)
    .similarityThreshold(0.70)
    .filterExpression("language == 'vi'")
    .searchParamsJson("{\"nprobe\":64}")
    .build();

List<Document> results = milvus.similaritySearch(request);
```

`searchParamsJson` chứa tham số native của index; `nprobe=64` chỉ là giá trị minh họa. Cần chọn theo `nlist`, kích thước collection và benchmark. `MilvusSearchRequest.nativeExpression(...)` có thể ghi đè `filterExpression(...)` nếu cả hai cùng được đặt, vì vậy tránh cấu hình đồng thời hai cách lọc nếu không chủ ý.

Milvus native dùng consistency `Bounded` làm mặc định cho search/query. Trong implementation `MilvusVectorStore` được tham chiếu ở source Spring AI hiện tại, `doSimilaritySearch(...)` đặt `ConsistencyLevelEnum.STRONG` trực tiếp trên request. Đây là khác biệt giữa mặc định server native và hành vi adapter; khi nâng hoặc pin phiên bản Spring AI, hãy kiểm tra source/API của đúng phiên bản trước khi dựa vào read-after-write hoặc read-after-delete.

Milvus cũng hỗ trợ partition. Spring AI có `partition-name` để giới hạn insert, delete và search vào partition đã tồn tại. Nếu dùng partition để so sánh, phải bảo đảm cả dataset benchmark và truy vấn đều nằm trong đúng partition.

## 7. Xóa theo ID và metadata filter

API chung của Spring AI giúp hai backend dùng cùng logic xóa:

```java
import java.util.List;

import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class DualVectorStoreDeletion {

    private final VectorStore qdrant;
    private final VectorStore milvus;

    public DualVectorStoreDeletion(VectorStore qdrant, VectorStore milvus) {
        this.qdrant = qdrant;
        this.milvus = milvus;
    }

    public void deleteByIds(List<String> documentIds) {
        qdrant.delete(documentIds);
        milvus.delete(documentIds);
    }

    public void deleteVersion(String tenantId, String sourceId, String version) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        var filter = b.and(
            b.eq("tenant_id", tenantId),
            b.and(
                b.eq("source_id", sourceId),
                b.eq("document_version", version)
            )
        ).build();

        qdrant.delete(filter);
        milvus.delete(filter);
    }
}
```

Trong hệ thống thật, `tenantId`, `sourceId` và version phải lấy từ ngữ cảnh đã được xác thực và kiểm tra quyền. Không nhận filter xóa tùy ý từ client. Trước khi xóa theo filter diện rộng, nên đếm hoặc liệt kê phạm vi mục tiêu, ghi audit log và yêu cầu một bước xác nhận nghiệp vụ phù hợp.

### Xóa native ở Qdrant

Qdrant hỗ trợ xóa point bằng danh sách ID hoặc filter payload. Một yêu cầu delete có thể trả về trạng thái `acknowledged` trước khi thao tác hoàn tất. Với API Qdrant native, `wait=true` yêu cầu chờ đến khi operation hoàn thành; `wait=false` chỉ xác nhận server đã nhận yêu cầu. Nếu quy trình cần tìm kiếm ngay sau khi xóa và xác nhận không còn point, phải kiểm tra trạng thái operation hoặc dùng chế độ chờ hoàn tất.

### Xóa native ở Milvus

Milvus hỗ trợ xóa entity bằng primary key hoặc filter expression; có thể giới hạn trong một partition. Kết quả delete trả số lượng entity được đánh dấu xóa. Vì Milvus là hệ thống phân tán, khả năng nhìn thấy thay đổi trong search phụ thuộc consistency level của truy vấn.

Milvus hỗ trợ `Strong`, `Session`, `Bounded` và `Eventually`. `Strong` đọc dữ liệu mới nhất nhưng có thể tăng latency; `Session` bảo đảm read-your-writes trong cùng session; `Bounded` cho phép độ trễ hiển thị trong giới hạn; `Eventually` ưu tiên tốc độ và chấp nhận dữ liệu cũ hơn. Native Milvus mặc định dùng `Bounded`, còn implementation Spring AI được tham chiếu đặt `Strong` cho truy vấn similarity search. Khi cần read-after-delete nghiêm ngặt, vẫn phải kiểm tra đúng phiên bản adapter, consistency của thao tác native và trạng thái hoàn tất của mutation.

## 8. Cùng thao tác nhưng khác hành vi: bảng đối chiếu

| Thao tác | Qdrant | Milvus | Hệ quả khi so sánh |
|---|---|---|---|
| Ghi document | Point gồm ID, vector, payload | Entity gồm primary key, content, metadata, vector | Cùng text nhưng cấu trúc schema khác nhau |
| Ghi lặp cùng ID | Upsert point ghi đè point cùng ID; API point có tính idempotent | Spring AI `add` gọi insert; Milvus insert không tự loại duplicate primary key | Retry `add` an toàn hơn ở Qdrant; Milvus cần upsert/dedup có chủ đích |
| Tìm kiếm | HNSW, cosine mặc định, payload filter | IVF_FLAT, COSINE mặc định, scalar/JSON filter và `nprobe` | Cần tune index và tham số riêng để đạt cùng recall mục tiêu |
| Lọc metadata | Qdrant filter expression trên payload | Milvus filter expression trên field/metadata JSON | Portable filter tiện lợi nhưng native expression khác nhau |
| Xóa theo ID | Delete points bằng ID list | Delete entities bằng primary key expression | ID phải khớp kiểu schema và namespace |
| Xóa theo filter | Delete points bằng payload filter | Delete entities bằng filter expression | Dùng cùng điều kiện nghiệp vụ và tenant scope |
| Khả năng nhìn thấy sau ghi/xóa | Write operation có thể bất đồng bộ; `wait=true` đợi hoàn tất | Phụ thuộc consistency level và timestamp | Không đo latency search trước khi hai bên đạt trạng thái dữ liệu tương đương |
| Phân vùng | Collection/shard và payload filter | Collection/partition | Milvus có partition property trực tiếp trong adapter; Qdrant dùng collection/filter/shard strategy |

## 9. Quy trình benchmark trên cùng bộ dữ liệu

Một quy trình thử nghiệm có thể chia thành các bước:

1. **Chuẩn bị dữ liệu chuẩn:** đọc tài liệu nguồn, chunk một lần, gán ID ổn định, metadata và phiên bản chunking.
2. **Tạo hai collection riêng:** Qdrant và Milvus dùng cùng embedding dimensions, metric và logical schema.
3. **Nạp dữ liệu:** ghi cùng danh sách document vào hai store, theo dõi số lượng thành công và lỗi riêng.
4. **Xác nhận khả năng tìm kiếm:** chờ Qdrant operation hoàn tất nếu cần; chọn consistency phù hợp ở Milvus.
5. **Chạy cùng tập query:** giữ nguyên câu hỏi, `topK`, threshold và metadata filter.
6. **Ghi kết quả:** lưu ID, thứ hạng, score, số kết quả và latency của mỗi backend.
7. **Kiểm thử xóa:** xóa một ID và một version bằng filter; xác nhận dữ liệu biến mất theo mức consistency yêu cầu.
8. **Thử ghi lặp:** gửi lại cùng ID để quan sát Qdrant overwrite và Milvus insert/upsert behavior.

```mermaid
flowchart TD
    A[Canonical source documents] --> B[Chunk once + stable IDs]
    B --> C[Shared metadata and embeddings config]
    C --> D[Write to Qdrant collection]
    C --> E[Write to Milvus collection]
    D --> F[Wait / verify visibility]
    E --> G[Choose consistency / verify visibility]
    F --> H[Run identical query set]
    G --> H
    H --> I[Compare IDs, ranking, recall and latency]
    I --> J[Delete same IDs/filter]
    J --> K[Verify read-after-delete]
```

Không chạy benchmark bằng cách nạp dữ liệu vào một store, sau đó dùng kết quả của store đó làm đầu vào cho store còn lại. Hai backend phải nhận cùng text, ID, metadata và embedding profile. Nếu dùng `EmbeddingModel` chung ở hai adapter, query và document embedding được tạo nhất quán; nếu benchmark native precomputed vector, hãy bảo đảm cùng một mảng vector được gửi vào cả hai backend.

## 10. Đánh giá chất lượng và hiệu năng

Không nên kết luận backend tốt hơn chỉ từ thời gian của một truy vấn. Cần đo cả chất lượng kết quả, độ trễ, khả năng ghi và hành vi cập nhật/xóa.

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Recall@K | So sánh ID top K với tập kết quả tham chiếu | Mức độ giữ lại tài liệu liên quan |
| Precision@K | Tỷ lệ kết quả top K thực sự liên quan | Độ chính xác của danh sách trả về |
| MRR / nDCG | Đánh giá vị trí của kết quả liên quan | Chất lượng xếp hạng |
| P50/P95 latency | Đo nhiều lần với cùng query và concurrency | Độ trễ điển hình và tail latency |
| Throughput | Số query/second trong tải đại diện | Khả năng phục vụ đồng thời |
| Ingestion throughput | Số document/token được ghi mỗi giây | Tốc độ nạp dữ liệu |
| Update/retry correctness | Ghi lại cùng ID rồi kiểm tra số bản ghi | Tính đúng đắn khi retry hoặc cập nhật |
| Delete visibility | Thời gian từ xác nhận xóa đến khi search không còn trả dữ liệu | Hành vi read-after-delete |
| Resource usage | CPU, RAM, index size và network | Chi phí vận hành |

Với Milvus IVF_FLAT, thử nhiều giá trị `nprobe` để tìm trade-off giữa recall và latency. Với Qdrant, giữ cấu hình HNSW và các search parameter phù hợp. Nếu so sánh cấu hình mặc định, ghi rõ rằng hai backend dùng hai loại index khác nhau; nếu muốn so sánh công bằng ở cùng mục tiêu recall, cần tune từng backend đến cùng mức Recall@K rồi so sánh latency và tài nguyên.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| Qdrant có dữ liệu nhưng Milvus có nhiều bản ghi trùng | Retry `MilvusVectorStore.add(...)` gọi insert với primary key đã tồn tại | Dùng native upsert hoặc cơ chế dedup/versioning; không giả định add là upsert |
| Milvus ghi xong nhưng search chưa thấy ngay | Consistency level, trạng thái collection hoặc query timestamp | Chọn Strong/Session khi cần read-your-writes và kiểm tra collection đã load |
| Qdrant trả ack nhưng point chưa tìm được | Operation ghi chưa hoàn tất vì `wait=false` | Chờ operation hoàn tất hoặc dùng `wait=true` cho quy trình cần visibility ngay |
| Milvus trả ít kết quả dù collection có dữ liệu | IVF_FLAT `nprobe` quá thấp | Tune `searchParamsJson` và đo recall |
| Kết quả hai bên khác nhau nhiều | Metric, dimensions, metadata, ID hoặc embedding model không đồng nhất | Kiểm tra lại canonical dataset và cấu hình trước khi benchmark |
| Delete theo filter xóa quá nhiều | Thiếu tenant/source/version condition hoặc filter sai kiểu | Dùng filter có scope rõ, đếm trước và audit thao tác |
| Qdrant từ chối ID | ID không phải UUID hợp lệ hoặc unsigned 64-bit | Dùng UUID chuẩn hoặc ID số được hỗ trợ |
| Milvus không chấp nhận ID | Kiểu primary key không khớp schema hoặc vượt max length | Kiểm tra `VARCHAR`/`INT64`, AutoID và giới hạn độ dài |
| Metadata integer đọc về sai kiểu | Milvus Gson deserialize số nguyên thành `Long`, số thập phân thành `Double` | Dùng `Number` hoặc `Long` thay vì cast cứng sang `Double` |
| Hai store lệch dữ liệu sau lỗi một backend | Không có transaction phân tán giữa hai database | Theo dõi trạng thái từng backend và chạy reconciliation |

## 12. Checklist triển khai và đối chiếu

- [ ] Hai collection được tạo riêng và schema đã khớp embedding model.
- [ ] Cùng model revision, dimensions, metric và preprocessing.
- [ ] Cùng chunk text, metadata và ID logic ổn định.
- [ ] Milvus dùng `auto-id=false` nếu cần giữ ID chung giữa hai backend.
- [ ] Đã kiểm tra semantics của `add` và ghi lặp ở phiên bản adapter thực tế.
- [ ] Có chiến lược idempotency hoặc upsert rõ ràng cho retry.
- [ ] Cùng `SearchRequest`, query set, topK, threshold và filter khi benchmark.
- [ ] Đã tune `nprobe` của Milvus và search parameters của Qdrant.
- [ ] Đã xác nhận write visibility trước khi đo search latency.
- [ ] Delete được scope theo ID hoặc metadata filter an toàn.
- [ ] Đã kiểm tra read-after-delete theo consistency requirement.
- [ ] Có reconciliation khi một backend ghi/xóa thất bại.
- [ ] Đã đo Recall@K, Precision@K, MRR/nDCG, P50/P95, throughput và resource usage.
- [ ] Đã kiểm tra lại số lượng entity/point sau ghi lặp và xóa.

Qdrant và Milvus có thể được sử dụng qua cùng `VectorStore` API, nhưng semantics ghi lặp, thuật toán index, tham số search và khả năng nhìn thấy dữ liệu sau cập nhật khác nhau. Đối chiếu công bằng cần dùng cùng dữ liệu chuẩn và cấu hình embedding, sau đó kiểm tra riêng các khác biệt native của từng backend. Đặc biệt, không xem `add(...)` là một hợp đồng upsert giống nhau: Qdrant ghi point cùng ID theo semantics overwrite/idempotent, còn `MilvusVectorStore.add(...)` trong implementation Spring AI hiện tại gọi insert, nên phải thiết kế retry và cập nhật rõ ràng.

## 13. Tài liệu tham khảo

- [Spring AI 2.1.0 — Qdrant Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html): starter, cấu hình collection, metadata filter, native client và upsert.
- [Spring AI 2.1.0 — Milvus Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/milvus.html): starter, schema, `MilvusSearchRequest`, metadata filter, `nprobe`, partition và các property.
- [Spring AI — VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): abstraction chung cho add, similarity search và delete bằng ID/filter.
- [Spring AI — QdrantVectorStore API 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/qdrant/QdrantVectorStore.html): add, delete, similarity search và upsert với embedding có sẵn.
- [Spring AI — MilvusVectorStore API 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/milvus/MilvusVectorStore.html): builder, collection, partition, index, metric và các thao tác VectorStore.
- [Qdrant — Points](https://qdrant.tech/documentation/manage-data/points/): point ID, upsert, idempotency, delete và wait semantics.
- [Qdrant — Query Points API](https://api.qdrant.tech/api-reference/search/query-points): vector query, filter, score threshold và limit.
- [Milvus — Insert Entities](https://milvus.io/docs/insert-update-delete.md): semantics insert và xử lý duplicate primary key.
- [Milvus — Upsert Entities](https://milvus.io/docs/upsert-entities.md): override/merge upsert và giới hạn theo phiên bản.
- [Milvus — Delete Entities](https://milvus.io/docs/delete-entities.md): xóa theo primary key, filter và partition.
- [Milvus — Consistency](https://milvus.io/docs/consistency.md): Strong, Session, Bounded và Eventually.
- [Milvus — Primary Field & AutoID](https://milvus.io/docs/primary-field.md): kiểu primary key, ID thủ công và AutoID.
- [Spring AI MilvusVectorStore source](https://github.com/spring-projects/spring-ai/blob/main/vector-stores/spring-ai-milvus-store/src/main/java/org/springframework/ai/vectorstore/milvus/MilvusVectorStore.java): implementation `doAdd`, `doDelete` và `doSimilaritySearch`.

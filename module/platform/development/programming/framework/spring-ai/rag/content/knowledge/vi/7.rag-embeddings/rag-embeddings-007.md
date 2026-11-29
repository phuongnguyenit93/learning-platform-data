# Thay mô hình embedding và kế hoạch tái lập chỉ mục

Trong ứng dụng Retrieval-Augmented Generation (RAG), vector của tài liệu và vector của câu hỏi phải được tạo trong cùng một không gian embedding tương thích. Khi thay mô hình embedding, ứng dụng không thể chỉ đổi cấu hình model rồi tiếp tục truy vấn chỉ mục cũ. Các vector cũ được tạo từ mô hình trước có thể khác số chiều, cách chuẩn hóa và ý nghĩa hình học so với vector mới. Trộn hai loại vector trong cùng một index có thể làm kết quả tìm kiếm sai lệch dù thao tác lưu và truy vấn vẫn chạy thành công.

Vì vậy, thay embedding model là một thay đổi dữ liệu và vận hành. Nhóm cần xác định phiên bản embedding, xây dựng lại vector từ văn bản nguồn, đánh giá chất lượng, chuyển truy vấn sang index mới và chuẩn bị phương án quay lại. Với Spring AI, `EmbeddingModel` tạo vector và `VectorStore` lưu/truy xuất tài liệu; kế hoạch tái lập chỉ mục phải điều phối hai thành phần này cùng nguồn tài liệu, chunking, metadata và chính sách truy cập.

## 1. Vì sao thay mô hình embedding cần tái lập chỉ mục?

Embedding model chuyển văn bản thành một vector số. Mô hình khác nhau có thể tạo vector với:

- Số chiều khác nhau, ví dụ một model tạo vector 768 chiều và model khác tạo 1.536 chiều.
- Không gian ngữ nghĩa khác nhau, kể cả khi hai model có cùng số chiều.
- Cách chuẩn hóa vector hoặc phân bố giá trị khác nhau.
- Khả năng biểu diễn ngôn ngữ, thuật ngữ chuyên ngành, mã định danh và nội dung đa ngôn ngữ khác nhau.
- Giới hạn token, cách tiền xử lý và chi phí gọi API khác nhau.

Vector store thường xây dựng index với cấu hình chiều vector và metric cụ thể. Nếu chiều không khớp, thao tác ghi hoặc truy vấn có thể báo lỗi. Nếu chiều giống nhau nhưng vector đến từ hai model khác nhau, truy vấn vẫn có thể chạy nhưng khoảng cách/tương đồng giữa chúng không còn ý nghĩa đáng tin cậy.

Ví dụ, các chunk tài liệu được embedding bằng Model A, còn câu hỏi được embedding bằng Model B. Vector của câu hỏi nằm trong không gian Model B, trong khi vector tài liệu thuộc không gian Model A. Một phép cosine similarity giữa hai vector này không phải phép đo tương đồng đã được huấn luyện cho cặp biểu diễn đó. Kết quả có thể trả về tài liệu ngẫu nhiên hoặc thứ hạng kém mà không có lỗi kỹ thuật rõ ràng.

Quy tắc vận hành cần giữ là: **mỗi index đang phục vụ truy vấn chỉ chứa vector tài liệu được tạo bằng đúng embedding model và cấu hình tương thích với model dùng để embedding câu hỏi**. Khi thay model, hãy tạo generation/index mới và nạp lại toàn bộ vector từ nội dung nguồn.

## 2. Phân biệt các phiên bản trong pipeline

Không nên chỉ lưu tên model trong cấu hình ứng dụng. Cần quản lý phiên bản của các thành phần ảnh hưởng đến vector và khả năng truy xuất:

| Phiên bản | Nội dung cần ghi nhận | Vì sao quan trọng |
|---|---|---|
| `embeddingModelId` | Provider, tên model và revision nếu có | Xác định không gian vector |
| `embeddingConfigVersion` | Số chiều, chuẩn hóa, tiền xử lý, tham số liên quan | Hai cấu hình cùng tên có thể tạo vector khác nhau |
| `chunkerVersion` | Quy tắc chia đoạn, kích thước và overlap | Thay chunking làm thay đổi đơn vị được embedding |
| `documentVersion` | Phiên bản hoặc checksum tài liệu nguồn | Xác định nội dung đã lập chỉ mục |
| `indexGeneration` | ID của lần xây dựng index | Hỗ trợ cutover và rollback |
| `pipelineVersion` | Phiên bản tổng hợp của pipeline nạp | Truy vết thay đổi toàn quy trình |

Metadata của mỗi chunk có thể gồm `sourceId`, `sourceVersion`, `chunkId`, `embeddingModelId`, `embeddingConfigVersion`, `chunkerVersion` và `indexGeneration`. Không phải mọi vector store đều cần lọc trên tất cả trường này, nhưng lưu metadata giúp điều tra lỗi và xác định nguồn dữ liệu khi cần tái xử lý.

Nên tách thay đổi embedding model khỏi thay đổi chunking nếu có thể. Nếu đồng thời đổi model, chunk size, overlap và bộ chuẩn hóa, kết quả tốt lên hoặc xấu đi sẽ khó quy về nguyên nhân nào. Có thể thực hiện hai đợt migration riêng hoặc chạy thí nghiệm có kiểm soát với các cấu hình được định danh độc lập.

## 3. Khi nào cần tái lập chỉ mục toàn bộ?

Tái lập chỉ mục toàn bộ thường cần thiết khi:

- Thay embedding model hoặc model revision làm thay đổi vector space.
- Thay số chiều embedding.
- Thay cách chuẩn hóa hoặc tiền xử lý đầu vào ảnh hưởng đến embedding.
- Thay chunking khiến nội dung hoặc ranh giới chunk thay đổi đáng kể.
- Thay cấu trúc metadata hoặc schema index theo cách không thể cập nhật an toàn tại chỗ.
- Cần loại bỏ vector cũ được tạo từ dữ liệu không còn hợp lệ.

Nếu chỉ thay metadata không ảnh hưởng đến nội dung vector, có thể cập nhật metadata thay vì gọi lại embedding, tùy khả năng của vector store. Nếu chỉ thêm tài liệu mới, có thể incremental indexing với model hiện hành. Tuy nhiên, khi thay model embedding, phải tạo vector mới cho toàn bộ tập chunk cần truy xuất trong index mới.

Không thể chuyển đổi chính xác vector cũ sang không gian model mới chỉ bằng cách đổi số chiều hoặc padding/truncate vector. Vector cũ không chứa đủ thông tin để tái tạo embedding mới của văn bản gốc. Cần lưu nội dung nguồn hoặc bản text đã chuẩn hóa để có thể chạy lại pipeline.

## 4. Kiến trúc migration: xây dựng index mới song song

Phương án an toàn thường là blue-green reindexing: index hiện tại tiếp tục phục vụ truy vấn trong khi hệ thống tạo index mới ở nơi riêng. Chỉ chuyển traffic khi index mới đã được nạp và đánh giá đạt yêu cầu.

```mermaid
flowchart TD
    A[(Nguồn tài liệu chuẩn)] --> B[Đọc snapshot và watermark]
    B --> C[Chunking theo cấu hình đã chọn]
    C --> D[Embedding Model B]
    D --> E[(Index generation B)]
    F[Câu hỏi người dùng] --> G[Query router]
    H[(Index generation A)] --> G
    E --> G
    G --> I[Đánh giá và so sánh]
    I --> J{Đạt tiêu chí?}
    J -->|Chưa| K[Giữ A, sửa pipeline B]
    J -->|Đạt| L[Chuyển alias/route sang B]
    L --> M[Theo dõi sau cutover]
    M --> N[Giữ A trong thời hạn rollback]
```

Trong giai đoạn migration, Model A và Index A vẫn là cặp đang hoạt động. Model B tạo vector cho Index B và cũng phải được dùng để embedding câu hỏi khi đánh giá Index B. Không gửi vector truy vấn của Model B tới Index A hoặc ngược lại.

Tách index theo collection, table, namespace hoặc deployment tùy vector store. Nếu model mới có số chiều khác, việc tạo collection/index riêng thường là bắt buộc. Ngay cả khi số chiều giống nhau, vẫn nên tách generation để tránh trộn vector space và cho phép rollback rõ ràng.

## 5. Lập kế hoạch trước khi migration

### 5.1. Kiểm kê dữ liệu hiện tại

Trước khi chạy lại embedding, cần biết:

- Tổng số tài liệu, chunk và vector đang hoạt động.
- Nguồn dữ liệu chuẩn và khả năng đọc lại nội dung.
- Số tài liệu đã bị xóa, thu hồi hoặc hết hiệu lực.
- Tỷ lệ tài liệu lỗi, chunk thiếu metadata và dữ liệu trùng.
- Số chiều vector hiện tại, metric tìm kiếm và giới hạn của vector store.
- Khối lượng tài liệu cập nhật trong lúc migration diễn ra.
- Thời gian và chi phí embedding dự kiến, giới hạn tốc độ của provider.

Nếu chỉ còn vector mà không còn text nguồn, không thể tái tạo embedding mới một cách đáng tin cậy. Hãy kiểm tra nguồn lưu trữ gốc hoặc bản text đã trích xuất trước khi bắt đầu.

### 5.2. Chọn model mới bằng bộ đánh giá

Không nên chọn model chỉ dựa trên số chiều, giá hoặc tốc độ. Hãy đánh giá trên tập câu hỏi đại diện cho sản phẩm, bao gồm câu hỏi trực tiếp, từ đồng nghĩa, thuật ngữ chuyên ngành, mã định danh, câu hỏi tiếng Việt và tiếng Anh nếu ứng dụng hỗ trợ đa ngôn ngữ.

Với mỗi câu hỏi, chuẩn bị tài liệu hoặc chunk được kỳ vọng là bằng chứng. Chạy retrieval bằng model cũ và model mới trên cùng dữ liệu, sau đó so sánh:

- Recall@k: bằng chứng đúng có xuất hiện trong top K hay không.
- MRR hoặc nDCG: bằng chứng đúng có được xếp ở vị trí cao không.
- Tỷ lệ truy vấn không có kết quả hữu ích.
- Độ trễ p50/p95 và thông lượng.
- Chi phí embedding và chi phí vận hành index.
- Chất lượng câu trả lời cuối, mức độ được nguồn hỗ trợ và độ chính xác citations.

Model có retrieval metric tốt hơn chưa chắc tạo câu trả lời tốt hơn trong mọi miền dữ liệu. Cần kiểm tra cả downstream generation với cùng prompt, chat model và ngân sách context để cô lập tác động của embedding.

### 5.3. Chốt cấu hình và generation ID

Trước khi nạp dữ liệu, ghi lại một cấu hình bất biến cho generation mới. Ví dụ:

```yaml
rag:
  index:
    active-generation: gen-a
    generations:
      gen-a:
        collection: rag_documents_a
        embedding-model: embedding-model-a
        dimensions: 1024
        chunker-version: chunker-v2
      gen-b:
        collection: rag_documents_b
        embedding-model: embedding-model-b
        dimensions: 1536
        chunker-version: chunker-v2
```

Các tên model, số chiều và collection trong ví dụ chỉ minh họa cấu trúc cấu hình, không phải thông số mặc định của một provider. Hãy lấy số chiều từ model đã chọn và kiểm tra cấu hình thực tế của vector store. Không thay đổi cấu hình của `gen-a` trong khi nó còn là index đang phục vụ.

## 6. Xây dựng index mới bằng Spring AI

Spring AI cung cấp `EmbeddingModel` để tạo embedding và `VectorStore` để lưu, tìm kiếm tài liệu. Trong cấu hình đơn giản, vector store được khởi tạo với embedding model tương ứng. Khi chạy hai generation song song, cần có hai cấu hình model/vector store độc lập hoặc hai service tường minh để mỗi index luôn dùng đúng model.

Ví dụ tạo `Document` với metadata generation rồi ghi vào vector store mới:

```java
List<Document> documents = chunks.stream()
    .map(chunk -> Document.builder()
        .id(chunk.chunkId())
        .text(chunk.text())
        .metadata(Map.of(
            "sourceId", chunk.sourceId(),
            "sourceVersion", chunk.sourceVersion(),
            "chunkerVersion", "chunker-v2",
            "embeddingModelId", "embedding-model-b",
            "indexGeneration", "gen-b"
        ))
        .build())
    .toList();

newGenerationVectorStore.add(documents);
```

`newGenerationVectorStore` phải được cấu hình với embedding model B và collection B. `VectorStore.add(...)` thường đảm nhiệm việc tạo embedding qua model được gắn với adapter rồi lưu vector cùng metadata. Không tự tạo vector bằng Model A rồi ghi vào vector store B. Tên bean, cách tạo adapter và cấu hình collection phụ thuộc vector store/provider đang dùng.

Có thể tách trách nhiệm thành các service:

```java
public interface EmbeddingGenerationService {
    void indexBatch(String generationId, List<Document> documents);
}

public interface IndexGenerationRepository {
    void markBuilding(String generationId);
    void markReady(String generationId, long indexedChunks);
    void markFailed(String generationId, String errorCode);
}

public interface ActiveIndexRouter {
    String getActiveGeneration();
    void switchActiveGeneration(String generationId);
}
```

Đây là interface minh họa cho logic của ứng dụng, không phải API có sẵn của Spring AI. Repository quản lý trạng thái generation; router xác định index mà request đang dùng; service ghi batch vào vector store tương ứng. Trong triển khai thực tế, `switchActiveGeneration` cần có tính nguyên tử hoặc dùng cấu hình được quản lý tập trung để tránh một phần instance đọc index cũ, phần khác đọc index mới ngoài dự kiến.

### 6.1. Batch, retry và idempotency

Không gửi toàn bộ tài liệu vào một lần gọi embedding. Chia thành batch phù hợp với giới hạn token, số input, kích thước request và tốc độ provider. Theo dõi số chunk đã xử lý và checkpoint theo batch để có thể tiếp tục sau lỗi.

Mỗi chunk nên có ID xác định dựa trên `sourceId`, `sourceVersion`, `chunkId` và generation hoặc ghi rõ generation trong metadata/collection. Chạy lại cùng một batch không được tạo bản ghi trùng ngoài ý muốn. Dùng upsert hoặc cơ chế kiểm tra ID theo khả năng của vector store.

Retry cho timeout, HTTP 429 hoặc lỗi tạm thời với exponential backoff, jitter và giới hạn số lần. Không retry vô hạn lỗi dữ liệu, input vượt giới hạn hoặc cấu hình model sai. Ghi lại batch lỗi để có thể xử lý lại mà không cần chạy lại toàn bộ tài liệu.

### 6.2. Đồng bộ tài liệu thay đổi trong khi reindex

Migration có thể kéo dài hàng giờ hoặc nhiều ngày. Trong thời gian đó, tài liệu nguồn vẫn có thể được thêm, sửa hoặc xóa. Nếu chỉ lấy snapshot ban đầu, index mới sẽ thiếu các thay đổi phát sinh sau snapshot.

Một chiến lược phổ biến:

1. Ghi nhận watermark hoặc thời điểm snapshot bắt đầu.
2. Tạo index mới từ toàn bộ tài liệu hợp lệ tại snapshot đó.
3. Ghi nhận mọi sự kiện tạo/sửa/xóa phát sinh sau watermark vào change log hoặc hàng đợi.
4. Trong khi backfill, tiếp tục xử lý delta vào generation mới bằng Model B.
5. Trước cutover, dừng hoặc khóa ngắn luồng ghi, xử lý hết delta đến watermark cuối.
6. Xác minh số lượng và trạng thái tài liệu giữa nguồn chuẩn với generation mới.
7. Mở lại luồng ghi và chuyển truy vấn sang generation mới.

Nếu ứng dụng có thể dual-write, mỗi thay đổi mới được ghi vào cả generation A và B bằng hai model tương ứng. Cần có cơ chế ghi nhận thành công riêng cho từng generation và xử lý trường hợp một bên thất bại. Dual-write không có nghĩa là dùng cùng một vector cho cả hai index.

## 7. Đánh giá index mới trước khi chuyển traffic

Không nên cutover chỉ vì job embedding đã hoàn tất. Cần kiểm tra dữ liệu và chất lượng retrieval trên generation mới.

### Kiểm tra toàn vẹn dữ liệu

- Số lượng tài liệu/chunk kỳ vọng và thực tế.
- Tỷ lệ chunk có `sourceId`, `sourceVersion`, `chunkId` và metadata quyền truy cập.
- Không còn chunk của tài liệu đã xóa hoặc hết hiệu lực.
- Số chiều vector và model ID khớp cấu hình generation.
- Không có batch thất bại chưa được xử lý.
- Tài liệu mới nhất và các sự kiện thay đổi sau snapshot đã được đồng bộ.

### Kiểm tra chất lượng truy xuất và câu trả lời

Chạy cùng bộ câu hỏi đánh giá trên generation A và B. Mỗi request tới generation nào phải dùng embedding model của generation đó. So sánh top K, Recall@k, MRR/nDCG, tỷ lệ không tìm thấy bằng chứng, chất lượng câu trả lời và citations.

Có thể chạy shadow traffic: sao chép câu hỏi đã được phép dùng sang generation B để thu thập kết quả, nhưng chỉ trả câu trả lời từ generation A cho người dùng trong giai đoạn đánh giá. Shadow traffic phải tuân thủ quyền truy cập, chính sách dữ liệu và giới hạn chi phí; không gửi nội dung nhạy cảm sang provider mới nếu chưa được phép.

Một số tiêu chí cutover có thể đặt trước:

| Nhóm | Ví dụ tiêu chí |
|---|---|
| Toàn vẹn | Không còn batch lỗi; đủ metadata bắt buộc; đồng bộ delta hoàn tất |
| Retrieval | Recall@k và nDCG không thấp hơn ngưỡng sản phẩm |
| Generation | Groundedness và citation correctness đạt ngưỡng |
| Hiệu năng | p95 latency nằm trong SLO |
| Chi phí | Chi phí trên mỗi câu trả lời hữu ích nằm trong ngân sách |
| Bảo mật | Filter tenant/permission và xóa tài liệu được kiểm chứng |

Các ngưỡng cụ thể phải được xác định từ sản phẩm. Không có một giá trị Recall hoặc nDCG chung phù hợp cho mọi ứng dụng.

## 8. Cutover và rollback

Khi generation B đạt tiêu chí, chuyển truy vấn sang cặp model/index B. Một cách làm là dùng cấu hình `active-generation` hoặc alias của vector store. Router đọc cấu hình này để chọn đúng `EmbeddingModel` và `VectorStore` theo từng request.

```mermaid
sequenceDiagram
    participant U as User
    participant R as RAG Router
    participant E as Embedding Service
    participant V as Vector Store
    U->>R: Gửi câu hỏi
    R->>R: Đọc active generation
    R->>E: Embed query bằng model của generation
    E-->>R: Query vector
    R->>V: Search index cùng generation
    V-->>R: Các Document liên quan
    R-->>U: Kết quả có bằng chứng
```

Trong thực tế, nếu `VectorStore` tự gọi embedding model khi nhận `SearchRequest`, router có thể chọn vector store bean đã được cấu hình đúng model thay vì gọi `EmbeddingModel` riêng. Điểm quan trọng là lựa chọn model và index phải được gắn với cùng generation trong một request.

### Theo dõi sau cutover

Trong thời gian đầu, theo dõi:

- Lỗi embedding, lỗi truy vấn và lỗi kết nối vector store.
- Độ trễ embedding và search p50/p95.
- Tỷ lệ không có kết quả hoặc kết quả dưới ngưỡng.
- Chất lượng citations, phản hồi người dùng và các bộ đánh giá định kỳ.
- Token, chi phí embedding, chi phí chat và dung lượng index.
- Tỷ lệ tài liệu cập nhật mới được đồng bộ vào generation hiện tại.

### Kế hoạch rollback

Giữ generation A nguyên vẹn trong thời hạn rollback đã thống nhất. Nếu generation B có lỗi nghiêm trọng, chuyển router/alias trở lại A và bảo đảm query embedding cũng quay về Model A. Không chỉ chuyển vector store về A trong khi vẫn dùng Model B để embedding câu hỏi.

Trong thời gian hai generation cùng tồn tại, tiếp tục đồng bộ thay đổi nguồn vào A nếu cần khả năng rollback tức thời. Nếu không dual-write, có thể cần catch-up delta trước khi quay lại A. Chỉ xóa index cũ sau khi hết thời hạn rollback, đã có backup/khả năng tái tạo và đã xác nhận chính sách lưu giữ.

## 9. Cấu hình hai generation trong Spring AI

Trong một ứng dụng Spring Boot, cấu hình mặc định có thể tự tạo một `EmbeddingModel` và một `VectorStore`. Khi cần hai generation cùng chạy, không nên chỉ thay một property dùng chung vì điều đó có thể làm cả index cũ và mới vô tình dùng cùng model.

Có thể tổ chức hai cấu hình riêng:

```java
@Configuration
class RagIndexConfiguration {

    @Bean("generationAEmbeddingModel")
    EmbeddingModel generationAEmbeddingModel(/* provider A config */) {
        // Khởi tạo client/model A theo provider đang sử dụng.
        throw new UnsupportedOperationException("Configure provider A");
    }

    @Bean("generationBEmbeddingModel")
    EmbeddingModel generationBEmbeddingModel(/* provider B config */) {
        // Khởi tạo client/model B theo provider đang sử dụng.
        throw new UnsupportedOperationException("Configure provider B");
    }

    @Bean("generationAVectorStore")
    VectorStore generationAVectorStore(
        @Qualifier("generationAEmbeddingModel") EmbeddingModel model
    ) {
        // Tạo adapter A với collection/index A và model A.
        throw new UnsupportedOperationException("Configure vector store A");
    }

    @Bean("generationBVectorStore")
    VectorStore generationBVectorStore(
        @Qualifier("generationBEmbeddingModel") EmbeddingModel model
    ) {
        // Tạo adapter B với collection/index B và model B.
        throw new UnsupportedOperationException("Configure vector store B");
    }
}
```

Đây là khung minh họa cho cách wiring bean, không phải cấu hình có thể chạy nguyên trạng: phần khởi tạo phụ thuộc provider và vector store cụ thể. Trong ứng dụng thực tế, dùng constructor/client builder và adapter của provider đã chọn; có thể tắt auto-configuration mặc định nếu nó tạo bean trùng hoặc gây nhập nhằng. Dùng `@Qualifier` để chỉ rõ generation được tiêm vào service.

Một lựa chọn khác là chạy job reindex trong một ứng dụng/worker riêng với cấu hình Model B và collection B, trong khi ứng dụng online tiếp tục dùng Model A và Index A. Cách này giảm nguy cơ ảnh hưởng classpath và cấu hình đang phục vụ, đồng thời cho phép giới hạn CPU, concurrency và quota riêng cho migration.

## 10. Tối ưu chi phí và thời gian reindex

Tái lập chỉ mục toàn bộ có thể tạo chi phí lớn vì mỗi chunk cần embedding lại. Có thể lập dự toán theo:

```text
Tổng chi phí embedding ≈
    tổng token của các chunk / đơn giá token
    + chi phí request tối thiểu hoặc phí nền tảng (nếu có)
```

Thời gian phụ thuộc số chunk, batch size, tốc độ provider, giới hạn request, số worker và thời gian ghi vector store. Một số cách tối ưu:

- Batch các chunk theo giới hạn token và số input của provider.
- Dùng bounded concurrency để tận dụng thông lượng mà không vượt rate limit.
- Cache embedding theo checksum chỉ khi cache key bao gồm model ID, model revision, cấu hình embedding và phiên bản tiền xử lý.
- Bỏ qua chunk không đổi chỉ khi xác minh nội dung, chunker version và embedding configuration đều không đổi; khi thay model, cache của model cũ không dùng thay cho model mới.
- Checkpoint theo batch, retry lỗi tạm thời và tiếp tục từ điểm dừng.
- Chạy reindex ngoài giờ cao điểm hoặc phân bổ quota riêng.
- Theo dõi chi phí và thời gian theo generation, không chỉ tổng số request.

Không nên giảm chất lượng dữ liệu bằng cách bỏ ngẫu nhiên chunk để rút ngắn migration. Nếu cần ưu tiên, có thể chia đợt theo tenant hoặc miền dữ liệu nhưng phải giữ trạng thái rõ ràng và bảo đảm router không truy vấn nhầm generation chưa hoàn tất.

## 11. Những lỗi thường gặp khi thay embedding model

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Đổi model cho query nhưng giữ vector tài liệu cũ | Vector không cùng không gian, retrieval sai | Re-embed tài liệu và truy vấn bằng cùng model |
| Model mới có số chiều khác | Lỗi ghi/truy vấn hoặc schema vector không tương thích | Tạo collection/index mới với dimension đúng |
| Cùng số chiều nhưng khác model | Search chạy nhưng thứ hạng không đáng tin | Không trộn vector; dùng generation riêng |
| Xóa index cũ trước khi index mới được đánh giá | Không thể rollback khi chất lượng giảm | Giữ index cũ qua thời hạn ổn định |
| Không đồng bộ delta khi backfill | Index mới thiếu tài liệu cập nhật gần đây | Dùng watermark, change log hoặc dual-write |
| Chỉ so sánh số lượng vector | Không phát hiện retrieval hoặc citations kém | Đánh giá bằng bộ câu hỏi và bằng chứng kỳ vọng |
| Cache embedding không chứa model version | Dùng lại vector của model cũ | Đưa model/config/chunker version vào cache key |
| Hai advisor hoặc service dùng model mặc định không rõ ràng | Một request có thể embedding query sai model | Gắn model và VectorStore theo generation, dùng qualifier rõ ràng |

## 12. Checklist migration

Trước khi bắt đầu:

1. Xác nhận nguồn tài liệu gốc hoặc bản text chuẩn hóa có thể đọc lại.
2. Kiểm kê số tài liệu, chunk, vector, metadata, tài liệu bị thu hồi và tốc độ thay đổi dữ liệu.
3. Ghi lại model cũ, số chiều, metric, chunker version và cấu hình index hiện tại.
4. Đánh giá model mới trên bộ câu hỏi đại diện và chốt cấu hình generation bất biến.
5. Tạo collection/index mới tương thích số chiều và cấu hình vector store.

Trong khi reindex:

6. Đọc snapshot, ghi watermark và tạo lại chunk/vector bằng model mới.
7. Chạy batch có giới hạn, checkpoint, retry và idempotency.
8. Đồng bộ thay đổi tài liệu phát sinh sau snapshot.
9. Theo dõi tiến độ, lỗi, token, chi phí và số lượng vector.
10. Kiểm tra metadata, tài liệu bị xóa và trạng thái đầy đủ của generation mới.

Trước và sau cutover:

11. Chạy bộ đánh giá retrieval, generation, citations, độ trễ và chi phí.
12. Kiểm thử quyền truy cập, tenant filter và yêu cầu xóa trên generation mới.
13. Chuyển router/alias nguyên tử để model query và index luôn cùng generation.
14. Theo dõi sau cutover và giữ index cũ cùng khả năng rollback.
15. Chỉ dọn generation cũ khi hết thời hạn rollback và đáp ứng chính sách lưu giữ.

Thay embedding model là một lần chuyển đổi không gian vector, do đó cần tái tạo vector tài liệu và bảo đảm truy vấn dùng cùng model. Với Spring AI, việc tách `EmbeddingModel`, `VectorStore` và `indexGeneration` thành cấu hình rõ ràng giúp migration có thể chạy song song, đánh giá độc lập và rollback có kiểm soát. Khi kế hoạch bao gồm cả dữ liệu thay đổi trong lúc backfill, chất lượng retrieval, quyền truy cập và chi phí, ứng dụng RAG có thể nâng cấp embedding mà vẫn duy trì tính liên tục của dịch vụ.

# Di chuyển sang mô hình embeddings mới với chỉ mục song song và quay lại

Trong module **Spring AI Embeddings & Vector Store**, embedding model quyết định cách văn bản được biểu diễn thành vector. Khi thay model, thay phiên bản model hoặc thay cấu hình chunking, các vector cũ và mới có thể nằm trong những không gian biểu diễn khác nhau. Vì vậy, triển khai model mới cần một quy trình di chuyển có kiểm soát: tạo chỉ mục mới song song, nạp lại dữ liệu, so sánh chất lượng truy xuất, chuyển lưu lượng và giữ khả năng quay lại model cũ.

Bài thực hành này mô phỏng một hệ thống đang dùng embedding generation **v1** và cần chuyển sang **v2**. Ứng dụng dùng Spring AI `EmbeddingModel` để tạo embedding và `VectorStore` để lưu, tìm kiếm tài liệu. Ta sẽ duy trì hai chỉ mục riêng, đồng bộ thay đổi trong thời gian di chuyển, chạy shadow search, chuyển tuyến truy vấn bằng cấu hình và thực hiện rollback khi cần.

Mục tiêu là hoàn thành được một đợt migration mà dữ liệu nguồn vẫn là nguồn sự thật, truy vấn luôn dùng đúng embedding model tương ứng với chỉ mục, và hệ thống có đủ số liệu để quyết định thời điểm cutover.

## 1. Kịch bản và điều kiện ban đầu

Giả sử hệ thống trợ lý tri thức đang lưu tài liệu trong chỉ mục `vector_store_v1`. Mỗi tài liệu được chia thành chunk, sau đó gửi đến embedding model v1. Đội phát triển muốn chuyển sang model v2 vì model mới có chất lượng truy xuất tốt hơn hoặc chi phí phù hợp hơn.

Trước khi bắt đầu, cần ghi lại cấu hình hiện tại và cấu hình đích:

| Thuộc tính | Generation v1 | Generation v2 |
|---|---|---|
| Embedding model | Model đang chạy | Model dự kiến thay thế |
| Số chiều vector | Theo model v1 | Theo model v2 |
| Metric tương đồng | Ví dụ cosine | Cấu hình tương thích với v2 |
| Chunk size/overlap | Cấu hình hiện tại | Giữ nguyên hoặc thay đổi có chủ đích |
| Tiền xử lý văn bản | Phiên bản hiện tại | Phiên bản được kiểm soát |
| Vector index | `vector_store_v1` | `vector_store_v2` |
| Trạng thái | Đang phục vụ truy vấn | Đang backfill và đánh giá |

Ghi lại cả model ID, phiên bản hoặc snapshot, số chiều vector, cách chuẩn hóa văn bản, tokenizer, chunk size, chunk overlap, metadata schema và metric tương đồng. Những thông tin này tạo thành một **embedding generation** có thể nhận diện được. Không nên chỉ lưu tên model vì một thay đổi tokenizer hoặc cách tiền xử lý cũng có thể làm vector thay đổi.

**Không trộn vector của v1 và v2 trong cùng một không gian tìm kiếm.** Hai model có thể tạo vector khác số chiều hoặc khác cách biểu diễn. Ngay cả khi số chiều bằng nhau, điểm tương đồng giữa vector thuộc hai model khác nhau không có ý nghĩa để xếp hạng chung. Hãy dùng hai bảng, collection hoặc namespace độc lập. Mỗi vector store phải được cấu hình với đúng embedding model dùng để tạo vector của chính chỉ mục đó.

## 2. Kiến trúc migration song song

Trong thời gian di chuyển, nguồn dữ liệu chính vẫn là cơ sở dữ liệu hoặc kho nội dung của ứng dụng. Backfill đọc từ nguồn này để tạo chỉ mục v2. Mọi tài liệu mới hoặc thay đổi tiếp tục được đồng bộ sang cả hai generation. Truy vấn người dùng vẫn đọc v1 cho đến khi v2 đạt điều kiện cutover.

```mermaid
flowchart TD
    A["Nguồn dữ liệu chính"] --> B["Sự kiện tài liệu / Outbox"]
    B --> C["Indexing worker"]
    C --> D["Chunking và metadata"]
    D --> E["EmbeddingModel v1"]
    D --> F["EmbeddingModel v2"]
    E --> G["Vector index v1"]
    F --> H["Vector index v2"]
    I["Backfill worker"] --> A
    I --> F
    J["Truy vấn người dùng"] --> K["Search router"]
    K --> L["Generation đang hoạt động"]
    L --> G
    K -. "Shadow search" .-> H
    M["Đánh giá và dashboard"] --> H
    M --> G
    M --> K
```

Kiến trúc này có ba luồng độc lập:

- **Backfill** nạp toàn bộ dữ liệu hiện có vào v2 theo từng trang hoặc từng lô, có checkpoint để tiếp tục sau lỗi.
- **Dual-write** đồng bộ tài liệu mới, cập nhật và xóa sang cả v1 lẫn v2 trong thời gian migration.
- **Shadow search** chạy cùng truy vấn trên v1 và v2 để so sánh kết quả. Kết quả v2 chưa được trả về người dùng trước khi được phê duyệt.

Dual-write không tạo giao dịch phân tán giữa hai vector store. Có thể xảy ra trường hợp v1 ghi thành công nhưng v2 lỗi, hoặc ngược lại. Hệ thống cần lưu trạng thái đồng bộ theo từng generation và có cơ chế retry. Với hệ thống production, transactional outbox hoặc hàng đợi bền vững giúp không mất sự kiện khi ứng dụng dừng giữa hai lần ghi.

## 3. Tạo hai embedding model và hai vector store

Đặt tên bean rõ ràng để tránh inject nhầm model. Ví dụ dưới đây dùng `SimpleVectorStore` cho lab cục bộ; hai store được tạo riêng và gắn với hai embedding model khác nhau.

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class EmbeddingMigrationConfiguration {

    @Bean("v1VectorStore")
    VectorStore v1VectorStore(
            @Qualifier("v1EmbeddingModel") EmbeddingModel v1Model) {
        return SimpleVectorStore.builder(v1Model).build();
    }

    @Bean("v2VectorStore")
    VectorStore v2VectorStore(
            @Qualifier("v2EmbeddingModel") EmbeddingModel v2Model) {
        return SimpleVectorStore.builder(v2Model).build();
    }
}
```

Hai bean `v1EmbeddingModel` và `v2EmbeddingModel` được cấu hình từ nhà cung cấp embedding tương ứng trong ứng dụng. Chúng phải có cấu hình model, thông tin xác thực và giới hạn request độc lập nếu nhà cung cấp yêu cầu.

`SimpleVectorStore` giữ dữ liệu trong bộ nhớ, phù hợp để thực hành luồng migration và kiểm thử logic. Nó không phải lựa chọn lưu trữ bền vững cho một đợt migration production. Khi dùng PGvector hoặc vector store có persistence khác, tạo hai bảng hoặc collection riêng, chẳng hạn `vector_store_v1` và `vector_store_v2`, mỗi nơi có số chiều đúng với model tương ứng. Giữ nguyên abstraction `VectorStore` để dịch vụ dual-write và search router không phụ thuộc implementation.

Một cấu hình ứng dụng có thể lưu generation đang phục vụ và thông tin từng generation:

```yaml
app:
  embeddings:
    active-generation: v1
    generations:
      v1:
        model: embedding-model-v1
        index: vector_store_v1
        dimensions: 1536
      v2:
        model: embedding-model-v2
        index: vector_store_v2
        dimensions: 3072
```

Các số chiều trong YAML chỉ là ví dụ. Phải thay bằng số chiều do model thực tế cung cấp. Không dùng một giá trị mặc định chung cho hai model. Trong hệ thống thật, lưu thêm phiên bản chunker, preprocessing và metric tương đồng để có thể tái tạo chỉ mục.

## 4. Chuẩn hóa ID và metadata trước khi nạp dữ liệu

Mỗi chunk cần có ID ổn định trong phạm vi generation. Một cách phổ biến là tạo ID từ ID tài liệu nguồn, khóa chunk và hash nội dung. Metadata nên có các trường phục vụ truy vết như:

- `sourceId`: ID tài liệu trong hệ thống nguồn.
- `sourceVersion`: phiên bản hoặc thời điểm cập nhật của tài liệu.
- `chunkIndex`: vị trí chunk trong tài liệu.
- `contentHash`: hash của nội dung chunk.
- `embeddingGeneration`: generation đã tạo vector.
- `chunkerVersion`: phiên bản thuật toán chia chunk.
- `tenantId`, `category`, `status`: metadata nghiệp vụ phục vụ lọc.

Ví dụ tạo một chunk:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

Document chunk = new Document(
    "guide-42-chunk-a81f",
    "VectorStore lưu vector và metadata để truy xuất theo ngữ nghĩa.",
    Map.of(
        "sourceId", "guide-42",
        "sourceVersion", 7,
        "chunkIndex", 0,
        "contentHash", "a81f",
        "embeddingGeneration", "v2",
        "chunkerVersion", "chunker-2",
        "tenantId", "tenant-a"
    )
);
```

Ví dụ ID trên chỉ minh họa cấu trúc. Trong ứng dụng, dùng hash đủ mạnh và quy tắc ID xác định để cùng một nội dung được lập chỉ mục lại không sinh thêm bản sao. Nếu chunker v2 thay đổi ranh giới chunk, ID của chunk có thể thay đổi; cần lưu manifest ánh xạ `sourceId` sang danh sách chunk ID trong từng generation để xóa chunk cũ sau khi chunk mới đã được ghi thành công.

Không dựa vào metadata `embeddingGeneration` để cho phép trộn hai loại vector trong cùng một index. Metadata giúp truy vết và kiểm tra, còn cách ly vật lý giữa các index mới bảo đảm truy vấn không so sánh các vector không tương thích.

## 5. Dual-write cho tài liệu mới và tài liệu cập nhật

Khi migration đang diễn ra, mọi thay đổi từ nguồn cần được gửi tới cả hai index. Đoạn mã sau minh họa cách thử ghi độc lập vào từng store và trả trạng thái riêng:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class DualIndexWriter {

    private final VectorStore v1;
    private final VectorStore v2;

    DualIndexWriter(
            @Qualifier("v1VectorStore") VectorStore v1,
            @Qualifier("v2VectorStore") VectorStore v2) {
        this.v1 = v1;
        this.v2 = v2;
    }

    record WriteResult(boolean v1Succeeded, boolean v2Succeeded) {
        boolean fullySynchronized() {
            return v1Succeeded && v2Succeeded;
        }
    }

    WriteResult addToBoth(List<Document> chunks) {
        boolean v1Succeeded = tryAdd(v1, chunks);
        boolean v2Succeeded = tryAdd(v2, chunks);
        return new WriteResult(v1Succeeded, v2Succeeded);
    }

    private boolean tryAdd(VectorStore store, List<Document> chunks) {
        try {
            store.add(chunks);
            return true;
        } catch (RuntimeException exception) {
            // Ghi log mã lỗi và generation; không ghi nội dung tài liệu.
            return false;
        }
    }
}
```

Ví dụ này cho thấy hai kết quả ghi độc lập; phần xử lý lỗi đã được rút gọn để tập trung vào luồng. Ứng dụng thật cần ghi trạng thái thất bại vào outbox hoặc bảng đồng bộ, có retry với backoff, giới hạn số lần thử và đưa sự kiện lỗi kéo dài vào dead-letter queue. Không được bỏ qua kết quả `false` rồi đánh dấu tài liệu đã đồng bộ hoàn toàn.

Cần bảo đảm thao tác có tính idempotent. Cùng một sự kiện có thể được gửi lại sau timeout hoặc khi worker khởi động lại. Kiểm tra hành vi `add` của vector store đang sử dụng: backend có upsert theo ID hay tạo bản ghi trùng? Nếu không có upsert, triển khai thao tác xóa ID cũ rồi thêm lại theo cách có thể phục hồi an toàn, hoặc dùng API cập nhật phù hợp của backend.

Khi xóa tài liệu nguồn, gửi sự kiện xóa đến cả hai generation. Nếu chỉ xóa ở v1, tài liệu có thể vẫn xuất hiện trong kết quả shadow search hoặc khi v2 được cutover. Ghi nhận trạng thái xóa theo từng generation và chỉ hoàn tất sự kiện khi cả hai index đã xác nhận.

## 6. Backfill chỉ mục v2 theo checkpoint

Backfill đọc tài liệu từ nguồn dữ liệu chính theo từng trang, chuyển nội dung thành chunk bằng cấu hình dành cho v2, rồi ghi vào v2. Không cần tải toàn bộ kho tài liệu vào bộ nhớ. Checkpoint giúp worker tiếp tục từ vị trí cuối cùng đã xử lý thành công.

Một giao diện nguồn dữ liệu đơn giản có thể như sau:

```java
import java.util.List;

record SourceDocument(String id, long version, String text) {}

record SourcePage(
    List<SourceDocument> documents,
    String nextCursor,
    boolean hasNext
) {}

interface SourceRepository {
    SourcePage fetchAfter(String cursor, int pageSize);
}

interface V2Chunker {
    List<org.springframework.ai.document.Document> split(SourceDocument source);
}

interface MigrationCheckpoint {
    String loadCursor();
    void saveCursor(String cursor);
}
```

Worker backfill chỉ ghi vào index v2:

```java
import org.springframework.ai.vectorstore.VectorStore;

class V2BackfillWorker {

    private final SourceRepository sourceRepository;
    private final V2Chunker chunker;
    private final MigrationCheckpoint checkpoint;
    private final VectorStore v2VectorStore;

    V2BackfillWorker(
            SourceRepository sourceRepository,
            V2Chunker chunker,
            MigrationCheckpoint checkpoint,
            VectorStore v2VectorStore) {
        this.sourceRepository = sourceRepository;
        this.chunker = chunker;
        this.checkpoint = checkpoint;
        this.v2VectorStore = v2VectorStore;
    }

    void run(int pageSize) {
        String cursor = checkpoint.loadCursor();

        while (true) {
            SourcePage page = sourceRepository.fetchAfter(cursor, pageSize);
            if (page.documents().isEmpty()) {
                break;
            }

            for (SourceDocument source : page.documents()) {
                var chunks = chunker.split(source);
                v2VectorStore.add(chunks);
            }

            // Chỉ lưu checkpoint sau khi toàn bộ trang đã được ghi thành công.
            cursor = page.nextCursor();
            checkpoint.saveCursor(cursor);

            if (!page.hasNext()) {
                break;
            }
        }
    }
}
```

Trong ví dụ, checkpoint được lưu sau khi cả trang hoàn tất. Nếu một chunk trong trang lỗi, exception cần làm dừng trang và worker sẽ thử lại từ checkpoint trước đó. Do đó, thao tác ghi phải idempotent. Với tập dữ liệu lớn, có thể lưu checkpoint theo từng tài liệu hoặc từng batch đã xác nhận thành công để giảm khối lượng phải chạy lại.

Backfill cần xử lý đồng thời với dual-write. Một tài liệu có thể được cập nhật sau khi backfill đã đọc phiên bản cũ. Để tránh ghi đè dữ liệu mới bằng dữ liệu cũ, lưu `sourceVersion` hoặc `updatedAt` trong metadata và áp dụng quy tắc chỉ chấp nhận phiên bản mới hơn. Có thể dùng watermark hoặc CDC để xác định các thay đổi phát sinh sau thời điểm bắt đầu backfill. Trước cutover, phải xử lý hết phần thay đổi còn tồn đọng.

Nếu v2 sử dụng chunking khác v1, không sao chép vector v1 sang v2. Phải tạo lại chunk và embedding từ nội dung nguồn bằng pipeline v2. Sau khi xác nhận chunk mới đã ghi đầy đủ, đối chiếu manifest để xóa các chunk v2 cũ thuộc phiên bản nguồn trước đó.

## 7. Chạy shadow search và so sánh chất lượng

Khi v2 đã có phần lớn dữ liệu, gửi cùng truy vấn đến hai vector store. Mỗi store tự tạo embedding truy vấn bằng model được cấu hình cho nó. Kết quả v1 vẫn là kết quả trả về cho người dùng; kết quả v2 chỉ phục vụ đánh giá.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Qualifier;

class ShadowSearchService {

    private final VectorStore v1;
    private final VectorStore v2;

    ShadowSearchService(
            @Qualifier("v1VectorStore") VectorStore v1,
            @Qualifier("v2VectorStore") VectorStore v2) {
        this.v1 = v1;
        this.v2 = v2;
    }

    record Comparison(List<Document> v1Results, List<Document> v2Results) {}

    Comparison compare(String query, int topK) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(topK)
            .build();

        List<Document> oldResults = v1.similaritySearch(request);
        List<Document> newResults = v2.similaritySearch(request);

        return new Comparison(oldResults, newResults);
    }
}
```

Đoạn mã chạy tuần tự để dễ quan sát trong lab. Trong production, shadow search thường chạy bất đồng bộ hoặc trên một tỷ lệ request được chọn, có timeout và giới hạn concurrency. Lỗi hoặc độ trễ của v2 không được làm chậm hay làm hỏng kết quả chính từ v1. Không ghi nội dung truy vấn và tài liệu vào log metric; dùng trace ID hoặc mã truy vấn đã ẩn danh nếu cần đối chiếu.

Không chỉ so sánh hai danh sách ID rồi chọn danh sách dài hơn. Cần có tập truy vấn đánh giá với kết quả liên quan đã được gán nhãn hoặc được chuyên gia xác nhận. Một số thước đo thường dùng:

- **Recall@k**: tỷ lệ tài liệu liên quan được tìm thấy trong top k trên tổng số tài liệu liên quan đã biết.
- **MRR**: nghịch đảo thứ hạng của kết quả liên quan đầu tiên, lấy trung bình trên tập truy vấn.
- **nDCG@k**: đánh giá thứ hạng khi mỗi kết quả có mức độ liên quan khác nhau.
- **Latency p95/p99**: độ trễ tìm kiếm ở phân vị cao.
- **Coverage**: tỷ lệ tài liệu nguồn hiện hành đã có trong index v2.
- **Error rate và cost**: tỷ lệ lỗi, token và chi phí của model mới.

Ví dụ, nếu một truy vấn có 4 tài liệu được đánh dấu là liên quan và v2 tìm thấy 3 tài liệu trong top 5, Recall@5 là `3 / 4 = 0,75`. Cần xem đồng thời chất lượng, độ trễ, chi phí và các bộ lọc metadata. Model mới có thể cải thiện truy vấn tiếng Việt nhưng làm giảm chất lượng với một nhóm tài liệu chuyên ngành; vì vậy tập đánh giá phải đại diện cho ngôn ngữ, loại tài liệu và trường hợp sử dụng thật.

Kiểm tra riêng các điều kiện bảo mật: cùng một truy vấn phải áp dụng cùng tenant filter và quyền truy cập trên cả hai generation. Shadow search không được mở rộng phạm vi dữ liệu mà người dùng được phép nhìn thấy. Nếu có filter metadata, hãy xác minh mọi kết quả v1 và v2 đều thỏa điều kiện đó.

## 8. Điều kiện trước khi cutover

Chỉ chuyển lưu lượng khi v2 đáp ứng các cổng kiểm tra đã thống nhất. Một bộ tiêu chí có thể gồm:

| Điều kiện | Bằng chứng cần có |
|---|---|
| Coverage | Tất cả tài liệu hiện hành đến watermark đã có trong v2 |
| Đồng bộ | Không còn outbox hoặc dead-letter event chưa xử lý vượt ngưỡng cho phép |
| Tính mới | Các cập nhật và xóa mới nhất đã được áp dụng vào v2 |
| Tương thích | Vector dimension, metric và model của v2 khớp cấu hình index |
| Chất lượng | Recall@k, MRR hoặc nDCG đạt mục tiêu trên tập đánh giá |
| Hiệu năng | p95/p99 đáp ứng SLA ở tải đại diện |
| Chi phí | Chi phí ước tính nằm trong ngân sách |
| Bảo mật | Tenant filter, metadata filter và quyền truy cập được kiểm tra |
| Vận hành | Có dashboard, cảnh báo, runbook và người chịu trách nhiệm rollback |

Ngoài số lượng bản ghi, nên kiểm tra mẫu theo từng nhóm tài liệu và tenant. Một tổng số coverage bằng 100% vẫn có thể che giấu một tenant hoặc một loại tài liệu bị thiếu. Đối chiếu ID nguồn, source version và danh sách chunk theo manifest. Kiểm tra các tài liệu đã xóa không còn xuất hiện trong v2.

Đặt một thời điểm đóng băng hoặc watermark rõ ràng cho đợt đối soát cuối. Nếu hệ thống tiếp tục nhận ghi trong lúc kiểm tra, phải bảo đảm mọi thay đổi sau watermark vẫn được dual-write và được xác nhận trước khi chuyển tuyến.

## 9. Cutover bằng search router

Không đổi model bằng cách sửa một bean dùng chung trong khi chỉ mục cũ vẫn đang phục vụ. Thay vào đó, search router chọn một vector store đã gắn với embedding model tương ứng. Cấu hình generation hoạt động có thể được điều khiển bằng feature flag hoặc cấu hình tập trung.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Qualifier;

interface ActiveEmbeddingGeneration {
    String current();
}

class EmbeddingSearchRouter {

    private final VectorStore v1;
    private final VectorStore v2;
    private final ActiveEmbeddingGeneration activeGeneration;

    EmbeddingSearchRouter(
            @Qualifier("v1VectorStore") VectorStore v1,
            @Qualifier("v2VectorStore") VectorStore v2,
            ActiveEmbeddingGeneration activeGeneration) {
        this.v1 = v1;
        this.v2 = v2;
        this.activeGeneration = activeGeneration;
    }

    List<Document> search(String query, int topK) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(topK)
            .build();

        return switch (activeGeneration.current()) {
            case "v1" -> v1.similaritySearch(request);
            case "v2" -> v2.similaritySearch(request);
            default -> throw new IllegalStateException(
                "Unknown embedding generation"
            );
        };
    }
}
```

`ActiveEmbeddingGeneration` là abstraction đọc feature flag hoặc cấu hình tập trung. Trong lab có thể triển khai bằng một giá trị cấu hình; production nên có cách thay đổi có kiểm soát, ghi audit log và xác nhận tất cả instance đã nhận generation mới.

Thực hiện cutover theo từng bước:

1. Xác nhận v2 đạt toàn bộ điều kiện ở phần trước.
2. Giữ dual-write để cả v1 và v2 tiếp tục nhận thay đổi.
3. Chuyển một tỷ lệ nhỏ lưu lượng sang v2 nếu hệ thống hỗ trợ canary.
4. Theo dõi lỗi, latency, chất lượng kết quả và chi phí.
5. Tăng dần tỷ lệ lên 100% khi các chỉ số ổn định.
6. Ghi lại thời điểm cutover, generation, phiên bản cấu hình và người phê duyệt.

Với canary, mỗi request phải được định tuyến tới đúng một generation chính để trả kết quả. Có thể chạy shadow search ở generation còn lại để tiếp tục so sánh, nhưng không trộn kết quả từ hai index trong cùng một danh sách xếp hạng.

## 10. Rollback về generation v1

Rollback cần được chuẩn bị trước khi cutover. Trong thời gian theo dõi sau chuyển đổi, giữ nguyên index v1 và tiếp tục dual-write mọi thay đổi vào cả hai generation. Nếu chỉ ghi vào v2 sau cutover, v1 sẽ dần lỗi thời và không còn là phương án quay lại đáng tin cậy.

Khi phát hiện lỗi nghiêm trọng, rollback thực hiện bằng cách đổi active generation từ v2 về v1. Search router tiếp tục dùng vector store và embedding model v1; không cần chuyển đổi vector v2 ngược về v1. Hai index độc lập nên việc quay lại chủ yếu là đổi tuyến truy vấn.

Quy trình rollback:

1. Xác định điều kiện kích hoạt, ví dụ tỷ lệ lỗi vượt ngưỡng, p95 vi phạm SLA, Recall@k giảm hoặc lỗi filter/tenant.
2. Đổi feature flag `active-generation` về `v1`.
3. Xác nhận các instance đang phục vụ đã nhận cấu hình mới.
4. Chạy truy vấn smoke test và xác minh kết quả được tạo từ v1.
5. Tiếp tục dual-write để giữ v1 đồng bộ với nguồn dữ liệu.
6. Ghi nhận nguyên nhân, thời điểm và tác động; giữ v2 để điều tra và sửa lỗi.

Rollback traffic không có nghĩa là xóa index v2. Giữ dữ liệu và metric của v2 để phân tích. Nếu nguyên nhân được khắc phục, có thể chạy lại shadow search và canary. Chỉ kết thúc dual-write và lên kế hoạch xóa index cũ sau khi hết cửa sổ rollback, có quyết định vận hành rõ ràng và đã xác nhận không còn phụ thuộc nào vào generation cũ.

Nếu migration thất bại giữa backfill, không cần xóa toàn bộ dữ liệu rồi làm lại ngay. Dựa vào checkpoint, manifest, source version và trạng thái từng generation để tiếp tục hoặc khởi tạo lại đúng phần bị lỗi. Trước khi chạy lại, xác minh thao tác ghi có idempotent và không để chunk lỗi thời còn tồn tại.

## 11. Theo dõi tiến độ và chi phí migration

Migration tạo thêm tải vì ứng dụng có thể gọi hai embedding model, ghi hai vector store và chạy shadow search. Hãy tách metric theo generation và operation để nhìn được phần tải tăng thêm.

| Metric cần theo dõi | Cách dùng |
|---|---|
| Số tài liệu nguồn đã quét | Đo tiến độ backfill |
| Số chunk đã ghi vào v2 | Theo dõi lượng vector đã tạo |
| Số tài liệu còn thiếu | Đo coverage còn lại |
| Checkpoint hoặc watermark | Biết vị trí backfill đã xác nhận |
| Số sự kiện dual-write lỗi | Phát hiện index bị lệch |
| Độ trễ đồng bộ | Đo khoảng cách giữa cập nhật nguồn và index |
| Token theo generation | Tách chi phí embedding v1 và v2 |
| Shadow search latency | Theo dõi tác động khi chạy song song |
| Error rate theo index | Phát hiện lỗi riêng ở một generation |

Ước tính chi phí migration bằng tổng token backfill v2, token dual-write trong thời gian chuyển đổi và token shadow query. Tránh cộng trùng token nếu một metric ở tầng indexer đếm lô nghiệp vụ còn metric ở tầng provider đếm request retry. Phải xác định rõ ranh giới của từng counter trước khi tổng hợp.

Giới hạn tốc độ backfill theo quota của nhà cung cấp và tải vector database. Có thể điều chỉnh page size, batch size, concurrency và khoảng nghỉ giữa các lô. Khi có rate limit hoặc timeout, retry với exponential backoff và jitter; không tăng concurrency liên tục khi hệ thống đang quá tải.

## 12. Bài thực hành theo từng giai đoạn

Thực hiện trên môi trường lab có hai embedding model được cấu hình và hai vector store độc lập. Nếu chỉ có một provider, có thể dùng hai model hoặc hai phiên bản cấu hình khác nhau; không dùng một embedding model giả định rằng chỉ cần đổi nhãn generation là đã tạo ra vector mới.

**Giai đoạn A — Chuẩn bị**

1. Tạo hai bean `EmbeddingModel` với qualifier `v1EmbeddingModel` và `v2EmbeddingModel`.
2. Tạo hai bean `VectorStore` riêng, mỗi bean gắn với model tương ứng.
3. Ghi lại model ID, dimension, metric tương đồng và cấu hình chunking.
4. Tạo một tập dữ liệu nguồn gồm nhiều tài liệu, có metadata tenant và category.
5. Lập chỉ mục dữ liệu ban đầu vào v1 và xác nhận truy vấn hiện tại hoạt động.

**Giai đoạn B — Nạp song song**

1. Bật dual-write cho tài liệu mới và các cập nhật.
2. Chạy backfill từ nguồn dữ liệu chính vào v2 theo từng trang.
3. Lưu checkpoint sau mỗi trang đã ghi thành công.
4. Mô phỏng một lô lỗi, xác nhận worker tiếp tục từ checkpoint và không tạo bản ghi trùng.
5. Cập nhật rồi xóa một tài liệu trong lúc backfill; xác nhận trạng thái cuối cùng ở cả hai index khớp nguồn.

**Giai đoạn C — Đánh giá**

1. Tạo bộ truy vấn có tài liệu liên quan được gán nhãn.
2. Chạy cùng truy vấn trên v1 và v2.
3. Tính Recall@k hoặc MRR cho từng generation.
4. So sánh latency, error rate, token và chi phí ước tính.
5. Kiểm tra filter theo tenant và category trên cả hai index.
6. Xác nhận v2 không thiếu cập nhật mới nhất và không trả về tài liệu đã xóa.

**Giai đoạn D — Cutover và rollback**

1. Chuyển router từ v1 sang v2 ở môi trường lab.
2. Chạy smoke test và xác nhận truy vấn dùng v2.
3. Mô phỏng lỗi v2 hoặc hạ chất lượng kết quả dưới ngưỡng.
4. Đổi active generation về v1.
5. Xác nhận truy vấn tiếp tục hoạt động bằng v1 và dual-write vẫn giữ cả hai index đồng bộ.

## 13. Tiêu chí hoàn thành

Bài thực hành hoàn tất khi có thể chứng minh được các điểm sau:

- Hai generation có embedding model và vector index riêng, không trộn vector.
- Backfill v2 đọc từ nguồn chính, chia chunk theo cấu hình v2 và có checkpoint.
- Tài liệu mới, cập nhật và xóa được đồng bộ tới cả hai generation; lỗi đồng bộ có thể retry và quan sát.
- Shadow search dùng đúng embedding model cho từng index và không ảnh hưởng kết quả chính.
- Chất lượng truy xuất được đánh giá trên tập truy vấn có nhãn, cùng với latency, error rate và cost.
- Search router có thể chuyển từ v1 sang v2 và quay lại v1 bằng cấu hình hoặc feature flag.
- Index v1 được giữ đồng bộ trong cửa sổ rollback.
- Có log, metric, checkpoint và thông tin generation đủ để giải thích một lần migration.

Sau bài thực hành, người học có thể tổ chức việc thay embedding model như một quy trình vận hành có thể kiểm chứng: tạo index mới, nạp dữ liệu song song, đánh giá kết quả, chuyển tuyến theo từng bước và quay lại generation cũ khi cần. Đây là kỹ thuật quan trọng để nâng cấp chất lượng embedding trong ứng dụng Spring AI mà vẫn duy trì khả năng truy xuất và kiểm soát rủi ro thay đổi.


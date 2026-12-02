# Xây dựng chỉ mục mới song song rồi chuyển truy vấn và có phương án quay lại

Khi thay đổi mô hình embedding, số chiều vector, cách chia chunk, metadata hoặc cấu hình tìm kiếm, ứng dụng thường phải xây dựng lại chỉ mục vector. Nếu xóa chỉ mục đang hoạt động rồi mới nạp dữ liệu mới, hệ thống có thể mất khả năng truy xuất trong thời gian dài. Quá trình nạp cũng có thể thất bại giữa chừng, để lại một chỉ mục không đầy đủ và khó khôi phục.

Một cách triển khai an toàn hơn là tạo một thế hệ chỉ mục mới bên cạnh thế hệ đang phục vụ. Ứng dụng tiếp tục đọc từ chỉ mục cũ trong khi nạp dữ liệu và đồng bộ thay đổi sang chỉ mục mới. Sau khi kiểm tra độ đầy đủ, chất lượng truy xuất và khả năng đáp ứng, hệ thống chuyển luồng truy vấn sang thế hệ mới bằng một thay đổi định tuyến có thể đảo ngược. Chỉ mục cũ được giữ lại trong thời gian rollback đã định.

Trong Spring AI, `VectorStore` cung cấp API chung để thêm tài liệu, tìm kiếm tương đồng và xóa vector. Cách tạo namespace, collection, bảng hoặc index riêng phụ thuộc vào backend như PGvector hay một vector database khác. Vì vậy, kiến trúc ứng dụng cần quản lý thế hệ chỉ mục và định tuyến rõ ràng, còn mỗi cấu hình `VectorStore` phải được gắn với đúng vùng lưu trữ và cấu hình embedding của thế hệ tương ứng.

## 1. Vì sao cần xây dựng song song

Một chỉ mục vector không chỉ là tập hợp các vector. Kết quả truy xuất còn phụ thuộc vào nhiều quyết định được đưa ra trong lúc tạo dữ liệu:

- Embedding model, phiên bản model, nhà cung cấp và số chiều vector.
- Cách chuẩn hóa văn bản, parser và bộ tiền xử lý.
- Kích thước chunk, overlap, quy tắc tạo ID và cách gắn metadata.
- Metric khoảng cách, cấu hình index và bộ lọc metadata.
- Phiên bản schema của tài liệu và quy tắc phân quyền theo tenant, owner hoặc project.

Nếu thay đổi một trong các yếu tố trên, dữ liệu cũ và mới có thể không còn tương thích. Ví dụ, vector tạo từ hai embedding model khác nhau không nên được trộn trong cùng một không gian tìm kiếm chỉ vì chúng có cùng số chiều. Tương tự, khi đổi số chiều, backend có thể yêu cầu schema hoặc bảng mới.

Xây dựng song song tạo ra hai phạm vi rõ ràng:

| Thế hệ | Vai trò | Trạng thái điển hình |
|---|---|---|
| `generation-17` | Chỉ mục đang phục vụ truy vấn | `ACTIVE` |
| `generation-18` | Chỉ mục đang được xây dựng và kiểm tra | `BUILDING`, sau đó `READY` |

Trong giai đoạn chuyển đổi, chỉ mục cũ tiếp tục đáp ứng người dùng. Chỉ mục mới nhận bản chụp dữ liệu ban đầu và các thay đổi phát sinh sau thời điểm chụp. Khi đạt tiêu chí sẵn sàng, ứng dụng chuyển con trỏ thế hệ đang hoạt động sang chỉ mục mới. Nếu phát hiện vấn đề sau chuyển đổi, con trỏ có thể được đưa về chỉ mục cũ trong khi nhóm vận hành điều tra.

## 2. Kiến trúc thế hệ chỉ mục

Mỗi thế hệ nên có một định danh ổn định và một bản ghi mô tả cách tạo ra nó. Có thể lưu manifest trong cơ sở dữ liệu nghiệp vụ:

```text
IndexGeneration
  generation_id          = generation-18
  status                 = BUILDING
  vector_store_location  = embeddings_v18
  embedding_model        = embedding-model-b
  embedding_dimensions   = 1024
  chunking_version       = chunk-v4
  metadata_schema        = metadata-v3
  distance_metric        = cosine
  source_snapshot        = 2026-11-29T00:00:00Z
  source_change_position = 845120
  indexed_documents      = 0
  last_applied_position  = 845120
  created_at             = 2026-11-29T00:02:00Z
```

Đây là cấu trúc minh họa; kiểu dữ liệu và tên trường thực tế do ứng dụng quyết định. Manifest giúp nhóm vận hành biết chỉ mục được tạo từ nguồn dữ liệu nào, dùng cấu hình embedding nào và đã xử lý đến vị trí thay đổi nào.

Các trạng thái thường dùng:

| Trạng thái | Ý nghĩa |
|---|---|
| `BUILDING` | Đang nạp snapshot hoặc xử lý thay đổi mới |
| `CATCHING_UP` | Đã nạp phần lớn dữ liệu và đang theo kịp luồng thay đổi |
| `VALIDATING` | Đang kiểm tra tính đầy đủ, chất lượng và hiệu năng |
| `READY` | Đạt tiêu chí để chuyển truy vấn |
| `ACTIVE` | Đang được chọn làm thế hệ phục vụ chính |
| `RETIRED` | Đã ngừng phục vụ nhưng còn được giữ để rollback hoặc đối soát |
| `FAILED` | Không thể tiếp tục; cần điều tra hoặc tạo lại |

Một sơ đồ triển khai tổng quát:

```mermaid
flowchart TD
    SRC[Kho dữ liệu nguồn] --> SNAP[Snapshot tại mốc W0]
    SRC --> OUTBOX[Outbox hoặc CDC]
    SNAP --> BUILD[Nạp và embedding theo lô]
    BUILD --> NEW[(Chỉ mục thế hệ mới)]
    OUTBOX --> REPLAY[Phát lại thay đổi sau W0]
    REPLAY --> NEW
    OLD[(Chỉ mục thế hệ hiện tại)] --> READ[Định tuyến truy vấn]
    NEW --> CHECK[Kiểm tra và canary]
    CHECK --> SWITCH[Chuyển con trỏ active generation]
    SWITCH --> READ
    READ --> CLIENT[Ứng dụng]
    OLD --> ROLLBACK[Rollback nếu cần]
    ROLLBACK --> READ
```

Chỉ mục cũ và mới phải có phạm vi lưu trữ độc lập, ví dụ hai collection, hai bảng hoặc hai namespace. Nếu hai thế hệ dùng chung một bảng, cần có cơ chế phân vùng thế hệ đáng tin cậy và mọi truy vấn đều phải lọc đúng thế hệ. Với thay đổi số chiều hoặc schema không tương thích, tách bảng hoặc collection thường dễ kiểm soát hơn.

## 3. Xác định snapshot và ghi nhận thay đổi mới

Đây là bước quan trọng nhất để tránh chỉ mục mới bị thiếu dữ liệu khi nguồn vẫn tiếp tục thay đổi.

### 3.1. Chốt mốc snapshot W0

Giả sử dữ liệu nguồn có một luồng thay đổi tăng dần. Hệ thống cần xác định một vị trí nhất quán `W0` để biết snapshot phản ánh trạng thái nguồn tại thời điểm nào. Tùy nền tảng dữ liệu, vị trí này có thể là transaction snapshot, log sequence number, CDC offset hoặc watermark được tạo bởi cơ chế outbox.

Quy trình tổng quát:

1. Tạo thế hệ chỉ mục mới ở trạng thái `BUILDING`.
2. Chốt snapshot và vị trí thay đổi `W0` theo cơ chế nhất quán của kho nguồn.
3. Bắt đầu lưu giữ hoặc tiêu thụ mọi thay đổi có vị trí sau `W0`.
4. Đọc toàn bộ tài liệu thuộc snapshot và nạp chúng vào thế hệ mới.
5. Phát lại các sự kiện sau `W0` theo đúng thứ tự hoặc theo phiên bản của từng tài liệu.

Nếu hệ thống đọc snapshot bằng phân trang thông thường trong lúc dữ liệu liên tục được cập nhật, các trang có thể bị trùng hoặc bỏ sót bản ghi. Dùng transaction snapshot phù hợp, cơ chế CDC, hoặc một truy vấn theo phiên bản có bảo đảm nhất quán. Không nên coi `updated_at` đơn lẻ là watermark tuyệt đối nếu đồng hồ, độ phân giải timestamp hoặc giao dịch ghi có thể làm các cập nhật cùng thời điểm bị sắp xếp sai.

### 3.2. Dùng transactional outbox hoặc CDC

Với transactional outbox, ứng dụng ghi thay đổi nghiệp vụ và sự kiện vào cùng một giao dịch cơ sở dữ liệu. Worker đọc outbox và cập nhật các thế hệ chỉ mục cần đồng bộ. Nếu tiến trình bị dừng sau khi giao dịch nguồn commit, sự kiện vẫn còn để xử lý lại.

Ví dụ payload sự kiện:

```json
{
  "eventId": "evt-845121",
  "aggregateType": "document",
  "aggregateId": "doc-2048",
  "aggregateVersion": 12,
  "operation": "UPSERT",
  "sourcePosition": 845121
}
```

Sự kiện xóa nên được biểu diễn bằng tombstone hoặc một operation `DELETE`, để thế hệ mới có thể xóa tài liệu tương ứng ngay cả khi snapshot ban đầu vẫn chứa phiên bản cũ. Không xóa sự kiện khỏi outbox chỉ vì một thế hệ đã xử lý xong nếu thế hệ khác vẫn cần sự kiện đó.

Khi bắt đầu migration, hệ thống phải bảo đảm không có khoảng trống giữa snapshot và luồng sự kiện. Ví dụ, nếu snapshot được chốt tại `W0`, consumer cần bắt đầu từ vị trí ngay sau `W0`; sự kiện đến trước khi snapshot hoàn tất phải được giữ lại hoặc phát lại được. Cơ chế lưu giữ log phải đủ lâu để hoàn tất việc nạp và bắt kịp.

## 4. Nạp dữ liệu vào thế hệ mới

### 4.1. Cố định cấu hình xử lý

Trước khi nạp, hãy cố định parser, chunker, embedding model, quy tắc tạo ID và schema metadata trong manifest. Nếu cấu hình thay đổi giữa chừng, cùng một thế hệ có thể chứa dữ liệu được tạo theo nhiều quy tắc khác nhau. Khi cần thay đổi cấu hình, tạo một thế hệ mới khác hoặc đánh dấu thế hệ hiện tại `FAILED` và bắt đầu lại theo quy trình đã kiểm soát.

Ví dụ một tài liệu được chuyển thành các `Document` có metadata:

```java
import java.util.Map;
import org.springframework.ai.document.Document;

Document chunk = new Document(
        "Nội dung một đoạn đã được chuẩn hóa...",
        Map.of(
                "document_id", "doc-2048",
                "tenant_id", "tenant-42",
                "chunk_number", 3,
                "chunking_version", "chunk-v4",
                "source_version", 12
        )
);
```

Các trường phân quyền như `tenant_id` phải được tạo từ dữ liệu nguồn đã xác thực, không nhận trực tiếp từ nội dung do người dùng gửi. Nếu cần lọc theo quyền truy cập trong truy vấn, metadata của thế hệ mới phải bảo toàn các trường cần thiết theo schema đã định.

### 4.2. Dùng ID ổn định và ghi nhận checkpoint

Một lần nạp có thể bị gián đoạn sau khi vector store đã ghi dữ liệu nhưng trước khi worker ghi checkpoint. Khi chạy lại, cùng tài liệu có thể được xử lý lần nữa. Vì vậy, cần thiết kế thao tác ghi có thể lặp an toàn.

ID vector nên được tạo xác định từ các thành phần như `documentId`, phiên bản tài liệu và định danh chunk. Ví dụ:

```text
vectorId = hash(documentId + sourceVersion + chunkIdentity)
```

Nếu hai thế hệ nằm ở hai collection riêng, cùng một vector ID có thể tồn tại độc lập ở mỗi collection. Nếu dùng chung bảng với metadata `generation_id`, ID cần duy nhất trong phạm vi bảng, ví dụ kết hợp generation vào khóa.

Không nên giả định mọi triển khai `VectorStore.add(...)` đều có semantics upsert giống nhau. Cần kiểm tra hành vi của backend và cung cấp adapter ghi idempotent phù hợp. Có backend ghi đè theo ID, có backend báo lỗi khi ID đã tồn tại, và có backend có cơ chế upsert riêng.

Ví dụ phần ghi theo lô ở mức Spring AI:

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public class GenerationBatchWriter {

    private final VectorStore targetStore;
    private final BatchCheckpointRepository checkpoints;
    private final IdempotentVectorWriter idempotentWriter;

    public GenerationBatchWriter(
            VectorStore targetStore,
            BatchCheckpointRepository checkpoints,
            IdempotentVectorWriter idempotentWriter) {
        this.targetStore = targetStore;
        this.checkpoints = checkpoints;
        this.idempotentWriter = idempotentWriter;
    }

    public void writeBatch(String generationId, String batchId,
                           List<Document> documents) {
        if (checkpoints.isCompleted(generationId, batchId)) {
            return;
        }

        // Adapter dùng semantics ghi phù hợp với backend đã chọn.
        idempotentWriter.write(targetStore, documents);

        // Chỉ checkpoint sau khi backend xác nhận batch đã được ghi.
        checkpoints.markCompleted(generationId, batchId);
    }
}
```

`BatchCheckpointRepository` và `IdempotentVectorWriter` là thành phần do ứng dụng triển khai. Ví dụ này cho thấy thứ tự cần giữ: kiểm tra checkpoint, ghi vector, rồi mới đánh dấu hoàn tất. Nếu ghi vector thành công nhưng checkpoint thất bại, lần chạy lại sẽ ghi lại cùng batch; adapter phải bảo đảm lần ghi lặp không tạo dữ liệu trùng hoặc làm sai nội dung.

Checkpoint nên lưu generation, batch hoặc document, source version, số chunk, checksum, trạng thái, số lần thử và thời điểm xử lý. Khi một batch lỗi, worker có thể retry batch đó thay vì chạy lại toàn bộ snapshot.

### 4.3. Xử lý cập nhật và xóa trong lúc build

Trong khi snapshot đang được nạp, một tài liệu có thể được sửa hoặc xóa. Có hai cách xử lý phổ biến:

- Nạp snapshot rồi phát lại các sự kiện sau `W0`, theo thứ tự và phiên bản nguồn.
- Dùng worker đồng bộ liên tục để áp dụng sự kiện vào thế hệ mới ngay khi dữ liệu snapshot được nạp, với cơ chế chống ghi phiên bản cũ đè phiên bản mới.

Ở cả hai cách, cần lưu `aggregateVersion` hoặc phiên bản nguồn. Nếu sự kiện phiên bản 11 đến muộn sau phiên bản 12, worker không được để nội dung phiên bản 11 ghi đè vector mới. Với sự kiện xóa, tombstone phải có phiên bản để một sự kiện upsert cũ đến trễ không khôi phục tài liệu đã xóa.

Nếu chunking thay đổi, một lần cập nhật có thể làm thay đổi số lượng và định danh chunk. Quy trình phải xóa các chunk cũ thuộc tài liệu đó trong thế hệ mới trước hoặc cùng lúc với việc ghi bộ chunk mới theo một thao tác có thể phục hồi. Không để chunk cũ sót lại rồi xuất hiện cùng chunk mới trong kết quả tìm kiếm.

## 5. Bắt kịp thay đổi và xác nhận thế hệ mới sẵn sàng

Khi snapshot hoàn tất, chuyển trạng thái sang `CATCHING_UP`. Consumer xử lý outbox hoặc CDC đến vị trí mới nhất. Chỉ số quan trọng là độ trễ giữa vị trí thay đổi hiện tại của nguồn và `last_applied_position` của thế hệ mới.

Một thế hệ có thể chuyển sang `VALIDATING` khi:

- Tất cả batch của snapshot đã hoàn tất.
- Không còn document hoặc batch ở trạng thái lỗi chưa được xử lý.
- Các sự kiện sau `W0` đã được phát lại đến watermark mục tiêu.
- Số lượng tài liệu, số lượng chunk và checksum phù hợp với quy tắc tính của pipeline.
- Không có lỗi về dimension, schema, metadata bắt buộc hoặc phân quyền.

### 5.1. Kiểm tra tính đầy đủ

Đếm vector trong backend chỉ là một tín hiệu. Số vector có thể khác số tài liệu vì mỗi tài liệu tạo nhiều chunk, một số tài liệu bị loại theo chính sách hoặc có tài liệu không tạo được nội dung có thể embedding. Nên so sánh ở nhiều cấp:

| Cấp kiểm tra | Ví dụ đối chiếu |
|---|---|
| Tài liệu nguồn | Tổng tài liệu thuộc snapshot và trạng thái xử lý |
| Pipeline | Tài liệu thành công, bị bỏ qua có lý do, đang retry hoặc thất bại |
| Chunk | Số chunk dự kiến và số chunk đã ghi theo từng tài liệu |
| Vector store | Số vector theo generation, tenant và schema |
| Thay đổi tăng dần | Số sự kiện đã nhận, áp dụng, retry và dead-letter |

Checksum có thể được tính từ ID tài liệu, phiên bản nguồn, nội dung chuẩn hóa hoặc danh sách ID chunk. Cách tính phải ổn định và được lưu cùng manifest. Nếu checksum chỉ dựa trên số lượng, hai tập dữ liệu khác nhau nhưng có cùng số phần tử vẫn có thể vượt qua kiểm tra.

### 5.2. Kiểm tra chất lượng truy xuất

Chỉ mục mới cần được đánh giá bằng tập truy vấn đại diện. Chạy cùng truy vấn trên chỉ mục cũ và mới, sau đó so sánh:

- Recall@K hoặc các chỉ số phù hợp với bộ dữ liệu đánh giá.
- Mức độ liên quan của kết quả đầu, thứ tự tài liệu và tỷ lệ truy vấn không có kết quả.
- Độ trễ p50, p95, p99, throughput và tỷ lệ lỗi.
- Hành vi của filter metadata, tenant isolation và quyền truy cập.
- Chất lượng khi kết hợp truy xuất, reranking hoặc các bước xử lý phía sau.

Nếu embedding model thay đổi, truy vấn dùng để kiểm tra thế hệ mới phải được embedding bằng model tương ứng với thế hệ đó. Không lấy vector query của model cũ rồi dùng trực tiếp với chỉ mục mới chỉ vì hai vector có cùng số chiều.

Tập đánh giá nên bao gồm truy vấn phổ biến, truy vấn khó, truy vấn đa ngôn ngữ nếu ứng dụng hỗ trợ, truy vấn theo filter và trường hợp không có kết quả phù hợp. Đánh giá cả tenant có nhiều dữ liệu lẫn tenant ít dữ liệu để phát hiện lỗi phân vùng hoặc mất cân bằng.

## 6. Chuyển truy vấn sang thế hệ mới

### 6.1. Định tuyến qua một con trỏ thế hệ đang hoạt động

Ứng dụng nên có một nguồn sự thật cho biết generation nào đang phục vụ. Con trỏ này có thể nằm trong một bảng điều khiển, cấu hình được quản lý hoặc một dịch vụ điều phối. Việc thay đổi con trỏ phải có tính nguyên tử để các instance không nhìn thấy trạng thái chuyển đổi dở dang.

Ví dụ định tuyến ở tầng ứng dụng:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class RoutedVectorSearchService {

    private final ActiveGenerationRepository activeGenerationRepository;
    private final Map<String, VectorStore> storesByGeneration;

    public RoutedVectorSearchService(
            ActiveGenerationRepository activeGenerationRepository,
            Map<String, VectorStore> storesByGeneration) {
        this.activeGenerationRepository = activeGenerationRepository;
        this.storesByGeneration = storesByGeneration;
    }

    public List<Document> search(String query, int topK) {
        String generationId = activeGenerationRepository.getActiveGeneration();
        VectorStore store = storesByGeneration.get(generationId);
        if (store == null) {
            throw new IllegalStateException(
                    "Không tìm thấy VectorStore cho generation đang hoạt động");
        }

        SearchRequest request = SearchRequest.builder()
                .query(query)
                .topK(topK)
                .build();
        return store.similaritySearch(request);
    }
}
```

`ActiveGenerationRepository` là abstraction của ứng dụng. `storesByGeneration` chứa các `VectorStore` đã được cấu hình cho từng thế hệ. Mỗi store phải trỏ đến đúng namespace lưu trữ và dùng đúng embedding model tương ứng. Cấu hình bean cụ thể phụ thuộc backend và phiên bản Spring AI đang dùng.

Trong hệ thống có nhiều bước truy xuất, hãy đọc generation một lần ở đầu request và giữ nguyên lựa chọn đó cho toàn bộ request. Nếu một luồng tìm kiếm gọi nhiều store hoặc nhiều lần similarity search, việc đọc con trỏ lại ở giữa request có thể khiến một phần kết quả đến từ thế hệ cũ và phần khác đến từ thế hệ mới.

### 6.2. Chuyển con trỏ nguyên tử

Nếu dùng cơ sở dữ liệu quan hệ, một bản ghi điều khiển có thể lưu `active_generation` và `version`. Cutover thực hiện bằng một câu lệnh cập nhật nguyên tử hoặc một giao dịch ngắn có kiểm tra phiên bản. Ví dụ ý tưởng:

```sql
UPDATE vector_index_control
SET active_generation = 'generation-18',
    version = version + 1,
    changed_at = CURRENT_TIMESTAMP
WHERE control_id = 'default'
  AND active_generation = 'generation-17'
  AND version = 42;
```

Ứng dụng chỉ coi cutover thành công khi đúng một bản ghi được cập nhật. Điều kiện phiên bản ngăn một tiến trình cũ vô tình ghi đè quyết định chuyển đổi mới hơn. Với nhiều instance, cần có cơ chế làm mới cache hoặc phát sự kiện cấu hình để các instance nhận con trỏ mới trong thời gian đã định.

Cache truy vấn và cache kết quả retrieval nên bao gồm `generationId` trong cache key. Nếu cache chỉ dùng câu truy vấn làm khóa, kết quả của thế hệ cũ có thể tiếp tục được trả sau cutover. Cần xác định rõ thời gian sống và cách vô hiệu hóa cache khi đổi generation.

### 6.3. Canary và chuyển đổi theo giai đoạn

Trước khi chuyển toàn bộ truy vấn, có thể dùng một tỷ lệ nhỏ request để thử thế hệ mới. Chọn nhóm canary ổn định theo user, tenant hoặc request key để cùng một người dùng không liên tục đổi giữa hai chỉ mục. Có thể chạy shadow query: gửi truy vấn đến thế hệ mới để đo chất lượng nhưng vẫn trả kết quả từ thế hệ đang hoạt động.

Trong giai đoạn canary, theo dõi riêng từng generation:

- Tỷ lệ lỗi và timeout.
- Latency p95/p99 và throughput.
- Tỷ lệ truy vấn rỗng hoặc kết quả bất thường.
- Recall hoặc đánh giá liên quan trên tập truy vấn kiểm soát.
- Tỷ lệ lỗi filter và các kiểm tra tenant isolation.
- Chi phí embedding query, lưu trữ và tài nguyên index.

Chỉ tăng tỷ lệ khi các ngưỡng đã định trước đều đạt. Nếu có lỗi phân quyền hoặc truy vấn trả dữ liệu sai tenant, dừng canary ngay và điều tra trước khi tiếp tục.

## 7. Đồng bộ ghi trong giai đoạn chuyển đổi

Chuyển luồng đọc chỉ là một nửa của cutover. Hệ thống phải bảo đảm các thay đổi nguồn tiếp tục được đưa vào thế hệ mới và có thể quay lại thế hệ cũ trong thời gian rollback.

Một cách triển khai thường dùng là duy trì outbox/CDC làm nguồn sự kiện chuẩn. Consumer phân phối mỗi sự kiện đến các generation còn cần đồng bộ. Trong lúc build, thế hệ mới nhận snapshot và sự kiện. Sau cutover, thế hệ mới trở thành đích ghi chính; thế hệ cũ có thể tiếp tục nhận sự kiện trong cửa sổ rollback.

Không nên triển khai dual-write trực tiếp trong request nghiệp vụ theo kiểu ghi vào store thứ nhất rồi store thứ hai mà không có cơ chế phục hồi. Nếu store thứ nhất thành công nhưng store thứ hai lỗi, hai thế hệ lệch nhau và request có thể trả lỗi dù một phần dữ liệu đã được ghi. Outbox hoặc một hàng đợi bền vững giúp retry và đối soát có kiểm soát.

Với mỗi generation, lưu vị trí sự kiện cuối đã áp dụng. Khi rollback, so sánh vị trí này với nguồn sự kiện hiện tại. Nếu thế hệ cũ không được đồng bộ liên tục, phải phát lại các sự kiện còn thiếu trước khi đưa nó trở lại phục vụ. Nếu không thể bắt kịp trong thời gian cho phép, rollback có thể khôi phục khả năng phục vụ nhưng trả dữ liệu cũ; quyết định này phải dựa trên yêu cầu freshness của hệ thống.

## 8. Thiết kế phương án rollback

Rollback có thể đơn giản về mặt định tuyến nhưng chỉ an toàn khi chỉ mục cũ vẫn còn dùng được và có đủ dữ liệu mới nhất cần thiết.

### 8.1. Điều kiện trước khi rollback

Trước khi chuyển con trỏ về generation cũ, xác minh:

1. Collection hoặc bảng cũ vẫn tồn tại và chưa bị thay đổi schema theo cách không tương thích.
2. `VectorStore` cũ và embedding model tương ứng vẫn có thể khởi tạo và truy vấn.
3. Các thay đổi nguồn sau cutover đã được áp dụng vào thế hệ cũ, hoặc đã có kế hoạch replay cụ thể.
4. Cache được phân tách theo generation và có thể làm mới.
5. Các instance ứng dụng có thể nhận con trỏ rollback và không giữ route cũ quá thời hạn cho phép.

### 8.2. Thực hiện rollback

Khi có lỗi vượt ngưỡng, dừng tăng tỷ lệ canary hoặc dừng truy vấn đến thế hệ mới. Nếu dữ liệu cũ đã bắt kịp, cập nhật con trỏ active về generation cũ bằng cùng cơ chế nguyên tử dùng cho cutover. Sau đó xác nhận các instance đã nhận route mới, kiểm tra latency, tỷ lệ lỗi và chất lượng truy xuất.

Giữ nguyên thế hệ mới ở trạng thái có thể điều tra. Ghi lại thời điểm rollback, generation nguồn và đích, vị trí sự kiện đã đồng bộ, mã lỗi, phạm vi người dùng bị ảnh hưởng và quyết định xử lý tiếp theo. Không xóa chỉ mục mới ngay sau rollback vì nó có thể chứa bằng chứng cần thiết để phân tích.

### 8.3. Cửa sổ rollback và thời điểm nghỉ hưu

Đặt thời gian giữ thế hệ cũ dựa trên mức độ quan trọng của hệ thống, thời gian phát hiện lỗi và thời gian cần để khôi phục. Trong cửa sổ này, tiếp tục đồng bộ thế hệ cũ hoặc giữ đủ sự kiện để replay. Khi hết cửa sổ và thế hệ mới vận hành ổn định, có thể chuyển thế hệ cũ sang `RETIRED`, dừng consumer dành riêng cho nó và lên lịch xóa theo chính sách lưu trữ.

Việc xóa generation cũ là thao tác vòng đời dữ liệu riêng, cần kiểm tra tham chiếu, retention, backup và yêu cầu kiểm toán. Không xóa chỉ mục cũ chỉ vì con trỏ active đã chuyển sang thế hệ mới.

## 9. Những lỗi thường gặp và cách phòng tránh

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Không chốt snapshot watermark | Bỏ sót thay đổi xảy ra trong lúc build | Dùng snapshot nhất quán kết hợp CDC/outbox từ `W0` |
| Ghi checkpoint trước khi ghi vector hoàn tất | Worker bỏ qua batch chưa được lưu | Chỉ checkpoint sau xác nhận ghi thành công |
| Retry tạo vector trùng | Kết quả tìm kiếm có bản sao | ID ổn định và adapter ghi idempotent theo backend |
| Sự kiện cũ đến sau sự kiện mới | Nội dung cũ ghi đè dữ liệu mới | Kiểm tra aggregate version và fencing |
| Không xử lý tombstone | Tài liệu đã xóa xuất hiện lại | Phát lại sự kiện DELETE có phiên bản |
| Dùng nhầm embedding model khi truy vấn | Khoảng cách vector không còn ý nghĩa | Gắn model và store theo generation |
| Chuyển route trước khi catch-up | Truy vấn thiếu tài liệu mới cập nhật | Đặt ngưỡng freshness và watermark bắt buộc |
| Cache không chứa generation | Trả kết quả từ chỉ mục cũ sau cutover | Đưa generation vào cache key và làm mới cache |
| Xóa chỉ mục cũ quá sớm | Không thể rollback nhanh | Giữ cửa sổ rollback và kiểm tra retention |
| Kiểm tra số lượng đơn thuần | Bỏ qua dữ liệu sai hoặc thiếu nhưng đủ count | Đối chiếu checksum, chunk, metadata và truy vấn mẫu |

## 10. Kiểm thử và vận hành migration

Migration nên được kiểm thử như một quy trình có thể bị gián đoạn ở mọi điểm. Các tình huống cần diễn tập gồm:

- Worker dừng trước khi ghi batch, sau khi ghi batch nhưng trước checkpoint, và sau checkpoint.
- Outbox hoặc CDC bị chậm, phát lại sự kiện trùng hoặc phát sự kiện không theo thứ tự.
- Tài liệu được cập nhật nhiều lần hoặc bị xóa trong khi snapshot vẫn đang chạy.
- Vector store mới hết dung lượng, mất kết nối hoặc từ chối batch vì dimension/schema không khớp.
- Một số tenant có metadata thiếu hoặc sai định dạng.
- Canary có latency tăng, tỷ lệ lỗi cao hoặc chất lượng truy xuất giảm.
- Rollback khi thế hệ cũ đã đồng bộ đầy đủ và khi thế hệ cũ đang bị trễ.
- Ứng dụng có nhiều instance giữ cache con trỏ active khác nhau.

Dashboard migration nên hiển thị generation, trạng thái, số tài liệu và chunk đã xử lý, batch lỗi, vị trí snapshot, vị trí sự kiện đã áp dụng, event lag, thời gian build, tỷ lệ truy vấn canary, latency và lỗi theo backend. Log cần có `generationId`, `documentId` hoặc mã tương quan để truy vết; tránh ghi nội dung tài liệu, embedding hoặc metadata nhạy cảm.

Một checklist trước cutover:

- [ ] Manifest thế hệ mới đầy đủ và cấu hình đã được cố định.
- [ ] Snapshot và watermark được ghi nhận, không có khoảng trống sự kiện.
- [ ] Snapshot hoàn tất; batch lỗi đã được xử lý hoặc có quyết định loại trừ rõ ràng.
- [ ] Event lag nằm trong ngưỡng cho phép và tombstone được áp dụng.
- [ ] Kiểm tra dimension, schema, metadata và tenant isolation đạt yêu cầu.
- [ ] Chỉ số đầy đủ và checksum đạt ngưỡng.
- [ ] Bộ truy vấn đánh giá đạt ngưỡng chất lượng và hiệu năng.
- [ ] Canary đạt tiêu chí, cảnh báo và dashboard đang hoạt động.
- [ ] Thế hệ cũ còn khả năng truy vấn và có kế hoạch đồng bộ để rollback.
- [ ] Người vận hành biết cách đổi con trỏ active và xác minh mọi instance.

## 11. Quy trình tham khảo từ đầu đến cuối

Một migration có kiểm soát có thể triển khai theo trình tự sau:

1. Xác định lý do thay đổi, cấu hình embedding/chunking/schema mới và tiêu chí thành công.
2. Tạo generation mới với namespace lưu trữ độc lập và manifest trạng thái `BUILDING`.
3. Chốt snapshot `W0`, bắt đầu lưu giữ hoặc tiêu thụ sự kiện sau `W0`.
4. Nạp snapshot theo batch, tạo embedding, ghi vector idempotent và lưu checkpoint.
5. Phát lại cập nhật/xóa theo phiên bản cho đến khi thế hệ mới bắt kịp nguồn.
6. Kiểm tra độ đầy đủ, metadata, phân quyền, chất lượng truy xuất và hiệu năng.
7. Chuyển generation sang `READY`, chạy shadow query hoặc canary theo tỷ lệ nhỏ.
8. Chuyển con trỏ active nguyên tử sau khi đạt ngưỡng; theo dõi riêng thế hệ mới.
9. Giữ thế hệ cũ đồng bộ trong cửa sổ rollback; nếu có sự cố, đổi con trỏ về thế hệ cũ và xác nhận dữ liệu đã bắt kịp.
10. Khi hết thời gian rollback và hệ thống ổn định, nghỉ hưu thế hệ cũ rồi xóa theo chính sách vòng đời dữ liệu.

Với Spring AI, `VectorStore` giúp ứng dụng dùng một giao diện chung cho các thao tác vector, còn việc triển khai nhiều thế hệ cần thêm manifest, snapshot/change capture, checkpoint, adapter ghi idempotent và bộ định tuyến theo generation. Khi các thành phần này được quản lý cùng nhau, việc thay đổi embedding model hoặc cấu trúc chỉ mục có thể diễn ra trong khi hệ thống vẫn phục vụ truy vấn, đồng thời giữ được đường quay lại có thể kiểm chứng.

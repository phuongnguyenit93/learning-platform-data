# Thiết kế luồng nhập liệu độc lập với đường xử lý truy vấn

Trong hệ thống tìm kiếm ngữ nghĩa, **ingestion pipeline** và **query pipeline** có mục tiêu, nhịp xử lý và yêu cầu tài nguyên khác nhau. Ingestion tiếp nhận tài liệu, trích xuất nội dung, chuẩn hóa, chia chunk, tạo embedding và cập nhật vector store. Query pipeline tiếp nhận câu hỏi, tạo embedding cho truy vấn, tìm các chunk liên quan và trả kết quả trong thời gian ngắn.

Với module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, nên thiết kế hai luồng thành các thành phần độc lập, kết nối với nhau qua hợp đồng dữ liệu và vector store. Cách tổ chức này giúp ingestion xử lý công việc nặng và có thể chạy lại khi lỗi; query pipeline giữ được độ trễ ổn định và không phải chờ trích xuất tài liệu hoặc tạo lại embedding cho dữ liệu nguồn.

## 1. Hai luồng giải quyết hai bài toán khác nhau

Ingestion thường được kích hoạt khi tài liệu mới xuất hiện, nội dung thay đổi, quyền truy cập được cập nhật hoặc cần tái lập chỉ mục. Một tài liệu có thể cần nhiều bước CPU, I/O, gọi embedding provider và ghi database. Công việc có thể kéo dài từ vài giây đến vài phút và có thể xử lý bất đồng bộ.

Query pipeline được kích hoạt khi người dùng tìm kiếm. Nó thường cần xác thực người dùng, áp dụng filter, tạo embedding cho câu hỏi, truy vấn vector store và kiểm tra quyền của nguồn. Đường xử lý này nhạy cảm với latency và cần phục vụ ổn định ngay cả khi ingestion đang chạy một đợt tải lớn.

| Khía cạnh | Ingestion pipeline | Query pipeline |
|---|---|---|
| Trigger | Tài liệu mới, cập nhật, xóa, đổi quyền, reindex. | Người dùng gửi câu hỏi hoặc truy vấn. |
| Công việc chính | Trích xuất, chuẩn hóa, chunking, embedding, upsert/delete index. | Embed query, similarity search, filter, kiểm tra nguồn và trả kết quả. |
| Tần suất | Theo sự kiện, batch hoặc lịch chạy. | Theo lưu lượng tương tác của người dùng. |
| Đặc tính tải | Có thể tăng đột biến khi import/rebuild nhiều tài liệu. | Thường cần latency thấp và ổn định. |
| Tài nguyên | CPU, bộ nhớ, I/O tệp, embedding throughput và ghi database. | CPU/GPU embedding query, kết nối database và độ trễ tìm kiếm. |
| Xử lý lỗi | Retry, checkpoint, dead-letter, resume và reconciliation. | Timeout, fallback, giới hạn thời gian và phản hồi lỗi phù hợp. |
| Kết quả | Search projection gồm chunk, embedding và metadata. | Danh sách chunk/tài liệu liên quan cùng thông tin nguồn. |
| Nhịp triển khai | Có thể chạy worker riêng và scale theo queue. | Có thể chạy API/service riêng và scale theo request. |

Tách hai luồng không có nghĩa chúng không chia sẻ dữ liệu. Chúng dùng chung hợp đồng metadata, model embedding tương thích và vector store. Sự độc lập nằm ở trách nhiệm, vòng đời xử lý, khả năng scale và cách chịu lỗi.

## 2. Kiến trúc tổng thể

Một kiến trúc tham khảo gồm hệ thống sở hữu tài liệu, hàng đợi sự kiện, các ingestion worker và query service. Vector store là nơi hai luồng gặp nhau: ingestion ghi search projection, query đọc projection đó.

```mermaid
flowchart LR
    subgraph SOURCE["Nguồn nghiệp vụ"]
        A["API quản lý tài liệu"] --> B["CSDL nguồn chuẩn"]
        B --> C["Transactional outbox"]
    end

    subgraph INGEST["Ingestion pipeline"]
        C --> D["Event dispatcher / queue"]
        D --> E["Ingestion workers"]
        E --> F["Fetch + extract + normalize"]
        F --> G["Chunk + metadata"]
        G --> H["EmbeddingModel"]
        H --> I["VectorStore.add / delete"]
    end

    subgraph QUERY["Query pipeline"]
        Q["User query"] --> R["Query API + authorization"]
        R --> S["EmbeddingModel query"]
        S --> T["VectorStore similaritySearch"]
        T --> U["Validate source + access"]
        U --> V["Relevant chunks / response"]
    end

    I --> VS[("Vector store / PGvector")]
    VS --> T
```

Trong sơ đồ, worker và query service có thể là hai deployment độc lập. Chúng có thể dùng chung một `EmbeddingModel` implementation hoặc cùng một model/version được triển khai ở hai process. Nếu embedding chạy qua API từ xa, hai luồng có thể dùng chung provider nhưng vẫn cần quota và concurrency budget riêng. Nếu embedding chạy cục bộ, mỗi deployment cần tính tài nguyên model và runtime tương ứng.

## 3. Trách nhiệm của ingestion pipeline

Ingestion worker chịu trách nhiệm biến dữ liệu nguồn thành search projection có thể truy xuất. Một luồng xử lý điển hình gồm:

1. Nhận event chứa `sourceId`, revision và loại thay đổi.
2. Đọc snapshot nguồn chuẩn hoặc artifact tài liệu theo revision cần xử lý.
3. Kiểm tra trạng thái, phạm vi tenant và chính sách cho phép lập chỉ mục.
4. Trích xuất nội dung từ PDF, HTML, Office, Markdown hoặc định dạng được hỗ trợ.
5. Chuẩn hóa văn bản, loại bỏ nội dung lặp và sửa lỗi trích xuất có thể xác định.
6. Chia nội dung thành chunk theo cấu trúc và token budget.
7. Tạo `Document` với ID ổn định và metadata nguồn.
8. Gọi `VectorStore.add` để tạo embedding và ghi các chunk, hoặc dùng luồng embedding riêng nếu cần kiểm soát sâu hơn.
9. Xác nhận revision đã được lập chỉ mục, ghi trạng thái job và phát metric.

Ingestion không cần phục vụ request tìm kiếm của người dùng. Worker có thể xử lý chậm hơn, retry và tiếp tục từ checkpoint. Tuy nhiên, nó phải bảo đảm không ghi đè revision mới bằng event cũ và không để chunk cũ tồn tại vô thời hạn.

### 3.1. Mô hình trạng thái ingestion

Nên theo dõi trạng thái lập chỉ mục riêng với trạng thái nghiệp vụ của tài liệu. Ví dụ:

| Trạng thái indexing | Ý nghĩa |
|---|---|
| `PENDING` | Đã nhận yêu cầu lập chỉ mục, đang chờ worker. |
| `PROCESSING` | Worker đang trích xuất, chia chunk hoặc tạo embedding. |
| `INDEXED` | Revision tương ứng đã được ghi thành công vào vector store. |
| `FAILED_RETRYABLE` | Lỗi tạm thời, có thể retry. |
| `FAILED_FINAL` | Lỗi dữ liệu hoặc cấu hình cần can thiệp. |
| `DELETE_PENDING` | Nguồn đã bị xóa/thu hồi và projection đang được dọn. |
| `DELETED` | Các chunk thuộc projection mục tiêu đã được xóa hoặc vô hiệu hóa. |

Trạng thái indexing không thay thế `PUBLISHED`, `ARCHIVED` hoặc trạng thái nghiệp vụ khác. Một tài liệu có thể đang `PUBLISHED` nhưng indexing vẫn `PROCESSING`; query pipeline cần biết cách xử lý khoảng thời gian này theo yêu cầu sản phẩm.

## 4. Trách nhiệm của query pipeline

Query service cần làm đủ ít bước để phản hồi nhanh và kiểm soát quyền:

1. Xác thực người dùng và lấy tenant/role từ danh tính đáng tin cậy.
2. Chuẩn hóa câu hỏi theo quy tắc tương thích với ingestion.
3. Tạo embedding truy vấn bằng model và phiên bản tương thích với vector đã lưu.
4. Tạo `SearchRequest` với Top K và filter được server xác định.
5. Gọi `VectorStore.similaritySearch` để lấy chunk ứng viên.
6. Đọc lại nguồn chuẩn hoặc xác minh trạng thái/quyền hiện tại trước khi sử dụng kết quả.
7. Giữ score, thứ tự và metadata cần thiết; sau đó trả chunk, nhóm theo tài liệu hoặc đưa vào bước reranking/RAG.

Query pipeline không nên trích xuất lại file nguồn, chạy chunker hoặc embed toàn bộ tài liệu trong lúc người dùng đang chờ. Những bước này thuộc ingestion và phải hoàn thành trước khi nội dung sẵn sàng cho tìm kiếm.

## 5. Kết nối hai luồng qua event và search projection

Không nên để API cập nhật tài liệu phải chờ toàn bộ quá trình embedding hoàn tất. API nghiệp vụ có thể commit thay đổi và ghi event outbox trong cùng transaction. Dispatcher chuyển event sang queue; worker nhận event và xử lý bất đồng bộ.

Event nên mang định danh và thông tin cần để xác định phiên bản, ví dụ:

```json
{
  "eventId": "evt-01J...",
  "eventType": "DocumentUpdated",
  "sourceId": "guide-42",
  "sourceRevision": 8,
  "tenantId": "tenant-a",
  "occurredAt": "2026-11-28T10:00:00Z"
}
```

Không nhất thiết đưa toàn bộ nội dung tài liệu vào message. Thường nên gửi `sourceId` và revision rồi để worker đọc nguồn chuẩn hoặc artifact đã lưu. Cách này giữ message nhỏ và tránh tạo thêm một bản nội dung không rõ vòng đời. Nếu nguồn có thể thay đổi trước khi worker đọc, worker phải đọc đúng revision được yêu cầu hoặc kiểm tra revision hiện tại và bỏ qua event đã lỗi thời.

Transactional outbox giúp thay đổi nguồn và event được commit cùng transaction. Queue thường giao event ít nhất một lần, do đó worker cần idempotent. Event đến trễ hoặc retry không được phép làm projection quay về revision cũ.

## 6. Thiết kế metadata chung cho ingestion và query

Hai luồng cần thống nhất schema metadata. Ingestion tạo metadata; query sử dụng các field đó để lọc, truy vết và kiểm tra tính mới.

Một schema tham khảo:

| Field | Ingestion ghi | Query sử dụng |
|---|---|---|
| `sourceId` | Định danh tài liệu nguồn. | Đọc lại bản ghi chuẩn và nhóm chunk theo tài liệu. |
| `sourceRevision` | Revision nguồn tại lúc lập chỉ mục. | Phát hiện kết quả thuộc revision cũ. |
| `tenantId` | Tenant được xác định từ nguồn chuẩn. | Filter theo tenant từ danh tính đã xác thực. |
| `visibility` / `accessScope` | Phạm vi truy cập được phép lập chỉ mục. | Giảm phạm vi ứng viên và kiểm tra quyền. |
| `chunkId` | ID ổn định cho từng chunk. | Deduplicate, trace và quản lý xóa. |
| `chunkIndex` | Vị trí chunk trong revision. | Sắp xếp lại hoặc hiển thị vị trí nguồn. |
| `headingPath` / `page` | Cấu trúc và vị trí trong tài liệu. | Hiển thị nguồn và chọn context. |
| `embeddingModelVersion` | Model/version dùng để tạo vector. | Bảo đảm query vector dùng model tương thích. |
| `chunkerVersion` | Quy tắc chunking. | Phân biệt các projection được tạo bằng chiến lược khác nhau. |

Metadata filter không thay thế authorization. Query service phải lấy tenant và quyền từ server-side identity, không tin giá trị client gửi trong filter. Trước khi trả nội dung hoặc đưa chunk vào LLM, cần xác minh nguồn chuẩn theo trạng thái hiện tại.

## 7. Ví dụ Spring AI: ingestion worker ghi vector

Ví dụ dưới đây mô tả một service được gọi bởi queue consumer hoặc worker scheduler. `DocumentChunker` và `SourceDocumentRepository` là abstraction nghiệp vụ của ứng dụng.

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class DocumentIndexingWorker {

    private final SourceDocumentRepository sourceRepository;
    private final DocumentChunker chunker;
    private final VectorStore vectorStore;
    private final IndexingStateRepository stateRepository;

    public DocumentIndexingWorker(
            SourceDocumentRepository sourceRepository,
            DocumentChunker chunker,
            VectorStore vectorStore,
            IndexingStateRepository stateRepository) {
        this.sourceRepository = sourceRepository;
        this.chunker = chunker;
        this.vectorStore = vectorStore;
        this.stateRepository = stateRepository;
    }

    public void index(String sourceId, long requestedRevision) {
        SourceDocument source = sourceRepository
            .findRevision(sourceId, requestedRevision)
            .orElseThrow();

        if (!source.isSearchable()) {
            stateRepository.markDeletePending(sourceId, requestedRevision);
            return;
        }

        List<String> chunkTexts = chunker.split(source.text());
        List<Document> chunks = java.util.stream.IntStream
            .range(0, chunkTexts.size())
            .mapToObj(index -> new Document(
                sourceId + ":v" + requestedRevision + ":" + index,
                chunkTexts.get(index),
                Map.of(
                    "sourceId", sourceId,
                    "sourceRevision", requestedRevision,
                    "tenantId", source.tenantId(),
                    "chunkIndex", index,
                    "chunkerVersion", "semantic-v1"
                )
            ))
            .toList();

        vectorStore.add(chunks);
        stateRepository.markIndexed(sourceId, requestedRevision, chunks.size());
    }
}
```

Đây là ví dụ khái quát. Trong production, cần xử lý trường hợp tài liệu không còn tồn tại, revision đã cũ, chunk list rỗng, xóa projection cũ và retry khi `vectorStore.add` lỗi. Nếu thay thế theo revision, nên ghi revision mới thành công rồi chuyển active revision hoặc dọn revision cũ theo quy trình có thể phục hồi. Không xem thao tác thêm nhiều document là một transaction nguyên tử nếu backend chưa bảo đảm điều đó.

## 8. Ví dụ Spring AI: query service chỉ truy xuất

Query service sử dụng cùng abstraction `VectorStore`, nhưng thực hiện luồng ngắn phục vụ request:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class DocumentQueryService {

    private final VectorStore vectorStore;
    private final QueryFilterFactory filterFactory;
    private final DocumentAccessPolicy accessPolicy;

    public DocumentQueryService(
            VectorStore vectorStore,
            QueryFilterFactory filterFactory,
            DocumentAccessPolicy accessPolicy) {
        this.vectorStore = vectorStore;
        this.filterFactory = filterFactory;
        this.accessPolicy = accessPolicy;
    }

    public List<Document> search(String query, UserContext user) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(8)
            .filterExpression(filterFactory.forUser(user))
            .build();

        return vectorStore.similaritySearch(request).stream()
            .filter(document -> accessPolicy.canRead(user, document))
            .toList();
    }
}
```

`UserContext`, `QueryFilterFactory` và `DocumentAccessPolicy` là thành phần minh họa. `QueryFilterFactory` tạo filter từ tenant và access scope đã xác thực, đồng thời serialize/escape giá trị theo cú pháp mà vector store hỗ trợ. `DocumentAccessPolicy` kiểm tra quyền hiện tại trên nguồn chuẩn sau khi truy xuất. Nếu có nhiều tenant, không được truy vấn không giới hạn rồi chỉ dựa vào bước lọc trong bộ nhớ.

Hai service có thể dùng cùng `VectorStore` abstraction nhưng chạy ở process hoặc deployment khác nhau. Việc dùng chung interface không bắt buộc dùng chung thread pool, queue, autoscaling rule hoặc ngân sách tài nguyên.

## 9. Độc lập triển khai và mở rộng tài nguyên

Ingestion và query có profile tải khác nhau, vì vậy nên có khả năng scale riêng.

### 9.1. Scale ingestion theo queue

Khi có đợt import lớn, queue depth và thời gian chờ indexing tăng. Có thể tăng số ingestion worker hoặc concurrency trong giới hạn embedding provider, CPU/GPU và database. Khi queue giảm, scale worker xuống để tiết kiệm tài nguyên.

Các giới hạn cần theo dõi:

- Số tài liệu và chunk đang chờ.
- Số batch embedding đang chạy.
- Rate limit và quota của provider.
- CPU, RAM/native memory và dung lượng cache nếu chạy model cục bộ.
- Connection pool và write throughput của PostgreSQL/PGvector.
- Thời gian xử lý trung bình của một tài liệu và một chunk.

### 9.2. Scale query theo request và latency

Query service thường scale theo request rate, latency p95, số truy vấn đồng thời và giới hạn connection pool. Nó cần được bảo vệ khỏi đợt ingestion ghi dữ liệu lớn gây cạnh tranh tài nguyên database.

Có thể áp dụng:

- Pool kết nối hoặc workload budget riêng nếu hạ tầng hỗ trợ.
- Giới hạn Top K, timeout và concurrency truy vấn.
- Cache có thời hạn cho truy vấn phổ biến nếu dữ liệu và quyền cho phép.
- Tách read replica hoặc hạ tầng tìm kiếm riêng khi backend và yêu cầu nhất quán hỗ trợ.
- Ưu tiên request tương tác khi có tranh chấp tài nguyên, dựa trên SLO đã xác định.

Không tăng ingestion concurrency chỉ dựa vào số worker. Nếu provider hoặc database đã bão hòa, tăng worker có thể làm queue lag, retry và latency query cùng tăng.

## 10. Nhất quán dữ liệu và trạng thái sẵn sàng tìm kiếm

Vì ingestion chạy bất đồng bộ, query pipeline có thể thấy dữ liệu cũ trong một khoảng thời gian. Hãy xác định rõ sản phẩm cần mức freshness nào.

| Tình huống | Cách xử lý gợi ý |
|---|---|
| Tài liệu vừa được tạo | Trả trạng thái indexing; chỉ thông báo searchable khi projection đã sẵn sàng. |
| Tài liệu vừa cập nhật | So sánh `sourceRevision` với revision hiện tại; bỏ qua hoặc xác minh kết quả cũ. |
| Tài liệu bị xóa | Phát tombstone/delete event; kiểm tra nguồn chuẩn để chặn kết quả ngay cả khi index chưa xóa xong. |
| Quyền vừa bị thu hồi | Kiểm tra authorization tại query time; không dựa vào metadata cũ. |
| Worker đang retry | Giữ trạng thái indexing và theo dõi thời gian trễ; không đánh dấu `INDEXED` trước khi xác nhận ghi thành công. |
| Reindex model mới | Dùng projection version riêng và chỉ chuyển query sang phiên bản đã kiểm tra. |

Có thể lưu trạng thái theo `sourceId`, `sourceRevision`, `embeddingModelVersion` và `chunkerVersion`. Query service có thể dùng trạng thái này để quyết định có bỏ kết quả cũ, trả thông báo dữ liệu đang cập nhật hay tiếp tục dùng revision active.

## 11. Thay model và tái lập chỉ mục mà không làm gián đoạn query

Khi đổi embedding model, số chiều hoặc cách chunking, không nên cập nhật từng vector tại chỗ nếu điều đó khiến index chứa vector từ hai không gian không tương thích. Hãy xây dựng projection mới song song.

Quy trình blue-green tham khảo:

1. Giữ query service đọc projection hiện tại (blue).
2. Tạo projection mới (green) với model, dimension, metric và chunker version được định danh rõ.
3. Chạy ingestion rebuild từ snapshot nguồn chuẩn vào green.
4. Tiếp tục phát event thay đổi mới vào cả green hoặc replay các event phát sinh trong thời gian rebuild.
5. Đối soát số nguồn, số chunk, revision, lỗi và quyền truy cập.
6. Chạy benchmark retrieval và kiểm tra latency trên green.
7. Chuyển query service sang green bằng cấu hình/alias hoặc cơ chế routing phù hợp.
8. Theo dõi sau chuyển đổi, giữ blue trong thời gian rollback rồi mới dọn.

Trong suốt quá trình, cần bảo đảm dữ liệu mới sau snapshot không bị mất. Có thể dùng outbox offset, CDC position hoặc event sequence để replay các thay đổi phát sinh trong lúc rebuild.

## 12. Bảo mật giữa hai luồng

Ingestion có quyền đọc nguồn tài liệu và ghi search projection; query service có quyền tìm kiếm và đọc những nguồn người dùng được phép. Hai quyền này nên được cấp riêng theo nguyên tắc tối thiểu.

- Ingestion worker chỉ đọc các nguồn và trường được phép lập chỉ mục.
- Query service không được quyền thay đổi nội dung nguồn hoặc ghi tùy ý vào index nếu không có nhu cầu.
- Metadata tenant, visibility và access scope phải do server lấy từ nguồn tin cậy.
- Query filter phải được xây dựng từ danh tính đã xác thực, không nhận nguyên biểu thức tùy ý từ client.
- Trước khi gửi chunk vào LLM hoặc trả nội dung cho người dùng, xác minh quyền hiện tại trên nguồn chuẩn.
- Xóa hoặc thu hồi quyền phải phát sự kiện để dọn search projection và các bản sao liên quan.
- Log không nên ghi toàn bộ nội dung tài liệu hoặc chunk nhạy cảm nếu không cần thiết.

Tách deployment cũng giúp đặt network policy, secret và service account riêng. Ingestion có thể cần quyền truy cập kho file và queue; query service có thể chỉ cần queue/status read (nếu cần) và quyền truy vấn vector store.

## 13. Quan sát hai luồng bằng SLI/SLO riêng

Nếu chỉ theo dõi trạng thái ứng dụng chung, rất khó xác định sự cố nằm ở indexing hay retrieval. Hãy đặt chỉ số riêng cho từng luồng và theo dõi điểm giao nhau.

| Nhóm | Chỉ số | Câu hỏi vận hành |
|---|---|---|
| Ingestion | Queue depth và queue lag | Tài liệu chờ indexing bao lâu? |
| Ingestion | Success/failure/retry rate | Worker có xử lý ổn định không? |
| Ingestion | Documents/chunks per second | Throughput nạp dữ liệu đạt mục tiêu không? |
| Ingestion | Embedding latency và provider quota | Provider/model có trở thành nút thắt không? |
| Ingestion | Index write latency | PGvector có ghi kịp tốc độ ingestion không? |
| Query | Request rate và error rate | Query service có phục vụ được lưu lượng không? |
| Query | Latency p50/p95/p99 | Thời gian phản hồi có nằm trong SLO không? |
| Query | Retrieval result count và empty-result rate | Truy vấn có thường xuyên không tìm thấy dữ liệu không? |
| Query | Search latency và query embedding latency | Chậm ở embedding hay ở vector search? |
| Giao điểm | Index freshness và revision mismatch | Query đang nhìn thấy dữ liệu mới đến đâu? |
| Giao điểm | Authorization rejection sau retrieval | Có nhiều ứng viên đã hết quyền hoặc lỗi thời không? |

Nên gắn `traceId`, `eventId`, `sourceId` và revision vào log/tracing ở mức phù hợp để nối một thay đổi nguồn với trạng thái indexing. Với query, ghi nhận phiên bản index/model và số kết quả nhưng tránh log nội dung nhạy cảm.

## 14. Các lỗi kiến trúc thường gặp

- **Để query request tự trích xuất và index tài liệu:** thời gian phản hồi phụ thuộc vào file parsing và embedding. Chuyển công việc đó sang ingestion worker.
- **Dùng chung một luồng xử lý và thread pool không giới hạn:** import lớn có thể chiếm tài nguyên phục vụ tìm kiếm. Tách worker pool, concurrency và ngân sách tài nguyên.
- **API cập nhật phải chờ embedding xong:** người dùng phải đợi tác vụ nặng. Dùng outbox/queue và trạng thái indexing bất đồng bộ.
- **Không có trạng thái searchable:** query trả kết quả khó dự đoán trong lúc tài liệu chưa được index. Theo dõi revision và trạng thái projection.
- **Event cũ ghi đè index mới:** retry hoặc xử lý song song làm sai thứ tự. So sánh revision và làm worker idempotent.
- **Hai luồng dùng model không tương thích:** query vector không cùng không gian với vector đã lưu. Quản lý model/version và reindex khi thay đổi.
- **Query tin metadata filter là authorization:** quyền có thể đã thay đổi sau lần indexing. Kiểm tra quyền hiện tại trên nguồn chuẩn.
- **Reindex tại chỗ khi đổi dimension:** index có thể trộn vector không tương thích hoặc gây downtime. Dùng projection version mới và chuyển đổi có kiểm soát.
- **Không giới hạn ingestion:** queue và database bị quá tải, làm query latency tăng. Áp dụng backpressure và giới hạn worker.
- **Chỉ đo trạng thái worker mà không đo freshness:** worker có thể chạy nhưng projection vẫn cũ. Theo dõi source-to-index lag và revision mismatch.

## 15. Checklist thiết kế

- [ ] Xác định rõ trách nhiệm và ranh giới giữa ingestion pipeline và query pipeline.
- [ ] Xử lý ingestion bất đồng bộ qua outbox/queue hoặc cơ chế tương đương.
- [ ] Giữ query path ngắn, không parse tài liệu hoặc index trong request tìm kiếm.
- [ ] Định nghĩa trạng thái indexing riêng với trạng thái nghiệp vụ.
- [ ] Thống nhất metadata schema và version của embedding/chunker giữa hai luồng.
- [ ] Dùng ID chunk ổn định, revision và idempotency để chống event trùng hoặc cũ.
- [ ] Thiết kế cập nhật, xóa và thu hồi quyền cho projection.
- [ ] Kiểm tra quyền hiện tại sau retrieval trước khi trả hoặc gửi chunk vào LLM.
- [ ] Scale worker theo queue và query service theo request/latency với giới hạn riêng.
- [ ] Đo queue lag, indexing throughput, query p95 và index freshness.
- [ ] Có quy trình blue-green reindex và rollback khi đổi model hoặc chunking.
- [ ] Kiểm thử tình huống worker dừng, provider rate limit, queue tăng và database chậm trong khi query vẫn có tải.

Thiết kế hai luồng độc lập giúp hệ thống tiếp nhận và cập nhật tài liệu theo nhịp của ingestion, đồng thời phục vụ tìm kiếm theo SLO riêng. Hợp đồng metadata, revision và trạng thái index là phần kết nối quan trọng để query pipeline biết dữ liệu nào đã sẵn sàng và còn hợp lệ.

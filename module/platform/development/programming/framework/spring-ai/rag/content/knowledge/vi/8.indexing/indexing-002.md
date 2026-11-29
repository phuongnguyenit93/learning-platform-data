# Ghi theo batch và kiểm tra số tài liệu đã được lưu

Trong ứng dụng Retrieval-Augmented Generation (RAG) bằng Spring AI, sau khi tài liệu đã được đọc, chuẩn hóa, chia thành chunk và tạo metadata, pipeline cần ghi các chunk vào vector store để phục vụ truy xuất. Ghi từng chunk một thường tạo nhiều request, làm tăng độ trễ và chi phí giao tiếp. Ghi toàn bộ dữ liệu trong một request lại có thể vượt giới hạn payload, số vector, thời gian xử lý hoặc giới hạn của embedding provider.

Ghi theo batch giúp cân bằng thông lượng và tài nguyên. Tuy nhiên, một lời gọi ghi thành công chưa đủ chứng minh mọi document đã được lưu đúng. Ứng dụng cần biết số chunk dự kiến, số chunk được chấp nhận, số bản ghi thực sự có trong index, những batch nào thất bại và cách xử lý khi request timeout nhưng backend có thể đã ghi dữ liệu.

Spring AI cung cấp abstraction `VectorStore` để thêm danh sách `Document`. Cách chia batch, giới hạn embedding, cơ chế upsert, tính nhất quán và API đếm bản ghi phụ thuộc vào vector store cùng provider được chọn. Bài học này trình bày cách tổ chức ghi batch, kiểm soát lỗi và đối soát số document đã lưu trong một pipeline ingestion có thể vận hành và điều tra được.

## 1. Batch nằm ở đâu trong luồng lập chỉ mục?

Một tài liệu nguồn thường được chia thành nhiều chunk. Mỗi chunk trở thành một `Document` mang nội dung, ID và metadata. Vector store có thể tạo embedding cho các document rồi lưu vector, nội dung và metadata vào index.

```mermaid
flowchart TD
    A[Tài liệu nguồn] --> B[Reader và chuẩn hóa]
    B --> C[Chunking và metadata]
    C --> D[Kiểm tra hợp đồng chunk]
    D --> E[Chia danh sách thành batch]
    E --> F[VectorStore.add(batch)]
    F --> G[Embedding và ghi index]
    G --> H[Đối soát kết quả từng batch]
    H --> I[Kiểm tra số bản ghi đã lưu]
    I --> J[Đánh dấu ingestion hoàn tất]
```

Có ba đơn vị cần phân biệt:

- **Tài liệu nguồn:** file hoặc bản ghi nghiệp vụ mà người dùng tải lên hay hệ thống đồng bộ.
- **Chunk/Document:** đơn vị nội dung được embedding và lưu trong vector store. Một tài liệu nguồn có thể tạo ra nhiều chunk.
- **Batch:** nhóm nhiều chunk được gửi trong một lần ghi. Batch là đơn vị vận chuyển và xử lý, không nhất thiết là một đơn vị giao dịch nguyên tử.

Ví dụ, 120 file PDF có thể tạo ra 3.600 chunk. Nếu mỗi batch chứa 100 chunk, pipeline cần gửi 36 batch. Khi kiểm tra số bản ghi trong vector store, con số cần đối chiếu là 3.600 chunk (hoặc số chunk hợp lệ sau validation), không phải 120 file PDF.

## 2. Ghi danh sách Document bằng Spring AI

`VectorStore` cung cấp thao tác thêm một danh sách `Document`. Ở mức sử dụng cơ bản:

```java
List<Document> chunks = documentPipeline.createChunks(sourceDocuments);
vectorStore.add(chunks);
```

Lời gọi `add` nhận một danh sách document. Tùy implementation, Spring AI vector store có thể gọi embedding model và gửi dữ liệu đến backend theo cách riêng. Với tập dữ liệu lớn, ứng dụng nên chủ động chia danh sách thành batch có kích thước phù hợp, thay vì phụ thuộc vào việc một implementation tự xử lý mọi giới hạn.

Ví dụ chia danh sách ở tầng ứng dụng:

```java
static <T> List<List<T>> partition(List<T> items, int batchSize) {
    if (batchSize <= 0) {
        throw new IllegalArgumentException("batchSize phải lớn hơn 0");
    }

    List<List<T>> batches = new ArrayList<>();
    for (int start = 0; start < items.size(); start += batchSize) {
        int end = Math.min(start + batchSize, items.size());
        batches.add(List.copyOf(items.subList(start, end)));
    }
    return batches;
}

List<List<Document>> batches = partition(chunks, 100);
for (List<Document> batch : batches) {
    vectorStore.add(batch);
}
```

Đây là ví dụ chia batch trong bộ nhớ. Giá trị 100 chỉ để minh họa; batch size cần được xác định bằng giới hạn và kết quả đo của hệ thống. Với tập dữ liệu rất lớn, không nên giữ toàn bộ file, text và danh sách chunk trong bộ nhớ rồi mới chia. Có thể tạo chunk theo luồng hoặc theo từng tài liệu, đưa vào hàng đợi và ghi batch dần.

### 2.1. Batch ở tầng ứng dụng và batch của provider

Một pipeline có thể có nhiều lớp batch độc lập:

| Lớp | Dữ liệu được gom | Giới hạn cần quan tâm |
|---|---|---|
| Ingestion worker | Chunk chờ lập chỉ mục | Bộ nhớ, số tác vụ đồng thời và thời gian xử lý |
| Embedding model | Văn bản cần tạo vector | Số input, token mỗi input, token tổng và giới hạn request |
| Vector store adapter | Vector, text và metadata cần ghi | Số bản ghi, payload bytes, kích thước request và rate limit |
| Backend storage | Bản ghi được ghi vào index | Throughput, shard/partition, write capacity và consistency |

Batch 100 document ở tầng ứng dụng không có nghĩa embedding provider cũng nhận đúng 100 input trong một request. Adapter có thể chia tiếp theo giới hạn của model hoặc backend. Ngược lại, một batch ít document nhưng chứa nhiều đoạn text dài vẫn có thể vượt giới hạn token hoặc payload.

Không nên chỉ cấu hình theo số lượng document. Cần theo dõi cả tổng token, tổng byte và kích thước metadata. Với tài liệu có độ dài khác nhau, có thể dùng giới hạn kép: tối đa số document và tối đa ước lượng payload/token cho mỗi batch.

## 3. Chọn batch size phù hợp

Batch size ảnh hưởng trực tiếp đến thông lượng, độ trễ, bộ nhớ và khả năng phục hồi khi lỗi.

**Batch quá nhỏ** làm tăng số request, chi phí kết nối, overhead xác thực và thời gian hoàn tất ingestion. **Batch quá lớn** làm tăng bộ nhớ, kích thước payload, thời gian một request, nguy cơ timeout và lượng dữ liệu cần xử lý lại khi thất bại.

Nên chọn giá trị ban đầu từ giới hạn thấp nhất trong các hệ thống liên quan, sau đó đo tải thực tế. Ví dụ:

| Cấu hình thử | Số document mỗi batch | Mục đích |
|---|---:|---|
| A | 25 | Baseline nhỏ, dễ quan sát lỗi |
| B | 50 | Kiểm tra thông lượng khi tăng kích thước |
| C | 100 | Đánh giá hiệu quả với batch lớn hơn |

Các giá trị này chỉ là điểm thử nghiệm, không phải khuyến nghị cố định. Cần đọc giới hạn chính thức của embedding model và vector database đang dùng. Đo thời gian trung bình, p95/p99, tỷ lệ lỗi, token, payload, bộ nhớ và tốc độ ghi thành công.

### 3.1. Các yếu tố cần tính đến

- **Giới hạn embedding:** số văn bản trong một lần gọi, token tối đa trên mỗi văn bản và tổng token mỗi request.
- **Giới hạn vector store:** số vector tối đa mỗi lần upsert, payload tối đa và timeout của API.
- **Độ dài chunk:** 100 chunk ngắn khác đáng kể 100 chunk dài.
- **Metadata:** metadata lớn làm tăng kích thước request và chi phí lưu trữ.
- **Tính đồng thời:** nhiều worker ghi song song có thể vượt rate limit dù batch riêng lẻ hợp lệ.
- **Khả năng retry:** batch lớn thất bại khiến phạm vi cần xác minh hoặc gửi lại lớn hơn.
- **Độ trễ hiển thị:** một số backend cần thời gian để bản ghi mới xuất hiện trong truy vấn hoặc count API.

### 3.2. Điều chỉnh bằng phép đo

Tăng batch size từng bước trong môi trường kiểm thử có dữ liệu đại diện. Nếu throughput không tăng nhưng p95 hoặc lỗi tăng, kích thước lớn hơn không mang lại lợi ích. Nếu embedding provider giới hạn theo token, cần nhóm các chunk theo cả số lượng và token ước lượng thay vì chỉ dùng `List.subList` với số phần tử cố định.

Khi tài liệu có kích thước rất khác nhau, có thể tạo batch đến khi đạt một trong hai giới hạn: đủ số document hoặc vượt ngưỡng token/payload dự kiến. Phải kiểm tra riêng trường hợp một document đơn lẻ đã vượt giới hạn; batcher không thể làm cho input đó hợp lệ chỉ bằng cách đặt batch size bằng một.

## 4. Chuẩn bị dữ liệu trước khi ghi

Không đưa chunk vào batch nếu chưa kiểm tra hợp đồng dữ liệu. Tối thiểu, mỗi chunk cần:

- ID không rỗng và duy nhất trong phạm vi index.
- Nội dung không null và đáp ứng điều kiện lập chỉ mục.
- `document_id` và `document_version` để truy về tài liệu nguồn.
- Metadata vị trí như trang, section hoặc chunk index nếu cần citation.
- Metadata phân quyền như tenant và access group nếu kho tri thức có phân vùng truy cập.
- Kích thước phù hợp giới hạn embedding và storage.

Ví dụ validation trước khi chia batch:

```java
void validateIndexDocuments(List<Document> documents) {
    Set<String> ids = new HashSet<>();

    for (Document document : documents) {
        if (document.getId() == null || document.getId().isBlank()) {
            throw new IllegalArgumentException("Document thiếu ID");
        }
        if (!ids.add(document.getId())) {
            throw new IllegalArgumentException("Document ID bị trùng");
        }
        if (document.getText() == null || document.getText().isBlank()) {
            throw new IllegalArgumentException("Document không có nội dung");
        }
        if (!document.getMetadata().containsKey("document_id")) {
            throw new IllegalArgumentException("Thiếu document_id");
        }
    }
}
```

Đây là kiểm tra minh họa. Tùy loại nguồn, có thể yêu cầu thêm phiên bản, tenant, source URI và vị trí. Không ghi nội dung nhạy cảm vào exception hoặc log. Với dữ liệu phân quyền, nếu metadata cần thiết bị thiếu hoặc không hợp lệ thì dừng trước khi ghi; không để vector không có filter bảo vệ xuất hiện trong index.

## 5. Ghi batch có theo dõi tiến độ

Khi ingestion chạy trên hàng nghìn hoặc hàng triệu chunk, cần theo dõi trạng thái từng batch. Một bản ghi tiến độ có thể lưu:

| Trường | Ý nghĩa |
|---|---|
| `ingestion_id` | Nhận diện toàn bộ lần nạp |
| `batch_id` | Nhận diện batch trong lần nạp |
| `document_count` | Số chunk gửi trong batch |
| `first_document_id`, `last_document_id` | Phạm vi ID để điều tra, nếu có ý nghĩa |
| `status` | `PENDING`, `WRITING`, `SUCCEEDED`, `FAILED` hoặc `UNKNOWN` |
| `attempt` | Số lần thử |
| `started_at`, `completed_at` | Thời gian xử lý |
| `error_code` | Mã lỗi đã chuẩn hóa, không chứa bí mật |

Một cách điều phối đơn giản:

```java
for (int index = 0; index < batches.size(); index++) {
    List<Document> batch = batches.get(index);
    BatchRecord record = batchTracker.start(ingestionId, index, batch.size());

    try {
        vectorStore.add(batch);
        batchTracker.succeeded(record.batchId());
    }
    catch (RuntimeException exception) {
        batchTracker.failed(record.batchId(), classify(exception));
        throw exception;
    }
}
```

`batchTracker` và `classify` là thành phần do ứng dụng định nghĩa. Ví dụ thể hiện cách ghi nhận tiến độ, chưa bao gồm retry, backoff hoặc phân loại trường hợp timeout chưa rõ kết quả. Trong hệ thống thực tế, trạng thái batch cần được lưu bền vững để worker có thể tiếp tục sau khi tiến trình khởi động lại.

Không nên chỉ lưu một bộ đếm `processed++`. Một batch có thể thất bại sau khi một số bản ghi đã được ghi, hoặc request có thể timeout dù backend đã xử lý xong. Trạng thái `UNKNOWN` giúp biểu diễn trường hợp chưa thể kết luận thay vì đánh dấu thành công hoặc thất bại một cách võ đoán.

## 6. Xử lý lỗi, retry và tính idempotent

Ghi batch qua mạng có thể gặp lỗi xác thực, rate limit, timeout, lỗi embedding, lỗi schema metadata hoặc lỗi storage. Mỗi loại cần cách xử lý khác nhau.

| Loại lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Lỗi dữ liệu | Text rỗng, metadata sai kiểu, ID trùng | Đưa batch hoặc document vào trạng thái lỗi dữ liệu; sửa nguồn trước khi thử lại |
| Lỗi xác thực/quyền | API key hết hạn, thiếu quyền ghi | Dừng worker và sửa cấu hình/permission |
| Rate limit | HTTP 429 hoặc quota | Giảm concurrency, chờ theo hướng dẫn provider rồi retry có giới hạn |
| Lỗi tạm thời | Mạng gián đoạn, dịch vụ quá tải | Retry với exponential backoff và jitter |
| Timeout chưa rõ kết quả | Client không nhận phản hồi | Đối soát ID trong backend trước khi quyết định gửi lại |
| Lỗi cấu hình | Kích thước vector không khớp collection | Dừng batch và sửa cấu hình/index |
| Lỗi vĩnh viễn của một document | Nội dung vượt giới hạn hoặc không hỗ trợ | Cách ly document đó, không retry vô hạn |

### 6.1. Vì sao cần ID ổn định?

Một request có thể được backend ghi thành công nhưng phản hồi bị mất trên đường về. Worker thấy timeout và gửi lại batch. Nếu mỗi lần ghi tạo ID ngẫu nhiên mới, dữ liệu có thể bị nhân đôi. Nếu dùng ID ổn định và backend hỗ trợ upsert theo ID, lần ghi lại có thể cập nhật cùng bản ghi thay vì tạo bản sao.

ID chunk nên được tạo từ tài liệu, phiên bản và định danh đoạn, ví dụ:

```text
policy-hr-042:v7:section-4.2:chunk-0003
```

Đây chỉ là quy ước minh họa. Cần bảo đảm ID không tiết lộ thông tin nhạy cảm, không vượt giới hạn backend và ổn định qua retry của cùng một nội dung. Nếu thay đổi thuật toán chunking, phiên bản pipeline hoặc content hash có thể cần được đưa vào ID hoặc version metadata.

### 6.2. Retry có giới hạn

Retry nên áp dụng cho lỗi có khả năng tạm thời, có số lần tối đa, thời gian chờ tăng dần và jitter để nhiều worker không cùng gửi lại một lúc. Không retry vô hạn lỗi dữ liệu hoặc lỗi xác thực. Khi gặp rate limit, tuân theo `Retry-After` nếu provider trả về và giảm tốc độ gửi.

Không nên bao một vòng retry lớn quanh toàn bộ ingestion nếu không có checkpoint. Nếu batch thứ 35 thất bại sau khi 34 batch đã thành công, pipeline nên tiếp tục từ batch cần xử lý sau khi đối soát, không phải tạo lại toàn bộ 34 batch trước đó.

### 6.3. Batch không mặc nhiên là giao dịch nguyên tử

Một lời gọi `vectorStore.add(batch)` không bảo đảm mọi backend ghi toàn bộ batch hoặc không ghi gì. Có implementation có thể trả lỗi ở cấp request, có backend hỗ trợ kết quả từng item, có backend chỉ xác nhận thao tác đã được chấp nhận. Hãy kiểm tra semantics của adapter cụ thể.

Nếu backend không cung cấp kết quả từng item, cần đối soát theo ID hoặc metadata sau lỗi để xác định bản ghi nào đã tồn tại. Không kết luận toàn batch chưa được lưu chỉ vì client nhận exception.

## 7. Kiểm tra số document đã được lưu

Đây là bước xác nhận quan trọng sau ghi batch. Cần phân biệt ít nhất ba con số:

1. **Expected:** số chunk hợp lệ mà pipeline dự kiến lập chỉ mục.
2. **Submitted/accepted:** số chunk đã được gửi hoặc được API xác nhận tiếp nhận.
3. **Persisted/visible:** số bản ghi thực sự được backend lưu và có thể quan sát qua API kiểm tra hoặc truy vấn.

Ba con số này có thể khác nhau. Một API thành công có thể chỉ xác nhận request đã được nhận; backend có thể xử lý bất đồng bộ. Một count API có thể cập nhật chậm do eventual consistency. Nếu dữ liệu đã có từ trước và thao tác là upsert, số bản ghi trong index không tăng bằng số chunk gửi vào.

### 7.1. Không có một API count chung cho mọi VectorStore

Abstraction `VectorStore` của Spring AI tập trung vào các thao tác làm việc với document như thêm, xóa và tìm kiếm tương đồng. Không nên giả định mọi implementation đều cung cấp một phương thức `count()` có cùng semantics.

Để kiểm tra số lượng, dùng khả năng quan sát phù hợp của backend:

- API thống kê/count của vector database.
- Query theo `ingestion_id`, `document_id` hoặc `document_version` nếu backend hỗ trợ filter/count.
- Bảng quản lý index hoặc repository riêng do ứng dụng duy trì.
- Kiểm tra tồn tại theo danh sách ID qua API native hoặc adapter kiểm tra do ứng dụng xây dựng.

Không dùng `similaritySearch` với một câu hỏi tùy ý rồi coi số kết quả trả về là tổng số bản ghi. Tìm kiếm tương đồng bị giới hạn bởi top K, điểm tương đồng và filter; nó không phải phép đếm toàn bộ index.

### 7.2. Đối chiếu theo ingestion ID

Gắn cùng một `ingestion_id` vào metadata của mọi chunk thuộc một lần nạp. Sau khi ghi, có thể dùng API native của backend để đếm số bản ghi mang `ingestion_id` đó. Cách này hữu ích khi một index chứa dữ liệu từ nhiều lần nạp hoặc nhiều tài liệu.

Ví dụ hợp đồng kiểm tra do ứng dụng định nghĩa:

```java
public interface IndexInspector {
    long countByIngestionId(String ingestionId);

    Set<String> findExistingIds(Collection<String> documentIds);
}
```

`IndexInspector` không phải API chuẩn của Spring AI; đây là port nội bộ để adapter vector database triển khai bằng API count hoặc query native. Nếu backend không hỗ trợ count theo metadata, adapter có thể kiểm tra theo ID hoặc dựa trên bảng theo dõi trạng thái đã được đồng bộ đáng tin cậy.

### 7.3. Ví dụ đối soát số lượng

```java
long expected = indexedChunks.size();
long persisted = indexInspector.countByIngestionId(ingestionId);

if (persisted != expected) {
    throw new IndexingVerificationException(
        "Số chunk trong index không khớp với số dự kiến"
    );
}
```

Đoạn mã giả định `ingestion_id` chỉ đại diện cho tập chunk của lần nạp đang kiểm tra và backend đã đạt thời điểm có thể đọc nhất quán. Nếu index có thể chứa dữ liệu trước đó với cùng ID ingestion do retry, hoặc thao tác upsert, cần xác định expected theo tập ID duy nhất thay vì cộng số lần gửi.

Với backend eventual consistency, thực hiện kiểm tra sau khoảng chờ hoặc polling có giới hạn. Không dùng vòng lặp chờ vô hạn. Ghi lại thời gian từ lúc API chấp nhận request đến lúc count hoặc query nhìn thấy bản ghi; đây cũng là một chỉ số vận hành quan trọng.

## 8. Kiểm tra ID và metadata, không chỉ kiểm tra tổng số

Tổng số bản ghi bằng expected chưa đủ chứng minh dữ liệu đúng. Ví dụ, index có 100 bản ghi nhưng một số chunk bị ghi trùng ID, một số chunk khác bị thiếu; tổng số vẫn có thể bằng 100 nếu dữ liệu cũ chưa được xóa.

Một quy trình đối soát mạnh hơn có thể kiểm tra:

- Số ID duy nhất trong danh sách đầu vào.
- Số ID được backend xác nhận hoặc tìm thấy.
- Tập ID thiếu và ID thừa so với batch dự kiến.
- `ingestion_id`, `document_id`, `document_version` và tenant của các bản ghi.
- Metadata vị trí cần thiết cho citation.
- Hash nội dung nếu hệ thống cần xác nhận dữ liệu không bị ghi nhầm.

Ví dụ so sánh tập ID:

```java
Set<String> expectedIds = indexedChunks.stream()
    .map(Document::getId)
    .collect(Collectors.toSet());

Set<String> existingIds = indexInspector.findExistingIds(expectedIds);

Set<String> missingIds = new HashSet<>(expectedIds);
missingIds.removeAll(existingIds);

if (!missingIds.isEmpty()) {
    indexingTracker.markNeedsReconciliation(ingestionId, missingIds);
}
```

Đây là ví dụ dùng một port kiểm tra do ứng dụng định nghĩa. Backend có thể giới hạn số ID trong một truy vấn, vì vậy `findExistingIds` cũng có thể cần chia thành batch. Không log toàn bộ nội dung hoặc metadata nhạy cảm của các ID bị thiếu; lưu ID và mã lỗi theo chính sách truy cập.

## 9. Xử lý cập nhật và upsert

Khi tài liệu được cập nhật, pipeline thường tạo chunk mới và ghi lại. Nếu vector store hỗ trợ upsert theo ID, ghi cùng ID có thể thay thế bản ghi hiện tại; nếu ID thay đổi, dữ liệu cũ có thể vẫn còn và xuất hiện trong retrieval.

Một chiến lược có thể dùng:

1. Xác định `document_id` và phiên bản mới.
2. Tạo chunk với ID ổn định trong phạm vi phiên bản.
3. Ghi chunk vào index mới hoặc vùng dữ liệu phiên bản mới.
4. Đối soát ID, metadata và số lượng.
5. Chuyển trạng thái phiên bản mới thành active.
6. Xóa hoặc vô hiệu hóa chunk của phiên bản cũ theo chính sách lưu giữ.

Với hệ thống cần tránh khoảng trống khi cập nhật, có thể dùng collection/version alias hoặc cơ chế active-version ở metadata. Chi tiết phụ thuộc backend. Không nên xóa dữ liệu cũ trước khi dữ liệu mới được xác minh nếu thao tác đó có thể làm kho tri thức mất khả năng phục vụ.

Nếu cập nhật cùng ID theo upsert, hãy nhớ số lượng index có thể giữ nguyên dù nội dung đã đổi. Do đó, kiểm tra `persisted == expected` chỉ phù hợp khi biết rõ semantics của lần nạp. Để xác nhận nội dung mới, cần kiểm tra version/hash hoặc đọc lại các ID đại diện.

## 10. Kiểm soát concurrency và thông lượng

Ghi nhiều batch song song có thể tăng throughput, nhưng concurrency quá cao dễ gây rate limit, nghẽn connection pool, tăng độ trễ và tạo áp lực lên embedding provider. Nên bắt đầu với số worker nhỏ, đo tải rồi tăng dần.

Các nguyên tắc vận hành:

- Giới hạn số batch đang ghi đồng thời.
- Áp dụng backpressure khi queue tăng nhanh hơn tốc độ xử lý.
- Tách giới hạn concurrency của embedding provider và vector database nếu hai dịch vụ có quota khác nhau.
- Dùng connection pool và timeout phù hợp với request batch.
- Không giữ transaction của database nghiệp vụ mở trong lúc chờ embedding hoặc vector store.
- Ghi checkpoint sau mỗi batch được xác minh để có thể tiếp tục sau restart.

Nếu dùng message queue, một worker có thể nhận batch, ghi index rồi đánh dấu message hoàn tất. Cần thiết kế theo hướng at-least-once: message có thể được giao lại, do đó ID ổn định và thao tác idempotent là điều kiện quan trọng.

## 11. Quan sát và báo cáo trạng thái indexing

Một lần ingestion nên có correlation ID xuyên suốt reader, chunking, embedding và ghi vector store. Những chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| `documents_expected` | Số chunk hợp lệ dự kiến ghi |
| `documents_submitted` | Số chunk đã gửi đến vector store |
| `documents_persisted` | Số chunk được xác nhận có trong index |
| `batches_total` / `batches_succeeded` / `batches_failed` | Tiến độ ghi theo batch |
| `batch_latency_ms` | Thời gian xử lý mỗi batch |
| `embedding_tokens` | Token đã dùng cho embedding nếu provider cung cấp |
| `payload_bytes` | Kích thước request ghi |
| `retry_count` | Số lần retry |
| `reconciliation_missing` | Số ID chưa tìm thấy khi đối soát |
| `visibility_delay_ms` | Thời gian từ lúc gửi đến lúc đọc thấy bản ghi |

Không ghi toàn bộ nội dung chunk, prompt hoặc thông tin nhạy cảm vào log. Dùng `ingestion_id`, `batch_id`, document ID đã được kiểm soát, mã lỗi và số liệu tổng hợp để điều tra. Nếu cần lưu mẫu dữ liệu, hãy che thông tin và giới hạn người có quyền truy cập.

Một trạng thái ingestion có thể được mô hình hóa:

| Trạng thái | Điều kiện |
|---|---|
| `PENDING` | Đã tạo yêu cầu nhưng chưa ghi batch |
| `RUNNING` | Có batch đang xử lý |
| `PARTIAL` | Một số batch thành công, một số thất bại hoặc chưa rõ kết quả |
| `VERIFYING` | Các batch đã gửi và đang đối soát với index |
| `COMPLETED` | Tập ID và metadata đạt tiêu chí xác minh |
| `FAILED` | Lỗi không thể tiếp tục theo chính sách |
| `NEEDS_RECONCILIATION` | Không thể kết luận chính xác số bản ghi hoặc nội dung đã lưu |

Chỉ chuyển sang `COMPLETED` khi điều kiện xác minh được đáp ứng. Nếu backend chỉ xác nhận request đã tiếp nhận nhưng chưa có cách kiểm tra persistence, cần đặt tên trạng thái phản ánh mức xác nhận thực tế thay vì tuyên bố đã lưu hoàn tất.

## 12. Các lỗi thường gặp và cách điều tra

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Ghi batch thường xuyên timeout | Batch quá lớn, payload nặng hoặc backend quá tải | Đo payload, batch latency, p95 và giới hạn provider |
| Số bản ghi ít hơn expected | Batch thất bại một phần, chạm giới hạn chunk hoặc filter count sai | Đối chiếu batch tracker và tập ID |
| Số bản ghi nhiều hơn expected | Retry tạo ID mới, dữ liệu cũ chưa xóa hoặc count tính cả lần nạp khác | Lọc theo ingestion/version và kiểm tra ID duy nhất |
| Request thành công nhưng query chưa thấy dữ liệu | Backend xử lý bất đồng bộ hoặc index chưa refresh | Đo visibility delay và kiểm tra semantics provider |
| Retry tạo duplicate | ID không ổn định hoặc backend không upsert theo ID | Kiểm tra ID, API upsert và chính sách retry |
| Một batch lỗi làm dừng cả ingestion | Không có checkpoint hoặc phân loại lỗi | Kiểm tra trạng thái từng batch và cơ chế tiếp tục |
| Count đúng nhưng retrieval sai | Nội dung, embedding hoặc metadata sai | Kiểm tra text, version, filter và truy vấn đại diện |
| Chi phí embedding tăng bất thường | Nạp trùng, chunk quá nhỏ hoặc retry lặp | Đối chiếu checksum, ID, token và retry count |

Khi điều tra, hãy lần theo một `ingestion_id`: số chunk đầu vào, batch plan, trạng thái từng batch, request đã gửi, kết quả backend, tập ID tồn tại và truy vấn kiểm tra. Cách này giúp phân biệt lỗi chia batch, lỗi ghi, độ trễ hiển thị và lỗi dữ liệu.

## 13. Quy trình triển khai đề xuất

Khi triển khai ghi batch cho Spring AI RAG, có thể thực hiện theo trình tự:

1. Xác định số chunk hợp lệ sau validation và gắn `ingestion_id`.
2. Tạo ID chunk ổn định theo tài liệu và phiên bản.
3. Xác định giới hạn token, số input, payload và concurrency của các provider.
4. Chọn batch size ban đầu và chia danh sách theo số lượng cùng kích thước dữ liệu.
5. Ghi từng batch qua `VectorStore.add` và lưu trạng thái bền vững.
6. Phân loại lỗi, retry có giới hạn và đánh dấu `UNKNOWN` khi kết quả timeout chưa rõ.
7. Sau khi ghi, dùng API count hoặc kiểm tra ID phù hợp với backend để đối soát.
8. Xác nhận metadata, phiên bản và một số truy vấn retrieval đại diện.
9. Chỉ đánh dấu ingestion hoàn tất khi tiêu chí xác minh đã đạt.

Hãy ghi lại batch size, phiên bản Spring AI, embedding model, vector store provider, parser version và cấu hình chunking. Khi thay đổi một trong các yếu tố này, throughput, số chunk và hành vi lưu trữ có thể thay đổi.

## 14. Bài tập thực hành

Giả sử một lần nạp tạo ra 2.450 chunk từ 75 tài liệu nguồn. Hệ thống định ghi 100 chunk mỗi batch vào vector store.

Hãy thiết kế và kiểm tra các tình huống:

1. Tính số batch cần gửi và số chunk trong batch cuối.
2. Chọn metadata cần có để đếm chính xác chunk của lần ingestion này.
3. Xác định cách tạo ID ổn định để retry không tạo bản sao.
4. Xử lý trường hợp batch thứ 8 timeout nhưng backend có thể đã ghi thành công.
5. Đối chiếu expected count với count theo `ingestion_id` hoặc tập ID trong backend.
6. Phân biệt trường hợp count chưa cập nhật do eventual consistency với trường hợp thiếu bản ghi thực sự.
7. Thiết kế trạng thái ingestion khi 24 batch đã xác minh thành công và batch cuối vẫn chưa rõ kết quả.

Sau đó thử thay batch size từ 100 lên 50 trong môi trường kiểm thử. So sánh throughput, p95 latency, số lần retry, payload, token embedding và thời gian để toàn bộ bản ghi có thể truy vấn được. Chọn cấu hình dựa trên số liệu thay vì chỉ dựa vào tổng thời gian của một lần chạy.

## Kết luận

Ghi theo batch giúp ứng dụng Spring AI RAG lập chỉ mục hiệu quả hơn, nhưng batch size phải phù hợp với giới hạn embedding, payload, vector store và khả năng phục hồi. Hãy kiểm tra dữ liệu trước khi ghi, dùng ID ổn định, theo dõi trạng thái từng batch, retry có giới hạn và đối soát kết quả sau khi backend đã có thể quan sát bản ghi. Số document được gửi không đồng nghĩa số chunk đã lưu; cần kiểm tra count hoặc tập ID bằng cơ chế phù hợp với provider, đồng thời xác nhận metadata và khả năng truy xuất trước khi đánh dấu ingestion hoàn tất.

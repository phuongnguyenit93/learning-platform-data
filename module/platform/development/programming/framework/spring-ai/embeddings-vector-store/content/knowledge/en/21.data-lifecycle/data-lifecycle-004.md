# Xóa các đoạn đã mất khỏi nguồn và đối chiếu dữ liệu tồn dư

Khi tài liệu nguồn bị sửa, thay thế hoặc xóa, các chunk đã tạo từ phiên bản cũ có thể vẫn nằm trong vector store. Người dùng tiếp tục tìm thấy nội dung đã bị gỡ khỏi nguồn, nội dung lỗi thời hoặc một đoạn trích không còn được phép sử dụng. Đây là dữ liệu tồn dư (orphan hoặc stale data), và nó làm sai lệch cả chất lượng retrieval lẫn chính sách lưu trữ.

Để xử lý đúng, ingestion pipeline cần biết mỗi chunk đến từ nguồn nào, thuộc phiên bản nào và đang được quản lý bởi manifest nào. Sau mỗi lần đồng bộ hoàn chỉnh, hệ thống so sánh tập chunk mong đợi với tập chunk đã lưu, xóa các ID không còn hợp lệ và kiểm tra ngược để phát hiện vector không có bản ghi quản lý. Với yêu cầu xóa toàn bộ tài liệu, cần có quy trình tombstone, chặn retrieval ngay, xóa theo ID, xác minh backend và theo dõi các bản sao trong cache, index phụ, replica và backup.

Spring AI cung cấp các thao tác xóa trong VectorStore, nhưng không tự quản lý vòng đời của nguồn dữ liệu. Ứng dụng phải xây dựng manifest, quy tắc định danh, đồng bộ, retry và kiểm chứng theo đặc tính của backend. Bài học tập trung vào hệ thống Spring AI embeddings/vector store, nơi nội dung, embedding và metadata đều là dữ liệu dẫn xuất cần được quản lý nhất quán.

Sau bài học, bạn có thể:

- Nhận diện chunk cũ và vector mồ côi sau khi nguồn thay đổi hoặc bị xóa.
- Thiết kế manifest để đối chiếu nguồn, phiên bản, chunk và vector ID.
- Dùng stable ID và content hash để phát hiện thay đổi chính xác.
- Xây dựng quy trình reconcile có thể chạy lặp lại an toàn.
- Xóa chunk đã mất bằng ID và xác minh dữ liệu tồn dư.
- Dùng tombstone để chặn retrieval trong lúc chờ xóa vật lý.
- Xử lý đồng bộ toàn phần, đồng bộ tăng dần và event đến sai thứ tự.
- Bảo vệ dữ liệu khi ingestion lỗi giữa chừng hoặc backend có eventual consistency.
- Theo dõi xóa trong index phụ, cache, replica, backup và log.

## 1. Vì sao chunk cũ vẫn còn sau khi nguồn thay đổi?

Giả sử tài liệu policy-v4 có 12 chunk. Một lần cập nhật làm tài liệu còn 9 chunk vì ba đoạn đã bị xóa. Nếu pipeline chỉ gọi add cho 9 chunk mới mà không đối chiếu manifest cũ, ba chunk cũ vẫn tồn tại trong vector store. Similarity search vẫn có thể trả về các đoạn đó.

Tương tự, nếu một file bị xóa khỏi kho nguồn nhưng pipeline chỉ xử lý các file còn lại, vector của file đã mất vẫn nằm trong index. Đây là lỗi phổ biến khi ingestion chỉ có chiều thêm/cập nhật mà thiếu bước reconcile và delete.

| Thay đổi ở nguồn | Trạng thái dữ liệu dẫn xuất | Việc cần làm |
|---|---|---|
| Nội dung không đổi | Chunk và embedding còn hợp lệ | Giữ nguyên, tránh embed lại |
| Một đoạn thay đổi | Chunk cũ có thể không còn hợp lệ | Ghi chunk mới và xóa ID cũ |
| Chunking thay đổi | Ranh giới và số lượng chunk thay đổi | Đối chiếu toàn bộ ID của document |
| Tài liệu bị xóa | Tất cả chunk thuộc document trở thành stale | Tombstone và xóa toàn bộ chunk |
| Nguồn bị thu hồi quyền | Người dùng không còn được xem nội dung | Chặn retrieval ngay, sau đó xóa theo policy |
| Nguồn tạm thời không truy cập được | Chưa biết nguồn có bị xóa hay không | Không được coi lỗi truy cập là tín hiệu xóa |
| Đồng bộ chỉ đọc được một phần | Inventory chưa đầy đủ | Không chạy mark-and-sweep trên snapshot lỗi |

Phải phân biệt “nguồn không còn tồn tại” với “không đọc được nguồn trong lần chạy này”. Timeout, lỗi phân trang, lỗi quyền hoặc API nguồn tạm ngừng không phải bằng chứng rằng tài liệu đã bị xóa.

## 2. Xác định nguồn sự thật và đơn vị cần đối chiếu

Trước khi xóa, cần xác định hệ thống nào là nguồn sự thật (source of truth). Đó có thể là object storage, CMS, Git repository, database nghiệp vụ hoặc một hệ thống quản lý tài liệu.

Một mô hình dữ liệu nên phân biệt:

| Định danh | Phạm vi | Ví dụ |
|---|---|---|
| source_id | Nguồn logic ổn định qua các phiên bản | handbook/security-policy |
| source_version | Phiên bản hoặc revision của nguồn | revision 42 |
| document_id | Tài liệu trong một phiên bản | handbook/security-policy@42 |
| chunk_id | Một đoạn đã chunk | handbook/security-policy@42#chunk-07 |
| content_hash | Fingerprint nội dung đã chuẩn hóa | SHA-256 |
| ingestion_run_id | Một lần xử lý nguồn | run-2026-11-29-001 |
| tenant_id | Phạm vi dữ liệu | tenant-42 |

Không dùng vector ID ngẫu nhiên mà không lưu mapping ngược về source_id và document_id. Nếu không biết một vector thuộc nguồn nào, việc xóa chính xác và kiểm toán sẽ khó hoặc không thể thực hiện.

### 2.1. Manifest là sổ quản lý dữ liệu dẫn xuất

Manifest ghi nhận những chunk mà pipeline dự kiến đang được lưu. Nó giúp trả lời:

- Nguồn nào đã được ingest?
- Phiên bản nào đã được xử lý thành công?
- Chunk ID nào thuộc phiên bản đó?
- Hash nào đã được embed?
- Chunk nào đang active, pending delete hoặc đã deleted?
- Lần reconcile cuối cùng đã kiểm tra backend nào?

Ví dụ cấu trúc manifest quan hệ:

~~~sql
CREATE TABLE ingestion_source (
    tenant_id          varchar(100) NOT NULL,
    source_id          varchar(500) NOT NULL,
    current_version    varchar(200),
    current_run_id     varchar(100),
    lifecycle_state    varchar(30) NOT NULL,
    updated_at         timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, source_id)
);

CREATE TABLE ingestion_chunk (
    tenant_id          varchar(100) NOT NULL,
    source_id          varchar(500) NOT NULL,
    document_id        varchar(500) NOT NULL,
    chunk_id           varchar(700) NOT NULL,
    source_version     varchar(200) NOT NULL,
    content_hash       char(64) NOT NULL,
    lifecycle_state    varchar(30) NOT NULL,
    ingestion_run_id   varchar(100) NOT NULL,
    indexed_at         timestamptz,
    deleted_at         timestamptz,
    PRIMARY KEY (tenant_id, chunk_id)
);

CREATE INDEX ingestion_chunk_source_idx
    ON ingestion_chunk (tenant_id, source_id, lifecycle_state);
~~~

Đây là schema minh họa. Có thể dùng database khác hoặc manifest dạng object, nhưng cần bảo đảm truy vấn ngược từ source_id sang toàn bộ chunk_id nhanh và chính xác.

### 2.2. Metadata trong Document

Mỗi Document lưu vào VectorStore nên mang metadata đủ để truy vết và xóa:

~~~java
Document document = Document.builder()
    .id(chunkId)
    .text(chunkText)
    .metadata("tenant_id", tenantId)
    .metadata("source_id", sourceId)
    .metadata("document_id", documentId)
    .metadata("source_version", sourceVersion)
    .metadata("content_hash", contentHash)
    .metadata("ingestion_run_id", runId)
    .metadata("lifecycle_state", "ACTIVE")
    .build();
~~~

Không phải mọi metadata field đều cần được trả cho người dùng. Hãy lưu các field phục vụ filter, audit và reconciliation trong payload/metadata của backend, nhưng giới hạn việc trả chúng về tầng hiển thị.

Manifest là sổ quản lý chính xác; metadata trong vector store là bản sao phục vụ truy vấn và đối chiếu. Không nên chỉ dựa vào metadata của vector store để quyết định một nguồn đã bị xóa, vì chính dữ liệu cần xóa có thể đã bị lỗi hoặc thiếu metadata.

## 3. Chọn chiến lược định danh chunk

ID ổn định giúp xác định chính xác dữ liệu cần cập nhật hoặc xóa.

### 3.1. ID theo vị trí chunk

Ví dụ:

    chunk_id = source_id + document_id + chunk_index

Ưu điểm:

- Dễ tạo và tra cứu.
- Cùng vị trí thường giữ nguyên ID qua các lần ingest.
- Dễ upsert nội dung mới vào cùng ID.

Nhược điểm:

- Khi chèn một đoạn ở đầu tài liệu, mọi chunk phía sau có thể đổi vị trí.
- ID không cho biết nội dung có thay đổi hay không.
- Chunking strategy thay đổi có thể làm nhiều ID cũ không còn tương ứng.

Nếu dùng ID theo vị trí, vẫn phải lưu content_hash và so sánh manifest để biết chunk nào thực sự thay đổi.

### 3.2. ID theo content hash

Ví dụ:

    chunk_id = hash(source_id + normalized_chunk_content)

Ưu điểm:

- Nội dung giống nhau có thể tạo cùng ID trong cùng source scope.
- Thay đổi nội dung tạo ID mới.
- Có thể tránh embed lại đoạn không đổi.

Nhược điểm:

- Nội dung giống nhau ở hai vị trí khác nhau có thể bị gộp ngoài ý muốn.
- Thay đổi normalization làm ID thay đổi.
- Không thể chỉ dựa vào hash để biểu diễn thứ tự hoặc vị trí.

Có thể kết hợp source_id, document_id, section path, chunk index và content hash để tạo định danh phù hợp. Không dùng hash nội dung toàn cục làm ID nếu hai nguồn độc lập cần có lifecycle riêng.

### 3.3. Lưu cả identity và fingerprint

Một mô hình thực tế thường dùng:

- chunk_id: định danh logic ổn định của chunk trong source.
- content_hash: xác định nội dung chunk có đổi không.
- source_version: xác định revision của nguồn.
- chunking_version: xác định phiên bản thuật toán chia đoạn.
- embedding_model_version: xác định vector space.

Khi chunking strategy hoặc embedding model thay đổi, pipeline phải coi đó là một lần tái tạo dữ liệu dẫn xuất có version, không âm thầm trộn vector cũ và mới.

## 4. Reconcile bằng phép so sánh tập hợp

Với một lần ingest hoàn chỉnh của một nguồn, có thể biểu diễn:

- Expected: tập chunk ID được tạo từ snapshot nguồn hiện tại.
- Existing: tập chunk ID trong manifest đang được đánh dấu active.
- Missing: ID có trong Expected nhưng chưa có trong manifest/backend.
- Stale: ID có trong Existing nhưng không còn trong Expected.
- Unchanged: ID có ở cả hai tập và content_hash không đổi.
- Changed: ID có ở cả hai tập nhưng content_hash khác.

| Nhóm | Điều kiện | Hành động |
|---|---|---|
| Unchanged | Cùng ID và cùng hash | Giữ vector, không embed lại |
| New | Chỉ có trong Expected | Embed và ghi mới |
| Changed | Cùng ID, hash khác | Upsert vector mới hoặc tạo version mới |
| Stale | Chỉ có trong Existing | Xóa vector cũ sau khi snapshot hợp lệ |
| Missing in backend | Manifest nói active nhưng backend không có | Ghi lại hoặc đánh dấu lỗi để retry |
| Orphan in backend | Backend có vector nhưng manifest không biết | Cô lập, điều tra rồi xóa theo policy |

Ví dụ:

~~~text
Existing = {c1, c2, c3, c4, c5}
Expected = {c1, c2, c4, c6}

Unchanged = {c1, c2, c4}
Stale     = {c3, c5}
New       = {c6}
~~~

Trong ví dụ này, c3 và c5 phải được loại khỏi kết quả sau khi xác nhận snapshot mới đã hoàn chỉnh. c6 cần được ghi vào store. Không cần tạo lại embedding cho c1, c2 và c4 nếu hash và embedding profile đều không đổi.

### 4.1. Quy trình reconcile một nguồn

1. Lấy lock hoặc lease cho tenant_id + source_id để tránh hai job xử lý cùng nguồn đồng thời.
2. Đọc một snapshot nhất quán của nguồn và lấy source_version.
3. Kiểm tra snapshot hoàn chỉnh: pagination đủ, parser không lỗi, file không bị cắt và mọi phần bắt buộc đã đọc.
4. Chunk nội dung bằng một chunking_version xác định.
5. Tạo tập Expected cùng content_hash.
6. Đọc manifest Existing cho source_id.
7. Tính Unchanged, New, Changed và Stale.
8. Ghi New/Changed vào VectorStore theo batch có giới hạn.
9. Xác minh các ID mới đã được backend chấp nhận và có thể truy vấn theo consistency model của store.
10. Cập nhật manifest và chuyển trạng thái dữ liệu theo chính sách publish.
11. Xóa Stale theo ID hoặc chuyển sang tombstone trước khi xóa vật lý.
12. Đối chiếu lại manifest với backend, ghi reconciliation result và giải phóng lease.

Không xóa Stale trước khi biết snapshot mới hoàn chỉnh. Nếu parser dừng giữa tài liệu và chỉ tạo được 4 trong 10 chunk, việc coi 6 chunk còn lại là stale sẽ làm mất dữ liệu hợp lệ.

### 4.2. Chỉ đánh dấu run hoàn tất sau khi đủ điều kiện

Một ingestion run chỉ được coi là complete khi:

- Nguồn đã được đọc hết theo snapshot/version xác định.
- Tất cả page, object hoặc record bắt buộc đã được duyệt.
- Parsing và chunking hoàn tất.
- Mọi batch upsert cần thiết đã thành công hoặc có trạng thái lỗi được xử lý.
- Manifest có thể xác định chính xác tập Expected.
- Có thể tiếp tục hoặc rollback nếu một bước sau đó thất bại.

Ghi run status như STARTED, SNAPSHOT_COMPLETE, INDEXED, RECONCILING, COMPLETED hoặc FAILED. Chỉ run đủ điều kiện mới được phép kích hoạt bước xóa Stale.

## 5. Hai chiều đối chiếu: manifest sang vector store và ngược lại

Chỉ so sánh Expected với manifest chưa đủ. Manifest có thể ghi thành công nhưng request ghi vector thất bại, hoặc vector có thể được tạo nhưng tiến trình chết trước khi cập nhật manifest.

Cần kiểm tra hai chiều:

**Manifest → VectorStore**

- Mỗi chunk ACTIVE trong manifest có tồn tại trong backend không?
- Metadata source_id, document_id, version và hash có khớp không?
- Vector dimension và embedding profile có đúng không?
- Có chunk nào bị mất do lỗi ghi, compaction hoặc thao tác thủ công không?

**VectorStore → Manifest**

- Có vector nào không có chunk_id trong manifest không?
- Có vector nào thuộc source đã TOMBSTONED hoặc DELETED không?
- Có nhiều bản ghi cùng logical chunk ID hoặc cùng content hash không?
- Có vector thuộc ingestion run cũ không còn active không?

Nếu backend không hỗ trợ scan toàn bộ dữ liệu hiệu quả, hãy duy trì inventory/manifest đủ mạnh và dùng native client hoặc export/administrative API cho tác vụ audit định kỳ. Không giả định similarity search có thể tìm ra mọi orphan; vector không liên quan đến query có thể không bao giờ xuất hiện trong topK.

## 6. Xóa chunk stale bằng Spring AI VectorStore

Spring AI VectorStore có thao tác xóa theo ID. Khi manifest đã biết danh sách chunk_id, xóa theo ID là cách rõ ràng và giới hạn phạm vi:

~~~java
import java.util.List;

import org.springframework.ai.vectorstore.VectorStore;

public class StaleChunkDeleter {

    private final VectorStore vectorStore;

    public StaleChunkDeleter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void deleteStaleIds(List<String> staleChunkIds) {
        if (staleChunkIds == null || staleChunkIds.isEmpty()) {
            return;
        }

        vectorStore.delete(staleChunkIds);
    }
}
~~~

Với danh sách lớn, chia thành batch theo giới hạn backend và client. Ghi nhận batch ID, số ID gửi đi, số lỗi và retry state. Không gửi một danh sách khổng lồ làm tăng nguy cơ timeout hoặc vượt giới hạn request.

Một số implementation cũng hỗ trợ xóa bằng metadata Filter.Expression. Cách này hữu ích khi cần xóa theo source_id, tenant_id hoặc version, nhưng phải xác minh integration và backend có triển khai đúng biểu thức đó. Nếu manifest đã có ID cụ thể, delete-by-ID thường dễ kiểm toán hơn.

Không dùng vector similarity để chọn dữ liệu cần xóa. Một query gần nghĩa không phải bằng chứng rằng những vector có điểm thấp hoặc cao thuộc cùng nguồn. Xóa theo điều kiện không đủ chặt có thể làm mất dữ liệu của nguồn khác.

### 6.1. Batch delete có thể chạy lặp lại

Một lệnh delete có thể bị timeout sau khi backend đã xử lý một phần. Vì vậy, retry phải an toàn:

- Gửi lại cùng danh sách ID không được tạo dữ liệu mới.
- ID đã bị xóa phải được xem là trạng thái mong muốn đã đạt.
- Nếu backend trả “not found”, xử lý theo semantics của SDK thay vì coi mọi trường hợp là lỗi không thể phục hồi.
- Lưu trạng thái từng batch để tiếp tục sau restart.
- Không đánh dấu toàn source DELETED nếu còn batch chưa xác minh.

### 6.2. Xóa theo filter cần giới hạn phạm vi

Ví dụ logic filter xóa một nguồn:

~~~text
tenant_id = tenant-42
AND source_id = handbook/security-policy
AND source_version = revision-42
~~~

Phải luôn gắn tenant hoặc phạm vi ownership phù hợp. Trước khi gọi native delete-by-filter, kiểm tra filter bằng truy vấn đếm hoặc dry-run nếu backend hỗ trợ. Lưu lại điều kiện xóa đã được tạo từ manifest, không nhận raw filter từ người dùng.

## 7. Xóa toàn bộ nguồn: tombstone trước, purge sau

Khi nguồn bị xóa hoặc bị thu hồi quyền, có hai mục tiêu khác nhau:

1. Ngăn dữ liệu xuất hiện trong retrieval ngay lập tức.
2. Xóa vật lý dữ liệu dẫn xuất theo thời hạn và chính sách.

Tombstone giải quyết khoảng thời gian giữa hai mục tiêu này. Nó là bản ghi trạng thái cho biết source/document không còn được phép phục vụ, kể cả khi vector vẫn chưa bị xóa khỏi backend.

### 7.1. Trạng thái lifecycle gợi ý

| Trạng thái | Ý nghĩa | Retrieval |
|---|---|---|
| ACTIVE | Nguồn và chunk được phép sử dụng | Được phép nếu người dùng có quyền |
| UPDATE_PENDING | Đang tạo phiên bản mới | Dùng phiên bản active cũ hoặc chặn theo policy |
| DELETE_PENDING | Đã yêu cầu xóa, đang chờ purge | Bị chặn ngay |
| PURGING | Đang xóa vector và bản sao liên quan | Bị chặn |
| DELETED | Đã xác minh backend chính không còn dữ liệu | Bị chặn |
| RETAINED | Có legal hold hoặc retention exception | Bị chặn khỏi retrieval nếu policy yêu cầu, giữ theo phạm vi lưu trữ được phép |

Tombstone nên lưu tenant_id, source_id, source_version cuối, deletion event ID, lý do/mã policy, requested_at, purge deadline, trạng thái và kết quả kiểm chứng. Tránh lưu lại nội dung nhạy cảm trong tombstone.

### 7.2. Luồng xóa

~~~mermaid
flowchart TD
    A[Nhận source deletion event] --> B[Kiểm tra tenant, source và event version]
    B --> C[Đặt tombstone / DELETE_PENDING]
    C --> D[Chặn retrieval và ingestion cũ]
    D --> E[Đọc chunk IDs từ manifest]
    E --> F[Batch delete trong VectorStore]
    F --> G[Xác minh vector và metadata]
    G --> H[Xóa cache, lexical index và bản sao dẫn xuất]
    H --> I{Còn dữ liệu cần purge?}
    I -->|Có| J[Retry hoặc tạo remediation task]
    J --> F
    I -->|Không| K[Đánh dấu DELETED và lưu audit]
~~~

Tombstone phải được ghi trước khi bắt đầu purge. Nếu xóa vector trước rồi mới ghi tombstone, một request retrieval đồng thời có thể trả dữ liệu trong khoảng chuyển tiếp.

### 7.3. Không xóa tombstone quá sớm

Tombstone giúp ngăn event cũ hoặc job retry ghi lại nguồn đã bị xóa. Giữ tombstone tối thiểu qua khoảng thời gian có thể xuất hiện:

- Event delivery trễ hoặc retry.
- Job ingestion đang chạy.
- Queue chưa xử lý hết.
- Replica hoặc index chưa hội tụ.
- Backup/restore có thể phục hồi dữ liệu cũ.

Chỉ loại bỏ tombstone theo retention policy đã xác định và sau khi các hệ thống downstream có cơ chế ngăn dữ liệu cũ tái xuất hiện.

## 8. Tránh race condition giữa update và delete

Một tình huống nguy hiểm:

1. Job A đọc nguồn version 10 và bắt đầu embed.
2. Người dùng xóa nguồn; job B ghi tombstone version 11 và xóa vector.
3. Job A hoàn tất chậm và upsert vector của version 10 sau khi purge.

Kết quả là dữ liệu đã xóa xuất hiện trở lại. Cần version fencing:

- Mỗi source có revision hoặc sequence tăng đơn điệu.
- Job giữ source lease hoặc lock khi reconcile.
- Trước khi publish/upsert và trước khi xóa, kiểm tra event version vẫn là version hiện hành.
- Tombstone có version lớn hơn mọi ingestion run cũ.
- Upsert của version thấp hơn tombstone/current version bị từ chối.

Ví dụ logic:

~~~java
if (event.sourceVersion() < sourceState.latestVersion()) {
    return; // Bỏ qua event đến muộn
}

if (sourceState.lifecycleState().equals("DELETE_PENDING")
        || sourceState.lifecycleState().equals("DELETED")) {
    return; // Không cho ingestion cũ hồi sinh nguồn
}

// Tiếp tục ingest và publish nếu version vẫn hợp lệ.
~~~

Đây là pseudocode; phép kiểm tra và cập nhật state phải được thực hiện nguyên tử trong manifest database, chẳng hạn bằng transaction và optimistic locking. Kiểm tra ở bộ nhớ trước khi gọi VectorStore không đủ để chống hai worker chạy đồng thời.

### 8.1. Dùng outbox hoặc event log

Nếu source database và vector store là hai hệ thống độc lập, không có distributed transaction chung. Có thể dùng transactional outbox:

1. Trong transaction nguồn, cập nhật source state và ghi deletion/update event vào outbox.
2. Worker đọc outbox và xử lý vector store.
3. Ghi tiến độ hoặc kết quả vào manifest.
4. Retry event chưa hoàn tất.
5. Đánh dấu event complete khi purge/reconcile đã được xác minh.

Event cần idempotency key và source version. Outbox tránh trường hợp transaction nguồn commit nhưng event không được gửi, hoặc event được gửi trước khi transaction nguồn commit.

## 9. Đồng bộ toàn phần và mark-and-sweep

Khi nguồn không cung cấp deletion event đáng tin cậy, có thể chạy full inventory:

- Mark: ghi nhận mọi source/document được nhìn thấy trong snapshot hoàn chỉnh.
- Sweep: tìm manifest active không xuất hiện trong snapshot và đánh dấu nghi stale.
- Verify: xác nhận snapshot đầy đủ và áp dụng grace period hoặc kiểm tra lần hai.
- Delete: tombstone và purge các source thực sự không còn tồn tại.

Không chạy sweep dựa trên một trang kết quả hoặc một lần scan thất bại. Với API phân trang, chỉ đánh dấu inventory complete khi đã đọc hết cursor/page và kiểm tra checkpoint.

### 9.1. Grace period và hai lần xác nhận

Với nguồn có thể tạm thời biến mất do lỗi đồng bộ, có thể yêu cầu:

- Source không xuất hiện trong một full snapshot thành công.
- Chờ grace period.
- Kiểm tra lại ở snapshot tiếp theo.
- Chỉ sau đó mới tạo tombstone hoặc purge.

Grace period không phù hợp nếu có yêu cầu xóa ngay do thu hồi quyền, pháp lý hoặc sự cố bảo mật. Khi có deletion event có thẩm quyền, phải chặn retrieval ngay; không chờ full scan tiếp theo.

### 9.2. Không đánh dấu xóa khi source connector thiếu quyền

Nếu connector mất quyền đọc một folder, folder có thể biến mất khỏi inventory dù tài liệu vẫn tồn tại. Full scan cần báo completeness theo từng scope. Nếu một scope không thể đọc, đánh dấu run FAILED hoặc INCOMPLETE và không sweep scope đó.

## 10. Cập nhật nội dung an toàn bằng generation

Với tài liệu lớn hoặc quy trình chunking thay đổi, có thể xây generation mới thay vì cập nhật từng chunk active ngay lập tức:

1. Tạo generation mới với generation_id riêng.
2. Chunk và ghi toàn bộ generation mới.
3. Kiểm tra count, ID, metadata, embedding profile và khả năng truy vấn.
4. Cập nhật active generation trong manifest.
5. Retrieval chỉ chọn generation active.
6. Xóa generation cũ sau khi publish thành công.

Đây là cách tránh để người dùng thấy một tập chunk nửa cũ nửa mới. Tuy nhiên, VectorStore chung không có thao tác atomic swap generation. Việc publish có thể cần manifest database, filter theo generation hoặc native alias/namespace của backend.

Nếu retrieval chỉ dùng filter metadata, phải bảo đảm trạng thái active được áp dụng nhất quán. Một flag active được cập nhật từng vector có thể có khoảng thời gian không đồng nhất; khi yêu cầu tính nguyên tử cao, dùng active-generation pointer ở manifest hoặc native alias/swap mechanism.

Không xóa generation cũ trước khi generation mới được xác minh và active pointer đã commit. Nếu ghi generation mới thất bại, giữ generation cũ để phục vụ.

## 11. Đối chiếu dữ liệu tồn dư ở các lớp khác

Xóa vector khỏi VectorStore chưa chắc đã xóa mọi bản sao dẫn xuất.

| Thành phần | Dữ liệu có thể còn lại | Cách kiểm tra/xử lý |
|---|---|---|
| Vector table/collection | Embedding, content, metadata | Delete theo ID/source và xác minh count |
| ANN index | Entry hoặc segment chờ compaction | Theo consistency và compaction semantics của backend |
| Full-text/BM25 index | Nội dung đã index riêng | Xóa document khỏi search index |
| Cache | Retrieved Document, embedding hoặc query result | Invalidate theo source/document/version |
| Object storage | File đã parse, normalized text, intermediate chunk | Xóa object theo manifest và lifecycle |
| Manifest | Mapping chunk và trạng thái | Giữ tombstone/audit, xóa mapping theo retention |
| Queue/retry store | Event hoặc payload cũ | Hủy hoặc đánh dấu event đã bị supersede |
| Replica | Bản sao chưa đồng bộ | Theo dõi replication lag và consistency |
| Backup/snapshot | Bản lưu trước khi xóa | Áp dụng retention, encryption và restore-time tombstone replay |
| Logs/traces | Query, content snippet hoặc metadata | Redaction, retention và quy trình xóa theo policy |

Backup là trường hợp cần phân biệt. Một số tổ chức không xóa từng record khỏi backup bất biến; thay vào đó, backup được mã hóa, giới hạn truy cập và hết hạn theo retention, còn tombstone được replay sau restore để dữ liệu đã xóa không quay lại phục vụ. Quy trình phải phù hợp yêu cầu pháp lý và chính sách tổ chức.

Không tuyên bố “đã xóa hoàn toàn” chỉ vì lệnh delete VectorStore trả về thành công. Báo cáo phải nêu rõ phạm vi đã xác minh: primary store, index, cache, replica, backup và log.

## 12. Khác biệt backend khi xóa và kiểm chứng

VectorStore.delete(ids) là abstraction hữu ích, nhưng thời điểm dữ liệu biến mất khỏi mọi query phụ thuộc backend.

| Backend | Điểm cần kiểm tra |
|---|---|
| PGvector | Delete SQL, transaction commit, index visibility, connection/replica và bảng phụ |
| Redis | Xóa key/hash hoặc JSON point, cập nhật Search index và xác minh bằng truy vấn ID/payload |
| Qdrant | Delete point theo ID/filter, wait/ordering và consistency của replica |
| Milvus | Delete expression/primary key, consistency level, delete visibility và compaction |
| Elasticsearch/OpenSearch | Delete document, refresh/search visibility, alias và index rollover |
| MongoDB Atlas | Delete document, vector index visibility và collection/index phụ |
| Pinecone/Weaviate | Delete theo ID/namespace/tenant và trạng thái hội tụ của dịch vụ managed |
| Chroma | Delete theo ID/where và xác minh collection sau thao tác |

Các chi tiết trên phụ thuộc phiên bản và cấu hình. Đọc tài liệu backend để xác định delete acknowledgement có nghĩa là request đã được nhận, transaction đã commit hay dữ liệu đã biến mất khỏi mọi truy vấn.

Khi cần bảo đảm mạnh, dùng native client để kiểm tra count/ID hoặc trạng thái operation sau khi VectorStore đã thực hiện xóa. Native verification phải nằm trong adapter riêng và dùng cùng tenant/source scope.

## 13. Mẫu triển khai reconcile bằng Spring AI

Ví dụ sau minh họa phần set difference và delete-by-ID. Manifest repository là thành phần ứng dụng tự xây dựng; không phải API có sẵn của Spring AI.

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import org.springframework.ai.vectorstore.VectorStore;

public class SourceReconciler {

    private final VectorStore vectorStore;
    private final ChunkManifestRepository manifestRepository;
    private final VectorPresenceVerifier vectorPresenceVerifier;

    public SourceReconciler(
            VectorStore vectorStore,
            ChunkManifestRepository manifestRepository,
            VectorPresenceVerifier vectorPresenceVerifier) {
        this.vectorStore = vectorStore;
        this.manifestRepository = manifestRepository;
        this.vectorPresenceVerifier = vectorPresenceVerifier;
    }

    public ReconcileResult reconcile(
            String tenantId,
            String sourceId,
            String completedRunId,
            List<ExpectedChunk> expectedChunks) {

        // Caller phải giữ lease/lock và xác nhận snapshot complete.
        List<ManifestChunk> existing =
            manifestRepository.findActive(tenantId, sourceId);

        Set<String> expectedIds = expectedChunks.stream()
            .map(ExpectedChunk::chunkId)
            .collect(java.util.stream.Collectors.toSet());

        Set<String> existingIds = existing.stream()
            .map(ManifestChunk::chunkId)
            .collect(java.util.stream.Collectors.toSet());

        Set<String> staleIds = new HashSet<>(existingIds);
        staleIds.removeAll(expectedIds);

        List<String> stale = new ArrayList<>(staleIds);
        for (int start = 0; start < stale.size(); start += 200) {
            List<String> batch = stale.subList(
                start,
                Math.min(start + 200, stale.size())
            );
            manifestRepository.markDeleteRequested(
                tenantId, sourceId, batch, completedRunId
            );
            vectorStore.delete(List.copyOf(batch));
            vectorPresenceVerifier.assertAbsent(tenantId, batch);
            manifestRepository.markDeleted(
                tenantId, sourceId, batch, completedRunId
            );
        }

        manifestRepository.completeReconcile(
            tenantId, sourceId, completedRunId, expectedChunks
        );

        return new ReconcileResult(expectedIds.size(), stale.size());
    }
}
~~~

Đây là skeleton để thể hiện tập stale và thao tác xóa. Một triển khai production phải xử lý các điểm sau trước khi đánh dấu run hoàn tất:

- So sánh content_hash để xác định chunk unchanged/changed, không chỉ so ID.
- Upsert New/Changed và xác minh chúng đã được ghi trước khi xóa Stale.
- Cập nhật manifest trong transaction có version check.
- Lưu trạng thái từng batch delete để retry khi một batch lỗi.
- Xác minh vector đã biến mất theo consistency model của backend.
- Không gọi completeReconcile nếu còn lỗi ghi, xóa hoặc kiểm chứng.
- Kiểm tra source state/tombstone lần cuối để job cũ không hồi sinh dữ liệu.

Các kiểu ExpectedChunk, ManifestChunk, ChunkManifestRepository, VectorPresenceVerifier và ReconcileResult là DTO/interface do ứng dụng định nghĩa. VectorPresenceVerifier phải kiểm tra theo consistency guarantee của backend; không chỉ kiểm tra rằng lệnh delete đã trả về. Ví dụ không giả định các kiểu này có sẵn trong Spring AI.

### 13.1. Trình tự ghi và xóa

Với một update thông thường:

1. Đọc snapshot version mới.
2. Tạo Expected manifest.
3. Upsert New/Changed.
4. Xác minh New/Changed.
5. Publish version mới theo policy.
6. Tombstone Stale để retrieval bỏ qua.
7. Xóa Stale theo batch.
8. Xác minh không còn ID stale.
9. Đánh dấu run complete.

Nếu không có generation/publish mechanism, có thể update trực tiếp nhưng phải chấp nhận một cửa sổ dữ liệu hỗn hợp. Ghi rõ consistency guarantee cho người dùng và chọn backend operation phù hợp.

## 14. Retry, phục hồi và idempotency

Reconciliation có thể bị gián đoạn bởi timeout, restart, throttling hoặc backend outage. Thiết kế để cùng một run có thể chạy lại:

- Mỗi run có ID ổn định và source version rõ ràng.
- Mỗi batch có trạng thái PENDING, RUNNING, SUCCEEDED hoặc FAILED.
- Upsert dùng stable ID để không tạo duplicate.
- Delete lặp lại cùng ID là an toàn theo semantics backend.
- Manifest không chuyển sang DELETED chỉ dựa trên việc đã gửi request.
- Retry có backoff, giới hạn số lần và dead-letter/remediation queue.
- Job mới không ghi đè trạng thái của source version mới hơn.

Nếu xóa thất bại, tombstone vẫn phải chặn retrieval. Nếu upsert generation mới thất bại, generation cũ vẫn được phục vụ theo policy. Hai tình huống cần trạng thái và retry khác nhau.

## 15. Quan sát và kiểm toán data lifecycle

Theo dõi các chỉ số:

| Metric | Ý nghĩa |
|---|---|
| source_reconcile_total | Số lần reconcile theo trạng thái |
| source_snapshot_incomplete_total | Snapshot không đầy đủ, bị chặn sweep |
| chunks_expected | Số chunk dự kiến từ snapshot |
| chunks_active_manifest | Số chunk active trong manifest |
| vectors_backend_count | Số vector backend báo cáo trong scope |
| stale_chunks_detected | Số chunk không còn trong Expected |
| orphan_vectors_detected | Số vector không có manifest |
| missing_vectors_detected | Manifest active nhưng backend thiếu vector |
| delete_batch_success/failure | Kết quả từng batch xóa |
| delete_visibility_lag | Thời gian từ delete request đến khi query không còn thấy |
| tombstone_age | Thời gian tombstone còn ở trạng thái pending |
| restore_replay_pending | Số tombstone cần replay sau restore |

Audit record nên lưu:

- Tenant/source/document ID đã giả danh hóa nếu cần.
- Source version và ingestion run ID.
- Số chunk trước/sau.
- Danh sách ID hoặc tham chiếu manifest được xóa.
- Actor/event đã yêu cầu xóa.
- Thời điểm request, backend acknowledgement và verification.
- Lỗi, retry và remediation ticket.

Không lưu nội dung tài liệu nhạy cảm vào audit log. Có thể lưu hash và ID để kiểm tra mà không tạo thêm bản sao nội dung.

## 16. Kiểm thử tình huống stale và orphan

Tạo bộ kiểm thử với các trường hợp:

1. Nguồn giảm từ 12 chunk xuống 9 chunk.
2. Một chunk thay đổi nội dung nhưng giữ vị trí.
3. Chèn đoạn ở đầu làm dịch chunk index.
4. Thay chunking_version và tái tạo toàn bộ chunk.
5. Xóa hoàn toàn một document.
6. Full inventory bị timeout giữa pagination.
7. Source connector mất quyền đọc một folder.
8. Delete batch timeout sau khi backend đã xử lý.
9. Manifest cập nhật thành công nhưng vector upsert thất bại.
10. Vector upsert thành công nhưng process chết trước khi ghi manifest.
11. Delete event version 12 đến trước update event version 11.
12. Job ingestion cũ hoàn tất sau khi tombstone được ghi.
13. Backend có eventual consistency và vector còn xuất hiện trong thời gian ngắn.
14. Restore backup làm vector cũ xuất hiện lại.
15. Tenant A yêu cầu xóa nhưng không được ảnh hưởng dữ liệu tenant B.

Kết quả mong đợi:

- Không xóa dữ liệu chỉ vì snapshot không đầy đủ.
- Không trả chunk stale sau khi tombstone có hiệu lực.
- Retry không tạo duplicate hoặc hồi sinh nguồn đã xóa.
- Stale IDs cuối cùng không còn trong backend theo consistency guarantee đã chọn.
- Orphan vector được phát hiện và xử lý có audit.
- Dữ liệu tenant khác không bị ảnh hưởng.
- Manifest phản ánh đúng trạng thái thực tế hoặc ghi rõ reconciliation chưa hoàn tất.

## 17. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ gọi add khi nguồn thay đổi | Chunk cũ vẫn tồn tại | Reconcile manifest và xóa Stale |
| Coi lỗi đọc nguồn là tài liệu đã xóa | Xóa nhầm dữ liệu hợp lệ | Chỉ sweep snapshot complete |
| Xóa theo similarity score | Xóa nhầm nguồn khác hoặc bỏ sót stale | Xóa theo ID/source scope |
| Không lưu source_id/document_id | Không tìm được toàn bộ chunk của nguồn | Lưu metadata và manifest mapping |
| Xóa vector trước khi ghi tombstone | Retrieval có thể trả dữ liệu trong lúc purge | Chặn retrieval trước, purge sau |
| Đánh dấu DELETED ngay sau delete request | Backend có thể vẫn trả dữ liệu | Verify theo consistency model |
| Job cũ upsert sau deletion | Dữ liệu bị hồi sinh | Source version fencing và tombstone |
| Dùng chunk index làm identity duy nhất | Chèn đoạn làm lệch mapping | Kết hợp stable ID, hash và version |
| Xóa mọi vector trùng content hash toàn cục | Mất bản sao thuộc source khác | Scope hash theo source/tenant |
| Bỏ qua cache và lexical index | Người dùng vẫn tìm thấy nội dung cũ | Purge mọi derived store |
| Xóa tombstone ngay sau purge | Backup/event trễ có thể hồi sinh dữ liệu | Giữ tombstone qua retry/restore window |
| Không đối chiếu ngược backend → manifest | Vector mồ côi không được phát hiện | Chạy orphan audit định kỳ |
| Chạy mark-and-sweep trên inventory phân trang dở | Xóa hàng loạt ngoài ý muốn | Snapshot checkpoint và completeness gate |

## Ghi nhớ

- Vector store không tự biết một chunk đã biến mất khỏi nguồn; ingestion pipeline phải quản lý vòng đời.
- Manifest cần ánh xạ tenant, source, document, version, chunk ID và content hash.
- Reconcile so sánh Expected với Existing để tìm New, Changed, Unchanged và Stale.
- Chỉ chạy xóa khi snapshot nguồn hoàn chỉnh; lỗi đọc hoặc thiếu quyền không phải tín hiệu xóa.
- Spring AI VectorStore hỗ trợ delete theo ID; filter delete chỉ dùng khi integration xác nhận hỗ trợ và phạm vi được giới hạn.
- Ghi New/Changed và xác minh trước khi loại Stale.
- Tombstone chặn retrieval ngay, còn purge xóa vật lý dữ liệu sau đó.
- Source version, lease/lock và idempotency ngăn job cũ ghi lại dữ liệu đã xóa.
- Đối chiếu hai chiều manifest ↔ backend để tìm cả missing vector và orphan vector.
- Xóa phải xét cả ANN index, full-text index, cache, object storage, replica, backup và log.
- Chỉ báo DELETED khi phạm vi kiểm chứng đã hoàn tất; nêu rõ các bản sao được quản lý theo retention.

## Tài liệu tham khảo

- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): VectorStore, Document, metadata filter và thao tác delete.
- [Spring AI – PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): cấu hình PGVectorStore và database schema.
- [PostgreSQL – DELETE](https://www.postgresql.org/docs/current/sql-delete.html): xóa row và transaction semantics.
- [PostgreSQL – Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): snapshot, concurrent transaction và tính nhất quán.
- [Qdrant – Points](https://qdrant.tech/documentation/manage-data/points/): upsert, delete point, payload và consistency options.
- [Milvus – Delete Entities](https://milvus.io/docs/delete-entities.md): delete theo primary key hoặc expression và visibility.
- [Elasticsearch – Delete a document](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-delete.html): delete API và refresh visibility.
- [OWASP – Secure Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): giới hạn dữ liệu nhạy cảm trong log và audit.
- [AWS – Transactional Outbox Pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html): đồng bộ sự kiện tin cậy giữa transaction và downstream worker.

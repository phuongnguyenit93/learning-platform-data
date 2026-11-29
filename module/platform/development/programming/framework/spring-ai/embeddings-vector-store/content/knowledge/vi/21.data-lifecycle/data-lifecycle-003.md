# Cập nhật nội dung hoặc metadata và xác định lúc cần tạo lại embeddings

Tài liệu trong một hệ thống tìm kiếm ngữ nghĩa luôn thay đổi: nội dung được sửa, trạng thái xuất bản được cập nhật, quyền truy cập thay đổi, tài liệu được chuyển sang nhóm khác hoặc embedding model được nâng cấp. Nếu mỗi thay đổi đều tạo embedding lại cho toàn bộ tài liệu, chi phí và thời gian ingest sẽ tăng không cần thiết. Ngược lại, nếu bỏ qua thay đổi ảnh hưởng tới nội dung vector hoặc quên xóa chunk cũ, kết quả tìm kiếm có thể lỗi thời và sai phạm vi.

Trong ứng dụng Spring AI, `Document` mang nội dung text và metadata; `EmbeddingModel` biến text thành vector; `VectorStore` lưu và truy xuất document cùng vector. Muốn quản lý vòng đời dữ liệu đúng cách, cần phân biệt thay đổi nội dung, thay đổi metadata và thay đổi cấu hình embedding. Mỗi loại thay đổi có cách xử lý khác nhau.

Bài này trình bày cách phát hiện thay đổi, dùng fingerprint để tránh xử lý lặp, cập nhật metadata mà không tạo embedding lại khi có thể, tái tạo embedding khi cần, đồng bộ chunk cũ/mới và quản lý việc chuyển đổi model an toàn.

## 1. Phân biệt nội dung, metadata và cấu hình embedding

Một document được đưa vào vector store thường có ba nhóm thông tin cần theo dõi:

| Nhóm | Ví dụ | Có ảnh hưởng trực tiếp tới vector? |
|---|---|---|
| Nội dung được embedding | Text đã trích xuất, chuẩn hóa, chunk, prefix hoặc nội dung ghép vào prompt embedding | Có |
| Metadata | `sourceId`, `tenantId`, `status`, `visibility`, `publishedAt`, `category`, `sourceUri` | Thông thường không, nếu không được ghép vào text embedding |
| Cấu hình embedding | Provider, model ID/revision, dimension, preprocessing, normalization và task prefix | Có |

Ví dụ một document:

```java
import java.util.Map;

Document document = new Document(
        "Cập nhật secret database sau khi xoay vòng mật khẩu và khởi tạo lại connection pool.",
        Map.of(
                "sourceId", "runbook-db-credential",
                "tenantId", "tenant-a",
                "status", "PUBLISHED",
                "visibility", "INTERNAL",
                "documentVersion", 4,
                "language", "vi"));
```

Text mô tả ý nghĩa cần tìm. Metadata mô tả nguồn, trạng thái và phạm vi áp dụng để lọc hoặc quản lý document. Nếu chỉ đổi `status` từ `DRAFT` sang `PUBLISHED`, nội dung text không thay đổi thì thông thường không cần gọi embedding model lần nữa. Nếu sửa câu hướng dẫn hoặc thay đổi cách chunk, vector cần được tạo lại cho các phần nội dung bị ảnh hưởng.

Có một ngoại lệ quan trọng: một số pipeline chủ động ghép metadata vào text trước khi embedding, ví dụ thêm heading, tên sản phẩm hoặc loại tài liệu vào đầu chunk. Khi đó, thay đổi field được ghép vào text cũng là thay đổi embedding input và cần tính lại vector của chunk tương ứng.

## 2. Quy tắc quyết định có cần re-embed hay không

Hãy xác định thay đổi tác động tới phần nào của pipeline trước khi thực hiện cập nhật.

| Thay đổi | Cần tạo embedding lại? | Hành động phù hợp |
|---|---|---|
| Sửa câu, đoạn hoặc nội dung tài liệu | Có, với chunk bị ảnh hưởng | Parse/chunk lại và tạo vector mới |
| Thay đổi file nguồn nhưng text trích xuất không đổi | Thường không | Cập nhật nguồn/thời gian kiểm tra; xác minh content hash |
| Đổi `status`, `visibility` hoặc `tenantId` | Thông thường không | Cập nhật metadata và bảo đảm filter/ACL có hiệu lực |
| Đổi `sourceUri` hoặc nhãn hiển thị | Không, nếu không ghép vào text | Cập nhật metadata hoặc mapping nguồn |
| Đổi heading được ghép vào chunk text | Có, với chunk chứa heading | Tạo lại embedding các chunk bị ảnh hưởng |
| Đổi chunk size, overlap hoặc ranh giới chunk | Có, với chunk được tạo lại | Re-chunk và lập chỉ mục generation mới hoặc cập nhật theo ID |
| Đổi parser/OCR/normalization làm text thay đổi | Có, với nội dung thay đổi | Chạy lại bước trích xuất/transform và re-embed |
| Đổi embedding model/revision | Có, toàn bộ tập cần dùng model mới | Tạo vector mới và chuyển index có kiểm soát |
| Đổi dimension hoặc task prefix ảnh hưởng vector | Có | Tạo schema/index tương thích và re-embed |
| Đổi metric hoặc loại ANN index | Không nhất thiết | Rebuild index; vector cũ có thể giữ nguyên nếu model không đổi |
| Đổi `topK` hoặc threshold tìm kiếm | Không | Cập nhật tham số truy vấn |

Quy tắc cốt lõi: chỉ tạo embedding lại khi embedding input hoặc không gian vector thay đổi. Nếu chỉ thay thuộc tính dùng để lọc, phân quyền hoặc hiển thị, cập nhật metadata ở nơi lưu trữ phù hợp.

## 3. Lưu fingerprint để phát hiện thay đổi

So sánh timestamp của file không đủ để biết nội dung đã thay đổi. File có thể được tải lại nhưng text không đổi; ngược lại, nội dung có thể đổi mà timestamp không đáng tin cậy. Fingerprint dựa trên hash giúp xác định thay đổi thực tế.

Nên lưu nhiều fingerprint với mục đích khác nhau:

- `sourceHash`: hash của bytes hoặc nội dung nguồn đã chuẩn hóa theo quy tắc xác định.
- `extractedTextHash`: hash của text sau parse/OCR và chuẩn hóa.
- `chunkContentHash`: hash của text thực tế được gửi tới embedding model cho từng chunk.
- `metadataHash`: hash của metadata nghiệp vụ có thể thay đổi.
- `embeddingConfigHash`: hash của model ID/revision, dimension, preprocessing và các tùy chọn ảnh hưởng vector.
- `chunkingConfigHash`: hash của splitter, kích thước, overlap và quy tắc ranh giới.

Tách fingerprint giúp nhận ra trường hợp file nguồn đổi nhưng text đầu ra không đổi, hoặc metadata thay đổi trong khi embedding input vẫn giữ nguyên.

### Ví dụ tạo SHA-256 trong Java

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

final class Fingerprints {

    private Fingerprints() {}

    static String sha256(String value) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] bytes = digest.digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(bytes);
        }
        catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 is unavailable", ex);
        }
    }
}
```

Đây là hàm hash chuỗi đơn giản. Khi hash metadata hoặc cấu hình dạng object, cần serialize theo cách canonical: thứ tự key ổn định, kiểu dữ liệu nhất quán, cách biểu diễn null rõ ràng và không đưa timestamp thay đổi mỗi lần chạy vào fingerprint. Nếu serialization không ổn định, cùng một object có thể tạo hash khác nhau.

Không dùng hash của metadata chứa bí mật hoặc dữ liệu nhạy cảm như một cơ chế bảo vệ dữ liệu. Hash chỉ hỗ trợ phát hiện thay đổi; quyền truy cập và bảo vệ dữ liệu phải được thực hiện ở tầng bảo mật.

## 4. Lưu trạng thái ingest theo từng document và chunk

Để biết phần nào cần cập nhật, hệ thống cần lưu trạng thái đã xử lý. Một bản ghi trạng thái document có thể chứa:

| Field | Mục đích |
|---|---|
| `sourceId` | Định danh nguồn ổn định |
| `sourceVersion` | Phiên bản hoặc revision của nguồn |
| `sourceHash` | Phát hiện thay đổi ở nguồn |
| `extractedTextHash` | Phát hiện thay đổi sau parse/OCR |
| `metadataHash` | Phát hiện thay đổi thuộc tính metadata |
| `embeddingConfigHash` | Xác định vector được tạo bởi cấu hình nào |
| `chunkingConfigHash` | Xác định quy tắc tạo chunk |
| `ingestionStatus` | Trạng thái xử lý gần nhất |
| `lastSuccessfulRunId` | Truy vết lần ingest thành công |
| `updatedAt` | Thời điểm đồng bộ gần nhất |

Ở cấp chunk, lưu `chunkId`, `chunkContentHash`, `chunkIndex`, `documentVersion`, `embeddingConfigHash` và trạng thái active/deleted. Các bản ghi trạng thái này có thể nằm trong database quản lý ingestion, bảng quản trị riêng hoặc metadata vận hành. Không nhất thiết phải đưa tất cả field vào metadata được trả về cho người dùng.

Một nguồn tài liệu có thể tạo ra nhiều chunk. Nếu chỉ lưu hash ở cấp document, hệ thống biết tài liệu đã đổi nhưng không biết chunk nào giữ nguyên. Hash theo chunk giúp giảm số embedding cần tạo khi ranh giới và nội dung của phần lớn chunk không thay đổi.

## 5. Phân biệt thay đổi metadata với thay đổi nội dung

Ví dụ một tài liệu đã được index có các thuộc tính:

```json
{
  "sourceId": "runbook-db-credential",
  "contentHash": "sha256:abc...",
  "metadataHash": "sha256:111...",
  "embeddingConfigHash": "sha256:model-v2...",
  "status": "DRAFT",
  "visibility": "INTERNAL"
}
```

Sau đó, người biên tập xuất bản tài liệu và đổi `status` thành `PUBLISHED`. Nếu text và embedding configuration không đổi, pipeline chỉ cần cập nhật metadata tương ứng. Vector của chunk vẫn biểu diễn cùng nội dung.

Ngược lại, nếu người biên tập thêm một bước xử lý lỗi vào tài liệu, `contentHash` hoặc hash của một số chunk sẽ thay đổi. Những chunk đó cần được embedding lại và thay thế trong vector store. Nếu chunking làm thay đổi ranh giới, cần so sánh tập chunk cũ/mới để thêm chunk mới, cập nhật chunk giữ nguyên ID và xóa chunk không còn tồn tại.

Không nên dùng một hash duy nhất cho cả text và metadata. Nếu hash thay đổi chỉ vì `status`, hệ thống có thể tạo embedding lại dù text không đổi. Tách hash giúp pipeline quyết định đúng công việc cần thực hiện.

## 6. Metadata-only update: cập nhật mà không tạo embedding lại

Khi metadata thay đổi nhưng text không đổi, mục tiêu là cập nhật các thuộc tính lưu cùng document mà không gọi embedding provider. Các trường thường thay đổi độc lập với nội dung gồm:

- Trạng thái `DRAFT`, `PUBLISHED`, `ARCHIVED`.
- `tenantId`, `visibility`, `accessScope` hoặc nhóm quyền.
- Nhãn phân loại, owner, source URI và thông tin hiển thị.
- `publishedAt`, `expiresAt` hoặc ngày hiệu lực.
- Trạng thái kiểm duyệt và cờ đánh dấu nội bộ.

Không phải mọi `VectorStore` implementation đều cung cấp một API metadata-only update thống nhất. `VectorStore.add(...)` thường nhận document và có thể tạo embedding cho text khi ghi; gửi lại document qua `add` chỉ để sửa metadata có thể làm phát sinh embedding request mới, tùy implementation.

Các lựa chọn cần cân nhắc:

1. Dùng API cập nhật metadata riêng nếu vector store/provider đang dùng hỗ trợ và API đó không tạo embedding lại.
2. Dùng repository hoặc câu lệnh database chuyên biệt để cập nhật metadata theo ID, đồng thời giữ nguyên cột vector và nội dung.
3. Nếu backend không hỗ trợ cập nhật metadata riêng, có thể phải ghi lại document; cần xác minh implementation có upsert mà tái sử dụng vector hay vẫn gọi embedding model.

Ví dụ một abstraction do ứng dụng định nghĩa:

```java
import java.util.Map;

interface DocumentMetadataUpdater {
    void updateMetadata(String documentId, Map<String, Object> metadata);
}
```

`DocumentMetadataUpdater` không phải API chuẩn của Spring AI. Đây là ranh giới ứng dụng để triển khai bằng SQL, repository hoặc API riêng của vector database. Với PGvector, một câu `UPDATE` có thể thay metadata JSON theo ID mà không thay cột `embedding`; cần giữ đúng kiểu JSON/JSONB và quy tắc metadata của schema do `PgVectorStore` đang dùng.

Ví dụ SQL minh họa khi schema dùng cột `metadata` kiểu JSONB và khóa document là `id`:

```sql
UPDATE knowledge_vectors
SET metadata = jsonb_set(
    COALESCE(metadata, '{}'::jsonb),
    '{status}',
    to_jsonb('PUBLISHED'::text),
    true
)
WHERE id = '00000000-0000-0000-0000-000000000001';
```

Kiểu cột, tên bảng, khóa ID và kiểu metadata thực tế phải khớp schema đã triển khai. Một số cấu hình PGvector dùng `json` thay vì `jsonb`; khi đó cần điều chỉnh câu lệnh và kiểm tra khả năng cast. Không chạy SQL minh họa này nếu schema khác.

Sau metadata-only update, kiểm tra truy vấn filter để xác nhận document xuất hiện hoặc biến mất đúng theo trạng thái mới. Với thay đổi quyền truy cập, cần đồng bộ nhanh và xử lý theo nguyên tắc fail closed: nếu chưa xác nhận được quyền mới, không mở rộng phạm vi truy cập.

## 7. Khi nào phải tạo embedding lại?

Embedding cần được tạo lại khi text đầu vào hoặc không gian biểu diễn thay đổi. Các trường hợp phổ biến:

### Nội dung tài liệu thay đổi

Nếu câu, đoạn, bảng hoặc code được sửa, vector của chunk có chứa nội dung đó không còn phản ánh chính xác phiên bản mới. Pipeline cần parse và so sánh hash, sau đó tạo embedding cho chunk mới hoặc chunk đã thay đổi.

### Parser hoặc OCR thay đổi

Một phiên bản parser mới có thể trích xuất bảng, tiêu đề, thứ tự cột hoặc dấu tiếng Việt khác trước. Dù file nguồn không đổi, `extractedTextHash` có thể thay đổi. Nếu text được gửi vào model khác trước, cần re-embed phần bị ảnh hưởng.

### Chunking thay đổi

Thay đổi chunk size, overlap, heading parser hoặc quy tắc gom bảng có thể tạo ra các đơn vị văn bản khác. Ngay cả khi toàn bộ tài liệu không đổi, tập chunk mới có thể khác hoàn toàn; cần tạo embedding cho các chunk mới và xóa chunk cũ không còn hiệu lực.

### Embedding model hoặc cấu hình thay đổi

Đổi provider, model ID/revision, dimension, task prefix, normalization hoặc preprocessing ảnh hưởng vector đòi hỏi tạo vector mới. Vector query và vector tài liệu phải cùng không gian biểu diễn. Không thể chỉ cập nhật cấu hình model cho query trong khi giữ vector tài liệu từ model cũ rồi kỳ vọng similarity search vẫn đúng.

### Metadata được ghép vào embedding input thay đổi

Nếu pipeline ghép heading, tên sản phẩm, category hoặc mô tả nguồn vào text trước khi gọi `EmbeddingModel`, thay đổi các field này cũng làm thay đổi embedding input. Cần re-embed các chunk chịu ảnh hưởng.

## 8. Chỉ re-embed phần thay đổi

Không phải lúc nào một thay đổi nhỏ cũng yêu cầu xử lý lại toàn bộ corpus. Nếu pipeline có ID và fingerprint ở cấp chunk, có thể xác định:

- Chunk mới: cần tạo embedding và insert.
- Chunk có cùng ID nhưng `chunkContentHash` thay đổi: cần tạo embedding mới và cập nhật vector.
- Chunk giữ nguyên text và `embeddingConfigHash`: giữ vector cũ.
- Chunk cũ không còn trong tập chunk mới: xóa hoặc đánh dấu inactive.
- Chunk chỉ đổi metadata: cập nhật metadata theo đường metadata-only.

Một thuật toán đồng bộ đơn giản:

```text
oldChunks = loadActiveChunks(sourceId)
newChunks = parseAndSplit(source)

for each newChunk:
    if no oldChunk with same stable identity:
        schedule INSERT_AND_EMBED
    else if contentHash or embeddingConfigHash changed:
        schedule RE_EMBED_AND_UPDATE
    else if metadataHash changed:
        schedule METADATA_ONLY_UPDATE
    else:
        schedule SKIP

for each oldChunk not present in newChunks:
    schedule DELETE_OR_TOMBSTONE
```

Đây là pseudocode cho logic orchestration, không phải API Spring AI. Cách xác định stable identity ảnh hưởng khả năng nhận ra chunk giữ nguyên; cần chọn quy tắc ID phù hợp với loại tài liệu.

## 9. Thiết kế ID ổn định cho document và chunk

ID ổn định giúp pipeline cập nhật đúng bản ghi và tránh tạo duplicate khi retry. Một số chiến lược:

| Chiến lược | Cách tạo | Ưu điểm | Hạn chế |
|---|---|---|---|
| ID nguồn + chunk index | `sourceId + chunkIndex` | Đơn giản, dễ truy ngược | Nếu ranh giới thay đổi, nội dung có thể dịch chuyển sang index khác |
| ID nguồn + heading/path | `sourceId + sectionPath + localIndex` | Gắn với cấu trúc tài liệu | Heading có thể đổi hoặc trùng |
| Hash nội dung chunk | Hash của normalized chunk text | Nhận diện nội dung giống nhau | Chunk giống nhau trong hai vị trí có thể bị trùng ID nếu không thêm source/path |
| ID nguồn + content hash + vị trí | Kết hợp nguồn, hash và vị trí | Giảm xung đột và nhận diện được nội dung | Thay đổi nội dung sẽ tạo ID mới, cần xóa ID cũ |

Không có một chiến lược ID tốt cho mọi tài liệu. Với Markdown, section path và vị trí có thể hữu ích. Với bản ghi database, primary key nguồn là điểm bắt đầu phù hợp. Với nội dung thường xuyên thay đổi, cần tách `logicalChunkId` ổn định khỏi `contentHash` để biết cùng một đơn vị logic đã đổi nội dung.

Nếu ID thay đổi mỗi lần ingest, upsert không thể thay bản ghi cũ; hệ thống dễ tích lũy chunk trùng. Nếu ID quá ổn định nhưng không theo dõi version, có thể ghi đè dữ liệu mới trước khi quá trình index mới hoàn tất. Cần xác định ID cho từng generation và cơ chế chuyển đổi.

## 10. Xóa chunk cũ khi tài liệu bị sửa hoặc rút lại

Chỉ thêm chunk mới không đủ để cập nhật một tài liệu. Khi nội dung bị xóa, chunk tương ứng phải biến mất khỏi kết quả tìm kiếm. Nếu không, người dùng có thể nhận hướng dẫn đã bị gỡ hoặc nội dung trái với phiên bản hiện hành.

Với `VectorStore`, thao tác xóa thường dùng ID document theo hợp đồng implementation. Ví dụ minh họa:

```java
vectorStore.delete(List.of("chunk-id-obsolete-01", "chunk-id-obsolete-02"));
```

Hãy kiểm tra ID thực tế và semantics của adapter. Một số backend hỗ trợ xóa theo ID, filter hoặc namespace; cách xử lý có thể khác nhau. Không xóa theo filter rộng nếu điều kiện có thể khớp dữ liệu của tenant hoặc nguồn khác.

Với tài liệu bị rút khỏi xuất bản, có thể:

- Xóa vector nếu dữ liệu không còn được phép truy xuất.
- Đổi metadata `status` sang `ARCHIVED` hoặc `INACTIVE` nếu cần giữ dữ liệu cho audit nhưng loại khỏi truy vấn thông thường.
- Dùng tombstone trong trạng thái ingestion để bảo đảm lần đồng bộ sau không đưa nội dung cũ trở lại.

Nếu yêu cầu xóa dữ liệu theo chính sách lưu giữ hoặc quyền riêng tư, chỉ đánh dấu metadata có thể chưa đủ; cần xóa dữ liệu khỏi vector store, bản sao, cache, snapshot hoặc hệ thống nguồn theo chính sách áp dụng.

## 11. Xử lý cập nhật theo version và generation

Với tài liệu lớn hoặc thay đổi chunking/model, cập nhật trực tiếp từng chunk có thể khiến người dùng nhìn thấy trạng thái pha trộn: một số chunk mới, một số chunk cũ. Một cách an toàn hơn là dùng document version hoặc index generation.

Quy trình có thể gồm:

1. Đọc phiên bản nguồn mới và tạo `documentVersion` mới.
2. Parse, chuẩn hóa và chunk vào generation mới.
3. Tạo embedding cho chunk mới và ghi vào vùng index mới.
4. Kiểm tra số chunk, hash, metadata, dimension và khả năng tìm kiếm.
5. Chuyển trạng thái generation mới thành active.
6. Chỉ sau khi cutover thành công mới xóa hoặc archive generation cũ.

```mermaid
flowchart TD
    A["Generation A đang ACTIVE"] --> B["Nguồn có thay đổi"]
    B --> C["Tạo Generation B"]
    C --> D["Parse, chunk và so sánh fingerprint"]
    D --> E["Metadata update hoặc re-embed"]
    E --> F["Kiểm tra B: dữ liệu, quyền, retrieval"]
    F --> G{"Đạt yêu cầu?"}
    G -- "Không" --> H["Giữ A, sửa hoặc hủy B"]
    G -- "Có" --> I["Chuyển active sang B"]
    I --> J["Giữ A trong thời gian rollback"]
    J --> K["Dọn A theo chính sách"]
```

Generation có thể được biểu diễn bằng bảng riêng, collection riêng hoặc metadata `generationId` kết hợp filter. Nếu dùng chung bảng, phải bảo đảm mọi truy vấn luôn lọc đúng generation active và không bỏ qua điều kiện tenant/authorization.

## 12. Idempotency và xử lý retry

Ingestion có thể bị chạy lại do timeout, worker restart hoặc nhận cùng một event nhiều lần. Một pipeline idempotent cho cùng một source version và cấu hình phải tạo ra cùng kết quả logic, không tích lũy duplicate.

Các nguyên tắc:

- Dùng ID ổn định cho document/chunk hoặc generation.
- Lưu `sourceVersion`, `contentHash` và `embeddingConfigHash`.
- Chỉ đánh dấu `INDEXED` sau khi ghi vector và trạng thái quản lý đã xác nhận.
- Nếu thao tác ghi thất bại giữa chừng, retry phải nhận diện được chunk đã thành công và chunk chưa hoàn tất.
- Xóa chunk cũ theo danh sách ID thuộc đúng source/generation.
- Ghi nhận `ingestionRunId` để truy vết lần xử lý.

Embedding provider và database thường không nằm trong cùng một transaction. Có thể xảy ra trường hợp provider tạo embedding thành công nhưng insert database thất bại. Retry có thể gọi model lại; vì vậy cần batch hợp lý, checkpoint và cơ chế upsert/idempotency. Không giả định toàn bộ pipeline là một transaction nguyên tử.

## 13. Bảo đảm metadata và quyền truy cập luôn mới

Metadata như `tenantId`, `visibility`, `accessScope` và `status` có thể quyết định người dùng có được nhìn thấy document hay không. Thay đổi quyền cần được đồng bộ kịp thời.

Ví dụ, tài liệu chuyển từ `INTERNAL` sang `RESTRICTED`. Nếu text và vector không đổi, không cần re-embed, nhưng metadata filter phải được cập nhật trước khi tài liệu được tìm thấy theo chính sách mới. Nếu metadata cũ còn tồn tại, người dùng có thể tiếp tục thấy kết quả đã bị thu hồi quyền.

Các quy tắc cần tuân thủ:

- Lấy tenant và quyền từ nguồn đáng tin cậy, không tin metadata do client tự gửi.
- Đồng bộ metadata phân quyền với nguồn có thẩm quyền.
- Với thay đổi thu hẹp quyền, áp dụng ngay hoặc fail closed trong thời gian đồng bộ.
- Kiểm tra filter trên mọi query path, kể cả fallback, reranking và cache.
- Không coi metadata filter là lớp authorization duy nhất; tầng nghiệp vụ vẫn phải kiểm tra quyền.
- Khi quyền thay đổi, vô hiệu hóa cache kết quả hoặc cache query có thể chứa document đã mất quyền.

Metadata-only update có thể không cần embedding nhưng vẫn là thay đổi quan trọng về bảo mật và phải có SLA đồng bộ riêng.

## 14. Khi đổi embedding model: tái lập chỉ mục có kiểm soát

Đổi model hoặc revision có thể làm vector của cùng một đoạn text thay đổi đáng kể. Không nên cập nhật model cấu hình cho query ngay lập tức nếu document vector vẫn được tạo bởi model cũ.

Một quy trình migration model:

1. Chọn model mới và xác nhận dimension, giới hạn input, ngôn ngữ và chi phí.
2. Tạo index generation mới với schema phù hợp.
3. Chạy lại pipeline trên corpus snapshot đã cố định.
4. Ghi model ID/revision và config fingerprint vào trạng thái ingest.
5. Chạy evaluation set so sánh model mới với baseline.
6. Kiểm tra metadata filter, quyền truy cập, latency và chi phí.
7. Chuyển cả document embedding và query embedding sang model mới cùng thời điểm cutover.
8. Giữ index cũ để rollback trong thời gian quy định.
9. Xóa index cũ sau khi xác nhận ổn định và hết thời gian rollback.

Không trộn vector của model cũ và model mới trong cùng một tập tìm kiếm nếu chưa có cơ chế tương thích được chứng minh. Dimension giống nhau không bảo đảm hai embedding space tương thích.

## 15. Ví dụ orchestration quyết định hành động cập nhật

Có thể mô hình hóa quyết định bằng một service ứng dụng. Các interface trạng thái và metadata updater dưới đây là thành phần do dự án định nghĩa; `VectorStore` là abstraction Spring AI.

```java
enum UpdateAction {
    SKIP,
    METADATA_ONLY,
    RE_EMBED
}

record StoredChunkState(
        String chunkId,
        String contentHash,
        String metadataHash,
        String embeddingConfigHash,
        boolean active) {}

record IncomingChunk(
        String chunkId,
        String contentHash,
        String metadataHash,
        String embeddingConfigHash) {}

class ChunkChangePlanner {

    UpdateAction decide(
            StoredChunkState oldState,
            IncomingChunk incoming) {

        if (oldState == null) {
            return UpdateAction.RE_EMBED;
        }

        if (!oldState.contentHash().equals(incoming.contentHash())
                || !oldState.embeddingConfigHash()
                        .equals(incoming.embeddingConfigHash())) {
            return UpdateAction.RE_EMBED;
        }

        if (!oldState.metadataHash().equals(incoming.metadataHash())) {
            return UpdateAction.METADATA_ONLY;
        }

        return UpdateAction.SKIP;
    }
}
```

Ví dụ chưa thể xử lý `DELETE` vì trường hợp đó được xác định khi một chunk cũ không còn trong tập chunk mới. Service orchestration cần so sánh cả hai tập và lập danh sách xóa riêng. Trong production, cũng cần xử lý null fingerprint, phiên bản schema cũ, lỗi đọc trạng thái và thay đổi ID khi chunking.

Luồng điều phối tổng quát:

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

for (IncomingChunk chunk : incomingChunks) {
    StoredChunkState old = stateRepository.find(chunk.chunkId());
    UpdateAction action = planner.decide(old, chunk);

    switch (action) {
        case SKIP -> metrics.increment("ingestion.skipped");
        case METADATA_ONLY -> metadataUpdater.update(chunk);
        case RE_EMBED -> embeddingWriter.upsert(chunk);
    }
}
```

`stateRepository`, `metadataUpdater` và `embeddingWriter` là abstraction do ứng dụng định nghĩa để tách cập nhật trạng thái, metadata và embedding. `embeddingWriter` có thể chuyển chunk thành `Document` rồi gọi `VectorStore.add(...)`; khi đó vector store sẽ tạo embedding theo model đã cấu hình. Hãy xác minh ID/upsert semantics của implementation để tránh duplicate hoặc tạo embedding lại ngoài dự kiến.

Việc xóa được xác định bằng cách so sánh tập ID cũ và mới, sau đó xóa các chunk cũ không còn xuất hiện:

```java
Set<String> currentIds = incomingChunks.stream()
        .map(IncomingChunk::chunkId)
        .collect(Collectors.toSet());

for (StoredChunkState old : oldChunks) {
    if (!currentIds.contains(old.chunkId())) {
        vectorStore.delete(List.of(old.chunkId()));
        stateRepository.markDeleted(old.chunkId());
    }
}
```

Đoạn mã xóa là minh họa orchestration; `oldChunks`, `stateRepository` và kiểu trả về repository thuộc ứng dụng. Với số lượng lớn, nên gom ID thành batch thay vì xóa từng chunk một. Các fingerprint trong ví dụ được giả định đã được chuẩn hóa và không null; code production cần xử lý dữ liệu trạng thái cũ hoặc thiếu hash rõ ràng.

## 16. Theo dõi vòng đời dữ liệu

Để vận hành hiệu quả, cần đo không chỉ số document được ingest mà còn số document được bỏ qua, cập nhật metadata và re-embed.

Các metric hữu ích:

- Số nguồn được kiểm tra và số nguồn có thay đổi.
- Số document/chunk mới, không đổi, thay metadata, re-embed và bị xóa.
- Tỷ lệ chunk có `contentHash` thay đổi so với tổng chunk.
- Số embedding request, token và chi phí theo model.
- Thời gian parse, chunk, embedding và database write.
- Số lần retry, lỗi provider, lỗi database và số batch chưa hoàn tất.
- Số chunk stale hoặc generation chưa được dọn.
- Độ trễ đồng bộ metadata quyền truy cập.

Log nên chứa `sourceId`, `documentVersion`, `chunkId`, `ingestionRunId` và action đã chọn. Tránh ghi toàn bộ nội dung hoặc dữ liệu nhạy cảm vào log.

## 17. Kiểm thử quy tắc cập nhật

Nên kiểm thử các trường hợp phân biệt metadata-only với content change:

| Tình huống | Kết quả mong đợi |
|---|---|
| Nội dung và metadata không đổi | Skip, không gọi embedding |
| Chỉ đổi `status` | Metadata update, không gọi embedding |
| Chỉ đổi `visibility` | Cập nhật quyền/filter metadata ngay, không re-embed nếu field không nằm trong embedding text |
| Text của một chunk đổi | Re-embed chunk đó |
| Chunk mới xuất hiện | Tạo embedding và insert |
| Chunk cũ biến mất | Delete hoặc tombstone đúng ID |
| Đổi chunking config | So sánh tập chunk mới/cũ, tạo và xóa phần chênh lệch |
| Đổi model revision | Re-embed toàn bộ phạm vi index generation mới |
| Provider lỗi giữa batch | Retry có checkpoint, không tạo duplicate |
| Metadata update thất bại | Không đánh dấu version mới hoàn tất; quyền phải fail closed nếu liên quan |

Có thể mock `EmbeddingModel` hoặc writer trong unit test để xác nhận số lần gọi. Integration test nên dùng vector store test/PGvector riêng để xác minh vector, metadata và kết quả filter thực tế. Khi đánh giá thay đổi model hoặc chunking, chạy lại evaluation set đã version hóa.

## 18. Những lỗi thường gặp

- **Dùng một hash cho cả nội dung và metadata:** metadata đổi làm hệ thống re-embed không cần thiết.
- **Chỉ dựa vào timestamp:** bỏ sót thay đổi hoặc xử lý lại file không đổi.
- **Gọi `VectorStore.add` cho metadata-only update:** có thể tạo embedding mới dù text không đổi.
- **Không cập nhật metadata phân quyền kịp thời:** document đã bị thu hồi quyền vẫn xuất hiện trong kết quả.
- **Chỉ insert chunk mới:** chunk cũ bị xóa khỏi nguồn vẫn tồn tại trong vector store.
- **Dùng ID ngẫu nhiên mỗi lần ingest:** tạo duplicate thay vì cập nhật bản ghi cũ.
- **Giữ chunk index làm ID duy nhất khi ranh giới thay đổi:** nội dung có thể bị gán nhầm ID và trạng thái cũ.
- **Đổi model chỉ ở query path:** query vector không tương thích với document vector hiện tại.
- **Đổi dimension nhưng giữ schema cũ:** thao tác ghi hoặc tìm kiếm thất bại.
- **Không có generation/rollback:** một lần reindex lỗi có thể làm gián đoạn toàn bộ truy xuất.
- **Không lưu config fingerprint:** khó xác định vector được tạo từ model và pipeline nào.

## 19. Quy trình triển khai đề xuất

1. Lưu trạng thái nguồn, nội dung trích xuất, metadata và cấu hình embedding riêng biệt.
2. Tạo fingerprint ổn định cho nguồn, text, metadata, chunking và embedding configuration.
3. Parse/chunk nguồn mới và so sánh với trạng thái đã index.
4. Bỏ qua chunk không thay đổi.
5. Cập nhật metadata qua API riêng hoặc repository phù hợp khi text không đổi.
6. Re-embed chunk có nội dung hoặc embedding configuration thay đổi.
7. Xóa/tombstone chunk cũ không còn thuộc tài liệu hiện hành.
8. Lưu trạng thái sau khi thao tác ghi đã được xác nhận.
9. Với thay đổi model hoặc cấu trúc lớn, tạo generation mới và cutover sau khi đánh giá.
10. Theo dõi số embedding tiết kiệm được, stale chunk, lỗi đồng bộ và chất lượng retrieval.

Quản lý vòng đời dữ liệu tốt giúp vector store phản ánh đúng phiên bản tài liệu và metadata hiện hành. Trong Spring AI, hãy dùng `Document` để mang text cùng metadata, `EmbeddingModel` để tạo vector khi embedding input thay đổi và `VectorStore` để lưu/truy xuất. Tách fingerprint nội dung khỏi metadata, dùng ID ổn định, cập nhật metadata theo đường riêng khi có thể và chỉ re-embed đúng phần cần thiết. Khi đổi model hoặc chunking trên quy mô lớn, hãy tạo generation mới, đánh giá rồi chuyển đổi có kiểm soát để giữ chất lượng retrieval và khả năng rollback.

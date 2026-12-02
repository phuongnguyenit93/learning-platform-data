# Phát hiện nguồn thay đổi bằng định danh, dấu thời gian và hàm băm nội dung

Một hệ thống RAG thường nạp lại tài liệu theo lịch hoặc khi nguồn phát sinh sự kiện cập nhật. Nếu mỗi lần chạy đều đọc, chia chunk và tạo embedding cho toàn bộ corpus, chi phí embedding, thời gian ingestion và tải lên vector store sẽ tăng nhanh. Ngược lại, nếu chỉ dựa vào thời gian sửa đổi của file, hệ thống có thể bỏ sót nội dung đã đổi hoặc tạo embedding lại không cần thiết.

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, phát hiện thay đổi cần kết hợp ba tín hiệu: định danh ổn định để biết đang theo dõi nguồn nào, dấu thời gian/phiên bản để biết nguồn tự khai báo đã thay đổi ra sao, và hàm băm nội dung để xác nhận dữ liệu thực tế có khác hay không. Khi kết hợp với fingerprint của parser, chunker và embedding model, ứng dụng có thể quyết định chính xác phần nào cần đọc lại, chia lại, embedding lại, cập nhật metadata hoặc xóa khỏi `VectorStore`.

## 1. Vì sao cần phát hiện thay đổi trước khi tạo embedding?

Embedding là bước tốn chi phí hơn so với so sánh metadata hoặc tính SHA-256 trên nội dung đã tải về. Với một corpus có hàng trăm nghìn chunk, việc embedding lại toàn bộ chỉ vì một file thay đổi sẽ làm tăng chi phí API, thời gian xử lý và tải ghi lên vector database.

Một pipeline incremental cần trả lời các câu hỏi:

- Đây có phải cùng một tài liệu nguồn mà hệ thống đã biết không?
- Nguồn có revision, ETag hoặc thời gian sửa đổi mới không?
- Byte gốc có thay đổi không, hay chỉ metadata nguồn thay đổi?
- Nội dung sau khi parse có thay đổi không?
- Quy tắc chunking hoặc embedding profile có đổi không?
- Những chunk nào còn hiệu lực, chunk nào cần thêm, thay thế hoặc xóa?

Không có một tín hiệu đơn lẻ nào trả lời được tất cả câu hỏi trên. ID cho biết danh tính; timestamp và revision hỗ trợ phát hiện nhanh; content hash xác nhận nội dung; chunker/embedding fingerprint xác định kết quả xử lý có còn tương thích hay không.

## 2. Phân biệt định danh nguồn với đường dẫn nguồn

`sourceId` là định danh logic ổn định của tài liệu trong hệ thống ingestion. `sourceUri` là vị trí hiện tại để tải hoặc mở tài liệu. Hai trường này có mục đích khác nhau.

Ví dụ:

| Trường | Giá trị ví dụ | Vai trò |
|---|---|---|
| `sourceId` | `hr-leave-policy-001` | Định danh logic không đổi khi file di chuyển |
| `sourceUri` | `s3://company-docs/hr/leave-policy.pdf` | Địa chỉ tải nội dung hiện tại |
| `sourceRevision` | `rev-42` | Revision do hệ thống nguồn cung cấp |
| `sourceModifiedAt` | `2026-11-27T09:30:00Z` | Thời gian nguồn báo nội dung được sửa |
| `observedAt` | `2026-11-28T02:00:00Z` | Thời điểm ingestion kiểm tra nguồn |

Không nên tạo `sourceId` chỉ từ URL nếu URL có thể đổi khi đổi tên file, chuyển bucket hoặc di chuyển tài liệu. Khi URL thay đổi nhưng tài liệu vẫn là cùng một thực thể, hệ thống nên giữ `sourceId` và cập nhật `sourceUri`.

Ngược lại, hai tài liệu khác nhau không được dùng chung `sourceId`, dù chúng có cùng tên file hoặc cùng nội dung. Nếu hai nguồn độc lập trỏ đến một bản sao nội dung, có thể dùng thêm `contentHash` để phát hiện trùng lặp nhưng vẫn giữ riêng danh tính và quyền truy cập của từng nguồn.

## 3. Timestamp, revision và ETag là tín hiệu phát hiện nhanh

Nguồn dữ liệu có thể cung cấp nhiều loại thông tin phiên bản:

- **Revision/version:** số phiên bản hoặc mã revision do hệ thống nguồn quản lý.
- **Last-Modified/updatedAt:** thời điểm nguồn báo lần cập nhật gần nhất.
- **ETag:** validator đại diện cho một phiên bản tài nguyên trong HTTP hoặc storage API.
- **ObservedAt:** thời điểm ứng dụng ingestion nhìn thấy trạng thái nguồn.

Ví dụ với HTTP, client có thể gửi `If-None-Match` cùng ETag đã lưu. Nếu server trả `304 Not Modified`, ứng dụng có thể bỏ qua bước tải và xử lý nội dung. Nếu server trả nội dung mới cùng ETag mới, ứng dụng tải về rồi tính hash để xác minh.

Timestamp hữu ích để ưu tiên nguồn cần kiểm tra, nhưng không nên là bằng chứng duy nhất rằng nội dung không đổi:

- Một số file system chỉ lưu thời gian sửa đổi với độ chính xác đến giây.
- File có thể được copy hoặc restore và giữ lại timestamp cũ.
- Đồng hồ giữa hệ thống nguồn và ingestion có thể lệch.
- Nội dung có thể đổi nhưng hệ thống nguồn không cập nhật metadata đúng cách.
- Timestamp có thể thay đổi do thao tác lưu lại dù nội dung không đổi.

Do đó, dùng revision hoặc ETag làm tín hiệu tối ưu đường tải; dùng content hash để xác nhận nội dung đã tải. `observedAt` phải do ingestion tự ghi và không được nhầm với `sourceModifiedAt`.

## 4. Dùng SHA-256 để nhận diện nội dung

SHA-256 là hàm băm mật mã tạo digest có kích thước cố định 256 bit từ đầu vào bất kỳ. Với cùng byte đầu vào, digest sẽ giống nhau; thay đổi một phần nội dung thường tạo digest khác. Có thể dùng SHA-256 để phát hiện nguồn hoặc chunk đã thay đổi mà không cần so sánh toàn bộ chuỗi văn bản trong database.

Nên phân biệt ít nhất ba loại hash:

| Hash | Dữ liệu đầu vào | Mục đích |
|---|---|---|
| `rawContentHash` | Byte gốc tải từ nguồn | Phát hiện file/object thực tế có thay đổi |
| `extractedTextHash` | Văn bản sau parse và chuẩn hóa | Phát hiện nội dung có ý nghĩa đối với embedding thay đổi |
| `chunkHash` | Text của từng chunk sau chunking | Xác định chunk nào thực sự cần embedding lại |

Có thể bổ sung `metadataHash` để phát hiện thay đổi thuộc tính nguồn như tenant, ACL, trạng thái xuất bản hoặc ngày hiệu lực. Không gộp tất cả field metadata vào content hash nếu muốn phân biệt cập nhật metadata với cập nhật nội dung.

### Tính SHA-256 cho byte nguồn trong Java

`MessageDigest` trong Java cung cấp API cho các hàm băm như SHA-256. Với file lớn, nên đọc theo buffer thay vì nạp toàn bộ byte vào bộ nhớ:

```java
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class ContentHasher {

    private ContentHasher() {}

    public static String sha256(InputStream input)
            throws IOException, NoSuchAlgorithmException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] buffer = new byte[8192];
        int bytesRead;

        while ((bytesRead = input.read(buffer)) != -1) {
            digest.update(buffer, 0, bytesRead);
        }

        return HexFormat.of().formatHex(digest.digest());
    }
}
```

Hàm trên trả về chuỗi hex 64 ký tự. `InputStream` được quản lý bởi caller; nếu mở file trực tiếp, hãy dùng try-with-resources để đóng stream sau khi tính hash.

### Tính hash cho văn bản đã trích xuất

Hash byte gốc và hash text đã parse có thể khác nhau về mục đích. Ví dụ, file PDF có thể đổi metadata nội bộ hoặc cách nén nhưng phần text trích xuất không đổi. Nếu chỉ quan tâm embedding, `extractedTextHash` giúp tránh embedding lại khi text đầu ra của parser vẫn giống nhau.

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public static String hashExtractedText(String text)
        throws NoSuchAlgorithmException {
    String canonicalText = Normalizer.normalize(text, Normalizer.Form.NFC)
        .replace("\r\n", "\n")
        .replace('\r', '\n');

    byte[] bytes = canonicalText.getBytes(StandardCharsets.UTF_8);
    byte[] hash = MessageDigest.getInstance("SHA-256").digest(bytes);
    return HexFormat.of().formatHex(hash);
}
```

Chuẩn hóa phải được định nghĩa rõ và giữ ổn định theo phiên bản. Ví dụ trên chỉ chuẩn hóa Unicode NFC và line ending; nó không tự xóa dấu câu, đổi chữ hoa/thường hoặc gộp khoảng trắng. Không nên loại bỏ thông tin có thể ảnh hưởng ý nghĩa, đặc biệt với code, bảng và tài liệu pháp lý. Nếu thay đổi quy tắc canonicalization, hãy tăng phiên bản fingerprint tương ứng.

## 5. Fingerprint của parser, chunker và embedding model

Nội dung không đổi chưa chắc vector hiện tại còn phù hợp. Kết quả xử lý còn phụ thuộc cấu hình parser, chunker và embedding model.

Nên lưu các fingerprint riêng:

| Fingerprint | Thành phần nên bao gồm | Khi thay đổi thì |
|---|---|---|
| `parserFingerprint` | Parser name/version, OCR version, extraction options, normalization version | Có thể cần parse lại nguồn |
| `chunkerFingerprint` | Chunker name/version, size, overlap, separator, heading/table/code rules | Cần chia chunk lại và đối soát chunk cũ |
| `embeddingFingerprint` | Provider, model ID/version, dimensions, input formatting, normalization | Cần tạo embedding mới cho các chunk liên quan |
| `metadataSchemaVersion` | Tên field, kiểu dữ liệu và quy tắc metadata | Có thể cần cập nhật metadata hoặc index/filter |

Ví dụ `embeddingFingerprint` có thể được tính từ chuỗi cấu hình canonical:

```text
provider=openai
model=text-embedding-model-x
modelRevision=2026-10
dimensions=1536
inputTemplate=plain-text-v2
```

Sau đó hash chuỗi canonical này thành fingerprint. Không chỉ lưu tên model nếu provider có thể cập nhật model phía sau mà không đổi tên; hãy lưu revision hoặc ngày snapshot nếu nhà cung cấp cung cấp.

## 6. Quyết định có cần xử lý lại hay không

Kết hợp identity, timestamp, revision, hash và fingerprint để phân loại thay đổi:

| Điều kiện | Phân loại | Hành động |
|---|---|---|
| `sourceId` chưa tồn tại | Nguồn mới | Tải, parse, chunk, embed và ghi mới |
| Revision/ETag và raw hash không đổi | Không thay đổi | Bỏ qua xử lý nội dung; cập nhật `observedAt` nếu cần |
| Raw hash đổi nhưng extracted text hash không đổi | Thay đổi biểu diễn nguồn | Cập nhật raw hash/timestamp; không cần embed lại text |
| Extracted text hash đổi | Nội dung thay đổi | Chunk lại, so sánh chunk hash và chỉ embed chunk khác |
| Metadata hash đổi, content hash không đổi | Thay đổi metadata | Cập nhật metadata/ACL theo khả năng backend; không tạo embedding mới |
| Chunker fingerprint đổi | Quy tắc chia thay đổi | Chia lại toàn bộ nguồn và đối soát chunk ID |
| Embedding fingerprint đổi | Không gian vector thay đổi | Re-embed toàn bộ chunk thuộc profile mới |
| Nguồn bị xóa hoặc mất quyền truy cập | Nguồn không còn hợp lệ | Tombstone, ngừng phục vụ và xóa các chunk liên quan |

Timestamp có thể giúp bỏ qua việc tải nếu nguồn hỗ trợ conditional request đáng tin cậy. Nhưng khi đã tải nội dung mới, hash là cách xác nhận dữ liệu thực sự thay đổi. Không dùng timestamp mới đơn lẻ để kết luận phải embedding lại.

## 7. Manifest là sổ theo dõi trạng thái nguồn

Không nên dùng vector store làm nơi duy nhất quản lý trạng thái ingestion. Vector store tối ưu cho lưu vector và tìm kiếm; pipeline cần một manifest hoặc source catalog riêng để ghi nhận revision, hash, fingerprint, generation và trạng thái xử lý.

Ví dụ schema quan hệ tối giản:

```sql
CREATE TABLE source_manifest (
    source_id text PRIMARY KEY,
    source_uri text NOT NULL,
    source_revision text,
    source_modified_at timestamptz,
    observed_at timestamptz NOT NULL,
    raw_content_hash char(64),
    extracted_text_hash char(64),
    parser_fingerprint char(64),
    chunker_fingerprint char(64),
    embedding_fingerprint char(64),
    metadata_schema_version text,
    metadata_hash char(64),
    active_generation_id text,
    status text NOT NULL,
    last_error text
);

CREATE TABLE chunk_manifest (
    source_id text NOT NULL REFERENCES source_manifest(source_id),
    generation_id text NOT NULL,
    chunk_key text NOT NULL,
    chunk_id text NOT NULL,
    chunk_hash char(64) NOT NULL,
    chunk_ordinal integer NOT NULL,
    status text NOT NULL,
    PRIMARY KEY (source_id, generation_id, chunk_key),
    UNIQUE (generation_id, chunk_id)
);
```

`source_manifest` lưu trạng thái tổng thể của nguồn; `chunk_manifest` lưu danh sách chunk của từng generation. Có thể mở rộng schema để ghi số lần retry, lease owner, ingestion job ID, model profile hoặc thời điểm xóa. Manifest nên nằm trong database giao dịch của ứng dụng để có thể cập nhật trạng thái và khóa cạnh tranh một cách đáng tin cậy.

Khi ghi manifest, PostgreSQL hỗ trợ `INSERT ... ON CONFLICT DO UPDATE` để tạo mới hoặc cập nhật bản ghi theo khóa duy nhất. Đây là thao tác upsert nguyên tử ở mức một câu lệnh khi dùng unique constraint phù hợp; nó không làm cho cả pipeline gồm tải nguồn, embedding và ghi vector trở thành một transaction duy nhất.

## 8. Tạo ID ổn định cho chunk

ID của chunk cần giữ ổn định qua các lần chạy nếu chunk vẫn đại diện cho cùng một đơn vị nội dung. Có thể xây dựng `chunkKey` từ `sourceId` và một anchor logic như heading path, page range hoặc ID block do parser cung cấp. `chunkKey` là danh tính logic của đoạn; `chunkId` là ID vật lý mà vector store dùng để định danh một document.

Nếu chỉ ghi đè tại chỗ, `chunkId` có thể được tạo trực tiếp từ `chunkKey`. Nếu dùng generation cutover và cần giữ cả bản cũ lẫn bản mới cùng lúc, ID vật lý phải bao gồm `generationId`, nếu không hai phiên bản sẽ đụng cùng ID trong vector store.

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

String chunkKey = sourceId + "|" + headingPath + "|" + blockId;

// Dùng key này nếu cập nhật tại chỗ, không giữ hai generation song song.
String stableChunkId = UUID.nameUUIDFromBytes(
    chunkKey.getBytes(StandardCharsets.UTF_8)
).toString();

// Dùng ID riêng theo generation nếu cần blue-green cutover.
String generationScopedKey = chunkKey + "|generation=" + generationId;
String generationChunkId = UUID.nameUUIDFromBytes(
    generationScopedKey.getBytes(StandardCharsets.UTF_8)
).toString();
```

Với PGvector mặc định dùng UUID cho cột ID, UUID xác định từ khóa ổn định giúp cùng một chunk trong cùng generation có cùng ID qua nhiều lần ingestion. Nếu backend hỗ trợ ID dạng text, có thể dùng trực tiếp `chunkKey` hoặc hash của key. Kiểu ID phải tương thích với vector store đang sử dụng.

Không nên chỉ dùng `chunkHash` làm ID nếu muốn cập nhật cùng một chunk. Khi nội dung đổi, hash đổi và ID mới sẽ được tạo, khiến chunk cũ vẫn tồn tại nếu không có bước đối soát xóa. Nên tách:

- `chunkId`/`chunkKey`: danh tính logic của vị trí nội dung.
- `chunkHash`: fingerprint nội dung hiện tại tại vị trí đó.

Trong manifest, giữ `chunkKey` ổn định giữa các generation và lưu `chunkId` vật lý riêng cho từng generation. Vì vậy schema ví dụ dùng unique constraint `(generation_id, chunk_id)`; ID của vector store phải duy nhất trong index và có thể được tạo từ `sourceId + generationId + chunkKey`.

Nếu chunker chia theo ordinal, `sourceId + chunkerVersion + ordinal` là cách đơn giản nhưng có thể gây thay đổi ID dây chuyền khi thêm nội dung ở đầu tài liệu. Anchor theo heading, block ID hoặc page/section ổn định thường giúp giữ ID tốt hơn. Khi quy tắc chunking thay đổi lớn, hãy tạo generation mới thay vì cố giữ ID cũ bằng mọi giá.

## 9. So sánh hash ở cấp chunk để giảm embedding

Sau khi phát hiện `extractedTextHash` thay đổi, không nhất thiết mọi chunk đều cần embedding lại. Có thể chia lại tài liệu rồi so sánh `chunkHash` theo `chunkKey`:

1. Chunk key còn tồn tại và hash không đổi: giữ vector hiện tại.
2. Chunk key còn tồn tại nhưng hash đổi: tạo embedding mới và thay nội dung/vector theo chiến lược cập nhật.
3. Chunk key mới: tạo embedding và ghi mới.
4. Chunk key không còn trong manifest mới: đánh dấu stale và xóa sau khi generation mới được xác minh.

Ví dụ:

| Chunk key | Hash cũ | Hash mới | Quyết định |
|---|---|---|---|
| `policy/eligibility` | `a91...` | `a91...` | Không embed lại |
| `policy/approval` | `b42...` | `c77...` | Embed lại |
| `policy/payment` | — | `d13...` | Thêm mới |
| `policy/legacy-note` | `e21...` | — | Xóa sau cutover |

Kết quả là một thay đổi nhỏ trong tài liệu chỉ làm phát sinh embedding cho những chunk thực sự khác, nếu parser và chunker giữ được ranh giới ổn định.

## 10. Metadata-only update và content update

Thay đổi nội dung và thay đổi metadata cần được xử lý riêng:

- Nếu `contentHash` không đổi nhưng `tenantId`, `visibility`, `status` hoặc ACL thay đổi, vector không cần tính lại.
- Nếu text thay đổi, cần tạo embedding mới cho chunk bị thay đổi.
- Nếu `sourceUri` thay đổi nhưng `sourceId` và nội dung không đổi, chỉ cập nhật provenance.
- Nếu `sourceModifiedAt` đổi nhưng hash không đổi, cập nhật timestamp trong manifest và có thể metadata document.

Spring AI `VectorStore` có `add`, `delete` và trong các phiên bản hiện hành có `upsert` cho `EmbeddedDocument` với vector do caller cung cấp. `add(List<Document>)` thường tự tạo embedding, còn `upsert` ghi vector đã được cung cấp và replace-by-ID trên các backend hỗ trợ. Hành vi `add` khi ID trùng phụ thuộc implementation; không giả định mọi backend đều upsert.

Nếu chỉ cập nhật metadata mà backend không có API update metadata riêng, ứng dụng có thể cần đọc/ghi lại bản ghi theo ID hoặc dùng native client. Nếu thay đổi content và cần embedding mới, có thể xóa ID cũ rồi `add` document mới, hoặc tự tạo embedding rồi dùng `upsert` nếu backend hỗ trợ. Hai thao tác delete/add không mặc nhiên nguyên tử; cần kế hoạch tránh khoảng trống truy xuất.

## 11. Thay thế generation để tránh trạng thái nửa cũ, nửa mới

Với tài liệu có nhiều chunk, xóa bản cũ rồi ghi bản mới có thể khiến truy vấn không tìm thấy tài liệu trong khoảng thời gian ingestion. Ghi đè từng chunk cũng có thể tạo trạng thái một phần nếu batch lỗi.

Một cách an toàn hơn là dùng generation:

1. Đọc `activeGenerationId` hiện tại của source.
2. Tạo `newGenerationId` và ghi toàn bộ chunk mới với metadata generation mới.
3. Xác minh số lượng chunk, hash, metadata và một số truy vấn mẫu.
4. Trong một transaction của source catalog, đổi active pointer sang generation mới nếu source revision vẫn là revision đã xử lý.
5. Truy vấn luôn filter theo active generation.
6. Xóa generation cũ sau thời gian retention hoặc sau khi chắc chắn không còn request dùng nó.

```mermaid
flowchart TD
    A[Đọc source revision và active generation] --> B[Tải, hash, parse, chunk]
    B --> C[So sánh chunk hash]
    C --> D[Ghi generation mới]
    D --> E[Xác minh count, metadata và retrieval]
    E --> F{Source revision vẫn hiện hành?}
    F -->|Có| G[Đổi active generation]
    F -->|Không| H[Hủy generation mới / retry]
    G --> I[Truy vấn chỉ đọc active generation]
    I --> J[Cleanup generation cũ]
```

Metadata `generationId` phải được thêm vào mọi chunk. Khi tìm kiếm, ứng dụng lấy active generation từ manifest và kết hợp filter này với tenant/ACL. Không để client tự gửi generation ID tùy ý.

Ví dụ tạo `Document` có ID theo generation và lưu fingerprint trong metadata:

```java
import java.util.List;
import java.util.Map;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

Document chunk = new Document(
    generationChunkId,
    chunkText,
    Map.of(
        "sourceId", sourceId,
        "sourceRevision", sourceRevision,
        "generationId", generationId,
        "chunkKey", chunkKey,
        "chunkHash", chunkHash,
        "chunkerFingerprint", chunkerFingerprint,
        "embeddingFingerprint", embeddingFingerprint
    )
);

// add() yêu cầu store tạo embedding từ text.
vectorStore.add(List.of(chunk));
```

Sau khi generation mới được xác minh và active pointer đã chuyển, lấy danh sách `chunkId` của generation cũ từ manifest rồi xóa theo ID:

```java
vectorStore.delete(staleChunkIds);
```

Ví dụ giả định `staleChunkIds` chỉ chứa ID thuộc đúng source và generation cần dọn. Không tạo danh sách xóa bằng filter rộng nếu index dùng chung cho nhiều nguồn hoặc tenant.

Generation cutover cần thêm dung lượng tạm thời vì bản cũ và mới cùng tồn tại. Đổi lại, ứng dụng có thể xác minh bản mới trước khi công bố và rollback bằng cách chuyển active pointer về generation trước nếu có lỗi.

## 12. Xử lý nguồn bị xóa hoặc mất quyền truy cập

Nếu nguồn không còn tồn tại, không nên lập tức coi một lần lỗi HTTP hoặc timeout là sự kiện xóa. Hãy phân biệt:

- `404` xác nhận nguồn không tồn tại theo hợp đồng của hệ thống nguồn.
- `403` hoặc thay đổi ACL có thể có nghĩa ứng dụng không còn quyền đọc.
- Timeout, DNS hoặc lỗi mạng chỉ cho biết lần kiểm tra thất bại.
- Một lần quét không thấy nguồn có thể do phân trang hoặc lỗi đồng bộ.

Với sự kiện xóa đáng tin cậy, ghi tombstone trong manifest, ngừng đưa source vào truy vấn ngay theo chính sách bảo mật, rồi xóa chunk theo ID. Với thay đổi ACL, cần cập nhật metadata filter hoặc xóa các vector không còn được phép truy cập. Nếu việc xóa vật lý mất thời gian, phải có cơ chế chặn truy xuất trong khoảng chờ; không để nội dung bị thu hồi vẫn xuất hiện trong RAG.

## 13. Retry, batch và xử lý đồng thời

Một batch `VectorStore.add` có thể thất bại sau khi backend đã ghi một phần dữ liệu. Retry cần dựa trên ID ổn định và semantics thực tế của backend. `VectorStore.upsert` trong Spring AI 2.1 thay thế theo ID với các implementation hỗ trợ, nhưng không phải backend nào cũng triển khai; cần kiểm tra trước khi dùng.

Các nguyên tắc vận hành:

- Dùng ingestion job ID và source revision để nhận diện lần chạy.
- Khóa hoặc lease theo `sourceId` để tránh hai worker đồng thời xử lý cùng một nguồn.
- Dùng optimistic check: chỉ publish generation nếu source revision vẫn bằng revision đã xử lý.
- Retry cùng chunk IDs sau lỗi mơ hồ; không tạo ID ngẫu nhiên mới cho mỗi lần retry.
- Ghi trạng thái batch và checkpoint để biết phần nào đã xác minh.
- Giới hạn batch theo token, rate limit và khả năng backend.
- Không đánh dấu manifest `ACTIVE` trước khi vector và metadata được xác minh.

Một state machine đơn giản:

| Trạng thái | Ý nghĩa |
|---|---|
| `DISCOVERED` | Tìm thấy nguồn cần kiểm tra |
| `FETCHED` | Đã tải byte nguồn và lấy metadata |
| `UNCHANGED` | Hash/fingerprint không đổi, không cần xử lý nội dung |
| `PROCESSING` | Đang parse, chunk và ghi vector |
| `VERIFIED` | Đã kiểm tra dữ liệu mới trong vector store |
| `ACTIVE` | Generation mới đã được công bố |
| `FAILED` | Xử lý lỗi, có thể retry |
| `TOMBSTONED` | Nguồn bị xóa hoặc không còn quyền truy cập |
| `PURGED` | Các chunk liên quan đã được xóa |

## 14. Ví dụ phân loại thay đổi trong Java

Có thể tách logic phát hiện thay đổi khỏi phần ghi vector bằng một kiểu kết quả rõ ràng:

```java
public enum ChangeKind {
    NEW_SOURCE,
    UNCHANGED,
    RAW_ONLY_CHANGED,
    METADATA_ONLY_CHANGED,
    CONTENT_CHANGED,
    PARSER_CHANGED,
    CHUNKER_CHANGED,
    EMBEDDING_PROFILE_CHANGED,
    SOURCE_DELETED
}

public record SourceFingerprint(
    String sourceId,
    String sourceRevision,
    String rawContentHash,
    String extractedTextHash,
    String metadataHash,
    String parserFingerprint,
    String chunkerFingerprint,
    String embeddingFingerprint
) {}

public static ChangeKind classify(
        SourceFingerprint previous,
        SourceFingerprint current) {

    if (previous == null) {
        return ChangeKind.NEW_SOURCE;
    }

    if (!previous.embeddingFingerprint().equals(current.embeddingFingerprint())) {
        return ChangeKind.EMBEDDING_PROFILE_CHANGED;
    }

    if (!previous.parserFingerprint().equals(current.parserFingerprint())) {
        return ChangeKind.PARSER_CHANGED;
    }

    if (!previous.chunkerFingerprint().equals(current.chunkerFingerprint())) {
        return ChangeKind.CHUNKER_CHANGED;
    }

    if (!previous.extractedTextHash().equals(current.extractedTextHash())) {
        return ChangeKind.CONTENT_CHANGED;
    }

    if (!previous.metadataHash().equals(current.metadataHash())) {
        return ChangeKind.METADATA_ONLY_CHANGED;
    }

    if (!previous.rawContentHash().equals(current.rawContentHash())) {
        return ChangeKind.RAW_ONLY_CHANGED;
    }

    return ChangeKind.UNCHANGED;
}
```

Đây là ví dụ minh họa thứ tự ưu tiên. Trong code production, cần xử lý null, revision, source deletion và trường hợp fingerprint chưa có ở dữ liệu cũ. Khi parser fingerprint thay đổi, parse lại nguồn trước rồi so sánh extracted text hash; chỉ những chunk thực sự đổi mới cần embedding lại nếu chunker và embedding profile vẫn giữ nguyên.

## 15. Luồng ingestion incremental tổng thể

Một quy trình có thể tổ chức như sau:

1. **Discover:** lấy danh sách source ID và URI từ hệ thống nguồn.
2. **Check version:** đọc revision, ETag và timestamp; dùng conditional request nếu nguồn hỗ trợ.
3. **Fetch:** tải byte nguồn khi cần và tính `rawContentHash`.
4. **Parse:** trích xuất text, chuẩn hóa theo phiên bản parser và tính `extractedTextHash`.
5. **Classify:** so sánh fingerprint với manifest hiện tại để quyết định hành động.
6. **Chunk:** nếu cần, chia nội dung và tính `chunkHash` cho từng chunk.
7. **Diff:** so sánh chunk key/hash để xác định giữ, thêm, thay thế và xóa.
8. **Write:** tạo embedding cho chunk mới/đổi, ghi theo batch với ID ổn định.
9. **Verify:** kiểm tra count, ID, metadata và retrieval mẫu.
10. **Publish:** cập nhật active generation và fingerprint trong manifest.
11. **Cleanup:** xóa chunk/generation cũ sau cutover và retention.
12. **Observe:** ghi metric, lỗi, chi phí embedding, số chunk được bỏ qua và số chunk được cập nhật.

Điểm quan trọng là bước so sánh hash diễn ra trước khi gọi embedding provider. Nếu nguồn không đổi, pipeline không cần tạo vector mới. Nếu chỉ một chunk đổi, các chunk khác có thể giữ nguyên vector.

## 16. Kiểm thử phát hiện thay đổi

Nên có test case cho cả tín hiệu thay đổi và quyết định xử lý:

| Tình huống | Kết quả mong đợi |
|---|---|
| Cùng source ID, revision/hash không đổi | Không parse/chunk/embed lại |
| Timestamp đổi nhưng raw hash không đổi | Cập nhật observed/source timestamp; không embed lại |
| Raw hash đổi, extracted text hash không đổi | Không embed lại; cập nhật provenance |
| Extracted text hash đổi ở một section | Chỉ embed lại chunk có hash đổi |
| Parser fingerprint đổi | Parse lại nguồn, sau đó so sánh extracted text hash |
| Metadata/ACL đổi, content hash không đổi | Cập nhật metadata và kiểm tra quyền truy xuất |
| Chunker fingerprint đổi | Tạo chunk generation mới và đối soát stale chunk |
| Embedding fingerprint đổi | Re-embed tất cả chunk thuộc profile mới |
| Source URI đổi nhưng source ID giữ nguyên | Cập nhật URI; giữ danh tính logic |
| Nguồn bị xóa có xác nhận | Tombstone, chặn truy xuất và purge chunk |
| Timeout giữa batch | Retry bằng ID ổn định, không tạo bản ghi trùng ngoài ý muốn |
| Hai worker xử lý cùng source | Lease/version check ngăn publish kết quả cũ |
| ACL bị thu hồi trong lúc ingestion | Generation mới không được publish nếu authorization không còn hợp lệ |

Đo thêm số lần gọi embedding, token, số chunk unchanged/changed/added/removed, thời gian parse/chunk/embed/write và số lần retry. Những metric này cho thấy hash-based incremental ingestion có thực sự giảm chi phí hay không.

## 17. Lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ so sánh timestamp | Bỏ sót thay đổi hoặc xử lý lại không cần thiết | Dùng revision/ETag làm hint và hash làm xác nhận |
| Dùng URL làm source ID | Di chuyển file làm phát sinh nguồn mới và bản sao vector | Tách source identity khỏi source URI |
| Hash cả metadata vào content hash | Thay đổi ACL làm embedding lại dù text không đổi | Tách content hash và metadata hash |
| Chỉ hash toàn bộ tài liệu | Một thay đổi nhỏ khiến mọi chunk bị embedding lại | Hash từng chunk và diff theo chunk key |
| Dùng chunk hash làm ID duy nhất | Nội dung đổi tạo ID mới, chunk cũ dễ bị bỏ sót | Tách logical chunk ID khỏi content hash |
| Dùng ordinal mà không version chunker | Chèn nội dung đầu file làm ID các chunk sau thay đổi | Dùng structural anchor hoặc generation mới |
| Giả định `add` luôn upsert | Có backend báo duplicate ID hoặc tạo hành vi khác | Kiểm tra semantics; dùng upsert khi backend hỗ trợ |
| Cập nhật từng chunk rồi publish ngay | Truy vấn có thể thấy trạng thái nửa cũ, nửa mới | Ghi generation mới, verify rồi đổi active pointer |
| Xóa khi gặp timeout/404 tạm thời | Có thể xóa nhầm dữ liệu nguồn | Phân biệt lỗi tạm thời với sự kiện xóa xác nhận |

## 18. Kết luận

Phát hiện thay đổi hiệu quả cần phối hợp định danh nguồn ổn định, revision/timestamp/ETag và hàm băm nội dung. `sourceId` giữ danh tính qua các lần di chuyển; timestamp và ETag giúp phát hiện nhanh; SHA-256 xác nhận byte gốc và text đã trích xuất; chunk hash giúp chỉ embedding lại những đoạn thực sự đổi. Fingerprint của parser, chunker và embedding model xác định khi nào cần parse, chia hoặc re-embed lại. Kết hợp manifest, ID chunk ổn định, generation cutover, retry và tombstone giúp đồng bộ vector store theo nguồn một cách có thể kiểm chứng, giảm chi phí embedding và tránh dữ liệu cũ còn xuất hiện trong truy xuất.

## Tài liệu tham khảo chính thức

- [Spring AI VectorStore API — add, upsert and delete](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI VectorStore API 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html)
- [Spring AI: Using Your Own Embeddings and Upsert](https://spring.io/blog/2026/10/28/spring-ai-upsert-own-embeddings/)
- [Java MessageDigest API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/MessageDigest.html)
- [PostgreSQL INSERT and ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)

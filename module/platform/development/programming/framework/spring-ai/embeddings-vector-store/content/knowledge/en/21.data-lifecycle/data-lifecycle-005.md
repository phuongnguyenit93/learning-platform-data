# Ghi nhận phiên bản của nguồn, bộ chia đoạn và mô hình embeddings

Một vector trong vector store chỉ có thể được giải thích đúng khi biết nó được tạo từ **phiên bản nội dung nào**, bằng **quy tắc chia đoạn nào** và **embedding model/configuration nào**. Nếu ứng dụng chỉ lưu text, vector và một vài metadata nghiệp vụ, sau vài lần thay đổi nguồn hoặc nâng cấp model sẽ khó xác định vì sao kết quả truy xuất khác trước, chunk nào cần tạo lại và có thể rollback về dữ liệu cũ hay không.

Trong Spring AI, `Document` mang nội dung cùng metadata và `VectorStore` lưu các document với embedding để tìm kiếm. Spring AI không tự quản lý toàn bộ vòng đời phiên bản nguồn, chunker và embedding profile cho ứng dụng. Pipeline ingestion cần ghi nhận các phiên bản này một cách có hệ thống để có thể tái lập, kiểm tra, nâng cấp và thu hồi dữ liệu vector.

## 1. Ba loại phiên bản cần quản lý

Ba thành phần thay đổi độc lập và cần được nhận diện riêng:

| Thành phần | Đại diện cho | Ví dụ thay đổi | Hệ quả |
|---|---|---|---|
| Source version | Phiên bản nội dung nguồn | Người dùng sửa tài liệu, hệ thống upstream phát hành revision mới | Cần xử lý lại tài liệu đã thay đổi |
| Chunker version | Quy tắc biến nội dung thành các chunk | Đổi splitter, kích thước, overlap, tokenizer hoặc chuẩn hóa | Ranh giới và nội dung chunk có thể thay đổi |
| Embedding profile | Không gian vector và cách tạo embedding | Đổi provider/model, model revision, dimension, task type hoặc instruction | Cần tạo lại vector tương thích |

Một source version mới không nhất thiết kéo theo thay đổi chunker hoặc embedding model. Ngược lại, thay chunker hoặc embedding profile có thể yêu cầu xử lý lại nhiều nguồn dù nội dung gốc không thay đổi.

Ví dụ:

- Tài liệu `policy-001` được cập nhật từ revision 4 lên revision 5: tăng source version.
- Ứng dụng đổi chunk size từ 800 lên 1.000 token: tăng chunker profile version.
- Ứng dụng chuyển từ model embedding A sang model B: tạo embedding profile mới.
- Model vẫn giữ nguyên nhưng thay prefix/instruction khi embedding document: embedding profile cũng thay đổi vì vector được tạo theo cấu hình khác.

Không dùng một trường `version` chung cho cả ba loại. Một giá trị duy nhất không cho biết thành phần nào đã thay đổi và cần chạy lại bước nào.

## 2. Mô hình version manifest

Mỗi lần ingestion nên tạo một manifest mô tả đầu vào và cấu hình đã dùng. Có thể lưu manifest trong database quan hệ hoặc metadata store riêng; vector store chỉ cần giữ các trường tham chiếu cần thiết để truy vết và lọc.

Một manifest cho một ingestion run có thể gồm:

| Nhóm | Trường đề xuất | Ý nghĩa |
|---|---|---|
| Run | `ingestionRunId` | ID duy nhất của lần chạy |
| Source | `sourceId` | ID ổn định của nguồn |
| Source | `sourceVersion` | Revision upstream hoặc version nội bộ |
| Source | `sourceHash` | SHA-256 của nội dung đã chuẩn hóa |
| Source | `sourceModifiedAt` | Thời điểm nguồn được sửa, nếu có |
| Chunker | `chunkerProfileId` | Tên profile chia đoạn |
| Chunker | `chunkerFingerprint` | Hash của toàn bộ cấu hình chunker |
| Chunker | `chunkCount` | Số chunk được tạo |
| Embedding | `embeddingProfileId` | Tên profile embedding |
| Embedding | `embeddingSpaceId` | Định danh không gian vector |
| Embedding | `embeddingDimensions` | Số chiều vector |
| Embedding | `provider` / `model` | Provider và model chính xác |
| Schema | `metadataSchemaVersion` | Phiên bản metadata của vector record |
| Run | `status` | Trạng thái xử lý |
| Run | `startedAt` / `completedAt` | Thời gian bắt đầu và kết thúc |

Ví dụ manifest JSON:

~~~json
{
  "ingestionRunId": "run-2026-11-28-00042",
  "sourceId": "policy-001",
  "sourceVersion": "revision-5",
  "sourceHash": "sha256:8c5d...e19a",
  "chunkerProfileId": "vi-policy-v3",
  "chunkerFingerprint": "sha256:1a72...d9b0",
  "chunkCount": 18,
  "embeddingProfileId": "openai-embedding-prod-v2",
  "embeddingSpaceId": "sha256:54c1...f0a3",
  "embeddingDimensions": 1536,
  "provider": "openai",
  "model": "text-embedding-3-small",
  "metadataSchemaVersion": 2,
  "status": "READY"
}
~~~

Các giá trị hash trong ví dụ chỉ minh họa định dạng. Manifest nên được lưu bền vững cùng trạng thái ingestion, không chỉ ghi log tạm thời.

## 3. Quản lý source version bằng revision và content hash

`sourceId` định danh nguồn xuyên suốt vòng đời, còn `sourceVersion` nhận diện một lần phát hành nội dung. Nếu hệ thống nguồn có revision, ETag hoặc version ID ổn định, hãy lưu giá trị đó. Nếu nguồn không cung cấp version, có thể dùng content hash làm version kỹ thuật.

Không dùng riêng `lastModified` làm định danh phiên bản. Timestamp có thể bị cập nhật dù nội dung không đổi, hoặc không được cập nhật đúng khi nội dung thay đổi. Content hash giúp xác nhận nội dung thực tế.

Một cách chuẩn hóa:

1. Đọc byte hoặc nội dung nguồn.
2. Giải mã theo charset đã xác định.
3. Chuẩn hóa nội dung theo quy tắc được version hóa, ví dụ chuẩn hóa line ending.
4. Tính SHA-256 trên nội dung chuẩn hóa.
5. Lưu cả revision upstream và hash để đối chiếu.

Ví dụ tính hash cho chuỗi đã chuẩn hóa:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class ContentHash {

    private ContentHash() {
    }

    public static String sha256(String normalizedContent) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hash = digest.digest(
                normalizedContent.getBytes(StandardCharsets.UTF_8)
            );
            return HexFormat.of().formatHex(hash);
        }
        catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 is unavailable", exception);
        }
    }
}
~~~

Nếu cần hash byte gốc, hãy tính riêng `rawSourceHash`. `sourceHash` sau chuẩn hóa giúp phát hiện nội dung có thay đổi theo cách pipeline xử lý hay không. Không xóa thông tin byte gốc nếu cần kiểm toán hoặc đối chiếu chính xác với nguồn.

Quy tắc chuẩn hóa phải được ghi version. Ví dụ, thay đổi cách loại bỏ header, xử lý Unicode, HTML hoặc khoảng trắng có thể làm nội dung đầu vào của chunker thay đổi dù file nguồn không đổi.

## 4. Version hóa chunker profile

Chunker profile mô tả cách chuyển một nguồn thành tập `Document` nhỏ. Chỉ lưu tên splitter hoặc `chunkSize` là chưa đủ để tái lập kết quả.

Một profile nên ghi:

- Tên và phiên bản implementation của splitter.
- Đơn vị kích thước: token, ký tự hay byte.
- `chunkSize` và `chunkOverlap`.
- Tokenizer và phiên bản tokenizer nếu chia theo token.
- Ranh giới ưu tiên: heading, đoạn, câu, dòng hoặc dấu phân cách.
- Quy tắc xử lý bảng, code block, HTML và nội dung đa ngôn ngữ.
- Quy tắc chuẩn hóa và tiền xử lý trước khi chia.
- Cách thêm title, heading hoặc context vào từng chunk.

Ví dụ:

~~~yaml
chunker:
  profile-id: vi-policy-v3
  implementation: token-text-splitter
  implementation-version: 1
  size-unit: token
  chunk-size: 900
  chunk-overlap: 120
  tokenizer: model-compatible-tokenizer
  tokenizer-version: 2026-01
  preserve-headings: true
  normalize-line-endings: true
  metadata-schema-version: 2
~~~

`implementation-version` ở đây là version do ứng dụng quản lý. Nếu chỉ dùng tên class, một lần nâng cấp thư viện có thể thay đổi hành vi mà manifest vẫn ghi cùng tên. Nên fingerprint toàn bộ cấu hình hiệu lực, gồm cả giá trị mặc định đã được resolve.

Chunker fingerprint có thể tính từ một biểu diễn cấu hình canonical, ví dụ JSON với key được sắp xếp và không chứa trường biến động như timestamp. Nếu fingerprint thay đổi, pipeline biết kết quả chunking có thể khác và cần tạo một bộ chunk mới.

## 5. Ghi nhận từng chunk để có thể truy vết

Mỗi chunk cần giữ quan hệ với nguồn và run tạo ra nó. Metadata thường dùng:

| Metadata | Mục đích |
|---|---|
| `sourceId` | Nguồn gốc của chunk |
| `sourceVersion` | Phiên bản nội dung nguồn |
| `sourceHash` | Hash nội dung nguồn |
| `chunkerProfileId` | Profile chia đoạn |
| `chunkerFingerprint` | Fingerprint cấu hình chunker |
| `chunkIndex` | Vị trí chunk trong tập kết quả |
| `chunkHash` | Hash nội dung chunk |
| `startOffset` / `endOffset` | Vị trí trong nội dung chuẩn hóa nếu splitter cung cấp |
| `ingestionRunId` | Run tạo ra chunk |
| `embeddingSpaceId` | Không gian vector dùng để embedding |
| `metadataSchemaVersion` | Phiên bản metadata |

Ví dụ tạo `Document` với ID và metadata:

~~~java
import java.util.HashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

public Document toVectorDocument(
        String documentId,
        String chunkText,
        SourceRevision source,
        ChunkingProfile chunker,
        EmbeddingProfile embedding,
        int chunkIndex,
        String chunkHash,
        String ingestionRunId) {

    Map<String, Object> metadata = new HashMap<>();
    metadata.put("sourceId", source.sourceId());
    metadata.put("sourceVersion", source.sourceVersion());
    metadata.put("sourceHash", source.sourceHash());
    metadata.put("chunkerProfileId", chunker.profileId());
    metadata.put("chunkerFingerprint", chunker.fingerprint());
    metadata.put("chunkIndex", chunkIndex);
    metadata.put("chunkHash", chunkHash);
    metadata.put("ingestionRunId", ingestionRunId);
    metadata.put("embeddingSpaceId", embedding.embeddingSpaceId());
    metadata.put("metadataSchemaVersion", 2);

    return new Document(documentId, chunkText, metadata);
}
~~~

`SourceRevision`, `ChunkingProfile` và `EmbeddingProfile` là kiểu dữ liệu do ứng dụng định nghĩa. Metadata trên vector record nên chứa các trường cần lọc, đối chiếu hoặc audit; cấu hình chi tiết có thể nằm trong manifest để tránh lặp lại một JSON lớn trên mọi chunk.

Nếu splitter không cung cấp offset chính xác, không tự bịa `startOffset` và `endOffset`. Có thể lưu `chunkIndex` và `chunkHash`, hoặc bổ sung cơ chế theo dõi vị trí ở tầng chunker.

## 6. Tạo chunk ID có tính xác định

ID ổn định giúp retry ingestion không tạo bản ghi trùng. Có thể tạo ID từ các thành phần:

`sourceId + sourceVersion + chunkerFingerprint + chunkIndex + chunkHash`

Sau đó hash chuỗi canonical để tạo ID có độ dài phù hợp với backend.

Ví dụ:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class ChunkIds {

    private ChunkIds() {
    }

    public static String create(
            String sourceId,
            String sourceVersion,
            String chunkerFingerprint,
            int chunkIndex,
            String chunkHash) {

        String canonical = String.join("|",
            sourceId,
            sourceVersion,
            chunkerFingerprint,
            Integer.toString(chunkIndex),
            chunkHash
        );

        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        }
        catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException(exception);
        }
    }
}
~~~

Trong triển khai thật, các thành phần cần được encode không nhập nhằng trước khi ghép; ví dụ dùng JSON canonical hoặc length-prefix encoding nếu giá trị có thể chứa dấu phân cách `|`. Có thể dùng UUIDv5 hoặc hash có namespace nếu muốn chuẩn hóa quy tắc tạo ID.

ID có `sourceVersion` và `chunkerFingerprint` nghĩa là khi nguồn hoặc cách chia đoạn thay đổi, chunk mới có ID mới. Đây là hành vi mong muốn cho versioning bất biến: bản cũ vẫn có thể tồn tại trong thời gian chuyển đổi và rollback.

Không dùng ID mới cho mỗi lần retry. Nếu nội dung, profile và thứ tự chunk không đổi, lần chạy lại phải tạo cùng ID để thao tác ghi có thể idempotent.

## 7. Version hóa embedding profile và embedding space

Embedding profile cần ghi nhận đầy đủ cấu hình ảnh hưởng đến vector:

- Provider và endpoint/deployment nếu có.
- Tên model chính xác và revision/version nếu provider công bố.
- Dimension output thực tế.
- Task type: document embedding hay query embedding.
- Instruction/prefix được thêm vào input.
- Quy tắc chuẩn hóa nội dung trước khi gọi model.
- Các tham số cấu hình ảnh hưởng đến vector.
- Phiên bản adapter hoặc API khi có ảnh hưởng đến request.

Ví dụ:

~~~yaml
embedding:
  profile-id: openai-embedding-prod-v2
  provider: openai
  model: text-embedding-3-small
  model-revision: provider-managed
  dimensions: 1536
  document-task: document
  query-task: query
  document-prefix: ""
  query-prefix: ""
  preprocessing-version: 2
~~~

Nếu provider dùng model alias có thể được cập nhật phía server, hãy ghi thời điểm triển khai và thông tin revision mà provider cung cấp. Không giả định alias luôn trỏ tới cùng trọng số model trong toàn bộ vòng đời dữ liệu.

`embeddingSpaceId` nên là fingerprint của các thuộc tính ảnh hưởng đến không gian vector, không chỉ là tên model. Dimension bằng nhau không có nghĩa hai profile tương thích. Đổi model, revision, dimension, task type hoặc instruction có thể tạo embedding space mới và cần tái embedding.

Với model retrieval bất đối xứng, document và query có thể cần instruction khác nhau nhưng phải thuộc cùng một profile được thiết kế để tương thích. Không lấy vector query từ model khác chỉ vì cùng số chiều.

## 8. Tách profile khỏi source version

Source version, chunker profile và embedding profile tạo thành một bộ ba độc lập. Một ingestion run có thể được nhận diện bởi:

`sourceVersion + chunkerFingerprint + embeddingSpaceId`

Ví dụ:

| Source | Source version | Chunker | Embedding | Kết quả |
|---|---|---|---|---|
| `policy-001` | `rev-5` | `chunk-v2` | `embed-A` | Đã xử lý |
| `policy-001` | `rev-5` | `chunk-v3` | `embed-A` | Cần chia đoạn lại và embedding lại |
| `policy-001` | `rev-5` | `chunk-v2` | `embed-B` | Có thể giữ chunk text, cần embedding lại |
| `policy-001` | `rev-6` | `chunk-v2` | `embed-A` | Cần đọc nguồn mới, chia đoạn và embedding |
| `policy-001` | `rev-6` | `chunk-v3` | `embed-B` | Cần chạy lại toàn bộ pipeline |

Cách phân biệt này giúp chọn đúng phạm vi công việc:

- Chỉ source version thay đổi: đọc lại nguồn, chunk và embedding theo profile hiện hành.
- Chỉ chunker thay đổi: dùng source content đã lưu để chia lại và tạo embedding cho chunk mới.
- Chỉ embedding profile thay đổi: có thể tái sử dụng chunk text nếu source và chunker version còn hợp lệ, nhưng phải tạo lại vector.
- Metadata schema thay đổi: có thể chỉ cần migrate metadata/index nếu nội dung chunk và embedding không đổi; kiểm tra yêu cầu của backend trước khi quyết định.
- Preprocessing ảnh hưởng nội dung đầu vào model thay đổi: phải tạo lại embedding dù chunk text nhìn bề ngoài không đổi.

## 9. Quy trình ingestion có version và trạng thái

Không nên ghi trực tiếp chunk mới đè lên chunk đang phục vụ truy vấn ngay từ đầu. Một run có thể dùng các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| `PENDING` | Đã tạo run, chưa xử lý |
| `PROCESSING` | Đang đọc nguồn, chunk hoặc embedding |
| `STAGED` | Vector mới đã được ghi nhưng chưa công bố |
| `READY` | Đã kiểm tra số lượng, metadata và dimension |
| `ACTIVE` | Phiên bản đang được truy xuất |
| `FAILED` | Run thất bại |
| `RETIRED` | Phiên bản cũ đã ngừng phục vụ |
| `DELETING` | Đang thu hồi dữ liệu |

Một quy trình điển hình:

~~~mermaid
flowchart TD
    A[Nhận source revision] --> B[Tính source hash]
    B --> C[Resolve chunker profile]
    C --> D[Resolve embedding profile]
    D --> E[So sánh với active manifest]
    E --> F{Đã xử lý đúng bộ version?}
    F -- Có --> G[Skip idempotent]
    F -- Không --> H[Tạo ingestion run]
    H --> I[Chunk theo profile]
    I --> J[Tạo chunk ID và metadata]
    J --> K[Embedding và ghi VectorStore]
    K --> L[Validate count, dimension, metadata]
    L --> M{Validation đạt?}
    M -- Không --> N[Đánh dấu FAILED]
    M -- Có --> O[Đánh dấu READY]
    O --> P[Cập nhật active version pointer]
    P --> Q[Giữ bản cũ trong rollback window]
    Q --> R[Retire và cleanup theo retention]
~~~

Các bước quan trọng:

1. Resolve nguồn và profile từ cấu hình đã version hóa.
2. Kiểm tra bộ ba version đã có run `READY` hay chưa để tránh xử lý trùng.
3. Ghi các chunk mới với ID xác định và trạng thái staging.
4. Xác minh số chunk, hash, dimension, metadata và khả năng truy xuất.
5. Công bố version mới bằng cách cập nhật active pointer trong catalog.
6. Giữ version cũ đủ lâu để rollback.
7. Cleanup version cũ theo retention policy sau khi xác nhận.

Vector store và catalog thường không nằm trong cùng một transaction. Không giả định việc ghi vector và cập nhật active pointer là một thao tác atomic xuyên hệ thống. Dùng trạng thái `STAGED`/`READY` và một bước publish riêng để tránh truy vấn thấy dữ liệu chưa hoàn chỉnh.

## 10. Lưu active version trong source catalog

Có thể dùng một bảng quan hệ làm nguồn sự thật cho version đang hoạt động:

~~~sql
CREATE TABLE source_catalog (
    source_id varchar(200) PRIMARY KEY,
    active_source_version varchar(200) NOT NULL,
    active_chunker_fingerprint varchar(128) NOT NULL,
    active_embedding_space_id varchar(128) NOT NULL,
    active_ingestion_run_id varchar(200) NOT NULL,
    updated_at timestamptz NOT NULL
);

CREATE TABLE ingestion_run (
    ingestion_run_id varchar(200) PRIMARY KEY,
    source_id varchar(200) NOT NULL,
    source_version varchar(200) NOT NULL,
    source_hash varchar(128) NOT NULL,
    chunker_fingerprint varchar(128) NOT NULL,
    embedding_space_id varchar(128) NOT NULL,
    chunk_count integer NOT NULL DEFAULT 0,
    status varchar(30) NOT NULL,
    started_at timestamptz NOT NULL,
    completed_at timestamptz
);
~~~

Schema trên chỉ là mô hình minh họa. Có thể bổ sung bảng profile riêng để lưu đầy đủ cấu hình chunker và embedding, đồng thời dùng foreign key và unique constraint phù hợp.

Sau khi run `READY`, cập nhật active pointer trong transaction database. Ví dụ khái quát:

~~~sql
UPDATE source_catalog
SET active_source_version = :source_version,
    active_chunker_fingerprint = :chunker_fingerprint,
    active_embedding_space_id = :embedding_space_id,
    active_ingestion_run_id = :ingestion_run_id,
    updated_at = now()
WHERE source_id = :source_id;
~~~

Nếu lần đầu công bố nguồn, cần `INSERT` hoặc upsert theo cơ chế của database. Việc cập nhật catalog là điểm công bố version. Vector cũ vẫn còn trong vector store cho đến khi cleanup, nên retrieval service phải dùng active pointer để loại candidate thuộc version cũ.

## 11. Tạo embedding và lưu Document bằng Spring AI

Khi đã có chunk text và embedding profile, có thể dùng `VectorStore.add(List<Document>)`. Adapter sẽ dùng `EmbeddingModel` được cấu hình để tạo vector.

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class VersionedVectorWriter {

    private final VectorStore vectorStore;

    public VersionedVectorWriter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void writeChunks(List<Document> versionedChunks) {
        vectorStore.add(versionedChunks);
    }

    public void deleteChunks(List<String> chunkIds) {
        vectorStore.delete(chunkIds);
    }
}
~~~

`VectorStore` chỉ biết các document được gửi tới nó. Nó không tự xác minh rằng `sourceVersion`, `chunkerFingerprint` và `embeddingSpaceId` là phiên bản đang được catalog công bố. Pipeline phải tạo metadata đúng và kiểm tra manifest trước khi gọi `add`.

Nếu tự gọi `EmbeddingModel` rồi ghi vector theo API native, cần giữ mapping chính xác giữa chunk ID, vector và metadata. Tránh tạo embedding hai lần bằng cách gọi `EmbeddingModel.embed(...)` rồi tiếp tục `VectorStore.add(...)` nếu vector store lại tự embed.

Với nhiều embedding profile đồng thời, không nên tiêm một bean `VectorStore` duy nhất rồi thay model động theo từng request mà không kiểm soát. Có thể dùng một store/index/table cho mỗi embedding space, hoặc một registry ánh xạ profile sang store đã cấu hình. Mỗi truy vấn phải chọn đúng store tương ứng với query embedding profile.

## 12. Truy vấn chỉ trên embedding space tương thích

Khi truy xuất, query embedding phải thuộc embedding space tương thích với vector được lưu. Dimension là điều kiện kỹ thuật cần khớp; model/profile là điều kiện ngữ nghĩa.

Một retrieval service nên:

1. Xác định embedding profile đang hoạt động cho index/store.
2. Tạo query embedding bằng đúng model và query task tương ứng.
3. Tìm kiếm trong store dành cho embedding space đó.
4. Lấy candidate và đối chiếu source version với active pointer.
5. Trả về các chunk còn hiệu lực cùng metadata truy vết.

Nếu vector store giữ nhiều source version, có thể dùng metadata filter để giới hạn profile hoặc tenant. Việc kiểm tra active version theo từng nguồn có thể thực hiện qua source catalog sau khi lấy candidate. Khi hậu lọc, nên over-fetch nhiều hơn `topK` để bù candidate cũ bị loại; nếu không đủ kết quả, có thể truy vấn thêm theo cursor hoặc tăng candidate window.

Không trộn raw similarity score từ hai embedding space khác nhau rồi so sánh trực tiếp. Nếu cần truy xuất song song trong giai đoạn migration, chạy riêng từng store và dùng một chiến lược hợp nhất/reranking có đánh giá, chẳng hạn rank fusion, thay vì coi các score khác model có cùng thang đo.

## 13. Re-chunk và re-embedding khi cấu hình thay đổi

Không phải mọi thay đổi đều cần chạy lại toàn bộ pipeline:

| Thay đổi | Đọc lại nguồn | Chia đoạn lại | Tạo embedding lại |
|---|---:|---:|---:|
| Source content đổi | Có | Có | Có |
| Chunk size/overlap đổi | Không nếu đã lưu normalized source | Có | Có |
| Splitter implementation đổi | Không nếu nội dung nguồn còn dùng được | Có | Có |
| Embedding model đổi | Không nếu chunk text còn hợp lệ | Không | Có |
| Embedding dimension đổi | Không nếu chunk text còn hợp lệ | Không | Có |
| Document/query instruction đổi | Không nếu chunk text còn hợp lệ | Không | Có |
| Metadata schema đổi | Không nhất thiết | Không nhất thiết | Không nhất thiết |
| Chỉ sửa source title hiển thị | Không nhất thiết | Không | Không, nếu title không được thêm vào nội dung embedding |

Bảng này giả định normalized source và chunk text đã được lưu hoặc có thể đọc lại. Nếu pipeline không lưu bản normalized source, có thể phải đọc lại nguồn để tái tạo chunk.

Nếu title, heading hoặc metadata được nối vào text trước khi embedding, thay đổi các trường đó làm thay đổi model input và cần tạo lại vector. Hãy ghi chính xác phần preprocessing vào embedding profile để quyết định đúng.

## 14. Rollback và cleanup phiên bản cũ

Một ưu điểm của versioned ingestion là có thể rollback mà không cần tái embedding ngay lập tức. Nếu version mới đã publish nhưng chất lượng truy xuất giảm hoặc metadata sai, có thể đổi active pointer về run `READY` trước đó, miễn là các vector cũ vẫn còn.

Quy trình rollback:

1. Xác định run trước đó còn đầy đủ và đúng embedding profile.
2. Kiểm tra vector count, metadata và một số truy vấn mẫu.
3. Cập nhật active pointer trong source catalog.
4. Xác minh retrieval service chỉ trả về version được active.
5. Ghi audit lý do rollback và người thực hiện.
6. Giữ run lỗi ở trạng thái `FAILED` hoặc `RETIRED` để điều tra.

Không xóa vector cũ ngay khi publish version mới. Thiết lập rollback window theo mức độ quan trọng của dữ liệu và tốc độ phát hiện lỗi.

Khi hết thời hạn lưu giữ, có thể xóa các chunk ID thuộc run cũ bằng danh sách ID đã lưu hoặc filter theo `ingestionRunId`, `sourceId` và `sourceVersion`. Xóa cần được kiểm tra phạm vi và audit. Nếu có yêu cầu xóa dữ liệu cá nhân hoặc dữ liệu theo chính sách lưu giữ, cần tính cả snapshot, backup, cache và bản sao ở hệ thống nguồn.

## 15. Idempotency, retry và concurrency

Một ingestion job có thể chạy lại do timeout, worker restart hoặc message được giao nhiều lần. Để tránh dữ liệu trùng:

- Dùng `ingestionRunId` xác định cho một lần xử lý logic hoặc khóa idempotency dựa trên bộ version.
- Dùng chunk ID xác định từ source version, chunker fingerprint, index và content hash.
- Lưu trạng thái từng run và checkpoint nếu batch lớn.
- Chỉ chuyển active pointer sau khi tất cả batch đã ghi và validation thành công.
- Retry theo batch/chunk ID; không tạo ID ngẫu nhiên mới mỗi lần thử.
- Dùng lock hoặc optimistic version trên source catalog để ngăn hai run cùng publish đè lên nhau.

Nếu hai job cùng xử lý một source, có thể cả hai đều tạo vector nhưng chỉ một run được publish. Dùng `expectedVersion` hoặc compare-and-set khi cập nhật active pointer để job cũ không ghi đè kết quả mới hơn.

Không dùng một cờ `active=true` cập nhật tuần tự trên hàng nghìn vector làm cơ chế publish duy nhất nếu backend không bảo đảm transaction cho toàn bộ tập chunk. Catalog pointer giúp công bố version bằng một cập nhật nhỏ và có thể kiểm soát.

## 16. Quan sát và kiểm toán vòng đời dữ liệu

Nên theo dõi chỉ số ở cấp source, run và profile:

| Chỉ số | Ý nghĩa |
|---|---|
| `sourceVersion` | Revision nguồn đang xử lý |
| `sourceHash` | Phát hiện nội dung trùng hoặc thay đổi |
| `chunkerFingerprint` | Xác định cấu hình chia đoạn |
| `embeddingSpaceId` | Xác định không gian vector |
| `chunkCount` | Số chunk được tạo/lưu |
| `embeddingTokenCount` | Token đã gửi tới provider |
| `ingestionDuration` | Thời gian hoàn tất run |
| `failedChunkCount` | Số chunk lỗi |
| `activeRunId` | Run đang được retrieval sử dụng |
| `staleCandidateCount` | Candidate bị loại do version cũ |
| `reindexProgress` | Tiến độ tái lập chỉ mục |

Log nên có `sourceId`, `sourceVersion`, `ingestionRunId`, profile ID và trạng thái. Tránh ghi toàn bộ nội dung nguồn, chunk text, API key hoặc metadata nhạy cảm vào log.

Manifest và audit trail cần đủ để trả lời: vector này đến từ nguồn nào, phiên bản nào, chunker nào, model nào, tạo khi nào và có đang được phép truy xuất hay không.

## 17. Kiểm thử versioning

Một bộ integration test nên bao phủ các trường hợp:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Chạy ingestion hai lần với cùng bộ version | ID ổn định, không tạo bản ghi logic trùng |
| Source revision đổi | Tạo bộ chunk mới và manifest mới |
| Nội dung đổi nhưng upstream revision giữ nguyên | Source hash phát hiện thay đổi |
| Chunker fingerprint đổi | Tạo chunk ID mới và chia lại |
| Embedding profile đổi, chunker giữ nguyên | Tái embedding chunk text hiện có |
| Dimension đổi | Vector mới khớp schema/index mới |
| Model alias đổi revision | Manifest phát hiện profile thay đổi nếu revision được cung cấp |
| Một batch thất bại | Run không được publish thành ACTIVE |
| Publish thành công rồi rollback | Active pointer quay về run cũ còn nguyên |
| Hai run cạnh tranh | Chỉ run hợp lệ theo optimistic version được publish |
| Cleanup version cũ | Không xóa chunk của active run |
| Query dùng embedding space khác | Bị chặn hoặc chuyển tới store đúng profile |

Ngoài test chức năng, nên có retrieval evaluation set để đo Recall@K, MRR hoặc nDCG trước và sau khi đổi chunker/model. Một lần re-embedding thành công về kỹ thuật không chứng minh chất lượng truy xuất được giữ nguyên.

## 18. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không biết vector được tạo từ model nào | Metadata chỉ lưu source ID | Bổ sung embedding profile/space ID và manifest |
| Đổi chunk size nhưng kết quả cũ vẫn xuất hiện | Chunk cũ chưa được retire hoặc retrieval không kiểm tra version | Dùng active pointer và cleanup theo run |
| Retry tạo nhiều bản ghi trùng | Chunk ID ngẫu nhiên hoặc không có idempotency | Dùng ID xác định và trạng thái run |
| Cùng dimension nhưng retrieval giảm mạnh | Model revision hoặc embedding instruction thay đổi | Tạo embedding space mới và đánh giá lại |
| Rollback không dùng được | Đã xóa vector cũ ngay sau publish | Giữ rollback window và backup |
| Metadata profile giữa các chunk không nhất quán | Nhiều worker dùng cấu hình khác nhau trong cùng run | Resolve profile một lần và lưu fingerprint vào manifest |
| Hai job ghi đè active version | Không kiểm soát concurrency khi publish | Dùng optimistic locking/compare-and-set |
| Re-chunk làm mất mapping về nguồn | Không lưu source ID, chunk index hoặc offset | Ghi provenance cho từng chunk |
| Xóa source nhưng còn vector cũ | Chỉ xóa version hiện tại hoặc bỏ sót run cũ | Liệt kê toàn bộ run của source và áp dụng retention/delete policy |

## 19. Ghi nhớ

- Quản lý riêng source version, chunker profile và embedding profile.
- Dùng source revision cùng SHA-256 để nhận diện nội dung nguồn.
- Fingerprint chunker phải bao gồm splitter, kích thước, overlap, tokenizer và preprocessing.
- Embedding space phải ghi provider, model/revision, dimension, task type và instruction.
- Mỗi chunk cần ID xác định và metadata truy vết về source/run/profile.
- Chỉ publish một ingestion run sau khi ghi và validation đầy đủ.
- Retrieval phải dùng query embedding tương thích và loại candidate thuộc source version đã retire.
- Giữ vector cũ trong rollback window; cleanup theo retention và audit.
- Dùng idempotency, retry có kiểm soát và optimistic locking cho ingestion đồng thời.
- Đánh giá Recall@K, MRR hoặc nDCG mỗi khi thay chunker hay embedding model.

Khi ghi nhận đầy đủ phiên bản nguồn, bộ chia đoạn và mô hình embeddings, pipeline Spring AI có thể tái lập quá trình ingestion, giải thích nguồn gốc của từng vector, nâng cấp có kiểm soát và rollback khi chất lượng truy xuất thay đổi.

# Sao lưu nguồn tài liệu, metadata và cấu hình tái lập chỉ mục

Một hệ thống RAG chỉ có thể khôi phục đáng tin cậy khi tổ chức giữ được cả tài liệu nguồn, metadata mô tả tài liệu và cấu hình đã tạo ra các chunk cùng embedding. Sao lưu riêng vector database thường không đủ: sau sự cố, ứng dụng có thể phục hồi được vector nhưng không biết chúng được tạo từ phiên bản tài liệu nào, dùng embedding model nào hoặc cần áp dụng bộ lọc truy cập nào. Ngược lại, chỉ giữ file gốc cũng chưa đủ để khôi phục nhanh một index lớn nếu không có manifest và quy trình tái lập.

Trong module **SPRING_AI_RAG**, backup và reindex là một phần của vận hành vòng đời dữ liệu. Mục tiêu là có thể khôi phục nguồn, dựng lại metadata và tái tạo index theo một phiên bản cấu hình đã biết; đồng thời kiểm tra tính nhất quán, bảo vệ ACL, đo thời gian phục hồi và chuyển traffic an toàn. Bài học này trình bày cách thiết kế chiến lược backup nhiều lớp, quản lý manifest ingestion, tái lập chỉ mục bằng Spring AI, xác minh chất lượng sau restore và diễn tập khôi phục.

## 1. Vì sao phải sao lưu cả nguồn, metadata và cấu hình?

Một pipeline RAG biến tài liệu nguồn thành nhiều dữ liệu dẫn xuất:

~~~text
Nguồn tài liệu
    |
    v
Parser / chuẩn hóa
    |
    v
Document + metadata
    |
    v
Chunking
    |
    v
Embedding model
    |
    v
Vector store / search index
    |
    v
Retrieval và generation
~~~

Mỗi bước phụ thuộc vào đầu vào và cấu hình. Cùng một file PDF có thể tạo ra các chunk khác nhau nếu thay đổi parser, cách loại header/footer, kích thước chunk hoặc overlap. Cùng một chunk có thể tạo ra vector khác nếu thay embedding model, model version, normalization hoặc dimension. Nếu thiếu các thông tin này, quá trình reindex có thể tạo ra một corpus khác với corpus ban đầu mà không có dấu hiệu rõ ràng.

Cần bảo vệ ít nhất ba nhóm dữ liệu:

- **Nguồn tài liệu:** file gốc, phiên bản, bản đính kèm, object key và checksum.
- **Metadata và lineage:** document ID, tenant, ACL, version, chunk ID, trạng thái ingestion, quan hệ nguồn-dẫn xuất và các mốc thời gian.
- **Cấu hình tái lập:** parser, chunking, embedding model, vector store schema, metadata mapping, filter policy và phiên bản code/pipeline.

Vector index và các cache có thể được sao lưu như dữ liệu dẫn xuất để rút ngắn thời gian phục hồi. Tuy nhiên, nếu có nguồn cùng manifest đầy đủ, nhiều loại index có thể được xây dựng lại. Quyết định backup hay rebuild phụ thuộc vào chi phí, thời gian, khả năng export của provider và mục tiêu RPO/RTO.

## 2. Phân biệt backup, snapshot, replication và rebuild

Các cơ chế này phục vụ những mục tiêu khác nhau:

| Cơ chế | Mục đích | Giới hạn |
|---|---|---|
| Backup | Lưu bản sao có thể khôi phục từ thời điểm trước | Có thể cũ hơn dữ liệu hiện tại |
| Snapshot | Chụp trạng thái nhất quán của một kho tại một thời điểm | Phạm vi phụ thuộc dịch vụ và snapshot có thể không đồng bộ với kho khác |
| Replication | Duy trì bản sao để tăng khả năng sẵn sàng | Lỗi xóa hoặc hỏng logic có thể lan sang replica |
| Export | Trích xuất dữ liệu theo định dạng có thể di chuyển | Có thể không giữ đầy đủ index internals hoặc cấu hình |
| Rebuild / reindex | Tạo lại dữ liệu dẫn xuất từ nguồn và cấu hình | Tốn thời gian, compute và có thể tạo kết quả khác nếu pipeline thay đổi |

Replication không thay thế backup. Nếu một tài liệu bị xóa nhầm hoặc metadata bị ghi sai, thay đổi có thể được replicate ngay. Backup có version và retention cho phép quay lại trạng thái trước sự cố.

Snapshot của vector store cũng không tự bảo đảm nhất quán với object storage và metadata database. Nếu snapshot được tạo lúc một ingestion đang ghi dở, vector có thể tồn tại mà lineage chưa commit hoặc ngược lại. Cần một quy tắc tạo điểm khôi phục nhất quán cho toàn pipeline.

## 3. Xác định mục tiêu RPO và RTO

Trước khi chọn công nghệ, hãy xác định mức mất dữ liệu và thời gian gián đoạn chấp nhận được.

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất tính theo thời gian.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ về mức hoạt động được xác định.

Ví dụ minh họa:

| Thành phần | RPO mục tiêu | RTO mục tiêu | Lý do |
|---|---:|---:|---|
| File nguồn | 15 phút | 2 giờ | Nguồn gốc để rebuild |
| Metadata/ACL | 5 phút | 30 phút | Cần khôi phục đúng quyền |
| Vector index | 24 giờ hoặc rebuild | 4 giờ | Có thể tái tạo từ nguồn |
| Manifest cấu hình | Theo mỗi lần release | 30 phút | Cần khôi phục chính xác pipeline |
| Cache | Không yêu cầu phục hồi | 15 phút | Có thể tạo lại |

Các con số trên chỉ là ví dụ. Mỗi hệ thống phải chọn mục tiêu theo mức độ quan trọng, quy mô corpus, chi phí và yêu cầu nghiệp vụ. Không nên đặt RPO/RTO cho vector store mà bỏ qua thời gian cần để nạp lại tài liệu, gọi embedding provider và kiểm chứng kết quả.

Nên đo RTO thực tế bằng diễn tập. Thời gian khởi động database không đại diện cho thời gian RAG sẵn sàng; còn phải restore source, metadata, index, ACL, cache và kiểm tra retrieval.

## 4. Lập inventory dữ liệu cần backup

Trước tiên, lập danh sách các hệ thống lưu dữ liệu hoặc cấu hình liên quan:

- Object storage, file share hoặc document repository.
- Metadata database và bảng lineage.
- Trạng thái ingestion, job queue và outbox.
- Parsed content hoặc chunk store nếu được lưu riêng.
- Vector database và search index.
- Mapping giữa document version, chunk ID và vector ID.
- ACL, tenant mapping và policy version.
- Parser, OCR, chunking và embedding configuration.
- Prompt hoặc metadata template có ảnh hưởng đến ingestion.
- Schema, index definition và provider configuration.
- Cache namespace hoặc epoch nếu cần khôi phục trạng thái vận hành.
- Audit log và deletion ledger.
- Secret reference và cấu hình kết nối, theo chính sách quản lý bí mật.

Với mỗi nguồn, cần ghi:

| Trường inventory | Ý nghĩa |
|---|---|
| Data owner | Nhóm chịu trách nhiệm |
| System of record | Nguồn dữ liệu có thẩm quyền |
| Data class | Phân loại nhạy cảm |
| Backup method | Snapshot, export, versioning hoặc dump |
| Frequency | Tần suất sao lưu |
| Retention | Thời hạn giữ bản sao |
| Encryption | Cách mã hóa và quản lý key |
| Restore procedure | Các bước khôi phục |
| Verification | Cách chứng minh bản sao hợp lệ |
| Dependency | Thành phần cần có trước khi restore |

Không giả định tất cả dữ liệu cần cùng tần suất backup. File nguồn có thể được version hóa liên tục, còn manifest thay đổi theo mỗi lần release; cache thường có thể bỏ qua vì có thể tạo lại.

## 5. Bảo vệ file nguồn và phiên bản tài liệu

Nguồn tài liệu là nền tảng của khả năng rebuild. Cần lưu file trong kho có kiểm soát version và retention, tránh ghi đè không thể khôi phục.

Các biện pháp thường dùng:

- Bật versioning hoặc object version ID.
- Bật soft delete hoặc retention lock khi phù hợp.
- Mã hóa dữ liệu khi lưu và truyền.
- Phân quyền theo tenant và nhóm dữ liệu.
- Lưu checksum cho từng phiên bản.
- Tách bucket/container theo môi trường hoặc lớp dữ liệu nếu cần.
- Sao chép bản backup sang account hoặc failure domain độc lập.
- Theo dõi trạng thái upload và checksum trước khi đánh dấu nguồn đã lưu an toàn.

Một metadata record nên tham chiếu chính xác tới phiên bản object, không chỉ tên file:

~~~json
{
  "documentId": "policy-2026-014",
  "tenantId": "tenant-a",
  "source": {
    "objectKey": "policies/refund/policy.pdf",
    "versionId": "version-18",
    "sha256": "..."
  },
  "sourceRevision": "2026-04",
  "status": "ACTIVE"
}
~~~

Đây là ví dụ cấu trúc minh họa. Không lưu checksum giả hoặc version ID do ứng dụng tự đoán; phải lấy từ object store hoặc quá trình ingest thực tế.

Khi một tài liệu được thay thế, nên tạo revision mới và giữ quan hệ với revision trước theo retention policy. Điều này giúp khôi phục một trạng thái index cụ thể và điều tra khác biệt giữa các lần ingestion.

## 6. Sao lưu metadata và lineage

Metadata điều khiển cách RAG tìm, lọc và dẫn nguồn. Nếu chỉ restore vector mà mất metadata, ứng dụng có thể không xác định tenant, ACL, phiên bản, trạng thái tài liệu hoặc nguồn citation.

Metadata cần sao lưu có thể gồm:

- Document ID, tenant ID và source revision.
- Source object key và object version.
- MIME type, parser result và thời gian ingest.
- Chunk ID, chunk ordinal và quan hệ document-chunk.
- Vector record ID hoặc khóa định danh tương ứng.
- ACL, classification label và policy version.
- Trạng thái active, revoked, deleted hoặc legal hold.
- Ingestion job ID, pipeline version và checksum.
- Citation metadata và source location.
- Deletion ledger hoặc tombstone cần áp dụng sau restore.

Cần xác định đâu là system of record cho từng trường. Ví dụ, ACL có thể đến từ identity service hoặc document repository. Khi restore, không nên dùng một bản metadata cũ để ghi đè quyền hiện hành nếu policy yêu cầu lấy quyền mới nhất từ hệ thống có thẩm quyền.

Lineage nên cho phép đi từ document version đến toàn bộ chunk/vector record được tạo ra và ngược lại. Quan hệ này phục vụ cả backup, rebuild, xóa dữ liệu và kiểm toán.

## 7. Sao lưu cấu hình tái lập ingestion

Một bản backup file và metadata chưa chắc tái tạo được index nếu thiếu cấu hình pipeline. Cần version hóa các tham số có thể làm thay đổi output.

Manifest có thể chứa:

| Nhóm cấu hình | Thuộc tính cần lưu |
|---|---|
| Parser | Tên, version, OCR engine, language và tùy chọn trích xuất |
| Normalization | Quy tắc Unicode, loại header/footer, xử lý bảng |
| Chunking | Strategy, chunk size, overlap, separator và metadata mapping |
| Embedding | Provider, model ID, model revision, dimension, normalization |
| Vector store | Provider, collection, schema, distance metric, filter mapping |
| Ingestion | Code revision, container image hoặc build ID |
| Security | Tenant mapping, ACL policy version, classification rules |
| Citation | Source locator, page/section mapping và format |

Không đưa API key, password hoặc token bí mật vào manifest. Chỉ lưu reference tới secret manager và phiên bản cấu hình không chứa secret. Khi restore, cấp lại credential theo môi trường đích và kiểm tra quyền truy cập tối thiểu.

Manifest cần bất biến theo pipeline release. Nếu chỉnh sửa một tham số, tạo manifest version mới để có thể tái tạo cả index cũ lẫn index mới.

## 8. Lưu manifest của một lần ingestion

Một manifest cho một lần ingest có thể được lưu cùng document version hoặc theo batch:

~~~yaml
pipeline:
  id: rag-ingestion-v7
  codeRevision: 8f31c2a
  imageDigest: sha256:...
source:
  documentId: policy-2026-014
  sourceVersion: version-18
  checksum: sha256:...
parsing:
  parser: pdf
  parserVersion: 3.2
  ocrEnabled: true
chunking:
  strategy: recursive
  chunkSize: 800
  overlap: 120
embedding:
  provider: configured-provider
  model: embedding-model-revision
  dimensions: 1536
vectorStore:
  collection: knowledge-v7
  distanceMetric: cosine
security:
  aclPolicyVersion: 12
  tenantId: tenant-a
~~~

Các giá trị là ví dụ để minh họa cấu trúc. Tên model, kích thước vector, strategy và schema thực tế phải lấy từ cấu hình đã chạy. Không được dùng placeholder này làm manifest production.

Nên lưu manifest bằng định dạng có schema validation và version. Một manifest không hợp lệ hoặc thiếu trường bắt buộc phải chặn rebuild trước khi ghi dữ liệu.

## 9. Sao lưu vector store hay tái tạo index?

Không có một lựa chọn duy nhất cho mọi ứng dụng.

| Điều kiện | Backup vector store | Rebuild từ source |
|---|---|---|
| Corpus rất lớn, embedding đắt | Có thể rút ngắn RTO | Có thể mất nhiều thời gian |
| Provider hỗ trợ snapshot nhất quán | Phù hợp để restore nhanh | Vẫn cần phương án dự phòng |
| Cần đổi embedding model | Snapshot cũ không đáp ứng index mới | Cần rebuild |
| Chỉ mục có thể tạo lại từ source | Backup là lớp tăng tốc | Có thể là chiến lược chính |
| Metadata/lineage chưa đầy đủ | Snapshot có thể cứu trạng thái hiện tại | Rebuild khó tái lập chính xác |
| Cần di chuyển provider | Export/import có thể bị giới hạn | Rebuild thường dễ kiểm soát hơn |

Một chiến lược thực tế có thể kết hợp snapshot vector store định kỳ với source backup và manifest bất biến. Snapshot giúp phục hồi nhanh; nguồn và manifest cho phép dựng lại khi snapshot lỗi, provider thay đổi hoặc cần tái lập index theo cấu hình mới.

Cần xác định snapshot có bao gồm metadata, index schema và replica state hay không. Một file export embedding thô không nhất thiết đủ để khôi phục collection cùng filter/index definition.

## 10. Tạo điểm backup nhất quán giữa các thành phần

Nếu source, metadata và vector index được backup vào các thời điểm khác nhau, bản khôi phục có thể không tương ứng với một trạng thái ingestion hoàn chỉnh.

Ví dụ:

1. Source revision 18 đã upload.
2. Metadata ghi nhận revision 18 đang ingest.
3. Snapshot vector được tạo trước khi các chunk revision 18 được upsert.
4. Metadata backup được tạo sau khi ingest hoàn tất.

Sau restore, metadata nói revision 18 đã sẵn sàng nhưng vector snapshot chưa có các vector tương ứng.

Có thể dùng ingestion checkpoint hoặc generation ID để tạo điểm nhất quán:

- Mỗi batch ingestion có một generation ID.
- Chỉ đánh dấu batch complete sau khi mọi artifact cần thiết đã ghi.
- Backup manifest ghi generation ID đã commit.
- Metadata snapshot và index snapshot tham chiếu cùng generation hoặc ghi rõ độ lệch.
- Restore chỉ công bố generation đã được xác minh.

Nếu backend không hỗ trợ snapshot phân tán, cần lưu checkpoint và dùng reconciliation sau restore để tìm artifact thiếu hoặc thừa.

## 11. Backup theo batch và checkpoint

Với corpus lớn, không nhất thiết phải tạo lại mọi thứ sau mỗi lần thay đổi. Có thể chia ingestion thành batch theo tenant, collection, source revision hoặc thời gian.

Một checkpoint nên ghi:

- Batch ID và generation ID.
- Danh sách source revision thuộc batch.
- Số Document, chunk và vector dự kiến.
- Số record đã ghi thành công.
- Checksum hoặc manifest digest.
- Pipeline version.
- Trạng thái complete/partial/failed.
- Thời điểm bắt đầu và hoàn tất.

Không đánh dấu checkpoint complete chỉ vì queue đã rỗng. Cần xác nhận mọi bước parse, chunk, embedding, upsert và metadata commit đã hoàn tất.

Checkpoint hỗ trợ resume sau sự cố. Worker có thể tiếp tục từ batch chưa hoàn tất thay vì nạp lại toàn bộ corpus, miễn là thao tác upsert idempotent và version được xác định rõ.

## 12. Thiết kế chiến lược backup nhiều lớp

Một chiến lược thường gồm:

**Lớp 1 — Bản sao vận hành nhanh**

Snapshot database và vector store theo lịch phù hợp với RPO. Lưu ở failure domain riêng, mã hóa và kiểm tra khả năng restore.

**Lớp 2 — Source of truth**

Version hóa file nguồn, metadata và lineage. Giữ manifest ingestion cùng source revision để có thể rebuild.

**Lớp 3 — Cấu hình và artifact triển khai**

Lưu code revision, container image digest, schema, parser/chunking/embedding config và policy version. Quản lý secret bằng secret manager.

**Lớp 4 — Deletion và audit state**

Giữ deletion ledger/tombstone cùng trạng thái policy cần áp dụng sau restore. Điều này ngăn tài liệu đã xóa xuất hiện lại từ một snapshot cũ.

**Lớp 5 — Bản sao độc lập và diễn tập**

Lưu bản backup ngoài failure domain chính, kiểm tra checksum và diễn tập restore định kỳ.

Không nên chỉ sao chép backup sang một thư mục khác trong cùng tài khoản hoặc cùng vùng lỗi rồi coi đó là bản sao độc lập. Phạm vi failure domain phải được xác định theo hạ tầng đang dùng.

## 13. Bảo vệ backup và manifest

Backup thường chứa dữ liệu nhạy cảm tập trung hơn hệ thống hoạt động, vì vậy cần bảo vệ nghiêm ngặt.

Các biện pháp:

- Mã hóa khi truyền và khi lưu.
- Quản lý encryption key độc lập với dữ liệu backup.
- Giới hạn principal có quyền tạo, đọc và restore.
- Tách quyền backup operator và data reader khi phù hợp.
- Audit mọi lần tải, restore và thay đổi retention.
- Bật immutability hoặc retention lock nếu nghiệp vụ yêu cầu.
- Không lưu credential trong manifest hoặc file dump.
- Kiểm tra backup không bị thay đổi qua checksum hoặc signature.
- Thử khôi phục trong môi trường cô lập trước khi dùng production.

Một bản backup được mã hóa nhưng key bị mất thì không thể khôi phục. Ngược lại, nếu key được lưu chung và cùng quyền với backup, kẻ xâm nhập có thể lấy cả hai. Cần quy trình backup và recovery key riêng, có kiểm soát quyền và diễn tập.

## 14. Khôi phục theo thứ tự phụ thuộc

Khi phục hồi một môi trường RAG, thứ tự restore ảnh hưởng tính nhất quán. Một trình tự tham khảo:

1. Khôi phục secret reference và kết nối hạ tầng theo môi trường đích.
2. Khôi phục metadata database và lineage.
3. Nạp deletion ledger/tombstone mới nhất.
4. Khôi phục file nguồn hoặc xác minh object version còn tồn tại.
5. Khôi phục manifest và schema.
6. Restore vector snapshot hoặc tạo collection mới để rebuild.
7. Rebuild các batch thiếu theo checkpoint.
8. Đồng bộ ACL và policy version từ hệ thống có thẩm quyền.
9. Reconcile source, metadata, chunk và vector counts.
10. Chạy retrieval validation và security tests.
11. Chỉ mở traffic khi trạng thái được xác minh.

Nếu dùng vector snapshot cũ, phải áp dụng lại deletion ledger và policy state sau thời điểm snapshot. Không đưa một index cũ vào phục vụ chỉ vì provider báo restore thành công.

## 15. Tái lập chỉ mục từ nguồn

Reindex là quá trình tạo lại các dữ liệu dẫn xuất từ nguồn tài liệu và manifest đã version hóa.

Một pipeline tổng quát:

~~~text
Source inventory
      |
      v
Verify source version + checksum
      |
      v
Load ingestion manifest
      |
      v
Parse / normalize
      |
      v
Chunk with pinned configuration
      |
      v
Generate embeddings with pinned model
      |
      v
Write to new collection / generation
      |
      v
Validate count, metadata and retrieval
      |
      v
Apply ACL and deletion ledger
      |
      v
Promote index generation
~~~

Nên tạo index mới song song với index hiện tại thay vì xóa index đang phục vụ rồi xây dựng lại tại chỗ. Cách này cho phép kiểm thử, so sánh và rollback nếu generation mới lỗi.

Index mới chỉ được promote sau khi mọi batch bắt buộc hoàn tất và validation đạt ngưỡng. Trong quá trình rebuild, index cũ vẫn phục vụ request theo policy, trừ khi có lý do bảo mật yêu cầu đóng ngay.

## 16. Tái lập chỉ mục bằng Spring AI

Spring AI cung cấp abstraction **Document**, **EmbeddingModel** và **VectorStore** để tổ chức pipeline. Một luồng ingestion có thể đọc nguồn, tạo Document, gọi embedding và ghi vào vector store.

Ví dụ khái niệm:

~~~java
public class ReindexBatchService {

    private final DocumentReader documentReader;
    private final DocumentTransformer transformer;
    private final EmbeddingModel embeddingModel;
    private final VectorStore vectorStore;

    public void reindex(SourceManifest manifest) {
        List<Document> sourceDocuments =
            documentReader.read(manifest.source());

        List<Document> normalized =
            transformer.transform(
                sourceDocuments,
                manifest.pipelineConfig()
            );

        List<Document> chunks =
            transformer.split(
                normalized,
                manifest.pipelineConfig().chunking()
            );

        // EmbeddingModel / VectorStore integration is provider-configured.
        vectorStore.add(chunks);
    }
}
~~~

Đây là ví dụ về ranh giới trách nhiệm do ứng dụng tổ chức, không phải một API hoàn chỉnh có thể biên dịch nguyên trạng. Tên DocumentReader, DocumentTransformer và SourceManifest là abstraction ứng dụng. Trong dự án thực tế, có thể dùng DocumentReader, DocumentTransformer, TokenTextSplitter hoặc thành phần phù hợp với phiên bản Spring AI đang cài.

Một số VectorStore tự gọi EmbeddingModel khi add Document; một số kiến trúc có thể tạo embedding riêng trước khi ghi. Cần kiểm tra contract của implementation cụ thể để tránh tính embedding hai lần hoặc ghi vector có dimension không tương thích.

## 17. Tạo collection/generation mới và cutover

Reindex tại chỗ có thể làm mất khả năng phục vụ khi batch đang ghi dở. Mô hình blue-green giúp giảm rủi ro:

~~~text
Current traffic
      |
      v
Index generation A  <--- serving

Rebuild from source
      |
      v
Index generation B  <--- isolated build
      |
      v
Validation + ACL + deletion reconciliation
      |
      v
Switch alias / routing to B
      |
      v
Observe metrics
      |
      +---- healthy ----> Retire A after retention window
      |
      +---- unhealthy --> Roll back routing to A
~~~

Generation A tiếp tục phục vụ trong khi generation B được xây dựng. Sau validation, ứng dụng chuyển alias hoặc cấu hình routing sang B. Giữ A trong một khoảng thời gian rollback được phê duyệt, sau đó mới retire.

Không phải vector store nào cũng hỗ trợ alias hoặc atomic collection swap. Nếu không có, có thể dùng cấu hình collection trong application routing hoặc một lớp proxy. Việc cutover cần có một điểm thay đổi nhất quán để request không trộn kết quả từ hai generation không tương thích.

## 18. Xử lý thay đổi trong lúc reindex

Trong khi rebuild, nguồn tài liệu có thể tiếp tục thay đổi: tài liệu mới được thêm, sửa, xóa hoặc ACL bị thu hồi.

Có thể dùng một trong các chiến lược:

- **Freeze window:** tạm dừng ingestion và thay đổi nguồn trong thời gian rebuild.
- **Snapshot source:** rebuild từ một snapshot source có generation cố định.
- **Change log replay:** sau khi rebuild snapshot, phát lại các thay đổi phát sinh sau checkpoint.
- **Dual write:** ghi đồng thời vào index cũ và mới trong thời gian chuyển tiếp, nếu kiểm soát được tính nhất quán.

Một cách thường dùng là snapshot + change log replay:

1. Ghi nhận source checkpoint C.
2. Rebuild index mới từ tất cả source version tại C.
3. Trong lúc rebuild, ghi các thay đổi mới vào change log.
4. Sau khi rebuild, replay các thay đổi sau C theo thứ tự.
5. Áp dụng deletion event và ACL update mới nhất.
6. Kiểm tra generation mới đã bắt kịp.
7. Chuyển traffic.

Cần xử lý thứ tự update/delete theo version. Một event cũ đến trễ không được ghi đè một revision mới hơn hoặc làm sống lại document đã bị xóa.

## 19. Bảo đảm embedding và schema tương thích

Một vector collection thường có ràng buộc về dimension và distance metric. Nếu manifest chỉ định embedding model khác, không thể mặc định ghi vector mới vào collection cũ.

Trước khi reindex, xác minh:

- Model ID và revision.
- Vector dimension.
- Normalization và cách tính similarity.
- Distance metric của collection.
- Metadata field và filter schema.
- ID strategy và uniqueness.
- Tenant partition hoặc namespace.
- Phiên bản embedding client/provider.
- Giới hạn batch và rate limit.

Khi đổi dimension hoặc metric, tạo collection mới. Không trộn vector từ các model khác dimension hoặc semantics trong cùng một index nếu backend không hỗ trợ và ứng dụng không có chiến lược phân biệt rõ.

Ngay cả khi dimension giống nhau, embedding model khác vẫn có thể tạo không gian vector không tương thích về ý nghĩa. Nên rebuild toàn bộ collection cho một model revision mới thay vì cập nhật một phần tùy tiện.

## 20. Kiểm tra chất lượng sau restore và reindex

Restore thành công về mặt kỹ thuật chưa chứng minh retrieval hoạt động đúng. Cần kiểm tra nhiều lớp:

**Tính toàn vẹn dữ liệu**

- Source checksum khớp manifest.
- Số document và chunk khớp checkpoint.
- Không thiếu vector ID hoặc metadata bắt buộc.
- Không có bản ghi ngoài tenant.
- Mọi tombstone và deletion event cần thiết đã áp dụng.

**Tính tương thích**

- Dimension và distance metric đúng.
- Metadata filter chạy được.
- ACL và tenant filter được áp dụng.
- Citation locator trỏ tới đúng source version.

**Chất lượng retrieval**

- Recall@K trên tập query chuẩn.
- Precision@K hoặc relevance judgments.
- Coverage của các evidence requirement.
- Duplicate rate và kết quả trùng.
- Latency và error rate.

Không chỉ so sánh số lượng vector. Hai index có cùng số record vẫn có thể khác nội dung, embedding hoặc metadata. Cần kiểm tra checksum của source/chunk, manifest digest và một tập truy vấn đánh giá đã được quản lý.

## 21. Kiểm thử retrieval và citation sau khôi phục

Nên có một tập query chuẩn đại diện cho các use case quan trọng. Với mỗi query, lưu:

- Câu hỏi.
- Tenant/principal test.
- Expected source document/version.
- Expected chunk hoặc claim được hỗ trợ.
- Kết quả top K kỳ vọng ở mức relevance.
- Expected citation locator.
- Nhóm truy vấn và mức độ quan trọng.

Sau restore, chạy lại tập này và so sánh với baseline. Không nhất thiết yêu cầu thứ tự top K giống tuyệt đối nếu model hoặc index engine có nondeterminism, nhưng phải có ngưỡng về recall, relevance và citation validity.

Cần thêm test âm:

- Principal không có quyền không nhận tài liệu.
- Document đã xóa không xuất hiện.
- Revision cũ không được ưu tiên hơn revision hiện hành.
- Query không có evidence không tạo citation giả.
- Filter theo tenant không trả kết quả của tenant khác.

## 22. Reconciliation giữa source, metadata và index

Reconciliation là quá trình so sánh các nguồn dữ liệu để tìm chênh lệch sau backup/restore hoặc ingestion.

Ví dụ:

| Kiểm tra | Dấu hiệu bất thường | Hành động |
|---|---|---|
| Source version không có metadata | File mồ côi | Tạo ingestion request hoặc quarantine |
| Metadata ACTIVE nhưng thiếu vector | Index thiếu dữ liệu | Rebuild batch |
| Vector không có lineage | Record mồ côi | Cô lập và điều tra |
| Chunk count lệch manifest | Parser/chunking khác hoặc batch thiếu | Kiểm tra pipeline version |
| ACL version cũ | Có nguy cơ lộ dữ liệu | Đồng bộ policy trước khi phục vụ |
| Tombstone nhưng vector còn | Xóa chưa hoàn tất | Tiếp tục deletion workflow |
| Citation trỏ tới source version mất | Không thể mở nguồn | Restore source hoặc đánh dấu citation unavailable |

Reconciliation không nên tự động xóa mọi record không tìm thấy metadata. Một record có thể thuộc batch đang chạy hoặc nguồn đã chuyển vùng. Cần dùng checkpoint, generation và trạng thái để quyết định repair, quarantine hay deletion.

## 23. Xử lý backup lỗi, thiếu hoặc không thể giải mã

Backup có thể hỏng, thiếu segment hoặc không thể giải mã do key rotation. Cần có nhiều điểm khôi phục và kiểm tra tính toàn vẹn.

Các bước:

1. Kiểm tra checksum/signature trước restore.
2. Xác nhận backup catalog và dependency.
3. Kiểm tra encryption key có thể sử dụng.
4. Chọn snapshot gần nhất đã qua validation.
5. Khôi phục trong môi trường cô lập.
6. Reconcile metadata và source.
7. Rebuild phần index không thể phục hồi.
8. Chạy retrieval và ACL test.
9. Ghi nhận phần dữ liệu không thể khôi phục và tác động nghiệp vụ.

Không ghi đè bản backup tốt bằng một bản export chưa được xác minh. Nên giữ nhiều generation backup và có quy trình kiểm tra tự động sau khi tạo.

## 24. Bảo mật và xử lý deletion ledger sau restore

Backup có thể chứa tài liệu đã bị xóa sau thời điểm backup. Do đó, restore phải áp dụng lại các yêu cầu xóa và thu hồi quyền mới nhất trước khi mở traffic.

Cần:

- Lưu deletion ledger ở nơi có thể truy cập độc lập với snapshot được restore.
- So sánh document ID/version trong snapshot với tombstone hiện hành.
- Không ingest hoặc upsert version đã revoked.
- Vô hiệu cache cũ và semantic cache.
- Đồng bộ ACL/policy từ hệ thống có thẩm quyền.
- Giữ audit trail cho các lần replay deletion.
- Kiểm thử tình huống tài liệu bị xóa sau snapshot nhưng trước restore.

Nếu không thể xác định chính xác dữ liệu nào đã bị xóa sau snapshot, không nên mở index phục vụ ngay. Có thể restore trong vùng cô lập, chạy reconciliation và rebuild các phạm vi không thể chứng minh an toàn.

## 25. Diễn tập khôi phục và runbook

Một quy trình backup chỉ đáng tin khi đã được thử khôi phục. Diễn tập nên được thực hiện định kỳ và sau thay đổi lớn về provider, schema hoặc ingestion pipeline.

Runbook có thể gồm:

1. Xác định sự cố và phạm vi ảnh hưởng.
2. Chọn recovery point phù hợp với RPO.
3. Khởi tạo môi trường khôi phục cô lập.
4. Kiểm tra backup, key và manifest.
5. Restore metadata/lineage và deletion ledger.
6. Restore source hoặc xác minh object version.
7. Restore snapshot vector hoặc rebuild index.
8. Reconcile và xử lý chênh lệch.
9. Chạy ACL, retrieval, citation và quality tests.
10. Đo thời gian thực tế so với RTO.
11. Chuyển traffic hoặc giữ dịch vụ ở chế độ giới hạn.
12. Ghi nhận kết quả diễn tập và cập nhật runbook.

Nên diễn tập ít nhất các tình huống: mất vector store, metadata database hỏng, mất object storage version, embedding model ngừng cung cấp, restore snapshot cũ có document đã bị xóa và reindex thất bại giữa batch.

## 26. Quan sát backup và reindex trong production

Các chỉ số vận hành nên bao gồm:

- Thời điểm backup gần nhất và backup age.
- Backup success/failure và checksum validation.
- Số source document/version được bảo vệ.
- Số metadata record và lineage edge.
- Snapshot generation ID.
- Reindex batch count, progress và failure.
- Document/chunk/vector count theo generation.
- Embedding request, token, cost và rate-limit.
- Thời gian parse, chunk, embed và upsert.
- Số orphan, missing vector và tombstone chưa áp dụng.
- Thời gian restore thực tế.
- RPO/RTO đạt hay không.
- Retrieval quality và ACL test result sau cutover.

Không log nội dung tài liệu hoặc secret để theo dõi tiến độ. Dùng generation ID, batch ID, document ID được bảo vệ, count, checksum và error code.

Cảnh báo nên được phát khi backup quá hạn, backup verification thất bại, reindex không tiến triển, số orphan tăng, deletion ledger chưa replay hoặc generation mới chưa đạt validation.

## 27. Những lỗi triển khai thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ backup vector store | Không có nguồn hoặc lineage để rebuild | Backup source và metadata |
| Chỉ backup file nguồn | Mất cấu hình tạo chunk/embedding | Version hóa ingestion manifest |
| Coi replication là backup | Lỗi logic hoặc xóa lan sang replica | Giữ backup có retention độc lập |
| Snapshot không nhất quán | Metadata và vector lệch generation | Dùng checkpoint/generation ID |
| Không lưu model revision | Không tái tạo được embedding tương thích | Pin model và dimension |
| Reindex trực tiếp collection đang phục vụ | Downtime hoặc index nửa chừng | Dùng generation mới và cutover |
| Bỏ qua ACL khi restore | Có thể lộ dữ liệu ngoài quyền | Đồng bộ policy trước khi mở traffic |
| Không replay deletion ledger | Tài liệu đã xóa xuất hiện lại | Áp dụng tombstone sau restore |
| Không kiểm tra source checksum | Rebuild từ file sai phiên bản | Verify checksum và object version |
| Chỉ so sánh số vector | Không phát hiện sai nội dung hoặc metadata | Reconcile lineage và chạy query set |
| Không diễn tập restore | RTO thực tế vượt mục tiêu | Thực hiện recovery drill |
| Ghi secret trong manifest | Lộ credential qua backup | Dùng secret manager reference |

## 28. Quy trình triển khai

Có thể triển khai theo thứ tự:

1. Xác định RPO/RTO cho source, metadata, index và manifest.
2. Lập inventory các kho dữ liệu và phụ thuộc.
3. Chuẩn hóa document ID, source version, chunk ID và vector ID.
4. Thiết lập versioning, checksum và backup cho source.
5. Backup metadata, ACL, lineage và deletion ledger.
6. Tạo manifest ingestion có version cho parser, chunking, embedding và vector schema.
7. Thiết lập snapshot/export vector store theo khả năng provider.
8. Tạo checkpoint và generation ID cho batch ingestion.
9. Xây dựng quy trình restore theo thứ tự phụ thuộc.
10. Tạo pipeline reindex vào collection/generation mới.
11. Đồng bộ thay đổi nguồn và deletion event trong lúc rebuild.
12. Chạy reconciliation, ACL, retrieval và citation tests.
13. Cutover bằng alias hoặc routing có khả năng rollback.
14. Diễn tập các kịch bản sự cố và đo RPO/RTO.
15. Theo dõi backup age, reindex progress, orphan records và retrieval quality.

Nên bắt đầu bằng một tập dữ liệu nhỏ có manifest đầy đủ, backup rồi restore trong môi trường thử nghiệm. Khi đã chứng minh có thể tái lập cùng source version, chunking và embedding configuration, mới mở rộng quy trình cho toàn bộ corpus.

## 29. Checklist trước khi phát hành

- RPO và RTO được xác định cho từng nhóm dữ liệu.
- Đã lập inventory source, metadata, lineage, index, cache và manifest.
- File nguồn có version và checksum.
- Metadata có document ID, tenant, source revision và ACL version.
- Có mapping từ document version tới chunk/vector ID.
- Parser, normalization, chunking và embedding config được version hóa.
- Model revision, dimension và distance metric được pin.
- Manifest không chứa secret; chỉ tham chiếu secret manager.
- Backup có mã hóa, retention và quyền truy cập được kiểm soát.
- Bản backup nằm ngoài failure domain cần bảo vệ.
- Có checkpoint/generation ID cho batch ingestion.
- Snapshot source, metadata và vector được đối chiếu về tính nhất quán.
- Deletion ledger được lưu độc lập và replay sau restore.
- Reindex tạo generation mới và không ghi đè index đang phục vụ.
- Thay đổi phát sinh trong lúc rebuild được replay hoặc xử lý theo freeze window.
- ACL, tenant filter và citation được kiểm tra trước cutover.
- Retrieval quality được so sánh với baseline.
- Có phương án rollback generation.
- Đã diễn tập restore và đo RPO/RTO thực tế.
- Có cảnh báo backup quá hạn, reindex lỗi và reconciliation bất thường.
- Audit log không chứa nội dung tài liệu hoặc secret.

Sao lưu và tái lập chỉ mục cần được xem là một quy trình có kiểm soát phiên bản. Nguồn tài liệu bảo đảm khả năng tái tạo, metadata và lineage xác định dữ liệu nào thuộc về nguồn nào, còn manifest mô tả chính xác parser, chunking, embedding và schema đã tạo ra index. Khi kết hợp backup có thể kiểm chứng, checkpoint nhất quán, deletion ledger, reindex sang generation mới và kiểm tra ACL cùng retrieval trước cutover, ứng dụng Spring AI RAG có thể phục hồi sau sự cố mà vẫn giữ được tính toàn vẹn và quyền truy cập của dữ liệu.

## Tài liệu tham khảo

- [Spring AI — Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI — Document Readers](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html#_document_readers)
- [Spring AI — Document Transformers](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html#_document_transformers)
- [Spring AI — Embedding Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)

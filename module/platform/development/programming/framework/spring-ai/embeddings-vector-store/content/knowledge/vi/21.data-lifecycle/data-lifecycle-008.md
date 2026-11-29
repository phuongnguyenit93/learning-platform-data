# Sao lưu, khôi phục và kiểm tra tính tương thích của dữ liệu vector

Một hệ thống tìm kiếm ngữ nghĩa thường lưu dữ liệu ở nhiều nơi: tài liệu nguồn, metadata nghiệp vụ, chunk đã chuẩn hóa, embedding, vector index và cấu hình của backend. Sao lưu riêng bảng vector hoặc riêng collection chưa chắc đủ để khôi phục một hệ thống RAG hoạt động đúng. Bạn còn cần biết vector được tạo từ model nào, dimension và metric nào, chunker phiên bản nào, metadata có schema gì và các thay đổi nguồn nào đã được xử lý đến thời điểm snapshot.

Với module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, hãy xem vector store là một search projection của dữ liệu nguồn. Có thể khôi phục projection từ snapshot backend hoặc xây dựng lại từ nguồn chuẩn, nhưng hai cách có thời gian, chi phí và độ chính xác khác nhau. Một kế hoạch tốt phải xác định được điểm nhất quán giữa nguồn và index, kiểm tra tương thích trước khi restore, rồi chạy các kiểm thử dữ liệu và truy vấn trước khi đưa hệ thống trở lại phục vụ.

## 1. Vì sao dữ liệu vector cần chiến lược backup riêng?

Vector store không chỉ chứa một cột embedding. Một bản ghi thường có ID, vector, nội dung chunk và metadata. Hệ thống còn phụ thuộc vào cấu hình collection/table, dimension, distance metric, index, filter schema và phiên bản embedding model.

Ví dụ một tài liệu nghiệp vụ có thể được biểu diễn như sau:

~~~text
Tài liệu nguồn: handbook-42, revision 8
  ├── Chunk 1: ID handbook-42:v8:chunk-001
  │     ├── text
  │     ├── embedding[1536]
  │     └── metadata: tenantId, page, headingPath, revision
  ├── Chunk 2: ID handbook-42:v8:chunk-002
  │     ├── text
  │     ├── embedding[1536]
  │     └── metadata
  └── Chunk 3: ID handbook-42:v8:chunk-003
        ├── text
        ├── embedding[1536]
        └── metadata
~~~

Nếu chỉ còn vector mà mất source document, bạn có thể vẫn tìm thấy chunk nhưng không thể xác minh revision, đọc lại nội dung chuẩn hoặc áp dụng quyền hiện tại. Nếu còn source nhưng mất embedding, bạn có thể re-embed, nhưng cần model tương thích và phải trả chi phí xử lý lại. Nếu còn cả dữ liệu nhưng mất cấu hình collection hoặc alias, ứng dụng có thể không kết nối được index sau restore.

Một kế hoạch backup cần bảo vệ ít nhất:

- **Nguồn chuẩn:** file, record nghiệp vụ, phiên bản và trạng thái tài liệu.
- **Search projection:** chunk text, ID, vector và metadata đã lập chỉ mục.
- **Cấu hình lưu trữ:** schema, collection, dimension, metric, index và alias.
- **Checkpoint đồng bộ:** revision nguồn hoặc event/outbox offset đã được xử lý.
- **Mô tả pipeline:** embedding model/version, preprocessing, chunker version và metadata schema.
- **Quyền và cấu hình vận hành:** roles, policies, secret reference, encryption key reference và network configuration cần để khôi phục.

## 2. Phân biệt backup, restore và rebuild

Ba thao tác này có mục tiêu khác nhau:

| Thao tác | Ý nghĩa | Khi sử dụng |
|---|---|---|
| Backup | Tạo bản sao có thể dùng để phục hồi một trạng thái dữ liệu tại thời điểm xác định. | Phòng lỗi thao tác, hỏng dữ liệu, mất hạ tầng hoặc rollback. |
| Restore | Nạp bản backup vào môi trường đích và khôi phục cấu hình/dữ liệu. | Khôi phục sau sự cố hoặc tạo môi trường DR/test. |
| Rebuild/reindex | Tạo lại chunk, embedding và vector index từ nguồn chuẩn. | Snapshot không còn tương thích, đổi model/chunker hoặc cần tái tạo projection. |

Backup/restore thường nhanh hơn rebuild vì có thể giữ nguyên vector đã tạo và index đã xây dựng. Rebuild hữu ích khi cần đổi embedding model, thay chunking hoặc khi snapshot không thể dùng trên phiên bản backend đích. Rebuild cần nguồn chuẩn, pipeline có thể tái lập và thời gian gọi embedding provider.

Không nên coi snapshot vector store là bản sao đầy đủ của hệ thống nghiệp vụ. Snapshot chỉ bảo vệ những gì backend ghi vào snapshot; nguồn tài liệu bên ngoài, quyền truy cập, event queue và cấu hình ứng dụng có thể nằm ở hệ thống khác.

## 3. Xác định RPO và RTO trước khi chọn công cụ

Hai mục tiêu phục hồi cần được định nghĩa trước:

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng thời gian hoặc số event.
- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục dịch vụ về trạng thái có thể phục vụ.

Ví dụ:

| Mục tiêu | Ví dụ | Hệ quả thiết kế |
|---|---|---|
| RPO 15 phút | Chấp nhận index chậm hơn nguồn tối đa khoảng 15 phút. | Snapshot định kỳ kết hợp outbox/CDC replay có thể phù hợp. |
| RTO 1 giờ | Tìm kiếm phải hoạt động lại trong một giờ. | Cần đo thời gian restore, khởi tạo index, replay event và warm-up. |
| Rebuild trong 8 giờ | Có thể tái tạo toàn bộ vector từ source trong 8 giờ. | Rebuild là phương án DR dự phòng nếu snapshot hỏng hoặc không tương thích. |

Đây là các con số minh họa. Hãy xác định RPO/RTO theo mức độ quan trọng của dữ liệu, chi phí downtime và tốc độ re-embedding thực tế. Đừng chỉ đo thời gian lệnh restore hoàn tất; RTO kết thúc khi query path, filter và authorization đã được xác minh.

## 4. Tách nguồn chuẩn và vector projection

Trong kiến trúc RAG, nguồn chuẩn thường là database nghiệp vụ hoặc object storage. Vector store chứa dữ liệu phục vụ tìm kiếm, có thể tái tạo từ nguồn chuẩn.

~~~mermaid
flowchart TD
    A["Source of truth"] --> B["Outbox / CDC checkpoint"]
    B --> C["Ingestion pipeline"]
    C --> D["Extract + normalize + chunk"]
    D --> E["EmbeddingModel"]
    E --> F["VectorStore projection"]
    A --> G["Source backup"]
    F --> H["Vector snapshot / database backup"]
    I["Pipeline manifest"] --> G
    I --> H
~~~

Nguồn chuẩn và vector store có thể ở hai hệ thống khác nhau, vì vậy hai snapshot độc lập không tự động đại diện cho cùng một thời điểm logic. Ví dụ, nguồn đã có revision 20 nhưng ingestion mới xử lý đến revision 18. Nếu backup hai nơi mà không lưu checkpoint, sau restore rất khó biết cần replay những thay đổi nào.

### 4.1. Tạo checkpoint nhất quán

Một cách thực tế là dùng outbox/CDC hoặc event log bền vững:

1. Ghi nhận event ID hoặc offset nguồn tại thời điểm bắt đầu backup.
2. Chờ ingestion worker xử lý đến một watermark đã chọn, hoặc ghi rõ watermark cuối cùng đã hoàn tất.
3. Tạo snapshot nguồn và snapshot vector store, đồng thời lưu watermark/checkpoint.
4. Tiếp tục nhận thay đổi mới trong lúc backup nếu hệ thống hỗ trợ.
5. Sau restore, nạp snapshot rồi replay event sau watermark theo thứ tự và bằng thao tác idempotent.

Nếu không có event log hoặc checkpoint bền vững, có thể tạm dừng ghi nguồn và ingestion trong cửa sổ backup để tạo một điểm nhất quán đơn giản hơn. Cách này giảm độ phức tạp nhưng có thể làm chậm cập nhật dữ liệu.

### 4.2. Tránh khôi phục vector cũ rồi bỏ sót thay đổi mới

Giả sử snapshot vector store có checkpoint **event-900**, trong khi nguồn đã phát sinh đến **event-945**. Sau khi restore, cần replay từ **event-901** đến **event-945**. Worker phải kiểm tra revision, deduplicate event và bỏ qua event cũ hơn revision đang active.

Không dùng thời gian đồng hồ làm checkpoint duy nhất nếu event có thể đến trễ hoặc timestamp không phản ánh thứ tự commit. Ưu tiên sequence, LSN, CDC offset hoặc event ID có thứ tự được hệ thống đảm bảo.

## 5. Manifest mô tả tính tương thích của backup

Mỗi bộ backup nên đi kèm một manifest nhỏ, có version và được lưu cùng snapshot. Manifest không thay thế dữ liệu backend; nó giúp xác định điều kiện để restore hoặc rebuild.

Ví dụ:

~~~yaml
backupId: vector-backup-2026-11-28-001
createdAt: 2026-11-28T10:00:00Z
source:
  system: knowledge-db
  checkpoint: outbox-event-900
vectorStore:
  backend: pgvector
  serverVersion: PostgreSQL-18
  extensionVersion: recorded-from-deployment
  schema: public
  table: vector_store
  dimensions: 1536
  distanceMetric: cosine
embedding:
  provider: configured-provider
  model: embedding-model-name
  modelRevision: model-revision-id
  dimensions: 1536
chunking:
  version: semantic-v3
  tokenizer: tokenizer-revision
  chunkSizeTokens: 450
  overlapTokens: 50
metadataSchemaVersion: "4"
applicationBuild: git-commit-or-release
backupFormatVersion: "1"
~~~

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Không ghi API key, password, private key hoặc secret trực tiếp vào manifest. Chỉ lưu tên secret/version reference nếu cần để khôi phục cấu hình.

Manifest nên ghi thêm collection alias, index type/parameters, quantization, shard/replica configuration, ID format, filter schema và checksum của các file backup khi backend có các thuộc tính đó.

## 6. Những thành phần phải tương thích khi restore

Không chỉ so sánh phiên bản database. Hãy kiểm tra cả dữ liệu vector và pipeline tạo vector.

| Thành phần | Điều cần xác minh | Rủi ro nếu không khớp |
|---|---|---|
| Backend/server | Phiên bản nguồn, phiên bản đích và backup tool tương thích. | Snapshot không thể restore hoặc format không được hỗ trợ. |
| Extension | pgvector package và extension version có trên máy đích. | Không tạo được type, operator hoặc index cần thiết. |
| Vector dimension | Dimension collection/table khớp vector đã lưu và model query. | Insert/search bị từ chối hoặc query không hợp lệ. |
| Embedding model | Provider, model ID, revision và output options. | Vector query khác embedding space với vector lưu trữ. |
| Distance metric | Cosine, dot product, L2 hoặc metric khác khớp cấu hình index. | Ranking thay đổi hoặc index không phục vụ query đúng cách. |
| Preprocessing | Chuẩn hóa Unicode, làm sạch text, template/prefix document/query. | Vector mới không tương thích với vector cũ. |
| Chunker | Version, tokenization, size, overlap và quy tắc giữ cấu trúc. | Rebuild tạo ID/chunk khác, số lượng vector khác. |
| Metadata schema | Tên field, kiểu dữ liệu, filter và quyền truy cập. | Query filter không hoạt động hoặc trả sai phạm vi dữ liệu. |
| ID strategy | UUID/string, deterministic ID và quy tắc chunk ID. | Duplicate, không thể upsert hoặc xóa sai bản ghi. |
| Index configuration | HNSW/IVFFlat, metric operator class, payload/scalar index. | Query chậm hoặc recall thay đổi sau restore. |
| Encryption/access | KMS key, secret, role, policy và network. | Có backup nhưng không đọc/khôi phục được hoặc dữ liệu bị lộ. |

Hai model có cùng dimension không có nghĩa là tương thích ngữ nghĩa. Nếu model revision hoặc preprocessing thay đổi, hãy coi đó là thay đổi embedding space và đánh giá khả năng re-embed/reindex.

## 7. Sao lưu PostgreSQL và PGvector

Với **PgVectorStore**, vector thường được lưu trong bảng PostgreSQL dưới dạng cột vector, cùng text và metadata. Backup PostgreSQL phù hợp có thể bảo vệ bảng, dữ liệu vector, metadata, schema và định nghĩa index.

### 7.1. Logical backup bằng pg_dump

**pg_dump** tạo bản export nhất quán của một database ngay cả khi có hoạt động đọc/ghi đồng thời. Định dạng custom (**-Fc**) phù hợp khi cần dùng **pg_restore** để chọn đối tượng, sắp thứ tự hoặc restore song song.

~~~bash
pg_dump -Fc --no-owner --no-acl -d knowledge_db -f knowledge_db.dump

# Xem danh sách đối tượng trong archive trước khi restore
pg_restore --list knowledge_db.dump

# Tạo database khôi phục riêng
createdb knowledge_restore

# Khôi phục schema và dữ liệu
pg_restore --no-owner --no-acl -d knowledge_restore knowledge_db.dump
~~~

Ví dụ trên giả định user có quyền phù hợp và database đích đã được tạo. **--no-owner**/**--no-acl** phù hợp khi quyền sở hữu và grants sẽ được cấu hình riêng ở môi trường đích; không dùng chúng nếu cần khôi phục chính xác ownership/ACL của hệ thống nguồn.

**pg_dump** chỉ dump một database. Các đối tượng toàn cluster như role và tablespace cần được quản lý riêng, ví dụ:

~~~bash
pg_dumpall --globals-only > postgres-globals.sql
~~~

Hãy bảo vệ file globals vì có thể chứa thông tin nhạy cảm về role và quyền. Logical dump không phải cơ chế point-in-time recovery và không chứa chuỗi WAL cần để replay đến một thời điểm tùy chọn.

### 7.2. Kiểm tra extension pgvector

Máy đích phải cài package/binary extension pgvector tương thích với PostgreSQL trước khi restore các object phụ thuộc extension. Sau restore, kiểm tra:

~~~sql
SELECT extname, extversion
FROM pg_extension
WHERE extname = $$vector$$;

SELECT column_name, data_type, udt_name
FROM information_schema.columns
WHERE table_schema = $$public$$
  AND table_name = $$vector_store$$;
~~~

Nếu extension chưa có trong database đích và không được tạo từ archive, tạo theo quy trình migration:

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
~~~

Kiểm tra schema thực tế của **PgVectorStore**: tên schema/table, ID type, dimension, metadata type, index và các cột bổ sung có thể khác theo cấu hình. Không giả định mọi dự án đều dùng bảng **vector_store** mặc định.

### 7.3. Physical backup và Point-in-Time Recovery

Với yêu cầu RPO thấp và database lớn, PostgreSQL hỗ trợ base backup kết hợp WAL archiving. Khi phục hồi, khôi phục base backup rồi replay WAL đến thời điểm mong muốn. Cách này có thể khôi phục toàn bộ database cluster tới một thời điểm trong khoảng WAL còn lưu.

| Logical backup (pg_dump) | Base backup + WAL/PITR |
|---|---|
| Export schema/data của một database. | Sao lưu ở mức file/cluster và replay WAL. |
| Có thể chọn đối tượng khi restore với custom/directory format. | Phục hồi toàn cluster theo timeline/target time. |
| Phù hợp export, migration, restore chọn lọc. | Phù hợp disaster recovery và RPO thấp. |
| Không dùng WAL để phục hồi tới một thời điểm. | Cần base backup hợp lệ và đầy đủ WAL liên quan. |

Không coi việc sao chép thư mục data đang chạy bằng file copy thông thường là một physical backup hợp lệ. Dùng **pg_basebackup** hoặc quy trình low-level backup API được PostgreSQL hỗ trợ; bảo đảm WAL cần thiết được archive và kiểm tra.

### 7.4. Index có thể cần được kiểm tra hoặc xây dựng lại

Logical restore có thể tái tạo index từ DDL trong archive, nhưng quá trình tạo index tiêu tốn thời gian và tài nguyên. Sau restore hoặc bulk load, kiểm tra index tồn tại, operator class đúng metric và query plan sử dụng index khi phù hợp. Chạy **ANALYZE** để cập nhật thống kê. Với physical restore, index data nằm trong backup nhưng vẫn cần xác minh extension version, tính toàn vẹn và hiệu năng trên máy đích.

## 8. Sao lưu và khôi phục Qdrant

Qdrant cung cấp snapshot cho collection và full storage snapshot. Collection snapshot chứa cấu hình collection, points và payload của collection tại một thời điểm. Collection aliases không nằm trong collection snapshot nên phải lưu và khôi phục riêng.

### 8.1. Tạo collection snapshot

Ví dụ tạo snapshot qua REST API:

~~~bash
curl -X POST \
  "http://localhost:6333/collections/knowledge_chunks/snapshots" \
  -H "api-key: $QDRANT_API_KEY"
~~~

Tải snapshot về kho backup:

~~~bash
curl -X GET \
  "http://localhost:6333/collections/knowledge_chunks/snapshots/$SNAPSHOT_NAME" \
  -H "api-key: $QDRANT_API_KEY" \
  --output knowledge_chunks.snapshot
~~~

Các biến trong ví dụ cần được cung cấp qua secret manager hoặc môi trường bảo mật; không ghi API key vào script hoặc log.

Trong deployment distributed, collection snapshot phải được tạo trên từng node có shard dữ liệu cần bảo vệ. Một snapshot từ một node chỉ chứa phần dữ liệu trên node đó. Hãy lưu mapping node/shard và manifest để biết snapshot nào ghép thành một bộ backup hoàn chỉnh.

### 8.2. Khôi phục collection snapshot

Có thể upload snapshot lên collection đích:

~~~bash
curl -X POST \
  "http://localhost:6333/collections/knowledge_chunks_restored/snapshots/upload?priority=snapshot" \
  -H "api-key: $QDRANT_API_KEY" \
  -H "Content-Type: multipart/form-data" \
  -F "snapshot=@knowledge_chunks.snapshot"
~~~

Khi tạo collection mới từ snapshot, **priority=snapshot** yêu cầu snapshot là nguồn dữ liệu ưu tiên. Nếu restore vào node/collection không rỗng, hãy hiểu rõ lựa chọn priority: **replica** ưu tiên dữ liệu hiện có, **snapshot** ưu tiên snapshot, còn **no_sync** dành cho tình huống vận hành chuyên biệt.

Qdrant giới hạn tương thích snapshot giữa các cluster ở cùng minor version hoặc minor version kế tiếp theo tài liệu hiện hành. Kiểm tra phiên bản source/target trước khi restore; không suy ra rằng snapshot của một major/minor bất kỳ sẽ dùng được ở target mới nhất.

### 8.3. Collection snapshot và full storage snapshot

| Loại snapshot | Bao gồm | Giới hạn cần nhớ |
|---|---|---|
| Collection snapshot | Cấu hình collection, points và payload của collection. | Không chứa alias; distributed cần snapshot từng node. |
| Full storage snapshot | Toàn bộ storage và alias. | Chỉ phù hợp single-node; khôi phục qua Qdrant CLI lúc startup. |
| Qdrant Cloud backup | Backup cấp cluster do dịch vụ quản lý. | Kiểm tra tính năng/retention theo gói và môi trường Cloud. |

Không dùng full storage snapshot single-node làm phương án backup cho cluster distributed. Với Qdrant Cloud, xem hướng dẫn backup/restore của Cloud thay vì giả định mọi thao tác CLI self-hosted đều khả dụng.

## 9. Sao lưu và khôi phục Milvus

Milvus có công cụ riêng là **Milvus Backup**, cung cấp CLI và HTTP API để backup/restore collection. Phiên bản Milvus Backup độc lập với phiên bản server Milvus; phải kiểm tra tương thích của cả hai.

### 9.1. Tạo backup collection

Ví dụ theo CLI Milvus Backup 0.6.x:

~~~bash
./milvus-backup check --config configs/backup.yaml

./milvus-backup create \
  --filter knowledge_chunks \
  -n knowledge_backup_001 \
  --config configs/backup.yaml

./milvus-backup get \
  -n knowledge_backup_001 \
  --config configs/backup.yaml
~~~

File cấu hình phải phản ánh đúng endpoint Milvus, management endpoint, object storage đang dùng và nơi lưu backup. Kiểm tra kết nối trước khi tạo backup. Bảo toàn toàn bộ thư mục backup trong object storage; không chỉ sao chép một vài file metadata.

Với Milvus Backup 0.6.0, **format=auto** chọn snapshot cho Milvus 3.0 và binlog cho các phiên bản Milvus 2.x được hỗ trợ. Backup/restore chính thức cho Milvus 3.0 bắt đầu từ Milvus 3.0.1. Kiểm tra ma trận tương thích và dùng binary/configuration đúng release; không áp dụng lệnh 0.5.x cho 0.6.x nếu chưa theo hướng dẫn nâng cấp.

### 9.2. Khôi phục collection

Ví dụ restore collection với hậu tố **_restored**:

~~~bash
./milvus-backup restore \
  --filter knowledge_chunks_restored \
  -n knowledge_backup_001 \
  -s _restored \
  --config configs/backup.yaml
~~~

Trong CLI, **--filter** được áp dụng sau khi **-s** hoặc **--rename** đổi tên. Vì vậy, filter cần khớp tên collection đích. Một filter không khớp có thể không tạo collection dù lệnh kết thúc mà không báo lỗi rõ ràng; luôn kiểm tra collection sau restore.

### 9.3. Kiểm tra sau restore

Milvus khuyến nghị xác minh collection tồn tại, schema, entity count, giá trị scalar/vector mẫu và kết quả tìm kiếm. Nếu restore chưa tạo lại vector index, hãy tạo index đúng với schema trước khi load collection hoặc chạy truy vấn theo quy trình backend.

External collections có thể bị bỏ qua trong backup. Thành công của backup task không đồng nghĩa dữ liệu external đã được sao lưu; cần liệt kê và bảo vệ riêng các nguồn ngoài phạm vi công cụ.

## 10. SimpleVectorStore và snapshot JSON

**SimpleVectorStore** giữ dữ liệu trong bộ nhớ JVM. Implementation có **save(File)** và **load(File)** để serialize/khôi phục store qua JSON. Đây là tiện ích cho demo hoặc test, không phải hệ thống backup production.

~~~java
import java.io.File;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;

SimpleVectorStore store = SimpleVectorStore.builder(embeddingModel).build();

// Ghi snapshot JSON theo chủ đích của ứng dụng.
store.save(new File("./data/simple-vector-store.json"));

// Khi khởi động lại, tạo store và nạp snapshot.
SimpleVectorStore restored = SimpleVectorStore.builder(embeddingModel).build();
restored.load(new File("./data/simple-vector-store.json"));
~~~

Ứng dụng phải chủ động gọi **save** và **load**; không giả định thay đổi tự động được ghi xuống file. File JSON chứa text, metadata và vector nên cần bảo vệ như dữ liệu nhạy cảm. Nó không cung cấp transaction, replication, point-in-time recovery, backup đồng bộ giữa nhiều JVM hoặc cơ chế restore production.

## 11. Vai trò và giới hạn của Spring AI VectorStore

Spring AI cung cấp abstraction chung để thêm, cập nhật, xóa và tìm kiếm **Document**. **VectorStore** có **add**, **upsert**, **delete** và các phương thức similarity search; interface không cung cấp một API backup/restore portable dùng chung cho mọi backend.

Điều này có nghĩa:

- Với PGvector, dùng công cụ backup/restore của PostgreSQL.
- Với Qdrant, dùng collection/full storage snapshot hoặc backup managed phù hợp.
- Với Milvus, dùng Milvus Backup đúng phiên bản.
- Với SimpleVectorStore, dùng save/load JSON cho demo/test.
- Nếu muốn rebuild, dùng nguồn chuẩn và ingestion pipeline Spring AI.

### 11.1. Rebuild projection qua VectorStore

Nếu cần tạo lại index từ nguồn chuẩn, ứng dụng có thể đọc lại tài liệu, chunk và tạo **Document** rồi gọi **add**:

~~~java
List<Document> documents = sourceRepository.loadDocumentsForIndexing();
List<Document> chunks = chunker.splitAll(documents);

// Store tạo embedding bằng EmbeddingModel đã cấu hình.
vectorStore.add(chunks);
~~~

Nếu ứng dụng đã có vector tương thích và implementation hỗ trợ **upsert**, có thể gửi **EmbeddedDocument** để tránh tạo embedding lại. **upsert** replace theo ID trong các implementation hỗ trợ; không giả định mọi backend/version đều hỗ trợ giống nhau.

Rebuild cần ID ổn định, metadata đầy đủ và quy trình xóa chunk cũ. Nếu không, một lần chạy lại có thể tạo bản ghi trùng hoặc để lại chunk của revision cũ.

### 11.2. Khi nào không nên rebuild từ embedding model hiện tại?

Nếu model revision cũ đã ngừng cung cấp, preprocessing đã thay đổi hoặc vector cần giữ chính xác như trước, snapshot backend có thể là cách duy nhất để khôi phục đúng vector hiện có. Re-embedding từ model mới tạo một projection mới, không phải restore byte-for-byte trạng thái cũ.

Giữ lại model/version và cấu hình cần thiết nếu có yêu cầu tái lập chính xác. Nếu không thể giữ model cũ, hãy đánh dấu rebuild là migration sang embedding space mới và chạy đánh giá retrieval trước khi chuyển query traffic.

## 12. Quy trình restore tổng thể theo thứ tự

Một runbook có thể chia thành các giai đoạn sau:

1. **Xác định điểm phục hồi:** chọn backup ID, source checkpoint, thời điểm và RPO cần đạt.
2. **Cô lập môi trường đích:** restore vào database/collection mới hoặc namespace riêng để không ghi đè dữ liệu đang phục vụ.
3. **Kiểm tra tương thích:** server version, backup tool version, extension, dimension, metric, model và metadata schema.
4. **Khôi phục nguồn chuẩn:** restore database/file/object storage và roles/policies cần thiết.
5. **Khôi phục vector backend:** nạp snapshot/backup và cấu hình collection/table/index.
6. **Khôi phục manifest và checkpoint:** xác định revision/event cuối cùng đã nằm trong snapshot.
7. **Replay event còn thiếu:** xử lý event sau checkpoint bằng consumer idempotent và đúng thứ tự.
8. **Kiểm tra dữ liệu:** counts, IDs, metadata, vector dimension, sample checksum và revision.
9. **Kiểm tra truy vấn:** chạy known queries, filter, Top K và kiểm tra kết quả nguồn.
10. **Kiểm tra bảo mật:** tenant isolation, authorization, roles và access policy.
11. **Chuyển traffic:** dùng alias/config switch hoặc blue-green deployment sau khi các bước kiểm tra đạt.
12. **Theo dõi sau restore:** queue lag, indexing freshness, error rate, latency và log backend.

~~~mermaid
flowchart TD
    A["Chọn backup + checkpoint"] --> B["Kiểm tra version và compatibility"]
    B --> C["Restore source of truth"]
    C --> D["Restore vector snapshot"]
    D --> E["Replay event sau checkpoint"]
    E --> F["Verify count, ID, metadata, dimension"]
    F --> G["Run known-query + filter tests"]
    G --> H["Verify authorization"]
    H --> I["Switch alias / query traffic"]
    I --> J["Monitor freshness, latency, errors"]
~~~

Không chuyển traffic chỉ vì lệnh restore trả về thành công. Backend có thể đã nạp dữ liệu nhưng index chưa sẵn sàng, alias chưa được chuyển hoặc metadata filter chưa hoạt động.

## 13. Kiểm tra tính toàn vẹn sau restore

Một bộ kiểm tra nên kết hợp kiểm tra cấu trúc, số lượng và hành vi tìm kiếm.

| Nhóm kiểm tra | Ví dụ xác minh |
|---|---|
| Backup artifact | File đầy đủ, checksum đúng, manifest đọc được, không thiếu node/shard. |
| Collection/table | Tồn tại đúng tên, schema, dimension, metric và payload field. |
| Count | Số point/chunk theo collection, source ID và revision. |
| ID | Không thiếu ID dự kiến, không có duplicate ngoài thiết kế. |
| Metadata | Tenant, source, revision, page, chunk index và field filter có kiểu đúng. |
| Vector | Dimension đúng, không có NaN/infinity, kiểm tra sample norm và checksum nếu có. |
| Index | HNSW/IVFFlat hoặc index backend đã tồn tại và trạng thái sẵn sàng. |
| Alias/routing | Query service trỏ đến collection/index được restore. |
| Retrieval | Known query trả về chunk kỳ vọng trong Top K. |
| Authorization | Người dùng/tenant không thể thấy dữ liệu ngoài phạm vi. |
| Freshness | Revision active khớp checkpoint sau replay. |

### 13.1. Dùng known-query set

Trước backup, lưu một tập truy vấn kiểm thử với kết quả kỳ vọng: query text, tenant/filter, expected source ID hoặc chunk ID, Top K và metric đánh giá. Sau restore, chạy lại cùng tập đó.

Không yêu cầu mọi ANN result phải giống tuyệt đối nếu index được rebuild hoặc cấu hình approximate khác; hãy dùng Recall@K/overlap và kiểm tra các nguồn quan trọng. Nếu dùng exact search, có thể so sánh tập kết quả chính xác hơn.

### 13.2. Kiểm tra vector và embedding compatibility

Lấy mẫu các chunk có source/revision đã biết:

- Kiểm tra vector có đúng dimension.
- Kiểm tra model/version trong manifest khớp metadata hoặc cấu hình indexing.
- Nếu rebuild, tạo embedding mới từ cùng văn bản và model tương thích rồi so sánh vector theo tolerance phù hợp.
- Nếu model đã đổi, không yêu cầu vector mới bằng vector cũ; đánh giá retrieval như một migration mới.

Không chỉ kiểm tra dimension. Hai model cùng số chiều vẫn có thể tạo vector không thể so sánh trực tiếp.

## 14. Restore test và diễn tập disaster recovery

Backup chỉ đáng tin khi đã thử restore. Một lịch diễn tập có thể gồm:

- **Hàng ngày/định kỳ:** kiểm tra job backup, checksum, dung lượng và tuổi backup gần nhất.
- **Hàng tuần hoặc theo mức rủi ro:** restore một collection/database vào môi trường cô lập và chạy smoke test.
- **Theo quý hoặc trước nâng cấp lớn:** diễn tập end-to-end từ source restore đến query traffic, đo RTO và RPO thực tế.
- **Sau thay đổi model/schema/backend:** kiểm tra lại compatibility manifest và runbook.

Ghi nhận thời gian từng giai đoạn: download, restore database, restore collection, rebuild index, replay event, warm-up và verify. Dữ liệu đo được giúp biết RTO có khả thi hay không.

Một backup job thành công không chứng minh snapshot đọc được, version đích tương thích hoặc query service sẽ hoạt động sau restore. Chỉ restore drill mới kiểm tra được toàn bộ đường phục hồi.

## 15. Bảo vệ backup và dữ liệu nhạy cảm

Backup thường chứa toàn bộ nội dung chunk, metadata, vector và đôi khi cả thông tin quyền truy cập. Hãy áp dụng kiểm soát bảo mật tương đương hoặc chặt hơn môi trường nguồn.

- Mã hóa khi truyền và khi lưu; quản lý key qua KMS/secret manager.
- Giới hạn quyền đọc/ghi backup bucket theo service account và vai trò vận hành.
- Tách backup khỏi cùng failure domain với database/vector cluster.
- Bật versioning/object lock hoặc immutable retention khi yêu cầu chống xóa nhầm/ransomware.
- Không ghi API key, password hoặc token vào manifest, shell history hay log.
- Kiểm tra checksum và chữ ký/nguồn artifact trước khi restore.
- Xác định retention, legal hold và quy trình xóa backup theo chính sách dữ liệu.
- Bảo vệ file pg_dump, Qdrant snapshot, Milvus backup và JSON của SimpleVectorStore như dữ liệu nhạy cảm.

Khi restore sang môi trường test, cần kiểm tra chính sách dữ liệu: có cần mask hoặc loại bỏ thông tin cá nhân trước khi cho phép nhóm phát triển truy cập không?

## 16. Các lỗi thường gặp

- **Chỉ backup vector store:** mất nguồn chuẩn, quyền hoặc event log nên không thể khôi phục đầy đủ. Bảo vệ source, projection và checkpoint.
- **Snapshot nguồn và vector không cùng điểm logic:** sau restore có thể thiếu hoặc lặp event. Lưu watermark và replay event sau checkpoint.
- **Nghĩ Spring AI có API backup portable:** VectorStore không định nghĩa backup/restore chung. Dùng công cụ native của backend.
- **Restore snapshot bằng phiên bản backend bất kỳ:** format có thể không tương thích. Kiểm tra version source/target và backup tool.
- **Quên pgvector extension:** PostgreSQL restore không tạo được type/operator nếu extension binary chưa có. Cài extension tương thích và xác minh version.
- **Chỉ backup schema mà quên roles/global objects:** ứng dụng không có quyền kết nối hoặc truy vấn sau restore. Quản lý globals và grants riêng.
- **Qdrant collection snapshot nhưng quên alias:** collection tồn tại nhưng ứng dụng vẫn trỏ sai tên. Backup alias hoặc cấu hình routing riêng.
- **Chỉ snapshot một node Qdrant distributed:** thiếu shard trên node khác. Tạo snapshot theo từng node hoặc dùng backup phù hợp cluster.
- **Khôi phục Qdrant với priority mặc định không phù hợp:** dữ liệu snapshot có thể không được ưu tiên trên target mới. Chọn priority đúng cho kịch bản restore.
- **Dùng Milvus Backup sai phiên bản:** CLI/config không tương thích server. Pin backup tool và kiểm tra compatibility matrix.
- **Cho rằng Milvus backup bao gồm external collection:** một số collection ngoài phạm vi bị bỏ qua. Kiểm tra danh sách nguồn và backup riêng.
- **Không xác minh index sau Milvus restore:** collection có dữ liệu nhưng vector index chưa có. Tạo index phù hợp rồi load và kiểm tra search.
- **Dùng SimpleVectorStore JSON làm DR production:** snapshot thủ công và in-memory không có durability/HA. Dùng database hoặc backend có backup được hỗ trợ.
- **Rebuild bằng model mới nhưng coi là restore cũ:** vector space thay đổi. Ghi rõ đây là migration và đánh giá lại retrieval.
- **Chỉ kiểm tra số dòng:** count đúng nhưng metadata, vector, filter hoặc query có thể sai. Chạy known-query và authorization tests.
- **Không diễn tập restore:** backup có thể hỏng hoặc quá chậm để đạt RTO. Định kỳ restore vào môi trường cô lập.

## 17. Checklist backup và restore

- [ ] Xác định RPO, RTO và phạm vi dữ liệu cần bảo vệ.
- [ ] Xác định source of truth, vector projection và event/checkpoint đang sử dụng.
- [ ] Ghi manifest về backend, version, dimension, metric, model, chunker và metadata schema.
- [ ] Tạo checkpoint nhất quán giữa nguồn chuẩn và vector store.
- [ ] Chọn công cụ backup native theo backend: PostgreSQL, Qdrant, Milvus hoặc JSON demo.
- [ ] Bảo vệ schema, extension, roles, aliases, collection config và index settings cần thiết.
- [ ] Kiểm tra checksum, artifact completeness, version và khả năng đọc backup.
- [ ] Restore vào môi trường cô lập trước khi chuyển traffic.
- [ ] Kiểm tra count, IDs, revision, metadata, vector dimension và index readiness.
- [ ] Replay event sau checkpoint theo thứ tự và bằng thao tác idempotent.
- [ ] Chạy known-query, filter, Top K, source lookup và authorization tests.
- [ ] Đo thời gian restore thực tế và so với RTO.
- [ ] Theo dõi freshness, queue lag, latency và error rate sau khi chuyển traffic.
- [ ] Diễn tập restore định kỳ và cập nhật runbook sau mỗi lần thay đổi backend/model.

Khả năng khôi phục dữ liệu vector không chỉ phụ thuộc vào việc có một file snapshot. Bạn cần khôi phục đúng nguồn, đúng vector projection, đúng cấu hình model và index, rồi xác minh truy vấn hoạt động trong phạm vi quyền hợp lệ. Khi manifest, checkpoint và restore drill được duy trì cùng backup artifact, hệ thống Spring AI có thể phục hồi có kiểm soát hoặc rebuild projection mà không nhầm một index cũ với dữ liệu hiện hành.

## Tài liệu tham khảo

- [Spring AI Reference: Vector Databases and VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [PostgreSQL Documentation: pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html)
- [PostgreSQL Documentation: pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html)
- [PostgreSQL Documentation: Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html)
- [Qdrant Documentation: Snapshots](https://qdrant.tech/documentation/snapshots/)
- [Qdrant Documentation: Cloud Backups](https://qdrant.tech/documentation/cloud/backups/)
- [Milvus Documentation: Milvus Backup Overview](https://milvus.io/docs/milvus_backup_overview.md)
- [Milvus Documentation: Backup and Restore Commands](https://milvus.io/docs/milvus_backup_0_6_cli.md)
- [Milvus Documentation: Snapshot Backup and Restore](https://milvus.io/docs/snapshot-backup-and-restore.md)

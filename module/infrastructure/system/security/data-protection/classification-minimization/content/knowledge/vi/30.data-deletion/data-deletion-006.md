# Delete search index: Xóa dữ liệu tìm kiếm có kiểm chứng, không để tái xuất hiện

> **Chương:** Data deletion  
> **Chủ đề:** Delete search index  
> **Bối cảnh:** Trong mô-đun SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION, người học thiết kế phân loại và tối thiểu hóa dữ liệu từ kiểm kê, nhãn nhạy cảm, mục đích và phạm vi chia sẻ đến masking, retention, xóa, bảo vệ log, bản sao và dữ liệu thử nghiệm. Bài này đi sâu vào **xóa tài liệu hoặc cả chỉ mục tìm kiếm, xử lý bản sao dẫn xuất và chống tái lập dữ liệu đã phải loại bỏ**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **delete document from index, remove field, delete by query, drop whole index, expire search data, revoke search access** và **secure disposal**.
2. Giải thích sự khác biệt giữa **biến mất khỏi kết quả truy vấn**, **đánh dấu xóa/không còn khả kiến**, **thu hồi dung lượng khi segment merge**, **xóa bản snapshot** và **xóa vật lý có bằng chứng**.
3. Kiểm kê dữ liệu tìm kiếm có thể nằm tại **inverted index, stored fields, doc values, term vectors, highlight cache, suggest index, search-as-you-type, vector index, OCR text, embeddings, replicas, snapshots và external search provider**.
4. Thiết kế **deletion request/decision, retention và preservation hold**, mapping chính xác tenant–asset–document–index, action scope và dữ liệu phải giữ riêng.
5. Dùng **deletion ledger/tombstone, event versioning, CDC, outbox, reindex filter, read fence và consumer reconciliation** để chặn index bị tái nạp sau khi xóa.
6. Đọc các ví dụ REST API tìm kiếm, SQL, Java/Spring Boot và pseudo policy; hiểu những ví dụ không thay thế hợp đồng phiên bản của từng sản phẩm.
7. Phân biệt **xác nhận request thành công**, **search visibility được kiểm tra**, **bản sao đã được đối soát** và **cam kết physical erasure**.
8. Viết test âm tính cross-tenant, retry, race, alias swap, snapshot restore, vector search, OCR và quyền truy cập để kiểm chứng deletion.
9. Đưa ra kế hoạch xóa search index thực tế cho một hệ thống hồ sơ giao vận, có owner, per-target evidence, hạn chế residual risk và follow-up.

## 1. “Delete search index” chính xác là xóa điều gì?

Thuật ngữ **Delete search index** có thể mang nhiều nghĩa trong cuộc thảo luận kỹ thuật:

- **Xóa một document khỏi một index cụ thể:** một bản ghi không còn xuất hiện khi query index đó sau điều kiện visibility có hiệu lực.
- **Xóa mọi bản index của một record/subject:** nhiều document, nhiều index versions, aliases, tenants, partitions và derived text/vector copies phải được xử lý.
- **Loại một field khỏi tài liệu được tìm kiếm:** sửa mapping/projection và xây lại những document bị ảnh hưởng; không chỉ ẩn field ở UI.
- **Xóa cả index:** tháo toàn bộ cấu trúc index, tài liệu và metadata thuộc một physical index cụ thể theo cơ chế engine.
- **Hết hạn một search dataset:** ngừng phục vụ, quản lý retention và disposition của index, replicas, snapshots, caches và external copies.
- **Chặn quyền tìm kiếm:** không cho actor hoặc service query những bản đang tồn tại, **không đồng nghĩa** đã xóa index.

Trong vận hành, nếu yêu cầu “xóa khách hàng A khỏi tìm kiếm” mà đội kỹ thuật chỉ chạy lệnh delete trên một index alias hiện tại, kết quả có thể sai: bản A còn trong **index phiên bản cũ, vector store, autocomplete, audit search, snapshot hoặc index đang được backfill**.

**Trước khi chạy lệnh, phải chốt scope ở mức business asset, data subject/cohort, tenant, fields, copies, retention và điều kiện xác minh.**

### 1.1. Kết quả mong muốn có thể khác nhau

| Yêu cầu nghiệp vụ | Target kỹ thuật | Điều cần chứng minh |
| --- | --- | --- |
| “Không còn thấy số liên hệ trên tìm kiếm” | Field projection, source pipeline, search indices | Raw field không còn searchable/returnable theo policy |
| “Xóa hồ sơ X khỏi tính năng tra cứu” | All searchable documents/aliases/cache của X | Không còn truy xuất X qua các đường tìm kiếm được duyệt |
| “Ngừng chức năng search cũ” | Specific physical index + consumers | Index không còn được phục vụ, không có job tái tạo trái policy |
| “Xóa dữ liệu hết retention” | Source + indices + copies có liên quan | Disposition per target theo retention/hold |
| “Hạn chế tạm vì đang tranh chấp” | Read access + writes vào search projection | Không mở raw usage, nhưng không phá chứng cứ được giữ hợp lệ |
| “Đảm bảo không thể khôi phục dữ liệu nhạy cảm” | Keys, segments, replicas, snapshots, external copies | Phải đánh giá phương pháp/khả năng chứng minh, không suy từ một DELETE |

## 2. Vì sao search index là một bản sao dữ liệu cần quản trị?

Một search engine thường **chuyển nội dung gốc thành cấu trúc phục vụ truy vấn**: token, postings, stored fields, doc values, term vectors, điểm vector và các bản tối ưu cho tìm kiếm. Đây là **dữ liệu dẫn xuất**, không phải một cache vô hại chỉ vì không thấy toàn bộ plaintext trong giao diện.

Ví dụ nguồn Order Service có địa chỉ, ghi chú và chứng từ giao hàng. Search pipeline có thể tạo:

~~~text
DB orders
  -> CDC / ETL / indexing worker
  -> order_search_v4
      -> full-text terms
      -> indexed keywords
      -> stored fields / source payload
      -> highlights, facets, suggestions
  -> document_search_v3
      -> OCR text
      -> attachment preview metadata
  -> semantic_search_v2
      -> text chunks + embeddings
  -> search snapshots / replicas
~~~

Chỉ xóa row trong DB nguồn có thể không xóa các bản tìm kiếm nếu connector đã ngừng, event bị mất, quyền thiếu hoặc job reindex đọc snapshot cũ.

### 2.1. Những dữ liệu vẫn có thể nhạy cảm sau biến đổi

- **Tokenized terms:** một từ hiếm trong tên/địa chỉ có thể góp phần nhận diện.
- **Keyword/facet:** số điện thoại, email, mã case hoặc trạng thái có thể xuất hiện ở term dictionary.
- **Autocomplete/suggest:** chuỗi tiền tố đã được lập chỉ mục có thể tiết lộ tên, ID hoặc địa chỉ.
- **Stored field / _source tương đương:** có thể giữ nguyên raw JSON để trả hit hoặc highlight.
- **Doc values/aggregations:** có thể dùng các giá trị trước đó ngay cả khi không hiển thị source.
- **OCR text và snippet:** bản văn của PDF/ảnh gốc, có thể nhạy cảm như tài liệu gốc.
- **Embeddings:** không nhất thiết lưu nguyên câu chữ nhưng vẫn có thể mang thông tin liên kết hoặc suy luận.
- **Metadata:** tenantRef, subjectRef, hồ sơ liên quan, thời gian và vị trí lưu có thể nhạy cảm.

Không tự gắn nhãn **Public** cho search data chỉ vì đã tokenize hoặc vectorize.

## 3. Threat model cho thao tác xóa chỉ mục

| Rủi ro | Ví dụ | Mục tiêu kiểm soát |
| --- | --- | --- |
| Search API trả dữ liệu đã hết mục đích | Courier đã hoàn thành chuyến vẫn tìm ra phone | Read deny và index cleanup |
| Delete sai tenant | Bulk query không có tenant filter | Scope và authorization bắt buộc |
| Delete thiếu bản sao | Index mới xóa, index cũ vẫn query trực tiếp | Inventory physical indices và aliases |
| Reindex làm dữ liệu sống lại | Backfill từ snapshot cũ | Tombstone/ledger và revalidation |
| CDC event đến sai thứ tự | Delete rồi upsert cũ | Version fence/ordering |
| Snapshots giữ dữ liệu cũ | Restore index cũ phục vụ raw | Restore reconciliation |
| Cache/suggest độc lập | Main search đã sạch, autocomplete còn PII | Per-target verification |
| Vector/RAG còn chunks | Search keyword trống nhưng semantic search trả đoạn cũ | Delete vector + chunks + provider |
| Soft delete bị hiểu là secure erase | Hit biến mất nhưng bytes trong segment còn | Không tuyên bố xóa vật lý ngay |
| Quyền query trực tiếp | UI ẩn nhưng BI/DB client vẫn đọc | PEP/IAM/ACL |
| Deletion job quá quyền | Một request giả xóa toàn tenant | Phê duyệt, scope, separation of duties |
| Evidence chứa raw | Ticket xóa đính kèm JSON/ảnh | EvidenceRef, metadata-only |
| Delete phá dữ liệu cần giữ | Preservation hold trên chứng từ | Retention/hold evaluation |
| External search provider còn bản copy | Index nội bộ đã xóa nhưng SaaS chưa xác nhận | Per-provider status và follow-up |

**Điểm bảo vệ:** Không cho dữ liệu phải loại bỏ **được query hoặc được tái lập trái quyết định**, đồng thời không phá dữ liệu đang cần giữ theo nghĩa vụ/căn cứ đã được xác minh.

## 4. Lập inventory các search targets trước khi xóa

Một yêu cầu xóa nên được ánh xạ từ business identifier sang **mọi representation có khả năng tìm kiếm**:

| Thuộc tính | Ví dụ minh họa | Vai trò |
| --- | --- | --- |
| sourceAssetRef | ORDER-DEMO-041 | Nguồn nghiệp vụ |
| tenantRef | TENANT-DEMO-1 | Phạm vi bất biến từ server |
| subjectScopeRef | CUSTOMER-DEMO-013 | Nhóm chủ thể/record cần xử lý |
| searchDocumentRefs | TENANT-1:ORDER-041, CHUNK-... | ID index theo source |
| physicalIndexRefs | order-search-v3, order-search-v4 | Phân biệt version |
| readAliasRefs | order-search-read | Đường query công khai |
| writeAliasRefs | order-search-write | Đường ingest |
| auxiliaryRefs | order-suggest, document-ocr | Suggester/OCR |
| vectorCollectionRefs | delivery-semantic-v2 | Chunks/embeddings |
| snapshotRefs | search-snapshot-... | Bản dự phòng |
| externalRecipients | partner-search-provider | Bản do bên khác quản lý |
| retentionPolicyRef | approved-contact-lifecycle | Điều kiện disposition |
| holdRefs | EVIDENCE-HOLD-DEMO | Không xóa phần được giữ |
| deletionDecisionRef | DEC-DELETE-DEMO-029 | Quyết định có thẩm quyền |
| lineageVersion | GRAPH-2026-DEMO | Phiên bản inventory |

### 4.1. Một source record có thể thành nhiều search documents

Một PDF được chia thành 20 đoạn để tìm kiếm ngữ nghĩa: xóa **documentRef của PDF** trong chỉ mục metadata chưa xóa **20 chunkRef**. Một order còn có bản history, version, suggestions và search trong data warehouse. Scope phải bao gồm **one-to-many mapping**.

### 4.2. Không quét hoặc export tất cả raw data để dựng inventory

Dùng **metadata/lineage/documentRef**. Không tạo một CSV chứa toàn bộ plaintext trong ticket để chuẩn bị xóa; điều đó tạo thêm bản copy trái mục đích minimization.

## 5. Ngữ nghĩa xóa: Visibility, logical deletion và physical disposal

Cần phân biệt các lớp kết quả:

| Mức | Điều đã có | Chưa thể kết luận |
| --- | --- | --- |
| **REQUEST_ACCEPTED** | Engine/API nhận yêu cầu | Document đã biến mất khỏi search |
| **OPERATION_APPLIED** | Delete/update được engine xử lý theo API | Tất cả shards/consumers/copies đã đối soát |
| **NOT_SEARCHABLE_VERIFIED** | Các query kiểm tra theo scope không tìm được ở serving path | Raw bytes đã bị xóa vật lý |
| **COPY_TARGET_RECONCILED** | Một target/alias/replica/index được kiểm chứng | Backup/partner/vector khác đã xóa |
| **STORAGE_RECLAIMED_OR_DISPOSED** | Cơ chế engine/storage báo thu hồi hoặc xử lý dữ liệu theo target | Mọi dấu vết vật lý không thể phục hồi trong mọi tầng |
| **CRYPTO_ERASURE_ASSESSED** | Key scope và bản sao được kiểm tra | Xóa plaintext đã tải hoặc key còn ở nơi khác |
| **END_TO_END_VERIFIED_WITH_SCOPE** | Từng target thuộc phạm vi được chỉ định có evidence | Những hệ thống nằm ngoài inventory hoặc kiểm soát |

**Search hit biến mất là một bằng chứng hữu ích cho output visibility, không phải bằng chứng secure wipe của ổ đĩa.**

### 5.1. Eventual consistency

Search engine có thể xử lý delete nhưng **searcher đang giữ view cũ** cho đến khi refresh/commit theo cơ chế riêng. Một API report thành công và một request query ngay tức khắc trả hit có thể cùng xảy ra mà không nhất thiết là bug. Cần thiết kế **read-side containment ngay**, thời điểm refresh phù hợp và lặp kiểm tra cho mọi đường serving.

### 5.2. Không dùng cache “không thấy nữa” làm chứng minh xóa

Nếu một request trả zero hits vì filter mới, bản ghi có thể vẫn tồn tại ở index và bị query trực tiếp qua đường khác. Test nên dùng **canary/authorized admin probe** và kiểm tra index inventory trong boundary an toàn, không lộ dữ liệu cho user.

## 6. Indexing architecture và những đường khiến dữ liệu tái xuất hiện

Một mô hình thường gặp:

~~~mermaid
flowchart TD
    A[(Source database)] --> B[Outbox / CDC]
    B --> C[Indexing worker]
    C --> D[(Search index V4)]
    C --> E[(Suggest index)]
    C --> F[(Vector store)]
    G[(OCR + document source)] --> C
    D --> H[Search API / UI]
    E --> H
    F --> I[RAG/retrieval API]
    J[Snapshot / backup] --> K[Restore / reindex]
    K --> D
    K --> E
    L[Deletion decision ledger] --> C
    L --> M[Search read fence]
    M --> H
    M --> I
    L --> K
    N[Audit + per-target verification] --> D
    N --> E
    N --> F
~~~

**Deletion decision phải ảnh hưởng cả writer, reader, backfill và restore**. Một lệnh DELETE trực tiếp là không đủ khi hệ thống khác vẫn có quyền/logic index lại document cũ.

### 6.1. Nguồn sự thật của deletion

Đối với mỗi business asset, cần một **deletion/tombstone ledger** hoặc trạng thái có thẩm quyền cho biết record có được phục vụ/tái lập chỉ mục hay không. Search index là **projection**, không phải nguồn quyết định retention hoặc quyền.

### 6.2. “Không nhìn thấy” phải được áp cả trong thời gian chờ

Khi một yêu cầu xóa đã có quyết định hợp lệ, search API có thể dùng **read fence** theo subject/record/tenant để tạm chặn trả kết quả trước khi index cleanup hoàn tất. Fence này phải ở boundary đáng tin, có tính tới **pagination, counts, facets, highlights, suggestions và vector retrieval**, không chỉ filter một danh sách hits.

## 7. Trigger xóa: Khi nào cần phát một quyết định?

Các trigger minh họa:

- **Retention eligibility** đạt mốc theo policy và không có hold ngăn disposition.
- **End of purpose:** mục đích lập chỉ mục cũ đã kết thúc hoặc consumer không còn cần raw.
- **Data subject request** được xác minh và áp dụng theo khuôn khổ/quy trình có liên quan.
- **Correction/unlink:** field hoặc tài liệu gắn sai chủ thể phải được sửa/xóa projection cũ.
- **Classification review:** chỉ mục đang chứa field nhạy cảm không nên searchable.
- **Access revoke:** đôi khi chỉ cần ngăn truy vấn; **không tự đồng nghĩa xóa bản gốc**.
- **Migration/index retirement:** index cũ không còn được phục vụ và đã đối soát bản copy.
- **Contract/vendor exit:** phải xử lý search data ở provider theo thỏa thuận/phạm vi.
- **DLP/incident finding:** index chứa raw secrets, log payload hoặc tài liệu không được phép.
- **Source record deleted:** cần propagate deletion sang mọi derived indexes.
- **Test environment cleanup:** xóa dữ liệu giả/bản copy production ngoài scope được phép.

### 7.1. Không suy quyết định từ cờ “expired” đơn lẻ

Một record đến hạn baseline retention nhưng có **preservation hold hợp lệ** không được xóa phần thuộc hold. Một bản raw cần ngừng phục vụ search vì task kết thúc vẫn có thể phải được giữ trong archive hạn quyền theo mục đích khác. Quyết định cần **purpose, retention, hold, source scope, approver và policy version**.

## 8. Authorization trước khi xóa search data

Một tác vụ xóa có thể gây hại lớn nếu actor chọn sai tenant hoặc index:

| Quyền | Được làm gì? | Không nên mặc định |
| --- | --- | --- |
| Request disposal | Đề xuất xóa theo case/asset có quyền | Không trực tiếp xóa toàn cluster |
| Approve scoped deletion | Phê duyệt theo owner/purpose/hold | Không tự approve hành động của chính mình khi cần separation |
| Delete source record | Xóa ở nguồn theo policy | Không cấp quyền search cluster admin |
| Delete search document | Xóa document IDs đúng tenant/index | Không delete by wildcard |
| Drop physical index | Xóa index cụ thể khi decommission | Không cho user nghiệp vụ quyết định |
| Delete snapshots | Xử lý backup theo policy chuyên biệt | Không xóa chứng cứ bị hold |
| Verify target | Kiểm tra outcome qua test/query có quyền | Không cần raw export toàn index |

### 8.1. Tenant/record mapping phải server-side

Không nhận một danh sách ID client tự khai rồi gọi bulk DELETE mà bỏ qua scope. Tính document IDs và physical index mapping từ **trusted inventory**, kiểm tra tenant/purpose/hold và ký/ghi version cho quyết định.

### 8.2. Xóa không phải là một cách thay thế masking

Nếu Support chỉ không được thấy phone, trước hết cần **read authorization/field projection**; xóa toàn index có thể gây hỏng chức năng hợp lệ khác. Chỉ xóa field/document khi policy disposal hoặc minimization thực sự yêu cầu.

## 9. Xóa một document theo ID

Một index thường hỗ trợ xóa theo **document ID**. Đây là phương án phù hợp khi đã biết chính xác ánh xạ từ source record sang index document.

Điểm cần quản lý:

1. ID phải **ổn định và tách tenant/nguồn**.
2. Nếu một source tạo nhiều docs, cần tìm và xóa **tất cả child/chunk/suggest docs**.
3. Engine có thể trả **not found** nếu document không có ở target; cần phân biệt không tồn tại với lỗi endpoint/index.
4. Không suy từ 200/404 rằng aliases/index versions khác đã sạch.
5. Phải quyết định refresh/search visibility và query recheck.
6. Tránh concurrent upsert sau delete do worker cũ.

### 9.1. Ví dụ REST tìm kiếm (minh họa)

Các request dưới đây minh họa kiểu API của những search engines hỗ trợ REST tương tự Elasticsearch/OpenSearch. **Cú pháp, response, refresh và privileges phải kiểm tra theo sản phẩm/phiên bản triển khai trước khi dùng. Không chạy trên production chỉ dựa vào đoạn ví dụ.**

~~~http
# Document ID được server xác định từ trusted asset mapping.
# Index concrete name được duyệt, không dùng wildcard.
DELETE /orders-search-v4/_doc/TENANT-DEMO-1%3AORDER-DEMO-041?refresh=wait_for
~~~

**refresh=wait_for** (nơi engine hỗ trợ) nhằm chờ điều kiện search visibility thích hợp của thao tác. Nó **không xóa bytes trên mọi snapshot** và không bảo đảm mọi consumer khác đã đồng bộ. Nếu refresh gây chờ lâu hoặc cấu hình không hỗ trợ, phải có timeout/verification/fallback, không biến lỗi thành ALLOW.

### 9.2. “Document not found” là kết quả có ngữ cảnh

Một 404 có thể là **document chưa được index**, đã bị xóa, routing sai, index/alias khác hoặc request tới target không đúng. Đối soát bằng inventory, document mapping và các targets liên quan; không ghi VERIFIED tất cả chỉ nhờ một 404.

## 10. Xóa field khỏi chỉ mục: Không chỉ đổi mapping/UI

Một yêu cầu “đừng lưu recipientPhone trong search” thường cần:

- Bỏ field khỏi **ingestion projection/source event** để không nhận giá trị mới.
- Sửa mapping/template, transform, stored source hoặc index config để field không được index/return ngoài quyền.
- Xử lý **document cũ**, có thể cần update/reindex, tùy cơ chế engine và cách field đã được lưu.
- Kiểm tra analyzer token, term vectors, doc values, highlight, synonym/suggest và bản search phụ.
- Kiểm tra **OCR/free text** chứa cùng số dù field phone đã bị bỏ.
- Chặn query/raw output trong lúc reindex hoàn tất.
- Xử lý index version cũ, snapshot và consumer copies theo policy.

### 10.1. Chỉ tắt hiển thị không loại khỏi inverted index

Một API response có thể lọc _source hoặc chỉ trả status, nhưng field đã index vẫn có thể ảnh hưởng query, filter, score, facet hoặc autocomplete. **Một danh sách field không trả về không chứng minh field không còn searchable**.

### 10.2. Phải chứng minh schema và dữ liệu sau migration

Một pipeline mới không còn emit phone nhưng tài liệu cũ vẫn chứa phone. Tối thiểu cần quyết định **update/reindex existing documents, delete old index generation, alias switch và verify**. Không sửa mapping rồi gọi hoàn tất khi bytes/index cũ chưa được xem xét.

## 11. Xóa một tập documents bằng query (delete by query)

Khi không có danh sách ID rõ hoặc cần xử lý một cohort lớn, search engine có thể hỗ trợ **delete by query**. Đây là thao tác rủi ro cao nếu query thiếu tenant, trạng thái hoặc nhầm kiểu dữ liệu.

### 11.1. Nguyên tắc an toàn

- **Preflight**: truy vấn đếm và xác minh sample **metadata** có quyền, không export raw.
- Dùng **tenantRef, asset/copy refs, policy version và approved cohort**.
- Có guardrails **max expected matches**, index allowlist, shard/routing theo yêu cầu engine.
- Tách **preview/dry-run logic** khỏi hành động thật; count không tự chứng minh query sẽ xóa chính xác tập ấy khi dữ liệu đổi.
- Cân nhắc biến động concurrent writes và cơ chế **snapshot/version conflicts**.
- Xử lý async task, batches, throttling, partial failures, canceled tasks và retries.
- Lưu per-index/per-target outcome; **không gộp tổng deleted=N** thành xong hết nguồn/bản copy.
- Duy trì **read fence và tombstone** để ngăn ingest lại.

### 11.2. Pseudo REST

~~~http
# Minh họa loại API; KHÔNG chạy trước khi review query và index.
POST /orders-search-v4/_delete_by_query?refresh=true
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantRef.keyword": "TENANT-DEMO-1" } },
        { "term": { "shipmentLifecycle.keyword": "APPROVED_FOR_DISPOSAL" } }
      ]
    }
  }
}
~~~

Định dạng field **.keyword** chỉ là ví dụ mapping, không đảm bảo có ở index thực. **Không coi filter shipmentLifecycle do chính tài liệu cũ tự mang là thẩm quyền xóa**; phải có approved cohort/ledger độc lập và precondition. Một hệ thống có thể không cho phép delete-by-query hoặc có semantics khác; cần đọc tài liệu đúng phiên bản trước khi dùng.

### 11.3. Partial failure và version conflicts

Một task có thể xóa được một phần rồi gặp conflict, timeout hoặc node failure. Sau khi task trả status, kiểm tra **failures, version conflicts, total, deleted, retries, throttling** nếu engine hỗ trợ, rồi chạy reconciliation với inventory hiện hành. Không suy từ HTTP 200 rằng mọi ID đã được xử lý.

## 12. Xóa cả physical index

**Delete an index** khác với **Delete documents in an index**. Xóa cả index có thể hợp lý khi:

- Index là **dataset/generation chuyên biệt đã hết vòng đời**, không còn consumer hợp lệ.
- Migration sang index mới đã đối soát, generation cũ không cần cho rollback.
- Một môi trường test tạm đã hết nhiệm vụ.
- Một index được tạo chỉ cho một export/cohort có retention riêng.
- Chính sách dispose cả search dataset được phê duyệt, không có preservation hold trên scope liên quan.

### 12.1. Preflight bắt buộc

1. Xác định **concrete index name**, UUID/generation, tenant/scope và owner.
2. Kiểm tra **read/write alias, API consumers, jobs, dashboards, direct query clients**.
3. Kiểm tra dữ liệu cần giữ, retention exception, hold và dependencies.
4. Kiểm tra snapshot/restore/rollback requirements.
5. Ngăn writers, pause/backfill hoặc chuyển write alias theo plan.
6. Kiểm tra search/read side không còn cần index; có fallback an toàn.
7. Có quyền phê duyệt/hành động của đúng principal.
8. Ghi evidence baseline, expected outcome và runbook rollback phù hợp.
9. Chỉ định phương án xử lý **replicas, snapshots và external copies**.
10. Sau thực hiện, xác minh index không còn được serving và không có job tự dựng lại trái policy.

### 12.2. Lệnh minh họa mang tính phá hủy

~~~http
# Ví dụ CHỈ để đọc và thảo luận, không thực thi trực tiếp.
# Index name phải là concrete index đã được approve.
DELETE /orders-search-v3-retired
~~~

Đây là thao tác có thể gây **mất chức năng tìm kiếm trên toàn index** và phá dữ liệu cần giữ nếu scope sai. Không chạy DELETE với wildcard, alias hoặc pattern không được đánh giá; bảo vệ endpoint destructive operations theo cấu hình engine.

### 12.3. Drop index không tự xoá snapshot

Nhiều hệ thống có snapshots/backup riêng; xóa index khỏi cluster đang phục vụ **không đồng nghĩa xóa snapshot**. Cần chính sách retention, ownership và verification riêng cho kho backup, có xét hold/khả năng phục hồi.

## 13. Aliases, generations, index patterns và hidden indices

Search platforms có thể dùng **read alias, write alias, rollover và nhiều index generations**. Khi truy vấn đi qua alias, việc xóa một physical index có thể bỏ sót bản cũ hoặc phá đường query hiện tại.

Ví dụ:

~~~text
orders-read
  -> orders-v3   (readable)
  -> orders-v4   (readable)

orders-write
  -> orders-v4   (write target)

archive-read
  -> orders-v1   (legacy special access)
~~~

Một record có thể xuất hiện ở **v3 lẫn v4** khi reindex dần. Xóa ở v4 không đủ nếu v3 còn được query; xóa v3 không an toàn nếu một consumer vẫn cần dữ liệu hợp lệ ở đó.

### 13.1. Review alias là review quyền và dữ liệu

- Query nào có quyền gọi concrete index trực tiếp, bỏ qua alias?
- Có **hidden/system indexes, rollover backups, temporary reindex targets** không?
- Alias swap có atomicity theo engine và client caching như thế nào?
- Các consumer chạy search qua alias cũ hoặc query index cụ thể?
- Có cross-cluster search/replication hoặc partner mirror không?

Không tự suy “đã ngừng write” từ việc chuyển write alias; worker cũ hoặc direct client có thể vẫn ghi index cũ.

### 13.2. Decommission một index generation

Một quy trình điển hình:

~~~text
Discover index generations + consumers
 -> Validate retention/holds and policy
 -> Stop or redirect writers
 -> Ensure target new index is correct
 -> Switch read paths with controlled rollout
 -> Verify no legitimate reads rely on old index
 -> Delete retired concrete index (approved)
 -> Reconcile snapshots and external replicas separately
 -> Prevent accidental restore/rebuild of retired generation
~~~

## 14. Lucene-style segments và giới hạn “xóa vật lý ngay”

Trong nhiều search engines dựa trên cấu trúc **segment bất biến** như Lucene, thao tác xóa document có thể **đánh dấu document không còn live đối với searcher**; dữ liệu liên quan có thể vẫn hiện diện trong các segment hoặc file storage cho tới khi cơ chế merge/cleanup dọn các bản cũ.

Những điều cần phân biệt:

- **Refresh:** thay đổi được phản ánh cho truy vấn phù hợp, theo cơ chế engine.
- **Flush/commit:** liên quan độ bền/ghi trạng thái, không đồng nghĩa secure wiping.
- **Segment merge/compaction:** có thể loại dữ liệu của tài liệu đã xóa khỏi segment mới; thời điểm và hiệu quả tùy engine.
- **Replica recovery/translog:** các đường ghi/phục hồi riêng cần đánh giá.
- **Snapshot/storage layer:** có thể giữ byte cũ ngay cả khi segment mới không còn document.
- **Filesystem/SSD/object lifecycle:** thu hồi tệp logic không tự là bảo đảm overwrite vật lý hay không thể phục hồi.

### 14.1. Force merge không phải nút “xóa an toàn”

Một số engine có API force merge hoặc expunge deletes. Việc chạy trên index vẫn ghi nhiều dữ liệu có thể **tốn IO, tăng disk usage, ảnh hưởng vận hành và không xóa snapshots/backups**. Không dùng force merge làm bước bắt buộc cho mọi yêu cầu xóa, và càng không tuyên bố “cryptographic secure erase” từ một API compaction.

### 14.2. Cần mô tả đúng phạm vi bảo đảm

Một tuyên bố phù hợp hơn là:

**“Document không còn xuất hiện ở những search endpoints/indices đã được kiểm chứng, các bản sao ngoài index được theo dõi theo retention; trạng thái physical storage được đánh giá riêng theo engine và hạ tầng.”**

## 15. Xóa dữ liệu ở vector search và RAG

Một hệ thống tìm kiếm ngữ nghĩa có thể tạo **embedding vector và raw text chunks** ở hệ thống khác với keyword index. Xóa keyword index **không tự xóa vector store**.

Một tài liệu có thể sinh:

~~~text
documentRef = DOC-DEMO-031
  chunkRef = DOC-DEMO-031/0001 -> text + vector
  chunkRef = DOC-DEMO-031/0002 -> text + vector
  chunkRef = DOC-DEMO-031/0003 -> text + vector
  ...
  citation/metadata -> source URI, subject/tenant refs
  reranker cache -> excerpts
  conversation context -> retrieved snippets
~~~

### 15.1. Các target riêng

- Vector documents/points trong collection.
- Chunk text/payload/metadata lưu cùng vector hoặc ở document store.
- Hybrid search kết hợp keyword và vector.
- Search cache/retrieval cache/semantic cache.
- Reranker snapshots, query logs và traces có excerpt.
- Embedding ingestion jobs đang pending.
- Provider-side caches/data retention theo hợp đồng.
- Index backups và restore artifacts.

### 15.2. Xóa vector không tự làm embedding không còn nhạy cảm

Vector có thể không dễ đảo ngược nhưng vẫn liên kết với tài liệu hoặc chứa tín hiệu nhạy cảm. Nếu policy yêu cầu xóa bản dẫn xuất, phải xem vector như một **derived data asset**, không bỏ qua vì không phải plaintext.

### 15.3. RAG có thể tái xuất dữ liệu từ nguồn khác

Ngay cả khi vector đã xóa, model còn có thể nhận cùng đoạn từ **document index, conversation history hoặc tool output**. Cần review retrieval authorization, source document, prompts, logs và downstream copies theo lineage; không hứa việc xóa search index sẽ xóa dữ liệu khỏi mọi mô hình hoặc mọi câu trả lời đã phát.

## 16. OCR, attachments, autocomplete và search suggestions

Một PDF/ảnh có thể tạo nhiều lớp:

| Representation | Dữ liệu | Xóa cần đánh giá |
| --- | --- | --- |
| Original object | PDF/ảnh chứa text/metadata/EXIF | Object lifecycle riêng |
| Extracted OCR | Chuỗi văn bản từ ảnh | OCR index/document store |
| Thumbnail/preview | Hình ảnh bản thu nhỏ | Preview cache và CDN |
| Inverted index | Tokens/postings | Keyword index documents |
| Autocomplete index | Prefixes, suggest payloads | Suggest index và response cache |
| Highlight/snippet | Đoạn text đã cắt từ tài liệu | Search response/cache và viewer |
| Named entity index | Người, địa chỉ, số liên hệ | Extracted entities và facets |
| Vector index | Embeddings + chunk refs | Vector collection/metadata |
| Logs/traces | Query terms, snippets hoặc failures | Observability retention |

**Xóa file gốc không tự xóa OCR text**. Ngược lại xóa OCR index không tự xóa bản PDF hoặc URL đã cấp; phải quyết định theo asset/copy.

### 16.1. Không kiểm tra chỉ bằng từ khóa dễ đoán

Một bản bị xóa có thể không hiển thị trong query full-text cụ thể nhưng vẫn có thể tìm theo recordRef, filters, vector similarity, autocomplete hoặc cached highlights. Verification cần **đường kiểm tra cho từng representation** với quyền hợp lệ.

## 17. Read-side containment: Chặn phục vụ trước khi xóa hoàn tất

Khi một quyết định xóa có hiệu lực, có thể có độ trễ từ worker đến search engine. Một hệ thống cần ngăn lộ dữ liệu ngay trong giai đoạn này.

Các biện pháp tùy kiến trúc:

1. **Record/subject suppression ledger** ở tầng ứng dụng, được kiểm tra trước khi trả hit hoặc document details.
2. **Tenant/field authorization** tại Search API, kể cả highlight, facets và suggestions.
3. **Cache invalidation** cho key liên quan; tránh dùng shared cache raw.
4. Tạm **disable serving của index generation** trong tình huống nghiêm trọng.
5. **Write fence** từ indexing pipeline chặn mọi upsert có sourceVersion cũ hoặc tombstone đã có hiệu lực.
6. **Download/document viewer PEP** không cho phép truy cập raw file theo link chỉ vì search hit bị ẩn.

### 17.1. Không chỉ lọc hits sau khi query

Nếu ứng dụng gọi search engine để lấy raw hits, sau đó loại vài document trước khi hiển thị, dữ liệu có thể rò qua **facets, hit counts, sorting, autocomplete, highlights, debug logs hoặc query traces**. Chọn cách thiết kế **authorized query/filter và output projection** phù hợp; containment cần bao trùm các tín hiệu suy luận.

### 17.2. Fence cũng phải có nguồn hiệu lực

Không dùng một danh sách khóa tạm trong bộ nhớ của một instance rồi coi đã chặn toàn cluster. Thiết kế theo **trusted deletion state, version, cache TTL/invalidation, availability và đo stale-read window**. Nếu fence không sẵn sàng đối với dữ liệu rủi ro cao, policy phải có fail-safe phù hợp mà không tự cấp raw.

## 18. Tombstone và deletion ledger chống “hồi sinh” tài liệu

**Tombstone** là một trạng thái có thẩm quyền báo rằng một asset/document **không được phép được index hoặc phục vụ lại** theo phạm vi quyết định hiện hành. Tombstone nên được quản lý tại **source/ledger tin cậy**, không chỉ dưới dạng một document trong search index sắp bị xóa.

Một deletion ledger có thể ghi:

~~~json
{
  "deletionRef": "DEL-SEARCH-DEMO-052",
  "sourceAssetRef": "ORDER-DEMO-041",
  "tenantRef": "TENANT-DEMO-1",
  "scope": {
    "assetVersion": 17,
    "fieldRefs": ["recipientPhone", "deliveryNote"],
    "targetFamilies": ["keyword", "suggest", "vector", "ocr"]
  },
  "decision": "REMOVE_SENSITIVE_SEARCH_PROJECTION",
  "policyRef": "search-data-lifecycle-v4",
  "authorizedByRef": "DATA-OWNER-DEMO-8",
  "effectiveAt": "2026-11-30T08:20:00Z",
  "state": "ENFORCE_SUPPRESSION_AND_DELETE",
  "decisionVersion": 5,
  "holdEvaluationRef": "HOLD-CHECK-DEMO-014"
}
~~~

Mẫu dữ liệu không chứa plaintext, real token hoặc key; timestamp và ID chỉ minh họa. Với quyết định chỉ xóa **một field**, tombstone phải cho phép những field hợp lệ khác tiếp tục phục vụ; không áp document-wide deny nếu nó gây mất chức năng không cần thiết.

### 18.1. Đừng để một delete event bị coi là update dữ liệu bình thường

Một event thông thường như **OrderUpdated(status=COMPLETED)** có thể khiến worker xây lại toàn bộ document từ source và tái nạp phone vào index. Pipeline phải kiểm tra **effective deletion state và field allowlist** trước mọi upsert.

### 18.2. Tombstone phải tồn tại đủ lâu để chặn replay

Nếu tombstone hết hạn sớm nhưng một source snapshot/backfill cũ vẫn có thể được phát lại, dữ liệu có thể hồi sinh. Vòng đời tombstone/manifest cần dựa **replay windows, snapshot retention, producer/consumer contracts và sự tồn tại của nguồn**, không tùy tiện xóa sau một số ngày. Ledger cũng có retention, quyền và privacy scope riêng.

### 18.3. Không cho mọi actor tạo tombstone

Một tombstone sai có thể làm mất khả năng tìm kiếm hợp lệ hoặc ẩn chứng cứ. Quyền tạo/approve/delete tombstone phải dựa decision service có thẩm quyền, hỗ trợ rollback có kiểm soát khi kết luận được sửa.

## 19. CDC và event ordering: Delete trước, update cũ đến sau

Giả sử source event có thứ tự logic:

~~~text
sourceVersion=21  OrderUpdated(phone=...)
sourceVersion=22  OrderDeletedOrSearchRestricted
sourceVersion=23  RetentionDecisionConfirmed

Consumer nhận theo mạng/queue:
  v22 -> v21 -> v23
~~~

Nếu worker xử lý v22 (xóa), sau đó v21 (upsert) mà không kiểm tra version, search document bị tạo lại trái chính sách.

### 19.1. Quy tắc tối thiểu

- Mỗi asset có **sourceVersion/sequence** hoặc monotonic decision version đáng tin.
- Delete decision có thứ tự quyền ưu tiên rõ ràng; **stale upsert** không được hồi sinh field.
- Consumer lưu **last applied version** hoặc consult ledger trước write.
- Repeated delete **idempotent**.
- Không xóa tombstone ngay khi index trả 404.
- Khi event delivery thiếu thứ tự, recheck nguồn/ledger tại thời điểm apply.
- Nếu delete và correction xảy ra cùng lúc, phải có **quy tắc business hợp lệ** để xử lý conflict, không chỉ last-writer-wins theo wall-clock.

### 19.2. Pseudo consumer

~~~text
onIndexEvent(event):
    verifyProducerIdentityAndSchema(event)
    asset = resolveTrustedAsset(event.tenantRef, event.assetRef)
    decision = deletionLedger.getCurrentDecision(asset)

    if event.version < decision.minimumAllowedSourceVersion:
        skipAndAuditStaleEvent()
        return

    if decision.prohibitsIndexingThisFieldOrAsset:
        searchGateway.applyScopedDeleteOrProjection(asset, decision)
        markSuppressionEnforced(asset, decision.version)
        return

    if event.version <= state.lastAppliedVersion:
        ignoreIdempotently()
        return

    projection = buildMinimalApprovedSearchDocument(asset, decision)
    searchGateway.upsertWithPrecondition(projection, event.version)
    state.recordAppliedVersion(event.version)
~~~

Đây là **mô tả nghiệp vụ**, không phải code có sẵn. Quan hệ giữa sourceVersion và decisionVersion phải được thiết kế tường minh; không so hai bộ đếm độc lập như một trục thời gian duy nhất. Nếu event version và decision version khác nguồn, dùng **ledger consultation + watermark/fence** thay so số giản đơn.

### 19.3. Không dựa vào timestamp từ client

Client có thể gửi occurredAt cũ/mới hoặc clock sai. Việc quyết định ai được phép tái index phải dựa **phiên bản/commit sequence từ nguồn tin cậy**, không chỉ so createdAt do client cung cấp.

## 20. Race, retry, throttling và tính idempotent

Các race điển hình:

| Race | Tác hại | Kiểm soát |
| --- | --- | --- |
| Delete chạy trong khi upsert đang pending | Document hồi sinh | Tombstone + version/read fence |
| Worker retry task xóa | Duplicate operation và audit noise | Idempotency key, per-target state |
| Delete-by-query đang chạy, write tiếp tục | Dataset không sạch hết | Chặn writes hoặc reconciliation loop |
| Alias swap trong lúc xóa | Xóa sai generation hoặc bỏ sót generation | Pin physical indices/version và precondition |
| Query chạy trước refresh | Hit cũ còn được trả | Read fence + visibility verification |
| Snapshot restore sau xóa | Data cũ trở lại | Restore reconciliation |
| Bulk task bị timeout nhưng vẫn chạy | Retry có thể đè trạng thái | TaskRef, poll/reconcile, không chạy mù |
| Consumer cache update muộn | Stale response/counter/suggest | Invalidate theo policy version |
| Hold xuất hiện sau khi schedule delete | Xóa dữ liệu cần bảo toàn | Recheck hold ngay trước destructive action |
| Hold bị release sau khi deny | Data phải được xử lý theo retention mới | Recompute disposition, không restore mù |

### 20.1. Xử lý retry an toàn

Một request có thể đã áp delete thành công nhưng response bị mất. Khi retry, engine có thể trả **not found**. Đó có thể là kết quả bình thường, nhưng worker vẫn phải xác nhận **đúng index/tenant/document IDs**. **Not found không tự là bằng chứng xóa mọi target**.

### 20.2. Throttling và bảo vệ cluster

Bulk delete hoặc force merge có thể ảnh hưởng IO, CPU, indexing và SLA search. Cần chia lô, giới hạn concurrency, backoff, giám sát disk watermark, giữ read fence và theo dõi progress. Với yêu cầu quyền riêng tư cấp bách, **quy trình containment** phải bảo vệ trước khi việc dọn storage hoàn tất.

## 21. Reindex, backfill, alias swap và migration

Đây là nguồn **tái lập dữ liệu đã xóa** đặc biệt phổ biến.

~~~text
T0: Source snapshot cũ có raw field phone
T1: Quyết định xóa phone khỏi search projection
T2: Index V4 được làm sạch và API không trả phone
T3: Reindex V5 bắt đầu từ snapshot T0
T4: V5 chứa lại phone vì pipeline thiếu deletion ledger
T5: Read alias chuyển sang V5 -> dữ liệu xuất hiện trở lại
~~~

### 21.1. Quy trình an toàn khi reindex

1. Chốt **target index generation**, owner, data category và mapping.
2. Cập nhật **projection schema**: loại field không còn được phép index.
3. Tải **deletion ledger và policy hiện hành** trước khi tạo mỗi document.
4. Nguồn snapshot có thể cũ; không coi dữ liệu trong snapshot là đang được phép.
5. Không mở V5 cho search trước khi chạy **reconciliation trên toàn approved deletion set**.
6. Quét/test **doc IDs, raw field presence, autocomplete, vector chunks và OCR**.
7. Chỉ swap alias sau quality/auth/delete gates.
8. Không để direct queries tiếp tục đọc V4 trái policy.
9. Đặt điều kiện retire V4 và snapshots, không xóa nếu còn hold.
10. Ghi version/watermark của tombstone ledger đã áp vào V5.

### 21.2. Không lấy zero hits trên alias làm bằng chứng mọi generation đã sạch

Alias có thể đã trỏ V5 nên V4 không còn nằm trong query thường; nhưng V4 có thể tồn tại cho rollback hoặc direct query. Nó cần quyền/retention riêng. Quyết định xoá phải phân biệt **serving index** và **retired physical copies**.

## 22. Replicas, cross-cluster search và external index providers

Một search deployment có thể có:

- Primary và replica shards/instances.
- Cross-cluster search qua môi trường khác.
- Remote replication/mirror phục vụ analytics.
- Index ở khu vực/pháp nhân khác theo chính sách.
- SaaS search provider giữ bản index riêng.
- CDN/API caching và search suggestion services.
- Client offline cache, mobile search và browser storage.

### 22.1. Không suy tất cả replicas đều đồng bộ từ một response

Engine thường cung cấp cơ chế replication/ack; nhưng **khả năng chứng minh thực tế phụ thuộc topology, consistency model và endpoint**. Đối với yêu cầu nhạy cảm, dùng read fence ở serving API và kiểm tra health/replication/recovery. Không chạy query ở một node rồi tuyên bố toàn bộ hệ thống đã xử lý.

### 22.2. Đối tác và SaaS cần trạng thái riêng

~~~text
REQUESTED -> ACKNOWLEDGED -> APPLIED -> VERIFIED
                       \-> FAILED / UNKNOWN
~~~

ACK của provider có thể chỉ là nhận request, không chứng minh đã dọn backup hoặc các bản forward. Ghi rõ **phương thức xác minh, phạm vi cam kết, thời hạn và giới hạn dữ liệu ngoài quyền quan sát**. Không yêu cầu provider gửi raw tài liệu về để chứng minh xóa nếu có thể dùng metadata/attestation phù hợp.

## 23. Retention, preservation hold và quyết định xóa chỉ mục

Không phải dữ liệu không còn phục vụ search đều phải bị xóa khỏi mọi kho ngay, và không phải dữ liệu cần giữ chứng cứ đều cần tiếp tục **searchable**.

| Trạng thái | Khả năng áp dụng | Tránh nhầm lẫn |
| --- | --- | --- |
| Purpose search kết thúc | Remove from search + revoke query | Source/evidence có thể còn retention riêng |
| Retention hết, không hold | Dispose index/derived copies theo policy | Không bỏ sót source và backup |
| Preservation hold có hiệu lực | Preserve đúng artifact/version/scope | Không tự giữ mọi derived index/actor query |
| Data accuracy dispute | Restrict/rectify projection | Không xóa chứng cứ gốc nếu cần review |
| Subject record unlink | Delete/rebuild affected search docs | Không nhầm identity mapping |
| Dataset decommission | Drop index generation sau duyệt | Phải review dependencies, snapshots |
| Key compromise | Restrict search/decrypt + incident handling | Rewrap KEK không đủ nếu DEK đã lộ |

### 23.1. Hold có thể tác động khác nhau lên source và search projection

Ví dụ một chứng từ phải được giữ trong vault vì tranh chấp. Không vì thế mà phải để **OCR text searchable cho mọi nhân viên**. Có thể giữ bản gốc đúng quyền và loại bản sao search không còn cần. Ngược lại, nếu hold bao gồm bản index như chứng cứ kỹ thuật của sự kiện, phải được xác nhận phạm vi trước khi xóa.

### 23.2. Cần recheck trước hành động khó đảo ngược

Từ lúc approved deletion tới lúc worker chạy, một hold mới có thể xuất hiện. Phải kiểm tra **effective hold và policy version** ngay trước drop index/destroy key/dispose backup, không dựa approval đã cũ.

## 24. Hợp đồng deletion job và trạng thái theo từng target

Một deletion job cần tách **điều kiện ra quyết định** và **kết quả thực thi**.

~~~json
{
  "requestRef": "SEARCH-DELETE-DEMO-052",
  "scopeRef": "ORDER-DEMO-041",
  "tenantRef": "TENANT-DEMO-1",
  "decisionRef": "DEC-DELETE-DEMO-029",
  "decisionVersion": 5,
  "approvedAction": "DELETE_SEARCH_DERIVATIVES",
  "sourceVersionWatermark": 17,
  "targets": [
    {
      "targetRef": "orders-search-v4",
      "kind": "KEYWORD_INDEX",
      "action": "DELETE_DOCUMENT",
      "status": "NOT_SEARCHABLE_VERIFIED",
      "evidenceRef": "EVIDENCE-DEMO-101"
    },
    {
      "targetRef": "order-suggest-v2",
      "kind": "SUGGEST_INDEX",
      "action": "DELETE_SUGGESTION",
      "status": "EXECUTING",
      "evidenceRef": null
    },
    {
      "targetRef": "delivery-semantic-v2",
      "kind": "VECTOR_COLLECTION",
      "action": "DELETE_CHUNKS",
      "status": "PENDING",
      "evidenceRef": null
    }
  ],
  "overallStatus": "PARTIAL_EXECUTION"
}
~~~

Một phần target đã verified không đủ để đặt **overallStatus=COMPLETED**. JSON là minh họa; phải có auth, schema/version, validation, content-free logging và retention cho chính ledger.

### 24.1. State machine

~~~text
REQUESTED
 -> IDENTITY_AND_SCOPE_VALIDATED
 -> RETENTION_AND_HOLD_CHECKED
 -> APPROVED
 -> SUPPRESSION_ENFORCED
 -> TARGETS_RESOLVED
 -> DELETE_DISPATCHED
 -> DELETE_APPLIED
 -> VISIBILITY_VERIFYING
 -> COPIES_RECONCILING
 -> VERIFIED_CLOSED

Nhánh:
  DENIED
  NEEDS_OWNER
  BLOCKED_BY_HOLD
  CONFLICTED
  TIMEOUT_OR_UNKNOWN
  PARTIAL_EXECUTION
  RETRY_SCHEDULED
  EXTERNAL_CONFIRMATION_PENDING
  REOPENED_AFTER_REINDEX_OR_RESTORE
~~~

### 24.2. Mốc thời gian khác nhau

- **requestedAt:** người/hệ thống đề xuất.
- **decisionEffectiveAt:** quyết định hợp lệ bắt đầu.
- **suppressionAt:** read fence đã có hiệu lực.
- **deleteAcceptedAt:** engine nhận thao tác.
- **searchVerifiedAt:** search serving check đạt.
- **copyReconciledAt:** target/copy được đối soát.
- **closedAt:** scope được đóng với evidence.

Không gộp tất cả thành **deletedAt** rồi suy sai mức bảo đảm.

## 25. Policy-as-code: Xóa search data theo nhãn và purpose

Pseudo YAML dưới đây chỉ phục vụ học tập, **không phải chính sách vendor có thể chạy trực tiếp**:

~~~yaml
policy_id: search_index_disposition
version: 4
taxonomy_ref: approved_data_classification_v2

defaults:
  unknown_actor_or_tenant: deny
  missing_data_owner: escalate_and_restrict_new_search_sharing
  unknown_retention_or_hold: require_review
  unauthorized_index_wildcard: deny
  client_supplied_delete_scope: untrusted
  stale_upsert_after_delete: reject
  raw_data_in_delete_audit: forbidden

deletion_scope:
  require:
    - verified_source_asset_ref
    - trusted_tenant_ref
    - approved_purpose_or_retention_decision
    - source_and_derived_copy_inventory
    - approved_target_family
    - policy_and_lineage_version

rules:
  - id: REMOVE_EXPIRED_CONTACT_SEARCH
    category_any: [personal.contact, personal.delivery_note]
    when:
      search_purpose_active: false
      current_retention_and_hold_review: approved
    actions:
      - enforce_search_read_fence
      - delete_keyword_documents
      - delete_autocomplete_entries
      - delete_vector_chunks_if_present
      - delete_ocr_search_payload_if_present
      - block_reindex_from_stale_source_versions
      - verify_every_target

  - id: RETAIN_RESTRICTED_EVIDENCE
    when:
      approved_preservation_hold: true
    actions:
      - preserve_scoped_source_evidence
      - restrict_general_search_and_export
      - require_separate_approval_for_disposition

  - id: RETIRE_INDEX_GENERATION
    when:
      owner_approved_generation_retirement: true
      index_has_no_required_consumers_or_holds: true
      new_generation_verified: true
    actions:
      - stop_writes
      - confirm_alias_and_direct_query_paths
      - drop_approved_concrete_index
      - reconcile_snapshots_under_separate_policy

verification:
  require_current_deletion_ledger_for_all_index_writers: true
  require_per_target_visibility_checks: true
  require_restore_reconciliation: true
  record_unknown_external_copies_as_pending: true
  do_not_equate_refresh_with_physical_erasure: true

governance:
  destructive_actions_require_scoped_approval: true
  no_global_delete_from_business_user_request: true
  audit_metadata_only: true
  evidence_retention_ref: approved_search_deletion_audit
~~~

### 25.1. Policy cần liên kết enforcement thật

Mỗi rule phải được triển khai ở **source service, indexing worker, search PEP, cluster credentials, snapshot management và external connectors**. File YAML không tự xóa hay chặn search; review cần chứng minh target nào đã áp policy.

## 26. Java/Spring Boot: Orchestrator cho search deletion

Đây là **code minh họa kiến trúc**, dùng các interface domain giả định; không phải dự án Spring Boot hoàn chỉnh. Service **không nhận raw SQL/query/physical index wildcard từ client**.

~~~java
import java.util.List;

public enum SearchDeletionTargetState {
    PENDING,
    DELETE_DISPATCHED,
    DELETE_APPLIED,
    NOT_SEARCHABLE_VERIFIED,
    PARTIAL,
    FAILED,
    UNKNOWN
}

public record SearchDeletionRequest(
    String sourceAssetRef,
    String businessReasonRef
) {}

public record ApprovedSearchScope(
    String tenantRef,
    String assetRef,
    String decisionRef,
    long decisionVersion,
    List<String> approvedTargetRefs
) {}

public record SearchDeletionResult(
    String deletionRef,
    SearchDeletionTargetState overallState
) {}

public interface SearchDeletionPolicy {
    ApprovedSearchScope requireApprovedScope(
        AuthenticatedActor actor,
        SearchDeletionRequest request);
}

public interface SearchSuppressionLedger {
    void enforceReadAndWriteFence(ApprovedSearchScope scope);
}

public interface SearchTargetDispatcher {
    void dispatchIdempotently(ApprovedSearchScope scope);
}

public final class SearchDeletionService {
    private final SearchDeletionPolicy policy;
    private final SearchSuppressionLedger ledger;
    private final SearchTargetDispatcher targets;

    public SearchDeletionService(
            SearchDeletionPolicy policy,
            SearchSuppressionLedger ledger,
            SearchTargetDispatcher targets) {
        this.policy = policy;
        this.ledger = ledger;
        this.targets = targets;
    }

    public SearchDeletionResult requestDeletion(
            AuthenticatedActor actor,
            SearchDeletionRequest input) {

        // Policy xác minh tenant, asset, actor, hold, retention.
        ApprovedSearchScope scope =
                policy.requireApprovedScope(actor, input);

        // Read/write fence dựa decision ledger có hiệu lực.
        ledger.enforceReadAndWriteFence(scope);

        // Mỗi target phải có owner, preconditions,
        // outcome, retry và verifier độc lập.
        targets.dispatchIdempotently(scope);

        // Không tự báo tất cả đã bị xóa sau dispatch.
        return new SearchDeletionResult(
            scope.decisionRef(),
            SearchDeletionTargetState.DELETE_DISPATCHED);
    }
}
~~~

**AuthenticatedActor, SearchDeletionPolicy, SearchSuppressionLedger và SearchTargetDispatcher** là các kiểu giả định cần hiện thực. Production phải thêm transactional outbox, policy/hold recheck, target state machine, idempotency, backoff, ACL, timeout và audit. Những hành động như **DROP INDEX hoặc DESTROY KEY** phải có quyền/phê duyệt riêng, không cấp toàn cluster cho service này.

### 26.1. Delete API không nên trả raw document để xác nhận

Một API có thể trả **requestRef/targetRefs/state**. Không đưa plaintext, attachment hoặc OCR text vào response hoặc log. Một response HTTP 202 Accepted chỉ chứng minh job được nhận, không xác nhận toàn bộ dữ liệu đã xóa.

## 27. SQL ledger và optimistic locking

Schema minh họa:

~~~text
search_deletion_requests(
  deletion_ref, tenant_ref, asset_ref, decision_ref,
  policy_version, current_state, version, created_at
)

search_deletion_targets(
  target_ref, deletion_ref, physical_index_ref,
  document_mapping_ref, action_type, state,
  attempt_count, executed_at, verified_at, evidence_ref
)

search_deletion_tombstones(
  tombstone_ref, tenant_ref, asset_ref,
  prohibited_field_refs, decision_version,
  effective_at, release_condition_ref
)

search_deletion_audit(
  audit_ref, deletion_ref, actor_ref,
  transition, reason_code, recorded_at
)
~~~

### 27.1. Chuyển trạng thái an toàn

~~~sql
-- Pseudo SQL. Actor, scope và target ownership phải được
-- xác minh ở service và datastore theo kiến trúc.
UPDATE search_deletion_targets
SET state = :next_state,
    attempt_count = attempt_count + 1
WHERE target_ref = :approved_target_ref
  AND deletion_ref = :approved_deletion_ref
  AND state = :expected_state
  AND :valid_state_transition = TRUE;
~~~

Không cho client tự gửi **:valid_state_transition=true**. Giá trị phải đến từ engine có quyền, kiểm tra version/authority; ví dụ chưa bao gồm một cột version trong bảng target, hệ thống thực tế cần bổ sung **optimistic concurrency/locking phù hợp**.

### 27.2. Không nhầm database tombstone với engine tombstone

**Search deletion tombstone** trong ledger là quyết định nghiệp vụ chặn reindex. **Tombstone/deleted bit** nội bộ search engine là chi tiết storage. Hai thứ có mục đích và vòng đời khác nhau; xóa internal tombstone sau merge không được làm mất business deletion decision.

## 28. Verification: Chứng minh kết quả ở từng mức

Một phương pháp kiểm tra nên có ít nhất:

1. **Decision check:** đúng asset/tenant/field, policy version, hold và approver.
2. **Writer check:** source/CDC/backfill không còn tạo document hoặc field bị cấm.
3. **Search visibility check:** query theo document ID và các search endpoints trả không có nội dung phải xóa.
4. **Representation check:** term/suggest/field/aggregate/highlight/OCR/vector không còn trả raw theo scope.
5. **Alias/index version check:** mọi generation và concrete-index path có quyền được xem xét.
6. **Replica/cross-cluster check:** paths phục vụ khác được đối soát theo topology.
7. **Cache check:** no stale raw response ở app/CDN/semantic cache.
8. **External target check:** partner/provider status ghi ACK/APPLIED/VERIFIED rõ.
9. **Backup/restore check:** snapshot có retention, deletion manifest được reapply trước serving.
10. **Physical disposal assessment:** mô tả giới hạn của engine/storage/crypto; không suy từ zero hits.
11. **Evidence:** ghi verifier, method, scope, timestamp, index generation và trạng thái.
12. **Recheck:** thử lại sau refresh/reindex/restore hoặc khi có incident trigger.

### 28.1. Search verification không nên tạo leakage

Không đưa số điện thoại thật vào query logs của dashboard test để kiểm tra “đã xóa chưa”. Có thể kiểm tra bằng **assetRef/documentRef/metadata và synthetic fixtures** trong boundary được phép; nếu phải xem raw evidence, dùng quyền reviewer riêng.

### 28.2. Verifier cần độc lập tương đối

Job xóa vừa gọi API DELETE rồi tự đặt verified=true mà không query/kiểm tra target là thiếu bằng chứng. Một verifier có thể chạy qua **đường phục vụ thực** và kiểm tra per-target state; tách quyền/evidence theo mức rủi ro.

### 28.3. “Zero hits” cũng có giới hạn

Zero hits có thể do user thiếu quyền, alias sai, query sai field, refresh chưa chạy hoặc data đã được lọc trước search. Phải dùng **trusted known mapping** và cả **negative verification** ở nơi cần. Không dùng zero hits như chứng cứ duy nhất để hứa secure erase.

## 29. Search snapshots, backup và disaster recovery

Một snapshot cũ có thể chứa đủ thông tin để **khôi phục index và query lại document đã xóa**.

Các câu hỏi:

- Snapshot nào chứa index generation/documents trước deletion?
- Nó có retention được duyệt, hold hay bảo toàn riêng không?
- Khả năng xóa snapshot theo scope/per-index/per-file ở engine là gì?
- Thao tác xóa snapshot có ảnh hưởng tính phục hồi hợp lệ khác không?
- Key material để restore/index decrypt được giữ ở đâu?
- Có inventory về cross-region snapshot copies không?
- Khi restore, tombstone ledger/retention decisions được nạp lại thế nào?
- Có cấm serving search trước khi **reapply deletion manifests** không?

### 29.1. Restore runbook

~~~text
Restore search snapshot to isolated environment
 -> Load current authoritative deletion/hold ledger
 -> Block external search and downloads by default
 -> Reconcile data against source and approved projection
 -> Apply deletion decisions / suppress old documents
 -> Rebuild or scrub index versions where required
 -> Verify keyword, suggest, vector and OCR targets
 -> Revalidate IAM/tenant/purpose grants and caches
 -> Allow serving only after gates pass
~~~

Không phục hồi một snapshot cũ trực tiếp vào public search endpoint rồi mới bắt đầu kiểm tra data leakage. **Restore reconciliation** là một phần của yêu cầu xóa, không phải công việc hậu kiểm tùy chọn.

### 29.2. Bản sao bất biến

Khi không thể xóa từng record trong backup, cần **kiểm soát truy cập, expiration plan, biện pháp ngăn serving từ restore và evidence về lifecycle**. Không tuyên bố xóa vật lý ngay hoặc hủy khóa mù quáng khi còn nghĩa vụ giữ bản backup hợp lệ.

## 30. Monitoring, SLA và cảnh báo tái xuất hiện

| Metric | Mục tiêu quan sát | Cẩn trọng |
| --- | --- | --- |
| Approved deletions pending | Bao nhiêu quyết định chưa được xử lý? | Đếm per-target, không chỉ request |
| Time to read suppression | Mất bao lâu để ngăn phục vụ raw? | Không phải thời gian physical wipe |
| Time to search visibility verification | Bao lâu query không còn hit? | Theo endpoint/index, có refresh delays |
| Target deletion failure rate | Target nào retry/partial thường xuyên? | Khác unauthorized request |
| Stale upsert rejected | Tombstone fence chặn bao nhiêu event cũ? | Nhiều event có thể chỉ là replay bình thường |
| Reindex resurrection findings | Có doc bị tạo lại sau approved delete? | Cần ưu tiên điều tra |
| Retired generations outstanding | Index cũ nào vẫn tồn tại? | Có thể cần giữ đúng retention |
| Unknown copy locations | Lineage/copy inventory có blind spots? | Không coi no alerts là an toàn |
| Vector/OCR cleanup coverage | Có xóa mọi dẫn xuất liên quan? | Không lấy keyword index làm đại diện |
| Cache invalidation failures | Search UI/API có stale raw? | Test qua serving path |
| Snapshot restore regressions | Restore có phục vụ dữ liệu quá hạn? | Diễn tập riêng biệt |
| Deletion approval conflicts | Holds/purposes chưa phân xử? | Không ép xóa khi chưa có authority |
| External deletion pending | Provider chưa xác minh target? | ACK khác VERIFIED |
| Raw values in deletion logs | Job có tạo data leaks mới? | Scanner có false negatives |
| Cluster IO/latency during delete | Tác động tới chức năng search hợp lệ? | Không giảm an toàn để tối ưu mù |
| Evidence quality | Bao nhiêu target có method/version được ghi? | Không tối ưu bằng tick “done” |

### 30.1. Dùng mục tiêu khác nhau cho các mức kết quả

Có thể đặt **thời gian ngăn serving** ngắn hơn thời gian **đối soát snapshot/physical storage** theo rủi ro. Không thể lấy SLA “zero hits” để chứng minh mọi bytes đã bị xóa. Các mốc cụ thể phải được đặt bởi chính sách và khả năng hệ thống, không bịa thời hạn pháp lý chung.

## 31. Bộ kiểm thử end-to-end

| Test | Kết quả mong đợi |
| --- | --- |
| Delete một document đúng tenant/index | Không query được ở đúng scope sau visibility gate |
| Client giả tenant hoặc documentRef khác | Authorization DENY, không xóa dữ liệu ngoài scope |
| Delete một field khỏi search | Field không còn indexed/returned theo các paths đã duyệt |
| Xóa field khỏi API nhưng chưa reindex | Test phát hiện legacy indexed values |
| Delete-by-query sai tenant filter | Preflight/guardrail ngăn |
| Bulk delete bị partial failure | Request PARTIAL, retry và reconciliation per target |
| Một doc có nhiều chunk/vector | Xóa đủ child mappings |
| OCR text vẫn trong index phụ | Không coi task hoàn tất |
| Autocomplete còn prefix cũ | Test phát hiện leakage |
| Facet/count/sort dùng giá trị cũ | Không lộ qua query side channel |
| Read fence trước refresh | Không trả raw ở serving path |
| Một replica/search node chậm | Không tự coi toàn cluster verified |
| Index version V3 và V4 cùng hoạt động | Xóa đúng docs trên mọi target có liên quan |
| Direct query index V3 sau alias swap | Không trả dữ liệu ngoài policy |
| Reindex từ snapshot cũ | Tombstone ngăn resurrect |
| CDC nhận delete trước update cũ | Stale update không tạo lại doc |
| Worker crash rồi retry | Idempotency; không đánh dấu sai |
| Delete task timeout nhưng còn chạy | Poll/reconcile, không retry gây nhầm trạng thái |
| New hold xuất hiện trước drop index | Precondition chặn destructive action |
| Hold chỉ một document trong index | Không drop index có tài liệu cần giữ |
| Retention của nguồn vẫn hợp lệ | Có thể loại search projection nhưng không phá source |
| Deletion request được client tự approve | Từ chối nếu thiếu thẩm quyền |
| Snapshot cũ restored | Reapply deletion ledger trước serving |
| Crypto key retired quá sớm | Ngăn phá dữ liệu phải giữ và restore hợp lệ |
| External provider chỉ ACK | PENDING verification, không overall VERIFIED |
| No search hit do query sai | Verifier không ghi pass giả |
| Log deletion request chứa raw phone | Kiểm thử phát hiện và xử lý |
| Search alias được đổi concurrent | Pin generation/version, revalidate |
| Sửa record bị gắn nhầm identity | Xóa projection cũ và dựng projection đúng |
| Test staging từ production snapshot | Chặn key/PII sao chép không được duyệt |
| Cache/CDN giữ raw snippet | Invalidate và test response |
| User có đường direct DB/BI read | Không nhầm xóa search với revoke mọi nơi |
| Retired whole index drop | No serving dependency/hold, physical index absent theo engine |
| Search engine restart/restore after delete | Không hồi sinh dữ liệu cần xóa |
| Query cancellation trong job | Theo dõi partial và target retries |
| Unscannable or unknown metadata | Review/restrict, không tự coi sạch |

### 31.1. Given–When–Then

~~~text
Given:
  - tenant A có ORDER-041 đã có quyết định loại contact khỏi search
  - tenant B có ORDER-041 với ID nghiệp vụ tương tự
When:
  - deletion worker xử lý target mapping từ tenant A
Then:
  - mọi search representation liên quan tenant A được xử lý
  - không xóa hoặc làm lộ record tenant B
  - audit ghi tenant/asset refs và method, không ghi phone

Given:
  - delete ở index V4 đã được áp
  - indexer nhận event update V3 cũ qua CDC
When:
  - worker định upsert từ source snapshot cũ
Then:
  - tombstone/decision ledger từ chối nội dung bị cấm
  - không tái xuất raw field vào search hoặc vector index
  - có metric stale_upsert_rejected

Given:
  - main keyword index trả zero hits
  - suggest index và OCR chunks còn bản cũ
When:
  - verifier đánh giá toàn bộ request
Then:
  - overallStatus = PARTIAL_EXECUTION
  - lập target jobs cho suggest và OCR
  - không báo xóa toàn bộ đã VERIFIED

Given:
  - snapshot tạo trước deletion được restore để DR
When:
  - chuẩn bị mở search phục vụ người dùng
Then:
  - load ledger/retention/hold hiệu lực
  - reconcile/de-index suppressed records
  - test API, suggestions, vector paths
  - chỉ mở serving sau khi policy gates đạt
~~~

### 31.2. Test data và negative probes

Ưu tiên **synthetic docs** mang token giả và tenant/subject refs không có thật. Dùng test fixtures cho index old/new generations, out-of-order CDC, OCR chunks, vector points, alias swap và snapshot restore; không đưa raw khách hàng vào CI/search logs chỉ để kiểm thử deletion.

## 32. Case study: Loại dữ liệu giao vận khỏi chỉ mục tìm kiếm

Một hệ thống thương mại có dữ liệu:

~~~text
orders(
  order_ref, tenant_ref, customer_ref,
  status, recipient_phone, delivery_address,
  delivery_note, completed_at
)

delivery_documents(
  document_ref, order_ref, tenant_ref,
  pdf_object_ref, ocr_text_ref, classification
)

search_document_mapping(
  source_asset_ref, tenant_ref,
  index_generation_ref, search_doc_ref,
  derivative_kind, source_version
)

search_deletion_decisions(
  deletion_ref, tenant_ref, source_asset_ref,
  policy_ref, decision_version, state
)

search_deletion_targets(
  deletion_ref, target_ref, action_state,
  verified_at, evidence_ref
)
~~~

### 32.1. Bối cảnh

- Service Order sử dụng application-level encryption cho phone/address tại DB.
- Search index **orders-v3** và **orders-v4** chứa source projection cũ có phone/address cho Support.
- Notification chỉ cần status, nhưng có event cũ gồm full OrderEntity.
- Chứng từ PDF có OCR text/index và embeddings cho RAG hỗ trợ nội bộ.
- Support không còn quyền raw một số trường sau khi case đóng.
- Courier có thể tra cứu đơn đã giao xong nếu API chưa kiểm tra effective assignment.
- Search alias đang đọc V4; V3 còn được phép direct query cho một dashboard cũ.
- Một job backfill V5 lấy snapshot cũ, chưa tích hợp deletion ledger.
- Autocomplete index giữ prefixes từ địa chỉ/recipientNote.
- Một snapshot của V3 có dữ liệu cũ; restore rehearsal chưa dùng deletion manifest.
- Một số chứng từ có preservation hold đã được kiểm chứng.
- Data owner quyết định **ngừng index raw contact và xóa search projections không còn purpose**, nhưng vẫn giữ đúng chứng từ cần thiết trong vault theo policy.

### 32.2. Asset graph tối thiểu

~~~mermaid
flowchart TD
    A[(Orders source)] --> B[Order search V3]
    A --> C[Order search V4]
    A --> D[Backfill V5 pending]
    A --> E[Suggest/Autocomplete]
    F[(Delivery PDF)] --> G[OCR text index]
    G --> H[Vector chunks / RAG]
    B --> I[Snapshot V3]
    C --> J[Search API]
    E --> J
    H --> K[Internal retrieval API]
    L[Approved deletion ledger] --> B
    L --> C
    L --> D
    L --> E
    L --> G
    L --> H
    L --> M[Restore reconciliation]
    I --> M
~~~

### 32.3. Quyết định scoped

| Asset/representation | Quyết định | Lưu ý |
| --- | --- | --- |
| DB order source | Retain/restrict theo business purpose/retention | Không xóa mù khi search purpose hết |
| V3/V4 raw contact field | Remove from searchable projection | Không chỉ che field trong UI |
| V5 backfill | Apply tombstones + new minimal projection | Chặn tái sinh |
| Suggest index | Delete contact/address suggestions | Kiểm tra autocomplete |
| OCR text index | Xóa/giới hạn theo document scope và hold | Không phá chứng từ phải giữ |
| Vector chunks | Delete wrong/expired derived chunks | Cần mapping một nguồn → nhiều chunks |
| Support Search API | Read fence + field/record authorization | Chống stale queries |
| Export/BI | Rà soát riêng ngoài search | Xóa index không đủ |
| V3 snapshot | Retention/restore reconciliation | Không tự tuyên bố đã xóa backup |
| External provider | Notify/request/reconcile | ACK khác VERIFIED |

### 32.4. Runbook triển khai

1. Xác minh **approved decision, data owner, source/purpose, tenant, hold**.
2. Chốt **asset graph snapshot** và target generations, document/chunk IDs.
3. Bật **read suppression** trên Search API, suggestions và RAG paths liên quan.
4. Ghi quyết định vào deletion ledger; áp **write fences** cho CDC/backfill/replay.
5. Sửa producer/projection để raw contact không được gửi vào search index mới.
6. Với document cũ, dùng **delete/update/reindex** đúng phương pháp và quyền.
7. Đánh giá V3 có thể drop toàn index hay phải xử lý từng tài liệu vì còn consumer/hold.
8. Rà lại V4, V5, autocomplete, OCR, vector collection với mapping per asset.
9. Kiểm tra job trạng thái theo target; xử lý version conflicts, retries và partial failures.
10. Xác minh query search bằng trusted documentRef, không query raw phone trong log.
11. Test highlights, facet/count, suggestions, semantic retrieval và direct-index queries.
12. Kiểm tra snapshot backup policy; thiết kế **restore gate** dựa deletion ledger.
13. Với PDF có hold, preserve đúng source evidence nhưng **không mặc định để OCR searchable rộng**.
14. Đối soát logs, exports, BI và partner copies trong workflow disposition riêng.
15. Ghi bằng chứng VERIFIED/PENDING theo từng target, audit metadata-only.
16. Chạy reindex từ snapshot synthetic để kiểm tra không resurrect.
17. Đóng request chỉ khi scope được xác minh, hoặc ghi rõ PARTIAL và follow-up.

### 32.5. Evidence sau thao tác

~~~json
{
  "deletionRef": "DEL-SEARCH-DEMO-052",
  "scopeRef": "COMPLETED-ORDERS-DEMO",
  "decisionVersion": 5,
  "targets": [
    {
      "target": "orders-v4",
      "state": "NOT_SEARCHABLE_VERIFIED",
      "verificationMethod": "trusted_id_query_plus_field_checks"
    },
    {
      "target": "orders-v3",
      "state": "PENDING_OWNER_DECOMMISSION_REVIEW",
      "verificationMethod": null
    },
    {
      "target": "suggest-v2",
      "state": "NOT_SEARCHABLE_VERIFIED",
      "verificationMethod": "authorized_suggestion_probe"
    },
    {
      "target": "semantic-v2",
      "state": "PARTIAL",
      "verificationMethod": "chunk_mapping_reconciliation"
    },
    {
      "target": "snapshot-v3",
      "state": "RETAIN_UNDER_BACKUP_POLICY",
      "verificationMethod": "restore_gate_test_pending"
    }
  ],
  "overallState": "PARTIAL_EXECUTION"
}
~~~

Việc một snapshot còn retention hợp lệ **không phải tự động vi phạm**, nhưng phải có giới hạn quyền, expiry và restore controls. Không gán overall VERIFIED nếu V3 và semantic chunks còn PENDING.

### 32.6. Tiêu chí nghiệm thu

- Tất cả search outputs không còn phát raw fields ngoài purpose/permissions.
- Tombstone/ledger ngăn old CDC events tái index data bị cấm.
- V3/V4/V5 generations và aliases được quản lý/đối soát.
- Autocomplete, OCR và vector search được kiểm tra riêng.
- Không drop index có dữ liệu/consumer/hold cần giữ chưa review.
- Source raw data còn retention được bảo vệ, không tiếp tục search rộng.
- Backup snapshot/restore không làm xuất hiện lại hồ sơ đã phải loại.
- Worker deletion có scope, idempotency, audit và privilege separation.
- Evidence per target đủ để phân biệt NOT_SEARCHABLE với physical disposal.
- Không có raw data mới trong ticket, logs hoặc test fixtures.
- Các target ngoài quyền quan sát được ghi PENDING/UNKNOWN trung thực.

### 32.7. Bài tập cho người học

1. Sự khác biệt giữa **delete document**, **delete index**, **remove field** là gì?
2. Vì sao một document bị xóa khỏi kết quả tìm kiếm chưa chắc đã bị xóa khỏi segment/snapshot?
3. Một nguồn PDF sinh 30 chunks, làm sao lập mapping xóa đúng toàn bộ?
4. Khi nào deletion tombstone nên tồn tại lâu hơn index document?
5. Vì sao xóa field ở API response không đủ cho inverted index?
6. Nếu index V4 sạch nhưng V3 còn query trực tiếp, trạng thái tổng thể là gì?
7. Delete-by-query có rủi ro gì khi thiếu tenant filter?
8. Làm sao chặn upsert cũ sau delete khi CDC event đến sai thứ tự?
9. Vì sao một index cũ có hold không được drop mù quáng?
10. Làm sao bảo đảm reindex V5 không tái nạp phone?
11. Chỉ số refresh=wait_for có chứng minh physical wipe không?
12. Khi xóa keyword index, vector index có tự sạch không?
13. Restore snapshot có cần áp deletion manifest trước serving không?
14. Làm sao test zero hits mà không ghi raw PII vào query logs?
15. Vì sao ACK provider không đồng nghĩa mọi bản sao đã được xóa?

## 33. Sai lầm thường gặp

**Sai lầm 1 — “DELETE trả 200 nghĩa dữ liệu đã biến mất khỏi mọi nơi.”**  
Response API là một bằng chứng có scope; cần query visibility, copy reconciliation và restore controls.

**Sai lầm 2 — “Một lần query zero hits nghĩa secure wipe.”**  
Zero hits không chứng minh bytes trong segment, replica, filesystem hoặc snapshot đã được xử lý vật lý.

**Sai lầm 3 — “Xóa source DB là index tự sạch.”**  
CDC/job có thể mất event hoặc còn backlog; phải verify search targets.

**Sai lầm 4 — “Chỉ cần xóa index version hiện tại.”**  
Legacy index, alias, suggest, vector, OCR và direct query có thể còn bản.

**Sai lầm 5 — “Tắt field ở DTO là xóa khỏi index.”**  
Term dictionary, facets, stored fields, highlights và direct queries có thể vẫn dùng giá trị.

**Sai lầm 6 — “Chỉ cần force merge là secure erase.”**  
Compaction không tự xóa snapshot hoặc chứng minh storage overwrite và có thể làm cluster quá tải.

**Sai lầm 7 — “Một 404 chứng minh toàn hệ thống đã xóa.”**  
Có thể sai index/routing/documentId hoặc mới không có ở một target.

**Sai lầm 8 — “Delete event xử lý xong thì bỏ tombstone.”**  
Backfill/restore có thể tạo lại dữ liệu; cần ledger fence còn hiệu lực.

**Sai lầm 9 — “Last-write-wins theo timestamp client là đủ.”**  
Clock/race/event ordering có thể khiến update cũ ghi lại dữ liệu.

**Sai lầm 10 — “Vector không lưu plaintext nên không cần xóa.”**  
Vector/chunks/metadata có thể chứa dữ liệu dẫn xuất cần quản trị riêng.

**Sai lầm 11 — “Xóa search data phải xóa luôn chứng từ nguồn.”**  
Một chứng từ có thể còn nghĩa vụ giữ; search access và preservation khác nhau.

**Sai lầm 12 — “Backup được mã hóa thì không liên quan.”**  
Restore có thể hồi sinh docs, alias và grants cũ; cần reconciliation.

**Sai lầm 13 — “Xóa cả index dễ hơn kiểm tra scope.”**  
Drop index có thể phá dữ liệu/consumer khác, ảnh hưởng availability và preservation.

**Sai lầm 14 — “Job completed = toàn bộ deletion verified.”**  
Partial target, stale cache và external copies phải được ghi rõ.

**Sai lầm 15 — “Log raw document giúp dễ chứng minh deletion.”**  
Đây là bản sao mới; ưu tiên metadata/evidenceRef có quyền.

## 34. Checklist triển khai Delete search index

- **Scope:** Quyết định rõ document/field/cohort/whole index, tenant/subject/asset/version.
- **Authority:** Có owner, policy, retention/hold review, approver và quyền riêng cho destructive operations.
- **Inventory:** Source, mappings, aliases, physical generations, search representations.
- **Lineage:** Suggest/autocomplete/OCR/vector/chunks/preview và external provider.
- **Purpose:** Searchable data còn cần không? Có thể giữ status/aggregate thay raw?
- **Classification:** Label/category/unknown conflict được xử lý theo policy.
- **Read access:** PEP và tenant/field authorization, read fence trước eventual cleanup.
- **Write access:** Tombstone/ledger áp cho CDC, ETL, reindex, backfill, retry.
- **IDs:** Trusted document mapping, không dùng raw PII làm ID/query log.
- **Delete by ID:** Có đủ child IDs và đúng target/routing.
- **Delete by query:** Preflight tenant filter, expected scope, partial failures, throttling.
- **Delete whole index:** Chỉ concrete generation được duyệt, không wildcard tùy tiện.
- **Alias:** Read/write aliases, direct query, rollover và migration được đối soát.
- **Visibility:** Refresh semantics được hiểu đúng; zero hits có method/scope.
- **Physical storage:** Segment merge/replica/snapshot không bị nhầm với instant secure wipe.
- **Vector/OCR:** Per-derived-asset deletion và query verification.
- **Cache:** CDN, query cache, suggest/highlight/semantic caches được xử lý.
- **Snapshot:** Backup retention, key access và restore gate được đánh giá.
- **External:** Partner ACK/APPLIED/VERIFIED tách biệt.
- **Concurrency:** Versioning, idempotency, last-write/race và source updates.
- **Holds:** Recheck trước destructive actions, giữ chứng cứ đúng scope.
- **Governance:** Separation of duties, blast-radius guardrails.
- **Metrics:** Time to suppress, deletion backlog, PENDING, resurrected docs.
- **Audit:** Metadata-only, không log raw phone/address/document.
- **Tests:** Cross-tenant, CDC order, alias swap, legacy index, vector, restore.
- **Evidence:** Outcome per target, không gộp pending thành verified.
- **Closure:** Kết luận theo phạm vi và nêu rõ residual risks.

## 35. Tổng kết

**Delete search index** không đơn giản là gọi DELETE trên một endpoint. Trong hệ thống dữ liệu phân tán, search có thể giữ **stored fields, tokens, suggestions, OCR text, vector embeddings, replicas, aliases, snapshots và các bản copy bên thứ ba**. Một document biến mất khỏi kết quả tìm kiếm không đồng nghĩa dữ liệu đã được loại khỏi mọi storage hoặc không thể phục hồi.

Chuỗi thực hành là **xác minh quyền và điều kiện retention/hold → chốt scope asset/tenant/field/index và lineage → chặn phục vụ qua read fence → ghi deletion ledger/tombstone → xóa hoặc dựng lại các index projections theo target → ngăn stale CDC/backfill/reindex → kiểm tra query visibility cùng suggest/OCR/vector → đối soát aliases, replicas, snapshots, external copies và restore → lưu evidence theo mức bảo đảm → tiếp tục xử lý PENDING hoặc đóng VERIFIED trong scope đã chứng minh**.

Một kết quả tốt phải **vừa bảo vệ ngay đầu ra tìm kiếm, vừa ngăn dữ liệu đã loại xuất hiện lại và không phá những dữ liệu cần bảo toàn hợp lệ**. Báo cáo cần phân biệt trung thực giữa **đã nhận lệnh xóa, không còn searchable, đã đối soát bản sao và xóa vật lý có bằng chứng**, thay vì gộp tất cả thành một dấu hoàn thành.



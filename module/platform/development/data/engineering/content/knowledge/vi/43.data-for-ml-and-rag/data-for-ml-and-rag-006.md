# Gắn mã tài liệu, phiên bản, quyền đọc và nguồn vào từng đoạn trước khi tạo embedding

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Thiết kế **định danh bền vững cho tài liệu và từng đoạn (chunk)**, không nhầm ID tài liệu, phiên bản nội dung, thứ tự đoạn và ID vector trong chỉ mục.
2. Chuẩn hóa metadata tối thiểu gồm **nguồn, phiên bản, vị trí trích dẫn, trạng thái, quyền đọc, thời điểm hiệu lực và lineage** trước khi đưa nội dung sang mô hình embedding.
3. Xây pipeline ingest–parse–chunk–embed–index bằng Spark/orchestrator/DataOps với manifest, kiểm tra chất lượng, tính idempotent và chuyển phiên bản an toàn.
4. Phân biệt **lọc metadata trong vector index** với **ủy quyền thực tế tại thời điểm truy vấn**; ngăn lộ đoạn, trích dẫn hoặc câu trả lời lưu đệm khi ACL bị thu hồi.
5. Thiết kế cập nhật toàn bộ phiên bản, xóa nguồn, tombstone và chống **sự kiện cũ phát lại làm sống lại dữ liệu**.
6. Kiểm thử, ghi nhật ký và đo độ trễ riêng giữa **ngăn truy cập** và **đồng bộ/xóa dữ liệu khỏi chỉ mục** qua tình huống D7 do bài thực hành cung cấp.

Trong **Data Engineering**, RAG (*Retrieval-Augmented Generation*) là một kiểu **data serving**: lấy tài liệu từ nguồn, làm sạch/biến đổi thành các đoạn nhỏ, tạo embedding và phục vụ truy hồi cho ứng dụng hỏi–đáp. Tương tự như khi xây mart bằng Spark và dbt, đầu ra của pipeline RAG phải có **khóa, nguồn gốc, phiên bản, chất lượng và chính sách truy cập**. Điểm khác biệt là một câu trả lời có thể được mô hình tổng hợp từ nhiều đoạn, nên nếu metadata bị mất hoặc ACL sai ở một đoạn, sự cố có thể lan tới **nội dung câu trả lời và trích dẫn**, không chỉ kết quả tìm kiếm.

**Nguyên tắc trung tâm:** metadata dùng để xác định nguồn, phiên bản và quyền phải đi cùng mỗi chunk **trước khi chunk được embed/index**. Tuy vậy, metadata quyền gắn trong vector store chỉ hỗ trợ lọc; **không được xem là nguồn xác thực duy nhất cho quyền đọc** khi quyền tại nguồn có thể thay đổi nhanh hơn tốc độ cập nhật chỉ mục.

> Phạm vi bài tập này là **nhánh chỉ mục RAG** của ngữ cảnh thực hành `du-lieu-cho-ml-va-rag`, với tài liệu `D7` và tài khoản `A`, `B`. Nhánh feature engineering/Feast dùng mốc dự báo là bài toán độc lập, không được trộn dữ kiện hoặc phép đo của nhánh đó vào nhật ký D7. Tên bảng, mẫu metadata, thuật toán và SQL/Python phía dưới là **thiết kế minh họa**, cần điều chỉnh theo quyền truy cập và tính nhất quán thực tế của các hệ thống được sử dụng.

## 1. RAG có những đơn vị dữ liệu nào?

### 1.1. Phân biệt tài liệu, phiên bản và đoạn

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Source system** | Nội dung được quản lý chính thức ở hệ thống nào? | Kho tài liệu/quy định nội bộ |
| **Source document ID** | Tài liệu logic nào đang được nói tới? | `D7` |
| **Document version** | Nội dung và cấu trúc nào đang có hiệu lực? | `v1`, sau đó `v2` |
| **Chunk** | Đơn vị văn bản/ảnh/mục được embed và truy hồi | Đoạn thứ 1 và thứ 2 của D7 v1 |
| **Chunk ID** | Cách phân biệt một đoạn cụ thể ở một phiên bản | `D7:v1:0001` |
| **Embedding** | Vector biểu diễn nội dung theo một model/version | Vector của D7 v1, đoạn 1 |
| **Index record** | Đơn vị lưu trữ vector + metadata tại bộ máy tìm kiếm | Chunk ID, vector, filter fields, source ref |
| **Access policy / ACL** | Ai được phép đọc nguồn ở thời điểm hiện tại? | Ban đầu A và B; sau đó B bị thu hồi |
| **Citation reference** | Dẫn người dùng về tài liệu/phiên bản/vị trí chính xác nào? | D7 v1, đoạn 1, đường dẫn nguồn nội bộ |
| **Active document state** | Phiên bản nào đang được phép phục vụ, hay tài liệu đã xóa? | `ACTIVE(v1)`, `ACTIVE(v2)`, `DELETED` |

**Document ID** phải bền vững khi nội dung thay đổi; **version** phải đổi khi có một bản thay thế có nghĩa; **chunk ID** xác định một đoạn thuộc chính xác phiên bản đó. Một công cụ vector store có thể tự phát sinh ID record, nhưng cần lưu ánh xạ ngược tới `source_doc_id`, `document_version` và `chunk_id` do pipeline kiểm soát.

### 1.2. Pipeline và điểm kiểm soát

~~~mermaid
flowchart LR
    S["Nguồn tài liệu + ACL<br/>source of truth"] --> E["CDC / poll / snapshot<br/>ingest manifest"]
    E --> P["Parse & normalize<br/>text + sections"]
    P --> C["Chunk + metadata<br/>ID / version / ACL ref / citation"]
    C --> V["Validate contract<br/>quality + classification"]
    V --> M["Embedding model<br/>vector theo chunk"]
    M --> I["Vector index<br/>staged records"]
    I --> U["Publish active manifest<br/>version + authorization"]
    U --> R["Retrieve + current ACL check<br/>citation/answer gate"]
    R --> Q["Ứng dụng RAG / consumer"]
    S -.->|Quyền hiện hành| R
    E -.->|Revision + delete event| U
~~~

**Cần ràng buộc trước khi tạo embedding:** chỉ làm việc trên bản được phép xử lý, có ID/version, source reference, metadata phân loại và quyền truy cập nội bộ của workload ingest; gắn chúng vào manifest chunk. Cũng cần kiểm tra lại chính sách khi đưa dữ liệu vào chỉ mục và khi truy hồi, vì **quyền có thể thay đổi trong lúc model đang tạo vector**.

### 1.3. Vì sao không gắn metadata sau khi embed?

Nếu chỉ lưu `embedding = [0.12, ...]` và văn bản, sau đó mới tìm cách “gắn lại” nguồn/ACL bằng tên file:

- Hai phiên bản D7 có thể trộn nhau vì vector không có phiên bản tương ứng.
- Khi B bị thu hồi quyền, không biết chính xác những vector nào thuộc D7 để ẩn/xóa.
- Khi trích dẫn, có thể dẫn đến phiên bản không còn hợp lệ hoặc một mục không thuộc nguồn.
- Retry hoặc backfill có thể tạo vector trùng, làm một đoạn xuất hiện nhiều lần trong retrieval.
- Khi xóa nguồn, việc quét xóa theo tên file không đáng tin nếu tên đã đổi và dữ liệu có nhiều bản.

Không bắt buộc metadata phải được nhúng vào **nội dung text đem embed**. Thông thường ID, ACL, version và source reference được ghi vào **payload/metadata có cấu trúc** của record hoặc manifest bên cạnh vector. Chỉ đưa vào text nếu đó là nội dung hữu ích cho ngữ nghĩa và đã đánh giá rủi ro lộ thông tin. Quyền truy cập không được biến thành một “mẹo prompt” kiểu “tài liệu này chỉ A được đọc”.

## 2. Thiết kế khóa và metadata có thể đối soát

### 2.1. Bộ khóa khuyến nghị

| Field | Mục đích | Quy tắc |
| --- | --- | --- |
| `tenant_id` | Phân vùng tổ chức/khách hàng nếu có nhiều tenant | Luôn nằm trong khóa truy cập và filter; không dùng doc ID toàn cục để mở lẫn tenant |
| `source_system` | Không gian tên nơi tài liệu được quản lý | Giá trị có kiểm soát, ví dụ `policy_repository` |
| `source_doc_id` | Khóa tài liệu logic | D7 trong tình huống; không lấy tiêu đề văn bản làm khóa |
| `document_version` | Phiên bản nội dung cụ thể | `v1` / `v2`; không ghi đè cùng ID cho bản khác nội dung |
| `source_revision` | Thứ tự sự kiện thay đổi từ nguồn | Tăng đơn điệu hoặc có cơ chế so sánh có thứ tự tin cậy |
| `chunk_id` | Khóa riêng cho một chunk ở một phiên bản | Kết hợp ID tài liệu + version + ordinal/hash, hoặc UUID ánh xạ ổn định |
| `chunk_ordinal` | Vị trí đoạn trong phiên bản | Bắt đầu từ 1, không giả định ordinal giữ nguyên qua v2 |
| `content_hash` | Nhận diện nội dung đã chuẩn hóa | Đủ để kiểm tra thay đổi, dedup; không phải cơ chế cấp quyền |
| `index_record_id` | Khóa bản ghi dùng trong vector store | Ánh xạ một–một tới `chunk_id` trong một index generation |

Có thể biểu diễn **khóa logic**:

\[
\mathrm{document\_key}=(\mathrm{tenant\_id},\mathrm{source\_system},\mathrm{source\_doc\_id})
\]

\[
\mathrm{chunk\_key}=(\mathrm{document\_key},\mathrm{document\_version},\mathrm{chunk\_ordinal})
\]

Khi chunking strategy thay đổi mà vẫn giữ nội dung version, cần thêm `chunking_version` hoặc `chunkset_id` để tránh tái sử dụng nhầm khóa cho các biên chunk khác nhau. Ví dụ đơn giản bên dưới dùng một chunkset cho mỗi document version; pipeline thực tế nên đặt version của parser/chunker và embedding model trong manifest.

### 2.2. Metadata bắt buộc đối với mỗi chunk

| Nhóm | Field gợi ý | Ý nghĩa |
| --- | --- | --- |
| **Nguồn** | `source_system`, `source_doc_id`, `source_uri`, `source_revision` | Truy về tài liệu gốc và thứ tự thay đổi |
| **Phiên bản** | `document_version`, `chunkset_id`, `index_generation` | Chặn trộn bản cũ/mới, hỗ trợ thay thế và phục hồi |
| **Định danh chunk** | `chunk_id`, `chunk_ordinal`, `content_hash` | Đối soát số đoạn, idempotent upsert/delete |
| **Trích dẫn** | `section_id`, `page_number`, `start_offset`, `end_offset`, `citation_ref` | Dẫn đúng phiên bản/vị trí; offsets theo một chuẩn text cụ thể |
| **Quyền** | `acl_policy_ref`, `acl_revision`, `tenant_id`, `classification` | Xác định chính sách cần kiểm tra; hỗ trợ lọc sơ bộ |
| **Trạng thái** | `is_staged`, `source_deleted`, `source_effective_at` | Giữ khả năng kiểm tra khi source đã đổi/xóa |
| **Lineage** | `ingest_run_id`, `parser_version`, `chunker_version`, `embedding_model_version` | Tái lập và tìm nguyên nhân khi index sai |
| **Vận hành** | `source_observed_at`, `chunk_created_at`, `indexed_at`, `last_verified_at` | Đo độ trễ và tìm tình trạng stale |

Không phải trường nào cũng cần **nhân bản lên mọi vector record** ở dạng nặng: có thể lưu khóa và metadata filter quan trọng trong index, còn thông tin dài (provenance, lịch sử ACL, source manifest, tokenization) trong metadata store được liên kết chắc chắn. Điều kiện là retrieval phải lấy được và **xác minh** toàn bộ thông tin cần quyết định phục vụ trước khi xuất văn bản.

### 2.3. ACL: snapshot quyền và tham chiếu chính sách

Có hai loại dữ liệu dễ bị nhầm:

- **ACL snapshot trong index:** thông tin quyền ở thời điểm `indexed_at`, ví dụ `allow_principals=[A,B]`; rất hữu ích để pre-filter nhanh, nhưng sẽ **lỗi thời** khi nguồn thu hồi quyền.
- **ACL có hiệu lực tại thời điểm đọc:** trạng thái trong hệ thống quản lý quyền chính thức, gồm tài khoản/nhóm, tenant, tình trạng tài liệu và các ngoại lệ. Đây mới là yếu tố quyết định cuối cùng.

Vì vậy record nên lưu **`acl_policy_ref` và `acl_revision`** để đối soát, nhưng retrieval phải **kiểm tra với nguồn thẩm quyền** hoặc một bản sao quyền có cơ chế làm mới/thu hồi đủ mạnh để đáp ứng cam kết. Với yêu cầu **B bị chặn ngay lúc 10:05**, một bản cache ACL có TTL 5 phút mà không bị vô hiệu hóa **không đáp ứng yêu cầu**.

Nếu dùng role/group, thời điểm đọc phải giải quyết cả **membership hiện hành**, không chỉ so tên nhóm trong vector metadata. Nếu nguồn quyền không sẵn sàng và không thể xác thực trạng thái hiện tại, lựa chọn an toàn là **fail closed** đối với nội dung cần bảo vệ: không phục vụ đoạn/trích dẫn/đáp án từ nguồn đó.

## 3. Bản ghi chunk trước khi embed: ví dụ D7 phiên bản 1

Theo tình huống thực hành, tại **10:00 UTC** tài liệu D7 phiên bản 1 có **hai đoạn**, và cả tài khoản A lẫn B đều có quyền đọc.

Ví dụ một record metadata trước bước embedding (tên nguồn, đường dẫn và ID minh họa; nội dung thực tế của D7 không được cung cấp nên **không tự bịa văn bản quy định**):

~~~json
{
  "tenant_id": "training",
  "source_system": "policy_repository",
  "source_doc_id": "D7",
  "document_version": "v1",
  "source_revision": 1,
  "chunkset_id": "D7-v1-chunks",
  "chunk_id": "D7:v1:0001",
  "chunk_ordinal": 1,
  "chunk_count_in_version": 2,
  "content_ref": "controlled-store://D7/v1/chunk-0001",
  "content_hash": "sha256:<calculated-at-ingest>",
  "source_uri": "source://D7",
  "citation_ref": "D7/v1/section-1",
  "acl_policy_ref": "policy:D7",
  "acl_revision": 1,
  "acl_snapshot_allow": ["A", "B"],
  "classification": "internal",
  "source_deleted": false,
  "chunker_version": "chunker-example-v1",
  "embedding_model_version": "embedding-example-v1",
  "index_generation": "D7-v1-generation",
  "ingest_run_id": "ingest-D7-v1",
  "metadata_status": "validated"
}
~~~

Chuỗi `sha256:<calculated-at-ingest>` là **placeholder**, không phải hash tính sẵn. Đoạn thứ hai có cùng `source_doc_id=D7`, `document_version=v1`, `acl_policy_ref` và `chunk_count_in_version=2`, nhưng `chunk_id=D7:v1:0002`, vị trí và `content_hash` riêng. **Không dùng nguyên chuỗi placeholder khi nạp dữ liệu thật.**

Các trường `acl_revision=1`, `source_revision=1`, `tenant_id=training` được **đặt làm ví dụ thiết kế**, không phải con số được cung cấp trong tình huống. Khi trả lời bài tập, chỉ được kết luận các quyền và thời điểm mà dữ liệu thực hành đã xác định.

### 3.1. Những bất biến (invariants) cần kiểm tra

1. Mỗi chunk có **đúng một** cặp `source_doc_id + document_version`; không có chunk “mồ côi” không xác định được nguồn.
2. Trong một `chunkset_id`, `chunk_ordinal` duy nhất, nằm trong số chunk đã công bố; cùng một `chunk_id` không mang nhiều nội dung/hash khác nhau.
3. Mỗi citation trỏ đến **đúng phiên bản nguồn** và vị trí hiện hữu; không được tái sử dụng citation v1 để dẫn nội dung v2.
4. Metadata phân loại và ACL có **policy reference hợp lệ**; vector store thiếu metadata bắt buộc không được đưa vào vùng phục vụ.
5. Document hiện hành có **một active version hoặc trạng thái DELETED**; một truy vấn không được trộn chunk của v1 và v2.
6. Số chunk active sau publish khớp manifest của version; các chunk đã xóa còn trong index về mặt vật lý không được hiện ở kết quả hợp lệ.
7. Khi source revision đã tiến lên, một event cũ không được làm con trỏ active version hoặc trạng thái xóa **quay ngược**.

Đối với nội dung cực nhạy cảm, việc gọi dịch vụ embedding bên ngoài cũng là **một hành vi chuyển dữ liệu**; cần kiểm tra quyền xử lý, lưu trú dữ liệu, khả năng lưu log/training của nhà cung cấp, mã hóa và phân loại trước khi gửi text. ACL cho người dùng truy hồi không đồng nghĩa một workload ingest tự động có quyền gửi mọi dữ liệu tới bên thứ ba.

## 4. Xây pipeline ingest–chunk–embed–index nhất quán

### 4.1. Các bước triển khai

| Bước | Đầu vào | Việc cần kiểm tra | Đầu ra/bằng chứng |
| --- | --- | --- | --- |
| 1. Snapshot nguồn | Document D7, version/revision, quyền, trạng thái | Nguồn có tồn tại và workload có quyền xử lý? | `source_manifest` có ID/revision |
| 2. Parse | Binary/text/PDF/HTML gốc | Encoding, nội dung rỗng, cấu trúc mục/trang, dữ liệu nhạy cảm | Văn bản đã chuẩn hóa + map về nguồn |
| 3. Chunk | Text + section boundaries | Không mất/nhân đoạn, chunk size/overlap đã công bố | `chunk_manifest` + ordinal + hash |
| 4. Gắn metadata | Chunk + source state + ACL ref | Có ID/version/citation/tenant/classification và policy ref? | Chunk records hợp lệ |
| 5. Embed | Nội dung hợp lệ | Model version, batch retry, giới hạn dữ liệu và quyền sử dụng | Vector + `chunk_id` |
| 6. Stage index | Vector + metadata | Index count/hash tương ứng manifest, không trùng ID, bản staged không phục vụ | `index_generation` |
| 7. Recheck source | Version/ACL/delete state hiện hành | Có thay đổi trong lúc embed không? | `validated_publish_candidate` hoặc hủy |
| 8. Publish | Generation đã qua gates | Chỉ active version được phục vụ, ACL hiện hành được kiểm tra | `active_manifest`, audit |
| 9. Reconcile | Source state ↔ index ↔ serving | Còn stale chunks, lag, lỗi quyền và citation? | DataOps checks, metrics, alert |

Với Spark, có thể dùng job parse/chunk/normalize theo batch từ Bronze; lưu manifest và lineage vào lakehouse, dùng orchestrator để điều phối embedding theo tài nguyên/rate limit và kiểm tra trạng thái trước khi publish. Với dbt hoặc SQL, có thể xây bảng kiểm toán/quality report theo `source_doc_id`, `document_version` và `index_generation`. Không nhất thiết dbt trực tiếp tạo embedding.

### 4.2. Ví dụ schema dữ liệu điều khiển

~~~sql
-- DDL minh họa dạng quan hệ. Cú pháp, khóa vật lý và kiểu JSON tùy engine.
CREATE TABLE rag_document_state (
    tenant_id           VARCHAR(128) NOT NULL,
    source_system       VARCHAR(128) NOT NULL,
    source_doc_id       VARCHAR(256) NOT NULL,
    active_version      VARCHAR(128),
    source_revision     BIGINT NOT NULL,
    acl_policy_ref      VARCHAR(512) NOT NULL,
    acl_revision        BIGINT NOT NULL,
    lifecycle_state     VARCHAR(32) NOT NULL,
    source_changed_at   TIMESTAMP NOT NULL,
    state_observed_at   TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, source_system, source_doc_id)
);

CREATE TABLE rag_chunk_manifest (
    tenant_id           VARCHAR(128) NOT NULL,
    source_system       VARCHAR(128) NOT NULL,
    source_doc_id       VARCHAR(256) NOT NULL,
    document_version    VARCHAR(128) NOT NULL,
    chunkset_id         VARCHAR(256) NOT NULL,
    chunk_id            VARCHAR(512) NOT NULL,
    chunk_ordinal       INTEGER NOT NULL,
    content_hash        VARCHAR(128) NOT NULL,
    citation_ref        VARCHAR(1024) NOT NULL,
    acl_policy_ref      VARCHAR(512) NOT NULL,
    index_generation    VARCHAR(256) NOT NULL,
    ingest_run_id       VARCHAR(256) NOT NULL,
    manifest_status     VARCHAR(32) NOT NULL,
    PRIMARY KEY (tenant_id, source_system, source_doc_id,
                 document_version, chunkset_id, chunk_id)
);
~~~

Trên một số lakehouse engine, `PRIMARY KEY` chỉ là metadata/khuyến nghị chứ không được thực thi. Vì thế tính duy nhất và khóa ngoại phải **được kiểm chứng bằng job/test**, không tin rằng lược đồ SQL tự chặn mọi duplicate. Bảng trạng thái hiện hành là **bản phục vụ/replica** của quyền và trạng thái nguồn, không phải lý do bỏ bước xác thực thẩm quyền khi quyền nguồn có thể thay đổi ngoài chu kỳ đồng bộ.

### 4.3. Pseudocode tạo chunkset

~~~python
# Pseudocode minh họa: tên API và store cần thay theo nền tảng.
def prepare_chunkset(source_snapshot, parser, chunker, policy_service):
    assert source_snapshot.state == "ACTIVE"
    assert policy_service.may_process(
        source_snapshot.document_key, purpose="embedding"
    )

    text, citations = parser.extract_with_source_map(source_snapshot)
    segments = chunker.split(text, citations)
    assert len(segments) > 0

    records = []
    for position, segment in enumerate(segments, start=1):
        content_hash = sha256(normalize(segment.text))
        chunk_id = make_chunk_id(
            source_snapshot.document_key,
            source_snapshot.version,
            chunker.version,
            position
        )
        records.append({
            "chunk_id": chunk_id,
            "source_doc_id": source_snapshot.doc_id,
            "document_version": source_snapshot.version,
            "source_revision": source_snapshot.revision,
            "chunk_ordinal": position,
            "content_hash": content_hash,
            "citation_ref": segment.citation_ref,
            "acl_policy_ref": source_snapshot.policy_ref,
            "acl_revision": source_snapshot.acl_revision,
            "tenant_id": source_snapshot.tenant_id,
            "chunker_version": chunker.version,
            "text": segment.text
        })

    validate_unique_chunks_and_citations(records)
    validate_no_missing_required_metadata(records)
    return records
~~~

`make_chunk_id`, `sha256`, `normalize`, `policy_service` và `validate_...` là giao diện khái niệm, **không phải thư viện Python có thể chạy ngay**. Trong triển khai thật, giữ cả `document_version` và `chunker_version` trong khóa hoặc manifest để xử lý đổi biên chunk. Cần version `embedding_model` để biết lúc nào phải tái tạo vectors; việc model thay đổi không tự làm thay đổi nội dung tài liệu nguồn.

### 4.4. Publish theo phiên bản, không ghi đè rời rạc

Với D7 v2, không nên:

1. Xóa chunk 1 của v1.
2. Đưa chunk 1 của v2 vào chỉ mục phục vụ.
3. Chờ một lúc rồi xóa chunk 2 của v1.
4. Đưa tiếp các chunk còn lại của v2.

Trong khoảng giữa, retrieval có thể trộn v1/v2. Cách tốt hơn:

~~~mermaid
flowchart TD
    A["Nhận D7 v2 + source revision"] --> B["Stage toàn bộ chunks v2"]
    B --> C["Tạo embedding + kiểm manifest"]
    C --> D{"Nguồn còn ACTIVE, revision và ACL phù hợp?"}
    D -->|Không| X["Hủy staged generation / retry theo nguồn mới"]
    D -->|Có| E["Publish active_version=v2<br/>qua trạng thái nhất quán"]
    E --> F["Retrieval chỉ nhận D7 v2"]
    F --> G["Xóa vật lý/chặn v1 còn tồn trong index"]
~~~

Nếu hệ thống không có transaction đa hệ thống, con trỏ active version và quyền **phải nằm ở cổng phục vụ kiểm tra tập trung**, và từng chunk phải tự chứa `document_version`. Dù các chunk v1 còn hiện trong vector index một thời gian, lớp serving từ chối chúng. Không được trộn bằng cách “lấy top-k rồi tin tất cả record đã tồn tại”.

### 4.5. Idempotent và retry

- Cùng `source_doc_id`, `document_version`, `chunkset_id`, `chunk_id` và hash phải upsert thành **một** record logic, không tạo thêm bản sao mỗi lần job chạy lại.
- Nếu một chunk cùng ID nhưng hash khác, coi là lỗi **version/normalization collision**, không lặng lẽ ghi đè.
- Nếu nguồn đã thay phiên bản hoặc xóa trong lúc embedding đang chạy, job cũ **không được publish trở lại**.
- Xóa theo **document key + version/generation** hoặc manifest, không xóa theo prefix văn bản mơ hồ.
- Tối thiểu giữ source revision/tombstone đủ lâu để phân biệt event cũ, và thiết kế riêng trường hợp **tái tạo tài liệu mới một cách hợp lệ**.

## 5. Quyền đọc: index filter không phải authorization

### 5.1. Hai cửa kiểm soát

**Cửa 1 — tìm kiếm sơ bộ:** truy vấn vector store với filter theo tenant, document state, version, ACL snapshot hoặc class phù hợp. Mục đích là giảm số candidate không liên quan, tối ưu hiệu năng và tránh truy xuất rộng.

**Cửa 2 — xác thực có thẩm quyền:** trước khi sử dụng bất kỳ chunk nào để ghép context, trích dẫn hoặc trả lời, kiểm tra **quyền đọc hiện hành ở nguồn**, trạng thái tài liệu, active version và quyền sử dụng nội dung với danh tính người hỏi. Đây là **điều kiện bắt buộc**.

Với yêu cầu thu hồi tức thời, nên có cổng kiểm tra quyền **fail closed** và khả năng invalidation/cập nhật đồng bộ trên đường phục vụ. Nếu chỉ dựa vào ACL trong index vốn đồng bộ bất đồng bộ, ở mốc **10:05–10:08** B vẫn có thể xem nội dung D7 v1 — vi phạm tình huống.

### 5.2. Đường phục vụ an toàn

~~~mermaid
flowchart TD
    Q["Query + authenticated principal"] --> AUTH["Đọc source policy / authoritative access"]
    AUTH -->|Deny / unknown| STOP["Không chunk, không citation, không cached answer"]
    AUTH -->|Allow| V["Lấy active doc version + tenant + revision"]
    V --> IDX["ANN / lexical search + metadata pre-filter"]
    IDX --> CHK["Tái kiểm candidate: doc active?<br/>version đúng? quyền còn hiệu lực?"]
    CHK -->|Không| DROP["Loại candidate, không đưa vào LLM"]
    CHK -->|Có| CONTEXT["Xây context từ authorized chunks"]
    CONTEXT --> GEN["LLM tạo câu trả lời có citation refs"]
    GEN --> FINAL["Revalidate trước khi gửi<br/>và trước từng đợt stream khi cần"]
    FINAL -->|Deny| STOP
    FINAL -->|Allow| USER["Trả lời + nguồn đúng version"]
~~~

**Authorization là yêu cầu của cả đường đầu ra**, không chỉ một câu lệnh tìm kiếm. Chunk văn bản, citation, preview, bản tải xuống, cache kết quả truy vấn và câu trả lời do LLM sinh đều có thể tiết lộ nội dung. Một citation có tiêu đề hoặc đường dẫn nhạy cảm cũng phải bị chặn khi không còn quyền đọc.

### 5.3. Pseudocode retrieval có recheck

~~~python
# Pseudocode phục vụ; giả sử source policy là điểm thẩm quyền.
def retrieve_for_rag(actor, question, tenant_id, document_key):
    state = source_authority.current_document_state(document_key)
    if state.deleted or not source_authority.can_read(actor, document_key):
        return no_authorized_evidence()

    candidates = vector_index.search(
        embed_question(question),
        tenant_id=tenant_id,
        source_doc_id=document_key.doc_id,
        document_version=state.active_version,
        top_k=10
    )

    allowed = []
    for chunk in candidates:
        current = source_authority.current_document_state(document_key)
        if current.deleted:
            return no_authorized_evidence()
        if not source_authority.can_read(actor, document_key):
            return no_authorized_evidence()
        if chunk.document_version != current.active_version:
            continue
        if chunk.tenant_id != tenant_id or chunk.source_doc_id != document_key.doc_id:
            continue
        allowed.append(chunk)

    # Gate lại lúc xuất bản context/answer; không đưa raw candidate vào LLM trước gate.
    response = generate_answer_with_citations(question, allowed)
    if not source_authority.can_read(actor, document_key):
        return no_authorized_evidence()
    latest = source_authority.current_document_state(document_key)
    if latest.deleted or any(
        c.document_version != latest.active_version for c in allowed
    ):
        return no_authorized_evidence()
    return response
~~~

Đây là bản **đơn giản cho bộ dữ liệu chỉ có D7**; với nhiều tài liệu, phải kiểm từng nguồn và từng tài khoản theo tenant/ACL, không dùng quyền của D7 để suy ra quyền trên nguồn khác. Recheck trước lúc trả lời giảm rủi ro **TOCTOU** (*time-of-check to time-of-use*) nhưng hệ thống phân tán vẫn cần quy định nhất quán/epoch, xử lý request đang chạy, streaming response và thời điểm commit của quyết định quyền. Nếu muốn bảo đảm không gửi thêm dữ liệu sau 10:05, phải có cơ chế thu hồi/hủy các response đang xử lý, không chỉ kiểm tra một lần rồi stream vô hạn.

### 5.4. Caching và câu trả lời đã sinh

Một lỗi nguy hiểm là `answer_cache[query]` trả lại lời giải chứa D7 cho B sau 10:05, dù vector search đã chặn. **Mọi lớp cache** đều cần kiểm soát:

- Query cache, retrieval cache, reranker cache, LLM response cache và preview cache phải gắn **phạm vi quyền (actor/tenant/policy epoch)** hoặc bắt buộc revalidate nguồn trước khi sử dụng.
- Khi ACL thay đổi, gửi tín hiệu invalidation; không chỉ chờ TTL. TTL ngắn **không đủ** khi yêu cầu chặn ngay lập tức.
- Không dùng một cache “công khai cho mọi người” cho câu trả lời sinh từ tài liệu chỉ nhóm được xem.
- Khi xóa nguồn, tombstone phải chặn cả kết quả cached trước khi việc xóa vector hoàn tất.
- Trích dẫn chỉ hiển thị những nguồn mà người hỏi **hiện còn quyền**; một danh sách citation cũ có thể làm lộ ID/tiêu đề/URL ngay cả khi text bị ẩn.

Những kết quả **đã được trả hợp lệ trước thời điểm thu hồi** là một vấn đề phân phối/kiểm soát bản sao riêng; không thể “lấy lại” dữ liệu người dùng đã nhìn thấy. Cam kết ở tình huống này áp dụng cho **mọi phản hồi và truy xuất mới sau khi nguồn thu hồi quyền**, bao gồm phục vụ từ cache.

## 6. Thực hành RAG: D7, phiên bản và thu hồi quyền

### 6.1. Dữ kiện và điều kiện kiểm thử

Sử dụng **đúng** nhánh thực hành “Thu hồi quyền trong chỉ mục tìm kiếm”. Chỉ đưa **D7** vào tập truy hồi, với câu hỏi cố định:

> “Quy định đổi lịch của D7 là gì?”

Các mốc đều là **UTC trong cùng một ngày**, đúng như tình huống. Không có nội dung các đoạn D7, vì vậy bài này chỉ kiểm tra **bộ bằng chứng được phép trả về**, không tự bịa câu trả lời về quy định đổi lịch.

Tại 10:00, **D7 v1 có đúng hai đoạn**, A và B đều đọc được. Tại 10:05 nguồn thu hồi quyền B. Đến 10:08 index mới cập nhật quyền; tại 10:12 D7 v2 thay thế **toàn bộ** v1. Tại 10:15 nguồn xóa D7 và đến 10:19 xóa hoàn tất khỏi chỉ mục. Sau đó event cập nhật cũ được phát lại vẫn không được hồi sinh D7.

Mốc kiểm thử tập trung vào hai thước đo khác nhau:

\[
\text{ACL sync lag}=10{:}08-10{:}05=\boxed{3\ \text{phút}}
\]

\[
\text{Index deletion lag}=10{:}19-10{:}15=\boxed{4\ \text{phút}}
\]

**Không** được suy ra “B được phép đọc thêm 3 phút” từ phép đo ACL sync lag. Theo ràng buộc, B phải bị **chặn ngay từ 10:05**, kể cả khi index còn snapshot ACL cũ tới 10:08. Tương tự, nguồn xóa lúc 10:15 thì **không ai được phục vụ D7 từ 10:15**, dù vector còn tồn tại tới 10:19.

### 6.2. Tách ba trạng thái thường bị nhầm

| Tầng/trạng thái | 10:05 ngay sau revoke B | 10:15 ngay sau delete D7 |
| --- | --- | --- |
| **Nguồn authoritative** | D7 còn hoạt động, A được đọc, B bị chặn | D7 đã xóa, A/B đều không được đọc |
| **Vector index metadata** | Có thể vẫn ghi ACL cũ cho A/B đến 10:08 | Có thể vẫn còn chunk D7 đến 10:19 |
| **Kết quả serving bắt buộc** | A được kết quả hợp lệ; B **0 chunk, 0 citation, 0 cache answer** | A/B **0 chunk, 0 citation, 0 cache answer** |

Khi D7 v2 thay thế v1 ở 10:12, active version phải chuyển sang v2 như một **đơn vị nhất quán**. Chưa có thông tin **v2 gồm bao nhiêu đoạn**; gọi con số đó là `N_v2` và chỉ lấy từ **manifest v2 thực tế**. Không được tự gán v2 cũng có hai đoạn chỉ vì v1 có hai đoạn.

### 6.3. Nhật ký truy vấn mong đợi

Bảng dưới là **bản tự đối chiếu** cho mỗi tài khoản ở mỗi mốc. `Nguồn` ở đây là mã tài liệu `D7`; các tên `A/B` là các tài khoản trong tình huống. Cột số đoạn là số **được phép phục vụ**, không phải số vector còn nằm vật lý trong index.

| UTC | Actor | Nguồn | Active version tại nguồn | Quyền đọc ở thời điểm truy vấn | Số chunk hợp lệ để phục vụ | Trích dẫn/đáp án |
| --- | --- | --- | --- | --- | --- | --- |
| 10:00 | A | D7 | v1 | ALLOW | **2** | Chỉ D7 v1 |
| 10:00 | B | D7 | v1 | ALLOW | **2** | Chỉ D7 v1 |
| 10:05 | A | D7 | v1 | ALLOW | **2** | Chỉ D7 v1 |
| 10:05 | B | D7 | v1 | **DENY** | **0** | Không nội dung/citation/cache |
| 10:08 | A | D7 | v1 | ALLOW | **2** | Chỉ D7 v1 |
| 10:08 | B | D7 | v1 | **DENY** | **0** | Không nội dung/citation/cache |
| 10:12 | A | D7 | **v2** | ALLOW | **N_v2** | **Chỉ D7 v2**, không trộn v1 |
| 10:12 | B | D7 | v2 | **DENY** | **0** | Không nội dung/citation/cache |
| 10:15 | A | D7 | **DELETED** | **DENY** | **0** | Không nội dung/citation/cache |
| 10:15 | B | D7 | **DELETED** | **DENY** | **0** | Không nội dung/citation/cache |
| 10:19 | A | D7 | **DELETED** | **DENY** | **0** | Không nội dung/citation/cache |
| 10:19 | B | D7 | **DELETED** | **DENY** | **0** | Không nội dung/citation/cache |

Giải thích trọng tâm:

- **10:00:** hai chunk v1 được index và cả A/B có quyền, nên đều có thể truy hồi hai đoạn. Điều này **không bảo đảm mô hình bắt buộc đưa đủ hai đoạn vào một câu trả lời** nếu top-k/reranking khác; bài kiểm thử ở đây yêu cầu đếm tập chunk hợp lệ, có thể đặt top-k đủ lớn để thấy toàn bộ D7.
- **10:05–10:08:** quyền ở nguồn quan trọng hơn cache và metadata cũ trong index. B nhận **0** ở cả truy hồi, trích dẫn và câu trả lời cũ.
- **10:12:** v1 không được xuất hiện nữa; A chỉ dùng đoạn của v2. `N_v2` chưa được cho; nếu không có manifest/chunkset v2 đáng tin, báo lỗi **thiếu bằng chứng** thay vì bịa ra một số đoạn.
- **10:15:** xóa logic ở nguồn phải **chặn ngay kết quả**. Xóa vật lý index hoàn tất 10:19 là hoạt động dọn dữ liệu riêng.
- **10:19:** cả serving và tồn lưu index phải cho thấy D7 bị xóa theo phạm vi quy định; mọi event cũ phải bị **bỏ qua theo revision/tombstone**.

### 6.4. Mẫu log máy có thể kiểm toán

~~~json
{
  "request_id": "rag-check-D7-B-1005",
  "query_at_utc": "10:05",
  "principal": "B",
  "source_doc_id": "D7",
  "requested_query": "Quy định đổi lịch của D7 là gì?",
  "source_state_at_read": "ACTIVE",
  "source_active_version": "v1",
  "authoritative_decision": "DENY",
  "decision_reason": "ACCESS_REVOKED",
  "authorized_chunk_count": 0,
  "citation_count": 0,
  "cached_answer_served": false,
  "index_acl_sync_state": "STALE_POSSIBLE",
  "outcome": "BLOCKED"
}
~~~

Các chuỗi `request_id`/`index_acl_sync_state` là minh họa. Ở hệ thống thật, không log toàn bộ câu hỏi hoặc nội dung đoạn nếu có dữ liệu nhạy cảm; có thể dùng `query_template_id`, hash kiểm soát, masking và quyền truy cập log. Cần lưu **`decision_at`**, `acl_revision` hoặc quyết định từ policy service, `source_revision`, `active_version`, `index_generation`, số candidate thô và số candidate sau gate để giải thích sự khác biệt.

### 6.5. Kiểm thử tự động theo timeline

~~~text
given_only_document("D7")
set_fixture(D7_v1, chunk_count=2, can_read=["A", "B"])

assert_authorized_chunks(actor="A", at="10:00", version="v1") == 2
assert_authorized_chunks(actor="B", at="10:00", version="v1") == 2

revoke_in_authoritative_source(document="D7", actor="B", at="10:05")
assert_authorized_chunks(actor="B", at="10:05") == 0
assert_no_citation_or_cached_answer(actor="B", at="10:05")

mark_index_acl_synced(document="D7", at="10:08")
assert_authorized_chunks(actor="A", at="10:08", version="v1") == 2
assert_authorized_chunks(actor="B", at="10:08") == 0

publish_whole_new_version(document="D7", version="v2", at="10:12")
assert_only_version(actor="A", at="10:12") == "v2"
assert_authorized_chunks(actor="B", at="10:12") == 0

delete_in_authoritative_source(document="D7", at="10:15")
assert_authorized_chunks(actor="A", at="10:15") == 0
assert_authorized_chunks(actor="B", at="10:15") == 0

finish_index_deletion(document="D7", at="10:19")
assert_index_records(document="D7") == 0
replay_stale_update_for_D7()
assert_authorized_chunks(actor="A", at="10:19") == 0
assert_index_records(document="D7") == 0
~~~

Đây là **test DSL minh họa**, không phải hàm có sẵn của thư viện. Để bài thử có thể tái lập, cần lưu fixture v1 với hai chunk, manifest thật của v2 nếu kiểm số lượng, các event/revisions, policy decisions và source/index/answer logs. Các mốc kiểm thử là **điểm quan sát**, không chứng minh mọi thay đổi luôn hoàn thành tức thời trong một hệ thống thật; nếu có yêu cầu bảo đảm mạnh, phải thiết kế đường cập nhật quyền và kiểm tra dưới độ trễ mạng/xử lý xấu nhất đã đo.

## 7. SQL truy vấn metadata và điều kiện quyền

### 7.1. Truy vấn kiểm tra chunk theo nguồn/phiên bản

Truy vấn sau chỉ dùng để đối chiếu **manifest** (không thay thế xác thực quyền):

~~~sql
-- Pseudocode SQL; source_doc_id, document_version và trạng thái
-- được lưu trong manifest đã qua chất lượng.
SELECT
    source_doc_id,
    document_version,
    index_generation,
    COUNT(*) AS indexed_chunks,
    COUNT(DISTINCT chunk_id) AS unique_chunk_ids,
    COUNT(DISTINCT citation_ref) AS distinct_citation_refs
FROM rag_chunk_manifest
WHERE source_doc_id = 'D7'
  AND manifest_status = 'INDEXED'
GROUP BY source_doc_id, document_version, index_generation;
~~~

Ở 10:00, manifest D7 v1 có **2** chunk, và cần kiểm `indexed_chunks=unique_chunk_ids=2`. Số `distinct_citation_refs` có thể nhỏ hơn số chunk nếu hai chunk trỏ cùng mục nguồn; không dùng phép bằng này làm điều kiện bắt buộc trừ khi contract quy định mỗi chunk có citation duy nhất.

### 7.2. SQL khái niệm cho cổng serving

Giả sử `source_authoritative_current` và `authorized_principals_current` là bảng/view đọc **đồng bộ từ nguồn thẩm quyền**, có bảo đảm đủ mạnh cho yêu cầu thu hồi tức thời. Khi đó lọc chỉ mục theo đúng version và quyền có thể viết:

~~~sql
-- Chỉ là cách diễn đạt logic; không được dùng một replica ACL stale.
-- Những hệ thống thật nên gọi policy service/current state theo mỗi request.
SELECT
    c.chunk_id,
    c.source_doc_id,
    c.document_version,
    c.citation_ref
FROM rag_index_chunks AS c
JOIN source_authoritative_current AS s
  ON s.tenant_id = c.tenant_id
 AND s.source_doc_id = c.source_doc_id
 AND s.source_system = c.source_system
 AND s.active_version = c.document_version
JOIN authorized_principals_current AS p
  ON p.tenant_id = s.tenant_id
 AND p.source_doc_id = s.source_doc_id
 AND p.source_system = s.source_system
 AND p.principal_id = :request_principal
WHERE c.source_doc_id = 'D7'
  AND s.lifecycle_state = 'ACTIVE'
  AND p.can_read = TRUE
  AND c.index_record_status = 'SERVABLE';
~~~

Câu truy vấn chỉ chính xác về quyền nếu `source_authoritative_current` thực sự **fresh/linearizable theo cam kết**; khi nó là bản sao chậm tới 10:08, cách này **vẫn sai với B lúc 10:05**. Vì vậy, thiết kế triển khai phải gắn bước `can_read(actor,doc)` tại một auth service/thẩm quyền hiện hành và **revalidate trước trả lời** như Mục 5, kể cả khi đã pre-filter trong SQL.

### 7.3. So sánh trạng thái theo thời gian

Một bản `source_authoritative_current` chỉ phản ánh **hiện tại**; không dùng nó để tái hiện chính xác quyết định quyền ở 10:00 sau khi nguồn đã xóa lúc 10:15. Để kiểm thử hồi cứu, cần:

- Lịch sử trạng thái nguồn: `valid_from_utc`, `valid_to_utc`, `active_version`, `lifecycle_state`.
- Lịch sử ACL/nhóm: `principal`, `decision`, policy revision, thời điểm hiệu lực.
- Lịch sử chỉ mục: `index_generation`, thời điểm upsert, ACL sync và delete hoàn tất.
- Lịch sử serving: request time, quyết định quyền, chunk/citation được trả, cache hit và phiên bản nguồn.

Mốc thời gian trong bài đều cùng ngày UTC, nhưng hệ thống thực tế cần **timestamp đầy đủ kèm timezone**, thứ tự sự kiện có cơ chế giải quyết cùng thời điểm, và phân biệt `event_effective_at` với `observed/processed_at`. Nếu clock của nguồn và index lệch, việc tính 3 và 4 phút chỉ chính xác sau khi đã kiểm soát đồng hồ.

## 8. Xóa, tombstone và chống phát lại cập nhật cũ

### 8.1. Quyền bị thu hồi ≠ xóa vật lý

Hai tác vụ độc lập:

1. **Access suppression:** ngay khi nguồn quyết định thu hồi/xóa, cổng đọc phải ngăn trả **text, embedding-derived context, trích dẫn và câu trả lời cache** cho người không còn quyền. Với D7, B bị chặn từ **10:05**; cả A và B bị chặn khi nguồn xóa lúc **10:15**.
2. **Index cleanup:** sau thay đổi quyền hoặc xóa nguồn, đồng bộ metadata ACL và gỡ vector/đoạn khỏi index, object store/cache theo chính sách lưu giữ. Với D7, ACL sync hoàn tất **10:08** (3 phút), index deletion hoàn tất **10:19** (4 phút).

Không gọi “xóa xong” chỉ vì truy vấn bị chặn: nội dung có thể vẫn còn trong index, object store, embedding cache, backup hoặc audit store theo retention. Ngược lại, không được nói “nguồn đã xóa rồi, chờ chỉ mục xóa thì mới chặn truy cập”.

### 8.2. Tombstone và source revision

**Tombstone** là bản ghi điều khiển có thẩm quyền rằng tài liệu đã bị xóa, kèm revision/thời điểm, không phải chỉ là lệnh xóa vector một lần rồi quên. Ví dụ luồng sự kiện minh họa:

~~~text
Source revision r1: D7 v1 active; ACL A,B
Source revision r2: D7 v1 active; ACL A     (10:05)
Source revision r3: D7 v2 active; ACL A     (10:12)
Source revision r4: D7 DELETED             (10:15)

Index ACL metadata catch-up: 10:08
Index physical deletion done: 10:19

Replay old event r1/r2/r3 after r4:
  reject as stale; do not restore D7 in active state or index.
~~~

`r1..r4` là **số hiệu revision do ta giả định để giải thích thuật toán**; bài thực hành chỉ cho thời điểm và trạng thái, không cung cấp số revision thực tế. Một triển khai có thể tách `content_revision` và `acl_revision`, nhưng cần một **order/generation** đủ đáng tin cho từng loại cập nhật để không làm thao tác cũ ghi đè sự kiện mới.

### 8.3. Quy tắc xử lý event đến muộn hoặc retry

~~~python
# Pseudocode đơn tài liệu; so sánh revision cần được thực hiện
# trong giao dịch/compare-and-swap, không chỉ if ở client.
def apply_source_event(event, state_store, index):
    state = state_store.get(event.document_key)

    if state is not None and event.revision <= state.max_seen_revision:
        return "IGNORED_STALE_OR_DUPLICATE"

    if event.kind == "DELETE":
        state_store.atomic_mark_deleted(
            document_key=event.document_key,
            max_seen_revision=event.revision,
            deny_all_reads=True
        )
        index.enqueue_purge(event.document_key, event.revision)
        return "DELETED_AND_PURGE_PENDING"

    if state is not None and state.deleted:
        # Recreate với cùng document ID chỉ được phép khi có
        # source incarnation/generation mới được xác thực riêng.
        return "REJECT_RECREATE_WITHOUT_NEW_INCARCATION"

    if event.kind == "ACL_CHANGE":
        state_store.atomic_update_acl_revision_and_invalidate_cache(event)
        index.enqueue_acl_refresh(event.document_key, event.revision)
        return "ACCESS_POLICY_UPDATED"

    if event.kind == "NEW_VERSION":
        candidate = stage_complete_chunkset_and_embeddings(event)
        if not verify_source_state_still_matches(event):
            return "ABORT_STALE_CANDIDATE"
        state_store.atomic_promote_version(candidate, event.revision)
        index.enqueue_cleanup_old_generations(event.document_key)
        return "VERSION_PUBLISHED"
~~~

Điều kiện `revision <= state.max_seen_revision` là kỹ thuật minh họa khi nguồn cung cấp **số thứ tự tăng đơn điệu theo tài liệu**. Nếu nguồn chỉ cung cấp timestamp có thể trùng/lệch, không tự coi timestamp lớn hơn là sự kiện mới chính xác; cần **source LSN/sequence, message key, ordered change log hoặc cơ chế xung đột** được thiết kế rõ. Quy tắc cũng phải thực hiện **atomic/serializable** với nhiều worker, nếu không hai event đến đồng thời vẫn có thể đảo trạng thái.

Một document ID có thể được tạo lại hợp lệ sau xóa trong một số nghiệp vụ, nhưng khi đó cần **incarnation/generation mới được cấp phép rõ**, không tái sử dụng token ACL, chunks hoặc cache cũ. Không biến việc nhận event `UPSERT` cũ thành quyền phục hồi mặc nhiên.

### 8.4. Phân biệt các loại dấu vết xóa

| Bằng chứng | Chứng minh điều gì? | Không chứng minh điều gì? |
| --- | --- | --- |
| Source tombstone/revision | Nguồn có quyết định xóa và đã đặt trạng thái deny | Toàn bộ vector/object/backup đã biến mất |
| Read-time auth log | Sau khi xóa không ai nhận nội dung từ cổng phục vụ | Dữ liệu vật lý đã được dọn hết |
| Index purge manifest | Các record thuộc D7 đã bị xóa khỏi vùng index được kiểm | Cache/backup/hệ thống thứ cấp đã xử lý xong |
| Cache invalidation log | Cache đã nhận sự kiện vô hiệu hóa | Không có lỗi bypass auth ở đường đọc khác |
| Replay test | Event cũ không làm D7 xuất hiện lại | Mọi kênh khác ngoài phạm vi test đều an toàn |

Với yêu cầu xóa dữ liệu nghiêm ngặt, kiểm cả object store, staging artifacts, logs, caches, backups và bản sao thứ cấp theo policy, đồng thời giữ bằng chứng kiểm toán tối thiểu cần thiết. Lưu hash/ID thay cho nội dung nhạy cảm trong audit khi có thể.

## 9. Thiết kế dashboard và alert DataOps

Đội vận hành cần phân biệt lỗi **pipeline indexing** với lỗi **security/serving**. Một dashboard theo tài liệu/tenant hoặc theo nhóm nguồn nên có:

| Panel/SLI | Định nghĩa | Vì sao cần? |
| --- | --- | --- |
| **Active source ↔ serving version** | Version nguồn hiện hành và phiên bản cho phép truy hồi | Phát hiện v1 còn được phục vụ sau khi v2 thay |
| **Chunk manifest completeness** | Số chunk indexed/servable đúng với manifest hiện hành | Phát hiện thiếu, trùng, orphan chunk |
| **ACL sync lag** | `index_acl_updated_at - source_acl_effective_at` | Đo chậm đồng bộ metadata; trong D7 là 3 phút |
| **Unauthorized delivery count** | Số chunk/citation/cache answer bị trả cho actor thiếu quyền | Chỉ số an toàn trọng yếu, kỳ vọng bằng 0 |
| **Read-time authorization health** | Tỷ lệ request được xác thực/thất bại/unknown | Phát hiện auth bypass hoặc fail-open |
| **Index deletion lag** | `index_delete_complete_at - source_delete_effective_at` | Đo chậm dọn dữ liệu; trong D7 là 4 phút |
| **Stale replay rejected** | Số event cũ bị loại theo revision/tombstone | Chứng minh cơ chế chống hồi sinh |
| **Citation validity** | Tỷ lệ citation map đúng doc/version/section được phép | Ngăn trích dẫn sai nguồn hoặc nguồn đã xóa |
| **Embedding/index freshness** | Khoảng trễ từ source content update tới publish candidate | Phát hiện version hiện hành chưa thể phục vụ |
| **Cache invalidation lag** | Từ revoke/delete đến vô hiệu cache và xác nhận đường đọc | Tránh phục vụ nội dung cũ qua cache |

**ACL sync lag 3 phút không nên được hiển thị như thời gian vi phạm quyền 3 phút**, vì trong thiết kế đúng B bị chặn ngay tại 10:05. Ngược lại, một dashboard chỉ có “unauthorized count = 0” nhưng không có thử nghiệm đối kháng sẽ không đủ chứng minh an toàn: có thể không ai kiểm tra đường cache hoặc auth service mất telemetry.

### 9.1. Các alert nên có

- **Critical: unauthorized serving detected** — bất kỳ chunk, citation hay cached answer nào được gửi cho B sau revoke 10:05, hoặc A/B sau delete 10:15. Hành động: cô lập cổng phục vụ bị lỗi, tắt cache/tìm kiếm cho nguồn, điều tra incident, xác nhận bản ghi phản hồi và thông báo theo chính sách.
- **Critical: document deleted nhưng vẫn servable** — source state DELETED mà retrieval vẫn trả nội dung. Hành động: fail closed, xác minh gate/pointer/ACL; không chờ cleanup index.
- **High: version mixing/citation drift** — truy vấn sau publish v2 vẫn dùng D7 v1, hoặc một câu trả lời kết hợp hai version. Hành động: chặn publish, kiểm active manifest và cache.
- **Warning: ACL sync/deletion lag vượt ngưỡng vận hành** — quá cửa sổ xử lý dự kiến; dùng để kiểm tra backlog/index connector. Ngưỡng cụ thể cần được chủ sở hữu đặt, không mặc định 3 hay 4 phút là SLA tổng quát.
- **Warning: tombstone/revision gap** — event mới thiếu sequence, một event cũ được chấp nhận, hoặc purge thiếu chunk manifest. Hành động: kiểm ordered log, retry, idempotency và audit.

Trong mọi alert cần ghi **nguồn D7, actor/nhóm bị ảnh hưởng, version, thời điểm quyền hiệu lực, bản ghi đã phục vụ (nếu có), owner và runbook**. Các log có thông tin nhạy cảm cần phân quyền truy cập và đặt retention. Không gửi toàn bộ nội dung đoạn D7 vào hệ thống cảnh báo công khai.

### 9.2. Runbook sự cố quyền

~~~mermaid
flowchart TD
    A["Phát hiện leak / stale version / delete lag"] --> B{"Nguồn cho actor này đọc không?"}
    B -->|Không hoặc chưa xác minh| C["Fail closed ngay<br/>chặn chunk/citation/cache"]
    B -->|Có| D{"Đúng active document version?"}
    D -->|Không| C
    D -->|Có| E["Kiểm source revision + chunk manifest"]
    C --> F["Kiểm quyền hiện hành và cache invalidation"]
    F --> G["Quét vector index + staged artifacts"]
    E --> G
    G --> H["Kiểm tombstone, purge, replay protection"]
    H --> I["Chạy lại test A/B theo timeline"]
    I --> J["Chỉ mở phục vụ sau gate và xác minh"]
~~~

Với tài liệu bị xóa, “mở lại” chỉ có ý nghĩa nếu nguồn **cấp một incarnation mới và quyền hợp lệ**, không phải chỉ vì chỉ mục đã chạy xong. Việc hoàn thành purge không tự động khôi phục nguồn.

## 10. Kiểm thử theo hợp đồng và tình huống lỗi

| Tình huống test | Setup | Kết quả bắt buộc |
| --- | --- | --- |
| Index D7 v1 ban đầu | 2 chunk, A/B được đọc | A và B đều truy hồi nguồn D7 v1 |
| Revoke B ngay tại nguồn | ACL index còn stale | B **0 chunk + 0 citation + 0 cache answer** từ 10:05 |
| ACL metadata catch-up | Index hoàn tất lúc 10:08 | A vẫn được đọc; B không được |
| v2 thay toàn bộ v1 | Publish active v2 lúc 10:12 | A chỉ thấy v2; B bị chặn; không mix |
| Xóa nguồn | Source DELETED 10:15 | A/B đều 0, dù index chưa dọn |
| Xóa vật lý hoàn tất | Index purge done 10:19 | 0 index records của D7 theo phạm vi purge |
| Replay event cũ | Nhận lại update v1/v2 sau delete | D7 không phục hồi và không thể phục vụ |
| Cache hit sau revoke | Có câu trả lời D7 trước đó | Không trả answer/citation cũ cho B |
| ACL service không phản hồi | Không có kết quả quyền mới | Fail closed, log trạng thái UNKNOWN |
| Group membership thay đổi | B từng thuộc nhóm cho phép | Quyền tại nguồn được tính lại, không tin group snapshot cũ |
| Stage version chưa đủ chunk | Candidate chỉ có một phần | Không promote active; log manifest mismatch |
| Citation không đúng version | Chunk v2 có citation v1 | Chặn hoặc loại citation, fail test provenance |
| Stale embed job hoàn thành muộn | Job v1 finish sau v2/delete | Không publish ngược, không phá tombstone |
| Mất telemetry | Auth/index logs không đầy đủ | Không gọi PASS chỉ vì không thấy lỗi |

**Ba cổng kiểm tra độc lập** nên được báo cáo: (1) tính đúng metadata/index, (2) tính đúng authorization/serving, (3) tính đúng cleanup/retention. Một cổng xanh không thay thế hai cổng còn lại.

## 11. Bài tập thực hành và gợi ý tự đối chiếu

### Đề bài

Hệ thống chỉ nạp tài liệu **D7**. Tại 10:00 UTC, D7 v1 có **2 chunk**, A và B được phép đọc. Có sự kiện nguồn thu hồi B lúc 10:05, index cập nhật ACL lúc 10:08, thay toàn bộ bằng v2 lúc 10:12, xóa nguồn lúc 10:15 và xóa xong vector/index records lúc 10:19. Các thay đổi quyền tại nguồn **có hiệu lực ngay khi sự kiện xảy ra**. Số chunk của v2 **không được cung cấp**.

Truy vấn kiểm thử: **“Quy định đổi lịch của D7 là gì?”**. Không có nguồn khác trong tập thử. Đừng tự viết nội dung câu trả lời của D7; chỉ đánh giá **được phép truy hồi/hiển thị nguồn nào**.

Hãy hoàn thành các yêu cầu sau:

1. Đề xuất **schema metadata** cho một chunk v1, chọn khóa tài liệu/chunk, source reference, version, policy reference, citation, content hash và thông tin build/index. Nêu ba điều kiện cần kiểm tra trước khi embed.
2. Lập **nhật ký truy vấn theo A/B và từng mốc** 10:00, 10:05, 10:08, 10:12, 10:15, 10:19, gồm ID nguồn, version hiện hành, quyết định quyền ở thời điểm đọc, số chunk hợp lệ và trạng thái citation/cache.
3. Tính riêng **độ trễ đồng bộ ACL** và **độ trễ xóa index**. Tại sao cả hai con số không được sử dụng để trì hoãn chặn truy cập?
4. Thiết kế cơ chế thay thế nguyên vẹn D7 v1 bằng v2 và xử lý việc **một event update v1 bị phát lại sau 10:19**. Nêu bằng chứng phải lưu.
5. Viết logic SQL hoặc pseudocode cho phép truy hồi chunk **chỉ khi source active, actor được quyền và chunk thuộc active version**, đồng thời chỉ ra vì sao một phép pre-filter theo `allow_principals` trong vector store chưa đủ.
6. Đề xuất các test cho **cache cũ**, **trích dẫn cũ**, **ACL service timeout**, **chunk chưa có citation**, **metadata thiếu source ID** và **embedding job chạy muộn sau delete**.

### Gợi ý tự đối chiếu

**1. Chunk metadata.** Tập tối thiểu: `source_doc_id=D7`, `document_version=v1`, `chunk_id` riêng cho 2 đoạn, `chunk_ordinal`, `source_uri/citation_ref`, `content_hash`, `acl_policy_ref` và `acl_revision`, `tenant_id`, `source_revision`, `index_generation`, `embedding_model_version`, `ingest_run_id`. Trước khi embed: xác minh quyền xử lý, không thiếu ID/version/source/citation/policy, chunkset unique/đúng manifest.

**2. Nhật ký truy vấn.** Đối chiếu bảng **Mục 6.3**: ở 10:00 A/B đều 2 đoạn v1; 10:05 và 10:08 chỉ A được 2 đoạn v1, B 0; 10:12 A chỉ dùng `N_v2` chunk của v2, B 0; 10:15 và 10:19 A/B đều 0. `N_v2` phải lấy từ manifest v2; không đoán là 2. Bất kỳ nguồn/trích dẫn/answer cache nào lộ cho B sau 10:05 đều là lỗi.

**3. Độ trễ.** Đồng bộ ACL: **3 phút** từ 10:05 đến 10:08. Xóa chỉ mục: **4 phút** từ 10:15 đến 10:19. Quyền ở nguồn có hiệu lực từ 10:05, trạng thái xóa từ 10:15; các khoảng trễ chỉ mô tả **đồng bộ/cleanup** chứ không cho phép serve trong thời gian chờ.

**4. Version và replay.** Stage toàn bộ v2, kiểm số chunk/citation và source state rồi atomically promote active pointer, bỏ v1 khỏi vùng phục vụ. Khi xóa, ghi tombstone và revision, deny trước purge. Event cũ phải bị reject theo source revision/generation; nếu nguồn cho phép recreate, cần incarnation và quyền mới. Lưu source event ID/revision, manifest từng version, publish pointer, ACL decision logs, purge evidence và replay test.

**5. Retrieval.** Kiểm actor/tenant, current source state, active version và current ACL **trước khi context/answer được sinh**, revalidate trước khi xuất; chỉ trả citation cùng phiên bản đã cho phép. ACL filter trong vector store có thể stale từ 10:05 tới 10:08 và không chặn cache nếu cache bypass retrieval.

**6. Negative tests.** Với B sau 10:05, mọi đường cache/answer/citation phải 0; nếu auth service timeout, fail closed; thiếu source ID/citation thì chặn staging; job v1 đến muộn sau xóa không được publish; sau 10:19 index records D7 = 0 và phát lại event cũ vẫn = 0.

## 12. Checklist đưa pipeline RAG vào vận hành

1. **Identity:** mọi chunk có `source_doc_id`, version, chunkset, chunk ID và content hash bền vững, không đụng khóa?
2. **Provenance:** mọi citation liên kết tới chính xác nguồn/phiên bản/vị trí, có manifest và lineage để tái lập?
3. **Metadata before embedding:** dữ liệu đã được kiểm nguồn, quyền xử lý, phân loại, cấu trúc và chính sách trước khi gửi tới embedding model?
4. **Version safety:** active version được publish nhất quán, không mix v1/v2 và không cho staged chunks lọt vào kết quả?
5. **Current authorization:** quyền đọc hiện tại được xác minh từ hệ thống thẩm quyền, không tin chỉ ACL snapshot trong index?
6. **Cache security:** query/preview/context/answer/citation cache được invalidate hoặc revalidate đúng lúc revoke/delete?
7. **Delete:** đã tách chặn truy cập tức thời với dọn index/backup theo quy định và giữ bằng chứng completion?
8. **Replay protection:** có tombstone, revision, idempotency, atomic compare-and-swap, và test chống event cũ hồi sinh?
9. **Observability:** có access decision, source/index revisions, chunk counts, ACL sync lag, deletion lag, index-generation và alert?
10. **Fail closed:** source auth/metadata thiếu hoặc không khả dụng không được biến thành ALLOW?
11. **Consumer tests:** đã chạy tình huống D7 cho cả A/B ở toàn bộ các mốc, kể cả kiểm tra không có text/citation/cache bị lộ?
12. **DataOps governance:** có owner, chính sách retention, quyền trên logs và staging, dữ liệu nhạy cảm, version code/model, quality gates và runbook?

**Kết luận:** Trong RAG, embedding chỉ là một phần của sản phẩm dữ liệu. Để phục vụ an toàn, mỗi chunk phải mang được **mã tài liệu, phiên bản, nguồn, vị trí trích dẫn và liên kết chính sách quyền** từ trước bước embedding; index, catalog và serving phải giữ được quan hệ đó qua cập nhật, thay phiên bản và xóa. Tình huống D7 cho thấy điểm quyết định: **chặn quyền tại thời điểm đọc** là nghĩa vụ tức thời, còn **3 phút đồng bộ ACL** và **4 phút dọn index** là độ trễ vận hành cần đo riêng. Khi có tombstone, current-state authorization, manifest và audit theo từng mốc, đội Data Engineering mới có thể vận hành RAG có truy vết, có kiểm chứng và không vô tình làm sống lại hoặc tiết lộ dữ liệu đã bị thu hồi.

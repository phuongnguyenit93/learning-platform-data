# Xung đột phiên bản, cập nhật đồng thời và quá trình lập chỉ mục lại

## 1. Vấn đề thực tế: tìm kiếm có thể trả về phiên bản cũ dù ghi đã thành công

Một hệ thương mại dùng **MongoDB** làm nguồn có thẩm quyền cho đơn hàng; một dịch vụ Java nhận sự kiện từ outbox/CDC rồi cập nhật **Elasticsearch** hoặc **OpenSearch** để hỗ trợ tìm theo từ khóa, lọc trạng thái và thống kê. Khách hàng vừa thanh toán đơn `O-108`, nhưng trang tìm kiếm vẫn hiển thị `PENDING`. Một consumer khác còn có thể ghi ngược `PENDING` sau khi `PAID` đã được đưa vào search index.

Đây không đơn thuần là lỗi “index chưa kịp làm mới”. Có ít nhất ba lớp vấn đề riêng:

1. **Near-real-time (NRT) visibility:** bản ghi đã được search engine chấp nhận nhưng chưa hiển thị trong truy vấn tìm kiếm cho tới khi refresh thích hợp.
2. **Concurrent/stale writes:** hai workers cùng sửa một document hoặc sự kiện cũ đến sau sự kiện mới, khiến state trong index bị ghi đè không đúng phiên bản nguồn.
3. **Reindex:** khi đổi mapping/analyzer hoặc cấu trúc document, hệ phải xây index mới từ dữ liệu cũ và chuyển traffic mà không làm rơi những thay đổi đang diễn ra.

Trong chương **Kho tìm kiếm** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, bài học này kết nối với phạm vi module: ứng dụng Java làm việc với NoSQL theo mô hình document, key-value, wide-column và graph; chọn driver và thiết kế đọc/ghi trên MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Search store ở đây là **read model dẫn xuất cho truy vấn tìm kiếm**, không mặc nhiên thay thế nguồn dữ liệu nghiệp vụ.

Sau bài học, bạn có thể:

- Phân biệt **source-of-truth revision**, `_seq_no`/`_primary_term`, `_version` nội bộ và thời điểm document được search nhìn thấy.
- Giải thích **optimistic concurrency control (OCC)** và vì sao hai writer cùng đọc một bản có thể xung đột.
- Dùng `if_seq_no`/`if_primary_term`, `version_type=external` và một số thao tác `_update` đúng mục đích.
- Phân biệt kết quả `409 version_conflict_engine_exception`, HTTP timeout và eventual search lag.
- Thiết kế event consumer có replay, retry, dedup và chống sự kiện đến sai thứ tự, kể cả cập nhật/xóa.
- Xây **index v2**, backfill dữ liệu, bắt kịp thay đổi, xác minh kết quả và chuyển **aliases** với kế hoạch rollback.
- Viết Java với Elasticsearch Java API Client 8.x ở những API tương ứng; nêu điểm cần điều chỉnh nếu triển khai OpenSearch.
- Kiểm thử tranh chấp, refresh, reindex, cutover, sự cố giữa chừng và các chỉ số giám sát quan trọng.

> **Nguyên tắc thiết kế:** Nếu search index là dữ liệu dẫn xuất, **nguồn nghiệp vụ sở hữu thứ tự phiên bản**; search engine chịu trách nhiệm duy trì và phục vụ index theo thứ tự đó. Không để thứ tự chạy thread hoặc thời điểm nhận HTTP request quyết định bản nào “mới hơn”.

## 2. Các lớp dữ liệu và đường đi của một thay đổi

### 2.1. Một kiến trúc điển hình

~~~mermaid
flowchart LR
    A["Java Order API"]
    M[("MongoDB\nnguồn có thẩm quyền")]
    O["Outbox / CDC\nsự kiện có revision"]
    Q["Broker\npartition theo aggregate"]
    I["Java Indexer\nidempotent và version-aware"]
    S[("Search indices\norders-v1 / orders-v2")]
    U["Search API\nread alias"]
    A -->|"Transaction ghi order + outbox"| M
    M --> O --> Q --> I -->|"Index / Update / Delete"| S
    U --> S
~~~

Ví dụ event:

~~~json
{
  "eventId": "evt-9d6e",
  "aggregateType": "Order",
  "aggregateId": "O-108",
  "tenantId": "t-01",
  "revision": 42,
  "operation": "UPSERT",
  "occurredAt": "2026-11-29T09:15:00Z",
  "payload": {
    "status": "PAID",
    "customerId": "C-19",
    "totalMinor": 255000
  }
}
~~~

`revision=42` cần được nguồn có thẩm quyền phát hành theo quy tắc **đơn điệu trên mỗi aggregate**, không phải một số ngẫu nhiên do consumer tự tăng. Nếu revision của MongoDB là trường tăng trong cùng transaction với thay đổi order/outbox, nó tạo mốc đủ rõ để xác định event cũ/mới **của cùng order**.

Một event khác có `revision=41` đến sau event 42 không được phép ghi trạng thái cũ lên search document. Timestamp `occurredAt` chỉ phục vụ quan sát/audit; không nên dùng đồng hồ máy của nhiều producers làm bộ phân xử phiên bản chính khi không có bảo đảm thứ tự.

### 2.2. Các lớp consistency cần định nghĩa độc lập

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Nguồn nghiệp vụ | Trạng thái được commit cuối cùng là gì? | MongoDB: order O-108 revision 42, status PAID |
| Event transport | Consumer đã nhận/xử lý tới mốc nào? | Checkpoint theo partition và event revision |
| Search index state | Document hiện đang có revision nào? | Index document `sourceRevision=42` |
| Search visibility | Query `_search` đã nhìn thấy mutation mới chưa? | Chưa refresh: search có thể thấy revision 41 |
| Read contract | Người dùng có cần read-your-writes không? | GET order trực tiếp từ source hoặc chờ projection |

**Không đồng nhất “index request trả 200/201” với “mọi search request ngay lập tức thấy bản mới”.** Ngoài refresh, nếu API đọc qua nhiều shard/replica hoặc deployment đa vùng, cần kiểm tra consistency/replication và routing cụ thể.

### 2.3. Một document ID phải ổn định

~~~text
document_id = encode(tenantId, orderId)

Ví dụ (dễ đọc): t-01|O-108
Index document:
  tenantId = t-01
  orderId = O-108
  sourceRevision = 42
~~~

Hàm encode phải tránh collision giữa các thành phần (dùng length-prefix/escaping phù hợp), giữ ổn định qua mọi retry và reindex. Không dùng UUID ngẫu nhiên mới trong mỗi attempt, vì cùng một order có thể tạo nhiều documents. Với multi-tenant, luôn giữ tenant trong ID và trong filter/authorization của ứng dụng; chỉ “có tenantId trong document” không tự tạo phân quyền.

## 3. Elasticsearch/OpenSearch gần thời gian thực, không phải đọc đồng bộ tức thời

### 3.1. Ghi thành công và `_search` nhìn thấy là hai mốc khác nhau

Một write đi vào engine có thể được xác nhận trước khi thao tác refresh mở segment tìm kiếm mới cho query. API `GET /index/_doc/id` có đường realtime GET riêng trong Elasticsearch; kết quả search thông qua inverted index có thể chưa nhìn thấy mutation vừa nhận.

~~~mermaid
sequenceDiagram
    participant J as Java Indexer
    participant W as Search write API
    participant F as Refresh / reader
    participant A as Search API
    J->>W: Index O-108 revision=42
    W-->>J: Ack mutation
    A->>F: Search status=PAID ngay
    F-->>A: Có thể chưa thấy O-108
    Note over W,F: Refresh diễn ra sau
    A->>F: Search lại
    F-->>A: Quan sát revision=42
~~~

Điều này giải thích vì sao vừa cập nhật document thì `_search` không lập tức thấy thay đổi. Nhưng **không** dùng NRT làm lời giải thích duy nhất nếu log cho thấy document hiện tại đã bị ghi đè bằng một event revision cũ.

### 3.2. `refresh`, `refresh=wait_for` và vì sao không refresh mỗi document

Các thao tác Elasticsearch thường hỗ trợ lựa chọn refresh, ví dụ:

~~~http
PUT /orders-v1/_doc/t-01%7CO-108?refresh=wait_for
Content-Type: application/json

{"tenantId":"t-01","orderId":"O-108","sourceRevision":42,"status":"PAID"}
~~~

- **Không truyền refresh:** thường dùng chính sách refresh của index, tốt cho throughput.
- **`refresh=wait_for`:** chờ một refresh khiến thao tác được nhìn thấy theo semantics của API trước khi phản hồi hoàn tất. Nó có thể tăng latency và chịu giới hạn nếu refresh bị trì hoãn; không biến indexing thành transaction xuyên nhiều services.
- **`refresh=true`:** kích hoạt refresh liên quan ngay; nếu dùng cho từng event có thể tạo nhiều segment nhỏ, tăng merge/I/O và giảm throughput.

Refresh khác với **flush, translog, replica acknowledgment và durability**. Không dùng `refresh=true` để chứng minh toàn bộ workflow đã bền vững hoặc tất cả search replicas/regions trong hạ tầng khác đều tức thời giống nhau.

### 3.3. Khi nào cần read-your-writes?

| Endpoint | Nhu cầu | Đường đọc được cân nhắc |
|---|---|---|
| Danh sách tìm đơn bằng từ khóa | Cho phép trễ vài giây | Search index eventual |
| Chi tiết đơn vừa đổi trạng thái | Cần chính xác theo nguồn | MongoDB/source theo ID đã biết |
| Màn hình quản trị yêu cầu “đã index tới revision 42” | Cần freshness có chứng cứ | Projection checkpoint + read barrier/deadline |
| Phân tích xu hướng từ dữ liệu dẫn xuất | Chấp nhận lag có báo cáo | Search + đo ingest/refresh lag |

Nếu source là Cassandra hoặc MongoDB nhưng search store chỉ là projection, việc chờ refresh trên search engine **không khiến event chưa đến indexer tự xuất hiện**. Cần phân biệt *transport/consumer lag* với *refresh lag*.

## 4. Vì sao cập nhật đồng thời gây mất thay đổi?

### 4.1. Race với client-side read-modify-write

Giả sử document đang:

~~~json
{"orderId":"O-108","status":"PENDING","tags":["new"],"sourceRevision":40}
~~~

Hai workers cùng GET bản 40:

~~~text
Worker A: đọc revision 40, thêm tag "priority"
Worker B: đọc revision 40, đổi status "PAID"

A gửi toàn bộ document phiên bản riêng của A.
B gửi toàn bộ document phiên bản riêng của B.

Nếu ghi toàn phần không có điều kiện, writer đến sau
có thể ghi đè phần thay đổi của writer đến trước.
~~~

Một ví dụ kết quả xấu: status đã PAID lại thành PENDING vì A tái gửi snapshot cũ; hoặc tag priority bị mất vì B gửi document snapshot cũ. Kết quả phụ thuộc thứ tự network/request thay vì ý nghĩa nghiệp vụ.

### 4.2. Partial `_update` không tự tạo mọi bất biến nghiệp vụ

Elasticsearch `_update` có thể sửa field bằng partial document/script và engine thực hiện thao tác ở phía shard. Điều đó giúp tránh việc client lấy một snapshot rồi tự thay toàn bộ document, nhưng **không** tự giải quyết:

- Hai scripts có logic xung đột hoặc thứ tự nghiệp vụ trái ngược.
- Event cũ đến sau event mới.
- Sửa cùng field với giá trị do nguồn phát ra khác phiên bản.
- Đồng bộ nhiều documents/indices như một transaction nguyên tử.

Một counter cộng dồn có thể dùng script đúng chỗ, nhưng search projection nhận sự kiện replay còn có thể tăng hai lần nếu không có dedup. Vì vậy quyết định đầu tiên vẫn là: **document này là nguồn chính hay projection của nguồn khác?**

### 4.3. Một bảng phân loại xung đột

| Tình huống | Nguyên nhân | Chiến lược |
|---|---|---|
| Hai users chỉnh cùng document search-as-primary | Ghi cạnh tranh | OCC với `_seq_no` và `_primary_term` + resolve business conflict |
| Event revision 41 đến sau 42 | Delivery out of order | Per-aggregate source revision, skip/reject stale |
| Một event được phát lại | At-least-once delivery | Stable ID, idempotent index/revision check |
| Hai fields do hai nguồn khác nhau sở hữu | Không có owner rõ cho document | Chia aggregate/merge policy hoặc separate projections |
| Index v2 được reindex từ dữ liệu cũ | Snapshot/copy cũ so với writes mới | Backfill + CDC catch-up + checkpoint |
| Query chưa thấy write đã ack | NRT refresh/consumer lag | Đo lag, read barrier hoặc đọc source |
| Delete rồi event upsert cũ tới | Tombstone/version retention | Versioned deletes + durable source tombstone/replay |

Một quy tắc chung: **trước khi retry 409, phải biết ai là owner của trạng thái và retry có làm đổi nghĩa nghiệp vụ không.**

## 5. Những khái niệm phiên bản không được trộn

### 5.1. So sánh các loại version

| Mốc phiên bản | Ai phát hành? | Dùng để làm gì? | Giới hạn |
|---|---|---|---|
| `sourceRevision` | Nguồn nghiệp vụ | Thứ tự thay đổi của **một aggregate** qua event/reindex | Cần protocol đơn điệu, xử lý xóa và re-create |
| `_seq_no` | Shard primary của search engine | Thứ tự mutation trên shard trong một index | Không phải business revision bền qua reindex |
| `_primary_term` | Engine | Phân biệt thế hệ primary; dùng cùng seq_no cho OCC | Không trao đổi tùy tiện giữa indices |
| `_version` nội bộ | Engine | Metadata version của document theo API | Không thay thế nguồn version; semantics phụ thuộc API/version |
| Offset của broker | Broker/partition | Checkpoint nhận event theo partition | Không mặc định là revision của mọi aggregate |
| Timestamp wall-clock | Producer/DB/server | Audit và hiển thị | Clock skew, trùng timestamp, không tự đảm bảo ordering |
| Alias generation/schema version | Deployment | Biết index/mapping đời nào đang phục vụ | Không cho biết document đã bắt kịp source revision |

### 5.2. `_seq_no` và `_primary_term` thuộc index cụ thể

Elasticsearch dùng tổ hợp **sequence number** và **primary term** để thực hiện optimistic concurrency. Khi đọc document bằng API tương ứng, engine có thể trả hai metadata này; khi ghi có điều kiện, chỉ ghi nếu document chưa bị thay đổi kể từ lần đọc.

~~~text
GET orders-v1/_doc/id:
    _seq_no = 118
    _primary_term = 3
    _source.sourceRevision = 42

Index/Update/Delete với:
    if_seq_no = 118
    if_primary_term = 3
~~~

Nếu worker khác sửa document sau lần GET, điều kiện có thể thất bại với version conflict. Không lấy `_seq_no=118` của `orders-v1` đem sang `orders-v2`; hai indices có metadata độc lập dù chứa cùng document ID.

### 5.3. Source revision là thứ tự nghiệp vụ, không phải số thứ tự của search index

Nếu MongoDB order O-108 chuyển:

~~~text
rev 40: PENDING
rev 41: PAYMENT_AUTHORIZED
rev 42: PAID
~~~

thì consumer phải có cách ngăn rev 41 ghi ngược sau rev 42. `_seq_no` chỉ cho biết mutation nào đã diễn ra trước **trên chính index đó**; nếu consumer ghi rev 42 rồi ghi rev 41 không điều kiện, seq_no của rev 41 lại cao hơn, dù nội dung nghiệp vụ là cũ.

Đó là lý do cần **một mốc version từ nguồn có thẩm quyền**, hoặc một replay/checkpoint protocol giữ thứ tự thực sự theo aggregate.

## 6. OCC với `if_seq_no` và `if_primary_term`

### 6.1. Quy trình read–modify–conditional write

~~~mermaid
sequenceDiagram
    participant A as Java worker A
    participant B as Java worker B
    participant E as Search index
    A->>E: GET id
    B->>E: GET id
    E-->>A: seq_no=118, term=3
    E-->>B: seq_no=118, term=3
    A->>E: PUT if_seq_no=118, term=3
    E-->>A: 200 / mutation applied
    B->>E: PUT if_seq_no=118, term=3
    E-->>B: 409 version conflict
    B->>E: GET latest, re-evaluate business invariant
~~~

Điểm mạnh: chỉ một writer có thể thay đổi document dựa trên cùng snapshot metadata cũ. Điểm giới hạn: **409 không tự cho biết business conflict có thể tự động giải quyết**; worker B phải đọc state mới và quyết định có còn được áp dụng thay đổi của mình không.

### 6.2. REST minh họa

~~~http
GET /orders-v1/_doc/t-01%7CO-108
~~~

Giả sử trả:

~~~json
{
  "_index": "orders-v1",
  "_id": "t-01|O-108",
  "_seq_no": 118,
  "_primary_term": 3,
  "_source": {
    "tenantId": "t-01",
    "orderId": "O-108",
    "sourceRevision": 42,
    "status": "PAID"
  }
}
~~~

Ghi điều kiện (số cụ thể chỉ để minh họa):

~~~http
PUT /orders-v1/_doc/t-01%7CO-108?if_seq_no=118&if_primary_term=3
Content-Type: application/json

{"tenantId":"t-01","orderId":"O-108","sourceRevision":43,"status":"SHIPPED"}
~~~

Nếu GET trước đó đã lỗi thời, thao tác không được áp dụng và có thể nhận HTTP `409`. Phải phân biệt tình huống này với lỗi mapping, parse JSON, thiếu quyền hoặc mất kết nối.

### 6.3. Chọn OCC khi nào?

Phù hợp nếu **ứng dụng đang chỉnh một document có trạng thái tại search store** và muốn ngăn lost update. Nhưng nếu search store chỉ là read model, dùng OCC nội bộ chưa đủ: nó chỉ bảo vệ khỏi hai attempts dựa trên cùng seq_no, không chứng minh attempt nào có **sourceRevision** mới nhất.

Đối với projection, có thể dùng **cả source revision và OCC**: đọc `sourceRevision` hiện tại, so với event, rồi ghi điều kiện dựa trên `_seq_no/_primary_term`. Nếu 409, đọc lại và kiểm tra revision lần nữa, thay vì retry ghi mù.

## 7. Đối chiếu event version: ngăn dữ liệu “đi lùi”

### 7.1. Ba hành vi mong muốn

Giả sử index đang ở revision 42:

| Event đến | Hành vi |
|---|---|
| Revision 43 | Có thể áp dụng nếu payload hợp lệ và các invariant cho phép |
| Revision 42, cùng event/payload | Duplicate: no-op hoặc trả kết quả idempotent |
| Revision 41 | Stale: không ghi đè revision 42 |
| Revision 42, payload khác | **Data integrity conflict**: không tự chọn một bản tùy ý |
| Revision 50 nhưng thiếu 44..49 | Cần chính sách: full snapshot có thể áp dụng; patch delta có thể cần bổ sung chuỗi |

Không phải mọi event đều là **full replacement snapshot**. Nếu event chỉ mang delta như “thêm tag”, “tăng lượt mua”, “xóa quan hệ”, việc bỏ qua revision trung gian có thể làm thiếu hiệu ứng. Phải xác định event type và liệu có thể dựng lại projection trực tiếp từ **trạng thái mới nhất của nguồn** hay không.

### 7.2. Cân nhắc ghi toàn document hay partial update

**Full-state event/snapshot** chứa toàn bộ fields cần trong search document (hoặc đủ để hydrate từ source) và một revision. Nếu rev 50 đến sau rev 42, consumer có thể thay toàn document bằng state rev 50 sau khi xác minh quyền và encoding.

**Delta event** chỉ có một thay đổi:

~~~json
{"aggregateId":"O-108","revision":43,"operation":"ADD_TAG","tag":"priority"}
~~~

Nếu bỏ event 43 nhưng áp dụng rev 44 như một delta, projection có thể vĩnh viễn thiếu tag. Có thể giải bằng:

- Đảm bảo xử lý tuần tự theo aggregate, giữ/replay missing offsets.
- Gộp sự kiện thành snapshot tại nguồn và tái hydrate khi phát hiện gap.
- Dùng một phép tính fold deterministic với version/checkpoint được lưu bền.

Không dùng `max(revision)` mà không kiểm tra event payload semantics.

### 7.3. Vì sao không dùng “last write wins theo giờ đến”?

~~~text
t0  source rev 41 = PENDING
t1  source rev 42 = PAID
t2  worker B nhận rev 42 và index PAID
t3  retry của worker A gửi rev 41 và index PENDING
~~~

Nếu mỗi write không có guard, search doc sẽ đi lùi sang PENDING. Đó là lỗi ordering/retry, **không phải refresh lag**. Thêm một field `lastIndexedAt=now()` còn có thể khiến dữ liệu cũ trông mới hơn.

## 8. Version conflict không tự đồng nghĩa lỗi hạ tầng

### 8.1. Cách phân loại response

| Tình huống | Diễn giải | Hành động |
|---|---|---|
| `200/201` từ index/update | Mutation được search engine chấp nhận | Ghi nhận index outcome và kiểm tra visibility riêng |
| `409 version_conflict_engine_exception` | OCC/external version từ chối mutation không hợp điều kiện | Phân loại stale/duplicate/concurrent, không retry nguyên payload vô hạn |
| `404 document_missing_exception` với update | Không tìm thấy document để update | Xem cần upsert/khôi phục từ source hay lỗi contract |
| Mapping/parsing exception | Payload không phù hợp index mapping | Đưa vào DLQ/quarantine, sửa dữ liệu/schema |
| `429` / rejected execution | Cluster quá tải/tài nguyên giới hạn | Backoff/jitter, bulk sizing, điều tra hot shards |
| `503`/network timeout | Có thể chưa rõ mutation đã áp dụng chưa | Reconcile theo ID/revision, retry an toàn |
| `_search` chưa thấy document | NRT/ingest lag hoặc query sai | So `GET`, refresh checkpoint, filter, routing |

**Không trả HTTP 500 cho người dùng chỉ vì một event cũ bị từ chối với 409** nếu index đã có phiên bản mới đúng. Đó có thể là một no-op được mong đợi và cần metric riêng. Ngược lại, 409 do hai updates của người dùng cùng lúc có thể cần trả `409 Conflict` hoặc `412 Precondition Failed` để người dùng quyết định sửa lại.

### 8.2. Retry phải có ngân sách và nhánh dừng

Một worker projection có thể:

~~~text
if event.revision < indexed.sourceRevision:
    ACK as STALE_SKIPPED
else if equal:
    verify eventId/fingerprint, ACK duplicate hoặc quarantine mismatch
else:
    attempt conditional update
    on 409:
        GET latest
        re-check sourceRevision
        retry bounded only if event still newer
    on transient failure:
        backoff + reconciliation + retry within budget
~~~

Đây là một **thuật toán ứng dụng**, không phải REST endpoint sẵn có. Nếu đọc sourceRevision rồi ghi không có OCC, vẫn có race giữa GET và PUT; điều kiện phải được đưa xuống search store (OCC hoặc external version protocol được chọn).

## 9. External versioning: dùng phiên bản nguồn làm ngưỡng ghi

### 9.1. Ý tưởng `version_type=external`

Khi mỗi document có một **số nguyên phiên bản tăng nghiêm ngặt** do nguồn cấp, Elasticsearch cho phép một số API index/delete sử dụng **external versioning**. Một thao tác chỉ được chấp nhận khi version mới **lớn hơn** version đang được engine ghi nhận.

~~~http
PUT /orders-v1/_doc/t-01%7CO-108?version=42&version_type=external
Content-Type: application/json

{"tenantId":"t-01","orderId":"O-108","sourceRevision":42,"status":"PAID"}
~~~

Nếu phiên bản 42 đã được ghi nhận, retry bằng version 42 không được tự nâng nội dung; nó có thể nhận `409`. Nếu event version 41 đến sau 42, engine từ chối thay vì ghi ngược dữ liệu cũ.

Lợi ích: **so sánh phiên bản xảy ra atomically ở search engine** thay vì client `GET` rồi `PUT` không điều kiện. Rủi ro: hệ phải bảo đảm version là số nguyên hợp lệ, tăng theo **document identity** và không bị reset tùy tiện khi order được tạo lại.

### 9.2. Tại sao `external_gte` cần thận trọng?

Một số phiên bản Elasticsearch hỗ trợ `version_type=external_gte`: cho phép version mới **lớn hơn hoặc bằng** version hiện tại. Điều này có thể tiện cho replay cùng version, nhưng nếu hai messages có version bằng nhau mà payload khác nhau, sự kiện đến sau vẫn có thể ghi đè dữ liệu đúng.

~~~text
Event A: revision=42, status=PAID
Event B: revision=42, status=PENDING

external_gte có thể cho phép cả A và B cập nhật
vì revision bằng nhau.
~~~

Nếu dữ liệu nguồn bảo đảm **cùng key + revision luôn cùng snapshot byte/semantics**, chiến lược `external_gte` có thể cân nhắc theo hợp đồng cụ thể. Không chọn nó chỉ để làm biến mất 409; trước tiên phải kiểm tra idempotency/integrity. Với yêu cầu nghiêm ngặt, `external` cùng xử lý duplicate bằng đối chiếu an toàn thường dễ diễn giải hơn.

### 9.3. Không áp cùng cơ chế cho mọi REST operation

External versioning và conditional writes có **phạm vi API** cụ thể. Không giả định mọi thao tác `_update`, `_bulk`, `_delete_by_query`, `_reindex` đều chấp nhận cùng bộ tham số version và có cùng retry semantics. Kiểm tra hỗ trợ theo **Elasticsearch/OpenSearch product, major version và endpoint**.

Nếu triển khai OpenSearch, REST có nhiều điểm tương đồng nhưng Java client, compatibility matrix, request builders và tính năng phiên bản có thể khác. **Không import trực tiếp Elasticsearch Java API Client 8.x vào code OpenSearch** rồi mặc định mọi method tương thích; cần chọn SDK và API đúng sản phẩm.

### 9.4. Delete và tombstone: bẫy hồi sinh document

Một rủi ro lớn của version guard là sự kiện xóa:

~~~text
rev 42: UPSERT Order=PAID
rev 43: DELETE Order
rev 41: UPSERT Order=PENDING đến rất muộn
~~~

Nếu xóa document khỏi search index và metadata phiên bản của việc xóa chỉ được giữ trong khoảng thời gian **hữu hạn** theo chính sách engine, một event upsert cũ đến rất muộn có nguy cơ làm document **hồi sinh** sau khi dấu vết version của delete không còn đủ để bảo vệ. Reindex sang index mới lại tạo không gian metadata mới.

Để tránh:

- **Nguồn có thẩm quyền** giữ revision cuối cùng và trạng thái xóa/tombstone theo thời hạn đáp ứng replay window, hoặc giữ dài hạn khi cần.
- Consumer có thể dựng **full snapshot hiện tại**: nếu nguồn nói đã xóa, không index lại bản cũ.
- Giữ một projection tombstone `deleted=true` với `sourceRevision` mới nhất khi chính sách truy vấn cho phép; loại tombstone khỏi kết quả người dùng bằng filter.
- Rebuild/cutover phải tính cả **DELETE** và thứ tự upsert/delete; không chỉ copy những documents còn tồn tại.
- Retention của log/ledger và cơ chế repair phải đủ cho khoảng thời gian consumer có thể offline.

Một delete versioned của search store có ích, nhưng **không thay thế durable deletion state** nếu replay có thể diễn ra sau thời gian retention engine.

## 10. Java: optimistic concurrency với Elasticsearch Java API Client 8.x

### 10.1. Cấu hình client theo vòng đời ứng dụng

Ví dụ chọn **Elasticsearch Java API Client 8.x**, package `co.elastic.clients.elasticsearch.*`. Không xem đây là code áp dụng nguyên trạng cho OpenSearch; nếu dùng OpenSearch, chọn Java client/API đúng phiên bản tương ứng và đối chiếu cách xử lý version conflict.

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import org.apache.http.HttpHost;
import org.elasticsearch.client.RestClient;

public final class SearchClientFactory implements AutoCloseable {
    private final RestClient lowLevel;
    private final RestClientTransport transport;
    private final ElasticsearchClient client;

    public SearchClientFactory(String host, int port, String scheme) {
        // Demo cấu trúc: production phải cấu hình TLS, auth,
        // timeout, credentials provider và trust validation an toàn.
        this.lowLevel = RestClient.builder(
                new HttpHost(host, port, scheme)).build();
        this.transport = new RestClientTransport(
                lowLevel, new JacksonJsonpMapper());
        this.client = new ElasticsearchClient(transport);
    }

    public ElasticsearchClient client() {
        return client;
    }

    @Override
    public void close() throws java.io.IOException {
        transport.close();
        // Transport sở hữu RestClient trong cấu hình này;
        // tránh tạo/đóng một RestClient mới cho mỗi HTTP request.
    }
}
~~~

Trong triển khai production:

1. Khởi tạo client/transport/pool một lần khi ứng dụng chạy; đóng lúc shutdown.
2. Xác thực và TLS phải theo chính sách hạ tầng; không hardcode password hoặc tắt verification.
3. Thiết lập timeout, concurrency, retry/backoff có giới hạn theo SLA.
4. Hạn chế quyền trên indices/aliases theo role và tenant; không chấp nhận index name tùy ý từ người dùng.
5. Đối chiếu package/constructor với **phiên bản dependency thực tế** trước khi biên dịch; API có thể đổi ở các major versions.

### 10.2. Một DTO versioned cho search projection

~~~java
public record OrderSearchDoc(
        String tenantId,
        String orderId,
        long sourceRevision,
        String status,
        long totalMinor
) {}
~~~

Điểm quan trọng là `sourceRevision` nằm **bên trong document** để nghiệp vụ kiểm tra bằng các phép đọc. Nó độc lập với metadata `_seq_no`/`_primary_term` của index.

Số tiền dùng `long totalMinor` để tránh vấn đề floating point. Production cần thêm currency và ràng buộc giá trị; không tự đưa cùng một totalMinor từ hai đơn vị tiền khác nhau vào cùng bảng thống kê.

### 10.3. Repository apply full-state event bằng `GET` + OCC

Ví dụ dưới đây chủ động minh họa:

- Document đã có: so `sourceRevision` rồi cập nhật bằng `if_seq_no/if_primary_term`.
- Document chưa có: dùng `create` (không `index` upsert không điều kiện) để chỉ một contender có thể tạo.
- Khi 409: **đọc lại state** rồi phân loại chứ không retry nguyên lệnh một cách mù quáng.
- Khi network timeout hoặc lỗi khác: **không** tự coi như một version conflict bình thường.

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.ElasticsearchException;
import co.elastic.clients.elasticsearch.core.GetResponse;
import java.io.IOException;
import java.util.Objects;

public final class OrderIndexProjector {
    public enum ApplyOutcome {
        APPLIED,
        DUPLICATE,
        STALE_SKIPPED,
        INTEGRITY_CONFLICT,
        RETRY_LATER
    }

    private final ElasticsearchClient client;
    private final String index;

    public OrderIndexProjector(
            ElasticsearchClient client, String index
    ) {
        this.client = Objects.requireNonNull(client);
        this.index = Objects.requireNonNull(index);
    }

    public ApplyOutcome applySnapshot(
            String stableDocId, OrderSearchDoc incoming
    ) throws IOException {
        Objects.requireNonNull(stableDocId);
        Objects.requireNonNull(incoming);
        if (incoming.sourceRevision() <= 0) {
            throw new IllegalArgumentException("invalid revision");
        }

        for (int attempt = 0; attempt < 4; attempt++) {
            GetResponse<OrderSearchDoc> current = client.get(
                    g -> g.index(index).id(stableDocId),
                    OrderSearchDoc.class);

            if (!current.found()) {
                try {
                    client.create(c -> c.index(index)
                            .id(stableDocId)
                            .document(incoming));
                    return ApplyOutcome.APPLIED;
                } catch (ElasticsearchException e) {
                    if (e.status() == 409) {
                        continue; // Contender created: đọc lại.
                    }
                    throw e;
                }
            }

            OrderSearchDoc previous = current.source();
            if (previous == null) {
                return ApplyOutcome.RETRY_LATER;
            }
            if (incoming.sourceRevision()
                    < previous.sourceRevision()) {
                return ApplyOutcome.STALE_SKIPPED;
            }
            if (incoming.sourceRevision()
                    == previous.sourceRevision()) {
                // equals của record giả định payload được
                // canonicalize nhất quán giữa các consumers.
                return incoming.equals(previous)
                        ? ApplyOutcome.DUPLICATE
                        : ApplyOutcome.INTEGRITY_CONFLICT;
            }

            try {
                client.index(i -> i.index(index)
                        .id(stableDocId)
                        .ifSeqNo(current.seqNo())
                        .ifPrimaryTerm(current.primaryTerm())
                        .document(incoming));
                return ApplyOutcome.APPLIED;
            } catch (ElasticsearchException e) {
                if (e.status() == 409) {
                    continue; // Một writer khác vừa thay doc.
                }
                throw e;
            }
        }
        return ApplyOutcome.RETRY_LATER;
    }
}
~~~

**Các giả định cần đọc trước khi copy:**

- Mã dùng DTO **full-state snapshot** cho mỗi revision. Với delta events, phải giữ thứ tự/gap và fold theo protocol khác.
- `OrderSearchDoc` là Java `record`; `equals` kiểm tra từng field. Nếu payload thực có Map không canonical, decimal scale hoặc timezone khác nhưng nghĩa giống nhau, hãy định nghĩa fingerprint/canonicalization riêng.
- Code chỉ bắt `ElasticsearchException` với status 409 ở các lệnh cụ thể. Lỗi parse/mapping/authorization vẫn được ném ra cho tầng xử lý lỗi, không được đánh dấu stale.
- `IOException`/timeout từ network có thể để lại **unknown outcome**: caller phải đối soát bằng GET/current revision rồi retry theo policy. Không mặc định không có ghi nào xảy ra.
- Vòng retry tối đa bốn lần chỉ để minh họa *bounded retries*; production cần deadline/backoff/jitter, tránh spin nóng khi một document bị update liên tục.
- `index` là tên **physical index hoặc write alias đã được server chọn/allowlist**. Trong lúc reindex, đừng trỏ projector nhầm vào read alias nhiều indices gây lỗi hoặc ghi sai đời schema.
- Nếu document đã bị delete và metadata chống replay cũ không còn, nhánh `create` có thể hồi sinh dữ liệu; dùng **source tombstone/version policy** như mục 9.4.

Quan trọng: việc so revision ở client + OCC giúp ngăn lost update trong **một index**, nhưng không tự cung cấp tính nguyên tử xuyên `orders-v1` và `orders-v2`. Khi dual-index trong migration, phải có checkpoint/đối soát riêng cho mỗi target.

### 10.4. Khi dùng external version, quy trình Java khác

Khi nguồn phát hành revision kiểu `long` tăng nghiêm ngặt và thao tác là **index full document** hoặc **delete** có hỗ trợ versioning, có thể dùng external version để bỏ vòng GET–conditional PUT trong đường thông thường.

Ví dụ REST (đặt version=43 cho snapshot mới):

~~~http
PUT /orders-v1/_doc/t-01%7CO-108?version=43&version_type=external
Content-Type: application/json

{"tenantId":"t-01","orderId":"O-108","sourceRevision":43,"status":"SHIPPED"}
~~~

Nhưng một `409` lúc retry revision 43 có thể là duplicate chính request hoặc một bản 43 khác. Cần quyết định có chấp nhận bỏ qua 409 theo bằng chứng hay phải GET so fingerprint. Không tự nói “409 luôn thành công” chỉ vì engine đang giữ version bằng hoặc lớn hơn.

### 10.5. `_update`, scripts và `retry_on_conflict`

Elasticsearch hỗ trợ `_update` với partial doc hoặc Painless script cho những trường hợp phù hợp:

~~~http
POST /orders-v1/_update/t-01%7CO-108?retry_on_conflict=3
Content-Type: application/json

{"doc":{"displayLabel":"Đơn ưu tiên"}}
~~~

`retry_on_conflict` có thể yêu cầu engine retry khi update gặp OCC conflict nội bộ, **không** có nghĩa nó biết version nghiệp vụ hoặc transaction đa documents. Không dùng `retry_on_conflict=1000` để “giải quyết” việc hai nguồn liên tục ghi cùng field trái ngược nhau.

Nếu scripted update tăng counter, một event replay có thể làm counter tăng lặp. Giải pháp là event ID dedup, source snapshot/state rebuild hoặc một mô hình thống kê khác, không chỉ tăng số lần retry.

## 11. Event consumer: ordering, checkpoint và lỗi từng phần

### 11.1. Phân vùng message theo aggregate

Một broker như Kafka thường hỗ trợ ordering **trong một partition**. Nếu producer dùng `key=tenantId|orderId` nhất quán, mọi thay đổi của cùng order thường được đưa vào một partition của cùng topic, giúp giữ thứ tự delivery. Tuy nhiên:

- Nhiều producers có thể xuất event sai thứ tự nếu source commit/outbox ordering không được thiết kế đúng.
- Consumer retry hoặc asynchronous processing có thể làm mất thứ tự xử lý dù broker giao theo thứ tự.
- Rebalance/replay có thể phát lại một số events.
- Thay số partitions và chuyển topic có thể thay phân bố; cần đánh giá ordering guarantee của hệ thực tế.

Do đó không chỉ dựa vào Kafka offset; lưu `sourceRevision` và kiểm tra khi apply.

### 11.2. Indexing theo batch/Bulk không phải “mọi item hoặc không item”

`_bulk` giúp giảm overhead và tăng throughput, nhưng một batch có thể có những items thành công và những items thất bại. Caller phải **kiểm tra kết quả từng item**, phân loại:

~~~text
Bulk result:
  O-101 rev 11 -> success
  O-102 rev 24 -> 409 stale/duplicate cần phân loại
  O-103 rev 8  -> 429 retryable
  O-104 rev 3  -> 400 mapping rejection / quarantine
~~~

Không ack toàn bộ broker batch chỉ vì HTTP của `_bulk` là 200; body có thể báo `errors=true`. Không retry lại **mọi** item như cùng một đơn vị nếu việc phát lại không an toàn hoặc tạo hot loop cho mapping errors.

### 11.3. Thứ tự giữa các bulk requests cũng cần bảo vệ

Hai bulk requests chứa cùng document có thể hoàn tất khác thứ tự:

~~~text
Bulk A: order O-108 rev 41 -> mạng chậm
Bulk B: order O-108 rev 42 -> đến trước
Bulk A retry sau đó
~~~

Chỉ “đưa events vào bulk theo thứ tự” không đủ nếu nhiều workers hoặc requests chồng nhau. Có thể:

- Đảm bảo một key chỉ có một in-flight mutation trong indexer theo partition/shard scheduling.
- Dùng external version hoặc OCC guard theo source revision.
- Ưu tiên full-state snapshot có thể rebuild/replay bất kỳ revision mới hơn.
- Giới hạn batch size, concurrency và xử lý backpressure.

### 11.4. Commit offset khi nào?

Với at-least-once delivery:

~~~text
Consume event
  -> Validate schema/version/tenant
  -> Apply index mutation (hoặc skip stale đúng)
  -> Ghi nhận success/quarantine theo policy
  -> Commit checkpoint/offset
~~~

Nếu commit offset **trước khi** index write được xác nhận, crash có thể làm mất event. Nếu index đã ghi nhưng offset chưa commit, event sẽ được replay; do đó **idempotency** ở indexer phải là thiết kế mặc định.

Nếu một event vĩnh viễn lỗi mapping, không để mọi message sau bị tắc vô hạn mà không có cơ chế dead-letter/quarantine, cảnh báo và sửa/replay có kiểm soát. Việc bỏ qua lỗi vĩnh viễn phải được phê duyệt theo criticality của dữ liệu.

### 11.5. Không đặt record đầy đủ của nguồn ở search nếu không cần

Search index thường chỉ chứa các field phục vụ query, sort, highlight và hiển thị. Không nhất thiết sao toàn bộ MongoDB document bao gồm payment token, địa chỉ nhạy cảm hoặc secrets sang search. Mapping và serializer phải có allowlist các thuộc tính, tenant scope, retention và khả năng xóa dữ liệu theo chính sách.

Nếu một field bị loại khỏi projection ở schema v2, reindex cần bảo đảm field đó **thực sự không còn** trong documents mới và index cũ được dọn theo kế hoạch; chỉ đổi UI không đủ để xóa dữ liệu đã lưu.

## 12. Khi nào phải reindex?

### 12.1. Không phải mọi thay đổi mapping đều được áp dụng tại chỗ

Kho tìm kiếm dùng **mapping** để quyết định field types, analyzers, keyword/text/numeric/date, cấu trúc nested và cách lưu/truy vấn. Một số bổ sung field mới có thể được cập nhật vào mapping phù hợp, nhưng những thay đổi như:

- Đổi một field `text` sang `keyword`, hoặc `keyword` sang `date`.
- Thay analyzer/tokenization, normalizer hoặc quy tắc tạo multi-fields cho dữ liệu cũ.
- Đổi cấu trúc `object` sang `nested`.
- Thay đổi cách chuẩn hóa ID/tenant field hoặc schema denormalization.
- Loại dữ liệu nhạy cảm đã từng nằm trong `_source`.
- Tách/ghép document theo aggregate mới.

thường cần **xây một physical index mới** và đưa dữ liệu vào lại theo schema mới. Không giả định việc cập nhật mapping ở index đang phục vụ sẽ tự lập lại token/ngữ nghĩa cho toàn bộ documents cũ.

### 12.2. Phân biệt reindex, refresh, replica recovery và snapshot

| Thuật ngữ | Mục tiêu | Có giải quyết gì? |
|---|---|---|
| **Refresh** | Làm dữ liệu mới được search nhìn thấy | Không biến mapping v1 thành v2 |
| **Reindex** | Đọc documents từ nguồn rồi ghi sang target index | Xây index mới với mapping khác, nhưng cần xử lý writes đang diễn ra |
| **Replay từ source** | Tái tạo projection từ nguồn có thẩm quyền/outbox | Có thể phục hồi dữ liệu search thiếu/sai nếu source còn đủ |
| **Snapshot/restore** | Backup/khôi phục theo khả năng engine | Không tự xử lý mọi data migration hoặc conflict khi deploy |
| **Shard relocation/recovery** | Phục hồi/phân bố shards trong cluster | Không phải chương trình chuyển schema nghiệp vụ |
| **Alias switch** | Đổi con trỏ logic từ index cũ sang mới | Không tự copy dữ liệu hay chặn writes cũ đang chạy |

Khi mục tiêu là tạo lại search read model từ MongoDB/Cassandra, reindex **nội bộ** từ `orders-v1` sang `orders-v2` có thể sao chép cả những document đã stale/missing ở v1. Muốn làm sạch triệt để, nên dựa vào **source of truth** và phiên bản nguồn, hoặc có giai đoạn repair sau copy.

### 12.3. Cấu trúc tên physical index và aliases

Gợi ý:

~~~text
orders-search-v001        # physical index cũ
orders-search-v002        # physical index mới

orders-search-read        # alias đọc ổn định
orders-search-write       # alias ghi ổn định nếu dùng tuyến ghi trực tiếp
~~~

Java application chỉ biết **logical alias names** theo configuration, không tự nối `orders-search-v002` từ query parameter của người dùng. Với migration đang chạy, indexer/backfill jobs có thể cần biết **tên physical target cụ thể** được cho phép để đồng bộ cả v1/v2 có kiểm soát.

Nên ghi nhận:

- `schemaVersion` của index.
- Mapping/analyzer hash hoặc bản cấu hình được kiểm soát bằng IaC.
- Generation/version của projection builder.
- Source checkpoint/replay log offset đã hoàn tất.
- Owner của read/write aliases và thời điểm cutover.

Metadata này giúp biết hai indices có cùng nghĩa dữ liệu hay không; chỉ so số lượng documents là chưa đủ.

## 13. Tạo index mới trước khi copy dữ liệu

### 13.1. Ví dụ mapping v2

~~~http
PUT /orders-search-v002
Content-Type: application/json

{
  "settings": {
    "number_of_shards": 3
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenantId": { "type": "keyword" },
      "orderId": { "type": "keyword" },
      "sourceRevision": { "type": "long" },
      "status": { "type": "keyword" },
      "customerName": {
        "type": "text",
        "fields": { "raw": { "type": "keyword" } }
      },
      "totalMinor": { "type": "long" },
      "updatedAt": { "type": "date" },
      "deleted": { "type": "boolean" }
    }
  }
}
~~~

Trong ví dụ:

- `tenantId`, `orderId`, `status` là `keyword` để filter/aggregation chính xác theo term.
- `customerName` là `text` để full-text search, thêm subfield `raw` cho exact matching/sort khi phù hợp.
- `sourceRevision`/`totalMinor` là `long`, không để analyzer biến thành text.
- `deleted` giúp một chính sách tombstone projection có thể lọc dữ liệu đã xóa.
- `dynamic: strict` từ chối field ngoài schema, giúp phát hiện serializer sai; trong rollout cần bắt lỗi và DLQ rõ ràng.

Shard count, analyzers, refresh policy, replicas và các settings khác phải do capacity/production standards quyết định. Không lấy `number_of_shards=3` làm mặc định đúng cho mọi dataset. Mapping trong ví dụ phải phù hợp document producer: nếu worker không gửi `customerName`/`updatedAt`, các field đó không tự xuất hiện.

### 13.2. Schema contract phải đi trước traffic

Trước khi tạo index và backfill:

1. Chốt trường nào được đưa vào `_source`, kiểu dữ liệu và cách chuẩn hóa.
2. Kiểm tra analyzer với các truy vấn/ngôn ngữ thật (ví dụ tiếng Việt cần chiến lược tokenization/normalization phù hợp).
3. Xác định sourceRevision và cách xử lý DELETE/null/partial data.
4. Chọn document ID codec ổn định qua v1/v2.
5. Định nghĩa mappings cho backward/forward compatibility của writer trong rolling deployment.
6. Test query plans, sort order, aggregations, filter tenant và chi phí index.

**Không** tạo v2 chỉ bằng cách copy mapping v1 rồi hy vọng version conflict được giải quyết. Nếu lỗi nằm ở consumer (ví dụ sử dụng random ID khi retry), reindex sang v2 sẽ tái tạo cùng lỗi nếu code không sửa.

## 14. Reindex bằng API nội bộ: công dụng và giới hạn

### 14.1. Ví dụ `_reindex` từ v1 sang v2

Elasticsearch cung cấp API reindex theo mô hình source/destination:

~~~http
POST /_reindex?wait_for_completion=false
Content-Type: application/json

{
  "source": {
    "index": "orders-search-v001"
  },
  "dest": {
    "index": "orders-search-v002"
  },
  "conflicts": "proceed"
}
~~~

Lời gọi `wait_for_completion=false` có thể trả task ID để theo dõi tiến độ bất đồng bộ. Target index nên được tạo **trước** với mapping/settings phù hợp; reindex không tự biến schema nguồn thành thiết kế v2 đúng tất cả yêu cầu.

`conflicts: proceed` nghĩa là tiếp tục khi gặp version conflicts theo semantics cụ thể của thao tác reindex và ghi nhận chúng trong kết quả; **không** có nghĩa mọi conflicting document đã được hòa giải đúng nghiệp vụ. Nếu gặp conflicts nhiều, cần điều tra bản nào mới hơn và có cần replay từ nguồn hay không.

**Cảnh báo về source version khi reindex:** Theo hành vi thông thường, `_reindex` với destination dùng internal versioning có thể **ghi đè document trùng ID** tại target, kể cả document target đã được live consumer cập nhật mới hơn. Chọn `dest.version_type=external` trong reindex không tự dùng trường `_source.sourceRevision`: version được copy theo metadata `_version` từ source index trừ khi có transformation được thiết kế/kiểm chứng cụ thể. `_version` của v1 không nhất thiết là source revision. Vì vậy đừng cho job reindex mặc định và consumer realtime cùng ghi v2 nếu chúng chưa có **cùng quy tắc arbitration theo business revision**. Có thể cô lập backfill trước catch-up hoặc dùng projector đọc canonical source và version-aware writes.

### 14.2. Reindex không đồng nghĩa snapshot nhất quán của business source

`_reindex` trên search engine đọc documents từ một index để ghi sang index khác. Nó không:

- Đọc trực tiếp MongoDB canonical state nếu không có pipeline bổ sung.
- Tự bảo đảm mọi thay đổi xảy ra sau thời điểm bắt đầu copy đều được phản ánh trong v2.
- Tự giữ thứ tự nguồn khi v1 đã sai.
- Tự chuyển alias sau khi hoàn thành.
- Tự giải quyết document đã xóa sau khi copy bắt đầu.
- Tự re-run data transformations trong Java ứng dụng nếu không có bước tương ứng.

Nếu chỉ chạy `_reindex` rồi switch alias, một document vừa được cập nhật ở v1 sau khi copy của nó hoàn tất có thể vẫn mang phiên bản cũ ở v2.

### 14.3. Theo dõi task và xử lý lỗi

~~~http
GET /_tasks/<task-id>
~~~

Đây là endpoint minh họa; task ID thực do API trả về và có định dạng theo engine/version. Đừng tự đoán giá trị. Khi một task báo completed, cần kiểm tra:

- `failures`, `version_conflicts` và số documents đã đọc/created/updated/deleted theo kết quả.
- Có throttling, rejections, parse/mapping errors hay timeout không.
- Có gap giữa snapshot và các source events sau mốc khởi tạo không.
- Index v2 có truy vấn đúng dữ liệu theo schema mới chưa.
- Với khối lượng lớn, có cần throttling/slicing/parallelization phù hợp năng lực cluster không.

Không hủy job rồi xóa index cũ khi chưa biết job đã kết thúc/không còn producer nào đang ghi vào v2. Nếu reindex task thất bại, v2 có thể chỉ được **copy một phần**: phải xác định resume/recreate strategy, không tự coi toàn bộ đã hoàn tất.

### 14.4. Một nguồn canonical có thể tốt hơn reindex nội bộ

Nếu v1 chứa dữ liệu thiếu, stale hoặc có field mà v2 phải loại bỏ, chiến lược mạnh hơn có thể là:

~~~text
MongoDB source -> Snapshot/cursor có checkpoint
               -> Transformer v2 có versioned codec
               -> Index orders-search-v002

Trong khi đó:
Outbox/CDC kể từ snapshot watermark -> Catch-up v2
~~~

Nhưng nguồn canonical cũng thay đổi trong lúc đọc; cần một cách xác định **snapshot watermark**/change stream resume token hoặc một cơ chế quét + replay an toàn. Không đọc source từng trang không có checkpoint rồi mặc định đó là một snapshot nguyên tử toàn kho.

## 15. Reindex không downtime: backfill, catch-up, cutover

### 15.1. Vì sao “copy xong thì đổi alias” không đủ?

~~~mermaid
sequenceDiagram
    participant S as Source DB
    participant V1 as orders-v001
    participant B as Backfill job
    participant V2 as orders-v002
    participant A as Read alias
    S->>V1: Order O-108 rev 40
    B->>V1: Scan/copy O-108 rev 40
    B->>V2: Index O-108 rev 40
    S->>V1: Order O-108 rev 41
    Note over V2: V2 vẫn revision 40
    A->>V2: Alias switched to v2
    Note over A,V2: Search trả trạng thái cũ nếu thiếu catch-up
~~~

Trình tự cần có **nguồn thay đổi có thể replay** và checkpoint để bảo đảm v2 đã bắt kịp trước khi phục vụ. Điều kiện “số lượng documents bằng nhau” không đủ, vì có thể thiếu một document và trùng một document khác hoặc có cùng count nhưng sai revisions.

### 15.2. Quy trình đề xuất cho search projection source-authoritative

1. **Chuẩn bị:** tạo physical index `orders-search-v002` với mapping và transformer version mới. Ghi lại mốc `W0` trên log/outbox/CDC mà từ đó mọi thay đổi sau mốc có thể replay.

2. **Backfill:** quét snapshot hoặc danh sách canonical items từ nguồn để index vào v2, kèm `sourceRevision`. Với deletes, phải có quy tắc tombstone/loại item để không hồi sinh.

3. **Catch-up:** replay mọi thay đổi từ `W0` vào v2 theo semantics version-aware, kể cả write/delete diễn ra khi backfill chạy. Có thể triển khai dual-target indexing (v1 + v2) có kiểm soát trong giai đoạn này.

4. **Verify:** so doc counts theo tenant/bucket, version checkpoints, tỷ lệ missing/stale/deleted, query samples, mapping errors, shard health và latency/throughput. Kiểm tra v2 với canary traffic.

5. **Cutover:** đảm bảo đường ghi phục vụ projection **tiếp tục cập nhật v2** sau khi đổi read alias; chuyển alias chỉ sau khi checkpoint/catch-up đạt tiêu chí rõ ràng.

6. **Monitor:** giữ v1 trong cửa sổ rollback theo chính sách, đối chiếu v2 liên tục, rồi xóa v1 khi không còn phụ thuộc.

Sơ đồ:

~~~mermaid
flowchart TD
    PRE["Tạo index v2 + mapping"]
    W["Ghi mốc replay W0"]
    BACK["Backfill source snapshot -> v2"]
    REPLAY["Catch-up events >= W0\nversion-aware + DELETE"]
    CHECK{"Đã bắt kịp?\nSample/checkpoint đạt?"}
    REWORK["Repair gap / retry / DLQ"]
    SWITCH["Atomic read alias switch"]
    MON["Giám sát & rollback window"]
    CLEAN["Retire index v1 theo policy"]
    PRE --> W --> BACK --> REPLAY --> CHECK
    CHECK -->|"Không"| REWORK --> REPLAY
    CHECK -->|"Có"| SWITCH --> MON --> CLEAN
~~~

Nếu outbox dùng nhiều partitions, checkpoint không phải một số toàn cục đơn giản; cần lưu **watermark/vector theo từng partition** hoặc một ranh giới nguồn có thể chứng minh. Một event offset mới ở partition A không xác nhận mọi event cần thiết ở partition B đã được xử lý.

### 15.3. Bài toán snapshot và replay giao nhau

Trong lúc backfill, một item có thể được ghi từ hai nguồn:

~~~text
Backfill đọc rev 41 -> gửi v2, network chậm.
CDC nhận rev 42 -> gửi v2, hoàn tất trước.
Backfill rev 41 đến sau.
~~~

Nếu cả hai dùng `index` không có guard, backfill có thể **ghi lùi** rev 41 lên rev 42. Vì vậy cả backfill và live consumer phải dùng **cùng version arbitration rule**, chẳng hạn external version từ source (full snapshots, no-op đúng) hoặc OCC + sourceRevision guard.

**Không** vô hiệu hóa version guard trong backfill chỉ vì “đây là job chạy một lần”.

### 15.4. Nếu chỉ có index cũ, không còn source event log?

Không thể đưa ra một bảo đảm zero-loss tuyệt đối chỉ với một lần `_reindex` nếu v1 tiếp tục được cập nhật mà bạn **không có lịch sử thay đổi có thể replay**. Cần chọn một chính sách:

- Tạm dừng hoặc drain writes đủ lâu để tạo cutover consistent snapshot, chấp nhận gián đoạn ghi có giới hạn.
- Bổ sung log/CDC/outbox trước khi migration, rồi reindex + replay.
- Dual-write có kiểm soát và đối soát, nhưng lưu ý dual-write không nguyên tử có thể thất bại một bên.
- Chấp nhận eventual repair từ nguồn đáng tin cậy nếu SLA cho phép và nói rõ rủi ro.

Không tuyên bố “zero downtime” khi thực tế chỉ chuyển người đọc và có nguy cơ bỏ mất writes đồng thời.

## 16. Aliases: chuyển read/write targets đúng cách

### 16.1. Tạo read/write aliases ban đầu

Ví dụ index v1 đang phục vụ:

~~~http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    {
      "add": {
        "index": "orders-search-v001",
        "alias": "orders-search-read"
      }
    },
    {
      "add": {
        "index": "orders-search-v001",
        "alias": "orders-search-write",
        "is_write_index": true
      }
    }
  ]
}
~~~

`is_write_index=true` xác định index ghi khi alias có thể trỏ tới nhiều indices theo cấu hình. Trong phương án đơn giản, mỗi alias trỏ tới đúng **một physical index** tại một thời điểm. Đừng để search read alias trỏ đồng thời v1 và v2 nếu điều đó khiến một order trả **hai bản** hoặc logic aggregation đếm đôi.

### 16.2. Chuyển alias đọc trong một request

~~~http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    {
      "remove": {
        "index": "orders-search-v001",
        "alias": "orders-search-read"
      }
    },
    {
      "add": {
        "index": "orders-search-v002",
        "alias": "orders-search-read"
      }
    }
  ]
}
~~~

Một request `_aliases` với các actions được áp dụng atomically ở lớp cập nhật alias/cluster state theo semantics API, tránh một khoảng trống logic kiểu remove xong rồi chờ vài giây mới add qua request thứ hai.

**Nhưng:** atomic alias update **không** tự làm những writes đã bắt đầu trước cutover chạy lại trên v2, không đồng bộ source events còn trong broker và không sửa lỗi dữ liệu v2. Các requests đang in-flight có thể đã resolve tới index cũ; cutover protocol cần xử lý.

### 16.3. Chuyển write alias cần một kế hoạch riêng

Nếu indexer luôn ghi `orders-search-write`, có thể chuyển cả read và write aliases sau khi v2 bắt kịp. Vấn đề:

~~~text
Request A đã được route tới v1 trước alias switch
Alias chuyển sang v2
Request B được route tới v2
Request A tới v1 sau một khoảng delay
~~~

Không tự kết luận tất cả events đã được applied vào v2 khi `_aliases` trả 200. Cần:

- Dừng nhận writes mới trong cửa sổ chuyển ngắn và **drain in-flight requests**, nếu kiến trúc cho phép.
- Hoặc duy trì dual-target projection từ outbox/CDC với checkpoint + per-target applied revision, và tiếp tục catch-up sau switch.
- Hoặc giữ indexer ghi theo physical target v2 trước khi read switch rồi xác minh mọi events phù hợp đã tới v2.

Trong hệ dùng outbox, khuyến nghị tách **read cutover** khỏi **write-target transition** và kiểm tra mốc replay thay vì chỉ đổi hai aliases cùng một lúc.

### 16.4. Rollback alias không đồng nghĩa rollback dữ liệu

Nếu đã chuyển read sang v2, các sự kiện tiếp tục được index **chỉ vào v2**, rồi người vận hành đổi read alias về v1 để rollback UI, dữ liệu v1 có thể thiếu những cập nhật sau cutover.

Do đó rollback chỉ an toàn khi:

- v1 vẫn được dual-target cập nhật theo policy trong thời gian rollback, **hoặc**
- có replay log đủ để catch-up v1 trước khi chuyển lại, **hoặc**
- app chấp nhận đọc cũ trong cửa sổ rủi ro đã công bố.

Ngoài ra, schema v1 có thể không biểu diễn field mới từ v2. Nếu code reader đã triển khai chỉ hiểu v2, rollback index chưa chắc rollback được application. Cần plan tương thích **reader schema, writer schema, mapping và event codecs** cùng nhau.

## 17. Chứng minh v2 đã đủ dữ liệu: không chỉ đếm documents

### 17.1. Ba cấp kiểm chứng

| Mức | Kiểm tra | Vì sao cần |
|---|---|---|
| Hạ tầng | Index health, shard allocation, write rejections, task failures | Index mới có thể chưa sẵn sàng |
| Dữ liệu | Count theo tenant/status, sample IDs, sourceRevision/tombstone checkpoint, consistency diff | Count bằng nhau vẫn có thể sai phiên bản |
| Nghiệp vụ/query | Search text, filter, facet/aggregation, sort, pagination, ACL, latency | Mapping/analyzer mới có thể đổi ý nghĩa kết quả |

Một chỉ số gợi ý:

\[
\text{stale\_rate} =
\frac{\#\{\text{sample documents có searchRevision thấp hơn sourceRevision}\}}
{\#\{\text{sample documents được kiểm tra}\}}
\]

Đây là metric kiểm chứng theo **mẫu**, không phải bằng chứng toán học không còn stale trong toàn index. Muốn bằng chứng chặt hơn, cần tổ chức source checkpoints, cross-check theo partitions và đặc tả những event đã được xử lý.

### 17.2. So sánh sample theo phiên bản

~~~text
Sample order O-108:
    Source revision      : 42
    v1 sourceRevision    : 42
    v2 sourceRevision    : 40 -> NOT READY

Sample order O-109:
    Source says deleted at revision 19
    v2 still contains live document rev 18 -> NOT READY
~~~

Với deletion, phải định nghĩa trường hợp “không còn item trong source” được phân biệt như thế nào với “không tìm thấy do query/permissions”. Một tập sample chỉ chọn documents còn tồn tại sẽ bỏ lọt lỗi hồi sinh sau delete.

### 17.3. Canary query trước khi chuyển alias

Nên chạy cùng bộ truy vấn đọc trên physical indices v1 và v2:

~~~text
1. Search theo customerName với dấu tiếng Việt và không dấu.
2. Filter tenantId + status.
3. Sort theo totalMinor/updatedAt.
4. Pagination nhiều trang với sort ổn định và tie-breaker ID.
5. Query khi document vừa cập nhật/xóa.
6. Query có aggregation cần so totals theo tenant.
7. Query với node bị thiếu field/legacy value.
8. Query dưới tải đồng thời, đo p95/p99.
~~~

Vì mapping/analyzer có thể được **cố ý thay đổi** ở v2, kết quả search text không nhất thiết giống từng ID; cần định nghĩa bộ **expected relevance/acceptance criteria** thay vì yêu cầu mọi query trả chính xác cùng thứ tự.

## 18. Java điều phối alias switch và quan sát cutover

### 18.1. Wrapper switch alias có guard ở tầng ứng dụng

Một service triển khai riêng nên sở hữu quyền thay alias; không để API tìm kiếm thông thường có permission quản trị index. Với Elasticsearch Java API Client 8.x, có thể gọi thao tác `updateAliases` gồm hai actions:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import java.io.IOException;
import java.util.Objects;

public final class SearchIndexCutover {
    private final ElasticsearchClient client;

    public SearchIndexCutover(ElasticsearchClient client) {
        this.client = Objects.requireNonNull(client);
    }

    public void switchReadAlias(
            String oldIndex,
            String newIndex
    ) throws IOException {
        // Phải được gọi SAU khi hệ điều phối đã verify:
        // - newIndex tồn tại/healthy
        // - catch-up theo checkpoint đã đạt
        // - writer vẫn tiếp tục phục vụ newIndex sau cutover
        // - oldIndex là target hiện tại đã được xác nhận.
        client.indices().updateAliases(a -> a
                .actions(x -> x.remove(r -> r
                        .index(oldIndex)
                        .alias("orders-search-read")))
                .actions(x -> x.add(ad -> ad
                        .index(newIndex)
                        .alias("orders-search-read"))));
    }
}
~~~

Trong ví dụ, `oldIndex`/`newIndex` **không được nhận từ client ngoài**. Hệ triển khai phải đọc metadata hiện tại và khóa điều phối deployment/cutover để tránh hai release jobs cùng switch aliases đối nghịch; code trên chỉ là wrapper API, **chưa tự kiểm tra** healthy/checkpoints/rollback hoặc response acknowledgment.

Tùy major version của Elasticsearch Java API Client, generated request builders và các overload lambda có thể khác; đối chiếu dependency và chạy integration test trong môi trường triển khai. Với OpenSearch, dùng client/indices-aliases API đúng phiên bản sản phẩm.

### 18.2. Nếu API thành công nhưng deploy controller mất ACK?

~~~text
Deploy job gửi _aliases switch v1 -> v2.
Cluster áp dụng thay đổi.
Connection của deploy job timeout trước khi nhận ACK.
~~~

Không thực hiện “rollback ngược về v1” chỉ vì job thấy timeout. Trước tiên **đọc metadata alias hiện tại**, so với desired state, và quyết định no-op/retry/rollback dựa trên trạng thái thật. Đây cũng là một ví dụ của **unknown outcome** ở tầng vận hành.

### 18.3. Cutover chỉ được coi là hoàn tất khi read và write paths khớp

Một tiêu chí bàn giao:

~~~text
readAlias -> orders-search-v002
liveIndexerTargets -> v002 (hoặc dual v001+v002)
v002AppliedCheckpoints >= cutoverTargetCheckpoints
mapping/schema version -> expected
sample stale/missing/deleted checks -> PASS
error/throttle budgets -> healthy
rollback policy -> documented and still possible
~~~

Nếu `readAlias` đã trỏ v2 nhưng live indexer còn chỉ ghi v1, trạng thái v2 sẽ **dừng tiến lên** dù cutover HTTP thành công. Tương tự, nếu ghi sang cả hai nhưng v2 bị mapping rejection cho một loại event, v2 có thể thiếu dữ liệu trong khi v1 vẫn đủ.

## 19. Giám sát: nhìn latency, correctness và migration cùng lúc

### 19.1. Nhóm chỉ số cần có

| Nhóm | Câu hỏi vận hành |
|---|---|
| Source→broker lag | Outbox/CDC có gửi hết những mutation đã commit không? |
| Broker→index lag | Consumer đã apply tới offset/checkpoint nào theo partition? |
| Per-document revision lag | Search `sourceRevision` có thấp hơn nguồn không? |
| Search refresh visibility | Write acknowledged tới lúc query thấy cần bao lâu? |
| OCC 409 | Tỉ lệ do stale duplicate vs contention thật là bao nhiêu? |
| Mapping errors / DLQ | Có sự kiện bị từ chối vì schema/serialization không? |
| Bulk item errors | Một response Bulk có bao nhiêu item lỗi từng loại? |
| Write/search p50/p95/p99 | Cluster có bị nghẽn vì index workload hay queries? |
| Indexing rejection/429 | Có overload, thread pool saturation hoặc hot shards? |
| Refresh/segment merge/CPU/disk | Reindex tạo áp lực lên query latency không? |
| Reindex task progress | Đã copy bao nhiêu, failures/conflicts/độ trễ? |
| Alias/index generation | Mỗi service đang đọc/ghi vào index đời nào? |
| Cross-index consistency | v1 và v2 có chênh sourceRevision theo sampled IDs không? |
| Delete/tombstone integrity | Có document đã xóa nhưng tái xuất hiện do replay không? |
| Search relevance | Analyzer mới có làm giảm chất lượng tìm kiếm không? |

Các metric là **câu hỏi cần quan sát**; tên metric cụ thể phụ thuộc Elasticsearch/OpenSearch distribution, exporter, phiên bản API và hạ tầng. Không tạo metric label theo raw `orderId`, email hay document ID vì cardinality quá cao; dùng tenant bucket/operation/outcome/index generation trong phạm vi chính sách riêng tư.

### 19.2. Phân loại alert theo tính đúng

Ví dụ:

~~~text
Alert: indexer lag > SLA trong 10 phút
  -> kiểm tra broker/backpressure và source checkpoint.

Alert: sourceRevision regression tại một doc
  -> dừng worker gây hại, xem version arbitration.

Alert: version_conflict tăng nhanh
  -> phân biệt stale replay hợp lệ với contention liên tục.

Alert: reindex errors hoặc mapping rejects > 0
  -> giữ read alias ở v1, quarantine bad records.

Alert: cutover v2 nhưng writer target vẫn v1
  -> rollback/repair khẩn theo plan, không xóa v1.
~~~

Không đặt ngưỡng cảnh báo “409 phải bằng 0”. Trong một hệ at-least-once event delivery, 409 của stale event có thể là **hành vi bảo vệ đúng**; điều đáng báo là tỉ lệ integrity conflict, data regression hoặc retries vô hạn.

## 20. Kiểm thử cạnh tranh, reindex và sự cố

### 20.1. Ma trận test tối thiểu

| Kịch bản | Thiết lập | Kết quả cần kiểm chứng |
|---|---|---|
| Cùng snapshot cập nhật đồng thời | A và B GET cùng seq_no rồi PUT điều kiện | Một writer thắng; writer kia 409 và phải resolve |
| Seq_no cũ, term cũ | Primary term thay đổi sau failover | Mutation không được áp dụng bằng metadata cũ |
| Event 41 sau 42 | Apply full snapshot rev 42 rồi retry rev 41 | Search không bị lùi về rev 41 |
| Duplicate rev 42 cùng payload | Replay event đã apply | No-op/idempotent, không tạo document mới |
| Duplicate rev 42 payload khác | Hai producers tạo cùng revision nhưng state khác | Integrity conflict/quarantine, không chọn last arrival |
| Full snapshot rev 50 bỏ qua 49 | Hệ cho phép latest-state replacement | Index có rev 50 theo contract |
| Delta rev 50 thiếu 49 | Event chỉ chứa thay đổi từng bước | Phát hiện gap; không silently bỏ event |
| Bulk mixed outcomes | 200 Bulk với một số item `409/429/400` | Xử lý per-item và checkpoint đúng |
| Search ngay sau index | Index request ACK, chưa refresh | `_search` có thể stale; `refresh=wait_for` khi contract cần |
| Timeout sau commit | Mất ACK của Index API | Reconcile bằng ID/revision, không tạo ID mới |
| Delete rồi stale upsert | rev 43 DELETE, rev 41 UPSERT muộn | Không hồi sinh theo tombstone/replay policy |
| Backfill + CDC overlap | Backfill rev 40 đến sau CDC rev 42 | v2 giữ rev 42, không ghi lùi |
| Reindex task thất bại giữa chừng | Inject mapping reject/429 | v2 không được tuyên bố đủ; không switch alias |
| Cutover trong lúc write in-flight | Đổi alias khi request v1 đang chạy | Đảm bảo v2 catch-up và không mất update |
| Alias switch timeout | Server đã switch, deploy job mất ACK | Đọc alias state rồi idempotent reconcile |
| Rollback sau write mới | v2 có rev 45, v1 chỉ có rev 42 | Không rollback đọc v1 khi chưa catch-up |
| Schema analyzer mới | Dữ liệu tiếng Việt và dấu/cách viết | Query relevance đáp ứng acceptance tests |
| Multi-tenant search | Dữ liệu tenant A/B, query path có sort/filter | Không rò dữ liệu tenant khác |
| Rollover và data retention | V1/v2 cùng tồn tại theo policy | Không xóa dữ liệu/khóa replay sớm |

### 20.2. Unit test cho phép phân xử revision

Một hàm thuần giúp mọi consumer dùng cùng quy tắc trước khi gọi index API:

~~~java
public final class RevisionPolicy {
    public enum Decision {
        APPLY,
        STALE,
        DUPLICATE,
        INTEGRITY_CONFLICT
    }

    public static Decision decide(
            long indexedRevision,
            String indexedFingerprint,
            long incomingRevision,
            String incomingFingerprint
    ) {
        if (indexedRevision < 0 || incomingRevision <= 0) {
            throw new IllegalArgumentException("invalid revision");
        }
        if (incomingRevision > indexedRevision) {
            return Decision.APPLY;
        }
        if (incomingRevision < indexedRevision) {
            return Decision.STALE;
        }
        return java.util.Objects.equals(
                indexedFingerprint, incomingFingerprint)
                ? Decision.DUPLICATE
                : Decision.INTEGRITY_CONFLICT;
    }
}
~~~

JUnit 5:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

public class RevisionPolicyTest {
    @Test
    void newerCanApply() {
        assertEquals(
                RevisionPolicy.Decision.APPLY,
                RevisionPolicy.decide(41, "a", 42, "b"));
    }

    @Test
    void olderCannotOverwrite() {
        assertEquals(
                RevisionPolicy.Decision.STALE,
                RevisionPolicy.decide(42, "b", 41, "a"));
    }

    @Test
    void repeatedRevisionNeedsSameFingerprint() {
        assertEquals(
                RevisionPolicy.Decision.DUPLICATE,
                RevisionPolicy.decide(42, "b", 42, "b"));
        assertEquals(
                RevisionPolicy.Decision.INTEGRITY_CONFLICT,
                RevisionPolicy.decide(42, "b", 42, "changed"));
    }
}
~~~

Đây là **test policy**, không chứng minh OCC atomic trong Elasticsearch/OpenSearch. Một integration test phải tạo hai writers thật, dùng `if_seq_no/if_primary_term` hoặc external version và xác nhận server giữ bản mới hơn khi các requests chồng nhau.

### 20.3. Integration test tranh chấp phải dùng server thật

Quy trình cơ bản trên môi trường test cô lập:

1. Tạo physical index test, mapping sourceRevision và document ID cố định.
2. Index revision 41, đợi visibility phù hợp.
3. Cho hai workers GET cùng seq_no/primary_term.
4. Cho A ghi rev 42, B ghi rev 43 với metadata cũ; xác minh B nhận 409.
5. Cho B đọc lại rev 42, xác định rev 43 vẫn hợp lệ và ghi với metadata mới.
6. Cho A retry rev 41; xác minh policy từ chối stale.
7. Gửi duplicate rev 43 với fingerprint khác; hệ phải báo data integrity conflict.
8. Gây network failure sau accepted write; xác minh unknown outcome được đối soát.

Không mock `409` rồi khẳng định đã chứng minh atomicity. Mock hữu ích để test service mapping; concurrency semantics cần chạy trên product/version thật.

### 20.4. Test reindex với events đến trong khi quét

~~~text
v1 has Order O-108 rev 10
Reindex job reads rev 10 but delays target write
CDC sends rev 11 to v2 and finishes
Delayed backfill rev 10 arrives

Expected:
  v2 remains rev 11
  source checkpoint says rev 11 processed
  no alias switch if other missing events remain
~~~

Đây là bài test quan trọng hơn việc “backfill xong thì count v1 = count v2”, vì nó đánh trúng race gây mất dữ liệu trong cutover.

### 20.5. Hạn chế của môi trường mô phỏng

Một node Docker/local test có thể kiểm tra REST syntax, mappings, aliases và các conflict cơ bản, nhưng không mô phỏng đầy đủ primary failover, cross-zone latency, network partitions, shard relocations hay hiệu năng reindex hàng trăm triệu documents. Với các kịch bản đó, dùng staging cluster gần production, fault injection có kiểm soát và giới hạn tài nguyên/chi phí.

Không thử phá shard, wipe index hay chạy `_reindex` lớn trên production chỉ để thực hành bài học.

## 21. Tình huống xử lý sự cố: sau cutover, đơn hàng lùi trạng thái

### 21.1. Dấu hiệu

Sau khi chuyển `orders-search-read` từ v1 sang v2, người dùng báo:

~~~text
MongoDB source:
  O-108, revision=42, status=PAID

Search v1:
  O-108, sourceRevision=42, status=PAID

Search v2:
  O-108, sourceRevision=40, status=PENDING
~~~

Task `_reindex` đã báo completed, nhưng index v2 không được catch-up. Người vận hành muốn lập tức rollback aliases.

### 21.2. Phân tích

Các giả thuyết cần phân biệt:

- Backfill sao từ v1 tại thời điểm rev 40, bỏ qua rev 41–42.
- Live consumer vẫn chỉ ghi v1, không ghi v2.
- Live consumer ghi cả hai, nhưng v2 reject event vì mapping mới.
- Backfill rev 40 ghi **sau** event rev 42 và ghi đè do không có version guard.
- Alias read trỏ đúng v2 nhưng một service khác còn dùng physical index v1.
- Event DELETE/re-create dẫn đến doc ID hoặc sourceRevision reset không đúng.

Không chỉ nhìn tổng document count, vì v1 và v2 có thể có cùng số items mà mỗi item khác revision.

### 21.3. Runbook xử lý

1. **Đóng băng thay đổi deployment có rủi ro:** không xóa v1/v2 và không chạy reindex lại mù quáng.
2. **Xác minh aliases/targets** qua metadata thực; xem read và write paths nào đang dùng.
3. **Đọc source** theo business key và xác nhận revision/status; kiểm tra tenant authorization.
4. **Đọc v1/v2** theo document ID và đối chiếu sourceRevision/fingerprint.
5. **Kiểm tra checkpoint/DLQ** của từng source partition, mapping rejects và latency.
6. Nếu v2 đang thiếu event, **replay source changes** với version guard rồi xác minh v2 bắt kịp.
7. Nếu cần rollback read alias, chỉ chuyển về v1 khi đã xác minh v1 còn dữ liệu phù hợp, writer/reader schema tương thích và kế hoạch sau rollback rõ ràng.
8. Giữ sample/diff metrics trong một cửa sổ ổn định, xác định root cause rồi mới retire index cũ.

### 21.4. Điều không nên làm

Không “sửa” bằng:

~~~text
PUT /orders-search-v002/_doc/O-108
{"status":"PAID"}
~~~

vì đã bỏ mất tenant, version, ID codec, các fields cần projection, đồng thời không xử lý nguyên nhân stale cho hàng nghìn documents khác. Nếu phải sửa khẩn một document, vẫn cần tái dựng từ source với bản đầy đủ/revision và một phương thức update có guard, rồi tiếp tục repair hệ thống.

## 22. Bài tập thực hành và đáp án định hướng

### Bài tập 1 — `_seq_no` có thay source revision không?

Indexer nhận rev 42 rồi rev 41. Cả hai lần index đều thành công; lần rev 41 có `_seq_no` cao hơn. Có thể kết luận rev 41 là mới nhất không?

**Đáp án:** Không. Seq_no mô tả thứ tự mutation trên shard, không biết revision nghiệp vụ. Phải kiểm tra sourceRevision/external version để từ chối stale.

### Bài tập 2 — Hai workers cùng GET

Worker A và B GET cùng `seq_no=10`, `primary_term=2`; A PUT thành công với OCC; B nhận 409. B nên gửi lại ngay cùng payload mà bỏ điều kiện không?

**Đáp án:** Không. B phải đọc lại document, so trạng thái/version, xác định thay đổi còn hợp lệ và ghi với metadata OCC mới nếu cần. Bỏ điều kiện sẽ tạo lost update.

### Bài tập 3 — Version equal nhưng payload khác

Hai messages cùng `sourceRevision=50` nhưng status khác nhau. Có nên dùng `external_gte` để hết conflict không?

**Đáp án:** Không mặc định. Cùng revision phải đại diện cùng snapshot/fingerprint theo hợp đồng; payload khác là dấu hiệu integrity bug. `external_gte` có thể che lỗi và chấp nhận last arrival.

### Bài tập 4 — Duplicate sau timeout

Client gửi index rev 51, server commit nhưng ACK mất. Retry revision 51 với `version_type=external` nhận 409. Có được ghi nhận event chưa xử lý không?

**Đáp án:** Không thể kết luận từ 409. Phải GET theo document ID, so revision/fingerprint hoặc đối chiếu source. Nếu đúng rev 51 đã áp dụng thì đây là replay idempotent; nếu là rev cao hơn thì stale; nếu payload khác cần báo integrity.

### Bài tập 5 — Xóa rồi hồi sinh

Document bị xóa ở revision 52. Một consumer offline sáu tháng quay lại và replay upsert revision 50, trong khi search index đã được tạo lại. Làm sao phòng ngừa?

**Đáp án:** Giữ tombstone/source revision ở hệ có thẩm quyền hoặc checkpoint/rebuild từ current source state, xử lý DELETE trong replay. Không chỉ tin metadata tombstone version của search engine được giữ vô hạn.

### Bài tập 6 — Backfill rev 40 đến sau CDC rev 42

Job reindex đọc rev 40, còn CDC ghi rev 42 trước. Mọi writes không điều kiện. Hậu quả và cách sửa?

**Đáp án:** Backfill có thể ghi lùi v2 về 40. Mọi writer cùng target phải dùng arbitration theo source revision (external version hoặc OCC + sourceRevision) hoặc tách hoàn toàn backfill/catch-up về thời gian.

### Bài tập 7 — Reindex task completed có đủ?

Task báo completed, count v1/v2 bằng nhau. Có thể switch alias không?

**Đáp án:** Chưa đủ. Cần check failures/conflicts, source checkpoints/catch-up, sample revisions/deletes, queries/mapping/ACL, health/latency và live writer path.

### Bài tập 8 — Alias atomic nhưng write mất?

Alias chuyển atomically từ v1 sang v2, một write request đã resolve v1 trước cutover và hoàn tất sau đó. V2 có tự nhận write đó không?

**Đáp án:** Không. Cần drain in-flight hoặc dual-target/replay log và checkpoint phù hợp. Atomic alias change không phải transactional replication giữa indices.

### Bài tập 9 — `refresh=true` cho mọi event

Một consumer lập chỉ mục 10.000 events/s với `refresh=true` cho từng document để tránh stale search. Có rủi ro?

**Đáp án:** Có: refresh quá thường xuyên gây segment/merge overhead và giảm throughput. Nên dùng refresh policy mặc định, bulk hợp lý; `refresh=wait_for` cho một số thao tác cần visibility có kiểm soát, hoặc đọc source/read barrier.

### Bài tập 10 — Bulk HTTP 200 nhưng một item 429

Consumer kiểm tra HTTP status 200 rồi commit offset cho toàn bộ batch. Điều gì sai?

**Đáp án:** Bulk là partial success; cần đọc response từng item, retry 429 có backoff và không đánh mất event. Offset/checkpoint không được đánh dấu hoàn tất cho dữ liệu chưa apply/quarantine đúng policy.

### Bài tập 11 — `_reindex` copy `_version`

Nguồn MongoDB có `sourceRevision=100`, nhưng `orders-v1` đã bị index nhiều lần và search metadata `_version=7`. Nếu reindex dùng external version, con số nào được copy mặc định theo cơ chế version của source index?

**Đáp án:** Metadata version của source index theo semantics reindex, **không tự đọc** trường `_source.sourceRevision=100`. Nếu cần bảo vệ ordering theo business revision, thiết kế transformation/producer từ source theo giao thức đã kiểm chứng.

### Bài tập 12 — Rollback sau cutover

V2 đã nhận events rev 60–70, v1 dừng ở rev 59. Rollback read alias sang v1 có an toàn không?

**Đáp án:** Không nếu API còn cần data mới. Phải catch-up v1 trước rollback hoặc công bố degraded read có kiểm soát; kiểm tra schema reader tương thích. Chỉ đổi alias là không đủ.

## 23. Checklist trước khi bật cập nhật đồng thời và reindex production

1. **Nguồn dữ liệu:** Search index là authority hay projection? Có xác định source owner của mỗi field không?
2. **Document ID:** Ổn định theo tenant/aggregate, không sinh mới khi retry, codec không collision?
3. **Source revision:** Đơn điệu theo aggregate và được commit cùng thay đổi nguồn/outbox?
4. **Event semantics:** Full-state snapshot hay delta; có xử lý gap/ordering khác nhau?
5. **OCC:** Có dùng `if_seq_no/if_primary_term` đúng index khi sửa document theo snapshot cũ?
6. **External version:** Chỉ dùng khi revision đúng loại và tăng nghiêm ngặt; `external_gte` không che duplicate payload khác?
7. **Deletes:** Có tombstone/version retention đủ để chống stale replay sau nhiều ngày và qua reindex?
8. **Retry:** Đã phân biệt 409/stale, 429/transient, mapping reject, timeout unknown outcome?
9. **Bulk:** Có kiểm tra per-item results và checkpoint/offset tương ứng, không ack dữ liệu bị mất?
10. **Refresh:** Có hợp đồng NRT/read-your-writes, không refresh từng event bất chấp tải?
11. **Mapping v2:** Đã xác minh analyzer/types/field projection, tenant filter và quy tắc migration?
12. **Reindex source:** Index v1 có đủ đáng tin cậy để copy hay phải rebuild từ authority?
13. **Backfill:** Có snapshot watermark/CDC replay start, tránh mất event khi quét?
14. **Concurrency backfill/live:** Cùng version arbitration, không cho backfill overwrite bản mới?
15. **Catch-up:** Đã lưu checkpoint theo partition, xử lý DELETE, source revisions và DLQ?
16. **Alias:** Read/write alias targets rõ ràng, không tìm trên cả v1/v2 gây đếm trùng?
17. **In-flight writes:** Đã drain/dual-target/replay các requests chưa hoàn tất khi cutover?
18. **Verification:** Count, sample sourceRevision, delete cases, queries, relevance, p95/p99, index health?
19. **Rollback:** V1 còn cập nhật hoặc có log replay để bắt kịp; reader/writer schema tương thích?
20. **Security:** Search docs/metrics/logs không chứa secrets và dữ liệu ngoài tenant scope?
21. **Operations:** Có quan sát reindex failures, conflicts, 429, lag, disk/merge pressure và DLQ?
22. **Testing:** Có concurrency integration test, retry after commit, reindex overlap, alias timeout và stale delete?

## 24. Tài liệu kỹ thuật nên đối chiếu khi triển khai

API và tên class có thể thay đổi theo từng major version. Với **Elasticsearch**, tham khảo tài liệu chính thức tương ứng deployment:

- [Optimistic concurrency control](https://www.elastic.co/guide/en/elasticsearch/reference/current/optimistic-concurrency-control.html) — `_seq_no`, `_primary_term` và conditional writes.
- [Index API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-index_.html) — indexing, external versioning, refresh.
- [Update API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-update.html) — partial/scripted updates và conflict retries.
- [Reindex API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-reindex.html) — source/dest, conflicts, tasks, backfill limits.
- [Aliases API](https://www.elastic.co/guide/en/elasticsearch/reference/current/aliases.html) — read/write aliases và chuyển logical targets.
- [Bulk API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-bulk.html) — xử lý per-item failures.
- [Refresh API và NRT](https://www.elastic.co/guide/en/elasticsearch/reference/current/indices-refresh.html) — visibility và hiệu năng.

Với **OpenSearch**, dùng [tài liệu OpenSearch](https://docs.opensearch.org/) cho đúng phiên bản, cùng SDK Java tương ứng; không giả định API client của Elasticsearch và OpenSearch tương đương trên mọi phiên bản.

**Kết luận:** Xung đột phiên bản trong kho tìm kiếm có thể xuất phát từ **hai writers cùng sửa document**, **event cũ đến sau**, **retry không idempotent**, hoặc **reindex ghi đè projection mới**. `_seq_no`/`_primary_term` giúp bảo vệ optimistic concurrency **trong một index**, còn `sourceRevision` hoặc external-version protocol giúp phân xử thứ tự nghiệp vụ **qua consumer và nhiều thế hệ index**. Reindex an toàn không chỉ là copy documents rồi đổi alias: cần mapping v2 đúng, snapshot/catch-up với replay, kiểm soát writes đồng thời, xác minh versions/deletes, cutover và rollback có kế hoạch. Khi hiểu rõ ranh giới giữa nguồn dữ liệu, event log, index state và search visibility, ứng dụng Java có thể phục vụ tìm kiếm gần thời gian thực mà vẫn chống được dữ liệu lùi và mất cập nhật.

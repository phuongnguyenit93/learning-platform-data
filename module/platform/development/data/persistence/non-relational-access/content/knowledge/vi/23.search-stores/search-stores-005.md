# Độ trễ hiển thị thay đổi và ngữ nghĩa gần thời gian thực

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — khảo sát cách ứng dụng Java truy cập các mô hình NoSQL gồm document, key-value, wide-column và graph; thực hành lựa chọn driver, đọc/ghi với MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi.  
> **Chương:** Kho tìm kiếm. Bài này tập trung vào **near-real-time search (NRT)**: sau khi cập nhật dữ liệu, **bao lâu thì thay đổi xuất hiện trong kết quả tìm kiếm**, điều gì khác giữa *ghi được xác nhận*, *đọc theo ID* và *truy vấn tìm kiếm*, và Java service cần thiết kế ra sao để không hứa tính nhất quán mạnh hơn khả năng của Elasticsearch/OpenSearch.

Một người bán sửa tên sản phẩm từ “Bàn phím cơ A” thành “Bàn phím cơ A Pro”. API cập nhật MongoDB trả `200 OK`. Vài trăm mili giây sau, trang chi tiết lấy dữ liệu theo ID đã hiển thị “A Pro”, nhưng ô tìm kiếm vẫn trả kết quả “A”. Người bán cho rằng cập nhật thất bại, nhấn lưu lần nữa; một worker khác nhận cùng event và cập nhật chỉ mục lần thứ hai. Nếu Java coi search index là nguồn sự thật cho tồn kho hoặc giá bán, hệ thống còn có thể ra quyết định nghiệp vụ từ dữ liệu cũ.

Kho tìm kiếm như Elasticsearch hoặc OpenSearch thường cung cấp **khả năng tìm kiếm gần thời gian thực**, không mặc định bảo đảm một truy vấn search ngay sau khi index trả thành công sẽ thấy nội dung mới. Muốn xử lý đúng, phải hiểu **refresh, searcher, translog, nguồn sự thật, ingestion pipeline, retry và hợp đồng độ trễ**.

**Luận điểm trung tâm:** **“Đã nhận một lệnh ghi” không đồng nghĩa “mọi truy vấn tìm kiếm đã thấy lệnh ghi đó”.** Có hai lớp độ trễ cần đo: **từ nguồn dữ liệu đến search index** và **từ index nhận thay đổi đến lúc search có thể nhìn thấy**. NRT là ngữ nghĩa có giới hạn về khả năng hiển thị, **không** phải bảo đảm distributed transaction, ngay lập tức hay snapshot nhất quán giữa nhiều kho.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả luồng `source of truth → event/outbox/CDC → index request → refresh → search result` và chỉ ra các điểm phát sinh độ trễ.
2. Phân biệt **index acknowledgment**, **durability**, **refresh/search visibility**, **real-time GET**, **replica lag** và **UI/application cache**.
3. Giải thích vì sao Elasticsearch/OpenSearch thường được gọi là **near-real-time**, không phải “mỗi request đã index xong thì query ngay lập tức thấy”.
4. Sử dụng và đánh giá `refresh=false`, `refresh=wait_for`, `refresh=true`, `_refresh` và `index.refresh_interval` theo workload.
5. Hiểu trade-off giữa refresh frequency với indexing throughput, số segments, merge cost, search latency và tài nguyên.
6. Viết ví dụ Java với Elasticsearch Java API Client để index/search document có tham số đúng, định danh ổn định, timeout và phản hồi nghiệp vụ.
7. Thiết kế **read-your-writes UX** mà không ép mọi request dùng refresh cưỡng bức hoặc tưởng một search index là database giao dịch.
8. Tính độ trễ end-to-end và đo bằng metrics/p95/p99, phân biệt **index lag** với **refresh lag** và cache lag.
9. Xử lý event trùng, out-of-order, update/delete, version/tombstone khi đồng bộ search projection từ MongoDB/Cassandra/Neo4j/Redis.
10. Kiểm thử NRT trên môi trường staging bằng visibility polling có deadline, không phụ thuộc `Thread.sleep(1000)` hay `_refresh` để che vấn đề.

## 2. Kho tìm kiếm là một read model, không nhất thiết là nguồn sự thật

Một hệ thống Java đa kho có thể tổ chức:

```mermaid
flowchart LR
    U["Java API"] --> M["MongoDB\nProduct source of truth"]
    M --> O["Outbox / CDC"]
    O --> Q["Event transport"]
    Q --> W["Search indexer"]
    W --> S["Elasticsearch / OpenSearch"]
    U --> D["GET product by ID\nfrom source/cache"]
    U --> R["Search API\nfrom search store"]
    R --> S
    S --> R
```

Vai trò minh họa:

- **MongoDB** giữ document sản phẩm và giao dịch thay đổi giá/tên theo phạm vi đã thiết kế.
- **Outbox/CDC** cung cấp tín hiệu có thể phục hồi khi document thay đổi.
- **Worker indexer** biến sự kiện thành document dành cho tìm kiếm.
- **Search store** tối ưu truy vấn toàn văn, filter, ranking, aggregation, autocomplete tùy mapping và engine.
- **Redis** có thể cache chi tiết sản phẩm; **Cassandra** giữ bảng access-pattern hoặc event dữ liệu; **Neo4j** truy vấn các quan hệ sản phẩm–danh mục–khách hàng. Chúng có consistency boundary riêng.

Khi MongoDB đã commit nhưng worker chưa nhận event, search index **chưa được cập nhật**. Khi worker đã index thành công nhưng refresh chưa xảy ra, search **chưa chắc thấy cập nhật**. Khi search index đã refresh mà CDN hoặc browser còn cache, **người dùng vẫn có thể nhìn nội dung cũ**.

Không có một khái niệm duy nhất “đã đồng bộ” bao phủ mọi tầng. Hãy nêu rõ **tầng nào** và **thời điểm nào** đang được nói tới.

## 3. Timeline: các mốc từ ghi nguồn đến hiển thị cho người dùng

Ví dụ một thay đổi tên sản phẩm:

```text
t0  Java cập nhật MongoDB thành công
t1  Outbox/event được worker nhận
t2  Elasticsearch xác nhận index/update request
t3  Refresh mở searcher có thể nhìn thấy segment mới
t4  Search API truy vấn, trả document đã cập nhật
t5  UI/browser hiển thị kết quả mới
```

```mermaid
sequenceDiagram
    participant A as Java API
    participant M as MongoDB
    participant W as Indexer
    participant S as Search store
    participant V as Search request
    A->>M: Update product v8
    M-->>A: Commit OK (t0)
    M-->>W: Outbox / CDC event (t1)
    W->>S: Index product v8
    S-->>W: Index acknowledged (t2)
    Note over S: Refresh / mở searcher mới (t3)
    V->>S: Search products
    S-->>V: Product v8 nếu truy vấn đúng index (t4)
```

Định nghĩa ba độ trễ:

\[
L_{\text{pipeline}} = t_2 - t_0
\]

\[
L_{\text{refresh}} = t_3 - t_2
\]

\[
L_{\text{search-visible}} = t_3 - t_0
\]

Nếu còn cache/UI:

\[
L_{\text{user-visible}} = t_5 - t_0
\]

Các mốc **cần đo bằng dấu mốc sự kiện hoặc phép kiểm tra khả năng nhìn thấy**, không thể suy chính xác chỉ từ thời gian API trả response. `t3` không nhất thiết có một timestamp trực tiếp tương ứng với “document này vừa thành visible”; có thể đo bằng **polling có giới hạn** hoặc telemetry ở những điểm đo đã thiết kế.

### 3.1. Bảng trạng thái minh họa

| Mốc | Nguồn dữ liệu | Search index write | Search query | Có thể trả lời gì? |
| --- | --- | --- | --- | --- |
| Trước t0 | V7 | V7 | V7 | Chưa có thay đổi |
| Sau t0, trước t1 | V8 | V7 | V7 | Source đã commit, search chưa đồng bộ |
| Sau t2, trước t3 | V8 | V8 được nhận | Có thể vẫn V7 | Index ACK không đồng nghĩa visible |
| Sau t3 | V8 | V8 | V8 nếu truy vấn đúng scope và không có lỗi khác | Thay đổi có thể tìm thấy |
| Sau t3, browser cache chưa hết | V8 | V8 | V8 | UI vẫn có thể hiện V7 |

Bảng giả định event V8 được xử lý đúng thứ tự, index đúng alias, filter cho phép document xuất hiện và không có writer khác ghi ngược. Trong hệ thực, từng giả định này phải được kiểm tra.

## 4. Vì sao Elasticsearch/OpenSearch không phải “search ngay sau ghi”?

Một search engine dựa trên Lucene thường có **bộ đệm ghi, segments và searchers**. Ghi thay đổi vào index không nhất thiết làm searcher hiện tại thấy ngay toàn bộ documents mới.

Mô hình khái niệm:

```mermaid
flowchart TD
    W["Index/Update/Delete request"] --> B["Indexing buffers / internal state"]
    B --> A["Write acknowledgment"]
    B --> F["Refresh mở segment/searcher mới"]
    F --> Q["Search truy vấn snapshot/searcher hiện tại"]
    B --> T["Translog / durability mechanisms"]
    T --> R["Flush / recovery lifecycle"]
```

Các thuật ngữ cần phân biệt:

- **Indexing:** nhận và xử lý mutation trên document.
- **Refresh:** làm các thay đổi đã index trở nên nhìn thấy đối với **search** bằng việc cập nhật các cấu trúc mà searcher sử dụng. Refresh thường nhẹ hơn flush kiểu durable commit, nhưng **không miễn phí**.
- **Flush:** thao tác liên quan tới commit Lucene và vòng đời transaction log/recovery theo engine; không đồng nghĩa refresh.
- **Translog:** cơ chế ghi nhận phục vụ durability/recovery cùng các thành phần khác; một thay đổi có thể được bảo vệ theo chính sách translog **trước khi** search nhìn thấy.
- **Merge:** hợp nhất các segments theo thời gian để tối ưu cấu trúc index; refresh quá thường xuyên có thể tạo nhiều segments nhỏ, tăng merge/search overhead.
- **Search:** đọc từ các searchers/segments đang mở, nên cần refresh để thấy các thay đổi chưa visible.

**Đừng đồng nhất “refresh” với “fsync”, “flush”, “replication ACK” hay “backup”.** Refresh là câu chuyện **search visibility**, trong khi durability/failover cần cấu hình và fault model riêng. Thông số và cơ chế thực thi chi tiết tùy Elasticsearch/OpenSearch version.

## 5. Real-time GET theo ID khác truy vấn tìm kiếm

Một điều dễ gây ngạc nhiên:

```http
PUT /products-search/_doc/tenant-a%7CSKU-42
Content-Type: application/json

{
  "tenantId": "tenant-a",
  "sku": "SKU-42",
  "name": "Bàn phím A Pro",
  "sourceVersion": 8
}
```

Ngay sau khi PUT được xác nhận, hai đường đọc có thể cho kết quả khác nhau:

```http
GET /products-search/_doc/tenant-a%7CSKU-42?realtime=true
```

và:

```http
POST /products-search/_search
Content-Type: application/json

{
  "query": {
    "term": { "sku": "SKU-42" }
  }
}
```

Với Elasticsearch/OpenSearch có semantics GET realtime hỗ trợ, **GET theo document ID** mặc định có thể nhìn thấy thay đổi mới hơn bằng đường đọc phù hợp ngay cả khi refresh chưa làm nó visible với `_search`. `_search` là truy vấn dựa trên searcher/index search view và có thể còn thấy phiên bản trước. `_mget` cũng có hỗ trợ real-time tùy API/option.

**Ngoại lệ cần lưu ý:** Không coi GET realtime là bảo đảm đọc tuyến tính vô điều kiện trong mọi topology/failure; replica routing, data loss, write policy và các tùy chọn cụ thể có thể ảnh hưởng. Đồng thời, `GET /_doc/id` **không thay** được truy vấn toàn văn, filter, sort hay aggregation.

### 5.1. Vì sao “detail mới, search cũ” có thể là hành vi hợp lệ?

UI có thể lấy trang chi tiết bằng MongoDB theo ID hoặc search engine GET realtime, còn danh sách tìm kiếm dùng `_search`. Hai đường đọc có semantics khác nhau. Trên sản phẩm tìm kiếm, cần diễn đạt điều này rõ thay vì biến **NRT** thành một “bug khó tái hiện” chỉ vì hai màn hình không đồng bộ tức thì.

### 5.2. GET theo ID của nguồn và GET theo ID của search cũng khác nhau

`GET product` từ MongoDB có thể tuân các mức read concern của MongoDB. `GET _doc` từ search index đọc một **projection**, có thể chưa nhận event nguồn. Một GET realtime ở Elasticsearch không thể nhìn thấy **event chưa từng được index**.

## 6. Refresh interval: nhịp hiển thị thay đổi

Nhiều triển khai search store thực hiện **refresh theo lịch** hoặc theo chính sách điều kiện. Elasticsearch và OpenSearch có giá trị mặc định và hành vi refresh liên quan đến phiên bản/khối lượng truy vấn khác nhau; thường thấy cấu hình nhịp khoảng giây cho index tương tác, nhưng **không được giả định toàn hệ luôn đúng 1.000 ms**.

Ví dụ cấu hình với API settings tương thích:

```http
PUT /products-search/_settings
Content-Type: application/json

{
  "index": {
    "refresh_interval": "1s"
  }
}
```

Ý nghĩa khái niệm: index được lên lịch refresh theo nhịp khoảng 1 giây trong những điều kiện tương ứng. Đây **không** là bảo đảm SLA “mọi thay đổi luôn nhìn thấy sau đúng 1 giây”; còn có queue, scheduling, áp lực CPU/IO, shard state, refresh execution, client/query/cache và dữ liệu thay đổi liên tục.

### 6.1. Cấu hình refresh quá ngắn

Nếu đặt refresh rất thường xuyên:

- Có thể tăng số segment/searcher turnovers và công việc của engine.
- Gây áp lực CPU/IO, metadata/memory và background merge.
- Làm chậm bulk indexing và tăng độ trễ p95/p99 khi traffic lớn.
- Không cải thiện độ trễ **outbox/CDC** nếu bottleneck nằm trước search index.
- Có thể khiến cả throughput lẫn search response quality của hệ giảm.

### 6.2. Cấu hình refresh thưa

Nếu tăng interval:

- Giảm frequency refresh và overhead cho workload ghi nhiều.
- Có thể cải thiện bulk ingestion throughput trong điều kiện phù hợp.
- Độ trễ query thấy insert/update/delete tăng.
- Không thích hợp nếu API cam kết freshness thấp mà không có chiến lược khác.
- Với index chủ yếu làm backfill, có thể chấp nhận độ trễ cao rồi chủ động refresh khi hoàn tất giai đoạn import.

### 6.3. refresh_interval = -1

Một số phiên bản/config cho phép:

```http
PUT /products-search/_settings
Content-Type: application/json

{
  "index": {
    "refresh_interval": "-1"
  }
}
```

Cách này tắt **scheduled refresh** theo cấu hình được hỗ trợ, **không** đồng nghĩa documents sẽ không bao giờ được tìm thấy nếu có refresh thủ công/hành vi khác. **Cảnh báo đặc biệt:** request `refresh=wait_for` có thể chờ rất lâu khi không còn refresh theo lịch; phải quản lý timeout, lifecycle và kế hoạch explicit refresh. Không dùng cho index tương tác mà không nắm rõ tác động.

## 7. Ba chế độ refresh trong request ghi

Các API index/update/delete/bulk thường cho phép tham số `refresh`. Ngữ nghĩa phổ biến trong Elasticsearch/OpenSearch:

| Chế độ | Ý nghĩa | Trade-off |
| --- | --- | --- |
| `refresh=false` (thông thường mặc định) | Không yêu cầu làm visible ngay do chính request; thay đổi sẽ visible sau refresh phù hợp | Tốt cho throughput; search ngay có thể stale |
| `refresh=wait_for` | Chờ đến khi thay đổi của request được visible qua một refresh thích hợp | Tăng request latency, thường không tự ép refresh ngay |
| `refresh=true` | Yêu cầu refresh tức thời trên shard liên quan theo semantics API để thay đổi được search thấy khi trả lời | Tốn chi phí, có thể tạo nhiều small segments |
| `POST /index/_refresh` | Chủ động refresh phạm vi index/shards theo API | Hữu dụng test/maintenance, đắt nếu gọi liên tục |

### 7.1. refresh=false

```http
PUT /products-search/_doc/tenant-a%7CSKU-42?refresh=false
Content-Type: application/json

{
  "tenantId": "tenant-a",
  "sku": "SKU-42",
  "name": "Bàn phím A Pro",
  "sourceVersion": 8
}
```

Một response thành công nghĩa là write request được xử lý theo chính sách của index, **không** khẳng định search trên alias/index đã nhìn thấy document V8 tại thời điểm response. Đây thường là lựa chọn phù hợp cho ingestion pipeline có eventual consistency.

### 7.2. refresh=wait_for

```http
PUT /products-search/_doc/tenant-a%7CSKU-42?refresh=wait_for
Content-Type: application/json

{
  "tenantId": "tenant-a",
  "sku": "SKU-42",
  "name": "Bàn phím A Pro",
  "sourceVersion": 8
}
```

Server giữ response tới khi thay đổi được đưa vào một trạng thái có thể tìm thấy qua refresh thích hợp. Phù hợp khi caller **thực sự cần search-read-after-index** trong cùng phạm vi index/shard, chấp nhận trả lời chậm hơn. Nhưng:

- Nó chỉ gắn với **write đã đi tới search index**, không chờ event nằm ở MongoDB/queue được tiêu thụ.
- Nó không biến toàn bộ các writes ở nhiều indexes thành một transaction.
- Nếu index đang không có scheduled refresh, request có thể phải chờ refresh thủ công hoặc thời gian dài.
- Trong điều kiện giới hạn các refresh listeners, engine có thể phải cưỡng bức refresh; không khẳng định tuyệt đối rằng `wait_for` *không bao giờ* gây refresh.
- Thực tế vẫn cần timeout và retry policy; nếu mất response, phân loại outcome chưa rõ.

### 7.3. refresh=true

```http
PUT /products-search/_doc/tenant-a%7CSKU-42?refresh=true
Content-Type: application/json

{
  "tenantId": "tenant-a",
  "sku": "SKU-42",
  "name": "Bàn phím A Pro",
  "sourceVersion": 8
}
```

Chế độ này phù hợp với **một số thao tác quản trị, test có chủ đích**, hoặc use case cần visibility ngay với lưu lượng thấp và đã benchmark. Không áp dụng cho mọi update ở high-throughput API chỉ vì nó khiến test bớt flaky.

**Lưu ý:** “refresh ngay” không có nghĩa toàn bộ hệ tìm kiếm sẽ trả chính xác dữ liệu mong đợi nếu query sai mapping, alias chỉ vào index khác, document bị filter, event mới hơn đã ghi lại, ứng dụng cache cũ hay security hạn chế.

## 8. Refresh khác với commit/flush/fsync và replication

| Khái niệm | Câu hỏi nó giải quyết | Không tự bảo đảm |
| --- | --- | --- |
| Index ACK | Engine đã phản hồi thế nào cho mutation? | Searcher hiện tại thấy document |
| Refresh | Search query có thể nhìn thấy index changes? | Backup/durability trên mọi tình huống mất node |
| Translog/durability policy | Mutation được bảo vệ/replay theo chính sách nào? | Visible ngay với full-text search |
| Flush/segment commit | Index phục vụ recovery/điểm checkpoint ra sao? | Luôn refresh đúng thời gian SLA |
| Replica ACK/cluster health | Nhiều bản sao đã tham gia theo policy nào? | Đồng bộ tức thời mọi hệ MongoDB/Redis |
| Snapshot/backup | Có thể phục hồi khi xóa nhầm/mất cả cụm? | Search freshness của các truy vấn đang chạy |
| Outbox/CDC | Ghi nguồn dữ liệu có cơ chế phát event phục hồi? | Worker/indexer đã bắt kịp mọi event |

Tránh cách giải thích “gọi `_refresh` để đảm bảo dữ liệu không mất”. Nếu mục tiêu là phục hồi sau thảm họa, phải có **snapshot/backup** và quy trình kiểm tra restore; nếu mục tiêu là read-after-write trên search, cần kiểm soát refresh và query. Hai mục tiêu có thể yêu cầu cấu hình khác nhau.

## 9. Insert, update và delete có những biểu hiện stale khác nhau

### 9.1. Insert chưa visible

Sau `index` response, `_search` có thể chưa thấy document mới. Nếu UI tự chuyển sang kết quả search rồi kiểm tra “mới tạo có trong danh sách không”, có thể hiển thị rỗng dù create thành công.

### 9.2. Update chưa visible

Tìm kiếm `name:"A Pro"` có thể chưa khớp, trong khi truy vấn `name:"A"` còn trả document cũ. Nếu source of truth đã lưu V8, đọc search có thể thấy V7 trong cửa sổ NRT.

### 9.3. Delete chưa visible

Sau lệnh delete đã được xác nhận, `_search` có thể vẫn trả document cho tới refresh phù hợp. Nếu API cần **ngăn truy cập nội dung bị thu hồi**, không được dựa vào search result stale như nguồn quyết định authorization. Khi mở tài liệu chi tiết, **kiểm tra quyền và trạng thái tại hệ nguồn/nguồn bảo mật đáng tin**.

### 9.4. Upsert và update thường tạo phiên bản Lucene mới

Nhiều thay đổi trên document search được biểu diễn qua các cơ chế cập nhật segment/index nội bộ; một update có thể dẫn tới quá trình làm document mới visible và loại hiệu lực document cũ. Không suy từ việc “Elasticsearch gọi update” rằng đây là cập nhật in-place nhìn thấy ngay trong mọi searcher.

### 9.5. Tombstone cho event delete ở pipeline

Nếu event `DELETE(product V9)` đến trước event `UPSERT(product V8)` do queue/retry, consumer xử lý V8 muộn có thể **tái tạo document đã xóa**. Giải pháp cần thứ tự sự kiện theo key hoặc kiểm tra version/tombstone phù hợp. Chỉ gọi `DELETE /_doc` và hy vọng các event cũ không bao giờ đến không đủ cho ingestion bất đồng bộ.

## 10. NRT không đồng nhất với eventual consistency của pipeline

Có hai nguyên nhân độc lập gây stale:

1. **Ingestion lag**: event từ source chưa được đưa vào search index.
2. **Refresh lag**: search index đã nhận thay đổi nhưng searcher chưa nhìn thấy.

Ví dụ:

```text
MongoDB commit V8 ở t0
Outbox queue backlog: worker chỉ nhận ở t0 + 15 giây
Indexer nhận ACK ở t0 + 16 giây
Refresh tại t0 + 16,7 giây
Search mới thấy V8 sau khoảng 16,7 giây
```

Giảm `refresh_interval` từ 1 giây xuống 100 ms chỉ tiết kiệm được một phần rất nhỏ nếu **15 giây nằm ở queue backlog**. Phải đo riêng từng đoạn để biết nơi cần cải thiện.

### 10.1. Đừng đo bằng một timestamp duy nhất do nhiều clock khác nhau cấp

Các instances Java, MongoDB, queue và search nodes có thể có độ lệch đồng hồ. Nếu dùng timestamp từ các máy khác nhau để trừ trực tiếp, cần clock synchronization và hiểu sai số. Có thể dùng metrics theo timestamp event source đã chuẩn hóa, tracing end-to-end, hoặc phép đo chủ động từ một observer có monotonic time cho một luồng.

### 10.2. P95/P99 quan trọng hơn trung bình

Nếu 99% sản phẩm visible trong 1 giây nhưng 1% mất 45 giây, người dùng sẽ thường gặp những tình huống khó chịu ở phần đuôi. SLO cần nêu **phân vị và mẫu đo**, ví dụ “95% catalog changes searchable trong 5 giây kể từ source commit”, không chỉ “search gần realtime”.

## 11. Thiết kế hợp đồng nhất quán cho API và UI

Không phải yêu cầu nào cũng cần đợi search refresh.

| Use case | Kết quả cần đúng | Phương án thường hợp lý |
| --- | --- | --- |
| Lưu product profile rồi xem trang chi tiết | Thấy dữ liệu vừa ghi của chính mình | Trả DTO từ source/response, GET theo ID ở source |
| Danh sách tìm kiếm chung | Chấp nhận độ trễ ngắn | Search NRT, hiển thị trạng thái cập nhật |
| Giá thanh toán/tồn kho | Phải đúng theo bất biến nghiệp vụ | Đọc và kiểm tra ở source of truth khi tạo order |
| Search filter theo trạng thái vừa đổi | Đòi “search thấy sau khi API báo hoàn tất” | Cân nhắc `refresh=wait_for` nếu ghi trực tiếp; hoặc search sync barrier riêng |
| Backfill hàng triệu documents | Ưu tiên throughput và chi phí | Bulk + refresh thưa, refresh cuối job |
| Xóa dữ liệu vì quyền riêng tư/thu hồi truy cập | Phải chặn truy cập tức thì | Authorization/source check độc lập với kết quả search |
| Báo cáo tài chính tại thời điểm cố định | Snapshot chính xác | Nguồn giao dịch/reporting có semantics tương ứng |
| Suggestion/autocomplete | Có thể stale ngắn, ưu tiên latency | NRT với freshness SLO riêng |

### 11.1. Phân biệt “Save thành công” và “Search cập nhật”

Một API có thể trả:

```json
{
  "productId": "SKU-42",
  "sourceVersion": 8,
  "saveStatus": "COMMITTED",
  "searchIndexStatus": "PENDING"
}
```

Đây là mô hình phản hồi minh họa, không phải format chuẩn của Elasticsearch. Nếu UX cần biết khi nào search bắt kịp, cung cấp **trạng thái theo version/operation ID** hoặc chủ động hiển thị product mới trong giao diện người dùng cho tới khi index có thể tìm thấy.

Không hứa rằng `HTTP 200` từ MongoDB write có nghĩa `searchIndexStatus=VISIBLE`, trừ khi endpoint thật sự đợi có bằng chứng search-visible theo một hợp đồng rõ.

### 11.2. Read-your-writes ở mức UI

Một chiến lược thực tế:

1. Java commit thay đổi ở source of truth.
2. API trả product DTO mới cùng `version`.
3. UI cập nhật optimistic view hoặc mở chi tiết bằng source GET.
4. Search listing có thể chậm; UI hiển thị trạng thái “đang cập nhật tìm kiếm” nếu cần.
5. Khi backend xác minh index đã có version mong muốn và visible trong đúng query scope, cập nhật trạng thái.
6. Nếu quá deadline, hiển thị pending/failure và mở đường retry/reconciliation, không lặp ghi business vô điều kiện.

Đây là **trải nghiệm read-your-writes được thiết kế ở tầng ứng dụng**, không phải hành vi miễn phí của mọi Elasticsearch search query.

## 12. Java Elasticsearch API Client: ghi và đọc với nhận thức NRT

Ví dụ này minh họa client typed `co.elastic.clients.elasticsearch.ElasticsearchClient` theo phong cách Java API Client 8.x/9.x tương thích, cùng các model thông dụng. Dependency, transport, xác thực, TLS, cluster version và serialization/JSON mapper phải được cấu hình theo hệ thống thật.

### 12.1. Search document dành cho read model

```java
public record ProductSearchDocument(
    String tenantId,
    String sku,
    String name,
    boolean active,
    long sourceVersion
) {
    public String documentId() {
        return tenantId + "|" + sku;
    }
}
```

- Document ID phải **ổn định** theo entity và tenant để retry upsert không tạo một document mới.
- Không dùng `name` làm ID vì tên có thể đổi.
- `sourceVersion` giúp chẩn đoán độ trễ projection và phát hiện event cũ, nhưng **chỉ lưu nó trong JSON không tự chặn ghi ngược version**.
- Mapping `tenantId`/`sku` nên là `keyword` nếu cần term/exact-match, `name` có thể là `text` với analyzer phù hợp.
- Những field phục vụ authorization có thể được index cho filter, song search result vẫn phải trải qua access policy thích hợp.

### 12.2. Tạo mapping minh họa

```http
PUT /products-search
Content-Type: application/json

{
  "settings": {
    "index": {
      "refresh_interval": "1s"
    }
  },
  "mappings": {
    "properties": {
      "tenantId": { "type": "keyword" },
      "sku": { "type": "keyword" },
      "name": { "type": "text" },
      "active": { "type": "boolean" },
      "sourceVersion": { "type": "long" }
    }
  }
}
```

Cú pháp áp dụng như mẫu điển hình, cần kiểm tra version/permissions/index templates trước khi chạy. Đây là việc provisioning/migration, không tự tạo index cho mỗi request. Nếu dùng alias để reindex, query và write phải trỏ vào đúng aliases có chính sách quản lý rõ.

### 12.3. Index document với lựa chọn refresh

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch.core.IndexResponse;

public final class ProductSearchWriter {
    private final ElasticsearchClient client;

    public ProductSearchWriter(ElasticsearchClient client) {
        this.client = client;
    }

    public IndexResponse indexAndWaitForRefresh(
            ProductSearchDocument document) throws Exception {

        return client.index(i -> i
            .index("products-search")
            .id(document.documentId())
            .document(document)
            .refresh(Refresh.WaitFor)
        );
    }

    public IndexResponse indexForBulkLikeIngestion(
            ProductSearchDocument document) throws Exception {

        return client.index(i -> i
            .index("products-search")
            .id(document.documentId())
            .document(document)
            .refresh(Refresh.False)
        );
    }
}
```

**Phân tích:**

- `indexAndWaitForRefresh` dùng `Refresh.WaitFor` cho đường ghi trực tiếp khi có yêu cầu chờ search visibility. Nó có thể tăng latency, nhất là khi scheduled refresh bị vô hiệu/cluster bận.
- `indexForBulkLikeIngestion` dùng `Refresh.False` để ưu tiên throughput và chấp nhận NRT.
- `IndexResponse` trả thông tin write/result; không phải bằng chứng “MongoDB source/Redis cache đã commit cùng” hoặc “mọi search API trên alias khác sẽ thấy document”.
- Java API Client method/enum có thể khác theo phiên bản; **pin dependency và kiểm chứng với đúng cluster/version**, không trộn client OpenSearch vào code dùng package Elasticsearch.
- Những exceptions sau khi gửi request có thể có outcome chưa rõ; phải đối soát theo document ID/version khi retry.

Không gọi `refresh=true` trên mọi event import chỉ để làm green một integration test.

### 12.4. Search với filter tenant

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.util.List;

public List<ProductSearchDocument> searchActiveProducts(
        ElasticsearchClient client, String tenantId) throws Exception {

    SearchResponse<ProductSearchDocument> response =
        client.search(s -> s
            .index("products-search")
            .query(q -> q.bool(b -> b
                .filter(f -> f.term(t -> t
                    .field("tenantId").value(tenantId)))
                .filter(f -> f.term(t -> t
                    .field("active").value(true)))
            ))
            .size(20),
            ProductSearchDocument.class
        );

    return response.hits().hits().stream()
        .map(hit -> hit.source())
        .filter(java.util.Objects::nonNull)
        .toList();
}
```

Bài này giả định `tenantId` được lấy từ danh tính đã xác thực, mapping `tenantId` là `keyword`, `active` là Boolean và Java đang dùng JDK có `Stream.toList()`. Trong ứng dụng thật, thêm query text, sort/pagination, kiểm soát request size, timeout, logging và authorization; không cho client gửi raw index name/Cypher/JSON query tùy ý.

**Điều không được suy ra:** Gọi `searchActiveProducts` ngay sau `indexForBulkLikeIngestion` có thể trả dữ liệu cũ. Sự khác biệt này là mục tiêu của bài; phải định nghĩa khi nào response stale có thể chấp nhận được.

### 12.5. Đọc document theo ID

```java
import co.elastic.clients.elasticsearch.core.GetResponse;

GetResponse<ProductSearchDocument> response =
    client.get(g -> g
        .index("products-search")
        .id("tenant-a|SKU-42"),
        ProductSearchDocument.class
    );

if (response.found()) {
    ProductSearchDocument doc = response.source();
    // GET theo ID có semantics realtime phù hợp theo API.
}
```

GET theo ID trên search store khác với `_search`, và vẫn chỉ đọc **search projection**. Trước quyết định checkout/tồn kho, ưu tiên nguồn giao dịch thay vì lấy search `doc.active` làm bất biến bảo mật.

## 13. OpenSearch và khác biệt phiên bản/client

OpenSearch cũng có khái niệm **near-real-time visibility, refresh interval, index/bulk, search/GET** tương tự ở mức sử dụng. Tuy nhiên:

- Java client OpenSearch dùng package/dependency riêng (ví dụ `org.opensearch.client.opensearch.*` ở các dòng client hiện đại), không thay đơn giản package trong một project Elasticsearch rồi coi mọi model giống hệt.
- Defaults, APIs, option names, behavior khi index không hoạt động, refresh listeners và các tối ưu Lucene có thể thay đổi theo engine/version.
- Managed service/cloud có quyền, giới hạn và plugin khác nhau; chẳng hạn API manual refresh/setting index có thể bị policy hạn chế.
- Mapping/analyzer, index aliases và routing ảnh hưởng trực tiếp việc một query có thấy document hay không.

Hãy **xác minh đúng tài liệu/phản hồi thực tế** của engine đang dùng trước khi hứa SLO hoặc chọn tham số. Bài học giải thích nguyên lý chung và ví dụ cụ thể kiểu Elasticsearch Java API Client, không trộn hai SDK thành một API thống nhất giả định.

## 14. Bulk indexing và tần suất refresh: hiệu năng khác thao tác đơn lẻ

Một pipeline nhập một triệu sản phẩm có thể gửi theo bulk requests. Mục tiêu thường là tận dụng throughput của search engine, không làm mỗi document visible ngay cho người dùng.

Mẫu request:

```http
POST /_bulk?refresh=false
Content-Type: application/x-ndjson

{"index":{"_index":"products-search","_id":"tenant-a|SKU-42"}}
{"tenantId":"tenant-a","sku":"SKU-42","name":"Bàn phím A Pro","active":true,"sourceVersion":8}
{"index":{"_index":"products-search","_id":"tenant-a|SKU-43"}}
{"tenantId":"tenant-a","sku":"SKU-43","name":"Chuột B","active":true,"sourceVersion":3}
```

Phần body của Bulk API là **NDJSON**, không phải một mảng JSON. Phải có newline đúng theo định dạng. API thường trả kết quả **theo từng item** và có thể có `errors:true` dù HTTP response của bulk hoàn chỉnh, vì vậy **kiểm tra per-item status/error**, tương tự tư duy partial operations trong các batch NoSQL khác.

### 14.1. Bulk response thành công chưa chắc mọi document đã index thành công

Một bulk có thể nhận một số item thành công, một số item lỗi mapping/validation/throttling. Nếu Java chỉ xem HTTP 200 rồi cập nhật checkpoint nguồn như đã xong toàn bộ, projection bị thiếu.

Tách hai trạng thái:

1. **Indexed ACK:** từng bulk item được engine xác nhận.
2. **Search visible:** item đã qua refresh thích hợp và search query đúng scope có thể tìm thấy.

Nếu cần xử lý lỗi bulk item, retry chỉ những item phù hợp **theo loại lỗi và idempotency policy**, không retry mapping error vô hạn.

### 14.2. Backfill và refresh

Khi backfill lớn:

- Chọn bulk size và concurrent requests theo bytes, mapping/index complexity, shard count, memory/heap và throttling.
- Cân nhắc tăng refresh interval hoặc tạm giảm scheduled refresh trong môi trường có kế hoạch vận hành rõ.
- Khi backfill xong và index cần phục vụ query, kích hoạt refresh/chính sách interval phù hợp.
- Dùng index alias/reindex strategy để không cho người dùng nhìn index đang mới load một nửa nếu hợp đồng không cho phép.
- Benchmark toàn bộ đường: throughput index + merge + query p99 + thời gian đến mức search freshness mong muốn.
- Không tùy tiện chỉnh replica/durability cho production để tăng tốc mà chưa đánh giá rủi ro dữ liệu.

### 14.3. Refresh mỗi bulk có thể gây áp lực lớn

Nếu mỗi bulk 100 docs đều `refresh=true` và có hàng chục clients đồng thời, số refresh operations có thể tăng mạnh. Một chiến lược bulk được đánh giá tốt có thể là **nhóm nhiều changes**, để refresh theo lịch rồi xác nhận ingestion checkpoint; chỉ request nào thực sự yêu cầu read-after-search mới đợi visibility với scope hẹp.

## 15. NRT khi có nhiều shards, replicas và aliases

Search index phân chia thành shards và có thể có replicas. Các request tìm kiếm có thể đi tới nhiều shards/replica copies, tổng hợp hits rồi trả lại. Những điều cần nhớ:

- Refresh/searcher là hoạt động trong phạm vi shard copy theo cơ chế engine; không tự tạo **một snapshot ACID duy nhất trên toàn bộ nguồn dữ liệu và các indexes khác**.
- Query phát ra trong thời gian các shard/replica đang nhận/refresh thay đổi có thể nhìn các trạng thái cập nhật ở những thời điểm khác nhau, tùy consistency/routing của engine.
- `refresh=wait_for` gắn với mutation/shards liên quan, không phải barrier cho mọi event đang nằm trong queue hoặc toàn bộ alias read model.
- Replication/failover và cluster health ảnh hưởng khả năng phục vụ; không diễn giải chỉ bằng một refresh interval.
- Aliases có thể trỏ tới nhiều indexes hoặc đang chuyển giữa index cũ/mới; Java phải phân biệt **write alias** và **read alias**, xác minh mapping/filters/routing phù hợp.

### 15.1. Read alias trỏ nhầm index là một lỗi khác với refresh lag

```text
Indexer ghi: products-v2
Search API đọc: products-v1
Indexer refresh v2: thành công
Search API vẫn thấy dữ liệu cũ ở v1
```

Tăng refresh frequency **không sửa được** việc query sai target. Khi điều tra stale search, trước hết ghi nhận `concrete index, alias, routing, tenant filter, document ID, sourceVersion` và kết quả response.

### 15.2. Search paging không giữ snapshot xuyên nhiều request

`from/size` hoặc `search_after` trên một index thay đổi trong lúc phân trang có thể gây duplicate/missing giữa các trang. Các cơ chế như **point-in-time (PIT)** có thể tạo search view ổn định hơn theo contract của phiên bản được hỗ trợ, nhưng PIT mở sau một thời điểm refresh chỉ nhìn những documents **đã visible ở thời điểm snapshot**; nó không làm event chưa index/refresh tự xuất hiện.

Không dùng PIT để “fix” source-to-index lag. Nó giải quyết **search pagination consistency** ở một phạm vi khác.

## 16. Event ordering, duplicate delivery và version của search projection

Một pipeline async có thể phát/replay event theo thứ tự khác ý định:

```text
t0: MongoDB Product version=7, name="A"
t1: MongoDB Product version=8, name="A Pro"
t2: event V8 đến indexer và được index
t3: event V7 đến muộn và được index lại
t4: Refresh -> search trả phiên bản V7
```

Search refresh hoạt động đúng, nhưng **projection đã bị ghi ngược**. Không được xử lý bằng cách giảm refresh interval; vấn đề là **event ordering/version**.

### 16.1. Chọn document ID có tính xác định

```text
documentId = tenantId + "|" + productId
```

Lợi ích: cùng entity viết lên một document ID, không tạo docs trùng do retry với ID ngẫu nhiên. Tuy nhiên **ID ổn định không tự chặn event cũ overwrite event mới**.

### 16.2. Version trong JSON chỉ là dữ liệu

Mô hình:

```json
{
  "tenantId": "tenant-a",
  "sku": "SKU-42",
  "name": "Bàn phím A Pro",
  "sourceVersion": 8
}
```

Khi nhận V7, nếu indexer chỉ làm:

```text
GET search doc -> thấy V8
if event.version < current.version: skip
```

mà không có bảo vệ atomic ở thao tác ghi, hai workers vẫn có race giữa GET và INDEX. Cần **server-side concurrency control/versioning phù hợp**, hoặc bảo đảm xử lý tuần tự theo aggregate key, hoặc state/ledger kiểm tra version trong một ranh giới được bảo vệ. Elasticsearch có cơ chế optimistic concurrency `if_seq_no`/`if_primary_term` và một số cơ chế external versioning; chọn theo version/client và hiểu chính xác semantics, đặc biệt các trường hợp delete/tombstone.

### 16.3. Event delete đến trước update cũ

```text
V9: DELETE product SKU-42
V8: UPSERT product SKU-42 (đến muộn)
```

Nếu xóa document V9 rồi không giữ thông tin version/tombstone đủ lâu, V8 có thể làm document xuất hiện lại. Một số cách chống resurrect:

- Giữ tombstone logical document `deleted=true, sourceVersion=9` trong search projection theo retention phù hợp, filter nó khỏi query.
- Duy trì version ledger nguồn/indexer, bảo vệ atomic comparison theo aggregate.
- Đảm bảo ordering per-key ở event partition và thiết kế recovery/replay không phá thứ tự.
- Dùng cơ chế external versioning/conditional writes của engine khi đáp ứng đúng semantics phiên bản và delete GC.
- Đối soát định kỳ từ nguồn sự thật.

Không coi việc xử lý “ít nhất một lần” của queue là đồng nghĩa với “chỉ một lần” của business effect.

### 16.4. Kiểm tra authorization tại source khi quan trọng

NRT delete lag có thể làm một document đã bị thu hồi vẫn xuất hiện trong search list. Để bảo vệ dữ liệu, API tải nội dung nhạy cảm phải kiểm tra quyền/visibility trên hệ có authoritative state trước khi trả detail. Search filter là lớp hỗ trợ, không phải boundary duy nhất.

## 17. Đo search freshness bằng version, không chỉ bằng tên sản phẩm

Một kiểm thử sai:

```text
index name="A Pro"
sleep 1000 ms
search "A Pro"
assert có hit
```

Kết quả phụ thuộc refresh scheduling, analyzer, cluster load, clock, query/mapping và data fixture. Nó cũng không chứng minh document **đúng phiên bản**: có thể từng tồn tại “A Pro” trước đó.

### 17.1. Dùng sourceVersion làm dấu kiểm

Với một document ID ổn định:

```text
Expected:
  id=tenant-a|SKU-42
  sourceVersion >= 8
  visible trong query tenant-a/active phù hợp
```

Kiểm tra **một search query thật** có filter đúng mapping và xác minh `hit._source.sourceVersion`. Nếu chỉ dùng real-time GET theo ID, bạn đang đo **GET visibility** chứ không đo **search visibility**.

### 17.2. Polling có deadline, không sleep cố định

Giả mã:

```text
deadline = now + 5 seconds
while now < deadline:
    response = SEARCH filter docId/tenant
    if hit exists and hit.sourceVersion >= expectedVersion:
        return SEARCH_VISIBLE
    sleep backoff_with_jitter(50..250ms)
return TIMEOUT / SEARCH_NOT_YET_VISIBLE
```

Những con số là ví dụ; test/SLO cần chọn theo môi trường. Polling không được thành busy loop làm quá tải search cluster, nhất là khi một nghìn requests cùng đợi. Nếu cần quy mô lớn, đo batch/synthetic probe hoặc indexer-confirmation event thay vì một polling loop trên mỗi request.

#### 17.2.1. Java: kiểm tra SEARCH đã nhìn thấy sourceVersion

Ví dụ dùng Java API Client đồng bộ và phép `ids query` (đây là **search**, không phải real-time GET). Hàm trả `false` nếu không quan sát được phiên bản mong muốn trong deadline:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

static boolean awaitSearchVersion(
    ElasticsearchClient client,
    ProductSearchDocument expected,
    Duration budget
) throws Exception {
    if (budget.isNegative() || budget.isZero()
            || budget.compareTo(Duration.ofSeconds(30)) > 0) {
        throw new IllegalArgumentException("Invalid polling budget");
    }

    long deadline = System.nanoTime() + budget.toNanos();

    while (System.nanoTime() < deadline) {
        SearchResponse<ProductSearchDocument> result =
            client.search(s -> s
                .index("products-search")
                .query(q -> q.ids(ids ->
                    ids.values(expected.documentId())))
                .size(10),
                ProductSearchDocument.class
            );

        boolean visible = result.hits().hits().stream()
            .filter(hit -> expected.documentId().equals(hit.id()))
            .map(hit -> hit.source())
            .anyMatch(doc -> doc != null
                && expected.tenantId().equals(doc.tenantId())
                && doc.sourceVersion() >= expected.sourceVersion());

        if (visible) {
            return true;
        }

        long delayMs = ThreadLocalRandom.current()
            .nextLong(50, 151);
        TimeUnit.MILLISECONDS.sleep(delayMs);
    }

    return false; // Chưa quan sát SEARCH_VISIBLE trong budget.
}
```

Ví dụ minh họa cho **test/worker đồng bộ với số lượng có giới hạn**, không phải giải pháp polling cho mọi HTTP request. Cần đặt **per-call timeout** cho Search API nhỏ hơn deadline còn lại, giới hạn đồng thời, cancellation và xử lý lỗi shard/timeout riêng; chỉ kiểm tra `_id`/`sourceVersion` không chứng minh document cũng khớp một query toàn văn hay filter business khác. Với update làm `active=false`, delete hoặc search theo analyzer, phép kiểm tra visibility phải sử dụng đúng **hợp đồng truy vấn đích**.

### 17.3. Visibility check cần định nghĩa đúng query

Nếu document đổi `active=false`, truy vấn `active=true` sẽ **không trả nó**, dù thay đổi đã visible. Muốn kiểm tra rằng một **delete/filter exclusion đã được áp dụng**, cần thiết kế assertion theo cả **sự vắng mặt của phiên bản cũ**, trạng thái nguồn và điều kiện query, không chỉ “tìm thấy V9”.

Ví dụ một sản phẩm inactive: tìm theo `sku` và kiểm tra `active=false` qua search query không lọc active, đồng thời đảm bảo tìm trong danh sách active không còn hit. Nếu document bị xóa hoàn toàn, cần một event/operation ledger để phân biệt “chưa từng có” và “đã xóa visible”.

## 18. SLO về độ trễ hiển thị thay đổi

Một hợp đồng ví dụ:

> **SLO minh họa:** 99% thay đổi tên sản phẩm đã commit ở nguồn sự thật được tìm thấy bằng truy vấn catalog đúng tenant trong vòng 10 giây, trong điều kiện cluster khỏe mạnh và hệ thống vận hành bình thường.

Để đo SLO này phải có:

- **Điểm bắt đầu:** thời điểm source commit hoặc outbox event commit?
- **Điểm kết thúc:** index ACK, refresh, query trả đúng version hay UI hiển thị?
- **Phạm vi:** tất cả products, chỉ active products, tenant nào, region nào?
- **Loại thay đổi:** insert/update/delete; delete cần metric riêng.
- **Phân vị:** p50, p95, p99, max/budget; phương pháp sampling và thời gian đo.
- **Lỗi tính thế nào:** event DLQ, indexer chết, index alias sai, timeout, outlier.
- **Nợ backlog:** dashboard theo queue age; không được loại các event chưa bao giờ tới index khỏi mẫu đo để làm đẹp số liệu.

### 18.1. Ba thước đo không thể thay nhau

| Metric | Đo gì? | Hạn chế |
| --- | --- | --- |
| `source_to_index_ack_ms` | Từ commit nguồn tới index ACK | Chưa đo search visibility |
| `index_ack_to_search_visible_ms` | Từ index ACK tới query thấy version | Cần probe/query đúng scope |
| `source_to_search_visible_ms` | End-to-end độ trễ thật cho NRT | Phải đo cả backlog và refresh |
| `ui_cache_age_ms` | Tuổi dữ liệu ở cache/UI | Không phải search refresh lag |
| `event_pending_age_ms` | Độ cũ của event chưa index | Phát hiện queue stuck, không đo Lucene refresh |
| `search_query_p95_ms` | Độ trễ bản thân query | Query nhanh vẫn có thể trả dữ liệu cũ |

**Cảnh báo:** Một system có `search_query_p95=20ms` không có nghĩa sản phẩm cập nhật sẽ searchable sau 20ms; đó là hai đại lượng hoàn toàn khác.

## 19. Quan sát Elasticsearch/OpenSearch và ứng dụng Java

Các điểm theo dõi hữu ích:

| Thành phần | Tín hiệu | Câu hỏi |
| --- | --- | --- |
| Outbox/CDC | oldest event age, retry count, gap/replay | Thay đổi đã tới indexer chưa? |
| Indexer | events/s, index ACK/s, failed IDs, DLQ | Document nào chưa được index? |
| Bulk | per-item errors, retryable statuses, queue depth | Có partial failure bị bỏ qua không? |
| Search index | refresh count/time, segments, merges | Refresh đang tốn bao nhiêu tài nguyên? |
| Search query | latency p50/p95/p99, timeout, shard failures | Tìm kiếm có đủ shards và đúng target không? |
| Version probe | sourceVersion expected vs visible | Search đã theo kịp nguồn chưa? |
| Cache | TTL, invalidation success, age | Browser/API đang hiển thị dữ liệu cũ từ đâu? |
| Cluster | health, recovery/relocation, disk pressure | Có lỗi vận hành khiến lag tăng không? |
| Aliases/routing | concrete indices, write alias, read alias | Indexer và search API có nhìn cùng nơi không? |
| Security | tenant filter misses/denials | Có rò dữ liệu khi chỉ mục stale không? |

Các tên metric của engine và API thống kê có thể thay đổi theo version; không khẳng định tất cả trường trên có đúng tên cố định ở mọi Elasticsearch/OpenSearch. Đặt metric **ở tầng ứng dụng** cho end-to-end freshness vì search engine không biết chính xác khi MongoDB đã commit.

### 19.1. Một log có ích mà không rò dữ liệu nhạy cảm

```text
eventId=e-9003
aggregateType=Product
aggregateIdHash=...
sourceVersion=8
sourceCommitAt=...
indexAckAt=...
searchVisibleAt=...
writeAlias=products-write
readAlias=products-read
retryAttempt=1
result=VISIBLE
```

Không log full product description/PII, credentials hoặc nguyên raw tenant ID trong metric labels có cardinality cao. Correlation/trace ID giúp liên kết log giữa MongoDB outbox, Kafka/queue, worker và search API.

## 20. Những lỗi thường bị chẩn đoán nhầm là refresh lag

| Hiện tượng | Nguyên nhân có thể | Cách phân biệt |
| --- | --- | --- |
| Search không thấy insert | Chưa index, chưa refresh, query sai | Kiểm tra outbox, index ACK, search query và alias |
| GET theo ID thấy V8, search thấy V7 | Search refresh chưa visible hoặc query trên copy khác | So sánh cùng index/ID, refresh behavior |
| Search luôn thấy V7 dù đã refresh | Event V7 ghi đè V8, alias khác, cache | Kiểm tra sourceVersion, concrete index, routing |
| Search không thấy inactive item | Filter `active=true` loại item đúng | Query không có filter active để đo version |
| Document tồn tại nhưng search term không match | Analyzer/tokenizer hoặc field mapping | Kiểm tra `keyword` vs `text`, query type |
| Query trả rỗng ở tenant B | Tenant filter đúng hoặc data mislabeled | Kiểm tra authority/tenant mapping, không tắt filter |
| Sau delete vẫn còn trong UI | Search chưa refresh, app cache hoặc CDN | Kiểm tra từng tầng/TTL; nguồn quyền trước khi show |
| Search trả hai bản sao entity | Random document IDs hoặc reindex aliases overlap | Kiểm tra định danh ổn định/alias |
| API trả document cũ từ Redis | Cache invalidation chưa hoàn tất | Không sửa bằng refresh Elasticsearch |
| Search query rất chậm | Shards/segments/fan-out/heap quá tải | PROFILE/metrics query/refresh, không chỉ CDC |
| `refresh=wait_for` bị treo lâu | Scheduled refresh bị tắt hoặc cluster bận | Kiểm tra settings, listeners, deadline |
| Bulk HTTP 200 nhưng thiếu products | Per-item errors bị bỏ qua | Kiểm tra `errors` và từng item outcome |
| “Giảm refresh xuống 100ms vẫn chậm 15s” | Queue/indexer backlog | Đo source→ACK và ACK→visible riêng |
| Search thấy phiên bản mới nhưng thanh toán sai | Dùng search thay source of truth | Sửa transactional validation, không tăng refresh |

Đừng đoán “cần restart cluster” khi search stale. Một quy trình chẩn đoán có **ID/alias/version/timestamp/queue state** thường tìm được nguyên nhân mà không gây gián đoạn dịch vụ.

## 21. Quy trình điều tra một thay đổi chưa xuất hiện

Giả sử product `tenant-a|SKU-42` đã commit version 8:

1. **Xác minh source:** MongoDB/source có version 8 và commit được xác nhận? Có outbox event cùng version?
2. **Xác minh event transport:** event đã publish/consume hay bị DLQ/retry/backlog? Thời điểm/event ID?
3. **Xác minh indexer:** worker đã gọi index API với đúng ID/version/target chưa? Phản hồi index/bulk item thế nào?
4. **Xác minh target:** write alias và read alias có trỏ đúng concrete index/shards không?
5. **Phân biệt GET/search:** GET theo ID có thấy V8? Search query có đúng tenant/sku/mapping và trả V8 không?
6. **Xác minh refresh:** interval, lịch refresh, index pressure, refresh stats, có request `wait_for` treo?
7. **Kiểm tra ordering:** liệu một event V7 đến sau V8 và ghi ngược? Có tombstone/delete?
8. **Kiểm tra tầng cache:** API/browser/CDN có đang trả cached search result?
9. **Đánh giá consistency expectation:** use case có cho phép eventual/NRT hay cần read-your-writes barrier?
10. **Khắc phục theo nguyên nhân:** replay đúng event, sửa mapping/alias, giảm backlog, điều chỉnh refresh có kiểm soát; không “refresh liên tục” như giải pháp mặc định.

Khi sửa, chạy lại test theo một document phiên bản mới và đo **source-to-visible** thực tế. Nếu mất dữ liệu projection, chạy reconciliation từ source of truth theo namespace/tenant/partition phù hợp.

## 22. Kiểm thử tích hợp: chứng minh tính NRT thay vì ngủ chờ

Kiểm thử sử dụng Elasticsearch/OpenSearch test instance tương ứng production version, cấu hình index/mapping rõ ràng và Java client thật. Tránh giả định mọi refresh đúng chu kỳ 1 giây.

| Kịch bản | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Index `refresh=false` | Ghi V8, query ngay | Search có thể chưa thấy V8; không assert bắt buộc stale |
| Index `refresh=wait_for` | Ghi V8, chờ response | Search đúng index/visibility scope có thể thấy V8 khi response thành công |
| Index `refresh=true` | Ghi V8 ở test | Search thấy V8 mà không cần sleep cố định |
| Scheduled refresh | Interval có chủ đích | Visibility eventual, đo phân phối thời gian |
| Tắt scheduled refresh | `refresh_interval=-1` trong test | `wait_for` không được giả định hoàn tất sớm |
| GET realtime vs search | Ghi mới chưa chủ động refresh | Phân biệt đường GET và search |
| Update V7→V8 | Đổi tên/field | Search sau refresh thấy V8, không thấy tên cũ theo query đúng |
| Delete | Xóa document | Search sau refresh không còn item; API auth không chờ refresh |
| Inactive filter | `active=false` | Không có hit trong filter active; vẫn đo version bằng query khác |
| Pipeline backlog | Dừng consumer vài giây | Source commit nhanh, source-to-ACK tăng |
| Event out-of-order | V8 rồi V7 | Projection không bị ghi ngược theo version contract |
| Duplicate event | Phát V8 hai lần | Không tạo nhiều docs, không nhân external effect |
| Delete rồi V8 đến muộn | Tombstone V9 | Không resurrect item đã xóa |
| Bulk partial failure | Một item mapping error | Indexer không checkpoint batch hoàn chỉnh |
| Wrong alias | Indexer v2, search v1 | Phát hiện target mismatch thay vì refresh mãi |
| Shard failure | Một shard query lỗi | Phân loại partial search result; không báo đủ dữ liệu giả |
| Client timeout | Index ACK mất trên mạng | Đối soát ID/version, retry an toàn |
| TTL/app cache | Cache còn V7 | Tách cache lag khỏi search refresh lag |
| Refresh quá thường xuyên | Bulk + `refresh=true` | Đo throughput, segments, p99 query |
| PIT pagination | Index thay đổi giữa pages | PIT chỉ giữ view của những docs đã visible |
| Tenant isolation | Có product tenant B | Search tenant A không trả dữ liệu tenant B |

### 22.1. Test polling version thay cho sleep

```text
Given:
  documentId = "tenant-a|SKU-42"
  expected sourceVersion = 8
  mapping tenantId/sku là keyword

When:
  Index event V8 bằng refresh=false
  Poll SEARCH đúng query tới deadline 5 giây
Then:
  Nếu V8 visible trước deadline -> PASS
  Nếu chưa visible -> test báo timing/latency và FAIL theo SLO
  Không dùng GET realtime làm bằng chứng search-visible
  Không yêu cầu search bắt buộc stale ngay sau index
```

NRT là kết quả **có thể xuất hiện nhanh hơn lịch**, tùy trạng thái; test “search chắc chắn chưa thấy ngay” là flaky. Test nên xác minh **eventual visibility trong deadline**, hoặc dùng `refresh=wait_for` khi muốn deterministic visibility trên chính lệnh index test đó.

### 22.2. Test pipeline end-to-end

```text
Given:
  MongoDB product V7, search projection V7

When:
  Source commit V8 + outbox event
  Worker nhận V8 và index
  Search query poll theo ID/tenant/version

Then:
  Đo sourceCommit -> indexAck
  Đo indexAck -> searchVisible
  Đo sourceCommit -> searchVisible
  Nếu worker fail, event được retry/khôi phục
  Không báo COMPLETED chỉ vì source commit hoặc index ACK
```

### 22.3. Test sự kiện sai thứ tự

```text
Given:
  product V8 đã được index và visible
When:
  consumer nhận lại event V7
Then:
  V7 không được ghi đè V8 theo version gate thật sự atomic
  Có log/metric stale-event-skipped
  Query vẫn trả version >= 8
```

Nếu Java chỉ kiểm tra `sourceVersion` rồi gửi unconditional index, test concurrent 2 workers có thể phát hiện race; đó là lý do cần bảo vệ server-side/order theo aggregate.

## 23. Bài tập thực hành

**Bối cảnh:** Ứng dụng Java dùng MongoDB cho Product source, Elasticsearch/OpenSearch cho search read model, Redis cache chi tiết, Cassandra giữ event hoặc bảng đọc riêng và Neo4j truy vấn quan hệ Product–Category. Sản phẩm `SKU-42` đổi tên, giá và trạng thái trong giờ cao điểm.

### Bài tập A — Mô tả timeline và phân loại độ trễ

Đặt các mốc:

```text
t0: source commit = 00:00.000
t1: worker nhận event = 00:04.000
t2: index ACK = 00:04.200
t3: search thấy V8 = 00:05.000
t4: UI cache hết hạn = 00:12.000
```

Tính `pipeline lag`, `refresh lag`, `search-visible lag` và `user-visible lag`. Chọn điểm nào là SLO cho API tìm kiếm và giải thích vì sao giảm refresh interval không giải quyết 4 giây đầu.

### Bài tập B — Cấu hình refresh cho ba workload

Đề xuất cấu hình/chiến lược:

1. Product search đọc liên tục, thay đổi vài trăm lần/phút.
2. Backfill một triệu documents rồi cutover alias.
3. Màn hình “vừa sửa profile, tìm kiếm phải thấy ngay” với ít request/giây.

So sánh `refresh=false`, `wait_for`, `true`, scheduled interval và explicit refresh. Nêu tác động latency, throughput, resource và khi nào nên thay UX để không ép refresh.

### Bài tập C — Java API Client

Xây repository:

```text
indexProduct(document, refreshPolicy)
searchProducts(tenantId, query, limit)
getById(documentId)
waitUntilSearchSeesVersion(documentId, expectedVersion, deadline)
```

Yêu cầu: IDs ổn định, `tenantId` keyword filter, explicit refresh policy, DTO/result types rõ, bounded polling+backoff và lỗi timeout được phân loại. Không dùng `Thread.sleep(1000)` như bảo đảm freshness trong integration test.

### Bài tập D — Truy vấn GET và SEARCH khác nhau

Ghi V8 với `refresh=false`. Gọi:

- `GET /index/_doc/id`.
- `POST /index/_search` theo `sku`/`tenantId`.

Giải thích vì sao GET có thể thấy V8 sớm hơn search. Sau đó dùng `refresh=wait_for` hoặc explicit test refresh để quan sát thời điểm search thấy V8. Không kết luận refresh là fsync/durability.

### Bài tập E — Stale delete và bảo mật

Một Product bị xóa khỏi danh mục và thu hồi quyền xem ở MongoDB. Search còn trả item trong vài giây.

- Có nên cho người dùng mở chi tiết dựa trên hit stale không?
- Điều kiện nào phải kiểm tra ở source/policy?
- Nếu DELETE V9 đến trước UPDATE V8, làm sao chống resurrect?
- Thiết kế tombstone/sourceVersion/ledger và cleanup retention.

### Bài tập F — Đo SLO

Đặt mục tiêu minh họa “p99 source-to-search-visible dưới 10 giây”. Thu thập:

```text
sourceCommitAt
outboxPublishedAt
eventConsumedAt
indexAckAt
searchVisibleAt
sourceVersion
searchVersion
queueOldestEventAge
indexerRetryCount
refreshTime
searchQueryP95/P99
cacheAge
```

Tạo dashboard tách pipeline lag với refresh lag, báo động khi event vào DLQ hoặc alias trỏ sai index. Giải thích vì sao query latency 30ms không có nghĩa freshness 30ms.

### Bài tập G — Bulk và alias cutover

Thiết kế rebuild `products-v2` trong khi `products-v1` vẫn phục vụ tìm kiếm. Nêu các bước backfill, xử lý bulk per-item errors, bắt kịp các event mới, refresh, kiểm tra sample/version, chuyển read alias và rollback strategy. Phân biệt **index đã hoàn tất load** với **index đã search-visible** và **alias đã cutover**.

**Tiêu chí chấm:** Bài làm phải chỉ rõ **nguồn sự thật**, phân biệt **index ACK và search-visible**, nêu rõ cơ chế refresh, đo latency ở từng tầng, xử lý update/delete/ordering và đưa ra test NRT không phụ thuộc sleep cố định.

## 24. Những hiểu lầm cần tránh

1. **“Index trả 200 nghĩa là search thấy ngay.”** Sai với `refresh=false`/NRT.
2. **“Chờ 1 giây luôn đủ.”** Refresh không phải deadline cứng.
3. **“GET theo ID và SEARCH có semantics giống nhau.”** GET realtime có đường đọc khác.
4. **“Refresh bảo đảm durable/fsync.”** Refresh và durability phục vụ hai mục tiêu.
5. **“Refresh=true miễn phí.”** Có chi phí CPU/IO/segments/search p99.
6. **“Wait_for luôn ép refresh ngay.”** Thông thường chờ refresh; có các ngoại lệ listener pressure.
7. **“Wait_for chờ cả MongoDB event queue.”** Nó chỉ liên quan write đã tới search store.
8. **“Giảm refresh interval sửa được pipeline backlog.”** Không sửa phần event chưa index.
9. **“Mọi thay đổi đã search-visible thì browser thấy ngay.”** Cache/CDN có thể stale.
10. **“Search store là source of truth cho giá/tồn kho.”** Cần transactional validation ở nguồn đáng tin.
11. **“Cùng document ID là đủ chống event V7 ghi đè V8.”** Cần ordering/version gate đúng.
12. **“Đọc version rồi unconditional update là CAS.”** Có race giữa read và write.
13. **“Delete event tới trước sẽ luôn thắng update event cũ.”** Cần tombstone/version policy.
14. **“Bulk HTTP 200 nghĩa là mọi item thành công.”** Phải kiểm tra per-item errors.
15. **“PIT làm event chưa refresh thành visible.”** PIT chỉ làm ổn định search view của dữ liệu visible.
16. **“Refresh một index sẽ sửa alias trỏ sai index.”** Phải kiểm tra target.
17. **“Query có LIMIT 20 thì không thể đắt.”** Index/mapping/shards/traversal vẫn có chi phí.
18. **“Search query nhanh thì freshness tốt.”** Latency truy vấn và độ mới là metrics khác nhau.
19. **“Một polling loop không giới hạn là cách tốt để chờ index.”** Có nguy cơ tải lớn/retry storm.
20. **“NRT là exact eventual delay cố định.”** Không có đồng hồ đảm bảo một mốc duy nhất.
21. **“Người dùng không thấy product thì phải ghi lại source.”** Có thể chỉ là projection chưa cập nhật.
22. **“Search visibility là distributed ACID.”** Không có transaction chung giữa nhiều stores.

## 25. Checklist trước khi triển khai search NRT vào production

- [ ] Đã định nghĩa search store là source hay projection; nêu hệ nguồn cho giá/tồn kho/quyền.
- [ ] Đã xác định chính xác điểm commit nguồn, event publish, index ACK và search-visible.
- [ ] Đã phân biệt ingestion lag, refresh lag và cache lag trong metrics/logs.
- [ ] API không coi index response thành công là search-visible khi `refresh=false`.
- [ ] Hiểu GET realtime khác `_search` và dùng đúng để đo.
- [ ] `refresh_interval` được chọn theo throughput/freshness SLO và benchmark.
- [ ] `refresh=wait_for` chỉ dùng khi cần, có deadline và hiểu khi scheduled refresh bị tắt.
- [ ] Không dùng `refresh=true` trên mọi bulk write theo thói quen.
- [ ] Không nhầm refresh với flush, translog, replication, snapshot hoặc backup.
- [ ] Bulk indexer kiểm tra **từng item response**, có retry phân loại và DLQ.
- [ ] Document ID ổn định theo tenant/entity; không tạo duplicate do retry.
- [ ] Event có source version/operation ID; chống out-of-order overwrite bằng cơ chế thật sự atomic hoặc ordering.
- [ ] Delete/tombstone có retention chống resurrect event cũ.
- [ ] Alias read/write, concrete index, routing và mapping được quản lý chặt.
- [ ] Tenant filter, authorization và field projection được kiểm chứng; search stale không mở quyền truy cập đã thu hồi.
- [ ] UI có chiến lược read-your-writes hoặc hiển thị trạng thái indexing pending.
- [ ] Search query/polling có giới hạn size, concurrency, deadline và backoff.
- [ ] Không dùng `Thread.sleep(1000)` làm oracle trong test NRT.
- [ ] Có integration test insert/update/delete, `refresh=false/true/wait_for`, GET/search, bulk partial và wrong alias.
- [ ] Có fault test event backlog, mất ACK, duplicate/out-of-order và failover theo môi trường được phép.
- [ ] Theo dõi p95/p99 source-to-search-visible; không dùng mỗi query latency để thay.
- [ ] Có kế hoạch rebuild index, kiểm tra completeness, alias cutover, backup nguồn và reconciliation.
- [ ] Mọi tham số Java client/engine được đối chiếu đúng dependency và version đang dùng.
- [ ] Có quy trình điều tra stale search dựa trên ID/alias/version/event state thay vì refresh/restart mù.

**Tiêu chí hoàn thành:** Khi một người dùng nói “Tôi vừa lưu xong mà tìm kiếm vẫn thấy dữ liệu cũ”, bạn phải chỉ ra được **(1)** ghi nào đã commit ở nguồn sự thật, **(2)** event đã tới indexer và được search engine ACK chưa, **(3)** refresh đã làm phiên bản mới visible với truy vấn search đúng scope chưa, **(4)** những yếu tố khác như alias/filter/cache/event ordering có thể khiến kết quả sai ra sao, và **(5)** hệ Java cần cam kết SLO freshness nào và chứng minh bằng test/metrics gì. Hiểu được các ranh giới này là nền tảng để dùng kho tìm kiếm **gần thời gian thực** một cách đúng đắn trong nền tảng Java NoSQL.


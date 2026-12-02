# Force merge trên index ít thay đổi và rủi ro khi dùng sai thời điểm

## 1. Force merge giải quyết vấn đề gì?

Elasticsearch lưu dữ liệu của mỗi shard bằng một Lucene index. Lucene index được chia thành nhiều **segment**. Segment là các đơn vị dữ liệu bất biến: khi document được index, Lucene ghi segment mới; khi document bị cập nhật hoặc xóa, hệ thống ghi phiên bản mới hoặc đánh dấu document cũ đã xóa. Segment cũ không bị sửa trực tiếp.

Theo thời gian, một shard có thể có nhiều segment nhỏ. Elasticsearch tự động chạy background merge để hợp nhất các segment, giảm overhead khi search và dọn dữ liệu đã xóa. Đây là hoạt động bình thường của Lucene và thường không cần can thiệp thủ công.

**Force merge** là API cho phép yêu cầu Elasticsearch chủ động hợp nhất segment của một hoặc nhiều index shard. Thao tác có thể:

- Giảm số segment trên mỗi shard.
- Gộp các segment nhỏ thành segment lớn hơn.
- Loại bỏ dữ liệu document đã xóa trong quá trình merge.
- Tạo cấu trúc segment gọn hơn cho index đã ngừng nhận write.
- Hỗ trợ giai đoạn warm/archive của index theo thời gian.

Force merge hữu ích nhất với index đã rollover và không còn nhận write, ví dụ backing index cũ của data stream hoặc index log theo ngày đã hoàn tất ingest.

Elasticsearch khuyến nghị chỉ force merge index read-only. Nếu tiếp tục update/delete sau khi force merge, segment rất lớn có thể giữ soft-deleted documents lâu hơn, làm tăng disk usage và giảm search performance. Force merge còn cần thêm disk tạm thời và tài nguyên CPU/I/O đáng kể.

Bài thuộc chương **Vòng đời dữ liệu** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối Lucene segments, background merge, Force Merge API, read-only index, data streams, rollover, ILM, disk capacity, task monitoring, snapshot cost, vector graph và vận hành an toàn.

Sau bài học, bạn có thể:

1. Giải thích segment và background merge trong Lucene.
2. Phân biệt force merge với flush, refresh, shrink và delete.
3. Chọn đúng index ít thay đổi để force merge.
4. Dùng max_num_segments và only_expunge_deletes đúng mục tiêu.
5. Khóa write sau rollover trước khi chạy force merge.
6. Ước lượng disk space và resource budget cho merge.
7. Theo dõi segment count, deleted docs và force merge task.
8. Chạy API đồng bộ hoặc bất đồng bộ và hiểu giới hạn cancel.
9. Tích hợp force merge vào ILM warm phase.
10. Nhận biết rủi ro khi tiếp tục ghi sau khi đã tạo segment lớn.
11. Đánh giá tác động tới snapshot, merge backlog và vector graph.
12. Lập quy trình canary, kiểm chứng và rollback vận hành.

**Nguyên tắc chính:** để Elasticsearch tự merge trong khi index còn nhận write; chỉ cân nhắc force merge sau khi index đã hoàn tất ingest và được chuyển sang read-only.

## 2. Segment và background merge

### 2.1. Segment là gì?

Một shard là một Lucene index. Lucene index được tạo từ nhiều segment. Mỗi segment chứa dữ liệu đã index như:

- Inverted index cho full-text search.
- Doc values cho sort và aggregation.
- Stored fields và metadata.
- Norms và các cấu trúc hỗ trợ relevance.
- Vector data/graph nếu index có dense_vector được index.

Segment bất biến sau khi tạo. Lucene không sửa một segment để cập nhật một document. Thay đổi tạo ra dữ liệu mới và đánh dấu phiên bản cũ là deleted/soft-deleted theo cơ chế tương ứng.

~~~mermaid
flowchart TD
    A["Document được index"] --> B["Segment mới"]
    C["Document update/delete"] --> D["Segment mới hoặc tombstone"]
    B --> E["Nhiều segment trên shard"]
    D --> E
    E --> F["Background merge"]
    F --> G["Segment lớn hơn, ít segment hơn"]
    G --> H["Search và lưu trữ"]
~~~

### 2.2. Background merge

Elasticsearch tự động hợp nhất segment nhỏ thành segment lớn hơn. Merge scheduler điều phối công việc và sử dụng tài nguyên node. Elasticsearch có cơ chế throttle để cân bằng merge với search và indexing.

Background merge giúp:

- Giảm số segment phải mở và kiểm tra khi search.
- Hợp nhất cấu trúc dữ liệu.
- Dọn document đã bị xóa khi các segment được viết lại.
- Kiểm soát tốc độ merge để tránh chiếm toàn bộ disk I/O.

Merge không phải thao tác bất thường. Một index có nhiều segment không đồng nghĩa index đang lỗi; số segment phụ thuộc shard size, refresh interval, ingest rate và lịch sử update/delete.

### 2.3. Vì sao không nên can thiệp thường xuyên?

Background merge được thiết kế để vận hành liên tục trong khi index vẫn nhận write. Force merge cố gắng đưa shard về số segment thấp hơn theo yêu cầu, có thể phải viết lại lượng dữ liệu lớn trong một lần.

Nếu force merge quá thường xuyên:

- Tốn CPU và disk I/O.
- Tăng nhu cầu disk tạm thời.
- Có thể cạnh tranh tài nguyên với search và indexing.
- Tạo segment rất lớn.
- Làm snapshot tốn thời gian và storage hơn khi segment bị viết lại.
- Gây merge backlog nếu nhiều index cùng chạy.

Hãy xem force merge là một bước maintenance trong lifecycle, không phải nút tối ưu thường xuyên cho mọi index.

## 3. Force merge khác gì các thao tác index khác?

| Thao tác | Mục tiêu | Thay đổi segment? | Tác động chính |
|---|---|---|---|
| Refresh | Làm document mới có thể search | Có thể tạo segment mới sau refresh | Tăng search visibility |
| Flush | Commit translog và tạo commit point | Không phải công cụ hợp nhất segment | Durability/recovery |
| Background merge | Tự hợp nhất segment theo scheduler | Có | Quản lý segment thường xuyên |
| Force merge | Chủ động yêu cầu hợp nhất segment | Có | CPU, disk I/O và disk tạm |
| Shrink | Giảm số primary shards bằng index mới | Có thể tạo lại cấu trúc | Thay đổi shard topology |
| Delete index | Xóa toàn bộ index | Xóa dữ liệu | Giải phóng storage sau khi xóa |

Force merge không thay thế shrink. Nếu một index có 12 primary shards và muốn giảm xuống 3 primary shards, cần xem xét shrink. Force merge chỉ điều chỉnh số segment trong từng shard.

Force merge cũng không phải cách để làm document mới xuất hiện trong search. Việc đó thuộc refresh.

## 4. Khi nào nên force merge?

### 4.1. Trường hợp phù hợp

Force merge có thể hữu ích khi:

- Index đã rollover và không còn là write index.
- Backing index của data stream đã hoàn tất ingest.
- Index archive được giữ lại để truy vấn đọc.
- Index ít thay đổi hoặc gần như read-only.
- Segment count cao và benchmark cho thấy việc giảm segment có ích.
- Có đủ disk headroom, CPU và I/O budget cho maintenance.

Ví dụ một data stream log có backing indices theo thời gian:

~~~text
logs-app-000001  -> đã rollover, read-only
logs-app-000002  -> đã rollover, read-only
logs-app-000003  -> đang nhận write
~~~

Hai backing index cũ có thể được đánh giá để force merge. Index đang nhận write cần tiếp tục dựa vào background merge.

### 4.2. Trường hợp không phù hợp

Không force merge chỉ vì:

- Index vừa được tạo.
- CAT API hiển thị nhiều segment nhưng chưa có vấn đề đo được.
- Search latency cao do query, mapping hoặc shard topology.
- Index còn nhận update/delete thường xuyên.
- Disk đang gần watermark.
- Node đang quá tải hoặc merge backlog lớn.
- Không có thời gian bảo trì hoặc khả năng theo dõi.
- Muốn xóa một vài document cụ thể.

Nếu search chậm, hãy kiểm tra query profile, shard count, cache, mapping, segment stats và workload trước khi quyết định force merge.

### 4.3. Mục tiêu sau rollover

Với time-based index, một vòng đời thường gặp:

1. Hot index nhận write.
2. Index đạt ngưỡng tuổi/kích thước và rollover.
3. Index cũ trở thành read-only.
4. Index cũ được force merge ở warm tier.
5. Index được migrate sang phần cứng phù hợp với nhu cầu đọc.
6. Index hết retention thì bị xóa.

Rollover tạo index mới làm write target; nó không tự động force merge index cũ trừ khi lifecycle policy có action tương ứng.

### 4.4. Force merge không đảm bảo search nhanh hơn

Giảm segment count có thể giảm một số overhead và giúp Lucene dùng cấu trúc hiệu quả hơn. Tuy nhiên, kết quả còn phụ thuộc:

- Query pattern.
- Số shard và segment trước/sau.
- Kích thước từng segment.
- Cache warmth.
- Filesystem/page cache.
- Disk type và I/O throughput.
- Số document và deleted docs.
- Vector fields và graph structures.
- Concurrency của search.

Đo latency trước và sau trên cùng query set. Không suy luận rằng một segment trên shard luôn nhanh hơn mọi cấu hình nhiều segment.

## 5. Tham số của Force Merge API

Endpoint:

~~~http
POST /<index>/_forcemerge
~~~

Có thể nhắm một index, nhiều index, alias hoặc data stream. Với data stream, thao tác áp dụng trên backing indices được target. Cần xác định chính xác index nào còn nhận write trước khi gửi request.

### 5.1. max_num_segments

max_num_segments đặt số segment tối đa mà mỗi shard được yêu cầu merge tới.

Ví dụ:

~~~http
POST logs-archive-000123/_forcemerge?max_num_segments=1
~~~

Ý nghĩa:

- 1: yêu cầu mỗi shard được merge xuống một segment.
- 2 hoặc số lớn hơn: cho phép giữ lại nhiều segment hơn.
- Không truyền tham số: Elasticsearch chọn mức merge động.

max_num_segments=1 là thao tác nặng nhất trong các trường hợp phổ biến vì có thể phải viết lại phần lớn dữ liệu shard thành một segment. Dùng khi index thực sự read-only và đã có resource budget phù hợp.

Force merge là best effort ở cấp shard. Ví dụ shard đang relocating có thể không được merge trong lần gọi đó. Hãy đọc response và kiểm tra segment stats sau khi task hoàn tất.

### 5.2. only_expunge_deletes

Tham số only_expunge_deletes=true yêu cầu chỉ merge các segment có document đã bị xóa để giải phóng phần dữ liệu đó.

~~~http
POST logs-archive-000123/_forcemerge?only_expunge_deletes=true
~~~

Nó phù hợp khi mục tiêu là expunge deleted documents trong các segment có delete. Nó không có nghĩa là merge toàn bộ shard về một segment.

Phân biệt:

| Tham số | Mục tiêu |
|---|---|
| max_num_segments=1 | Giảm số segment tới một segment tối đa mỗi shard |
| only_expunge_deletes=true | Chỉ tập trung merge segment có deleted documents |

Không dùng hai tham số như thể chúng đồng nghĩa. Chọn theo mục tiêu maintenance.

### 5.3. flush

Force Merge API có tham số flush, mặc định true, để flush index sau khi thao tác merge hoàn tất. Đây là hành vi đi kèm API; không nên dùng force merge chỉ để thay thế thao tác flush riêng.

### 5.4. wait_for_completion

Mặc định wait_for_completion=true. Request chờ tới khi merge hoàn tất trước khi trả response.

Nếu dùng wait_for_completion=false:

- Elasticsearch thực hiện preflight checks.
- Tác vụ được khởi chạy ở background.
- Response trả task ID.
- Có thể theo dõi task qua Tasks API.
- Force merge task không thể cancel.
- Elasticsearch tạo task record tại _tasks/<task_id>; sau khi hoàn tất và không cần tra cứu nữa, có thể xóa task record để thu hồi phần lưu trữ metadata.

Ví dụ:

~~~http
POST logs-archive-000123/_forcemerge?max_num_segments=1&wait_for_completion=false
~~~

Response minh họa:

~~~json
{
  "task": "node-1:123456"
}
~~~

Theo dõi:

~~~http
GET _tasks/node-1:123456
~~~

Task API trả trạng thái completed/running và thông tin kết quả khi có. Force merge task không cancel được; đừng gửi _tasks/_cancel với kỳ vọng dừng merge. Sau khi task hoàn tất và đã ghi nhận kết quả:

~~~http
DELETE _tasks/node-1:123456
~~~

Chỉ xóa task record sau khi đã kiểm tra trạng thái và lưu thông tin cần thiết cho audit.

## 6. Rủi ro lớn nhất: force merge index vẫn nhận write

### 6.1. Segment rất lớn

Force merge có thể tạo segment rất lớn, có thể vượt 5 GB. Các segment vượt giới hạn này không đủ điều kiện cho regular background merge trong cùng cách các segment nhỏ được xử lý.

Khi document trong segment lớn bị update hoặc delete:

- Phiên bản cũ được đánh dấu soft-deleted/tombstone.
- Phiên bản mới được ghi vào segment khác nếu là update.
- Segment lớn cũ không được regular merge xử lý để expunge soft deletes theo cách thông thường.
- Deleted documents có thể tích lũy.
- Disk usage có thể tăng.
- Search performance có thể giảm.

Đây là lý do Elasticsearch khuyến nghị force merge chỉ trên index read-only.

### 6.2. Snapshot có thể tốn kém hơn

Snapshot của Elasticsearch tái sử dụng segment files chưa thay đổi giữa các snapshot. Force merge viết lại segment thành các file mới; những file mới này cần được snapshot chuyển lên repository.

Nếu force merge một index đang tiếp tục thay đổi, các lần merge tiếp theo có thể tạo nhiều file segment mới, khiến snapshot phải truyền thêm dữ liệu và tốn storage hơn. Tránh lặp force merge trên index có write workload.

### 6.3. Disk tạm thời có thể tăng rất cao

Khi force merge về một segment, Elasticsearch có thể cần free disk space tạm thời lên tới khoảng ba lần kích thước shard đang merge để viết lại segment mới trong khi segment cũ vẫn tồn tại.

Ví dụ:

| Kích thước shard | Free disk tạm thời cần dự trù minh họa |
|---:|---:|
| 20 GB | Có thể tới khoảng 60 GB |
| 100 GB | Có thể tới khoảng 300 GB |
| 500 GB | Có thể tới khoảng 1.5 TB |

Đây là mức dự trù theo cảnh báo API, không phải công thức dự báo chính xác cho mọi shard. Nhu cầu thực tế phụ thuộc segment layout, deletes, merge plan và các hoạt động đồng thời.

Không bắt đầu force merge nếu node hosting shard không có đủ headroom. Merge đã chạy có thể tiếp tục ngay cả khi disk watermark bị vượt trong lúc thực thi.

### 6.4. CPU và disk I/O

Force merge đọc các segment cũ, ghi segment mới và cập nhật cấu trúc index. Nó có thể cạnh tranh với:

- Search request.
- Bulk indexing.
- Background merge khác.
- Snapshot/restore.
- Recovery và shard relocation.
- Vector graph construction/rewrite.

Force merge có thread pool riêng; khả năng chạy song song bị giới hạn theo cấu hình node và phiên bản. Không tăng thread pool chỉ để làm maintenance hoàn thành nhanh hơn khi chưa benchmark, vì có thể tạo cascading resource pressure.

### 6.5. Vector graph cũng có chi phí

Nếu index chứa dense_vector được index bằng HNSW, segment merge có thể phải xây lại các cấu trúc vector graph cho segment mới. Với vector dimensions lớn và corpus lớn, merge có thể tiêu tốn đáng kể CPU và memory.

Theo dõi cả heap, native/off-heap usage, page cache và disk throughput. Không đánh giá force merge chỉ qua segment count khi index có vector fields.

## 7. Chuẩn bị index read-only trước khi merge

### 7.1. Rollover trước

Nếu index là write index của alias hoặc data stream, hãy rollover để chuyển write target sang index mới. Xác minh alias/data stream write index đã chuyển đúng trước khi khóa index cũ.

Ví dụ với write alias:

~~~http
POST orders-write/_rollover
Content-Type: application/json

{
  "conditions": {
    "max_age": "7d",
    "max_primary_shard_size": "50gb"
  }
}
~~~

Sau rollover, xác định index cũ và index mới bằng alias/rollover response hoặc resolve index API. Không đoán tên backing index.

### 7.2. Chặn write

Elasticsearch có index block để ngăn write. Có thể dùng Add Index Block API:

~~~http
PUT orders-2026.11.01/_block/write
~~~

Block write chỉ chặn data write operations; metadata vẫn có thể được thay đổi. API này đợi các shard xác nhận block, giúp bảo đảm các write đang chạy đã được xử lý trước khi block được xác nhận thành công.

Có thể dùng setting index.blocks.write=true, nhưng Add Index Block API có semantics đồng bộ rõ ràng hơn cho maintenance. Chỉ áp dụng trên index đã được xác nhận không còn là write target.

### 7.3. Xác minh write block

Đọc settings:

~~~http
GET orders-2026.11.01/_settings?filter_path=*.settings.index.blocks
~~~

Kiểm tra alias/data stream:

~~~http
GET _cat/aliases/orders-write?v
~~~

Đối với data stream:

~~~http
GET _data_stream/orders-events
~~~

Đảm bảo index cũ không còn được ứng dụng ghi trực tiếp và không còn là write index.

### 7.4. Mở lại write khi cần

Nếu cần rollback maintenance và index phải nhận write trở lại, bỏ write block:

~~~http
PUT orders-2026.11.01/_settings
Content-Type: application/json

{
  "index": {
    "blocks": {
      "write": false
    }
  }
}
~~~

Chỉ bỏ block sau khi xác nhận index đó được phép nhận write và alias/write routing đã đúng. Với backing index cũ của data stream, thường không nên đưa nó trở lại làm write index; hãy dùng rollover/write index hiện tại.

## 8. Kiểm tra segment trước và sau force merge

### 8.1. CAT segments

Để kiểm tra nhanh bằng Kibana Console hoặc terminal:

~~~http
GET _cat/segments/orders-2026.11.01?v=true&h=index,shard,prirep,segment,docs.count,docs.deleted,size
~~~

Các cột quan trọng:

- index: tên index.
- shard: shard ID.
- prirep: primary hoặc replica.
- segment: segment name.
- docs.count: số document sống được Lucene ghi nhận, không gồm deleted docs.
- docs.deleted: số deleted docs được ghi nhận.
- size: kích thước segment.

CAT APIs dành cho người vận hành đọc trong terminal/Kibana, không phải contract ổn định cho ứng dụng.

### 8.2. Index Segments API

Dùng API JSON cho automation:

~~~http
GET orders-2026.11.01/_segments
~~~

Response có số committed/search segments theo shard và metadata của từng segment như size_in_bytes, num_docs, deleted_docs, generation, committed và search.

Dùng _segments để:

- So sánh số segment trước/sau.
- Xác định shard còn nhiều segment.
- Kiểm tra deleted_docs.
- Theo dõi shard đang relocating.
- Xác nhận force merge đã có hiệu lực.

### 8.3. Index Stats

Có thể kiểm tra thống kê segment và store:

~~~http
GET orders-2026.11.01/_stats?level=shards&filter_path=indices.*.primaries.segments,indices.*.total.segments,indices.*.primaries.store,indices.*.total.store
~~~

Phân biệt primary stats với total stats:

- primaries: chỉ tính primary shards.
- total: tổng primary và replica shards.

Khi so sánh disk usage, cần biết đang đọc primary hay total để tránh cộng replica hai lần.

### 8.4. So sánh trước/sau

Ghi nhận cùng các thông tin trước và sau:

| Chỉ số | Trước merge | Sau merge |
|---|---:|---:|
| Segment count theo shard | Ghi lại | Ghi lại |
| Deleted docs | Ghi lại | Ghi lại |
| Store size | Ghi lại | Ghi lại |
| Search p50/p95/p99 | Đo | Đo |
| CPU và disk I/O | Đo | Đo |
| Snapshot duration/bytes | Ghi lại | Ghi lại |
| Vector search recall/latency nếu có | Đo | Đo |

Không chỉ nhìn segment count. Force merge có thể giảm số segment nhưng không cải thiện query latency nếu bottleneck nằm ở query design, shard fan-out hoặc disk.

## 9. Chạy Force Merge API

### 9.1. Merge về một segment

~~~http
POST orders-2026.11.01/_forcemerge?max_num_segments=1
~~~

API chờ đến khi hoàn tất nếu không truyền wait_for_completion=false. Response có thông tin shard success/failure. Đọc response và xác minh số shard thành công, thất bại.

### 9.2. Merge bất đồng bộ

~~~http
POST orders-2026.11.01/_forcemerge?max_num_segments=1&wait_for_completion=false
~~~

Theo dõi task ID từ response:

~~~http
GET _tasks/<node_id>:<task_number>
~~~

Không thể cancel force merge task. Nếu request client timeout hoặc mất kết nối, task có thể vẫn tiếp tục chạy ở background. Không gửi request force merge trùng lặp để "thử lại" khi chưa kiểm tra task đang chạy.

Sau khi task hoàn tất, xóa task record nếu không còn cần giữ:

~~~http
DELETE _tasks/<node_id>:<task_number>
~~~

### 9.3. Chỉ expunge deleted documents

~~~http
POST orders-2026.11.01/_forcemerge?only_expunge_deletes=true
~~~

Dùng khi mục tiêu là xử lý các segment có deleted documents. Kiểm tra deleted_docs trước/sau để xác minh kết quả. Không kỳ vọng API này đưa mọi shard về một segment.

### 9.4. Target nhiều index

API có thể nhận nhiều index:

~~~http
POST orders-2026.10.01,orders-2026.10.02,orders-2026.10.03/_forcemerge?max_num_segments=1&wait_for_completion=false
~~~

Mỗi shard được xử lý riêng. Chạy nhiều index cùng lúc làm tăng số merge đồng thời và disk pressure trên node chứa shard. Với nhiều index lớn, nên chia batch theo dung lượng và node placement, rồi quan sát task/resource trước khi tiếp tục.

Tránh dùng wildcard rộng như _all hoặc * nếu chưa xác định chính xác phạm vi. Force merge toàn cluster có thể tạo workload rất lớn.

## 10. ILM: tự động force merge sau rollover

### 10.1. ILM lifecycle

Index Lifecycle Management (ILM) quản lý index qua các phase như hot, warm, cold, frozen và delete. Force merge action được hỗ trợ trong hot và warm phase; force merge ở hot phase yêu cầu policy có rollover action.

Warm phase thường phù hợp hơn cho force merge vì index đã ngừng nhận write và có thể chuyển sang tier phù hợp với workload đọc.

### 10.2. Ví dụ ILM policy

~~~http
PUT _ilm/policy/logs-archive-force-merge-v1
Content-Type: application/json

{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "50gb",
            "max_age": "7d"
          }
        }
      },
      "warm": {
        "min_age": "0ms",
        "actions": {
          "readonly": {},
          "forcemerge": {
            "max_num_segments": 1
          }
        }
      },
      "delete": {
        "min_age": "30d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
~~~

Policy minh họa:

1. Hot index nhận write.
2. Khi đạt điều kiện rollover, index mới được tạo làm write target.
3. Index cũ đi vào warm phase.
4. ILM đặt read-only.
5. ILM force merge shard tới tối đa một segment.
6. Khi hết retention, index bị xóa.

Cần cấu hình index template/rollover alias hoặc data stream phù hợp để policy được gắn đúng index. Kiểm tra policy bằng Explain API và theo dõi ILM execution.

### 10.3. Force merge action trong ILM là best effort

Force merge trong ILM không đảm bảo mọi shard đều được merge nếu shard đang relocating hoặc có vấn đề allocation. Theo dõi ILM explain output và shard state để biết action có hoàn tất hay không.

Không thay đổi min_age hàng loạt khiến nhiều index cùng đủ điều kiện force merge ngay lập tức. Nếu quá nhiều index bắt đầu merge cùng lúc, cluster có thể bị quá tải.

### 10.4. Chọn hot hay warm tier

- Hot tier: phần cứng nhanh, merge có thể hoàn tất nhanh hơn nhưng cạnh tranh với ingest.
- Warm tier: index ít thay đổi, merge ít ảnh hưởng ingest; phần cứng có thể chậm hơn.
- Searchable snapshot: ILM có thể cần force merge ở phase trước khi mount snapshot để đạt hiệu năng phù hợp.

Chọn tier theo SLA search, disk capacity và chi phí vận hành.

### 10.5. index_codec best_compression

ILM force merge action có tùy chọn index_codec=best_compression. Codec này dùng compression ratio cao hơn nhưng stored fields retrieval có thể chậm hơn. ILM đóng rồi mở lại index trước khi force merge với codec này, nên index tạm thời không khả dụng cho read/write.

Chỉ dùng khi lợi ích tiết kiệm storage đáng giá trade-off availability và fetch latency. Kiểm tra maintenance window và query workload trước khi bật.

## 11. Force merge với data streams và time-based indices

### 11.1. Data stream backing indices

Data stream có một write index hiện tại và các backing indices cũ sau rollover. Force merge phù hợp với backing indices cũ đã ngừng nhận write.

Ví dụ liệt kê backing indices:

~~~http
GET _data_stream/logs-app
~~~

Sau khi xác định backing index cũ, có thể target index cụ thể:

~~~http
POST .ds-logs-app-prod-2026.11.01-000001/_forcemerge?max_num_segments=1
~~~

Tên ví dụ chỉ minh họa. Luôn lấy tên backing index thật từ response _data_stream hoặc API tương ứng.

### 11.2. Không merge write index đang hoạt động

Data stream name đại diện cho toàn bộ stream. Nếu gửi force merge tới tên data stream, request có thể target nhiều backing indices, bao gồm index hiện tại tùy cách resolve. Hãy xác định phạm vi trước khi gọi.

ILM là cách phù hợp để tự động chọn backing indices theo lifecycle. Nếu chạy thủ công, target backing index cũ bằng tên cụ thể.

### 11.3. Time-based indices

Log, metric và event index thường được chia theo ngày/tuần/tháng. Sau khi rollover, index cũ ít hoặc không còn write, phù hợp cho force merge.

Không cần force merge mọi index ngay sau rollover nếu:

- Index nhỏ và ít segment.
- Search workload không bị ảnh hưởng.
- Disk headroom không đủ.
- Merge backlog đang cao.
- Index sắp hết retention và bị xóa sớm.

Tính chi phí maintenance so với thời gian index còn được giữ.

## 12. Force merge và snapshot lifecycle

### 12.1. Snapshot trước maintenance

Trước thao tác maintenance lớn, xác nhận snapshot policy và khả năng restore. Force merge không phải thao tác xóa document về mặt logic, nhưng nó có thể viết lại cấu trúc segment và gây áp lực storage.

Nếu dữ liệu quan trọng, có snapshot gần thời điểm bảo trì theo quy trình backup hiện có. Đừng xem snapshot là cách bù đắp cho việc chạy force merge sai phạm vi hoặc thiếu disk.

### 12.2. Tác động tới incremental snapshots

Snapshot tái sử dụng segment files đã có trong repository nếu chúng không thay đổi. Force merge tạo segment files mới; snapshot tiếp theo phải truyền các file mới đó.

Khi force merge lặp lại trên index đang ghi, snapshot có thể mất lợi ích incremental và tốn thêm thời gian/storage. Đây là một lý do khác để chỉ force merge index read-only.

### 12.3. Xác minh snapshot sau merge

Theo dõi:

- Snapshot duration.
- Bytes uploaded.
- Số file mới.
- Snapshot failures.
- Repository capacity.
- Restore time nếu có thể kiểm thử.

Đừng chỉ quan sát tổng index store size. Snapshot repository và disk của node có lifecycle khác nhau.

## 13. Performance planning và giới hạn tài nguyên

### 13.1. Disk headroom

Trước force merge, ước lượng:

- Store size theo primary shard.
- Disk free trên node đang chứa shard.
- Các merge khác đang chạy.
- Recovery/relocation có thể chuyển shard trong thời gian merge.
- Disk watermark của cluster.
- Dung lượng snapshot repository nếu snapshot song song.

Với max_num_segments=1, dự trù worst-case temporary storage có thể lên tới khoảng ba lần shard size. Đừng bắt đầu nếu disk free chỉ vừa bằng kích thước index hiện tại.

### 13.2. CPU và I/O

Force merge đọc/ghi lượng dữ liệu lớn. Theo dõi:

- CPU usage.
- Disk read/write throughput.
- I/O latency.
- Search latency.
- Indexing latency ở các index khác.
- Merge/force_merge task backlog.
- Thread pool rejections nếu có.

### 13.3. Không chạy hàng loạt theo wildcard

Không dùng một request wildcard rộng trên hàng trăm index chỉ để tiết kiệm thao tác. Điều đó có thể tạo nhiều shard merge task trên cùng node.

Thay vào đó:

1. Nhóm index theo kích thước.
2. Nhóm theo tier/node placement.
3. Chạy một batch nhỏ.
4. Theo dõi resource.
5. Chỉ mở rộng khi cluster ổn định.

### 13.4. Force merge thread pool

Force merge sử dụng thread pool riêng. Mức song song bị giới hạn để tránh tất cả shard cùng tiêu thụ tài nguyên. Giá trị mặc định và hành vi có thể khác theo phiên bản Elasticsearch.

Không chỉnh thread pool như bước tuning đầu tiên. Nếu queue backlog kéo dài, xác định nguyên nhân disk/CPU và số lượng tác vụ trước; tăng concurrency có thể làm node thiếu disk hoặc memory nhanh hơn.

### 13.5. Segment merge và HNSW memory

Index có vector fields có thể cần xây lại vector graph khi segment merge. Theo dõi memory usage và disk I/O khi merge vector-heavy indices. Nếu node từng gặp memory pressure khi merge HNSW graph, cân nhắc giảm concurrency hoặc điều chỉnh workload theo hướng dẫn merge resource settings của phiên bản.

## 14. REST lab: force merge trên index archive

Lab tạo index riêng, ghi dữ liệu mẫu, kiểm tra segments, khóa write, force merge và mở lại write block. Dùng cluster thử nghiệm hoặc index lab mới; không áp dụng trên index nghiệp vụ.

### 14.1. Chuẩn bị

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_force_merge_007"
~~~

Các giá trị là placeholder. Không commit API key hoặc đưa secret vào URL/log. Nếu index cùng tên đã tồn tại, chọn tên lab khác.

### 14.2. Tạo index lab

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "refresh_interval": "1s"
    },
    "mappings": {
      "properties": {
        "event_id": { "type": "keyword" },
        "category": { "type": "keyword" },
        "message": { "type": "text" },
        "event_time": { "type": "date" },
        "sequence": { "type": "long" }
      }
    }
  }'
~~~

Replica bằng 0 chỉ để lab một node dễ chạy. Production cần replica theo yêu cầu availability.

### 14.3. Ghi nhiều batch nhỏ

~~~bash
for batch in 1 2 3 4 5
do
  curl --fail-with-body --silent --show-error \
    -X POST "$ES_URL/$INDEX/_bulk?refresh=true" \
    -H "Authorization: ApiKey $ES_API_KEY" \
    -H "Content-Type: application/x-ndjson" \
    --data-binary @- <<NDJSON
{"index":{"_id":"event-$batch-1"}}
{"event_id":"event-$batch-1","category":"application","message":"service started batch $batch","event_time":"2026-11-01T10:00:00Z","sequence":$batch}
{"index":{"_id":"event-$batch-2"}}
{"event_id":"event-$batch-2","category":"security","message":"authentication event batch $batch","event_time":"2026-11-01T10:01:00Z","sequence":$((batch+10))}
NDJSON
done
~~~

Nhiều refresh nhỏ tạo cơ hội sinh nhiều segment trong lab. Số segment thực tế tùy lịch refresh/merge, vì vậy không giả định chính xác số segment trước khi kiểm tra.

### 14.4. Xem segment trước merge

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_cat/segments/$INDEX?v=true&h=index,shard,prirep,segment,docs.count,docs.deleted,size" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Đọc chi tiết JSON:

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_segments?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Ghi lại num_search_segments, num_committed_segments, segment sizes và deleted_docs.

### 14.5. Tạo deleted documents

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX/_doc/event-1-1" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Có thể update một document để tạo phiên bản mới:

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/event-2-1?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "event_id": "event-2-1",
    "category": "application",
    "message": "service restarted",
    "event_time": "2026-11-01T11:00:00Z",
    "sequence": 200
  }'
~~~

Kiểm tra docs.deleted trước khi force merge. Lucene có thể thể hiện số deleted docs khác với số thao tác delete/update đã gửi vì refresh và merge timing.

### 14.6. Chặn write

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_block/write" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Chờ response acknowledged và shards_acknowledged. Khi write block được xác nhận, các write đang chạy đã được xử lý theo semantics của API.

Kiểm tra settings:

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_settings?filter_path=*.settings.index.blocks" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

### 14.7. Chạy force merge bất đồng bộ

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_forcemerge?max_num_segments=1&wait_for_completion=false" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Lưu task ID từ response. Theo dõi:

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_tasks/YOUR_NODE_ID:YOUR_TASK_NUMBER" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Thay placeholder bằng task ID thực tế. Không thể cancel force merge task. Đợi task hoàn tất rồi mới tiếp tục.

### 14.8. Kiểm tra segment sau merge

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_segments?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Với shard lab không relocating và merge thành công, kỳ vọng segment count giảm đáng kể, có thể còn một segment. Kiểm tra shard failure và response của task thay vì chỉ dựa vào số segment.

### 14.9. Xóa task record sau khi hoàn tất

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/_tasks/YOUR_NODE_ID:YOUR_TASK_NUMBER" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Chỉ chạy sau khi task đã hoàn tất và thông tin kết quả cần thiết đã được lưu.

### 14.10. Mở write block

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_settings" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "index": {
      "blocks": {
        "write": false
      }
    }
  }'
~~~

Trong lab, bỏ block để có thể tiếp tục thử ghi. Trong production, chỉ mở lại write nếu index được phép nhận write và routing/alias đã được xác nhận.

### 14.11. Thử only_expunge_deletes

Trên một index lab khác có deleted documents, có thể thử:

~~~http
POST lab_force_merge_deletes_007/_forcemerge?only_expunge_deletes=true
~~~

So sánh docs.deleted và segment count trước/sau. Không kỳ vọng số segment về một.

### 14.12. Dọn index lab

Chỉ xóa index do bạn tạo và không còn cần:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Lệnh này xóa toàn bộ index lab. Không chạy trên index nghiệp vụ hoặc index dùng chung.

## 15. Tích hợp Java và Spring Data Elasticsearch

### 15.1. Elasticsearch Java API Client

Force merge có API client tương ứng. Ví dụ đồng bộ:

~~~java
ForceMergeResponse response = client.indices().forcemerge(f -> f
    .index("orders-2026.11.01")
    .maxNumSegments(1)
    .waitForCompletion(true)
);
~~~

Ví dụ bất đồng bộ:

~~~java
ForceMergeResponse response = client.indices().forcemerge(f -> f
    .index("orders-2026.11.01")
    .maxNumSegments(1)
    .waitForCompletion(false)
);

String taskId = response.task();
~~~

Tên builder và kiểu response phụ thuộc version Java API Client. Kiểm tra generated client đang dùng. Không coi request trả task ID là merge đã hoàn tất.

### 15.2. Điều phối maintenance trong ứng dụng

Một service maintenance có thể:

1. Xác minh index không còn là write index.
2. Xác minh index block đã được bật.
3. Kiểm tra disk headroom và cluster health.
4. Đọc segment stats trước merge.
5. Gửi force merge async.
6. Poll task status theo interval có giới hạn.
7. Đọc segment stats sau merge.
8. Ghi audit kết quả và lỗi.
9. Chỉ mở write block khi policy cho phép.

Không để một API public tùy ý gọi force merge trên index bất kỳ. Đây là thao tác maintenance cần role và giới hạn riêng.

### 15.3. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp repository và ElasticsearchOperations cho thao tác document. Force merge là Index Management API; tùy version Spring Data, có thể dùng Elasticsearch Java API Client được cấu hình cùng application.

Nếu abstraction hiện có không expose force merge, gọi client chuyên trách qua maintenance service. Tránh thực thi force merge trong request path của người dùng cuối.

### 15.4. Error handling

Ứng dụng cần phân biệt:

- Index không tồn tại hoặc đã đóng.
- Không đủ quyền maintenance.
- Index đang bị block/read-only ngoài dự kiến.
- Shard unavailable hoặc relocating.
- Disk watermark/resource pressure.
- Force merge task đang chạy.
- Task hoàn tất nhưng có shard failure.
- Client timeout trong khi task vẫn chạy.

Nếu client timeout, tra task/status trước khi gửi lại. Force merge task không thể cancel; retry mù quáng có thể làm maintenance khó kiểm soát.

## 16. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Force merge làm indexing chậm | Index vẫn nhận write hoặc merge cạnh tranh CPU/I/O | Rollover, read-only và chuyển maintenance sang warm tier |
| Disk tăng mạnh khi merge | Segment mới được viết trong khi segment cũ còn tồn tại | Dự trù temporary disk, theo dõi watermark |
| Search tệ hơn sau force merge | Segment quá lớn, soft deletes tích lũy hoặc cache behavior thay đổi | Kiểm tra write sau merge, deleted_docs và query latency |
| Deleted docs tăng sau force merge | Index vẫn bị update/delete và segment lớn không regular-merge được | Dừng write vào index cũ; rollover sang index mới |
| Snapshot tăng dung lượng | Force merge viết lại segment files | Tránh merge lặp trên index đang ghi |
| Task không thấy hoàn tất | Đang kiểm tra sai task ID hoặc task chạy lâu | GET đúng _tasks/<task_id> |
| Muốn cancel nhưng không được | Force merge task không cancellable | Đánh giá trước khi chạy; để task hoàn tất |
| Segment count không về 1 | Shard relocating, shard failure hoặc best-effort behavior | Kiểm tra task response và shard state |
| only_expunge_deletes không giảm segment nhiều | Chỉ merge segment có deleted docs | Dùng max_num_segments nếu mục tiêu là giảm segment toàn shard |
| Chạy data stream force merge ảnh hưởng write index | Target quá rộng | Target backing index cũ cụ thể hoặc dùng ILM |
| ILM force merge backlog | Nhiều index cùng vào phase hoặc thread pool/resource giới hạn | Điều chỉnh rollout/phase timing và theo dõi queue |
| Vector index merge memory cao | HNSW graph phải được xây lại | Giảm concurrency, kiểm tra merge memory và page cache |
| Merge request treo đồng bộ | Client đang chờ merge hoàn tất | Dùng wait_for_completion=false và theo dõi task |
| Write block không bật được | Index state/permissions hoặc shard acknowledgement có vấn đề | Kiểm tra response, cluster health và quyền |
| Index vẫn nhận write sau maintenance | Chưa block đúng index hoặc alias trỏ tới index khác | Kiểm tra alias/data stream write target và index settings |

### 16.1. Trình tự chẩn đoán

1. Xác định chính xác index và shard cần merge.
2. Kiểm tra index còn là write target không.
3. Kiểm tra write block và alias/data stream routing.
4. Đọc segment stats, deleted docs và store size.
5. Kiểm tra disk free và disk watermarks trên node hosting shard.
6. Kiểm tra merge/force_merge task đang chạy.
7. Chạy force merge async trên phạm vi nhỏ.
8. Đọc task result và shard failures.
9. Đọc lại _segments để xác nhận.
10. Đo search latency và snapshot cost sau maintenance.
11. Nếu có write sau merge, đánh giá soft-delete accumulation.
12. Không retry force merge khi task trước vẫn đang chạy.

## 17. Checklist trước khi force merge

- [ ] Đã xác định đúng index cụ thể.
- [ ] Index đã rollover nếu trước đây là write index.
- [ ] Alias/data stream write target đã chuyển sang index mới.
- [ ] Index cũ không còn nhận write.
- [ ] Đã bật write block và xác nhận block thành công.
- [ ] Đã đọc segment count và deleted_docs trước merge.
- [ ] Đã kiểm tra primary shard size và replica placement.
- [ ] Node hosting shard có disk headroom đủ lớn.
- [ ] Đã dự trù temporary disk có thể tới khoảng 3 lần shard size khi merge về một segment.
- [ ] CPU, disk I/O và search SLO có maintenance budget.
- [ ] Snapshot policy và khả năng restore đã được kiểm tra.
- [ ] Đã chọn max_num_segments hoặc only_expunge_deletes theo mục tiêu.
- [ ] Không target wildcard hoặc data stream write index ngoài ý muốn.
- [ ] Đã chọn wait_for_completion phù hợp.
- [ ] Đã biết force merge task không thể cancel.
- [ ] Có task ID và quy trình theo dõi.
- [ ] Đã kiểm tra shard failures sau khi task hoàn tất.
- [ ] Đã so sánh segment stats trước/sau.
- [ ] Đã đo search latency sau merge.
- [ ] Index không bị mở write lại ngoài kế hoạch.
- [ ] ILM policy không kích hoạt nhiều force merge đồng thời.
- [ ] Với dense_vector/HNSW, đã tính chi phí memory và graph rebuild.
- [ ] Không chạy force merge định kỳ trên index đang nhận update/delete.

## 18. Bài tập tự kiểm tra

1. Segment của Lucene là gì và vì sao segment bất biến?
2. Background merge khác force merge như thế nào?
3. Force merge khác refresh, flush và shrink ở mục tiêu nào?
4. Vì sao force merge phù hợp với index sau rollover?
5. max_num_segments=1 yêu cầu điều gì?
6. only_expunge_deletes khác max_num_segments ra sao?
7. Vì sao Elasticsearch khuyến nghị force merge chỉ trên read-only index?
8. Segment lớn hơn 5 GB gây rủi ro gì với soft deletes?
9. Vì sao tiếp tục update/delete có thể làm disk usage tăng sau force merge?
10. Vì sao snapshot có thể tốn hơn sau khi segment bị viết lại?
11. Tại sao cần dự trù disk tạm thời lên tới khoảng ba lần shard size?
12. wait_for_completion=false trả về gì?
13. Có thể cancel force merge task không?
14. Vì sao không nên retry khi task cũ vẫn chạy?
15. Làm sao dùng write block để ngăn write trong maintenance?
16. CAT segments và _segments API khác nhau về mục đích sử dụng?
17. Force merge có đảm bảo mọi shard thành một segment không?
18. ILM warm phase có thể tự động force merge thế nào?
19. Vì sao không nên force merge hàng loạt theo wildcard?
20. Vector HNSW graph có thể làm merge memory tăng như thế nào?
21. Thiết kế rollout cho một data stream có backing index cũ.
22. Xây dashboard theo dõi force merge task, segment count và disk headroom.
23. Khi nào nên chọn only_expunge_deletes thay vì max_num_segments=1?
24. Thiết kế rollback nếu write block bị bật trên nhầm index.

## 19. Tài liệu tham khảo chính thức

- [Elasticsearch — Force merge API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-forcemerge): max_num_segments, only_expunge_deletes, flush, wait_for_completion, task và giới hạn tài nguyên.
- [Elasticsearch — Force merge ILM action](https://www.elastic.co/docs/reference/elasticsearch/index-lifecycle-actions/ilm-forcemerge): force merge trong hot/warm phase, max_num_segments và performance considerations.
- [Elasticsearch — Index lifecycle management](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management): rollover, read-only, warm phase, force merge và delete lifecycle.
- [Elasticsearch — Index blocks](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-block): write block và read-only settings.
- [Elasticsearch — Add index block API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-add-block): khóa write và đợi shard xác nhận.
- [Elasticsearch — Get index segments API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-segments): segment count, size, deleted docs và shard state.
- [Elasticsearch — CAT segments API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-segments): kiểm tra segment trong terminal/Kibana.
- [Elasticsearch — Merge settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/merge): background merge, scheduler và segment behavior.
- [Elasticsearch — Merge resource limits](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/merge-settings): disk watermark, merge thread pool và memory limits.
- [Elasticsearch — Index operations reference](https://www.elastic.co/docs/manage-data/data-store/index-operations-reference): tổng quan force merge, refresh, flush và index operations.

**Ghi nhớ:** background merge là cơ chế tự động duy trì segment khi index còn hoạt động. Force merge là maintenance nặng, chỉ nên thực hiện sau rollover trên index read-only. max_num_segments điều khiển số segment mục tiêu; only_expunge_deletes tập trung vào segment có deleted docs. Hãy khóa write, kiểm tra disk headroom, theo dõi task và segment stats, rồi đo lại search/snapshot sau khi hoàn tất.

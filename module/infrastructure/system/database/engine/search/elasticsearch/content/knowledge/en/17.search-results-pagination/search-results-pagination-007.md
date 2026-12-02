# Scroll cho xử lý dữ liệu hàng loạt và tiêu chí lựa chọn

## 1. Mục tiêu và bối cảnh

Bài thuộc chương **Kết quả và phân trang** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Elasticsearch hỗ trợ tìm kiếm document, Query DSL, full-text relevance, aggregation và các API lấy kết quả theo trang. Khi cần đọc hàng trăm nghìn hoặc hàng triệu document để export, đồng bộ sang hệ thống khác, chạy batch hoặc xử lý dữ liệu nền, cách phân trang thông thường bằng `from`/`size` không còn phù hợp.

**Scroll API** giữ một search context để đọc tiếp các batch của cùng một lần tìm kiếm. Nó phù hợp với quy trình xử lý dữ liệu hàng loạt cần duyệt một tập kết quả lớn theo từng lô. Tuy nhiên, scroll giữ tài nguyên trên cluster và không phải lựa chọn mặc định cho phân trang tương tác của người dùng.

Sau bài học, bạn có thể:

1. Giải thích search context và cách Scroll API duy trì trạng thái giữa các batch.
2. Khởi tạo scroll, lấy batch tiếp theo, dùng scroll ID mới nhất và giải phóng context.
3. Chọn `size`, `scroll keep_alive` và sort phù hợp với workload.
4. Dùng `_doc` sort cho việc duyệt dữ liệu không cần xếp hạng relevance.
5. Chia một lần quét lớn thành nhiều slice để xử lý song song có kiểm soát.
6. Thiết kế export có retry, idempotency, checkpoint và xử lý lỗi từng batch.
7. Hiểu snapshot semantics: dữ liệu thay đổi sau khi scroll bắt đầu không tự xuất hiện trong cùng phiên.
8. So sánh scroll với `from/size`, `search_after` + Point in Time (PIT), `_reindex` và Bulk API.
9. Tích hợp scroll với Elasticsearch Java API Client và Spring Data Elasticsearch.
10. Theo dõi search context, tránh giữ tài nguyên quá lâu và chọn công cụ đúng theo mục tiêu.

> **Nguyên tắc:** Scroll dành cho việc đọc tuần tự một tập dữ liệu lớn theo batch. Với phân trang sâu cho người dùng hoặc luồng tìm kiếm cần sort ổn định, ưu tiên `PIT + search_after`. Nếu chỉ chuyển dữ liệu từ một Elasticsearch index sang index khác, cân nhắc `_reindex` trước khi tự viết pipeline scroll + bulk.

## 2. Vì sao không dùng from/size cho dữ liệu lớn?

Search API hỗ trợ phân trang bằng `from` và `size`:

~~~http
GET /catalog-export/_search
{
  "from": 0,
  "size": 20,
  "query": {
    "match_all": {}
  }
}
~~~

Trang tiếp theo có thể dùng `from: 20`, `size: 20`. Cách này đơn giản với giao diện tìm kiếm, nhưng khi trang càng sâu, mỗi shard phải giữ và xử lý nhiều hit hơn để coordinator chọn đúng đoạn cần trả về.

Ví dụ trang thứ 5.000 với 20 hit mỗi trang cần offset khoảng 99.980. Với nhiều shard và nhiều request đồng thời, chi phí bộ nhớ, CPU và sort có thể tăng đáng kể.

Elasticsearch thường giới hạn tổng `from + size` bằng `index.max_result_window`, mặc định phổ biến là 10.000. Tăng giới hạn này chỉ để cho phép offset sâu thường khiến chi phí tăng mạnh và không giải quyết được bản chất của bài toán.

### 2.1. Khi nào from/size vẫn phù hợp?

- Phân trang nông: trang đầu và một số trang kế tiếp.
- Người dùng cần nhảy tới trang cụ thể và tổng số trang có ý nghĩa.
- Kết quả nhỏ, query đơn giản và latency nằm trong SLO.
- Giao diện có giới hạn độ sâu phân trang.

Không nên biến giới hạn kết quả sâu thành một con số rất lớn chỉ để một endpoint có thể tải toàn bộ dữ liệu. Với export hoặc batch, hãy chọn API đọc tuần tự phù hợp.

## 3. Scroll API và search context

### 3.1. Search context là gì?

Khi bắt đầu một search request có tham số `scroll`, Elasticsearch tạo search context cho các shard liên quan. Context này giữ trạng thái cần thiết để các request tiếp theo đọc những batch kế tiếp của cùng một lần tìm kiếm.

Có thể hình dung:

~~~mermaid
flowchart TD
    START["Search ban đầu + scroll=1m"] --> CTX["Tạo search context trên shard"]
    CTX --> B1["Trả batch 1 + scroll_id"]
    B1 --> NEXT1["POST /_search/scroll"]
    NEXT1 --> B2["Trả batch 2 + scroll_id mới"]
    B2 --> NEXT2["POST /_search/scroll"]
    NEXT2 --> B3["Trả batch 3"]
    B3 --> END["Không còn hit"]
    END --> CLEAR["Clear scroll context"]
~~~

Scroll không chỉ là truyền offset lớn hơn qua mỗi request. Client dùng một scroll ID để yêu cầu Elasticsearch tiếp tục đọc trạng thái đã được giữ lại.

### 3.2. Snapshot semantics

Một scroll session duyệt dữ liệu theo trạng thái tìm kiếm tại thời điểm search context được tạo:

- Document được thêm sau khi scroll bắt đầu thường không xuất hiện trong session đó.
- Update sau thời điểm bắt đầu không làm session tự chuyển sang phiên bản mới; session có thể tiếp tục thấy trạng thái document theo snapshot cũ.
- Document bị xóa sau khi bắt đầu vẫn có thể xuất hiện trong kết quả của session.
- Muốn nhìn thấy thay đổi mới, hãy bắt đầu một search/scroll session khác.

Điều này hữu ích cho export cần một góc nhìn ổn định trong suốt quá trình đọc. Nhưng scroll không phải transaction database và không khóa writer. Nó cũng không tự đồng bộ những thay đổi phát sinh trong lúc batch đang chạy.

### 3.3. Scroll ID là token tiếp tục, không phải checkpoint bền vững

Scroll ID là giá trị opaque do Elasticsearch cấp. Client không nên giải mã, tự tạo hoặc suy luận vị trí từ nó.

Mỗi response scroll có thể trả một `_scroll_id` mới. Luôn dùng ID mới nhất cho request kế tiếp và cho thao tác clear. Không coi scroll ID là checkpoint có thể lưu lâu dài để khởi động lại job sau nhiều giờ/ngày hoặc sau khi cluster restart.

Nếu job cần phục hồi bền vững sau lỗi, hãy thiết kế checkpoint nghiệp vụ độc lập, chẳng hạn khóa sort ổn định và PIT + search_after, hoặc một chiến lược chia partition theo thời gian/ID. Với scroll, phương án đơn giản và an toàn thường là restart một partition có kiểm soát và ghi đích theo kiểu idempotent.

## 4. Khởi tạo scroll và đọc batch đầu tiên

### 4.1. Search request ban đầu

Ví dụ đọc toàn bộ document của index export theo batch 1.000:

~~~http
POST /catalog-export/_search?scroll=2m
{
  "size": 1000,
  "sort": ["_doc"],
  "track_total_hits": false,
  "query": {
    "match_all": {}
  }
}
~~~

Giải thích:

- `scroll=2m` yêu cầu search context được giữ trong hai phút kể từ request; các request scroll tiếp theo có thể gia hạn thời gian giữ context.
- `size: 1000` là số hit được yêu cầu cho mỗi batch search response, không phải tổng số document của cả job.
- `sort: ["_doc"]` dùng thứ tự nội bộ của Lucene để duyệt nhanh khi không cần relevance ordering.
- `track_total_hits: false` tránh đếm chính xác tổng hit nếu job chỉ cần đọc đến khi batch rỗng.
- `match_all` lấy toàn bộ document; production thường thêm query/filter để giới hạn đúng tập dữ liệu cần export.

Nếu cần xếp theo relevance, có thể dùng query scoring và sort mặc định theo score, nhưng việc này thường tốn công hơn. Với export không yêu cầu thứ tự nghiệp vụ, `_doc` là lựa chọn phù hợp.

### 4.2. Response ban đầu

Response minh họa:

~~~json
{
  "_scroll_id": "DXF1ZXJ5QW5kRmV0Y2gBAAAAAAAA...",
  "took": 18,
  "timed_out": false,
  "_shards": {
    "total": 3,
    "successful": 3,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "hits": [
      {
        "_index": "catalog-export",
        "_id": "P001",
        "_source": {
          "product_id": "P001",
          "name": "Tai nghe Bluetooth"
        },
        "sort": [123]
      }
    ]
  }
}
~~~

Scroll ID và các giá trị response trong ví dụ là minh họa. Số hit thực tế trong response tuân theo semantics của Search API và shard topology; không lấy số document của một ví dụ nhỏ làm quy tắc cho mọi cluster.

Response có `timed_out: true` hoặc `_shards.failed > 0` cần được xử lý như batch không hoàn chỉnh theo chính sách job; không âm thầm đánh dấu partition đã export xong.

## 5. Lấy batch tiếp theo

Dùng `_scroll_id` mới nhất trong response:

~~~http
POST /_search/scroll
{
  "scroll": "2m",
  "scroll_id": "DXF1ZXJ5QW5kRmV0Y2gBAAAAAAAA..."
}
~~~

Mỗi response trả về batch kế tiếp và có thể trả scroll ID mới. Quy trình:

1. Gửi search request ban đầu.
2. Lưu `_scroll_id` hiện tại.
3. Xử lý toàn bộ hit trong batch.
4. Gửi request scroll tiếp theo với ID mới nhất.
5. Cập nhật ID từ response mới.
6. Lặp đến khi `hits.hits` rỗng.
7. Clear scroll context trong `finally` hoặc khối cleanup tương đương.

**Không dừng chỉ vì batch có ít hit hơn `size`.** Phân bố shard và số document còn lại có thể khiến một batch ngắn hơn kích thước yêu cầu. Điều kiện kết thúc thông thường là response không còn hit.

### 5.1. Ví dụ chuỗi request

~~~text
Initial search:
  scroll=2m, size=1000
  -> hits batch 1, scroll_id=A

Scroll request:
  scroll=2m, scroll_id=A
  -> hits batch 2, scroll_id=B

Scroll request:
  scroll=2m, scroll_id=B
  -> hits batch 3, scroll_id=C

Scroll request:
  scroll=2m, scroll_id=C
  -> hits=[]

Clear:
  scroll_id=C
~~~

Ví dụ minh họa ID thay đổi. Client phải lấy ID thật từ từng response, không tự tăng hoặc tái sử dụng ID cũ khi response đã cấp ID mới.

## 6. Kết thúc và giải phóng scroll context

Scroll context giữ tài nguyên trên data node. Khi job hoàn thành, bị hủy hoặc gặp lỗi, hãy giải phóng context càng sớm càng tốt.

### 6.1. Clear một scroll context

~~~http
DELETE /_search/scroll
{
  "scroll_id": [
    "DXF1ZXJ5QW5kRmV0Y2gBAAAAAAAA..."
  ]
}
~~~

Có thể clear nhiều scroll ID trong một request theo API của phiên bản. Khi dùng slicing, mỗi slice có scroll ID riêng và cần được cleanup.

### 6.2. Không dựa vào timeout để thay cleanup

Nếu client không gửi request tiếp theo trong thời gian `scroll` đã đặt, context có thể hết hạn và Elasticsearch tự giải phóng nó. Tuy nhiên, không nên cố tình để hàng nghìn context tồn tại tới timeout:

- Tài nguyên giữ lại có thể làm tăng áp lực heap và file handles.
- Segment cũ có thể phải được giữ lại khi context còn tham chiếu.
- Quá nhiều context làm tăng chi phí quản lý search.
- Job lỗi giữa chừng có thể để lại context cho tới khi hết hạn.

Hãy dùng `try/finally`, shutdown hook hoặc cơ chế cleanup của scheduler/worker.

### 6.3. Theo dõi open search contexts

Có thể quan sát search context ở node:

~~~http
GET /_nodes/stats/indices/search
~~~

Kiểm tra trường thống kê `indices.search.open_contexts` trên các node. Theo dõi trước, trong và sau batch job để phát hiện context bị giữ quá lâu. Tên/định dạng trường metrics có thể khác theo phiên bản; dùng Node Stats API phù hợp cluster đang chạy.

## 7. Chọn scroll keep_alive và batch size

Hai tham số quan trọng là thời gian giữ context và số hit mỗi batch.

### 7.1. Keep alive không phải tổng thời lượng job

`scroll=2m` không có nghĩa toàn bộ job phải kết thúc trong hai phút. Nó đặt thời gian context được giữ sau một request; mỗi lần client gửi scroll tiếp theo với thời gian mới, context được gia hạn tương ứng.

Chọn keep alive đủ dài cho khoảng thời gian xử lý batch và gửi request tiếp theo:

- Nếu batch xử lý mất 5 giây, keep alive 1 phút có thể đủ.
- Nếu batch ghi sang hệ thống đích mất 90 giây, keep alive 1 phút có thể khiến context hết hạn.
- Nếu tăng keep alive lên quá dài, context có thể giữ tài nguyên không cần thiết khi worker bị treo.

Đo thời gian xử lý batch ở P95/P99 và thêm khoảng dự phòng hợp lý. Không chọn thời gian quá dài để che một pipeline bị nghẽn.

### 7.2. Batch size quá nhỏ

- Nhiều request round trip.
- Tăng overhead HTTP và điều phối.
- Throughput thấp nếu mỗi batch chỉ có ít document.
- Thời gian job tăng do chi phí cố định lặp lại.

### 7.3. Batch size quá lớn

- Response payload lớn, tăng memory phía client.
- Ghi sink có thể mất lâu, khiến scroll context hết hạn.
- Tăng heap/network pressure và GC.
- Retry một batch lớn có thể tốn kém.
- Một document lớn hoặc mapping phức tạp làm batch xử lý lâu hơn dự kiến.

### 7.4. Cách chọn batch size

Bắt đầu với giá trị vừa phải (ví dụ 500–1.000 hit mỗi batch trong lab), đo:

- Kích thước response theo byte.
- Thời gian lấy batch.
- Thời gian xử lý và ghi sink.
- Heap/memory phía worker.
- Network throughput.
- Search latency của cluster đang phục vụ người dùng.
- Bulk rejection và lỗi từ hệ thống đích.

Tăng hoặc giảm từng bước. Không có một batch size tối ưu cho mọi document: 1.000 document nhỏ có thể nhẹ hơn 100 document chứa payload lớn.

## 8. Dùng _doc sort khi không cần xếp hạng

Scroll thường được dùng để duyệt toàn bộ dữ liệu, không phải để trả kết quả theo relevance. Khi không cần thứ tự theo score, chỉ định:

~~~http
POST /catalog-export/_search?scroll=1m
{
  "size": 1000,
  "sort": ["_doc"],
  "query": {
    "match_all": {}
  }
}
~~~

`_doc` là thứ tự nội bộ tối ưu cho việc quét theo scroll. Không coi đây là thứ tự nghiệp vụ ổn định giữa các lần chạy hoặc giữa các lần tái lập index.

Nếu export cần thứ tự theo `created_at`, `event_id` hoặc một khóa nghiệp vụ, hãy xác định rõ sort và tie-breaker. Sort phức tạp có thể tốn thêm CPU và bộ nhớ; benchmark trước khi chạy trên index lớn.

### 8.1. Không cần score thì tránh tính score

Với export, thường không cần xếp hạng relevance. Dùng `match_all` hoặc filter query trong filter context, kết hợp `_doc` sort. Nếu query phase chỉ lọc document, không cần tính BM25 cho một thứ tự mà sink không sử dụng.

### 8.2. Không dùng _doc làm checkpoint

Thứ tự nội bộ có thể thay đổi khi segment merge, reindex hoặc thay đổi index. Nếu cần resume qua nhiều phiên độc lập, hãy dùng khóa nghiệp vụ có thứ tự và chiến lược checkpoint rõ ràng, không lưu vị trí `_doc` rồi kỳ vọng lần chạy sau tiếp tục đúng chỗ.

## 9. Slicing: chia scroll thành nhiều luồng song song

Với index rất lớn, có thể dùng sliced scroll để chia công việc thành các phần độc lập. Mỗi slice có một scroll context và scroll ID riêng.

### 9.1. Ví dụ slice 0 trong 4 slice

~~~http
POST /catalog-export/_search?scroll=2m
{
  "size": 1000,
  "sort": ["_doc"],
  "slice": {
    "id": 0,
    "max": 4
  },
  "query": {
    "match_all": {}
  }
}
~~~

Các worker còn lại dùng `id` lần lượt 1, 2, 3 và cùng `max: 4`. Mỗi worker thực hiện vòng lặp scroll riêng, lưu scroll ID riêng và clear context riêng.

### 9.2. Lợi ích và chi phí

| Lợi ích | Chi phí/rủi ro |
|---|---|
| Có thể đọc và xử lý nhiều partition song song | Nhiều search context hơn |
| Tăng throughput khi cluster còn capacity | Tăng search/bulk load và network |
| Một slice lỗi có thể retry riêng nếu sink idempotent | Phải quản lý trạng thái từng slice |
| Có thể tận dụng nhiều shard/node | Slice có thể không cân bằng hoàn toàn |

### 9.3. Chọn số slice

Bắt đầu gần với số primary shard hoặc số worker mà cluster có thể phục vụ, rồi benchmark. Tăng slice không đồng nghĩa throughput tăng tuyến tính. Quá nhiều slice có thể làm tăng context, CPU, queue, network và contention với search production.

Không chạy nhiều job độc lập cùng quét toàn index nếu có thể chia một job thành các slice có kiểm soát.

### 9.4. Tính độc lập của slice

Mỗi slice cần:

- Một initial search request có `slice.id` và `slice.max`.
- Một scroll ID riêng.
- Một worker chịu trách nhiệm xử lý batch và checkpoint.
- Cleanup riêng khi hoàn thành hoặc thất bại.

Không dùng scroll ID của slice 0 cho slice 1. Nếu một slice thất bại, không đánh dấu toàn job hoàn tất khi các slice khác vẫn đang chạy.

## 10. Xử lý lỗi, retry và tính idempotent

Scroll thường là một phần của pipeline nhiều bước: đọc Elasticsearch, biến đổi document, ghi database/object storage/queue hoặc index khác. Độ tin cậy phụ thuộc cách xử lý batch.

### 10.1. Lỗi khi lấy batch

Các lỗi có thể gặp:

- Scroll context hết hạn.
- Node mất kết nối hoặc shard không khả dụng.
- Request timeout.
- Search response có shard failure.
- Client dùng scroll ID cũ hoặc sai ID.
- Cluster bị restart hoặc context bị giải phóng.

Không retry vô hạn với cùng scroll ID. Khi context không còn, cần quyết định restart partition hoặc chuyển sang một cơ chế có checkpoint bền vững hơn.

### 10.2. Lỗi khi ghi sink

Ví dụ worker đọc batch 500 document, ghi được 350 rồi lỗi. Nếu retry cả batch, 350 document đầu có thể được ghi lại.

Thiết kế sink idempotent:

- Dùng Elasticsearch `_id` hoặc business key ổn định làm khóa.
- Upsert theo version/sequence khi cần.
- Dùng unique constraint ở database.
- Lưu event ID để khử trùng lặp.
- Ghi checkpoint chỉ sau khi batch được xử lý bền vững.
- Nếu sink hỗ trợ transaction, ghi dữ liệu và checkpoint trong cùng ranh giới transaction phù hợp.

Scroll ID không cung cấp exactly-once delivery cho hệ thống đích. Thực tế nên thiết kế **at-least-once + idempotent sink**, hoặc một cơ chế checkpoint có thể khôi phục được.

### 10.3. Không lưu scroll ID như checkpoint dài hạn

Scroll ID gắn với search context trên cluster. Nó có thể hết hạn, bị clear hoặc mất khi node/cluster gặp sự cố. Không lưu nó vào bảng job để hôm sau khởi động lại rồi giả định cursor vẫn còn hợp lệ.

Checkpoint bền vững nên là:

- Partition key (tenant, ngày, dải ID).
- Watermark nghiệp vụ.
- Khóa sort ổn định.
- PIT ID ngắn hạn nếu đang dùng PIT/search_after.
- Số batch/partition đã commit ở sink.

Với scroll, khi context mất, restart partition và để sink idempotent xử lý lại dữ liệu đã ghi.

### 10.4. Xử lý shard failure và timeout

Nếu response có `timed_out: true` hoặc `_shards.failed > 0`, không nên tự động coi batch là đầy đủ. Ghi log có correlation/job ID, shard failure reason, index, slice và batch number. Quyết định retry hoặc quarantine theo loại lỗi.

Không ghi toàn bộ document nhạy cảm vào log. Scroll ID cũng nên được xem là token vận hành cần hạn chế chia sẻ.

## 11. Scroll và Bulk API trong pipeline export/import

Scroll là cơ chế **đọc**. Bulk API là cơ chế **ghi nhiều thao tác**. Hai API thường được ghép thành pipeline:

~~~mermaid
flowchart LR
    SRC["Elasticsearch source"] --> SCROLL["Scroll reader"]
    SCROLL --> BATCH["Batch buffer"]
    BATCH --> TRANSFORM["Validate / transform"]
    TRANSFORM --> BULK["Bulk writer"]
    BULK --> DEST["Elasticsearch destination"]
    BULK --> CHECK["Persist checkpoint"]
    CHECK --> SCROLL
~~~

Ví dụ:

1. Scroll đọc 500–1.000 document.
2. Worker validate và transform.
3. Worker tạo Bulk request với `index`, `create`, `update` hoặc `delete` theo nghiệp vụ.
4. Kiểm tra response từng item vì Bulk HTTP 200 vẫn có thể chứa item lỗi.
5. Chỉ checkpoint batch sau khi sink xử lý thành công theo chính sách.
6. Tiếp tục scroll batch kế tiếp.

### 11.1. Bulk HTTP 200 không có nghĩa mọi item thành công

Response Bulk có trường `errors` và danh sách `items`. Phải kiểm tra status/error từng item. Phân loại lỗi tạm thời (429, một số lỗi 5xx) với lỗi dữ liệu/mapping không thể retry nguyên trạng.

### 11.2. Khi source và destination đều là Elasticsearch

Nếu chỉ cần chuyển document từ một index sang index khác, xem xét `_reindex`:

~~~http
POST /_reindex
{
  "source": {
    "index": "catalog-v1"
  },
  "dest": {
    "index": "catalog-v2"
  }
}
~~~

`_reindex` là API server-side kết hợp đọc nguồn và ghi đích, có tùy chọn query, script, pipeline, slicing và throttling. Nó thường ít code điều phối hơn pipeline scroll + bulk tự xây dựng.

Tự viết scroll + bulk khi cần:

- Ghi sang hệ thống không phải Elasticsearch.
- Áp dụng logic nghiệp vụ/biến đổi phức tạp ở ứng dụng.
- Ghi nhiều sink khác nhau.
- Có quy trình kiểm soát, quarantine và checkpoint riêng.
- Tích hợp với event bus hoặc database.

## 12. So sánh các chiến lược phân trang và đọc dữ liệu

| Cơ chế | Trường hợp phù hợp | Ưu điểm | Hạn chế |
|---|---|---|---|
| `from/size` | Phân trang nông, nhảy trang | Đơn giản, phổ biến | Offset sâu tốn tài nguyên, bị giới hạn result window |
| Scroll | Export/batch duyệt tập lớn | Đọc theo batch từ search context ổn định | Giữ context, cần cleanup, không phù hợp phân trang tương tác |
| `search_after` | Phân trang sâu theo sort | Không cần offset lớn, cursor dựa trên sort values | Cần sort ổn định; không tự giữ snapshot |
| `PIT + search_after` | Phân trang sâu cần snapshot nhất quán | Giữ góc nhìn dữ liệu ổn định và cursor theo sort | Cũng giữ context; cần đóng PIT và quản lý keep_alive |
| `_reindex` | Chuyển index Elasticsearch sang index khác | Server-side, có filter/script/pipeline | Chỉ ghi vào Elasticsearch đích; không thay thế export tùy biến |
| Bulk API | Ghi nhiều document | Throughput ghi tốt theo batch | Không phải API đọc/phân trang |

### 12.1. Scroll vs PIT + search_after

Scroll giữ một search context và dùng scroll ID để lấy batch kế tiếp. PIT + search_after giữ một snapshot bằng PIT, còn client gửi sort values của hit cuối để lấy trang kế tiếp.

Với giao diện cần phân trang sâu, PIT + search_after thường là lựa chọn được khuyến nghị hơn scroll. Với job đọc hàng loạt tuần tự, scroll vẫn hữu ích nếu kiểm soát số context, batch size và cleanup.

### 12.2. Ví dụ PIT + search_after

Mở PIT:

~~~http
POST /catalog-export/_pit?keep_alive=1m
~~~

Response trả về PIT ID. Dùng ID đó trong search:

~~~http
POST /_search
{
  "size": 500,
  "pit": {
    "id": "<PIT_ID>",
    "keep_alive": "1m"
  },
  "sort": [
    { "created_at": "asc" },
    { "_shard_doc": "asc" }
  ],
  "query": {
    "match_all": {}
  }
}
~~~

Lấy mảng `sort` của hit cuối response và gửi nguyên các giá trị đó vào `search_after` của request kế tiếp:

~~~http
POST /_search
{
  "size": 500,
  "pit": {
    "id": "<LATEST_PIT_ID>",
    "keep_alive": "1m"
  },
  "sort": [
    { "created_at": "asc" },
    { "_shard_doc": "asc" }
  ],
  "search_after": [
    "2026-11-29T10:00:00Z",
    4294967298
  ],
  "query": {
    "match_all": {}
  }
}
~~~

Các giá trị trong `search_after` là ví dụ; phải thay bằng mảng `sort` thật của hit cuối, giữ nguyên kiểu dữ liệu. Nếu response cung cấp PIT ID mới, dùng ID mới nhất cho request kế tiếp.

Đóng PIT khi xong:

~~~http
DELETE /_pit
{
  "id": "<LATEST_PIT_ID>"
}
~~~

PIT cũng giữ tài nguyên search context. Đặt keep_alive đủ cho khoảng cách giữa các trang, cập nhật PIT ID theo response và đóng khi hoàn tất.

## 13. Thiết kế export job đáng tin cậy

Một job export lớn nên có state rõ ràng thay vì chỉ là vòng lặp gọi scroll.

### 13.1. State machine gợi ý

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Running
    Running --> ProcessingBatch
    ProcessingBatch --> Running: Sink commit thành công
    ProcessingBatch --> RetryableFailure: Lỗi tạm thời
    RetryableFailure --> Running: Retry partition
    ProcessingBatch --> Failed: Lỗi không thể phục hồi
    Running --> Completed: Không còn hit, mọi slice đã xong
    Failed --> Restarted: Restart partition có kiểm soát
    Restarted --> Running
    Completed --> [*]
~~~

### 13.2. Metadata cần lưu

| Trường | Mục đích |
|---|---|
| `job_id` | Định danh lần export |
| `source_index`/alias | Ghi nhận nguồn dữ liệu |
| `query_hash` hoặc query version | Biết chính xác điều kiện export |
| `started_at` | Thời điểm bắt đầu |
| `slice_id`, `slice_max` | Theo dõi partition song song |
| `batch_number` | Quan sát tiến độ |
| `read_count` | Số document đã đọc |
| `write_success_count` | Số document sink ghi thành công |
| `write_failure_count` | Số document lỗi |
| `checkpoint` | Mốc nghiệp vụ đã commit |
| `status` | Created/Running/Failed/Completed |
| `error_summary` | Lỗi đã phân loại, không lưu payload nhạy cảm |

Không lưu scroll ID làm checkpoint phục hồi lâu dài. Có thể lưu tạm trong bộ nhớ worker hoặc secret-protected job runtime để tiếp tục session đang hoạt động; nếu session mất, restart theo partition/checkpoint bền vững.

### 13.3. Idempotency và version ordering

Nếu nguồn có thể thay đổi trong lúc export, cần xác định mục tiêu:

- Export snapshot tại thời điểm bắt đầu.
- Export mọi thay đổi đến một watermark.
- Đồng bộ liên tục từ source of truth.

Scroll chỉ cung cấp snapshot search context cho lần đọc. Nếu cần đồng bộ thay đổi phát sinh sau đó, kết hợp outbox/CDC/event log với watermark và xử lý create/update/delete. Không coi việc quét scroll một lần là cơ chế CDC.

## 14. Tích hợp Java với Elasticsearch Java API Client

Ví dụ dưới đây dùng Java API Client. Tên builder/API có thể thay đổi theo phiên bản dependency; kiểm tra version của dự án trước khi sao chép.

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.ScrollResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;

import java.io.IOException;
import java.util.List;
import java.util.function.Consumer;

public class CatalogScrollExporter {
    private final ElasticsearchClient client;

    public CatalogScrollExporter(ElasticsearchClient client) {
        this.client = client;
    }

    public void export(Consumer<Hit<ProductDocument>> sink)
            throws IOException {
        String scrollId = null;

        try {
            SearchResponse<ProductDocument> first = client.search(s -> s
                .index("catalog-export")
                .size(500)
                .sort(sort -> sort.field(field -> field.field("_doc")))
                .query(q -> q.matchAll(m -> m))
                .scroll(t -> t.time("2m")),
                ProductDocument.class
            );

            scrollId = first.scrollId();
            List<Hit<ProductDocument>> hits = first.hits().hits();

            while (!hits.isEmpty()) {
                for (Hit<ProductDocument> hit : hits) {
                    sink.accept(hit);
                }

                String currentScrollId = scrollId;
                ScrollResponse<ProductDocument> next = client.scroll(s -> s
                    .scrollId(currentScrollId)
                    .scroll(t -> t.time("2m")),
                    ProductDocument.class
                );

                scrollId = next.scrollId();
                hits = next.hits().hits();
            }
        } finally {
            if (scrollId != null) {
                String idToClear = scrollId;
                client.clearScroll(c -> c.scrollId(idToClear));
            }
        }
    }
}
~~~

Vòng lặp dùng cùng kiểu `List<Hit<ProductDocument>>` cho batch đầu và các batch tiếp theo, nên có thể xử lý liên tục cho đến khi response scroll rỗng. `scrollId` luôn được cập nhật từ response mới nhất và ID cuối cùng được clear trong `finally`.

### 14.1. Quy tắc xử lý trong Java

- Không để exception khi ghi sink làm mất cleanup scroll.
- Xử lý response timeout và shard failures trước khi checkpoint.
- Sink nên idempotent theo `hit.id()` hoặc business key.
- Không lưu scroll ID vào database như token resume lâu dài.
- Giới hạn số worker/slice và batch size bằng cấu hình.
- Không log `_source` nhạy cảm hoặc scroll ID đầy đủ.
- Dùng timeout và cancellation để dừng job có kiểm soát.

## 15. Tích hợp Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp abstraction để đọc kết quả theo stream/scroll tùy phiên bản. Một số API trả về `SearchHitsIterator`, cần đóng iterator để giải phóng tài nguyên.

Ví dụ cấu trúc:

~~~java
Query query = Query.findAll();
query.setPageable(PageRequest.of(0, 500));

SearchHitsIterator<ProductDocument> iterator =
    operations.searchForStream(
        query,
        ProductDocument.class,
        IndexCoordinates.of("catalog-export")
    );

try {
    while (iterator.hasNext()) {
        SearchHit<ProductDocument> hit = iterator.next();
        exportSink.accept(hit.getId(), hit.getContent());
    }
} finally {
    iterator.close();
}
~~~

Tên API, cách cấu hình scroll time và hành vi iterator phụ thuộc phiên bản Spring Data Elasticsearch. Kiểm tra tài liệu đúng version; nếu cần slicing, scroll ID, metrics và cleanup chi tiết, Java API Client/REST API có thể cho quyền kiểm soát rõ hơn.

Không giữ iterator mở trong request HTTP của người dùng. Hãy chạy trong background worker/job có timeout, cancellation và cleanup.

## 16. Bảo mật và vận hành

Scroll job có thể đọc lượng lớn dữ liệu, vì vậy cần giới hạn quyền và quan sát:

- Cấp quyền đọc đúng index/alias cần export.
- Xây dựng tenant/owner filter từ security context đã xác thực.
- Không cho client tùy ý chọn index hoặc query để export toàn cluster.
- Bảo vệ scroll ID và API key; không ghi chúng vào log công khai.
- Giới hạn số job đồng thời, batch size, slice count và keep_alive.
- Theo dõi open contexts, heap, file handles, disk, CPU và search latency.
- Hủy job và clear context khi worker bị dừng.
- Kiểm tra response timeout/shard failure trước khi đánh dấu batch hoàn tất.
- Đặt retention cho file export và audit log theo chính sách dữ liệu.

### 16.1. Khi cluster đang chịu tải

Nếu search latency tăng, CPU/heap cao hoặc search thread pool bị từ chối:

1. Giảm batch size hoặc số slice.
2. Giảm số job đồng thời.
3. Tăng khoảng nghỉ/backpressure phía worker nếu sink hoặc cluster nghẽn.
4. Chạy job ngoài giờ cao điểm nếu có thể.
5. Tạm dừng job khi vượt SLO.
6. Kiểm tra scroll context còn mở và clear context không còn cần thiết.

Tăng keep_alive không giải quyết nghẽn CPU hoặc bulk rejection. Nó chỉ thay đổi thời gian context được giữ.

## 17. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng `from` lớn để export hàng triệu document | Tốn tài nguyên và vượt result window | Dùng scroll hoặc PIT + search_after |
| Dùng scroll cho UI pagination | Giữ context giữa các thao tác người dùng | Dùng PIT + search_after |
| Quên truyền scroll ID mới nhất | Request tiếp theo dùng cursor cũ hoặc thất bại | Cập nhật ID từ mọi response |
| Dừng khi batch ít hơn `size` | Có thể bỏ sót batch cuối | Tiếp tục tới khi `hits` rỗng |
| Không clear scroll | Context giữ tài nguyên tới khi hết hạn | Cleanup trong finally |
| Chọn keep_alive quá ngắn | Context hết hạn khi sink xử lý chậm | Đo batch processing P95/P99 và đặt dự phòng |
| Chọn keep_alive quá dài | Giữ context lâu khi worker chết | Chọn vừa đủ và clear chủ động |
| Batch size quá lớn | Heap/GC/network pressure | Điều chỉnh theo payload và thời gian sink |
| Quá nhiều slice | Tăng context và cạnh tranh CPU | Benchmark slice count có kiểm soát |
| Dùng `_doc` sort như thứ tự nghiệp vụ | Kết quả không có thứ tự ổn định giữa các lần chạy | Dùng sort field và checkpoint nghiệp vụ |
| Coi scroll ID là checkpoint bền vững | Không resume được sau context hết hạn | Dùng partition/checkpoint hoặc PIT + search_after |
| Retry batch mà sink không idempotent | Ghi trùng hoặc ghi đè sai | Idempotency key, version và unique constraint |
| Bỏ qua Bulk item errors | Đánh dấu batch thành công dù một số item lỗi | Kiểm tra từng item và phân loại retry |
| Không kiểm tra shard failures | Export thiếu dữ liệu | Xử lý timeout/failure như batch chưa hoàn chỉnh |
| Quét scroll rồi nghĩ đã đồng bộ dữ liệu mới | Bỏ lỡ update/delete phát sinh sau snapshot | Kết hợp CDC/outbox và watermark |
| Để nhiều job cùng quét toàn index | Tăng tải không cần thiết | Slicing/partition và giới hạn concurrency |

## 18. Tiêu chí lựa chọn API

Dùng các câu hỏi sau để chọn cơ chế phù hợp:

| Nhu cầu | Lựa chọn |
|---|---|
| UI pagination nông | `from/size` |
| Người dùng phân trang sâu, cần snapshot nhất quán | PIT + `search_after` |
| Đọc tuần tự hàng trăm nghìn hoặc hàng triệu document theo batch | Scroll |
| Export có sort/checkpoint bền vững qua nhiều phiên | PIT + `search_after` với khóa sort ổn định hoặc partition theo khóa nghiệp vụ |
| Chuyển Elasticsearch index sang index mới | `_reindex` |
| Ghi hàng loạt vào Elasticsearch | Bulk API |
| Đồng bộ thay đổi liên tục | Outbox/CDC/event log, không chỉ scroll |
| Xếp hạng relevance | Query DSL và scoring; scroll không phải cơ chế ranking mới |

### 18.1. Quy tắc quyết định

1. **UI pagination nông:** bắt đầu với `from/size`.
2. **UI pagination sâu:** dùng PIT + `search_after`, có sort ổn định và tie-breaker.
3. **Batch scan một snapshot:** dùng scroll nếu job có thể hoàn tất trong thời gian quản lý context và có cleanup.
4. **Export cần resume bền vững:** dùng partition/checkpoint theo khóa nghiệp vụ; cân nhắc PIT + `search_after`.
5. **Elasticsearch-to-Elasticsearch copy:** ưu tiên đánh giá `_reindex`.
6. **Continuous sync:** dùng CDC/outbox và watermark; scroll chỉ phục vụ backfill snapshot.
7. **Mọi trường hợp:** đo latency, memory, throughput, shard failures và tính đầy đủ dữ liệu trên workload đại diện.

## 19. Bài tập thực hành

### Bài 1 — Viết vòng lặp scroll

Tạo index có 5.000 document. Gửi search request đầu tiên với `scroll=1m`, `size=500`, `sort: ["_doc"]`. Viết client đọc đến khi batch rỗng, in số document từng batch và clear scroll trong finally.

### Bài 2 — Thử keep_alive

Chạy cùng một job với keep_alive 10 giây, 30 giây và 2 phút. Thêm thời gian xử lý giả lập giữa hai batch. Quan sát khi nào context hết hạn và giải thích vì sao keep_alive phải dựa trên thời gian xử lý batch.

### Bài 3 — Điều chỉnh batch size

So sánh batch 100, 500, 1.000 và 5.000 document. Ghi payload byte, memory phía client, throughput, P95 thời gian xử lý batch và search latency của cluster.

### Bài 4 — Slicing

Tạo index có nhiều primary shard. Chạy 4 slice với ID 0–3. Đối chiếu tổng ID duy nhất và document count với một lần scan không slicing. Quan sát mức tải khi tăng số slice.

### Bài 5 — Xử lý lỗi sink

Giả lập sink ghi được một phần batch rồi lỗi. Retry batch và chứng minh dữ liệu không bị trùng nhờ idempotency key/unique constraint. Chỉ commit checkpoint sau khi sink xử lý bền vững.

### Bài 6 — So sánh scroll và PIT + search_after

Với cùng dataset và sort ổn định, đọc toàn bộ document bằng scroll và PIT + search_after. So sánh độ phức tạp client, resource lifetime, khả năng checkpoint và cách xử lý khi worker restart.

### Bài 7 — Export sang index mới

Viết pipeline scroll + Bulk để transform document trước khi ghi sang index đích. Kiểm tra Bulk `errors` và từng item response. So sánh với `_reindex` có script/pipeline.

### Bài 8 — Thiết kế job production

Thiết kế job export theo tenant và ngày, có job ID, slice, batch number, retry, cancellation, metrics, audit và retention. Giải thích cách bảo đảm tenant filter được backend áp dụng.

### Bài 9 — Chọn API theo yêu cầu

Đưa ra lựa chọn và lý do cho các tình huống:
- Người dùng xem trang 1–5.
- Người dùng cần tới trang 2.000.
- Data warehouse cần snapshot export 20 triệu document.
- Rebuild index v2 từ index v1.
- Đồng bộ mọi thay đổi trong ngày.
- Ghi 100.000 document vào index.

## 20. Kiến thức cần ghi nhớ

- **Scroll** duy trì search context để đọc tiếp kết quả theo batch; nó không phải offset pagination.
- Scroll ID là token opaque; luôn dùng ID mới nhất và clear khi hoàn tất.
- `scroll keep_alive` là thời gian context cần được giữ giữa các request, không phải tổng thời lượng job.
- Tiếp tục đọc đến khi batch rỗng; không dừng chỉ vì batch ít hit hơn `size`.
- `size` điều khiển batch; payload thực tế còn phụ thuộc số shard và kích thước document.
- `_doc` sort phù hợp với scan không cần relevance hoặc thứ tự nghiệp vụ.
- Sliced scroll tạo nhiều context độc lập; tăng slice phải đi kèm benchmark và giới hạn concurrency.
- Scroll đọc snapshot tại thời điểm bắt đầu, không thay thế CDC/outbox để bắt thay đổi mới.
- Scroll ID không phải checkpoint bền vững; dùng sink idempotent và checkpoint nghiệp vụ.
- Bulk API là cơ chế ghi; phải kiểm tra lỗi từng item dù HTTP status là 200.
- Với UI pagination sâu, ưu tiên PIT + `search_after`; với copy index, xem xét `_reindex`.
- Luôn cleanup context, theo dõi open contexts và dừng/backpressure khi cluster vượt SLO.

Trong Elasticsearch, chọn đúng API phân trang phụ thuộc vào **mục tiêu đọc dữ liệu, tính nhất quán, khả năng resume và ngân sách tài nguyên**. Scroll rất hữu ích cho batch scan có kiểm soát; PIT + search_after phù hợp hơn cho phân trang sâu; `_reindex` dành cho chuyển index server-side; Bulk phục vụ ghi theo lô.

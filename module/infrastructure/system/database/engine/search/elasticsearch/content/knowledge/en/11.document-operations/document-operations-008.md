# Refresh mặc định, `refresh=true` và `refresh=wait_for` trong Elasticsearch

Một yêu cầu `PUT /orders/_doc/order-1` có thể trả HTTP 201, nhưng ngay sau đó truy vấn `_search` chưa tìm thấy đơn hàng vừa tạo. Trái lại, `GET /orders/_doc/order-1` thường đã thấy dữ liệu mới. Đây không nhất thiết là lỗi mất dữ liệu hoặc replica không đồng bộ: **ghi document** và **đưa document vào tập dữ liệu mà searcher có thể nhìn thấy** là hai bước khác nhau trong Elasticsearch.

Bài học nằm trong chương **Thao tác document** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Phạm vi module bao gồm lập chỉ mục và tìm kiếm toàn văn, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, vận hành shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch. Chủ đề ở đây tập trung vào **refresh mặc định, `refresh=true` và `refresh=wait_for`**, đặc biệt là ý nghĩa của chúng đối với read-after-write, latency và indexing throughput.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **write acknowledgment** không đồng nghĩa **search visibility**, dù realtime GET đã trả document.
2. Phân biệt `refresh=false` (mặc định của nhiều API ghi), `refresh=true` và `refresh=wait_for`.
3. Nêu vai trò và giới hạn của setting `index.refresh_interval`, bao gồm trường hợp `-1` tắt refresh định kỳ.
4. Chạy một lab có thể kiểm chứng để quan sát sự khác nhau giữa realtime GET, `_search`, refresh thủ công và refresh theo request.
5. Chọn refresh policy cho thao tác đơn lẻ, bulk indexing, cập nhật trạng thái và kiểm thử tích hợp.
6. Hiểu vì sao refresh không thay thế **translog durability**, replication, flush, commit hay snapshot.
7. Nhận biết nguyên nhân khiến `refresh=wait_for` chờ lâu, khi nào `wait_for` có thể trở thành forced refresh và cách tránh làm giảm throughput.
8. Áp dụng chính sách phù hợp khi gọi Elasticsearch REST API, Java API Client hoặc Spring Data Elasticsearch.

## 2. Mô hình nền tảng: ghi và tìm kiếm không dùng chung một mốc thời gian

Một shard Elasticsearch được xây dựng trên một Lucene index gồm các **segment**. Khi ghi document, Elasticsearch xử lý thao tác ở primary và các replica liên quan, cập nhật dữ liệu của engine và translog theo chính sách durability. Nhưng search thường hoạt động thông qua các **searcher/reader** đang nhìn thấy một tập segment và thay đổi đã được refresh.

**Refresh** làm các thay đổi đã được lập chỉ mục gần đây có thể được nhìn thấy bởi hoạt động tìm kiếm gần thời gian thực (*near real-time search*). Nó không đòi hỏi phải thực hiện một Lucene commit bền vững mới như flush; đây là các cơ chế khác nhau.

```text
Client
  |
  | PUT /orders/_doc/order-1 (refresh=false)
  v
Coordinating node
  |
  v
Primary shard -- ghi cục bộ, translog, replication --> replica liên quan
  |
  +----> Phản hồi ghi thành công
  |
  +----> Thay đổi mới chưa chắc hiện trong searcher
                  |
                  | refresh định kỳ / thủ công / theo request
                  v
              Searcher mới
                  |
                  v
            _search nhìn thấy dữ liệu
```

Những mốc cần tách biệt:

- **Ghi đã được xác nhận:** Elasticsearch hoàn tất những điều kiện xử lý request ghi thích hợp và phản hồi cho client.
- **Realtime GET nhìn thấy:** API GET theo `_id` có cơ chế realtime mặc định nên có thể lấy thay đổi mới trước khi refresh.
- **Search nhìn thấy:** searcher trên shard đã refresh để đưa thay đổi mới vào tập dữ liệu có thể tìm.
- **Dữ liệu bền vững:** phụ thuộc cơ chế translog, replication, fsync, recovery và chính sách vận hành, không thể suy ra chỉ từ việc refresh.

> **Nguyên tắc:** “HTTP 201/200” không đồng nghĩa “mọi `_search` đã nhìn thấy document”, và “refresh thành công” không đồng nghĩa “đã sao lưu dữ liệu”.

### 2.1. Vì sao GET theo ID và `_search` có thể khác nhau?

API `GET /{index}/_doc/{id}` là **realtime** theo mặc định. Elasticsearch có thể lấy trạng thái document mới mà không chờ searcher mở lại. Trong khi đó, `_search` đọc một ảnh chụp logic của dữ liệu đã được refresh.

Ví dụ:

```http
PUT /orders_demo/_doc/order-1?refresh=false
{
  "status": "new",
  "total_vnd": 2450000
}

GET /orders_demo/_doc/order-1

GET /orders_demo/_search
{
  "query": {
    "ids": {
      "values": ["order-1"]
    }
  }
}
```

Trong một khoảng ngắn sau thao tác ghi, GET theo ID có thể trả document, nhưng search theo ID chưa có hit. Chênh lệch này phụ thuộc lịch refresh và trạng thái thật của shard, nên không phải mọi lần chạy đều quan sát được nếu index vừa refresh.

Lưu ý: `GET /_doc/id` với `realtime=false` có hành vi khác realtime GET mặc định. Đồng thời, **search theo trường `_id` vẫn là một search**, không tự chuyển thành realtime GET chỉ vì query nhắm tới ID.

## 3. Ba giá trị `refresh` trên một yêu cầu ghi

Tham số `refresh` trên những API ghi được hỗ trợ điều khiển **khi nào thay đổi của request được đưa vào tập dữ liệu search nhìn thấy**, chứ không thay đổi nội dung JSON được ghi.

| Giá trị | Hành vi chính | Khi nào request trả về? | Đánh đổi |
|---|---|---|---|
| `refresh=false` | **Không yêu cầu refresh ngay**, cũng không chờ một refresh cụ thể | Sau khi xử lý ghi theo điều kiện thông thường | Throughput tốt; search có thể chưa thấy document ngay |
| `refresh=true` | **Yêu cầu refresh ngay** trên những shard liên quan tới thao tác | Sau khi refresh liên quan hoàn tất | Search thấy nhanh nhưng có chi phí mở searcher/segment; lặp lại trên từng ghi dễ tốn tài nguyên |
| `refresh=wait_for` | **Chờ một refresh** làm thay đổi có thể tìm thấy, thay vì chủ động refresh ngay trong trường hợp bình thường | Khi refresh phù hợp đã xảy ra; có thể chờ đến chu kỳ kế tiếp | Thường hiệu quả hơn `true` cho read-after-write, nhưng tăng thời gian chờ và có các tình huống ngoại lệ |

**Không nên đồng nhất `refresh=false` với “tắt refresh của index”.** Nó chỉ không yêu cầu điều khiển refresh cho request hiện tại. Index vẫn có thể được refresh bởi lịch định kỳ, yêu cầu khác hoặc thao tác quản trị.

### 3.1. `refresh=false`: mặc định thông dụng cho index/update/delete

Ví dụ:

```http
PUT /orders_demo/_doc/order-2?refresh=false
{
  "status": "new",
  "total_vnd": 1500000
}
```

Nhiều API ghi document mặc định tương đương `refresh=false` nếu không cung cấp tham số. Điều đó cho phép Elasticsearch gom thay đổi trong các chu kỳ refresh và tránh tạo thêm công việc refresh cho mỗi request.

**Hệ quả:** write response có thể thành công trước khi search thấy `order-2`. Nếu nghiệp vụ chấp nhận tìm thấy sau một độ trễ ngắn, đây thường là lựa chọn phù hợp nhất cho ingest liên tục.

### 3.2. `refresh=true`: bắt thay đổi xuất hiện trước khi trả response

```http
PUT /orders_demo/_doc/order-3?refresh=true
{
  "status": "new",
  "total_vnd": 1750000
}
```

Sau khi request hoàn thành thành công, một `_search` mới nhắm vào shard/index phù hợp thường có thể thấy thay đổi vừa ghi. Elasticsearch thực hiện refresh **các primary/replica shard liên quan đến thao tác**, không có nghĩa toàn bộ mọi shard của mọi index trong cluster đều được refresh.

Chi phí đáng chú ý:

- Tạo khả năng tìm kiếm ngay thường đòi mở searcher mới và làm việc với segment nhỏ.
- Ghi rất nhiều document với `refresh=true` ở từng request có thể tạo nhiều small segments, tăng chi phí search và merge.
- Tăng CPU, I/O, độ trễ ghi và áp lực lên hệ thống khi tải cao.

Vì vậy `refresh=true` nên được chọn theo nhu cầu cụ thể, **không phải cách tăng độ an toàn của dữ liệu**.

### 3.3. `refresh=wait_for`: chờ refresh thích hợp

```http
PUT /orders_demo/_doc/order-4?refresh=wait_for
{
  "status": "new",
  "total_vnd": 2250000
}
```

Thay vì yêu cầu Elasticsearch refresh ngay trong tình huống thông thường, request sẽ **đợi** một lần refresh tiếp theo làm thay đổi có thể tìm kiếm. Nhiều request ghi khác có thể cùng được hưởng một lần refresh, do đó giảm nhu cầu tạo refresh nhỏ lẻ.

Đánh đổi là client phải giữ request chờ lâu hơn, phụ thuộc `index.refresh_interval`, khả năng hoạt động của cluster và những refresh được thực hiện. `wait_for` không phải “đợi đúng 1 giây”; nó chờ một **sự kiện refresh thực tế**.

**Ngoại lệ quan trọng:** nếu số lượng refresh listeners đang chờ trên shard đạt giới hạn, Elasticsearch có thể **buộc refresh** thay vì tiếp tục thêm listener cho một yêu cầu `wait_for`. Response ghi có thể phản ánh điều này qua `forced_refresh: true`. Vì thế, `wait_for` là chính sách “chờ nếu có thể”, **không bảo đảm không bao giờ kích hoạt refresh**.

## 4. Dòng thời gian của ba chính sách

Giả sử index có refresh định kỳ và không có lỗi mạng:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Elasticsearch write
    participant S as Searcher
    C->>E: PUT doc-A?refresh=false
    E-->>C: Write response
    C->>S: _search doc-A
    S-->>C: Có thể chưa thấy doc-A
    Note over E,S: Chu kỳ refresh tiếp theo
    E->>S: Refresh
    C->>S: _search doc-A
    S-->>C: Thấy doc-A
    C->>E: PUT doc-B?refresh=true
    E->>S: Refresh các shard liên quan
    E-->>C: Response sau refresh
    C->>S: _search doc-B
    S-->>C: Thấy doc-B
    C->>E: PUT doc-C?refresh=wait_for
    Note over E,S: Chờ refresh định kỳ hoặc refresh khác
    E->>S: Refresh phù hợp
    E-->>C: Response sau khi thấy được doc-C
```

Sơ đồ là mô hình khái niệm. Thời điểm refresh thực, thứ tự giữa nhiều request và bản sao shard có thể phức tạp hơn; một số thao tác refresh có thể xảy ra trong lúc request đang chạy. Vì vậy không có một số milliseconds cố định bảo đảm cho mọi cluster.

### 4.1. So sánh bằng câu hỏi nghiệp vụ

| Câu hỏi | Lựa chọn thường hợp lý |
|---|---|
| Dữ liệu được ingest liên tục, tìm thấy trễ ngắn là chấp nhận được? | `refresh=false` |
| Một test nhỏ cần tìm thấy document ngay trước bước assertion tiếp theo? | `refresh=wait_for`, hoặc `refresh=true` khi thật sự cần refresh tức thì |
| Người dùng tạo nhãn và lập tức mở danh sách lọc theo nhãn vừa tạo? | `refresh=wait_for` nếu latency chờ phù hợp với UX |
| Có bulk hàng nghìn document? | Batch bulk với `refresh=false`, hoặc một bulk `refresh=wait_for` khi cần tìm thấy sau batch |
| Dữ liệu có đòi hỏi transaction/độ bền cao hơn? | Thiết kế replication/durability/snapshot riêng; **không dùng refresh làm câu trả lời** |
| Muốn kiểm tra một bản ghi chính xác theo ID ngay sau khi ghi? | Realtime GET thường đủ, không cần bắt refresh chỉ để GET |

## 5. `index.refresh_interval`: lịch nền, không phải tham số của mỗi write

Elasticsearch có setting `index.refresh_interval` điều khiển **khoảng thời gian refresh định kỳ** của index khi điều kiện chạy refresh phù hợp. Trong nhiều triển khai self-managed, giá trị mặc định thường là **khoảng 1 giây**, nhưng cách áp dụng mặc định còn phụ thuộc trạng thái hoạt động của index và sản phẩm triển khai. Chẳng hạn có môi trường serverless dùng mặc định khác (ví dụ 5 giây).

Một điểm dễ bỏ sót: với một số cấu hình mặc định, Elasticsearch tối ưu bằng cách chỉ chạy periodic refresh cho index **đã nhận yêu cầu search gần đây** (thường là trong khoảng 30 giây gần nhất). Nếu cần hành vi xác định, đừng suy từ con số mặc định; hãy kiểm tra setting và phiên bản/kiểu triển khai đang chạy.

### 5.1. Đọc refresh interval

```http
GET /orders_demo/_settings?include_defaults=true
```

Nếu `index.refresh_interval` không được thiết lập tường minh, có thể cần xem default settings và chính sách của môi trường. Không nên hard-code “luôn 1 giây” vào SLA chỉ vì đã thấy giá trị mặc định trong một ví dụ.

### 5.2. Thiết lập khoảng thời gian tường minh

Ví dụ với index thử nghiệm:

```http
PUT /orders_demo/_settings
{
  "index": {
    "refresh_interval": "5s"
  }
}
```

Giá trị `5s` biểu thị mong muốn refresh theo chu kỳ khoảng 5 giây, **không phải cam kết mọi request luôn đợi đúng 5 giây**, cũng không quyết định translog durability hay số replica. Một write có thể đến ngay trước khi refresh, hoặc phải chờ phần lớn chu kỳ.

### 5.3. `refresh_interval=-1` có ý nghĩa gì?

```http
PUT /orders_demo/_settings
{
  "index": {
    "refresh_interval": "-1"
  }
}
```

Giá trị `-1` dùng để **tắt refresh tự động theo chu kỳ**. Nó hữu ích trong một số đợt nạp dữ liệu có kiểm soát, nhưng có rủi ro quan trọng:

> Nếu periodic refresh bị tắt, một request `refresh=wait_for` có thể **chờ không xác định** cho đến khi có một refresh do tác nhân khác kích hoạt. Không đặt `wait_for` ở bước tuần tự tiếp theo rồi mong nó tự kết thúc khi đã tắt interval.

Để đưa index test về refresh theo chu kỳ:

```http
PUT /orders_demo/_settings
{
  "index": {
    "refresh_interval": "1s"
  }
}
```

Khi nạp dữ liệu lớn, nếu tạm tắt periodic refresh, hãy ghi rõ bước **bật lại** và **refresh cần thiết** trong runbook. Không thay đổi cấu hình production chỉ để làm ví dụ.

## 6. Lab có kiểm chứng: `false` → `true` → `wait_for`

Thực hiện trên **cluster dev/test**. Mỗi bước chỉ nhắm tới index `refresh_modes_lab` do bạn tự tạo. Các lệnh dùng cú pháp Kibana Dev Tools; với curl/HTTP client cần chỉ định header, JSON và quyền truy cập thích hợp.

### 6.1. Tạo index với periodic refresh tắt có chủ đích

Đầu tiên dùng `refresh_interval=-1` để quan sát `refresh=false` một cách ít phụ thuộc vào thời điểm periodic refresh:

```http
PUT /refresh_modes_lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "-1"
  },
  "mappings": {
    "properties": {
      "status": { "type": "keyword" },
      "message": { "type": "text" },
      "created_at": { "type": "date" }
    }
  }
}
```

Chọn một primary và không có replica để lab chạy được trên cluster test một data node; đây **không phải** khuyến nghị dự phòng dữ liệu cho production. Nếu index đã có, phải chọn tên khác thay vì tự ý xóa/ghi đè.

### 6.2. Ghi với `refresh=false`

```http
PUT /refresh_modes_lab/_doc/order-false?refresh=false
{
  "status": "new",
  "message": "Order created without immediate refresh",
  "created_at": "2026-11-29T09:00:00Z"
}
```

Đọc theo ID:

```http
GET /refresh_modes_lab/_doc/order-false
```

Kết quả dự kiến: GET có thể thấy `order-false` dù chưa có periodic refresh. Sau đó search:

```http
GET /refresh_modes_lab/_search
{
  "query": {
    "term": {
      "_id": "order-false"
    }
  }
}
```

Với lab vừa tạo, không có refresh định kỳ và chưa có tác nhân refresh khác, search dự kiến **chưa** có hit. Đây là một quan sát về visibility; không chứng minh thao tác ghi bị mất.

### 6.3. Refresh thủ công và tìm lại

```http
POST /refresh_modes_lab/_refresh

GET /refresh_modes_lab/_search
{
  "query": {
    "term": {
      "_id": "order-false"
    }
  }
}
```

Sau `_refresh` thành công, search mới dự kiến tìm được `order-false`. API refresh thủ công có phạm vi index và có thể làm việc với **mọi shard của index được nhắm tới**, nên không nên gọi sau mỗi document trong hệ thống tải lớn.

### 6.4. Ghi với `refresh=true` ngay cả khi periodic refresh tắt

```http
PUT /refresh_modes_lab/_doc/order-true?refresh=true
{
  "status": "new",
  "message": "Order created with immediate refresh",
  "created_at": "2026-11-29T09:01:00Z"
}

GET /refresh_modes_lab/_search
{
  "query": {
    "term": {
      "_id": "order-true"
    }
  }
}
```

Vì request ghi đã yêu cầu refresh ngay, search mới sau response thành công dự kiến thấy `order-true`, **mặc dù periodic refresh vẫn là `-1`**. Tác động của tham số request và setting interval là hai cơ chế riêng.

### 6.5. Bật lại periodic refresh **trước khi** thử `wait_for`

Đây là thứ tự bắt buộc trong lab để không tự gây chờ vô hạn:

```http
PUT /refresh_modes_lab/_settings
{
  "index": {
    "refresh_interval": "1s"
  }
}
```

Sau khi cập nhật setting thành công, gửi request:

```http
PUT /refresh_modes_lab/_doc/order-wait?refresh=wait_for
{
  "status": "new",
  "message": "Order created after waiting for a refresh",
  "created_at": "2026-11-29T09:02:00Z"
}

GET /refresh_modes_lab/_search
{
  "query": {
    "term": {
      "_id": "order-wait"
    }
  }
}
```

Request PUT có thể mất thời gian lâu hơn một write với `refresh=false` vì chờ một refresh; khi response thành công và refresh cần thiết xảy ra, search dự kiến có hit. Không nên cố suy chính xác latency bằng cách trừ một mốc 1 giây cố định, vì chu kỳ refresh và tải hệ thống không đồng bộ với thời điểm bạn gửi request.

### 6.6. Ghi lại kết quả quan sát

| Thí nghiệm | Periodic refresh | Policy của write | Realtime GET sau write | Search ngay sau write/response |
|---|---|---|---|---|
| A | `-1` | `false` | Thường thấy document | Thường chưa thấy nếu chưa có refresh khác |
| B | `-1` | `true` | Thấy document | Thấy document sau refresh do write yêu cầu |
| C | `1s` | `wait_for` | Thấy document | Thấy document sau khi PUT kết thúc thành công |
| D | `1s` | `false` | Thường thấy document | Có thể chưa thấy đến periodic refresh tiếp theo |

Kết quả thực tế còn phụ thuộc refresh được kích hoạt bởi tác nhân khác, cluster state và thời điểm đọc. Đối với kiểm thử tự động, có thể định nghĩa expected behavior từ **response và policy**, thay vì viết test giả định search không thể thấy trước một mốc thời gian cố định.

## 7. Update và delete cũng chịu tác động của refresh

Refresh không chỉ liên quan tạo document. Update và delete ảnh hưởng những gì searcher nhìn thấy, nên một kết quả tìm kiếm ngay sau ghi có thể phản ánh **trạng thái cũ** hoặc document đã bị xóa nhưng chưa refresh.

### 7.1. Cập nhật một trạng thái

Giả sử `order-wait` đang ở trạng thái `new`. Cập nhật nó bằng một request có `refresh=wait_for`:

```http
POST /refresh_modes_lab/_update/order-wait?refresh=wait_for
{
  "doc": {
    "status": "confirmed"
  }
}

GET /refresh_modes_lab/_search
{
  "query": {
    "term": {
      "status": "confirmed"
    }
  }
}
```

Sau response thành công, search mới dự kiến thấy `order-wait` với `confirmed`. Không phải vì update “sửa trực tiếp một cột” trong segment cũ: ở tầng Lucene, Elasticsearch thường tạo phiên bản document đã lập chỉ mục mới và xử lý bản cũ theo cơ chế update/segment lifecycle.

Nếu request update dùng `refresh=false`, realtime GET có thể đã thấy `confirmed` trong khi search vẫn đang đọc phiên bản `new` cho tới lần refresh tiếp theo.

### 7.2. Xóa document

```http
DELETE /refresh_modes_lab/_doc/order-wait?refresh=wait_for

GET /refresh_modes_lab/_doc/order-wait

GET /refresh_modes_lab/_search
{
  "query": {
    "term": {
      "_id": "order-wait"
    }
  }
}
```

Sau delete thành công và refresh phù hợp, GET theo ID trả không tìm thấy và search mới không còn hit đó. Với delete `refresh=false`, search có thể vẫn trả phiên bản cũ trong cửa sổ trước refresh; đó là một lý do quan trọng khi thiết kế nghiệp vụ “xóa xong không xuất hiện trong danh sách”.

**Cẩn thận về ngữ nghĩa:** refresh không phải cơ chế bảo đảm xóa vật lý ngay mọi byte ở storage hoặc xóa dữ liệu khỏi snapshot cũ. Các mục tiêu lưu giữ/xóa dữ liệu cần chính sách riêng.

## 8. Bulk indexing: chọn refresh theo **batch**, không theo từng item

Với ingest nhiều document, thay vì gửi 1.000 request riêng có `refresh=true`, nên cân nhắc gom thành một hoặc nhiều batch `_bulk`. Bulk API có thể nhận tham số `refresh` cho toàn request:

```http
POST /refresh_modes_lab/_bulk?refresh=wait_for
{"index":{"_id":"bulk-1"}}
{"status":"new","message":"First bulk order","created_at":"2026-11-29T09:03:00Z"}
{"index":{"_id":"bulk-2"}}
{"status":"new","message":"Second bulk order","created_at":"2026-11-29T09:04:00Z"}
```

Body của bulk dùng **NDJSON**: mỗi action/metadata ở một dòng và mỗi document source nằm trên dòng tiếp theo đối với index action. HTTP client cần dùng `Content-Type: application/x-ndjson` và một newline kết thúc payload phù hợp; trong Kibana Dev Tools, cú pháp nhiều dòng được hỗ trợ trực tiếp.

Khi dùng `refresh=wait_for` với bulk, Elasticsearch đợi refresh cho **những shard thực sự nhận các item trong request**, không nhất thiết mọi shard của index. Nếu bulk chạm ba shard trong index có năm shard, policy không có nghĩa năm shard đều được chủ động refresh.

### 8.1. Vì sao bulk có lợi?

- Giảm overhead của nhiều request riêng.
- Một batch với `refresh=wait_for` có thể dùng một hoặc ít listener cho mỗi shard bị tác động, thay vì rất nhiều listener từ nhiều request độc lập.
- Cho phép ứng dụng xác định “batch nào phải trở nên searchable trước bước tiếp theo” một cách rõ ràng.

Tuy nhiên, **HTTP 200 của bulk không bảo đảm mọi item đều thành công**. Hãy kiểm tra `errors` ở response và lỗi/status của từng item. Một item bị mapping error, version conflict hoặc rejection không tự được “cứu” bằng refresh.

### 8.2. Quy trình ingest hàng loạt thường dùng

Nếu nhập hàng triệu document mà chưa cần phục vụ search trong lúc nạp:

1. Tạo index và mapping phù hợp; xác định SLA về visibility.
2. Chọn bulk size và concurrency qua benchmark, không cố dùng một batch khổng lồ.
3. Dùng `refresh=false` trên các batch trong giai đoạn nạp.
4. Nếu chủ động tạm đổi `index.refresh_interval`, phải có bước trả về setting phù hợp sau ingest.
5. Sau khi kiểm tra kết quả ghi từng item, dùng **một refresh có chủ đích** hoặc một thao tác chờ refresh phù hợp trước khi đưa index vào phục vụ search.
6. Kiểm tra `_count`, truy vấn mẫu, shard health và chất lượng dữ liệu trước cutover.

Không tự động đặt `index.refresh_interval=-1` trên production có search đang hoạt động, vì nó có thể khiến dữ liệu không xuất hiện theo thời gian mong muốn và khiến một số request `wait_for` bị treo chờ.

## 9. `refresh=wait_for`: refresh listeners, thời gian chờ và forced refresh

Khi một write có `refresh=wait_for` hoàn tất phần ghi, Elasticsearch có thể đăng ký một **listener** trên shard để nhận biết một refresh đã đưa thao tác vào tập dữ liệu có thể tìm kiếm. Trong những điều kiện hoạt động bình thường, các request cùng chờ một refresh sẽ không bắt mỗi request tự refresh.

Nhưng listener và tài nguyên không vô hạn:

- Elasticsearch giới hạn số listeners đang chờ trên mỗi shard thông qua setting như `index.max_refresh_listeners`.
- Khi đạt giới hạn, một write `refresh=wait_for` có thể **chủ động buộc refresh**, tương tự mục đích bảo đảm visibility của `refresh=true`.
- Một số write response có trường `forced_refresh`; nếu nó là `true`, hãy hiểu rằng thao tác đã khiến một refresh được buộc thực hiện theo cơ chế của API/phiên bản, không mặc định rằng wait policy luôn tránh refresh.
- Nhiều HTTP requests đồng thời chờ refresh làm tăng số request đang mở, tiêu thụ tài nguyên và có thể gặp timeout từ HTTP client, proxy hoặc load balancer.

### 9.1. Vấn đề với `index.refresh_interval=-1`

Nếu đã tắt periodic refresh:

```text
PUT doc?refresh=wait_for
       |
       v
Ghi thành công nội bộ
       |
       v
Chờ refresh .................. ?
       |
       +-- Không có periodic refresh -> có thể chờ rất lâu
       |
       +-- POST /index/_refresh từ request khác -> có thể kết thúc
       |
       +-- Refresh được buộc bởi cơ chế khác -> có thể kết thúc
```

**Không gửi tuần tự** một request `wait_for` rồi mới dự định chạy `POST /_refresh` trong cùng một luồng đồng bộ: bước sau không thể chạy cho đến khi bước trước kết thúc. Hãy bật periodic refresh trước, hoặc tổ chức thao tác refresh từ luồng độc lập nếu có chủ đích và đã kiểm soát rủi ro.

### 9.2. Timeout không cho biết write có diễn ra hay không

Nếu client timeout khi đợi `refresh=wait_for`, thao tác ghi **có thể đã được áp dụng thành công** ở server. Một timeout không chứng minh document chưa được ghi, và retry mù quáng có thể tạo tác dụng phụ hoặc ghi đè thay đổi mới.

Các biện pháp:

- Dùng `_id` ổn định hoặc idempotency key phù hợp để nhận diện lệnh nghiệp vụ.
- Với tạo duy nhất, cân nhắc `op_type=create` và xử lý 409 theo chính sách.
- Với cập nhật cạnh tranh, dùng `if_seq_no`/`if_primary_term` hoặc version từ nguồn khi phù hợp.
- Đọc lại trạng thái thực tế trước khi quyết định retry; phân biệt lỗi mạng/timeout với lỗi mapping, quyền hoặc xung đột.
- Cấu hình client request timeout theo mức chờ hợp lý, nhưng **không coi tăng timeout là cách sửa mọi vấn đề refresh**.

## 10. Refresh **không phải** flush, commit, fsync, replication hay snapshot

Một nguồn nhầm lẫn phổ biến là xem `refresh=true` như lời hứa dữ liệu đã được “ghi chắc xuống đĩa” và có thể khôi phục sau mọi thảm họa. Điều đó không đúng.

| Cơ chế | Câu hỏi nó giải quyết | Liên quan |
|---|---|---|
| **Refresh** | Searcher có thể nhìn thấy các thay đổi mới chưa? | Search visibility, Lucene reader/segment |
| **Translog + durability policy** | Thao tác gần đây được bảo vệ trước sự cố theo chính sách nào? | Translog, fsync, `index.translog.durability` |
| **Flush / Lucene commit** | Vòng đời commit và translog được quản lý thế nào? | Segment commit, translog generation |
| **Replication** | Có bao nhiêu bản sao shard có thể duy trì/phục hồi dữ liệu? | Primary, in-sync replicas, shard availability |
| **Snapshot** | Có bản sao dữ liệu độc lập để khôi phục khi mất index/cluster không? | Repository, snapshot/restore |

Elasticsearch thường có chính sách translog durability phù hợp để bảo vệ write response, nhưng đây là vấn đề **khác** refresh. Chuyển từ `false` sang `true` không tự tăng số replica, không thay đổi bảo đảm commit của nguồn dữ liệu giao dịch, không tạo backup và không làm một batch nhiều document thành giao dịch nguyên tử.

### 10.1. `wait_for_active_shards` cũng không phải refresh

Tham số `wait_for_active_shards` thuộc điều kiện **bản sao shard đang hoạt động trước khi bắt đầu ghi**, còn `refresh=wait_for` thuộc điều kiện **search visibility sau khi ghi**. Tên cùng chứa `wait_for` nhưng đối tượng chờ hoàn toàn khác.

Ví dụ:

```http
PUT /refresh_modes_lab/_doc/order-policy?wait_for_active_shards=1&refresh=wait_for
{
  "status": "new",
  "message": "Wait for shard availability and search visibility",
  "created_at": "2026-11-29T09:05:00Z"
}
```

Trong lab một primary không replica, `wait_for_active_shards=1` yêu cầu primary active trước khi thực hiện; `refresh=wait_for` chờ thay đổi có thể được tìm sau write. Hai điều kiện độc lập, và cả hai **không thay thế snapshot**.

## 11. Khi cần read-after-write, hãy xác định đang **đọc bằng API nào**

Không phải mọi chức năng “ghi rồi đọc ngay” đều cần refresh:

| Hành vi của ứng dụng | Đọc bằng | Gợi ý |
|---|---|---|
| Tạo đơn hàng rồi mở trang chi tiết theo ID | `GET /_doc/id`, realtime mặc định | Có thể dùng `refresh=false` nếu chỉ cần lấy theo ID |
| Tạo đơn hàng rồi mở danh sách lọc theo trạng thái | `_search` | Cân nhắc `refresh=wait_for` nếu cần thấy ngay |
| Lưu một thay đổi trên form rồi kiểm tra bằng GET | Realtime GET | Không ép refresh chỉ vì kiểm tra theo ID |
| Lưu và chạy aggregation mới | `_search` + aggregations | Nếu phải tính cả thay đổi mới, chờ refresh phù hợp |
| Ghi batch và đưa dữ liệu mới vào dashboard | Bulk + search | Chờ refresh ở ranh giới batch hoặc cutover, không ép từng item |
| Truy vấn bằng scroll/PIT đã mở trước ghi | Snapshot ngữ cảnh tìm kiếm cũ | Có thể **không** thấy write mới dù index vừa refresh; phải tạo search context mới |
| Chốt đơn hoặc trừ tồn kho chính thức | Nguồn dữ liệu giao dịch | Không dựa vào search visibility làm bảo đảm tính giao dịch |

**Pitfall:** Point-in-time (PIT) hoặc scroll bảo toàn góc nhìn dữ liệu tại thời điểm mở ngữ cảnh tìm kiếm. Một refresh xảy ra sau đó không làm ngữ cảnh cũ tự nhìn thấy document mới. Vì vậy, trước khi nghi ngờ refresh lỗi, hãy chắc chắn request search đang tạo một ngữ cảnh mới phù hợp.

### 11.1. Với tìm kiếm toàn văn và relevance

Analyzer, BM25, Query DSL, filter và sorting chỉ có tác dụng đối với document đã được đưa vào searcher hiện tại. Nếu một document chưa searchable do chưa refresh, tăng boost hoặc đổi query từ `match` sang `term` **không khắc phục** nguyên nhân visibility.

Ngược lại, nếu đã refresh nhưng query vẫn không thấy document, cần kiểm tra mapping, analyzer, giá trị đã index, index/alias đích, routing, quyền và điều kiện filter. Refresh không bảo đảm một document sẽ khớp **mọi truy vấn**.

## 12. Ứng dụng Java API Client và Spring Data Elasticsearch

Java API Client cho phép truyền refresh policy khi gọi các API hỗ trợ. Ví dụ dưới đây giả định đã có `ElasticsearchClient client` kết nối tới cluster và index `refresh_modes_lab` ở trạng thái sẵn sàng.

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch.core.IndexResponse;
import java.io.IOException;
import java.util.Map;

public class OrderSearchWriter {
    private final ElasticsearchClient client;

    public OrderSearchWriter(ElasticsearchClient client) {
        this.client = client;
    }

    public IndexResponse writeAndWaitForSearch() throws IOException {
        Map<String, Object> order = Map.of(
            "status", "new",
            "message", "Created from Java client",
            "created_at", "2026-11-29T09:06:00Z"
        );

        return client.index(i -> i
            .index("refresh_modes_lab")
            .id("java-order-1")
            .refresh(Refresh.WaitFor)
            .document(order)
        );
    }
}
```

Ví dụ dùng enum `Refresh.WaitFor` trong dòng Elasticsearch Java API Client tương thích; tên package/phương thức cần được đối chiếu với phiên bản client của dự án. Đoạn mã **không khởi tạo client** và chỉ tập trung vào refresh policy của thao tác ghi.

### 12.1. Nên chọn policy ở tầng nào?

- **Repository/service ghi dữ liệu:** mặc định ưu tiên write nhanh, ví dụ không buộc refresh cho mọi thao tác.
- **Use case cần kết quả search ngay:** đặt policy cụ thể `wait_for` cho đúng request/batch.
- **Tầng kiểm thử tích hợp:** dùng `wait_for` hoặc refresh có kiểm soát để assertion không phụ thuộc polling/sleep cứng.
- **Pipeline ingest số lượng lớn:** quản lý batch, throughput và thời điểm search visibility như một phần của quy trình vận hành.

Với Spring Data Elasticsearch, cách cấu hình refresh policy có thể nằm ở operations/template hoặc request tùy phiên bản thư viện. Hãy đối chiếu API được hỗ trợ ở phiên bản đang dùng; không giả định mọi lời gọi `repository.save(...)` đều có tham số `refresh=wait_for` trực tiếp.

### 12.2. Không dùng `Thread.sleep(1000)` làm bảo đảm

Ví dụ chống mẫu:

```java
repository.save(order);
Thread.sleep(1000); // Không bảo đảm đã có refresh trên mọi môi trường
// search rồi kỳ vọng chắc chắn thấy order
```

Giả định “ngủ đúng một giây” có thể thất bại khi interval khác, index ít được search, cluster chậm, refresh interval bị vô hiệu hoặc request gửi ngay sau một chu kỳ. Đồng thời còn làm test chậm không cần thiết. Dùng refresh policy/explicit refresh hoặc thiết kế polling với timeout và thông báo lỗi rõ ràng khi thật sự cần kiểm tra tính hội tụ của hệ thống.

## 13. Quan sát và chẩn đoán độ trễ refresh

Một số API hữu ích trên index thử nghiệm:

```http
GET /refresh_modes_lab/_settings?include_defaults=true

GET /refresh_modes_lab/_stats/refresh,segments,indexing,search?pretty

GET /_cluster/health/refresh_modes_lab?pretty

GET /_cat/shards/refresh_modes_lab?v=true&h=index,shard,prirep,state,node
```

`_stats` giúp xem các bộ đếm/thời gian liên quan đến refresh và các hoạt động khác; `_settings` cho biết interval; health/shard API giúp kiểm tra tình trạng shard. Cần quan sát **theo thời gian** thay vì suy ra quá nhiều từ một snapshot số liệu.

| Triệu chứng | Giả thuyết kiểm tra | Hướng xử lý |
|---|---|---|
Write 201 nhưng `_search` chưa có hit | Chưa refresh, hoặc query/filter chưa phù hợp | Kiểm tra realtime GET, mapping và chính sách refresh |
Realtime GET thấy status mới, search còn status cũ | Searcher chưa thấy phiên bản update mới | Chờ refresh/áp dụng policy ở nơi thực sự cần |
Delete thành công nhưng search vẫn có hit | Chưa refresh hoặc search context cũ | Dùng search mới sau refresh; kiểm tra PIT/scroll |
`wait_for` chờ lâu | Interval dài, `-1`, shard/load chậm | Xem settings, shard health và latency; cân nhắc policy |
Nhiều `forced_refresh: true` | Tải chờ cao, listener giới hạn hoặc refresh được buộc bởi request | Gom bulk, giảm concurrent waits, xem lại tần suất policy |
Indexing throughput giảm khi mỗi write dùng `true` | Quá nhiều refresh và small segments | Dùng `false`/`wait_for` theo nhu cầu; gom batch |
Test thất bại ngẫu nhiên sau `refresh=false` | Test phụ thuộc lịch refresh | Dùng `wait_for`/explicit refresh thay vì sleep |
Bulk trả HTTP 200 nhưng thiếu document | Một số item bị lỗi, hoặc chưa refresh | Kiểm tra `errors` và item status trước khi xử lý visibility |
Search vẫn không thấy sau `wait_for` | Sai index/alias, filter, analyzer, permission, PIT cũ hoặc write lỗi | Kiểm tra response và đích truy vấn; không chỉ tăng interval |

### 13.1. Phân biệt vấn đề refresh với vấn đề routing/replica

Nếu index có nhiều primary/replica, request ghi được route tới shard group của document. Nếu search dùng alias khác, routing bị giới hạn hoặc có shard failure, kết quả có thể khác kỳ vọng. **Refresh chỉ giải quyết visibility của thay đổi đã ghi trong phạm vi những shard thích hợp**, không sửa lỗi chọn sai index hoặc bảo đảm rằng mọi shard đều khỏe.

Nếu `_search` báo shard failures hoặc timeout, cần xem phần `_shards`, cluster health và response lỗi trước khi kết luận là refresh chưa chạy.

## 14. Thiết kế hiệu năng: tổng thời gian không chỉ là latency của write

Một luồng người dùng thường gồm:

```text
Client click Save
       |
       v
Elasticsearch write ----> (indexing/replication)
       |
       +-- refresh=false    -> response sớm hơn, search có thể chờ
       |
       +-- refresh=true     -> refresh ngay, response sau refresh
       |
       +-- refresh=wait_for -> chờ refresh tiếp theo, response khi visible
       |
       v
Search/aggregation tiếp theo
       |
       v
Giao diện hiển thị kết quả
```

Nếu use case bắt buộc **search thấy thay đổi trước khi UI kết thúc bước lưu**, nên tối ưu **toàn bộ thời gian từ save đến query thấy dữ liệu**, không chỉ đo P50 latency của lệnh index. Ví dụ `refresh=false` có thể trả write nhanh hơn nhưng ứng dụng lại phải polling search; tổng trải nghiệm đôi khi tệ hơn `wait_for`.

Ngược lại, với hệ thống ingest log/telemetry hàng chục nghìn event/giây, bắt mọi event chờ refresh là lãng phí nếu dashboard chấp nhận dữ liệu trễ vài giây. Hãy đặt SLA visibility theo từng luồng thay vì ép một policy cho toàn bộ service.

### 14.1. Dấu hiệu cần benchmark

- Tỉ lệ write/s, số request `wait_for` đang mở, số lần forced refresh.
- P50/P95/P99 write latency theo từng policy.
- Refresh total/time, segment count, merge cost, CPU/I/O và search latency.
- Index size, số shard, số replica, sức tải concurrent ingest/search.
- Thời gian từ một event được xác nhận ghi tới khi query nghiệp vụ tìm được nó.

Với benchmark công bằng, dùng dữ liệu đại diện, warm-up hợp lý, cùng cluster conditions, cùng batch size và số shard. Không so sánh chỉ bằng một document trong lab rồi kết luận `true` hoặc `wait_for` luôn nhanh hơn.

## 15. Quy tắc quyết định nhanh

| Yêu cầu | Policy khởi điểm | Kiểm tra trước khi chọn |
|---|---|---|
| Ingest log và metrics liên tục | `refresh=false` | Dashboard chịu trễ bao lâu? |
| Bulk import rồi công bố một dataset | `false` trong ingest, refresh/chờ ở cuối | Đã xử lý mọi lỗi item và bật lại interval chưa? |
| Tạo document và ngay lập tức **search** theo filter | `refresh=wait_for` | Interval, latency, số request đồng thời |
| Tạo document và ngay lập tức **GET theo ID** | `refresh=false` thường đủ | Có cần search/aggregation nào xen vào không? |
| Một thao tác test cần thấy kết quả ngay, index không có periodic refresh | `refresh=true` hoặc explicit `_refresh` | Chỉ dùng trong phạm vi test cụ thể |
| Cập nhật trạng thái rồi reload search dashboard | `refresh=wait_for` cho thao tác quan trọng | Có nhiều writer hoặc policy UX khác không? |
| Công cụ admin yêu cầu refresh mọi shard index | `POST /index/_refresh` với cân nhắc | Phạm vi tác động và tài nguyên |
| Nhu cầu dữ liệu bền vững qua sự cố | Không giải quyết bằng refresh | Replication, translog, snapshot, restore |

## 16. Sai lầm phổ biến

**Sai lầm 1 — “HTTP 201 là search đã thấy ngay.”** Ghi thành công và search visibility là hai mốc khác nhau.

**Sai lầm 2 — “GET theo ID thấy nhưng search không thấy nghĩa là mất replica.”** Trước hết hãy kiểm tra refresh và loại API đọc; realtime GET có cơ chế khác search.

**Sai lầm 3 — “`refresh=false` nghĩa là index không bao giờ refresh.”** Periodic refresh hoặc refresh khác vẫn có thể xảy ra.

**Sai lầm 4 — “`refresh=true` làm dữ liệu bền vững hơn.”** Refresh liên quan tới searcher; không thay thế durability, replication hoặc snapshot.

**Sai lầm 5 — “`refresh=wait_for` luôn chờ chính xác 1 giây.”** Nó chờ refresh thực tế; interval/môi trường/tải làm thời gian biến động.

**Sai lầm 6 — “`wait_for` không bao giờ buộc refresh.”** Listener limit có thể khiến request phải force refresh.

**Sai lầm 7 — “Tắt periodic refresh rồi dùng `wait_for` cho mọi request.”** Có thể gây request chờ vô hạn nếu không có refresh khác.

**Sai lầm 8 — “Dùng `refresh=true` cho mọi item trong bulk là tốt nhất.”** Mở searcher quá thường xuyên có thể làm indexing/search tốn tài nguyên; nên thiết kế theo batch.

**Sai lầm 9 — “`Thread.sleep(1000)` đảm bảo search nhìn thấy dữ liệu.”** Không có SLA như vậy khi interval, search activity và cluster load thay đổi.

**Sai lầm 10 — “Một refresh làm mọi search context cũ thấy dữ liệu mới.”** PIT/scroll đã mở có thể giữ góc nhìn trước refresh.

**Sai lầm 11 — “Bulk HTTP 200 nghĩa là toàn bộ document đã ghi và searchable.”** Cần kiểm tra từng item trước khi bàn tới visibility.

**Sai lầm 12 — “Search không thấy document thì chỉ cần refresh mạnh hơn.”** Cần xét query, mapping, analyzer, alias, routing, quyền và lỗi shard.

## 17. Bài tập thực hành

### Bài 1 — Chứng minh GET khác `_search`

Tạo `refresh_modes_lab` với periodic refresh tắt; ghi `order-false` bằng `refresh=false`, gọi realtime GET và search theo `_id` trước khi refresh. Sau đó gọi `POST /_refresh` rồi tìm lại.

**Kết quả mong đợi:** hiểu tại sao GET có thể thấy sớm hơn search; refresh thay đổi khả năng tìm kiếm chứ không tạo lại document.

### Bài 2 — `refresh=true` không phụ thuộc periodic refresh

Giữ `index.refresh_interval=-1`, ghi `order-true` với `refresh=true`. Search ngay sau response; ghi lại thời gian và trạng thái.

**Kết quả mong đợi:** phân biệt policy của request và setting định kỳ. Đồng thời giải thích vì sao không nên dùng `true` cho từng item của ingest rất lớn.

### Bài 3 — `wait_for` phải có refresh để chờ

Bật `index.refresh_interval=1s` trước; ghi `order-wait` với `refresh=wait_for`, ngay sau đó search. Giải thích vì sao không thực hiện thử nghiệm tuần tự này khi periodic refresh vẫn là `-1`.

**Kết quả mong đợi:** hiểu sự kiện mà `wait_for` đang chờ và rủi ro request treo.

### Bài 4 — Quan sát cập nhật và xóa

Cập nhật `status` của `order-wait` sang `confirmed` với `refresh=wait_for` rồi tìm theo status. Xóa document với `refresh=wait_for` và kiểm tra cả GET theo ID lẫn `_search`.

**Kết quả mong đợi:** phân biệt trạng thái tìm kiếm của phiên bản mới và bản cũ trước/sau refresh.

### Bài 5 — Kiểm tra Bulk API

Gửi hai item hợp lệ qua `_bulk?refresh=wait_for` và một item cố ý sai mapping trong môi trường test. Kiểm tra `errors`, trạng thái từng item, số hit tìm thấy sau khi bulk trả response.

**Kết quả mong đợi:** biết chính sách refresh không làm một item lỗi trở nên hợp lệ; hiểu bulk có thể thành công một phần.

### Bài 6 — Chọn chính sách theo workload

Với ba luồng: ingest log 20.000 event/giây, lưu đơn hàng rồi mở trang chi tiết theo ID, tạo nhãn rồi lập tức lọc trong bảng danh sách, hãy chọn policy và mô tả SLA visibility.

**Kết quả mong đợi:** tránh dùng một refresh policy cho tất cả; nêu rõ khi nào realtime GET đủ, khi nào search phải chờ.

### Bài 7 — Đo hiệu năng có kiểm soát

Trong cluster test, tạo nhiều batch với cùng kích thước và so sánh `false`, `true` và `wait_for`. Thu thập refresh statistics, segment count, throughput, p95 latency và search visibility latency.

**Kết quả mong đợi:** giải thích đánh đổi bằng dữ liệu đo, không dựa vào một run đơn lẻ hoặc thời gian sleep cố định.

## 18. Câu hỏi tự kiểm tra

1. Vì sao index response thành công chưa đủ để khẳng định `_search` đã thấy document?
2. Realtime GET khác search như thế nào?
3. `refresh=false` ảnh hưởng một request hay tắt periodic refresh của index?
4. `refresh=true` chủ động làm gì trước khi trả response?
5. `refresh=wait_for` đợi điều kiện nào? Nó có luôn tránh forced refresh không?
6. Setting `index.refresh_interval` khác tham số `refresh` trên write như thế nào?
7. Vì sao giá trị mặc định về interval không nên được coi là SLA một giây?
8. Điều gì có thể xảy ra khi `refresh_interval=-1` và request dùng `refresh=wait_for`?
9. Khi nào nên dùng `POST /index/_refresh` thủ công?
10. Vì sao `refresh=true` trên mỗi document có thể ảnh hưởng tới segment và merge?
11. Update và delete `refresh=false` có thể tạo tình huống gì với search?
12. Tại sao bulk HTTP 200 không đồng nghĩa tất cả item thành công?
13. Vì sao `wait_for_active_shards` và `refresh=wait_for` không phải cùng một điều kiện?
14. Nếu client timeout khi đợi `wait_for`, có thể kết luận document chưa được ghi không?
15. Vì sao PIT/scroll đã mở từ trước có thể không thấy dữ liệu dù refresh xong?
16. Refresh có thay thế translog, fsync, replication, flush hay snapshot không?
17. Với luồng lưu rồi GET theo ID, tại sao không nhất thiết cần `wait_for`?
18. Khi search vẫn không có hit sau refresh, bạn sẽ kiểm tra những yếu tố nào khác?
19. Vì sao gom một bulk request thường hợp lý hơn hàng nghìn request `wait_for` riêng lẻ?
20. Các chỉ số nào cần đo để đánh giá refresh policy trên production-like workload?

## 19. Tổng kết và hướng học tiếp

**`refresh=false`** là lựa chọn phù hợp cho nhiều luồng ghi vì không yêu cầu refresh riêng và không bắt write chờ searcher. **`refresh=true`** chủ động refresh các shard liên quan trước khi hoàn tất request, hữu ích ở tình huống ít ghi nhưng cần nhìn thấy ngay. **`refresh=wait_for`** chờ refresh thực tế làm thay đổi có thể tìm kiếm, thường là điểm cân bằng tốt cho những use case read-after-write qua `_search`; tuy vậy, phải xét interval, listener limit và số request đang chờ.

Khi kết hợp document operations với Query DSL, aggregation, BM25, vector search hay dashboard, hãy nhớ **search chỉ có thể xét dữ liệu đã hiển thị trong searcher đang dùng**. Nhưng refresh không kiểm soát tính đúng của query, mapping, shard routing hoặc tính bền vững của dữ liệu. Từ đây nên học sâu thêm về translog/flush, Lucene segments, primary–replica replication, bulk indexing, refresh interval tuning và kiểm thử search latency bằng Java hoặc Spring Data Elasticsearch. Mục tiêu là chọn chính sách **đủ đúng cho trải nghiệm người dùng, đủ tiết kiệm cho hệ thống và có thể kiểm chứng bằng thí nghiệm**.

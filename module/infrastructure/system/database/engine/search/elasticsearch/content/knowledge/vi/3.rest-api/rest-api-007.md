# Phân biệt API quản trị, API tìm kiếm và CAT API trong Elasticsearch

Elasticsearch cung cấp REST API qua HTTP để tạo và quản lý index, ghi document, tìm kiếm toàn văn, tính toán aggregation, kiểm tra shard, giám sát cluster và thực hiện nhiều tác vụ khác. Khi lập trình với Java hoặc Spring Data Elasticsearch, hay khi xử lý sự cố trong Kibana Dev Tools, điều quan trọng là chọn API theo **mục đích của thao tác**, **định dạng kết quả cần dùng** và **quyền truy cập**.

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, kiến thức REST API là nền tảng cho việc học mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, tối ưu truy vấn, quản trị shard, bảo mật và sao lưu. Bài này tập trung vào ba nhóm thường dễ bị nhầm: **API quản trị (administration/management APIs)**, **API tìm kiếm (search APIs)** và **CAT API (compact and aligned text APIs)**.

Sau bài học, bạn có thể:

- Nhìn một endpoint và giải thích nó dùng để quản lý tài nguyên, truy vấn dữ liệu hay quan sát nhanh trạng thái hệ thống.
- Chọn REST API JSON phù hợp cho backend/monitoring và dùng CAT API đúng ngữ cảnh chẩn đoán của con người.
- Đọc các trường quan trọng trong phản hồi, phân biệt trạng thái HTTP với trạng thái cluster/shard.
- Thực hành trên cùng một index, đối chiếu kết quả của quản trị, tìm kiếm và CAT.
- Chọn quyền truy cập tối thiểu khi kết nối từ Java, Spring Data Elasticsearch và công cụ vận hành.

> **Phạm vi phiên bản:** Các ví dụ dùng những API phổ biến trong Elasticsearch 8.19 và 9.x ở chế độ self-managed hoặc môi trường có hỗ trợ tương đương. Tên endpoint, thông số, entitlement và API khả dụng trên Elastic Cloud Serverless phải đối chiếu với tài liệu **đúng phiên bản/loại triển khai** đang dùng. Ví dụ được viết cho **Kibana Dev Tools → Console**.

## 1. Bản đồ các nhóm Elasticsearch REST API

Một request thường gồm **HTTP method**, **endpoint**, **query parameters**, **body** tùy chọn và **credentials**. Phản hồi thường là JSON, kèm mã HTTP, nhưng CAT API mặc định trả văn bản dạng bảng.

```text
Ứng dụng / Công cụ vận hành
            |
            | HTTPS + xác thực + phân quyền
            v
      Elasticsearch REST API
            |
            +-- Quản trị (cluster / index / mapping / snapshot ...)
            |      +-- GET  /_cluster/health
            |      +-- PUT  /lesson_index
            |      +-- GET  /lesson_index/_mapping
            |      +-- PUT  /lesson_index/_settings
            |
            +-- Tìm kiếm và phân tích dữ liệu
            |      +-- GET  /lesson_index/_search
            |      +-- POST /lesson_index/_msearch
            |      +-- GET  /lesson_index/_count
            |
            +-- CAT (bảng chẩn đoán cho con người)
                   +-- GET /_cat/health?v=true
                   +-- GET /_cat/indices?v=true
                   +-- GET /_cat/shards?v=true
```

| Tiêu chí | API quản trị | API tìm kiếm | CAT API |
|---|---|---|---|
| Mục đích chính | Xem, tạo, cấu hình và điều hành tài nguyên Elasticsearch | Truy vấn document, tính relevance score và phân tích dữ liệu | Xem nhanh dữ liệu vận hành ở dạng bảng gọn |
| Đối tượng thường dùng | Administrator, DevOps/SRE, pipeline triển khai, dịch vụ cấu hình | Backend, ứng dụng tìm kiếm, dữ liệu/analytics, Java client | Người vận hành, người học thao tác Console/terminal |
| Endpoint tiêu biểu | `/_cluster/health`, `/{index}/_mapping`, `/{index}/_settings`, `/_snapshot` | `/{index}/_search`, `/{index}/_count`, `/{index}/_msearch` | `/_cat/indices`, `/_cat/nodes`, `/_cat/shards` |
| Định dạng trả về | JSON có cấu trúc; một số thao tác chủ yếu xác nhận thành công | JSON có `hits`, `aggregations`, `_shards`, thời gian truy vấn | Văn bản theo cột mặc định; có thể yêu cầu `format=json` nhưng vẫn dành cho người đọc |
| Có thể thay đổi hệ thống? | **Có** với API ghi/cấu hình; cũng có nhiều API chỉ đọc | Truy vấn thông thường **không sửa document**; API search không phải đường ghi dữ liệu | Các endpoint CAT thông dụng là công cụ quan sát, không dùng để sửa tài nguyên |
| Dùng làm giao diện trong ứng dụng? | Có, nếu cần quản trị và kiểm soát quyền nghiêm ngặt | **Có**, đây là đường chính để lấy dữ liệu tìm kiếm | **Không nên**: Elastic thiết kế CAT cho con người, khuyên ứng dụng sử dụng JSON API tương ứng |

**Lưu ý về cách phân loại:** Đây là ba **nhóm chức năng phục vụ cách chọn API**, không phải ba tập endpoint tách biệt tuyệt đối trong tài liệu. API ghi document như `PUT /{index}/_doc/{id}` và `POST /_bulk` thuộc nhóm Document/Bulk APIs; chúng phục vụ lập chỉ mục, không được gộp nhầm thành API tìm kiếm chỉ vì cùng thao tác trên dữ liệu. Một API như `GET /_cluster/health` là **quản trị dạng chỉ đọc**, còn `PUT /_cluster/settings` là **quản trị có thay đổi cấu hình**.

## 2. API quản trị: điều hành cluster, node và index

### 2.1. Quản trị ở cấp cluster và node

| Nhu cầu thực tế | Endpoint mẫu | Ý nghĩa |
|---|---|---|
| Kiểm tra cluster có đủ primary/replica shard hay không | `GET /_cluster/health` | Trả JSON trạng thái `green`/`yellow`/`red` và số shard |
| Xác định vì sao shard chưa được cấp phát | `POST /_cluster/allocation/explain` | Giải thích quyết định phân bổ shard |
| Xem các tác vụ đang chờ xử lý | `GET /_cluster/pending_tasks` | Phục vụ chẩn đoán cluster |
| Kiểm tra thống kê node | `GET /_nodes/stats` | CPU, JVM, heap, filesystem, thread pools… theo API |
| Xem cấu hình cluster | `GET /_cluster/settings` | Đọc các giá trị đã cấu hình; có tùy chọn `include_defaults` |
| Cập nhật cài đặt cluster | `PUT /_cluster/settings` | Thay đổi setting động; tác động hệ thống nên phải có quyền và quy trình kiểm soát |

Ví dụ quan sát health:

```http
GET /_cluster/health
```

Một phản hồi minh họa đã lược bớt trường:

```json
{
  "cluster_name": "es-learning",
  "status": "yellow",
  "number_of_nodes": 1,
  "active_primary_shards": 2,
  "active_shards": 2,
  "unassigned_shards": 2
}
```

Ý nghĩa màu health:

- **Green:** tất cả primary và replica shards được cấp phát.
- **Yellow:** primary shards đã được cấp phát nhưng còn replica shards chưa được cấp phát. Trong lab một node, replica không thể được đặt cùng node với primary nên tình trạng này thường gặp.
- **Red:** có ít nhất một primary shard không được cấp phát; dữ liệu hoặc khả năng truy cập một số index có thể bị ảnh hưởng.

Màu health là **trạng thái vận hành được ghi trong nội dung JSON**, không phải mã HTTP. Ví dụ request `GET /_cluster/health` vẫn có thể trả **HTTP 200** trong khi `status` là `yellow` hoặc `red`.

### 2.2. Quản trị ở cấp index và mapping

| Nhu cầu | REST API | Kiểu thao tác |
|---|---|---|
| Tạo index cùng mapping và settings | `PUT /articles` | Ghi cấu hình |
| Xem mapping | `GET /articles/_mapping` | Đọc |
| Thêm trường mapping được phép | `PUT /articles/_mapping` | Ghi cấu hình, có giới hạn thay đổi kiểu dữ liệu trường đã tồn tại |
| Xem index settings | `GET /articles/_settings` | Đọc |
| Thay đổi settings động | `PUT /articles/_settings` | Ghi cấu hình, chỉ hỗ trợ các setting có thể thay đổi |
| Xem thống kê index | `GET /articles/_stats` | Đọc |
| Quản lý index alias | `POST /_aliases`, `GET /_alias` | Ghi/đọc alias |
| Cấu hình snapshot repository | `PUT /_snapshot/{repository}` | Quản trị backup |
| Xóa index | `DELETE /articles` | Thao tác phá hủy dữ liệu, chỉ làm khi được phê duyệt trong hệ thống thật |

Không phải mọi API quản trị đều làm thay đổi dữ liệu. Hãy phân biệt **đọc trạng thái/cấu hình** với **thay đổi cấu hình** và **xóa tài nguyên**. Đồng thời, một request trả `"acknowledged": true` chỉ phản ánh xác nhận của thao tác theo hợp đồng API; với thao tác tạo index, cần xem thêm `shards_acknowledged` và trạng thái index nếu phải đảm bảo shard đã hoạt động.

### 2.3. Các câu hỏi quản trị thường gặp

**Tại sao index bị yellow?** Bắt đầu bằng `GET /_cluster/health/{index}` rồi dùng `GET /_cat/shards/{index}` để nhìn nhanh; nếu cần giải thích chính xác cơ chế phân bổ, dùng `POST /_cluster/allocation/explain`.

**Mapping đang định nghĩa field là gì?** Sử dụng `GET /{index}/_mapping`. CAT indices cho biết tình trạng index, không liệt kê chi tiết analyzer, kiểu `text`/`keyword`/`dense_vector` hay cấu hình field.

**Cluster đang thiếu dung lượng hay quá tải?** Sử dụng `GET /_nodes/stats` hoặc API thống kê liên quan cho hệ thống giám sát; CAT nodes/allocation có ích khi nhìn nhanh bằng mắt.

## 3. API tìm kiếm: truy vấn document và tính toán aggregation

Search API lấy dữ liệu theo điều kiện, sắp xếp, tính `_score` và tổng hợp thông tin; nó đóng vai trò trung tâm trong các ứng dụng tìm kiếm toàn văn, tìm kiếm có bộ lọc và vector search.

### 3.1. Các endpoint tìm kiếm thường dùng

| Endpoint | Mục đích | Tình huống |
|---|---|---|
| `GET /articles/_search` hoặc `POST /articles/_search` | Tìm document theo Query DSL | Search box, filter, relevance ranking |
| `GET /articles/_count` hoặc `POST /articles/_count` | Đếm số document khớp query | Hiển thị số kết quả, báo cáo số lượng |
| `POST /articles/_msearch` | Gửi nhiều truy vấn trong một HTTP request, body theo NDJSON | Trang dashboard có nhiều vùng search |
| `GET /articles/_explain/{id}` | Giải thích tại sao một document khớp và được chấm điểm | Phân tích relevance score |
| `POST /articles/_search` với `aggs` | Nhóm, đếm, tổng hợp trên tập kết quả | Thống kê theo topic, thời gian, giá trị |
| `GET /articles/_search` với `knn` | Tìm kiếm láng giềng gần trong không gian vector | Semantic/vector search khi đã có embedding |

Không nên dùng `GET /_search` không chỉ định index khi ứng dụng chỉ cần một tập dữ liệu cụ thể: request có thể tìm trên nhiều index ngoài dự định. Hãy nhắm đến index, data stream hoặc alias phù hợp để kiểm soát phạm vi và quyền.

### 3.2. Ví dụ Query DSL và trường phản hồi

```http
GET /articles/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Elasticsearch" } }
      ],
      "filter": [
        { "term": { "topic": "search" } }
      ]
    }
  },
  "size": 10
}
```

Diễn giải:

- `match` xử lý truy vấn full-text trên field đã được phân tích, phù hợp cho từ khóa văn bản.
- `term` yêu cầu giá trị term khớp chính xác với token đã lập chỉ mục; ở ví dụ này, `topic` nên có mapping `keyword`.
- `must` đóng góp vào điều kiện khớp và có thể ảnh hưởng `_score`; `filter` kiểm tra điều kiện mà không tính điểm relevance.
- `size` giới hạn số hit được trả về; nếu phân trang sâu phải xem giới hạn `from`/`size` và lựa chọn `search_after`.

Phản hồi `_search` thường chứa những thành phần:

```json
{
  "took": 4,
  "timed_out": false,
  "_shards": {
    "total": 1,
    "successful": 1,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 1,
      "relation": "eq"
    },
    "max_score": 0.3,
    "hits": [
      {
        "_index": "articles",
        "_id": "1",
        "_score": 0.3,
        "_source": {
          "title": "Học tìm kiếm với Elasticsearch",
          "topic": "search"
        }
      }
    ]
  }
}
```

Đây là **phản hồi minh họa**, không phải giá trị điểm số cố định. `_score` tùy thuộc analyzer, thống kê index, thuật toán chấm điểm và truy vấn. Cần đọc:

- `hits.hits`: document trả về cùng metadata và dữ liệu `_source` (nếu được yêu cầu/trả về).
- `hits.total.value` và `hits.total.relation`: số hit được đếm; mặc định Elasticsearch có tối ưu theo ngưỡng tổng số hit, vì vậy muốn lấy số chính xác cho trường hợp nhiều kết quả hãy cân nhắc `track_total_hits: true` hoặc `_count`.
- `aggregations`: các kết quả tổng hợp khi có `aggs` trong query.
- `took`, `timed_out`, `_shards.failed`: các tín hiệu về thực thi truy vấn. HTTP 200 không có nghĩa mọi shard đều thành công trong mọi tình huống.

### 3.3. Search và Count API khác nhau thế nào?

`_search` trả danh sách hit, score, pagination và aggregation; `_count` chỉ trả số document khớp Query DSL (cùng thông tin thực thi shard). Nếu giao diện chỉ cần **số lượng document** thì `_count` thường rõ mục đích hơn.

```http
GET /articles/_count
{
  "query": {
    "term": {
      "topic": "search"
    }
  }
}
```

```json
{
  "count": 2,
  "_shards": {
    "total": 1,
    "successful": 1,
    "skipped": 0,
    "failed": 0
  }
}
```

Phản hồi giả định có hai document thuộc `topic=search`. Dùng `_count` với query để đếm document **đúng điều kiện nghiệp vụ**, thay vì suy từ một cột CAT tên `docs.count`.

## 4. CAT API: bảng chẩn đoán cho con người

**CAT** là viết tắt của **compact and aligned text**. CAT API trình bày thống kê hệ thống thành các cột ngắn gọn, thuận tiện đọc trong Dev Tools hoặc terminal. Elastic nêu rõ CAT API **chỉ nhắm tới con người** và khuyến nghị ứng dụng dùng **JSON API tương ứng**.

### 4.1. Các lệnh CAT hữu ích

| CAT endpoint | Quan sát nhanh điều gì? | API JSON thường dùng khi lập trình |
|---|---|---|
| `GET /_cat/health?v=true` | Dòng tóm tắt health của cluster | `GET /_cluster/health` |
| `GET /_cat/indices?v=true` | Danh sách index, health, shard, docs, storage | `GET /{index}/_stats`, `GET /{index}/_settings`, `GET /_cluster/health/{index}` tùy thông tin cần lấy |
| `GET /_cat/shards?v=true` | Từng primary/replica shard, trạng thái, node chứa | `GET /_cluster/state`, `POST /_cluster/allocation/explain` khi cần JSON/chẩn đoán chi tiết |
| `GET /_cat/nodes?v=true` | Các node và chỉ số vận hành tóm tắt | `GET /_nodes/stats`, `GET /_nodes` |
| `GET /_cat/aliases?v=true` | Alias trỏ đến index nào | `GET /_alias` |
| `GET /_cat/count/{index}?v=true` | Số document hiện có theo cách hiển thị cho người đọc | `GET /{index}/_count` |
| `GET /_cat/segments/{index}?v=true` | Phân bố Lucene segments | `GET /{index}/_segments` |
| `GET /_cat/recovery/{index}?v=true` | Quá trình shard recovery | `GET /{index}/_recovery` |

Một số CAT API không có bản JSON thay thế **một-một**; hãy chọn API quản trị hay thống kê cung cấp đúng trường dữ liệu mà ứng dụng thật sự cần. Khả năng hỗ trợ của từng CAT endpoint có thể khác trên Elastic Cloud Serverless.

### 4.2. Tham số hiển thị của CAT API

```http
GET /_cat
GET /_cat/indices?v=true
GET /_cat/indices?help=true
GET /_cat/indices?v=true&h=health,status,index,pri,rep,docs.count,store.size&s=index:asc
GET /_cat/indices?format=json&h=index,docs.count
```

| Tham số | Công dụng | Ví dụ |
|---|---|---|
| `v=true` | Hiển thị hàng tiêu đề cột | `/_cat/indices?v=true` |
| `h` | Chọn cột xuất ra | `h=index,pri,rep,docs.count` |
| `s` | Sắp xếp theo cột và chiều | `s=index:asc` |
| `help=true` | Xem danh sách cột, ký hiệu rút gọn và mô tả | `/_cat/indices?help=true` |
| `format=json` | Trả các dòng dưới dạng mảng JSON | `/_cat/indices?format=json` |
| `bytes` | Chọn đơn vị hiển thị số byte | `bytes=mb` |

Ví dụ bảng trả về (số liệu minh họa):

```text
health status index        pri rep docs.count store.size
green  open   rest_api_lab 1   0           2      9.7kb
```

**Bẫy thường gặp:** `format=json` chỉ đổi cách trình bày kết quả CAT, **không** có nghĩa trường trả về là hợp đồng dữ liệu phù hợp để các ứng dụng phụ thuộc lâu dài. Thứ tự/cột và cách biểu diễn có thể thay đổi theo câu lệnh hoặc phiên bản; nhiều giá trị là chuỗi đã định dạng cho người xem. Khi viết Java/monitoring, hãy dùng API JSON có schema/định nghĩa của mục đích tương ứng.

### 4.3. Vì sao `docs.count` của CAT indices không đồng nghĩa `_count`?

`GET /_cat/indices` lấy số liệu thấp tầng từ **Lucene**. Cột `docs.count` có thể tính cả **nested documents ẩn** được tạo bên trong Elasticsearch để biểu diễn field `nested` hoặc các kiểu nội bộ khác. Ngược lại, `GET /{index}/_count` được thiết kế để đếm **logical Elasticsearch documents** khớp truy vấn. Ngoài ra, các thao tác gần thời điểm index/refresh có thể tạo chênh lệch trong quan sát.

Ví dụ: người dùng index 1 document sản phẩm có 3 thuộc tính thuộc field `nested`. CAT indices có thể hiển thị nhiều hơn 1 ở `docs.count` do đếm thêm Lucene nested documents, nhưng `GET /products/_count` (mặc định `match_all`) trả **1 document Elasticsearch**. Vì thế:

- **Làm dashboard nghiệp vụ:** dùng `_count` hoặc `_search` cùng Query DSL phù hợp.
- **Quan sát số liệu Lucene/shard:** CAT indices hoặc JSON index stats, đọc đúng ý nghĩa của từng trường.
- **Nhập CAT output vào hệ thống tự động:** cần đổi sang API JSON thích hợp, kể cả khi CAT cũng hỗ trợ `format=json`.

## 5. Thực hành đối chiếu ba nhóm trên một index

Bài thực hành giả định bạn có cluster Elasticsearch hỗ trợ REST API tương ứng, đã kết nối Kibana Dev Tools Console và đăng nhập tài khoản đủ quyền tạo index, ghi document, đọc dữ liệu, xem health/CAT. **Chỉ chạy trên môi trường lab riêng**, không thực thi các thao tác tạo/xóa lên cluster production.

### Bước 1 — API quản trị: tạo index và mapping

```http
PUT /rest_api_lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "topic": {
        "type": "keyword"
      },
      "published_at": {
        "type": "date"
      }
    }
  }
}
```

Ý nghĩa:

- `title: text` phù hợp cho truy vấn `match` và tính relevance score; analyzer mặc định xử lý text.
- `topic: keyword` phù hợp lọc chính xác và `terms aggregation`.
- `published_at: date` hỗ trợ lọc theo khoảng thời gian.
- `number_of_shards: 1` và `number_of_replicas: 0` giúp lab **một node** không bị yellow do replica chưa được gán. **Không mặc định áp dụng replica=0 cho production**, vì khi node lưu primary gặp sự cố có thể mất khả năng phục vụ hoặc dữ liệu nếu không có bản sao/biện pháp phục hồi.

Kiểm tra hai API quản trị dạng đọc:

```http
GET /rest_api_lab/_mapping
GET /rest_api_lab/_settings
```

Kết quả `_mapping` cho thấy kiểu field đúng như đã tạo. `_settings` hiển thị các cài đặt index, kể cả giá trị không xuất hiện trực tiếp trong request ban đầu do được Elasticsearch sinh ra.

### Bước 2 — Document API: lập chỉ mục dữ liệu mẫu

Đây là **Document API**, nhằm bổ sung dữ liệu để search; không phải thao tác CAT.

```http
PUT /rest_api_lab/_doc/1?refresh=wait_for
{
  "title": "Tìm kiếm toàn văn bằng Elasticsearch",
  "topic": "search",
  "published_at": "2026-11-29"
}

PUT /rest_api_lab/_doc/2?refresh=wait_for
{
  "title": "Tổng hợp dữ liệu bằng aggregation",
  "topic": "analytics",
  "published_at": "2026-11-28"
}
```

`refresh=wait_for` chờ một lần refresh để các thay đổi trở nên tìm kiếm được trước khi thực hiện bước tiếp theo. Trong hệ thống ghi dữ liệu liên tục, cần cân nhắc throughput/độ trễ thay vì luôn buộc refresh trên từng request; ví dụ này ưu tiên tính dễ quan sát của lab.

### Bước 3 — Search API: tìm document bằng Query DSL

```http
GET /rest_api_lab/_search
{
  "query": {
    "match": {
      "title": "tìm kiếm"
    }
  },
  "track_total_hits": true,
  "_source": [
    "title",
    "topic",
    "published_at"
  ]
}
```

**Kỳ vọng:** document `_id=1` phù hợp với truy vấn “tìm kiếm”; kết quả `hits.hits` chứa document, `_score` và `_source`. Điểm số cụ thể phụ thuộc analyzer/phiên bản và không nên hard-code vào test.

Tính aggregation theo topic, trên toàn bộ hai document trong index:

```http
GET /rest_api_lab/_search
{
  "size": 0,
  "query": {
    "match_all": {}
  },
  "aggs": {
    "by_topic": {
      "terms": {
        "field": "topic",
        "size": 10
      }
    }
  }
}
```

**Kỳ vọng:** `aggregations.by_topic.buckets` có hai bucket `search` và `analytics`, mỗi bucket `doc_count=1`; `size: 0` nghĩa là không yêu cầu trả về hit trong response, nhưng aggregation vẫn được tính.

Đối chiếu số document:

```http
GET /rest_api_lab/_count
```

**Kỳ vọng:** `count=2` (không có query thì `_count` mặc định đếm toàn bộ document, theo `match_all`).

### Bước 4 — CAT API: xem nhanh cùng index

```http
GET /_cat/indices/rest_api_lab?v=true&h=health,status,index,pri,rep,docs.count,store.size
GET /_cat/shards/rest_api_lab?v=true
GET /_cat/health?v=true
```

**Kỳ vọng:** dòng `rest_api_lab` cho thấy `pri=1`, `rep=0`, `docs.count` gần với số document được index (ở ví dụ không có `nested` thì là 2 sau refresh), cùng trạng thái health và dung lượng index. Ở lab đơn node khỏe mạnh không còn replica đang chờ, health riêng index có thể là green. Health **toàn cluster** vẫn có thể yellow/red do **index khác**; đừng suy ra trạng thái cluster chỉ từ index mẫu.

Nhìn thêm JSON tương đương theo đúng mục đích:

```http
GET /_cluster/health/rest_api_lab
GET /rest_api_lab/_stats?filter_path=indices.*.primaries.docs.count,indices.*.total.store.size_in_bytes
```

Đối chiếu ý nghĩa kết quả:

| Câu hỏi | API chọn | Lý do |
|---|---|---|
| Cluster/index hiện có shard nào chưa cấp phát? | `/_cluster/health` (JSON) hoặc `/_cat/shards` (người đọc) | Khám phá tình trạng quản trị |
| Index có mapping gì để code query? | `/{index}/_mapping` | Trả cấu trúc JSON chính xác về field |
| Tìm bài viết chứa một cụm từ và lấy title? | `/{index}/_search` | Query DSL, hit, score và `_source` |
| Có bao nhiêu bài viết thuộc topic `search`? | `/{index}/_count` với `term` query | Đếm theo quy tắc nghiệp vụ |
| Muốn nhìn danh sách index thật nhanh? | `/_cat/indices` | CAT cho người vận hành |
| Muốn thu thập lượng storage định kỳ bằng code? | `/{index}/_stats` | JSON API với trường số thích hợp |

### Bước 5 — Dọn môi trường lab (tùy chọn)

Khi không cần dữ liệu mẫu nữa, chỉ trong môi trường lab:

```http
DELETE /rest_api_lab
```

Đây là **API quản trị phá hủy index**; không chạy lệnh xóa lên tài nguyên thật hoặc khi index còn dùng chung.

## 6. Chọn API theo từng tình huống thực tế

### Tình huống A — Sản phẩm Spring Boot hiển thị kết quả tìm kiếm

Yêu cầu: người dùng nhập từ khóa, chọn topic, nhìn danh sách bài viết và số lượng kết quả. Backend cần sử dụng `/{index}/_search` cùng `match`, `term`, `from/size` hoặc `search_after` khi phù hợp, và dùng `_count` nếu chỉ cần số lượng. CAT indices **không** trả nội dung document theo query và không thể thay thế Search API.

### Tình huống B — SRE nhận cảnh báo cluster yellow

Yêu cầu: xác định tài nguyên nào có replica chưa cấp phát. Bắt đầu với `/_cluster/health` để thấy tổng thể, sau đó `/_cat/indices?v=true` và `/_cat/shards?v=true` để xem nhanh; dùng `/_cluster/allocation/explain` nếu cần nguyên nhân phân bổ. Công cụ cảnh báo tự động nên dựa vào JSON từ `/_cluster/health` / các API thống kê thích hợp để dễ phân tích và kiểm soát hợp đồng dữ liệu.

### Tình huống C — Ứng dụng cần báo cáo lượng document theo chủ đề

Yêu cầu: đếm bài viết theo `topic`. Sử dụng `_search` với `terms aggregation` nếu cần nhiều nhóm hoặc `_count` với query nếu cần một nhóm. `_cat/indices.docs.count` là thống kê Lucene, không phải kết quả truy vấn điều kiện. Khi dùng index có `nested`/`semantic_text`, sai biệt càng dễ thấy.

### Tình huống D — Chuẩn bị migration mapping và sao lưu

Yêu cầu: kiểm tra mapping và tạo snapshot trước khi thay đổi dữ liệu. Dùng JSON management APIs như `/{index}/_mapping`, `/_snapshot` và API index aliases nếu cần chuyển truy cập từ index cũ sang index mới. Không dùng bảng CAT để suy ra đầy đủ mapping, repository setup, trạng thái hoàn thành của snapshot hay quyền cần thiết.

## 7. Các tham số chung và thực hành gọi REST API

### 7.1. Giới hạn dữ liệu phản hồi

```http
GET /_cluster/health?pretty=true
GET /_nodes/stats?filter_path=nodes.*.jvm.mem.heap_used_percent
GET /rest_api_lab/_search?filter_path=took,hits.total,hits.hits._id,hits.hits._score
```

- `pretty=true` làm JSON dễ đọc khi gỡ lỗi; không cần bật liên tục trong ứng dụng vì tăng kích thước phản hồi.
- `filter_path` lọc trường **trả về** từ REST API, có ích để giảm dữ liệu nhận qua mạng; nó không biến truy vấn đắt thành truy vấn rẻ và không tự thay đổi công việc tìm kiếm bên trong.
- `human=false` (thường là mặc định ở các API thống kê JSON) ưu tiên trường số/đơn vị máy đọc khi có; trong monitoring nên dùng trường dạng `*_in_bytes`, `*_in_millis`… nếu API cung cấp.
- `_source` hoặc `_source_includes`/`_source_excludes` của search dùng khi chỉ cần một phần field trong document; hạn chế truyền dữ liệu không cần thiết.

### 7.2. Gọi từ curl qua HTTPS

Với một cluster self-managed đã bật TLS và API key hợp lệ, ví dụ trong terminal kiểu Bash:

```bash
# Chuẩn bị ES_CA_CERT trỏ tới CA certificate và ES_API_KEY là API key của môi trường lab.
curl --cacert "$ES_CA_CERT" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  "https://localhost:9200/_cluster/health?pretty=true"

curl --cacert "$ES_CA_CERT" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  -X POST "https://localhost:9200/rest_api_lab/_search" \
  -d '{"query":{"match":{"title":"tìm kiếm"}}}'

curl --cacert "$ES_CA_CERT" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  "https://localhost:9200/_cat/indices/rest_api_lab?v=true"
```

`GET` hoặc `POST` đối với `_search` đều được hỗ trợ; khi gọi từ ứng dụng, `POST` thường thuận tiện với JSON body. Không tắt xác minh TLS bằng `-k` hoặc đưa API key vào source code. Hệ thống production nên đặt secret trong kho bí mật/môi trường cấu hình và chỉ cấp quyền cần thiết.

### 7.3. Lưu ý về API security và quyền

Những nhóm thao tác này đòi hỏi **quyền khác nhau** theo endpoint:

| Mục đích | Quyền tham khảo | Điều cần nhớ |
|---|---|---|
| Truy vấn document | Index privilege `read` trên index/alias phù hợp | Thường đủ cho `_search` và `_count` |
| Xem health cluster | Cluster privilege `monitor` (hoặc quyền rộng hơn được API cho phép) | Người dùng có quyền đọc document chưa chắc được đọc health cluster |
| Tạo index | Index privilege `create_index` hoặc `manage` tùy API | Tách tài khoản/lifecycle quản trị khỏi backend tìm kiếm |
| Xem CAT indices | Privilege giám sát trên phạm vi cluster/index theo tài liệu endpoint | CAT không bỏ qua cơ chế authorization |
| Đổi mapping/settings hoặc xóa index | Quyền quản trị index tương ứng | Nên hạn chế trong tài khoản vận hành/pipeline đáng tin cậy |

**Đừng suy quyền chỉ dựa vào HTTP verb.** Một request `GET` có thể yêu cầu `monitor` hoặc `read`, còn một request `PUT` có thể yêu cầu `manage`. API CAT không phải “cửa sau” để truy cập metadata hệ thống khi thiếu quyền.

Trong Java API Client, các đường quản trị thường được gọi qua các nhóm client như `client.cluster()`, `client.indices()`; truy vấn nghiệp vụ qua `client.search(...)`; quản lý document qua `client.index(...)` hoặc bulk helper. Spring Data Elasticsearch cung cấp các thao tác truy vấn và index thông qua `ElasticsearchOperations` / `IndexOperations` tùy phiên bản. Với công cụ báo cáo tự động, tránh viết code parse chuỗi do `/_cat/*` trả về.

Ví dụ hình dung luồng trong Java API Client (lược bỏ tạo client, cấu hình TLS/API key và định nghĩa `Article`):

```java
// Search API: dành cho ứng dụng lấy kết quả document.
SearchResponse<Article> response = client.search(s -> s
        .index("rest_api_lab")
        .query(q -> q.match(m -> m
                .field("title")
                .query("tìm kiếm"))),
    Article.class);

// Có thể đọc response.hits().hits() và hiển thị _source cho người dùng.
// Các thao tác quản trị index/cluster đi qua nhóm client tương ứng,
// sử dụng credential có quyền cao hơn chỉ khi thật sự cần.
```

Đây là đoạn minh họa định hướng API, không phải một chương trình Java độc lập. Khi chạy thật, đối chiếu dependency và phương thức theo bản Elasticsearch Java API Client/Spring Data đang dùng.

## 8. Phân tích lỗi thường gặp

| Biểu hiện | Cách hiểu | Bước kiểm tra |
|---|---|---|
| HTTP `400` | Request/JSON/DSL không hợp lệ hoặc tham số không được chấp nhận | Đọc `error.type` và `error.reason`; đối chiếu API đúng phiên bản |
| HTTP `401` | Thiếu hoặc sai thông tin xác thực | Kiểm tra API key/token, TLS, header |
| HTTP `403` | Đã xác thực nhưng thiếu quyền với thao tác/index | Kiểm tra role và index/cluster privileges |
| HTTP `404` | Index, tài nguyên hoặc route không tồn tại/không được hỗ trợ | Xem tên index, URL, loại triển khai và phiên bản |
| HTTP `409` | Xung đột thao tác/phiên bản trong các API có kiểm soát đồng thời | Đọc nguyên nhân, xử lý xung đột hợp lý thay vì retry mù |
| HTTP `429` | Hệ thống từ chối/tạm hạn chế do tải hoặc áp lực tài nguyên ở một số thao tác | Quan sát node stats, kích thước request; retry có backoff nếu thao tác cho phép |
| Health trong JSON là `yellow` hoặc `red` nhưng HTTP 200 | API đã trả dữ liệu health thành công, trạng thái cluster vẫn cần xử lý | `/_cluster/health`, `/_cat/shards`, `/_cluster/allocation/explain` |
| `_search` trả HTTP 200 nhưng `_shards.failed > 0` | Có shard bị lỗi trong quá trình tìm kiếm | Kiểm tra `_shards.failures` và chính sách xử lý kết quả một phần |
| CAT hiển thị `docs.count` lớn hơn `_count` | Đếm Lucene docs khác đếm logical Elasticsearch docs, có thể liên quan `nested` | Dùng `_count` cho nghiệp vụ, kiểm tra mapping |
| CAT API bị thiếu khi dùng Serverless | Tập API quản trị/quan sát khác self-managed | Dùng danh mục API dành riêng cho Serverless |

Trong tích hợp hệ thống, luôn kiểm tra **mã HTTP**, **cấu trúc JSON** và **trạng thái nghiệp vụ/vận hành** riêng rẽ. Tương tự, không nên tự động xem `"acknowledged": true` là “dữ liệu đã sẵn sàng được tìm kiếm” nếu còn bước refresh hoặc phân bổ shard.

## 9. Những nhầm lẫn nên tránh

1. **“API nào cũng dùng cho ứng dụng được nếu có `format=json`.”** Sai đối với CAT: Elastic định hướng CAT cho việc đọc bằng mắt; JSON API có cấu trúc tương ứng thích hợp hơn cho tích hợp.
2. **“API quản trị luôn là lệnh thay đổi dữ liệu.”** Không đúng: `/_cluster/health`, `/{index}/_mapping` và `/{index}/_stats` là API quản trị dạng chỉ đọc.
3. **“REST API dùng `GET` thì đều thuộc tìm kiếm.”** Sai: `GET /_cat/nodes`, `GET /_cluster/health` và `GET /{index}/_search` có mục đích khác nhau.
4. **“CAT indices đếm chính xác số bản ghi nghiệp vụ.”** Không nhất thiết; `docs.count` còn có thể đếm nested Lucene docs.
5. **“Cluster green thì mọi truy vấn sẽ nhanh và chính xác.”** Không đúng: green phản ánh tình trạng cấp phát shard, không xác nhận chất lượng analyzer, relevance, mapping hay hiệu năng truy vấn.
6. **“Tôi có quyền tìm kiếm thì được thay đổi mapping/index.”** Sai: quyền `read` và quyền quản trị là các privilege khác nhau.
7. **“Search API là cách ghi document.”** Sai: index/write/bulk APIs phục vụ lập chỉ mục; search/query APIs phục vụ đọc và phân tích dữ liệu.

## 10. Bài tự kiểm tra

1. **Ứng dụng cần trả 20 document có `topic=java`, sắp xếp theo relevance.** Chọn API nào?  
   Gợi ý: `/{index}/_search` với Query DSL, `size:20` và mapping phù hợp.
2. **Cần kiểm tra cluster có đang thiếu replica không và hiển thị trạng thái tự động trong dashboard.** Chọn API nào?  
   Gợi ý: `/_cluster/health` (JSON) và thêm shard-level metrics nếu cần.
3. **Muốn liệt kê nhanh tên, health, số shard của các index trong Dev Tools.** Chọn API nào?  
   Gợi ý: `/_cat/indices?v=true&h=index,health,pri,rep`.
4. **Thống kê số bài viết theo category trong báo cáo.** Vì sao không dùng `/_cat/indices.docs.count`?  
   Gợi ý: dùng `_search` + `terms aggregation` vì thống kê theo điều kiện nghiệp vụ, còn CAT là chỉ số Lucene theo index.
5. **Cần kiểm tra field `title` đang là `text` hay `keyword`.** Chọn API nào?  
   Gợi ý: `GET /{index}/_mapping`.

## 11. Tài liệu tham khảo chính thức

- [Elasticsearch REST APIs — danh mục và phân nhóm](https://www.elastic.co/docs/reference/elasticsearch/rest-apis).
- [CAT APIs — mục đích và danh sách endpoint](https://www.elastic.co/docs/api/elasticsearch/group/endpoint-cat).
- [CAT indices API — ý nghĩa của docs.count và quyền](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cat-indices).
- [Cluster APIs](https://www.elastic.co/docs/api/elasticsearch/group/endpoint-cluster) và [Cluster health API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-health).
- [Search API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search) và [Count API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-count).
- [Create index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-create).
- [Elasticsearch REST API common options — pretty, filter_path, human](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/common-options).
- [Elasticsearch API conventions — HTTP, content type, headers](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/api-conventions).
- [Elasticsearch security privileges](https://www.elastic.co/docs/reference/elasticsearch/security-privileges).
- [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) và [Spring Data Elasticsearch Reference](https://docs.spring.io/spring-data/elasticsearch/reference/).

Khi đối chiếu tài liệu, hãy chọn đúng **major/minor version** của server và kiểm tra riêng danh mục endpoint nếu cluster chạy **Elastic Cloud Serverless**.

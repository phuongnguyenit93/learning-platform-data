# Flattened và kiểm soát dữ liệu có khóa không cố định trong Elasticsearch

Khi lập chỉ mục sự kiện, log, document từ đối tác hoặc metadata do người dùng tạo, ứng dụng có thể nhận các JSON object với tên khóa thay đổi liên tục. Một sự kiện có thuộc tính `channel` và `region`; sự kiện khác xuất hiện `device.os`, `campaign` hoặc `experiment`. Nếu Elasticsearch tự tạo mapping cho từng khóa, số lượng field tăng nhanh, gây **mapping explosion**. Kiểu **`flattened`** dành cho trường hợp nhiều khóa không biết trước mà ứng dụng chủ yếu cần tìm kiếm và tổng hợp đơn giản.

Bài học thuộc chương **Mô hình tài liệu** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Kiến thức ở đây bổ trợ cho lập chỉ mục document, mapping/analyzer, Query DSL, relevance scoring, aggregation, vector search, tối ưu truy vấn, quản trị shard, bảo mật và tích hợp Java/Spring Data Elasticsearch. Trọng tâm là **chọn đúng mô hình, thiết kế giới hạn cho khóa động và hiểu đánh đổi về khả năng tìm kiếm**.

Sau bài học, bạn có thể:

1. Giải thích vì sao tên khóa không cố định có thể làm phình mapping và ảnh hưởng cluster.
2. Phân biệt `object`, `flattened`, `nested` và các chế độ `dynamic`.
3. Tạo index có root schema nghiêm ngặt nhưng cho phép metadata có khóa tùy biến trong một field `flattened`.
4. Truy vấn theo key cụ thể hoặc theo mọi leaf values, đếm và nhóm metadata, nhận ra giới hạn số học của `range`.
5. Áp giới hạn số field, độ sâu object, độ dài giá trị, số key trong payload và kiểm soát dữ liệu nhạy cảm.
6. Chuyển một thuộc tính động thành field có kiểu chuẩn khi cần range/aggregation/query nâng cao.

> **Phiên bản:** Ví dụ cơ bản dùng các API phổ biến trong Elasticsearch 8.19/9.x trên self-managed hoặc môi trường hỗ trợ tương đương. Tính năng mới như typed subfields của `flattened` có thể chưa tồn tại trên bản cũ. Khi triển khai, cần kiểm tra bản server, tài liệu đúng phiên bản và giới hạn Elastic Cloud Serverless.

## 1. Vấn đề: mapping explosion khi khóa JSON phát sinh liên tục

Giả sử nền tảng học trực tuyến ghi nhận sự kiện từ web, ứng dụng di động và đối tác:

```json
{
  "event_id": "e-001",
  "title": "Học viên mở bài học",
  "attrs": {
    "channel": "web",
    "region": "apac",
    "device": {"os": "Android"},
    "campaign": "november"
  }
}
```

Một client khác gửi:

```json
{
  "event_id": "e-002",
  "title": "Học viên hoàn thành bài học",
  "attrs": {
    "channel": "app",
    "retry_count": 9,
    "experiment": "group-B",
    "partner_ext_238917": "extra"
  }
}
```

Với kiểu `object` cùng `dynamic: true`, Elasticsearch có thể thêm các mapper cho `attrs.channel`, `attrs.region`, `attrs.device`, `attrs.device.os`, `attrs.retry_count`, `attrs.experiment`, v.v. Hệ thống có nhiều client sinh tên key theo user ID, UUID, session hoặc timestamp có thể tạo hàng nghìn field mới.

Một mapping là metadata được cluster quản lý. Mỗi lần bổ sung field, cluster cần cập nhật cluster state. Số field lớn có thể làm tăng heap, thời gian cập nhật metadata, chậm tìm kiếm và khó sử dụng công cụ khám phá field.

**Giới hạn mặc định thường gặp** của `index.mapping.total_fields.limit` là **1000** cho mỗi index. Đây là giới hạn **mapper**, không phải số document hoặc số giá trị: object mappers, leaf field mappers, multi-fields, field aliases và mapped runtime fields đều có thể được tính. Đường dẫn nhiều cấp như `host.os.name` có thể phát sinh nhiều mapper. Khi một lần index thêm field vượt giới hạn, Elasticsearch thông thường từ chối request với lỗi giới hạn tổng số field, trừ khi cấu hình đặc biệt cho phép bỏ qua field động.

Không nên coi việc tăng giới hạn lên 100.000 là cách sửa mặc định. Cần kiểm tra nguồn dữ liệu và mô hình schema trước.

### 1.1. Hai nhóm field cần chiến lược khác nhau

| Dữ liệu | Ví dụ | Yêu cầu tìm kiếm | Mapping phù hợp |
|---|---|---|---|
| Field nghiệp vụ có tên/kiểu ổn định | `event_id`, `@timestamp`, `amount_vnd`, `title` | Lọc chính xác, numeric/date range, full-text, aggregation | `keyword`, `date`, `long`, `text` tường minh |
| Thuộc tính bổ sung có tên không đoán trước | `attrs.channel`, `attrs.device.os`, `attrs.experiment`, `attrs.partner_code` | Tìm key/value, exists, nhóm theo keyword | Một field `flattened` và chính sách input rõ ràng |

Đây là **hybrid mapping**: giữ các field quan trọng ở kiểu dữ liệu phù hợp và gom phần metadata mở rộng vào `flattened`. Không nên ép toàn bộ document vào `flattened` chỉ để tránh thiết kế schema.

## 2. So sánh `object`, `flattened`, `nested` và `dynamic`

| Lựa chọn | Cách vận hành | Phù hợp khi | Điểm cần thận trọng |
|---|---|---|---|
| **`object` + dynamic mapping** | Tạo subfield mapper cho key mới | Tập key có giới hạn, cần từng field được đánh kiểu riêng | Rủi ro mapping explosion khi key sinh tự do |
| **`flattened`** | Cả object dùng một field mapping, các leaf values được index như keyword | Có nhiều key không dự đoán trước, truy vấn đơn giản | Không có numeric/date semantics hay full-text analysis |
| **`nested`** | Mỗi phần tử của object array được index riêng để giữ quan hệ | Các điều kiện phải khớp trên **cùng một phần tử** | Chi phí index/query cao hơn; tên key động vẫn cần kiểm soát |
| **`dynamic: false`** | Không thêm mapping cho field mới; ở index thông thường giá trị vẫn có trong `_source` | Chỉ cần lưu lại metadata chưa định nghĩa, không query theo key | Field chưa mapping không được tìm/aggregate qua index |
| **`dynamic: strict`** | Reject field chưa khai báo trong vùng strict | Root schema được kiểm soát chặt | Producer phải tuân theo hợp đồng |
| **`dynamic: runtime`** | Field mới được khai báo thành runtime field ở nơi được hỗ trợ | Chấp nhận tính toán khi query để đổi lấy ít dữ liệu index | Runtime fields vẫn tạo metadata và có chi phí truy vấn |

Lưu ý thuật ngữ: Elasticsearch cũng dùng động từ *flatten* để mô tả cách mảng object thông thường bị làm phẳng các giá trị ở khi lập chỉ mục. Điều đó **khác** với datatype `flattened`. Để giữ cặp giá trị cùng phần tử object array, dùng `nested`.

## 3. Cơ chế `flattened` và giới hạn của nó

Một object:

```json
{
  "attrs": {
    "channel": "web",
    "device": {"os": "Android"},
    "tags": ["promo", "mobile"],
    "retry_count": 9
  }
}
```

được xem như một field `attrs` với nhiều leaf values. Key có thể được truy vấn bằng dot notation, ví dụ `attrs.channel` và `attrs.device.os`, **mặc dù chúng không có mapper riêng**. Tất cả leaf values được xử lý theo semantics **keyword strings**: số `9` có thể được query như chuỗi `"9"`, không được hiểu là số học.

| Câu hỏi | Cách truy vấn | Ý nghĩa |
|---|---|---|
| Giá trị `web` có xuất hiện dưới bất cứ key nào? | `term` trên `attrs` | Tìm mọi leaf values |
| `channel` có giá trị `web`? | `term` trên `attrs.channel` | Chỉ kiểm tra một key cụ thể |
| `device.os` là `Android`? | `term` trên `attrs.device.os` | Chỉ kiểm tra đường dẫn cụ thể |
| `tags` chứa `promo` hoặc `pilot`? | `terms` trên `attrs.tags` | So sánh keyword của array |
| Key `experiment` có indexed value? | `exists` trên `attrs.experiment` | Kiểm tra giá trị được lập chỉ mục |

### 3.1. Có thể dùng query nào?

Tài liệu Elastic mô tả các query cơ bản như `term`, `terms`, `terms_set`, `prefix`, `range`, `match`, `multi_match`, `query_string`, `simple_query_string` và `exists` cho `flattened`. Các query phức tạp như `wildcard`, `regexp`, `fuzzy` với **key cụ thể** có khác biệt theo phiên bản tài liệu; phải thử trên server thực tế trước khi phụ thuộc vào chúng.

**Có `match` không đồng nghĩa đã có full-text analyzer.** Giá trị `flattened` được index theo kiểu keyword; không tách token, stemming hay highlight như field `text`. Nếu ứng dụng cần tìm kiếm nội dung tiếng Việt và relevance scoring theo từ, hãy dùng `text` với analyzer phù hợp.

**Không thể dùng wildcard để chọn tên key tùy ý.** Ví dụ `attrs.dev*` không tự mở rộng thành mọi key `attrs.device.*`. Wildcard khi được hỗ trợ dùng để so khớp giá trị, không phải cơ chế liệt kê tên subkey tùy ý.

### 3.2. So sánh số trên `flattened` là so sánh chuỗi

`range` trên `flattened` so sánh giá trị như keyword. Thứ tự:

```text
Số học:           2 < 9 < 10
Theo từ điển:    "10" < "2" < "9"
```

Vì vậy, điều kiện `attrs.retry_count >= "9"` có thể **bỏ sót `"10"`**. Tương tự, `avg`/`sum` không thể xem leaf value như một field `long` thông thường. Sắp xếp trên `flattened` cũng theo thứ tự từ điển.

| Nhu cầu | Có nên dùng `flattened`? | Nên chọn khi cần |
|---|---|---|
| Exact filter key/value, `exists` | Có | — |
| `terms` aggregation kiểu keyword | Có | Field `keyword` tường minh nếu dùng thường xuyên |
| Numeric `range`, `avg`, `sum` | Không theo nghĩa số học | `long`, `double`, `scaled_float` |
| `date_histogram`, date math | Không theo nghĩa thời gian | `date` hoặc `date_nanos` |
| Full-text search/highlight | Không phù hợp | `text` + analyzer |
| Vector similarity | Không | `dense_vector` |
| Điều kiện tương quan giữa các phần tử array of objects | Không | `nested` |

### 3.3. Những gì `flattened` tiết kiệm và không tiết kiệm

`flattened` giúp **giảm số mapper trong cluster state**, không giảm số document hay tự loại bỏ tất cả thuật ngữ được lập chỉ mục. Một field có 100.000 session IDs khác nhau vẫn có cardinality rất cao. Aggregation với nhiều bucket, wildcard giá trị đắt hoặc document metadata khổng lồ vẫn có thể tạo áp lực tài nguyên.

Mapping `flattened` cũng không tự giữ tính kiểu dữ liệu: một key khi có giá trị boolean, lần khác là số hay chuỗi, sẽ được tìm theo keyword, còn ứng dụng phải quản lý hợp đồng kiểu tại biên ingest.

## 4. Thiết kế hybrid mapping: root schema nghiêm ngặt, metadata linh hoạt

```text
SỰ KIỆN HỌC TẬP
|
+-- event_id      keyword      định danh
+-- event_type    keyword      filter, terms aggregation
+-- @timestamp    date         range, date histogram
+-- title         text         full-text
+-- amount_vnd    long         numeric range, sum
|
+-- attrs         flattened    key do client/đối tác bổ sung
    +-- channel:       "web"
    +-- region:        "apac"
    +-- device.os:     "Android"
    +-- retry_count:   "2"     (keyword semantics)
    +-- tags:          ["promo", "mobile"]
```

Giữ `dynamic: strict` ở root giúp phát hiện lỗi gõ nhầm, ví dụ `amout_vnd` thay vì `amount_vnd`. Field `attrs` đã được khai báo là `flattened` nên vẫn nhận các key con mới mà không bắt root phải định nghĩa từng subkey.

### 4.1. Ranh giới trong hợp đồng dữ liệu

- **Root:** tên và kiểu field cố định; được dùng cho SLA tìm kiếm và báo cáo.
- **`attrs`:** tập key/value phụ có chính sách whitelist/prefix, kích thước, độ sâu, cardinality và quyền truy cập.
- **Secret và PII:** không cho phép token, mật khẩu, khóa API hoặc dữ liệu cá nhân tự động vào metadata. `flattened` là mô hình lưu trữ/tìm kiếm, **không phải công cụ bảo mật**.
- **Giá trị number/date:** nếu thường xuyên lọc theo khoảng hoặc tính toán, nâng thành field định kiểu chuẩn.
- **Array of objects:** nếu phải bảo toàn điều kiện cùng phần tử, tách thành `nested`.

## 5. Lab: tạo index có `flattened` và `dynamic: strict`

Các lệnh được viết cho **Kibana Dev Tools → Console** trên môi trường lab self-managed/Hosted có quyền tạo index, ghi, đọc. Không chạy trên dữ liệu production.

### 5.1. Tạo index

```http
PUT /modeling_flattened_lab
{
  "settings": {
    "index.mapping.total_fields.limit": 100
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "event_id": {"type": "keyword"},
      "event_type": {"type": "keyword"},
      "@timestamp": {"type": "date"},
      "title": {"type": "text"},
      "amount_vnd": {"type": "long"},
      "attrs": {
        "type": "flattened",
        "depth_limit": 6,
        "ignore_above": 256
      }
    }
  }
}
```

| Thiết lập | Ý nghĩa | Giới hạn của nó |
|---|---|---|
| `dynamic: strict` | Không cho phát sinh field root tùy ý | Key con của `flattened` vẫn được phép |
| `index.mapping.total_fields.limit: 100` | Trần số mapper của index | **Không giới hạn số key nằm trong một field `flattened`** |
| `attrs.depth_limit: 6` | Giới hạn độ sâu object trong metadata | Mặc định `flattened` là 20; vượt giới hạn bị reject |
| `attrs.ignore_above: 256` | Không index leaf value quá dài | Áp lên **leaf value**, không phải tổng object; value vẫn có thể còn trong `_source` |
| `attrs.doc_values` (mặc định `true`) | Hỗ trợ sorting/aggregations/scripting | Cần cân nhắc storage và loại truy vấn |

Giá trị field limit 100 chỉ để minh họa. Nó không tự bảo vệ hệ thống khỏi payload có hàng nghìn key bên trong một document `flattened`.

### 5.2. Index ba document có key khác nhau

```http
PUT /modeling_flattened_lab/_doc/1?refresh=wait_for
{
  "event_id": "e-001",
  "event_type": "payment",
  "@timestamp": "2026-11-29T01:00:00Z",
  "title": "Thanh toán học phí thành công",
  "amount_vnd": 120000,
  "attrs": {
    "channel": "web",
    "region": "apac",
    "device": {"os": "Android"},
    "retry_count": 2,
    "latency_ms": 12,
    "tags": ["promo", "mobile"]
  }
}

PUT /modeling_flattened_lab/_doc/2?refresh=wait_for
{
  "event_id": "e-002",
  "event_type": "payment",
  "@timestamp": "2026-11-29T01:05:00Z",
  "title": "Thanh toán học phí đang xử lý",
  "amount_vnd": 200000,
  "attrs": {
    "channel": "app",
    "region": "apac",
    "retry_count": 9,
    "latency_ms": 100,
    "experiment": "group-B",
    "tags": ["returning"]
  }
}

PUT /modeling_flattened_lab/_doc/3?refresh=wait_for
{
  "event_id": "e-003",
  "event_type": "search",
  "@timestamp": "2026-11-29T01:10:00Z",
  "title": "Tra cứu khóa học",
  "amount_vnd": 0,
  "attrs": {
    "channel": "web",
    "region": "eu",
    "retry_count": 10,
    "latency_ms": 7,
    "pilot_feature": "enabled",
    "tags": ["pilot"]
  }
}
```

Kiểm tra mapping và một document:

```http
GET /modeling_flattened_lab/_mapping
GET /modeling_flattened_lab/_doc/1
```

`_mapping` phải có một mapping kiểu `flattened` cho `attrs`, **không** sinh các field mappers riêng cho `attrs.device.os`, `attrs.experiment` hoặc `attrs.pilot_feature`. `_source` mặc định cho thấy cấu trúc JSON metadata được gửi vào. Nếu bật **synthetic `_source`**, biểu diễn trả lại có thể khác, sẽ xem ở phần sau.

### 5.3. Query exact theo key

```http
GET /modeling_flattened_lab/_search
{
  "query": {
    "term": {
      "attrs.channel": "web"
    }
  },
  "_source": ["event_id", "attrs"]
}
```

**Dự kiến:** `e-001` và `e-003`. Query theo key nhiều cấp:

```http
GET /modeling_flattened_lab/_search
{
  "query": {
    "term": {
      "attrs.device.os": "Android"
    }
  }
}
```

**Dự kiến:** `e-001`. Truy vấn array theo keyword:

```http
GET /modeling_flattened_lab/_search
{
  "query": {
    "terms": {
      "attrs.tags": ["promo", "pilot"]
    }
  }
}
```

**Dự kiến:** `e-001` và `e-003`.

### 5.4. Query ở root `flattened`

```http
GET /modeling_flattened_lab/_search
{
  "query": {
    "term": {
      "attrs": "Android"
    }
  }
}
```

**Dự kiến:** `e-001` vì giá trị `Android` có ở một leaf value bất kỳ. Truy vấn root phù hợp khi muốn tìm một mã/giá trị không phụ thuộc tên key, nhưng có thể khớp key sai ngữ nghĩa nếu nhiều key dùng cùng giá trị.

### 5.5. Kiểm tra key tồn tại

```http
GET /modeling_flattened_lab/_search
{
  "query": {
    "exists": {
      "field": "attrs.experiment"
    }
  }
}
```

**Dự kiến:** `e-002`. `exists` kiểm tra **indexed value**: field có `null`, mảng trống hoặc giá trị bị bỏ qua do `ignore_above` có thể không được xem là tồn tại, dù key có mặt trong `_source`.

### 5.6. Group theo key trong metadata

```http
GET /modeling_flattened_lab/_search
{
  "size": 0,
  "aggs": {
    "by_region": {
      "terms": {
        "field": "attrs.region",
        "size": 10
      }
    }
  }
}
```

**Dự kiến:** bucket `apac` có `doc_count = 2`, bucket `eu` có `doc_count = 1`. Đây là **terms aggregation trên giá trị keyword**, không phải minh chứng rằng `flattened` hỗ trợ tổng hợp số học hoặc histogram theo ngày.

### 5.7. So sánh range sai và đúng

Giả sử cần tìm event có `retry_count >= 9`. Query dưới đây **cố tình sai** về ngữ nghĩa vì so sánh chuỗi:

```http
GET /modeling_flattened_lab/_search
{
  "query": {
    "range": {
      "attrs.retry_count": {
        "gte": "9"
      }
    }
  }
}
```

Tùy chữ số, `"10"` nhỏ hơn `"9"` theo thứ tự từ điển. Vì vậy `e-003` có retry_count 10 có thể **không** xuất hiện. Đừng sử dụng kết quả này cho ngưỡng số.

Trong index này, `amount_vnd` là `long`, vì vậy range numeric đúng nghĩa:

```http
GET /modeling_flattened_lab/_search
{
  "query": {
    "range": {
      "amount_vnd": {
        "gte": 100000
      }
    }
  }
}
```

**Dự kiến:** `e-001` và `e-002`. Khi cần numeric range của `retry_count`, hãy thiết kế field typed riêng hoặc cơ chế typed subfield được phiên bản server hỗ trợ.

## 6. Trường hợp phải dùng `nested`: giữ quan hệ giữa các phần tử

Xét một document có nhiều đề nghị bán:

```json
{
  "offers": [
    {"seller": "alice", "price": 100},
    {"seller": "bob", "price": 999}
  ]
}
```

Nghiệp vụ muốn tìm **đề nghị của Alice với giá từ 900 trở lên**. Câu trả lời đúng là **không có**: Alice bán giá 100, còn Bob bán giá 999. Khi mảng object bị làm phẳng, điều kiện `seller=alice` và `price>=900` có thể khớp **hai phần tử khác nhau**, tạo false positive. `flattened` cũng không cung cấp khả năng truy vấn nhiều thuộc tính trên cùng phần tử theo semantics `nested`.

Cần mapping `nested` và một `nested query`:

```http
PUT /offers_nested_lab
{
  "mappings": {
    "properties": {
      "offers": {
        "type": "nested",
        "properties": {
          "seller": {"type": "keyword"},
          "price": {"type": "long"}
        }
      }
    }
  }
}

PUT /offers_nested_lab/_doc/1?refresh=wait_for
{
  "offers": [
    {"seller": "alice", "price": 100},
    {"seller": "bob", "price": 999}
  ]
}

GET /offers_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "must": [
            {"term": {"offers.seller": "alice"}},
            {"range": {"offers.price": {"gte": 900}}}
          ]
        }
      }
    }
  }
}
```

**Dự kiến:** không có hit. Nếu đổi `seller` sang `bob`, document sẽ khớp vì cả hai điều kiện đúng trên cùng phần tử.

| Bài toán | Kiểu phù hợp |
|---|---|
| Object metadata có nhiều tên key, chỉ cần hỏi key/value | `flattened` |
| Tập cặp key/value linh hoạt, không cần join chéo nhiều thuộc tính cùng phần tử | `flattened` thường đơn giản hơn tạo nested document cho mỗi cặp |
| Object array và điều kiện phải thuộc **cùng phần tử** | `nested` |
| Giá cần so sánh numeric, đồng thời gắn với từng seller | `nested` với `price: long` và `seller: keyword` |
| Nội dung lớn cần phân tích từ và relevance | `text` với analyzer |

`nested` tốn thêm tài nguyên indexing và truy vấn. Không đổi toàn bộ metadata key/value thành nested chỉ để giảm field mappers; hãy chọn nó khi **quan hệ phần tử** là yêu cầu nghiệp vụ.

## 7. Các giới hạn cần kiểm soát ngoài field mapping

`flattened` giảm số **mapped fields** nhưng không tự giới hạn số thuộc tính, lượng dữ liệu, độ phân giải của metric hay cách producer tạo tên key. Kiểm soát thực tế cần cả biên ứng dụng và Elasticsearch.

### 7.1. Kiểm tra ở producer hoặc ingest pipeline

1. **Tên và namespace:** cho phép tập key hoặc prefix theo hợp đồng, như `client.*` hoặc `partner.*`; giới hạn độ dài tên và các ký tự khó xử lý.
2. **Số lượng thuộc tính:** đặt ngưỡng số cặp key/value cho mỗi document (ví dụ theo yêu cầu sản phẩm), thay vì hiểu `total_fields.limit` là ngưỡng số key trong `flattened`.
3. **Độ sâu và kích thước:** giới hạn độ sâu object, độ dài leaf value, số phần tử array, kích thước JSON và tổng số byte trên request.
4. **Kiểu dữ liệu:** ghi rõ `retry_count` phải là số nguyên không âm ở nguồn; với giá trị quan trọng, chuyển thành field có mapping typed.
5. **Chuẩn hóa key:** `Region`, `region`, `REGION` nên được thống nhất tại producer để tránh query theo những đường dẫn khác nhau.
6. **Cấm secret/PII không cần thiết:** token, mật khẩu, access key, dữ liệu sức khỏe, số giấy tờ và metadata nội bộ không nên được index chỉ vì có field `attrs` linh hoạt.
7. **Cardinality:** tránh tự đưa session ID, UUID hay timestamp vào **tên key**; nếu cần lưu chúng, hãy dùng tên key cố định với giá trị thay đổi và chiến lược retention phù hợp.

Ví dụ **không nên làm**:

```json
{
  "attrs": {
    "session_8f4cc612": "active",
    "session_4a10e1bd": "active",
    "session_24b7a5de": "active"
  }
}
```

Thay bằng:

```json
{
  "attrs": {
    "session_id": "8f4cc612",
    "session_status": "active"
  }
}
```

Cấu trúc sau cho phép query cùng một đường dẫn tên và kiểm tra cardinality của **giá trị**. Nếu session ID rất nhiều và không bao giờ cần aggregation, cần cân nhắc không index hoặc dùng trường riêng với chính sách phù hợp.

### 7.2. Cơ chế trong Elasticsearch và giới hạn của chúng

| Cơ chế | Bảo vệ điều gì? | Không giải quyết điều gì? |
|---|---|---|
| `index.mapping.total_fields.limit` | Số mapper của index; mặc định thường 1000 | Số key bên trong một field `flattened`, kích thước một document |
| `dynamic: strict` | Root/object có field lạ bị reject | Không giới hạn nội dung vùng đã khai báo `flattened` |
| `dynamic: false` | Không tạo mapper mới cho field ngoài schema | Field không có mapping không được tìm kiếm theo chỉ mục |
| `index.mapping.total_fields.ignore_dynamic_beyond_limit` | Có thể bỏ qua field động vượt trần thay vì reject | Giá trị bị bỏ qua không thành field có thể search; không phải giải pháp thiết kế schema |
| `flattened.depth_limit` | Độ sâu đối tượng trong một field `flattened` | Số lượng leaf keys ở cùng cấp |
| `flattened.ignore_above` | Bỏ qua leaf values dài hơn ngưỡng khi index | Tổng độ lớn JSON; secret vẫn có thể tồn tại trong `_source` |
| `flattened.doc_values` | Cho phép sort, agg, scripting nếu bật | Không tự biến keyword thành numeric |
| `flattened.eager_global_ordinals` | Có thể tối ưu trường tổng hợp `terms` thường xuyên | Tăng chi phí refresh và bộ nhớ, cần đo hiệu quả |

**Các chế độ dynamic:** `true` là khai báo field động thông thường; `false` giữ field lạ trong `_source` đối với index không thuộc một số chế độ lưu đặc biệt nhưng không lập chỉ mục chúng; `strict` reject; `runtime` tạo runtime fields khi được hỗ trợ. Runtime fields vẫn được tính trong giới hạn mapped fields và có chi phí query.

Ở nhiều index thông thường, `index.mapping.total_fields.ignore_dynamic_beyond_limit` mặc định là `false`. Nếu bật `true`, tên field bị bỏ qua có thể xuất hiện trong `_ignored`; dữ liệu không được index như một field có mapper mới. Với một số index mode như `logsdb`, mặc định có thể khác. Luôn xem tài liệu và settings của cluster thật.

### 7.3. Dynamic templates, subobjects và các giải pháp khác

**Dynamic templates** có thể dùng `match`/`path_match`/`match_mapping_type` để buộc những field động nhất định thành `keyword` hay `long`. Tuy vậy, mỗi field khác tên được mapping vẫn có mapper riêng; dynamic templates không tự gom hàng nghìn key vào một field.

**`subobjects: false`** ở các phiên bản hỗ trợ có thể giảm intermediate object mappers khi key chứa dấu chấm, nhưng các leaf fields vẫn tồn tại riêng. Nó không có nghĩa tương đương `flattened`.

**Tăng field limit** là một biện pháp capacity planning có thể cần thiết cho schema lớn được quản lý, nhưng không sửa được nguyên nhân key động sinh vô hạn. Trong trường hợp mapping explosion đã xảy ra, cân nhắc tạo index mới với mapping được sửa và reindex; không thể đơn giản xóa mapper đã thêm để giảm mapping trên index hiện hữu.

## 8. Truy xuất dữ liệu và các giới hạn của `_source`

Để trả về một số đường dẫn key rõ ràng:

```http
GET /modeling_flattened_lab/_search
{
  "query": {
    "term": {
      "event_id": "e-001"
    }
  },
  "_source": false,
  "fields": [
    "attrs.channel",
    "attrs.device.os"
  ]
}
```

Theo tài liệu, `fields` hỗ trợ các **concrete subfield paths** của `flattened`. Không giả định wildcard field path sẽ luôn tự mở rộng tất cả key động. Khi hiển thị toàn bộ metadata trên trang chi tiết, có thể lấy `_source.attrs` rồi render theo hợp đồng UI có kiểm tra tên, kiểu và độ dài.

**`_source` mặc định** thường giữ cấu trúc JSON đầu vào (phụ thuộc cấu hình mapping/source). Với **synthetic `_source`**, Elasticsearch có thể tái dựng object theo dạng khác: sắp xếp, bỏ phần tử trùng trong leaf array hoặc thay cấu trúc array of objects. Các bản mới có `preserve_leaf_arrays` để điều chỉnh một số hành vi bảo toàn array. Nếu thứ tự và phần tử trùng là yêu cầu nghiệp vụ hay audit, phải kiểm tra chế độ thực tế và test đọc-ghi vòng kín (*round-trip*).

Một số bản Kibana hoặc cơ chế thống kê fields có thể không liệt kê thuận tiện mọi subkey động trong `flattened`. API query hoạt động không có nghĩa mọi field tự động xuất hiện như field riêng trong data view. Với dashboard quan trọng, cân nhắc field có mapping typed cố định.

### 8.1. ES|QL và `FIELD_EXTRACT`

Trong các phiên bản Elasticsearch hỗ trợ, ES|QL có thể đọc một field `flattened` như một cột và trích xuất đường dẫn con bằng `FIELD_EXTRACT`:

```esql
FROM modeling_flattened_lab
| EVAL channel = FIELD_EXTRACT(attrs, "channel")
| KEEP event_id, channel
```

Giá trị trả về có kiểu `keyword`; nếu cần numeric thì phải cast có kiểm soát. Đây là cú pháp **ES|QL**, không phải Query DSL JSON trong `_search`, và khả năng `FIELD_EXTRACT` phải đối chiếu phiên bản server. Nếu dùng Kibana Console, hãy đặt trong giao diện/ngữ cảnh ES|QL phù hợp.

## 9. Khi key động trở thành field nghiệp vụ quan trọng

Giả sử `attrs.latency_ms` ban đầu chỉ có ý nghĩa debug. Sau một quý, đội vận hành cần cảnh báo khi latency vượt 500 ms, tính `avg` và p95, lọc sự kiện theo khoảng thời gian và xây dashboard định kỳ. Lúc này `latency_ms` cần **semantics số học**, không nên nằm duy nhất trong `flattened`.

Quy trình chuyển:

1. Định nghĩa kiểu chuẩn và đơn vị, ví dụ `latency_ms: long`, giá trị không âm, đầu vào có thể null hay không.
2. Bổ sung field numeric trong producer/ingest pipeline; giữ `attrs.latency_ms` trong giai đoạn chuyển tiếp nếu cần debug.
3. Tạo mapping typed ở index mới hoặc thêm **field tên mới** phù hợp vào mapping nếu hệ thống cho phép; không tự sửa kiểu của một field đã map thành `flattened`.
4. Reindex/cập nhật dữ liệu lịch sử nếu dashboard cần lịch sử; xử lý các giá trị không parse được và trường hợp thiếu.
5. So sánh filter, aggregation, thứ tự và p95/p99 query trên staging; thay code Java/Spring Data sang field typed.
6. Nếu tạo index mới, đồng bộ các ghi mới phát sinh trước cutover và chuyển alias trong một request sau khi xác minh.

Ví dụ mapping thế hệ mới:

```http
PUT /modeling_flattened_v2_lab
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "event_id": {"type": "keyword"},
      "event_type": {"type": "keyword"},
      "@timestamp": {"type": "date"},
      "title": {"type": "text"},
      "amount_vnd": {"type": "long"},
      "latency_ms": {"type": "long"},
      "attrs": {"type": "flattened"}
    }
  }
}
```

**Tạo index mới không tự chuyển `attrs.latency_ms` thành `latency_ms`.** Cần logic transform trong producer, ingest pipeline hoặc `_reindex` script đã được kiểm thử. `_reindex` không tự sao chép toàn bộ mapping/settings của source. Việc đổi alias nguyên tử cũng không tự chuyển những cập nhật đã ghi vào source trong lúc reindex.

### 9.1. Typed subfields trong một số phiên bản mới

Tài liệu Elasticsearch hiện hành mô tả khả năng khai báo **`properties` bên trong `flattened`** để ánh xạ những key được biết trước thành `long`, `ip`, `date` hoặc các leaf types khác, trong khi các key còn lại vẫn là keyword. Những key typed được index theo field riêng và không nằm trong biểu diễn flattened gốc. Tính năng có thể **không tồn tại ở phiên bản 8.19 hoặc bản cũ**, vì vậy ví dụ lab nền tảng dùng field root typed cho độ tương thích rộng.

Trong các bản hỗ trợ typed subfields, chúng vẫn làm tăng số mapped fields và không được phép chứa nested/object/flattened bên trong typed subfield. Cũng có các tùy chọn `passthrough` phụ thuộc phiên bản. Không dựa vào tài liệu mới nhất để giả định bất kỳ cluster 8.x nào cũng chấp nhận mapping này.

## 10. Tích hợp Java, Spring Data và kiểm soát API

Từ Java/Spring Boot, payload có thể gồm field typed và một `Map<String, Object>` cho `attrs`:

```java
import java.time.Instant;
import java.util.Map;

public record LearningEvent(
    String eventId,
    String eventType,
    Instant timestamp,
    String title,
    long amountVnd,
    Map<String, Object> attrs
) {}
```

Đây là mô hình domain **minh họa**, chưa phải một entity hoàn chỉnh với annotations/serializer cho tên `@timestamp`. Khi serialize thật, cần chủ động map tên field chính xác, đặc biệt nếu dùng Jackson, Elasticsearch Java API Client hoặc Spring Data Elasticsearch.

Khuyến nghị:

- Tạo mapping Elasticsearch **tường minh** hoặc qua index template do migration quản lý. Không mặc định mọi `Map<String,Object>` do Spring Data suy ra `flattened` đúng ý.
- Validation tại API gateway/service phải kiểm tra số key, độ sâu, size và kiểu của metadata trước khi gửi cluster.
- Tài khoản phục vụ search chỉ có quyền `read` trên index/alias cần thiết; pipeline ghi và bộ phận quản trị sử dụng quyền riêng. Không đặt API key vào tài liệu/log.
- Tách code search trên field typed (`event_type`, `amount_vnd`, `@timestamp`, `title`) khỏi code filter metadata như `attrs.channel`.
- Kiểm thử serialization và round-trip với Elasticsearch server **đúng phiên bản**, vì Spring Boot/Spring Data/Java client có bảng tương thích riêng.

### 10.1. Hiệu năng cần quan sát

Mặc dù mapper ít hơn, một field `flattened` chứa rất nhiều giá trị unique vẫn có thể tạo chi phí term dictionary, disk, refresh và aggregations. Theo dõi:

| Chỉ số | Câu hỏi |
|---|---|
| Mapped field count | Có field root nào bị phát sinh ngoài ý muốn? |
| `_ignored` và indexing errors | Có value bị bỏ do giới hạn hay document bị reject? |
| `_source` size và số key per document | Payload có quá nhiều metadata hay leaf array rất lớn? |
| Search p95/p99 và `took` | Query wildcard/aggregation trên metadata có gây chậm không? |
| Heap/GC, CPU, disk, merge/refresh | Dữ liệu metadata có tạo nhiều term và I/O không? |
| Aggregation cardinality | Key `session_id`, `request_id` có hàng triệu giá trị khác nhau không? |
| Chất lượng schema | Một key có lúc là số, lúc là chuỗi, hoặc tên bị lệch chữ hoa không? |

## 11. Chẩn đoán lỗi

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `Limit of total fields ... exceeded` | Object khác đã tạo quá nhiều mappers | Đọc `_mapping` và log; chuẩn hóa schema, chuyển metadata động sang `flattened`/index mới |
| `strict_dynamic_mapping_exception` | Producer gửi root field lạ khi `dynamic: strict` | Sửa typo/hợp đồng, hoặc cho metadata hợp lệ vào `attrs` |
| `exists` không tìm thấy key dù `_source` có | Giá trị null, mảng rỗng, `ignore_above` hoặc không được index | Đọc raw JSON, mapping và `_ignored` nếu thích hợp |
| `range` trên `attrs.retry_count` trả sai thứ tự | So sánh string, không phải numeric | Chuyển thành `long` và kiểm tra dữ liệu |
| `match` trên `attrs.description` không hoạt động như full-text search | `flattened` không có analyzer kiểu `text` | Field `text` + analyzer |
| `nested query` trên `attrs` bị từ chối | `attrs` không có mapping `nested` | Chọn `nested` nếu cần mối liên hệ theo phần tử |
| `_mapping` không liệt kê `attrs.channel` | Key nằm trong một mapper `flattened` | Query dot notation, không đợi mapping riêng |
| Dashboard không liệt kê các key động | Giới hạn hiển thị/tooling theo phiên bản | Dùng API/ES|QL hoặc field typed cho dashboard |
| Numeric aggregation của `attrs.latency_ms` không hợp lệ | Leaf values là keyword | Dùng numeric field tường minh hoặc typed subfield hỗ trợ |
| `flattened.properties` không hợp lệ | Phiên bản server chưa hỗ trợ typed subfields | Dùng typed root field và `flattened` cơ bản |
| Array trong synthetic `_source` đổi thứ tự/loại trùng | Elasticsearch tái dựng source | Kiểm tra cấu hình và `preserve_leaf_arrays` theo bản server |

### 11.1. API hữu ích để quan sát

```http
GET /modeling_flattened_lab/_mapping
GET /modeling_flattened_lab/_settings/index.mapping.total_fields.limit
GET /modeling_flattened_lab/_stats

GET /modeling_flattened_lab/_search
{
  "query": {
    "exists": {
      "field": "_ignored"
    }
  }
}
```

`_ignored` có thể ghi tên các field không được index vì một số điều kiện, chẳng hạn `ignore_above` hoặc bỏ qua field động vượt giới hạn khi cấu hình cho phép. **Không phải mọi lỗi đều có document để truy vấn**: một document bị reject vì `dynamic: strict` sẽ không xuất hiện trong `_search`.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Tại sao 1000 key động trong `attrs` có thể chỉ cần một mapper kiểu `flattened`?  
*Đáp án:* Vì datatype `flattened` gom object vào một mapping field, không map từng key riêng.

**Câu 2.** `index.mapping.total_fields.limit = 1000` có giới hạn một document chứa tối đa 1000 key trong `attrs` không?  
*Đáp án:* Không. Đây là giới hạn số **mapped fields**, không phải số key trong một JSON object `flattened`.

**Câu 3.** Tại sao `dynamic: strict` ở root vẫn cho phép `attrs.some_new_key`?  
*Đáp án:* `attrs` đã được map thành `flattened`, các key con do datatype này xử lý.

**Câu 4.** Khi nào dùng query trên `attrs` và khi nào dùng `attrs.channel`?  
*Đáp án:* Root tìm một giá trị dưới bất kỳ key nào; dot path giới hạn kết quả vào key `channel`.

**Câu 5.** Vì sao query `range gte "9"` trên `attrs.retry_count` có thể bỏ sót giá trị 10?  
*Đáp án:* So sánh keyword strings theo từ điển khiến `"10" < "9"`.

**Câu 6.** Một document có `offers=[{seller:alice,price:100},{seller:bob,price:999}]`. Muốn yêu cầu seller và price trong cùng phần tử phải dùng kiểu nào?  
*Đáp án:* `nested` và `nested query`.

**Câu 7.** Trường `attrs.description` có thể thay thế hoàn toàn `title: text` khi tìm kiếm tiếng Việt không?  
*Đáp án:* Không. `flattened` index keyword values, không có cơ chế full-text analyzer như `text`.

**Câu 8.** Vì sao `ignore_above: 256` không phải giải pháp loại bỏ secret dài khỏi dữ liệu?  
*Đáp án:* Value có thể không được lập chỉ mục nhưng vẫn được lưu trong `_source`/snapshot.

**Câu 9.** Khi `latency_ms` trở thành metric cần tính trung bình và p95, nên làm gì?  
*Đáp án:* Dùng field numeric typed, chuyển đổi dữ liệu nguồn/lịch sử và cập nhật query; typed subfield có thể là lựa chọn nếu version hỗ trợ.

## 13. Tài liệu tham khảo chính thức

1. [Flattened field type — semantics, query, giới hạn và tham số](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/flattened).
2. [Flattened trong Elasticsearch 8.19 — đối chiếu tính năng theo bản cũ](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/flattened.html).
3. [Mapping explosion — nguyên nhân, triệu chứng, giải pháp](https://www.elastic.co/docs/troubleshoot/elasticsearch/mapping-explosion).
4. [Mapping limit settings — total_fields và ignored fields](https://www.elastic.co/docs/reference/elasticsearch/index-settings/mapping-limit).
5. [Dynamic mapping — true, false, strict, runtime](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dynamic).
6. [Dynamic templates — kiểm soát field mới](https://www.elastic.co/docs/manage-data/data-store/mapping/dynamic-templates).
7. [Nested field type — tương quan giữa các phần tử](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested).
8. [Arrays trong Elasticsearch — object arrays và nested](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/array).
9. [Exists query — điều kiện indexed value](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-exists-query).
10. [ES|QL and flattened fields — FIELD_EXTRACT](https://www.elastic.co/docs/reference/query-languages/esql/esql-flattened-fields).
11. [Terms aggregation — số bucket và cardinality](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation).
12. [Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) và [Spring Data Elasticsearch Reference](https://docs.spring.io/spring-data/elasticsearch/reference/).

Tài liệu trên trang tham chiếu hiện hành có thể mô tả tính năng mới hơn bản Elasticsearch đang chạy. Đặc biệt hãy kiểm tra `flattened.properties`, `passthrough`, `preserve_leaf_arrays` và `FIELD_EXTRACT` theo **phiên bản thực tế**, rồi xác minh API trong staging.

## 14. Dọn dữ liệu lab

Chỉ chạy các lệnh sau trên môi trường học tập do bạn quản lý và khi không cần giữ dữ liệu:

```http
DELETE /modeling_flattened_lab
DELETE /modeling_flattened_v2_lab
DELETE /offers_nested_lab
```

Các lệnh này xóa index cùng toàn bộ document. Không áp dụng cho dữ liệu production hoặc index dùng chung.

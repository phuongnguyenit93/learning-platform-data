# Terms aggregation, size, shard_size và sai số đếm

## 1. Vì sao đếm top category có thể không chính xác?

Một cửa hàng có hàng triệu sản phẩm được phân phối trên nhiều shard. Dashboard cần hiển thị 10 thương hiệu có nhiều sản phẩm nhất. Một truy vấn terms aggregation trả về danh sách bucket và số document trong từng bucket, nhưng số đếm đôi khi không trùng với kết quả khi kiểm tra trực tiếp từng thương hiệu.

Nguyên nhân nằm ở cách Elasticsearch thực hiện aggregation phân tán:

- Mỗi shard tính các bucket ứng viên từ dữ liệu cục bộ.
- Mỗi shard chỉ gửi một số lượng bucket giới hạn lên coordinating node.
- Coordinating node hợp nhất các ứng viên và chọn top bucket toàn cục.
- Một term có số lượng lớn trên toàn cluster nhưng phân bố mỏng trên nhiều shard có thể không lọt vào danh sách ứng viên của một số shard.

Vì thế, **Terms aggregation là phép tổng hợp top bucket có cơ chế phân phối và đánh đổi giữa độ chính xác với chi phí**. Hai tham số quan trọng là:

- `size`: số bucket cuối cùng trả về cho client.
- `shard_size`: số bucket ứng viên mỗi shard gửi về coordinating node.

Tăng `size` giúp nhận nhiều bucket hơn. Tăng `shard_size` thường giúp cải thiện độ chính xác của document count cho các bucket đứng đầu, nhưng làm tăng dữ liệu trao đổi và bộ nhớ dùng ở node điều phối.

Bài thuộc chương **Aggregation cơ bản** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Nội dung kết nối Query DSL, mapping keyword, phân tích dữ liệu document, shard, hiệu năng và tích hợp Java/Spring Data Elasticsearch.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Hiểu bucket và document count của Terms aggregation.
2. Phân biệt `size` với `shard_size` trong quá trình tính top terms.
3. Đọc `doc_count_error_upper_bound`, sai số theo bucket và `sum_other_doc_count`.
4. Biết khi nào document count chính xác, có giới hạn sai số hoặc không thể xác định sai số.
5. Dùng `min_doc_count` và `shard_min_doc_count` đúng mục đích.
6. Hiểu ảnh hưởng của ordering, field nhiều giá trị và cardinality.
7. Chọn Terms aggregation, Composite aggregation hoặc cách tổng hợp khác theo yêu cầu.
8. Thực hành REST API và gọi aggregation bằng Java API Client/Spring.

## 2. Terms aggregation tạo bucket như thế nào?

Terms aggregation nhóm document theo từng giá trị khác nhau của một field. Mỗi giá trị tạo một bucket; `doc_count` là số document thuộc bucket đó.

Ví dụ có dữ liệu:

| Document | category |
|---|---|
| p-1001 | keyboard |
| p-1002 | mouse |
| p-1003 | keyboard |
| p-1004 | monitor |
| p-1005 | keyboard |

Terms aggregation trên `category` tạo:

| Bucket key | doc_count |
|---|---:|
| keyboard | 3 |
| mouse | 1 |
| monitor | 1 |

`doc_count` đếm số document có giá trị đó, không phải số lần chuỗi xuất hiện trong JSON hay số lượng hàng tồn kho. Nếu cần tổng số lượng tồn, phải dùng metric aggregation trên field số như `stock_quantity`.

### 2.1. Dùng field có kiểu phù hợp

Terms aggregation thường dùng trên:

- `keyword`: category, brand, status, tag, mã nghiệp vụ.
- Kiểu số: numeric field khi muốn nhóm theo giá trị số chính xác.
- `boolean`, `ip` và các kiểu có khả năng tạo bucket term phù hợp.

Không nên chạy Terms aggregation trực tiếp trên field `text` mặc định, vì fielddata thường tắt và bật fielddata có thể tiêu thụ nhiều heap. Nếu vừa cần full-text vừa cần nhóm chính xác, dùng multi-field:

```json
{
  "name": {
    "type": "text",
    "fields": {
      "raw": {
        "type": "keyword"
      }
    }
  }
}
```

Search nội dung trên `name`; aggregation trên `name.raw`.

## 3. Cơ chế Terms aggregation phân tán

Giả sử index có 4 primary shard. Một Terms aggregation muốn lấy top 3 category:

```text
Client
  |
  | Search request + terms(size=3)
  v
Coordinating node
  |
  +------> Shard 0: chọn bucket ứng viên cục bộ
  |
  +------> Shard 1: chọn bucket ứng viên cục bộ
  |
  +------> Shard 2: chọn bucket ứng viên cục bộ
  |
  +------> Shard 3: chọn bucket ứng viên cục bộ
  |
  v
Mỗi shard gửi tối đa shard_size bucket ứng viên
  |
  v
Coordinating node hợp nhất doc_count theo key
  |
  v
Chọn top size bucket toàn cục
  |
  v
Response trả buckets + thông tin sai số
```

Mỗi shard chỉ biết dữ liệu cục bộ. Nếu một thương hiệu đứng thứ 4 ở từng shard nhưng cộng toàn cluster lại đứng đầu, shard có thể không gửi thương hiệu đó lên coordinator khi `shard_size` quá nhỏ. Coordinator không thể cộng các phần đếm mà nó chưa nhận được.

Đây là lý do Terms aggregation có thể trả top bucket đúng thứ tự gần đúng nhưng `doc_count` chưa chính xác tuyệt đối.

### 3.1. Ví dụ phân bố lệch

Giả sử có 3 shard và cần top 2 thương hiệu:

| Shard | Brand A | Brand B | Brand C |
|---|---:|---:|---:|
| Shard 0 | 100 | 95 | 90 |
| Shard 1 | 5 | 100 | 95 |
| Shard 2 | 5 | 95 | 100 |
| Tổng | 110 | 290 | 285 |

Nếu mỗi shard chỉ gửi một bucket ứng viên, Shard 0 có thể chỉ gửi Brand A; hai shard còn lại có thể gửi Brand B hoặc C. Coordinator thiếu phần đếm của một số brand trên shard không gửi chúng, dẫn đến count toàn cục bị thiếu.

Ví dụ này mô tả cơ chế, không phải kết quả cố định của Elasticsearch. Candidate thực tế phụ thuộc `shard_size`, cách phân bố document và thứ tự bucket trên từng shard.

## 4. Chuẩn bị REST lab

Các lệnh dưới đây chạy trong Kibana Dev Tools hoặc REST client trên cluster thử nghiệm. Dùng index `products-terms-lab` riêng. Cấu hình một primary và không replica chỉ dành cho lab một node; production cần shard/replica phù hợp.

### Bước 1 — Tạo mapping

```http
PUT /products-terms-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "brand": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "tags": {
        "type": "keyword"
      },
      "price_vnd": {
        "type": "long"
      },
      "stock_quantity": {
        "type": "integer"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

`category`, `brand`, `status` và `tags` là keyword để nhóm theo giá trị chính xác. `price_vnd` và `stock_quantity` là field số, có thể dùng trong metric/range aggregation.

### Bước 2 — Nạp dữ liệu mẫu

```http
POST /products-terms-lab/_bulk?refresh=wait_for
{"index":{"_id":"p-1001"}}
{"product_id":"p-1001","tenant_id":"tenant-a","category":"keyboard","brand":"Logitech","status":"active","tags":["wireless","office"],"price_vnd":1290000,"stock_quantity":12,"created_at":"2026-11-01T10:00:00Z"}
{"index":{"_id":"p-1002"}}
{"product_id":"p-1002","tenant_id":"tenant-a","category":"keyboard","brand":"Keychron","status":"active","tags":["mechanical","office"],"price_vnd":1890000,"stock_quantity":8,"created_at":"2026-11-02T10:00:00Z"}
{"index":{"_id":"p-1003"}}
{"product_id":"p-1003","tenant_id":"tenant-b","category":"mouse","brand":"Logitech","status":"active","tags":["wireless","gaming"],"price_vnd":490000,"stock_quantity":30,"created_at":"2026-11-03T10:00:00Z"}
{"index":{"_id":"p-1004"}}
{"product_id":"p-1004","tenant_id":"tenant-a","category":"keyboard","brand":"Logitech","status":"inactive","tags":["mechanical","gaming"],"price_vnd":1590000,"stock_quantity":0,"created_at":"2026-11-04T10:00:00Z"}
{"index":{"_id":"p-1005"}}
{"product_id":"p-1005","tenant_id":"tenant-b","category":"monitor","brand":"Dell","status":"active","tags":["office","display"],"price_vnd":3690000,"stock_quantity":5,"created_at":"2026-11-05T10:00:00Z"}
{"index":{"_id":"p-1006"}}
{"product_id":"p-1006","tenant_id":"tenant-a","category":"mouse","brand":"Logitech","status":"active","tags":["wireless","office"],"price_vnd":590000,"stock_quantity":22,"created_at":"2026-11-06T10:00:00Z"}
{"index":{"_id":"p-1007"}}
{"product_id":"p-1007","tenant_id":"tenant-a","category":"keyboard","brand":"Keychron","status":"active","tags":["mechanical"],"price_vnd":2190000,"stock_quantity":4,"created_at":"2026-11-07T10:00:00Z"}
{"index":{"_id":"p-1008"}}
{"product_id":"p-1008","tenant_id":"tenant-b","category":"monitor","brand":"Dell","status":"active","tags":["display","office"],"price_vnd":4290000,"stock_quantity":7,"created_at":"2026-11-08T10:00:00Z"}
```

Bulk body là NDJSON, không phải JSON array. Mỗi action và source là một dòng riêng; request thực tế cần newline cuối. Kiểm tra `errors` và từng `items`. `refresh=wait_for` giúp dữ liệu lab searchable sau khi ghi.

## 5. Terms aggregation cơ bản

Dùng `size: 0` để chỉ lấy aggregation, không cần danh sách hit:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "categories": {
      "terms": {
        "field": "category"
      }
    }
  }
}
```

Response có dạng:

```json
{
  "aggregations": {
    "categories": {
      "doc_count_error_upper_bound": 0,
      "sum_other_doc_count": 0,
      "buckets": [
        { "key": "keyboard", "doc_count": 4 },
        { "key": "monitor", "doc_count": 2 },
        { "key": "mouse", "doc_count": 2 }
      ]
    }
  }
}
```

Đây là response minh họa cho dữ liệu lab, không phải cam kết mọi cluster sẽ trả cùng thứ tự hoặc trường sai số. Với một primary shard và tất cả bucket được trả về, các count trong ví dụ có thể được xác định chính xác.

### 5.1. `size`: số bucket trả về

`size` điều khiển số bucket tối đa được trả về sau khi coordinator hợp nhất các shard:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "top_brands": {
      "terms": {
        "field": "brand",
        "size": 2
      }
    }
  }
}
```

Nếu có 20 brand khác nhau nhưng `size: 2`, response chỉ trả hai bucket đứng đầu theo ordering đã chọn. Các bucket khác không xuất hiện trong mảng `buckets`.

`size` không phải số document được đọc và cũng không giới hạn tổng số document được aggregation xét. Nó giới hạn số bucket trả về.

### 5.2. `shard_size`: số ứng viên mỗi shard gửi đi

Ví dụ:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "top_brands": {
      "terms": {
        "field": "brand",
        "size": 2,
        "shard_size": 10
      }
    }
  }
}
```

`shard_size` tăng số candidate bucket được gửi từ mỗi shard lên coordinator. Nó thường giúp cải thiện count và top bucket khi dữ liệu phân tán.

Mặc định, Elasticsearch thường tính `shard_size` lớn hơn `size`; công thức mặc định phổ biến là:

\[
shard\_size = size \times 1.5 + 10
\]

Giá trị mặc định và cách tính có thể phụ thuộc phiên bản và kiểu ordering. Nếu không có lý do cụ thể, hãy để Elasticsearch chọn mặc định trước khi tuning.

## 6. Phân biệt size và shard_size

| Tham số | Áp dụng ở đâu? | Tác động | Chi phí chính |
|---|---|---|---|
| `size` | Kết quả cuối sau khi hợp nhất | Số bucket trả về cho client | Response lớn hơn, nhiều bucket được giữ ở coordinator |
| `shard_size` | Mỗi shard trước khi gửi candidate | Tăng số term được xem xét ở bước hợp nhất | Network, heap và công việc merge ở coordinator |

Ví dụ với 5 shard:

- `size=10`, `shard_size=25`: mỗi shard gửi tối đa 25 candidate; coordinator hợp nhất và trả tối đa 10 bucket.
- `size=50`, `shard_size` mặc định: client nhận tối đa 50 bucket; mỗi shard thường gửi nhiều hơn 50 candidate theo default heuristic.

### 6.1. Khi nào tăng size?

Tăng `size` khi giao diện hoặc báo cáo thật sự cần hiển thị nhiều bucket hơn. Ví dụ dashboard chuyển từ top 5 category sang top 20.

### 6.2. Khi nào tăng shard_size?

Tăng `shard_size` khi:

- Top bucket có vẻ đúng nhưng `doc_count` bị thiếu.
- Dataset phân bố trên nhiều shard.
- Term phổ biến toàn cục nhưng không luôn nằm trong top cục bộ của từng shard.
- Sai số đếm hiện tại ảnh hưởng quyết định nghiệp vụ.

Tăng `shard_size` không bảo đảm mọi kiểu ordering đều trở nên chính xác. Nó cải thiện khả năng coordinator nhận đủ candidate, nhưng không thay thế việc chọn ordering phù hợp.

### 6.3. Không đặt shard_size quá lớn theo cảm tính

Nếu mỗi shard gửi hàng nghìn hoặc hàng chục nghìn bucket:

- Response nội bộ giữa shard và coordinator lớn hơn.
- Coordinator cần heap để giữ và hợp nhất nhiều bucket.
- CPU và network tăng.
- Aggregation lồng nhau có thể nhân chi phí theo số bucket.

Hãy tăng từng bước, đo latency, heap, circuit breaker và sai số. Không nên đặt `shard_size` bằng toàn bộ cardinality nếu chỉ cần top 10.

## 7. Đọc sai số đếm trong response

Terms aggregation có các trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| `doc_count` | Số document được ghi nhận trong bucket. |
| `doc_count_error_upper_bound` | Cận trên của sai số có thể có trong document count, khi Elasticsearch có thể tính được. |
| `sum_other_doc_count` | Tổng document count đóng góp vào các bucket không được trả về. |
| `show_term_doc_count_error` | Yêu cầu trả sai số count cho từng bucket trong response khi ordering hỗ trợ tính sai số. |

### 7.1. `doc_count_error_upper_bound`

Ở cấp aggregation:

- `0`: document count của các bucket được trả về là chính xác theo thống kê aggregation.
- Số dương: count có thể thiếu, nhưng sai số tối đa được giới hạn bởi con số này.
- `-1`: Elasticsearch không thể cung cấp cận trên có ý nghĩa cho ordering đang dùng.

Đây là **cận trên của sai số thiếu count**, không phải số document chắc chắn bị thiếu. Nếu giá trị là 7, không có nghĩa mọi bucket thiếu đúng 7 document.

### 7.2. Sai số theo từng bucket

Có thể yêu cầu:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "top_brands": {
      "terms": {
        "field": "brand",
        "size": 5,
        "show_term_doc_count_error": true
      }
    }
  }
}
```

Khi ordering hỗ trợ tính sai số, mỗi bucket có thể có `doc_count_error_upper_bound` riêng. Điều này giúp biết bucket nào có count đáng tin cậy hơn. Không phải mọi kiểu ordering đều hỗ trợ tính error bound; trong trường hợp không thể xác định, response có thể dùng `-1` ở cấp phù hợp.

### 7.3. Khi nào count có thể chính xác?

- Nếu chỉ có một shard, không có thiếu candidate do hợp nhất nhiều shard; tuy nhiên vẫn phải xét các giới hạn khác của aggregation và dữ liệu.
- Khi ordering theo key, Elasticsearch có thể tính count chính xác cho các bucket được trả về vì mọi shard đóng góp theo key đã chọn.
- Với ordering theo `_count desc`, Elasticsearch có thể cung cấp error bound và việc tăng `shard_size` thường cải thiện độ chính xác.
- Với các kiểu ordering không hỗ trợ bound, không nên giả định count chính xác chỉ vì top bucket trông hợp lý.

Không lấy một response có `doc_count_error_upper_bound: 0` trong lab một shard để kết luận cluster production nhiều shard luôn chính xác.

## 8. sum_other_doc_count không phải số bucket còn lại

`sum_other_doc_count` là tổng document count được cộng vào các bucket không được trả về do giới hạn `size` hoặc điều kiện lọc bucket.

Ví dụ có:

| Category | doc_count |
|---|---:|
| keyboard | 100 |
| mouse | 80 |
| monitor | 50 |
| camera | 20 |
| speaker | 10 |

Nếu `size=2`, response trả keyboard và mouse; các bucket còn lại đóng góp `sum_other_doc_count = 80` trong trường hợp đơn giản này.

Không diễn giải trường này thành:

- Số bucket bị bỏ qua.
- Số document duy nhất không nằm trong top.
- Tổng số document của index không xuất hiện trong hai bucket đầu.

Nếu field là multi-valued, một document có thể đóng góp vào nhiều bucket. Khi đó tổng bucket count và `sum_other_doc_count` có thể lớn hơn số document duy nhất.

## 9. Ordering và độ chính xác

Ordering ảnh hưởng trực tiếp đến khả năng ước lượng sai số của Terms aggregation.

### 9.1. Order theo count giảm dần

Đây là trường hợp phổ biến:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "top_brands": {
      "terms": {
        "field": "brand",
        "size": 10,
        "order": {
          "_count": "desc"
        },
        "show_term_doc_count_error": true
      }
    }
  }
}
```

Elasticsearch có thể ước lượng cận trên sai số do các shard không gửi mọi bucket. Đây là ordering thường phù hợp khi cần top term phổ biến.

### 9.2. Order theo key

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "brands_alphabetical": {
      "terms": {
        "field": "brand",
        "size": 20,
        "order": {
          "_key": "asc"
        }
      }
    }
  }
}
```

Ordering theo `_key` sắp xếp theo giá trị term. Với key ordering, count của bucket được trả về có thể được tính chính xác vì coordinator biết key cần thu thập từ các shard, nhưng đây không phải cách lấy top bucket có count cao nhất.

### 9.3. Tránh order theo count tăng dần

Ordering `_count: asc` thường không đáng tin cậy trong môi trường nhiều shard. Một term có count thấp trên từng shard có thể bị bỏ khỏi candidate list, dù tổng count toàn cục không phải nhỏ nhất.

Nếu cần tìm term hiếm nhất, cân nhắc chiến lược khác:

- Dùng composite aggregation để duyệt các bucket theo key rồi tính/so sánh ở tầng ứng dụng.
- Dùng filter hoặc truy vấn có phạm vi hẹp nếu đã biết term cần kiểm tra.
- Thiết kế báo cáo offline/materialized summary nếu đây là yêu cầu thường xuyên.

### 9.4. Order theo sub-aggregation

Order Terms bucket theo metric con như tổng doanh thu có thể tạo thứ hạng khác với document count. Tuy nhiên, phân phối candidate giữa shard khiến ordering theo sub-aggregation không phải lúc nào cũng đảm bảo top toàn cục chính xác.

Một số trường hợp ordering theo max giảm dần hoặc min tăng dần có tính chất an toàn theo tài liệu Elasticsearch; các trường hợp tổng quát khác có thể trả kết quả sai và không có error bound hữu ích. Chỉ dùng ordering phức tạp sau khi đã hiểu guarantee của loại metric và phiên bản server.

## 10. min_doc_count và shard_min_doc_count

Hai tham số này có tên gần giống nhưng hoạt động ở hai giai đoạn khác nhau.

| Tham số | Áp dụng | Ý nghĩa |
|---|---|---|
| `min_doc_count` | Sau khi hợp nhất ở coordinator | Chỉ trả bucket có tổng document count toàn cục đạt ngưỡng. |
| `shard_min_doc_count` | Trên từng shard | Loại bucket có local count thấp trước khi gửi candidate. |

### 10.1. min_doc_count

Ví dụ chỉ trả brand có ít nhất 3 document:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "min_doc_count": 3
      }
    }
  }
}
```

Ngưỡng được xét trên count đã hợp nhất. Đây là cách biểu diễn điều kiện “bucket phải phổ biến ít nhất N document” ở cấp toàn cục.

### 10.2. shard_min_doc_count

Ví dụ:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 20,
        "shard_min_doc_count": 2
      }
    }
  }
}
```

Ngưỡng này loại term có count cục bộ thấp trên từng shard. Nếu một brand chỉ xuất hiện một lần ở nhiều shard nhưng tổng cộng rất phổ biến, nó có thể bị loại ở từng shard và biến mất khỏi kết quả cuối.

Vì thế, hãy giữ `shard_min_doc_count` ở mặc định 0 trừ khi có lý do rõ ràng và đã kiểm chứng phân bố dữ liệu. Khi cần lọc theo tổng count toàn cục, ưu tiên `min_doc_count`.

## 11. Filter trước aggregation và multi-valued field

### 11.1. Dùng query để giới hạn dữ liệu được tổng hợp

Ví dụ chỉ thống kê sản phẩm active của tenant A:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "active" } }
      ]
    }
  },
  "aggs": {
    "categories": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
```

Query filter giới hạn tập document đầu vào cho cả hits và aggregation.

### 11.2. Phân biệt post_filter

`post_filter` chỉ lọc hits sau aggregation, nên aggregation vẫn tính trên tập document được chọn bởi query ban đầu:

```http
GET /products-terms-lab/_search
{
  "size": 10,
  "query": {
    "match_all": {}
  },
  "post_filter": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "by_status": {
      "terms": {
        "field": "status"
      }
    }
  }
}
```

Mẫu này hữu ích cho một số giao diện faceted search muốn hiển thị aggregation chưa bị ảnh hưởng bởi filter vừa chọn. Nếu muốn aggregation cũng bị lọc, đưa điều kiện vào query hoặc dùng filter aggregation tương ứng.

### 11.3. Multi-valued field

Document có thể chứa:

```json
{
  "product_id": "p-1001",
  "tags": ["wireless", "office", "bluetooth"]
}
```

Terms aggregation trên `tags` tạo bucket cho từng tag. Document trên đóng góp 1 vào mỗi bucket wireless, office và bluetooth. Do đó:

- Một document có thể xuất hiện trong nhiều bucket.
- Tổng `doc_count` của mọi bucket có thể lớn hơn tổng document duy nhất.
- `sum_other_doc_count` cũng là tổng count contribution từ bucket không trả về, không phải distinct document count.

## 12. Sub-aggregation: metric bên trong từng term

Terms aggregation thường dùng làm bucket cha để tính metric cho từng nhóm.

Ví dụ tính giá trung bình và tổng số lượng tồn kho theo category:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "categories": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price_vnd"
          }
        },
        "total_stock": {
          "sum": {
            "field": "stock_quantity"
          }
        },
        "price_range": {
          "stats": {
            "field": "price_vnd"
          }
        }
      }
    }
  }
}
```

Mỗi bucket category chứa:

- `doc_count`: số sản phẩm trong category.
- `average_price`: giá trung bình của các document có giá trị.
- `total_stock`: tổng stock quantity.
- `price_range`: count, min, max, avg và sum của giá.

### 12.1. Count bucket và metric có thể có sai số khác nhau

Nếu Terms aggregation phân tán bỏ sót candidate hoặc document contribution, các metric con được tính trên những document được thu thập cho bucket đó cũng có thể thiếu. Tăng `shard_size` có thể cải thiện độ đầy đủ của bucket ứng viên và metric, nhưng phải đánh giá error và ordering.

Đừng xem `doc_count_error_upper_bound` là error bound áp dụng chính xác cho mọi metric con. Đây là thông tin về sai số document count của bucket; tổng tiền, trung bình hoặc metric khác cần được đánh giá theo semantics và dữ liệu của chúng.

## 13. include, exclude và missing

### 13.1. Include/exclude

Có thể giới hạn các term được đưa vào aggregation:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "selected_brands": {
      "terms": {
        "field": "brand",
        "include": ["Logitech", "Dell"],
        "size": 10
      }
    }
  }
}
```

`include` và `exclude` hỗ trợ danh sách hoặc pattern theo kiểu field và cú pháp API. Regex include/exclude có thể hữu ích nhưng cần tránh pattern quá rộng gây chi phí không cần thiết.

### 13.2. Missing

Document không có field thường không tạo bucket trong Terms aggregation. Có thể gộp chúng vào một giá trị đại diện:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "missing": "(unknown)"
      }
    }
  }
}
```

`missing` không sửa source document; nó chỉ chỉ định giá trị thay thế khi aggregation xử lý document thiếu field.

## 14. Cardinality và chi phí

Cardinality là số lượng giá trị distinct của field. Field category thường có cardinality thấp; user ID, session ID hoặc URL có thể có cardinality rất cao.

Terms aggregation trên field cardinality cao có thể tạo nhiều bucket ứng viên và tiêu thụ tài nguyên đáng kể.

### 14.1. Những chi phí cần quan sát

- Heap của coordinating node khi hợp nhất bucket.
- Global ordinals được dùng cho nhiều kiểu field keyword.
- Số shard tham gia và lượng candidate từ mỗi shard.
- Số bucket tạo ra ở tầng cha và các sub-aggregation.
- Kích thước response và network.
- Thời gian refresh/rebuild global ordinals sau khi dữ liệu thay đổi.

### 14.2. Tối ưu

1. Chỉ aggregate trên field có ý nghĩa báo cáo.
2. Dùng `size` nhỏ đúng nhu cầu UI.
3. Tăng `shard_size` có đo lường để giảm error.
4. Đặt query filter trước aggregation để giảm tập document đầu vào.
5. Tránh lồng nhiều Terms aggregation cardinality cao.
6. Dùng source/mapping phù hợp; không bật fielddata trên text chỉ để tiện.
7. Theo dõi heap, latency và aggregation circuit breaker.
8. Với aggregation lặp lại trên keyword field ít thay đổi, đánh giá `eager_global_ordinals` nếu việc build ordinals ở thời điểm refresh là phù hợp với workload.

### 14.3. Khi nào dùng Composite aggregation?

Terms aggregation phù hợp khi cần top bucket. Nếu cần duyệt **tất cả bucket** theo từng trang, Composite aggregation thường phù hợp hơn vì có cơ chế pagination bằng `after_key`.

Không tăng `size` lên hàng trăm nghìn chỉ để lấy mọi giá trị distinct. Cách đó có thể làm response và coordinator quá tải. Composite aggregation được thiết kế cho việc duyệt bucket theo batch.

## 15. Thực hành kiểm tra sai số trên nhiều shard

Lab một shard ở trên giúp hiểu cấu trúc aggregation nhưng khó tái hiện sai số do thiếu candidate giữa shard. Để khảo sát:

1. Tạo một index thử nghiệm riêng có nhiều primary shard.
2. Nạp một tập dữ liệu lớn hơn, phân bố các giá trị term không đồng đều giữa shard.
3. Chạy Terms aggregation với `size` nhỏ và `shard_size` thấp nhưng không đặt thấp hơn nhu cầu kết quả.
4. Ghi lại top buckets, `doc_count_error_upper_bound` và `sum_other_doc_count`.
5. Tăng `shard_size` từng bước và so sánh.
6. Chạy đối chứng bằng cách duyệt dữ liệu hoặc tính count theo từng term đã biết trên index test.
7. Đo latency, heap và response size trong từng lần thử.

Ví dụ truy vấn thử:

```http
GET /products-terms-multishard-lab/_search
{
  "size": 0,
  "aggs": {
    "top_brands": {
      "terms": {
        "field": "brand",
        "size": 5,
        "shard_size": 8,
        "show_term_doc_count_error": true
      }
    }
  }
}
```

Sau đó thử `shard_size` lớn hơn:

```http
GET /products-terms-multishard-lab/_search
{
  "size": 0,
  "aggs": {
    "top_brands": {
      "terms": {
        "field": "brand",
        "size": 5,
        "shard_size": 40,
        "show_term_doc_count_error": true
      }
    }
  }
}
```

Dataset và phân phối shard quyết định có quan sát được khác biệt hay không. Nếu cả hai request cho kết quả giống nhau, điều đó không chứng minh `shard_size` không có tác dụng; có thể mọi top term đã xuất hiện trong candidate list ban đầu.

## 16. Tích hợp Java API Client

Ví dụ dùng Elasticsearch Java API Client để chạy Terms aggregation và đọc bucket:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch._types.aggregations.StringTermsBucket;
import java.io.IOException;

public class ProductAggregationService {
    private final ElasticsearchClient client;

    public ProductAggregationService(ElasticsearchClient client) {
        this.client = client;
    }

    public void topBrands() throws IOException {
        SearchResponse<Void> response = client.search(s -> s
                .index("products-terms-lab")
                .size(0)
                .aggregations("top_brands", a -> a
                    .terms(t -> t
                        .field("brand")
                        .size(5)
                        .shardSize(20)
                        .showTermDocCountError(true)
                    )
                ),
            Void.class
        );

        var terms = response.aggregations()
            .get("top_brands")
            .sterms();

        System.out.println(
            "aggregation error bound = " +
            terms.docCountErrorUpperBound()
        );
        System.out.println(
            "sum other doc count = " +
            terms.sumOtherDocCount()
        );

        for (StringTermsBucket bucket : terms.buckets().array()) {
            System.out.printf(
                "%s: %d (error <= %d)%n",
                bucket.key().stringValue(),
                bucket.docCount(),
                bucket.docCountErrorUpperBound()
            );
        }
    }
}
```

Ví dụ dùng aggregation kiểu string terms. Tên generated type, accessor hoặc kiểu số có thể khác giữa các phiên bản Java API Client; cần dùng dependency tương thích với server và kiểm tra generated API trong IDE. Per-bucket error chỉ có ý nghĩa khi ordering hỗ trợ tính sai số và được yêu cầu trong request.

### 16.1. Đặt trong Spring service

Có thể inject `ElasticsearchClient` như một bean trong ứng dụng Spring Boot rồi gọi service ở trên từ một endpoint nội bộ hoặc scheduled reporting job.

Không nên để controller nhận raw field name, index name hoặc aggregation DSL tùy ý từ client. Hãy whitelist field aggregation, giới hạn `size`/`shard_size`, xác thực tenant và đặt timeout phù hợp.

## 17. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Thiếu bucket phổ biến toàn cục | `shard_size` nhỏ, term không lọt candidate ở một số shard | Tăng `shard_size` có kiểm soát và xem error bound. |
| Bucket có `doc_count` thấp hơn dự kiến | Candidate bị thiếu contribution trên shard | Bật `show_term_doc_count_error` với ordering hỗ trợ; tăng shard_size hoặc kiểm tra count đối chứng. |
| `doc_count_error_upper_bound = -1` | Ordering không hỗ trợ tính cận trên | Đổi ordering phù hợp hoặc xác minh bằng cách khác; không giả định count chính xác. |
| `sum_other_doc_count` lớn | Nhiều bucket không nằm trong top `size` | Tăng size nếu UI cần thêm bucket; dùng Composite để duyệt tất cả. |
| Tổng bucket count lớn hơn số document | Field multi-valued, document góp vào nhiều bucket | Đây là hành vi bình thường; không xem tổng bucket count là số document duy nhất. |
| Terms aggregation trên text báo fielddata disabled | Đang aggregate field text | Dùng keyword subfield; chỉ bật fielddata sau khi đánh giá heap. |
| Tăng shard_size làm query chậm | Nhiều candidate được gửi và merge | Giảm shard_size về mức đủ dùng, giảm sub-aggregation hoặc lọc dữ liệu đầu vào. |
| Bucket hiếm biến mất | `shard_min_doc_count` loại candidate cục bộ | Giữ mặc định 0 hoặc giảm ngưỡng; dùng min_doc_count cho điều kiện toàn cục. |
| Top term thay đổi khi thêm shard | Thống kê/candidate và phân bố dữ liệu thay đổi | Xem lại shard distribution, shard_size và ordering. |
| Sắp xếp count tăng dần không đáng tin | Shard có thể loại term local count thấp | Tránh `_count asc` cho top rare terms; cân nhắc composite hoặc quy trình riêng. |
| Sub-aggregation metric không khớp báo cáo | Bucket thiếu document contribution hoặc ordering không an toàn | Kiểm tra error, ordering và xác minh metric bằng query/batch đối chứng. |

## 18. Checklist trước khi đưa aggregation vào dashboard

**Mapping và phạm vi**

- Field aggregate có kiểu keyword/numeric phù hợp?
- Có cần filter tenant, status hoặc khoảng thời gian trước aggregation?
- Field có nhiều giá trị không?
- Có xử lý document thiếu field không?

**Độ chính xác**

- Ordering có phù hợp với mục tiêu top bucket?
- `size` có đủ cho số bucket cần hiển thị?
- `shard_size` có đủ candidate theo phân bố shard?
- Có đọc `doc_count_error_upper_bound` và `sum_other_doc_count`?
- Có cần `show_term_doc_count_error`?
- Có dùng `shard_min_doc_count` một cách thận trọng?

**Hiệu năng**

- Cardinality của field là bao nhiêu?
- Có quá nhiều bucket hoặc sub-aggregation lồng nhau?
- Có nên dùng Composite thay cho size rất lớn?
- Đã đo heap, latency, response size và circuit breaker?

**Tính đúng nghiệp vụ**

- Dashboard cần top N hay cần toàn bộ giá trị?
- Count là số document, số tag assignment hay tổng quantity?
- Có đang nhầm `sum_other_doc_count` với số document duy nhất bị bỏ qua?
- Có xác minh kết quả với dữ liệu đối chứng?

## 19. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Top category và brand

Trong `products-terms-lab`:

1. Tạo Terms aggregation trên `category` và `brand`.
2. Thử `size=2` và `size=5`.
3. Ghi lại bucket và `sum_other_doc_count`.
4. Giải thích vì sao `size` không phải số document được đọc.

### Bài tập 2 — Thử size và shard_size

Tạo index test nhiều shard và dữ liệu brand phân bố lệch:

1. Chạy `size=5` với shard_size nhỏ.
2. Bật `show_term_doc_count_error`.
3. Tăng shard_size lên một mức lớn hơn.
4. So sánh top bucket, count error, latency và response size.
5. Ghi rõ dataset nào làm xuất hiện khác biệt.

### Bài tập 3 — min_doc_count và shard_min_doc_count

Tạo term xuất hiện một lần trên nhiều shard nhưng tổng count toàn cục lớn. Thử `min_doc_count` và `shard_min_doc_count` khác nhau. Giải thích vì sao shard_min_doc_count có thể loại term trước bước hợp nhất.

### Bài tập 4 — Sub-aggregation

Tính average price và total stock theo category. So sánh kết quả với truy vấn đối chứng cho từng category. Phân tích ảnh hưởng nếu Terms aggregation có document count error.

### Bài tập 5 — Multi-valued field

Aggregate theo `tags` và giải thích vì sao tổng `doc_count` của các bucket có thể vượt số document. So sánh `sum_other_doc_count` với số document duy nhất trong index.

### Câu hỏi

1. Terms aggregation tạo bucket từ field như thế nào?
2. `size` khác `shard_size` ở giai đoạn nào?
3. Vì sao shard_size lớn hơn có thể cải thiện count?
4. `doc_count_error_upper_bound` bằng 0, số dương và -1 có ý nghĩa gì?
5. `sum_other_doc_count` có phải số document duy nhất ngoài top N không?
6. Khi nào count theo key ordering có thể chính xác?
7. Vì sao `_count asc` không phù hợp để tìm top term hiếm trên nhiều shard?
8. `min_doc_count` khác `shard_min_doc_count` thế nào?
9. Vì sao field multi-valued làm tổng bucket count lớn hơn số document?
10. Khi nào nên chọn Composite aggregation thay cho Terms aggregation?

## 20. Tài liệu tham khảo chính thức

- [Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation): `size`, `shard_size`, ordering, count error và các tùy chọn Terms.
- [Aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations): khái niệm bucket và metric aggregation.
- [Keyword field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword): mapping field phục vụ exact match và aggregation.
- [Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation): duyệt bucket theo trang với `after_key`.
- [Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search): query, filter và aggregation trong Search request.

**Ghi nhớ:** Terms aggregation chọn top bucket từ các candidate do từng shard gửi về. `size` quyết định số bucket trả về; `shard_size` quyết định số candidate mỗi shard gửi lên coordinator. Hãy đọc `doc_count_error_upper_bound` để hiểu giới hạn sai số, `sum_other_doc_count` để biết lượng count nằm ngoài các bucket được trả về, và dùng `show_term_doc_count_error` khi cần sai số theo bucket. Chọn ordering phù hợp, giữ `shard_min_doc_count` thận trọng, tăng shard_size có đo lường và dùng Composite aggregation khi cần duyệt toàn bộ bucket. Đây là cách cân bằng độ chính xác, chi phí và yêu cầu báo cáo.

# Nested và lỗi ghép chéo điều kiện giữa các phần tử object

## Mục tiêu bài học

Trong chương **Mô hình tài liệu** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, lựa chọn giữa `object` và `nested` quyết định liệu Elasticsearch có giữ được quan hệ giữa các thuộc tính của **cùng một phần tử trong mảng object** khi thực thi truy vấn hay không.

Sau bài học, bạn có thể:

1. Giải thích cách Elasticsearch lập chỉ mục `object` và mảng object; nhận diện lỗi **ghép chéo điều kiện** (*cross-object matching*).
2. Phân biệt việc có **nhiều giá trị của một field** với việc có **nhiều object chứa những cặp giá trị phải đi cùng nhau**.
3. Sử dụng `nested` mapping và `nested` query để các điều kiện phải thỏa mãn trong **cùng một phần tử mảng**.
4. Đọc `inner_hits` để biết phần tử nested nào làm document cha khớp; dùng `score_mode`, `nested` sort, `nested`/`reverse_nested` aggregation khi cần.
5. Nhận diện lỗi với `must_not`, các field không thuộc nested path, phân trang và thống kê số document ở tầng Lucene.
6. So sánh chi phí của `nested` với `object`, đồng thời biết khi nào nên thay đổi mô hình dữ liệu hoặc reindex.

Ví dụ xuyên suốt dùng **Elasticsearch REST API / Kibana Dev Tools**, liên hệ với mapping, analyzer, Query DSL, relevance scoring, aggregation, quản trị shard, tối ưu truy vấn và tích hợp Java/Spring Data Elasticsearch. Những chi tiết về giới hạn nested field, cách sắp xếp và tính năng mở rộng cần kiểm tra theo phiên bản Elasticsearch thực tế.

## 1. Bài toán: mỗi sản phẩm có nhiều báo giá

Giả sử hệ thống lưu ba cuốn sách. Một sản phẩm có thể được nhiều nhà bán hàng chào giá:

```json
{
  "sku": "ES-001",
  "title": "Elasticsearch căn bản",
  "offers": [
    { "seller": "alpha", "price_vnd": 100000, "in_stock": true },
    { "seller": "beta", "price_vnd": 300000, "in_stock": false }
  ]
}
```

Bài toán nghiệp vụ: **Tìm sản phẩm có một báo giá của nhà bán `alpha` và chính báo giá đó có `price_vnd >= 200000`.**

Document trên **không** thỏa mãn yêu cầu:

- Báo giá của `alpha` có giá **100000**, thấp hơn mức 200000.
- Báo giá 300000 thuộc `beta`, không thuộc `alpha`.
- Không có **một phần tử** nào trong mảng `offers` đồng thời khớp cả hai điều kiện.

Điểm dễ nhầm là hai điều kiện riêng rẽ đều đúng trên document ở cấp cha:

- “Có seller = alpha?” → Có.
- “Có price_vnd >= 200000?” → Có.

Nhưng kết hợp chúng theo cách phẳng sẽ có thể trả về document, dù **không có báo giá hợp lệ**. Đây là lỗi **ghép chéo điều kiện giữa các phần tử object**.

### Dữ liệu sẽ dùng trong bài

| Product ID | Tên | Báo giá 1 | Báo giá 2 | Có báo giá của alpha ≥ 200000? |
|---|---|---|---|---|
| `p01` | Elasticsearch căn bản | alpha: 100000 | beta: 300000 | **Không** |
| `p02` | Lucene nâng cao | alpha: 250000 | beta: 150000 | **Có** |
| `p03` | Query DSL thực hành | alpha: 90000 | gamma: 260000 | **Không** |

**Đáp án đúng là chỉ `p02`.** Chúng ta sẽ dùng bảng này để so sánh mapping `object` với `nested` và kiểm tra bằng API thực tế.

## 2. Elasticsearch xử lý `object` thông thường như thế nào?

### 2.1. `object` là kiểu dữ liệu cho JSON object

Với một object đơn lẻ:

```json
{
  "supplier": {
    "name": "Alpha Books",
    "country": "VN"
  }
}
```

Elasticsearch thường cho phép tham chiếu các trường con bằng đường dẫn có dấu chấm, chẳng hạn `supplier.name` hoặc `supplier.country`. Một mapping kiểu `object` minh họa:

```json
{
  "supplier": {
    "type": "object",
    "properties": {
      "name": { "type": "keyword" },
      "country": { "type": "keyword" }
    }
  }
}
```

Với **một object**, việc truy vấn hai field con trên cùng document thường đúng ngữ nghĩa vì chúng đến từ một phần tử duy nhất.

### 2.2. Mảng object mặc định có thể bị làm phẳng

Khi `offers` là mảng object và sử dụng kiểu `object` thông thường, Elasticsearch không giữ ranh giới từng phần tử mảng trong cấu trúc lập chỉ mục theo cách một `bool` query ở cấp cha có thể ràng buộc hai field thuộc cùng phần tử.

Mô hình khái niệm cho `p01`:

```text
JSON nguồn:
offers: [
  { seller: "alpha", price_vnd: 100000 },
  { seller: "beta",  price_vnd: 300000 }
]

Các giá trị được lập chỉ mục theo đường dẫn field:
offers.seller      = ["alpha", "beta"]
offers.price_vnd   = [100000, 300000]
```

Đây là **minh họa về mất tương quan phần tử**, không phải JSON mà Elasticsearch nhất thiết trả ra khi dùng `GET _doc`. Trong `_source`, mảng object ban đầu vẫn có thể giữ nguyên hình dạng.

Khi thực thi một truy vấn ở cấp cha với hai điều kiện:

```json
{
  "bool": {
    "filter": [
      { "term": { "offers.seller": "alpha" } },
      { "range": { "offers.price_vnd": { "gte": 200000 } } }
    ]
  }
}
```

Elasticsearch có thể kiểm tra:

- Có ít nhất một giá trị `offers.seller` bằng `alpha`.
- Có ít nhất một giá trị `offers.price_vnd` lớn hơn hoặc bằng 200000.

Hai giá trị có thể đến từ **hai phần tử khác nhau**. `bool.filter` không có khái niệm “cùng chỉ số mảng” để bảo toàn mối quan hệ này với mapping `object`.

### 2.3. Vì sao đổi `must` sang `filter` không sửa được lỗi?

Sử dụng `must` thay cho `filter` ảnh hưởng ngữ nghĩa điểm số và cách query tham gia relevance, nhưng **không tạo lại ranh giới object đã mất trong chỉ mục**. Tương tự, đặt cả hai clause trong cùng một `bool` không buộc chúng khớp một phần tử mảng khi field vẫn là `object`.

| Cách làm | Có giữ được liên hệ “seller và price trong cùng offer” không? | Lý do |
|---|---|---|
| `bool.must` trên hai field của `object` | Không | Mỗi field được kiểm tra trên document cha |
| `bool.filter` trên hai field của `object` | Không | Filter không thay đổi cấu trúc lưu ranh giới mảng |
| `terms`/`range` kết hợp trên `object` | Không | Các điều kiện vẫn có thể khớp các phần tử khác nhau |
| Dùng `_source` để nhìn mảng | Có thể nhìn đúng dữ liệu nguồn | Chỉ nhìn thấy JSON, không tự sửa semantics của truy vấn |
| Mapping `offers` là `nested` và dùng `nested` query | **Có** | Query hoạt động trên mỗi nested document trước khi quy kết về cha |

**Vấn đề nằm ở mô hình dữ liệu và loại truy vấn**, không phải một tham số chấm điểm.

## 3. `nested` giải quyết bằng cách giữ từng phần tử như một đơn vị truy vấn

### 3.1. Cách hiểu `nested`

Với `offers` kiểu `nested`, Elasticsearch lập chỉ mục **mỗi phần tử object trong mảng như một Lucene document ẩn riêng**, có liên hệ với document cha. Các document thuộc một khối để Elasticsearch có thể thực hiện truy vấn liên kết cha–con bên trong Lucene.

Với `p01`, mô hình khái niệm:

```mermaid
flowchart TD
    P["Document cha p01: Elasticsearch căn bản"]
    P --> N1["Nested offer #1: seller alpha, price 100000"]
    P --> N2["Nested offer #2: seller beta, price 300000"]
    Q["Nested query: seller alpha AND price >= 200000"] --> N1
    Q --> N2
    N1 --> C1["seller đúng; giá sai"]
    N2 --> C2["giá đúng; seller sai"]
    C1 --> R["Không có nested offer nào thỏa cả hai"]
    C2 --> R
```

Khác với `object` thông thường, hai điều kiện được đánh giá trên **từng nested document**. Document cha chỉ được trả về khi có ít nhất một nested document thỏa toàn bộ query đặt bên trong `nested`.

### 3.2. Mapping cơ bản

```json
{
  "offers": {
    "type": "nested",
    "properties": {
      "seller": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "in_stock": { "type": "boolean" }
    }
  }
}
```

`nested` khác `object` ở **cách các phần tử được lập chỉ mục** và ở **cú pháp truy vấn/aggregation cần dùng**. Document JSON mà ứng dụng gửi lên có thể vẫn giống hệt: `offers` là mảng object bình thường. `_source` thường giữ mảng ban đầu, còn Elasticsearch sử dụng các Lucene document ẩn cho truy vấn nested.

### 3.3. Truy vấn nested đúng

```json
{
  "nested": {
    "path": "offers",
    "query": {
      "bool": {
        "filter": [
          { "term": { "offers.seller": "alpha" } },
          { "range": { "offers.price_vnd": { "gte": 200000 } } }
        ]
      }
    },
    "score_mode": "none"
  }
}
```

Giải thích:

- `path: "offers"` chỉ ra nested field có các phần tử cần xét.
- Các field của phần tử nested được tham chiếu qua đường dẫn `offers.seller`, `offers.price_vnd`.
- `bool.filter` gộp hai điều kiện **bên trong cùng nested query**, nên phải cùng đúng trên một nested document.
- `score_mode: "none"` thích hợp khi chỉ cần lọc đúng/sai; không mang điểm số nested child lên document cha.

**Kết quả với dữ liệu mẫu: chỉ `p02`.** Giá của alpha trong `p01` và `p03` đều dưới ngưỡng; giá cao của beta/gamma không được “mượn” để kết hợp với seller alpha.

## 4. Thực hành có thể chạy lại: `object` sai và `nested` đúng

Bài lab dùng **Kibana Dev Tools Console** hoặc Elasticsearch HTTP client có quyền tương ứng. Tên index được chọn để tách biệt hai cách lập chỉ mục:

- `es-lab-offers-flat-003`: `offers` dùng kiểu `object` thường.
- `es-lab-offers-nested-003`: `offers` dùng kiểu `nested`.

Đây là **hai index thực hành riêng**, không dùng cho dữ liệu sản xuất. Trước khi tạo, kiểm tra:

```http
HEAD /es-lab-offers-flat-003
HEAD /es-lab-offers-nested-003
```

Nếu một index đã tồn tại, đổi sang tên khác chưa sử dụng và thay nhất quán trong các request liên quan. Không xóa dữ liệu khác để chạy lại lab.

### Bước 1 — Tạo index với `object` thông thường

```http
PUT /es-lab-offers-flat-003
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "title": { "type": "text" },
      "offers": {
        "type": "object",
        "properties": {
          "seller": { "type": "keyword" },
          "price_vnd": { "type": "long" },
          "in_stock": { "type": "boolean" }
        }
      }
    }
  }
}
```

Trong index này, `offers.seller` và `offers.price_vnd` được đánh giá như các field đa giá trị của document cha. Cách lập chỉ mục này phù hợp nếu truy vấn chỉ cần kiểm tra độc lập từng field, nhưng không đủ cho bài toán ghép điều kiện theo **cùng một offer**.

### Bước 2 — Nạp ba sản phẩm bằng Bulk API

`_bulk` dùng định dạng **NDJSON**: mỗi lệnh `index` và document nằm trên các dòng riêng, payload kết thúc bằng ký tự xuống dòng. Không đặt tất cả trong một JSON array.

```http
POST /es-lab-offers-flat-003/_bulk
{"index":{"_id":"p01"}}
{"sku":"ES-001","title":"Elasticsearch căn bản","offers":[{"seller":"alpha","price_vnd":100000,"in_stock":true},{"seller":"beta","price_vnd":300000,"in_stock":false}]}
{"index":{"_id":"p02"}}
{"sku":"LC-002","title":"Lucene nâng cao","offers":[{"seller":"alpha","price_vnd":250000,"in_stock":true},{"seller":"beta","price_vnd":150000,"in_stock":true}]}
{"index":{"_id":"p03"}}
{"sku":"QD-003","title":"Query DSL thực hành","offers":[{"seller":"alpha","price_vnd":90000,"in_stock":false},{"seller":"gamma","price_vnd":260000,"in_stock":true}]}

```

**Kiểm tra phản hồi Bulk:** HTTP 200 cho toàn request chưa bảo đảm mỗi item thành công. Trường `errors` phải là `false`; nếu `true`, xem `items[].index.status` và `items[].index.error` rồi sửa những thao tác lỗi.

Trong phòng lab cần nhìn thấy dữ liệu qua search ngay sau Bulk:

```http
POST /es-lab-offers-flat-003/_refresh
GET /es-lab-offers-flat-003/_count
```

Kết quả mong đợi của `_count` là **3 document cha** nếu index mới và ba thao tác thành công. Chạy lại cùng Bulk với các `_id` cố định sẽ ghi lại ba document cùng ID, không tạo thêm document logic có ID khác.

### Bước 3 — Chạy truy vấn ghép chéo trên `object`

```http
GET /es-lab-offers-flat-003/_search
{
  "size": 10,
  "_source": ["sku", "title", "offers"],
  "query": {
    "bool": {
      "filter": [
        { "term": { "offers.seller": "alpha" } },
        { "range": { "offers.price_vnd": { "gte": 200000 } } }
      ]
    }
  }
}
```

**Kết quả dự kiến: `p01`, `p02` và `p03` đều có thể được trả về.**

| ID | Có seller alpha? | Có offer giá ≥ 200000? | Có *cùng* offer alpha giá ≥ 200000? | Kết quả truy vấn `object` |
|---|---|---|---|---|
| `p01` | Có | Có, beta 300000 | **Không** | Khớp sai nghiệp vụ |
| `p02` | Có | Có, alpha 250000 | **Có** | Khớp đúng |
| `p03` | Có | Có, gamma 260000 | **Không** | Khớp sai nghiệp vụ |

Đó chính là **false positive ở cấp nghiệp vụ**: Elasticsearch làm đúng theo cấu trúc index kiểu `object`, nhưng cấu trúc này không biểu diễn ràng buộc “các field của cùng một offer”.

### Bước 4 — Tạo index với `nested` mapping

```http
PUT /es-lab-offers-nested-003
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "title": { "type": "text" },
      "offers": {
        "type": "nested",
        "properties": {
          "seller": { "type": "keyword" },
          "price_vnd": { "type": "long" },
          "in_stock": { "type": "boolean" }
        }
      }
    }
  }
}
```

Đây là thay đổi mang tính mô hình dữ liệu. Elasticsearch không cho bạn đổi trực tiếp field `offers` đã có từ `object` sang `nested` trong index hiện hữu theo cách dữ liệu cũ tự chuyển đổi. Chúng ta tạo một **index mới** với mapping đúng.

### Bước 5 — Reindex từ nguồn flat sang nested

Dữ liệu `_source` của index flat vẫn chứa mảng object ban đầu, nên có thể xây lại các cấu trúc tìm kiếm trong index mới bằng `_reindex`:

```http
POST /_reindex?refresh=true
{
  "source": {
    "index": "es-lab-offers-flat-003"
  },
  "dest": {
    "index": "es-lab-offers-nested-003"
  }
}
```

Với nguồn chỉ có ba document và index đích chưa có dữ liệu, phản hồi thành công thường có `created: 3`, `failures: []`. Quan sát trường `failures` và các chỉ số hoàn thành thực tế trước khi tin rằng mọi document đã được chuyển.

**Lưu ý:** `_reindex` không tự copy mapping/settings của index nguồn; vì vậy đã tạo index đích với `nested` mapping **trước** khi chạy. `refresh=true` dùng để tìm kiếm kết quả ngay trong lab. Với hệ thống lớn, phải thiết kế kế hoạch thời gian, tải, đồng bộ ghi và cutover riêng.

Xác minh:

```http
GET /es-lab-offers-nested-003/_mapping
GET /es-lab-offers-nested-003/_count
GET /es-lab-offers-nested-003/_doc/p01
```

- `_mapping`: `offers.type` phải là `nested`.
- `_count`: dự kiến bằng **3** document cha.
- `GET _doc/p01`: `_source.offers` vẫn là mảng có hai báo giá như dữ liệu ban đầu.

### Bước 6 — Dùng nested query để lấy kết quả chính xác

```http
GET /es-lab-offers-nested-003/_search
{
  "size": 10,
  "_source": ["sku", "title", "offers"],
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "filter": [
            { "term": { "offers.seller": "alpha" } },
            { "range": { "offers.price_vnd": { "gte": 200000 } } }
          ]
        }
      },
      "score_mode": "none"
    }
  }
}
```

**Kết quả đúng: chỉ `p02`.** Đây là kiểm chứng quan trọng nhất của bài.

Elasticsearch kiểm tra cả `seller` và `price_vnd` **trên từng nested offer**. Nó chỉ đưa `p02` lên kết quả cha vì offer `{"seller":"alpha","price_vnd":250000,...}` thỏa đồng thời hai điều kiện.

### Bước 7 — Vì sao không thể dùng query phẳng trên nested index?

Nếu chỉ copy nguyên truy vấn `bool.filter` từ index flat sang index nested mà không bọc trong `nested` query, các clause trên `offers.seller` và `offers.price_vnd` thường **không trả parent document theo cách mong muốn**.

Các giá trị của nested field nằm trong các Lucene document ẩn; truy vấn trên document cha phải sử dụng cơ chế *block join* để nối kết quả nested về cha. Elasticsearch cung cấp `nested` query làm công cụ chuẩn cho tác vụ này.

**Kết luận kỹ thuật:** `type: nested` và cú pháp `nested` query cần đi cùng nhau. Đổi mapping nhưng giữ nguyên toàn bộ Query DSL cũ có thể thay lỗi false positive bằng lỗi không thấy document.

## 5. `inner_hits`: xác định phần tử nào làm document cha khớp

Một `nested` query bình thường trả về **document cha**. Phần `_source.offers` của cha có thể chứa cả các offer khớp và không khớp. Với ứng dụng hiển thị đúng báo giá, bạn cần biết **nested offer nào** đã vượt điều kiện.

Sử dụng `inner_hits`:

```http
GET /es-lab-offers-nested-003/_search
{
  "_source": ["sku", "title"],
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "filter": [
            { "term": { "offers.seller": "alpha" } },
            { "range": { "offers.price_vnd": { "gte": 200000 } } }
          ]
        }
      },
      "score_mode": "none",
      "inner_hits": {
        "name": "matching_offers",
        "size": 5
      }
    }
  }
}
```

Quan sát phản hồi:

- `hits.hits[]` ở cấp ngoài là document cha, dự kiến có `p02`.
- Trong hit của `p02`, `inner_hits.matching_offers.hits.hits[]` chứa nested offer khớp.
- `inner_hits` có thể chứa `_nested` với thông tin vị trí phần tử trong mảng; dữ liệu `_source` ở inner hit mô tả nested object tương ứng.
- Theo bộ mẫu, nested offer khớp là `seller: "alpha", price_vnd: 250000`.

### Vì sao `inner_hits` quan trọng?

Nếu bỏ `inner_hits` nhưng trả toàn bộ `_source.offers`, client nhận cả offer `beta: 150000` và có thể hiển thị nhầm giá, khiến người dùng tưởng toàn bộ mảng đều thỏa query.

Ứng dụng Java/Spring Data Elasticsearch hoặc backend REST cần **hiển thị đúng phần tử nested khớp**, có thể dùng `inner_hits` hoặc xử lý bổ sung sau khi đọc document cha. `inner_hits` tiện lợi nhưng có chi phí fetch và dữ liệu trả về; giới hạn `size` hợp lý khi một sản phẩm có rất nhiều offers.

**Đừng hiểu `inner_hits` là kết quả top-level độc lập:** đơn vị chính của `_search` vẫn là document cha; inner hits là thông tin bổ sung cho từng hit cha.

## 6. Kết hợp điều kiện: đặt đúng phạm vi nested

### 6.1. Một offer phải đồng thời thỏa ba điều kiện

Bài toán mở rộng: `seller = "alpha"`, `price_vnd >= 200000`, và `in_stock = true` cùng thuộc **một offer**.

```http
GET /es-lab-offers-nested-003/_search
{
  "_source": ["sku", "title"],
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "filter": [
            { "term": { "offers.seller": "alpha" } },
            { "range": { "offers.price_vnd": { "gte": 200000 } } },
            { "term": { "offers.in_stock": true } }
          ]
        }
      },
      "score_mode": "none"
    }
  }
}
```

Với dữ liệu mẫu, vẫn chỉ `p02`. Các điều kiện ở **cùng một nested bool** nên phải được kiểm tra trên cùng một báo giá.

### 6.2. Hai nested query tách biệt có thể khớp hai phần tử khác nhau

Xem truy vấn sau:

```json
{
  "bool": {
    "filter": [
      {
        "nested": {
          "path": "offers",
          "query": { "term": { "offers.seller": "alpha" } }
        }
      },
      {
        "nested": {
          "path": "offers",
          "query": { "range": { "offers.price_vnd": { "gte": 200000 } } }
        }
      }
    ]
  }
}
```

Nó có nghĩa:

1. Document cha có **ít nhất một** offer của alpha.
2. Document cha có **ít nhất một** offer giá ≥ 200000.

Đây là **hai mệnh đề tồn tại độc lập**. Chúng vẫn có thể khớp các offers khác nhau; kết quả có thể là cả `p01`, `p02`, `p03`.

Vì vậy, dù mapping đã là `nested`, nếu muốn buộc điều kiện cùng một phần tử, hãy đặt chúng **trong cùng một nested query**.

### 6.3. Kết hợp điều kiện ở document cha với điều kiện nested

Ví dụ muốn tìm sách có tiêu đề chứa “Lucene” **và** có offer alpha giá ≥ 200000:

```http
GET /es-lab-offers-nested-003/_search
{
  "_source": ["sku", "title"],
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Lucene" } }
      ],
      "filter": [
        {
          "nested": {
            "path": "offers",
            "query": {
              "bool": {
                "filter": [
                  { "term": { "offers.seller": "alpha" } },
                  { "range": { "offers.price_vnd": { "gte": 200000 } } }
                ]
              }
            },
            "score_mode": "none"
          }
        }
      ]
    }
  }
}
```

Kết quả dự kiến là `p02`. Điều kiện `title` xét trên **document cha**, còn nhóm điều kiện `offers.*` xét trên **nested offer**; cấu trúc Query DSL phản ánh đúng phạm vi của từng điều kiện.

## 7. Bẫy `must_not` trong nested query

Một nhầm lẫn tinh vi là đặt `must_not` **bên trong** nested query rồi cho rằng đã loại bỏ tất cả document cha có một offer không được phép.

### 7.1. Ý nghĩa của `must_not` bên trong nested

Ví dụ:

```json
{
  "nested": {
    "path": "offers",
    "query": {
      "bool": {
        "must_not": [
          { "term": { "offers.seller": "gamma" } }
        ]
      }
    }
  }
}
```

Query này tìm **document cha có ít nhất một nested offer không thuộc gamma**. Document `p03` vẫn có offer `alpha`, nên **vẫn có thể được trả về**, dù cùng document cha có thêm offer `gamma`.

Đó là vì nested query theo mặc định trả cha nếu **ít nhất một** nested child khớp. Một child bị loại bởi `must_not` không có nghĩa mọi child khác cũng bị loại.

### 7.2. Muốn loại sản phẩm có bất kỳ offer gamma nào?

Đặt `must_not` ở **cấp document cha**, bọc một nested query dương:

```http
GET /es-lab-offers-nested-003/_search
{
  "_source": ["sku", "title"],
  "query": {
    "bool": {
      "must_not": [
        {
          "nested": {
            "path": "offers",
            "query": {
              "term": { "offers.seller": "gamma" }
            }
          }
        }
      ]
    }
  }
}
```

Với bộ dữ liệu mẫu, kết quả là **`p01` và `p02`**; `p03` bị loại vì có ít nhất một offer gamma.

| Yêu cầu nghiệp vụ | Vị trí phủ định phù hợp |
|---|---|
| Có một offer của alpha và offer **đó** không hết hàng | `must_not` bên trong cùng nested query cùng điều kiện seller alpha |
| Không tồn tại bất kỳ offer của gamma trong sản phẩm | `bool.must_not` ở cấp cha chứa một nested query tìm gamma |

Phân biệt hai loại phủ định giúp tránh những bộ lọc “không có X” trả về kết quả sai dù đã dùng `nested`.

## 8. Relevance: `score_mode` khi nested field chứa text

Trong lab, `seller` là `keyword` và `price_vnd` là số, nên chúng ta chủ yếu dùng filter. Nhưng một nested offer có thể có `note` kiểu `text` hoặc `description` để người dùng tìm kiếm toàn văn.

Nếu truy vấn nested có phần chấm điểm, nhiều nested child trong một parent có thể có các điểm khác nhau. Tham số `score_mode` cho phép quyết định cách kết hợp điểm của các nested child khớp để đóng góp vào điểm của parent:

| `score_mode` | Ý nghĩa |
|---|---|
| `avg` | Trung bình điểm của các nested child khớp |
| `max` | Lấy điểm cao nhất |
| `min` | Lấy điểm thấp nhất |
| `sum` | Cộng điểm các nested child |
| `none` | Không đóng góp điểm từ nested query |

Ví dụ khái niệm nếu mapping `offers.note` là `text`:

```json
{
  "nested": {
    "path": "offers",
    "query": {
      "match": { "offers.note": "giao hàng nhanh" }
    },
    "score_mode": "max"
  }
}
```

`score_mode: "max"` phù hợp nếu sản phẩm được xếp hạng chủ yếu dựa vào offer phù hợp nhất. Việc chọn `avg`, `sum` hay `max` là quyết định relevance cần đo bằng dữ liệu và truy vấn thực tế.

**Lưu ý:** `_score` của nested query không phải là tổng giá trị `price_vnd`; giá là dữ liệu số nghiệp vụ, còn score là mức độ liên quan do công cụ tìm kiếm tính. Khi chỉ cần lọc theo giá hoặc seller, `filter` và `score_mode: none` giúp phản ánh mục tiêu rõ hơn.

## 9. Nested sort: lấy giá của đúng nhóm offer

Giả sử cần **sắp sản phẩm theo giá chào của seller alpha tăng dần**. Mỗi sản phẩm có nhiều offer; sort cần chọn giá **trong đúng nested path** và giới hạn về seller.

Với index nested đã tạo:

```http
GET /es-lab-offers-nested-003/_search
{
  "size": 10,
  "_source": ["sku", "title"],
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "offers.price_vnd": {
        "order": "asc",
        "mode": "min",
        "nested": {
          "path": "offers",
          "filter": {
            "term": { "offers.seller": "alpha" }
          }
        }
      }
    }
  ]
}
```

Giá alpha theo sản phẩm:

| ID | Giá của alpha | Vị trí khi sort tăng |
|---|---:|---:|
| `p03` | 90000 | 1 |
| `p01` | 100000 | 2 |
| `p02` | 250000 | 3 |

Kết quả mong đợi: **`p03` → `p01` → `p02`**. `nested.filter` bảo đảm chỉ chọn giá từ offer của alpha; `mode: "min"` quy định cách lấy giá nếu cùng một product có nhiều offer alpha.

Nếu bỏ nested filter, sort có thể dùng giá của seller khác; khi đó thứ tự có thể không tương ứng với yêu cầu nghiệp vụ. Khi sản phẩm **không có offer** thỏa filter, cần quyết định cách xử lý missing value phù hợp cho bài toán (sắp cuối, loại khỏi kết quả bằng query, v.v.).

## 10. Nested aggregation và `reverse_nested`

### 10.1. Vì sao không dùng aggregation phẳng trên field nested?

Nếu muốn thống kê **số offer theo seller**, một `terms aggregation` đặt trực tiếp ở cấp root trên `offers.seller` của mapping nested sẽ không thực hiện đúng traversal của nested documents. Cần bước chuyển từ parent sang nested context bằng `nested aggregation`.

```http
GET /es-lab-offers-nested-003/_search
{
  "size": 0,
  "aggs": {
    "all_offers": {
      "nested": {
        "path": "offers"
      },
      "aggs": {
        "offers_by_seller": {
          "terms": {
            "field": "offers.seller",
            "size": 10
          }
        }
      }
    }
  }
}
```

Bộ dữ liệu có **6 offer** (mỗi sản phẩm 2):

- Seller `alpha`: **3 offer**.
- Seller `beta`: **2 offer**.
- Seller `gamma`: **1 offer**.

`all_offers.doc_count` thường là **6**, vì aggregation đang ở **nested context**, tức đếm nested documents chứ không phải document sản phẩm.

### 10.2. `reverse_nested` quay lại đếm document cha

Trong một bucket seller, đôi khi nghiệp vụ muốn đếm **số sản phẩm khác nhau** có offer của seller đó, thay vì số offer. Nếu một sản phẩm có hai offer cùng seller, đếm nested offer và đếm product sẽ khác nhau.

Sử dụng `reverse_nested` để quay từ nested documents trở lại parent:

```http
GET /es-lab-offers-nested-003/_search
{
  "size": 0,
  "aggs": {
    "all_offers": {
      "nested": {
        "path": "offers"
      },
      "aggs": {
        "by_seller": {
          "terms": {
            "field": "offers.seller",
            "size": 10
          },
          "aggs": {
            "unique_products": {
              "reverse_nested": {}
            }
          }
        }
      }
    }
  }
}
```

Ý nghĩa:

- `by_seller.buckets[].doc_count`: số **nested offer** của seller tương ứng.
- `by_seller.buckets[].unique_products.doc_count`: số **document cha** liên quan, tính trong bucket đó.

Ở bộ dữ liệu hiện tại, mỗi seller chỉ xuất hiện tối đa một lần trên mỗi sản phẩm nên hai con số tình cờ giống nhau: alpha 3, beta 2, gamma 1. Nếu thêm một offer alpha thứ hai vào `p02`, số nested offer của alpha tăng lên 4 nhưng số sản phẩm có seller alpha vẫn là 3.

**Ghi nhớ phạm vi:** aggregation đặt trong `nested` làm việc trên nested documents, còn `reverse_nested` đưa ngữ nghĩa về cấp cha. Phải đặt đúng phạm vi trước khi diễn giải `doc_count` thành số “sản phẩm”.

### 10.3. Thống kê giá theo seller

Bạn có thể thêm `min`, `max` hoặc `avg` aggregation trên `offers.price_vnd` bên trong bucket seller, ví dụ:

```json
{
  "avg_price": {
    "avg": {
      "field": "offers.price_vnd"
    }
  }
}
```

Đặt aggregation này **trong nested terms bucket** của từng seller để tính giá trên chính các offer thuộc seller đó. Với alpha, giá mẫu 100000, 250000, 90000 có trung bình:

\[
\frac{100000 + 250000 + 90000}{3}
= 146666{,}67\ \text{VND (xấp xỉ)}.
\]

Kết quả thực tế của Elasticsearch là số thực; số chữ số thập phân có thể phụ thuộc cách biểu diễn JSON.

## 11. Dữ liệu nested chiếm thêm tài nguyên như thế nào?

### 11.1. Parent document không phải tất cả Lucene document

Với một product có hai offer nested:

- Một Lucene document biểu diễn **product cha**.
- Hai Lucene document ẩn biểu diễn **hai offer nested**.

Nếu cả ba sản phẩm trong lab đều có hai offer, số Lucene documents vật lý có thể tương ứng **9** (3 parent + 6 nested) ở trạng thái đơn giản chưa có thay đổi/xóa/merge. Tuy nhiên:

```http
GET /es-lab-offers-nested-003/_count
```

vẫn trả **3 document cha** theo cách đếm document nghiệp vụ.

Một số thống kê ở tầng Lucene, chẳng hạn `docs.count` trong `_cat/indices`, có thể bao gồm nested documents ẩn và các chi tiết phụ thuộc tình trạng index. Vì vậy không nên lấy số này thay thế vô điều kiện cho `_count` của sản phẩm.

### 11.2. Nested có thêm chi phí

| Khía cạnh | `object` thông thường | `nested` |
|---|---|---|
| Tương quan field cùng phần tử mảng | Không bảo đảm khi query kết hợp | Được giữ khi dùng một nested query đúng phạm vi |
| Số Lucene documents | Thường một document cho parent | Thêm document ẩn cho mỗi nested object |
| Query DSL | Dùng field path trực tiếp | Phải bọc trong `nested` query, có block join |
| Aggregation | Aggregation trên field ở cấp cha | Cần `nested`; có thể dùng `reverse_nested` |
| Hiển thị phần tử khớp | Có thể tự lọc lại từ `_source` | Có `inner_hits`, đổi lại thêm chi phí fetch |
| Chi phí ghi/cập nhật | Thường ít Lucene docs hơn | Cập nhật nested có thể đòi hỏi lập chỉ mục lại parent và các nested child liên quan |
| Độ phức tạp | Đơn giản | Cao hơn về mapping, query, sort và aggregation |

Elasticsearch áp dụng những giới hạn nhằm tránh lạm dụng nested, như số nested fields khác nhau trong mapping hoặc số nested objects trong một document. Tên setting, giá trị mặc định và các đặc tính khác có thể khác theo phiên bản. Trước khi cho phép hàng chục nghìn phần tử nested trong một document, cần kiểm tra giới hạn áp dụng và benchmark.

### 11.3. Cập nhật một phần tử nested có thực sự “in-place” không?

Document nghiệp vụ vẫn được quản lý dưới parent `_id`. Nếu muốn thay đổi giá của offer beta trong `p01`, có thể dùng Update API với script hoặc gửi lại document nguồn đã chỉnh sửa.

Điều cần hiểu: Lucene index tổ chức những nested objects thành các document ẩn liên quan tới parent; cập nhật một giá trị nested không đơn giản là thay byte của một child tại chỗ trong segment bất biến. Về mặt lập chỉ mục, thay đổi có thể dẫn tới việc lập chỉ mục lại document cha và các nested documents liên quan.

Nếu mỗi sản phẩm có hàng nghìn offers được cập nhật liên tục độc lập, chi phí này có thể đáng kể. Khi đó cân nhắc **tách offer thành document/index riêng**, thiết kế truy vấn/hợp nhất dữ liệu ở tầng ứng dụng, hoặc dùng mô hình quan hệ phù hợp.

### 11.4. Reindex khi đổi `object` sang `nested`

`offers` đã là `object` trong index hiện hữu thì việc update mapping đơn giản thường **không thể** biến nó thành `nested`. Các Lucene documents của dữ liệu đã lập chỉ mục không tự được xây lại theo mô hình mới.

Quy trình an toàn ở mức khái niệm:

```mermaid
flowchart LR
    A["Index cũ: offers là object"] --> B["Tạo index mới: offers là nested"]
    B --> C["Reindex / nhập lại từ _source"]
    C --> D["So sánh số parent và truy vấn nghiệp vụ"]
    D --> E["Chuyển alias / ứng dụng có kiểm soát"]
```

Nếu index cũ vẫn nhận ghi trong thời gian `_reindex`, cần kế hoạch đồng bộ các thay đổi phát sinh, hoặc tạm dừng/điều phối ghi trước cutover. Snapshot và khả năng khôi phục cũng cần được xem xét theo quy trình vận hành; `_reindex` không tự giải quyết toàn bộ việc chuyển đổi dữ liệu có ghi đồng thời.

## 12. Khi nào dùng `object`, `nested` hay thiết kế khác?

### 12.1. Dùng `object` khi...

- Một field chứa **một object** và truy vấn theo các field con không có vấn đề ghép chéo giữa nhiều phần tử.
- Mảng object chỉ để hiển thị, còn hệ thống không dùng Elasticsearch để kết hợp điều kiện trên các thuộc tính **của cùng phần tử**.
- Các giá trị field được truy vấn độc lập; không có yêu cầu bảo toàn cặp giá trị ở từng phần tử.
- Ưu tiên chi phí đơn giản và có bộ kiểm thử chứng minh truy vấn phẳng đúng nghiệp vụ.

Ví dụ lưu supplier chính duy nhất cho mỗi product:

```json
{
  "supplier": {
    "id": "SUP-01",
    "country": "VN"
  }
}
```

Ở đây `object` thường là lựa chọn hợp lý.

### 12.2. Dùng `nested` khi...

- Có **mảng object** và một truy vấn phải yêu cầu nhiều thuộc tính của **cùng phần tử**.
- Cần truy xuất những phần tử khớp bằng `inner_hits`.
- Cần nested aggregation/sort theo thuộc tính của từng phần tử mảng.
- Số lượng nested object được kiểm soát và tần suất cập nhật parent không gây chi phí vượt mức chấp nhận.

Ví dụ offers, variants sản phẩm, danh sách thành viên với role theo từng dự án, hoặc các điều kiện “một item trong order có cả mã và số lượng xác định”.

### 12.3. Cân nhắc document/index riêng khi...

- Mỗi parent có rất nhiều child và child thay đổi độc lập thường xuyên.
- Child cần được tìm kiếm, phân trang, cập nhật, phân quyền hoặc quản lý vòng đời như một thực thể riêng.
- Dữ liệu và truy vấn không còn phù hợp với một document nguồn lớn chứa toàn bộ child.

Nếu tách offers thành document riêng, ví dụ mỗi offer mang `product_id`, việc lấy danh sách product có offer phù hợp phải xử lý quan hệ theo cách khác: ứng dụng có thể tìm offer rồi lấy product tương ứng hoặc dùng một mô hình join phù hợp điều kiện thực tế. Elasticsearch không vận hành giống cơ sở dữ liệu quan hệ với join tùy ý giữa mọi index.

Một số trường hợp có thể cân nhắc kiểu `join` parent-child của Elasticsearch trong **cùng index** nếu có nhu cầu quản lý child độc lập và hiểu các ràng buộc routing/hiệu năng. Tuy vậy, parent-child join cũng có chi phí truy vấn và không mặc nhiên tốt hơn nested. Chỉ sử dụng khi workload chứng minh cần mô hình đó.

### 12.4. `flattened` có giải quyết cùng bài toán không?

Kiểu `flattened` phù hợp với một số object có số key linh hoạt hoặc không xác định trước, giúp hạn chế mapping explosion. Nhưng `flattened` **không tự tạo semantics “hai điều kiện phải nằm trong cùng phần tử mảng object”** như `nested`. Vì thế, không thay thế `nested` bằng `flattened` chỉ để tránh chi phí mà không đánh giá lại truy vấn nghiệp vụ.

## 13. Một số lỗi truy vấn và dấu hiệu chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Tìm seller alpha và giá cao nhưng trả product chỉ có giá cao của beta | Field `offers` được mapping là `object` và query kết hợp ở cấp cha | Đọc `GET /index/_mapping`, so sánh từng offer trong `_source` |
| Đổi `offers` thành `nested` nhưng query cũ không trả kết quả | Query chưa dùng `nested.path` | Bao tất cả điều kiện liên quan trong `nested` query |
| Dùng hai `nested` query riêng mà vẫn có kết quả ghép chéo | Hai nested query xét hai điều kiện tồn tại độc lập | Gộp điều kiện vào một `nested.query.bool` |
| `inner_hits` không xuất hiện | Query không có `inner_hits`, tên path sai, hoặc không có nested hit | Kiểm tra mapping, `path`, phần nested query và kết quả |
| `must_not` trong nested vẫn trả product có seller bị cấm | Một nested child khác không khớp điều kiện cấm nhưng thỏa phủ định | Đặt `bool.must_not` ở cấp cha bọc nested query dương |
| Aggregation theo seller trả rỗng hoặc sai | Chưa vào nested context | Dùng `nested aggregation` trước `terms` |
| `doc_count` của aggregation cao hơn số product | Đang đếm nested offer, không phải parent | Dùng `reverse_nested` để đếm parent khi cần |
| `_cat/indices` khác `_count` | Lucene docs có cả nested docs ẩn, và có thể có deleted docs | Phân biệt thông số Lucene với document nghiệp vụ |
| Sort giá theo seller sai | Thiếu `nested.path` hoặc `nested.filter` | Chỉ sort theo những nested offer thuộc seller mong muốn |
| Bulk báo thành công một phần | Sai mapping/field type hoặc item lỗi | Xem `errors` và `items[].index.error` |
| Lỗi path không được mapping là nested | Field đang là `object` hoặc path không đúng | Đọc mapping trước khi dùng nested query |
| Chi phí cập nhật product có nhiều child tăng | Mỗi nested object tạo thêm Lucene doc; cập nhật parent tái lập chỉ mục | Benchmark; cân nhắc tách child nếu cập nhật độc lập thường xuyên |

### Chẩn đoán nhanh

```mermaid
flowchart TD
    A["Query cần nhiều điều kiện trong cùng một phần tử?"] -->|Không| B["object có thể đủ"]
    A -->|Có| C{"Mapping field là nested?"}
    C -->|Không| D["Tạo index mới với nested rồi reindex"]
    C -->|Có| E{"Các điều kiện nằm trong cùng nested query?"}
    E -->|Không| F["Gộp điều kiện trong một nested bool"]
    E -->|Có| G["Chạy query, đối chiếu inner_hits và _source"]
    G --> H["Kiểm tra sort / nested aggregation nếu cần"]
```

Trong hệ thống thực, luôn kiểm chứng với **dữ liệu phản ví dụ**: ít nhất một parent có seller thỏa một điều kiện và seller khác thỏa điều kiện còn lại. Chỉ test “happy path” như `p02` sẽ không phát hiện lỗi ghép chéo.

## 14. Lưu ý khi tích hợp Java hoặc Spring Data Elasticsearch

Các API tìm kiếm của Elasticsearch vẫn dùng cùng ngữ nghĩa mapping/query dù ứng dụng gửi request từ Kibana, HTTP client Java hay Spring Data Elasticsearch.

Ví dụ ứng dụng có entity `Product` chứa `List<Offer> offers`:

- Kiểu dữ liệu ở Java chỉ mô tả cấu trúc trong ứng dụng; **không bảo đảm Elasticsearch sẽ tự coi field đó là nested**.
- Mapping Elasticsearch của `offers` phải khai báo `type: nested`, thông qua JSON mapping hoặc cơ chế mapping của thư viện đang dùng.
- Query phía Java phải tạo đúng `nested` clause với `path: "offers"` và chứa các điều kiện cần ràng buộc trong cùng phần tử.
- Khi UI hiển thị offer làm product khớp, phải xem xét `inner_hits` hoặc xử lý rõ ràng từ dữ liệu nguồn.
- Khi thay đổi model từ object sang nested, cần xây lại index/mapping và có kế hoạch di chuyển dữ liệu; chỉ thay kiểu field trong class Java không chuyển đổi Lucene index đã có.

Bên cạnh đó, **mapping của nested child** vẫn cần đúng kiểu field: seller là `keyword` để lọc chính xác; giá `long` để dùng `range`, sort và aggregation; mô tả offer là `text` nếu cần analyzer/relevance; dữ liệu vector cần mapping và cấu trúc tìm kiếm tương ứng khi học vector search.

## 15. Câu hỏi tự kiểm tra

1. Mảng `offers` của `p01` có offer alpha giá 100000 và beta giá 300000. Vì sao query phẳng `seller = alpha AND price >= 200000` có thể khớp `p01`?
2. Khi `offers` là `nested`, mỗi phần tử mảng được lập chỉ mục khác với `object` thông thường thế nào?
3. Vì sao đổi `bool.must` thành `bool.filter` trên mapping object không khắc phục false positive?
4. Với ba document mẫu, query nested đúng phải trả những product ID nào?
5. Vì sao hai nested query riêng biệt, một tìm seller alpha và một tìm giá ≥ 200000, vẫn có thể tái tạo lỗi ghép chéo?
6. `inner_hits` trả về thêm thông tin gì so với `_source` của parent?
7. Nếu muốn loại product chứa **bất kỳ** offer gamma nào, `must_not` đặt ở cấp nào?
8. `score_mode: none` hữu ích khi nào? `score_mode: max` có thể thích hợp cho tình huống nào?
9. Làm thế nào để sắp product theo **giá của alpha**, thay vì giá bất kỳ của các seller khác?
10. Nested aggregation `all_offers.doc_count` bằng bao nhiêu trong lab? Còn `GET /index/_count` là bao nhiêu?
11. `reverse_nested` giải quyết vấn đề nào khi một product có nhiều offer của cùng seller?
12. Tại sao cập nhật liên tục hàng nghìn nested offers trong cùng parent có thể tốn chi phí?
13. Có thể đổi mapping `offers` từ `object` sang `nested` bằng một lệnh update field type mà dữ liệu cũ tự chuyển không?
14. Với object có key linh hoạt, `flattened` có tự giữ mối quan hệ từng phần tử mảng như nested không?
15. Nếu Java entity chứa `List<Offer>`, vì sao vẫn phải kiểm tra mapping và Query DSL phía Elasticsearch?

**Đáp án gợi ý:**

1. Vì field được đánh giá độc lập trên parent, có thể lấy seller từ offer thứ nhất và price từ offer thứ hai.
2. Mỗi phần tử nested có Lucene document ẩn riêng và được join với parent khi query.
3. Must/filter không thay đổi ranh giới dữ liệu đã mất trong mapping object.
4. Chỉ `p02`.
5. Hai nested clauses diễn đạt hai điều kiện “tồn tại child” độc lập; phải gộp trong cùng nested query để khớp cùng child.
6. Cho biết nested child nào thực sự khớp và có thể kèm vị trí của nó trong mảng.
7. Ở cấp parent, bọc một nested query dương tìm gamma trong `bool.must_not`.
8. `none` cho lọc không cần score; `max` cho relevance dựa trên child phù hợp nhất.
9. Dùng nested sort trên `offers.price_vnd` với `path: offers` và nested filter seller alpha.
10. Nested documents = **6 offer**, document cha = **3 product**.
11. Chuyển ngữ nghĩa đếm từ offer về số product cha trong bucket.
12. Có thêm Lucene docs, việc sửa nested có thể kéo theo reindex parent và child liên quan.
13. Không; tạo index mới với mapping nested và reindex/nhập lại.
14. Không.
15. Kiểu Java không quyết định ngữ nghĩa nested trong Lucene; mapping và truy vấn phải tương ứng.

## 16. Ghi nhớ

**`object` có thể làm mất mối liên hệ giữa các field của từng phần tử mảng khi truy vấn kết hợp; `nested` giữ được mối liên hệ đó, với điều kiện các clause cần so khớp cùng phần tử nằm bên trong một `nested` query đúng `path`.**

Đường đi khi xử lý bài toán này là:

```text
Yêu cầu nghiệp vụ “cùng một phần tử”
    → Chọn mapping nested cho mảng object
    → Nạp/reindex JSON nguồn
    → Dùng nested query bao các điều kiện
    → Kiểm tra inner_hits và kết quả parent
    → Dùng nested sort/aggregation khi cần
    → Đo chi phí dữ liệu và truy vấn trên workload thực
```

Khi học tiếp **mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, tối ưu truy vấn và quản trị shard**, hãy luôn xác định **đơn vị mà một điều kiện cần khớp**: toàn bộ document cha hay một nested child cụ thể. Đây cũng là quyết định cốt lõi khi xây API Java/Spring Data Elasticsearch để tìm kiếm đúng, phân tích đúng và tránh những kết quả sai nghiệp vụ khó nhận thấy.

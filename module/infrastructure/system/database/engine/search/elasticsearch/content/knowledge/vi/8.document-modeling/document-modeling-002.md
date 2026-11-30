# Mảng giá trị và object: cách Elasticsearch biểu diễn dữ liệu

## 1. Bối cảnh và mục tiêu

Trong chương **Mô hình tài liệu** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, chúng ta tìm hiểu cách Elasticsearch biểu diễn **mảng giá trị** và **object** bên trong document JSON. Đây là kiến thức cần có khi lập chỉ mục và tìm kiếm toàn văn, thiết kế mapping và analyzer, viết Query DSL, tính relevance scoring, làm aggregation, xử lý vector search và tích hợp Java hoặc Spring Data Elasticsearch. Một mapping sai có thể cho kết quả tìm kiếm sai ngay cả khi dữ liệu gốc trong `_source` trông hoàn toàn chính xác.

Giả sử một cửa hàng lưu sản phẩm với nhiều thẻ tìm kiếm, thông số kỹ thuật và biến thể:

```json
{
  "product_id": "p001",
  "name": "Áo khoác thể thao",
  "tags": ["sport", "outdoor", "sale"],
  "specs": {
    "material": "polyester",
    "waterproof": true
  },
  "variants": [
    { "color": "red",  "size": "M", "stock": 0 },
    { "color": "blue", "size": "L", "stock": 12 }
  ]
}
```

Đọc JSON, ta thấy `tags` là mảng chuỗi; `specs` là một object; `variants` là mảng gồm hai object. Nhưng Elasticsearch không luôn giữ nguyên quan hệ giữa các trường con của từng phần tử mảng khi tạo cấu trúc tìm kiếm. **Sự khác biệt giữa JSON nguồn, mapping và dữ liệu được lập chỉ mục** là trọng tâm của bài.

Sau bài học, bạn có thể:

1. Giải thích vì sao Elasticsearch **không có kiểu mapping `array` riêng** cho các field đa giá trị thông thường.
2. Phân biệt `object`, `nested` và `flattened` theo cách chúng lập chỉ mục và truy vấn.
3. Nhận diện lỗi **cross-object match** khi truy vấn mảng object bằng mapping `object`.
4. Viết Query DSL, nested query và nested aggregation đúng với nhu cầu nghiệp vụ.
5. Xử lý `null`, mảng rỗng, kiểu giá trị và giới hạn của các cấu trúc lồng nhau.

## 2. Mảng giá trị: không có mapping type `array` thông thường

Trong Elasticsearch, một field kiểu `keyword`, `long`, `date` hoặc các kiểu hỗ trợ nhiều giá trị có thể nhận **một hoặc nhiều giá trị**. Mapping xác định kiểu **phần tử**, còn JSON khi lập chỉ mục có thể là scalar hoặc array.

Ví dụ mapping:

```http
PUT /lab-doc-model-002-values
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "tags":       { "type": "keyword" },
      "scores":     { "type": "integer" },
      "published":  { "type": "date" }
    }
  }
}
```

Mapping có `tags: keyword`, không phải `tags: array<keyword>`. Những document sau đều có thể phù hợp với field `tags` kiểu `keyword`:

```json
{ "product_id": "p001", "tags": "sale" }
```

```json
{ "product_id": "p002", "tags": ["sale", "outdoor", "sport"] }
```

Một field đa giá trị cũng có thể nhận `scores: [10, 20, 35]` khi mapping `scores` là `integer`, hay `published` chứa nhiều thời điểm khi mapping là `date`. Giá trị trong mảng cần tương thích với kiểu mapping đó; nếu bật coercion, một số chuỗi số có thể được chuyển kiểu, nhưng không nên phụ thuộc vào chuyển kiểu ngầm trong thiết kế dữ liệu.

### 2.1. Truy vấn trên mảng scalar có ý nghĩa gì?

Với `tags: ["sale", "outdoor", "sport"]`, truy vấn `term` sau có thể khớp document vì **một giá trị** bằng `outdoor`:

```http
GET /lab-doc-model-002-values/_search
{
  "query": {
    "term": {
      "tags": "outdoor"
    }
  }
}
```

Nếu cần ít nhất một tag trong danh sách cho phép, có thể dùng `terms`:

```http
GET /lab-doc-model-002-values/_search
{
  "query": {
    "terms": {
      "tags": ["outdoor", "travel"]
    }
  }
}
```

Nếu cần document chứa **đồng thời** hai tag, dùng hai điều kiện `term` trong `bool.filter`:

```http
GET /lab-doc-model-002-values/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tags": "sale" } },
        { "term": { "tags": "outdoor" } }
      ]
    }
  }
}
```

Hai giá trị này có thể nằm trong **cùng một field đa giá trị** của document. Đây là điều mong muốn đối với tag, nhưng khi chuyển sang nhiều field nằm trong **những object khác nhau**, ý nghĩa trở nên phức tạp hơn.

### 2.2. Thứ tự và cấu trúc mảng

`_source` thường giữ JSON như ứng dụng đã gửi, gồm thứ tự phần tử trong mảng. Tuy nhiên, cấu trúc lập chỉ mục và `doc_values` không được thiết kế để giữ thứ tự JSON theo một hợp đồng truy vấn chung; một số cách lưu trữ còn loại bỏ giá trị trùng hoặc sắp xếp giá trị.

Không nên dựa vào thứ tự mảng trong `_source` để suy ra thứ tự dùng cho **sort**, aggregation, scoring hay kết quả từ một script đọc `doc_values`. Với field có nhiều số, cách sort thường dùng `mode: min`, `max`, `avg`, `sum` hoặc `median` khi kiểu và API cho phép. Ví dụ sort theo giá trị `scores` nhỏ nhất:

```http
GET /lab-doc-model-002-values/_search
{
  "sort": [
    { "scores": { "order": "asc", "mode": "min", "missing": "_last" } }
  ],
  "query": { "match_all": {} }
}
```

Đây là cách Elasticsearch chọn một giá trị đại diện cho document để sort, **không phải sort lại các phần tử trong `_source`**.

## 3. Object trong JSON và kiểu `object` của Elasticsearch

Object giúp nhóm dữ liệu liên quan: `specs.material`, `specs.waterproof` hoặc `seller.address.city`. Khi dùng mapping `object` thông thường, Elasticsearch tạo các trường con theo **đường dẫn dotted field**. Cấu trúc nguồn có thể vẫn là object lồng nhau, nhưng trong chỉ mục các giá trị con được xử lý theo đường dẫn field.

Ví dụ:

```json
{
  "specs": {
    "material": "polyester",
    "waterproof": true
  }
}
```

Cách hình dung ở tầng lập chỉ mục:

```text
specs.material   -> "polyester"
specs.waterproof -> true
```

Ví dụ mapping tường minh:

```http
PUT /lab-doc-model-002-object
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "specs": {
        "type": "object",
        "properties": {
          "material": { "type": "keyword" },
          "waterproof": { "type": "boolean" }
        }
      },
      "variants": {
        "type": "object",
        "properties": {
          "color": { "type": "keyword" },
          "size":  { "type": "keyword" },
          "stock": { "type": "integer" }
        }
      }
    }
  }
}
```

Đường dẫn `variants.color` có mapping `keyword`; `variants.stock` có mapping `integer`. Không cần định nghĩa mỗi object ở một index riêng. Nếu mapping được tạo động (*dynamic mapping*), Elasticsearch có thể suy luận các trường con khi nhìn thấy dữ liệu đầu tiên, nhưng **kiểu suy luận không nhất thiết khớp kỳ vọng nghiệp vụ**.

### 3.1. Object đơn thường phù hợp khi nào?

Một object đơn, chẳng hạn `specs` chứa đúng một tập thông số cho một sản phẩm, thường dùng `object` là đủ. Có thể lọc:

```http
GET /lab-doc-model-002-object/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "specs.material": "polyester" } },
        { "term": { "specs.waterproof": true } }
      ]
    }
  }
}
```

Khi cấu trúc chỉ có một `specs` cho mỗi document, hai điều kiện cùng thuộc thông số của document đó. Vấn đề xảy ra khi **một đường dẫn object là mảng của nhiều object** và ứng dụng cần các điều kiện phải khớp **cùng một phần tử**.

## 4. Mảng object và lỗi khớp chéo trường

Hãy lập chỉ mục document sản phẩm sau vào index `lab-doc-model-002-object`:

```http
PUT /lab-doc-model-002-object/_doc/p001?refresh=wait_for
{
  "product_id": "p001",
  "specs": {
    "material": "polyester",
    "waterproof": true
  },
  "variants": [
    { "color": "red",  "size": "M", "stock": 0 },
    { "color": "blue", "size": "L", "stock": 12 }
  ]
}
```

Trong `_source`, `red` gắn với `M`, `blue` gắn với `L`. Nhưng mapping `variants` là `object` khiến các giá trị con của mảng được hình dung như:

```text
variants.color -> ["red", "blue"]
variants.size  -> ["M", "L"]
variants.stock -> [0, 12]
```

Hình dung này mô tả **mất liên kết giữa các object con ở tầng tìm kiếm**; đây không phải định dạng vật lý chính xác của segment Lucene. Các field vẫn truy vấn được, nhưng **không còn quan hệ cặp color/size/stock của từng object gốc**.

Xét truy vấn:

```http
GET /lab-doc-model-002-object/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "variants.color": "red" } },
        { "term": { "variants.size": "L" } }
      ]
    }
  }
}
```

Elasticsearch **có thể trả về p001**. Vì sao? Nó nhìn thấy `red` trong các giá trị `variants.color` và `L` trong `variants.size`, dù **không có biến thể nào đồng thời màu đỏ và cỡ L**.

Đây là lỗi *cross-object match* nếu yêu cầu nghiệp vụ là “cần một biến thể thực tế có màu đỏ và cỡ L”. Nó cũng có thể xuất hiện với các cặp `sellerId + price`, `studentId + score`, `from + to`, `language + translation` hoặc `warehouseId + quantity`.

| Yêu cầu nghiệp vụ | `object` thường có đáp ứng không? |
|---|---|
| Sản phẩm có ít nhất một biến thể màu đỏ, bất kể cỡ | Có thể dùng `term` trên `variants.color`. |
| Sản phẩm có ít nhất một biến thể cỡ L, bất kể màu | Có thể dùng `term` trên `variants.size`. |
| Sản phẩm có **cùng một biến thể** vừa màu đỏ vừa cỡ L | **Không bảo đảm** với mảng `object` thông thường. |
| Sản phẩm có **cùng một biến thể** màu xanh, cỡ L và còn hàng | Cần kiểu `nested` hoặc thiết kế dữ liệu khác để giữ ranh giới phần tử. |

Đừng cố giải quyết lỗi này bằng cách chỉ thêm một `bool.must` ở truy vấn root: `must` không thể tái tạo ranh giới object đã mất trong cấu trúc lập chỉ mục.

## 5. `nested`: giữ ranh giới của từng phần tử object

Mapping `nested` là một biến thể của `object` để xử lý **mảng object cần truy vấn theo cùng một phần tử**. Elasticsearch lưu mỗi phần tử nested dưới dạng **document Lucene riêng ẩn**, liên kết với document cha. Một `nested` query kiểm tra điều kiện **bên trong một nested document** rồi trả về document cha phù hợp.

```mermaid
flowchart TD
    subgraph S["Sản phẩm p001 (root document)"]
        R["product_id = p001"]
        N1["nested #1: color=red, size=M, stock=0"]
        N2["nested #2: color=blue, size=L, stock=12"]
    end
    Q["Nested query: color=blue AND size=L AND stock>0"] --> N2
    N2 --> R
```

Đây là sơ đồ logic. Nested documents không lộ ra như các document độc lập trong kết quả search thông thường. `_count` ở mức index thường đếm root document, còn một số thống kê Lucene ở tầng segment có thể bao gồm các nested document nội bộ.

### 5.1. Tạo index với mapping nested

```http
PUT /lab-doc-model-002-nested
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "variants": {
        "type": "nested",
        "properties": {
          "color": { "type": "keyword" },
          "size": { "type": "keyword" },
          "stock": { "type": "integer" },
          "price_vnd": { "type": "long" }
        }
      }
    }
  }
}
```

Ghi document mẫu:

```http
PUT /lab-doc-model-002-nested/_doc/p001?refresh=wait_for
{
  "product_id": "p001",
  "name": "Áo khoác thể thao",
  "variants": [
    {
      "color": "red",
      "size": "M",
      "stock": 0,
      "price_vnd": 599000
    },
    {
      "color": "blue",
      "size": "L",
      "stock": 12,
      "price_vnd": 649000
    }
  ]
}
```

### 5.2. Nested query: đúng một biến thể phải thỏa mọi điều kiện

Tìm sản phẩm có biến thể **đỏ, cỡ L**:

```http
GET /lab-doc-model-002-nested/_search
{
  "query": {
    "nested": {
      "path": "variants",
      "query": {
        "bool": {
          "filter": [
            { "term": { "variants.color": "red" } },
            { "term": { "variants.size": "L" } }
          ]
        }
      }
    }
  }
}
```

Với dữ liệu mẫu, truy vấn này cho **0 hit**: không có biến thể nào cùng màu đỏ và cỡ L.

Tìm sản phẩm có biến thể **xanh, cỡ L, stock > 0**:

```http
GET /lab-doc-model-002-nested/_search
{
  "query": {
    "nested": {
      "path": "variants",
      "score_mode": "none",
      "query": {
        "bool": {
          "filter": [
            { "term": { "variants.color": "blue" } },
            { "term": { "variants.size": "L" } },
            { "range": { "variants.stock": { "gt": 0 } } }
          ]
        }
      },
      "inner_hits": {
        "size": 5
      }
    }
  }
}
```

Kết quả có thể có **một root hit p001**; phần `inner_hits` liệt kê nested object đã khớp, ở đây là biến thể `blue/L/12`. `score_mode: none` phù hợp khi chỉ dùng filter và không cần điểm số từ nested children. Khi tìm kiếm full-text trên nested field, lựa chọn `score_mode` có thể ảnh hưởng cách tính điểm tổng hợp từ những nested document phù hợp.

**Điểm quan trọng:** hai `nested` query riêng biệt trên cùng path trong `bool.must` của root **vẫn có thể được thỏa bởi hai nested object khác nhau**. Muốn các điều kiện cùng nằm trên **một biến thể**, đặt chúng trong **cùng một `nested.query.bool`** như ví dụ trên.

### 5.3. Aggregation và sort trên nested fields

Để nhóm theo màu của các biến thể có stock lớn hơn 0, cần đi vào nested context rồi lọc:

```http
GET /lab-doc-model-002-nested/_search
{
  "size": 0,
  "aggs": {
    "variants_scope": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "in_stock": {
          "filter": {
            "range": {
              "variants.stock": { "gt": 0 }
            }
          },
          "aggs": {
            "colors": {
              "terms": {
                "field": "variants.color"
              }
            }
          }
        }
      }
    }
  }
}
```

Với dữ liệu mẫu, `variants_scope.doc_count` là **2 nested variants**; `in_stock.doc_count` là **1** và bucket màu `blue` có `doc_count: 1`. Các `doc_count` trong nested aggregation đếm **nested object**, không phải số root product duy nhất. Nếu cần quay về tập root documents, có thể dùng `reverse_nested` aggregation.

Sorting dựa trên nested field cũng cần truyền `nested.path` và, nếu cần, `nested.filter` để chỉ so sánh những biến thể phù hợp:

```http
GET /lab-doc-model-002-nested/_search
{
  "query": { "match_all": {} },
  "sort": [
    {
      "variants.price_vnd": {
        "order": "asc",
        "mode": "min",
        "nested": {
          "path": "variants",
          "filter": {
            "range": {
              "variants.stock": { "gt": 0 }
            }
          }
        }
      }
    }
  ]
}
```

Trong ví dụ này, việc sort xem xét giá của các biến thể còn hàng, không nhất thiết là giá thấp nhất của mọi biến thể. Mô hình nested phù hợp khi **tính đúng quan hệ phần tử** quan trọng hơn chi phí lập chỉ mục và truy vấn.

## 6. `flattened`: khi object có số lượng khóa động lớn

Không phải mọi object đều nên là `nested`. Giả sử hệ thống lưu thuộc tính kỹ thuật do hàng nghìn nhà cung cấp đặt tên:

```json
{
  "attributes": {
    "color": "blue",
    "manufacturerCode": "A-712",
    "batteryType": "Li-ion",
    "connector": "USB-C"
  }
}
```

Nếu mỗi khóa động được mapping thành một field mới qua `object` và dynamic mapping, số lượng field có thể tăng mạnh (*mapping explosion*), ảnh hưởng cluster state và tài nguyên. Kiểu `flattened` lập chỉ mục toàn bộ object theo một mapping field, thích hợp cho **key-value có cấu trúc không ổn định**, chủ yếu cần tra cứu chính xác.

```http
PUT /lab-doc-model-002-flattened
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "attributes": { "type": "flattened" }
    }
  }
}

PUT /lab-doc-model-002-flattened/_doc/p001?refresh=wait_for
{
  "product_id": "p001",
  "attributes": {
    "color": "blue",
    "connector": "USB-C",
    "batteryType": "Li-ion"
  }
}
```

Tra cứu theo một khóa:

```http
GET /lab-doc-model-002-flattened/_search
{
  "query": {
    "term": {
      "attributes.color": "blue"
    }
  }
}
```

Khác với `object` có field con kiểu riêng, các giá trị trong `flattened` về cơ bản được lập chỉ mục như **keyword**. Vì vậy, không nên dùng `flattened` làm nguồn chính cho phép so sánh số có kiểu, truy vấn ngày, full-text analysis hoặc các aggregation cần ngữ nghĩa số. Chẳng hạn chuỗi `"100"` và `"20"` không tự có thứ tự số học như field `integer`.

**`flattened` cũng không tự bảo tồn quan hệ giữa các object trong một mảng** theo kiểu `nested`. Nếu nghiệp vụ cần tìm đúng một biến thể cụ thể, dùng `nested`; nếu cần hàng nghìn key thuộc tính linh hoạt nhưng chủ yếu lọc chính xác, cân nhắc `flattened`.

## 7. So sánh `object`, `nested` và `flattened`

| Tiêu chí | `object` | `nested` | `flattened` |
|---|---|---|---|
| Dữ liệu phù hợp | Một object đơn hoặc nhóm field không cần giữ tương quan giữa phần tử mảng. | Mảng object cần mọi điều kiện khớp cùng phần tử. | Object chứa nhiều key không cố định, chủ yếu tra cứu kiểu key-value. |
| Mapping field con | Mỗi field con được mapping riêng. | Mỗi field con được mapping riêng trong nested path. | Toàn bộ object được mapping như một field. |
| Cách index hóa | Các field con được flatten theo đường dẫn. | Mỗi phần tử nested thành Lucene document ẩn liên kết root. | Các key-value được index trong một field đặc biệt, cơ bản theo kiểu keyword. |
| Giữ quan hệ giữa các object trong mảng | **Không** trong truy vấn field con thông thường. | **Có** khi dùng `nested` query đúng cách. | **Không** bảo đảm như nested. |
| Query DSL | `term`, `range`, `bool` trên dotted fields. | `nested` query; hỗ trợ `inner_hits`. | `term`, `terms`, `exists` và một số keyword-style queries. |
| Aggregation | Trên field con theo kiểu mapping. | `nested` aggregation, khi cần có `reverse_nested`. | Các thao tác theo giá trị kiểu keyword với giới hạn của `flattened`. |
| Chi phí và giới hạn | Có nguy cơ nhiều field khi key động phát triển. | Tốn thêm Lucene documents, truy vấn và aggregation phức tạp hơn; có giới hạn nested. | Giảm áp lực field mapping, đổi lại hạn chế về kiểu giá trị và truy vấn. |

**Quy tắc chọn nhanh:**

- Chỉ có một địa chỉ giao hàng trên mỗi đơn và cần tìm theo `address.city`: `object` thường là đủ.
- Một đơn có nhiều dòng hàng, cần tìm dòng hàng mà **cùng một SKU** có **quantity >= 5**: cân nhắc `nested`.
- Một sự kiện có bộ nhãn tùy biến với hàng nghìn loại khóa và chỉ cần lọc `labels.team = search`: cân nhắc `flattened`.
- Nếu phải nối dữ liệu quy mô lớn hoặc cập nhật từng phần tử độc lập thường xuyên, cân nhắc **tách thành nhiều document/index**, vì `nested` không phải hệ thống bảng quan hệ.

## 8. `null`, mảng rỗng và field không tồn tại

Elasticsearch phân biệt JSON đầu vào với giá trị thực sự có thể lập chỉ mục. Với field thông thường, các trường hợp sau thường **không tạo giá trị được index** cho field:

```json
{ "tags": null }
```

```json
{ "tags": [] }
```

```json
{ "tags": [null] }
```

```json
{ "product_id": "p009" }
```

Ngược lại, `tags: ["sale", null]` vẫn có giá trị `sale` được index. Với `keyword`, chuỗi rỗng `""` là một giá trị có thể được index và có thể được tính là tồn tại; đây là khác biệt với `null`.

Để kiểm tra document có giá trị được lập chỉ mục cho `tags`, có thể dùng:

```http
GET /lab-doc-model-002-values/_search
{
  "query": {
    "exists": {
      "field": "tags"
    }
  }
}
```

**`exists` không tương đương kiểm tra xem khóa có xuất hiện trong `_source` hay không.** Nó phụ thuộc vào giá trị đã được index và cả mapping/settings; ví dụ một giá trị có thể không được index nếu vượt `ignore_above`, hoặc bị bỏ qua vì `ignore_malformed`.

Mapping có thể khai báo `null_value` cho một số kiểu field để thay `null` **tường minh** thành một giá trị đặc biệt trong chỉ mục. Chẳng hạn:

```http
PUT /lab-doc-model-002-null
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "status": {
        "type": "keyword",
        "null_value": "UNKNOWN"
      }
    }
  }
}
```

Nếu gửi `{"status": null}`, field có thể truy vấn bằng `term: {"status": "UNKNOWN"}`; nhưng `_source` vẫn giữ `null` gốc. `null_value` **không áp dụng cho mảng rỗng** `[]`, vì mảng đó không chứa giá trị `null` tường minh. Cần định nghĩa rõ ngữ nghĩa “không biết”, “không có” và “chưa nhập” trong hợp đồng dữ liệu của ứng dụng.

## 9. Độ sâu object, cấu trúc động và chất lượng mapping

JSON có thể lồng nhiều cấp:

```json
{
  "seller": {
    "profile": {
      "address": {
        "city": "Hanoi",
        "country": "VN"
      }
    }
  }
}
```

Với `object`, đường dẫn tìm kiếm như `seller.profile.address.city` được tạo từ mapping. Lồng cấp quá sâu hoặc sinh quá nhiều field từ JSON động có thể gây phức tạp truy vấn, mapping lớn và tiêu tốn tài nguyên cluster.

Một số chiến lược:

1. **Khai báo mapping tường minh** cho các field quan trọng; đặt đúng `text`, `keyword`, `integer`, `date`, `boolean`, `nested`.
2. **Hạn chế dynamic mapping** ở nơi input không đáng tin hoặc có vô số key; có thể dùng `dynamic: strict` để từ chối field mới, hoặc cấu hình cách bỏ qua/tạo field theo nhu cầu.
3. **Dùng `flattened`** cho một tập thuộc tính động phù hợp kiểu keyword-like.
4. **Giới hạn mức lồng** và số phần tử nested dựa trên kích thước document/tải thật; Elasticsearch có những giới hạn mapping nhằm tránh dùng quá nhiều tài nguyên.
5. **Giữ tên field nhất quán**: `product_id` luôn là `keyword`, không để document này gửi object và document khác gửi chuỗi ở cùng đường dẫn.

Một field đã được mapping kiểu `object` thông thường **không thể đổi trực tiếp thành `nested` trên index đang có**. Nếu lỡ chọn sai kiểu và cần giữ quan hệ phần tử, phương án thường dùng là tạo index mới với mapping `nested`, dùng Reindex API di chuyển document và đổi alias sau khi kiểm tra. Reindex **không tự sao chép mapping** sang index đích.

### 9.1. Mảng của mảng và các kiểu dữ liệu đặc biệt

Đối với những field đa giá trị thông thường, Elasticsearch xử lý mảng lồng nhau theo hướng **làm phẳng các giá trị** khi lập chỉ mục; không nên giả định ranh giới `[[1,2],[3,4]]` còn dùng được để truy vấn như ma trận hai chiều.

Ngoài ra, **không phải mọi JSON array đều là mảng các giá trị độc lập**. Ví dụ `dense_vector` sử dụng một mảng số để biểu diễn **một vector**, còn `geo_point` có thể chấp nhận một cặp tọa độ dưới dạng mảng với quy ước riêng. Những kiểu này phải được hiểu theo mapping chuyên biệt, không áp dụng máy móc quy tắc `keyword[]` hay `integer[]` cho mọi array.

Nếu cần giữ thứ tự và vị trí phần tử như một cấu trúc nghiệp vụ, hãy thiết kế trường `position` tường minh hoặc mô hình nested/document riêng; không cố dùng thứ tự mảng mà inverted index không cam kết duy trì.

## 10. Chi phí vận hành của nested và những giới hạn cần đánh giá

`nested` giải quyết đúng bài toán khớp theo cùng phần tử, nhưng phải trả chi phí:

- **Số Lucene document tăng**: một root document với 100 nested elements có thể được biểu diễn bằng 101 Lucene documents nội bộ (root + nested), tùy cấu trúc và mapping.
- **Index/update nặng hơn**: cập nhật một phần trong mảng nested thường dẫn đến việc ghi lại document gốc cùng tập nested tương ứng ở tầng Lucene, không đơn giản như cập nhật một hàng riêng trong SQL.
- **Query và aggregation phức tạp hơn**: phải dùng `nested`, `reverse_nested`, nested sorting và đôi khi `inner_hits`, có chi phí CPU/bộ nhớ.
- **Có giới hạn về nested fields/objects** nhằm ngăn document có cấu trúc quá lớn; giới hạn và settings có thể khác theo phiên bản.
- **Nguồn dữ liệu lớn**: rất nhiều phần tử nested trong một document có thể làm shard, refresh, merge và truy vấn tốn tài nguyên.

Nested hợp lý khi số phần tử trên mỗi root có thể kiểm soát và **cần trả kết quả theo root document**. Nếu mỗi phần tử cần vòng đời riêng, update liên tục, bảo mật riêng, phân trang riêng hoặc hàng trăm nghìn phần tử, mô hình nhiều document với ID liên kết ở tầng ứng dụng có thể phù hợp hơn. Elasticsearch không tự cung cấp join quan hệ đầy đủ giữa các index như một cơ sở dữ liệu SQL.

## 11. Liên hệ Java và Spring Data Elasticsearch

Trong Java, một sản phẩm thường có `List<String> tags`, `Specs specs`, `List<Variant> variants`. Chỉ việc khai báo `List<Variant>` trong Java **không tự bảo đảm** Elasticsearch mapping `variants` là `nested`: cần kiểm tra mapping thật của index.

Với Spring Data Elasticsearch, có thể khai báo rõ kiểu field thông qua annotation, ví dụ:

```java
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "catalog-products-dev")
public class ProductDocument {
    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private List<String> tags;

    @Field(type = FieldType.Nested)
    private List<Variant> variants;

    // Constructors/getters/setters omitted.
}

class Variant {
    @Field(type = FieldType.Keyword)
    private String color;

    @Field(type = FieldType.Keyword)
    private String size;

    @Field(type = FieldType.Integer)
    private Integer stock;
}
```

Đoạn code minh họa ý định mapping, chưa phải project Java chạy độc lập. Annotation và cơ chế tạo mapping phụ thuộc phiên bản Spring Data Elasticsearch và cách khởi tạo index của ứng dụng; nếu index đã tồn tại với `variants: object`, sửa annotation trong code **không tự đổi mapping đang tồn tại**. Nên kiểm tra:

```http
GET /catalog-products-dev/_mapping
```

Ở tầng repository, query nào yêu cầu “cùng một variant đáp ứng mọi điều kiện” phải được xây bằng **nested query**, dù cách viết qua Java client hay Spring Data Elasticsearch có khác với JSON Query DSL.

## 12. Quy trình thực hành kiểm chứng object và nested

Thực hiện theo thứ tự trong Kibana Dev Tools Console. Cần cluster có quyền tạo index và ghi document; tên index có tiền tố `lab-doc-model-002-` chỉ dành cho môi trường thực hành. Cấu hình một primary và không replica là để đơn giản hóa lab một data node, **không phải thiết kế production**.

| Bước | Thao tác | Điều cần quan sát |
|---|---|---|
| 1 | Tạo `lab-doc-model-002-object` và ghi `p001` theo mục 3–4. | Mapping `variants` là `object`. |
| 2 | Query `variants.color=red` và `variants.size=L` bằng `bool.filter`. | **Có thể trả p001** dù không có biến thể đỏ/L. |
| 3 | Tạo `lab-doc-model-002-nested` và ghi cùng một sản phẩm theo mục 5. | Mapping `variants` là `nested`. |
| 4 | Chạy một `nested` query chứa cả `red` và `L`. | **0 hit** theo dữ liệu mẫu. |
| 5 | Chạy `nested` query cho `blue`, `L`, `stock > 0` với `inner_hits`. | Root hit `p001`, nested hit là biến thể xanh/L. |
| 6 | Chạy nested aggregation ở mục 5.3. | Hai nested variants, chỉ một biến thể còn hàng. |
| 7 | Tạo index `flattened` ở mục 6 và lọc `attributes.color`. | Truy vấn chính xác key-value với một mapping field. |

Các lệnh kiểm tra mapping và số root document:

```http
GET /lab-doc-model-002-object/_mapping
GET /lab-doc-model-002-nested/_mapping
GET /lab-doc-model-002-flattened/_mapping

GET /lab-doc-model-002-object/_count
GET /lab-doc-model-002-nested/_count
```

Với dữ liệu mẫu mỗi index chỉ có `p001`, cả hai lệnh `_count` trả **1 root document**. Số document Lucene nội bộ có thể lớn hơn đối với index nested; đừng so trực tiếp `_count` với số document ở mọi thống kê segment.

Chỉ dọn các index lab khi đã xác nhận chúng đúng là dữ liệu thực hành của mình. Không sử dụng tên index sản xuất hoặc wildcard rộng trong các request xóa.

## 13. Các lỗi mô hình hóa thường gặp

| Nhận định hoặc thiết kế sai | Hậu quả | Cách xử lý |
|---|---|---|
| “Elasticsearch có type `array` riêng, nên field `tags` phải khai báo là array.” | Mapping sai hoặc không hợp lệ. | Khai báo kiểu phần tử `keyword`, `integer`, v.v.; gửi mảng JSON khi cần. |
| Dùng `object` cho biến thể rồi query nhiều field như một hàng. | **Cross-object match**. | Dùng `nested` và đặt điều kiện trong cùng một nested query. |
| Dùng hai nested query độc lập để ép hai điều kiện khớp cùng phần tử. | Hai nested object khác nhau vẫn có thể làm root khớp. | Gom điều kiện vào một `nested.query.bool`. |
| Dùng `terms` aggregation trực tiếp trên nested field ở root context. | Kết quả không đúng/ngữ cảnh field không được truy vấn như mong đợi. | Đi vào nested aggregation trước, dùng `reverse_nested` khi cần root counts. |
| Xem `[]`, `null`, missing và `""` là giống nhau. | Sai logic `exists` và lọc dữ liệu thiếu. | Xác định hợp đồng field và kiểm tra giá trị đã index. |
| Dùng `flattened` để lọc khoảng số theo ngữ nghĩa numeric. | Giá trị được hiểu theo kiểu keyword-like. | Dùng field số tường minh cho phép so sánh/range. |
| Cho dynamic mapping tạo hàng chục nghìn field tùy ý. | Mapping explosion, tốn cluster state. | Cố định mapping cho trường quan trọng, cân nhắc `flattened` cho key động. |
| Mặc định `List<Variant>` trong Java tương đương nested mapping. | Query có thể ghép chéo object. | Kiểm tra `_mapping` và cấu hình `FieldType.Nested` phù hợp. |
| Cố đổi `object` thành `nested` trên index đã hoạt động. | Xung đột mapping. | Tạo index đích, reindex và chuyển alias có kiểm chứng. |

## 14. Câu hỏi tự kiểm tra

**1. Field `tags` được mapping `keyword`. Gửi `["a", "b"]` có cần đổi mapping sang `array` không?**

Không. Elasticsearch cho phép nhiều giá trị trên cùng field của kiểu phù hợp và không có kiểu `array` chung cho trường hợp này.

**2. Với hai biến thể `red/M` và `blue/L`, vì sao `object` có thể trả về kết quả cho `red/L`?**

Vì các trường con `variants.color` và `variants.size` được lập chỉ mục thành các giá trị đa trị theo đường dẫn, nên bool query ở root không còn giữ ranh giới từng biến thể.

**3. Khi nào dùng `nested`?**

Khi một document có nhiều object con và các điều kiện phải khớp **trên cùng object con**, như màu/cỡ/tồn kho của một biến thể.

**4. Vì sao không dùng `nested` cho mọi object?**

Vì nested tạo thêm Lucene documents, tăng công ghi, chi phí query/aggregation và chịu giới hạn tài nguyên; object đơn hoặc field key-value động có thể có thiết kế phù hợp hơn.

**5. `_count` của index có một root document với 100 variants nested có nhất thiết trả 101 không?**

Không. `_count` ở cấp search/index trả số **root documents** phù hợp; các nested Lucene documents được quản lý nội bộ.

**6. Field `tags` có giá trị `[]` thì `exists` có coi là đang có giá trị không?**

Thông thường không: mảng rỗng không tạo giá trị được index. Điều này khác với `tags: ["x"]` hoặc chuỗi rỗng đã được index.

**7. Với thuộc tính có số lượng key không đoán trước và chỉ cần tìm chính xác, kiểu nào đáng cân nhắc?**

`flattened`. Nếu cần full-text hoặc range theo kiểu số/ngày thực sự, nên tạo các field có mapping tường minh cho yêu cầu đó.

**8. Đổi mapping từ `object` sang `nested` bằng `PUT _mapping` trên field đang tồn tại có được không?**

Thông thường không. Phải tạo index mới có mapping đúng, di chuyển dữ liệu và điều chỉnh tên truy cập thông qua alias hoặc cơ chế triển khai tương đương.

## 15. Tài liệu tham khảo

- [Elastic — Arrays](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/array): giá trị đa trị, object arrays và nested.
- [Elastic — Object field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/object): object và cách flatten field con.
- [Elastic — Nested field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested): nested documents, giới hạn và khác biệt với object.
- [Elastic — Flattened field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/flattened): key-value động và giới hạn keyword-style indexing.
- [Elastic — Nested query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-nested-query): query theo cùng nested object và `inner_hits`.
- [Elastic — Nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-nested-aggregation): aggregation trong nested context.
- [Elastic — Exists query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-exists-query): giá trị có thể index và các trường hợp không tồn tại.
- [Elastic — Null value parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-null-value): thay `null` tường minh khi lập chỉ mục.

**Ghi nhớ:** JSON nguồn có thể biểu diễn một mảng object rất rõ ràng, nhưng mapping `object` mặc định không bảo toàn quan hệ giữa các phần tử khi truy vấn. Hãy chọn `object` cho nhóm field thông thường, `nested` khi cần truy vấn cùng một phần tử, và `flattened` khi cần xử lý số lượng lớn khóa động kiểu key-value. Xác định đúng ngữ nghĩa truy vấn **trước khi tạo index** là cách tránh reindex tốn kém về sau.

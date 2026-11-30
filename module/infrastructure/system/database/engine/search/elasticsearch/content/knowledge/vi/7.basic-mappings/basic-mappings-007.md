# Multi-fields và quan hệ giữa trường chính với trường phụ

## 1. Bài toán: cùng một giá trị, nhiều cách tìm kiếm

Giả sử hệ thống thương mại điện tử dùng Elasticsearch để tìm sản phẩm. Người dùng muốn tìm theo cụm **“bàn phím”**, lọc chính xác tên **“Bàn phím cơ không dây”**, sắp xếp sản phẩm theo tên và thống kê số sản phẩm theo từng tên.

Các thao tác này có yêu cầu khác nhau:

- **Tìm kiếm toàn văn:** phân tích chuỗi thành token, tính mức độ liên quan và hỗ trợ từ/cụm từ xuất hiện trong tên.
- **Khớp chính xác:** coi toàn bộ tên là một giá trị; truy vấn đúng cụm tên thay vì từng token.
- **Sắp xếp và aggregation:** cần biểu diễn phù hợp để so sánh hoặc gom nhóm các giá trị nguyên vẹn.
- **Tìm kiếm linh hoạt:** có thể bổ sung một cách phân tích văn bản khác để xử lý chữ hoa/thường hoặc dấu tiếng Việt.

Nếu chỉ khai báo `name` là `text`, full-text search thường hoạt động tốt, nhưng sử dụng trực tiếp `name` cho `terms` aggregation hay sort có thể không phù hợp. Nếu chỉ khai báo `name` là `keyword`, exact match và sorting thuận lợi nhưng `match` trên một vài từ không còn hành vi full-text mong muốn.

**Multi-fields** giải quyết tình huống này: **một giá trị field trong document nguồn có thể được lập chỉ mục thành nhiều biểu diễn**, mỗi biểu diễn dùng field type hoặc analyzer riêng.

```text
_source.name = "Bàn phím cơ không dây"
             |
             | Elasticsearch lập chỉ mục cùng một giá trị
             |
             +--> name          (text, analyzer standard)
             |         token: bàn, phím, cơ, không, dây
             |
             +--> name.raw      (keyword)
             |         một giá trị: "Bàn phím cơ không dây"
             |
             +--> name.folded   (text, analyzer bỏ dấu)
                       token ví dụ: ban, phim, co, khong, day
```

Sơ đồ trên minh họa sự khác nhau về cấu trúc tìm kiếm. Token thực tế phụ thuộc analyzer và cấu hình; ví dụ không đại diện cho thuật toán tách từ tiếng Việt chuyên sâu.

Bài thuộc chương **Mapping cơ bản** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, nơi mục tiêu là sử dụng Elasticsearch cho lập chỉ mục document, Query DSL, relevance scoring, aggregation và sau đó mở rộng sang vector search hoặc ứng dụng Java/Spring Data Elasticsearch. Multi-fields là một quyết định mapping rất quan trọng vì nó tác động cả hành vi tìm kiếm, kích thước index, hiệu năng và quy trình thay đổi schema.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích multi-fields và quan hệ giữa field chính (`main field`) với các field phụ (`subfields`).
2. Thiết kế `text` cùng `keyword` subfield cho full-text search, exact match, sort và aggregation.
3. Hiểu vai trò của `fields` trong mapping và phân biệt nó với `fields` dùng để lấy dữ liệu trong Search API.
4. Sử dụng analyzer/normalizer khác nhau trên các biểu diễn của cùng một dữ liệu.
5. Đọc kết quả `_source`, phân tích các truy vấn Query DSL và xử lý lỗi thường gặp.
6. Bổ sung subfield vào index hiện có và quyết định khi nào cần `_update_by_query` hoặc reindex.

## 2. Cấu trúc cơ bản của multi-fields

Multi-fields được khai báo dưới tham số **`fields` của một field mapping**:

```json
{
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      }
    }
  }
}
```

Trong schema này:

| Tên | Kiểu | Công dụng |
|---|---|---|
| `name` | `text` | Phân tích thành token để tìm kiếm toàn văn, tính điểm `_score`. |
| `name.raw` | `keyword` | Giữ toàn bộ chuỗi để exact filter, sort hoặc `terms` aggregation. |

Đường dẫn `name.raw` là **tên truy vấn của subfield**, với dấu chấm ghép tên field chính và tên subfield. Trong JSON đầu vào, ứng dụng vẫn chỉ cần gửi `"name": "Bàn phím cơ không dây"`.

```http
PUT /products-mf-example/_doc/p-1001
{
  "name": "Bàn phím cơ không dây"
}
```

Elasticsearch sẽ dùng mapping để index giá trị cho cả `name` và `name.raw`. Đoạn trên là ví dụ về cách gửi document, **giả định index `products-mf-example` đã được tạo với mapping tương ứng**.

### Field chính và field phụ có cùng dữ liệu nguồn

Một số điểm dễ hiểu nhầm:

- **Không phải quan hệ cha–con giữa hai document.** Subfield chỉ là một biểu diễn lập chỉ mục khác của **cùng một giá trị field**.
- **Không phải object JSON được lồng bên trong `name`.** Giá trị `name` vẫn là string, không phải `{"name": {"raw": "..."}}`.
- **Không phải copy độc lập để sửa riêng.** Ghi lại `name` sẽ cập nhật các biểu diễn tương ứng theo mapping; ứng dụng không gửi riêng `name.raw`.
- **Không phải field mới tự có trong `_source`.** `_source` thường lưu document JSON gốc, còn dữ liệu index ở subfield phục vụ truy vấn.
- **Không phải index alias.** `name.raw` là subfield trong mapping; alias index là tên logic trỏ đến một hoặc nhiều index, không có quan hệ với `fields` của mapping.

Multi-fields là tính năng của **mapping field**, không được tạo bằng cách thêm thuộc tính con vào object nghiệp vụ.

## 3. Mối quan hệ giữa `_source`, inverted index và doc values

Hãy nhìn dữ liệu ở ba tầng:

1. **`_source`:** JSON nguồn để lấy lại nội dung document; ví dụ `"name": "Bàn phím cơ không dây"`.
2. **Inverted index:** các biểu diễn dùng để xác định document nào chứa term phù hợp; field `text` thường có nhiều token, field `keyword` thường có giá trị nguyên vẹn đã được chuẩn hóa theo mapping.
3. **Doc values:** cấu trúc dữ liệu hướng theo cột, thường được bật mặc định cho `keyword` và nhiều kiểu field khác, dùng hiệu quả cho sort, aggregation và một số tác vụ lấy field.

```text
                      DOCUMENT
          {"name":"Bàn phím cơ không dây"}
                           |
                   Mapping: fields
                   /                \
                  v                  v
          name: text           name.raw: keyword
          tokens/search        exact term/search
                               doc values/sort/agg
                  \                  /
                   \                /
                    cùng một _id
                           |
       GET /_doc/id -> _source.name vẫn là string gốc
```

Một document có một `_id` trong index; multi-fields không nhân số document trong `hits.total`. Tuy nhiên, **nhiều biểu diễn lập chỉ mục có chi phí lưu trữ và xử lý**; không nên thêm vô số subfield nếu ứng dụng không sử dụng.

Ví dụ:

```http
GET /products-mf-example/_doc/p-1001
```

Phần `_source` sẽ giống:

```json
{
  "name": "Bàn phím cơ không dây"
}
```

Nó không tự xuất hiện `"name.raw"` hoặc `"raw"`. Nếu cần lấy giá trị một subfield qua search, có thể dùng tham số trả về trường như `fields` hoặc `docvalue_fields` khi kiểu field hỗ trợ; đó là một **yêu cầu đọc**, không thay đổi cấu trúc `_source`.

### Cùng tên `fields` nhưng hai ngữ cảnh khác nhau

| Ngữ cảnh | Vị trí | Nghĩa |
|---|---|---|
| Multi-fields trong mapping | `mappings.properties.name.fields` | Khai báo **các subfield và cách index** giá trị nguồn. |
| Trả field trong Search API | `_search` body có `"fields": [...]` | Yêu cầu Elasticsearch **trả về** những field nhất định trong kết quả. |
| `docvalue_fields` trong Search API | `_search` body | Lấy giá trị từ doc values của các field hỗ trợ, thường dùng với date/keyword/numeric. |
| `_source` filtering | `_search` body có `"_source": [...]` | Chọn trường gốc sẽ trả từ `_source`; không tạo field mới. |

Không nên nhầm `"fields": ["name.raw"]` trong Search API là một chỉ thị tạo mapping.

## 4. Chọn field type cho main field và subfield

Trường hợp phổ biến nhất là **`text` chính + `keyword` phụ**:

```json
{
  "name": {
    "type": "text",
    "fields": {
      "raw": {
        "type": "keyword",
        "ignore_above": 256
      }
    }
  }
}
```

Từng biểu diễn có cách dùng tương ứng:

| Mục tiêu | Field | Query hoặc API thường dùng |
|---|---|---|
| Tìm “bàn phím” trong tên | `name` | `match`, `multi_match` |
| Tìm đúng nguyên tên | `name.raw` | `term`, `terms` |
| Lọc một tập tên chính xác | `name.raw` | `bool.filter` + `terms` |
| Sắp xếp theo tên nguyên chuỗi | `name.raw` | `sort` |
| Thống kê số sản phẩm theo từng tên | `name.raw` | `terms` aggregation |
| Highlight kết quả full-text | `name` | `highlight` |

### Vì sao không sort trực tiếp trên `text`?

Một field `text` được token hóa. Mặc định cách lưu của nó không nhằm để Elasticsearch sắp xếp và aggregation theo cả chuỗi nguồn. Dùng `name.raw` giúp sort/aggregate dựa trên một giá trị `keyword` có doc values.

Có thể bật `fielddata` trên field text trong một số trường hợp đặc biệt, nhưng điều đó khiến thao tác sử dụng token của văn bản và có thể tốn nhiều heap. Nó **không tương đương** với sắp xếp nguyên tên sản phẩm. Với nhu cầu sort/aggregation toàn chuỗi, nên thiết kế `keyword` subfield.

### `ignore_above` có tác dụng gì?

Trong ví dụ `name.raw`, `ignore_above: 256` nghĩa là các giá trị string quá dài so với ngưỡng cấu hình sẽ không được index cho **subfield keyword ấy**. Document vẫn có thể được index vào `name` và `_source.name` vẫn chứa giá trị gốc.

Hệ quả: nếu tên sản phẩm rất dài và vượt ngưỡng, truy vấn `match` trên `name` có thể tìm thấy document, nhưng `term` trên `name.raw`, sort hoặc aggregation theo `name.raw` có thể **không có giá trị** cho document đó. Cần chọn ngưỡng theo dữ liệu thực, chứ không coi `ignore_above` là validation độ dài ở tầng ứng dụng.

## 5. Thực hành đầy đủ: tạo index với ba biểu diễn của `name`

Ví dụ sau dùng Kibana Dev Tools hoặc REST client trên cluster học tập. Tạo index mới `products-multifields-lab` để không ảnh hưởng dữ liệu đang có.

### Bước 1 — Khai báo analyzer và multi-fields

```http
PUT /products-multifields-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "name_folded_analyzer": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          },
          "folded": {
            "type": "text",
            "analyzer": "name_folded_analyzer"
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "price_vnd": {
        "type": "long"
      }
    }
  }
}
```

Giải thích lựa chọn:

- `name` là `text` với analyzer `standard`, phục vụ full-text search.
- `name.raw` là `keyword` giữ nguyên giá trị để so khớp tên đầy đủ, sort hoặc aggregation.
- `name.folded` là `text` dùng analyzer tùy chỉnh để chuyển về chữ thường và chuyển nhiều ký tự có dấu sang dạng ASCII, phục vụ truy vấn gõ không dấu.
- `sku` và `category` dùng `keyword` vì mã và danh mục thường cần exact match.
- `price_vnd` dùng `long` để hỗ trợ range/sort numeric chính xác với tiền nguyên theo VND.
- `dynamic: "strict"` giúp phát hiện trường lạ trong payload thay vì tự tạo mapping ngoài ý muốn.
- Cấu hình `1 primary, 0 replica` chỉ dành cho lab một node. Production phải chọn shard/replica theo dung lượng, tải và yêu cầu chịu lỗi.

Analyzer `name_folded_analyzer` ở `settings.analysis`, còn field `name.folded` chỉ **tham chiếu** tên analyzer trong `mappings`. Đây là quan hệ quan trọng giữa hai phần của Create Index API.

### Bước 2 — Kiểm tra mapping

```http
GET /products-multifields-lab/_mapping
```

Trong phản hồi, tìm:

```text
properties
  name
    type: text
    analyzer: standard
    fields
      raw
        type: keyword
        ignore_above: 256
      folded
        type: text
        analyzer: name_folded_analyzer
```

Nếu thấy cả `raw` và `folded` dưới `fields` của `name`, mapping đã phản ánh ba cách index của cùng một trường.

### Bước 3 — Kiểm tra analyzer bằng `_analyze`

```http
POST /products-multifields-lab/_analyze
{
  "field": "name",
  "text": "Bàn phím cơ không dây"
}

POST /products-multifields-lab/_analyze
{
  "field": "name.folded",
  "text": "Bàn phím cơ không dây"
}
```

Với `name`, các token giữ đặc điểm dấu theo `standard`; với `name.folded`, ví dụ thường cho token giống `ban`, `phim`, `co`, `khong`, `day`. Dữ liệu có tiếng Việt nhiều từ ghép cần được thử nghiệm kỹ: `standard` + `asciifolding` chỉ hỗ trợ chuẩn hóa tương đối, **không phải bộ phân tích tiếng Việt hoàn chỉnh**.

### Bước 4 — Ghi dữ liệu mẫu bằng Bulk

```http
POST /products-multifields-lab/_bulk?refresh=wait_for
{"index":{"_id":"p-1001"}}
{"sku":"KB-1001","name":"Bàn phím cơ không dây","category":"keyboard","price_vnd":1290000}
{"index":{"_id":"p-1002"}}
{"sku":"KB-1002","name":"Bàn phím cơ có dây","category":"keyboard","price_vnd":690000}
{"index":{"_id":"p-1003"}}
{"sku":"MS-1003","name":"Chuột không dây","category":"mouse","price_vnd":490000}
{"index":{"_id":"p-1004"}}
{"sku":"KB-1004","name":"Bàn phím mini","category":"keyboard","price_vnd":390000}
```

Bulk API dùng **NDJSON**, nghĩa là từng dòng action và từng dòng document là một JSON object, không đặt toàn bộ trong một JSON array. Khi gửi bằng HTTP client, body cần có ký tự newline ở cuối. Kiểm tra `errors` và từng phần tử `items` của phản hồi; lỗi một document không nhất thiết khiến toàn batch rollback.

`refresh=wait_for` giúp các ghi thành công được tìm thấy sau khi request hoàn tất. Trong luồng ingest có thông lượng lớn, thường nên để refresh định kỳ và không yêu cầu chờ cho từng batch nếu nghiệp vụ không cần.

### Bước 5 — Truy vấn full-text trên field chính

```http
GET /products-multifields-lab/_search
{
  "query": {
    "match": {
      "name": "bàn phím"
    }
  }
}
```

`match` dùng analyzer để biến truy vấn thành token. Các tên chứa token phù hợp có thể trả về với `_score` khác nhau; `Bàn phím cơ không dây` và `Bàn phím mini` đều là những ứng viên phù hợp. Thứ hạng không chỉ phụ thuộc tên field mà còn BM25, tần suất từ, độ dài văn bản, số shard và các điều kiện query.

### Bước 6 — Exact match trên `name.raw`

```http
GET /products-multifields-lab/_search
{
  "query": {
    "term": {
      "name.raw": "Bàn phím cơ không dây"
    }
  }
}
```

Kết quả mong đợi là document có tên nguyên vẹn đó. `name.raw` không có normalizer nên hành vi so khớp theo giá trị keyword được index là **phân biệt các khác biệt ký tự**, bao gồm hoa/thường và dấu. Truy vấn `term` với `"bàn phím cơ không dây"` có thể không khớp giá trị viết hoa chữ đầu.

Không dùng `term` trên field `text` như một cách tìm tên chính xác: field text chứa token đã qua analyzer, còn `term` không phân tích câu truy vấn như `match`.

### Bước 7 — Tìm không dấu trên subfield text khác analyzer

```http
GET /products-multifields-lab/_search
{
  "query": {
    "match": {
      "name.folded": "ban phim co"
    }
  }
}
```

Subfield `name.folded` có thể khớp các document chứa “Bàn phím cơ” mặc dù query gõ không dấu. Đây là ví dụ một giá trị nguồn phục vụ **hai chế độ full-text** mà không cần thêm `name_no_diacritics` vào JSON nghiệp vụ.

Lưu ý analyzer này giúp chuẩn hóa dấu theo phạm vi `asciifolding`, nhưng không tự giải quyết lỗi chính tả, tách từ, từ đồng nghĩa hay ý định ngữ nghĩa. Muốn tìm semantic/vector, cần thêm cơ chế khác phù hợp.

### Bước 8 — Sort và aggregation bằng `keyword` subfield

```http
GET /products-multifields-lab/_search
{
  "size": 10,
  "query": {
    "match_all": {}
  },
  "sort": [
    { "name.raw": { "order": "asc" } },
    { "sku": { "order": "asc" } }
  ],
  "aggs": {
    "products_by_name": {
      "terms": {
        "field": "name.raw",
        "size": 10
      }
    }
  }
}
```

Sort trên `keyword` dựa vào thứ tự giá trị keyword; nó **không phải collation tiếng Việt theo quy tắc từ điển tự nhiên**. Nếu yêu cầu sản phẩm sắp theo tên gần với kỳ vọng người Việt, phải định nghĩa chiến lược tạo sort key, normalizer/collation thích hợp (nếu có) và đánh giá trên dữ liệu thực.

`terms` aggregation nhóm theo giá trị nguyên vẹn của `name.raw`, không nhóm theo từng token của `name`. Với nhiều tên khác nhau, cần hiểu `terms.size`, `shard_size`, tài nguyên bucket và khả năng xấp xỉ ở môi trường nhiều shard.

### Bước 9 — Lấy `_source` và field phụ bằng Search API

```http
GET /products-multifields-lab/_search
{
  "size": 2,
  "_source": ["sku", "name"],
  "docvalue_fields": ["name.raw"],
  "query": {
    "match_all": {}
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Quan sát hai phần khác nhau trong hit:

- `_source.name` chứa chuỗi nguồn, ví dụ `"Bàn phím cơ không dây"`.
- `fields` trong phản hồi có thể chứa `name.raw` do yêu cầu `docvalue_fields`, thường ở dạng mảng các giá trị.

Điều này **không tạo khóa `raw` trong `_source`**. `name.raw` là cách Elasticsearch index/đọc một biểu diễn của cùng giá trị, trong khi `_source` vẫn là payload nguồn.

## 6. Tìm kiếm nhiều biểu diễn cùng lúc với `multi_match`

Nếu người dùng có thể gõ có dấu hoặc không dấu, ứng dụng có thể truy vấn cả field chính và subfield:

```http
GET /products-multifields-lab/_search
{
  "query": {
    "multi_match": {
      "query": "ban phim co",
      "fields": [
        "name^3",
        "name.folded"
      ],
      "type": "best_fields"
    }
  }
}
```

Ý nghĩa:

- `fields` trong `multi_match` là danh sách các field cần **truy vấn**.
- `name^3` là một hệ số boost, làm tín hiệu từ field chính có trọng số cao hơn.
- `name.folded` cung cấp tín hiệu tìm không dấu.
- `best_fields` xem xét field khớp tốt nhất theo cách kết hợp score tương ứng, phù hợp khi các field là các biểu diễn thay thế cho cùng một thông tin.

### `best_fields` và `most_fields` có gì khác?

| Kiểu | Ý nghĩa khái quát | Tình huống cân nhắc |
|---|---|---|
| `best_fields` | Tập trung vào field có mức khớp tốt nhất, với cơ chế kết hợp score của các field khác tùy tham số | Nhiều biểu diễn thay thế của cùng một tên, ví dụ chuẩn và bỏ dấu. |
| `most_fields` | Kết hợp đóng góp score từ nhiều field khớp | Một nội dung được index theo nhiều cách phân tích bổ sung, muốn thưởng cho khớp ở nhiều cách. |
| `cross_fields` | Xem các field phù hợp như nhóm field hỗ trợ matching xuyên trường, với các ràng buộc analyzer | Thường phù hợp hơn khi truy vấn tên người gồm first/last name, cần cân nhắc analyzer đồng nhất. |

Không có chế độ nào bảo đảm xếp hạng tốt nhất cho mọi tập dữ liệu. Một nội dung xuất hiện ở nhiều multi-fields có thể **được cộng hoặc tăng tín hiệu relevance** theo lựa chọn query. Vì vậy cần đo chất lượng ranking trên tập truy vấn thực, tránh boost quá lớn hoặc làm một tên được tính điểm lặp không chủ đích.

### Main field và subfield có thể dùng analyzer khác nhau

Ví dụ khác, một dự án tiếng Anh có thể dùng:

```json
{
  "description": {
    "type": "text",
    "analyzer": "english",
    "fields": {
      "standard": {
        "type": "text",
        "analyzer": "standard"
      },
      "raw": {
        "type": "keyword",
        "ignore_above": 256
      }
    }
  }
}
```

Ở đây `description` được xử lý theo analyzer `english`, `description.standard` dùng analyzer `standard` và `description.raw` giữ một biểu diễn keyword. Đoạn JSON này là **minh họa mapping của một index khác**, không phải một phần cần thêm vào index lab đang dùng `dynamic: strict`.

Về nguyên tắc, ứng dụng chọn field nào tùy loại truy vấn, không bắt buộc subfield phải là `keyword`. Tuy nhiên, không phải mọi field type/option đều hỗ trợ mọi tổ hợp `fields`; cần kiểm tra khả năng hỗ trợ với phiên bản Elasticsearch và field type thực tế.

## 7. Thiết kế keyword subfield: chữ hoa, dấu và sort key

`name.raw` giữ nguyên chuỗi được index. Nếu sản phẩm có tên `"Laptop Pro"` và `"laptop pro"`, hai giá trị keyword là khác nhau khi không có normalizer.

Nếu nghiệp vụ muốn exact match không phân biệt chữ hoa/thường, có thể định nghĩa một **normalizer**:

```json
{
  "settings": {
    "analysis": {
      "normalizer": {
        "lowercase_keyword": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "lower": {
            "type": "keyword",
            "normalizer": "lowercase_keyword"
          }
        }
      }
    }
  }
}
```

Khi dùng normalizer này, `name.lower` có biểu diễn đã chuyển về chữ thường, giúp exact term/query và sort dựa trên giá trị chuẩn hóa. Normalizer khác analyzer ở chỗ nó phải tạo một token phù hợp với kiểu keyword; không phân tách câu thành nhiều token.

**Cần phân biệt ba mục đích khác nhau:**

1. **Exact match case-sensitive:** `name.raw` không normalizer.
2. **Exact match case-insensitive:** keyword subfield có lowercase normalizer hoặc lựa chọn query thích hợp.
3. **Full-text search không dấu:** một `text` subfield có analyzer với `asciifolding`, như `name.folded`.

Cách đặt tên `raw`, `lower`, `folded` không được Elasticsearch quy định bắt buộc; đó là quy ước của dự án. Quan trọng là mỗi tên mô tả đúng ngữ nghĩa và được dùng nhất quán ở REST API, Java DTO và dashboard.

### Có nên tạo thêm nhiều subfield để tối ưu mọi tình huống?

Mỗi subfield có thể làm tăng:

- Dữ liệu inverted index hoặc doc values và kích thước segment trên disk.
- Chi phí CPU khi lập chỉ mục/update document.
- Số mapping field mà cluster cần quản lý.
- Độ phức tạp Query DSL và khả năng double-count relevance.

Chỉ tạo những biểu diễn có truy vấn và nhu cầu đo lường rõ ràng. Không nên mặc định thêm 5–10 subfield khác analyzer cho mọi field string.

## 8. Multi-fields so với `object`, `nested`, `copy_to` và runtime fields

Những cơ chế sau có cú pháp giống hoặc liên quan đến field, nhưng giải quyết bài toán khác nhau:

| Cơ chế | Công dụng | Có thay cho multi-fields không? |
|---|---|---|
| `fields` (multi-fields) | Index **cùng một giá trị nguồn** thành nhiều cách biểu diễn | Đây là chủ đề chính. |
| `object` | Tổ chức nhiều field con trong JSON object, ví dụ `manufacturer.name` và `manufacturer.country` | Không; mỗi field có thể chứa dữ liệu riêng. |
| `nested` | Giữ mối quan hệ giữa các thuộc tính trong cùng một phần tử mảng object | Không; cần khi truy vấn cặp điều kiện trên cùng object. |
| `copy_to` | Gom giá trị từ nhiều field khác nhau vào một field đích để tìm kiếm tổng hợp | Bổ sung, không tương đương: hướng dữ liệu là **nhiều nguồn → một field**. |
| Runtime field | Tính giá trị ở thời gian truy vấn từ source/field khác tùy khả năng và cấu hình | Có thể giúp linh hoạt ở một số trường hợp, nhưng đánh đổi hiệu năng; không tự tạo multi-fields đã index. |

Ví dụ `copy_to`:

```json
{
  "mappings": {
    "properties": {
      "first_name": {
        "type": "text",
        "copy_to": "full_name"
      },
      "last_name": {
        "type": "text",
        "copy_to": "full_name"
      },
      "full_name": {
        "type": "text"
      }
    }
  }
}
```

`copy_to` dùng thông tin từ **hai field nguồn** (`first_name`, `last_name`) cho một field tìm kiếm `full_name`. Ngược lại, multi-fields dùng **một field nguồn `name`** để tạo các cách biểu diễn `name.raw` và `name.folded`. Cả hai không tự tạo một bản JSON độc lập trong `_source` chỉ vì field đích được lập chỉ mục.

Với object JSON, key `name.raw` thường biểu diễn một đường dẫn field khác, không nên tự viết một object con `raw` dưới `name` nếu `name` vốn là string.

## 9. Bổ sung subfield vào một index đã chứa dữ liệu

Đây là tình huống quan trọng khi schema đã chạy trong production. Giả sử index đang có `name: text` và hai subfield `name.raw`, `name.folded` như bài lab. Sau đó đội sản phẩm muốn thêm `name.sort` dạng keyword làm khóa sắp xếp riêng.

### 9.1. Cập nhật mapping

Elasticsearch hỗ trợ thêm multi-field mới vào mapping của một field hiện có khi thay đổi hợp lệ:

```http
PUT /products-multifields-lab/_mapping
{
  "properties": {
    "name": {
      "type": "text",
      "fields": {
        "sort": {
          "type": "keyword",
          "ignore_above": 256
        }
      }
    }
  }
}
```

Đây là yêu cầu **thêm** subfield `name.sort`. Nó không nhằm loại bỏ hoặc thay đổi các subfield đã có. Sau đó, chạy:

```http
GET /products-multifields-lab/_mapping
```

để xác nhận các field cũ còn nguyên và `name.sort` đã xuất hiện.

### 9.2. Vì sao document cũ chưa có giá trị ở subfield mới?

**Thay đổi mapping không tự tái lập chỉ mục document cũ.** Những document đã index trước khi `name.sort` tồn tại không tự có dữ liệu đã index cho `name.sort`. Vì vậy sort, exact query hoặc aggregation bằng subfield mới có thể tạm thời bỏ qua các document ấy hoặc coi chúng là thiếu giá trị.

Muốn điền dữ liệu cho subfield mới, cần đưa document qua quá trình reindex. Có thể dùng `_update_by_query` để Elasticsearch xử lý lại các document hiện có theo mapping mới:

```http
POST /products-multifields-lab/_update_by_query?refresh=true
{
  "query": {
    "match_all": {}
  }
}
```

Với lab nhỏ, cách này đủ để quan sát. Với index lớn, `_update_by_query` có thể tốn CPU/I/O, tạo version conflict, ảnh hưởng tải ghi hoặc chạy lâu; cần cân nhắc `slices`, `requests_per_second`, giám sát `_tasks`, xử lý version conflict và lập kế hoạch thực hiện.

Nếu thay đổi đã ảnh hưởng dữ liệu/mapping không tương thích, **tạo index mới rồi reindex** thường phù hợp hơn việc cố cập nhật mapping tại chỗ.

### 9.3. Những điều không thể sửa tùy ý

| Thay đổi | Thông thường có thực hiện trực tiếp được không? | Hướng xử lý |
|---|---|---|
| Thêm `name.sort` mới | Có, nếu mapping update hợp lệ | Update Mapping + xử lý lại document cũ. |
| Thêm một field mới `brand` | Có | Update Mapping + index dữ liệu cho field mới khi cần. |
| Đổi `name.raw` đã tồn tại từ `keyword` thành `long` | Không | Tạo index mới/reindex. |
| Đổi analyzer của `name` đã index sang tokenizer khác | Không thể coi là sửa đơn giản có hiệu lực hồi tố | Tạo index mới và index lại dữ liệu. |
| Đổi `name` từ `text` sang `object` | Không | Thiết kế lại mapping và reindex. |
| Bật một subfield mới mà không index lại document cũ | Mapping có thể thêm, nhưng dữ liệu cũ không tự có giá trị subfield | Update by query hoặc reindex theo nhu cầu. |

Đừng xem `PUT /_mapping` như câu lệnh ALTER TABLE có thể biến mọi cấu trúc đã được index thành dạng mới ngay lập tức.

### 9.4. Chuyển index version bằng alias khi thay đổi lớn

Với hệ thống có SLA, hướng thường dùng là:

1. Tạo `products-v2` với mapping mới và các analyzer cần thiết.
2. Nạp dữ liệu từ nguồn hoặc dùng `_reindex` từ `products-v1`.
3. Xử lý thay đổi phát sinh trong lúc nạp bằng event log/catch-up hoặc cơ chế đồng bộ do nghiệp vụ thiết kế.
4. So sánh số lượng document, kiểm thử query/sort/aggregation và relevance trên v2.
5. Chuyển alias đọc/ghi đến v2 khi đã sẵn sàng; chỉ dọn v1 sau khi xác nhận kết quả.

Alias có thể chuyển tên logic sang index mới mà client không đổi endpoint. **Alias không tự chuyển dữ liệu**; reindex và đồng bộ event vẫn cần xử lý riêng.

## 10. Dynamic mapping và subfield `.keyword` mặc định

Trong nhiều cấu hình Elasticsearch, khi dynamic mapping suy ra một field string, mapping được tạo có thể là `text` đi kèm một subfield `keyword`, thường mang tên `<field>.keyword`. Ví dụ một field động `title` có thể có:

```json
{
  "title": {
    "type": "text",
    "fields": {
      "keyword": {
        "type": "keyword",
        "ignore_above": 256
      }
    }
  }
}
```

**Không nên mặc định rằng index nào cũng có `title.keyword`.** Mapping thực tế phụ thuộc vào dynamic mapping rules, index template, cấu hình `dynamic`, mapping đã khai báo và phiên bản/triển khai Elasticsearch.

Ví dụ:

- Nếu `title` được khai báo chỉ có `"type": "text"` và không có `fields`, chưa chắc tồn tại `title.keyword`.
- Nếu `dynamic: "strict"`, việc gửi field lạ `title` có thể bị từ chối.
- Nếu dynamic template tùy chỉnh định nghĩa string thành `keyword` trực tiếp, không có gì buộc phải tồn tại thêm `title.keyword`.
- Nếu schema dùng tên `title.raw` theo quy ước nhóm, query `title.keyword` sẽ không đúng chỉ vì bạn từng thấy mẫu mặc định ở index khác.

Luôn dùng:

```http
GET /<ten-index>/_mapping
```

để xác minh **tên field thực tế**. Placeholder `<ten-index>` cần thay bằng tên index cụ thể trước khi chạy.

## 11. Những lỗi phổ biến và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| `match` trên `name` tìm được nhưng `term` trên `name.raw` trả 0 hit | Giá trị không khớp nguyên vẹn/chữ hoa/dấu hoặc vượt `ignore_above` | Đọc `_source`, kiểm tra mapping và query term chính xác. |
| `Fielddata is disabled on [name]` khi sort/aggregation | Đang sort/aggregate trực tiếp field `text` | Chuyển sang `name.raw` nếu mapping có keyword subfield. |
| `No mapping found for [name.raw]` | Subfield không tồn tại hoặc sai tên | `GET /<index>/_mapping` và sửa query theo schema thật. |
| Đã thêm `name.sort` nhưng document cũ không có giá trị sort | Mapping mới không tự index lại dữ liệu trước đó | Dùng `_update_by_query` hoặc reindex theo kế hoạch. |
| Truy vấn không dấu không tìm được từ có dấu | Search đang dùng `name` thay vì `name.folded` hoặc analyzer không phù hợp | Thử `_analyze` cho từng field và dùng đúng field. |
| `_source` không chứa `name.raw` | Đây là biểu diễn index, không phải field JSON nguồn | Dùng `fields`/`docvalue_fields` khi cần đọc subfield, hoặc lấy `_source.name`. |
| Sort theo `name.raw` không giống bảng chữ cái tiếng Việt | Sắp xếp theo giá trị keyword, không có collation phù hợp | Thiết kế sort key và kiểm thử dữ liệu ngôn ngữ. |
| Search qua nhiều multi-fields cho điểm khó hiểu | Boost và cách kết hợp score đang cộng/trộn tín hiệu của cùng nội dung | Đánh giá `best_fields`/`most_fields`, boost và `_explain`. |
| Index tăng dung lượng nhiều sau khi thêm subfield | Mỗi biểu diễn tạo dữ liệu index/doc values bổ sung | Đo kích thước, giảm field không dùng và điều chỉnh mapping. |

Để xác minh khả năng tìm kiếm, thực hiện lần lượt:

1. `GET /<index>/_mapping`: field đã tồn tại với type và analyzer đúng chưa?
2. `POST /<index>/_analyze`: token của field chính và phụ ra sao?
3. `GET /<index>/_doc/<id>`: `_source` thực tế có giá trị gì?
4. Truy vấn `term` trên subfield keyword với giá trị nguyên vẹn; `match` trên subfield text với query được phân tích.
5. Kiểm tra thời điểm refresh, kết quả Bulk và trạng thái shard nếu document vừa ghi.
6. Nếu field mới thêm, kiểm tra các document cũ đã được update/reindex chưa.

### Lưu ý về refresh và kết quả tìm kiếm

Multi-fields được lập chỉ mục trong cùng thao tác ghi document, nhưng kết quả `_search` vẫn tuân theo cơ chế **near real-time** của Elasticsearch. Một document vừa ghi thành công có thể chưa tìm thấy trên cả `name` lẫn `name.raw` cho đến khi refresh. Không nên suy luận lỗi multi-field ngay khi `GET` theo ID thấy dữ liệu nhưng `_search` chưa thấy.

## 12. Áp dụng trong Java và Spring Data Elasticsearch

### Java API Client: truy vấn đúng subfield

Elasticsearch Java API Client tạo request gửi đến cluster; cách chọn field là trách nhiệm của ứng dụng. Ví dụ:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;

// client đã được cấu hình; Product là class nghiệp vụ phù hợp _source.
SearchResponse<Product> response = client.search(s -> s
    .index("products-multifields-lab")
    .query(q -> q.term(t -> t
        .field("name.raw")
        .value("Bàn phím cơ không dây")
    )),
    Product.class
);

response.hits().hits().forEach(hit -> {
    System.out.println(hit.id());
    System.out.println(hit.source());
});
```

Ví dụ trên truy vấn `name.raw` nhưng object `Product` thường chỉ cần field `name` trong mô hình dữ liệu Java, bởi JSON `_source` không có `name.raw` như một thuộc tính độc lập. Nếu cần dùng `name.raw` để sort/agg, chỉ cần trỏ đúng tên field trong request.

### Spring Data Elasticsearch: khai báo multi-field

Ở các phiên bản Spring Data Elasticsearch hỗ trợ `@MultiField` và `@InnerField`, có thể diễn đạt mapping kiểu text + keyword như sau:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.annotations.InnerField;
import org.springframework.data.elasticsearch.annotations.MultiField;

@Document(indexName = "products-multifields-lab", createIndex = false)
public class Product {
    @Id
    private String id;

    @MultiField(
        mainField = @Field(type = FieldType.Text),
        otherFields = {
            @InnerField(suffix = "raw", type = FieldType.Keyword)
        }
    )
    private String name;

    // constructor/getter/setter tùy ứng dụng
}
```

Đoạn code tập trung minh họa annotation, không phải toàn bộ class production. Với index lab đã khai báo thêm `name.folded`, annotation rút gọn trên **không mô tả toàn bộ mapping**. Trong hệ thống thật, hãy thống nhất schema do migration/provisioning quản lý với annotation và cấu hình analyzer của Spring Data; không để hai nguồn tự tạo schema khác nhau.

`createIndex = false` trong ví dụ giúp minh họa việc index đã được tạo bằng REST với mapping tường minh trước khi application chạy. Cách cấu hình annotation và API mapping cần đối chiếu đúng phiên bản Spring Data Elasticsearch đang dùng.

**Một lưu ý triển khai quan trọng:** nếu backend gắn cứng tên `name.keyword` trong Query DSL nhưng mapping Java dùng suffix `raw`, truy vấn sẽ sai field. Đặt tên subfield thành quy ước chung và coi đó là phần của hợp đồng schema giữa service, index template và các báo cáo/aggregation.

## 13. Chọn multi-fields theo nhu cầu sử dụng

Không phải field string nào cũng cần cả `text` và `keyword`. Có thể dùng bảng quyết định này:

| Dữ liệu | Mapping đề xuất | Giải thích |
|---|---|---|
| Tên sản phẩm cần tìm theo từ, lọc theo tên đầy đủ | `text` + `keyword` subfield | Kết hợp relevance và exact lookup/sort. |
| Mô tả dài chỉ cần full-text | Chỉ `text`, thêm subfield nếu có use case rõ | Keyword cho mô tả dài thường ít giá trị, tốn lưu trữ. |
| SKU, trạng thái, mã quốc gia | Chỉ `keyword` | Exact term/filter/aggregation là nhu cầu chính. |
| Tên người cần tìm nhiều cách viết | `text` kèm một số text subfields có analyzer khác nhau | Xử lý cách tìm có dấu/không dấu hoặc chiến lược tokenization khác nhau. |
| Số tiền, thời gian | `long`/`date` phù hợp | Không tạo text/keyword multi-field chỉ vì dữ liệu hiển thị dưới dạng chuỗi. |
| Vector embedding | `dense_vector` phù hợp model | Dùng cơ chế vector search riêng; multi-fields kiểu text/keyword không thay embedding. |

Khi thiết kế cho production, cân nhắc thêm:

- **Schema có version:** analyzer mới hoặc đổi field type hiện có thường dẫn đến tạo index mới và reindex.
- **Khối lượng dữ liệu:** multi-fields tăng lượng index/doc values; đo disk, indexing throughput và chi phí merge.
- **Nhu cầu relevance:** nhiều text subfields khác analyzer có thể cải thiện recall nhưng cần đánh giá tác động scoring.
- **Nội dung tiếng Việt:** kiểm thử tokenization trên các câu, từ ghép và chữ có dấu; normalizer/analyzer đơn giản không giải quyết mọi vấn đề ngôn ngữ.
- **Bảo mật và nghiệp vụ:** không lấy multi-fields làm cơ chế kiểm tra quyền hay bảo đảm giao dịch. Quyền truy cập tài liệu do tầng bảo mật và dữ liệu nguồn quyết định.

## 14. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Từ khóa và toàn văn

Với document có `"name": "Bàn phím cơ không dây"`, giải thích vì sao:

1. `match` trên `name` với `"bàn phím"` có thể trả về document.
2. `term` trên `name.raw` với `"Bàn phím cơ không dây"` có thể trả về document.
3. `term` trên `name.raw` với `"bàn phím"` không có hành vi tương tự `match`.
4. `match` trên `name.folded` với `"ban phim"` có thể tìm được tên chứa dấu.

### Bài tập 2 — Thiết kế subfield có mục đích

Một hệ thống có trường `author_name`, yêu cầu tìm theo từ, lọc exact không phân biệt chữ hoa/thường và sắp xếp tên hiển thị. Hãy đề xuất mapping:

- Field chính có type nào, analyzer nào?
- Có cần `author_name.raw` và `author_name.lower` cùng lúc không?
- Nếu thứ tự sort phải đúng quy tắc tiếng Việt, vì sao `keyword` + lowercase chưa chắc đủ?

### Bài tập 3 — Thay đổi mapping

Index có 2 triệu document và field `title: text`, chưa có subfield keyword. Yêu cầu mới là sort theo tiêu đề. Hãy mô tả quy trình thêm subfield, kiểm tra document cũ, kế hoạch chạy `_update_by_query` hoặc reindex, cách giảm rủi ro khi ghi song song và cách xác minh kết quả.

### Câu hỏi

1. Multi-fields có làm tăng số document Elasticsearch lưu theo `_id` không? Chi phí nào vẫn tăng?
2. Tại sao `_source.name` không có `_source.name.raw` dù query `name.raw` hoạt động?
3. `fields` trong mapping khác `fields` trong Search API như thế nào?
4. `text`, `keyword` và `normalizer` giải quyết ba nhu cầu gì?
5. Khi nào nên dùng `name.raw` cho aggregation? Khi nào các bucket aggregation có thể không đầy đủ do `ignore_above`?
6. Thêm `name.sort` vào mapping có tự làm document cũ tìm/sort được theo subfield đó không?
7. Vì sao dùng `most_fields` trên nhiều biểu diễn cùng nội dung có thể làm score thay đổi đáng kể?
8. Multi-fields khác `copy_to` và `nested` ở điểm nào?

## 15. Tài liệu tham khảo chính thức

- [Multi-fields — Elasticsearch mapping reference](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/multi-fields): khai báo subfield, truy vấn từng biểu diễn và thêm multi-fields vào field hiện có.
- [Text field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/text): đặc điểm của trường phân tích toàn văn.
- [Keyword field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword): exact lookup, normalizer, doc values và `ignore_above`.
- [Analyze API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-analyze): kiểm tra token của analyzer.
- [Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query): tìm trên nhiều field và kiểu kết hợp score.
- [Update by query API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update-by-query): xử lý lại document khi mapping mới cần dữ liệu đã index.
- [Mapping](https://www.elastic.co/docs/manage-data/data-store/mapping): quản lý schema, mappings và thay đổi tương thích.

**Ghi nhớ:** Multi-fields cho phép **một giá trị nguồn** phục vụ nhiều cách tìm kiếm bằng những biểu diễn được index riêng. Field chính và các subfield dùng chung dữ liệu `_source`, nhưng **có thể có field type, analyzer và mục đích truy vấn khác nhau**. Chọn `text` cho full-text, `keyword` cho exact/sort/aggregation, thêm text subfield khi thực sự cần chiến lược phân tích khác; và nhớ rằng **thêm subfield mới không tự tái lập chỉ mục document cũ**. Hiểu đúng quan hệ này giúp thiết kế mapping ổn định, truy vấn có chất lượng và mở rộng Elasticsearch trong ứng dụng Java/Spring có kiểm soát.

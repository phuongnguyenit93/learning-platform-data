# Tạo index với settings và mappings tường minh

## 1. Vì sao nên khai báo index trước khi ghi document?

Giả sử một ứng dụng Spring Boot lưu sản phẩm vào Elasticsearch để tìm kiếm tên hàng, lọc theo giá, thống kê danh mục và sau này bổ sung tìm kiếm vector. Nếu ứng dụng lập chỉ mục ngay mà không thiết kế trước cấu trúc, Elasticsearch có thể tự tạo index và suy luận kiểu trường từ document đầu tiên. Cách này thuận tiện để thử nghiệm, nhưng có thể khiến schema bị quyết định bởi dữ liệu đến tình cờ.

Ví dụ, document đầu tiên gửi `"price": "1290000"` dưới dạng chuỗi có thể tạo ra kết quả mapping không như ý muốn; trường `name` cần full-text search lại có thể bị dùng sai cho exact filter hoặc sort; đối tượng lồng nhau có thể không giữ được quan hệ giữa các cặp thuộc tính; và nhiều tên trường phát sinh động có thể dẫn đến **mapping explosion**.

Vì vậy, với index phục vụ nghiệp vụ, nên tạo index bằng một yêu cầu **Create Index API** có `settings` và `mappings` tường minh. Đây là bước đưa quyết định về cấu trúc dữ liệu, vận hành shard và cách tìm kiếm vào một hợp đồng có thể kiểm tra, review và triển khai nhất quán.

Bài thuộc chương **Index và alias** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Các ví dụ gắn trực tiếp với mục tiêu học lập chỉ mục document, full-text search, Query DSL, relevance scoring, aggregation, mở rộng sang vector search, quản trị shard và tích hợp Java/Spring Data Elasticsearch.

### Sau bài học, bạn sẽ làm được gì?

1. Phân biệt `settings`, `mappings` và `aliases` trong một yêu cầu tạo index.
2. Chọn các kiểu field phù hợp cho tìm kiếm toàn văn, lọc, sort, aggregation và dữ liệu lồng nhau.
3. Cấu hình analyzer và normalizer có chủ đích, hiểu tác động đến dữ liệu đã lập chỉ mục.
4. Tạo index, nạp document, truy vấn và xác minh schema qua REST API.
5. Nhận diện settings có thể chỉnh sau khi tạo index và thay đổi mapping nào cần tạo index mới/reindex.
6. Áp dụng alias đọc/ghi để giảm phụ thuộc giữa tên index vật lý và ứng dụng Java/Spring.

## 2. Ba thành phần quan trọng khi tạo index

Cấu trúc cơ bản:

```http
PUT /<ten-index>
{
  "settings": {
    "...": "..."
  },
  "mappings": {
    "...": "..."
  },
  "aliases": {
    "...": {}
  }
}
```

`<ten-index>` là placeholder, cần thay bằng tên index thật khi chạy. Trong Kibana Dev Tools, câu lệnh `PUT /...` đã mang ý nghĩa HTTP method và path; khi dùng curl hoặc Java client, request phải được gửi tới endpoint cluster có xác thực phù hợp.

| Thành phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| `settings` | Index lưu và xử lý dữ liệu với cấu hình vận hành nào? | Số primary shard, số replica, refresh interval, định nghĩa analyzer/normalizer. |
| `mappings` | Mỗi field có kiểu, cách lập chỉ mục và cách truy vấn nào? | `name: text`, `sku: keyword`, `price: long`, `created_at: date`. |
| `aliases` | Ứng dụng dùng tên logic nào để đọc/ghi index? | `catalog-products-read`, `catalog-products-write`. |

Các phần này liên quan nhưng không thay thế nhau. Tăng replica không sửa kiểu field; thay `keyword` thành `text` không đổi số shard; tạo alias không tự copy document. Index thực sự chứa dữ liệu ở các primary shard và bản sao replica.

**Nguyên tắc:** chọn schema dựa trên hành vi đọc/ghi dự kiến. Hãy hỏi người dùng sẽ truy vấn field bằng `term`, `match`, `range`, `sort`, `aggregation` hay `knn` trước khi chọn mapping.

## 3. Settings: quyết định cấu hình vận hành của index

### 3.1. Primary shard và replica

`number_of_shards` quy định số **primary shard** khi tạo index. Mỗi primary shard là một Lucene index độc lập; một index nhiều shard có thể phân phối dữ liệu và xử lý truy vấn trên nhiều node. `number_of_replicas` quy định số bản sao của **mỗi** primary shard nhằm tăng tính sẵn sàng và khả năng phục vụ truy vấn đọc.

Ví dụ:

```json
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 1
  }
}
```

Về mặt logic, cấu hình này yêu cầu **2 primary + 2 replica = 4 shard copies**. Cluster cần đủ node và điều kiện phân bổ để các replica được gán; primary và replica cùng shard không được đặt trên cùng một node.

- Với **cluster một node để học**, `number_of_replicas: 0` giúp index có thể ở trạng thái green nếu các primary đều sẵn sàng. Không nên đem lựa chọn này làm chuẩn cho production đòi hỏi chịu lỗi node.
- Với **production**, chọn replica theo yêu cầu chịu lỗi, mức tải đọc, số node và khả năng lưu trữ. Replica không thay thế backup/snapshot.
- Không có quy tắc “càng nhiều shard càng nhanh”: shard quá nhỏ gây overhead metadata, coordination và segment; shard quá lớn gây áp lực I/O, recovery và song song hóa.

`number_of_shards` là lựa chọn quan trọng lúc tạo index, thường không sửa trực tiếp bằng Update Settings API. Nếu cần cơ cấu shard khác, hãy xem các cơ chế split/shrink với điều kiện tương ứng hoặc tạo index mới và reindex. `number_of_replicas` có thể cập nhật động.

### 3.2. Refresh interval và Near Real-Time

`index.refresh_interval` kiểm soát chu kỳ Elasticsearch làm những thay đổi lập chỉ mục trở nên khả kiến với searcher. Ví dụ:

```json
{
  "settings": {
    "refresh_interval": "1s"
  }
}
```

Refresh không đồng nghĩa flush/translog fsync. Sau khi ghi thành công, `GET` theo ID có thể thấy thay đổi trước khi `_search` nhìn thấy. Khi cần một document tìm được ngay sau thao tác ghi, cân nhắc `refresh=wait_for` cho request cụ thể; tránh ép `refresh=true` sau từng document trong một luồng ghi lớn.

Giá trị và hành vi refresh mặc định có thể thay đổi theo phiên bản hoặc môi trường triển khai. Khai báo rõ một giá trị phù hợp workload nếu dự án cần kết quả nhất quán giữa các môi trường, đồng thời đo tác động trên cluster thực tế.

### 3.3. Analyzer và normalizer cũng nằm trong settings

Một số trường trong mappings chỉ **tham chiếu tên analyzer/normalizer**, còn định nghĩa của chúng thuộc `settings.analysis`:

- **Analyzer** biến văn bản thành token khi index và thường cả khi search; có thể gồm char filter, tokenizer, token filter. Dùng cho `text`.
- **Normalizer** chuẩn hóa giá trị `keyword` thành một token, phù hợp exact term, sort và aggregation cần chuẩn hóa hoa/thường hoặc dấu.

Ví dụ:

```json
{
  "settings": {
    "analysis": {
      "analyzer": {
        "product_name_folded": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      },
      "normalizer": {
        "sku_lowercase": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  }
}
```

Ở đây `asciifolding` hỗ trợ tìm từ không dấu so với từ có dấu, nhưng không thay thế thuật toán tách từ tiếng Việt chuyên dụng. Ví dụ “bàn phím” có thể được chuẩn hóa thành dạng không dấu; độ chính xác relevance thực tế còn phụ thuộc tokenizer, từ ghép, synonym và ngôn ngữ dữ liệu.

Không gắn `normalizer` vào field `text` hoặc `analyzer` vào field `keyword` theo kiểu tùy ý. Mỗi kiểu field có những tham số phù hợp riêng. Cần kiểm tra analyzer qua `_analyze` trước khi nạp dữ liệu lớn.

## 4. Mappings: định nghĩa dữ liệu mà truy vấn sẽ thấy

### 4.1. Chọn field type từ nhu cầu nghiệp vụ

| Dữ liệu | Mapping thường phù hợp | Truy vấn thường gặp | Điểm cần lưu ý |
|---|---|---|---|
| Tên/mô tả sản phẩm | `text` | `match`, `multi_match`, full-text relevance | Văn bản được phân tích thành token; không sort/terms aggregation trực tiếp theo cách thông thường. |
| SKU, mã đơn, trạng thái | `keyword` | `term`, `terms`, filter, sort, aggregation | Giữ giá trị để so khớp chính xác, có thể kết hợp normalizer. |
| Giá tiền nguyên | `long` hoặc kiểu numeric phù hợp | `range`, sort, sum/avg | Tránh float cho số tiền cần biểu diễn chính xác; chọn đơn vị nhỏ nhất nếu hợp lý. |
| Số lượng tồn kho | `integer` hoặc `long` | `range`, filter | Chọn kiểu đủ khoảng giá trị. |
| Cờ hiển thị/bán hàng | `boolean` | `term` | Giá trị JSON `true`/`false`. |
| Thời điểm tạo/cập nhật | `date` | `range`, date histogram | Thống nhất định dạng và múi giờ dữ liệu. |
| Nhãn/tags | `keyword` | `terms`, aggregation | Một field có thể chứa mảng chuỗi mà không cần khai báo kiểu array riêng. |
| Tọa độ | `geo_point` | Geo distance/bounding box | Dùng khi bài toán có tìm theo vị trí. |
| Danh sách cặp object phải giữ tính liên kết | `nested` | `nested` query | Tốn chi phí hơn `object` nhưng tránh cross-object match sai. |
| Vector embedding | `dense_vector` | kNN/vector similarity | Cần xác định số chiều, khả năng index, metric và giới hạn theo phiên bản/provider. |

Trong Elasticsearch, field JSON có thể là một giá trị hoặc mảng nhiều giá trị cùng kiểu; thường **không có loại mapping `array` riêng**. Nếu dữ liệu là mảng object và cần hai điều kiện khớp trên *cùng một phần tử*, dùng `nested` thay vì `object`.

### 4.2. Một field có thể cần hai cách lập chỉ mục

Tên sản phẩm cần `match` theo câu, nhưng giao diện lại cần sort hoặc exact aggregation theo tên. Có thể khai báo **multi-fields**:

```json
{
  "name": {
    "type": "text",
    "analyzer": "product_name_folded",
    "fields": {
      "raw": {
        "type": "keyword",
        "ignore_above": 256
      }
    }
  }
}
```

- `name` được phân tích để full-text search.
- `name.raw` là subfield `keyword` cho sort, exact filter/aggregation khi giá trị không bị loại bởi `ignore_above`.
- `ignore_above` ở đây hạn chế index giá trị dài cho subfield keyword; `_source.name` vẫn lưu nội dung gốc nếu `_source` được bật.

Không nên bật `fielddata` trên một field `text` chỉ để sort/aggregation khi một subfield `keyword` đáp ứng nhu cầu. Điều đó có thể tạo áp lực lớn lên heap.

### 4.3. Kiểm soát dynamic mapping

`mappings.dynamic` quyết định Elasticsearch xử lý **field mới** chưa được khai báo ra sao:

| Giá trị | Ý nghĩa | Khi cân nhắc |
|---|---|---|
| `true` | Có thể tự thêm mapping cho field mới theo suy luận kiểu | Prototype, dữ liệu có schema mở và được kiểm soát. |
| `false` | Không tự thêm field mới vào mapping; giá trị vẫn có thể còn trong `_source` nhưng không được index/search qua field ấy | Chấp nhận payload mở nhưng giới hạn schema tìm kiếm. |
| `strict` | Từ chối document chứa field mới chưa được cho phép tại vị trí áp dụng | Hợp đồng schema rõ, phát hiện lỗi producer sớm. |

**`dynamic: "strict"` không có nghĩa document chỉ được chứa giá trị không null hoặc phải có đầy đủ mọi field.** Nó chủ yếu chặn *tên field lạ*. Kiểm tra field bắt buộc, độ dài, giá trị enum và quy tắc nghiệp vụ vẫn cần có ở ứng dụng hoặc pipeline ingest thích hợp.

## 5. Thực hành: tạo index sản phẩm đầy đủ bằng REST

Ví dụ sau dùng một cluster Elasticsearch tự quản lý hoặc triển khai có hỗ trợ settings tương ứng. Chạy bằng Kibana Dev Tools trên môi trường học tập; index `catalog-products-v1` nên chưa tồn tại. Ví dụ chủ động chọn 2 primary và 0 replica để chạy được trên cluster một node; production phải xem xét tăng replica theo mục tiêu chịu lỗi.

### Bước 1 — Gửi Create Index API

```http
PUT /catalog-products-v1
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0,
    "refresh_interval": "1s",
    "analysis": {
      "analyzer": {
        "product_name_folded": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      },
      "normalizer": {
        "sku_lowercase": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "sku": {
        "type": "keyword",
        "normalizer": "sku_lowercase"
      },
      "name": {
        "type": "text",
        "analyzer": "product_name_folded",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "product_name_folded"
      },
      "category": {
        "type": "keyword"
      },
      "price_vnd": {
        "type": "long"
      },
      "stock": {
        "type": "integer"
      },
      "active": {
        "type": "boolean"
      },
      "created_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "tags": {
        "type": "keyword"
      },
      "attributes": {
        "type": "nested",
        "properties": {
          "key": {
            "type": "keyword"
          },
          "value": {
            "type": "keyword"
          }
        }
      }
    }
  },
  "aliases": {
    "catalog-products-read": {},
    "catalog-products-write": {
      "is_write_index": true
    }
  }
}
```

Giải thích các quyết định chính:

1. **Index vật lý có version `v1`:** tách version của schema khỏi đường dẫn của ứng dụng.
2. **2 primary, 0 replica:** chỉ phục vụ bài lab một node, không phải cấu hình HA.
3. **`refresh_interval=1s`:** yêu cầu refresh định kỳ; đây không phải cam kết kết quả tìm kiếm xuất hiện chính xác sau 1 giây.
4. **`sku` có normalizer lowercase:** so khớp mã sản phẩm không phụ thuộc hoa/thường; giữ ID của document là một quyết định độc lập với mapping field `sku`.
5. **`name` có `text` và `name.raw`:** hỗ trợ cả relevance scoring lẫn exact sort/aggregation.
6. **`price_vnd: long`:** lưu tiền theo VND nguyên để tránh sai số dấu chấm động; nếu lưu tiền tệ có phần lẻ thì chọn đơn vị nhỏ nhất hoặc mô hình số phù hợp.
7. **`attributes: nested`:** giữ cặp key/value thuộc cùng một phần tử khi truy vấn.
8. **`dynamic: strict`:** client gửi field lạ sẽ bị từ chối để phát hiện khác biệt schema.
9. **Hai alias:** ứng dụng tìm kiếm qua `catalog-products-read` và ghi qua `catalog-products-write`.

Phản hồi tạo index thành công có thể chứa:

```json
{
  "acknowledged": true,
  "shards_acknowledged": true,
  "index": "catalog-products-v1"
}
```

`acknowledged` liên quan việc cluster chấp nhận thay đổi metadata; `shards_acknowledged` phản ánh việc các bản sao shard cần thiết đã được khởi động theo ngữ nghĩa của Create Index API. Đừng suy rằng đã có document hoặc mọi replica của mọi thời điểm tương lai đều sẵn sàng chỉ từ phản hồi tạo index.

### Bước 2 — Kiểm tra index và cấu hình đã lưu

```http
HEAD /catalog-products-v1

GET /catalog-products-v1

GET /catalog-products-v1/_settings

GET /catalog-products-v1/_mapping

GET /_alias/catalog-products-read

GET /_alias/catalog-products-write

GET /_cat/shards/catalog-products-v1?v
```

`HEAD` hữu ích để biết tài nguyên tồn tại (thông qua HTTP status). `_settings` cho biết cài đặt thực tế, kể cả những thiết lập mặc định được Elasticsearch bổ sung; `_mapping` giúp so schema được tạo với bản thiết kế. `_cat/shards` cho biết phân bố shard hiện tại.

### Bước 3 — Thử analyzer trước khi lập chỉ mục

```http
POST /catalog-products-v1/_analyze
{
  "analyzer": "product_name_folded",
  "text": "Bàn phím cơ không dây"
}
```

Quan sát danh sách token. Với tokenizer standard và các filter trên, các token đơn giản như `ban`, `phim`, `co`, `khong`, `day` có thể xuất hiện. Analyzer này **không hiểu cụm từ tiếng Việt như một từ ghép chuyên biệt**; nếu dự án cần xử lý từ ghép, đồng nghĩa hoặc phân tích ngôn ngữ nâng cao, phải thử nghiệm giải pháp analyzer khác và đánh giá relevance thực tế.

Đối với field normalizer, có thể dùng:

```http
POST /catalog-products-v1/_analyze
{
  "field": "sku",
  "text": "KB-1001"
}
```

Kết quả minh họa phải cho thấy giá trị được chuẩn hóa về chữ thường, nhưng không chia thành nhiều token chỉ vì có dấu gạch ngang.

### Bước 4 — Ghi document qua alias write

```http
PUT /catalog-products-write/_doc/p-1001?refresh=wait_for
{
  "product_id": "p-1001",
  "sku": "KB-1001",
  "name": "Bàn phím cơ không dây",
  "description": "Bàn phím gọn nhẹ dành cho làm việc và chơi game",
  "category": "keyboards",
  "price_vnd": 1290000,
  "stock": 25,
  "active": true,
  "created_at": "2026-11-29T09:00:00Z",
  "tags": ["mechanical", "wireless"],
  "attributes": [
    {"key": "switch", "value": "brown"},
    {"key": "layout", "value": "tkl"}
  ]
}
```

Ở đây:

- `p-1001` trong đường dẫn là metadata `_id` của document. Field `product_id` trong JSON được index riêng theo mapping; Elasticsearch không tự đồng bộ hai giá trị này.
- `refresh=wait_for` giúp request đợi đến khi thao tác trở nên khả kiến với tìm kiếm. Nó phù hợp cho bài lab; khi nạp dữ liệu lớn nên cân nhắc Bulk và refresh theo chu kỳ.
- Do `dynamic=strict`, document chỉ dùng các field đã khai báo. Trường `attributes` nhận một mảng hai nested object.

### Bước 5 — Lấy document qua alias read

```http
GET /catalog-products-read/_doc/p-1001
```

Phản hồi có `_index` trỏ về concrete index `catalog-products-v1`, `_id` là `p-1001`, và `_source` chứa JSON sản phẩm. Alias hiện trỏ một index nên GET theo ID có thể xác định đích; nếu về sau alias đọc trỏ nhiều index, nên dùng search hoặc xác định index vật lý để GET.

### Bước 6 — Full-text search, filter và sort

```http
GET /catalog-products-read/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "ban phim co"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "active": true
          }
        },
        {
          "range": {
            "price_vnd": {
              "lte": 1500000
            }
          }
        }
      ]
    }
  },
  "sort": [
    {"_score": "desc"},
    {"price_vnd": "asc"}
  ],
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
```

`match` trên `name` được phân tích theo analyzer. `term` trên `active` và `range` trên `price_vnd` kiểm tra giá trị đã được index. `terms` aggregation trên `category` hoạt động vì field là `keyword`, trong khi `name.raw` có thể dùng để sort/exact match khi cần.

**Điểm đáng chú ý:** mapping phục vụ Query DSL. Một schema khai báo đúng kiểu trường giúp tránh những workaround tốn heap hoặc sai ngữ nghĩa khi truy vấn.

### Bước 7 — Truy vấn nested đúng cặp key/value

```http
GET /catalog-products-read/_search
{
  "query": {
    "nested": {
      "path": "attributes",
      "query": {
        "bool": {
          "filter": [
            {"term": {"attributes.key": "switch"}},
            {"term": {"attributes.value": "brown"}}
          ]
        }
      }
    }
  }
}
```

Hai điều kiện cùng nằm trong một `nested` query nên phải khớp với **cùng một nested object**. Nếu `attributes` chỉ là kiểu `object` thông thường, dữ liệu mảng object có thể bị làm phẳng theo field và cho kết quả sai khi “key” thuộc phần tử A còn “value” thuộc phần tử B.

### Bước 8 — Thử nghiệm phát hiện field ngoài schema

```http
PUT /catalog-products-write/_doc/p-1002
{
  "product_id": "p-1002",
  "sku": "KB-1002",
  "name": "Bàn phím mini",
  "price_vnd": 490000,
  "unexpected_color": "red"
}
```

Vì root mapping khai báo `dynamic: strict`, thao tác trên bị từ chối do field `unexpected_color` chưa được phép. Nếu đây là thuộc tính nghiệp vụ cần tìm kiếm, cần chủ động thêm field vào mapping hoặc sửa mô hình dữ liệu; không tự chuyển `dynamic` về `true` để che lỗi producer.

## 6. Những quyết định mapping thường gây sai trong ứng dụng

### 6.1. Dùng `text` cho tất cả chuỗi

Một field có kiểu `text` được phân tích thành token. Nó rất phù hợp cho full-text search nhưng không phù hợp nếu mục tiêu là so khớp chính xác một mã hoặc dùng `terms` aggregation trên nguyên chuỗi. Nên dùng `keyword` cho SKU, trạng thái, country code, category và một số field ID; dùng multi-fields khi cần cả hai nhu cầu.

### 6.2. Dùng `keyword` cho mô tả dài

`keyword` coi nguyên chuỗi là một giá trị. Truy vấn `term` đòi hỏi giá trị khớp theo ngữ nghĩa kiểu field, không tự hiểu từ đơn trong câu như `match` trên `text`. Mô tả sản phẩm dài thường cần `text` với analyzer đã kiểm chứng.

### 6.3. Lưu số thành chuỗi

Nếu `price_vnd` là `keyword`, lọc giá `gte/lte` hoặc sort có thể xử lý theo thứ tự chữ thay vì numeric. Điều này gây lỗi tinh vi: chuỗi `"100"` đứng trước `"20"` theo thứ tự từ điển. Khai báo numeric field phù hợp, gửi JSON number và kiểm tra dữ liệu nguồn trước khi index.

### 6.4. Hiểu sai object, nested và flattened

Mảng object thông thường không giữ chắc quan hệ các field theo từng phần tử trong truy vấn. `nested` duy trì quan hệ đó nhưng mỗi phần tử nested có thể cần thêm Lucene document nội bộ, tăng chi phí lưu/truy vấn. Với key-value map có số khóa thay đổi rất nhiều, có thể xem xét `flattened` khi nhu cầu tìm kiếm chủ yếu theo key/value đơn giản; đây là lựa chọn schema có đánh đổi về kiểu dữ liệu và truy vấn.

### 6.5. Để dữ liệu động tạo quá nhiều field

Nếu payload có hàng nghìn tên thuộc tính biến thiên như `event.property_123`, `event.property_124`, dynamic mapping có thể tăng field count và memory metadata. Cần mô hình hóa field động, đặt giới hạn mapping thích hợp, cân nhắc `flattened` hoặc chỉ index các thuộc tính có nhu cầu truy vấn.

### 6.6. Nhầm `_source` với mapping

`_source` là bản JSON nguồn được lưu theo hành vi cấu hình; mapping quyết định field được lập chỉ mục và truy vấn như thế nào. Một field có trong `_source` không nhất thiết được index, ví dụ khi `dynamic=false`. Ngược lại, subfield `name.raw` được index nhưng không phải một khóa JSON độc lập trong `_source`.

## 7. Settings và mappings có thể thay đổi đến mức nào?

Không phải mọi thay đổi đều có thể thực hiện trực tiếp trên index đang hoạt động.

| Nhu cầu thay đổi | Cách xử lý điển hình | Lý do |
|---|---|---|
| Đổi số replica | Update Index Settings | `number_of_replicas` là setting động. |
| Đổi refresh interval | Update Index Settings | `refresh_interval` thường có thể cập nhật động. |
| Thêm field mới chưa tồn tại | Update Mapping API | Cho phép mở rộng mapping phù hợp mà không bắt buộc tạo index mới. |
| Đổi field `price_vnd` từ `keyword` thành `long` | Tạo index mới, reindex dữ liệu | Kiểu đã lập chỉ mục không thể đổi trực tiếp tùy ý. |
| Đổi analyzer của field `name` đã index | Tạo index mới, reindex | Token của document cũ không được lập chỉ mục lại chỉ bằng cách sửa setting. |
| Đổi số primary shard | Xem split/shrink khi đủ điều kiện hoặc tạo/reindex | Không cập nhật số primary shard trực tiếp bằng lệnh settings thông thường. |
| Đổi cấu trúc nested/object | Thường tạo index mới, reindex | Cách lưu và truy vấn Lucene khác nhau. |

### Thay đổi setting động

```http
PUT /catalog-products-v1/_settings
{
  "index": {
    "number_of_replicas": 1,
    "refresh_interval": "2s"
  }
}
```

Nếu chạy trên cluster **một node**, tăng replica lên 1 sẽ khiến bản sao không thể phân bổ trên cùng node với primary; cluster/index có thể chuyển yellow do replica chưa được gán. Đối với lab một node, có thể chỉ chỉnh `refresh_interval` và giữ replica bằng 0.

### Thêm field mới có chủ đích

```http
PUT /catalog-products-v1/_mapping
{
  "properties": {
    "brand": {
      "type": "keyword"
    }
  }
}
```

Lệnh thêm mapping cho field mới; nó **không tự điền giá trị `brand` cho document cũ**. Nếu muốn tìm theo brand của dữ liệu hiện tại, cần cập nhật/reindex các document từ nguồn dữ liệu phù hợp. Không thể sử dụng cách này để đổi `name` từ `text` sang `keyword` đang tồn tại.

### Chuyển schema với index mới và alias

Khi phải thay kiểu trường hoặc analyzer, quy trình an toàn hơn là **version index**:

1. Tạo `catalog-products-v2` với settings/mappings mong muốn, kiểm tra analyzer và số shard.
2. Nạp dữ liệu từ hệ nguồn hoặc dùng Reindex API khi nguồn trong Elasticsearch phù hợp.
3. Xử lý thay đổi dữ liệu phát sinh trong lúc chuyển, bằng cơ chế đóng băng ghi ngắn, catch-up từ event log hoặc chiến lược đồng bộ được thiết kế.
4. Đối soát document, các truy vấn quan trọng, aggregation và độ trễ.
5. Chuyển alias đọc/ghi bằng `POST /_aliases`, xác minh trạng thái, rồi mới cân nhắc xóa v1.

Ví dụ reindex ở môi trường thử nghiệm khi v2 đã tồn tại và đã khai báo schema:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2"
  }
}
```

`_reindex` không tự sao chép settings/mappings của nguồn sang đích, nên phải tạo v2 trước. Lệnh cũng không tự đảm bảo nhận đủ những bản ghi tiếp tục thay đổi ở nguồn trong suốt thời gian sao chép.

Sau khi v2 đã sẵn sàng, có thể chuyển alias:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "catalog-products-v1",
        "alias": "catalog-products-read"
      }
    },
    {
      "add": {
        "index": "catalog-products-v2",
        "alias": "catalog-products-read"
      }
    },
    {
      "remove": {
        "index": "catalog-products-v1",
        "alias": "catalog-products-write"
      }
    },
    {
      "add": {
        "index": "catalog-products-v2",
        "alias": "catalog-products-write",
        "is_write_index": true
      }
    }
  ]
}
```

Các cập nhật alias được gửi chung để thay đổi metadata nhất quán ở mức API; vẫn phải kiểm tra phản hồi và trạng thái alias, cũng như bảo đảm công việc đồng bộ dữ liệu được thực hiện đúng. **Chuyển alias không chuyển dữ liệu và không biến Elasticsearch thành transaction đa hệ thống.**

## 8. Index template: cách áp dụng schema cho nhiều index

Nếu ứng dụng cần tạo nhiều index theo thế hệ hoặc môi trường, viết tay JSON cho từng index dễ dẫn đến lệch cấu hình. **Composable index template** cho phép định nghĩa settings/mappings/aliases cho các index mới khớp mẫu tên.

Ví dụ template tối giản dành cho một dòng index riêng; trong dự án thật cần thống nhất nó với cấu hình analyzer/mapping đầy đủ:

```http
PUT /_index_template/catalog-products-template
{
  "index_patterns": ["catalog-products-v*"],
  "priority": 200,
  "template": {
    "settings": {
      "number_of_shards": 2,
      "number_of_replicas": 0
    },
    "mappings": {
      "dynamic": "strict",
      "properties": {
        "product_id": {"type": "keyword"},
        "sku": {"type": "keyword"},
        "name": {"type": "text"},
        "price_vnd": {"type": "long"}
      }
    }
  }
}
```

Template trên mang tính minh họa cách khai báo. Nó **không sửa ngược** `catalog-products-v1` đã tạo; chỉ được xét khi tạo index mới khớp mẫu. Nếu tạo `catalog-products-v2` và cần đầy đủ mapping từ bài lab, phải cung cấp schema đầy đủ bằng template hoặc Create Index API, không mặc định rằng ví dụ template rút gọn là tương đương với v1.

Kiểm tra xem template nào sẽ được áp dụng cho một tên index giả định:

```http
POST /_index_template/_simulate_index/catalog-products-v3
```

Khi nhiều template cùng khớp một index, priority và quy tắc kết hợp component template quyết định cấu hình hiệu lực. Với dự án có template hệ thống tích hợp sẵn (logs, metrics, data streams), tránh dùng index pattern quá rộng hoặc priority gây ghi đè ngoài ý muốn. Cần hiểu rõ tên index vật lý khác với **alias** và **data stream**; data stream có yêu cầu template và lifecycle riêng.

## 9. Cấu hình liên quan vector search và một số kiểu dữ liệu đặc biệt

Mô hình index sản phẩm có thể mở rộng với vector embedding để hỗ trợ semantic search. Một field vector phải được thiết kế trước về **số chiều** và **cách đo tương đồng**. Ví dụ ý tưởng khai báo:

```json
{
  "mappings": {
    "properties": {
      "name_embedding": {
        "type": "dense_vector",
        "dims": 384,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}
```

Đoạn trên là một **ví dụ mapping cho index riêng**, không phải body đầy đủ để thêm trực tiếp vào index bài lab đã có schema strict. Nó giả định model sinh embedding 384 chiều. Những lựa chọn index options, lượng tử hóa, giới hạn số chiều và cách xử lý vector phụ thuộc phiên bản Elasticsearch và loại triển khai; cần kiểm tra khả năng hỗ trợ trước khi tạo production index.

Đổi sang model embedding có số chiều khác thường đòi hỏi **field/vector index mới và tái tạo embedding**. Không nên cố nhét vector 768 chiều vào một field đã khai báo 384 chiều. Chất lượng vector search còn phụ thuộc dữ liệu, model, kết hợp filter metadata và cách chọn approximate/exact search.

Các nhu cầu như `geo_point`, `join`, `flattened` hoặc custom similarity cũng cần chọn mapping có chủ đích dựa trên truy vấn thật. Chỉ thêm cấu trúc mà ứng dụng sẽ sử dụng, vì mỗi lựa chọn có chi phí index/storage/search.

## 10. Tích hợp trong Java và Spring Data Elasticsearch

Một ứng dụng Java thường nên quản lý việc tạo index như bước provisioning/migration có kiểm soát, thay vì để mọi instance khi khởi động tự thử tạo cùng một index. Điều này giúp kiểm tra lỗi schema và triển khai cùng phiên bản index một cách minh bạch.

### Java API Client: tạo index với các kiểu field cơ bản

Ví dụ rút gọn minh họa API typed của Elasticsearch Java API Client. Bài thực hành REST phía trên vẫn là nguồn cấu hình đầy đủ hơn cho analyzer, nested mapping và alias:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.mapping.DynamicMapping;
import co.elastic.clients.elasticsearch.indices.CreateIndexResponse;

// client là ElasticsearchClient đã cấu hình với cluster.
CreateIndexResponse result = client.indices().create(c -> c
    .index("catalog-products-java-v1")
    .settings(s -> s
        .numberOfShards("2")
        .numberOfReplicas("0"))
    .mappings(m -> m
        .dynamic(DynamicMapping.Strict)
        .properties("product_id", p -> p.keyword(k -> k))
        .properties("name", p -> p.text(t -> t))
        .properties("price_vnd", p -> p.long_(n -> n))
    )
);

System.out.println(result.acknowledged());
```

Tên API cụ thể có thể thay đổi khi nâng cấp client, nên dùng phiên bản Java API Client tương thích với server và kiểm tra tài liệu của phiên bản đó. Tên index ví dụ `catalog-products-java-v1` được chọn riêng để tránh đụng index lab đã tạo.

Với cấu hình mappings dài, có thể đưa JSON đã review vào quy trình migration/deployment thay vì lặp toàn bộ schema bằng builder ở nhiều service. Quan trọng là mọi môi trường áp dụng cùng schema nguồn đã kiểm soát phiên bản.

### Spring Data Elasticsearch và quản lý schema

Spring Data Elasticsearch hỗ trợ annotation mapping trên entity, ví dụ `@Document`, `@Field` và API quản lý index. Tuy nhiên, tự động tạo mapping từ Java class không phải lúc nào cũng thể hiện đầy đủ analyzer, normalizer, nested, custom settings hay chiến lược alias production.

Trong hệ thống nhiều service:

- Chọn **một điểm chịu trách nhiệm tạo/migrate index**.
- Giữ schema trong file cấu hình hoặc migration có review và version.
- Ánh xạ Java field với kiểu Elasticsearch có chủ đích, đồng bộ quy ước tên JSON.
- Đọc/ghi qua alias logic khi yêu cầu chuyển schema mà không đổi code client.
- Nếu bật cơ chế tạo index tự động của framework, xác định rõ thời điểm, quyền và kết quả khi index đã tồn tại.

Ví dụ cấu hình ứng dụng:

```yaml
search:
  products:
    read-alias: catalog-products-read
    write-alias: catalog-products-write
```

Đây là thuộc tính cấu hình **do ứng dụng tự định nghĩa**, không phải khóa mặc định của Spring Boot. Ứng dụng tự binding các giá trị này vào service/repository tương ứng.

## 11. Những lỗi thường gặp khi tạo index

| Triệu chứng/lỗi | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| `resource_already_exists_exception` | Index đã tồn tại | Kiểm tra `HEAD`/`GET`, so schema đã có; không xóa index đang chứa dữ liệu chỉ để chạy lại script. |
| `invalid_index_name_exception` | Tên sai quy tắc: chữ hoa, ký tự không hợp lệ, prefix đặc biệt | Chọn tên chữ thường ổn định, ví dụ `catalog-products-v1`. |
| `mapper_parsing_exception` | JSON/mapping không hợp lệ, field type hoặc option không khớp | Kiểm tra đường dẫn settings/mappings và tên tham số; thử Create Index trên index lab mới. |
| `strict_dynamic_mapping_exception` | Document chứa field chưa khai báo dưới `dynamic: strict` | Sửa producer hoặc cập nhật schema có chủ đích. |
| `document_parsing_exception` | Giá trị document không parse được theo kiểu field | Kiểm tra kiểu JSON, định dạng date, số và dữ liệu nguồn. |
| Không tìm thấy văn bản có dấu/không dấu như mong đợi | Analyzer/tokenization chưa phù hợp | Dùng `_analyze`, so index-time và search-time analyzer. |
| Không sort/aggregate được `text` | Field thiếu keyword multi-field | Dùng `name.raw`/`keyword` phù hợp; reindex khi cần bổ sung giá trị cũ cho subfield mới. |
| Index yellow sau khi tạo | Replica chưa được phân bổ, thường do chỉ có một node | Kiểm tra `_cat/shards` và mục tiêu HA; không coi yellow là mất primary. |
| API ghi qua alias thất bại | Alias không có write index rõ ràng khi trỏ nhiều index | Dùng `is_write_index` và kiểm tra `GET /_alias/...`. |
| Đổi mapping nhưng search cũ vẫn không đúng | Document trước đó chưa có token/field mới | Reindex hoặc cập nhật dữ liệu để xây lại inverted index. |

Khi tạo index thất bại, hãy đọc **error type và reason** trong JSON phản hồi, không chỉ nhìn HTTP status. Nếu cần xác nhận cluster/index healthy, dùng:

```http
GET /_cluster/health/catalog-products-v1

GET /_cat/indices/catalog-products-v1?v

GET /_cat/shards/catalog-products-v1?v
```

Tài khoản cần có quyền tạo và quản lý index tương ứng. Trong hệ thống production, cấu hình quyền cho dịch vụ runtime thường khác tài khoản provisioning; hạn chế quyền create/delete index của ứng dụng khi không cần thiết. Cơ chế alias hay `dynamic=strict` không thay thế phân quyền.

## 12. Đưa schema vào quy trình phát triển và kiểm tra

Một bản định nghĩa index tốt không chỉ là JSON hợp lệ. Nó nên trả lời được những câu hỏi sau:

1. **Workload:** có bao nhiêu document, dung lượng tăng thế nào, tỷ lệ ghi/tìm kiếm, yêu cầu latency và availability ra sao?
2. **Shard:** số primary/replica dựa trên quy mô thật hay chỉ copy từ ví dụ khác? Có kế hoạch thay đổi khi dữ liệu lớn lên không?
3. **Field types:** field nào dùng full-text, field nào filter/sort/aggregation, field nào cần nested hoặc vector?
4. **Analysis:** analyzer/normalizer xử lý đúng dữ liệu tiếng Việt và SKU chưa? Có ví dụ đầu vào/đầu ra đã kiểm tra bằng `_analyze` không?
5. **Schema evolution:** ai được phép thêm field? Các thay đổi không tương thích sẽ tạo v2/reindex thế nào?
6. **Alias:** service chỉ biết logical alias hay đang hard-code index vật lý? Có write index xác định không?
7. **Durability:** replica, snapshot và phục hồi lỗi đã được thiết kế? Replica không phải backup.
8. **Observability:** đã đo refresh, search latency, shard size, số field và lỗi mapping/ingest chưa?

Ở môi trường phát triển, có thể thực hiện bài kiểm thử thủ công trước khi tích hợp:

- Tạo index mới với cấu hình dự định dùng.
- Gọi `GET /<index>/_mapping` và `GET /<index>/_settings` để xác nhận.
- Gửi document mẫu chuẩn và một document có field sai để kiểm tra `dynamic=strict`.
- Thử full-text match, exact term, range, sort, aggregation và nested query đúng case sử dụng.
- Thử refresh/search sau khi ghi, xem alias đọc/ghi.
- Thử kịch bản thêm field và chuyển index version trên dữ liệu mô phỏng.

Chỉ sau khi schema hoạt động ổn định mới nên cho pipeline ingest lớn ghi dữ liệu vào index thật.

## 13. Câu hỏi tự kiểm tra

1. Khi nào nên khai báo `number_of_shards` và `number_of_replicas` ngay từ Create Index API? Setting nào có thể thay đổi động?
2. Vì sao field `sku` nên là `keyword`, còn `name` thường là `text`? Khi nào cần `name.raw`?
3. Analyzer và normalizer khác nhau thế nào? Chúng được khai báo ở phần nào của Create Index API?
4. `dynamic: strict` có ngăn document thiếu trường `price_vnd` không? Có ngăn trường chưa khai báo không?
5. Vì sao mảng object `attributes` cần `nested` nếu query phải khớp cặp `key/value` trên cùng một phần tử?
6. Sau khi tạo index, ứng dụng muốn đổi `name` sang analyzer hoàn toàn khác. Có thể chỉ gọi Update Settings rồi mọi document cũ tự đổi token không?
7. Vì sao replica 1 có thể làm một index yellow trên cluster một node? Có nghĩa dữ liệu primary đã mất không?
8. Create Index API có thể khai báo alias đọc/ghi ngay từ đầu không? Tại sao cần `is_write_index` khi alias có nhiều đích?
9. Reindex dữ liệu từ v1 sang v2 có tự chuyển mappings/settings và những document mới phát sinh trong khi reindex chạy không?
10. Nếu bổ sung `dense_vector` cho semantic search, tại sao phải đồng bộ số chiều với model embedding và kiểm tra compatibility trước khi triển khai?

## 14. Tài liệu tham khảo

- [Create index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-create) — cấu trúc `settings`, `mappings` và `aliases` khi tạo index.
- [Index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules) — cấu hình shard, refresh và các settings liên quan.
- [Mapping](https://www.elastic.co/docs/manage-data/data-store/mapping) — kiểu field, dynamic mapping và cập nhật schema.
- [Analyzer](https://www.elastic.co/docs/manage-data/data-store/text-analysis/anatomy-of-an-analyzer) — thành phần tokenizer/filter và cơ chế phân tích văn bản.
- [Aliases](https://www.elastic.co/docs/manage-data/data-store/aliases) — read/write aliases và chuyển đích index.
- [Index templates](https://www.elastic.co/docs/manage-data/data-store/templates) — áp dụng cấu hình cho các index được tạo trong tương lai.
- [Reindex API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-reindex) — sao chép lại dữ liệu sang index có schema mới.

**Kết luận:** tạo index với `settings` và `mappings` tường minh giúp nhóm phát triển kiểm soát **cách dữ liệu được lưu, phân tích, lập chỉ mục và truy vấn** từ đầu. `settings` quyết định đặc tính vận hành; `mappings` quyết định ngữ nghĩa field; `aliases` tạo một hợp đồng tên ổn định cho ứng dụng. Khi cần thay đổi không tương thích, hãy tạo index version mới, nạp và đối soát dữ liệu, sau đó chuyển alias có kiểm soát. Đây là nền tảng đáng tin cậy cho full-text search, aggregation, vector search và tích hợp Elasticsearch trong Java/Spring Boot.

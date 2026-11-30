# Chẩn đoán query_shard_exception và kết quả tìm kiếm không như mong đợi

## 1. Mục tiêu và phạm vi

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, truy vấn Elasticsearch được phân phối đến các shard của những index, data stream hoặc alias được chỉ định. Mỗi shard thực thi phần truy vấn của mình, sau đó coordinating node hợp nhất kết quả và trả response. Vì vậy một lỗi khi search có thể bắt nguồn từ cú pháp Query DSL, mapping, dữ liệu, trạng thái shard, cấu hình index hoặc cách Elasticsearch phân tích và tính điểm.

Hai nhóm sự cố cần được phân biệt:

- **Truy vấn lỗi khi thực thi**: request trả lỗi như `query_shard_exception`, `search_phase_execution_exception` hoặc `all shards failed`. Có shard không thể chạy phần truy vấn được giao.
- **Truy vấn chạy nhưng kết quả sai kỳ vọng**: request thành công nhưng không có hit, thiếu document, thừa document, sort sai thứ tự, aggregation không đúng hoặc score không hợp lý.

`query_shard_exception` là dấu hiệu ở tầng shard, không phải nguyên nhân gốc duy nhất. Cần đọc `reason`, `caused_by`, `root_cause`, index và shard cụ thể. Ví dụ thường gặp là sort/aggregation trên field `text` khi fielddata chưa bật, truy vấn số trên field có kiểu không tương thích, dùng nested query sai path hoặc query được gửi đến nhiều index có mapping khác nhau.

Bài học sử dụng một index sản phẩm và một data stream log để minh họa. Người học sẽ đi từ response lỗi đến mapping, field capabilities, analyzer, query validation, explain và profile; sau đó sửa query hoặc thiết kế lại mapping có kiểm soát.

Sau bài học, người học có thể:

1. Phân biệt lỗi parse request, lỗi thực thi shard và kết quả hợp lệ nhưng không đúng kỳ vọng.
2. Đọc `failed_shards`, `root_cause`, `caused_by` và `_shards` trong response.
3. Kiểm tra index, data stream, alias, document count và trạng thái shard.
4. Dùng Field Capabilities API và Get Mapping API để phát hiện mapping mismatch.
5. Chọn đúng `term`, `match`, `range`, `nested`, sort và aggregation theo field type.
6. So sánh index analyzer với search analyzer bằng Analyze API.
7. Dùng Validate Query, Explain API và Profile API đúng mục đích.
8. Phân biệt query semantics, filter context, bool clauses và relevance scoring.
9. Xử lý mapping conflict giữa nhiều index mà không che giấu lỗi bằng tùy chọn lenient.
10. Viết runbook có thể tái hiện, xác minh và phòng ngừa sự cố search.

## 2. Hiểu đúng các loại lỗi search

### 2.1. Lỗi ở các giai đoạn khác nhau

Một search request đi qua nhiều giai đoạn:

```mermaid
flowchart TD
    A["Client gửi Search request"] --> B["Parse request và Query DSL"]
    B -->|Lỗi cú pháp| C["Parsing / validation error"]
    B -->|Hợp lệ| D["Resolve index, alias, data stream"]
    D --> E["Fan out đến shard copies"]
    E -->|Shard không chạy được query| F["query_shard_exception"]
    E -->|Shard unavailable / timeout| G["Shard failure hoặc timeout"]
    E -->|Thực thi thành công| H["Collect hits và aggregations"]
    H --> I["Reduce, sort, score và response"]
    I --> J["Kết quả hợp lệ nhưng có thể sai kỳ vọng"]
```

Không phải mọi lỗi search đều là `query_shard_exception`:

| Dấu hiệu | Ý nghĩa | Bước đầu tiên |
| --- | --- | --- |
| `parsing_exception` | Request body hoặc Query DSL không đúng cấu trúc/cú pháp | Kiểm tra JSON và vị trí query/aggregation. |
| `query_shard_exception` | Một shard không thể tạo hoặc thực thi query | Đọc `reason`, `caused_by`, field và shard. |
| `search_phase_execution_exception` | Search phase thất bại; có thể bọc lỗi shard bên trong | Đọc `root_cause` và `failed_shards`. |
| `all shards failed` | Không shard nào trong tập shard được hỏi trả kết quả thành công | Xác định lỗi chung trong query/mapping hoặc shard availability. |
| `index_not_found_exception` | Index, alias hoặc data stream đích không tồn tại | Xác nhận target và ingestion destination. |
| `illegal_argument_exception` | Tham số hoặc cấu hình không hợp lệ trong ngữ cảnh request | Đọc thông báo chi tiết và kiểm tra field/query option. |
| HTTP 200 với `_shards.failed > 0` | Request có thể đã trả kết quả một phần | Không coi response là kết quả đầy đủ; kiểm tra shard failures. |
| HTTP 200, không có hits | Query hợp lệ nhưng không document nào match, hoặc target/range/field sai | Kiểm tra target, count, mapping, field values và query semantics. |

### 2.2. `query_shard_exception` và `all shards failed`

`query_shard_exception` mô tả lỗi khi shard không thể thực thi phần query. Một số trường hợp phổ biến:

- Sort hoặc terms aggregation trên field `text` không có fielddata.
- Metric aggregation trên field `text` thay vì numeric.
- Range query truyền giá trị không thể chuyển đổi sang kiểu field.
- Query sử dụng nested path không tồn tại hoặc field không được map là `nested`.
- Một index trong wildcard/alias có mapping không tương thích với các index còn lại.
- Một thao tác aggregation đặt sai context, ví dụ `reverse_nested` không nằm trong `nested` aggregation.

`all shards failed` là thông báo tổng quát rằng không shard nào trong request thực hiện thành công. Nguyên nhân có thể là query không tương thích với mapping, shard không active, recovery lỗi hoặc tài nguyên không đủ. Không nên chỉ nhìn chuỗi `all shards failed` rồi kết luận cluster hỏng.

Response search có thể chứa:

- `_shards.total`, `_shards.successful`, `_shards.skipped`, `_shards.failed`.
- `_shards.failures[]`: index, shard, node và `reason`.
- `error.type`, `error.reason`, `error.root_cause[]`.
- `caused_by`: exception cấp thấp hơn giải thích nguyên nhân trực tiếp.

Ví dụ response rút gọn:

```json
{
  "error": {
    "type": "search_phase_execution_exception",
    "reason": "all shards failed",
    "root_cause": [
      {
        "type": "query_shard_exception",
        "reason": "Fielddata is disabled on [product_name]",
        "index": "products-000001",
        "shard": "0"
      }
    ]
  },
  "status": 400
}
```

Đây là ví dụ minh họa cấu trúc, không phải response cố định cho mọi version. Thông điệp cụ thể và exception wrapper phụ thuộc thao tác, shard và phiên bản.

### 2.3. Partial results không đồng nghĩa với query đúng

Search API mặc định cho phép trả partial results khi shard request timeout hoặc shard failure. Khi `allow_partial_search_results=true`, response có thể chứa hit từ các shard thành công cùng danh sách shard lỗi. Khi đặt `false`, request trả lỗi nếu có shard failure.

Có thể chủ động yêu cầu kết quả đầy đủ trong quá trình kiểm tra:

```http
GET /products/_search?allow_partial_search_results=false
{
  "query": {
    "match_all": {}
  }
}
```

Đây là cách phát hiện sớm shard failure trong một request kiểm tra. Nó không sửa mapping, không phục hồi shard và không làm query tương thích hơn. Trong production, lựa chọn này phụ thuộc yêu cầu của ứng dụng: hệ thống có chấp nhận kết quả một phần hay phải fail rõ ràng.

Nếu cần điều tra sâu, có thể gửi `error_trace=true` để xem stack trace:

```http
GET /products/_search?error_trace=true
{
  "query": {
    "match_all": {}
  }
}
```

Chỉ bật stack trace khi cần debug và bảo vệ response/log vì chúng có thể tiết lộ tên class, node hoặc thông tin nội bộ. Không dùng `error_trace` như một biện pháp sửa lỗi.

## 3. Quy trình khoanh vùng trước khi sửa query

### 3.1. Thu thập request và response nguyên bản

Khi gặp sự cố từ ứng dụng hoặc Kibana:

1. Lấy request body thực tế mà client đã gửi, không chỉ bản query được viết trong source code.
2. Ghi lại target index/data stream/alias, query parameters, routing và thời điểm chạy.
3. Lưu HTTP status, response body, `_shards` và toàn bộ `failed_shards`.
4. Ghi version Elasticsearch, môi trường và user/role thực hiện query.
5. Nếu request đến từ Kibana, dùng **Inspect → Request** để sao chép request thực tế.

Không sửa query ngay khi chưa lưu request gốc. Nếu thay nhiều điều kiện cùng lúc, sẽ khó xác định nguyên nhân nào thực sự gây lỗi.

### 3.2. Xác nhận target tồn tại

Kiểm tra index, alias hoặc data stream có tồn tại và request có trỏ đúng nơi chứa dữ liệu:

```http
HEAD /products
GET /_resolve/index/products*
GET /_cat/indices/products*?v=true
GET /_data_stream
GET /_cat/aliases?v=true
```

Nếu target không tồn tại, kiểm tra typo, wildcard, alias filter, data stream name và nơi pipeline/ingest ghi document. `ignore_unavailable=true` có thể bỏ qua target không tồn tại nhưng cũng có thể che giấu lỗi cấu hình target; không dùng để kết luận dữ liệu đầy đủ.

### 3.3. Xác nhận dữ liệu có tồn tại

Không có hit có thể đơn giản là index rỗng hoặc document được ghi vào index khác:

```http
GET /products/_count

GET /products/_search
{
  "size": 5,
  "sort": [
    {
      "_doc": "asc"
    }
  ],
  "query": {
    "match_all": {}
  }
}
```

Nếu count bằng 0, kiểm tra ingestion, write alias, data stream, pipeline failure và thời điểm dữ liệu được gửi. Nếu count lớn hơn 0 nhưng query trả rỗng, tiếp tục kiểm tra field và điều kiện lọc.

### 3.4. Kiểm tra trạng thái shard

```http
GET /_cluster/health?level=indices
GET /_cat/shards/products?v=true&h=index,shard,prirep,state,node,unassigned.reason
GET /_cluster/pending_tasks
```

Primary shard không active có thể làm search không thực hiện được trên shard đó. Nếu shard `UNASSIGNED`, `INITIALIZING` hoặc recovery thất bại, cần xử lý cluster/shard state riêng. Dùng Allocation Explain khi cần tìm lý do unassigned:

```http
GET /_cluster/allocation/explain
{
  "index": "products",
  "shard": 0,
  "primary": true
}
```

Query mapping đúng vẫn không thể trả đủ kết quả nếu shard không khả dụng. Ngược lại, cluster green không bảo đảm query có semantics đúng.

### 3.5. Kiểm tra log và tài nguyên khi lỗi không ổn định

Nếu query chỉ lỗi ngắt quãng hoặc một số shard thất bại:

- Kiểm tra Elasticsearch logs tại node thực thi shard.
- Kiểm tra heap pressure, circuit breaker, CPU, disk và thread pool rejections.
- So sánh lỗi theo index, shard, node và thời điểm.
- Kiểm tra recovery, relocation hoặc node restart cùng thời điểm.
- Kiểm tra timeout của client, coordinating node và shard request.

Không tăng timeout hoặc giới hạn tài nguyên trước khi xác định bottleneck. Timeout dài hơn có thể chỉ kéo dài request đang lỗi và tăng tải.

## 4. Kiểm tra mapping và field capabilities

### 4.1. Đọc mapping của field

```http
GET /products/_mapping
GET /products/_mapping/field/product_name
GET /products/_mapping/field/price
```

Mapping cho biết field là `text`, `keyword`, numeric, date, object, nested, geo hoặc kiểu dữ liệu khác. Query phải tương thích với mapping thực tế, không chỉ với kiểu dữ liệu trong DTO hoặc JSON gửi từ ứng dụng.

Ví dụ:

| Kiểu field | Dùng phổ biến | Query/operation thường dùng |
| --- | --- | --- |
| `text` | Full-text search | `match`, `match_phrase`, `multi_match` |
| `keyword` | Exact match, filter, sort, terms aggregation | `term`, `terms`, `sort`, `terms` aggregation |
| `long`, `integer`, `double`, `scaled_float` | Số và metric | `term`, `range`, `sum`, `avg`, `stats` |
| `date` | Timestamp và khoảng thời gian | `range`, date histogram, sort |
| `boolean` | Cờ đúng/sai | `term`, filter |
| `object` | JSON object thông thường | Query theo subfield; không bảo toàn quan hệ giữa các phần tử array object |
| `nested` | Mảng object cần giữ quan hệ giữa các field cùng phần tử | `nested` query/aggregation |
| `ip`, `geo_point`, `geo_shape` | Địa chỉ IP và dữ liệu không gian | Query chuyên biệt theo kiểu |

### 4.2. Dùng Field Capabilities API khi target nhiều index

Một alias, wildcard hoặc data stream có thể bao gồm backing indices được tạo ở những thời điểm khác nhau. Một field cùng tên có thể có mapping khác nhau giữa các index. Dùng Field Capabilities API:

```http
GET /products-*/_field_caps?fields=product_name,price,created_at
GET /logs-app-*/_field_caps?fields=host.name,event.duration,@timestamp
```

Đọc:

- Các type family xuất hiện cho cùng một field.
- `searchable`: field có thể dùng để search trên index tương ứng hay không.
- `aggregatable`: field có thể dùng cho aggregation trên index tương ứng hay không.
- `indices`: danh sách index có type family cụ thể khi có xung đột.

Nếu `price` là `long` ở index cũ nhưng `keyword` ở index mới, một query trên wildcard có thể không thực hiện được thống nhất. Sửa ở template cho dữ liệu mới không tự thay mapping của index cũ.

### 4.3. Không thể đổi tùy ý field type đã tồn tại

Elasticsearch không cho đổi trực tiếp field type của field đã được map, ngoại trừ một số mapping parameters được hỗ trợ. Ví dụ không thể biến `text` thành `keyword` hoặc `keyword` thành `long` bằng một lệnh update mapping đơn giản.

Quy trình thường dùng:

1. Xác định type đúng và dữ liệu nào không hợp lệ.
2. Tạo index mới với mapping đúng.
3. Chuẩn hóa dữ liệu nếu cần.
4. Reindex dữ liệu sang index mới.
5. Kiểm tra count, sample documents, query và aggregation.
6. Chuyển alias/write alias hoặc data stream theo kế hoạch migration.

Với data stream, cần dùng quy trình thay đổi mapping/backing indices phù hợp. Không chỉnh sửa trực tiếp backing index hoặc xóa index cũ chỉ để làm biến mất exception.

### 4.4. Multi-fields và giới hạn keyword

Một field có thể được index đồng thời theo nhiều cách:

```json
{
  "mappings": {
    "properties": {
      "product_name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      }
    }
  }
}
```

`product_name` dùng cho full-text search; `product_name.keyword` dùng cho exact match, sorting và aggregation. Với chuỗi vượt `ignore_above`, giá trị có thể không được index vào subfield keyword, nên sort/aggregation có thể thiếu giá trị dù `_source` vẫn chứa chuỗi.

Nếu thêm multi-field sau khi đã có document, các document cũ không tự có giá trị trong multi-field mới. Cần update-by-query hoặc reindex để backfill nếu use case yêu cầu.

## 5. Những lỗi Query DSL thường gây query_shard_exception

### 5.1. Sort hoặc aggregation trên field text

Field `text` được thiết kế để phân tích full-text. Nó không phù hợp với exact-value sort hoặc terms aggregation theo mặc định. Ví dụ sau có thể gây `all shards failed` với nguyên nhân `Fielddata is disabled`:

```http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "products_by_name": {
      "terms": {
        "field": "product_name"
      }
    }
  }
}
```

Nếu mapping có multi-field, dùng `product_name.keyword`:

```http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "products_by_name": {
      "terms": {
        "field": "product_name.keyword",
        "size": 20
      }
    }
  }
}

GET /products/_search
{
  "sort": [
    {
      "product_name.keyword": {
        "order": "asc"
      }
    }
  ]
}
```

Không bật `fielddata: true` trên field text chỉ để làm query chạy được nếu chưa đánh giá bộ nhớ. Fielddata có thể tiêu thụ nhiều heap. Với sort/aggregation theo giá trị đầy đủ, multi-field `keyword` thường là thiết kế phù hợp.

### 5.2. Metric aggregation trên field không phải numeric

`sum`, `avg`, `min`, `max` và `stats` cần field numeric phù hợp. Nếu `price` được map thành `text` hoặc `keyword`, aggregation có thể thất bại hoặc không cho kết quả số như mong đợi.

Kiểm tra mapping và dữ liệu trước:

```http
GET /products/_mapping/field/price
GET /products/_field_caps?fields=price
GET /products/_search
{
  "size": 5,
  "_source": [
    "price"
  ],
  "query": {
    "exists": {
      "field": "price"
    }
  }
}
```

Nếu dữ liệu là giá trị số, mapping nên dùng kiểu numeric phù hợp như `long` hoặc `scaled_float`. Nếu nguồn gửi số dưới dạng chuỗi, chuẩn hóa ở ingest/application và kiểm tra document lỗi. Script chuyển chuỗi thành số tại query time có thể dùng cho điều tra tạm thời, nhưng thường tốn chi phí và không thay thế mapping đúng.

### 5.3. Query giá trị không tương thích với field type

Ví dụ `price` được map là `long` nhưng query gửi chuỗi không phải số:

```http
GET /products/_search
{
  "query": {
    "range": {
      "price": {
        "gte": "not-a-number"
      }
    }
  }
}
```

Query có thể thất bại khi shard chuyển giá trị thành kiểu numeric. Sửa giá trị theo type, không dựa vào `lenient` để che lỗi dữ liệu. Với field numeric, gửi JSON number:

```http
GET /products/_search
{
  "query": {
    "range": {
      "price": {
        "gte": 100,
        "lt": 500
      }
    }
  }
}
```

### 5.4. Nhầm object với nested

Array of objects được map là `object` có thể làm mất quan hệ giữa các field của từng phần tử khi index. Nếu cần đảm bảo các điều kiện cùng khớp trên một phần tử, mapping phải là `nested` và query phải dùng `nested` context.

Ví dụ mapping:

```json
{
  "mappings": {
    "properties": {
      "items": {
        "type": "nested",
        "properties": {
          "sku": {
            "type": "keyword"
          },
          "quantity": {
            "type": "integer"
          }
        }
      }
    }
  }
}
```

Query đúng:

```http
GET /orders/_search
{
  "query": {
    "nested": {
      "path": "items",
      "query": {
        "bool": {
          "filter": [
            {
              "term": {
                "items.sku": "SKU-100"
              }
            },
            {
              "range": {
                "items.quantity": {
                  "gte": 2
                }
              }
            }
          ]
        }
      }
    }
  }
}
```

Nếu field không được map là nested mà query dùng nested path, Elasticsearch có thể báo lỗi nested path không tồn tại. Nếu mapping là nested mà query bỏ nested context, kết quả có thể không match như mong đợi. Kiểm tra mapping trước khi sửa query.

### 5.5. Range query trên date và time zone

Kiểm tra mapping date và format:

```http
GET /logs-app-*/_mapping/field/@timestamp
GET /logs-app-*/_field_caps?fields=@timestamp
```

Range query nên dùng timestamp ISO-8601 có timezone rõ ràng:

```http
GET /logs-app-*/_search
{
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-11-28T00:00:00Z",
        "lt": "2026-11-29T00:00:00Z"
      }
    }
  }
}
```

Dùng `lt` mốc đầu ngày kế tiếp thường tránh nhầm lẫn về phần milliseconds ở cuối ngày. Nếu dùng ngày không có timezone, kiểm tra timezone của ứng dụng, Kibana data view và query. Elasticsearch lưu date dưới dạng epoch value; hiển thị khác nhau có thể do timezone, không nhất thiết do dữ liệu bị sai.

Với date math như `now-7d/d`, cần kiểm tra thời điểm request và timezone được áp dụng. Khi so sánh với biểu đồ Kibana, kiểm tra time picker, time field của data view và filter bổ sung.

### 5.6. Mapping conflict giữa nhiều index

Giả sử `events-000001` map `event.duration` là `long` nhưng `events-000002` map cùng field thành `keyword`. Search một index có thể chạy, trong khi search wildcard có thể lỗi hoặc bỏ qua một phần dữ liệu tùy operation.

```http
GET /events-*/_field_caps?fields=event.duration
GET /events-*/_mapping/field/event.duration
```

Không chỉ nhìn mapping của index mới nhất. Kiểm tra tất cả backing indices được alias/data stream/wildcard mở rộng. Chuẩn hóa template cho index mới, rồi lập kế hoạch reindex hoặc chuyển alias để xử lý index cũ.

## 6. Query hợp lệ nhưng trả kết quả không đúng

### 6.1. Dùng term query cho text

`term` query tìm term chính xác đã được index, không phân tích query text. Vì vậy tìm cụm chữ trên field `text` bằng `term` có thể trả rỗng dù từ đó xuất hiện trong câu.

Không phù hợp:

```http
GET /products/_search
{
  "query": {
    "term": {
      "product_name": "Wireless Keyboard"
    }
  }
}
```

Với full-text, dùng `match`:

```http
GET /products/_search
{
  "query": {
    "match": {
      "product_name": "Wireless Keyboard"
    }
  }
}
```

Với exact match trên subfield keyword, dùng `term`:

```http
GET /products/_search
{
  "query": {
    "term": {
      "product_name.keyword": "Wireless Keyboard"
    }
  }
}
```

### 6.2. Hiểu operator và minimum_should_match

`match` mặc định dùng operator OR: chỉ cần một query token match là document có thể xuất hiện. Nếu yêu cầu tất cả token phải match, đặt operator AND:

```http
GET /products/_search
{
  "query": {
    "match": {
      "description": {
        "query": "wireless mechanical keyboard",
        "operator": "and"
      }
    }
  }
}
```

Trong bool query, default của `minimum_should_match` phụ thuộc có `must` hoặc `filter` hay không. Nếu bool có `should` và không có `must`/`filter`, mặc định cần ít nhất một should clause. Nếu đã có must hoặc filter, should có thể chỉ đóng vai trò tăng score và không bắt buộc match. Khi nghiệp vụ yêu cầu điều kiện rõ ràng, đặt `minimum_should_match` tường minh.

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "published"
          }
        }
      ],
      "should": [
        {
          "match": {
            "description": "wireless"
          }
        },
        {
          "match": {
            "description": "mechanical"
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

### 6.3. Query vào sai field

Một document có thể chứa từ cần tìm ở field khác với field query đang dùng. Dùng Explain API để xác định query có thật sự tìm đúng field hay không. Với multi-field search, kiểm tra `multi_match` fields, wildcard fields và mapping:

```http
GET /products/_search
{
  "query": {
    "multi_match": {
      "query": "wireless keyboard",
      "fields": [
        "product_name^3",
        "description"
      ],
      "type": "best_fields"
    }
  }
}
```

Boost `^3` chỉ ảnh hưởng score khi field match; nó không làm field trở nên searchable nếu mapping/analyzer không có token phù hợp.

### 6.4. Filter context và score

`filter` dùng để giới hạn document mà không tính relevance score. `must` và `should` trong query context có thể đóng góp score. Nếu kết quả có đúng document nhưng thứ tự không như kỳ vọng, kiểm tra query đang dùng filter hay query context, boost và sort.

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "published"
          }
        },
        {
          "range": {
            "price": {
              "lte": 500
            }
          }
        }
      ],
      "must": [
        {
          "match": {
            "description": "wireless keyboard"
          }
        }
      ]
    }
  }
}
```

### 6.5. Sort theo score hay field

Nếu request đặt sort theo `created_at`, Elasticsearch sẽ sắp theo timestamp; `_score` không còn là tiêu chí sort chính. Nếu muốn score trước và timestamp làm tie-breaker, chỉ định cả hai:

```http
GET /products/_search
{
  "query": {
    "match": {
      "description": "wireless keyboard"
    }
  },
  "sort": [
    {
      "_score": "desc"
    },
    {
      "created_at": "desc"
    }
  ]
}
```

Nếu chỉ cần kết quả mới nhất, dùng sort trên date và không diễn giải thứ tự như relevance ranking.

## 7. Chẩn đoán analyzer và token mismatch

### 7.1. Index analyzer và search analyzer

Với field `text`, Elasticsearch phân tích nội dung lúc index và phân tích query text lúc search. Nếu hai luồng tạo token khác nhau, document có thể không match dù `_source` chứa từ người dùng tìm.

Kiểm tra analyzer gắn với field:

```http
GET /products/_mapping/field/product_name
```

Chạy Analyze API với field cụ thể:

```http
POST /products/_analyze
{
  "field": "product_name",
  "text": "Wireless KEYBOARDs"
}
```

Có thể kiểm tra analyzer chỉ định:

```http
POST /products/_analyze
{
  "analyzer": "standard",
  "text": "Wireless KEYBOARDs"
}
```

So sánh token, position và offset. Kiểm tra lowercase, stemming, stop words, synonym filters, tokenizer và `search_analyzer`. Một analyzer có thể bỏ stop word hoặc chuẩn hóa từ về dạng gốc; query override analyzer khác có thể tạo token không trùng với token đã index.

### 7.2. Kiểm tra synonym và phrase

Nếu synonym không áp dụng, kiểm tra synonym set/analyzer đã gắn đúng field và synonym được nạp ở thời điểm thích hợp. Nếu `match_phrase` không trả kết quả, xem token positions và thứ tự từ sau analysis; phrase query cần vị trí token tương thích.

```http
POST /products/_analyze
{
  "field": "description",
  "text": "wireless keyboard"
}

GET /products/_search
{
  "query": {
    "match_phrase": {
      "description": {
        "query": "wireless keyboard",
        "slop": 0
      }
    }
  }
}
```

Nếu cần cho phép khoảng cách giữa các từ, điều chỉnh `slop` theo nghiệp vụ. Không tăng slop tùy tiện vì có thể làm kết quả rộng hơn.

### 7.3. Kiểm tra keyword normalization

Field `keyword` thường không tokenize thành nhiều term. Tuy nhiên mapping có thể dùng normalizer để lowercase hoặc chuẩn hóa chuỗi. `term` query phải khớp giá trị đã index sau normalization. Dùng Analyze API với normalizer nếu cần xác nhận cách chuẩn hóa.

## 8. Validate, Explain và Profile query

### 8.1. Validate Query API

Validate API kiểm tra query có hợp lệ với target index hay không. Tham số `rewrite=true` hiển thị query được rewrite thành dạng Lucene:

```http
GET /products/_validate/query?rewrite=true&explain=true
{
  "query": {
    "match": {
      "product_name": {
        "query": "wireless keyboard",
        "operator": "and"
      }
    }
  }
}
```

API này hữu ích để phát hiện query rewrite hoặc lỗi cấu trúc trước khi chạy search đầy đủ. Query validate thành công không đảm bảo document tồn tại, có token phù hợp hoặc score/rank như kỳ vọng.

### 8.2. Explain API cho một document

Khi biết `_id` của document đáng lẽ phải match hoặc đang xếp hạng sai, dùng Explain API với cùng query:

```http
GET /products/_explain/product-1001
{
  "query": {
    "match": {
      "product_name": "wireless keyboard"
    }
  }
}
```

Đọc:

- `matched`: document có match hay không.
- `description`: lý do tổng quát.
- `details`: các clause/term đóng góp hoặc không đóng góp vào score.
- `value`: score hoặc giá trị trung gian.

Nếu `matched=false` và `No matching clauses`, kiểm tra tokenization, field đang search, analyzer và nội dung document. Nếu `matched=true` nhưng score thấp, xem term frequency, inverse document frequency, field length và boost.

### 8.3. Profile API cho thời gian thực thi

Profile API cung cấp timing chi tiết cho các thành phần query trên từng shard:

```http
GET /products/_search
{
  "profile": true,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": "wireless keyboard"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "published"
          }
        }
      ]
    }
  }
}
```

Profile là công cụ debug, tạo overhead đáng kể và response rất dài. Nó không đo toàn bộ network latency, thời gian chờ trong queue hoặc thời gian coordinating node merge shard responses. Dùng để so sánh thành phần thực thi, không dùng làm số đo latency production cuối cùng.

### 8.4. Explain và Profile giải quyết hai câu hỏi khác nhau

| Công cụ | Câu hỏi trả lời | Không dùng để |
| --- | --- | --- |
| Validate Query | Query có hợp lệ/rewrite thành gì? | Chứng minh có document match. |
| Explain | Vì sao một document match hoặc không match, score được tính thế nào? | Đo latency tổng thể của hệ thống. |
| Profile | Thành phần query nào tiêu tốn thời gian trên shard? | Đo network/queue/coordinator latency đầy đủ. |
| `_field_caps` | Field type và capabilities có thống nhất giữa index không? | Kiểm tra giá trị thực tế trong mọi document. |
| `_analyze` | Text được biến thành token nào? | Kiểm tra dữ liệu đã được index vào đúng field hay chưa. |

## 9. Kiểm tra dữ liệu và ingestion khi không có hit

### 9.1. Field có tồn tại và có value không?

Field có trong mapping không có nghĩa document nào cũng có value. Dùng exists query:

```http
GET /products/_count
{
  "query": {
    "exists": {
      "field": "product_name"
    }
  }
}
```

Nếu field tồn tại trong mapping nhưng không có document chứa value, kiểm tra ingestion pipeline, field rename, null handling, dynamic templates và nguồn gửi dữ liệu.

### 9.2. Kiểm tra giá trị thực tế

Với keyword field, dùng terms aggregation để xem các giá trị phổ biến; với numeric field, dùng stats:

```http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "top_status": {
      "terms": {
        "field": "status",
        "size": 20
      }
    },
    "price_stats": {
      "stats": {
        "field": "price"
      }
    }
  }
}
```

Nếu aggregation lỗi, kiểm tra type và `aggregatable` trước. Không dùng aggregation trên field chưa phù hợp chỉ để kiểm tra dữ liệu.

### 9.3. Kiểm tra document mới nhất và time range

Với log/time-series, query có thể rỗng vì time picker hoặc range không chứa dữ liệu mới nhất:

```http
GET /logs-app-*/_search
{
  "size": 1,
  "sort": [
    {
      "@timestamp": "desc"
    }
  ],
  "_source": [
    "@timestamp",
    "message",
    "service.name"
  ],
  "query": {
    "match_all": {}
  }
}
```

So sánh timestamp mới nhất với khoảng thời gian người dùng đang chọn. Kiểm tra timezone, time field của Kibana data view và dữ liệu đến trễ.

### 9.4. Kiểm tra ingestion pipeline và dynamic mapping

Nếu field type bị suy luận sai, document đầu tiên có thể khiến dynamic mapping chọn kiểu không phù hợp. Kiểm tra mapping của backing indices, component/index templates và dữ liệu raw trước ingest.

Khi cần điều tra pipeline:

```http
GET /_ingest/pipeline
GET /_index_template
```

Trong môi trường lab hoặc với fixture đã làm sạch, dùng ingest simulate để xem document sau từng processor. Không gửi payload chứa secret/PII thật vào log hoặc công cụ chia sẻ ngoài chính sách dữ liệu.

## 10. Relevance và thứ tự kết quả

### 10.1. Tách lỗi match khỏi lỗi ranking

Nếu document không xuất hiện, hãy kiểm tra:

- Target index và shard có được search không.
- Query đang tìm đúng field không.
- Field có được index/searchable không.
- Analyzer có tạo token phù hợp không.
- Bool clauses, filter và `minimum_should_match` có loại document không.

Nếu document xuất hiện nhưng thứ tự sai, kiểm tra:

- Sort field có ghi đè relevance score không.
- Field/query boost có đúng không.
- Query có dùng `must`, `should`, `filter` đúng mục đích không.
- Có tie-breaker ổn định cho cùng score không.
- Document length và term frequency có làm score thay đổi không.

### 10.2. Dùng explain để hiểu score

BM25 score có thể chịu ảnh hưởng bởi boost, độ hiếm term (IDF), tần suất term (TF) và độ dài field. Không nên so sánh score tuyệt đối giữa những query khác nhau như thể chúng là xác suất.

Chạy Explain API cho document xếp hạng cao/thấp bất thường và so sánh `details`. Nếu một term không xuất hiện trong breakdown, có thể query không search field hoặc term đó không có trong index sau analysis.

### 10.3. Khi nào dùng dfs_query_then_fetch?

Mặc định `query_then_fetch` tính scoring dựa trên term/document frequency cục bộ của shard. `dfs_query_then_fetch` thu thập thống kê term toàn cục trước khi tính score, có thể giúp kết quả score nhất quán hơn giữa các shard nhưng tốn thêm một lượt giao tiếp.

Chỉ thử `dfs_query_then_fetch` khi đã xác định ranking bị ảnh hưởng bởi phân bố term khác nhau giữa shards. Nó không sửa analyzer mismatch, field sai, mapping conflict hoặc query logic.

## 11. Thực hành: tái hiện và sửa query_shard_exception

Lab dùng index riêng, không đụng vào dữ liệu nghiệp vụ. Các query lỗi được tạo có chủ đích để quan sát response; sau đó sửa bằng cách chọn đúng field/query hoặc xác nhận mapping.

### 11.1. Tạo index và mapping

```http
PUT /query-debug-lab-006
{
  "mappings": {
    "properties": {
      "product_name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "standard"
      },
      "status": {
        "type": "keyword"
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "created_at": {
        "type": "date"
      },
      "items": {
        "type": "nested",
        "properties": {
          "sku": {
            "type": "keyword"
          },
          "quantity": {
            "type": "integer"
          }
        }
      }
    }
  }
}
```

Index hai document:

```http
PUT /query-debug-lab-006/_doc/p-1001
{
  "product_name": "Wireless Keyboard",
  "description": "Wireless mechanical keyboard with quiet switches",
  "status": "published",
  "price": 129.99,
  "created_at": "2026-11-28T10:00:00Z",
  "items": [
    {
      "sku": "SKU-100",
      "quantity": 3
    },
    {
      "sku": "SKU-200",
      "quantity": 1
    }
  ]
}

PUT /query-debug-lab-006/_doc/p-1002
{
  "product_name": "USB-C Hub",
  "description": "Compact adapter for laptop connectivity",
  "status": "draft",
  "price": 49.50,
  "created_at": "2026-11-27T08:30:00Z",
  "items": [
    {
      "sku": "SKU-300",
      "quantity": 2
    }
  ]
}

POST /query-debug-lab-006/_refresh
```

Xác nhận baseline:

```http
GET /query-debug-lab-006/_count
GET /query-debug-lab-006/_mapping
GET /query-debug-lab-006/_field_caps?fields=product_name,product_name.keyword,status,price,created_at,items.sku
```

### 11.2. Tái hiện lỗi aggregation trên text

Query lỗi có chủ đích:

```http
GET /query-debug-lab-006/_search
{
  "size": 0,
  "aggs": {
    "names": {
      "terms": {
        "field": "product_name"
      }
    }
  }
}
```

Đọc `error.root_cause` hoặc `failed_shards`. Nguyên nhân mong đợi là fielddata bị tắt cho field text. Sửa bằng subfield keyword:

```http
GET /query-debug-lab-006/_search
{
  "size": 0,
  "aggs": {
    "names": {
      "terms": {
        "field": "product_name.keyword",
        "size": 10
      }
    }
  }
}
```

Nếu document cũ không có value trong multi-field keyword, cần backfill/reindex. Trong lab mapping được tạo từ đầu nên cả hai document đều có subfield này.

### 11.3. Phân biệt term và match

Thử exact term trên text field:

```http
GET /query-debug-lab-006/_search
{
  "query": {
    "term": {
      "product_name": "Wireless Keyboard"
    }
  }
}
```

Kết quả có thể rỗng vì query term không phân tích chuỗi thành token giống analyzer. Thử match:

```http
GET /query-debug-lab-006/_search
{
  "query": {
    "match": {
      "product_name": "Wireless Keyboard"
    }
  }
}
```

Và exact match trên keyword:

```http
GET /query-debug-lab-006/_search
{
  "query": {
    "term": {
      "product_name.keyword": "Wireless Keyboard"
    }
  }
}
```

So sánh `hits.total` và document trả về để thấy khác biệt giữa full-text và exact-value search.

### 11.4. Kiểm tra numeric field

Thử range với chuỗi không phải số:

```http
GET /query-debug-lab-006/_search
{
  "query": {
    "range": {
      "price": {
        "gte": "expensive"
      }
    }
  }
}
```

Request có thể trả lỗi chuyển đổi giá trị ở shard. Sửa bằng numeric value:

```http
GET /query-debug-lab-006/_search
{
  "query": {
    "range": {
      "price": {
        "gte": 50,
        "lt": 150
      }
    }
  }
}
```

### 11.5. Query nested đúng path

Tìm document có một item vừa có SKU cụ thể vừa có quantity ít nhất 2:

```http
GET /query-debug-lab-006/_search
{
  "query": {
    "nested": {
      "path": "items",
      "query": {
        "bool": {
          "filter": [
            {
              "term": {
                "items.sku": "SKU-100"
              }
            },
            {
              "range": {
                "items.quantity": {
                  "gte": 2
                }
              }
            }
          ]
        }
      }
    }
  }
}
```

Sau đó thử thay path thành `line_items` để quan sát lỗi nested path. Đối chiếu path với mapping trước khi sửa.

### 11.6. Dùng Validate, Analyze và Explain

```http
GET /query-debug-lab-006/_validate/query?rewrite=true&explain=true
{
  "query": {
    "match": {
      "description": {
        "query": "wireless keyboard",
        "operator": "and"
      }
    }
  }
}

POST /query-debug-lab-006/_analyze
{
  "field": "description",
  "text": "Wireless mechanical keyboard"
}

GET /query-debug-lab-006/_explain/p-1001
{
  "query": {
    "match": {
      "description": "wireless keyboard"
    }
  }
}
```

Ghi lại query tokens, `matched`, `description` và score breakdown. Dùng cùng một query để so sánh các lần thử.

### 11.7. Tái hiện mapping conflict giữa nhiều index

Tạo hai index cùng tên field nhưng khác type:

```http
PUT /query-debug-events-000001
{
  "mappings": {
    "properties": {
      "event": {
        "properties": {
          "duration": {
            "type": "long"
          }
        }
      }
    }
  }
}

PUT /query-debug-events-000002
{
  "mappings": {
    "properties": {
      "event": {
        "properties": {
          "duration": {
            "type": "keyword"
          }
        }
      }
    }
  }
}

GET /query-debug-events-*/_field_caps?fields=event.duration
```

Field Capabilities API cho thấy type family khác nhau. Đây là tín hiệu phải chuẩn hóa template và migration; không thể sửa bằng cách đổi query cho mọi type trong mọi index.

### 11.8. Tiêu chí pass của lab

- Xác định được nguyên nhân của aggregation lỗi trên text.
- Phân biệt kết quả của term và match query.
- Sửa range query để giá trị tương thích với numeric mapping.
- Viết được nested query theo đúng path và field mapping.
- Dùng Analyze, Validate và Explain để xác minh kết quả.
- Phát hiện mapping conflict qua Field Capabilities API.
- Giải thích được vì sao đổi mapping của index cũ thường cần reindex.

## 12. Ma trận troubleshooting nhanh

| Triệu chứng/exception | Nguyên nhân thường gặp | Kiểm tra | Hướng xử lý |
| --- | --- | --- | --- |
| `all shards failed` | Query không tương thích với mapping, shard lỗi hoặc tài nguyên thiếu | `failed_shards`, `root_cause`, CAT Shards, logs | Xác định lỗi gốc ở từng shard; sửa query/mapping hoặc xử lý shard. |
| `Fielddata is disabled` | Sort/aggregation trên text | `_mapping`, `_field_caps` | Dùng multi-field keyword; chỉ bật fielddata sau khi đánh giá heap. |
| Metric aggregation lỗi | Dùng sum/avg trên text/keyword | Mapping và field capabilities | Dùng numeric mapping hoặc chuẩn hóa dữ liệu/reindex. |
| `failed to create query` / format error | Query value không tương thích field type | Query body, mapping, `caused_by` | Gửi đúng numeric/date/IP value; sửa source nếu dữ liệu sai. |
| Nested path error | Query path không tồn tại hoặc field không map nested | `_mapping` | Sửa nested path hoặc thiết kế mapping/reindex phù hợp. |
| Wildcard search lỗi nhưng từng index chạy | Mapping conflict giữa indices | `_field_caps` trên toàn bộ target | Chuẩn hóa templates và reindex index cũ. |
| `parsing_exception` | JSON/DSL sai cấu trúc | Request body và vị trí báo lỗi | Sửa cấu trúc query/aggregation trước khi kiểm tra dữ liệu. |
| `index_not_found_exception` | Target sai hoặc data ghi nơi khác | HEAD, Resolve Index, aliases, data streams | Sửa target hoặc ingestion destination. |
| HTTP 200 nhưng `_shards.failed > 0` | Partial results | `_shards.failures` | Không coi là đầy đủ; kiểm tra shard failure và chính sách partial results. |
| Không có hits | Index rỗng, field sai, query semantics hoặc time range | `_count`, `exists`, `_mapping`, `_analyze` | Khoanh vùng target → dữ liệu → field → query. |
| Term query trả rỗng trên text | Term query không analyze chuỗi | Mapping và Analyze API | Dùng match cho full-text hoặc keyword subfield cho exact match. |
| Thiếu document trong khoảng thời gian | Timezone, timestamp sai hoặc time picker | Mapping date, latest document, data view | Dùng range rõ timezone và xác nhận time field. |
| Sort đúng field nhưng thứ tự lạ | Field type sai hoặc sort đang ghi đè score | Mapping và request sort | Dùng keyword/numeric/date đúng type; khai báo `_score` nếu cần. |
| Kết quả có nhưng rank sai | Analyzer, boost, bool logic hoặc BM25 | Explain API, query body | Sửa field/boost/clauses; không so score giữa query khác nhau. |
| Query chậm | Query plan, nhiều shard, expensive clause hoặc queue pressure | Profile, logs, node stats | Tối ưu query và phân biệt execution time với queue/network. |
| `too_many_buckets_exception` | Aggregation sinh quá nhiều buckets | Aggregation tree và bucket limits | Giảm cardinality/size, dùng composite aggregation hoặc phân trang bucket. |
| `circuit_breaking_exception` | Request vượt memory breaker | Logs, heap, request size, aggregation | Giảm memory footprint, chia request và xử lý capacity. |

Không dùng `ignore_unavailable`, `lenient` hoặc partial results như cách sửa lâu dài. Chúng có thể hữu ích để chẩn đoán hoặc phục vụ use case có chủ đích, nhưng cũng có thể che giấu dữ liệu bị bỏ qua.

## 13. Runbook xử lý sự cố search

### 13.1. Khi nhận lỗi query_shard_exception

Thực hiện theo thứ tự:

1. **Bảo toàn request**: lấy request/response nguyên bản, target, thời gian, client và version.
2. **Đọc exception gốc**: xem `error.type`, `reason`, `root_cause`, `caused_by` và `failed_shards`.
3. **Xác minh target**: HEAD/Resolve Index, alias, data stream và wildcard expansion.
4. **Kiểm tra shard**: cluster health, CAT Shards, node logs và recovery.
5. **Kiểm tra mapping**: Get Mapping và Field Capabilities trên toàn bộ target.
6. **Cô lập query**: giảm query về `match_all`, sau đó thêm từng clause/aggregation/sort để tìm phần gây lỗi.
7. **Validate và Analyze**: kiểm tra query rewrite và tokenization.
8. **Sửa ở đúng lớp**: sửa query, chuẩn hóa dữ liệu, hoặc migration/reindex nếu mapping sai.
9. **Xác minh đủ shard**: chạy lại với `allow_partial_search_results=false` trong kiểm thử.
10. **Regression test**: kiểm tra các index/backing indices khác trong cùng alias/data stream.

### 13.2. Khi request thành công nhưng kết quả sai

1. Xác nhận target và document count.
2. Dùng exists query để xác nhận field có value.
3. Kiểm tra mapping và searchable/aggregatable.
4. Kiểm tra index/search analyzer bằng Analyze API.
5. Dùng Explain API với một document cụ thể.
6. Kiểm tra bool clauses, operator, minimum_should_match và filter.
7. Kiểm tra sort field, `_score`, date range và timezone.
8. Kiểm tra ingestion pipeline, field rename và data quality.
9. Dùng Profile API chỉ khi cần tìm bottleneck thực thi.
10. Lưu request đã sửa thành regression fixture.

### 13.3. Cách cô lập query bằng binary search

Với một query dài có nhiều clause, có thể thu hẹp nguyên nhân theo từng bước:

- Chạy `match_all` trên đúng target để xác nhận shard và target.
- Thêm query chính, chưa có aggregation/sort.
- Thêm từng filter hoặc must clause.
- Thêm should/minimum_should_match.
- Thêm sort.
- Thêm aggregation từng nhóm một.
- Cuối cùng thêm highlight, rescore, runtime fields hoặc script nếu có.

Nếu query lỗi ngay khi thêm một thành phần, so sánh field type và context của thành phần đó. Với nhiều aggregation, giữ lại một aggregation tại một thời điểm để tìm chính xác aggregation gây lỗi.

Không thay đổi mapping, index settings và query cùng lúc trong khi điều tra. Mỗi lần thay đổi nên có request trước/sau và kết quả xác minh riêng.

## 14. Checklist phòng ngừa và bài tập củng cố

### 14.1. Checklist trước khi phát hành query

**Target và shard**

1. Index/alias/data stream target có đúng không?
2. Wildcard có mở rộng đến index cũ hoặc index ngoài phạm vi không?
3. Các primary shards cần thiết có active không?
4. Ứng dụng có phát hiện `_shards.failed` và partial results không?

**Mapping và dữ liệu**

1. Field có mapping rõ ràng trước khi index dữ liệu production không?
2. Field type có thống nhất trên mọi backing index không?
3. Text/keyword, numeric/date và nested/object có được dùng đúng không?
4. Multi-fields có được backfill cho document cũ nếu cần không?
5. Ingestion pipeline có ghi đúng field và type không?

**Query semantics**

1. Dùng term cho exact value và match cho full-text đúng chưa?
2. Bool should/`minimum_should_match` có rõ ràng không?
3. Nested query có đúng path không?
4. Date range có timezone và upper bound phù hợp không?
5. Sort có đang ghi đè relevance score không?

**Quan sát và kiểm thử**

1. Có fixture cho dữ liệu thực tế và edge cases không?
2. Có kiểm tra Validate/Analyze/Explain cho truy vấn quan trọng không?
3. Có theo dõi shard failures, timeout và query latency không?
4. Profile có chỉ bật trong quá trình debug không?
5. Có regression test cho alias/data stream chứa nhiều generation không?

### 14.2. Bài tập củng cố

1. **Error taxonomy:** phân biệt parsing_exception, query_shard_exception, search_phase_execution_exception và all shards failed qua các response mẫu.
2. **Partial results:** chạy search với allow_partial_search_results true/false và giải thích khác biệt.
3. **Text aggregation:** tái hiện fielddata disabled rồi sửa bằng multi-field keyword.
4. **Numeric mismatch:** tạo range query sai type, đọc caused_by và sửa input.
5. **Mapping conflict:** tạo hai index có event.duration khác type, dùng _field_caps xác định index gây conflict.
6. **Analyzer:** so sánh token của index analyzer và search analyzer khi có lowercase/stemming/stop words.
7. **Nested:** tạo array object, so sánh mapping object với nested và viết query bảo toàn quan hệ giữa SKU/quantity.
8. **Bool semantics:** thử should cùng must/filter với và không có minimum_should_match.
9. **Explain:** tìm document không match và document score thấp; giải thích details.
10. **Profile:** so sánh query trước/sau khi thêm aggregation và xác định phần tiêu tốn thời gian.
11. **Date range:** tìm dữ liệu của một ngày theo UTC và timezone nghiệp vụ; giải thích chênh lệch.
12. **Runbook:** viết báo cáo sự cố gồm symptom, request, root cause, correction, verification và regression prevention.

**Tiêu chí hoàn thành:** người học đọc được nguyên nhân gốc trong shard failure, xác định được mapping/query mismatch, giải thích được kết quả không có hit hoặc sai thứ tự và dùng đúng Validate, Analyze, Explain, Profile để xác minh cách sửa.

## 15. Tài liệu tham khảo chính thức

- [Elastic — Troubleshoot searches](https://www.elastic.co/docs/troubleshoot/elasticsearch/troubleshooting-searches)
- [Elastic — Fix error: All shards failed](https://www.elastic.co/docs/troubleshoot/elasticsearch/all-shards-failed)
- [Elastic — Fix error: Failed to parse field](https://www.elastic.co/docs/troubleshoot/elasticsearch/failed-to-parse-field-of-type)
- [Elastic — Run a search API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search)
- [Elastic — Get field capabilities API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-field-caps)
- [Elastic — Mapping in Elasticsearch](https://www.elastic.co/docs/manage-data/data-store/mapping)
- [Elastic — Update field mappings API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-put-mapping)
- [Elastic — Index and search analysis](https://www.elastic.co/docs/manage-data/data-store/text-analysis/index-search-analysis)
- [Elastic — Troubleshoot search relevance](https://www.elastic.co/docs/troubleshoot/elasticsearch/troubleshooting-search-relevance)
- [Elastic — Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile)

Các response, exception type và API options có thể thay đổi theo version. Hãy xác nhận tài liệu của version Elasticsearch đang chạy và giữ lại response thực tế khi viết incident report. Một query chỉ được coi là đã sửa khi chạy thành công trên toàn bộ target mong muốn, không còn shard failure ngoài dự kiến và kết quả được xác minh với dữ liệu mẫu.

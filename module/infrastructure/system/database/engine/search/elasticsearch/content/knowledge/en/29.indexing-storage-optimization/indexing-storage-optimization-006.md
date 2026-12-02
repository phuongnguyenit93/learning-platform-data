# Lựa chọn field cần index, doc values và lưu _source

Một document Elasticsearch có thể chứa nhiều field, nhưng không phải field nào cũng cần tham gia tìm kiếm, lọc, sắp xếp, aggregation hoặc xử lý bằng script. Mỗi cấu trúc dữ liệu được tạo cho một field đều tiêu thụ dung lượng và làm tăng công việc khi index document. Nếu bật mọi khả năng cho mọi field, index có thể lớn hơn đáng kể mà không đem lại giá trị cho các truy vấn thực tế.

Thiết kế mapping tốt bắt đầu bằng cách xác định ứng dụng cần làm gì với từng field. Elasticsearch cung cấp ba cơ chế chính cần phân biệt:

- **`index`** tạo cấu trúc phục vụ truy vấn hiệu quả, thường là inverted index hoặc cấu trúc chuyên biệt theo kiểu dữ liệu.
- **`doc_values`** lưu giá trị theo dạng cột để truy cập theo document, phù hợp với sort, aggregation và script.
- **`_source`** giữ nội dung JSON được gửi khi index document để có thể lấy lại document, cập nhật hoặc reindex.

Ngoài ba cơ chế trên, mapping còn có `store` để lưu riêng một số field phục vụ fetch. `store` không thay thế inverted index, doc values hoặc `_source`.

## 1. Ba cách Elasticsearch lưu và truy cập dữ liệu

### 1.1. `index`: cấu trúc phục vụ tìm kiếm

Khi một field có `index: true`, Elasticsearch tạo cấu trúc dữ liệu để truy vấn field đó hiệu quả. Với `text` và `keyword`, inverted index ánh xạ term sang các document chứa term. Với số, ngày, boolean, IP và tọa độ, Elasticsearch dùng cấu trúc phù hợp với kiểu dữ liệu, chẳng hạn point structures cho các truy vấn theo khoảng.

Ví dụ, một field `status` kiểu `keyword` có thể được dùng trong truy vấn `term` để tìm nhanh các document có trạng thái `PAID`. Một field `description` kiểu `text` được phân tích thành token để hỗ trợ `match` và các truy vấn toàn văn.

Tham số `index` nhận `true` hoặc `false`, mặc định là `true` với hầu hết field có thể index. Khi đặt `index: false`, field không có cấu trúc tìm kiếm thông thường. Một số kiểu dữ liệu vẫn có thể được truy vấn bằng doc values nếu doc values được bật, nhưng thao tác này quét giá trị trên index và chậm hơn nhiều so với truy vấn qua cấu trúc index. Những field còn lại không thể truy vấn khi không index.

### 1.2. `doc_values`: cấu trúc cột cho sort và aggregation

Inverted index phù hợp với câu hỏi “term này xuất hiện trong document nào?”. Sort, aggregation và truy cập giá trị của một field theo từng document cần cách truy cập ngược lại: “document này có giá trị nào ở field này?”. `doc_values` giải quyết nhu cầu đó bằng cấu trúc cột được tạo khi index document và lưu trên đĩa.

Doc values thường được bật mặc định cho các field có hỗ trợ. Chúng phục vụ:

- Sắp xếp theo field, ví dụ sản phẩm giá thấp nhất trước.
- Aggregation, ví dụ đếm số đơn hàng theo trạng thái hoặc tính trung bình giá trị đơn.
- Truy cập giá trị field trong Painless script qua `doc['field']`.
- Một số cách truy vấn trên field chỉ có doc values, với chi phí cao hơn truy vấn thông thường.

Doc values không phải bản sao của toàn bộ JSON. Chúng lưu giá trị field theo dạng cột và có thể chuẩn hóa biểu diễn so với JSON gốc. Vì vậy, khi cần trả lại document đúng cấu trúc đầu vào, hãy dựa vào `_source`.

Hầu hết field có hỗ trợ doc values đều bật mặc định. `text` và `match_only_text` hỗ trợ doc values nhưng không bật mặc định. Nếu chắc chắn không cần sort, aggregation hoặc đọc field qua script, có thể đặt `doc_values: false` để giảm dung lượng. Khi tắt doc values, field vẫn có thể được tìm kiếm nếu `index` vẫn bật, nhưng sẽ không còn doc values cho các thao tác nói trên.

### 1.3. `_source`: nội dung JSON của document

`_source` là field metadata chứa body JSON gốc được gửi khi index document. Elasticsearch lưu `_source` mặc định để trả lại document trong Get/Search và hỗ trợ các thao tác cần đọc lại nội dung ban đầu.

`_source` không phải inverted index và bản thân nó không được dùng để tìm kiếm. Ví dụ, nếu `description` chỉ có trong `_source` mà không có cấu trúc index, Elasticsearch không thể thực hiện truy vấn `match` trên field đó.

`_source` rất quan trọng cho:

- Lấy lại document để ứng dụng hiển thị hoặc xử lý.
- API `update` và `update_by_query`, vì Elasticsearch cần đọc document hiện tại để áp dụng thay đổi.
- API `_reindex`, dùng nội dung nguồn để tạo document ở index đích.
- Một số luồng highlighting và khả năng kiểm tra dữ liệu đã index.
- Điều tra lỗi truy vấn bằng cách xem dữ liệu đầu vào thực tế.

Tắt `_source` có thể tiết kiệm dung lượng, nhưng làm mất nhiều khả năng vận hành. Chỉ cân nhắc khi đã xác định rõ các tính năng cần thiết không phụ thuộc vào source và có kế hoạch thay thế dữ liệu nguồn lâu dài.

### 1.4. So sánh nhanh

| Cơ chế | Câu hỏi mà cơ chế giải quyết | Tác vụ thường dùng | Chi phí cần cân nhắc |
|---|---|---|---|
| `index` | Document nào khớp term, khoảng hoặc điều kiện tìm kiếm? | Full-text, term, range, filter, geo query | Dung lượng index và công việc khi ingest |
| `doc_values` | Giá trị field của document là gì? | Sort, aggregation, script, một số truy vấn doc-value-only | Dung lượng cột và công việc khi ingest |
| `_source` | JSON document ban đầu là gì? | Fetch, update, reindex, debug | Dung lượng lưu source và chi phí đọc/giải nén |
| `store` | Giá trị field riêng lẻ nào cần fetch độc lập? | `stored_fields` | Dung lượng stored fields và thêm một cấu hình lưu |

Một field có thể đồng thời dùng nhiều cơ chế. Ví dụ, `price` có thể vừa được index để lọc theo khoảng, vừa có doc values để sort và aggregation, đồng thời xuất hiện trong `_source` để trả lại document.

## 2. Quyết định field nào cần index

Không nên quyết định chỉ dựa trên tên hoặc kiểu dữ liệu. Hãy xem mọi đường đi của field trong ứng dụng: truy vấn, filter, sort, aggregation, script, fetch và cập nhật.

### 2.1. Phân loại theo cách sử dụng

| Cách ứng dụng sử dụng field | Cấu hình thường phù hợp | Lý do |
|---|---|---|
| Full-text search | `text` với `index: true` | Analyzer tạo token và inverted index phục vụ tìm kiếm văn bản |
| Exact match, filter, facet | `keyword` với `index: true`, `doc_values: true` | Tìm chính xác nhanh, đồng thời hỗ trợ aggregation và sort |
| Range query trên số/ngày | Kiểu `integer`, `long`, `float`, `double`, `date`... với `index: true` | Cấu trúc index chuyên biệt hỗ trợ truy vấn khoảng |
| Sort hoặc aggregation thường xuyên | Kiểu dữ liệu phù hợp với `doc_values: true` | Truy cập theo cột hiệu quả |
| Chỉ thỉnh thoảng filter trên một field số hoặc keyword | Có thể cân nhắc `index: false`, giữ `doc_values: true` | Giảm cấu trúc index, đổi lại truy vấn doc-value-only chậm hơn |
| Chỉ hiển thị hoặc giữ lại để xử lý về sau | Giữ trong `_source`; không index nếu không cần tìm kiếm | Tránh tạo cấu trúc tìm kiếm không được sử dụng |
| Dùng trong script sort/aggregation | Giữ `doc_values: true` nếu field type hỗ trợ | Script có thể đọc giá trị qua `doc['field']` |
| Không tìm kiếm, không sort, không aggregation, không script | Có thể tắt `index` và `doc_values` nếu kiểu dữ liệu cho phép | Chỉ lưu giá trị trong source để fetch khi cần |

Hãy đánh giá tần suất và độ quan trọng của thao tác. Một field hiếm khi được lọc có thể phù hợp với doc-value-only. Nhưng một field nằm trong mọi truy vấn tìm kiếm, điều kiện phân quyền hoặc điều kiện lọc theo tenant cần cấu trúc index để duy trì latency ổn định.

### 2.2. Những field thường cần index

Các field sau thường cần index nếu chúng xuất hiện trong điều kiện tìm kiếm hoặc lọc:

- Tên, tiêu đề, mô tả và nội dung cần full-text search.
- ID nghiệp vụ, mã SKU, email, trạng thái, loại sự kiện cần exact match.
- Thời gian, giá, số lượng và điểm số dùng trong range query.
- Tenant ID hoặc owner ID nếu truy vấn thường xuyên lọc theo phạm vi dữ liệu.
- IP, vị trí địa lý hoặc bounding box nếu ứng dụng có truy vấn tương ứng.

Với field dùng để lọc dữ liệu theo tenant hoặc quyền truy cập, cần đặc biệt thận trọng khi tắt index. Truy vấn doc-value-only có thể vẫn đúng với một số kiểu field nhưng có chi phí quét lớn; thay đổi này có thể ảnh hưởng cả độ trễ lẫn khả năng đáp ứng tải.

### 2.3. Những field có thể không cần index

Các field sau có thể chỉ cần lưu trong `_source`:

- Nội dung phụ chỉ dùng để hiển thị, không tìm kiếm.
- JSON thô được giữ để đối soát hoặc gửi sang hệ thống khác.
- Ghi chú nội bộ không xuất hiện trong điều kiện tìm kiếm.
- Payload phục vụ debug có thời hạn lưu ngắn và không được truy vấn.
- Các field chỉ được dùng bởi ứng dụng sau khi lấy document.

Nếu một object chỉ cần lưu nguyên trạng và không cần tạo mapping cho các field con, có thể cân nhắc `enabled: false` trên object. Elasticsearch giữ nội dung trong `_source` nhưng không phân tích các field con để index. Cấu hình này khác với `dynamic: false`: hãy chọn theo mục tiêu schema và hành vi với field mới.

Không nên index mọi field chỉ vì dynamic mapping có thể tự tạo mapping. Một payload có hàng trăm key biến động có thể làm mapping phình lớn, tăng metadata và dung lượng. Hãy xác định schema, giới hạn field và cách xử lý dữ liệu mới trước khi đưa vào index.

## 3. Lựa chọn `doc_values` theo field type

Doc values thường bật mặc định với `keyword`, kiểu số, `date`, `boolean`, `ip`, `geo_point` và nhiều kiểu khác. `text` và `match_only_text` không bật mặc định. Một số field type có giới hạn riêng; hãy kiểm tra tài liệu của field type trước khi cấu hình.

| Field type / tình huống | `index` thường dùng | `doc_values` thường dùng | Ghi chú |
|---|---:|---:|---|
| `text` | `true` khi cần full-text search | Mặc định `false` | Dùng multi-field `keyword` cho sort/facet; bật fielddata trên text có thể tiêu thụ nhiều heap |
| `keyword` | `true` cho exact match và filter | `true` | Phù hợp sort, terms aggregation và script |
| `long`, `integer`, `double`, `float` | `true` cho term/range query thường xuyên | `true` nếu cần sort/aggregation/script | Có thể dùng doc-value-only cho field hiếm khi truy vấn |
| `date`, `date_nanos` | `true` cho range/time filter | `true` | Thường cần cả truy vấn theo thời gian và histogram/sort |
| `boolean`, `ip`, `geo_point` | `true` nếu có truy vấn tương ứng | `true` khi cần sort/aggregation/script | Các kiểu này hỗ trợ truy vấn bằng doc values nếu index tắt, nhưng chậm hơn |
| Field chỉ để hiển thị | Có thể `false` | Có thể `false` | `_source` vẫn có thể giữ giá trị |
| `wildcard` | Theo nhu cầu tìm kiếm wildcard | Không thể tắt doc values | Kiểm tra giới hạn riêng của field type |

### 3.1. Doc-value-only field

Với các kiểu numeric, date, boolean, IP, geo_point và keyword, Elasticsearch có thể truy vấn field khi `index: false` nhưng `doc_values` vẫn bật. Truy vấn sẽ phải quét giá trị theo index thay vì dùng cấu trúc index thông thường, do đó chậm hơn.

Ví dụ, `session_id` dưới đây chủ yếu phục vụ aggregation hoặc một truy vấn kiểm tra hiếm khi xảy ra:

```http
PUT /events
{
  "mappings": {
    "properties": {
      "event_type": {
        "type": "keyword"
      },
      "session_id": {
        "type": "keyword",
        "index": false,
        "doc_values": true
      },
      "duration_ms": {
        "type": "long",
        "index": false,
        "doc_values": true
      }
    }
  }
}
```

Có thể aggregation trên `session_id` hoặc sort theo `duration_ms`. Truy vấn `term` trên `session_id` vẫn được hỗ trợ vì đây là keyword có doc values, nhưng sẽ chậm hơn cách truy vấn qua inverted index.

```http
POST /events/_search
{
  "size": 0,
  "query": {
    "term": {
      "session_id": "session-8f31"
    }
  },
  "aggs": {
    "by_event_type": {
      "terms": {
        "field": "event_type"
      }
    }
  }
}
```

Chỉ chọn mô hình này sau khi đo trên dữ liệu và tải đại diện. Nếu `session_id` trở thành filter bắt buộc trong hầu hết truy vấn, hãy bật index cho field trong một mapping mới.

### 3.2. Khi nào tắt doc values?

Nếu một field đã được index để tìm kiếm nhưng không bao giờ dùng sort, aggregation hoặc script, có thể cân nhắc `doc_values: false` để giảm dung lượng nếu field type hỗ trợ.

```json
{
  "properties": {
    "request_token": {
      "type": "keyword",
      "index": true,
      "doc_values": false
    }
  }
}
```

Field `request_token` vẫn có thể được truy vấn bằng cấu trúc index, nhưng không thể dùng doc values cho sort, aggregation hoặc `doc['request_token']` trong script. Nếu ứng dụng cần aggregation theo token trong tương lai, việc tắt doc values có thể khiến phải tạo lại index để khôi phục khả năng đó.

Không tắt doc values hàng loạt theo quy tắc “field nào không sort thì tắt”. Hãy kiểm tra cả aggregation, script, runtime field, pipeline báo cáo và dashboard. Một field không được sort có thể vẫn được dùng thường xuyên trong aggregation.

## 4. Kết hợp `text` và `keyword` bằng multi-fields

Một chuỗi có thể cần hai cách xử lý. Người dùng tìm `tai nghe chống ồn` cần phân tích nội dung tiêu đề thành token; giao diện lọc theo thương hiệu hoặc sắp xếp theo tên lại cần giá trị nguyên vẹn. Multi-fields cho phép index cùng một giá trị theo nhiều kiểu field.

```http
PUT /products
{
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "brand": {
        "type": "keyword"
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      }
    }
  }
}
```

`name` được phân tích để full-text search. `name.raw` giữ giá trị keyword để sort hoặc aggregation; `brand` cũng dùng keyword cho exact match/facet. `price` có cấu trúc số để lọc theo khoảng và doc values để sort/aggregation.

Ví dụ tìm theo tên và sắp xếp theo giá:

```http
POST /products/_search
{
  "query": {
    "match": {
      "name": "tai nghe chống ồn"
    }
  },
  "sort": [
    { "price": "asc" }
  ],
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand"
      }
    }
  }
}
```

Không bật `fielddata: true` trên `text` chỉ để sort hoặc terms aggregation nếu có thể dùng multi-field `keyword`. Fielddata được nạp vào heap và có thể gây áp lực bộ nhớ lớn khi field chứa nhiều term khác nhau. Với chuỗi có giá trị dài, hãy cân nhắc `ignore_above` cho keyword subfield; giá trị vượt ngưỡng vẫn có thể còn trong `_source` nhưng không được index trong subfield đó.

## 5. Lưu `_source` và các lựa chọn giảm dung lượng

### 5.1. Giữ `_source` mặc định

Với phần lớn ứng dụng, giữ `_source` là lựa chọn an toàn. Nó cho phép lấy lại document và giúp các API vận hành hoạt động đầy đủ. Trước khi tắt source để tiết kiệm dung lượng, hãy kiểm tra các yêu cầu reindex, update, highlighting, audit, sửa lỗi và khả năng chuyển đổi mapping trong tương lai.

Nếu ứng dụng chỉ cần trả một số field cho người dùng, dùng source filtering trong Search API:

```http
POST /products/_search
{
  "_source": {
    "includes": ["name", "brand", "price"],
    "excludes": ["internal_notes"]
  },
  "query": {
    "term": {
      "brand": "acme"
    }
  }
}
```

Source filtering giảm payload trả về và lượng dữ liệu ứng dụng phải xử lý. Nó không loại bỏ các field khỏi `_source` đã lưu trên đĩa và không làm giảm dung lượng index hiện có.

### 5.2. Không nhầm source filtering với source pruning

Mapping cho phép cấu hình `_source.includes` và `_source.excludes` để loại field khỏi source được lưu sau khi index. Đây là thao tác pruning ở thời điểm ingest, khác với source filtering của một request tìm kiếm.

```http
PUT /telemetry
{
  "mappings": {
    "_source": {
      "excludes": [
        "debug.raw_stack_trace",
        "request.large_payload"
      ]
    },
    "properties": {
      "request": {
        "properties": {
          "large_payload": {
            "type": "keyword",
            "index": false,
            "doc_values": false
          }
        }
      }
    }
  }
}
```

Trong ví dụ này, field bị loại khỏi `_source` đã lưu. Dù một field đã được index để tìm kiếm, nếu nó bị prune khỏi source thì các thao tác cần nội dung gốc không thể lấy lại field đó từ `_source`. Điều này có thể làm mất khả năng reindex đầy đủ hoặc cập nhật document theo cách dựa trên source.

Chỉ dùng source pruning khi đã xác định chắc chắn dữ liệu bị loại không cần cho bất kỳ luồng vận hành hoặc tái xử lý nào. Nếu mục tiêu chỉ là giảm response, hãy dùng source filtering.

### 5.3. Synthetic `_source`

Synthetic `_source` tái tạo nội dung source khi fetch thay vì lưu nguyên văn toàn bộ JSON đã gửi. Elasticsearch có thể sử dụng doc values và stored fields để dựng lại source. Cách này có thể giảm đáng kể dung lượng, nhưng việc tái tạo thường tốn thời gian hơn đọc source đã lưu trực tiếp.

Có thể bật ở thời điểm tạo index:

```http
PUT /metrics-synthetic
{
  "settings": {
    "index.mapping.source.mode": "synthetic"
  },
  "mappings": {
    "properties": {
      "host": {
        "type": "keyword"
      },
      "@timestamp": {
        "type": "date"
      },
      "cpu_percent": {
        "type": "float"
      }
    }
  }
}
```

Synthetic source có các đặc điểm cần kiểm tra trước khi áp dụng:

- Truy xuất `_source` thường chậm hơn vì Elasticsearch phải dựng lại nội dung.
- Dữ liệu được tái tạo có thể khác biểu diễn JSON ban đầu. Thứ tự phần tử trong array hoặc cấu trúc object có thể thay đổi tùy field type và cách lưu.
- Một số kiểu dữ liệu dùng doc values hoặc stored fields để dựng source mà không cần lưu thêm bản sao; kiểu khác vẫn cần giữ dữ liệu bổ sung.
- `synthetic_source_keep` có thể giữ nguyên array hoặc source của field/object ở mức cần thiết, nhưng tăng chi phí lưu trữ.
- Tính năng synthetic source yêu cầu subscription phù hợp; hãy xác nhận quyền sử dụng của deployment trước khi thiết kế dựa vào nó.

Ví dụ, một array keyword có thể được chuẩn hóa theo cách lưu của doc values. Nếu ứng dụng phụ thuộc vào thứ tự hoặc phần tử trùng lặp trong array, cần kiểm tra kết quả source tái tạo và cấu hình `synthetic_source_keep` phù hợp.

Không chọn synthetic source chỉ vì con số dung lượng thấp hơn. Hãy đo cả dung lượng tiết kiệm được và độ trễ Get/Search khi response có yêu cầu `_source`. Nếu hầu hết truy vấn không cần source, có thể giảm chi phí fetch bằng cách không tải source trong các request đó.

### 5.4. Tắt `_source` hoàn toàn

Có thể cấu hình `_source` disabled trong mapping ở một số index mode:

```http
PUT /minimal-events
{
  "mappings": {
    "_source": {
      "enabled": false
    },
    "properties": {
      "event_type": {
        "type": "keyword"
      },
      "event_time": {
        "type": "date"
      }
    }
  }
}
```

Khi `_source` bị tắt, document vẫn có thể được tìm kiếm qua những field đã index, nhưng các tính năng cần đọc lại source bị ảnh hưởng. Những hạn chế quan trọng gồm `update`, `update_by_query`, `_reindex`, một số cách highlighting và khả năng xem document gốc trong công cụ phân tích.

Không tắt `_source` cho index nghiệp vụ nếu hệ thống còn cần di chuyển mapping, nâng cấp major version, đối soát hoặc tái xử lý dữ liệu. Nếu dữ liệu nguồn có thể được tái tạo từ hệ thống khác, hãy kiểm chứng quy trình khôi phục và reindex trước khi chấp nhận thiết kế này. Một số index mode như `logsdb` và `time_series` không cho phép tắt `_source`.

## 6. `store`: lưu riêng field để fetch

Mặc định, field có thể được index để tìm kiếm nhưng không được lưu riêng dưới dạng stored field. Giá trị gốc vẫn nằm trong `_source`, vì vậy ứng dụng thường không cần bật `store: true`.

`store: true` có ích trong trường hợp document có một field rất lớn nhưng request thường chỉ cần lấy một vài field nhỏ. Ví dụ, một tài liệu có tiêu đề, ngày và nội dung dài; nếu ứng dụng cần lấy tiêu đề và ngày mà không cần đọc source lớn, có thể lưu riêng hai field:

```http
PUT /articles
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "store": true
      },
      "published_at": {
        "type": "date",
        "store": true
      },
      "content": {
        "type": "text"
      }
    }
  }
}
```

Yêu cầu fetch các field đã lưu:

```http
POST /articles/_search
{
  "query": {
    "match": {
      "content": "elasticsearch mapping"
    }
  },
  "stored_fields": ["title", "published_at"],
  "_source": false
}
```

Stored fields được trả về dưới dạng array để hỗ trợ cả field đơn trị và đa trị. Nếu ứng dụng cần đúng giá trị và cấu trúc JSON ban đầu, hãy đọc từ `_source`. Nếu chỉ cần một vài field từ source, source filtering thường đơn giản hơn và không cần lưu thêm bản sao riêng.

## 7. Ví dụ mapping tổng hợp cho catalog

Giả sử catalog sản phẩm có các field với mục đích khác nhau:

| Field | Nhu cầu ứng dụng | Cấu hình đề xuất |
|---|---|---|
| `name` | Full-text search và sort theo chuỗi nguyên vẹn | `text` cùng multi-field `keyword` |
| `description` | Full-text search | `text`, doc values mặc định tắt |
| `brand` | Exact match, filter, facet | `keyword`, index và doc values bật |
| `price` | Range filter, sort, aggregation | `scaled_float`, index và doc values bật |
| `created_at` | Range theo thời gian, sort và date histogram | `date`, index và doc values bật |
| `rarely_used_counter` | Báo cáo hiếm khi lọc theo giá trị | Kiểu số với `index: false`, doc values bật sau khi benchmark |
| `render_payload` | Chỉ dùng sau khi lấy document | Giữ trong `_source`, không index field con nếu không cần |

Mapping minh họa:

```http
PUT /catalog-v1
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text"
      },
      "brand": {
        "type": "keyword"
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "created_at": {
        "type": "date"
      },
      "rarely_used_counter": {
        "type": "long",
        "index": false,
        "doc_values": true
      },
      "render_payload": {
        "type": "object",
        "enabled": false
      }
    }
  }
}
```

`dynamic: strict` làm request index bị từ chối nếu xuất hiện field chưa khai báo. Đây là lựa chọn phù hợp khi schema được kiểm soát và muốn phát hiện sớm thay đổi ngoài dự kiến. Nếu hệ thống cần chấp nhận field mới mà không index, hãy xem xét `dynamic: false` và hiểu rõ hành vi lưu source theo index mode đang sử dụng.

Index một document:

```http
PUT /catalog-v1/_doc/p-1001
{
  "product_id": "p-1001",
  "name": "Tai nghe Bluetooth chống ồn X200",
  "description": "Tai nghe không dây có chống ồn chủ động và pin dài.",
  "brand": "Acme Audio",
  "price": 2490000,
  "created_at": "2026-11-01T08:30:00Z",
  "rarely_used_counter": 7,
  "render_payload": {
    "layout": "compact",
    "experiments": ["A", "C"]
  }
}
```

Truy vấn tìm kiếm, sort và aggregation:

```http
POST /catalog-v1/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe chống ồn"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "brand": "Acme Audio"
          }
        },
        {
          "range": {
            "price": {
              "lte": 3000000
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "price": "asc" }
  ],
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand"
      }
    }
  },
  "_source": ["product_id", "name", "brand", "price"]
}
```

Trong mapping này, `render_payload` còn trong `_source` để ứng dụng lấy khi cần, nhưng Elasticsearch không tạo mapping cho các field con của object. `rarely_used_counter` giữ doc values để có thể sort, aggregation hoặc script; nếu truy vấn lọc trên field này thường xuyên hơn dự kiến, cần đo và cân nhắc bật index.

## 8. Đo field usage và dung lượng thực tế

Mapping là giả thuyết thiết kế. Trước khi tắt index hoặc doc values, hãy kiểm tra field có thực sự được sử dụng trong workload hay không và phần nào đang chiếm dung lượng.

### 8.1. Kiểm tra mapping hiện tại

Lấy mapping để kiểm tra field type và các tham số:

```http
GET /catalog-v1/_mapping
```

Không chỉ xem mapping. Hãy kết hợp với log truy vấn, dashboard, job báo cáo, pipeline và code ứng dụng để xác nhận mọi cách sử dụng field.

### 8.2. Field Usage Stats API

Elasticsearch ghi nhận cấu trúc field được sử dụng khi truy vấn chạy. API `_field_usage_stats` trả thống kê theo shard về việc truy vấn sử dụng inverted index, stored fields, doc values, points, norms và các cấu trúc khác.

```http
GET /catalog-v1/_field_usage_stats
```

API này giúp phát hiện field hoặc cấu trúc ít được sử dụng trong khoảng thời gian quan sát. Tuy nhiên, số liệu chỉ phản ánh workload đã chạy từ khi thống kê được thu thập. Nếu job báo cáo theo tháng hoặc truy vấn phục hồi sự cố không chạy trong giai đoạn quan sát, không nên kết luận field không cần thiết chỉ dựa vào số đếm thấp. API yêu cầu quyền `manage` trên index và mức độ sẵn có có thể phụ thuộc phiên bản/deployment.

### 8.3. Analyze Index Disk Usage API

API `_disk_usage` ước lượng dung lượng theo field và cấu trúc dữ liệu như inverted index, stored fields, doc values, points, norms và vector. Đây là API tiêu tốn tài nguyên; hãy chạy trên một index cụ thể trong môi trường phù hợp, không gọi thường xuyên trên toàn bộ cluster.

```http
POST /catalog-v1/_disk_usage?run_expensive_tasks=true
```

Kết quả có `store_size` và các nhóm dung lượng. Dùng phần `fields` để tìm field đang chiếm nhiều chỗ. Số liệu là ước lượng; stored fields được nén chung và một số file metadata không được phân tích đầy đủ. Với index nhỏ, kết quả có thể thiếu chính xác.

Kết hợp hai API:

- Field có dung lượng lớn nhưng ít được sử dụng là ứng viên cần xem xét mapping.
- Field có usage cao và nằm trong truy vấn latency quan trọng thường cần giữ cấu trúc tối ưu.
- Field dùng chủ yếu cho sort/aggregation cần doc values, kể cả khi không cần index.
- Field chỉ dùng để hiển thị có thể chỉ cần `_source`.

Không xóa cấu trúc chỉ vì API báo usage thấp. Xác nhận thời gian quan sát bao phủ chu kỳ nghiệp vụ, kiểm tra các consumer ngoài Elasticsearch và thử nghiệm trên bản sao index trước.

## 9. Thay đổi mapping và reindex an toàn

Các quyết định như bật/tắt `index`, bật/tắt `doc_values` hoặc thay đổi field type tác động đến cấu trúc đã được tạo cho document. Không thể coi chúng như một thay đổi cấu hình có thể áp dụng ngược lên toàn bộ dữ liệu cũ. Khi cần thay đổi cấu trúc lưu trữ, quy trình an toàn thường là tạo index mới với mapping mong muốn, reindex dữ liệu rồi chuyển alias.

Ví dụ tạo index đích với `rarely_used_counter` được index để tăng tốc filter:

```http
PUT /catalog-v2
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "description": { "type": "text" },
      "brand": { "type": "keyword" },
      "price": { "type": "scaled_float", "scaling_factor": 100 },
      "created_at": { "type": "date" },
      "rarely_used_counter": {
        "type": "long",
        "index": true,
        "doc_values": true
      },
      "render_payload": {
        "type": "object",
        "enabled": false
      }
    }
  }
}
```

Reindex từ index cũ:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-v1"
  },
  "dest": {
    "index": "catalog-v2"
  }
}
```

Trước khi chuyển alias, hãy kiểm tra số lượng document, mapping, kết quả truy vấn, aggregation, sort và dung lượng. Nếu index cũ tiếp tục nhận ghi trong thời gian reindex, cần một chiến lược đồng bộ thay đổi phát sinh, chẳng hạn tạm dừng ghi trong cutover, dual-write có kiểm soát hoặc cơ chế replay thay đổi. Không chuyển alias trước khi dữ liệu đích đã bắt kịp.

Sau khi xác minh, có thể chuyển alias bằng một yêu cầu atomic:

```http
POST /_aliases
{
  "actions": [
    { "remove": { "index": "catalog-v1", "alias": "catalog" } },
    { "add": { "index": "catalog-v2", "alias": "catalog", "is_write_index": true } }
  ]
}
```

Nếu alias chưa tồn tại, bỏ action `remove` tương ứng và tạo alias trỏ tới index đích. Giữ index cũ trong thời gian rollback theo chính sách vận hành, sau đó mới xóa khi đã xác nhận không còn consumer sử dụng.

Lưu ý: `_reindex` cần đọc `_source` từ index nguồn. Nếu source đã bị tắt hoặc prune mất field cần thiết, không thể tái tạo đầy đủ document chỉ từ inverted index và doc values. Hãy xác minh dữ liệu nguồn và kế hoạch backfill trước khi chọn cấu hình tiết kiệm dung lượng khó đảo ngược.

## 10. Quy trình thiết kế mapping theo workload

Có thể áp dụng quy trình sau cho mỗi index mới hoặc đợt tối ưu dung lượng:

1. **Liệt kê field:** lấy schema từ producer, document mẫu, mapping hiện tại và các field được pipeline bổ sung.
2. **Ghi mục đích:** đánh dấu mỗi field dùng cho full-text, exact match, filter, range, sort, aggregation, script, fetch hay chỉ lưu trữ.
3. **Chọn kiểu dữ liệu:** dùng `text` cho văn bản phân tích, `keyword` cho giá trị nguyên vẹn, kiểu số/ngày/IP/geo phù hợp cho điều kiện tương ứng.
4. **Chọn `index`:** bật cho field cần truy vấn nhanh; cân nhắc doc-value-only cho một số field hiếm khi truy vấn và được hỗ trợ.
5. **Chọn `doc_values`:** giữ khi có sort, aggregation hoặc script; chỉ tắt sau khi đã kiểm tra tất cả consumer.
6. **Chọn cách lưu source:** giữ `_source` cho phần lớn ứng dụng; cân nhắc synthetic source nếu đã kiểm tra license, độ trung thực dữ liệu và latency fetch.
7. **Kiểm thử workload:** chạy truy vấn thực tế, đo indexing throughput, dung lượng, sort, aggregation và fetch latency.
8. **Quan sát production:** theo dõi usage, disk usage và truy vấn mới sau khi phát hành.
9. **Thay đổi có kiểm soát:** nếu mapping hiện tại không đáp ứng, tạo index mới, reindex và chuyển alias sau khi xác minh.

```mermaid
flowchart TD
    A[Liệt kê field và consumer] --> B{Field có được truy vấn?}
    B -->|Không| C{Cần sort, aggregation hoặc script?}
    C -->|Không| D[Chỉ giữ trong _source nếu cần fetch]
    C -->|Có| E[Giữ doc_values; cân nhắc index false nếu field type hỗ trợ]
    B -->|Có| F{Cần truy vấn thường xuyên và nhanh?}
    F -->|Có| G[index true]
    F -->|Hiếm khi| H{Kiểu field hỗ trợ doc-value-only?}
    H -->|Có| E
    H -->|Không| G
    D --> I[Benchmark và đo dung lượng]
    E --> I
    G --> I
    I --> J{Chất lượng và hiệu năng đạt yêu cầu?}
    J -->|Có| K[Phát hành mapping]
    J -->|Không| L[Điều chỉnh mapping hoặc query]
    L --> I
```

## 11. Những lỗi thiết kế thường gặp

- **Index tất cả field:** tạo inverted index hoặc cấu trúc tìm kiếm không cần thiết, tăng disk và chi phí ingest.
- **Tắt index trên field lọc quan trọng:** một số kiểu field vẫn truy vấn được qua doc values nhưng phải quét chậm hơn, làm tăng latency.
- **Tắt doc values trên field dùng aggregation:** truy vấn vẫn có thể tìm qua index nhưng sort, aggregation và script không còn truy cập doc values.
- **Dùng `text` cho mọi chuỗi:** exact match, sort và facet thường phù hợp với `keyword` hoặc multi-field `keyword`.
- **Bật `fielddata` cho text mà không đo heap:** có thể gây áp lực bộ nhớ; ưu tiên multi-field keyword nếu phù hợp.
- **Dùng `_source` như cấu trúc tìm kiếm:** source giữ JSON để fetch, không tạo khả năng query.
- **Dùng source filtering để kỳ vọng giảm disk:** filtering chỉ thay đổi response của request.
- **Prune `_source` quá sớm:** có thể làm mất dữ liệu cần cho update, reindex hoặc phục hồi.
- **Tắt `_source` để tiết kiệm mà chưa kiểm tra:** làm mất nhiều tính năng quản trị và khả năng di chuyển dữ liệu.
- **Nhầm `store` với doc values:** stored fields dành cho fetch; doc values dành cho truy cập theo cột.
- **Dựa vào một lần quan sát usage:** workload theo mùa, báo cáo định kỳ và truy vấn sự cố có thể không xuất hiện trong cửa sổ thống kê.
- **Đổi mapping mà không reindex:** dữ liệu đã index không tự được tái tạo theo cấu hình mới; cần tạo index đích và di chuyển dữ liệu.

## 12. Bài thực hành

Một hệ thống lưu 20 triệu sự kiện. Mỗi document có `event_name`, `tenant_id`, `event_time`, `severity`, `message`, `debug_payload` và `sample_count`. Truy vấn production thường tìm theo `event_name`, `tenant_id`, khoảng `event_time` và `severity`; dashboard aggregation theo `event_name` và `severity`; `debug_payload` chỉ được lấy khi điều tra sự cố; `sample_count` chỉ được dùng trong báo cáo hàng tuần.

Hãy thực hiện:

1. Chọn field type và cấu hình `index`/`doc_values` cho từng field. Giải thích lý do theo workload.
2. Thiết kế mapping để `message` hỗ trợ full-text search và `event_name` hỗ trợ exact match cùng aggregation.
3. Quyết định có nên index `sample_count` hay dùng doc-value-only; nêu phép đo cần có trước khi quyết định.
4. Giữ `debug_payload` trong source nhưng tránh tạo mapping cho các key con biến động.
5. Index dữ liệu mẫu, chạy truy vấn filter, full-text, sort và aggregation để xác nhận mapping hoạt động.
6. Chạy `_field_usage_stats` trong một cửa sổ bao phủ cả báo cáo hàng tuần và `_disk_usage` trên index thử nghiệm.
7. Tạo mapping phiên bản mới với một thay đổi, reindex dữ liệu và so sánh dung lượng, indexing throughput, query latency và fetch latency.

**Câu hỏi tự kiểm tra**

1. Vì sao `index` và `doc_values` phục vụ hai kiểu truy cập dữ liệu khác nhau?
2. Những kiểu field nào có thể truy vấn khi `index: false` nhưng doc values vẫn bật?
3. Điều gì xảy ra với sort và aggregation nếu `doc_values` bị tắt?
4. Vì sao source filtering không làm giảm dung lượng `_source` đã lưu?
5. Khi nào nên dùng `store: true` thay vì đọc field từ `_source`?
6. Synthetic `_source` tiết kiệm dung lượng bằng cách nào và có thể làm thay đổi biểu diễn dữ liệu ra sao?
7. Vì sao cần giữ `_source` để `_reindex` hoạt động đầy đủ?
8. Nếu một field ít được dùng trong `_field_usage_stats`, cần xác minh điều gì trước khi tắt index hoặc doc values?

## 13. Tài liệu tham khảo

- [Elasticsearch mapping parameter: `index`](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-index) — cách bật/tắt cấu trúc index và giới hạn truy vấn doc-value-only.
- [Elasticsearch mapping parameter: `doc_values`](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values) — lưu trữ dạng cột, mặc định theo field type và doc-value-only fields.
- [Elasticsearch `_source` field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-source-field) — source mặc định, synthetic source, source pruning và các tính năng phụ thuộc source.
- [Elasticsearch mapping parameter: `store`](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-store) — stored fields và cách fetch field riêng lẻ.
- [Source index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/source) — các chế độ `stored`, `synthetic` và `disabled`.
- [Get field usage stats API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-field-usage-stats) — thống kê cấu trúc field được workload sử dụng.
- [Analyze index disk usage API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-disk-usage) — ước lượng dung lượng theo field và cấu trúc lưu trữ.
- [Tune for disk usage](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/disk-usage) — hướng dẫn tối ưu dung lượng và tránh index field không sử dụng.

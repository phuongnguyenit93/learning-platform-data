# Di chuyển mapping sang index mới bằng reindex và alias

Khi một index Elasticsearch đã có dữ liệu, nhiều thay đổi mapping không thể áp dụng trực tiếp. Chẳng hạn, đổi kiểu field từ double sang scaled_float, đổi analyzer của field text hoặc chuyển một field từ text sang keyword thường cần tạo index mới và lập chỉ mục lại dữ liệu.

Bài thực hành này thuộc chương **Bài thực hành tổng hợp** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Ta sẽ di chuyển dữ liệu sản phẩm từ products-v1 sang products-v2, thay đổi mapping, dùng Reindex API để sao chép document, xác minh kết quả và chuyển ứng dụng sang index mới bằng alias. Bài cũng trình bày cách giữ dữ liệu nhất quán khi hệ thống vẫn có ghi mới trong lúc reindex.

## 1. Khi nào cần reindex?

Mapping quyết định Elasticsearch phân tích và lưu trữ field như thế nào. Một số thuộc tính mapping có thể bổ sung hoặc điều chỉnh, nhưng thay đổi kiểu dữ liệu của field đã tồn tại thường không được phép vì dữ liệu đã index theo cấu trúc cũ.

Ví dụ, index cũ có field price kiểu double. Ứng dụng muốn lưu giá tiền theo độ chính xác cố định bằng scaled_float, hoặc field name cần analyzer mới để phù hợp với ngôn ngữ. Ta không thể chỉ sửa mapping của index cũ rồi mong Elasticsearch xây lại inverted index từ _source.

Quy trình thông thường là:

1. Tạo index đích với settings và mapping mới.
2. Sao chép document từ index cũ sang index mới bằng Reindex API.
3. Kiểm tra số lượng, mapping, dữ liệu và truy vấn.
4. Chuyển alias đọc/ghi sang index mới.
5. Theo dõi ứng dụng, giữ index cũ để có thể phục hồi theo kế hoạch.
6. Chỉ xóa index cũ khi hết thời gian lưu giữ và đã xác nhận không cần quay lui.

Reindex sao chép document từ _source của index nguồn. API này không tự sao chép settings, mapping, template, alias hay chính sách ILM của index nguồn. Những thành phần đó phải được chuẩn bị riêng ở index đích.

Index nguồn phải có `_source` khả dụng vì Reindex API đọc nội dung document từ đây. Nếu `_source` bị tắt hoặc dữ liệu cần chuyển không còn trong `_source`, hãy xác định một nguồn dữ liệu khác và quy trình nhập phù hợp trước khi migration.

## 2. Kiến trúc trước và sau di chuyển

Dùng tên index có version giúp nhận biết index vật lý đang phục vụ ứng dụng. Ứng dụng truy cập thông qua alias ổn định, ví dụ products-read và products-write.

Trước khi di chuyển:

```mermaid
flowchart LR
    App["Ứng dụng"] --> ReadAlias["products-read"]
    App --> WriteAlias["products-write"]
    ReadAlias --> V1["products-v1"]
    WriteAlias --> V1
```

Sau khi cutover:

```mermaid
flowchart LR
    App["Ứng dụng"] --> ReadAlias["products-read"]
    App --> WriteAlias["products-write"]
    ReadAlias --> V2["products-v2"]
    WriteAlias --> V2
    V1["products-v1<br/>giữ để phục hồi"]
```

Alias cho phép đổi index vật lý mà không cần thay endpoint trong toàn bộ ứng dụng. Thao tác cập nhật nhiều alias bằng một request _aliases được Elasticsearch áp dụng nguyên tử ở cấp cluster state: các action trong request được xử lý như một thay đổi alias duy nhất.

Hai alias đọc và ghi có thể cùng trỏ tới một index. Tách riêng chúng giúp sau này có thể điều chỉnh luồng đọc và ghi độc lập, đồng thời tránh ứng dụng ghi nhầm vào một alias đọc nhiều index.

## 3. Chuẩn bị index nguồn và alias

Ví dụ sử dụng dữ liệu sản phẩm. Index nguồn có mapping đơn giản:

```json
PUT /products-v1
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "description": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "double"
      },
      "updated_at": {
        "type": "date"
      }
    }
  }
}
```

Cấu hình một shard và không có replica phù hợp với lab một node. Trong production, hãy chọn số shard, replica, refresh interval và allocation theo quy mô dữ liệu, topology và mục tiêu phục hồi thực tế.

Nạp một vài document mẫu:

```json
POST /products-v1/_bulk?refresh=wait_for
{"index":{"_id":"p-1001"}}
{"product_id":"p-1001","name":"Mechanical Keyboard","description":"Bàn phím cơ dùng cho công việc và chơi game","category":"keyboard","price":89.9,"updated_at":"2025-01-10T09:30:00Z"}
{"index":{"_id":"p-1002"}}
{"product_id":"p-1002","name":"Wireless Mouse","description":"Chuột không dây có cảm biến quang học","category":"mouse","price":35.5,"updated_at":"2025-01-11T10:00:00Z"}
{"index":{"_id":"p-1003"}}
{"product_id":"p-1003","name":"USB-C Hub","description":"Bộ chuyển đổi USB-C nhiều cổng","category":"accessory","price":49.0,"updated_at":"2025-01-12T08:15:00Z"}
```

Tạo alias đọc và ghi trên index nguồn:

```json
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "products-v1",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-v1",
        "alias": "products-write",
        "is_write_index": true
      }
    }
  ]
}
```

Từ thời điểm này, ứng dụng nên dùng products-read cho truy vấn và products-write cho thao tác ghi. Trước khi thực hiện migration, xác nhận ứng dụng và các job nền không còn truy cập trực tiếp products-v1; nếu còn đường ghi trực tiếp, alias switch sẽ không chuyển được các ghi đó sang index mới.

Kiểm tra alias và số document:

```http
GET /_alias/products-read
GET /_alias/products-write
GET /products-v1/_count
GET /products-v1/_mapping
```

Ghi lại count, mapping, settings, alias, truy vấn quan trọng và thời điểm chụp làm baseline để so sánh sau migration.

## 4. Thiết kế mapping mới

Giả sử phiên bản mới cần các thay đổi:

- name có multi-field name.raw để sort và so khớp chính xác.
- name và description dùng analyzer tùy chỉnh để chuẩn hóa chữ hoa/thường và dấu tiếng Việt trong ví dụ.
- price chuyển từ double sang scaled_float với hệ số 100 để biểu diễn hai chữ số thập phân.
- category tiếp tục là keyword.
- updated_at dùng format ngày giờ được khai báo rõ.

Tạo index đích trước khi chạy reindex:

```json
PUT /products-v2
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "folded_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      },
      "normalizer": {
        "category_normalizer": {
          "type": "custom",
          "filter": ["lowercase", "asciifolding"]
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
      "name": {
        "type": "text",
        "analyzer": "folded_text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "folded_text"
      },
      "category": {
        "type": "keyword",
        "normalizer": "category_normalizer"
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "updated_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      }
    }
  }
}
```

Mapping đích có thể khác mapping nguồn, nhưng phải tương thích với mọi giá trị trong _source sẽ được sao chép. Analyzer folded_text dùng standard tokenizer, lowercase và asciifolding để chuẩn hóa chữ hoa/thường và dấu; đây là ví dụ cho tìm kiếm văn bản đơn giản, còn ứng dụng tiếng Việt cần kiểm tra thêm nhu cầu tách từ và analyzer chuyên biệt. Với scaled_float, Elasticsearch nhân giá trị với scaling_factor và lưu dưới dạng số nguyên đã scale; khi đọc, giá trị được biểu diễn theo thang đo tương ứng. Chọn hệ số phù hợp với độ chính xác nghiệp vụ và kiểm tra cách làm tròn ở các giá trị biên.

dynamic: strict khiến Elasticsearch từ chối document có field ngoài mapping. Cách này hữu ích cho fixture có cấu trúc cố định vì lỗi đánh máy tên field được phát hiện ngay khi nạp dữ liệu. Với ứng dụng cần field động, hãy kiểm thử chính sách đó ở một bộ test riêng hoặc dùng dynamic mapping phù hợp.

Normalizer category_normalizer chỉ áp dụng cho field keyword. Nó chuẩn hóa giá trị để so khớp và aggregation, nhưng không biến field thành text để tìm kiếm toàn văn.

Kiểm tra mapping đích trước khi nạp dữ liệu:

```http
GET /products-v2/_mapping
GET /products-v2/_settings
```

Không tạo alias tên products-read hoặc products-write trỏ tới index đích trước khi cutover. Trong thời gian migration, alias ứng dụng vẫn phục vụ index nguồn.

## 5. Chạy Reindex API

Với bộ dữ liệu nhỏ, có thể chạy reindex đồng bộ để quan sát kết quả ngay:

```json
POST /_reindex?wait_for_completion=true
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2",
    "op_type": "create",
    "routing": "keep"
  }
}
```

Reindex đọc _source của từng document ở index nguồn và ghi document sang index đích. Khi không chỉ định script, nội dung document được giữ nguyên. ID document được giữ lại, vì vậy các ID p-1001, p-1002 và p-1003 vẫn được dùng ở index mới. `routing: keep` giữ routing tùy chỉnh của document nguồn; nếu ứng dụng dùng custom routing hoặc quan hệ parent/child, phải xác minh routing và join field sau khi reindex.

op_type: create yêu cầu Elasticsearch chỉ tạo document mới ở đích. Nếu ID đã tồn tại, thao tác đó phát sinh version conflict. Với một index đích mới và rỗng, số conflict kỳ vọng là 0. Không dùng conflicts=proceed để che lỗi dữ liệu; chỉ dùng khi đã xác định rõ việc bỏ qua các ID trùng là hành vi mong muốn và có cách báo cáo số lượng bị bỏ qua.

Response reindex có các thông tin quan trọng:

- total: số document được xử lý.
- created: số document được tạo ở index đích.
- updated: số document đã cập nhật nếu dùng chế độ ghi cho phép update.
- version_conflicts: số xung đột version.
- failures: lỗi theo từng thao tác ghi hoặc đọc.
- batches: số batch được xử lý.

Với ví dụ lab, kỳ vọng total và created bằng 3, version_conflicts bằng 0 và failures rỗng.

### Chạy reindex bất đồng bộ cho dữ liệu lớn

Với dữ liệu lớn, không nên giữ một HTTP request mở cho đến khi công việc hoàn tất. Chạy task nền:

```json
POST /_reindex?wait_for_completion=false
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2",
    "op_type": "create"
  },
  "slices": "auto"
}
```

Response trả về task ID. Dùng ID này để theo dõi:

```http
GET /_tasks/<task_id>
```

Có thể hủy task nếu cần:

```http
POST /_tasks/<task_id>/_cancel
```

Task đã hủy có thể đã ghi một phần document vào đích. Trước khi chạy lại, hãy xác định cách xử lý dữ liệu đã ghi: xóa và tạo lại index đích, hoặc dùng chiến lược ghi có kiểm soát để tiếp tục. Không coi việc hủy task là rollback tự động.

Với index lớn, slices: auto cho phép chia công việc thành các slice để tăng song song. Số slice quá lớn có thể tăng tải CPU, heap và I/O trên cả nguồn lẫn đích. Hãy bắt đầu với mức tải phù hợp, theo dõi search/indexing latency, thread pool và disk, rồi điều chỉnh. Có thể giới hạn tốc độ bằng tham số requests_per_second của Reindex API để giảm áp lực lên cluster.

### Chuyển đổi dữ liệu trong lúc reindex

Nếu mapping mới cần đổi cấu trúc document, Reindex API hỗ trợ script trong request. Ví dụ dưới đây minh họa đổi field cũ legacy_category thành category khi ghi sang index đích:

```json
POST /_reindex
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  },
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.category == null && ctx._source.legacy_category != null) { ctx._source.category = ctx._source.remove('legacy_category'); }"
  }
}
```

Chỉ dùng script khi đã xác định rõ quy tắc chuyển đổi và kiểm thử với các document có đủ trường hợp: field cũ có giá trị, field mới đã tồn tại, cả hai cùng tồn tại và cả hai đều thiếu. Script có thể làm thay đổi dữ liệu nguồn trong bản sao đích; nó không sửa document ở index nguồn.

## 6. Reindex không tự đồng bộ các ghi mới

Reindex không phải một luồng replication liên tục. Nó đọc dữ liệu nguồn theo một snapshot search context được tạo khi công việc bắt đầu. Những document được thêm hoặc cập nhật sau thời điểm đó không tự động được chuyển sang đích; thao tác xóa sau thời điểm đó cũng không tự phản ánh ở index mới.

Đây là điểm quan trọng nhất khi migration diễn ra trong lúc ứng dụng vẫn hoạt động.

### Cách đơn giản: tạm dừng ghi

Với hệ thống nhỏ hoặc có cửa sổ bảo trì, quy trình đơn giản nhất là:

1. Chặn hoặc tạm dừng mọi luồng ghi vào index nguồn.
2. Chờ các request ghi đang chạy hoàn tất.
3. Chạy reindex.
4. Kiểm tra count, mapping và truy vấn.
5. Chuyển alias đọc/ghi sang index mới.
6. Mở lại luồng ghi.

Cách này dễ kiểm chứng vì nguồn không thay đổi trong lúc reindex. Đổi lại, thời gian dừng ghi kéo dài theo thời gian sao chép và xác minh dữ liệu.

### Hạn chế downtime: reindex nền và phát lại thay đổi

Với hệ thống cần tiếp tục nhận ghi, có thể chạy reindex ban đầu trong khi ứng dụng vẫn ghi vào index nguồn, đồng thời ghi nhận mọi thay đổi phát sinh sau mốc bắt đầu reindex.

Một cách triển khai là dùng transactional outbox hoặc change data capture:

1. Bắt đầu ghi nhận sự kiện tạo, cập nhật và xóa vào outbox hoặc log có thứ tự.
2. Ghi lại watermark hoặc offset bắt đầu migration.
3. Chạy reindex toàn bộ dữ liệu nền từ products-v1 sang products-v2.
4. Phát lại các sự kiện sau watermark lên index đích theo đúng thứ tự.
5. Tạm dừng ghi trong một khoảng ngắn, chờ các request đang chạy hoàn tất.
6. Phát lại phần sự kiện còn lại đến watermark cuối.
7. Kiểm tra count và dữ liệu quan trọng, sau đó chuyển alias.
8. Mở lại ghi qua alias mới và tiếp tục consumer theo luồng bình thường.

Với event cập nhật, sự kiện nên chứa trạng thái document đầy đủ hoặc đủ thông tin để cập nhật chính xác. Với event xóa, phải phát lệnh xóa tương ứng ở index đích. Nếu hệ thống không có outbox hoặc CDC, có thể dùng một cơ chế delta dựa trên updated_at trong điều kiện phù hợp, nhưng cần xử lý cẩn thận document bị xóa, timestamp trùng, độ trễ đồng hồ và cập nhật xảy ra trong lúc quét delta.

Dual-write trực tiếp từ ứng dụng vào hai index cũng là một lựa chọn, nhưng tạo ra rủi ro ghi thành công ở index này và thất bại ở index còn lại. Nếu dùng dual-write, cần cơ chế retry, idempotency, đối soát và xử lý lỗi một phía. Outbox hoặc log sự kiện bền vững thường giúp kiểm soát và phát lại thay đổi rõ ràng hơn.

Không chuyển alias chỉ vì task reindex đã hoàn tất. Phải xử lý xong các thay đổi phát sinh trong thời gian reindex và xác nhận không còn khoảng dữ liệu chưa đồng bộ.

## 7. Kiểm tra dữ liệu sau reindex

Trước khi cutover, kiểm tra count ở cả hai index:

```http
POST /products-v1/_refresh
POST /products-v2/_refresh
GET /products-v1/_count
GET /products-v2/_count
```

Với lab không có ghi đồng thời, hai count phải bằng nhau. Trong hệ thống có ghi mới, chỉ so sánh count sau khi đã đồng bộ delta hoặc tạm dừng ghi và xác định cùng một watermark.

So sánh mapping:

```http
GET /products-v1/_mapping
GET /products-v2/_mapping
```

Kiểm tra settings quan trọng, alias, template và chính sách vòng đời:

```http
GET /products-v1/_settings
GET /products-v2/_settings
GET /_alias/products-read
GET /_alias/products-write
GET /_index_template
GET /_ilm/policy
```

Mapping đích được thiết kế có chủ đích nên không cần giống hệt mapping nguồn. Hãy kiểm tra từng thay đổi dự kiến: price là scaled_float, name.raw là keyword, description dùng analyzer mong muốn và field bắt buộc không bị thiếu.

Kiểm tra nội dung một số document bằng ID:

```json
GET /products-v2/_doc/p-1001
GET /products-v2/_doc/p-1002
GET /products-v2/_doc/p-1003
```

Kiểm tra các truy vấn mà ứng dụng thực sự sử dụng:

```json
POST /products-v2/_search
{
  "query": {
    "match": {
      "name": "keyboard"
    }
  }
}
```

Kiểm tra lọc theo category và sắp xếp theo giá:

```json
POST /products-v2/_search
{
  "query": {
    "term": {
      "category": "keyboard"
    }
  },
  "sort": [
    { "price": "asc" },
    { "product_id": "asc" }
  ]
}
```

Do mapping mới dùng scaled_float, hãy kiểm tra giá trị trước và sau migration ở các trường hợp có nhiều chữ số thập phân. Chọn quy tắc làm tròn phù hợp với nghiệp vụ và ghi nhận sai số chấp nhận được. Không chỉ so sánh số lượng document; cần so sánh cả giá trị quan trọng và kết quả truy vấn.

Có thể dùng aggregation để so sánh phân bố category hoặc khoảng giá:

```json
POST /products-v2/_search
{
  "size": 0,
  "aggs": {
    "categories": {
      "terms": {
        "field": "category"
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

Nếu có analyzer mới, dùng Analyze API để kiểm tra token và chạy bộ truy vấn đánh giá relevance. Nếu mapping có nested field, vector field, geo field hoặc runtime field, cần thêm assertion riêng cho từng loại.

## 8. Chuyển alias nguyên tử sang index mới

Chỉ thực hiện cutover khi index đích đã hoàn tất reindex, dữ liệu đã đồng bộ đến watermark cuối, các truy vấn quan trọng đã đạt và ứng dụng sẵn sàng sử dụng alias.

Chuyển cả alias đọc và ghi bằng một request:

```json
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-read"
      }
    },
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-write"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-write",
        "is_write_index": true
      }
    }
  ]
}
```

Nếu một alias đang trỏ tới nhiều index, cần xác định tất cả quan hệ alias hiện tại và chỉ remove những liên kết thuộc migration này. Không dùng action xóa alias rộng nếu alias được chia sẻ với các index khác.

Xác minh sau cutover:

```http
GET /_alias/products-read
GET /_alias/products-write
GET /products-read/_count
GET /products-write/_mapping
```

Sau đó chạy smoke test qua alias, không chỉ truy vấn trực tiếp products-v2. Tạo một document kiểm thử qua products-write, đọc lại qua products-read, xác nhận dữ liệu đi vào index đích và các request ứng dụng không còn dùng tên index vật lý cũ.

Alias ghi chỉ nên có một index đích rõ ràng. Nếu alias ghi trỏ tới nhiều index, cần khai báo is_write_index để Elasticsearch biết nơi nhận thao tác ghi. Với alias đọc nhiều index, truy vấn có thể hợp nhất kết quả từ các index; hãy xác minh đó có phải hành vi mong muốn không.

## 9. Cập nhật index template và chính sách vòng đời

Nếu ứng dụng tạo index mới theo ngày, tenant hoặc rollover, việc chỉ tạo products-v2 chưa đủ. Cần cập nhật index template hoặc component template để index phát sinh sau migration có mapping và settings mới.

Ví dụ index template cho các index sản phẩm:

```json
PUT /_index_template/products-template
{
  "index_patterns": ["products-*"],
  "priority": 200,
  "template": {
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "analysis": {
        "analyzer": {
          "folded_text": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase", "asciifolding"]
          }
        },
        "normalizer": {
          "category_normalizer": {
            "type": "custom",
            "filter": ["lowercase", "asciifolding"]
          }
        }
      }
    },
    "mappings": {
      "properties": {
        "product_id": {
          "type": "keyword"
        },
        "name": {
          "type": "text",
          "analyzer": "folded_text",
          "fields": {
            "raw": {
              "type": "keyword"
            }
          }
        },
        "category": {
          "type": "keyword",
          "normalizer": "category_normalizer"
        },
        "description": {
          "type": "text",
          "analyzer": "folded_text"
        },
        "price": {
          "type": "scaled_float",
          "scaling_factor": 100
        },
        "updated_at": {
          "type": "date",
          "format": "strict_date_optional_time||epoch_millis"
        }
      }
    }
  }
}
```

Trong một template thực tế, hãy đưa đầy đủ mapping, analyzer, alias, settings, component template và lifecycle policy cần thiết. Kiểm tra template nào khớp pattern và priority nào thắng trước khi tạo index mới. Nếu nhiều template cùng khớp, các phần cấu hình có thể được hợp nhất theo quy tắc composable template; cần kiểm tra kết quả mô phỏng trước khi áp dụng.

Template chỉ được áp dụng khi tạo index mới; nó không cập nhật mapping của products-v1 hoặc products-v2 đã tồn tại. Ví dụ không bật replica để phù hợp lab một node; production cần điều chỉnh replica và shard theo topology thực tế.

Có thể mô phỏng cấu hình cho một tên index:

```http
POST /_index_template/_simulate_index/products-v3
```

Nếu dùng ILM, hãy xác minh policy mới và cách alias rollover hoạt động với index version mới. Tránh để một alias ứng dụng trỏ vào index mới nhưng rollover policy vẫn tạo index theo mapping cũ.

## 10. Kế hoạch quay lui

Giữ products-v1 trong khoảng thời gian quan sát. Nếu phát hiện lỗi mapping hoặc truy vấn sau cutover, việc đổi alias về index cũ có thể khôi phục đường đọc nhanh chóng:

```json
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v2",
        "alias": "products-read"
      }
    },
    {
      "remove": {
        "index": "products-v2",
        "alias": "products-write"
      }
    },
    {
      "add": {
        "index": "products-v1",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-v1",
        "alias": "products-write",
        "is_write_index": true
      }
    }
  ]
}
```

Tuy nhiên, alias rollback chỉ đổi đích đọc/ghi. Nó không chuyển ngược các document được ghi vào products-v2 sau cutover. Nếu có ghi mới, chuyển alias về products-v1 có thể làm mất những thay đổi đó đối với ứng dụng.

Trước migration, cần chọn một phương án đồng bộ ngược:

- Tạm dừng ghi sau cutover trong thời gian quan sát và chỉ cho phép rollback trước khi mở lại ghi.
- Duy trì outbox/CDC để phát lại các thay đổi từ sau cutover sang index cũ nếu cần quay lui.
- Khi rollback, tạm dừng ghi, đồng bộ delta từ index mới về index cũ theo quy tắc đã kiểm thử, xác minh rồi mới chuyển alias.
- Nếu không thể đồng bộ ngược, xác định rõ điều kiện rollback và chấp nhận dữ liệu có thể mất trước khi triển khai.

Không xóa index cũ ngay sau khi alias đã chuyển. Chỉ xóa sau khi hết thời gian quan sát, backup đã được xác minh và chủ sở hữu dịch vụ chấp nhận migration.

## 11. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Reindex thất bại vì mapping | Field nguồn không phù hợp kiểu hoặc strict mapping đích thiếu field | Kiểm tra _source, mapping và danh sách lỗi trong response |
| version_conflicts lớn hơn 0 | ID đã tồn tại ở đích hoặc job được chạy lặp | Xác định chính sách ghi; dọn index đích hoặc xử lý conflict có chủ đích |
| Count hai index khác nhau | Reindex chưa xong, có ghi đồng thời hoặc dữ liệu bị loại | Chờ task, đồng bộ delta và so sánh cùng watermark |
| Alias switch thất bại | Alias không tồn tại hoặc quan hệ index/alias hiện tại khác giả định | Đọc _alias trước khi tạo request cutover |
| Ứng dụng vẫn ghi vào index cũ | Một client hoặc job còn hard-code tên index vật lý | Tìm và chuyển mọi producer sang write alias |
| Truy vấn sau migration trả kết quả khác | Analyzer, normalizer, mapping hoặc dữ liệu đã thay đổi | Chạy Analyze API, kiểm tra mapping và bộ truy vấn đánh giá |
| Rollback làm mất document mới | Ghi sau cutover chỉ đi vào index mới | Đồng bộ ngược delta hoặc dừng ghi trước rollback |
| Reindex làm cluster quá tải | Quá nhiều slice hoặc tốc độ ghi vượt khả năng cluster | Giảm concurrency, đặt requests_per_second, theo dõi heap và I/O |

Khi Reindex API trả về failures, cần đọc từng lỗi thay vì chỉ nhìn created. Một request có thể xử lý được phần lớn document nhưng vẫn có một nhóm document không được ghi. Không cutover khi còn lỗi chưa được giải thích và xử lý.

## 12. Checklist hoàn thành migration

- [ ] Đã ghi nhận count, mapping, settings, alias và truy vấn baseline của index nguồn.
- [ ] Đã kiểm tra ứng dụng và job nền dùng alias thay vì tên index vật lý.
- [ ] Đã tạo index đích với mapping, analyzer và settings đã xác minh.
- [ ] Đã kiểm tra các field trong _source đều tương thích mapping đích.
- [ ] Reindex hoàn tất, failures rỗng và conflict được giải thích.
- [ ] Đã đồng bộ các thay đổi phát sinh sau thời điểm reindex bắt đầu.
- [ ] Đã so sánh count, document mẫu, truy vấn và aggregation.
- [ ] Đã kiểm tra template, ILM, data stream hoặc alias rollover liên quan.
- [ ] Đã chuyển alias đọc và ghi trong một request _aliases.
- [ ] Đã chạy smoke test thông qua alias sau cutover.
- [ ] Đã xác minh kế hoạch rollback và cách xử lý ghi mới.
- [ ] Index cũ được giữ lại theo thời gian lưu giữ đã thống nhất.

## 13. Quy trình thực hành đề xuất

Để thực hành trong lab, có thể chạy theo thứ tự:

1. Tạo products-v1, nạp ba document mẫu và cấu hình alias đọc/ghi.
2. Ghi nhận count, mapping và kết quả truy vấn trên index nguồn.
3. Tạo products-v2 với scaled_float, multi-field và analyzer mới.
4. Chạy Reindex API với op_type: create.
5. Kiểm tra response, count, document theo ID và các truy vấn đại diện.
6. Thử nghiệm tình huống ghi mới trong lúc reindex và thiết kế cách đồng bộ delta.
7. Chuyển alias đọc/ghi bằng một request _aliases.
8. Gửi một document mới qua write alias và đọc lại qua read alias.
9. Thực hành rollback trong môi trường lab, bao gồm xử lý document phát sinh sau cutover.
10. Chỉ xóa index nguồn sau khi migration đã được xác nhận và hết thời gian lưu giữ.

Bài thực hành hoàn tất khi index mới có mapping đúng, dữ liệu được chuyển đầy đủ, ứng dụng truy cập qua alias, các ghi phát sinh được đồng bộ và phương án quay lui đã được kiểm chứng. Reindex chuyển dữ liệu giữa hai cấu trúc index; alias điều khiển điểm truy cập của ứng dụng. Kết hợp hai cơ chế này tạo ra quy trình migration có thể kiểm soát và giảm gián đoạn khi thay đổi mapping.


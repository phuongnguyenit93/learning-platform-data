# Constant Score và tách điều kiện lọc khỏi xếp hạng trong Elasticsearch

## 1. Mục tiêu và bối cảnh

Bài thuộc chương **Truy vấn kết hợp** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Một truy vấn sản phẩm hoặc tài liệu thường có hai nhóm điều kiện khác nhau:

- **Điều kiện nghiệp vụ cần thỏa:** đúng danh mục, còn hàng, nằm trong khoảng giá, thuộc tenant được phép, nằm trong khoảng thời gian.
- **Điều kiện xếp hạng:** nội dung gần với câu hỏi, tên sản phẩm khớp tốt, mô tả có term quan trọng, hoặc được ưu tiên bởi một tín hiệu kinh doanh.

Nếu đưa mọi điều kiện vào cùng một ngữ cảnh scoring, Elasticsearch có thể tính điểm cho các điều kiện vốn chỉ dùng để loại document. Ngược lại, nếu đặt toàn bộ truy vấn vào filter context, ta có thể làm mất relevance score cần thiết để xếp hạng kết quả toàn văn.

Bài học tập trung vào **tách filtering khỏi ranking** bằng `bool.filter`, `must`, `should` và `constant_score`. Sau khi học, bạn có thể:

1. Phân biệt query context và filter context.
2. Đặt `term`, `range`, `exists`, điều kiện boolean và ngày tháng vào filter khi chỉ cần xác định document có đạt điều kiện hay không.
3. Dùng `must`/`should` cho full-text relevance và các tín hiệu cần đóng góp vào `_score`.
4. Giải thích `constant_score` gán điểm cố định cho mọi document khớp filter.
5. Kết hợp điểm BM25 với một bonus cố định bằng `constant_score` trong `bool.should`.
6. Nhận biết vì sao `constant_score` đặt bên trong `bool.filter` không làm tăng điểm.
7. Kiểm tra `_score`, dùng `_explain`/`profile`, và lựa chọn sort theo score hay field.
8. Tích hợp query kết hợp vào Java API Client/Spring Data Elasticsearch mà vẫn giữ điều kiện bảo mật ở backend.

> **Nguyên tắc:** Dùng `filter` cho điều kiện đúng/sai của nghiệp vụ; dùng `must` hoặc `should` cho tín hiệu cần ảnh hưởng relevance. `constant_score` hữu ích khi muốn một điều kiện lọc đóng góp **một mức điểm cố định** trong một truy vấn có scoring.

## 2. Query context và filter context

Elasticsearch Query DSL có hai ngữ cảnh thực thi quan trọng.

### 2.1. Query context: document khớp và được tính điểm

Trong query context, Elasticsearch đánh giá document phù hợp với điều kiện đến mức nào và tính `_score`. Những query như `match`, `multi_match`, `match_phrase` thường được dùng ở ngữ cảnh này.

Ví dụ:

~~~http
GET /catalog-products/_search
{
  "query": {
    "match": {
      "description": "tai nghe bluetooth chống ồn"
    }
  }
}
~~~

Tài liệu chứa nhiều term có giá trị, term hiếm hoặc phù hợp tốt với truy vấn có thể nhận score cao hơn tùy similarity, analyzer và cấu trúc query. `_score` là điểm xếp hạng tương đối trong ngữ cảnh truy vấn; nó **không phải xác suất** hay phần trăm độ giống nhau.

### 2.2. Filter context: chỉ kiểm tra có khớp hay không

Trong filter context, Elasticsearch xác định document có thỏa điều kiện hay không, không tính relevance score cho điều kiện đó. Filter phù hợp với các field có ngữ nghĩa cấu trúc:

- `category = audio`
- `available = true`
- `price_minor <= 2000000`
- `created_at` nằm trong một khoảng thời gian.
- `tenant_id` bằng tenant đã được backend xác thực.
- Field tồn tại hoặc không tồn tại.

Ví dụ:

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } },
        { "range": { "price_minor": { "lte": 2000000 } } }
      ]
    }
  }
}
~~~

Document phải thỏa cả ba filter. Các điều kiện này không đóng góp điểm relevance; khi truy vấn chỉ có filter, kết quả thường có `_score` bằng 0.

### 2.3. Bảng so sánh

| Tiêu chí | Query context | Filter context |
|---|---|---|
| Mục tiêu | Đánh giá mức độ phù hợp | Kiểm tra điều kiện đúng/sai |
| Tính `_score` | Có | Không |
| Thường dùng cho | Full-text, phrase, tín hiệu ranking | Keyword, boolean, range, date, tenant |
| Ví dụ | `match`, `multi_match` trong `must` | `term`, `range` trong `filter` |
| Có thể ảnh hưởng số hit | Có | Có |
| Có thể ảnh hưởng thứ tự theo relevance | Có | Không trực tiếp |
| Khả năng cache | Có các cơ chế cache query theo điều kiện; không mặc định mọi query đều được cache | Nhiều filter có thể đủ điều kiện cho node query cache |

Điểm quan trọng: **filter vẫn quyết định document có được trả về hay không**. “Không tính score” không có nghĩa filter chỉ là gợi ý hoặc có thể bỏ qua.

## 3. Vì sao cần tách filter khỏi ranking?

Giả sử người dùng tìm “tai nghe bluetooth chống ồn”, đồng thời chọn:

- Danh mục `audio`.
- Giá tối đa 2.000.000 đồng.
- Chỉ hiển thị sản phẩm còn hàng.

Câu truy vấn văn bản nên quyết định sản phẩm nào liên quan nhất. Category, price và available chỉ giới hạn tập ứng viên.

Nếu đưa tất cả vào `must`, các điều kiện keyword/range cũng chạy trong query context và có thể đóng góp điểm. Điều đó thường không đem lại ý nghĩa xếp hạng hữu ích: một sản phẩm không nên đứng cao hơn chỉ vì giá của nó nằm sát một ngưỡng hoặc vì một giá trị boolean được tính điểm.

Thiết kế rõ ràng hơn:

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": "tai nghe bluetooth chống ồn"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } },
        { "range": { "price_minor": { "lte": 2000000 } } }
      ]
    }
  }
}
~~~

Ở đây:

- `must` yêu cầu nội dung phải khớp và đóng góp score.
- `filter` yêu cầu document thỏa danh mục, tồn kho và giá.
- Elasticsearch xếp hạng các document đã thỏa cả nội dung lẫn filter theo điểm của query scoring.

### 3.1. Tách điều kiện không có nghĩa luôn nhanh hơn trong mọi workload

Filter context thường có lợi vì không cần tính relevance cho từng điều kiện và một số filter có thể được cache. Tuy nhiên, hiệu năng thực tế phụ thuộc cardinality, selectivity, số shard, kích thước segment, cache, cách phân bố dữ liệu và phần còn lại của query.

Không nên biến “đưa vào filter” thành quy tắc tối ưu hóa mù quáng. Trước hết hãy đặt đúng ngữ nghĩa; sau đó đo latency, throughput và tài nguyên trên workload thật.

## 4. `bool` query: kết hợp ranking và điều kiện bắt buộc

`bool` query là công cụ chính để phối hợp các điều kiện.

| Clause | Bắt buộc khớp? | Đóng góp `_score`? | Ngữ nghĩa |
|---|---|---|---|
| `must` | Có | Có | Query phải khớp và có thể ảnh hưởng ranking |
| `filter` | Có | Không | Điều kiện cấu trúc, không tính relevance |
| `should` | Tùy ngữ cảnh và `minimum_should_match` | Có nếu khớp | Tín hiệu bổ sung hoặc điều kiện tùy chọn |
| `must_not` | Không được khớp | Không | Loại document khỏi tập kết quả |

### 4.1. `must`: điều kiện nội dung bắt buộc

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ]
    }
  }
}
~~~

Document phải khớp full-text. Score của `match` được dùng trong ranking.

### 4.2. `filter`: điều kiện nghiệp vụ bắt buộc

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } }
      ]
    }
  }
}
~~~

Document phải thuộc category audio và còn hàng. Không có yêu cầu xếp hạng theo hai điều kiện này.

### 4.3. `must_not`: loại trừ

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "description": "tai nghe" } }
      ],
      "must_not": [
        { "term": { "status": "discontinued" } }
      ]
    }
  }
}
~~~

`must_not` chạy trong filter context. Document có trạng thái discontinued bị loại khỏi kết quả và điều kiện loại trừ không cộng hoặc trừ score.

### 4.4. `should`: tín hiệu ranking bổ sung

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ],
      "should": [
        { "term": { "brand": "Acme" } }
      ]
    }
  }
}
~~~

Vì query có `must`, `should` mặc định thường là tùy chọn (`minimum_should_match` mặc định là 0). Document của brand Acme được cộng điểm từ clause `should`, nhưng document brand khác vẫn có thể được trả về nếu thỏa `must`.

Nếu bool query chỉ có `should` và không có `must` hoặc `filter`, mặc định cần khớp ít nhất một `should`. Khi cần ngữ nghĩa khác, đặt rõ `minimum_should_match`.

## 5. `constant_score` là gì?

`constant_score` bao một query ở filter context và gán **một điểm cố định** cho mọi document khớp filter đó. Query con bên trong `filter` chỉ quyết định document có khớp hay không; `boost` của `constant_score` quyết định điểm cố định được gán.

Cấu trúc:

~~~json
{
  "constant_score": {
    "filter": {
      "term": {
        "featured": true
      }
    },
    "boost": 2.0
  }
}
~~~

Trong ví dụ:

- Document có `featured: true` sẽ khớp.
- Document không có giá trị true sẽ không khớp.
- Mọi document khớp nhận điểm cố định theo `boost` (ở đây là 2.0).
- Điểm này không phụ thuộc term frequency hay inverse document frequency của field `featured`.

Nếu bỏ `boost`, giá trị mặc định là 1.0.

### 5.1. `constant_score` độc lập

~~~http
GET /catalog-products/_search
{
  "query": {
    "constant_score": {
      "filter": {
        "term": {
          "category": "audio"
        }
      },
      "boost": 1.5
    }
  }
}
~~~

Tất cả sản phẩm audio khớp điều kiện và nhận cùng một score cố định. Nếu không có query scoring khác, kết quả không được xếp hạng theo mức độ liên quan văn bản. Thứ tự giữa các document cùng điểm có thể phụ thuộc tie-breaker hoặc sort được chỉ định.

Dùng cách này khi muốn tìm tập document theo điều kiện và chủ đích cho tất cả document một mức điểm như nhau.

### 5.2. `constant_score` không thay thế `bool.filter`

Nếu chỉ muốn giới hạn document theo category, thường dùng `bool.filter`:

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } }
      ]
    }
  }
}
~~~

Dùng `constant_score` khi thực sự muốn điều kiện lọc tạo một score cố định. Nếu mục tiêu chỉ là lọc và không cần score, `bool.filter` là lựa chọn trực tiếp hơn (các hit thường có `_score` bằng 0). Dùng `constant_score` độc lập khi downstream cần một điểm không đổi cho mọi hit khớp, dù điểm đó không biểu thị mức độ liên quan văn bản.

## 6. Kết hợp BM25 với bonus cố định bằng `constant_score`

Một trường hợp hữu ích là muốn kết quả vẫn được xếp hạng theo full-text relevance, nhưng sản phẩm nổi bật nhận thêm một bonus cố định.

Giả sử mapping có field `featured` kiểu boolean. Query:

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": {
              "query": "tai nghe bluetooth chống ồn",
              "operator": "or"
            }
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } },
        { "range": { "price_minor": { "lte": 2000000 } } }
      ],
      "should": [
        {
          "constant_score": {
            "filter": {
              "term": {
                "featured": true
              }
            },
            "boost": 2.0
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

Cách đọc:

1. `must` yêu cầu tên sản phẩm khớp truy vấn và đóng góp điểm relevance.
2. `filter` giới hạn category, trạng thái tồn kho và giá.
3. `should` chứa `constant_score`; sản phẩm featured nhận thêm một điểm cố định 2.0 khi điều kiện đúng.
4. `minimum_should_match: 0` làm rõ rằng featured chỉ là tín hiệu ưu tiên, không phải điều kiện bắt buộc.

Trong bool query, score của các clause scoring khớp được kết hợp theo quy tắc của bool query (thông thường là cộng). Vì vậy điểm cuối có thể phản ánh cả full-text relevance lẫn bonus cố định. Hãy kiểm tra score thực tế và hiệu chỉnh boost bằng dữ liệu đánh giá.

### 6.1. Khi nào nên dùng bonus cố định?

Phù hợp khi:

- Có cờ `featured` do nghiệp vụ quản lý và muốn cộng mức ưu tiên nhất quán.
- Có tài liệu được biên tập/đánh dấu chính thức, cần một bonus rõ ràng.
- Một điều kiện đúng/sai nên tác động đến ranking nhưng không cần tính mức độ phù hợp theo term.

Không phù hợp khi:

- Tín hiệu có nhiều mức độ, ví dụ mức độ phổ biến tăng liên tục theo lượt mua.
- Muốn decay theo thời gian hoặc khoảng cách.
- Cần kết hợp nhiều feature có phân phối khác nhau.
- Bonus cố định quá lớn có thể đẩy document kém liên quan lên trên document phù hợp.

Với các trường hợp phức tạp hơn, cân nhắc `function_score`, `rank_feature`, rescore hoặc hệ thống reranking chuyên biệt; phải đánh giá thêm chi phí và độ ổn định.

### 6.2. Vì sao không đặt `constant_score` trong `filter` để cộng điểm?

Ví dụ:

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ],
      "filter": [
        {
          "constant_score": {
            "filter": {
              "term": {
                "featured": true
              }
            },
            "boost": 10.0
          }
        }
      ]
    }
  }
}
~~~

Ở đây toàn bộ clause `filter` chạy trong filter context. Score của `constant_score` nằm bên trong bị bỏ qua bởi ngữ cảnh cha; boost 10.0 không cộng vào `_score` cuối. Nếu muốn bonus, đặt `constant_score` trong `should` hoặc `must` ở scoring context tùy ý nghĩa. Với bonus tùy chọn, `should` thường rõ ràng hơn.

## 7. Lab: catalog với full-text và điều kiện cấu trúc

### 7.1. Tạo index

~~~http
PUT /catalog-compound-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "price_minor": { "type": "long" },
      "available": { "type": "boolean" },
      "featured": { "type": "boolean" },
      "created_at": { "type": "date" }
    }
  }
}
~~~

Replica bằng 0 chỉ phù hợp lab một data node. Trong production, chọn replica theo availability và capacity.

### 7.2. Nạp document mẫu

~~~http
PUT /catalog-compound-lab/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây có chống ồn chủ động",
  "category": "audio",
  "brand": "Acme",
  "price_minor": 1590000,
  "available": true,
  "featured": true,
  "created_at": "2026-11-20T09:00:00Z"
}
~~~

~~~http
PUT /catalog-compound-lab/_doc/P002?refresh=wait_for
{
  "product_id": "P002",
  "name": "Tai nghe Bluetooth thể thao",
  "description": "Tai nghe chống nước dành cho chạy bộ",
  "category": "audio",
  "brand": "RunSound",
  "price_minor": 1190000,
  "available": true,
  "featured": false,
  "created_at": "2026-11-21T09:00:00Z"
}
~~~

~~~http
PUT /catalog-compound-lab/_doc/P003?refresh=wait_for
{
  "product_id": "P003",
  "name": "Loa Bluetooth mini",
  "description": "Loa di động kết nối Bluetooth và pin sạc",
  "category": "speaker",
  "brand": "Acme",
  "price_minor": 790000,
  "available": true,
  "featured": true,
  "created_at": "2026-11-22T09:00:00Z"
}
~~~

~~~http
PUT /catalog-compound-lab/_doc/P004?refresh=wait_for
{
  "product_id": "P004",
  "name": "Tai nghe có dây",
  "description": "Tai nghe chụp tai dùng jack âm thanh",
  "category": "audio",
  "brand": "SoundPro",
  "price_minor": 490000,
  "available": false,
  "featured": false,
  "created_at": "2026-11-23T09:00:00Z"
}
~~~

### 7.3. Chỉ dùng filter

~~~http
GET /catalog-compound-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } },
        { "range": { "price_minor": { "lte": 2000000 } } }
      ]
    }
  }
}
~~~

Kết quả dự kiến có P001 và P002. P003 bị loại vì category speaker; P004 bị loại vì không available. Các hit không được xếp hạng theo full-text relevance vì query chỉ có filter.

### 7.4. Full-text cộng filter

~~~http
GET /catalog-compound-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": {
              "query": "tai nghe bluetooth chống ồn",
              "operator": "or"
            }
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } },
        { "range": { "price_minor": { "lte": 2000000 } } }
      ]
    }
  }
}
~~~

P001 có nhiều term liên quan hơn P002 trong dữ liệu mẫu và có thể được xếp hạng cao hơn. Kết quả thực tế phụ thuộc analyzer và scoring; không dùng ví dụ nhỏ để khẳng định một thứ hạng cố định trên mọi phiên bản.

### 7.5. Thêm bonus cố định cho featured

~~~http
GET /catalog-compound-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": {
              "query": "tai nghe bluetooth chống ồn",
              "operator": "or"
            }
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } },
        { "range": { "price_minor": { "lte": 2000000 } } }
      ],
      "should": [
        {
          "constant_score": {
            "filter": {
              "term": {
                "featured": true
              }
            },
            "boost": 2.0
          }
        }
      ]
    }
  }
}
~~~

So sánh `_score` của P001 và P002 trước/sau khi thêm `constant_score`. P001 được cộng bonus vì `featured=true`; P002 không nhận bonus. Cả hai vẫn phải thỏa `must` và `filter`.

### 7.6. Chỉ constant score, không full-text relevance

~~~http
GET /catalog-compound-lab/_search
{
  "query": {
    "constant_score": {
      "filter": {
        "bool": {
          "filter": [
            { "term": { "category": "audio" } },
            { "term": { "available": true } }
          ]
        }
      },
      "boost": 1.25
    }
  }
}
~~~

Mọi document audio còn hàng nhận cùng score 1.25. Nếu sản phẩm cần xếp theo ngày cập nhật hoặc giá, hãy khai báo sort rõ ràng thay vì kỳ vọng constant score tạo thứ tự có ý nghĩa.

## 8. Filter, cache và hiệu năng

### 8.1. Node query cache không phải cache mọi filter

Elasticsearch có node query cache cho một số query chạy trong filter context. Cache được quản lý theo segment và có chính sách/heuristic để quyết định query nào đủ điều kiện và có ích để cache.

Không nên khẳng định:

- Mọi `term`/`range` filter đều được cache.
- Một filter được cache mãi mãi bất kể segment merge hoặc refresh.
- Cache luôn làm query nhanh hơn trong mọi tình huống.
- `constant_score` tự động tạo một cache riêng cho mỗi request.

Query cache là cơ chế tối ưu hóa nội bộ; hãy viết query đúng ngữ nghĩa trước, rồi quan sát cache hit/miss và latency nếu cần tối ưu.

### 8.2. Node query cache khác request cache

| Cơ chế | Phạm vi/ý nghĩa |
|---|---|
| Node query cache | Cache kết quả một số query/filter theo segment trên node |
| Shard request cache | Cache kết quả request tìm kiếm ở cấp shard trong những điều kiện phù hợp; thường hữu ích với truy vấn aggregation và `size: 0` |
| Application cache | Cache do ứng dụng quản lý, cần tự xử lý key, invalidation, quyền và độ tươi |

Không nhầm `filter context` với `request_cache=true`. Hai cơ chế có mục đích và điều kiện hoạt động khác nhau.

### 8.3. Selectivity và thứ tự điều kiện

Không cần tự sắp xếp các phần tử trong mảng `filter` theo selectivity để buộc Elasticsearch thực thi đúng thứ tự. Query optimizer có thể thay đổi cách thực thi. Hãy tập trung vào:

- Field có mapping đúng (`keyword`, numeric, date, boolean).
- Filter có ngữ nghĩa đúng và không chuyển kiểu ngoài ý muốn.
- Tránh query quá rộng hoặc wildcard tốn kém nếu có giải pháp mapping tốt hơn.
- Số shard và dữ liệu phân bố hợp lý.
- Đo workload thực tế thay vì dựa vào cảm tính.

### 8.4. Filter có thể giảm chi phí scoring

Nếu một điều kiện chỉ là “giá dưới ngưỡng”, đưa nó vào filter giúp tránh tính điểm cho điều kiện đó. Tuy nhiên, phần query scoring chính vẫn phải được xử lý trên tập document phù hợp. Lợi ích tổng thể phụ thuộc selectivity, mapping và cấu trúc query.

## 9. `post_filter` và aggregation: một khác biệt cần biết

Trong truy vấn có faceted navigation, đôi khi muốn aggregation hiển thị số lượng theo toàn bộ kết quả tìm kiếm cơ sở, nhưng hits được lọc thêm theo lựa chọn người dùng.

- `query.bool.filter` giới hạn cả hits lẫn aggregation.
- `post_filter` chỉ lọc hits sau khi aggregation đã được tính từ tập document phù hợp với query.

Ví dụ khái niệm:

~~~http
GET /catalog-compound-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "aggs": {
    "categories": {
      "terms": {
        "field": "category"
      }
    }
  },
  "post_filter": {
    "term": {
      "brand": "Acme"
    }
  }
}
~~~

Aggregation `categories` phản ánh tập kết quả của query `match` trước post_filter; hits cuối cùng còn bị giới hạn theo brand Acme. Nếu đưa brand vào `query.bool.filter`, aggregation cũng bị giới hạn theo brand. Chọn cách nào tùy UX facet mà sản phẩm muốn.

Không dùng `post_filter` như một cơ chế bảo mật: nếu aggregation hiển thị dữ liệu ngoài phạm vi quyền của người dùng, việc lọc hits sau aggregation không bảo vệ được dữ liệu đó.

## 10. Sort, `_score` và constant score

### 10.1. Sort theo relevance

Nếu không chỉ định sort, Elasticsearch thường sắp xếp theo `_score` giảm dần. Trong query kết hợp, điểm có thể bao gồm các scoring clause như `match` và bonus từ `constant_score` đặt trong `should`.

### 10.2. Sort theo field

Ví dụ:

~~~http
GET /catalog-compound-lab/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "filter": [
        { "term": { "available": true } }
      ]
    }
  },
  "sort": [
    { "price_minor": "asc" }
  ]
}
~~~

Khi sort theo field, thứ tự được quyết định bởi giá, không phải `_score` trước. Nếu muốn relevance trước rồi giá làm tie-breaker, khai báo:

~~~json
{
  "sort": [
    { "_score": "desc" },
    { "price_minor": "asc" }
  ]
}
~~~

Đừng kỳ vọng `constant_score` thay đổi thứ tự nếu query lại sort theo field khác mà không có `_score` trong danh sách sort.

### 10.3. Tie-breaker khi nhiều document có cùng score

Nếu chỉ dùng `constant_score`, mọi document khớp có cùng score. Thứ tự giữa chúng không thể hiện relevance. Có thể thêm sort theo `created_at`, `price_minor` hoặc một field ổn định khác theo yêu cầu sản phẩm.

Với pagination sâu, cân nhắc `search_after` và một sort có tie-breaker ổn định. Không dùng `_score` làm định danh duy nhất vì nhiều document có thể bằng điểm.

## 11. Giải thích và đo query

### 11.1. `_explain`

Dùng `_explain` để xem document cụ thể khớp query nào và score được hình thành ra sao:

~~~http
GET /catalog-compound-lab/_explain/P001
{
  "query": {
    "bool": {
      "must": [
        { "match": { "description": "tai nghe bluetooth chống ồn" } }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } }
      ],
      "should": [
        {
          "constant_score": {
            "filter": {
              "term": { "featured": true }
            },
            "boost": 2.0
          }
        }
      ]
    }
  }
}
~~~

So sánh P001 (featured) với P002 (không featured). Explanation giúp xác nhận bonus có đóng góp score và filter có được thỏa hay không.

### 11.2. `_profile`

~~~http
GET /catalog-compound-lab/_search
{
  "profile": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "description": "tai nghe bluetooth chống ồn" } }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } }
      ]
    }
  }
}
~~~

Profile cho biết các pha xử lý query trên shard, hữu ích khi điều tra query tốn thời gian. Nó có overhead và không thay thế benchmark end-to-end; không bật cho mọi request production.

### 11.3. Đọc response

Kiểm tra:

- `hits.total.value` và `hits.total.relation`.
- `hits.hits[]._id`, `_source`, `_score`.
- `timed_out` và `_shards.failed`.
- `took` và latency end-to-end từ ứng dụng.
- Aggregation có đang dùng tập document trước hay sau filter dự kiến không.
- Sort có ưu tiên `_score` hay field nghiệp vụ.

HTTP 200 không bảo đảm kết quả hoàn chỉnh nếu `timed_out: true` hoặc shard bị lỗi.

## 12. Bảo mật và tính đúng đắn của điều kiện filter

Một filter có thể giới hạn kết quả theo tenant, owner hoặc quyền truy cập, nhưng **việc đặt tenant condition trong Query DSL không tự biến nó thành authorization an toàn** nếu client được tự do sửa query.

Ví dụ backend phải lấy tenant từ security context đã xác thực:

~~~http
GET /tenant-documents/_search?routing=tenant-a
{
  "query": {
    "bool": {
      "must": [
        { "match": { "content": "hợp đồng" } }
      ],
      "filter": [
        { "term": { "tenant_id": "tenant-a" } }
      ]
    }
  }
}
~~~

`tenant-a` trong ví dụ phải do backend xác định sau xác thực/ủy quyền, không được tin trực tiếp từ tham số người dùng. Routing chỉ tối ưu shard được truy vấn; nó không phải ranh giới bảo mật. Cần kiểm soát quyền ở tầng ứng dụng và/hoặc cơ chế security phù hợp của Elasticsearch.

Tương tự, filter theo `status`, `owner_id` hoặc `visibility` cần được áp dụng server-side cho mọi endpoint có thể trả dữ liệu. Đừng để một endpoint export/aggregation bỏ qua điều kiện quyền mà endpoint search chính có áp dụng.

## 13. Tích hợp Java và Spring Boot

### 13.1. Elasticsearch Java API Client

Ví dụ dưới đây minh họa query có full-text, filter cấu trúc và bonus constant score. Các builder method có thể thay đổi giữa phiên bản client; kiểm tra dependency dự án trước khi sử dụng.

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.query_dsl.Operator;

import java.io.IOException;

public class CatalogSearchGateway {
    private final ElasticsearchClient client;

    public CatalogSearchGateway(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> search(String userQuery)
            throws IOException {
        if (userQuery == null || userQuery.isBlank()) {
            throw new IllegalArgumentException("Query must not be blank");
        }

        return client.search(s -> s
            .index("catalog-products-read")
            .query(q -> q.bool(b -> b
                .must(m -> m.match(mm -> mm
                    .field("name")
                    .query(userQuery)
                    .operator(Operator.Or)
                ))
                .filter(f -> f.term(t -> t
                    .field("category")
                    .value(FieldValue.of("audio"))
                ))
                .filter(f -> f.term(t -> t
                    .field("available")
                    .value(FieldValue.of(true))
                ))
                .filter(f -> f.range(r -> r.number(n -> n
                    .field("price_minor")
                    .lte(2000000.0)
                )))
                .should(sh -> sh.constantScore(cs -> cs
                    .filter(f -> f.term(t -> t
                        .field("featured")
                        .value(FieldValue.of(true))
                    ))
                    .boost(2.0f)
                ))
            ))
            .size(20),
            ProductDocument.class
        );
    }
}
~~~

Phân tách trong code tương ứng:

- `must`: nội dung cần khớp và đóng góp score.
- `filter`: category, available và price chỉ giới hạn tập kết quả.
- `should`: featured là tín hiệu cộng điểm cố định.
- Alias: gateway không phụ thuộc tên index vật lý.

Ứng dụng thực tế cần lấy tenant/owner từ security context, giới hạn query length, timeout, xử lý shard failures và ghi metrics mà không log dữ liệu nhạy cảm.

### 13.2. Spring Data Elasticsearch

Với Spring Data Elasticsearch, có thể dùng `NativeQuery` và `ElasticsearchOperations` để xây dựng Query DSL. Ví dụ dưới đây mô tả cấu trúc builder; API/import cụ thể phụ thuộc phiên bản Spring Data:

~~~java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q
        .bool(b -> b
            .must(m -> m
                .match(mm -> mm
                    .field("name")
                    .query("tai nghe bluetooth")
                )
            )
            .filter(f -> f
                .term(t -> t
                    .field("category")
                    .value("audio")
                )
            )
            .filter(f -> f
                .term(t -> t
                    .field("available")
                    .value(true)
                )
            )
        )
    )
    .withMaxResults(20)
    .build();

SearchHits<ProductDocument> hits =
    elasticsearchOperations.search(query, ProductDocument.class);
~~~

Nếu cần `constant_score`, xây dựng query bằng native Query DSL/builder tương ứng với phiên bản. Không chuyển mọi điều kiện vào `must` chỉ vì code builder dễ viết hơn.

## 14. Anti-pattern và cách khắc phục

| Anti-pattern | Vấn đề | Cách sửa |
|---|---|---|
| Đưa category, boolean, range vào `must` chỉ để lọc | Các điều kiện không cần relevance lại tham gia scoring | Chuyển sang `filter` |
| Đưa full-text `match` vào `filter` | Mất relevance score của văn bản | Đặt vào `must` hoặc `should` tùy yêu cầu |
| Dùng `constant_score` cho mọi full-text query | Mọi document khớp có điểm như nhau, mất xếp hạng BM25 | Giữ full-text query trong scoring context |
| Đặt `constant_score` trong `bool.filter` nhưng mong boost | Filter context bỏ qua score của clause con | Đặt trong `should`/`must` nếu muốn score đóng góp |
| Boost constant quá lớn | Document nổi bật nhưng không liên quan có thể vượt kết quả phù hợp | Đánh giá boost trên gold set và top-k |
| Dùng `should` làm điều kiện bắt buộc mà quên ngưỡng | Khi có `must`/`filter`, `should` có thể chỉ là tùy chọn | Đặt bool-level `minimum_should_match` |
| Cho client tự truyền tenant filter | Người dùng có thể sửa điều kiện và đọc dữ liệu ngoài quyền | Xây dựng filter từ security context server-side |
| Cho rằng mọi filter đều được cache | Kỳ vọng hiệu năng sai | Đo query cache và workload thật |
| Nhầm node query cache với request cache | Chọn sai cơ chế tối ưu | Hiểu phạm vi và điều kiện từng cache |
| Sort theo giá nhưng mong `_score` vẫn đứng đầu | Field sort quyết định thứ tự | Thêm `_score` vào sort nếu cần |
| Chỉ nhìn `_score` và gọi đó là xác suất | Diễn giải sai relevance | Dùng metrics relevance và nhãn đánh giá |
| Dùng filter để ẩn dữ liệu trong aggregation nhưng không kiểm tra quyền | Facet/export có thể làm lộ dữ liệu | Áp dụng authorization server-side cho cả hits và aggs |

## 15. Quy trình thiết kế query trong ứng dụng

Một quy trình thực tế:

1. Liệt kê điều kiện nào **bắt buộc** và điều kiện nào chỉ **ưu tiên**.
2. Phân loại field: `text`, `keyword`, boolean, numeric, date, vector.
3. Đưa full-text relevance vào `must` hoặc `should`.
4. Đưa category, price, status, tenant và date range vào `filter`.
5. Dùng `must_not` cho điều kiện loại trừ.
6. Chỉ dùng `constant_score` khi một điều kiện đúng/sai cần đóng góp mức điểm cố định.
7. Kiểm tra mặc định của `should` và đặt `minimum_should_match` khi cần.
8. Xác định sort theo `_score`, field hay kết hợp cả hai.
9. Kiểm tra aggregation có cần chịu ảnh hưởng của filter hay không; cân nhắc `post_filter` nếu facet cần tập khác.
10. Đánh giá relevance, latency và quyền truy cập trước khi triển khai.

### 15.1. Ma trận quyết định nhanh

| Câu hỏi | Lựa chọn thường phù hợp |
|---|---|
| Người dùng cần tìm nội dung gần với câu hỏi? | `match` trong `must` |
| Giá phải nhỏ hơn ngưỡng? | `range` trong `filter` |
| Chỉ lấy document đang active? | `term` trong `filter` |
| Không lấy document đã xóa? | `must_not` trong bool |
| Brand được ưu tiên nhưng không bắt buộc? | `should` |
| Cờ featured cộng đúng một mức điểm? | `constant_score` trong `should` |
| Mọi document đạt filter có điểm giống nhau? | `constant_score` ở top-level |
| Điều kiện chỉ giới hạn hits, aggregation vẫn cần tập rộng hơn? | `post_filter` |
| Điều kiện tenant/owner là quyền truy cập? | Server-side authorization + filter phù hợp; không tin client |

## 16. Bài tập thực hành

### Bài 1 — Phân loại query clause

Với tìm kiếm catalog, phân loại các điều kiện sau vào `must`, `filter`, `should` hoặc `must_not`:

- Tên sản phẩm liên quan “tai nghe bluetooth”.
- Danh mục audio.
- Giá không quá 2.000.000.
- Chỉ lấy sản phẩm còn hàng.
- Không lấy sản phẩm discontinued.
- Ưu tiên brand Acme.
- Featured được cộng một bonus cố định.

Giải thích điều kiện nào ảnh hưởng `_score`.

### Bài 2 — So sánh query context và filter context

Viết hai truy vấn tương đương về tập document:

1. Dùng `bool.must` với `term category=audio`.
2. Dùng `bool.filter` với cùng điều kiện.

Kiểm tra `_score` và giải thích tại sao filter phù hợp hơn khi category chỉ là điều kiện nghiệp vụ.

### Bài 3 — Constant score độc lập

Tạo truy vấn `constant_score` lọc sản phẩm audio còn hàng với boost 1.5. Kiểm tra score của mọi hit. Sau đó thêm sort theo `price_minor` và giải thích vì sao thứ tự không còn dựa trên score.

### Bài 4 — Bonus featured

Viết query gồm `must match name`, filter category/available/price và `should constant_score` cho `featured=true` với boost 2.0. So sánh `_score` của document featured và non-featured; dùng `_explain` xác minh bonus.

### Bài 5 — Đặt sai constant_score

Đặt `constant_score` trong `bool.filter` với boost 10.0. Kiểm tra `_score` cuối và giải thích vì sao bonus không được cộng. Chuyển clause sang `should` và chạy lại.

### Bài 6 — `should` mặc định

Tạo bool query có `must`, `filter` và hai `should`. Không khai báo `minimum_should_match`, rồi kiểm tra document không khớp should vẫn có thể được trả về. Sau đó đặt `minimum_should_match: 1` và so sánh.

### Bài 7 — Facet và post_filter

Tạo aggregation đếm category cho truy vấn text. So sánh đưa brand vào `bool.filter` với đưa brand vào `post_filter`. Giải thích tập document được dùng để tính aggregation ở mỗi trường hợp.

### Bài 8 — Đánh giá ranking

Tạo gold set tối thiểu 30 truy vấn. So sánh:
- Full-text + filter.
- Full-text + filter + constant-score featured bonus.
- Full-text + filter + boost brand bằng `should`.

Đo Precision@10, MRR/nDCG, P95/P99 và số lượng kết quả. Xác định mức boost không làm kết quả ít liên quan vượt lên quá cao.

### Bài 9 — Tích hợp Java/Spring

Thiết kế `CatalogSearchGateway` có query full-text, filter theo tenant/category/price, bonus featured và sort theo relevance. Nêu cách lấy tenant từ security context, kiểm tra shard failures, giới hạn query và viết test tích hợp.

## 17. Kiến thức cần ghi nhớ

- **Query context** vừa xác định document khớp vừa tính `_score`; phù hợp full-text relevance.
- **Filter context** chỉ xác định document có thỏa điều kiện hay không; phù hợp category, boolean, tenant, range và date.
- `bool.must` và `bool.should` có thể đóng góp score; `bool.filter` và `must_not` không đóng góp score.
- **`constant_score`** chạy query con trong filter context rồi gán điểm cố định cho document khớp.
- Muốn một điều kiện filter cộng bonus cố định vào ranking, đặt `constant_score` trong `bool.should` hoặc scoring context phù hợp.
- Đặt `constant_score` bên trong `bool.filter` sẽ bỏ qua điểm của nó; boost không được cộng vào score cuối.
- Khi bool có `must`/`filter`, `should` mặc định thường tùy chọn; dùng `minimum_should_match` nếu cần điều kiện bắt buộc.
- Node query cache không cache mọi filter và không đồng nghĩa shard request cache.
- `post_filter` tác động hits sau aggregation; phải hiểu rõ khi thiết kế facet và quyền truy cập.
- Sort theo field có thể thay thứ tự relevance; thêm `_score` vào sort nếu muốn ưu tiên relevance trước.
- Filter tenant trong query không tự thay thế authorization; backend phải xác định phạm vi dữ liệu từ danh tính đã xác thực.

Trong ứng dụng Elasticsearch Java/Spring Data, hãy tách rõ **điều kiện lọc**, **tín hiệu xếp hạng** và **quyền truy cập**. Khi ba nhóm này được mô hình hóa đúng, Query DSL dễ đọc hơn, score có ý nghĩa hơn và hành vi tìm kiếm dễ kiểm thử, vận hành hơn.

# Nested query, score_mode và inner_hits

Khi một document chứa mảng object, đôi lúc điều kiện tìm kiếm phải được thỏa mãn **bởi cùng một phần tử trong mảng**. Kiểu mapping **`nested`** giữ ranh giới từng object. **`nested query`** tìm bên trong các object nhưng trả về document cha. **`score_mode`** kết hợp điểm của các object con khớp; **`inner_hits`** cho biết chính xác object con nào đã làm document cha khớp.

Bài thuộc chương **Truy vấn kết hợp** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối mapping, Query DSL, full-text search, relevance scoring, aggregation, tối ưu truy vấn, quản trị shard và Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:
1. Phân biệt `object` và `nested` khi query mảng object.
2. Viết query có nhiều điều kiện phải khớp trên cùng một phần tử.
3. Dùng `score_mode` và `inner_hits` đúng mục đích.
4. Đánh giá chi phí hidden Lucene documents và giới hạn nested mapping.
5. Tích hợp mô hình nested vào Java/Spring Data Elasticsearch.

> Ví dụ dùng Elasticsearch 8.19/9.x. Nested kNN query có giới hạn riêng: chỉ hỗ trợ `score_mode: max` theo tài liệu hiện hành.

## 1. Bài toán: nhiều object nhưng điều kiện phải khớp cùng một object

Một sản phẩm có nhiều đề nghị bán:

```json
{
  "product_id": "camera-1",
  "title": "Máy ảnh du lịch",
  "offers": [
    {"seller": "alice", "region": "VN", "price": 500, "in_stock": false},
    {"seller": "bob", "region": "US", "price": 100, "in_stock": true}
  ]
}
```

Người dùng muốn tìm offer của Alice vừa còn hàng vừa có giá dưới 400. **Không có offer nào thỏa điều kiện.** Alice giá 500 và hết hàng; Bob còn hàng nhưng không phải Alice.

Nếu `offers` là `object` thông thường, các giá trị có thể được index thành các tập độc lập:

```text
offers.seller   = ["alice", "bob"]
offers.price    = [500, 100]
offers.in_stock = [false, true]
```

Query `seller=alice` AND `in_stock=true` AND `price<=400` có thể khớp document vì từng giá trị tồn tại ở đâu đó trong mảng, dù chúng đến từ **hai offer khác nhau**. Đây là false positive.

### 1.1. Mô hình thứ hai có offer hợp lệ

```json
{
  "product_id": "camera-2",
  "title": "Máy ảnh mirrorless",
  "offers": [
    {"seller": "alice", "region": "VN", "price": 300, "in_stock": true},
    {"seller": "bob", "region": "US", "price": 450, "in_stock": false}
  ]
}
```

Document này phải được trả về vì offer đầu tiên thỏa tất cả điều kiện trong cùng object.

### 1.2. Chọn mô hình

| Mô hình | Hành vi | Phù hợp với |
|---|---|---|
| `object` | Các field của object array được index như các giá trị độc lập | Object đơn hoặc mảng không cần ràng buộc cùng phần tử |
| `nested` | Mỗi object được index thành hidden document riêng, giữ ranh giới | Mảng object cần query nhiều thuộc tính trên cùng phần tử |
| `flattened` | Toàn bộ object dùng một field mapping theo keyword semantics | Metadata có nhiều key động và query key/value đơn giản |

Nested tăng số Lucene documents và chi phí query; chỉ dùng khi cần giữ quan hệ phần tử.

## 2. Cơ chế nested

Với `object`, Elasticsearch index field của array object như các giá trị đa trị. Với `nested`, mỗi nested object được index như một **Lucene document ẩn riêng** và liên kết với root document. Root document vẫn là đơn vị được trả về trong search hits.

Ví dụ một sản phẩm có ba offers:

```text
Root document: camera-2
  |
  +-- nested offer #0: seller=alice, price=300
  +-- nested offer #1: seller=bob,   price=450
  +-- nested offer #2: seller=mai,   price=380

Số Lucene documents: 1 root + 3 nested = 4
```

Nested query có ba thành phần:

- `path`: đường dẫn mapping có kiểu `nested`.
- `query`: Query DSL chạy trong phạm vi nested objects thuộc path.
- `score_mode`: cách kết hợp điểm của nested objects khớp thành điểm root.

Nếu ít nhất một nested object khớp, query trả về root parent document. Muốn xem object con khớp, dùng `inner_hits`.

## 3. Khai báo mapping

```http
PUT /catalog_nested_lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": {"type": "keyword"},
      "title": {"type": "text"},
      "category": {"type": "keyword"},
      "offers": {
        "type": "nested",
        "properties": {
          "seller": {"type": "keyword"},
          "region": {"type": "keyword"},
          "price": {"type": "integer"},
          "in_stock": {"type": "boolean"},
          "description": {"type": "text"},
          "rating": {"type": "float"}
        }
      }
    }
  }
}
```

`offers` phải được khai báo `type: nested` trước khi index document. `seller`/`region` dùng keyword, `price` dùng kiểu số, `in_stock` dùng boolean, `description` dùng text. Không thể đổi mapping từ object sang nested trực tiếp trên index đang dùng; cần tạo index mới và reindex.

### 3.1. Kiểm tra mapping

```http
GET /catalog_nested_lab/_mapping
```

Phản hồi cần cho thấy `offers: {"type": "nested", ...}`. Nếu `offers` được map là `object`, nested query vào path này sẽ lỗi; hãy tạo index mới với mapping đúng và reindex dữ liệu.

## 4. Lab dữ liệu: nhiều offers trên cùng sản phẩm

Index ba sản phẩm để kiểm chứng quan hệ giữa các phần tử:

```http
PUT /catalog_nested_lab/_doc/1?refresh=wait_for
{
  "product_id": "camera-1",
  "title": "Máy ảnh du lịch",
  "category": "camera",
  "offers": [
    {
      "seller": "alice",
      "region": "VN",
      "price": 500,
      "in_stock": false,
      "description": "Máy ảnh compact phổ thông",
      "rating": 4.1
    },
    {
      "seller": "bob",
      "region": "US",
      "price": 100,
      "in_stock": true,
      "description": "Máy ảnh mirrorless giá rẻ",
      "rating": 4.8
    }
  ]
}

PUT /catalog_nested_lab/_doc/2?refresh=wait_for
{
  "product_id": "camera-2",
  "title": "Máy ảnh mirrorless",
  "category": "camera",
  "offers": [
    {
      "seller": "alice",
      "region": "VN",
      "price": 300,
      "in_stock": true,
      "description": "Máy ảnh mirrorless dành cho du lịch",
      "rating": 4.7
    },
    {
      "seller": "bob",
      "region": "US",
      "price": 450,
      "in_stock": false,
      "description": "Máy ảnh compact chuyên nghiệp",
      "rating": 4.2
    }
  ]
}

PUT /catalog_nested_lab/_doc/3?refresh=wait_for
{
  "product_id": "lens-1",
  "title": "Ống kính chân dung",
  "category": "lens",
  "offers": [
    {
      "seller": "alice",
      "region": "VN",
      "price": 800,
      "in_stock": true,
      "description": "Ống kính chân dung khẩu lớn",
      "rating": 4.9
    },
    {
      "seller": "mai",
      "region": "VN",
      "price": 380,
      "in_stock": true,
      "description": "Ống kính zoom du lịch",
      "rating": 4.5
    }
  ]
}
```

`refresh=wait_for` giúp các document có thể được tìm thấy sau refresh trong lab. Trong hệ thống ingest lớn, không nên ép refresh cho từng document; hãy dùng bulk và chính sách refresh phù hợp.

## 5. Nested query: điều kiện phải đúng trên cùng phần tử

### 5.1. Tìm offer của Alice còn hàng và giá không quá 400

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "filter": [
            {"term": {"offers.seller": "alice"}},
            {"term": {"offers.in_stock": true}},
            {"range": {"offers.price": {"lte": 400}}}
          ]
        }
      }
    }
  }
}
```

**Kết quả dự kiến:** chỉ có sản phẩm `camera-2`.

- `camera-1` không khớp vì offer Alice giá 500 và hết hàng. Offer Bob rẻ/còn hàng nhưng không phải Alice.
- `camera-2` khớp vì offer Alice có giá 300 và còn hàng.
- `lens-1` không khớp vì offer Alice giá 800; offer Mai giá 380 không phải Alice.

Tất cả điều kiện nằm bên trong **cùng một nested query** với `path: offers`. Vì vậy Elasticsearch đánh giá chúng trên cùng nested object.

### 5.2. Hai nested query riêng có thể khớp hai phần tử khác nhau

Không nên viết hai nested clauses độc lập nếu ý định là hai điều kiện phải nằm trên cùng offer:

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "nested": {
            "path": "offers",
            "query": {
              "term": {
                "offers.seller": "alice"
              }
            }
          }
        },
        {
          "nested": {
            "path": "offers",
            "query": {
              "term": {
                "offers.in_stock": true
              }
            }
          }
        }
      ]
    }
  }
}
```

Cấu trúc này chỉ yêu cầu có ít nhất một offer của Alice và có ít nhất một offer còn hàng. Hai điều kiện có thể do **hai offer khác nhau** thỏa mãn. Do đó `camera-1` vẫn có thể khớp: Alice có offer nhưng hết hàng, Bob có offer còn hàng.

Nếu cần cùng một offer, đặt tất cả điều kiện vào một nested query như ví dụ 5.1. Hai nested query độc lập chỉ đúng khi nghiệp vụ thực sự cho phép hai điều kiện nằm ở các phần tử khác nhau.

### 5.3. Kết hợp query và filter bên trong nested scope

Có thể dùng `must` cho điều kiện có tính relevance và `filter` cho điều kiện cấu trúc:

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "must": [
            {"match": {"offers.description": "mirrorless camera"}}
          ],
          "filter": [
            {"term": {"offers.seller": "alice"}},
            {"term": {"offers.in_stock": true}},
            {"range": {"offers.price": {"lte": 400}}}
          ]
        }
      }
    }
  }
}
```

`must` chạy full-text query trên description của từng nested offer và đóng góp score. `filter` áp điều kiện seller/stock/price mà không đóng góp relevance score. Chỉ offer đồng thời thỏa match và toàn bộ filter được xem là matching nested object.

## 6. `inner_hits`: xem nested object nào đã khớp

Nested query mặc định chỉ trả root document. Nếu giao diện cần hiển thị “vì sao sản phẩm này xuất hiện” hoặc chỉ hiển thị offer đáp ứng bộ lọc, hãy thêm `inner_hits`.

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "filter": [
            {"term": {"offers.seller": "alice"}},
            {"term": {"offers.in_stock": true}},
            {"range": {"offers.price": {"lte": 400}}}
          ]
        }
      },
      "inner_hits": {
        "name": "matching_offers",
        "size": 5,
        "sort": [
          {"offers.price": {"order": "asc"}}
        ]
      }
    }
  }
}
```

Response có cấu trúc khái quát:

```json
{
  "hits": {
    "hits": [
      {
        "_index": "catalog_nested_lab",
        "_id": "2",
        "_score": 0.0,
        "_source": {
          "product_id": "camera-2",
          "title": "Máy ảnh mirrorless",
          "offers": ["... toàn bộ offers của root document ..."]
        },
        "inner_hits": {
          "matching_offers": {
            "hits": {
              "total": {"value": 1, "relation": "eq"},
              "hits": [
                {
                  "_nested": {
                    "field": "offers",
                    "offset": 0
                  },
                  "_source": {
                    "seller": "alice",
                    "region": "VN",
                    "price": 300,
                    "in_stock": true,
                    "description": "Máy ảnh mirrorless dành cho du lịch"
                  }
                }
              ]
            }
          }
        }
      }
    ]
  }
}
```

Đây là response rút gọn để minh họa cấu trúc; metadata như `_score`, `_nested` và `total` phụ thuộc query/phiên bản.

**Phân biệt hai lớp dữ liệu:**

- `hits.hits` ở ngoài là các **root product documents**.
- Kết quả bên trong `inner_hits.matching_offers.hits.hits` là các **nested offer objects** khớp query.

`_nested.offset` cho biết vị trí của object trong mảng gốc. Khi nested nhiều cấp, metadata `_nested` có thể lồng nhau để mô tả đường dẫn và offset của từng cấp.

### 6.1. Vì sao cần inner hits?

Một sản phẩm có thể chứa 20 offers nhưng chỉ có 2 offers thỏa điều kiện. Nếu chỉ trả root `_source`, frontend phải tự lọc lại mảng, dễ tạo khác biệt giữa logic search và logic hiển thị. Inner hits cho biết chính những phần tử đã làm root document khớp, đồng thời cho phép sắp xếp và giới hạn chúng ngay tại search API.

Một số use case:

- Trang sản phẩm: chỉ hiển thị offers còn hàng và nằm trong ngân sách.
- Hồ sơ tuyển dụng: trả ứng viên và các kinh nghiệm phù hợp với bộ lọc.
- Hệ thống đánh giá: trả bài viết và các comment khớp từ khóa.
- Catalog: trả sản phẩm và các biến thể màu/kích cỡ thỏa điều kiện.
## 7. Tùy chỉnh inner hits

### 7.1. Các tham số chính

| Tham số | Tác dụng |
|---|---|
| `name` | Tên inner hit trong response; hữu ích khi một query có nhiều inner-hit definitions |
| `from` | Vị trí bắt đầu lấy inner hits cho mỗi root hit |
| `size` | Số nested hits tối đa cho mỗi root hit; mặc định là 3 |
| `sort` | Thứ tự sắp xếp nested hits; mặc định theo score |
| `_source` | Lọc các field cần trả về từ nested source |
| `highlight` | Đánh dấu đoạn văn bản khớp trong nested field |
| `explain` | Trả chi tiết lý do tính điểm cho inner hit |
| `fields` / `docvalue_fields` | Lấy field phù hợp để hiển thị hoặc xử lý |
| `stored_fields` / `script_fields` | Cơ chế lấy dữ liệu bổ sung khi mapping/use case hỗ trợ |

### 7.2. Phân trang inner hits

`size` của search root và `size` trong inner hits là **hai giới hạn độc lập**:

```http
GET /catalog_nested_lab/_search
{
  "size": 10,
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "term": {
          "offers.in_stock": true
        }
      },
      "inner_hits": {
        "name": "available_offers",
        "from": 0,
        "size": 2
      }
    }
  }
}
```

Trong ví dụ:

- `size: 10` ở root giới hạn tối đa 10 sản phẩm.
- `inner_hits.size: 2` giới hạn tối đa 2 offers khớp cho **mỗi sản phẩm**.
- `inner_hits.from` là offset của offers trong từng root hit, không phải offset của root product.

Nếu có nhiều root hits, số lượng inner hits tổng cộng có thể lớn hơn nhiều so với `size` root. Hãy giới hạn inner-hit size và số root hits để tránh response khổng lồ.

### 7.3. Sắp xếp nested hits

Mặc định inner hits được sắp xếp theo score. Với truy vấn filter-only, các nested hits có thể không có score hữu ích; nên sắp xếp theo field nghiệp vụ:

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "term": {
          "offers.in_stock": true
        }
      },
      "inner_hits": {
        "name": "cheapest_available",
        "size": 3,
        "sort": [
          {
            "offers.price": {
              "order": "asc"
            }
          },
          {
            "offers.rating": {
              "order": "desc"
            }
          }
        ]
      }
    }
  }
}
```

Đây là thứ tự các **nested offers** trong mỗi product hit. Nếu muốn sắp xếp chính root products theo một field nested, cần cấu hình nested sort ở phần sort root; inner-hit sort không tự thay đổi thứ tự root hits.

### 7.4. Source filtering và chi phí trích xuất

Nested documents không có một `_source` độc lập. `_source` được lưu ở root document; để trả `_source` của từng inner hit, Elasticsearch phải đọc/parse root source và trích phần nested tương ứng.

Vì vậy, nhiều nested hits với source lớn có thể làm tăng thời gian search. Hãy:

- Chỉ yêu cầu field thực sự cần dùng.
- Giới hạn `inner_hits.size`.
- Nếu phù hợp, tắt source của inner hits và dùng `docvalue_fields` cho field có doc values.
- Tránh highlight/explain cho mọi inner hit trên truy vấn production có lưu lượng cao nếu không cần.
- Đo latency và kích thước response với dữ liệu thực.

Ví dụ chỉ lấy doc values, không trích source:

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "term": {
          "offers.seller": "alice"
        }
      },
      "inner_hits": {
        "name": "alice_offers",
        "size": 5,
        "_source": false,
        "docvalue_fields": [
          "offers.seller",
          "offers.region",
          "offers.price",
          "offers.in_stock"
        ]
      }
    }
  }
}
```

Cách này yêu cầu field phù hợp với doc values. Các field text thông thường không có doc values mặc định; nếu cần full-text fragment, có thể dùng highlight hoặc source filtering theo nhu cầu.

### 7.5. Highlight bên trong nested objects

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "match": {
          "offers.description": "mirrorless du lịch"
        }
      },
      "inner_hits": {
        "name": "matching_descriptions",
        "size": 3,
        "highlight": {
          "fields": {
            "offers.description": {}
          }
        }
      }
    }
  }
}
```

Highlight nằm trong inner hit tương ứng với nested description. Kiểm tra tên field/path và cấu hình highlighter khi sử dụng analyzer tiếng Việt hoặc synonym. Frontend vẫn cần escape HTML và không coi fragment là nội dung đáng tin cậy.

## 8. `score_mode`: kết hợp điểm từ nested objects

Một root document có thể có nhiều nested objects cùng khớp. Mỗi nested object có score riêng từ query bên trong. `score_mode` quyết định cách các score đó tạo thành `_score` của root document.

Các giá trị được hỗ trợ:

| `score_mode` | Cách tính root score từ các nested objects khớp | Ý nghĩa phù hợp |
|---|---|---|
| `avg` (mặc định) | Trung bình score của tất cả nested objects khớp | Cân bằng chất lượng giữa các kết quả con |
| `max` | Score lớn nhất trong các nested objects khớp | Chỉ cần một offer/comment/variant khớp thật tốt |
| `min` | Score nhỏ nhất trong các nested objects khớp | Muốn phản ánh mức thấp nhất trong các object đã khớp |
| `sum` | Tổng score của các nested objects khớp | Nhiều object phù hợp có thể làm root được ưu tiên hơn |
| `none` | Không dùng score của nested objects; root score bằng 0 từ nested clause | Chỉ quan tâm điều kiện khớp, không dùng child relevance |

Ví dụ query full-text trên description:

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "match": {
          "offers.description": "mirrorless camera"
        }
      },
      "score_mode": "max"
    }
  }
}
```

Với `max`, sản phẩm được đánh giá theo offer có điểm match cao nhất. Điều này phù hợp nếu trải nghiệm người dùng quan tâm đến **offer tốt nhất**. Nếu dùng `sum`, một sản phẩm có nhiều offer khớp có thể nhận score lớn hơn chỉ vì số lượng offer, ngay cả khi mỗi offer riêng lẻ không liên quan bằng offer tốt nhất.

### 8.1. Minh họa các score mode

Giả sử query bên trong nested trả score:

```text
Product A:
  offer 1 score = 2.0
  offer 2 score = 4.0
  offer 3 score = 1.0

Product B:
  offer 1 score = 3.0
```

| Mode | Product A | Product B |
|---|---:|---:|
| `avg` | 2.33 | 3.00 |
| `max` | 4.00 | 3.00 |
| `min` | 1.00 | 3.00 |
| `sum` | 7.00 | 3.00 |
| `none` | 0 (nested clause) | 0 (nested clause) |

Đây là số giả lập để minh họa phép tổng hợp. Score thật được tính bởi query engine, analyzer, term statistics và similarity. Không dự đoán thứ tự root documents chỉ bằng số lượng nested objects.

### 8.2. Chọn score mode theo nghiệp vụ

- **`avg`:** hợp lý khi muốn điểm đại diện cho chất lượng trung bình của các nested records khớp. Tuy nhiên, một nested object có score cao có thể bị kéo xuống bởi nhiều object score thấp.
- **`max`:** hợp lý cho tìm kiếm sản phẩm có ít nhất một offer liên quan nhất, bài viết có một comment phù hợp nhất hoặc hồ sơ có một kinh nghiệm nổi bật.
- **`sum`:** có thể thưởng cho document có nhiều nested records phù hợp. Cẩn thận vì document có nhiều phần tử có lợi thế về số lượng.
- **`min`:** dùng khi điểm thấp nhất của các record khớp có ý nghĩa; ít phổ biến cho ranking tìm kiếm thông thường.
- **`none`:** khi nested query chỉ là điều kiện lọc và không cần score con đóng góp. Có thể đặt nested query trong `bool.filter` để thể hiện rõ ý định filter-only.

Nếu nested query chỉ gồm `term`, `range` và filter clauses, score có thể không mang ý nghĩa xếp hạng. Khi đó đừng tốn công tinh chỉnh score mode; hãy dùng filter context và sort theo field nghiệp vụ.

**Ngoại lệ:** nested kNN query chỉ hỗ trợ `score_mode: max` theo tài liệu hiện hành. Nếu dùng vector search trên nested vectors, kiểm tra API và version cụ thể.
## 9. `must_not` và phạm vi nested: một bẫy thường gặp

Một lỗi logic phổ biến là đặt `must_not` **bên trong** nested query và nghĩ rằng nó loại toàn bộ root document nếu bất kỳ nested object nào chứa giá trị bị cấm.

Giả sử document có comments:

```json
{
  "comments": [
    {"author": "kimchy"},
    {"author": "nik9000"}
  ]
}
```

Query nested sau:

```http
GET /comments_lab/_search
{
  "query": {
    "nested": {
      "path": "comments",
      "query": {
        "bool": {
          "must_not": [
            {
              "term": {
                "comments.author": "nik9000"
              }
            }
          ]
        }
      }
    }
  }
}
```

có thể vẫn trả root document vì nested object của `kimchy` thỏa điều kiện “author không phải nik9000”. Việc nested object khác là `nik9000` không làm mất kết quả do một nested object hợp lệ khác đã match.

Nếu mục tiêu là **loại root document có bất kỳ comment nào của nik9000**, đặt nested query vào `must_not` ở **root bool**:

```http
GET /comments_lab/_search
{
  "query": {
    "bool": {
      "must_not": [
        {
          "nested": {
            "path": "comments",
            "query": {
              "term": {
                "comments.author": "nik9000"
              }
            }
          }
        }
      ]
    }
  }
}
```

Logic:

- Nested query bên trong tìm root có ít nhất một comment của nik9000.
- Root-level `must_not` loại toàn bộ các root documents đó.
- Các root không có comment nào của nik9000 mới được giữ lại.

Quy tắc này quan trọng với comment moderation, danh sách người bị chặn, quyền truy cập theo thành viên và mọi trường hợp cần phủ định trên **toàn bộ mảng**.

## 10. Nested nhiều cấp

Elasticsearch hỗ trợ nested field lồng nhau. Khi query vào một nested path ở cấp sâu, cần đặt nested query đúng theo cấu trúc mapping.

Ví dụ mapping:

```http
PUT /drivers_nested_lab
{
  "mappings": {
    "properties": {
      "driver": {
        "type": "nested",
        "properties": {
          "last_name": {
            "type": "keyword"
          },
          "vehicles": {
            "type": "nested",
            "properties": {
              "make": {
                "type": "keyword"
              },
              "model": {
                "type": "keyword"
              }
            }
          }
        }
      }
    }
  }
}
```

Index document:

```http
PUT /drivers_nested_lab/_doc/1?refresh=wait_for
{
  "driver": [
    {
      "last_name": "McQueen",
      "vehicles": [
        {"make": "Powell Motors", "model": "Canyonero"},
        {"make": "Miller-Meteor", "model": "Ecto-1"}
      ]
    },
    {
      "last_name": "Hudson",
      "vehicles": [
        {"make": "Mifune", "model": "Mach Five"}
      ]
    }
  ]
}
```

Tìm driver có xe của Powell Motors model Canyonero:

```http
GET /drivers_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "driver",
      "query": {
        "nested": {
          "path": "driver.vehicles",
          "query": {
            "bool": {
              "filter": [
                {"term": {"driver.vehicles.make": "Powell Motors"}},
                {"term": {"driver.vehicles.model": "Canyonero"}}
              ]
            }
          },
          "inner_hits": {
            "name": "matching_vehicles"
          }
        }
      },
      "inner_hits": {
        "name": "matching_drivers"
      }
    }
  }
}
```

Query ngoài đi vào `driver`; query trong đi vào `driver.vehicles`. Mỗi tầng giữ đúng phạm vi của nested object tương ứng. Khi mapping nhiều cấp, đừng bỏ query ở tầng cha nếu cần bảo đảm một xe thuộc đúng driver được chọn.

## 11. Query trên nhiều index và `ignore_unmapped`

Nếu tìm trên alias chứa nhiều index, có thể một index cũ chưa có nested path `offers`. Mặc định nested query vào path không được map là nested có thể trả lỗi.

Có thể dùng:

```http
GET /catalog-all/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "ignore_unmapped": true,
      "query": {
        "term": {
          "offers.seller": "alice"
        }
      }
    }
  }
}
```

`ignore_unmapped: true` khiến index không có mapping path đó được bỏ qua và không trả document từ index ấy cho nested clause, thay vì báo lỗi. Điều này hữu ích khi tìm trên các index version khác nhau trong giai đoạn migration.

Không bật nó để che giấu lỗi schema ngoài ý muốn. Nếu tất cả index lẽ ra đều phải có nested path, lỗi unmapped là tín hiệu cần sửa template/mapping. Bỏ qua âm thầm có thể khiến kết quả thiếu dữ liệu.

## 12. Nested query, nested sort và aggregation

Bài học tập trung vào nested query và inner hits, nhưng nested mapping thường đi cùng sort/aggregation theo nested fields.

### 12.1. Sort root documents theo field nested

Muốn sắp xếp sản phẩm theo **giá thấp nhất của offer còn hàng**, cần cấu hình nested sort path và filter:

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "offers.price": {
        "order": "asc",
        "mode": "min",
        "nested": {
          "path": "offers",
          "filter": {
            "term": {
              "offers.in_stock": true
            }
          }
        }
      }
    }
  ]
}
```

Nếu không có nested sort context, Elasticsearch không biết phải lấy nested values nào để sắp xếp root. `mode: min` chọn giá thấp nhất trong các nested objects thỏa nested filter. Đối chiếu kết quả với nghiệp vụ; một sản phẩm không có offer còn hàng có thể cần được xử lý riêng bằng missing sort value.

### 12.2. Aggregation trong nested scope

Muốn đếm số offers theo seller, cần chuyển aggregation vào nested scope:

```http
GET /catalog_nested_lab/_search
{
  "size": 0,
  "aggs": {
    "offers_scope": {
      "nested": {
        "path": "offers"
      },
      "aggs": {
        "by_seller": {
          "terms": {
            "field": "offers.seller"
          }
        }
      }
    }
  }
}
```

Nested aggregation đếm nested documents, không đếm root products. Nếu cần quay lại scope của parent để đếm root products, có thể dùng `reverse_nested` aggregation. Phân biệt rõ `doc_count` trong nested scope với số sản phẩm duy nhất.

## 13. Giới hạn và chi phí vận hành của nested

### 13.1. Mỗi nested object là một hidden Lucene document

Một root document có 100 nested objects tạo khoảng 101 Lucene documents. Vì vậy:

- Index size và chi phí indexing tăng theo số nested objects.
- Một document cập nhật có thể phải index lại root cùng nested objects liên quan.
- Query nested cần join nội bộ giữa hidden docs và parent docs.
- Inner hits bổ sung công việc tìm và trích dữ liệu nested match.
- Số lượng nested objects quá lớn trên một document có thể gây áp lực heap, memory và query latency.

Nested phù hợp khi số phần tử mỗi root document có giới hạn hợp lý và ứng dụng thực sự cần giữ quan hệ từng phần tử. Nếu mảng có hàng chục nghìn/hàng trăm nghìn record, hãy xem xét tách thành index riêng với parent-child hoặc thiết kế document phẳng theo use case; parent-child cũng có chi phí và không phải lựa chọn mặc định.

### 13.2. Mapping limits cần theo dõi

Một số settings liên quan:

| Setting | Ý nghĩa | Giá trị mặc định tham khảo |
|---|---|---|
| `index.mapping.nested_fields.limit` | Số nested mappings khác nhau trong một index | Phụ thuộc phiên bản: tài liệu 8.19 thường ghi 50; tài liệu hiện hành có thể ghi 100 |
| `index.mapping.nested_objects.limit` | Tổng số nested JSON objects trên một root document, tính trên mọi nested fields | Thường 10000 |
| `index.mapping.nested_parents.limit` | Số nested fields đóng vai trò parent của nested field khác | Phụ thuộc phiên bản; kiểm tra tài liệu/setting thực tế |
| `index.mapping.depth.limit` | Độ sâu mapping object | Thường 20 |

Đừng dựa vào con số trong một tài liệu phiên bản khác. Kiểm tra settings của index:

```http
GET /catalog_nested_lab/_settings?include_defaults=true
```

Nested mapping limit đếm **số kiểu nested mapping**, không phải số nested object trong từng document. Nested objects limit mới giới hạn số object con của một document.

### 13.3. Kibana và khả năng hiển thị

Nested fields có thể được tìm kiếm qua Elasticsearch Query DSL. Theo tài liệu Elastic hiện hành, chúng hiển thị và có thể tìm kiếm trong Discover nhưng không dùng để xây visualization trong Lens. Nếu dashboard là yêu cầu chính, kiểm tra khả năng tương thích thực tế hoặc tạo các field/aggregation phục vụ riêng cho dashboard.
## 14. Tối ưu nested query và inner hits

1. **Chỉ map nested khi cần correlation.** Nếu các field không cần cùng phần tử, object thông thường nhẹ hơn.
2. **Giữ nested arrays có kích thước giới hạn.** Validate payload tại ứng dụng, đặt giới hạn số offers/comments/variants mỗi document.
3. **Dùng filter cho điều kiện chính xác.** `term`, `range`, `exists` trong filter context tránh scoring không cần thiết.
4. **Chọn score_mode có lý do.** Nếu chỉ filter, đặt nested query trong `bool.filter` hoặc dùng `score_mode: none`.
5. **Giới hạn inner_hits.** Default 3 thường đủ để xem minh họa; đặt size phù hợp và tránh trả hàng trăm object trên mỗi root hit.
6. **Source filter.** Chỉ lấy field con cần hiển thị; cân nhắc doc values khi có thể.
7. **Tránh highlight/explain hàng loạt.** Chỉ bật khi trải nghiệm cần thiết.
8. **Giới hạn số root hits và page size.** Tổng inner hits có thể là root hits nhân inner-hit size.
9. **Filter root documents trước nếu phù hợp.** Dùng root `bool.filter` cho category/status/tenant, sau đó nested clause cho điều kiện nested.
10. **Đo với dữ liệu thật.** Theo dõi p95/p99, CPU, heap, GC, index size, query profile và số nested objects trung bình/max.
11. **Không dùng nested query thay join tổng quát.** Elasticsearch không cung cấp SQL join tự do; nested là mô hình chuyên biệt cho object lồng trong cùng root document.
12. **Xem lại thiết kế nếu phải cập nhật một nested object độc lập liên tục.** Vì source của root được lưu chung, cập nhật một phần nested array vẫn là thao tác cập nhật document root.

### 14.1. Profile nested query

```http
GET /catalog_nested_lab/_search
{
  "profile": true,
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "filter": [
            {"term": {"offers.seller": "alice"}},
            {"term": {"offers.in_stock": true}},
            {"range": {"offers.price": {"lte": 400}}}
          ]
        }
      },
      "inner_hits": {
        "size": 3
      }
    }
  }
}
```

Profile cung cấp breakdown thời gian query ở shard. Nó có overhead và output lớn, chỉ dùng để điều tra hoặc benchmark có kiểm soát, không bật mặc định cho mọi request.

## 15. Tích hợp Java và Spring Data Elasticsearch

### 15.1. Mô hình Java

Có thể biểu diễn root document và nested offer bằng DTO/record:

```java
import java.util.List;

public record ProductDocument(
    String productId,
    String title,
    String category,
    List<Offer> offers
) {}

public record Offer(
    String seller,
    String region,
    int price,
    boolean inStock,
    String description,
    float rating
) {}
```

Kiểu Java phản ánh cấu trúc JSON; để Elasticsearch hiểu `offers` là nested, mapping vẫn cần khai báo đúng. Việc chỉ dùng `List<Offer>` trong Java **không tự bảo đảm** Elasticsearch mapping là `nested`.

### 15.2. Spring Data Elasticsearch mapping

Ví dụ entity với annotation:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import java.util.List;

@Document(indexName = "catalog_nested_lab")
public class ProductDocument {
    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String productId;

    @Field(type = FieldType.Text)
    private String title;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Nested)
    private List<Offer> offers;

    // constructors, getters, setters
}

public class Offer {
    @Field(type = FieldType.Keyword)
    private String seller;

    @Field(type = FieldType.Keyword)
    private String region;

    @Field(type = FieldType.Integer)
    private Integer price;

    @Field(type = FieldType.Boolean)
    private Boolean inStock;

    @Field(type = FieldType.Text)
    private String description;

    @Field(type = FieldType.Float)
    private Float rating;

    // constructors, getters, setters
}
```

Đây là ví dụ rút gọn. Tên field trong JSON và mapping phải thống nhất với API query (`offers.seller`, `offers.price`). Nếu dùng record, naming strategy hoặc custom converter, hãy kiểm tra JSON thực tế trước khi tạo index.

### 15.3. Query DSL trong ứng dụng

Query REST tương ứng là:

```json
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "filter": [
            {"term": {"offers.seller": "alice"}},
            {"term": {"offers.in_stock": true}},
            {"range": {"offers.price": {"lte": 400}}}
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

Trong Java API Client có builder cho nested query và inner hits; trong Spring Data Elasticsearch có thể dùng `NativeQuery`/`ElasticsearchOperations` tùy release train. Vì DSL builder thay đổi theo phiên bản thư viện, nên:

- Giữ query JSON mẫu làm integration test contract.
- Kiểm tra builder đang dùng có truyền đúng `path`, `query`, `score_mode`, `inner_hits`.
- Kiểm tra response có root hits và inner hits như mong muốn.
- Không tự lọc mảng trong Java rồi coi đó là nested query: filtering phía ứng dụng không thay thế điều kiện server-side khi cần pagination, scoring và tổng hợp đúng.

### 15.4. API response cho frontend

Backend có thể trả cấu trúc đã chuẩn hóa:

```json
{
  "productId": "camera-2",
  "title": "Máy ảnh mirrorless",
  "matchingOffers": [
    {
      "seller": "alice",
      "region": "VN",
      "price": 300,
      "inStock": true
    }
  ]
}
```

Backend nên map dữ liệu từ `inner_hits` vào DTO riêng, tránh buộc frontend hiểu trực tiếp toàn bộ response Elasticsearch. Chỉ trả các field mà user có quyền xem; nested data có thể chứa thông tin nhà cung cấp hoặc giá nội bộ.

## 16. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Nested query báo path không phải nested | Mapping path là `object` hoặc field chưa được map | Kiểm tra `GET /{index}/_mapping`; tạo index mới với `type: nested` nếu cần |
| Query trả sản phẩm dù các điều kiện nằm ở offer khác nhau | Dùng object thường hoặc chia thành nhiều nested clauses độc lập | Đặt mọi điều kiện cần cùng phần tử vào một nested query |
| Root hit đúng nhưng frontend hiển thị mọi offers | Chỉ đọc root `_source`, không dùng inner hits | Đọc `hits.hits[*].inner_hits` và map đúng tên |
| `inner_hits` rỗng | Không có nested object nào thỏa query con | Kiểm tra path, field names, data types và query |
| `inner_hits` chỉ trả tối đa 3 object | Mặc định inner hit size là 3 | Tăng `inner_hits.size` có kiểm soát |
| Parent score luôn 0 | Dùng `score_mode: none` hoặc query chỉ có filter clauses | Thêm scoring clause nếu cần relevance; nếu chỉ lọc thì sort theo field nghiệp vụ |
| Parent ranking thay đổi khi có thêm nested objects | Dùng `sum` khiến nhiều child scores cộng dồn | Thử `max` hoặc `avg`, đánh giá relevance trên tập test |
| Nested query trên alias nhiều index báo unmapped path | Có index không có nested mapping tương ứng | Chuẩn hóa mapping hoặc dùng `ignore_unmapped: true` khi thiếu mapping là có chủ đích |
| `must_not` vẫn trả root có phần tử bị cấm | `must_not` đặt bên trong nested query, một nested object khác vẫn match | Đưa nested query vào root-level `bool.must_not` |
| Nested nhiều cấp match sai phạm vi | Thiếu nested query ở một cấp | Lồng query theo từng nested path trong mapping |
| Search chậm khi inner hits nhiều | Quá nhiều nested objects, source extraction hoặc inner hit size lớn | Giới hạn nested count/inner hits, source filtering, profile query |
| Mapping nested limit bị vượt | Quá nhiều distinct nested mappings | Gộp/thiết kế lại schema; kiểm tra version-specific limit |
| Một document bị reject vì nested object limit | Mảng có quá nhiều nested objects | Validate payload, tách document hoặc thay đổi mô hình |
| Kibana Lens không hiển thị nested fields như mong muốn | Giới hạn hỗ trợ nested của công cụ/phiên bản | Kiểm tra khả năng Lens, tạo aggregation/denormalized field phù hợp |

### 16.1. Bộ API kiểm tra

```http
GET /catalog_nested_lab/_mapping
GET /catalog_nested_lab/_settings?include_defaults=true
GET /catalog_nested_lab/_count

GET /catalog_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "term": {
          "offers.seller": "alice"
        }
      },
      "inner_hits": {
        "name": "alice_offers",
        "size": 5
      }
    }
  }
}
```

Nếu mapping và query có vẻ đúng nhưng kết quả sai, kiểm tra raw `_source`, kiểu dữ liệu, routing, alias và các index mà alias đang trỏ tới. Với nhiều index có mapping khác nhau, test riêng từng index trước khi chạy alias-wide search.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao object array thông thường có thể tạo false positive khi query `seller=alice` và `in_stock=true`?  
*Đáp án:* Giá trị có thể đến từ hai object khác nhau vì object array bị index thành các tập giá trị độc lập.

**Câu 2.** Nested mapping giải quyết vấn đề gì?  
*Đáp án:* Giữ ranh giới từng object trong array để các điều kiện có thể cùng khớp trên một nested object.

**Câu 3.** Nested query trả về loại document nào?  
*Đáp án:* Root parent document. Muốn xem nested objects khớp thì dùng `inner_hits`.

**Câu 4.** `score_mode` mặc định là gì?  
*Đáp án:* `avg`, trung bình score của các nested objects khớp.

**Câu 5.** Khi nào nên dùng `score_mode: max`?  
*Đáp án:* Khi chất lượng của nested object khớp tốt nhất quyết định relevance của parent, ví dụ offer tốt nhất hoặc comment phù hợp nhất.

**Câu 6.** `score_mode: sum` có rủi ro gì?  
*Đáp án:* Document có nhiều nested objects khớp có thể được tăng score chỉ do số lượng object.

**Câu 7.** `inner_hits.size` mặc định là bao nhiêu?  
*Đáp án:* 3 nested/inner hits trên mỗi root hit.

**Câu 8.** `inner_hits.from` phân trang trên root hits hay nested hits?  
*Đáp án:* Nested hits bên trong từng root hit; root pagination được điều khiển riêng bởi `from`/`size` của search request.

**Câu 9.** Vì sao source extraction cho inner hits có thể tốn kém?  
*Đáp án:* Nested object không có `_source` độc lập; Elasticsearch phải đọc root `_source` và trích phần tương ứng.

**Câu 10.** Muốn loại toàn bộ root documents có ít nhất một comment của author bị cấm, đặt `must_not` ở đâu?  
*Đáp án:* Ở root `bool.must_not`, bọc một nested query tìm author bị cấm.

**Câu 11.** Nếu field đang là `object`, có thể đổi sang `nested` trên index đang hoạt động không?  
*Đáp án:* Không thể đổi type trực tiếp; tạo index mới với nested mapping và reindex.

**Câu 12.** Nested query nhiều cấp cần điều gì?  
*Đáp án:* Nested query lồng nhau theo từng nested path, giữ đúng phạm vi object cha/con.

**Câu 13.** `ignore_unmapped: true` có nên bật mặc định?  
*Đáp án:* Không. Chỉ bật khi query trên nhiều index mà việc thiếu nested path là tình huống được chấp nhận; nếu không, lỗi mapping nên được phát hiện.

**Câu 14.** Nested mapping có chi phí gì?  
*Đáp án:* Mỗi nested object là hidden Lucene document; tăng index size, chi phí indexing và query.

## 18. Tài liệu tham khảo chính thức

1. [Nested field type — mapping và hidden Lucene documents](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested).
2. [Nested query — path, query, score_mode, ignore_unmapped](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-nested-query).
3. [Retrieve inner hits — options, pagination, sorting và source](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrieve-inner-hits).
4. [Nested trong Elasticsearch 8.19 — giới hạn theo version](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/nested.html).
5. [Mapping limit settings — nested_fields và nested_objects limits](https://www.elastic.co/docs/reference/elasticsearch/index-settings/mapping-limit).
6. [Bool query — must, filter, must_not, should](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query).
7. [Joining queries — nested và parent/child](https://www.elastic.co/docs/reference/query-languages/query-dsl/joining-queries).
8. [Nested sorting — sort root theo nested values](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/sort-search-results).
9. [Nested aggregations — aggregate trong nested scope](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-nested-aggregation).
10. [Reverse nested aggregation — quay lại parent scope](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-reverse-nested-aggregation).
11. [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java).
12. [Spring Data Elasticsearch Reference](https://docs.spring.io/spring-data/elasticsearch/reference/).

Tài liệu Elastic hiện hành có thể thay đổi theo phiên bản. Đặc biệt kiểm tra nested mapping limits, nested kNN, khả năng Kibana và builder của Java/Spring Data theo đúng release đang chạy.

## 19. Dọn dữ liệu lab

Chỉ chạy các lệnh sau trên môi trường lab do bạn quản lý và sau khi không còn cần dữ liệu:

```http
DELETE /catalog_nested_lab
DELETE /drivers_nested_lab
DELETE /comments_lab
```

Các lệnh này xóa index và toàn bộ document bên trong. Không chạy trên production hoặc index dùng chung.

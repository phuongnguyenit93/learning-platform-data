# Has Child, Has Parent và truy vấn quan hệ cha-con

## 1. Khi document cần biểu diễn quan hệ cha-con

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch được dùng để lập chỉ mục document, tìm kiếm toàn văn, phân tích dữ liệu, xây dựng Query DSL, relevance scoring, aggregation, vector search và tích hợp Java hoặc Spring Data Elasticsearch. Phần lớn mô hình tìm kiếm nên ưu tiên document tự chứa hoặc denormalize dữ liệu để mỗi truy vấn đọc được nhanh. Tuy nhiên, có trường hợp một thực thể cha có rất nhiều thực thể con, các thực thể con thay đổi độc lập và ứng dụng cần tìm cha dựa trên điều kiện ở con, hoặc tìm con dựa trên thuộc tính của cha.

Ví dụ sàn thương mại điện tử có:

- **Product**: sản phẩm, tên, thương hiệu, mô tả, trạng thái.
- **Offer**: một chào bán của người bán, giá, tồn kho, thời gian giao hàng.

Một sản phẩm có thể có hàng trăm hoặc hàng nghìn offer. Giá và tồn kho của từng offer thay đổi liên tục; nếu lưu tất cả offer thành một mảng trong product, mỗi lần một seller đổi giá có thể phải cập nhật document sản phẩm lớn. Nếu tách offer thành document độc lập, ta cần cách tìm:

- Product nào có ít nhất một offer đang còn hàng và giá dưới 200.000?
- Offer nào thuộc product của thương hiệu Acme?

Elasticsearch cung cấp quan hệ **parent-child** qua field kiểu `join`, cùng hai query:

- `has_child`: tìm **parent document** có child document thỏa điều kiện.
- `has_parent`: tìm **child document** có parent document thỏa điều kiện.

Đây là join giữa các document trong **cùng một index**, không phải SQL join tùy ý giữa nhiều index hoặc nhiều bảng.

Sau bài học, người học có thể:

1. Thiết kế mapping quan hệ bằng field `join`.
2. Index parent và child vào cùng shard bằng routing đúng.
3. Viết `has_child`, `has_parent` và `parent_id` query.
4. Dùng `min_children`, `max_children`, `score_mode`, `score` và `inner_hits`.
5. Cập nhật, đọc và xóa child mà không quên routing.
6. Đánh giá khi nào parent-child hợp lý, khi nào nên dùng `nested` hoặc denormalization.
7. Nhận diện chi phí global ordinals, giới hạn join query và các lỗi cấu hình thường gặp.

## 2. Mô hình parent-child trong Elasticsearch

### 2.1. Field join khai báo loại quan hệ

Một index chỉ có **một field mapping kiểu join**. Field này khai báo tên các relation. Ví dụ:

```json
{
  "properties": {
    "catalog_relation": {
      "type": "join",
      "relations": {
        "product": "offer"
      }
    }
  }
}
```

Trong đó:

- `catalog_relation` là tên field join.
- `product` là tên relation của document cha.
- `offer` là tên relation của document con.

Tên `product` và `offer` là tên quan hệ do ứng dụng chọn, không phải tên bảng hay mapping type như các phiên bản Elasticsearch rất cũ.

Một parent document ghi tên relation trực tiếp:

```json
{
  "catalog_relation": "product"
}
```

Một child document ghi tên relation và ID của parent:

```json
{
  "catalog_relation": {
    "name": "offer",
    "parent": "p-100"
  }
}
```

Giá trị `parent` ở đây là `_id` của document cha, không phải một field tùy ý như `product_id` trong `_source`. Ta có thể lưu `product_id` riêng để phục vụ nghiệp vụ, nhưng join field vẫn cần `parent` để Elasticsearch hiểu quan hệ.

### 2.2. Quan hệ một-nhiều

```mermaid
flowchart TD
    P["Product p-100<br/>catalog_relation = product"]
    P --> O1["Offer o-1001<br/>seller A"]
    P --> O2["Offer o-1002<br/>seller B"]
    P --> O3["Offer o-1003<br/>seller C"]
```

Một parent có thể có nhiều child. Mỗi child chỉ có **một parent** trong quan hệ đã khai báo. Có thể khai báo nhiều loại child cho cùng một parent, ví dụ:

```json
{
  "catalog_relation": {
    "type": "join",
    "relations": {
      "product": ["offer", "review"]
    }
  }
}
```

Trong ví dụ này `product` là cha của cả `offer` và `review`. Các relation vẫn dùng chung một join field.

### 2.3. Parent và child phải ở cùng shard

Đây là điều kiện bắt buộc. Elasticsearch phân phối document theo shard; join chỉ có thể thực hiện khi parent và child liên quan nằm cùng shard.

Khi index child, truyền routing bằng ID của parent:

```http
PUT /catalog/_doc/o-1001?routing=p-100
{
  "catalog_relation": {
    "name": "offer",
    "parent": "p-100"
  }
}
```

Trong ví dụ, parent có `_id = p-100`, do đó child có `routing=p-100`. Parent mặc định được route theo `_id`; nếu parent dùng custom routing khác `_id`, child phải dùng đúng routing của parent, không tự suy ra từ ID.

Khi GET, UPDATE hoặc DELETE child, cũng phải gửi lại cùng routing:

```http
GET /catalog/_doc/o-1001?routing=p-100
POST /catalog/_update/o-1001?routing=p-100
{
  "doc": {
    "price": 180000
  }
}
DELETE /catalog/_doc/o-1001?routing=p-100
```

Quên routing có thể dẫn tới `routing_missing_exception` khi mapping yêu cầu routing, hoặc thao tác tìm nhầm shard và báo không tìm thấy document. Tốt nhất hãy lưu parent ID/routing key trong mô hình ứng dụng để mọi thao tác child dùng nhất quán.

### 2.4. Các giới hạn cần nhớ

- Parent và child phải nằm trong **cùng một index** và cùng shard.
- Mỗi index chỉ có một field mapping kiểu `join`.
- Một parent có thể có nhiều child; mỗi child chỉ có một parent.
- Có thể thêm relation mới vào join field hiện có, nếu mapping và mô hình dữ liệu cho phép.
- Chỉ thêm child cho một element đã được khai báo là parent.
- Nhiều tầng quan hệ có thể khai báo được, nhưng Elastic không khuyến nghị dùng để mô phỏng một relational database; mỗi tầng tăng chi phí bộ nhớ và tính toán.

## 3. Chọn parent-child hay nested?

Hai cấu trúc này phục vụ hai hình dạng dữ liệu khác nhau:

| Tiêu chí | `nested` | Parent-child (`join`) |
| --- | --- | --- |
| Vị trí dữ liệu | Object con nằm trong cùng document gốc dưới dạng nested array | Parent và child là các document riêng trong cùng index |
| Mục tiêu | Giữ quan hệ giữa các object trong một mảng | Quan hệ một-nhiều giữa các document độc lập |
| Cập nhật child | Thường phải cập nhật/reindex document gốc chứa nested object | Có thể cập nhật riêng child document |
| Truy vấn | `nested` query trả về root document | `has_child` trả parent; `has_parent` trả child |
| Chi phí | Nested object được lưu như document nội bộ Lucene; update root có thể ảnh hưởng toàn bộ nested block | Join query và global ordinals tăng chi phí query, heap và refresh |
| Khi phù hợp | Mảng object có số lượng vừa phải, thường được đọc cùng parent | Child nhiều, thay đổi độc lập và thực sự cần truy vấn hai chiều qua quan hệ |

**Denormalization vẫn là lựa chọn ưu tiên cho hiệu năng.** Nếu có thể sao chép các thuộc tính cần tìm từ parent vào child hoặc tổng hợp thuộc tính child vào parent trong pipeline ghi, truy vấn thường đơn giản và nhanh hơn. Chỉ chọn parent-child khi lợi ích cập nhật độc lập và mô hình một-nhiều đủ lớn để bù chi phí join.

Ví dụ:

- Product có vài thuộc tính ổn định và 5 offer: có thể lưu offer trong product hoặc denormalize.
- Product có hàng nghìn offer thay đổi liên tục, cần truy vấn từng offer độc lập: parent-child có thể đáng cân nhắc.
- Các dòng địa chỉ trong một hồ sơ thường được đọc cùng hồ sơ: `nested` thường phù hợp hơn.

## 4. Hai query có hướng trả kết quả ngược nhau

### 4.1. has_child: điều kiện nằm ở child, kết quả là parent

Luồng logic:

```mermaid
flowchart LR
    A["Query trên Offer"] --> B["Tìm child thỏa điều kiện"]
    B --> C["Theo quan hệ join tìm Product cha"]
    C --> D["Trả Product document"]
```

Ví dụ: tìm product có ít nhất một offer còn hàng với giá không quá 200.000:

```http
GET /catalog/_search
{
  "query": {
    "has_child": {
      "type": "offer",
      "query": {
        "bool": {
          "filter": [
            { "term": { "available": true } },
            {
              "range": {
                "price": {
                  "lte": 200000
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

`type` là tên relation child trong mapping (`offer`). Query bên trong chạy trên document offer. Parent product được trả về nếu có child match.

### 4.2. has_parent: điều kiện nằm ở parent, kết quả là child

Luồng logic:

```mermaid
flowchart LR
    A["Query trên Product"] --> B["Tìm parent thỏa điều kiện"]
    B --> C["Theo quan hệ join tìm Offer con"]
    C --> D["Trả Offer documents"]
```

Ví dụ: tìm tất cả offer thuộc sản phẩm thương hiệu Acme đang hoạt động:

```http
GET /catalog/_search
{
  "query": {
    "has_parent": {
      "parent_type": "product",
      "query": {
        "bool": {
          "filter": [
            { "term": { "brand": "acme" } },
            { "term": { "active": true } }
          ]
        }
      }
    }
  }
}
```

`parent_type` là tên relation parent trong mapping (`product`). Query bên trong chạy trên product; những offer có parent match sẽ được trả về.

### 4.3. Bảng phân biệt nhanh

| Câu hỏi nghiệp vụ | Query |
| --- | --- |
| Sản phẩm nào có offer còn hàng? | `has_child` |
| Sản phẩm nào có ít nhất ba offer đủ điều kiện? | `has_child` + `min_children: 3` |
| Offer nào thuộc sản phẩm thương hiệu Acme? | `has_parent` |
| Offer nào thuộc product có tên chứa “runner”? | `has_parent` với `match` trên field tên product |
| Tìm tất cả child của parent ID cụ thể đã biết | `parent_id` |

## 5. Tham số của has_child

Một query `has_child` có dạng:

```json
{
  "has_child": {
    "type": "offer",
    "query": {
      "term": {
        "available": true
      }
    },
    "score_mode": "max",
    "min_children": 1,
    "max_children": 10
  }
}
```

Các tham số chính:

| Tham số | Ý nghĩa |
| --- | --- |
| `type` | Bắt buộc. Tên relation child trong join mapping. |
| `query` | Bắt buộc. Query chạy trên child document. |
| `score_mode` | Cách tổng hợp score từ child match lên parent. |
| `min_children` | Số child tối thiểu phải match để parent được trả về. |
| `max_children` | Giới hạn số child match tối đa được chấp nhận cho một parent; parent vượt ngưỡng bị loại. |
| `ignore_unmapped` | Nếu `true`, bỏ qua relation không được map thay vì báo lỗi khi truy vấn nhiều index không cùng schema. Mặc định `false`. |
| `inner_hits` | Trả thêm các child document đã match bên trong mỗi parent hit. |

### 5.1. score_mode

`score_mode` quyết định score của child ảnh hưởng thế nào tới parent:

| Giá trị | Cách tính |
| --- | --- |
| `none` (mặc định) | Không dùng score child; parent được gán score 0 từ query này. |
| `avg` | Trung bình score của các child match. |
| `max` | Score cao nhất trong các child match. |
| `min` | Score thấp nhất trong các child match. |
| `sum` | Tổng score của các child match. |

Ví dụ dùng `max` khi muốn product được xếp hạng theo offer phù hợp nhất. Dùng `avg` khi muốn đánh giá mức độ phù hợp trung bình của các offer. `sum` có thể khiến product có nhiều child match nhận điểm cao hơn; cần xem xét thiên lệch theo số lượng offer.

### 5.2. min_children và max_children

Ví dụ product chỉ được trả về nếu có ít nhất hai offer còn hàng:

```http
GET /catalog/_search
{
  "query": {
    "has_child": {
      "type": "offer",
      "query": {
        "term": {
          "available": true
        }
      },
      "min_children": 2
    }
  }
}
```

`min_children` và `max_children` đếm số child **match query bên trong**, không đếm toàn bộ child liên kết với parent. Nếu parent có 100 offer nhưng chỉ 1 offer còn hàng, `min_children: 2` sẽ loại parent đó.

## 6. Tham số của has_parent

Một query `has_parent` có dạng:

```json
{
  "has_parent": {
    "parent_type": "product",
    "query": {
      "term": {
        "brand": "acme"
      }
    },
    "score": true
  }
}
```

Các tham số chính:

| Tham số | Ý nghĩa |
| --- | --- |
| `parent_type` | Bắt buộc. Tên relation parent trong join mapping. |
| `query` | Bắt buộc. Query chạy trên parent document. |
| `score` | Mặc định `false`; nếu `true`, score của parent được tổng hợp vào score của child. |
| `ignore_unmapped` | Bỏ qua relation parent không được map khi truy vấn nhiều index; mặc định `false`. |
| `inner_hits` | Trả parent document phù hợp bên trong mỗi child hit. |

Khi `score: false`, score của parent bị bỏ qua; child nhận score bằng boost của query `has_parent` (mặc định là 1). Khi `score: true`, score của parent query được truyền vào child để xếp hạng.

Chọn `score: true` khi độ liên quan của parent có ý nghĩa đối với thứ hạng child, ví dụ offer thuộc sản phẩm có tiêu đề khớp query tốt hơn. Nếu chỉ dùng điều kiện parent như brand, active hoặc category để lọc, thường không cần truyền score.

## 7. inner_hits: xem document ở phía quan hệ đã match

Kết quả `has_child` mặc định trả parent. Nếu giao diện cần hiển thị offer cụ thể đã làm product thỏa điều kiện, dùng `inner_hits`:

```http
GET /catalog/_search
{
  "query": {
    "has_child": {
      "type": "offer",
      "query": {
        "bool": {
          "filter": [
            { "term": { "available": true } },
            {
              "range": {
                "price": {
                  "lte": 200000
                }
              }
            }
          ]
        }
      },
      "inner_hits": {
        "name": "matching_offers",
        "size": 5,
        "sort": [
          { "price": "asc" }
        ],
        "_source": [
          "seller",
          "price",
          "available"
        ]
      }
    }
  }
}
```

Mỗi parent hit có thêm phần `inner_hits.matching_offers` chứa những child match, có thể giới hạn số lượng, sắp xếp và chọn `_source` cần trả.

Với `has_parent`, `inner_hits` cho phép xem parent phù hợp trong mỗi child hit:

```http
GET /catalog/_search
{
  "query": {
    "has_parent": {
      "parent_type": "product",
      "query": {
        "term": {
          "brand": "acme"
        }
      },
      "inner_hits": {
        "name": "matched_product",
        "_source": [
          "product_name",
          "brand",
          "active"
        ]
      }
    }
  }
}
```

`inner_hits` giúp hiển thị ngữ cảnh quan hệ nhưng cũng làm response lớn hơn. Giới hạn `size`, `_source` và số parent hit theo nhu cầu UI; không trả hàng trăm child cho mỗi parent nếu chỉ cần một vài offer tiêu biểu.

## 8. parent_id: tìm child theo ID của parent đã biết

Nếu đã biết parent ID và chỉ cần lấy các child của parent đó, không cần dùng `has_parent` với một query phức tạp. Dùng `parent_id`:

```http
GET /catalog/_search?routing=p-100
{
  "query": {
    "parent_id": {
      "type": "offer",
      "id": "p-100"
    }
  }
}
```

- `type` là relation child.
- `id` là `_id` của parent.
- `routing=p-100` giới hạn search vào shard chứa parent và các child nếu parent được route bằng ID đó.

`parent_id` trả các child gắn với parent đã biết. Nó không tìm parent dựa trên điều kiện ở child như `has_child`.

## 9. Thực hành: Product và Offer

Bài lab dùng index riêng `lab_parent_child_006`. Trước khi tạo, chạy riêng request `HEAD` ở bước 1. Chỉ chạy `PUT` nếu index chưa tồn tại; nếu tên đã được người khác sử dụng, chọn tên khác và thay nhất quán mọi request. Các lệnh tạo/xóa chỉ dành cho môi trường học tập.

### Bước 1 — Kiểm tra và tạo index

Chạy request kiểm tra trước:

```http
HEAD /lab_parent_child_006
```

Chỉ khi index chưa tồn tại mới chạy:

```http
PUT /lab_parent_child_006
{
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "catalog_relation": {
        "type": "join",
        "relations": {
          "product": "offer"
        }
      },
      "product_name": {
        "type": "text"
      },
      "brand": {
        "type": "keyword"
      },
      "active": {
        "type": "boolean"
      },
      "seller": {
        "type": "keyword"
      },
      "price": {
        "type": "long"
      },
      "available": {
        "type": "boolean"
      }
    }
  }
}
```

`_routing.required: true` buộc mọi document phải có routing. Vì vậy cả parent và child đều được index với routing tường minh. Parent dùng chính ID của nó; child dùng ID parent.

### Bước 2 — Index hai product cha

```http
PUT /lab_parent_child_006/_doc/p-100?routing=p-100&refresh=wait_for
{
  "product_name": "Trail Runner Pro",
  "brand": "acme",
  "active": true,
  "catalog_relation": "product"
}

PUT /lab_parent_child_006/_doc/p-200?routing=p-200&refresh=wait_for
{
  "product_name": "Urban Walker",
  "brand": "summit",
  "active": true,
  "catalog_relation": "product"
}
```

Hai document có relation `product`. Do mapping yêu cầu routing, mỗi parent được index với routing bằng `_id` của chính nó.

### Bước 3 — Index các offer con

Offer `o-1001`, `o-1002` và `o-1003` thuộc product `p-100`, vì vậy cả ba đều dùng `routing=p-100`:

```http
PUT /lab_parent_child_006/_doc/o-1001?routing=p-100&refresh=wait_for
{
  "seller": "north-store",
  "price": 175000,
  "available": true,
  "catalog_relation": {
    "name": "offer",
    "parent": "p-100"
  }
}

PUT /lab_parent_child_006/_doc/o-1002?routing=p-100&refresh=wait_for
{
  "seller": "city-store",
  "price": 190000,
  "available": true,
  "catalog_relation": {
    "name": "offer",
    "parent": "p-100"
  }
}

PUT /lab_parent_child_006/_doc/o-1003?routing=p-100&refresh=wait_for
{
  "seller": "clearance-store",
  "price": 165000,
  "available": false,
  "catalog_relation": {
    "name": "offer",
    "parent": "p-100"
  }
}
```

Offer `o-2001` thuộc product `p-200`, do đó dùng `routing=p-200`:

```http
PUT /lab_parent_child_006/_doc/o-2001?routing=p-200&refresh=wait_for
{
  "seller": "urban-store",
  "price": 145000,
  "available": true,
  "catalog_relation": {
    "name": "offer",
    "parent": "p-200"
  }
}
```

Kiểm tra dữ liệu:

```http
GET /lab_parent_child_006/_search
{
  "query": {
    "match_all": {}
  }
}
```

Kỳ vọng có sáu document: hai product và bốn offer. Response của child có `_routing` bằng ID parent; `_source.catalog_relation` có `name: offer` và `parent` tương ứng.

### Bước 4 — Tìm product có ít nhất hai offer còn hàng dưới 200.000

```http
GET /lab_parent_child_006/_search
{
  "query": {
    "has_child": {
      "type": "offer",
      "query": {
        "bool": {
          "filter": [
            { "term": { "available": true } },
            {
              "range": {
                "price": {
                  "lte": 200000
                }
              }
            }
          ]
        }
      },
      "min_children": 2,
      "score_mode": "none",
      "inner_hits": {
        "name": "qualifying_offers",
        "size": 5,
        "sort": [
          { "price": "asc" }
        ]
      }
    }
  }
}
```

Kỳ vọng chỉ product `p-100` được trả về:

- `o-1001`: còn hàng, giá 175.000.
- `o-1002`: còn hàng, giá 190.000.
- `o-1003`: giá thấp hơn nhưng `available=false`, không thỏa query.
- `p-200` chỉ có một offer còn hàng, không đủ `min_children: 2`.

Trong kết quả, `inner_hits.qualifying_offers` hiển thị hai offer đã giúp product thỏa điều kiện.

### Bước 5 — Tìm offer thuộc product của thương hiệu Acme

```http
GET /lab_parent_child_006/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "has_parent": {
            "parent_type": "product",
            "query": {
              "bool": {
                "filter": [
                  { "term": { "brand": "acme" } },
                  { "term": { "active": true } }
                ]
              }
            },
            "score": false,
            "inner_hits": {
              "name": "product_context",
              "_source": [
                "product_name",
                "brand"
              ]
            }
          }
        }
      ],
      "filter": [
        { "term": { "available": true } }
      ]
    }
  }
}
```

Kỳ vọng hai offer `o-1001` và `o-1002` được trả về. `o-1003` bị loại vì không còn hàng; offer `o-2001` bị loại vì parent thuộc thương hiệu `summit`. `inner_hits.product_context` cung cấp thông tin product cha.

### Bước 6 — Lấy mọi offer của một product đã biết

```http
GET /lab_parent_child_006/_search?routing=p-100
{
  "query": {
    "parent_id": {
      "type": "offer",
      "id": "p-100"
    }
  },
  "sort": [
    { "price": "asc" }
  ]
}
```

Kỳ vọng ba offer của `p-100`, kể cả offer không còn hàng. Đây là truy vấn trực tiếp theo parent ID, không lọc trạng thái offer.

### Bước 7 — Đọc và cập nhật một child đúng routing

```http
GET /lab_parent_child_006/_doc/o-1003?routing=p-100

POST /lab_parent_child_006/_update/o-1003?routing=p-100&refresh=wait_for
{
  "doc": {
    "available": true
  }
}

GET /lab_parent_child_006/_doc/o-1003?routing=p-100
```

Kết quả GET đầu tiên đọc child trên shard của parent. Update chỉ thay đổi `available`, không cần gửi lại toàn bộ document. GET cuối xác nhận giá trị mới.

### Bước 8 — Kiểm tra mapping và dọn lab

```http
GET /lab_parent_child_006/_mapping
GET /lab_parent_child_006/_count
```

Chỉ khi đã xác nhận index chứa đúng dữ liệu lab của mình và không còn cần đối chiếu mới xóa:

```http
DELETE /lab_parent_child_006
```

Lệnh này xóa toàn bộ index, product, offer và mapping. Không dùng wildcard, không xóa index ứng dụng hoặc data directory/Docker volume để dọn bài thực hành.

## 10. Vòng đời dữ liệu và các thao tác cần routing

| Thao tác | Parent | Child |
| --- | --- | --- |
| Index | Routing mặc định là `_id`; lab có thể truyền rõ `routing=parent_id` | Bắt buộc routing bằng ID của parent hoặc routing gốc đã dùng cho parent |
| GET | Routing theo parent | Phải truyền đúng routing |
| Update | Routing theo parent | Phải truyền đúng routing |
| Delete | Routing theo parent | Phải truyền đúng routing |
| Search toàn index | Không bắt buộc routing | Không bắt buộc routing |
| Search một quan hệ cha đã biết | Có thể giới hạn bằng routing | `parent_id` query có thể kết hợp `?routing=parent_id` để chỉ tìm shard tương ứng |

Join field không phải hệ quản trị quan hệ. Không dựa vào nó để có foreign key constraint, transaction nhiều document hoặc cascade delete giống RDBMS. Ứng dụng cần quản lý vòng đời:

- Tạo parent trước, sau đó tạo child với routing đúng.
- Khi đổi parent của một child, cần có quy trình chuyển quan hệ có kiểm soát, bảo đảm xóa/ghi lại child với routing mới.
- Khi xóa parent, không giả định Elasticsearch tự động cascade xóa mọi child. Ứng dụng cần xác định và xóa/di chuyển child theo chính sách nghiệp vụ trước hoặc sau thao tác parent.
- Khi reindex hoặc tạo index mới, phải giữ đúng `_id`, join metadata và routing của từng document.

## 11. Hiệu năng: join query và global ordinals

### 11.1. Join query có chi phí đáng kể

`has_child` và `has_parent` cần kết hợp quan hệ giữa nhiều document. Chúng thường chậm hơn query term/full-text thông thường; hiệu năng suy giảm khi số lượng child match hoặc số parent match tăng. Mỗi join query trong một search có thể làm thời gian truy vấn tăng đáng kể.

Không dùng parent-child chỉ vì dữ liệu có quan hệ cha-con. Trước khi triển khai, hãy so sánh với:

- Denormalize các thuộc tính cần tìm vào document đọc.
- `nested` nếu child là object con nằm trong một document và được truy vấn cùng parent.
- Tách index theo mục tiêu tìm kiếm và đồng bộ dữ liệu qua ingest/CDC.
- Query hai bước từ ứng dụng nếu tập ID trung gian nhỏ và có giới hạn rõ ràng.

### 11.2. Global ordinals

Join field sử dụng **global ordinals** để tăng tốc join. Elasticsearch mặc định xây dựng global ordinals một cách eager khi shard refresh có thay đổi. Việc này có thể:

- Tăng thời gian refresh sau khi index/update nhiều document.
- Dùng thêm heap memory.
- Tạo độ trễ khi số lượng parent ID lớn và ordinals cần được xây dựng lại.

Nếu join được dùng thường xuyên, eager loading thường giúp tránh độ trễ bất ngờ ở truy vấn đầu tiên sau refresh. Nếu join hiếm khi được dùng nhưng ingest diễn ra liên tục, có thể cấu hình `eager_global_ordinals: false` ngay trong join field khi tạo mapping:

```json
{
  "catalog_relation": {
    "type": "join",
    "relations": {
      "product": "offer"
    },
    "eager_global_ordinals": false
  }
}
```

Khi `eager_global_ordinals: false`, chi phí xây dựng ordinals được chuyển sang thời điểm truy vấn join hoặc aggregation đầu tiên cần chúng. Điều này giảm việc refresh phải xây dựng ngay nhưng có thể tạo latency spike ở query đầu tiên. Hãy đo cả ingest/refresh và search latency trước khi chọn.

Có thể quan sát fielddata/global ordinals của join field bằng:

```http
GET /_stats/fielddata?human&fields=catalog_relation%23product
GET /_nodes/stats/indices/fielddata?human&fields=catalog_relation%23product
```

### 11.3. Query đắt và cấu hình cluster

Joining queries không được thực thi nếu `search.allow_expensive_queries` được đặt thành `false`. Nếu query bị từ chối, kiểm tra cấu hình cluster và chính sách vận hành trước khi thay đổi; không bật expensive queries chỉ để che một mô hình dữ liệu chưa phù hợp.

### 11.4. Sort theo field phía bên kia quan hệ

Không thể dùng standard sort options để trực tiếp sort parent hit theo field của child hoặc child hit theo field của parent thông qua `has_child`/`has_parent`.

Các lựa chọn:

- Dùng `inner_hits.sort` để sắp xếp những child/parent được trả kèm trong mỗi hit.
- Dùng `function_score`/`script_score` để đưa giá trị liên quan vào `_score`, rồi sort theo `_score` nếu bài toán phù hợp và đã đánh giá chi phí.
- Denormalize field cần sort vào document kết quả nếu đây là truy vấn phổ biến.

Lưu ý `inner_hits.sort` chỉ sắp xếp danh sách inner hits; nó không tự sắp xếp danh sách parent/child hit ở cấp ngoài theo field của document liên quan.

## 12. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `has_child`/`has_parent` báo lỗi relation | Sai `type` hoặc `parent_type` so với mapping | Đọc mapping join field và dùng đúng tên relation. |
| Không tìm thấy child bằng GET/UPDATE/DELETE | Thiếu hoặc sai `routing` | Dùng đúng routing của parent; lưu routing key trong ứng dụng. |
| Child không được join với parent mong muốn | Parent và child nằm khác shard hoặc parent ID sai | Index child với routing của parent và kiểm tra join metadata. |
| Query trả parent dù offer không còn hàng | Child query chưa lọc `available` | Đưa điều kiện vào query bên trong `has_child`. |
| Parent không thỏa `min_children` | Số child match ít hơn ngưỡng | Kiểm tra query con trước, rồi đếm số child thực sự match. |
| Kết quả có parent nhưng thiếu offer cần hiển thị | Không bật `inner_hits` hoặc `inner_hits.size` quá nhỏ | Thêm inner hits và giới hạn số lượng phù hợp. |
| Điểm số parent bằng 0 | `score_mode: none` mặc định | Chọn `avg`, `max`, `min` hoặc `sum` nếu cần score child. |
| Child không mang score của parent | `score: false` mặc định trong `has_parent` | Đặt `score: true` khi điểm parent có ý nghĩa. |
| Query bị từ chối vì expensive | `search.allow_expensive_queries: false` | Xem lại mô hình, chính sách cluster và lựa chọn denormalize/nested. |
| Refresh hoặc query đầu tiên chậm | Global ordinals rebuild | Đo heap/refresh, cân nhắc eager loading và tần suất join. |

`ignore_unmapped: true` hữu ích khi query trên nhiều index mà một số index không có relation cần tìm. Tuy nhiên, nó có thể làm index không có mapping đó trả về rỗng mà không báo lỗi; chỉ bật khi hành vi bỏ qua là chủ đích.

## 13. Checklist thiết kế trước production

1. Quan hệ có thực sự là one-to-many với số lượng child lớn và child thay đổi độc lập không?
2. Denormalization hoặc nested có giải quyết được use case với chi phí thấp hơn không?
3. Parent/child có cùng index và cùng shard không?
4. ID parent có ổn định, duy nhất và routing key có được lưu nhất quán không?
5. Tất cả CRUD child có truyền routing đúng không?
6. Query có dùng đúng `type`/`parent_type`, `min_children`, `max_children` và `score_mode` không?
7. UI có cần `inner_hits`; đã giới hạn số inner hit và `_source` chưa?
8. Đã đo số lượng parent/child, cardinality, global ordinals heap, refresh latency và search latency chưa?
9. Đã kiểm tra `search.allow_expensive_queries` và chính sách query của cluster chưa?
10. Ứng dụng có quy trình xử lý tạo, chuyển parent, xóa parent và dọn child không?
11. Reindex, snapshot/restore và migration có bảo toàn routing cùng join metadata không?

## 14. Bài tập củng cố

1. **Mapping:** tạo quan hệ `course` → `enrollment`; xác định field nào thuộc course, field nào thuộc enrollment và khai báo join field.
2. **Routing:** index một course và ba enrollment. Thử bỏ `routing` khi index child trong index có `_routing.required: true`; giải thích lỗi và sửa request.
3. **Has child:** tìm course có ít nhất hai enrollment với `status=active`. Dùng `min_children` và `inner_hits` để hiển thị enrollment đã match.
4. **Has parent:** tìm enrollment thuộc course có `category=backend` và `published=true`. So sánh `score:false` với `score:true`.
5. **Parent ID:** khi đã biết course ID, lấy tất cả enrollment bằng `parent_id` query và routing phù hợp.
6. **Nested hay join:** so sánh danh sách địa chỉ giao hàng trong một customer với offer của product do nhiều seller cập nhật độc lập. Chọn cấu trúc và giải thích chi phí.
7. **Global ordinals:** quan sát refresh latency và heap khi tăng số lượng parent ID; thử `eager_global_ordinals:false` trên index lab riêng và so sánh thời điểm phát sinh độ trễ.
8. **Vòng đời:** mô tả thứ tự thao tác khi xóa một product có nhiều offer để tránh child mồ côi.

**Tiêu chí hoàn thành:** người học thiết kế đúng join mapping, route child cùng shard với parent, phân biệt được hướng trả kết quả của `has_child` và `has_parent`, dùng được `parent_id`/`inner_hits`, giải thích score mode và nêu được lý do cần cân nhắc denormalization trước khi dùng join.

## 15. Tài liệu tham khảo chính thức

- [Elastic — Join field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/parent-join)
- [Elastic — Has child query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-has-child-query)
- [Elastic — Has parent query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-has-parent-query)
- [Elastic — Parent ID query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-parent-id-query)
- [Elastic — Joining queries](https://www.elastic.co/docs/reference/query-languages/query-dsl/joining-queries)
- [Elastic — Retrieve inner hits](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrieve-inner-hits)
- [Elastic — Eager global ordinals](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/eager-global-ordinals)

Hành vi query, mapping, routing và global ordinals cần được đối chiếu theo **phiên bản Elasticsearch đang chạy**. Hãy benchmark với số lượng parent/child và tần suất cập nhật gần production trước khi quyết định sử dụng parent-child.

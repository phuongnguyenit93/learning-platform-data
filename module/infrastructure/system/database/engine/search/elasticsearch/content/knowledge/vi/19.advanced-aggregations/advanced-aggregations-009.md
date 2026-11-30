# Thiết kế bộ lọc nhiều chiều cho trang tìm kiếm

## 1. Faceted search giải quyết bài toán gì?

Một trang tìm kiếm sản phẩm thường có ô nhập từ khóa và danh sách kết quả. Khi catalog lớn, người dùng cần thu hẹp kết quả theo nhiều tiêu chí:

- Danh mục: keyboard, mouse, monitor.
- Thương hiệu: Logitech, Keychron, Dell.
- Khoảng giá: dưới 1 triệu, 1–3 triệu, trên 3 triệu.
- Trạng thái: còn hàng, hết hàng.
- Khu vực giao hàng hoặc cửa hàng.
- Thời gian tạo hoặc cập nhật.

Giao diện có thể hiển thị số lượng cạnh từng lựa chọn:

```text
Danh mục
  Keyboard (124)
  Mouse (86)
  Monitor (42)

Thương hiệu
  Logitech (70)
  Keychron (35)
  Dell (21)

Giá
  Dưới 1.000.000đ (18)
  1.000.000–3.000.000đ (96)
  Trên 3.000.000đ (138)
```

Mẫu giao diện này gọi là **faceted search**: người dùng kết hợp truy vấn văn bản với các facet để khám phá và lọc tập kết quả. Elasticsearch có thể trả về hits và thống kê facet trong cùng một Search request bằng Query DSL và aggregation.

Thách thức chính nằm ở semantics của bộ lọc. Khi người dùng chọn “Keyboard” và “Logitech”, hits cần thỏa cả hai lựa chọn. Nhưng facet Danh mục vẫn nên cho biết số lượng theo từng danh mục trong ngữ cảnh thương hiệu Logitech; facet Thương hiệu vẫn nên cho biết số lượng theo từng thương hiệu trong ngữ cảnh Keyboard. Nếu mọi facet đều bị áp dụng tất cả bộ lọc đã chọn, các lựa chọn thay thế có thể biến mất hoặc chỉ còn một bucket được chọn.

Bài thuộc chương **Aggregation nâng cao** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Module học lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search, shard, tối ưu truy vấn, bảo mật và tích hợp Java/Spring Data Elasticsearch.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Thiết kế luồng faceted search gồm query, mandatory filters, selected filters và aggregations.
2. Phân biệt query filter, `post_filter`, filter aggregation và filters aggregation.
3. Tạo facet counts theo kiểu self-excluding để mỗi facet bỏ qua lựa chọn hiện tại của chính nó.
4. Thiết kế semantics OR trong cùng một facet và AND giữa các facet.
5. Xây dựng facet cho keyword, numeric range, date và nested fields.
6. Xử lý selected values, bucket count, sai số và cardinality.
7. Giới hạn số bucket và tối ưu hiệu năng.
8. Tích hợp truy vấn vào API Java/Spring và quản lý trạng thái bộ lọc ở giao diện.

## 2. Mô hình dữ liệu và document grain

Ví dụ chính sử dụng catalog sản phẩm. Một document đại diện cho một sản phẩm, với các thuộc tính:

| Field | Kiểu mapping | Vai trò |
|---|---|---|
| `product_id` | `keyword` | Mã sản phẩm |
| `tenant_id` | `keyword` | Phạm vi dữ liệu theo tenant |
| `name` | `text` | Tìm kiếm toàn văn |
| `description` | `text` | Tìm kiếm toàn văn |
| `category` | `keyword` | Facet danh mục |
| `brand` | `keyword` | Facet thương hiệu |
| `region` | `keyword` | Facet khu vực |
| `status` | `keyword` | Trạng thái sản phẩm |
| `price` | `long` hoặc `scaled_float` | Facet giá và sort |
| `available` | `boolean` | Lọc còn hàng |
| `created_at` | `date` | Facet thời gian |
| `variants` | `nested` | Thuộc tính biến thể có quan hệ với nhau |

Facet thường dùng field `keyword`, numeric hoặc date. Không aggregate trực tiếp trên field `text` mặc định chỉ để lấy danh sách lựa chọn; hãy khai báo multi-field nếu cần vừa full-text vừa exact-value grouping:

```json
{
  "name": {
    "type": "text",
    "fields": {
      "raw": {
        "type": "keyword"
      }
    }
  }
}
```

Search trên `name`; terms aggregation trên `name.raw` nếu thực sự cần facet theo tên chính xác.

### 2.1. Một document đại diện cho một sản phẩm

Trong ví dụ này, `doc_count` của facet category là số sản phẩm thuộc category. Nếu index lưu một document cho mỗi SKU/variant hoặc một document cho mỗi order line, ý nghĩa count sẽ khác. Hãy xác định document grain trước khi đặt tên cho số lượng trên giao diện.

### 2.2. Tạo index lab

```http
PUT /catalog-facets-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "region": { "type": "keyword" },
      "status": { "type": "keyword" },
      "price": { "type": "long" },
      "available": { "type": "boolean" },
      "created_at": { "type": "date" }
    }
  }
}
```

`number_of_replicas: 0` chỉ dành cho lab một node. Production cần replica theo yêu cầu sẵn sàng và topology của cluster.

### 2.3. Nạp dữ liệu mẫu

```http
POST /catalog-facets-lab/_bulk?refresh=wait_for
{"index":{"_id":"p-001"}}
{"product_id":"p-001","tenant_id":"tenant-a","name":"Logitech wireless keyboard","description":"Compact wireless keyboard for office","category":"keyboard","brand":"Logitech","region":"south","status":"active","price":1290000,"available":true,"created_at":"2026-01-05T10:00:00+07:00"}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","tenant_id":"tenant-a","name":"Keychron mechanical keyboard","description":"Mechanical keyboard with hot swap switches","category":"keyboard","brand":"Keychron","region":"north","status":"active","price":2890000,"available":true,"created_at":"2026-02-10T10:00:00+07:00"}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","tenant_id":"tenant-a","name":"Dell office monitor","description":"Monitor for productivity and office use","category":"monitor","brand":"Dell","region":"south","status":"active","price":4290000,"available":true,"created_at":"2026-02-15T10:00:00+07:00"}
{"index":{"_id":"p-004"}}
{"product_id":"p-004","tenant_id":"tenant-a","name":"Logitech gaming mouse","description":"Wireless gaming mouse with optical sensor","category":"mouse","brand":"Logitech","region":"south","status":"active","price":890000,"available":true,"created_at":"2026-03-01T10:00:00+07:00"}
{"index":{"_id":"p-005"}}
{"product_id":"p-005","tenant_id":"tenant-a","name":"Keychron compact keyboard","description":"Compact mechanical keyboard for travel","category":"keyboard","brand":"Keychron","region":"central","status":"active","price":1990000,"available":false,"created_at":"2026-03-12T10:00:00+07:00"}
{"index":{"_id":"p-006"}}
{"product_id":"p-006","tenant_id":"tenant-a","name":"Dell ultrawide monitor","description":"Wide display for design and productivity","category":"monitor","brand":"Dell","region":"north","status":"active","price":7990000,"available":true,"created_at":"2026-04-01T10:00:00+07:00"}
{"index":{"_id":"p-007"}}
{"product_id":"p-007","tenant_id":"tenant-a","name":"Logitech office mouse","description":"Ergonomic mouse for office work","category":"mouse","brand":"Logitech","region":"north","status":"inactive","price":650000,"available":false,"created_at":"2026-04-10T10:00:00+07:00"}
{"index":{"_id":"p-008"}}
{"product_id":"p-008","tenant_id":"tenant-b","name":"Logitech keyboard","description":"Wireless keyboard","category":"keyboard","brand":"Logitech","region":"south","status":"active","price":1190000,"available":true,"created_at":"2026-04-12T10:00:00+07:00"}
{"index":{"_id":"p-009"}}
{"product_id":"p-009","tenant_id":"tenant-a","name":"Generic USB hub","description":"USB hub for laptop accessories","category":"accessory","brand":"Generic","region":"central","status":"active","price":390000,"available":true,"created_at":"2026-05-02T10:00:00+07:00"}
```

Bulk body dùng NDJSON, không phải JSON array. Mỗi action và source là một dòng riêng; request thực tế cần newline cuối. Kiểm tra `errors` và từng `items`.

## 3. Luồng xử lý một faceted search request

Một request thường gồm bốn phần:

1. **Text query:** nội dung người dùng nhập, ví dụ `wireless keyboard`.
2. **Mandatory filters:** điều kiện bắt buộc do hệ thống áp dụng, như tenant, quyền truy cập, trạng thái được phép.
3. **Selected facet filters:** lựa chọn người dùng đang bật, như category, brand, region, price range.
4. **Facet aggregations:** thống kê các lựa chọn có thể hiển thị cùng số lượng.

Luồng dữ liệu:

```text
Text query + mandatory filters
              |
              v
       Search query scope
              |
       +------+------------------------+
       |                               |
       v                               v
  post_filter                    aggregations
  selected facets                facet-specific filters
       |                         (exclude own dimension)
       v                               |
   Search hits                         v
   after all selections           Facet buckets + counts
       |                               |
       +---------------+---------------+
                       v
             Search response
                       |
                       v
             Faceted search UI
```

Điểm quan trọng:

- Query filter áp dụng cho hits và aggregation.
- `post_filter` áp dụng cho hits sau khi aggregation đã được tính.
- Filter aggregation áp dụng điều kiện cho một nhánh aggregation.
- Muốn mỗi facet phản ánh lựa chọn của các facet khác nhưng bỏ qua lựa chọn của chính nó, cần tạo filter riêng cho từng facet.

## 4. Query filter, post_filter và filter aggregation

Ba cơ chế này dễ bị nhầm lẫn nhưng có phạm vi khác nhau.

| Cơ chế | Ảnh hưởng hits | Ảnh hưởng aggregations | Mục đích |
|---|---|---|---|
| `query.bool.filter` | Có | Có | Điều kiện nền bắt buộc và phạm vi dữ liệu chung |
| `post_filter` | Có | Không | Áp dụng selected facets lên hits nhưng giữ aggregation ở query scope |
| `filter` aggregation | Không lọc hits trực tiếp | Chỉ lọc nhánh aggregation chứa nó | Tính một facet trong một tập con riêng |
| `filters` aggregation | Không lọc hits trực tiếp | Tạo nhiều bucket theo nhiều filter | Thống kê các nhóm điều kiện cố định |

### 4.1. Mandatory filter đặt trong query

Tenant và quyền truy cập phải được áp dụng ở server:

```json
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "wireless keyboard",
            "fields": ["name^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "active" } }
      ]
    }
  }
}
```

Mọi hit và aggregation bên dưới đều bị giới hạn trong tenant A và status active. Không đưa điều kiện bảo mật vào `post_filter` do client tự điều khiển.

### 4.2. Selected facets đặt trong post_filter

Ví dụ người dùng chọn category keyboard và brand Logitech:

```http
GET /catalog-facets-lab/_search
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "wireless",
            "fields": ["name^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "active" } }
      ]
    }
  },
  "post_filter": {
    "bool": {
      "filter": [
        { "term": { "category": "keyboard" } },
        { "term": { "brand": "Logitech" } }
      ]
    }
  },
  "aggs": {
    "categories": {
      "terms": {
        "field": "category",
        "size": 20
      }
    }
  }
}
```

Hits chỉ gồm sản phẩm keyboard của Logitech trong tenant A và đang active. Aggregation `categories` không bị `post_filter` tác động; nó thống kê category trong query scope gồm tenant A và status active.

Đây là hành vi hữu ích khi muốn facet không bị thu hẹp bởi chính các lựa chọn người dùng. Tuy nhiên, nếu muốn category counts vẫn chịu ảnh hưởng của brand/region đang chọn nhưng bỏ qua category selection, cần self-excluding filter aggregations ở phần tiếp theo.

## 5. OR trong một facet, AND giữa các facet

Semantics phổ biến trong faceted search:

- Chọn nhiều giá trị trong cùng một facet thường là OR.
- Chọn giá trị ở các facet khác nhau thường là AND.

Ví dụ:

```text
category = keyboard OR mouse
brand = Logitech OR Keychron
region = south

Kết quả:
(keyboard OR mouse)
AND (Logitech OR Keychron)
AND south
```

### 5.1. Terms query biểu diễn OR

```json
{
  "terms": {
    "brand": ["Logitech", "Keychron"]
  }
}
```

Document khớp nếu field `brand` có một trong các giá trị được liệt kê. Với multi-valued field, chỉ cần có ít nhất một giá trị giao với danh sách terms.

### 5.2. Bool filter biểu diễn AND

```json
{
  "bool": {
    "filter": [
      { "terms": { "category": ["keyboard", "mouse"] } },
      { "terms": { "brand": ["Logitech", "Keychron"] } },
      { "term": { "region": "south" } }
    ]
  }
}
```

Mỗi filter trong `bool.filter` phải được thỏa mãn. Bên trong từng `terms` query, các giá trị vẫn mang semantics OR.

### 5.3. Khi cần AND giữa các giá trị cùng facet

Ví dụ facet Tags yêu cầu sản phẩm phải có cả `wireless` và `office`. Một `terms` query chỉ yêu cầu có ít nhất một giá trị. Dùng nhiều term clauses:

```json
{
  "bool": {
    "filter": [
      { "term": { "tags": "wireless" } },
      { "term": { "tags": "office" } }
    ]
  }
}
```

Nếu field là mảng keyword, hai term filter buộc document phải chứa cả hai tag. Hãy định nghĩa semantics này ở API và UI, vì người dùng có thể kỳ vọng OR hoặc AND tùy loại facet.

## 6. Self-excluding facets: mỗi facet bỏ qua chính lựa chọn của nó

Đây là mẫu thiết kế quan trọng cho trang tìm kiếm nhiều chiều.

Giả sử người dùng đang chọn:

- Category: keyboard.
- Brand: Logitech.
- Region: south.

Hits cần thỏa cả ba điều kiện. Nhưng facet counts nên được tính như sau:

| Facet đang hiển thị | Các lựa chọn được áp dụng để tính count |
|---|---|
| Category | Brand + Region |
| Brand | Category + Region |
| Region | Category + Brand |

Ví dụ, facet Category trả lời: “Trong sản phẩm của Logitech ở khu vực south, có bao nhiêu keyboard, mouse, monitor?” Nó bỏ qua lựa chọn category keyboard hiện tại để người dùng có thể nhìn thấy các category khác.

### 6.1. Query đầy đủ với post_filter và filter aggregation

```http
GET /catalog-facets-lab/_search
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "wireless",
            "fields": ["name^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "active" } }
      ]
    }
  },
  "post_filter": {
    "bool": {
      "filter": [
        { "terms": { "category": ["keyboard"] } },
        { "terms": { "brand": ["Logitech"] } },
        { "terms": { "region": ["south"] } }
      ]
    }
  },
  "aggs": {
    "category_facet": {
      "filter": {
        "bool": {
          "filter": [
            { "terms": { "brand": ["Logitech"] } },
            { "terms": { "region": ["south"] } }
          ]
        }
      },
      "aggs": {
        "values": {
          "terms": {
            "field": "category",
            "size": 20
          }
        }
      }
    },
    "brand_facet": {
      "filter": {
        "bool": {
          "filter": [
            { "terms": { "category": ["keyboard"] } },
            { "terms": { "region": ["south"] } }
          ]
        }
      },
      "aggs": {
        "values": {
          "terms": {
            "field": "brand",
            "size": 20
          }
        }
      }
    },
    "region_facet": {
      "filter": {
        "bool": {
          "filter": [
            { "terms": { "category": ["keyboard"] } },
            { "terms": { "brand": ["Logitech"] } }
          ]
        }
      },
      "aggs": {
        "values": {
          "terms": {
            "field": "region",
            "size": 20
          }
        }
      }
    }
  }
}
```

Mỗi facet có một filter bucket riêng. Điều kiện chung tenant/status nằm trong top-level query nên được áp dụng cho tất cả facet. Mỗi filter bucket thêm các selected dimensions khác, bỏ qua chính dimension đang thống kê.

### 6.2. Đọc response

Response có cấu trúc rút gọn:

```json
{
  "hits": {
    "total": { "value": 1, "relation": "eq" },
    "hits": [
      { "_id": "p-001" }
    ]
  },
  "aggregations": {
    "category_facet": {
      "doc_count": 2,
      "values": {
        "buckets": [
          { "key": "keyboard", "doc_count": 1 },
          { "key": "mouse", "doc_count": 1 }
        ]
      }
    },
    "brand_facet": {
      "doc_count": 1,
      "values": {
        "buckets": [
          { "key": "Logitech", "doc_count": 1 }
        ]
      }
    },
    "region_facet": {
      "doc_count": 1,
      "values": {
        "buckets": [
          { "key": "south", "doc_count": 1 }
        ]
      }
    }
  }
}
```

Đây là response minh họa để đọc cấu trúc, không phải output được bảo đảm cho mọi dữ liệu. `doc_count` của filter bucket cha là số document sau các điều kiện facet khác; `values.buckets` là danh sách lựa chọn và count của facet đó.

### 6.3. Vì sao không chỉ dùng post_filter?

Nếu chỉ dùng `post_filter` với tất cả selected facets, aggregation sẽ không nhìn thấy các selected filters. Điều đó có thể phù hợp với kiểu “luôn hiển thị facet counts trong toàn bộ query scope”, nhưng không tạo được self-excluding counts có xét các facet khác.

Filter aggregation giải quyết phần còn thiếu bằng cách áp dụng riêng các lựa chọn cần thiết cho từng chiều.

## 7. Facet dạng khoảng giá

Facet giá thường hiển thị các dải cố định:

- Dưới 1.000.000.
- 1.000.000 đến dưới 3.000.000.
- 3.000.000 đến dưới 8.000.000.
- Từ 8.000.000 trở lên.

Có thể dùng `range` aggregation:

```http
GET /catalog-facets-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "price_facet": {
      "range": {
        "field": "price",
        "keyed": true,
        "ranges": [
          { "key": "under_1m", "to": 1000000 },
          { "key": "1m_3m", "from": 1000000, "to": 3000000 },
          { "key": "3m_8m", "from": 3000000, "to": 8000000 },
          { "key": "8m_plus", "from": 8000000 }
        ]
      }
    }
  }
}
```

### 7.1. Biên khoảng

Range aggregation dùng khoảng nửa mở:

- `from` được tính gồm.
- `to` không được tính gồm.

Do đó các khoảng liền nhau không bị đếm trùng ở biên. Giá đúng 1.000.000 thuộc bucket `1m_3m`, không thuộc `under_1m`.

### 7.2. Self-excluding cho price facet

Nếu người dùng đang chọn price range, hits phải áp dụng range đã chọn. Nhưng price facet nên được tính với các facet khác và bỏ qua selected price range. Đặt range selection trong `post_filter`; trong aggregation `price_facet`, dùng filter bucket áp dụng category/brand/region nhưng không thêm price range.

Ví dụ:

```http
GET /catalog-facets-lab/_search
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "active" } }
      ]
    }
  },
  "post_filter": {
    "bool": {
      "filter": [
        { "term": { "category": "keyboard" } },
        { "term": { "brand": "Logitech" } },
        {
          "range": {
            "price": {
              "gte": 1000000,
              "lt": 3000000
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "price_facet": {
      "filter": {
        "bool": {
          "filter": [
            { "term": { "category": "keyboard" } },
            { "term": { "brand": "Logitech" } }
          ]
        }
      },
      "aggs": {
        "ranges": {
          "range": {
            "field": "price",
            "keyed": true,
            "ranges": [
              { "key": "under_1m", "to": 1000000 },
              { "key": "1m_3m", "from": 1000000, "to": 3000000 },
              { "key": "3m_8m", "from": 3000000, "to": 8000000 },
              { "key": "8m_plus", "from": 8000000 }
            ]
          }
        }
      }
    }
  }
}
```

## 8. Facet dạng thời gian

Facet thời gian có thể hiển thị số kết quả theo ngày, tuần hoặc tháng. Dùng `date_histogram` khi muốn bucket theo timeline:

```http
GET /catalog-facets-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "created_by_month": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "month",
        "time_zone": "Asia/Ho_Chi_Minh",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-01-01",
          "max": "2026-06-30"
        }
      }
    }
  }
}
```

- `calendar_interval: month` theo tháng lịch.
- `fixed_interval: 30d` theo khoảng cố định 30 ngày, không tương đương tháng lịch.
- `time_zone` căn bucket theo múi giờ nghiệp vụ.
- `min_doc_count: 0` cùng bounds phù hợp để hiển thị bucket không có document.

Nếu người dùng chọn một khoảng thời gian, áp dụng range vào hits qua `post_filter` và tính facet timeline trong filter bucket bỏ qua lựa chọn thời gian nhưng vẫn giữ các facet khác. Top-level query range dùng cho phạm vi báo cáo bắt buộc, ví dụ chỉ dữ liệu của một năm tài chính.

## 9. Filters aggregation cho các lựa chọn cố định

Khi các bucket là nhóm nghiệp vụ được định nghĩa trước, dùng `filters` aggregation thay cho `terms`.

Ví dụ trạng thái còn hàng và hết hàng:

```http
GET /catalog-facets-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "availability_facet": {
      "filters": {
        "filters": {
          "in_stock": {
            "term": {
              "available": true
            }
          },
          "out_of_stock": {
            "term": {
              "available": false
            }
          }
        }
      }
    }
  }
}
```

Mỗi filter tạo một bucket có key do ứng dụng đặt. Các filter có thể chồng lấn; một document có thể đóng góp vào nhiều bucket nếu thỏa nhiều điều kiện.

### 9.1. Khi nào dùng filters aggregation?

- Facet có tập lựa chọn cố định, ví dụ còn hàng/hết hàng.
- Muốn gắn nhãn bucket thân thiện với UI.
- Muốn thống kê các điều kiện phức tạp không tương ứng một field đơn.
- Muốn tạo nhiều nhánh thống kê khác nhau trong cùng request.

Với danh sách brand/category không biết trước, `terms` thường phù hợp hơn.

## 10. Nested facets cho biến thể sản phẩm

Một sản phẩm có thể có nhiều biến thể với màu và kích cỡ. Nếu các field trong mỗi phần tử cần giữ quan hệ, mapping `variants` là `nested`.

### 10.1. Mapping

```http
PUT /catalog-variants-lab
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "name": { "type": "text" },
      "variants": {
        "type": "nested",
        "properties": {
          "color": { "type": "keyword" },
          "size": { "type": "keyword" },
          "sku": { "type": "keyword" },
          "available": { "type": "boolean" }
        }
      }
    }
  }
}
```

### 10.2. Query và aggregation trong nested scope

Để tìm sản phẩm có variant màu black, dùng nested query. Để hiển thị facet màu, chuyển sang nested scope bằng nested aggregation:

```http
GET /catalog-variants-lab/_search
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        {
          "nested": {
            "path": "variants",
            "query": {
              "term": {
                "variants.available": true
              }
            }
          }
        }
      ]
    }
  },
  "post_filter": {
    "nested": {
      "path": "variants",
      "query": {
        "term": {
          "variants.color": "black"
        }
      }
    }
  },
  "aggs": {
    "variant_scope": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "available_variants": {
          "filter": {
            "term": {
              "variants.available": true
            }
          },
          "aggs": {
            "colors": {
              "terms": {
                "field": "variants.color",
                "size": 20
              },
              "aggs": {
                "parent_products": {
                  "reverse_nested": {}
                }
              }
            }
          }
        }
      }
    }
  }
}
```

Trong ví dụ:

- Query nested bắt buộc sản phẩm có ít nhất một variant available.
- `post_filter` yêu cầu sản phẩm có variant màu black.
- Aggregation `variant_scope` chuyển vào nested scope; bucket `available_variants` chỉ giữ các variant còn hàng trước khi thống kê màu. Nhánh này không bị post_filter màu black tác động.
- `colors.buckets[].doc_count` đếm nested variant documents.
- `parent_products.doc_count` đếm parent product documents được liên kết với bucket màu.

Nếu cần facet color tự loại trừ lựa chọn color nhưng vẫn chịu ảnh hưởng của selected size, hãy đưa nested filter size vào nhánh facet color; không đưa selected color vào nhánh đó. Khi nhiều nested dimensions phải cùng thuộc một variant, đặt các điều kiện trong cùng một nested query để giữ quan hệ trên cùng nested object. Hai nested query riêng có thể khớp hai variant khác nhau của cùng một parent.

## 11. Selected values và lựa chọn không còn xuất hiện trong top buckets

Terms aggregation thường chỉ trả top N bucket theo ordering. Một lựa chọn đang được chọn có thể biến mất khỏi mảng `buckets` nếu count của nó thấp hoặc `size` quá nhỏ.

Điều này gây lỗi giao diện:

- Người dùng không nhìn thấy checkbox đang bật.
- Không thể bỏ lựa chọn dễ dàng.
- Facet counts có thể thay đổi khi chọn một giá trị và làm mất chính giá trị đó khỏi response.

### 11.1. Các cách xử lý

1. Đảm bảo UI luôn giữ selected values từ trạng thái filter hiện tại, kể cả khi response không có bucket.
2. Tăng Terms `size` hợp lý để trả thêm lựa chọn.
3. Dùng `include` nếu chỉ cần một tập giá trị được chỉ định; lưu ý include giới hạn kết quả vào các giá trị đó và không tự kết hợp top N khác.
4. Tạo các filter buckets riêng cho selected values để lấy count chính xác cho chúng, sau đó merge với top terms ở tầng ứng dụng.
5. Trả selected values trong một phần response riêng của API, không phụ thuộc hoàn toàn vào danh sách top terms.

### 11.2. Giữ trạng thái filter trong URL

URL có thể biểu diễn trạng thái:

```text
/search?q=wireless
  &category=keyboard,mouse
  &brand=Logitech
  &price_min=500000
  &price_max=3000000
  &region=south
```

Lợi ích:

- Người dùng có thể bookmark/chia sẻ kết quả.
- Back/forward của trình duyệt khôi phục lựa chọn.
- Backend có thể tái tạo request từ trạng thái rõ ràng.
- Analytics có thể phân tích cách người dùng kết hợp facet.

Backend phải parse và validate từng giá trị; không tin trực tiếp URL như nguồn phân quyền.

## 12. Sort, pagination và facet counts

Hits và facet buckets có hai quy tắc phân trang riêng:

- Hits dùng `from`/`size` hoặc `search_after`/PIT cho pagination sâu.
- Terms aggregation dùng `size` để trả top bucket, không phải pagination tất cả bucket.
- Composite aggregation dùng `after`/`after_key` để duyệt bucket theo từng trang.

Nếu UI chỉ hiển thị top 10 brand, Terms aggregation là phù hợp. Nếu cần duyệt hàng nghìn category/tag để export hoặc xử lý batch, cân nhắc Composite aggregation thay vì tăng Terms `size` quá lớn.

### 12.1. Count và sai số phân tán

Terms aggregation chạy trên nhiều shard có thể có count chưa chính xác tuyệt đối nếu shard không gửi đủ candidate. Với facet cần count đáng tin cậy:

- Chọn ordering phù hợp, thường là `_count: desc` cho top phổ biến.
- Tăng `shard_size` có kiểm soát.
- Dùng `show_term_doc_count_error` khi ordering hỗ trợ.
- Đọc `doc_count_error_upper_bound`.
- Không coi `sum_other_doc_count` là số document duy nhất ngoài top.

Nếu facet cần liệt kê mọi giá trị theo key, xem xét Composite aggregation. Việc đổi sang Composite không tự làm một query top-N có semantics tương đương; cần thiết kế cách duyệt và tổng hợp riêng.

## 13. Thiết kế response API cho giao diện

Không nhất thiết phải trả nguyên cấu trúc Elasticsearch cho frontend. Service có thể chuyển kết quả sang DTO ổn định:

```json
{
  "query": "wireless keyboard",
  "total": 24,
  "items": [
    {
      "id": "p-001",
      "name": "Logitech wireless keyboard",
      "price": 1290000
    }
  ],
  "facets": {
    "category": [
      {
        "value": "keyboard",
        "count": 8,
        "selected": true
      },
      {
        "value": "mouse",
        "count": 3,
        "selected": false
      }
    ],
    "brand": [
      {
        "value": "Logitech",
        "count": 6,
        "selected": true
      }
    ],
    "price": [
      {
        "key": "under_1m",
        "from": null,
        "to": 1000000,
        "count": 4
      }
    ]
  },
  "appliedFilters": {
    "category": ["keyboard"],
    "brand": ["Logitech"]
  }
}
```

Đây là schema minh họa. DTO nên thống nhất:

- `value` hoặc `key`: giá trị máy đọc.
- `label`: nhãn hiển thị do ứng dụng quản lý.
- `count`: số document theo semantics đã định nghĩa.
- `selected`: trạng thái lựa chọn hiện tại.
- `from`/`to`: biên range, thống nhất inclusive/exclusive.
- `errorUpperBound`: có thể trả khi count của Terms aggregation có sai số.

### 13.1. Đếm kết quả

Search response có `hits.total.value` và `hits.total.relation`. Nếu bật `track_total_hits` với giới hạn hoặc để mặc định, total có thể là lower bound thay vì số chính xác. UI nên xử lý `relation: "gte"` khác với `relation: "eq"` và tránh hiển thị số chính xác khi backend chỉ đảm bảo cận dưới.

## 14. Tối ưu hiệu năng faceted search

Một Search request nhiều facet có thể tạo nhiều bucket và sub-aggregation. Một số nguyên tắc:

1. Dùng `size: 0` nếu endpoint chỉ trả facet counts; nếu cần hits thì đặt Search size đúng nhu cầu.
2. Đưa mandatory filters vào top-level query để giảm tập document đầu vào.
3. Chỉ tạo facet mà giao diện đang hiển thị hoặc cần cho bước tiếp theo.
4. Giữ Terms `size` nhỏ theo số lựa chọn UI cần.
5. Chọn `shard_size` dựa trên sai số và latency thực tế.
6. Tránh Terms trên field cardinality rất cao nếu không cần.
7. Giới hạn số facet và độ sâu lồng nhau.
8. Dùng `keyword`, numeric và date mapping đúng loại; tránh fielddata trên text.
9. Theo dõi heap, latency, response size và aggregation circuit breaker.
10. Với facet lặp lại và dữ liệu lớn, cân nhắc pre-aggregation hoặc transform.

### 14.1. Bucket explosion

Nếu một request có 20 category × 30 brand × 12 month, cây aggregation có thể tạo hàng nghìn bucket trung gian. Mỗi facet self-excluding còn có thể lặp lại một số điều kiện và tạo thêm công việc.

Elasticsearch có giới hạn `search.max_buckets`. Không tăng giới hạn này chỉ để che một query tạo quá nhiều bucket; hãy giảm cardinality, số chiều, size hoặc chuyển sang Composite/pipeline phù hợp.

### 14.2. Cache và request stability

Filter context có thể tận dụng cơ chế cache phù hợp của Elasticsearch, nhưng không phải mọi filter đều được cache và không nên thiết kế dựa trên giả định mọi request sẽ cache hit. URL/state ổn định và query structure nhất quán có thể giúp vận hành dễ quan sát hơn; đo trên workload thực tế.

## 15. Bảo mật và multi-tenancy

Faceted search thường trả về count, tên category, brand hoặc region. Các con số này cũng có thể làm lộ thông tin tenant nếu filter bảo mật bị thiếu.

- Tenant ID phải lấy từ identity/security context phía server.
- Mọi nhánh aggregation phải nằm dưới top-level query đã áp dụng mandatory tenant filter.
- Không để client truyền raw Query DSL hoặc field name tùy ý.
- Whitelist các facet field, range và sort được hỗ trợ.
- Giới hạn `size`, `shard_size`, khoảng thời gian và số chiều.
- Phân quyền endpoint debug/aggregation và ghi audit khi cần.

`post_filter` chỉ là cơ chế lọc kết quả tìm kiếm theo lựa chọn UI. Nó không phải ranh giới bảo mật thay cho top-level authorization filter.

## 16. Tích hợp Java API Client

Ví dụ service tạo Search request có text query, mandatory tenant filter, selected facets trong `post_filter` và Terms aggregation:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch._types.FieldValue;
import java.io.IOException;
import java.util.List;

public class ProductSearchService {
    private final ElasticsearchClient client;

    public ProductSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<Product> search(
            String text,
            String tenantId,
            List<String> selectedCategories,
            List<String> selectedBrands) throws IOException {

        return client.search(s -> s
            .index("catalog-facets-lab")
            .size(20)
            .query(q -> q.bool(b -> {
                b.filter(f -> f.term(t -> t
                    .field("tenant_id")
                    .value(tenantId)
                ));
                b.filter(f -> f.term(t -> t
                    .field("status")
                    .value("active")
                ));
                if (text != null && !text.isBlank()) {
                    b.must(m -> m.multiMatch(mm -> mm
                        .query(text)
                        .fields("name^3", "description")
                    ));
                }
                return b;
            }))
            .postFilter(q -> q.bool(b -> {
                if (!selectedCategories.isEmpty()) {
                    b.filter(f -> f.terms(t -> t
                        .field("category")
                        .terms(v -> v.value(selectedCategories.stream()
                            .map(FieldValue::of)
                            .toList()))
                    ));
                }
                if (!selectedBrands.isEmpty()) {
                    b.filter(f -> f.terms(t -> t
                        .field("brand")
                        .terms(v -> v.value(selectedBrands.stream()
                            .map(FieldValue::of)
                            .toList()))
                    ));
                }
                return b;
            }))
            .aggregations("categories", a -> a
                .terms(t -> t.field("category").size(20))
            )
            .aggregations("brands", a -> a
                .terms(t -> t.field("brand").size(20))
            ),
            Product.class
        );
    }
}
```

Đoạn code minh họa phần query và `post_filter`; hai aggregation `categories`/`brands` ở đây chưa phải self-excluding. Để có self-excluding counts, khai báo từng aggregation dưới filter bucket như REST request ở mục 6, lặp lại các selected dimensions ngoại trừ dimension đang thống kê. Tên builder và generated types có thể khác theo phiên bản Java API Client.

### 16.1. Spring Data Elasticsearch

Trong ứng dụng Spring Boot, có thể inject `ElasticsearchClient` hoặc `ElasticsearchOperations` vào service. Một cách tổ chức:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import org.springframework.stereotype.Service;

@Service
public class FacetedCatalogService {
    private final ElasticsearchClient client;

    public FacetedCatalogService(ElasticsearchClient client) {
        this.client = client;
    }

    // 1. Read authenticated tenant from the security context.
    // 2. Validate text, selected facet values and range boundaries.
    // 3. Build query + post_filter + self-excluding aggregations.
    // 4. Execute one search request.
    // 5. Map hits and aggregation buckets to a stable response DTO.
}
```

Tách việc parse filter, build Query DSL và map response thành các thành phần riêng để dễ test. Không đưa toàn bộ logic filter vào controller.

## 17. Thiết kế trạng thái filter ở frontend

Frontend nên quản lý state có cấu trúc:

```json
{
  "q": "wireless keyboard",
  "category": ["keyboard", "mouse"],
  "brand": ["Logitech"],
  "region": ["south"],
  "price": {
    "min": 500000,
    "max": 3000000
  },
  "available": true
}
```

Các thao tác thường gặp:

- Chọn/bỏ một option trong facet.
- Chọn nhiều option cùng facet.
- Xóa một facet hoặc một chip filter.
- Clear all.
- Cập nhật URL query parameters.
- Gửi request mới và reset pagination về trang đầu.

Khi một lựa chọn thay đổi, backend cần tính lại hits và facet counts theo semantics đã thống nhất. UI không nên tự suy ra count bằng cách cộng/trừ từ response cũ vì các facet counts phụ thuộc những chiều còn lại.

### 17.1. Debounce và request race

Với text input, có thể debounce để tránh gửi request cho từng phím. Khi người dùng thay đổi facet liên tục, request cũ có thể hoàn tất sau request mới. Frontend cần gắn request sequence hoặc cơ chế cancellation để không ghi đè kết quả mới bằng response cũ.

### 17.2. Không nhầm zero count với không có bucket

Bucket không xuất hiện có thể vì:

- Không có document thỏa điều kiện.
- Terms `size` không đủ hoặc bucket không nằm trong top N.
- Selected filter ở dimension khác đã loại hết document.
- Giá trị được chọn chưa được merge vào danh sách selected options.

Nếu UI cần hiển thị lựa chọn count 0, backend phải có danh sách facet vocabulary hoặc filter buckets cố định; Terms aggregation chỉ tạo bucket cho giá trị có document phù hợp.

## 18. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Facet chỉ còn giá trị đang chọn | Aggregation bị lọc bởi chính selected facet | Dùng self-excluding filter aggregation cho từng chiều. |
| Hits không áp dụng lựa chọn UI | Selected filters chưa nằm trong `post_filter` hoặc query | Xây selected filters nhất quán và kiểm tra request thực tế. |
| Facet counts bỏ qua tất cả selected dimensions | Chỉ dùng `post_filter`; aggregation không chịu tác động của nó | Thêm filter bucket riêng cho từng facet và áp dụng các chiều còn lại. |
| Chọn hai brand nhưng kết quả yêu cầu cả hai | Dùng nhiều filter `term` thay vì một `terms` query | Dùng `terms` cho OR trong cùng facet. |
| Tags phải chứa tất cả giá trị nhưng kết quả chỉ chứa một | Dùng `terms` query có semantics OR | Dùng nhiều `term` clauses trong `bool.filter` cho AND. |
| Giá ở biên bị đếm hai lần | Range boundaries bị định nghĩa chồng lấn | Dùng khoảng nửa mở, thống nhất inclusive/exclusive. |
| Selected value biến mất khỏi danh sách | Bucket nằm ngoài Terms top N | Giữ selected values riêng, tăng size hợp lý hoặc lấy bucket count riêng. |
| Facet nested đếm nhiều hơn số sản phẩm | `doc_count` đang đếm nested documents | Dùng `reverse_nested` để đếm parent documents. |
| Nested color và size khớp hai variant khác nhau | Điều kiện được đặt trong hai nested query riêng | Đặt điều kiện cần cùng variant trong một nested query. |
| Count thay đổi giữa các shard | Terms candidate selection và shard size | Kiểm tra error bound, ordering và tăng shard_size có đo lường. |
| Query facet chậm | Nhiều facet/cardinality/bucket hoặc nested aggregation lớn | Giảm chiều, size, filter tập dữ liệu và đo từng nhánh. |
| Tenant khác xuất hiện trong count | Thiếu mandatory tenant filter ở query scope | Lấy tenant từ security context và áp dụng top-level filter cho mọi aggregation. |
| UI hiển thị total chính xác dù backend chỉ có lower bound | Bỏ qua `hits.total.relation` | Hiển thị trạng thái ước lượng hoặc bật track_total_hits phù hợp. |

## 19. Checklist trước khi phát hành faceted search

**Semantics**

- Cùng facet chọn nhiều giá trị là OR hay AND?
- Các facet khác nhau kết hợp AND hay có ngoại lệ?
- Facet counts là self-excluding hay luôn theo query scope?
- Count đại diện cho document, SKU, order hay nested variant?

**Query và aggregation**

- Mandatory filters có nằm trong top-level query?
- Selected facets có áp dụng lên hits?
- Mỗi facet có bỏ qua chính selected dimension của nó?
- Range boundaries và timezone có nhất quán?
- Nested filters có giữ quan hệ trên cùng object?
- Selected values có được giữ lại khi không nằm trong top terms?

**Độ chính xác**

- Terms ordering và `shard_size` có phù hợp?
- Có đọc error bound khi cần?
- `hits.total.relation` có được xử lý?
- Cardinality có được ghi rõ là ước lượng?

**Hiệu năng**

- Số facet và bucket có giới hạn?
- Có tránh high-cardinality terms không cần thiết?
- Có dùng Composite khi cần duyệt toàn bộ bucket?
- Đã đo latency, heap và response size trên dữ liệu gần production?

**Bảo mật và UX**

- Tenant/authorization filters do server áp dụng?
- Client chỉ truyền giá trị facet đã whitelist?
- URL có thể tái tạo trạng thái filter?
- Có xử lý request race và reset pagination?
- API response có DTO ổn định, label và selected state rõ ràng?

## 20. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Facet category và brand

Trong `catalog-facets-lab`:

1. Tạo text query `wireless`.
2. Chọn category keyboard và brand Logitech.
3. Đặt selected filters trong `post_filter`.
4. Tạo self-excluding aggregations cho category và brand.
5. Giải thích vì sao category facet bỏ qua category selection nhưng vẫn chịu ảnh hưởng của brand.

### Bài tập 2 — OR và AND

Tạo request chọn keyboard hoặc mouse, Logitech hoặc Keychron, và region south. Sau đó đổi semantics tags từ OR sang AND. So sánh tập hits.

### Bài tập 3 — Price facet

Tạo các range dưới 1 triệu, 1–3 triệu, 3–8 triệu và trên 8 triệu. Chọn một range và kiểm tra price facet có tiếp tục hiển thị các khoảng còn lại theo điều kiện category/brand hay không.

### Bài tập 4 — Nested variant facets

Tạo sản phẩm có nhiều variant màu và size. Viết một nested query yêu cầu cùng variant vừa màu black vừa size M. Dùng nested aggregation và reverse_nested để thống kê variant và parent product.

### Bài tập 5 — Selected values và top terms

Tạo nhiều brand với cardinality lớn. Đặt Terms `size` nhỏ để selected brand không lọt top. Thiết kế cách merge selected values với top buckets mà không làm mất lựa chọn đang bật.

### Bài tập 6 — Đánh giá hiệu năng

Thêm nhiều chiều facet và tăng số bucket. Đo latency/response size, sau đó giảm số chiều và size. Ghi lại giới hạn phù hợp cho endpoint.

### Câu hỏi

1. Faceted search khác một Search request chỉ có hits như thế nào?
2. `query.bool.filter` khác `post_filter` ở phạm vi aggregation ra sao?
3. Vì sao self-excluding facet cần một filter aggregation cho từng dimension?
4. `terms` query biểu diễn OR như thế nào?
5. Làm thế nào biểu diễn AND giữa nhiều tag trong cùng field?
6. Khi nào dùng `filters` aggregation thay vì `terms`?
7. Vì sao selected values có thể biến mất khỏi Terms top N?
8. Nested `doc_count` khác parent product count như thế nào?
9. Khi nào nhiều điều kiện phải nằm trong cùng một nested query?
10. Vì sao tenant filter không được chỉ đặt trong `post_filter`?
11. Khi nào dùng Composite aggregation thay cho Terms?
12. UI nên xử lý `hits.total.relation = gte` ra sao?

## 21. Tài liệu tham khảo chính thức

- [Filter search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/filter-search-results): query filter và post-filter.
- [Post filter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/filter-search-results#post-filter): lọc hits sau khi aggregation được tính.
- [Filter aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-filter-aggregation): giới hạn một nhánh aggregation.
- [Filters aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-filters-aggregation): nhiều bucket theo điều kiện.
- [Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation): top terms, size, shard_size và sai số count.
- [Range aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-range-aggregation): facet theo khoảng số.
- [Date histogram aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-datehistogram-aggregation): bucket thời gian và timezone.
- [Nested query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-nested-query): truy vấn nested documents.
- [Nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-nested-aggregation): aggregation trong nested scope.
- [Reverse nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-reverse-nested-aggregation): quay về parent scope.
- [Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation): phân trang qua bucket.
- [Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java): tích hợp Elasticsearch từ Java.

**Ghi nhớ:** Faceted search cần tách rõ query scope, mandatory filters, selected filters và facet aggregations. `post_filter` áp dụng lựa chọn lên hits nhưng không lọc aggregation. Để mỗi facet hiển thị count theo các chiều còn lại, hãy tạo filter aggregation riêng và bỏ qua selected filter của chính facet đó. Dùng `terms` cho nhóm giá trị, `range` cho giá, `date_histogram` cho thời gian, `filters` cho nhóm điều kiện cố định và nested/reverse_nested khi dữ liệu có object array. Xác định OR/AND rõ ràng, giữ selected values, kiểm soát bucket và luôn áp dụng tenant authorization ở top-level query.

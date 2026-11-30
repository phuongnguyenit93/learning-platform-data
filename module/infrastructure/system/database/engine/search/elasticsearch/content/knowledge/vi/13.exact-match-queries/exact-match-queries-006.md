# IDs query và tra cứu tập document đã biết

## 1. Khi ứng dụng đã biết ID của document

Một dịch vụ thương mại điện tử nhận danh sách sản phẩm từ giỏ hàng: `p-1001`, `p-1008` và `p-1020`. Ứng dụng đã biết các ID này từ cơ sở dữ liệu nghiệp vụ hoặc từ một bước xử lý trước đó. Bây giờ nó cần tìm các document tương ứng trong Elasticsearch để hiển thị tên, giá và trạng thái tồn kho.

Đây là một bài toán khác với full-text search. Người dùng không yêu cầu tìm sản phẩm có tên gần với một cụm từ; hệ thống đã có **một tập định danh cụ thể** và muốn tra cứu đúng các document mang ID đó.

Elasticsearch có nhiều API và cách truy vấn cho tình huống này:

- **GET Document API:** lấy một document theo cặp index và `_id`.
- **Multi Get (`_mget`):** lấy nhiều document theo ID trong một request; có thể chỉ định index và routing cho từng document.
- **IDs query (`ids`):** tìm kiếm các document có `_id` thuộc danh sách đã biết, đồng thời kết hợp được với Query DSL.
- **Term/Terms query trên business key:** tra cứu theo một field nghiệp vụ như `product_id` hoặc `order_number`; đây không nhất thiết là `_id`.

Chọn đúng cơ chế giúp ứng dụng giảm overhead, xử lý document không tồn tại rõ ràng, giữ đúng phạm vi tenant và tránh nhầm lẫn giữa ID nội bộ của Elasticsearch với khóa nghiệp vụ.

Bài thuộc chương **Truy vấn chính xác** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Kiến thức hỗ trợ thao tác document, mapping, Query DSL, tích hợp Java/Spring Data Elasticsearch và xây các luồng tìm kiếm kết hợp dữ liệu từ nhiều nguồn.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Hiểu `_id` là metadata định danh document và khác với field `id`/`product_id` trong `_source`.
2. Dùng `ids` query để tìm một tập document đã biết ID.
3. Phân biệt `ids` query với GET, `_mget` và `term`/`terms` query.
4. Kết hợp ID list với tenant filter, trạng thái, điều kiện và source filtering.
5. Hiểu thứ tự kết quả, near-real-time, routing và giới hạn của `_id`.
6. Thực hành REST API và gọi truy vấn bằng Java API Client hoặc Spring Data Elasticsearch.

## 2. Hiểu đúng `_id` và business ID

Mỗi document trong một index Elasticsearch có metadata `_id`. Giá trị này có thể do ứng dụng chỉ định lúc index hoặc do Elasticsearch tự sinh. `_id` dùng để xác định document trong **một index cụ thể**.

Ví dụ:

```http
PUT /products/_doc/p-1001
{
  "product_id": "p-1001",
  "name": "Bàn phím cơ không dây",
  "price_vnd": 1290000
}
```

Trong document trên:

- `_id` là `p-1001`, được truyền trong URL.
- `product_id` là field nghiệp vụ nằm trong `_source`.
- Hai giá trị hiện giống nhau theo thiết kế, nhưng Elasticsearch không tự đồng bộ chúng. Nếu ứng dụng gửi `_id=p-1001` và `product_id=p-9999`, cả hai vẫn là hai giá trị độc lập.

### 2.1. ID chỉ duy nhất trong phạm vi index

Hai index khác nhau có thể cùng chứa `_id=p-1001`:

```text
products-v1:
  _id = p-1001  -> Bàn phím cơ

products-archive:
  _id = p-1001  -> Bàn phím cũ đã lưu trữ
```

Nếu tìm trên một index cụ thể, `_id` xác định document trong index ấy. Nếu search trên nhiều index hoặc alias nhiều đích, cùng một ID có thể xuất hiện trong nhiều hit, mỗi hit có `_index` riêng. Vì vậy, khi làm việc với nhiều index, định danh thực tế nên được xem là cặp **`(_index, _id)`**, không chỉ một chuỗi ID.

### 2.2. Không cần khai báo `_id` trong mapping

`_id` là metadata field do Elasticsearch quản lý, không khai báo trong `mappings.properties` như `product_id` hay `name`. Query DSL có thể truy vấn metadata này bằng `ids` query; tài liệu cũng cho phép dùng các truy vấn như `term` hoặc `terms` trên `_id`.

Tuy nhiên, `_id` có những giới hạn quan trọng:

- Không dùng `_id` trực tiếp cho aggregation.
- Không dùng `_id` trực tiếp làm trường sort.
- Không dùng `_id` trong script như một field thông thường.
- Giá trị `_id` bị giới hạn tối đa 512 byte; giá trị dài hơn bị từ chối.

Nếu cần sort hoặc aggregation theo ID, hãy sao chép giá trị vào một field nghiệp vụ có kiểu `keyword` và doc values, ví dụ `product_id` hoặc `document_key`. Không nên thiết kế báo cáo dựa vào việc sort/aggregate trực tiếp metadata `_id`.

## 3. IDs query là gì?

**IDs query** là một term-level query trả về document có `_id` nằm trong danh sách `values`. Nó không phân tích văn bản như `match` và không tìm theo một field bất kỳ trong `_source`.

Cấu trúc:

```http
GET /products/_search
{
  "query": {
    "ids": {
      "values": ["p-1001", "p-1008", "p-1020"]
    }
  }
}
```

Trong đó:

- Endpoint `_search` thực hiện một search request.
- `ids` chỉ rõ loại truy vấn dựa trên document ID.
- `values` là mảng chuỗi ID cần tìm.
- Index đích nằm trong URL; query chỉ tìm document thuộc index, alias hoặc tập index mà request nhắm tới.

IDs query thích hợp khi đã có một danh sách ID và vẫn cần các khả năng của Search API như kết hợp filter, sort theo field nghiệp vụ, pagination, source filtering, aggregation hoặc thêm điều kiện khác.

### 3.1. Ví dụ dùng bool filter

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "ids": {
            "values": ["p-1001", "p-1008", "p-1020"]
          }
        },
        {
          "term": {
            "active": true
          }
        }
      ]
    }
  }
}
```

Query trên chỉ trả những document vừa có ID thuộc danh sách, vừa có `active=true`. Vì các điều kiện nằm trong `filter`, chúng không được dùng để tính relevance score như một truy vấn full-text thông thường.

### 3.2. IDs query không giữ thứ tự danh sách đầu vào

Nếu request gửi:

```json
{
  "values": ["p-1020", "p-1001", "p-1008"]
}
```

không có nghĩa Search API phải trả hit theo thứ tự `p-1020`, `p-1001`, `p-1008`. Kết quả search tuân theo quy tắc sắp xếp của Search API; thứ tự danh sách `values` không phải một chỉ thị sort.

Nếu yêu cầu là **lấy từng document theo đúng thứ tự ID đầu vào**, `_mget` thường phù hợp hơn. Nếu muốn sort theo một thuộc tính, dùng `sort` trên field có doc values phù hợp, chẳng hạn `product_id` hoặc `created_at`.

## 4. Phân biệt GET, Multi Get và IDs query

Ba cách đều dựa trên ID, nhưng mục tiêu và phản hồi khác nhau.

| Cơ chế | Dùng khi | Đặc điểm |
|---|---|---|
| `GET /index/_doc/id` | Lấy một document đã biết index và ID | Tra cứu trực tiếp; realtime mặc định; có thể source filtering. |
| `POST /index/_mget` | Lấy nhiều document đã biết ID | Một request cho nhiều ID; phản hồi theo thứ tự yêu cầu; từng phần tử có trạng thái found/missing hoặc lỗi. |
| `ids` query trong `_search` | Tìm tập ID và cần kết hợp Query DSL | Trả search hits; kết hợp filter, sort, aggregation, pagination; near-real-time. |

### 4.1. GET: lấy một document trực tiếp

```http
GET /products/_doc/p-1001
```

GET API mặc định là **real-time**, không phụ thuộc thời điểm refresh làm document xuất hiện trong search. Vì vậy, sau khi ghi một document thành công nhưng chưa refresh, GET theo ID vẫn có thể đọc được phiên bản mới trong khi `_search` chưa tìm thấy nó.

GET cũng hỗ trợ source filtering:

```http
GET /products/_doc/p-1001?_source_includes=product_id,name,price_vnd
```

Dùng `HEAD /products/_doc/p-1001` khi chỉ cần kiểm tra document có tồn tại hay không và không cần đọc source. GET/HEAD cần biết index đích và ID cụ thể.

### 4.2. Multi Get: lấy nhiều document theo ID

Nếu biết index chung cho danh sách ID:

```http
POST /products/_mget
{
  "ids": ["p-1001", "p-1008", "p-1020"]
}
```

Hoặc chỉ định source filter theo từng document:

```http
POST /products/_mget
{
  "docs": [
    {
      "_id": "p-1001",
      "_source": ["product_id", "name", "price_vnd"]
    },
    {
      "_id": "p-1008",
      "_source": ["product_id", "name", "price_vnd"]
    },
    {
      "_id": "p-1020",
      "_source": ["product_id", "name", "price_vnd"]
    }
  ]
}
```

Response của `_mget` chứa mảng `docs` theo **đúng thứ tự yêu cầu**. Document không tồn tại có thể xuất hiện với `found: false`; lỗi khi lấy một document được biểu diễn tại phần tử tương ứng. API có thể trả kết quả một phần nếu một hoặc nhiều shard gặp sự cố, vì vậy ứng dụng vẫn cần kiểm tra từng phần tử và trạng thái lỗi.

### 4.3. Multi Get trên nhiều index

Khi mỗi ID thuộc một index khác nhau, dùng `_mget` ở cấp cluster và chỉ định index trên từng document:

```http
POST /_mget
{
  "docs": [
    {
      "_index": "products-v1",
      "_id": "p-1001"
    },
    {
      "_index": "products-archive",
      "_id": "p-1001"
    }
  ]
}
```

Hai phần tử có cùng `_id` nhưng là hai document khác nhau do `_index` khác nhau. Đây là cách trực tiếp để lấy nhiều cặp index/ID đã biết mà không cần chạy một search trên toàn bộ các index.

### 4.4. Khi nào chọn IDs query thay cho _mget?

Chọn `_mget` khi:

- Chỉ cần lấy document theo ID.
- Muốn giữ thứ tự danh sách đầu vào.
- Mỗi phần tử có thể chỉ định index, routing và source filter riêng.
- Không cần điều kiện Query DSL trên field khác.

Chọn `ids` query khi:

- Cần kết hợp ID list với tenant, trạng thái, quyền hiển thị hoặc điều kiện nghiệp vụ.
- Cần sort, aggregation, pagination hoặc các thành phần khác của Search API.
- Cần tìm trong alias/index pattern và xử lý kết quả như một tập search hits.
- Muốn lấy các hit thỏa điều kiện bổ sung, không chỉ xác nhận document tồn tại.

## 5. IDs query khác gì terms query trên business field?

Một hệ thống có thể lưu:

```json
{
  "product_id": "p-1001",
  "external_sku": "KB-001",
  "name": "Bàn phím cơ"
}
```

và đồng thời dùng `_id=p-1001`. Dù hiện tại `product_id` trùng `_id`, hai cách truy vấn không có cùng ý nghĩa.

### 5.1. Tra cứu theo document ID

```http
GET /products/_search
{
  "query": {
    "ids": {
      "values": ["p-1001", "p-1008"]
    }
  }
}
```

Truy vấn dựa vào metadata `_id` của document.

### 5.2. Tra cứu theo khóa nghiệp vụ

```http
GET /products/_search
{
  "query": {
    "terms": {
      "external_sku": ["KB-001", "MS-008"]
    }
  }
}
```

Truy vấn dựa vào field `external_sku`. Field này cần mapping phù hợp, thường là `keyword`, nếu muốn exact match.

### 5.3. Bảng so sánh

| Câu hỏi | IDs query | Terms query |
|---|---|---|
| Giá trị được so khớp ở đâu? | Metadata `_id` | Field được khai báo, ví dụ `product_id` |
| Có cần khai báo mapping cho ID? | Không, `_id` là metadata | Có mapping cho field nghiệp vụ |
| Có dùng analyzer không? | Không; ID được so khớp chính xác | Phụ thuộc kiểu field; `keyword` không phân tích câu như `text` |
| Có thể aggregate/sort theo giá trị đó không? | Không trực tiếp trên `_id` | Có thể nếu field có kiểu và doc values phù hợp |
| Dùng khi nào? | Biết chính xác ID nội bộ của Elasticsearch | Biết mã nghiệp vụ hoặc external key |

Tài liệu Elasticsearch cũng cho phép truy vấn `_id` bằng `term`/`terms`, nhưng `ids` query thể hiện ý định “tìm theo document IDs” rõ ràng hơn. Không nên nhầm `terms` trên `product_id` với `ids` query chỉ vì các chuỗi giá trị hiện giống nhau.

## 6. Thực hành REST: tra cứu tập sản phẩm đã biết

Các lệnh sau chạy trong Kibana Dev Tools hoặc REST client trên cluster học tập. Index `products-id-lab` được tạo riêng để tránh ảnh hưởng dữ liệu khác. Cấu hình 1 primary và 0 replica chỉ dành cho lab một node; production cần thiết kế shard/replica theo dung lượng và yêu cầu sẵn sàng.

### Bước 1 — Tạo index và mapping

```http
PUT /products-id-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "tenant_id": {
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
      "category": {
        "type": "keyword"
      },
      "price_vnd": {
        "type": "long"
      },
      "active": {
        "type": "boolean"
      }
    }
  }
}
```

`product_id` là business key dạng keyword để có thể filter, sort hoặc aggregation. `tenant_id` phục vụ phân vùng dữ liệu theo khách hàng. `name` là text cho full-text; `name.raw` là keyword cho exact match và sort.

### Bước 2 — Index dữ liệu mẫu với ID đã biết

```http
POST /products-id-lab/_bulk?refresh=wait_for
{"index":{"_id":"p-1001"}}
{"product_id":"p-1001","tenant_id":"tenant-a","name":"Bàn phím cơ không dây","category":"keyboard","price_vnd":1290000,"active":true}
{"index":{"_id":"p-1008"}}
{"product_id":"p-1008","tenant_id":"tenant-a","name":"Chuột không dây","category":"mouse","price_vnd":490000,"active":true}
{"index":{"_id":"p-1020"}}
{"product_id":"p-1020","tenant_id":"tenant-a","name":"Màn hình 27 inch","category":"monitor","price_vnd":3690000,"active":false}
{"index":{"_id":"p-2001"}}
{"product_id":"p-2001","tenant_id":"tenant-b","name":"Tai nghe Bluetooth","category":"headphone","price_vnd":1290000,"active":true}
```

Bulk API nhận **NDJSON**: mỗi dòng action và mỗi dòng document là một JSON object độc lập, không bọc trong JSON array. Request thực tế cần newline cuối body. Kiểm tra `errors` và từng `items`; một item lỗi không làm các item khác rollback. `refresh=wait_for` giúp lab search thấy các document sau khi thao tác hoàn tất.

### Bước 3 — Lấy một document bằng GET

```http
GET /products-id-lab/_doc/p-1001
```

Phản hồi có `_index`, `_id`, `found` và `_source`. Đây là lựa chọn phù hợp nếu ứng dụng chỉ cần đọc một sản phẩm đã biết ID.

### Bước 4 — Lấy nhiều document bằng _mget

```http
POST /products-id-lab/_mget
{
  "ids": ["p-1001", "p-1008", "p-1020", "p-9999"]
}
```

Quan sát `docs`:

- Ba ID có document sẽ có `found: true` và source nếu được lưu/trả về.
- `p-9999` không tồn tại sẽ có `found: false`.
- Thứ tự phần tử phản hồi tương ứng thứ tự ID đầu vào.

Để giảm payload, yêu cầu chỉ các field cần thiết:

```http
POST /products-id-lab/_mget
{
  "docs": [
    {
      "_id": "p-1001",
      "_source": ["product_id", "name", "price_vnd"]
    },
    {
      "_id": "p-1008",
      "_source": ["product_id", "name", "price_vnd"]
    }
  ]
}
```

### Bước 5 — Tra cứu tập ID bằng IDs query

```http
GET /products-id-lab/_search
{
  "size": 10,
  "_source": [
    "product_id",
    "tenant_id",
    "name",
    "price_vnd",
    "active"
  ],
  "query": {
    "ids": {
      "values": ["p-1001", "p-1008", "p-1020", "p-9999"]
    }
  }
}
```

Search chỉ trả các document tìm thấy. ID không tồn tại như `p-9999` không tạo ra một hit có `found:false`; nó đơn giản không xuất hiện trong `hits.hits`. Nếu ứng dụng cần phân biệt rõ từng ID được tìm thấy hay không theo đúng thứ tự input, dùng `_mget` hoặc đối chiếu tập kết quả ở tầng ứng dụng.

### Bước 6 — Kết hợp ID list với điều kiện nghiệp vụ

Ví dụ chỉ hiển thị sản phẩm thuộc tenant A và đang hoạt động:

```http
GET /products-id-lab/_search
{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        {
          "ids": {
            "values": ["p-1001", "p-1008", "p-1020", "p-2001"]
          }
        },
        {
          "term": {
            "tenant_id": "tenant-a"
          }
        },
        {
          "term": {
            "active": true
          }
        }
      ]
    }
  }
}
```

Kết quả chỉ gồm các document thỏa cả ba điều kiện. `p-1020` bị loại vì `active=false`; `p-2001` bị loại vì thuộc tenant B.

Trong hệ thống thật, tenant ID phải được lấy từ identity đã xác thực ở server. Không cho client tùy ý gửi `tenant_id` để quyết định phạm vi dữ liệu. IDs query kết hợp filter là một công cụ truy vấn, **không phải cơ chế phân quyền**.

### Bước 7 — Sort theo field nghiệp vụ

Nếu muốn sắp xếp theo mã sản phẩm:

```http
GET /products-id-lab/_search
{
  "size": 10,
  "query": {
    "ids": {
      "values": ["p-1001", "p-1008", "p-1020"]
    }
  },
  "sort": [
    { "product_id": "asc" }
  ]
}
```

Sort sử dụng `product_id` là field keyword có doc values, không phải metadata `_id`. Nếu nhiều document có cùng giá trị sort, thêm một khóa tie-breaker duy nhất và ổn định khi cần phân trang nhiều trang.

### Bước 8 — Đếm số ID tồn tại thỏa điều kiện

```http
GET /products-id-lab/_count
{
  "query": {
    "bool": {
      "filter": [
        {
          "ids": {
            "values": ["p-1001", "p-1008", "p-1020", "p-9999"]
          }
        },
        {
          "term": {
            "tenant_id": "tenant-a"
          }
        }
      ]
    }
  }
}
```

`_count` cho số document khớp query trong phạm vi target. Nó không trả nội dung document và cũng không cho biết trực tiếp ID nào bị thiếu; dùng `_mget` nếu cần kết quả theo từng ID.

## 7. IDs query trên nhiều index và alias

### 7.1. Tìm trên nhiều index

Có thể chạy search trên danh sách index:

```http
GET /products-v1,products-archive/_search
{
  "query": {
    "ids": {
      "values": ["p-1001", "p-1008"]
    }
  }
}
```

Nếu cả `products-v1` và `products-archive` cùng có `_id=p-1001`, response có thể có hai hit với `_id` giống nhau nhưng `_index` khác nhau. Nếu nghiệp vụ chỉ cần dữ liệu từ index hiện hành, hãy giới hạn target hoặc thêm điều kiện phù hợp; đừng tự loại trùng chỉ theo `_id` mà bỏ qua `_index`.

### 7.2. Search qua alias

Nếu alias `products-read` trỏ đến một hoặc nhiều index, IDs query có thể dùng alias:

```http
GET /products-read/_search
{
  "query": {
    "ids": {
      "values": ["p-1001", "p-1008"]
    }
  }
}
```

Hãy kiểm tra alias trước khi dùng:

```http
GET /_alias/products-read
```

Alias có thể trỏ nhiều index hoặc có filter/routing. Query kết quả phụ thuộc các đích thực tế và cấu hình alias. Nếu ứng dụng cần đọc đúng một phiên bản schema, alias logic nên được quản lý rõ ràng.

## 8. Routing khi tra cứu theo ID

Nếu document được index bằng custom routing, GET và Multi Get cần dùng đúng routing đã dùng lúc ghi.

Ví dụ document được ghi:

```http
PUT /tenant-products/_doc/tenant-a--p-1001?routing=tenant-a
{
  "tenant_id": "tenant-a",
  "product_id": "p-1001",
  "name": "Bàn phím cơ"
}
```

GET đúng:

```http
GET /tenant-products/_doc/tenant-a--p-1001?routing=tenant-a
```

Nếu bỏ routing hoặc truyền giá trị khác, Elasticsearch có thể truy vấn shard khác và không tìm thấy document. Điều này không có nghĩa document không tồn tại; cần xác minh routing.

### 8.1. Routing với _mget

Nếu tất cả document dùng chung một routing:

```http
POST /tenant-products/_mget?routing=tenant-a
{
  "ids": ["tenant-a--p-1001", "tenant-a--p-1002"]
}
```

Nếu mỗi document có routing khác nhau, dùng `docs` và khai báo routing cho từng phần tử:

```http
POST /tenant-products/_mget
{
  "docs": [
    {
      "_id": "tenant-a--p-1001",
      "routing": "tenant-a"
    },
    {
      "_id": "tenant-b--p-2001",
      "routing": "tenant-b"
    }
  ]
}
```

### 8.2. Routing với IDs query

Search API cũng có tham số routing:

```http
GET /tenant-products/_search?routing=tenant-a
{
  "query": {
    "ids": {
      "values": ["tenant-a--p-1001", "tenant-a--p-1002"]
    }
  }
}
```

Routing có thể giảm số shard cần search nếu cách phân bổ dữ liệu được thiết kế tương ứng. Nhưng routing **không phải tenant security boundary**: vẫn cần tenant filter và authorization ở tầng ứng dụng hoặc DLS khi triển khai hỗ trợ. Không được dùng routing như bằng chứng người gọi có quyền đọc tenant đó.

## 9. Near-real-time và sự khác nhau giữa GET với Search

Một điểm dễ gây nhầm:

- `GET /index/_doc/id` mặc định **real-time**.
- `_mget` mặc định `realtime=true`.
- `ids` query chạy qua Search API và tuân theo **near-real-time** visibility của searcher.

Ví dụ, ứng dụng vừa ghi:

```http
PUT /products-id-lab/_doc/p-3000
{
  "product_id": "p-3000",
  "tenant_id": "tenant-a",
  "name": "Webcam HD",
  "category": "camera",
  "price_vnd": 890000,
  "active": true
}
```

Trước lần refresh tiếp theo:

- GET theo ID có thể đọc được document mới.
- `_mget` có thể trả document mới.
- IDs query có thể chưa thấy document trong `_search`.

Đây là hành vi NRT bình thường, không phải bằng chứng IDs query sai. Trong bài lab, có thể ghi với `?refresh=wait_for` để đợi document searchable trước khi chạy search. Trong production, không nên yêu cầu refresh ngay sau từng lần index nếu không cần thiết vì có thể làm giảm thông lượng ghi.

## 10. Thứ tự kết quả, phân trang và danh sách ID lớn

### 10.1. Khi cần giữ thứ tự danh sách đầu vào

`ids` query chỉ xác định tập document cần tìm; nó không biểu diễn thứ tự ưu tiên của danh sách. Nếu client gửi `["p-1008", "p-1001", "p-1020"]` mà UI cần đúng thứ tự này:

1. Dùng `_mget` để response theo thứ tự request; hoặc
2. Dùng IDs query rồi sắp xếp lại ở ứng dụng theo vị trí ID trong danh sách đầu vào.

Không dùng sort trên `_id` vì metadata này bị hạn chế sort. Nếu thứ tự nghiệp vụ có thể lưu thành field, tạo một field sort key có mapping phù hợp.

### 10.2. Khi cần sort theo thuộc tính

Dùng field nghiệp vụ có doc values, ví dụ:

```http
GET /products-id-lab/_search
{
  "query": {
    "ids": {
      "values": ["p-1001", "p-1008", "p-1020"]
    }
  },
  "sort": [
    { "price_vnd": "asc" },
    { "product_id": "asc" }
  ]
}
```

`price_vnd` sắp xếp theo giá; `product_id` làm tie-breaker ổn định trong tập dữ liệu lab. Trong index thực tế, khóa phụ phải duy nhất hoặc đủ ổn định cho nhu cầu phân trang.

### 10.3. ID list lớn

Nếu danh sách ID rất lớn:

- Không gửi một request khổng lồ mà không đo kích thước payload, latency và tài nguyên coordinator.
- Chia danh sách thành batch có kích thước phù hợp và giới hạn số request đồng thời.
- Nếu chỉ lấy document theo ID, ưu tiên Multi Get theo batch.
- Nếu cần filter/sort/aggregation, dùng IDs query theo batch và kiểm tra giới hạn kết quả của Search API.
- Khi cần duyệt nhiều trang, chọn sort ổn định và cân nhắc PIT + `search_after`.
- Theo dõi lỗi từng document, timeout, partial shard failure và giới hạn request ở gateway.

Không có một batch size tối ưu cho mọi cluster. Nó phụ thuộc kích thước `_source`, số shard, routing, network, concurrency và yêu cầu latency. Benchmark trên dữ liệu đại diện thay vì chọn một con số chỉ vì ví dụ tutorial.

## 11. Bảo mật và multi-tenancy khi dùng ID

Biết `_id` không có nghĩa người gọi được quyền đọc document. Nếu API nhận một danh sách ID từ client và gọi IDs query hoặc `_mget` trực tiếp trên index chung, người dùng có thể thử ID của tenant khác.

Các nguyên tắc cần tuân thủ:

1. **Xác thực và ủy quyền trước khi tra cứu:** xác định tenant từ identity/session đã xác thực.
2. **Filter tenant trong Search API:** kết hợp `ids` query với `term` filter trên `tenant_id`.
3. **Kiểm soát GET/MGET:** các API theo ID không tự áp dụng điều kiện tenant trong Query DSL; ứng dụng phải xác minh quyền trên từng ID hoặc dùng DLS/role phù hợp.
4. **Namespace ID khi dùng index chung:** tạo ID duy nhất theo tenant để giảm va chạm giữa các document cùng business ID.
5. **Routing nhất quán:** nếu ghi với custom routing, giữ lại routing tương ứng cho GET/MGET/update/delete.
6. **Không mở credential Elasticsearch cho trình duyệt/mobile:** backend nên là lớp kiểm soát quyền và giới hạn truy cập.

Ví dụ search an toàn hơn về mặt phạm vi query:

```http
GET /products-id-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "ids": {
            "values": ["p-1001", "p-1008", "p-2001"]
          }
        },
        {
          "term": {
            "tenant_id": "tenant-a"
          }
        }
      ]
    }
  }
}
```

Nhưng filter này vẫn phải được tạo ở server từ tenant context đã được xác thực. Nếu một người dùng có quyền gọi trực tiếp Elasticsearch với credential rộng, họ có thể bỏ filter; cần áp dụng quyền index/document phù hợp, chẳng hạn DLS khi tính năng và môi trường hỗ trợ.

## 12. Tích hợp Java API Client

### 12.1. IDs query với Java API Client

Ví dụ dùng Elasticsearch Java API Client:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;
import java.util.List;

public class KnownProductSearch {
    private final ElasticsearchClient client;

    public KnownProductSearch(ElasticsearchClient client) {
        this.client = client;
    }

    public List<Product> findByIds(List<String> ids)
            throws IOException {
        if (ids == null || ids.isEmpty()) {
            return List.of();
        }

        SearchResponse<Product> response = client.search(s -> s
                .index("products-id-lab")
                .size(ids.size())
                .query(q -> q.ids(i -> i.values(ids))),
            Product.class
        );

        return response.hits().hits().stream()
            .map(hit -> hit.source())
            .filter(product -> product != null)
            .toList();
    }
}
```

Đoạn code trả về các document tìm thấy, nên danh sách kết quả có thể ít phần tử hơn danh sách ID đầu vào nếu một số ID không tồn tại. Thứ tự hit không được bảo đảm trùng thứ tự input. Với Java dưới 16, thay `Stream.toList()` bằng collector tương ứng.

### 12.2. Multi Get với Java API Client

Khi chỉ cần lấy document theo ID và giữ cấu trúc response theo từng yêu cầu:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import java.io.IOException;
import java.util.List;

public class ProductMultiGet {
    private final ElasticsearchClient client;

    public ProductMultiGet(ElasticsearchClient client) {
        this.client = client;
    }

    public void printKnownProducts() throws IOException {
        var response = client.mget(m -> m
                .index("products-id-lab")
                .ids(List.of("p-1001", "p-1008", "p-9999")),
            Product.class
        );

        response.docs().forEach(item -> {
            if (item.isResult()) {
                var result = item.result();
                if (result.found()) {
                    System.out.println(result.id() + " -> " + result.source());
                } else {
                    System.out.println(result.id() + " -> not found");
                }
            } else {
                System.out.println("MGET item failed: " + item.failure());
            }
        });
    }
}
```

Đây là ví dụ typed cho Java API Client hiện đại; tên class và builder có thể thay đổi theo phiên bản dependency. Phần quan trọng là kiểm tra từng response item, vì Multi Get có thể trả kết quả một phần khi một shard hoặc một document gặp lỗi.

### 12.3. Spring Data Elasticsearch

Nếu ứng dụng đang dùng Spring Data Elasticsearch repository, phương thức `findAllById(ids)` biểu đạt nhu cầu tìm nhiều entity theo ID:

```java
import org.springframework.data.repository.CrudRepository;
import java.util.List;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}

// Trong service:
Iterable<Product> products =
    productRepository.findAllById(List.of("p-1001", "p-1008"));
```

Repository phù hợp cho thao tác lấy entity theo ID. Nếu cần query DSL kết hợp `ids` query với tenant filter, sort hoặc aggregation, sử dụng `ElasticsearchOperations`/NativeQuery hoặc Java API Client tùy phiên bản Spring Data. Đừng giả định mọi phiên bản repository đều tạo cùng một loại request nội bộ; kiểm tra API và hành vi của dependency thực tế.

Trong ứng dụng multi-tenant, service phải kiểm tra tenant/authorization trước khi gọi repository. `findAllById` không tự thêm điều kiện tenant nghiệp vụ nếu mapping/repository không được thiết kế để làm điều đó.

## 13. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| IDs query không trả document vừa index | Search chưa refresh | Chờ refresh hoặc dùng `refresh=wait_for` trong luồng cần đọc ngay; thử GET để phân biệt. |
| `ids` query không tìm thấy mã nghiệp vụ | Giá trị nằm trong `product_id` chứ không phải `_id` | Dùng `terms` trên field nghiệp vụ. |
| _mget trả `found:false` | ID không tồn tại trong index đã chọn, sai index hoặc sai routing | Kiểm tra `_index`, `_id` và routing khi index dùng custom routing. |
| GET hoạt động nhưng IDs query chưa thấy | GET realtime, search near-real-time | Kiểm tra trạng thái refresh. |
| Cùng ID có nhiều hit | Search trên nhiều index có cùng `_id` | Kiểm tra `_index`; giới hạn target hoặc filter index phù hợp. |
| Không sort/aggregate được `_id` | Metadata `_id` bị hạn chế sort/aggregation/script | Sao chép ID sang field keyword có doc values. |
| _mget trả lỗi cho một số item | Shard failure, routing sai hoặc document-level error | Kiểm tra từng phần tử response, không chỉ top-level HTTP status. |
| MGET thiếu document đã ghi với routing | Không truyền đúng routing | Dùng routing giống lúc index; với nhiều routing, khai báo từng phần tử trong `docs`. |
| IDs query trả ít kết quả hơn danh sách | Có ID không tồn tại hoặc bị filter loại | Đối chiếu bằng _mget nếu cần trạng thái từng ID; kiểm tra filter. |
| Kết quả không theo thứ tự input | Search sort không phụ thuộc thứ tự `values` | Dùng _mget hoặc sắp xếp lại ở ứng dụng. |
| Query chậm với danh sách ID khổng lồ | Payload lớn, nhiều shard, quá nhiều hit hoặc batch đồng thời | Chia batch, source filtering, giới hạn concurrency và benchmark. |
| Truy vấn ID đọc chéo tenant | Thiếu authorization/filter hoặc dùng credential quá rộng | Xác thực tenant, áp dụng filter/DLS và kiểm thử negative cases. |

## 14. Checklist thiết kế luồng tra cứu theo ID

Trước khi triển khai, hãy trả lời:

- **ID nào?** Document ID Elasticsearch hay business key trong source?
- **Index nào?** Một index, alias hay nhiều index? Có trùng `_id` giữa các index không?
- **Cần response kiểu nào?** Một document, nhiều document theo thứ tự input hay search hits đã lọc?
- **Có custom routing không?** GET/MGET phải truyền routing đúng chưa?
- **Có điều kiện nghiệp vụ không?** Nếu có tenant/status/visibility filter, có nên dùng IDs query thay cho MGET?
- **Cần sort/aggregation không?** Đã có field keyword/numeric với doc values thay vì dựa vào `_id` chưa?
- **Dữ liệu mới vừa ghi?** Có hiểu khác biệt realtime GET/MGET và near-real-time search không?
- **ID list lớn đến đâu?** Có batch, timeout và giới hạn concurrency không?
- **Có ID bị thiếu hoặc lỗi shard?** Ứng dụng xử lý từng kết quả và log đối soát thế nào?
- **Có kiểm soát quyền không?** Caller có thể đoán ID tenant khác hoặc chọn index tùy ý không?

## 15. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — GET, MGET hay IDs query?

Với danh sách `p-1001`, `p-1008`, `p-1020`:

1. Viết GET để lấy riêng `p-1001`.
2. Viết MGET để lấy cả ba và thêm một ID không tồn tại.
3. Viết IDs query để lấy các hit trong danh sách.
4. So sánh response của ba cách về thứ tự, trạng thái missing và khả năng kết hợp filter.

### Bài tập 2 — Business key khác document ID

Tạo một document với `_id=es-1001` và `product_id=SKU-1001`. Viết:

1. IDs query tìm `es-1001`.
2. Terms query tìm `SKU-1001` trên field `product_id`.
3. Giải thích vì sao truy vấn IDs với `SKU-1001` không tìm thấy document nếu `_id` là `es-1001`.

### Bài tập 3 — Tra cứu tenant

Trong index chung có document của tenant A và B. Dùng IDs query với danh sách chứa ID cả hai tenant, sau đó thêm tenant filter do server xây dựng. Xác minh document tenant B không xuất hiện trong response của tenant A.

### Bài tập 4 — Multi-index và routing

Tạo hai index có cùng `_id`, tìm qua cả hai index bằng IDs query và Multi Get. Sau đó thử custom routing, bỏ routing trong GET/MGET và giải thích kết quả.

### Câu hỏi

1. `_id` khác `product_id` trong `_source` như thế nào?
2. Vì sao IDs query không bảo đảm trả hit theo thứ tự `values`?
3. Khi nào `_mget` tốt hơn IDs query?
4. Vì sao GET có thể thấy document mới trong khi Search chưa thấy?
5. `_id` có dùng được cho sort, aggregation và script không?
6. Nếu cùng `_id` tồn tại ở hai index, kết quả search trên cả hai index có thể ra sao?
7. Vì sao MGET cần routing khi document được index với custom routing?
8. Khi nào nên dùng `terms` trên business key thay cho `ids` query?
9. Làm thế nào để không làm lộ document tenant khác khi client gửi một ID bất kỳ?
10. Với hàng chục nghìn ID, vì sao nên cân nhắc batch và giới hạn concurrency?

## 16. Tài liệu tham khảo chính thức

- [IDs query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-ids-query): tìm document theo danh sách `_id`.
- [_id field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-id-field): đặc điểm metadata ID, giới hạn sort/aggregation/script và độ dài.
- [Get document API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-get): lấy một document, realtime behavior, routing và source filtering.
- [Multi Get API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-mget): lấy nhiều document, thứ tự response, per-document index/routing và partial results.
- [Document metadata fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/document-metadata-fields): metadata `_index`, `_id`, `_source` và `_routing`.

**Ghi nhớ:** Khi đã biết ID, hãy chọn API theo kết quả mong muốn. **GET** lấy một document; **_mget** lấy nhiều document trực tiếp và giữ thứ tự yêu cầu; **IDs query** tìm một tập document trong Search API và có thể kết hợp filter, sort, aggregation hoặc pagination. Phân biệt `_id` với business key, kiểm tra index và routing, hiểu khác biệt realtime/NRT, và luôn áp dụng authorization/tenant scope ở phía server. Đây là nền tảng để tra cứu tập document đã biết một cách chính xác, hiệu quả và an toàn.

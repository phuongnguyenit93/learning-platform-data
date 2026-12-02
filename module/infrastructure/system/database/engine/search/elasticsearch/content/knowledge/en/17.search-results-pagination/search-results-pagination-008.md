# Field collapsing và gom các kết quả cùng nhóm

## 1. Vì sao cần gom kết quả theo nhóm?

Trong chương **Kết quả và phân trang** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, chúng ta đã tìm hiểu cách truy vấn, sắp xếp và phân trang document. Một trang kết quả thực tế đôi khi có nhiều document đại diện cho cùng một đối tượng nghiệp vụ.

Ví dụ, một cửa hàng bán cùng một mẫu tai nghe với nhiều biến thể:

- Màu đen, màu trắng và màu xanh.
- Kích thước hoặc phiên bản khác nhau.
- Nhiều nhà cung cấp cùng chào bán một sản phẩm.
- Một sản phẩm có nhiều bản ghi tồn kho theo kho hàng.

Nếu mỗi biến thể là một document riêng, truy vấn tìm kiếm có thể trả về 10 biến thể của cùng một sản phẩm trong top 20 kết quả. Người dùng sẽ thấy danh sách lặp lại và khó khám phá các sản phẩm khác.

Tương tự, một hệ thống tin tức có thể lưu nhiều phiên bản bài viết, nhiều bản dịch hoặc nhiều bản sao được thu thập từ các nguồn khác nhau. Giao diện có thể chỉ muốn hiển thị một kết quả đại diện cho mỗi bài viết gốc.

Elasticsearch cung cấp **field collapsing** để gom các hit có cùng giá trị của một field. Với mỗi giá trị nhóm, Elasticsearch chọn một document đại diện theo thứ tự sort và trả về một hit cho nhóm đó.

Ta có thể dùng thêm `inner_hits` để lấy các document khác trong cùng nhóm, ví dụ hiển thị các màu sắc hoặc phiên bản còn lại khi người dùng mở một sản phẩm.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích field collapsing và cách chọn document đại diện cho mỗi nhóm.
2. Phân biệt collapse với terms aggregation, composite aggregation và top_hits.
3. Thiết kế field nhóm có kiểu keyword hoặc numeric và bật doc values.
4. Dùng `collapse` trong Search API để gom các biến thể sản phẩm.
5. Chọn sort phù hợp để xác định document đại diện.
6. Dùng `inner_hits` để mở rộng các document trong một nhóm.
7. Hiểu ảnh hưởng của collapse đến total hits, aggregations và pagination.
8. Nhận biết giới hạn khi dùng `search_after` với collapse.
9. Kiểm soát chi phí khi có nhiều nhóm và inner hits.
10. Tích hợp field collapsing trong Java hoặc Spring Data Elasticsearch.

## 2. Field collapsing hoạt động như thế nào?

Field collapsing là cơ chế gom các search hit theo giá trị của một field. Trong mỗi nhóm, Elasticsearch chỉ trả về document đứng đầu theo thứ tự sort của request.

Giả sử index có các document:

| Document | product_id | variant_id | color | price |
| --- | --- | --- | --- | ---: |
| p-101-black | P-101 | V-101-B | black | 1.490.000 |
| p-101-white | P-101 | V-101-W | white | 1.590.000 |
| p-102-black | P-102 | V-102-B | black | 1.290.000 |
| p-102-blue | P-102 | V-102-U | blue | 1.250.000 |
| p-103-white | P-103 | V-103-W | white | 1.890.000 |

Nếu collapse theo `product_id`, các document được chia thành ba nhóm:

- Nhóm P-101: hai biến thể black và white.
- Nhóm P-102: hai biến thể black và blue.
- Nhóm P-103: một biến thể white.

Kết quả Search API chỉ có tối đa ba hit đại diện, mỗi nhóm một hit. Document nào được chọn phụ thuộc vào sort.

```mermaid
flowchart TD
    Q["Search query"] --> D["Các document phù hợp"]
    D --> G["Gom theo product_id"]
    G --> A["Nhóm P-101"]
    G --> B["Nhóm P-102"]
    G --> C["Nhóm P-103"]
    A --> A1["Chọn hit đại diện theo sort"]
    B --> B1["Chọn hit đại diện theo sort"]
    C --> C1["Chọn hit đại diện theo sort"]
    A1 --> R["Danh sách hit đã collapse"]
    B1 --> R
    C1 --> R
```

### 2.1. Collapse không gộp dữ liệu thành một document mới

Field collapsing không tạo document tổng hợp và không hợp nhất các field của nhiều document. Nó chọn một hit đại diện từ mỗi nhóm.

Nếu document đại diện có `color = black`, response không tự thêm màu white từ document còn lại. Muốn lấy các biến thể khác, hãy dùng `inner_hits`.

### 2.2. Giá trị nhóm phải được xác định rõ

Field dùng để collapse nên là khóa đại diện cho thực thể nghiệp vụ:

- `product_id` để gom các biến thể của một sản phẩm.
- `article_id` để gom các phiên bản của một bài viết.
- `canonical_url` để gom các bản sao nội dung.
- `customer_id` để gom các đơn hàng theo khách hàng.
- `manufacturer_id` để gom sản phẩm theo nhà sản xuất.

Không chọn field chỉ vì nó có nhiều giá trị trùng nhau. Hãy xác định rõ giao diện muốn hiển thị một kết quả cho thực thể nào.

### 2.3. Mỗi document chỉ thuộc một giá trị collapse

Collapse được thiết kế quanh một field đơn trị. Nếu document có nhiều giá trị trong field nhóm, không thể dùng collapse như một cơ chế phân bổ document vào nhiều nhóm độc lập. Hãy chuẩn hóa mô hình dữ liệu hoặc tạo field nhóm phù hợp trước khi index.

## 3. Điều kiện mapping của field dùng để collapse

Field collapsing yêu cầu field có kiểu **keyword hoặc numeric** và có **doc values**. Field phải là single-valued.

Mapping phù hợp:

```http
PUT /products-collapse-lab
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "variant_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "color": {
        "type": "keyword"
      },
      "price": {
        "type": "long"
      },
      "updated_at": {
        "type": "date"
      },
      "available": {
        "type": "boolean"
      }
    }
  }
}
```

`product_id` là keyword và mặc định có doc values. Đây là field phù hợp để gom biến thể theo sản phẩm.

### 3.1. Không collapse trực tiếp trên text field

Field `name` ở trên có kiểu `text`, được phân tích thành token và không có doc values theo mặc định. Vì vậy, không dùng trực tiếp `name` làm collapse field.

Nếu nghiệp vụ thực sự muốn gom theo một chuỗi nguyên vẹn, khai báo một subfield keyword:

```json
{
  "name": {
    "type": "text",
    "fields": {
      "keyword": {
        "type": "keyword"
      }
    }
  }
}
```

Khi đó có thể collapse theo `name.keyword` nếu giá trị này đơn trị và mapping phù hợp. Tuy nhiên, với thực thể nghiệp vụ, một ID ổn định như `product_id` thường rõ nghĩa hơn tên hiển thị.

### 3.2. Doc values có vai trò gì?

Doc values là cấu trúc dữ liệu theo document được Elasticsearch/Lucene dùng cho các thao tác như sort, aggregation và một số truy vấn dựa trên giá trị field. Collapse sử dụng giá trị field đã được lập chỉ mục qua doc values để xác định nhóm.

Không tắt doc values trên field dự định dùng cho collapse. Với keyword và numeric, doc values thường được bật mặc định; hãy kiểm tra mapping nếu field được tùy chỉnh.

### 3.3. Field nhóm phải đơn trị

Ví dụ không phù hợp:

```json
{
  "product_ids": ["P-101", "P-102"]
}
```

Một document có nhiều product ID không có semantics một nhóm duy nhất. Nếu cần một document xuất hiện trong nhiều nhóm, hãy thiết kế lại dữ liệu hoặc tạo document liên kết riêng cho từng quan hệ.

### 3.4. Giá trị chuẩn hóa và phân biệt hoa thường

Với keyword có normalizer, giá trị dùng để collapse là giá trị được index theo cấu hình chuẩn hóa. Ví dụ `Acme` và `ACME` có thể cùng nhóm nếu normalizer chuyển về lowercase.

Với ID nghiệp vụ, nên dùng một quy tắc canonical nhất quán lúc ghi. Không để cùng một thực thể có nhiều biến thể chữ hoa/thường hoặc khoảng trắng nếu chúng phải thuộc một nhóm.

## 4. Chuẩn bị dữ liệu lab: sản phẩm và biến thể

Ta tạo index `products-collapse-lab` ở mục trước. Nạp dữ liệu đại diện cho sản phẩm có nhiều màu và mức giá khác nhau.

```http
PUT /products-collapse-lab/_doc/p-101-black?refresh=wait_for
{
  "product_id": "P-101",
  "variant_id": "V-101-B",
  "name": "Tai nghe Bluetooth chống ồn",
  "color": "black",
  "price": 1490000,
  "updated_at": "2026-11-10T08:00:00Z",
  "available": true
}

PUT /products-collapse-lab/_doc/p-101-white?refresh=wait_for
{
  "product_id": "P-101",
  "variant_id": "V-101-W",
  "name": "Tai nghe Bluetooth chống ồn",
  "color": "white",
  "price": 1590000,
  "updated_at": "2026-11-12T08:00:00Z",
  "available": true
}

PUT /products-collapse-lab/_doc/p-102-black?refresh=wait_for
{
  "product_id": "P-102",
  "variant_id": "V-102-B",
  "name": "Tai nghe Bluetooth thể thao",
  "color": "black",
  "price": 1290000,
  "updated_at": "2026-11-11T08:00:00Z",
  "available": true
}

PUT /products-collapse-lab/_doc/p-102-blue?refresh=wait_for
{
  "product_id": "P-102",
  "variant_id": "V-102-U",
  "name": "Tai nghe Bluetooth thể thao",
  "color": "blue",
  "price": 1250000,
  "updated_at": "2026-11-13T08:00:00Z",
  "available": false
}

PUT /products-collapse-lab/_doc/p-103-white?refresh=wait_for
{
  "product_id": "P-103",
  "variant_id": "V-103-W",
  "name": "Tai nghe chụp tai cao cấp",
  "color": "white",
  "price": 1890000,
  "updated_at": "2026-11-14T08:00:00Z",
  "available": true
}

PUT /products-collapse-lab/_doc/p-104-black?refresh=wait_for
{
  "product_id": "P-104",
  "variant_id": "V-104-B",
  "name": "Bàn phím cơ không dây",
  "color": "black",
  "price": 890000,
  "updated_at": "2026-11-15T08:00:00Z",
  "available": true
}
```

Xác minh dữ liệu:

```http
GET /products-collapse-lab/_count
GET /products-collapse-lab/_mapping
```

Nếu index chỉ có sáu document mẫu và mọi thao tác ghi thành công, count dự kiến là 6.

Dữ liệu có một trường hợp đáng chú ý: biến thể blue của P-102 mới hơn và rẻ hơn nhưng đang không có hàng. Ta sẽ dùng filter để quyết định liệu biến thể này có được tham gia kết quả hay không.

## 5. Collapse cơ bản theo product_id

Truy vấn tìm sản phẩm tai nghe và chỉ trả một biến thể cho mỗi sản phẩm:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "size": 10
}
```

Trong tập dữ liệu lab:

- P-101 có hai biến thể nhưng chỉ một hit đại diện.
- P-102 có hai biến thể nhưng chỉ một hit đại diện.
- P-103 có một biến thể và xuất hiện một lần.
- P-104 không khớp query tai nghe nên không xuất hiện.

Kết quả có tối đa ba hit, tương ứng ba product ID. Document đại diện mặc định được chọn theo thứ tự sort của search request; nếu không khai báo sort, relevance score là tiêu chí xếp hạng chính.

### 5.1. Collapse không thay đổi query

`collapse` được áp dụng sau khi xác định tập document phù hợp với query. Nó không thay `match`, `filter` hoặc analyzer.

Nếu query không match biến thể nào của P-102, cả nhóm P-102 không xuất hiện. Nếu một biến thể match, nhóm có thể xuất hiện với document đại diện được chọn trong số các document phù hợp của nhóm.

### 5.2. Một nhóm có thể có nhiều document khớp

Collapse không có nghĩa chỉ index một document cho mỗi sản phẩm. Tất cả biến thể vẫn là document riêng, có thể được tìm kiếm và lọc độc lập. Collapse chỉ điều chỉnh cách Search API trình bày hits.

## 6. Chọn document đại diện bằng sort

Sort quyết định document nào được chọn làm đại diện trong mỗi nhóm và thứ tự giữa các nhóm.

Ví dụ, ưu tiên biến thể được cập nhật gần đây nhất:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "sort": [
    {
      "updated_at": {
        "order": "desc"
      }
    },
    {
      "variant_id": {
        "order": "asc"
      }
    }
  ],
  "size": 10
}
```

Với P-101, biến thể white có ngày cập nhật mới hơn nên được chọn. Với P-102, biến thể blue mới hơn nhưng đang không có hàng; vì query chưa filter availability, nó vẫn có thể được chọn làm đại diện.

### 6.1. Sort theo relevance

Nếu mục tiêu là chọn biến thể khớp truy vấn tốt nhất, có thể sort theo `_score`:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth chống ồn"
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "sort": [
    {
      "_score": "desc"
    },
    {
      "updated_at": "desc"
    },
    {
      "variant_id": "asc"
    }
  ]
}
```

Score là tiêu chí chính; ngày cập nhật và variant ID phân định các trường hợp điểm bằng nhau.

### 6.2. Sort theo giá thấp nhất

Nếu muốn mỗi nhóm đại diện bằng biến thể rẻ nhất:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "sort": [
    {
      "price": {
        "order": "asc"
      }
    },
    {
      "variant_id": {
        "order": "asc"
      }
    }
  ]
}
```

Đây là lựa chọn theo mục tiêu hiển thị giá thấp nhất. Nó có thể chọn biến thể hết hàng nếu không có filter availability.

### 6.3. Tie-breaker sort giúp thứ tự ổn định hơn

Nếu nhiều document trong một nhóm có cùng score, giá hoặc timestamp, thêm field phụ có thứ tự xác định như `variant_id`. Field phụ nên có giá trị ổn định và mapping phù hợp với sort.

Tie-breaker trong sort giúp chọn đại diện có tính xác định hơn. Nó không thay thế field collapse; nó chỉ phân định thứ tự giữa các document có giá trị sort trước đó bằng nhau.

## 7. Kết hợp collapse với filter nghiệp vụ

Nếu chỉ muốn hiển thị biến thể còn hàng, đặt availability trong filter:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "available": true
          }
        }
      ]
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "sort": [
    {
      "price": {
        "order": "asc"
      }
    }
  ]
}
```

Với P-102, biến thể blue không còn tham gia tập document vì `available=false`. Biến thể black là đại diện duy nhất còn lại.

### 7.1. Filter trước khi collapse có ý nghĩa gì?

Collapse chọn đại diện trong các document **đã match query và filter**. Vì vậy, filter ảnh hưởng trực tiếp đến những biến thể có thể đại diện cho nhóm.

Ví dụ:

- Không filter: P-102 có thể được đại diện bởi biến thể blue.
- Filter `available=true`: blue bị loại, black trở thành đại diện.
- Filter theo màu black: chỉ biến thể black được xét.
- Filter theo mức giá: chỉ các biến thể nằm trong khoảng mới tham gia nhóm.

### 7.2. Không dùng collapse để loại document không hợp lệ

Collapse không phải một cơ chế eligibility. Nếu một nhóm có cả biến thể hợp lệ và không hợp lệ, sort có thể chọn nhầm biến thể không hợp lệ nếu query không filter đúng.

Hãy đưa điều kiện bắt buộc như trạng thái bán, tenant, quyền truy cập và khoảng giá vào query/filter trước khi collapse.

## 8. Đọc response và hiểu total hits

Một response rút gọn có thể như sau:

```json
{
  "took": 5,
  "timed_out": false,
  "hits": {
    "total": {
      "value": 5,
      "relation": "eq"
    },
    "hits": [
      {
        "_id": "p-101-black",
        "_score": 1.8,
        "_source": {
          "product_id": "P-101",
          "variant_id": "V-101-B",
          "color": "black"
        },
        "sort": [1.8, "V-101-B"]
      },
      {
        "_id": "p-102-black",
        "_score": 1.5,
        "_source": {
          "product_id": "P-102",
          "variant_id": "V-102-B",
          "color": "black"
        },
        "sort": [1.5, "V-102-B"]
      }
    ]
  }
}
```

Đây là response minh họa, không phải score cố định của lab.

Điểm cần chú ý: `hits.total.value` là số document match query trước khi collapse, không phải số nhóm duy nhất. `hits.hits` mới là danh sách đã collapse.

Ví dụ năm document match nhưng chỉ có ba product ID khác nhau:

- `hits.total.value` có thể là 5.
- `hits.hits` có thể chỉ chứa 3 hit đại diện nếu `size` đủ lớn.

### 8.1. Không suy ra tổng số nhóm từ total hits

Collapse không trả về tổng số group duy nhất. Nếu giao diện cần hiển thị “có 120 sản phẩm”, không thể lấy `hits.total.value` làm số đó khi mỗi sản phẩm có nhiều biến thể.

Có thể dùng aggregation phù hợp để đếm nhóm, nhưng phải hiểu chi phí và độ chính xác của aggregation đó.

### 8.2. track_total_hits vẫn đếm document

`track_total_hits` kiểm soát việc đếm số document match. Nó không biến total hits thành số group sau collapse.

Nếu giao diện chỉ cần nút “Xem thêm”, có thể cân nhắc `track_total_hits: false` để giảm chi phí đếm chính xác. Nếu cần số document match, bật tracking phù hợp; nếu cần số nhóm, dùng aggregation riêng.

## 9. Dùng inner_hits để lấy các document trong nhóm

Collapse chỉ trả document đại diện. Nếu giao diện cần hiển thị các biến thể còn lại, khai báo `inner_hits`:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id",
    "inner_hits": {
      "name": "variants",
      "size": 5,
      "sort": [
        {
          "price": {
            "order": "asc"
          }
        }
      ]
    }
  },
  "size": 10
}
```

Trong mỗi hit đại diện, response có thêm phần `inner_hits.variants` chứa các document khác thuộc cùng product ID và thỏa query.

### 9.1. Hình dạng response

Một hit có thể có cấu trúc rút gọn:

```json
{
  "_id": "p-101-black",
  "_source": {
    "product_id": "P-101",
    "variant_id": "V-101-B",
    "color": "black"
  },
  "inner_hits": {
    "variants": {
      "hits": {
        "total": {
          "value": 2,
          "relation": "eq"
        },
        "hits": [
          {
            "_id": "p-101-black",
            "_source": {
              "variant_id": "V-101-B",
              "color": "black",
              "price": 1490000
            }
          },
          {
            "_id": "p-101-white",
            "_source": {
              "variant_id": "V-101-W",
              "color": "white",
              "price": 1590000
            }
          }
        ]
      }
    }
  }
}
```

Cấu trúc response thực tế còn có metadata như `_index`, `_score` và sort values tùy request. Mảng inner hits được giới hạn bởi `size` trong cấu hình.

### 9.2. Inner hits không phải toàn bộ document trong index

Inner hits trả các document trong nhóm thỏa phạm vi query của search request. Nếu một biến thể bị loại bởi query hoặc filter, nó không xuất hiện trong inner hits.

Nếu giao diện cần hiển thị mọi biến thể kể cả biến thể không match câu tìm kiếm, hãy cân nhắc truy vấn riêng theo product ID hoặc thiết kế query/filter phù hợp. Không giả định inner hits tự bỏ qua điều kiện query cha.

### 9.3. Đặt tên inner_hits

Tên `variants` giúp client phân biệt các tập inner hits nếu response có nhiều loại mở rộng. Đặt tên có ý nghĩa nghiệp vụ như `offers`, `versions` hoặc `variants` thay vì phụ thuộc tên mặc định.

## 10. Kiểm soát chi phí inner_hits

`inner_hits` có thể tạo thêm công việc tìm kiếm cho từng nhóm được trả về. Nếu một trang có 50 nhóm và mỗi nhóm cần mở rộng nhiều biến thể, số truy vấn phụ có thể đáng kể.

Ví dụ:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id",
    "inner_hits": {
      "name": "top_variants",
      "size": 3,
      "sort": [
        {
          "price": {
            "order": "asc"
          }
        }
      ]
    },
    "max_concurrent_group_searches": 4
  },
  "size": 20
}
```

`max_concurrent_group_searches` giới hạn số truy vấn inner-hit theo nhóm được chạy đồng thời. Điều chỉnh giá trị này để cân bằng throughput, latency và tải cluster.

### 10.1. Giới hạn size của inner hits

Không đặt `size` inner hits quá lớn nếu UI chỉ hiển thị vài biến thể. Nếu mỗi nhóm có hàng trăm document, tải toàn bộ sẽ làm response lớn và tăng công việc fetch.

Một mẫu hợp lý:

- Trang kết quả: một đại diện cho mỗi nhóm.
- Thẻ sản phẩm: tối đa 2-3 biến thể nổi bật.
- Trang chi tiết sản phẩm: truy vấn riêng toàn bộ biến thể nếu cần.

### 10.2. Nhiều nhóm nhân với nhiều inner hits

Chi phí tăng theo số nhóm được trả và số inner hits cần mở rộng. Ví dụ 30 nhóm × 10 biến thể có thể tạo ra nhiều dữ liệu và công việc hơn rất nhiều so với 10 nhóm × 2 biến thể.

Đo latency khi thay đổi `size` ngoài và `size` inner_hits. Theo dõi CPU, search thread pool, response bytes và thời gian fetch.

### 10.3. Inner hits không phải cách thay thế mọi truy vấn chi tiết

Nếu người dùng bấm vào một sản phẩm để xem tất cả biến thể, một endpoint riêng theo `product_id` thường dễ kiểm soát cache, quyền truy cập và phân trang hơn. Dùng inner hits cho phần mở rộng nhỏ ngay trên trang tìm kiếm.

## 11. Collapse kết hợp aggregation

Collapse chỉ thay đổi danh sách hits; aggregation trong cùng Search API vẫn được tính trên tập document match theo query, trước khi kết quả hits được collapse.

Ví dụ:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "aggs": {
    "by_color": {
      "terms": {
        "field": "color",
        "size": 10
      }
    },
    "average_price": {
      "avg": {
        "field": "price"
      }
    }
  },
  "size": 10
}
```

`hits.hits` chỉ có một đại diện cho mỗi product ID, nhưng `aggregations.by_color` và `average_price` vẫn tính trên toàn bộ document phù hợp với query.

Điều này rất quan trọng: nếu một sản phẩm có ba biến thể màu sắc, aggregation có thể đếm cả ba document dù hits chỉ hiển thị một sản phẩm.

### 11.1. Khi nào aggregation cần tính trên nhóm?

Nếu nghiệp vụ cần thống kê theo sản phẩm thay vì theo biến thể, collapse không tự chuyển aggregation sang group-level. Hãy dùng aggregation theo field nhóm, có thể kết hợp metric hoặc `top_hits` để lấy đại diện trong từng bucket.

Ví dụ:

```http
POST /products-collapse-lab/_search
{
  "size": 0,
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "aggs": {
    "products": {
      "terms": {
        "field": "product_id",
        "size": 100
      },
      "aggs": {
        "cheapest_variant": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "price": {
                  "order": "asc"
                }
              }
            ]
          }
        },
        "lowest_price": {
          "min": {
            "field": "price"
          }
        }
      }
    }
  }
}
```

Ở đây mỗi bucket đại diện cho một product ID. Sub-aggregation `top_hits` lấy biến thể rẻ nhất và `min` tính giá thấp nhất.

### 11.2. Collapse hay terms + top_hits?

| Nhu cầu | Lựa chọn |
| --- | --- |
| Trang search cần một hit đại diện cho mỗi nhóm | Collapse |
| Cần bucket metrics theo từng nhóm | Terms aggregation |
| Cần document đại diện và metrics trong từng nhóm | Terms + top_hits |
| Cần duyệt tất cả nhóm với phân trang bucket | Composite aggregation |
| Cần đếm số nhóm gần đúng trên tập lớn | Cardinality aggregation |
| Cần danh sách nhóm xếp theo relevance của document đại diện | Collapse thường phù hợp hơn |

Collapse là tính năng hướng tới hits. Aggregation là công cụ phân tích/bucket. Chọn theo dạng response mà ứng dụng cần.

## 12. Đếm số nhóm duy nhất

Collapse không trả tổng số nhóm. Nếu giao diện cần số nhóm duy nhất, có một số lựa chọn.

### 12.1. Cardinality aggregation

`cardinality` ước lượng số giá trị khác nhau:

```http
POST /products-collapse-lab/_search
{
  "size": 0,
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "aggs": {
    "unique_products": {
      "cardinality": {
        "field": "product_id"
      }
    }
  }
}
```

Cardinality aggregation dùng thuật toán ước lượng và có thể có sai số. `precision_threshold` cho phép điều chỉnh trade-off giữa độ chính xác và bộ nhớ trong phạm vi hỗ trợ:

```json
{
  "cardinality": {
    "field": "product_id",
    "precision_threshold": 3000
  }
}
```

Không xem kết quả cardinality là count chính xác tuyệt đối nếu nghiệp vụ yêu cầu số lượng chính xác.

### 12.2. Terms aggregation

`terms` trả các bucket có giá trị phổ biến nhất, giới hạn bởi `size`. Với dữ liệu phân tán nhiều shard, số bucket và document count có thể chịu ảnh hưởng của shard candidate selection và các tham số như `shard_size`.

Terms phù hợp cho top categories/brands/products theo bucket, nhưng không phải cách phân trang toàn bộ bucket một cách tuần tự.

### 12.3. Composite aggregation

Nếu cần duyệt các nhóm duy nhất theo từng batch, composite aggregation hỗ trợ bucket pagination bằng `after_key`:

```http
POST /products-collapse-lab/_search
{
  "size": 0,
  "aggs": {
    "products": {
      "composite": {
        "size": 100,
        "sources": [
          {
            "product_id": {
              "terms": {
                "field": "product_id"
              }
            }
          }
        ]
      }
    }
  }
}
```

Lấy `after_key` trong response rồi gửi lại ở request tiếp theo. Composite aggregation phục vụ pagination bucket; nó khác `search_after` của hits và khác PIT + Search After.

## 13. Collapse với phân trang from/size

Có thể dùng `from` và `size` cùng collapse để phân trang nông:

```http
POST /products-collapse-lab/_search
{
  "from": 0,
  "size": 2,
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "sort": [
    {
      "_score": "desc"
    }
  ]
}
```

Trang tiếp theo có thể dùng `from: 2` và cùng query/sort. `from` và `size` áp dụng lên danh sách kết quả đã collapse.

### 13.1. Giới hạn phân trang sâu vẫn còn

Collapse không loại bỏ giới hạn result window. Phân trang sâu bằng from/size vẫn phải xử lý các kết quả trước vị trí cần lấy và có thể bị giới hạn bởi `index.max_result_window`.

Với danh sách rất lớn, cần xem xét các ràng buộc của `search_after` với collapse trước khi chọn cursor pagination.

### 13.2. Dữ liệu thay đổi giữa các trang

Nếu dùng from/size mà không có snapshot view, document được thêm hoặc cập nhật có thể làm thứ tự nhóm dịch chuyển giữa hai request. Người dùng có thể thấy trùng hoặc bỏ sót nhóm.

Nếu cần tính nhất quán, hãy thiết kế snapshot/pagination phù hợp và kiểm tra khả năng tương thích của collapse với search_after theo phiên bản. Không giả định collapse hỗ trợ mọi tổ hợp PIT, sort và cursor như search thông thường.

## 14. search_after với collapse có giới hạn quan trọng

Elasticsearch có ràng buộc cụ thể khi dùng collapse cùng `search_after`:

- Field collapse phải giống field sort.
- Field đó phải là sort field chính.
- Không được thêm secondary sort field.

Ví dụ cấu trúc được hỗ trợ:

```http
POST /products-collapse-lab/_search
{
  "size": 20,
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "sort": [
    {
      "product_id": "asc"
    }
  ],
  "search_after": [
    "P-120"
  ]
}
```

Request tiếp theo dùng giá trị product ID sort của hit cuối trang trước.

### 14.1. Hệ quả đối với relevance ranking

Nếu collapse theo `product_id` và sort cũng theo `product_id`, kết quả được phân trang theo product ID, không phải theo score relevance.

Điều này có thể không phù hợp với trang tìm kiếm cần nhóm được xếp hạng theo độ liên quan. Không thể tùy ý sort theo `_score` rồi thêm `product_id` làm tie-breaker trong cấu hình search_after + collapse này.

### 14.2. Chọn phương án nếu cần deep pagination theo relevance

Nếu yêu cầu vừa cần:

- Một hit đại diện cho mỗi product ID.
- Xếp hạng nhóm theo score hoặc ngày cập nhật.
- Cursor pagination sâu và nhất quán.

thì cần cân nhắc mô hình khác, chẳng hạn tạo index ở cấp sản phẩm với một document cho mỗi product ID, hoặc dùng aggregation/composite và chiến lược ranking phù hợp.

Một lựa chọn khác là phân trang nông bằng collapse nếu quy mô và result window cho phép. Hãy xác định trade-off trước khi thiết kế API.

## 15. Collapse với nhiều index và alias

Có thể tìm qua alias hoặc nhiều index và collapse theo một field:

```http
POST /products-read/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id"
  }
}
```

Khi alias trỏ đến nhiều index, field collapse cần có mapping tương thích trên tất cả index tham gia:

- Cùng kiểu keyword hoặc numeric.
- Có doc values.
- Cùng semantics về ID.
- Cùng quy tắc chuẩn hóa giá trị nếu có.

Nếu một index dùng `product_id` là keyword còn index khác dùng kiểu số hoặc text, request có thể lỗi hoặc tạo semantics không mong muốn.

### 15.1. ID phải duy nhất trong phạm vi nhóm cần gom

Nếu `product_id` chỉ duy nhất trong từng tenant, hai tenant có thể có cùng ID và bị collapse chung khi tìm toàn hệ thống.

Khi đó, tạo khóa nhóm tổng hợp như `tenant_product_key`, hoặc giới hạn query bằng tenant filter trước khi collapse. Không dựa vào giả định ID duy nhất nếu schema không bảo đảm điều đó.

### 15.2. Routing không thay thế group key

Routing xác định shard nhận document; collapse field xác định nhóm logic trong kết quả. Hai khái niệm khác nhau.

Nhiều document cùng product ID có thể được ghi bằng routing khác nhau nếu thiết kế cho phép, nhưng collapse vẫn gom theo giá trị field khi search qua phạm vi shard tương ứng. Để tránh fan-out hoặc dữ liệu lệch, cần thiết kế routing và group key nhất quán.

## 16. Field thiếu giá trị và dữ liệu không chuẩn

Một field nhóm cần có giá trị rõ ràng. Nếu document thiếu `product_id`, không nên để dữ liệu thiếu khóa nhóm lọt vào kết quả mà không có chính sách.

Có thể loại document thiếu group key:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe"
          }
        }
      ],
      "filter": [
        {
          "exists": {
            "field": "product_id"
          }
        }
      ]
    }
  },
  "collapse": {
    "field": "product_id"
  }
}
```

Nếu nghiệp vụ muốn giữ document chưa có ID, hãy chuẩn hóa chúng bằng một khóa riêng có semantics rõ ràng. Không gán một giá trị mặc định chung cho mọi document thiếu ID nếu điều đó khiến nhiều thực thể không liên quan bị gom thành một nhóm.

### 16.1. Kiểm tra chất lượng group key lúc ingest

Tại tầng ứng dụng hoặc ingest pipeline:

- Bảo đảm product ID không rỗng.
- Chuẩn hóa khoảng trắng và chữ hoa/thường theo quy ước.
- Bảo đảm tất cả biến thể cùng một sản phẩm có cùng ID.
- Không tái sử dụng ID cho sản phẩm khác.
- Giữ field đơn trị.
- Có kiểm thử dữ liệu trùng hoặc thiếu.

Collapse sẽ phản ánh dữ liệu đã index; nó không sửa khóa nhóm sai.

## 17. Những giới hạn và tương tác cần biết

Trước khi chọn collapse, hãy nhớ các điểm sau:

| Tính năng | Hành vi/lưu ý |
| --- | --- |
| Field type | Keyword hoặc numeric có doc values |
| Cardinality | Field nhóm nên là single-valued |
| Kết quả hits | Một document đại diện cho mỗi giá trị nhóm |
| Sort | Quyết định document đại diện và thứ tự nhóm |
| total hits | Đếm document match trước collapse, không phải số nhóm |
| Aggregations | Tính trên tập document match, không tự collapse |
| inner_hits | Mở rộng document trong nhóm, có thêm chi phí |
| from/size | Có thể dùng cho phân trang nông |
| search_after | Có ràng buộc collapse field phải là sort field duy nhất/chính |
| scroll | Không hỗ trợ kết hợp collapse |
| Nhiều index | Mapping collapse field phải tương thích |
| Missing key | Cần chính sách dữ liệu rõ ràng |

### 17.1. Collapse không phải group-by tổng quát

Nếu cần tính tổng doanh thu theo sản phẩm, đếm biến thể hoặc lấy giá thấp nhất, dùng aggregation. Collapse chỉ chọn hit đại diện cho mỗi nhóm.

### 17.2. Collapse không làm giảm số document được index

Tất cả biến thể vẫn được lưu trong index. Collapse không giảm dung lượng, không loại bản sao và không thay đổi dữ liệu.

### 17.3. Scroll không phù hợp với collapse

Nếu cần duyệt hàng triệu document theo batch, hãy chọn scroll hoặc PIT + search_after theo use case và giới hạn API. Collapse không được hỗ trợ cùng scroll. Nếu muốn xuất một dòng cho mỗi nhóm, có thể cân nhắc composite aggregation hoặc tạo index cấp thực thể.

## 18. Hiệu năng và cách thiết kế workload

Collapse thường phù hợp khi UI cần một hit đại diện cho mỗi group. Tuy nhiên, chi phí còn phụ thuộc cardinality, sort và inner hits.

### 18.1. Cardinality của field nhóm

Nếu một triệu document chỉ có 10.000 product ID, collapse gom nhiều document vào các nhóm tương đối lớn. Nếu gần như mỗi document có một ID riêng, số nhóm gần bằng số document và lợi ích giảm số hit có thể nhỏ.

### 18.2. Sort field và doc values

Sort trên field keyword, numeric hoặc date có doc values phù hợp thường là lựa chọn tốt. Tránh thiết kế sort cần fielddata trên text field hoặc phải script tính toán phức tạp cho mọi hit.

### 18.3. Giảm số document trước khi collapse

Filter theo category, tenant, availability hoặc khoảng giá để thu hẹp tập document đủ điều kiện trước khi collapse. Điều này vừa đúng nghiệp vụ vừa có thể giảm công việc.

Không bỏ filter bảo mật chỉ để tăng tốc. Authorization phải được thực hiện ở tầng server và Elasticsearch security.

### 18.4. Giữ inner_hits nhỏ

Chỉ mở rộng số lượng biến thể giao diện thực sự cần. Tách truy vấn chi tiết sản phẩm khỏi search endpoint nếu phải trả nhiều biến thể.

### 18.5. Đo với dữ liệu đại diện

Benchmark cần phản ánh:

- Tổng số document.
- Số giá trị nhóm duy nhất.
- Phân bố kích thước nhóm.
- Sort field và tần suất giá trị trùng.
- Số nhóm mỗi trang.
- Số inner hits mỗi nhóm.
- Số shard và tải đồng thời.
- Kích thước response.

Đo latency p50/p95/p99, CPU, heap, search thread pool và response bytes. Một index lab sáu document chỉ xác minh semantics, không đủ để kết luận hiệu năng production.

## 19. Tích hợp Java và Spring Data Elasticsearch

Trong Java, Search API có thể biểu diễn collapse bằng query builder hoặc native search request tùy phiên bản Elasticsearch Java API Client và Spring Data Elasticsearch.

Mã giả mô tả cấu trúc:

```java
// Pseudocode: tên builder/API phụ thuộc phiên bản thư viện.
SearchRequest request = SearchRequest.of(s -> s
    .index("products-collapse-lab")
    .query(q -> q
        .match(m -> m
            .field("name")
            .query("tai nghe bluetooth")
        )
    )
    .collapse(c -> c
        .field("product_id")
        .innerHits(i -> i
            .name("variants")
            .size(3)
        )
    )
    .size(20)
);

// Gửi request qua Elasticsearch Java API Client.
```

Đây là pseudocode, không bảo đảm biên dịch nguyên trạng ở mọi phiên bản. Một số phiên bản builder biểu diễn inner hits và sort với kiểu dữ liệu khác nhau.

### 19.1. Tầng service nên chịu trách nhiệm gì?

- Chọn field collapse từ cấu hình server-side.
- Xác minh query và filter theo tenant.
- Giữ sort nhất quán với semantics đại diện.
- Giới hạn size và inner_hits size.
- Kiểm tra mapping field có doc values.
- Đọc total hits như số document, không phải số nhóm.
- Xử lý response inner hits khi có.
- Không để frontend gửi tên field tùy ý để collapse.

### 19.2. Spring Data Elasticsearch

Spring Data Elasticsearch hỗ trợ xây Search Query qua các abstraction như NativeQuery/ElasticsearchOperations tùy phiên bản. Khả năng biểu diễn collapse và inner hits phụ thuộc phiên bản Spring Data và client nền.

Nếu abstraction hiện tại không cung cấp đầy đủ collapse options, dùng native request/builder tương ứng hoặc client API chuyên biệt. Hãy kiểm tra dependency thực tế và response mapping trước khi viết adapter.

Không nối JSON Query DSL từ input người dùng. Dùng builder hoặc serializer có kiểm soát.

## 20. Bài lab tổng hợp

Lab dùng index `products-collapse-lab` đã tạo ở mục 4.

### Bài A — Tìm một hit cho mỗi sản phẩm

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "size": 10
}
```

Ghi lại số hit sau collapse và số document trong `hits.total`. Giải thích vì sao hai số có thể khác nhau.

### Bài B — Thay đổi sort

Chạy ba lần:

1. Sort theo `_score desc`.
2. Sort theo `updated_at desc`.
3. Sort theo `price asc`.

Với từng product ID, ghi lại biến thể được chọn làm đại diện và giải thích theo sort.

### Bài C — Filter availability

Thêm `available=true` vào filter. Xác minh biến thể blue của P-102 không còn được chọn. So sánh đại diện P-102 trước và sau filter.

### Bài D — Mở rộng inner hits

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id",
    "inner_hits": {
      "name": "variants",
      "size": 3,
      "sort": [
        {
          "price": "asc"
        }
      ]
    },
    "max_concurrent_group_searches": 2
  }
}
```

Quan sát document đại diện và các biến thể trong `inner_hits.variants`. Thử giảm size xuống 1 và tăng lên 5.

### Bài E — So sánh với terms + top_hits

```http
POST /products-collapse-lab/_search
{
  "size": 0,
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "aggs": {
    "products": {
      "terms": {
        "field": "product_id",
        "size": 20
      },
      "aggs": {
        "representative": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "price": "asc"
              }
            ]
          }
        }
      }
    }
  }
}
```

So sánh dạng response và mục tiêu sử dụng với collapse. Giải thích vì sao aggregation thuận tiện hơn khi cần bucket metrics.

### Bài F — Đếm nhóm duy nhất

Chạy cardinality aggregation trên `product_id`. So sánh số ước lượng với số nhóm thực trong dataset lab. Ghi chú rằng cardinality có thể sai số trên dữ liệu lớn.

### Bài G — Kiểm tra phân trang

Thử `from/size` với collapse. Sau đó đọc điều kiện dùng `search_after`: collapse field phải trùng sort field và không có secondary sort. Giải thích vì sao ràng buộc này không phù hợp với mọi trang search xếp hạng theo relevance.

### Bài H — Ghi kết quả

| Query | Document total | Hit đại diện | Số nhóm quan sát | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| Collapse theo product_id | … | … | … | … |
| Collapse + availability | … | … | … | … |
| Collapse + inner_hits | … | … | … | … |
| Terms + top_hits | … | … | … | … |
| Cardinality | … | … | … | … |

Điền response thực tế từ cluster. Không dùng score hoặc số nhóm dự đoán.

## 21. Checklist trước khi đưa field collapsing vào production

- [ ] Xác định đúng thực thể cần gom.
- [ ] Chọn field keyword hoặc numeric có doc values.
- [ ] Bảo đảm field nhóm là single-valued.
- [ ] Chuẩn hóa group key khi ingest.
- [ ] Xử lý document thiếu group key.
- [ ] Đặt hard filters trước collapse.
- [ ] Chọn sort để xác định đại diện đúng nghiệp vụ.
- [ ] Thêm tie-breaker sort ổn định nếu cần.
- [ ] Hiểu hits.total là số document match.
- [ ] Dùng aggregation riêng nếu cần số nhóm hoặc metrics theo nhóm.
- [ ] Giới hạn inner_hits size và concurrent group searches.
- [ ] Kiểm tra mapping tương thích khi tìm qua alias/nhiều index.
- [ ] Xác minh ràng buộc search_after nếu cần phân trang sâu.
- [ ] Không kết hợp collapse với scroll.
- [ ] Benchmark trên phân bố group và tải thực tế.
- [ ] Giới hạn field/query options ở backend và áp dụng authorization.

## 22. Câu hỏi tự kiểm tra

1. Field collapsing giải quyết vấn đề nào trong trang kết quả?
2. Collapse chọn document đại diện trong mỗi nhóm theo yếu tố nào?
3. Vì sao field collapse cần là keyword hoặc numeric có doc values?
4. Có thể collapse trực tiếp trên text field không?
5. Vì sao group key nên là single-valued?
6. Collapse có tạo document mới chứa dữ liệu tổng hợp không?
7. Sort ảnh hưởng việc chọn đại diện thế nào?
8. Filter availability nên đặt ở đâu?
9. `inner_hits` dùng để làm gì?
10. Vì sao inner hits có thể làm query tốn kém?
11. `max_concurrent_group_searches` kiểm soát điều gì?
12. `hits.total.value` sau collapse đếm document hay group?
13. Aggregations có chạy trên hits đã collapse không?
14. Khi nào nên dùng terms + top_hits thay collapse?
15. Cardinality aggregation có trả số nhóm chính xác tuyệt đối không?
16. Composite aggregation dùng `after_key` để làm gì?
17. Ràng buộc search_after với collapse là gì?
18. Vì sao collapse không hỗ trợ scroll?
19. Điều gì xảy ra nếu product ID không duy nhất giữa tenant?
20. Cần kiểm tra những metric nào khi benchmark inner hits?

**Ghi nhớ:** Field collapsing gom các document match theo một field keyword hoặc numeric có doc values và trả một document đại diện cho mỗi nhóm theo sort. Dùng `inner_hits` khi cần mở rộng các biến thể; dùng aggregation khi cần bucket, metrics hoặc đếm nhóm. `hits.total` vẫn phản ánh số document match, không phải số nhóm. Hãy chuẩn hóa group key, filter điều kiện bắt buộc trước collapse, giới hạn inner hits và kiểm tra ràng buộc phân trang trước khi đưa vào production.

# _source filtering, fields, docvalue_fields và stored_fields trong Elasticsearch

Một API tìm kiếm sản phẩm có thể cần trả về tên, mã hàng và giá để hiển thị trong danh sách. Nó không cần gửi toàn bộ mô tả dài, ghi chú nội bộ, lịch sử đồng bộ hay payload gốc cho mỗi kết quả. Elasticsearch có nhiều cách lấy dữ liệu ở giai đoạn trả kết quả: lọc nội dung _source, dùng Fields API, đọc trực tiếp doc values hoặc yêu cầu các stored fields đã được cấu hình từ lúc lập chỉ mục.

Bốn cơ chế này có mục đích gần nhau nhưng không thay thế nhau:

- **_source filtering** chọn phần nào của JSON gốc được gửi về.
- **fields** trả giá trị theo mapping, ưu tiên cách biểu diễn phù hợp với kiểu field và có thể lấy từ doc values hoặc _source.
- **docvalue_fields** yêu cầu giá trị từ cấu trúc doc values của các field hỗ trợ.
- **stored_fields** đọc những field đã được đánh dấu store: true khi tạo mapping.

Bài học thuộc chương **Kết quả và phân trang** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Nội dung tập trung vào việc chọn đúng cơ chế lấy field, hiểu cấu trúc response và kiểm soát chi phí của fetch phase.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt phần dữ liệu gốc _source với các giá trị field được trả về trong fields.
2. Dùng _source includes/excludes để giảm payload của từng hit.
3. Giải thích Fields API đọc dữ liệu theo mapping và vì sao giá trị trả về thường là mảng.
4. Dùng docvalue_fields cho field có doc values, bao gồm định dạng ngày giờ.
5. Dùng stored_fields đúng với field đã khai báo store: true.
6. Hiểu vì sao stored_fields không tự động đọc được mọi field và không giống _source filtering.
7. Chọn cơ chế theo yêu cầu về dữ liệu gốc, kiểu dữ liệu, hiệu năng và dung lượng.
8. Nhận biết tác động của _source bị tắt, field nhiều giá trị, nested data và response filtering.
9. Kiểm tra kết quả bằng REST API, mapping, profile và benchmark trên dữ liệu đại diện.

## 2. Query phase và fetch phase

Một search request có thể được nhìn thành hai giai đoạn logic:

1. **Query phase:** Elasticsearch đánh giá query trên các shard, xác định document khớp và tính thứ hạng/score.
2. **Fetch phase:** Elasticsearch lấy dữ liệu cần trả cho các hit đã chọn, gồm _source và/hoặc các field được yêu cầu.

Các tùy chọn trong bài này chủ yếu thay đổi **dữ liệu trả về trong fetch phase**. Chúng không làm document khớp thêm, không đổi filter, không thay đổi _score và không thay thế Query DSL.

```mermaid
flowchart TD
    A["Search request"] --> B["Query phase"]
    B --> C["Shard tìm document khớp và tính score"]
    C --> D["Coordinator chọn hits cần trả"]
    D --> E["Fetch phase"]
    E --> F["_source filtering"]
    E --> G["fields / docvalue_fields"]
    E --> H["stored_fields"]
    F --> I["Search response"]
    G --> I
    H --> I
```

Ví dụ, nếu một query trả về 20 sản phẩm thì size: 20 quyết định số hit tối đa được lấy. _source, fields, docvalue_fields và stored_fields quyết định nội dung field nào được đính kèm trong từng hit đó.

## 3. So sánh bốn cơ chế

| Cơ chế | Nguồn dữ liệu | Cần cấu hình mapping đặc biệt? | Dùng khi |
|---|---|---|---|
| _source filtering | JSON gốc được lưu trong _source | Không, nếu _source được bật | Cần giữ cấu trúc và giá trị gốc nhưng chỉ gửi một phần |
| fields | Theo mapping; dùng doc values khi phù hợp, có thể đọc từ _source | Thường không; phụ thuộc field type và _source | Muốn lấy field theo kiểu dữ liệu/mapping nhất quán |
| docvalue_fields | Doc values của field | Field phải hỗ trợ và có doc values | Cần lấy giá trị dạng cột hiệu quả cho các field phù hợp |
| stored_fields | Lucene stored fields | Có, khai báo store: true trước khi index | Có nhu cầu cụ thể cần lưu field riêng để đọc lại |

### 3.1. Không có một lựa chọn tốt nhất cho mọi field

- Nếu cần JSON gốc, cấu trúc object và mảng theo _source, hãy dùng _source.
- Nếu cần giá trị field đã được Elasticsearch diễn giải theo mapping, hãy xem Fields API.
- Nếu cần lấy các giá trị scalar từ doc values, cân nhắc docvalue_fields.
- Nếu đã chủ động lưu một số field riêng bằng store: true, có thể đọc chúng qua stored_fields.

Có thể kết hợp nhiều cơ chế trong một request. Khi đó cần hiểu mỗi phần của response đến từ đâu để tránh nhầm giá trị gốc với giá trị đã chuẩn hóa hoặc định dạng.

## 4. Chuẩn bị index thực hành

Ta tạo index product_response_demo để minh họa bốn cách lấy dữ liệu. Các lệnh dùng Kibana Dev Tools hoặc Elasticsearch Console trên cluster dev/test.

### 4.1. Mapping

```http
PUT /product_response_demo
{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "description": {
        "type": "text"
      },
      "price_vnd": {
        "type": "long"
      },
      "status": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "legacy_code": {
        "type": "keyword",
        "store": true
      },
      "internal_notes": {
        "type": "text"
      },
      "attributes": {
        "properties": {
          "color": { "type": "keyword" },
          "weight_gram": { "type": "integer" }
        }
      },
      "tags": {
        "type": "keyword"
      }
    }
  }
}
```

Trong mapping:

- sku, status, legacy_code và tags là keyword fields.
- title, description và internal_notes là text fields.
- price_vnd, weight_gram là field số.
- created_at là date.
- legacy_code được khai báo store: true; các field khác dùng mặc định store: false.
- attributes là object thường, không phải nested.

Doc values được bật mặc định cho nhiều kiểu field như keyword, numeric và date. Text field thông thường không có doc values; không nên bật fielddata chỉ để dùng docvalue_fields cho text vì fielddata có thể tiêu thụ nhiều heap.

### 4.2. Index document mẫu

```http
PUT /product_response_demo/_doc/p-1001
{
  "sku": "HP-1001",
  "title": "Wireless Noise Cancelling Headphones",
  "description": "Over-ear headphones with long battery life and a comfortable fit.",
  "price_vnd": 2590000,
  "status": "active",
  "created_at": "2026-11-28T08:30:00Z",
  "legacy_code": "LEGACY-A1001",
  "internal_notes": "Supplier cost and internal sourcing details.",
  "attributes": {
    "color": "black",
    "weight_gram": 245
  },
  "tags": ["wireless", "bluetooth", "noise-cancelling"]
}

PUT /product_response_demo/_doc/p-1002
{
  "sku": "HP-1002",
  "title": "Wireless Earbuds",
  "description": "Compact earbuds with a charging case.",
  "price_vnd": 1290000,
  "status": "active",
  "created_at": "2026-11-29T10:15:00Z",
  "legacy_code": "LEGACY-A1002",
  "internal_notes": "Limited launch allocation.",
  "attributes": {
    "color": "white",
    "weight_gram": 52
  },
  "tags": ["wireless", "portable"]
}

POST /product_response_demo/_refresh
```

Trong các ví dụ, internal_notes là dữ liệu giả để minh họa việc không trả field nội bộ về client. Trong ứng dụng thật, không coi việc lọc _source ở request là cơ chế phân quyền; phần bảo mật sẽ được nhắc lại ở cuối bài.

## 5. _source filtering: chọn phần JSON gốc

Mỗi hit thường trả _source chứa document gốc đã được lưu khi index. Nếu không chỉ định gì, Elasticsearch thường trả toàn bộ _source của mỗi hit khi _source được bật ở index.

### 5.1. Chỉ lấy các field cần thiết

Ví dụ API danh sách chỉ cần mã hàng, tiêu đề và giá:

```http
GET /product_response_demo/_search
{
  "size": 10,
  "_source": [
    "sku",
    "title",
    "price_vnd"
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ]
    }
  }
}
```

Một hit có dạng:

```json
{
  "_index": "product_response_demo",
  "_id": "p-1001",
  "_score": 0.0,
  "_source": {
    "sku": "HP-1001",
    "title": "Wireless Noise Cancelling Headphones",
    "price_vnd": 2590000
  }
}
```

Các field khác vẫn được lưu trong index và _source; chúng chỉ không được đưa vào phần response của request này.

### 5.2. Dùng includes và excludes

Khi cần quy tắc rõ ràng hơn, dùng object:

```http
GET /product_response_demo/_search
{
  "_source": {
    "includes": [
      "sku",
      "title",
      "price_vnd",
      "attributes.*"
    ],
    "excludes": [
      "attributes.weight_gram"
    ]
  },
  "query": {
    "match": {
      "title": "wireless"
    }
  }
}
```

- includes chọn field hoặc path được phép xuất hiện trong phần _source trả về.
- excludes loại các path không muốn gửi.
- Có thể dùng wildcard path trong các pattern được hỗ trợ.
- Với object lồng nhau, dùng path dạng attributes.color.

Nếu một object được include theo tên cấp cha, toàn bộ phần object có thể được đưa về. Nếu chỉ cần một field con, nên chỉ định path cụ thể.

### 5.3. Chỉ loại trừ field khỏi payload

```http
GET /product_response_demo/_search
{
  "_source": {
    "excludes": [
      "internal_notes"
    ]
  },
  "query": {
    "match_all": {}
  }
}
```

Đây là cách giảm payload cho một request cụ thể. Nó **không xóa field khỏi index**, không thay đổi mapping, không làm dữ liệu biến mất khỏi _source lưu trên đĩa và không ngăn người có quyền khác truy vấn field đó.

### 5.4. Tắt trả _source trong response

```http
GET /product_response_demo/_search
{
  "_source": false,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ]
    }
  }
}
```

Với _source: false, hit không chứa phần _source. Query vẫn có thể trả _id, _index, _score và các field khác nếu request yêu cầu.

Lưu ý: _source: false ở search request chỉ tắt việc trả _source trong response. Nó không giống cấu hình mapping _source.enabled: false khi tạo index.

### 5.5. _source filtering không phải đọc riêng từng cột

_source thường được lưu như một cấu trúc JSON đã nén. Để lọc một vài path, Elasticsearch vẫn cần lấy và xử lý nội dung _source rồi mới tạo phần JSON con trả về. Vì vậy:

- Filtering giúp giảm kích thước response và lượng dữ liệu truyền qua mạng.
- Nó không nhất thiết giảm tương ứng lượng dữ liệu cần đọc/giải nén từ _source.
- Nếu chỉ cần vài giá trị scalar có doc values, docvalue_fields có thể phù hợp hơn.
- Nếu cần JSON gốc hoặc cấu trúc object/mảng, _source filtering vẫn là lựa chọn tự nhiên.

## 6. Fields API: lấy giá trị theo mapping

Tham số fields cho phép yêu cầu Elasticsearch trả giá trị của field theo mapping. Elasticsearch sử dụng cách truy xuất phù hợp với field; thường có thể dùng doc values khi khả dụng, hoặc lấy giá trị từ _source đối với field không có doc values.

### 6.1. Ví dụ lấy field

```http
GET /product_response_demo/_search
{
  "size": 10,
  "_source": false,
  "fields": [
    "sku",
    "price_vnd",
    "status",
    "attributes.color",
    {
      "field": "created_at",
      "format": "strict_date_time"
    }
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ]
    }
  }
}
```

Response hit có thể chứa:

```json
{
  "_index": "product_response_demo",
  "_id": "p-1001",
  "_score": 0.0,
  "fields": {
    "sku": ["HP-1001"],
    "price_vnd": [2590000],
    "status": ["active"],
    "attributes.color": ["black"],
    "created_at": ["2026-11-28T08:30:00.000Z"]
  }
}
```

### 6.2. Vì sao fields trả mảng?

Fields API biểu diễn giá trị dưới dạng mảng để xử lý nhất quán cả field đơn trị lẫn đa trị. Vì vậy, ngay cả khi sku chỉ có một giá trị, response vẫn có thể là:

```json
"fields": {
  "sku": ["HP-1001"]
}
```

Client nên xử lý trường hợp mảng rỗng, một phần tử hoặc nhiều phần tử. Không giả định mọi field đều có đúng một giá trị.

### 6.3. Fields API không đồng nghĩa _source filtering

Có một số khác biệt quan trọng:

- _source trả lại cấu trúc JSON gốc.
- fields trả giá trị theo mapping và định dạng field.
- fields thường biểu diễn mỗi giá trị thành mảng.
- fields có thể sử dụng doc values khi field hỗ trợ, nhưng với field không có doc values như text, Elasticsearch có thể cần đọc _source.
- Với date, có thể chỉ định format để chọn dạng chuỗi trả về.

Nếu cần so sánh chính xác payload đã index với JSON gốc, hãy dùng _source. Nếu cần giá trị field đã được mapping diễn giải, fields có thể rõ ràng và nhất quán hơn.

Nếu mapping đã tắt _source và field không có doc values, Fields API không thể tự khôi phục giá trị text từ JSON gốc đã không còn được lưu. Hãy kiểm tra khả năng truy xuất của từng field trước khi tắt _source ở cấp mapping.

### 6.4. Wildcard và field lồng nhau

Có thể yêu cầu một nhóm field bằng pattern được hỗ trợ, ví dụ:

```http
GET /product_response_demo/_search
{
  "_source": false,
  "fields": [
    "attributes.*",
    "sku",
    "price_vnd"
  ],
  "query": {
    "match_all": {}
  }
}
```

Wildcard có thể thuận tiện khi schema ổn định, nhưng cũng có thể trả thêm field sau khi mapping được mở rộng. Với API công khai, nên dùng allowlist field cụ thể để tránh vô tình gửi thêm dữ liệu ngoài dự kiến.

## 7. docvalue_fields: đọc trực tiếp doc values

Doc values là cấu trúc dữ liệu theo hướng cột được xây dựng trong lúc index cho nhiều field type. Chúng hỗ trợ các thao tác như sort, aggregation và truy cập giá trị field theo document. docvalue_fields yêu cầu Elasticsearch lấy giá trị từ cấu trúc này trong fetch response.

### 7.1. Ví dụ lấy keyword, số và ngày

```http
GET /product_response_demo/_search
{
  "size": 10,
  "_source": false,
  "docvalue_fields": [
    "sku",
    "status",
    "price_vnd",
    {
      "field": "created_at",
      "format": "epoch_millis"
    },
    "tags"
  ],
  "query": {
    "match_all": {}
  }
}
```

Response có fields chứa giá trị được đọc từ doc values:

```json
{
  "_index": "product_response_demo",
  "_id": "p-1001",
  "_score": 1.0,
  "fields": {
    "sku": ["HP-1001"],
    "status": ["active"],
    "price_vnd": [2590000],
    "created_at": [1795854600000],
    "tags": ["bluetooth", "noise-cancelling", "wireless"]
  }
}
```

Giá trị epoch milliseconds ở trên minh họa định dạng ngày theo request. Hãy kiểm tra timestamp theo dữ liệu thực tế và timezone được quy định trong ứng dụng.

### 7.2. Field nào phù hợp?

Các field thường phù hợp với doc values:

- Keyword và các kiểu số.
- Date.
- Boolean và một số kiểu field khác có hỗ trợ doc values theo mapping.

Các field text thông thường không có doc values. Nếu cần lấy một đoạn văn bản dài từ text field, dùng _source hoặc Fields API (có thể lấy từ _source) thay vì cố dùng docvalue_fields.

Không nên bật fielddata trên text chỉ để đọc qua doc values. Fielddata có thể dùng nhiều heap và thường không phải giải pháp đúng cho nhu cầu trả văn bản.

### 7.3. Định dạng date

Date được lưu nội bộ dưới dạng giá trị số. format cho phép yêu cầu biểu diễn phù hợp:

```http
GET /product_response_demo/_search
{
  "_source": false,
  "docvalue_fields": [
    {
      "field": "created_at",
      "format": "strict_date_time"
    },
    {
      "field": "created_at",
      "format": "epoch_millis"
    }
  ],
  "query": {
    "match_all": {}
  }
}
```

Một request có thể yêu cầu cùng field theo nhiều format nếu ứng dụng có lý do rõ ràng. Phải thống nhất timezone và kiểu dữ liệu ở tầng API; tránh để mỗi client tự suy luận đơn vị thời gian.

### 7.4. Thứ tự của field nhiều giá trị

Doc values được tối ưu cho truy xuất và thao tác theo kiểu dữ liệu, không phải để bảo toàn mọi chi tiết trình bày của JSON gốc. Với field nhiều giá trị, thứ tự trả về có thể khác thứ tự mảng ban đầu trong _source tùy kiểu field và cách lưu doc values. Nếu thứ tự phần tử là ý nghĩa nghiệp vụ (ví dụ các bước trong một quy trình), hãy đọc từ _source hoặc thiết kế dữ liệu có thứ tự rõ ràng.

## 8. stored_fields: chỉ đọc field đã đánh dấu store: true

Mặc định, field trong mapping không được lưu riêng như Lucene stored field. Muốn truy xuất bằng stored_fields, phải khai báo store: true **trước khi index document**.

Trong mapping lab, legacy_code đã được khai báo:

```json
"legacy_code": {
  "type": "keyword",
  "store": true
}
```

### 8.1. Yêu cầu stored field

```http
GET /product_response_demo/_search
{
  "_source": false,
  "stored_fields": [
    "legacy_code"
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "sku": "HP-1001" } }
      ]
    }
  }
}
```

Response có thể chứa:

```json
{
  "_index": "product_response_demo",
  "_id": "p-1001",
  "_score": 0.0,
  "fields": {
    "legacy_code": ["LEGACY-A1001"]
  }
}
```

### 8.2. Nếu field không có store: true?

Ví dụ yêu cầu:

```http
GET /product_response_demo/_search
{
  "_source": false,
  "stored_fields": [
    "title",
    "description",
    "legacy_code"
  ],
  "query": {
    "term": {
      "sku": "HP-1001"
    }
  }
}
```

legacy_code có thể được trả về vì đã khai báo store: true. title và description không được lưu riêng theo mapping lab nên không có stored value để trả về. Elasticsearch không tự chuyển sang đọc _source cho stored_fields.

### 8.3. Vì sao không bật store: true cho tất cả field?

Lưu thêm field có thể làm tăng dung lượng và chi phí ghi. _source đã lưu document gốc; việc lưu riêng một field có thể tạo thêm bản sao dữ liệu. Chỉ bật store: true khi có yêu cầu truy xuất cụ thể và đã đo lợi ích.

stored_fields thường hữu ích trong các trường hợp chọn lọc, ví dụ một vài field cần đọc riêng mà không muốn lấy toàn bộ _source. Tuy nhiên, không nên mặc định nó luôn nhanh hơn doc values hoặc source filtering; hiệu quả phụ thuộc mapping, số field, số hit, cache và workload.

## 9. Kết hợp nhiều cơ chế trong một request

Một request có thể yêu cầu _source, fields, docvalue_fields và stored_fields cùng lúc. Ví dụ:

```http
GET /product_response_demo/_search
{
  "size": 10,
  "_source": {
    "includes": [
      "sku",
      "title",
      "attributes.color"
    ],
    "excludes": [
      "internal_notes"
    ]
  },
  "fields": [
    "status",
    "attributes.weight_gram"
  ],
  "docvalue_fields": [
    "price_vnd",
    {
      "field": "created_at",
      "format": "epoch_millis"
    }
  ],
  "stored_fields": [
    "legacy_code"
  ],
  "query": {
    "term": {
      "status": "active"
    }
  }
}
```

Response có thể gồm cả _source đã lọc và object fields chứa các giá trị được yêu cầu qua Fields API, doc values và stored fields. Không nên giả định các field trong những cơ chế khác nhau sẽ được hợp nhất thành một JSON object duy nhất giống _source.

### 9.1. Tắt _source nhưng vẫn trả field

Nếu API chỉ cần một vài giá trị field:

```http
GET /product_response_demo/_search
{
  "_source": false,
  "fields": [
    "sku",
    "status"
  ],
  "docvalue_fields": [
    "price_vnd",
    {
      "field": "created_at",
      "format": "strict_date_time"
    }
  ],
  "stored_fields": [
    "legacy_code"
  ],
  "query": {
    "term": {
      "status": "active"
    }
  }
}
```

Đây là một cách tạo response gọn mà không gửi JSON _source. Tuy nhiên, mỗi cơ chế vẫn cần field có khả năng truy xuất tương ứng; tắt _source không làm field không được store tự nhiên trở thành stored field.

## 10. _source ở request khác với _source trong mapping

Hai cấu hình có ý nghĩa khác nhau:

| Cấu hình | Tác động |
|---|---|
| Request _source: false | Chỉ không trả _source trong response của request đó |
| Request _source.includes/excludes | Chỉ lọc phần _source được trả về |
| Mapping _source.enabled: false | Không lưu _source cho document trong index |

Nếu _source bị tắt ở mapping, bạn không thể dùng source filtering để đọc JSON gốc vì JSON gốc không được lưu theo cơ chế _source thông thường. Fields API vẫn có thể đọc những field có doc values phù hợp; stored_fields có thể đọc riêng field đã khai báo store: true. Hai cơ chế này không thể tái tạo tùy ý toàn bộ cấu trúc gốc.

Việc tắt _source có ảnh hưởng đáng kể tới khả năng vận hành như update, reindex, debugging và migration. Không nên tắt chỉ vì một endpoint không muốn trả nhiều field; request-level _source: false giải quyết mục tiêu response mà vẫn giữ _source trong index.

## 11. Object, nested và mảng nhiều giá trị

### 11.1. Object thường

Với mapping object:

```json
{
  "attributes": {
    "color": "black",
    "weight_gram": 245
  }
}
```

Source filtering có thể giữ cấu trúc object:

```http
GET /product_response_demo/_search
{
  "_source": [
    "sku",
    "attributes.color"
  ],
  "query": {
    "match_all": {}
  }
}
```

Fields API có thể yêu cầu path attributes.color:

```http
GET /product_response_demo/_search
{
  "_source": false,
  "fields": [
    "attributes.color",
    "attributes.weight_gram"
  ],
  "query": {
    "match_all": {}
  }
}
```

### 11.2. Nested object

Với mapping nested, Elasticsearch lưu nested object như các hidden Lucene documents liên quan đến document cha. Khi lấy nested field, response và cách truy xuất phụ thuộc nested path và API được dùng. Không nên giả định nested object sẽ luôn được trả giống object thường.

Nếu cần trả cấu trúc nested gốc cho client, _source thường dễ diễn giải nhất. Nếu cần giá trị mapped field, hãy xem cú pháp fields/docvalue_fields hỗ trợ cho phiên bản Elasticsearch đang chạy và kiểm thử trên mapping nested thật.

### 11.3. Mảng có ý nghĩa thứ tự

_source giữ cấu trúc JSON gốc, gồm thứ tự phần tử mảng. Giá trị từ doc values được tối ưu cho tìm kiếm/aggregation/sort và không nên dùng khi ứng dụng cần bảo toàn thứ tự trình bày của mảng. Với danh sách có thứ tự nghiệp vụ, trả từ _source hoặc lưu thêm trường thứ tự rõ ràng.

## 12. Hiệu năng: giảm payload và giảm công việc đọc là hai việc khác nhau

Không có một lựa chọn luôn nhanh nhất. Cần phân biệt chi phí:

| Cơ chế | Chi phí thường cần cân nhắc |
|---|---|
| _source đầy đủ | Có thể phải tải/giải nén nội dung JSON lớn; response payload lớn |
| _source filtering | Payload nhỏ hơn, nhưng vẫn có thể cần đọc/giải nén và xử lý _source |
| fields | Mapping-aware; dùng doc values khi phù hợp, có thể cần _source cho field khác |
| docvalue_fields | Truy xuất tốt cho field hỗ trợ doc values; không phù hợp với text gốc hoặc cấu trúc JSON tùy ý |
| stored_fields | Đọc các field được lưu riêng; tăng dung lượng/indexing cost khi cấu hình store |

### 12.1. Các cách tối ưu thực tế

- Chỉ trả field cần cho màn hình hiện tại.
- Không trả description dài hoặc nội dung blob trong trang kết quả nếu client không cần.
- Với scalar keyword/number/date, benchmark fields và docvalue_fields.
- Chỉ dùng stored_fields khi đã có lý do thiết kế mapping rõ ràng.
- Dùng _source: false cho endpoint chỉ cần metadata/field values.
- Giới hạn size, vì chi phí fetch tăng theo số hit và lượng dữ liệu trên mỗi hit.
- Đo payload response, fetch latency, CPU, heap, disk I/O và indexing/storage overhead.

### 12.2. Đo trên workload đại diện

So sánh các request có cùng query, cùng size, cùng shard và cùng tập document:

1. Trả toàn bộ _source.
2. Lọc _source xuống ba field.
3. Dùng fields cho keyword/numeric/date.
4. Dùng docvalue_fields cho các field hỗ trợ.
5. Dùng stored_fields cho field đã được store.

Đo nhiều lần sau warm-up và ghi P50/P95/P99. Nếu một request trả ít byte hơn nhưng fetch CPU không giảm tương ứng, đó không nhất thiết là lỗi: source filtering có thể vẫn phải xử lý JSON gốc.

### 12.3. Profile API

Profile API có thể giúp phân tích query/fetch execution trong môi trường chẩn đoán:

```http
GET /product_response_demo/_search
{
  "profile": true,
  "_source": false,
  "docvalue_fields": [
    "sku",
    "price_vnd"
  ],
  "query": {
    "match_all": {}
  }
}
```

Profile có overhead và không đại diện hoàn toàn cho latency bình thường. Dùng nó để hiểu thành phần thực thi, sau đó benchmark request không bật profile.

## 13. filter_path không phải source filtering

Elasticsearch hỗ trợ tham số URL filter_path để lọc **các path trong JSON response**:

```http
GET /product_response_demo/_search?filter_path=hits.hits._id,hits.hits.fields
{
  "_source": false,
  "fields": ["sku", "status"],
  "query": {
    "match_all": {}
  }
}
```

Khác biệt:

- _source filtering điều khiển phần JSON document nào được trả trong _source.
- fields/docvalue_fields/stored_fields yêu cầu dữ liệu field từ index.
- filter_path lọc cấu trúc JSON của toàn bộ response sau khi Elasticsearch tạo response.

filter_path không thay thế source filtering và không phải cơ chế bảo mật field. Nó có thể loại bỏ cả metadata như took, _shards hoặc hits.total khỏi response nếu pattern không giữ lại chúng.

## 14. Bảo mật: response filtering không phải quyền truy cập field

Một client gửi _source.excludes: ["internal_notes"] chỉ đang yêu cầu server không trả field đó trong request này. Client có thể gửi request khác bỏ excludes nếu quyền API cho phép.

Với dữ liệu nhạy cảm:

- Áp dụng document-level security và field-level security khi tính năng/giấy phép phù hợp.
- Dùng role/API key có quyền tối thiểu.
- Dựng query và danh sách field ở server-side theo quyền của người dùng.
- Không xem _source filtering, fields hoặc filter_path là authorization.
- Tránh lưu dữ liệu nhạy cảm trong log request/response hoặc trace.

Nếu một field không được phép lộ cho một nhóm người dùng, cần chặn bằng chính sách security ở Elasticsearch hoặc tầng ứng dụng đáng tin cậy; đừng dựa vào việc giao diện không hiển thị field đó.

## 15. Lựa chọn cơ chế theo tình huống

| Nhu cầu | Lựa chọn khởi điểm | Lý do |
|---|---|---|
| Trả JSON gần giống document đã index | _source | Giữ cấu trúc và giá trị gốc |
| Trang danh sách chỉ cần vài path trong document | _source includes | Dễ cấu hình, payload nhỏ |
| Lấy giá trị theo mapping, muốn date format rõ | fields | Mapping-aware, response chuẩn hóa theo field |
| Lấy keyword/number/date scalar, không cần source | docvalue_fields | Đọc trực tiếp doc values |
| Đọc một field được lưu riêng bằng store: true | stored_fields | Truy xuất đúng stored value |
| Không muốn trả JSON document | _source: false kết hợp fields phù hợp | Giảm response source |
| Cần bảo toàn thứ tự của mảng/object | _source | Giữ cấu trúc JSON gốc |
| Cần bảo vệ field nhạy cảm | Field-level/document-level security | Response filtering không phải quyền truy cập |

## 16. Lỗi thường gặp

**Lỗi 1 — Nghĩ _source filtering chỉ đọc đúng vài cột.** Elasticsearch vẫn có thể phải tải và xử lý _source; lợi ích chắc chắn nhất là giảm payload.

**Lỗi 2 — Nghĩ fields luôn lấy từ doc values.** Fields API có thể dùng _source cho field không có doc values, ví dụ text field.

**Lỗi 3 — Dùng docvalue_fields cho text field thông thường.** Text không có doc values mặc định; hãy dùng _source hoặc Fields API.

**Lỗi 4 — Gọi stored_fields với field chưa có store: true.** Không có stored value để trả; Elasticsearch không tự fallback sang _source.

**Lỗi 5 — Bật store: true cho tất cả field.** Có thể tăng dung lượng và chi phí index mà không đem lại lợi ích thực tế.

**Lỗi 6 — Giả định Fields API trả scalar.** Giá trị trong fields thường được biểu diễn thành mảng, kể cả field đơn trị.

**Lỗi 7 — Giả định doc values bảo toàn thứ tự mảng.** Dữ liệu được tối ưu theo kiểu field; nếu thứ tự có ý nghĩa, lấy từ _source.

**Lỗi 8 — Nhầm request _source: false với mapping _source.enabled: false.** Một cái chỉ ẩn source trong response, một cái ảnh hưởng việc lưu source trong index.

**Lỗi 9 — Nghĩ source filtering là bảo mật.** Người gọi có quyền vẫn có thể bỏ điều kiện includes/excludes; dùng security controls.

**Lỗi 10 — Nhầm filter_path với source filtering.** Nó lọc JSON response, không quyết định field nào được lấy từ document.

**Lỗi 11 — Tắt _source chỉ để giảm response.** Dùng request-level _source: false nếu mục tiêu chỉ là không trả source; tắt ở mapping ảnh hưởng reindex/update/debugging.

**Lỗi 12 — So sánh hiệu năng chỉ bằng kích thước response.** Cần đo fetch latency, CPU, I/O, dung lượng index và throughput.

## 17. Tích hợp ứng dụng Java và Spring Data Elasticsearch

Ở tầng Java, Search API Client cung cấp các tùy chọn tương ứng với source configuration, fields, docvalue fields và stored fields trong search request. Khi xây builder, hãy đối chiếu tên phương thức với phiên bản Java API Client đang dùng; request REST ở các phần trên là cách kiểm chứng trực tiếp semantics.

Ví dụ minh họa với Elasticsearch Java API Client 8.x:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.FieldAndFormat;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class ProductSearchReader {
    private final ElasticsearchClient client;

    public ProductSearchReader(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> findActiveProducts()
            throws IOException {
        return client.search(s -> s
                .index("product_response_demo")
                .size(20)
                .source(src -> src.filter(f -> f
                        .includes("sku", "title", "price_vnd")
                        .excludes("internal_notes")))
                .fields(FieldAndFormat.of(f -> f.field("status")))
                .docvalueFields(FieldAndFormat.of(f -> f
                        .field("created_at")
                        .format("epoch_millis")))
                .storedFields("legacy_code")
                .query(q -> q.term(t -> t
                        .field("status")
                        .value(FieldValue.of("active")))),
                ProductDocument.class);
    }
}
```

ProductDocument là DTO do ứng dụng định nghĩa cho phần _source. Các giá trị trả trong fields vẫn cần được đọc từ hit fields thay vì giả định chúng tự động trở thành thuộc tính của DTO _source. Builder có thể thay đổi nhẹ giữa các bản client; giữ REST request làm chuẩn để kiểm chứng hành vi thực tế.

Một service thường nên định nghĩa các response profile theo use case:

| Use case | Dữ liệu yêu cầu |
|---|---|
| Product card | sku, title, price_vnd, status |
| Product detail | _source gồm thông tin công khai cần hiển thị |
| Export báo cáo | Field số/ngày/keyword qua fields hoặc docvalue_fields |
| Admin migration | _source đầy đủ hoặc các field được chọn để đối soát |
| Internal audit | Chỉ field được cấp quyền, có thể dùng stored fields khi mapping thiết kế rõ |

Với Spring Data Elasticsearch, có thể dùng native query hoặc API search tương ứng để đặt source filter và field retrieval options. Không nên dựa vào một repository method mặc định nếu endpoint cần kiểm soát response payload chi tiết. Hãy kiểm thử JSON response thực tế vì kiểu DTO và cách map fields có thể khác _source.

### 17.1. Thiết kế DTO tách khỏi _source

Không nhất thiết phải ánh xạ mọi response hit trực tiếp thành entity lưu trữ. Có thể tạo DTO riêng cho:

- Danh sách kết quả chỉ chứa field công khai.
- Chi tiết sản phẩm có nested/object cần thiết.
- Báo cáo với giá trị date/number theo format API.

Tách DTO giúp API không vô tình phụ thuộc vào toàn bộ schema nội bộ của index và tránh gửi field không cần thiết.

## 18. Bài tập thực hành

### Bài 1 — Lọc _source

Chạy search trả toàn bộ _source, sau đó chỉ include sku, title, price_vnd. So sánh cấu trúc JSON và kích thước response.

**Kết quả mong đợi:** hiểu source filtering thay đổi payload, không xóa dữ liệu khỏi index.

### Bài 2 — Includes và excludes

Yêu cầu attributes.* nhưng exclude attributes.weight_gram. Kiểm tra object trả về có đúng field mong muốn.

**Kết quả mong đợi:** biết dùng path cho object và wildcard có kiểm soát.

### Bài 3 — Fields API

Tắt _source, yêu cầu sku, price_vnd, created_at, attributes.color. Quan sát cấu trúc fields và kiểu giá trị.

**Kết quả mong đợi:** hiểu Fields API trả giá trị theo mapping và thường dùng mảng.

### Bài 4 — Doc values

Yêu cầu sku, price_vnd, created_at bằng docvalue_fields; thử hai format ngày. Sau đó thử field text title và giải thích vì sao không phù hợp.

**Kết quả mong đợi:** phân biệt field hỗ trợ doc values với text field.

### Bài 5 — Stored fields

Yêu cầu legacy_code, sau đó yêu cầu title qua stored_fields. Kiểm tra mapping và giải thích vì sao chỉ legacy_code được trả về.

**Kết quả mong đợi:** hiểu yêu cầu store: true từ lúc index.

### Bài 6 — Kết hợp bốn cơ chế

Trong cùng một search request, dùng _source filtering, fields, docvalue_fields và stored_fields. Xác định mỗi phần response đến từ cơ chế nào.

**Kết quả mong đợi:** đọc response mà không nhầm giá trị gốc và giá trị mapped.

### Bài 7 — Đo hiệu năng

Dùng cùng query và size, so sánh toàn _source, source filtering, fields và docvalue_fields. Ghi response bytes, p50/p95 latency và các chỉ số tài nguyên liên quan.

**Kết quả mong đợi:** chọn cách trả field dựa trên workload thay vì giả định.

### Bài 8 — Bảo vệ dữ liệu

Thiết kế endpoint chỉ trả field công khai và mô tả cách ngăn client tự yêu cầu internal_notes.

**Kết quả mong đợi:** phân biệt response shaping với field-level authorization.

## 19. Câu hỏi tự kiểm tra

1. _source lưu và trả loại dữ liệu gì?
2. Source filtering thay đổi dữ liệu trong index hay chỉ response?
3. Vì sao source filtering vẫn có thể cần đọc/giải nén _source?
4. Fields API khác _source ở điểm nào?
5. Vì sao fields thường trả mảng ngay cả với field đơn trị?
6. Khi nào Fields API có thể đọc giá trị từ _source?
7. Doc values là cấu trúc dữ liệu theo hướng nào?
8. Những kiểu field nào thường phù hợp với docvalue_fields?
9. Vì sao text field thông thường không dùng được docvalue_fields?
10. store: true cần được khai báo ở thời điểm nào?
11. stored_fields có tự fallback sang _source không?
12. Vì sao không nên bật store cho mọi field?
13. Request _source: false khác mapping _source.enabled: false như thế nào?
14. Tại sao tắt _source ở mapping ảnh hưởng reindex/update?
15. Khi nào nên giữ dữ liệu từ _source để bảo toàn thứ tự mảng?
16. filter_path khác _source filtering thế nào?
17. Source filtering có phải cơ chế bảo mật field không?
18. Có thể kết hợp fields, docvalue_fields và stored_fields trong cùng request không?
19. Nên đo những chỉ số nào khi so sánh fetch strategies?
20. Vì sao DTO cho kết quả tìm kiếm nên tách khỏi entity _source đầy đủ?

## 20. Ghi nhớ

Hãy bắt đầu từ dữ liệu API thực sự cần. Dùng **_source filtering** khi cần một phần JSON gốc; dùng **fields** khi muốn giá trị theo mapping; dùng **docvalue_fields** cho field có doc values và cần truy xuất trực tiếp; dùng **stored_fields** khi mapping đã chủ động lưu riêng field bằng store: true.

Các cơ chế có thể phối hợp, nhưng không cùng nguồn dữ liệu và không có cùng chi phí. Request-level _source: false chỉ ẩn source khỏi response; mapping-level tắt _source ảnh hưởng khả năng vận hành lâu dài. Response filtering cũng không phải authorization. Khi tích hợp vào Java/Spring Data Elasticsearch, hãy thiết kế DTO theo từng use case và benchmark fetch phase bằng dữ liệu đại diện trước khi tối ưu production.

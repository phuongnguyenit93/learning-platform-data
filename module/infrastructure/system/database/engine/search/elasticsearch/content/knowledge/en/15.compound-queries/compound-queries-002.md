# Lồng Bool query và diễn giải minimum_should_match trong Elasticsearch

Một trang tìm kiếm sản phẩm có thể cần đồng thời thỏa nhiều điều kiện: sản phẩm phải đang hoạt động, thuộc đúng danh mục, có giá trong khoảng cho phép, và phải khớp ít nhất một trong các trường tiêu đề, mô tả hoặc thẻ. Trong khi đó, thương hiệu nổi bật hoặc sản phẩm được đề xuất có thể chỉ là tín hiệu **cộng điểm**, không phải điều kiện bắt buộc.

Elasticsearch dùng **Bool query** để kết hợp các điều kiện bằng **must**, **filter**, **should** và **must_not**. Khi các Bool query được lồng nhau, mỗi cấp có phạm vi điều kiện riêng. Tham số **minimum_should_match** xác định có bao nhiêu nhánh should trong một Bool query phải khớp. Hiểu sai phạm vi này có thể khiến query trả về quá rộng hoặc loại bỏ những document đáng lẽ phải khớp.

Bài học thuộc chương **Truy vấn kết hợp** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Bài này tập trung vào cách **lồng Bool query và diễn giải minimum_should_match đúng theo từng cấp**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của must, filter, should và must_not trong Bool query.
2. Phân biệt điều kiện bắt buộc, điều kiện loại trừ và tín hiệu chỉ dùng để tăng điểm.
3. Nêu chính xác quy tắc mặc định của minimum_should_match khi Bool query có should.
4. Đọc một cây Bool query lồng nhau và xác định phạm vi của từng minimum_should_match.
5. Phân biệt minimum_should_match ở cấp Bool query với tham số cùng tên của match/multi_match.
6. Sử dụng giá trị số nguyên, số âm, phần trăm, phần trăm âm và biểu thức điều kiện.
7. Thiết kế query sản phẩm có filter bắt buộc, nhóm tìm kiếm OR bắt buộc và nhánh boost tùy chọn.
8. Kiểm tra query bằng Validate API, Explain API, Profile API và tập dữ liệu thực hành.

## 2. Bool query là gì?

Bool query là truy vấn kết hợp các truy vấn con theo logic Boolean. Nó có bốn nhóm clause:

| Clause | Ý nghĩa | Có đóng góp vào _score? |
|---|---|---|
| must | Các truy vấn con phải khớp | Có |
| filter | Các điều kiện phải khớp, dùng trong filter context | Không |
| should | Các truy vấn con nên khớp; mức bắt buộc phụ thuộc minimum_should_match | Có |
| must_not | Các truy vấn con không được khớp | Không |

Một Bool query có thể chứa nhiều clause cùng loại và cũng có thể lồng Bool query khác trong bất kỳ clause nào nhận một query. Ví dụ:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "wireless headphones"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "active"
          }
        }
      ],
      "should": [
        {
          "term": {
            "featured": true
          }
        }
      ],
      "must_not": [
        {
          "term": {
            "is_deleted": true
          }
        }
      ]
    }
  }
}
```

Đọc query trên:

- title phải khớp nội dung tìm kiếm.
- status bắt buộc là active, nhưng filter không cộng điểm.
- featured=true là tín hiệu tăng điểm nếu document có thuộc tính này.
- Document có is_deleted=true bị loại.

Điểm quan trọng: vì Bool query có must và filter, should trong ví dụ trên **không bắt buộc theo mặc định**. Nếu document không phải featured nhưng thỏa điều kiện must/filter và không bị must_not loại, nó vẫn có thể xuất hiện.

## 3. Bốn clause và cách chúng phối hợp

### 3.1. must: bắt buộc và có scoring

must phù hợp với truy vấn full-text cần tham gia xếp hạng:

```json
{
  "bool": {
    "must": [
      {
        "match": {
          "title": "wireless headphones"
        }
      }
    ]
  }
}
```

Mọi clause trong mảng must đều phải khớp. Điểm số của các clause có thể được kết hợp vào _score của document.

### 3.2. filter: bắt buộc nhưng không tính điểm

filter phù hợp với điều kiện chính xác hoặc điều kiện giới hạn phạm vi:

```json
{
  "bool": {
    "filter": [
      { "term": { "status": "active" } },
      { "term": { "category": "headphones" } },
      { "range": { "price_vnd": { "lte": 3000000 } } }
    ]
  }
}
```

Các điều kiện filter phải khớp, nhưng không đóng góp vào _score. Elasticsearch có thể tối ưu filter context và tận dụng cache trong những trường hợp phù hợp; không nên hiểu rằng mọi filter đều chắc chắn được cache.

### 3.3. should: lựa chọn thay thế hoặc tín hiệu tăng điểm

should có thể đóng hai vai trò:

- **Điều kiện OR bắt buộc:** ít nhất một trong các nhánh phải khớp.
- **Tín hiệu ranking tùy chọn:** nhánh nào khớp thì cộng điểm, nhưng không khớp vẫn không bị loại.

Vai trò nào được áp dụng phụ thuộc vào minimum_should_match và các clause cùng cấp. Đây là nguyên nhân của nhiều lỗi query.

### 3.4. must_not: loại trừ

must_not loại document khớp với một hoặc nhiều điều kiện:

```json
{
  "bool": {
    "must_not": [
      { "term": { "is_deleted": true } },
      { "term": { "visibility": "private" } }
    ]
  }
}
```

Các điều kiện này chạy trong filter context và không cộng điểm. Với điều kiện quyền truy cập hoặc tenant, cần thiết kế filter/exclusion dựa trên danh tính đã xác thực ở server; không để client tự bỏ qua điều kiện bảo mật.

## 4. Quy tắc mặc định của minimum_should_match

Đây là quy tắc cần nhớ:

- Nếu một Bool query có một hoặc nhiều should và **không có must hoặc filter**, mặc định phải khớp **ít nhất một** clause should.
- Nếu Bool query có must hoặc filter, mặc định should là **tùy chọn**: minimum_should_match = 0.
- Có thể khai báo minimum_should_match tường minh để thay đổi mặc định.

Quy tắc được đánh giá **ở từng Bool query riêng lẻ**. Một Bool query con không nhận mặc định của Bool query cha.

### 4.1. Chỉ có should: mặc định ít nhất một nhánh

```http
GET /products/_search
{
  "query": {
    "bool": {
      "should": [
        { "match": { "title": "wireless" } },
        { "match": { "description": "wireless" } }
      ]
    }
  }
}
```

Vì Bool query này không có must hoặc filter, ít nhất một trong hai nhánh phải khớp. Đây là ngữ nghĩa OR thường thấy.

### 4.2. Có filter: should trở thành tùy chọn

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "should": [
        { "match": { "title": "wireless" } },
        { "match": { "description": "wireless" } }
      ]
    }
  }
}
```

Query này có thể trả **mọi sản phẩm active**, kể cả sản phẩm không khớp từ wireless. Hai nhánh should chỉ cộng điểm cho document khớp chúng. Nếu ý định là “sản phẩm phải active **và** phải khớp title hoặc description”, cần thêm minimum_should_match: 1 hoặc lồng nhóm should vào một Bool query con bắt buộc.

### 4.3. Có must và should: nhánh should thường chỉ boost

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "wireless headphones" } }
      ],
      "should": [
        { "term": { "brand": "acme-audio" } }
      ]
    }
  }
}
```

Mọi document phải khớp title. Nếu brand là acme-audio, document có thể được cộng điểm; nếu không, vẫn được trả về nếu các điều kiện bắt buộc khác thỏa mãn.

### 4.4. Khai báo tường minh để query dễ đọc

Nếu should chỉ dùng để boost, có thể viết rõ:

```json
{
  "bool": {
    "must": [
      { "match": { "title": "wireless headphones" } }
    ],
    "should": [
      { "term": { "brand": "acme-audio" } }
    ],
    "minimum_should_match": 0
  }
}
```

Nếu các should là điều kiện OR bắt buộc:

```json
{
  "bool": {
    "filter": [
      { "term": { "status": "active" } }
    ],
    "should": [
      { "match": { "title": "wireless" } },
      { "match": { "description": "wireless" } }
    ],
    "minimum_should_match": 1
  }
}
```

Viết tường minh giúp người đọc query và người bảo trì không phải suy luận từ mặc định.

Nếu mục tiêu là lấy mọi document trong phạm vi index rồi cộng điểm cho một số tín hiệu tùy chọn, hãy đặt match_all trong must:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        { "match_all": {} }
      ],
      "should": [
        { "term": { "featured": { "value": true, "boost": 2 } } },
        { "term": { "brand": { "value": "acme-audio", "boost": 1.5 } } }
      ],
      "minimum_should_match": 0
    }
  }
}
```

Ở đây match_all là điều kiện nền bắt buộc; các should chỉ thay đổi score. Đây là cấu trúc rõ ràng hơn việc dùng một Bool chỉ có should để giả lập match-all.

## 5. Vì sao phải lồng Bool query?

Giả sử yêu cầu tìm kiếm là:

1. Sản phẩm phải active.
2. Giá không vượt quá ngân sách.
3. Phải khớp ít nhất một trong ba nhánh: title, description hoặc tags.
4. Nếu thương hiệu nổi bật hoặc sản phẩm được đánh dấu featured, cộng điểm để ưu tiên.
5. Loại sản phẩm bị xóa mềm.

Ta có thể biểu diễn thành cây:

```text
OUTER BOOL
|
+-- filter: status = active
|
+-- filter: price <= budget
|
+-- must: INNER BOOL
|   |
|   +-- should: title matches
|   +-- should: description matches
|   +-- should: tags matches
|   +-- minimum_should_match = 1
|
+-- should: brand is preferred (optional boost)
+-- should: featured = true (optional boost)
|
+-- must_not: is_deleted = true
```

Nhóm tìm kiếm được đặt trong Bool query con và trở thành một clause must của Bool query cha. Nhờ vậy, điều kiện “ít nhất một nhánh text khớp” được giữ độc lập với các tín hiệu boost bên ngoài.

### 5.1. Ví dụ lỗi: đặt tất cả should ở cấp ngoài

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        { "range": { "price_vnd": { "lte": 3000000 } } }
      ],
      "should": [
        { "match": { "title": "wireless headphones" } },
        { "match": { "description": "wireless headphones" } },
        { "term": { "tags": "noise-cancelling" } },
        { "term": { "featured": true } }
      ]
    }
  }
}
```

Vì Bool ngoài có filter, should mặc định là tùy chọn. Một sản phẩm active, dưới ngân sách nhưng không khớp title, description, tags và cũng không featured vẫn có thể thỏa query. Đây là lỗi phổ biến khi người viết nghĩ should luôn có nghĩa “phải khớp một trong các lựa chọn”.

### 5.2. Cách sửa: nhóm các lựa chọn tìm kiếm vào Bool con

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        { "range": { "price_vnd": { "lte": 3000000 } } }
      ],
      "must": [
        {
          "bool": {
            "should": [
              { "match": { "title": "wireless headphones" } },
              { "match": { "description": "wireless headphones" } },
              { "term": { "tags": "noise-cancelling" } }
            ],
            "minimum_should_match": 1
          }
        }
      ],
      "should": [
        { "term": { "brand": { "value": "acme-audio", "boost": 2 } } },
        { "term": { "featured": { "value": true, "boost": 1.5 } } }
      ],
      "must_not": [
        { "term": { "is_deleted": true } }
      ]
    }
  }
}
```

Ở đây:

- Bool ngoài có filter, must và must_not.
- Clause must chứa một Bool con.
- Bool con chỉ có should và đặt minimum_should_match: 1 nên ít nhất một nhánh tìm kiếm phải khớp.
- should ngoài vẫn là boost tùy chọn vì Bool ngoài có must/filter.

Đây là mẫu lồng Bool hữu ích cho search API: **điều kiện nghiệp vụ**, **nhóm tìm kiếm bắt buộc** và **tín hiệu xếp hạng tùy chọn** có phạm vi rõ ràng.

## 6. Mỗi Bool query có phạm vi minimum_should_match riêng

minimum_should_match trên một Bool query chỉ đếm các clause should **trực tiếp thuộc Bool query đó**. Nó không tự đếm:

- Các clause should nằm trong Bool query con.
- Các term được analyzer tạo ra bên trong một match.
- Các field được liệt kê trong multi_match.
- Các phần tử trong một mảng document.

Ví dụ:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "must": [
        {
          "bool": {
            "should": [
              { "match": { "title": "wireless" } },
              { "match": { "description": "wireless" } },
              { "term": { "tags": "wireless" } }
            ],
            "minimum_should_match": 2
          }
        }
      ],
      "should": [
        { "term": { "featured": true } },
        { "term": { "brand": "acme-audio" } }
      ],
      "minimum_should_match": 0
    }
  }
}
```

Đọc theo hai scope:

| Scope | Các should được đếm | Ngưỡng |
|---|---|---|
| Bool con nằm trong must | title, description, tags | Ít nhất 2 |
| Bool ngoài | featured, brand | 0, chỉ dùng để tăng điểm |

Bool ngoài không ghi đè ngưỡng 2 của Bool con. Nếu bỏ minimum_should_match ở Bool con, Bool con chỉ có should và không có must/filter nên mặc định là 1. Nếu thêm must/filter vào Bool con, mặc định của Bool con sẽ chuyển thành 0 trừ khi được khai báo lại.

### 6.1. Quy tắc kế thừa không tồn tại

Không có quy tắc “Bool cha có filter nên mọi Bool con cũng có should tùy chọn”. Mỗi Bool query tự đánh giá các clause trực tiếp của nó. Đây là lý do cần đọc cấu trúc JSON như một cây, không gom mọi should trong toàn bộ query thành một nhóm duy nhất.

### 6.2. Ba câu hỏi khi đọc một query lồng nhau

Với mỗi đối tượng bool, hãy hỏi:

1. Những clause should nào là con trực tiếp của Bool này?
2. Bool này có must hoặc filter trực tiếp hay không?
3. minimum_should_match được đặt ở chính Bool này là bao nhiêu, hay đang dùng mặc định?

Lặp lại ba câu hỏi cho từng Bool con. Cách đọc này giúp tìm đúng nơi thiếu minimum_should_match.

## 7. Các dạng giá trị của minimum_should_match

Tham số có thể là số nguyên, phần trăm hoặc biểu thức điều kiện. Mỗi dạng phù hợp với một kiểu yêu cầu khác nhau.

### 7.1. Số nguyên dương: số clause tối thiểu phải khớp

Ví dụ có 4 nhánh should:

```json
{
  "bool": {
    "should": [
      { "term": { "tags": "wireless" } },
      { "term": { "tags": "bluetooth" } },
      { "term": { "tags": "noise-cancelling" } },
      { "term": { "tags": "travel" } }
    ],
    "minimum_should_match": 2
  }
}
```

Ít nhất 2 trong 4 clause phải khớp. Một clause should có thể là một Bool query hoặc một truy vấn phức hợp; nó vẫn được tính là **một clause trực tiếp** trong Bool cha.

### 7.2. Số nguyên âm: số clause được phép không khớp

Với minimum_should_match = -1 và 4 clause:

- Cho phép tối đa 1 clause không khớp.
- Cần ít nhất 3 clause khớp.

Với -2 và 4 clause, cho phép 2 clause không khớp, tức cần ít nhất 2 clause khớp.

### 7.3. Phần trăm dương

75% nghĩa là yêu cầu số clause khớp bằng 75% tổng số clause, với phần lẻ được làm tròn xuống.

| Số clause should | 75% yêu cầu khớp |
|---:|---:|
| 1 | 0 |
| 2 | 1 |
| 3 | 2 |
| 4 | 3 |
| 5 | 3 |
| 8 | 6 |

Lưu ý đặc biệt với 1 clause: một số cấu hình phần trăm có thể tính ra 0; nếu nghiệp vụ yêu cầu ít nhất một nhánh, hãy chọn số nguyên hoặc điều kiện rõ ràng thay vì dựa vào phần trăm. Khi Bool chỉ có should, mặc định là 1 **chỉ khi không khai báo ngưỡng tường minh**.

### 7.4. Phần trăm âm

-25% nghĩa là cho phép 25% tổng số clause không khớp; số được phép không khớp được làm tròn xuống, sau đó trừ khỏi tổng số clause.

| Số clause should | 75% phải khớp | -25% cho phép không khớp | -25% phải khớp |
|---:|---:|---:|---:|
| 4 | 3 | 1 | 3 |
| 5 | 3 | 1 | 4 |
| 8 | 6 | 2 | 6 |
| 9 | 6 | 2 | 7 |

Với 4 hoặc 8 clause, 75% và -25% cho kết quả giống nhau. Với 5 hoặc 9 clause, chúng khác nhau do cách làm tròn được áp dụng ở hai phía. Vì vậy **phần trăm âm không đơn giản là viết lại phần trăm dương**.

### 7.5. Biểu thức điều kiện

Khi số clause thay đổi theo query, có thể dùng ngưỡng điều kiện:

```json
{
  "bool": {
    "should": [
      { "term": { "tags": "wireless" } },
      { "term": { "tags": "bluetooth" } },
      { "term": { "tags": "noise-cancelling" } },
      { "term": { "tags": "travel" } },
      { "term": { "tags": "over-ear" } },
      { "term": { "tags": "foldable" } },
      { "term": { "tags": "microphone" } },
      { "term": { "tags": "long-battery" } },
      { "term": { "tags": "usb-c" } },
      { "term": { "tags": "water-resistant" } }
    ],
    "minimum_should_match": "2<-25% 9<-3"
  }
}
```

Diễn giải biểu thức 2<-25% 9<-3:

- Nếu có tối đa 2 clause should: yêu cầu tất cả phải khớp.
- Nếu có từ 3 đến 9 clause: cho phép 25% clause không khớp.
- Nếu có hơn 9 clause: cho phép tối đa 3 clause không khớp.

Biểu thức điều kiện hữu ích khi ứng dụng tạo số nhánh thay đổi theo query. Cần test tại các biên: 2, 3, 9 và 10 clause để xác nhận hành vi mong muốn.

## 8. minimum_should_match của Bool khác của Match query

Elasticsearch có tham số cùng tên ở nhiều loại query, nhưng phạm vi đếm khác nhau.

### 8.1. Ở cấp Bool query: đếm các clause should

```http
GET /products/_search
{
  "query": {
    "bool": {
      "should": [
        { "match": { "title": "wireless headphones" } },
        { "match": { "description": "wireless headphones" } },
        { "term": { "tags": "travel" } }
      ],
      "minimum_should_match": 2
    }
  }
}
```

Ở đây cần ít nhất 2 trong 3 **truy vấn con** khớp. Một match có thể tự khớp một hoặc nhiều term bên trong field, nhưng Bool cha chỉ nhìn kết quả của cả clause đó như một nhánh.

### 8.2. Ở cấp Match query: đếm term được phân tích

```http
GET /products/_search
{
  "query": {
    "match": {
      "title": {
        "query": "wireless noise cancelling headphones",
        "minimum_should_match": "75%"
      }
    }
  }
}
```

Ở đây minimum_should_match áp dụng cho các term/điều kiện được tạo từ query text sau phân tích theo semantics của Match query, không phải đếm các Bool clause.

### 8.3. Có thể dùng cả hai scope cùng lúc

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "must": [
        {
          "match": {
            "title": {
              "query": "wireless noise cancelling headphones",
              "minimum_should_match": "75%"
            }
          }
        }
      ],
      "should": [
        { "term": { "featured": true } },
        { "term": { "brand": "acme-audio" } }
      ],
      "minimum_should_match": 1
    }
  }
}
```

Trong ví dụ này:

- Match query trong must yêu cầu ít nhất 75% term của cụm tìm kiếm theo cách Match query diễn giải.
- Bool ngoài yêu cầu ít nhất 1 trong 2 clause should (featured hoặc brand) khớp.
- Filter status active là bắt buộc nhưng không cộng điểm.

Hai tham số cùng tên không ghi đè nhau vì chúng thuộc hai đối tượng query khác nhau. Tuy nhiên, ví dụ này cũng có nghĩa sản phẩm phải vừa khớp title vừa thuộc một trong hai nhánh featured/brand; nếu đó không phải nghiệp vụ, hãy thay đổi vị trí hoặc ngưỡng của Bool should.

## 9. Thiết kế Bool lồng nhau cho tìm kiếm sản phẩm

Ta tạo index thực hành bool_nested_demo với các field cơ bản:

```http
PUT /bool_nested_demo
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "description": { "type": "text" },
      "tags": { "type": "keyword" },
      "status": { "type": "keyword" },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "featured": { "type": "boolean" },
      "price_vnd": { "type": "long" },
      "is_deleted": { "type": "boolean" }
    }
  }
}
```

Thêm dữ liệu mẫu:

```http
PUT /bool_nested_demo/_doc/p-1
{
  "product_id": "p-1",
  "title": "Wireless Noise Cancelling Headphones",
  "description": "Premium over-ear audio with long battery life",
  "tags": ["wireless", "bluetooth", "noise-cancelling"],
  "status": "active",
  "category": "headphones",
  "brand": "acme-audio",
  "featured": true,
  "price_vnd": 2500000,
  "is_deleted": false
}

PUT /bool_nested_demo/_doc/p-2
{
  "product_id": "p-2",
  "title": "Wireless Headphones",
  "description": "Noise cancelling audio for travel",
  "tags": ["wireless", "travel"],
  "status": "active",
  "category": "headphones",
  "brand": "sound-lab",
  "featured": false,
  "price_vnd": 1800000,
  "is_deleted": false
}

PUT /bool_nested_demo/_doc/p-3
{
  "product_id": "p-3",
  "title": "Wired Studio Headphones",
  "description": "Professional monitoring headphones",
  "tags": ["studio", "wired"],
  "status": "active",
  "category": "headphones",
  "brand": "acme-audio",
  "featured": true,
  "price_vnd": 2200000,
  "is_deleted": false
}

PUT /bool_nested_demo/_doc/p-4
{
  "product_id": "p-4",
  "title": "Wireless Speaker",
  "description": "Portable bluetooth audio",
  "tags": ["wireless", "bluetooth"],
  "status": "inactive",
  "category": "speakers",
  "brand": "acme-audio",
  "featured": true,
  "price_vnd": 1200000,
  "is_deleted": false
}

PUT /bool_nested_demo/_doc/p-5
{
  "product_id": "p-5",
  "title": "Noise Cancelling Headphones",
  "description": "Wireless audio for commuting",
  "tags": ["noise-cancelling", "travel"],
  "status": "active",
  "category": "headphones",
  "brand": "sound-lab",
  "featured": false,
  "price_vnd": 3200000,
  "is_deleted": true
}

POST /bool_nested_demo/_refresh
```

Mục tiêu của lab: tìm sản phẩm headphones đang active, chưa bị xóa, giá tối đa 3.000.000 VND, khớp ít nhất hai trong ba nhánh title/description/tags; đồng thời ưu tiên brand acme-audio và sản phẩm featured.

### 9.1. Query hoàn chỉnh

```http
GET /bool_nested_demo/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        { "term": { "category": "headphones" } },
        { "range": { "price_vnd": { "lte": 3000000 } } }
      ],
      "must": [
        {
          "bool": {
            "should": [
              {
                "match": {
                  "title": {
                    "query": "wireless noise cancelling",
                    "operator": "or"
                  }
                }
              },
              {
                "match": {
                  "description": {
                    "query": "wireless noise cancelling",
                    "operator": "or"
                  }
                }
              },
              {
                "terms": {
                  "tags": [
                    "wireless",
                    "noise-cancelling",
                    "travel"
                  ]
                }
              }
            ],
            "minimum_should_match": 2
          }
        }
      ],
      "should": [
        {
          "term": {
            "brand": {
              "value": "acme-audio",
              "boost": 2
            }
          }
        },
        {
          "term": {
            "featured": {
              "value": true,
              "boost": 1.5
            }
          }
        }
      ],
      "must_not": [
        { "term": { "is_deleted": true } }
      ]
    }
  }
}
```

Đọc từng cấp:

| Vị trí | Điều kiện | Ý nghĩa |
|---|---|---|
| Bool ngoài filter | status, category, price | Tất cả phải đúng, không cộng score |
| Bool con trong must | 3 nhánh title, description, tags | Nhóm này là điều kiện bắt buộc |
| Bool con minimum_should_match: 2 | Ít nhất 2 trong 3 nhánh | Không thể chỉ khớp một nhánh |
| Bool ngoài should | brand và featured | Chỉ tăng score, không bắt buộc |
| Bool ngoài must_not | is_deleted = true | Loại document đã xóa mềm |

Với dữ liệu mẫu, p-1 khớp nhánh title và tags, còn description không chứa hai từ tìm kiếm; p-2 có thể khớp cả ba nhánh. p-3 không chứa wireless hoặc noise-cancelling trong title, description hay tags nên không đạt ngưỡng 2. p-4 bị loại bởi status/category; p-5 bị loại bởi giá và is_deleted. Kết quả cụ thể phải được xác nhận bằng query trên cluster, không suy ra chỉ từ mô tả.

### 9.2. Thử thay ngưỡng từ 2 xuống 1

Đổi minimum_should_match của Bool con thành 1. Tập kết quả có thể rộng hơn vì chỉ cần một nhánh khớp. Nếu đổi thành 3, document phải khớp cả ba nhánh. Thử các giá trị này để hiểu ngưỡng tác động đến recall/precision như thế nào.

### 9.3. Thử đặt ngưỡng sai ở Bool ngoài

Nếu xóa Bool con và đưa ba nhánh tìm kiếm lên Bool ngoài, trong khi Bool ngoài vẫn có filter, mặc định should sẽ là 0. Ngay cả khi đặt minimum_should_match: 1 ở Bool ngoài, các nhánh brand/featured nếu cùng cấp cũng sẽ bị tính chung vào ngưỡng. Điều này có thể khiến sản phẩm không khớp từ khóa nhưng featured vẫn vượt qua điều kiện OR. Lồng nhóm tìm kiếm thành Bool con trong must giúp tách **điều kiện tìm kiếm** khỏi **tín hiệu boost**.

## 10. Lồng nhiều cấp và xác định đúng scope

Một query có thể có nhiều tầng:

```json
{
  "bool": {
    "filter": [
      { "term": { "tenant_id": "tenant-1" } }
    ],
    "must": [
      {
        "bool": {
          "should": [
            { "match": { "title": "camera" } },
            {
              "bool": {
                "should": [
                  { "match": { "description": "camera" } },
                  { "term": { "tags": "camera" } }
                ],
                "minimum_should_match": 1
              }
            }
          ],
          "minimum_should_match": 1
        }
      }
    ]
  }
}
```

Ở đây có ba Bool query:

1. Bool ngoài: filter tenant và must một Bool con.
2. Bool ở trong must: ít nhất một trong title hoặc Bool lồng tiếp phải khớp.
3. Bool sâu hơn: ít nhất một trong description hoặc tags phải khớp.

Mỗi minimum_should_match chỉ kiểm soát các should trực tiếp trong Bool chứa nó. Ngưỡng ở tầng 3 không đếm nhánh title ở tầng 2; ngưỡng ở tầng 2 cũng không đếm các should ở tầng 3 như những clause trực tiếp.

### 10.1. Có thể dùng must_not trong Bool con

Ví dụ yêu cầu ít nhất một trong hai loại nội dung, nhưng loại trừ tài liệu có tag bị cấm:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "bool": {
            "should": [
              { "match": { "title": "camera" } },
              { "match": { "description": "camera" } }
            ],
            "minimum_should_match": 1,
            "must_not": [
              { "term": { "tags": "blocked" } }
            ]
          }
        }
      ]
    }
  }
}
```

Bool con có should và must_not nhưng không có must/filter, nên mặc định should là 1; ở đây khai báo tường minh để dễ đọc. Document phải khớp ít nhất một nhánh camera và không được có tag blocked.

### 10.2. Tránh lồng Bool không cần thiết

Lồng Bool giúp thể hiện nhóm logic, nhưng không nên tạo tầng sâu chỉ để bọc mỗi một query đơn giản nếu không có ranh giới điều kiện cần thiết. Query quá phức tạp khó bảo trì và có thể làm tăng chi phí rewrite/debug. Chỉ tạo Bool con khi cần:

- Tách nhóm OR thành một điều kiện bắt buộc.
- Áp dụng một minimum_should_match riêng.
- Gom các filter hoặc exclusion có chung ý nghĩa.
- Tách tín hiệu ranking tùy chọn khỏi điều kiện match.

## 11. minimum_should_match với phần trăm và biểu thức điều kiện

Khi ứng dụng tạo danh sách should có số lượng biến đổi, ngưỡng cố định có thể quá chặt hoặc quá lỏng. Phần trăm và biểu thức điều kiện giúp đặt chính sách theo kích thước nhóm.

### 11.1. Số nguyên và số nguyên âm

Với 6 should clause:

| Giá trị | Diễn giải | Số clause tối thiểu phải khớp |
|---|---|---:|
| 1 | Ít nhất một clause | 1 |
| 3 | Ít nhất ba clause | 3 |
| -1 | Cho phép một clause không khớp | 5 |
| -2 | Cho phép hai clause không khớp | 4 |

### 11.2. Phần trăm dương và âm

Với 5 should clause:

- 75%: yêu cầu floor(5 × 0.75) = 3 clause khớp.
- -25%: cho phép floor(5 × 0.25) = 1 clause không khớp, nên cần 4 clause khớp.

Khi số clause thay đổi, hai kiểu phần trăm có thể khác nhau do quy tắc làm tròn. Hãy test tại số lượng nhỏ, số lẻ và các mốc ngưỡng thực tế.

### 11.3. Conditional minimum

Ví dụ:

```json
{
  "bool": {
    "should": [
      { "term": { "tags": "a" } },
      { "term": { "tags": "b" } },
      { "term": { "tags": "c" } },
      { "term": { "tags": "d" } },
      { "term": { "tags": "e" } },
      { "term": { "tags": "f" } },
      { "term": { "tags": "g" } },
      { "term": { "tags": "h" } },
      { "term": { "tags": "i" } },
      { "term": { "tags": "j" } }
    ],
    "minimum_should_match": "2<-25% 9<-3"
  }
}
```

Diễn giải biểu thức 2<-25% 9<-3:

- Nếu có tối đa 2 clause should: yêu cầu tất cả phải khớp.
- Nếu có từ 3 đến 9 clause: cho phép 25% clause không khớp.
- Nếu có hơn 9 clause: cho phép tối đa 3 clause không khớp.

Biểu thức điều kiện hữu ích khi ứng dụng tạo số nhánh thay đổi theo query. Cần test tại các biên: 2, 3, 9 và 10 clause để xác nhận hành vi mong muốn.

## 12. Phân biệt Bool should với OR trong query khác

Không phải mọi cấu trúc có nhiều lựa chọn đều cần Bool should.

| Nhu cầu | Query thường phù hợp |
|---|---|
| Một field có nhiều giá trị keyword được chấp nhận | terms |
| Một trong nhiều truy vấn full-text | bool.should |
| Một query nhiều field với chiến lược kết hợp score | multi_match |
| Điều kiện loại trừ | must_not |
| Điều kiện chính xác không cần score | filter |
| Nhiều term trong một văn bản phải đạt ngưỡng | match với operator/minimum_should_match |
| Kiểm tra nhiều giá trị số/ngày | range hoặc các query phù hợp |

Ví dụ terms:

```http
GET /products/_search
{
  "query": {
    "terms": {
      "category": [
        "headphones",
        "earbuds",
        "speakers"
      ]
    }
  }
}
```

Query trên tìm document có category bằng một trong các giá trị. Nếu cần mỗi lựa chọn có boost khác nhau hoặc kết hợp full-text và exact query, Bool should linh hoạt hơn.

## 13. Scoring: must, should và filter đóng góp thế nào?

Trong Bool query:

- Điểm của các truy vấn con trong must và những should khớp có thể được cộng vào score của document.
- filter và must_not không đóng góp score.
- minimum_should_match quyết định điều kiện số lượng nhánh should cần khớp; nó không tự tạo boost.

Ví dụ:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "wireless headphones" } }
      ],
      "should": [
        { "term": { "brand": { "value": "acme-audio", "boost": 2 } } },
        { "term": { "featured": { "value": true, "boost": 1.5 } } }
      ],
      "filter": [
        { "term": { "status": "active" } }
      ],
      "minimum_should_match": 0
    }
  }
}
```

Document phải khớp title và status active. Brand/featured chỉ làm tăng score. Nếu đổi minimum_should_match của Bool ngoài thành 1, document phải khớp ít nhất một trong hai tín hiệu boost; đây là thay đổi **điều kiện đủ**, không chỉ là thay đổi ranking.

### 13.1. Dùng constant_score khi muốn điều kiện không tạo ranking theo term

Trong một số trường hợp, muốn một điều kiện tham gia theo điểm cố định có thể dùng constant_score, nhưng thường các thuộc tính lọc nghiệp vụ vẫn nên nằm trong filter context. Không cần bọc mọi filter bằng constant_score; chỉ sử dụng khi semantics ranking thực sự yêu cầu.

### 13.2. Không dùng should làm ranh giới bảo mật

Điều kiện tenant, quyền truy cập và visibility bắt buộc cần đặt trong filter/must_not ở server-side theo danh tính đã xác thực. Nếu đưa điều kiện bảo mật vào should của một Bool có filter/must khác, mặc định nó có thể trở thành tùy chọn và làm lộ document. minimum_should_match phục vụ logic truy vấn, không thay thế authorization layer.

## 14. Validate và giải thích query

Khi một query lồng nhau không trả kết quả như mong muốn, hãy kiểm tra cú pháp, phạm vi clause và lý do một document không match.

### 14.1. Validate API

```http
POST /bool_nested_demo/_validate/query?explain=true
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "must": [
        {
          "bool": {
            "should": [
              { "match": { "title": "wireless" } },
              { "match": { "description": "wireless" } }
            ],
            "minimum_should_match": 1
          }
        }
      ]
    }
  }
}
```

Validate API giúp kiểm tra query có hợp lệ và hiển thị cách query được diễn giải/rewrite. Nó không chứng minh dữ liệu production đúng hoặc relevance đạt yêu cầu.

### 14.2. Explain API

```http
GET /bool_nested_demo/_explain/p-1
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "must": [
        {
          "bool": {
            "should": [
              { "match": { "title": "wireless" } },
              { "match": { "description": "wireless" } },
              { "term": { "tags": "wireless" } }
            ],
            "minimum_should_match": 2
          }
        }
      ]
    }
  }
}
```

Explain cho biết document có match hay không và các thành phần score. Nếu document không match, xem phần giải thích thất bại để xác định filter, must hay ngưỡng should là nguyên nhân. Với document không tồn tại, API sẽ trả thông tin không tìm thấy thay vì phân tích scoring.

### 14.3. Profile API

```http
GET /bool_nested_demo/_search
{
  "profile": true,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "must": [
        {
          "bool": {
            "should": [
              { "match": { "title": "wireless" } },
              { "match": { "description": "wireless" } },
              { "term": { "tags": "wireless" } }
            ],
            "minimum_should_match": 2
          }
        }
      ]
    }
  }
}
```

Profile cho biết các thành phần thực thi theo shard và thời gian tương ứng. Công cụ này có overhead; chỉ dùng có mục đích trong dev/test hoặc khi chẩn đoán, không bật tràn lan cho mọi request production.

## 15. Hiệu năng và khả năng bảo trì

Bool query lồng nhau là công cụ biểu đạt logic, nhưng cần giữ cây query có cấu trúc hợp lý.

| Yếu tố | Ảnh hưởng | Gợi ý |
|---|---|---|
| Nhiều should clause | Nhiều nhánh cần rewrite và đánh giá | Giới hạn field/nhánh theo use case |
| Bool lồng sâu | Khó đọc, khó giải thích lỗi | Chỉ tạo cấp mới khi cần scope logic riêng |
| Full-text trong nhiều field | Tăng công việc scoring | Chọn field và boost có chủ đích |
| Filter cardinality thấp/cao | Cache và hiệu quả phụ thuộc dữ liệu/tần suất | Đo thực tế, không mặc định mọi filter đều cache |
| minimum_should_match cao | Precision có thể tăng, recall có thể giảm | Đánh giá trên tập query đại diện |
| minimum_should_match thấp | Kết quả rộng hơn, có thể tăng noise | Dùng phrase/boost/filter bổ sung khi cần |
| Wildcard hoặc query builder động | Có thể sinh nhiều clause bất ngờ | Kiểm soát số nhánh và input |
| Tenant/security filters | Sai vị trí có thể tạo lỗi bảo mật | Bắt buộc áp dụng ở server-side |

### 15.1. Tránh tạo query động không giới hạn

Nếu ứng dụng tạo một should clause cho mỗi từ, tag, field hoặc biến thể do client gửi lên, một query có thể tăng lên hàng trăm/hàng nghìn clause. Hãy:

- Giới hạn độ dài input, số token và số field.
- Chuẩn hóa query builder để không tạo clause trùng lặp.
- Dùng terms khi nhu cầu chỉ là một field nhận một trong nhiều giá trị.
- Chọn minimum_should_match theo kích thước nhóm và ý nghĩa nghiệp vụ.
- Theo dõi query latency, rejected requests và profile trên corpus thực.

### 15.2. Đừng nhầm số should với số từ

Một Bool có 3 should clause, mỗi clause là một match chứa 5 từ, thì Bool minimum_should_match: 2 yêu cầu **2 trong 3 clause match**. Nó không yêu cầu 2 trong 15 từ. Muốn giới hạn số từ của một match, đặt minimum_should_match bên trong chính Match query.

## 16. Những lỗi thường gặp

**Lỗi 1 — Nghĩ should luôn bắt buộc.** Khi Bool có must hoặc filter, should mặc định là tùy chọn. Nếu cần OR bắt buộc, đặt ngưỡng hoặc lồng nhóm should.

**Lỗi 2 — Đặt minimum_should_match ở sai cấp.** Tham số chỉ đếm should trực tiếp của Bool đang chứa nó. Bool cha không đếm should bên trong Bool con.

**Lỗi 3 — Cho rằng ngưỡng của cha áp dụng xuống con.** Mỗi Bool có scope độc lập; hãy đặt ngưỡng tại từng nhóm cần điều kiện riêng.

**Lỗi 4 — Đặt boost và điều kiện tìm kiếm cùng một nhóm should.** Nếu outer Bool có filter, boost branch có thể làm thỏa ngưỡng OR dù nội dung không khớp. Tách nhóm tìm kiếm thành Bool con trong must.

**Lỗi 5 — Nhầm Bool MSM với Match MSM.** Một cái đếm query clause; cái kia xét term sau phân tích của query văn bản.

**Lỗi 6 — Dùng phần trăm mà không tính quy tắc làm tròn.** 75% và -25% khác nhau ở một số số lượng clause; kiểm tra tại biên.

**Lỗi 7 — Dùng Bool chỉ có should để biểu đạt match-all kèm boost.** Nhóm should-only được dùng như một truy vấn OR. Nếu mục tiêu là trả mọi document rồi chỉ cộng điểm cho những document khớp tín hiệu tùy chọn, hãy đặt match_all trong must và đặt should ở cùng Bool với minimum_should_match: 0.

**Lỗi 8 — Dùng must cho mọi điều kiện.** Điều kiện chính xác như status/category/tenant thường nên nằm trong filter context để không làm méo relevance.

**Lỗi 9 — Dùng should để kiểm soát quyền.** Nhánh should có thể tùy chọn; quyền truy cập phải là điều kiện bắt buộc được server áp dụng.

**Lỗi 10 — Lồng Bool quá sâu.** Cây query khó hiểu và khó bảo trì; tạo cấp mới chỉ khi cần một scope logic độc lập.

**Lỗi 11 — Cho rằng must_not làm query phải có should.** Quy tắc mặc định cần xét must/filter; đừng suy từ sự hiện diện của must_not. Nếu cần điều kiện rõ ràng, khai báo minimum_should_match.

**Lỗi 12 — Chỉ xem query trả 0 hits rồi đổi ngưỡng.** Kiểm tra mapping, analyzer, filter, must, nested path và Explain API trước khi nới điều kiện.

## 17. Ví dụ ứng dụng và tích hợp

### 17.1. Tìm kiếm bài viết có nhiều tín hiệu

Yêu cầu:

- Phải là bài đã publish.
- Phải thuộc tenant hiện tại.
- Phải khớp ít nhất một trong title, summary hoặc body.
- Nếu tag khớp hoặc tác giả được ưu tiên thì tăng điểm.
- Loại bài bị ẩn.

```http
GET /articles/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-1" } },
        { "term": { "status": "published" } }
      ],
      "must": [
        {
          "bool": {
            "should": [
              { "match": { "title": "elasticsearch bool query" } },
              { "match": { "summary": "elasticsearch bool query" } },
              { "match": { "body": "elasticsearch bool query" } }
            ],
            "minimum_should_match": 1
          }
        }
      ],
      "should": [
        { "term": { "tags": { "value": "elasticsearch", "boost": 2 } } },
        { "term": { "author_id": { "value": "author-1", "boost": 1.5 } } }
      ],
      "must_not": [
        { "term": { "is_hidden": true } }
      ]
    }
  }
}
```

Đây là cấu trúc thường gặp trong ứng dụng tìm kiếm: tenant/status bắt buộc, nội dung phải khớp, tag/tác giả chỉ tăng điểm. Tenant filter phải được dựng từ thông tin xác thực ở server, không nhận trực tiếp giá trị tùy ý từ client.

### 17.2. Elasticsearch Java API Client

Ví dụ builder minh họa cho Java API Client 8.x:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class ProductSearchService {
    private final ElasticsearchClient client;

    public ProductSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> search(String text)
            throws IOException {
        return client.search(s -> s
                .index("bool_nested_demo")
                .size(20)
                .query(q -> q.bool(outer -> outer
                    .filter(f -> f.term(t -> t
                        .field("status")
                        .value(FieldValue.of("active"))))
                    .must(m -> m.bool(inner -> inner
                        .should(sh -> sh.match(mt -> mt
                            .field("title")
                            .query(text)))
                        .should(sh -> sh.match(mt -> mt
                            .field("description")
                            .query(text)))
                        .minimumShouldMatch("1")))
                    .should(sh -> sh.term(t -> t
                        .field("featured")
                        .value(FieldValue.of(true))
                        .boost(1.5f)))
                )),
                ProductDocument.class);
    }
}
```

ProductDocument là DTO do ứng dụng định nghĩa. Ví dụ minh họa điểm quan trọng: Bool ngoài có filter/must và should boost tùy chọn; Bool trong must chỉ có should nên đặt minimumShouldMatch("1"). Tên builder và kiểu dữ liệu cần đối chiếu với phiên bản Java API Client cụ thể trong dự án.

Với Spring Data Elasticsearch, có thể dựng query bằng native query/builder phù hợp phiên bản để giữ cấu trúc Bool lồng nhau. Không nên xây một chuỗi JSON bằng nối chuỗi thủ công từ đầu vào không tin cậy.

## 18. Bài tập thực hành

### Bài 1 — Quan sát mặc định của should

Tạo hai document: một document có title khớp query, một document chỉ thỏa filter status. Chạy Bool chỉ có should, rồi thêm filter và chạy lại.

**Kết quả mong đợi:** nhận ra Bool chỉ có should mặc định cần ít nhất một nhánh, còn khi có filter thì should mặc định trở thành tùy chọn.

### Bài 2 — Sửa query sai scope

Đặt title, description, tags và featured trong cùng should của Bool ngoài có filter. Quan sát document không khớp nội dung nhưng featured=true vẫn có thể được trả. Sau đó lồng ba nhánh nội dung vào Bool con trong must.

**Kết quả mong đợi:** tách nhóm OR bắt buộc khỏi nhóm boost.

### Bài 3 — Thử ngưỡng 1, 2 và 3

Dùng index bool_nested_demo, chạy query với minimum_should_match của Bool con lần lượt là 1, 2, 3. Ghi lại ID và giải thích document nào bị loại.

**Kết quả mong đợi:** hiểu tác động lên recall/precision.

### Bài 4 — So sánh số nguyên âm và phần trăm

Tạo Bool có 5 should clause. So sánh 75%, -25%, -1 và -2. Tính số nhánh cần khớp trước khi chạy.

**Kết quả mong đợi:** giải thích khác biệt do quy tắc làm tròn và cách diễn đạt “được phép thiếu”.

### Bài 5 — Conditional expression ở biên

Dùng 2<-25% 9<-3 với 2, 3, 9 và 10 should clause. Ghi số clause tối thiểu phải khớp trong mỗi trường hợp.

**Kết quả mong đợi:** hiểu cách biểu thức chuyển chính sách khi nhóm clause tăng.

### Bài 6 — Bool MSM và Match MSM

Tạo Bool có ba should clause, trong đó một clause là match query nhiều từ. Đặt minimum_should_match ở Bool và ở Match. Thay từng ngưỡng và ghi sự khác nhau.

**Kết quả mong đợi:** phân biệt đếm clause với đếm term sau analysis.

### Bài 7 — Explain và Profile

Dùng _explain cho một document không khớp và một document khớp; dùng Profile API để quan sát các nhánh. Xác định điều kiện filter, nhóm must hoặc ngưỡng should gây ra kết quả.

**Kết quả mong đợi:** chẩn đoán dựa trên bằng chứng thay vì thay đổi ngưỡng ngẫu nhiên.

### Bài 8 — Viết query builder

Trong Java hoặc Spring Data Elasticsearch, tạo query gồm tenant/status filter, Bool con tìm kiếm title/description/tags với MSM=1 và should boost cho featured/brand. Thêm test cho document không khớp text.

**Kết quả mong đợi:** đảm bảo document không khớp nhóm text không thể lọt chỉ nhờ nhánh boost.

## 19. Câu hỏi tự kiểm tra

1. Bốn clause của Bool query khác nhau thế nào?
2. Khi nào should mặc định bắt buộc ít nhất một nhánh?
3. Vì sao Bool có filter và should có thể trả document không khớp bất kỳ should nào?
4. minimum_should_match ở Bool đếm những thành phần nào?
5. Bool con có kế thừa ngưỡng từ Bool cha không?
6. Vì sao nhóm text OR bắt buộc nên được lồng trong Bool con đặt ở must?
7. minimum_should_match: 0 có ý nghĩa gì khi Bool chỉ có should?
8. Số nguyên dương và số nguyên âm khác nhau ra sao?
9. 75% và -25% khác nhau ở trường hợp 5 clause như thế nào?
10. Biểu thức 2<-25% 9<-3 được diễn giải ra sao?
11. minimum_should_match của Match query đếm gì?
12. Có thể dùng Bool MSM và Match MSM trong cùng một query không?
13. must và filter khác nhau thế nào về scoring?
14. should có thể vừa là điều kiện OR vừa là tín hiệu boost không?
15. Vì sao không nên đặt điều kiện tenant/authorization vào should?
16. Một should clause chứa Bool con có được tính là nhiều clause ở Bool cha không?
17. Khi nào cần thêm Bool query lồng nhau?
18. Explain API và Validate API trả lời hai câu hỏi khác nhau nào?
19. Vì sao minimum_should_match cao có thể tăng precision nhưng giảm recall?
20. Khi query không có kết quả, cần kiểm tra những gì trước khi nới ngưỡng?

## 20. Ghi nhớ

Bool query là một cây logic, không phải một danh sách điều kiện phẳng. must và filter yêu cầu document phải khớp; must có thể đóng góp score còn filter thì không. must_not loại document. should có thể là OR bắt buộc hoặc tín hiệu ranking tùy vào các clause cùng cấp và minimum_should_match.

Quy tắc quan trọng nhất: **mỗi Bool query có phạm vi should và ngưỡng riêng**. Nếu Bool có should nhưng không có must/filter, mặc định cần ít nhất một should; nếu có must/filter, should mặc định tùy chọn. Khi nhóm các nhánh tìm kiếm phải khớp ít nhất một, hãy lồng chúng vào Bool con trong must và đặt ngưỡng tại chính Bool con. Phân biệt rõ Bool MSM với Match MSM, rồi xác minh query bằng dữ liệu mẫu, Explain/Profile và bộ test nghiệp vụ trước khi đưa vào Java/Spring Data Elasticsearch.

# Match query, operator và minimum_should_match trong Elasticsearch

## 1. Mục tiêu và bối cảnh

Bài thuộc chương **Tìm kiếm toàn văn** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Elasticsearch lập chỉ mục document, phân tích văn bản bằng analyzer, tìm kiếm bằng Query DSL và xếp hạng kết quả theo relevance scoring. Trong ứng dụng Java/Spring Boot, ba thành phần thường quyết định hành vi của một truy vấn full-text là **`match` query**, **`operator`** và **`minimum_should_match`**.

Khi người dùng nhập “tai nghe bluetooth chống ồn”, hệ thống có thể trả tài liệu chỉ chứa một trong các từ, yêu cầu tất cả từ, hoặc yêu cầu một tỷ lệ từ nhất định phải xuất hiện. Những lựa chọn này ảnh hưởng trực tiếp đến recall, precision, số lượng hit và thứ tự kết quả.

Sau bài học, bạn có thể:

1. Giải thích cách `match` query phân tích chuỗi truy vấn bằng search analyzer của field.
2. Phân biệt `operator: or` và `operator: and`.
3. Thiết lập `minimum_should_match` bằng số nguyên, phần trăm, số âm và biểu thức điều kiện.
4. Phân biệt `minimum_should_match` của `match` query với cùng tham số trong `bool` query.
5. Hiểu tương tác giữa `must`, `filter`, `should`, scoring và điều kiện bắt buộc có kết quả.
6. Xử lý stopword, query không tạo token, fuzzy matching và dữ liệu sai kiểu.
7. Kiểm tra analyzer, giải thích query và đánh giá chất lượng tìm kiếm tiếng Việt.
8. Tích hợp Query DSL vào Elasticsearch Java API Client hoặc Spring Data Elasticsearch.

> **Nguyên tắc:** `operator` quyết định cách kết hợp các term được phân tích; `minimum_should_match` đặt ngưỡng tối thiểu cho các clause dạng tùy chọn. Hai tham số có liên quan nhưng không đồng nghĩa, và phải được kiểm tra cùng analyzer thực tế.

## 2. `match` query hoạt động như thế nào?

`match` là full-text query. Elasticsearch phân tích giá trị `query` bằng analyzer áp dụng cho field, rồi xây dựng truy vấn từ các token thu được. Nó phù hợp với field `text` như tên, mô tả, nội dung bài viết hoặc tiêu đề.

Ví dụ đơn giản:

```http
GET /catalog-search/_search
{
  "query": {
    "match": {
      "description": "tai nghe bluetooth"
    }
  }
}
```

Elasticsearch không mặc định so sánh nguyên chuỗi `"tai nghe bluetooth"` như một giá trị duy nhất. Nếu analyzer tạo các token `tai`, `nghe`, `bluetooth`, truy vấn sẽ được xây dựng dựa trên những term đó.

### 2.1. Luồng xử lý

```mermaid
flowchart TD
    A["Người dùng nhập: tai nghe bluetooth"] --> B["Match query"]
    B --> C["Search analyzer của field"]
    C --> D["Token: tai / nghe / bluetooth"]
    D --> E["Kết hợp theo operator"]
    E --> F["Áp dụng minimum_should_match"]
    F --> G["Tìm trong inverted index"]
    G --> H["Tính điểm và xếp hạng"]
    H --> I["Search hits"]
```

Các bước cần hiểu:

1. **Chọn field:** ví dụ `description`.
2. **Phân tích query:** dùng `search_analyzer` nếu field có khai báo; nếu không, mặc định thường dùng analyzer của field.
3. **Tạo query từ token:** `operator` quyết định logic OR hay AND giữa các term.
4. **Áp dụng ngưỡng:** `minimum_should_match` có thể yêu cầu một số clause tối thiểu phải khớp.
5. **Tìm kiếm và tính điểm:** những document thỏa điều kiện được chấm điểm theo similarity và các yếu tố liên quan.

Kết quả còn phụ thuộc mapping, tokenizer, token filter, synonym, stopword, dữ liệu đã index, shard statistics và các điều kiện khác của Query DSL.

### 2.2. `match` khác `term`

| Query | Có phân tích chuỗi truy vấn? | Trường hợp phù hợp |
|---|---|---|
| `match` | Có, theo analyzer của field hoặc analyzer override | Tìm kiếm toàn văn trên `text` |
| `match_phrase` | Có, đồng thời xét vị trí token | Tìm cụm từ hoặc cụm gần nhau |
| `term` | Không phân tích văn bản query theo full-text analyzer | So khớp chính xác term đã index, thường dùng với `keyword`, trạng thái, mã |
| `terms` | Không phân tích các giá trị thành full-text token | So khớp một trong nhiều giá trị chính xác |
| `range` | Không phải full-text analysis | Lọc số, ngày hoặc giá trị có thứ tự |

Ví dụ sai mục đích thường gặp:

```http
GET /catalog-search/_search
{
  "query": {
    "term": {
      "description": "tai nghe bluetooth"
    }
  }
}
```

Nếu `description` là `text`, chuỗi trên không được phân tích như một câu full-text. Thông thường nên dùng `match`. Nếu cần so khớp chính xác cả chuỗi, thiết kế thêm subfield `keyword` và dùng `term` trên field đó.

## 3. Chuẩn bị index thực hành

Ta xây dựng index sản phẩm có tên, mô tả, thương hiệu, danh mục, giá và trạng thái tồn kho. Ví dụ dùng analyzer cơ bản để tập trung vào logic query; đây không phải một analyzer tiếng Việt chuyên dụng.

### 3.1. Tạo mapping

```http
PUT /catalog-search-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "catalog_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "analyzer": "catalog_text",
        "search_analyzer": "catalog_text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "catalog_text",
        "search_analyzer": "catalog_text"
      },
      "brand": { "type": "keyword" },
      "category": { "type": "keyword" },
      "price_minor": { "type": "long" },
      "available": { "type": "boolean" }
    }
  }
}
```

`number_of_replicas: 0` chỉ để lab chạy thuận tiện trên một data node. Production cần chọn replica theo yêu cầu availability và capacity. Giá dùng `price_minor` là số nguyên theo đơn vị tiền nhỏ nhất đã thống nhất trong hợp đồng dữ liệu.

### 3.2. Nạp dữ liệu mẫu

```http
PUT /catalog-search-lab/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây có chống ồn chủ động và pin lâu",
  "brand": "Acme",
  "category": "audio",
  "price_minor": 1590000,
  "available": true
}
```

```http
PUT /catalog-search-lab/_doc/P002?refresh=wait_for
{
  "product_id": "P002",
  "name": "Tai nghe có dây",
  "description": "Tai nghe chụp tai dùng jack âm thanh",
  "brand": "SoundPro",
  "category": "audio",
  "price_minor": 490000,
  "available": true
}
```

```http
PUT /catalog-search-lab/_doc/P003?refresh=wait_for
{
  "product_id": "P003",
  "name": "Loa Bluetooth mini",
  "description": "Loa di động kết nối Bluetooth và pin sạc",
  "brand": "Acme",
  "category": "speaker",
  "price_minor": 790000,
  "available": true
}
```

```http
PUT /catalog-search-lab/_doc/P004?refresh=wait_for
{
  "product_id": "P004",
  "name": "Tai nghe Bluetooth thể thao",
  "description": "Tai nghe chống nước dành cho chạy bộ",
  "brand": "RunSound",
  "category": "audio",
  "price_minor": 1190000,
  "available": false
}
```

Dữ liệu đủ để minh họa truy vấn OR, AND, ngưỡng số term, filter và scoring. Nó quá nhỏ để dùng đánh giá hiệu năng hoặc relevance cho production.

### 3.3. Kiểm tra analyzer trước khi viết query

```http
POST /catalog-search-lab/_analyze
{
  "field": "description",
  "text": "Tai nghe Bluetooth chống ồn"
}
```

Quan sát `tokens`, `position` và `start_offset`/`end_offset`. Các ví dụ sau giả định analyzer tạo những term tương ứng với từ trong câu. Nếu analyzer tiếng Việt, synonym hoặc stopword làm thay đổi token, hãy tính lại số clause và điều chỉnh `minimum_should_match`.

## 4. `operator`: OR và AND

`operator` quyết định cách kết hợp các token được tạo ra từ chuỗi query.

- `or` là mặc định: một document có thể khớp nếu chứa ít nhất một term (trừ khi có `minimum_should_match` hoặc logic khác).
- `and`: document cần khớp tất cả term được phân tích thành các clause bắt buộc, theo cấu trúc query mà analyzer tạo ra.

### 4.1. `operator: or`

```http
GET /catalog-search-lab/_search
{
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth",
        "operator": "or"
      }
    }
  }
}
```

Với ba term `tai`, `nghe`, `bluetooth`, một document có thể được trả về nếu khớp một hoặc nhiều term. P001 có cả ba; P002 có `tai` và `nghe`; P003 có `bluetooth`; các document phù hợp sẽ được xếp hạng theo điểm.

OR thường tăng **recall**: dễ tìm được nhiều tài liệu có liên quan một phần. Đổi lại, kết quả có thể rộng và xuất hiện tài liệu chỉ khớp một từ phổ biến.

### 4.2. `operator: and`

```http
GET /catalog-search-lab/_search
{
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth",
        "operator": "and"
      }
    }
  }
}
```

Với các term độc lập như trong ví dụ, document cần khớp cả `tai`, `nghe` và `bluetooth`. P001 phù hợp; P002 thiếu Bluetooth và P003 thiếu tai/nghe nên không đạt điều kiện.

AND thường tăng **precision** và giảm số hit, nhưng có thể giảm recall khi người dùng gõ thiếu từ, tài liệu dùng cách diễn đạt khác hoặc analyzer tạo nhiều token hơn mong đợi.

### 4.3. So sánh nhanh

| Đặc điểm | `or` | `and` |
|---|---|---|
| Điều kiện khớp | Ít nhất một clause (mặc định) | Tất cả clause bắt buộc |
| Recall | Thường cao hơn | Thường thấp hơn |
| Precision | Có thể thấp hơn | Thường cao hơn nếu term có ý nghĩa |
| Truy vấn ngắn | Có thể trả nhiều kết quả | Dễ quá chặt khi thiếu một từ |
| Dùng khi | Search tự do, khám phá nội dung | Bộ lọc từ khóa chặt, truy vấn có chủ đích |
| Điều chỉnh | Kết hợp `minimum_should_match` | Thường không cần ngưỡng phần trăm bổ sung |

**Lưu ý:** AND không có nghĩa là các từ phải đứng cạnh nhau hoặc theo đúng thứ tự. Nếu cần cụm từ theo vị trí, dùng `match_phrase` hoặc query phù hợp với yêu cầu proximity.

### 4.4. `operator` không hiểu cú pháp Boolean người dùng tự gõ

Query:

```json
{
  "query": {
    "match": {
      "description": "tai AND nghe OR bluetooth"
    }
  }
}
```

không có nghĩa `match` sẽ diễn giải chuỗi thành biểu thức Boolean như parser của `query_string`. Các từ `AND`, `OR` có thể được analyzer xử lý như token văn bản. Nếu cần cấu trúc logic rõ ràng, xây dựng `bool` query hoặc dùng `query_string` khi chấp nhận cú pháp và rủi ro của nó.

## 5. `minimum_should_match`: đặt ngưỡng số term phải khớp

`minimum_should_match` cho phép yêu cầu một số lượng hoặc tỷ lệ tối thiểu các clause tùy chọn phải khớp. Nó đặc biệt hữu ích khi dùng `operator: or`: không muốn chỉ một từ chung chung cũng làm tài liệu được trả về, nhưng cũng không muốn yêu cầu tất cả term như AND.

Ví dụ:

```http
GET /catalog-search-lab/_search
{
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth chống ồn",
        "operator": "or",
        "minimum_should_match": 3
      }
    }
  }
}
```

Giả sử analyzer tạo bốn term tương ứng. Truy vấn yêu cầu ít nhất ba clause khớp. Một document chỉ chứa `bluetooth` không đạt ngưỡng, dù operator là OR.

`minimum_should_match` **không phải phần trăm relevance score**, cũng không có nghĩa “độ giống văn bản 75%”. Nó là ngưỡng số clause phải khớp.

### 5.1. Số nguyên dương

Giá trị `"3"` yêu cầu ít nhất ba clause khớp.

```json
{
  "match": {
    "description": {
      "query": "tai nghe bluetooth chống ồn",
      "operator": "or",
      "minimum_should_match": 3
    }
  }
}
```

Dùng số nguyên khi số term mong muốn tương đối ổn định. Nếu query có ít term hơn ngưỡng, điều kiện có thể trở nên quá chặt và không trả kết quả.

### 5.2. Số nguyên âm

Giá trị `"-2"` nghĩa là cho phép thiếu tối đa hai clause so với tổng số clause, tức yêu cầu tất cả trừ hai.

Ví dụ có 5 clause:

```text
Tổng clause:                  5
minimum_should_match:        -2
Số clause có thể thiếu:       2
Số clause tối thiểu cần khớp: 3
```

Dạng âm hữu ích khi số term biến động và muốn cho phép một lượng thiếu cố định.

### 5.3. Phần trăm dương

Giá trị `"75%"` yêu cầu 75% clause phải khớp. Với 4 clause, 75% tương ứng 3 clause. Với 5 clause, phép tính phần trăm dương làm tròn xuống theo số clause được yêu cầu, vì vậy 75% của 5 là 3.

```http
GET /catalog-search-lab/_search
{
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth chống ồn",
        "operator": "or",
        "minimum_should_match": "75%"
      }
    }
  }
}
```

Phần trăm giúp ngưỡng tăng theo độ dài query, nhưng phải đánh giá trên số token sau analyzer chứ không phải số từ nhìn thấy trong chuỗi gốc.

### 5.4. Phần trăm âm

Giá trị `"-25%"` cho phép thiếu 25% clause. Với 5 clause, có thể thiếu một clause (25% của 5 được làm tròn xuống thành 1), do đó cần 4 clause.

Ví dụ cấu hình trên một truy vấn:

```http
GET /catalog-search-lab/_search
{
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth chống ồn pin lâu",
        "operator": "or",
        "minimum_should_match": "-25%"
      }
    }
  }
}
```

Sự khác biệt giữa `"75%"` và `"-25%"` dễ thấy với 5 clause:

| Cấu hình | Số clause cần khớp | Số clause có thể thiếu |
|---|---:|---:|
| `"75%"` | 3 | 2 |
| `"-25%"` | 4 | 1 |

Với 4 clause, hai biểu thức này cùng yêu cầu 3 clause. Vì vậy, đừng cho rằng `75%` luôn tương đương `-25%`.

### 5.5. Biểu thức điều kiện

Có thể thay đổi ngưỡng tùy số clause. Ví dụ:

```json
{
  "minimum_should_match": "2<-25% 9<-3"
}
```

Cách đọc:

- Nếu có **2 clause trở xuống**, yêu cầu tất cả clause.
- Nếu có **3 đến 9 clause**, cho phép thiếu 25% clause.
- Nếu có **trên 9 clause**, cho phép thiếu 3 clause.

Một ví dụ khác:

```json
{
  "minimum_should_match": "3<90%"
}
```

Nếu có tối đa 3 clause, tất cả phải khớp. Nếu có hơn 3 clause, yêu cầu 90% clause.

Conditional expression phù hợp khi query có độ dài đa dạng: query ngắn cần chặt, query dài có thể bỏ qua một vài từ phụ.

### 5.6. Bảng tổng hợp cú pháp

| Giá trị | Ý nghĩa |
|---|---|
| `3` | Ít nhất 3 clause |
| `-2` | Tất cả trừ tối đa 2 clause |
| `"75%"` | Ít nhất 75% clause, làm tròn xuống |
| `"-25%"` | Cho phép thiếu 25% clause, làm tròn xuống số clause thiếu |
| `"2<-25% 9<-3"` | Điều kiện theo số clause |
| `"3<90%"` | Tất cả khi tối đa 3; từ 4 trở lên yêu cầu 90% |

Ngưỡng tính trên số clause được tạo ra sau phân tích và dựng query. Stopword có thể làm giảm số clause; synonym có thể làm query phức tạp hơn một term cho một clause. Vì vậy, cần xác nhận bằng `_analyze` và truy vấn thực tế.

## 6. Chọn giữa OR, AND và minimum_should_match

Một cách chọn thực dụng:

| Ý định người dùng | Cấu hình khởi đầu | Lý do |
|---|---|---|
| Khám phá rộng, chấp nhận kết quả liên quan một phần | `operator: or` | Tăng recall |
| Truy vấn có đủ từ khóa bắt buộc | `operator: and` | Mọi term đều cần thiết |
| Query dài, cho phép thiếu một vài từ | `operator: or` + `minimum_should_match` | Cân bằng recall/precision |
| Query ngắn cần khớp chặt | `operator: and` hoặc ngưỡng số nhỏ | Tránh kết quả quá rộng |
| Có điều kiện nghiệp vụ chính xác | `bool.filter` kết hợp full-text | Không dùng token để thay điều kiện cấu trúc |

### 6.1. Ví dụ chọn ngưỡng theo độ dài

Người dùng nhập một trong hai câu:

- `tai nghe bluetooth`
- `tai nghe bluetooth chống ồn pin lâu cho chạy bộ`

Nếu dùng `minimum_should_match: 3`, query ngắn cần cả ba clause, còn query dài cũng chỉ cần ba clause và có thể quá rộng. Nếu dùng `75%`, ngưỡng tự tăng theo số clause, nhưng với query dài vẫn có thể bỏ qua nhiều từ. Một biểu thức điều kiện có thể phù hợp hơn, nhưng phải kiểm thử trên dữ liệu và truy vấn thực.

Không có một công thức tối ưu cho mọi sản phẩm. Chọn ngưỡng bằng dữ liệu truy vấn thật, đánh giá relevance và theo dõi zero-result rate.

### 6.2. Kết hợp các field

`match` query áp dụng cho một field. Khi muốn tìm trên nhiều field, có thể dùng `multi_match` hoặc `bool` kết hợp nhiều `match` query.

Ví dụ ưu tiên title hơn description:

```http
GET /catalog-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "tai nghe bluetooth chống ồn",
      "fields": ["name^3", "description"],
      "type": "best_fields",
      "operator": "or",
      "minimum_should_match": "75%"
    }
  }
}
```

`name^3` tăng trọng số field name. `minimum_should_match` trong `multi_match` có thể được áp dụng theo từng field tùy `type` và cách query được dựng; đừng mặc định nó tương đương một ngưỡng trên hợp của tất cả field. Nếu cần semantics cụ thể, dùng `bool` với các `match` query riêng và kiểm tra kết quả.

## 7. Phân biệt `minimum_should_match` trong `match` và `bool`

Cùng tên tham số nhưng nó đếm các clause ở những cấp khác nhau.

- Trong `match`, ngưỡng được áp dụng cho các clause tùy chọn được tạo từ **token của query sau phân tích**.
- Trong `bool`, ngưỡng được áp dụng cho các **query con nằm trong mảng `should`**.

### 7.1. `bool` chỉ có `should`

```http
GET /catalog-search-lab/_search
{
  "query": {
    "bool": {
      "should": [
        { "match": { "name": "tai nghe" } },
        { "match": { "description": "bluetooth" } },
        { "term": { "brand": "Acme" } }
      ]
    }
  }
}
```

Khi bool query chỉ có `should` và không có `must` hoặc `filter`, mặc định cần khớp ít nhất một `should`. Có thể đặt rõ:

```json
{
  "minimum_should_match": 2
}
```

Điều đó yêu cầu ít nhất hai trong ba query con khớp.

### 7.2. Có `must` hoặc `filter`, `should` mặc định là tùy chọn

```http
GET /catalog-search-lab/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "description": "tai nghe" } }
      ],
      "filter": [
        { "term": { "category": "audio" } }
      ],
      "should": [
        { "term": { "brand": "Acme" } },
        { "match": { "name": "bluetooth" } }
      ]
    }
  }
}
```

Ở đây, vì có `must`/`filter`, các `should` mặc định chỉ ảnh hưởng điểm số, không nhất thiết phải khớp để document được trả về. Nếu muốn ít nhất một `should` phải khớp, đặt:

```json
{
  "minimum_should_match": 1
}
```

Đây là lỗi rất phổ biến: lập trình viên thêm `should` với kỳ vọng nó là điều kiện bắt buộc, nhưng bool query vẫn trả document chỉ thỏa `must` và `filter`.

### 7.3. Ví dụ hoàn chỉnh: bắt buộc text và category, thêm điều kiện phụ

```http
GET /catalog-search-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": {
              "query": "tai nghe bluetooth",
              "operator": "or",
              "minimum_should_match": "75%"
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
        { "match": { "name": { "query": "chống ồn", "boost": 3 } } },
        { "term": { "brand": "Acme" } }
      ],
      "minimum_should_match": 1
    }
  }
}
```

Trong ví dụ có hai cấp ngưỡng:

- `minimum_should_match: "75%"` bên trong `match` yêu cầu đủ token từ câu `tai nghe bluetooth` theo analyzer.
- `minimum_should_match: 1` của `bool` yêu cầu ít nhất một trong hai query con `should` khớp.

Điều kiện `filter` bắt buộc category, trạng thái và giá, nhưng không đóng góp điểm relevance. `must` và `should` có thể đóng góp điểm theo cấu hình query.

## 8. Analyzer ảnh hưởng đến số clause và ngữ nghĩa query

### 8.1. Search analyzer quyết định term

Field có thể khai báo `analyzer` và `search_analyzer` khác nhau. `match` mặc định dùng search analyzer nếu field có cấu hình, hoặc analyzer phù hợp theo mapping. Có thể override trong query:

```http
GET /catalog-search-lab/_search
{
  "query": {
    "match": {
      "description": {
        "query": "Tai Nghe Bluetooth",
        "analyzer": "standard",
        "operator": "and"
      }
    }
  }
}
```

Override chỉ thay cách phân tích query, không thay token đã được lưu trong index. Nếu term query mới không tương thích với term cũ, document vẫn có thể không khớp.

### 8.2. Stopword làm thay đổi số term

Giả sử analyzer loại bỏ các từ `và`, `của`, `là`. Query `tai nghe và bluetooth` có thể chỉ còn ba term. Khi đó `minimum_should_match: 3` nghĩa là cần cả ba term còn lại, không phải bốn từ người dùng đã gõ.

Có thể kiểm tra bằng `_analyze`:

```http
POST /catalog-search-lab/_analyze
{
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "tai nghe và bluetooth"
}
```

Ví dụ này chưa cấu hình stopword filter; muốn thử stopword, khai báo custom analyzer/filter trong settings của một index lab rồi gọi `_analyze` theo field/analyzer đó.

### 8.3. `zero_terms_query`

Nếu analyzer loại bỏ toàn bộ từ trong câu query, `match` có thể không còn term để tìm. Mặc định `zero_terms_query` là `"none"`: query không trả kết quả.

Có thể cấu hình:

```http
GET /catalog-search-lab/_search
{
  "query": {
    "match": {
      "description": {
        "query": "và của là",
        "zero_terms_query": "all"
      }
    }
  }
}
```

`"all"` biến trường hợp không còn term thành hành vi tương tự match-all. Cần rất thận trọng: một truy vấn chỉ gồm stopword có thể trả về toàn bộ document thỏa các điều kiện bên ngoài. Với phần lớn search box, `"none"` an toàn và dễ dự đoán hơn.

### 8.4. Synonym và token graph

Synonym có thể mở rộng một term thành nhiều lựa chọn hoặc nhiều token. Ví dụ người dùng nhập `laptop`, analyzer có thể mở rộng sang `máy tính xách tay`. Với synonym nhiều từ, analyzer hỗ trợ graph có thể tạo query phức tạp hơn một clause cho mỗi từ.

Vì thế:

- Không lấy số từ trong chuỗi query làm số clause chính xác.
- Kiểm tra `_analyze` với các ví dụ synonym một từ và nhiều từ.
- Kiểm tra phrase query và kết quả thực tế.
- Đánh giá xem `minimum_should_match` có làm truy vấn synonym trở nên quá chặt hay không.

## 9. Fuzziness, prefix và xử lý query đầu vào

`match` query hỗ trợ một số tùy chọn giúp xử lý lỗi gõ và đầu vào không hoàn hảo.

### 9.1. Fuzziness

Ví dụ:

```http
GET /catalog-search-lab/_search
{
  "query": {
    "match": {
      "name": {
        "query": "bluetooh",
        "fuzziness": "AUTO",
        "operator": "or"
      }
    }
  }
}
```

`fuzziness: "AUTO"` cho phép Elasticsearch xác định ngưỡng edit distance theo độ dài term. Có thể dùng giá trị cụ thể như `0`, `1`, `2` khi hiểu rõ trade-off.

Fuzzy matching có thể tăng recall cho typo nhưng tăng số term expansion và tạo false positive. Cần cân nhắc `prefix_length`, `max_expansions` và `fuzzy_transpositions`:

```json
{
  "fuzziness": "AUTO",
  "prefix_length": 1,
  "max_expansions": 50,
  "fuzzy_transpositions": true
}
```

Giới hạn expansion có thể giúp kiểm soát chi phí. Không bật fuzziness trên mọi field và mọi query một cách mặc định; tên riêng, mã sản phẩm và chuỗi ngắn thường cần chính sách riêng. Fuzziness cũng có các giới hạn khi analyzer tạo synonym hoặc nhiều token ở cùng vị trí; kiểm tra hành vi của phiên bản và analyzer cụ thể.

### 9.2. `lenient`

`lenient: true` có thể bỏ qua một số lỗi chuyển đổi định dạng, ví dụ query văn bản trên field numeric trong các ngữ cảnh được hỗ trợ. Điều này đôi khi hữu ích khi query nhiều field có kiểu khác nhau, nhưng có thể che lỗi hợp đồng dữ liệu và khiến query âm thầm không khớp.

Không dùng `lenient` để thay validation đầu vào. Nếu API nhận giá, số lượng hoặc ngày tháng, hãy parse và kiểm tra kiểu ở tầng ứng dụng.

### 9.3. Prefix/autocomplete không giống `minimum_should_match`

Nếu cần gợi ý khi người dùng mới gõ một phần từ, hãy thiết kế autocomplete bằng `search_as_you_type`, edge n-gram hoặc prefix query phù hợp. `minimum_should_match` không phải cơ chế autocomplete; nó chỉ thay đổi số clause phải khớp trong query được tạo ra.

## 10. Relevance scoring và tác động của ngưỡng

### 10.1. `minimum_should_match` quyết định điều kiện khớp, không đặt điểm

Hai document có thể cùng đạt ngưỡng nhưng điểm khác nhau do:

- Term hiếm có thể đóng góp nhiều điểm hơn term phổ biến.
- Term xuất hiện nhiều lần hoặc ở field được boost có thể thay đổi score.
- Độ dài field và thống kê term ảnh hưởng BM25.
- Query có `must`, `should`, `boost`, `dis_max` hoặc các query khác tạo thành biểu thức scoring khác nhau.

Ngưỡng chỉ quyết định document có đủ clause để được xem là khớp hay không. Sau đó, các query scoring vẫn ảnh hưởng thứ tự kết quả.

### 10.2. `filter` không tăng score

Ví dụ:

```http
GET /catalog-search-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": {
              "query": "tai nghe bluetooth",
              "minimum_should_match": "75%"
            }
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } }
      ]
    }
  }
}
```

`must` thực hiện full-text matching và đóng góp score. `filter` chỉ giới hạn document, không tính relevance score. Các điều kiện số/keyword nên được đặt trong filter nếu chỉ dùng để lọc.

### 10.3. Giải thích vì sao document khớp hoặc không khớp

Dùng `_explain` trên một ID cụ thể:

```http
GET /catalog-search-lab/_explain/P001
{
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth chống ồn",
        "operator": "or",
        "minimum_should_match": 3
      }
    }
  }
}
```

Response giải thích query có match document hay không và các thành phần score. Với document không đủ ngưỡng, phần explanation có thể cho thấy clause không thỏa. Hãy kết hợp với `_analyze` để xác định số term thực tế.

### 10.4. Profile query để điều tra hiệu năng

```http
GET /catalog-search-lab/_search
{
  "profile": true,
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth chống ồn",
        "operator": "or",
        "minimum_should_match": "75%"
      }
    }
  }
}
```

Profile cho thấy các pha xử lý query trên shard, hữu ích để điều tra query tốn thời gian. Profiling có overhead và không thay thế benchmark end-to-end. Đừng bật cho mọi request production chỉ để lấy số đo.

## 11. Kiểm tra query trước khi đưa vào ứng dụng

### 11.1. Validate Query API

```http
GET /catalog-search-lab/_validate/query?explain=true
{
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth",
        "operator": "and"
      }
    }
  }
}
```

API kiểm tra query có hợp lệ và có thể trả biểu diễn giải thích. Nó không chứng minh kết quả phù hợp với nghiệp vụ hoặc relevance tốt.

### 11.2. Kiểm tra query thực tế

```http
GET /catalog-search-lab/_search
{
  "track_total_hits": true,
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth chống ồn",
        "operator": "or",
        "minimum_should_match": "2<-25% 9<-3"
      }
    }
  },
  "highlight": {
    "fields": {
      "description": {}
    }
  },
  "size": 10
}
```

Kiểm tra các trường response:

- `hits.total.value` và `hits.total.relation`: tổng số hit hoặc cận dưới nếu không đếm chính xác toàn bộ.
- `hits.hits[]._id` và `_source`: document nào thực sự được trả về.
- `_score`: thứ tự relevance, không phải phần trăm tương đồng.
- `highlight`: đoạn văn bản được đánh dấu theo cấu hình highlighter.
- `timed_out` và `_shards.failed`: kết quả có đầy đủ không.
- `took`: thời gian xử lý phía Elasticsearch, chưa phải latency end-to-end từ trình duyệt/ứng dụng.

### 11.3. Kiểm tra với nhiều độ dài query

Không chỉ kiểm thử một chuỗi. Chuẩn bị nhóm query:

| Nhóm | Ví dụ | Điều cần quan sát |
|---|---|---|
| Một term | `bluetooth` | OR/AND gần như không khác nếu chỉ một clause |
| Hai term | `tai nghe` | Ngưỡng số và phần trăm |
| Ba term | `tai nghe bluetooth` | Khác biệt OR, AND và 75% |
| Query dài | `tai nghe bluetooth chống ồn pin lâu cho chạy bộ` | Conditional minimum |
| Có stopword | `tai nghe và loa` | Số clause sau analyzer |
| Có dấu/không dấu | `điện thoại` / `dien thoai` | Analyzer và chất lượng tiếng Việt |
| Typo | `bluetooh` | Fuzziness và false positive |
| Từ đa nghĩa | `ca` / `cá` | Nguy cơ bỏ dấu làm giảm precision |

## 12. Đánh giá chất lượng tìm kiếm

### 12.1. Precision và recall

- **Precision@k:** trong top-k kết quả, tỷ lệ document thực sự liên quan.
- **Recall@k:** tỷ lệ tài liệu liên quan đã biết được lấy vào top-k.
- **MRR:** vị trí của kết quả liên quan đầu tiên.
- **nDCG:** đánh giá chất lượng thứ tự khi có nhãn relevance theo nhiều mức.

OR thường đưa nhiều document vào tập ứng viên hơn, có thể tăng recall nhưng giảm precision. AND thường thu hẹp tập kết quả, có thể tăng precision nhưng làm mất tài liệu dùng cách diễn đạt khác. `minimum_should_match` cho phép điều chỉnh điểm cân bằng.

### 12.2. Gold set

Tạo tập query có nhãn, ví dụ:

| Query | Tài liệu liên quan | Tài liệu không liên quan |
|---|---|---|
| `tai nghe bluetooth` | P001, P004 | P003 nếu yêu cầu tai nghe |
| `tai nghe có dây` | P002 | P003 |
| `loa bluetooth` | P003 | P001, P002 |
| `chống ồn` | P001, P004 | P002 |
| `tai nghe thể thao` | P004 | P003 |

Nhãn chỉ là ví dụ theo dữ liệu lab. Hệ thống thật cần domain expert xác định mức độ liên quan và những trường hợp không được phép trả về.

### 12.3. So sánh cấu hình

Chạy cùng gold set với:

1. `operator: or`.
2. `operator: and`.
3. `operator: or` + `minimum_should_match: "75%"`.
4. `operator: or` + biểu thức điều kiện.
5. Kết hợp `bool.filter` và `bool.should`.

Ghi lại precision/recall, MRR/nDCG, zero-result rate, P95/P99 và số lượng query tốn tài nguyên. Không chọn cấu hình chỉ vì một query mẫu trả kết quả đẹp.

## 13. Tích hợp Java và Spring Boot

### 13.1. Elasticsearch Java API Client

Ví dụ dưới đây minh họa `match` query có `operator` và `minimum_should_match`. Tên class/package và method cần tương thích với phiên bản Elasticsearch Java API Client của dự án.

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch._types.query_dsl.Operator;

import java.io.IOException;

public class CatalogSearchService {
    private final ElasticsearchClient client;

    public CatalogSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> search(String userQuery)
            throws IOException {
        if (userQuery == null || userQuery.isBlank()) {
            throw new IllegalArgumentException("Query must not be blank");
        }

        return client.search(s -> s
            .index("catalog-search-read")
            .query(q -> q
                .match(m -> m
                    .field("description")
                    .query(userQuery)
                    .operator(Operator.Or)
                    .minimumShouldMatch("75%")
                )
            )
            .size(20),
            ProductDocument.class
        );
    }
}
```

Ở đây:

- Index được truy cập qua alias `catalog-search-read`.
- `Operator.Or` cho phép khớp một phần token.
- `minimumShouldMatch("75%")` tăng ngưỡng theo số clause sau analyzer.
- Validation đầu vào ở Java ngăn chuỗi rỗng/blank nếu sản phẩm không muốn truy vấn không có nội dung.
- Ứng dụng cần kiểm tra `timedOut`, shard failures và kết quả rỗng theo chính sách của mình.

Nếu muốn AND, dùng `Operator.And`. Nếu muốn ngưỡng có điều kiện, truyền chuỗi như `"2<-25% 9<-3"` sau khi đã kiểm thử với query thực.

### 13.2. Spring Data Elasticsearch

Với Spring Data Elasticsearch, có thể xây dựng query bằng `NativeQuery`/API query phù hợp phiên bản rồi gọi `ElasticsearchOperations`. Ví dụ cấu trúc ý tưởng:

```java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q
        .match(m -> m
            .field("description")
            .query("tai nghe bluetooth")
            .operator(Operator.Or)
            .minimumShouldMatch("75%")
        )
    )
    .withMaxResults(20)
    .build();

SearchHits<ProductDocument> hits =
    elasticsearchOperations.search(query, ProductDocument.class);
```

API builder và cách import có thể thay đổi giữa các phiên bản Spring Data Elasticsearch. Kiểm tra dependency thực tế trước khi sao chép ví dụ vào dự án.

### 13.3. Không ghép query bằng chuỗi người dùng

Tránh nối chuỗi người dùng trực tiếp vào JSON hoặc Query DSL text. Dùng builder API hoặc serializer để encode đúng kiểu, đồng thời giới hạn độ dài query, số lượng field, fuzzy expansion và quyền truy cập. Nếu sử dụng `query_string`, cần xử lý cú pháp đặc biệt và thông báo lỗi rõ ràng.

## 14. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ `match` so khớp nguyên câu | Query không có hành vi mong đợi | Kiểm tra analyzer bằng `_analyze` |
| Dùng `term` cho câu trên field `text` | Không phân tích query theo full-text | Dùng `match` hoặc subfield keyword đúng mục đích |
| Nghĩ `or` là phải khớp tất cả | Kết quả quá rộng | Dùng AND hoặc `minimum_should_match` |
| Dùng AND cho query người dùng nhập thiếu từ | Zero-result tăng | Thử OR + ngưỡng và đánh giá gold set |
| Đặt `minimum_should_match` theo số từ nhìn thấy | Ngưỡng không khớp số clause thật | Tính theo output analyzer và synonym |
| Nghĩ `75%` luôn bằng `-25%` | Sai ngưỡng với số clause lẻ | Kiểm tra phép làm tròn bằng ví dụ 5 clause |
| Nhầm `match.minimum_should_match` với `bool.minimum_should_match` | Query con bắt buộc/tùy chọn sai ý | Xác định tham số đang đếm token hay query con |
| Có `must` rồi thêm `should` và nghĩ should bắt buộc | Document không khớp should vẫn được trả về | Đặt bool-level `minimum_should_match` |
| Dùng `minimum_should_match` như phần trăm score | Diễn giải sai relevance | Hiểu đây là ngưỡng số clause |
| Bỏ qua stopword/zero terms | Query toàn stopword trả kết quả bất ngờ | Kiểm tra analyzer, cân nhắc `zero_terms_query` |
| Bật `zero_terms_query: all` tùy tiện | Có thể trả về quá nhiều document | Chỉ dùng khi nghiệp vụ chủ đích và có filter an toàn |
| Bật fuzziness cho mọi field | Tăng chi phí và false positive | Giới hạn theo field, term length và expansion |
| Dùng `lenient` để che lỗi input | Query sai kiểu bị bỏ qua âm thầm | Validate dữ liệu ở tầng API |
| Chỉ nhìn `took` một lần | Đánh giá hiệu năng thiếu tin cậy | Benchmark phân phối P50/P95/P99 |
| Không kiểm tra `_shards.failed` | Tin kết quả không đầy đủ | Xử lý timeout và shard failure |

## 15. Bài tập thực hành

### Bài 1 — Phân tích OR và AND

Với dữ liệu P001–P004 ở lab, chạy query `tai nghe bluetooth` bằng `operator: or` rồi `operator: and`.

- Document nào có thể khớp?
- Vì sao P003 có thể xuất hiện ở OR nhưng không đạt AND?
- Analyzer có thể thay đổi câu trả lời như thế nào?

### Bài 2 — Tính minimum_should_match

Một query sau analyzer tạo ra 5 clause độc lập. Tính số clause tối thiểu cho:

- `3`
- `-2`
- `75%`
- `-25%`
- `2<-25% 9<-3`

Giải thích tại sao `75%` và `-25%` khác nhau ở 5 clause.

### Bài 3 — Query có độ dài biến động

Thiết kế `minimum_should_match` cho các query từ 1 đến 15 term. So sánh `"75%"`, `"-25%"` và `"2<-25% 9<-3"`. Nêu nhóm query nào có nguy cơ quá chặt hoặc quá rộng.

### Bài 4 — Phân biệt hai cấp minimum_should_match

Viết một query có:

- Một `match` query với 4 term và `minimum_should_match: "75%"`.
- Một `bool.should` gồm 3 query con và `minimum_should_match: 2`.

Giải thích ngưỡng bên trong match đếm gì và ngưỡng bên ngoài bool đếm gì.

### Bài 5 — Sửa lỗi bool.should

Một truy vấn có `must` để tìm text, `filter` để giới hạn category và hai clause `should` để ưu tiên brand/tên sản phẩm. Người viết mong muốn ít nhất một `should` phải khớp nhưng không khai báo ngưỡng.

- Điều gì xảy ra theo mặc định?
- Thêm tham số nào ở bool query?
- Nếu chỉ muốn `should` tăng điểm, cần thay đổi gì?

### Bài 6 — Stopword và zero terms

Tạo analyzer loại bỏ các từ `và`, `của`, `là`. Chạy `_analyze` với query `và của là`, sau đó thử `zero_terms_query: none` và `all`.

Giải thích rủi ro khi chọn `all` cho search box công khai.

### Bài 7 — Đánh giá chất lượng

Tạo gold set 30 truy vấn cho catalog sản phẩm. So sánh OR, AND và OR + `minimum_should_match`. Tính Precision@10, Recall@10, zero-result rate và đo P95. Đề xuất cấu hình theo nhóm query, không nhất thiết dùng một ngưỡng duy nhất cho tất cả.

### Bài 8 — Tích hợp Java/Spring

Viết một search service dùng Java API Client hoặc Spring Data Elasticsearch. Service phải:

- Validate query rỗng và giới hạn độ dài.
- Chọn `operator` và `minimum_should_match` từ cấu hình.
- Dùng filter cho category/available/price.
- Xử lý timeout và shard failures.
- Có test tích hợp với các query có dấu, không dấu, query ngắn và query dài.

## 16. Kiến thức cần ghi nhớ

- **`match`** phân tích chuỗi query bằng search analyzer của field rồi tìm các term đã được lập chỉ mục.
- **`operator: or`** thường tăng recall; **`operator: and`** yêu cầu các clause được kết hợp theo AND và thường chặt hơn.
- **`minimum_should_match`** đặt số/tỷ lệ clause tùy chọn tối thiểu cần khớp; có dạng số nguyên, số âm, phần trăm và conditional expression.
- **`match.minimum_should_match`** đếm clause tạo từ token; **`bool.minimum_should_match`** đếm query con trong `should`.
- Trong bool query có `must` hoặc `filter`, `should` mặc định thường là tùy chọn; nếu phải khớp, hãy đặt bool-level minimum.
- Analyzer, stopword và synonym quyết định số clause thực tế. Kiểm tra `_analyze` trước khi suy luận từ số từ trong chuỗi.
- Ngưỡng khớp không phải phần trăm relevance score. Scoring vẫn phụ thuộc BM25, boost, field và thống kê.
- Chọn cấu hình bằng gold set, precision/recall, zero-result rate và latency thay vì một vài truy vấn minh họa.

Trong ứng dụng Elasticsearch Java/Spring Data, hãy xem `match`, `operator` và `minimum_should_match` là một phần của **hợp đồng tìm kiếm**. Khi analyzer hoặc cách người dùng nhập query thay đổi, hãy kiểm thử lại token, logic khớp, thứ tự kết quả và hiệu năng trước khi triển khai.

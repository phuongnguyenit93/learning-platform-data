# Bool query với must, filter, should và must_not

## Mục tiêu bài học

Trong chương **Truy vấn kết hợp** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, một truy vấn thực tế thường cần phối hợp nhiều điều kiện: có từ khóa phù hợp, thuộc danh mục được chọn, thỏa giới hạn giá, ưu tiên một số đặc điểm và loại những document không được phép xuất hiện. `bool` query là công cụ nền tảng để kết hợp các điều kiện đó trong Elasticsearch Query DSL.

Sau bài học, bạn có thể:

1. Giải thích cấu trúc `bool` và vai trò của bốn clause `must`, `filter`, `should`, `must_not`.
2. Phân biệt **query context** (tính relevance score) và **filter context** (chỉ xác định khớp/không khớp).
3. Kết hợp điều kiện AND, OR, NOT đúng theo yêu cầu nghiệp vụ.
4. Hiểu quy tắc mặc định của `minimum_should_match` và vì sao `should` đôi khi chỉ tăng điểm mà không bắt buộc document phải khớp.
5. Dùng bool lồng nhau để nhóm logic, kiểm soát phạm vi điều kiện và tránh lỗi do đặt sai clause.
6. Kiểm chứng query bằng mapping, Validate API, tập dữ liệu đối chứng và Search API.
7. Thiết kế bool query dễ bảo trì cho ứng dụng Java/Spring Data Elasticsearch, đồng thời kiểm soát relevance và hiệu năng.

Các ví dụ sử dụng Elasticsearch REST API trong Kibana Dev Tools. `bool` query có thể được lồng với nhiều query type khác; chi tiết scoring và rewrite có thể thay đổi theo cấu hình/version, vì vậy cần kiểm thử trên cluster mục tiêu.

## 1. Vì sao cần compound query?

Một trang tìm kiếm sản phẩm có thể cần đáp ứng đồng thời:

- Tiêu đề phải liên quan đến từ khóa “Elasticsearch”.
- Sản phẩm thuộc category `search`.
- Giá không vượt quá 300.000 VND.
- Ưu tiên sản phẩm có tag `java` hoặc `vector`.
- Loại sản phẩm có trạng thái `draft`.

Đây không phải một điều kiện đơn lẻ. Có điều kiện **bắt buộc**, điều kiện **lọc cấu trúc**, điều kiện **ưu tiên**, và điều kiện **loại trừ**.

`bool` query cho phép biểu diễn tất cả trong một cấu trúc:

```json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Elasticsearch" } }
      ],
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ],
      "should": [
        { "term": { "tags": "java" } },
        { "term": { "tags": "vector" } }
      ],
      "must_not": [
        { "term": { "status": "draft" } }
      ],
      "minimum_should_match": 1
    }
  }
}
```

Đọc theo nghiệp vụ:

- `must`: phải tìm thấy từ khóa trong tiêu đề.
- `filter`: category và giá phải thỏa điều kiện, không cần tính điểm cho các filter này.
- `should`: ưu tiên document có tag java hoặc vector; với `minimum_should_match: 1`, ít nhất một tag phải khớp.
- `must_not`: loại document có status draft.
- `minimum_should_match`: quy định số clause `should` tối thiểu phải khớp.

**Không phải mọi clause trong bool đều mang cùng ý nghĩa.** Đặt một điều kiện vào `should` thay vì `filter` có thể thay đổi tập kết quả; đặt nó vào `must` thay vì `filter` có thể thay đổi relevance score.

## 2. Cấu trúc Bool Query

### 2.1. Cú pháp tổng quát

```json
{
  "query": {
    "bool": {
      "must": [],
      "filter": [],
      "should": [],
      "must_not": [],
      "minimum_should_match": 1,
      "boost": 1.0
    }
  }
}
```

Các mảng `must`, `filter`, `should`, `must_not` có thể chứa một hoặc nhiều query. Một số thuộc tính như `minimum_should_match` và `boost` là tùy chọn. Không cần khai báo mảng rỗng nếu không sử dụng clause đó.

### 2.2. Bốn clause và logic tương ứng

| Clause | Ý nghĩa | Logic gần đúng | Có tính điểm? |
|---|---|---|---|
| `must` | Query con bắt buộc phải khớp | AND | Có |
| `filter` | Điều kiện lọc bắt buộc phải khớp | AND | Không |
| `should` | Điều kiện nên khớp; có thể bắt buộc tùy `minimum_should_match` | OR/boost | Có |
| `must_not` | Query con không được khớp | NOT | Không |

Một bool query có thể chứa nhiều clause cùng loại. Tất cả `must` và `filter` phải khớp; bất kỳ query con nào trong `must_not` khớp thì document bị loại; `should` được diễn giải theo quy tắc minimum match.

### 2.3. Minh họa logic

```mermaid
flowchart TD
    D["Document"] --> M{"Tất cả must khớp?"}
    M -->|Không| X["Loại document"]
    M -->|Có| F{"Tất cả filter khớp?"}
    F -->|Không| X
    F -->|Có| N{"Có must_not nào khớp?"}
    N -->|Có| X
    N -->|Không| S{"Đạt minimum_should_match?"}
    S -->|Không| X
    S -->|Có| H["Document được trả về"]
    H --> SCORE["Score từ các clause query context phù hợp"]
```

Sơ đồ thể hiện logic chọn document ở mức khái niệm. Trong thực thi thực tế, Elasticsearch/Lucene xử lý các query clause và scoring theo cách tối ưu nội bộ; không nên hiểu đây là thứ tự chạy tuần tự cố định.

## 3. Query context và Filter context

### 3.1. Query context: document khớp đến mức nào?

Query context trả lời câu hỏi:

> Document có phù hợp với truy vấn này không, và mức độ phù hợp cao đến đâu?

Các query đặt trong `must` và `should` thường chạy ở query context. Elasticsearch có thể tính `_score` dựa trên loại query, term statistics, similarity (thường là BM25 cho full-text nếu cấu hình mặc định phù hợp), boost và các điều kiện liên quan.

Ví dụ:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ]
    }
  }
}
```

Các document có title khớp “Elasticsearch” được tính điểm liên quan. Hai document cùng khớp vẫn có thể có `_score` khác nhau do tần suất term, độ dài field, similarity và các yếu tố scoring khác.

### 3.2. Filter context: document có thỏa điều kiện không?

Filter context chỉ trả lời đúng/sai. Nó không tính relevance score cho điều kiện đó.

Ví dụ:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "search"
          }
        },
        {
          "range": {
            "price_vnd": {
              "lte": 300000
            }
          }
        }
      ]
    }
  }
}
```

Các điều kiện category và price là điều kiện cấu trúc. Sản phẩm có giá 250.000 không “liên quan hơn” sản phẩm giá 300.000 theo relevance chỉ vì giá thấp hơn; chúng chỉ cùng thỏa filter.

### 3.3. Khi nào dùng clause nào?

| Yêu cầu | Clause phù hợp | Lý do |
|---|---|---|
| Tiêu đề phải chứa từ khóa | `must` | Full-text relevance cần đóng góp score |
| Category phải bằng search | `filter` | Điều kiện exact match, không cần score |
| Giá phải dưới ngưỡng | `filter` | Điều kiện range cấu trúc |
| Tag java hoặc vector giúp kết quả hữu ích hơn | `should` | Tăng điểm hoặc yêu cầu match tùy minimum |
| Không được là sản phẩm draft | `must_not` | Loại trừ |
| Phải có field published_at | `filter` chứa `exists` | Kiểm tra điều kiện dữ liệu |

Một nguyên tắc thực dụng: **dùng filter cho điều kiện đúng/sai ổn định; dùng must/should khi nội dung truy vấn cần ảnh hưởng relevance**. Không nên đặt tất cả vào `must` chỉ vì muốn query “dễ đọc”.

### 3.4. Filter không có nghĩa luôn được cache

Filter context không tính score và có thể tận dụng các cơ chế tối ưu/cache của Elasticsearch/Lucene. Nhưng không nên khẳng định mọi filter đều được cache hoặc luôn nhanh hơn trong mọi trường hợp. Cache phụ thuộc loại query, segment, tần suất, bộ nhớ, phiên bản và trạng thái shard.

Hãy chọn `filter` vì đúng semantics của nghiệp vụ; sau đó đo hiệu năng trên workload thực tế.

## 4. `must` — tất cả điều kiện bắt buộc và có scoring

### 4.1. Nhiều must tương đương logic AND

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        },
        {
          "match": {
            "description": "Java"
          }
        }
      ]
    }
  }
}
```

Document phải thỏa cả hai query con: title liên quan đến Elasticsearch **và** description liên quan đến Java.

Mỗi query trong `must` có thể đóng góp vào điểm số tổng hợp của bool query. Nếu chỉ cần điều kiện đúng/sai, hãy cân nhắc đặt query phù hợp trong `filter`.

### 4.2. Must với nhiều loại query

`must` không chỉ chứa `match`. Nó có thể chứa `term`, `range`, `exists`, `nested`, bool lồng nhau và nhiều query khác. Tuy nhiên, cách dùng clause cần phù hợp với scoring.

Ví dụ bắt buộc khớp tiêu đề và một cụm từ trong mô tả:

```json
{
  "bool": {
    "must": [
      {
        "match": {
          "title": "Elasticsearch"
        }
      },
      {
        "match_phrase": {
          "description": "tìm kiếm toàn văn"
        }
      }
    ]
  }
}
```

Cả hai điều kiện đều cần đúng. Nếu query mô tả chỉ là điều kiện kiểm tra tồn tại, không phải tín hiệu relevance, có thể thiết kế lại để không tính điểm không cần thiết.

### 4.3. Must không phải lúc nào cũng là lựa chọn tốt nhất cho exact condition

Ví dụ:

```json
{
  "bool": {
    "must": [
      { "term": { "category": "search" } },
      { "range": { "price_vnd": { "lte": 300000 } } }
    ]
  }
}
```

Query vẫn hợp lệ. Tuy nhiên, nếu category và giá chỉ là filter cấu trúc, nên chuyển sang `filter` để diễn đạt đúng mục đích và tránh score không cần thiết.

## 5. `filter` — điều kiện bắt buộc không tính điểm

### 5.1. Dùng filter cho category, trạng thái, ngày và giá

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "search"
          }
        },
        {
          "term": {
            "status": "published"
          }
        },
        {
          "range": {
            "published_at": {
              "gte": "2026-01-01"
            }
          }
        },
        {
          "range": {
            "price_vnd": {
              "lte": 300000
            }
          }
        }
      ]
    }
  }
}
```

Tất cả filter phải thỏa. Không có filter nào làm tăng hoặc giảm `_score`.

### 5.2. Kết hợp must và filter

Một truy vấn tìm kiếm sản phẩm thường có cả relevance và điều kiện cấu trúc:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "search"
          }
        },
        {
          "term": {
            "status": "published"
          }
        },
        {
          "range": {
            "price_vnd": {
              "lte": 300000
            }
          }
        }
      ]
    }
  }
}
```

Document phải liên quan tới từ khóa và đồng thời đáp ứng category, status, price. Điểm số chủ yếu đến từ query ở `must`; các filter chỉ giới hạn tập document được xét.

### 5.3. Filter có thể lồng nhau

Có thể đặt bool query trong filter khi cần nhóm logic:

```json
{
  "bool": {
    "filter": [
      {
        "bool": {
          "should": [
            { "term": { "category": "search" } },
            { "term": { "category": "database" } }
          ],
          "minimum_should_match": 1
        }
      },
      {
        "range": {
          "price_vnd": {
            "lte": 300000
          }
        }
      }
    ]
  }
}
```

Nghĩa là category phải là search **hoặc** database, và giá không quá 300.000. Bool con nằm trong filter context nên nhóm điều kiện này không đóng góp relevance score.

## 6. `should` — điều kiện OR và tăng relevance

### 6.1. Nhiều should thường mang nghĩa OR

```http
GET /products/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "term": {
            "tags": "java"
          }
        },
        {
          "term": {
            "tags": "vector"
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

Document phải khớp ít nhất một trong hai điều kiện. Nếu không đặt `minimum_should_match`, quy tắc mặc định cần được hiểu trước khi dự đoán kết quả.

### 6.2. `should` mặc định có thể chỉ tăng điểm

Đây là một trong những lỗi thường gặp nhất.

Nếu bool query có ít nhất một `must` hoặc `filter`, và có `should` nhưng **không chỉ định `minimum_should_match`**, giá trị mặc định là **0**. Điều đó có nghĩa các should clause là tùy chọn: document không cần khớp should vẫn có thể được trả về nếu thỏa must/filter.

Ví dụ:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "search"
          }
        }
      ],
      "should": [
        {
          "term": {
            "tags": "java"
          }
        },
        {
          "term": {
            "tags": "vector"
          }
        }
      ]
    }
  }
}
```

Với query này:

- Document bắt buộc phải khớp title Elasticsearch.
- Document bắt buộc thuộc category search.
- Có tag java hoặc vector thì được tăng score.
- Không có hai tag này vẫn có thể xuất hiện nếu thỏa must và filter.

Nếu yêu cầu nghiệp vụ là “phải có ít nhất một tag java hoặc vector”, cần viết:

```json
{
  "minimum_should_match": 1
}
```

### 6.3. Quy tắc mặc định của minimum_should_match

| Cấu trúc bool | Giá trị mặc định của `minimum_should_match` khi có `should` |
|---|---:|
| Chỉ có `should`, không có `must` và `filter` | 1 |
| Có ít nhất một `must` hoặc `filter` | 0 |
| Đã khai báo rõ `minimum_should_match` | Dùng giá trị đã khai báo |

Quy tắc này khiến cùng một mảng `should` có thể bắt buộc khớp trong một query, nhưng chỉ đóng vai trò tăng điểm trong query khác.

**Hãy khai báo tường minh `minimum_should_match` khi yêu cầu nghiệp vụ phụ thuộc vào nó.** Điều này giúp người đọc query và test suite không phải suy luận từ cấu trúc các clause còn lại.

### 6.4. Dùng should để xếp hạng thay vì bắt buộc

Ví dụ tìm mọi sản phẩm liên quan tới Elasticsearch trong category search, nhưng ưu tiên sách có tag java:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "search"
          }
        }
      ],
      "should": [
        {
          "term": {
            "tags": "java"
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
```

Tất cả sản phẩm liên quan vẫn có thể xuất hiện. Sản phẩm có tag java được ưu tiên qua score của should clause. Nếu bỏ tag java mà sản phẩm vẫn thỏa must/filter, nó không bị loại.

### 6.5. Boost cho should clause

Có thể đặt `boost` để điều chỉnh mức đóng góp của query:

```json
{
  "bool": {
    "should": [
      {
        "term": {
          "tags": {
            "value": "java",
            "boost": 2.0
          }
        }
      },
      {
        "term": {
          "tags": "vector"
        }
      }
    ],
    "minimum_should_match": 0
  }
}
```

Ở đây, match tag java được tăng trọng số tương đối. Boost không đảm bảo một thứ hạng cố định trong mọi corpus; cần đánh giá score và thứ tự bằng tập truy vấn thực tế.

## 7. `must_not` — loại document thỏa điều kiện

### 7.1. Cú pháp

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must_not": [
        {
          "term": {
            "status": "archived"
          }
        },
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

Document bị loại nếu khớp **bất kỳ** query con nào trong `must_not`. Có thể hiểu logic là:

```text
NOT status = archived
AND NOT is_deleted = true
```

`must_not` chạy trong filter context, không đóng góp score.

### 7.2. Kết hợp must_not với must và filter

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "search"
          }
        }
      ],
      "must_not": [
        {
          "term": {
            "status": "draft"
          }
        },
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

Document phải liên quan tới Elasticsearch, thuộc category search, đồng thời không phải draft và không bị đánh dấu xóa.

### 7.3. Must_not và dữ liệu thiếu field

Ví dụ:

```json
{
  "bool": {
    "must_not": [
      {
        "exists": {
          "field": "published_at"
        }
      }
    ]
  }
}
```

Query trả document không có indexed value cho `published_at`. Kết quả có thể bao gồm field bị thiếu, explicit null mặc định, mảng rỗng hoặc giá trị bị bỏ qua do mapping. Hãy đọc mapping trước khi diễn giải thành “JSON không có key”.

### 7.4. Phân biệt must_not với xóa document

`must_not` chỉ loại document khỏi kết quả của truy vấn. Nó không xóa dữ liệu khỏi index. Muốn xóa document cần dùng Delete API hoặc Delete By Query theo quy trình có kiểm soát.

Nếu ứng dụng cần bảo vệ dữ liệu nhạy cảm, không dựa duy nhất vào `must_not` do client tự gửi. Điều kiện phân quyền phải được áp dụng ở server hoặc Elasticsearch security, tránh để người dùng có thể bỏ clause loại trừ.

## 8. Bool lồng nhau để nhóm logic

### 8.1. AND kết hợp OR

Yêu cầu: sản phẩm phải thuộc category search, và có tag java **hoặc** vector.

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "search"
          }
        },
        {
          "bool": {
            "should": [
              { "term": { "tags": "java" } },
              { "term": { "tags": "vector" } }
            ],
            "minimum_should_match": 1
          }
        }
      ]
    }
  }
}
```

Bool con biểu diễn OR. Bool cha đặt bool con và category trong filter, vì vậy cả category lẫn nhóm OR phải thỏa.

### 8.2. NOT kết hợp nhóm OR

Yêu cầu: lấy sản phẩm không thuộc category database và không có trạng thái draft hoặc archived.

```json
{
  "bool": {
    "must_not": [
      {
        "terms": {
          "category": ["database"]
        }
      },
      {
        "terms": {
          "status": ["draft", "archived"]
        }
      }
    ]
  }
}
```

Các query con trong `must_not` được kết hợp theo logic loại trừ: document khớp một trong hai nhóm sẽ bị loại.

### 8.3. Tránh lỗi ngoặc logic khi chuyển từ yêu cầu nghiệp vụ sang DSL

Yêu cầu:

```text
(category = search OR category = database)
AND price_vnd <= 300000
AND status != archived
```

Cấu trúc DSL tương ứng:

```json
{
  "bool": {
    "filter": [
      {
        "bool": {
          "should": [
            { "term": { "category": "search" } },
            { "term": { "category": "database" } }
          ],
          "minimum_should_match": 1
        }
      },
      {
        "range": {
          "price_vnd": {
            "lte": 300000
          }
        }
      }
    ],
    "must_not": [
      {
        "term": {
          "status": "archived"
        }
      }
    ]
  }
}
```

Khi query có nhiều tầng AND/OR/NOT, hãy viết biểu thức nghiệp vụ trước rồi mới chuyển thành bool lồng nhau. Điều này giúp tránh đặt `minimum_should_match` ở sai cấp hoặc vô tình làm một nhóm OR trở thành điều kiện tùy chọn.

### 8.4. Bool lồng nhau không tự tạo nested document semantics

Bool query lồng nhau chỉ nhóm logic query. Nó không tương đương với mapping `nested`.

Nếu document chứa mảng object và cần nhiều điều kiện cùng khớp **một phần tử mảng**, cần dùng `nested` query đúng path. Đặt hai bool clause trong một bool thông thường trên field object không tự giữ tương quan giữa các phần tử mảng.

## 9. `minimum_should_match` chi tiết hơn

### 9.1. Số nguyên

Với bốn should clause:

```json
{
  "minimum_should_match": 2
}
```

Document phải khớp ít nhất hai trong bốn query con.

### 9.2. Phần trăm

```json
{
  "minimum_should_match": "75%"
}
```

Với bốn clause, 75% tương ứng ít nhất ba clause. Với số clause khác, Elasticsearch áp dụng quy tắc làm tròn theo cú pháp minimum_should_match; cần kiểm tra ví dụ cụ thể thay vì tự tính bằng cách làm tròn tùy ý.

### 9.3. Giá trị âm

```json
{
  "minimum_should_match": "-1"
}
```

Với bốn clause, giá trị -1 có nghĩa cho phép thiếu một clause, tức cần ba clause khớp. Cách biểu diễn âm hữu ích khi số clause thay đổi nhưng vẫn muốn cho phép một số lượng không khớp cố định.

### 9.4. Conditional minimum

Cú pháp điều kiện có thể biểu diễn ngưỡng thay đổi theo tổng số should clause, ví dụ:

```json
{
  "minimum_should_match": "2<-25% 9<-3"
}
```

Đây là cú pháp nâng cao: ngưỡng áp dụng thay đổi theo số clause. Khi dùng trong query builder động, hãy đọc tài liệu phiên bản Elasticsearch và viết test cho các số lượng clause đại diện (ít, vừa, nhiều). Không đưa một biểu thức phức tạp vào production nếu không có test chứng minh số clause cần khớp.

## 10. Thực hành: xây dựng Bool Query với dữ liệu đối chứng

Bài lab dùng Kibana Dev Tools Console. Index riêng có tên `es-lab-bool-001`. Bạn cần quyền tạo index, ghi document và search. Kiểm tra trước khi tạo:

```http
HEAD /es-lab-bool-001
```

Nếu index đã tồn tại, chọn một tên mới và thay thống nhất trong tất cả request; không xóa hoặc ghi đè dữ liệu khác.

### Bước 1 — Tạo mapping

```http
PUT /es-lab-bool-001
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "title": { "type": "text" },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "stock": { "type": "integer" },
      "tags": { "type": "keyword" }
    }
  }
}
```

Các field được chọn theo vai trò:

- `title` và `description` là text cho full-text query.
- `category`, `status` và `tags` là keyword cho exact term/filter.
- `price_vnd` là long cho range/sort số.
- `stock` là integer cho điều kiện số lượng.

Đọc lại mapping:

```http
GET /es-lab-bool-001/_mapping
```

### Bước 2 — Nạp sáu document

Dữ liệu có các trường hợp để phân biệt từng clause:

```http
POST /es-lab-bool-001/_bulk
{"index":{"_id":"p01"}}
{"sku":"ES-001","title":"Elasticsearch căn bản","description":"Học tìm kiếm và Java","category":"search","status":"published","price_vnd":250000,"stock":12,"tags":["java","elasticsearch"]}
{"index":{"_id":"p02"}}
{"sku":"ES-002","title":"Elasticsearch bản nháp","description":"Tài liệu đang biên tập","category":"search","status":"draft","price_vnd":290000,"stock":5,"tags":["legacy"]}
{"index":{"_id":"p03"}}
{"sku":"DB-003","title":"SQL và cơ sở dữ liệu","description":"Truy vấn quan hệ","category":"database","status":"published","price_vnd":299999,"stock":8,"tags":["sql","database"]}
{"index":{"_id":"p04"}}
{"sku":"ES-004","title":"Elasticsearch nâng cao","description":"Tối ưu truy vấn phân tán","category":"search","status":"published","price_vnd":450000,"stock":3,"tags":["search"]}
{"index":{"_id":"p05"}}
{"sku":"API-005","title":"API tích hợp","description":"Kết nối dịch vụ Java","category":"application","status":"archived","price_vnd":250000,"stock":5,"tags":["java","api"]}
{"index":{"_id":"p06"}}
{"sku":"ES-006","title":"Elasticsearch và Vector Search","description":"Tìm kiếm vector kết hợp","category":"search","status":"published","price_vnd":280000,"stock":2,"tags":["vector","search"]}
```

`_bulk` dùng NDJSON: mỗi dòng action đi kèm một dòng document và payload kết thúc bằng newline. Kiểm tra `errors: false` cùng từng `items[].index`; HTTP 200 không bảo đảm mọi item đều thành công.

Refresh để search thấy fixture:

```http
POST /es-lab-bool-001/_refresh
GET /es-lab-bool-001/_count
```

Kỳ vọng `count: 6`. Nếu không bằng 6, dừng và xử lý lỗi ingest trước khi đánh giá query.

### Bước 3 — T01: Chỉ dùng must

Tìm sản phẩm có tiêu đề liên quan đến Elasticsearch:

```http
POST /es-lab-bool-001/_search
{
  "size": 10,
  "_source": ["sku", "title", "status"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected IDs: **`p01`, `p02`, `p04`, `p06`**. Tất cả đều có title chứa từ Elasticsearch. `_score` có thể khác nhau theo nội dung và cấu hình similarity.

### Bước 4 — T02: Chỉ dùng filter

Lọc sản phẩm thuộc search và giá không quá 300.000:

```http
POST /es-lab-bool-001/_search
{
  "size": 10,
  "_source": ["sku", "category", "price_vnd"],
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected IDs: **`p01`, `p02`, `p06`**. `p04` bị loại vì giá 450.000. Đây là filter context; các điều kiện không cần đóng góp score.

### Bước 5 — T03: Kết hợp must và filter

```http
POST /es-lab-bool-001/_search
{
  "size": 10,
  "_source": ["sku", "title", "category", "price_vnd"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ],
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected IDs: **`p01`, `p02`, `p06`**. Từ khóa title bắt buộc, đồng thời category và giá phải thỏa.

### Bước 6 — T04: Thêm must_not

Loại document có trạng thái draft:

```http
POST /es-lab-bool-001/_search
{
  "size": 10,
  "_source": ["sku", "title", "status", "price_vnd"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ],
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ],
      "must_not": [
        {
          "term": {
            "status": "draft"
          }
        }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected IDs: **`p01` và `p06`**. `p02` thỏa must và filter nhưng bị loại bởi must_not.

### Bước 7 — T05: should mặc định là tùy chọn khi có must/filter

Thêm hai điều kiện ưu tiên nhưng không đặt minimum:

```http
POST /es-lab-bool-001/_search
{
  "size": 10,
  "_source": ["sku", "title", "tags"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ],
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ],
      "should": [
        { "term": { "tags": "java" } },
        { "term": { "tags": "vector" } }
      ]
    }
  }
}
```

Expected IDs: **`p01`, `p02`, `p06`**. `should` mặc định không bắt buộc vì bool có `must` và `filter`. `p01` có tag java, `p06` có tag vector nên hai document này có thể được tăng điểm so với `p02`. Không dự đoán score cụ thể vì nó phụ thuộc corpus và similarity.

### Bước 8 — T06: Đặt minimum_should_match = 1

Giữ nguyên query trước, thêm:

```json
{
  "minimum_should_match": 1
}
```

Request đầy đủ:

```http
POST /es-lab-bool-001/_search
{
  "size": 10,
  "_source": ["sku", "title", "tags"],
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Elasticsearch" } }
      ],
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ],
      "should": [
        { "term": { "tags": "java" } },
        { "term": { "tags": "vector" } }
      ],
      "minimum_should_match": 1
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected IDs: **`p01` và `p06`**. `p02` bị loại vì không khớp tag java hoặc vector. Đây là khác biệt về **tập kết quả**, không chỉ về score.

### Bước 9 — T07: Nhóm OR bằng bool lồng nhau

Yêu cầu: sản phẩm có category search hoặc database, đồng thời status published:

```http
POST /es-lab-bool-001/_search
{
  "size": 10,
  "_source": ["sku", "category", "status"],
  "query": {
    "bool": {
      "filter": [
        {
          "bool": {
            "should": [
              { "term": { "category": "search" } },
              { "term": { "category": "database" } }
            ],
            "minimum_should_match": 1
          }
        },
        {
          "term": {
            "status": "published"
          }
        }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected IDs: **`p01`, `p03`, `p04`, `p06`**. `p02` là draft; `p05` archived và category application.

### Bước 10 — T08: Bool chỉ có should

```http
POST /es-lab-bool-001/_search
{
  "size": 10,
  "_source": ["sku", "tags"],
  "query": {
    "bool": {
      "should": [
        { "term": { "tags": "java" } },
        { "term": { "tags": "vector" } }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Vì bool chỉ có `should` và không có `must`/`filter`, mặc định `minimum_should_match` là 1. Expected IDs: **`p01`, `p05` và `p06`**. `p01`/`p05` có java; `p06` có vector.

### Bước 11 — Bảng đối chiếu expected IDs

| Test | Logic | Expected IDs |
|---|---|---|
| T01 | must title Elasticsearch | `p01, p02, p04, p06` |
| T02 | filter category search AND price ≤ 300000 | `p01, p02, p06` |
| T03 | must title AND filter category/price | `p01, p02, p06` |
| T04 | T03 AND NOT status draft | `p01, p06` |
| T05 | T03 + should java/vector mặc định tùy chọn | `p01, p02, p06` |
| T06 | T03 + should java/vector, minimum 1 | `p01, p06` |
| T07 | category search OR database AND status published | `p01, p03, p04, p06` |
| T08 | Chỉ should java OR vector | `p01, p05, p06` |

Khi kiểm thử, so sánh cả **tập ID** và tổng số hit. Nếu thứ tự là yêu cầu, khai báo sort rõ ràng như các ví dụ; không dùng thứ tự ngẫu nhiên làm assertion.

## 11. Debug Bool Query

### 11.1. Validate query trước khi search

Có thể kiểm tra cấu trúc query:

```http
POST /es-lab-bool-001/_validate/query?explain=true&rewrite=true
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Elasticsearch" } }
      ],
      "filter": [
        { "term": { "category": "search" } }
      ],
      "should": [
        { "term": { "tags": "java" } }
      ],
      "must_not": [
        { "term": { "status": "draft" } }
      ],
      "minimum_should_match": 0
    }
  }
}
```

Validate API xác nhận query có hợp lệ theo target/mapping và có thể cung cấp thông tin diễn giải. Nó không chứng minh expected IDs đúng; cần chạy Search trên fixture.

### 11.2. Search explain để hiểu scoring

```http
POST /es-lab-bool-001/_search
{
  "explain": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Elasticsearch" } }
      ],
      "should": [
        { "term": { "tags": { "value": "java", "boost": 2.0 } } }
      ],
      "minimum_should_match": 0
    }
  }
}
```

Search explain giúp hiểu vì sao một hit có `_score` như vậy. Nó có thể hiển thị đóng góp của query con, nhưng output chi tiết có thể dài và phụ thuộc phiên bản.

### 11.3. Profile API để kiểm tra chi phí

```http
POST /es-lab-bool-001/_search
{
  "profile": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Elasticsearch" } }
      ],
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ]
    }
  }
}
```

Profile cung cấp thông tin thực thi query trên shard. Bật profile có overhead; dùng để điều tra có chủ đích, không bật mặc định cho mọi request production.

### 11.4. Những câu hỏi cần hỏi khi query trả sai

1. Có phải một điều kiện bắt buộc đang nằm trong `should` mà `minimum_should_match` mặc định bằng 0?
2. Có phải một điều kiện chỉ dùng lọc nhưng bị đặt trong `must` và ảnh hưởng score không cần thiết?
3. Có phải một clause `must_not` loại quá rộng?
4. Có phải bool con được đặt ở cấp sai, khiến AND/OR khác biểu thức nghiệp vụ?
5. Có phải query đang tham chiếu nhầm field hoặc sai type?
6. Có phải nested array cần `nested` query thay vì bool thông thường?
7. Có phải analyzer làm thay đổi term trước khi match?

Viết lại yêu cầu dưới dạng biểu thức logic trước khi sửa DSL thường giúp tìm lỗi nhanh hơn.

## 12. Lỗi thường gặp và cách tránh

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng `should` cho điều kiện bắt buộc nhưng quên `minimum_should_match` | Document không khớp should vẫn xuất hiện khi có must/filter | Đặt minimum rõ ràng |
| Dùng `must` cho mọi filter | Tính score cho điều kiện chỉ cần đúng/sai | Chuyển điều kiện cấu trúc sang `filter` |
| Hiểu `must_not` là xóa document | Nhầm kết quả search với trạng thái lưu trữ | Dùng Delete API nếu thật sự cần xóa |
| Đặt `minimum_should_match` ở sai cấp bool | OR group có logic khác dự kiến | Nhóm bằng bool lồng nhau và test riêng |
| Không hiểu default should | Cùng query con nhưng thay đổi tập kết quả khi thêm must/filter | Ghi rõ minimum và viết regression test |
| Đặt hai điều kiện nested trong hai nested query độc lập | Có thể khớp hai phần tử mảng khác nhau | Gộp điều kiện cần cùng phần tử trong một nested query |
| Dùng bool lồng nhau thay cho nested | Không giữ được tương quan phần tử object | Dùng mapping/query nested đúng path |
| Kết hợp nhiều OR nhưng không có negative test | Query có thể trả thừa document | Thêm forbidden IDs |
| Dựa vào score để kiểm tra filter đúng | Score không phải bằng chứng query đúng nghiệp vụ | So sánh expected IDs và filter assertions |
| Không khai báo sort khi kiểm thử thứ tự | Kết quả giữa các lần chạy có thể đổi | Dùng sort ổn định và tie-breaker |
| Cho rằng filter luôn cache | Dự đoán hiệu năng sai | Đo query thực tế và quan sát cache/cluster |
| Dùng must_not làm cơ chế phân quyền duy nhất | Client có thể thay query và bỏ điều kiện | Áp dụng security ở server/cluster |

## 13. Lưu ý khi tích hợp Java / Spring Data Elasticsearch

Ứng dụng Java có thể tạo bool query bằng Elasticsearch Java API Client, Spring Data Elasticsearch Criteria/NativeQuery hoặc cơ chế query builder tương ứng với phiên bản.

Dù dùng API nào, hãy giữ semantics:

- `must` cho full-text hoặc query cần đóng góp relevance.
- `filter` cho điều kiện cấu trúc như category, trạng thái, giá và ngày.
- `should` cho lựa chọn OR hoặc tín hiệu tăng điểm; khai báo `minimum_should_match` nếu phải khớp tối thiểu.
- `must_not` cho điều kiện loại trừ; không xem nó là thao tác xóa hoặc cơ chế bảo mật độc lập.
- Bool lồng nhau để thể hiện nhóm logic AND/OR/NOT.
- `nested` query riêng khi cần giữ quan hệ giữa field của cùng phần tử mảng nested.

Khi xây query động từ request người dùng:

1. Kiểm tra danh sách filter rỗng và giá trị không hợp lệ.
2. Phân biệt OR trong cùng một nhóm với AND giữa các nhóm.
3. Chỉ thêm `should` nếu biết nó là tùy chọn hay bắt buộc.
4. Tránh tạo một mảng `should` rỗng nhưng vẫn gán minimum không phù hợp.
5. Không ghép input thành Query DSL tùy ý; dùng builder/API có kiểm soát.
6. Viết unit test cho cấu trúc query builder và integration test cho tập document thực tế.

Tên class, builder và cách thiết lập minimum phụ thuộc phiên bản Spring Data Elasticsearch/Java Client. Hãy kiểm tra API tương ứng với dependency của dự án.

## 14. Câu hỏi tự kiểm tra

1. Bốn clause của `bool` query là gì và mỗi clause có semantics ra sao?
2. Query context và filter context khác nhau ở điểm nào?
3. Khi nào nên đặt một điều kiện trong `must` thay vì `filter`?
4. `must` có bao nhiêu điều kiện thì document cần khớp bao nhiêu?
5. `filter` có đóng góp vào `_score` không?
6. Nếu bool có `must`, `filter` và `should` nhưng không khai báo minimum, `should` có bắt buộc không?
7. Nếu bool chỉ có `should`, minimum mặc định là bao nhiêu?
8. Làm thế nào để yêu cầu ít nhất hai trong bốn should clause khớp?
9. `must_not` kết hợp nhiều query con theo logic nào?
10. Vì sao bool lồng nhau hữu ích khi biểu diễn `(A OR B) AND C`?
11. Bool lồng nhau có thay thế `nested` query không?
12. Query có `should` chỉ để tăng điểm nên khai báo minimum bao nhiêu?
13. Vì sao không nên dựa vào score để xác nhận một filter nghiệp vụ đúng?
14. Khi nào nên dùng `must_not` chứa `exists`?
15. Nếu một điều kiện bắt buộc vô tình đặt trong `should` và minimum bằng 0, lỗi gì có thể xảy ra?
16. Làm thế nào kiểm tra query hợp lệ và kết quả đúng trên tập dữ liệu đối chứng?
17. Tại sao filter context không có nghĩa mọi filter luôn được cache?
18. Trong Java/Spring Data Elasticsearch, vì sao cần cả unit test query builder và integration test?

**Đáp án định hướng:**

1. must, filter, should, must_not: bắt buộc có score; bắt buộc không score; tùy chọn/OR hoặc bắt buộc theo minimum; loại trừ.
2. Query context tính mức độ liên quan; filter context chỉ kiểm tra đúng/sai.
3. Khi query cần đóng góp relevance score.
4. Tất cả query con trong must phải khớp.
5. Không.
6. Không; mặc định minimum là 0 khi có must hoặc filter.
7. 1.
8. Đặt `minimum_should_match: 2`.
9. Chỉ cần một query con trong must_not khớp là document bị loại.
10. Để nhóm OR thành một điều kiện con, rồi kết hợp với C bằng AND.
11. Không; nested giữ quan hệ phần tử mảng ở cấp Lucene.
12. 0.
13. Score phản ánh relevance, không chứng minh tập filter/ID đúng.
14. Khi tìm document không có indexed value cho field.
15. Document không thỏa điều kiện vẫn có thể xuất hiện nếu các must/filter khác khớp.
16. Validate API rồi Search API trên golden dataset và so sánh expected IDs.
17. Cache phụ thuộc loại query, segment, tần suất, bộ nhớ và trạng thái hệ thống.
18. Unit test kiểm tra cấu trúc builder; integration test xác minh semantics với mapping và cluster thực tế.

## 15. Ghi nhớ

`bool` query kết hợp bốn cách xử lý điều kiện: **`must` yêu cầu khớp và tính score; `filter` yêu cầu khớp nhưng không tính score; `should` biểu diễn OR hoặc tín hiệu tăng relevance; `must_not` loại document khớp điều kiện con.** Điểm dễ sai nhất là quy tắc mặc định của `minimum_should_match`: khi có `must` hoặc `filter`, các `should` mặc định không bắt buộc.

Khi thiết kế truy vấn, hãy viết biểu thức nghiệp vụ trước, chọn clause theo mục đích scoring, nhóm AND/OR/NOT bằng bool lồng nhau, đặt minimum tường minh và kiểm tra bằng dataset có expected/forbidden IDs. Trong Java/Spring Data Elasticsearch, giữ test cho cả query builder lẫn kết quả thực tế giúp logic tìm kiếm ổn định khi mapping, analyzer và yêu cầu sản phẩm thay đổi.

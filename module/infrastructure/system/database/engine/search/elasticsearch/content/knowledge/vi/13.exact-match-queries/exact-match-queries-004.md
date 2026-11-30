# Term, Terms và Terms Set trên dữ liệu nguyên vẹn

**Chương:** Truy vấn chính xác  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Dùng các truy vấn term-level `term`, `terms` và `terms_set` để đối chiếu giá trị đã được lập chỉ mục; lựa chọn mapping phù hợp; hiểu cách xử lý giá trị đơn, mảng, normalizer và ngưỡng khớp; kết hợp với filter, aggregation và ứng dụng Java/Spring Data Elasticsearch.

## 1. Bài toán: khi nào cần khớp chính xác?

Một hệ thống tìm kiếm sản phẩm có các field:

- `sku`: mã sản phẩm như `SKU-001`.
- `status`: trạng thái `active`, `archived` hoặc `draft`.
- `category`: nhóm sản phẩm như `laptop`, `books`.
- `price_cents`: giá tính theo đơn vị tiền nhỏ nhất.
- `tags`: một document có thể có nhiều nhãn.
- `required_tag_matches`: số nhãn tối thiểu phải trùng với tập nhãn người dùng cung cấp.

Người dùng có các nhu cầu khác nhau:

1. Tìm đúng sản phẩm có mã `SKU-001`.
2. Lọc sản phẩm thuộc một trong các danh mục `laptop`, `monitor`, `keyboard`.
3. Tìm các bài tuyển dụng có ít nhất hai kỹ năng trong danh sách `Java`, `Spring`, `Elasticsearch`.

Ba yêu cầu này không có cùng ngữ nghĩa:

- **Một giá trị phải khớp:** dùng `term`.
- **Khớp ít nhất một giá trị trong danh sách:** dùng `terms`.
- **Khớp ít nhất N giá trị trong danh sách:** dùng `terms_set`.

Đây là các **term-level queries**. Chúng đối chiếu giá trị với term đã lập chỉ mục và không chạy toàn bộ analyzer như `match` query. Vì vậy phải hiểu mapping của field trước khi chọn query.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt `term`, `terms` và `terms_set` bằng ngữ nghĩa OR và số lượng match tối thiểu.
- Chọn `keyword`, kiểu số, ngày, boolean hoặc IP cho dữ liệu cần đối chiếu chính xác.
- Giải thích tại sao `term` trên field `text` thường không có kết quả như mong đợi.
- Hiểu tác động của normalizer, `ignore_above`, `index: false`, `null` và mảng.
- Dùng terms lookup để lấy danh sách giá trị từ document khác.
- Thiết kế `minimum_should_match_field` hoặc `minimum_should_match_script` cho `terms_set`.
- Kết hợp exact-match query với bool filter, aggregation và kiểm thử REST API.
- Áp dụng các truy vấn trong Java/Spring Data Elasticsearch theo đúng mapping và hợp đồng dữ liệu.

## 2. Trước tiên phải hiểu dữ liệu đã được lập chỉ mục

Term-level query không có nghĩa là so sánh trực tiếp hai chuỗi JSON thô. Nó so với **term/value trong cấu trúc chỉ mục** của field.

~~~mermaid
flowchart TD
    A["Document JSON"] --> B["Mapping của field"]
    B --> C{"Kiểu dữ liệu"}
    C -- "keyword" --> D["Giá trị chính xác / normalizer"]
    C -- "text" --> E["Analyzer: tokenize và filter"]
    C -- "numeric/date/boolean/IP" --> F["Biểu diễn theo kiểu dữ liệu"]
    D --> G["Indexed terms / values"]
    E --> G
    F --> G
    H["term / terms / terms_set"] --> I["Đối chiếu giá trị truy vấn"]
    G --> I
    I --> J["Document khớp hoặc không khớp"]
~~~

Ví dụ:

| Mapping | Dữ liệu gửi vào | Giá trị có thể được tìm kiếm |
|---|---|---|
| `keyword` | `"SKU-001"` | Một giá trị keyword `SKU-001` |
| `text` + `standard` | `"Elasticsearch Search"` | Các token theo analyzer, thường có dạng chữ thường |
| `long` | `18990000` | Giá trị số |
| `date` | `"2026-11-15T10:00:00Z"` | Giá trị ngày/giờ đã parse |
| `boolean` | `true` | Giá trị boolean |
| `ip` | `"192.0.2.10"` | Địa chỉ IP đã parse |

**Chú ý:** Mapping `text` không giữ nguyên toàn bộ chuỗi thành một term duy nhất theo mặc định. Nếu cần so khớp toàn bộ mã, tên, trạng thái hoặc danh mục, dùng field kiểu `keyword` hoặc multi-field `.keyword` đã được khai báo.

## 3. So sánh `term`, `terms` và `terms_set`

| Query | Câu hỏi được trả lời | Điều kiện khớp |
|---|---|---|
| `term` | Field có giá trị X không? | Một term/value khớp giá trị được chỉ định |
| `terms` | Field có ít nhất một giá trị trong danh sách không? | OR: khớp một hoặc nhiều giá trị được cung cấp |
| `terms_set` | Field khớp ít nhất N giá trị trong danh sách không? | Số lượng term khớp đạt ngưỡng tối thiểu |

Ví dụ với document:

~~~json
{
  "sku": "SKU-001",
  "status": "active",
  "tags": ["java", "spring", "elasticsearch"]
}
~~~

- `term(tags, "java")`: khớp.
- `terms(tags, ["python", "java"])`: khớp vì có ít nhất một giá trị trong danh sách.
- `terms_set(tags, ["python", "java", "spring"], minimum_should_match=2)`: khớp vì có hai giá trị `java` và `spring`.

**Không dùng `terms` nếu nghiệp vụ yêu cầu ít nhất hai giá trị cùng khớp.** `terms` là phép OR, không phải AND và cũng không phải phép đếm số giá trị khớp.

## 4. `term`: đối chiếu một giá trị

### 4.1. Cú pháp cơ bản

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "term": {
      "status": {
        "value": "active"
      }
    }
  }
}
~~~

Field `status` thường được mapping là `keyword`. Query tìm document có giá trị `active` theo term đã lập chỉ mục. Chữ hoa/thường, dấu cách và ký tự trong giá trị có thể ảnh hưởng kết quả nếu không có normalizer.

Có thể viết dạng rút gọn:

~~~json
{
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

Hai cách biểu diễn trên có cùng mục đích trong trường hợp cơ bản. Dạng object cho phép khai báo thêm thuộc tính như `boost` khi cần.

### 4.2. Exact match trên `keyword`

Mapping:

~~~http
PUT /catalog-exact-lab
{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
~~~

Document:

~~~http
PUT /catalog-exact-lab/_doc/1?refresh=wait_for
{
  "sku": "SKU-001",
  "status": "active",
  "category": "laptop"
}
~~~

Query:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "term": {
      "sku": {
        "value": "SKU-001"
      }
    }
  }
}
~~~

Query `SKU-001` khớp giá trị keyword tương ứng. `sku` là mã định danh, vì vậy giữ nguyên ký tự và quy tắc phân biệt hoa/thường thường quan trọng hơn việc tách token.

### 4.3. `term` trên field `text`: vì sao thường sai?

Giả sử mapping:

~~~http
PUT /article-exact-lab
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard"
      }
    }
  }
}

PUT /article-exact-lab/_doc/1?refresh=wait_for
{
  "title": "Elasticsearch Search Engine"
}
~~~

Analyzer có thể tạo các token chữ thường như:

~~~text
elasticsearch
search
engine
~~~

Truy vấn:

~~~http
GET /article-exact-lab/_search
{
  "query": {
    "term": {
      "title": "Elasticsearch Search Engine"
    }
  }
}
~~~

Thường không khớp vì chuỗi truy vấn nguyên vẹn không phải một term trong inverted index của field `text`. `term` không phân tích câu truy vấn thành ba token như `match`.

Nếu cần tìm toàn văn:

~~~http
GET /article-exact-lab/_search
{
  "query": {
    "match": {
      "title": "Elasticsearch Search Engine"
    }
  }
}
~~~

Nếu cần đối chiếu tiêu đề nguyên chuỗi, khai báo multi-field `keyword`:

~~~http
PUT /article-exact-lab-v2
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      }
    }
  }
}
~~~

Sau đó dùng `term` trên `title.raw` nếu document đã được index vào mapping này. Multi-field không tự xuất hiện trên index cũ khi mapping mới được tạo ở index khác; cần reindex hoặc cập nhật dữ liệu phù hợp.

### 4.4. Exact match trên số, ngày và boolean

Term-level query cũng dùng được với nhiều kiểu field có giá trị xác định:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "term": {
      "price_cents": {
        "value": 18990000
      }
    }
  }
}
~~~

Ngày:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "term": {
      "published_at": {
        "value": "2026-11-15T10:00:00Z"
      }
    }
  }
}
~~~

Boolean:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "term": {
      "is_public": {
        "value": true
      }
    }
  }
}
~~~

Với ngày, giá trị chuỗi được parse theo mapping date format; hai chuỗi biểu diễn cùng thời điểm có thể tương ứng cùng giá trị thời gian. "Exact" ở đây nghĩa là khớp giá trị kiểu date đã parse, không nhất thiết phải giống từng ký tự của chuỗi JSON đầu vào.

Với số, gửi đúng kiểu và quy ước đơn vị. Tránh lưu tiền dưới dạng `float` nếu nghiệp vụ yêu cầu so khớp chính xác đến đơn vị nhỏ; thường dùng `long` lưu cents hoặc kiểu số phù hợp.

### 4.5. Mảng giá trị

Elasticsearch không có kiểu mapping array riêng cho các giá trị scalar. Field `keyword` có thể chứa một chuỗi hoặc nhiều chuỗi:

~~~json
{
  "tags": ["java", "spring", "elasticsearch"]
}
~~~

Query:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "term": {
      "tags": "spring"
    }
  }
}
~~~

Document khớp nếu ít nhất một phần tử của mảng có term `spring`. `term` không yêu cầu toàn bộ mảng phải giống nhau về số phần tử và thứ tự.

## 5. `terms`: khớp một hoặc nhiều giá trị trong danh sách

### 5.1. Ngữ nghĩa OR

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "terms": {
      "category": ["laptop", "monitor", "keyboard"]
    }
  }
}
~~~

Query khớp document có `category` bằng **ít nhất một** trong ba giá trị. Nó tương đương logic OR:

~~~text
category = "laptop"
OR category = "monitor"
OR category = "keyboard"
~~~

Với field đa trị:

~~~json
{
  "tags": ["java", "spring"]
}
~~~

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "terms": {
      "tags": ["python", "spring"]
    }
  }
}
~~~

Document khớp vì có `spring`, dù không có `python`.

### 5.2. Khác với bool có nhiều term query

OR:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "bool": {
      "should": [
        { "term": { "category": "laptop" } },
        { "term": { "category": "monitor" } },
        { "term": { "category": "keyboard" } }
      ],
      "minimum_should_match": 1
    }
  }
}
~~~

Trong trường hợp đơn giản, `terms` ngắn gọn hơn. Bool query phù hợp khi mỗi nhánh cần boost, điều kiện riêng hoặc kết hợp với must/filter/must_not phức tạp.

AND giữa nhiều điều kiện:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        { "term": { "category": "laptop" } }
      ]
    }
  }
}
~~~

Hai filter trên phải cùng đúng. Không thay bằng một `terms` trên cùng field nếu ý định là AND giữa hai điều kiện khác field.

### 5.3. Mảng đầu vào có giá trị trùng

Khi xây `terms` list từ UI hoặc database, nên loại trùng và chuẩn hóa dữ liệu theo đúng mapping trước khi gửi. Một danh sách như `["java", "java", "spring"]` không nên được dùng để biểu diễn "phải có hai lần java". Terms query là kiểm tra tập term, không phải đếm số lần xuất hiện trong mảng nguồn.

Nếu cần điều kiện đếm số giá trị khác nhau khớp, xem `terms_set` và quy ước dữ liệu của field.

### 5.4. Giới hạn số term trong query

Theo mặc định, `terms` query giới hạn số giá trị truy vấn ở **65.536** term; giới hạn được điều khiển bởi setting index `index.max_terms_count`. Không nên tăng giới hạn tùy tiện để gửi hàng trăm nghìn hoặc hàng triệu ID trong một request.

Với danh sách rất lớn:

- Xem có thể đưa danh sách vào document và dùng terms lookup không.
- Chia request thành các batch có giới hạn, kết hợp pagination/scroll/PIT phù hợp.
- Đánh giá liệu truy vấn theo tập ID lớn có phải là thiết kế dữ liệu đúng hay cần lưu quan hệ thành field/index khác.
- Kiểm soát payload, memory và thời gian parse ở cả client lẫn cluster.

Terms lookup không loại bỏ mọi giới hạn: số giá trị được lấy ra vẫn chịu giới hạn terms tương ứng.

## 6. Terms lookup: lấy danh sách giá trị từ một document khác

Khi danh sách ID/term đã được lưu trong một document, `terms` query có thể tham chiếu đến field đó thay vì gửi toàn bộ danh sách từ ứng dụng.

Ví dụ một document danh sách quyền:

~~~http
PUT /access-lists/_doc/team-42
{
  "allowed_skus": ["SKU-001", "SKU-002", "SKU-008"]
}
~~~

Terms lookup query:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "terms": {
      "sku": {
        "index": "access-lists",
        "id": "team-42",
        "path": "allowed_skus"
      }
    }
  }
}
~~~

Elasticsearch lấy mảng `allowed_skus` từ `_source` của document `team-42` trong index `access-lists`, rồi dùng các giá trị đó làm danh sách term để so khớp field `sku` ở index đích.

### Điều kiện và giới hạn

- Document lookup phải có thể đọc được từ index được chỉ định; `_source` cần được bật để lấy field theo `path`.
- Terms lookup được thiết kế cho document lookup trong **cùng cluster**; không phải cơ chế đọc danh sách từ một cluster Elasticsearch từ xa.
- Nếu document dùng custom routing, cần truyền `routing` phù hợp để tìm đúng shard.
- Field `path` phải trỏ đến giá trị hoặc mảng giá trị phù hợp; kiểu của giá trị phải tương thích với field được query.
- Danh sách rỗng hoặc field không có dữ liệu sẽ không tạo tập term có ích; cần kiểm tra hợp đồng dữ liệu.
- Terms lookup không phải cơ chế phân quyền. Không để client tùy ý chỉ định index/ID lookup nếu điều đó có thể làm lộ tập ID hoặc dữ liệu ngoài phạm vi cho phép.

Ví dụ có routing:

~~~json
{
  "query": {
    "terms": {
      "sku": {
        "index": "access-lists",
        "id": "team-42",
        "path": "allowed_skus",
        "routing": "tenant-42"
      }
    }
  }
}
~~~

Giá trị `routing` chỉ là ví dụ. Chỉ khai báo nếu document lookup thực sự được index bằng routing tương ứng.

### Khi nào dùng terms lookup?

Phù hợp khi:

- Một tập ID/keyword được lưu và quản lý như một document.
- Nhiều query cần dùng lại cùng danh sách và ứng dụng không muốn truyền lại toàn bộ mảng.
- Danh sách có quy trình cập nhật/kiểm soát riêng.

Không phù hợp khi:

- Danh sách quá lớn đến mức tạo query đắt hoặc vượt giới hạn.
- Cần dữ liệu mới nhất tuyệt đối giữa lúc cập nhật danh sách và thực thi query nhưng chưa có cơ chế đồng bộ/nhất quán phù hợp.
- Nhu cầu thực chất là quan hệ nhiều-nhiều, join hoặc phân quyền phức tạp cần một mô hình dữ liệu riêng.

## 7. `terms_set`: yêu cầu tối thiểu N term cùng khớp

### 7.1. Khác biệt cốt lõi

Giả sử một công việc yêu cầu các kỹ năng:

~~~json
{
  "required_skills": ["java", "spring", "elasticsearch"]
}
~~~

Người tìm việc chọn:

~~~json
["java", "spring", "python"]
~~~

`terms` chỉ cần một kỹ năng trùng để khớp. Nhưng nghiệp vụ có thể yêu cầu **ít nhất hai** kỹ năng trùng. `terms_set` giải quyết bằng một ngưỡng số lượng.

~~~mermaid
flowchart TD
    A["Query terms: java, spring, python"] --> B["So sánh với field required_skills"]
    B --> C["Số term khớp = 2"]
    C --> D{"minimum_should_match = 2?"}
    D -- Có --> E["Document khớp"]
    D -- Không --> F["Document không khớp"]
~~~

### 7.2. Dùng `minimum_should_match_field`

Mỗi document có thể lưu ngưỡng riêng:

~~~http
PUT /jobs-exact-lab
{
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "required_skills": { "type": "keyword" },
      "minimum_skill_matches": { "type": "integer" }
    }
  }
}

PUT /jobs-exact-lab/_doc/job-1
{
  "title": "Java Backend Engineer",
  "required_skills": ["java", "spring", "elasticsearch"],
  "minimum_skill_matches": 2
}

PUT /jobs-exact-lab/_doc/job-2
{
  "title": "Platform Engineer",
  "required_skills": ["java", "python"],
  "minimum_skill_matches": 1
}

PUT /jobs-exact-lab/_doc/job-3
{
  "title": "Data Engineer",
  "required_skills": ["python", "spark"],
  "minimum_skill_matches": 2
}
~~~

Query:

~~~http
GET /jobs-exact-lab/_search
{
  "query": {
    "terms_set": {
      "required_skills": {
        "terms": ["java", "spring", "python"],
        "minimum_should_match_field": "minimum_skill_matches"
      }
    }
  }
}
~~~

Kết quả:

| Document | Giá trị `required_skills` | Số term trùng với query | Ngưỡng | Khớp? |
|---|---|---:|---:|---|
| job-1 | java, spring, elasticsearch | 2 | 2 | Có |
| job-2 | java, python | 2 | 1 | Có |
| job-3 | python, spark | 1 | 2 | Không |

`minimum_should_match_field` phải tham chiếu một field số phù hợp trong **chính document đang được xét**. Giá trị ngưỡng phải được thiết kế hợp lý; nếu field thiếu, sai kiểu hoặc có giá trị vượt quá số term được cung cấp, kết quả có thể không đáp ứng ý định nghiệp vụ.

### 7.3. Dùng `minimum_should_match_script`

Nếu muốn dùng một công thức tính ngưỡng thay vì lưu field ngưỡng riêng cho từng document, có thể dùng script:

~~~http
GET /jobs-exact-lab/_search
{
  "query": {
    "terms_set": {
      "required_skills": {
        "terms": ["java", "spring", "python"],
        "minimum_should_match_script": {
          "source": "Math.min(params.num_terms, 2)"
        }
      }
    }
  }
}
~~~

Trong ví dụ, script yêu cầu tối thiểu hai term khi danh sách query có từ hai phần tử trở lên; nếu query có ít hơn hai term, ngưỡng được giới hạn theo số term query. Biến `params.num_terms` được Elasticsearch cung cấp cho script của `terms_set`.

Script khác:

~~~json
{
  "minimum_should_match_script": {
    "source": "doc['minimum_skill_matches'].size() == 0 ? 1 : doc['minimum_skill_matches'].value"
  }
}
~~~

Đoạn script này minh họa cách dùng giá trị document và đặt ngưỡng mặc định là 1 khi field thiếu. Chỉ dùng khi mapping/field doc values hỗ trợ và chính sách nghiệp vụ cho phép. Script được thực thi trên các document ứng viên nên cần đánh giá chi phí; tránh viết script phức tạp nếu có thể lưu sẵn field ngưỡng.

### 7.4. `terms_set` không giống bool `minimum_should_match`

Hai cơ chế có tên gần nhau nhưng áp dụng ở hai tầng:

| Cơ chế | Đếm cái gì? | Tình huống |
|---|---|---|
| `terms_set.minimum_should_match_field/script` | Số giá trị trong danh sách term truy vấn khớp với field document | Matching các kỹ năng, nhãn, quyền hoặc mã |
| `bool.minimum_should_match` | Số mệnh đề `should` trong bool query phải khớp | Kết hợp nhiều điều kiện query độc lập |

Ví dụ bool:

~~~http
GET /jobs-exact-lab/_search
{
  "query": {
    "bool": {
      "should": [
        { "term": { "required_skills": "java" } },
        { "term": { "required_skills": "spring" } },
        { "term": { "required_skills": "python" } }
      ],
      "minimum_should_match": 2
    }
  }
}
~~~

Trong ví dụ đơn giản, bool query cũng có thể thể hiện yêu cầu ít nhất hai nhánh khớp. `terms_set` gọn hơn khi có một danh sách term động và ngưỡng có thể phụ thuộc từng document.

### 7.5. Trường hợp mảng và ngưỡng

`terms_set` hữu ích nhất khi field document có nhiều giá trị keyword. Nếu field chỉ có một giá trị đơn, số term khớp tối đa thường chỉ là một; yêu cầu ngưỡng lớn hơn một sẽ không thể đạt.

Ứng dụng nên:

- Loại bỏ giá trị trùng trong danh sách query trước khi tính ngưỡng.
- Chuẩn hóa query values nhất quán với mapping/normalizer.
- Đảm bảo field ngưỡng là số nguyên dương hoặc giá trị hợp lệ theo quy ước.
- Quyết định rõ khi danh sách query rỗng: từ chối request, trả không kết quả hoặc bỏ qua filter.
- Kiểm thử trường hợp ngưỡng lớn hơn số query terms.

Không nên dùng `terms_set` như một cách đếm số lần lặp lại của cùng một giá trị trong mảng. Nó kiểm tra các term khớp, không phải tần suất xuất hiện theo nghiệp vụ.

## 8. Normalizer: exact match có thể đã được chuẩn hóa

Field `keyword` mặc định so khớp giá trị keyword theo cách lưu trữ của nó. Nếu mapping khai báo **normalizer**, giá trị được chuẩn hóa khi lập chỉ mục và khi xử lý term-level query tương ứng.

Ví dụ tạo normalizer lowercase:

~~~http
PUT /catalog-normalized-lab
{
  "settings": {
    "analysis": {
      "normalizer": {
        "lowercase_normalizer": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "brand": {
        "type": "keyword",
        "normalizer": "lowercase_normalizer"
      },
      "sku": {
        "type": "keyword"
      }
    }
  }
}

PUT /catalog-normalized-lab/_doc/1?refresh=wait_for
{
  "brand": "OpenAI",
  "sku": "SKU-ABC"
}
~~~

Query:

~~~http
GET /catalog-normalized-lab/_search
{
  "query": {
    "term": {
      "brand": "OPENAI"
    }
  }
}
~~~

Normalizer lowercase được áp dụng ở cả index time và term-level search, nên query viết hoa có thể khớp với giá trị đã chuẩn hóa. Đây vẫn là exact match **trên giá trị sau chuẩn hóa**, không phải so sánh nguyên bản từng byte.

Trong khi đó `sku` không có normalizer; `SKU-ABC` và `sku-abc` là hai giá trị phân biệt theo mapping mặc định.

### Chọn normalizer cẩn thận

| Nhu cầu | Cân nhắc |
|---|---|
| Brand không phân biệt hoa/thường | `lowercase` normalizer |
| Email cần chuẩn hóa theo hợp đồng ứng dụng | Có thể dùng lowercase nếu quy tắc nghiệp vụ cho phép |
| Mã sản phẩm phân biệt hoa/thường | Giữ keyword nguyên bản |
| Tên tiếng Việt không dấu | Không mặc định gộp mọi dấu vào normalizer; cân nhắc field folded riêng |
| Giá trị có dấu cách đầu/cuối | Chuẩn hóa trim ở ingest hoặc ứng dụng theo quy ước |

Normalizer không phải analyzer đầy đủ: nó không có tokenizer và phải tạo một token. Không đưa các token filter nhiều token hoặc graph synonym vào normalizer.

## 9. Null, field thiếu, mảng và giá trị không được index

Term-level query chỉ có thể khớp giá trị đã lập chỉ mục. Với mapping `keyword` mặc định, cần phân biệt:

| JSON input | Indexed value thông thường | `exists` | `term` |
|---|---|---|---|
| Không có field | Không | Không khớp | Không khớp |
| `"status": null` | Không | Không khớp | Không khớp |
| `"status": []` | Không | Không khớp | Không khớp |
| `"status": ""` | Chuỗi rỗng | Khớp | Có thể khớp `""` |
| `"status": "active"` | `active` | Khớp | Khớp `active` |
| `"status": ["active", "draft"]` | Hai giá trị | Khớp | Khớp nếu term có ít nhất một phần tử |

Nếu field có `null_value`, một JSON null tường minh có thể được index như giá trị thay thế; field vắng mặt và mảng rỗng không tự được biến thành sentinel. Xem mapping thực tế trước khi dự đoán kết quả.

Một giá trị có thể còn trong `_source` nhưng không có indexed term vì:

- `index: false` và không có doc values phù hợp cho truy vấn.
- `ignore_above` bỏ qua chuỗi keyword quá dài.
- `ignore_malformed` bỏ qua giá trị sai định dạng trong một số kiểu field.
- Ingest pipeline đã xóa hoặc biến đổi giá trị.
- Field chưa được khai báo hoặc query nhầm index/alias.

Vì vậy `term` trả rỗng không nhất thiết có nghĩa document không chứa chuỗi trong JSON. Cần kiểm tra `_mapping`, `_settings`, `_source` và quy trình ingest.

## 10. Dùng exact-match query trong filter context

Exact match thường dùng để lọc tập document trước khi xếp hạng full-text. Với các điều kiện không cần tính điểm, đặt vào `bool.filter`:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "laptop gaming"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "active"
          }
        },
        {
          "terms": {
            "category": ["laptop", "monitor"]
          }
        },
        {
          "range": {
            "price_cents": {
              "lte": 30000000
            }
          }
        }
      ]
    }
  }
}
~~~

`must` dùng full-text `match` để tính relevance; `filter` giới hạn trạng thái, danh mục và giá mà không đóng góp vào `_score` theo cách query scoring thông thường. Đây là mô hình phổ biến cho trang tìm kiếm sản phẩm.

### Filter kết hợp `must_not`

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "must_not": [
        { "term": { "category": "refurbished" } }
      ]
    }
  }
}
~~~

Query trả sản phẩm active và loại category refurbished. Với filter exact match, cần xác định rõ mapping và giá trị chuẩn hóa trước khi triển khai.

## 11. Aggregation với dữ liệu exact match

Field `keyword` thường thích hợp cho `terms` aggregation:

~~~http
GET /catalog-exact-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      }
    }
  }
}
~~~

Ở đây `term` lọc tập document active; aggregation đếm document theo từng category trong tập đã lọc. Đây là một pattern quan trọng cho facet UI.

### Phân biệt query `terms` và aggregation `terms`

Tên giống nhau nhưng mục đích khác:

| Thành phần | Vai trò |
|---|---|
| Query DSL `terms` | Lọc document theo danh sách giá trị được cung cấp |
| Aggregation `terms` | Nhóm document thành bucket theo giá trị field |

Không nhầm hai phần này khi đọc request JSON.

## 12. Terms query và các giới hạn vận hành

### 12.1. Danh sách giá trị rất lớn

Gửi một danh sách ID khổng lồ trong `terms` có thể:

- Tăng kích thước HTTP payload.
- Tăng thời gian parse/rewriting query.
- Tăng áp lực bộ nhớ và chi phí xử lý trên các shard.
- Chạm `index.max_terms_count`.
- Làm query khó cache và khó quan sát nếu danh sách thay đổi liên tục.

Nếu danh sách đến từ một tập document đã lưu, cân nhắc terms lookup. Nếu danh sách được cập nhật liên tục, cân nhắc mô hình index/relationship khác thay vì gửi mảng khổng lồ ở mỗi request.

### 12.2. Query values cần chuẩn hóa ở ứng dụng

Đối với danh sách từ UI:

1. Xác thực kiểu dữ liệu.
2. Loại phần tử null/empty nếu hợp đồng không cho phép.
3. Chuẩn hóa casing/Unicode đúng với mapping.
4. Loại trùng.
5. Giới hạn số phần tử và kích thước payload.
6. Ghi log số lượng term, không nhất thiết ghi toàn bộ giá trị nhạy cảm.

### 12.3. Exact match không phải phân quyền

Một query `term(tenant_id, "tenant-42")` có thể lọc dữ liệu theo tenant, nhưng nếu client được tự quyết định tenant ID, họ có thể sửa query để đọc tenant khác. Bộ lọc bảo mật phải được áp dụng ở server dựa trên danh tính đã xác thực và quyền truy cập; không tin giá trị tenant do client gửi.

Với danh sách terms lookup, phải giới hạn index/ID lookup và kiểm soát quyền đọc document chứa danh sách. Query DSL là cơ chế tìm kiếm, không thay thế authorization.

## 13. Lab thực hành: `term`, `terms` và `terms_set`

**Môi trường:** Elasticsearch development/staging có quyền tạo index. Các index trong lab có tên riêng để tránh tác động dữ liệu nghiệp vụ. Lệnh dùng cú pháp Kibana Dev Tools.

### Bước 1 — Tạo index catalog

~~~http
PUT /catalog-exact-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "status": { "type": "keyword" },
      "category": { "type": "keyword" },
      "price_cents": { "type": "long" },
      "is_public": { "type": "boolean" },
      "tags": { "type": "keyword" }
    }
  }
}
~~~

### Bước 2 — Nạp document

~~~http
POST /catalog-exact-lab/_bulk
{"index":{"_id":"1"}}
{"sku":"SKU-001","status":"active","category":"laptop","price_cents":18990000,"is_public":true,"tags":["java","spring"]}
{"index":{"_id":"2"}}
{"sku":"SKU-002","status":"active","category":"monitor","price_cents":5900000,"is_public":true,"tags":["hardware","display"]}
{"index":{"_id":"3"}}
{"sku":"SKU-003","status":"archived","category":"laptop","price_cents":15990000,"is_public":false,"tags":["java","elasticsearch"]}
{"index":{"_id":"4"}}
{"sku":"SKU-004","status":"active","category":"keyboard","price_cents":1200000,"is_public":true,"tags":["hardware"]}
~~~

Kiểm tra response Bulk: `errors` và từng item phải không có lỗi. Sau đó:

~~~http
POST /catalog-exact-lab/_refresh
GET /catalog-exact-lab/_count
~~~

Kỳ vọng 4 document nếu tất cả item thành công.

### Bước 3 — Thử `term`

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "term": {
      "sku": "SKU-001"
    }
  }
}
~~~

Kỳ vọng document ID 1.

### Bước 4 — Thử `terms` (OR)

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "terms": {
      "category": ["laptop", "keyboard"]
    }
  }
}
~~~

Kỳ vọng ID 1, 3 và 4. ID 3 vẫn khớp vì query này chỉ lọc category, chưa loại trạng thái archived.

### Bước 5 — Kết hợp filter

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        { "terms": { "category": ["laptop", "keyboard"] } },
        { "term": { "is_public": true } }
      ]
    }
  }
}
~~~

Kỳ vọng ID 1 và 4.

### Bước 6 — Tạo index jobs để thử `terms_set`

~~~http
PUT /jobs-exact-lab
{
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "required_skills": { "type": "keyword" },
      "minimum_skill_matches": { "type": "integer" }
    }
  }
}

POST /jobs-exact-lab/_bulk
{"index":{"_id":"job-1"}}
{"title":"Java Backend Engineer","required_skills":["java","spring","elasticsearch"],"minimum_skill_matches":2}
{"index":{"_id":"job-2"}}
{"title":"Platform Engineer","required_skills":["java","python"],"minimum_skill_matches":1}
{"index":{"_id":"job-3"}}
{"title":"Data Engineer","required_skills":["python","spark"],"minimum_skill_matches":2}

POST /jobs-exact-lab/_refresh
~~~

### Bước 7 — Thử ngưỡng theo document

~~~http
GET /jobs-exact-lab/_search
{
  "query": {
    "terms_set": {
      "required_skills": {
        "terms": ["java", "spring", "python"],
        "minimum_should_match_field": "minimum_skill_matches"
      }
    }
  }
}
~~~

Kỳ vọng `job-1` và `job-2`; `job-3` không khớp vì chỉ có `python` trùng nhưng ngưỡng yêu cầu là hai.

### Bước 8 — Thử ngưỡng bằng script

~~~http
GET /jobs-exact-lab/_search
{
  "query": {
    "terms_set": {
      "required_skills": {
        "terms": ["java", "spring", "python"],
        "minimum_should_match_script": {
          "source": "Math.min(params.num_terms, 2)"
        }
      }
    }
  }
}
~~~

Kỳ vọng job-1 và job-2 khi query có ba giá trị và script yêu cầu tối thiểu hai. Kết quả sẽ khác nếu đổi số term hoặc công thức script.

### Bước 9 — Thử terms lookup

~~~http
PUT /access-lists/_doc/team-42
{
  "allowed_skus": ["SKU-001", "SKU-004"]
}
~~~

Nếu index `access-lists` chưa tồn tại, tạo index và mapping phù hợp trước khi ghi document. Sau đó:

~~~http
GET /catalog-exact-lab/_search
{
  "query": {
    "terms": {
      "sku": {
        "index": "access-lists",
        "id": "team-42",
        "path": "allowed_skus"
      }
    }
  }
}
~~~

Kỳ vọng ID 1 và 4.

### Bước 10 — Dọn tài nguyên lab

~~~http
DELETE /catalog-exact-lab
DELETE /article-exact-lab
DELETE /article-exact-lab-v2
DELETE /catalog-normalized-lab
DELETE /jobs-exact-lab
DELETE /access-lists
~~~

Chỉ xóa những index thử nghiệm do bạn tạo trong môi trường phát triển. Nếu một index chưa được tạo trong lab, lệnh tương ứng có thể trả 404; kiểm tra tên và dữ liệu trước khi chạy.

## 14. Tích hợp Java và Spring Data Elasticsearch

Trong Java, cần giữ sự tương ứng giữa kiểu dữ liệu trong entity/mapping và giá trị truyền cho query builder.

### 14.1. DTO/entity và mapping

Ví dụ entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

import java.util.List;

@Document(indexName = "catalog-exact-lab")
public class CatalogDocument {
    @Id
    private String sku;

    @Field(type = FieldType.Keyword)
    private String status;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Long)
    private Long priceCents;

    @Field(type = FieldType.Boolean)
    private Boolean isPublic;

    @Field(type = FieldType.Keyword)
    private List<String> tags;

    // constructors/getters/setters omitted
}
~~~

Đây là ví dụ mapping theo annotation Spring Data Elasticsearch. Chi tiết annotation, package và builder query có thể thay đổi theo version Spring Data/Elasticsearch; đối chiếu dependency thực tế trước khi biên dịch. Mapping được tạo bởi annotation cũng cần được kiểm tra trên index thật bằng `GET /{index}/_mapping`.

### 14.2. Repository method cho exact match đơn giản

Với các trường hợp cơ bản, Spring Data Elasticsearch có thể hỗ trợ derived query theo tên method tùy mapping/version:

~~~java
public interface CatalogRepository
        extends org.springframework.data.elasticsearch.repository.ElasticsearchRepository<CatalogDocument, String> {

    List<CatalogDocument> findByStatus(String status);

    List<CatalogDocument> findByCategoryIn(List<String> categories);
}
~~~

Tên method `findByCategoryIn` thể hiện mục tiêu lọc category theo danh sách. Hãy kiểm tra query thực tế mà framework sinh ra và mapping keyword tương ứng; không giả định mọi method name đều tạo chính xác một `terms` query giống nhau giữa các phiên bản.

### 14.3. Khi cần `terms_set` hoặc terms lookup

Với query đặc thù như `terms_set`, script threshold hoặc terms lookup, có thể dùng Elasticsearch Java API Client thông qua một adapter/service riêng thay vì ép derived repository method.

Pseudocode:

~~~java
// PSEUDOCODE: minh họa cấu trúc truy vấn, không phải builder API cố định.
SearchRequest request = SearchRequest.of(s -> s
    .index("jobs-exact-lab")
    .query(q -> q
        .termsSet(ts -> ts
            .field("required_skills")
            .terms("java", "spring", "python")
            .minimumShouldMatchField("minimum_skill_matches")
        )
    )
);
~~~

Tên builder/overload có thể khác theo phiên bản Java API Client; ví dụ chỉ mô tả cấu trúc. Trong code thực, kiểm tra generated API của dependency đang dùng và test JSON query gửi tới Elasticsearch.

### 14.4. Chuẩn hóa dữ liệu trước khi query

Đối với các field keyword, ứng dụng nên:

- Xác thực danh sách không null theo hợp đồng.
- Loại trùng giá trị khi dùng `terms`/`terms_set`.
- Áp dụng cùng quy tắc casing/Unicode với mapping normalizer.
- Không trim hoặc lowercase mã định danh nếu quy tắc nghiệp vụ yêu cầu phân biệt.
- Giới hạn số term và kích thước request.
- Đảm bảo client không tự quyết định tenant/security filter.

Nếu query được tạo từ input người dùng, không nối chuỗi JSON bằng tay. Dùng builder/serializer để tránh lỗi escaping và injection vào script hoặc query cấu hình.

## 15. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `term` trên title trả rỗng | Field `text` đã phân tích thành token | Dùng `match` hoặc multi-field keyword phù hợp |
| `terms` trả nhiều kết quả hơn mong muốn | `terms` là OR | Dùng `terms_set` hoặc bool AND nếu cần nhiều điều kiện |
| `terms_set` không trả document | Ngưỡng cao, field ngưỡng thiếu/sai hoặc term không chuẩn hóa | Kiểm tra mapping, doc values và input |
| `SKU-001` không khớp `sku-001` | Keyword phân biệt casing mặc định | Dùng normalizer nếu nghiệp vụ không phân biệt hoa/thường |
| `_source` có giá trị nhưng term query không thấy | Field không index, vượt `ignore_above`, sai mapping | Kiểm tra mapping, setting và ingest |
| Terms lookup lỗi không tìm document | Sai index/ID/path/routing hoặc không có `_source` | Đọc document lookup và kiểm tra cấu hình |
| Terms query lỗi khi danh sách lớn | Vượt `index.max_terms_count` hoặc payload quá lớn | Chia batch, terms lookup hoặc đổi mô hình |
| Aggregation không có bucket | Field không phù hợp hoặc không có doc values | Dùng keyword/numeric/date field phù hợp |
| Query exact match dùng nhầm tenant | Tin filter do client gửi | Áp dụng authorization filter ở server |

## 16. Câu hỏi tự kiểm tra

1. `term` và `match` khác nhau thế nào về việc phân tích chuỗi truy vấn?
2. Vì sao `term` trên `keyword` phù hợp với SKU nhưng `term` trên `text` thường không phù hợp để tìm cả câu?
3. `terms` là OR hay AND? Hãy giải thích bằng một mảng keyword.
4. Nếu document có `tags=["java","spring"]`, query `terms(tags, ["python","spring"])` có khớp không?
5. `terms_set` khác `terms` ở điều kiện số lượng match nào?
6. Khi nào dùng `minimum_should_match_field`, khi nào dùng `minimum_should_match_script`?
7. `terms_set` và `bool.minimum_should_match` đếm những đối tượng nào?
8. Normalizer lowercase ảnh hưởng dữ liệu index và giá trị query ra sao?
9. Terms lookup cần điều kiện gì về `_source`, index, ID, path và routing?
10. Vì sao tăng `index.max_terms_count` không phải giải pháp mặc định cho danh sách hàng triệu ID?
11. `null`, field thiếu và mảng rỗng có tạo term để `term` query tìm thấy không?
12. Vì sao exact-match query không thể thay thế cơ chế phân quyền tenant?

### Bài tập tình huống

Một nền tảng tuyển dụng có 500.000 hồ sơ ứng viên. Mỗi hồ sơ chứa danh sách kỹ năng dạng keyword. Nhà tuyển dụng chọn 4 kỹ năng mong muốn; mỗi tin tuyển dụng quy định số kỹ năng tối thiểu phải trùng khác nhau. Hệ thống phải lọc ứng viên theo trạng thái hồ sơ, địa điểm và điều kiện kỹ năng, sau đó sắp xếp theo relevance của phần mô tả.

Hãy thiết kế:

1. Mapping cho `skills`, `minimum_skill_matches`, `status`, `location_code` và các field text.
2. Query `terms_set` dùng ngưỡng theo từng tin tuyển dụng.
3. Bool query kết hợp full-text `match` và các exact filter.
4. Quy tắc loại trùng/chuẩn hóa danh sách kỹ năng.
5. Bộ test cho field rỗng, null, ngưỡng 1/2/4, query list ngắn hơn ngưỡng và kỹ năng viết hoa/thường.
6. Kế hoạch đo p95, số document khớp và relevance top-k trên dữ liệu có nhãn.

Giải thích khi nào dùng terms lookup thay vì gửi 4 kỹ năng từ client, và vì sao query filter không tự bảo đảm người tuyển dụng chỉ được đọc hồ sơ thuộc phạm vi được cấp quyền.

## 17. Tài liệu tham khảo

- [Term query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-term-query) — đối chiếu một term, lưu ý với field text.
- [Terms query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-terms-query) — OR giữa nhiều giá trị, terms lookup và giới hạn số term.
- [Terms set query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-terms-set-query) — ngưỡng tối thiểu bằng field hoặc script.
- [Keyword field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword) — mapping keyword, normalizer, doc values và `ignore_above`.
- [Normalizers](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/normalizer) — chuẩn hóa một token ở index/search time.
- [Bool query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query) — kết hợp must/filter/should/must_not.

**Tiêu chí hoàn thành:** Người học chọn đúng `term` cho một giá trị, `terms` cho OR và `terms_set` cho ngưỡng nhiều giá trị; giải thích được mapping/normalizer ảnh hưởng exact match ra sao; tự chạy được lab REST API, terms lookup và aggregation; và kết hợp exact filter với full-text query mà vẫn giữ phân quyền ở tầng ứng dụng.

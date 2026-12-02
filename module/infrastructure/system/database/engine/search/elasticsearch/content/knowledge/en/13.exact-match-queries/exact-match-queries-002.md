# Query context, filter context và tác động đến _score

Elasticsearch có thể đánh giá một document theo hai câu hỏi khác nhau: **document có thỏa điều kiện không?** và **document phù hợp với truy vấn đến mức nào?** Câu hỏi thứ nhất là trọng tâm của **filter context**; câu hỏi thứ hai thuộc **query context**. Phân biệt hai ngữ cảnh này giúp xây dựng truy vấn chính xác, kiểm soát relevance scoring và tránh tính điểm không cần thiết.

Trong chương **Truy vấn chính xác** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, bài học này giải thích cách Elasticsearch tính và kết hợp `_score`, cách đặt điều kiện vào `must`, `should`, `filter`, `must_not`, cùng những công cụ như `constant_score`, `post_filter`, `function_score` và `_explain`. Kiến thức áp dụng cho tìm kiếm toàn văn, lọc danh mục, Query DSL, relevance scoring, aggregation và các ứng dụng Java/Spring Data Elasticsearch.

## 1. Hai ngữ cảnh truy vấn

| Ngữ cảnh | Câu hỏi | Kết quả | Ví dụ điển hình |
| --- | --- | --- | --- |
| **Query context** | Document phù hợp với truy vấn đến mức nào? | Kiểm tra điều kiện và tính `_score` | `match`, `multi_match`, điều kiện trong `bool.must` hoặc `bool.should` |
| **Filter context** | Document có thỏa điều kiện hay không? | Kết quả đúng/sai, không tính điểm relevance cho điều kiện đó | `term`, `range`, `exists` đặt trong `bool.filter` hoặc `must_not` |

Một query có thể được chạy trong cả hai ngữ cảnh. Ví dụ, `term` là **term-level query**, nhưng nếu đặt trong `must`, nó vẫn nằm trong query context và có thể đóng góp `_score`. Nếu đặt cùng điều kiện trong `filter`, Elasticsearch chỉ dùng nó để xác định document được giữ lại, không dùng điểm của điều kiện đó để xếp hạng.

**Tên query không tự quyết định query context hay filter context. Vị trí query được đặt trong DSL mới quyết định ngữ cảnh.**

### 1.1. Ví dụ dễ hình dung

Giả sử tìm sản phẩm:

- Tên sản phẩm phải liên quan đến từ khóa `tai nghe`.
- Danh mục phải là `audio`.
- Giá không vượt quá 2.000.000.
- Chỉ lấy sản phẩm còn hàng.

Điều kiện về tên sản phẩm có thể cần **xếp hạng**: sản phẩm khớp tên rõ hơn nên đứng trên. Danh mục, khoảng giá và tình trạng hàng chỉ là **điều kiện bắt buộc**: đạt hoặc không đạt, không cần cộng điểm.

~~~mermaid
flowchart TD
    A["Search request"] --> B["Query context"]
    A --> C["Filter context"]
    B --> D["Tên sản phẩm liên quan đến tai nghe"]
    D --> E["Tính _score"]
    C --> F["category = audio"]
    C --> G["price <= 2.000.000"]
    C --> H["in_stock = true"]
    E --> I["Chỉ giữ document qua mọi filter"]
    F --> I
    G --> I
    H --> I
    I --> J["Sắp xếp theo relevance score"]
~~~

Kết quả cuối cùng chỉ chứa document vượt qua các filter; trong số đó, `_score` chủ yếu phản ánh mức độ liên quan của tên sản phẩm.

## 2. Query context: tính mức độ phù hợp

Trong query context, Elasticsearch xác định document có khớp query không và **tính điểm relevance** cho document khớp. Điểm được trả về ở trường `_score` của mỗi hit.

Ví dụ:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  }
}
~~~

`match` phân tích chuỗi tìm kiếm bằng search analyzer của field, sau đó tìm các term phù hợp. Những document khớp có thể nhận `_score` khác nhau tùy tần suất term, độ hiếm của term, độ dài field và thuật toán similarity.

### 2.1. _score không phải xác suất

`_score` là **điểm xếp hạng**, không phải phần trăm xác suất document đúng. Một hit có `_score: 8.2` không có nghĩa là “đúng 82%”; điểm cũng không có thang tối đa cố định để so sánh giữa các truy vấn khác nhau.

Các nguyên tắc cần nhớ:

- Điểm cao hơn thường có nghĩa document được đánh giá liên quan hơn **trong cùng ngữ cảnh truy vấn và tập kết quả**.
- Điểm phụ thuộc query, field, similarity, dữ liệu trong index và các boost được áp dụng.
- Thay đổi dữ liệu hoặc số document có thể làm thay đổi thống kê term và điểm BM25.
- Không nên so sánh trực tiếp `_score` của hai truy vấn độc lập hoặc hai index khác schema như thể chúng cùng một thang đo.
- Nếu cần thứ tự nghiệp vụ ổn định, hãy thiết kế sort hoặc scoring signal rõ ràng thay vì diễn giải `_score` như một chỉ số kinh doanh tuyệt đối.

### 2.2. BM25 và các yếu tố ảnh hưởng điểm

Với field `text`, Elasticsearch thường sử dụng **BM25** làm similarity mặc định. Mô hình này xét những yếu tố như:

- **Term frequency (TF):** term xuất hiện bao nhiêu lần trong field.
- **Inverse document frequency (IDF):** term hiếm trong toàn bộ tập document thường có giá trị phân biệt cao hơn term rất phổ biến.
- **Field length normalization:** độ dài field ảnh hưởng cách đánh giá mật độ term.
- **Boost:** trọng số được gán cho query hoặc field có thể làm thay đổi đóng góp vào score.

Không cần tự tính BM25 bằng tay trong truy vấn thông thường. Điều quan trọng là hiểu vì sao cùng một `match` có thể cho điểm khác nhau giữa hai document.

Ví dụ, truy vấn `match`:

~~~json
{
  "query": {
    "match": {
      "description": "tai nghe bluetooth chống ồn"
    }
  }
}
~~~

Document có nhiều term phù hợp, đặc biệt có những term ít phổ biến, có thể được xếp cao hơn document chỉ chứa một từ chung. Tuy nhiên, BM25 không hiểu ý nghĩa ngữ nghĩa như con người; nếu cần tìm đồng nghĩa hoặc ý định tương tự, cần analyzer/synonym, semantic search hoặc vector search.

### 2.3. Term query cũng có thể tính score

Một nhầm lẫn phổ biến là cho rằng `term` luôn là filter. `term` là query so khớp chính xác với giá trị đã được lập chỉ mục; nó có thể chạy trong query context nếu được đặt trong `must` hoặc `should`.

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        { "term": { "category": "audio" } }
      ]
    }
  }
}
~~~

Ở đây `category` thường được mapping là `keyword`. Điều kiện `term` xác định document khớp chính xác và cũng nằm trong query context. Nếu mục tiêu chỉ là giới hạn danh mục mà không muốn danh mục ảnh hưởng score, đặt điều kiện đó trong `filter`.

## 3. Filter context: kiểm tra đúng/sai

Trong filter context, Elasticsearch chỉ cần biết document có thỏa điều kiện hay không. Filter không đóng góp relevance score vào `_score`.

Ví dụ:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } },
        { "term": { "in_stock": true } }
      ]
    }
  }
}
~~~

Các điều kiện đều bắt buộc. Document có `category=audio`, giá không vượt ngưỡng và `in_stock=true` mới được giữ lại. Vì truy vấn không có clause cần tính điểm, các hit thường có `_score` bằng `0` trong trường hợp chỉ dùng filter context.

### 3.1. Những query thường dùng trong filter context

Các query sau thường phù hợp với filter khi chỉ cần điều kiện:

| Query | Mục đích | Ví dụ |
| --- | --- | --- |
| `term` | Giá trị chính xác | `status = active` |
| `terms` | Một trong nhiều giá trị | `category IN (audio, accessory)` |
| `range` | Khoảng số, ngày hoặc giá trị hỗ trợ range | `price <= 2000000` |
| `exists` | Field có giá trị được lập chỉ mục | `published_at` tồn tại |
| `prefix` | Chuỗi bắt đầu bằng tiền tố | Mã SKU bắt đầu `AUD-` |
| `ids` | ID nằm trong danh sách | Chỉ lấy một tập `_id` |
| `geo_distance` | Trong bán kính địa lý | Cửa hàng cách tọa độ người dùng dưới 5 km |

Đây là các **query DSL** có thể xuất hiện ở nhiều vị trí. Chúng chỉ hoạt động trong filter context khi được đặt trong `bool.filter`, `bool.must_not`, `constant_score.filter` hoặc một vị trí có ngữ nghĩa filter tương ứng.

### 3.2. Filter không có nghĩa là không dùng tài nguyên

Filter context không tính score, nhưng Elasticsearch vẫn phải thực hiện công việc để xác định document thỏa điều kiện. Filter phức tạp, cardinality cao hoặc truy vấn trên quá nhiều shard vẫn có thể tốn CPU, bộ nhớ và I/O.

Một số filter có thể được **node query cache** lưu kết quả theo segment khi phù hợp. Cache không phải cam kết rằng mọi filter đều được cache:

- Việc cache phụ thuộc heuristic, tần suất sử dụng và loại query.
- Query cache hoạt động ở phạm vi node/segment, không phải cache HTTP response theo người dùng.
- Các filter thay đổi liên tục hoặc có cardinality rất cao có thể không đem lại lợi ích cache đáng kể.
- Khi segment thay đổi/merge, cache entry liên quan có thể bị loại bỏ.

Vì vậy, filter thường là lựa chọn tốt cho điều kiện chính xác và có thể tái sử dụng, nhưng không nên kết luận rằng **mọi filter luôn nhanh hơn mọi query**. Hãy đo bằng dữ liệu thực tế và Profile API khi cần.

## 4. Bool query: kết hợp query context và filter context

`bool` query là cách phổ biến để kết hợp nhiều điều kiện. Bốn clause quan trọng:

| Clause | Bắt buộc hay tùy chọn? | Ngữ cảnh | Tác động đến `_score` |
| --- | --- | --- | --- |
| `must` | Phải khớp | Query context | Score của clause được cộng vào score |
| `should` | Tùy `minimum_should_match` và các clause khác | Query context | Có thể tăng score; có thể trở thành điều kiện bắt buộc |
| `filter` | Phải khớp | Filter context | Không đóng góp score |
| `must_not` | Không được khớp | Filter context | Không đóng góp score, dùng để loại document |

### 4.1. Must: bắt buộc và có tính điểm

~~~json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } },
        { "match": { "description": "chống ồn" } }
      ]
    }
  }
}
~~~

Document phải khớp cả hai điều kiện. Score từ các clause `must` phù hợp được kết hợp để xếp hạng. Nếu `description` chỉ là điều kiện tồn tại hoặc giá trị chính xác mà không cần tác động điểm, hãy cân nhắc chuyển nó sang `filter`.

### 4.2. Filter: bắt buộc nhưng không tính điểm

~~~json
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe bluetooth",
            "operator": "and"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "gte": 500000, "lte": 2000000 } } },
        { "term": { "in_stock": true } }
      ]
    }
  }
}
~~~

Đây là mẫu thường dùng cho search sản phẩm: `name` quyết định relevance; danh mục, giá và tình trạng kho giới hạn tập ứng viên.

### 4.3. Should: tăng điểm hoặc trở thành điều kiện

`should` thường dùng cho các tín hiệu bổ sung. Ví dụ, sản phẩm khớp tên là bắt buộc, còn khớp thêm `brand` sẽ được ưu tiên:

~~~json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ],
      "should": [
        { "term": { "brand": { "value": "acme", "boost": 2 } } },
        { "term": { "featured": { "value": true, "boost": 1.5 } } }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

Document không cần khớp `should` để được trả về, nhưng nếu khớp một hoặc nhiều clause thì score có thể tăng. `minimum_should_match: 0` làm rõ rằng hai clause chỉ là tín hiệu ưu tiên.

**Quy tắc mặc định dễ nhầm:**

- Nếu bool query có ít nhất một `should` và **không có** `must` hoặc `filter`, mặc định phải khớp ít nhất một `should`.
- Nếu bool query có `must` hoặc `filter`, mặc định `should` là tùy chọn (`minimum_should_match: 0`).

Để tránh phụ thuộc mặc định, hãy đặt `minimum_should_match` tường minh khi nghiệp vụ quan trọng.

Ví dụ muốn bắt buộc ít nhất một trong hai tín hiệu bổ sung:

~~~json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "should": [
        { "term": { "brand": "acme" } },
        { "term": { "featured": true } }
      ],
      "minimum_should_match": 1
    }
  }
}
~~~

Lúc này document phải khớp `name` và ít nhất một trong hai clause `should`.

### 4.4. Must_not: loại document

~~~json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "must_not": [
        { "term": { "status": "discontinued" } },
        { "term": { "blocked": true } }
      ]
    }
  }
}
~~~

Document khớp `must` nhưng vi phạm một điều kiện `must_not` sẽ bị loại. Các điều kiện `must_not` chạy trong filter context và không trừ điểm của document; chúng chỉ quyết định document có được giữ lại hay không.

## 5. So sánh cùng một điều kiện trong must và filter

Giả sử `category` là `keyword` và truy vấn tên là `match`. Hai request sau có thể trả **cùng tập document**, nhưng ý nghĩa xếp hạng khác nhau.

### Trường hợp A: category trong must

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } },
        { "term": { "category": "audio" } }
      ]
    }
  }
}
~~~

Điều kiện `category` chạy trong query context và có thể đóng góp score. Một giá trị category khớp chính xác vẫn có thể tác động điểm, dù về nghiệp vụ nó chỉ là điều kiện lọc.

### Trường hợp B: category trong filter

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "filter": [
        { "term": { "category": "audio" } }
      ]
    }
  }
}
~~~

Điều kiện danh mục vẫn bắt buộc, nhưng không ảnh hưởng `_score`. Nếu hai sản phẩm cùng liên quan đến `tai nghe`, điểm của chúng được quyết định bởi phần query tính điểm chứ không phải việc category khớp.

**Kết luận thực hành:** đặt điều kiện vào `filter` khi chỉ cần đúng/sai; đặt vào `must`/`should` khi muốn mức độ khớp đóng góp vào relevance. Đừng chọn vị trí chỉ dựa trên việc query là `term` hay `match`.

## 6. constant_score: filter nhưng gán điểm cố định

Có trường hợp muốn lọc chính xác nhưng vẫn cần tất cả document phù hợp nhận một mức điểm giống nhau. Dùng **`constant_score`**:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "constant_score": {
      "filter": {
        "term": {
          "category": "audio"
        }
      },
      "boost": 2.0
    }
  }
}
~~~

Tất cả document khớp filter nhận `_score` cố định theo `boost` (trong ví dụ là 2.0). Đây là cách biến một điều kiện filter thành một tín hiệu điểm đồng đều, không phải BM25 relevance của term.

Có thể kết hợp `constant_score` với query khác trong `bool.should`:

~~~json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ],
      "should": [
        {
          "constant_score": {
            "filter": {
              "term": { "featured": true }
            },
            "boost": 2.0
          }
        }
      ]
    }
  }
}
~~~

Sản phẩm được đánh dấu `featured` nhận thêm điểm cố định, còn mức liên quan của tên vẫn do `match` đánh giá. Hãy dùng boost có chủ đích; một giá trị quá lớn có thể khiến tín hiệu nghiệp vụ lấn át relevance văn bản.

## 7. post_filter: lọc hit sau khi tính aggregation

`post_filter` là một thành phần ở cấp Search API, có mục đích khác `bool.filter`:

- `query.bool.filter` giới hạn tập document được dùng cho **cả hits và aggregations**.
- `post_filter` chỉ lọc **hits sau khi aggregation đã được tính**; nó không làm thay đổi bucket aggregation.

Ví dụ trang thương mại điện tử muốn hiển thị bộ lọc facet theo tất cả sản phẩm khớp từ khóa, nhưng danh sách hit chỉ hiển thị sản phẩm màu đen:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ],
      "filter": [
        { "term": { "status": "active" } }
      ]
    }
  },
  "aggs": {
    "colors": {
      "terms": {
        "field": "color"
      }
    }
  },
  "post_filter": {
    "term": {
      "color": "black"
    }
  }
}
~~~

Trong ví dụ:

1. Query và filter xác định tập sản phẩm active khớp `tai nghe bluetooth`.
2. Aggregation `colors` tính phân bố màu trên tập đó.
3. `post_filter` chỉ giữ hit màu đen trong danh sách kết quả.

Nếu đưa `color=black` vào `query.bool.filter`, aggregation `colors` cũng chỉ thấy màu đen và không thể hiển thị đầy đủ các lựa chọn màu còn lại.

`post_filter` không phải cách thay thế `bool.filter` cho mọi truy vấn. Nó có thể làm kết quả hit và aggregation dựa trên hai tập document khác nhau; hãy dùng khi giao diện facet thực sự cần hành vi đó.

## 8. Kết hợp scoring với tín hiệu nghiệp vụ

Trong thực tế, relevance không chỉ phụ thuộc văn bản. Một ứng dụng có thể muốn ưu tiên sản phẩm còn hàng, nổi bật, mới cập nhật hoặc có mức phổ biến cao. Có nhiều cách kết hợp tín hiệu, cần phân biệt **điều kiện lọc** với **tín hiệu xếp hạng**.

| Nhu cầu | Cách biểu diễn |
| --- | --- |
| Chỉ lấy sản phẩm còn hàng | `bool.filter` với `in_stock=true` |
| Loại sản phẩm bị chặn | `bool.must_not` với `blocked=true` |
| Ưu tiên thương hiệu cụ thể | `bool.should` với boost phù hợp |
| Cộng một mức điểm cố định cho sản phẩm featured | `constant_score` trong `should` |
| Điều chỉnh score theo popularity/recency | `function_score` hoặc `script_score` khi cần |
| Bắt buộc thuộc một phân khúc khách hàng | Filter hoặc security/authorization phù hợp; không dùng score thay quyền truy cập |

### 8.1. function_score

`function_score` cho phép điều chỉnh score của query bằng một hoặc nhiều hàm, chẳng hạn `field_value_factor`, decay function hoặc script. Ví dụ muốn kết hợp relevance tên sản phẩm với popularity:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            { "match": { "name": "tai nghe bluetooth" } }
          ],
          "filter": [
            { "term": { "in_stock": true } }
          ]
        }
      },
      "field_value_factor": {
        "field": "popularity",
        "modifier": "log1p",
        "factor": 1.0,
        "missing": 0
      },
      "boost_mode": "sum",
      "max_boost": 5
    }
  }
}
~~~

Ở đây:

- Query bên trong vẫn tìm theo tên và lọc sản phẩm còn hàng.
- `field_value_factor` lấy giá trị `popularity` để tạo tín hiệu điểm.
- `modifier: log1p` giảm mức tăng quá mạnh của giá trị lớn.
- `boost_mode: sum` cộng điểm hàm vào điểm query theo cấu hình.
- `max_boost` giới hạn điểm đóng góp tối đa của function.

Ví dụ chỉ mang tính minh họa; phải xác định dữ liệu `popularity` không âm và có mapping numeric phù hợp. Nếu dùng `script_score`, chi phí CPU có thể cao; nên tránh tính toán script phức tạp cho tập document quá lớn.

### 8.2. Không dùng score để thay thế filter hoặc phân quyền

Nếu sản phẩm hết hàng không được phép xuất hiện, hãy đặt điều kiện `in_stock=true` trong filter. Không chỉ giảm score của sản phẩm hết hàng rồi hy vọng nó rơi khỏi top kết quả: khi số document còn hàng ít hoặc `size` lớn, sản phẩm đó vẫn có thể được trả về.

Tương tự, quyền truy cập dữ liệu của tenant, người dùng hoặc vai trò phải được bảo vệ bằng authorization và cơ chế bảo mật phù hợp. `boost: 0`, score âm hoặc `must_not` không thay thế chính sách truy cập an toàn.

## 9. Ảnh hưởng của filter và query tới hiệu năng

Filter context có thể giảm công việc tính relevance và cho phép sử dụng query cache khi phù hợp. Query context phải tính điểm cho các document khớp, nhưng không phải query context nào cũng đắt: một số term query đơn giản có thể thực thi rất hiệu quả.

| Tình huống | Tác động thường gặp | Lưu ý |
| --- | --- | --- |
| Nhiều điều kiện chính xác lặp lại trong `filter` | Có thể tận dụng query cache | Không bảo đảm cache; đo theo tần suất và cardinality |
| Full-text `match` trong `must` | Tính relevance score | Phù hợp khi cần xếp hạng văn bản |
| Đưa mọi điều kiện vào `must` | Nhiều clause có thể đóng góp score ngoài ý muốn | Chuyển điều kiện đúng/sai sang filter |
| Dùng `must_not` cho điều kiện loại trừ | Loại document mà không cộng/trừ score | Filter phức tạp vẫn có chi phí |
| Sort theo field thay vì relevance | Elasticsearch có thể không tính score nếu không cần | Dùng `track_scores: true` nếu cần trả score khi sort field |
| `script_score` trên tập lớn | Có thể tốn CPU | Thu hẹp candidate set bằng query/filter trước |

### 9.1. Sort theo field và _score

Mặc định, kết quả search thường được sắp theo `_score` giảm dần. Nếu yêu cầu sort theo field:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "sort": [
    { "price": "asc" }
  ]
}
~~~

Elasticsearch ưu tiên sort theo `price`; `_score` có thể không được tính và response có thể hiển thị `_score: null`. Nếu cần sort theo giá nhưng vẫn muốn xem score trong response:

~~~json
{
  "track_scores": true,
  "sort": [
    { "price": "asc" }
  ]
}
~~~

`track_scores` yêu cầu tính score để trả kèm; nó **không đổi thứ tự sort** đã khai báo. Nếu cần giá là tiêu chí chính nhưng score là tiêu chí phụ, khai báo thêm sort theo `_score` sau `price` theo thứ tự ưu tiên mong muốn.

### 9.2. Đừng lạm dụng minimum_should_match

`minimum_should_match` có thể làm truy vấn chính xác hơn nhưng cũng giảm recall nếu đặt quá cao. Ví dụ query gồm 5 term mà yêu cầu tất cả 5 term khớp sẽ loại document có nội dung tốt nhưng thiếu một từ. Hãy chọn theo ngôn ngữ, độ dài query, analyzer và chất lượng dữ liệu.

### 9.3. Profile API và query cache

Khi cần điều tra, có thể dùng:

~~~http
GET /products/_search
Content-Type: application/json

{
  "profile": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  }
}
~~~

Profile API cung cấp thông tin chi tiết về quá trình thực thi query và có overhead; không bật thường trực trên mọi request production. Để xem vì sao một document nhận score cụ thể, dùng `_explain` ở phần tiếp theo.

## 10. Giải thích _score bằng Explain API

Nếu một document đứng quá cao hoặc quá thấp trong kết quả, có thể dùng Explain API:

~~~http
GET /products/_explain/p-1001
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  }
}
~~~

Response có trường `matched` và cây `explanation` mô tả cách tính điểm, gồm những thành phần như term weight, IDF, term frequency, field length hoặc boost tùy query và phiên bản. Nó hữu ích để tìm hiểu vì sao document được match và score được tạo ra thế nào.

Các lưu ý:

- `_explain` giải thích **một document** cho một query; không thay thế benchmark hay đánh giá relevance trên tập lớn.
- Nếu document không match, `matched` có thể là `false`.
- Cây explanation có thể dài; hãy đọc từ tổng score xuống các thành phần con.
- Explain có chi phí và thường dùng để debug, không phải endpoint cần gọi cho mọi kết quả trong giao diện.

### 10.1. Debug tên field và mapping

Nếu một `term` không khớp, trước khi xem score hãy kiểm tra:

1. Field là `keyword`, numeric, boolean, date hay `text`?
2. Nếu là `text`, analyzer đã biến giá trị thành token nào?
3. Query dùng `term` hay `match` có đúng ngữ nghĩa không?
4. Field có được index không, hay chỉ nằm trong `_source`?
5. Document đã refresh để Search API thấy chưa?

Một truy vấn không match không thể được “sửa” bằng cách tăng boost. **Đúng tập document trước, xếp hạng sau.**

## 11. Lab: tách điều kiện lọc khỏi điều kiện tính điểm

Tạo index thử nghiệm có dữ liệu sản phẩm:

~~~http
PUT /products-score-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": { "type": "text" },
      "brand": { "type": "keyword" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "in_stock": { "type": "boolean" },
      "featured": { "type": "boolean" },
      "popularity": { "type": "integer" },
      "status": { "type": "keyword" }
    }
  }
}
~~~

Lập chỉ mục ba document:

~~~http
PUT /products-score-lab/_doc/p-1?refresh=wait_for
{
  "name": "Tai nghe Bluetooth chống ồn",
  "brand": "acme",
  "category": "audio",
  "price": 1290000,
  "in_stock": true,
  "featured": true,
  "popularity": 80,
  "status": "active"
}
~~~

~~~http
PUT /products-score-lab/_doc/p-2?refresh=wait_for
{
  "name": "Tai nghe có dây",
  "brand": "other",
  "category": "audio",
  "price": 390000,
  "in_stock": true,
  "featured": false,
  "popularity": 20,
  "status": "active"
}
~~~

~~~http
PUT /products-score-lab/_doc/p-3?refresh=wait_for
{
  "name": "Tai nghe Bluetooth gaming",
  "brand": "acme",
  "category": "gaming",
  "price": 1890000,
  "in_stock": false,
  "featured": true,
  "popularity": 95,
  "status": "active"
}
~~~

### Bước 1. Chỉ dùng query context

~~~http
GET /products-score-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  }
}
~~~

Quan sát `_score` của các hit. `p-1` và `p-3` có tên chứa cả cụm term; `p-2` chỉ có một phần. Điểm cụ thể phụ thuộc BM25 và thống kê của index, không nên gắn một con số cố định cho bài lab.

### Bước 2. Chuyển category sang filter

~~~http
GET /products-score-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe bluetooth",
            "operator": "and"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "in_stock": true } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  }
}
~~~

Kết quả kỳ vọng chỉ còn `p-1`: `p-3` bị loại vì không còn hàng và sai category; `p-2` bị loại vì không chứa đủ cả ba term theo `operator: "and"`. Điều kiện filter không đóng góp vào score.

### Bước 3. Đưa category vào must để quan sát thay đổi score

~~~http
GET /products-score-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe bluetooth",
            "operator": "and"
          }
        },
        { "term": { "category": "audio" } },
        { "term": { "in_stock": true } }
      ],
      "filter": [
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  }
}
~~~

Tập document có thể tương đương bước 2, nhưng các term `category` và `in_stock` cũng chạy trong query context và có thể đóng góp vào `_score`. So sánh `_score` để quan sát sự khác nhau; đừng kỳ vọng điểm luôn tăng đúng một lượng cố định.

### Bước 4. Thêm should để ưu tiên thương hiệu

~~~http
GET /products-score-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe bluetooth",
            "operator": "and"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "in_stock": true } }
      ],
      "should": [
        { "term": { "brand": { "value": "acme", "boost": 2 } } },
        { "term": { "featured": { "value": true, "boost": 1.5 } } }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

`p-1` vừa match tên, vừa có brand `acme` và `featured=true`, nên có thể được tăng điểm. Nếu thay `minimum_should_match` thành `1`, ít nhất một trong hai tín hiệu trở thành điều kiện bắt buộc.

### Bước 5. Dùng Explain để phân tích một document

~~~http
GET /products-score-lab/_explain/p-1
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe bluetooth",
            "operator": "and"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "in_stock": true } }
      ]
    }
  }
}
~~~

Đọc `matched`, `value` và các node con trong `explanation`. Query `name` có đóng góp điểm; filter chỉ giới hạn document có thể được trả về.

## 12. Tích hợp trong Java và Spring Data Elasticsearch

Khi dùng Elasticsearch Java API Client hoặc Spring Data Elasticsearch, nguyên tắc không đổi: **cấu trúc Query DSL quyết định ngữ cảnh**. Hãy đặt full-text trong `must`/`should` khi cần relevance, và điều kiện chính xác trong `filter`/`must_not` khi chỉ cần đúng/sai.

Ví dụ với Java API Client (giả sử `client` đã cấu hình và DTO `ProductDoc` tồn tại):

~~~java
import co.elastic.clients.elasticsearch._types.FieldValue;

var response = client.search(s -> s
        .index("products-score-lab")
        .query(q -> q.bool(b -> b
            .must(m -> m.match(mm -> mm
                .field("name")
                .query("tai nghe bluetooth")
            ))
            .filter(f -> f.term(t -> t
                .field("category")
                .value(FieldValue.of("audio"))
            ))
            .filter(f -> f.term(t -> t
                .field("in_stock")
                .value(FieldValue.of(true))
            ))
        )),
    ProductDoc.class
);
~~~

Đoạn code minh họa cách xây `bool.must` và `bool.filter`; tên builder/import cụ thể phụ thuộc phiên bản Java API Client. Với Spring Data Elasticsearch, có thể xây `CriteriaQuery`/`NativeQuery` tương ứng và thực thi qua `ElasticsearchOperations`; khi cần DSL phức tạp, `NativeQuery` thường giúp biểu đạt trực tiếp các clause bool và scoring.

Không nên chỉ dựa vào abstraction repository nếu nó che khuất ngữ nghĩa scoring cần kiểm soát. Hãy kiểm tra query JSON thực tế được gửi, chạy cùng dataset kiểm thử và đánh giá top-k, `_score`, latency.

## 13. Lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Đặt mọi điều kiện vào `must` | Các điều kiện lọc có thể đóng góp score ngoài ý muốn | Chuyển điều kiện đúng/sai sang `filter` |
| Nghĩ `term` luôn chạy trong filter context | Hiểu sai `_score` khi term nằm trong `must` | Xác định context theo vị trí trong DSL |
| Dùng `should` mà không đặt `minimum_should_match` | Clause có thể chỉ là tùy chọn khi có `must`/`filter` | Đặt rõ số clause tối thiểu cần khớp |
| Dùng filter cho tín hiệu cần ranking | Document không được tăng điểm theo tín hiệu mong muốn | Đưa tín hiệu sang `should`/scoring function |
| Dùng score để loại dữ liệu không được phép | Có thể vẫn trả document ở vị trí thấp | Dùng filter và authorization đúng mục đích |
| Coi `_score` là xác suất | Diễn giải sai mức độ tin cậy | Xem score là thước đo xếp hạng tương đối |
| Nghĩ mọi filter đều được cache | Kỳ vọng sai về hiệu năng | Đo query cache, cardinality và workload |
| Dùng `post_filter` thay `bool.filter` | Aggregation và hits có thể dựa trên tập dữ liệu không như mong muốn | Chỉ dùng post_filter khi cần facet độc lập |
| Sort theo field nhưng vẫn mong `_score` luôn có | Score có thể không được tính | Bật `track_scores` khi thật sự cần |
| Dùng `script_score` trên tập ứng viên lớn | Tăng CPU và latency | Thu hẹp candidate set trước, benchmark script |

## 14. Bài tập tự kiểm tra

1. Một truy vấn có `must: match(name)` và `filter: term(category)`. Điều kiện nào ảnh hưởng `_score`? Vì sao?
2. Nếu chuyển `term(category)` từ `filter` sang `must`, tập kết quả có nhất thiết đổi không? `_score` có thể thay đổi như thế nào?
3. Một bool query có hai `should` nhưng không có `must` hoặc `filter`. Mặc định có cần khớp ít nhất một `should` không? Điều gì xảy ra nếu thêm `filter` mà không đặt `minimum_should_match`?
4. Giải thích vì sao `must_not` không làm score bị trừ điểm mà vẫn có thể loại document khỏi kết quả.
5. Khi nào nên dùng `constant_score` thay vì một `term` trong `must`?
6. Một trang sản phẩm cần hiển thị facet màu đầy đủ nhưng chỉ hiển thị hit màu đen. Vì sao `post_filter` phù hợp hơn việc đưa màu đen vào `query.bool.filter`?
7. Vì sao `_score: 8.2` không thể được diễn giải là xác suất 82%? Nêu ít nhất hai yếu tố làm score thay đổi.
8. Nếu sort theo `price` tăng dần nhưng vẫn muốn đọc `_score`, cần bật tham số nào? Tham số đó có đổi thứ tự sort không?
9. Một sản phẩm hết hàng không được phép hiển thị. Vì sao chỉ giảm boost của nó là sai thiết kế?
10. Dùng Explain API để so sánh score của hai document; chỉ ra đóng góp của query text, boost và các clause filter.

## 15. Tổng kết

**Query context** dùng để đánh giá mức độ phù hợp và tạo `_score`; **filter context** dùng để xác định document có thỏa điều kiện mà không cộng điểm relevance. Trong `bool`, `must` và `should` chạy ở query context; `filter` và `must_not` chạy ở filter context. `should` có thể là tùy chọn hoặc bắt buộc tùy `minimum_should_match` và các clause còn lại.

Đặt full-text query ở nơi cần xếp hạng, điều kiện chính xác ở filter, và chỉ dùng `constant_score`/`function_score` khi muốn kiểm soát rõ tín hiệu điểm. Dùng `post_filter` khi cần lọc hit sau aggregation; dùng `_explain` và Profile API để điều tra kết quả, đồng thời đo hiệu năng thay vì giả định mọi filter đều miễn phí.

Khi hiểu đúng hai ngữ cảnh, người học có thể xây dựng truy vấn chính xác và relevance tốt hơn cho Elasticsearch, từ ứng dụng Java/Spring Data đến hệ thống tìm kiếm có aggregation, dữ liệu lớn và vector search.

### Tài liệu tham khảo

- [Elasticsearch – Query and filter context](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-filter-context)
- [Elasticsearch – Boolean query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query)
- [Elasticsearch – Constant score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-constant-score-query)
- [Elasticsearch – Function score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-function-score-query)
- [Elasticsearch – Post filter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/filter-search-results)
- [Elasticsearch – Explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-explain)
- [Elasticsearch – Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile)
- [Elasticsearch – Similarity settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/similarity)

# Function Score với trọng số, field_value_factor và decay

## 1. Bối cảnh và mục tiêu

Một truy vấn full-text có thể tìm đúng sản phẩm nhưng thứ tự kết quả chưa phản ánh mục tiêu kinh doanh hoặc nhu cầu người dùng. Hai sản phẩm cùng khớp cụm “máy xay cà phê” có thể khác nhau về độ phổ biến, thời gian cập nhật, mức giá, đánh giá hoặc mức độ phù hợp với một danh mục ưu tiên. Elasticsearch tính relevance score từ query, nhưng đôi khi cần kết hợp thêm tín hiệu có cấu trúc để xếp hạng.

`function_score` cho phép thay đổi điểm của document bằng một hoặc nhiều hàm tính điểm. Ba nhóm thường gặp trong bài này:

- **`weight`:** cộng một trọng số cố định cho document thỏa điều kiện filter.
- **`field_value_factor`:** biến giá trị số trong document như popularity, rating hoặc số lượt bán thành tín hiệu điểm.
- **Decay functions:** giảm điểm theo khoảng cách từ một mốc, ví dụ thời gian kể từ ngày xuất bản, khoảng cách địa lý hoặc độ lệch khỏi một mức giá mong muốn.

Các hàm này bổ sung tín hiệu cho truy vấn. Chúng không tự hiểu “sản phẩm tốt”, “mới nhất” hay “gần người dùng”; người thiết kế phải xác định ý nghĩa nghiệp vụ, thang giá trị và cách kết hợp điểm.

Bài thuộc chương **Điểm và xếp hạng** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation, vector search; đồng thời thực hành shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Giải thích vị trí của `function_score` trong quá trình xếp hạng.
2. Phân biệt trọng số cố định, tín hiệu số và hàm suy giảm theo khoảng cách.
3. Dùng `field_value_factor` với `factor`, `modifier` và `missing` đúng cách.
4. Chọn `gauss`, `exp` hoặc `linear` cho decay theo ngày, số hoặc địa lý.
5. Phân biệt `score_mode` và `boost_mode` khi có nhiều hàm.
6. Thiết kế mapping, truy vấn REST và kiểm tra điểm bằng `_explain`.
7. Đánh giá thay đổi ranking bằng tập query đại diện, relevance metrics và latency.

> **Phạm vi:** Ví dụ dùng Elasticsearch Query DSL và Kibana Dev Tools Console. Điểm số cụ thể phụ thuộc query, dữ liệu, shard và phiên bản. Các con số boost/decay trong bài chỉ là điểm khởi đầu để thử nghiệm, không phải công thức xếp hạng chung cho mọi ứng dụng.

## 2. Relevance score và Function Score

### 2.1. Query score là tín hiệu nền

Một full-text query như:

~~~http
GET /products/_search
{
  "query": {
    "match": {
      "title": "máy xay cà phê"
    }
  }
}
~~~

có thể trả về mỗi hit với `_score`. Điểm này thể hiện mức độ document phù hợp với query theo thuật toán scoring và cấu hình field/index. Nó thường chịu ảnh hưởng bởi term frequency, inverse document frequency, field length và các yếu tố của query.

`_score` không phải xác suất, phần trăm hay thứ hạng tuyệt đối có thể so sánh tùy tiện giữa mọi query. Một document đạt 8.2 trong query A không nhất thiết tốt hơn document đạt 5.4 trong query B.

### 2.2. Khi nào cần Function Score?

Giả sử query “máy xay cà phê” khớp ba sản phẩm:

| Sản phẩm | Query relevance | Popularity | Ngày cập nhật |
|---|---:|---:|---|
| P-101 | Cao | 120 | Hôm qua |
| P-102 | Rất cao | 8 | 90 ngày trước |
| P-103 | Trung bình | 900 | 5 ngày trước |

Nếu chỉ dựa vào full-text relevance, P-102 có thể đứng đầu dù sản phẩm ít được quan tâm và đã lâu không cập nhật. Nếu chỉ sắp xếp popularity giảm dần, P-103 có thể đứng đầu dù nội dung chỉ khớp một phần. Function Score cho phép kết hợp nhiều tín hiệu mà vẫn giữ query relevance làm nền.

Các tín hiệu có thể là:

- **Editorial/business rule:** ưu tiên một thương hiệu hoặc danh mục cụ thể.
- **Popularity:** lượt xem, lượt mua hoặc số tương tác đã chuẩn hóa.
- **Freshness:** ưu tiên nội dung mới, nhưng giảm dần theo thời gian.
- **Distance:** ưu tiên cửa hàng gần vị trí người dùng.
- **Price preference:** ưu tiên mức giá gần ngân sách/mức giá tham chiếu.

Chỉ đưa vào score những tín hiệu có ý nghĩa cho mục tiêu tìm kiếm. Quy tắc phân quyền, trạng thái không được hiển thị và điều kiện tenant nên là filter bắt buộc ở backend, không nên “trừ điểm” để ẩn kết quả.

### 2.3. Cấu trúc tổng quát của `function_score`

~~~json
{
  "query": {
    "match": {
      "title": "máy xay cà phê"
    }
  },
  "functions": [
    {
      "filter": {
        "term": {
          "category": "coffee-grinder"
        }
      },
      "weight": 2
    },
    {
      "field_value_factor": {
        "field": "popularity",
        "factor": 1,
        "modifier": "log1p",
        "missing": 0
      }
    },
    {
      "gauss": {
        "updated_at": {
          "origin": "2026-11-29T00:00:00Z",
          "scale": "30d",
          "offset": "0d",
          "decay": 0.5
        }
      }
    }
  ],
  "score_mode": "sum",
  "boost_mode": "sum"
}
~~~

Cấu trúc này có hai lớp:

1. `query` chọn document ứng viên và tạo điểm query ban đầu.
2. `functions` tính điểm bổ sung cho document; `score_mode` kết hợp các hàm, còn `boost_mode` kết hợp kết quả đó với query score.

Ví dụ dùng ngày cố định để kết quả lab có thể lặp lại. Trong ứng dụng thật, `origin` của decay theo thời gian có thể dùng `now` nếu muốn mốc thay đổi theo lúc query.

### 2.4. Function Score không thay thế query/filter

`function_score` chỉ tính điểm cho những document được query bên trong chọn ra. Nếu query match không chọn document, một hàm popularity cao cũng không tự làm document xuất hiện.

Ví dụ giới hạn kết quả đang hoạt động:

~~~json
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "máy xay cà phê"
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  }
}
~~~

Đây là nơi đặt điều kiện phải thỏa mãn. Function Score nên dùng để **xếp hạng trong tập ứng viên hợp lệ**. Không dựa vào score thấp để thực thi quyền truy cập hoặc che dữ liệu.

## 3. `weight`: trọng số cố định theo điều kiện

### 3.1. Một filter, một trọng số

`weight` tạo ra một giá trị điểm cố định cho document thỏa filter:

~~~http
GET /products/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "máy xay cà phê"
        }
      },
      "functions": [
        {
          "filter": {
            "term": {
              "category": "coffee-grinder"
            }
          },
          "weight": 3
        }
      ],
      "boost_mode": "sum"
    }
  }
}
~~~

Document thuộc category `coffee-grinder` nhận thêm trọng số 3 theo cách kết hợp mặc định của function trong cấu hình này. Document không thỏa filter không nhận function đó.

Filter trong từng function chỉ quyết định function có được áp dụng hay không; nó không tạo điểm relevance như một query scoring clause. Đây là cách biểu đạt rõ ràng cho các rule như “ưu tiên dòng sản phẩm chính hãng” hoặc “ưu tiên nội dung biên tập”.

### 3.2. Phân biệt query boost và function weight

| Cơ chế | Phạm vi | Mục đích |
|---|---|---|
| `boost` trên query clause | Điều chỉnh đóng góp của một nhánh query | Ưu tiên match theo nội dung/trường |
| `weight` trong function | Nhân score của function; nếu đứng một mình thì chính weight là score | Ưu tiên theo rule hoặc điều chỉnh độ mạnh của một tín hiệu |
| `field_value_factor` | Tính từ giá trị số của từng document | Phản ánh popularity, rating, số lượt bán |
| Decay | Tính từ khoảng cách tới origin | Freshness, distance hoặc độ gần một mốc |

Không cộng weight tùy tiện vào query chỉ để “đẩy một nhóm lên đầu”. Hãy xác định độ lớn điểm so với query score thực tế, sau đó kiểm tra ranking trên nhiều query.

### 3.3. Nhiều rule weight

~~~http
GET /products/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "cà phê"
        }
      },
      "functions": [
        {
          "filter": {
            "term": {
              "brand_tier": "premium"
            }
          },
          "weight": 2
        },
        {
          "filter": {
            "term": {
              "is_featured": true
            }
          },
          "weight": 4
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum"
    }
  }
}
~~~

Với `score_mode: sum`, các function score được kết hợp bằng phép cộng. Một document vừa premium vừa featured có thể nhận cả hai trọng số. Nếu dùng `max`, chỉ function có điểm cao nhất đóng góp; `first` dùng function khớp đầu tiên theo thứ tự; `avg` và `multiply` có semantics riêng. Nếu một function có cả `weight` và hàm tính điểm, weight nhân với điểm do hàm đó tạo ra. Khi `score_mode=avg`, Elasticsearch dùng trung bình có trọng số nếu các function có weight.

Khi có nhiều rule, thứ tự functions có ý nghĩa với `first`; với các mode khác, cần hiểu cách function không áp dụng được xử lý và kết quả kết hợp. Không nên xếp rule theo thứ tự ngẫu nhiên nếu policy phụ thuộc thứ tự.

### 3.4. Khi nào dùng weight?

- Nhãn biên tập như featured, sponsored hoặc premium.
- Quy tắc ưu tiên theo danh mục/loại nội dung.
- Một nhóm document cần boost cố định theo policy đã được sản phẩm xác nhận.
- Thử nghiệm A/B một trọng số mà không cần biến đổi field số.

Trọng số cố định có thể lấn át relevance nếu quá lớn. Với nội dung tài trợ hoặc ưu tiên thương mại, cần tuân theo quy tắc hiển thị/nhãn minh bạch của sản phẩm và không biến boost thành cơ chế che giấu kết quả không phù hợp.

## 4. `field_value_factor`: tính điểm từ field số

### 4.1. Ý tưởng và công thức khái niệm

`field_value_factor` đọc một giá trị số từ document, nhân với `factor` rồi áp dụng `modifier`:

\[
v = field\_value \times factor
\]

\[
function\_score = modifier(v)
\]

Giá trị function sau đó được kết hợp với các function khác qua `score_mode` và với query score qua `boost_mode`.

Ví dụ:

~~~http
GET /products/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "máy xay cà phê"
        }
      },
      "field_value_factor": {
        "field": "popularity",
        "factor": 1,
        "modifier": "log1p",
        "missing": 0
      },
      "boost_mode": "sum"
    }
  }
}
~~~

Với popularity lớn, `log1p` nén chênh lệch để một sản phẩm có hàng triệu lượt xem không dễ áp đảo mọi tín hiệu khác. Đây là lý do field_value_factor thường hữu ích hơn dùng raw popularity trực tiếp.

### 4.2. `factor` và `modifier`

`factor` nhân vào giá trị field trước khi áp dụng modifier. Các modifier phổ biến:

| Modifier | Ý nghĩa khái niệm | Lưu ý |
|---|---|---|
| `none` | Giữ giá trị đã nhân factor | Giá trị lớn có thể lấn át |
| `log` | Logarit cơ số 10 | Đầu vào phải phù hợp miền xác định; giá trị không dương gây vấn đề |
| `log1p` | Logarit cơ số 10 của 1 + giá trị | Thích hợp với số không âm, nén độ lớn |
| `log2p` | Logarit cơ số 10 của 2 + giá trị | Tăng độ dịch chuyển ở vùng thấp |
| `ln` | Logarit tự nhiên | Cần đầu vào dương |
| `ln1p` | Log tự nhiên của 1 + giá trị | Thích hợp với số không âm |
| `ln2p` | Log tự nhiên của 2 + giá trị | Biến đổi vùng thấp |
| `square` | Bình phương | Khuếch đại chênh lệch lớn |
| `sqrt` | Căn bậc hai | Nén chênh lệch |
| `reciprocal` | Nghịch đảo | Cần tránh mẫu số bằng 0 |

Các log có thể tạo giá trị âm hoặc không hợp lệ nếu dữ liệu không nằm trong miền phù hợp. Score Elasticsearch phải không âm; hãy kiểm tra dữ liệu trước khi chọn modifier. Với popularity/count không âm, `log1p` thường là điểm bắt đầu dễ kiểm soát.

### 4.3. `missing` xử lý document thiếu field

Nếu document không có field `popularity`, cấu hình `missing` chỉ định giá trị thay thế khi tính function:

~~~json
{
  "field_value_factor": {
    "field": "popularity",
    "factor": 1,
    "modifier": "log1p",
    "missing": 0
  }
}
~~~

Ở đây document thiếu popularity được tính như giá trị 0 trước modifier. Điều đó không có nghĩa document bị loại khỏi kết quả. Nó chỉ ảnh hưởng function score.

Chọn missing theo nghĩa nghiệp vụ:

- Thiếu popularity có thể coi như 0 lượt tương tác.
- Thiếu rating không nhất thiết đồng nghĩa rating 0 sao; có thể không áp dụng rating function hoặc dùng giá trị trung tính.
- Thiếu số lượng tồn kho không nên tự động coi là còn hàng.
- Thiếu ngày xuất bản cần policy riêng cho freshness.

Không dùng cùng một missing value cho mọi field chỉ vì query không lỗi.

### 4.4. Kiểu dữ liệu và doc values

Field nên có kiểu số phù hợp như `integer`, `long`, `float`, `double` hoặc kiểu số được hỗ trợ tương ứng; doc values thường cần thiết cho truy cập giá trị hiệu quả. Không dùng field `text` đã phân tích để tính field_value_factor.

Với field nhiều giá trị, `field_value_factor` chỉ sử dụng một giá trị theo semantics của API (không phải phép cộng/tổng hợp toàn bộ mảng). Nếu nghiệp vụ cần max/avg/sum của một mảng, hãy tạo field aggregate riêng trong pipeline hoặc dùng cách scoring phù hợp khác.

Nên chuẩn hóa field số từ ingestion:

- `popularity_30d` có thể là lượt tương tác trong 30 ngày, không phải tổng mọi thời gian.
- `rating_avg` nên có miền xác định, ví dụ 0–5.
- `sales_count` nên là số nguyên không âm.
- `price_vnd` phải nhất quán đơn vị tiền tệ.

Không trộn lượt xem, lượt mua và đánh giá vào cùng một field nếu không có quy tắc chuyển đổi có ý nghĩa.

### 4.5. Tránh score bị chi phối bởi một field

Raw value có thể lệch nhiều bậc độ lớn. Ví dụ popularity 1.000.000 và 100 khác nhau 10.000 lần; query score thường không tăng theo tỷ lệ đó. Dùng log/sqrt hoặc chuẩn hóa trong pipeline để giới hạn ảnh hưởng.

Ví dụ so sánh giá trị popularity sau `log1p` theo log tự nhiên:

| Popularity | `ln(1 + popularity)` |
|---:|---:|
| 0 | 0 |
| 10 | 2,40 |
| 100 | 4,62 |
| 1.000 | 6,91 |
| 100.000 | 11,51 |

Bảng chỉ minh họa tính nén của log tự nhiên; modifier `log1p` của Elasticsearch dùng log cơ số 10. Hai phép biến đổi có hình dạng tương tự nhưng giá trị số khác nhau. Khi chọn factor/boost, hãy dùng đúng công thức của modifier đang cấu hình.


## 5. Decay functions: giảm điểm theo khoảng cách

### 5.1. Ý tưởng chung

Decay function gán điểm cao nhất cho giá trị gần `origin` và giảm dần khi giá trị đi xa khỏi mốc đó. Có ba kiểu:

- **`gauss`:** đường cong dạng chuông; giảm tương đối êm quanh origin.
- **`exp`:** suy giảm theo hàm mũ; giảm nhanh theo khoảng cách tương đối.
- **`linear`:** giảm tuyến tính tới ngưỡng, phù hợp khi muốn quy tắc đơn giản, dễ giải thích.

Các kiểu này dùng được với field ngày, số hoặc vị trí địa lý tùy loại dữ liệu. Ví dụ:

- `updated_at` gần hôm nay → nội dung mới được ưu tiên.
- `location` gần tọa độ cửa hàng → cửa hàng gần hơn được ưu tiên.
- `price_vnd` gần mức giá tham chiếu → sản phẩm gần ngân sách được ưu tiên.

Decay chỉ là tín hiệu ranking. Nếu một sản phẩm ngoài ngân sách không được phép xuất hiện, hãy filter theo price; đừng hy vọng decay score thấp sẽ loại nó.

### 5.2. Bốn tham số: `origin`, `scale`, `offset`, `decay`

Ví dụ:

~~~json
{
  "gauss": {
    "updated_at": {
      "origin": "2026-11-29T00:00:00Z",
      "scale": "30d",
      "offset": "2d",
      "decay": 0.5
    }
  }
}
~~~

| Tham số | Ý nghĩa |
|---|---|
| `origin` | Giá trị mốc được xem là vị trí tốt nhất, thường nhận score 1 |
| `scale` | Khoảng cách tính từ `origin` cộng `offset` tại đó score đạt giá trị `decay`; định hình tốc độ suy giảm |
| `offset` | Vùng quanh origin chưa bắt đầu suy giảm |
| `decay` | Điểm mong muốn tại khoảng cách scale, thường là số từ 0 đến 1 |

Với date field, `scale` và `offset` có đơn vị như `10d`, `2h`; nếu bỏ `origin`, date decay mặc định dùng `now`. Với numeric và geo field, phải cung cấp origin. Numeric dùng khoảng cách số; geo dùng đơn vị khoảng cách như `2km`. `scale` là tham số bắt buộc; nếu không khai báo `decay`, mặc định tại khoảng cách scale là 0.5.

Nếu `offset=2d`, những giá trị trong vùng hai ngày quanh origin không bị giảm điểm. `scale` giúp kiểm soát độ dài vùng suy giảm. Không chọn decay/scale chỉ bằng cảm tính; hãy quy đổi thành hành vi cụ thể mà sản phẩm mong muốn.

### 5.3. `gauss`: suy giảm êm quanh mốc

Ví dụ ưu tiên nội dung mới cập nhật:

~~~http
GET /articles/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "hướng dẫn Elasticsearch"
        }
      },
      "gauss": {
        "updated_at": {
          "origin": "2026-11-29T00:00:00Z",
          "scale": "30d",
          "offset": "2d",
          "decay": 0.5
        }
      },
      "boost_mode": "multiply"
    }
  }
}
~~~

Document vừa cập nhật có decay score gần 1; document cũ hơn giảm dần. Với `gauss`, score giảm theo đường cong chuông, nên phần gần origin thay đổi êm và có phần đuôi dài.

Nếu field là ngày xuất bản và origin là hôm nay, document trong tương lai có thể cũng nằm cách origin một khoảng; hãy xác định có cho phép ngày tương lai hay không. Nếu không, thêm filter hoặc validation phù hợp.

### 5.4. `exp`: suy giảm theo hàm mũ

~~~json
{
  "exp": {
    "updated_at": {
      "origin": "2026-11-29T00:00:00Z",
      "scale": "14d",
      "offset": "0d",
      "decay": 0.5
    }
  }
}
~~~

`exp` phù hợp khi muốn tín hiệu giảm theo hàm mũ theo khoảng cách từ origin. Khi khoảng cách tăng, đóng góp score suy giảm nhanh theo tỉ lệ. Dùng khi freshness hoặc proximity cần giảm rõ hơn theo độ xa.

### 5.5. `linear`: suy giảm tuyến tính

~~~json
{
  "linear": {
    "updated_at": {
      "origin": "2026-11-29T00:00:00Z",
      "scale": "30d",
      "offset": "3d",
      "decay": 0.2
    }
  }
}
~~~

`linear` giảm theo đường thẳng trong vùng suy giảm. Nó dễ giải thích khi sản phẩm muốn điểm freshness giảm tương đối đều theo thời gian. Ngoài vùng suy giảm, score có thể chạm 0; hãy chọn scale đủ lớn và kiểm tra cách kết hợp để không vô tình loại hết kết quả qua điểm 0.

### 5.6. Decay theo số: giá gần mức tham chiếu

Giả sử người dùng nhập mức ngân sách 1.000.000 VND. Có thể dùng decay trên `price_vnd`:

~~~http
GET /products/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "máy xay cà phê"
        }
      },
      "gauss": {
        "price_vnd": {
          "origin": 1000000,
          "scale": 300000,
          "offset": 50000,
          "decay": 0.5
        }
      },
      "boost_mode": "multiply"
    }
  }
}
~~~

Giá càng gần mức tham chiếu có thể nhận điểm càng cao; giá quá thấp hoặc quá cao đều giảm theo khoảng cách. Nhưng đây là **gần ngân sách**, không đồng nghĩa rẻ nhất hoặc đáng mua nhất. Nếu yêu cầu “giá không vượt 1 triệu”, hãy filter `range` trước rồi dùng decay trong tập hợp lệ.

### 5.7. Decay theo địa lý

Nếu field `location` là `geo_point`:

~~~http
GET /stores/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "name": "cửa hàng cà phê"
        }
      },
      "gauss": {
        "location": {
          "origin": "10.7769,106.7009",
          "scale": "5km",
          "offset": "500m",
          "decay": 0.5
        }
      },
      "boost_mode": "multiply"
    }
  }
}
~~~

`origin` là tọa độ mốc, `scale` và `offset` dùng đơn vị khoảng cách. Tọa độ trong ví dụ chỉ để minh họa cú pháp. Ứng dụng phải lấy vị trí hợp lệ theo quyền và consent của người dùng; không mặc định tọa độ ví dụ là vị trí thực tế.

### 5.8. Field nhiều giá trị và `multi_value_mode`

Một document có thể có nhiều ngày, nhiều giá hoặc nhiều tọa độ. Decay function cần quy tắc chọn **khoảng cách** từ nhiều giá trị trước khi tính score. `multi_value_mode` hỗ trợ:

- `min`: lấy khoảng cách nhỏ nhất.
- `max`: lấy khoảng cách lớn nhất.
- `avg`: lấy trung bình các khoảng cách.
- `sum`: cộng các khoảng cách.

Mode mặc định là `min`, tức chọn giá trị gần origin nhất. Vì decay giảm khi khoảng cách tăng, điều này thường tạo score cao nhất trong các giá trị của document. Với nhiều vị trí cửa hàng, đây là lựa chọn phù hợp nếu chỉ cần một chi nhánh gần; với lịch sử nhiều ngày, chọn min/max/avg/sum theo nghĩa nghiệp vụ. Nếu document không có field được dùng cho decay, function trả score 1; hãy kiểm tra điều này nếu missing timestamp hoặc location cần được xử lý khác.

### 5.9. Chọn kiểu decay nào?

| Nhu cầu | Lựa chọn khởi đầu | Lý do |
|---|---|---|
| Freshness giảm êm | `gauss` | Đường cong mượt quanh origin |
| Proximity/freshness giảm theo hàm mũ | `exp` | Tỷ lệ giảm theo khoảng cách |
| Muốn quy tắc giảm đơn giản | `linear` | Dễ giải thích bằng khoảng cách |
| Giá gần ngân sách | `gauss` hoặc `linear` | Ưu tiên gần mốc, không nhất thiết rẻ nhất |
| Cửa hàng gần vị trí | `gauss` | Điểm giảm theo khoảng cách địa lý |

Không có decay function tốt nhất cho mọi trường hợp. Hãy mô tả bằng câu nghiệp vụ trước, rồi chọn hình dạng đường cong và kiểm tra các điểm mẫu.

## 6. Kết hợp nhiều hàm: `score_mode` và `boost_mode`

### 6.1. Hai tầng kết hợp khác nhau

Đây là điểm dễ nhầm nhất trong `function_score`:

- **`score_mode`** kết hợp điểm trả về từ các function trong mảng `functions`.
- **`boost_mode`** kết hợp điểm function đã tổng hợp với điểm query ban đầu (`_score`).

Ví dụ có ba function:

- Weight cho category ưu tiên.
- Field value factor cho popularity.
- Gauss decay cho freshness.

`score_mode` quyết định cách gộp ba tín hiệu này thành một function score. `boost_mode` quyết định function score đó tác động thế nào lên điểm query.

### 6.2. Các giá trị của `score_mode`

| Mode | Cách kết hợp các function |
|---|---|
| `multiply` | Nhân các function score |
| `sum` | Cộng các function score |
| `avg` | Lấy trung bình |
| `first` | Dùng function đầu tiên có filter khớp |
| `max` | Lấy function score lớn nhất |
| `min` | Lấy function score nhỏ nhất |

Mặc định `score_mode` là `multiply`. Khi có weight, score của function được nhân với weight trước khi các function được kết hợp; ở mode `avg`, phép tính là trung bình có trọng số.

Ví dụ, hai function weight 2 và 4:

- `sum` → tổng đóng góp 6.
- `max` → đóng góp 4.
- `avg` → trung bình 3.
- `multiply` → tích 8.
- `first` → dùng weight của function khớp đầu tiên theo thứ tự mảng.

Khi function có filter, chỉ các function thỏa filter được đưa vào cách kết hợp; cần kiểm thử trường hợp không function nào áp dụng. Không coi `first` như thứ tự ưu tiên ngầm định nếu chưa sắp xếp rules có chủ đích.

### 6.3. Các giá trị của `boost_mode`

| Mode | Kết hợp query score và function score |
|---|---|
| `multiply` | Nhân query score với function score (mặc định) |
| `sum` | Cộng hai điểm |
| `avg` | Lấy trung bình |
| `max` | Chọn điểm lớn hơn |
| `min` | Chọn điểm nhỏ hơn |
| `replace` | Dùng function score thay query score |

Mặc định `boost_mode` là `multiply`.

Ví dụ query score bằng 4, function score bằng 3:

| `boost_mode` | Điểm cuối |
|---|---:|
| `multiply` | 12 |
| `sum` | 7 |
| `avg` | 3.5 |
| `max` | 4 |
| `min` | 3 |
| `replace` | 3 |

Các số chỉ minh họa phép kết hợp. Nếu dùng `replace`, tín hiệu relevance của query không còn tác động đến điểm cuối; cần rất cẩn thận khi function score không phản ánh nội dung match.

### 6.4. `max_boost` và `min_score`

- `max_boost` giới hạn điểm tổng hợp từ functions trước khi kết hợp với query score.
- `min_score` loại document có score cuối thấp hơn ngưỡng cấu hình.

Ví dụ:

~~~json
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "coffee grinder"
        }
      },
      "field_value_factor": {
        "field": "popularity",
        "modifier": "log1p",
        "missing": 0
      },
      "boost_mode": "sum",
      "max_boost": 5,
      "min_score": 1.5
    }
  }
}
~~~

`max_boost` giúp giới hạn ảnh hưởng của function score. `min_score` có thể khiến Elasticsearch phải tính score cho nhiều document rồi mới loại các hit thấp, nên có chi phí; không dùng thay cho filter khi điều kiện có thể biểu đạt bằng Query DSL.

### 6.5. Mẫu kết hợp có kiểm soát

~~~http
GET /products/_search
{
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            {
              "match": {
                "title": {
                  "query": "coffee grinder",
                  "operator": "and"
                }
              }
            }
          ],
          "filter": [
            { "term": { "is_active": true } }
          ]
        }
      },
      "functions": [
        {
          "filter": {
            "term": {
              "category": "coffee-grinder"
            }
          },
          "weight": 2
        },
        {
          "field_value_factor": {
            "field": "popularity",
            "factor": 1,
            "modifier": "log1p",
            "missing": 0
          }
        },
        {
          "gauss": {
            "updated_at": {
              "origin": "2026-11-29T00:00:00Z",
              "scale": "30d",
              "offset": "0d",
              "decay": 0.5
            }
          }
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum",
      "max_boost": 20
    }
  }
}
~~~

Mẫu này giữ match relevance, chỉ lấy sản phẩm đang hoạt động, cộng thêm ưu tiên danh mục, popularity đã nén và freshness. Không có một giá trị score cố định nào bảo đảm P-101 luôn đứng đầu; kết quả phụ thuộc nội dung, điểm query, giá trị field và khoảng cách ngày.


## 7. Lab REST API: xây ranking cho danh mục sản phẩm

Lab dùng index mới `products_function_score_demo`. Thực hiện trên cluster thực hành với quyền tạo index, ghi và search. Nếu tên đã tồn tại, hãy đổi sang tên riêng; không xóa index có dữ liệu thật.

### 7.1. Bước 1 — Tạo mapping

~~~http
PUT /products_function_score_demo
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "is_active": { "type": "boolean" },
      "popularity": { "type": "long" },
      "updated_at": { "type": "date" },
      "price_vnd": { "type": "long" }
    }
  }
}
~~~

`popularity` và `price_vnd` là field số; `updated_at` là date; `category` là keyword phục vụ filter. Lab dùng dữ liệu đơn giản để nhìn rõ tác động của từng function.

### 7.2. Bước 2 — Index document mẫu

~~~http
POST /products_function_score_demo/_bulk?refresh=wait_for
{ "index": { "_id": "P-101" } }
{ "product_id": "P-101", "title": "Coffee grinder mini", "category": "coffee-grinder", "is_active": true, "popularity": 120, "updated_at": "2026-11-28T00:00:00Z", "price_vnd": 950000 }
{ "index": { "_id": "P-102" } }
{ "product_id": "P-102", "title": "Coffee grinder pro", "category": "coffee-grinder", "is_active": true, "popularity": 800, "updated_at": "2026-09-01T00:00:00Z", "price_vnd": 1750000 }
{ "index": { "_id": "P-103" } }
{ "product_id": "P-103", "title": "Coffee beans roasted", "category": "coffee-beans", "is_active": true, "popularity": 5000, "updated_at": "2026-11-27T00:00:00Z", "price_vnd": 180000 }
{ "index": { "_id": "P-104" } }
{ "product_id": "P-104", "title": "Coffee grinder compact", "category": "coffee-grinder", "is_active": true, "updated_at": "2026-11-15T00:00:00Z", "price_vnd": 720000 }
{ "index": { "_id": "P-105" } }
{ "product_id": "P-105", "title": "Coffee grinder industrial", "category": "coffee-grinder", "is_active": false, "popularity": 12000, "updated_at": "2026-11-29T00:00:00Z", "price_vnd": 8500000 }
{ "index": { "_id": "P-106" } }
{ "product_id": "P-106", "title": "Coffee grinder accessories", "category": "coffee-accessory", "is_active": true, "popularity": 300, "updated_at": "2026-11-26T00:00:00Z", "price_vnd": 250000 }
~~~

P-104 cố ý không có `popularity` để kiểm tra `missing`. P-105 có popularity cao nhưng `is_active=false` để chứng minh filter loại document trước khi tính thứ hạng hiển thị.

### 7.3. Bước 3 — Chạy baseline chỉ với full-text relevance

~~~http
GET /products_function_score_demo/_search
{
  "_source": ["product_id", "title", "category", "popularity"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "coffee grinder",
              "operator": "and"
            }
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  }
}
~~~

Lưu lại thứ tự hit và `_score`. `operator: and` yêu cầu các term truy vấn đều match; P-103 chỉ có “coffee beans” nên không thuộc tập ứng viên. P-105 bị filter vì không hoạt động. Baseline giúp so sánh trước/sau khi thêm function.

### 7.4. Bước 4 — Boost danh mục bằng weight

~~~http
GET /products_function_score_demo/_search
{
  "_source": ["product_id", "title", "category"],
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            {
              "match": {
                "title": {
                  "query": "coffee grinder",
                  "operator": "and"
                }
              }
            }
          ],
          "filter": [
            { "term": { "is_active": true } }
          ]
        }
      },
      "functions": [
        {
          "filter": {
            "term": {
              "category": "coffee-grinder"
            }
          },
          "weight": 2
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum"
    }
  }
}
~~~

P-106 có đủ hai term để match nhưng thuộc category coffee-accessory, nên không nhận weight 2. Các sản phẩm coffee-grinder nhận trọng số bổ sung; tập ứng viên không đổi.

### 7.5. Bước 5 — Tính điểm từ popularity

~~~http
GET /products_function_score_demo/_search
{
  "_source": ["product_id", "title", "popularity"],
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            {
              "match": {
                "title": {
                  "query": "coffee grinder",
                  "operator": "and"
                }
              }
            }
          ],
          "filter": [
            { "term": { "is_active": true } }
          ]
        }
      },
      "field_value_factor": {
        "field": "popularity",
        "factor": 1,
        "modifier": "log1p",
        "missing": 0
      },
      "boost_mode": "sum"
    }
  }
}
~~~

P-102 có popularity 800 nên nhận tín hiệu cao hơn P-101 có 120. P-104 thiếu field nên dùng missing 0. Điểm cuối còn phụ thuộc query score; không khẳng định thứ tự tuyệt đối nếu chưa xem response.

### 7.6. Bước 6 — Thêm decay theo freshness

~~~http
GET /products_function_score_demo/_search
{
  "_source": ["product_id", "title", "updated_at"],
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            {
              "match": {
                "title": {
                  "query": "coffee grinder",
                  "operator": "and"
                }
              }
            }
          ],
          "filter": [
            { "term": { "is_active": true } }
          ]
        }
      },
      "gauss": {
        "updated_at": {
          "origin": "2026-11-29T00:00:00Z",
          "scale": "30d",
          "offset": "0d",
          "decay": 0.5
        }
      },
      "boost_mode": "multiply"
    }
  }
}
~~~

P-101 cập nhật một ngày trước có freshness score cao; P-102 cập nhật từ đầu tháng 9 bị giảm đáng kể. P-104 ở giữa. Decay không thay đổi giá trị ngày trong document; nó chỉ ảnh hưởng score khi truy vấn.

### 7.7. Bước 7 — So sánh gauss, exp và linear

Thử thay key `gauss` bằng `exp` hoặc `linear` trong query ở bước 6, giữ nguyên origin, scale, offset và decay. So sánh `_score` và thứ tự hit. Đừng thay nhiều tham số cùng lúc nếu muốn biết chính xác thay đổi nào tạo ra khác biệt.

### 7.8. Bước 8 — Kết hợp ba tín hiệu

~~~http
GET /products_function_score_demo/_search
{
  "_source": [
    "product_id",
    "title",
    "category",
    "popularity",
    "updated_at"
  ],
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            {
              "match": {
                "title": {
                  "query": "coffee grinder",
                  "operator": "and"
                }
              }
            }
          ],
          "filter": [
            { "term": { "is_active": true } }
          ]
        }
      },
      "functions": [
        {
          "filter": {
            "term": {
              "category": "coffee-grinder"
            }
          },
          "weight": 2
        },
        {
          "field_value_factor": {
            "field": "popularity",
            "factor": 1,
            "modifier": "log1p",
            "missing": 0
          }
        },
        {
          "gauss": {
            "updated_at": {
              "origin": "2026-11-29T00:00:00Z",
              "scale": "30d",
              "offset": "0d",
              "decay": 0.5
            }
          }
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum",
      "max_boost": 20
    }
  }
}
~~~

Quan sát xem P-101, P-102 và P-104 thay đổi điểm ra sao. Popularity có thể kéo P-102 lên dù freshness thấp; P-101 được freshness hỗ trợ; P-104 nhận popularity mặc định 0 nhưng vẫn có query relevance và decay. Đây là trade-off cần đo, không có một thứ tự “đúng” tự động.

### 7.9. Bước 9 — Giải thích score của một document

~~~http
GET /products_function_score_demo/_explain/P-102
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": {
            "query": "coffee grinder",
            "operator": "and"
          }
        }
      },
      "functions": [
        {
          "field_value_factor": {
            "field": "popularity",
            "factor": 1,
            "modifier": "log1p",
            "missing": 0
          }
        },
        {
          "gauss": {
            "updated_at": {
              "origin": "2026-11-29T00:00:00Z",
              "scale": "30d",
              "decay": 0.5
            }
          }
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum"
    }
  }
}
~~~

`_explain` cho biết document có match query không và cách score được tính qua các thành phần. Nó rất hữu ích để debug một document cụ thể nhưng có chi phí; không bật giải thích chi tiết cho mọi request production chỉ để lấy score.

### 7.10. Bước 10 — Thử thay đổi tham số có kiểm soát

Tạo các biến thể:

- `popularity` dùng `sqrt` thay `log1p`.
- `factor` đổi từ 1 sang 0.1.
- `scale` freshness đổi từ 30 ngày sang 7 ngày.
- `offset` đổi từ 0 sang 3 ngày.
- `score_mode` đổi từ `sum` sang `max`.
- `boost_mode` đổi từ `sum` sang `multiply`.

Mỗi lần chỉ thay một tham số, lưu query và kết quả. Sau đó so sánh thứ tự hit, khoảng cách score và các query mà ranking bị thay đổi.


## 8. Nguyên tắc thiết kế scoring có thể kiểm soát

### 8.1. Giữ điều kiện bắt buộc trong filter

Hãy phân biệt ba loại logic:

- **Điều kiện hợp lệ:** document có được phép xuất hiện không? Dùng `bool.filter`.
- **Mức độ khớp nội dung:** document phù hợp query đến đâu? Dùng full-text query và query boost.
- **Tín hiệu ưu tiên:** trong các document hợp lệ, document nào nên đứng trước? Dùng Function Score.

Ví dụ, sản phẩm hết hàng có thể vẫn là ứng viên nếu sản phẩm muốn hiển thị hàng đặt trước; còn sản phẩm bị ẩn do policy thì phải bị filter loại. Không đặt weight âm hoặc decay thấp để mô phỏng quyền truy cập.

### 8.2. Chuẩn hóa thang điểm trước khi kết hợp

Query score, popularity, rating và decay thường có miền giá trị khác nhau:

- Query score có thể thay đổi theo nội dung và độ hiếm của term.
- Popularity có thể từ 0 tới hàng triệu.
- Rating thường chỉ từ 0 tới 5.
- Decay score thường nằm trong khoảng 0 tới 1.

Nếu cộng raw popularity vào query score, tín hiệu popularity có thể áp đảo. Nếu nhân rating 0–5 với query score, document chưa có rating có thể bị triệt tiêu hoặc mất lợi thế theo cách ngoài ý muốn.

Một quy trình hữu ích:

1. Xác định miền dữ liệu và đơn vị từng field.
2. Xử lý giá trị thiếu, 0, âm và outlier.
3. Chọn modifier hoặc chuẩn hóa trong ingestion.
4. Đặt weight/factor ban đầu.
5. Kiểm tra score breakdown bằng `_explain`.
6. Đo relevance trên nhiều truy vấn trước khi điều chỉnh.

Không có quy tắc rằng mọi tín hiệu phải được chuẩn hóa về 0–1, nhưng các thang điểm cần được hiểu và có thể so sánh.

### 8.3. Popularity có thể tạo vòng lặp phản hồi

Nếu sản phẩm đã nổi tiếng được boost cao, nó xuất hiện nhiều hơn; vì xuất hiện nhiều nên tiếp tục nhận thêm lượt click/mua, rồi lại được boost cao. Sản phẩm mới ít cơ hội được khám phá dù có thể phù hợp hơn.

Cách giảm rủi ro:

- Dùng popularity theo cửa sổ thời gian như `popularity_7d` hoặc `popularity_30d`.
- Dùng log/sqrt để nén chênh lệch.
- Có decay cho dữ liệu tương tác cũ nếu phù hợp.
- Giới hạn đóng góp bằng factor/`max_boost`.
- Đánh giá nhóm sản phẩm mới, ít tương tác và nhóm truy vấn hiếm.
- Tách lượt hiển thị, click và chuyển đổi để tránh coi mọi tương tác có giá trị ngang nhau.

Popularity là tín hiệu hành vi có thiên lệch, không phải ground truth của chất lượng.

### 8.4. Thiết kế freshness theo loại nội dung

Freshness có ý nghĩa khác nhau theo nghiệp vụ:

- Tin tức: nội dung mới thường quan trọng, decay có thể khá nhanh.
- Tài liệu kỹ thuật: bản mới có thể quan trọng nhưng tài liệu cũ vẫn hữu ích.
- Sản phẩm: ngày cập nhật kho/giá không nhất thiết là ngày nội dung được xuất bản.
- Hồ sơ bất biến: không nên boost freshness chỉ vì field timestamp mới.

Chọn đúng timestamp. Nếu mỗi lần đồng bộ làm mới `updated_at` dù nội dung không đổi, freshness có thể phản ánh hoạt động pipeline thay vì giá trị thực cho người dùng. Có thể cần `published_at`, `content_changed_at` hoặc `last_stock_update` riêng.

### 8.5. Giá gần ngân sách không đồng nghĩa giá thấp nhất

Decay trên giá tạo điểm cao quanh origin, nghĩa là giá thấp hơn hoặc cao hơn đều có thể giảm điểm khi xa mốc. Nếu người dùng muốn:

- “Giá không quá 1 triệu” → dùng filter/range.
- “Rẻ nhất” → sort theo giá tăng dần hoặc scoring đúng mục tiêu.
- “Gần ngân sách 1 triệu” → decay quanh origin 1 triệu.
- “Giá trị tốt” → cần mô hình kết hợp giá, chất lượng, bảo hành và các tín hiệu đã được đánh giá.

Không dùng một hàm decay để diễn đạt một yêu cầu kinh doanh khác.

### 8.6. Khi dùng field nhiều giá trị

Với field nhiều giá trị, `multi_value_mode` chọn khoảng cách trước khi decay function tính score. Ví dụ document có nhiều cửa hàng và nhiều khoảng giá:

- `min` chọn khoảng cách nhỏ nhất, thường tạo score decay lớn nhất.
- `max` chọn khoảng cách lớn nhất, thường tạo score decay nhỏ nhất.
- `avg` tính score từ khoảng cách trung bình.
- `sum` cộng khoảng cách trước khi tính decay.

Với bài toán “có ít nhất một chi nhánh gần người dùng”, `min` thường có ý nghĩa hơn trung bình vì nó chọn khoảng cách nhỏ nhất trước khi tính decay. Tạo lab nhỏ với hai tọa độ để xác nhận.

### 8.7. Tác động của sort lên relevance

Nếu search request đặt `sort` theo một field như giá, Elasticsearch sẽ xếp theo sort đó; `_score` không còn là tiêu chí chính trừ khi bạn thêm `_score` vào sort. Function Score vẫn tính score nhưng có thể không ảnh hưởng thứ tự hiển thị như mong muốn.

Ví dụ sort theo giá rồi dùng score làm tiêu chí phụ:

~~~http
GET /products/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "coffee grinder"
        }
      },
      "field_value_factor": {
        "field": "popularity",
        "modifier": "log1p",
        "missing": 0
      }
    }
  },
  "sort": [
    { "price_vnd": "asc" },
    { "_score": "desc" }
  ]
}
~~~

Nếu sort theo field và vẫn cần tính score, có thể cần `track_scores` tùy yêu cầu response. Hãy xác định thứ tự ưu tiên sort trước khi tinh chỉnh boost.

## 9. Kiểm thử và đánh giá chất lượng ranking

### 9.1. Dùng tập query có nhãn

Chuẩn bị một tập query phản ánh nhu cầu thật và đánh giá relevance của kết quả. Mỗi query nên có:

- Query text.
- Danh sách document liên quan và mức độ liên quan (nếu dùng graded relevance).
- Các filter người dùng thường áp dụng.
- Nhóm ngôn ngữ, có dấu/không dấu, query ngắn/dài.
- Nhóm document mới, ít phổ biến, thiếu field hoặc nhiều giá trị.

Ví dụ:

| Query | Kỳ vọng |
|---|---|
| `coffee grinder` | Máy xay cà phê đúng loại đứng đầu |
| `coffee beans` | Hạt cà phê được ưu tiên hơn phụ kiện |
| `espresso grinder` | Kết quả khớp nội dung trước, popularity là tín hiệu phụ |
| `new grinder model` | Freshness có thể tăng ưu tiên nhưng không loại tài liệu tốt |
| `budget 1 million grinder` | Filter giá và decay quanh ngân sách có semantics rõ |

Đừng chỉ test một query mà bạn đã dùng để xây ví dụ. Một cấu hình có thể cải thiện một query nhưng làm giảm chất lượng của nhiều query khác.

### 9.2. Đo metric phù hợp

- **Precision@k:** trong top-k có bao nhiêu kết quả liên quan.
- **Recall@k:** trong top-k tìm được bao nhiêu tài liệu liên quan đã biết.
- **MRR:** vị trí của kết quả liên quan đầu tiên.
- **NDCG@k:** phù hợp khi có nhãn relevance nhiều mức và cần đánh giá thứ tự.
- **Zero-result rate:** tỷ lệ truy vấn không có hit.
- **Latency p50/p95/p99:** đảm bảo scoring không làm chậm search quá mức.

CTR hoặc conversion có thể là tín hiệu online hữu ích nhưng chịu ảnh hưởng của vị trí hiển thị, giao diện và thiên lệch popularity. Không coi click cao tự động chứng minh relevance tốt.

### 9.3. So sánh baseline và Function Score

Một quy trình:

1. Lưu query baseline và tập kết quả trước thay đổi.
2. Chạy biến thể weight, field_value_factor và decay riêng biệt.
3. Chạy cấu hình kết hợp.
4. Tính metric offline trên cùng tập query.
5. Kiểm tra query có cải thiện và query bị giảm.
6. Benchmark latency và tài nguyên với dữ liệu gần production.
7. Chỉ phát hành khi lợi ích tổng thể và trade-off được chấp nhận.

Có thể dùng `_explain` cho một số document tiêu biểu để hiểu vì sao điểm thay đổi. Đừng dựa vào một điểm score hoặc một thứ tự hit để tuyên bố mô hình tốt hơn.

### 9.4. Phân biệt relevance với business KPI

Ranking có thể tăng CTR nhưng giảm sự đa dạng, đẩy sản phẩm phổ biến và che khuất sản phẩm mới. Một metric đơn lẻ không mô tả hết mục tiêu. Có thể theo dõi:

- Tỷ lệ kết quả liên quan trong top-k.
- Mức đa dạng thương hiệu/danh mục.
- Cơ hội hiển thị cho sản phẩm mới.
- Tỷ lệ click, add-to-cart hoặc conversion theo query cohort.
- Tỷ lệ kết quả bị ẩn/hết hàng lọt vào top.
- p95/p99 search latency.

Nếu dùng boost cho nội dung tài trợ hoặc thương mại, hãy kiểm tra yêu cầu sản phẩm/pháp lý về cách đánh dấu và giải thích kết quả.

## 10. Lỗi thường gặp và cách xử lý

### 10.1. Popularity áp đảo query relevance

**Triệu chứng:** document ít liên quan nhưng có lượt xem lớn đứng trên kết quả khớp chính xác.

**Nguyên nhân:** raw field value quá lớn hoặc factor/boost cao.

**Xử lý:** dùng `log1p`/`sqrt`, giảm factor, giới hạn `max_boost` và đánh giá trên nhiều query.

### 10.2. Document thiếu field biến mất hoặc có điểm bất thường

**Nguyên nhân:** không khai báo `missing`, chọn missing không phù hợp hoặc field có dữ liệu null/âm/0 ngoài dự kiến.

**Xử lý:** kiểm tra mapping và dữ liệu nguồn; xác định giá trị thay thế theo nghĩa nghiệp vụ; test các trường hợp missing/zero/negative riêng.

### 10.3. Log modifier tạo lỗi

**Nguyên nhân:** giá trị đầu vào không nằm trong miền log hợp lệ sau khi nhân factor.

**Xử lý:** kiểm tra min/max và null/negative, chọn modifier phù hợp như `log1p` hoặc chuẩn hóa ở ingestion. Không sửa dữ liệu âm thành 0 một cách âm thầm nếu giá trị âm có ý nghĩa.

### 10.4. Freshness ưu tiên nhầm timestamp

**Triệu chứng:** document vừa được đồng bộ lên index luôn đứng đầu dù nội dung không mới.

**Nguyên nhân:** dùng `updated_at` kỹ thuật thay vì thời điểm nội dung thực sự thay đổi/xuất bản.

**Xử lý:** tách timestamp nghiệp vụ, xác minh pipeline và điều chỉnh origin/scale/offset.

### 10.5. Chọn sai `score_mode` hoặc `boost_mode`

**Triệu chứng:** một function làm thay đổi score theo cách không dự đoán được.

**Nguyên nhân:** nhầm score_mode (gộp functions) với boost_mode (gộp function result và query score).

**Xử lý:** kiểm tra từng function riêng, tính ví dụ bằng số nhỏ và dùng `_explain` để xác nhận score breakdown.

### 10.6. Dùng decay để thực hiện filter

**Triệu chứng:** document ngoài phạm vi vẫn xuất hiện ở cuối danh sách.

**Nguyên nhân:** decay chỉ giảm điểm, không đảm bảo loại hit.

**Xử lý:** dùng `bool.filter`/`range`/geo filter cho điều kiện bắt buộc; chỉ dùng decay để xếp hạng trong tập hợp lệ.

### 10.7. Thêm Function Score nhưng thứ tự không đổi

**Nguyên nhân có thể:** function filter không match; field thiếu; function score bằng 0/1; `score_mode` hoặc `boost_mode` không tạo khác biệt; hoặc request sort theo field khác.

**Xử lý:** kiểm tra filter, giá trị field, sort, query score và `_explain`.

### 10.8. Dùng `min_score` thay cho filter

**Triệu chứng:** query tốn CPU dù chỉ cần loại sản phẩm hết hàng hoặc sai tenant.

**Nguyên nhân:** min_score buộc tính điểm trước khi loại kết quả.

**Xử lý:** chuyển điều kiện có cấu trúc sang filter; giữ min_score cho trường hợp thực sự có ngưỡng relevance.


## 11. Bài tập tự kiểm tra

### Bài 1 — Phân biệt hai tầng score mode

Một query có query score 4 và hai function score lần lượt là 2 và 5.

1. Với `score_mode=sum`, function score là bao nhiêu?
2. Với `boost_mode=multiply`, điểm cuối là bao nhiêu?
3. Nếu đổi `boost_mode=replace` thì sao?

**Đáp án:** (1) 7; (2) 4 × 7 = 28; (3) điểm cuối dùng function score 7 và bỏ query score khỏi phép kết hợp cuối.

### Bài 2 — Chọn modifier cho popularity

Một field `view_count` có thể từ 0 tới vài triệu và bạn không muốn document nhiều lượt xem áp đảo relevance.

**Gợi ý đáp án:** Dùng `log1p` hoặc `sqrt` làm điểm khởi đầu, chọn factor phù hợp, kiểm tra giá trị missing/negative và đánh giá trên tập query có nhãn. Raw value hoặc `square` thường làm chênh lệch lớn hơn.

### Bài 3 — Document thiếu popularity

Document P-101 không có `popularity`. Query dùng `field_value_factor`.

**Câu hỏi:** `missing: 0` có loại P-101 khỏi kết quả không?

**Đáp án:** Không. Nó dùng giá trị 0 để tính function score; document vẫn có thể xuất hiện nhờ query score và các function khác.

### Bài 4 — Freshness decay

Một bài viết vừa cập nhật hôm qua và một bài viết cập nhật 90 ngày trước. Cùng match query.

**Câu hỏi:** Tham số nào điều khiển khoảng thời gian suy giảm và điểm ở mốc khoảng cách?

**Đáp án:** `origin` đặt mốc tốt nhất; `offset` xác định vùng chưa suy giảm; `scale` định hình khoảng cách; `decay` xác định score tại khoảng cách scale. Chọn gauss/exp/linear theo hình dạng mong muốn.

### Bài 5 — Giá gần ngân sách

Người dùng yêu cầu “giá không vượt 1.000.000 VND”. Bạn định dùng gauss quanh origin 1.000.000.

**Đáp án:** Decay quanh ngân sách có thể ưu tiên giá gần mốc từ cả hai phía, nên không bảo đảm loại giá cao hơn ngân sách. Dùng range filter `price_vnd <= 1000000` trước, rồi mới scoring nếu cần.

### Bài 6 — Một document có nhiều cửa hàng

Document có ba tọa độ cửa hàng. Mục tiêu là ưu tiên nếu có ít nhất một cửa hàng gần người dùng.

**Gợi ý đáp án:** Đánh giá `multi_value_mode` phù hợp để chọn điểm tốt nhất từ các giá trị; kiểm tra cách decay biến khoảng cách thành score. Không dùng `avg` hoặc `sum` nếu điều đó làm document có nhiều cửa hàng tự nhiên được lợi mà không có chủ đích.

### Bài 7 — Popularity làm đảo thứ tự

Sau khi thêm field_value_factor, sản phẩm ít liên quan nhưng rất phổ biến đứng đầu.

**Đáp án:** Kiểm tra scale popularity, factor, modifier, boost_mode và query relevance. Dùng log/sqrt, giới hạn đóng góp và đánh giá offline. Không filter bỏ sản phẩm chỉ vì score; sửa mô hình ranking.

### Bài 8 — Ranking không thay đổi dù thêm weight

**Đáp án tham khảo:** Kiểm tra filter của function có match không, document có thuộc nhóm mục tiêu không, sort có ưu tiên field khác không và function score được kết hợp bằng mode nào. Dùng `_explain` để xem score breakdown.

## 12. Checklist trước khi phát hành Function Score

- [ ] Query nền chọn đúng tập document; filter chứa điều kiện bắt buộc và ACL.
- [ ] Đã xác định mục tiêu từng tín hiệu: editorial, popularity, freshness, distance hay price.
- [ ] Field_value_factor dùng field số với miền giá trị và đơn vị rõ ràng.
- [ ] `factor` và `modifier` được chọn sau khi xem phân phối dữ liệu.
- [ ] Đã xử lý missing, zero, negative và outlier.
- [ ] Field nhiều giá trị có semantics và `multi_value_mode` được xác minh.
- [ ] Decay có origin, scale, offset và decay phù hợp với nghiệp vụ.
- [ ] Đã so sánh gauss, exp và linear bằng các điểm dữ liệu mẫu.
- [ ] Đã phân biệt `score_mode` với `boost_mode`.
- [ ] `max_boost` và `min_score` chỉ được dùng khi có lý do rõ.
- [ ] Không dùng score để thực thi quyền hoặc điều kiện loại trừ bắt buộc.
- [ ] Sort không vô tình bỏ qua relevance score.
- [ ] Đã kiểm tra score breakdown bằng `_explain` trên một số document.
- [ ] Đã đánh giá baseline và biến thể bằng query có nhãn.
- [ ] Đã đo p50/p95/p99 latency và kiểm tra tải gần production.
- [ ] Đã kiểm tra thiên lệch popularity, freshness và cơ hội của document mới.
- [ ] Có theo dõi và khả năng quay lại cấu hình ranking trước đó.

## 13. Ghi nhớ trọng tâm

`function_score` giữ query làm cơ sở chọn document và bổ sung tín hiệu xếp hạng. `weight` thêm điểm cố định theo điều kiện; `field_value_factor` chuyển giá trị số thành điểm qua factor và modifier; decay function giảm điểm theo khoảng cách tới origin.

`score_mode` quyết định cách gộp nhiều function; `boost_mode` quyết định cách gộp function score với query score. `max_boost` giới hạn đóng góp từ function, còn `min_score` lọc theo điểm cuối và có thể tăng chi phí. Điều kiện bắt buộc vẫn nên được biểu đạt bằng filter.

Không có bộ weight, factor hoặc scale dùng tốt cho mọi index. Hãy hiểu phân phối dữ liệu, xử lý giá trị thiếu, kiểm tra bằng `_explain` và đánh giá trên nhiều query có nhãn. Mục tiêu là cải thiện thứ tự kết quả theo nhu cầu thật mà vẫn giữ relevance, latency và tính công bằng của tập kết quả.

## Tài liệu tham khảo chính thức

- [Elasticsearch — Function score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-function-score-query): functions, score_mode, boost_mode, max_boost và min_score.
- [Elasticsearch — Field value factor](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-function-score-query#function-field-value-factor): factor, modifier và missing.
- [Elasticsearch — Decay functions](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-function-score-query#function-decay): gauss, exp, linear, origin, scale, offset và decay.
- [Elasticsearch — Explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-explain): giải thích score của một document.
- [Elasticsearch — Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search): Query DSL, sort, score và response.
- [Elasticsearch — Mapping numeric fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/number): kiểu dữ liệu số cho scoring.
- [Elasticsearch — Mapping date fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/date): date field và định dạng thời gian.
- [Elasticsearch — Geo-point field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-point): tọa độ và khoảng cách địa lý.

# Boost theo trường, truy vấn và tiêu chí nghiệp vụ

## 1. Vì sao cần boost khi xếp hạng kết quả?

Trong chương **Điểm và xếp hạng** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, chúng ta tìm hiểu cách Elasticsearch chấm điểm document và sắp xếp kết quả. Một truy vấn có thể tìm được nhiều document phù hợp, nhưng người dùng thường muốn những kết quả **phù hợp hơn với ý định tìm kiếm** xuất hiện trước.

Ví dụ, người dùng tìm `"tai nghe bluetooth chống ồn"` trên cửa hàng:

- Sản phẩm có cụm từ trong tên nên thường liên quan hơn sản phẩm chỉ nhắc đến trong mô tả dài.
- Thương hiệu khớp chính xác có thể là tín hiệu hữu ích.
- Sản phẩm đang được ưu tiên giới thiệu có thể được đẩy lên trong một chiến dịch.
- Sản phẩm phổ biến có thể được ưu tiên khi mức độ liên quan văn bản tương đương.
- Sản phẩm mới có thể được ưu tiên trong một trang khám phá hàng mới.

Elasticsearch tính `_score` dựa trên query và các tín hiệu được cấu hình. **Boost** là cách thay đổi mức đóng góp của một query hoặc một tín hiệu vào điểm cuối cùng.

Có ba phạm vi cần phân biệt:

1. **Boost theo trường:** ưu tiên một field như `name` hơn `description`.
2. **Boost theo query:** tăng/giảm trọng số của một nhánh query hoặc một loại bằng chứng.
3. **Boost theo tiêu chí nghiệp vụ:** đưa tín hiệu như độ phổ biến, sản phẩm nổi bật hoặc độ mới vào xếp hạng.

Một nguyên tắc quan trọng: **điều kiện bắt buộc phải dùng filter/validation; boost chỉ điều chỉnh thứ tự của những document vốn được phép xuất hiện**. Ví dụ, nếu sản phẩm hết hàng không được bán, hãy loại bằng filter. Đừng chỉ giảm điểm sản phẩm hết hàng rồi vẫn để nó xuất hiện.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích boost và tác động của nó lên `_score`.
2. Boost field bằng cú pháp `field^N` trong `multi_match` hoặc thuộc tính `boost` của query.
3. Boost một nhánh trong `bool.should` và phân biệt nó với điều kiện bắt buộc.
4. Kết hợp nhiều field bằng `best_fields` hoặc `dis_max` khi cần ưu tiên nguồn khớp tốt nhất.
5. Dùng `function_score` để đưa tiêu chí nghiệp vụ vào điểm tìm kiếm.
6. Sử dụng `field_value_factor`, decay functions và `rank_feature` cho tín hiệu số.
7. Phân biệt soft ranking với hard filtering và authorization.
8. Kiểm tra điểm bằng Explain API, Profile API và bộ truy vấn đánh giá.
9. Tránh các lỗi như boost quá mạnh, cộng lặp tín hiệu, score không ổn định và thiên lệch dữ liệu.

## 2. _score và boost: khái niệm nền tảng

Trong query context, Elasticsearch có thể tính điểm relevance cho document. Với full-text query, điểm thường phụ thuộc vào các yếu tố như:

- Mức độ khớp với từ khóa.
- Tần suất term trong document và trong tập dữ liệu.
- Độ dài field.
- Analyzer và các term được tạo ra.
- Thuật toán scoring, thường là BM25 trong cấu hình phổ biến.
- Boost được khai báo trong query.

`_score` là **điểm xếp hạng tương đối do query tạo ra**, không phải xác suất document đúng và cũng không mặc định nằm trong khoảng 0 đến 1.

### 2.1. Boost thay đổi trọng số như thế nào?

Giả sử một query con có điểm cơ sở `Q` và được gắn boost `b`. Có thể hình dung đơn giản:

\[
S_{boosted} \approx Q \times b
\]

Ví dụ:

- Query A có điểm cơ sở 4 và boost 2, đóng góp khoảng 8.
- Query B có điểm cơ sở 6 và boost 1, đóng góp khoảng 6.

Trong ví dụ đơn giản này, A có thể được xếp trên B dù điểm cơ sở thấp hơn. Đây chỉ là cách giải thích vai trò của boost; compound query, BM25 và các hàm scoring có thể kết hợp điểm theo quy tắc riêng.

### 2.2. Giá trị boost có ý nghĩa gì?

| Boost | Cách hiểu |
| ---: | --- |
| `1` | Giữ trọng số mặc định |
| `2` | Tăng trọng số của query theo hệ số 2 |
| `3` | Tăng trọng số mạnh hơn |
| `0.5` | Giảm đóng góp của query còn một nửa |
| `0.1` | Giảm đóng góp đáng kể |

Boost là **hệ số tương đối**, không phải phần trăm độ liên quan. Boost 2 không có nghĩa document liên quan 200%, và boost 0.5 không có nghĩa xác suất còn 50%.

Không chọn boost chỉ theo trực giác. Cần xem phân bố score, chất lượng top-k và các truy vấn đại diện.

### 2.3. Boost được đặt ở đâu?

Boost có thể xuất hiện trong nhiều query:

- `match`, `term` và nhiều query khác hỗ trợ thuộc tính `boost`.
- `multi_match` có thể boost từng field bằng ký hiệu `^`.
- `bool.should` có thể boost riêng từng clause.
- `dis_max` có thể kết hợp boost ở query con và `tie_breaker`.
- `function_score` có thể kết hợp điểm truy vấn với tín hiệu nghiệp vụ.
- `constant_score` có thể gán điểm cố định cho một điều kiện lọc.

Không nên nhầm query-time boost với một thuộc tính mapping dùng để tăng điểm tại index time. Thiết kế relevance hiện đại nên đặt trọng số ở query/scoring layer, không dựa vào giả định rằng khai báo `boost` tùy ý trong mapping field sẽ tự thay đổi score.

## 3. Boost theo trường bằng multi_match

Một sản phẩm có thể có nhiều field văn bản:

- `name`: tên sản phẩm.
- `brand`: thương hiệu.
- `short_description`: mô tả ngắn.
- `description`: mô tả chi tiết.

Thông thường tên sản phẩm là tín hiệu quan trọng hơn mô tả dài. Có thể boost field bằng cú pháp `field^boost` trong `multi_match`.

```http
POST /products/_search
{
  "query": {
    "multi_match": {
      "query": "tai nghe bluetooth chống ồn",
      "type": "best_fields",
      "fields": [
        "name^4",
        "brand^2",
        "short_description^1.5",
        "description"
      ]
    }
  }
}
```

Ý nghĩa:

- `name^4` ưu tiên tên sản phẩm.
- `brand^2` ưu tiên thương hiệu.
- `short_description^1.5` tăng nhẹ trọng số mô tả ngắn.
- `description` giữ boost mặc định 1.

Đây là một điểm bắt đầu để thử nghiệm. Không có quy tắc chung rằng tên phải luôn boost 4 hay thương hiệu phải boost 2. Hệ số phù hợp phụ thuộc dữ liệu, cách người dùng tìm và mục tiêu ranking.

### 3.1. Boost field không thay đổi mapping

Cú pháp `name^4` chỉ áp dụng trong query. Nó không đổi kiểu field, analyzer, dữ liệu `_source` hoặc cấu trúc index.

Nếu `name` đang là `keyword` mà nghiệp vụ cần full-text search, tăng boost không biến nó thành `text`. Trước hết phải có mapping và analyzer đúng.

### 3.2. Chọn field thực sự hữu ích

Không nên thêm mọi field vào `multi_match`. Một field rỗng, chứa dữ liệu lặp hoặc ít liên quan có thể làm query tốn kém mà không cải thiện ranking.

Trước khi boost, hãy xác định:

- Field có được ingest đầy đủ không?
- Field có nội dung trùng với field khác không?
- Field có analyzer phù hợp ngôn ngữ không?
- Người dùng có thực sự tìm theo field đó không?
- Field có mang thông tin đáng tin cậy hay do người dùng tự nhập?

### 3.3. best_fields, most_fields và cross_fields

Ba kiểu `multi_match` có cách kết hợp nhiều field khác nhau:

| Type | Cách hiểu | Trường hợp thường gặp |
| --- | --- | --- |
| `best_fields` | Ưu tiên field có điểm khớp tốt nhất; có thể dùng `tie_breaker` cho field khác | Một field riêng lẻ thường chứa phần lớn bằng chứng |
| `most_fields` | Cho nhiều biểu diễn của cùng nội dung cùng đóng góp | Một giá trị được index bằng nhiều analyzer/subfield |
| `cross_fields` | Tìm theo từng term xuyên qua nhóm field có analyzer tương thích | Tên người hoặc dữ liệu chia thành nhiều field |

Ví dụ `best_fields`:

```http
POST /products/_search
{
  "query": {
    "multi_match": {
      "query": "tai nghe bluetooth",
      "type": "best_fields",
      "fields": [
        "name^4",
        "short_description^1.5",
        "description"
      ],
      "tie_breaker": 0.1
    }
  }
}
```

Ở đây `tie_breaker` cho các field phụ khớp đóng góp một phần score của chúng. Nó khác boost: boost thay đổi trọng số của từng field, còn tie breaker quyết định phần đóng góp của các nhánh khớp thêm trong cách kết hợp best-fields/dis_max.

## 4. Boost theo query trong bool

`bool` cho phép kết hợp các điều kiện bắt buộc, filter và tín hiệu ranking tùy chọn.

Ví dụ: tìm sản phẩm theo tên, nhưng ưu tiên thương hiệu Acme Audio và sản phẩm được đánh dấu nổi bật:

```http
POST /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": {
              "query": "tai nghe bluetooth",
              "boost": 3
            }
          }
        }
      ],
      "should": [
        {
          "term": {
            "brand": {
              "value": "Acme Audio",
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
      "filter": [
        {
          "term": {
            "available": true
          }
        }
      ]
    }
  }
}
```

Giải thích:

- `must` yêu cầu tên sản phẩm khớp và score của match query đóng góp vào ranking.
- `should` bổ sung điểm cho thương hiệu hoặc sản phẩm nổi bật khi điều kiện tương ứng khớp.
- `filter` chỉ giữ sản phẩm còn hàng, không cộng score.

Do bool có `must` và `filter`, các clause `should` mặc định thường là tùy chọn. Nếu muốn bắt buộc ít nhất một clause should khớp, hãy đặt `minimum_should_match` rõ ràng. Trong ví dụ này, ta muốn thương hiệu/featured là tín hiệu ưu tiên chứ không phải điều kiện bắt buộc.

### 4.1. Khi nào nên boost một query con?

Boost query con phù hợp khi một loại match có ý nghĩa quan trọng hơn loại khác:

- Tên khớp cụm từ có thể quan trọng hơn mô tả khớp từng từ.
- Mã thương hiệu khớp chính xác có thể quan trọng hơn nội dung mô tả.
- Một synonym chính thức có thể quan trọng hơn từ gần nghĩa.
- Một tiêu đề tài liệu có thể quan trọng hơn đoạn trích trong body.

Nếu query con là điều kiện bắt buộc, hãy dùng `must`. Nếu chỉ cần tăng thứ hạng khi có thêm tín hiệu, dùng `should` có boost.

### 4.2. Boost không làm document đủ điều kiện

Giả sử sản phẩm không còn hàng. Nếu query đặt `available=true` trong `should` với boost 10, sản phẩm hết hàng vẫn có thể xuất hiện nếu match các nhánh khác.

Nếu không được phép bán, phải đặt điều kiện vào `filter`:

```json
{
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
}
```

Không dùng ranking để thay thế quy tắc eligibility, tenant isolation hoặc authorization.

## 5. Kết hợp exact match và full-text match

Một truy vấn có thể ưu tiên SKU hoặc tên khớp chính xác, đồng thời vẫn cho phép tìm full-text.

Ví dụ:

```http
POST /products/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "term": {
            "sku": {
              "value": "HP-0007/XL",
              "boost": 10
            }
          }
        },
        {
          "match_phrase": {
            "name": {
              "query": "tai nghe bluetooth",
              "boost": 4
            }
          }
        },
        {
          "match": {
            "name": {
              "query": "tai nghe bluetooth",
              "boost": 2
            }
          }
        },
        {
          "match": {
            "description": {
              "query": "tai nghe bluetooth",
              "boost": 1
            }
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

Khi người dùng nhập đúng SKU, nhánh exact match được boost mạnh. Khi không có SKU khớp, các nhánh full-text vẫn có thể trả kết quả.

Trong ứng dụng thực, nên xác định input là SKU hay câu tìm kiếm bằng logic rõ ràng nếu hai kiểu có semantics khác nhau. Đừng phụ thuộc duy nhất vào một boost rất lớn để thay thế định tuyến intent.

## 6. Boost và dis_max: hai cách kết hợp khác nhau

`dis_max` lấy score cao nhất trong các query con khớp, rồi cộng thêm một phần score của những nhánh còn lại theo `tie_breaker`.

`boost` thay đổi trọng số của một query/field. Hai khái niệm có thể dùng cùng nhau:

```http
POST /products/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": {
              "query": "tai nghe bluetooth",
              "boost": 4
            }
          }
        },
        {
          "match": {
            "short_description": {
              "query": "tai nghe bluetooth",
              "boost": 1.5
            }
          }
        },
        {
          "match": {
            "description": {
              "query": "tai nghe bluetooth",
              "boost": 1
            }
          }
        }
      ],
      "tie_breaker": 0.15
    }
  }
}
```

Ở đây:

- Tên được tăng trọng số bằng boost 4.
- Mô tả ngắn được tăng trọng số bằng 1.5.
- Mô tả chi tiết giữ mặc định.
- Nếu nhiều field cùng khớp, điểm các field phụ chỉ đóng góp 15%.

Dùng cách này khi các field là những nguồn thay thế/bổ trợ cho cùng ý định và muốn tránh cộng toàn bộ điểm như một `bool.should` thông thường.

## 7. Boost theo tiêu chí nghiệp vụ

Text relevance không phải tín hiệu duy nhất. Một hệ thống có thể muốn ưu tiên sản phẩm phổ biến, nổi bật, mới cập nhật hoặc phù hợp một chiến dịch.

Các tín hiệu thường gặp:

| Tín hiệu | Ý nghĩa | Cách dùng gợi ý |
| --- | --- | --- |
| `popularity` | Mức độ phổ biến | `field_value_factor` hoặc `rank_feature` |
| `sales_30d` | Số lượt bán gần đây | `field_value_factor`, thường cần log/saturation |
| `featured` | Được biên tập đánh dấu nổi bật | Filtered weight hoặc bool.should |
| `created_at` | Độ mới | Decay function |
| `rating` | Đánh giá người dùng | Field value factor sau khi xử lý số lượt đánh giá |
| `inventory` | Mức tồn kho | Filter nếu là điều kiện bắt buộc; boost nhỏ nếu có mục tiêu kinh doanh rõ |
| `margin` | Biên lợi nhuận | Chỉ dùng khi chính sách ranking cho phép, có kiểm soát thiên lệch |

Không phải tín hiệu nào cũng nên đưa vào score. Ví dụ tồn kho bằng 0 thường là điều kiện loại bỏ, còn số lượng tồn kho 5 so với 50 không nhất thiết cần làm thay đổi relevance.

### 7.1. Hard filter và soft boost

| Nhu cầu | Cách thể hiện | Vì sao |
| --- | --- | --- |
| Chỉ hiển thị sản phẩm còn bán | `bool.filter` | Không đủ điều kiện thì không xuất hiện |
| Chỉ xem dữ liệu của tenant hiện tại | Authorization + filter/routing phù hợp | Không thể dùng boost để bảo vệ dữ liệu |
| Giá không vượt ngân sách | `range` trong filter | Đây là điều kiện nghiệp vụ bắt buộc |
| Sản phẩm nổi bật được ưu tiên | Boost/weight | Vẫn cho sản phẩm khác xuất hiện nếu phù hợp |
| Phổ biến được ưu tiên nhẹ | `rank_feature` hoặc field_value_factor | Tín hiệu mềm bổ sung cho text relevance |
| Sản phẩm mới được ưu tiên | Decay function | Điểm giảm dần theo tuổi dữ liệu |

**Quy tắc quan trọng:** nếu vi phạm điều kiện có thể gây sai giao dịch, sai quyền truy cập hoặc sai tính hợp lệ, hãy filter/authorize. Chỉ dùng boost cho sở thích hoặc ưu tiên có thể thay đổi thứ hạng.

## 8. function_score: kết hợp relevance với logic nghiệp vụ

`function_score` cho phép tính điểm từ query chính và một hoặc nhiều function. Nó hữu ích khi cần đưa các tín hiệu như popularity, featured, recency vào ranking.

Cấu trúc khái quát:

```json
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "name": "tai nghe bluetooth"
        }
      },
      "functions": [
        {
          "weight": 1.5
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum",
      "max_boost": 3
    }
  }
}
```

Có hai bước kết hợp:

1. `score_mode` kết hợp điểm của các function áp dụng cho document.
2. `boost_mode` kết hợp function score với score của query chính.

Các chế độ thường dùng:

| Tham số | Giá trị | Ý nghĩa khái quát |
| --- | --- | --- |
| `score_mode` | `multiply` | Nhân các function score |
| | `sum` | Cộng các function score |
| | `avg` | Lấy trung bình |
| | `first` | Dùng function đầu tiên áp dụng |
| | `max` | Lấy function score lớn nhất |
| | `min` | Lấy function score nhỏ nhất |
| `boost_mode` | `multiply` | Nhân function score với query score |
| | `replace` | Dùng function score thay query score |
| | `sum` | Cộng query score và function score |
| | `avg` | Lấy trung bình |
| | `max` | Lấy giá trị lớn nhất |
| | `min` | Lấy giá trị nhỏ nhất |

Nếu không chỉ định, các chế độ mặc định thường là `multiply`; hãy kiểm tra tài liệu phiên bản đang dùng khi cần dựa vào default.

### 8.1. Ví dụ: popularity và featured

Giả sử document có field:

- `popularity`: số lượt tương tác tổng hợp, không âm.
- `featured`: có được đánh dấu nổi bật hay không.

Query:

```http
POST /products/_search
{
  "query": {
    "function_score": {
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
      "functions": [
        {
          "filter": {
            "term": {
              "featured": true
            }
          },
          "weight": 1.5
        },
        {
          "field_value_factor": {
            "field": "popularity",
            "factor": 0.1,
            "modifier": "log1p",
            "missing": 0
          }
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum",
      "max_boost": 3
    }
  }
}
```

Ý nghĩa:

- Query chính xác định các sản phẩm có tên phù hợp và còn hàng.
- Function đầu tiên cộng một trọng số 1.5 cho sản phẩm nổi bật.
- Function thứ hai dùng popularity sau phép biến đổi logarit để hạn chế giá trị lớn áp đảo.
- `score_mode: "sum"` cộng các function score.
- `boost_mode: "sum"` cộng phần nghiệp vụ vào điểm query.
- `max_boost` giới hạn function score tổng hợp trước khi kết hợp với query score.

Ví dụ này là cấu hình minh họa, không phải công thức ranking mặc định cho mọi cửa hàng. Cần hiệu chỉnh factor, weight và max_boost trên dữ liệu thật.

### 8.2. Vì sao dùng log1p cho popularity?

Nếu popularity tăng từ 10 lên 20 và từ 10.000 lên 10.010, tác động nghiệp vụ không nhất thiết tuyến tính. Modifier `log1p` giúp giảm mức tăng biên khi giá trị lớn.

Với `field_value_factor`:

```json
{
  "field_value_factor": {
    "field": "popularity",
    "factor": 0.1,
    "modifier": "log1p",
    "missing": 0
  }
}
```

Hãy bảo đảm dữ liệu đầu vào phù hợp modifier. Các phép log trên giá trị không hợp lệ có thể gây lỗi hoặc score không mong muốn. Nếu field có thể âm, hãy xử lý/chuẩn hóa trước khi index.

### 8.3. Function có filter

Một function có thể chỉ áp dụng khi document thỏa filter. Ví dụ chỉ cộng điểm cho sản phẩm featured:

```json
{
  "filter": {
    "term": {
      "featured": true
    }
  },
  "weight": 1.5
}
```

Filter trong function xác định document nào nhận function score. Nó không tự loại các document không featured khỏi kết quả; chúng vẫn có thể match query chính và nhận score từ các function khác.

### 8.4. Chọn boost_mode cẩn thận

- `sum` dễ hiểu khi muốn cộng một bonus nghiệp vụ vào text score.
- `multiply` phù hợp khi muốn tín hiệu nghiệp vụ nhân/chỉnh cường độ của relevance, nhưng function score bằng 0 có thể khiến điểm cuối bằng 0.
- `replace` phù hợp khi muốn score hoàn toàn do function quyết định, nhưng có thể bỏ qua relevance text nếu không kết hợp lại.
- `avg`, `max`, `min` dùng khi chính sách cần phép kết hợp tương ứng.

Không chọn `multiply` chỉ vì nghĩ mọi tín hiệu phải nhân với nhau. Hãy kiểm tra trường hợp popularity thiếu, bằng 0 hoặc cực lớn.

## 9. field_value_factor: dùng giá trị số để điều chỉnh score

`field_value_factor` đọc một trường số và biến đổi thành function score. Cấu trúc:

```json
{
  "field_value_factor": {
    "field": "popularity",
    "factor": 0.1,
    "modifier": "log1p",
    "missing": 0
  }
}
```

Các thành phần:

- `field`: trường số.
- `factor`: hệ số nhân trước/sau phép biến đổi theo quy tắc function.
- `modifier`: hàm biến đổi như `log1p`, `sqrt`, `reciprocal`.
- `missing`: giá trị thay thế nếu document thiếu field.

Một số modifier thường gặp:

| Modifier | Ý nghĩa |
| --- | --- |
| `none` | Không biến đổi |
| `log`, `log1p`, `log2p` | Logarit |
| `ln`, `ln1p`, `ln2p` | Logarit tự nhiên |
| `square` | Bình phương |
| `sqrt` | Căn bậc hai |
| `reciprocal` | Nghịch đảo |

Hãy xác minh danh sách modifier và điều kiện giá trị đầu vào theo phiên bản. Một số modifier không phù hợp với giá trị âm hoặc 0.

### 9.1. Giá trị missing cần có chủ đích

Nếu document không có `popularity`, `missing` quyết định function nhận giá trị nào. Đặt missing bằng 0 có nghĩa document không nhận điểm popularity; đặt một giá trị dương có thể tạo baseline bonus.

Đừng để field thiếu dữ liệu vô tình được ưu tiên hơn document có giá trị thực. Kiểm tra tỷ lệ missing và quy trình cập nhật field.

### 9.2. Không để popularity áp đảo relevance

Nếu popularity có phạm vi từ 0 đến hàng triệu, dùng trực tiếp có thể khiến score nghiệp vụ lớn hơn rất nhiều so với score text. Dùng factor, modifier hoặc rank_feature để kiểm soát thang điểm.

Hãy so sánh phân phối score trước và sau function score, đặc biệt các document có popularity cực lớn.

## 10. Decay functions: ưu tiên theo độ mới hoặc khoảng cách

Elasticsearch hỗ trợ các decay function như `gauss`, `exp` và `linear` để điểm giảm dần khi giá trị field cách xa một origin.

Các trường hợp ứng dụng:

- Sản phẩm mới được ưu tiên nhẹ.
- Bài viết mới xuất hiện trước trong mục tin gần đây.
- Địa điểm gần vị trí tìm kiếm được ưu tiên.
- Sự kiện sắp diễn ra được ưu tiên hơn sự kiện đã qua, theo chính sách thời gian.

Ví dụ dùng ngày tạo:

```http
POST /products/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "name": "tai nghe bluetooth"
        }
      },
      "functions": [
        {
          "gauss": {
            "created_at": {
              "origin": "now",
              "scale": "30d",
              "offset": "7d",
              "decay": 0.5
            }
          }
        }
      ],
      "boost_mode": "multiply"
    }
  }
}
```

Giải thích:

- `origin` là mốc thời gian tham chiếu.
- `scale` xác định khoảng cách tại đó score giảm theo mức `decay`.
- `offset` xác định vùng không bị giảm điểm theo cách decay function quy định.
- `decay` là mức điểm tại khoảng cách scale, thường nhỏ hơn 1 và lớn hơn 0.

### 10.1. gauss, exp và linear

| Function | Đặc điểm khái quát |
| --- | --- |
| `gauss` | Giảm theo đường cong Gaussian, giảm nhẹ gần origin rồi giảm dần theo khoảng cách |
| `exp` | Giảm theo hàm mũ |
| `linear` | Giảm tuyến tính theo khoảng cách đến khi chạm ngưỡng |

Cả ba đều cần chọn `origin`, `scale`, có thể có `offset` và `decay`. Không chọn chỉ vì tên hàm; hãy hình dung đường cong score theo tuổi document hoặc khoảng cách.

### 10.2. Recency không phải lúc nào cũng tốt

Nếu luôn ưu tiên document mới, nội dung cũ nhưng chính xác có thể bị đẩy xuống. Với sản phẩm, ngày tạo mới không đồng nghĩa chất lượng tốt. Với tài liệu kỹ thuật, một bài cũ nhưng còn đúng có thể hữu ích hơn bài mới nhưng sai.

Hãy dùng decay khi độ mới thực sự liên quan tới ý định tìm kiếm và đặt giới hạn để relevance văn bản vẫn có vai trò.

## 11. rank_feature: tín hiệu xếp hạng số chuyên dụng

Nếu một field số chủ yếu dùng để xếp hạng, mapping type `rank_feature` có thể phù hợp hơn việc coi nó là field số thông thường rồi luôn tính bằng script.

Ví dụ mapping:

```http
PUT /products-rank-feature-lab
{
  "mappings": {
    "properties": {
      "name": {
        "type": "text"
      },
      "popularity_signal": {
        "type": "rank_feature"
      }
    }
  }
}
```

Index document với giá trị dương:

```http
PUT /products-rank-feature-lab/_doc/1
{
  "name": "Tai nghe Bluetooth",
  "popularity_signal": 12
}
```

Query:

```http
POST /products-rank-feature-lab/_search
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
      "should": [
        {
          "rank_feature": {
            "field": "popularity_signal",
            "saturation": {
              "pivot": 10
            },
            "boost": 0.3
          }
        }
      ]
    }
  }
}
```

`rank_feature` được thiết kế để dùng giá trị feature trong ranking. Giá trị phải đáp ứng yêu cầu của field type (thông thường là số dương); không dùng nó cho số âm hoặc dữ liệu không hợp lệ. Nếu feature có thể bằng 0, hãy xác định cách biểu diễn và mapping phù hợp trước khi ingest.

### 11.1. saturation, log và sigmoid

Rank feature query hỗ trợ các hàm chuyển đổi để hạn chế tín hiệu lớn áp đảo:

- `saturation`: score tăng rồi dần bão hòa quanh một pivot.
- `log`: score tăng theo logarit.
- `sigmoid`: đường cong bão hòa có thể điều chỉnh.

Ví dụ saturation:

\[
score \propto \frac{S}{S + pivot}
\]

Trong đó `S` là giá trị feature. Công thức cho thấy khi `S` tăng rất lớn so với pivot, score tiến dần tới giới hạn thay vì tăng không kiểm soát.

### 11.2. rank_feature hay field_value_factor?

| Tiêu chí | `rank_feature` | `field_value_factor` |
| --- | --- | --- |
| Mục đích | Feature số phục vụ ranking | Biến đổi field số trong function_score |
| Mapping | Cần field type rank_feature | Dùng field số thông thường |
| Hàm scoring | saturation/log/sigmoid theo query | factor và modifier đa dạng |
| Tính linh hoạt | Tập trung vào ranking feature | Linh hoạt hơn trong function_score |
| Dữ liệu | Feature phù hợp ràng buộc rank_feature | Số có thể cần xử lý 0/âm/missing |

Nếu popularity là tín hiệu ranking thường xuyên, rank_feature là lựa chọn đáng cân nhắc. Nếu cần công thức kết hợp nhiều field hoặc giá trị số linh hoạt, field_value_factor có thể phù hợp hơn.

## 12. Boosting query: hạ điểm một nhóm kết quả

`boosting` query cho phép giữ document khớp điều kiện tích cực nhưng giảm điểm nếu đồng thời khớp điều kiện tiêu cực.

Ví dụ: vẫn tìm sản phẩm phù hợp, nhưng giảm điểm sản phẩm đã ngừng kinh doanh:

```http
POST /products/_search
{
  "query": {
    "boosting": {
      "positive": {
        "match": {
          "name": "tai nghe bluetooth"
        }
      },
      "negative": {
        "term": {
          "discontinued": true
        }
      },
      "negative_boost": 0.2
    }
  }
}
```

Document khớp positive và negative được giảm điểm theo `negative_boost`. Document không khớp negative giữ điểm positive.

**Nếu sản phẩm discontinued tuyệt đối không được xuất hiện**, hãy dùng `must_not` hoặc filter phù hợp. Boosting query chỉ demote; nó không phải hard exclusion.

### 12.1. Khi nào dùng boosting query?

- Ưu tiên nội dung hiện hành nhưng vẫn giữ nội dung cũ trong kết quả.
- Giảm thứ hạng tài liệu ít được khuyến nghị.
- Hạ điểm kết quả có một đặc tính không mong muốn nhưng vẫn có giá trị tìm kiếm.

Không dùng negative boost để thay thế quy tắc pháp lý, bảo mật, tồn kho hoặc trạng thái giao dịch bắt buộc.

## 13. constant_score và weight cho ưu tiên cố định

Nếu một điều kiện không cần tính relevance nhưng muốn tạo một mức điểm cố định, có thể dùng `constant_score`:

```http
POST /products/_search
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
      "should": [
        {
          "constant_score": {
            "filter": {
              "term": {
                "featured": true
              }
            },
            "boost": 1.5
          }
        }
      ]
    }
  }
}
```

Sản phẩm featured nhận một điểm cố định từ nhánh này nếu filter khớp. Đây là cách đơn giản khi chỉ cần bonus cố định, không cần một function score phức tạp.

Trong `function_score`, `weight` cũng có thể tạo một trọng số cố định, có thể kết hợp với filter để áp dụng cho một nhóm document.

Không cộng một bonus cố định quá lớn nếu nó có thể khiến một document không liên quan vượt lên trên kết quả có relevance cao.

## 14. Kết hợp text relevance và tiêu chí nghiệp vụ

Một truy vấn thực tế có thể cần:

- Tên và mô tả để xác định relevance.
- Category và giá để giới hạn tập kết quả.
- Tồn kho để loại sản phẩm không bán được.
- Popularity và featured để ưu tiên mềm.
- Độ mới để tăng nhẹ độ phù hợp trong trang khám phá.

Ví dụ hoàn chỉnh:

```http
POST /products/_search
{
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            {
              "multi_match": {
                "query": "tai nghe bluetooth chống ồn",
                "type": "best_fields",
                "fields": [
                  "name^4",
                  "brand^2",
                  "short_description^1.5",
                  "description"
                ],
                "tie_breaker": 0.1
              }
            }
          ],
          "filter": [
            {
              "term": {
                "available": true
              }
            },
            {
              "term": {
                "category": "audio"
              }
            },
            {
              "range": {
                "price": {
                  "lte": 3000000
                }
              }
            }
          ]
        }
      },
      "functions": [
        {
          "filter": {
            "term": {
              "featured": true
            }
          },
          "weight": 1.2
        },
        {
          "field_value_factor": {
            "field": "popularity",
            "factor": 0.1,
            "modifier": "log1p",
            "missing": 0
          }
        },
        {
          "gauss": {
            "created_at": {
              "origin": "now",
              "scale": "60d",
              "offset": "7d",
              "decay": 0.5
            }
          }
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum",
      "max_boost": 4
    }
  },
  "sort": [
    {
      "_score": "desc"
    },
    {
      "sku": "asc"
    }
  ],
  "size": 20,
  "_source": [
    "sku",
    "name",
    "brand",
    "price",
    "available",
    "featured",
    "popularity",
    "created_at"
  ]
}
```

Cách đọc:

1. `multi_match` xác định relevance văn bản và ưu tiên tên.
2. `filter` loại sản phẩm không còn hàng, sai category hoặc vượt giá.
3. Function weight cộng bonus cho sản phẩm featured.
4. `field_value_factor` thêm tín hiệu popularity đã log-scale.
5. `gauss` thêm tín hiệu độ mới.
6. `score_mode` cộng các function score.
7. `boost_mode` cộng phần function score vào score văn bản.
8. `max_boost` giới hạn phần function score trước khi kết hợp.
9. Sort theo score giảm dần, sau đó SKU tăng dần để ổn định thứ tự khi score bằng nhau.

Đây là cấu hình minh họa cần hiệu chỉnh. Nếu score function quá lớn, popularity hoặc recency có thể áp đảo relevance. Hãy đo phân phối điểm, kiểm tra top-k và hiệu chỉnh hệ số.

### 14.1. Tại sao filter phải nằm trong query chính?

Nếu đặt `available=true` như một function filter, nó chỉ quyết định function đó có áp dụng hay không; nó không tự loại sản phẩm hết hàng. Điều kiện eligibility cần nằm trong `bool.filter` của query chính.

Đây là khác biệt quan trọng giữa:

- Filter của query chính: giới hạn document được phép xuất hiện.
- Filter bên trong function: chỉ chọn document nhận một tín hiệu score cụ thể.

### 14.2. Tín hiệu nghiệp vụ cần được kiểm soát nguồn dữ liệu

Popularity, sales, rating và featured có thể được cập nhật từ nhiều hệ thống. Hãy xác định:

- Nguồn dữ liệu chuẩn.
- Tần suất cập nhật.
- Giá trị missing/default.
- Quy tắc chống thao túng hoặc gian lận.
- Phạm vi theo tenant/thị trường/kênh bán.
- Thời gian giữ dữ liệu cũ.
- Cách xử lý giá trị cực lớn hoặc bất thường.

Một field score sai có thể làm ranking sai dù Query DSL hoàn toàn hợp lệ.

## 15. Sorting theo field hay theo _score?

Mặc định, kết quả có query scoring thường được sắp xếp theo `_score` giảm dần. Có thể khai báo sort:

```http
POST /products/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "sort": [
    {
      "_score": "desc"
    },
    {
      "price": "asc"
    }
  ]
}
```

Trong ví dụ, relevance là tiêu chí chính; giá chỉ phân định các kết quả có score bằng nhau.

Nếu đảo thứ tự:

```json
{
  "sort": [
    { "price": "asc" },
    { "_score": "desc" }
  ]
}
```

thì giá trở thành tiêu chí ưu tiên chính. Kết quả rẻ hơn có thể đứng trên kết quả liên quan hơn. Đây là quyết định nghiệp vụ, không chỉ là cú pháp.

### 15.1. Track scores khi sort theo field

Khi sort theo field thay vì score, Elasticsearch có thể không tính score nếu không cần thiết. Nếu ứng dụng vẫn cần hiển thị hoặc phân tích score, có thể dùng `track_scores` phù hợp.

Không yêu cầu score nếu ứng dụng chỉ cần sắp xếp theo giá/ngày; tính thêm score có thể tốn tài nguyên.

### 15.2. Tie-breaker cho thứ tự ổn định

Nếu nhiều document có cùng score hoặc cùng giá, thêm một field sort phụ ổn định như SKU hoặc ID nghiệp vụ. Điều này giúp pagination dễ dự đoán hơn. Với phân trang sâu và dữ liệu thay đổi, cân nhắc `search_after` kết hợp PIT.

## 16. Explain API: biết boost nào đã tác động

Khi một document đứng đầu hoặc tụt hạng bất ngờ, dùng Explain API:

```http
GET /products/_explain/product-101
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "name": "tai nghe bluetooth"
        }
      },
      "functions": [
        {
          "filter": {
            "term": {
              "featured": true
            }
          },
          "weight": 1.5
        },
        {
          "field_value_factor": {
            "field": "popularity",
            "factor": 0.1,
            "modifier": "log1p",
            "missing": 0
          }
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum",
      "max_boost": 3
    }
  }
}
```

Explain có thể cho biết:

- Document có match query chính không.
- Score text đến từ đâu.
- Function nào áp dụng.
- Giá trị popularity được biến đổi ra sao.
- Function score được kết hợp với query score thế nào.
- Boost nào ảnh hưởng kết quả.

### 16.1. Explain nhiều hit trong Search API

Có thể thêm `"explain": true` vào Search API để nhận giải thích score cho từng hit được trả về. Response sẽ lớn và việc tính explain có overhead.

Chỉ bật khi debug một số document cụ thể. Không bật mặc định trên endpoint có lượng truy cập cao.

### 16.2. Profile API khác Explain API

- **Explain:** giải thích vì sao một document có score hoặc không match.
- **Profile:** cung cấp thông tin thời gian và cấu trúc thực thi query trên shard.

Profile không thay thế việc hiểu công thức score; Explain không phải công cụ benchmark latency toàn hệ thống. Khi điều tra ranking và hiệu năng, có thể cần cả hai ở môi trường kiểm thử.

## 17. Đánh giá chất lượng ranking

Boost đúng cú pháp chưa chắc ranking tốt. Cần một tập truy vấn có đánh giá liên quan.

### 17.1. Tạo relevance judgment

Với mỗi query, ghi nhận document nào:

- Rất phù hợp.
- Phù hợp.
- Có liên quan một phần.
- Không liên quan.

Ví dụ query `tai nghe bluetooth chống ồn` có thể có các sản phẩm được đánh giá mức 3, 2, 1 hoặc 0 theo tiêu chí thống nhất của đội sản phẩm.

Không dùng dữ liệu click đơn thuần làm nhãn tuyệt đối: vị trí hiển thị ảnh hưởng xác suất click, sản phẩm được quảng cáo có thể nhận nhiều click hơn dù không phù hợp nhất.

### 17.2. Chỉ số thường dùng

| Metric | Ý nghĩa |
| --- | --- |
| Precision@k | Tỷ lệ kết quả phù hợp trong top k |
| Recall@k | Tỷ lệ document phù hợp được tìm thấy trong top k |
| MRR | Vị trí của kết quả phù hợp đầu tiên |
| nDCG@k | Chất lượng thứ tự xếp hạng có xét mức độ liên quan |
| CTR/conversion | Tín hiệu hành vi người dùng, cần kiểm soát bias |

Khi tune boost, nDCG@k thường hữu ích nếu relevance judgment có nhiều mức. MRR phù hợp khi kết quả phù hợp đầu tiên đặc biệt quan trọng.

### 17.3. So sánh baseline và biến thể

Một quy trình đánh giá:

1. Lưu cấu hình query baseline.
2. Tạo một thay đổi duy nhất, ví dụ tăng `name` boost từ 2 lên 3.
3. Chạy cùng bộ query và relevance judgment.
4. So sánh Precision@k, MRR hoặc nDCG@k.
5. Kiểm tra các nhóm query bị giảm chất lượng.
6. Đo latency và tài nguyên.
7. Chọn cấu hình cân bằng relevance, hiệu năng và mục tiêu kinh doanh.

Không thay đổi cùng lúc boost field, tie breaker, popularity factor và decay scale nếu muốn biết yếu tố nào tạo ra khác biệt.

## 18. Những lỗi thường gặp khi dùng boost

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Boost quá lớn | Tín hiệu phụ lấn át relevance văn bản | Kiểm tra phân phối score, giảm hệ số |
| Dùng boost để loại sản phẩm không hợp lệ | Document vẫn có thể xuất hiện | Dùng filter hoặc authorization |
| Dùng popularity thô | Giá trị lớn áp đảo query score | log/saturation hoặc rank_feature |
| Field thiếu giá trị không được xử lý | Score khác nhau bất ngờ | Xác định missing/default |
| Cộng điểm nhiều field chứa nội dung trùng | Một bằng chứng bị thưởng nhiều lần | dis_max/tie_breaker hoặc giảm field |
| Nhầm boost với tie_breaker | Điều chỉnh sai chỗ | Boost trọng số; tie_breaker cộng phần nhánh phụ |
| Nhầm boost với minimum_should_match | Document xuất hiện dù không đủ điều kiện | Đặt điều kiện match rõ ràng |
| Đặt filter trong function_score | Chỉ áp dụng function, không loại document | Đặt eligibility filter trong query chính |
| Dùng sort theo giá trước _score | Relevance không còn là ưu tiên chính | Xác định thứ tự sort theo nghiệp vụ |
| Dùng score như xác suất | Ngưỡng nghiệp vụ thiếu căn cứ | Đánh giá ranking bằng tập judgment |
| Tune theo một truy vấn | Ranking lệch ở nhóm truy vấn khác | Dùng tập query đại diện |
| Dữ liệu popularity bị thao túng | Kết quả bị đẩy lên bất thường | Kiểm soát nguồn, chống gian lận, giới hạn |

### 18.1. Không để tiêu chí doanh thu phá hỏng relevance

Nếu hệ thống luôn ưu tiên sản phẩm có biên lợi nhuận cao, người dùng có thể thấy kết quả kém liên quan. Điều này có thể làm giảm niềm tin và trải nghiệm tìm kiếm.

Nếu sử dụng tín hiệu thương mại, hãy đặt giới hạn đóng góp, đo tác động tới relevance và minh bạch chính sách ở cấp sản phẩm. Các yêu cầu về an toàn, pháp lý và quyền truy cập phải được xử lý bằng điều kiện bắt buộc riêng.

## 19. Tích hợp Java và Spring Data Elasticsearch

Trong Java, có thể xây boost qua Elasticsearch Java API Client hoặc Spring Data Elasticsearch. Cấu trúc cụ thể phụ thuộc phiên bản thư viện; nên dùng query builder thay vì ghép JSON string thủ công.

Mã giả:

```java
// Pseudocode: tên builder/API thay đổi theo phiên bản client.
Query textQuery = multiMatchQuery(
    "tai nghe bluetooth",
    Map.of(
        "name", 4.0,
        "short_description", 1.5,
        "description", 1.0
    )
);

Query businessQuery = functionScoreQuery(
    textQuery,
    List.of(
        featuredWeight("featured", true, 1.5),
        popularityFactor("popularity", 0.1, "log1p")
    ),
    "sum",
    "sum"
);

// Thêm eligibility filter như available=true ở query chính.
```

Đây là mã giả mô tả ý tưởng, không phải API có sẵn dùng nguyên trạng. Khi triển khai:

- Dùng builder đúng phiên bản.
- Xác minh mapping và kiểu dữ liệu của các field score.
- Kiểm soát giá trị boost/factor ở backend.
- Đặt eligibility filter tách biệt.
- Kiểm tra response và score trong integration test.
- Không để frontend gửi tùy ý script hoặc query function.
- Không log toàn bộ document chứa dữ liệu cá nhân.

### 19.1. Cấu hình boost theo use case

Có thể quản lý cấu hình riêng cho từng loại tìm kiếm:

- Product search: ưu tiên name, brand; popularity là tín hiệu phụ.
- Document search: ưu tiên title và nội dung, recency có thể hỗ trợ.
- Support ticket search: ưu tiên mã ticket chính xác, trạng thái và nội dung liên quan.
- Catalog search: exact identifier có thể được xử lý bằng nhánh riêng với boost cao.

Không dùng một bộ hệ số cho mọi index hoặc mọi ngôn ngữ mà không kiểm tra analyzer và phân bố dữ liệu.

## 20. Bài lab tổng hợp

Lab sử dụng index `products-dismax-lab` ở bài trước hoặc tạo index mới với mapping bổ sung các field nghiệp vụ. Ví dụ mapping:

```http
PUT /products-ranking-lab
{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "short_description": {
        "type": "text"
      },
      "description": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "available": {
        "type": "boolean"
      },
      "featured": {
        "type": "boolean"
      },
      "price": {
        "type": "long"
      },
      "popularity": {
        "type": "float"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Nạp ít nhất bốn sản phẩm với giá trị popularity khác nhau, có sản phẩm featured và thời điểm tạo khác nhau. Bảo đảm một sản phẩm hết hàng để kiểm tra filter.

### Bài A — Baseline không boost

Dùng `multi_match` trên name, short_description và description với boost mặc định. Ghi lại top hits và score.

### Bài B — Boost theo field

Thử `name^4`, `short_description^1.5`, `description`. So sánh thứ hạng với baseline.

### Bài C — Boost theo query

Thêm một nhánh `term` exact SKU có boost cao và một nhánh `featured` có boost vừa. Xác minh SKU chính xác được ưu tiên và featured chỉ ảnh hưởng thứ tự.

### Bài D — function_score

Thêm popularity bằng `field_value_factor` với `log1p`. So sánh khi:

- `factor = 0.01`.
- `factor = 0.1`.
- `factor = 1`.

Không kết luận từ một document; xem top-k và các query khác nhau.

### Bài E — Decay theo thời gian

Thêm `gauss` trên `created_at`. Thử scale 7 ngày, 30 ngày và 90 ngày. Xác định độ mới có làm sản phẩm cũ nhưng liên quan tụt quá sâu không.

### Bài F — Hard filter

Đặt `available=true` trong filter. Xác minh sản phẩm hết hàng không xuất hiện kể cả khi có boost popularity hoặc featured cao.

### Bài G — Explain

Chạy Explain API cho một sản phẩm có nhiều tín hiệu. Ghi lại query score, function score và cách kết hợp.

### Bài H — Ghi kết quả đánh giá

| Cấu hình | Top 1 | Top 2 | Top 3 | Precision@3/nDCG@3 | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| Baseline | … | … | … | … | … |
| Field boost | … | … | … | … | … |
| Query boost | … | … | … | … | … |
| Popularity | … | … | … | … | … |
| Recency | … | … | … | … | … |
| Combined | … | … | … | … | … |

Điền số đo từ cluster thật. Ghi kèm query, mapping, số document, phiên bản và hệ số đã dùng để có thể lặp lại.

## 21. Câu hỏi tự kiểm tra

1. Boost tác động đến `_score` theo ý tưởng nào?
2. Vì sao boost 2 không có nghĩa xác suất relevance tăng gấp đôi?
3. Cú pháp `name^4` trong multi_match có tác dụng gì?
4. Boost theo query khác boost theo field ở phạm vi áp dụng thế nào?
5. `bool.should` có thể dùng làm tín hiệu ranking ra sao?
6. Khi nào nên dùng filter thay vì boost?
7. `tie_breaker` khác boost thế nào?
8. `function_score` có hai bước kết hợp điểm nào?
9. `score_mode` khác `boost_mode` ra sao?
10. `field_value_factor` và modifier `log1p` giải quyết vấn đề gì?
11. Vì sao cần xử lý giá trị missing?
12. Decay function phù hợp với tín hiệu nào?
13. `rank_feature` khác field số thông thường ra sao?
14. Khi nào dùng `boosting` query để hạ điểm?
15. Vì sao filter bên trong function không loại document khỏi kết quả?
16. Explain API và Profile API khác nhau thế nào?
17. Những metric nào giúp đánh giá chất lượng ranking?
18. Vì sao phải dùng nhiều truy vấn đánh giá thay vì một ví dụ?
19. Vì sao popularity hoặc margin không nên áp đảo text relevance?
20. Khi nào sort theo field làm score không còn là tiêu chí ưu tiên?

**Ghi nhớ:** Boost giúp điều chỉnh mức đóng góp của field, query và tín hiệu nghiệp vụ vào `_score`. Dùng field/query boost để thể hiện tầm quan trọng của nội dung; dùng `function_score`, `field_value_factor`, decay hoặc `rank_feature` cho tín hiệu số và business signals. Giữ điều kiện bắt buộc trong filter/authorization, chỉ dùng boost cho ưu tiên mềm. Hãy kiểm tra Explain API, đánh giá top-k trên tập truy vấn đại diện và điều chỉnh hệ số dựa trên bằng chứng thay vì cảm tính.

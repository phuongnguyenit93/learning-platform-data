# Script Score và kiểm soát chi phí tính điểm

## 1. Khi nào cần Script Score?

Elasticsearch mặc định xếp hạng kết quả full-text bằng similarity, thường là BM25. Cách tính này xét mức độ khớp term, độ hiếm của term và độ dài field. Với nhiều ứng dụng, BM25 là điểm khởi đầu tốt. Tuy nhiên, thứ hạng thực tế đôi khi cần thêm tín hiệu nghiệp vụ:

- Sản phẩm phổ biến có thể được ưu tiên nhẹ khi hai kết quả có mức liên quan văn bản gần nhau.
- Bài viết mới có thể được ưu tiên trong trang tin tức.
- Tài liệu đang hoạt động có thể cần điểm cao hơn tài liệu cũ.
- Kết quả có điểm chất lượng, độ tin cậy hoặc mức độ phù hợp đã tính trước có thể cần kết hợp với lexical score.
- Một số trường hợp tìm kiếm vector cần tính điểm tương đồng trên tập ứng viên đã được giới hạn.

**Script Score** cho phép dùng Painless script để tính lại điểm của từng document khớp với query bên trong. Nó rất linh hoạt, nhưng cũng có chi phí: Elasticsearch phải thực thi script trên các document ứng viên, đọc các giá trị cần thiết và tính điểm trước khi chọn top hits.

Bài thuộc chương **Điểm và xếp hạng** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối Query DSL, BM25, mapping/doc values, lọc ứng viên, vector search, shard, profiling và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Giải thích cách Script Score thay đổi điểm từ query bên trong.
2. Viết Painless script dùng _score, doc values và params an toàn.
3. Xử lý field thiếu, giá trị âm, ngày tương lai và điểm số quá lớn.
4. Chọn function_score hoặc công thức dựng sẵn khi không cần script tùy biến.
5. Giảm chi phí bằng cách thu hẹp candidate set trước khi tính điểm.
6. Đo ảnh hưởng tới latency, CPU, heap và chất lượng xếp hạng.
7. Phân biệt script scoring với approximate kNN và reranking.
8. Tích hợp script đã version hóa vào Java/Spring Data Elasticsearch.

**Nguyên tắc quan trọng:** chỉ dùng Script Score khi một công thức nghiệp vụ không thể biểu diễn gọn bằng query boost hoặc function_score. Tính linh hoạt không miễn phí; hãy giới hạn số document phải chạy script và giữ công thức càng đơn giản càng tốt.

## 2. Elasticsearch tính điểm tìm kiếm như thế nào?

### 2.1. Query score và BM25

Với full-text query, Elasticsearch tính _score cho từng document khớp. BM25 thường dựa trên:

- **Term frequency:** term xuất hiện bao nhiêu lần trong field.
- **Inverse document frequency:** term hiếm trong index có sức phân biệt cao hơn term phổ biến.
- **Field length normalization:** nội dung dài có thể bị điều chỉnh để tránh lợi thế chỉ vì chứa nhiều từ.

Ví dụ query:

~~~json
{
  "query": {
    "match": {
      "title": "wireless headphones"
    }
  }
}
~~~

Elasticsearch phân tích truy vấn, tìm document khớp và tính _score theo similarity của field. Score là giá trị phục vụ **xếp hạng tương đối trong tập kết quả**; không nên diễn giải trực tiếp thành phần trăm xác suất hoặc chất lượng tuyệt đối.

### 2.2. Khi nào BM25 chưa đủ?

BM25 chủ yếu đo mức độ khớp văn bản. Nó không tự hiểu:

- Sản phẩm bán chạy có nên được ưu tiên hơn một sản phẩm ít người quan tâm hay không.
- Bài viết mới có cần được ưu tiên theo thời gian hay không.
- Một tài liệu có trạng thái đã xác minh có đáng tin hơn tài liệu nháp hay không.
- Một tín hiệu nghiệp vụ có giới hạn và trọng số riêng cần kết hợp ra sao.

Có thể đưa tín hiệu vào query bằng boost, function_score hoặc script_score. Chọn cơ chế đơn giản nhất đáp ứng yêu cầu.

### 2.3. Vị trí của Script Score trong luồng truy vấn

~~~mermaid
flowchart TD
    A["Search request"] --> B["Query bên trong"]
    B --> C["Match/filter để tìm candidate"]
    C --> D["Đọc doc values cần thiết"]
    D --> E["Chạy Painless script cho candidate"]
    E --> F["Điểm mới cho từng document"]
    F --> G["Sắp xếp và chọn top hits"]
    G --> H["Trả kết quả"]
~~~

Query bên trong xác định document nào được xét. Script tính score cho các document đó. Nếu query bên trong quá rộng như match_all trên hàng triệu document, Script Score có thể trở thành nút thắt.

## 3. Cấu trúc Script Score query

Cấu trúc cơ bản:

~~~json
{
  "query": {
    "script_score": {
      "query": {
        "match": {
          "title": "wireless headphones"
        }
      },
      "script": {
        "source": "_score * 1.2"
      }
    }
  }
}
~~~

Thành phần:

| Thành phần | Vai trò |
|---|---|
| query | Query bên trong, xác định tập candidate và có thể tạo _score gốc |
| script | Painless script tính score mới |
| _score | Điểm từ query bên trong, có thể được đọc trong script |
| doc | Truy cập giá trị field qua doc values |
| params | Tham số động truyền từ request |
| min_score | Ngưỡng lọc hit theo score ở cấp Search request |

Trong Script Score, giá trị trả về của script trở thành score mới. Nếu muốn giữ ảnh hưởng BM25, thường kết hợp _score vào công thức. Nếu bỏ qua _score và chỉ trả một giá trị nghiệp vụ, thứ hạng có thể không còn phản ánh độ khớp văn bản.

### 3.1. Giữ điểm gốc và cộng một boost nhỏ

~~~json
{
  "query": {
    "script_score": {
      "query": {
        "match": {
          "title": "wireless headphones"
        }
      },
      "script": {
        "source": "_score + params.boost",
        "params": {
          "boost": 0.25
        }
      }
    }
  }
}
~~~

Công thức trên cộng cùng một lượng vào mọi document khớp. Nó có thể làm điểm tổng lớn hơn nhưng **không thay đổi thứ tự tương đối** giữa các document nếu boost giống nhau cho tất cả. Muốn thay đổi ranking, tín hiệu phải khác nhau theo document hoặc theo query.

### 3.2. Điểm phải hợp lệ

Script Score phải trả về score là số hữu hạn và không âm. Tránh:

- Giá trị âm.
- NaN do phép chia cho 0 hoặc dữ liệu không hợp lệ.
- Infinity do phép tính tràn.
- Giá trị quá lớn làm score mất ý nghĩa hoặc gây bất ổn thứ hạng.
- Dữ liệu field thiếu nhưng script vẫn đọc .value.

Đặt ràng buộc nghiệp vụ và clamp giá trị đầu vào. Không dựa vào giả định mọi document đều có đầy đủ field.

## 4. Truy cập field bằng doc values

### 4.1. Dùng doc values thay vì đọc _source trong mỗi lần tính điểm

Painless scoring script thường đọc field bằng:

~~~text
doc['popularity'].value
doc['published_at'].value
doc['rating'].value
~~~

Đây là truy cập **doc values**, cấu trúc cột được Elasticsearch/Lucene tối ưu cho truy vấn và sắp xếp. Các field numeric, date, keyword thường bật doc values mặc định.

Không nên lấy toàn bộ _source rồi parse trong mỗi lần chạy script nếu có thể đọc doc values. Đọc source, tạo object hoặc lặp qua cấu trúc JSON trong hot path sẽ tăng chi phí CPU và memory.

### 4.2. Field text thường không có doc values

Field kiểu text thường không hỗ trợ doc values. Nếu cần đọc giá trị text trong script, cân nhắc multi-field keyword hoặc một field keyword riêng nếu có ý nghĩa nghiệp vụ:

~~~json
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
      },
      "popularity": {
        "type": "long"
      },
      "published_at": {
        "type": "date"
      }
    }
  }
}
~~~

Không bật fielddata trên text chỉ để tiện truy cập trong scoring nếu chưa đánh giá kỹ memory; fielddata có thể tiêu tốn heap đáng kể.

### 4.3. Kiểm tra field thiếu trước khi đọc value

Nếu document không có field, truy cập trực tiếp .value có thể gây lỗi. Dùng size():

~~~painless
double popularity = 0.0;

if (doc['popularity'].size() != 0) {
    popularity = doc['popularity'].value;
}
~~~

Với date:

~~~painless
double recency = 0.0;

if (doc['published_at'].size() != 0) {
    long publishedMillis =
        doc['published_at'].value.toInstant().toEpochMilli();
}
~~~

Quy tắc: **kiểm tra tồn tại trước khi đọc**. Với field nhiều giá trị, .value chỉ đọc một giá trị theo cách truy cập doc values; nếu nghiệp vụ cần min/max/sum hoặc mọi giá trị, hãy định nghĩa rõ và kiểm tra chi phí vòng lặp.

### 4.4. Dùng params cho dữ liệu động

Không ghép giá trị người dùng vào source script. Truyền tham số qua params:

~~~json
{
  "script": {
    "source": "_score * params.weight",
    "params": {
      "weight": 1.15
    }
  }
}
~~~

Lợi ích:

- Giữ source script ổn định, hỗ trợ cache compiled script.
- Tránh compile một source khác nhau cho mỗi giá trị request.
- Tách công thức khỏi dữ liệu đầu vào.
- Dễ kiểm thử và giới hạn miền giá trị tham số.

Nếu query cần thời điểm hiện tại, truyền now_millis từ ứng dụng để kết quả phân trang và test có thể tái lập. Không tạo source string mới chỉ để thay một con số.

## 5. Ví dụ thực tế: kết hợp BM25, độ phổ biến và độ mới

Giả sử một trang nội dung muốn xếp hạng theo:

1. Mức độ khớp tiêu đề/nội dung do BM25 tính.
2. Độ phổ biến, nhưng giới hạn tác động để một document cực kỳ phổ biến không lấn át mọi kết quả.
3. Độ mới, giảm dần theo thời gian với half-life cấu hình được.

### 5.1. Công thức

Đặt:

- S là _score gốc từ query.
- P là popularity không âm.
- A là tuổi document tính theo ngày, không âm.
- H là half-life tính theo ngày.
- Wp là trọng số popularity.
- Wr là trọng số recency.

Chuẩn hóa popularity:

~~~text
popularityBoost = min(log(1 + max(P, 0)), maxPopularityBoost)
~~~

Tính độ mới:

~~~text
recency = exp(-ln(2) × A / H)
~~~

Điểm cuối:

~~~text
finalScore =
  S × (1 + Wp × popularityBoost)
  + Wr × recency
~~~

Khi tuổi document tăng bằng H, recency giảm còn một nửa. Popularity được log-transform và giới hạn trên để giảm tác động của các giá trị cực lớn.

### 5.2. Painless script

~~~painless
double popularity = 0.0;

if (doc['popularity'].size() != 0) {
    popularity = Math.max(0.0, doc['popularity'].value);
}

double popularityBoost = Math.min(
    Math.log1p(popularity),
    params.max_popularity_boost
);

double recency = 0.0;

if (doc['published_at'].size() != 0) {
    long publishedMillis =
        doc['published_at'].value.toInstant().toEpochMilli();

    double ageDays = Math.max(
        0.0,
        (params.now_millis - publishedMillis) / 86400000.0
    );

    recency = Math.exp(
        -Math.log(2.0) * ageDays / params.half_life_days
    );
}

return _score * (
    1.0 + params.popularity_weight * popularityBoost
) + params.recency_weight * recency;
~~~

Các tham số phải được kiểm soát:

| Param | Ví dụ | Ràng buộc |
|---|---:|---|
| now_millis | Thời điểm hiện tại từ ứng dụng | Epoch milliseconds, cố định trong một lượt phân trang |
| half_life_days | 14.0 | Phải lớn hơn 0 |
| popularity_weight | 0.15 | Không âm nếu chỉ muốn boost |
| max_popularity_boost | 5.0 | Giới hạn đóng góp từ popularity |
| recency_weight | 0.20 | Không âm nếu chỉ muốn boost |

Script clamp tuổi document về 0, do đó nội dung có timestamp tương lai được coi là mới nhất. Nếu nghiệp vụ không cho phép bài tương lai xuất hiện, phải lọc chúng trong query hoặc dùng chính sách riêng.

### 5.3. Query DSL hoàn chỉnh

~~~json
{
  "query": {
    "script_score": {
      "query": {
        "bool": {
          "must": [
            {
              "match": {
                "title": "tai nghe bluetooth"
              }
            }
          ],
          "filter": [
            {
              "term": {
                "status": "published"
              }
            },
            {
              "range": {
                "published_at": {
                  "lte": "now"
                }
              }
            }
          ]
        }
      },
      "script": {
        "source": "double popularity = 0.0; if (doc['popularity'].size() != 0) { popularity = Math.max(0.0, doc['popularity'].value); } double popularityBoost = Math.min(Math.log1p(popularity), params.max_popularity_boost); double recency = 0.0; if (doc['published_at'].size() != 0) { long publishedMillis = doc['published_at'].value.toInstant().toEpochMilli(); double ageDays = Math.max(0.0, (params.now_millis - publishedMillis) / 86400000.0); recency = Math.exp(-Math.log(2.0) * ageDays / params.half_life_days); } return _score * (1.0 + params.popularity_weight * popularityBoost) + params.recency_weight * recency;",
        "params": {
          "now_millis": 1795900000000,
          "half_life_days": 14.0,
          "popularity_weight": 0.15,
          "max_popularity_boost": 5.0,
          "recency_weight": 0.20
        }
      }
    }
  },
  "size": 20,
  "track_total_hits": false
}
~~~

Giá trị now_millis trong ví dụ chỉ minh họa cách truyền epoch milliseconds. Ứng dụng cần cung cấp thời điểm thực tế và dùng cùng một giá trị cho mọi trang của cùng một lượt tìm kiếm.

### 5.4. Vì sao có filter bên trong query?

Script chỉ chạy trên candidate do query bên trong trả về. Ở ví dụ trên:

- match title thu hẹp candidate theo ý định tìm kiếm.
- status published loại nội dung chưa công khai.
- range published_at loại nội dung có ngày xuất bản tương lai.
- Script mới tính popularity và recency cho các document còn lại.

Nếu dùng match_all, script có thể phải chạy trên gần như toàn bộ index. Đó thường là thiết kế đắt đỏ và không cần thiết cho search box.

## 6. Script Score và function_score

Không phải mọi công thức scoring đều cần Painless. Elasticsearch có các function dựng sẵn trong function_score.

### 6.1. Những lựa chọn có sẵn

| Cơ chế | Dùng khi | Ưu điểm |
|---|---|---|
| boost trong match/multi_match | Muốn ưu tiên field hoặc query branch | Đơn giản, ít chi phí |
| field_value_factor | Muốn kết hợp một numeric field | Không cần tự viết script |
| weight | Muốn nhân điểm bởi một hằng số | Rõ ràng, dễ kiểm soát |
| gauss/linear/exp decay | Muốn giảm điểm theo khoảng cách thời gian/vị trí | Có sẵn mô hình decay |
| random_score | Muốn thứ tự ngẫu nhiên có seed | Không cần tự tạo random logic |
| script_score | Công thức tùy biến nhiều tín hiệu | Linh hoạt nhưng tốn chi phí theo candidate |

### 6.2. Dùng field_value_factor thay script đơn giản

Ví dụ boost theo popularity:

~~~json
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "tai nghe bluetooth"
        }
      },
      "field_value_factor": {
        "field": "popularity",
        "modifier": "log1p",
        "missing": 0
      },
      "boost_mode": "sum"
    }
  }
}
~~~

Cơ chế này thích hợp khi một field numeric đơn giản đã đủ. Không cần Painless chỉ để lấy một giá trị, log-transform rồi cộng vào score.

### 6.3. Dùng decay function cho độ mới

Ví dụ giảm điểm theo khoảng cách thời gian từ ngày xuất bản:

~~~json
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "tai nghe bluetooth"
        }
      },
      "functions": [
        {
          "gauss": {
            "published_at": {
              "origin": "now",
              "scale": "14d",
              "offset": "1d",
              "decay": 0.5
            }
          }
        }
      ],
      "score_mode": "multiply",
      "boost_mode": "multiply"
    }
  }
}
~~~

Decay function phù hợp khi muốn điểm giảm theo khoảng cách tới origin với một hình dạng đã được Elasticsearch hỗ trợ. Hãy kiểm tra ý nghĩa scale, offset và decay theo dữ liệu thực; không thay bằng script nếu decay dựng sẵn đã diễn đạt đúng nghiệp vụ.

### 6.4. score_mode và boost_mode

Khi function_score có nhiều functions:

- **score_mode** kết hợp điểm của các function, ví dụ multiply, sum, avg, max, min hoặc first.
- **boost_mode** kết hợp điểm query với điểm function, ví dụ multiply, sum, replace, avg, max hoặc min.

Không nhầm hai cấp kết hợp này. Chọn mode có ý nghĩa nghiệp vụ, sau đó đo phân phối score và thứ hạng. Một function có giá trị rất lớn có thể chi phối score nếu dùng sum/multiply không kiểm soát.

## 7. Kiểm soát chi phí Script Score

### 7.1. Chi phí tỷ lệ với candidate set

Một mô hình gần đúng:

~~~text
scoring_work ≈ candidate_documents × script_cost_per_document
~~~

Nếu mỗi document script phải đọc 3 field, chạy log/exp và một số nhánh điều kiện, chi phí trên hàng trăm nghìn candidate có thể đáng kể. Nếu query bên trong chỉ còn 200 document, cùng script có thể rẻ hơn nhiều.

Với vector similarity, chi phí còn tỷ lệ với số chiều vector:

~~~text
vector_scoring_work ≈ candidate_documents × vector_dimensions
~~~

Đây là mô hình ước lượng để tư duy, không phải công thức dự đoán CPU chính xác. Cache, shard, concurrency, segment và phần cứng đều ảnh hưởng thực tế.

### 7.2. Thu hẹp candidate trước khi tính điểm

Ưu tiên theo thứ tự:

1. Dùng match/multi_match hoặc query phù hợp để lấy candidate có liên quan.
2. Dùng bool.filter cho tenant, trạng thái, loại nội dung, thời gian hoặc giá.
3. Chỉ đưa document đủ điều kiện vào Script Score.
4. Giữ script ngắn và tránh vòng lặp lớn.
5. Chỉ trả số hit cần thiết và giới hạn các field trong response.

Ví dụ filter:

~~~json
{
  "bool": {
    "must": [
      {
        "match": {
          "title": "wireless headphones"
        }
      }
    ],
    "filter": [
      { "term": { "tenant_id": "tenant-a" } },
      { "term": { "status": "active" } },
      {
        "range": {
          "price_minor": {
            "lte": 5000000
          }
        }
      }
    ]
  }
}
~~~

Đặt điều kiện lọc vào query bên trong Script Score để giảm số document cần tính score. Filter không đóng góp vào _score nhưng có thể giảm candidate set đáng kể.

### 7.3. size không giới hạn số document phải tính script

Một hiểu nhầm phổ biến:

~~~json
{
  "size": 10,
  "query": {
    "script_score": {
      "query": {
        "match_all": {}
      },
      "script": {
        "source": "doc['popularity'].value"
      }
    }
  }
}
~~~

size=10 chỉ giới hạn số hit trả về. Nó **không có nghĩa script chỉ chạy trên 10 document**. Elasticsearch vẫn cần đánh giá candidate để xác định document nào có điểm cao nhất.

Tương tự, track_total_hits=false có thể giảm chi phí đếm chính xác tổng hit nhưng không loại bỏ việc cần tính score trên candidate set. Vì vậy, điều chỉnh size không thay thế việc thu hẹp query bên trong.

### 7.4. min_score không phải pre-filter

Có thể dùng min_score ở cấp Search request để loại document có score thấp hơn ngưỡng. Tuy nhiên, để biết document có vượt ngưỡng hay không, Elasticsearch phải tính score trước. Vì thế min_score hữu ích cho semantics kết quả nhưng **không phải cách giảm số candidate phải chạy script**.

Nếu muốn loại một loại document trước scoring, dùng filter dựa trên field nghiệp vụ thay vì cố biến ngưỡng score thành filter.

### 7.5. Dùng doc values và tránh xử lý nặng

Trong hot path:

- Đọc numeric/date/keyword bằng doc values.
- Kiểm tra field missing trước khi truy cập value.
- Tránh đọc hoặc parse _source trong mỗi lần tính điểm.
- Tránh tạo chuỗi lớn, map/list mới hoặc object phức tạp không cần thiết.
- Tránh vòng lặp qua toàn bộ giá trị nhiều phần tử nếu có thể tiền tính một field numeric.
- Tránh regex phức tạp hoặc biểu thức có thể tăng chi phí theo độ dài input.
- Giới hạn số field được dùng trong công thức.

Nếu một giá trị có thể tính trước ở ingest time, cân nhắc lưu thành field numeric đã chuẩn hóa. Chi phí tính một lần khi ghi thường tốt hơn tính lại cho mọi search request, miễn là giá trị đó không phụ thuộc query.

### 7.6. Giữ source script ổn định để tận dụng compilation cache

Elasticsearch cache compiled scripts. Nếu mỗi request tạo một source string khác nhau bằng cách ghép giá trị người dùng, cache có thể bị giảm hiệu quả và phát sinh compile overhead.

Nên:

~~~json
{
  "script": {
    "source": "_score * params.weight",
    "params": {
      "weight": 1.2
    }
  }
}
~~~

Không nên tạo script source mới chỉ để thay weight. Truyền dữ liệu động qua params. Compilation cache giảm chi phí compile; **nó không loại bỏ chi phí thực thi script cho mỗi candidate**.

### 7.7. Stored script

Với công thức dùng chung, có thể lưu script có ID:

~~~http
PUT /_scripts/content-ranking-v1
Content-Type: application/json

{
  "script": {
    "lang": "painless",
    "source": "return _score * params.weight;"
  }
}
~~~

Dùng stored script:

~~~json
{
  "query": {
    "script_score": {
      "query": {
        "match": {
          "title": "search engine"
        }
      },
      "script": {
        "id": "content-ranking-v1",
        "params": {
          "weight": 1.1
        }
      }
    }
  }
}
~~~

Stored script giúp quản lý source tập trung, version hóa và giảm payload client. Nó không làm phép tính per-document rẻ hơn. Khi thay công thức, phát hành ID version mới, chạy regression và có đường rollback.

### 7.8. Giới hạn query expensive

Script Score là loại truy vấn có chi phí cao. Nếu cluster đặt search.allow_expensive_queries=false, Script Score query có thể bị từ chối. Đây là một chính sách bảo vệ tài nguyên ở cấp cluster; không nên yêu cầu quản trị viên bật lại chỉ để che một query không được giới hạn candidate.

Trước khi phát hành, kiểm tra setting và xác nhận query pattern có được phép trong môi trường đích. Nếu không, xem xét function_score dựng sẵn, query boost, tiền tính điểm hoặc một pipeline reranking khác được cho phép.

## 8. Script Score cho vector similarity: dùng đúng chỗ

### 8.1. Ví dụ cosine similarity

Với dense_vector, Painless có các hàm vector như cosineSimilarity. Ví dụ:

~~~json
{
  "query": {
    "script_score": {
      "query": {
        "bool": {
          "filter": [
            { "term": { "status": "published" } },
            { "term": { "language": "vi" } }
          ]
        }
      },
      "script": {
        "source": "cosineSimilarity(params.query_vector, 'embedding') + 1.0",
        "params": {
          "query_vector": [0.12, -0.04, 0.31, 0.22]
        }
      }
    }
  },
  "size": 10
}
~~~

Vector trong ví dụ có 4 chiều để minh họa cú pháp; trong ứng dụng thật, số chiều phải khớp mapping và model embedding. Offset +1.0 giúp score cosine nằm trong miền không âm phù hợp cho scoring. Xác minh similarity và miền điểm của field trước khi chọn phép biến đổi.

### 8.2. Vì sao brute-force vector script đắt?

Script Score tính similarity trên các document thuộc tập query bên trong. Nếu filter còn hàng triệu document và vector có hàng trăm/hàng nghìn chiều, lượng phép tính có thể rất lớn.

Vì vậy:

- Lọc theo tenant, trạng thái, category hoặc phạm vi thời gian trước.
- Giữ candidate set vừa phải.
- Kiểm tra vector dimension và model version.
- Không gửi query vector sai kích thước.
- Đo latency và memory trên corpus đại diện.

### 8.3. Script Score không thay approximate kNN

Phân biệt:

| Cơ chế | Cách làm | Khi phù hợp |
|---|---|---|
| Script Score + vector similarity | Tính chính xác trên mọi document candidate của inner query | Candidate set đã nhỏ hoặc cần reranking trên tập giới hạn |
| kNN/ANN | Tìm lân cận gần đúng qua cấu trúc vector index | Tìm semantic trên tập dữ liệu lớn |
| Hybrid search | Kết hợp lexical và vector retrieval/ranking | Cần tận dụng cả khớp từ khóa và ngữ nghĩa |

Với dữ liệu lớn, dùng kNN để lấy candidate rồi áp dụng reranking theo chiến lược được hỗ trợ, thay vì script brute-force toàn index. Kiến trúc hybrid có thể dùng lexical query, kNN và cơ chế hợp nhất thứ hạng như reciprocal rank fusion tùy phiên bản/tính năng.

## 9. Lab REST API: so sánh BM25 với Script Score

Lab dùng index riêng và dữ liệu giả. Cần Elasticsearch endpoint HTTPS, API key có quyền tạo index, ghi document và search.

### 9.1. Chuẩn bị

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_script_score_004"
~~~

Các giá trị là placeholder. Không commit credential hoặc đưa secret vào URL/log. Nếu index trùng tên đã tồn tại, chọn tên khác; không xóa dữ liệu không rõ quyền sở hữu.

### 9.2. Tạo index với field phục vụ scoring

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "title": {
          "type": "text",
          "fields": {
            "raw": { "type": "keyword" }
          }
        },
        "status": { "type": "keyword" },
        "category": { "type": "keyword" },
        "tenant_id": { "type": "keyword" },
        "popularity": { "type": "long" },
        "published_at": { "type": "date" },
        "quality": { "type": "float" }
      }
    }
  }'
~~~

Numeric/date/keyword fields có doc values mặc định trong các trường hợp thông thường; script có thể đọc chúng qua doc values.

### 9.3. Ghi dữ liệu thử

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/a1?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Tai nghe Bluetooth chống ồn",
    "status": "published",
    "category": "audio",
    "tenant_id": "tenant-a",
    "popularity": 1200,
    "published_at": "2026-11-28T10:00:00Z",
    "quality": 0.92
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/a2?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Tai nghe Bluetooth không dây",
    "status": "published",
    "category": "audio",
    "tenant_id": "tenant-a",
    "popularity": 80,
    "published_at": "2026-11-20T10:00:00Z",
    "quality": 0.88
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/a3?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Tai nghe có dây giá rẻ",
    "status": "published",
    "category": "audio",
    "tenant_id": "tenant-a",
    "popularity": 450,
    "published_at": "2026-10-15T10:00:00Z",
    "quality": 0.75
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/a4?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Tai nghe Bluetooth chống ồn bản nháp",
    "status": "draft",
    "category": "audio",
    "tenant_id": "tenant-a",
    "popularity": 5000,
    "published_at": "2026-11-29T12:00:00Z",
    "quality": 0.99
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/a5?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Tai nghe Bluetooth chống ồn",
    "status": "published",
    "category": "audio",
    "tenant_id": "tenant-b",
    "popularity": 9000,
    "published_at": "2026-11-29T11:00:00Z",
    "quality": 0.97
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/a6?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Loa Bluetooth mini",
    "status": "published",
    "category": "audio",
    "tenant_id": "tenant-a",
    "popularity": 2200,
    "published_at": "2026-11-27T10:00:00Z",
    "quality": 0.90
  }'

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Nếu tất cả thao tác thành công, _count dự kiến là 6. Hai document a4 và a5 có popularity cao nhưng khác trạng thái/tenant để kiểm tra filter candidate.

### 9.4. Chạy baseline BM25

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "bool": {
        "must": [
          { "match": { "title": "tai nghe bluetooth" } }
        ],
        "filter": [
          { "term": { "status": "published" } },
          { "term": { "tenant_id": "tenant-a" } }
        ]
      }
    },
    "_source": ["title", "popularity", "published_at"],
    "size": 10
  }'
~~~

Kỳ vọng candidate gồm **a1, a2 và a3**. Document a4 bị loại do status draft; a5 bị loại do tenant khác. Thứ tự và _score phụ thuộc thống kê BM25 của index; không hardcode điểm tuyệt đối.

### 9.5. Chạy Script Score

Dùng công thức popularity + recency đơn giản:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "script_score": {
        "query": {
          "bool": {
            "must": [
              { "match": { "title": "tai nghe bluetooth" } }
            ],
            "filter": [
              { "term": { "status": "published" } },
              { "term": { "tenant_id": "tenant-a" } }
            ]
          }
        },
        "script": {
          "source": "double p = doc['\''popularity'\''].size() == 0 ? 0.0 : Math.max(0.0, doc['\''popularity'\''].value); double r = 0.0; if (doc['\''published_at'\''].size() != 0) { long t = doc['\''published_at'\''].value.toInstant().toEpochMilli(); double age = Math.max(0.0, (params.now_millis - t) / 86400000.0); r = Math.exp(-Math.log(2.0) * age / params.half_life_days); } return _score * (1.0 + 0.1 * Math.min(Math.log1p(p), 5.0)) + 0.2 * r;",
          "params": {
            "now_millis": 1795900000000,
            "half_life_days": 14.0
          }
        }
      }
    },
    "_source": ["title", "popularity", "published_at"],
    "size": 10,
    "track_total_hits": false
  }'
~~~

Trong shell Bash, JSON nằm trong chuỗi single-quoted. Phần nháy đơn của Painless được escape để shell truyền đúng nội dung. Nếu dùng PowerShell hoặc Kibana Dev Tools, chuyển cú pháp quoting tương ứng; không copy nguyên cách escape Bash sang mọi terminal.

Kết quả vẫn chỉ có **a1, a2, a3** do filter. Thứ tự có thể thay đổi vì popularity và recency bổ sung tín hiệu. Thử đổi trọng số trong params và quan sát ranking; không thay source script cho từng lần thử.

### 9.6. Kiểm tra field thiếu

Thêm một document không có popularity:

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/a7?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Tai nghe Bluetooth thể thao",
    "status": "published",
    "category": "audio",
    "tenant_id": "tenant-a",
    "published_at": "2026-11-29T09:00:00Z"
  }'
~~~

Chạy lại Script Score. Document a7 không được làm truy vấn lỗi vì script dùng size() để gán popularity mặc định bằng 0. Nếu bỏ guard và đọc .value trực tiếp, script có thể lỗi khi gặp document thiếu field.

### 9.7. Xem giải thích score

Dùng Explain API cho một document cụ thể:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_explain/a1" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "script_score": {
        "query": {
          "match": {
            "title": "tai nghe bluetooth"
          }
        },
        "script": {
          "source": "_score * params.weight",
          "params": {
            "weight": 1.2
          }
        }
      }
    }
  }'
~~~

Explain giúp hiểu một document cụ thể được match và tính score ra sao. Nó không thay thế benchmark trên toàn bộ query set; không bật explain cho mọi request production vì response lớn và chi phí chẩn đoán.

### 9.8. Dùng Profile API khi cần chẩn đoán

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "profile": true,
    "query": {
      "script_score": {
        "query": {
          "bool": {
            "must": [
              { "match": { "title": "tai nghe bluetooth" } }
            ],
            "filter": [
              { "term": { "status": "published" } },
              { "term": { "tenant_id": "tenant-a" } }
            ]
          }
        },
        "script": {
          "source": "_score * (1.0 + params.boost)",
          "params": {
            "boost": 0.1
          }
        }
      }
    },
    "size": 10
  }'
~~~

Profile API cho biết thời gian các phần query ở từng shard, nhưng bản thân profiling có overhead và không phản ánh hoàn toàn latency end-to-end. Chỉ dùng để chẩn đoán có mục tiêu, sau đó đo lại bằng tải bình thường.

### 9.9. Dọn index lab

Chỉ chạy khi xác nhận index do bạn tạo và không còn cần:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Lệnh xóa toàn bộ index. Không dùng với index nghiệp vụ.

## 10. Benchmark và đánh giá chất lượng ranking

### 10.1. Benchmark phải thay đổi từng yếu tố

Một kế hoạch benchmark có thể thử:

| Run | Candidate query | Scoring | Mục tiêu |
|---|---|---|---|
| A | Match + filter | BM25 | Baseline |
| B | Match + filter | Field value factor | Kiểm tra boost dựng sẵn |
| C | Match + filter | Script popularity | Chi phí script tối thiểu |
| D | Match + filter | Popularity + recency | Công thức nhiều tín hiệu |
| E | Match + filter hẹp | Script đầy đủ | Đo lợi ích prefilter |
| F | Match rộng | Script đầy đủ | Đo rủi ro candidate lớn |

Giữ nguyên corpus, mapping, shard, refresh và concurrency. Chạy warm-up, lặp nhiều lượt và ghi median/p95/p99. Đừng so một lượt chạy đơn lẻ.

### 10.2. Metrics cần ghi

| Metric | Ý nghĩa |
|---|---|
| Search latency p50/p95/p99 | Thời gian người dùng thực sự chờ |
| Query CPU / profile time | Chi phí thực thi query/script theo shard |
| Candidate count | Số document đi vào scoring |
| Script compilation count/time | Phát hiện source churn hoặc cache kém |
| Heap/GC | Áp lực bộ nhớ và pause |
| Shard-level latency | Phát hiện shard chậm hoặc skew |
| Throughput queries/s | Khả năng chịu tải |
| Precision@k, Recall@k | Độ chính xác và độ bao phủ |
| NDCG@k, MRR | Chất lượng thứ hạng |
| Score distribution | Phát hiện boost quá lớn hoặc score lệch |

Không chỉ tối ưu latency. Một script rất nhanh nhưng làm kết quả sai thứ tự vẫn là một thay đổi tệ. Ngược lại, một cải thiện relevance nhỏ có thể không đáng nếu p99 tăng mạnh trên workload lớn.

### 10.3. Candidate set là biến quan trọng nhất

So sánh query bên trong:

~~~text
A. match_all
B. match title
C. match title + tenant/status filters
D. match title + filters + date/price range
~~~

Cùng một script nhưng số candidate giảm từ hàng trăm nghìn xuống vài trăm có thể thay đổi latency đáng kể. Ghi lại candidate count hoặc dùng profile/diagnostic query phù hợp để hiểu tác động.

### 10.4. Dùng ngưỡng chất lượng và ngân sách latency

Đặt ngưỡng theo sản phẩm, ví dụ:

- Precision@10 không giảm quá ngưỡng được thống nhất.
- NDCG@10 tăng đủ để biện minh cho chi phí.
- p95/p99 không vượt SLO tìm kiếm.
- Error rate và script failures bằng 0.
- CPU/heap còn headroom cho traffic cao điểm.
- Không có tenant hoặc shard nào bị ảnh hưởng bất cân xứng.

Không có một ngưỡng score chung cho mọi index. Nếu dùng min_score, hiệu chỉnh nó trên tập query và dữ liệu đã gán nhãn, không chọn một con số chỉ vì trông hợp lý.

## 11. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Script lỗi khi document thiếu field | Đọc .value mà không kiểm tra size | Guard bằng doc[field].size() |
| Script trả negative score | Công thức trừ tín hiệu hoặc field âm | Clamp/normalize và bảo đảm score không âm |
| Score thành NaN/Infinity | Chia 0, log giá trị sai, overflow | Kiểm tra miền đầu vào và giới hạn phép tính |
| Query chậm khi index lớn | Inner query quá rộng | Thu hẹp candidate bằng match/filter |
| Heap tăng | Đọc source, fielddata hoặc buffer lớn | Dùng doc values, tránh fielddata text |
| Compilation tăng liên tục | Ghép tham số vào script source | Giữ source ổn định, truyền params |
| Popularity lấn át BM25 | Giá trị field lớn hoặc boost không giới hạn | log1p, cap, weight nhỏ và benchmark |
| Nội dung tương lai có recency tối đa | Tuổi được clamp về 0 | Lọc timestamp tương lai hoặc đổi chính sách |
| Fuzzy/vector/script query bị từ chối | expensive queries bị tắt | Dùng query khác hoặc giới hạn candidate; không bật setting tùy tiện |
| Thứ hạng khác giữa các trang | now_millis thay đổi giữa requests | Cố định now trong phiên tìm kiếm, dùng PIT khi phù hợp |
| Score threshold bỏ nhầm kết quả | min_score không được hiệu chỉnh | Đánh giá trên relevance labels |
| Profile cho kết quả rất chậm | Profiling overhead | Dùng để chẩn đoán, benchmark lại không profile |

### 11.1. Trình tự chẩn đoán

1. Xác nhận mapping và field doc values.
2. Chạy query bên trong không có Script Score để xem candidate và baseline BM25.
3. Kiểm tra số candidate sau filter.
4. Thử script tối giản như _score để cô lập overhead.
5. Thêm từng tín hiệu một và kiểm tra missing values.
6. Dùng Explain cho vài document và Profile trên một query đại diện.
7. So p95/p99 và relevance metrics trên cùng tập dữ liệu.
8. Nếu script không còn cần thiết, chuyển sang function_score hoặc tiền tính field.

## 12. Phân trang và tính ổn định của score

Nếu score phụ thuộc thời gian hiện tại, mỗi trang truy vấn có thể có điểm khác nhau khi thời gian trôi qua. Điều đó có thể khiến document đổi thứ tự giữa page 1 và page 2.

Để phân trang ổn định:

- Ứng dụng tính now_millis một lần khi bắt đầu phiên tìm kiếm.
- Dùng lại đúng giá trị đó cho tất cả request trong cùng phiên.
- Nếu cần snapshot ổn định trên index đang thay đổi, cân nhắc Point in Time (PIT).
- Dùng sort ổn định, thêm tie-breaker duy nhất nếu cần.
- Với search_after, truyền lại sort values từ response và giữ nguyên tham số scoring.

Không truyền một giá trị now mới ở mỗi trang nếu mục tiêu là duyệt một kết quả nhất quán.

## 13. Java và Spring Data Elasticsearch

### 13.1. Quản lý script trong ứng dụng

Ứng dụng nên tách:

- Source script có version và review.
- Params thay đổi theo request.
- Validation cho trọng số, half-life, thời gian và ngưỡng.
- Query builder tạo inner query có filter.
- Metrics ghi candidate size, latency, failures và fallback.

Không để client ngoài gửi tùy ý Painless source. API ứng dụng nên nhận các tham số nghiệp vụ đã kiểm tra, không nhận script code.

### 13.2. Truyền now_millis từ Java

~~~java
import java.time.Clock;

public final class RankingParameters {
    private final Clock clock;

    public RankingParameters(Clock clock) {
        this.clock = clock;
    }

    public long nowMillis() {
        return clock.millis();
    }
}
~~~

Dùng Clock giúp test có thể cố định thời gian. Trong cùng một lượt phân trang, lưu nowMillis và dùng lại thay vì gọi clock cho mỗi request.

### 13.3. Query DSL phía Java/Spring

JSON logic mà client cần tạo tương đương:

~~~json
{
  "query": {
    "script_score": {
      "query": {
        "bool": {
          "must": [
            { "match": { "title": "tai nghe bluetooth" } }
          ],
          "filter": [
            { "term": { "tenant_id": "tenant-a" } },
            { "term": { "status": "published" } }
          ]
        }
      },
      "script": {
        "id": "content-ranking-v1",
        "params": {
          "weight": 1.15
        }
      }
    }
  },
  "size": 20,
  "track_total_hits": false
}
~~~

API builder cụ thể thay đổi theo phiên bản Elasticsearch Java API Client và Spring Data Elasticsearch. Hãy kiểm tra JSON thực tế gửi đi, version tương thích và cách response được deserialize. Không dựa vào tên method cũ từ một phiên bản thư viện khác.

### 13.4. Những kiểm thử tích hợp nên có

- Document thiếu popularity hoặc published_at không làm script lỗi.
- Popularity âm được xử lý theo chính sách.
- Half-life bằng 0 bị từ chối ở tầng ứng dụng.
- now_millis cố định tạo thứ tự ổn định.
- Filter tenant/status luôn được áp dụng.
- Script version mới không làm mất baseline query.
- Query khi search.allow_expensive_queries=false được xử lý có chủ đích.
- Thứ hạng được kiểm tra bằng expected hit IDs và relevance labels, không chỉ score tuyệt đối.

## 14. Bảo mật và vận hành

- Không nhận source script trực tiếp từ người dùng.
- Chỉ dùng Painless và API/contexts được cluster cho phép.
- Giới hạn params theo miền hợp lệ, tránh số âm hoặc quá lớn.
- Không dùng script để bỏ qua filter tenant hoặc authorization.
- Tránh log toàn bộ params nếu có dữ liệu nhạy cảm.
- Dùng stored script ID có version và kiểm soát quyền cập nhật.
- Theo dõi script compilation, failures, query latency và expensive query rejections.
- Kiểm tra ảnh hưởng theo shard và tenant; query tập trung có thể tạo hot shard.
- Nếu score phụ thuộc dữ liệu có thể tính trước, cân nhắc cập nhật field ở ingest thay vì tính mỗi lần search.
- Có rollback về query BM25/function_score nếu script gây regression.

## 15. Checklist trước khi đưa Script Score vào production

- [ ] Đã xác nhận BM25/boost/function_score không đủ đáp ứng yêu cầu.
- [ ] Query bên trong thu hẹp candidate bằng match và filter phù hợp.
- [ ] Script chỉ đọc các field cần thiết qua doc values.
- [ ] Mọi field có thể thiếu đều được guard trước khi đọc value.
- [ ] Field text không bị truy cập bằng doc values không tồn tại.
- [ ] Script không đọc/parse _source trong hot path nếu có lựa chọn khác.
- [ ] Công thức clamp giá trị âm, NaN/Infinity và tín hiệu quá lớn.
- [ ] Score trả về là số hữu hạn, không âm.
- [ ] Tham số động được truyền qua params; source script ổn định.
- [ ] Script compilation cache được tận dụng; source không churn theo request.
- [ ] Đã đánh giá function_score và decay functions dựng sẵn.
- [ ] Candidate count, p95/p99, CPU, heap và shard latency được đo.
- [ ] size và track_total_hits không bị hiểu nhầm là giới hạn candidate scoring.
- [ ] min_score không được dùng thay cho pre-filter.
- [ ] Đã xác nhận search.allow_expensive_queries và chính sách cluster.
- [ ] Nếu dùng vector similarity, candidate set và vector dimension được kiểm soát.
- [ ] now_millis cố định trong cùng phiên phân trang nếu score phụ thuộc thời gian.
- [ ] Có golden queries, relevance labels và rollback plan.
- [ ] Script/version/params được quản lý trong quy trình phát hành.

## 16. Bài tập tự kiểm tra

1. Script Score khác BM25 ở điểm nào? _score trong script đại diện cho điều gì?
2. Vì sao Script Score có thể chậm khi inner query là match_all?
3. Giải thích vì sao size=10 không có nghĩa chỉ có 10 document chạy script.
4. Vì sao min_score không phải cách pre-filter candidate?
5. Viết Painless script đọc popularity có guard field thiếu.
6. Vì sao doc values phù hợp cho scoring hơn đọc _source?
7. Khi nào field_value_factor đủ thay thế Script Score?
8. Phân biệt score_mode và boost_mode trong function_score.
9. Với half-life 14 ngày, recency thay đổi thế nào khi document già thêm 14 ngày?
10. Vì sao phải clamp popularity và kiểm tra giá trị âm?
11. Nếu score script trả NaN hoặc Infinity, điều gì có thể xảy ra?
12. Tại sao truyền tham số qua params tốt hơn ghép vào source?
13. Khi nào nên dùng stored script? Stored script có loại bỏ chi phí chạy script per document không?
14. Vì sao script cosineSimilarity trên hàng triệu candidate có thể đắt hơn kNN?
15. Thiết kế benchmark so sánh BM25, field_value_factor và script_score với cùng corpus.
16. Làm sao giữ phân trang ổn định khi score phụ thuộc now?
17. Nếu search.allow_expensive_queries=false, cần đánh giá những phương án nào?
18. Đề xuất ba tín hiệu nghiệp vụ cho một catalog và giải thích cách kiểm soát trọng số để không lấn át độ khớp văn bản.

## 17. Tài liệu tham khảo chính thức

- [Elasticsearch — Script score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-script-score): cấu trúc script_score, _score, doc values, vector functions và giới hạn chi phí.
- [Elasticsearch — Function score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-function-score): field_value_factor, weight, decay, score_mode và boost_mode.
- [Elasticsearch — Painless contexts](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-contexts): biến và API được phép trong từng context.
- [Elasticsearch — Script caching](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting-use-parameters): sử dụng params và cache compiled scripts.
- [Elasticsearch — Doc values](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values): truy cập field theo dạng cột cho query/sort/aggregation.
- [Elasticsearch — Search profile](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile): chẩn đoán chi phí query theo shard.
- [Elasticsearch — Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search): min_score, track_total_hits, size, search_after và các tùy chọn tìm kiếm.
- [Elasticsearch — kNN search](https://www.elastic.co/docs/solutions/search/vector/knn): tìm kiếm vector approximate và pre-filtering.

**Ghi nhớ:** Script Score mạnh vì có thể kết hợp _score với tín hiệu nghiệp vụ, nhưng mỗi candidate đều có thể phải chạy script. Hãy ưu tiên query/filter chọn đúng candidate, đọc doc values, truyền params thay vì tạo source mới, giới hạn công thức và đo cả relevance lẫn chi phí. Khi function_score hoặc boost dựng sẵn đã đủ, chọn chúng để giữ đường tìm kiếm đơn giản và dễ vận hành.

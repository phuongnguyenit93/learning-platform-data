# Sampler và kiểm soát chi phí phân tích trên dữ liệu lớn

Khi một truy vấn khớp hàng triệu document, các aggregation như `terms`, `significant_terms`, histogram hoặc nhiều tầng sub-aggregation có thể phải xử lý một tập dữ liệu rất lớn. Một số bài toán phân tích không cần quét toàn bộ tập kết quả để tìm tín hiệu ban đầu; ví dụ, muốn khám phá những từ khóa nổi bật trong các document phù hợp nhất với truy vấn. **Sampler aggregation** giới hạn phạm vi của các sub-aggregation vào một mẫu gồm những document có điểm relevance cao trên từng shard, nhờ đó giảm lượng dữ liệu phải phân tích.

Bài học thuộc chương **Aggregation nâng cao** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung giải thích cách dùng `sampler` và `diversified_sampler`, cách điều khiển `shard_size`, cách đọc `doc_count` trong sample, ảnh hưởng của relevance score và shard distribution, cũng như các giới hạn khi dùng mẫu để phân tích dữ liệu lớn. Bài thực hành dùng catalog và nội dung bài viết để so sánh aggregation toàn bộ với aggregation trên mẫu, sau đó áp dụng vào Java API Client và Spring Data Elasticsearch.

Điểm cần nhớ ngay từ đầu: **sampler là mẫu ưu tiên document có score cao, không phải mẫu ngẫu nhiên đại diện cho toàn bộ index**. Nó phù hợp để tập trung phân tích vào nhóm kết quả liên quan nhất; không phù hợp để suy ra tổng số, tỷ lệ hoặc trung bình chính xác của toàn bộ dữ liệu.

## 1. Vì sao aggregation trên dữ liệu lớn tốn tài nguyên?

Aggregation thường chạy trên tập document đã thỏa query. Chi phí tăng theo số document được thu thập, số field cần đọc, số bucket tạo ra và số sub-aggregation phải tính.

Ví dụ một dashboard tìm kiếm:

- Người dùng tìm `elasticsearch`.
- Query khớp 8 triệu bài viết.
- Aggregation nhóm theo `tags`, `author`, `category`.
- Mỗi bucket lại có `avg`, `percentiles` và một `terms` sub-aggregation.

Ngay cả khi response chỉ trả 20 bucket, Elasticsearch vẫn có thể phải thu thập và xử lý rất nhiều document để tìm các bucket đó.

| Yếu tố | Vì sao làm tăng chi phí |
| --- | --- |
| Tập document lớn | Nhiều document cần được xét trong quá trình aggregation |
| Field cardinality cao | Có nhiều giá trị khác nhau, dễ tạo nhiều bucket |
| Nhiều tầng sub-aggregation | Mỗi bucket có thêm công việc tính toán |
| Script aggregation | Chạy logic bổ sung trên từng document được thu thập |
| Percentile và metric phức tạp | Cần giữ hoặc tổng hợp trạng thái tính toán |
| Nhiều shard | Mỗi shard thu thập candidate riêng, coordinating node phải reduce |
| `size`/`shard_size` lớn | Tăng bucket, candidate, bộ nhớ và dữ liệu truyền giữa shard |

Không phải aggregation nào cũng có cùng độ phức tạp. Một `value_count` trên field có doc values thường nhẹ hơn một cây `terms` nhiều tầng với script. Hãy xác định phần tốn chi phí bằng Profile API, slow log và benchmark trên dữ liệu gần production.

### 1.1. Sampler giới hạn phạm vi của sub-aggregation

Sampler là một **filtering bucket aggregation**. Nó chọn một số document có score cao từ mỗi shard rồi chỉ chạy các sub-aggregation trên những document được chọn.

~~~mermaid
flowchart TD
    A["Top-level query"] --> B["Các shard nhận query"]
    B --> C["Tính relevance score"]
    C --> D["Mỗi shard chọn tối đa shard_size document"]
    D --> E["Sampler bucket"]
    E --> F["Sub-aggregation"]
    F --> G["Buckets / metrics / significant terms"]
    G --> H["Coordinating node reduce"]
~~~

Ví dụ: thay vì phân tích tất cả 8 triệu bài viết khớp, cấu hình `shard_size: 200` trên 8 shard sẽ giới hạn mẫu ở mức tối đa xấp xỉ 1.600 document trước khi chạy sub-aggregation. Con số thực tế có thể thấp hơn nếu shard không có đủ document phù hợp.

Đây là giới hạn theo từng shard, **không phải một giới hạn toàn cluster**. Với N shard và `shard_size = S`, số document mẫu tối đa xấp xỉ N × S.

## 2. Sampler aggregation hoạt động như thế nào?

Cấu trúc cơ bản:

~~~json
{
  "aggs": {
    "sample": {
      "sampler": {
        "shard_size": 200
      },
      "aggs": {
        "by_tag": {
          "terms": {
            "field": "tags",
            "size": 10
          }
        }
      }
    }
  }
}
~~~

Các thành phần:

- `sample`: tên aggregation do ứng dụng đặt.
- `sampler`: khai báo loại aggregation lấy mẫu.
- `shard_size`: số document có score cao nhất được thu thập trên mỗi shard.
- `aggs`: những aggregation con chạy trên sample.

Nếu không khai báo `shard_size`, giá trị mặc định hiện hành là 100. Hãy kiểm tra tài liệu theo phiên bản Elasticsearch đang dùng trước khi phụ thuộc vào giá trị mặc định.

### 2.1. Sampler dựa trên relevance score

Sampler chọn document theo score được tạo từ top-level query. Vì vậy, query nên thể hiện đúng mức độ liên quan mà bạn muốn tập trung phân tích.

Ví dụ:

~~~http
POST /articles/_search?size=0
Content-Type: application/json

{
  "query": {
    "match": {
      "body": "elasticsearch aggregation"
    }
  },
  "aggs": {
    "sample": {
      "sampler": {
        "shard_size": 200
      },
      "aggs": {
        "tags": {
          "terms": {
            "field": "tags",
            "size": 10
          }
        }
      }
    }
  }
}
~~~

Query `match` tạo score dựa trên mức độ phù hợp của nội dung với cụm từ tìm kiếm. Sampler ưu tiên những bài viết có score cao, sau đó aggregation `tags` phân tích các tag trong nhóm bài viết đó.

Nếu top-level query chỉ dùng filter context hoặc tất cả document có score giống nhau, score không phân biệt được mức độ liên quan. Khi đó sampler vẫn giới hạn số document, nhưng mẫu không mang ý nghĩa “những kết quả liên quan nhất” như mong đợi.

**Thiết kế query trước, chọn sampler sau.** Sampler không tự biết document nào quan trọng về nghiệp vụ; nó chỉ sử dụng score do query tạo ra.

### 2.2. Sampler là mẫu top-score, không phải mẫu random

Đặc tính này quyết định cách diễn giải kết quả:

| Đặc điểm | Sampler |
| --- | --- |
| Cách chọn | Document có score cao trên từng shard |
| Mục tiêu | Tập trung phân tích nhóm kết quả liên quan nhất |
| Có đại diện cho toàn index không? | Không được bảo đảm |
| Có thể dùng để ước lượng tổng số document không? | Không |
| Có thể dùng để khám phá từ khóa liên quan? | Có, nếu query score phản ánh đúng relevance |
| Có thể dùng để tính tỷ lệ chính xác toàn bộ? | Không |

Một từ khóa phổ biến trong toàn index nhưng xuất hiện chủ yếu ở các document có score thấp có thể ít xuất hiện trong sample. Ngược lại, một từ khóa hiếm trong toàn index nhưng tập trung ở những document có score cao có thể nổi bật trong sample.

Đó là chủ đích của sampler: thu hẹp phân tích vào phần kết quả có chất lượng relevance cao, không tái tạo phân bố của toàn bộ index.

## 3. Đọc kết quả sampler và doc_count

Response aggregation có thể có dạng:

~~~json
{
  "aggregations": {
    "sample": {
      "doc_count": 200,
      "tags": {
        "doc_count_error_upper_bound": 0,
        "sum_other_doc_count": 0,
        "buckets": [
          {
            "key": "elasticsearch",
            "doc_count": 150
          },
          {
            "key": "logstash",
            "doc_count": 50
          }
        ]
      }
    }
  }
}
~~~

Ý nghĩa:

- `sample.doc_count`: số document đã được đưa vào sample.
- `tags.doc_count`: tổng document trong phạm vi aggregation `tags`, theo sample.
- `buckets[*].doc_count`: số document mẫu chứa giá trị của bucket tương ứng.

Nếu `sample.doc_count = 200`, điều đó không có nghĩa toàn index chỉ có 200 document phù hợp. Nó có nghĩa sub-aggregation chỉ được chạy trên 200 document mẫu.

Không nhân `doc_count` với một hệ số để suy ra số lượng toàn index. Sampler không lấy mẫu ngẫu nhiên với xác suất cố định; document được chọn theo relevance score.

### 3.1. Sub-aggregation chỉ thấy sample

Ví dụ:

~~~json
{
  "aggs": {
    "sample": {
      "sampler": {
        "shard_size": 100
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price"
          }
        },
        "categories": {
          "terms": {
            "field": "category",
            "size": 10
          }
        }
      }
    }
  }
}
~~~

`average_price.value` là giá trung bình trên các document mẫu có field `price`, không phải giá trung bình của toàn bộ document khớp. Bucket `categories` cũng chỉ phản ánh sample.

Ngay cả metric tưởng như đơn giản như `sum`, `avg`, `min`, `max`, `value_count` hoặc `cardinality` cũng không tự động trở thành thống kê toàn bộ khi đặt dưới sampler.

### 3.2. Phân biệt số document mẫu và số bucket

Một document có thể chứa nhiều giá trị của field dạng array. Vì vậy, tổng `doc_count` của các bucket terms có thể lớn hơn `sample.doc_count` nếu một document xuất hiện trong nhiều bucket.

Ví dụ:

| Document mẫu | Tags |
| --- | --- |
| D1 | elasticsearch, search |
| D2 | elasticsearch, java |
| D3 | java, spring |

`sample.doc_count = 3`, nhưng bucket count có thể là:

| Tag | doc_count |
| --- | ---: |
| elasticsearch | 2 |
| search | 1 |
| java | 2 |
| spring | 1 |

Tổng bucket count là 6 vì một document có thể đóng góp vào nhiều bucket.

## 4. Điều chỉnh shard_size để cân bằng chi phí và chất lượng sample

`shard_size` là tham số chính để kiểm soát lượng document mà sampler thu thập ở mỗi shard.

| shard_size | Tác động thường gặp |
| ---: | --- |
| Nhỏ | Ít document được phân tích, chi phí thấp, dễ bỏ sót chủ đề ít phổ biến |
| Trung bình | Cân bằng giữa độ tập trung và độ đa dạng trong nhóm kết quả liên quan |
| Lớn | Nhiều document hơn, aggregation tốn tài nguyên hơn và sample có thể bao phủ nhiều tín hiệu hơn |

Không có một giá trị tối ưu cho mọi index. Cần thử nhiều mức trên query và dữ liệu thực tế.

### 4.1. shard_size không phải size của response

Hai tham số có phạm vi khác nhau:

| Tham số | Phạm vi |
| --- | --- |
| Search `size` | Số hit trả về trong `hits.hits` |
| Sampler `shard_size` | Số document sample mỗi shard dùng cho sub-aggregation |
| `terms.size` | Số bucket terms tối đa được trả về |
| `terms.shard_size` | Số candidate bucket mỗi shard gửi lên coordinating node |

Ví dụ:

~~~json
{
  "size": 0,
  "aggs": {
    "sample": {
      "sampler": {
        "shard_size": 300
      },
      "aggs": {
        "top_tags": {
          "terms": {
            "field": "tags",
            "size": 10,
            "shard_size": 30
          }
        }
      }
    }
  }
}
~~~

Ở đây:

- `size: 0` không trả hit cho client.
- `sampler.shard_size: 300` giới hạn document sample ở mỗi shard.
- `top_tags.size: 10` trả tối đa 10 bucket cuối cùng.
- `top_tags.shard_size: 30` điều khiển số candidate terms mỗi shard gửi để reduce.

Hai loại `shard_size` này không thay thế nhau: một loại giới hạn document mẫu, loại kia giới hạn candidate bucket.

### 4.2. Ước lượng sample size toàn cluster

Giả sử:

- Index có 6 primary shard được search.
- `sampler.shard_size = 250`.
- Mỗi shard có ít nhất 250 document phù hợp.

Sample tối đa xấp xỉ:

\[
6 \times 250 = 1.500 \text{ documents}
\]

Nếu chỉ 4 shard có đủ 250 document, còn hai shard có ít hơn, tổng sample sẽ nhỏ hơn 1.500. Sampler hoạt động theo shard, vì vậy số lượng sample không nhất thiết bằng một con số cố định toàn cluster.

Khi thay đổi số shard, routing hoặc phân bố document, thành phần sample cũng có thể thay đổi dù `shard_size` giữ nguyên.

### 4.3. Cách benchmark shard_size

Một quy trình thực tế:

1. Chọn một tập query đại diện cho traffic thật.
2. Chạy aggregation không sampler trên tập dữ liệu nhỏ hoặc môi trường benchmark để có baseline.
3. Chạy sampler với các mức `shard_size` như 50, 100, 250, 500.
4. Ghi lại `took`, CPU, heap, số bucket và kết quả khám phá.
5. Đánh giá xem mức nào đủ tốt cho use case.
6. Chọn giới hạn mặc định theo endpoint và cho phép điều chỉnh nội bộ có kiểm soát.

Không chỉ so sánh thời gian. Một sample chạy nhanh nhưng không còn phát hiện được tín hiệu mà sản phẩm cần thì không có ích.

## 5. Diversified sampler: tránh một giá trị chiếm hết sample

Sampler thông thường chọn các document có score cao. Nếu một tác giả, khách hàng hoặc sản phẩm tạo ra rất nhiều document có score cao, sample có thể bị tập trung vào một vài thực thể đó.

`diversified_sampler` bổ sung cơ chế giới hạn số document được chọn cho mỗi giá trị của một field hoặc script. Mục tiêu là tăng độ đa dạng của sample.

Ví dụ:

- Một truy vấn tìm `elasticsearch`.
- Một tác giả có 500 bài viết liên quan và chiếm hầu hết document top-score.
- Nếu chỉ dùng sampler, các bài của tác giả đó có thể chiếm phần lớn sample.
- Nếu dùng diversified sampler theo `author_id`, mỗi tác giả chỉ đóng góp tối đa một số document được cấu hình.

~~~json
{
  "aggs": {
    "diverse_sample": {
      "diversified_sampler": {
        "field": "author_id",
        "shard_size": 200,
        "max_docs_per_value": 2
      },
      "aggs": {
        "topics": {
          "significant_terms": {
            "field": "tags",
            "size": 10
          }
        }
      }
    }
  }
}
~~~

`max_docs_per_value: 2` cho phép tối đa hai document cho mỗi giá trị `author_id` trong sample của từng shard.

Nếu bỏ `max_docs_per_value`, mặc định hiện hành là 1. Hãy kiểm tra tài liệu phiên bản đang dùng để xác nhận default.

### 5.1. Chọn field đa dạng hóa đúng

Field dùng để đa dạng hóa phải đại diện cho thực thể mà bạn muốn tránh bị lặp quá nhiều.

| Mục tiêu | Field có thể dùng |
| --- | --- |
| Tránh một tác giả chiếm sample | `author_id` |
| Tránh một sản phẩm chiếm sample | `product_id` |
| Tránh một tenant chiếm sample | `tenant_id` |
| Tránh một nguồn tin chiếm sample | `source_id` |
| Tránh một nhóm nội dung chiếm sample | `category` |

Chọn field sai có thể làm sample mất ý nghĩa:

- Field gần như duy nhất cho mọi document: diversification ít tác dụng.
- Field chỉ có vài giá trị: sample có thể bị giới hạn quá mạnh vào một số nhóm.
- Field không ổn định hoặc thiếu nhiều: kết quả đa dạng hóa khó dự đoán.

Nếu cần đa dạng hóa theo khóa tổng hợp, có thể dùng script tạo giá trị kết hợp, nhưng script làm tăng chi phí và phải được kiểm thử cẩn thận.

### 5.2. Diversification chỉ được áp dụng trong từng shard

Đây là giới hạn rất quan trọng. Logic khử trùng lặp của `diversified_sampler` áp dụng **ở cấp shard**, không phải một bộ đếm toàn cluster.

Giả sử `author_id = A17` có document trên 4 shard và `max_docs_per_value = 1`. Mỗi shard có thể đóng góp một document của tác giả A17. Vì vậy sample cuối cùng vẫn có thể chứa nhiều hơn một document của cùng tác giả khi reduce kết quả từ các shard.

Không diễn giải `max_docs_per_value` là giới hạn toàn cluster. Nếu yêu cầu đa dạng hóa toàn cục tuyệt đối, cần thiết kế dữ liệu hoặc bước xử lý bổ sung phù hợp.

### 5.3. execution_hint

`execution_hint` ảnh hưởng cách quản lý giá trị dùng cho deduplication:

| Hint | Cách giữ giá trị | Lưu ý |
| --- | --- | --- |
| `map` | Giữ trực tiếp field values | Có thể phù hợp khi số lượng value cần theo dõi nhỏ |
| `global_ordinals` | Giữ ordinal từ Lucene index | Thường là mặc định nếu khả dụng |
| `bytes_hash` | Giữ hash của field value | Có khả năng collision, có thể tạo false positive khi khử trùng lặp |

Mỗi lựa chọn giữ tối đa số lượng giá trị liên quan đến `shard_size` trong bộ nhớ. Elasticsearch có thể bỏ qua hint nếu không áp dụng được; không có bảo đảm tương thích ngược cho các hint này giữa mọi phiên bản.

Chỉ đặt `execution_hint` sau khi đo bằng workload thực tế. Không chọn `bytes_hash` chỉ vì nghe có vẻ nhẹ hơn nếu độ chính xác của deduplication quan trọng.

## 6. Kết hợp sampler với significant_terms

Một use case điển hình của sampler là khám phá những term có ý nghĩa trong nhóm document liên quan đến query.

`significant_terms` tìm những term xuất hiện nổi bật trong foreground set so với background set. Nếu foreground có hàng triệu document, việc giới hạn foreground bằng sampler có thể giúp tập trung phân tích vào các document có score cao.

~~~http
POST /articles/_search?size=0
Content-Type: application/json

{
  "query": {
    "match": {
      "body": "javascript kibana"
    }
  },
  "aggs": {
    "relevant_sample": {
      "sampler": {
        "shard_size": 200
      },
      "aggs": {
        "interesting_tags": {
          "significant_terms": {
            "field": "tags",
            "size": 10,
            "exclude": ["javascript", "kibana"]
          }
        }
      }
    }
  }
}
~~~

Cách đọc:

- Top-level query tạo foreground document phù hợp với `javascript kibana`.
- Sampler chọn document top-score trên mỗi shard.
- `significant_terms` tìm tag nổi bật trong sample.
- Background statistics được dùng để so sánh mức độ phổ biến của term ngoài foreground theo semantics của aggregation.

Ví dụ này giúp khám phá tag gắn với nhóm bài viết liên quan nhất. Nó không cho biết tag phổ biến nhất trong toàn bộ index.

### 6.1. So sánh có và không có sampler

Không sampler:

~~~json
{
  "aggs": {
    "interesting_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10
      }
    }
  }
}
~~~

Có sampler:

~~~json
{
  "aggs": {
    "relevant_sample": {
      "sampler": {
        "shard_size": 200
      },
      "aggs": {
        "interesting_tags": {
          "significant_terms": {
            "field": "tags",
            "size": 10
          }
        }
      }
    }
  }
}
~~~

Hai truy vấn có thể cho các term nổi bật khác nhau vì foreground set khác nhau. Không nên xem sự khác biệt là lỗi; đó là khác biệt về câu hỏi phân tích:

- Không sampler: term nổi bật trong toàn bộ tập document khớp.
- Có sampler: term nổi bật trong nhóm document top-score được chọn từ từng shard.

### 6.2. Background filter và phạm vi so sánh

`significant_terms` hỗ trợ `background_filter` trong một số use case để thay đổi tập background so sánh. Khi kết hợp với sampler, hãy xác định rõ:

- Foreground là tập document nào sau top-level query và sampler?
- Background là toàn bộ index hay một tập đã lọc?
- Term nào cần loại khỏi kết quả vì đã có trong query?
- Bạn đang tìm từ khóa liên quan hay từ khóa khác biệt bất thường?

Nếu foreground và background không được chọn đúng, kết quả significant term có thể khó diễn giải dù query hợp lệ.

## 7. Giới hạn khi dùng sampler trong aggregation tree

Sampler cần relevance score để chọn document. Vì vậy, có một giới hạn quan trọng:

**Không đặt `sampler` hoặc `diversified_sampler` bên dưới một `terms` aggregation dùng `collect_mode: breadth_first`.**

Ở `breadth_first`, Elasticsearch có thể không giữ score theo cách sampler cần. Khi đó query sẽ báo lỗi thay vì chạy aggregation như mong muốn.

Ví dụ cấu trúc cần tránh:

~~~json
{
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "collect_mode": "breadth_first"
      },
      "aggs": {
        "sample": {
          "sampler": {
            "shard_size": 100
          }
        }
      }
    }
  }
}
~~~

Nếu cần sampler, hãy giữ nó ở cấp phù hợp với query score và cấu trúc aggregation. Thường đặt sampler làm aggregation cấp cao nhất rồi đặt các sub-aggregation cần phân tích bên dưới.

### 7.1. Hiểu sự khác nhau giữa query scope và global scope

`global` aggregation chuyển phạm vi sang toàn bộ document trong index và bỏ qua top-level query. Vì sampler chọn document dựa trên relevance score của query, không nên dùng global aggregation với kỳ vọng sample vẫn đại diện cho tập kết quả đã lọc ở top level.

Nếu mục tiêu là phân tích những document liên quan nhất với query, đặt sampler trong aggregation tree ở query scope như các ví dụ phía trên. Nếu mục tiêu là thống kê toàn bộ index, dùng global aggregation và sub-aggregation phù hợp mà không diễn giải kết quả như một relevance sample. Global aggregation chỉ được đặt ở cấp cao nhất; không thể lồng nó bên trong một bucket aggregation khác.

### 7.2. Một số nguyên tắc bố trí aggregation

| Cấu trúc | Gợi ý |
| --- | --- |
| Top-level query → sampler → terms | Phù hợp để phân tích bucket trong sample top-score |
| Top-level query → diversified_sampler → significant_terms | Phù hợp khi cần sample top-score đa dạng theo entity |
| terms (`breadth_first`) → sampler | Không hỗ trợ |
| Sampler → nhiều sub-aggregation | Hợp lệ về cấu trúc nhưng phải giới hạn số bucket và chi phí từng sub-aggregation |
| Sampler → metric exact toàn index | Không phù hợp vì metric chỉ chạy trên sample |

## 8. Sampler và các cách kiểm soát chi phí khác

Sampler không phải giải pháp duy nhất. Chọn cơ chế theo loại kết quả cần đạt.

| Cơ chế | Mục tiêu | Tính chất kết quả |
| --- | --- | --- |
| Top-level query/filter | Thu hẹp document trước aggregation | Chính xác trên tập document đã lọc |
| `sampler` | Phân tích nhóm document top-score | Có chủ đích relevance-biased |
| `diversified_sampler` | Sample top-score nhưng giảm lặp theo field | Có chủ đích relevance-biased và shard-local dedup |
| `terms` với `shard_size` | Cải thiện candidate bucket giữa shard | Vẫn có thể có count gần đúng tùy cách phân phối |
| `composite` aggregation | Duyệt bucket theo trang | Phù hợp khi cần đọc hết bucket |
| Pre-aggregation / Transform | Tạo dữ liệu tổng hợp trước | Tốt cho dashboard lặp lại, phụ thuộc lịch cập nhật |
| `size: 0` | Không trả hit khi chỉ cần aggregation | Giảm response hit, không tự giảm số document aggregation phải xét |
| Giới hạn `size`, bucket và sub-aggregation | Hạn chế output và bộ nhớ | Không thay thế lọc tập document đầu vào |

### 8.1. Lọc trước khi lấy mẫu

Nếu người dùng chỉ cần phân tích sản phẩm đang hoạt động ở một category, hãy đặt filter ở top-level query trước sampler:

~~~json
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
        { "term": { "status": "active" } },
        { "term": { "category": "audio" } }
      ]
    }
  },
  "aggs": {
    "sample": {
      "sampler": {
        "shard_size": 150
      },
      "aggs": {
        "brands": {
          "terms": {
            "field": "brand",
            "size": 10
          }
        }
      }
    }
  }
}
~~~

Filter làm giảm candidate set trước sampler và không đóng góp score. `match` tạo relevance score để sampler chọn document top-score trong nhóm đã lọc.

### 8.2. Khi cần kết quả chính xác

Không dùng sampler cho:

- Tổng doanh thu cần đối soát.
- Số đơn hàng chính xác.
- Tồn kho cần bảo đảm.
- Tỷ lệ lỗi dùng làm KPI chính thức.
- Phân phối đầy đủ của mọi bucket.
- Báo cáo tài chính hoặc tuân thủ.

Với những bài toán này:

1. Dùng top-level query để xác định chính xác tập dữ liệu.
2. Chọn aggregation phù hợp.
3. Giới hạn bucket theo nghiệp vụ.
4. Dùng composite aggregation nếu cần duyệt hết bucket.
5. Cân nhắc Transform/materialized summary cho dashboard lặp lại.
6. Benchmark và theo dõi thời gian, heap, shard và response size.

### 8.3. Random sampling là bài toán khác

Sampler và random sampling không đồng nghĩa:

- `sampler`: chọn document có score cao để tập trung vào relevance.
- Random sampling: chọn document theo xác suất để có mẫu ngẫu nhiên.

Elasticsearch hiện có `random_sampler` trong trạng thái Technical Preview ở tài liệu tương ứng; khả năng và chính sách hỗ trợ có thể thay đổi. Không nhầm nó với `sampler`, và không dùng tính năng preview cho workload production nếu chưa đánh giá trạng thái hỗ trợ của phiên bản đang triển khai.

Ngay cả khi lấy mẫu ngẫu nhiên, metric cũng có thể là ước lượng và cần hiểu cách scale kết quả, đặc biệt với cardinality. Với sampler top-score, không áp dụng hệ số scale ngẫu nhiên để suy ra tổng thể.

## 9. Kiểm soát chi phí ở tầng aggregation

Sampler giúp giới hạn số document mà sub-aggregation xử lý. Tuy nhiên, bản thân aggregation tree vẫn có thể tốn tài nguyên nếu cấu trúc quá rộng.

### 9.1. Giới hạn bucket

Với `terms` aggregation:

- Đặt `size` theo số bucket UI thực sự cần.
- Đặt `shard_size` có chủ đích nếu cần chất lượng candidate tốt hơn.
- Theo dõi `sum_other_doc_count`.
- Đọc `doc_count_error_upper_bound` khi được hỗ trợ.
- Không tăng `size` chỉ để che giấu thiết kế facet không rõ ràng.

Sampler không tự giới hạn số bucket mà sub-aggregation có thể tạo. Ví dụ một sample 500 document nhưng mỗi document chứa hàng nghìn tag khác nhau vẫn có thể tạo cardinality lớn.

### 9.2. Giảm sub-aggregation không cần thiết

Trước khi thêm metric vào mỗi bucket, hãy hỏi:

- Giao diện có thật sự hiển thị metric đó không?
- Có cần metric cho mọi bucket hay chỉ top bucket?
- Có thể tính ở bước truy vấn riêng không?
- Có thể lưu summary trước không?
- Có thể giảm số bucket hoặc số cấp lồng nhau không?

Ví dụ, `terms` theo `brand` rồi `terms` theo `sku` trong từng brand có thể tạo rất nhiều bucket. Nếu chỉ cần top 10 SKU theo từng brand, giới hạn rõ ràng ở từng cấp.

### 9.3. Hạn chế script và field cardinality

- Ưu tiên field có doc values phù hợp thay vì script tính lại mỗi document.
- Dùng keyword/numeric field cho bucket key.
- Không dùng text field chưa có keyword sub-field để terms aggregation.
- Nếu phải dùng script để tạo diversification key, giữ script đơn giản và benchmark.
- Kiểm tra field missing; document thiếu giá trị có thể không tham gia bucket hoặc dedup như bạn dự kiến.

### 9.4. Đo bằng Profile API và slow log

Profile API giúp xem thời gian thực thi của các thành phần aggregation và query:

~~~http
POST /articles/_search
Content-Type: application/json

{
  "size": 0,
  "profile": true,
  "query": {
    "match": {
      "body": "elasticsearch aggregation"
    }
  },
  "aggs": {
    "sample": {
      "sampler": {
        "shard_size": 200
      },
      "aggs": {
        "tags": {
          "terms": {
            "field": "tags",
            "size": 10
          }
        }
      }
    }
  }
}
~~~

Profile có overhead, vì vậy chỉ bật khi chẩn đoán. Kết hợp:

- Search slow log theo shard.
- `took` và client elapsed time.
- CPU, heap, GC và circuit breaker.
- Search thread pool queue/rejected.
- Số shard, số document mẫu và số bucket.

Không chỉ so sánh `took`; một aggregation có thể chạy nhanh trong dataset nhỏ nhưng tăng rất mạnh khi cardinality hoặc shard count thay đổi.

## 10. Lab: so sánh aggregation đầy đủ và sampler

Lab sử dụng dữ liệu bài viết có `body`, `tags`, `author_id`, `category` và `published_at`. Mục tiêu là tìm các tag liên quan đến nhóm bài viết khớp query.

### Bước 1. Tạo index và mapping

~~~http
PUT /articles-sampler-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "body": { "type": "text" },
      "tags": { "type": "keyword" },
      "author_id": { "type": "keyword" },
      "category": { "type": "keyword" },
      "published_at": { "type": "date" }
    }
  }
}
~~~

### Bước 2. Nạp dữ liệu minh họa

~~~http
POST /articles-sampler-lab/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"index":{"_id":"a-1"}}
{"title":"Elasticsearch aggregation guide","body":"Learn Elasticsearch aggregation and search performance","tags":["elasticsearch","aggregation","search"],"author_id":"author-1","category":"engineering","published_at":"2026-11-01"}
{"index":{"_id":"a-2"}}
{"title":"Elasticsearch query tuning","body":"Improve Elasticsearch query and aggregation latency","tags":["elasticsearch","query","performance"],"author_id":"author-1","category":"engineering","published_at":"2026-11-02"}
{"index":{"_id":"a-3"}}
{"title":"Kibana analytics","body":"Explore Kibana dashboards with Elasticsearch data","tags":["kibana","analytics","elasticsearch"],"author_id":"author-2","category":"analytics","published_at":"2026-11-03"}
{"index":{"_id":"a-4"}}
{"title":"Java service patterns","body":"Build a Java service with Spring and REST APIs","tags":["java","spring","backend"],"author_id":"author-3","category":"engineering","published_at":"2026-11-04"}
{"index":{"_id":"a-5"}}
{"title":"Search relevance","body":"Tune search relevance and Elasticsearch scoring","tags":["search","relevance","elasticsearch"],"author_id":"author-4","category":"analytics","published_at":"2026-11-05"}
{"index":{"_id":"a-6"}}
{"title":"Aggregation at scale","body":"Aggregation performance at scale with Elasticsearch","tags":["aggregation","performance","distributed"],"author_id":"author-5","category":"engineering","published_at":"2026-11-06"}
~~~

Với dữ liệu nhỏ này, `shard_size` có thể lớn hơn số document thực tế trên mỗi shard. Lab giúp quan sát cấu trúc response và scope; để benchmark hiệu năng hoặc thấy sample loại bớt document, cần dataset lớn hơn và nhiều shard phù hợp.

### Bước 3. Chạy significant_terms trên toàn bộ tập query match

~~~http
POST /articles-sampler-lab/_search?size=0
Content-Type: application/json

{
  "query": {
    "match": {
      "body": "elasticsearch aggregation"
    }
  },
  "aggs": {
    "tags_full": {
      "significant_terms": {
        "field": "tags",
        "size": 10
      }
    }
  }
}
~~~

Ghi lại `tags_full.doc_count`, `bg_count`, từng bucket và score. Đây là baseline trên toàn bộ tập document được query chọn.

### Bước 4. Chạy cùng query với sampler

~~~http
POST /articles-sampler-lab/_search?size=0
Content-Type: application/json

{
  "query": {
    "match": {
      "body": "elasticsearch aggregation"
    }
  },
  "aggs": {
    "relevant_sample": {
      "sampler": {
        "shard_size": 3
      },
      "aggs": {
        "tags_sample": {
          "significant_terms": {
            "field": "tags",
            "size": 10
          }
        }
      }
    }
  }
}
~~~

Quan sát:

- `relevant_sample.doc_count`: số document được sample.
- `tags_sample.buckets`: các tag nổi bật trong sample.
- Kết quả có thể khác `tags_full` vì tập foreground đã thay đổi.

Với dữ liệu nhỏ và số shard mặc định, `shard_size: 3` không đảm bảo sample toàn cluster đúng bằng 3; mỗi shard có thể đóng góp tối đa ba document.

### Bước 5. Thử diversified_sampler

~~~http
POST /articles-sampler-lab/_search?size=0
Content-Type: application/json

{
  "query": {
    "match": {
      "body": "elasticsearch aggregation"
    }
  },
  "aggs": {
    "diverse_sample": {
      "diversified_sampler": {
        "field": "author_id",
        "shard_size": 10,
        "max_docs_per_value": 1
      },
      "aggs": {
        "tags": {
          "terms": {
            "field": "tags",
            "size": 10
          }
        }
      }
    }
  }
}
~~~

Kiểm tra sample ưu tiên tối đa một document cho mỗi `author_id` trên từng shard. Nếu cùng tác giả xuất hiện trên nhiều shard, tổng sample vẫn có thể có nhiều document của tác giả đó.

### Bước 6. Thay đổi shard_size

Chạy lại sampler với các giá trị:

- `shard_size: 1`
- `shard_size: 3`
- `shard_size: 10`

So sánh `doc_count`, bucket và `took`. Trong dataset nhỏ, thời gian có thể không khác rõ; khi benchmark, hãy tăng dữ liệu đủ lớn và ghi nhận kết quả trên cùng query.

### Bước 7. Thử một query không có relevance phân biệt

~~~http
POST /articles-sampler-lab/_search?size=0
Content-Type: application/json

{
  "query": {
    "match_all": {}
  },
  "aggs": {
    "sample": {
      "sampler": {
        "shard_size": 3
      },
      "aggs": {
        "categories": {
          "terms": {
            "field": "category"
          }
        }
      }
    }
  }
}
~~~

`match_all` tạo cùng một score cơ bản cho các document. Sampler vẫn giới hạn số document được đưa vào sub-aggregation, nhưng sample không ưu tiên một nội dung cụ thể theo relevance. So sánh với query `match` ở các bước trước để thấy vai trò của scoring.

### Bước 8. Thử cấu trúc breadth_first không tương thích

Trong môi trường lab, thử đặt sampler bên dưới `terms` có `collect_mode: breadth_first`:

~~~json
{
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "collect_mode": "breadth_first"
      },
      "aggs": {
        "sample": {
          "sampler": {
            "shard_size": 10
          }
        }
      }
    }
  }
}
~~~

Quan sát lỗi và giải thích vì sao sampler cần score nhưng breadth-first collection không giữ score theo cách sampler yêu cầu. Sau đó chuyển sampler lên aggregation cấp cao nhất.

## 11. Tích hợp Java API Client

Với Elasticsearch Java API Client, sampler được biểu diễn trong aggregation tree giống cấu trúc REST. Ví dụ khung builder:

~~~java
Aggregation tagsInSample = Aggregation.of(a -> a
    .sampler(s -> s.shardSize(200))
    .aggregations("tags", Aggregation.of(tags -> tags
        .terms(t -> t
            .field("tags")
            .size(10)
        )
    ))
);

SearchRequest request = new SearchRequest.Builder()
    .index("articles-sampler-lab")
    .size(0)
    .query(q -> q.match(m -> m
        .field("body")
        .query("elasticsearch aggregation")
    ))
    .aggregations("relevant_sample", tagsInSample)
    .build();

SearchResponse<Void> response = client.search(request, Void.class);
~~~

Đây là khung builder cho Java API Client hiện đại. Import, tên accessor và overload có thể khác theo phiên bản dependency; hãy kiểm tra compiler và generated client API đang dùng.

### 11.1. Diversified sampler trong Java

Aggregation builder có thể cấu hình `field`, `shardSize` và `maxDocsPerValue`:

~~~java
Aggregation diverseSample = Aggregation.of(a -> a
    .diversifiedSampler(d -> d
        .field("author_id")
        .shardSize(200)
        .maxDocsPerValue(2)
    )
    .aggregations("tags", Aggregation.of(tags -> tags
        .terms(t -> t
            .field("tags")
            .size(10)
        )
    ))
);
~~~

Đây là ví dụ builder minh họa cho các bản Java API Client hiện đại. Đảm bảo field `author_id` có mapping phù hợp, có giá trị trên các document cần lấy mẫu và cardinality phù hợp với mục tiêu đa dạng hóa.

## 12. Spring Data Elasticsearch

Spring Data Elasticsearch có thể chạy aggregation thông qua `NativeQuery` và `ElasticsearchOperations`. Với sampler và diversified sampler, cách tiếp cận thường là tạo native aggregation tree theo API của phiên bản Spring Data đang dùng.

Ví dụ định hướng:

~~~java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.match(m -> m
        .field("body")
        .query("elasticsearch aggregation")
    ))
    .withMaxResults(0)
    .withAggregation("relevant_sample", samplerAggregation)
    .build();

SearchHits<Article> result =
    operations.search(query, Article.class);
~~~

`samplerAggregation` là aggregation được tạo bằng API aggregation tương ứng của phiên bản Spring Data/Elasticsearch client. Đây là tên biến minh họa, không phải lớp dựng sẵn.

Nếu abstraction hiện tại không biểu diễn đầy đủ sampler hoặc diversified sampler, có thể dùng Java API Client trực tiếp trong repository adapter. Cần giữ cùng query, mapping và chính sách diễn giải kết quả ở một nơi để tránh một endpoint dùng sample nhưng endpoint khác lại coi đó là số liệu chính xác toàn index.

## 13. Lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi sampler là random sample | Suy luận sai về tính đại diện | Ghi rõ sampler chọn top-score theo shard |
| Dùng sampler để tính tổng doanh thu chính xác | Metric chỉ phản ánh sample | Dùng aggregation toàn bộ hoặc summary chính xác |
| Nghĩ `shard_size` là số sample toàn cluster | Sample thực tế có thể gần shard count × shard_size | Tính theo số shard và đọc `sample.doc_count` |
| Dùng query không tạo score hữu ích | Sample không tập trung vào nội dung cần phân tích | Dùng query context phản ánh relevance |
| Tăng `shard_size` mà không benchmark | Chi phí tăng nhưng chất lượng có thể không cải thiện tương xứng | Thử nhiều mức trên workload thật |
| Dùng diversified sampler nhưng dedup kỳ vọng toàn cluster | Cùng entity có thể xuất hiện từ nhiều shard | Nhớ dedup chỉ áp dụng ở shard-level |
| Chọn field diversification có cardinality không phù hợp | Sample không đa dạng hoặc bị bóp quá mạnh | Chọn field đại diện cho entity cần cân bằng |
| Dùng `bytes_hash` mà bỏ qua collision | Có thể deduplicate nhầm | Dùng hint phù hợp và đo sai số chấp nhận được |
| Đặt sampler dưới `breadth_first` terms | Aggregation báo lỗi do thiếu score | Đặt sampler ở cấp phù hợp |
| Dùng sampler dưới global scope | Mất ngữ nghĩa relevance sample mong muốn | Thiết kế lại aggregation scope |
| Chỉ đọc bucket count mà bỏ `sample.doc_count` | Không hiểu mẫu đã được thu hẹp bao nhiêu | Đọc cả bucket cha và bucket con |
| Cộng bucket count để suy ra số document | Một document có thể thuộc nhiều bucket | Hiểu multi-value field semantics |
| Dùng sample cho KPI chính thức | Kết quả có bias và có thể thiếu đại diện | Dùng query/aggregation chính xác |
| Chỉ xem `took` mà không xem heap/bucket | Bỏ sót áp lực tài nguyên | Kết hợp profile, metrics và benchmark |

## 14. Checklist đưa sampler vào production

Trước khi triển khai:

- [ ] Use case cần tập trung vào nhóm kết quả liên quan, không cần thống kê toàn index.
- [ ] Top-level query tạo relevance score có ý nghĩa.
- [ ] `shard_size` được benchmark trên số shard và dữ liệu gần production.
- [ ] Đã xác định sample size thực tế qua `sample.doc_count`.
- [ ] Người dùng và dashboard biết kết quả là sample, không phải tổng chính xác.
- [ ] `diversified_sampler` dùng field đại diện cho entity cần cân bằng.
- [ ] Đã hiểu dedup chỉ áp dụng ở cấp shard.
- [ ] Không đặt sampler dưới terms `breadth_first`.
- [ ] Sub-aggregation có giới hạn bucket và số tầng hợp lý.
- [ ] Đã đánh giá ảnh hưởng của missing values và multi-value fields.
- [ ] Đã đo `took`, CPU, heap, GC, queue và số bucket.
- [ ] Có đường truy vấn đầy đủ riêng cho báo cáo cần số liệu chính xác.
- [ ] Đã kiểm tra hành vi sau khi thay đổi shard count hoặc routing.

## 15. Bài tập tự kiểm tra

1. Sampler aggregation chọn document theo tiêu chí nào? Vì sao nó không phải random sample?
2. `shard_size` áp dụng ở phạm vi nào? Với 8 shard và `shard_size = 200`, sample tối đa xấp xỉ bao nhiêu document?
3. `sample.doc_count` khác `terms.buckets[*].doc_count` như thế nào?
4. Vì sao `avg`, `sum` hoặc `cardinality` đặt dưới sampler không thể mặc định xem là thống kê toàn bộ?
5. Khi nào nên dùng sampler cùng `significant_terms`?
6. Một query chỉ có filter và tất cả document có score giống nhau. Sample có ý nghĩa relevance như thế nào?
7. `diversified_sampler` giải quyết vấn đề gì khi một tác giả có quá nhiều document top-score?
8. Vì sao `max_docs_per_value` không bảo đảm một giá trị chỉ xuất hiện một lần trên toàn cluster?
9. Chọn field nào để đa dạng hóa khi phân tích bài viết theo tác giả, sản phẩm theo nhà cung cấp và sự kiện theo tenant?
10. `execution_hint` có những lựa chọn nào? Rủi ro của `bytes_hash` là gì?
11. Vì sao sampler không tương thích với terms aggregation dùng `collect_mode: breadth_first`?
12. Khi cần thống kê doanh thu chính xác theo ngày, nên dùng sampler hay aggregation đầy đủ? Giải thích.
13. So sánh sampler, diversified_sampler, composite aggregation và pre-aggregation.
14. Thiết kế một benchmark để chọn `shard_size` cho endpoint khám phá chủ đề của hệ thống bài viết.

## 16. Tổng kết

`sampler` giới hạn sub-aggregation vào nhóm document có score cao trên từng shard; `diversified_sampler` bổ sung giới hạn số document cho mỗi giá trị field/script để sample bớt tập trung vào một entity. `shard_size` là giới hạn theo shard, mặc định hiện hành của sampler là 100; tổng sample toàn cluster phụ thuộc số shard và số document phù hợp.

Kết quả aggregation bên dưới sampler phản ánh **sample đã chọn**, không phải toàn bộ document khớp. Vì sample được chọn theo relevance score chứ không theo xác suất ngẫu nhiên, không được scale bucket count hoặc metric bằng một hệ số để suy ra tổng thể. `diversified_sampler` cũng chỉ deduplicate ở cấp shard; cùng một entity có thể xuất hiện từ nhiều shard.

Hãy dùng sampler cho khám phá và phân tích tập trung vào kết quả liên quan, đặc biệt khi kết hợp `significant_terms`. Với KPI, báo cáo, đối soát hoặc số liệu cần chính xác, dùng aggregation đầy đủ, composite aggregation hoặc dữ liệu tổng hợp được xây dựng trước. Kết hợp query budget, giới hạn bucket, Profile API và benchmark để giữ chi phí phân tích trong mức có thể dự đoán.

### Tài liệu tham khảo

- [Elasticsearch – Sampler aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-sampler-aggregation)
- [Elasticsearch – Diversified sampler aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-diversified-sampler-aggregation)
- [Elasticsearch – Significant terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-significantterms-aggregation)
- [Elasticsearch – Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation)
- [Elasticsearch – Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation)
- [Elasticsearch – Random sampler aggregation (Technical Preview)](https://www.elastic.co/docs/reference/aggregations/search-aggregations-random-sampler-aggregation)
- [Elasticsearch – Search profiling](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile)
- [Elasticsearch Java API Client – Aggregations](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/aggregations)
- [Spring Data Elasticsearch – NativeQuery](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)

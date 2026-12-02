# Kiểm thử điểm xếp hạng bằng dữ liệu có nhãn

Điểm relevance do Elasticsearch trả về trong trường `_score` giúp sắp xếp kết quả cho một truy vấn. Tuy nhiên, giá trị `_score` cao không tự chứng minh kết quả phù hợp với nhu cầu người tìm kiếm. Muốn biết thay đổi query, analyzer, boost hoặc ranking logic có thực sự cải thiện chất lượng, cần một tập truy vấn đại diện và các đánh giá relevance đã được gán nhãn.

Elasticsearch cung cấp Ranking Evaluation API tại endpoint `/_rank_eval`. API nhận từng truy vấn cùng danh sách document đã được đánh giá, chạy truy vấn trên index hiện tại rồi tính các chỉ số như Precision at K, Recall at K, Mean Reciprocal Rank, Discounted Cumulative Gain và Expected Reciprocal Rank.

Bài này thuộc chương **Kiểm thử** của module DATABASE_ENGINE_SEARCH_ELASTICSEARCH. Nội dung hướng dẫn xây dựng dữ liệu có nhãn, chọn metric theo mục tiêu tìm kiếm, gọi `_rank_eval`, đọc kết quả và đưa đánh giá ranking vào quy trình regression test.

## 1. Vì sao cần dữ liệu có nhãn?

Một query có thể trả về nhiều document nhưng không phải document nào cũng hữu ích. Ví dụ người dùng tìm “giày chạy bộ nữ chống nước”:

- Một sản phẩm giày chạy bộ nữ chống nước, đúng kích cỡ và còn bán là rất phù hợp.
- Một đôi giày chạy bộ nữ không chống nước chỉ phù hợp một phần.
- Một đôi giày nam hoặc một đôi dép không đáp ứng nhu cầu.
- Một bài viết về cách vệ sinh giày có thể liên quan đến từ khóa nhưng không phải sản phẩm người dùng muốn mua.

Elasticsearch tính `_score` dựa trên query, similarity và các yếu tố ranking được cấu hình. Nó không biết trực tiếp nhãn nghiệp vụ “rất phù hợp”, “phù hợp một phần” hay “không liên quan”. Những nhãn này phải đến từ đánh giá của con người hoặc một nguồn relevance đã được kiểm chứng.

Kiểm thử ranking trả lời các câu hỏi:

- Document phù hợp có xuất hiện trong top K không?
- Kết quả tốt nhất có nằm gần đầu danh sách không?
- Các document rất phù hợp có được ưu tiên hơn document chỉ liên quan một phần không?
- Thay đổi query có cải thiện nhiều nhóm truy vấn hay chỉ một vài truy vấn?
- Một cải tiến có làm giảm chất lượng tìm kiếm ở nhóm khác không?

Không nên đánh giá chỉ bằng việc query chạy thành công, response có kết quả hoặc `_score` tăng. Mục tiêu là đo chất lượng thứ tự kết quả theo nhu cầu tìm kiếm đã được xác định.

## 2. Ba thành phần của một bộ ranking evaluation

Để đánh giá chất lượng, cần ba thành phần:

| Thành phần | Nội dung | Ví dụ |
|---|---|---|
| Tập document | Index hoặc data stream chứa dữ liệu sẽ tìm kiếm | Catalog sản phẩm |
| Tập query đại diện | Những truy vấn người dùng thực sự có thể nhập | “giày chạy bộ nữ”, “BK-100”, “áo khoác chống nước” |
| Relevance judgments | Nhãn đánh giá document đối với từng query | Document A = 3, B = 2, C = 0 |

Một bộ nhãn phải gắn với **cặp query-document**, vì cùng một document có thể rất phù hợp với query này nhưng không phù hợp với query khác.

Ví dụ:

| Query | Document | Rating | Lý do |
|---|---|---:|---|
| giày chạy bộ nữ | shoe-101 | 3 | Đúng loại sản phẩm và đối tượng |
| giày chạy bộ nữ | shoe-102 | 2 | Đúng loại nhưng thiếu thuộc tính quan trọng |
| giày chạy bộ nữ | shoe-103 | 0 | Không phải giày chạy bộ |
| áo khoác chống nước | shoe-101 | 0 | Không liên quan đến áo khoác |

Elasticsearch `_rank_eval` nhận nhãn dưới dạng `_index`, `_id` và `rating`. Với data stream, `_index` trong rating phải là tên backing index chứa document.

## 3. Xây dựng tập query đại diện

Tập query kiểm thử nên phản ánh nhiều kiểu ý định tìm kiếm, không chỉ các truy vấn dễ hoặc có nhiều kết quả.

Một catalog thương mại điện tử có thể chia query thành các nhóm:

| Nhóm query | Ví dụ | Điều cần đánh giá |
|---|---|---|
| Exact identifier | `BK-100` | SKU hoặc mã sản phẩm đứng đầu |
| Từ khóa ngắn | `laptop` | Kết quả phổ biến và đa dạng |
| Nhiều thuộc tính | `laptop gaming 32gb ram` | Kết hợp nhiều điều kiện |
| Thuộc tính quan trọng | `giày chạy bộ nữ chống nước` | Ưu tiên đúng intent |
| Từ đồng nghĩa | `điện thoại` / `smartphone` | Analyzer và synonym |
| Sai chính tả | `samsng galaxy` | Fuzzy hoặc spell correction |
| Long-tail | `áo khoác nam nhẹ đi mưa` | Khả năng xử lý truy vấn ít gặp |
| Không có kết quả phù hợp | `phụ tùng cho mẫu chưa bán` | Không trả kết quả gây hiểu nhầm |
| Có filter | `laptop` + brand/category/price | Kết hợp query và filter |

Nên lấy query từ search logs đã loại bỏ thông tin nhận dạng cá nhân, dữ liệu nghiên cứu người dùng, hoặc kịch bản nghiệp vụ do nhóm sản phẩm xác định. Không chọn toàn bộ query dựa trên những từ khóa mà query mới đang tối ưu, vì bộ test như vậy dễ thiên lệch.

### Phân tầng và chọn mẫu

Chia query theo nhóm intent, ngôn ngữ, độ dài, tần suất, danh mục và mức độ khó. Sau đó chọn mẫu từ từng nhóm để tránh bộ test bị chi phối bởi một vài query phổ biến.

Có thể giữ hai tập:

- **Development set:** dùng thường xuyên để thử query, analyzer, boost và rescore.
- **Holdout test set:** giữ riêng để kiểm tra cuối trước khi release; không dùng liên tục để tinh chỉnh.

Nếu nhiều query là biến thể gần như giống nhau, hãy đặt chúng vào cùng một nhóm khi chia tập để tránh query gần trùng xuất hiện ở cả development và holdout.

## 4. Thiết kế thang nhãn relevance

Elasticsearch cho phép rating là số nguyên theo thang do nhóm tự định nghĩa. Với metric nhị phân như Precision, Recall và MRR, có thể dùng 0/1. Với DCG/NDCG và ERR, nhãn nhiều mức thể hiện mức độ phù hợp chi tiết hơn.

Một rubric ví dụ cho tìm kiếm sản phẩm:

| Rating | Nhãn | Tiêu chí |
|---:|---|---|
| 0 | Không liên quan | Sai loại sản phẩm hoặc không đáp ứng intent |
| 1 | Liên quan yếu | Có một vài từ khóa đúng nhưng thiếu nhu cầu cốt lõi |
| 2 | Phù hợp | Đúng loại và đáp ứng phần lớn yêu cầu |
| 3 | Rất phù hợp | Đáp ứng trực tiếp intent và các thuộc tính quan trọng |

Rubric phải được viết rõ, có ví dụ cho từng mức và được áp dụng nhất quán. Nếu query yêu cầu “laptop gaming 32GB RAM”, sản phẩm chỉ có 8GB RAM không nên được gán mức 3 dù tên sản phẩm có chứa “laptop gaming”.

### Không nhầm unlabeled với irrelevant

Có ba trạng thái cần phân biệt:

- Rating `0`: người đánh giá đã xem document và kết luận không liên quan.
- Rating lớn hơn `0`: document đã được đánh giá và có mức độ liên quan tương ứng.
- Không có rating: document chưa được đánh giá.

Document chưa có nhãn không tự động có nghĩa là irrelevant. Nếu đánh đồng hai trạng thái này, metric có thể bị đánh giá thấp hoặc sai lệch do thiếu dữ liệu đánh giá.

### Quy trình gán nhãn

1. Tạo candidate pool từ nhiều phiên bản query hoặc nhiều hệ thống retrieval.
2. Hợp nhất document ứng viên, loại trùng theo index và ID.
3. Xáo trộn thứ tự document trước khi giao cho người đánh giá.
4. Ẩn thông tin về hệ thống hoặc phiên bản query đã lấy document.
5. Đánh giá theo rubric dựa trên intent của query.
6. Gửi các trường hợp khó hoặc bất đồng cho người đánh giá thứ hai.
7. Lưu nhãn, người đánh giá, phiên bản rubric và thời điểm đánh giá.

Nếu chỉ gán nhãn các document mà một query hiện tại trả về, bộ qrels sẽ thiên về hệ thống hiện tại. Candidate pooling từ baseline và candidate giúp tăng độ phủ, nhưng vẫn cần theo dõi document chưa được đánh giá trong các lần chạy sau.

## 5. Lưu trữ relevance judgments

Nên quản lý nhãn trong một tập dữ liệu độc lập, có version và có thể tái tạo. Một bảng qrels đơn giản có thể gồm:

| query_id | query_text | index_name | doc_id | rating | rubric_version |
|---|---|---|---|---:|---|
| q-001 | giày chạy bộ nữ | products | shoe-101 | 3 | v1 |
| q-001 | giày chạy bộ nữ | products | shoe-102 | 2 | v1 |
| q-001 | giày chạy bộ nữ | products | shoe-103 | 0 | v1 |
| q-002 | laptop gaming 32gb ram | products | laptop-201 | 3 | v1 |
| q-002 | laptop gaming 32gb ram | products | laptop-202 | 1 | v1 |

Không lưu chỉ `doc_id` nếu nhiều index có thể dùng ID trùng nhau. Cặp index và ID xác định document được đánh giá.

Khi document bị xóa, reindex hoặc thay đổi ID, cần cập nhật qrels hoặc có cơ chế mapping ID cũ sang ID mới. Một bộ nhãn trỏ đến document không còn tồn tại có thể làm đánh giá thất bại hoặc không phản ánh tập dữ liệu thực tế.

Dữ liệu qrels nên được version hóa cùng với:

- Tập query và query intent.
- Rubric và định nghĩa rating.
- Index snapshot hoặc data version.
- Phiên bản analyzer, synonym và mapping liên quan.
- Phiên bản query template hoặc ứng dụng tạo query.
- Ngày gán nhãn và thông tin kiểm soát chất lượng.


## 6. Chọn metric phù hợp với mục tiêu

Không có một metric duy nhất phản ánh mọi kiểu tìm kiếm. Chọn metric theo cách người dùng sử dụng kết quả:

| Metric | Đo lường | Phù hợp khi |
|---|---|---|
| Precision@K | Tỷ lệ kết quả liên quan trong top K | Người dùng muốn danh sách ngắn, ít kết quả sai |
| Recall@K | Tỷ lệ document liên quan được tìm thấy trong top K | Cần tìm đủ tài liệu hoặc sản phẩm liên quan |
| MRR | Vị trí của kết quả liên quan đầu tiên | Người dùng thường chọn kết quả đầu tiên đáp ứng nhu cầu |
| DCG/NDCG | Mức độ liên quan có xét vị trí và rating nhiều mức | Cần ưu tiên document rất phù hợp ở đầu danh sách |
| ERR | Mô hình người dùng xem lần lượt và dừng khi tìm được kết quả thỏa mãn | Truy vấn điều hướng hoặc câu hỏi thường có một kết quả tốt nhất |

### Precision at K

Precision@K đo tỷ lệ document liên quan trong K kết quả đầu:

`P@K = số document liên quan trong top K / K`

Ví dụ top 5 có 3 document được đánh giá liên quan theo ngưỡng đã chọn, Precision@5 là 0,6. Metric này dễ giải thích nhưng không phân biệt document liên quan ở vị trí 1 hay vị trí 5.

Trong Elasticsearch, cấu hình relevant_rating_threshold xác định mức rating tối thiểu để document được tính là relevant. Mặc định là 1. Với Precision, ignore_unlabeled điều khiển document chưa có nhãn: false (mặc định) xem chúng là không liên quan; true loại chúng khỏi cả tử số và mẫu số.

Với các metric Precision, Recall và MRR, k mặc định là 10 và relevant_rating_threshold mặc định là 1. Nên khai báo tường minh cả hai trong bộ test để kết quả không phụ thuộc vào giá trị mặc định khi người đọc hoặc phiên bản API thay đổi.

### Recall at K

Recall@K đo phần document liên quan đã tìm thấy trong top K so với tổng document liên quan được gán nhãn cho query:

`Recall@K = số document liên quan trong top K / tổng document liên quan đã được đánh giá`

Nếu qrels có 8 document liên quan và top 10 tìm được 5 document, Recall@10 là 0,625. Recall phụ thuộc mạnh vào độ đầy đủ của tập judgments. Nếu nhiều document liên quan chưa được gán nhãn, mẫu số sẽ thiếu và kết quả không đại diện cho toàn bộ corpus.

### Mean Reciprocal Rank

MRR đo vị trí của kết quả relevant đầu tiên cho mỗi query:

`RR = 1 / rank của kết quả relevant đầu tiên`

`MRR = trung bình RR trên toàn bộ query`

Nếu kết quả relevant đầu tiên ở vị trí 1, reciprocal rank bằng 1; ở vị trí 4 thì bằng 0,25. Nếu không có kết quả relevant trong phạm vi K, query đóng góp 0. MRR phù hợp với query có một câu trả lời hoặc một sản phẩm chính mà người dùng muốn tìm nhanh.

### DCG và NDCG

DCG xét cả mức rating và vị trí của document. Document rating cao ở vị trí đầu đóng góp nhiều hơn document cùng rating nằm sâu phía dưới. Khi bật normalize: true, Elasticsearch tính Normalized Discounted Cumulative Gain (NDCG), chuẩn hóa theo thứ tự lý tưởng để kết quả nằm trong thang dễ so sánh.

Dùng NDCG khi nhãn có nhiều mức như 0–3 và thứ tự giữa “rất phù hợp”, “phù hợp” và “liên quan yếu” có ý nghĩa. Đây thường là metric chính tốt cho tìm kiếm sản phẩm hoặc nội dung có nhiều mức độ phù hợp.

### Expected Reciprocal Rank

ERR mô hình hóa hành vi người dùng xem kết quả từ trên xuống và có xu hướng dừng khi gặp document thỏa mãn nhu cầu. Metric dùng thang relevance nhiều mức; tham số maximum_relevance phải bằng rating cao nhất được dùng trong judgments.

ERR phù hợp với truy vấn điều hướng hoặc truy vấn mà người dùng thường muốn một kết quả tốt nhất. Với truy vấn khảo sát cần nhiều tài liệu liên quan, nên xem thêm NDCG, Recall hoặc Precision.

### Chọn metric chính và metric bảo vệ

Ví dụ cho catalog sản phẩm:

- Metric chính: NDCG@10 vì cần xếp sản phẩm rất phù hợp lên đầu.
- Metric bảo vệ: Recall@50 để không làm mất các sản phẩm có khả năng phù hợp.
- Metric trải nghiệm đầu danh sách: MRR@10 cho truy vấn SKU hoặc tên sản phẩm cụ thể.
- Metric chất lượng danh sách ngắn: Precision@5 cho trang kết quả chỉ hiển thị 5 sản phẩm đầu.

Không chọn metric chỉ vì nó tăng dễ dàng. Ghi rõ lý do metric phản ánh mục tiêu người dùng và xem các metric phụ để phát hiện đánh đổi.

## 7. Gọi Elasticsearch Ranking Evaluation API

Ranking Evaluation API dùng endpoint POST /{index}/_rank_eval hoặc POST /_rank_eval. API yêu cầu quyền index read trên dữ liệu được truy vấn.

Mỗi phần tử trong requests gồm:

- id: định danh query để tìm kết quả trong response.
- request: Search API request, tối thiểu có Query DSL.
- ratings: các judgments cho query đó, mỗi judgment có _index, _id, rating.

Phần metric khai báo metric cần tính. Ví dụ dưới đây đo Precision@5 cho hai truy vấn:

~~~http
POST /products/_rank_eval
{
  "requests": [
    {
      "id": "q-001-running-shoes",
      "request": {
        "query": {
          "bool": {
            "must": [
              {
                "match": {
                  "name": "giày chạy bộ"
                }
              }
            ],
            "filter": [
              {
                "term": {
                  "gender": "women"
                }
              }
            ]
          }
        }
      },
      "ratings": [
        {
          "_index": "products",
          "_id": "shoe-101",
          "rating": 3
        },
        {
          "_index": "products",
          "_id": "shoe-102",
          "rating": 2
        },
        {
          "_index": "products",
          "_id": "shoe-103",
          "rating": 0
        }
      ]
    },
    {
      "id": "q-002-laptop",
      "request": {
        "query": {
          "match": {
            "name": "laptop gaming"
          }
        }
      },
      "ratings": [
        {
          "_index": "products",
          "_id": "laptop-201",
          "rating": 3
        },
        {
          "_index": "products",
          "_id": "laptop-202",
          "rating": 1
        }
      ]
    }
  ],
  "metric": {
    "precision": {
      "k": 5,
      "relevant_rating_threshold": 2,
      "ignore_unlabeled": false
    }
  }
}
~~~

Trong ví dụ này, rating từ 2 trở lên được xem là relevant. Rating 0 vẫn là một judgment có chủ đích. Document không xuất hiện trong danh sách ratings là chưa được đánh giá.

k xác định số kết quả tối đa dùng để tính metric và thay thế giá trị size thông thường của request. Vì vậy, không cần đặt size riêng trong từng query khi đã dùng k.

Nếu đánh giá data stream, trường _index trong từng rating phải chỉ ra backing index thực sự của document. Nếu document được di chuyển sang backing index mới hoặc được reindex với ID mới, qrels phải được cập nhật tương ứng.

### Dùng NDCG@10

Để đánh giá thứ tự theo nhãn nhiều mức, dùng DCG với normalize bật:

~~~http
POST /products/_rank_eval
{
  "requests": [
    {
      "id": "q-001-running-shoes",
      "request": {
        "query": {
          "match": {
            "name": "giày chạy bộ nữ"
          }
        }
      },
      "ratings": [
        { "_index": "products", "_id": "shoe-101", "rating": 3 },
        { "_index": "products", "_id": "shoe-102", "rating": 2 },
        { "_index": "products", "_id": "shoe-103", "rating": 0 }
      ]
    }
  ],
  "metric": {
    "dcg": {
      "k": 10,
      "normalize": true
    }
  }
}
~~~

Trong _rank_eval, dcg.normalize: true là cách yêu cầu tính NDCG. Đảm bảo thang rating được dùng nhất quán giữa các query và có cùng ý nghĩa nghiệp vụ.

### Dùng MRR hoặc ERR

MRR dùng ngưỡng rating để quyết định document nào được xem là relevant:

~~~json
{
  "metric": {
    "mean_reciprocal_rank": {
      "k": 10,
      "relevant_rating_threshold": 2
    }
  }
}
~~~

ERR yêu cầu khai báo rating tối đa:

~~~json
{
  "metric": {
    "expected_reciprocal_rank": {
      "k": 10,
      "maximum_relevance": 3
    }
  }
}
~~~

Trong các request trên, giữ nguyên requests và ratings; thay phần metric để chạy từng phép đo. Việc lưu kết quả theo tên metric giúp so sánh giữa các lần chạy mà không nhầm cấu hình.

## 8. Dùng query template cho bộ test lớn

Nếu nhiều query dùng cùng một cấu trúc, có thể khai báo template rồi truyền tham số cho từng request. Điều này tránh lặp lại Query DSL và giúp bộ test phản ánh đúng query template của ứng dụng.

~~~http
POST /products/_rank_eval
{
  "templates": [
    {
      "id": "product-name-match",
      "template": {
        "inline": {
          "query": {
            "match": {
              "name": {
                "query": "{{search_text}}"
              }
            }
          }
        }
      }
    }
  ],
  "requests": [
    {
      "id": "q-running",
      "template_id": "product-name-match",
      "params": {
        "search_text": "giày chạy bộ nữ"
      },
      "ratings": [
        { "_index": "products", "_id": "shoe-101", "rating": 3 },
        { "_index": "products", "_id": "shoe-102", "rating": 2 }
      ]
    },
    {
      "id": "q-laptop",
      "template_id": "product-name-match",
      "params": {
        "search_text": "laptop gaming"
      },
      "ratings": [
        { "_index": "products", "_id": "laptop-201", "rating": 3 },
        { "_index": "products", "_id": "laptop-202", "rating": 1 }
      ]
    }
  ],
  "metric": {
    "dcg": {
      "k": 10,
      "normalize": true
    }
  }
}
~~~

Template có thể được khai báo inline hoặc tham chiếu stored search template. Hãy kiểm thử template giống cách ứng dụng thực sự tạo query; nếu production có filter, function score, rescore hoặc synonym, bộ evaluation phải phản ánh các thành phần đó.

## 9. Đọc response của _rank_eval

Response có metric score tổng thể, chi tiết theo từng query và thông tin lỗi nếu có. Các trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| metric_score | Điểm metric tổng thể của evaluation hoặc phần đóng góp theo query |
| details | Kết quả theo từng query, khóa bằng request ID |
| took | Thời gian chạy search request cho query, tính bằng millisecond |
| hits | Danh sách kết quả được trả về, kèm rating nếu đã có judgment |
| unrated_docs | Document xuất hiện trong kết quả nhưng chưa có rating |
| metric_details | Số liệu bổ sung tùy metric, ví dụ số relevant docs đã retrieve |
| failures | Lỗi xảy ra khi thực thi một hoặc nhiều query |

Ví dụ response rút gọn:

~~~json
{
  "metric_score": 0.72,
  "details": {
    "q-001-running-shoes": {
      "metric_score": 0.8,
      "took": 12,
      "hits": [
        {
          "hit": {
            "_index": "products",
            "_id": "shoe-101",
            "_score": 8.12
          },
          "rating": 3
        },
        {
          "hit": {
            "_index": "products",
            "_id": "shoe-103",
            "_score": 6.35
          },
          "rating": 0
        }
      ],
      "unrated_docs": [
        {
          "_index": "products",
          "_id": "shoe-109"
        }
      ],
      "metric_details": {
        "precision": {
          "relevant_docs_retrieved": 1,
          "docs_retrieved": 3
        }
      }
    }
  },
  "failures": {}
}
~~~

Các số trong ví dụ chỉ minh họa cấu trúc response. Khi đọc kết quả thực tế:

1. Xem metric_score tổng thể để biết xu hướng chung.
2. Xem details để tìm query nào tăng hoặc giảm mạnh.
3. Xem hits để hiểu document nào đang chiếm vị trí đầu.
4. Xem unrated_docs để bổ sung judgments còn thiếu.
5. Xem failures để phân biệt query lỗi với query có ranking kém.
6. Xem took như thông tin thời gian thực thi search trong lần đánh giá, không thay thế benchmark hiệu năng tải lớn.

_score trong từng hit là điểm relevance nội bộ của query. metric_score là kết quả đánh giá ranking dựa trên judgments. Hai giá trị có ý nghĩa khác nhau và không thể so sánh trực tiếp.


## 10. So sánh baseline và candidate

Để biết một thay đổi ranking có cải thiện hay không, cần chạy cùng một bộ query và qrels trên hai phiên bản query:

- **Baseline:** query đang được sử dụng.
- **Candidate:** query mới có thay đổi analyzer, boost, function score, rescore hoặc filter.

Mỗi lần đánh giá phải giữ cùng index snapshot, cùng tập query, cùng ratings, cùng metric và cùng K. Nếu dữ liệu index thay đổi giữa hai lần chạy, kết quả có thể thay đổi do catalog chứ không phải do query.

Quy trình:

1. Ghi lại query DSL của baseline.
2. Ghi lại query DSL của candidate.
3. Gửi cùng requests và ratings tới _rank_eval với metric đã chọn.
4. Lưu metric tổng thể và metric theo từng query.
5. Tính chênh lệch candidate trừ baseline.
6. Xem query nào cải thiện, query nào giảm và nhóm intent nào bị ảnh hưởng.
7. Chỉ chấp nhận thay đổi khi metric chính tăng và các metric bảo vệ không giảm quá giới hạn đã định.

Có thể chạy hai request _rank_eval riêng biệt, một cho baseline và một cho candidate. Nếu ứng dụng dùng stored search template, mỗi lần chạy cần tham chiếu đúng template version tương ứng.

### Bảng so sánh ví dụ

| Query group | Baseline NDCG@10 | Candidate NDCG@10 | Chênh lệch |
|---|---:|---:|---:|
| Exact identifier | 0,98 | 0,99 | +0,01 |
| Từ khóa ngắn | 0,72 | 0,76 | +0,04 |
| Nhiều thuộc tính | 0,68 | 0,73 | +0,05 |
| Long-tail | 0,61 | 0,57 | -0,04 |
| Không có kết quả phù hợp | 0,90 | 0,90 | 0,00 |

Candidate tăng điểm ở nhiều nhóm nhưng giảm ở long-tail. Không nên chỉ nhìn điểm tổng thể rồi release; cần xác định vì sao query nhiều thuộc tính cải thiện nhưng long-tail giảm. Có thể candidate boost quá mạnh các token phổ biến hoặc synonym làm tăng false positive.

### Đánh giá theo từng query và cohort

Response details cung cấp điểm cho từng query. Có thể xuất dữ liệu này rồi nhóm theo intent, category, ngôn ngữ hoặc tần suất để phân tích ngoài Elasticsearch.

Nên theo dõi:

- Điểm trung bình theo từng cohort.
- Số query tăng/giảm.
- Query có mức giảm lớn nhất.
- Tỷ lệ query không có kết quả relevant trong top K.
- Tỷ lệ query có nhiều document chưa được đánh giá.
- Thời gian chạy query nếu có yêu cầu về latency.

Không để một vài query có lượng kết quả lớn che khuất vấn đề ở nhóm truy vấn hiếm nhưng quan trọng.

## 11. Kiểm soát độ phủ và chất lượng nhãn

Một metric chỉ đáng tin khi bộ judgments đủ tốt. Cần kiểm soát cả độ phủ document và độ nhất quán giữa người đánh giá.

### Theo dõi unrated_docs

unrated_docs cho biết những document đã xuất hiện trong kết quả tìm kiếm nhưng chưa có rating. Đây là nguồn để bổ sung judgments cho bộ test.

Với Precision, ignore_unlabeled: false xem document chưa được đánh giá là không relevant. Điều này phù hợp khi qrels đã được gán nhãn đầy đủ trong candidate pool. Nếu coverage còn thấp, metric có thể phạt nhầm những document tốt nhưng chưa được xem.

Khi đặt ignore_unlabeled: true, các document chưa có nhãn bị loại khỏi phép tính Precision. Điều này giảm ảnh hưởng của thiếu nhãn nhưng cũng có thể làm Precision trông cao hơn nếu chỉ một phần nhỏ kết quả được đánh giá. Không dùng tùy chọn này để che qrels thiếu.

### Coverage cần đo

Có thể theo dõi các chỉ số nội bộ:

- Judgment coverage: tỷ lệ kết quả trong top K đã có nhãn.
- Query coverage: tỷ lệ query có đủ judgments.
- Relevant pool size: số document được đánh giá relevant cho mỗi query.
- Zero-relevant queries: query không có document relevant trong qrels.
- Assessor disagreement: tỷ lệ cặp đánh giá có bất đồng.
- Stale judgment count: số judgment trỏ đến document đã đổi hoặc không còn tồn tại.

Các tỷ lệ này là kiểm soát chất lượng bộ dữ liệu do nhóm xây dựng; chúng không phải tất cả đều được _rank_eval trả về như một metric chuẩn.

### Đánh giá độ nhất quán

Với query quan trọng, có thể cho hai người đánh giá độc lập cùng một tập document. Nếu bất đồng lớn, cần làm rõ rubric, bổ sung ví dụ hoặc đưa trường hợp khó cho người đánh giá có kinh nghiệm.

Với nhãn phân loại, có thể dùng Cohen's kappa; với thang relevance có thứ tự, weighted kappa phản ánh mức độ bất đồng theo khoảng cách giữa các mức. Không nên coi một chỉ số agreement là bằng chứng duy nhất rằng nhãn đúng; cần kiểm tra các trường hợp bất đồng thực tế.

## 12. Tạo regression gate cho ranking

Có thể tích hợp _rank_eval vào pipeline kiểm thử sau khi query template hoặc cấu hình relevance thay đổi.

Một regression gate điển hình:

~~~mermaid
flowchart TD
    A["Thay đổi query / analyzer / boost"] --> B["Chọn index snapshot cố định"]
    B --> C["Nạp query set và qrels"]
    C --> D["Chạy _rank_eval cho baseline"]
    C --> E["Chạy _rank_eval cho candidate"]
    D --> F["So sánh metric tổng thể"]
    E --> F
    F --> G{"Metric chính đạt ngưỡng?"}
    G -->|"Không"| H["Fail pipeline và xem query giảm"]
    G -->|"Có"| I{"Metric bảo vệ không regression?"}
    I -->|"Không"| H
    I -->|"Có"| J["Lưu report và cho phép bước tiếp theo"]
~~~

Ví dụ chính sách release:

- NDCG@10 tổng thể không được giảm so với baseline.
- Recall@50 không giảm quá ngưỡng đã thống nhất.
- Không có cohort quan trọng nào giảm vượt mức cảnh báo.
- Tỷ lệ query có zero relevant result không tăng.
- Không có lỗi query trong trường failures.
- Coverage của judgments đạt mức tối thiểu.

Ngưỡng cụ thể phụ thuộc sản phẩm và độ biến động của bộ query. Ví dụ có thể yêu cầu NDCG@10 không giảm quá 0,01, nhưng đây chỉ là ngưỡng minh họa; cần hiệu chỉnh bằng dữ liệu lịch sử và mức khác biệt có ý nghĩa với người dùng.

### Dùng paired comparison

Baseline và candidate phải được đánh giá trên cùng query IDs. Có thể tính chênh lệch theo từng query rồi dùng paired bootstrap trên tập query để ước lượng khoảng tin cậy của mức cải thiện.

Không bootstrap từng cặp document như thể chúng độc lập nếu nhiều document thuộc cùng một query. Đơn vị lấy mẫu nên là query hoặc nhóm query độc lập theo thiết kế dữ liệu. Nếu query có nhiều biến thể gần trùng, cân nhắc lấy mẫu theo nhóm để không đánh giá quá cao độ chắc chắn.

## 13. Kết hợp offline evaluation và online measurement

Offline ranking evaluation có thể chạy nhanh, lặp lại và không ảnh hưởng người dùng. Nhưng nó chỉ đo chất lượng trên tập query và judgments đã thu thập.

Online measurement quan sát hành vi thực tế như:

- Click-through rate (CTR).
- Add-to-cart hoặc conversion rate.
- Reformulation rate: người dùng phải sửa query bao nhiêu lần.
- Search abandonment: người dùng rời trang tìm kiếm mà không tương tác.
- Time to successful result: thời gian đến khi người dùng tìm được kết quả phù hợp.

Click không phải nhãn relevance hoàn hảo. Vị trí hiển thị, ảnh sản phẩm, giá, khuyến mãi và thiết kế giao diện cũng ảnh hưởng đến click. Vì vậy, nên kết hợp offline judgments với A/B test hoặc interleaving khi có thể, thay vì thay thế một loại đánh giá bằng loại còn lại.

Không dùng click log thô làm qrels mà không xử lý position bias và exposure bias. Một document không được click có thể vì người dùng chưa nhìn thấy nó, không phải vì document không liên quan.

## 14. Những giới hạn cần hiểu khi đọc điểm

- **Qrels không đầy đủ:** document chưa gán nhãn có thể là relevant; cần theo dõi unrated_docs và coverage.
- **Query set không đại diện:** metric cao trên query phổ biến không bảo đảm tốt cho long-tail hoặc query ngôn ngữ khác.
- **Nhãn có chủ quan:** rubric mơ hồ làm giảm khả năng lặp lại kết quả giữa các assessor.
- **Index thay đổi:** document, giá, trạng thái còn hàng hoặc mapping thay đổi làm kết quả không còn so sánh trực tiếp.
- **Metric không phản ánh toàn bộ trải nghiệm:** NDCG cao không bảo đảm latency, giá trị kinh doanh hoặc sự hài lòng đều tăng.
- **Overfitting:** tinh chỉnh quá nhiều lần trên cùng holdout làm bộ test dần trở thành tập huấn luyện.
- **Metric tổng che mất cohort:** điểm chung tăng vẫn có thể đi kèm một nhóm query quan trọng bị giảm.
- **Score không phải xác suất:** _score cao hơn không có nghĩa xác suất document phù hợp cao hơn theo cùng tỷ lệ.

_rank_eval đánh giá chất lượng thứ tự kết quả theo judgments; nó không tự huấn luyện mô hình ranking, không tự tạo nhãn và không chứng minh nhân quả cho thay đổi sản phẩm.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| failures có query lỗi | Query DSL sai, index thiếu hoặc field không tồn tại | Đọc lỗi theo request ID và chạy riêng query bằng Search API |
| Không có hit dù qrels có rating | Query filter quá chặt hoặc dữ liệu không nằm trong index đích | Kiểm tra index, alias, filter và document ID |
| unrated_docs nhiều | Candidate pool chưa đủ nhãn | Bổ sung judgments, mở rộng pool từ nhiều query variant |
| Precision thấp nhưng NDCG khá | Nhiều kết quả liên quan yếu hoặc ngưỡng relevant cao | Kiểm tra rubric, threshold và mục tiêu metric |
| Recall thấp | Query không tìm đủ relevant docs hoặc qrels có nhiều relevant docs ngoài top K | Kiểm tra retrieval, tăng K để chẩn đoán và xem query expansion |
| MRR thấp | Document relevant đầu tiên nằm sâu hoặc không xuất hiện | Xem thứ hạng hit đầu tiên, boost và exact match |
| NDCG giảm sau thay đổi | Document rating cao bị đẩy xuống dưới | So sánh hits theo query và cohort |
| Metric dao động giữa các lần chạy | Index hoặc qrels thay đổi | Cố định snapshot và version dữ liệu |
| Kết quả sai khi dùng data stream | Rating trỏ tới tên stream thay vì backing index | Lấy đúng _index của document backing index |
| Metric tổng thể cao nhưng người dùng phàn nàn | Query set hoặc rubric không phản ánh nhu cầu thực tế | Bổ sung query logs, review intent và đo online |

## 16. Quy trình triển khai từ đầu đến cuối

1. Xác định mục tiêu người dùng và các nhóm query quan trọng.
2. Thu thập query đại diện, loại bỏ thông tin cá nhân và chia development/holdout.
3. Tạo candidate pool từ baseline và các phương án retrieval khác nhau.
4. Viết rubric rating 0–3 hoặc thang phù hợp, huấn luyện assessor.
5. Gán nhãn theo từng cặp query-document và xử lý bất đồng.
6. Lưu qrels cùng query ID, index, document ID và version dữ liệu.
7. Chọn metric chính, metric phụ và ngưỡng relevance.
8. Gọi _rank_eval cho baseline và candidate trên cùng index snapshot.
9. Đọc metric_score, details, hits, unrated_docs và failures.
10. Phân tích theo query/cohort, kiểm tra coverage và query regression.
11. Chạy regression gate trong CI.
12. Sau release, dùng A/B test và search analytics để xác nhận kết quả với người dùng.

## 17. Checklist kiểm thử ranking

- [ ] Tập query đại diện cho intent, ngôn ngữ và độ dài truy vấn thực tế.
- [ ] Có development set và holdout set riêng.
- [ ] Mỗi judgment gắn với đúng query ID, index và document ID.
- [ ] Rubric relevance có định nghĩa rõ cho từng mức.
- [ ] Phân biệt rating 0 với document chưa được đánh giá.
- [ ] Candidate pool đến từ nhiều phương án retrieval để giảm bias.
- [ ] Có kiểm tra bất đồng giữa assessor cho query quan trọng.
- [ ] Qrels được version hóa cùng index snapshot và query template.
- [ ] Chọn Precision, Recall, MRR, NDCG hoặc ERR theo mục tiêu.
- [ ] Dùng relevant_rating_threshold nhất quán.
- [ ] Hiểu tác động của ignore_unlabeled khi tính Precision.
- [ ] Kiểm tra unrated_docs và failures sau mỗi lần chạy.
- [ ] So sánh baseline/candidate trên cùng query set và cùng dữ liệu.
- [ ] Xem điểm theo từng query và cohort, không chỉ metric tổng.
- [ ] Có metric bảo vệ và regression threshold.
- [ ] Không tinh chỉnh liên tục trên holdout.
- [ ] Kết hợp offline evaluation với online measurement.
- [ ] Không xem _score là metric chất lượng ranking hoặc xác suất relevance.

## Tài liệu tham khảo

- [Elastic: Ranking evaluation](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-rank-eval)
- [Elastic API: Evaluate ranked search results](https://www.elastic.co/docs/api/elasticsearch/operation/operation-rank-eval)
- [Elastic API: Evaluate ranked search results for Elasticsearch 8.x](https://www.elastic.co/docs/api/elasticsearch/v8/operation/operation-rank-eval)
- [Elastic: Search templates](https://www.elastic.co/docs/solutions/search/search-templates)
- [Elastic: Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search)


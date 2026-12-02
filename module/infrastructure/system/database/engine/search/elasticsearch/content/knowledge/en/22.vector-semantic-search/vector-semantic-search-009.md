# Reciprocal Rank Fusion và kiểm tra điều kiện phiên bản hoặc giấy phép

## 1. Bài toán hợp nhất nhiều cách tìm kiếm

Một ứng dụng tìm kiếm sản phẩm thường có hai nguồn kết quả:

- Tìm kiếm từ khóa dùng BM25, phù hợp với tên sản phẩm, mã hàng và cụm từ người dùng nhập.
- Tìm kiếm vector dùng embedding, phù hợp với truy vấn diễn đạt tự nhiên hoặc nội dung có ý nghĩa gần nhau dù không trùng từ.

Hai cách tìm kiếm có thể trả về những document khác nhau và sử dụng thang điểm khác nhau. BM25 có thể cho điểm 12.7, trong khi cosine similarity có thể nằm trong khoảng 0 đến 1. Cộng trực tiếp hai điểm này không tạo ra thứ hạng đáng tin cậy vì chúng không cùng thang đo.

**Reciprocal Rank Fusion (RRF)** giải quyết việc hợp nhất bằng vị trí xếp hạng của document trong từng danh sách. RRF không cần so sánh trực tiếp điểm BM25 với điểm vector. Elasticsearch cung cấp RRF retriever để chạy nhiều retriever con rồi hợp nhất kết quả trong một request tìm kiếm.

Bài học thuộc chương **Vector và ngữ nghĩa** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục và tìm kiếm toàn văn trên document, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch. Bài này tập trung vào RRF và hai điều kiện cần xác minh trước khi dùng: phiên bản Elasticsearch và quyền sử dụng tính năng theo license/subscription.

Sau bài học, bạn có thể giải thích công thức RRF, viết hybrid query kết hợp BM25 với kNN, điều chỉnh `rank_constant` và `rank_window_size`, kiểm tra phiên bản/giấy phép, và xử lý trường hợp cluster chưa đủ điều kiện.

## 2. RRF là gì?

RRF là thuật toán xếp hạng hợp nhất nhiều danh sách kết quả. Mỗi retriever con tạo ra một danh sách document đã được sắp xếp theo cách đánh giá riêng. RRF lấy thứ hạng của document trong mỗi danh sách và cộng phần đóng góp tương ứng.

Ví dụ:

- Retriever A là lexical search, xếp hạng theo BM25.
- Retriever B là vector search, xếp hạng theo độ tương tự embedding.
- Document xuất hiện cao trong cả hai danh sách sẽ nhận đóng góp từ cả hai nguồn.
- Document chỉ xuất hiện trong một danh sách vẫn có thể được trả về, nhưng chỉ nhận đóng góp từ danh sách đó.

RRF phù hợp khi các retriever có chỉ số relevance khác nhau hoặc không dễ chuẩn hóa về cùng một thang điểm. Nó thường được dùng cho hybrid search, ví dụ kết hợp full-text search với dense kNN hoặc sparse semantic retrieval.

RRF không tạo embedding, không thay thế BM25 và cũng không thay đổi cách từng retriever tìm candidate. Nó thực hiện bước hợp nhất thứ hạng sau khi các retriever con tạo kết quả.

## 3. Công thức RRF

Với document `d`, điểm RRF được tính bằng tổng nghịch đảo của hằng số xếp hạng cộng với vị trí của document trong từng danh sách:

```text
RRF(d) = sum over retrievers r of 1 / (k + rank_r(d))
```

Trong đó:

- `d`: document đang được tính điểm.
- `r`: một retriever con.
- `rank_r(d)`: vị trí của document trong danh sách do retriever `r` trả về, bắt đầu từ 1.
- `k`: `rank_constant`, hằng số điều chỉnh mức ảnh hưởng của thứ hạng.

Nếu document không xuất hiện trong danh sách của một retriever, retriever đó không đóng góp điểm cho document.

### 3.1. Ví dụ tính điểm

Giả sử hai retriever trả về các thứ hạng:

| Document | BM25 rank | Vector rank |
|---|---:|---:|
| A | 1 | Không xuất hiện |
| B | 2 | 1 |
| C | 3 | 2 |
| D | Không xuất hiện | 3 |

Chọn `rank_constant = 60`:

| Document | Phép tính | Điểm RRF xấp xỉ |
|---|---|---:|
| A | 1 / (60 + 1) | 0.01639 |
| B | 1 / (60 + 2) + 1 / (60 + 1) | 0.03252 |
| C | 1 / (60 + 3) + 1 / (60 + 2) | 0.03200 |
| D | 1 / (60 + 3) | 0.01587 |

Thứ hạng hợp nhất là B, C, A, D. Document B đứng thứ hai ở BM25 và đứng đầu ở vector search nên nhận đóng góp từ cả hai danh sách.

Điểm RRF là điểm của bước hợp nhất. Không nên diễn giải nó như BM25 score hoặc cosine similarity, và không nên so sánh trực tiếp nó với điểm từ một truy vấn độc lập.

## 4. Retriever trong Elasticsearch

Retriever là abstraction mô tả cách lấy tập document đầu bảng trong Search API. Retriever có thể được lồng vào nhau để tạo pipeline truy xuất nhiều giai đoạn.

Các loại thường dùng trong hybrid search:

| Retriever | Vai trò |
|---|---|
| `standard` | Chạy Query DSL thông thường, ví dụ `match`, `multi_match`, `bool`. |
| `knn` | Trả về document gần vector truy vấn. |
| `rrf` | Hợp nhất thứ hạng từ hai hoặc nhiều retriever con. |

RRF retriever cần tối thiểu hai retriever con. Các retriever con chạy độc lập để tạo candidate list; sau đó RRF hợp nhất thứ hạng và trả danh sách cuối cùng.

Với RRF retriever, cấu trúc request dùng thuộc tính `retriever`. Không đặt đồng thời `query` hoặc `knn` ở cấp cao nhất như một search request thông thường; hãy khai báo các truy vấn con bên trong cây retriever.

## 5. Điều kiện phiên bản: từ preview đến GA

Cần phân biệt thời điểm xuất hiện của retriever API với thời điểm tính năng đạt trạng thái General Availability (GA).

| Phiên bản Elasticsearch | Mốc của retriever API | Cách áp dụng |
|---|---|---|
| Trước 8.14.0 | Chưa có retriever abstraction theo cú pháp mới | Không dùng `retriever.rrf` theo bài này. |
| 8.14.0 | Retriever abstraction được giới thiệu | Có thể gặp trạng thái preview; kiểm tra release note và chính sách preview của phiên bản cụ thể. |
| 8.15.x | Retriever tiếp tục ở giai đoạn trước GA | Không coi là mốc GA cho production. |
| 8.16.0 trở lên | Retriever abstraction đạt GA | Đây là mốc nền tảng nên chọn cho triển khai production theo API retriever. |
| 9.2.0 trở lên | Tài liệu hiện hành đánh dấu hỗ trợ weight cho retriever con trong RRF là GA | Chỉ dùng cú pháp weighted RRF nếu cluster thực sự hỗ trợ phiên bản này. |

Các mốc trên nói về retriever API và cú pháp tương ứng. Chúng không tự xác nhận rằng một license bất kỳ được phép dùng hybrid ranking bằng RRF.

Từ 8.16.0, cách RRF cũ dùng `sub_searches` cùng `rank.rrf` được đánh dấu deprecated. Với triển khai mới, ưu tiên `retriever.rrf` và kiểm tra tài liệu của đúng phiên bản cluster.

Không chỉ nhìn phiên bản của client Java hoặc thư viện ứng dụng. Server Elasticsearch mới là nơi thực thi Search API. Client cần tương thích với server, nhưng cập nhật client không thể bổ sung tính năng còn thiếu ở cluster.

## 6. Kiểm tra phiên bản cluster

Dùng Cluster Info API:

```http
GET /
```

Trong response, xem các trường:

- `version.number`: phiên bản Elasticsearch được báo cáo.
- `version.build_flavor`: loại build, ví dụ `default` hoặc `serverless`.
- `version.build_hash`: định danh build để hỗ trợ điều tra khi cần.

Ví dụ response rút gọn của một cluster tự quản lý:

```json
{
  "name": "es-node-01",
  "cluster_name": "search-prod",
  "version": {
    "number": "8.16.2",
    "build_flavor": "default",
    "build_type": "docker",
    "build_hash": "example-build-hash"
  }
}
```

Giá trị trên chỉ minh họa cấu trúc response, không phải phiên bản bắt buộc cho mọi môi trường.

### 6.1. Lưu ý với Elastic Cloud Serverless

Serverless không theo mô hình phát hành phiên bản cố định như self-managed hoặc Elastic Cloud Hosted. Theo tài liệu Cluster Info API, `version.number` trong Serverless có thể phản ánh phiên bản Elasticsearch mục tiêu kế tiếp tại thời điểm request, không phải số phiên bản triển khai thực tế để quyết định tính năng.

Nếu response có `version.build_flavor: "serverless"`, hãy kiểm tra feature tier và add-on của project trong Cloud Console cùng tài liệu Serverless. Không dùng riêng `version.number` để kết luận một tính năng đã sẵn sàng.

### 6.2. Kiểm tra toàn bộ cluster khi nâng cấp

Trong một đợt rolling upgrade, các node có thể tạm thời chạy những phiên bản khác nhau. Hãy hoàn tất quy trình nâng cấp theo hướng dẫn của Elastic, xác nhận cluster ổn định rồi mới đưa query phụ thuộc vào API mới vào production.

Đặc biệt, nếu đang chuyển từ phiên bản trước 8.16 sang phiên bản GA retriever, hãy chạy kiểm thử tích hợp sau khi nâng cấp hoàn tất. Không lấy kết quả từ một node đơn lẻ làm bằng chứng rằng mọi node trong cluster đều đã sẵn sàng.

## 7. Kiểm tra license hoặc subscription

Phiên bản đủ mới vẫn chưa bảo đảm tài khoản được quyền dùng tính năng. Elastic phân biệt tính năng nền tảng, tính năng theo subscription và tính năng theo feature tier của từng deployment.

Theo Pricing FAQ hiện hành của Elastic, **hybrid ranking kết hợp các phương pháp truy xuất bằng RRF thuộc bộ đầy đủ Elasticsearch Relevance Engine (ESRE), được liệt kê cho Platinum hoặc Enterprise**. FAQ cũng liệt kê một tập con ở Standard, trong đó có lưu trữ và tìm kiếm dense vector cùng embedding do bên thứ ba tạo. Vì vậy, không thể suy ra rằng có quyền dùng dense vector thì mặc nhiên có quyền dùng built-in RRF hybrid ranking.

Tên gói phụ thuộc loại deployment:

| Loại môi trường | Cách kiểm tra |
|---|---|
| Self-managed | License áp dụng ở cấp cluster. Xem loại license và feature matrix tương ứng. |
| Elastic Cloud Hosted | Kiểm tra subscription level của deployment và feature matrix Cloud. |
| Elastic Cloud Serverless | Tính năng project phụ thuộc feature tier và add-on; subscription của tổ chức chủ yếu quyết định mức hỗ trợ. |
| Trial | Kiểm tra trạng thái và ngày hết hạn; quyền dùng tính năng có thể thay đổi khi trial kết thúc. |

Trang subscription self-managed hiện hiển thị Basic, Platinum (chỉ dành cho khách hàng hiện hữu) và Enterprise. Tên gói ở Cloud có thể khác, ví dụ Standard. Hãy đối chiếu đúng deployment và hợp đồng đang dùng thay vì quy đổi tên gói giữa các sản phẩm.

## 8. Đọc license bằng API

Với self-managed hoặc deployment có license API, gửi:

```http
GET /_license
```

API yêu cầu quyền cluster `monitor`. Response có các trường quan trọng:

- `license.type`: loại license, ví dụ `basic`, `standard`, `platinum`, `enterprise` hoặc `trial`.
- `license.status`: trạng thái như `active`, `valid`, `invalid` hoặc `expired`.
- `license.expiry_date`: thời điểm hết hạn nếu có.
- `license.issued_to` và `license.issuer`: thông tin đơn vị nhận/cấp license.

Ví dụ response rút gọn:

```json
{
  "license": {
    "status": "active",
    "type": "platinum",
    "expiry_date": "2027-01-15T00:00:00.000Z",
    "issued_to": "Example Organization",
    "issuer": "Elastic"
  }
}
```

Đây là dữ liệu giả lập để minh họa. Khi kiểm tra cluster thật, không chia sẻ `uid`, thông tin tổ chức hoặc response license đầy đủ ra nơi công khai.

Một license có `status: active` chỉ cho biết license đang có hiệu lực. Cần đọc cả `type` và đối chiếu feature matrix để xác định quyền sử dụng RRF. API không phải một phép kiểm tra duy nhất trả về “RRF được bật” cho mọi loại deployment.

### 8.1. License hết hạn

Với self-managed cluster, khi license trả phí hết hạn, cluster quay về Basic và các tính năng Platinum hoặc Enterprise không còn khả dụng. Vì vậy, một truy vấn RRF chạy được trong thời gian trial có thể ngừng hoạt động sau khi trial kết thúc.

Hãy theo dõi `expiry_date`, lịch gia hạn và quy trình thay license. Đừng đợi đến khi request production bắt đầu lỗi mới kiểm tra subscription.

### 8.2. Phân biệt basic status với feature entitlement

`GET /_license/basic_status` chỉ trả lời cluster có đủ điều kiện bắt đầu Basic license hay không. Nó không xác nhận quyền dùng RRF.

Tương tự, việc nhìn thấy API trong tài liệu hoặc Kibana Dev Tools không chứng minh license hiện tại đã cho phép sử dụng tính năng đó.

## 9. Ví dụ hybrid search bằng RRF retriever

Giả sử index `products` có:

- `title` và `description` là field văn bản.
- `embedding` là field `dense_vector` đã được index.
- `status` và `tenant_id` là field keyword.

Ví dụ query kết hợp BM25 và vector search:

```http
POST /products/_search
{
  "size": 10,
  "retriever": {
    "rrf": {
      "retrievers": [
        {
          "standard": {
            "query": {
              "multi_match": {
                "query": "máy lọc không khí cho phòng ngủ",
                "fields": [
                  "title^3",
                  "description"
                ]
              }
            },
            "filter": [
              {
                "term": {
                  "status": "active"
                }
              },
              {
                "term": {
                  "tenant_id": "tenant-42"
                }
              }
            ]
          }
        },
        {
          "knn": {
            "field": "embedding",
            "query_vector": [0.12, -0.08, 0.31, 0.77],
            "k": 50,
            "num_candidates": 100,
            "filter": [
              {
                "term": {
                  "status": "active"
                }
              },
              {
                "term": {
                  "tenant_id": "tenant-42"
                }
              }
            ]
          }
        }
      ],
      "rank_constant": 60,
      "rank_window_size": 50
    }
  }
}
```

Vector bốn chiều chỉ là giá trị minh họa cú pháp. Trong ứng dụng thật, `query_vector` phải có đúng số chiều và cùng không gian embedding với field `embedding`.

### 9.1. Đọc query

- `size: 10`: số hit cuối cùng trả về.
- `retriever.rrf`: bật bước hợp nhất thứ hạng.
- `standard`: nhánh tìm kiếm từ khóa, dùng `multi_match`.
- `knn`: nhánh tìm vector gần nhất.
- `k: 50`: số kết quả kNN mục tiêu.
- `num_candidates: 100`: số candidate được xem xét ở mỗi shard cho kNN.
- `rank_constant: 60`: hằng số RRF.
- `rank_window_size: 50`: số kết quả đầu bảng mỗi nhánh được đưa vào hợp nhất.

Hai nhánh đều có filter `status` và `tenant_id`. Khi thêm retriever mới, phải xem xét áp dụng cùng điều kiện phân quyền và nghiệp vụ cho nhánh đó. Một nhánh thiếu filter có thể đưa document ngoài phạm vi vào kết quả hợp nhất.

## 10. rank_constant ảnh hưởng thế nào?

`rank_constant` điều chỉnh mức phạt theo vị trí trong từng danh sách:

- Giá trị nhỏ làm chênh lệch giữa các vị trí đầu bảng rõ hơn.
- Giá trị lớn làm đóng góp của các vị trí thấp giảm chậm hơn, nên document ở sâu hơn trong danh sách có ảnh hưởng tương đối nhiều hơn.
- Giá trị phải lớn hơn hoặc bằng 1; mặc định là 60.

Không có một giá trị tối ưu cho mọi corpus. Hãy bắt đầu bằng mặc định, sau đó đo trên tập query có nhãn relevance. Nếu thay đổi `rank_constant`, so sánh nDCG@k, MRR và các trường hợp document quan trọng bị tụt hạng.

Không nên tăng `rank_constant` chỉ để điểm `_score` trông đẹp hơn. Mục tiêu là cải thiện thứ hạng người dùng nhìn thấy.

## 11. rank_window_size và số candidate

`rank_window_size` quyết định số document đầu bảng mà mỗi retriever con cung cấp cho bước hợp nhất. Cửa sổ lớn hơn có thể đưa thêm document liên quan vào RRF, nhưng làm tăng chi phí xử lý.

Các quy tắc quan trọng:

- `rank_window_size` phải lớn hơn hoặc bằng `size`.
- Giá trị phải ít nhất là 1.
- Nếu không khai báo, mặc định `rank_window_size` theo `size` của request.
- Nếu `k` của kNN lớn hơn `rank_window_size`, danh sách kNN bị cắt ở cửa sổ RRF.
- Nếu `k` nhỏ hơn `rank_window_size`, nhánh kNN chỉ có tối đa `k` document để hợp nhất.
- `num_candidates` của kNN là tham số tìm candidate bên trong nhánh vector; nó không thay thế `rank_window_size`.

Ví dụ, `size=10`, `rank_window_size=50`, `k=50` cho phép RRF hợp nhất tối đa 50 document đầu bảng từ mỗi nhánh rồi cắt danh sách cuối còn 10 hit.

Hãy đo latency và relevance khi tăng cửa sổ. Cửa sổ quá lớn có thể tốn CPU, bộ nhớ và thời gian phối hợp giữa shard mà không cải thiện chất lượng đáng kể.

## 12. Kết hợp nhiều retriever hơn hai

RRF không giới hạn ở một nhánh lexical và một nhánh vector. Có thể hợp nhất nhiều nguồn nếu chúng có vai trò rõ ràng, ví dụ:

- BM25 trên title và description.
- Sparse semantic retrieval bằng ELSER.
- Dense kNN trên embedding do mô hình bên ngoài tạo.
- Một truy vấn lexical chuyên cho mã sản phẩm hoặc thuộc tính.

Mỗi nhánh nên bổ sung tín hiệu khác nhau. Nếu hai retriever gần như trùng cấu hình và cùng trả một tập kết quả, thêm chúng có thể tăng chi phí mà ít cải thiện relevance.

Ví dụ khung RRF ba nhánh:

```json
{
  "retriever": {
    "rrf": {
      "retrievers": [
        {
          "standard": {
            "query": {
              "multi_match": {
                "query": "máy lọc không khí",
                "fields": ["title", "description"]
              }
            }
          }
        },
        {
          "knn": {
            "field": "dense_embedding",
            "query_vector": [0.12, 0.34, 0.56, 0.78],
            "k": 50,
            "num_candidates": 100
          }
        },
        {
          "standard": {
            "query": {
              "sparse_vector": {
                "field": "content_tokens",
                "inference_id": "my-elser-endpoint",
                "query": "thiết bị lọc bụi cho không gian ngủ"
              }
            }
          }
        }
      ],
      "rank_constant": 60,
      "rank_window_size": 50
    }
  }
}
```

Đây là khung minh họa. Nhánh sparse cần field và inference endpoint đã được cấu hình phù hợp. Việc dùng ELSER và các thành phần ESRE cũng cần kiểm tra subscription riêng.

## 13. Weighted RRF và điều kiện phiên bản

RRF cơ bản dùng trọng số ngang nhau cho các retriever con. Một số phiên bản mới hỗ trợ gán weight để tăng ảnh hưởng của một retriever.

Tài liệu API hiện hành đánh dấu hỗ trợ weight cho retriever con trong RRF là GA từ Elasticsearch 9.2.0. Với phiên bản cũ hơn, không mặc định rằng cú pháp weighted đã khả dụng.

Ví dụ minh họa cú pháp weighted ở phiên bản hỗ trợ:

```json
{
  "retriever": {
    "rrf": {
      "retrievers": [
        {
          "retriever": {
            "standard": {
              "query": {
                "match": {
                  "title": "máy lọc không khí"
                }
              }
            }
          },
          "weight": 2.0
        },
        {
          "retriever": {
            "knn": {
              "field": "embedding",
              "query_vector": [0.12, 0.34, 0.56, 0.78],
              "k": 20,
              "num_candidates": 50
            }
          },
          "weight": 1.0
        }
      ]
    }
  }
}
```

Weight lớn hơn làm retriever đó có ảnh hưởng lớn hơn trong điểm RRF cuối. Chỉ dùng cú pháp này sau khi xác minh phiên bản hỗ trợ và quyền sử dụng feature. Ví dụ này không phải cấu hình tương thích ngược cho toàn bộ dòng 8.x.

Không nên thay weight bằng cách nhân raw BM25 hoặc cosine score rồi cộng trực tiếp. Đó là một phương pháp kết hợp điểm khác và cần chuẩn hóa/đánh giá riêng.

## 14. Những giới hạn cần biết của RRF retriever

RRF retriever hỗ trợ một số khả năng của Search API như aggregations, `from`, suggesters, highlighting, collapse và profiling. Tài liệu hiện hành cũng liệt kê một số giới hạn:

- Không hỗ trợ `scroll`.
- Không hỗ trợ `sort` ở cấp search request.
- Không hỗ trợ `rescore` theo cách truyền thống; cần xem retriever phù hợp nếu muốn xây pipeline rerank.
- Compound retriever không hỗ trợ `search_after`.
- Nên tránh truyền point-in-time (PIT) riêng trong request vì RRF tự tạo một PIT được chia sẻ cho các retriever con.

Nếu ứng dụng cần sắp xếp theo giá hoặc ngày, hãy phân biệt thứ hạng relevance với sort nghiệp vụ. Việc đặt `sort` có thể làm request RRF không hợp lệ; cân nhắc cách tổ chức truy xuất và xếp hạng phù hợp với yêu cầu.

Nếu cần rerank kết quả sau RRF bằng mô hình cross-encoder, hãy kiểm tra `text_similarity_reranker` retriever, phiên bản và license. Không giả định rằng tham số `rescore` truyền thống có thể dùng trực tiếp cùng RRF retriever.

## 15. RRF không phải phép cộng điểm và không phải reranker ngữ nghĩa

RRF dùng vị trí trong danh sách kết quả, không dùng raw score của từng nhánh. Vì vậy, nó phù hợp khi score giữa các retriever không cùng thang đo.

| Kỹ thuật | Dữ liệu dùng để xếp hạng | Vai trò |
|---|---|---|
| BM25 | Token, tần suất term và độ dài document | Xếp hạng lexical search. |
| Vector similarity | Khoảng cách/độ tương tự vector | Xếp hạng vector retrieval. |
| RRF | Vị trí document trong nhiều danh sách | Hợp nhất các retriever. |
| Cross-encoder reranker | Mức liên quan giữa query và nội dung document được model đánh giá chung | Xếp lại một tập candidate nhỏ theo ngữ nghĩa. |

RRF có thể cải thiện hybrid retrieval mà không cần inference model ở bước hợp nhất. Tuy nhiên, RRF không hiểu lại nội dung document. Nếu cả hai retriever đều bỏ sót một document quan trọng, RRF không thể tự tìm ra document đó.

## 16. Quy trình kiểm tra trước khi bật RRF

Thực hiện theo thứ tự sau trong môi trường phát triển hoặc staging:

1. **Xác minh deployment**: self-managed, Elastic Cloud Hosted hay Serverless.
2. **Đọc phiên bản/build**: gọi `GET /`, kiểm tra `version.number` và `build_flavor`.
3. **Đối chiếu mốc API**: với retriever RRF, chọn Elasticsearch 8.16.0+ làm baseline GA; kiểm tra thêm tính năng mới như weighted RRF theo phiên bản.
4. **Đọc license**: gọi `GET /_license` nếu deployment hỗ trợ API này và tài khoản có quyền `monitor`.
5. **Đối chiếu feature matrix**: xác nhận gói thực tế có quyền hybrid ranking/RRF. Với Serverless, kiểm tra project feature tier và add-on.
6. **Kiểm tra dữ liệu**: field vector tồn tại, được index, đúng số chiều; field văn bản được mapping và analyzer phù hợp.
7. **Chạy từng nhánh độc lập**: xác nhận lexical và vector đều trả kết quả có chất lượng.
8. **Chạy RRF**: bắt đầu với hai retriever, cửa sổ nhỏ vừa đủ và filter giống nhau.
9. **Đánh giá**: so sánh BM25-only, vector-only và hybrid trên cùng bộ query.
10. **Triển khai**: chỉ đưa vào production khi phiên bản, license, quyền truy cập và chất lượng đều được xác nhận.

Không dùng một request thành công trong trial làm bằng chứng rằng license production hiện tại cũng có quyền tương tự.

## 17. Cách đọc lỗi và xác định nguyên nhân

| Hiện tượng | Khả năng cần kiểm tra | Hành động |
|---|---|---|
| Elasticsearch báo không nhận biết `retriever` | Phiên bản server quá cũ hoặc cú pháp không đúng API version. | Gọi `GET /`, đối chiếu mốc retriever và tài liệu phiên bản. |
| Request RRF bị từ chối do feature/subscription | License hoặc project tier không có quyền sử dụng tính năng. | Gọi `GET /_license`, kiểm tra feature matrix và hợp đồng. |
| API license trả 403 | Thiếu cluster privilege `monitor` hoặc quyền bị giới hạn. | Cấp đúng quyền cho người vận hành hoặc nhờ quản trị viên kiểm tra. |
| RRF request trả lỗi do child retriever | Cấu trúc con sai hoặc một retriever không hợp lệ. | Chạy riêng từng retriever rồi ghép lại. |
| Chỉ có một retriever con | RRF yêu cầu tối thiểu hai retriever. | Thêm retriever thứ hai có mục tiêu khác biệt. |
| `rank_window_size` nhỏ hơn `size` | Cửa sổ không hợp lệ. | Đặt `rank_window_size >= size`. |
| kNN không trả kết quả | Vector sai chiều, field không được index hoặc filter loại hết document. | Kiểm tra mapping, query vector và filter. |
| Kết quả mất document liên quan | Cửa sổ quá nhỏ hoặc retriever con recall thấp. | Tăng window/candidate có kiểm soát và đo lại. |
| Query lỗi khi thêm sort, scroll hoặc rescore | Tính năng đó không được RRF retriever hỗ trợ theo cách request hiện tại. | Thiết kế lại pipeline theo giới hạn retriever. |
| Trial hết hạn, query trước đây không chạy | Cluster quay về Basic hoặc quyền feature thay đổi. | Kiểm tra `status`, `type`, `expiry_date` và subscription hiện hành. |

Không phải mọi lỗi 403 đều là lỗi license. Hãy phân biệt quyền API, quyền đọc index, quyền gọi inference và entitlement của subscription. Luôn đọc phần error response cụ thể trước khi thay đổi license hoặc cấu hình.

## 18. Khi không có quyền sử dụng built-in RRF

Nếu phiên bản hoặc subscription chưa đáp ứng yêu cầu, đừng cố gửi request built-in RRF và coi lỗi là vấn đề cú pháp.

Các hướng xử lý hợp lệ gồm:

- Nâng cấp Elasticsearch lên phiên bản có retriever RRF GA theo chính sách nâng cấp của tổ chức.
- Chọn subscription/project feature tier có quyền sử dụng hybrid ranking bằng RRF nếu tính năng này là yêu cầu sản phẩm.
- Thiết kế một pipeline tìm kiếm khác bằng các tính năng đang được license cho phép.
- Nếu cân nhắc chạy các truy vấn độc lập rồi hợp nhất kết quả trong ứng dụng, hãy đánh giá chi phí, tính nhất quán, phân trang, bảo mật và điều khoản sử dụng của deployment trước khi chọn kiến trúc đó.

Không xem việc tự ghép kết quả ở client là một cách tự động thay thế tương đương built-in RRF. Ứng dụng phải tự chịu trách nhiệm về cách lấy candidate, hợp nhất rank, lọc quyền, xử lý trùng lặp và phân trang.

## 19. Đánh giá chất lượng hybrid ranking

RRF không bảo đảm kết quả tốt hơn trong mọi trường hợp. Chất lượng phụ thuộc vào candidate recall và mức bổ sung tín hiệu giữa các retriever.

Hãy chuẩn bị một tập query đại diện gồm:

- Từ khóa chính xác và mã định danh.
- Câu hỏi tự nhiên có cách diễn đạt khác với document.
- Truy vấn ngắn, truy vấn dài và truy vấn đa ngôn ngữ.
- Truy vấn có filter tenant, trạng thái, danh mục hoặc quyền truy cập.
- Truy vấn không có document phù hợp.

Đánh giá ba cấu hình trên cùng dữ liệu:

1. Lexical search đơn lẻ.
2. Vector search đơn lẻ.
3. Hybrid search với RRF.

Các chỉ số nên theo dõi:

- **Recall@k**: candidate liên quan có được tìm thấy không.
- **Precision@k**: tỷ lệ kết quả liên quan trong top k.
- **MRR**: vị trí của kết quả liên quan đầu tiên.
- **nDCG@k**: chất lượng thứ hạng khi relevance có nhiều mức.
- **Latency p50/p95/p99**: độ trễ ở các phân vị.
- **Tỷ lệ lỗi** và chi phí CPU/heap khi tăng candidate hoặc rank window.

Thay đổi từng tham số một. Bắt đầu từ mặc định, sau đó điều chỉnh `rank_constant`, `rank_window_size`, `k` và `num_candidates`. Lưu lại bộ query, nhãn relevance và cấu hình để có thể so sánh giữa các lần nâng cấp.

## 20. Bài tập thực hành

**Bài 1 — Mục tiêu.** Vì sao RRF hữu ích khi kết hợp BM25 với vector similarity?

*Đáp án:* Hai hệ thống có thể dùng score khác thang đo. RRF hợp nhất dựa trên thứ hạng, không cần cộng trực tiếp raw score.

**Bài 2 — Công thức.** Document đứng hạng 1 trong hai retriever và `rank_constant=60`. Điểm RRF là bao nhiêu?

*Đáp án:* (1/(60+1) + 1/(60+1)), xấp xỉ 0.03279.

**Bài 3 — Số retriever.** Một request chỉ có một child retriever trong `rrf.retrievers`. Điều gì xảy ra?

*Đáp án:* Request không hợp lệ vì RRF cần tối thiểu hai retriever con.

**Bài 4 — Phiên bản.** Retriever abstraction được giới thiệu ở phiên bản nào và đạt GA ở phiên bản nào?

*Đáp án:* Được giới thiệu từ 8.14.0 và đạt GA ở 8.16.0.

**Bài 5 — Cú pháp cũ.** Cách dùng `sub_searches` cùng `rank.rrf` nên được xử lý thế nào trong code mới?

*Đáp án:* Đây là cách cũ được đánh dấu deprecated từ 8.16.0; ưu tiên `retriever.rrf`.

**Bài 6 — License.** Cluster đang có dense vector search. Có thể kết luận built-in RRF hybrid ranking được phép dùng không?

*Đáp án:* Không. Phải đối chiếu entitlement của RRF với subscription/project tier. Elastic liệt kê RRF hybrid ranking trong full ESRE, Platinum hoặc Enterprise theo Pricing FAQ hiện hành.

**Bài 7 — Kiểm tra API.** Lệnh nào trả về loại license và trạng thái license của self-managed cluster?

*Đáp án:* `GET /_license`, với điều kiện tài khoản có cluster privilege `monitor`.

**Bài 8 — Serverless.** Vì sao không dùng riêng `version.number` của `GET /` để xác định feature availability trong Serverless?

*Đáp án:* Serverless có thể trả phiên bản mục tiêu kế tiếp thay vì phiên bản triển khai thực. Cần nhận diện `build_flavor: serverless` và kiểm tra project feature tier/add-on.

**Bài 9 — Window.** Request có `size=20`, `rank_window_size=10`. Cần sửa thế nào?

*Đáp án:* Tăng `rank_window_size` lên ít nhất 20.

**Bài 10 — Đánh giá.** Hybrid RRF có latency cao hơn lexical search. Có nên bỏ RRF ngay không?

*Đáp án:* Chưa. So sánh chất lượng và latency trên bộ query có nhãn; điều chỉnh candidate/window, kiểm tra số retriever và xác định lợi ích relevance có đáng với chi phí hay không.

## 21. Tài liệu tham khảo

- [Elastic — Reciprocal rank fusion](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion): công thức RRF, tham số, ví dụ và giới hạn.
- [Elastic — Retrievers overview](https://www.elastic.co/docs/solutions/search/retrievers-overview): mốc giới thiệu 8.14.0, GA 8.16.0 và các loại retriever.
- [Elastic — RRF retriever](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrievers/rrf-retriever): cú pháp, retriever con, rank window và weight theo phiên bản.
- [Elastic — Elastic pricing FAQ](https://www.elastic.co/pricing/faq): điều kiện subscription của bộ Elasticsearch Relevance Engine và hybrid ranking RRF.
- [Elastic — Self-managed subscriptions](https://www.elastic.co/subscriptions): ma trận tính năng theo subscription cho self-managed.
- [Elastic — Get license information API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-license-get): đọc type, status và thời hạn license.
- [Elastic — Get cluster info API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-info): đọc thông tin build và version; lưu ý riêng cho Serverless.
- [Elastic — Manage your license in a self-managed cluster](https://www.elastic.co/docs/deploy-manage/license/manage-your-license-in-self-managed-cluster): license hết hạn và cách quản lý license.

**Ghi nhớ:** RRF hợp nhất kết quả theo thứ hạng, không cộng trực tiếp BM25 với cosine similarity. Với built-in RRF retriever, dùng retriever API từ mốc GA 8.16.0 trở lên và xác minh riêng subscription/feature tier. `GET /` giúp kiểm tra build/version; `GET /_license` giúp đọc license trên cluster hỗ trợ API. Chỉ bật RRF trong production sau khi cả phiên bản, quyền sử dụng, filter bảo mật và chất lượng truy xuất đều đã được xác nhận.


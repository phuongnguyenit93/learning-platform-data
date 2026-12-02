# Đo lại chất lượng xếp hạng sau mỗi thay đổi hiệu năng

Tối ưu tìm kiếm thường bắt đầu từ một mục tiêu dễ đo: giảm thời gian phản hồi, tăng số truy vấn xử lý mỗi giây hoặc giảm tài nguyên tiêu thụ. Tuy nhiên, một thay đổi làm truy vấn chạy nhanh hơn vẫn có thể khiến kết quả kém hữu ích. Ví dụ, chuyển một điều kiện từ `must` sang `filter`, thay đổi cách chia shard, rút ngắn tập ứng viên hoặc sửa cấu trúc truy vấn có thể tác động đến tập tài liệu được trả về và thứ tự xếp hạng.

Vì vậy, mỗi lần thay đổi hiệu năng cần được đánh giá trên hai trục độc lập:

- **Hiệu năng thực thi:** truy vấn nhanh hơn bao nhiêu, hệ thống chịu tải tốt hơn ra sao và tài nguyên tiêu thụ thay đổi thế nào.
- **Chất lượng xếp hạng:** các tài liệu phù hợp có còn xuất hiện trong top kết quả và có giữ được vị trí mong muốn hay không.

Mục tiêu là xác nhận thay đổi đạt lợi ích hiệu năng mà không làm suy giảm trải nghiệm tìm kiếm vượt quá mức chấp nhận được. Elasticsearch cung cấp Ranking Evaluation API qua endpoint `_rank_eval` để đo chất lượng xếp hạng trên một tập truy vấn mẫu và các đánh giá mức độ liên quan đã chuẩn bị trước.

## 1. Vì sao phải đo lại sau thay đổi hiệu năng?

Kết quả tìm kiếm được hình thành từ nhiều thành phần: cách phân tích truy vấn, Query DSL, bộ lọc, similarity, thống kê term, cấu trúc index, shard routing, rescore và dữ liệu hiện có. Một thay đổi ở bất kỳ thành phần nào cũng có thể ảnh hưởng đến kết quả cuối cùng.

Một số ví dụ thường gặp:

| Thay đổi | Lợi ích hiệu năng kỳ vọng | Rủi ro với chất lượng tìm kiếm |
|---|---|---|
| Chuyển điều kiện phù hợp chính xác sang filter context | Tránh tính điểm cho điều kiện chỉ dùng để lọc | Nếu chuyển nhầm điều kiện vốn cần đóng góp vào `_score`, thứ tự kết quả có thể đổi |
| Giảm số shard được truy vấn bằng routing | Giảm fan-out và lượng công việc trên cluster | Có thể bỏ sót tài liệu nằm ngoài shard được chọn; thống kê scoring phân tán cũng có thể khác |
| Giảm `size` hoặc giới hạn số ứng viên trước bước rescore | Ít tài liệu cần thu thập và xử lý hơn | Tài liệu tốt có thể bị loại trước khi được xếp hạng lại |
| Thay đổi `minimum_should_match`, boost hoặc cấu trúc `bool` | Giảm nhánh truy vấn hoặc điều chỉnh chi phí thực thi | Thay đổi tập tài liệu khớp hoặc trọng số relevance |
| Thay đổi analyzer, mapping hoặc cách lập chỉ mục | Có thể giảm chi phí tìm kiếm hoặc lưu trữ | Token, term statistics và khả năng khớp truy vấn có thể thay đổi |
| Thay đổi số shard hoặc cách phân bố dữ liệu | Điều chỉnh song song hóa và chi phí quản lý shard | Thống kê term theo shard có thể ảnh hưởng đến điểm BM25 và thứ tự kết quả |
| Tắt hoặc giảm một bước rescore | Giảm chi phí tính điểm ở giai đoạn sau | Các tài liệu cần mô hình hoặc tín hiệu bổ sung có thể tụt hạng |

Không phải thay đổi hiệu năng nào cũng làm đổi thứ hạng. Chẳng hạn, giảm trường trả về trong `_source` thường chỉ giảm payload. Dù vậy, kiểm tra hồi quy vẫn hữu ích: nó xác nhận giả định rằng thay đổi chỉ tác động đến chi phí truyền dữ liệu là đúng với bộ truy vấn đang dùng.

Không nên dùng riêng `_score` để kết luận chất lượng tốt hơn. Điểm số là giá trị nội bộ phục vụ sắp xếp trong một lần truy vấn; thang điểm có thể thay đổi khi query, index hoặc thống kê thay đổi. Điều cần kiểm tra là tài liệu nào xuất hiện, thứ tự tương đối của chúng và mức độ phù hợp với nhu cầu của người tìm kiếm.

## 2. Chuẩn bị bộ đánh giá cố định

Độ tin cậy của kết quả đo phụ thuộc nhiều vào bộ truy vấn và nhãn relevance hơn là số lượng metric. Trước khi tối ưu, hãy xây dựng một bộ kiểm thử đại diện cho cách người dùng thực sự tìm kiếm.

### 2.1. Chọn truy vấn đại diện

Thu thập truy vấn từ log tìm kiếm đã được xử lý phù hợp với chính sách dữ liệu của ứng dụng, phản hồi người dùng, các luồng nghiệp vụ quan trọng và những tình huống khó. Phân nhóm để tránh bộ kiểm thử chỉ chứa các truy vấn phổ biến.

Ví dụ với một cửa hàng trực tuyến, bộ truy vấn có thể gồm:

- **Truy vấn tên sản phẩm:** `tai nghe bluetooth X200`.
- **Truy vấn theo thuộc tính:** `sạc usb c 65w`.
- **Truy vấn nhu cầu:** `tai nghe chống ồn khi đi máy bay`.
- **Truy vấn rộng:** `bàn phím cơ`.
- **Truy vấn ít phổ biến:** một mã sản phẩm hoặc tên thương hiệu ít được tìm.
- **Truy vấn có lỗi nhập liệu hoặc biến thể:** dấu tiếng Việt, viết tắt, thứ tự từ khác nhau.
- **Truy vấn kết hợp điều kiện:** sản phẩm đang bán, một thương hiệu, một khoảng giá hoặc một danh mục.

Nên phân tầng theo ý định tìm kiếm, tần suất, độ khó và nhóm sản phẩm. Giữ một tập truy vấn riêng làm **holdout** để kiểm tra cuối cùng; tránh liên tục tinh chỉnh theo cùng một tập rồi xem điểm tăng trên tập đó là bằng chứng duy nhất về cải thiện thực tế.

### 2.2. Gán nhãn mức độ liên quan

Mỗi truy vấn cần có danh sách tài liệu được đánh giá theo đúng ý định mà truy vấn thể hiện. Một tài liệu có thể rất phù hợp với truy vấn này nhưng không phù hợp với truy vấn khác. Không gán một nhãn relevance toàn cục cho tài liệu rồi dùng lại cho mọi truy vấn.

Có thể dùng thang điểm có thứ bậc như sau:

| Rating | Ý nghĩa | Ví dụ với truy vấn `tai nghe chống ồn` |
|---:|---|---|
| 0 | Không liên quan | Cáp sạc điện thoại |
| 1 | Có liên quan một phần | Tai nghe có dây, không có chống ồn |
| 2 | Phù hợp | Tai nghe Bluetooth có chống ồn cơ bản |
| 3 | Rất phù hợp | Tai nghe chống ồn chủ động, đúng loại nhu cầu |

Thang điểm cần được thống nhất bằng hướng dẫn gán nhãn và ví dụ cụ thể. Nếu nhiều người đánh giá, nên có bước xử lý bất đồng và kiểm tra tính nhất quán. Khi mục tiêu chỉ là phân biệt có liên quan hay không, nhãn nhị phân `0` và `1` có thể đủ. Khi cần phân biệt tài liệu rất phù hợp với tài liệu chỉ hữu ích một phần, hãy dùng nhãn nhiều mức.

### 2.3. Tránh đánh giá thiếu tài liệu liên quan

Một lỗi phổ biến là chỉ gán nhãn cho kết quả của phiên bản hiện tại. Khi phiên bản mới tìm thấy một tài liệu tốt mà phiên bản cũ chưa từng trả về, tài liệu đó sẽ chưa có nhãn. Khi ấy, hệ thống đánh giá có thể xem kết quả mới là chưa liên quan hoặc bỏ qua nó tùy cấu hình metric.

Để giảm thiên lệch:

1. Thu thập tài liệu ứng viên từ nhiều phiên bản truy vấn hoặc nhiều cấu hình tìm kiếm.
2. Hợp nhất danh sách ứng viên theo từng truy vấn.
3. Đánh giá các tài liệu trong danh sách hợp nhất theo cùng một hướng dẫn relevance.
4. Bổ sung nhãn cho các tài liệu mới xuất hiện trong trường `unrated_docs` của kết quả `_rank_eval`.
5. Lưu bộ nhãn cùng phiên bản dữ liệu, truy vấn và quy tắc đánh giá để có thể tái sử dụng.

Với Recall@k, cần đặc biệt chú ý rằng mẫu số phụ thuộc vào tổng số tài liệu liên quan đã được biết trong bộ đánh giá. Nếu bỏ sót nhiều tài liệu liên quan, recall tính được chỉ là ước lượng trên tập nhãn thiếu và có thể gây hiểu nhầm.

## 3. Chọn metric phù hợp với mục tiêu tìm kiếm

Không có một metric duy nhất đại diện cho mọi trải nghiệm tìm kiếm. Chọn metric chính theo hành vi mà ứng dụng mong muốn, sau đó dùng thêm metric phụ để phát hiện đánh đổi.

| Metric | Câu hỏi metric trả lời | Khi nên dùng | Giới hạn cần nhớ |
|---|---|---|---|
| Precision@k | Trong k kết quả đầu có bao nhiêu kết quả liên quan? | Người dùng chủ yếu xem một trang kết quả ngắn, cần giảm kết quả nhiễu | Không xét vị trí tương đối bên trong top k |
| Recall@k | Trong các tài liệu liên quan đã biết, có bao nhiêu tài liệu xuất hiện trong top k? | Ứng dụng cần tìm đủ tài liệu, ví dụ tra cứu hoặc khám phá | Phụ thuộc mạnh vào độ đầy đủ của nhãn relevance |
| MRR@k | Kết quả liên quan đầu tiên xuất hiện sớm đến mức nào? | Truy vấn điều hướng hoặc câu hỏi thường có một đáp án chính | Chỉ xét vị trí của kết quả liên quan đầu tiên |
| nDCG@k | Các tài liệu có mức liên quan khác nhau được xếp đúng thứ tự đến đâu? | Tìm kiếm có nhiều mức relevance, cần ưu tiên tài liệu rất phù hợp | Cần thang nhãn có thứ bậc nhất quán |
| ERR@k | Người dùng có khả năng gặp tài liệu thỏa mãn sớm đến đâu theo mô hình dừng đọc? | Trải nghiệm dạng người dùng xem tuần tự và có thể dừng khi đã thỏa mãn | Giả định mô hình hành vi dừng đọc cần phù hợp với sản phẩm |

### 3.1. Precision@k

Precision@k đo tỷ lệ kết quả liên quan trong k vị trí đầu. Nếu 4 trong 5 kết quả đầu được đánh giá là liên quan, Precision@5 là `4/5 = 0,8`.

Metric này dễ giải thích và phù hợp khi người dùng chỉ xem một số kết quả đầu. Tuy nhiên, nó không phân biệt tài liệu liên quan ở vị trí 1 với tài liệu liên quan ở vị trí 5. Nếu vị trí hiển thị rất quan trọng, cần kết hợp với MRR hoặc nDCG.

Trong Elasticsearch, `relevant_rating_threshold` xác định mức rating tối thiểu để tài liệu được tính là liên quan. Với thang 0–3 ở trên, đặt ngưỡng `2` nghĩa là chỉ rating 2 và 3 được xem là liên quan.

### 3.2. Recall@k

Recall@k đo tỷ lệ tài liệu liên quan đã biết được tìm thấy trong k kết quả đầu. Nếu có 8 tài liệu liên quan trong bộ nhãn và 4 tài liệu xuất hiện trong top 10, Recall@10 là `4/8 = 0,5`.

Precision và Recall thường có sự đánh đổi. Một bộ lọc chặt hơn có thể tăng tỷ lệ kết quả phù hợp trong top k nhưng đồng thời bỏ sót tài liệu hữu ích. Vì thế, khi thay đổi bộ lọc hoặc routing, nên theo dõi cả hai nếu ứng dụng cần cân bằng độ chính xác và độ bao phủ.

### 3.3. Mean Reciprocal Rank (MRR)

MRR lấy nghịch đảo vị trí của kết quả liên quan đầu tiên cho từng truy vấn rồi tính trung bình trên toàn bộ truy vấn. Nếu kết quả liên quan đầu tiên ở vị trí 1, điểm của truy vấn là `1`; ở vị trí 2 là `1/2`; ở vị trí 4 là `1/4`. Truy vấn không có kết quả liên quan trong phạm vi k đóng góp `0`.

MRR hữu ích khi người dùng thường cần một kết quả đúng đầu tiên, chẳng hạn tìm trang đăng nhập, mã sản phẩm cụ thể hoặc câu trả lời cho câu hỏi ngắn.

### 3.4. nDCG@k

Discounted Cumulative Gain (DCG) tính đến cả mức độ liên quan và vị trí của tài liệu. Tài liệu có rating cao đóng góp nhiều hơn, nhưng đóng góp giảm khi tài liệu nằm sâu hơn trong danh sách. Khi chuẩn hóa DCG theo thứ tự lý tưởng, ta có nDCG; giá trị thường nằm trong khoảng `0` đến `1`, với giá trị càng cao càng gần thứ tự lý tưởng.

nDCG phù hợp với bộ nhãn nhiều mức `0–3`, vì nó phân biệt việc đưa một tài liệu rất phù hợp lên đầu với việc chỉ đưa một tài liệu liên quan một phần lên đầu. Trong Elasticsearch, dùng metric `dcg` với `normalize: true` để yêu cầu tính normalized DCG.

### 3.5. Expected Reciprocal Rank (ERR)

ERR mô hình hóa khả năng người dùng tiếp tục xem danh sách sau mỗi kết quả. Tài liệu rất phù hợp ở vị trí cao làm tăng khả năng người dùng dừng lại, do đó giảm đóng góp của các kết quả phía sau. Metric này có thể hữu ích cho truy vấn hỏi đáp hoặc điều hướng, nơi người dùng thường dừng khi đã tìm được câu trả lời.

Elasticsearch yêu cầu `maximum_relevance` khi tính ERR. Giá trị này phải khớp mức rating cao nhất trong hướng dẫn gán nhãn, ví dụ `3` với thang điểm `0–3`.

## 4. Dùng Ranking Evaluation API (`_rank_eval`)

`_rank_eval` chạy một tập truy vấn mẫu trên index được chỉ định, đối chiếu kết quả với các rating đã cung cấp và tính metric đã chọn. Tài khoản gọi API cần quyền đọc index.

Một yêu cầu gồm hai phần chính:

- `requests`: các truy vấn cần đánh giá. Mỗi phần tử có `id`, `request` chứa Query DSL và `ratings` chứa nhãn relevance của tài liệu đối với truy vấn đó.
- `metric`: metric cần tính cùng các tham số như `k`, ngưỡng relevance hoặc mức relevance cao nhất.

Ví dụ dưới đây đánh giá hai truy vấn sản phẩm bằng nDCG@5. Các ID tài liệu chỉ là dữ liệu minh họa; trong môi trường thực tế, thay chúng bằng `_id` và `_index` có thật trong index.

```http
POST /catalog/_rank_eval
Content-Type: application/json

{
  "requests": [
    {
      "id": "headphone_noise_canceling",
      "request": {
        "query": {
          "bool": {
            "must": [
              {
                "multi_match": {
                  "query": "tai nghe chống ồn",
                  "fields": ["name^4", "category^2", "description"]
                }
              }
            ],
            "filter": [
              { "term": { "active": true } }
            ]
          }
        }
      },
      "ratings": [
        { "_index": "catalog", "_id": "product-101", "rating": 3 },
        { "_index": "catalog", "_id": "product-205", "rating": 2 },
        { "_index": "catalog", "_id": "product-303", "rating": 1 },
        { "_index": "catalog", "_id": "product-404", "rating": 0 }
      ]
    },
    {
      "id": "usb_c_charger_65w",
      "request": {
        "query": {
          "bool": {
            "must": [
              {
                "multi_match": {
                  "query": "sạc usb c 65w",
                  "fields": ["name^4", "category^2", "description"]
                }
              }
            ],
            "filter": [
              { "term": { "active": true } }
            ]
          }
        }
      },
      "ratings": [
        { "_index": "catalog", "_id": "charger-011", "rating": 3 },
        { "_index": "catalog", "_id": "charger-018", "rating": 2 },
        { "_index": "catalog", "_id": "charger-026", "rating": 0 }
      ]
    }
  ],
  "metric": {
    "dcg": {
      "k": 5,
      "normalize": true
    }
  }
}
```

`k` quy định số kết quả đầu được dùng để tính metric và thay cho giới hạn `size` thông thường của truy vấn trong phép đánh giá. Khi chạy các truy vấn này trực tiếp để kiểm tra bằng mắt, hãy dùng cùng phạm vi top k để việc đối chiếu nhất quán.

### 4.1. Chạy các metric khác

`metric` xác định phép đo cho một lần gọi. Có thể chạy lại cùng bộ `requests` với metric khác để quan sát các khía cạnh khác nhau.

Precision@5, chỉ xem rating từ 2 trở lên là liên quan:

```json
{
  "metric": {
    "precision": {
      "k": 5,
      "relevant_rating_threshold": 2,
      "ignore_unlabeled": false
    }
  }
}
```

Recall@5:

```json
{
  "metric": {
    "recall": {
      "k": 5,
      "relevant_rating_threshold": 2
    }
  }
}
```

MRR@5:

```json
{
  "metric": {
    "mean_reciprocal_rank": {
      "k": 5,
      "relevant_rating_threshold": 2
    }
  }
}
```

ERR@5 với thang relevance 0–3:

```json
{
  "metric": {
    "expected_reciprocal_rank": {
      "maximum_relevance": 3,
      "k": 5
    }
  }
}
```

Các đoạn JSON trên minh họa riêng phần `metric`; khi gọi API, đặt chúng cùng `requests` trong body của yêu cầu.

### 4.2. Đọc phản hồi

Phản hồi của `_rank_eval` cung cấp điểm tổng thể và thông tin chi tiết theo từng truy vấn:

| Trường | Ý nghĩa | Cách sử dụng |
|---|---|---|
| `metric_score` | Điểm metric tổng thể trên tập truy vấn | So sánh baseline với candidate khi dùng cùng bộ truy vấn và nhãn |
| `details` | Kết quả theo từng `id` truy vấn | Tìm nhóm truy vấn bị giảm điểm hoặc cải thiện bất thường |
| `details.<id>.metric_score` | Điểm metric của truy vấn tương ứng | Xác định hồi quy cục bộ bị che khuất bởi điểm trung bình |
| `details.<id>.took` | Thời gian thực thi truy vấn tìm kiếm, tính bằng mili giây | Tham khảo thời gian của từng truy vấn trong lần đánh giá |
| `details.<id>.hits` | Các kết quả tìm thấy cùng rating tương ứng nếu có | Kiểm tra thứ tự tài liệu và nhãn relevance |
| `details.<id>.unrated_docs` | Tài liệu xuất hiện trong kết quả nhưng chưa có rating | Bổ sung đánh giá để bộ nhãn đầy đủ hơn |
| `details.<id>.metric_details` | Thông tin bổ sung tùy metric | Hiểu thành phần tạo nên điểm số |
| `failures` | Lỗi của các truy vấn riêng lẻ nếu có | Không kết luận từ điểm tổng thể khi một phần truy vấn không chạy thành công |

`took` hữu ích để xem truy vấn nào chậm trong lần đánh giá, nhưng không thay thế phép đo tải. Nó không cung cấp phân phối latency p50/p95/p99 và không mô phỏng đầy đủ số lượng người dùng đồng thời trong môi trường thật.

### 4.3. Xử lý tài liệu chưa được gán nhãn

Nếu một kết quả không có rating, tài liệu sẽ xuất hiện trong `unrated_docs`. Với Precision, tham số `ignore_unlabeled` điều khiển cách tính tài liệu chưa có nhãn:

- `false` (mặc định): xem tài liệu chưa gán nhãn là không liên quan.
- `true`: bỏ qua tài liệu chưa gán nhãn khi tính metric.

Không nên bật `ignore_unlabeled: true` chỉ để làm điểm số đẹp hơn. Hãy dùng nó khi có lý do rõ ràng về phạm vi nhãn, đồng thời theo dõi tỷ lệ tài liệu chưa gán nhãn. Trong bộ đánh giá hồi quy, hướng tốt hơn là bổ sung nhãn cho các tài liệu thường xuyên xuất hiện ở top kết quả.

## 5. Quy trình so sánh trước và sau tối ưu

Một lần đánh giá có thể tổ chức thành quy trình lặp lại sau. Mỗi lần chỉ thay đổi một nhóm yếu tố chính để có thể quy nguyên nhân khi kết quả thay đổi.

### Bước 1: Chốt baseline

Ghi lại phiên bản truy vấn, cấu hình index, analyzer, similarity, shard và dữ liệu được dùng. Lưu bộ truy vấn, nhãn relevance, metric, giá trị k và kết quả baseline. Nếu thay đổi index hoặc mapping, tạo baseline và candidate từ cùng một tập dữ liệu nguồn để tránh so sánh hai tập dữ liệu khác nhau.

### Bước 2: Đo hiệu năng baseline

Chạy benchmark với tải đại diện và lưu tối thiểu:

- Latency p50, p95 và p99 ở phía client hoặc công cụ benchmark.
- Throughput, thường biểu diễn bằng request/second.
- Tỷ lệ lỗi và timeout.
- CPU, heap, garbage collection, I/O đĩa và mức sử dụng tài nguyên liên quan.
- Phân loại truy vấn nhanh/chậm để nhận biết nhóm chịu ảnh hưởng.

Giữ điều kiện thử nghiệm ổn định: cùng phiên bản dữ liệu, phần cứng, số node, cấu hình concurrency, thời gian warm-up và trạng thái cache. Nếu cần đánh giá cả cache lạnh và cache ấm, chạy thành hai kịch bản riêng. Không trộn số đo của hai trạng thái vào cùng một kết luận.

### Bước 3: Thực hiện một thay đổi có giả thuyết rõ ràng

Ghi rõ thay đổi dự kiến giảm chi phí ở đâu và có thể ảnh hưởng relevance như thế nào. Ví dụ: “Giới hạn số shard theo tenant để giảm fan-out; cần kiểm tra tài liệu của tenant có còn được truy xuất đầy đủ và thứ hạng theo truy vấn phổ biến có ổn định không.”

Giữ nguyên các yếu tố khác trong khả năng có thể. Nếu đồng thời đổi analyzer, query boost, shard count và số lượng ứng viên, một lần đo không thể chỉ ra yếu tố nào tạo ra cải thiện hoặc hồi quy.

### Bước 4: Chạy lại bộ đánh giá relevance

Chạy cùng truy vấn, nhãn, metric và k trên candidate. Với thay đổi index, đảm bảo trường `_index` trong `ratings` trỏ tới index chứa tài liệu candidate; `_id` cũng phải xác định đúng tài liệu tương ứng. Nếu ID thay đổi trong quá trình tái lập index, cần ánh xạ ID cũ sang ID mới trước khi đánh giá.

So sánh điểm tổng thể và điểm theo từng truy vấn. Kiểm tra `failures`, `unrated_docs` và danh sách `hits`; một điểm trung bình tăng không đủ để kết luận nếu nhóm truy vấn quan trọng bị giảm mạnh.

### Bước 5: Chạy lại benchmark hiệu năng

Dùng đúng kịch bản đã đo baseline. Chạy nhiều lượt đủ để giảm ảnh hưởng của nhiễu và so sánh phân vị latency thay vì chỉ lấy một lần chạy nhanh nhất. Với hệ thống có tải biến động, nên dùng môi trường kiểm thử riêng hoặc khoảng thời gian có tải được kiểm soát.

### Bước 6: Đánh giá đánh đổi và quyết định

Đặt ngưỡng chấp nhận trước khi xem kết quả. Ví dụ:

- p95 phải giảm ít nhất 15%.
- nDCG@10 không được giảm quá 0,01 trên tập tổng thể.
- Không nhóm truy vấn nghiệp vụ quan trọng nào được giảm nDCG@10 quá 0,03.
- Tỷ lệ lỗi và timeout không tăng.

Các con số trên chỉ là ví dụ. Mỗi ứng dụng cần đặt ngưỡng dựa trên mục tiêu kinh doanh, mức độ nhạy cảm với relevance và độ nhiễu của phép đo. Nếu chất lượng giảm ngoài ngưỡng, hãy điều tra các truy vấn bị ảnh hưởng trước khi phát hành thay đổi.

```mermaid
flowchart TD
    A[Chốt dữ liệu, truy vấn và nhãn] --> B[Đo baseline: relevance và hiệu năng]
    B --> C[Thực hiện một thay đổi tối ưu]
    C --> D[Chạy lại _rank_eval]
    D --> E[Chạy benchmark tải]
    E --> F{Đạt ngưỡng chất lượng và hiệu năng?}
    F -->|Có| G[Lưu kết quả và tiếp tục kiểm thử]
    F -->|Không| H[Phân tích truy vấn hồi quy]
    H --> I[Điều chỉnh hoặc hoàn tác thay đổi]
    I --> C
```

## 6. Phân tích khi điểm xếp hạng giảm

Khi metric giảm, hãy bắt đầu từ các truy vấn có mức giảm lớn nhất thay vì lập tức sửa toàn bộ query. Dùng `details` để lấy ID truy vấn, sau đó xem thứ tự `hits` và rating tương ứng.

Một số mẫu hồi quy và hướng điều tra:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Precision giảm, Recall gần như giữ nguyên | Kết quả nhiễu chen vào top k | Kiểm tra boost, điều kiện filter, `minimum_should_match` và các nhánh `should` |
| Recall giảm rõ rệt | Tập ứng viên bị thu hẹp hoặc routing bỏ sót tài liệu | Kiểm tra routing, filter, giới hạn ứng viên, `terminate_after` và dữ liệu index |
| MRR giảm nhưng Precision@k ít đổi | Kết quả liên quan đầu tiên bị đẩy xuống dưới | Kiểm tra thứ tự boost, tie-break, rescore và mức độ ưu tiên trường |
| nDCG giảm | Tài liệu rating cao tụt xuống dưới tài liệu rating thấp | So sánh vị trí theo từng truy vấn, similarity, field boost và tín hiệu xếp hạng |
| Chỉ một nhóm truy vấn giảm | Thay đổi tác động mạnh đến một kiểu ý định hoặc trường dữ liệu | Phân nhóm theo loại truy vấn, danh mục, ngôn ngữ hoặc bộ lọc |
| Chất lượng tăng nhưng p95 xấu đi | Cải thiện relevance làm tăng chi phí scoring hoặc rescore | Kiểm tra số ứng viên, số shard, phần rescore và profile truy vấn trong môi trường kiểm thử |

Đối với một truy vấn cụ thể, thực hiện thêm các bước:

1. Chạy truy vấn baseline và candidate trên cùng dữ liệu, cùng kích thước top k.
2. So sánh `_id`, thứ tự và rating của từng hit; tập trung vào tài liệu có rating cao bị mất hoặc tụt hạng.
3. Kiểm tra điều kiện nào làm tài liệu bị loại khỏi tập ứng viên.
4. Dùng `explain` cho một tài liệu cụ thể khi cần hiểu vì sao tài liệu khớp và điểm được tính như thế nào.
5. Chỉ thay đổi một yếu tố, sau đó chạy lại bộ đánh giá để xác nhận nguyên nhân.

Không so sánh trực tiếp trị số `_score` giữa hai truy vấn khác nhau hoặc giữa hai phiên bản query rồi suy ra chất lượng. Hãy so sánh thứ tự và đối chiếu với nhãn relevance.

## 7. Đưa kiểm tra relevance vào quy trình phát triển

Khi bộ đánh giá đã ổn định, có thể đưa nó vào CI hoặc quy trình phát hành để phát hiện hồi quy sớm.

Một quy trình thực tế nên có các lớp sau:

1. **Kiểm tra nhanh theo pull request:** chạy tập truy vấn nhỏ, đại diện cho các luồng tìm kiếm cốt lõi. Chặn thay đổi nếu metric chính giảm vượt ngưỡng đã thống nhất.
2. **Kiểm tra đầy đủ trước phát hành:** chạy toàn bộ bộ đánh giá, phân tích theo nhóm truy vấn và lưu báo cáo baseline/candidate.
3. **Benchmark tải riêng:** chạy công cụ benchmark với concurrency và dữ liệu đại diện để đo latency, throughput và tài nguyên. Không coi `_rank_eval` là công cụ benchmark tải.
4. **Theo dõi sau phát hành:** theo dõi latency, lỗi, zero-result rate, hành vi click hoặc tín hiệu phản hồi phù hợp với sản phẩm. Dữ liệu production giúp phát hiện trường hợp bộ đánh giá offline chưa bao phủ.
5. **Cập nhật bộ đánh giá có kiểm soát:** thêm truy vấn mới và nhãn mới khi sản phẩm hoặc hành vi người dùng thay đổi; lưu phiên bản để kết quả giữa các lần chạy có thể giải thích được.

Nếu dùng query template, `_rank_eval` cho phép khai báo template rồi tham chiếu bằng `template_id` và `params` trong từng request. Cách này hữu ích khi nhiều truy vấn dùng chung cấu trúc Query DSL và chỉ khác giá trị đầu vào. Nó giúp bộ đánh giá phản ánh các mẫu truy vấn thực tế mà không phải lặp lại toàn bộ cấu trúc cho từng trường hợp.

Một báo cáo tối thiểu cho mỗi lần tối ưu nên lưu:

| Nhóm | Nội dung |
|---|---|
| Nhận diện | Mã thay đổi, commit, thời điểm, phiên bản Elasticsearch và cấu hình index |
| Phạm vi | Index hoặc data stream, tập dữ liệu, số lượng truy vấn và phiên bản relevance judgments |
| Cấu hình đánh giá | Metric, k, ngưỡng relevance, quy tắc xử lý tài liệu chưa gán nhãn |
| Chất lượng | Điểm tổng thể, điểm theo nhóm, các truy vấn giảm mạnh, số `unrated_docs` và `failures` |
| Hiệu năng | p50/p95/p99, throughput, tỷ lệ lỗi, tài nguyên và điều kiện benchmark |
| Quyết định | Chấp nhận, điều chỉnh hay hoàn tác; lý do và người chịu trách nhiệm |

## 8. Những sai lầm cần tránh

- **Chỉ nhìn điểm tổng thể:** một số truy vấn tăng mạnh có thể che khuất hồi quy ở luồng tìm kiếm quan trọng. Luôn xem điểm theo truy vấn và theo nhóm.
- **Thay đổi bộ nhãn giữa hai lần đo:** khi truy vấn, dữ liệu hoặc cách gán rating thay đổi, điểm baseline và candidate không còn so sánh trực tiếp được. Hãy cố định phiên bản bộ đánh giá trong một phép so sánh.
- **Chỉ gán nhãn kết quả baseline:** candidate có thể tìm thấy tài liệu tốt chưa được đánh giá. Hãy dùng pool kết quả từ nhiều cấu hình và xử lý `unrated_docs`.
- **Dùng một metric cho mọi ý định:** MRR phù hợp với truy vấn cần một đáp án đầu tiên; Recall phù hợp khi cần tìm đủ tài liệu; nDCG phù hợp khi có mức relevance khác nhau.
- **Bỏ qua trạng thái cache và tải:** một lần chạy nhanh do cache ấm không chứng minh thay đổi cải thiện hiệu năng dưới tải thật. Chuẩn hóa điều kiện benchmark.
- **Gộp nhiều thay đổi:** nếu thay query, analyzer, shard và rescore cùng lúc, rất khó tìm nguyên nhân của thay đổi điểm số.
- **Dùng `ignore_unlabeled` để che dữ liệu thiếu:** metric có thể tăng hoặc giảm theo cách xử lý nhãn chưa đầy đủ. Theo dõi số lượng tài liệu chưa gán nhãn và hoàn thiện bộ judgments.
- **Đánh đồng `took` với latency production:** `took` trong kết quả đánh giá là thời gian thực thi truy vấn riêng lẻ; cần benchmark tải để đo phân vị latency và concurrency.
- **Tối ưu theo tập test duy nhất:** tinh chỉnh lặp lại trên cùng bộ truy vấn có thể khiến hệ thống khớp với bộ test nhưng kém tổng quát. Giữ holdout và kiểm tra bằng tín hiệu production.

## 9. Bài thực hành

Giả sử một ứng dụng catalog có bộ đánh giá 100 truy vấn, nhãn relevance từ 0 đến 3 và metric chính là nDCG@10. Nhóm phát triển thay đổi cách giới hạn shard theo tenant để giảm thời gian tìm kiếm.

Hãy thực hiện các nhiệm vụ sau:

1. Chọn 10 truy vấn đại diện cho nhiều tenant, nhiều danh mục và cả truy vấn ít phổ biến. Giải thích vì sao 10 truy vấn này không chỉ là 10 truy vấn có tần suất cao nhất.
2. Chạy `_rank_eval` trên baseline và lưu `metric_score`, `details`, `unrated_docs` cùng `failures`.
3. Tạo candidate từ cùng dữ liệu nguồn, áp dụng routing mới và chạy lại cùng bộ đánh giá.
4. So sánh nDCG@10 tổng thể và theo từng nhóm tenant. Kiểm tra các tài liệu rating 3 bị mất khỏi top 10.
5. Chạy benchmark tải với cùng concurrency, warm-up và trạng thái cache; ghi p50/p95/p99, throughput và tỷ lệ lỗi.
6. Đề xuất quyết định phát hành dựa trên ngưỡng chất lượng và hiệu năng được thống nhất trước.

**Câu hỏi tự kiểm tra**

1. Vì sao không thể kết luận chất lượng xếp hạng tốt hơn chỉ vì `_score` của kết quả đầu tiên cao hơn?
2. Khi nào nên ưu tiên Recall@k thay vì Precision@k?
3. `unrated_docs` cho biết điều gì và nên xử lý ra sao trước khi tin vào kết quả đánh giá?
4. Vì sao `took` trong `_rank_eval` không đủ để kết luận p95 của hệ thống đã giảm?
5. Nếu nDCG tổng thể tăng nhưng nhóm truy vấn tên sản phẩm giảm mạnh, cần xem xét những dữ liệu nào trước khi phát hành?

## 10. Tài liệu tham khảo

- [Elasticsearch Reference: Ranking evaluation](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-rank-eval) — cách chuẩn bị query, relevance judgments, metric và đọc phản hồi `_rank_eval`.
- [Elasticsearch API: Evaluate ranked search results](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-rank-eval) — cú pháp request, tham số metric và cấu trúc phản hồi API.

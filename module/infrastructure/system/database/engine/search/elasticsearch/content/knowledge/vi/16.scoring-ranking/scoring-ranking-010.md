# Ranking Evaluation API và quy trình điều chỉnh chất lượng tìm kiếm

## 1. Vì sao cần đánh giá thứ hạng tìm kiếm?

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch hỗ trợ lập chỉ mục document, tìm kiếm toàn văn, phân tích dữ liệu, Query DSL, relevance scoring, aggregation, vector search và kết nối Java hoặc Spring Data Elasticsearch. Một truy vấn chạy thành công và trả về nhiều hit chưa có nghĩa là tìm kiếm tốt. Điều người dùng quan tâm là tài liệu hữu ích có xuất hiện hay không, xuất hiện ở vị trí nào và kết quả có phù hợp với nhu cầu thực tế của họ không.

Ví dụ cửa hàng có người dùng tìm `tai nghe chống ồn`. Hai truy vấn có thể cùng trả về 10 sản phẩm, nhưng:

- Truy vấn A đặt sản phẩm chống ồn tốt nhất ở vị trí đầu.
- Truy vấn B đặt loa Bluetooth, tai nghe có dây và phụ kiện lên trước; sản phẩm đúng nhu cầu nằm ở cuối trang.

Số lượng kết quả giống nhau nhưng chất lượng xếp hạng khác nhau. Muốn điều chỉnh analyzer, field boost, synonym, filter hoặc function score một cách có căn cứ, nhóm phát triển cần một bộ truy vấn đại diện và đánh giá relevance có nhãn.

**Ranking Evaluation API** (`_rank_eval`) của Elasticsearch nhận một tập search request cùng các document đã được đánh giá relevance, sau đó tính các chỉ số như Precision@k, Recall@k, Mean Reciprocal Rank, Discounted Cumulative Gain và Expected Reciprocal Rank.

Sau bài học, người học có thể:

1. Chuẩn bị tập truy vấn và relevance judgments đại diện cho người dùng.
2. Gọi `POST /{index}/_rank_eval` để đánh giá thứ hạng.
3. Chọn metric phù hợp với mục tiêu tìm kiếm.
4. Đọc `metric_score`, `details`, `hits`, `unrated_docs` và `failures`.
5. So sánh baseline với query candidate bằng cùng một tập đánh giá.
6. Điều chỉnh relevance theo từng thay đổi có kiểm soát và tránh tối ưu quá mức trên một vài truy vấn.
7. Kết hợp đánh giá offline với thử nghiệm online, theo dõi latency và phản hồi người dùng.

## 2. Ba thành phần của một bộ đánh giá

Đánh giá chất lượng tìm kiếm cần ba đầu vào:

1. **Corpus**: tập document mà hệ thống cần tìm kiếm, thường là một hoặc nhiều index/data stream.
2. **Search requests**: những truy vấn tiêu biểu người dùng thực sự nhập.
3. **Document ratings**: đánh giá mức độ liên quan của document đối với từng truy vấn.

Một bộ rating phải gắn với **mỗi truy vấn riêng biệt**. Cùng một document có thể rất liên quan với query A nhưng không liên quan với query B.

### 2.1. Query set phải đại diện cho nhu cầu thực

Không nên chỉ tạo query từ những từ khóa dễ match. Hãy lấy mẫu từ log tìm kiếm đã được xử lý quyền riêng tư và phân loại theo mục đích:

| Nhóm truy vấn | Ví dụ | Điều cần đánh giá |
| --- | --- | --- |
| Tìm chính xác sản phẩm | `tai nghe Sony WH-1000XM` | Tên model và mã sản phẩm có lên đầu không? |
| Tìm theo thuộc tính | `tai nghe chống ồn pin lâu` | Từ đồng nghĩa và thuộc tính có được hiểu đúng không? |
| Tìm rộng | `tai nghe bluetooth` | Kết quả có đa dạng nhưng vẫn đúng chủ đề không? |
| Tìm theo thương hiệu | `loa JBL chống nước` | Brand, category và nội dung có được kết hợp đúng không? |
| Truy vấn không dấu/lỗi gõ | `tai nghe chong on`, `tainghe` | Analyzer, synonym hoặc cơ chế sửa lỗi có hỗ trợ không? |
| Truy vấn không có kết quả | Một mã không tồn tại | Hệ thống có tránh trả kết quả không liên quan không? |
| Truy vấn dài/nhiều điều kiện | `tai nghe không dây chống ồn dưới 2 triệu` | Query có giữ đủ điều kiện và thứ tự ưu tiên không? |

Nên phân tầng tập test theo ngôn ngữ, loại intent, độ phổ biến, độ dài query và mức độ khó. Nếu chỉ lấy truy vấn phổ biến, những truy vấn dài hoặc hiếm nhưng quan trọng có thể bị bỏ sót.

### 2.2. Relevance judgments là nhãn theo query

Một cách đánh giá đơn giản dùng nhãn nhị phân:

| Rating | Ý nghĩa |
| ---: | --- |
| `0` | Không liên quan |
| `1` | Có liên quan |

Với tìm kiếm sản phẩm hoặc nội dung, thang điểm nhiều mức thường mô tả tốt hơn:

| Rating mẫu | Ý nghĩa nghiệp vụ |
| ---: | --- |
| `0` | Không đáp ứng nhu cầu |
| `1` | Có liên quan một phần, thiếu thuộc tính quan trọng |
| `2` | Phù hợp, có thể giải quyết nhu cầu |
| `3` | Rất phù hợp, đáp ứng chính xác ý định tìm kiếm |

Elasticsearch không áp đặt ý nghĩa nghiệp vụ của các mức rating. Đây là thang điểm do nhóm sản phẩm định nghĩa; API nhận giá trị integer và metric sử dụng chúng theo quy tắc riêng. Nếu dùng metric graded như DCG hoặc ERR, cần giữ thang điểm nhất quán giữa các query và khai báo `maximum_relevance` phù hợp khi dùng ERR.

### 2.3. Cách xây dựng nhãn đáng tin cậy

- Viết hướng dẫn đánh giá ngắn với ví dụ cho từng mức 0–3.
- Đưa query và nhu cầu người dùng cho người đánh giá, không chỉ đưa chuỗi từ khóa.
- Nếu có thể, để hai người đánh giá độc lập một phần tập dữ liệu rồi xử lý các trường hợp bất đồng.
- Ghi nhận phiên bản corpus, thời điểm lấy mẫu, phiên bản query và tiêu chí rating.
- Tách một tập holdout để kiểm tra khả năng tổng quát hóa sau khi tuning.
- Không coi click là nhãn relevance hoàn hảo: click còn bị ảnh hưởng bởi vị trí, hình ảnh, giá, thương hiệu, giao diện và khả năng hiển thị.

Rating là đánh giá theo nhu cầu của một query. Ví dụ một sản phẩm có giá rẻ có thể phù hợp với `tai nghe dưới 1 triệu`, nhưng không phù hợp với `tai nghe chống ồn tốt nhất`.

## 3. Cấu trúc Ranking Evaluation API

Endpoint có thể gọi ở cấp index:

```http
POST /products/_rank_eval
```

Hoặc đánh giá trên phạm vi index/data stream/alias được chỉ định. Tài khoản gọi cần quyền đọc (`read`) trên index mục tiêu. `_rank_eval` chạy các search request được gửi trong body và so kết quả với ratings đã cung cấp.

Một request cơ bản có hai phần:

- `requests`: danh sách query, ID của từng query và ratings của document.
- `metric`: metric cần tính cùng các tham số của metric đó.

Ví dụ cấu trúc:

```json
{
  "requests": [
    {
      "id": "headphones_query",
      "request": {
        "query": {
          "match": {
            "title": "noise cancelling headphones"
          }
        }
      },
      "ratings": [
        {
          "_index": "products",
          "_id": "p-101",
          "rating": 3
        },
        {
          "_index": "products",
          "_id": "p-102",
          "rating": 0
        }
      ]
    }
  ],
  "metric": {
    "mean_reciprocal_rank": {
      "k": 10,
      "relevant_rating_threshold": 2
    }
  }
}
```

Ý nghĩa:

| Thành phần | Vai trò |
| --- | --- |
| `id` | Định danh duy nhất của search request trong bộ đánh giá; được dùng làm key trong `details`. |
| `request` | Nội dung search request được đánh giá, thường chứa `query` và có thể có các tùy chọn search liên quan. |
| `ratings` | Danh sách document đã được gán relevance cho query này. |
| `_index` | Index chứa document được đánh giá; với data stream cần chỉ rõ backing index. |
| `_id` | ID document được đánh giá. |
| `rating` | Số nguyên biểu diễn relevance theo thang do ứng dụng định nghĩa. |
| `metric` | Chỉ số đánh giá và các tham số như `k`, threshold hoặc normalize. |

Rating không phải thuộc tính cố định của document. Nó là đánh giá document đối với **một query cụ thể**. Vì vậy, cùng `_id` có thể có rating khác nhau trong các phần tử `requests` khác nhau.

### 3.1. Metric k thay thế size thông thường

Các metric hỗ trợ `k` để giới hạn số kết quả dùng trong tính toán. Giá trị này đóng vai trò thay cho tham số `size` thông thường của query. Ví dụ `k: 10` nghĩa là đánh giá top 10 kết quả.

Khi so sánh hai query, hãy dùng cùng `k`, cùng tập request và cùng ratings. Nếu một lần chạy dùng top 5 còn lần khác dùng top 20, metric không còn so sánh cùng mục tiêu.

### 3.2. Giữ nhất quán search_type

API có thể nhận query parameter `search_type`:

| Giá trị | Cách tính term/document frequency | Đánh đổi |
| --- | --- | --- |
| `query_then_fetch` | Dùng thống kê cục bộ của shard | Thường nhanh hơn nhưng score có thể kém chính xác hơn khi dữ liệu phân bố không đều giữa shard. |
| `dfs_query_then_fetch` | Dùng thống kê toàn cục trên các shard | Thường chậm hơn nhưng scoring nhất quán hơn theo thống kê toàn index. |

Khi so sánh baseline và candidate, hãy giữ cùng `search_type`. Nếu đổi đồng thời query và search type, không thể xác định thay đổi score đến từ yếu tố nào.

### 3.3. Unlabeled khác với rating 0

Đây là điểm dễ gây sai lệch:

- Document có `rating: 0` là đã được đánh giá và xác định không liên quan.
- Document không xuất hiện trong `ratings` là **unlabeled**: chưa có kết luận.

Với Precision, tham số `ignore_unlabeled` điều khiển cách xử lý document chưa được gán nhãn:

- `false` (mặc định): xem document chưa có nhãn như không liên quan.
- `true`: bỏ qua document chưa được gán nhãn khi tính precision.

Response có thể liệt kê document chưa được đánh giá trong `unrated_docs`. Đây là danh sách hữu ích để bổ sung nhãn cho vòng đánh giá tiếp theo. Không nên mặc định coi mọi document chưa gán nhãn là không liên quan nếu bộ qrels chưa đầy đủ.

## 4. Các metric được hỗ trợ

Mỗi metric phản ánh một khía cạnh khác nhau của ranking. Chọn metric theo hành vi người dùng cần tối ưu; không có một con số duy nhất mô tả đầy đủ chất lượng tìm kiếm.

### 4.1. Precision at K (P@k)

Precision@k đo tỷ lệ document liên quan trong top k kết quả:

\[
P@k = \frac{\text{số document liên quan trong top k}}{k}
\]

Ví dụ top 5 có 4 document được đánh giá liên quan, P@5 = 0,8.

API:

```json
{
  "precision": {
    "k": 5,
    "relevant_rating_threshold": 2,
    "ignore_unlabeled": false
  }
}
```

`relevant_rating_threshold: 2` nghĩa là rating từ 2 trở lên được tính là liên quan. P@k dễ giải thích và phù hợp khi nhóm cần biết bao nhiêu kết quả trên trang đầu có ích.

Hạn chế: P@k không phân biệt vị trí của các kết quả liên quan trong top k. Một danh sách có kết quả liên quan ở vị trí 1 và một danh sách có kết quả liên quan ở vị trí k có thể có cùng precision.

### 4.2. Recall at K (R@k)

Recall@k đo tỷ lệ document liên quan đã tìm được trong top k so với tổng document liên quan đã biết:

\[
R@k = \frac{\text{số document liên quan trong top k}}{\text{tổng document liên quan đã được đánh giá}}
\]

Ví dụ có 8 document liên quan trong qrels và top 10 lấy được 4 document, R@10 = 0,5.

API:

```json
{
  "recall": {
    "k": 10,
    "relevant_rating_threshold": 2
  }
}
```

Recall hữu ích khi người dùng cần tìm được nhiều kết quả phù hợp, ví dụ tra cứu tài liệu hoặc danh mục lớn. Chất lượng recall phụ thuộc vào độ đầy đủ của relevance judgments: nếu nhiều document liên quan chưa được đánh giá, mẫu số không phản ánh toàn bộ corpus.

Giống precision, Recall@k không xét vị trí cụ thể của từng document trong top k.

### 4.3. Mean Reciprocal Rank (MRR)

MRR đánh giá vị trí của **kết quả liên quan đầu tiên**. Với một query, reciprocal rank là nghịch đảo vị trí của document liên quan đầu tiên:

\[
RR = \frac{1}{\text{rank của kết quả liên quan đầu tiên}}
\]

MRR là trung bình RR trên tất cả query:

\[
MRR = \frac{1}{N}\sum_{i=1}^{N} RR_i
\]

Ví dụ:

| Vị trí kết quả liên quan đầu tiên | Reciprocal rank |
| ---: | ---: |
| 1 | 1,00 |
| 2 | 0,50 |
| 3 | 0,33 |
| 5 | 0,20 |
| Không có trong top k | 0 |

API:

```json
{
  "mean_reciprocal_rank": {
    "k": 10,
    "relevant_rating_threshold": 2
  }
}
```

MRR phù hợp với truy vấn điều hướng hoặc câu hỏi mà người dùng thường chỉ cần tìm được một kết quả đúng đầu tiên. Nó không phản ánh đầy đủ chất lượng của nhiều kết quả liên quan sau vị trí đầu.

### 4.4. Discounted Cumulative Gain (DCG) và NDCG

DCG tính cả mức độ liên quan và vị trí. Document có rating cao ở đầu danh sách đóng góp nhiều điểm hơn document tương tự ở vị trí thấp.

Một dạng công thức DCG phổ biến:

\[
DCG@k = \sum_{i=1}^{k}\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

Trong đó `rel_i` là rating của document tại vị trí i. NDCG chuẩn hóa DCG theo thứ tự lý tưởng:

\[
NDCG@k = \frac{DCG@k}{IDCG@k}
\]

API dùng `dcg` với `normalize: true` để tính Normalized DCG:

```json
{
  "dcg": {
    "k": 10,
    "normalize": true
  }
}
```

NDCG phù hợp khi relevance có nhiều mức như 0, 1, 2, 3 và thứ tự kết quả quan trọng. Ví dụ kết quả rất phù hợp cần nằm trên kết quả chỉ phù hợp một phần.

### 4.5. Expected Reciprocal Rank (ERR)

ERR mô hình hóa hành vi người dùng xem kết quả từ trên xuống và dừng khi gặp tài liệu đáp ứng nhu cầu. Metric này dùng graded relevance; kết quả rất liên quan ở vị trí cao làm giảm cơ hội người dùng tiếp tục xem các kết quả sau.

API:

```json
{
  "expected_reciprocal_rank": {
    "maximum_relevance": 3,
    "k": 10
  }
}
```

`maximum_relevance` là tham số bắt buộc và phải bằng mức relevance cao nhất trong bộ judgments. ERR phù hợp với tìm kiếm câu trả lời hoặc điều hướng, khi người dùng có xu hướng dừng sau kết quả đáp ứng nhu cầu. Nó ít phù hợp hơn với tìm kiếm khảo sát, nơi người dùng muốn xem nhiều kết quả liên quan.

### 4.6. Chọn metric theo mục tiêu

| Mục tiêu sản phẩm | Metric nên xem xét |
| --- | --- |
| Nhiều kết quả trên trang đầu phải hữu ích | Precision@k |
| Tìm được càng nhiều tài liệu liên quan càng tốt | Recall@k |
| Một kết quả đúng đầu tiên phải xuất hiện sớm | MRR |
| Xếp hạng nhiều mức relevance, ưu tiên kết quả tốt ở đầu | NDCG@k |
| Người dùng thường dừng khi gặp một câu trả lời đủ tốt | ERR |

Trong thực tế nên theo dõi nhiều metric song song. Ví dụ tăng P@5 có thể làm R@20 giảm nếu query trở nên quá chặt. Một thay đổi relevance tốt phải cân bằng các mục tiêu, không chỉ tối đa hóa một metric bất kể trải nghiệm người dùng.

## 5. Đọc response của _rank_eval

Response thành công có các thành phần quan trọng:

| Thành phần | Ý nghĩa |
| --- | --- |
| `metric_score` | Điểm tổng thể của metric đã chọn trên bộ request. |
| `details` | Kết quả riêng cho từng query, key theo `id` của request. |
| `details.*.metric_score` | Điểm metric đóng góp cho query đó. |
| `details.*.took` | Thời gian chạy search request của query, tính bằng millisecond. |
| `details.*.hits` | Danh sách hit cùng rating được cung cấp. |
| `details.*.unrated_docs` | Document được trả về nhưng không có rating. |
| `details.*.metric_details` | Thông tin chi tiết của metric, ví dụ số document liên quan được lấy. |
| `failures` | Các query có lỗi khi thực thi hoặc đánh giá, nếu có. |

Không chỉ đọc `metric_score` tổng. Hãy xem `details` để tìm query nào bị giảm chất lượng. Một điểm trung bình tốt có thể che khuất một nhóm query quan trọng có kết quả rất kém.

Nếu `unrated_docs` có nhiều phần tử, bộ judgments có thể chưa bao phủ đủ kết quả mà hệ thống trả về. Bổ sung rating cho những document này, sau đó chạy lại để giảm sự không chắc chắn.

`took` trong details là thời gian chạy search request tương ứng trong phép đánh giá. Đây là tín hiệu tham khảo cho latency, không thay thế benchmark hiệu năng thực tế dưới tải đồng thời, cache và phân bố dữ liệu production.

## 6. Quy trình điều chỉnh chất lượng tìm kiếm

Một quy trình tuning có thể lặp lại:

```mermaid
flowchart TD
    A["Thu thập query đại diện"] --> B["Tạo relevance judgments"]
    B --> C["Đóng băng test suite và corpus"]
    C --> D["Chạy baseline _rank_eval"]
    D --> E["Phân tích lỗi theo query/intent"]
    E --> F["Thay đổi một yếu tố ranking"]
    F --> G["Chạy candidate trên cùng test suite"]
    G --> H{"Metric và lỗi theo nhóm có tốt hơn?"}
    H -->|"Không"| I["Rollback hoặc thử giả thuyết khác"]
    I --> F
    H -->|"Có"| J["Kiểm tra holdout và latency"]
    J --> K["Canary / A-B test"]
    K --> L["Theo dõi KPI và phản hồi"]
    L --> E
```

### 6.1. Thu thập truy vấn đại diện

Chọn query từ log thực tế, loại bỏ thông tin nhận dạng không cần thiết và phân tầng theo:

- Tần suất: phổ biến, trung bình và long-tail.
- Intent: tìm chính xác, khám phá, theo thuộc tính, điều hướng.
- Ngôn ngữ và cách viết: có dấu, không dấu, lỗi gõ, từ viết tắt.
- Chất lượng hiện tại: zero result, click thấp, reformulation nhiều, kết quả bị bỏ qua.
- Tầm quan trọng kinh doanh: sản phẩm/danh mục trọng điểm, nhưng không để doanh thu thay thế relevance.

Không để tập test chỉ gồm các query đã biết cách xử lý. Một bộ đánh giá cần có những tình huống khó để phát hiện regression.

### 6.2. Đóng băng baseline

Ghi lại:

- Phiên bản index/mapping/analyzer và dữ liệu.
- Query DSL hoặc search template đang chạy.
- Tham số metric và `k`.
- Bộ query và ratings.
- Kết quả tổng thể, kết quả từng query và latency.

Nếu corpus thay đổi lớn giữa hai lần đánh giá, metric có thể thay đổi dù query không đổi. Khi cần so sánh công bằng, giữ corpus ổn định hoặc ghi rõ snapshot/version dữ liệu.

### 6.3. Chẩn đoán trước khi thay đổi

Với mỗi query bị điểm thấp:

1. Kiểm tra kết quả top k và ratings tương ứng.
2. Xác định document liên quan không được tìm thấy hay được tìm thấy nhưng xếp hạng thấp.
3. Kiểm tra analyzer/tokenization, field được query, synonym và mapping.
4. Dùng `_explain` cho một document cụ thể để hiểu score.
5. Kiểm tra filter có loại nhầm document không.
6. Xác định lỗi là recall, precision, vị trí ranking hay dữ liệu nguồn.

Không điều chỉnh boost khi vấn đề thực sự là document không được index hoặc analyzer không tạo term phù hợp.

### 6.4. Thay đổi từng yếu tố

Các hướng điều chỉnh thường gặp:

| Vấn đề quan sát | Giả thuyết cần thử |
| --- | --- |
| Tiêu đề chính xác không lên đầu | Tăng boost field title hoặc thêm exact-match signal có kiểm soát. |
| Tìm từ đồng nghĩa không ra kết quả | Kiểm tra synonym set/analyzer và query expansion. |
| Query quá rộng | Điều chỉnh `operator`, `minimum_should_match`, field set hoặc filter. |
| Tên model bị chìm dưới mô tả dài | Thêm tín hiệu exact identifier/keyword hoặc ưu tiên field mã. |
| Kết quả cũ được xếp cao | Kiểm tra freshness signal và function score/decay theo thời gian. |
| Sản phẩm hết hàng xuất hiện đầu | Thêm business filter hoặc tín hiệu tồn kho theo đúng yêu cầu sản phẩm. |
| Một loại document lấn át loại khác | Xem xét boost, diversification hoặc rule theo intent. |

Mỗi lần chỉ thay đổi một giả thuyết chính. Nếu cùng lúc đổi analyzer, synonym, field boost và function score, nhóm sẽ khó xác định yếu tố nào tạo ra cải thiện hoặc regression.

### 6.5. So sánh candidate trên cùng test suite

Chạy baseline và candidate với:

- Cùng index/corpus hoặc snapshot dữ liệu.
- Cùng query IDs và ratings.
- Cùng metric, threshold, `k` và chính sách unlabeled.
- Cùng cấu hình phân trang và các tham số search có ảnh hưởng ranking.

Chỉ khác query được thử nghiệm. Ghi lại chênh lệch metric tổng và từng query. Nếu metric tăng nhưng một nhóm query quan trọng giảm mạnh, chưa nên kết luận candidate tốt hơn.

### 6.6. Holdout và thử nghiệm online

Tập đánh giá offline có thể bị overfit nếu nhóm thử nhiều boost dựa trên cùng một số query. Giữ một tập holdout chưa dùng trong tuning để kiểm tra candidate cuối.

Sau offline evaluation:

- Triển khai canary hoặc A/B test có kiểm soát.
- Theo dõi click-through, query reformulation, zero-result rate, conversion hoặc task success tùy mục tiêu.
- Theo dõi latency p50/p95/p99, lỗi và chi phí tài nguyên.
- Phân tích theo intent/locale thay vì chỉ nhìn số trung bình.
- Có phương án rollback khi chất lượng hoặc hiệu năng xấu đi.

Offline judgments và online behavior bổ sung cho nhau. Metric offline giúp kiểm soát relevance trên tập query có nhãn; thử nghiệm online cho thấy hành vi thực tế trong giao diện và bối cảnh sử dụng.

## 7. Các cách điều chỉnh relevance trong Query DSL

`_rank_eval` không tự tối ưu query. Nó đo chất lượng của những search request mà ứng dụng gửi. Nhóm phát triển phải sửa query hoặc dữ liệu rồi chạy lại evaluation.

### 7.1. Boost field quan trọng

Ví dụ ưu tiên title hơn description:

```json
{
  "query": {
    "multi_match": {
      "query": "tai nghe chống ồn",
      "fields": [
        "title^3",
        "description"
      ],
      "type": "best_fields"
    }
  }
}
```

Boost làm thay đổi score tương đối; `title^3` không có nghĩa kết quả chắc chắn liên quan gấp ba lần. Hãy đánh giá bằng query set có nhãn.

### 7.2. Tách điều kiện bắt buộc và tín hiệu ưu tiên

Ví dụ chỉ lấy sản phẩm đang hoạt động, đồng thời ưu tiên match ở title:

```json
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe chống ồn",
            "fields": [
              "title^3",
              "description"
            ]
          }
        }
      ],
      "filter": [
        {
          "term": {
            "active": true
          }
        }
      ],
      "should": [
        {
          "term": {
            "brand": {
              "value": "sony",
              "boost": 1.5
            }
          }
        }
      ]
    }
  }
}
```

Trong ví dụ này filter trạng thái không đóng góp score. Clause `should` tăng điểm cho brand khi có match; do đã có `must`, `should` mặc định là tín hiệu tăng hạng, không bắt buộc document phải thuộc brand Sony.

### 7.3. Tín hiệu nghiệp vụ và function score

Khi cần kết hợp relevance văn bản với tín hiệu nghiệp vụ như độ phổ biến hoặc độ mới, có thể dùng `function_score`. Ví dụ dưới đây minh họa decay theo thời gian:

```json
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
              "scale": "30d",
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

Freshness không phải lúc nào cũng đồng nghĩa relevance. Với query tìm model cụ thể, sản phẩm cũ nhưng đúng model có thể hữu ích hơn sản phẩm mới nhưng sai. Vì vậy, chỉ thêm decay khi intent và dữ liệu cho thấy độ mới thực sự quan trọng; đánh giá cả nhóm query chịu ảnh hưởng.

### 7.4. Dùng Explain API để hiểu một kết quả cụ thể

```http
GET /products/_explain/p-101
{
  "query": {
    "multi_match": {
      "query": "tai nghe chống ồn",
      "fields": [
        "title^3",
        "description"
      ]
    }
  }
}
```

Explain API cho biết vì sao document match và các thành phần đóng góp vào score. Dùng nó để chẩn đoán một vài document cụ thể; không gọi cho mọi hit trong traffic production vì response và chi phí xử lý lớn.

## 8. Template-based ranking evaluation

Nếu nhiều query dùng chung cấu trúc search template và chỉ khác tham số, `_rank_eval` hỗ trợ khai báo `templates`, sau đó mỗi request tham chiếu bằng `template_id` và truyền `params`.

Ví dụ:

```json
{
  "templates": [
    {
      "id": "product_text_search",
      "template": {
        "inline": {
          "query": {
            "multi_match": {
              "query": "{{query_string}}",
              "fields": [
                "title^3",
                "description"
              ]
            }
          }
        }
      }
    }
  ],
  "requests": [
    {
      "id": "headphones_query",
      "template_id": "product_text_search",
      "params": {
        "query_string": "tai nghe chống ồn"
      },
      "ratings": [
        {
          "_index": "products",
          "_id": "p-101",
          "rating": 3
        }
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
```

Template-based evaluation tránh lặp lại cùng cấu trúc query trong bộ test. Có thể tham chiếu stored search template đã lưu trên cluster bằng ID template thay cho inline definition. Khi template thay đổi, phải ghi lại phiên bản để biết bộ đánh giá đã chạy với logic nào.

## 9. Thực hành REST API: đánh giá tìm kiếm sản phẩm

Bài lab dùng index riêng `lab_search_rank_010`. Chạy riêng request `HEAD` trước. Chỉ chạy `PUT` nếu index chưa tồn tại; nếu tên đã được sử dụng bởi người khác, chọn tên khác và thay nhất quán trong mọi request. Các thao tác tạo/xóa chỉ dành cho môi trường học tập.

### Bước 1 — Kiểm tra và tạo index

```http
HEAD /lab_search_rank_010
```

Nếu index chưa tồn tại:

```http
PUT /lab_search_rank_010
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text",
        "analyzer": "standard"
      },
      "description": {
        "type": "text",
        "analyzer": "standard"
      },
      "category": {
        "type": "keyword"
      },
      "active": {
        "type": "boolean"
      },
      "price": {
        "type": "long"
      }
    }
  }
}
```

Lab dùng một shard và không có replica để chạy trên môi trường một node. Production cần thiết kế shard/replica theo tải và yêu cầu khả dụng.

### Bước 2 — Index năm sản phẩm mẫu

```http
PUT /lab_search_rank_010/_doc/p-101?refresh=wait_for
{
  "product_id": "p-101",
  "title": "Tai nghe Bluetooth chống ồn chủ động",
  "description": "Tai nghe ANC có micro khử tiếng ồn và pin 30 giờ",
  "category": "audio",
  "active": true,
  "price": 2500000
}

PUT /lab_search_rank_010/_doc/p-102?refresh=wait_for
{
  "product_id": "p-102",
  "title": "Tai nghe chụp tai không dây",
  "description": "Chống ồn chủ động ANC, kết nối Bluetooth và pin 40 giờ",
  "category": "audio",
  "active": true,
  "price": 1800000
}

PUT /lab_search_rank_010/_doc/p-103?refresh=wait_for
{
  "product_id": "p-103",
  "title": "Loa Bluetooth chống nước",
  "description": "Loa di động chống nước, âm bass mạnh và pin lâu",
  "category": "audio",
  "active": true,
  "price": 1200000
}

PUT /lab_search_rank_010/_doc/p-104?refresh=wait_for
{
  "product_id": "p-104",
  "title": "Tai nghe có dây stereo",
  "description": "Tai nghe dây có micro, đệm tai mềm",
  "category": "audio",
  "active": true,
  "price": 350000
}

PUT /lab_search_rank_010/_doc/p-105?refresh=wait_for
{
  "product_id": "p-105",
  "title": "Bàn phím cơ không dây",
  "description": "Bàn phím Bluetooth dành cho góc làm việc",
  "category": "accessories",
  "active": true,
  "price": 950000
}
```

Các ID cố định giúp chạy lại request ghi mà không tạo document trùng. `refresh=wait_for` giúp dữ liệu sẵn sàng cho bước search của lab; không nên ép refresh theo từng document trong ingest workload production.

### Bước 3 — Xem baseline search

```http
GET /lab_search_rank_010/_search
{
  "query": {
    "multi_match": {
      "query": "tai nghe chống ồn",
      "fields": [
        "title^3",
        "description"
      ]
    }
  }
}
```

Quan sát `_id`, `_score`, title và description. Đây là baseline cần ghi lại trước khi thay đổi boost hoặc query logic.

### Bước 4 — Chuẩn bị query set và ratings

Bộ test có ba query đại diện. Thang rating của lab:

- `3`: rất phù hợp.
- `2`: phù hợp.
- `1`: liên quan một phần.
- `0`: không liên quan.

Các ratings dưới đây là judgments giả lập để thực hành API; trong dự án thật, nhãn phải được đánh giá theo nhu cầu người dùng.

| Query ID | Query | p-101 | p-102 | p-103 | p-104 | p-105 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `noise_cancel` | `tai nghe chống ồn` | 3 | 2 | 0 | 1 | 0 |
| `waterproof_speaker` | `loa bluetooth chống nước` | 0 | 0 | 3 | 0 | 0 |
| `long_battery_headset` | `tai nghe chụp tai pin lâu` | 1 | 3 | 0 | 0 | 0 |

Mỗi query có một bộ ratings riêng, kể cả khi cùng document xuất hiện ở nhiều query.

### Bước 5 — Chạy NDCG@5 với _rank_eval

```http
POST /lab_search_rank_010/_rank_eval
{
  "requests": [
    {
      "id": "noise_cancel",
      "request": {
        "query": {
          "multi_match": {
            "query": "tai nghe chống ồn",
            "fields": [
              "title^3",
              "description"
            ]
          }
        }
      },
      "ratings": [
        { "_index": "lab_search_rank_010", "_id": "p-101", "rating": 3 },
        { "_index": "lab_search_rank_010", "_id": "p-102", "rating": 2 },
        { "_index": "lab_search_rank_010", "_id": "p-103", "rating": 0 },
        { "_index": "lab_search_rank_010", "_id": "p-104", "rating": 1 },
        { "_index": "lab_search_rank_010", "_id": "p-105", "rating": 0 }
      ]
    },
    {
      "id": "waterproof_speaker",
      "request": {
        "query": {
          "multi_match": {
            "query": "loa bluetooth chống nước",
            "fields": [
              "title^3",
              "description"
            ]
          }
        }
      },
      "ratings": [
        { "_index": "lab_search_rank_010", "_id": "p-101", "rating": 0 },
        { "_index": "lab_search_rank_010", "_id": "p-102", "rating": 0 },
        { "_index": "lab_search_rank_010", "_id": "p-103", "rating": 3 },
        { "_index": "lab_search_rank_010", "_id": "p-104", "rating": 0 },
        { "_index": "lab_search_rank_010", "_id": "p-105", "rating": 0 }
      ]
    },
    {
      "id": "long_battery_headset",
      "request": {
        "query": {
          "multi_match": {
            "query": "tai nghe chụp tai pin lâu",
            "fields": [
              "title^3",
              "description"
            ]
          }
        }
      },
      "ratings": [
        { "_index": "lab_search_rank_010", "_id": "p-101", "rating": 1 },
        { "_index": "lab_search_rank_010", "_id": "p-102", "rating": 3 },
        { "_index": "lab_search_rank_010", "_id": "p-103", "rating": 0 },
        { "_index": "lab_search_rank_010", "_id": "p-104", "rating": 0 },
        { "_index": "lab_search_rank_010", "_id": "p-105", "rating": 0 }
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

Metric `dcg` với `normalize: true` trả về NDCG@5. Kết quả có metric tổng và `details` cho từng query ID. Không đặt trước một giá trị score kỳ vọng vì kết quả phụ thuộc thứ tự hit thực tế, analyzer, phiên bản Elasticsearch và cấu hình index.

### Bước 6 — Chạy Precision@3

Dùng cùng query set và ratings ở bước 5, đổi phần metric thành:

```json
{
  "precision": {
    "k": 3,
    "relevant_rating_threshold": 2,
    "ignore_unlabeled": false
  }
}
```

Với threshold 2, document có rating 2 hoặc 3 được tính là liên quan. `ignore_unlabeled: false` khiến document trả về nhưng chưa có rating bị tính như không liên quan; trong lab, cả năm document đều đã được gán nhãn cho từng query.

### Bước 7 — So sánh candidate boost

Giả sử giả thuyết cần kiểm tra là title nên có trọng số cao hơn. Tạo candidate query bằng cách đổi:

```json
{
  "multi_match": {
    "query": "tai nghe chống ồn",
    "fields": [
      "title^5",
      "description"
    ]
  }
}
```

Chạy lại **toàn bộ** ba query với cùng ratings và cùng metric NDCG@5. Chỉ khác boost title từ `3` thành `5`. So sánh:

- `metric_score` tổng thể.
- `details.noise_cancel.metric_score`.
- `details.waterproof_speaker.metric_score`.
- `details.long_battery_headset.metric_score`.
- Danh sách `hits` và `unrated_docs`.

Nếu NDCG tăng ở query chống ồn nhưng giảm ở query loa, thay đổi có thể đang ưu tiên title theo cách làm hại một intent khác. Không kết luận chỉ dựa vào query được dùng để tạo giả thuyết.

### Bước 8 — Xem chi tiết và bổ sung nhãn

Trong response, kiểm tra:

- `metric_score`: chất lượng tổng thể của metric.
- `details`: đóng góp từng query.
- `hits`: thứ tự kết quả cùng rating đã gán.
- `unrated_docs`: những document được trả về nhưng chưa có rating.
- `failures`: request nào không chạy được và lý do.

Nếu có `unrated_docs`, bổ sung judgments rồi chạy lại. Nếu có `failures`, sửa request hoặc mapping trước khi so sánh candidate.

### Bước 9 — Dọn index lab

Kiểm tra số lượng và mapping:

```http
GET /lab_search_rank_010/_count
GET /lab_search_rank_010/_mapping
```

Chỉ xóa sau khi xác nhận index chứa đúng dữ liệu thực hành của mình và không còn cần đối chiếu:

```http
DELETE /lab_search_rank_010
```

Lệnh này xóa toàn bộ index lab và document mẫu. Không dùng wildcard, không xóa index ứng dụng hoặc data directory/Docker volume để dọn bài học.

## 10. Những lỗi thường gặp khi đánh giá

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Metric tăng nhưng người dùng không hài lòng | Test query không đại diện hoặc rating không đúng nhu cầu | Bổ sung query thực, phân tầng intent và xem lại hướng dẫn gán nhãn. |
| P@k cao nhưng kết quả đúng nằm ở cuối top k | Precision không xét thứ tự vị trí bên trong top k | Theo dõi MRR hoặc NDCG. |
| Recall thấp | Query quá chặt, thiếu synonym, filter loại nhầm hoặc qrels chưa đầy đủ | Kiểm tra recall theo query và độ bao phủ judgments. |
| NDCG thấp dù có nhiều kết quả đúng | Document relevance cao nằm ở vị trí thấp | Phân tích boost, field match, analyzer và scoring. |
| Nhiều `unrated_docs` | Chưa gán nhãn cho document hệ thống trả về | Bổ sung ratings hoặc chọn chính sách unlabeled rõ ràng. |
| `failures` có query | Query body/template không hợp lệ hoặc index thiếu | Kiểm tra lỗi cụ thể của từng query trước khi so sánh metric. |
| Baseline và candidate khó so sánh | Khác corpus, metric, `k` hoặc ratings | Cố định toàn bộ đầu vào, chỉ thay yếu tố đang thử. |
| Một query cải thiện, nhóm khác giảm | Tuning quá mức theo query đơn lẻ | Phân tích theo intent/locale và dùng holdout. |
| Offline tốt nhưng online xấu | UI, latency, giá, tồn kho hoặc hành vi thực khác với judgments | Kết hợp A/B test và KPI online. |
| `_rank_eval` chạy chậm | Bộ query lớn, query phức tạp hoặc corpus lớn | Chia batch hợp lý, đo từng query và tối ưu query trước. |

### 10.1. Không dùng _score như xác suất

`_score` thể hiện độ phù hợp tương đối theo query và scoring configuration. Nó không phải xác suất document đúng. Không nên so trực tiếp `_score` của hai query khác nhau như thể chúng nằm trên cùng một thang đo.

Đánh giá ranking dựa trên thứ tự hit và relevance judgments, không chỉ nhìn số score. Dùng `_explain` để hiểu một document cụ thể, sau đó dùng `_rank_eval` để đánh giá cả bộ truy vấn.

### 10.2. Không tối ưu trên một query

Nếu boost title làm một query nổi bật hơn nhưng nhiều query khác giảm, hệ thống có thể đang overfit. Luôn xem điểm từng query, từng nhóm intent và tập holdout trước khi chấp nhận thay đổi.

### 10.3. Phân biệt lỗi ranking và lỗi dữ liệu

Nếu document không có trong index, analyzer đã loại term quan trọng hoặc mapping sai kiểu, thay đổi boost không thể khắc phục gốc vấn đề. Hãy kiểm tra ingestion, mapping, analyzer và dữ liệu trước khi tuning score.

## 11. Checklist trước khi đưa thay đổi ranking lên production

1. Tập query có đại diện cho traffic, intent, ngôn ngữ và long-tail không?
2. Ratings được gán theo nhu cầu cụ thể của từng query không?
3. Thang relevance có hướng dẫn rõ và được dùng nhất quán không?
4. Baseline và candidate dùng cùng corpus, query set, ratings, metric và `k` không?
5. Đã xem metric tổng thể và từng query/nhóm chưa?
6. Đã kiểm tra `unrated_docs` và `failures` chưa?
7. Thay đổi có cải thiện tập holdout không?
8. Latency p95/p99, lỗi và chi phí tài nguyên có nằm trong ngưỡng không?
9. Đã thử canary/A-B test và xác định KPI online chưa?
10. Có thể rollback query/template hoặc cấu hình nếu chất lượng giảm không?
11. Đã ghi lại phiên bản query, mapping, analyzer và judgments để tái lập kết quả chưa?

## 12. Bài tập củng cố

1. **Tạo qrels:** chọn 10 query tìm sản phẩm, gán rating 0–3 cho tối thiểu 5 document mỗi query. Giải thích nhu cầu người dùng của từng query.
2. **So metric:** chạy Precision@5, Recall@5, MRR@10 và NDCG@10 trên cùng test suite. Vì sao thứ hạng có thể cải thiện NDCG nhưng precision không đổi?
3. **Unlabeled:** bỏ rating của một document có trong top k. So sánh Precision với `ignore_unlabeled: false` và `true`.
4. **Tuning boost:** so sánh `title^1`, `title^3` và `title^5`. Ghi metric tổng, metric từng query và các regression.
5. **Synonym:** bổ sung synonym cho một nhóm truy vấn. Xác định query nào cải thiện recall, query nào bị tăng false positive.
6. **Template:** chuyển các request có cùng cấu trúc sang template-based evaluation và truyền query qua `params`.
7. **Holdout:** chia bộ judgments thành tuning set và holdout set. Giải thích vì sao không nên chọn boost chỉ theo tuning set.
8. **Online experiment:** đề xuất A/B test có guardrail cho latency, zero-result rate và conversion/task success.

**Tiêu chí hoàn thành:** người học xây dựng được query set và relevance judgments, gọi đúng `_rank_eval`, giải thích được P@k/R@k/MRR/NDCG/ERR, phân tích response, so sánh baseline/candidate công bằng và trình bày được quy trình tuning có holdout cùng kiểm chứng online.

## 13. Tài liệu tham khảo chính thức

- [Elastic — Ranking evaluation](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-rank-eval)
- [Elastic — Evaluate ranked search results API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-rank-eval)
- [Elastic — Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query)
- [Elastic — Function score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-function-score-query)
- [Elastic — Explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-explain)

Tham số metric, cấu trúc response và hành vi API cần được đối chiếu với **phiên bản Elasticsearch đang chạy**. Bộ judgments chỉ là ước lượng có kiểm soát về nhu cầu người dùng; hãy kết hợp offline evaluation với thử nghiệm và theo dõi production trước khi phát hành thay đổi ranking.

# BM25, tần suất từ, độ hiếm và chuẩn hóa độ dài trường

## 1. Vì sao hai document cùng khớp lại có thứ hạng khác nhau?

Giả sử người dùng tìm kiếm `"elasticsearch performance"` trong một kho tài liệu kỹ thuật. Có ba bài viết:

- Bài A: tiêu đề “Elasticsearch Performance Tuning”, nội dung tập trung vào tối ưu Elasticsearch.
- Bài B: tiêu đề “Performance tips”, nội dung chỉ nhắc Elasticsearch một lần.
- Bài C: tiêu đề “Elasticsearch”, nội dung rất dài và lặp từ performance nhiều lần.

Cả ba document có thể khớp truy vấn, nhưng bài nào nên đứng đầu? Một hệ thống chỉ kiểm tra “có chứa từ khóa hay không” không đủ để xếp hạng tốt. Elasticsearch cần một mô hình tính điểm để đánh giá mức độ liên quan tương đối giữa document và query.

Mặc định, Elasticsearch sử dụng **Okapi BM25** làm similarity cho các field hỗ trợ scoring. BM25 dựa trên ba tín hiệu chính:

1. **Term Frequency (TF):** từ truy vấn xuất hiện bao nhiêu lần trong field của document.
2. **Inverse Document Frequency (IDF):** từ đó phổ biến hay hiếm trong tập document.
3. **Field Length Normalization:** tần suất từ được điều chỉnh theo độ dài field, để một từ xuất hiện trong field ngắn có thể có ý nghĩa hơn so với cùng số lần xuất hiện trong field rất dài.

BM25 là một mô hình thống kê cho **relevance của văn bản**. Nó không hiểu ngữ nghĩa như con người, không tự biết sản phẩm nào bán chạy hơn và cũng không phải xác suất document đúng. Muốn kết hợp tín hiệu nghiệp vụ như độ mới, popularity hoặc chất lượng, cần thiết kế thêm query boost, function score hoặc một bước reranking.

Bài thuộc chương **Điểm và xếp hạng** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Nội dung nối full-text search, analyzer, Query DSL, multi-field scoring, field mapping, shard và đánh giá chất lượng tìm kiếm.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cách BM25 kết hợp TF, IDF và độ dài field.
2. Đọc và diễn giải công thức BM25 cùng các tham số `k1` và `b`.
3. Hiểu vai trò của norms trong việc lưu thông tin chuẩn hóa độ dài.
4. Nhận biết ảnh hưởng của analyzer, stop words, synonyms và mapping lên điểm.
5. Hiểu vì sao điểm có thể khác giữa các shard hoặc replica.
6. Dùng `_explain`, `profile` và Term Vectors để chẩn đoán scoring.
7. Điều chỉnh similarity, field boost và tín hiệu nghiệp vụ có kiểm soát.
8. Xây bộ query đánh giá relevance thay vì chỉ nhìn một vài kết quả.

## 2. Từ văn bản đến điểm relevance

Trước khi BM25 tính điểm, Elasticsearch phải phân tích query và document thành token. Với field `text`, analyzer thường gồm character filters, tokenizer và token filters.

Ví dụ:

```text
Document:
"Elasticsearch improves search performance"

Analyzer (minh họa):
elasticsearch
improves
search
performance

Query:
"search performance"

Query analyzer:
search
performance
```

Các token query được so với inverted index. BM25 đánh giá từng term phù hợp trong field rồi tổng hợp thành điểm. Vì vậy, thay đổi analyzer có thể làm thay đổi:

- Token nào được index và token nào được tìm.
- Tần suất term trong một document.
- Số document chứa term đó.
- Độ dài field được dùng trong normalization.
- Số term đóng góp vào score.

Một ví dụ: nếu analyzer bỏ stop word `the`, từ này không còn đóng góp vào BM25. Nếu synonym filter mở rộng một query thành nhiều term/nhánh, số tín hiệu scoring có thể thay đổi. Nếu dùng stemming, nhiều biến thể từ có thể được chuẩn hóa về cùng một token.

**BM25 không chấm điểm trên chuỗi ký tự thô.** Nó chấm điểm các term được tạo ra bởi quá trình phân tích và các query clause mà Query DSL xây dựng.

## 3. Ba thành phần của BM25

### 3.1. Term Frequency — TF

Term Frequency biểu diễn số lần một term xuất hiện trong field của document. Ký hiệu thường dùng:

\[
f(t,d)
\]

Trong đó:

- \(t\): term đang xét.
- \(d\): document.
- \(f(t,d)\): số lần term \(t\) xuất hiện trong field của document \(d\).

Ví dụ, nếu term `elasticsearch` xuất hiện:

| Document | Số lần xuất hiện |
|---|---:|
| A | 1 |
| B | 3 |
| C | 12 |

Nếu mọi yếu tố khác giống nhau, document có term xuất hiện nhiều hơn thường có tín hiệu liên quan mạnh hơn. Nhưng BM25 **không tăng điểm tuyến tính mãi theo số lần lặp**. Nó dùng TF saturation: những lần xuất hiện đầu tiên có đóng góp lớn hơn các lần lặp tiếp theo.

Ví dụ trực giác:

- Từ xuất hiện 1 lần: có tín hiệu.
- Từ tăng từ 1 lên 2 lần: điểm có thể tăng đáng kể.
- Từ tăng từ 20 lên 21 lần: phần điểm tăng thêm thường nhỏ hơn nhiều.

Điều này tránh việc một document lặp một từ khóa hàng trăm lần luôn đứng đầu chỉ vì số lần lặp lớn.

### 3.2. Inverse Document Frequency — IDF

IDF đo mức độ hiếm của term trong tập document của field. Một từ xuất hiện trong gần như mọi document thường ít phân biệt kết quả; một từ hiếm có thể giúp nhận diện document cụ thể hơn.

Ký hiệu:

\[
N = \text{số document có field}
\]
\[
df(t) = \text{số document chứa term } t
\]

Một dạng IDF được dùng trong BM25 của Lucene/Elasticsearch:

\[
IDF(t)=\ln\left(1+\frac{N-df(t)+0.5}{df(t)+0.5}\right)
\]

Ví dụ trong kho 10.000 bài viết:

- `search` xuất hiện trong 6.000 bài: khá phổ biến, IDF thấp hơn.
- `elasticsearch` xuất hiện trong 1.500 bài: phân biệt hơn.
- `shard-allocation-awareness` xuất hiện trong 12 bài: rất hiếm, IDF cao hơn.

Nếu một truy vấn chứa cả từ phổ biến và từ hiếm, từ hiếm có thể đóng góp nhiều vào điểm của document khớp nó. Tuy nhiên, **hiếm không đồng nghĩa luôn quan trọng**: một mã lỗi gõ sai chỉ xuất hiện trong một document cũng có IDF cao, nhưng có thể không phải ý định tìm kiếm của người dùng.

### 3.3. Field Length Normalization

BM25 điều chỉnh ảnh hưởng của TF dựa trên độ dài field. Ký hiệu:

- \(dl\): độ dài field của document hiện tại, tính theo token đã index.
- \(avgdl\): độ dài trung bình của field trong tập document liên quan.

Nếu một term xuất hiện 3 lần trong tiêu đề 5 token, nó có thể là tín hiệu rất mạnh. Cũng 3 lần đó trong phần mô tả dài 2.000 token có thể kém đặc biệt hơn.

Độ dài field không phải số byte JSON hoặc số ký tự trong `_source`. Nó liên quan đến token sau analyzer và thông tin norms được ghi khi lập chỉ mục.

Ví dụ:

| Document | Độ dài field | Số lần term | Diễn giải |
|---|---:|---:|---|
| A | 10 token | 2 | Term chiếm tỷ lệ tương đối lớn |
| B | 500 token | 2 | Term ít nổi bật hơn trong field dài |
| C | 500 token | 10 | TF cao nhưng vẫn được điều chỉnh theo độ dài |

Length normalization giúp tránh thiên vị document dài chỉ vì chúng có nhiều cơ hội chứa term. Nó đặc biệt quan trọng với body/description dài, trong khi field ngắn như title thường có độ dài ít biến động hơn.

## 4. Công thức BM25

Một cách viết phổ biến cho đóng góp của một query term \(t\) vào document \(d\):

\[
score(t,d)=IDF(t)\cdot
\frac{f(t,d)(k_1+1)}
{f(t,d)+k_1\left(1-b+b\frac{dl}{avgdl}\right)}
\]

Với query có nhiều term, điểm tổng quát có thể xem là tổng đóng góp của các term khớp, có tính đến query/field boost và cấu trúc query:

\[
score(q,d)\approx \sum_{t\in q\cap d} boost_t\cdot score(t,d)
\]

Đây là mô hình giải thích để hiểu BM25. Query DSL phức tạp, multi-field query, phrase, Boolean logic, synonym graph, function score hoặc các loại query khác có thể kết hợp điểm theo những quy tắc riêng; không nên xem công thức rút gọn là biểu diễn toàn bộ mọi query.

### 4.1. Ý nghĩa từng biến

| Ký hiệu | Ý nghĩa | Tác động |
|---|---|---|
| \(f(t,d)\) | Tần suất term trong field của document | Tăng TF thường tăng điểm nhưng có saturation. |
| \(N\) | Số document có field | Tham gia tính IDF. |
| \(df(t)\) | Số document chứa term | Càng lớn thì term càng phổ biến, IDF thường thấp. |
| \(dl\) | Độ dài field của document | Field dài có thể bị chuẩn hóa mạnh hơn. |
| \(avgdl\) | Độ dài trung bình field | Mốc so sánh độ dài document. |
| \(k_1\) | Tham số saturation của TF | Điều khiển tốc độ TF tiến tới giới hạn. |
| \(b\) | Mức độ length normalization | Điều khiển độ ảnh hưởng của \(dl/avgdl\). |
| \(boost\) | Trọng số từ field/query | Điều chỉnh đóng góp tương đối của query clause. |

### 4.2. Hai tham số mặc định quan trọng

Elasticsearch dùng BM25 mặc định với các giá trị phổ biến:

| Tham số | Mặc định | Vai trò |
|---|---:|---|
| `k1` | 1.2 | Điều khiển mức saturation của term frequency. |
| `b` | 0.75 | Điều khiển mức chuẩn hóa theo độ dài field. |
| `discount_overlaps` | true | Bỏ qua token overlap có position increment bằng 0 khi tính norm. |

Các giá trị này là mặc định của BM25 similarity; index có thể cấu hình similarity khác hoặc tham số khác theo field. Không nên thay đổi chỉ vì thấy một công thức có tham số.

## 5. Hiểu `k1`: term frequency saturation

Trong công thức, phần TF có dạng:

\[
TF_{BM25}=
\frac{f(k_1+1)}
{f+k_1\left(1-b+b\frac{dl}{avgdl}\right)}
\]

Giữ độ dài field bằng trung bình, phần TF tăng theo số lần xuất hiện nhưng tiến dần đến một giới hạn.

### 5.1. Khi `k1` thấp

- TF nhanh chóng bão hòa.
- Từ xuất hiện thêm nhiều lần không tăng điểm quá nhiều.
- Hữu ích khi muốn hạn chế document nhồi từ khóa.

Nếu `k1=0`, phần tần suất gần như không còn phân biệt số lần term lặp trong document; term có khớp hay không quan trọng hơn số lần xuất hiện.

### 5.2. Khi `k1` cao

- TF tiếp tục tăng có ý nghĩa ở vùng tần suất cao hơn.
- Document lặp term nhiều có thể nhận thêm điểm đáng kể.
- Cần kiểm tra nguy cơ keyword stuffing hoặc nội dung lặp.

### 5.3. Có nên tùy chỉnh `k1`?

Chỉ nên thử khi có bằng chứng từ tập truy vấn đánh giá. Nếu tên sản phẩm ngắn, TF thường ít biến động; thay đổi `k1` có thể không tạo lợi ích rõ. Với mô tả dài, saturation có thể ảnh hưởng nhiều hơn nhưng vẫn cần đánh giá relevance.

Không có một giá trị `k1` tối ưu cho mọi catalog, ngôn ngữ hoặc tập dữ liệu. Hãy thay đổi từng tham số, giữ lại tập truy vấn cố định và so sánh trước/sau.

## 6. Hiểu `b`: độ mạnh của length normalization

Trong công thức:

\[
1-b+b\frac{dl}{avgdl}
\]

`b` điều chỉnh mức độ ảnh hưởng của tỷ lệ độ dài field so với trung bình.

| Giá trị `b` | Ý nghĩa |
|---:|---|
| 0 | Không chuẩn hóa theo độ dài field. |
| 0.75 | Mức chuẩn hóa mặc định của BM25. |
| 1 | Chuẩn hóa đầy đủ theo tỷ lệ độ dài field trong công thức. |

Ví dụ:

- Field có độ dài bằng trung bình: \(dl/avgdl=1\), phần length normalization bằng 1 bất kể `b`.
- Field dài gấp đôi trung bình: \(dl/avgdl=2\), `b` càng lớn thì độ dài càng làm giảm phần TF.
- Field ngắn bằng một nửa trung bình: \(dl/avgdl=0.5\), `b` càng lớn thì lợi thế độ ngắn càng rõ.

### 6.1. Khi nào cần điều chỉnh `b`?

Có thể thử khi:

- Field có độ dài rất khác nhau giữa các document.
- Nội dung dài thường chứa nhiều từ khóa phụ không quan trọng.
- Field ngắn như tên sản phẩm có hành vi scoring khác body.
- Đánh giá relevance cho thấy document ngắn đang được ưu tiên quá mức hoặc document dài bị phạt quá mạnh.

Không nên mặc định tăng `b` để “ưu tiên title”. Cách đúng thường là tách field và dùng field boost; `b` chỉ kiểm soát độ dài **bên trong một field**, không thay thế trọng số giữa các field.

## 7. Norms: thông tin chuẩn hóa được lưu khi index

BM25 cần thông tin về độ dài field để thực hiện normalization. Elasticsearch/Lucene lưu thông tin này dưới dạng **norms** cho các field hỗ trợ scoring.

Với field `text`, `norms` mặc định được bật. Có thể tắt trong mapping:

```json
{
  "mappings": {
    "properties": {
      "tag_text": {
        "type": "text",
        "norms": false
      }
    }
  }
}
```

Khi tắt norms:

- Không lưu thông tin norm cho field đó.
- Length normalization không còn được áp dụng như bình thường cho field.
- Có thể tiết kiệm một phần bộ nhớ/index footprint.
- Scoring có thể thay đổi vì document dài không còn bị điều chỉnh theo độ dài field như trước.

Chỉ nên tắt norms khi đã xác định field không cần length normalization hoặc scoring trên field đó không quan trọng. Không bật/tắt tùy tiện trên title/description đang được dùng để xếp hạng.

Norms là metadata scoring được tạo khi index; không phải thứ có thể tính chính xác lại từ một đoạn `_source` tại thời điểm query. Nếu thay đổi mapping/norms theo cách không hỗ trợ cập nhật trực tiếp, cần thiết kế index mới và reindex.

## 8. BM25 được áp dụng theo từng field

Similarity được cấu hình theo field. Một field `title` có thể dùng BM25, field `description` cũng dùng BM25 nhưng có thống kê và độ dài riêng. Điều này có nghĩa:

- \(avgdl\) của title khác \(avgdl\) của description.
- Term document frequency được tính theo field.
- Cùng một từ có thể có IDF khác nhau giữa title và description.
- Score của mỗi field được kết hợp theo loại query.

Ví dụ:

```json
{
  "title": "Elasticsearch BM25 ranking",
  "description": "BM25 uses term frequency and document length normalization..."
}
```

Nếu query `BM25` khớp ở cả title và description, điểm tổng phụ thuộc query type và boost. Không nên so sánh trực tiếp score của title với score của description như thể chúng là hai thang điểm độc lập nhưng tương đương.

### 8.1. Field boost

Query:

```http
GET /articles/_search
{
  "query": {
    "multi_match": {
      "query": "elasticsearch bm25",
      "fields": [
        "title^4",
        "summary^2",
        "body"
      ],
      "type": "best_fields"
    }
  }
}
```

`title^4` tăng trọng số của field title. Boost được đưa vào quá trình tính score, không có nghĩa điểm cuối cùng luôn bằng đúng bốn lần. BM25 vẫn tính IDF, TF và norms; query type tiếp tục quyết định cách kết hợp các field.

### 8.2. Best fields và most fields

- `best_fields` ưu tiên field có score tốt nhất; các field khác có thể đóng góp qua `tie_breaker`.
- `most_fields` kết hợp điểm từ nhiều field khớp.
- `cross_fields` xem các field tương thích như các phần của cùng một nội dung; phù hợp khi term có thể nằm ở các field khác nhau.

Nếu dùng `most_fields` trên nhiều subfield có nội dung gần như trùng nhau, cùng tín hiệu term có thể đóng góp nhiều lần. Điều này có thể làm điểm tăng không như dự kiến. Hãy chọn query type theo cấu trúc dữ liệu, không chỉ theo số field.

## 9. BM25 không phải mô hình hiểu ngữ nghĩa

BM25 làm tốt việc xếp hạng dựa trên thống kê term, nhưng có giới hạn:

| Trường hợp | Vì sao BM25 có thể chưa đủ | Hướng bổ sung |
|---|---|---|
| `laptop` và `máy tính xách tay` | Token khác nhau, không tự biết đồng nghĩa | Synonym rules hoặc semantic search. |
| Người dùng gõ sai `elastisearch` | Term không trùng token index | Fuzzy query hoặc search-as-you-type phù hợp. |
| Tài liệu mới cần được ưu tiên | BM25 không tự hiểu thời gian xuất bản | Function score hoặc sort theo freshness. |
| Sản phẩm bán chạy cần được boost | Popularity không nằm trong công thức BM25 | Field value factor/function score. |
| Query có ý định khái niệm rộng | TF/IDF chỉ dựa trên term match | Vector/semantic search hoặc hybrid retrieval. |
| Mã SKU chính xác | Full-text analyzer có thể biến đổi mã | Keyword field và exact term query. |

Một hệ thống tìm kiếm tốt thường dùng BM25 làm lớp retrieval nhanh, sau đó kết hợp filter, boost hoặc reranking nếu cần.

## 10. Thực hành REST: quan sát BM25 trên bộ dữ liệu nhỏ

Các lệnh sau chạy trong Kibana Dev Tools hoặc REST client trên cluster thử nghiệm. Index `bm25-ranking-lab` được tạo riêng để tránh ảnh hưởng dữ liệu khác. Dùng một primary shard để giảm khác biệt thống kê giữa shard trong bài học. Replica đặt 0 chỉ phù hợp lab một node.

### Bước 1 — Tạo index với BM25 tường minh

```http
PUT /bm25-ranking-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "similarity": {
      "catalog_bm25": {
        "type": "BM25",
        "k1": 1.2,
        "b": 0.75
      }
    },
    "analysis": {
      "analyzer": {
        "catalog_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "catalog_text",
        "similarity": "catalog_bm25"
      },
      "description": {
        "type": "text",
        "analyzer": "catalog_text",
        "similarity": "catalog_bm25"
      },
      "category": {
        "type": "keyword"
      },
      "popularity": {
        "type": "integer"
      }
    }
  }
}
```

`catalog_bm25` là similarity được khai báo trong index settings rồi tham chiếu từ field mapping. Ví dụ khai báo tường minh để người học nhìn thấy `k1` và `b`; nếu không khai báo similarity, BM25 vẫn là mặc định.

### Bước 2 — Index document mẫu

```http
POST /bm25-ranking-lab/_bulk?refresh=wait_for
{"index":{"_id":"1"}}
{"title":"Elasticsearch performance tuning","description":"A practical guide to Elasticsearch search performance and query tuning","category":"search","popularity":90}
{"index":{"_id":"2"}}
{"title":"Performance tips","description":"Elasticsearch appears once in this short article about general performance","category":"engineering","popularity":80}
{"index":{"_id":"3"}}
{"title":"Elasticsearch guide","description":"Elasticsearch search performance query tuning Elasticsearch search performance query tuning Elasticsearch","category":"search","popularity":95}
{"index":{"_id":"4"}}
{"title":"Database backup strategies","description":"Backup and recovery techniques for relational databases","category":"database","popularity":75}
```

Bulk body là NDJSON, mỗi action và source là một dòng riêng, không bọc trong JSON array. HTTP request thực tế cần newline cuối. Kiểm tra `errors` và từng `items`; `refresh=wait_for` giúp search thấy document trong lab.

### Bước 3 — Chạy match query

```http
GET /bm25-ranking-lab/_search
{
  "query": {
    "match": {
      "description": "elasticsearch performance"
    }
  }
}
```

Quan sát:

- Document nào khớp cả hai term?
- Document nào chứa term nhiều lần?
- Từ `performance` phổ biến hơn hay hiếm hơn trong tập nhỏ này?
- Vì sao document có description dài có thể bị length normalization?

Kết quả chính xác phụ thuộc analyzer và thống kê thực tế. Không cố định thứ tự hoặc điểm số trong bài lab vì chỉ cần thay dữ liệu hoặc shard là score có thể thay đổi.

### Bước 4 — Dùng Explain API

Chọn một document:

```http
GET /bm25-ranking-lab/_explain/3
{
  "query": {
    "match": {
      "description": "elasticsearch performance"
    }
  }
}
```

Response `explanation` có thể hiển thị các thành phần:

- Query/field boost.
- IDF của term.
- TF sau saturation và length normalization.
- Tần suất term trong document.
- Độ dài field và độ dài trung bình.
- Các phép cộng/kết hợp điểm ở các query clause.

Không cần ghi nhớ một con số score cụ thể. Mục tiêu là hiểu **term nào và field nào đang kéo document lên hoặc xuống**.

### Bước 5 — So sánh query boost

```http
GET /bm25-ranking-lab/_search
{
  "query": {
    "multi_match": {
      "query": "elasticsearch performance",
      "fields": [
        "title^4",
        "description"
      ],
      "type": "best_fields"
    }
  }
}
```

So sánh với query chỉ tìm trên `description`. Nếu title chứa term quan trọng, field boost có thể đưa document đó lên cao. Nhưng kết quả vẫn phụ thuộc IDF, TF và query type.

### Bước 6 — Profile search khi cần phân tích hiệu năng

```http
GET /bm25-ranking-lab/_search
{
  "profile": true,
  "query": {
    "match": {
      "description": "elasticsearch performance"
    }
  }
}
```

Profile cung cấp chi tiết thực thi query trên shard. Nó hữu ích để điều tra query tốn thời gian, nhưng tạo overhead và response lớn; không bật mặc định cho tất cả request production.

## 11. Kiểm tra term statistics với Term Vectors

Term Vectors API có thể cung cấp thông tin về term trong một document:

```http
GET /bm25-ranking-lab/_termvectors/3
{
  "fields": ["description"],
  "term_statistics": true,
  "field_statistics": true,
  "positions": true,
  "offsets": true
}
```

Thông tin có thể bao gồm:

- Tần suất term trong document.
- Vị trí và offset của term nếu được yêu cầu/có thể tính.
- Document frequency và total term frequency khi bật term statistics.
- Thống kê field như document count và tổng tần suất.

Term Vectors hữu ích để học và chẩn đoán tokenization. Tuy nhiên, **term/field statistics từ API này chỉ hữu ích như chỉ số tương đối**, không phải thống kê toàn cluster chính xác trong mọi trường hợp: chúng được lấy từ shard chứa document, document đã xóa không được tính theo cùng cách và dữ liệu có thể khác với cách scoring search đang diễn ra. Không dùng Term Vectors như một API báo cáo thống kê tuyệt đối.

## 12. Tác động của shard đến BM25 scoring

Elasticsearch phân phối document trên nhiều primary shard. Mặc định, mỗi shard có thể tính điểm dựa trên thống kê term cục bộ của shard đó trong query phase.

Điều này có thể tạo khác biệt:

- Shard A có nhiều document chứa `elasticsearch`.
- Shard B có ít document chứa từ đó.
- Cùng một document có nội dung giống nhau nhưng IDF cục bộ có thể khác.
- Nếu query phân phối tới các shard/replica có thống kê khác nhau, thứ hạng có thể dao động.

Vấn đề dễ thấy hơn khi:

- Dataset rất nhỏ nhưng số shard lớn.
- Dùng custom routing khiến phân bố tenant hoặc loại document không đồng đều.
- Search trên nhiều index có corpus khác nhau.
- Các replica có khác biệt thống kê do document đã xóa/chưa merge.

### 12.1. `query_then_fetch`

Đây là kiểu search mặc định. Các shard tính scoring bằng term/document frequency cục bộ. Nó thường nhanh hơn nhưng có thể kém chính xác hơn nếu thống kê giữa shard lệch đáng kể.

### 12.2. `dfs_query_then_fetch`

Có thể yêu cầu thu thập thống kê term toàn cục trước khi tính điểm:

```http
GET /bm25-ranking-lab/_search?search_type=dfs_query_then_fetch
{
  "query": {
    "match": {
      "description": "elasticsearch performance"
    }
  }
}
```

DFS (Distributed Frequency Search) thu thập thống kê từ các shard liên quan rồi dùng thống kê hợp nhất để tính score. Điều này có thể giúp scoring nhất quán hơn khi dữ liệu phân bố lệch hoặc index nhỏ/nhiều shard.

Đổi lại, nó thêm một lượt trao đổi tới các shard và có thể làm query chậm hơn. **Không nên bật DFS cho mọi truy vấn chỉ vì muốn score chính xác hơn**; trước hết hãy đo và xác định vấn đề scoring thực sự liên quan đến shard statistics.

### 12.3. Cách xử lý trong thực tế

1. Thiết kế số primary shard phù hợp với dung lượng và throughput, tránh tạo quá nhiều shard nhỏ.
2. Phân phối dữ liệu tương đối đồng đều nếu relevance phụ thuộc thống kê chung.
3. Kiểm tra custom routing và việc search trên nhiều index.
4. Thử `dfs_query_then_fetch` trên tập truy vấn có vấn đề, so sánh relevance và latency.
5. Không dựa vào một con số `_score` cố định giữa các lần index/refresh/merge hoặc giữa các index khác nhau.

## 13. Tùy chỉnh BM25 theo field

Elasticsearch cho phép cấu hình similarity trong index settings và gán cho field qua mapping.

Ví dụ:

```http
PUT /catalog-custom-bm25
{
  "settings": {
    "similarity": {
      "title_bm25": {
        "type": "BM25",
        "k1": 1.0,
        "b": 0.3
      },
      "body_bm25": {
        "type": "BM25",
        "k1": 1.5,
        "b": 0.85
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "similarity": "title_bm25"
      },
      "body": {
        "type": "text",
        "similarity": "body_bm25"
      }
    }
  }
}
```

Ví dụ cố ý đặt tham số khác nhau để minh họa similarity theo field:

- Title ngắn, độ dài ít biến động: `b` thấp hơn.
- Body dài, độ dài khác biệt lớn: `b` cao hơn.
- `k1` điều khiển mức saturation TF riêng cho từng field.

Đây không phải bộ giá trị khuyến nghị cho mọi ứng dụng. Phải đánh giá bằng query set và dữ liệu thật.

### 13.1. Khi nào nên đổi similarity?

Chỉ cân nhắc khi:

- Đã xác minh analyzer/mapping/query đúng.
- Đã xem explain và biết điểm đến từ TF, IDF hay norms.
- Có bộ query và nhãn relevance để so sánh.
- Đã thử field boost, query structure và filter trước.
- Có thể reindex nếu thay đổi yêu cầu mapping/norms hoặc cách lưu dữ liệu.

BM25 mặc định thường đã phù hợp. Các similarity khác như Boolean, DFR, DFI, IB hoặc Language Model có thể dùng trong trường hợp chuyên biệt, nhưng cần hiểu thuật toán và kiểm thử kỹ trước khi thay đổi.

## 14. Kết hợp BM25 với tín hiệu nghiệp vụ

BM25 đánh giá sự phù hợp của văn bản. Trong tìm kiếm sản phẩm hoặc bài viết, hệ thống có thể cần thêm popularity, freshness, rating hoặc chất lượng.

### 14.1. Function score với popularity

Ví dụ:

```http
GET /bm25-ranking-lab/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "description": "elasticsearch performance"
        }
      },
      "field_value_factor": {
        "field": "popularity",
        "modifier": "log1p",
        "factor": 0.2,
        "missing": 0
      },
      "boost_mode": "sum",
      "score_mode": "sum"
    }
  }
}
```

`log1p` làm giảm ảnh hưởng của giá trị popularity lớn. `boost_mode` quyết định cách score từ function kết hợp với score BM25; `score_mode` kết hợp nhiều function nếu có. Các tham số phải được điều chỉnh theo thang giá trị thực tế.

Trong ứng dụng, cần tránh để popularity lấn át relevance: sản phẩm bán chạy nhưng không liên quan không nên luôn đứng trên sản phẩm đúng ý định người dùng.

### 14.2. Decay function cho freshness

Có thể giảm điểm dần theo thời gian xuất bản hoặc cập nhật. Các decay function như `gauss`, `exp` và `linear` giúp mô hình hóa mức giảm theo khoảng cách thời gian. Ví dụ:

```http
GET /articles/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "elasticsearch scoring"
        }
      },
      "gauss": {
        "published_at": {
          "origin": "now",
          "scale": "30d",
          "offset": "3d",
          "decay": 0.5
        }
      },
      "boost_mode": "multiply"
    }
  }
}
```

Đây là ví dụ về cách kết hợp freshness, không phải cấu hình tối ưu cho mọi loại nội dung. Tài liệu kỹ thuật nền tảng có thể vẫn đúng dù đã cũ; freshness nên được dùng khi nghiệp vụ thật sự coi nội dung mới quan trọng hơn.

## 15. Đánh giá relevance một cách có hệ thống

Điều chỉnh BM25 bằng cách nhìn một query và vài hit đầu là chưa đủ. Cần có một tập query đại diện và đánh giá lặp lại.

### 15.1. Tạo query set

Ví dụ cho catalog:

| Query | Document liên quan mong đợi | Tín hiệu cần đánh giá |
|---|---|---|
| `elasticsearch` | Tài liệu Elasticsearch nền tảng | IDF, title boost |
| `bm25 scoring` | Bài về scoring BM25 | TF/IDF và phrase |
| `search performance` | Tối ưu search | Multi-term match |
| `shard allocation awareness` | Bài chuyên sâu về shard | IDF của term hiếm |
| `elasticsearch introduction` | Bài giới thiệu | Title/summary relevance |

Với mỗi query, gán relevance label cho một số document, ví dụ:

- 0: không liên quan.
- 1: liên quan ít.
- 2: liên quan.
- 3: rất liên quan.

### 15.2. Chỉ số thường dùng

| Chỉ số | Ý nghĩa |
|---|---|
| Precision@k | Trong top k có bao nhiêu kết quả liên quan? |
| Recall@k | Trong các kết quả liên quan đã biết, tìm thấy bao nhiêu trong top k? |
| MRR | Vị trí của kết quả liên quan đầu tiên. |
| NDCG@k | Chất lượng thứ tự xếp hạng, có xét relevance theo mức độ. |

Không nhất thiết phải dùng tất cả chỉ số ngay từ đầu. Chọn chỉ số phản ánh mục tiêu sản phẩm: tìm được tài liệu đúng đầu tiên, tăng chất lượng top 10 hay giảm truy vấn không có kết quả.

### 15.3. Rank Evaluation API

Elasticsearch có Rank Evaluation API để đánh giá một tập truy vấn và các document liên quan đã gán nhãn:

```http
POST /articles/_rank_eval
{
  "requests": [
    {
      "id": "query-bm25",
      "request": {
        "query": {
          "match": {
            "title": "bm25 scoring"
          }
        }
      },
      "ratings": [
        { "_index": "articles", "_id": "a-1001", "rating": 3 },
        { "_index": "articles", "_id": "a-1002", "rating": 1 },
        { "_index": "articles", "_id": "a-1003", "rating": 0 }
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

ID và rating ở ví dụ là dữ liệu minh họa; cần thay bằng document/query thực tế. Rank Eval giúp so sánh thay đổi query hoặc boost theo một tập đánh giá có nhãn, thay vì chỉ nhìn cảm giác.

### 15.4. Quy trình tuning có thể lặp lại

1. Lưu bộ query và relevance labels làm baseline.
2. Kiểm tra mapping/analyzer để bảo đảm query token hóa đúng.
3. Dùng `_explain` trên document đứng sai vị trí.
4. Thay một biến mỗi lần: boost, `k1`, `b` hoặc cấu trúc query.
5. Chạy lại Rank Eval và so sánh chỉ số.
6. Kiểm tra search latency và tài nguyên cluster.
7. Đưa thay đổi qua staging/canary trước khi áp dụng rộng.
8. Lưu cấu hình trước đó để rollback nếu relevance giảm.

## 16. Các lỗi thường gặp khi đọc BM25

| Nhận định sai | Thực tế | Cách kiểm tra |
|---|---|---|
| Từ xuất hiện nhiều lần luôn đứng đầu | TF có saturation; IDF và độ dài field cũng tác động | Dùng `_explain` xem TF/IDF/norms. |
| Từ hiếm luôn quan trọng | IDF cao không bảo đảm term đúng ý định | Xem query set và false positives. |
| Document dài có lợi vì chứa nhiều từ khóa | Length normalization điều chỉnh TF theo độ dài field | So sánh \(dl\), \(avgdl\) và `b`. |
| `_score` là xác suất relevance | Score là giá trị ranking tương đối, không phải probability | Không diễn giải score như phần trăm. |
| Boost 4 nghĩa điểm cuối nhân đúng 4 | Boost kết hợp với BM25 và query type | Dùng explain để xem effective boost. |
| Điểm có thể so sánh giữa mọi query | Query khác nhau có term, IDF và cấu trúc khác | So sánh thứ tự trong cùng use case/query. |
| Mọi shard phải trả cùng điểm | Thống kê cục bộ và replica có thể khác | Thử DFS và kiểm tra phân bố shard. |
| Tắt norms chỉ tiết kiệm dung lượng | Nó cũng thay đổi length normalization | Đánh giá relevance trước/sau. |
| BM25 hiểu từ đồng nghĩa | BM25 dựa trên token khớp | Dùng synonym hoặc semantic search. |
| Tăng `k1`/`b` luôn cải thiện kết quả | Tuning phụ thuộc corpus và query | Đánh giá offline trước khi rollout. |

## 17. Tích hợp Java và Spring Data Elasticsearch

### 17.1. Java API Client: đọc score và hit

Ví dụ Java API Client:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class ArticleSearchService {
    private final ElasticsearchClient client;

    public ArticleSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public void search(String text) throws IOException {
        SearchResponse<Article> response = client.search(s -> s
                .index("articles")
                .size(10)
                .query(q -> q.match(m -> m
                    .field("title")
                    .query(text)
                )),
            Article.class
        );

        response.hits().hits().forEach(hit -> {
            System.out.println("id=" + hit.id());
            System.out.println("score=" + hit.score());
            System.out.println("article=" + hit.source());
        });
    }
}
```

`hit.score()` cho biết score trả về trong search response. Ứng dụng thường chỉ cần dùng score để sắp xếp và hiển thị kết quả; không nên gắn logic nghiệp vụ vào ngưỡng score cố định khi chưa có kiểm chứng.

### 17.2. Explain API khi debug

Có thể gọi Explain API qua Java API Client để xem lý do document khớp và điểm được tính. API này nên dùng trong công cụ debug/admin hoặc luồng điều tra, không bật cho tất cả search request của người dùng vì response và chi phí lớn.

### 17.3. Spring Data Elasticsearch

Spring Data Elasticsearch có thể chạy query qua `ElasticsearchOperations` hoặc repository. Ví dụ khái niệm:

```java
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.SearchHits;
import org.springframework.data.elasticsearch.client.elc.NativeQuery;

public class ArticleSearch {
    private final ElasticsearchOperations operations;

    public ArticleSearch(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    public SearchHits<Article> search(String text) {
        var query = NativeQuery.builder()
            .withQuery(q -> q.match(m -> m
                .field("title")
                .query(text)
            ))
            .build();

        return operations.search(query, Article.class);
    }
}
```

Ví dụ minh họa cách xây NativeQuery và nhận SearchHits; package/API builder có thể thay đổi theo phiên bản Spring Data Elasticsearch đang dùng. Mapping similarity BM25 được cấu hình trong Elasticsearch index, không phải do repository tự tính.

Nếu cần cấu hình custom similarity, hãy tạo index/settings/mapping qua quy trình provisioning có kiểm soát trước khi ứng dụng ghi document. Đừng để nhiều instance ứng dụng tự tạo index cùng lúc với các cấu hình khác nhau.

## 18. Checklist khi điều tra hoặc tối ưu ranking

**Dữ liệu và analyzer**

- Field đang tìm có đúng kiểu `text` hoặc `keyword`?
- Analyzer lúc index và search có tương thích không?
- Stop words, stemming, synonym có thay đổi token/term frequency?
- Field có norms và doc values phù hợp mục đích không?

**BM25 và Query DSL**

- Term nào có IDF cao/thấp?
- Term frequency có saturation như kỳ vọng?
- Field length có chênh lệch lớn?
- `k1` và `b` có thật sự cần tùy chỉnh?
- Boost và loại query có làm điểm bị cộng/trùng ngoài ý muốn?
- Filter có được tách khỏi scoring clause?

**Shard và relevance**

- Có quá nhiều shard nhỏ hoặc phân bố tenant lệch?
- Replica/index statistics có thể tạo thứ hạng dao động?
- `dfs_query_then_fetch` có cải thiện vấn đề và chi phí có chấp nhận được?
- Có bộ query/labels để đo relevance trước và sau?

**Vận hành**

- Có theo dõi p95/p99 latency và CPU/heap?
- Có dùng explain/profile có chọn lọc?
- Có lưu cấu hình similarity và cách rollback?
- Có benchmark trên dữ liệu đại diện thay vì chỉ lab vài document?

## 19. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Phân tích TF, IDF và length normalization

Trong `bm25-ranking-lab`:

1. Chạy query `elasticsearch performance` trên field description.
2. Dùng `_explain` cho document 1 và 3.
3. Xác định term frequency, IDF, field length và average field length.
4. Giải thích vì sao document có term lặp nhiều chưa chắc đứng đầu.

### Bài tập 2 — So sánh `k1` và `b`

Tạo hai index với cùng dữ liệu:

- Index A: `k1=1.2`, `b=0.75`.
- Index B: `k1=0.5`, `b=0.2`.

Chạy cùng một bộ query và so sánh top 10. Giải thích thay đổi nào đến từ TF saturation, thay đổi nào đến từ length normalization.

### Bài tập 3 — Field boost

Tạo query trên `title^4` và `description`. Thử thay boost thành `title^1` và `title^8`. Dùng Explain API để kiểm tra effective boost và thứ hạng.

### Bài tập 4 — Shard scoring

Tạo một index nhiều shard và phân bố dữ liệu lệch bằng routing. So sánh `query_then_fetch` với `dfs_query_then_fetch`. Đo cả sự khác biệt score và latency.

### Bài tập 5 — Rank evaluation

Tạo tối thiểu 5 query và gán relevance label cho các document liên quan. Thay đổi một tham số BM25 hoặc boost rồi chạy Rank Eval để so sánh NDCG@10.

### Câu hỏi

1. TF khác document frequency như thế nào?
2. Vì sao term hiếm có IDF cao hơn?
3. Vì sao BM25 không tăng điểm tuyến tính theo số lần lặp từ?
4. \(dl/avgdl\) tác động lên phần TF ra sao?
5. `k1` và `b` điều khiển hai khía cạnh khác nhau nào?
6. Tắt norms ảnh hưởng gì đến length normalization?
7. Vì sao BM25 được cấu hình theo field?
8. Vì sao điểm `_score` không phải xác suất và không nên so trực tiếp giữa các query khác nhau?
9. Khi nào `dfs_query_then_fetch` có ích?
10. Vì sao cần query set và relevance labels trước khi tuning?

## 20. Tài liệu tham khảo chính thức

- [Similarity settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/similarity) — BM25 mặc định, `k1`, `b`, `discount_overlaps` và các similarity khác.
- [Similarity mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/similarity) — gán similarity cho field `text` hoặc `keyword`.
- [Text field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/text) — norms, analyzer, search analyzer và các thuộc tính mapping.
- [Troubleshoot search relevance](https://www.elastic.co/docs/troubleshoot/elasticsearch/troubleshooting-search-relevance) — đọc Explain API, IDF, TF và boost.
- [Consistent scoring](https://www.elastic.co/docs/solutions/search/full-text/search-relevance/consistent-scoring) — shard statistics và `dfs_query_then_fetch`.
- [Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile) — profiling query và DFS statistics.
- [Term Vectors API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-termvectors) — quan sát term frequency và statistics theo document/shard.
- [Rank Evaluation API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-rank-eval) — đánh giá thứ hạng với tập query và relevance labels.

**Ghi nhớ:** BM25 xếp hạng document dựa trên **tần suất term, độ hiếm của term và độ dài field**. `k1` điều khiển mức bão hòa của TF; `b` điều khiển mức chuẩn hóa theo độ dài; norms lưu thông tin cần thiết cho scoring. Điểm `_score` là tín hiệu xếp hạng tương đối, không phải xác suất. Khi kết quả sai thứ tự, hãy kiểm tra analyzer, mapping, TF/IDF/norms và thống kê shard bằng Explain/Profile trước khi tùy chỉnh similarity. Mọi thay đổi cần được đánh giá trên tập truy vấn có relevance labels và đo cả chất lượng lẫn hiệu năng.

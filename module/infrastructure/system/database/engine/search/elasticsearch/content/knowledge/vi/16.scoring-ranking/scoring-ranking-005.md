# Rank Feature và tín hiệu tĩnh phục vụ xếp hạng

## Mục tiêu bài học

Trong chương **Điểm và xếp hạng** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, một truy vấn có thể tìm đúng những document liên quan nhưng thứ tự hiển thị vẫn chưa phù hợp với mục tiêu sản phẩm. Ngoài độ khớp văn bản, ứng dụng thường cần xét những tín hiệu tương đối ổn định gắn với document, chẳng hạn độ phổ biến, chất lượng biên tập, độ uy tín nguồn hoặc một điểm mới được tính trước.

Elasticsearch cung cấp kiểu field **`rank_feature`** và **`rank_features`**, cùng query **`rank_feature`**, để lưu và sử dụng các tín hiệu số chuyên cho relevance scoring.

Sau bài học, bạn có thể:

1. Giải thích vai trò của tín hiệu xếp hạng tĩnh và phân biệt chúng với điều kiện lọc bắt buộc hoặc tín hiệu cá nhân hóa động.
2. Phân biệt mapping `rank_feature` (một tín hiệu số) và `rank_features` (nhiều tín hiệu có tên trong một field).
3. Khai báo các tín hiệu dương và tín hiệu mà giá trị thấp được ưu tiên qua `positive_score_impact`.
4. Dùng `rank_feature` query với các hàm `saturation`, `log` và `sigmoid`.
5. Ghép tín hiệu tĩnh vào `bool.should` để điều chỉnh thứ hạng mà không loại document chỉ vì thiếu một tín hiệu tùy chọn.
6. Hiểu cách boost, BM25 và nhiều tín hiệu cùng đóng góp vào `_score`.
7. Kiểm tra kết quả bằng `_explain`, dataset đối chứng và các chỉ số đánh giá xếp hạng.
8. Chọn cách lưu, cập nhật và vận hành tín hiệu trong ứng dụng Java/Spring Data Elasticsearch.

Bài sử dụng Elasticsearch REST API trong Kibana Dev Tools. Tên query, mapping và tham số cần được đối chiếu với phiên bản cluster thực tế; các ví dụ dưới đây dùng những thành phần chuẩn của Elasticsearch.

## 1. Từ kết quả tìm kiếm đến thứ hạng phù hợp

Giả sử người dùng tìm `Elasticsearch`. Một index có bốn bài viết đều liên quan:

- Bài A: nội dung cơ bản, được đọc nhiều và được biên tập xác minh.
- Bài B: nội dung thực hành, ít lượt đọc hơn nhưng chất lượng biên tập cao.
- Bài C: nội dung nâng cao, độ phổ biến trung bình.
- Bài D: nội dung cũ, chưa được xác minh và ít người đọc.

Query full-text có thể tìm thấy cả bốn bài. BM25 và những yếu tố liên quan tới nội dung giúp xếp hạng dựa trên mức độ khớp term. Tuy nhiên, sản phẩm có thể muốn ưu tiên bài được xác minh hoặc có tín hiệu phổ biến tốt, miễn là những tín hiệu đó không lấn át relevance của truy vấn.

Một mô hình xếp hạng có thể kết hợp:

```text
Điểm tìm kiếm nội dung
        +
Tín hiệu phổ biến
        +
Tín hiệu chất lượng biên tập
        +
Tín hiệu uy tín nguồn
        ↓
Thứ hạng cuối cùng
```

Đây là mô hình khái niệm. Elasticsearch không tự hiểu ý nghĩa nghiệp vụ của các trường số; ứng dụng phải xác định tín hiệu, chuẩn hóa giá trị và chọn cách đưa chúng vào scoring.

### 1.1. Tín hiệu tĩnh là gì?

Trong bài này, **tín hiệu tĩnh** là giá trị gắn với document và tương đối ổn định trong một khoảng thời gian, được tính trước hoặc cập nhật theo chu kỳ. Ví dụ:

| Tín hiệu | Ví dụ giá trị | Cách hiểu |
|---|---:|---|
| `popularity` | 90 | Mức phổ biến tổng hợp của nội dung |
| `editorial_quality` | 8 | Điểm chất lượng do quy trình biên tập đánh giá |
| `source_authority` | 6 | Độ uy tín của nguồn |
| `engagement_score` | 15 | Tín hiệu tương tác đã tổng hợp |
| `freshness_score` | 4.2 | Điểm mới được tính trước từ thời gian xuất bản |
| `url_length` | 18 | Độ dài URL; trong một số hệ thống giá trị thấp hơn được ưu tiên |

Tín hiệu tĩnh thường được lưu trong document và không phụ thuộc trực tiếp vào người đang tìm kiếm. Chúng khác với tín hiệu động như vị trí người dùng, thiết bị, lịch sử cá nhân hoặc ngữ cảnh phiên truy cập.

### 1.2. Tín hiệu xếp hạng không phải điều kiện đủ điều kiện

Phải phân biệt hai loại logic:

- **Eligibility / hard constraint:** document có được phép xuất hiện hay không, ví dụ tenant, quyền truy cập, trạng thái published, sản phẩm đang bị ẩn. Dùng `filter` hoặc cơ chế security thích hợp.
- **Ranking signal:** trong số document đã đủ điều kiện, document nào nên đứng cao hơn. Dùng query scoring như `rank_feature`.

Ví dụ, document `draft` không được phép xuất hiện với người dùng cuối. Không nên chỉ gán điểm chất lượng thấp rồi hy vọng nó rơi xuống cuối trang; hãy loại bằng filter hoặc chính sách truy cập. Ngược lại, popularity thấp thường không phải lý do để loại document; nó chỉ là tín hiệu xếp hạng.

## 2. Rank Feature và Rank Features

### 2.1. `rank_feature` — một tín hiệu số trên một field

Nếu mỗi tín hiệu có field riêng, mapping có thể khai báo:

```json
{
  "mappings": {
    "properties": {
      "popularity_rank": {
        "type": "rank_feature"
      },
      "editorial_rank": {
        "type": "rank_feature"
      },
      "url_length_rank": {
        "type": "rank_feature",
        "positive_score_impact": false
      }
    }
  }
}
```

Ý nghĩa:

- `popularity_rank`: giá trị càng lớn càng có lợi cho điểm số theo cấu hình mặc định.
- `editorial_rank`: một tín hiệu chất lượng độc lập.
- `url_length_rank`: giá trị thấp hơn được ưu tiên vì `positive_score_impact` là `false`.

Một field `rank_feature` được tối ưu cho ranking query, không phải một field số tổng quát cho mọi phép toán. Nếu ứng dụng còn cần sort, range query hoặc aggregation theo giá trị thô, hãy lưu thêm một field số thông thường phù hợp.

### 2.2. `rank_features` — nhiều tín hiệu có tên trong một field

Nếu mỗi document có nhiều feature khác nhau, có thể dùng object kiểu `rank_features`:

```json
{
  "mappings": {
    "properties": {
      "ranking_signals": {
        "type": "rank_features"
      }
    }
  }
}
```

Document:

```json
{
  "title": "Elasticsearch thực hành",
  "ranking_signals": {
    "popularity": 42,
    "editorial_quality": 8,
    "source_authority": 5
  }
}
```

Mỗi key trong object biểu diễn một feature. Có thể truy vấn riêng từng feature bằng tên đầy đủ, ví dụ `ranking_signals.popularity`.

### 2.3. Khi nào dùng mỗi loại?

| Tiêu chí | `rank_feature` | `rank_features` |
|---|---|---|
| Số tín hiệu | Một tín hiệu trên mỗi field | Nhiều tín hiệu có tên trong một object |
| Mapping | Field chuyên biệt | Một field object chứa feature map |
| Query | `rank_feature` với tên field | `rank_feature` với path tới feature |
| Dễ đọc schema | Rõ ràng khi số tín hiệu ít và cố định | Gọn khi có nhiều tín hiệu cùng nhóm |
| Vận hành | Mỗi tín hiệu có field riêng | Tín hiệu được nhóm dưới một field |

Không có lựa chọn tốt cho mọi schema. Nếu các tín hiệu có chủ sở hữu, chu kỳ cập nhật hoặc chính sách khác nhau, field riêng có thể dễ quản trị hơn. Nếu tín hiệu là một tập có tên được chuẩn hóa, `rank_features` giúp mapping gọn hơn.

### 2.4. Giá trị phải dương

`rank_feature` và `rank_features` được thiết kế cho các giá trị số dương. Giá trị bằng 0 hoặc âm không được lập chỉ mục như feature hợp lệ cho query ranking.

Do đó:

- Giá trị popularity bằng 0 có thể được biểu diễn bằng **không có feature**; query ranking không nhận được đóng góp từ feature đó.
- Không lưu giá trị âm để biểu diễn “phản tác động”; hãy dùng `positive_score_impact: false` với một đại lượng dương mà giá trị thấp được ưu tiên, hoặc chuyển đổi dữ liệu thành một feature dương có ý nghĩa.
- Nếu cần phân biệt “chưa có dữ liệu” với “điểm bằng 0”, lưu thêm trạng thái/field nghiệp vụ thông thường.
- Kiểm tra pipeline ingest để không vô tình gửi 0, số âm, null hoặc kiểu không hợp lệ.

Không dùng giá trị giả rất nhỏ chỉ để ép một feature xuất hiện nếu điều đó làm sai semantics hoặc gây nhiễu điểm số.

## 3. Rank Feature Query

### 3.1. Cú pháp cơ bản

`rank_feature` query dùng một field có mapping phù hợp:

```http
GET /articles/_search
{
  "query": {
    "rank_feature": {
      "field": "popularity_rank"
    }
  }
}
```

Query này tìm những document có feature được lập chỉ mục và tính score theo giá trị feature cùng hàm ranking mặc định của query.

Nếu muốn kết hợp với full-text, thường đặt query này trong `bool.should` để feature bổ sung điểm cho những document vốn đã khớp nội dung.

### 3.2. `rank_features` query theo tên feature

Với mapping `ranking_signals` kiểu `rank_features`, query một feature cụ thể:

```http
GET /articles/_search
{
  "query": {
    "rank_feature": {
      "field": "ranking_signals.popularity"
    }
  }
}
```

Tên field phải trỏ tới feature có trong object. Nếu document không có key `popularity` hoặc giá trị không được lập chỉ mục, query đó không tạo hit khi dùng độc lập.

Khi đưa vào `should` tùy chọn của một bool query có `must`/`filter`, document thiếu feature vẫn có thể được trả về nhờ các điều kiện bắt buộc khác; nó chỉ không nhận đóng góp điểm từ feature bị thiếu.

### 3.3. Query cần chạy trong scoring context

`rank_feature` được thiết kế để tác động tới relevance score. Nếu đặt nó trong `filter` hoặc một filter context khác, score của nó bị bỏ qua và mục tiêu ranking không còn ý nghĩa.

Ví dụ cấu trúc phù hợp:

```json
{
  "bool": {
    "must": [
      { "match": { "title": "Elasticsearch" } }
    ],
    "filter": [
      { "term": { "status": "published" } }
    ],
    "should": [
      { "rank_feature": { "field": "popularity_rank" } }
    ],
    "minimum_should_match": 0
  }
}
```

Document phải khớp title và status. Popularity chỉ tăng điểm; nó không trở thành điều kiện bắt buộc.

## 4. Các hàm scoring cho Rank Feature

Một feature thô thường có phân phối lệch: vài document có giá trị rất lớn, phần lớn có giá trị nhỏ. Nếu dùng trực tiếp giá trị thô làm điểm, một số document có thể lấn át tín hiệu relevance. Rank Feature query hỗ trợ các hàm biến đổi để điều chỉnh mức tăng điểm.

### 4.1. Saturation

Hàm `saturation` tăng điểm khi feature tăng, nhưng mức tăng dần chậm lại. Với feature dương `S` và pivot `P`, dạng cơ bản là:

\[
f(S)=\frac{S}{S+P}
\]

Khi `S = P`, giá trị hàm bằng 0.5. Khi `S` tăng rất lớn so với `P`, điểm tiến gần giới hạn thay vì tăng không giới hạn.

Ví dụ:

```http
GET /articles/_search
{
  "query": {
    "rank_feature": {
      "field": "popularity_rank",
      "saturation": {
        "pivot": 10
      },
      "boost": 1.5
    }
  }
}
```

`pivot: 10` xác định thang mà tín hiệu bắt đầu bão hòa. `boost` điều chỉnh trọng số đóng góp của query. Nên chọn pivot theo phân phối feature thực tế, không lấy một con số tùy ý.

| Feature `S` | Pivot `P` | Saturation gần đúng |
|---:|---:|---:|
| 1 | 10 | 0.091 |
| 5 | 10 | 0.333 |
| 10 | 10 | 0.500 |
| 30 | 10 | 0.750 |
| 90 | 10 | 0.900 |

Bảng minh họa giá trị hàm, không phải `_score` cuối cùng của một bool query. Score cuối còn phụ thuộc boost, query khác và cách kết hợp.

### 4.2. Log

Hàm `log` tăng điểm theo dạng logarit, làm giảm ảnh hưởng biên của những giá trị feature rất lớn so với cách dùng giá trị thô. Ví dụ:

```http
GET /articles/_search
{
  "query": {
    "rank_feature": {
      "field": "popularity_rank",
      "log": {
        "scaling_factor": 1
      }
    }
  }
}
```

`scaling_factor` điều chỉnh thang biến đổi. Chọn scaling factor dựa trên phân phối feature và đánh giá thứ hạng; không nên suy luận rằng cùng một giá trị sẽ tạo ra score phù hợp cho mọi corpus.

### 4.3. Sigmoid

`sigmoid` tạo đường cong tăng có khả năng điều chỉnh vị trí chuyển tiếp và độ dốc:

```http
GET /articles/_search
{
  "query": {
    "rank_feature": {
      "field": "popularity_rank",
      "sigmoid": {
        "pivot": 10,
        "exponent": 0.6
      },
      "boost": 1.2
    }
  }
}
```

- `pivot` xác định vùng feature mà hàm chuyển tiếp tập trung.
- `exponent` điều chỉnh hình dạng/độ dốc của đường cong.
- `boost` điều chỉnh trọng số query trong score kết hợp.

Dùng sigmoid khi muốn điều chỉnh linh hoạt hơn một hàm saturation cơ bản. Luôn kiểm tra phiên bản Elasticsearch và query validation cho tham số hỗ trợ.

### 4.4. Chọn hàm theo phân phối tín hiệu

| Phân phối/nhu cầu | Hàm có thể thử | Lý do |
|---|---|---|
| Giá trị tăng có lợi nhưng lợi ích giảm dần | Saturation | Tránh một feature rất lớn áp đảo |
| Phân phối lệch mạnh, đuôi dài | Log | Nén chênh lệch ở vùng giá trị lớn |
| Cần kiểm soát vùng chuyển tiếp và độ dốc | Sigmoid | Điều chỉnh hình dạng scoring |
| Tín hiệu cần ưu tiên giá trị thấp | Kết hợp `positive_score_impact: false` với hàm phù hợp | Đảo chiều tác động của feature |

Không có hàm nào tự động tạo ranking tốt. Hàm chỉ biến đổi tín hiệu; chất lượng phụ thuộc dữ liệu, ngữ nghĩa và trọng số được kiểm thử.

## 5. Tín hiệu có tác động dương và âm

### 5.1. Mặc định: giá trị cao có lợi

Với mapping:

```json
{
  "popularity_rank": {
    "type": "rank_feature"
  }
}
```

Elasticsearch hiểu giá trị cao hơn là tín hiệu có tác động dương tới score. Ví dụ popularity 90 có xu hướng đóng góp nhiều điểm hơn popularity 10 theo cùng hàm scoring.

### 5.2. Giá trị thấp được ưu tiên

Một số feature có ý nghĩa ngược: giá trị càng nhỏ càng tốt. Ví dụ URL dài hơn có thể kém thuận tiện trong một hệ thống cụ thể. Có thể khai báo:

```json
{
  "url_length_rank": {
    "type": "rank_feature",
    "positive_score_impact": false
  }
}
```

Query:

```http
GET /articles/_search
{
  "query": {
    "rank_feature": {
      "field": "url_length_rank",
      "saturation": {
        "pivot": 20
      }
    }
  }
}
```

`positive_score_impact: false` báo rằng feature có tác động nghịch tới score: giá trị thấp hơn được ưu tiên. Giá trị vẫn phải dương; không nhập số âm để thể hiện tác động âm.

Đây là một tín hiệu ví dụ. Trong nhiều sản phẩm, URL length không có ý nghĩa đủ mạnh để ảnh hưởng relevance; chỉ nên dùng khi có bằng chứng từ đánh giá tìm kiếm.

### 5.3. Không biến điều kiện bắt buộc thành tín hiệu âm

Ví dụ sản phẩm hết hàng:

- Nếu sản phẩm hết hàng **không được xuất hiện**, dùng filter `in_stock: true`.
- Nếu sản phẩm hết hàng vẫn được hiển thị nhưng xếp thấp hơn, có thể thiết kế tín hiệu availability riêng, đồng thời bảo đảm trải nghiệm và quy tắc nghiệp vụ.
- Nếu sản phẩm bị cấm bán, không được chỉ giảm điểm; phải áp dụng điều kiện loại trừ/phân quyền phù hợp.

Một feature score không phải cơ chế kiểm soát eligibility.

## 6. Ghép Rank Feature với BM25 bằng Bool Query

### 6.1. Tìm nội dung trước, tăng điểm bằng tín hiệu

Ví dụ:

```http
GET /articles/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "published"
          }
        }
      ],
      "should": [
        {
          "rank_feature": {
            "field": "popularity_rank",
            "saturation": {
              "pivot": 10
            },
            "boost": 1.5
          }
        },
        {
          "rank_feature": {
            "field": "editorial_rank",
            "saturation": {
              "pivot": 5
            },
            "boost": 0.8
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
```

Diễn giải:

- `must` tìm bài có title liên quan tới Elasticsearch; query full-text đóng góp score.
- `filter` chỉ cho phép trạng thái published.
- `should` bổ sung điểm từ popularity và editorial quality.
- `minimum_should_match: 0` làm rõ rằng hai tín hiệu là tùy chọn; document không có một feature vẫn có thể xuất hiện nếu thỏa must/filter.

Trong cấu trúc này, rank feature điều chỉnh thứ hạng trong tập đã đủ điều kiện. Nó không được dùng để thay thế relevance của nội dung.

### 6.2. Vì sao nên đặt rank feature trong should?

Nếu đặt một rank_feature query vào `must`, document thiếu feature đó có thể không khớp query và bị loại. Đây thường là hành vi không mong muốn khi feature chỉ là tín hiệu tùy chọn.

Ví dụ:
- Document cũ chưa có field popularity.
- Một nguồn mới chưa có điểm editorial.
- Một số loại document không áp dụng feature nhất định.

Đặt feature trong `should` với minimum bằng 0 giúp thiếu feature không tự động loại document. Document có feature được thêm điểm; document thiếu feature vẫn có thể khớp các điều kiện bắt buộc.

### 6.3. Quy tắc mặc định của should

Nếu bool có `must` hoặc `filter` và có `should` nhưng không khai báo `minimum_should_match`, mặc định là 0. Khi bool chỉ có `should`, mặc định là 1.

Dù đã biết quy tắc, nên khai báo tường minh:

- `minimum_should_match: 0` nếu chỉ muốn tăng điểm.
- `minimum_should_match: 1` nếu ít nhất một feature/nhánh phải khớp.
- Giá trị lớn hơn nếu nghiệp vụ yêu cầu số lượng tín hiệu tối thiểu.

Đừng để việc thêm một filter trong tương lai vô tình thay đổi ý nghĩa của `should`.

### 6.4. Nhiều tín hiệu cùng đóng góp

Khi nhiều rank_feature query cùng khớp trong `should`, các đóng góp scoring được kết hợp vào score bool cùng các query scoring khác. Không nên giả định giá trị feature được cộng trực tiếp vào BM25 ở dạng thô; mỗi query có hàm biến đổi và boost riêng.

Cần cân bằng các nguồn điểm:

- BM25 có thể thay đổi theo độ dài title, tần suất term và corpus.
- Popularity có thể có phân phối lệch mạnh.
- Editorial score có thể nằm trong thang nhỏ.
- Source authority có thể được cập nhật không thường xuyên.

Dùng `_explain` để xem đóng góp thực tế và đánh giá thứ hạng trên tập truy vấn đại diện.

## 7. Rank Feature và các cách điều chỉnh score khác

### 7.1. So sánh với field_value_factor

`field_value_factor` trong `function_score` có thể dùng một field số thông thường để biến đổi giá trị và tác động tới score. Nó phù hợp khi ứng dụng cần tái sử dụng field số đã có, có doc values hoặc cần các modifier khác.

`rank_feature` được thiết kế riêng cho ranking feature dương và có cách lưu/truy vấn tối ưu cho mục đích này. Nếu feature chủ yếu dùng để tăng relevance, đây thường là lựa chọn đáng cân nhắc.

### 7.2. So sánh với script_score

`script_score` cho phép biểu diễn công thức tùy biến hơn, kết hợp nhiều field hoặc logic phức tạp. Đổi lại, script scoring có thể tốn tài nguyên và cần kiểm soát chặt chẽ.

Chọn công cụ theo độ phức tạp:

| Nhu cầu | Công cụ có thể phù hợp |
|---|---|
| Một feature dương chuyên cho ranking | `rank_feature` |
| Nhiều feature dương có tên trong một object | `rank_features` + `rank_feature` query |
| Field số hiện có, cần modifier chuẩn | `function_score` + `field_value_factor` |
| Công thức đặc thù, nhiều phép tính | `script_score` sau khi đánh giá chi phí |
| Điều kiện bắt buộc/loại trừ | `bool.filter` / `must_not`, không phải scoring function |

Không nên chuyển mọi bài toán ranking sang script chỉ vì dễ viết một công thức. Dùng cơ chế chuyên biệt trước, rồi mới tăng độ tùy biến khi có yêu cầu đo được.

### 7.3. Rank Feature không thay thế sort theo field

Nếu ứng dụng cần sắp xếp **đúng theo giá trị thô** như popularity giảm dần, sort trên field số thông thường có thể phù hợp hơn. Rank feature query biến giá trị thành điểm số, kết hợp với những query khác và không phải một phép sort raw-value.

Nếu cần cả hai:
- Lưu `popularity_rank` kiểu `rank_feature` để dùng trong scoring.
- Lưu `popularity_value` kiểu `long` hoặc kiểu số phù hợp để sort, range và aggregation.

Đổi lại, dữ liệu có thể được lưu hai lần; pipeline cập nhật phải giữ hai field đồng bộ.

## 8. Thiết kế và quản trị tín hiệu tĩnh

### 8.1. Định nghĩa ý nghĩa trước khi chọn thang điểm

Không nên tạo field `quality_score` mà không có định nghĩa. Cần ghi rõ:

- Tín hiệu đo điều gì.
- Giá trị cao/thấp có nghĩa gì.
- Phạm vi giá trị hợp lệ.
- Nguồn dữ liệu và cách tính.
- Chu kỳ cập nhật.
- Document nào có thể thiếu tín hiệu.
- Chủ sở hữu nghiệp vụ.
- Khi nào cần reset hoặc loại bỏ tín hiệu.

Ví dụ `popularity_rank` có thể là điểm tổng hợp từ lượt đọc trong 30 ngày, đã điều chỉnh theo loại nội dung. Đó là định nghĩa riêng của sản phẩm, không phải một chỉ số có sẵn của Elasticsearch.

### 8.2. Chuẩn hóa và kiểm soát outlier

Nếu popularity có giá trị từ 1 đến 10.000.000, còn editorial quality từ 1 đến 10, không nên dùng cùng một hàm và pivot mà không xem phân phối.

Các bước thường cần:

1. Phân tích histogram/percentile của từng feature.
2. Xác định giá trị ngoại lai và cách clipping/normalization.
3. Chọn pivot hoặc scaling factor theo thang feature.
4. Kiểm tra những document có giá trị cực lớn.
5. Đánh giá score contribution qua `_explain`.
6. Đo thứ hạng với truy vấn thật và nhãn relevance.

Saturation giúp giảm ảnh hưởng của outlier, nhưng không thay thế bước hiểu phân phối dữ liệu.

### 8.3. Freshness là tín hiệu có thời gian

Không nên đưa timestamp epoch lớn trực tiếp vào rank feature chỉ vì “mới hơn thì lớn hơn”. Timestamp hiện tại có thể lớn hơn nhiều so với pivot và làm hàm bão hòa gần như giống nhau cho mọi document.

Có thể:
- Tính trước `freshness_score` dương từ tuổi document và cập nhật theo chu kỳ.
- Dùng decay function nếu cần tính độ mới theo thời điểm query.
- Dùng range/filter nếu document quá cũ không còn đủ điều kiện xuất hiện.

Nếu freshness cần phản ứng theo thời gian thực, tín hiệu được tính trước có thể bị cũ. Hãy chọn chiến lược phù hợp với độ mới yêu cầu.

### 8.4. Tín hiệu thiếu và dữ liệu chưa hoàn thiện

Khi document không có feature:
- Query `rank_feature` chạy độc lập không tạo hit cho document thiếu feature.
- Trong `bool.should` tùy chọn, document vẫn có thể được trả về qua must/filter nhưng không nhận đóng góp điểm từ feature đó.
- Nếu thiếu feature là lỗi dữ liệu, cần một quy trình backfill hoặc kiểm tra chất lượng riêng.

Đừng mặc định feature thiếu tương đương giá trị 0 trong mọi ngữ cảnh. Nếu nghiệp vụ cần phân biệt “không có dữ liệu” và “điểm thực sự thấp”, lưu thêm field trạng thái.

### 8.5. Cập nhật feature

Tín hiệu tĩnh có thể được cập nhật qua Index/Update API hoặc pipeline ingest/batch. Ví dụ cập nhật popularity:

```http
POST /articles/_update/a01
{
  "doc": {
    "popularity_rank": 42,
    "popularity_value": 42
  }
}
```

Nếu dùng `rank_features`:

```http
POST /articles/_update/a01
{
  "doc": {
    "ranking_signals": {
      "popularity": 42,
      "editorial_quality": 8
    }
  }
}
```

Với object feature, hãy xác minh semantics merge/replace của thao tác update trong client và phiên bản đang dùng; nếu cần cập nhật một key mà bảo toàn các key khác, kiểm tra document sau update để bảo đảm không vô tình ghi đè cả object. Có thể dùng script update hoặc xây lại object đầy đủ theo chính sách ứng dụng.

Cập nhật hàng loạt cần cân nhắc Bulk API, refresh cadence và độ trễ để feature mới xuất hiện trong Search. Thay đổi document vẫn chịu cơ chế near-real-time visibility.

## 9. Thực hành: so sánh BM25 baseline và Rank Feature

Bài lab dùng Kibana Dev Tools Console. Index riêng là `es-lab-rank-feature-005`. Trước khi tạo:

```http
HEAD /es-lab-rank-feature-005
```

Nếu index đã tồn tại, chọn một tên mới và thay nhất quán trong mọi request. Không xóa hoặc ghi đè index chứa dữ liệu khác.

### 9.1. Tạo mapping

```http
PUT /es-lab-rank-feature-005
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "popularity_rank": {
        "type": "rank_feature"
      },
      "editorial_rank": {
        "type": "rank_feature"
      },
      "url_length_rank": {
        "type": "rank_feature",
        "positive_score_impact": false
      },
      "ranking_signals": {
        "type": "rank_features"
      },
      "popularity_value": {
        "type": "long"
      }
    }
  }
}
```

Mapping có:

- Hai field rank feature dương: popularity và editorial.
- Một field rank feature nghịch: url length.
- Một object `rank_features` chứa nhiều feature.
- Một field số thông thường `popularity_value` để minh họa sort/aggregation nếu cần.

Kiểm tra mapping:

```http
GET /es-lab-rank-feature-005/_mapping
```

### 9.2. Nạp sáu document đối chứng

```http
POST /es-lab-rank-feature-005/_bulk
{"index":{"_id":"d01"}}
{"title":"Elasticsearch căn bản","category":"search","status":"published","popularity_rank":90,"editorial_rank":8,"url_length_rank":12,"ranking_signals":{"popularity":90,"editorial_quality":8,"source_authority":5},"popularity_value":90}
{"index":{"_id":"d02"}}
{"title":"Elasticsearch thực hành","category":"search","status":"published","popularity_rank":25,"editorial_rank":9,"url_length_rank":18,"ranking_signals":{"popularity":25,"editorial_quality":9,"source_authority":7},"popularity_value":25}
{"index":{"_id":"d03"}}
{"title":"Elasticsearch nâng cao","category":"search","status":"published","popularity_rank":60,"editorial_rank":4,"url_length_rank":10,"ranking_signals":{"popularity":60,"editorial_quality":4,"source_authority":6},"popularity_value":60}
{"index":{"_id":"d04"}}
{"title":"Elasticsearch tài liệu lưu trữ","category":"search","status":"archived","popularity_rank":200,"editorial_rank":10,"url_length_rank":8,"ranking_signals":{"popularity":200,"editorial_quality":10,"source_authority":10},"popularity_value":200}
{"index":{"_id":"d05"}}
{"title":"Java và Spring Data","category":"application","status":"published","popularity_rank":100,"editorial_rank":7,"url_length_rank":14,"ranking_signals":{"popularity":100,"editorial_quality":7,"source_authority":5},"popularity_value":100}
{"index":{"_id":"d06"}}
{"title":"Elasticsearch Vector Search","category":"search","status":"published","popularity_rank":5,"editorial_rank":10,"url_length_rank":22,"ranking_signals":{"popularity":5,"editorial_quality":10,"source_authority":8},"popularity_value":5}
```

Ý nghĩa dataset:

- `d01`: phổ biến cao, editorial khá.
- `d02`: phổ biến vừa, editorial cao.
- `d03`: phổ biến khá, editorial thấp hơn.
- `d04`: phổ biến rất cao nhưng archived; phải bị loại bằng filter.
- `d05`: phổ biến cao nhưng không liên quan title query.
- `d06`: popularity thấp nhưng editorial cao.

Tất cả feature trong ví dụ đều dương. `d04` được đưa vào để chứng minh tín hiệu xếp hạng không thay thế điều kiện trạng thái.

Kiểm tra Bulk response có `errors: false` và sáu item thành công. Sau đó refresh:

```http
POST /es-lab-rank-feature-005/_refresh
GET /es-lab-rank-feature-005/_count
```

Kỳ vọng `count: 6`.

### 9.3. T01 — Baseline chỉ dùng BM25 và filter trạng thái

```http
POST /es-lab-rank-feature-005/_search
{
  "size": 10,
  "_source": ["title", "status", "popularity_value"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "published"
          }
        }
      ]
    }
  }
}
```

Expected IDs: **`d01`, `d02`, `d03`, `d06`**. `d04` bị loại vì archived; `d05` không khớp title.

Không cố định thứ tự của baseline trong bài học vì BM25 phụ thuộc term statistics và nội dung thực tế. Ghi lại thứ tự thực tế của cluster để làm baseline so sánh trước/sau.

### 9.4. T02 — Rank Feature làm tín hiệu phụ trong should

```http
POST /es-lab-rank-feature-005/_search
{
  "size": 10,
  "_source": ["title", "status", "popularity_value"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "published"
          }
        }
      ],
      "should": [
        {
          "rank_feature": {
            "field": "popularity_rank",
            "saturation": {
              "pivot": 10
            },
            "boost": 1.5
          }
        },
        {
          "rank_feature": {
            "field": "editorial_rank",
            "saturation": {
              "pivot": 5
            },
            "boost": 0.8
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
```

Expected set vẫn là **`d01`, `d02`, `d03`, `d06`**. Rank feature thay đổi score, không thay đổi điều kiện đủ điều kiện vì nó nằm trong `should` tùy chọn.

Quan sát `_score` và so sánh với T01. Thứ tự cuối là tổng hợp giữa BM25 và các feature; không giả định document popularity cao nhất luôn đứng đầu nếu relevance text và editorial signal khác nhau.

### 9.5. T03 — Cô lập popularity để quan sát thứ tự theo feature

Để nhìn rõ tác động của một tín hiệu, chạy query chỉ dùng rank feature trong scoring và filter published:

```http
POST /es-lab-rank-feature-005/_search
{
  "size": 10,
  "_source": ["title", "popularity_value"],
  "query": {
    "bool": {
      "must": [
        {
          "rank_feature": {
            "field": "popularity_rank",
            "saturation": {
              "pivot": 10
            }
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
          "term": {
            "category": "search"
          }
        }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "_id": "asc" }
  ]
}
```

Expected IDs theo score giảm dần: **`d01`, `d03`, `d02`, `d06`**. Vì chỉ popularity feature quyết định score trong nhóm này và saturation tăng đơn điệu theo giá trị dương, thứ tự phải phản ánh popularity 90, 60, 25, 5.

Đây là test cô lập để hiểu feature; query production thường cần kết hợp text relevance, filter và các tín hiệu khác.

### 9.6. T04 — Ưu tiên chất lượng biên tập

```http
POST /es-lab-rank-feature-005/_search
{
  "size": 10,
  "_source": ["title", "editorial_rank"],
  "query": {
    "bool": {
      "must": [
        {
          "rank_feature": {
            "field": "editorial_rank",
            "saturation": {
              "pivot": 5
            }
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
          "term": {
            "category": "search"
          }
        }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "_id": "asc" }
  ]
}
```

Expected IDs theo score giảm dần: **`d06`, `d02`, `d01`, `d03`** vì editorial values lần lượt 10, 9, 8, 4. Query minh họa việc thay feature có thể thay đổi ưu tiên mà không đổi tập document đủ điều kiện.

### 9.7. T05 — Feature có tác động âm: giá trị thấp được ưu tiên

```http
POST /es-lab-rank-feature-005/_search
{
  "size": 10,
  "_source": ["title", "url_length_rank"],
  "query": {
    "bool": {
      "must": [
        {
          "rank_feature": {
            "field": "url_length_rank",
            "saturation": {
              "pivot": 20
            }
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
          "term": {
            "category": "search"
          }
        }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "_id": "asc" }
  ]
}
```

Expected IDs theo score giảm dần: **`d03`, `d01`, `d02`, `d06`**, vì URL length là 10, 12, 18, 22 và mapping đặt `positive_score_impact: false`.

Điều này cho thấy giá trị feature vẫn dương, nhưng tác động scoring được đảo chiều theo ý nghĩa đã khai báo.

### 9.8. T06 — Query một feature trong rank_features

```http
POST /es-lab-rank-feature-005/_search
{
  "size": 10,
  "_source": ["title", "ranking_signals"],
  "query": {
    "bool": {
      "must": [
        {
          "rank_feature": {
            "field": "ranking_signals.popularity",
            "saturation": {
              "pivot": 10
            }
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
          "term": {
            "category": "search"
          }
        }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "_id": "asc" }
  ]
}
```

Expected IDs: **`d01`, `d03`, `d02`, `d06`**. Đây là cùng tín hiệu popularity được lưu dưới key `ranking_signals.popularity` thay vì field riêng.

### 9.9. T07 — Thiếu feature không loại document khi đặt trong should

Để minh họa feature tùy chọn, có thể index thêm document mới không có `editorial_rank` nhưng vẫn published và title khớp. Trong môi trường lab, ví dụ tạo document `d07`:

```http
PUT /es-lab-rank-feature-005/_doc/d07
{
  "title": "Elasticsearch ghi chú bổ sung",
  "category": "search",
  "status": "published",
  "popularity_rank": 12,
  "url_length_rank": 16,
  "ranking_signals": {
    "popularity": 12
  },
  "popularity_value": 12
}
```

Sau refresh, chạy query:

```http
POST /es-lab-rank-feature-005/_search
{
  "size": 10,
  "_source": ["title", "editorial_rank"],
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Elasticsearch" } }
      ],
      "filter": [
        { "term": { "status": "published" } }
      ],
      "should": [
        {
          "rank_feature": {
            "field": "editorial_rank",
            "saturation": {
              "pivot": 5
            }
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
```

`d07` vẫn có thể xuất hiện vì nó thỏa must/filter; nó chỉ không nhận score contribution từ `editorial_rank`. Nếu chuyển rank_feature đó sang `must`, document thiếu feature sẽ không thỏa điều kiện query con.

### 9.10. T08 — So sánh sort raw value với score feature

Nếu cần sort đúng theo popularity thô, dùng field số thường:

```http
POST /es-lab-rank-feature-005/_search
{
  "size": 10,
  "_source": ["title", "popularity_value"],
  "query": {
    "term": {
      "status": "published"
    }
  },
  "sort": [
    { "popularity_value": "desc" },
    { "_id": "asc" }
  ]
}
```

Đây là sort theo `popularity_value`, không phải rank_feature scoring. Nó không cộng popularity vào BM25; sort sẽ ưu tiên giá trị thô theo thứ tự được chỉ định.

Nếu mục tiêu là kết hợp relevance text và popularity, dùng rank_feature trong scoring. Nếu mục tiêu là sắp xếp tuyệt đối theo giá trị popularity, dùng numeric sort. Hai hành vi có semantics khác nhau.

## 10. So sánh kết quả và đánh giá ranking

### 10.1. Expected IDs và thứ tự

| Test | Query | Expected set/order |
|---|---|---|
| T01 | BM25 baseline + status published | `d01, d02, d03, d06`; thứ tự ghi nhận từ cluster |
| T02 | BM25 + popularity + editorial trong should | Cùng tập `d01, d02, d03, d06`; thứ tự theo score thực tế |
| T03 | Chỉ popularity rank feature | `d01, d03, d02, d06` |
| T04 | Chỉ editorial rank feature | `d06, d02, d01, d03` |
| T05 | Negative impact của URL length | `d03, d01, d02, d06` |
| T06 | `rank_features.popularity` | `d01, d03, d02, d06` |
| T07 | Thiếu editorial feature trong should tùy chọn | `d07` vẫn được phép xuất hiện |
| T08 | Sort raw popularity_value | Thứ tự theo số thô, không phải score |

T01/T02 không có thứ tự cố định được ghi sẵn vì score kết hợp phụ thuộc BM25 và trọng số. Trong môi trường kiểm thử, lưu thứ tự baseline thực tế, rồi so sánh thứ hạng sau khi thêm tín hiệu. Đừng đặt một thứ tự mong muốn tùy ý nếu chưa có nhãn relevance.

### 10.2. Đánh giá offline

Một bộ truy vấn đánh giá nên có:

- Query đại diện cho các ý định tìm kiếm.
- Tập document ứng viên.
- Nhãn relevance do nghiệp vụ/biên tập đánh giá.
- Baseline ranking trước khi thêm feature.
- Ranking sau khi thêm từng feature và sau khi kết hợp.
- Những trường hợp feature thiếu, cực lớn, cực nhỏ và dữ liệu cũ.

Các chỉ số có thể dùng:

| Chỉ số | Ý nghĩa |
|---|---|
| Precision@K | Tỷ lệ kết quả phù hợp trong K kết quả đầu |
| Recall@K | Bao nhiêu document liên quan được tìm thấy trong K kết quả đầu |
| MRR | Vị trí kết quả đúng đầu tiên |
| nDCG@K | Chất lượng thứ hạng có xét mức độ relevance |
| Zero-result rate | Tỷ lệ truy vấn không có kết quả |
| Latency p95/p99 | Độ trễ ở phần đuôi phân phối |

Một tín hiệu popularity có thể cải thiện CTR nhưng làm giảm nDCG nếu đẩy nội dung phổ biến nhưng kém liên quan lên cao. Vì vậy, không tối ưu một chỉ số hành vi đơn lẻ.

### 10.3. Search Explain

Dùng `explain` để xem đóng góp của rank feature:

```http
POST /es-lab-rank-feature-005/_search
{
  "explain": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Elasticsearch" } }
      ],
      "filter": [
        { "term": { "status": "published" } }
      ],
      "should": [
        {
          "rank_feature": {
            "field": "popularity_rank",
            "saturation": {
              "pivot": 10
            },
            "boost": 1.5
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
```

Trong explanation, xem phần đóng góp từ query full-text và rank_feature. Chuỗi giải thích nội bộ có thể thay đổi theo phiên bản; dùng nó để chẩn đoán, không parse cứng làm contract ứng dụng.

### 10.4. Profile API và tối ưu

Rank feature query được thiết kế để xếp hạng hiệu quả. Elasticsearch có thể tối ưu bỏ qua một số hit không còn cạnh tranh cho top kết quả khi sort theo score, với điều kiện phù hợp như không yêu cầu đếm chính xác toàn bộ hits. Khi bật `track_total_hits: true`, một số tối ưu bỏ qua hit không cạnh tranh có thể không còn áp dụng.

Có thể khảo sát:

```http
POST /es-lab-rank-feature-005/_search
{
  "profile": true,
  "track_total_hits": false,
  "query": {
    "rank_feature": {
      "field": "popularity_rank",
      "saturation": {
        "pivot": 10
      }
    }
  }
}
```

Profile có overhead và chỉ nên dùng khi điều tra. Không suy ra latency production từ một index lab sáu document.

## 11. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng rank_feature cho điều kiện bắt buộc | Document không đủ feature có thể bị loại hoặc được xếp sai ý nghĩa | Dùng filter cho eligibility |
| Đặt rank_feature trong filter | Score contribution bị bỏ qua | Đặt trong must/should theo mục đích |
| Dùng giá trị 0 hoặc âm | Giá trị không được lập chỉ mục như feature hợp lệ | Chuẩn hóa thành số dương hoặc để thiếu có chủ đích |
| Chọn pivot không theo phân phối | Tín hiệu quá yếu hoặc bão hòa quá sớm | Xem percentile/histogram và benchmark |
| Popularity lấn át relevance | Nội dung nổi tiếng nhưng không phù hợp đứng cao | Giảm boost, thay hàm, đánh giá nDCG/Precision@K |
| Trộn nhiều feature không có thang đo | Một feature áp đảo các feature còn lại | Chuẩn hóa, clipping và hiệu chỉnh boost |
| Dùng timestamp thô làm freshness | Giá trị quá lớn khiến hàm bão hòa | Tính freshness score hoặc dùng decay function |
| Cần sort nhưng chỉ lưu rank_feature | Không có field số thích hợp cho raw sort/aggregation | Lưu thêm numeric field |
| Dữ liệu feature không đồng bộ | Score khác nhau giữa các field liên quan | Cập nhật qua một pipeline có kiểm soát |
| Feature cũ nhưng không có chu kỳ refresh dữ liệu | Ranking phản ánh hành vi quá khứ | Backfill/recompute và theo dõi tuổi dữ liệu |
| Dùng feature để thay quyền truy cập | Document không hợp lệ vẫn có thể xuất hiện | Áp dụng security/filter bắt buộc ở server |
| Không có baseline | Không biết ranking có cải thiện không | Lưu baseline và tập truy vấn chuẩn |

## 12. Quy trình triển khai tín hiệu tĩnh

Một quy trình thực tế có thể đi theo các bước:

```mermaid
flowchart TD
    A["Xác định mục tiêu ranking"] --> B["Định nghĩa tín hiệu và nguồn dữ liệu"]
    B --> C["Phân tích phân phối, chuẩn hóa giá trị dương"]
    C --> D["Thiết kế rank_feature/rank_features mapping"]
    D --> E["Index hoặc backfill feature"]
    E --> F["Tạo baseline query và golden queries"]
    F --> G["Thử saturation/log/sigmoid và boost"]
    G --> H["Kiểm tra _explain, expected IDs, nDCG@K"]
    H --> I{"Chất lượng và latency đạt?"}
    I -->|Không| J["Điều chỉnh feature, pivot, boost hoặc loại tín hiệu"]
    J --> G
    I -->|Có| K["Triển khai có version và theo dõi"]
    K --> L["Định kỳ cập nhật, đánh giá và rollback khi cần"]
```

Trước khi phát hành, cần xác định:

1. Tín hiệu có thực sự cải thiện kết quả theo nhãn relevance không?
2. Document thiếu feature được xử lý ra sao?
3. Giá trị outlier có bị kiểm soát không?
4. Tín hiệu có khiến document phổ biến nhưng không liên quan vượt lên không?
5. Có thể tái tạo ranking từ phiên bản feature và query config không?
6. Có cách rollback boost hoặc tắt feature nhanh không?

## 13. Lưu ý khi tích hợp Java / Spring Data Elasticsearch

Trong ứng dụng Java, Query DSL có thể được xây bằng Elasticsearch Java API Client, Spring Data Elasticsearch hoặc native query. Dù chọn abstraction nào, semantics vẫn đến từ mapping và query trên cluster.

Các nguyên tắc:

- Khai báo mapping `rank_feature`/`rank_features` bằng index template hoặc quy trình tạo index được version hóa.
- Tính tín hiệu trong domain/service/ETL hoặc ingest pipeline có kiểm soát; không để client không tin cậy tự gửi điểm ranking.
- Giữ field numeric thông thường nếu ứng dụng cần sort, range hoặc aggregation theo giá trị thô.
- Dùng bool `filter` cho điều kiện đủ điều kiện, bool `should` cho feature ranking tùy chọn.
- Kiểm tra `minimum_should_match` tường minh.
- Dùng integration test trên cluster tương thích để kiểm tra mapping, query và thứ hạng.
- Khi cập nhật nhiều feature, bảo đảm object `rank_features` được merge/replace đúng như thiết kế và kiểm tra document sau update.
- Ghi log phiên bản ranking configuration/feature pipeline để có thể tái hiện sự thay đổi.

Nếu API abstraction cấp cao không biểu diễn đủ query `rank_feature`, có thể dùng native Query DSL theo khả năng của phiên bản Spring Data. Không sao chép tên builder từ phiên bản khác mà chưa kiểm tra dependency đang dùng.

## 14. Câu hỏi tự kiểm tra

1. Tín hiệu tĩnh phục vụ xếp hạng là gì? Khác gì với điều kiện filter bắt buộc?
2. `rank_feature` và `rank_features` khác nhau thế nào?
3. Vì sao giá trị của rank feature phải dương?
4. Khi popularity bằng 0, nên xử lý thế nào thay vì gửi số 0?
5. `positive_score_impact: false` biểu diễn ý nghĩa gì?
6. Hàm saturation có dạng cơ bản nào và pivot điều khiển điều gì?
7. Khi nào có thể cân nhắc log thay vì saturation?
8. `sigmoid` dùng pivot và exponent để điều chỉnh điều gì?
9. Vì sao nên đặt rank_feature tùy chọn trong `bool.should`?
10. Nếu bool có must/filter và should nhưng không khai báo minimum, should mặc định có bắt buộc không?
11. Nếu rank_feature nằm trong filter context, score contribution có được sử dụng không?
12. Vì sao rank feature không thay thế field số thông thường khi cần sort/aggregation?
13. Khi nào `rank_features` hữu ích hơn nhiều field `rank_feature` riêng?
14. Vì sao không nên dùng timestamp epoch thô làm freshness feature?
15. `_explain` giúp trả lời câu hỏi gì khi kết hợp BM25 và rank feature?
16. Những chỉ số offline nào giúp đánh giá chất lượng ranking?
17. Vì sao popularity cao không nhất thiết đồng nghĩa relevance cao?
18. Làm sao xử lý document chưa có một feature nhưng vẫn đủ điều kiện xuất hiện?
19. Khi nào nên dùng `function_score` hoặc `script_score` thay vì rank_feature?
20. Trong Java/Spring Data Elasticsearch, cần kiểm tra gì khi cập nhật object rank_features?

**Đáp án định hướng:**

1. Giá trị gắn với document, tương đối ổn định, dùng điều chỉnh thứ hạng; filter quyết định document có được phép xuất hiện.
2. Một field feature đơn so với một object chứa nhiều feature có tên.
3. Rank feature field chỉ lập chỉ mục giá trị dương; 0/âm không tạo feature hợp lệ.
4. Để feature không có giá trị hoặc dùng trạng thái riêng nếu cần phân biệt missing với zero.
5. Giá trị thấp hơn có tác động tốt hơn tới score.
6. `S/(S + pivot)`; pivot là vùng giá trị mà hàm đạt một nửa mức bão hòa.
7. Khi phân phối lệch mạnh và cần nén ảnh hưởng giá trị lớn.
8. Pivot định vị vùng chuyển tiếp; exponent điều chỉnh hình dạng/độ dốc.
9. Để feature chỉ bổ sung điểm và không loại document thiếu feature.
10. Không; mặc định minimum là 0 khi có must hoặc filter.
11. Không; filter context bỏ qua score.
12. Rank feature được tối ưu cho scoring, không phải raw numeric operations.
13. Khi có nhiều tín hiệu có tên cùng nhóm và schema phù hợp.
14. Vì timestamp lớn có thể làm saturation bão hòa cho gần như mọi document; nên tính freshness score/decay.
15. Đóng góp score của từng query clause và lý do hit có điểm số đó.
16. Precision@K, Recall@K, MRR, nDCG@K, zero-result rate.
17. Popularity phản ánh hành vi/độ phổ biến, không bảo đảm phù hợp query.
18. Đặt feature trong should với minimum 0, còn must/filter vẫn quyết định eligibility.
19. Khi cần modifier trên field số hiện có hoặc công thức tùy biến.
20. Semantics merge/replace, bảo toàn các key khác, mapping và kết quả sau update.

## 15. Ghi nhớ

**Rank Feature đưa tín hiệu số gắn với document vào relevance scoring.** `rank_feature` phù hợp với một tín hiệu; `rank_features` gom nhiều tín hiệu có tên. Các hàm `saturation`, `log` và `sigmoid` biến đổi giá trị thô; `positive_score_impact` cho phép biểu diễn trường hợp giá trị thấp được ưu tiên.

Trong query thực tế, hãy tìm nội dung bằng BM25, áp dụng eligibility bằng filter và thêm tín hiệu tĩnh tùy chọn trong `bool.should`. Định nghĩa thang điểm, xử lý feature thiếu, hiệu chỉnh pivot/boost và đánh giá trên golden queries trước khi phát hành. Nếu cần sort hoặc aggregation theo giá trị thô, lưu thêm numeric field phù hợp. Cách thiết kế này giúp tín hiệu phổ biến, chất lượng và uy tín cải thiện thứ hạng mà vẫn giữ nội dung liên quan và các quy tắc nghiệp vụ làm nền tảng cho kết quả tìm kiếm.

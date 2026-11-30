# Span query và Intervals query cho quan hệ vị trí từ

## Mục tiêu bài học

Trong chương **Truy vấn kết hợp** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, đôi khi chỉ tìm thấy tất cả từ khóa trong một document là chưa đủ. Người dùng có thể yêu cầu các từ xuất hiện gần nhau, theo đúng thứ tự, nằm trong phần đầu văn bản, hoặc không bị ngăn cách bởi một thuật ngữ cụ thể. Những yêu cầu này cần thông tin **vị trí token** được lưu trong chỉ mục.

Elasticsearch cung cấp hai nhóm truy vấn chuyên cho quan hệ vị trí:

- **Span queries** là nhóm truy vấn mức thấp, kết hợp các term/span để diễn đạt vị trí, khoảng cách và quan hệ bao chứa.
- **Intervals query** là cách mô tả quy tắc vị trí ở mức cao hơn, có thể kết hợp các điều kiện match, thứ tự, khoảng cách, lựa chọn và bộ lọc quan hệ.

Sau bài học, bạn có thể:

1. Giải thích vì sao Span và Intervals cần field có thông tin vị trí (*positions*).
2. Phân biệt tìm thấy nhiều term với tìm thấy các term trong một quan hệ vị trí cụ thể.
3. Sử dụng `span_term`, `span_near`, `span_first`, `span_not`, `span_or` và `span_multi`.
4. Dùng `intervals.match`, `all_of`, `any_of` và các filter quan hệ để diễn đạt truy vấn dễ đọc.
5. Phân biệt `slop` của Span Near với `max_gaps` của Intervals.
6. Kiểm chứng vị trí token bằng `_analyze`, kiểm tra mapping và so sánh kết quả trên tập dữ liệu đối chứng.
7. Chọn đúng công cụ cho tìm kiếm cụm từ, proximity search, thuật ngữ có thứ tự và các điều kiện ngôn ngữ trong ứng dụng Java/Spring Data Elasticsearch.

Bài sử dụng REST API trong Kibana Dev Tools. Cú pháp chi tiết và những khả năng rewrite có thể khác theo phiên bản; hãy chạy ví dụ trên index lab có mapping được kiểm soát.

## 1. Tại sao vị trí từ quan trọng?

Giả sử người dùng tìm hai từ `quick` và `fox`. Có nhiều document chứa cả hai từ:

- `quick brown fox jumps`
- `fox quick brown jumps`
- `quick brown agile fox`
- `quick brown dog and fox`

Nếu chỉ dùng hai điều kiện term kết hợp bằng bool, tất cả document có cả hai term đều có thể khớp, dù các từ cách nhau xa hoặc xuất hiện ngược thứ tự.

Nhưng yêu cầu tìm kiếm có thể cụ thể hơn:

- “quick” phải đứng trước “fox”.
- Hai từ chỉ được cách nhau tối đa một token.
- “quick” phải xuất hiện trong vài vị trí đầu.
- Cụm “quick fox” phải không có từ “red” xen giữa.
- “quick” hoặc từ đồng nghĩa “fast” phải đứng gần “fox”.

Những yêu cầu này không chỉ nói về **sự hiện diện của term**, mà còn về **vị trí tương đối giữa các term**.

### 1.1. Từ được lập chỉ mục cùng với vị trí

Với analyzer chuẩn, chuỗi:

```text
quick brown fox jumps
```

có thể tạo token stream khái niệm:

| Token | Position |
|---|---:|
| `quick` | 0 |
| `brown` | 1 |
| `fox` | 2 |
| `jumps` | 3 |

Vị trí thường bắt đầu từ 0 trong ví dụ đơn giản. Token filter có thể làm thay đổi position increment, tạo khoảng trống vị trí hoặc nhiều nhánh token; do đó luôn kiểm tra bằng `_analyze` khi analyzer phức tạp.

Một document khác:

```text
fox quick brown jumps
```

có vị trí:

| Token | Position |
|---|---:|
| `fox` | 0 |
| `quick` | 1 |
| `brown` | 2 |
| `jumps` | 3 |

Hai document đều chứa `quick` và `fox`, nhưng quan hệ thứ tự khác nhau. Span/Intervals query có thể biểu diễn sự khác biệt đó.

### 1.2. Positions khác offsets

- **Position** biểu diễn vị trí logic của token trong chuỗi token, dùng cho phrase/proximity query.
- **Offset** biểu diễn khoảng ký tự trong văn bản nguồn, hữu ích cho highlighting và một số thao tác xử lý văn bản.

Span và Intervals chủ yếu dựa trên **positions**. Chỉ bật offsets hoặc lưu term vector offsets không thay thế việc field phải có vị trí trong postings.

## 2. Điều kiện mapping: field phải lưu positions

### 2.1. Text field mặc định có positions

Với field `text` thông thường, Elasticsearch mặc định lập chỉ mục thông tin vị trí cần cho phrase/proximity query. Mapping có thể khai báo:

```json
{
  "properties": {
    "body": {
      "type": "text",
      "analyzer": "standard"
    }
  }
}
```

Field `body` có thể dùng Span và Intervals query.

### 2.2. `index_options` ảnh hưởng khả năng truy vấn vị trí

Thuộc tính `index_options` điều khiển thông tin được lưu trong postings. Với text field, các mức thường gặp gồm:

| Giá trị | Thông tin chính | Dùng Span/Intervals theo vị trí? |
|---|---|---|
| `docs` | Chỉ document ID có term | Không có positions |
| `freqs` | Document ID và tần suất term | Không có positions |
| `positions` | Document ID, tần suất và vị trí term | **Có** |
| `offsets` | Có thêm offset ký tự | Có positions và offsets |

Nếu mapping cố ý đặt `index_options: docs` hoặc `freqs`, query cần positions có thể báo lỗi vì field không lưu thông tin đó. Với text field thông thường, giữ mặc định `positions` trừ khi có lý do tối ưu lưu trữ được đo kiểm.

Ví dụ mapping không phù hợp với Span/Intervals:

```json
{
  "properties": {
    "body_without_positions": {
      "type": "text",
      "index_options": "docs"
    }
  }
}
```

Không dùng field này cho proximity query. Việc đổi `index_options` của field đã được lập chỉ mục thường cần tạo index mới và reindex để xây lại postings với thông tin vị trí.

### 2.3. Keyword field không phải lựa chọn mặc định cho proximity

Field `keyword` thường phù hợp với exact match, sort và aggregation. Nó không lưu chuỗi thành các token có vị trí như một text field phân tích; vì vậy không nên chọn `keyword` cho Span/Intervals query trên từng từ.

Nếu ứng dụng cần cả tìm toàn văn và exact match, dùng multi-field:

```json
{
  "title": {
    "type": "text",
    "fields": {
      "keyword": {
        "type": "keyword"
      }
    }
  }
}
```

Dùng `title` cho query vị trí; dùng `title.keyword` cho exact value, sort hoặc aggregation. Không chạy Span query trên subfield keyword rồi mong nó hiểu các từ trong câu.

## 3. Hai nhóm truy vấn: Span và Intervals

### 3.1. Span queries

Span query là nhóm truy vấn mức thấp, xây dựng từ các span clause. Mỗi span mô tả một term hoặc một vùng vị trí. Những query khác kết hợp các span đó để thể hiện quan hệ:

- `span_term`: một term cụ thể.
- `span_near`: nhiều span ở gần nhau, có thể yêu cầu thứ tự.
- `span_first`: span phải nằm ở phần đầu theo giới hạn position.
- `span_not`: loại span có quan hệ vị trí với một span bị cấm.
- `span_or`: một trong nhiều span có thể khớp.
- `span_multi`: bọc một multi-term query như prefix/wildcard/regexp thành span.
- `span_containing` và `span_within`: biểu diễn quan hệ bao chứa giữa các span.

Span queries cho phép kiểm soát chi tiết nhưng DSL có thể dài và đòi hỏi người viết hiểu rõ term/position.

### 3.2. Intervals query

Intervals query mô tả các quy tắc vị trí theo cấu trúc dễ đọc hơn:

- `match`: khớp chuỗi đã được phân tích, có thể giới hạn khoảng cách và thứ tự.
- `all_of`: tất cả interval con phải xuất hiện theo quy tắc vị trí.
- `any_of`: một trong các interval con có thể khớp.
- `prefix`, `wildcard` hoặc `fuzzy`: tạo interval từ những kiểu term query được hỗ trợ.
- `filter`: giới hạn interval bằng quan hệ như trước/sau, chứa/nằm trong hoặc chồng lấn.

Intervals phù hợp khi quy tắc có nhiều thành phần và cần đọc như một mô tả nghiệp vụ. Nó cũng hỗ trợ biểu diễn token nhiều từ và quan hệ phức tạp mà không phải tự lắp quá nhiều span clause.

### 3.3. So sánh nhanh

| Tiêu chí | Span queries | Intervals query |
|---|---|---|
| Mức trừu tượng | Thấp, kết hợp các span clause | Cao hơn, mô tả interval rules |
| Term input | Thường chỉ định term đã được lập chỉ mục | `match` có thể phân tích chuỗi theo analyzer |
| Khoảng cách | `span_near.slop` | `match.max_gaps` hoặc `all_of.max_gaps` |
| Thứ tự | `in_order` | `ordered` |
| Kết hợp lựa chọn | `span_or` | `any_of` |
| Cụm nhiều từ | Lắp các span clause và kiểm soát positions | `match`/`all_of` có thể mô tả trực tiếp |
| Quan hệ không gian | `span_not`, `span_containing`, `span_within` | `filter` với containing/contained_by/before/after/overlapping |
| Khi phù hợp | Cần điều khiển mức term/span chi tiết | Cần DSL vị trí dễ đọc và dễ ghép quy tắc |

Hai nhóm có thể giải quyết một số bài toán giống nhau nhưng **không phải mọi cấu hình slop/max_gaps hay graph token đều tương đương tuyệt đối**. Hãy xác minh trên dataset thật, đặc biệt khi analyzer có synonym, stopword hoặc token graph.

## 4. Span Term: tìm một term ở cấp vị trí

### 4.1. Cú pháp

```http
GET /articles/_search
{
  "query": {
    "span_term": {
      "body": "quick"
    }
  }
}
```

`span_term` tìm term đã được lập chỉ mục trong field. Nó là query mức term, không chạy analyzer trên chuỗi query giống `match`.

Nếu analyzer đã chuyển `"Quick"` thành term `"quick"`, giá trị span term cần dùng là `quick`. Nếu analyzer folding dấu hoặc stemming, phải dùng term tương ứng sau phân tích.

### 4.2. Kiểm tra term trước khi viết span query

Dùng Analyze API:

```http
POST /articles/_analyze
{
  "field": "body",
  "text": "Quick brown fox"
}
```

Quan sát `tokens[].token` và `tokens[].position`. Nếu term không như dự kiến, hãy điều chỉnh giá trị trong span query hoặc analyzer/mapping.

### 4.3. Span Term là building block

`span_term` tự nó chỉ xác định một term. Nó chưa biểu diễn quan hệ giữa nhiều từ. Để diễn đạt “quick gần fox”, ta cần kết hợp hai span term bằng `span_near`.

## 5. Span Near: các term ở gần nhau

### 5.1. Cú pháp

```http
GET /articles/_search
{
  "query": {
    "span_near": {
      "clauses": [
        { "span_term": { "body": "quick" } },
        { "span_term": { "body": "fox" } }
      ],
      "slop": 1,
      "in_order": true
    }
  }
}
```

Ý nghĩa:

- `clauses`: các span cần kết hợp.
- `slop`: khoảng cách vị trí tối đa được phép giữa các span theo semantics của Span Near.
- `in_order: true`: các span phải xuất hiện theo đúng thứ tự khai báo.
- `in_order: false`: không bắt buộc thứ tự, nhưng vẫn giới hạn khoảng cách theo `slop`.

Với hai term `quick` và `fox`, `slop: 1` cho phép có một vị trí token không khớp nằm giữa chúng trong ví dụ đơn giản.

### 5.2. So sánh thứ tự

Văn bản:

```text
quick brown fox
fox quick brown
```

Với query `quick` rồi `fox`:

- `in_order: true` khớp trường hợp quick đứng trước fox.
- `in_order: false` cho phép cả trường hợp fox đứng trước quick nếu khoảng cách đáp ứng slop.

Đây là khác biệt giữa tìm cụm theo thứ tự và tìm các thuật ngữ gần nhau bất kể thứ tự.

### 5.3. Khoảng cách 0 và khoảng cách 1

Với văn bản:

```text
quick fox
quick brown fox
quick brown agile fox
```

- `slop: 0` yêu cầu hai span kề nhau trong ví dụ hai term.
- `slop: 1` cho phép một vị trí không khớp giữa chúng.
- `slop: 2` cho phép khoảng cách rộng hơn.

Với nhiều span clause, slop áp dụng cho quan hệ tổng thể giữa các span; không nên cộng khoảng cách theo cách suy đoán khi có nhiều term, đảo thứ tự hoặc token graph. Hãy tạo ví dụ nhỏ và chạy query để xác minh chính xác.

### 5.4. Span Near so với Match Phrase

`match_phrase` thường dễ dùng hơn khi muốn tìm một cụm từ được analyzer phân tích:

```http
GET /articles/_search
{
  "query": {
    "match_phrase": {
      "body": {
        "query": "quick fox",
        "slop": 1
      }
    }
  }
}
```

`span_near` phù hợp khi bạn muốn tự xác định từng span term và kết hợp chúng theo quy tắc vị trí. `match_phrase` phù hợp khi đầu vào là một chuỗi văn bản cần được phân tích theo analyzer.

Không mặc định hai query cho cùng kết quả trong mọi trường hợp; analyzer, synonym graph, stopword và position increment có thể tạo khác biệt.

## 6. Span First: giới hạn vị trí ở phần đầu

`span_first` yêu cầu span khớp nằm trước một vị trí kết thúc được chỉ định.

```http
GET /articles/_search
{
  "query": {
    "span_first": {
      "match": {
        "span_term": {
          "body": "quick"
        }
      },
      "end": 3
    }
  }
}
```

Ví dụ này tìm span `quick` trong vùng đầu field, trước giới hạn position `3` theo quy tắc của Span First.

Ứng dụng có thể dùng ý tưởng này khi cần:

- Từ khóa phải xuất hiện sớm trong tiêu đề hoặc phần mở đầu.
- Một thuật ngữ phải xuất hiện trong phần đầu của trường văn bản.
- Giới hạn một span query vào đoạn đầu được mô hình hóa theo token positions.

**Giới hạn là position, không phải số ký tự.** `end: 3` không có nghĩa ba ký tự đầu hoặc ba từ hiển thị sau khi loại mọi dấu câu. Analyzer quyết định token và position thực tế.

Nếu cần kiểm soát vị trí theo cấu trúc đoạn/field riêng biệt, cân nhắc tách nội dung thành field riêng (ví dụ `title`, `summary`, `body`) thay vì dựa vào một ngưỡng position khó bảo trì.

## 7. Span Not: loại span theo quan hệ vị trí

`span_not` kết hợp một span được phép (`include`) và một span loại trừ (`exclude`). Nó bỏ những include span có quan hệ chồng lấn hoặc nằm trong vùng trước/sau được cấu hình quanh exclude span theo `pre` và `post`.

Ví dụ:

```http
GET /articles/_search
{
  "query": {
    "span_not": {
      "include": {
        "span_near": {
          "clauses": [
            { "span_term": { "body": "quick" } },
            { "span_term": { "body": "fox" } }
          ],
          "slop": 2,
          "in_order": true
        }
      },
      "exclude": {
        "span_term": {
          "body": "red"
        }
      },
      "pre": 0,
      "post": 0
    }
  }
}
```

Ý tưởng: tìm span quick–fox gần nhau theo thứ tự, đồng thời loại những span có term red chồng lấn với vùng được xét. Trong dữ liệu `quick red fox`, term red nằm giữa hai term nên span tương ứng bị loại.

`pre` và `post` mở rộng vùng loại trừ theo số vị trí trước/sau. Ví dụ, tăng `post` cho phép loại include span có exclude term xuất hiện ở vùng phía sau theo khoảng được chỉ định. Hãy thử từng giá trị nhỏ với dữ liệu có position rõ ràng; đừng suy luận chỉ từ thứ tự từ trong câu.

**Phân biệt với `bool.must_not`:** bool must_not loại document nếu query con khớp ở cấp document; span_not loại span theo quan hệ vị trí bên trong field. Hai cơ chế giải quyết phạm vi khác nhau.

## 8. Span Or: một trong nhiều span có thể khớp

`span_or` kết hợp nhiều span clause theo logic OR:

```http
GET /articles/_search
{
  "query": {
    "span_or": {
      "clauses": [
        { "span_term": { "body": "quick" } },
        { "span_term": { "body": "fast" } }
      ]
    }
  }
}
```

Query này tìm document có span `quick` hoặc `fast`. Nó có thể hữu ích khi cần kết hợp những term đã biết và vẫn muốn dùng chúng như span clause cho một query vị trí lớn hơn.

Nếu mục tiêu chỉ là tìm một trong nhiều term và không cần quan hệ vị trí, `terms` hoặc `bool.should` có thể đơn giản hơn. Chỉ dùng `span_or` khi kết quả cần tham gia tiếp vào cấu trúc Span query.

## 9. Span Multi: đưa prefix/wildcard vào Span query

`span_multi` bọc một multi-term query để dùng kết quả của nó như một span.

Ví dụ prefix:

```http
GET /articles/_search
{
  "query": {
    "span_multi": {
      "match": {
        "prefix": {
          "body": "qui"
        }
      }
    }
  }
}
```

Query có thể khớp term bắt đầu bằng `qui`, chẳng hạn `quick`. Sau khi được bọc, span đó có thể tham gia `span_near` hoặc những span query khác.

Ví dụ kết hợp prefix với fox:

```http
GET /articles/_search
{
  "query": {
    "span_near": {
      "clauses": [
        {
          "span_multi": {
            "match": {
              "prefix": {
                "body": "qui"
              }
            }
          }
        },
        {
          "span_term": {
            "body": "fox"
          }
        }
      ],
      "slop": 1,
      "in_order": true
    }
  }
}
```

Một số multi-term query có thể mở rộng thành rất nhiều term. Prefix/wildcard rộng có thể làm query nặng; tránh prefix quá ngắn và đo hiệu năng. Khả năng rewrite của từng multi-term query có thể bị giới hạn bởi loại query và phiên bản.

## 10. Quan hệ bao chứa: Span Containing và Span Within

Ngoài proximity, Span query còn có thể diễn đạt quan hệ một span nằm trong span khác.

- `span_containing` tìm span lớn chứa một span nhỏ.
- `span_within` tìm span nhỏ nằm trong một span lớn.

Cấu trúc khái niệm:

```json
{
  "span_containing": {
    "big": {
      "span_near": {
        "clauses": [
          { "span_term": { "body": "quick" } },
          { "span_term": { "body": "fox" } }
        ],
        "slop": 3,
        "in_order": true
      }
    },
    "little": {
      "span_term": {
        "body": "brown"
      }
    }
  }
}
```

Ý nghĩa: tìm một span lớn quick–fox có chứa span term brown. Query này hữu ích khi cần xác nhận một thuật ngữ xuất hiện bên trong một vùng vị trí được xác định bởi các term khác.

Tên `big` và `little` là vai trò của hai span trong quan hệ, không phải field name. Khi xây query phức tạp, hãy vẽ span positions của một câu mẫu trước khi viết DSL.

## 11. Intervals Query: mô tả quan hệ vị trí ở mức cao hơn

### 11.1. Match rule

Intervals `match` nhận chuỗi query và có thể đặt giới hạn khoảng cách, thứ tự:

```http
GET /articles/_search
{
  "query": {
    "intervals": {
      "body": {
        "match": {
          "query": "quick fox",
          "max_gaps": 1,
          "ordered": true
        }
      }
    }
  }
}
```

Giải thích:

- `body` là field cần tìm.
- `query` là chuỗi được phân tích theo analyzer phù hợp của field, trừ khi chỉ định analyzer khác.
- `max_gaps` giới hạn số vị trí không khớp được phép giữa các term trong interval.
- `ordered: true` yêu cầu các term xuất hiện theo thứ tự truy vấn.

Với dữ liệu đơn giản trong bài, query tìm quick đứng trước fox và cho phép tối đa một token ở giữa. `max_gaps: 0` dùng khi muốn các term liền nhau theo vị trí.

### 11.2. Chỉ định analyzer

Có thể chỉ định analyzer trong match rule khi cần phân tích query khác với analyzer mặc định của field:

```json
{
  "intervals": {
    "body": {
      "match": {
        "query": "quick fox",
        "analyzer": "standard",
        "max_gaps": 1,
        "ordered": true
      }
    }
  }
}
```

Analyzer phải tồn tại và tương thích với cách term đã được lập chỉ mục. Nếu query analyzer tạo term khác với index analyzer, truy vấn có thể không khớp dù chuỗi nhìn giống nhau.

### 11.3. All Of: mọi interval con đều phải xuất hiện

`all_of` yêu cầu tất cả interval con khớp và cho phép điều khiển khoảng cách/thứ tự:

```http
GET /articles/_search
{
  "query": {
    "intervals": {
      "body": {
        "all_of": {
          "intervals": [
            { "match": { "query": "quick" } },
            { "match": { "query": "fox" } }
          ],
          "max_gaps": 1,
          "ordered": true
        }
      }
    }
  }
}
```

Nó diễn đạt “quick và fox đều phải xuất hiện, quick trước fox, cách nhau tối đa một vị trí không khớp” trong ví dụ hai term đơn giản.

Khác biệt với bool filter: bool yêu cầu document có cả hai term nhưng không giữ quan hệ vị trí; `all_of` xét chúng như interval và áp dụng quy tắc thứ tự/khoảng cách.

### 11.4. Any Of: một trong các interval con

`any_of` cho phép một trong các quy tắc con khớp:

```http
GET /articles/_search
{
  "query": {
    "intervals": {
      "body": {
        "any_of": {
          "intervals": [
            { "match": { "query": "quick fox", "max_gaps": 1, "ordered": true } },
            { "match": { "query": "fast fox", "max_gaps": 1, "ordered": true } }
          ]
        }
      }
    }
  }
}
```

Query tìm quick gần fox hoặc fast gần fox theo thứ tự. Cách này hữu ích khi muốn biểu diễn biến thể từ ngữ trong một cấu trúc vị trí duy nhất.

Nếu danh sách biến thể lớn hoặc mang nghĩa đồng nghĩa, có thể cân nhắc synonym analyzer phù hợp. Nhưng khi thứ tự và khoảng cách là yêu cầu cốt lõi, hãy kiểm thử token graph và Intervals query thực tế.

### 11.5. Filter theo quan hệ interval

Intervals query có thể lọc một interval theo quan hệ với interval khác. Ví dụ tìm interval `fox` chỉ khi nó nằm bên trong một interval lớn khớp `quick brown fox jumps`:

```http
GET /articles/_search
{
  "query": {
    "intervals": {
      "body": {
        "filter": {
          "filter": {
            "match": {
              "query": "fox"
            }
          },
          "contained_by": {
            "match": {
              "query": "quick brown fox jumps"
            }
          }
        }
      }
    }
  }
}
```

Một số quan hệ filter có thể dùng gồm:

| Quan hệ | Ý nghĩa khái niệm |
|---|---|
| `before` | Interval được lọc nằm trước interval tham chiếu |
| `after` | Interval được lọc nằm sau interval tham chiếu |
| `containing` | Interval được lọc chứa interval tham chiếu |
| `contained_by` | Interval được lọc nằm trong interval tham chiếu |
| `overlapping` | Hai interval có vùng vị trí giao nhau |
| `not_overlapping` | Hai interval không giao nhau |
| `not_containing` / `not_contained_by` | Quan hệ phủ định tương ứng |

Các quan hệ phải đặt trong cấu trúc `filter` theo đúng cú pháp Intervals của phiên bản. Khi dùng filter phức tạp, kiểm tra request bằng Validate API và chạy trên câu mẫu có positions được biết rõ.

### 11.6. Prefix, wildcard và fuzzy interval

Intervals hỗ trợ một số rule để tạo interval từ biến thể term, ví dụ prefix:

```json
{
  "intervals": {
    "body": {
      "prefix": {
        "prefix": "qui"
      }
    }
  }
}
```

Hoặc wildcard:

```json
{
  "intervals": {
    "body": {
      "wildcard": {
        "pattern": "qui*"
      }
    }
  }
}
```

Các rule này mở rộng khả năng khớp term nhưng cũng có thể tăng số term phải xét. Với pattern rộng như `*ing` hoặc prefix rất ngắn, cần giới hạn và benchmark. Không nhầm wildcard interval với tìm chuỗi con trong toàn bộ văn bản nguồn.

## 12. So sánh `slop` và `max_gaps`

Hai tham số đều điều khiển khoảng cách nhưng thuộc hai mô hình truy vấn khác nhau:

| Nội dung | Span Near | Intervals Match/All Of |
|---|---|---|
| Tham số | `slop` | `max_gaps` |
| Thứ tự | `in_order` | `ordered` |
| Đầu vào | Các span clause | Interval rules, có thể phân tích query text |
| Mô tả | Khoảng cách tối đa giữa các span theo semantics Span Near | Số vị trí không khớp được phép giữa các interval |
| Dùng nhiều term | Lắp span clause theo ý muốn | Dùng match/all_of để mô tả chuỗi hoặc nhóm interval |
| Cách kiểm chứng | Span query với positions đã biết | Intervals query với cùng fixture và expected IDs |

Với hai term đơn giản và analyzer không tạo token graph, có thể xây hai truy vấn có mục tiêu gần nhau. Nhưng không nên khẳng định `slop: 1` luôn tương đương `max_gaps: 1` cho mọi trường hợp phức tạp.

Đặc biệt, khi có nhiều clause, đảo thứ tự, stopword, synonym nhiều token hoặc position increment, semantics của hai nhóm query có thể khác. Hãy dùng tập test để quyết định cấu hình đúng.

## 13. Thực hành: xây dựng dataset để kiểm thử quan hệ vị trí

Bài lab dùng Kibana Dev Tools Console. Index riêng: `es-lab-positional-007`. Kiểm tra trước khi tạo:

```http
HEAD /es-lab-positional-007
```

Nếu index đã tồn tại, chọn tên khác chưa dùng và thay nhất quán trong các request. Không xóa dữ liệu ngoài lab.

### 13.1. Mapping

```http
PUT /es-lab-positional-007
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "doc_type": {
        "type": "keyword"
      },
      "body": {
        "type": "text",
        "analyzer": "standard"
      },
      "body_no_positions": {
        "type": "text",
        "index_options": "docs"
      }
    }
  }
}
```

Field `body` dùng analyzer standard và mặc định lưu positions. `body_no_positions` cố ý tắt positions để minh họa field không phù hợp với Span/Intervals.

### 13.2. Nạp chín document đối chứng

```http
POST /es-lab-positional-007/_bulk
{"index":{"_id":"d01"}}
{"doc_type":"ordered-one-gap","body":"quick brown fox jumps","body_no_positions":"quick brown fox jumps"}
{"index":{"_id":"d02"}}
{"doc_type":"ordered-one-gap","body":"quick red fox jumps","body_no_positions":"quick red fox jumps"}
{"index":{"_id":"d03"}}
{"doc_type":"reversed","body":"fox quick brown jumps","body_no_positions":"fox quick brown jumps"}
{"index":{"_id":"d04"}}
{"doc_type":"ordered-two-gaps","body":"quick brown agile fox","body_no_positions":"quick brown agile fox"}
{"index":{"_id":"d05"}}
{"doc_type":"leading-token","body":"the quick brown fox","body_no_positions":"the quick brown fox"}
{"index":{"_id":"d06"}}
{"doc_type":"far-apart","body":"quick brown dog and fox","body_no_positions":"quick brown dog and fox"}
{"index":{"_id":"d07"}}
{"doc_type":"repeated-term","body":"quick brown fox is quick","body_no_positions":"quick brown fox is quick"}
{"index":{"_id":"d08"}}
{"doc_type":"alternative-term","body":"fast brown fox jumps","body_no_positions":"fast brown fox jumps"}
{"index":{"_id":"d09"}}
{"doc_type":"adjacent","body":"quick fox jumps","body_no_positions":"quick fox jumps"}

```

Bulk API dùng NDJSON: mỗi action đi cùng một dòng document và payload kết thúc bằng newline. Kiểm tra `errors: false` và từng item trong `items`; HTTP 200 không bảo đảm tất cả chín thao tác thành công.

Refresh để Search nhìn thấy fixture:

```http
POST /es-lab-positional-007/_refresh
GET /es-lab-positional-007/_count
```

Kỳ vọng `count: 9`. Nếu số lượng khác, xử lý lỗi ingest trước khi so sánh kết quả.

### 13.3. Kiểm tra vị trí bằng Analyze API

```http
POST /es-lab-positional-007/_analyze
{
  "field": "body",
  "text": "quick brown fox jumps"
}
```

Kết quả dự kiến:

| Token | Position |
|---|---:|
| `quick` | 0 |
| `brown` | 1 |
| `fox` | 2 |
| `jumps` | 3 |

Kiểm tra câu đảo thứ tự:

```http
POST /es-lab-positional-007/_analyze
{
  "field": "body",
  "text": "fox quick brown jumps"
}
```

`fox` ở position 0, `quick` ở position 1. Đây là fixture để xác minh `in_order` và `ordered`.

### 13.4. T01 — Span Near: quick trước fox, tối đa một gap

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "span_near": {
      "clauses": [
        { "span_term": { "body": "quick" } },
        { "span_term": { "body": "fox" } }
      ],
      "slop": 1,
      "in_order": true
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Expected IDs: **`d01`, `d02`, `d05`, `d07`, `d09`**.

Giải thích:

- `d01`: quick 0, fox 2, một token ở giữa.
- `d02`: quick 0, fox 2, một token ở giữa.
- `d05`: quick 1, fox 3, một token ở giữa.
- `d07`: quick 0, fox 2, một token ở giữa.
- `d09`: quick 0, fox 1, hai term liền nhau.
- `d03` bị loại vì fox đứng trước quick.
- `d04` bị loại vì có hai token giữa quick và fox.
- `d06` bị loại vì hai term cách xa hơn giới hạn.
- `d08` không có quick.

### 13.5. T02 — Span Near không yêu cầu thứ tự

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "span_near": {
      "clauses": [
        { "span_term": { "body": "quick" } },
        { "span_term": { "body": "fox" } }
      ],
      "slop": 1,
      "in_order": false
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Expected IDs: **`d01`, `d02`, `d03`, `d05`, `d07`, `d09`**. So với T01, `d03` được thêm vì hai term ở gần nhau nhưng xuất hiện ngược thứ tự.

### 13.6. T03 — Span Near với slop 0

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "span_near": {
      "clauses": [
        { "span_term": { "body": "quick" } },
        { "span_term": { "body": "fox" } }
      ],
      "slop": 0,
      "in_order": true
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Expected IDs: **`d09`** — chỉ document có hai term liền nhau theo đúng thứ tự trong fixture.

### 13.7. T04 — Intervals Match tương đương mục tiêu T01

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "intervals": {
      "body": {
        "match": {
          "query": "quick fox",
          "max_gaps": 1,
          "ordered": true
        }
      }
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Expected IDs trong fixture đơn giản: **`d01`, `d02`, `d05`, `d07`, `d09`**. Đây là bài kiểm tra so sánh mục tiêu vị trí tương tự T01; nếu phiên bản/analyzer cho kết quả khác, xem token positions và semantics interval thực tế trước khi kết luận.

### 13.8. T05 — Intervals Match không yêu cầu thứ tự

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "intervals": {
      "body": {
        "match": {
          "query": "quick fox",
          "max_gaps": 1,
          "ordered": false
        }
      }
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Expected IDs trong fixture đơn giản: **`d01`, `d02`, `d03`, `d05`, `d07`, `d09`**. `d03` được thêm vì query cho phép đảo thứ tự.

### 13.9. T06 — Intervals Any Of: quick hoặc fast gần fox

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "intervals": {
      "body": {
        "any_of": {
          "intervals": [
            {
              "match": {
                "query": "quick fox",
                "max_gaps": 1,
                "ordered": true
              }
            },
            {
              "match": {
                "query": "fast fox",
                "max_gaps": 1,
                "ordered": true
              }
            }
          ]
        }
      }
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Expected IDs: **`d01`, `d02`, `d05`, `d07`, `d08`, `d09`**. `d08` được thêm nhờ nhánh `fast fox`; các document chỉ có một trong hai term hoặc có khoảng cách/thứ tự không phù hợp không được trả về.

### 13.10. T07 — Span Or: quick hoặc fast

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "span_or": {
      "clauses": [
        { "span_term": { "body": "quick" } },
        { "span_term": { "body": "fast" } }
      ]
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Expected IDs: **`d01` đến `d09`** — mọi document đều có quick hoặc fast. Khác với T06, query này không yêu cầu term còn lại `fox` phải ở gần; nó chỉ kiểm tra một trong hai span term xuất hiện.

### 13.11. T08 — Span First: term ở phần đầu

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "span_first": {
      "match": {
        "span_term": {
          "body": "quick"
        }
      },
      "end": 2
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Query này giới hạn span `quick` vào vùng position đầu theo `end: 2`. Khi kiểm tra, đối chiếu vị trí `quick` trong từng document bằng Analyze API. Không diễn giải `end` thành số ký tự; nếu ranh giới position là một phần quan trọng của ứng dụng, hãy giữ ca kiểm thử riêng cho position 0, 1 và đúng ranh giới end.

### 13.12. T09 — Span Not: loại cụm có term red xen giữa

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "span_not": {
      "include": {
        "span_near": {
          "clauses": [
            { "span_term": { "body": "quick" } },
            { "span_term": { "body": "fox" } }
          ],
          "slop": 2,
          "in_order": true
        }
      },
      "exclude": {
        "span_term": {
          "body": "red"
        }
      },
      "pre": 0,
      "post": 0
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Ý nghĩa: tìm span quick–fox theo thứ tự trong khoảng cách cho phép, rồi loại span bị chồng lấn với term red. Trong fixture, `d02` có red nằm giữa quick và fox nên là trường hợp cần bị loại. Các document còn lại được xét theo điều kiện include và khoảng cách.

Đối với `span_not` phức tạp, hãy xác minh output của phiên bản cluster với một fixture tối thiểu có/không có term loại trừ; không suy rộng từ một câu duy nhất sang mọi tổ hợp position.

### 13.13. T10 — Span Multi với prefix

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "span_near": {
      "clauses": [
        {
          "span_multi": {
            "match": {
              "prefix": {
                "body": "qui"
              }
            }
          }
        },
        {
          "span_term": {
            "body": "fox"
          }
        }
      ],
      "slop": 1,
      "in_order": true
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Query này dùng prefix `qui` làm span term đầu tiên, sau đó yêu cầu fox theo sau trong phạm vi slop. Với dữ liệu lab, mục tiêu kết quả tương tự T01 vì `quick` là term duy nhất bắt đầu bằng `qui` trong fixture.

### 13.14. T11 — Xác nhận field không lưu positions

```http
POST /es-lab-positional-007/_search
{
  "query": {
    "span_near": {
      "clauses": [
        { "span_term": { "body_no_positions": "quick" } },
        { "span_term": { "body_no_positions": "fox" } }
      ],
      "slop": 1,
      "in_order": true
    }
  }
}
```

Field `body_no_positions` được mapping `index_options: docs`. Query cần positions có thể thất bại với lỗi cho biết field được index mà không có position data. Đây là ca âm để chứng minh mapping là điều kiện tiên quyết.

Nếu request trả lỗi, đó là kết quả kỳ vọng của bài kiểm thử âm. Không dùng field này cho query production; tạo index mới với `index_options: positions` hoặc mặc định text mapping và reindex dữ liệu.

## 14. Bảng kết quả đối chứng

| Test | Query | Expected IDs |
|---|---|---|
| T01 | Span Near, ordered, slop 1 | `d01, d02, d05, d07, d09` |
| T02 | Span Near, unordered, slop 1 | `d01, d02, d03, d05, d07, d09` |
| T03 | Span Near, ordered, slop 0 | `d09` |
| T04 | Intervals match, ordered, max_gaps 1 | `d01, d02, d05, d07, d09` |
| T05 | Intervals match, unordered, max_gaps 1 | `d01, d02, d03, d05, d07, d09` |
| T06 | Intervals any_of quick/fast gần fox | `d01, d02, d05, d07, d08, d09` |
| T07 | Span Or quick hoặc fast | `d01–d09` |
| T08 | Span First quick trước end position 2 | Kiểm tra theo positions thực tế |
| T09 | Span Not loại span chứa red | `d02` phải bị loại khỏi tập include |
| T10 | Span Multi prefix qui gần fox | Mục tiêu tương tự T01 |
| T11 | Span Near trên field không positions | Kỳ vọng lỗi mapping/query |

Bảng phân biệt những ca có expected ID cố định và những ca cần quan sát theo position semantics hoặc lỗi có chủ đích. Với T08/T09/T11, lưu response thực tế và đối chiếu với phiên bản Elasticsearch đang dùng.

## 15. Validate, Explain và Profile

### 15.1. Validate API

Có thể xác minh query có hợp lệ theo mapping:

```http
POST /es-lab-positional-007/_validate/query?explain=true&rewrite=true
{
  "query": {
    "span_near": {
      "clauses": [
        { "span_term": { "body": "quick" } },
        { "span_term": { "body": "fox" } }
      ],
      "slop": 1,
      "in_order": true
    }
  }
}
```

Validate API không trả expected IDs. Nó chỉ kiểm tra query có thể được phân tích/rewrite trong ngữ cảnh index hay không. Sau đó phải chạy Search API trên fixture.

### 15.2. Search Explain

```http
POST /es-lab-positional-007/_search
{
  "explain": true,
  "query": {
    "intervals": {
      "body": {
        "match": {
          "query": "quick fox",
          "max_gaps": 1,
          "ordered": true
        }
      }
    }
  }
}
```

Explain giúp điều tra vì sao một hit có score cụ thể. Với bài toán vị trí, hãy ưu tiên kiểm tra positions và tập ID; score không thay thế assertion đúng/sai của quan hệ từ.

### 15.3. Profile API

```http
POST /es-lab-positional-007/_search
{
  "profile": true,
  "query": {
    "intervals": {
      "body": {
        "match": {
          "query": "quick fox",
          "max_gaps": 1,
          "ordered": true
        }
      }
    }
  }
}
```

Profile cung cấp thông tin thực thi trên shard và có overhead. Dùng khi điều tra query chậm, đặc biệt với prefix/wildcard hoặc quy tắc intervals phức tạp; không bật mặc định cho mọi request production.

## 16. Hiệu năng và lưu ý thiết kế

### 16.1. Positions làm tăng thông tin chỉ mục

Lưu positions tạo thêm dữ liệu trong postings so với chỉ lưu document IDs. Với text field thông thường, đây là đánh đổi cần thiết cho phrase/proximity query.

Không tắt positions để tiết kiệm dung lượng nếu use case cần Span/Intervals. Nếu một field không bao giờ dùng proximity, có thể đánh giá mapping tối ưu khác, nhưng phải kiểm tra các tính năng query còn lại.

### 16.2. Khoảng cách càng rộng, phạm vi khớp có thể càng lớn

`slop` hoặc `max_gaps` lớn hơn thường làm nhiều cặp term có khả năng khớp hơn. Điều này có thể:

- Tăng số document match.
- Làm kết quả kém chính xác về ý nghĩa.
- Tăng công việc xử lý query.
- Làm thứ hạng thay đổi nếu query đóng góp score.

Chọn ngưỡng dựa trên ngôn ngữ, corpus và ý định tìm kiếm. Không đặt slop rất lớn để “tránh bỏ sót” nếu chưa có tập test precision/recall.

### 16.3. Prefix và wildcard có thể mở rộng thành nhiều term

`span_multi` và Intervals prefix/wildcard có thể phải xét nhiều term. Prefix quá ngắn hoặc pattern rộng làm tăng chi phí rewrite và thực thi.

Khuyến nghị:

- Dùng prefix đủ dài theo dữ liệu thực.
- Giới hạn pattern wildcard.
- Đánh giá số term được mở rộng và latency p95/p99.
- Dùng Profile API khi có dấu hiệu chậm.
- Không kết hợp nhiều prefix/wildcard rộng trong một query proximity mà không benchmark.

### 16.4. Analyzer quyết định positions

Stopword filter có thể loại token và tạo khoảng trống position; synonym graph có thể tạo nhiều đường token; stemming thay đổi term. Các điều này ảnh hưởng Span/Intervals.

Khi query không trả kết quả như mong đợi:

1. Chạy `_analyze` trên văn bản nguồn.
2. Chạy `_analyze` trên chuỗi query.
3. So sánh token và position.
4. Kiểm tra `index_options` của field.
5. Xác minh query bằng Validate API.
6. Chạy Search trên fixture có expected IDs.

### 16.5. Không nhầm proximity với semantic similarity

Span/Intervals chỉ xét term và quan hệ vị trí theo analyzer. Chúng không hiểu hai câu có ý nghĩa gần nhau nếu dùng từ hoàn toàn khác nhau.

Ví dụ `"học máy"` và `"machine learning"` có thể tương đương về ngữ nghĩa nhưng không tự khớp nhờ proximity. Muốn mở rộng từ đồng nghĩa, dùng analyzer/synonym phù hợp; muốn tìm nội dung gần nghĩa sâu hơn, có thể đánh giá vector/hybrid search. Các kỹ thuật đó giải quyết bài toán khác nhau.

## 17. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Span query báo field không có positions | `index_options` là docs/freqs hoặc field không lưu positions | Kiểm tra mapping; tạo index mới với positions và reindex |
| `span_term` không khớp từ viết hoa | Span term không được analyzer hóa như match | Dùng term đúng như token đã index; kiểm tra `_analyze` |
| Bool có cả hai term nhưng Span Near không khớp | Hai term không nằm trong khoảng cách/thứ tự yêu cầu | Kiểm tra positions và tăng slop có kiểm soát |
| `in_order: true` bỏ document có từ đảo vị trí | Query yêu cầu đúng thứ tự | Dùng false nếu nghiệp vụ cho phép đảo |
| `slop: 0` không tìm thấy cụm có từ xen giữa | Slop 0 yêu cầu adjacency trong ví dụ đơn giản | Chọn slop/max_gaps phù hợp |
| `span_first` trả ít hit hơn mong đợi | Ngưỡng end là position, không phải ký tự | Xem position của term bằng Analyze API |
| `span_not` loại quá nhiều/ít document | Quan hệ overlap và pre/post chưa hiểu đúng | Tạo fixture nhỏ, kiểm tra span include/exclude |
| `span_multi` hoặc wildcard query chậm | Prefix/pattern mở rộng quá nhiều term | Giới hạn pattern, profile và benchmark |
| Intervals và Span trả kết quả khác nhau | Semantics slop/max_gaps, analyzer hoặc token graph khác nhau | Kiểm tra token positions và test riêng từng query |
| Query Intervals không parse | Cấu trúc rule sai hoặc tính năng khác phiên bản | Validate API, đọc lỗi và tài liệu đúng phiên bản |
| Phrase query khớp nhưng span_term không khớp | Analyzer tạo term khác với giá trị span term | Chạy _analyze, dùng term sau chuẩn hóa |
| Kết quả đúng term nhưng sai khoảng cách | Stopword/position increment tạo khoảng trống | Kiểm tra positions, không chỉ đếm từ nhìn thấy |
| Dùng keyword field cho proximity | Field không có token positions mong muốn | Dùng text field hoặc multi-field text |

## 18. Tích hợp Java / Spring Data Elasticsearch

Khi ứng dụng Java cần tìm cụm từ hoặc thuật ngữ ở gần nhau, cần xác định API client/framework hỗ trợ query tương ứng và bảo đảm mapping lưu positions.

Các nguyên tắc:

- Dùng `match_phrase` khi chỉ cần tìm cụm từ đã được analyzer xử lý và cấu hình đơn giản.
- Dùng Span queries khi cần kết hợp term-level spans, giới hạn thứ tự, khoảng cách hoặc loại trừ span cụ thể.
- Dùng Intervals khi cần mô tả các quy tắc vị trí phức tạp theo cấu trúc dễ đọc.
- Không xây Span/Intervals query trên field `keyword` hoặc field text đã tắt positions.
- Giữ analyzer và mapping được version hóa; thay đổi index-time analyzer/positions có thể cần reindex.
- Tạo integration test với câu có term đúng thứ tự, đảo thứ tự, kề nhau, có một/nhiều token xen giữa và term loại trừ.
- Dùng expected IDs và negative cases; không chỉ kiểm tra query trả về ít nhất một hit.

Tên class/builder và hỗ trợ từng query phụ thuộc phiên bản Elasticsearch Java API Client/Spring Data Elasticsearch. Có thể tạo request bằng native Query DSL nếu abstraction cấp cao không diễn đạt đủ Span/Intervals. Hãy kiểm tra dependency thực tế trước khi chọn API.

## 19. Câu hỏi tự kiểm tra

1. Vì sao Span và Intervals query cần thông tin positions?
2. Position khác offset như thế nào?
3. Vì sao field text mặc định phù hợp hơn field keyword cho proximity query?
4. `index_options: docs` có đủ dữ liệu cho Span Near không?
5. `span_term` có phân tích chuỗi query như `match` không?
6. `span_near` dùng `slop` và `in_order` để kiểm soát điều gì?
7. Sự khác biệt giữa `in_order: true` và `false` là gì?
8. `span_first` giới hạn theo ký tự hay token position?
9. `span_not` khác `bool.must_not` ở phạm vi xử lý nào?
10. Khi nào `span_or` hữu ích hơn `bool.should`?
11. `span_multi` dùng để làm gì?
12. `span_containing` và `span_within` diễn đạt quan hệ gì?
13. Intervals `match` khác `all_of` và `any_of` thế nào?
14. `max_gaps` và `slop` có luôn tương đương không?
15. Vì sao cần kiểm tra token positions bằng `_analyze`?
16. Nếu một query proximity trả sai kết quả sau khi thêm stopword filter, cần điều tra gì?
17. Vì sao prefix/wildcard trong proximity query có thể ảnh hưởng hiệu năng?
18. Khi nào nên dùng `match_phrase` thay vì Span/Intervals?
19. Span/Intervals có tự hiểu hai cụm từ đồng nghĩa về mặt ngữ nghĩa không?
20. Trong Java/Spring Data Elasticsearch, cần những ca integration test nào cho proximity search?

**Đáp án định hướng:**

1. Vì query phải so sánh vị trí tương đối của token trong field.
2. Position là vị trí logic của token; offset là khoảng ký tự trong chuỗi nguồn.
3. Text field được phân tích thành token và lưu positions; keyword thường là một giá trị exact.
4. Không; docs chỉ lưu document IDs, không lưu positions.
5. Không; span_term tìm term đã index.
6. Slop giới hạn khoảng cách; in_order quyết định thứ tự clause.
7. True bắt buộc thứ tự clause; false cho phép đảo thứ tự trong giới hạn khoảng cách.
8. Token position.
9. Span Not loại vùng vị trí; bool must_not loại document.
10. Khi các lựa chọn cần tiếp tục tham gia cấu trúc Span query.
11. Bọc multi-term query như prefix/wildcard để dùng như span.
12. Một span chứa span khác hoặc span nhỏ nằm trong span lớn.
13. Match phân tích một query string; all_of yêu cầu mọi interval con; any_of cho phép một interval con.
14. Không; chúng thuộc hai mô hình và semantics có thể khác ở trường hợp phức tạp.
15. Vì analyzer quyết định term và vị trí thực tế.
16. Token bị loại, position increment, khoảng trống và query analyzer.
17. Chúng có thể mở rộng thành nhiều term, làm query tốn tài nguyên.
18. Khi chỉ cần tìm phrase đã phân tích và không cần lắp span clause chi tiết.
19. Không; cần synonym analyzer hoặc kỹ thuật semantic khác.
20. Cụm liền nhau, một gap, nhiều gap, đảo thứ tự, term loại trừ, prefix, field không positions và expected IDs.

## 20. Ghi nhớ

**Span và Intervals query tìm kiếm dựa trên vị trí token, không chỉ sự hiện diện của từ.** Span cung cấp các building block mức thấp như `span_term`, `span_near`, `span_first`, `span_not`, `span_or` và `span_multi`. Intervals cung cấp cách mô tả quy tắc vị trí ở mức cao hơn qua `match`, `all_of`, `any_of` và filter quan hệ.

Trước khi dùng, hãy xác nhận field lưu positions, kiểm tra analyzer bằng `_analyze`, viết câu đối chứng có đúng thứ tự và khoảng cách mong đợi, rồi so sánh expected IDs với Search API. Chọn `match_phrase` cho nhu cầu cụm từ đơn giản, Span khi cần điều khiển span chi tiết, và Intervals khi muốn diễn đạt các quy tắc vị trí có cấu trúc. Những kỹ thuật này bổ sung cho Query DSL, analyzer, synonym, relevance scoring và các ứng dụng Java/Spring Data Elasticsearch trong những trường hợp tìm kiếm mà quan hệ giữa các từ quan trọng hơn việc chúng chỉ cùng xuất hiện trong một document.

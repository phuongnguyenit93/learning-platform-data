# Match Phrase, slop và thứ tự từ trong câu

Khi người dùng tìm một cụm từ như “tìm kiếm toàn văn”, họ thường muốn các từ xuất hiện **theo đúng thứ tự và gần nhau**. Một truy vấn tìm từng từ riêng lẻ có thể trả về document chứa đủ token nhưng đảo thứ tự hoặc nằm cách xa nhau. Elasticsearch cung cấp **`match_phrase`** để tìm theo vị trí token; tham số **`slop`** cho phép nới lỏng yêu cầu về khoảng cách và một phần thay đổi thứ tự.

Bài học thuộc chương **Tìm kiếm toàn văn** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối với mapping, analyzer, Query DSL, relevance scoring, tối ưu truy vấn, quản trị index và tích hợp Java/Spring Data Elasticsearch. Trọng tâm là hiểu cách phrase query hoạt động trên positional inverted index và biết chọn mức linh hoạt phù hợp với ý định tìm kiếm.

Sau bài học, bạn có thể:

1. Phân biệt tìm từng term, `match` với `operator: and`, `match_phrase` và `match_phrase_prefix`.
2. Giải thích vị trí token (position), khoảng cách giữa token và vì sao thứ tự từ ảnh hưởng kết quả.
3. Dùng `slop` để cho phép từ chen giữa hoặc một số trường hợp đảo vị trí; hiểu đây là positional edit distance chứ không phải số từ được phép thêm trong mọi trường hợp.
4. Phân tích tác động của analyzer, stopword, synonym, mảng giá trị và `position_increment_gap`.
5. Nhận biết field phải có positional index options để phrase query hoạt động.
6. Thực hành truy vấn tiếng Việt, đánh giá precision/recall và điều chỉnh scoring.
7. Tích hợp phrase query vào ứng dụng Java/Spring Boot, đồng thời kiểm soát latency và dữ liệu đầu vào.

> **Phạm vi:** Các ví dụ sử dụng Elasticsearch 8.19/9.x và analyzer mặc định. Token cụ thể phụ thuộc analyzer, plugin, mapping và phiên bản. Luôn dùng `_analyze` để xác minh token/position trên cluster thực tế trước khi kết luận kết quả.

## 1. Vì sao cần tìm theo cụm từ?

Giả sử index có các tiêu đề:

```text
1. Elasticsearch hỗ trợ tìm kiếm cụm từ
2. Cụm từ tìm kiếm trong Elasticsearch
3. Tìm kiếm nhanh với Elasticsearch
4. Tìm kiếm cụm từ chính xác
```

Người dùng tìm `"tìm kiếm cụm từ"`. Có ba mức yêu cầu khác nhau:

- **Khớp một trong các từ:** document có ít nhất một token trong query.
- **Khớp đủ các từ:** document có tất cả token, nhưng chúng có thể nằm ở vị trí bất kỳ.
- **Khớp cụm từ:** token xuất hiện theo đúng thứ tự, tại các vị trí tương ứng và với khoảng cách cho phép.

Ví dụ document “Cụm từ tìm kiếm trong Elasticsearch” có đủ ba token `cụm`, `từ`, `tìm`, `kiếm`, nhưng thứ tự khác cụm truy vấn. Nếu chỉ yêu cầu tất cả từ, document này vẫn có thể xuất hiện. Với `match_phrase` và `slop: 0`, thứ tự và vị trí được kiểm tra.

### 1.1. So sánh các truy vấn

| Query | Điều kiện chính | Có bắt buộc đúng thứ tự? | Có cho từ chen giữa? |
|---|---|---:|---:|
| `match` mặc định | Khớp ít nhất một token (OR) | Không | Không xét cụm |
| `match` với `operator: and` | Khớp tất cả token | Không | Không xét cụm |
| `match_phrase`, `slop: 0` | Khớp phrase theo vị trí chính xác | Có | Không |
| `match_phrase`, `slop > 0` | Khớp phrase trong giới hạn positional distance | Không tuyệt đối; có thể cho phép chuyển vị | Có |
| `match_phrase_prefix` | Phrase, trong đó token cuối là prefix | Có theo vị trí | Có thể kết hợp slop |
| `intervals` | Mô tả quy tắc khoảng cách/thứ tự linh hoạt và có cấu trúc | Theo rule | Theo rule |

`match_phrase` không phải phép so sánh chuỗi nguyên văn trên `_source`. Nó phân tích query thành token, sau đó tìm chuỗi token theo vị trí trong inverted index. Vì thế, kết quả chịu ảnh hưởng của analyzer và mapping.

### 1.2. Ví dụ tiếng Việt: đủ từ chưa chắc đúng cụm

| Document | Các token chính (minh họa) | Query `học sinh` |
|---|---|---|
| “Lớp học sinh học lập trình” | `lớp, học, sinh, học, lập, trình` | Phrase có thể khớp cụm `học sinh` |
| “Sinh học là môn khoa học” | `sinh, học, là, môn, khoa, học` | Có cả `học` và `sinh` nhưng đảo thứ tự ở đầu câu |
| “Học trực tuyến cho sinh viên” | `học, trực, tuyến, cho, sinh, viên` | Có hai token nhưng không tạo cụm `học sinh` |

`match` với `operator: and` có thể trả các tài liệu chứa cả `học` và `sinh`, bất kể khoảng cách hoặc thứ tự. `match_phrase` mặc định chỉ tìm chuỗi vị trí `học` rồi `sinh`. Khi tăng `slop`, document đảo thứ tự có thể bắt đầu khớp; đây là đánh đổi cần hiểu rõ.

## 2. Phrase query dựa trên vị trí token

### 2.1. Inverted index lưu positions

Với field `text`, Elasticsearch phân tích văn bản thành token và thường lưu tần suất cùng vị trí token. Ví dụ analyzer tạo token:

```text
Văn bản: "quick brown fox jumps"

Token:       quick   brown   fox   jumps
Position:       0       1      2      3
```

Query `"quick fox"` được phân tích thành:

```text
Token:       quick   fox
Position:       0      1
```

Để phrase khớp với `slop: 0`, khoảng cách vị trí giữa các token phải tương ứng với query. Trong document, `quick` ở vị trí 0 và `fox` ở vị trí 2, còn query yêu cầu chúng ở vị trí 0 và 1. Cần di chuyển một đơn vị vị trí, nên `slop: 1` có thể cho phép khớp.

```text
Document: quick  brown  fox  jumps
Position:   0      1     2     3

Query:      quick         fox
Position:     0            1

Khoảng cách vị trí cần nới: 1
```

Đây là lý do phrase query cần dữ liệu **positions**. Chỉ lưu document IDs hoặc term frequencies thì không đủ để xác định các token xuất hiện liền nhau hay cách nhau bao xa.

### 2.2. Phrase không phải chuỗi ký tự liên tục

Giữa các từ có thể có dấu câu, ký tự định dạng hoặc biến thể tokenization. Nếu analyzer loại bỏ dấu câu, chuỗi:

```text
"Elasticsearch, tìm kiếm toàn văn"
```

có thể tạo cùng các token vị trí như:

```text
"Elasticsearch tìm kiếm toàn văn"
```

Vì vậy, phrase query quan tâm **token positions sau analysis**, không nhất thiết phải khớp byte hoặc ký tự nguyên văn. Nếu cần exact string, dùng field `keyword`/subfield raw với `term` hoặc normalizer thích hợp; `match_phrase` không phải lựa chọn thay thế exact match.

### 2.3. Từ chen giữa và positional distance

Giả sử query `"quick fox"`:

| Văn bản document | Vị trí token | `slop` cần thiết (minh họa) |
|---|---|---:|
| `quick fox` | `quick:0, fox:1` | 0 |
| `quick brown fox` | `quick:0, brown:1, fox:2` | 1 |
| `quick very brown fox` | `quick:0, fox:3` | 2 |
| `fox quick` | `fox:0, quick:1` | 2 cho phép chuyển vị hai term |

Bảng minh họa quy tắc positional distance cơ bản. Với cụm nhiều term, token graph, stopword và nhiều cách di chuyển, không nên tính slop chỉ bằng số từ chen giữa. Hãy kiểm chứng bằng query thực tế.

## 3. `match_phrase` và tham số `slop`

Cú pháp cơ bản:

```http
GET /articles/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "quick brown fox",
        "slop": 0
      }
    }
  }
}
```

Các tham số thường dùng:

| Tham số | Ý nghĩa |
|---|---|
| `query` | Chuỗi truy vấn được analyzer phân tích thành token/position |
| `slop` | Mức positional edit distance được phép; mặc định `0` |
| `analyzer` | Analyzer dùng để phân tích query; nếu bỏ qua, dùng search analyzer phù hợp với field |
| `zero_terms_query` | Hành vi khi analyzer loại bỏ toàn bộ token, thường là `none` hoặc `all` |
| `boost` | Hệ số điều chỉnh score của query |
| `_name` | Tên query để nhận diện trong response khi cần |

### 3.1. `slop: 0` — phrase chính xác

```http
GET /articles/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "quick fox"
      }
    }
  }
}
```

Khi không truyền `slop`, giá trị mặc định là 0. Query yêu cầu các token ở vị trí liên tiếp và đúng thứ tự theo token stream. Nó khớp `quick fox` nhưng không khớp `quick brown fox`.

### 3.2. `slop: 1` — cho phép một vị trí chen giữa

```http
GET /articles/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "quick fox",
        "slop": 1
      }
    }
  }
}
```

Query có thể khớp `quick brown fox` vì `brown` chiếm một vị trí ở giữa. Với query nhiều term, slop được tính trên tổng độ dịch chuyển vị trí của các term; không nên hiểu đơn giản “slop 1 cho phép một từ bất kỳ xuất hiện ở bất kỳ đâu”.

### 3.3. Chuyển vị từ có chi phí

Một chi tiết dễ nhầm: **đổi chỗ hai term liền kề có positional cost là 2** trong cách tính slop của Lucene phrase query.

Ví dụ query `"quick fox"` trên document `"fox quick"`:

- `slop: 0`: không khớp vì thứ tự đảo.
- `slop: 1`: chưa đủ cho chuyển vị.
- `slop: 2`: có thể khớp vì cho phép hai term chuyển vị.

`slop` vì vậy không phải khoảng cách Levenshtein để sửa ký tự, cũng không phải fuzzy matching. Nó điều khiển **chuyển động vị trí của term**. Query `"quik fox"` không tự khớp `"quick fox"` chỉ vì tăng slop; lỗi chính tả là vấn đề khác.

### 3.4. Slop cao làm phrase rộng hơn

Nếu tăng slop quá cao, query có thể khớp nhiều document có các từ cách xa nhau hoặc đảo vị trí. Điều đó tăng recall nhưng có thể làm giảm precision, đặc biệt với từ phổ biến:

```http
GET /articles/_search
{
  "query": {
    "match_phrase": {
      "body": {
        "query": "học sinh",
        "slop": 8
      }
    }
  }
}
```

Một body dài có thể chứa `học` và `sinh` ở các ngữ cảnh khác nhau. Slop 8 cho phép khoảng cách vị trí rộng, không có nghĩa nội dung thực sự nói về “học sinh”. Hãy chọn slop dựa trên ngôn ngữ và hành vi người dùng, rồi đo false positives trên tập test.

## 4. Lab 1 — Tạo index và kiểm tra positions

Chạy trong **Kibana Dev Tools → Console** trên index lab riêng. Các lệnh sử dụng built-in `standard` analyzer và không cần plugin.

### 4.1. Tạo mapping

```http
PUT /phrase_lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard"
      },
      "body": {
        "type": "text",
        "analyzer": "standard"
      },
      "segments": {
        "type": "text",
        "analyzer": "standard"
      },
      "category": {
        "type": "keyword"
      },
      "published_at": {
        "type": "date"
      }
    }
  }
}
```

`text` mặc định index positions, nên mapping trên hỗ trợ phrase query. `number_of_replicas: 0` chỉ để lab một node không bị yellow do replica chưa cấp phát; production cần chọn replica theo yêu cầu chịu lỗi.

### 4.2. Kiểm tra analyzer và vị trí

```http
POST /phrase_lab/_analyze
{
  "analyzer": "standard",
  "text": "Elasticsearch hỗ trợ tìm kiếm cụm từ"
}
```

Quan sát `token`, `position`, `start_offset` và `end_offset` trong response. Tokenization chính xác có thể phụ thuộc phiên bản và quy tắc Unicode; đừng hard-code một kết quả chưa kiểm tra.

Thử thêm câu có dấu câu:

```http
POST /phrase_lab/_analyze
{
  "analyzer": "standard",
  "text": "Elasticsearch, tìm kiếm toàn văn!"
}
```

Nếu dấu phẩy/chấm than không tạo token riêng, phrase query sẽ dựa trên các token từ còn lại. Điều này minh họa rằng cụm từ được xác định trên token stream, không phải chuỗi ký tự gốc.

### 4.3. Index document mẫu

```http
PUT /phrase_lab/_doc/1?refresh=wait_for
{
  "title": "Elasticsearch hỗ trợ tìm kiếm cụm từ",
  "body": "Tìm kiếm toàn văn cần xét vị trí và thứ tự token.",
  "segments": ["tìm kiếm", "toàn văn"],
  "category": "search",
  "published_at": "2026-11-29"
}

PUT /phrase_lab/_doc/2?refresh=wait_for
{
  "title": "Tìm kiếm cụm từ chính xác trong Elasticsearch",
  "body": "Phrase query kiểm tra vị trí của các từ.",
  "segments": ["Elasticsearch", "tìm kiếm cụm từ"],
  "category": "search",
  "published_at": "2026-11-28"
}

PUT /phrase_lab/_doc/3?refresh=wait_for
{
  "title": "Cụm từ tìm kiếm trong Elasticsearch",
  "body": "Các từ xuất hiện đủ nhưng có thể khác thứ tự.",
  "segments": ["cụm từ", "tìm kiếm"],
  "category": "search",
  "published_at": "2026-11-27"
}

PUT /phrase_lab/_doc/4?refresh=wait_for
{
  "title": "Tìm kiếm nhanh trong Elasticsearch",
  "body": "Tối ưu tìm kiếm theo nội dung.",
  "segments": ["tìm kiếm", "nhanh"],
  "category": "performance",
  "published_at": "2026-11-26"
}

PUT /phrase_lab/_doc/5?refresh=wait_for
{
  "title": "Lớp học sinh học lập trình",
  "body": "Học sinh thực hành Java.",
  "segments": ["lớp", "học sinh", "học lập trình"],
  "category": "education",
  "published_at": "2026-11-25"
}

PUT /phrase_lab/_doc/6?refresh=wait_for
{
  "title": "Sinh học là môn khoa học",
  "body": "Sinh học nghiên cứu thế giới sống.",
  "segments": ["sinh học", "khoa học"],
  "category": "science",
  "published_at": "2026-11-24"
}
```

`refresh=wait_for` giúp từng document có thể tìm thấy sau refresh. Với ingest throughput cao, không nên buộc mỗi document chờ refresh; có thể dùng bulk và chiến lược refresh theo batch.

## 5. Lab 2 — So sánh match, AND và phrase

### 5.1. `match` mặc định (OR)

```http
GET /phrase_lab/_search
{
  "query": {
    "match": {
      "title": "tìm kiếm cụm từ"
    }
  }
}
```

Mặc định `match` dùng OR: document có một hoặc nhiều token query có thể được trả về. Các document có từ “tìm kiếm”, “cụm” hoặc “từ” có thể xuất hiện, tùy tokenization và score.

### 5.2. `match` với `operator: and`

```http
GET /phrase_lab/_search
{
  "query": {
    "match": {
      "title": {
        "query": "tìm kiếm cụm từ",
        "operator": "and"
      }
    }
  }
}
```

AND yêu cầu tất cả token được phân tích có mặt trong field, nhưng **không yêu cầu liền nhau hoặc đúng thứ tự**. Document `3` có thể khớp nếu nó chứa đủ các token, dù thứ tự khác query. Đây là cách lọc đủ từ, không phải tìm cụm chính xác.

### 5.3. `match_phrase` với slop mặc định bằng 0

```http
GET /phrase_lab/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "tìm kiếm cụm từ"
      }
    }
  }
}
```

Kỳ vọng document `1` và `2` vì chúng chứa chuỗi token `tìm → kiếm → cụm → từ` theo thứ tự liên tiếp. Document `3` có các từ nhưng bắt đầu `cụm → từ → tìm → kiếm`, nên không khớp phrase chính xác.

### 5.4. Cho phép một từ chen giữa

```http
GET /phrase_lab/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "tìm kiếm từ",
        "slop": 1
      }
    }
  }
}
```

Document `1` hoặc `2` có thể khớp vì giữa `kiếm` và `từ` có token `cụm`. Thử lại với `slop: 0` để quan sát khác biệt.

### 5.5. Kiểm tra đảo thứ tự

```http
GET /phrase_lab/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "học sinh",
        "slop": 0
      }
    }
  }
}
```

Document `5` chứa cụm `học sinh` nên khớp; document `6` có `sinh học` theo thứ tự ngược nên không khớp với slop 0.

Thử tăng slop:

```http
GET /phrase_lab/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "học sinh",
        "slop": 2
      }
    }
  }
}
```

Document `6` có thể xuất hiện do hai term được phép chuyển vị với positional cost 2. Đây là ví dụ cho thấy slop cao hơn có thể tạo false positive về ngữ nghĩa: “sinh học” là một khái niệm khác “học sinh”. Nếu nghiệp vụ cần chính xác, hãy giữ slop thấp và đánh giá thêm phrase/context.

### 5.6. Lọc category mà không ảnh hưởng score

```http
GET /phrase_lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match_phrase": {
            "title": {
              "query": "tìm kiếm cụm từ",
              "slop": 0
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "search"
          }
        }
      ]
    }
  }
}
```

`must` chứa phrase query để tài liệu phải khớp; `filter` giới hạn category mà không tham gia tính relevance score. Khi đã có `must` hoặc `filter`, các clause `should` thường chỉ đóng vai trò tùy chọn/boost trừ khi thiết lập `minimum_should_match`. Đây là điểm quan trọng khi thiết kế query kết hợp nhiều tín hiệu.

## 6. `slop` không phải fuzzy matching hay prefix search

| Tính năng | Nó nới lỏng điều gì? | Ví dụ |
|---|---|---|
| `slop` của `match_phrase` | Vị trí/khoảng cách/thứ tự token | `quick brown fox` khớp `quick fox` với slop phù hợp |
| `fuzziness` của `match` | Số ký tự chỉnh sửa trong term | `quik` có thể khớp `quick` |
| `prefix` query | Giá trị term bắt đầu bằng chuỗi cho trước | `elas` khớp token `elasticsearch` nếu phù hợp |
| `match_phrase_prefix` | Token cuối của phrase có thể là prefix | `"quick bro"` có thể khớp `quick brown` |
| `synonym_graph` | Mở rộng một token/cụm thành từ đồng nghĩa | `"ai"` ↔ `"trí tuệ nhân tạo"` |
| `intervals` | Quy tắc khoảng cách và thứ tự phức tạp hơn | Token A trước B trong giới hạn khoảng cách |

### 6.1. `match_phrase_prefix`

Khi người dùng đang gõ, query có thể chưa hoàn chỉnh:

```http
GET /phrase_lab/_search
{
  "query": {
    "match_phrase_prefix": {
      "title": {
        "query": "tìm kiếm cụm",
        "max_expansions": 20
      }
    }
  }
}
```

Token cuối `cụm` được dùng như prefix theo cơ chế phrase-prefix; `max_expansions` giới hạn số term được mở rộng. Đây là lựa chọn cho autocomplete phrase trong một số tình huống, nhưng không giống phrase query thông thường. Prefix expansion quá rộng có thể làm tăng chi phí query.

### 6.2. Khi cần quy tắc phức tạp hơn: Intervals query

Intervals query mô tả quan hệ giữa các term/phrase như thứ tự, khoảng cách, lồng nhau và loại trừ. Ví dụ:

```http
GET /phrase_lab/_search
{
  "query": {
    "intervals": {
      "title": {
        "all_of": {
          "ordered": true,
          "max_gaps": 1,
          "intervals": [
            {"match": {"query": "tìm kiếm"}},
            {"match": {"query": "cụm từ"}}
          ]
        }
      }
    }
  }
}
```

Cấu trúc intervals có thể diễn đạt nhiều quy tắc hơn phrase slop, nhưng cần hiểu cách tokenizer và các rule con tạo interval. Dùng `match_phrase` cho yêu cầu đơn giản, dễ đọc; chỉ chuyển sang intervals khi nghiệp vụ thật sự cần kiểm soát quan hệ term phức tạp.

## 7. Analyzer, search_analyzer và vị trí token

Phrase query chỉ đúng khi token positions ở index và query có ý nghĩa tương thích.

### 7.1. Analyzer lúc index và lúc search

```text
Document:
"Elasticsearch hỗ trợ tìm kiếm cụm từ"

Index analyzer:
  elasticsearch@0
  hỗ_trợ@1 (minh họa nếu custom segmenter)
  tìm@2
  kiếm@3
  cụm@4
  từ@5

Query:
"tìm kiếm cụm từ"

Search analyzer:
  tìm@0
  kiếm@1
  cụm@2
  từ@3

Phrase query so quan hệ position trong hai token stream.
```

Nếu index analyzer tạo một token `hỗ_trợ` nhưng search analyzer tạo hai token `hỗ`, `trợ`, query phrase có thể không tương thích. Với tiếng Việt, tokenizer chung thường tách âm tiết theo khoảng trắng; nếu dùng bộ tách từ chuyên biệt, cần chạy cùng chính sách ở cả index và search.

Mapping có thể khai báo:

```json
{
  "properties": {
    "title": {
      "type": "text",
      "analyzer": "vi_index_analyzer",
      "search_analyzer": "vi_search_analyzer"
    }
  }
}
```

Dùng analyzer khác nhau là có thể, nhưng phải thiết kế token/position graph tương thích. Không thay analyzer của field đang chứa dữ liệu và nghĩ document cũ tự được phân tích lại; thay đổi analysis thường cần reindex.

### 7.2. Stopword và position increments

Stopword filter có thể loại token như “và”, “là”, “của”. Token bị loại có thể để lại **khoảng trống vị trí** vì bộ lọc giữ position increments. Ví dụ:

```text
Câu gốc: "tìm kiếm trong Elasticsearch"

Sau khi bỏ stopword "trong":
  tìm@0, kiếm@1, Elasticsearch@3

Khoảng trống ở position 2 vẫn có thể tồn tại.
```

Điều này có nghĩa phrase query `"tìm kiếm Elasticsearch"` với slop 0 không nhất thiết khớp câu gốc nếu query analyzer không tạo cùng khoảng trống. Hãy kiểm tra cả index analyzer và search analyzer bằng `_analyze`; không đoán từ văn bản hiển thị.

Nếu cả index/query analyzer xử lý stopword theo cách tương ứng, phrase query có thể bảo toàn ý nghĩa vị trí. Khi thay danh sách stopwords, cần reindex nếu token positions trong index đã thay đổi.

### 7.3. Synonyms nhiều từ và token graph

`synonym_graph` có thể tạo token graph cho cụm đồng nghĩa nhiều token. Ví dụ `"ai"` ↔ `"trí tuệ nhân tạo"`. Phrase query có thể hoạt động với token graph được tạo bởi analyzer search phù hợp. Cần khai báo filter ở search time theo đúng quy tắc, kiểm tra `_analyze` và test query. Không coi synonym graph là cách thay thế bộ tách từ hoặc mô hình hiểu ngữ nghĩa.

## 8. Mảng text và `position_increment_gap`

Một field text có thể nhận nhiều giá trị:

```json
{
  "segments": [
    "tìm kiếm",
    "toàn văn"
  ]
}
```

Elasticsearch đặt một khoảng vị trí giữa các giá trị array để phrase query mặc định không nối từ cuối phần tử thứ nhất với từ đầu phần tử thứ hai. Với text fields, `position_increment_gap` mặc định là **100**.

Vì vậy query `"kiếm toàn"` thường không khớp qua ranh giới hai giá trị với `slop: 0`. Đây là bảo vệ có chủ đích: nếu array chứa các đoạn văn độc lập, phrase không nên vô tình ghép chúng thành một câu.

Có thể tùy chỉnh gap trong mapping:

```json
{
  "properties": {
    "segments": {
      "type": "text",
      "position_increment_gap": 100
    }
  }
}
```

- Gap lớn làm phrase query khó vượt qua ranh giới array.
- Gap nhỏ làm phrase query dễ nối các giá trị khác nhau.
- Đặt gap bằng 0 có thể khiến từ cuối phần tử này và từ đầu phần tử tiếp theo được xem như liền nhau; chỉ làm vậy khi đó thực sự là một luồng văn bản bị chia nhỏ về mặt lưu trữ.
- `slop` đủ lớn có thể vượt qua gap; vì vậy không dùng slop rộng trên field array nếu không muốn phrase nối giữa các giá trị.

Nếu các array entries là tiêu đề/đoạn độc lập, nên giữ gap mặc định hoặc thiết kế field riêng theo ý nghĩa nghiệp vụ.

## 9. Phrase query cần positions trong inverted index

Mapping `text` mặc định dùng `index_options: positions`, cho phép lưu vị trí token. Nhưng nếu một field được cấu hình `index_options: docs` hoặc `freqs`, positional data không còn đủ cho phrase query.

Ví dụ mapping không thích hợp cho phrase:

```http
PUT /no_positions_lab
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "index_options": "docs"
      }
    }
  }
}
```

`index_options` có các mức thông dụng:

| Giá trị | Thông tin index được lưu | Phrase query |
|---|---|---|
| `docs` | Document IDs | Không có positions |
| `freqs` | Document IDs và term frequency | Không có positions |
| `positions` | Document IDs, frequency và positions | Có |
| `offsets` | Positions cùng offsets ký tự | Có; hữu ích thêm cho một số highlighting |

Với field đã index thiếu positions, query phrase có thể báo lỗi rằng field được index mà không có position data. Không thể bật positions cho dữ liệu đã index và tự khôi phục thông tin cũ bằng cách đổi mapping; cần tạo index mới với `index_options: positions` rồi reindex.

`term_vector` không phải điều kiện bắt buộc để chạy `match_phrase`. Term vectors có thể hữu ích cho một số tác vụ phân tích/highlighting, nhưng positions trong inverted index là điều kiện cốt lõi của phrase query.

## 10. Relevance scoring và kết hợp query

Phrase query không chỉ là bộ lọc đúng/sai; nó tham gia tính điểm relevance. Những document khớp cụm chính xác có thể được ưu tiên hơn các document chỉ chứa term rời rạc.

### 10.1. Dùng phrase làm tín hiệu tăng điểm

Ví dụ muốn trả về kết quả khớp các từ, nhưng tăng điểm cho tiêu đề có cụm chính xác:

```http
GET /phrase_lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "tìm kiếm cụm từ",
              "operator": "and"
            }
          }
        }
      ],
      "should": [
        {
          "match_phrase": {
            "title": {
              "query": "tìm kiếm cụm từ",
              "slop": 0,
              "boost": 4
            }
          }
        }
      ]
    }
  }
}
```

Trong cấu trúc này:

- `must` yêu cầu đủ token.
- `should` thưởng thêm nếu các token nằm đúng cụm.
- `boost` điều chỉnh đóng góp score, không phải một bảo đảm thứ tự tuyệt đối.

Nếu có `must` hoặc `filter` trong bool query, `should` mặc định là tùy chọn khi không đặt `minimum_should_match`. Đây là lý do dùng `should` để boost mà không vô tình loại document chỉ khớp điều kiện must.

### 10.2. Dùng phrase làm điều kiện bắt buộc

```http
GET /phrase_lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match_phrase": {
            "title": {
              "query": "tìm kiếm cụm từ",
              "slop": 0
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "search"
          }
        }
      ]
    }
  }
}
```

Điều này giảm kết quả nhưng có thể bỏ sót document chứa biến thể cách diễn đạt hoặc từ chen giữa. Hãy xác định rõ người dùng muốn **cụm xuất hiện chính xác** hay chỉ muốn **nội dung liên quan**.

### 10.3. Highlight phrase matches

```http
GET /phrase_lab/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "tìm kiếm cụm từ",
        "slop": 0
      }
    }
  },
  "highlight": {
    "fields": {
      "title": {}
    }
  }
}
```

Highlight hiển thị đoạn văn bản liên quan theo cấu hình highlighter. Nó không phải bằng chứng rằng toàn bộ document chỉ chứa đúng phrase; highlighter có quy tắc riêng và có thể cần điều chỉnh fragment size/number of fragments cho field dài.

## 11. Hiệu năng và chiến lược chọn slop

Phrase query phải xét vị trí của nhiều term và có thể tốn công hơn một query term đơn giản. Chi phí phụ thuộc độ dài field, tần suất term, độ phổ biến của token, slop, số shard, số document ứng viên và analyzer.

Một số nguyên tắc:

1. Dùng slop nhỏ nhất thỏa yêu cầu người dùng; mặc định 0 là lựa chọn rõ ràng cho exact phrase.
2. Không đặt slop rất cao cho mọi query; term phổ biến có thể tạo nhiều candidate phrase.
3. Lọc bằng `bool.filter` trên các field keyword/date khi có thể giảm phạm vi tài liệu trước khi xếp hạng.
4. Ưu tiên field tiêu đề hoặc trường ngắn cho phrase boost nếu mục tiêu là tên/tên sản phẩm; phrase trên body rất dài có thể tốn hơn.
5. Đặt giới hạn độ dài query và kích thước response ở API ứng dụng.
6. Đo latency p50/p95/p99, timeout và rejected dưới workload gần production.
7. Dùng `_profile` để hiểu phần query tốn thời gian, nhưng nhớ profiling có overhead.
8. Không thay phrase query bằng wildcard/regexp khi yêu cầu chỉ là thứ tự từ.

### 11.1. Khi nào dùng `intervals` thay vì slop lớn?

Nếu yêu cầu là “A xuất hiện trước B”, “cụm X cách cụm Y tối đa 3 vị trí”, “có term A nhưng không có term C trong khoảng”, intervals query diễn đạt ý định rõ hơn một slop lớn chung. Nó giúp tránh mở rộng mọi hoán vị của phrase khi chỉ một quan hệ cụ thể được phép.

### 11.2. Kiểm tra scoring bằng `_explain`

```http
GET /phrase_lab/_explain/1
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "tìm kiếm cụm từ",
        "slop": 0
      }
    }
  }
}
```

`_explain` trả lý do một document được/không được khớp và các thành phần điểm số. Dùng nó để so sánh document có phrase chính xác với document chỉ khớp term riêng lẻ.

### 11.3. Dùng `_profile` khi cần phân tích query

```http
GET /phrase_lab/_search
{
  "profile": true,
  "query": {
    "match_phrase": {
      "title": {
        "query": "tìm kiếm cụm từ",
        "slop": 1
      }
    }
  }
}
```

Profile cho thấy breakdown các query execution trên shard. Không bật profiling thường trực trên mọi request người dùng; nó tạo overhead và output lớn. Chỉ dùng trong staging hoặc điều tra có kiểm soát.

## 12. Tích hợp Java và Spring Data Elasticsearch

### 12.1. Elasticsearch Java API Client

Một ví dụ Java với `ElasticsearchClient` đã được cấu hình:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;

SearchResponse<Article> response = client.search(
    s -> s.index("phrase_lab")
          .query(q -> q.matchPhrase(mp -> mp
              .field("title")
              .query("tìm kiếm cụm từ")
              .slop(1))),
    Article.class
);

// Article là DTO tương ứng với _source.
// Duyệt response.hits().hits() để lấy source và score.
```

`slop(1)` được đặt trên builder của MatchPhrase query. Cấu trúc builder cụ thể và cách lấy metadata có thể thay đổi theo phiên bản Java API Client; hãy biên dịch với dependency version của dự án. Ví dụ giả định client, TLS và credentials đã được cấu hình.

### 12.2. Spring Data Elasticsearch

Spring Data Elasticsearch có thể xây dựng truy vấn native thông qua `ElasticsearchOperations`/`NativeQuery` tùy release train. Nếu phiên bản API DSL không cung cấp đúng builder cần dùng, hãy tạo native query hoặc gọi Java API Client trực tiếp. Query JSON tương đương:

```json
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "tìm kiếm cụm từ",
        "slop": 1
      }
    }
  }
}
```

Không hard-code slop tùy ý trong repository cho mọi màn hình. Có thể cấu hình theo use case: tiêu đề sản phẩm exact phrase dùng slop 0; tìm câu trong nội dung cho phép một từ chen giữa dùng slop 1; tìm kiếm ngữ nghĩa không nên dựa duy nhất vào phrase.

### 12.3. API contract và bảo vệ query

Backend nên kiểm soát:

- Field được phép query, không cho client tự chọn mọi field nội bộ.
- Giới hạn độ dài query, số token và slop tối đa theo use case.
- Quyền truy cập index/tenant và filter bắt buộc theo người dùng.
- Timeout, `track_total_hits`, page size và response fields.
- Log query template và latency, tránh ghi thông tin nhạy cảm từ nội dung tìm kiếm.
- Phân biệt query phrase sai cú pháp với không có kết quả và lỗi cluster.

## 13. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `match_phrase` không khớp dù nhìn thấy đủ từ | Từ không liền nhau, sai thứ tự hoặc analyzer tạo token khác | Chạy `_analyze` cho document/query |
| `slop: 1` vẫn không khớp đảo thứ tự | Chuyển vị hai term cần positional cost 2 | Thử slop 2 và xác minh nghiệp vụ có chấp nhận đảo thứ tự không |
| Phrase khớp quá nhiều document | Slop cao, term phổ biến, query analyzer loại token | Hạ slop, kiểm tra positions/stopwords và test precision |
| `match` AND trả kết quả không đúng cụm | AND chỉ yêu cầu đủ token, không kiểm tra thứ tự/liền kề | Dùng `match_phrase` |
| `match_phrase` báo field thiếu positions | Field được index với `index_options: docs` hoặc `freqs` | Tạo index mới có `positions` và reindex |
| Phrase query nối hai giá trị array | Slop đủ lớn vượt `position_increment_gap` | Kiểm tra mapping gap và giảm slop/đổi model |
| Từ bị loại bởi stopword làm phrase sai | Position increments của index/search analyzer khác nhau | Kiểm tra token và position qua `_analyze` |
| Cụm đồng nghĩa nhiều từ không khớp | Token graph/synonym rule/analyzer không tương thích | Kiểm tra `synonym_graph` và search analyzer |
| Query typo không khớp dù slop cao | Slop chỉ đổi vị trí, không sửa ký tự | Cân nhắc fuzzy match riêng và giới hạn |
| Phrase prefix quá chậm | Prefix cuối mở rộng quá nhiều term | Giảm `max_expansions`, thiết kế autocomplete riêng |
| Score không ưu tiên phrase như kỳ vọng | Boost thấp/cao, BM25 và corpus ảnh hưởng | Dùng `_explain`, tập relevance labels và tuning |
| Mapping đã sửa positions nhưng phrase vẫn lỗi | Document cũ được index theo mapping trước | Tạo index mới và reindex |

### 13.1. Quy trình debug ngắn

1. Xem mapping thực tế: `GET /{index}/_mapping`.
2. Chạy `_analyze` với đúng analyzer của field.
3. So token và position của câu nguồn với query.
4. Kiểm tra `index_options` có lưu positions không.
5. Kiểm tra stopword, synonym, array gap và search analyzer.
6. Bắt đầu bằng slop 0; tăng từng bước nhỏ và ghi nhận document mới xuất hiện.
7. Dùng `_explain` để kiểm tra score; dùng `profile` nếu cần phân tích chi phí.
8. Đánh giá lại precision/recall trước khi thay đổi mặc định production.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** `match` với `operator: and` có bảo đảm token xuất hiện theo đúng thứ tự và liền nhau không?  
*Đáp án:* Không. Nó yêu cầu đủ token nhưng không kiểm tra quan hệ phrase.

**Câu 2.** `match_phrase` mặc định có giá trị slop bao nhiêu?  
*Đáp án:* 0, nghĩa là phrase theo đúng vị trí/thứ tự.

**Câu 3.** Query `quick fox` khớp document `quick brown fox` với slop tối thiểu bao nhiêu trong ví dụ đơn giản?  
*Đáp án:* 1 vì có một vị trí token chen giữa.

**Câu 4.** Vì sao query `quick fox` cần slop 2 để khớp `fox quick`?  
*Đáp án:* Chuyển vị hai term liền kề có positional cost 2.

**Câu 5.** Slop có sửa lỗi gõ `quik` thành `quick` không?  
*Đáp án:* Không. Slop điều khiển vị trí token; typo tolerance là vấn đề khác.

**Câu 6.** Vì sao `match_phrase` cần positions?  
*Đáp án:* Nó phải biết thứ tự và khoảng cách token trong document.

**Câu 7.** `position_increment_gap` mặc định giữa các giá trị của text array là bao nhiêu?  
*Đáp án:* 100; điều này ngăn phrase query thông thường ghép các phần tử array độc lập.

**Câu 8.** Phrase query trên field `text` có stopword filter có thể bị ảnh hưởng bởi điều gì?  
*Đáp án:* Token bị loại có thể để lại position gap; index/search analyzer phải tương thích.

**Câu 9.** Khi nào dùng `match_phrase_prefix`?  
*Đáp án:* Khi token cuối của phrase chưa hoàn chỉnh, ví dụ autocomplete.

**Câu 10.** Nếu field đã index với `index_options: docs`, có thể bật positions chỉ bằng update mapping không?  
*Đáp án:* Không khôi phục được positions cũ; cần index mới có positions và reindex.

**Câu 11.** `should` phrase boost trong bool query có luôn bắt buộc khớp không?  
*Đáp án:* Không nếu đã có must/filter; mặc định nó thường chỉ tăng score, trừ khi đặt `minimum_should_match`.

**Câu 12.** Khi cần quy tắc thứ tự/khoảng cách phức tạp hơn một phrase slop, nên xem query nào?  
*Đáp án:* Intervals query.

## 15. Tài liệu tham khảo chính thức

1. [Match phrase query — Elasticsearch Query DSL](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query-phrase).
2. [Match query — operator, analyzer và minimum_should_match](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query).
3. [Match phrase prefix query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query-phrase-prefix).
4. [Intervals query — quy tắc term positions](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-intervals-query).
5. [Index options — docs, freqs, positions, offsets](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/index-options).
6. [Position increment gap trong text field mapping](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/position-increment-gap).
7. [Analyzer — pipeline char filter, tokenizer, token filter](https://www.elastic.co/docs/reference/text-analysis/analyzer).
8. [Analyze API — kiểm tra token và position](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze).
9. [Stop token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-stop-tokenfilter).
10. [Synonym graph token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter).
11. [Boolean query — must, should, filter, minimum_should_match](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query).
12. [Highlighting search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/highlighting).
13. [Explain API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-explain).
14. [Search profile](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile).
15. [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java).
16. [Spring Data Elasticsearch Reference](https://docs.spring.io/spring-data/elasticsearch/reference/).

Các tài liệu Elastic dạng `/docs/reference` thường là bản hiện hành. Khi triển khai, hãy đối chiếu với phiên bản cluster và release train Java/Spring Data thực tế; token positions và kết quả phrase query cần được xác minh bằng dữ liệu của ứng dụng.

## 16. Dọn dữ liệu lab

Chỉ xóa index sau khi hoàn thành thực hành trên môi trường lab riêng:

```http
DELETE /phrase_lab
DELETE /no_positions_lab
```

Các lệnh trên xóa index cùng toàn bộ document. Không chạy với index production hoặc dữ liệu dùng chung.

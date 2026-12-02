# Highlight và giới hạn khi làm nổi bật kết quả

## Mục tiêu bài học

Trong chương **Kết quả và phân trang** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, Search API không chỉ trả về document phù hợp mà còn có thể trả các đoạn văn bản làm nổi bật phần khớp truy vấn. Tính năng này gọi là **highlighting**. Nó giúp giao diện cho người dùng biết vì sao một kết quả xuất hiện và từ khóa nằm ở đâu trong nội dung.

Highlighting có chi phí xử lý và giới hạn riêng. Nếu yêu cầu quá nhiều field, quá nhiều fragment hoặc highlight văn bản rất dài, Search response có thể lớn và tốn CPU/bộ nhớ hơn dự kiến. Nếu render snippet không an toàn, nội dung HTML từ document còn có thể gây lỗi bảo mật ở giao diện.

Sau bài học, bạn có thể:

1. Bật highlighting bằng phần `highlight` của Search API và đọc mảng fragment trong response.
2. Phân biệt ba highlighter phổ biến: `unified`, `plain` và `fvh`.
3. Cấu hình `fragment_size`, `number_of_fragments`, `no_match_size` và thứ tự fragment.
4. Tùy chỉnh `pre_tags`, `post_tags`, `encoder` và boundary scanner.
5. Hiểu `require_field_match`, `highlight_query` và `matched_fields`.
6. Chọn mapping phù hợp cho highlighter, đặc biệt khi dùng Fast Vector Highlighter.
7. Giới hạn số hit, field, fragment và số ký tự được phân tích để bảo vệ độ trễ và kích thước response.
8. Xử lý snippet an toàn trong ứng dụng Java/Spring Data Elasticsearch.

Bài sử dụng REST API trong Kibana Dev Tools. Mặc định và chi tiết hỗ trợ của highlighter có thể thay đổi theo phiên bản Elasticsearch; khi triển khai cần xác minh trên cluster mục tiêu.

## 1. Highlighting là gì?

### 1.1. Từ query đến đoạn văn bản được làm nổi bật

Giả sử người dùng tìm:

```text
Elasticsearch highlighting
```

Document có nội dung:

```text
Elasticsearch provides highlighting so a search interface can show
where matching terms occur in the original document.
```

Search API có thể trả một đoạn văn bản với tag bao quanh những phần được nhận diện là khớp:

```html
<em>Elasticsearch</em> provides <em>highlighting</em> so a search
interface can show where matching terms occur in the original document.
```

Giao diện có thể dùng tag để tô màu hoặc in đậm cụm khớp. Highlighting là metadata trình bày đi kèm hit; nó không thay đổi document gốc và cũng không quyết định document có được trả về hay không.

### 1.2. Highlight không phải một query riêng

Một request Search có thể chứa:

- `query`: quyết định document nào được trả về.
- `sort`: quyết định thứ tự hit.
- `from`/`size` hoặc `search_after`: quyết định trang kết quả.
- `highlight`: yêu cầu tạo các fragment từ field của từng hit.

Ví dụ:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch highlighting"
    }
  },
  "highlight": {
    "fields": {
      "body": {}
    }
  }
}
```

Phần `query` tìm document; phần `highlight` yêu cầu tạo snippet cho field `body`. Nếu bỏ `highlight`, tập hit vẫn được tìm như cũ nhưng response không có fragment highlight.

### 1.3. Response highlight nằm ở đâu?

Response có thể chứa:

```json
{
  "hits": {
    "hits": [
      {
        "_id": "a01",
        "_source": {
          "title": "Elasticsearch highlighting",
          "body": "Elasticsearch provides highlighting for search results."
        },
        "highlight": {
          "body": [
            "<em>Elasticsearch</em> provides <em>highlighting</em> for search results."
          ]
        }
      }
    ]
  }
}
```

Lưu ý:

- `highlight` nằm trên từng hit, cùng cấp với `_source` và `_score`.
- Mỗi field highlight thường trả về một mảng fragment.
- Fragment là đoạn text có tag; nó không phải bản cập nhật của `_source`.
- Nếu field không có đoạn phù hợp hoặc không đủ dữ liệu để highlight, field có thể không xuất hiện trong object `highlight`.
- Không giả định mọi hit đều có cùng số fragment.

### 1.4. Highlight không thay thế snippet logic ở ứng dụng

Highlight phù hợp để cho người dùng thấy vị trí term khớp. Nếu sản phẩm cần một đoạn tóm tắt biên tập, preview do AI tạo, hoặc một đoạn trích có cấu trúc nghiệp vụ, đó là logic khác.

Không nên dùng fragment highlight như bản tóm tắt nội dung. Highlighter ưu tiên vùng có term/query match, không hiểu đầy đủ chủ đề hoặc ý nghĩa của document.

## 2. Các loại Highlighter

Elasticsearch cung cấp ba loại highlighter thường gặp: `unified`, `plain` và `fvh` (Fast Vector Highlighter).

| Loại | Đặc điểm | Mapping/dữ liệu cần lưu | Khi cân nhắc |
|---|---|---|---|
| `unified` | Highlighter mặc định; kết hợp thông tin term/offset phù hợp để tạo fragment và hỗ trợ nhiều loại query | Có thể dùng postings offsets, term vectors hoặc fallback tùy field/mapping | Lựa chọn đầu tiên cho phần lớn trường hợp |
| `plain` | Xây một cấu trúc index nhỏ trong bộ nhớ cho từng document/field rồi chạy lại query để tìm vị trí | Thường cần text nguồn; không yêu cầu term vectors | Field nhỏ, số hit/field ít, cần kiểm soát tương thích |
| `fvh` | Fast Vector Highlighter, tận dụng term vectors có positions và offsets | Field phải có `term_vector: with_positions_offsets` | Corpus/field phù hợp và đã chấp nhận chi phí lưu term vectors |

### 2.1. Unified Highlighter

`unified` là lựa chọn mặc định nếu không chỉ định `type`. Nó được thiết kế để hỗ trợ các kiểu query hiện đại, tạo fragment theo mức độ liên quan và sử dụng thông tin đã có trong index khi có thể.

Ví dụ:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch highlighting"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "type": "unified"
      }
    }
  }
}
```

Unified có thể sử dụng postings offsets khi field được index với offsets, term vectors nếu có, hoặc phân tích lại nội dung theo cách phù hợp. Do đó không cần mặc định bật term vectors cho mọi field chỉ để dùng highlight.

**Khuyến nghị:** bắt đầu với unified, đo độ trễ và kiểm tra fragment trên dữ liệu thực tế trước khi đổi sang highlighter khác.

### 2.2. Plain Highlighter

`plain` sử dụng một index nhỏ trong bộ nhớ cho từng document/field để xác định vùng khớp. Vì phải chạy lại query trong quá trình highlight, nó có thể tốn CPU hơn khi có nhiều hit, nhiều field hoặc document lớn.

Ví dụ:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch highlighting"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "type": "plain",
        "fragment_size": 120,
        "number_of_fragments": 2
      }
    }
  }
}
```

Plain có thể hữu ích trong một số tình huống nhỏ và khi cần hành vi highlighter này, nhưng không nên chọn chỉ vì tên “plain” có vẻ đơn giản. Hãy benchmark với số hit và độ dài text thực tế.

Một số tùy chọn như `fragmenter` áp dụng riêng cho plain highlighter. Không sao chép mọi tùy chọn của plain sang unified/FVH rồi giả định chúng có cùng tác dụng.

### 2.3. Fast Vector Highlighter (FVH)

FVH sử dụng term vectors để xác định vị trí và offset. Field phải lưu ít nhất:

```json
{
  "body_fvh": {
    "type": "text",
    "term_vector": "with_positions_offsets"
  }
}
```

Ví dụ query:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body_fvh": "Elasticsearch highlighting"
    }
  },
  "highlight": {
    "fields": {
      "body_fvh": {
        "type": "fvh",
        "fragment_size": 120,
        "number_of_fragments": 2
      }
    }
  }
}
```

Ưu điểm là highlighter có thể dùng term vector để tìm vị trí nhanh, nhất là trong các field dài hoặc trường hợp đã được thiết kế cho FVH. Đổi lại, term vectors làm tăng dung lượng index và chi phí ingest.

Không bật `term_vector` trên toàn bộ text field nếu chưa có nhu cầu rõ ràng. Chỉ bật trên field cần FVH hoặc tính năng phụ thuộc term vector, rồi đo kích thước index.

### 2.4. Chọn highlighter theo nhu cầu

| Tình huống | Điểm bắt đầu |
|---|---|
| Tìm kiếm thông thường, cần snippet mặc định | `unified` |
| Field nhỏ, ít hit, cần thử hành vi plain | `plain` |
| Field dài, có term vectors được thiết kế sẵn | `fvh` |
| Query có phrase, synonym hoặc cấu trúc phức tạp | Thử `unified` trước, xác minh kết quả |
| Cần tiết kiệm dung lượng index | Tránh bật term vectors chỉ vì highlight; thử unified |
| Cần kiểm soát chi phí ở response lớn | Giới hạn hit/field/fragment trước khi đổi highlighter |

Không có highlighter nào tự động làm query search nhanh hơn. Highlighter xử lý phần trình bày của hit và có chi phí riêng.

## 3. Cấu hình cơ bản của Highlight API

### 3.1. Chỉ định field cần highlight

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "title": {},
      "body": {}
    }
  }
}
```

`fields` là object có tên field cần highlight. Mỗi field có thể có cấu hình riêng. Nên chỉ định các field giao diện thực sự hiển thị thay vì dùng wildcard rộng trên mọi field text.

### 3.2. Fragment size

`fragment_size` đặt kích thước mục tiêu của mỗi fragment tính theo ký tự:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "fragment_size": 90
      }
    }
  }
}
```

Kích thước thực tế có thể thay đổi do highlighter chọn ranh giới từ/câu hoặc cần bao trọn vùng match. Không xem `fragment_size` là giới hạn cứng byte của response.

### 3.3. Number of fragments

`number_of_fragments` quy định số fragment tối đa muốn nhận cho field:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "fragment_size": 100,
        "number_of_fragments": 3
      }
    }
  }
}
```

Giới hạn này ảnh hưởng trực tiếp kích thước response. Nếu chỉ cần một snippet, đặt 1. Nếu muốn nhiều đoạn để người dùng chọn vị trí liên quan, đặt số nhỏ phù hợp với giao diện.

Khi `number_of_fragments` bằng 0, highlighter trả về toàn bộ field thay vì chia thành các fragment. Trong trường hợp đó `fragment_size` không còn tác dụng như giới hạn fragment.

### 3.4. Fragment order

Có thể sắp xếp fragment theo điểm:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch highlighting"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "fragment_size": 100,
        "number_of_fragments": 3,
        "order": "score"
      }
    }
  }
}
```

`order: "score"` yêu cầu các fragment có điểm liên quan cao hơn đứng trước. Nếu không cần sắp xếp theo score, có thể để thứ tự theo vị trí văn bản. Hãy chọn dựa trên UX: một đoạn tốt nhất thường phù hợp với thẻ kết quả; nhiều đoạn theo thứ tự tài liệu có thể hữu ích khi người dùng đọc dài.

### 3.5. No match size

`no_match_size` yêu cầu trả một đoạn từ đầu field khi field không có fragment khớp:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "require_field_match": false,
        "no_match_size": 80
      }
    }
  }
}
```

Trong ví dụ, query khớp title; highlighter được phép xét body dù query không nhắm trực tiếp body. Nếu body không có term phù hợp, `no_match_size` có thể trả phần đầu của body với độ dài mục tiêu.

No-match fragment không phải nội dung đã khớp query. Giao diện nên phân biệt fragment có highlight với preview dự phòng nếu trải nghiệm sản phẩm cần điều đó.

## 4. Tùy chỉnh tag và mã hóa HTML

### 4.1. Pre tags và post tags

Mặc định, Elasticsearch thường bọc vùng khớp bằng `<em>` và `</em>`. Có thể thay bằng tag khác:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "pre_tags": ["<strong class=\"hit\">"],
    "post_tags": ["</strong>"],
    "fields": {
      "body": {}
    }
  }
}
```

Tag được thêm vào quanh vùng match trong fragment. Nếu chỉ định nhiều tag, highlighter có thể chọn tag theo các mức ưu tiên tương ứng; không nên dựa vào việc thứ tự tag biểu diễn một ý nghĩa nghiệp vụ cố định.

### 4.2. Encoder HTML

Nội dung document có thể chứa ký tự HTML như `<`, `>`, `&` hoặc thậm chí markup do người dùng nhập. Nếu ứng dụng chèn snippet trực tiếp vào HTML mà không encode, có nguy cơ XSS.

Có thể yêu cầu highlighter encode nội dung text:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "encoder": "html",
    "pre_tags": ["<mark>"],
    "post_tags": ["</mark>"],
    "fields": {
      "body": {}
    }
  }
}
```

Với `encoder: "html"`, nội dung nguồn được HTML-encode trước khi trả fragment, trong khi tag do cấu hình cung cấp được dùng làm wrapper highlight.

**Không tắt escaping ở frontend chỉ vì Elasticsearch đã thêm tag.** Hãy thống nhất rõ response nào được phép chứa HTML tin cậy và dùng cơ chế render/sanitize an toàn. Nếu frontend dùng framework tự escape HTML, cần xử lý wrapper theo một chính sách rõ ràng để vừa giữ highlight vừa không thực thi markup từ document.

### 4.3. Chỉ dùng tag do ứng dụng kiểm soát

Không lấy `pre_tags` hoặc `post_tags` trực tiếp từ input không tin cậy. Không cho phép người dùng tự cung cấp đoạn HTML tùy ý để được ghép vào snippet. Dùng một bộ tag cố định như `<mark>` hoặc `<em>` và giữ nội dung nguồn được encode.

### 4.4. Ví dụ ký tự HTML trong document

Giả sử nội dung gốc:

```text
Elasticsearch uses <em> as an example tag & stores text.
```

Khi bật HTML encoder, các ký tự trong nguồn được encode để hiển thị như văn bản; wrapper highlight do ứng dụng cấu hình vẫn đánh dấu từ khớp. Điều này giúp tránh nhầm tag có trong nội dung với tag highlighter chèn vào.

## 5. Điều khiển ranh giới fragment

### 5.1. Boundary scanner

Highlighter có thể chọn ranh giới fragment dựa trên ký tự, từ hoặc câu:

| Giá trị | Cách chọn ranh giới |
|---|---|
| `chars` | Theo ranh giới ký tự/khoảng cắt phù hợp |
| `word` | Cố gắng tránh cắt giữa từ |
| `sentence` | Ưu tiên ranh giới câu |

Ví dụ:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch highlighting"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "fragment_size": 140,
        "number_of_fragments": 2,
        "boundary_scanner": "sentence",
        "boundary_scanner_locale": "en-US"
      }
    }
  }
}
```

`boundary_scanner_locale` là locale dùng khi chọn ranh giới theo từ/câu. Với tiếng Việt, cần kiểm tra kết quả trên nội dung thực tế vì cách phân tách câu, dấu câu và từ ghép có thể khác giữa ngôn ngữ và tokenizer.

Không phải highlighter nào cũng hỗ trợ mọi tùy chọn boundary giống nhau. Kiểm tra tài liệu đúng phiên bản và Validate/Search trên fixture trước khi đưa vào production.

### 5.2. Fragment size không phải số từ

`fragment_size` tính theo ký tự, không phải token hay số từ. Một fragment 100 ký tự có thể chứa ít từ nếu có từ dài, URL hoặc mã kỹ thuật; ngược lại có thể chứa nhiều từ ngắn.

Nếu giao diện cần giới hạn theo số từ, ứng dụng có thể cần xử lý presentation thêm, nhưng phải giữ nguyên tag và bảo đảm không cắt giữa một cặp tag.

### 5.3. Fragment offset và full-field mode

Trong một số trường hợp, có thể cần lấy toàn bộ field hoặc điều khiển vùng bắt đầu. `number_of_fragments: 0` yêu cầu trả toàn field. Điều này tiện cho field ngắn như title, nhưng nguy hiểm với body dài vì response có thể rất lớn.

Không dùng full-field highlight cho nội dung dài chỉ để tránh thiết kế snippet. Giới hạn fragment thường phù hợp hơn với trang kết quả tìm kiếm.

## 6. Kiểm soát field nào được highlight

### 6.1. Require Field Match

`require_field_match` mặc định thường là `true`. Khi đó highlighter chỉ highlight field nếu query có điều kiện nhắm tới field đó.

Ví dụ query nhắm title nhưng highlight body:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "require_field_match": true
      }
    }
  }
}
```

Với `require_field_match: true`, body có thể không được highlight vì query chỉ nhắm title.

Nếu đặt false:

```json
{
  "highlight": {
    "fields": {
      "body": {
        "require_field_match": false
      }
    }
  }
}
```

Highlighter có thể xét các term của query trên body, kể cả query gốc nhắm field khác. Chỉ dùng cách này khi việc highlight xuyên field phù hợp với trải nghiệm và không làm người dùng hiểu nhầm vì sao document được trả về.

### 6.2. Highlight Query

`highlight_query` cho phép chỉ định query riêng để tạo highlight. Nó hữu ích khi logic tìm kiếm và logic highlight cần khác nhau, ví dụ query chính có rescore hoặc có một điều kiện bổ sung chỉ để làm nổi bật.

Ví dụ query chính tìm một term:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "highlight_query": {
          "match_phrase": {
            "body": "Elasticsearch highlighting"
          }
        }
      }
    }
  }
}
```

Hit vẫn được xác định bởi query chính `match body: Elasticsearch`. Highlight chỉ sử dụng `highlight_query` để chọn vùng text cần đánh dấu; nó không thay đổi tập hit.

Nếu highlight query không bao gồm các phần liên quan của query chính, một hit có thể được trả về nhưng không có đoạn highlight. Khi thêm query riêng, hãy cân nhắc kết hợp lại các điều kiện cần highlight thay vì vô tình bỏ mất term chính.

### 6.3. Matched Fields

Khi một nội dung được index dưới nhiều multi-field khác nhau (ví dụ field gốc và field đã stemming), có thể cần highlight một field dựa trên matches từ nhiều field liên quan.

Ví dụ mapping khái niệm:

```json
{
  "properties": {
    "body": {
      "type": "text",
      "fields": {
        "stemmed": {
          "type": "text",
          "analyzer": "english"
        }
      }
    }
  }
}
```

Một cấu hình highlight có thể dùng `matched_fields` để kết hợp matches từ field gốc và subfield:

```http
GET /articles/_search
{
  "query": {
    "match": {
      "body.stemmed": "running"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "matched_fields": ["body", "body.stemmed"],
        "type": "unified"
      }
    }
  }
}
```

`matched_fields` đặc biệt hữu ích với multi-fields có cùng nội dung nhưng analyzer khác nhau. Hãy kiểm tra hỗ trợ theo highlighter và mapping cụ thể; field nguồn cần có khả năng cung cấp văn bản/offset phù hợp để tạo fragment. Không gom những field có nội dung khác nhau vào cùng matched_fields chỉ để tăng số match.

## 7. Highlighting với nested fields và multi-fields

### 7.1. Nested fields

Nếu document có nested object, highlight field con cần dùng đúng tên/path và nested query để chọn document cha theo nested condition.

Ví dụ query:

```http
GET /products/_search
{
  "query": {
    "nested": {
      "path": "reviews",
      "query": {
        "match": {
          "reviews.comment": "Elasticsearch"
        }
      },
      "inner_hits": {
        "highlight": {
          "fields": {
            "reviews.comment": {}
          }
        }
      }
    }
  }
}
```

Với nested data, `inner_hits` có thể mang thông tin highlight của nested document phù hợp. Đây là trường hợp khác với highlight field cấp document cha; cấu trúc response và path phải được xử lý tương ứng ở ứng dụng.

### 7.2. Multi-fields

Field `title` dạng text và `title.keyword` dạng keyword phục vụ hai mục đích:

- `title`: full-text query và highlight term.
- `title.keyword`: exact match, sort và aggregation.

Thông thường highlight phần văn bản trên `title`. Không kỳ vọng subfield keyword tự cung cấp token-level highlighting như text field đã phân tích.

### 7.3. Highlight nhiều field

Có thể yêu cầu nhiều field:

```http
GET /articles/_search
{
  "query": {
    "multi_match": {
      "query": "Elasticsearch highlighting",
      "fields": ["title", "summary", "body"]
    }
  },
  "highlight": {
    "fields": {
      "title": {
        "number_of_fragments": 0
      },
      "summary": {
        "fragment_size": 100,
        "number_of_fragments": 1
      },
      "body": {
        "fragment_size": 120,
        "number_of_fragments": 2
      }
    }
  }
}
```

Mỗi field có thể có giới hạn riêng. Hãy tránh highlight nhiều field dài nếu giao diện chỉ hiển thị một snippet. Lượng dữ liệu trả về tăng theo số hit, số field và số fragment.

## 8. Giới hạn và tác động hiệu năng

### 8.1. Highlight chỉ chạy cho các hit được trả về

Highlight được tạo cho hit của Search response, không phải cho toàn bộ document khớp query. `size` giới hạn số hit trong trang; vì vậy giới hạn số hit cũng là một cách kiểm soát chi phí highlight.

Ví dụ:

```http
GET /articles/_search
{
  "size": 10,
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "fragment_size": 120,
        "number_of_fragments": 1
      }
    }
  }
}
```

Với 10 hit và một fragment mỗi hit, response có tối đa khoảng 10 fragment cho field đó (mỗi hit có thể ít hơn hoặc không có fragment). Tăng size lên 100 và highlight 5 field có thể tạo ra hàng trăm fragment.

### 8.2. Giới hạn số field

Chỉ highlight field cần hiển thị:

- `title` nếu thẻ kết quả chỉ cần title.
- `summary` nếu cần đoạn mô tả ngắn.
- `body` nếu trang chi tiết cần snippet nội dung.

Không dùng wildcard trên tất cả field text của index nếu không có lý do. Một document có thể chứa nhiều field lớn, nested objects hoặc nội dung được ingest từ nguồn ngoài.

### 8.3. Giới hạn số fragment và kích thước

Kết hợp `fragment_size` và `number_of_fragments` để giới hạn response. Ví dụ:

```json
{
  "highlight": {
    "fields": {
      "body": {
        "fragment_size": 120,
        "number_of_fragments": 2
      }
    }
  }
}
```

Giới hạn này là một mục tiêu fragment, không phải giới hạn cứng tổng byte. Tag, ký tự Unicode, nội dung nguồn và boundary scanner có thể làm kích thước thực tế khác dự kiến.

### 8.4. Giới hạn số ký tự được phân tích

Highlighter có thể cần phân tích lại phần text của field. Với field rất dài, chi phí có thể lớn. Elasticsearch có setting:

```json
{
  "index.highlight.max_analyzed_offset": 1000000
}
```

Setting `index.highlight.max_analyzed_offset` giới hạn offset ký tự mà highlighter phân tích trong các trường hợp cần phân tích lại. Giá trị mặc định thường là 1.000.000 ký tự; kiểm tra phiên bản và cấu hình cluster trước khi dựa vào giá trị mặc định.

Có thể kiểm tra setting trên index:

```http
GET /articles/_settings?filter_path=*.settings.index.highlight.max_analyzed_offset
```

Khi field vượt giới hạn, highlighter có thể dừng xử lý ở offset được cấu hình hoặc phát sinh hành vi/lỗi phụ thuộc loại highlighter và phiên bản. Không giả định nó luôn highlight được toàn bộ field rất dài.

**Không tăng giới hạn vô hạn để che vấn đề thiết kế.** Nếu giao diện chỉ cần snippet, hãy giới hạn fragment; nếu field chứa tài liệu hàng MB, cân nhắc tách nội dung, lưu preview hoặc tạo field tóm tắt phù hợp.

### 8.5. Chi phí lưu trữ và ingest

- FVH cần term vectors với positions/offsets, làm tăng dung lượng index.
- Unified có thể tận dụng postings offsets hoặc term vectors nếu có; việc thêm offsets/term vectors có chi phí lưu trữ và ingest.
- Plain có thể phải xây cấu trúc tạm trong bộ nhớ khi highlight.
- Dữ liệu lớn và số hit nhiều làm tăng chi phí xử lý snippet.

Chỉ bật thông tin index bổ sung khi use case và benchmark chứng minh có lợi. Đo cả dung lượng index, ingest throughput và Search latency.

### 8.6. Highlight không phải lúc nào cũng đồng nhất với cách người dùng đọc

Highlighter dựa trên query, analyzer và cấu trúc term. Khi có stemming, synonym, wildcard, phrase hoặc bool phức tạp, fragment có thể không giống một phép tìm chuỗi nguyên văn.

Nếu cần chính xác một cụm từ nghiệp vụ, có thể dùng `highlight_query` hoặc field riêng. Kiểm thử bằng query thật và dữ liệu đa dạng; không viết frontend giả định tag chỉ bao quanh chuỗi nhập ban đầu.

## 9. Thực hành: xây index và kiểm tra các tùy chọn Highlight

Bài lab dùng Kibana Dev Tools Console. Index riêng `es-lab-highlight-004`. Kiểm tra trước khi tạo:

```http
HEAD /es-lab-highlight-004
```

Nếu index đã tồn tại, chọn một tên khác và thay nhất quán trong tất cả request. Không xóa hoặc ghi đè dữ liệu ngoài lab.

### 9.1. Tạo mapping

```http
PUT /es-lab-highlight-004
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "summary": {
        "type": "text"
      },
      "body": {
        "type": "text"
      },
      "body_fvh": {
        "type": "text",
        "term_vector": "with_positions_offsets"
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      }
    }
  }
}
```

`body` dùng cho unified/plain highlighter. `body_fvh` được cấu hình term vectors để thực hành FVH. Nội dung hai field được nạp giống nhau nhằm so sánh hành vi trên cùng văn bản.

Kiểm tra mapping:

```http
GET /es-lab-highlight-004/_mapping
```

### 9.2. Nạp sáu document

```http
POST /es-lab-highlight-004/_bulk
{"index":{"_id":"h01"}}
{"title":"Elasticsearch highlighting guide","summary":"Learn how highlighting marks matching terms in search results.","body":"Elasticsearch highlighting marks matching terms in search results. The unified highlighter can create useful fragments around the matching words. A good snippet helps readers understand why this article was returned.","body_fvh":"Elasticsearch highlighting marks matching terms in search results. The unified highlighter can create useful fragments around the matching words. A good snippet helps readers understand why this article was returned.","category":"search","status":"published"}
{"index":{"_id":"h02"}}
{"title":"Elasticsearch and BM25","summary":"A guide to relevance scoring and ranking.","body":"BM25 is a relevance scoring function. It ranks documents using term statistics and field length. Ranking and snippet presentation are separate parts of a search response.","body_fvh":"BM25 is a relevance scoring function. It ranks documents using term statistics and field length. Ranking and snippet presentation are separate parts of a search response.","category":"search","status":"published"}
{"index":{"_id":"h03"}}
{"title":"Elasticsearch analyzers","summary":"Understand tokenization and normalization.","body":"Elasticsearch analyzers convert text into tokens. Token filters can normalize words before they are stored in the index. Search analyzers process query text.","body_fvh":"Elasticsearch analyzers convert text into tokens. Token filters can normalize words before they are stored in the index. Search analyzers process query text.","category":"analysis","status":"published"}
{"index":{"_id":"h04"}}
{"title":"Search result pagination","summary":"Use from, size and search_after carefully.","body":"Search results can be paginated with a stable sort. Deep pagination can consume resources, so choose a suitable page strategy.","body_fvh":"Search results can be paginated with a stable sort. Deep pagination can consume resources, so choose a suitable page strategy.","category":"search","status":"published"}
{"index":{"_id":"h05"}}
{"title":"Safe highlighted snippets","summary":"Render snippets without executing document markup.","body":"Search interfaces should encode untrusted text before rendering HTML. Highlight tags must come from application-controlled configuration. Never trust markup embedded in source documents.","body_fvh":"Search interfaces should encode untrusted text before rendering HTML. Highlight tags must come from application-controlled configuration. Never trust markup embedded in source documents.","category":"security","status":"published"}
{"index":{"_id":"h06"}}
{"title":"Elasticsearch highlighting snippets","summary":"Create fragments for long documents.","body":"Elasticsearch highlighting returns fragments around query matches. Fragment size and fragment count should be limited to keep search responses manageable.","body_fvh":"Elasticsearch highlighting returns fragments around query matches. Fragment size and fragment count should be limited to keep search responses manageable.","category":"search","status":"published"}
```

`_bulk` nhận NDJSON: mỗi dòng action theo sau bởi một dòng document và payload kết thúc bằng newline. Kiểm tra `errors: false` và từng `items[].index`; HTTP 200 không bảo đảm mọi thao tác thành công.

Refresh và kiểm tra số document:

```http
POST /es-lab-highlight-004/_refresh
GET /es-lab-highlight-004/_count
```

Kỳ vọng `count: 6`. Nếu không đủ sáu document, xử lý lỗi ingest trước khi chạy các bài test.

### 9.3. T01 — Unified highlighter mặc định

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "_source": ["title", "body"],
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {}
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ]
}
```

Expected IDs: **`h01`, `h03`, `h06`**. Vì không chỉ định `type`, highlighter mặc định được dùng. Quan sát `hits.hits[].highlight.body` và tag bao quanh term match.

### 9.4. T02 — Chọn Plain Highlighter

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "_source": ["title", "body"],
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "type": "plain",
        "fragment_size": 110,
        "number_of_fragments": 1
      }
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ]
}
```

Expected IDs vẫn là **`h01`, `h03`, `h06`** vì highlighter không đổi query. So sánh fragment với T01; có thể có khác biệt về ranh giới/đoạn trích. Đo latency nếu muốn so sánh chi phí, nhưng sáu document không đại diện cho benchmark production.

### 9.5. T03 — Fast Vector Highlighter

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "_source": ["title", "body_fvh"],
  "query": {
    "match": {
      "body_fvh": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body_fvh": {
        "type": "fvh",
        "fragment_size": 110,
        "number_of_fragments": 1
      }
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ]
}
```

Expected IDs: **`h01`, `h03`, `h06`**. Field `body_fvh` có `term_vector: with_positions_offsets` nên đáp ứng yêu cầu của FVH.

Nếu đổi field highlight sang một text field không có term vectors phù hợp, FVH có thể báo lỗi hoặc không hoạt động theo mong đợi. Hãy kiểm tra mapping thay vì đổi highlighter tùy ý.

### 9.6. T04 — Giới hạn số fragment và kích thước

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "query": {
    "match": {
      "body": {
        "query": "Elasticsearch highlighting fragments",
        "operator": "and"
      }
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "type": "unified",
        "fragment_size": 65,
        "number_of_fragments": 2,
        "order": "score"
      }
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ]
}
```

Expected IDs: **`h01` và `h06`**. Quan sát mỗi hit có tối đa hai fragment và fragment có điểm liên quan cao hơn được ưu tiên. Độ dài fragment thực tế có thể dao động quanh 65 ký tự do ranh giới.

### 9.7. T05 — Không bắt buộc query phải nhắm field highlight

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "_source": ["title", "body"],
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "require_field_match": false,
        "fragment_size": 100,
        "number_of_fragments": 1
      }
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ]
}
```

Expected IDs: **`h01`, `h02`, `h03`, `h06`** vì title của bốn document có Elasticsearch. Với `require_field_match: false`, body có thể được highlight dựa trên term từ query dù query chính nhắm title.

`h02` là trường hợp đặc biệt: body không chứa Elasticsearch nên không có match fragment. Nó giúp quan sát sự khác nhau giữa “hit được trả về” và “field có fragment highlight”.

### 9.8. T06 — No Match Size cho field không có term khớp

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "_source": ["title", "body"],
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "require_field_match": false,
        "no_match_size": 75,
        "number_of_fragments": 1
      }
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ]
}
```

Expected IDs: **`h01`, `h02`, `h03`, `h06`**. Với `h02`, highlighter không tìm thấy term Elasticsearch trong body và có thể trả một đoạn đầu field dài mục tiêu 75 ký tự nhờ `no_match_size`.

No-match fragment không có nghĩa body đã match; ứng dụng không nên hiển thị nó như đoạn chứa từ khóa được đánh dấu.

### 9.9. T07 — Highlight Query chỉ làm nổi bật phrase

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "_source": ["title", "body"],
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "highlight_query": {
          "match_phrase": {
            "body": "Elasticsearch highlighting"
          }
        }
      }
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ]
}
```

Expected hit IDs: **`h01`, `h03`, `h06`** vì cả ba body đều chứa Elasticsearch. Highlight query là phrase nên fragment của `h01` và `h06` có thể làm nổi bật cụm đầy đủ; `h03` không có phrase liên tiếp và có thể không có fragment.

Đây là ví dụ rõ rằng `highlight_query` chỉ điều khiển highlight, không thay đổi điều kiện lấy hit của query chính.

### 9.10. T08 — Trả toàn bộ field thay vì chia fragment

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "highlight": {
    "fields": {
      "body": {
        "number_of_fragments": 0,
        "pre_tags": ["<mark>"],
        "post_tags": ["</mark>"]
      }
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ]
}
```

Expected IDs: **`h01`, `h03`, `h06`**. Với mỗi hit, highlighter trả toàn bộ field thay vì một số fragment. Chỉ dùng cách này cho field ngắn; nếu body dài, response có thể tăng rất mạnh.

### 9.11. T09 — HTML encoder và tag tùy chỉnh

```http
POST /es-lab-highlight-004/_search
{
  "size": 10,
  "query": {
    "match": {
      "body": "HTML encode"
    }
  },
  "highlight": {
    "encoder": "html",
    "pre_tags": ["<mark class=\"search-hit\">"],
    "post_tags": ["</mark>"],
    "fields": {
      "body": {
        "fragment_size": 120,
        "number_of_fragments": 1
      }
    }
  }
}
```

Expected ID: **`h05`**. Kiểm tra nội dung nguồn được encode và wrapper highlight được thêm đúng. Trong production, giữ tag do ứng dụng kiểm soát và bảo đảm frontend render snippet theo chính sách an toàn.

### 9.12. T10 — Sort hit không làm đổi nội dung highlight

```http
POST /es-lab-highlight-004/_search
{
  "size": 2,
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  },
  "sort": [
    { "title.keyword": "asc" }
  ],
  "highlight": {
    "fields": {
      "body": {
        "fragment_size": 90,
        "number_of_fragments": 1
      }
    }
  }
}
```

Expected IDs trong trang đầu theo `title.keyword` tăng dần: **`h03` và `h01`**. Highlight được tính cho hai hit trả về, không phải mọi document còn lại khớp query. Tăng `size` sẽ tăng số hit có thể cần highlight.

## 10. Bảng tổng hợp kết quả lab

| Test | Mục đích | Expected IDs / hành vi |
|---|---|---|
| T01 | Unified mặc định | `h01, h03, h06`; highlight body |
| T02 | Plain highlighter | Cùng tập hit; fragment có thể khác |
| T03 | FVH | `h01, h03, h06`; body_fvh có term vectors |
| T04 | Giới hạn fragment | `h01, h06`; tối đa hai fragment mỗi hit |
| T05 | require_field_match=false | `h01, h02, h03, h06`; h02 body không có match |
| T06 | no_match_size | `h02` có thể nhận preview đầu body không match |
| T07 | highlight_query phrase | Hits `h01, h03, h06`; chỉ phrase phù hợp được highlight |
| T08 | number_of_fragments=0 | Toàn bộ field body cho `h01, h03, h06` |
| T09 | HTML encoder và tag | `h05`; nội dung text được encode |
| T10 | size=2 và sort theo title.keyword | Trang đầu `h03, h01`; chỉ hai hit được highlight |

Các kết quả fragment phụ thuộc highlighter, analyzer và phiên bản; expected IDs xác định tập hit, còn nội dung fragment cần quan sát trên response thực tế.

## 11. Giới hạn và lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Hit có mặt nhưng không có highlight | Query không nhắm field; `require_field_match`; field không có term phù hợp | Kiểm tra field/query, thử false có chủ đích hoặc dùng highlight_query |
| Field body không highlight khi query nhắm title | `require_field_match` mặc định thường true | Đặt false nếu semantics xuyên field là điều mong muốn |
| No-match fragment không xuất hiện | `no_match_size` bằng 0, field không có nội dung hoặc highlighter không lấy được text | Kiểm tra source/stored field và cấu hình |
| FVH báo lỗi thiếu term vectors | Mapping không có positions/offsets | Tạo index mới với `term_vector: with_positions_offsets` và reindex |
| Unified và plain trả fragment khác nhau | Thuật toán chọn ranh giới và cách xử lý query khác nhau | Chọn highlighter theo kết quả mong muốn và test |
| Fragment bị cắt giữa câu | Boundary scanner/fragment size không phù hợp | Thử `boundary_scanner` word/sentence |
| Highlight không khớp phrase mong muốn | Query và analyzer tạo token/position khác kỳ vọng | Dùng `_analyze` và `highlight_query` |
| Highlight trả quá nhiều dữ liệu | Nhiều hit, field, fragment hoặc full-field mode | Giảm size, fields, fragments; tránh fragments=0 cho body dài |
| Search chậm sau khi bật highlight | Highlighter phải xử lý nhiều field hoặc text dài | Profile/benchmark, giảm số hit/field và giới hạn offset |
| Snippet hiển thị HTML không mong muốn | Nội dung nguồn chưa được encode | Dùng HTML encoder và render/sanitize an toàn |
| XSS qua nội dung document | Frontend tin snippet hoặc tag từ nguồn không tin cậy | Chỉ dùng wrapper tag cố định, encode nội dung và áp dụng chính sách render an toàn |
| Highlight thiếu phần cuối của field lớn | Vượt giới hạn analyzed offset | Kiểm tra `index.highlight.max_analyzed_offset` và thiết kế snippet |
| Field không có _source nên không highlight | Highlighter không lấy được văn bản nguồn/stored text | Bật _source hoặc lưu field cần highlight theo thiết kế phù hợp |
| Highlight multi-field không đủ term | `matched_fields` hoặc analyzer không tương thích | Kiểm tra mapping, matched_fields và loại highlighter |

### Checklist trước khi bật Highlight ở production

```text
[ ] Chỉ highlight field mà UI thực sự hiển thị?
[ ] Đã chọn highlighter phù hợp với mapping?
[ ] FVH field có term_vector: with_positions_offsets?
[ ] Đã giới hạn size của Search page?
[ ] Đã giới hạn fragment_size và number_of_fragments?
[ ] Có tránh number_of_fragments: 0 với body dài?
[ ] require_field_match có đúng ý định?
[ ] highlight_query có giữ các term cần làm nổi bật?
[ ] Đã cấu hình HTML encoder và tag tin cậy?
[ ] Đã kiểm tra field lớn và max_analyzed_offset?
[ ] Đã đo response size và latency dưới tải đại diện?
[ ] Frontend không render HTML từ document một cách không an toàn?
```

## 12. Tích hợp Java / Spring Data Elasticsearch

Trong ứng dụng Java, Search request có thể được xây bằng Elasticsearch Java API Client hoặc Spring Data Elasticsearch. Highlighting vẫn là một phần của Search request và response; mapping/highlighter trên server quyết định fragment.

Các nguyên tắc:

- Chỉ yêu cầu highlight cho field giao diện cần hiển thị.
- Cấu hình fragment size và số fragment phù hợp với trang kết quả.
- Dùng unified làm điểm khởi đầu; chỉ chọn plain/FVH khi có lý do kỹ thuật và kết quả benchmark.
- Nếu dùng FVH, khai báo term vectors trước khi ingest dữ liệu; thay đổi mapping này thường cần tạo index mới và reindex.
- Phân biệt query chính với `highlight_query`; highlight query không thay đổi hit selection.
- Xử lý object `highlight` riêng trong response DTO; không ghi fragment trở lại document nguồn.
- Encode/sanitize nội dung theo chính sách frontend; không coi HTML snippet là an toàn chỉ vì Elasticsearch đã trả về.
- Viết integration test cho field match, no-match, phrase highlight, nested highlight và text dài.

Nếu dùng Spring Data Elasticsearch, cách biểu diễn highlight options và đọc highlight fields phụ thuộc phiên bản thư viện. Kiểm tra API của dependency đang dùng; nếu abstraction không biểu diễn được tùy chọn cần thiết, có thể dùng native Search request phù hợp với client/server.

## 13. Câu hỏi tự kiểm tra

1. Highlighting có làm thay đổi tập document mà query trả về không?
2. Highlight fragment nằm ở đâu trong Search response?
3. Unified, plain và FVH khác nhau như thế nào?
4. Vì sao FVH cần `term_vector: with_positions_offsets`?
5. `fragment_size` được tính theo ký tự hay token?
6. `number_of_fragments: 0` có ý nghĩa gì?
7. `order: score` ảnh hưởng thứ tự fragment như thế nào?
8. `no_match_size` dùng trong trường hợp nào?
9. `require_field_match` mặc định thường là true hay false?
10. Khi nào có thể đặt `require_field_match: false`?
11. `highlight_query` có thay đổi tập hit không?
12. `matched_fields` hữu ích khi nào?
13. Vì sao `encoder: html` quan trọng với document chứa HTML do người dùng nhập?
14. Vì sao không nên lấy pre_tags/post_tags từ input người dùng?
15. `boundary_scanner` có những lựa chọn nào?
16. `index.highlight.max_analyzed_offset` giới hạn điều gì?
17. Vì sao không nên highlight toàn bộ field body dài?
18. Nếu query nhắm title nhưng cần highlight body, cần kiểm tra những tùy chọn nào?
19. Vì sao tăng số hit, field và fragment có thể làm response chậm/lớn hơn?
20. Khi tích hợp Java/Spring Data Elasticsearch, cần kiểm thử những trường hợp nào?

**Đáp án định hướng:**

1. Không; nó chỉ bổ sung fragment cho các hit đã được query chọn.
2. Trong object `highlight` của từng hit.
3. Unified là mặc định tổng quát; plain xây index nhỏ trong bộ nhớ để tìm match; FVH dùng term vectors.
4. FVH cần positions và offsets để tìm vị trí term nhanh.
5. Ký tự.
6. Trả toàn bộ field thay vì chia fragment.
7. Ưu tiên fragment có score cao hơn.
8. Khi field không có fragment khớp và cần đoạn preview từ đầu field.
9. True.
10. Khi muốn thử term của query trên field khác một cách có chủ đích.
11. Không; nó chỉ điều khiển cách highlight.
12. Khi nhiều multi-field cùng nội dung nhưng analyzer khác nhau cần góp match cho một field highlight.
13. Để encode ký tự HTML trong text nguồn trước khi render.
14. Vì có thể chèn markup không tin cậy vào response.
15. chars, word, sentence.
16. Offset ký tự tối đa highlighter phân tích trong trường hợp cần phân tích lại.
17. Vì response và chi phí xử lý có thể tăng mạnh.
18. require_field_match, highlight_query, nội dung body và no_match_size.
19. Vì highlighter xử lý text trên từng hit/field và trả nhiều fragment hơn.
20. Field match, no-match, phrase, FVH mapping, nested, HTML safety và field dài.

## 14. Ghi nhớ

**Highlighting giúp người dùng nhìn thấy vùng văn bản liên quan trong mỗi hit; nó không quyết định hit nào được tìm thấy.** Unified là điểm bắt đầu phù hợp cho phần lớn use case, plain có chi phí riêng do xử lý lại text, còn FVH cần term vectors với positions và offsets. Các tùy chọn như `fragment_size`, `number_of_fragments`, `no_match_size`, `require_field_match` và `highlight_query` quyết định cách fragment được tạo và giới hạn lượng dữ liệu trả về.

Trong production, chỉ highlight field cần hiển thị, giới hạn số hit và fragment, kiểm soát analyzed offset cho văn bản dài, và encode nội dung trước khi render HTML. Với ứng dụng Java/Spring Data Elasticsearch, giữ mapping/highlight config được kiểm thử cùng query và response DTO để snippet vừa hữu ích, vừa an toàn và không làm Search response phình quá mức.

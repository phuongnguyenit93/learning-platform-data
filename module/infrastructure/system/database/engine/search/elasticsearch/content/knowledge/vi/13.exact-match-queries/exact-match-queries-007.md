# Prefix, Wildcard, Regexp và chi phí mở rộng term

## 1. Khi nào cần tìm theo mẫu thay vì khớp toàn bộ giá trị?

Trong chương **Truy vấn chính xác** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, chúng ta dùng `term` và `terms` để tìm một giá trị keyword cụ thể. Nhưng trong ứng dụng thực tế, người dùng không phải lúc nào cũng biết toàn bộ mã hoặc chuỗi cần tìm.

Ví dụ hệ thống quản lý sản phẩm có các SKU:

```text
HP-0007/XL
HP-0008/XL
HP-0100/L
KB-0010
KB-0011
MS-0020
```

Người dùng có thể muốn tìm tất cả SKU bắt đầu bằng `HP-`, mã có đoạn `0007` ở giữa, hoặc mã theo quy tắc hai chữ cái, dấu gạch nối, bốn chữ số và hậu tố kích thước. Một hệ thống quan sát cũng có thể cần tìm chuỗi con trong URL, đường dẫn hoặc log.

Đây là các bài toán **truy vấn theo mẫu (pattern matching)**. Elasticsearch cung cấp ba nhóm query thường gặp:

- **Prefix query:** tìm term bắt đầu bằng một tiền tố.
- **Wildcard query:** tìm term theo mẫu có ký tự đại diện `*` và `?`.
- **Regexp query:** tìm term theo biểu thức chính quy dựa trên cú pháp automaton của Lucene.

Các query này thuộc nhóm **multi-term queries**: một mẫu có thể khớp nhiều term trong từ điển của Lucene. Do đó, chi phí không chỉ phụ thuộc số document trả về mà còn phụ thuộc số term phải xét, cách query được rewrite và lượng postings cần đọc.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt exact match bằng `term` với prefix, wildcard và regexp.
2. Dự đoán trường hợp nào query có thể mở rộng thành nhiều term.
3. Giải thích vì sao prefix ngắn và leading wildcard thường đắt.
4. Đọc cú pháp regexp của Lucene và phân biệt với PCRE/JavaScript regex.
5. Dùng `index_prefixes`, `search_as_you_type` hoặc field type `wildcard` khi phù hợp.
6. Hiểu query rewrite, constant score và thiết lập `search.allow_expensive_queries`.
7. Đo chi phí bằng Profile API, node stats và benchmark có kiểm soát.
8. Chọn phương án tìm kiếm phù hợp với SKU, tên sản phẩm, URL, log và dữ liệu máy sinh.

## 2. Term dictionary và ý tưởng mở rộng term

Lucene lưu các term đã lập chỉ mục trong cấu trúc từ điển theo từng segment. Một field `keyword` thường coi toàn bộ giá trị là một term; field `text` có thể tạo nhiều term sau khi analyzer tách văn bản.

Ví dụ các term của field `sku`:

```text
HP-0007/XL
HP-0008/XL
HP-0100/L
KB-0010
KB-0011
MS-0020
```

`term` query với `HP-0007/XL` nhắm đến **một giá trị term**. Nhưng `prefix` query với `HP-` có thể khớp ba term. Query phải xác định các term phù hợp rồi kết hợp postings tương ứng để tìm document.

### 2.1. Multi-term query vận hành ở mức khái quát

```mermaid
flowchart TB
    Q["Prefix / Wildcard / Regexp pattern"] --> A["Tạo automaton / biểu diễn pattern"]
    A --> D["Duyệt hoặc giao với term dictionary"]
    D --> T["Tập term khớp"]
    T --> P["Đọc postings của các term"]
    P --> R["Tập document kết quả"]
    R --> W["Rewrite / scoring / fetch"]
```

Đây là sơ đồ khái niệm. Chi tiết triển khai phụ thuộc query type, Lucene và phiên bản Elasticsearch. Điểm cần nhớ là **một pattern có thể khớp rất nhiều term**, kể cả khi kết quả cuối cùng chỉ có vài document.

- Prefix `HP-` có thể mở rộng thành các SKU bắt đầu bằng `HP-`.
- Wildcard `HP-00*` cũng có thể khớp nhiều term.
- Wildcard `*0007*` không có tiền tố cố định, nên khó giới hạn phạm vi term cần xét.
- Regexp `HP-[0-9].*` có thể khớp một tập lớn term bắt đầu bằng `HP-`.

### 2.2. Chi phí không chỉ là số lượng hit

Một query trả về 10 document vẫn có thể đắt nếu phải xét hàng trăm nghìn term. Ngược lại, một prefix dài hiếm gặp có thể nhanh dù trả về nhiều hit hơn một chút.

Các yếu tố ảnh hưởng:

- **Độ dài và độ chọn lọc của pattern:** prefix càng cụ thể thường càng thu hẹp term.
- **Cardinality của field:** số lượng giá trị term khác nhau.
- **Phân bố term:** nhiều term cùng chia sẻ prefix hoặc pattern.
- **Số shard/segment:** query thực thi trên các shard liên quan và có thể lặp công việc theo segment.
- **Rewrite strategy:** cách tập term được chuyển thành query nội bộ.
- **Số document khớp và postings:** số lượng document cần xử lý sau khi tìm term.
- **Tải đồng thời:** CPU, heap, thread pool, cache và I/O có thể đang cạnh tranh.

Không nên đánh giá query chỉ qua `hits.total` hoặc thời gian của một request đơn lẻ.

## 3. Exact match, Prefix, Wildcard và Regexp khác nhau thế nào?

| Query | Ý nghĩa | Ví dụ pattern | Kết quả minh họa |
| --- | --- | --- | --- |
| `term` | Khớp đúng một term | `HP-0007/XL` | Chỉ mã đúng toàn chuỗi |
| `prefix` | Term bắt đầu bằng chuỗi | `HP-` | Các mã HP |
| `wildcard` | Term khớp mẫu có `*`/`?` | `HP-00*` | Các mã HP-00... |
| `regexp` | Term khớp biểu thức automaton | `HP-[0-9]{4}/(XL|L)` | Mã theo cấu trúc biểu thức |

**Quy tắc lựa chọn:** nếu biết toàn bộ giá trị, dùng `term`. Nếu chỉ biết đầu chuỗi, ưu tiên `prefix`. Chỉ dùng `wildcard` hoặc `regexp` khi nghiệp vụ thật sự cần mẫu linh hoạt hơn.

Một query linh hoạt hơn không tự động tốt hơn. Mỗi mức linh hoạt thường mở rộng tập term có thể phải xét và làm chi phí khó dự đoán hơn.

## 4. Chuẩn bị index lab

Ta tạo index `sku-pattern-lab` với field `sku` là keyword để giữ nguyên mã, `product_name` và `description` là text để minh họa tìm kiếm toàn văn.

```http
PUT /sku-pattern-lab
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "product_name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "description": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Nạp dữ liệu mẫu:

```http
PUT /sku-pattern-lab/_doc/1?refresh=wait_for
{
  "sku": "HP-0007/XL",
  "product_name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây cho văn phòng",
  "category": "audio",
  "created_at": "2026-11-01"
}

PUT /sku-pattern-lab/_doc/2?refresh=wait_for
{
  "sku": "HP-0008/XL",
  "product_name": "Tai nghe chụp tai",
  "description": "Tai nghe có đệm tai mềm",
  "category": "audio",
  "created_at": "2026-11-02"
}

PUT /sku-pattern-lab/_doc/3?refresh=wait_for
{
  "sku": "HP-0100/L",
  "product_name": "Tai nghe gaming",
  "description": "Tai nghe có micro cho chơi game",
  "category": "audio",
  "created_at": "2026-11-03"
}

PUT /sku-pattern-lab/_doc/4?refresh=wait_for
{
  "sku": "KB-0010",
  "product_name": "Bàn phím cơ",
  "description": "Bàn phím có switch cơ học",
  "category": "accessories",
  "created_at": "2026-11-04"
}

PUT /sku-pattern-lab/_doc/5?refresh=wait_for
{
  "sku": "KB-0011",
  "product_name": "Bàn phím không dây",
  "description": "Bàn phím Bluetooth nhỏ gọn",
  "category": "accessories",
  "created_at": "2026-11-05"
}

PUT /sku-pattern-lab/_doc/6?refresh=wait_for
{
  "sku": "MS-0020",
  "product_name": "Chuột không dây",
  "description": "Chuột quang cho máy tính",
  "category": "accessories",
  "created_at": "2026-11-06"
}
```

Trong lab, `refresh=wait_for` giúp truy vấn thấy dữ liệu sau khi ghi. Khi ingest nhiều document trong production, không nên ép refresh từng document.

Kiểm tra mapping và dữ liệu:

```http
GET /sku-pattern-lab/_mapping
GET /sku-pattern-lab/_count
```

Nếu index chỉ chứa sáu document mẫu và mọi request thành công, count dự kiến là 6.

## 5. Prefix query: tìm term bắt đầu bằng một chuỗi

Prefix query tìm các term có phần đầu bằng giá trị chỉ định:

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "prefix": {
      "sku": {
        "value": "HP-"
      }
    }
  }
}
```

Kết quả dự kiến là document `1`, `2` và `3`. Có thể viết dạng ngắn:

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "prefix": {
      "sku": "HP-"
    }
  }
}
```

### 5.1. Prefix là so khớp đầu term, không phải tìm substring

| Pattern | `HP-0007/XL` có khớp? | Lý do |
| --- | --- | --- |
| `HP-` | Có | Term bắt đầu bằng `HP-` |
| `HP-0007` | Có | Term bắt đầu bằng toàn prefix này |
| `0007` | Không | `0007` không nằm ở đầu term |
| `XL` | Không | `XL` nằm ở cuối term |
| `HP-0007/XL` | Có | Prefix bằng toàn bộ term cũng khớp |

Nếu người dùng nhập một phần ở giữa, `prefix` không đáp ứng. Cần cân nhắc wildcard, n-gram, wildcard field hoặc một trường tìm kiếm riêng; không nên xem prefix query là contains search.

### 5.2. Prefix trên field text và keyword

Prefix query là term-level query. Nó hoạt động trên term đã được lập chỉ mục:

- Trên `keyword`, thường là toàn bộ giá trị sau normalizer (nếu có).
- Trên `text`, nó kiểm tra các token do analyzer tạo ra, không phải toàn bộ câu gốc.

Ví dụ `product_name` được phân tích thành token `tai`, `nghe`, `bluetooth`. Prefix `blu` có thể khớp token `bluetooth`; điều đó không có nghĩa tên sản phẩm bắt đầu bằng `blu`.

Nếu cần autocomplete theo từng từ hoặc theo vị trí trong câu, hãy dùng mô hình search-as-you-type hoặc analyzer phù hợp, thay vì giả định prefix trên text luôn có semantics như prefix của toàn chuỗi.

### 5.3. Case sensitivity và normalizer

Field `sku` không có normalizer, vì vậy `prefix` với `hp-` không mặc định khớp `HP-0007/XL`. Có thể thiết kế một field lowercase riêng hoặc dùng tùy chọn `case_insensitive` trong các phiên bản/query hỗ trợ.

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "prefix": {
      "sku": {
        "value": "hp-",
        "case_insensitive": true
      }
    }
  }
}
```

`case_insensitive` xử lý khác biệt hoa/thường theo semantics của query/phiên bản; nó không tự bỏ dấu tiếng Việt, không chuẩn hóa mọi Unicode và không biến một field định danh thành khóa canonical. Hãy kiểm tra compatibility của phiên bản đang chạy.

## 6. Prefix query và chi phí term expansion

Prefix query cần tìm các term trong dictionary bắt đầu bằng một tiền tố. Một prefix cụ thể có thể thu hẹp phạm vi nhanh hơn prefix rất ngắn:

```text
"HP-0007/"  -> phạm vi term hẹp hơn
"HP-"       -> phạm vi rộng hơn
"H"         -> có thể rất rộng
```

Trong index lớn, prefix `H` có thể khớp rất nhiều term. Chi phí tăng khi:

- Có nhiều SKU hoặc mã cùng prefix.
- Prefix quá ngắn hoặc phổ biến.
- Field có cardinality cao và nhiều term tương tự.
- Query chạy trên nhiều shard.
- Có nhiều segment và tải query đồng thời.
- Kết quả yêu cầu scoring/rewrite hoặc fetch nhiều document.

Không thể kết luận prefix dài luôn nhanh chỉ dựa vào số ký tự: điều quan trọng là **độ chọn lọc thực tế trong term dictionary**.

### 6.1. Prefix query có phải luôn đắt?

Không. Prefix query có thể khá hiệu quả nếu tiền tố đủ chọn lọc và index phù hợp. Nhưng một prefix rất ngắn trên field có hàng triệu term khác nhau có thể tốn kém.

Một số cấu hình/phiên bản cho phép tối ưu prefix bằng `index_prefixes`. Nếu không có tối ưu phù hợp, prefix query có thể bị xem là expensive query khi `search.allow_expensive_queries=false`. Hãy kiểm tra behavior thực tế theo phiên bản và mapping.

## 7. Tối ưu prefix với index_prefixes

Với trường `text` có nhu cầu prefix thường xuyên, mapping parameter `index_prefixes` có thể tạo cấu trúc phụ chứa các tiền tố trong khoảng độ dài cấu hình. Prefix query trong phạm vi được index có thể dùng cấu trúc đó thay vì mở rộng term trên toàn bộ field.

Ví dụ một field mã dùng keyword analyzer để giữ toàn chuỗi thành một term:

```http
PUT /sku-prefix-optimized-lab
{
  "mappings": {
    "properties": {
      "sku_prefix": {
        "type": "text",
        "analyzer": "keyword",
        "index_prefixes": {
          "min_chars": 2,
          "max_chars": 10
        }
      }
    }
  }
}
```

Index document:

```http
PUT /sku-prefix-optimized-lab/_doc/1?refresh=wait_for
{
  "sku_prefix": "HP-0007/XL"
}
```

Query prefix:

```http
POST /sku-prefix-optimized-lab/_search
{
  "query": {
    "prefix": {
      "sku_prefix": {
        "value": "HP-00"
      }
    }
  }
}
```

Vì `sku_prefix` dùng keyword analyzer, chuỗi được xử lý như một term. `index_prefixes` bổ sung dữ liệu phục vụ prefix trong khoảng `min_chars` đến `max_chars`; giá trị cụ thể phải được chọn theo độ dài pattern thường gặp.

### 7.1. Chi phí của index_prefixes

Ưu điểm:

- Prefix query trong phạm vi cấu hình có thể được tối ưu.
- Có thể tránh mở rộng trên toàn bộ term dictionary trong tình huống phù hợp.
- Hữu ích khi autocomplete/prefix là workload thường xuyên.

Đánh đổi:

- Tăng dung lượng index do lưu thêm prefix terms.
- Tăng chi phí ingest và merge.
- Prefix ngắn hơn `min_chars` hoặc dài hơn phạm vi tối ưu có thể không được hưởng lợi như mong đợi.
- Không giải quyết tìm substring ở giữa chuỗi.
- Không biến field text thành exact keyword field có đầy đủ doc values/sort semantics.

Không thêm `index_prefixes` cho mọi field. Chỉ dùng khi workload và benchmark cho thấy prefix query là nhu cầu thực sự.

### 7.2. Khi nào dùng search_as_you_type?

Với tên sản phẩm hoặc tiêu đề cần autocomplete theo các từ, kiểu field `search_as_you_type` tạo các subfield hỗ trợ prefix và thứ tự token, thường được truy vấn bằng `multi_match` kiểu `bool_prefix`.

```http
PUT /product-autocomplete-lab
{
  "mappings": {
    "properties": {
      "name": {
        "type": "search_as_you_type"
      }
    }
  }
}
```

Truy vấn:

```http
POST /product-autocomplete-lab/_search
{
  "query": {
    "multi_match": {
      "query": "tai nghe blu",
      "type": "bool_prefix",
      "fields": [
        "name",
        "name._2gram",
        "name._3gram"
      ]
    }
  }
}
```

Đây là cách khác với prefix query trên một keyword SKU. `search_as_you_type` phù hợp gợi ý văn bản nhiều từ; mã định danh cần giữ nguyên thường cần thiết kế riêng.

## 8. Wildcard query: dùng * và ? để tạo pattern

Wildcard query hỗ trợ hai ký tự đại diện chính:

- `*`: khớp không hoặc nhiều ký tự.
- `?`: khớp đúng một ký tự.

Ví dụ:

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "wildcard": {
      "sku": {
        "value": "HP-00*"
      }
    }
  }
}
```

Query dự kiến khớp `HP-0007/XL` và `HP-0008/XL`. Có thể dùng `?`:

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "wildcard": {
      "sku": {
        "value": "HP-000?/XL"
      }
    }
  }
}
```

Ở đây `?` đại diện đúng một ký tự. Pattern có thể khớp nhiều SKU có một ký tự bất kỳ tại vị trí đó.

### 8.1. Leading wildcard thường tốn kém

So sánh:

```text
"HP-00*"   -> có prefix cố định "HP-00"
"*0007*"   -> không có prefix cố định
"*XL"      -> chỉ biết hậu tố
```

Với `HP-00*`, hệ thống có thể tận dụng phần đầu cố định để giới hạn term cần xét. Với `*0007*`, mọi term đều có khả năng phù hợp vì chuỗi có thể bắt đầu bằng bất kỳ ký tự nào. Điều này có thể buộc query xét một tập term rất rộng.

Vì vậy, **leading wildcard** là một trong những pattern dễ tạo chi phí lớn trên field keyword cardinality cao. Một pattern ngắn như `*a*` có thể đặc biệt rộng.

### 8.2. Wildcard trên field text

Nếu field `description` là text, wildcard query hoạt động trên **các term đã được analyzer tạo ra**, không trực tiếp trên toàn bộ nội dung `_source`.

Ví dụ, wildcard `blu*` có thể khớp token `bluetooth`. Nhưng wildcard `*bluetooth*` không phải cách tổng quát để tìm chuỗi con trong mọi câu gốc, vì dấu câu, tách từ, chữ hoa/thường và analyzer đã tác động trước đó.

Nếu cần pattern trên toàn chuỗi, dùng field keyword phù hợp hoặc kiểu field dành riêng cho pattern search.

### 8.3. Case-insensitive wildcard

Một số phiên bản hỗ trợ tùy chọn `case_insensitive`:

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "wildcard": {
      "sku": {
        "value": "hp-00*",
        "case_insensitive": true
      }
    }
  }
}
```

Tùy chọn này giúp không phân biệt hoa/thường trong phạm vi semantics của query. Nó không thay thế normalizer cho aggregation/sort và không tự giải quyết Unicode folding hoặc quy tắc ngôn ngữ.

### 8.4. Wildcard query có thể bị giới hạn

Wildcard query thường được coi là expensive query. Khi cluster đặt `search.allow_expensive_queries=false`, query có thể bị từ chối. Đây là cơ chế bảo vệ tài nguyên, không phải lỗi cú pháp.

Đừng tắt giới hạn trên toàn cluster chỉ để một màn hình tìm kiếm dùng `*substring*` chạy được. Hãy xem lại mô hình index, pattern, field type và workload trước.

## 9. Field type wildcard cho dữ liệu máy sinh

Với log, URL, đường dẫn, stack trace hoặc mã máy sinh có cardinality cao và nhu cầu tìm pattern linh hoạt, Elasticsearch cung cấp field type `wildcard`.

Kiểu field này được thiết kế cho các truy vấn dạng grep trên chuỗi dài/nhiều giá trị khác nhau. Cơ chế nội bộ dùng cấu trúc n-gram để lọc ứng viên, sau đó xác minh trên giá trị đầy đủ; chi tiết implementation phụ thuộc phiên bản.

Ví dụ mapping:

```http
PUT /application-logs-lab
{
  "mappings": {
    "properties": {
      "service": {
        "type": "keyword"
      },
      "message": {
        "type": "wildcard"
      },
      "timestamp": {
        "type": "date"
      }
    }
  }
}
```

Index một log:

```http
PUT /application-logs-lab/_doc/1?refresh=wait_for
{
  "service": "checkout",
  "message": "Request failed: upstream timeout at /api/v2/orders",
  "timestamp": "2026-11-20T10:30:00Z"
}
```

Tìm chuỗi con:

```http
POST /application-logs-lab/_search
{
  "query": {
    "wildcard": {
      "message": {
        "value": "*upstream timeout*"
      }
    }
  }
}
```

### 9.1. Khi nào wildcard field hữu ích?

- Trường log/message dài, có nhiều giá trị gần như duy nhất.
- Người vận hành cần tìm chuỗi con hoặc pattern trong log.
- Query wildcard/regexp trên keyword thông thường đã trở thành điểm nghẽn.
- Không cần dùng field đó như keyword thông thường để sort/terms aggregation.

### 9.2. Không thay keyword bằng wildcard cho mọi trường

`wildcard` không phải lựa chọn mặc định cho SKU, category, trạng thái hoặc field cần aggregation/sort thông thường. Với exact lookup, `keyword` thường phù hợp hơn. Với full-text, `text` analyzer là công cụ đúng mục đích.

Một index có thể lưu hai field cho cùng một dữ liệu nếu cần:

- `message_text` kiểu `text` để tìm theo từ.
- `message_pattern` kiểu `wildcard` để tìm chuỗi/pattern.

Việc nhân đôi field tăng dung lượng và chi phí ingest; chỉ tạo khi workload thực sự cần hai semantics.

## 10. Regexp query: biểu thức chính quy theo Lucene

Regexp query cho phép mô tả mẫu phức tạp hơn wildcard. Ví dụ tìm SKU có dạng hai chữ cái, dấu gạch nối, bốn chữ số và hậu tố `/XL` hoặc `/L`:

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "regexp": {
      "sku": {
        "value": "[A-Z]{2}-[0-9]{4}/(XL|L)"
      }
    }
  }
}
```

Trong tập dữ liệu mẫu, pattern này khớp ba SKU HP: `HP-0007/XL`, `HP-0008/XL` và `HP-0100/L`. Hai SKU KB không khớp vì thiếu hậu tố `/XL` hoặc `/L`.

### 10.1. Regexp của Lucene không phải PCRE

Elasticsearch dùng cú pháp regexp dựa trên **Lucene automaton**, không phải toàn bộ cú pháp PCRE, JavaScript hay Java Pattern.

Một số toán tử thường gặp:

| Ký hiệu | Ý nghĩa khái quát trong cú pháp Lucene regexp |
| --- | --- |
| `.` | Một ký tự bất kỳ |
| `?` | 0 hoặc 1 lần lặp của biểu thức trước |
| `*` | 0 hoặc nhiều lần lặp |
| `+` | 1 hoặc nhiều lần lặp |
| `{n}` | Lặp đúng n lần |
| `{n,m}` | Lặp từ n đến m lần |
| `[abc]` | Một ký tự thuộc tập |
| `[0-9]` | Một chữ số |
| `(a|b)` | Một trong các nhánh |
| `~` | Phép bù theo cú pháp automaton |
| `&` | Phép giao theo cú pháp automaton |

Bảng trên là những toán tử cơ bản; cú pháp đầy đủ có các quy tắc riêng. Không mặc định regexp Lucene hỗ trợ lookahead, lookbehind, backreference hoặc mọi extension của PCRE.

### 10.2. Regexp khớp toàn bộ term

Regexp query được đánh giá trên **toàn bộ term**, không tự động tìm một đoạn con ở bất kỳ vị trí nào.

- `HP-[0-9]{4}/XL` mô tả toàn term theo cấu trúc này.
- `.*HP.*` cho phép ký tự trước và sau HP, nên có thể tìm chuỗi chứa HP.
- `HP.*` tìm term bắt đầu bằng HP.

Điều này quan trọng khi chuyển biểu thức từ ngôn ngữ khác sang Lucene. Nếu bạn viết regex theo thói quen “tìm substring”, cần kiểm tra lại cách pattern bao phủ toàn term.

### 10.3. Ví dụ pattern khác

Mã có tiền tố `ORD:` và phần số:

```http
POST /orders/_search
{
  "query": {
    "regexp": {
      "order_code": {
        "value": "ORD:[0-9]{6}"
      }
    }
  }
}
```

Mã có một trong hai hậu tố:

```http
POST /products/_search
{
  "query": {
    "regexp": {
      "sku": {
        "value": "HP-[0-9]{4}/(XL|L)"
      }
    }
  }
}
```

Các ví dụ giả định field được mapping keyword và term có định dạng như biểu thức. Nếu field có analyzer hoặc normalizer, biểu diễn term có thể khác input; hãy kiểm tra mapping và Analyze API.

### 10.4. Regexp có thể rất đắt

Regexp pattern được chuyển thành automaton để tìm các term phù hợp. Pattern càng phức tạp hoặc càng rộng, việc xác định tập term có thể càng tốn CPU và bộ nhớ.

```text
.*       -> có thể khớp gần như mọi term
.*abc.*  -> không có prefix cố định, phạm vi rộng
HP-.*    -> có prefix cố định, thường chọn lọc hơn
HP-[0-9]{4}/XL -> mẫu cụ thể hơn
```

Không phải cứ regexp dài là đắt hoặc regexp ngắn là rẻ. Cần xét **ngôn ngữ mà pattern mô tả** và cardinality của field.

### 10.5. Giới hạn độ phức tạp automaton

Regexp query có tham số `max_determinized_states` để giới hạn số trạng thái automaton sau khi determinize. Giới hạn này bảo vệ khỏi biểu thức có độ phức tạp quá lớn; tăng giá trị chỉ để query chạy không phải biện pháp tối ưu mặc định.

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "regexp": {
      "sku": {
        "value": "HP-[0-9]{4}/(XL|L)",
        "max_determinized_states": 10000
      }
    }
  }
}
```

Giá trị ở ví dụ minh họa một giới hạn thường gặp; hãy kiểm tra mặc định và giới hạn được hỗ trợ ở phiên bản cụ thể. Nếu biểu thức vượt ngưỡng, hãy đơn giản hóa pattern hoặc thay đổi mô hình tìm kiếm trước khi nâng ngưỡng.

## 11. Query rewrite: một pattern trở thành query nội bộ như thế nào?

Prefix, wildcard và regexp là các multi-term query. Sau khi xác định term phù hợp, query được **rewrite** thành biểu diễn thực thi nội bộ.

Một số rewrite strategy thường gặp:

| Strategy | Ý tưởng |
| --- | --- |
| `constant_score` | Tập document khớp nhận điểm cố định, không tính score riêng cho từng term mở rộng |
| `scoring_boolean` | Chuyển các term thành Boolean query có scoring |
| `constant_score_blended` | Kết hợp đặc điểm constant score với xử lý thống kê term theo cách phù hợp |
| `top_terms_N` | Chỉ chọn một số term hàng đầu theo quy tắc rewrite được hỗ trợ |
| `top_terms_boost_N` | Dùng một số term hàng đầu và boost tương ứng |

Tên và khả năng của rewrite mode phụ thuộc query type và phiên bản. Không phải mọi strategy đều phù hợp cho mọi trường hợp.

Ví dụ dùng constant score:

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "constant_score": {
      "filter": {
        "prefix": {
          "sku": "HP-"
        }
      },
      "boost": 1.0
    }
  }
}
```

`constant_score` hữu ích khi pattern chỉ dùng làm điều kiện lọc và không cần từng term đóng góp relevance khác nhau. Tuy nhiên, wrapper này **không làm biến mất chi phí tìm tập term**; nó thay đổi cách tính điểm của document khớp.

### 11.1. Vì sao scoring có thể không cần thiết?

Khi người dùng nhập SKU prefix, mục tiêu thường là tìm các mã bắt đầu bằng chuỗi đó. Nếu ba SKU cùng khớp thì không có lý do rõ ràng để term mở rộng nào đó được điểm cao hơn chỉ vì cách Lucene tính thống kê term.

Có thể đặt query trong filter context hoặc dùng constant score. Nếu cần sắp xếp kết quả theo ngày, mức giá hoặc SKU, dùng `sort` rõ ràng.

### 11.2. Top terms rewrite có thể làm thay đổi kết quả

Một số top-terms rewrite chỉ giữ số lượng term giới hạn. Điều này có thể hữu ích trong một số query scoring nhưng có thể **không bao phủ tất cả term khớp**. Nếu yêu cầu nghiệp vụ là trả mọi SKU bắt đầu bằng prefix, không chọn rewrite giới hạn term mà không hiểu tác động.

Không nên đổi rewrite mode để “làm query nhanh hơn” trước khi xác nhận kết quả có còn đầy đủ và đúng semantics.

## 12. search.allow_expensive_queries và bảo vệ cluster

Elasticsearch có thiết lập `search.allow_expensive_queries` để chặn một số truy vấn có khả năng tiêu tốn tài nguyên lớn. Khi đặt `false`, một số query như wildcard, regexp hoặc prefix không có tối ưu thích hợp có thể bị từ chối.

Xem cluster settings:

```http
GET /_cluster/settings?include_defaults=true&flat_settings=true
```

Nếu được phép quản trị và cần thay đổi trong lab, có thể cấu hình tạm thời:

```http
PUT /_cluster/settings
{
  "transient": {
    "search.allow_expensive_queries": false
  }
}
```

Chỉ thực hiện trong môi trường thử nghiệm có quyền quản trị. Trong production, việc bật/tắt là quyết định cấp cluster và có thể ảnh hưởng các ứng dụng khác.

### 12.1. Khi nào prefix vẫn có thể chạy?

Prefix query có thể được tối ưu bằng `index_prefixes`. Trong những trường hợp mapping hỗ trợ tối ưu này, prefix query có thể thực thi ngay cả khi expensive queries bị hạn chế. Hành vi cụ thể cần đối chiếu phiên bản và phạm vi prefix được index.

### 12.2. Wildcard/regexp bị từ chối có phải lỗi mapping?

Không nhất thiết. Có thể mapping đúng nhưng cluster đang chặn expensive queries. Hãy kiểm tra error response, cluster setting và loại field trước khi sửa mapping.

Không khuyến khích bật `search.allow_expensive_queries=true` toàn cục chỉ để giải quyết một endpoint. Có thể thay pattern, tối ưu field hoặc dùng một cấu trúc tìm kiếm khác.

## 13. Phân biệt các giải pháp tối ưu prefix và pattern search

| Cơ chế | Phù hợp với | Đánh đổi |
| --- | --- | --- |
| `index_prefixes` | Prefix query thường xuyên trên text field | Tăng index size và ingest cost; giới hạn khoảng độ dài prefix |
| `search_as_you_type` | Autocomplete văn bản nhiều từ | Tạo nhiều subfield/term; cần query đúng kiểu bool_prefix |
| Edge n-gram analyzer | Autocomplete/prefix tùy chỉnh | Tăng số token và dung lượng index, cần analyzer search tương ứng |
| `wildcard` field type | Pattern/substring search trên log hoặc chuỗi máy sinh | Không thay keyword/text cho mọi use case; chi phí lưu trữ/index riêng |
| Keyword + prefix query | Mã định danh bắt đầu bằng chuỗi | Hiệu quả khi prefix đủ chọn lọc; phụ thuộc cardinality |
| Keyword + wildcard/regexp | Pattern linh hoạt trên toàn term | Có thể mở rộng nhiều term và tốn CPU |
| Field tìm kiếm phụ đã chuẩn hóa | Tìm kiếm theo quy tắc canonical | Tăng mapping/storage; cần bảo toàn semantics nguồn |

### 13.1. Edge n-gram: đánh đổi từ lúc index để query nhanh hơn

Edge n-gram tạo các tiền tố của token ngay khi lập chỉ mục. Ví dụ với token `bluetooth`, min gram 2 và max gram 5 có thể tạo các prefix `bl`, `blu`, `blue`, `bluet` và các prefix hợp lệ khác.

Cơ chế này có thể giúp autocomplete nhưng làm tăng số term được lập chỉ mục. Cần cấu hình analyzer index và search riêng để không khiến truy vấn thường xuyên bị phân tích thành các n-gram ngoài ý muốn.

Không dùng n-gram cho mọi field chỉ vì nó làm autocomplete dễ hơn; chi phí lưu trữ và merge có thể lớn.

### 13.2. Tìm substring bằng n-gram khác prefix

Prefix quan tâm **đầu chuỗi**. N-gram có thể tạo các đoạn ký tự ở nhiều vị trí, phù hợp contains search. Tuy nhiên, substring search thường có chi phí index cao và cần kiểm soát độ dài tối thiểu để tránh quá nhiều match.

Nếu người dùng cần tìm `0007` ở giữa SKU, hãy xác định đây có phải nhu cầu thường xuyên hay chỉ là công cụ hỗ trợ hiếm dùng. Một query wildcard leading `*` không nên trở thành mặc định cho mọi request.

## 14. Chọn query theo loại dữ liệu

| Dữ liệu | Yêu cầu | Gợi ý |
| --- | --- | --- |
| SKU đầy đủ | Tra cứu đúng mã | `keyword` + `term` |
| SKU mới nhập vài ký tự đầu | Gợi ý theo tiền tố | `keyword` + `prefix`; cân nhắc index_prefixes/search field |
| SKU có đoạn giữa cần tìm | Contains search | Field wildcard hoặc n-gram sau benchmark |
| Email đầy đủ | Exact lookup | `keyword` + `term`, chính sách case rõ ràng |
| Tên sản phẩm | Tìm theo từ | `text` + analyzer + `match` |
| Tiêu đề autocomplete | Gợi ý nhiều từ | `search_as_you_type` + bool_prefix |
| Log dài | Tìm substring/pattern | `wildcard` field hoặc thiết kế log search |
| Mã theo quy tắc cố định | Pattern kiểm tra hình dạng | `regexp` khi cần; validation đầu vào vẫn nên làm ở ứng dụng |
| Ngày/số | Khoảng giá trị | Kiểu date/number + `range` |

Regexp trong Elasticsearch là công cụ truy vấn term, **không phải công cụ validation duy nhất**. Nếu cần từ chối SKU sai định dạng lúc ghi, validate bằng ứng dụng hoặc pipeline; không đợi đến khi query mới phát hiện.

## 15. Đo chi phí bằng Profile API

Profile API cung cấp chi tiết quá trình thực thi query trên shard. Có thể dùng để quan sát prefix/wildcard/regexp trong môi trường lab.

Profile prefix:

```http
POST /sku-pattern-lab/_search
{
  "profile": true,
  "query": {
    "prefix": {
      "sku": {
        "value": "HP-"
      }
    }
  }
}
```

Profile wildcard:

```http
POST /sku-pattern-lab/_search
{
  "profile": true,
  "query": {
    "wildcard": {
      "sku": {
        "value": "*0007*"
      }
    }
  }
}
```

Profile regexp:

```http
POST /sku-pattern-lab/_search
{
  "profile": true,
  "query": {
    "regexp": {
      "sku": {
        "value": "HP-[0-9]{4}/(XL|L)"
      }
    }
  }
}
```

### 15.1. Profile không phải latency end-to-end

Profile tập trung vào query execution ở shard. Nó không đo trọn network, client queue, serialization, mọi tác vụ fetch hoặc thời gian người dùng nhìn thấy. Profile cũng tạo overhead, vì vậy chỉ bật khi chẩn đoán có mục tiêu.

Nên kết hợp:

- Client latency p50/p95/p99.
- Elasticsearch `took`.
- Số shard và số segment tham gia.
- CPU, heap, GC và search thread pool.
- Query profile breakdown.
- Tỷ lệ timeout/rejection.
- Tập term thực tế và số document khớp.

### 15.2. Xem node stats và thread pool

```http
GET /_nodes/stats/indices/search,thread_pool,jvm,fs?pretty
GET /_cat/nodes?v&h=name,cpu,heap.percent,ram.percent
GET /_cat/thread_pool/search?v
```

Các API giúp nhận diện node bận, search queue/rejection và áp lực bộ nhớ. Tên metric và cấu trúc chi tiết có thể khác theo phiên bản. Dùng chênh lệch các bộ đếm theo thời gian thay vì chỉ nhìn một giá trị tích lũy.

## 16. Benchmark pattern query có kiểm soát

Một benchmark hữu ích cần so sánh các pattern trên cùng tập dữ liệu và cùng cấu hình:

| Nhóm thử | Query | Câu hỏi |
| --- | --- | --- |
| Exact baseline | `term: HP-0007/XL` | Mức nền của exact lookup |
| Prefix dài | `prefix: HP-0007` | Tiền tố chọn lọc ảnh hưởng thế nào? |
| Prefix ngắn | `prefix: H` | Tập term mở rộng lớn hơn ra sao? |
| Wildcard có prefix | `HP-00*` | Prefix cố định giúp giới hạn phạm vi thế nào? |
| Leading wildcard | `*0007*` | Chi phí khi không có prefix cố định? |
| Regexp cụ thể | `HP-[0-9]{4}/XL` | Automaton cụ thể có phù hợp không? |
| Regexp rộng | `.*` | Vì sao mẫu quá rộng cần tránh? |

### 16.1. Dữ liệu benchmark phải đại diện

Sáu document lab chỉ dùng kiểm tra tính đúng đắn. Để benchmark, cần tạo dữ liệu lớn hơn và phản ánh:

- Cardinality thực tế của field.
- Tỷ lệ prefix phổ biến và hiếm.
- Độ dài chuỗi.
- Số shard/segment và số node.
- Tỷ lệ đọc/ghi, refresh và merge.
- Tải đồng thời và kích thước response.

Không đưa số mili giây giả định vào kết luận. Hãy ghi kết quả đo thật, số lần lặp, warm/cold state, cấu hình và phiên bản.

### 16.2. Đo phân vị thay vì một lần chạy

Một quy trình gợi ý:

1. Chạy warm-up để ổn định JIT/cache nếu mục tiêu là steady state.
2. Gửi cùng số lượng request cho từng query.
3. Thu thập latency client và `took` cho từng lần.
4. Tính p50, p95, p99 và throughput.
5. Theo dõi CPU, heap/GC, queue, timeout và rejection.
6. Lặp lại khi tải ingest hoặc merge đang chạy nếu production có workload đồng thời.
7. So sánh độ chính xác và completeness của kết quả, không chỉ tốc độ.

Đừng cố xóa OS cache trên host dùng chung để tạo cold benchmark; thao tác đó ảnh hưởng tiến trình khác và có thể làm kết quả không đại diện.

## 17. Các sai lầm thường gặp và cách xử lý

| Sai lầm | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| Dùng wildcard `*term*` cho mọi lần tìm | Có thể xét tập term rất rộng | Xác định prefix/substring thật sự cần thiết |
| Dùng regexp vì nghĩ biểu thức càng linh hoạt càng tốt | Automaton phức tạp và term expansion lớn | Dùng pattern đơn giản nhất đáp ứng nghiệp vụ |
| Dùng prefix trên field text rồi nghĩ đó là prefix của toàn câu | Query chạy trên token, không phải source string | Dùng keyword hoặc search_as_you_type đúng mục tiêu |
| Dùng `term` cho tên sản phẩm cần full-text | Bỏ lỡ token/analyzer semantics | Dùng match trên text |
| Bật expensive queries toàn cluster để chữa một màn hình | Tăng rủi ro tài nguyên cho mọi ứng dụng | Tối ưu mapping/query và phạm vi quyền |
| Nâng max_determinized_states tùy tiện | Cho phép pattern tốn tài nguyên hơn | Đơn giản hóa regexp và benchmark |
| Dùng wildcard field cho mọi keyword | Tăng chi phí index và có thể mất tính năng mong muốn | Giữ keyword cho exact/sort/aggregation |
| Thêm index_prefixes vào mọi field | Tăng dung lượng và ingest cost | Chỉ tối ưu field có prefix workload rõ |
| Dùng n-gram nhưng không tách analyzer index/search | Query semantics sai, match quá rộng | Thiết kế analyzer riêng và test _analyze |
| Chỉ nhìn hits.total để đánh giá query | Bỏ qua số term phải xét và latency | Dùng profile và metrics |
| Dùng regex PCRE trực tiếp trong regexp query | Cú pháp không được hỗ trợ hoặc khác nghĩa | Chuyển sang Lucene regexp syntax |
| Dùng pattern search làm validation dữ liệu | Dữ liệu sai vẫn được ingest | Validate lúc ingest ở ứng dụng/pipeline |
| Không giới hạn input pattern | User tạo query rất rộng hoặc phức tạp | Giới hạn độ dài, ký tự, field và timeout |

### 17.1. Thiết kế API tìm kiếm an toàn

Nếu ứng dụng cung cấp endpoint tìm kiếm SKU:

- Tách chế độ exact, prefix và contains thành các lựa chọn rõ ràng.
- Giới hạn độ dài tiền tố tối thiểu theo dữ liệu và yêu cầu thực tế.
- Giới hạn wildcard/regexp hoặc chỉ cung cấp cho vai trò được phép.
- Không cho client tự chọn tùy ý field hoặc index.
- Dùng builder/serializer để tạo Query DSL, không nối query string.
- Đặt timeout, giới hạn page size và giám sát rejection.
- Tránh trả dữ liệu nhạy cảm trong response/log.

Một API có thể yêu cầu ít nhất một số ký tự trước khi chạy prefix để tránh pattern quá rộng; ngưỡng cụ thể phải được xác định từ phân bố dữ liệu và benchmark.

## 18. Tích hợp Java và Spring Data Elasticsearch

Ứng dụng Java có thể tạo query bằng Elasticsearch Java API Client hoặc Spring Data Elasticsearch. Điều quan trọng là phân biệt rõ exact, prefix, wildcard và regexp trong tầng service.

Mã giả:

```java
// Pseudocode: builder/API cụ thể phụ thuộc phiên bản client.
Query exactSku(String sku) {
    return termQuery("sku", sku);
}

Query skuPrefix(String prefix) {
    return prefixQuery("sku", prefix);
}

Query skuPattern(String pattern) {
    return wildcardQuery("sku", pattern);
}

Query skuFormat(String luceneRegexp) {
    return regexpQuery("sku", luceneRegexp);
}
```

Đây là mã giả thể hiện ý tưởng, không phải các hàm SDK có sẵn. Khi triển khai:

- Dùng đúng builder/query variant trong phiên bản client.
- Giới hạn đầu vào, độ dài và quyền dùng pattern query.
- Kiểm tra mapping field là keyword/wildcard/text phù hợp.
- Không chuyển regex JavaScript/Java sang Lucene regexp mà không kiểm tra cú pháp.
- Đọc lỗi từ cluster, đặc biệt khi expensive query bị chặn.
- Đo latency và kết quả trên index có kích thước đại diện.

Trong Spring Data Elasticsearch, các kiểu Query có thể được xây bằng Criteria/NativeQuery tùy phiên bản. Nếu Criteria API không biểu đạt đầy đủ regexp hoặc tùy chọn rewrite cần dùng, có thể dùng native query/builder phù hợp. Không để controller tự ghép JSON string; tạo query ở service/repository có validation và kiểm thử.

## 19. Bài lab tổng hợp

Lab sử dụng index `sku-pattern-lab` ở mục 4. Đầu tiên xác nhận:

```http
GET /sku-pattern-lab/_count
GET /sku-pattern-lab/_mapping
```

### Bài A — Exact baseline

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "term": {
      "sku": "HP-0007/XL"
    }
  }
}
```

Kỳ vọng document `1`. Đây là mốc so sánh exact lookup.

### Bài B — Prefix dài và ngắn

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "prefix": {
      "sku": "HP-00"
    }
  }
}
```

Sau đó đổi prefix thành `H`. So sánh số hit và profile trên tập dữ liệu lớn hơn nếu muốn đánh giá hiệu năng. Với lab nhỏ, không kết luận về latency production.

### Bài C — Wildcard có prefix và leading wildcard

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "wildcard": {
      "sku": "HP-00*"
    }
  }
}

POST /sku-pattern-lab/_search
{
  "query": {
    "wildcard": {
      "sku": "*0007*"
    }
  }
}
```

Hai query có thể trả tập kết quả khác nhau. Giải thích tại sao query thứ hai khó tận dụng prefix cố định.

### Bài D — Regexp theo định dạng

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "regexp": {
      "sku": {
        "value": "HP-[0-9]{4}/(XL|L)"
      }
    }
  }
}
```

Kỳ vọng ba SKU HP trong dữ liệu mẫu. Thử pattern `.*` trong lab và giải thích vì sao không nên dùng trong endpoint công khai.

### Bài E — Kiểm tra expensive query guard

Trong môi trường lab có quyền quản trị, xem cluster setting:

```http
GET /_cluster/settings?include_defaults=true&flat_settings=true
```

Nếu thử đặt `search.allow_expensive_queries=false`, ghi nhận query nào được chấp nhận hoặc từ chối trong phiên bản/mapping hiện tại. Khôi phục setting theo cấu hình ban đầu sau khi thử nghiệm; không thay đổi cluster dùng chung nếu chưa được phép.

### Bài F — So sánh giải pháp tối ưu

Tạo một field text có `index_prefixes` và so sánh prefix query trước/sau. Nếu có nhu cầu autocomplete tên sản phẩm, tạo index lab `search_as_you_type` và dùng `bool_prefix`. Với log dài, thử field type `wildcard`. Đo dung lượng index và throughput ingest, không chỉ latency query.

### Bài G — Ghi lại bằng chứng

| Query | Số hit | Client p50/p95 | Server took | CPU/heap | Kết luận |
| --- | ---: | --- | --- | --- | --- |
| term exact | … | … | … | … | … |
| prefix dài | … | … | … | … | … |
| prefix ngắn | … | … | … | … | … |
| wildcard có prefix | … | … | … | … | … |
| leading wildcard | … | … | … | … | … |
| regexp cụ thể | … | … | … | … | … |

Điền số đo thực tế từ cluster. Ghi kèm số document, số shard, phiên bản Elasticsearch, mapping và trạng thái cache để người khác có thể lặp lại.

## 20. Câu hỏi tự kiểm tra

1. `prefix` khác `term` ở số lượng term có thể khớp như thế nào?
2. Vì sao prefix query trên text field làm việc với token chứ không phải toàn bộ `_source`?
3. Pattern `HP-00*` có ưu điểm gì so với `*0007*`?
4. Hai ký tự đại diện `*` và `?` trong wildcard có ý nghĩa gì?
5. Vì sao wildcard leading thường tốn kém?
6. Regexp query của Elasticsearch dùng cú pháp PCRE hay Lucene automaton?
7. Regexp query khớp substring hay toàn bộ term?
8. `max_determinized_states` giới hạn điều gì?
9. Query rewrite có thể ảnh hưởng scoring và completeness ra sao?
10. `constant_score` có làm biến mất chi phí term expansion không?
11. `search.allow_expensive_queries=false` bảo vệ cluster như thế nào?
12. `index_prefixes` tăng tốc prefix bằng cách nào và đánh đổi điều gì?
13. Khi nào `search_as_you_type` phù hợp hơn prefix query trên keyword?
14. Field type `wildcard` phù hợp với loại dữ liệu nào?
15. Vì sao không dùng wildcard field cho mọi SKU/category?
16. Profile API đo được phần nào và không đo được phần nào?
17. Cần benchmark những query nào trước khi cho phép contains search trên production?

**Ghi nhớ:** Prefix, Wildcard và Regexp đều là công cụ tìm theo mẫu trên các term đã lập chỉ mục. Prefix phù hợp khi biết phần đầu, wildcard cho mẫu `*`/`?`, regexp mô tả quy tắc phức tạp theo cú pháp Lucene. Chi phí phụ thuộc tập term có thể mở rộng, cardinality, shard/segment và rewrite; pattern ngắn hoặc leading wildcard thường rủi ro hơn. Hãy ưu tiên exact query khi có đủ giá trị, tối ưu prefix bằng cấu trúc phù hợp, dành wildcard/regexp cho nhu cầu có kiểm soát và đo trên dữ liệu đại diện trước khi đưa vào production.

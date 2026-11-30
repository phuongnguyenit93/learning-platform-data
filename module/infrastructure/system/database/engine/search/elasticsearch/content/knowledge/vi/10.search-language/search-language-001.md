# Thách thức của tiếng Việt: dấu, tách từ và từ ghép trong Elasticsearch

Tìm kiếm tiếng Việt có những khó khăn riêng vì chữ viết dùng nhiều dấu thanh và dấu nguyên âm, khoảng trắng thường phân cách **âm tiết** chứ không nhất thiết phân cách **từ**, và nhiều khái niệm được biểu đạt bằng cụm nhiều âm tiết như “học sinh”, “điện thoại”, “công nghệ thông tin”, “bảo hiểm xã hội”. Một công cụ tìm kiếm đơn giản có thể tìm thiếu kết quả khi người dùng bỏ dấu, hoặc trả nhầm kết quả khi cắt câu thành các âm tiết không liên quan.

Trong chương **Ngôn ngữ tìm kiếm** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, bài này đặt nền tảng để thiết kế mapping, analyzer, Query DSL, relevance scoring và đánh giá chất lượng tìm kiếm. Các ví dụ cũng liên hệ đến aggregation, tối ưu truy vấn, quản trị index, Java/Spring Data Elasticsearch và cách triển khai một hệ thống tìm kiếm bài học hoặc sản phẩm có dữ liệu tiếng Việt.

Mục tiêu sau bài học:

1. Nhận diện ba khó khăn chính: **dấu và Unicode**, **ranh giới âm tiết/từ**, **từ ghép và nhập nhằng ngữ nghĩa**.
2. Hiểu luồng `char_filter → tokenizer → token_filter` trong Elasticsearch và biết dùng `_analyze` để kiểm chứng token.
3. Thiết kế **multi-field** vừa giữ dấu để tăng precision, vừa bỏ dấu để tăng recall, mà không phá dữ liệu gốc.
4. Phân biệt `match`, `match_phrase`, `operator: and`, `multi_match` và giới hạn của từng cách khi truy vấn tiếng Việt.
5. Biết khi nào cần bộ tách từ chuyên biệt, xử lý từ đồng nghĩa nhiều âm tiết và đánh giá kết quả trên tập câu hỏi thực tế.
6. Thực hành index/search qua REST API, sau đó tích hợp ý tưởng vào Java/Spring Boot.

> **Phạm vi:** Lab dùng các thành phần analysis sẵn có trong Elasticsearch 8.19/9.x. Ví dụ không cần cài plugin, vì vậy có thể chạy trên môi trường hỗ trợ các built-in analyzers. Phần nâng cao mô tả ICU và bộ tách từ tiếng Việt nhưng không giả định chúng luôn có sẵn trên mọi cluster, đặc biệt Elastic Cloud Serverless.

## 1. Ba lớp khó khăn của ngôn ngữ tiếng Việt

### 1.1. Dấu thay đổi cách viết và đôi khi thay đổi nghĩa

Tiếng Việt dùng dấu thanh (`sắc`, `huyền`, `hỏi`, `ngã`, `nặng`) và dấu/kiểu nguyên âm như `ă`, `â`, `ê`, `ô`, `ơ`, `ư`. Chữ `đ` là một chữ riêng trong bảng chữ cái, không chỉ là một dấu thanh gắn vào `d`.

| Có dấu | Thường được gõ không dấu | Điều bị mất khi bỏ dấu |
|---|---|---|
| `điện thoại` | `dien thoai` | Sự phân biệt `đ`/`d` và dấu trên nguyên âm |
| `học sinh` | `hoc sinh` | Các dấu trên `ọ` và `i`/âm tiết liên quan |
| `bán`, `bàn`, `bạn`, `ban` | `ban` | Bốn biểu thức có thể mang nghĩa khác nhau |
| `má`, `mà`, `mả`, `mã`, `mạ`, `ma` | `ma` | Nhiều cách viết/ý nghĩa hội tụ vào một chuỗi |
| `bảo hiểm xã hội` | `bao hiem xa hoi` | Từ/cụm chuyên ngành mất toàn bộ dấu |

Trong tìm kiếm, **bỏ dấu giúp recall** khi người dùng gõ `dien thoai` nhưng dữ liệu ghi `điện thoại`. Tuy nhiên, nếu chỉ lập chỉ mục bản bỏ dấu, hệ thống mất thông tin dùng để ưu tiên kết quả đúng. Ví dụ query `bán` có thể khớp cả `bàn` hay `ban`.

**Nguyên tắc:** lưu nguyên văn có dấu; nếu cần tìm không dấu, tạo một **phiên bản phân tích thứ hai** cho tìm kiếm, sau đó điều chỉnh relevance để khớp có dấu được ưu tiên khi phù hợp. Không xóa dấu trong `_source` và không coi dạng bỏ dấu là văn bản chuẩn duy nhất.

### 1.2. Khoảng trắng thường phân cách âm tiết, không phải từ

Trong nhiều ngôn ngữ, khoảng trắng thường gần tương ứng với ranh giới từ. Với tiếng Việt, một đơn vị từ có thể gồm nhiều âm tiết được viết cách nhau bởi khoảng trắng:

- `học sinh`: hai âm tiết nhưng thường biểu đạt một đơn vị từ/ngữ nghĩa;
- `công nghệ`, `thông tin`, `điện thoại`, `phần mềm`;
- `trí tuệ nhân tạo`, `bảo hiểm xã hội`.

Tokenizer chung của Elasticsearch, như `standard`, dựa trên Unicode word boundaries (UAX #29). Với ví dụ thông thường, nó tách:

```text
"công nghệ thông tin" → ["công", "nghệ", "thông", "tin"]
"học sinh"           → ["học", "sinh"]
"sinh học"           → ["sinh", "học"]
```

Đây là **tách token theo ký tự/quy tắc chung**, chưa phải **tách từ tiếng Việt theo ngữ cảnh**. Khi thông tin “học_sinh” hay “sinh_học” là một từ ghép, tokenizer tổng quát không tự gắn nhãn từ ghép. Nếu chỉ kiểm tra có cả token `học` và `sinh`, câu `sinh học` có thể khớp query `học sinh` dù nghĩa khác.

### 1.3. Từ ghép và nhập nhằng ngữ nghĩa

Một âm tiết có thể tham gia nhiều từ/cụm với nghĩa khác nhau:

| Chuỗi | Cách hiểu có thể gặp | Rủi ro trong tìm kiếm |
|---|---|---|
| `học sinh` / `sinh học` | Người học / môn học | Cùng hai token ở thứ tự ngược |
| `bàn học` / `bàn là` | Bàn dùng để học / thiết bị ủi quần áo | `bàn` xuất hiện ở nhiều ngữ cảnh |
| `phần mềm` / `phần cứng` | Hai loại sản phẩm công nghệ | Query chỉ chứa `phần` kém chọn lọc |
| `công nghệ thông tin` | Một ngành/lĩnh vực | Query cần quan tâm cụm từ, không chỉ các âm tiết lẻ |
| `AI` / `trí tuệ nhân tạo` | Viết tắt / cách viết đầy đủ | Cần xử lý từ đồng nghĩa nhiều token |
| `điện thoại` / `smartphone` | Cách diễn đạt tiếng Việt / từ vay mượn | Không thể giải quyết chỉ bằng bỏ dấu |

Vấn đề có hai tầng: **khớp ký tự/token** và **hiểu ý nghĩa**. Analyzer, synonyms và phrase query giúp điều khiển tầng token; chúng không tự tạo ra khả năng hiểu đầy đủ ngữ cảnh như một mô hình ngữ nghĩa. Với bài toán tìm kiếm semantic, có thể kết hợp vector search và lexical search, nhưng vẫn cần dữ liệu/benchmark phù hợp.

## 2. Pipeline phân tích văn bản của Elasticsearch

Với field `text`, Elasticsearch có thể áp dụng analysis lúc **index time** và **search time**:

```text
Giá trị document / Query string
               |
          Character filters
     (thay thế hoặc chuẩn hóa ký tự)
               |
            Tokenizer
       (xác định ranh giới token)
               |
           Token filters
  (lowercase, folding, synonyms, ...)
               |
       Token stream + positions
               |
    Inverted index / Search query
```

| Thành phần | Ví dụ | Chức năng và giới hạn |
|---|---|---|
| **Character filter** | `mapping` thay `đ` → `d` | Biến đổi chuỗi trước khi tokenizer hoạt động |
| **Tokenizer** | `standard`, `whitespace`, `icu_tokenizer` nếu có plugin | Chia chuỗi thành token; tokenizer chung không mặc định phân đoạn từ ghép tiếng Việt |
| **Token filter** | `lowercase`, `asciifolding`, `synonym_graph` | Đổi dạng token hoặc mở rộng token graph |
| **Analyzer** | `vi_exact`, `vi_folded` tự khai báo | Kết hợp các thành phần thành pipeline |
| **`search_analyzer`** | Analyzer khác cho query | Phải tương thích với token đã index; khác biệt thường dùng cho search-time synonyms/autocomplete |

Ví dụ, chuỗi `"Điện thoại cho học sinh"` có thể được phân tích theo hai hướng:

```text
Giữ dấu (vi_exact):
  ["điện", "thoại", "cho", "học", "sinh"]

Bỏ dấu (vi_folded):
  ["dien", "thoai", "cho", "hoc", "sinh"]
```

Đây là các token dự kiến theo analyzer sẽ định nghĩa trong lab; cần xác nhận bằng `_analyze` trên bản server thật. Đáng chú ý, **cả hai hướng vẫn tách `điện thoại` thành hai token**, chưa giải quyết ranh giới từ ghép.

### 2.1. Index analyzer phải tương thích với search analyzer

Nếu lúc index, field chỉ lưu token `điện` nhưng lúc search lại chuyển query thành `dien`, hai token **không khớp**. Việc chỉ thêm `search_analyzer: vi_folded` cho một field vốn index có dấu **không đủ** để tìm không dấu.

Giải pháp phổ biến là **multi-field**: cùng một chuỗi `title` được index theo hai analyzer khác nhau:

```text
_source.title = "Điện thoại thông minh"
        |
        +-- title           text / giữ dấu
        |     ["điện", "thoại", "thông", "minh"]
        |
        +-- title.folded    text / bỏ dấu
        |     ["dien", "thoai", "thong", "minh"]
        |
        +-- title.raw       keyword / nguyên chuỗi
              "Điện thoại thông minh"
```

Khi search, mỗi subfield tự phân tích query tương ứng. `multi_match` có thể kết hợp kết quả, tăng trọng số của field giữ dấu. `title.raw` dành cho lọc exact, sort/aggregation khi thích hợp; nó **không thay thế** field `text` trong full-text search.

## 3. Dấu, Unicode normalization và các biến thể cách viết

### 3.1. NFC và NFD: giống khi nhìn, khác ở chuỗi ký tự

Unicode có thể biểu diễn một chữ có dấu bằng ký tự dựng sẵn (**NFC**) hoặc ký tự cơ sở cộng dấu tổ hợp (**NFD**). Ví dụ chữ `à` có thể là một code point hoặc `a` + combining grave accent. Hai chuỗi có thể nhìn giống nhưng byte/code point khác nhau.

Một số đầu vào dùng các biến thể đặt dấu kiểu chính tả, ví dụ `hòa` và `hoà`; **Unicode NFC không tự đồng nhất mọi biến thể vị trí dấu mang cùng cách đọc**. Với từ/cụm đặc thù, cần quy tắc chuẩn hóa ngôn ngữ hoặc synonym riêng.

Quy trình phù hợp:

1. Chuẩn hóa input Unicode ở **biên dữ liệu** (thường là NFC), nhất quán cho document và query.
2. Giữ bản gốc trong `_source` nếu nghiệp vụ cần; đừng sửa văn bản hiển thị thiếu kiểm soát.
3. Dùng analyzer để tạo phiên bản có dấu và không dấu.
4. Xử lý các cách viết khác (`hoà`/`hòa`, viết tắt, từ vay mượn) bằng dictionary/synonym có kiểm thử.

### 3.2. `asciifolding` có tác dụng gì?

Elasticsearch có token filter `asciifolding` để chuyển ký tự không thuộc Basic Latin về dạng ASCII tương đương **nếu có quy tắc**. Ví dụ `à` → `a`. Nếu mục tiêu gồm chữ `đ`, cần kiểm tra đầu ra thực tế; trong lab sẽ bổ sung character filter thay `đ`/`Đ` thành `d`/`D` để hành vi có thể quan sát rõ.

`asciifolding` có tham số `preserve_original`. Khi bật, token stream có thể chứa cả bản có dấu và bản đã gấp dấu ở cùng vị trí. Điều đó hữu ích trong một số thiết kế, nhưng làm scoring và token graph phức tạp hơn; bài lab dùng **hai subfield riêng**, dễ điều chỉnh trọng số và debug.

Không nên coi việc gấp dấu là **Unicode canonical normalization** đầy đủ hoặc giải pháp chuẩn hóa mọi chữ viết. Nếu yêu cầu xử lý Unicode sâu hơn, xem plugin `analysis-icu` và cơ chế normalization tương ứng.

## 4. Lab 1 — Index tiếng Việt giữ dấu và tìm không dấu

Chạy các request sau trong **Kibana Dev Tools → Console** trên môi trường lab có quyền tạo index, ghi document và search. Bài tập dùng duy nhất các thành phần analysis có sẵn, không cần cài plugin. `number_of_replicas: 0` phục vụ lab một node; không phải mặc định khuyến nghị cho production cần chịu lỗi.

### 4.1. Tạo analyzers và multi-fields

```http
PUT /vi_search_lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "char_filter": {
        "vi_d_to_d": {
          "type": "mapping",
          "mappings": [
            "đ => d",
            "Đ => D"
          ]
        }
      },
      "analyzer": {
        "vi_exact": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        },
        "vi_folded": {
          "type": "custom",
          "char_filter": ["vi_d_to_d"],
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        },
        "vi_segmented": {
          "type": "custom",
          "tokenizer": "whitespace",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "vi_exact",
        "fields": {
          "folded": {
            "type": "text",
            "analyzer": "vi_folded"
          },
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "body": {
        "type": "text",
        "analyzer": "vi_exact",
        "fields": {
          "folded": {
            "type": "text",
            "analyzer": "vi_folded"
          }
        }
      },
      "title_seg": {
        "type": "text",
        "analyzer": "vi_segmented"
      },
      "category": {"type": "keyword"},
      "published_at": {"type": "date"}
    }
  }
}
```

Ý nghĩa:

- `title` và `body` giữ token có dấu, hữu ích cho **precision** khi người dùng gõ chính xác.
- `title.folded` và `body.folded` tạo token bỏ dấu, giúp **recall** khi người dùng không gõ dấu.
- `title.raw` giữ nguyên chuỗi cho một số thao tác exact/sort; không dùng `match` toàn văn trên `keyword`.
- `title_seg` minh họa **đầu vào đã được ứng dụng tách từ** bằng ký hiệu `_` trong ví dụ. Elasticsearch chỉ dùng `whitespace` để giữ nguyên mỗi token phân đoạn, **không tự tách từ tiếng Việt**.
- `vi_d_to_d` tác động lên pipeline bỏ dấu; `_source.title` vẫn giữ nguyên nội dung người dùng gửi.

Thay đổi analyzer của một field đã được index thường yêu cầu tạo index mới và reindex để các token lịch sử nhất quán. Vì vậy, cần lưu cấu hình analyzer và phiên bản thuật toán phân đoạn cùng cấu hình ứng dụng.

### 4.2. Kiểm chứng bằng Analyze API

```http
POST /vi_search_lab/_analyze
{
  "analyzer": "vi_exact",
  "text": "Điện thoại cho học sinh"
}

POST /vi_search_lab/_analyze
{
  "analyzer": "vi_folded",
  "text": "Điện thoại cho học sinh"
}

POST /vi_search_lab/_analyze
{
  "analyzer": "vi_segmented",
  "text": "học_sinh sinh_học công_nghệ_thông_tin"
}
```

Quan sát mảng `tokens` gồm `token`, `start_offset`, `end_offset`, `type`, `position`. Với analyzer đã khai báo, hai request đầu dự kiến cho các token ở mục 2, còn request cuối dự kiến giữ ba token:

```text
["học_sinh", "sinh_học", "công_nghệ_thông_tin"]
```

Dấu gạch dưới ở đây là **quy ước nội bộ do pipeline tiền xử lý tạo**, không phải quy tắc chính tả áp cho tài liệu hiển thị. Nó chỉ có ích nếu cả **index input và user query** được phân đoạn nhất quán.

### 4.3. Ghi dữ liệu mẫu

```http
PUT /vi_search_lab/_doc/1?refresh=wait_for
{
  "title": "Điện thoại thông minh dành cho sinh viên",
  "body": "Hướng dẫn chọn điện thoại phù hợp với sinh viên.",
  "title_seg": "điện_thoại thông_minh dành cho sinh_viên",
  "category": "technology",
  "published_at": "2026-11-29"
}

PUT /vi_search_lab/_doc/2?refresh=wait_for
{
  "title": "Dien thoai gia re cho hoc sinh",
  "body": "Khuyen mai dien thoai cho hoc sinh.",
  "title_seg": "dien_thoai gia_re cho hoc_sinh",
  "category": "technology",
  "published_at": "2026-11-28"
}

PUT /vi_search_lab/_doc/3?refresh=wait_for
{
  "title": "Máy tính cho học sinh",
  "body": "Phù hợp bài tập trong trường học.",
  "title_seg": "máy_tính cho học_sinh",
  "category": "education",
  "published_at": "2026-11-27"
}

PUT /vi_search_lab/_doc/4?refresh=wait_for
{
  "title": "Sinh học ứng dụng",
  "body": "Tìm hiểu môn sinh học ở nhà trường.",
  "title_seg": "sinh_học ứng_dụng",
  "category": "science",
  "published_at": "2026-11-26"
}

PUT /vi_search_lab/_doc/5?refresh=wait_for
{
  "title": "Bán sách tiếng Việt",
  "body": "Giới thiệu sách bán chạy.",
  "title_seg": "bán sách tiếng_Việt",
  "category": "books",
  "published_at": "2026-11-25"
}

PUT /vi_search_lab/_doc/6?refresh=wait_for
{
  "title": "Bàn học gỗ",
  "body": "Bàn học phù hợp với học sinh.",
  "title_seg": "bàn_học gỗ",
  "category": "furniture",
  "published_at": "2026-11-24"
}
```

`refresh=wait_for` giúp document có thể được search sau lần refresh phù hợp; không nên luôn ép refresh thủ công cho từng document khi ingest lớn. Trong production, bulk indexing thường có cách kiểm soát throughput và độ mới dữ liệu riêng.

### 4.4. Tìm nguyên văn có dấu

```http
GET /vi_search_lab/_search
{
  "query": {
    "match": {
      "title": {
        "query": "điện thoại",
        "operator": "and"
      }
    }
  }
}
```

Kỳ vọng document `1` chứa `Điện thoại` sẽ khớp. Document `2` viết không dấu (`Dien thoai`) **không chắc khớp** với field giữ dấu, vì token khác nhau. Trường `title` vẫn phân tích bằng `vi_exact`, không tự bỏ dấu.

### 4.5. Tìm không dấu trên subfield

```http
GET /vi_search_lab/_search
{
  "query": {
    "match": {
      "title.folded": {
        "query": "dien thoai",
        "operator": "and"
      }
    }
  }
}
```

Kỳ vọng lấy cả document `1` và `2`; cả hai được index với token `dien` và `thoai` trong `title.folded`. Nếu query có dấu (`điện thoại`), pipeline của subfield cũng chuyển query về không dấu.

**Đánh đổi:** Tìm `"ban"` trong `title.folded` có thể khớp cả `Bán sách` và `Bàn học`. Đây là hậu quả **mất phân biệt dấu**. Không dùng tập kết quả bỏ dấu làm khẳng định nghĩa từ.

### 4.6. Kết hợp hai subfield và ưu tiên khớp có dấu

```http
GET /vi_search_lab/_search
{
  "query": {
    "multi_match": {
      "query": "điện thoại",
      "type": "most_fields",
      "fields": [
        "title^3",
        "title.folded"
      ],
      "operator": "and"
    }
  }
}
```

`most_fields` phù hợp khi **cùng một nội dung được index theo nhiều analyzer**. Điểm số từ các field được kết hợp. Boost `title^3` thể hiện ý định ưu tiên token có dấu khi chúng khớp, đồng thời giữ đường tìm kiếm không dấu trên `title.folded`.

**Không hard-code thứ tự kết quả** chỉ dựa vào boost: `_score` còn phụ thuộc BM25, tần suất term, chiều dài field, số document và nội dung corpus. Hãy đo với tập câu hỏi đại diện rồi điều chỉnh trọng số; khi thêm `body`/`body.folded`, xem mức boost và điều kiện AND/OR có còn hợp lý không.

## 5. Lab 2 — Tách âm tiết, từ ghép và `match_phrase`

### 5.1. `match` với OR mặc định có thể quá rộng

Query thường:

```http
GET /vi_search_lab/_search
{
  "query": {
    "match": {
      "title.folded": "hoc sinh"
    }
  }
}
```

`match` mặc định dùng `operator: or`; chỉ cần khớp một token có thể đã được trả về. Vì vậy tài liệu `Sinh học ứng dụng`, `Máy tính cho học sinh` và nhiều tiêu đề chứa `học` hoặc `sinh` đều có thể xuất hiện. Điều này tăng recall nhưng dễ giảm precision.

Đặt `operator: and`:

```http
GET /vi_search_lab/_search
{
  "query": {
    "match": {
      "title.folded": {
        "query": "hoc sinh",
        "operator": "and"
      }
    }
  }
}
```

Cả token `hoc` và `sinh` phải khớp trong field, **nhưng không bắt buộc đúng thứ tự**. Vì vậy `Sinh học ứng dụng` vẫn có thể khớp, dù người dùng tìm `học sinh`.

### 5.2. `match_phrase` kiểm tra thứ tự và vị trí token

```http
GET /vi_search_lab/_search
{
  "query": {
    "match_phrase": {
      "title.folded": {
        "query": "hoc sinh",
        "slop": 0
      }
    }
  }
}
```

Theo tokenization trong lab, query này đòi `hoc` đứng ngay trước `sinh` theo vị trí token. Nó dự kiến khớp tiêu đề `Máy tính cho học sinh` (document `3`) và `Dien thoai gia re cho hoc sinh` (document `2`), nhưng **không** khớp `Sinh học ứng dụng` (document `4`) vì thứ tự ngược lại.

`slop: 0` yêu cầu vị trí liền nhau; tăng `slop` cho phép khoảng cách/đảo thứ tự theo quy tắc phrase query, nên có thể mở rộng kết quả theo cách không mong muốn. Phrase query giải quyết một phần bài toán **trật tự token**, nhưng **không biến hai âm tiết thành một từ** hay hiểu ngữ nghĩa tiếng Việt.

### 5.3. Khi cần tách từ ghép thực sự

Một giải pháp tiến xa hơn là dùng **Vietnamese word segmenter** phù hợp để phân đoạn theo ngữ cảnh, ví dụ:

```text
Input gốc:           "Sinh viên học công nghệ thông tin"
Output minh họa:      "Sinh_viên học công_nghệ_thông_tin"

Input gốc:           "Học sinh tìm hiểu sinh học"
Output minh họa:      "Học_sinh tìm_hiểu sinh_học"
```

Các token có gạch dưới là **ví dụ do bộ tách từ tạo ra**, không phải output mặc định của Elasticsearch. Có nhiều bộ tách từ với quy ước/giao diện/độ chính xác khác nhau. Chất lượng phân đoạn còn phụ thuộc domain, dữ liệu huấn luyện, từ mới, tên riêng và kiểu văn bản chat.

Trong mapping lab, field `title_seg` dùng tokenizer `whitespace`: nếu ứng dụng index `"học_sinh"`, nhưng khi tìm lại gửi `"học sinh"` mà **không tách từ cùng cách**, query tạo hai token `học` và `sinh` và có thể bỏ lỡ `học_sinh`. Ứng dụng cần:

1. Chuẩn hóa Unicode và dấu theo quy tắc thống nhất.
2. Chạy **cùng công cụ/phiên bản tách từ** lúc index và lúc search, hoặc thiết kế rõ cơ chế tương thích.
3. Lưu văn bản gốc để hiển thị, highlight và kiểm tra chất lượng.
4. Tổ chức trường riêng cho dữ liệu đã phân đoạn, không ghi đè tiêu đề gốc.
5. Dùng tập truy vấn thực tế để đánh giá từ ghép mơ hồ, từ riêng, từ tiếng Anh và sai chính tả.

Nếu muốn kiểm tra field đã phân đoạn trong lab, dùng query có token tương ứng:

```http
GET /vi_search_lab/_search
{
  "query": {
    "term": {
      "title_seg": "học_sinh"
    }
  }
}
```

Kỳ vọng document `3`. Document `2` dùng `hoc_sinh` không dấu nên **không khớp** với field `title_seg` giữ dấu; nếu muốn hỗ trợ cả hai, thiết kế subfield đã segment + folded riêng và áp cùng quy tắc ở query. Query `term` không tự chạy analyzer; vì vậy ví dụ truyền chính xác token đã index.

## 6. Plugin ICU và các giải pháp tách từ chuyên biệt

### 6.1. ICU giúp Unicode, nhưng không mặc nhiên hiểu từ ghép tiếng Việt

Elastic cung cấp plugin `analysis-icu` với `icu_normalizer`, `icu_folding`, `icu_tokenizer` và các thành phần liên quan. Nó hỗ trợ Unicode normalization/case folding và cải thiện segmentation cho **một số ngôn ngữ châu Á**.

Theo tài liệu `icu_tokenizer`, cơ chế dựa trên Unicode Text Segmentation và dictionary segmentation đặc biệt cho **Thai, Lao, Chinese, Japanese, Korean**, cùng một số quy tắc bổ sung cho Myanmar/Khmer. Danh sách đó **không bảo đảm** phân đoạn từ ghép tiếng Việt như `học_sinh` và `sinh_học`. Vì vậy:

- Dùng ICU khi cần Unicode normalization/folding rộng hơn và các tính năng plugin phù hợp.
- Không quảng cáo `icu_tokenizer` là bộ tách từ chuyên dụng cho tiếng Việt nếu chưa đo chất lượng thực tế.
- Nếu cần tách từ theo nghĩa từ ghép, dùng bộ tách từ tiếng Việt ở pipeline ingest/query hoặc plugin phù hợp **đúng phiên bản**.
- Xác nhận điều kiện cài plugin trên từng môi trường; trên self-managed, plugin cần tương thích phiên bản và thường phải có trên các node liên quan. Cloud và Serverless có hạn chế riêng.

Ví dụ **chỉ dùng khi `analysis-icu` đã cài**:

```http
POST /_analyze
{
  "tokenizer": "icu_tokenizer",
  "filter": ["icu_folding"],
  "text": "Điện thoại thông minh, công nghệ thông tin"
}
```

Hãy xem `tokens` thực tế để biết bộ tokenizer có phân đoạn phù hợp hay không. Không mặc định kết quả sẽ chứa token duy nhất `"điện_thoại"` hoặc `"công_nghệ_thông_tin"`.

### 6.2. Plugin bên thứ ba có điều kiện vận hành

Các community Vietnamese analysis plugins có thể cung cấp tokenizer/phân tích từ chuyên biệt. Khi xem xét một plugin, cần kiểm tra giấy phép, phiên bản Elasticsearch mà plugin hỗ trợ, tính tương thích API, cập nhật bảo mật, khả năng cài trên mọi node và chất lượng xử lý tiếng Việt theo domain. Một plugin không được cài đặt đúng hoặc không tương thích khi nâng cấp cluster có thể làm index không mở được hoặc các request analysis không hoạt động.

Đối với kiến trúc có nhiều source dữ liệu và yêu cầu phân đoạn ổn định, một dịch vụ tiền xử lý chuyên biệt cũng là lựa chọn: Java/Spring Boot gửi văn bản đến service segmenter hoặc thư viện địa phương trước khi index; query cũng qua cùng pipeline. Cần quản lý version của model/dictionary phân đoạn như một phần **phiên bản schema tìm kiếm**.

## 7. Từ đồng nghĩa, viết tắt và từ vay mượn

Bỏ dấu không giải quyết `AI` ↔ `trí tuệ nhân tạo`, `điện thoại` ↔ `smartphone`, `sv` ↔ `sinh viên`, `CNTT` ↔ `công nghệ thông tin`. Đây là **synonym expansion**.

Elasticsearch có token filter `synonym_graph` để xử lý **từ đồng nghĩa nhiều token** đúng dạng token graph tại **search time**. Nó được thiết kế cho **search analyzers**; không nên dùng `synonym_graph` như index-time synonym filter. Thứ tự token filters và analyzer dùng để parse synonym rule cũng quan trọng.

Ví dụ **cấu hình minh họa cần được thêm khi tạo index mới**, vì analyzer có tên và cấu hình khác lab hiện có:

```json
{
  "settings": {
    "analysis": {
      "filter": {
        "vi_domain_synonyms": {
          "type": "synonym_graph",
          "synonyms": [
            "smartphone, điện thoại",
            "sv, sinh viên",
            "ai, trí tuệ nhân tạo"
          ]
        }
      },
      "analyzer": {
        "vi_search_with_synonyms": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "vi_domain_synonyms"]
        }
      }
    }
  }
}
```

Đây là đoạn cấu hình `settings` rút gọn, **không phải request tạo index hoàn chỉnh**. Phải tích hợp với analyzer/mapping của index mới, dùng trường index theo analyzer tương thích, rồi cấu hình `search_analyzer` hoặc chỉ định analyzer query tương ứng. Không gửi thẳng fragment này cho `PUT /{index}/_settings` của một index đang mở và giả định mọi thứ có hiệu lực.

**Khi dùng synonyms:**

- Synonym rules phải chính xác với domain và dạng token sau các filter đứng trước. Bỏ dấu/chuẩn hóa nên được kiểm thử cùng synonyms để tránh một rule không bao giờ khớp.
- Cụm có nhiều token nên dùng `synonym_graph` khi search. Query parser có thể sinh phrase query cho multi-word synonyms.
- Không coi mọi cặp từ đồng nghĩa là hoán đổi vô điều kiện: `điện thoại` và `smartphone` có sự khác biệt trong một số ngữ cảnh, `AI` có thể là một chuỗi ký tự trùng chữ viết tắt khác.
- Quản lý bộ quy tắc tập trung, version hóa và xây kiểm thử trước khi reload. Tập synonym lớn có chi phí bộ nhớ.
- Từ viết tắt, tên sản phẩm, lỗi chính tả và cách gõ tiếng Anh nên được đánh giá riêng.

## 8. Relevance scoring: cân bằng precision và recall

Hai mục tiêu cần đo độc lập:

- **Precision:** trong các kết quả được trả về, bao nhiêu kết quả thực sự phù hợp?
- **Recall:** trong tất cả kết quả phù hợp có trong corpus, hệ thống tìm ra bao nhiêu?

Bỏ dấu có thể tăng recall nhưng làm giảm precision. Phrase query có thể tăng precision cho cụm nhiều âm tiết nhưng có thể bỏ sót biến thể cách diễn đạt. Tách từ chuyên biệt có thể cải thiện từ ghép nhưng cũng có khả năng phân đoạn sai từ mới hoặc câu thiếu dấu.

### 8.1. Kết hợp nhiều tín hiệu có thứ tự ưu tiên

Ví dụ một truy vấn dùng `bool.should` để thưởng thêm cho cụm có dấu, bên cạnh điều kiện khớp mở rộng:

```http
GET /vi_search_lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "điện thoại",
            "type": "most_fields",
            "fields": [
              "title^3",
              "title.folded",
              "body",
              "body.folded"
            ]
          }
        }
      ],
      "should": [
        {
          "match_phrase": {
            "title": {
              "query": "điện thoại",
              "boost": 5
            }
          }
        }
      ]
    }
  }
}
```

`must` bảo đảm có đường khớp; `should` tăng điểm nếu title giữ dấu chứa đúng cụm. Điểm số phụ thuộc BM25/corpus và boost; cần benchmark thứ tự kết quả, không khẳng định truy vấn này luôn tốt hơn cho mọi tập dữ liệu. Nếu dùng filter category, đưa vào `bool.filter` để không làm thay đổi `_score` vì điều kiện lọc.

Ví dụ lọc danh mục:

```http
GET /vi_search_lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "dien thoai",
            "type": "most_fields",
            "fields": ["title", "title.folded"]
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "technology"
          }
        }
      ]
    }
  }
}
```

### 8.2. Lỗi thường gặp khi tối ưu scoring

| Hành động | Lợi ích có thể có | Rủi ro |
|---|---|---|
| Boost trường giữ dấu | Ưu tiên khớp chính xác | Có thể đẩy tài liệu không liên quan lên cao nếu boost quá mạnh |
| Dùng field bỏ dấu | Hỗ trợ query không dấu | Nhầm các từ khác nghĩa nhưng cùng dạng không dấu |
| `operator: and` | Hạn chế kết quả chứa quá ít token | Bỏ sót query dài, viết tắt, thiếu token |
| `match_phrase` | Bảo toàn thứ tự và vị trí | Bỏ sót từ chen vào, từ ghép phân đoạn khác |
| Synonyms | Mở rộng từ viết tắt/tương đương | Mở rộng sang sai ngữ nghĩa, tăng độ phức tạp query |
| Fuzziness | Hỗ trợ một số lỗi gõ | Dễ nhầm các âm tiết ngắn, tăng chi phí search |
| Edge n-gram/autocomplete | Gợi ý khi đang gõ | Tăng kích thước index và có thể giảm độ chọn lọc |
| Vector/semantic search | Có thể tìm câu gần nghĩa | Chi phí inference/lưu trữ, cần đo chất lượng và kết hợp lexical |

**Fuzziness không sửa mọi lỗi tiếng Việt.** Nó dựa trên khoảng cách chỉnh sửa token, không hiểu ngữ nghĩa dấu hay từ ghép. Với token quá ngắn, fuzziness có thể làm nhiều từ không liên quan khớp nhau. Khi dùng `fuzziness: AUTO`, cần đo trên dữ liệu thật và kiểm soát các truy vấn đắt.

## 9. Kiểm thử chất lượng tìm kiếm tiếng Việt

Một hệ thống search tiếng Việt cần **bộ dữ liệu đánh giá** gồm câu truy vấn thực tế và danh sách tài liệu được gắn nhãn phù hợp. Không nên chỉ dùng vài kết quả hiển thị trên Kibana để suy ra mức chất lượng đủ cho production.

### 9.1. Ma trận test nên có

| Nhóm | Query mẫu | Điều cần quan sát |
|---|---|---|
| Có dấu đầy đủ | `điện thoại` | Trường giữ dấu có được ưu tiên không? |
| Không dấu | `dien thoai` | Có tìm ra document `Điện thoại` không? |
| Dấu và nghĩa khác nhau | `bán sách`, `bàn học` | Folding có tạo false positives không? |
| Từ ghép đảo âm tiết | `học sinh` và `sinh học` | `match_phrase` có giảm kết quả sai không? |
| Cụm nhiều từ | `công nghệ thông tin` | Bộ tách từ có xử lý cụm nhất quán không? |
| Từ viết tắt | `CNTT`, `AI`, `sv` | Synonym có đúng theo domain không? |
| Từ vay mượn | `smartphone` vs `điện thoại` | Có mở rộng đúng ngữ cảnh không? |
| Lỗi gõ | `dien thoia` | Typo tolerance có tăng recall mà không quá nhiều nhiễu? |
| Unicode composed/decomposed | `cà`, `ca\u0300` | Chuẩn hóa giữa index/query có nhất quán không? |
| Tên riêng | `Đà Nẵng`, `Hồ Chí Minh` | Không phá biệt danh, cách viết hay địa danh |
| Ký tự đặc biệt | `C++`, `C#`, `AI/ML` | Tokenizer có làm mất thông tin cần cho domain không? |
| Trộn Việt/Anh | `Spring Boot cơ bản` | Analyzer có xử lý ổn định từ tiếng Anh lẫn tiếng Việt không? |

Cần gắn nhãn theo **ý định** người dùng: người tìm `bàn học` sẽ xem document `Bàn học gỗ` là liên quan, còn `Bán sách tiếng Việt` là nhiễu, dù cùng token `ban` sau folding.

### 9.2. Metrics hữu ích

- **Precision@k:** tỷ lệ tài liệu phù hợp trong k kết quả đầu (ví dụ k = 5, 10).
- **Recall@k:** trong các tài liệu phù hợp đã gắn nhãn, bao nhiêu tài liệu xuất hiện trong k kết quả đầu?
- **MRR:** dựa trên thứ hạng của kết quả liên quan đầu tiên; hữu ích khi người dùng thường muốn tìm một đáp án chính.
- **NDCG@k:** đánh giá thứ hạng có mức độ phù hợp nhiều cấp (rất phù hợp, khá phù hợp, không phù hợp).
- **Zero-result rate:** tỷ lệ query không có hit; nên tách query có dấu/không dấu và query từ viết tắt.
- **Latency p95/p99:** chi phí trả về kết quả dưới tải; cần đo cùng error/timeout rate, không chỉ `took` của server.

Thử lần lượt baseline `vi_exact`, bổ sung `vi_folded`, phrase boost, synonym và word segmentation. Giữ nguyên corpus/query set khi so sánh, sau đó phân tích các query tiến bộ và thoái lui. Thay analyzer thường làm thay đổi inverted index, vì vậy benchmark phải ghi nhận version và trạng thái index.

## 10. Tích hợp Java/Spring Boot

### 10.1. Chuẩn hóa Unicode trước khi gửi

Java có `java.text.Normalizer` để chuyển Unicode về NFC:

```java
import java.text.Normalizer;

public final class VietnameseText {
    private VietnameseText() {}

    public static String nfc(String input) {
        if (input == null) {
            return null;
        }
        return Normalizer.normalize(input, Normalizer.Form.NFC);
    }
}
```

NFC xử lý canonical composition/decomposition; nó **không tự bỏ dấu, sửa từ sai chính tả hoặc chuẩn hóa mọi biến thể đặt dấu tiếng Việt**. Dùng cùng chính sách ở cả pipeline index và query. Tránh ghi đè văn bản cần hiển thị hoặc lưu trữ pháp lý; có thể giữ bản gốc và dùng dạng chuẩn hóa cho search.

### 10.2. Ví dụ Elasticsearch Java API Client

Đoạn Java sau minh họa gửi `multi_match` vào index từ một client đã được cấu hình (đã có TLS và credentials hợp lệ):

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;

String query = VietnameseText.nfc(userInput);

SearchResponse<Article> response = client.search(
    s -> s.index("vi_search_lab")
          .query(q -> q.multiMatch(mm -> mm
              .query(query)
              .fields("title^3", "title.folded", "body", "body.folded"))),
    Article.class
);

// Article là DTO/record phù hợp với JSON _source.
// Duyệt response.hits().hits(), đọc hit.source(), hit.score() nếu cần.
```

Ví dụ giả định đã có `ElasticsearchClient client`, `userInput` và lớp `Article`; chưa phải chương trình Java độc lập. Trong ứng dụng thực tế, thêm timeout, giới hạn kích thước query, phân trang, xác thực, logging không rò rỉ dữ liệu nhạy cảm và monitoring.

Với Spring Data Elasticsearch, có thể dùng `ElasticsearchOperations` hoặc repository theo release train tương thích để tạo truy vấn tương ứng. Nếu cần quyền điều khiển analyzer/multi_match chuyên sâu, lựa chọn cách dựng native query dựa trên API của phiên bản Spring Data đang dùng. Tránh thay tên index tùy ý trong request người dùng; dùng alias quản lý và quyền `read` tối thiểu.

### 10.3. Quy trình cập nhật analyzer trong production

1. Lưu version cấu hình analysis và version của word segmenter/dictionary cùng code.
2. Tạo index mới với mapping/analyzer mới; Elasticsearch không tự reanalyze document đã nằm trong index cũ khi đổi logic analyzer.
3. Reindex nguồn dữ liệu, tạo lại trường đã phân đoạn, đồng bộ các ghi phát sinh trong quá trình chuyển đổi.
4. So sánh tập query có nhãn, latency, kích thước index, CPU/heap, lỗi parse, kết quả không dấu và có dấu.
5. Chuyển alias truy cập trong một request sau khi dữ liệu đã xác minh; giữ phương án phục hồi nếu ranking suy giảm.

Không cho service người dùng cuối quyền `manage` mapping hoặc cài plugin. Cluster quản lý phân quyền và TLS riêng; logic analyzer không thay thế các biện pháp bảo mật.

## 11. Chẩn đoán lỗi và quyết định thiết kế

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| `dien thoai` không tìm được `Điện thoại` | Query/index đi vào field chỉ giữ dấu | Dùng `title.folded` đã index cùng analyzer bỏ dấu |
| `bán` tìm ra `bàn` | Folding làm mất phân biệt từ | Ưu tiên field giữ dấu, phrase boost, đánh giá query intent |
| `học sinh` trả `sinh học` | Query match các âm tiết không quan tâm thứ tự | Thử `match_phrase` hoặc word segmentation |
| `học_sinh` không khớp `hoc sinh` | Pipeline tách từ và bỏ dấu không nhất quán | Đồng bộ index/query analysis, thêm segmented-folded field |
| `match` chỉ tìm ra một phần của query | `operator: or` là mặc định | Điều chỉnh `operator`/`minimum_should_match` dựa trên yêu cầu |
| Một cụm được phân tích thành nhiều token dù đã cài ICU | ICU tokenizer không phải bộ tách từ ghép tiếng Việt chuyên biệt | Kiểm thử tokenizer, cân nhắc word segmenter chuyên dụng |
| Keyword exact không khớp do viết hoa/dấu | `keyword` không phân tích như `text` | Dùng normalizer/field chuyên dụng khi nghiệp vụ yêu cầu |
| `synonym_graph` không mở rộng cụm từ | Rule không khớp token sau analyzer, config/filter sai hoặc thiếu plugin/quyền | Kiểm tra `_analyze`, token positions, search analyzer |
| Fuzzy trả quá nhiều kết quả không liên quan | Token ngắn và khoảng cách sửa quá rộng | Giới hạn fuzziness, query class, benchmark |
| Query mới khác thứ hạng sau reindex | BM25, tokenization, synonym, số shard và corpus thay đổi | Đối chiếu analyzer, `_explain`/`_profile`, đo NDCG |
| Gõ dấu tổ hợp cho kết quả khác | Unicode normalization giữa nguồn và query không giống nhau | Chuẩn hóa NFC ở cả hai phía, test composed/decomposed |
| Bộ tách từ phụ thuộc plugin không khởi động sau nâng cấp | Plugin không tương thích Elasticsearch version | Kiểm tra tương thích/cài đặt trước khi nâng, thử staging |

Các lệnh hữu ích để điều tra:

```http
GET /vi_search_lab/_mapping
GET /vi_search_lab/_settings

POST /vi_search_lab/_analyze
{
  "field": "title.folded",
  "text": "Điện thoại thông minh"
}

GET /vi_search_lab/_explain/1
{
  "query": {
    "match": {
      "title.folded": "dien thoai"
    }
  }
}
```

`_explain` giải thích cách tính score cho một document và query; `profile` có thể phân tích thời gian thực thi các phần Query DSL, nhưng có overhead và không phản ánh toàn bộ network/coordinator. Dùng chúng trong quá trình chẩn đoán, không suy kết luận hiệu năng chỉ từ một request.

## 12. Câu hỏi kiểm tra

**Câu 1.** Vì sao `asciifolding` giúp tìm kiếm `điện thoại` bằng `dien thoai` nhưng có thể gây sai lệch ở `bán` và `bàn`?  
*Gợi ý:* Nó tăng khả năng khớp bằng việc mất thông tin dấu; precision có thể giảm.

**Câu 2.** Chuỗi `học sinh` và `sinh học` cùng hai âm tiết. `operator: and` có đủ để phân biệt?  
*Gợi ý:* Không. Nó chỉ yêu cầu có đủ token; `match_phrase` xét thứ tự và vị trí.

**Câu 3.** `match_phrase` có giải quyết đầy đủ tách từ ghép tiếng Việt không?  
*Gợi ý:* Không. Nó dùng token positions của analyzer, chưa tự suy ra ranh giới từ.

**Câu 4.** Vì sao chỉ đặt `search_analyzer: vi_folded` cho field được index bằng `vi_exact` có thể làm tìm kiếm thất bại?  
*Gợi ý:* Query tạo token không dấu, trong khi inverted index chỉ có token có dấu.

**Câu 5.** Khi sử dụng word segmenter ngoài Elasticsearch, phải xử lý pipeline ở đâu?  
*Gợi ý:* Cả lúc index và search; đồng bộ phiên bản của bộ tách từ.

**Câu 6.** ICU tokenizer có mặc nhiên hiểu từ ghép tiếng Việt như một NLP word segmenter chuyên dụng không?  
*Gợi ý:* Không có bảo đảm đó; phải kiểm thử.

**Câu 7.** Muốn `AI` khớp `trí tuệ nhân tạo`, nên xem thành phần nào?  
*Gợi ý:* `synonym_graph` ở search time với multi-word synonym rules, kiểm tra token analysis.

**Câu 8.** Khi thêm `title.folded` vào một index đã có dữ liệu, document cũ có tự được index theo field mới không?  
*Gợi ý:* Không; cần backfill bằng update-by-query hoặc reindex phù hợp.

**Câu 9.** Vì sao cần đo NDCG/Precision@k bên cạnh zero-result rate?  
*Gợi ý:* Nhiều kết quả hơn không có nghĩa kết quả **đúng** xuất hiện ở vị trí cao.

## 13. Tài liệu tham khảo chính thức

1. [Standard analyzer và Unicode word boundaries](https://www.elastic.co/docs/reference/text-analysis/analysis-standard-analyzer).
2. [ASCII folding token filter, preserve_original](https://www.elastic.co/docs/reference/text-analysis/analysis-asciifolding-tokenfilter).
3. [Mapping character filter](https://www.elastic.co/docs/reference/text-analysis/analysis-mapping-charfilter).
4. [Analyze API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-analyze).
5. [Multi-fields — index cùng nội dung bằng nhiều analyzer](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/multi-fields).
6. [Index and search analysis — analyzer cần tương thích](https://www.elastic.co/docs/manage-data/data-store/text-analysis/index-search-analysis).
7. [search_analyzer — cấu hình search-time analyzer](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-analyzer).
8. [Match query và operator/fuzziness](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query).
9. [Match phrase query và slop](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query-phrase).
10. [Multi-match query — most_fields và boost](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query).
11. [Synonym graph token filter — multi-word synonyms](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter).
12. [ICU analysis plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu), [ICU tokenizer](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-tokenizer) và [ICU folding](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-folding).
13. [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) và [Spring Data Elasticsearch](https://docs.spring.io/spring-data/elasticsearch/reference/).
14. [Search explain API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-explain) và [Search Profile API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile).

Những trang tài liệu tham khảo có thể mô tả phiên bản Elasticsearch hiện hành. Đối với plugin phân tích tiếng Việt, thuật toán phân đoạn và synonyms, cần xác minh **đúng phiên bản cluster** cũng như dữ liệu thực tế trước khi triển khai.

## 14. Dọn dữ liệu lab

Khi đã hoàn tất thực hành trên **môi trường lab riêng**, có thể xóa index mẫu:

```http
DELETE /vi_search_lab
```

Lệnh này xóa index và mọi document trong đó. Không chạy trên tài nguyên production hoặc index dùng chung.

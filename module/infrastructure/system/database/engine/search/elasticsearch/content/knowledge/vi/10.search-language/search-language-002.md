# Thiết kế tìm kiếm có dấu, không dấu và bảo toàn văn bản gốc trong Elasticsearch

Một khách hàng gõ **“ca phe sua da”**, nhưng tên sản phẩm trong dữ liệu là **“Cà phê sữa đá Đà Lạt”**. Nếu hệ thống chỉ đối sánh ký tự nguyên dạng, kết quả phù hợp có thể bị bỏ sót. Nhưng nếu xóa mọi dấu ngay khi nhận dữ liệu, hệ thống lại đánh mất cách viết chính xác mà người bán đã nhập; đồng thời các từ khác nghĩa như **“ma”**, **“má”** và **“mã”** có thể trở nên giống nhau.

Giải pháp không phải chọn một trong hai cực đoan. Với Elasticsearch, có thể **giữ nguyên văn bản gốc để hiển thị**, đồng thời xây dựng **nhiều biểu diễn phục vụ tìm kiếm**: một nhánh phân tích giữ dấu, một nhánh chuẩn hóa không dấu và, nếu cần, một trường `keyword` để khớp chính xác toàn bộ giá trị. Sau đó Query DSL kết hợp các nhánh với trọng số phù hợp.

Đây là bài thuộc chương **Ngôn ngữ tìm kiếm** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Phạm vi module bao gồm lập chỉ mục, tìm kiếm toàn văn, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch. Trọng tâm bài này là **thiết kế tìm kiếm tiếng Việt có dấu, không dấu mà vẫn bảo toàn thông tin gốc**, từ mapping, bộ phân tích, truy vấn đến kiểm thử và triển khai.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao bỏ dấu giúp tăng **recall** nhưng có thể giảm **precision**, nhất là với tên riêng và từ nhiều nghĩa.
2. Phân biệt **dữ liệu hiển thị trong `_source`**, **token trong inverted index** và **giá trị dùng cho sort/aggregation**.
3. Thiết kế multi-fields `title`, `title.folded`, `title.raw` để giữ dấu, tìm không dấu và khớp nguyên giá trị.
4. Cấu hình `lowercase` và `asciifolding` theo đúng thứ tự ở index time/search time; kiểm tra hiệu quả bằng `_analyze`.
5. Viết Query DSL kết hợp nhánh giữ dấu và nhánh không dấu, xác định trọng số, filter và logic phrase query.
6. Hiểu giới hạn của chuẩn hóa dấu đối với tách từ tiếng Việt, Unicode, ký tự `đ/Đ`, tên riêng, SKU và từ đồng nghĩa.
7. Hiển thị văn bản gốc, highlight kết quả một cách có kiểm chứng và tránh lưu nhầm dữ liệu chuẩn hóa đè lên dữ liệu người dùng.
8. Lập kế hoạch cập nhật analyzer, reindex và chuyển alias an toàn; xây bộ test đánh giá chất lượng tìm kiếm.

## 2. Phát biểu bài toán trước khi chọn analyzer

Một chức năng tìm kiếm tiếng Việt thường có nhiều loại đầu vào:

| Dữ liệu gốc | Người dùng nhập | Kỳ vọng | Rủi ro |
|---|---|---|---|
| `Cà phê sữa đá` | `ca phe sua da` | Vẫn tìm thấy | Bỏ dấu làm tăng số document cùng khớp |
| `Điện thoại Samsung` | `dien thoai samsung` | Vẫn tìm thấy | Tokenizer tổng quát có thể chỉ tách theo âm tiết |
| `Đèn bàn học` | `den ban hoc` | Có thể tìm thấy sau folding phù hợp | Cần xác minh cách xử lý `đ/Đ` |
| `Mã giảm giá` | `ma giam gia` | Có thể tìm thấy | `ma` còn có các nghĩa khác khi không có dấu |
| `Cá kho tộ` | `ca kho` | Có thể tìm thấy | Có thể lẫn với những cụm `ca` khác |
| `LT-001` | `LT-001` | Khớp **đúng mã** | Phân tích text có thể tách dấu gạch nối |
| Tên người hoặc địa danh | Phiên bản bỏ dấu | Cân nhắc theo yêu cầu nghiệp vụ | Tên khác nhau có thể bị trùng sau chuẩn hóa |

Hai chỉ tiêu quan trọng:

- **Recall (độ bao phủ):** trong các kết quả thực sự liên quan, hệ thống tìm được bao nhiêu?
- **Precision (độ chính xác):** trong các kết quả hệ thống trả về, bao nhiêu thực sự liên quan?

Thêm nhánh không dấu thường giúp người gõ không dấu tìm ra nội dung có dấu, nhưng không thể coi tất cả từ sau folding là **đồng nghĩa về mặt ngữ nghĩa**. Hệ thống nên ưu tiên kết quả khớp sát cách viết người dùng, đồng thời cung cấp đường dự phòng cho dữ liệu có dấu/không dấu.

### 2.1. Ba yêu cầu phải giải quyết độc lập

1. **Khả năng tìm thấy:** query `ca phe` cần khớp nội dung `Cà phê`.
2. **Chất lượng xếp hạng:** query có dấu nên có cơ hội ưu tiên tài liệu khớp đúng dấu; query không dấu có thể tìm tài liệu có dấu nhưng không tùy tiện mất tín hiệu khác.
3. **Bảo toàn bản gốc:** kết quả vẫn hiển thị `Cà phê sữa đá Đà Lạt`, không biến tên thành `ca phe sua da da lat`.

Chính sách hiển thị và chính sách tìm kiếm cần được thiết kế **riêng**, thay vì sửa dữ liệu đầu vào thành chuỗi không dấu rồi chỉ lưu một bản.

## 3. Mô hình dữ liệu: một văn bản gốc, nhiều cách lập chỉ mục

Một Elasticsearch document có thể lưu:

```json
{
  "product_id": "p-001",
  "title": "Cà phê sữa đá Đà Lạt",
  "description": "Cà phê rang xay, thơm đậm vị",
  "sku": "CF-001",
  "category": "do-uong",
  "price_vnd": 79000
}
```

Elasticsearch lưu bản JSON có nguồn gốc trong `_source` theo cấu hình thông thường, đồng thời lập chỉ mục các trường theo mapping. Với một **multi-field**, cùng giá trị `title` có thể được phân tích bằng nhiều analyzer mà **không cần người gửi dữ liệu lặp lại các bản đã bỏ dấu trong JSON**.

```text
                 JSON _source
          title = "Cà phê sữa đá Đà Lạt"
                       |
           +-----------+------------+
           |           |            |
           v           v            v
      title (text)  title.folded   title.raw
       giữ dấu      không dấu      keyword
           |           |            |
           v           v            v
      "cà", "phê"   "ca", "phe"    nguyên chuỗi
      "sữa", "đá"   "sua", "da"    (không tách)
           |           |            |
           +-----------+------------+
                       |
                    Query DSL
                       |
                       v
           _source.title để hiển thị
            "Cà phê sữa đá Đà Lạt"
```

| Biểu diễn | Mục đích | Giữ dấu khi lập chỉ mục? | Dùng API |
|---|---|---|---|
| `title` | Tìm từ/cụm với tín hiệu chính tả gốc | Có | `match`, `match_phrase` |
| `title.folded` | Tìm cả khi query hoặc document không dấu | Không ở token đã folding | `match`, `multi_match` |
| `title.raw` | Khớp đúng toàn chuỗi hoặc sort khi phù hợp | Có | `term`, `sort` |
| `_source.title` | Hiển thị nguyên dữ liệu người dùng cung cấp | Có | `_source`, xử lý response |

**Multi-fields không tạo nhiều bản sao `_source.title`** nhưng vẫn tốn thêm dung lượng cho inverted index/doc values và công việc phân tích lúc ghi. Lợi ích phải đủ lớn so với chi phí.

## 4. Hiểu đúng `lowercase` và `asciifolding`

Với trường `text`, một analyzer thường gồm **character filters → tokenizer → token filters**. Trong bài, ta dùng `standard` tokenizer và hai token filter:

- `lowercase`: đưa chữ hoa về chữ thường, ví dụ `Cà` → `cà`.
- `asciifolding`: chuyển nhiều ký tự Latin có dấu thành dạng gần ASCII, ví dụ `cà` → `ca`, `phê` → `phe`, `sữa` → `sua`.

Ví dụ khái niệm:

```text
Chuỗi:      "Cà phê sữa đá"
  |
  | tokenizer: standard
  v
Token:       "Cà"  "phê"  "sữa"  "đá"
  |
  | lowercase
  v
Token:       "cà"  "phê"  "sữa"  "đá"
  |
  | asciifolding
  v
Token:       "ca"  "phe"  "sua"  "da"
```

### 4.1. Đây không phải phép dịch nghĩa

`asciifolding` chỉ chuẩn hóa ký tự theo các quy tắc của bộ lọc; nó không hiểu “xe máy” và “motorbike” là đồng nghĩa. Nó cũng không tự sửa lỗi gõ như `laptpo` → `laptop`, không tách từ ghép tiếng Việt theo ngữ nghĩa và không đảm bảo mọi ký tự Unicode trên thế giới đều được chuyển thành một phiên bản ASCII hợp lý.

Các ký tự đặc biệt như **`đ/Đ`**, dấu tổ hợp Unicode và các dạng viết có chuẩn hóa khác cần được kiểm tra bằng `_analyze` trên phiên bản Elasticsearch thực tế. Với yêu cầu chuyên biệt, có thể cần character filter, phân đoạn tiếng Việt hoặc chức năng ICU/plugin thích hợp thay vì mặc định một bộ lọc xử lý toàn bộ vấn đề.

### 4.2. Vì sao không đặt folding lên trường duy nhất?

Nếu chỉ có một trường `title` được index bằng analyzer bỏ dấu, hai từ gốc khác nhau có thể biến thành cùng chuỗi token. Search engine sẽ mất một tín hiệu để ưu tiên kết quả có chính tả khớp nguyên bản. Khi đó `_source` vẫn có thể giữ dấu, nhưng **chỉ mục tìm kiếm** không còn một nhánh giữ dấu để phân biệt.

Dùng hai nhánh `title` và `title.folded` cho phép:

- Giữ tín hiệu dấu trong lexical matching/scoring.
- Mở rộng recall cho người gõ không dấu.
- Điều chỉnh trọng số giữa hai mục tiêu mà không phải viết lại dữ liệu gốc của ứng dụng.

## 5. Tạo index thực hành với multi-fields

Các lệnh ở phần này dùng cú pháp **Kibana Dev Tools / Elasticsearch Console** trên một cluster thử nghiệm có quyền tạo index. Đặt tên demo riêng `vi_search_demo`; nếu index này đã tồn tại, không ghi đè nội dung của người khác.

### 5.1. Mapping hoàn chỉnh

```http
PUT /vi_search_demo
{
  "settings": {
    "analysis": {
      "filter": {
        "vi_ascii_fold": {
          "type": "asciifolding",
          "preserve_original": false
        }
      },
      "analyzer": {
        "vi_preserve": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        },
        "vi_fold": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "vi_ascii_fold"]
        }
      },
      "normalizer": {
        "vi_lower_keyword": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "vi_preserve",
        "search_analyzer": "vi_preserve",
        "fields": {
          "folded": {
            "type": "text",
            "analyzer": "vi_fold",
            "search_analyzer": "vi_fold"
          },
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          },
          "sort": {
            "type": "keyword",
            "normalizer": "vi_lower_keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "vi_preserve",
        "fields": {
          "folded": {
            "type": "text",
            "analyzer": "vi_fold"
          }
        }
      },
      "sku": { "type": "keyword" },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "created_at": { "type": "date" }
    }
  }
}
```

Ý nghĩa:

| Cấu hình | Tác dụng |
|---|---|
| `vi_preserve` | Tách token và lowercase nhưng **không bỏ dấu** |
| `vi_fold` | Tách token, lowercase rồi ascii folding |
| `title.search_analyzer` | Phân tích truy vấn cho nhánh giữ dấu |
| `title.folded.search_analyzer` | Phân tích truy vấn cho nhánh không dấu |
| `title.raw` | Lưu chỉ mục kiểu `keyword` không có normalizer |
| `title.sort` | `keyword` được lowercase phục vụ sort/nhu cầu riêng; **vẫn giữ dấu** |
| `sku` | Mã sản phẩm khớp chính xác, không dùng analyzer bỏ dấu |
| `dynamic: "strict"` | Từ chối field ngoài mapping; tránh tạo mapping tùy tiện |

Giải pháp sử dụng các bộ lọc dựng sẵn nhằm minh họa rõ cơ chế. Elasticsearch không tự có một analyzer “hiểu mọi từ ghép tiếng Việt”; muốn phân đoạn từ đúng ngôn ngữ cần đánh giá công cụ phù hợp với deployment, kết quả mong muốn và chi phí.

### 5.2. Nhập document mẫu

```http
PUT /vi_search_demo/_doc/p-001
{
  "product_id": "p-001",
  "title": "Cà phê sữa đá Đà Lạt",
  "description": "Cà phê rang xay, thơm đậm vị",
  "sku": "CF-001",
  "category": "do-uong",
  "brand": "Lam Dong",
  "price_vnd": 79000,
  "created_at": "2026-11-29T08:00:00Z"
}

PUT /vi_search_demo/_doc/p-002
{
  "product_id": "p-002",
  "title": "Ca phe sua da hòa tan",
  "description": "Đồ uống pha nhanh dùng tại nhà",
  "sku": "CF-002",
  "category": "do-uong",
  "brand": "Thuc Uong",
  "price_vnd": 49000,
  "created_at": "2026-11-28T08:00:00Z"
}

PUT /vi_search_demo/_doc/p-003
{
  "product_id": "p-003",
  "title": "Cá kho tộ miền Nam",
  "description": "Món ăn truyền thống với cá và gia vị",
  "sku": "FOOD-003",
  "category": "mon-an",
  "brand": "Nha Bep",
  "price_vnd": 99000,
  "created_at": "2026-11-25T08:00:00Z"
}

PUT /vi_search_demo/_doc/p-004
{
  "product_id": "p-004",
  "title": "Đèn bàn học LED",
  "description": "Đèn chiếu sáng cho góc học tập",
  "sku": "LIGHT-004",
  "category": "gia-dung",
  "brand": "Anh Sang",
  "price_vnd": 350000,
  "created_at": "2026-11-26T08:00:00Z"
}

POST /vi_search_demo/_refresh
```

Bốn document giúp quan sát cả hai hướng: **document có dấu, query không dấu**, và **document không dấu, query có dấu**. Lệnh `_refresh` chỉ để kết quả tìm kiếm xuất hiện ngay trong lab; không nên ép refresh sau từng document trong production vì có chi phí hiệu năng.

### 5.3. Xác nhận `_source` chưa bị đổi

```http
GET /vi_search_demo/_doc/p-001
```

Khi phản hồi hợp lệ, `_source.title` vẫn là **“Cà phê sữa đá Đà Lạt”**. Analyzer không tự sửa JSON gốc trong `_source`. Điều này đúng khi không có ingest pipeline hay logic ứng dụng cố ý thay nội dung trước khi Elasticsearch nhận dữ liệu.

## 6. Kiểm chứng cả hai nhánh bằng Analyze API

Không suy đoán cách analyzer hoạt động qua tên. Dùng `_analyze` để xem token, vị trí và offset.

### 6.1. Nhánh giữ dấu

```http
POST /vi_search_demo/_analyze
{
  "analyzer": "vi_preserve",
  "text": "Cà phê sữa đá Đà Lạt"
}
```

Kết quả dự kiến gồm các token giữ dấu sau lowercase:

```text
cà
phê
sữa
đá
đà
lạt
```

### 6.2. Nhánh không dấu

```http
POST /vi_search_demo/_analyze
{
  "analyzer": "vi_fold",
  "text": "Cà phê sữa đá Đà Lạt"
}
```

Với cách folding của bộ lọc được dùng, kết quả kỳ vọng có các token như:

```text
ca
phe
sua
da
da
lat
```

Kiểm tra thực tế đặc biệt với `Đ/đ` và những chuỗi Unicode đặc biệt. Elasticsearch sẽ trả về đối tượng `tokens`, trong đó có `token`, `position`, `start_offset`, `end_offset` và có thể thông tin khác.

### 6.3. So sánh query không dấu trên hai analyzer

```http
POST /vi_search_demo/_analyze
{
  "analyzer": "vi_preserve",
  "text": "ca phe sua da"
}

POST /vi_search_demo/_analyze
{
  "analyzer": "vi_fold",
  "text": "ca phe sua da"
}
```

Cả hai có thể tạo `ca`, `phe`, `sua`, `da` cho truy vấn này. **Sự khác biệt nằm ở term được lưu**: `title` của p-001 đã giữ các dấu, còn `title.folded` có term bỏ dấu để query truy cập.

### 6.4. Dùng `field` và `_termvectors` đúng mục đích

```http
POST /vi_search_demo/_analyze
{
  "field": "title.folded",
  "text": "Cà phê"
}

GET /vi_search_demo/_termvectors/p-001
{
  "fields": ["title", "title.folded"],
  "term_statistics": false,
  "field_statistics": false,
  "positions": true
}
```

`_analyze` với `field` cho phép kiểm tra analyzer gắn cho trường khi lập chỉ mục; muốn thử một **search analyzer khác** thì nên chỉ rõ tên của analyzer đó. `_termvectors` cho phép quan sát các term tương ứng với document; các vector có thể được tính động nếu mapping chưa cấu hình lưu sẵn term vectors.

## 7. Thiết kế truy vấn kết hợp có dấu và không dấu

Không nhất thiết phải chọn một trong hai nhánh. `multi_match` có thể tìm trên nhiều field của cùng document:

```http
GET /vi_search_demo/_search
{
  "_source": ["product_id", "title", "description", "sku", "category", "price_vnd"],
  "query": {
    "multi_match": {
      "query": "cà phê sữa đá",
      "type": "best_fields",
      "fields": [
        "title^4",
        "title.folded^1.5",
        "description^2",
        "description.folded"
      ]
    }
  }
}
```

Đây là cách tiếp cận **best-fields**: các trường có thể được phân tích khác nhau và các match được kết hợp theo cơ chế của kiểu truy vấn (thường thông qua disjunction-max). `title^4` cho tín hiệu khớp trường tiêu đề giữ dấu trọng số lớn hơn `title.folded^1.5`.

Ở query có dấu, p-001 có thể được lợi từ nhánh `title` giữ dấu. Với query `"ca phe sua da"`, cả p-001 lẫn p-002 có thể khớp nhánh `title.folded`, còn p-002 có thêm khả năng khớp ở nhánh `title` do nội dung tiêu đề không dấu. **Không khẳng định thứ hạng tuyệt đối chỉ bằng nhìn boost**: BM25, term statistics, số lượng document, kiểu query và cấu hình field đều có ảnh hưởng.

### 7.1. Thử query không dấu

```http
GET /vi_search_demo/_search
{
  "query": {
    "multi_match": {
      "query": "ca phe sua da",
      "type": "best_fields",
      "fields": [
        "title^4",
        "title.folded^1.5",
        "description^2",
        "description.folded"
      ]
    }
  }
}
```

Trên dữ liệu mẫu, kỳ vọng các tài liệu về cà phê xuất hiện. Tuy nhiên, mặc định query gồm nhiều token có thể áp dụng ngữ nghĩa OR, vì vậy một document chỉ chứa vài token cũng có thể vào tập ứng viên. Để giới hạn kết quả theo ý định “tìm cụm đầy đủ”, hãy cân nhắc `operator`, `minimum_should_match` hoặc phrase query và kiểm thử kỹ.

### 7.2. Kết hợp `bool.should` để chủ động về mức ưu tiên

Ví dụ tăng trọng số cho cụm có dấu/khớp chính xác theo vị trí, rồi dùng nhánh bỏ dấu để không bỏ sót:

```http
GET /vi_search_demo/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "match_phrase": {
            "title": {
              "query": "cà phê sữa đá",
              "boost": 6
            }
          }
        },
        {
          "match": {
            "title": {
              "query": "cà phê sữa đá",
              "boost": 3
            }
          }
        },
        {
          "match": {
            "title.folded": {
              "query": "cà phê sữa đá",
              "boost": 1.5
            }
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

Ở đây `match_phrase` sử dụng vị trí token; `match` sử dụng các token từ analyzer tương ứng. Vì các nhánh `should` có thể cùng khớp, điểm số thường được kết hợp theo cấu trúc bool query, khác với `best_fields`. Các con số boost chỉ để minh họa chính sách, **không phải bộ tham số tối ưu sẵn cho production**.

**Cần chú ý:** áp dụng `minimum_should_match: 1` ở cấp `bool` nghĩa là ít nhất một nhánh truy vấn phải khớp; nó không đồng nghĩa mọi từ của câu người dùng phải xuất hiện. Muốn điều khiển ngưỡng token, xét tham số trên `match`/`multi_match` tương ứng.

### 7.3. Thêm filter nghiệp vụ mà không làm méo relevance

```http
GET /vi_search_demo/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "ca phe",
            "fields": ["title^4", "title.folded^1.5", "description.folded"]
          }
        }
      ],
      "filter": [
        { "term": { "category": "do-uong" } },
        { "range": { "price_vnd": { "lte": 100000 } } }
      ]
    }
  }
}
```

Phân biệt **search intent** với **business constraints**:

- `must` thực hiện lexical matching và có thể đóng góp `_score`.
- `filter` thường xác định điều kiện đúng/sai, không đóng góp độ liên quan.
- `term` trên `category` được thiết kế cho `keyword`, không cần folding tiếng Việt trong trường tên sản phẩm.
- `range` trên `price_vnd` cần mapping số; đừng biến giá tiền thành chuỗi `text` để tìm kiếm.

## 8. Khớp nguyên giá trị bằng `keyword`, không qua full-text analyzer

Các tác vụ như tìm đúng SKU, kiểm tra mã bảo hành hoặc lọc một category cần ngữ nghĩa khác với tìm tên tự nhiên.

### 8.1. Tìm đúng SKU

```http
GET /vi_search_demo/_search
{
  "query": {
    "term": {
      "sku": "CF-001"
    }
  }
}
```

Vì `sku` được mapping kiểu `keyword` không có normalizer, nó lưu giá trị nguyên khối. Không nên đưa SKU vào cùng analyzer bỏ dấu với tiêu đề. `CF-001` và `CF-002` là hai định danh khác nhau, không phải hai cách viết của cùng một từ.

### 8.2. Tìm nguyên văn tiêu đề

```http
GET /vi_search_demo/_search
{
  "query": {
    "term": {
      "title.raw": "Cà phê sữa đá Đà Lạt"
    }
  }
}
```

Query này khớp giá trị `title.raw` theo quy tắc exact của `keyword`. Nếu thay chữ hoa/thường hoặc bỏ dấu, có thể không khớp. Nó khác `match_phrase` trên `text` vì phrase query sử dụng vị trí token sau analysis, không kiểm tra toàn chuỗi ký tự.

`ignore_above: 256` trong mapping demo có nghĩa các giá trị `keyword` quá dài so với ngưỡng có thể **không được lập chỉ mục trong subfield đó**, dù dữ liệu vẫn tồn tại ở `_source`. Do đó không dùng `title.raw` làm bảo đảm duy nhất để tra những chuỗi rất dài nếu chưa thiết kế ngưỡng phù hợp.

### 8.3. Sort và aggregation

Với tên hàng hóa, `title.sort` là một `keyword` có normalizer lowercase. Ví dụ:

```http
GET /vi_search_demo/_search
{
  "query": { "match_all": {} },
  "sort": [
    { "title.sort": { "order": "asc" } }
  ],
  "_source": ["title", "sku"]
}
```

**Lowercase không có nghĩa sort tự nhiên theo thứ tự từ điển tiếng Việt.** Sorting locale-aware/collation có yêu cầu riêng; cần kiểm tra tính sẵn có của ICU analysis/collation hoặc thiết kế trường sort phù hợp phiên bản/triển khai nếu ứng dụng thật sự yêu cầu thứ tự chữ tiếng Việt. Đừng nhầm **tìm không dấu** với **sort theo tiếng Việt**.

## 9. Phrase search: xử lý đúng dấu và vị trí từ

Với tiếng Việt, một từ ghép có thể gồm nhiều âm tiết cách nhau bởi khoảng trắng. Analyzer `standard` trong ví dụ không tự phân đoạn toàn bộ từ ghép theo ngữ nghĩa.

Ví dụ:

```http
GET /vi_search_demo/_search
{
  "query": {
    "match_phrase": {
      "title.folded": {
        "query": "ca phe sua da",
        "slop": 0
      }
    }
  }
}
```

Query khớp **các token theo vị trí liên tiếp** sau folding. Vì thế, nội dung có dấu `“Cà phê sữa đá”` và không dấu `“Ca phe sua da”` đều có thể khớp. Nhưng nếu một tài liệu có bốn âm tiết liên tiếp đó trong **ngữ cảnh khác nghĩa**, analyzer này không tự nhận biết sắc thái ngôn ngữ.

`slop` cho phép khoảng cách/di chuyển nhất định trong phrase matching; tăng `slop` thường tăng recall nhưng có thể giảm precision. Với truy vấn có stopwords, synonyms hoặc tokenizer tiếng Việt chuyên biệt, positions/position length có thể thay đổi và cần kiểm tra lại.

### 9.1. Khi nào nên dùng hai nhánh phrase?

Một chính sách có thể là:

- Ưu tiên `match_phrase` ở `title` giữ dấu khi query có dấu.
- Dùng `match_phrase` ở `title.folded` như phương án phụ.
- Dùng `match` hoặc `multi_match` nếu phrase không khớp nhưng vẫn có nhiều từ liên quan.

Cách này cần thử trên dữ liệu thật để tránh việc một query dài không có phrase vẫn bị bỏ mất kết quả. Cũng không nên mặc định phân tích tiếng Việt chỉ bằng `standard` tokenizer là đủ cho mọi ứng dụng pháp lý, y tế hoặc tìm kiếm chuyên ngành.

## 10. Trả về văn bản gốc và highlight

**Bảo toàn văn bản gốc** có ít nhất hai ý nghĩa:

1. **Không sửa trường gốc** trước khi lập chỉ mục; chuỗi Unicode có dấu được lưu vào `_source` như ứng dụng cung cấp (trừ khi ingest pipeline cố ý biến đổi).
2. **Không hiển thị term đã folding** như tên sản phẩm; giao diện đọc `_source.title` hoặc dữ liệu nguồn tương ứng.

Ví dụ chỉ lấy thông tin cần thiết:

```http
GET /vi_search_demo/_search
{
  "_source": ["product_id", "title", "description", "sku"],
  "query": {
    "match": {
      "title.folded": "ca phe sua da"
    }
  }
}
```

Document p-001 được trả về với `_source.title` có dấu, cho dù match xảy ra ở `title.folded`.

### 10.1. Highlight đa trường cần được kiểm thử

Với một highlighter có hỗ trợ `matched_fields` như **unified highlighter**, có thể thử yêu cầu gộp tín hiệu match của trường gốc và multi-field:

```http
GET /vi_search_demo/_search
{
  "query": {
    "multi_match": {
      "query": "ca phe sua da",
      "fields": ["title^4", "title.folded^1.5"]
    }
  },
  "highlight": {
    "fields": {
      "title": {
        "type": "unified",
        "matched_fields": ["title", "title.folded"],
        "number_of_fragments": 0
      }
    }
  }
}
```

Mục đích là nhận highlight **trên văn bản gốc** dù truy vấn có thể khớp ở nhánh đã folding. Tuy nhiên, highlighter có các quy tắc về trường nguồn, offsets, analyzer và khả năng kết hợp multi-fields phụ thuộc phiên bản/cấu hình. Hãy chạy thực tế với cả query có dấu/không dấu, kiểm tra có đoạn highlight nào xuất hiện và có bôi đúng vị trí hay không. **Không xem highlight là nguồn dữ liệu gốc**; luôn còn `_source.title` làm dữ liệu hiển thị.

Nếu dùng highlight HTML trong giao diện, cần có biện pháp xử lý dữ liệu không tin cậy, encode/escape phù hợp để tránh XSS. Không ghép thẳng các chuỗi HTML từ người dùng vào DOM mà bỏ qua kiểm soát đầu ra.

### 10.2. Nếu muốn lưu bản gốc ngoài Elasticsearch

Một hệ thống có thể lấy dữ liệu từ cơ sở dữ liệu giao dịch rồi đồng bộ vào Elasticsearch. Khi đó cơ sở dữ liệu nguồn vẫn là nơi giữ dữ liệu chính thức; Elasticsearch là bản chiếu phục vụ tìm kiếm. Dữ liệu text bị sửa ở nguồn sẽ cần đồng bộ lại. Đối với yêu cầu pháp lý hoặc audit, phải có chính sách lưu giữ riêng, không dựa vào `_source` như một hệ thống lưu trữ bất biến.

## 11. Unicode tiếng Việt: các tình huống không nên bỏ qua

Tiếng Việt có nhiều tổ hợp dấu và cách biểu diễn Unicode. Về mặt hình thức, hai chuỗi trông gần như giống nhau có thể được mã hóa bằng:

- **Dạng ký tự dựng sẵn** (*composed*), ví dụ một ký tự có dấu.
- **Dạng ký tự cơ sở + dấu kết hợp** (*decomposed*), ví dụ chuỗi gồm chữ cái rồi một hoặc nhiều combining marks.

Vì vậy, cần phân biệt:

1. **Chuẩn hóa Unicode** (như NFC/NFD) để thống nhất biểu diễn.
2. **Case folding/lowercasing** để giảm khác biệt hoa/thường.
3. **Accent folding** để tìm được khi không gõ dấu.
4. **Word segmentation** để nhận biết ranh giới từ tiếng Việt.
5. **Synonym expansion** để nối các cách nói cùng nghĩa.

Đây là **năm vấn đề khác nhau**. `asciifolding` không phải giải pháp tổng hợp cho tất cả.

### 11.1. Có nên chuẩn hóa Unicode trước khi ghi?

Nếu có nguồn dữ liệu với nhiều dạng Unicode, có thể áp dụng **chính sách chuẩn hóa có kiểm soát** ngay ở tầng ingest hoặc trong analyzer, tùy yêu cầu. Nhưng nếu nghiệp vụ cần giữ đúng từng ký tự ban đầu (ví dụ dữ liệu pháp lý, bản thảo người dùng), đừng ghi đè chuỗi gốc khi tạo bản chuẩn hóa. Hãy lưu bản gốc và lập chỉ mục một biểu diễn chuẩn hóa riêng.

Nếu dùng ICU analysis plugin/normalization filter hoặc một bộ tách từ tiếng Việt ngoài mặc định, hãy kiểm tra version/khả năng triển khai, mapping, cách khôi phục chỉ mục và bộ test trước khi đưa vào production. Không giả định plugin luôn có sẵn trên mọi cluster Elasticsearch.

### 11.2. Kiểm chứng `đ/Đ` và dấu kết hợp

Một bài kiểm tra đơn giản:

```http
POST /vi_search_demo/_analyze
{
  "analyzer": "vi_fold",
  "text": [
    "Đà Nẵng",
    "đèn bàn",
    "Cà phê",
    "Mã số"
  ]
}
```

Analyze API có thể nhận danh sách văn bản. Hãy ghi lại output trên phiên bản chạy thực tế, nhất là cách xử lý chữ `đ` và các chuỗi có dấu kết hợp từ nguồn dữ liệu. Nếu kết quả không phù hợp, bổ sung bước xử lý có kiểm chứng, thay vì tạo quy tắc thay thế mọi ký tự theo cảm tính.

### 11.3. Tên riêng cần chính sách ưu tiên khác nhau

Với truy vấn `“Hà Nội”`, tìm được `“Ha Noi”` là hữu ích. Nhưng với người dùng tên `“Mai”` và `“Mãi”`, quy tắc bỏ dấu có thể gộp nhiều cách viết khác nhau. Nếu hệ thống xác định danh tính người dùng, tài liệu pháp lý hoặc tên người chính thức, **không nên dùng khớp không dấu làm bằng chứng định danh duy nhất**. Hãy kết hợp ID, thuộc tính xác minh và quy trình nghiệp vụ.

## 12. `preserve_original`, multi-fields và normalizer khác nhau ra sao?

Có ba cơ chế dễ bị trộn lẫn:

### 12.1. `asciifolding.preserve_original: true`

Khi `asciifolding` có `preserve_original: true`, bộ lọc có thể phát ra cả token gốc và token đã folding theo quy tắc của Lucene. Ví dụ `“cà”` có thể tạo hai dạng `cà` và `ca` trong một luồng token. Cách này hữu ích trong một số bài toán recall.

Tuy nhiên:

- Có thêm term tại cùng vị trí hoặc tổ hợp token, cần kiểm tra tác động tới phrase/scoring.
- Hai dạng được đưa vào **cùng field**, nên khó điều chỉnh trọng số giữ dấu và không dấu một cách độc lập như multi-fields.
- Thay đổi analyzer index time có thể đòi reindex.

Vì mục tiêu của bài là **vừa tìm có/không dấu vừa chủ động ranking và giữ bản gốc**, multi-fields là chiến lược rõ ràng để bắt đầu.

### 12.2. Multi-fields

`title` và `title.folded` là **hai biểu diễn lập chỉ mục của cùng giá trị**. Mỗi field có analyzer riêng, điểm số riêng và có thể được boost riêng trong Query DSL. Dữ liệu gốc gửi từ client vẫn chỉ cần một khóa `title`.

### 12.3. Normalizer cho `keyword`

Normalizer áp dụng cho `keyword` và không tách một giá trị thành nhiều token. Có thể dùng normalizer để lowercase hoặc folding cho **nhu cầu exact-match đã chuẩn hóa**, nhưng không biến nó thành bộ phân tích toàn văn có nhiều term.

Ví dụ nếu muốn lookup mã theo cách không phân biệt hoa/thường, có thể thiết kế `sku.normalized` là `keyword` có normalizer lowercase. Nếu mã có ý nghĩa phân biệt hoa/thường, **không nên áp dụng normalization** chỉ để tiện tìm kiếm.

Chú ý: `title.sort` trong mapping demo chỉ lowercase chứ **không bỏ dấu**, nên giá trị xử lý không giống nhánh `title.folded`. Sort theo quy tắc ngôn ngữ tiếng Việt thực sự là một bài toán collation riêng.

## 13. Kết hợp synonyms, fuzzy và autocomplete mà không làm sai nghĩa

Đừng đánh đồng bốn mục tiêu:

| Mục tiêu | Cơ chế thường dùng | Ví dụ |
|---|---|---|
| Không phân biệt dấu | Accent folding | `cà phê` ↔ `ca phe` |
| Đồng nghĩa | Synonym rules / search-time synonym graph | `điện thoại` ↔ `smartphone` theo ngữ cảnh |
| Lỗi gõ | Fuzzy/matching và spell suggestion thích hợp | `laptpo` ↔ `laptop` |
| Tìm khi đang gõ | Search-as-you-type, prefix/edge n-gram | `dien th` → gợi ý `điện thoại` |

### 13.1. Synonyms nên được kiểm soát ở cấp nhu cầu

Ví dụ trên nhánh đã folding, quy tắc đồng nghĩa có thể liên hệ `dien thoai` với `smartphone` trong danh mục sản phẩm điện tử. Nhưng câu `“máy tính”` có thể có phạm vi khác nhau giữa công nghệ và các ngành khác. Search-time synonyms cho phép thay cách mở rộng truy vấn trong một số triển khai mà không phải ghi lại term ở toàn bộ document, song cần kiểm chứng cơ chế reload/update theo phiên bản.

Khi có đồng nghĩa nhiều token, `synonym_graph` thường phù hợp ở search time hơn một bộ lọc đồng nghĩa đơn giản cho truy vấn phrase. Cần kiểm tra **thứ tự lowercasing/folding/synonym**: quy tắc synonym phải tương thích với token đầu vào, và stopword có thể phá một cụm nhiều từ.

### 13.2. Fuzzy không đồng nghĩa với accent folding

Fuzzy query dựa trên độ sai khác của token sau phân tích theo ngữ nghĩa của query. Nó có thể giúp tìm lỗi gõ, nhưng:

- Có thể làm tăng số ứng viên và chi phí truy vấn.
- Không phải công cụ thay thế thiết kế analyzer có dấu/không dấu.
- Dễ đưa vào kết quả khác nghĩa với các từ ngắn sau bỏ dấu.
- Cần hạn chế độ mở rộng, ngưỡng và kiểm thử theo độ dài term.

### 13.3. Autocomplete cần analyzer riêng

Nếu lập chỉ mục các tiền tố bằng edge n-gram, thường nên phân biệt analyzer **index time** và **search time** để truy vấn không bị tách thành nhiều tiền tố như dữ liệu lưu. Cũng cần quyết định hỗ trợ có dấu/không dấu trên nhánh gợi ý hay không. Đây là bài toán khác với full-text search truyền thống; không nên thay thế analyzer chính chỉ vì muốn autocomplete.

## 14. Đánh giá chất lượng: test cả recall lẫn precision

Chỉ thấy query `ca phe` trả về p-001 là chưa đủ. Cần một tập truy vấn đại diện cho dữ liệu và nhu cầu thực:

| Nhóm kiểm thử | Query | Kỳ vọng cần kiểm tra |
|---|---|---|
| Có dấu chuẩn | `cà phê sữa đá` | Tài liệu liên quan đúng chính tả được ưu tiên |
| Không dấu | `ca phe sua da` | Tìm được dữ liệu có dấu mà không xóa dấu khi hiển thị |
| Một phần câu | `ca phe` | Không quá nhiều kết quả sai vì OR trên token rời |
| Từ nhạy nghĩa | `ma`, `má`, `mã` | Đánh giá false positive sau folding |
| Chữ `đ/Đ` | `den ban`, `Đèn bàn` | Nhánh folding thực sự xử lý như mong muốn |
| Chữ hoa/thường | `CA PHE` | Nhánh lowercase hoạt động |
| Tên riêng | `Đà Lạt`, `Da Lat` | Đúng đối tượng, không gộp sai định danh |
| SKU | `CF-001` | Chỉ đối sánh mã thích hợp |
| Query quoted/phrase | `"ca phe sua da"` | Kiểm tra vị trí và tính liên tiếp của token |
| Unicode tổ hợp | Chuỗi NFC/NFD cùng cách hiển thị | Kết quả ổn định theo chính sách chuẩn hóa |
| Lỗi gõ | `cafe`, `cà fê` | Tách rõ nhu cầu synonym/fuzzy ngoài folding |
| Đầu vào bất thường | Dấu câu, emoji, ký tự rất dài | Không gây truy vấn mở rộng không kiểm soát |

Gợi ý quy trình:

1. Chọn ít nhất 30–100 query từ logs đã được xử lý bảo mật/thông tin cá nhân, hoặc dựng tập giả lập theo các trường hợp trọng yếu.
2. Định nghĩa top hits mong muốn và các hit **không được trả** cho từng query.
3. Chạy cấu hình chỉ giữ dấu để có baseline.
4. Chạy cấu hình multi-fields giữ dấu + folding.
5. So sánh **Recall@K**, **Precision@K**, **MRR** hoặc **nDCG** nếu đã có relevance judgments.
6. Kiểm tra độ trễ p50/p95, tải CPU, index size và tốc độ indexing.
7. Điều chỉnh boost và quy tắc trước khi triển khai.

Không dùng một con số boost hoặc một bảng điểm BM25 cố định từ dữ liệu mẫu để dự đoán ranking của production. Statistics về term thay đổi khi corpus lớn lên.

## 15. Hiệu năng và thiết kế vận hành

Multi-fields có lợi cho khả năng tìm kiếm nhưng vẫn phát sinh chi phí:

- **Indexing:** cùng chuỗi phải chạy qua nhiều analyzer và ghi nhiều trường tìm kiếm.
- **Lưu trữ:** thêm inverted index/postings; `keyword` subfield có thể sinh doc values phục vụ sort/aggregation.
- **Query:** `multi_match` trên nhiều field có thể tạo thêm clause và công việc chấm điểm.
- **Highlight:** có thể cần xử lý offsets, phân tích lại hoặc đọc dữ liệu; phải đo chi phí ở trang kết quả lớn.
- **Maintenance:** thay analyzer index time có thể yêu cầu tạo index mới/reindex.

Một số nguyên tắc:

| Vấn đề | Gợi ý |
|---|---|
| Query trả quá nhiều hits không liên quan | Hạn chế OR quá rộng; thử phrase/`minimum_should_match`/filter |
| Query dài + nhiều multi-fields | Giới hạn chiều dài input và số field, đo latency/profiler |
| Quá nhiều field phân tích | Chỉ tạo các nhánh thực sự được dùng |
| Document có trường tên cực dài | Cân nhắc giới hạn `keyword.ignore_above`, không ảnh hưởng `text` tương ứng |
| Sort không đúng tiếng Việt | Đánh giá collation riêng, đừng dùng folding như giải pháp sort |
| Query không dấu làm giảm precision | Giữ nhánh chính có dấu, tăng boost hợp lý và đánh giá theo nhóm query |
| Dữ liệu tiếng Việt nhiều nguồn | Chuẩn hóa đầu vào có kiểm chứng, lưu bản gốc độc lập |
| Nâng cấp Elasticsearch/analyzer | Chạy lại bộ `_analyze` và regression queries |

### 15.1. Dùng Profile và Explain API

```http
GET /vi_search_demo/_search
{
  "profile": true,
  "query": {
    "multi_match": {
      "query": "ca phe",
      "fields": ["title^4", "title.folded^1.5"]
    }
  }
}

GET /vi_search_demo/_explain/p-001
{
  "query": {
    "multi_match": {
      "query": "ca phe",
      "fields": ["title^4", "title.folded^1.5"]
    }
  }
}
```

`profile` giúp quan sát các thành phần query và thời gian thực thi; `_explain` cho biết một document khớp như thế nào và đóng góp scoring ra sao. Hai công cụ có overhead và không thay thế benchmark thực tế. Nếu p-001 chưa khớp, `_explain` cũng có thể giúp chỉ ra các term/nhánh liên quan trong bối cảnh query.

## 16. Thay đổi analyzer: vì sao có khi phải reindex?

Tài liệu cũ đã được lập chỉ mục theo analyzer cũ sẽ **không tự có các term mới** nếu bạn đổi analyzer index time. Ví dụ một index ban đầu chỉ có `title` giữ dấu; việc thêm `title.folded` vào mapping hiện có không làm mọi document cũ tự động được lập chỉ mục ngay vào subfield mới.

### 16.1. Hướng an toàn: tạo index phiên bản mới

1. Đọc mapping/settings hiện hành và xác định trường cần thay.
2. Tạo `vi_products_v2` với mapping multi-fields mới.
3. Chạy reindex hoặc xây dựng lại dữ liệu từ nguồn chính thức.
4. Kiểm tra document count, sample `_source`, `_analyze`, search có dấu/không dấu, sorting và aggregation.
5. Xử lý dữ liệu phát sinh trong khi reindex: kiểm soát writer, đồng bộ chênh lệch hoặc replay sự kiện theo version.
6. Chuyển alias logic sang index mới trong một request, giám sát độ trễ và tỷ lệ lỗi.
7. Giữ khả năng rollback rồi mới áp dụng retention/xóa index cũ theo runbook.

Một ví dụ gọi reindex **chỉ khi index nguồn và index đích đã được tạo đúng**, trong môi trường thử nghiệm:

```http
POST /_reindex?wait_for_completion=true
{
  "source": {
    "index": "vi_products_v1"
  },
  "dest": {
    "index": "vi_products_v2"
  }
}
```

`_reindex` sao chép document qua API, **không tự sao chép toàn bộ mapping/settings** và không đảm bảo không mất cập nhật khi writers vẫn chạy. Phải cấu hình index đích **trước** và kiểm soát tính nhất quán trong lúc chuyển đổi.

### 16.2. Chuyển alias đọc

Giả sử alias `vi_products_search` đang trỏ `vi_products_v1`, index `vi_products_v2` đã được kiểm chứng:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "vi_products_v1",
        "alias": "vi_products_search"
      }
    },
    {
      "add": {
        "index": "vi_products_v2",
        "alias": "vi_products_search"
      }
    }
  ]
}
```

Đây là thay đổi ánh xạ alias, **không xóa index cũ**. Nếu alias còn dùng để ghi, cần thiết kế riêng write target và `is_write_index` phù hợp; không giả định đổi alias đọc cũng tự giải quyết vấn đề ghi/song song.

### 16.3. Khi nào có thể chỉ đổi search analyzer?

Thay đổi cách **phân tích query** có thể linh hoạt hơn thay đổi term đã index. Một số phiên bản/cấu hình cho phép cập nhật `search_analyzer` trong giới hạn mapping hoặc quản lý search-time synonyms bằng cơ chế reload. Tuy nhiên các analyzer/filter mới, bộ đồng nghĩa và tính năng reload có ràng buộc riêng; không nên áp một quy trình chung cho mọi cluster.

**Quy tắc:** muốn thay đổi *term thực sự đã index* thì phải có chiến lược reindex. Muốn thay đổi *query-time interpretation*, hãy kiểm tra khả năng update/reload theo đúng phiên bản và luôn chạy regression test.

## 17. Tích hợp Java và Spring Data Elasticsearch

Phía ứng dụng, cần giữ **văn bản gốc do người dùng nhập** và gửi cùng query đến Elasticsearch; analyzer được lựa chọn bởi mapping của từng field.

Ví dụ Elasticsearch Java API Client theo kiểu builder (minh họa cho dòng 8.x tương thích):

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class VietnameseSearchService {
    private final ElasticsearchClient client;

    public VietnameseSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> search(String userText) throws IOException {
        String query = userText == null ? "" : userText.strip();
        if (query.isEmpty() || query.length() > 200) {
            throw new IllegalArgumentException("Search text is empty or too long");
        }

        return client.search(s -> s
                .index("vi_search_demo")
                .size(20)
                .query(q -> q.multiMatch(m -> m
                        .query(query)
                        .fields("title^4", "title.folded^1.5",
                                "description^2", "description.folded"))),
                ProductDocument.class);
    }
}
```

`ProductDocument` là DTO do ứng dụng tự định nghĩa với các trường phù hợp của `_source`; cần tạo lớp này trong dự án khi triển khai. Cách đặt dependency, HTTP transport và tên phương thức có thể khác tùy phiên bản Java client/Spring Data Elasticsearch.

Các nguyên tắc quan trọng:

- **Đừng tự bỏ dấu trên trường `title` trước khi gửi document** nếu muốn bảo toàn văn bản gốc. Multi-fields thực hiện việc chuẩn hóa ở index.
- Đừng cố viết Java utility xóa dấu cho user query rồi chỉ gửi duy nhất query đã biến đổi, vì như vậy mất tín hiệu “người dùng đã gõ đúng dấu”.
- Giữ chính sách input validation, giới hạn chiều dài query và loại query được phép; không ghép đầu vào không tin cậy thành một biểu thức `query_string` tùy ý.
- Nếu ghi nhật ký query để đánh giá, áp dụng chính sách dữ liệu cá nhân, giới hạn lưu giữ và che thông tin nhạy cảm.
- Với Spring Data Elasticsearch, dùng cơ chế Query DSL/native query tương thích phiên bản để gọi các field `title`/`title.folded`; nghiệp vụ không cần tự biết chi tiết Lucene postings.

Trong trường hợp kết quả tìm kiếm được dùng để ra quyết định giao dịch quan trọng, hãy xác minh lại thuộc tính nghiệp vụ ở nguồn dữ liệu chính thức; full-text search không tự cung cấp các bảo đảm giao dịch của database nguồn.

## 18. Các lỗi thiết kế thường gặp

**Lỗi 1 — Ghi đè tên gốc bằng tên không dấu.** Sau này không thể hiển thị đúng `“Cà phê sữa đá”` nếu chỉ lưu `“ca phe sua da”` mà không có bản gốc khác.

**Lỗi 2 — Chỉ dùng một field đã folding rồi yêu cầu ranking chính tả tốt.** Mất tín hiệu phân biệt dấu ở trường text. Nên dùng các nhánh riêng và benchmark boost.

**Lỗi 3 — Nhầm `_source` với inverted index.** `_source` giữ JSON để trả về, còn analyzer tạo term cho tìm kiếm. Giữ `_source` không có nghĩa mọi cách viết sẽ tự khớp.

**Lỗi 4 — Dùng `term` trên `text` để tìm câu tiếng Việt.** `term` không thực hiện text analysis như `match`; cần query phù hợp và mapping đúng.

**Lỗi 5 — Dùng analyzer text bỏ dấu cho SKU và ID.** Mã định danh cần được xử lý như dữ liệu exact hoặc bằng normalizer có chủ đích.

**Lỗi 6 — Coi bỏ dấu là đồng nghĩa hoặc sửa lỗi gõ.** Accent folding không hiểu nghĩa câu, không thay thế synonym, fuzzy, tokenizer ngôn ngữ hay semantic search.

**Lỗi 7 — Quên kiểm tra `đ/Đ` và Unicode tổ hợp.** Một phép biến đổi chưa được test với dữ liệu thực tế có thể làm hai cách viết không còn tương thích.

**Lỗi 8 — Dùng `minimum_should_match` sai cấp.** `bool.minimum_should_match: 1` có nghĩa một nhánh should khớp, không phải một tỷ lệ token cần khớp trên mọi field.

**Lỗi 9 — Đo boost bằng dataset chỉ vài document.** BM25 phụ thuộc thống kê corpus; ranking khi có hàng triệu document có thể khác.

**Lỗi 10 — Kỳ vọng `_source` bị biến đổi theo analyzer.** Multi-fields không viết thêm `title.folded` vào JSON nguồn. Nếu ứng dụng cần xuất tên không dấu, hãy chuẩn hóa ở tầng hiển thị/cơ chế phù hợp nhưng vẫn giữ dữ liệu gốc.

**Lỗi 11 — Tưởng thêm multi-field lập tức áp dụng cho document cũ.** Index cũ cần được cập nhật/reindex để có term tương ứng trong subfield mới.

**Lỗi 12 — Bỏ qua kiểm thử highlight.** Match ở subfield đã folding không đảm bảo mọi highlighter luôn tô đúng văn bản gốc ở mọi cấu hình; cần xác minh và có fallback.

**Lỗi 13 — Dùng nhánh không dấu như bằng chứng định danh.** Tên người, địa danh, mã định danh và dữ liệu nhạy nghĩa phải có chính sách đối sánh/xác minh nghiêm ngặt hơn tìm kiếm hàng hóa thông thường.

## 19. Bài tập thực hành

### Bài 1 — Xác minh văn bản gốc

Tạo `vi_search_demo` như phần 5, ghi document p-001 rồi dùng `GET /_doc/id`. Kiểm tra `_source.title` và so sánh nó với kết quả `_analyze` của `vi_fold`.

**Kết quả mong đợi:** văn bản gốc vẫn chứa dấu; token dùng để tìm không dấu được tạo ở chỉ mục khác, không thay đổi JSON đã lưu.

### Bài 2 — Truy vấn theo hai chiều

Chạy `multi_match` cho cả `“cà phê sữa đá”` và `“ca phe sua da”`. Ghi `_id`, thứ tự hits và score. Thay boost ở `title` và `title.folded`, quan sát sự khác biệt.

**Kết quả mong đợi:** có thể tìm document dù dấu ở query và dữ liệu khác nhau; score phụ thuộc nhiều tín hiệu chứ không chỉ boost.

### Bài 3 — Đo false positives

Thêm document thử nghiệm chứa các từ `ma`, `má`, `mã` trong ngữ cảnh khác nhau. Tìm bằng từng query có dấu và không dấu, so sánh nhánh giữ dấu với nhánh folded.

**Kết quả mong đợi:** mô tả rõ việc tăng recall có thể làm kết quả cùng token folding bị lẫn; đề xuất điều chỉnh boost/filter.

### Bài 4 — Kiểm tra exact SKU

So sánh `term sku=CF-001` và `match title=ca phe`. Cố gắng bỏ dấu/đổi chữ của SKU và xem kết quả. Nêu lý do không dùng cùng analyzer cho cả hai.

**Kết quả mong đợi:** phân biệt exact lookup với full-text search.

### Bài 5 — Phrase và highlight

Tìm `“ca phe sua da”` trên `title.folded` bằng `match_phrase`; sau đó thêm `matched_fields` cho highlight. Kiểm tra đoạn hiển thị có giữ dấu và bôi đúng phần mong muốn không.

**Kết quả mong đợi:** hiểu vị trí token, sự khác biệt giữa match và kết quả hiển thị, và giới hạn cần kiểm thử của highlighter.

### Bài 6 — Unicode và chữ `đ`

Thử `_analyze` trên `“Đà Nẵng”`, `“đèn bàn”`, `“Mã số”` ở hai analyzer, bổ sung biến thể chuỗi Unicode từ nguồn thử nghiệm. Ghi chính xác output theo phiên bản Elasticsearch.

**Kết quả mong đợi:** không dựa vào giả định mà xác nhận khả năng folding, đề xuất chính sách normalization khi cần.

### Bài 7 — Benchmark truy vấn

Trên dataset thử nghiệm đủ lớn và có nguồn đánh giá, so sánh query chỉ có `title` với query kết hợp `title.folded`. Thu thập Recall@K, Precision@K, p95 latency và dung lượng index.

**Kết quả mong đợi:** biết quyết định đa trường bằng chất lượng tìm kiếm **và** chi phí vận hành, không dựa duy nhất vào một lần query thành công.

### Bài 8 — Kế hoạch reindex có rollback

Giả định production hiện chỉ có analyzer giữ dấu. Lập kế hoạch thêm multi-fields, tạo index phiên bản mới, reindex, kiểm tra search có dấu/không dấu, đồng bộ writer trong lúc cutover và chuyển alias.

**Kết quả mong đợi:** xác định rõ vì sao không thể chỉ sửa mapping rồi coi mọi document cũ đã có term folded.

## 20. Câu hỏi tự kiểm tra

1. Vì sao tìm không dấu và giữ nguyên văn bản gốc là hai yêu cầu khác nhau?
2. `_source.title` khác gì `title` và `title.folded` trong Lucene index?
3. Mục đích của `lowercase` và `asciifolding` khác nhau thế nào?
4. Tại sao không nên dùng một field folding duy nhất nếu muốn ưu tiên chính tả gốc?
5. Multi-fields có làm JSON `_source` chứa thêm `title.folded` không?
6. Vì sao query không dấu `“ca phe”` có thể tìm ra document `“Cà phê”`?
7. Tại sao query `“cà phê”` có thể xếp hạng khác query `“ca phe”`?
8. `term title.raw` và `match title.folded` khác nhau ở mục đích nào?
9. `match_phrase` phụ thuộc những thông tin gì ngoài chuỗi token?
10. Vì sao `“ma”`, `“má”`, `“mã”` là ví dụ quan trọng khi đánh giá precision?
11. `preserve_original: true` trong `asciifolding` có ưu/nhược điểm gì so với multi-fields?
12. Tại sao `keyword.normalizer` không thay thế một analyzer full-text?
13. Accent folding có sửa lỗi gõ và tìm từ đồng nghĩa không?
14. Vì sao phân đoạn từ tiếng Việt là bài toán khác bỏ dấu?
15. Khi dùng highlight trên trường đã folding, cần kiểm tra điều gì?
16. Tại sao cần đánh giá ký tự `đ/Đ` và biểu diễn Unicode tổ hợp?
17. Khi thêm multi-field sau khi đã có dữ liệu, vì sao thường cần reindex?
18. Cách nào giúp chuyển index cũ sang mapping mới mà vẫn có đường rollback?
19. Vì sao phải đo cả relevance và query latency khi thêm nhiều field?
20. Trong nghiệp vụ nào không được dùng khớp không dấu làm bằng chứng định danh duy nhất?

## 21. Tổng kết và hướng học tiếp

Một thiết kế tìm kiếm tiếng Việt đáng tin cậy **không đánh đổi văn bản gốc lấy khả năng tìm không dấu**. Thay vào đó, hãy giữ `_source` chứa chuỗi gốc, lập chỉ mục bằng nhánh `text` giữ dấu cùng nhánh `text` folding, dùng `keyword` cho giá trị cần đối sánh chính xác, và kết hợp các trường trong Query DSL với trọng số được kiểm thử.

Từ bài này có thể học sâu hơn về **analyzer tiếng Việt**, token graph, synonym theo ngữ cảnh, search-as-you-type, fuzzy matching, relevance scoring/BM25, highlighting, reindex và alias cutover, rồi kết hợp lexical search với vector search khi nghiệp vụ yêu cầu hiểu nghĩa. Dù triển khai bằng REST, Java API Client hay Spring Data Elasticsearch, tiêu chuẩn thành công vẫn là: **tìm đúng nội dung có dấu/không dấu, không làm mất bản gốc, và giữ hiệu năng cùng chất lượng kết quả đo lường được**.

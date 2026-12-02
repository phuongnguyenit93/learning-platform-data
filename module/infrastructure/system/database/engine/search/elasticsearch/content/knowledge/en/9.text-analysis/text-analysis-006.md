# Chuẩn hóa keyword bằng normalizer

## 1. Tại sao phải chuẩn hóa trường keyword?

Trong chương **Phân tích văn bản** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, chúng ta đã tiếp cận cách Elasticsearch biến dữ liệu document thành cấu trúc có thể tìm kiếm. Khi học mapping, analyzer, Query DSL và relevance scoring, một câu hỏi thường xuất hiện: **nếu trường không phải văn bản toàn phần, Elasticsearch chuẩn hóa giá trị của nó bằng cách nào?**

Hãy xét ba document sản phẩm:

```json
{"sku":"CF-001","brand":"Cà Phê Việt","category":"ĐỒ UỐNG"}
{"sku":"CF-002","brand":"Ca Phe Viet","category":"đồ uống"}
{"sku":"CF-003","brand":"CÀ PHÊ VIỆT","category":"Đồ Uống"}
```

Về mục đích của một hệ thống tìm kiếm sản phẩm, cả ba giá trị `brand` có thể được xem là cùng một nhãn thương hiệu, còn `category` chỉ khác chữ hoa/chữ thường. Nhưng nếu lập chỉ mục các chuỗi bằng `keyword` thông thường, chúng là những giá trị khác nhau:

- `"Cà Phê Việt"` khác `"Ca Phe Viet"` do dấu tiếng Việt.
- `"CÀ PHÊ VIỆT"` khác `"Cà Phê Việt"` do chữ hoa/chữ thường.
- `"ĐỒ UỐNG"` khác `"đồ uống"` nếu so khớp chính xác bằng các byte/term đã được lập chỉ mục.

Ta muốn lọc theo nhãn chuẩn và gộp thống kê mà **không tách thương hiệu thành các từ độc lập**. Đây là tình huống thích hợp cho **normalizer**.

**Normalizer** là cơ chế chuẩn hóa **một giá trị duy nhất của trường `keyword` thành một token duy nhất** trước khi đưa vào chỉ mục và khi xử lý một số truy vấn tìm kiếm trên trường ấy. Normalizer có thể áp dụng các bước như chuyển chữ thường và bỏ dấu, nhưng **không dùng tokenizer để chia chuỗi thành nhiều token**.

Trong ví dụ trên, một normalizer có thể biến:

```text
"Cà Phê Việt"  ─┐
"Ca Phe Viet"   ├──> "ca phe viet"
"CÀ PHÊ VIỆT"  ─┘
```

Điều đó làm thay đổi cách tìm kiếm chính xác, lọc, bucket aggregation và sort. Đồng thời, nó có thể làm **mất phân biệt** giữa hai giá trị vốn khác nhau trong nghiệp vụ. Vì vậy, normalizer cần được thiết kế như một **quy tắc dữ liệu**, không chỉ là mẹo giảm số lần query lỗi.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `analyzer` của trường `text` và `normalizer` của trường `keyword`.
2. Cấu hình normalizer bằng `analysis.normalizer` và gán vào mapping.
3. Dùng `lowercase`, `asciifolding` và mapping char filter một cách có chủ đích.
4. Kiểm tra kết quả normalizer bằng Analyze API.
5. Quan sát ảnh hưởng lên `term` query, `terms` aggregation, `sort` và multi-fields.
6. Hiểu sự khác biệt giữa giá trị trong `_source` và giá trị đã được lập chỉ mục.
7. Nhận biết va chạm dữ liệu, giới hạn tiếng Việt, tác động lên SKU/ID và phương án thay đổi mapping.
8. Đánh giá normalizer trong thiết kế ứng dụng Java/Spring Data Elasticsearch.

## 2. Analyzer và normalizer: giống ở mục đích, khác ở đầu ra

Elasticsearch dùng **analysis** để biến chuỗi đầu vào thành những đơn vị có thể tra cứu trong chỉ mục Lucene. Với trường `text`, một analyzer thường gồm các giai đoạn:

```mermaid
flowchart LR
    A["Chuỗi đầu vào"] --> B["Character filters"]
    B --> C["Tokenizer"]
    C --> D["Token filters"]
    D --> E["Một hoặc nhiều token"]
```

Ví dụ với chuỗi `"Tai nghe Bluetooth"`, một analyzer dùng cơ chế tách từ có thể sinh ra các token như `tai`, `nghe`, `bluetooth`. Điều này phù hợp với **tìm kiếm toàn văn** bằng `match`, `multi_match` hoặc các truy vấn cần đánh giá mức liên quan của từ.

Normalizer có pipeline ngắn hơn:

```mermaid
flowchart LR
    A["Một giá trị keyword"] --> B["Character filters (nếu có)"]
    B --> C["Token filters phù hợp"]
    C --> D["Đúng một token chuẩn hóa"]
```

Normalizer **không có tokenizer tùy chỉnh** như analyzer: cả giá trị vẫn là một đơn vị. Chuỗi `"Tai nghe Bluetooth"` có thể thành `"tai nghe bluetooth"`, chứ không thành ba token riêng biệt.

| Tiêu chí | `analyzer` trên `text` | `normalizer` trên `keyword` |
| --- | --- | --- |
| Mục đích chính | Chia và chuẩn hóa văn bản để full-text search | Chuẩn hóa toàn bộ giá trị để exact matching và các thao tác keyword |
| Tokenizer | Có, quyết định cách chia từ | Không khai báo tokenizer; phải giữ đầu ra một token |
| Số token đầu ra | Có thể 0, 1 hoặc nhiều token | Một token theo thiết kế normalizer hợp lệ |
| Ví dụ đầu vào | `"Tai nghe Bluetooth"` | `"Tai nghe Bluetooth"` |
| Ví dụ đầu ra | `tai`, `nghe`, `bluetooth` | `"tai nghe bluetooth"` |
| Mapping field | `"type": "text"` | `"type": "keyword"` |
| Truy vấn điển hình | `match`, `multi_match`, phrase query | `term`, `terms`, lọc chính xác, aggregation, sort |
| Chi phí và tác động | Inverted index theo nhiều token, relevance | Giá trị keyword chuẩn hóa được dùng cho tra cứu và thường cả doc values |
| Hợp với | Tên/mô tả cần tìm theo từ | Danh mục, thương hiệu, nhãn, trạng thái hoặc chuỗi cần xem như một giá trị |

**Không sử dụng normalizer để giải quyết bài toán tách từ tiếng Việt, stemming, stopword hay synonym nhiều token.** Các nhu cầu đó thuộc thiết kế analyzer/full-text search hoặc pipeline chuẩn hóa trước khi lập chỉ mục.

### 2.1. Một từ khóa nhiều từ vẫn là một keyword

Giả sử `brand = "Cà Phê Việt"` được normalizer chuyển thành `"ca phe viet"`:

- Query `term` với **toàn chuỗi chuẩn hóa** có thể khớp.
- Query `term` chỉ với `"phe"` sẽ không khớp toàn bộ keyword.
- Nếu cần tìm riêng từ “phê”, phải dùng một trường `text` thích hợp hoặc chiến lược khác.

Sự khác biệt này rất quan trọng: **bỏ dấu không có nghĩa tìm kiếm toàn văn**.

### 2.2. Một document có thể cần cả hai cách nhìn

Tên sản phẩm `"Tai nghe không dây"` có thể cần:

- `display_name` kiểu `text` để tìm các token liên quan.
- `display_name.exact` kiểu `keyword` có normalizer để so sánh/gom nhóm toàn chuỗi.

Đây là lý do Elasticsearch hỗ trợ **multi-fields**: một giá trị trong `_source` được lập chỉ mục bằng nhiều cách tùy nhu cầu truy vấn.

## 3. Normalizer hoạt động ở những thời điểm nào?

Với một trường `keyword` có normalizer, quá trình lưu và tìm kiếm có thể hình dung như sau:

```mermaid
flowchart TB
    IN["JSON: brand = Cà Phê Việt"] --> N["Normalizer: ca phe viet"]
    N --> IDX["Lucene indexed term"]
    N --> DV["Doc values cho keyword"]
    IN --> SRC["_source: giữ giá trị JSON ban đầu"]
    Q["term query: CÀ PHÊ VIỆT"] --> N2["Chuẩn hóa giá trị truy vấn"]
    N2 --> IDX
    IDX --> H["Trả document khớp"]
    SRC --> H
```

Các điểm quan trọng:

- **Lúc lập chỉ mục:** normalizer biến giá trị field thành dạng chuẩn để indexing và các cấu trúc giá trị trường tương ứng.
- **Lúc tìm kiếm:** Elasticsearch cũng có thể chuẩn hóa giá trị truy vấn khi dùng những API/query phù hợp với keyword, chẳng hạn `term` hoặc query parser liên quan.
- **Trong `_source`:** JSON nguồn vẫn giữ giá trị đã gửi, trừ khi ứng dụng/pipeline đã chủ động biến đổi hoặc cấu hình lưu nguồn thay đổi.
- **Aggregation và sort:** thường làm việc với giá trị indexed/doc values đã chuẩn hóa của trường keyword.
- **Không phải mọi query đều có cùng luật chuẩn hóa:** wildcard, regexp, script hoặc xử lý bên ngoài Elasticsearch có semantics riêng. Cần thử trực tiếp trên phiên bản/query sử dụng thay vì suy luận rằng tất cả đều giống `term`.

Ví dụ: `_source.brand` có thể vẫn là `"CÀ PHÊ VIỆT"` nhưng bucket trong `terms` aggregation trên `brand` có key `"ca phe viet"`. Đây là **hành vi mong đợi**, không phải dấu hiệu Elasticsearch đã làm sai dữ liệu nguồn.

## 4. Các phép chuẩn hóa thường dùng

### 4.1. Chuyển chữ thường bằng `lowercase`

`lowercase` chuyển những chữ cái viết hoa được hỗ trợ thành chữ thường:

```text
"Audio"      -> "audio"
"AUDIO"      -> "audio"
"ĐỒ UỐNG"    -> "đồ uống"
"đồ uống"    -> "đồ uống"
```

Chuyển chữ thường **không đồng nghĩa bỏ dấu**. `"Cà Phê"` và `"Ca Phe"` vẫn khác nhau nếu chỉ dùng `lowercase`.

### 4.2. Bỏ dấu bằng `asciifolding`

`asciifolding` xử lý nhiều ký tự Unicode có dấu hoặc biểu diễn mở rộng để cho dạng gần với ASCII:

```text
"Café"       -> "Cafe"
"Cà Phê"     -> "Ca Phe"
"ÂM THANH"   -> "AM THANH"
```

Khi kết hợp với `lowercase`:

```text
"CÀ PHÊ"     -> "ca phe"
"Ca Phe"     -> "ca phe"
"Café"       -> "cafe"
```

**Lưu ý quan trọng với tiếng Việt:** cách chuyển ký tự đặc biệt như `đ`/`Đ` cần được kiểm chứng trên bộ lọc và phiên bản thực tế; không nên mặc định rằng một cấu hình folding bất kỳ sẽ chuyển tất cả chữ cái theo đúng quy ước nghiệp vụ. Nếu muốn quy tắc rõ ràng `đ → d` và `Đ → D`, có thể bổ sung **mapping character filter** như trong ví dụ bên dưới.

### 4.3. Character filter để xử lý trường hợp đặc biệt

Một **mapping char filter** có thể thay một chuỗi ký tự đầu vào bằng chuỗi khác trước token filters:

```text
"Đà Nẵng"  ->  "Da Nang"  ->  "da nang"
  mapping       folding      lowercase
```

Trong normalizer, char filter cần phù hợp với yêu cầu vẫn tạo ra **một token**. Không phải bất kỳ bộ lọc nào dùng trong analyzer cũng hợp lệ trong normalizer.

### 4.4. Va chạm sau chuẩn hóa là rủi ro dữ liệu

`asciifolding` có thể làm những từ **khác nghĩa** trùng nhau:

```text
"ma"  ─┐
"má"  ─┤
"mà"  ─┼──> "ma"
"mạ"  ─┘
```

Điều đó có thể hợp lý khi xây bộ lọc tìm kiếm không dấu nhưng **không hợp lý** với mã định danh pháp lý, từ khóa có dấu phân biệt ý nghĩa hoặc giá trị cần tính chính xác tuyệt đối.

**Normalizer không phải công cụ kiểm tra một giá trị có hợp lệ về mặt nghiệp vụ.** Trước khi quyết định folding, cần trả lời: hai giá trị chỉ khác dấu/case có thật sự phải được xem là cùng một thực thể hay không?

## 5. Tạo custom normalizer trong Elasticsearch

Hãy dựng một index thực hành tên `products-normalizer-lab`. Ta định nghĩa hai normalizer để so sánh:

- `lower_only`: chỉ chuyển chữ thường.
- `fold_vi`: thay `đ/Đ` theo quy tắc đã chọn, chuyển chữ thường và bỏ dấu bằng `asciifolding`.

Các normalizer được khai báo dưới `settings.analysis.normalizer`, rồi tham chiếu bởi thuộc tính `normalizer` của trường `keyword` trong mapping.

```http
PUT /products-normalizer-lab
{
  "settings": {
    "analysis": {
      "char_filter": {
        "vi_d_mapping": {
          "type": "mapping",
          "mappings": [
            "Đ => D",
            "đ => d"
          ]
        }
      },
      "normalizer": {
        "lower_only": {
          "type": "custom",
          "filter": ["lowercase"]
        },
        "fold_vi": {
          "type": "custom",
          "char_filter": ["vi_d_mapping"],
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "brand": {
        "type": "keyword",
        "normalizer": "fold_vi",
        "fields": {
          "case_only": {
            "type": "keyword",
            "normalizer": "lower_only"
          },
          "verbatim": {
            "type": "keyword"
          }
        }
      },
      "category": {
        "type": "keyword",
        "normalizer": "lower_only"
      },
      "display_name": {
        "type": "text",
        "fields": {
          "exact": {
            "type": "keyword",
            "normalizer": "fold_vi",
            "ignore_above": 256
          }
        }
      },
      "price": {
        "type": "long"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

### 5.1. Giải thích thiết kế

| Field | Mapping | Ý định |
| --- | --- | --- |
| `sku` | `keyword`, không normalizer | Giữ nguyên mã sản phẩm phục vụ khớp chính xác |
| `brand` | `keyword` với `fold_vi` | Cho phép lọc/gom thương hiệu không phân biệt hoa/thường và nhiều dạng dấu |
| `brand.case_only` | Multi-field `keyword` với `lower_only` | Bỏ phân biệt hoa/thường nhưng giữ dấu |
| `brand.verbatim` | Multi-field `keyword` không normalizer | So khớp chính xác giá trị gốc |
| `category` | `keyword` với `lower_only` | Gom các nhãn danh mục chỉ khác case |
| `display_name` | `text` | Tìm kiếm toàn văn bằng analyzer |
| `display_name.exact` | Multi-field `keyword` với `fold_vi` | Lọc/sort theo toàn tên sản phẩm đã chuẩn hóa |
| `price` | `long` | Lọc và aggregation trên số, không dùng normalizer |
| `created_at` | `date` | Lọc/sắp xếp thời gian, không dùng normalizer |

Cùng một chuỗi `brand` được lập chỉ mục theo **ba cách**. Ta không cần gửi thêm ba trường vào `_source`. Đổi lại, mỗi multi-field bổ sung dữ liệu lập chỉ mục và một phần chi phí lưu trữ. Chỉ tạo các biến thể thực sự được truy vấn.

`dynamic: "strict"` chỉ nhằm giữ cấu trúc bài lab rõ ràng: trường mới ngoài mapping sẽ bị từ chối. Nó độc lập với chức năng normalizer.

### 5.2. Vì sao normalizer gắn với keyword chứ không phải text?

Nếu `display_name` là `text`, thuộc tính `analyzer` mới là cách cấu hình phân tích văn bản. Không khai báo `normalizer` trực tiếp trên `display_name` kiểu `text`.

Thay vào đó, dùng `display_name.exact` thuộc loại `keyword` và tham chiếu normalizer. Cơ chế này giữ cả hai nhu cầu: tìm theo từ và xử lý chính xác toàn chuỗi.

### 5.3. Có thể dùng normalizer dựng sẵn không?

Một số cấu hình Elasticsearch có thể dùng normalizer dựng sẵn như `lowercase`. Tuy nhiên, ví dụ này **định nghĩa custom normalizer bằng tên riêng** để bạn nhìn rõ pipeline, có thể thêm char filter và kiểm thử đầu ra. Khi áp dụng phiên bản cụ thể, luôn kiểm tra danh sách normalizer/filter được hỗ trợ, không suy ra rằng mọi token filter của analyzer đều dùng được trong normalizer.

## 6. Kiểm tra bằng Analyze API trước khi ingest

`_analyze` là công cụ quan trọng khi học phân tích văn bản. Với normalizer đã khai báo trong index, gọi:

```http
POST /products-normalizer-lab/_analyze
{
  "normalizer": "fold_vi",
  "text": "CÀ PHÊ VIỆT"
}
```

Kết quả mong đợi là **một token** có dạng:

```json
{
  "tokens": [
    {
      "token": "ca phe viet",
      "start_offset": 0,
      "end_offset": 11,
      "type": "word",
      "position": 0
    }
  ]
}
```

Các trường offset/type/position ở trên **chỉ minh họa cấu trúc phản hồi**; giá trị offset phải đọc từ Elasticsearch thực tế và có thể khác ví dụ. Điều cần xác minh là `tokens` chứa **một token**, có giá trị `ca phe viet`.

Kiểm tra chế độ chỉ viết thường:

```http
POST /products-normalizer-lab/_analyze
{
  "normalizer": "lower_only",
  "text": "CÀ PHÊ VIỆT"
}
```

Ở đây token dự kiến là `"cà phê việt"`: chuyển case nhưng **không bỏ dấu**.

Kiểm tra ví dụ ký tự `Đ`:

```http
POST /products-normalizer-lab/_analyze
{
  "normalizer": "fold_vi",
  "text": "ĐÀ NẴNG"
}
```

Nếu char filter và folding được áp dụng đúng, token dự kiến là `"da nang"`.

### 6.1. Test theo mapping field

Có thể yêu cầu Analyze API sử dụng cơ chế phân tích của field đã map:

```http
POST /products-normalizer-lab/_analyze
{
  "field": "brand",
  "text": "CÀ PHÊ VIỆT"
}
```

`brand` được khai báo `keyword` với `fold_vi` nên kết quả mong đợi vẫn là token `"ca phe viet"`. Tương tự:

```http
POST /products-normalizer-lab/_analyze
{
  "field": "brand.case_only",
  "text": "CÀ PHÊ VIỆT"
}
```

Token mong đợi là `"cà phê việt"`.

**Mẹo kiểm tra:** nếu đầu ra có nhiều token hoặc token khác dự kiến, đừng vội index dữ liệu. Xem lại normalizer, character filter, tên field và phiên bản Elasticsearch. Việc viết một bộ test các cặp `input → expected token` giúp tránh lỗi đồng nhất dữ liệu về sau.

### 6.2. Bảng ca kiểm thử nên có

| Đầu vào | `lower_only` | `fold_vi` | Ý nghĩa |
| --- | --- | --- | --- |
| `AUDIO` | `audio` | `audio` | Đổi case |
| `CÀ PHÊ VIỆT` | `cà phê việt` | `ca phe viet` | Đổi case và bỏ dấu |
| `Ca Phe Viet` | `ca phe viet` | `ca phe viet` | Có thể trùng với dạng có dấu |
| `ĐÀ NẴNG` | `đà nẵng` | `da nang` | Quy tắc riêng cho `Đ/đ` |
| `ma` và `má` | `ma` và `má` | Cả hai thành `ma` | Va chạm sau folding |
| `CF-001` | `cf-001` | `cf-001` | Không phù hợp nếu SKU cần phân biệt case |

Bảng này là kỳ vọng đối với **cấu hình custom đã định nghĩa**, không phải cam kết rằng normalizer mặc định của mọi bản Elasticsearch đều hoạt động hệt như vậy.

## 7. Nạp document để quan sát kết quả thực tế

Sau khi tạo `products-normalizer-lab`, ghi bốn document:

```http
PUT /products-normalizer-lab/_doc/1?refresh=wait_for
{
  "sku": "CF-001",
  "brand": "Cà Phê Việt",
  "category": "ĐỒ UỐNG",
  "display_name": "Cà phê phin truyền thống",
  "price": 45000,
  "created_at": "2026-11-01"
}
```

```http
PUT /products-normalizer-lab/_doc/2?refresh=wait_for
{
  "sku": "CF-002",
  "brand": "Ca Phe Viet",
  "category": "đồ uống",
  "display_name": "Cà phê rang mộc",
  "price": 89000,
  "created_at": "2026-11-02"
}
```

```http
PUT /products-normalizer-lab/_doc/3?refresh=wait_for
{
  "sku": "CF-003",
  "brand": "CÀ PHÊ VIỆT",
  "category": "Đồ Uống",
  "display_name": "CÀ PHÊ PHA MÁY",
  "price": 65000,
  "created_at": "2026-11-03"
}
```

```http
PUT /products-normalizer-lab/_doc/4?refresh=wait_for
{
  "sku": "CF-004",
  "brand": "Cà Phê Việt Nam",
  "category": "ĐỒ UỐNG",
  "display_name": "Cà phê nguyên chất",
  "price": 95000,
  "created_at": "2026-11-04"
}
```

`refresh=wait_for` giúp bài lab chờ tới khi dữ liệu mới được refresh để có thể tìm kiếm, không phải cấu hình tối ưu mặc định cho mọi thao tác ghi production. Khi nhập nhiều document, nên cân nhắc Bulk API và chiến lược refresh phù hợp.

Đếm document:

```http
GET /products-normalizer-lab/_count
```

Nếu index mới chỉ có bốn document trên và cả bốn request thành công, `count` dự kiến là **4**.

### 7.1. `_source` có bị sửa thành chữ không dấu không?

```http
GET /products-normalizer-lab/_doc/1
GET /products-normalizer-lab/_doc/3
```

Ở document 1, `_source.brand` vẫn là `"Cà Phê Việt"`. Ở document 3, `_source.brand` vẫn là `"CÀ PHÊ VIỆT"`. Normalizer của field keyword **không mặc định sửa nội dung `_source`**.

Đây là điểm khác biệt giữa **giá trị hiển thị** và **giá trị lập chỉ mục**. Khi dựng giao diện, nên quyết định rõ có hiển thị chuỗi gốc, một nhãn chuẩn do nghiệp vụ quản lý hay một tên ưu tiên từ từ điển thương hiệu.

## 8. Term query: tìm chính xác trên keyword đã chuẩn hóa

### 8.1. Cùng một `term` có thể tìm ba document

```http
GET /products-normalizer-lab/_search
{
  "query": {
    "term": {
      "brand": "CÀ PHÊ VIỆT"
    }
  }
}
```

Với mapping `brand` dùng `fold_vi`, các biến thể trong ba document đầu được chuẩn hóa thành cùng keyword `ca phe viet`. Kết quả dự kiến gồm các `_id` **1, 2, 3**; document 4 không khớp vì `"ca phe viet nam"` là chuỗi khác.

Thử truy vấn không dấu:

```http
GET /products-normalizer-lab/_search
{
  "query": {
    "term": {
      "brand": "ca phe viet"
    }
  }
}
```

Kết quả mong đợi là cùng tập ba document. Ở trường keyword có normalizer, giá trị truy vấn của `term` được xử lý theo cơ chế chuẩn hóa tương ứng.

**Không nhầm với `match` full-text:** `term` không tách `"ca phe viet"` thành ba từ để tìm lẻ; nó tìm giá trị keyword đã chuẩn hóa.

### 8.2. Chỉ chuyển chữ thường: `brand.case_only`

```http
GET /products-normalizer-lab/_search
{
  "query": {
    "term": {
      "brand.case_only": "cà phê việt"
    }
  }
}
```

Dự kiến khớp document 1 và 3, nhưng không khớp document 2 vì `"ca phe viet"` thiếu dấu. Phép này hữu ích nếu nghiệp vụ muốn **không phân biệt case nhưng vẫn phân biệt dấu tiếng Việt**.

### 8.3. Khớp nguyên bản: `brand.verbatim`

```http
GET /products-normalizer-lab/_search
{
  "query": {
    "term": {
      "brand.verbatim": "CÀ PHÊ VIỆT"
    }
  }
}
```

Dự kiến chỉ khớp document 3 vì `brand.verbatim` không có normalizer. Ứng dụng có thể dùng trường này khi cần tìm đúng giá trị gốc đã nhập.

### 8.4. Case-insensitive query có thay thế normalizer không?

Một số truy vấn keyword của Elasticsearch hỗ trợ tùy chọn tìm kiếm không phân biệt hoa/thường, ví dụ `case_insensitive` trong các ngữ cảnh và phiên bản hỗ trợ. Tuy nhiên:

- Nó không đồng nhất với **một quy tắc lưu dữ liệu chuẩn hóa tại index time**.
- Nó không mặc nhiên bỏ dấu hoặc xử lý `Đ/đ` theo quy tắc nghiệp vụ.
- Aggregation/sort trên field gốc vẫn có thể nhìn thấy các biến thể khác nhau.
- Không nên giả định mọi loại query đều có tham số hoặc semantics tương đương.

Nếu yêu cầu thống nhất **tìm kiếm, filter, aggregation và sort** theo một dạng chuẩn, normalizer ở mapping thường phù hợp hơn việc thêm logic riêng cho từng câu query.

## 9. Terms aggregation: normalizer làm thay đổi cách gộp bucket

Trên `brand` đã chuẩn hóa:

```http
GET /products-normalizer-lab/_search
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 10
      }
    }
  }
}
```

Với bốn document mẫu, bucket mong đợi có dạng:

```json
{
  "aggregations": {
    "brands": {
      "buckets": [
        {
          "key": "ca phe viet",
          "doc_count": 3
        },
        {
          "key": "ca phe viet nam",
          "doc_count": 1
        }
      ]
    }
  }
}
```

Đây là đoạn kết quả rút gọn, không phải phản hồi đầy đủ; metadata và thứ tự thực tế có thể khác khi dữ liệu thay đổi.

Nếu đổi aggregation sang `brand.verbatim`:

```http
GET /products-normalizer-lab/_search
{
  "size": 0,
  "aggs": {
    "brands_as_entered": {
      "terms": {
        "field": "brand.verbatim",
        "size": 10
      }
    }
  }
}
```

Các giá trị `"Cà Phê Việt"`, `"Ca Phe Viet"` và `"CÀ PHÊ VIỆT"` sẽ là các bucket khác nhau, vì trường không chuẩn hóa. Đây là một cách đơn giản để kiểm chứng tác động của normalizer lên group-by.

### 9.1. Tại sao bucket key có thể không phù hợp để hiển thị?

`"ca phe viet"` có thể là khóa thống nhất phù hợp cho filter nhưng không phải nhãn thương hiệu đẹp hoặc đúng văn phong trên giao diện. Đừng mặc định dùng aggregation key làm tên chính thức của thương hiệu.

Các cách thiết kế tốt hơn:

- Lưu **brand ID** ổn định làm khóa nhóm và lấy nhãn hiển thị từ dữ liệu quản trị thương hiệu.
- Giữ một **canonical display name** trong hệ thống nghiệp vụ.
- Dùng `_source` của một document đại diện chỉ để minh họa, không coi một chuỗi bất kỳ trong dữ liệu là tên chính thức.
- Nếu phải báo cáo theo các biến thể chính tả, aggregate trên field không chuẩn hóa thay vì field đã folding.

### 9.2. Normalizer có thể giảm cardinality nhưng không miễn phí

Nếu nhiều chuỗi khác nhau được gộp về một khóa, số unique terms giảm và bucket có thể ít hơn. Tuy nhiên, chuẩn hóa tại index time vẫn có chi phí xử lý; nhiều multi-field làm tăng lượng dữ liệu Lucene/doc values. Với dữ liệu lớn, phải đo cardinality, dung lượng index, latency và độ chính xác nghiệp vụ.

## 10. Sort và phạm vi áp dụng của chuẩn hóa

Thử sắp xếp theo thương hiệu:

```http
GET /products-normalizer-lab/_search
{
  "size": 10,
  "query": {
    "match_all": {}
  },
  "sort": [
    { "brand": { "order": "asc" } },
    { "sku": { "order": "asc" } }
  ]
}
```

Với `brand`, việc sort sử dụng giá trị keyword đã chuẩn hóa, nên ba biến thể `"Cà Phê Việt"` nằm ở cùng nhóm giá trị. Trường `sku` làm khóa phụ cho thứ tự ổn định giữa các document có brand bằng nhau.

Nếu sắp xếp trên `brand.verbatim`, trật tự sẽ dựa trên các giá trị gốc chưa normalize và có thể khác.

**Không nhầm sort từ điển theo chuỗi chuẩn hóa với sắp xếp ngôn ngữ tự nhiên.** Thứ tự `a, â, b`, quy tắc chữ hoa, dấu tiếng Việt và quy ước locale không mặc nhiên được giải quyết bởi `lowercase + asciifolding`.

Nếu nghiệp vụ đòi hỏi **locale-aware collation** (ví dụ thứ tự theo bảng chữ cái tiếng Việt), cần thiết kế một khóa sort thích hợp hoặc tính năng collation được môi trường Elasticsearch hỗ trợ. Các plugin như ICU, nếu được cung cấp và cài đặt đúng, là một hướng nghiên cứu khác. Không coi bỏ dấu là thuật toán sắp xếp tiếng Việt hoàn chỉnh.

### 10.1. Sort trên multi-field đã chuẩn hóa

```http
GET /products-normalizer-lab/_search
{
  "sort": [
    { "display_name.exact": { "order": "asc" } }
  ],
  "_source": ["sku", "display_name", "brand"]
}
```

Câu query sắp xếp theo **toàn chuỗi `display_name` sau khi normalize**, không theo BM25 score. Trường `display_name` kiểu `text` vẫn dùng cho full-text search bằng Query DSL riêng.

## 11. Multi-fields: cách tránh mất thông tin khi cần nhiều kiểu so khớp

Trong ví dụ lab, `brand` có ba biểu diễn:

```text
_source.brand = "Cà Phê Việt"
        │
        ├── brand            → "ca phe viet"  (fold dấu + lowercase)
        ├── brand.case_only  → "cà phê việt"  (lowercase)
        └── brand.verbatim   → "Cà Phê Việt"  (không normalize)
```

Cùng một giá trị đầu vào được ánh xạ đến ba term views, phục vụ ba yêu cầu nghiệp vụ khác nhau. Đây là cách kiểm soát rõ ràng hơn việc ứng dụng tự đoán mỗi truy vấn cần chuyển chuỗi như thế nào.

### 11.1. Multi-fields không bổ sung thuộc tính vào `_source`

Khi đọc:

```http
GET /products-normalizer-lab/_doc/1
```

Bạn không nên mong thấy `brand.case_only` hay `brand.verbatim` là các key riêng trong `_source`. Chúng là **các trường lập chỉ mục phụ** được tạo từ `brand`, không phải JSON properties mà người dùng đã gửi.

Nếu cần lấy chính xác giá trị đã được chuẩn hóa trong response để debug, có thể nghiên cứu tham số `fields` cho những field type được hỗ trợ, hoặc trực tiếp chạy `_analyze`. Cách hiển thị và truy xuất doc values phụ thuộc trường và phiên bản; không đồng nhất `_source` với dữ liệu trong inverted index/doc values.

### 11.2. Vì sao nên giữ một trường không chuẩn hóa cho ID?

Ví dụ `sku` là mã có tính định danh. Việc bỏ dấu/case có thể làm hai ID khác nhau trùng nhau về mặt tra cứu, nhất là khi mã có quy ước phân biệt chữ hoa/thường.

Không tự gán normalizer cho:

- `_id` hoặc một khóa nghiệp vụ chỉ vì muốn tìm dễ hơn.
- Token xác thực, khóa bí mật, giá trị hash.
- Mã định danh phân biệt case hoặc dấu theo hợp đồng.
- Trường dùng để kiểm soát quyền truy cập hoặc tenant ID nếu chưa chứng minh normalize không tạo xung đột.

Khi muốn tìm SKU “dễ chịu” với cách người dùng nhập, hãy tạo một **trường tìm kiếm phụ** theo chính sách rõ ràng, trong khi khóa chính thức vẫn được kiểm tra exact.

## 12. Normalizer, analyzer và char filter trong tiếng Việt

Dữ liệu tiếng Việt có một số trường hợp đặc biệt:

1. **Dấu thanh** tạo khác biệt ngữ nghĩa. Bỏ dấu làm tăng recall nhưng có thể làm giảm precision.
2. **Chữ `đ` và `Đ`** không nên được xử lý theo giả định thiếu kiểm chứng; nếu muốn quy đổi sang `d/D`, hãy khai báo rõ và test.
3. **Khoảng trắng** không nhất thiết là ranh giới từ vựng. Normalizer keyword giữ toàn chuỗi, không giải quyết tách từ ghép.
4. **Unicode normalization (NFC/NFD)**: cùng cách hiển thị có thể được biểu diễn bằng những chuỗi code point khác nhau. Các bước folding hoặc char filter có thể có tác động khác nhau; nên chuẩn hóa Unicode đầu vào theo chính sách ứng dụng và test bộ dữ liệu thực.
5. **Biến thể chính tả và từ đồng nghĩa** không biến mất khi chỉ lowercase/folding. `"ĐTDĐ"` và `"điện thoại di động"` vẫn là hai keyword khác nhau.
6. **Vấn đề hợp đồng dữ liệu:** nếu một hệ thống dùng `"TP.HCM"`, hệ thống khác dùng `"Thành phố Hồ Chí Minh"`, normalizer đơn giản không thể tự suy luận chúng là một địa điểm.

### 12.1. Tránh áp dụng một normalizer cho tất cả field

| Field | Chiến lược nên cân nhắc | Lý do |
| --- | --- | --- |
| `brand` | Keyword có normalizer, kèm field raw hoặc brand ID | Gom biến thể chính tả/case trong phạm vi cho phép |
| `category` | Keyword `lowercase` hoặc mã danh mục chuẩn từ nghiệp vụ | Filter/aggregation ổn định |
| `name` | `text` với analyzer thích hợp, thêm `name.exact` nếu cần | Full-text và exact match có mục đích khác |
| `city` | Keyword/ID chuẩn hóa theo danh mục địa giới | Nhiều tên gọi tắt không giải quyết bằng folding |
| `sku` | Keyword không folding hoặc multi-field phụ | Giữ tính đúng đắn của định danh |
| `price` | Kiểu số | Không liên quan normalizer |
| `created_at` | Kiểu date | Không liên quan normalizer |
| `embedding` | Kiểu vector phù hợp phiên bản | Normalizer keyword không áp dụng cho vector |

Normalizer là một thành phần của thiết kế mapping, không thay thế phân tích truy vấn, pipeline chuẩn hóa nghiệp vụ hoặc quản trị danh mục dữ liệu.

## 13. Sai lầm thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân thường gặp | Cách xác minh/sửa |
| --- | --- | --- |
| `term` trên `brand` không khớp cách mong đợi | Field không có normalizer hoặc normalizer không xử lý biến thể cụ thể | `GET /_mapping`, `POST /_analyze` |
| Query `"phe"` không tìm được `"ca phe viet"` | `keyword` vẫn là một token | Dùng `text` field cho full-text |
| Aggregation xuất hiện nhiều bucket cùng thương hiệu | Dữ liệu khác dấu/case, field agg là raw | Chọn normalized field hoặc brand ID chuẩn |
| Aggregation gộp hai tên khác nhau | Folding quá mạnh, va chạm ngữ nghĩa | Chuyển sang lowercase-only hoặc phân nhóm theo ID |
| Sort không giống thứ tự tiếng Việt | Normalizer không cung cấp collation theo locale | Thiết kế sort key/collation riêng |
| `_source` vẫn còn dấu/chữ hoa | Normalizer chỉ áp dụng ở indexed representation | Đây là hành vi mong đợi; dùng label hiển thị phù hợp |
| Cố gán normalizer cho `text` | Sai loại field | Dùng analyzer hoặc multi-field keyword |
| Cố dùng tokenizer trong normalizer | Vi phạm yêu cầu một token | Chỉ dùng char/token filter được hỗ trợ |
| Thay normalizer nhưng dữ liệu cũ không thay đổi | Index đã được lập chỉ mục với mapping cũ | Tạo index mới và reindex có kiểm soát |
| `SKU` bị gộp ngoài ý muốn | Normalizer làm mất phân biệt case/dấu | Giữ field khóa gốc, tách field tìm kiếm |
| Nội dung từ hai client không giống nhau | Unicode input, whitespace hoặc pipeline khác | So sánh bytes/source, Analyze API và dữ liệu trước ingest |
| Sau khi thêm multi-field, dữ liệu cũ không có giá trị tìm kiếm phụ | Không tự index lại document đã có | Reindex/update-by-query theo kế hoạch phù hợp |

### 13.1. Đọc lại mapping và settings thực tế

```http
GET /products-normalizer-lab/_mapping
GET /products-normalizer-lab/_settings
```

Xác minh rằng:

- `brand.normalizer` là `fold_vi`.
- `brand.case_only.normalizer` là `lower_only`.
- `brand.verbatim` là `keyword` không có normalizer.
- `settings.analysis.normalizer.fold_vi` sử dụng đúng char filter và token filters.
- Không có dynamic template khác làm thay đổi field ngoài ý muốn.

### 13.2. Tránh dùng query quá phức tạp để kiểm tra bước normalize đầu tiên

Khi debug, nên tách các tầng:

1. Chạy `_analyze` để xác minh token đầu ra.
2. Kiểm tra `_mapping` và `_source`.
3. Chạy `term` query trực tiếp trên field đang xét.
4. Chạy `terms` aggregation để quan sát bucket.
5. Sau đó mới thử `bool`, multi-index search hoặc truy vấn phức tạp hơn.

Nếu ngay bước 1 đã cho token không mong đợi, thêm boost, script hay đổi query type không giải quyết được nguyên nhân.

## 14. Không thể tùy tiện thay normalizer của field đã tồn tại

Mapping xác định cách dữ liệu được lập chỉ mục. Khi một field `keyword` đã có normalizer và dữ liệu đã được index, **không thể coi việc đổi normalizer là một thay đổi cấu hình đơn giản** rồi mặc định toàn bộ indexed terms cũ biến đổi theo.

Ví dụ, nếu index cũ dùng:

```json
{
  "brand": {
    "type": "keyword"
  }
}
```

Mà index mới cần:

```json
{
  "brand": {
    "type": "keyword",
    "normalizer": "fold_vi"
  }
}
```

Cách an toàn, dễ kiểm soát là **tạo index mới với settings/mapping đúng và reindex dữ liệu**, chứ không cố thay cách phân tích của trường có dữ liệu ngay tại chỗ.

### 14.1. Quy trình chuyển đổi index

```mermaid
flowchart LR
    OLD["products-v1: brand nguyên bản"] --> COPY["_reindex / ingest pipeline"]
    COPY --> NEW["products-v2: brand normalized"]
    NEW --> QA["So sánh mapping, counts, term query, buckets"]
    QA --> SWAP["Chuyển read/write alias theo kế hoạch"]
    SWAP --> APP["Ứng dụng tìm kiếm"]
```

Các bước:

1. **Khảo sát giá trị cũ:** kiểm tra những cặp dữ liệu sẽ bị gộp sau khi folding; xác định có va chạm nguy hiểm không.
2. **Tạo index mới:** cấu hình analysis normalizer và mapping trước khi ghi document.
3. **Reindex dữ liệu:** dùng `_reindex` hoặc pipeline ingest tương đương. Kiểm tra thất bại do mapping, kiểu dữ liệu, số document và bộ nhớ/CPU.
4. **Kiểm thử tìm kiếm:** so sánh truy vấn exact, aggregation, sort, kết quả không dấu và dữ liệu có dấu.
5. **Xử lý ghi đồng thời:** reindex một lần không tự đồng bộ những update phát sinh sau thời điểm đọc nguồn; cần kế hoạch dual-write, CDC hoặc chốt thời điểm.
6. **Chuyển alias có kiểm soát:** cập nhật đường đọc/ghi và giám sát chất lượng kết quả, có phương án rollback.
7. **Chỉ dọn index cũ** khi đã xác nhận tính toàn vẹn và yêu cầu lưu giữ dữ liệu.

Ví dụ cơ chế reindex (giả định đã tạo cả hai index, mapping đích đúng):

```http
POST /_reindex
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
```

`_reindex` không tự tạo normalizer `fold_vi` trong đích nếu bạn chưa cấu hình index đích. Nó cũng không bảo đảm hai giá trị trùng nhau sau normalization là cùng một thực thể nghiệp vụ. Reindex có thể tốn nhiều tài nguyên và cần được kiểm soát trên môi trường thật.

### 14.2. Dùng alias để giảm phụ thuộc vào tên index vật lý

Ứng dụng có thể gọi alias `products-read` thay vì gọi trực tiếp `products-v1`. Sau khi chuẩn bị `products-v2` và dữ liệu đạt yêu cầu, dùng Alias API để chuyển alias sang index mới.

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-read"
      }
    }
  ]
}
```

Ví dụ giả định alias `products-read` đang tồn tại và trỏ `products-v1`. Với hệ thống đang ghi liên tục, cần thiết kế riêng write alias, đồng bộ thay đổi phát sinh và thời điểm cutover; một lần chuyển alias không tự làm mọi bước migration trở nên nguyên tử ở cấp dữ liệu.

## 15. Thiết kế cho ứng dụng Java và Spring Data Elasticsearch

Trong Java/Spring Boot, normalizer nên là một phần của **hợp đồng mapping** được triển khai cùng index template hoặc index initialization. Đừng chỉ lowercase chuỗi trên UI rồi tin rằng server luôn xử lý giống vậy.

### 15.1. Cấp ứng dụng: phân tách dữ liệu chuẩn và dữ liệu hiển thị

Một mô hình dữ liệu hợp lý có thể gồm:

```json
{
  "brand_id": "brand-007",
  "brand": "Cà Phê Việt",
  "sku": "CF-001",
  "category_id": "beverages",
  "display_name": "Cà phê phin truyền thống"
}
```

Trong đó:

- `brand_id` và `category_id` là các mã ổn định để lọc, join logic ở ứng dụng hoặc làm aggregation.
- `brand` là nhãn có thể hiển thị và có thêm normalized multi-field để tìm nhanh.
- `sku` là định danh chính xác, không tự động folding.
- `display_name` có thể có text analyzer để full-text và keyword subfield để sort/exact matching.

Ưu tiên ID chuẩn khi hệ thống cần **tính nhất quán nghiệp vụ xuyên index, cluster hoặc ngôn ngữ**. Normalizer rất hữu ích cho cách nhập tự do nhưng không thay thế một master data dictionary.

### 15.2. Spring Data Elasticsearch: ý tưởng mapping

Với Spring Data Elasticsearch, loại field `Keyword` và tên normalizer thường được thể hiện thông qua annotation/cấu hình mapping, nhưng **API, tên thuộc tính và cách tạo settings phụ thuộc phiên bản thư viện**. Ví dụ mang tính định hướng:

```java
@Document(indexName = "products-normalizer-lab")
public class ProductDocument {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    // Cần bảo đảm mapping trên server dùng normalizer "fold_vi".
    @Field(type = FieldType.Keyword)
    private String brand;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Text)
    private String displayName;

    @Field(type = FieldType.Long)
    private Long price;

    // Constructors/getters/setters theo thiết kế ứng dụng
}
```

Đoạn mã trên minh họa kiểu field, **không tự tạo đầy đủ settings normalizer trong Elasticsearch**. Một class annotation đơn giản không đủ để tái tạo toàn bộ cấu hình `char_filter`, `normalizer` và multi-fields ở mục 5. Trong dự án thực, cần:

- Quản lý settings/mapping JSON như một phần của deployment hoặc index template.
- Kiểm tra mapping thực tế sau khi index được tạo.
- Không giả định đổi annotation sẽ tự đổi mapping của index đã có dữ liệu.
- Dùng Query DSL hướng tới đúng field (`brand`, `brand.case_only` hay `brand.verbatim`).
- Thử với các chuỗi tiếng Việt và các trường hợp va chạm trước khi phát hành.

### 15.3. Bộ test tích hợp nên kiểm tra điều gì?

Một bộ test với Elasticsearch thật (container/lab, không chỉ mock client) nên xác nhận:

1. Index được tạo với normalizer mong đợi.
2. `_analyze` cho một token `"ca phe viet"` từ `"CÀ PHÊ VIỆT"`.
3. `term` trên `brand` khớp đủ ba biến thể thương hiệu.
4. `term` trên `brand.case_only` không gộp dữ liệu có và không dấu.
5. `term` trên `brand.verbatim` chỉ khớp đúng chuỗi.
6. `terms` aggregation gộp thành hai bucket của bốn document mẫu.
7. `_source.brand` giữ nguyên cách viết ban đầu.
8. `sku` không bị normalizer vô tình thay đổi.
9. Với cấu hình tiếng Việt, dữ liệu NFC/NFD và `Đ/đ` được xử lý theo chính sách đã lựa chọn.

Đối với khối lượng dữ liệu lớn, nên đo tác động lên kích thước index, ingest throughput, search latency và cache, thay vì chỉ khẳng định tính đúng đắn theo vài document lab.

## 16. Quy trình lựa chọn normalizer trong hệ thống thật

Hãy trả lời tuần tự:

1. **Field dùng để làm gì?** Full-text, exact match, filter, sort, aggregation, ID hay nhãn hiển thị?
2. **Có cần chia token không?** Nếu cần, đó là bài toán `text` analyzer, không phải keyword normalizer.
3. **Có được phép bỏ phân biệt chữ hoa/thường không?** Nếu có, `lowercase` thường là điểm khởi đầu đơn giản.
4. **Có được phép bỏ dấu không?** Nếu có, `asciifolding` và các quy tắc Unicode cần được kiểm thử kỹ với dữ liệu thực tế.
5. **Giá trị có phân biệt danh tính không?** Với SKU, tenant ID, khóa chính hoặc field nhạy cảm, tránh folding nếu chưa chứng minh không va chạm.
6. **Cần nhiều mức độ so khớp không?** Thiết kế multi-fields, ví dụ `brand` / `brand.case_only` / `brand.verbatim`.
7. **Có cần nhãn hiển thị chuẩn không?** Duy trì brand ID hoặc từ điển nhãn ở tầng nghiệp vụ, không lấy bucket key làm tên thương hiệu.
8. **Index đã có dữ liệu chưa?** Nếu cần đổi cách chuẩn hóa đã lập chỉ mục, lập kế hoạch migration/reindex.
9. **Đang tìm trên nhiều index/cluster?** Đảm bảo mỗi nguồn có cùng quy tắc normalizer nếu muốn gộp kết quả hoặc aggregation một cách nhất quán.
10. **Đã có kiểm thử tiếng Việt chưa?** Dùng ca có dấu, không dấu, `Đ/đ`, case, Unicode và cặp dễ trùng ngữ nghĩa.

### Bảng quyết định nhanh

| Nhu cầu | Gợi ý |
| --- | --- |
| Tìm mô tả theo từ và relevance BM25 | `text` + analyzer phù hợp |
| Lọc danh mục không phân biệt case | `keyword` + `lowercase` normalizer hoặc mã danh mục chuẩn |
| Gom thương hiệu có/không dấu | `keyword` + folding normalizer, sau khi đánh giá va chạm |
| Exact match theo chuỗi gốc | `keyword` không normalizer |
| Sort theo toàn nhãn chuẩn hóa | `keyword` normalizer, chấp nhận thứ tự không phải collation ngôn ngữ |
| Sort theo quy tắc tiếng Việt | Khóa sort/collation riêng được kiểm chứng |
| Lọc SKU/ID hoặc field phân quyền | Mã định danh chuẩn, exact comparison, không folding tùy tiện |
| Có cả tìm theo từ và so khớp toàn chuỗi | Multi-field `text` + `keyword` đã normalizer |
| Schema thay đổi khi index đã có dữ liệu | Tạo index mới, reindex, kiểm chứng và chuyển alias |

## 17. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập A — Viết normalizer cho category

Tạo index `category-normalizer-lab` với trường `category` kiểu `keyword` chỉ có normalizer `lowercase`. Gửi ba document có giá trị `"Electronics"`, `"ELECTRONICS"`, `"electronics"`.

Yêu cầu:

1. Truy vấn `term` với `"ELECTRONICS"`.
2. Chạy `terms` aggregation trên `category`.
3. Đọc `_source` của ba document.
4. Giải thích vì sao kết quả lọc/aggregation có thể đồng nhất trong khi `_source` vẫn khác nhau.

### Bài tập B — Thiết kế riêng cho tiếng Việt

Với các giá trị `"Đà Nẵng"`, `"DA NANG"`, `"ĐÀ NẴNG"`, `"Đà NẴng"`, hãy chọn một chính sách giúp gom chúng vào cùng keyword khi nghiệp vụ cho phép.

Nêu rõ:

- Các char filter/token filter cần có.
- Token kỳ vọng sau normalization.
- Tình huống nào có thể bị gộp ngoài ý muốn.
- Vì sao không nên dùng cùng chính sách cho mọi field ID.

### Bài tập C — Phân biệt term và match

Bạn lập chỉ mục `display_name = "Tai nghe Bluetooth"` bằng một `text` field và một subfield `keyword` đã chuyển lowercase.

So sánh:

- `match` trên `display_name` với `"Bluetooth"`.
- `term` trên `display_name.exact` với `"tai nghe bluetooth"`.
- `term` trên `display_name.exact` với `"bluetooth"`.

Giải thích vì sao kết quả khác nhau, dù normalizer đã giúp không phân biệt chữ hoa/thường.

### Bài tập D — Phát hiện mất phân biệt dữ liệu

Một doanh nghiệp có hai nhãn `"ma"` và `"má"` thuộc hai mã sản phẩm hoặc ý nghĩa khác nhau. Nếu cấu hình `asciifolding` cho field nhãn, điều gì xảy ra với `terms` aggregation? Hãy thiết kế mô hình sử dụng một ID ổn định để vừa giữ được phân biệt nghiệp vụ vừa cho phép tìm kiếm dễ nhập.

### Bài tập E — Migrating normalizer

Index `products-v1` có `brand` dạng `keyword` không normalizer và đang có dữ liệu. Yêu cầu mới muốn gộp case và dấu khi lọc thương hiệu.

Hãy lập kế hoạch:

1. Xác định các cặp dữ liệu sẽ trùng nhau sau normalization.
2. Tạo `products-v2` và mapping có normalizer.
3. Reindex, theo dõi lỗi, kiểm tra count và từ khóa.
4. Đảm bảo những thay đổi phát sinh trong lúc reindex không bị bỏ sót.
5. Chuyển alias, giám sát và chuẩn bị rollback.

### Câu hỏi ghi nhớ

1. Normalizer và analyzer khác nhau quan trọng nhất ở đâu?
2. Normalizer có hỗ trợ tách một chuỗi thành nhiều từ như tokenizer không?
3. Vì sao `keyword` có normalizer vẫn không phù hợp tìm riêng một từ trong cụm?
4. `lowercase` có tự bỏ dấu tiếng Việt không?
5. Tại sao cần kiểm thử riêng `Đ/đ` khi thiết kế folding?
6. Giá trị `_source.brand` có tự trở thành chuỗi không dấu sau khi ghi không?
7. Tại sao bucket `terms` có thể khác nhãn hiển thị trong `_source`?
8. Dùng case-insensitive query có đồng nghĩa aggregation được gộp theo case không?
9. Vì sao không nên normalizer toàn bộ các field `sku`/`tenant_id` theo mặc định?
10. Nếu cần đổi normalizer của field đã có dữ liệu, giải pháp an toàn là gì?

**Ghi nhớ:** `normalizer` dành cho trường `keyword` khi cần chuẩn hóa **toàn bộ giá trị thành một token duy nhất**. Nó hỗ trợ các tình huống lọc chính xác, aggregation và sort nhất quán hơn giữa các biến thể hoa/thường hoặc có dấu, nhưng không thay thế analyzer của trường `text` và không giải quyết mọi quy tắc dữ liệu nghiệp vụ. Hãy chọn mức chuẩn hóa theo ý nghĩa từng field, giữ nguyên dữ liệu gốc khi cần, kiểm thử tiếng Việt và quản lý thay đổi mapping bằng quy trình reindex có kiểm soát.

# Từ đồng nghĩa theo miền nghiệp vụ và nguy cơ mở rộng quá mức

## Mục tiêu bài học

Trong chương **Ngôn ngữ tìm kiếm** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, từ đồng nghĩa (*synonym*) là một kỹ thuật cải thiện khả năng tìm thấy document khi người dùng và người tạo dữ liệu dùng **cách gọi khác nhau cho cùng một khái niệm**. Nhưng nếu mở rộng từ khóa thiếu kiểm soát, hệ thống có thể trả hàng loạt kết quả sai chủ đề, làm giảm độ tin cậy của tìm kiếm và tăng chi phí Query DSL.

Sau bài học, bạn có thể:

1. Phân biệt **đồng nghĩa thực sự**, **tên viết tắt**, **tên gọi theo miền nghiệp vụ** với quan hệ **rộng–hẹp**, **liên quan** và **thường đi kèm**.
2. Thiết kế danh sách synonym có phạm vi áp dụng, hướng mở rộng, chủ sở hữu và tập kiểm thử.
3. Giải thích tại sao synonym ở **search time** thường thuận tiện hơn khi từ vựng thay đổi, và dùng `synonym_graph` để hỗ trợ đồng nghĩa nhiều token.
4. Cấu hình hai search analyzer trên cùng một index: một analyzer **có kiểm soát** và một analyzer **mở rộng quá rộng**; so sánh kết quả `_analyze` và `_search`.
5. Phân tích tác động đến **recall**, **precision**, thứ hạng `_score`, độ trễ và trải nghiệm người dùng.
6. Đề xuất quy trình quản trị, kiểm thử hồi quy và triển khai synonym an toàn trong hệ thống thực, kể cả ứng dụng Java/Spring Data Elasticsearch.

Bài học giả định bạn đã hiểu khái niệm field `text`, `keyword`, mapping, tokenizer và analyzer. Ví dụ dùng Elasticsearch REST API/Kibana Dev Tools; cú pháp/tính năng quản lý từ đồng nghĩa hoặc reload analyzer có thể khác theo phiên bản Elasticsearch.

## 1. Vấn đề: một khái niệm có nhiều cách gọi

Giả sử dữ liệu sản phẩm lưu:

```json
{
  "sku": "PHONE-001",
  "title": "Điện thoại thông minh Android",
  "category": "phone"
}
```

Người dùng có thể tìm `smartphone` thay vì `điện thoại thông minh`. Nếu title chỉ chứa cụm tiếng Việt và analyzer không có từ đồng nghĩa, truy vấn `match` cho `smartphone` có thể không tìm thấy sản phẩm dù hai cách gọi mô tả một loại thiết bị tương đương trong ngữ cảnh cửa hàng này.

Từ đồng nghĩa cho phép phân tích truy vấn theo ý tưởng:

```text
Người dùng nhập: "smartphone"
          ↓
Search analyzer
          ↓
Những cách diễn đạt có thể so khớp:
"smartphone" hoặc "dien thoai thong minh"
          ↓
Tìm term / phrase trong chỉ mục
```

Tuy nhiên, nếu nhóm từ đồng nghĩa bị khai báo quá rộng thành `smartphone ↔ điện thoại`, kết quả có thể bao gồm cả:

- **Điện thoại bàn**: có từ “điện thoại”, nhưng không phải smartphone.
- **Ốp lưng điện thoại**: chứa “điện thoại” trong mô tả phụ kiện, không phải sản phẩm điện thoại thông minh.
- Những sản phẩm khác nhắc tới thiết bị như một đối tượng được hỗ trợ.

Đó là **mở rộng quá mức** (*over-expansion*): hệ thống tìm được nhiều hơn, nhưng các kết quả bổ sung không nhất thiết đúng ý định.

### 1.1. Đồng nghĩa là quan hệ có ngữ cảnh, không chỉ là cặp từ

| Cặp cách gọi | Trong ngữ cảnh nào có thể tương đương? | Rủi ro nếu mở rộng toàn hệ thống |
|---|---|---|
| `laptop` ↔ `máy tính xách tay` | Danh mục máy tính cá nhân | Có thể bị nhầm với `máy tính` nói chung |
| `smartphone` ↔ `điện thoại thông minh` | Danh mục điện thoại | Mở rộng thành `điện thoại` sẽ kéo cả điện thoại bàn/phụ kiện |
| `ES` ↔ `Elasticsearch` | Tài liệu kỹ thuật về Elasticsearch | `ES` cũng có thể là mã địa lý, ngôn ngữ, bộ phận nội bộ hoặc tên sản phẩm |
| `SSD` ↔ `ổ cứng thể rắn` | Linh kiện máy tính | `ổ cứng` nói chung còn bao gồm HDD |
| `CRM` ↔ `quản lý quan hệ khách hàng` | Phần mềm doanh nghiệp | Từ viết tắt có thể được dùng khác trong ngành khác |
| `giao hàng` ↔ `vận chuyển` | Một số câu hỏi về logistics | Không hoàn toàn tương đương trong mọi câu truy vấn |
| `màu đỏ` ↔ `màu hồng` | Không phải quan hệ đồng nghĩa | Mở rộng gây kết quả sai thuộc tính |
| `áo` ↔ `áo sơ mi` | Quan hệ loại rộng–hẹp | Mở rộng hai chiều làm mất khả năng tìm đúng loại áo |

**Nguyên tắc:** không đưa hai chuỗi vào chung nhóm synonym chỉ vì chúng thường xuất hiện gần nhau, cùng thuộc danh mục hoặc cùng liên quan đến một sản phẩm.

### 1.2. Phân biệt năm kiểu quan hệ từ vựng

| Quan hệ | Ví dụ | Có nên dùng synonym hai chiều? |
|---|---|---|
| Đồng nghĩa gần như tương đương trong miền | `laptop` – `máy tính xách tay` | Có thể, nếu đã kiểm thử |
| Viết tắt và tên đầy đủ | `CRM` – `quản lý quan hệ khách hàng` | Tùy lĩnh vực, có thể một/hai chiều |
| Thuật ngữ rộng–hẹp | `điện thoại` – `điện thoại thông minh` | Thường **không** nên đồng nghĩa hai chiều |
| Quan hệ phụ kiện/sản phẩm | `ốp lưng` – `điện thoại` | Không; nên dùng taxonomy/relationship |
| Liên quan theo nhu cầu | `chạy bộ` – `giày thể thao` | Không phải synonym; cần thiết kế intent hoặc recommendation riêng |

**Bài học quan trọng:** từ đồng nghĩa nằm ở tầng **ngôn ngữ truy vấn**, không thay thế hoàn toàn **danh mục sản phẩm**, **field phân loại**, **knowledge graph** hay mô hình ngữ nghĩa.

## 2. Từ đồng nghĩa tác động đến Elasticsearch như thế nào?

### 2.1. Từ dữ liệu nguồn đến kết quả tìm kiếm

Elasticsearch sử dụng mapping và analyzer để tạo term trong chỉ mục Lucene. Với field `text`, khi chạy `match`, chuỗi truy vấn cũng được phân tích. Synonym token filter tham gia vào quá trình này và có thể thêm hoặc thay thế những biểu diễn từ vựng.

```mermaid
flowchart TD
    DOC["Document: Điện thoại thông minh Android"] --> INDEX["Index analyzer: lowercase + asciifolding"]
    INDEX --> TERMS["Lucene terms: dien, thoai, thong, minh, android"]
    QUERY["Query: smartphone"] --> SEARCH["Search analyzer + synonym_graph"]
    SEARCH --> GRAPH["Lựa chọn: smartphone hoặc cụm dien thoai thong minh"]
    TERMS --> MATCH["Query DSL: match"]
    GRAPH --> MATCH
    MATCH --> RESULT["Đánh giá tài liệu phù hợp"]
```

Sơ đồ là mô hình ý tưởng. `synonym_graph` có thể biểu diễn nhiều đường đi trong token stream; không nên coi các nhánh đồng nghĩa luôn là một danh sách term rời rạc hoặc có cùng cách chấm điểm.

### 2.2. Synonym hai chiều và một chiều

Một nhóm tương đương theo cú pháp synonym filter:

```text
laptop, may tinh xach tay
```

Dấu phẩy thể hiện các cách gọi nằm trong một **nhóm đồng nghĩa tương đương**. Khi ứng dụng cho phép tìm theo cả hai cách, đây là một điểm khởi đầu hợp lý, miễn ngữ cảnh đúng.

Quy tắc có hướng:

```text
dt => dien thoai thong minh
```

Mũi tên chỉ cách biến đổi **từ phía trái sang phía phải** khi xử lý token theo cấu hình. Nó không tự tạo một phép biến đổi ngược đối xứng. Quy tắc một chiều có ích khi cần chuẩn hóa một cách gõ hoặc một từ viết tắt theo cách gọi chính thức.

**Không đánh đồng directionality với chất lượng nghiệp vụ.** Dù chỉ mở rộng một chiều, nếu từ gốc quá mơ hồ hoặc cụm đích quá rộng, kết quả vẫn có thể không đúng.

### 2.3. Vì sao cụm từ nhiều token cần chú ý?

Cặp `smartphone` và `điện thoại thông minh` có số token khác nhau:

```text
smartphone                   → 1 token
dien thoai thong minh        → 4 token
```

Nếu chỉ thêm các token `dien`, `thoai`, `thong`, `minh` như những từ hoàn toàn độc lập, một query có thể khớp document không chứa cụm từ mong muốn. `synonym_graph` biểu diễn được cấu trúc nhiều vị trí, giúp những query hỗ trợ graph tạo truy vấn phù hợp hơn.

Ví dụ với `match`, Elasticsearch thường có tùy chọn `auto_generate_synonyms_phrase_query` (mặc định thường bật) để tạo truy vấn cụm từ cho những synonym nhiều token. Khi tắt tùy chọn đó, cách kết hợp token có thể thay đổi đáng kể.

**Không phải mọi loại Query DSL đều dùng synonym giống nhau**:

- `match` và nhiều truy vấn full-text phân tích chuỗi theo analyzer của field, trừ khi bị ghi đè.
- `match_phrase` chú ý position và thứ tự token; cần kiểm thử đặc biệt với token graph.
- `term` là truy vấn ở mức term đã được lập chỉ mục, **không chạy search analyzer** để mở rộng synonym như `match`.
- `query_string`/`simple_query_string` có quy tắc cú pháp và cách phân tích riêng; không nên sao chép kỳ vọng từ `match` sang mọi loại truy vấn.

## 3. Synonym tại index time hay search time?

Bạn có thể mở rộng/chuyển đổi term trước khi ghi vào index hoặc khi phân tích query. Hai chiến lược có lợi ích và chi phí khác nhau.

| Tiêu chí | Index-time synonym | Search-time synonym |
|---|---|---|
| Thời điểm | Khi document được lập chỉ mục | Khi người dùng gửi query |
| Dữ liệu Lucene | Có thể ghi thêm/thay term theo quy tắc đồng nghĩa | Giữ cách lập chỉ mục ổn định; mở rộng term truy vấn |
| Khi sửa danh sách synonym | Dữ liệu cũ thường cần reindex để đồng nhất | Có thể thay đổi cách tìm kiếm mà không cần reindex, **nếu** hạ tầng/cấu hình hỗ trợ cập nhật |
| Độ phức tạp query | Có thể đơn giản hơn ở một số tình huống | Có thể tăng số nhánh query và chi phí truy vấn |
| Kiểm soát theo ngữ cảnh tìm kiếm | Kém linh hoạt hơn nếu cùng index dùng nhiều miền | Có thể chọn analyzer/field khác theo mục đích tìm kiếm |
| Tác động đến vị trí token | Cần đặc biệt cẩn thận với synonym nhiều từ | `synonym_graph` được thiết kế phù hợp cho query-time graph |
| Khả năng rollback | Thường khó hơn vì dữ liệu đã được lập chỉ mục | Có thể dễ hơn nếu thay đổi được cấu hình/rules được quản lý |

**Khuyến nghị cho bài này:** dùng một index analyzer đơn giản và hai search analyzer để so sánh quy tắc synonym. Đây không phải khẳng định search-time luôn tốt trong mọi workload, mà là lựa chọn dễ kiểm thử và sửa khi danh sách từ ngữ nghiệp vụ thay đổi thường xuyên.

### 3.1. Không phải thay đổi search synonym nào cũng có hiệu lực ngay

Cần phân biệt:

1. **Định nghĩa analyzer** trong `settings.analysis` của index.
2. **Nguồn quy tắc synonym** (inline, tệp được quản lý trên node, hoặc cơ chế synonym set nếu phiên bản hỗ trợ).
3. **Khả năng reload/update** của cấu hình đang dùng.

Ví dụ inline `synonyms` khi tạo index giúp lab dễ tái hiện nhưng **không có nghĩa** sửa một dòng qua `PUT _settings` trên index đang mở là mọi shard tự nhận ngay. Với môi trường thực, dùng quy trình cập nhật/reload được phiên bản hỗ trợ, kiểm tra analyzer hiệu lực, hoặc tạo index mới khi cần.

## 4. Định nghĩa phạm vi từ đồng nghĩa theo nghiệp vụ

Từ đồng nghĩa nên được thiết kế dựa trên **ý định và loại tài liệu**. Cùng một từ có thể hợp lý trong catalog điện thoại nhưng không hợp lý trong dữ liệu hỗ trợ khách hàng hoặc nhật ký hệ thống.

### 4.1. Phạm vi theo field

Ví dụ ứng dụng có các field:

| Field | Kiểu | Có nên dùng synonym tìm kiếm? | Lý do |
|---|---|---|---|
| `title` | `text` | Có, nếu có bộ quy tắc riêng theo lĩnh vực | Hỗ trợ cách gọi sản phẩm khác nhau |
| `description` | `text` | Có thể, nhưng nên kiểm tra độ nhiễu cao hơn | Mô tả thường chứa nhiều ngữ cảnh phụ |
| `sku` | `keyword` | Thường không | Mã định danh cần exact match |
| `category` | `keyword` | Thường không; dùng taxonomy/mã danh mục | Filter/aggregation cần giá trị ổn định |
| `brand` | `keyword` | Thường không mở rộng mơ hồ | Tránh trộn nhãn hiệu khác nhau |
| `price_vnd` | `long` | Không | Numeric range và sort không phải bài toán synonym |

Đặt synonym trên `title` không tự áp dụng nó cho `category` hoặc `sku`. Một request search kết hợp field phải xác định rõ trường nào tham gia phân tích và trường nào là bộ lọc nghiệp vụ.

### 4.2. Phạm vi theo ngành hoặc catalog

Giả sử từ viết tắt `ES` được dùng để chỉ Elasticsearch trong tài liệu học lập trình. Trong một catalog nhiều ngành, `ES` có thể mang ý nghĩa khác. Có thể xử lý bằng:

- Search analyzer khác nhau cho những field/index theo miền nghiệp vụ.
- Filter `category` hoặc phân loại ý định truy vấn trước khi lựa chọn chiến lược.
- Danh sách synonym được quản lý riêng và có bộ kiểm thử cho từng miền.
- Tách biệt nhu cầu mở rộng đồng nghĩa khỏi nhu cầu gợi ý sản phẩm liên quan.

Điều không nên làm: đưa `es, elasticsearch` vào **mọi** analyzer của toàn bộ dữ liệu chỉ vì chúng tương đương trong một chương trình học Elasticsearch.

### 4.3. Phạm vi theo mục đích người dùng

Người dùng gõ `điện thoại` có thể muốn toàn bộ nhóm sản phẩm điện thoại; người dùng gõ `smartphone` thường muốn loại hẹp hơn. Trong nhiều ứng dụng, **mở rộng một chiều** hoặc điều kiện phân loại phù hợp có thể giải quyết nhu cầu tốt hơn nhóm synonym hai chiều.

Một số quan hệ nên xử lý bằng Query DSL thay vì synonym:

- `category = "phone"`: filter cứng theo danh mục.
- `brand = "..."`: lọc exact match.
- `device_compatibility`: quan hệ tương thích, không phải từ đồng nghĩa.
- `accessory_for`: quan hệ sản phẩm/phụ kiện, không phải một tên gọi khác của cùng vật.

## 5. Thực hành: so sánh từ đồng nghĩa đúng miền và mở rộng quá rộng

Chúng ta xây một index chứa sáu sản phẩm. Cả sáu dùng chung index-time analyzer để có thể so sánh **chỉ khác ở search analyzer**. Từ đó xác minh vì sao bộ synonym cụ thể đem lại kết quả tốt hơn bộ quá rộng.

Các request có cú pháp **Kibana Dev Tools Console**. Với HTTP client khác, thêm endpoint, TLS và thông tin xác thực tương ứng; chỉ thực hành trên môi trường được phép tạo index.

### 5.1. Bộ dữ liệu và nhãn đúng nghiệp vụ

| ID | Title | Category | Liên quan đến query `smartphone`? | Liên quan đến query `laptop`? |
|---|---|---|---|---|
| `p01` | Điện thoại thông minh Android | `phone` | Có | Không |
| `p02` | Điện thoại bàn văn phòng | `office` | Không | Không |
| `p03` | Ốp lưng điện thoại | `accessory` | Không | Không |
| `p04` | Máy tính xách tay cho sinh viên | `laptop` | Không | Có |
| `p05` | Laptop văn phòng | `laptop` | Không | Có |
| `p06` | Bàn phím máy tính | `accessory` | Không | Không |

Đây là nhãn đánh giá **cố định cho bài lab**, nhằm định nghĩa ý định người dùng theo trường hợp cụ thể. Trên sản phẩm thật, cần lấy nhãn từ người dùng/nhóm nghiệp vụ và quy định tiêu chuẩn đánh giá.

Ta kiểm thử ba chế độ:

1. **Baseline:** chỉ phân tích chữ thường và bỏ dấu, không mở rộng đồng nghĩa.
2. **Safe:** `smartphone ↔ điện thoại thông minh`; `laptop ↔ máy tính xách tay`.
3. **Broad:** `smartphone ↔ điện thoại`; `laptop ↔ máy tính`, cố tình mở rộng quá rộng.

### 5.2. Bước 1 — Kiểm tra index chưa tồn tại

Index lab dùng tên `es-lab-synonyms-006`:

```http
HEAD /es-lab-synonyms-006
```

Nếu đã tồn tại hoặc chưa đủ quyền, không ghi đè hay xóa index của người khác. Hãy đổi sang một tên chưa sử dụng và áp dụng nhất quán trong tất cả các lệnh dưới đây.

### 5.3. Bước 2 — Khai báo ba analyzer và mapping

```http
PUT /es-lab-synonyms-006
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "filter": {
        "safe_domain_synonyms": {
          "type": "synonym_graph",
          "synonyms": [
            "smartphone, dien thoai thong minh",
            "laptop, may tinh xach tay"
          ]
        },
        "broad_domain_synonyms": {
          "type": "synonym_graph",
          "synonyms": [
            "smartphone, dien thoai",
            "laptop, may tinh"
          ]
        }
      },
      "analyzer": {
        "title_index_analyzer": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding"
          ]
        },
        "title_safe_search": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding",
            "safe_domain_synonyms"
          ]
        },
        "title_broad_search": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding",
            "broad_domain_synonyms"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "title_index_analyzer",
        "search_analyzer": "title_safe_search",
        "fields": {
          "keyword": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" }
    }
  }
}
```

**Phân tích thiết kế:**

- `title_index_analyzer` cố định cách ghi term: `standard` → `lowercase` → `asciifolding`.
- `title_safe_search` và `title_broad_search` chỉ khác **bộ synonym**, không khác tokenizer hoặc chuẩn hóa dấu.
- `synonym_graph` đặt sau `lowercase`/`asciifolding`; các synonym trong ví dụ viết theo dạng không dấu/viết thường để dễ đối chiếu.
- Field `title` mặc định tìm bằng `title_safe_search` qua `search_analyzer`. Ta có thể chỉ định `analyzer` trong một `match` query để chạy baseline hoặc broad mà không thay cấu hình index.
- `sku`, `category` là `keyword`; không để synonym can thiệp các trường exact match/aggregation.
- `number_of_replicas: 0` phục vụ phòng lab một data node; production phải chọn cấu hình replica phù hợp khả năng chịu lỗi.

Ở môi trường một node, index có thể `green` nếu primary hoạt động và không còn replica cần phân bổ. Trạng thái của index này không bảo đảm health toàn cluster cũng `green`.

Đọc lại cấu hình:

```http
GET /es-lab-synonyms-006/_mapping
GET /es-lab-synonyms-006/_settings
```

Xác minh `title.analyzer` là `title_index_analyzer`, `title.search_analyzer` là `title_safe_search` và hai bộ lọc `synonym_graph` xuất hiện trong settings. Nếu nhận lỗi khi tạo index, phải sửa settings/analyzer trước khi tiếp tục nạp dữ liệu.

### 5.4. Bước 3 — Kiểm tra token stream bằng `_analyze`

**Baseline, không synonym:**

```http
GET /es-lab-synonyms-006/_analyze
{
  "analyzer": "title_index_analyzer",
  "text": "smartphone"
}
```

Kỳ vọng chỉ có token `smartphone`.

**Search analyzer có kiểm soát:**

```http
GET /es-lab-synonyms-006/_analyze
{
  "analyzer": "title_safe_search",
  "text": "smartphone"
}
```

Kỳ vọng token stream diễn đạt được các lựa chọn `smartphone` và cụm `dien thoai thong minh`; các vị trí/`positionLength` thể hiện cấu trúc graph, không nhất thiết là một danh sách bốn token nối tiếp đơn giản.

**Search analyzer quá rộng:**

```http
GET /es-lab-synonyms-006/_analyze
{
  "analyzer": "title_broad_search",
  "text": "smartphone"
}
```

Kỳ vọng token stream chứa các lựa chọn liên quan tới `smartphone` và cụm rộng hơn `dien thoai`. Chính việc bỏ đi hai từ `thong minh` mở rộng tập văn bản có thể khớp.

Thử thêm query `laptop` với cả hai analyzer:

```http
GET /es-lab-synonyms-006/_analyze
{
  "analyzer": "title_safe_search",
  "text": "laptop"
}

GET /es-lab-synonyms-006/_analyze
{
  "analyzer": "title_broad_search",
  "text": "laptop"
}
```

So sánh **cụm `may tinh xach tay`** (nghĩa hẹp) với **`may tinh`** (nghĩa rộng). Các quy tắc synonym được phân tích theo pipeline của analyzer, vì vậy việc dùng từ có dấu hay không dấu trong nguồn cần được kiểm chứng thay vì đoán.

### 5.5. Bước 4 — Bulk tạo sáu document

`_bulk` yêu cầu **NDJSON**: một dòng action và một dòng document cho mỗi thao tác, kết thúc bằng ký tự xuống dòng sau dòng cuối.

```http
POST /es-lab-synonyms-006/_bulk
{"index":{"_id":"p01"}}
{"sku":"PHONE-001","title":"Điện thoại thông minh Android","category":"phone","price_vnd":4200000}
{"index":{"_id":"p02"}}
{"sku":"OFFICE-002","title":"Điện thoại bàn văn phòng","category":"office","price_vnd":560000}
{"index":{"_id":"p03"}}
{"sku":"ACC-003","title":"Ốp lưng điện thoại","category":"accessory","price_vnd":120000}
{"index":{"_id":"p04"}}
{"sku":"LAP-004","title":"Máy tính xách tay cho sinh viên","category":"laptop","price_vnd":12500000}
{"index":{"_id":"p05"}}
{"sku":"LAP-005","title":"Laptop văn phòng","category":"laptop","price_vnd":15900000}
{"index":{"_id":"p06"}}
{"sku":"ACC-006","title":"Bàn phím máy tính","category":"accessory","price_vnd":430000}

```

HTTP 200 của toàn Bulk request chưa bảo đảm từng thao tác thành công. Kiểm tra `errors: false` và `items[].index` của cả sáu item; nếu có lỗi, xem `items[].index.error`.

Trong lab, làm mới khả năng tìm kiếm:

```http
POST /es-lab-synonyms-006/_refresh
GET /es-lab-synonyms-006/_count
```

Nếu index mới và cả sáu item thành công, `_count` phải trả **6 document**. Chạy lại Bulk với cùng `_id` sẽ ghi lại document logic có ID đó; không nhân đôi số document trừ khi bạn thêm ID mới.

### 5.6. Bước 5 — Truy vấn `smartphone` với baseline

```http
GET /es-lab-synonyms-006/_search
{
  "size": 10,
  "_source": ["sku", "title", "category"],
  "query": {
    "match": {
      "title": {
        "query": "smartphone",
        "analyzer": "title_index_analyzer"
      }
    }
  }
}
```

Ở đây chúng ta **chỉ định lại analyzer của query** để không dùng `title_safe_search` mặc định. Dữ liệu không có token `smartphone` trong các title, nên dự kiến **không có hit**. Điều này minh họa lỗi thiếu kết quả khi query và document dùng từ ngữ khác nhau.

### 5.7. Bước 6 — Truy vấn `smartphone` với synonym có kiểm soát

```http
GET /es-lab-synonyms-006/_search
{
  "size": 10,
  "_source": ["sku", "title", "category"],
  "query": {
    "match": {
      "title": "smartphone"
    }
  }
}
```

Field `title` mặc định dùng `title_safe_search`. Với mapping/dữ liệu của bài và cách xử lý graph phrase của `match`, kết quả dự kiến chứa **`p01`** — sản phẩm có cụm `Điện thoại thông minh`.

Không có lý do để tự động đưa `p02` (điện thoại bàn) hay `p03` (ốp lưng) vào kết quả `smartphone`, bởi chúng không có cụm đầy đủ `dien thoai thong minh` và không chứa term `smartphone`.

**Tại sao “có kiểm soát” tốt hơn ở đây?** Nhóm synonym giữ lại đặc điểm phân biệt `thông minh`, không hạ một khái niệm chuyên biệt xuống toàn bộ nhóm `điện thoại`.

### 5.8. Bước 7 — Truy vấn `smartphone` với synonym quá rộng

```http
GET /es-lab-synonyms-006/_search
{
  "size": 10,
  "_source": ["sku", "title", "category"],
  "query": {
    "match": {
      "title": {
        "query": "smartphone",
        "analyzer": "title_broad_search"
      }
    }
  }
}
```

Với quy tắc quá rộng `smartphone, dien thoai` và dữ liệu mẫu, tập ID dự kiến:

- `p01` — Điện thoại thông minh Android (**đúng**).
- `p02` — Điện thoại bàn văn phòng (**sai ý định**).
- `p03` — Ốp lưng điện thoại (**sai ý định**).

Kết quả có thể có **3 hit thay vì 1**, dù chỉ có một sản phẩm đúng ý định theo nhãn của lab.

**Lưu ý về thứ hạng:** Elasticsearch có thể xếp `p02` hoặc `p03` ở vị trí khác nhau tùy `_score`, thống kê term và cách các query được sinh từ token graph. Bài lab đánh giá **tập ID và đúng/sai nghiệp vụ**, không dự đoán điểm số hoặc thứ tự cố định.

### 5.9. Bước 8 — Kiểm chứng tương tự với `laptop`

Baseline:

```http
GET /es-lab-synonyms-006/_search
{
  "size": 10,
  "_source": ["sku", "title", "category"],
  "query": {
    "match": {
      "title": {
        "query": "laptop",
        "analyzer": "title_index_analyzer"
      }
    }
  }
}
```

Dự kiến **`p05`**, vì đây là title có term `laptop`.

Safe:

```http
GET /es-lab-synonyms-006/_search
{
  "size": 10,
  "_source": ["sku", "title", "category"],
  "query": {
    "match": {
      "title": "laptop"
    }
  }
}
```

Dự kiến **`p04` và `p05`**: một title dùng `máy tính xách tay`, một title dùng `laptop`.

Broad:

```http
GET /es-lab-synonyms-006/_search
{
  "size": 10,
  "_source": ["sku", "title", "category"],
  "query": {
    "match": {
      "title": {
        "query": "laptop",
        "analyzer": "title_broad_search"
      }
    }
  }
}
```

Dự kiến có thể khớp **`p04`, `p05` và `p06`**. `p06` là bàn phím máy tính, không phải laptop; nó bị lôi vào do synonym quá rộng từ `laptop` sang `may tinh`.

### 5.10. Bước 9 — Dùng filter category để hạn chế sai lệch

Trong ứng dụng thương mại điện tử có danh mục đáng tin cậy, có thể kết hợp query toàn văn với filter:

```http
GET /es-lab-synonyms-006/_search
{
  "size": 10,
  "_source": ["sku", "title", "category"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "smartphone",
              "analyzer": "title_broad_search"
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "phone"
          }
        }
      ]
    }
  }
}
```

Với dữ liệu mẫu, chỉ `p01` vừa khớp query vừa thuộc `category: phone`. Đây là một biện pháp kiểm soát bằng **thuộc tính cấu trúc**, không phải bằng synonym.

Tuy nhiên, filter **không phải giải pháp vạn năng**:

- Người dùng có thể chưa chọn danh mục.
- Danh mục có thể sai hoặc thiếu.
- Một truy vấn cần tìm nhiều loại sản phẩm, nên filter quá chặt có thể giảm recall.
- Synonym rộng vẫn làm tăng chi phí query và cần kiểm thử.

Lựa chọn tốt hơn là **thiết kế synonym đúng nghĩa ngay từ đầu**, sau đó sử dụng filter khi nghiệp vụ thực sự có điều kiện phân loại.

## 6. Đánh giá chất lượng: precision và recall

Không thể kết luận một bộ synonym tốt chỉ bằng số hit. Tập kết quả càng lớn có thể tăng cơ hội có document phù hợp (**recall**), đồng thời tăng số document không phù hợp và làm giảm **precision**.

### 6.1. Định nghĩa đơn giản

- **Precision** = số kết quả được trả về và thực sự phù hợp / tổng số kết quả được trả về.
- **Recall** = số kết quả được trả về và thực sự phù hợp / tổng số document phù hợp trong bộ dữ liệu đánh giá.

Với tập kết quả không có hit, precision theo công thức không xác định vì mẫu số bằng 0; báo cáo đánh giá có thể thống nhất quy ước riêng. Recall vẫn bằng 0 nếu tồn tại document liên quan mà truy vấn không tìm được.

Có thể dùng công thức:

\[
\mathrm{Precision}=\frac{|\mathrm{Retrieved}\cap\mathrm{Relevant}|}{|\mathrm{Retrieved}|},
\qquad
\mathrm{Recall}=\frac{|\mathrm{Retrieved}\cap\mathrm{Relevant}|}{|\mathrm{Relevant}|}.
\]

### 6.2. Đối chiếu trên hai truy vấn mẫu

Với nhãn `smartphone` phù hợp duy nhất `p01`; nhãn `laptop` phù hợp `p04` và `p05`:

| Query | Chế độ | Tập ID dự kiến | Số đúng / số trả về | Precision | Recall |
|---|---|---|---|---:|---:|
| `smartphone` | Baseline | Rỗng | 0/0 | Không xác định | 0% |
| `smartphone` | Safe | `p01` | 1/1 | 100% | 100% |
| `smartphone` | Broad | `p01, p02, p03` | 1/3 | ~33,3% | 100% |
| `laptop` | Baseline | `p05` | 1/1 | 100% | 50% |
| `laptop` | Safe | `p04, p05` | 2/2 | 100% | 100% |
| `laptop` | Broad | `p04, p05, p06` | 2/3 | ~66,7% | 100% |

Các con số là **kỳ vọng từ bộ dữ liệu và cấu hình mô tả**, không phải kết quả chạy trực tiếp trên cluster của bạn. Luôn đối chiếu với phản hồi thực tế và nhãn đúng/sai có thẩm định.

**Diễn giải:** cả Safe và Broad đều giúp recall so với baseline, nhưng Broad trả thêm kết quả sai. Nếu chỉ theo dõi “số kết quả tìm được”, Broad có vẻ tốt hơn; nếu đo precision, vấn đề trở nên rõ ràng.

### 6.3. Mở rộng tiêu chí đánh giá trong production

Với hệ thống thực, đánh giá theo nhiều truy vấn và theo **thứ hạng**:

| Chỉ số | Trả lời câu hỏi gì? | Vì sao hữu ích |
|---|---|---|
| Precision@K | Trong K kết quả đầu, bao nhiêu kết quả đúng? | Người dùng thường chỉ xem trang đầu |
| Recall@K | Trong K kết quả đầu, tìm được bao nhiêu document liên quan? | Phát hiện kết quả đúng bị chôn sâu |
| MRR | Kết quả đúng đầu tiên nằm ở thứ hạng nào? | Quan trọng với truy vấn định hướng một mục tiêu |
| nDCG@K | Thứ hạng có ưu tiên mức độ liên quan cao hơn không? | Phù hợp khi có nhiều mức độ liên quan |
| Zero-results rate | Bao nhiêu truy vấn không có kết quả? | Kiểm tra khả năng tìm thấy |
| Latency p95/p99 | Truy vấn chậm nhất trong nhóm điển hình chậm đến đâu? | Theo dõi chi phí expansion |
| CTR/Conversion | Người dùng có tương tác và hoàn thành mục tiêu không? | Tín hiệu hành vi, cần kiểm soát nhiễu |

**Cảnh báo:** CTR cao không chứng minh synonym đúng về mặt ngữ nghĩa; vị trí hiển thị, khuyến mại, hình ảnh và nhiều biến khác có thể ảnh hưởng hành vi. Nên kết hợp nhãn relevance có con người thẩm định với số liệu sản phẩm.

## 7. Những rủi ro của mở rộng synonym thiếu kiểm soát

### 7.1. Sai ngữ nghĩa do quan hệ rộng–hẹp

Nhầm `điện thoại` với `điện thoại thông minh`, hoặc `máy tính` với `laptop`, làm tập kết quả chứa loại sản phẩm không đúng. Vấn đề không được giải quyết chỉ bằng thay `OR` thành `AND` ngẫu nhiên: cần phân biệt **cấp khái niệm** và **mục đích tìm kiếm**.

### 7.2. Từ viết tắt đa nghĩa

`ES` có thể là Elasticsearch trong một tài liệu kỹ thuật, nhưng có thể mang nghĩa khác ở một tài liệu ngôn ngữ hoặc danh mục nghiệp vụ khác. `CRM`, `UI`, `API` cũng có thể vừa là thuật ngữ, vừa là mã sản phẩm hoặc tên nội bộ tùy ứng dụng.

Nếu cùng một filter áp dụng trên toàn index có nhiều ngành, search-time synonym có thể làm rộng sai một truy vấn ngắn. Đặc biệt cẩn trọng khi một từ gốc chỉ có 1–2 ký tự.

### 7.3. Từ gần nghĩa nhưng không thể thay thế trong mọi câu

Ví dụ `“giá rẻ”` và `“giảm giá”` có thể liên quan nhưng không đồng nghĩa:

- `Giá rẻ` mô tả mức giá hiện tại.
- `Giảm giá` mô tả một chính sách khuyến mãi hoặc chênh lệch so với giá trước.

Đưa hai cụm vào nhóm tương đương khiến truy vấn tìm sản phẩm giá rẻ có thể khớp sản phẩm đắt nhưng đang được quảng cáo “giảm giá”. Với bài toán thương mại điện tử, quan hệ giá nên được xử lý bằng field số và chính sách nghiệp vụ.

### 7.4. Từ đồng âm, dấu tiếng Việt và normalization

Tùy tokenizer/`asciifolding`, những từ khác dấu có thể biến thành cùng term ASCII. Mở rộng thêm synonym sau bước folding có thể làm tăng sự trùng lặp/ngữ nghĩa mơ hồ.

Ví dụ khi hệ thống yêu cầu phân biệt một tên riêng có dấu với một từ phổ thông, việc chuẩn hóa mất dấu có thể làm giảm precision. Chiến lược phù hợp có thể là giữ thêm một field nhạy dấu, một field folded và đặt trọng số khác nhau.

### 7.5. Token graph, phrase và nhiều nhánh mở rộng

Với synonym nhiều token, `synonym_graph` biểu diễn các nhánh mà truy vấn cần hiểu. Nếu danh sách quy tắc quá lớn, lồng nhau hoặc chứa nhiều biến thể, query có thể phình ra và tạo nhiều nhánh matching, ảnh hưởng CPU, cache và độ trễ.

Cấu hình như `auto_generate_synonyms_phrase_query` có thể làm khác biệt đáng kể độ chính xác. Một cụm đồng nghĩa được xử lý như phrase thường chặt hơn việc yêu cầu các từ xuất hiện ở bất kỳ vị trí nào.

**Không thể đánh giá chỉ bằng `_analyze`.** Token stream đúng chưa chắc query được sinh ra, thứ hạng và kết quả cuối cùng đúng nghiệp vụ.

### 7.6. Tác động đến BM25 và thứ hạng

Từ đồng nghĩa ảnh hưởng term mà query dùng để so khớp. Elasticsearch/Lucene thường dùng các thống kê liên quan đến term như tần suất xuất hiện và độ hiếm trong corpus để tính relevance (ví dụ BM25 khi cấu hình similarity phù hợp).

Khi mở rộng từ `smartphone` thành `điện thoại` quá chung, các document chỉ tình cờ chứa cụm rộng cũng có thể được chấm điểm. Việc chọn term nào, cấu trúc query nào và tính điểm ra sao có thể làm đảo thứ hạng; **synonym không có nghĩa “giữ nguyên score và chỉ thêm một vài hit”**.

### 7.7. Query quá rộng và trải nghiệm người dùng

Một truy vấn tự động trả nhiều kết quả sai có thể dẫn tới:

- Người dùng phải cuộn nhiều hơn hoặc đổi từ khóa nhiều lần.
- Các facet/category thống kê theo tập kết quả bị lệch khỏi ý định.
- Hệ thống gợi ý sản phẩm dựa trên kết quả tìm kiếm sai.
- Tăng chi phí search, network và xử lý kết quả ở API.

Vì vậy, đánh giá synonym cần bao gồm tác động xuống các tầng **aggregation**, **ranking**, **UI**, không chỉ riêng phép match title.

## 8. Thiết kế danh sách synonym có thể quản trị

Một bộ synonym production không chỉ là file chứa các dòng từ. Nó cần mô hình quản trị để giải thích **vì sao quy tắc tồn tại**, ai chịu trách nhiệm và bằng chứng nào chứng minh quy tắc hữu ích.

### 8.1. Bảng đăng ký synonym

| Thuộc tính | Ví dụ | Mục đích |
|---|---|---|
| `rule_id` | `CAT-PHONE-001` | Theo dõi một quy tắc ổn định |
| Miền áp dụng | Catalog thiết bị di động | Không làm ảnh hưởng lĩnh vực khác |
| Field/analyzer | `products.title`, `title_safe_search` | Biết nơi quy tắc có hiệu lực |
| Thuật ngữ nguồn | `smartphone` | Từ người dùng nhập |
| Thuật ngữ đích | `điện thoại thông minh` | Cách gọi trong dữ liệu |
| Hướng | Hai chiều hoặc một chiều | Kiểm soát semantics mở rộng |
| Lý do | Hai cách gọi đồng nghĩa trong catalog | Tránh thêm quy tắc tùy hứng |
| Phản ví dụ | Điện thoại bàn, ốp lưng | Bảo vệ precision |
| Trạng thái | Đang thử / đã duyệt / ngừng dùng | Quản lý rollout |
| Chủ sở hữu | Nhóm search/catalog | Trách nhiệm khi quy tắc gây lỗi |
| Phiên bản/thời điểm | `rules-v3`, ngày phát hành | Có thể rollback và tái hiện |

Trong thực hành này, ta chỉ viết bài Markdown, không sinh file quản lý khác. Bảng trên là mẫu **nội dung kiến thức**, không phải yêu cầu mở rộng quyền ghi vào dự án.

### 8.2. Quy tắc viết synonym cần được kiểm tra

- Chuẩn hóa chữ thường, Unicode và dấu theo **chính analyzer sẽ dùng**.
- Phân biệt một từ với nhiều từ; với nhiều từ, kiểm tra `position`/`positionLength` và phrase query.
- Tránh nhóm quá dài chứa nhiều khái niệm chỉ liên quan lỏng lẻo.
- Dùng quy tắc có hướng khi hai cách gọi không thực sự tương đương hai chiều.
- Không dùng synonym để encode quan hệ giá, tương thích thiết bị, bảo mật hay quyền truy cập.
- Tạo ít nhất một **positive test** và một **negative test** cho mỗi quy tắc quan trọng.

### 8.3. Tập kiểm thử đối chứng

Ví dụ cho quy tắc `smartphone ↔ điện thoại thông minh`:

| Loại test | Query | Document | Kỳ vọng |
|---|---|---|---|
| Positive | `smartphone` | Điện thoại thông minh Android | Có |
| Positive | `điện thoại thông minh` | Điện thoại thông minh Android | Có |
| Negative | `smartphone` | Điện thoại bàn văn phòng | Không |
| Negative | `smartphone` | Ốp lưng điện thoại | Không |
| Exact field | `sku: PHONE-001` | Đúng SKU | Không phụ thuộc synonym title |
| Category | `category: accessory` | Phụ kiện | Không bị tự đổi thành phone |

Một quy tắc không có negative test thường dễ bị “qua mặt” bởi chính số lượng hit tăng. Mỗi lần cập nhật synonym, nên chạy lại các test đã có và bổ sung phản ví dụ mới xuất hiện từ log truy vấn hoặc phản hồi người dùng.

## 9. Triển khai và cập nhật synonym an toàn

### 9.1. Những nguồn cấu hình có thể gặp

Elasticsearch hỗ trợ những cách cấu hình synonym tùy phiên bản/tính năng triển khai:

- **Inline rules** trong `settings.analysis.filter.*.synonyms`: thuận tiện cho phòng lab và bộ quy tắc nhỏ.
- **Tệp synonym** trên node hoặc cơ chế phân phối tệp được môi trường hỗ trợ: có thể phù hợp cho một số cluster, nhưng cần đồng bộ, kiểm tra và reload đúng cách.
- **Synonyms set/API quản lý synonym** trên những phiên bản có hỗ trợ: phục vụ vòng đời quy tắc tập trung và cập nhật theo cơ chế tương ứng.

Không suy đoán rằng mọi tính năng trên đều có ở phiên bản cluster hiện tại. Trước khi triển khai production, phải xác minh phiên bản, giấy phép/tính năng, quyền và cách cấu hình search analyzer của hệ thống.

### 9.2. Quy trình thay đổi khuyến nghị

```mermaid
flowchart TD
    A["Phát hiện truy vấn thiếu kết quả"] --> B["Xác định ý định và ngữ cảnh nghiệp vụ"]
    B --> C["Đề xuất synonym + positive/negative tests"]
    C --> D["Kiểm tra analyzer bằng _analyze"]
    D --> E["So sánh truy vấn và relevance trên tập đánh giá"]
    E --> F{"Precision/recall/latency đạt chuẩn?"}
    F -->|Không| G["Thu hẹp quy tắc hoặc đổi chiến lược"]
    G --> C
    F -->|Có| H["Duyệt, version hóa, triển khai có kiểm soát"]
    H --> I["Theo dõi zero-result, precision proxy, latency"]
    I --> J["Rollback nếu gây suy giảm"]
```

Nên quản lý synonym như **thay đổi cấu hình ảnh hưởng hành vi sản phẩm**:

1. Có yêu cầu thay đổi, người phê duyệt, phạm vi ảnh hưởng.
2. Có môi trường thử nghiệm và tập truy vấn chuẩn.
3. Có cách triển khai tương thích với nguồn synonym và phiên bản.
4. Có kế hoạch rollback và theo dõi sau phát hành.
5. Không để người dùng cuối tự truyền chuỗi quy tắc synonym tùy ý vào analyzer của cluster.

### 9.3. Thay search analyzer không đồng nghĩa sửa lại index

Nếu chỉ đổi cách mở rộng query ở search-time, dữ liệu gốc đã index không nhất thiết phải reindex. Nhưng nếu bạn:

- Đổi tokenizer hoặc token filter **ở index time**,
- Thay mapping field,
- Chuyển từ một quy tắc chỉ có query-time sang việc bổ sung term lúc ingest,

thì cần đánh giá liệu dữ liệu hiện tại có phải xây dựng lại bằng reindex vào index mới hay không.

`_reindex` không tự copy toàn bộ mapping/settings/analyzer của nguồn. Hãy tạo index đích với cấu hình chuẩn trước khi chuyển dữ liệu, đối chiếu kết quả và quản lý ghi đồng thời khi cutover.

## 10. Các kỹ thuật bổ sung trước khi mở rộng synonym

Không phải truy vấn thiếu kết quả nào cũng do thiếu synonym. Trước khi thêm quy tắc, hãy tìm nguyên nhân chính:

| Triệu chứng | Kiểm tra trước | Phương án phù hợp hơn trong một số trường hợp |
|---|---|---|
| Khác chữ hoa/chữ thường | `lowercase` có ở index/search analyzer chưa? | Chuẩn hóa case |
| Khác dấu tiếng Việt | `asciifolding` và chính sách giữ dấu | Multi-field có dấu/không dấu |
| Gõ sai chính tả | Tỷ lệ typo và độ dài từ | Fuzzy query có giới hạn hoặc spell correction |
| Tìm mã sản phẩm | Field `sku`, format mã | `keyword` + `term`, không dùng synonym mơ hồ |
| Tìm loại sản phẩm rộng/hẹp | Taxonomy/category | Filter, category expansion có kiểm soát |
| Tìm phụ kiện tương thích | Quan hệ phụ kiện–thiết bị | Field tương thích, lookup hoặc recommendation |
| Tìm nội dung ý nghĩa gần nhau nhưng khác từ | Search lexical không tìm ra ý định | Cân nhắc semantic/vector search hoặc hybrid retrieval |
| Query chậm sau khi thêm nhiều synonym | Số term/nhánh query, profile search | Giảm quy tắc, đặt giới hạn và benchmark |

### 10.1. Fuzzy query khác synonym

Fuzzy matching xử lý lỗi chính tả ở mức chuỗi, ví dụ thiếu/thừa/thay ký tự. Nó không biết `laptop` và `máy tính xách tay` là hai cách gọi khác nhau, cũng không chắc xử lý được tên viết tắt hay khái niệm chuyên ngành.

Ngược lại, synonym không phải bộ sửa lỗi gõ. Trộn hàng loạt biến thể typo vào nhóm synonym có thể làm tăng kích thước quy tắc và khó kiểm soát hơn việc dùng chiến lược typo-tolerance phù hợp.

### 10.2. Vector search không thay thế quản trị synonym

Vector search có thể tìm document gần nghĩa dù không có cùng term, nhưng khả năng gần nghĩa của mô hình không bảo đảm đúng định nghĩa nghiệp vụ — đặc biệt khi các sản phẩm chỉ liên quan nhưng không tương đương. Một mô hình embedding vẫn có thể xem smartphone, điện thoại bàn và phụ kiện là các kết quả gần nhau.

Trong hệ thống **hybrid search**, cần kiểm thử riêng lexical synonym, vector similarity và cơ chế kết hợp/rerank. Không nên mở rộng synonym bừa bãi rồi trông đợi vector search tự “sửa” mọi kết quả không phù hợp.

## 11. Lưu ý về hiệu năng và an toàn truy vấn

### 11.1. Nhiều nhánh không phải miễn phí

Synonym mở rộng query có thể tăng số clause và công việc trên từng shard. Với nhiều nhóm synonym chồng lấn, truy vấn nhiều từ có thể tạo nhiều lựa chọn. Điều này có thể ảnh hưởng:

- CPU và thời gian thực thi trên shard.
- Dung lượng bộ nhớ tạm và công việc gộp kết quả.
- Hiệu quả cache tùy cấu trúc truy vấn.
- Thống kê relevance và thứ tự top hits.
- Thời gian chạy aggregation vì tập document match có thể lớn hơn.

Đo bằng tập truy vấn đại diện, quan sát latency p95/p99, `_profile` API khi cần, search slow log và tài nguyên của cluster. Không dựa vào một request không tải để kết luận synonym an toàn ở production.

### 11.2. Hạn chế fan-out không cần thiết

Có thể hạn chế phạm vi search khi nghiệp vụ cho phép:

- Tìm đúng field, tránh mở rộng toàn bộ `description` nếu chỉ cần `title`.
- Dùng filter `category`/`tenant_id` hoặc quyền truy cập để thu hẹp dữ liệu hợp lệ.
- Giới hạn số kết quả trả về bằng `size`; lưu ý nó không nhất thiết giảm tất cả chi phí tính toán.
- Giới hạn độ phức tạp query, số quy tắc mở rộng và độ dài đầu vào theo chính sách hệ thống.
- Với truy vấn nhạy cảm, phân quyền phải được thực thi độc lập với synonym; **synonym không được dùng thay kiểm soát truy cập**.

### 11.3. Không ghép chuỗi Query DSL tùy ý từ input

Trong Java/Spring Data Elasticsearch hoặc backend REST, hãy dùng API xây query/JSON được kiểm soát để truyền chuỗi tìm kiếm như một giá trị, thay vì ghép input người dùng vào cú pháp `query_string` theo cách làm thay đổi cấu trúc query ngoài dự kiến.

Người dùng không nên có quyền tự đổi analyzer hoặc bộ synonym ở cluster; đây là cấu hình hệ thống với ảnh hưởng tới mọi người dùng có quyền truy vấn field liên quan.

## 12. Phối hợp với Java / Spring Data Elasticsearch

Ứng dụng Java thường gửi Query DSL qua Elasticsearch Java API Client hoặc framework như Spring Data Elasticsearch. Dù API client được dùng là gì, **Elasticsearch server mới là nơi thực thi analyzer và mapping của index**.

Một luồng hợp lý:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Java / Spring Data API
    participant E as Elasticsearch
    U->>A: Nhập "smartphone"
    A->>A: Xác định field, category và tham số hợp lệ
    A->>E: match(title, "smartphone") + filter nếu có
    E->>E: title.search_analyzer -> synonym_graph
    E->>E: Truy vấn Lucene và tính _score
    E-->>A: Hits + metadata
    A-->>U: Sản phẩm phù hợp
```

Các nguyên tắc khi tích hợp:

- Khai báo mapping, index analyzer và search analyzer như cấu hình được quản lý/version hóa; đừng giả định annotation Java tự tạo đúng mọi phân tích nghiệp vụ.
- Backend có thể chọn field hoặc analyzer theo trường hợp nhưng cần kiểm soát danh sách được phép.
- Tách `match` (full-text) khỏi `term` (mã, category và các filter chính xác).
- Không biến `category` hay `sku` thành những field dùng synonym chỉ vì muốn query đơn giản hơn.
- Thu thập truy vấn không có kết quả, truy vấn bị sửa nhiều lần và phản hồi của người dùng để phát hiện nhu cầu từ đồng nghĩa thực tế.
- Khi thay đổi synonym, kiểm thử cả kết quả search, aggregation phụ thuộc tập hits và các API hiển thị/ranking.

Nếu ứng dụng có nhiều ngôn ngữ hoặc nhiều lĩnh vực, cân nhắc tách index/field/analyzer theo miền hoặc thiết kế một tầng định tuyến intent trước khi tìm kiếm. Một bộ synonym “toàn năng” áp dụng mọi loại document hiếm khi là giải pháp dễ bảo trì.

## 13. Lỗi thường gặp và chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `smartphone` không tìm được `điện thoại thông minh` | Chưa có synonym, search analyzer không áp dụng, hoặc index/search tokenization không tương thích | Xem `_mapping` và `_analyze` hai phía |
| Query từ đồng nghĩa trả quá nhiều phụ kiện/đồ không đúng | Nhóm synonym quá rộng, trộn quan hệ rộng–hẹp | Thu hẹp quy tắc, thêm negative test |
| `laptop` trả bàn phím máy tính | Quy tắc `laptop ↔ máy tính` quá rộng | Dùng `laptop ↔ máy tính xách tay` |
| Synonym nhiều từ có kết quả không đúng | Token graph, phrase query hoặc thứ tự filter không phù hợp | Dùng `synonym_graph` ở search time và test `match_phrase` |
| `term` không mở rộng đồng nghĩa | `term` không phân tích query như `match` | Chọn `match` cho full-text |
| Rule hợp lệ về mặt chữ nhưng bị lỗi lúc tạo analyzer | Sai tokenizer/filter order, lỗi cú pháp synonym hoặc tokenization quy tắc | Đọc lỗi settings và test riêng bằng `_analyze` |
| Synonym mới chưa có hiệu lực | Chưa cập nhật/reload đúng cách theo nguồn rules | Xác minh phiên bản và cơ chế update, test analyzer hiệu lực |
| Query trước đúng, sau update lại sai | Quy tắc chồng lấn, mơ hồ hoặc hồi quy không được test | Rollback version rules, chạy regression suite |
| Query nhanh lúc thử nhưng chậm khi tải tăng | Query expansion tạo thêm nhánh và tăng số hit | Benchmark tải đồng thời, giới hạn quy tắc và profile |
| Search khớp danh mục sai dù title có từ đúng | Dùng synonym thay taxonomy hoặc thiếu category filter | Tách nhu cầu category/intent khỏi synonym |
| Truy vấn tiếng Việt không dấu tìm sai nhiều | Folding làm trùng term khác nghĩa | Multi-field có dấu/không dấu, điều chỉnh boost |
| Không thể đổi mapping/analyzer cũ tại chỗ | Analyzer index-time đã tạo term cố định trong Lucene | Tạo index mới và reindex có kiểm thử |

### Checklist chẩn đoán ngắn

```text
[ ] Đã xác định ngữ cảnh và ý định truy vấn?
[ ] Field đang tìm là text hay keyword?
[ ] Mapping có search_analyzer đúng tên?
[ ] _analyze của index và search tạo term/graph như dự kiến?
[ ] Các quy tắc có tránh nhầm rộng–hẹp, phụ kiện và từ viết tắt đa nghĩa?
[ ] Query DSL thực sự sử dụng analyzer đã kiểm tra?
[ ] Positive test và negative test đều đạt?
[ ] Precision/recall và thứ hạng sau update có cải thiện?
[ ] Latency/tài nguyên sau mở rộng có chấp nhận được?
[ ] Có version, chủ sở hữu và phương án rollback?
```

## 14. Câu hỏi tự kiểm tra

1. `Laptop` và `máy tính xách tay` có thể là từ đồng nghĩa trong miền nào? Vì sao `laptop` và `máy tính` là quy tắc có rủi ro?
2. Tại sao `ốp lưng điện thoại` không nên được coi là từ đồng nghĩa của `smartphone`?
3. Cặp đồng nghĩa `ES ↔ Elasticsearch` có thể hợp lý trong lĩnh vực nào, và vì sao không nên áp dụng cho mọi index?
4. Quy tắc `a, b` và `a => b` khác nhau như thế nào về hướng xử lý?
5. Vì sao `synonym_graph` được ưu tiên cho đồng nghĩa nhiều token ở search time?
6. Khi thay index-time synonym sau khi đã ingest dữ liệu lớn, vì sao có thể cần reindex?
7. Trong lab, vì sao baseline tìm `smartphone` không có hit, còn safe tìm được `p01`?
8. Vì sao broad tìm `smartphone` có thể trả thêm `p02` và `p03`?
9. Trong lab, query `laptop` với safe và broad dự kiến có các ID nào?
10. Tính precision và recall cho query `smartphone` khi broad trả `p01, p02, p03` nhưng chỉ `p01` thực sự phù hợp.
11. Vì sao số hit tăng không chứng minh chất lượng truy vấn tốt hơn?
12. Thêm `filter category = phone` có thay thế nhu cầu thiết kế synonym đúng hay không?
13. Vì sao `term` query không được dùng để kiểm tra việc mở rộng synonym của `match`?
14. Khi thay search-time synonym, có phải mọi trường hợp đều cần reindex không? Có phải mọi thay đổi inline đều có thể reload ngay không?
15. Tại sao nên có cả negative test và chỉ số theo thứ hạng như Precision@K?
16. Với dữ liệu tiếng Việt, việc dùng `asciifolding` có thể dẫn đến đánh đổi gì?
17. Khi Java client gửi `match(title, "smartphone")`, thành phần nào thực hiện synonym expansion?
18. Nếu mở rộng synonym khiến latency p95 tăng mạnh, cần kiểm tra những nhóm nguyên nhân nào?

**Đáp án định hướng:**

1. Catalog máy tính xách tay; `máy tính` là khái niệm rộng gồm nhiều thiết bị không phải laptop.
2. Vì đó là phụ kiện của điện thoại, không phải loại điện thoại.
3. Tài liệu kỹ thuật Elasticsearch; `ES` đa nghĩa tùy lĩnh vực.
4. `a, b` biểu diễn các dạng tương đương; `a => b` có hướng từ trái sang phải.
5. Vì graph thể hiện được các quan hệ nhiều vị trí token và giúp những query hỗ trợ graph giữ semantics của cụm từ.
6. Các term đã ghi trong chỉ mục không tự thay đổi theo rules mới.
7. Baseline không có term `smartphone`; safe mở rộng sang cụm `dien thoai thong minh` hiện diện trong `p01`.
8. Vì bộ rộng dùng cụm `dien thoai`, có trong title của điện thoại bàn và ốp lưng.
9. Safe: `p04, p05`; broad: `p04, p05, p06`.
10. Precision = `1/3 ≈ 33,3%`; recall = `1/1 = 100%`.
11. Những hit bổ sung có thể không phù hợp ý định.
12. Không; filter chỉ thu hẹp dữ liệu trong trường hợp category đáng tin và có phạm vi phù hợp.
13. `term` không phân tích chuỗi tìm kiếm qua analyzer như `match`.
14. Không nhất thiết reindex nếu chỉ thay search-time; nhưng khả năng cập nhật/reload phụ thuộc cấu hình và phiên bản.
15. Để phát hiện kết quả sai và chất lượng của top K, không chỉ đo số lượng hit.
16. Tăng khả năng tìm không dấu nhưng có thể gộp từ khác nghĩa và giảm precision.
17. Analyzer của field trên Elasticsearch server, không phải chuỗi Java tự động suy synonym.
18. Số nhánh query, quy tắc synonym chồng lấn, độ rộng tập match, shard, tài nguyên và concurrency.

## 15. Ghi nhớ

**Từ đồng nghĩa phải được định nghĩa theo miền nghiệp vụ và mục tiêu tìm kiếm, không chỉ theo sự giống nhau bề mặt của từ ngữ.** Với `smartphone`, mở rộng sang `điện thoại thông minh` có thể khắc phục thiếu kết quả; mở rộng tiếp thành `điện thoại` có thể kéo theo điện thoại bàn, phụ kiện và nhiều document sai ý định. Việc tăng recall phải được xem cùng precision, relevance, latency và khả năng quản trị.

Khi triển khai, hãy đi theo chu trình **xác định ngữ nghĩa → giới hạn phạm vi → chọn hướng và search analyzer → kiểm tra `_analyze` → đánh giá positive/negative queries → đo precision/recall/thứ hạng → triển khai có version và rollback**. Đây là nền tảng để kết hợp Query DSL, BM25/relevance scoring, aggregation, vector search, tối ưu truy vấn, phân quyền và các ứng dụng Java/Spring Data Elasticsearch mà vẫn giữ chất lượng tìm kiếm nhất quán.

# ICU analysis trong chuẩn hóa Unicode và xử lý đa ngôn ngữ với Elasticsearch

## 1. Bài toán và mục tiêu

Trong chương **Ngôn ngữ tìm kiếm** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, chúng ta học cách xử lý văn bản Unicode và dữ liệu đa ngôn ngữ bằng **ICU Analysis plugin**. Module Elasticsearch còn bao gồm lập chỉ mục document, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch. ICU analysis là một công cụ quan trọng khi dữ liệu chứa nhiều hệ chữ viết, dấu thanh, chữ hoa/thường và các dạng biểu diễn Unicode tương đương.

Ví dụ một hệ thống tìm kiếm sản phẩm toàn cầu có các tên:

- `Café Việt Nam` và `Cafe Viet Nam`.
- `ＡＢＣ` và `ABC` (ký tự Latin full-width và thông thường).
- `東京`, `こんにちは`, `你好`, `สวัสดี` và nhiều văn bản khác nhau về cách xác định ranh giới từ.
- Tên người có dấu, tên địa điểm và nhãn thương hiệu cần sắp xếp theo **quy tắc ngôn ngữ**, không đơn thuần theo thứ tự mã Unicode.

Nếu chỉ so sánh byte hoặc ký tự nguồn, những biến thể gần nhau có thể không khớp. Ngược lại, nếu gộp mọi dấu và mọi kiểu chữ thành một dạng duy nhất, những tên thực sự khác nghĩa có thể trở nên khó phân biệt. Vì thế **chuẩn hóa đúng** không có nghĩa “xóa hết dấu”, mà là **chọn mức độ tương đương phù hợp với nghiệp vụ và ngôn ngữ**.

Kết thúc bài, bạn có thể:

1. Giải thích sự khác nhau giữa Unicode normalization, case folding, accent folding, tokenization, transliteration và collation.
2. Chuẩn bị và kiểm tra plugin `analysis-icu` trên cluster self-managed.
3. Dùng `_analyze` để so sánh `standard`, `icu_analyzer` và analyzer tự định nghĩa.
4. Tạo mapping với `icu_tokenizer`, `icu_folding`, `icu_normalizer` và `icu_collation_keyword`.
5. Phân tích những hạn chế khi tìm kiếm tiếng Việt và nhiều ngôn ngữ, đặc biệt ở word segmentation và relevance scoring.
6. Lập kế hoạch kiểm thử/reindex khi thay đổi analyzer hoặc phiên bản ICU/Elasticsearch.

## 2. Unicode và những khái niệm cần phân biệt

### 2.1. Một cách hiển thị có thể có nhiều cách mã hóa

Unicode định nghĩa **code point** cho ký tự. Văn bản nhìn như cùng một chữ có thể được biểu diễn bằng các chuỗi code point khác nhau:

```text
"é" dạng dựng sẵn (precomposed): U+00E9
"é" dạng kết hợp (decomposed):  U+0065 U+0301
```

Trong nhiều giao diện, hai dạng trên trông giống nhau. Nhưng nếu so khớp chuỗi ở cấp code point mà không chuẩn hóa, chúng **khác nhau**. Tiếng Việt có nhiều dấu thanh và dấu phụ, nên vấn đề này càng thường gặp khi dữ liệu đi qua bàn phím, CSV, API, OCR hoặc nhiều hệ điều hành.

Ngoài code point, còn có **grapheme cluster**: một đơn vị người đọc nhận là một ký tự hiển thị có thể gồm nhiều code point. Trong Java, chỉ số chuỗi theo UTF-16 code units cũng không luôn đồng nhất với số code point hay số grapheme. Khi đọc offset từ `_analyze` hoặc xây highlighting, đừng hiểu offset là số byte UTF-8.

### 2.2. Bốn dạng normalization Unicode

| Dạng | Ý nghĩa | Dùng khi nào? |
|---|---|---|
| **NFC** | Canonical decomposition rồi composition: đưa các chuỗi tương đương chuẩn tắc về dạng dựng sẵn khi có thể. | Muốn đồng nhất biểu diễn mà hạn chế thay đổi ý nghĩa ký tự. |
| **NFD** | Canonical decomposition: tách các ký tự thành thành phần chuẩn tắc. | Một số pipeline cần xử lý mark riêng; không đồng nghĩa xóa dấu. |
| **NFKC** | Compatibility decomposition rồi composition: gộp thêm những khác biệt mang tính tương thích. | Tìm kiếm chấp nhận các dạng trình bày như full-width/half-width hoặc một số dạng compatibility. |
| **NFKD** | Compatibility decomposition, giữ dạng tách. | Dùng trong pipeline xử lý chuyên biệt; cần kiểm thử tác động ngữ nghĩa. |

**Canonical equivalence** và **compatibility equivalence** không giống nhau: các dạng tương thích đôi khi mang thông tin quan trọng trong tên sản phẩm, ký hiệu kỹ thuật hoặc định dạng văn bản. Chọn NFKC cho mọi field mà không đánh giá có thể làm mất những khác biệt người dùng muốn giữ.

**Case folding** còn có mục tiêu khác: chuẩn hóa chữ hoa/chữ thường theo quy tắc Unicode phục vụ so khớp không phân biệt case, có thể phức tạp hơn thao tác `toLowerCase()` thông thường. **Accent folding** làm giảm khác biệt dấu để người dùng nhập không dấu vẫn có cơ hội khớp nội dung có dấu; đây là một lựa chọn tìm kiếm, không phải khẳng định hai từ luôn đồng nghĩa.

### 2.3. Bảng phân biệt thuật ngữ

| Thuật ngữ | Thay đổi điều gì? | Không tự giải quyết điều gì? |
|---|---|---|
| Normalization | Chuẩn hóa biểu diễn Unicode tương đương. | Không tự hiểu nghĩa hoặc tách từ đúng cho mọi ngôn ngữ. |
| Case folding | Xử lý khác biệt chữ hoa/chữ thường theo Unicode. | Không phải stemming, synonym hay dịch ngôn ngữ. |
| Accent folding | Có thể gộp một số khác biệt dấu/chữ có dấu. | Không bảo đảm giữ mọi cặp từ khác nghĩa. |
| Tokenization | Tách chuỗi thành token theo ranh giới từ hoặc quy tắc riêng. | Không tự bảo đảm phân tích hình thái/ngữ nghĩa sâu. |
| Transliteration | Chuyển hệ chữ viết/biểu diễn, như ký tự Hán sang dạng Latin. | **Không phải dịch nghĩa** và không luôn duy nhất. |
| Collation | Tạo thứ tự so sánh/sắp xếp theo locale. | Không tương đương analyzer full-text hay ranking theo relevance. |

## 3. ICU Analysis plugin thêm gì cho Elasticsearch?

**ICU** là *International Components for Unicode*, thư viện hỗ trợ xử lý Unicode và ngôn ngữ. Plugin **ICU Analysis** kết hợp Lucene ICU với Elasticsearch, bổ sung các thành phần phục vụ phân tích văn bản và sắp xếp:

| Thành phần | Tên khi cấu hình | Công dụng |
|---|---|---|
| Built-in analyzer | `icu_analyzer` | Một pipeline sẵn có gồm ICU normalization, tokenization và folding. |
| Tokenizer | `icu_tokenizer` | Tách từ dựa trên ranh giới Unicode, có hỗ trợ tốt hơn cho một số hệ chữ châu Á. |
| Character filter | `icu_normalizer` | Chuẩn hóa văn bản **trước** bước tokenization. |
| Token filter | `icu_normalizer` | Chuẩn hóa **từng token** sau tokenizer. |
| Token filter | `icu_folding` | Folding Unicode theo UTR #30, bao gồm normalization. |
| Token filter | `icu_transform` | Chuyển đổi/transliteration bằng ICU transform ID. |
| Kiểu field | `icu_collation_keyword` | Lưu collation key để sort theo locale. |

Lưu ý **`icu_normalizer` tồn tại cả ở nhóm character filter và token filter**, nên khi nhìn một cấu hình phải xem nó nằm ở khóa `char_filter` hay `filter`. Tài liệu Elastic khuyến nghị cân nhắc dùng normalization character filter để chuẩn hóa trước khi tách token.

**`icu_folding` đã bao gồm Unicode normalization.** Không nhất thiết phải dùng đồng thời `icu_folding` và `icu_normalizer` trong mọi analyzer. Thêm nhiều bước xử lý không tự khiến truy vấn “chuẩn hơn”, đôi khi chỉ tạo công việc dư hoặc thay đổi nghĩa.

### 3.1. Pipeline `icu_analyzer`

Analyzer có sẵn `icu_analyzer` sử dụng:

```mermaid
flowchart LR
    A["Unicode input"] --> B["icu_normalizer<br/>character filter"]
    B --> C["icu_tokenizer"]
    C --> D["icu_folding<br/>token filter"]
    D --> E["Token stream<br/>term / position / offset"]
```

Tham số analyzer `method` chấp nhận `nfc`, `nfkc` hoặc `nfkc_cf` (mặc định `nfkc_cf`); `mode` hỗ trợ `compose` (mặc định) và `decompose`. Đây là cấu hình thành phần ICU, không phải tùy chọn bật “dịch” hay “stem” ngôn ngữ.

## 4. Chuẩn bị môi trường và kiểm tra plugin

### 4.1. Với Elasticsearch self-managed

Ở môi trường tự quản lý, kiểm tra trước xem plugin đã được cài trên tất cả node cần dùng chưa. Khi **chưa cài** và có quyền vận hành, công cụ plugin có lệnh:

```bash
# Chạy tại thư mục cài Elasticsearch trên từng node self-managed.
bin/elasticsearch-plugin install analysis-icu
```

Tùy quyền file hệ thống có thể cần chạy bằng tài khoản sở hữu bộ cài hoặc theo hướng dẫn quản trị. Plugin phải được cài **trên mọi node trong cluster** và mỗi node cần được **khởi động lại sau khi cài**. Với cluster đang hoạt động, hãy dùng quy trình maintenance/rolling restart được hỗ trợ thay vì dừng đồng thời tất cả node.

Plugin cần **phiên bản tương thích với bản Elasticsearch** đang chạy. Nếu cài offline, sử dụng đúng gói ZIP dành cho phiên bản đó và xác minh nguồn/tính toàn vẹn. Khi nâng cấp Elasticsearch, cần kiểm tra và nâng cấp/cài lại plugin theo quy tắc quản lý plugin của phiên bản triển khai.

Nếu dùng Elastic Cloud Hosted, ECK hoặc nền tảng được quản lý, cách bật plugin tùy phương thức triển khai; **không mặc định lệnh shell trên chạy được trong cluster do nhà cung cấp quản lý**.

Trong Kibana Dev Tools, có thể kiểm tra metadata plugin:

```http
GET /_nodes/plugins?filter_path=nodes.*.name,nodes.*.plugins.name
```

Hãy xác nhận mỗi node liên quan có `analysis-icu` trong danh sách plugin. Có thể kiểm tra khả năng gọi analyzer bằng một request đọc:

```http
POST /_analyze
{
  "analyzer": "icu_analyzer",
  "text": "Café"
}
```

Nếu gặp lỗi **unknown analyzer** hoặc **unknown tokenizer/token filter**, hãy kiểm tra plugin, phiên bản, tên thành phần và node chưa restart trước khi sửa Query DSL. Những ví dụ tiếp theo giả sử plugin đã sẵn sàng.

### 4.2. Điều kiện của bài lab

- Một cluster Elasticsearch có ICU Analysis plugin và quyền gọi Analyze API, tạo index, ghi và search.
- Kibana Dev Tools Console hoặc curl kết nối đúng cluster.
- Một index riêng tên `lab-icu-search-004` chưa tồn tại; không chạy lệnh tạo/xóa trên dữ liệu production.
- Lab một primary, không replica chỉ để thực hành trên một data node; cấu hình production phải theo yêu cầu chịu lỗi.

## 5. Dùng `_analyze` để quan sát Unicode normalization

### 5.1. Thử `standard` và `icu_analyzer`

```http
POST /_analyze
{
  "analyzer": "standard",
  "text": "Café ＡＢＣ"
}

POST /_analyze
{
  "analyzer": "icu_analyzer",
  "text": "Café ＡＢＣ"
}
```

Đặt hai response cạnh nhau, so sánh `tokens[].token`, `position`, `start_offset`, `end_offset`. Với ICU folding, bạn thường sẽ thấy dạng token gần `cafe` và `abc` (cần kiểm tra trên phiên bản đang sử dụng). Đừng dự đoán chính xác mọi offset hoặc cấu trúc token đối với văn bản đa hệ chữ viết nếu chưa xem output thực tế.

Thử thêm các chuỗi `"CAFÉ"`, `"cafe"` và `"Ｃａｆｅ"` bằng **những request riêng**:

```http
POST /_analyze
{
  "analyzer": "icu_analyzer",
  "text": "CAFÉ"
}

POST /_analyze
{
  "analyzer": "icu_analyzer",
  "text": "cafe"
}

POST /_analyze
{
  "analyzer": "icu_analyzer",
  "text": "Ｃａｆｅ"
}
```

Câu hỏi cần trả lời: các đầu vào khác nhau có hội tụ thành cùng term để truy vấn được hay không? Nếu có, hãy nhớ đó là kết quả **của pipeline đã chọn**, không phải của việc Elasticsearch tự hiểu mọi cách viết đều tương đương.

### 5.2. So sánh NFC và NFKC_CF bằng character filter

Để chỉ quan sát normalization **trước tokenizer**, dùng `icu_normalizer` với cấu hình tùy chỉnh:

```http
POST /_analyze
{
  "char_filter": [
    {
      "type": "icu_normalizer",
      "name": "nfc"
    }
  ],
  "tokenizer": "keyword",
  "text": "Ｃａｆｅ"
}

POST /_analyze
{
  "char_filter": [
    {
      "type": "icu_normalizer",
      "name": "nfkc_cf"
    }
  ],
  "tokenizer": "keyword",
  "text": "Ｃａｆｅ"
}
```

Tokenizer `keyword` giữ toàn chuỗi thành **một token**, nên kết quả giúp nhìn riêng tác động của normalization. Dạng `nfc` chủ yếu giải quyết canonical equivalence, còn `nfkc_cf` thêm compatibility folding và case folding; ở ví dụ full-width Latin, bạn có thể thấy khác biệt rõ hơn.

Để so sánh hai cách viết có cùng nội dung nhưng thứ tự mã Unicode khác nhau:

```http
POST /_analyze
{
  "char_filter": [
    { "type": "icu_normalizer", "name": "nfc" }
  ],
  "tokenizer": "keyword",
  "text": "Café"
}

POST /_analyze
{
  "char_filter": [
    { "type": "icu_normalizer", "name": "nfc" }
  ],
  "tokenizer": "keyword",
  "text": "Café"
}
```

Ở request thứ hai, chữ `é` là **e + combining acute accent**, không phải ký tự `é` dựng sẵn. Nếu editor hoặc hệ thống nhập liệu tự chuẩn hóa dữ liệu trước khi gửi, có thể hai request đã giống hệt nhau; hãy kiểm tra code point nguồn khi cần thử nghiệm nghiêm ngặt.

### 5.3. Đọc offset khi normalization thay đổi chuỗi

Phản hồi `_analyze` cung cấp `token`, `position`, `start_offset`, `end_offset`; những offset liên hệ với nguồn và có thể được character filter hiệu chỉnh khi thay độ dài chuỗi. **Offset không phải byte offset UTF-8**. Khi một token bị biến đổi từ nhiều code point thành ít code point hơn, độ dài `token` không nhất thiết bằng `end_offset - start_offset`.

Trong Java, việc trích đoạn bằng offset cần chú ý biểu diễn UTF-16 và cách Elasticsearch/Lucene tính offset; càng không nên cắt byte UTF-8 trực tiếp bằng những chỉ số này. Nếu thử nghiệm liên quan emoji hoặc combining marks, hãy kiểm tra highlight trên dữ liệu thật.

## 6. ICU tokenizer và phân đoạn từ đa ngôn ngữ

`icu_tokenizer` dựa trên **Unicode Text Segmentation (UAX #29)** và thêm các kỹ thuật phù hợp với một số ngôn ngữ châu Á. Nó có xử lý theo từ điển cho một số ngôn ngữ như **Thái, Lào, Trung, Nhật, Hàn**; tài liệu cũng đề cập quy tắc đặc biệt cho Myanmar và Khmer.

Thử hai tokenizer, giữ filter giống nhau để so sánh:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "東京大学で検索"
}

POST /_analyze
{
  "tokenizer": "icu_tokenizer",
  "filter": ["icu_folding"],
  "text": "東京大学で検索"
}

POST /_analyze
{
  "tokenizer": "icu_tokenizer",
  "filter": ["icu_folding"],
  "text": "你好世界"
}

POST /_analyze
{
  "tokenizer": "icu_tokenizer",
  "filter": ["icu_folding"],
  "text": "สวัสดีประเทศไทย"
}
```

Không nên ghi cứng số token dự kiến trong bài giảng: dữ liệu từ điển và thuật toán ICU có thể được điều chỉnh theo phiên bản. Hãy quan sát chính xác token/position/offset trên cluster và đánh giá **khả năng tìm kiếm** thay vì chỉ số lượng token.

**ICU tokenizer không phải bộ phân tích hình thái toàn diện cho mọi ngôn ngữ.** Với tiếng Nhật, tiếng Hàn hoặc tiếng Trung có thể cần plugin/analyzer chuyên biệt cho stemming, reading forms, decomposition hoặc segmentation theo nghiệp vụ. Với tiếng Việt, khoảng trắng tách **âm tiết** chứ không nhất thiết tách **từ ghép**: ICU giúp xử lý Unicode nhưng không tự biến `điện thoại` thành một thực thể ngữ nghĩa có một token duy nhất.

### 6.1. Tiếng Việt: “không dấu” có phải tương đương không?

Ví dụ:

```http
POST /_analyze
{
  "tokenizer": "icu_tokenizer",
  "filter": ["icu_folding"],
  "text": "Điện thoại ở Hà Nội"
}

POST /_analyze
{
  "tokenizer": "icu_tokenizer",
  "text": "Điện thoại ở Hà Nội"
}
```

So sánh hai token stream để đánh giá cách viết có dấu/không dấu. **Không khẳng định mọi ký tự tiếng Việt đều chuyển thành Latin không dấu giống cách người dùng gõ**: ICU folding có quy tắc Unicode riêng; ví dụ chữ `đ` không nên được giả định là sẽ luôn thành `d` trong mọi cấu hình. Nếu nghiệp vụ yêu cầu truy vấn `dien thoai` khớp chính xác `điện thoại`, hãy thiết kế bộ test gồm những ca có `đ`, dấu thanh và dạng Unicode kết hợp, rồi bổ sung xử lý thích hợp.

Tìm kiếm không dấu có thể tăng recall nhưng giảm precision. Ví dụ `má`, `mà`, `mả` và `ma` có thể bị gộp ở mức dấu; việc đó hữu ích cho người dùng nhập thiếu dấu nhưng cũng gây kết quả không mong muốn.

## 7. Thiết kế custom ICU analyzer và mapping nhiều field

Hãy tạo index lab `lab-icu-search-004` gồm hai chiến lược phân tích: một field tìm kiếm **folding rộng**, một field **canonical normalization bảo toàn dấu hơn**, và một multi-field để **sort theo locale**.

```http
PUT /lab-icu-search-004
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "char_filter": {
        "normalize_nfc": {
          "type": "icu_normalizer",
          "name": "nfc"
        }
      },
      "analyzer": {
        "catalog_icu_fold": {
          "type": "custom",
          "tokenizer": "icu_tokenizer",
          "filter": ["icu_folding"]
        },
        "catalog_icu_nfc": {
          "type": "custom",
          "char_filter": ["normalize_nfc"],
          "tokenizer": "icu_tokenizer"
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "analyzer": "catalog_icu_fold",
        "fields": {
          "raw": {
            "type": "keyword"
          },
          "sort_vi": {
            "type": "icu_collation_keyword",
            "language": "vi",
            "country": "VN",
            "index": false
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "catalog_icu_nfc"
      },
      "brand": {
        "type": "keyword"
      }
    }
  }
}
```

Ở mapping trên:

- `name`: dùng `icu_tokenizer + icu_folding`, ưu tiên khả năng tìm kiếm không phân biệt một số khác biệt case/dấu.
- `name.raw`: kiểu `keyword`, thích hợp so khớp chính xác nguyên giá trị khi ứng dụng cần phân biệt dạng viết.
- `name.sort_vi`: kiểu `icu_collation_keyword`, lưu khóa sắp xếp theo locale tiếng Việt; `index: false` vì ví dụ chỉ cần sort bằng doc values, không cần query field này.
- `description`: dùng char filter NFC trước ICU tokenization, giữ khác biệt dấu/case hơn so với pipeline folding rộng.
- `product_id` và `brand`: `keyword`, tránh phân tích theo từ như tên mô tả.

**Không tạo index trực tiếp trên production chỉ để thử analyzer.** Tên lab là tách biệt nhưng không thay thế chính sách phân quyền hay ranh giới cluster. Khi index đã tồn tại, không dùng lệnh `DELETE` để chạy lại nếu chưa xác minh quyền sở hữu dữ liệu.

### 7.1. Kiểm tra analyzer theo field

```http
GET /lab-icu-search-004/_mapping
GET /lab-icu-search-004/_settings

POST /lab-icu-search-004/_analyze
{
  "field": "name",
  "text": "Café Việt Nam"
}

POST /lab-icu-search-004/_analyze
{
  "field": "description",
  "text": "Café Việt Nam"
}
```

Chạy hai request Analyze API trên **cùng chuỗi** để xem khác biệt về token. Không suy ra kết quả của một field từ analyzer của field kia. Nếu cả hai dùng cấu hình normalization khác nhau, truy vấn vào nhầm field có thể không hoạt động như mong muốn.

## 8. Thực hành ghi, tìm kiếm và so sánh kết quả

Thêm dữ liệu:

```http
PUT /lab-icu-search-004/_doc/p001?refresh=wait_for
{
  "product_id": "p001",
  "name": "Café Việt Nam",
  "description": "Hạt cà phê rang xay tại Hà Nội",
  "brand": "Demo Brand"
}

PUT /lab-icu-search-004/_doc/p002?refresh=wait_for
{
  "product_id": "p002",
  "name": "Cafe Viet Nam",
  "description": "Sản phẩm cho người yêu cà phê",
  "brand": "Demo Brand"
}

PUT /lab-icu-search-004/_doc/p003?refresh=wait_for
{
  "product_id": "p003",
  "name": "Áo thể thao",
  "description": "Trang phục hoạt động ngoài trời",
  "brand": "Demo Wear"
}
```

Các lệnh `refresh=wait_for` chỉ nhằm bảo đảm search thấy dữ liệu trong bài lab; đừng dùng như lựa chọn mặc định cho mọi document ở hệ thống ingest lớn.

Tìm kiếm full-text trên `name`:

```http
GET /lab-icu-search-004/_search
{
  "_source": ["product_id", "name"],
  "query": {
    "match": {
      "name": "cafe"
    }
  }
}
```

Với pipeline folding tương thích, `p001` và `p002` dự kiến đều có thể khớp `cafe`. Nhưng số hit và thứ tự theo `_score` thực tế phụ thuộc token được sinh ra, dữ liệu index, thống kê term và các điều kiện truy vấn.

Đối chiếu với truy vấn khớp đúng trên `name.raw`:

```http
GET /lab-icu-search-004/_search
{
  "query": {
    "term": {
      "name.raw": "Café Việt Nam"
    }
  }
}
```

Ở đây `p001` phù hợp với giá trị chính xác được lập chỉ mục trên `name.raw`; `p002` không tự được đưa vào chỉ vì từ `Cafe` gần giống `Café`. `term` query trên `keyword` không áp dụng analyzer full-text của `name`.

Hãy chú ý rằng **`_source` không bị thay thành văn bản đã folding**. Elasticsearch dùng analyzer để lập chỉ mục term; chuỗi JSON gốc tiếp tục được lưu theo cấu hình `_source` của index.

### 8.1. Khi nào cần đồng nhất analyzer index-time và search-time?

Thông thường `match` dùng analyzer phù hợp với mapping field ở search time. Nếu dùng `search_analyzer` khác, cần kiểm tra **tương thích token stream**. Ví dụ chỉ folding ở lúc truy vấn nhưng index lưu dạng gốc có thể khiến term phân tích khi search không tồn tại trong inverted index. Ngược lại, dùng folding mạnh ở cả hai phía giúp recall nhưng cũng có nguy cơ tạo false positives.

Khi cần hai hành vi khác nhau, ưu tiên **multi-fields**:

```text
name          -> tìm kiếm rộng theo ICU folding
name.raw      -> so khớp chính xác nhãn đầy đủ
name.sort_vi  -> sắp xếp tên theo quy tắc tiếng Việt
```

Với các nghiệp vụ phức tạp hơn có thể thêm field dùng language-specific analyzer hoặc synonym pipeline, nhưng không nên dùng một analyzer duy nhất cho mọi trường và mọi ngôn ngữ.

## 9. ICU collation: sắp xếp theo locale khác với tìm kiếm

Sắp xếp chuỗi theo thứ tự byte hoặc mã Unicode có thể không đúng thứ tự bảng chữ cái của ngôn ngữ. **Collation** dùng quy tắc locale để xây dựng thứ tự so sánh, ví dụ khi sắp xếp tên người, địa danh hay tên sản phẩm.

Trong plugin ICU, kiểu field **`icu_collation_keyword`** được khuyến nghị để tạo khóa sort. Đây là hướng tiếp cận phù hợp hơn so với token filter **`icu_collation` đã bị đánh dấu deprecated**. Không nên dùng collation key như một token full-text có thể đọc bằng mắt.

Ví dụ trên index vừa tạo:

```http
GET /lab-icu-search-004/_search
{
  "_source": ["product_id", "name"],
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "name.sort_vi": {
        "order": "asc"
      }
    },
    {
      "product_id": {
        "order": "asc"
      }
    }
  ]
}
```

Chú ý thứ tự trả về `_source.name`, không cần giải mã `sort` key nội bộ. Collation có thể dùng các tham số như `language`, `country`, `strength`, `decomposition` và `numeric`. Sắp xếp theo locale khác với xếp hạng full-text theo `_score`:

| Câu hỏi | Công cụ phù hợp |
|---|---|
| “Document nào liên quan nhất tới truy vấn `cafe`?” | `match`, analyzer và relevance scoring. |
| “Tên nào đứng trước theo thứ tự từ điển tiếng Việt?” | Sort trên `icu_collation_keyword` theo locale đã chọn. |
| “Tên có khớp nguyên văn `Café Việt Nam` không?” | `keyword` hoặc một chiến lược exact-match được thiết kế riêng. |

### 9.1. Độ mạnh collation (`strength`)

Các mức phổ biến có `primary`, `secondary`, `tertiary`, `quaternary`, `identical`:

- `primary`: ưu tiên khác biệt cơ bản của ký tự theo locale; một số khác biệt về dấu hoặc case có thể chưa được xem xét.
- `secondary`: thường xét thêm khác biệt thứ cấp như dấu khi locale định nghĩa.
- `tertiary`: thường xét thêm khác biệt về case/biến thể ký tự theo quy tắc collation.
- Các mức cao hơn cho phép phân biệt chi tiết hơn theo ICU.

**Đây không phải mô tả cố định cho mọi ngôn ngữ.** Quy tắc cụ thể phụ thuộc locale, Unicode collation tailoring và phiên bản ICU. Nếu cần `numeric: true`, các chuỗi chứa số có thể được sắp xếp theo giá trị số của chữ số trong collation thay vì chỉ theo thứ tự chữ số đơn lẻ; hãy thử trên dữ liệu ví dụ `model-9` và `model-21`.

Đừng quyết định `strength` chỉ vì muốn sort “đẹp”: nó cũng có thể thay đổi các trường hợp coi là tương đương. Cần bộ test tên bản địa và yêu cầu sản phẩm.

## 10. Transliteration với `icu_transform`

**Transliteration** chuyển một hệ chữ viết/biểu diễn sang dạng khác, như chữ Hán, Cyrillic hoặc kana sang ký tự Latin. Plugin có token filter `icu_transform` nhận `id` là chuỗi quy tắc transform của ICU.

Ví dụ analyzer minh họa, dùng `keyword` tokenizer để dễ nhìn toàn chuỗi:

```http
PUT /lab-icu-transform-004
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "filter": {
        "any_latin_ascii": {
          "type": "icu_transform",
          "id": "Any-Latin; NFD; [:Nonspacing Mark:] Remove; NFC"
        }
      },
      "analyzer": {
        "transliterate_demo": {
          "type": "custom",
          "tokenizer": "keyword",
          "filter": ["any_latin_ascii"]
        }
      }
    }
  }
}

POST /lab-icu-transform-004/_analyze
{
  "analyzer": "transliterate_demo",
  "text": "你好"
}

POST /lab-icu-transform-004/_analyze
{
  "analyzer": "transliterate_demo",
  "text": "こんにちは"
}
```

Ví dụ tài liệu Elastic minh họa kết quả Latin hóa `你好` thành dạng gần `ni hao`; kết quả chi tiết phụ thuộc quy tắc và dữ liệu ICU trong phiên bản hiện hành.

**Transliteration không phải dịch nghĩa**. Hai tên ở hệ chữ khác nhau có thể tạo cùng một dạng Latin; một tên cũng có thể có nhiều cách Romanization hợp lệ. Vì vậy nên giữ bản gốc, sử dụng field bổ trợ khi cần, không ghi đè tên pháp lý hoặc tên thương hiệu chỉ bằng dạng transliteration.

Một số use case:

- Tăng khả năng truy xuất khi người dùng gõ bằng Latin còn dữ liệu ở hệ chữ khác.
- Bổ sung field tìm kiếm riêng cho tên địa danh/nhãn hàng quốc tế.
- Hỗ trợ tìm kiếm chéo hệ chữ trong catalog có nhiều nguồn dữ liệu.

Không mặc định mọi ngôn ngữ có chất lượng transliteration như nhau; cần kiểm thử dựa trên tập tên thực tế và chính sách biểu diễn của tổ chức.

## 11. Khi nào không nên “fold hết” dữ liệu?

Folding rộng tăng **recall** nhưng có thể giảm **precision**. Những điều cần cân nhắc:

1. **Tên người và địa danh:** dấu, case và ký tự đặc biệt có thể là một phần nhận dạng.
2. **Mã SKU, số model, mã pháp lý:** thường cần khớp chính xác; dùng `keyword` và normalizer có chủ đích thay vì analyzer toàn văn.
3. **Ngôn ngữ có phân biệt ký tự qua dấu:** xóa dấu có thể khiến các từ khác nghĩa trùng nhau.
4. **Dữ liệu từ nhiều hệ chữ:** transliteration không phải phép biến đổi một-một và không giữ được mọi sắc thái.
5. **Từ ghép:** folding ký tự không giải quyết stemming, segmentation, stop words hoặc synonym.

Mô hình multi-field là lựa chọn thực dụng:

```text
product.name          # ICU full-text, truy vấn rộng
product.name.raw      # Keyword nguyên bản, exact match
product.name.sort_vi  # ICU collation key, sắp xếp theo tiếng Việt
```

Cũng có thể tạo nhiều field cho các ngôn ngữ khác nhau (`title.vi`, `title.ja`, `title.ko`) với analyzer chuyên biệt khi hệ thống có metadata ngôn ngữ đáng tin và cần relevance tốt hơn. Không nên gắn mọi document đa ngôn ngữ vào một chiến lược duy nhất mà không đo lường.

### 11.1. ICU có thay thế language-aware analyzer không?

Không hoàn toàn. ICU tạo lớp xử lý Unicode, chuẩn hóa, tách token và collation tốt cho nhiều script; **phân tích hình thái**, stemming, synonym, compound-word splitting hay dictionary segmentation theo domain vẫn là yêu cầu riêng. Kết quả tìm kiếm tốt có thể cần:

- Analyzer chuyên ngôn ngữ, ví dụ các plugin thích hợp cho tiếng Nhật/Hàn/Trung.
- Quy tắc synonym và search-time analysis được kiểm soát.
- `multi_match` trên các field được đánh trọng số hoặc tách theo locale.
- Bộ đánh giá search relevance theo truy vấn thực tế, không chỉ ví dụ `_analyze`.

Đặc biệt với **tiếng Việt**, hãy kiểm tra các trường hợp âm tiết, từ ghép, dấu thanh, chữ `đ`, tên viết tắt và từ mượn. Không tuyên bố ICU tokenizer mặc định tự giải quyết phân đoạn từ/ngữ nghĩa tiếng Việt.

## 12. Ảnh hưởng đến Query DSL, relevance, aggregation và Java

### 12.1. Kết quả `match` phụ thuộc analyzer

Một `match` query phân tích text theo analyzer của field ở search time. Khi ICU folding biến hai cách viết thành cùng term, document có thể khớp; **điểm `_score` vẫn phụ thuộc BM25/similarity, tần suất term, độ dài field, shard statistics và truy vấn**. “Token giống nhau” không có nghĩa mọi document được xếp hạng bằng nhau.

Ngược lại, `term` trên field `text` không tự chạy analyzer như `match`; truy vấn exact trên `keyword` nên được dùng cho nhãn nguyên bản hoặc mã định danh.

### 12.2. Aggregation cần kiểu field phù hợp

Để nhóm sản phẩm theo thương hiệu, `brand: keyword` thường phù hợp hơn `name: text`. Đừng bật fielddata cho mọi field `text` chỉ để aggregate trên tên. Nếu muốn nhóm theo tên chuẩn hóa, cần thiết kế thêm field `keyword`/normalizer hoặc chiến lược key có chủ đích; hai cách viết `Café` và `Cafe` có được gộp bucket hay không là **quyết định mô hình hóa**, không phải kết quả bắt buộc của việc bật ICU search analyzer.

### 12.3. Vector search không tự dùng ICU giống inverted index

Với `dense_vector`, dữ liệu là embedding do mô hình sinh ra; ICU không tự biến vector thành một dạng đa ngôn ngữ tương đương. Pipeline tạo embedding có thể có bước chuẩn hóa đầu vào riêng, nhưng phải tương thích với mô hình và không được suy ra rằng cấu hình analyzer của field `text` cũng áp dụng cho vector.

### 12.4. Spring Data Elasticsearch

Ứng dụng Java có thể gửi document qua Elasticsearch Java API Client hoặc Spring Data Elasticsearch. Dù dùng thư viện nào, analyzer thực tế do **index settings/mapping** trên cluster quyết định. Annotation trong code không làm thay đổi ngay kiểu field đã tồn tại; kiểm tra mapping qua:

```http
GET /lab-icu-search-004/_mapping
GET /lab-icu-search-004/_settings
```

Nếu cần analyzer ICU mới cho field đã được lập chỉ mục, nhiều thay đổi analyzer index-time **đòi hỏi tạo index mới và reindex**. Nên dùng read/write alias ổn định cho ứng dụng khi triển khai schema/analyzer version mới, và kiểm tra hoạt động ghi đồng thời để không mất dữ liệu trong quá trình cutover.

## 13. Thay đổi phiên bản ICU: kiểm thử tính tương thích

ICU được cập nhật theo Unicode và cải tiến segmentation/collation. Bản cập nhật có thể bổ sung ký tự, thay đổi cách tách từ hoặc **thứ tự sort**. Vì index Elasticsearch chứa term đã được phân tích và collation keys đã lưu, khi nâng phiên bản ICU/Elasticsearch, kết quả index-time từ bản cũ có thể không hoàn toàn tương thích với analyzer/search-time hoặc collation từ bản mới.

Các tác động đáng quan tâm:

| Thành phần | Rủi ro khi nâng phiên bản | Cách kiểm chứng |
|---|---|---|
| Normalization/folding | Một số ký tự có term khác trước. | So sánh `_analyze` trên bộ Unicode regression tests. |
| ICU tokenizer | Ranh giới token có thể thay đổi với từ ngữ/hệ chữ cụ thể. | So token, position, offset trên corpus nhiều ngôn ngữ. |
| Collation | Sort key và thứ tự locale có thể khác. | So danh sách tên chuẩn trước/sau upgrade trên môi trường staging. |
| Query DSL | Search-time term không tương thích hoàn toàn với term đã index. | Chạy truy vấn chuẩn và kiểm tra recall/precision. |
| Mapping và plugin | Plugin không cài đủ hoặc khác version. | Kiểm tra plugin mọi node, log khởi động, mapping/settings. |

Elastic cảnh báo một số lần nâng phiên bản ICU/Elasticsearch có thể đòi hỏi **reindex** để bảo đảm kết quả tìm kiếm và thứ tự đúng. Không phải mọi lần nâng cấp đều chắc chắn cần reindex cho mọi index; quyết định dựa trên ghi chú tương thích và kết quả thử nghiệm thực tế.

### 13.1. Quy trình nâng cấp an toàn

1. Ghi nhận phiên bản Elasticsearch, bản plugin và analyzer settings hiện tại.
2. Lưu bộ thử nghiệm gồm chữ Latin có dấu, dạng decomposed, full-width, emoji, tiếng Việt và các hệ chữ quan trọng đối với dữ liệu.
3. Chạy `_analyze`, search và sort trên **staging** trước khi nâng cấp.
4. So sánh kết quả theo token/position, tập hit, thứ tự sort và metric relevance.
5. Nếu cần thay index analyzer hoặc collation, tạo index version mới, reindex, xác minh dữ liệu và chuyển alias có kiểm soát.
6. Giữ kế hoạch snapshot, capacity, rollback và theo dõi lỗi plugin trong tiến trình triển khai.

**Một sự khác biệt nhỏ trong `_analyze` có thể có tác động lớn** nếu field là khóa tìm kiếm phổ biến hoặc dùng trong nhiều dashboard/bộ lọc.

## 14. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| `unknown analyzer [icu_analyzer]` | Chưa cài plugin hoặc node chưa restart; gọi sai cluster. | Kiểm tra `_nodes/plugins`, version và endpoint. |
| `unknown tokenizer [icu_tokenizer]` | Plugin không hiện diện hoặc cấu hình sai. | Xác nhận plugin trên mọi node, kiểm tra tên tokenizer. |
| `Café` không khớp `cafe` | Field/search dùng analyzer khác kỳ vọng, index chưa reindex. | `GET _mapping`, `GET _settings`, `_analyze` cả hai phía. |
| `điện` và `dien` không khớp như mong muốn | ICU folding không có cùng giả định transliteration Việt của ứng dụng. | Lập bộ test có chữ `đ`; thiết kế chuyển đổi/field riêng nếu cần. |
| Kết quả tìm kiếm có nhiều false positives | Folding quá mạnh làm mất khác biệt mang nghĩa. | Bổ sung field nguyên bản, giảm mức folding hoặc rerank theo nghiệp vụ. |
| Query `term` trên `name.raw` không khớp bản không dấu | `keyword` không dùng analyzer toàn văn của `name`. | Dùng `match` trên field text hoặc cấu hình normalizer phù hợp. |
| Sort tên nhìn “sai bảng chữ cái” | Đang sort trên `keyword` thường, locale sai hoặc collation keys cũ. | Dùng `icu_collation_keyword` và test locale/version. |
| Japanese/Thai search không ra từ mong muốn | Segmentation chưa phù hợp từ điển/ngữ cảnh ngành. | So token ICU, cân nhắc analyzer chuyên ngôn ngữ. |
| Thêm `icu_folding` rồi thêm `icu_normalizer` nhưng không cải thiện | Folding đã gồm normalization; pipeline dư và chưa xử lý đúng nguyên nhân. | Đơn giản hóa pipeline, đo trên bộ test thật. |
| Sau nâng cấp thứ tự sort thay đổi | ICU collation data/rules thay đổi giữa các phiên bản. | So sánh regression, lên kế hoạch reindex khi cần. |

### 14.1. Quy trình debug gọn

1. **Xác nhận plugin:** kiểm tra tất cả node và phiên bản Elasticsearch.
2. **Đọc cấu hình:** `GET /index/_mapping` và `GET /index/_settings`.
3. **Phân tích nguồn và query:** chạy `POST /index/_analyze` với `field`, sau đó thử analyzer cụ thể.
4. **So token:** đọc `token`, `position`, `start_offset`, `end_offset`; tìm xem bước nào gộp hoặc tách sai.
5. **Kiểm tra loại truy vấn:** phân biệt `match` với `term`; xem đúng field `text`, `keyword` hay `icu_collation_keyword`.
6. **So kết quả:** kiểm tra tập hit, scoring, sort và dữ liệu gốc; khi cần nâng analyzer, thử trên index mới thay vì đổi ngay production.

## 15. Bài tập tự kiểm tra

**Bài 1 — Unicode canonical equivalence.** Vì sao hai chuỗi hiển thị “é” có thể không bằng nhau nếu so code point, và NFC làm gì?

*Gợi ý:* `U+00E9` và `U+0065 U+0301` khác biểu diễn; NFC đưa các dạng tương đương chuẩn tắc về dạng có thể so sánh nhất quán.

**Bài 2 — NFC so với NFKC_CF.** Trong ví dụ `Ｃａｆｅ`, vì sao `nfkc_cf` có thể biến chuỗi rõ rệt hơn `nfc`?

*Gợi ý:* `nfkc_cf` gộp thêm khác biệt compatibility và case; NFC chủ yếu xử lý canonical equivalence.

**Bài 3 — `icu_folding` có cần `icu_normalizer` trước đó trong mọi trường hợp không?**

*Gợi ý:* không; ICU folding đã có normalization. Chỉ ghép khi có mục đích rõ và được kiểm thử.

**Bài 4 — Ba mục tiêu, ba field.** Với tên `Café Việt Nam`, hãy chọn field cho tìm kiếm rộng, exact match và sort theo tiếng Việt.

*Gợi ý:* `name` dùng ICU folding; `name.raw` là `keyword`; `name.sort_vi` dùng `icu_collation_keyword`.

**Bài 5 — Transliteration có phải translation không?** Khi ICU transform `你好` thành `ni hao`, liệu đã dịch nghĩa câu chưa?

*Gợi ý:* chưa; đó là chuyển biểu diễn/hệ chữ. Cần giữ văn bản gốc nếu có ý nghĩa pháp lý hoặc nghiệp vụ.

**Bài 6 — Tiếng Việt không dấu.** Vì sao chỉ bật `icu_tokenizer` và `icu_folding` chưa đủ để khẳng định mọi truy vấn không dấu đều khớp từ tiếng Việt?

*Gợi ý:* cần kiểm tra `đ`, dấu tổ hợp, từ ghép và quy tắc segmentation thực tế; folding không phải bộ xử lý ngữ nghĩa.

**Bài 7 — Upgrade.** Một index tạo ở phiên bản ICU cũ đang sort tên rất tốt. Sau nâng cấp, vài tên thay thứ tự. Có thể sửa bằng cách đổi Query DSL mà không xem index hay không?

*Gợi ý:* cần kiểm tra collation key và phiên bản; có thể phải reindex, phải test trên staging và dùng alias khi cutover.

**Bài 8 — So sánh hai truy vấn.** Vì sao `match` trên `name` có thể khớp `cafe` với `Café`, nhưng `term` trên `name.raw` lại không?

*Gợi ý:* field text dùng analyzer; field keyword lưu term chính xác và `term` không chạy text analyzer.

## 16. Tài liệu tham khảo

- [Elastic — ICU Analysis plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu): tính năng, cài đặt, tương thích phiên bản và nguy cơ reindex.
- [Elastic — ICU analyzer](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-analyzer): cấu trúc và tham số `icu_analyzer`.
- [Elastic — ICU tokenizer](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-tokenizer): phân đoạn từ theo Unicode và hỗ trợ một số ngôn ngữ châu Á.
- [Elastic — ICU normalization character filter](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-normalization-charfilter): `nfc`, `nfkc`, `nfkc_cf` và `mode`.
- [Elastic — ICU normalization token filter](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-normalization): normalization theo token.
- [Elastic — ICU folding token filter](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-folding): Unicode-aware folding và `unicode_set_filter`.
- [Elastic — ICU transform token filter](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-transform): transliteration và transform ID.
- [Elastic — ICU collation keyword field](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-collation-keyword-field): sắp xếp theo locale và cấu hình collation.
- [Elastic — ICU collation token filter](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-collation): trạng thái deprecated và hướng thay thế.
- [Elastic — Manage self-managed plugins](https://www.elastic.co/docs/deploy-manage/plugins-and-custom-configuration-files/self-managed/manage-plugins): quản lý cài đặt và phiên bản plugin.

**Kết luận:** ICU Analysis giúp Elasticsearch xử lý Unicode và nhiều hệ chữ tốt hơn, nhưng cần phân biệt **normalization**, **folding**, **tokenization**, **transliteration** và **collation**. Thiết kế mapping theo mục đích từng field, kiểm chứng bằng `_analyze` và truy vấn thực tế, giữ nguyên dữ liệu gốc khi cần, và đánh giá tương thích khi nâng cấp phiên bản trước khi áp dụng cho hệ thống tìm kiếm đa ngôn ngữ.

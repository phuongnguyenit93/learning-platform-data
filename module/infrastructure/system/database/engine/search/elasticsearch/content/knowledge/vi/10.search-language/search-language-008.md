# Thiết kế bộ kiểm thử token hóa cho tiếng Việt và dữ liệu hỗn hợp

## 1. Vì sao phải kiểm thử token hóa trước khi triển khai tìm kiếm?

Một ứng dụng thương mại điện tử có các tiêu đề như **“Điện thoại Samsung Galaxy S24 5G”**, **“Cà phê rang xay 500g”** và **“Tai nghe Bluetooth chống ồn ANC”**. Người dùng có thể nhập `dien thoai`, `điện thoại`, `Galaxy S24`, `500 g` hoặc cả emoji và mã SKU. Chỉ cần tokenizer hoặc token filter xử lý dấu, khoảng trắng, ký tự đặc biệt hay chữ hoa/thường khác dự tính, một truy vấn `match` có thể mất kết quả đúng hoặc sinh quá nhiều kết quả không liên quan.

Elasticsearch dựa trên **Lucene** để tạo term trong inverted index. Việc phân tích văn bản gồm **character filter → tokenizer → token filter**, nên một chuỗi đầu vào có thể biến thành nhiều token. Bộ kiểm thử token hóa phải trả lời những câu hỏi kiểm chứng được:

- Text được tách ở đâu, giữ lại token nào, bỏ token nào?
- Sau lowercase hoặc folding, những cách viết có/không dấu có thực sự được xem là tương đương không?
- Token có thứ tự, vị trí (`position`) và offset (`start_offset`, `end_offset`) nào?
- Các từ ghép tiếng Việt như `học máy`, `điện thoại`, `bất động sản` được xử lý ra sao?
- Giá trị hỗn hợp gồm tiếng Việt, tiếng Anh, SKU, số, dấu câu, URL, email, hashtag, emoji và CJK còn tìm đúng không?
- Khi nâng cấp Elasticsearch/Lucene, thay analyzer hay đổi plugin, kết quả nào được phép thay đổi và kết quả nào phải giữ ổn định?

Bài thuộc chương **Ngôn ngữ tìm kiếm** trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**: một hành lang thực hành từ mapping, analyzer, Query DSL và relevance scoring tới aggregation, vector search, giám sát shard, hiệu năng và kết nối Java/Spring Data Elasticsearch. **Mục tiêu bài này là thiết kế một bộ kiểm thử có thể chạy lại**, không phải tuyên bố một analyzer duy nhất tối ưu cho mọi loại tiếng Việt.

### Kết quả đầu ra cần có của bộ kiểm thử

1. **Tập fixture** chứa input, loại dữ liệu, ngôn ngữ, kỳ vọng và mức độ quan trọng.
2. **Đặc tả analyzer** được cố định phiên bản cùng với mapping/index template.
3. **Golden tests** so sánh chuỗi token có thứ tự, vị trí và offset khi phù hợp.
4. **Kiểm thử bất biến** (*invariant/metamorphic tests*) cho nhiều biến thể của cùng truy vấn.
5. **Kiểm thử tích hợp** index → refresh → search để chứng minh token thực sự giúp truy vấn đúng.
6. **Báo cáo hồi quy** phân loại thay đổi có chủ đích, lỗi chất lượng và khác biệt phiên bản.

## 2. Ba khái niệm phải phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Tokenization** | Quy tắc phân đoạn văn bản thành token | Từ `Cà phê sữa` thành các đơn vị theo tokenizer |
| **Token normalization** | Biến đổi token đã tách | `CÀ` → `cà`; `cà` → `ca` khi folding phù hợp |
| **Linguistic word segmentation** | Nhận diện ranh giới **từ mang nghĩa** trong ngôn ngữ | `học máy` có thể cần được coi là một đơn vị từ vựng trong một số chiến lược |

Tokenizer `standard` dựa trên các quy tắc phân đoạn Unicode. Nó hữu ích cho nhiều ngôn ngữ nhưng **không bảo đảm phân đoạn từ ghép tiếng Việt như một bộ tách từ chuyên dụng**. Tokenizer `whitespace` thì chia theo khoảng trắng: dễ dự đoán, nhưng tuyệt đối không đồng nghĩa với hiểu từ ghép hay xử lý dấu câu thông minh. <sup>[Tài liệu Elastic: Standard tokenizer](https://www.elastic.co/docs/reference/text-analysis/analysis-standard-tokenizer)</sup>

Ví dụ một câu:

~~~text
Input: "Học máy trên Elasticsearch"

whitespace tokenizer + lowercase:
  ["học", "máy", "trên", "elasticsearch"]

Một chiến lược phân đoạn ngôn ngữ có từ điển:
  có thể xem "học máy" là một đơn vị ngữ nghĩa,
  nhưng cách thể hiện token phụ thuộc từng bộ phân đoạn.
~~~

**Không viết golden expected tokens cho tokenizer tiếng Việt chưa được xác định.** Trước tiên chọn chính xác analyzer/plugin, cấu hình, phiên bản, chạy `_analyze`, duyệt kết quả với dữ liệu thật rồi mới phê duyệt snapshot. Ví dụ có thể thay đổi giữa các thư viện, bản Unicode và thuật toán xử lý từ ghép.

### 2.1. Các trường thông tin cần so sánh

Elasticsearch Analyze API trả về các token kèm thông tin:

~~~json
{
  "tokens": [
    {
      "token": "học",
      "start_offset": 0,
      "end_offset": 3,
      "type": "<ALPHANUM>",
      "position": 0
    },
    {
      "token": "máy",
      "start_offset": 4,
      "end_offset": 7,
      "type": "<ALPHANUM>",
      "position": 1
    }
  ]
}
~~~

Đây là **ví dụ minh họa cho input `Học máy` với tokenizer theo khoảng trắng rồi lowercase**. Với analyzer/plugin khác, `type`, offsets và vị trí có thể khác.

Các phép so sánh:

- **`token`**: giá trị đã được analyzer chuẩn hóa.
- **`position`**: vị trí phục vụ phrase/proximity query; token được sinh cùng một vị trí có thể là biến thể/synonym.
- **`start_offset`, `end_offset`**: vị trí token theo quy ước của engine; cần chú ý mã hóa Unicode và char filter.
- **`type`**: loại token do tokenizer gán; chỉ snapshot khi loại này có ý nghĩa với hệ thống.
- **`positionLength`** hoặc token attributes khác: hữu ích khi có synonym graph và token nhiều vị trí, nhưng sự hiện diện phụ thuộc analyzer và API.

**Giữ thứ tự token.** Không nên sort mảng token trước khi so sánh: đảo vị trí token có thể làm hỏng phrase query nhưng vẫn qua kiểm thử nếu chỉ so tập từ.

## 3. Ma trận kiểm thử tiếng Việt và dữ liệu hỗn hợp

Đầu vào nên có hai nguồn:

1. **Synthetic fixtures**: câu tự tạo, không chứa thông tin cá nhân, có chủ ý cô lập một hiện tượng kỹ thuật.
2. **Production-like samples đã ẩn danh**: ví dụ lỗi truy vấn, tên danh mục, thuật ngữ và phân bố thực tế; phải loại bỏ thông tin nhạy cảm và tuân thủ chính sách lưu trữ dữ liệu.

Mỗi nhóm phải có **positive test**, **negative test** và *boundary case*, thay vì chỉ vài câu tiếng Việt đơn giản.

### 3.1. Nhóm tiếng Việt

| ID | Input mẫu | Hiện tượng cần kiểm tra | Kỳ vọng dạng yêu cầu |
|---|---|---|---|
| VI-01 | `Học máy và trí tuệ nhân tạo` | Từ ghép nhiều âm tiết | Ghi lại ranh giới token và positions theo analyzer được chọn |
| VI-02 | `Cà phê sữa đá` | Dấu tiếng Việt | Có/không dấu phải đi theo chính sách đã phê duyệt |
| VI-03 | `CÀ PHÊ SỮA ĐÁ` | Chữ hoa | Analyzer có lowercase phải tạo token tương thích VI-02 |
| VI-04 | `Ca phe sua da` | Truy vấn không dấu | Analyzer fold hỗ trợ recall, đồng thời đo false positive |
| VI-05 | `Đà Nẵng`, `Da Nang` | Chữ **đ** và dấu | Kiểm tra cụ thể, không mặc định ASCII folding xử lý mọi ký tự |
| VI-06 | `ma`, `má`, `mà`, `mã`, `mạ` | Khác nghĩa do dấu | Với field giữ dấu, các dạng quan trọng không bị hợp nhất vô tình |
| VI-07 | `quốc gia`, `quốc gia` | Unicode NFC và chuỗi có dấu kết hợp | Phân tích sự tương đương hoặc khác biệt và offsets |
| VI-08 | `TP.HCM`, `TP HCM`, `TP-HCM` | Dấu chấm/gạch nối, viết tắt | Định nghĩa rõ các biến thể được tìm thấy |
| VI-09 | `bất động sản` | Ranh giới từ ghép | Không giả định tokenizer whitespace hiểu `bất động sản` là một từ |
| VI-10 | `điện-thoại`, `điện thoại` | Dấu nối giữa các âm tiết | So sánh tokenization và truy vấn phrase |
| VI-11 | Chuỗi rỗng, toàn khoảng trắng | Không có token | Không gây lỗi client/hệ thống; query trống có cách xử lý |
| VI-12 | Dòng nhiều khoảng trắng, tab, newline | Whitespace biến đổi | Không tạo token rỗng ngoài chính sách |
| VI-13 | `cà phê` + ký tự invisible/zero-width | Ký tự vô hình, input không sạch | Gắn cờ hoặc chuẩn hóa theo chính sách, không âm thầm bỏ qua |
| VI-14 | Từ rất dài, lặp hàng nghìn ký tự | Token length và giới hạn | Không tràn tài nguyên; test giới hạn và payload hợp lý |

**Trường hợp Unicode kết hợp:** có thể dùng JSON escape để biểu đạt khác biệt. Ví dụ dạng dựng sẵn `"quốc"` và dạng `"quo\u0302\u0301c"` có thể trông tương tự ở giao diện nhưng chuỗi code point khác nhau. Chỉ đánh giá bằng so sánh byte/Unicode được ghi rõ; đừng nhập tay một chuỗi rồi giả định nó đã ở NFC hoặc NFD.

### 3.2. Nhóm mixed-language và dữ liệu có cấu trúc

| ID | Input mẫu | Rủi ro | Yêu cầu kiểm thử |
|---|---|---|---|
| MIX-01 | `Tai nghe Bluetooth ANC` | Việt + Anh + viết tắt | Không mất `bluetooth`, `anc` nếu đó là term cần tìm |
| MIX-02 | `Samsung Galaxy S24 Ultra 5G` | Brand/model/số | Mã `S24` và `5G` tra cứu theo đúng mong muốn |
| MIX-03 | `SKU-000123` | Gạch nối, số 0 đầu | **Keyword exact field** giữ nguyên giá trị |
| MIX-04 | `Wi-Fi 6E, USB-C, RTX 4070` | Ký hiệu kỹ thuật | Kiểm tra phân đoạn, không đoán token theo dấu nối |
| MIX-05 | `iphone15`, `iPhone 15` | CamelCase/số dính | Đặt expected equivalence nếu sản phẩm yêu cầu |
| MIX-06 | `C++`, `C#`, `Node.js` | Dấu `+`, `#`, `.` mang nghĩa | Đảm bảo không nhầm ba ngôn ngữ/technology khi search |
| MIX-07 | `user+test@example.com` | Email | Dùng `keyword` nếu lookup chính xác; không lưu email thật vào fixture |
| MIX-08 | `https://example.test/a-b` | URL path | Search theo URL và exact lookup là hai use case khác |
| MIX-09 | `#Sale2026 @ShopABC` | Hashtag/mention | Cần quyết định giữ `#`/`@` hay không |
| MIX-10 | `iphone 📱 5G 🚀` | Emoji và supplementary code points | Kiểm tra không lỗi, positions/offsets theo UTF-16 nếu cần |
| MIX-11 | `Điện thoại 日本語 中国语` | Mixed-script/CJK | Không giả định standard tokenizer phân từ chuyên sâu cho CJK |
| MIX-12 | `cafe & trà sữa 50%` | Dấu câu, ký hiệu | Phải ghi rõ việc giữ/bỏ token nào là chủ đích |
| MIX-13 | `abc_def`, `abc-def` | Gạch dưới/gạch nối | Kiểm tra exact lookup khác tokenization |
| MIX-14 | `Apple`, `apple`, `APPLE` | Từ thường và tên thương hiệu | Lowercase có thể hữu ích nhưng SKU/brand exact cần cân nhắc |
| MIX-15 | `<b>Hà Nội</b>` | HTML markup | Chỉ kỳ vọng bỏ tag nếu đã cấu hình `html_strip` |
| MIX-16 | `nghỉ phép, NOT available` | Negation/bilingual terms | Stop/stem không được làm đổi nghĩa của phủ định |
| MIX-17 | Nhiều giá trị mảng text | Position gap giữa values | Kiểm tra phrase không nối nhầm cuối/đầu hai phần tử |
| MIX-18 | JSON string chứa dấu gạch chéo ngược, nháy kép và dấu "/" | Escaping | Tạo request bằng JSON serializer, không nối chuỗi thủ công |

Không phải tất cả nhóm đều phải có **hardcoded exact tokens**. Ví dụ Unicode phức tạp, emoji và CJK cần **baseline được capture trên đúng analyzer/version**, sau đó review thủ công trước khi đưa vào golden set.

## 4. Thiết kế cấu trúc fixture và quy tắc phê duyệt

Một test case nên chứa cả **ngữ nghĩa** lẫn **kết quả kỹ thuật**. Ví dụ cấu trúc độc lập ngôn ngữ:

~~~yaml
id: VI-02
group: vietnamese_accents
analyzer: vi_ws_fold
input: "Cà phê sữa đá"
expected:
  tokens: ["ca", "phe", "sua", "da"]
  assert_order: true
  assert_positions: false
  assert_offsets: false
quality:
  expected_queries: ["Ca phe sua da"]
  must_not_match: []
severity: high
rationale: "Whitespace tokenizer + lowercase + asciifolding; kiểm thử folding, không kiểm thử phân đoạn từ ghép."
~~~

**Đây là fixture minh họa**, không phải chỉ thị tạo thêm file ngoài phạm vi worker. Trong repository kiểm thử thực tế, đội ngũ có thể lưu manifest YAML/JSON và bộ test ở những vị trí đã được cấp quyền. Trong bài lab dưới đây, ta chạy lệnh trực tiếp mà không cần tạo file trên máy.

### 4.1. Phân tầng expected result

| Cấp kiểm thử | Đối tượng | So sánh thế nào | Độ ổn định |
|---|---|---|---|
| **L0 — Smoke** | `_analyze` trả HTTP 200, không lỗi cấu hình | Schema, field tồn tại, token array | Cao |
| **L1 — Exact tokens** | Pipeline đơn giản, đã đóng băng cấu hình | Mảng `tokens[*].token` **có thứ tự** | Cao khi analyzer cố định |
| **L2 — Token graph** | Stop/synonym/phrase/position | token, position, positionLength; offset nếu thật cần | Phụ thuộc tokenizer/phiên bản |
| **L3 — Search semantics** | `match`, `match_phrase`, `term` | ID bắt buộc có/không trong hit; không chỉ so score | Theo mapping và corpus |
| **L4 — Relevance** | Search sản phẩm thực | Precision@k, Recall@k, NDCG, MRR | Cần golden labels |
| **L5 — Performance** | Bulk ingest, query load | p95/p99 latency, throughput, index size | Phụ thuộc môi trường; không dùng exact equality |

Không nên snapshot nguyên JSON response `_analyze?explain=true` rồi dùng làm contract bất biến; một số trường chi tiết/format có thể thay đổi. Chuẩn hóa chỉ những field thực sự cần kiểm soát.

### 4.2. Trạng thái fixture

Một vòng đời hợp lý:

~~~mermaid
flowchart LR
    A["Báo lỗi tìm kiếm / thêm trường hợp"] --> B["Viết fixture + kỳ vọng về nghiệp vụ"]
    B --> C["Chạy _analyze trên cấu hình mục tiêu"]
    C --> D["So với snapshot hiện tại"]
    D --> E{"Có thay đổi?"}
    E -->|Không| F["PASS"]
    E -->|Có| G["Review thay đổi token & search behavior"]
    G --> H{"Được chấp thuận?"}
    H -->|Có| I["Cập nhật golden có lý do và phiên bản"]
    H -->|Không| J["FAIL và sửa analyzer/mapping"]
~~~

**Quy tắc:** thay đổi output do nâng cấp phiên bản **không được tự động “accept all snapshots”**. Người review cần đọc các query quan trọng bị ảnh hưởng, đặc biệt tiếng Việt có dấu/không dấu, từ ghép, tên riêng, SKU và thuật ngữ chuyên ngành.

## 5. Chọn baseline và candidate analyzer

Để kiểm thử có ý nghĩa, cần có **đường chuẩn (baseline)** và **ứng viên (candidate)**.

- **`standard`**: baseline dựa trên Unicode text segmentation. Không xem đó là giải pháp từ vựng tiếng Việt hoàn chỉnh.
- **`whitespace + lowercase`**: mô hình đơn giản, dễ dự đoán, tốt cho bài kiểm tra chức năng lowercase.
- **`whitespace + lowercase + asciifolding`**: mô hình đơn giản để cô lập khả năng tìm không dấu; **không tách từ ghép**.
- **Analyzer tiếng Việt chuyên dụng** (nếu có plugin/giải pháp đã kiểm định): candidate cần benchmark về ranh giới từ, từ điển, thương hiệu và ngữ liệu ngành.
- **ICU analysis plugin** (nếu môi trường hỗ trợ): có khả năng xử lý Unicode và một số ngôn ngữ châu Á nâng cao, nhưng **không đồng nghĩa có một bộ tách từ tiếng Việt hoàn chỉnh**. Phải xác minh plugin được cài, tương thích phiên bản và được dịch vụ triển khai hỗ trợ.
- **`keyword` / normalizer**: dành cho mã, nhãn, giá trị toàn vẹn; không thay bằng analyzer full-text.

Tài liệu Elastic mô tả ICU tokenizer và folding, đồng thời cảnh báo việc nâng cấp ICU có thể làm thay đổi kết quả Unicode. Đây là một lý do cần **test hồi quy theo phiên bản** chứ không dựa vào kết quả ghi nhớ. Xem [ICU analysis plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu) và [ICU tokenizer](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-tokenizer).

### 5.1. Không gắn stop word và stemmer tiếng Anh lên tiếng Việt theo quán tính

Một pipeline `lowercase → asciifolding → english_stop → english_stem` dành cho câu tiếng Anh không giải quyết bài toán phân từ tiếng Việt. Nó có thể làm mất token quan trọng hoặc tạo những stem không mang nghĩa trong tiếng Việt. Với dữ liệu hỗn hợp, chọn analyzer theo **field/ngôn ngữ** hoặc dùng multi-fields để giữ đường tìm chính xác và đường tìm mở rộng.

### 5.2. Xử lý Unicode và vị trí ký tự

- **NFC/NFD:** ký tự có dấu có thể biểu diễn bằng một code point dựng sẵn hoặc một chuỗi base + combining mark.
- **UTF-8 bytes khác ký tự:** `length` byte của chuỗi Unicode không phải số ký tự hiển thị.
- **Lucene offsets** dùng đơn vị vị trí ký tự UTF-16 theo cơ chế token stream; với emoji ngoài BMP, một ký tự hiển thị có thể chiếm **hai code units**.
- **Zero-width joiner, variation selector, bidi controls** có thể thay đổi token/hiển thị theo cách khó thấy bằng mắt.
- Nếu có **character filters**, offset có thể được điều chỉnh để ánh xạ lại chuỗi gốc theo cơ chế Lucene.

Vì vậy, khi so offsets, cần ghi rõ **mã hóa, phiên bản JDK/Lucene và cách sinh input**. Nên bắt đầu với token + position; chỉ assert offsets nếu chức năng highlight/annotation thực sự phụ thuộc chúng.

## 6. Lab: tạo index kiểm thử với mapping tường minh

Lab dùng **Bash, curl**, tùy chọn **jq** để đọc/so sánh JSON. Có thể dùng Kibana Dev Tools tương đương. Không chạy trên index production và không dùng dữ liệu thật chứa PII.

### 6.1. Chuẩn bị kết nối

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_search_language_008"
~~~

`ES_URL` là HTTPS endpoint của môi trường Elasticsearch; `ES_API_KEY` chỉ là placeholder. Không commit secret, đưa vào URL hoặc đăng log chứa `Authorization`. Nếu index trùng tên đã tồn tại, **không xóa hoặc overwrite**; chọn một tên lab khác mà bạn kiểm soát.

### 6.2. Tạo index có các subfield để so sánh

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "analysis": {
        "analyzer": {
          "vi_ws_lower": {
            "type": "custom",
            "tokenizer": "whitespace",
            "filter": ["lowercase"]
          },
          "vi_ws_fold": {
            "type": "custom",
            "tokenizer": "whitespace",
            "filter": ["lowercase", "asciifolding"]
          },
          "vi_std_fold": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase", "asciifolding"]
          }
        }
      }
    },
    "mappings": {
      "properties": {
        "title": {
          "type": "text",
          "analyzer": "standard",
          "fields": {
            "ws_lower": {
              "type": "text",
              "analyzer": "vi_ws_lower"
            },
            "ws_fold": {
              "type": "text",
              "analyzer": "vi_ws_fold"
            },
            "std_fold": {
              "type": "text",
              "analyzer": "vi_std_fold"
            },
            "exact": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "sku": { "type": "keyword" },
        "lang": { "type": "keyword" },
        "category": { "type": "keyword" }
      }
    }
  }'
~~~

**Giải thích:**

| Field | Analyzer / type | Dùng để so sánh |
|---|---|---|
| `title` | `standard` | Baseline Unicode tokenizer |
| `title.ws_lower` | `whitespace + lowercase` | Cô lập tách theo khoảng trắng và chữ hoa |
| `title.ws_fold` | `whitespace + lowercase + asciifolding` | Cô lập khớp dạng không dấu |
| `title.std_fold` | `standard + lowercase + asciifolding` | So tokenizer Unicode với whitespace |
| `title.exact` | `keyword` | Lookup theo nguyên tiêu đề |
| `sku` | `keyword` | Bảo toàn mã `SKU-000123` |

**Lưu ý:** ví dụ dùng `whitespace` để thiết lập các kỳ vọng dễ kiểm chứng. Nó **không phải khuyến nghị production** cho tiếng Việt: một từ ghép thường gồm nhiều âm tiết được phân cách bởi dấu cách và cần chiến lược phân đoạn riêng.

### 6.3. Gọi Analyze API trên từng analyzer

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "vi_ws_lower",
    "text": "CÀ phê Hà NỘI"
  }'
~~~

Với định nghĩa cụ thể ở trên, mảng `tokens[*].token` dự kiến:

~~~json
["cà", "phê", "hà", "nội"]
~~~

Chuyển sang analyzer có folding:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "vi_ws_fold",
    "text": "CÀ phê Hà NỘI"
  }'
~~~

Kỳ vọng dạng token:

~~~json
["ca", "phe", "ha", "noi"]
~~~

Đây là **kết quả dự kiến theo pipeline đã khai báo**, cần kiểm tra bằng Elasticsearch thực trong môi trường lab; chưa phải kết quả một lần chạy trên cluster được cung cấp bởi người học.

### 6.4. So sánh `standard` và `whitespace` với dấu câu

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "vi_ws_lower",
    "text": "Wi-Fi 6E, USB-C"
  }'

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "vi_std_fold",
    "text": "Wi-Fi 6E, USB-C"
  }'
~~~

Với `whitespace`, token thường giữ cả dấu câu nằm trong chuỗi giữa hai khoảng trắng, ví dụ `wi-fi`, `6e,`, `usb-c`. Với `standard`, ranh giới dấu câu dựa trên quy tắc Unicode; **hãy ghi lại kết quả trực tiếp** thay vì gắn kỳ vọng dựa trên suy đoán cho mọi bản Lucene.

### 6.5. So sánh NFC/NFD và `đ`

~~~bash
# Unicode dựng sẵn, ví dụ "Cà phê"
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"analyzer":"vi_ws_fold","text":"Cà phê"}'

# Chuỗi có combining mark, được biểu diễn bằng JSON escape
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"analyzer":"vi_ws_fold","text":"Ca\u0300 phe\u0302"}'

# Thử chữ đ riêng thay vì ngầm coi nó tương đương d
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"analyzer":"vi_ws_fold","text":"Đà Nẵng / Da Nang"}'
~~~

Đọc cụ thể `tokens[*].token`, `position`, `start_offset` và `end_offset`. Với tiếng Việt, dấu/tên riêng có thể có **hệ quả ngữ nghĩa**, nên không chấp nhận bất kỳ phép “bỏ dấu” nào làm kết quả tương đương nếu chưa kiểm thử false positives.

### 6.6. Quan sát các tầng xử lý bằng `explain`

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "vi_std_fold",
    "text": "Điện thoại S24 5G",
    "explain": true
  }'
~~~

Khi `explain=true`, response có **`detail`** mô tả tokenizer và token filters với các token trung gian. Đây là công cụ chẩn đoán tốt khi token biến mất ở bước nào, nhưng **không khóa toàn bộ cấu trúc `detail` thành contract CI** vì phần metadata nội bộ có thể khác giữa phiên bản. <sup>[Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze)</sup>

## 7. Golden tests tự động bằng Bash, curl và jq

Để tạo một bộ smoke/regression test nhỏ mà có thể chạy lại, cần `jq` có trên máy chạy lệnh. Chạy khi index `lab_search_language_008` đã được tạo như phần 6.

### 7.1. Hàm khẳng định token có thứ tự

~~~bash
set -euo pipefail

check_tokens() {
  local case_id="$1"
  local analyzer="$2"
  local input="$3"
  local expected="$4"
  local request response actual

  # jq chịu trách nhiệm escape JSON, tránh tự nối JSON bằng chuỗi raw.
  request="$(jq -cn \
    --arg analyzer "$analyzer" \
    --arg value "$input" \
    '{analyzer:$analyzer,text:$value}')"

  response="$(curl --fail-with-body --silent --show-error \
    -X POST "$ES_URL/$INDEX/_analyze" \
    -H "Authorization: ApiKey $ES_API_KEY" \
    -H "Content-Type: application/json" \
    --data-binary "$request")"

  actual="$(printf '%s' "$response" \
    | jq -ce '[.tokens[].token]')"

  if [ "$actual" = "$expected" ]; then
    printf 'PASS %-8s %s\n' "$case_id" "$actual"
  else
    printf 'FAIL %-8s\n  expected: %s\n  actual:   %s\n' \
      "$case_id" "$expected" "$actual" >&2
    return 1
  fi
}

check_tokens \
  "VI-01" "vi_ws_lower" "CÀ phê Hà NỘI" \
  '["cà","phê","hà","nội"]'

check_tokens \
  "VI-02" "vi_ws_fold" "CÀ phê Hà NỘI" \
  '["ca","phe","ha","noi"]'

check_tokens \
  "MIX-01" "vi_ws_lower" "Wi-Fi iPhone15 5G" \
  '["wi-fi","iphone15","5g"]'

check_tokens \
  "BOUND-01" "vi_ws_lower" "" \
  '[]'
~~~

**Đặc điểm bộ test:**

- Gửi input qua `jq --arg` để escape JSON an toàn.
- So sánh **mảng token theo đúng thứ tự**, không chuyển sang set.
- HTTP 4xx/5xx khiến curl thất bại; JSON không đúng schema khiến jq thất bại.
- Một test fail dừng script nhờ `set -e` trong cách gọi này.
- Mỗi test có ID để liên kết với ticket/fixture và theo dõi hồi quy.

**Giới hạn:** đoạn trên chưa assert `position` và `offset`; nó là **L1 exact-token tests**. Bổ sung L2 đối với tính năng phrase/highlighting theo nhu cầu. Kỳ vọng ở bốn test trên đến từ pipeline `whitespace` + các filter đã khai báo; không áp dụng nguyên xi cho analyzer tiếng Việt khác.

### 7.2. Kiểm tra position và offset có chọn lọc

Một biểu thức `jq` hữu ích:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"analyzer":"vi_ws_lower","text":"Học máy"}' \
| jq -c '[.tokens[] | {
    token,
    position,
    start_offset,
    end_offset
  }]'
~~~

Khi kiểm tra positions, phải chú ý:

- Token filter **stop** có thể tạo khoảng trống position.
- **Synonym graph** có thể sinh nhiều token cùng vị trí hoặc token có `positionLength` khác 1.
- Một số analyzer trả tokens đặc biệt, như shingle/n-gram, làm số token tăng mạnh.
- Offsets là chỉ số kỹ thuật phục vụ highlight, **không phải chỉ số byte trong UTF-8**.

Không giả lập fixture offsets bằng cách đếm độ dài chuỗi JavaScript hay Python theo một quy tắc khác nếu không xác định chuẩn Unicode.

### 7.3. Chạy theo bộ test và tổng hợp kết quả

Trong CI thực tế, có thể nâng cấp hàm thành một runner ghi `case_id`, `analyzer_version`, `expected`, `actual`, `status`, đồng thời **chạy hết mọi test và trả mã lỗi khác 0 nếu có FAIL**. Không log API key hoặc request chứa dữ liệu người dùng.

Một contract nhỏ:

~~~json
{
  "suite": "vi-mixed-tokenization",
  "analyzer_config_version": "1.0.0",
  "engine": "Elasticsearch",
  "cases": [
    {
      "id": "VI-02",
      "analyzer": "vi_ws_fold",
      "input": "CÀ phê Hà NỘI",
      "expected_tokens": ["ca", "phe", "ha", "noi"],
      "severity": "high"
    },
    {
      "id": "MIX-01",
      "analyzer": "vi_ws_lower",
      "input": "Wi-Fi iPhone15 5G",
      "expected_tokens": ["wi-fi", "iphone15", "5g"],
      "severity": "medium"
    }
  ]
}
~~~

Khi hệ thống có analyzer tiếng Việt riêng, bổ sung fixture cho ranh giới từ `học máy`, `điện thoại`, `bất động sản` sau khi xác nhận **dạng token chính thức** của analyzer đó. Cần giữ cả các trường hợp **không được ghép** để tránh over-segmentation.

## 8. Kiểm thử tích hợp: token đúng chưa đủ để search đúng

`_analyze` cho biết analyzer tạo ra token nào. Nó **không tự chứng minh** rằng query `match`, `match_phrase`, `term` và relevance hoạt động tốt. Phải kiểm tra thêm với document đã index.

### 8.1. Nạp một corpus nhỏ

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p1?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Cà phê sữa đá",
    "sku": "CP-0001",
    "category": "beverage",
    "lang": "vi"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p2?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Ca phe sua da",
    "sku": "CP-0002",
    "category": "beverage",
    "lang": "vi"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p3?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Tai nghe Bluetooth 5G",
    "sku": "TN-0003",
    "category": "electronics",
    "lang": "mixed"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p4?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Cà phê rang xay",
    "sku": "CP-0004",
    "category": "beverage",
    "lang": "vi"
  }'

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

`refresh` ở đây dùng riêng cho lab để đảm bảo search quan sát được document mới. Khi đo ingest performance, không nên ép refresh sau từng document.

### 8.2. Kiểm tra truy vấn có dấu và không dấu

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title.ws_fold": {
          "query": "ca phe sua da",
          "operator": "and"
        }
      }
    },
    "_source": ["title", "sku"],
    "size": 10
  }'
~~~

**Kỳ vọng có `p1` và `p2`**: với analyzer whitespace + lowercase + folding, cả hai tạo các term `ca`, `phe`, `sua`, `da`; `p4` thiếu `sua` và `da`, nên không khớp khi `operator=and`. Nếu dùng mặc định `or`, các kết quả khớp một phần có thể xuất hiện và làm bài test dễ hiểu sai.

Cần một **negative control** trên field không fold:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title.ws_lower": {
          "query": "ca phe sua da",
          "operator": "and"
        }
      }
    },
    "_source": ["title"],
    "size": 10
  }'
~~~

Với dữ liệu lab, **`p2` khớp nhưng `p1` không khớp** trên `title.ws_lower`, vì các token có dấu và không dấu khác nhau. Đây là cặp kiểm thử giúp phát hiện cấu hình `asciifolding` bị bỏ quên hoặc áp sai field.

### 8.3. Kiểm tra exact SKU không bị tokenization làm hỏng

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": {
        "sku": "CP-0001"
      }
    },
    "size": 10
  }'
~~~

Kỳ vọng chỉ có **`p1`**. Đổi giá trị term thành `CP-1` thì không được khớp, vì `sku` là `keyword`, bảo toàn cả dấu nối và số 0 đầu. Bài kiểm thử này cảnh báo rằng **mã định danh không nên chịu cùng analyzer full-text như title**.

### 8.4. Kiểm tra phrase với vị trí token

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match_phrase": {
        "title.ws_fold": "ca phe sua da"
      }
    },
    "_source": ["title"],
    "size": 10
  }'
~~~

Với input lab, `p1` và `p2` dự kiến khớp phrase do cùng thứ tự bốn token ở vị trí liên tiếp. Nếu analyzer khác có stop words/synonyms, phrase matching còn phụ thuộc token positions và graph; không nên lấy kết quả của whitespace analyzer làm kỳ vọng cho mọi analyzer.

### 8.5. Kiểm tra tập kết quả mà không khóa `_score`

Trong regression suite, nên lưu:

~~~json
{
  "query_id": "SEARCH-VI-01",
  "field": "title.ws_fold",
  "query": "ca phe sua da",
  "required_hit_ids": ["p1", "p2"],
  "forbidden_hit_ids": ["p3", "p4"],
  "notes": "match + operator=and; kiểm tra recall và negative control"
}
~~~

Đừng khẳng định thứ tự hay điểm BM25 cụ thể bằng một snapshot cứng trừ khi bài test **được thiết kế để kiểm tra relevance**, có corpus/index settings cố định và được đánh giá trong cùng môi trường. Điểm có thể thay đổi khi số document, similarity, analyzer hoặc thống kê index thay đổi.

## 9. Kiểm thử bất biến (metamorphic tests) cho các biến thể đầu vào

Golden tokens phù hợp với output đã biết. Nhưng với một số ngữ liệu mở, ta cần kiểm tra **quan hệ kỳ vọng giữa hai input** thay vì biết trước mọi token.

### 9.1. Bất biến chữ hoa/thường

Nếu analyzer có lowercase, hai biến thể:

~~~text
A = "Cà phê Hà Nội"
B = "CÀ PHÊ HÀ NỘI"
~~~

nên tạo **cùng dãy term đã lowercase** trên `vi_ws_lower`, nếu không có yếu tố ngôn ngữ hoặc Unicode đặc biệt khác. Bài test có thể so hai mảng token thay vì viết chúng ra thủ công.

### 9.2. Bất biến có/không dấu, có điều kiện

Trên `vi_ws_fold`, những cặp mà folding định nghĩa là tương đương, chẳng hạn `Cà phê` và `Ca phe`, được kỳ vọng cho cùng dãy term.

Nhưng điều đó **không tạo ra hợp đồng ngữ nghĩa toàn cục** rằng mọi cặp tiếng Việt bỏ dấu đều tương đương. Ví dụ `ma`, `má`, `mà`, `mã` khác nghĩa; xét về kỹ thuật chúng có thể bị collapse, nhưng benchmark relevance cần đo tác hại này.

### 9.3. Tính bất biến theo khoảng trắng

Với tokenizer `whitespace`, các chuỗi sau thường cho cùng dãy token **nếu chỉ so token string**:

~~~text
"Học máy"
"Học    máy"
"Học\tmáy"
"Học\nmáy"
~~~

**Offset khác nhau** và khi dùng multi-value field, position gaps còn có quy tắc riêng. Vì vậy invariant này chỉ áp dụng với **token values**, không mặc định với offsets.

### 9.4. Tính bất biến của mã nguyên vẹn

Trên `sku` kiểu keyword, hai giá trị `CP-0001` và `CP-001` **phải khác nhau** theo quy tắc exact lookup của lab. Không dùng phép normalize kiểu bỏ số 0 đầu cho định danh nếu nghiệp vụ chưa cho phép.

### 9.5. Cảnh báo về metamorphic test sai

Không nên tự đặt quy tắc:

- “Mọi chuỗi có/không dấu phải bằng nhau.”
- “Mọi ký tự Unicode có thể bỏ qua.”
- “Emoji luôn được giữ thành một token.”
- “`standard` luôn xử lý `C++` và `C#` theo đúng ngôn ngữ lập trình.”
- “Bỏ dấu không bao giờ làm mất precision.”
- “Một từ ghép tiếng Việt luôn phải thành một token duy nhất.”

Những câu này cần **đặc tả sản phẩm và analyzer cụ thể**. Nếu không, bộ test sẽ ép hệ thống vào một hành vi không có căn cứ.

## 10. Plugin tiếng Việt, ICU và kiểm thử tương thích

Elasticsearch không có một bộ analyzer tiếng Việt chuyên dụng phổ quát có thể mặc định chạy trên mọi loại deployment. Nếu cần tách từ theo ngữ nghĩa, hãy đánh giá **tính sẵn có** của plugin/giải pháp, khả năng tương thích với phiên bản Elasticsearch và môi trường quản lý.

| Lựa chọn | Thế mạnh | Rủi ro / việc phải kiểm tra |
|---|---|---|
| Built-in standard | Không cần plugin; theo Unicode text segmentation | Không hiểu đầy đủ từ ghép tiếng Việt |
| Whitespace + filters | Dễ dự đoán, phù hợp baseline token regression | Không tách từ ghép, dấu câu giữ lại |
| ICU analysis plugin | Unicode normalization/folding, hỗ trợ một số ngôn ngữ châu Á tốt hơn | Cần kiểm tra cài đặt, phiên bản, hỗ trợ cloud; không khẳng định xử lý mọi từ ghép tiếng Việt |
| Plugin/tiền xử lý tiếng Việt chuyên dụng | Có thể phân đoạn từ ghép, thuật ngữ ngôn ngữ | Từ điển, chất lượng, bản quyền, độ sẵn có và độ tương thích |
| Multi-fields strict/folded | Giữ đường truy vấn có dấu và thêm đường không dấu | Tăng kích thước index, chi phí ghi, cần chỉnh boost |
| Keyword exact | Giữ SKU, mã, nhãn | Không thích hợp cho full-text tiêu đề dài |

Nếu plugin tạo token kiểu `hoc_may`, hay giữ `học` + `máy` theo một cách riêng, hãy định nghĩa rõ **từ vựng và quy ước biểu diễn** của plugin. Không thay thẳng các ví dụ whitespace ở bài này thành kết quả plugin dự đoán.

### 10.1. Nâng cấp phiên bản cần kiểm thử lại

Lưu kèm mỗi lần chạy:

~~~json
{
  "elasticsearch_version": "<version-from-cluster>",
  "lucene_version": "<version-from-cluster-if-available>",
  "analysis_plugin_versions": ["<name-and-version-if-used>"],
  "index_template_version": "search-language-v1",
  "analyzer_config_hash": "<hash-config>",
  "fixture_version": "vi-mixed-v1",
  "run_environment": "test-cluster"
}
~~~

Các chuỗi `<...>` ở đây chỉ là **placeholder metadata**, không phải giá trị JSON gửi cho Elasticsearch. Nếu thay Unicode library hoặc tokenizer, output có thể thay đổi ngay cả khi tên analyzer không đổi. Với index đã chứa document, thay **index-time analyzer** thường cần tạo index mới và reindex để tạo lại term; thay chỉ tên alias hoặc search-time analyzer không tự viết lại dữ liệu cũ.

### 10.2. So sánh hai analyzer ứng viên

Chạy cùng một tập fixture trên analyzer A và B, sau đó tạo báo cáo:

| Chỉ số | Analyzer A | Analyzer B | Quyết định |
|---|---|---|---|
| Golden tests PASS | Số test thành công | Số test thành công | Không chấp nhận regression nghiêm trọng |
| Từ ghép đúng | Tỷ lệ theo nhãn chuyên gia | Tỷ lệ tương tự | Ưu tiên theo ngữ liệu mục tiêu |
| Diacritics variants | Recall/precision | Recall/precision | Cân bằng sai nghĩa |
| Exact SKU | Phải giữ qua keyword | Phải giữ qua keyword | Không thỏa hiệp định danh |
| Phrase queries | Tỷ lệ đúng | Tỷ lệ đúng | Xem positions/offsets |
| Search p95/p99 | ms | ms | Đo trên dataset tương đương |
| Index size/ingest | GB, docs/s | GB, docs/s | Cân chi phí tăng |
| Unsupported input | Các lỗi/timeout | Các lỗi/timeout | Bắt buộc ổn định |

Không chỉ so token count: analyzer tạo nhiều token hơn có thể **tăng recall** nhưng cũng tăng false positives, index size và độ phức tạp scoring.

## 11. Thiết kế kiểm thử chất lượng truy vấn sau tokenization

Một bộ test tốt có ba vòng:

~~~mermaid
flowchart TD
  A["L1/L2: Analyze tests"] --> B["L3: Search semantics"]
  B --> C["L4: Human-rated relevance"]
  C --> D["L5: Performance & SLO"]
  D --> E["CI gate & deployment approval"]
~~~

### 11.1. Đo precision, recall, zero-result rate

Trên bộ câu hỏi có gán nhãn document liên quan:

- **Precision@k:** trong top `k`, bao nhiêu kết quả thật sự liên quan?
- **Recall@k:** trong tất cả kết quả liên quan đã gán nhãn, bao nhiêu xuất hiện trong top `k`?
- **NDCG@k/MRR:** xét thứ hạng, hữu ích khi search trả nhiều hit.
- **Zero-result rate:** tỷ lệ query không trả kết quả.
- **False-positive rate từ folding:** các truy vấn khác nghĩa nhưng mất dấu bị gộp sai.

Ví dụ `điện thoại`, `dien thoai`, `đt`, `smartphone` có thể cùng một ý định trong một số bối cảnh, nhưng **folding không tự giải quyết viết tắt hoặc synonym**. Cần một lớp đồng nghĩa/chuẩn hóa query có chủ đích và bộ test riêng.

### 11.2. Kiểm thử phrase và highlighting

Phrase matching phụ thuộc **vị trí token**, không chỉ dãy token strings. Highlighting phụ thuộc **offset** và kiểu dữ liệu được trả về. Vì thế:

1. Chọn ít nhất 10 fixture phrase có khoảng trắng/dấu câu/từ ghép.
2. So vị trí token và kết quả `match_phrase`.
3. Với text chứa emoji hoặc Unicode combining marks, thử highlight và xác nhận không cắt hỏng ký tự trên giao diện.
4. Nếu dùng synonym graph, kiểm tra `positionLength`, không “flatten” token graph rồi suy ra kết quả giống nhau.
5. Khi tách từ tiếng Việt bằng plugin, kiểm tra tên riêng, thực thể ghép và từ đa nghĩa.

### 11.3. Filter và aggregation không thay thế full-text analysis

Field `category`, `lang`, `sku` là **keyword** để filter, group và sort. Analyzer của title nên được đánh giá bằng `match` hoặc `multi_match`, không lấy kết quả `term` trên keyword để kết luận tokenizer tiếng Việt tốt.

Trong hệ thống vector search, embedding và kNN có những đặc điểm khác. Tokenization của bộ mô hình embedding có thể **khác hoàn toàn Lucene analyzer**. Bộ test này đánh giá **lexical search** trong Elasticsearch; không được tự suy ra chất lượng vector search từ kết quả `_analyze`.

## 12. Gắn bộ test vào CI/CD và triển khai Java/Spring

### 12.1. Quy trình CI đề xuất

1. **Validate cấu hình**: index settings và mappings được parse, các tên analyzer/plugin tồn tại.
2. **Provision test index** có tên cô lập, cấu hình cố định, quyền tối thiểu.
3. **Chạy Analyze API L0–L2**; lưu kết quả chuẩn hóa, dừng nếu có lỗi HTTP/schema.
4. **Index synthetic corpus** bằng ID cố định, refresh một lần, chạy L3 search tests.
5. **Chạy relevance suite** trên tập nhãn được kiểm soát; so với baseline được phê duyệt.
6. **Ghi báo cáo diff**: case ID, input, expected/actual, loại hồi quy, engine/plugin versions.
7. **Thực hiện performance smoke** ở môi trường thích hợp; không ép thời gian millisecond cố định lên CI shared runner.
8. **Approve hoặc reject** thay đổi analyzer; nếu index-time analyzer đổi thì lập kế hoạch index mới, reindex, alias cutover và rollback.

**Điều kiện fail deployment:** token quan trọng biến mất, SKU bị mất tính chính xác, kết quả query bắt buộc bị loại, lỗi Unicode/JSON, hoặc một hồi quy relevance vượt ngưỡng đã thỏa thuận. Thay đổi đã phê duyệt phải đi cùng cập nhật fixture và ghi lý do.

### 12.2. Liên hệ với Java/Spring Data Elasticsearch

Trong Java, có thể dùng Elasticsearch Java API Client để gọi Analyze API và đọc danh sách token. Mỗi test có thể biểu diễn thành:

~~~java
public record TokenCase(
    String id,
    String analyzer,
    String input,
    java.util.List<String> expectedTokens
) {}
~~~

Luồng test Java/JUnit (mã giả cho phần gọi client, tránh phụ thuộc một API version cụ thể):

~~~java
for (TokenCase c : cases) {
    // Gọi POST /<test-index>/_analyze bằng Elasticsearch Java API Client.
    // Sử dụng JSON serializer/client được hỗ trợ ở phiên bản thực tế.
    var actualTokens = analyzeTokens(c.analyzer(), c.input());

    // So sánh danh sách theo thứ tự, KHÔNG sort.
    org.junit.jupiter.api.Assertions.assertEquals(
        c.expectedTokens(),
        actualTokens,
        "Token regression: " + c.id()
    );
}
~~~

`analyzeTokens` là **hàm adapter cần được triển khai**, không phải phương thức sẵn có được bảo đảm trong mọi phiên bản client. Trong Spring Data Elasticsearch, bảo đảm adapter đọc đúng analyzer trên index thật, chứ không tự dùng `String.toLowerCase()` hoặc thư viện tách từ Java khác làm **nguồn chân lý** cho kết quả Elasticsearch.

Nếu ứng dụng sử dụng `@Field` hoặc index template tự động, hãy kiểm tra `GET /{index}/_mapping` và `GET /{index}/_settings` sau triển khai. Tên field giống nhau nhưng analyzer khác nhau vẫn có thể làm golden test fail; kiểm thử trên đúng **deployment artifact** quan trọng hơn việc code Java biên dịch thành công.

### 12.3. Khi cần đổi analyzer trong hệ thống đang chạy

Một thay đổi index-time analyzer là thay đổi schema dữ liệu tìm kiếm:

~~~text
products-v1 (analyzer hiện tại)
      |
      +--> tạo products-v2 (mapping/analyzer mới)
      +--> reindex từ dữ liệu nguồn chuẩn
      +--> chạy full token + search regression suite
      +--> so tỷ lệ missing/false positive và p95 latency
      +--> chuyển read alias có kiểm soát
      +--> theo dõi và có kế hoạch rollback
~~~

Không sửa thẳng analyzer của field `text` đã index hàng triệu document rồi kỳ vọng toàn bộ term cũ đổi theo. Việc nâng cấp plugin phân đoạn từ hoặc Lucene Unicode rules cũng có thể yêu cầu đánh giá reindex tùy tác động.

## 13. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân điển hình | Kiểm tra |
|---|---|---|
| `_analyze` trả 400 | Analyzer/plugin không tồn tại hoặc settings sai | Kiểm tra index settings, quyền, plugin |
| Truy vấn không dấu không tìm thấy có dấu | Field không dùng folding hoặc query-time analyzer khác | Compare `_analyze` trên field index/search |
| Hai từ tiếng Việt khác nghĩa cùng khớp | Folding đã bỏ dấu làm mất phân biệt | Golden negative tests, precision |
| Phrase query sai khi token strings giống | Positions/graphs khác, stop/synonym filters | So `position`, `positionLength` và `match_phrase` |
| SKU mất số 0 đầu | Dùng kiểu số hoặc normalize sai | Field `keyword`, test exact term |
| `C++`, `C#` không phân biệt | Tokenizer bỏ ký hiệu đặc biệt | Thêm field exact hoặc analyzer chuyên biệt |
| Thay analyzer nhưng hit cũ không đổi | Term cũ đã được index bằng analyzer trước | Xây index mới/reindex, thử mapping |
| Unicode NFC/NFD cho output khác | Không có bước chuẩn hóa tương ứng hoặc tokenizer thay đổi | Kiểm tra code points/char filters; snapshot |
| Emoji gây offset sai trên giao diện | Đếm UTF-8 byte hoặc JS code units sai | Đối chiếu convention UTF-16/Unicode |
| Plugin hoạt động dev nhưng fail cloud | Khác version hoặc dịch vụ không hỗ trợ | Kiểm tra plugin availability và deployment |
| CI fail ngẫu nhiên ở relevance score | Corpus thay đổi, shards khác, tie-break | So ID sets/labels thay vì score cứng |
| L1 token tests pass nhưng search fail | Sai field, refresh, Query DSL hoặc filter | Kiểm tra mapping, `_count`, `_search`, analyzer query |

### Chẩn đoán có thứ tự

1. Xác nhận **index và version** đã đúng.
2. Đọc `_settings` và `_mapping`, không đoán analyzer từ tên field.
3. Gọi `_analyze` với **`field`** thực tế để xem token.
4. Nếu token sai, dùng `explain` để tìm tokenizer/filter gây thay đổi.
5. Nếu token đúng mà query sai, xét `match`, `term`, `operator`, `minimum_should_match`, phrase, filter và refresh.
6. Kiểm tra corpus, version và false positives bằng test ID cụ thể.
7. Chỉ cập nhật golden snapshot khi có review, lý do và ảnh hưởng nghiệp vụ được chấp nhận.

## 14. Bảo mật, hiệu năng và giới hạn của bộ thử nghiệm

- **Không đưa dữ liệu cá nhân thật** vào fixture; email/URL/ID nên là dữ liệu giả.
- Không ghi API key hoặc nội dung request nhạy cảm ra CI artifacts.
- Ràng buộc thời gian chạy và kích thước input cho fuzz/long-token tests để tránh vô tình tạo tải quá lớn.
- Dùng test index riêng; `_analyze` có thể được gọi nhiều lần, nhưng benchmark lớn phải có quota và môi trường thích hợp.
- Phân biệt **regression tokenization** với **benchmark tốc độ**. Snapshot tokens cần deterministic; throughput/latency cần thống kê và ngưỡng.
- Nếu sử dụng plugin bên ngoài, phải xem nguồn cung ứng, bản quyền, bảo mật và tương thích với chính phiên bản Elasticsearch.
- `filter_path` của Elasticsearch chỉ rút gọn response, **không phải** cơ chế phân quyền.
- Với tìm kiếm nhiều tenant, routing hoặc filter trong Query DSL **không thay thế phân quyền** do backend tin cậy thực thi.

### 14.1. Dọn index lab

Chỉ sau khi xác nhận index là `lab_search_language_008` **do bạn tạo** và không còn dữ liệu cần giữ:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

`DELETE /{index}` xóa **toàn bộ index**, không phải một document. Nếu đang giữ index để đối chiếu golden sau nâng cấp, không chạy lệnh này.

## 15. Bài tập tự kiểm tra

1. Vì sao cùng câu `Học máy` có thể cho số token khác nhau giữa whitespace tokenizer và một bộ phân đoạn tiếng Việt?
2. Phân biệt golden exact-token test, invariant test và search integration test; mỗi loại phát hiện lỗi gì?
3. Với `vi_ws_lower`, xác định token của `CÀ phê Hà NỘI`. Nếu thêm asciifolding, expected tokens thay đổi thế nào?
4. Chỉ ra vì sao việc sort token trước khi so sánh sẽ làm mất một loại regression quan trọng.
5. Tại sao `đ` và những chuỗi dạng NFC/NFD cần test riêng, không chỉ kiểm tra một lần `café`?
6. Khi input có emoji, vì sao offsets không được hiểu là byte offset trong UTF-8?
7. Một SKU là `SP-000123`. Bạn sẽ dùng mapping và query nào để bảo đảm `SP-123` không khớp?
8. Vì sao `term` trên `text` không phải cách đánh giá chất lượng phân tích truy vấn tự nhiên?
9. Hãy tạo một fixture cho `C++` và `C#`, ghi rõ expected behavior về exact lookup và full-text.
10. Kết quả `_analyze` có vẻ hợp lý nhưng search `match_phrase` sai: bạn cần kiểm tra những thành phần nào?
11. Viết một kiểm thử bất biến cho `Cà phê` và `CÀ PHÊ`, rồi giải thích vì sao không nên áp cùng quy tắc bất biến cho mọi từ có/không dấu.
12. Nếu đổi plugin phân đoạn từ tiếng Việt ở Elasticsearch, hãy nêu checklist hồi quy trước khi chuyển alias sang index mới.
13. Một hệ thống lưu title tiếng Việt và English brand chung trong một field; đưa ra hai phương án multi-fields hoặc language routing, so sánh chi phí.
14. Thiết kế ngưỡng CI cho token regression, query-level correctness, relevance metrics và p95 latency. Tiêu chí nào phải fail ngay, tiêu chí nào cần đánh giá bằng thống kê?
15. Nêu lý do một bộ kiểm thử token hóa không đủ để kết luận chất lượng hybrid lexical + vector search.

## 16. Checklist hoàn thành bộ kiểm thử

- [ ] Đã có danh mục fixture cho tiếng Việt có dấu/không dấu, Unicode NFC/NFD, từ ghép, viết tắt, dấu câu và dữ liệu hỗn hợp.
- [ ] Có positive, negative và boundary cases; không dùng dữ liệu nhạy cảm thật.
- [ ] Đã khóa analyzer settings, mapping, plugin versions và engine version.
- [ ] Đã phân biệt tokenizer, token filters, normalizer và các field `text`/`keyword`.
- [ ] Đã gọi `_analyze` trên **đúng field** trong index, không chỉ analyzer tên tương tự.
- [ ] Có L1 kiểm thử token values đúng thứ tự.
- [ ] Có L2 positions/offsets/graph khi cần phrase, synonym, highlight.
- [ ] Có L3 kiểm thử index/search với expected hit IDs và forbidden hit IDs.
- [ ] Có bộ nhãn relevance đo precision/recall/NDCG cho tác động bỏ dấu/tách từ.
- [ ] Có đánh giá performance index/search và chi phí multi-fields.
- [ ] Đã xem xét khả năng hỗ trợ plugin/ICU trên môi trường triển khai.
- [ ] Có quy tắc review thay đổi golden snapshots và ghi lại lý do.
- [ ] Có quy trình reindex, alias cutover và rollback nếu thay index-time analyzer.
- [ ] Có báo cáo CI, không log credentials, không tự sửa snapshot khi test fail.

## 17. Tham khảo tài liệu chính thức

- [Elasticsearch — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze): tham số `analyzer`, `field`, `text`, `explain`, các token và metadata.
- [Elasticsearch — Standard tokenizer](https://www.elastic.co/docs/reference/text-analysis/analysis-standard-tokenizer): phân đoạn dựa trên Unicode Text Segmentation.
- [Elasticsearch — Whitespace tokenizer](https://www.elastic.co/docs/reference/text-analysis/analysis-whitespace-tokenizer): baseline tách theo khoảng trắng.
- [Elasticsearch — Custom analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-custom-analyzer): tokenizer, char filters, token filters và cách khai báo.
- [Elasticsearch — ASCII folding token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-asciifolding-tokenfilter): quy tắc folding và `preserve_original`.
- [Elasticsearch — ICU analysis plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu): mở rộng xử lý Unicode và lưu ý tương thích.
- [Elasticsearch — ICU tokenizer](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-tokenizer): phạm vi hỗ trợ ngôn ngữ châu Á của tokenizer.
- [Elasticsearch — Multi-fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/multi-fields): một giá trị được lập chỉ mục theo nhiều analyzer.

**Ghi nhớ:** bộ kiểm thử token hóa cho tiếng Việt và dữ liệu hỗn hợp không phải một danh sách chuỗi đầu vào rồi in ra token. Nó phải có **analyzer được định danh, expected behavior có căn cứ, golden tokens/positions, negative cases, truy vấn tích hợp, metrics relevance và quy trình quản lý hồi quy**. Tách được kiểm thử kỹ thuật khỏi quyết định ngữ nghĩa giúp thay analyzer hoặc nâng cấp Elasticsearch mà vẫn kiểm soát chất lượng tìm kiếm.

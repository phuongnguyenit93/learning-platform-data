# Các analyzer dựng sẵn và tiêu chí lựa chọn

## 1. Vì sao chọn analyzer ảnh hưởng trực tiếp đến chất lượng tìm kiếm?

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch được sử dụng để lập chỉ mục và tìm kiếm document, xây dựng mapping, truy vấn Query DSL, điều chỉnh relevance scoring, chạy aggregation, vector search và kết nối Java hoặc Spring Data Elasticsearch. Khi dữ liệu chứa văn bản, **analyzer** quyết định Elasticsearch biến một chuỗi ký tự thành những *term* nào để đưa vào Lucene inverted index và để xử lý truy vấn toàn văn.

Ví dụ người dùng tìm `"running shoes"`, trong khi tiêu đề sản phẩm là `"Running Shoes for Women"`. Một analyzer có thể chuyển chữ hoa về chữ thường; analyzer khác còn loại stop word hoặc rút gọn `running` thành `run`. Với mã hàng `"RUN-2026-A"`, việc tự ý tách thành `run`, `2026` và `a` lại có thể làm mất ngữ nghĩa **một mã định danh nguyên vẹn**. Vì vậy, chọn analyzer phải dựa trên **loại dữ liệu và cách người dùng tìm kiếm**, không dựa vào tên analyzer nghe có vẻ mạnh hơn.

Sau bài này, người học có thể:

1. Giải thích luồng **character filter → tokenizer → token filter** và sự khác nhau giữa `text` và `keyword`.
2. So sánh các analyzer dựng sẵn: `standard`, `simple`, `whitespace`, `stop`, `keyword`, `pattern`, `fingerprint` và các **language analyzer**.
3. Dùng `_analyze` để quan sát token, offset và position; suy luận tác động tới `match`, `match_phrase` và `term` query.
4. Chọn analyzer cho tiếng Anh, tiếng Việt, mã định danh, dữ liệu máy sinh và bài toán tìm bản ghi tương tự.
5. Áp dụng analyzer vào mapping, thử nghiệm trên một index riêng, kiểm chứng cả recall lẫn precision và biết khi nào cần thiết kế custom analyzer/reindex.

**Phạm vi thực hành:** Elasticsearch có REST API và tài khoản có quyền tạo/xem/xóa index thử nghiệm. Ví dụ sử dụng cú pháp **Kibana Dev Tools Console**. Index lab tên `lab_text_analysis_004`; không chạy lệnh ghi/xóa lên index production.

## 2. Analyzer làm việc như thế nào?

Một analyzer được cấu thành từ ba loại thành phần:

| Thành phần | Chức năng | Ví dụ |
| --- | --- | --- |
| **Character filter** (0 hoặc nhiều) | Chỉnh luồng ký tự **trước** khi token hóa; có thể biến đổi hoặc loại bỏ ký tự. | Loại tag HTML hoặc thay một mẫu ký tự. |
| **Tokenizer** (đúng 1) | Chia văn bản thành các token, gán vị trí và offset. | Cắt ở ranh giới Unicode của từ hoặc ở dấu cách. |
| **Token filter** (0 hoặc nhiều) | Biến đổi, bỏ hoặc bổ sung token theo thứ tự cấu hình. | `lowercase`, `stop`, `stemmer`, `asciifolding`. |

```mermaid
flowchart LR
    A["Chuỗi gốc<br/>The QUICK runners!"] --> B["Character filters<br/>(nếu có)"]
    B --> C["Tokenizer"]
    C --> D["Token filters<br/>lowercase / stop / stemmer..."]
    D --> E["Term dùng trong Lucene index<br/>hoặc truy vấn"]
```

Analyzer dùng khi **index-time** để tạo term cho field `text` và thường được dùng cả khi **search-time** để phân tích câu truy vấn toàn văn. Nếu hai bên cho ra term không tương thích thì dữ liệu có thể tồn tại mà truy vấn vẫn không khớp.

Ví dụ:

- Dùng `standard` khi index `running` → thường sinh term `running`.
- Dùng `english` để phân tích truy vấn `running` → có thể sinh term gốc `run`.
- Nếu chỉ đổi analyzer phía truy vấn mà không lập chỉ mục lại nội dung theo cách tương thích, truy vấn `run` có thể **không khớp** term `running` đã index.

Một token trong `_analyze` thường có các trường `token` (giá trị), `position` (vị trí), `start_offset` và `end_offset` (biên ký tự), cùng `type`. Các trường này giúp giải thích cách query phrase, proximity hoặc highlighting hoạt động. **Thứ tự token và position** không chỉ là chi tiết hiển thị: việc loại stop word có thể để lại khoảng trống vị trí ảnh hưởng truy vấn cụm từ.

## 3. Tổng quan các analyzer dựng sẵn

Elasticsearch cung cấp nhiều analyzer dùng ngay mà không cần tự định nghĩa. Đây là các nhóm quan trọng:

| Analyzer | Cách xử lý chính | Dùng khi nào | Điều dễ sai |
| --- | --- | --- | --- |
| `standard` | Tách theo quy tắc phân đoạn từ Unicode, bỏ phần lớn dấu câu, lowercase; **không bỏ stop word mặc định** | Điểm khởi đầu cho văn bản tự nhiên nhiều ngôn ngữ | Không có từ điển tách từ chuyên biệt cho mọi ngôn ngữ, không tự stemming. |
| `simple` | Tách tại ký tự **không phải chữ cái**, lowercase | Văn bản chỉ cần chữ cái và có thể bỏ chữ số | Mã chứa số, phiên bản, số điện thoại bị mất thành phần quan trọng. |
| `whitespace` | Cắt tại whitespace, **giữ nguyên hoa/thường** và dấu câu trong token | Dữ liệu đã được phân tách sẵn bằng khoảng trắng; cần giữ nguyên ký hiệu | `Quick` khác `quick`, `error!` khác `error`. |
| `stop` | Như `simple`, thêm loại stop word; mặc định dùng danh sách **tiếng Anh** | Nội dung tiếng Anh muốn loại từ quá phổ biến với mục tiêu đã đo đạc | Có thể làm mất từ quan trọng trong tên riêng, cụm ngắn hoặc câu hỏi. |
| `keyword` | Giữ **toàn bộ chuỗi đầu vào** thành một token, không lowercase mặc định | Thử nghiệm chuỗi nguyên vẹn trong cơ chế analyzer | Trên dữ liệu ID/SKU/tag, **field kiểu `keyword`** thường là lựa chọn phù hợp hơn. |
| `pattern` | Tách theo Java regular expression; mặc định dùng `\W+` và lowercase | Văn bản máy sinh có dấu phân cách có quy luật | Regex sai có thể làm vỡ mã hoặc gây tốn CPU; `_` không bị tách bởi `\W+` mặc định. |
| `fingerprint` | Chuẩn hóa, lowercase, ASCII folding, sắp xếp và khử term trùng, nối thành **một token** | Sinh dấu vân tay để nhóm ứng viên trùng/tương tự | Mất thứ tự và số lần lặp; không phù hợp cho full-text relevance thông thường. |
| **Language analyzer**, ví dụ `english`, `french`, `german` | Chuỗi token filter theo đặc điểm ngôn ngữ, thường có stop word và stemming | Nội dung biết rõ ngôn ngữ và cần nhận diện các biến thể từ | Stemming/stop word có thể làm giảm precision; dùng sai ngôn ngữ có thể phản tác dụng. |

Danh sách dựng sẵn không đồng nghĩa mọi ngôn ngữ có analyzer riêng. **Elasticsearch không cung cấp analyzer tên `vietnamese` trong danh sách language analyzer dựng sẵn**. Văn bản tiếng Việt cần được thử nghiệm kỹ với `standard`, rồi cân nhắc bộ tách từ/ngôn ngữ chuyên biệt hoặc xử lý ở tầng ingest nếu yêu cầu tìm kiếm cụm từ nhiều âm tiết chính xác hơn.

### 3.1. `standard`: lựa chọn mặc định cho văn bản tự nhiên

`standard` là analyzer mặc định cho trường `text` nếu không khai báo analyzer khác. Nó dùng ranh giới từ theo Unicode và lowercase. Với văn bản:

```text
The 2 QUICK Brown-Foxes
```

ta có thể nhận các token:

```text
[the, 2, quick, brown, foxes]
```

Đặc điểm cần chú ý:

- Giữ lại `2` vì token số có nghĩa; `simple` và `stop` có thể bỏ ký tự số.
- Giữ lại `the` do `standard` mặc định **không loại stop words**.
- Không tự biến `foxes` thành `fox`; muốn stemming cần language analyzer hoặc cấu hình khác.
- Lowercase hỗ trợ tìm kiếm không phân biệt hoa/thường nhưng **không tự xóa dấu tiếng Việt**.

**Khi chọn:** tiêu đề/tóm tắt/tin tức/văn bản hỗn hợp cần baseline an toàn và chưa có bằng chứng analyzer chuyên biệt tốt hơn.

### 3.2. `simple`, `whitespace` và `stop`: ba lựa chọn dễ nhầm

Giả sử đầu vào:

```text
The 2 QUICK Brown-Foxes
```

Kết quả điển hình:

| Analyzer | Token dự kiến | Vì sao |
| --- | --- | --- |
| `simple` | `the`, `quick`, `brown`, `foxes` | Tách tại số/dấu gạch nối và lowercase. |
| `whitespace` | `The`, `2`, `QUICK`, `Brown-Foxes` | Chỉ tách ở dấu cách; giữ hoa/thường và dấu `-`. |
| `stop` | `quick`, `brown`, `foxes` | Tương tự `simple`, sau đó loại `the` trong danh sách stop word tiếng Anh. |

`whitespace` đặc biệt dễ gây hiểu lầm: “có thể tìm theo từ” không đồng nghĩa “không phân biệt hoa/thường”. Nếu field được index bằng `whitespace` với token `QUICK`, truy vấn `quick` được phân tích bằng cùng analyzer thành `quick` và thường không khớp.

`stop` không phải lựa chọn tốt mặc định cho mọi ngôn ngữ. Ví dụ tên bài hát, tên công ty hoặc tiêu đề rất ngắn có thể chứa những từ stop word mang ý nghĩa chính; xóa chúng có thể làm truy vấn rỗng hoặc giảm độ chính xác. Khi cần quản lý stop word, hãy đo trên truy vấn thực tế và cân nhắc bộ từ dừng theo ngôn ngữ/miền dữ liệu.

### 3.3. `keyword` analyzer và field `keyword` là hai thứ khác nhau

Analyzer `keyword` nhận `"RUN-2026-A"` và trả về **một token duy nhất** là `"RUN-2026-A"`. Tuy vậy, sử dụng `analyzer: keyword` trên một trường kiểu `text` **không biến nó thành trường `keyword`**. Kiểu `keyword` có cấu trúc lập chỉ mục, doc values và hành vi term-level query/aggregation phù hợp cho giá trị chính xác.

Ví dụ dữ liệu:

- `sku`, `order_id`, `country_code`, `status`, tag, email dùng để lọc chính xác → cân nhắc field `keyword`.
- `description`, `content`, tên sản phẩm cần tìm theo từ → field `text` với analyzer phù hợp.
- Cùng một tiêu đề cần cả tìm kiếm toàn văn và sort/group chính xác → dùng **multi-field**: `title` là `text`, `title.raw` là `keyword`.

Muốn so khớp keyword **không phân biệt hoa/thường** ở mức lập chỉ mục, cân nhắc **normalizer** cho field `keyword` (ví dụ lowercase), vì normalizer duy trì một giá trị đơn thay vì tách thành nhiều token. Không cấu hình `analyzer` trực tiếp như field `text` trên `keyword`.

### 3.4. `pattern`: linh hoạt khi delimiter là một quy tắc rõ ràng

Analyzer `pattern` mặc định tách ở `\W+`, tức các chuỗi **không phải** ký tự word theo regex Java, rồi lowercase. Ví dụ `"ERROR-404|WARN"` thường thành `[error, 404, warn]`.

Nhưng `_` thuộc nhóm ký tự word trong regex này nên `"trace_id-123"` có thể thành `[trace_id, 123]` thay vì `[trace, id, 123]`. Nếu muốn tách cả dấu gạch dưới, cần viết regex phù hợp và **escape dấu `\` hai lần trong JSON**, ví dụ `"\\W+|_"`. Với dữ liệu ID có cấu trúc, việc tách cũng có thể không mong muốn; đừng sử dụng `pattern` chỉ vì chuỗi chứa dấu phân cách.

Biểu thức chính quy quá phức tạp có thể gây vấn đề hiệu năng; nên giới hạn input, kiểm tra tính cần thiết và thử trên dữ liệu xấu/bất thường.

### 3.5. `fingerprint`: chuyên biệt cho nhóm dữ liệu gần trùng

`fingerprint` chuẩn hóa token, thường chuyển ký tự có dấu sang dạng ASCII tương ứng, loại trùng, sắp xếp và nối thành một term duy nhất. Hai đầu vào:

```text
Blue red blue
red blue
```

có thể tạo cùng fingerprint:

```text
blue red
```

Điều này có ích để đề xuất **ứng viên trùng lặp** dù thứ tự từ khác nhau. Nhưng `"red blue"` và `"blue red"` có thể mang nghĩa khác nhau trong ngữ cảnh; fingerprint không phải bằng chứng hai bản ghi giống nhau. Ngoài ra analyzer có giới hạn độ dài token đầu ra (`max_output_size` mặc định 255), quá dài có thể **không sinh token**. Không nên dùng fingerprint làm analyzer chính của trường cần relevance scoring hoặc phrase search.

### 3.6. Language analyzer: chọn đúng ngôn ngữ và đánh giá độ mất mát

Analyzer như `english` hỗ trợ stemming (ví dụ hình thái `running` có thể quy về `run`) và danh sách stop word tiếng Anh. Điều đó tăng khả năng tìm thấy các biến thể từ nhưng cũng có thể gom các từ không nên xem là tương đương trong một lĩnh vực.

Với dữ liệu đa ngôn ngữ, các phương án có thể là:

- Có metadata ngôn ngữ rõ ràng → lập chỉ mục vào field/index sử dụng analyzer tương ứng từng ngôn ngữ.
- Nội dung pha tiếng Anh/tiếng Việt hoặc chưa xác định ngôn ngữ → bắt đầu với `standard`, đo chất lượng và cân nhắc pipeline nhận diện/tách nội dung.
- Tên riêng, thương hiệu, mã kỹ thuật → thường cần thêm field `keyword` hoặc giữ bản không stemming để tránh mất precision.

**Đối với tiếng Việt:** một “từ” có thể gồm nhiều âm tiết cách nhau bằng dấu cách, như `"học máy"` hay `"điện thoại"`. `standard` phân tích theo ranh giới Unicode nhưng không hiểu mọi từ ghép tiếng Việt; việc tách thành các âm tiết có thể làm tăng kết quả không liên quan. Đồng thời, bỏ dấu bằng ASCII folding có thể hợp nhất `"ma"` và `"má"`, làm tăng recall nhưng giảm precision. Vì vậy cần có tập truy vấn đánh giá tiếng Việt trước khi quyết định dùng bộ tách từ chuyên biệt, token synonyms, folding hay plugin phù hợp.

## 4. Dùng `_analyze` để quan sát hành vi trước khi chọn

API `_analyze` giúp kiểm tra analyzer mà **không cần tạo index** nếu dùng analyzer dựng sẵn. Mỗi ví dụ dưới đây là một request độc lập trong Dev Tools Console:

```http
POST /_analyze
{
  "analyzer": "standard",
  "text": "The 2 QUICK Brown-Foxes"
}

POST /_analyze
{
  "analyzer": "simple",
  "text": "The 2 QUICK Brown-Foxes"
}

POST /_analyze
{
  "analyzer": "whitespace",
  "text": "The 2 QUICK Brown-Foxes"
}

POST /_analyze
{
  "analyzer": "stop",
  "text": "The 2 QUICK Brown-Foxes"
}
```

Thử các trường hợp đặc biệt:

```http
POST /_analyze
{
  "analyzer": "keyword",
  "text": "RUN-2026-A"
}

POST /_analyze
{
  "analyzer": "pattern",
  "text": "ERROR-404|WARN"
}

POST /_analyze
{
  "analyzer": "fingerprint",
  "text": "Blue red blue"
}

POST /_analyze
{
  "analyzer": "english",
  "text": "The runners are running quickly"
}

POST /_analyze
{
  "analyzer": "standard",
  "text": "Giày chạy bộ nữ cao cấp"
}
```

Đọc mảng `tokens` trong phản hồi; với mỗi token chú ý `token`, `position`, `start_offset` và `end_offset`. Không so toàn bộ JSON response vì những metadata khác có thể phụ thuộc phiên bản; với kiểm thử tự động, chỉ so chuỗi token và các thuộc tính thật sự quan trọng cho nghiệp vụ.

Muốn xem thêm **chuỗi thành phần đã chạy** (tokenizer/token filters) có thể thử:

```http
POST /_analyze
{
  "analyzer": "english",
  "text": "The runners are running quickly",
  "explain": true
}
```

`explain: true` làm phản hồi chi tiết hơn để điều tra pipeline; không cần bật trong mọi request của hệ thống thật.

### 4.1. Ví dụ kết quả để người học đối chiếu

Với đầu vào `"The 2 QUICK Brown-Foxes"`, tập token cơ bản thường như sau:

```text
standard   → [the, 2, quick, brown, foxes]
simple     → [the, quick, brown, foxes]
whitespace → [The, 2, QUICK, Brown-Foxes]
stop       → [quick, brown, foxes]
```

Các kết quả minh họa sử dụng bộ analyzer mặc định. Nếu một analyzer được cấu hình lại với stop word, pattern hoặc token filter tùy chọn thì token có thể khác. Hãy tin kết quả `_analyze` trên cluster thực tế hơn việc nhớ thuộc lòng bảng.

### 4.2. Kiểm tra bằng curl từ terminal

Nếu không dùng Kibana, ví dụ dưới đây gửi request tới Elasticsearch **local HTTP** có basic auth, và `curl` hỏi mật khẩu tương tác:

```bash
curl --silent --show-error --fail-with-body \
  -u elastic \
  -X POST "http://127.0.0.1:9200/_analyze" \
  -H "Content-Type: application/json" \
  --data-binary '{"analyzer":"standard","text":"The 2 QUICK Brown-Foxes"}'
```

Trên PowerShell dùng `curl.exe` và điều chỉnh quy tắc escape quote nếu cần. Với Elasticsearch bật TLS, dùng URL `https://` và CA tin cậy; không bỏ xác thực chứng chỉ hoặc ghi mật khẩu thật vào lịch sử shell.

## 5. Chọn analyzer theo yêu cầu nghiệp vụ

Không có analyzer tốt nhất cho mọi dữ liệu. Hãy đi từ **người dùng tìm gì** và **kết quả đúng/sai được định nghĩa thế nào**:

| Nhu cầu | Lựa chọn khởi đầu | Cần thử/đo thêm |
| --- | --- | --- |
| Mô tả sản phẩm, bài viết, ghi chú tiếng Việt hoặc nhiều ngôn ngữ | `text` + `standard` | Từ ghép, lỗi chính tả, dấu tiếng Việt, từ đồng nghĩa, phrase search. |
| Bài viết tiếng Anh dài có biến thể số ít/số nhiều, chia động từ | `text` + `english` | Có muốn stemming/stopword removal không? So kết quả với `standard`. |
| Tiêu đề có nhiều thương hiệu và tên riêng tiếng Anh | `text` + `standard`, có thể thêm multi-field `english` | Cân bằng recall/precision; stemming có làm nhầm thương hiệu không? |
| Mã hàng, UUID, tag, trạng thái, category code | **Field `keyword`** | Có cần normalizer lowercase, bỏ khoảng trắng đầu/cuối hay không? |
| Cần exact match và full-text trên cùng giá trị | Multi-field `text` và `keyword` | `ignore_above`, sorting, terms aggregation, chi phí lưu trữ. |
| Dữ liệu token hóa sẵn, giữ nguyên ký hiệu/hoa thường | `whitespace` | Cần case-sensitive thật không? Dấu câu cuối từ có gây miss không? |
| Log hoặc chuỗi máy sinh có delimiter cố định | `pattern` hoặc tokenizer chuyên biệt | Quy tắc delimiter, regex, mã có dấu `-`/`_`, performance. |
| Nhóm ứng viên trùng lặp bỏ qua thứ tự từ | `fingerprint` trên **field riêng** | False positive, mất thứ tự, max output, kiểm chứng ứng viên bằng dữ liệu gốc. |
| Cần loại stop word ở ngôn ngữ cụ thể | `stop` hoặc language analyzer phù hợp | Danh sách stop word, query rỗng, tên riêng, câu hỏi ngắn. |
| Tiếng Việt yêu cầu tách từ ghép và chất lượng cao | Thử `standard` làm baseline, đánh giá bộ tách từ chuyên biệt | Từ đa âm tiết, từ lóng, dấu, tên địa danh, domain vocabulary, độ trễ. |

**Quy trình chọn thực tế:**

1. **Phân loại field:** văn bản tự nhiên, tên riêng, identifier hay chuỗi máy sinh. Với identifier, ưu tiên kiểu `keyword` thay vì cố “tối ưu” một analyzer toàn văn.
2. **Xác định ngôn ngữ:** ngôn ngữ cố định, đa ngôn ngữ hay chưa biết; nhận diện những từ chuyên ngành cần bảo toàn.
3. **Nêu tiêu chí thành công:** người dùng có cần khớp chính xác mã, có chấp nhận kết quả gần đúng, hay cần phrase search?
4. **Dùng `_analyze` với dữ liệu thật:** thử cả câu ngắn, dấu câu, ký tự Unicode, số, viết hoa, tiếng Việt có dấu và trường hợp bất thường.
5. **Thử cùng tập truy vấn gán nhãn:** so số kết quả liên quan, thứ hạng (relevance), truy vấn không kết quả và hiệu năng; tránh đánh giá chỉ bằng một câu ví dụ.
6. **Kiểm chứng với index thử nghiệm:** các token đẹp trên `_analyze` chưa đủ nếu Query DSL, mapping, multi-field và score thực tế không đạt yêu cầu.

## 6. Thực hành: hai cách phân tích khác nhau trên cùng dữ liệu

Lab sử dụng index `lab_text_analysis_004` với một số field `text` có analyzer khác nhau và một field `keyword` cho SKU. Cần bảo đảm index này chưa tồn tại hoặc chỉ chứa dữ liệu do chính bạn tạo; nếu tên đã được người khác sử dụng, đặt tên lab riêng và thay nhất quán các request. Ví dụ chỉ thực hiện trên môi trường học tập.

### 6.1. Tạo index với mapping tường minh

```http
PUT /lab_text_analysis_004
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "title_whitespace": {
        "type": "text",
        "analyzer": "whitespace"
      },
      "title_english": {
        "type": "text",
        "analyzer": "english"
      },
      "description": {
        "type": "text",
        "analyzer": "standard"
      },
      "sku": {
        "type": "keyword"
      }
    }
  }
}
```

Ý nghĩa của cấu hình:

- `title` được phân tích bằng `standard` để tìm theo từ, còn `title.raw` dùng `keyword` cho exact match, sort và terms aggregation.
- `title_whitespace` cố tình không lowercase để quan sát ảnh hưởng tới truy vấn.
- `title_english` phục vụ tiếng Anh và cho thấy tác động của stemming.
- `description` chứa tiếng Việt nhưng mới dùng `standard` làm baseline.
- `sku` là identifier: Elasticsearch lưu như `keyword`, không chia nó thành từng phần.
- `dynamic: strict` làm request ghi thất bại nếu payload chứa field chưa khai báo, giúp lab dễ phát hiện sai tên field.

### 6.2. Ghi hai document có ID cố định

```http
PUT /lab_text_analysis_004/_doc/1?refresh=wait_for
{
  "title": "Quick Shoes 2026",
  "title_whitespace": "Quick Shoes 2026",
  "title_english": "Running shoes for women",
  "description": "Giày chạy bộ nam êm nhẹ",
  "sku": "RUN-2026-A"
}

PUT /lab_text_analysis_004/_doc/2?refresh=wait_for
{
  "title": "Quick Shoes Pro",
  "title_whitespace": "Quick Shoes Pro",
  "title_english": "Walking shoes for women",
  "description": "Giày đi bộ nữ chất lượng cao",
  "sku": "WALK-2026-B"
}
```

`refresh=wait_for` yêu cầu chờ một lần refresh làm thao tác ghi tìm kiếm được. Nếu index đã tồn tại và có các document khác, kết quả `_count`/`_search` có thể khác ví dụ; trong lab mới tạo, có hai document với ID `1` và `2`.

### 6.3. Kiểm tra analyzer theo field đã lưu

API `POST /{index}/_analyze` với `field` cho phép dùng analyzer của **field được khai báo trong mapping**:

```http
POST /lab_text_analysis_004/_analyze
{
  "field": "title",
  "text": "Quick Shoes 2026"
}

POST /lab_text_analysis_004/_analyze
{
  "field": "title_whitespace",
  "text": "Quick Shoes 2026"
}

POST /lab_text_analysis_004/_analyze
{
  "field": "title_english",
  "text": "Running shoes for women"
}
```

Kỳ vọng `title` cho token lowercase, còn `title_whitespace` giữ chữ hoa `Quick` và `Shoes`. `title_english` có thể loại stop word `for` và stemming `running` thành `run`. Kiểm tra output thực tế để biết token nào hiện diện, không suy ra từ tên field.

### 6.4. Thử các truy vấn và giải thích khác biệt

**A. `standard` thường không phân biệt hoa/thường:**

```http
GET /lab_text_analysis_004/_search
{
  "query": {
    "match": {
      "title": "QUICK"
    }
  }
}
```

Kỳ vọng trả **2 document** vì `title` index `quick` và query `QUICK` cũng được lowercase thành `quick`.

**B. `whitespace` giữ chữ hoa/thường:**

```http
GET /lab_text_analysis_004/_search
{
  "query": {
    "match": {
      "title_whitespace": "quick"
    }
  }
}

GET /lab_text_analysis_004/_search
{
  "query": {
    "match": {
      "title_whitespace": "Quick"
    }
  }
}
```

Nếu không có analyzer override hay dữ liệu thêm, truy vấn `quick` dự kiến **0 hit**, còn `Quick` có **2 hit**. Điều này cho thấy lựa chọn analyzer thay đổi cả truy vấn chứ không chỉ giai đoạn ghi.

**C. `english` có stemming:**

```http
GET /lab_text_analysis_004/_search
{
  "query": {
    "match": {
      "title_english": "run"
    }
  }
}
```

Với language analyzer `english` mặc định, document `1` chứa `Running` thường khớp truy vấn `run` sau stemming; document `2` chứa `Walking` không khớp. Đây là ví dụ về tăng recall theo hình thái từ, không bảo đảm mọi từ đồng nghĩa đều được tìm thấy.

**D. SKU cần exact match bằng `term` query:**

```http
GET /lab_text_analysis_004/_search
{
  "query": {
    "term": {
      "sku": "RUN-2026-A"
    }
  }
}

GET /lab_text_analysis_004/_search
{
  "query": {
    "term": {
      "sku": "run-2026-a"
    }
  }
}
```

Khi chưa cấu hình normalizer hay tùy chọn case-insensitive trên query, ví dụ viết đúng hoa/thường trả document `1`, còn ví dụ viết thường có thể không khớp. Đừng dùng `match` với analyzer tùy ý để giả vờ mã SKU là văn bản tự nhiên.

**E. Lấy giá trị chính xác từ multi-field:**

```http
GET /lab_text_analysis_004/_search
{
  "size": 0,
  "aggs": {
    "by_title": {
      "terms": {
        "field": "title.raw",
        "size": 10
      }
    }
  }
}
```

`title.raw` không phục vụ full-text ranking mà dùng cho group/sort theo **chuỗi tiêu đề nguyên vẹn**. Hai document dự kiến tạo hai bucket riêng. Đây là lý do multi-field thường thực tế hơn việc cố dùng một analyzer duy nhất cho mọi truy vấn.

### 6.5. Kiểm tra các API kết quả và mapping

```http
GET /lab_text_analysis_004/_mapping

GET /lab_text_analysis_004/_count

GET /lab_text_analysis_004/_settings?include_defaults=true
```

Đối chiếu `mappings.properties.title.analyzer`, `title.fields.raw.type` và `title_whitespace.analyzer`. Những setting mặc định khác có thể xuất hiện trong phản hồi nhưng không nhất thiết là cấu hình mình đã khai báo.

Khi đã xác nhận **chỉ chứa dữ liệu lab này** và hoàn thành bài:

```http
DELETE /lab_text_analysis_004
```

Lệnh `DELETE` xóa toàn bộ index và mapping của lab, không phải chỉ hai document. Không dùng wildcard khi dọn, không xóa data directory hoặc Docker volume của node. Nếu chạy lại, tạo index bằng bước 6.1.

## 7. Index analyzer, search analyzer và thay đổi cấu hình

### 7.1. Vì sao hai giai đoạn cần nhất quán?

Một field `text` có thể có:

- `analyzer`: phân tích nội dung **khi lập chỉ mục**.
- `search_analyzer`: phân tích chuỗi của các truy vấn tìm kiếm, khi được hỗ trợ; nếu không chỉ rõ, thường dùng analyzer tương ứng của field.
- `search_quote_analyzer`: một số ngữ cảnh truy vấn cụm từ/quoted text có thể dùng analyzer riêng.

Mặc định nên để index-time và search-time analyzer tương thích về token. Có thể chủ động khác nhau trong trường hợp đặc biệt (ví dụ quản lý synonym hay stop word), nhưng cần kiểm chứng phrase query và relevance. Tùy chọn `analyzer` trong một truy vấn `match` có thể ghi đè analyzer dùng khi phân tích chính câu truy vấn đó.

Ví dụ mapping có `analyzer: "standard"` và `search_analyzer: "english"` chỉ có ý nghĩa nếu chấp nhận rủi ro những token stemming tạo ra ở truy vấn **không có** trong inverted index cũ. Không nên cấu hình hai analyzer khác nhau chỉ vì muốn query “thông minh hơn”.

### 7.2. Khi nào cần tạo index mới?

Analyzer là một phần của cách Lucene tạo term tại **index-time**. Sau khi field đã chứa dữ liệu, việc thay đổi `analyzer` index-time của field thường **không thể sửa trực tiếp** để thay thế các term đã lập chỉ mục. Quy trình chuẩn khi cần thay là:

1. Tạo index mới với mapping/analyzer đúng, kể cả multi-field và settings.
2. Chạy reindex dữ liệu từ nguồn (hoặc ingest lại từ nguồn gốc) để sinh term theo analyzer mới.
3. Đối chiếu dữ liệu, query/score, latency, số document và kết quả aggregation.
4. Chuyển read/write alias hoặc routing ứng dụng có kiểm soát; xử lý các ghi đồng thời trong thời gian migration.
5. Giữ index cũ cho đến khi chắc chắn có thể rollback, rồi xóa theo kế hoạch.

Một số tham số cho **search-time** có thể được cập nhật riêng theo quy tắc của phiên bản Elasticsearch, nhưng điều đó **không** làm Lucene tự tạo lại các term index-time. Sửa index template cũng chỉ ảnh hưởng tới index/backing index tạo sau đó, không sửa các segment của index hiện hữu.

### 7.3. Khi nào cần custom analyzer?

Các analyzer dựng sẵn là điểm bắt đầu. Nếu không analyzer nào đáp ứng yêu cầu, có thể xây dựng `custom` từ char filter, tokenizer và token filter, chẳng hạn:

```http
PUT /lab_text_custom_004
{
  "settings": {
    "analysis": {
      "analyzer": {
        "folded_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    },
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "folded_text"
      }
    }
  }
}

POST /lab_text_custom_004/_analyze
{
  "analyzer": "folded_text",
  "text": "Điện thoại thông minh"
}
```

**Chú ý:** Ví dụ này minh họa kỹ thuật cấu hình; ASCII folding có thể làm mất khác biệt dấu tiếng Việt, nên **chỉ dùng nếu đã đánh giá hiệu quả**. Nó không tự tách từ ghép tiếng Việt thành các đơn vị ngữ nghĩa tối ưu.

Nếu thực hiện ví dụ bổ sung trên, dọn **đúng index riêng**:

```http
DELETE /lab_text_custom_004
```

Muốn giữ cả tìm kiếm có dấu và không dấu, cân nhắc multi-field hoặc chiến lược truy vấn nhiều field có trọng số, thay vì áp đặt folding cho tất cả dữ liệu.

## 8. Tiêu chí đánh giá chất lượng và hiệu năng

Chọn analyzer bằng phép đo, không chỉ qua quan sát một chuỗi token:

| Tiêu chí | Câu hỏi cần kiểm tra | Dấu hiệu sai |
| --- | --- | --- |
| **Precision** | Kết quả ở top đầu có thực sự liên quan? | Fingerprint/stopword/folding/stemming khiến quá nhiều tài liệu không liên quan được xếp cao. |
| **Recall** | Những document nên tìm thấy có bị bỏ sót? | Hoa/thường không tương thích, từ ghép Việt bị tách không như mong đợi, analyzer query khác index. |
| **Phrase/proximity** | Truy vấn đúng cụm, đúng vị trí có hoạt động? | Tách token, xóa stopword hoặc thay position khiến kết quả cụm từ bất ngờ. |
| **Exact match** | SKU, order ID, mã trạng thái có khớp chính xác? | Dùng `text` với analyzer tách mã gây trùng giả hoặc không khớp. |
| **Sorting/aggregation** | Có group/sort theo nguyên giá trị cần thiết? | Dùng `text` không có multi-field `keyword`; dùng sai data type. |
| **Index size và tốc độ ingest** | Analyzer tạo bao nhiêu term, có thêm nhiều subfield? | Tăng chi phí CPU/IO và dung lượng cho những field hiếm khi được query. |
| **Search latency** | Analyzer query và Query DSL có tạo nhiều term/candidate? | Truy vấn chậm, nhiều token từ synonym/expansion, bộ lọc không tối ưu. |
| **Tính ổn định** | Khi đổi analyzer/version, kết quả có thay đổi đáng kể? | Ranking thay đổi mà không có bộ đánh giá truy vấn để phát hiện. |

Với các tài liệu tiếng Anh/Việt, nên lập một tập nhỏ có nhãn: truy vấn, document đúng, document gần đúng và document không liên quan. So sánh top-k, MRR/nDCG hoặc các chỉ số thích hợp; đồng thời theo dõi các truy vấn **zero hits**, độ trễ P95 và kích thước index. Một analyzer cải thiện một truy vấn nhưng làm giảm chất lượng trên phần lớn truy vấn còn lại chưa chắc là lựa chọn tốt.

**Relevance scoring** cũng chịu ảnh hưởng của analyzer: BM25 dùng term frequency, document frequency và độ dài field; nếu analyzer gộp quá nhiều từ hoặc loại bỏ nhiều term, tập thống kê thay đổi. Do đó đánh giá analyzer phải đi kèm kết quả Query DSL thực tế.

## 9. Các hiểu lầm thường gặp

**“`standard` xóa hết stop words.”** Không đúng. Mặc định `standard` không có stop words; `stop` và nhiều language analyzer mới có cơ chế loại từ dừng.

**“`simple` đơn giản nên luôn nhanh và tốt hơn.”** Không có bảo đảm. Nó loại chữ số, gây lỗi với `"iPhone 16"`, `"HTTP 500"` hoặc mã phiên bản.

**“`whitespace` tự lowercase.”** Không đúng. Nó giữ nguyên hoa/thường và dấu câu.

**“`keyword` analyzer bằng field kiểu `keyword`.”** Không đúng. Analyzer và kiểu mapping là hai khái niệm khác nhau.

**“Mọi tiếng Việt nên dùng analyzer `english` để có stemming.”** Không đúng. Stemming tiếng Anh không phải bộ tách từ tiếng Việt, có thể làm hỏng dữ liệu và giảm chất lượng.

**“`fingerprint` đủ để quyết định hai bản ghi trùng nhau.”** Không đúng. Nó cố ý bỏ thứ tự và số lần lặp, chỉ nên dùng như tín hiệu hoặc bước tạo ứng viên.

**“Thay analyzer của field đã có dữ liệu là đổi luôn term trong index.”** Không đúng. Phần lớn thay đổi index-time yêu cầu tạo index mới và reindex.

**“Test `_analyze` thành công nghĩa là truy vấn tốt.”** Chưa đủ. Phải kiểm tra mapping, Query DSL, ranking, dữ liệu tiếng Việt thực tế và hiệu năng.

## 10. Bài tập thực hành

1. **Phân tích token:** chạy `_analyze` với `"HTTP 500 - SERVER_ERROR"` qua `standard`, `simple`, `whitespace`, `pattern` và `keyword`. Ghi lại token nào bị bỏ/tách, giải thích rủi ro nếu dữ liệu là error code.
2. **So sánh stemming:** so `standard` và `english` trên `"The runners are running quickly"`. Sau đó tìm `run` trên trường `title_english` và giải thích sự khác biệt so với field `title` dùng `standard`.
3. **Kiểm thử case sensitivity:** với `title_whitespace`, so truy vấn `quick` và `Quick`; dự đoán số hit và đối chiếu response.
4. **Thiết kế field:** đề xuất mapping cho `product_name`, `sku`, `brand`, `description_vi`, `description_en` và `tags`. Nêu analyzer, multi-field, yêu cầu sort và aggregation.
5. **Tiếng Việt:** thử các cụm `"học máy"`, `"máy học"`, `"điện thoại thông minh"`, `"Điện thoại"` và `"điện thoai"`. Giải thích những chỗ `standard` chưa đủ để hiểu ngữ nghĩa/ngôn ngữ.
6. **Fingerprint:** thử `"blue red blue"` và `"red blue"`, so token; tìm hai trường hợp khác nhau về ý nghĩa nhưng có cùng fingerprint. Đề xuất bước đối chiếu bổ sung.
7. **Chọn trước khi deploy:** lập năm truy vấn có document liên quan được gán nhãn, chạy trên hai index có `standard` và `english` cho văn bản tiếng Anh; so recall, precision và mức độ thay đổi score.

**Tiêu chí hoàn thành:** người học giải thích được output của từng analyzer dựng sẵn, không dùng analyzer toàn văn cho identifier cần exact match, chọn được baseline phù hợp cho tiếng Việt/tiếng Anh, kiểm thử bằng `_analyze` và Query DSL, đồng thời biết khi nào cần multi-field, normalizer, custom analyzer hoặc reindex.

## 11. Tài liệu tham khảo chính thức

- [Elastic — Built-in analyzer reference](https://www.elastic.co/docs/reference/text-analysis/analyzer-reference)
- [Elastic — Standard analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-standard-analyzer)
- [Elastic — Simple analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-simple-analyzer)
- [Elastic — Stop analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-stop-analyzer)
- [Elastic — Pattern analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-pattern-analyzer)
- [Elastic — Fingerprint analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-fingerprint-analyzer)
- [Elastic — Language analyzers](https://www.elastic.co/docs/reference/text-analysis/analysis-lang-analyzer)
- [Elastic — Analyzer anatomy](https://www.elastic.co/docs/manage-data/data-store/text-analysis/anatomy-of-an-analyzer)
- [Elastic — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze)
- [Elastic — Specify an analyzer](https://www.elastic.co/docs/manage-data/data-store/text-analysis/specify-an-analyzer)

Các mặc định, tên analyzer và khả năng cấu hình cần được đối chiếu theo **phiên bản Elasticsearch đang chạy**. Với ứng dụng production, nên kiểm thử trên tập dữ liệu và truy vấn đại diện trước khi đổi analyzer, bởi những thay đổi ở index-time có thể yêu cầu lập chỉ mục lại toàn bộ dữ liệu.

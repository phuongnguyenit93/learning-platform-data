# Dùng _analyze để quan sát token, vị trí và offset trong Elasticsearch

## 1. Bài toán: tại sao cùng một văn bản lại có nhiều kết quả tìm kiếm?

Trong chương **Phân tích văn bản** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, chúng ta học cách nhìn trực tiếp kết quả mà Elasticsearch tạo ra khi xử lý một chuỗi văn bản. Module bao quát lập chỉ mục document, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch. Trong số đó, **text analysis** là mắt xích quan trọng vì kết quả phân tích quyết định các term được đưa vào inverted index và cách một số truy vấn toàn văn được diễn giải.

Ví dụ người dùng nhập `Blue Running Shoes`, còn dữ liệu sản phẩm chứa `blue running shoes!`. Một truy vấn `match` có thể tìm thấy sản phẩm vì analyzer biến cả hai chuỗi thành những token tương thích. Nhưng với một mã SKU cần khớp chính xác, cách phân tích kiểu toàn văn có thể lại là lựa chọn sai.

Để biết hệ thống thực sự đang tạo những token nào, hãy dùng **Analyze API**:

```http
POST /_analyze
{
  "analyzer": "standard",
  "text": "Blue Running Shoes!"
}
```

API này trả về các token sau khi phân tích chuỗi, **không tạo document hoặc ghi nội dung vào index**. Đây là công cụ quan sát và thử nghiệm analyzer trước khi chọn mapping, đánh giá truy vấn hoặc tìm nguyên nhân search không khớp.

Sau bài học, bạn có thể:

1. Chạy `/_analyze` và `/{index}/_analyze` với built-in analyzer, field mapping hoặc chuỗi xử lý tùy chỉnh.
2. Đọc `token`, `position`, `start_offset`, `end_offset` và `type` từ phản hồi.
3. Phân biệt thứ tự token với vị trí, và phân biệt offset ký tự với số byte UTF-8.
4. Quan sát tác động của lowercase, stop words, char filters, synonym và mảng giá trị.
5. Dùng `explain: true` để lần theo các bước xử lý, kết nối kết quả với `match`, `match_phrase`, highlighting và index-time/search-time analysis.

## 2. Anatomy của một analyzer

Một analyzer dành cho field `text` thường gồm ba nhóm thành phần chạy theo thứ tự:

```mermaid
flowchart LR
    A["Văn bản gốc"] --> B["Character filter<br/>0 hoặc nhiều"]
    B --> C["Tokenizer<br/>đúng một"]
    C --> D["Token filter<br/>0 hoặc nhiều"]
    D --> E["Token stream<br/>term, position, offset, type"]
```

| Thành phần | Nhiệm vụ | Ví dụ | Tác động cần quan sát |
|---|---|---|---|
| **Character filter** | Xử lý chuỗi ký tự **trước khi chia token**. | `html_strip`, `mapping`. | Có thể xóa/thay ký tự; offset cần được ánh xạ về văn bản gốc. |
| **Tokenizer** | Chia văn bản thành token và ghi nhận vị trí, offset ban đầu. | `standard`, `whitespace`, `keyword`. | Quyết định ranh giới từ và thứ tự token. |
| **Token filter** | Biến đổi, loại bỏ hoặc bổ sung token sau khi đã chia. | `lowercase`, `stop`, `asciifolding`, `synonym_graph`. | Có thể thay term, tạo khoảng trống vị trí hoặc token cùng vị trí. |

Analyzer được dùng ở hai thời điểm:

- **Index time:** phân tích giá trị field `text` khi document được lập chỉ mục; những term tạo ra phục vụ inverted index.
- **Search time:** phân tích chuỗi trong truy vấn toàn văn như `match` và `match_phrase` trước khi so khớp với index.

Thông thường hai bên nên dùng quy tắc phân tích tương thích. Một analyzer không phù hợp ở một trong hai bên có thể khiến người dùng tìm không thấy dữ liệu, hoặc tìm ra kết quả khác dự kiến dù `_source` chứa đúng chữ đã nhập.

## 3. Analyze API: các cách gọi phổ biến

Elasticsearch hỗ trợ `POST` (và `GET`) đối với Analyze API. Chúng ta nhất quán dùng **POST** vì request có JSON body. Trong **Kibana Dev Tools Console**:

```http
# Dùng built-in analyzer, chưa cần tạo index.
POST /_analyze
{
  "analyzer": "standard",
  "text": "Hello, WORLD!"
}
```

Khi cần quan sát analyzer thực sự gắn với field, dùng index-specific endpoint:

```http
POST /lab-text-analysis-003/_analyze
{
  "field": "title",
  "text": "Hello, WORLD!"
}
```

Request thứ hai **chỉ hoạt động sau khi index tồn tại**, với field thích hợp; phần tạo index nằm ở mục 8. Nếu chỉ cần thử trước một chuỗi xử lý chưa lưu vào index, có thể gửi các thành phần:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "Hello, WORLD!"
}
```

Các tham số quan trọng:

| Tham số | Ý nghĩa | Lưu ý |
|---|---|---|
| `text` | Chuỗi hoặc mảng chuỗi cần phân tích. | `text` là dữ liệu đầu vào của analyzer, không phải Query DSL. |
| `analyzer` | Tên built-in hoặc analyzer khai báo trong index. | Với analyzer tùy chỉnh đã lưu, thường cần endpoint có index. |
| `field` | Lấy analyzer theo mapping của một field. | Phải chỉ rõ index; `analyzer` tường minh có độ ưu tiên cao hơn `field`. |
| `tokenizer` | Tokenizer khi thử chuỗi xử lý tùy chỉnh. | Có thể kết hợp `char_filter` và `filter`. |
| `char_filter` | Các bước xử lý ký tự, chạy trước tokenizer. | Có thể làm thay đổi độ dài chuỗi trung gian. |
| `filter` | Các token filter, chạy theo thứ tự chỉ định. | Thứ tự filter có thể thay đổi token cuối cùng. |
| `explain` | Trả thông tin chi tiết các bước phân tích. | Phản hồi có thể lớn và có thuộc tính phụ thuộc phiên bản. |
| `attributes` | Giới hạn các token attributes bổ sung khi dùng `explain`. | Không làm thay đổi token thực tế được sinh ra. |

Nếu không chỉ định index hay analyzer, API sử dụng analyzer mặc định áp dụng cho ngữ cảnh đó, thường là `standard`. Để bài thực hành có thể đối chiếu rõ ràng, hãy **chỉ định analyzer tường minh** khi muốn so sánh kết quả.

## 4. Đọc chính xác `token`, `position` và `offset`

Chạy request sau:

```http
POST /_analyze
{
  "analyzer": "standard",
  "text": "Hello, WORLD!"
}
```

Với chuỗi ASCII ngắn này, kết quả có dạng:

```json
{
  "tokens": [
    {
      "token": "hello",
      "start_offset": 0,
      "end_offset": 5,
      "type": "<ALPHANUM>",
      "position": 0
    },
    {
      "token": "world",
      "start_offset": 7,
      "end_offset": 12,
      "type": "<ALPHANUM>",
      "position": 1
    }
  ]
}
```

Giải thích:

| Thuộc tính | Giá trị ví dụ | Cách hiểu |
|---|---|---|
| `token` | `hello` | Nội dung term sau phân tích; không nhất thiết trùng chữ trong input. |
| `position` | `0` | Vị trí logic của token trong chuỗi token; thường bắt đầu từ 0. |
| `start_offset` | `0` | Điểm bắt đầu token so với văn bản nguồn. |
| `end_offset` | `5` | Điểm **kết thúc không bao gồm** của token so với văn bản nguồn. |
| `type` | `<ALPHANUM>` | Nhãn loại token do tokenizer gán; có thể khác theo tokenizer. |

Văn bản `Hello, WORLD!` có các vị trí ký tự:

```text
Ký tự:       H e l l o ,   W O R L D !
Offset:      0 1 2 3 4 5 6 7 8 9 101112
             |---------|   |---------|
Token:       hello         world
Khoảng:      [0,5)         [7,12)
```

Ở đây dấu phẩy tại offset 5, dấu cách tại 6 và dấu chấm than tại 12 không thành token. Hai token còn lại có **position 0 và 1**. Token `world` giữ offset `[7,12)` theo chuỗi gốc dù đã được chuyển thành chữ thường.

### 4.1. Offset là khoảng ký tự, không phải vị trí trong danh sách token

- `position` dùng để lý giải thứ tự/khoảng cách logic giữa các term, rất quan trọng với phrase và proximity query.
- `start_offset` và `end_offset` dùng để liên kết token với **đoạn văn bản nguồn**, hữu ích cho highlighting và chẩn đoán chuẩn hóa ký tự.
- `end_offset` có ngữ nghĩa exclusive: `[start_offset, end_offset)`.
- Không lấy `start_offset` làm vị trí của token trong mảng JSON kết quả.

**Lưu ý Unicode:** Elasticsearch/Lucene báo offset theo vị trí ký tự trong cách biểu diễn văn bản, **không phải số byte của chuỗi UTF-8**. Khi ký tự nằm ngoài Basic Multilingual Plane hoặc có dấu kết hợp Unicode, không nên tự tính offset bằng số byte hay số ký tự hiển thị. Với Java, các thư viện có thể đếm độ dài theo UTF-16 code units; cần kiểm tra cách cắt chuỗi thực tế nếu dùng offset để highlight ngoài Elasticsearch. Ví dụ ASCII ở trên được chọn để không có khác biệt biểu diễn.

### 4.2. Token và từ hiển thị không phải lúc nào giống nhau

Token filter `lowercase` khiến `WORLD` thành `world`. Stemming có thể khiến `running` thành gốc ngắn hơn; synonym có thể tạo thêm token; stop-word filter có thể loại một token. Vì vậy đừng đọc trường `token` như “bản sao của một từ trong `_source`”.

## 5. So sánh tokenizer với cùng một đầu vào

Hãy thử lần lượt:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "Hello, WORLD!"
}

POST /_analyze
{
  "tokenizer": "whitespace",
  "filter": ["lowercase"],
  "text": "Hello, WORLD!"
}

POST /_analyze
{
  "tokenizer": "keyword",
  "filter": ["lowercase"],
  "text": "Hello, WORLD!"
}
```

Các quan sát dự kiến:

| Tokenizer | Các token sau `lowercase` | Điều cần nhận ra |
|---|---|---|
| `standard` | `hello`, `world` | Phân tách từ và thường bỏ dấu câu ở ranh giới. |
| `whitespace` | `hello,`, `world!` | Tách tại khoảng trắng, **giữ dấu câu** bên trong token. |
| `keyword` | `hello, world!` | Toàn bộ chuỗi là **một token**. |

Tokenizer `keyword` ở đây chỉ là một **thành phần của analyzer thử nghiệm**; nó khác mapping field `keyword` trong Elasticsearch. Field `keyword` thường không đi qua analyzer toàn văn mà có thể dùng **normalizer** để chuẩn hóa một term phục vụ khớp chính xác.

Từ ba request, bạn có thể thấy **số token, giá trị token, offset và position phụ thuộc vào tokenizer**. Vì thế việc chọn tokenizer cần dựa trên ý nghĩa của field: mô tả sản phẩm, mã hàng, đường dẫn, email, URL hay câu tiếng Việt có thể có yêu cầu khác nhau.

## 6. `position` không đơn giản là số thứ tự trong mảng tokens

Với `standard` trên một câu thông thường, position có thể tăng lần lượt `0, 1, 2...`. Nhưng token filters có thể **xóa token**, **thêm token cùng vị trí** hoặc tạo cấu trúc biểu diễn nhiều đường đi. Khi đó position có thể nhảy hoặc lặp.

### 6.1. Stop words tạo khoảng trống vị trí

Thử loại từ `and`:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": [
    "lowercase",
    {
      "type": "stop",
      "stopwords": ["and"]
    }
  ],
  "text": "Quick and clever fox"
}
```

Kết quả có thể quan sát theo bảng:

| Token sau filter | `position` | `start_offset` | `end_offset` |
|---|---:|---:|---:|
| `quick` | 0 | 0 | 5 |
| `clever` | 2 | 10 | 16 |
| `fox` | 3 | 17 | 20 |

Từ `and` đã bị loại, nhưng chỗ của nó trong dòng vị trí **được giữ thành một khoảng trống**. Vì thế position của `clever` là **2** thay vì 1. Đây là lý do không thể tính `position` bằng cách lấy chỉ số của phần tử trong `tokens[]`.

Trong các truy vấn phrase/proximity, khoảng cách vị trí quan trọng hơn việc nhìn thấy “hai token đứng cạnh nhau trong JSON response”. Tùy analyzer ở index/search time, việc loại stop words có thể tác động trực tiếp tới khả năng khớp cụm từ.

### 6.2. Token cùng vị trí và `positionLength`

Một số token filter, chẳng hạn `asciifolding` với `preserve_original: true`, có thể sinh **hai dạng token** (dạng gốc và dạng đã gỡ dấu) tại **cùng một vị trí**. Trong trường hợp synonym nhiều từ, các token còn có thể tạo **token graph**, và các thuộc tính mở rộng như `positionLength` giúp biểu diễn một token trải qua nhiều vị trí.

Ví dụ chỉ để quan sát hai cách viết:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": [
    "lowercase",
    {
      "type": "asciifolding",
      "preserve_original": true
    }
  ],
  "text": "Café"
}
```

Hãy quan sát `café` và `cafe` cùng position nếu phiên bản/filter hiện tại sinh cả hai dạng. **Không coi hai token ở cùng position là hai từ đứng cạnh nhau**; chúng đại diện cho các cách biểu diễn thay thế ở cùng một chỗ trong dòng token.

Muốn xem graph/synonym chi tiết hơn, có thể thử `synonym_graph` trong môi trường lab:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": [
    "lowercase",
    {
      "type": "synonym_graph",
      "synonyms": ["ny, new york"]
    }
  ],
  "text": "NY"
}
```

Các token và position sau filter có thể tạo nhiều đường tương ứng với `ny` và `new york`. Để đọc chính xác, dùng `explain` và quan sát các attributes mà phiên bản Elasticsearch trả về. Việc triển khai synonym trong production phải xét **index-time so với search-time** và cách token graph được xử lý; bài này dùng ví dụ để quan sát vị trí, chưa phải thiết kế synonym hoàn chỉnh.

## 7. Character filter: vì sao offset không bằng vị trí trong chuỗi đã biến đổi?

Character filter chạy **trước tokenizer** và có thể biến đổi độ dài văn bản. Ví dụ `html_strip` loại bỏ thẻ HTML:

```http
POST /_analyze
{
  "char_filter": ["html_strip"],
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "<b>Blue</b> shoes",
  "explain": true
}
```

Khái quát:

```text
Input gốc:              <b>Blue</b> shoes
Sau character filter:   Blue shoes
Token dự kiến:          blue, shoes
Offset của token:       cần ánh xạ ngược về input gốc
```

Elasticsearch/Lucene dùng cơ chế hiệu chỉnh offset (*offset correction*) để gắn token với vị trí của văn bản **trước khi char filter thay đổi**. Đó là lý do không nên tự cắt chuỗi đã strip HTML bằng offset rồi cho rằng vị trí phải trùng.

Ví dụ khác là mapping char filter thay một ký hiệu bằng chuỗi dài hơn:

```http
POST /_analyze
{
  "char_filter": [
    {
      "type": "mapping",
      "mappings": ["& => and"]
    }
  ],
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "Tom & Jerry",
  "explain": true
}
```

Sau biến đổi, tokenizer có thể thấy `Tom and Jerry`, trong khi văn bản gốc chỉ có một ký tự `&`. Hãy đọc `detail.charfilters` và token offsets để nhận biết sự khác biệt. **Character filters có thể điều chỉnh offset; token filters không được tùy tiện thay đổi offsets của token**. Việc mở rộng/thu gọn chuỗi là một lý do cần thử analyzer trước khi xây dựng highlighting theo chuỗi gốc.

## 8. Tạo một custom analyzer và quan sát theo field mapping

Để lặp lại cùng một cấu hình trong ứng dụng thực tế, hãy khai báo analyzer ở **index settings** rồi gắn vào field trong **mapping**. Ví dụ tạo index lab `lab-text-analysis-003`. Các lệnh tiếp theo dùng **Kibana Dev Tools Console**, giả sử cluster hoạt động và tài khoản có quyền tạo index, ghi document, đọc mapping.

```http
PUT /lab-text-analysis-003
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "catalog_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "catalog_text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      }
    }
  }
}
```

Đây là lab một primary, không replica để đơn giản hóa cluster một data node; **không phải mẫu cấu hình chịu lỗi cho production**. Nếu index đã tồn tại, Elasticsearch không tạo đè; chọn tên lab khác thay vì xóa tài nguyên chưa xác minh.

Phân tích theo mapping của `title`:

```http
POST /lab-text-analysis-003/_analyze
{
  "field": "title",
  "text": "Café Running Shoes"
}
```

Theo cấu hình, token được chuẩn hóa dự kiến là `cafe`, `running`, `shoes`; `asciifolding` bỏ dấu ở những ký tự Latin được hỗ trợ. Vị trí/offset phải đọc từ phản hồi thực tế. Chẳng hạn `Café` có thể thành `cafe` **nhưng offset vẫn chỉ vào đoạn `Café` trong input**.

Kiểm tra analyzer đã khai báo trực tiếp theo tên:

```http
POST /lab-text-analysis-003/_analyze
{
  "analyzer": "catalog_text",
  "text": "Café Running Shoes"
}
```

Và xem mapping/settings để biết field đang dùng cấu hình gì:

```http
GET /lab-text-analysis-003/_mapping
GET /lab-text-analysis-003/_settings
```

### 8.1. So với field `keyword`

`title.raw` và `sku` trong ví dụ là các field `keyword`, thường phục vụ lọc chính xác, sorting hoặc aggregation. Không dùng kết quả `_analyze` với `standard` để suy ra một truy vấn `term` trên `keyword` sẽ tự tách từ. **`term` query không phân tích chuỗi như `match` query**.

Với field `keyword`, có thể dùng **normalizer** nếu cần chuẩn hóa nhất quán nhưng vẫn giữ một term; cách này khác với analyzer toàn văn có thể phát nhiều token. Trước khi chọn field, xác định nghiệp vụ đang cần tìm từng từ trong tiêu đề hay cần khớp nguyên mã/nhãn.

### 8.2. Đọc nội dung sau khi index

```http
PUT /lab-text-analysis-003/_doc/p001?refresh=wait_for
{
  "sku": "SHOE-001",
  "title": "Café Running Shoes"
}

GET /lab-text-analysis-003/_search
{
  "query": {
    "match": {
      "title": "cafe shoes"
    }
  }
}
```

Với analyzer minh họa, document `p001` thường có thể khớp cả `cafe` và `shoes`. Đó không có nghĩa `_source.title` bị sửa thành `cafe running shoes`: `_source` vẫn biểu diễn dữ liệu nguồn theo cách lưu trữ đã cấu hình. Analysis quyết định **term để tìm kiếm**, không đồng nghĩa thao tác sửa văn bản gốc.

## 9. `explain: true`: nhìn vào từng bước xử lý

Phản hồi mặc định của Analyze API chỉ cần trường `tokens`. Khi bật `explain`, Elasticsearch trả thông tin `detail` về analyzer và một số thành phần trung gian:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": [
    "lowercase",
    {
      "type": "stop",
      "stopwords": ["and"]
    }
  ],
  "text": "Quick and clever fox",
  "explain": true
}
```

Tùy kiểu analyzer và phiên bản, bạn có thể thấy:

| Phần phản hồi | Câu hỏi có thể giải đáp |
|---|---|
| `detail.custom_analyzer` | Đây có phải analyzer tùy chỉnh gồm các thành phần riêng? |
| `detail.charfilters` | Có biến đổi chuỗi đầu vào trước tokenizer không? |
| `detail.tokenizer.tokens` | Tokenizer ban đầu chia câu thành những token/offset/position nào? |
| `detail.tokenfilters` | Sau từng filter, token nào bị đổi, loại bỏ hoặc bổ sung? |
| `detail.analyzer.tokens` | Kết quả cuối cùng của analyzer được mô tả theo một cấu trúc trả về chi tiết. |
| Các token attributes bổ sung | Có thuộc tính như `keyword`, `positionLength` hoặc thông tin khác không? |

**Không giả định phản hồi luôn có tất cả các khóa trên**: định dạng `detail` khác nhau giữa built-in analyzer và custom analyzer; phần thông tin Lucene bổ sung được tài liệu đánh dấu là có thể thay đổi. Để chẩn đoán, hãy đọc phản hồi thật của cluster bạn sử dụng.

Có thể giới hạn danh sách attributes phụ bằng:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "Hello, WORLD!",
  "explain": true,
  "attributes": ["keyword"]
}
```

`attributes` **không yêu cầu analyzer sửa token**; chỉ giới hạn những thuộc tính bổ sung được trình bày trong chế độ giải thích.

### 9.1. Cách so sánh từng bước có hệ thống

Với câu `Quick and clever fox`:

1. Chạy chỉ `tokenizer: standard` để lấy ranh giới từ và offset ban đầu.
2. Thêm `lowercase`, so sánh nội dung token với các offset và position.
3. Thêm `stop` loại `and`, kiểm tra token biến mất nhưng `position` của `clever` vẫn nhảy.
4. Bật `explain` để quan sát từng filter.
5. Thay `text` bằng câu thực tế của ứng dụng rồi ghi nhận các trường hợp token bất thường.

Quy trình này cụ thể hơn việc chỉ nhận xét “analyzer có vẻ không khớp”, vì nó chỉ ra **bước xử lý nào gây ra sự khác biệt**.

## 10. `position` và phrase/proximity query

Vị trí term được dùng trong những truy vấn cần thứ tự hoặc khoảng cách, như `match_phrase` và một số span/proximity query.

Ví dụ với document:

```http
PUT /lab-text-analysis-003/_doc/p002?refresh=wait_for
{
  "sku": "SHOE-002",
  "title": "Red Running Shoes"
}
```

Analyzing `Red Running Shoes` bằng `catalog_text` tạo các token `red`, `running`, `shoes` ở vị trí liên tiếp `0, 1, 2`.

```http
# Hai token đứng cạnh nhau trong title.
GET /lab-text-analysis-003/_search
{
  "query": {
    "match_phrase": {
      "title": "running shoes"
    }
  }
}

# Hai token red và shoes cách nhau bởi running.
GET /lab-text-analysis-003/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "red shoes",
        "slop": 0
      }
    }
  }
}
```

Với `p002`, query `running shoes` có thể khớp theo cụm từ; `red shoes` với `slop: 0` **không khớp theo cụm liền kề** do có token `running` ở giữa. Nếu tăng slop phù hợp, query có thể cho phép khoảng cách đó. Đây là lý do **hai query có cùng term nhưng khác khoảng cách/position có thể cho kết quả khác nhau**.

Để kiểm tra thực tế, so sánh `match` và `match_phrase` trên cùng input. `match` thường chú trọng sự xuất hiện của term theo boolean/scoring; `match_phrase` quan tâm thêm thứ tự và vị trí.

### 10.1. Mảng chuỗi và `position_increment_gap`

Elasticsearch hỗ trợ field `text` chứa nhiều chuỗi, ví dụ:

```json
{
  "title": ["red running", "shoes sale"]
}
```

Mặc định Elasticsearch thêm **khoảng cách vị trí giả** giữa những giá trị chuỗi của một field được phân tích. Tham số mapping `position_increment_gap` thường có giá trị mặc định **100**, nhằm tránh hầu hết phrase query vô tình nối token ở hai phần tử khác nhau.

Hãy thử:

```http
POST /lab-text-analysis-003/_analyze
{
  "field": "title",
  "text": [
    "red running",
    "shoes sale"
  ]
}
```

Quan sát `position` giữa `running` và `shoes`: đó không còn là hai token liền nhau của cùng một chuỗi. Đừng suy rằng hai phần tử `text[]` tự động ghép thành một câu liên tục. Khi dùng phrase query với `slop` rất lớn, việc vượt qua khoảng cách giả **vẫn có thể xảy ra**; muốn thay đổi hành vi, phải hiểu và cấu hình `position_increment_gap` thích hợp.

## 11. Offset liên hệ thế nào với highlighting?

Highlighting cần xác định đoạn văn bản nguồn tương ứng với term khớp. `start_offset`/`end_offset` từ `_analyze` giúp bạn hiểu tại sao một token có dạng đã chuẩn hóa nhưng vẫn được liên kết với một đoạn có chữ hoa, dấu tiếng Việt hoặc ký tự HTML trong nội dung gốc.

Tuy nhiên, **`_analyze` không chứng minh rằng index đã lưu offsets trong postings hoặc term vectors**. Cấu hình lưu vị trí/offset khi index là một vấn đề khác:

- `index_options: positions` hỗ trợ thông tin vị trí term cho phrase/proximity ở nhiều chế độ index.
- `index_options: offsets` có thể lưu thêm start/end offsets trong postings để phục vụ một số kiểu highlighting.
- `term_vector: with_positions_offsets` có thể lưu term vectors cho từng document và phục vụ một số loại highlighter, đổi lại chi phí dung lượng.

Không cần bật tất cả những setting này chỉ để chạy Analyze API. Khi debug **tokenization**, dùng `_analyze`; khi cần kiểm tra các term thực sự liên quan **một document đã lưu**, xem **Term Vectors API**; khi debug **vì sao document được chấm điểm/khớp**, dùng `_explain` hoặc công cụ profile truy vấn trong ngữ cảnh phù hợp.

Các API phục vụ câu hỏi khác nhau:

| API | Trả lời câu hỏi |
|---|---|
| `POST /_analyze` | *Chuỗi này sẽ được analyzer chia thành những token, vị trí và offset nào?* |
| `POST /index/_analyze` với `field` | *Analyzer theo mapping của field trong index này xử lý chuỗi ra sao?* |
| `GET /index/_termvectors/id` | *Term, vị trí/offset của document đã lưu có thể được truy xuất như thế nào?* |
| `GET /index/_explain/id` | *Một truy vấn cụ thể có khớp document này và vì sao được chấm điểm như vậy?* |
| `GET /index/_search` + `highlight` | *Những đoạn nội dung nào được highlight khi truy vấn tìm kiếm thực tế?* |

## 12. Văn bản tiếng Việt: đọc token trước khi kết luận “đúng nghĩa”

Một ví dụ cho dữ liệu tiếng Việt:

```http
POST /_analyze
{
  "analyzer": "standard",
  "text": "Điện thoại thông minh ở Hà Nội"
}
```

Đây là thử nghiệm hữu ích để xem `standard` phân tách theo ranh giới Unicode và chuẩn hóa chữ. Nhưng **không nên giả định mỗi token tạo ra là một từ/cụm từ có nghĩa tiếng Việt**. Chẳng hạn `điện thoại` là một khái niệm gồm nhiều âm tiết; analyzer chung có thể tách nó theo ranh giới khoảng trắng/thành phần và không tự hiểu đó là một thực thể ngôn ngữ thống nhất.

Hãy ghi nhận:

- Analyzer tạo bao nhiêu token, có giữ dấu/hoa thường không?
- Các token trong từ ghép xuất hiện ở position nào?
- Offset có chỉ đúng vùng chữ gốc không, nhất là văn bản có dấu Unicode?
- Câu truy vấn người dùng có được phân tích **tương thích** với văn bản đã index không?
- Việc dùng `asciifolding` có làm giảm khả năng phân biệt những từ/địa danh khác nghĩa hay không?

Ví dụ thử loại dấu ở cấp token:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": [
    "lowercase",
    "asciifolding"
  ],
  "text": "Hà Nội, Café"
}
```

So sánh token với request không dùng `asciifolding`. Không tự coi cấu hình này là một **Vietnamese word segmenter** hoàn chỉnh: tách từ tiếng Việt, đồng nghĩa, xử lý tên riêng và relevance cần giải pháp/phân tích riêng và thử nghiệm trên dữ liệu thật. Một số ký tự, dấu kết hợp hoặc dạng chuẩn hóa Unicode có thể làm kết quả khác kỳ vọng; khi đánh giá độ chính xác, cần dùng bộ test từ vựng thực tế.

## 13. Gọi Analyze API bằng curl và tích hợp luồng phát triển

**Kibana Dev Tools** thuận tiện cho thử nghiệm bằng tay; **curl** thích hợp để tái lập một request từ terminal hoặc quy trình CI. Dưới đây là ví dụ cho Bash/Zsh, dùng endpoint Elasticsearch HTTPS và API key đã được cấp quyền:

```bash
ES_URL='https://localhost:9200'
ES_CA='./http_ca.crt'

# ES_API_KEY phải được cấp từ nguồn bí mật của môi trường trước khi chạy.
curl --cacert "$ES_CA" \
  --request POST "$ES_URL/_analyze" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header 'Content-Type: application/json' \
  --data-binary '{
    "analyzer": "standard",
    "text": "Hello, WORLD!"
  }'
```

Với Elasticsearch không dùng API key, dùng cơ chế xác thực được cluster hỗ trợ. Trong Bash, `curl --user elastic` thường nhắc nhập mật khẩu Basic authentication nếu không truyền mật khẩu trên dòng lệnh. Dùng `--cacert` để xác minh CA trong môi trường TLS tự quản lý; không dùng `--insecure` làm giải pháp mặc định.

Để kiểm tra analyzer theo field sau khi tạo index:

```bash
curl --cacert "$ES_CA" \
  --request POST "$ES_URL/lab-text-analysis-003/_analyze" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header 'Content-Type: application/json' \
  --data-binary '{
    "field": "title",
    "text": "Café Running Shoes"
  }'
```

Trong một ứng dụng Java/Spring Data Elasticsearch, hãy coi analyzer là một phần của **hợp đồng mapping**. Bài thử `_analyze` có thể được dùng như phép kiểm tra lúc thiết kế hoặc sau khi triển khai index: nếu cùng một chuỗi test đột nhiên tạo token khác, hãy xem lại mapping, settings, phiên bản Elasticsearch/plugin và pipeline phân tích trước khi sửa Query DSL. **Không gọi `_analyze` cho từng document trong luồng ghi production chỉ để tạo token**: quá trình index text field đã tự sử dụng analyzer của mapping.

## 14. Lỗi thường gặp và cách chẩn đoán

| Biểu hiện | Nguyên nhân có thể gặp | Cách kiểm tra |
|---|---|---|
| `_analyze` trả 404 khi dùng `/index/_analyze` | Index không tồn tại hoặc tên sai. | Kiểm tra `GET /_cat/indices?v` và tên index thực tế. |
| Analyzer được khai báo nhưng API báo không tìm thấy | Gọi `/_analyze` toàn cục thay vì `/{index}/_analyze`; tên analyzer sai. | Gọi endpoint có index, đọc `_settings`. |
| Phân tích với `standard` khác kết quả query thực tế | Field có custom analyzer hoặc `search_analyzer` khác. | Kiểm tra mapping/settings và thử đúng analyzer ở index/search time. |
| Chuỗi có dấu câu cho số token khác kỳ vọng | Chọn `whitespace` thay vì `standard`, hoặc có character filter. | So sánh hai tokenizer và bật `explain`. |
| Các position bị nhảy | Stop filter loại token hoặc có khoảng cách đa giá trị. | Quan sát từng giai đoạn filter và `position_increment_gap`. |
| Hai token có cùng position | Synonym hoặc filter tạo dạng thay thế. | Bật `explain`, xem token graph/attributes. |
| Offset không trùng chỉ số byte trong file | Offset không phải UTF-8 byte offset, có Unicode hoặc char filter. | So sánh với chuỗi nguồn, inspect character filter. |
| Phrase query không khớp dù các từ đều tồn tại | Thứ tự, khoảng cách vị trí, analyzer hoặc `slop` không phù hợp. | So sánh `match`, `match_phrase` và positions từ `_analyze`. |
| `term` query trên field `text` không tìm thấy chữ gốc | `term` không thực hiện text analysis như `match`. | Dùng `match` cho full text, `keyword` cho exact match. |
| Request quá dài tạo quá nhiều token | Analyzer sinh token hàng loạt do ngram/synonym hoặc input quá lớn. | Rút nhỏ dữ liệu test, xem `index.analyze.max_token_count`; đừng chạy thử trên khối dữ liệu vô hạn. |
| HTTP 401/403 | Credential chưa đúng hoặc thiếu quyền gọi API. | Dùng quyền phù hợp, kiểm tra cấu hình xác thực. |

**Lưu ý tài nguyên:** Analyze API có giới hạn số token sinh ra nhằm tránh dùng quá nhiều bộ nhớ; với endpoint không chỉ rõ index, tài liệu hiện hành quy định giới hạn thường là **10.000 token**. Đừng dùng `_analyze` với một tài liệu khổng lồ hoặc tokenizer tạo số tổ hợp quá lớn để thử nghiệm tùy tiện. Tách mẫu dữ liệu thành những ca nhỏ có chủ đích.

### 14.1. Một quy trình debug có thể lặp lại

1. Lưu **chuỗi nguồn** và **chuỗi query** gây lỗi, không chỉ screenshot kết quả search.
2. Lấy mapping `GET /index/_mapping` và settings `GET /index/_settings`; xác định field `text`, `keyword` hay multi-field.
3. Chạy `POST /index/_analyze` với `field` cho chuỗi nguồn; nếu có `search_analyzer` riêng, thử cả analyzer đó trên chuỗi query.
4. So sánh token, position, offset; thêm `explain: true` để truy nguyên filter tạo khác biệt.
5. Chạy `match` hoặc `match_phrase` tối giản với đúng field, rồi tăng dần số điều kiện.
6. Chỉ sau khi xác nhận phân tích đúng mới đánh giá scoring, boosting, synonym policy, ngram hoặc thay mapping. Thay index analyzer trên field đã lập chỉ mục thường cần **index mới và reindex**.

## 15. Bài tập quan sát token, vị trí, offset

**Bài 1 — Tự đọc offsets.** Chạy `standard` với `text: "Hello, WORLD!"`. Vì sao `world` có `start_offset: 7` dù `position: 1`?

*Đáp án:* position là thứ tự logic token; offset 7 chỉ vùng chữ `WORLD` trong chuỗi gốc sau dấu phẩy và dấu cách.

**Bài 2 — Đếm position có gap.** Chạy pipeline `standard → lowercase → stop(and)` với `Quick and clever fox`. `clever` có position nào và vì sao?

*Đáp án:* `position: 2`. Token `and` tại position 1 bị loại, nhưng khoảng trống vị trí còn được bảo lưu.

**Bài 3 — So sánh ba tokenizer.** Chạy `standard`, `whitespace`, `keyword` với `Hello, WORLD!`. Dấu câu nằm ở đâu?

*Đáp án:* `standard` thường bỏ dấu câu ranh giới; `whitespace` giữ dấu câu trong token; `keyword` giữ toàn chuỗi làm một token.

**Bài 4 — Quan sát char filter.** Chạy `html_strip` với `<b>Blue</b> shoes` và bật `explain`. Cần so sánh gì?

*Đáp án:* so sánh input gốc, `detail.charfilters`, token sau tokenizer và offsets được ánh xạ về input.

**Bài 5 — Kiểm tra analyzer mapping.** Tạo index lab ở mục 8. Phân tích `Café Running Shoes` bằng `field: title` rồi bằng `analyzer: standard`. Vì sao term đầu có thể khác?

*Đáp án:* `catalog_text` thêm `asciifolding` để tạo dạng `cafe`, còn `standard` không được cấu hình giống hệt.

**Bài 6 — Phân biệt token và relevance.** Hai document có thể tạo cùng một token `shoes` nhưng điểm `_score` khác nhau không?

*Đáp án:* có. Analyzer tạo term để truy vấn; score còn phụ thuộc tần suất term, độ dài field, thống kê shard, similarity và chi tiết query.

**Bài 7 — Mảng `text`.** Với `title: ["red running", "shoes sale"]`, vì sao `match_phrase` thường không coi `running shoes` là cụm liền nhau?

*Đáp án:* `position_increment_gap` tạo khoảng cách giả giữa hai phần tử, mặc định thường là 100.

**Bài 8 — Thử tiếng Việt.** So sánh `standard` và `standard + lowercase + asciifolding` cho `Hà Nội, Café`. Có đủ cơ sở tuyên bố bộ analyzer này giải quyết đúng mọi từ ghép tiếng Việt chưa?

*Đáp án:* chưa. Quan sát token là bước đầu; cần bài kiểm thử phân đoạn từ, đồng nghĩa, dấu Unicode và chất lượng tìm kiếm trên tập dữ liệu thực.

## 16. Tài liệu tham khảo

- [Elastic — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze): cú pháp `_analyze`, analyzer theo field, `explain` và token attributes.
- [Elastic — Anatomy of an analyzer](https://www.elastic.co/docs/manage-data/data-store/text-analysis/anatomy-of-an-analyzer): character filters, tokenizer và token filters.
- [Elastic — Index and search analysis](https://www.elastic.co/docs/manage-data/data-store/text-analysis/index-search-analysis): quan hệ giữa index-time và search-time analysis.
- [Elastic — Specify an analyzer](https://www.elastic.co/docs/manage-data/data-store/text-analysis/specify-an-analyzer): quy tắc chọn analyzer cho field và query.
- [Elastic — Stop token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-stop-tokenfilter): loại stop words và cấu hình filter.
- [Elastic — Position increment gap](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/position-increment-gap): vị trí của token giữa các giá trị chuỗi trong mảng.
- [Elastic — Index options](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/index-options): thông tin position và offset trong postings.
- [Elastic — Term vectors](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/term-vector): dữ liệu term/position/offset lưu theo document.

**Nguyên tắc thực hành:** khi gặp hiện tượng search lạ, hãy xem **dòng token trước khi sửa truy vấn**. `token` cho biết term sẽ được so khớp, `position` cho biết thứ tự/khoảng cách logic, còn `start_offset`/`end_offset` giúp liên hệ term với văn bản gốc. Kết hợp `/_analyze`, `explain` và mapping thật sẽ giúp bạn chẩn đoán chính xác vấn đề phân tích văn bản thay vì đoán theo chuỗi JSON trong `_source`.

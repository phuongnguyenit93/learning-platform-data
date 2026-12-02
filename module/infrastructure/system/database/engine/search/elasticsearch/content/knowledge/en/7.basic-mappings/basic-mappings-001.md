# Mapping là gì và vì sao cần xác định kiểu dữ liệu trước khi nạp

## Mục tiêu bài học

Trong chương **Mapping cơ bản** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, việc xác định kiểu dữ liệu là bước thiết kế quyết định Elasticsearch **lập chỉ mục**, **tìm kiếm**, **lọc**, **sắp xếp** và **phân tích document** như thế nào.

Sau bài này, bạn có thể:

1. Giải thích **mapping** là gì, khác gì với một document JSON và với settings của index.
2. Chọn những kiểu field cơ bản: `text`, `keyword`, `integer`, `long`, `float`, `double`, `boolean`, `date`, `object` và biết khi nào cần `nested`.
3. Phân biệt **explicit mapping** và **dynamic mapping**, hiểu tác động của dữ liệu đầu tiên khi Elasticsearch tự suy kiểu.
4. Lý giải vì sao cần xác định field type trước khi nạp nhiều document: tránh tìm kiếm sai, aggregation thất bại, dữ liệu không nhất quán và phải reindex.
5. Tạo index với mapping chủ động, nạp dữ liệu, đọc mapping thực tế, thử Query DSL, kiểm tra dữ liệu sai kiểu.
6. Biết cách thay đổi schema khi nghiệp vụ phát triển mà không ghi đè hoặc phá hỏng dữ liệu đang dùng.

Bài này cung cấp nền tảng cho các phần analyzer, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Các ví dụ dùng Elasticsearch REST API theo cú pháp Kibana Dev Tools; hành vi chi tiết của một số field type và setting có thể phụ thuộc phiên bản cluster.

## 1. Mapping là bản mô tả cấu trúc và cách xử lý các field

Xét document gửi vào Elasticsearch:

```json
{
  "sku": "ES-001",
  "title": "Học Elasticsearch căn bản",
  "category": "search",
  "price_vnd": 250000,
  "in_stock": true,
  "published_at": "2026-09-10"
}
```

Document JSON nói **giá trị nào được gửi lên**. **Mapping** nói **Elasticsearch sẽ hiểu và xử lý mỗi field như thế nào**. Chẳng hạn:

- `sku` là mã nhận diện sản phẩm: cần giữ nguyên ký tự và so khớp chính xác → `keyword`.
- `title` là tên sách: người dùng muốn tìm theo từ hoặc cụm từ → `text` với analyzer phù hợp.
- `category` là nhãn phân loại: dùng để filter/aggregation → `keyword`.
- `price_vnd` là số tiền nguyên: cần so sánh lớn/nhỏ, sort, tính tổng/trung bình → `long`.
- `in_stock` là trạng thái đúng/sai → `boolean`.
- `published_at` là ngày công bố: cần lọc theo thời gian → `date`.

Một phần mapping minh họa:

```json
{
  "properties": {
    "sku": { "type": "keyword" },
    "title": { "type": "text" },
    "category": { "type": "keyword" },
    "price_vnd": { "type": "long" },
    "in_stock": { "type": "boolean" },
    "published_at": { "type": "date" }
  }
}
```

Trong mapping thực, các cấu hình có thể còn bao gồm analyzer, multi-field, normalizer, `index`, `doc_values`, `store`, `ignore_above` và các tham số liên quan đến kiểu dữ liệu. Ở bài nhập môn, điều quan trọng nhất là chọn **kiểu đúng với ý nghĩa và truy vấn dự kiến**.

### 1.1. Mapping, settings và `_source` không phải cùng một thứ

| Thành phần | Chứa gì? | Ví dụ |
|---|---|---|
| **Document / `_source`** | Nội dung nghiệp vụ được gửi và được giữ làm nguồn (theo cấu hình index) | `"price_vnd": 250000` |
| **Mapping** | Định nghĩa field và cách xử lý giá trị để lập chỉ mục/truy vấn | `"price_vnd": {"type": "long"}` |
| **Index settings** | Tham số vận hành index, gồm primary/replica shard, refresh và nhiều thiết lập khác | `"number_of_shards": 1` |

Khi tạo một Elasticsearch index, bạn có thể khai báo `settings` và `mappings` trong cùng request, nhưng chúng điều khiển hai nhóm chức năng khác nhau.

### 1.2. Mapping liên hệ với Lucene ra sao?

Elasticsearch dựa trên **Apache Lucene** để lưu và tìm kiếm trong từng shard. Kiểu field quyết định dữ liệu được đưa vào những cấu trúc thích hợp của Lucene. Ví dụ:

- Field `text` qua analyzer tạo term; inverted index giúp tìm document chứa các term.
- Field `keyword` giữ một giá trị có ý nghĩa khớp chính xác; có thể có cấu trúc dùng cho filter, sort hoặc aggregation.
- Field số/ngày sử dụng các cấu trúc chỉ mục và doc values phù hợp với truy vấn khoảng, sort và thống kê.
- `_source` giúp lấy lại nội dung document; nó không thay thế những cấu trúc tìm kiếm kể trên.

```mermaid
flowchart TD
    D["Document JSON"] --> M["Mapping: chọn field type và thuộc tính"]
    M --> TX["text + analyzer: terms"]
    M --> KW["keyword: giá trị khớp chính xác"]
    M --> NUM["number / date / boolean"]
    TX --> INV["Lucene inverted index"]
    KW --> INV
    KW --> DV["Doc values cho sort/aggregation"]
    NUM --> PT["Cấu trúc phù hợp kiểu dữ liệu, như points"]
    NUM --> DV
    D --> SRC["_source dùng để lấy lại JSON"]
```

Sơ đồ mô tả đường đi khái niệm; không phải mọi field đều có tất cả cấu trúc, và mỗi phiên bản/loại field có thể dùng các cơ chế chi tiết khác nhau.

## 2. Tại sao định nghĩa mapping **trước khi nạp dữ liệu**?

Elasticsearch có thể tự sinh mapping khi gặp field mới, nhưng tự suy đoán từ một giá trị không thể biết hết **ý nghĩa nghiệp vụ** và những truy vấn ứng dụng sẽ cần.

### 2.1. Chuỗi ký tự chưa chắc là một loại dữ liệu có cùng mục đích

Ba giá trị sau đều là chuỗi JSON:

```json
{
  "sku": "001234",
  "title": "Tối ưu truy vấn Elasticsearch",
  "published_at": "2026-09-10"
}
```

Nhưng chúng nên được xử lý khác nhau:

| Field | Nếu chọn sai | Hệ quả |
|---|---|---|
| `sku` | Dùng số nguyên chỉ vì chỉ gồm chữ số | Có thể mất số `0` ở đầu và xử lý không phù hợp với mã định danh |
| `title` | Chỉ dùng `keyword` | Không có hành vi phân tích từ ngữ như `text` cho tìm kiếm toàn văn thông thường |
| `published_at` | Dùng `keyword` thay vì `date` | Không tận dụng ngữ nghĩa ngày tháng và các thao tác thời gian theo cách dự kiến |

**Nguyên tắc:** mã đơn hàng, số điện thoại, mã bưu chính, SKU và ID thường là **định danh**, dù có vẻ là số. Chúng không tự nhiên cần cộng trừ hay tính trung bình; thường chọn `keyword` phù hợp hơn.

### 2.2. Kiểu dữ liệu chi phối API có thể dùng

Ví dụ nghiệp vụ muốn làm các việc sau:

| Nhu cầu | Mapping thích hợp |
|---|---|
| Tìm sách chứa các từ “Elasticsearch” và “Java” | `title: text` |
| Tìm đúng SKU `ES-001` | `sku: keyword` |
| Lọc sách có `price_vnd` dưới 300.000 | `price_vnd: long` hoặc loại số phù hợp |
| Thống kê số sách theo nhóm | `category: keyword` |
| Lọc sách phát hành sau một ngày | `published_at: date` |
| Lọc còn hàng | `in_stock: boolean` |

Nếu tất cả các field bị xem như văn bản thuần, bạn có thể gặp lỗi sort/aggregation, điều kiện khoảng không đúng về ngữ nghĩa hoặc không thể thực hiện truy vấn như thiết kế.

### 2.3. Một field đã có kiểu thì không đổi kiểu tùy tiện

Giả sử lúc đầu mapping `price_vnd` là `text`; vài triệu document đã được index. Sau đó ứng dụng cần tính giá trung bình và muốn đổi field thành `long`. Trong trường hợp thông thường, Elasticsearch **không cho phép sửa trực tiếp kiểu field đã tồn tại** theo cách làm dữ liệu cũ tự chuyển đổi.

Lộ trình thường là:

1. Xây **index mới** với mapping đúng.
2. Chuẩn hóa dữ liệu nguồn, nhất là giá trị sai kiểu.
3. **Reindex** dữ liệu (có thể dùng `_reindex` khi nguồn và quyền truy cập phù hợp).
4. Kiểm tra document count, truy vấn, aggregation và tính toàn vẹn dữ liệu.
5. Chuyển ứng dụng sang index mới, thường thông qua alias hoặc cơ chế chuyển đổi có kiểm soát.

Có thể **thêm field mới** vào mapping đang hoạt động, nhưng tài liệu cũ không tự được lập chỉ mục lại cho mọi thay đổi. Ví dụ thêm một multi-field vào field có sẵn không làm giá trị của document lịch sử tự xuất hiện ở subfield mới; cần backfill qua update-by-query hoặc reindex theo cách phù hợp.

### 2.4. Tránh schema không nhất quán trên nhiều index

Trong hệ thống có index theo ngày/tháng hoặc data stream, cùng tên field có thể xuất hiện với nhiều kiểu ở các backing index nếu template và mapping không được quản lý nhất quán. Query/search và Kibana data view trên nhiều index có thể gặp **field type conflict**.

Vì vậy, mapping cần được thiết kế như một **hợp đồng dữ liệu** giữa producer, Elasticsearch và consumer (API ứng dụng, BI dashboard hoặc Java client).

## 3. Các kiểu field cơ bản và cách chọn

### 3.1. `text`: tìm kiếm toàn văn

`text` thường dùng cho câu, tiêu đề, nội dung và các chuỗi mà người dùng muốn tìm theo **từ ngữ**. Elasticsearch dùng **analyzer** để biến văn bản thành token/term khi index và trong các truy vấn như `match`.

```json
"title": {
  "type": "text"
}
```

Ví dụ giá trị `"Học Elasticsearch căn bản"` có thể sinh các term sau khi chuẩn hóa và phân tích. Cách tách từ cụ thể phụ thuộc analyzer; với tiếng Việt, cần kiểm tra nhu cầu từ ghép và dấu thanh.

Các truy vấn thường gặp: `match`, `match_phrase`, bool query với điều kiện full-text. Thứ tự kết quả có thể dựa vào `_score` và similarity như BM25, tùy cấu hình.

**Lưu ý:** `text` không có doc values thông thường để sort/aggregation trực tiếp. Nếu cần vừa tìm toàn văn vừa nhóm/sắp theo nguyên tiêu đề, tạo multi-field `keyword`.

### 3.2. `keyword`: khớp chính xác, lọc, phân nhóm

`keyword` phù hợp với mã sản phẩm, nhãn danh mục, trạng thái dạng mã, email cần so khớp nguyên giá trị hoặc tag. Elasticsearch không tách `keyword` thành nhiều term theo analyzer của `text`.

```json
"sku": {
  "type": "keyword"
}
```

Với `sku: "ES-001"`, một `term` query tìm đúng `"ES-001"` phù hợp. Mặc định, giá trị `keyword` thường phân biệt chữ hoa/thường, trừ khi cấu hình normalization thích hợp.

**Đừng cho rằng `keyword` luôn là lựa chọn tốt cho mọi chuỗi:** một đoạn mô tả dài dùng `keyword` sẽ không hỗ trợ tìm từng từ như `text`. Ngược lại, dùng `text` cho SKU có thể gây khác biệt không mong muốn khi phân tích token.

### 3.3. Multi-field: cùng giá trị, nhiều cách truy vấn

Ví dụ phổ biến:

```json
"title": {
  "type": "text",
  "fields": {
    "keyword": {
      "type": "keyword",
      "ignore_above": 256
    }
  }
}
```

- `title` dùng cho `match`.
- `title.keyword` dùng cho `term` (khớp nguyên chuỗi), sort hoặc `terms` aggregation khi giá trị được lập chỉ mục.
- `ignore_above` khiến chuỗi vượt ngưỡng cấu hình không được lập chỉ mục vào subfield `keyword`; giá trị vẫn có thể ở `_source`.

Multi-field không phải một object bổ sung trong JSON nguồn. Khi gửi document, bạn chỉ cần trường `title`; Elasticsearch tạo cách lập chỉ mục tương ứng cho `title` và `title.keyword`.

### 3.4. Số nguyên và số thực

Các kiểu thường gặp: `byte`, `short`, `integer`, `long`, `float`, `double`, `scaled_float`. Chọn dựa vào khoảng giá trị, độ chính xác cần thiết và nhu cầu tính toán.

| Dữ liệu | Ví dụ | Gợi ý |
|---|---|---|
| Số lượng hàng trong kho | `42` | `integer` nếu đáp ứng phạm vi |
| Giá VND lưu dạng số nguyên | `250000` | `long`, tránh rủi ro dùng dấu phẩy động cho đơn vị tiền nguyên |
| Điểm đánh giá có thập phân | `4.75` | `float` hoặc `double` tùy sai số cho phép |
| Đại lượng có độ chính xác cố định | `12.345` | Xem xét `scaled_float` nếu phù hợp với hệ số scale |

Giá trị tiền theo nhiều loại tiền tệ nên có mô hình rõ ràng: currency, đơn vị nhỏ nhất, quy tắc chuyển đổi và làm tròn. Chọn `long` không tự xử lý các quy tắc kế toán đó.

Elasticsearch có thể hỗ trợ **coercion** cho một số kiểu, nhưng không nên dựa vào việc tự động chuyển chuỗi `"250000"` thành số ở môi trường production. Producer nên gửi JSON đúng type và xác thực đầu vào rõ ràng.

### 3.5. `boolean` và `date`

`boolean` diễn đạt đúng/sai:

```json
"in_stock": {
  "type": "boolean"
}
```

Ứng dụng nên gửi `true` hoặc `false` dạng boolean JSON, tránh các chuỗi không rõ quy ước như `"yes"`/`"no"`.

`date` dùng để lưu/truy vấn thời điểm:

```json
"published_at": {
  "type": "date",
  "format": "strict_date_optional_time||epoch_millis"
}
```

- `"2026-09-10"` là dạng ngày ISO có thể chấp nhận theo format trên.
- Một số ứng dụng gửi timestamp có múi giờ, ví dụ `"2026-09-10T09:30:00+07:00"`.
- Nếu dùng epoch milliseconds, phải thống nhất **đơn vị mili giây**; nhầm với epoch seconds sẽ gây sai thời gian.
- Khi phân tích báo cáo theo ngày, cần cân nhắc timezone của truy vấn và aggregation.

### 3.6. `object`, mảng và `nested`

Document JSON có thể chứa object:

```json
{
  "supplier": {
    "name": "Alpha",
    "country": "VN"
  }
}
```

Mapping có thể xác định object và các trường con:

```json
"supplier": {
  "type": "object",
  "properties": {
    "name": { "type": "keyword" },
    "country": { "type": "keyword" }
  }
}
```

Elasticsearch hỗ trợ **mảng giá trị** mà không có field type `array` riêng: ví dụ `tags: ["java", "search"]` có thể dùng `type: keyword`. Các giá trị trong cùng mảng phải tương thích với kiểu field đã khai báo; một mảng rỗng hoặc chỉ có `null` không xác định đầy đủ kiểu field khi dynamic mapping.

Đặc biệt cần chú ý **mảng object**:

```json
{
  "offers": [
    { "seller": "A", "price": 100 },
    { "seller": "B", "price": 200 }
  ]
}
```

Với `object` thông thường, Elasticsearch có thể làm phẳng các giá trị bên trong mảng, khiến điều kiện `seller = A` kết hợp `price = 200` khớp sai về cặp object (vì hai giá trị nằm ở hai phần tử khác nhau). Nếu cần giữ quan hệ giữa các field trong **từng phần tử mảng**, hãy xem xét `nested` và `nested` query.

**Giới hạn:** `nested` tạo các Lucene document ẩn bổ sung và có chi phí lưu trữ/truy vấn; chỉ dùng khi đúng ngữ nghĩa nghiệp vụ, không dùng máy móc cho mọi object.

### 3.7. Những kiểu khác sẽ gặp ở phần sau

- `geo_point`, `geo_shape`: dữ liệu tọa độ/địa lý.
- `ip`: địa chỉ IP, không nên xem như chuỗi văn bản thông thường nếu có truy vấn IP.
- `flattened`: object có nhiều key linh hoạt mà không muốn tạo mapping con cho từng key; có giới hạn so với mapping có kiểu rõ ràng.
- `dense_vector`: biểu diễn embedding cho tìm kiếm tương đồng; yêu cầu số chiều, similarity và cách index phù hợp với phiên bản, mô hình và mục tiêu.
- `alias` (field alias): cung cấp tên khác trỏ đến field trong một số trường hợp, không thay đổi type gốc.

Bài này chỉ cần ghi nhớ: chọn mapping từ **mục đích truy vấn và ngữ nghĩa dữ liệu**, không chỉ nhìn hình dạng JSON đầu vào.

## 4. Dynamic mapping và explicit mapping

### 4.1. Dynamic mapping hoạt động ra sao?

Khi index cho phép `dynamic`, Elasticsearch có thể tự thêm mapping mới cho những field chưa được khai báo khi document đầu tiên chứa chúng được nạp.

Ví dụ một field mới có giá trị `"2026-09-10"` có thể được nhận diện thành `date` nếu tính năng phát hiện ngày và định dạng tương ứng được bật. Chuỗi thường có thể sinh mapping `text` kèm subfield `keyword` theo quy tắc dynamic mapping mặc định. Số nguyên JSON có thể được suy thành `long` và số thực có thể được suy thành `float`; các quyết định cụ thể phụ thuộc quy tắc mapping của phiên bản và dynamic template.

**Điểm quan trọng:** dynamic mapping không đọc được mục tiêu nghiệp vụ. Cùng giá trị `"00123"`, máy không biết đó là mã khách hàng phải giữ số 0, hay một đại lượng để cộng trừ.

Nếu các document có kiểu giá trị không nhất quán, dữ liệu đầu tiên có thể khiến mapping được chốt theo một kiểu, rồi document sau gặp lỗi parse hoặc bị coercion không mong muốn.

### 4.2. Các chế độ `dynamic` nên biết

| Chế độ | Ý nghĩa thực tế | Khi nào xem xét |
|---|---|---|
| `true` | Cho phép thêm mapping field mới khi gặp dữ liệu | Khám phá dữ liệu có kiểm soát, bản mẫu nhanh |
| `false` | Field chưa khai báo không được thêm vào mapping và thường không được lập chỉ mục; vẫn có thể nằm trong `_source` | Muốn giữ payload nguồn nhưng chỉ index các field đã biết |
| `strict` | Từ chối document có field chưa được khai báo trong phạm vi mapping áp dụng | Hợp đồng dữ liệu rõ, ngăn field bất ngờ |
| `runtime` | Có thể tạo dynamic runtime fields thay vì index như field thường | Tình huống cần linh hoạt và hiểu đánh đổi truy vấn |

Không nên suy luận rằng mọi field lạ khi `dynamic: false` sẽ “biến mất khỏi document”: nó thường vẫn có trong `_source` nếu bật. Ngược lại, `dynamic: strict` có thể làm thao tác ghi thất bại, nên producer phải được đồng bộ với schema và xử lý lỗi phù hợp.

### 4.3. Explicit mapping

Explicit mapping khai báo field từ trước khi index dữ liệu. Đây là cách có lợi khi:

- Dữ liệu phục vụ ứng dụng với contract rõ ràng.
- Cần truy vấn khoảng, sort, aggregation và điều kiện chính xác.
- Có ID dạng chuỗi số, ngày tháng hoặc text tiếng Việt.
- Cần kiểm soát giới hạn field và tránh mapping explosion.
- Dùng index template để bảo đảm các index tạo sau có schema thống nhất.

Một hệ thống thực tế có thể kết hợp explicit mapping cho các field chính và dynamic template có kiểm soát cho phần dữ liệu mở rộng. Không nhất thiết mọi index phải dùng `strict`, nhưng cần chủ động quản lý schema.

### 4.4. Dynamic template là gì?

**Dynamic templates** cho phép xác định quy tắc mapping cho những field mới dựa trên tên hoặc kiểu dữ liệu suy ra. Ví dụ, ứng dụng muốn mọi field có tên kết thúc bằng `_code` được ánh xạ thành `keyword` thay vì quy tắc chuỗi mặc định. Đây là cách tự động hóa một **quy tắc đã thiết kế**.

Khi dùng template, cần kiểm thử thứ tự quy tắc, pattern và kiểu document thực tế; một template quá rộng có thể áp nhầm mapping cho field không tương ứng với nghiệp vụ.

## 5. Quy trình thiết kế mapping trước khi ingest

### Bước 1 — Liệt kê field và ngữ nghĩa nghiệp vụ

Viết bảng dữ liệu trước khi viết JSON mapping:

| Field | Giá trị ví dụ | Vai trò nghiệp vụ | Kiểu đề xuất |
|---|---|---|---|
| `sku` | `ES-001` | Định danh sản phẩm | `keyword` |
| `title` | `Học Elasticsearch căn bản` | Tìm kiếm theo từ, có thể sort tên | `text` + `keyword` subfield |
| `description` | `Lập chỉ mục document...` | Tìm kiếm toàn văn | `text` |
| `category` | `search` | Filter/aggregation | `keyword` |
| `price_vnd` | `250000` | So sánh và thống kê | `long` |
| `stock` | `18` | Số lượng tồn kho | `integer` |
| `in_stock` | `true` | Điều kiện đúng/sai | `boolean` |
| `published_at` | `2026-09-10` | Range query theo thời gian | `date` |
| `tags` | `["search", "java"]` | Nhiều nhãn chính xác | `keyword` |
| `supplier.name` | `Alpha` | Thuộc tính object | `object` chứa `keyword` |

### Bước 2 — Liệt kê thao tác đọc/ghi sẽ dùng

Thiết kế từ những câu hỏi thực tế:

- Người dùng nhập `"Elasticsearch"` vào ô tìm kiếm → `match` trên `title` hoặc `description`.
- Khách lọc `category = "search"` → `term` trên `category.keyword` nếu category là text; tốt hơn là định nghĩa trực tiếp `category: keyword`.
- Khách chọn giá tối đa 300.000 VND → `range` trên `price_vnd`.
- Dashboard nhóm số sản phẩm theo category → `terms aggregation` trên `category`.
- Danh sách sắp xếp theo giá và ngày mới nhất → doc values của `price_vnd` và `published_at`.

Đi từ use case đến mapping giúp tránh tình huống “lúc đầu index được, sau này query không chạy đúng”.

### Bước 3 — Quyết định quy tắc dữ liệu đầu vào

Kiểm tra:

1. Field nào bắt buộc ở tầng nghiệp vụ? Elasticsearch mapping **không tự thay thế toàn bộ validation** của API ứng dụng.
2. Có cho phép `null` không? Với nhiều field, `null` không được lập chỉ mục thành giá trị tìm kiếm bình thường, trừ các cấu hình đặc thù như `null_value` ở kiểu hỗ trợ.
3. Ngày tháng có timezone và format nào?
4. Số tiền dùng đơn vị nào? Có cần bảo toàn số 0 đầu chuỗi ID không?
5. Object/mảng có mối quan hệ nào cần giữ qua `nested`?
6. Trường không biết trước nên bị từ chối, giữ trong `_source` nhưng không index, hay cho phép dynamic mapping có kiểm soát?

### Bước 4 — Tạo mapping, kiểm tra bằng dữ liệu nhỏ trước khi nhập hàng loạt

Tạo index mẫu riêng, nạp một bộ document đại diện cho giá trị bình thường và biên (rỗng, null, có dấu, số lớn, thời gian khác múi giờ). Xác minh `_mapping`, `_analyze`, `_count`, sort, aggregation và truy vấn trước khi dùng Bulk API cho dữ liệu lớn.

### Bước 5 — Quản lý thay đổi bằng version và template

Khi deploy, nên quản lý mapping như mã cấu hình có version. Đối với nhiều index cùng kiểu, cân nhắc index template. Khi đổi type hoặc analyzer làm thay đổi cách lập chỉ mục, dùng index mới + reindex + kiểm thử + chuyển alias có kiểm soát. Điều này đặc biệt quan trọng khi hệ thống có nhiều dịch vụ ghi dữ liệu hoặc nhiều môi trường.

## 6. Thực hành: tạo explicit mapping và kiểm chứng

Bài thực hành dùng **Kibana Dev Tools Console** (hoặc HTTP client tương đương với endpoint, TLS, quyền truy cập được cấu hình đúng).

Tên index minh họa là `es-lab-mapping-001`. Chỉ thực hành trên index riêng. Kiểm tra trước khi tạo:

```http
HEAD /es-lab-mapping-001
```

Nếu index đã tồn tại, chọn tên mới và thay nhất quán trong tất cả request. Không xóa hay ghi đè index chứa dữ liệu của người khác.

### 6.1. Tạo index với mapping đã định nghĩa

```http
PUT /es-lab-mapping-001
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": { "type": "keyword" },
      "title": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "stock": { "type": "integer" },
      "in_stock": { "type": "boolean" },
      "published_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "tags": { "type": "keyword" },
      "supplier": {
        "type": "object",
        "properties": {
          "name": { "type": "keyword" },
          "country": { "type": "keyword" }
        }
      }
    }
  }
}
```

**Ý đồ thiết kế:** `dynamic: "strict"` giúp phát hiện field bị viết nhầm hoặc field mới chưa được thỏa thuận. `title` có hai cách lập chỉ mục; field giá, ngày, lượng tồn kho phù hợp với truy vấn có kiểu. `supplier` chứa các field con có tên rõ ràng.

Bài lab cấu hình `number_of_replicas: 0` để dễ chạy trên một node; đây không phải khuyến nghị chịu lỗi production.

Đọc mapping:

```http
GET /es-lab-mapping-001/_mapping
GET /es-lab-mapping-001/_settings
```

Kiểm tra `dynamic` và kiểu từng field đúng với request tạo index.

### 6.2. Nạp ba document hợp lệ

```http
PUT /es-lab-mapping-001/_doc/p01?refresh=wait_for
{
  "sku": "ES-001",
  "title": "Học Elasticsearch căn bản",
  "description": "Lập chỉ mục và tìm kiếm dữ liệu document với Elasticsearch.",
  "category": "search",
  "price_vnd": 250000,
  "stock": 18,
  "in_stock": true,
  "published_at": "2026-09-10",
  "tags": ["search", "java"],
  "supplier": {
    "name": "Alpha",
    "country": "VN"
  }
}

PUT /es-lab-mapping-001/_doc/p02?refresh=wait_for
{
  "sku": "DB-002",
  "title": "SQL và cơ sở dữ liệu",
  "description": "Truy vấn quan hệ, tối ưu câu lệnh SQL.",
  "category": "database",
  "price_vnd": 180000,
  "stock": 0,
  "in_stock": false,
  "published_at": "2026-09-12",
  "tags": ["sql", "database"],
  "supplier": {
    "name": "Beta",
    "country": "VN"
  }
}

PUT /es-lab-mapping-001/_doc/p03?refresh=wait_for
{
  "sku": "ES-003",
  "title": "Elasticsearch thực hành với Java",
  "description": "Tìm kiếm toàn văn, aggregation và tích hợp Java.",
  "category": "search",
  "price_vnd": 390000,
  "stock": 7,
  "in_stock": true,
  "published_at": "2026-10-01",
  "tags": ["search", "java"],
  "supplier": {
    "name": "Alpha",
    "country": "VN"
  }
}
```

`refresh=wait_for` giúp các request search sau có thể thấy thay đổi khi refresh hoàn tất. Trong bài lab dùng lệnh riêng để dễ quan sát; ở hệ thống ghi tải cao không nên mặc định chờ refresh sau từng document.

Xác minh số lượng:

```http
GET /es-lab-mapping-001/_count
```

Nếu index hoàn toàn mới và ba request đều thành công, `count` dự kiến bằng **3**. Việc chạy lại lệnh `PUT` cùng `_id` sẽ cập nhật document có ID đó, không tạo thêm ID mới.

### 6.3. Thử tìm kiếm full-text trên `text`

```http
GET /es-lab-mapping-001/_search
{
  "_source": ["sku", "title"],
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  }
}
```

Kết quả dự kiến chứa document `p01` và `p03`. `match` sử dụng analyzer theo cấu hình của `title`; với dữ liệu/field này, từ “Elasticsearch” trong hai tiêu đề giúp hai document phù hợp. `_score` không nên coi là một giá trị cố định giữa mọi cấu hình và phiên bản.

Kiểm tra analyzer đang dùng:

```http
GET /es-lab-mapping-001/_analyze
{
  "field": "title",
  "text": "Học Elasticsearch căn bản"
}
```

Phản hồi `tokens` cho biết các term sau phân tích. Với tiếng Việt, kết quả token hóa còn phụ thuộc analyzer; bài này chưa yêu cầu thiết kế analyzer tối ưu cho từ ghép.

### 6.4. Thử khớp chính xác và lọc số

Tìm theo SKU:

```http
GET /es-lab-mapping-001/_search
{
  "query": {
    "term": {
      "sku": "ES-001"
    }
  }
}
```

Kết quả dự kiến là `p01`. Vì `sku` là `keyword`, truy vấn phù hợp với nhu cầu so khớp giá trị mã sản phẩm.

Lọc category và giá:

```http
GET /es-lab-mapping-001/_search
{
  "_source": ["sku", "price_vnd", "category"],
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ]
    }
  }
}
```

Kết quả dự kiến chỉ có **`p01`**: `p03` thuộc category `search` nhưng giá 390.000 lớn hơn 300.000; `p02` có giá thấp nhưng category là `database`.

### 6.5. Thử sort và aggregation để thấy lợi ích của mapping

Sắp xếp theo giá:

```http
GET /es-lab-mapping-001/_search
{
  "size": 3,
  "_source": ["sku", "price_vnd"],
  "query": { "match_all": {} },
  "sort": [
    { "price_vnd": "asc" }
  ]
}
```

Thứ tự mong đợi: **`p02` → `p01` → `p03`** với giá tương ứng 180.000, 250.000 và 390.000 VND.

Aggregation theo category:

```http
GET /es-lab-mapping-001/_search
{
  "size": 0,
  "aggs": {
    "products_per_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
```

Kết quả logic mong đợi:

| `category` | `doc_count` |
|---|---:|
| `search` | 2 |
| `database` | 1 |

Do field `category` là `keyword`, nó thích hợp với aggregation theo giá trị đầy đủ. Nếu thử sort hoặc terms aggregation trực tiếp trên `title` kiểu `text`, Elasticsearch thường từ chối hoặc yêu cầu cơ chế fielddata; cách đúng trong mapping lab là dùng `title.keyword` khi cần giá trị nguyên tiêu đề.

### 6.6. Thử document sai schema — lỗi dự kiến

**Tình huống A: field chưa khai báo.** Với `dynamic: "strict"`, request sau được kỳ vọng **thất bại** vì `color` không nằm trong mapping:

```http
PUT /es-lab-mapping-001/_doc/p99
{
  "sku": "ES-099",
  "title": "Sách demo",
  "category": "search",
  "price_vnd": 200000,
  "stock": 1,
  "in_stock": true,
  "published_at": "2026-09-15",
  "color": "blue"
}
```

Elasticsearch thường trả lỗi liên quan đến `strict_dynamic_mapping_exception` hoặc mapper khi phát hiện field không được phép; thông điệp/mã chi tiết tùy phiên bản.

**Tình huống B: sai kiểu giá.** Một string không thể diễn giải thành số nguyên cho `price_vnd: long` sẽ gây lỗi parse:

```http
PUT /es-lab-mapping-001/_doc/p98
{
  "sku": "ES-098",
  "title": "Dữ liệu lỗi",
  "category": "search",
  "price_vnd": "khong-ro",
  "stock": 1,
  "in_stock": true,
  "published_at": "2026-09-15"
}
```

Nếu hai request thất bại như kỳ vọng, chúng không thêm document hợp lệ. Kiểm tra lại:

```http
GET /es-lab-mapping-001/_count
```

Kết quả vẫn là **3** nếu index chỉ chứa ba document trước đó. Ví dụ cố ý tạo lỗi để minh họa tính bảo vệ của schema; không dùng các request sai kiểu trong luồng dữ liệu production.

### 6.7. Thêm field mới vào mapping mà không thay field cũ

Nếu nghiệp vụ bổ sung một nhãn xếp hạng `ranking` kiểu `integer`, có thể thêm một field mới:

```http
PUT /es-lab-mapping-001/_mapping
{
  "properties": {
    "ranking": { "type": "integer" }
  }
}
```

Lệnh thêm một field đã được thiết kế vào mapping đang có; `dynamic: strict` không cấm sử dụng field mới sau khi field đó được khai báo.

Kiểm tra:

```http
GET /es-lab-mapping-001/_mapping
```

Những document `p01`, `p02`, `p03` đã có **không tự xuất hiện `ranking` trong `_source`** chỉ vì mapping đã thêm field. Nếu muốn giá trị trên dữ liệu cũ, cần cập nhật/backfill document bằng quy trình phù hợp.

**Đừng thử sửa `price_vnd` từ `long` thành `text` trong index đang có và mong dữ liệu chuyển đổi tại chỗ.** Đây là loại thay đổi thường cần index mới/reindex.

## 7. Khi mapping cần thay đổi sau khi có dữ liệu

### 7.1. Điều gì thường thay được, điều gì cần reindex?

| Nhu cầu | Cách xử lý phù hợp | Điểm cần lưu ý |
|---|---|---|
| Thêm field mới, chưa tồn tại | Update mapping với `properties` mới | Document cũ chưa có giá trị field mới |
| Thêm multi-field cho field hiện có | Có thể update mapping khi thay đổi đó được hỗ trợ | Document cũ cần được cập nhật/reindex để có giá trị ở subfield mới |
| Đổi `price_vnd` từ `text` sang `long` | Tạo index mới và reindex | Phải chuyển dữ liệu, kiểm tra giá trị không hợp lệ |
| Đổi analyzer đã dùng để index `title` | Thường cần index mới và reindex nếu làm thay đổi cách lập chỉ mục | Cấu trúc term cũ không tự được viết lại |
| Đổi number of replicas | Thay index settings trong giới hạn của cluster | Đây là settings, không phải đổi field mapping |
| Đổi number of primary shards | Dùng reindex/split/shrink khi đáp ứng điều kiện | Không update trực tiếp bằng mapping API |

Một index đang có truy vấn/ghi liên tục cần quy trình di trú có kế hoạch. Khi dùng `_reindex`, Elasticsearch đọc dữ liệu từ index nguồn và tạo document ở index đích; nó **không tự sao chép mapping/settings** của nguồn sang đích theo đúng ý bạn. Index đích cần được tạo với mapping thích hợp trước.

### 7.2. Ví dụ quy trình chuyển từ mapping cũ sang mới

Giả sử index cũ là `catalog-v1` và cần dùng mapping giá mới cho `catalog-v2`. Quy trình khái niệm:

```mermaid
flowchart LR
    OLD["catalog-v1: dữ liệu hiện tại"] --> PREP["Kiểm tra schema, chuẩn hóa giá trị"]
    PREP --> NEW["Tạo catalog-v2 với mapping đúng"]
    NEW --> COPY["Reindex / ingest vào catalog-v2"]
    COPY --> QA["Kiểm tra count, query, sort, aggregation"]
    QA --> CUT["Chuyển alias / ứng dụng có kiểm soát"]
```

Lưu ý khi có ghi liên tục: chỉ chạy một lần `_reindex` có thể chưa bao gồm các thay đổi phát sinh trong lúc di trú. Hệ thống thực cần kế hoạch đồng bộ hoặc tạm dừng/định tuyến ghi để bảo đảm dữ liệu đích đầy đủ trước cutover.

## 8. Các lỗi thiết kế mapping thường gặp

| Sai lầm | Hậu quả | Hướng khắc phục |
|---|---|---|
| Để `sku` hoặc số điện thoại thành số | Mất số 0 đầu, sai ngữ nghĩa mã định danh | Dùng `keyword` và validation đầu vào |
| Chỉ dùng `text` cho field cần aggregation | Sort/terms aggregation gặp vấn đề fielddata | Dùng `keyword` hoặc multi-field |
| Dùng `keyword` cho mô tả dài | Tìm từng từ không như mong muốn | Dùng `text`, analyzer phù hợp |
| Dùng `keyword` cho giá hoặc ngày | Query có kiểu/aggregation thời gian không đúng mục tiêu | Dùng number/date |
| Tin dynamic mapping hiểu ý nghĩa dữ liệu | Kiểu bị chốt theo dữ liệu đầu tiên | Explicit mapping và kiểm thử dữ liệu mẫu |
| Dùng `object` cho mảng object cần giữ quan hệ từng phần tử | Điều kiện ghép field có thể khớp nhầm phần tử | Xem xét `nested` + nested query |
| Bật dynamic trên dữ liệu nhiều key không kiểm soát | Mapping explosion, metadata/heap tăng | Giới hạn field, dùng template/`flattened` khi thích hợp |
| Không định nghĩa quy tắc null/missing | Logic filter, tồn kho và báo cáo khó nhất quán | Quy ước rõ giá trị vắng mặt và validation |
| Đổi field type sau khi ingest bằng `PUT _mapping` | Elasticsearch không cho chuyển kiểu trực tiếp | Tạo index mới và reindex |
| Coi mapping là validation nghiệp vụ đầy đủ | Dữ liệu vẫn có thể sai quy tắc kinh doanh | Validation tại nguồn/API và kiểm tra ingest |
| Thiếu quản lý template giữa nhiều index | Field cùng tên nhưng khác type, query cross-index lỗi | Version hóa mapping và index templates |

### 8.1. Chẩn đoán bằng API nào?

| Triệu chứng | API nên kiểm tra | Câu hỏi cần trả lời |
|---|---|---|
| `term` query mã sản phẩm không đúng | `GET /index/_mapping` và `GET /index/_doc/id` | Field là `text` hay `keyword`? Giá trị nguồn có đúng không? |
| `match` không tìm được từ | `GET /index/_analyze`, `GET /index/_mapping` | Analyzer có tạo term như dự kiến không? |
| Lỗi sort/aggregation | `GET /index/_mapping` | Field có kiểu và doc values phù hợp không? |
| Bulk có một số document thất bại | Phản hồi `_bulk`: `errors` và `items[].error` | Field nào parse sai, document nào bị từ chối? |
| Dữ liệu mới xuất hiện chưa thấy qua `_search` | `_refresh` và kiểm tra index/routing | Có phải chỉ chưa refresh? |
| Field mới không xuất hiện trong document cũ | `GET /index/_mapping` và `_source` | Mapping đã thêm nhưng dữ liệu cũ chưa được cập nhật? |
| Nhiều index cùng tên field khác type | Mapping các index liên quan và field caps API | Cần thống nhất schema và reindex? |

## 9. Câu hỏi tự kiểm tra

1. Mapping và `_source` khác nhau ở điểm nào? Vì sao Elasticsearch cần cả hai?
2. Field `customer_code: "000123"` nên dùng `keyword` hay `long`? Giải thích.
3. Vì sao `title: text` phù hợp tìm toàn văn nhưng `title.keyword` phù hợp khi sort/aggregation theo nguyên tiêu đề?
4. Nếu document đầu tiên gửi `price_vnd: "250000"` ở dạng string và để dynamic mapping, điều gì có thể xảy ra khi sau đó cần lọc khoảng?
5. Khi `dynamic: strict`, chuyện gì xảy ra nếu client ghi field `color` chưa có trong mapping?
6. Khi `dynamic: false`, field chưa được khai báo có chắc biến mất khỏi `_source` không?
7. Sự khác nhau giữa field `object` chứa một object và mảng object cần truy vấn tương quan từng phần tử là gì?
8. Nếu đã index hàng triệu document với `price_vnd: text`, có thể đơn giản gửi `PUT _mapping` để đổi thành `long` không? Bạn cần quy trình nào?
9. Trong bài lab, query lọc `category = search` và `price_vnd <= 300000` trả document nào?
10. Trong bài lab, sau khi thêm `ranking` vào mapping, `p01` có tự nhận giá trị `ranking` không?
11. Trường số lượng `stock`, giá `price_vnd`, ngày `published_at` cần những loại truy vấn nào, và mapping có vai trò ra sao?
12. Vì sao cần đồng bộ template/mapping giữa các index theo thời gian trong cùng hệ thống?

**Đáp án gợi ý:**

1. Mapping mô tả cách Elasticsearch xử lý field; `_source` giữ nội dung document khi được bật.
2. `keyword`, vì đây là mã định danh cần giữ nguyên số 0 đầu và so khớp chính xác.
3. `text` được analyzer phân tích thành term; `keyword` giữ giá trị nguyên để nhóm/sort.
4. Dynamic mapping có thể chốt field thành kiểu chuỗi, khiến range query không có ngữ nghĩa số như mong muốn hoặc phát sinh vấn đề mapping.
5. Request bị từ chối vì field chưa khai báo trong phạm vi strict.
6. Không; field vẫn có thể nằm trong `_source` dù không được bổ sung vào mapping/lập chỉ mục.
7. Mảng object phẳng có thể mất tương quan từng phần tử; dùng `nested` khi cần truy vấn đồng thời các field trong cùng phần tử.
8. Không. Cần tạo index mới với mapping chuẩn, chuẩn hóa dữ liệu, reindex, kiểm tra và chuyển ứng dụng.
9. Chỉ `p01`.
10. Không; mapping không tự bổ sung giá trị vào dữ liệu lịch sử.
11. Range/sort/aggregation theo số và date filter/histogram theo ngày; mapping giúp những thao tác này dùng đúng cấu trúc dữ liệu.
12. Tránh field type conflict và đảm bảo truy vấn trên nhiều index hoạt động nhất quán.

## 10. Ghi nhớ và liên hệ bài học tiếp theo

**Mapping là hợp đồng kỹ thuật cho từng field:** tên field là gì, có kiểu nào, được lập chỉ mục và đọc lại theo cơ chế nào. **Chọn kiểu dữ liệu trước khi nạp** giúp tránh việc Elasticsearch vô tình quyết định schema thay nghiệp vụ, giảm lỗi tìm kiếm và tiết kiệm chi phí reindex khi dữ liệu đã lớn.

Khi xây dựng ứng dụng với **Java hoặc Spring Data Elasticsearch**, hãy giữ mapping và kiểu dữ liệu của DTO/entity nhất quán; mã ứng dụng gửi đúng JSON type. Với **Query DSL, relevance scoring, aggregation**, mapping quyết định những phép tìm kiếm và thống kê có ý nghĩa. Với **vector search**, bạn sẽ phải định nghĩa cấu trúc vector phù hợp; với **quản trị shard, tối ưu truy vấn, bảo mật và sao lưu**, mapping cũng là một phần của thiết kế dữ liệu cần version hóa và kiểm tra trong vòng đời index.

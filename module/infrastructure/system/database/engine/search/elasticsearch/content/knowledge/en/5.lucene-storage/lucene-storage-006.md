# Doc values, stored fields và vai trò của _source

## Mục tiêu bài học

Trong chương **Lucene và lưu trữ** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, hiểu cách một field được lưu và lấy lại giúp bạn chọn mapping đúng khi dùng Elasticsearch để **lập chỉ mục, tìm kiếm toàn văn, lọc, sắp xếp và phân tích document**.

Kết thúc bài học, bạn có thể:

1. Phân biệt **inverted index**, **doc values**, **stored fields** và **`_source`** theo hướng truy cập dữ liệu và mục đích sử dụng.
2. Giải thích vì sao field `text` phù hợp với tìm kiếm toàn văn nhưng thường không được sắp xếp hoặc aggregation trực tiếp, còn field `keyword`, số và ngày tháng thường dùng doc values.
3. Hiểu vì sao `store: true` khác với `_source`, và vì sao bật stored fields không tự cải thiện khả năng tìm kiếm.
4. Viết mapping và các request Elasticsearch để quan sát `_source`, `stored_fields`, `docvalue_fields`, sort và aggregation.
5. Đánh giá việc bật/tắt `doc_values`, tối ưu trả về `_source` và rủi ro khi vô hiệu hóa lưu `_source`.
6. Kết nối kiến thức về lưu trữ với Query DSL, relevance scoring, aggregation, tối ưu truy vấn và ứng dụng Java/Spring Data Elasticsearch.

> **Phạm vi:** Bài viết xem xét mô hình lưu trữ phổ biến của Elasticsearch dựa trên Apache Lucene. Chi tiết triển khai, tính năng synthetic `_source`, loại field được hỗ trợ và mặc định có thể khác nhau theo phiên bản Elasticsearch; khi thử nghiệm cần kiểm tra mapping và kết quả API trên cluster thực tế.

## 1. Một field có thể được tổ chức theo nhiều cách

Giả sử có document sản phẩm:

```json
{
  "sku": "ES-101",
  "title": "Thực hành Elasticsearch với Java",
  "category": "search",
  "price_vnd": 320000,
  "in_stock": true,
  "created_at": "2026-09-10"
}
```

Elasticsearch không lưu mọi field dưới một cấu trúc duy nhất rồi dùng nó cho mọi thao tác. Một field có thể tham gia **nhiều cấu trúc dữ liệu khác nhau** tùy mapping và nhu cầu.

| Cơ chế | Hướng truy cập khái niệm | Dùng chủ yếu cho | Có chứa nguyên document không? |
|---|---|---|---|
| **Inverted index** | `term → danh sách document` | Tìm từ, tìm chính xác theo term, xử lý truy vấn văn bản | Không |
| **Doc values** | `document → giá trị field` theo cách tổ chức phù hợp đọc nhiều document | Sort, aggregation, một số script và truy xuất giá trị field | Không |
| **Stored fields** | Lấy giá trị trường đã lưu cho từng document | Trả về một số field cụ thể khi fetch | Không, trừ khi tự lưu đủ mọi field cần thiết |
| **`_source`** | Lấy lại JSON nguồn của document | Hiển thị document, cập nhật bằng một số API, reindex và các luồng cần nội dung gốc | Thông thường có, nếu được giữ |

**Điểm cốt lõi:** một field có thể vừa được lập chỉ mục để tìm kiếm, vừa có doc values để sắp xếp/aggregation, vừa tồn tại trong `_source`. Đây là ba cách sử dụng cùng một dữ liệu cho những nhu cầu khác nhau, không phải ba document nghiệp vụ.

Ví dụ với `category: "search"`:

- Một `term` query có thể tra cấu trúc lập chỉ mục của field `category` để xác định document thuộc nhóm `search`.
- `terms aggregation` có thể sử dụng doc values của `category` để thu thập/nhóm giá trị trên các document.
- Khi trả kết quả, Elasticsearch có thể lấy `category` từ `_source`, hoặc qua cơ chế field retrieval phù hợp.

```mermaid
flowchart TD
    D["Document JSON gửi tới Elasticsearch"] --> M["Mapping xử lý từng field"]
    M --> INV["Inverted index: term → document"]
    M --> DV["Doc values: giá trị theo document"]
    M --> SF["Stored fields: field được lưu riêng"]
    D --> SRC["_source: JSON nguồn"]
    Q1["match / term query"] --> INV
    Q2["sort / aggregation"] --> DV
    Q3["stored_fields"] --> SF
    Q4["GET _doc / _source retrieval"] --> SRC
```

Sơ đồ chỉ trình bày đường đi **điển hình**. Lucene còn nhiều cấu trúc như points/BKD tree, norms, term vectors và cấu trúc vector. Việc thực thi một truy vấn cụ thể có thể sử dụng thêm hoặc kết hợp nhiều cấu trúc. Không nên suy luận mọi filter hay mọi phép phân tích chỉ sử dụng đúng một cấu trúc.

## 2. Doc values: dữ liệu theo cột để đọc giá trị field hiệu quả

### 2.1. Ý tưởng của doc values

Trong tìm kiếm toàn văn, câu hỏi thường là: **“Document nào chứa term X?”**. Inverted index trả lời hiệu quả bằng danh sách document của term.

Trong sắp xếp hoặc aggregation, câu hỏi thường là: **“Giá trị field X của những document phù hợp là gì?”**. Khi cần lấy `price_vnd`, `category` hoặc `created_at` trên hàng nghìn document để sort, tính trung bình hay tạo bucket, một dạng lưu trữ hướng theo field và document phù hợp hơn.

Lucene cung cấp **doc values**, một dạng cấu trúc dữ liệu theo cột trên đĩa (*on-disk, column-oriented*). Elasticsearch khai thác cấu trúc này cho nhiều thao tác sort, aggregation và script.

Ví dụ minh họa ý tưởng (ID dưới đây là ký hiệu dễ đọc, không phải mã document nội bộ thật của Lucene):

| Document | `category` | `price_vnd` |
|---|---|---:|
| D1 | search | 320000 |
| D2 | database | 180000 |
| D3 | search | 450000 |

Nếu sắp xếp theo giá tăng dần, công cụ cần so sánh các giá trị `180000`, `320000`, `450000`. Nếu tổng hợp theo loại hàng, nó cần biết từng document được gán `category` nào. Doc values hỗ trợ kiểu truy cập đó.

### 2.2. Các kiểu doc values trong Lucene

Lucene có nhiều biểu diễn doc values, tùy field và cách tổ chức dữ liệu:

| Nhóm khái niệm | Ví dụ | Phục vụ |
|---|---|---|
| Numeric doc values | `long`, `double`, số và biểu diễn liên quan đến ngày | Sort/tính toán/aggregation số |
| Sorted doc values | Giá trị đơn như một số trường `keyword` | Truy cập giá trị đã sắp thứ tự để nhóm/sort |
| Sorted-set doc values | Field có nhiều giá trị như `tags: ["java", "search"]` | Xử lý tập giá trị theo document |
| Sorted-numeric doc values | Field số nhiều giá trị | Xử lý số nhiều giá trị theo document |

Đây là cách phân loại khái niệm dựa trên Lucene; bạn thường cấu hình **field type** và `doc_values` trong Elasticsearch, thay vì trực tiếp chọn lớp Lucene `SortedDocValues` hay `SortedSetDocValues`.

Doc values được tối ưu cho kiểu truy cập đặc trưng nhưng không có nghĩa dữ liệu luôn nằm sẵn trong RAM. Cấu trúc được lưu trên đĩa, có thể hưởng lợi từ filesystem cache; các thao tác aggregation vẫn có thể cần thêm heap, bộ đệm và cấu trúc như global ordinals tùy cách triển khai.

### 2.3. Field nào có doc values theo mặc định?

Trong các mapping Elasticsearch phổ biến, các field như `keyword`, `long`, `integer`, `double`, `boolean`, `date` và một số kiểu có giá trị cấu trúc khác thường có **doc values được bật mặc định**. Field `text` cho tìm kiếm toàn văn **không** có doc values theo cơ chế đó.

| Field trong mapping | Hành vi thường gặp | Cách dùng phù hợp |
|---|---|---|
| `title: text` | Có phân tích thành term, không có doc values kiểu thông thường | `match`, `match_phrase`, relevance |
| `title.keyword: keyword` | Có term phục vụ khớp chính xác và doc values | Sort/group theo tiêu đề nguyên chuỗi |
| `category: keyword` | Có term và doc values | `term` filter, `terms` aggregation |
| `price_vnd: long` | Có khả năng truy vấn số và doc values | Range query, sort, min/max/avg |
| `created_at: date` | Có cấu trúc cho truy vấn ngày và doc values | Lọc khoảng ngày, sort, date histogram |
| `in_stock: boolean` | Có thể lọc và dùng giá trị có cấu trúc | `term` filter, thống kê |

**Không mặc định sort/aggregate trực tiếp trên `text`**. Elasticsearch thường không cho phép thao tác cần fielddata trên `text` khi `fielddata` đang tắt; bật fielddata có thể dùng nhiều heap và cần cân nhắc kỹ. Cách phổ biến hơn là khai báo **multi-field**:

```json
{
  "title": {
    "type": "text",
    "fields": {
      "keyword": {
        "type": "keyword"
      }
    }
  }
}
```

Như vậy `title` phục vụ tìm kiếm toàn văn, còn `title.keyword` phục vụ sort hoặc aggregation. Cần lưu ý `keyword` có thể có giới hạn giá trị được lập chỉ mục do cấu hình như `ignore_above`; các trường hợp chuỗi dài cần kiểm tra mapping và dữ liệu thực tế.

### 2.4. `doc_values` và `index` là hai thiết lập khác nhau

Một số kiểu field hỗ trợ tắt doc values bằng `"doc_values": false`. Điều này có thể giảm dung lượng lưu trữ nếu field chỉ dùng để tìm kiếm mà không cần sort, aggregation hay truy cập theo cột.

Ví dụ cấu hình khái niệm cho field `lookup_code`:

```json
{
  "lookup_code": {
    "type": "keyword",
    "index": true,
    "doc_values": false
  }
}
```

- `index: true` cho phép lập chỉ mục phục vụ truy vấn theo giá trị `lookup_code`.
- `doc_values: false` bỏ cấu trúc theo cột cho field này, nên nhiều thao tác sort/aggregation hoặc truy xuất trực tiếp qua doc values sẽ không còn được hỗ trợ.
- Nếu ứng dụng sau đó cần sắp xếp theo field này, cần thiết kế lại mapping và có thể phải tạo index mới/reindex dữ liệu.

Ngược lại, một số field như `keyword` hoặc số có thể dùng `index: false` nhưng vẫn có doc values; một số loại truy vấn trên những field đó vẫn được hỗ trợ theo cách chậm hơn. **Không nên coi doc values là vật thay thế hiệu quả cho inverted index hoặc point index trong mọi truy vấn.**

Các tham số cụ thể phụ thuộc kiểu field và phiên bản. Không phải kiểu field nào cũng cho phép kết hợp `index` và `doc_values` tùy ý.

## 3. Stored fields: lưu riêng giá trị field để lấy lại khi fetch

### 3.1. `store: true` có nghĩa gì?

Trong mapping, có thể yêu cầu Elasticsearch lưu một field thành **stored field** riêng biệt bằng tham số `store: true` nếu loại field hỗ trợ:

```json
{
  "title": {
    "type": "text",
    "store": true
  }
}
```

Khi fetch document, client có thể yêu cầu trường đã lưu bằng tham số `stored_fields`. Stored fields phục vụ lấy lại giá trị; chúng **không tự tạo thêm khả năng tìm kiếm**, không làm `text` tự có doc values và không biến field thành khóa phù hợp để sort/aggregation.

Trong Lucene, stored fields được tổ chức cho việc truy xuất theo document và được nén/đóng gói theo cơ chế lưu trữ của Lucene. Chúng khác với doc values được tối ưu cho kiểu truy cập theo cột.

### 3.2. Vì sao stored fields khác `_source`?

Hầu hết document Elasticsearch được giữ trong `_source` theo mặc định. Nếu `title` đã có trong `_source`, đặt `store: true` thường sẽ **lưu thêm một bản giá trị của field** trong stored fields. Lợi ích cần được cân nhắc với chi phí lưu trữ bổ sung.

Đặt `store: false` (giá trị mặc định của nhiều field thông thường) **không làm field biến mất khỏi `_source`**, và cũng không đồng nghĩa field không được lập chỉ mục hoặc không có doc values.

| Mapping của `title` | `match` tìm trong title? | Lấy từ `_source.title`? | Lấy qua `stored_fields: ["title"]`? |
|---|---|---|---|
| `text` mặc định, `_source` bật | Có | Có | Thông thường không, vì field chưa được lưu riêng |
| `text` với `store: true`, `_source` bật | Có | Có | Có |
| `text` với `store: true`, `_source` bị tắt | Có | Không lấy được `_source` gốc | Có |
| `text` với `index: false`, `store: true` | Không được tìm qua chỉ mục của chính field | Có nếu `_source` bật | Có |

Bảng trình bày các thuộc tính cơ bản; hành vi tìm kiếm qua runtime fields, `copy_to` hoặc các cấu hình đặc thù không được xét trong ví dụ giản lược.

### 3.3. Khi nào cân nhắc `store: true`?

Một tình huống có thể hữu ích là khi ứng dụng thường xuyên chỉ cần trả về một vài field tương đối nhỏ, trong khi `_source` của document rất lớn và việc fetch toàn bộ payload nguồn tốn kém. Stored fields có thể cho phép lấy trường cụ thể từ bộ lưu riêng.

Tuy nhiên, **không có bảo đảm mọi truy vấn dùng stored fields sẽ nhanh hơn đọc `_source`**: độ trễ còn phụ thuộc lượng dữ liệu, nén, cache, số hit và cách truy xuất. Bạn cần benchmark theo khối lượng thật trước khi thêm nhiều `store: true` vào mapping.

Với trường hợp thông thường, giữ `_source` và sử dụng source filtering khi trả kết quả thường đơn giản hơn và ít làm tăng dung lượng chỉ mục hơn.

### 3.4. Lưu ý về field nhiều giá trị

Nếu field có nhiều giá trị, cách biểu diễn và thứ tự của dữ liệu trả về từ stored fields có thể khác với JSON nguồn. Đặc biệt, các API field retrieval có thể chuẩn hóa kết quả thành mảng hoặc không bảo đảm thứ tự các giá trị theo đúng cấu trúc JSON ban đầu.

Khi ứng dụng cần tái tạo chính xác một document nghiệp vụ có cấu trúc object/mảng phức tạp, **`_source` thường là nguồn phù hợp hơn** so với việc ghép các stored fields đơn lẻ.

## 4. `_source`: nội dung document dùng để lấy lại và cập nhật

### 4.1. `_source` là gì?

Thông thường, khi một document được gửi tới Elasticsearch, phần JSON nguồn được giữ trong metadata **`_source`** để ứng dụng có thể lấy lại nội dung đã ghi. Ví dụ:

```http
GET /products/_doc/p01
```

Một phản hồi điển hình có `_index`, `_id`, `found` và `_source` chứa các field nghiệp vụ. `_id` là metadata của Elasticsearch; nó **không tự trở thành field của `_source`** trừ khi client đã chủ động gửi một field trùng tên.

Elasticsearch không sử dụng việc quét `_source` của tất cả document làm cơ chế chính để thực thi `match` query. Tìm kiếm sử dụng các cấu trúc chỉ mục đã được tạo từ field; `_source` thường tham gia **pha fetch**, khi phải trả nội dung document cho client.

### 4.2. Lưu nguồn không đồng nghĩa lập chỉ mục mọi nội dung

Giả sử mapping có:

```json
{
  "internal_note": {
    "type": "text",
    "index": false
  }
}
```

Với `_source` bật, `internal_note` vẫn có thể xuất hiện trong document trả về, dù chính field đó không có cấu trúc inverted index để tìm kiếm trực tiếp. Điều này cho thấy **khả năng fetch** và **khả năng search** là hai thuộc tính khác nhau.

Ngoài ra, `_source` có thể chứa các field mà ứng dụng gửi vào; mapping, dynamic mapping và các quy tắc xử lý có thể thay đổi cách một field được lập chỉ mục hoặc có thể truy vấn.

### 4.3. `_source` dùng cho những tác vụ nào?

| Tác vụ | Vai trò của `_source` |
|---|---|
| `GET /index/_doc/id` | Trả lại nội dung document |
| `_search` | Fetch JSON của các hit khi được yêu cầu |
| Update một phần qua `_update` | Thông thường cần đọc nội dung nguồn để áp dụng thay đổi và lập chỉ mục lại document |
| `_update_by_query` | Cần nội dung có thể tái lập để thay đổi những document khớp truy vấn |
| `_reindex` | Đọc document nguồn để tạo index đích với mapping mới |
| Kiểm thử, gỡ lỗi, hiển thị | Đối chiếu dữ liệu thực gửi vào với kết quả tìm kiếm |
| Các quy trình xây dựng lại dữ liệu | Dùng document nguồn để tái lập các cấu trúc lập chỉ mục theo mapping khác |

Trong mô hình lưu trữ nguồn thông thường, Elasticsearch giữ nội dung nguồn để thực hiện các thao tác trên. Một số phiên bản/chế độ **synthetic `_source`** có thể dựng lại `_source` từ những giá trị được lưu hoặc lập chỉ mục, với giới hạn về field, cách biểu diễn, tính năng hoặc license. Vì vậy không nên khẳng định mọi cấu hình Elasticsearch đều lưu một bản JSON nguyên văn theo cùng một cách.

### 4.4. Source filtering: giảm nội dung trả về

Khi search, bạn có thể chỉ yêu cầu một số field:

```http
GET /products/_search
{
  "_source": {
    "includes": ["sku", "title", "price_vnd"],
    "excludes": ["description"]
  },
  "query": {
    "match_all": {}
  }
}
```

Bạn cũng có thể yêu cầu:

```http
GET /products/_search
{
  "_source": false,
  "query": {
    "match_all": {}
  }
}
```

`_source: false` **ở cấp request** chỉ bảo Elasticsearch không trả `_source` trong phản hồi đó; nó không xóa nội dung nguồn đã lưu của index. Source filtering giảm kích thước JSON gửi về client, nhưng với nguồn được lưu nén theo document, việc chọn vài trường không nhất thiết tránh mọi chi phí đọc và giải nén `_source` trong máy chủ.

**Không coi source filtering là kiểm soát bảo mật dữ liệu.** Nếu người dùng có quyền chạy những request khác để lấy document, họ có thể yêu cầu các field bị ẩn ở request hiện tại. Muốn giới hạn ai được đọc field nhạy cảm, phải áp dụng phân quyền dữ liệu thích hợp, ví dụ field-level security khi môi trường và license hỗ trợ, hoặc thiết kế API chỉ trả dữ liệu cho phép.

### 4.5. Rủi ro khi tắt lưu `_source` trong mapping

Một mapping cổ điển có thể cấu hình:

```json
{
  "_source": {
    "enabled": false
  }
}
```

**Không nên sử dụng cấu hình này mặc định cho index nghiệp vụ.** Nó có thể làm mất khả năng sử dụng bình thường của nhiều chức năng cần document nguồn, chẳng hạn update, update-by-query và reindex từ index đó, đồng thời ảnh hưởng khả năng debug và một số tính năng khác.

Không thể suy luận rằng các field trong inverted index hoặc doc values cho phép dựng lại **đúng nguyên cấu trúc JSON gốc**: analyzer có thể thay đổi token; doc values có thể chuẩn hóa giá trị, bỏ một số chi tiết định dạng và không lưu cấu trúc object đầy đủ.

Tắt `_source` lúc tạo index là quyết định cần cân nhắc trước khi đưa dữ liệu vào. Việc bật lại một flag sau này không tự khôi phục các JSON gốc đã không được giữ.

> **Phân biệt quan trọng:** `_source: false` trong request `_search` có nghĩa không trả nguồn lần đó; `"_source": {"enabled": false}` trong mapping có nghĩa không lưu nguồn theo cơ chế thông thường. Hậu quả của hai cấu hình hoàn toàn khác nhau.

## 5. So sánh theo tình huống truy vấn

Một document có field:

```json
{
  "title": "Học Elasticsearch",
  "category": "search",
  "price_vnd": 350000
}
```

Các thao tác khác nhau thường dùng các cấu trúc khác nhau:

| Tác vụ | Ví dụ API/Query DSL | Cấu trúc chính liên quan |
|---|---|---|
| Tìm văn bản “Elasticsearch” | `match` trên `title` | Inverted index, postings, statistics và các thành phần relevance |
| Tìm category chính xác | `term` trên `category` | Term index / cấu trúc tìm kiếm của `keyword` |
| Sort từ giá thấp đến cao | `sort` trên `price_vnd` | Doc values |
| Tính giá trung bình | `avg` aggregation trên `price_vnd` | Doc values |
| Đếm theo category | `terms` aggregation trên `category` | Doc values và cơ chế bucket/ordinals |
| Trả toàn bộ chi tiết sản phẩm | Fetch `_source` | Nội dung nguồn |
| Chỉ lấy title được lưu riêng | `stored_fields` chứa `title` | Stored fields, yêu cầu `store: true` |
| Lấy giá đã được lập chỉ mục | `docvalue_fields` chứa `price_vnd` | Doc values |

Tối ưu tổng thể dựa trên **luồng truy vấn thực tế**: cùng một request có thể tìm trên inverted index, tính aggregation bằng doc values rồi fetch `_source` cho top hits. Nếu chậm ở pha fetch, thay analyzer của `title` không nhất thiết giải quyết được; nếu chậm ở aggregation cardinality cao, thu hẹp `_source` cũng không trực tiếp sửa phần tính toán đó.

## 6. Thực hành trên một index riêng

Các ví dụ dùng cú pháp **Kibana Dev Tools Console**. Với cURL hoặc HTTP client, cần gửi đến đúng Elasticsearch endpoint và cấu hình TLS/xác thực theo cluster. Bài lab giả định bạn có quyền tạo index, lập chỉ mục và tìm kiếm.

Tên index mẫu là **`es-lab-storage-006`**. Kiểm tra trước khi tạo:

```http
HEAD /es-lab-storage-006
```

Nếu index đã tồn tại, đổi sang tên riêng và thay nhất quán trong toàn bộ các request. Không xóa hoặc ghi đè index đang được người khác sử dụng.

### Bước 1 — Tạo mapping gồm các cách lưu khác nhau

```http
PUT /es-lab-storage-006
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "title": {
        "type": "text",
        "store": true,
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
      "price_vnd": {
        "type": "long"
      },
      "in_stock": {
        "type": "boolean"
      },
      "created_at": {
        "type": "date"
      },
      "lookup_code": {
        "type": "keyword",
        "index": true,
        "doc_values": false
      }
    }
  }
}
```

Những lựa chọn có chủ đích:

- `title` là `text` để tìm kiếm toàn văn và `store: true` để thử truy xuất stored field.
- `title.keyword` là multi-field kiểu `keyword`, phù hợp với sort/aggregation trên tiêu đề.
- `category`, `price_vnd`, `in_stock` và `created_at` có doc values theo mặc định của các kiểu field phổ biến này.
- `description` là `text` thông thường, không đặt `store: true`; vẫn được giữ trong `_source` mặc định.
- `lookup_code` có `index: true` nhưng `doc_values: false` để chứng minh truy vấn exact term và retrieval qua doc values là hai việc độc lập.

Cấu hình `number_of_replicas: 0` phù hợp cho lab chạy một node; production cần thiết kế replica và phân bổ node theo yêu cầu chịu lỗi. Số primary được chọn lúc tạo index, không phải tham số có thể tăng/giảm trực tiếp bằng update settings thông thường.

### Bước 2 — Thêm ba document

```http
PUT /es-lab-storage-006/_doc/p01?refresh=wait_for
{
  "sku": "ES-101",
  "title": "Thực hành Elasticsearch với Java",
  "description": "Giới thiệu lập chỉ mục, tìm kiếm toàn văn và phân tích sản phẩm.",
  "category": "search",
  "price_vnd": 320000,
  "in_stock": true,
  "created_at": "2026-09-10",
  "lookup_code": "L001"
}

PUT /es-lab-storage-006/_doc/p02?refresh=wait_for
{
  "sku": "DB-102",
  "title": "Cơ sở dữ liệu quan hệ",
  "description": "Hướng dẫn SQL, giao dịch và truy vấn quan hệ.",
  "category": "database",
  "price_vnd": 180000,
  "in_stock": false,
  "created_at": "2026-09-11",
  "lookup_code": "L002"
}

PUT /es-lab-storage-006/_doc/p03?refresh=wait_for
{
  "sku": "ES-103",
  "title": "Elasticsearch nâng cao",
  "description": "Phân tích dữ liệu bằng aggregation và Query DSL.",
  "category": "search",
  "price_vnd": 450000,
  "in_stock": true,
  "created_at": "2026-09-12",
  "lookup_code": "L003"
}
```

Sử dụng `refresh=wait_for` trong lab để các request search tiếp theo có thể thấy thay đổi sau khi refresh; không mặc định áp dụng cho mọi request ghi khi tối ưu hệ thống thực. Với ba ID khác nhau trong một index mới, bạn có ba document logic. Nếu chạy lại từng lệnh `PUT` với cùng ID, giá trị document được lập chỉ mục lại, không sinh thêm bản ghi có cùng ID.

Xác minh:

```http
GET /es-lab-storage-006/_count
GET /es-lab-storage-006/_mapping
```

Kỳ vọng `count: 3`; mapping phải có `title.store: true` và `lookup_code.doc_values: false`. Phản hồi mapping có thể bỏ bớt các giá trị mặc định, nên không cần tìm mọi field `doc_values: true` trong JSON trả về.

### Bước 3 — Lấy document nguồn qua `_source`

```http
GET /es-lab-storage-006/_doc/p01
```

Quan sát `_source.title`, `_source.description`, `_source.price_vnd` và `_source.lookup_code`. Dù `lookup_code` đã tắt doc values và `description` không có `store: true`, **hai trường đó vẫn nằm trong `_source`**.

Chỉ yêu cầu một số trường trong search:

```http
GET /es-lab-storage-006/_search
{
  "size": 3,
  "_source": ["sku", "title", "price_vnd"],
  "query": {
    "match_all": {}
  },
  "sort": [
    { "price_vnd": "asc" }
  ]
}
```

Kỳ vọng có ba hit theo thứ tự giá tăng dần: `p02` (180000), `p01` (320000), `p03` (450000). Mỗi hit chỉ cần trả các trường nguồn đã chọn; nội dung nguồn còn lại vẫn được lưu trong index.

### Bước 4 — Trả riêng stored field

```http
GET /es-lab-storage-006/_search
{
  "size": 3,
  "_source": false,
  "stored_fields": ["title"],
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Kết quả dự kiến có một hit với `fields.title` chứa giá trị tiêu đề của `p01`, do `title` được khai báo `store: true`. Vì request đặt `_source: false`, hit không trả JSON `_source`.

Thử yêu cầu `description` — một field không có `store: true`:

```http
GET /es-lab-storage-006/_search
{
  "size": 3,
  "_source": false,
  "stored_fields": ["description"],
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Trong mapping này, `description` không được lưu riêng nên `stored_fields` không trả giá trị của field đó. Tuy vậy, `description` vẫn có trong `_source` khi bạn dùng `GET /.../_doc/p01`. Thao tác này chứng minh `stored_fields` **không phải tên gọi khác của `_source`**.

### Bước 5 — Đọc giá trị qua doc values

```http
GET /es-lab-storage-006/_search
{
  "size": 3,
  "_source": false,
  "docvalue_fields": [
    "sku",
    "category",
    "price_vnd",
    "in_stock",
    {
      "field": "created_at",
      "format": "yyyy-MM-dd"
    },
    "title.keyword"
  ],
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Phản hồi mong đợi có `fields` với giá trị `sku`, `category`, `price_vnd`, `in_stock`, `created_at` và `title.keyword` của `p01`. Các giá trị field retrieval thường được biểu diễn thành **mảng**, kể cả khi document chỉ có một giá trị.

Điều cần quan sát:

- Bạn đọc được giá bằng `docvalue_fields: ["price_vnd"]`.
- `title.keyword` có doc values theo mapping và cách lưu của `keyword`; `title` kiểu `text` không có doc values thông thường.
- Việc lấy `created_at` với `format` có thể làm biểu diễn ngày trong kết quả khác định dạng lưu nội bộ.
- Không đưa `lookup_code` vào `docvalue_fields` vì mapping đã tắt doc values cho field này.

Khi một field bị tắt doc values hoặc không hỗ trợ retrieval theo dạng yêu cầu, hãy xem phản hồi và hành vi thực tế của API; đừng giả định hệ thống sẽ tự đọc từ `_source` thay thế trong `docvalue_fields`.

### Bước 6 — Sort và aggregation sử dụng doc values

Sắp xếp theo `price_vnd`:

```http
GET /es-lab-storage-006/_search
{
  "size": 3,
  "_source": ["sku", "price_vnd"],
  "query": {
    "match_all": {}
  },
  "sort": [
    { "price_vnd": { "order": "desc" } }
  ]
}
```

Thứ tự dự kiến: `p03` (450000), `p01` (320000), `p02` (180000).

Aggregation theo category và tính giá trung bình:

```http
GET /es-lab-storage-006/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    },
    "average_price": {
      "avg": {
        "field": "price_vnd"
      }
    }
  }
}
```

Kỳ vọng:

- `by_category` có bucket `search: 2` và `database: 1`.
- `average_price.value` bằng \((320000 + 180000 + 450000)/3 = 316666.666\ldots\) VND. Giá trị hiển thị là số thực; không yêu cầu chuỗi JSON khớp một cách biểu diễn thập phân cố định.

Cần nhớ rằng aggregation dựa trên những document khớp query và giá trị field được lập chỉ mục, không nhân đôi theo số replica shard.

### Bước 7 — Đối chiếu `term` query với doc values đã tắt

```http
GET /es-lab-storage-006/_search
{
  "_source": ["sku", "lookup_code"],
  "query": {
    "term": {
      "lookup_code": "L001"
    }
  }
}
```

Dù `lookup_code.doc_values` đã tắt, document `p01` vẫn là kết quả phù hợp vì `lookup_code.index` được bật. Nếu cần sort/aggregation theo `lookup_code`, thiết kế hiện tại không phù hợp; thử nghiệm này là minh chứng rằng **tìm theo term** và **đọc/sắp xếp theo doc values** là hai khả năng khác nhau.

### Bước 8 — Dùng `fields` API mà không nhầm với `docvalue_fields`

Elasticsearch còn có tùy chọn `fields`:

```http
GET /es-lab-storage-006/_search
{
  "size": 1,
  "_source": false,
  "fields": ["title", "sku", "price_vnd"],
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Đây là API cấp cao để yêu cầu các field theo mapping, có thể sử dụng doc values và những nguồn dữ liệu khác tùy field và cấu hình, bao gồm việc tìm dữ liệu từ `_source` khi phù hợp. **Sự xuất hiện của một giá trị trong `fields` không chứng minh field đó được lưu bằng doc values hoặc `store: true`**.

Để quan sát đúng một cấu trúc trong bài lab, hãy dùng `docvalue_fields` cho doc values và `stored_fields` cho những field có `store: true`, rồi so sánh với `_source`.

## 7. Những đánh đổi về hiệu năng và dung lượng

### 7.1. Bật doc values trên field cần sort/aggregation

**Hợp lý:** `price_vnd`, `created_at` và `category` thường được sort/aggregation; doc values mặc định giúp những trường đó thực hiện các thao tác này.

**Cần cân nhắc:** nếu field `lookup_code` chỉ được dùng để `term` filter mà hoàn toàn không sort, aggregation hoặc truy cập theo cột, có thể cân nhắc `doc_values: false` nếu kiểu field cho phép. Mức tiết kiệm thực tế phải được đo; bỏ doc values làm giảm khả năng mở rộng use case trong tương lai.

Nếu cần sort theo `title`, ưu tiên `title.keyword` hoặc field kiểu `keyword` thích hợp, tránh vội bật `fielddata` trên `text` chỉ để vượt lỗi.

### 7.2. Stored fields không phải tối ưu “miễn phí”

Thêm `store: true` lên hàng trăm field có thể làm tăng kích thước index vì dữ liệu bị lưu riêng bên cạnh `_source`. Khi tìm kiếm trả ít hit, chi phí lấy `_source` có thể đã chấp nhận được. Chỉ nên bổ sung stored fields khi có đặc điểm đọc dữ liệu rõ ràng và benchmark cho thấy lợi ích.

### 7.3. Giữ `_source` cho khả năng vận hành

Elasticsearch thường giữ `_source` để hỗ trợ cập nhật, reindex và kiểm tra dữ liệu. Trong hệ thống thật, đổi mapping/analyzer của field `text` có thể đòi hỏi **reindex**; nếu đã vô hiệu hóa `_source` mà không có nguồn dữ liệu khác, việc xây lại index sẽ trở nên khó khăn.

Nếu document có nội dung lớn, trước tiên hãy cân nhắc tách các field lớn không cần thiết, trả về các field tối thiểu ở API ứng dụng, điều chỉnh cách tải dữ liệu hoặc sử dụng tính năng được phiên bản hỗ trợ. Không nên tắt `_source` chỉ vì thấy payload của request lớn.

### 7.4. Đọc dữ liệu qua nhiều shard vẫn tuân theo cơ chế này

Mỗi shard copy là một Lucene index có segment, cấu trúc chỉ mục, doc values và stored fields của nó. Khi một search tìm trên nhiều primary shard group, Elasticsearch thực hiện truy vấn trên shard copy phù hợp rồi tổng hợp kết quả:

```mermaid
sequenceDiagram
    participant App as Java / REST client
    participant ES as Elasticsearch
    participant L as Lucene trong shard copy
    App->>ES: _search + sort + _source
    ES->>L: Thực thi query theo field
    L-->>ES: Matching doc IDs / scores
    ES->>L: Đọc doc values để sort/aggs
    L-->>ES: Giá trị field cần tính
    ES->>L: Fetch _source / stored fields
    L-->>ES: Dữ liệu các hit cần trả
    ES-->>App: Hits, fields và aggregations
```

Sơ đồ là mô hình ý tưởng: thứ tự và mức độ chạy song song các pha thực tế phụ thuộc query, cách điều phối trên shard, tối ưu của Lucene/Elasticsearch và tính năng sử dụng.

### 7.5. Đọc cấu trúc nào khi theo dõi performance?

| Hiện tượng | Cần xem xét |
|---|---|
| Sort nhiều hit chậm | Field được sort, doc values, số hit, số shard, bộ nhớ/tài nguyên |
| `terms` aggregation nặng trên field có rất nhiều giá trị khác nhau | Cardinality, bucket count, global ordinals, memory và shard distribution |
| Fetch top hits chậm dù phần query nhanh | Số hit trả về, kích thước `_source`, giải nén, mạng, stored fields và source filtering |
| `match` search chậm | Analyzer, cấu trúc query, inverted index, relevance, số shard, cache và truy vấn phân tán |
| Lỗi sort trên field `text` | Mapping, multi-field `keyword`, fielddata và loại dữ liệu |
| Cần thay analyzer hoặc cấu trúc field | Khả năng reindex từ `_source` và thiết kế index mới |

Không có một cờ mapping nào giải quyết mọi nhóm vấn đề. Khi cần đo sâu, có thể dùng profile API, search slow log, thống kê node/shard, tài nguyên hệ thống và benchmark trên truy vấn đại diện.

## 8. Những nhầm lẫn thường gặp

| Nhận định | Cách hiểu chính xác |
|---|---|
| “Elasticsearch chỉ lưu một bản JSON và search bằng cách quét JSON.” | Tìm kiếm chủ yếu dựa trên cấu trúc lập chỉ mục; `_source` được dùng nhiều ở bước trả nội dung. |
| “Inverted index và doc values là một.” | Inverted index định vị document theo term; doc values phục vụ truy cập giá trị field theo document. |
| “`store: false` làm field không thể lấy lại.” | Field vẫn có thể xuất hiện trong `_source` nếu nguồn được giữ. |
| “`store: true` làm query `match` nhanh hơn.” | Stored fields phục vụ fetch, không phải cấu trúc tìm kiếm chính. |
| “`doc_values: false` có nghĩa field không tìm được bằng `term`.” | Có thể vẫn tìm được nếu field được lập chỉ mục bằng `index: true` và kiểu field hỗ trợ. |
| “`text` có doc values mặc định giống `keyword`.” | `text` thường không có doc values; dùng multi-field `keyword` cho sort/aggregation. |
| “`_source: false` trong query đã tắt lưu nguồn của index.” | Chỉ ngừng trả `_source` trong phản hồi query đó. |
| “Mọi dữ liệu trong `docvalue_fields` giống hệt JSON gốc.” | Giá trị có thể được chuẩn hóa và biểu diễn theo định dạng field, thường dưới dạng mảng. |
| “Tắt `_source` luôn tiết kiệm chi phí mà không ảnh hưởng gì.” | Có thể làm hỏng update, reindex và các workflow cần document nguồn; phải cân nhắc nghiêm túc. |
| “`fields` và `docvalue_fields` luôn tương đương.” | `fields` là API field retrieval cấp cao; giá trị trả về có thể đến từ nhiều nguồn tùy field/mapping. |
| “Replica nhân đôi số document nghiệp vụ trong aggregation.” | Search/aggregation chạy trên một copy phù hợp của mỗi shard group, không cộng trùng các replica. |

## 9. Câu hỏi tự kiểm tra

1. Hãy giải thích sự khác nhau giữa hướng truy cập `term → document` và `document → field value`. Cấu trúc Lucene nào thường phù hợp với mỗi hướng?
2. Vì sao `title: text` có thể dùng `match` nhưng thường không nên dùng trực tiếp cho `terms` aggregation?
3. Trong lab, `description` không có `store: true`. Vì sao `GET /es-lab-storage-006/_doc/p01` vẫn lấy được `description`?
4. Bật `store: true` cho `title` có khiến `title` tự có doc values hoặc trở thành field `keyword` không?
5. Field `lookup_code` được cấu hình `index: true, doc_values: false`. Liệu `term` query có thể tìm `L001`? Sort theo field này có phù hợp không?
6. Với ba giá `320000`, `180000`, `450000`, thứ tự sort giảm dần và giá trung bình là bao nhiêu?
7. Nếu request `_search` đặt `_source: false`, dữ liệu nguồn của index có bị xóa không? Điều gì khác khi mapping đặt `"_source": {"enabled": false}`?
8. Vì sao source filtering không đủ làm biện pháp phân quyền che giấu field nhạy cảm?
9. `docvalue_fields` trả `created_at` theo format yêu cầu có nhất thiết giữ nguyên định dạng chuỗi JSON lúc index không?
10. Khi cần thay analyzer của field đã có nhiều document, việc còn `_source` giúp gì?
11. Một query có `match`, `sort` theo giá và trả `_source` có thể đi qua những cấu trúc nào?
12. Vì sao không nên bật `store: true` cho mọi field mà không đo hiệu năng và kích thước index?

**Đáp án định hướng:**

1. Inverted index phục vụ tìm document từ term; doc values phục vụ truy cập giá trị theo document.
2. `text` được phân tích thành token và không có doc values thông thường; dùng `title.keyword` hoặc field `keyword` phù hợp.
3. `description` vẫn có trong `_source`.
4. Không; `store`, `index`, kiểu field và `doc_values` là các thuộc tính với mục tiêu khác nhau.
5. Có thể tìm bằng `term` nhờ inverted index; mapping đó không phù hợp để sort/aggregation cần doc values.
6. Giảm dần: `p03`, `p01`, `p02`; trung bình khoảng `316666,67` VND.
7. Không; đó là lựa chọn trả kết quả. Tắt `_source` ở mapping ảnh hưởng việc lưu document nguồn.
8. Vì người dùng có quyền có thể yêu cầu tài nguyên/field bằng truy vấn khác; cần cơ chế phân quyền.
9. Không; API có thể biểu diễn ngày theo format/normalization.
10. Có dữ liệu gốc để lập chỉ mục lại vào index với mapping/analyzer mới.
11. Inverted index hoặc cấu trúc query thích hợp, doc values để sort, `_source`/stored fields để fetch.
12. Nó có chi phí lưu riêng và không bảo đảm nhanh hơn.

## 10. Ghi nhớ để áp dụng

**Inverted index giúp trả lời “document nào khớp?”, doc values giúp trả lời “giá trị field của document là gì khi sắp xếp hoặc thống kê?”, stored fields giúp lấy một số field đã lưu riêng, còn `_source` giúp lấy lại nội dung document nguồn.**

Bốn cơ chế này giải thích vì sao mapping của cùng một document thường kết hợp `text` cho full-text search, `keyword` cho exact match và aggregation, field số/ngày có doc values, và `_source` được giữ mặc định cho ứng dụng. Khi học các phần **Query DSL, relevance scoring, aggregation, vector search, tối ưu truy vấn, bảo mật, sao lưu và Java/Spring Data Elasticsearch**, hãy xác định trước **mình đang truy vấn cấu trúc lập chỉ mục nào, đang tính trên doc values nào và đang trả lại dữ liệu qua cơ chế fetch nào**.

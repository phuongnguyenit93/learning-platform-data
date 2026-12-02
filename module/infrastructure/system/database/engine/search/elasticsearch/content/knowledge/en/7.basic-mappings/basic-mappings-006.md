# Kiểu boolean, IP, binary và các trường chuyên biệt

Khi đưa document JSON vào Elasticsearch, **mapping** xác định mỗi trường sẽ được phân tích, lập chỉ mục, lưu trữ và truy vấn như thế nào. Việc chọn đúng kiểu dữ liệu tác động trực tiếp đến độ chính xác của Query DSL, chi phí lưu trữ, tốc độ tìm kiếm, khả năng aggregation và cả chất lượng relevance scoring. Không phải dữ liệu nào trông giống chuỗi JSON cũng nên được mapping thành `text` hoặc `keyword`.

Bài học thuộc chương **Mapping cơ bản** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Trọng tâm là ba kiểu **`boolean`**, **`ip`**, **`binary`**, sau đó mở rộng sang những kiểu chuyên biệt cho log, dữ liệu linh hoạt, phiên bản phần mềm, gợi ý tìm kiếm, vị trí, xếp hạng và vector. Các ví dụ thực hành dùng REST API để có thể áp dụng lại bằng Elasticsearch Java API Client hoặc Spring Data Elasticsearch.

## 1. Chọn kiểu trường từ nhu cầu truy vấn

Một giá trị JSON có thể được biểu diễn bằng nhiều kiểu mapping, nhưng mục đích sử dụng sẽ khác nhau:

| Giá trị dữ liệu | Kiểu phù hợp | Điều kiện và khả năng cần thiết |
| --- | --- | --- |
| `true`/`false`: bị chặn, còn hàng | `boolean` | Filter chính xác, đếm theo trạng thái |
| `192.0.2.10`, `2001:db8::7` | `ip` | So khớp IPv4/IPv6, tìm theo mạng CIDR |
| Dãy byte chữ ký, payload mẫu | `binary` | Giữ dữ liệu dạng Base64, không cần tìm kiếm toàn văn |
| `"production"` giống nhau trong cả index | `constant_keyword` | Giá trị chung cố định cho mọi document |
| Chuỗi log dài, cấu trúc khó đoán | `wildcard` | Tìm pattern ký tự trong dữ liệu máy sinh |
| Map JSON có nhiều key thay đổi | `flattened` | Tránh tăng số field mapping quá mức |
| Phiên bản `"2.10.0"` | `version` | So sánh theo thứ tự phiên bản thay vì thứ tự chuỗi |
| Số điểm tín hiệu ranking | `rank_feature` | Tác động vào `_score` với truy vấn chuyên dụng |
| Tọa độ vĩ độ/kinh độ | `geo_point` | Lọc khoảng cách, truy vấn vị trí |
| Embedding của văn bản | `dense_vector` | Tìm kiếm tương đồng vector |

**Nguyên tắc:** xác định trước các thao tác cần hỗ trợ: `term`, `range`, lọc CIDR, `match`, sort, aggregation, truy vấn vector hoặc chỉ đọc lại `_source`. Một kiểu dùng tốt để lưu dữ liệu chưa chắc phù hợp để lọc, tìm kiếm hay tính toán.

### 1.1. Ba thuộc tính thường gây nhầm lẫn

- **`index`**: có xây dựng cấu trúc phục vụ truy vấn hay không. Tắt `index` thường làm giảm khả năng/tốc độ tìm kiếm; một số kiểu hỗ trợ truy vấn chậm hơn nhờ `doc_values` dù `index: false`.
- **`doc_values`**: lưu dữ liệu theo cột để phục vụ sort, aggregation hoặc script khi kiểu trường hỗ trợ. Với nhiều kiểu có cấu trúc như `boolean` và `ip`, mặc định bật.
- **`store`**: lưu riêng giá trị trường để lấy lại qua `stored_fields`; khác với việc trường tồn tại trong **`_source`**, vốn thường được Elasticsearch giữ lại theo cấu hình mặc định.

Chọn mapping dựa trên thao tác thực tế thay vì bật/tắt các tùy chọn để tiết kiệm đĩa một cách tùy tiện. Khi đã lập chỉ mục dữ liệu, việc thay đổi kiểu của trường hiện hữu thường đòi hỏi tạo index mới và **reindex**.

## 2. Kiểu boolean: trạng thái đúng/sai

Kiểu **`boolean`** biểu diễn cờ có hai giá trị logic. Ví dụ `blocked`, `published`, `in_stock`, `is_active`.

~~~json
{
  "mappings": {
    "properties": {
      "blocked": {
        "type": "boolean"
      }
    }
  }
}
~~~

Document:

~~~json
{
  "blocked": true
}
~~~

Elasticsearch có quy tắc tiếp nhận một số dạng chuỗi cho trường boolean, nhưng **nên gửi boolean JSON `true`/`false` nhất quán** từ ứng dụng. Không lưu cùng trường dưới các giá trị tùy tiện như `"yes"`, `"no"` hoặc `"0"` rồi dựa vào ép kiểu ngầm định.

### 2.1. Truy vấn boolean

Để lọc các sự kiện bị chặn, dùng `term` trong ngữ cảnh `filter`:

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "blocked": true } }
      ]
    }
  }
}
~~~

Trường boolean cũng có thể dùng trong **terms aggregation** để đếm document theo trạng thái. Với filter, kết quả có hoặc không có document là quan trọng; giá trị `_score` không phải mục tiêu.

### 2.2. false khác missing và null

Ba trạng thái đầu vào thường bị đánh đồng:

| Dữ liệu nguồn | Ý nghĩa | Một `term` với `false` có khớp? |
| --- | --- | --- |
| `"blocked": false` | Có giá trị false tường minh | Có |
| `"blocked": null` | Giá trị null, mặc định được xử lý như không có giá trị lập chỉ mục | Không |
| Không có key `blocked` | Trường vắng mặt | Không |

Mặc định, `null` không phải giá trị false. Tùy kiểu trường, có thể thiết lập **`null_value`** để thay thế *explicit null* khi lập chỉ mục, nhưng **không tự bổ sung giá trị cho document hoàn toàn thiếu trường**. Khi nghiệp vụ cần phân biệt “chưa xác định” với false, nên lưu và truy vấn theo mô hình ba trạng thái rõ ràng thay vì ép mọi trường hợp về false.

Ví dụ, `exists` tìm document có giá trị được lập chỉ mục ở trường đó:

~~~json
{
  "query": {
    "exists": {
      "field": "blocked"
    }
  }
}
~~~

Trường `boolean` phù hợp cho filter hoặc aggregation theo trạng thái. Với mã trạng thái nhiều nhãn (`"pending"`, `"approved"`, `"rejected"`), dùng **`keyword`** hoặc một mô hình enum ở tầng ứng dụng thay vì cố gắng biểu diễn bằng boolean.

## 3. Kiểu ip: địa chỉ IPv4 và IPv6

Trường **`ip`** cho phép Elasticsearch hiểu giá trị là địa chỉ mạng IPv4 hoặc IPv6. Điều này hữu ích với log truy cập, log bảo mật, địa chỉ client, địa chỉ server hoặc dữ liệu phân tích mạng.

~~~json
{
  "mappings": {
    "properties": {
      "client_ip": {
        "type": "ip"
      }
    }
  }
}
~~~

Ví dụ giá trị hợp lệ:

~~~json
{
  "client_ip": "192.0.2.10"
}
~~~

hoặc:

~~~json
{
  "client_ip": "2001:db8::7"
}
~~~

Hai dải ví dụ `192.0.2.0/24` và `2001:db8::/32` được dành cho tài liệu, không phải địa chỉ thật của môi trường triển khai.

### 3.1. Term query với địa chỉ hoặc mạng CIDR

Tìm địa chỉ chính xác:

~~~json
{
  "query": {
    "term": {
      "client_ip": "192.0.2.10"
    }
  }
}
~~~

Tìm mọi IP thuộc mạng CIDR:

~~~json
{
  "query": {
    "term": {
      "client_ip": "192.0.2.0/24"
    }
  }
}
~~~

Điều kiện này khớp những document có `client_ip` nằm trong dải được biểu diễn bởi CIDR. Tương tự, truy vấn `"2001:db8::/32"` áp dụng cho IPv6. Đây là lợi thế quan trọng so với việc lưu IP chỉ dưới kiểu `text` và so khớp chuỗi.

### 3.2. ip và ip_range không giống nhau

- **`ip`** lưu **một địa chỉ** trên mỗi giá trị trường, ví dụ `"192.0.2.10"`.
- **`ip_range`** biểu diễn **một dải địa chỉ** (chẳng hạn một mạng được phép), để dùng với các phép truy vấn range phù hợp.

Nếu bài toán là “sự kiện đến từ máy nào”, `ip` thường phù hợp. Nếu document phải biểu diễn “quy tắc tường lửa áp dụng cho một mạng địa chỉ”, cân nhắc `ip_range`. Một trường `ip` được tìm bằng biểu thức CIDR **không biến giá trị lưu trữ của field đó thành một dải IP**.

### 3.3. Kiểm tra dữ liệu IP không hợp lệ

Elasticsearch có thể **từ chối document** nếu một giá trị `ip` sai định dạng. Với một số kiểu trường, tùy chọn `ignore_malformed: true` cho phép bỏ qua giá trị sai khi lập chỉ mục; điều này giúp pipeline tiếp tục nhưng có thể làm dữ liệu thiếu khả năng tìm kiếm mà người vận hành không nhận ra.

Nên chuẩn hóa và xác thực IP trước khi lập chỉ mục, theo dõi các trường bị bỏ qua và quyết định xử lý địa chỉ không hợp lệ ở tầng ingest pipeline hoặc ứng dụng. Cần phân biệt IPv4/IPv6, địa chỉ private/public và các chuỗi có thêm cổng như `"192.0.2.10:443"`: chuỗi IP kèm port không phải giá trị `ip` hợp lệ.

## 4. Kiểu binary: lưu byte dưới dạng Base64

JSON không có kiểu dữ liệu byte array nguyên thủy. Elasticsearch cung cấp kiểu **`binary`** để nhận một **chuỗi Base64** đại diện cho dữ liệu nhị phân.

~~~json
{
  "mappings": {
    "properties": {
      "payload_sample": {
        "type": "binary"
      }
    }
  }
}
~~~

Ví dụ giá trị `"T0s="` là Base64 của chuỗi byte mang nội dung ASCII `OK`:

~~~json
{
  "payload_sample": "T0s="
}
~~~

**Giới hạn quan trọng:**

- Trường `binary` **không searchable**; không thể dùng `match` hoặc `term` để tìm nội dung byte theo cách với `text`/`keyword`.
- Mặc định `store: false` và `doc_values: false`. `store: false` **không có nghĩa** giá trị bị xóa khỏi `_source`; với cấu hình `_source` mặc định, document vẫn có thể trả về chuỗi Base64 ban đầu.
- Chuỗi Base64 đưa vào field không được chứa ký tự xuống dòng nhúng giữa chuỗi.
- Base64 là **encoding**, không phải cơ chế mã hóa bảo mật hoặc nén. Không sử dụng nó để che giấu thông tin nhạy cảm.

Trong nhiều hệ thống, ảnh, tệp hoặc gói dữ liệu nhị phân lớn nên lưu tại **object storage** hoặc kho tài liệu phù hợp; Elasticsearch lưu metadata, checksum, object key hoặc URL được bảo vệ để phục vụ tìm kiếm. Điều này giúp hạn chế dung lượng `_source`, băng thông và chi phí index/snapshot.

### 4.1. Phân biệt binary, keyword và text

| Dữ liệu cần dùng | Lựa chọn hợp lý | Truy vấn kỳ vọng |
| --- | --- | --- |
| Byte thuần cần giữ lại, không tìm theo nội dung | `binary` | Lấy lại qua `_source` nếu lưu |
| Hash SHA-256 biểu diễn bằng chuỗi hex | `keyword` | `term` so khớp hash chính xác |
| Nội dung văn bản cần tìm theo từ | `text` | `match`, analyzer, relevance |
| Đường dẫn tệp/URL cần so khớp ký tự hoặc pattern | `keyword` hoặc `wildcard` tùy workload | `term`, `wildcard`, `regexp` |

Nếu cần tìm một payload theo checksum, nên lập chỉ mục **checksum riêng dưới `keyword`**, không mong Elasticsearch tự giải mã `binary` rồi xây inverted index cho bytes.

## 5. Thực hành kết hợp boolean, ip, binary và các kiểu chuyên biệt

Xây dựng một index log bảo mật nhỏ với các trường:

- `blocked`: cờ chặn truy cập.
- `client_ip`: IP máy khách.
- `payload_sample`: một mẫu byte ngắn từ thông điệp.
- `attributes`: metadata linh hoạt của agent, môi trường, thành phần.
- `service_version`: phiên bản dịch vụ.
- `environment`: cùng giá trị `lab` cho toàn index.
- `message_pattern`: chuỗi máy sinh có thể cần truy vấn pattern.
- `risk_rank`: tín hiệu tăng mức độ ưu tiên kết quả.

### Bước 1. Tạo mapping tường minh

~~~http
PUT /security-events-lab
{
  "mappings": {
    "properties": {
      "event_time":       { "type": "date" },
      "message":          { "type": "text" },
      "blocked":          { "type": "boolean" },
      "client_ip":        { "type": "ip" },
      "payload_sample":   { "type": "binary" },
      "attributes":       { "type": "flattened" },
      "service_version":  { "type": "version" },
      "environment":      { "type": "constant_keyword", "value": "lab" },
      "message_pattern":  { "type": "wildcard" },
      "risk_rank":        { "type": "rank_feature" }
    }
  }
}
~~~

Cách tạo mapping này giúp field không bị suy diễn sai khi document đầu tiên chứa `null`, một chuỗi lạ hoặc metadata chưa đầy đủ. Ví dụ `risk_rank` là số dương dùng riêng cho ranking; nếu cần tính trung bình hoặc sắp xếp trực tiếp theo điểm, nên có một trường số thông thường khác.

### Bước 2. Lập chỉ mục hai document

~~~http
PUT /security-events-lab/_doc/e-1?refresh=wait_for
{
  "event_time": "2026-11-29T10:00:00Z",
  "message": "Yêu cầu đăng nhập bị chặn",
  "blocked": true,
  "client_ip": "192.0.2.10",
  "payload_sample": "T0s=",
  "attributes": {
    "service": "gateway",
    "zone": "zone-a",
    "attempts": 12
  },
  "service_version": "2.10.0",
  "environment": "lab",
  "message_pattern": "POST /login 401 agent=cli session=demo-1",
  "risk_rank": 8
}
~~~

~~~http
PUT /security-events-lab/_doc/e-2?refresh=wait_for
{
  "event_time": "2026-11-29T10:01:00Z",
  "message": "Yêu cầu truy cập hợp lệ",
  "blocked": false,
  "client_ip": "2001:db8::7",
  "payload_sample": "T0s=",
  "attributes": {
    "service": "gateway",
    "zone": "zone-b",
    "attempts": 2
  },
  "service_version": "2.9.0",
  "environment": "lab",
  "message_pattern": "GET /home 200 agent=web session=demo-2",
  "risk_rank": 2
}
~~~

`refresh=wait_for` dùng để dễ thử truy vấn ngay sau khi ghi. Trong luồng indexing khối lượng lớn, không mặc định gắn `refresh=wait_for` lên từng document; hãy chọn chiến lược refresh và Bulk API theo mục tiêu thông lượng.

### Bước 3. Lọc boolean kết hợp dải IP

~~~http
GET /security-events-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "blocked": true } },
        { "term": { "client_ip": "192.0.2.0/24" } }
      ]
    }
  }
}
~~~

Trong bộ dữ liệu vừa tạo, kết quả kỳ vọng là document `e-1`: bị chặn và có IP nằm trong dải `192.0.2.0/24`. Document `e-2` không khớp vì `blocked=false` và là địa chỉ IPv6 khác dải.

### Bước 4. Aggregation theo boolean

~~~http
GET /security-events-lab/_search
{
  "size": 0,
  "aggs": {
    "blocked_distribution": {
      "terms": {
        "field": "blocked"
      }
    }
  }
}
~~~

Với dữ liệu mẫu, kỳ vọng có hai nhóm biểu diễn `true` và `false`, mỗi nhóm một document. Khi thiết kế báo cáo, kiểm tra định dạng bucket thực tế của phiên bản client/Elasticsearch thay vì ép trường boolean thành chuỗi trong document.

### Bước 5. Đọc lại giá trị binary và mapping

~~~http
GET /security-events-lab/_doc/e-1

GET /security-events-lab/_mapping

GET /security-events-lab/_field_caps?fields=blocked,client_ip,payload_sample
~~~

Với `_source` mặc định, `GET` theo ID trả về `payload_sample` dưới dạng Base64. Điều đó **không có nghĩa trường binary có khả năng search**. Field capabilities giúp kiểm tra các field được hỗ trợ tìm kiếm và aggregation theo index; mapping cho biết type và những tham số đã cấu hình.

### Bước 6. Truy vấn theo phiên bản phần mềm

~~~http
GET /security-events-lab/_search
{
  "query": {
    "range": {
      "service_version": {
        "gte": "2.9.0",
        "lt": "3.0.0"
      }
    }
  }
}
~~~

Kiểu `version` áp dụng quy tắc thứ tự phiên bản thích hợp: `2.10.0` được xếp **sau** `2.9.0`, khác với so sánh từ điển trên chuỗi thông thường. Query ví dụ có thể trả về cả hai document.

### Bước 7. Dùng tín hiệu ranking

~~~http
GET /security-events-lab/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "message": "yêu cầu" } }
      ],
      "should": [
        {
          "rank_feature": {
            "field": "risk_rank",
            "boost": 1.5
          }
        }
      ]
    }
  }
}
~~~

`rank_feature` giúp điểm số xét thêm tín hiệu `risk_rank` bên cạnh mức liên quan văn bản. **Đây không phải field số tổng quát**: nó dành cho truy vấn xếp hạng, không hỗ trợ sort/aggregation như field numeric thông thường. Giá trị phải **dương nghiêm ngặt**, một giá trị cho mỗi document; zero hoặc số âm không hợp lệ.

## 6. Những kiểu chuyên biệt nên biết và khi nào chọn

Không thể gộp mọi trường “đặc biệt” vào một nhóm có cùng chức năng. Hãy chọn theo bài toán và đánh đổi:

| Nhóm | Kiểu mapping | Dữ liệu phù hợp | Giới hạn / lưu ý |
| --- | --- | --- | --- |
| Keyword tối ưu | `constant_keyword` | Một giá trị chung trên toàn index | Không dành cho document có giá trị khác nhau |
| Keyword tối ưu pattern | `wildcard` | Chuỗi máy sinh dài, có cardinality cao | Query pattern vẫn có chi phí; cần benchmark so với `keyword` |
| Metadata linh hoạt | `flattened` | Map có số lượng/ tên key biến động | Mặc định các leaf là keyword, so sánh số/ngày theo dạng chuỗi |
| Phiên bản phần mềm | `version` | SemVer và truy vấn theo phạm vi phiên bản | Dùng với version có định dạng phù hợp |
| Tín hiệu liên quan | `rank_feature`, `rank_features` | Số dương cho boosting, feature thưa | Không dùng để sort/aggregation thông thường |
| Gợi ý khi nhập | `search_as_you_type`, `completion` | Search-as-you-type, autocomplete | Cách lập chỉ mục và Query DSL khác `text` |
| Dữ liệu địa lý | `geo_point`, `geo_shape` | Tọa độ, vùng/đa giác | Cần truy vấn geo phù hợp; `geo_point` khác `ip` |
| Dữ liệu vector | `dense_vector`, `sparse_vector` | Embedding, tìm tương đồng ngữ nghĩa | Cần kiểm tra kích thước vector, cấu hình index và tài nguyên |
| Đối tượng phức tạp | `object`, `nested`, `join` | Object JSON, các phần tử mảng liên quan, parent/child | `nested`/`join` tăng chi phí và cần truy vấn đúng kiểu |
| Chỉ mục truy vấn | `percolator` | Lưu truy vấn để so khớp document mới | Ngữ nghĩa ngược với việc tìm document thông thường |
| Chỉ số tổng hợp | `histogram`, `aggregate_metric_double` | Dữ liệu đã được tổng hợp trước | Không tương đương field số đơn giản; cần API aggregation hỗ trợ |

Phần dưới làm rõ những trường hợp dễ chọn sai nhất.

### 6.1. constant_keyword: giá trị chung cho toàn index

Khi mọi document trong một index đều mang `environment: "lab"`, field `constant_keyword` với `value: "lab"` là lựa chọn hợp lý. Mapping như ở lab có thể tối ưu việc lọc/aggregation đối với giá trị cố định.

~~~json
{
  "environment": {
    "type": "constant_keyword",
    "value": "lab"
  }
}
~~~

Không dùng field này khi cùng index chứa `"lab"`, `"staging"` và `"production"`: giá trị khác với constant đã định có thể khiến thao tác lập chỉ mục bị từ chối. Trong trường hợp nhiều giá trị, dùng `keyword` thay vì chia sai mô hình nghiệp vụ.

### 6.2. wildcard: chuỗi máy sinh khó biết trước pattern

Trường `wildcard` hữu ích cho dữ liệu như đường dẫn, user agent hoặc dòng log có nhiều ký tự biến động. Ví dụ:

~~~http
GET /security-events-lab/_search
{
  "query": {
    "wildcard": {
      "message_pattern": {
        "value": "*agent=cli*"
      }
    }
  }
}
~~~

Với dữ liệu mẫu, biểu thức có thể khớp `e-1`. Không giả định `wildcard` luôn nhanh hơn `keyword` hoặc `text`: hiệu quả phụ thuộc phân bố dữ liệu, pattern, chiều dài chuỗi và số lượng giá trị khác nhau. Truy vấn wildcard mở đầu bằng `*` có thể đắt; cần giới hạn đầu vào và thử nghiệm với dữ liệu thực.

### 6.3. flattened: map có nhiều key linh hoạt

Ví dụ `attributes` chứa `service`, `zone`, `attempts`. Nếu mỗi event bổ sung hàng trăm key tùy ý, dynamic mapping thông thường có thể làm số lượng field tăng rất lớn. `flattened` gom một object dưới một mapping field để giảm nguy cơ **mapping explosion**.

~~~http
GET /security-events-lab/_search
{
  "query": {
    "term": {
      "attributes.service": "gateway"
    }
  }
}
~~~

**Bẫy quan trọng:** leaf value trong `flattened` mặc định được xử lý như keyword, kể cả khi đầu vào có vẻ là số. Một `range` trên `attributes.attempts` có thể so sánh **theo chuỗi**: `"12"` không mang ngữ nghĩa numeric như `long`. Nếu cần range, sum, average trên số, nên **tách field số có mapping riêng** hoặc dùng khả năng khai báo typed subfield được phiên bản Elasticsearch hỗ trợ, rồi kiểm thử rõ kết quả.

### 6.4. version: tránh lỗi so sánh phiên bản bằng chuỗi

Khi so sánh chuỗi thông thường, `"2.10.0"` có thể đứng **trước** `"2.9.0"` theo thứ tự từ điển vì ký tự `1` nhỏ hơn `9`. Kiểu `version` hiểu thứ tự theo quy tắc phiên bản và hỗ trợ các phép `range` thích hợp, kể cả thứ tự bản prerelease trong những trường hợp được hỗ trợ. Dùng cho phiên bản phần mềm, không dùng cho số lượng hay mã định danh tùy tiện.

### 6.5. rank_feature: tín hiệu xếp hạng chuyên dụng

Một bài toán tìm kiếm sản phẩm có thể có `popularity`, `sales_score` hoặc `quality_score`; nếu chủ yếu cần **boost kết quả**, `rank_feature` có thể phù hợp. Khi feature cao nghĩa là nên giảm độ liên quan, mapping hỗ trợ `positive_score_impact: false`, nhưng cần hiểu hiệu ứng với document thiếu feature và thiết kế mô hình ranking cẩn thận.

Nếu cần nhiều feature thưa, `rank_features` hỗ trợ một map gồm các feature có tên. Các giá trị vẫn phải dương; không nên xem nó như một object số cho mọi phép toán. Nếu muốn sort, histogram hoặc average của score, tạo thêm trường numeric thông thường.

### 6.6. geo_point và dense_vector: hai dạng “tọa độ” khác bản chất

`geo_point` mô tả **vị trí trên Trái Đất**, thường là cặp latitude/longitude:

~~~json
{
  "location": {
    "lat": 10.8231,
    "lon": 106.6297
  }
}
~~~

Field loại này phục vụ `geo_distance`, lọc theo vùng hoặc aggregation địa lý; **không phải** địa chỉ IPv4/IPv6. Ngược lại, `dense_vector` là một dãy số biểu diễn embedding do mô hình sinh ra:

~~~json
{
  "embedding": [0.12, 0.34, -0.08]
}
~~~

Vector dùng cho tìm kiếm tương đồng hoặc semantic search, có yêu cầu riêng về **số chiều**, metric và cấu hình index. Trong thực tế số chiều phải khớp đầu ra của mô hình embedding. Đây là hai loại dữ liệu có không gian và thuật toán truy vấn khác nhau, dù đều có thể được gọi là “tọa độ”.

### 6.7. nested, object và join khi document có cấu trúc

Mặc định, một object thường được ánh xạ thành các đường dẫn field; với **mảng object**, việc tìm các điều kiện cùng lúc có thể vô tình khớp trên **hai phần tử khác nhau**. `nested` giữ sự liên hệ giữa các trường của từng phần tử để truy vấn `nested` chính xác. Nhưng nested tạo thêm công việc lập chỉ mục và truy vấn.

Kiểu `join` biểu diễn quan hệ parent/child trong **cùng index** khi có lý do rõ ràng; nó không thay thế phép join quan hệ tổng quát trong RDBMS. Khi thiết kế dữ liệu tìm kiếm, thường nên cân nhắc document hóa/phi chuẩn hóa có kiểm soát trước khi sử dụng join phức tạp.

## 7. Chiến lược mapping giúp tránh lỗi dữ liệu

### 7.1. Xác định kiểu tường minh trước khi ingest

Nếu để dynamic mapping tự đoán từ document đầu tiên, một trường có thể bị nhận sai kiểu. Ví dụ document đầu tiên có `"client_ip": "192.0.2.10"` mà không có mapping tường minh có thể tạo field chuỗi, khiến truy vấn CIDR không có ngữ nghĩa `ip`. Tương tự, một giá trị `"true"` gửi dưới dạng string có thể bị diễn giải khác `true` JSON.

Làm rõ hợp đồng dữ liệu:

- Tầng Java/Spring gửi đúng JSON type: `boolean`, chuỗi IP hợp lệ và Base64 cho binary.
- Ingest pipeline chịu trách nhiệm làm sạch, chuyển đổi hoặc từ chối giá trị bất hợp lệ khi cần.
- Mapping ghi rõ field nào là `keyword`, `text`, `boolean`, `ip`, `binary` hoặc specialized type.
- API đọc/truy vấn dựa trên loại field thực tế, không chỉ dựa trên tên trường.

### 7.2. Kiểm soát null, mảng và dữ liệu sai kiểu

Elasticsearch không yêu cầu một “array type” riêng cho phần lớn field: trường thường có thể chứa nhiều giá trị **cùng kiểu**, nhưng một số kiểu chuyên biệt như `rank_feature` chỉ chấp nhận một giá trị. Nếu field dùng để biểu diễn một flag đơn, không gửi mảng `[true, false]` rồi mong nó tự chọn một giá trị nghiệp vụ.

Với `ignore_malformed`, đừng mặc định bật ở mọi nơi. Bỏ qua giá trị hỏng có thể làm dashboard và bộ lọc bỏ sót document mà người dùng không biết. Cần theo dõi lỗi, `_ignored` (khi có) và quyết định chế độ từ chối/đưa vào dead-letter queue theo yêu cầu chất lượng dữ liệu.

### 7.3. Có thể đổi type tại chỗ không?

Nếu `client_ip` đã được mapping là `keyword`, thông thường không thể cập nhật trực tiếp kiểu của chính field đó sang `ip` trong cùng index đã có dữ liệu.

Quy trình phổ biến:

~~~mermaid
flowchart LR
    A["Index v1: mapping chưa phù hợp"] --> B["Tạo index v2: mapping đúng"]
    B --> C["Reindex và chuẩn hóa dữ liệu"]
    C --> D["Kiểm tra CIDR, bool, binary, ranking"]
    D --> E["Đồng bộ thay đổi phát sinh"]
    E --> F["Chuyển alias đọc/ghi có kiểm soát"]
~~~

Khi reindex, chú ý những document có giá trị không hợp lệ đối với type mới; việc tạo index mới không tự sửa dữ liệu sai. Cần đối soát ID, sự kiện cập nhật/xóa và kiểm thử kết quả truy vấn. Chuyển alias nguyên tử giúp ứng dụng đổi tên đích nhất quán, nhưng **không tự đồng bộ document** đang thay đổi trong lúc migration.

### 7.4. Lưu trữ và hiệu năng

Không có kiểu mapping “mạnh nhất” cho mọi dữ liệu. Một số đánh đổi cần biết:

| Quyết định | Lợi ích | Đánh đổi |
| --- | --- | --- |
| `ip` thay `keyword` cho địa chỉ | CIDR và truy vấn mạng chính xác | Phải xác thực địa chỉ đầu vào |
| `boolean` thay `keyword` cho flag | Filter/aggregation đúng ngữ nghĩa | Không biểu diễn được trạng thái nhiều nhãn |
| `binary` cho payload | Biểu diễn bytes trong JSON qua Base64 | Không searchable, tăng kích thước dữ liệu |
| `flattened` cho key động | Giảm nguy cơ mapping explosion | Giá trị mặc định có ngữ nghĩa keyword, hạn chế phép toán typed |
| `wildcard` cho log pattern | Tối ưu một số kiểu tra cứu chuỗi máy sinh | Chi phí index/query cần benchmark |
| `rank_feature` cho boosting | Được tối ưu cho use case scoring | Không dùng như numeric field để sort/aggregate |

Cấu hình `index`, `doc_values`, `store` cần xét từng kiểu và phiên bản. Không nên tắt `index` của một IP được lọc theo CIDR thường xuyên, hoặc tắt `doc_values` của boolean thường xuyên dùng aggregation, chỉ để tiết kiệm dung lượng chưa được đo đạc.

## 8. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân hay gặp | Cách xử lý |
| --- | --- | --- |
| Query IP theo CIDR không cho kết quả đúng | `client_ip` bị mapping là `text`/`keyword` | Kiểm tra `_mapping`, tạo index mới với `ip`, reindex |
| Index document bị lỗi vì IP có `:443` | Trộn IP và port thành một chuỗi | Tách `client_ip` và `client_port`, validate IP |
| `blocked=false` không khớp các document thiếu field | False khác null/missing | Xác định mô hình dữ liệu và xử lý missing rõ ràng |
| Không thể `match` nội dung binary | `binary` không searchable | Tạo metadata/chuỗi được lập chỉ mục riêng |
| So sánh `attributes.attempts` cho kết quả sai | `flattened` mặc định xử lý giá trị như keyword | Tách sang kiểu numeric hoặc typed subfield phù hợp |
| Range phiên bản cho kết quả sai | Field đang dùng `keyword`, so sánh từ điển | Dùng kiểu `version` khi phù hợp |
| Lỗi ghi với `rank_feature` bằng 0 | Kiểu này chỉ nhận số dương | Chuẩn hóa giá trị/thiếu field theo thiết kế ranking |
| Mapping tăng hàng nghìn field | JSON metadata thay đổi quá nhiều key | Dùng `flattened`, giới hạn và quản lý schema |
| Truy vấn wildcard quá chậm | Pattern không được kiểm soát, chi phí lớn | Giới hạn pattern, chọn mapping dựa trên benchmark |
| Dữ liệu còn trong `_source` nhưng không search được | Trường không indexed hoặc chỉ là binary | Kiểm tra khả năng search và `doc_values` của field |

## 9. Câu hỏi và bài tập tự kiểm tra

1. Một hệ thống có field `blocked` gồm `true`, `false` và `null`. Vì sao `term blocked=false` không thể đồng thời biểu diễn các event chưa xác định trạng thái?
2. Một bảng log lưu `client_ip` dưới `keyword`. Người dùng cần lọc tất cả địa chỉ thuộc `2001:db8::/32`. Vì sao `ip` phù hợp hơn và việc thay đổi mapping của index cũ thường làm thế nào?
3. Một document chứa file PDF dạng Base64 và cần tìm theo nội dung PDF. Tại sao mapping toàn bộ Base64 thành `binary` chưa giải quyết tìm kiếm toàn văn? Đề xuất pipeline trích text và nơi lưu file gốc.
4. Một index có trường `attributes.attempts` theo `flattened`, chứa các giá trị `2`, `12`, `100`. Phép range trên trường này có thể khác so sánh số như thế nào?
5. Một nhóm muốn sort sản phẩm theo `risk_rank` và tính average của nó. Có nên chỉ dùng `rank_feature`? Giải thích lựa chọn kiểu field.
6. Tại sao `"2.10.0"` và `"2.9.0"` là ví dụ điển hình cần xem xét `version` thay vì `keyword` khi làm range query?
7. Khi nào `constant_keyword` tiết kiệm hơn về mặt ngữ nghĩa và vì sao nó không phù hợp nếu một index trộn nhiều môi trường?
8. Hãy tạo index lab, lập chỉ mục hai document ở phần 5, chạy filter boolean+CIDR và aggregation; kiểm tra phản hồi `_mapping`, `_source` và khả năng truy vấn field binary.

## 10. Tổng kết kiến thức

**`boolean`** dành cho cờ đúng/sai và khác với null/missing; **`ip`** hiểu IPv4/IPv6 và mạng CIDR; **`binary`** lưu bytes qua Base64 nhưng không lập chỉ mục để tìm kiếm nội dung. Những kiểu như **`flattened`**, **`version`**, **`wildcard`**, **`constant_keyword`** và **`rank_feature`** giải quyết các bài toán cụ thể, thường đi kèm giới hạn khác với kiểu cơ bản.

Khi thiết kế mapping, hãy bắt đầu từ **cách ứng dụng tìm kiếm, lọc, tổng hợp và truy xuất dữ liệu**. Chọn đúng kiểu và kiểm thử bằng Query DSL sẽ giảm lỗi nghiệp vụ và tránh chi phí reindex về sau. Đây là nền tảng để đi sâu vào analyzer, relevance scoring, aggregation, vector search, tối ưu shard và tích hợp Elasticsearch vào Java/Spring Data Elasticsearch.

### Tài liệu tham khảo

- [Elasticsearch – Boolean field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/boolean)
- [Elasticsearch – IP field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/ip)
- [Elasticsearch – Binary field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/binary)
- [Elasticsearch – Field data types](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/field-data-types)
- [Elasticsearch – Keyword field type family](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword)
- [Elasticsearch – Flattened field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/flattened)
- [Elasticsearch – Version field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/version)
- [Elasticsearch – Rank feature field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/rank-feature)
- [Elasticsearch – Doc values](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values)

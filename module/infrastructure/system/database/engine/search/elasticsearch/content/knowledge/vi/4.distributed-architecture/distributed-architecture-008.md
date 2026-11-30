# Ranh giới truy vấn một index, nhiều index và nhiều cluster

## 1. Vì sao phải xác định ranh giới của truy vấn?

Trong chương **Kiến trúc phân tán** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, cần phân biệt ba phạm vi tìm kiếm mà Elasticsearch hỗ trợ:

1. **Một index** trong cluster hiện tại: tìm trong tập document thuộc một index cụ thể.
2. **Nhiều index** trong cùng cluster: tìm đồng thời trên một tập index, alias hoặc data stream được chỉ định.
3. **Nhiều cluster**: tìm kiếm liên cụm (*cross-cluster search*, viết tắt **CCS**) thông qua các remote cluster đã được cấu hình và cấp quyền.

Điều khác biệt không chỉ là chuỗi URL. Phạm vi tìm kiếm ảnh hưởng tới **document có thể được trả về**, **số shard được truy vấn**, **khả năng so sánh điểm relevance**, **tính tương thích mapping**, **chi phí mạng**, **cách phân quyền**, **khả năng xảy ra kết quả thiếu do lỗi** và **cách vận hành**.

Giả sử nền tảng thương mại điện tử có dữ liệu:

- `products-2025`: danh mục sản phẩm năm trước, nằm trong cluster hiện tại.
- `products-2026`: danh mục mới, nằm trong cluster hiện tại.
- `archive:products-2024`: danh mục lịch sử trên cluster ở trung tâm lưu trữ, với `archive` là tên **remote cluster** đã cấu hình.

Người dùng gõ “tai nghe chống ồn dưới hai triệu”. Tùy API được gọi, ứng dụng có thể trả kết quả từ một năm, cả hai năm của cluster hiện tại hoặc bao gồm cả dữ liệu lưu trữ từ xa. Muốn hệ thống hoạt động chính xác, phải xác định rõ phạm vi nghiệp vụ trước khi tối ưu truy vấn.

Mục tiêu của bài:

- Giải thích sự khác nhau giữa **index, alias, data stream, shard, node, cluster và remote cluster alias**.
- Viết đúng đường dẫn `_search` cho ba phạm vi, đọc được `_index` trong kết quả.
- Mô tả luồng thực thi tìm kiếm phân tán và các chi phí tăng thêm khi mở rộng phạm vi.
- Phát hiện xung đột mapping, analyzer, cách tính relevance và aggregation giữa nhiều nguồn.
- Phân biệt CCS với replication/sao chép dữ liệu và với Multi Search API (`_msearch`).
- Biết cách đánh giá lỗi, kết quả một phần, bảo mật và quan sát khi tìm kiếm qua nhiều cluster.

> Các ví dụ dùng Elasticsearch REST API. Giả định cluster cục bộ có các index minh họa. Ví dụ CCS **chỉ hoạt động** khi remote cluster đã được thiết lập kết nối và quyền truy cập. Một lệnh `_search` không tự tạo kết nối liên cluster.

## 2. Các khái niệm phải phân biệt

| Khái niệm | Bản chất | Vai trò trong truy vấn |
| --- | --- | --- |
| **Document** | Bản ghi JSON có `_id` và `_source` | Đơn vị dữ liệu được lập chỉ mục và trả về |
| **Index** | Không gian lập chỉ mục các document theo mapping/settings | Đích tìm kiếm thông dụng trong path |
| **Primary shard** | Phân vùng chính của một index | Một phần dữ liệu mà truy vấn phải truy cập |
| **Replica shard** | Bản sao của primary shard | Có thể phục vụ tìm kiếm; tăng tính sẵn sàng |
| **Node** | Tiến trình Elasticsearch trong cluster | Chứa shard và/hoặc nhận, điều phối request |
| **Cluster** | Tập node cùng quản lý trạng thái cluster và index | Ranh giới quản lý metadata và phân bổ shard |
| **Index alias** | Tên logic trỏ tới một hoặc nhiều index | Ẩn tên index vật lý, hỗ trợ chuyển đổi index |
| **Data stream** | Tên logic cho dữ liệu dạng sự kiện/chuỗi thời gian, có các backing index | Tìm trên dữ liệu nhiều thế hệ backing index |
| **Remote cluster alias** | Tên cụm từ xa đã cấu hình trên cluster gửi request | Tiền tố `alias:target` cho CCS |

Một **index có nhiều shard** vẫn là **một index**. Một alias trỏ tới hai index không biến hai index thành một index vật lý. Một **remote cluster alias** không phải là **index alias**: dấu hai chấm trong `archive:products-2024` dùng để chỉ ra ranh giới cluster.

### 2.1. Minh họa ba ranh giới

```mermaid
flowchart TB
  App["Ứng dụng tìm kiếm"] --> Coordinator["Coordinating node của cluster hiện tại"]
  subgraph Local["Cluster hiện tại"]
    Coordinator --> L1["Index: products-2025"]
    Coordinator --> L2["Index: products-2026"]
    L1 --> S1["Các primary/replica shard"]
    L2 --> S2["Các primary/replica shard"]
  end
  Coordinator -->|"CCS: archive:products-2024"| Remote["Remote cluster: archive"]
  subgraph Archive["Cluster lưu trữ"]
    Remote --> A1["Index: products-2024"]
    A1 --> S3["Các shard của remote index"]
  end
```

Sơ đồ lược giản: một coordinating node có thể điều phối tìm kiếm tới các shard cục bộ hoặc phối hợp với remote cluster. Cách chuyển tiếp cụ thể phụ thuộc chế độ kết nối CCS và tối ưu thực thi; điều quan trọng là **phạm vi nhiều cluster có thêm ranh giới mạng và quản trị**.

## 3. Truy vấn một index: ranh giới nhỏ nhất, dễ kiểm soát

Giả sử index `products-2026` có mapping nhất quán:

```http
PUT /products-2026
{
  "mappings": {
    "properties": {
      "name":       { "type": "text" },
      "category":   { "type": "keyword" },
      "price":      { "type": "long" },
      "created_at": { "type": "date" }
    }
  }
}
```

Ví dụ document:

```http
PUT /products-2026/_doc/101?refresh=wait_for
{
  "name": "Tai nghe Bluetooth chống ồn",
  "category": "audio",
  "price": 1490000,
  "created_at": "2026-11-01"
}
```

Tìm toàn văn trong **một** index:

```http
GET /products-2026/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe chống ồn" } }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  }
}
```

Request trên chỉ chọn document của `products-2026`, ngay cả khi cluster có hàng trăm index khác. Truy vấn có thể được phân phối tới nhiều shard nếu index được chia shard; **một index không đồng nghĩa một node hoặc một shard**.

### 3.1. Luồng truy vấn ở mức shard

Elasticsearch thường xử lý tìm kiếm phân tán qua hai giai đoạn logic:

1. **Query phase:** coordinating node định tuyến request đến các bản shard đủ điều kiện (thông thường một bản trong mỗi nhóm primary/replica). Shard tìm top kết quả và gửi metadata, điểm xếp hạng về node điều phối.
2. **Fetch phase:** coordinator chọn top kết quả toàn cục, yêu cầu các shard liên quan trả nội dung document cần thiết, rồi ghép thành một phản hồi.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Coordinating node
    participant S0 as Shard 0
    participant S1 as Shard 1
    C->>N: GET /products-2026/_search
    N->>S0: Query phase
    N->>S1: Query phase
    S0-->>N: Top hits + score
    S1-->>N: Top hits + score
    N->>S0: Fetch document được chọn
    N->>S1: Fetch document được chọn
    S0-->>N: _source
    S1-->>N: _source
    N-->>C: Hits + aggregations + metadata
```

Sơ đồ giúp hiểu phân phối công việc, nhưng không phải mọi truy vấn hay tối ưu thực thi đều tạo đúng chuỗi thông điệp như vậy. Aggregation cũng có các bước tính cục bộ và hợp nhất ở cấp điều phối.

### 3.2. Khi nào nên chỉ tìm một index?

Đây là lựa chọn tự nhiên khi một index biểu diễn đúng một không gian dữ liệu mà người dùng muốn truy xuất, ví dụ danh mục hiện hành, bảng tra cứu sự kiện riêng hoặc tập document của một ứng dụng.

Ưu điểm là dễ kiểm soát phạm vi, mapping, analyzer, bộ lọc và quyền truy cập; số shard cần phối hợp thường nhỏ hơn so với việc chọn nhiều index. Tuy nhiên, ngay cả một index cũng có thể lớn, chứa rất nhiều shard hoặc truy vấn vector/aggregation nặng: **phạm vi nhỏ chưa bảo đảm độ trễ thấp**.

## 4. Truy vấn nhiều index trong cùng một cluster

Khi dữ liệu được tách theo năm, loại document, vòng đời index hay yêu cầu triển khai, một lần tìm kiếm có thể cần chạm tới nhiều index của cùng cluster.

Có ba cách chỉ định phổ biến:

```http
GET /products-2025,products-2026/_search
```

```http
GET /products-*/_search
```

```http
GET /products-read/_search
```

Hai dòng đầu dùng **danh sách index** và **wildcard**. Dòng thứ ba giả định `products-read` là một **index alias** đã được quản trị viên cấu hình trỏ tới một hoặc nhiều index.

### 4.1. Một Query DSL được áp dụng lên nhiều index

```http
GET /products-2025,products-2026/_search
{
  "size": 20,
  "track_total_hits": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe chống ồn" } }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "price": "asc" }
  ]
}
```

Về mặt API, đây vẫn là **một yêu cầu tìm kiếm** với một Query DSL. Elasticsearch xác định các index đích, các shard liên quan, chạy phần thích hợp của truy vấn và hợp nhất hits/aggregations. `size: 20` là giới hạn kết quả trả về cuối cùng cho một yêu cầu, **không phải 20 kết quả cho mỗi index**.

Một hit thường có trường `_index` để nhận biết nguồn:

```json
{
  "hits": {
    "hits": [
      {
        "_index": "products-2026",
        "_id": "101",
        "_score": 1.72,
        "_source": {
          "name": "Tai nghe Bluetooth chống ồn",
          "category": "audio",
          "price": 1490000
        }
      }
    ]
  }
}
```

Đây là đoạn minh họa rút gọn; điểm `_score` và thứ tự hits thực tế phụ thuộc dữ liệu, analyzer, shard và phiên bản.

Nếu hai index đều có document mang `_id = 101`, đó vẫn là **hai document khác nhau**. Muốn định danh ổn định giữa nhiều index, ứng dụng cần xét ít nhất **cặp (`_index`, `_id`)** và thêm ngữ cảnh cluster nếu có CCS.

### 4.2. Wildcard, alias và data stream khác nhau ở đâu?

| Cách chọn đích | Ví dụ | Đặc điểm và rủi ro |
| --- | --- | --- |
| Index rõ tên | `products-2025,products-2026` | Phạm vi tường minh, ứng dụng phải cập nhật khi có index mới |
| Wildcard | `products-*` | Tự khớp các index theo tên; có thể chọn thêm index không mong muốn |
| Index alias | `products-read` | Tên logic do cluster quản lý; có thể trỏ nhiều index, hỗ trợ filter/routing trong cấu hình alias |
| Data stream | `logs-app` | Truy vấn thông qua tên stream, dữ liệu nằm trong các backing index; phù hợp sự kiện có trường thời gian |
| Remote cluster target | `archive:products-*` | Chuyển phạm vi sang cluster khác; chỉ có ý nghĩa khi remote alias đã được thiết lập |

**Alias không phải ranh giới bảo mật.** Cấu hình alias filter không thay thế quyền truy cập index hoặc document-level security khi hệ thống cần hạn chế dữ liệu.

Kiểm tra tên alias và những index được phân giải:

```http
GET /_alias/products-read
GET /_resolve/index/products-*
```

API `_resolve/index` giúp quan sát các index, alias và data stream trùng biểu thức đích. Một truy vấn wildcard không nhất thiết bao gồm mọi hidden index; hành vi phụ thuộc tùy chọn mở rộng wildcard và trạng thái index.

### 4.3. Truy vấn một alias có nhiều index vẫn là một search

Ví dụ quản trị viên duy trì alias `products-read`:

```http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "products-2025",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-2026",
        "alias": "products-read"
      }
    }
  ]
}
```

Khi đó `GET /products-read/_search` tìm trên cả hai index. Trong quá trình đổi thế hệ index, alias có thể giúp ứng dụng giữ một tên truy vấn ổn định, còn nhóm vận hành chủ động thay đổi index vật lý.

**Đừng nhầm alias đọc với alias ghi.** Nếu alias trỏ đến nhiều index, thao tác ghi cần một write index được xác định thích hợp (hoặc cách ghi khác); không nên suy luận rằng Elasticsearch sẽ tự phân phối thao tác ghi vào mọi index được alias trỏ đến.

### 4.4. Khi nào chọn nhiều index?

- Dữ liệu được phân tách theo thời gian (như log theo ngày/tháng hoặc dữ liệu sản phẩm theo năm).
- Ứng dụng cần tìm trên nhiều loại nguồn có cùng ý nghĩa trường truy vấn.
- Cần giữ phiên bản index cũ và mới trong quá trình chuyển dữ liệu.
- Muốn tạo một bề mặt tìm kiếm thống nhất qua alias hoặc data stream.

Nếu tất cả document thuộc cùng một cấu trúc và vòng đời tương đồng, việc tách hàng trăm index nhỏ chỉ để “phân tán” có thể làm tăng overhead metadata, shard và công việc điều phối. Lựa chọn index layout phải dựa trên dữ liệu và tải thực tế.

## 5. Ranh giới kỹ thuật khi tìm trên nhiều index

### 5.1. Mapping phải tương thích với phép toán

Giả sử `products-2025.price` là `long`, nhưng `products-2026.price` là `keyword`. Truy vấn `range`, `sort` hoặc `avg` trên `price` có thể gặp lỗi hoặc cho ý nghĩa khác nhau theo index.

Ngược lại, nếu một index **không có** trường `name`, truy vấn `match` trên trường đó thường không tạo hit từ index ấy; với aggregation, document không có giá trị trường có thể bị bỏ qua hoặc được xử lý theo tham số `missing` phù hợp.

Kiểm tra khả năng dùng trường giữa các index:

```http
GET /products-2025,products-2026/_field_caps?fields=name,category,price,created_at
```

`_field_caps` cho biết kiểu trường và những khả năng như search/aggregation theo các index. Nên dùng kết quả để xác định xung đột schema trước khi triển khai truy vấn kết hợp.

| Trường | Mapping nhất quán mong muốn | Lý do |
| --- | --- | --- |
| `name` | `text` với chính sách analyzer có chủ đích | Truy vấn full-text có ngữ nghĩa tương đương |
| `category` | `keyword` | `term`/`terms aggregation` cần khớp giá trị thống nhất |
| `price` | Kiểu số tương thích và cùng đơn vị tiền | `range`, `sort`, `avg` không sai ý nghĩa |
| `created_at` | `date` với quy ước múi giờ | Sắp xếp, lọc thời gian và histogram |
| `embedding` | Cấu hình vector tương thích mô hình/dimension | Truy hồi vector cần không gian biểu diễn nhất quán |

Nếu nhiều index dùng analyzer khác nhau, cùng chuỗi “tai nghe” có thể tạo token khác nhau; điều này ảnh hưởng trực tiếp tới document khớp và relevance scoring. Cần chuẩn hóa phương pháp phân tích văn bản khi các nguồn được gộp thành cùng một trải nghiệm tìm kiếm.

### 5.2. Một bảng kết quả không có nghĩa điểm relevance tuyệt đối như nhau

Với tìm kiếm toàn văn, Elasticsearch thường sử dụng BM25 hoặc similarity đã cấu hình để tính `_score`. Điểm có thể chịu ảnh hưởng của tần suất từ, độ dài trường, thống kê shard và cách phân tích text.

Khi tìm trên nhiều index:

- Index có corpus ngắn và index có corpus dài có phân bố thuật ngữ rất khác nhau.
- Hai index có thể dùng mapping, analyzer hoặc similarity khác nhau.
- Điểm đến từ các shard không mặc nhiên là một thang đo xác suất hoặc thước đo nghiệp vụ chung.

Cần kiểm thử ranking bằng bộ truy vấn và nhãn đánh giá; có thể dùng boost, filter, chuẩn hóa dữ liệu, rank fusion hoặc các chiến lược xếp hạng khác tùy use case. **Đừng cộng hoặc so sánh `_score` giữa các truy vấn độc lập như thể đó là xác suất.**

### 5.3. Aggregation trên nhiều index là phép tổng hợp trên tập document khớp

```http
GET /products-2025,products-2026/_search
{
  "size": 0,
  "query": {
    "term": { "category": "audio" }
  },
  "aggs": {
    "avg_price": {
      "avg": { "field": "price" }
    },
    "by_year": {
      "terms": {
        "field": "_index",
        "size": 10
      }
    }
  }
}
```

`avg_price` tính trung bình trên các document phù hợp ở cả hai index. Nếu mỗi index dùng đơn vị tiền, tỷ giá hoặc quy tắc dữ liệu khác nhau, kết quả số học có thể đúng nhưng **sai ý nghĩa nghiệp vụ**.

`by_year` ở ví dụ dùng `_index` để phân nhóm theo tên index, không tự đọc một trường `year`. Tên index không phải dữ liệu thời gian chuẩn hóa; nếu ứng dụng thực sự cần phân tích theo năm, nên lập chỉ mục một trường ngày/niên độ có quy tắc rõ ràng.

Aggregation phân tán có bước hợp nhất kết quả cục bộ. Một số aggregation, đặc biệt `terms` với kích thước bucket hạn chế, có thể có sai số đếm hoặc cần cấu hình, đánh giá kỹ khi yêu cầu thống kê chính xác.

### 5.4. Mở rộng phạm vi làm tăng fan-out

Giả sử mỗi index có 5 primary shard và dùng một bản cho mỗi shard khi tìm kiếm:

| Phạm vi | Index được chọn | Nhóm shard phải xét, theo ví dụ |
| --- | ---: | ---: |
| Một index | 1 | 5 |
| Năm index | 5 | 25 |
| Hai mươi index | 20 | 100 |

Bảng chỉ minh họa: số shard thực sự được truy vấn có thể giảm vì routing, tối ưu chọn shard, pruning hoặc các thiết lập liên quan; replica là lựa chọn bản để phục vụ truy vấn, không mặc nhiên nhân đôi số shard group cần tìm.

Nhiều shard hơn có thể làm tăng chi phí điều phối, kết nối, CPU, bộ nhớ và thời gian hợp nhất. Một truy vấn `size: 10` vẫn có thể phải xử lý nhiều ứng viên trên các shard để chọn ra 10 kết quả cuối.

## 6. Truy vấn nhiều cluster bằng Cross-Cluster Search

Khi các index nằm ở **những cluster độc lập**, đường dẫn nhiều index thông thường **không tự xuyên qua ranh giới cluster**. Cần cấu hình **remote cluster** cho cluster nhận request, rồi dùng tên remote alias làm tiền tố.

Ví dụ trên cluster hiện tại đã kết nối tới remote cluster tên `archive`:

```http
GET /archive:products-2024/_search
{
  "query": {
    "match": {
      "name": "tai nghe"
    }
  }
}
```

Dấu `:` trong `archive:products-2024` phân biệt:

- `archive`: tên remote cluster **trong cấu hình của cluster hiện tại**.
- `products-2024`: index ở cluster từ xa.

Đây vẫn là `_search` và có thể dùng Query DSL thông thường, trong giới hạn tính năng và tương thích phiên bản giữa các cluster.

### 6.1. Kết hợp dữ liệu cục bộ và từ xa

```http
GET /products-2026,archive:products-2024/_search
{
  "size": 10,
  "track_total_hits": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe chống ồn" } }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  },
  "sort": [
    { "_score": "desc" }
  ]
}
```

Request tìm trên `products-2026` cục bộ và `products-2024` thuộc `archive`. Nếu có nhiều remote cluster đã cấu hình, danh sách đích có thể gồm các tiền tố khác nhau:

```http
GET /products-2026,archive:products-2024,region-west:products-2026/_search
```

Điều này hữu ích khi doanh nghiệp vận hành dữ liệu theo **khu vực địa lý, bộ phận, môi trường** hoặc lưu trữ lịch sử bằng nhiều cụm độc lập.

### 6.2. Điều kiện cần có trước khi CCS hoạt động

1. Cluster gửi request được cấu hình nhận biết remote alias, ví dụ `archive`.
2. Các endpoint giữa cluster kết nối được qua mạng và chế độ kết nối remote phù hợp (chẳng hạn **sniff** hoặc **proxy**, tùy hệ thống).
3. Bảo mật liên cluster được triển khai đúng cơ chế phiên bản đang sử dụng: xác thực, TLS, chứng chỉ/API key hoặc mô hình trust phù hợp và phân quyền dữ liệu.
4. Phiên bản và tính năng giữa các cluster tương thích theo yêu cầu của Elasticsearch.
5. Index đích tồn tại và người dùng/ứng dụng được cấp quyền cần thiết.

Không tự ý mở cổng transport hoặc vô hiệu hóa bảo mật của remote cluster. Cơ chế kết nối và chi tiết quyền truy cập thay đổi theo kiến trúc Elasticsearch triển khai; cần thực hiện phần thiết lập theo tài liệu vận hành của phiên bản đang dùng.

Kiểm tra trạng thái remote cluster từ cluster hiện tại:

```http
GET /_remote/info
```

Phản hồi cho biết thông tin cấu hình/kết nối của các remote cluster đã đăng ký. Nếu `archive` không xuất hiện, sai tên hoặc không kết nối được, truy vấn `archive:...` sẽ không có điều kiện thực thi như mong đợi. Việc một remote alias đã được đăng ký **chưa bảo đảm** mọi index trên remote đều đọc được: quyền truy cập và trạng thái shard vẫn phải phù hợp.

### 6.3. Một request CCS được phối hợp như thế nào?

Ở mức khái quát:

```mermaid
sequenceDiagram
    participant App as Search client
    participant Local as Local coordinating node
    participant LS as Local shard
    participant Remote as Remote cluster
    participant RS as Remote shard
    App->>Local: GET /products-2026,archive:products-2024/_search
    Local->>LS: Query các shard local
    Local->>Remote: Gửi phần truy vấn remote
    Remote->>RS: Thực thi trên remote shard
    RS-->>Remote: Kết quả từng shard
    Remote-->>Local: Kết quả remote
    LS-->>Local: Kết quả local
    Local-->>App: Gộp hits, aggregations, trạng thái cluster
```

Cách tối ưu số lượt mạng và phối hợp tìm kiếm cụ thể phụ thuộc cấu hình CCS, loại truy vấn và phiên bản. Luồng trên cho thấy vì sao truy vấn liên cluster có thêm **độ trễ mạng và điểm lỗi độc lập** so với truy vấn nhiều index trong một cluster.

### 6.4. Nhận diện nguồn cluster trong kết quả

Với CCS, các hit từ xa có thể thể hiện `_index` theo dạng gồm tên remote cluster, ví dụ `archive:products-2024`, còn hit cục bộ mang tên index cục bộ. Cần kiểm tra phản hồi thực tế theo phiên bản sử dụng và giữ nguồn cluster khi ánh xạ sang đối tượng của ứng dụng.

Một ứng dụng gộp nhiều cluster không nên xem mỗi `_id` là khóa duy nhất toàn hệ thống. Định danh an toàn về mặt nghiệp vụ cần có **cluster/source + index + document ID** hoặc một ID chuẩn hóa do ứng dụng quản lý.

## 7. Kết quả một phần và trạng thái lỗi ở ranh giới cluster

Các dạng lỗi thường gặp trong CCS:

- Remote cluster ngắt kết nối, không tìm thấy qua mạng hoặc quá thời gian chờ.
- Remote cluster còn sống nhưng index không tồn tại hoặc thiếu quyền truy cập.
- Có shard failed do lỗi truy vấn, mapping, thiếu tài nguyên hoặc node.
- Cluster chỉ trả được một phần dữ liệu vì remote không khả dụng và cấu hình cho phép bỏ qua.

Khi CCS thành công hoặc được xử lý theo chính sách bỏ qua remote, phản hồi tìm kiếm có thể chứa metadata `_clusters` cho biết số cluster được tham gia, thành công, bỏ qua hoặc thất bại; ngoài ra có `_shards` về trạng thái shard. Ví dụ cấu trúc minh họa:

```json
{
  "_clusters": {
    "total": 2,
    "successful": 1,
    "skipped": 1,
    "running": 0,
    "partial": 0,
    "failed": 0
  },
  "_shards": {
    "total": 5,
    "successful": 5,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "hits": []
  }
}
```

Đây chỉ là một mô hình phản hồi rút gọn, không phải giá trị được bảo đảm trong lab. Metadata và trạng thái chi tiết có thể khác giữa các phiên bản hoặc cấu hình CCS.

**Quy tắc thực tế:** HTTP thành công và có `hits` **không đủ** để kết luận mọi cluster mục tiêu đã tham gia. Ứng dụng cần phân biệt:

- **Thành công đầy đủ:** tất cả nguồn bắt buộc đã phản hồi hợp lệ.
- **Thành công một phần:** dữ liệu từ một số nguồn có thể thiếu nhưng trải nghiệm cho phép tiếp tục; phải có nhãn hiển thị/trạng thái tương ứng nếu ảnh hưởng quyết định người dùng.
- **Thất bại:** remote bắt buộc không khả dụng, lỗi quyền truy cập hoặc truy vấn không thể thực hiện.

### 7.1. Chính sách `skip_unavailable`

Remote cluster có tùy chọn `skip_unavailable` để điều khiển cách xử lý khi **cluster từ xa không khả dụng**. Khi chính sách cho phép bỏ qua, một truy vấn có thể tiếp tục với các cluster còn sẵn sàng; khi không cho phép, sự cố remote có thể làm toàn bộ CCS thất bại.

Đừng phụ thuộc vào **giá trị mặc định** của tùy chọn này mà không kiểm tra phiên bản và cấu hình đang chạy. Với nghiệp vụ thống kê, kiểm toán hoặc báo cáo tài chính, bỏ qua nguồn có thể tạo kết quả sai lệch nghiêm trọng dù request không báo HTTP lỗi. Với màn hình gợi ý ít quan trọng, trả kết quả cục bộ và thông báo thiếu dữ liệu remote đôi khi phù hợp hơn.

### 7.2. Metadata về lỗi của shard cũng quan trọng

Ngay cả trong một cluster, nếu policy cho phép **partial search results**, response có thể chứa hits khi có shard bị lỗi. Kiểm tra `_shards.failed`, chi tiết `failures` (nếu có), trạng thái CCS và các cờ kiểm soát lỗi thay vì chỉ nhìn `hits.hits`.

Khi một cluster hoặc shard mất kết nối, retry không thể được quyết định đơn giản bằng “gửi lại ngay”: cần đặt timeout, backoff, giới hạn số lần thử lại và tránh tăng tải lên các node đang phục hồi.

## 8. Cross-Cluster Search khác Cross-Cluster Replication thế nào?

Hai khái niệm dễ bị nhầm vì đều dùng chữ “cross-cluster”.

| Khía cạnh | Cross-Cluster Search (CCS) | Cross-Cluster Replication (CCR) |
| --- | --- | --- |
| Mục đích | Truy vấn dữ liệu trên cluster từ xa | Sao chép chỉ mục từ leader sang follower cluster |
| Dữ liệu | Đọc từ cluster chứa dữ liệu vào thời điểm truy vấn | Có bản dữ liệu follower theo cơ chế replication |
| Phụ thuộc khi đọc | Phụ thuộc đường kết nối và trạng thái remote mục tiêu | Truy vấn follower nội bộ có thể không cần liên lạc leader ngay lúc đọc, nếu dữ liệu đã được sao chép |
| Độ trễ | Có thêm round-trip, fan-out và latency mạng | Có độ trễ replication và chi phí lưu trữ bản sao |
| Trường hợp dùng | Tìm kiếm hợp nhất giữa vùng, cluster nghiệp vụ và archive | Phục vụ đọc gần người dùng, kế hoạch DR, bản sao dữ liệu giữa cluster |
| Tính toàn vẹn | Không tạo giao dịch xuyên cluster | Không biến hai cluster thành một cơ sở dữ liệu giao dịch đồng bộ |

CCR có điều kiện hỗ trợ, quyền và yêu cầu giấy phép/tính năng riêng tùy phiên bản, cấu hình triển khai. Có thể kết hợp CCS và CCR trong một kiến trúc lớn, nhưng phải rõ **nơi dữ liệu gốc nằm, nơi dữ liệu bản sao nằm và ai chịu trách nhiệm khi đồng bộ trễ**.

Một tùy chọn khác là **index lại dữ liệu vào một cluster tìm kiếm tập trung**, sau đó tìm nhiều index nội bộ. Phương án này giảm phụ thuộc mạng khi đọc nhưng tăng chi phí pipeline đồng bộ, lưu trữ và độ trễ cập nhật.

## 9. Đối chiếu ba phạm vi với một ví dụ thống nhất

Giả sử có ba kho dữ liệu:

| Nguồn | Vị trí | Đích Elasticsearch | Dữ liệu dự kiến |
| --- | --- | --- | --- |
| Kho hiện tại | Cluster local | `products-2026` | Sản phẩm mới |
| Kho lịch sử gần | Cluster local | `products-2025` | Sản phẩm năm trước |
| Kho lưu trữ | Remote cluster `archive` | `products-2024` | Sản phẩm cũ hơn |

Cùng một từ khóa “tai nghe”, cách truy vấn khác nhau:

**A. Một index**

```http
GET /products-2026/_search
{
  "query": { "match": { "name": "tai nghe" } },
  "size": 10
}
```

Chỉ xét `products-2026` trong cluster hiện tại.

**B. Nhiều index, một cluster**

```http
GET /products-2025,products-2026/_search
{
  "query": { "match": { "name": "tai nghe" } },
  "size": 10
}
```

Xét hai index local và hợp nhất hits thành một phản hồi tìm kiếm.

**C. Nhiều cluster**

```http
GET /products-2025,products-2026,archive:products-2024/_search
{
  "query": { "match": { "name": "tai nghe" } },
  "size": 10
}
```

Xét hai index local và một index trên remote cluster. Cần chú ý thêm kết nối, quyền truy cập, tương thích schema và khả năng thiếu dữ liệu remote.

**Ba lệnh không nhất thiết trả cùng số kết quả, tổng số document hay top 10**. Mở rộng phạm vi thay đổi tập tài liệu ứng viên, thống kê relevance và tập aggregation. Nếu chỉ cần đếm chính xác số hits thay vì xem top hits, cân nhắc API và thiết lập phù hợp với yêu cầu; khi tìm bằng `_search`, `track_total_hits` có thể giúp yêu cầu đếm chính xác hơn nhưng cũng tăng chi phí.

## 10. Khác biệt giữa multi-index search và Multi Search API

Hai khái niệm rất dễ nhầm:

| Cách gọi | Ví dụ | Số truy vấn logic | Phản hồi |
| --- | --- | --- | --- |
| Search trên nhiều index | `GET /a,b/_search` | Một Query DSL chạy trên hai đích | Một đối tượng `hits` / `aggregations` |
| Multi Search API | `POST /_msearch` | Nhiều search body độc lập trong NDJSON | Mảng `responses[]`, mỗi phần tử ứng với một search |
| CCS | `GET /a,remote:b/_search` | Một Query DSL có đích ở nhiều cluster | Kết quả search gộp và metadata liên cluster |

Một `_msearch` có thể bao gồm nhiều truy vấn hướng đến cùng index hoặc những index khác nhau. Tùy phiên bản và quyền truy cập, các search con còn có thể đặt remote target. Tuy nhiên, **msearch không có nghĩa mặc định là tìm kiếm nhiều cluster**.

Ví dụ một Multi Search trả hai kết quả độc lập:

```http
POST /_msearch
{"index":"products-2026"}
{"query":{"match":{"name":"tai nghe"}},"size":5}
{"index":"products-2025"}
{"query":{"term":{"category":"audio"}},"size":0,"aggs":{"by_category":{"terms":{"field":"category"}}}}
```

Đây là **NDJSON**, không phải JSON object thông thường: mỗi dòng là một object, các cặp header/body theo thứ tự và dòng cuối phải có newline. Response có `responses[0]`, `responses[1]`. Trong khi đó `GET /products-2025,products-2026/_search` trả một bảng hits chung, có thể cần chuẩn hóa relevance qua các nguồn.

## 11. Hiệu năng và tính nhất quán thay đổi thế nào theo ranh giới?

### 11.1. Độ trễ và tài nguyên

| Yếu tố | Một index | Nhiều index local | Nhiều cluster |
| --- | --- | --- | --- |
| Số shard fan-out | Theo shard của một index | Tăng theo các index được chọn | Gồm shard local và remote |
| Chi phí điều phối | Trong cluster | Hợp nhất nhiều shard/index | Thêm điều phối liên cluster và mạng |
| Tác động của mapping khác nhau | Thường đồng nhất trong một index | Phải đối chiếu giữa index | Phải đối chiếu cả cluster |
| Độ trễ mạng | Chủ yếu nội cluster | Chủ yếu nội cluster | Có thêm kết nối WAN/LAN giữa cluster |
| Lỗi nguồn | Node/shard/index | Nhiều index/shard | Cả lỗi remote cluster và kết nối |
| Quản trị bảo mật | Quyền với index local | Quyền cho nhiều index | Quyền local và remote, kết nối và trust |

Không thể kết luận CCS **luôn chậm hơn** mọi truy vấn local: tổng latency còn phụ thuộc số shard, kích thước dữ liệu, tải, cache, topology và cách lập index. Nhưng CCS có **thêm các thành phần cần đo** và các failure mode từ mạng/cluster từ xa.

### 11.2. Lưu ý với pagination và top hits

Phân trang kiểu `from + size` rất sâu có thể buộc các shard và coordinator giữ nhiều ứng viên; khi fan-out lớn, chi phí càng đáng kể. Với danh sách dài, có thể nghiên cứu `search_after` và point-in-time (PIT) **trong phạm vi được phiên bản/API hỗ trợ**, đồng thời dùng sort ổn định và kiểm thử khi document thay đổi.

Trong trường hợp nhiều cluster, cần kiểm tra ràng buộc PIT/CCS và client cụ thể trước khi áp dụng; không mặc định mọi cách phân trang của một index đều hoạt động như nhau trên CCS.

### 11.3. Không có một snapshot giao dịch xuyên mọi index/cluster

Các search có thể đọc trạng thái **near real-time** đã refresh ở từng shard. Khi nhiều nguồn được hợp nhất, một yêu cầu tìm kiếm **không biến hệ thống thành một giao dịch ACID nhất quán trên mọi index hoặc cluster**. Một sản phẩm vừa được cập nhật ở cluster A nhưng chưa được đồng bộ sang cluster B có thể cho kết quả lệch.

Đối với báo cáo có yêu cầu chính xác tại cùng thời điểm, cần xác định rõ thời điểm chốt dữ liệu, độ trễ replication, cách ghi nhận phiên bản, giao thức ingest và việc kiểm tra lại dữ liệu nguồn trước khi ra quyết định nghiệp vụ.

### 11.4. Đặt timeout và giới hạn công việc

Tùy yêu cầu, cân nhắc `timeout` của search, giới hạn `size`, cắt giảm tập index qua wildcard/alias được thiết kế tốt, chọn shard qua routing khi phù hợp và giới hạn concurrency. Dùng `profile` để phân tích truy vấn thử nghiệm; profiling có overhead, không phải công cụ bật liên tục cho mọi request production.

Một điều kiện filter đúng và phép aggregation gọn có thể đem lại cải thiện lớn hơn việc tạo thêm node nếu vấn đề gốc nằm ở truy vấn.

## 12. Bảo mật và ranh giới dữ liệu

Phạm vi tìm kiếm chính là phạm vi dữ liệu mà một identity có thể yêu cầu. Khi mở rộng từ một index lên nhiều index/cluster:

- **Quyền truy cập:** tài khoản/role phải có quyền với từng index, data stream hoặc nguồn remote cần truy vấn. Không cấp wildcard `*` rộng hơn nhu cầu thực tế.
- **Kết nối liên cluster:** cấu hình trust, xác thực và TLS theo cơ chế hỗ trợ của phiên bản; bảo vệ khóa và chứng chỉ. Không ghi credentials vào ví dụ, log hoặc URL.
- **Vùng dữ liệu:** CCS có thể đưa nội dung truy vấn và kết quả qua ranh giới khu vực/đơn vị; phải xét yêu cầu lưu trú dữ liệu, kiểm toán và hạn chế thông tin nhạy cảm.
- **Alias filter:** tiện cho tổ chức dữ liệu, nhưng không thay thế kiểm soát truy cập bảo mật.
- **Tính đủ của dữ liệu:** nếu remote bị bỏ qua, báo cáo/counter không được trình bày như tổng số toàn hệ thống.

Nếu ứng dụng hiển thị kết quả gộp từ nhiều cluster của các đội khác nhau, nên hiển thị rõ nguồn khi người dùng cần truy vết, kiểm toán hoặc thao tác tiếp trên document.

## 13. API kiểm tra và quy trình chẩn đoán

| API | Dùng khi nào | Câu hỏi giúp trả lời |
| --- | --- | --- |
| `GET /_resolve/index/products-*` | Trước khi tìm bằng wildcard hoặc alias | Biểu thức đích được phân giải thành những index nào? |
| `GET /_alias/products-read` | Kiểm tra một alias | Alias đang trỏ đến những index nào? |
| `GET /products-2025,products-2026/_field_caps?fields=name,price` | Trước khi tìm/aggregate nhiều index | Kiểu và khả năng sử dụng field có nhất quán không? |
| `GET /_cat/indices/products-*?v` | Quan sát index local | Index nào hiện tồn tại? |
| `GET /_cat/shards/products-*?v` | Điều tra fan-out và phân bổ | Dữ liệu được chia vào những shard/node nào? |
| `GET /_remote/info` | Trước khi dùng CCS | Remote alias nào đã cấu hình và trạng thái ra sao? |
| `GET /_cluster/health?pretty` | Khi truy vấn chậm/lỗi shard | Cluster local có vấn đề phân bổ không? |
| `GET /products-2026/_search?profile=true` | Tìm nguyên nhân truy vấn chậm trong lab | Phần nào của query tốn thời gian trên shard? |

**Quy trình chẩn đoán đề xuất:**

1. **Xác nhận đích:** tên index/alias/remote alias có đúng không? Wildcard có chọn thừa hoặc thiếu index không?
2. **Xác nhận quyền:** identity có quyền đọc tất cả nguồn mục tiêu không?
3. **Kiểm tra mapping:** dùng `_field_caps`, kiểm tra analyzer và định dạng số/ngày.
4. **Kiểm tra cluster/shard:** xem health, trạng thái node, shard failed/unassigned; với CCS xem `_remote/info` và metadata `_clusters`.
5. **Đo thời gian:** so sánh truy vấn cùng body lần lượt trên một index, nhiều index local, rồi CCS; ghi số shard, latency, kích thước kết quả và tỷ lệ lỗi.
6. **Kiểm tra tính đầy đủ:** so sánh kết quả với phạm vi nghiệp vụ thực; làm rõ có nguồn bị skip hoặc dữ liệu đồng bộ trễ không.

Không nên đo hiệu năng bằng cách so sánh ba request có query, bộ lọc, dữ liệu hoặc kích thước tập kết quả khác nhau mà không ghi nhận những yếu tố đó.

## 14. Các quyết định thiết kế thường gặp

### Kịch bản A: tìm sản phẩm hiện hành trên một cluster

**Yêu cầu:** Người dùng chỉ thấy hàng còn bán; dữ liệu giao dịch nằm trên CSDL nghiệp vụ, Elasticsearch là nơi phục vụ tìm kiếm.

**Đề xuất:** Duy trì một alias như `products-live` trỏ tới index hiện hành; ứng dụng gọi `GET /products-live/_search`. Khi đổi index, cập nhật alias trong quy trình triển khai. Giá/tồn kho quan trọng cần được xác nhận lại với nguồn giao dịch trước khi chốt đơn.

**Vì sao:** Bề mặt tìm kiếm ổn định và phạm vi rõ ràng, ứng dụng không cần hard-code thế hệ index mới.

### Kịch bản B: truy vấn nhật ký nhiều ngày

**Yêu cầu:** Tra log ứng dụng theo thời gian trên nhiều backing index.

**Đề xuất:** Dùng data stream hoặc chiến lược index theo thời gian, luôn lọc khoảng `@timestamp` phù hợp; tránh wildcard chọn mọi index từ trước đến nay nếu người dùng chỉ cần 24 giờ gần nhất.

**Vì sao:** Giảm lượng shard cần xét nếu hệ thống có cơ chế chọn shard và thời gian, đồng thời giúp giải thích phạm vi dữ liệu.

### Kịch bản C: nhiều vùng vận hành cluster độc lập

**Yêu cầu:** Giao diện quản trị có chế độ xem hợp nhất dữ liệu ở từng vùng.

**Đề xuất:** Cân nhắc CCS, cấu hình remote cluster và role riêng, xác định cluster nào là bắt buộc, hiển thị trạng thái thiếu nguồn nếu có. Đo network latency, xung đột schema, khả năng truy vấn khi một vùng mất kết nối.

**Vì sao:** CCS phục vụ federation ở thời điểm đọc mà không nhất thiết sao chép toàn bộ dữ liệu về một nơi. Nếu latency mạng và yêu cầu offline là vấn đề lớn, nghiên cứu phương án replication hoặc ingest tập trung.

### Kịch bản D: hai sản phẩm có cùng `_id` ở hai index

**Yêu cầu:** Giao diện kết quả có nút mở chi tiết sản phẩm.

**Đề xuất:** Khi tạo đường dẫn chi tiết, lưu định danh nguồn cùng ID. Trong nhiều cluster, cần thêm cluster/source hoặc chuẩn hóa ID nghiệp vụ độc lập.

**Vì sao:** `_id` chỉ là định danh document trong phạm vi index; dữ liệu gộp dễ trùng ID.

## 15. Bài tập thực hành và câu hỏi kiểm tra

### Bài tập 1 — Chọn phạm vi

Có ba index local `products-2024`, `products-2025`, `products-2026` và một cluster từ xa `archive` chứa `products-2023`.

Viết đường dẫn `_search` cho các nhu cầu:

1. Chỉ tìm danh mục hiện tại.
2. Tìm trên cả ba năm ở cluster hiện tại.
3. Tìm trên index hiện tại và năm 2023 ở cluster lưu trữ.
4. Tìm trên một alias `products-read` được cấu hình trỏ ba index local.

**Gợi ý:** lần lượt dùng index rõ tên, danh sách index hoặc wildcard, tiền tố `archive:` và tên alias. Giải thích cluster nào cần còn hoạt động trong mỗi trường hợp.

### Bài tập 2 — Phát hiện rủi ro mapping

Index `products-2025` có `price` kiểu `long`, `category` kiểu `keyword`; index `products-2026` có `price` kiểu `keyword`, `category` kiểu `text`.

Hãy trả lời:

- Truy vấn `range` với `price` trên cả hai index có nguy cơ gì?
- Có thể dùng `terms aggregation` trên `category` như nhau không?
- API nào giúp kiểm tra khả năng của field trước khi triển khai?
- Nên chuẩn hóa mapping/analyzer thế nào nếu hai index cần hợp nhất vào một UI?

### Bài tập 3 — Tính đủ của kết quả CCS

Ứng dụng gửi:

```http
GET /products-2026,archive:products-2024/_search
{
  "size": 10,
  "query": { "match_all": {} }
}
```

Giả sử remote cluster `archive` tạm thời không thể truy cập và chính sách hiện tại cho phép bỏ qua cluster ấy.

- Một response HTTP thành công có chứng minh đủ dữ liệu hai cluster không?
- Trường phản hồi nào cho biết tình trạng thực thi liên cluster?
- UI báo cáo tổng số sản phẩm toàn hệ thống nên hiển thị thế nào khi thiếu nguồn?
- Nếu `archive` là nguồn bắt buộc, cần thay đổi nguyên tắc xử lý lỗi ra sao?

### Bài tập 4 — Đánh giá hiệu năng

Trên môi trường kiểm thử phù hợp, chạy cùng một Query DSL trên một index, hai index local và một phạm vi có remote cluster. Ghi lại:

| Thử nghiệm | Số index mục tiêu | Số shard thực thi | Thời gian | Shard/cluster lỗi | Kết luận |
| --- | ---: | ---: | ---: | --- | --- |
| Một index | … | … | … | … | … |
| Hai index local | … | … | … | … | … |
| CCS | … | … | … | … | … |

Dùng số liệu thực thu được. Nếu chưa có remote cluster, không cần tạo cluster mới để hoàn thành phần lý thuyết; nêu điều kiện cần bổ sung để có thể đo CCS.

### Câu hỏi ghi nhớ

1. Một index chia 10 shard là tìm trên một hay mười index? Vì sao?
2. `GET /a,b/_search` khác `POST /_msearch` ở mức kết quả logic thế nào?
3. Alias index và alias remote cluster khác nhau ở đâu?
4. Khi tìm trên nhiều index có mapping khác nhau, `_field_caps` giúp nhận diện điều gì?
5. Vì sao điểm `_score` và aggregation có thể khó so sánh khi dữ liệu phân tán ở nhiều nguồn?
6. Tại sao replica của một index không tương đương một remote cluster độc lập?
7. CCS có tự đồng bộ dữ liệu từ remote về local không?
8. Làm sao nhận biết trường hợp “thành công một phần” khi một remote cluster không khả dụng?

**Ghi nhớ:** ranh giới của `_search` được quyết định bởi **đích trong đường dẫn và cấu hình cluster**. Tìm một index, nhiều index local và nhiều cluster đều có thể dùng Query DSL, nhưng khác nhau ở nơi dữ liệu được đọc, cách phối hợp shard, độ tin cậy của kết quả, yêu cầu schema, hiệu năng và bảo mật. Chọn phạm vi từ nhu cầu dữ liệu trước, sau đó mới điều chỉnh query và tối ưu tài nguyên.

# Kiểm tra phiên bản, trạng thái cluster và dữ liệu mẫu

## Mục tiêu bài học

Trong chương **Môi trường** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, trước khi học mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard hay kết nối Java/Spring Data Elasticsearch, cần có một môi trường có thể kiểm tra bằng bằng chứng cụ thể.

Hoàn thành bài này, bạn có thể:

1. Kết nối đúng Elasticsearch cluster và đọc phiên bản Elasticsearch, Lucene, thông tin node bằng REST API.
2. Giải thích trạng thái `green`, `yellow`, `red`; đọc các chỉ số shard và nhận biết vì sao cluster có thể `yellow` trong môi trường một node.
3. Kiểm tra một index có tồn tại, mapping/settings của nó và số document đã lập chỉ mục.
4. Tạo một index thực hành và nạp bộ document có kết quả kiểm tra dự đoán được.
5. Xác minh dữ liệu bằng `_count`, `_search`, `_mapping`, `_cat/shards` và một aggregation đơn giản.
6. Khoanh vùng các lỗi kết nối, phân quyền, refresh, shard và dữ liệu mẫu thường gặp.

**Phạm vi:** các thao tác trong bài hướng đến một cluster thực hành mà bạn được phép truy cập và tạo index. Tên index dùng xuyên suốt là `es-lab-products-v1`; có thể thay bằng một tên riêng nếu cluster đã có index đó. Những lệnh `GET` là thao tác quan sát. Lệnh `PUT`/`POST` sẽ thay đổi dữ liệu trong index thực hành.

## 1. Xác định địa chỉ truy cập và công cụ thực hành

Elasticsearch cung cấp API HTTP(S), thường ở cổng `9200`. Địa chỉ, cơ chế xác thực và chứng chỉ phụ thuộc cách cài đặt: local, Docker, máy ảo hay dịch vụ được quản lý. Ví dụ:

| Môi trường | Địa chỉ minh họa | Điều cần kiểm tra |
|---|---|---|
| Elasticsearch chạy cục bộ có TLS | `https://localhost:9200` | HTTP CA certificate, tài khoản hoặc API key |
| Elasticsearch cục bộ chủ động tắt TLS | `http://localhost:9200` | Chỉ dùng cấu hình này khi môi trường thực tế cho phép |
| Container có publish cổng tới máy host | `https://localhost:9200` hoặc địa chỉ đã ánh xạ | Port mapping và cấu hình HTTP/TLS của container |
| Cluster trên máy khác | `https://es.example.internal:9200` | DNS, mạng, tường lửa, TLS và quyền truy cập |
| Dịch vụ Elasticsearch được quản lý | Endpoint HTTPS do nhà cung cấp cấp | CA/trust, token/API key và quyền tương ứng |

Bài dùng cú pháp của **Kibana Dev Tools → Console** để các lệnh có thể chạy tuần tự, ví dụ:

```http
GET /
```

Trong Console, URL cơ sở và xác thực thường được xử lý bởi môi trường Kibana đã kết nối với Elasticsearch. Nếu sử dụng HTTP client khác, phải ghép đường dẫn vào endpoint đầy đủ và cung cấp xác thực theo cấu hình.

Ví dụ với `curl` khi cluster local dùng HTTPS và basic authentication:

```bash
curl --cacert /path/to/http_ca.crt --user elastic https://localhost:9200/
```

`curl` sẽ yêu cầu nhập mật khẩu nếu không được truyền sẵn. Hãy thay đường dẫn CA certificate, username và endpoint theo cluster thực tế. Tài khoản `elastic` chỉ là ví dụ của môi trường có user này; trong ứng dụng nên dùng danh tính có quyền phù hợp. Không đưa mật khẩu hoặc API key vào tài liệu mẫu, lịch sử lệnh hay repository.

Trên Windows PowerShell 5.1, lệnh `curl` có thể là alias của `Invoke-WebRequest`; khi muốn chạy chương trình cURL thật, dùng `curl.exe`. Cú pháp `GET /...` trong Dev Tools không phụ thuộc hệ điều hành và được ưu tiên trong phần còn lại.

### Kiểm tra kết nối đầu tiên

```http
GET /
```

Phản hồi thành công thường chứa các thông tin dạng:

```json
{
  "name": "es-node-1",
  "cluster_name": "learning-cluster",
  "cluster_uuid": "...",
  "version": {
    "number": "<phiên bản đang chạy>",
    "lucene_version": "<phiên bản Lucene tương ứng>"
  },
  "tagline": "You Know, for Search"
}
```

Đây là **mẫu minh họa các trường cần đọc**, không phải JSON được dùng làm dữ liệu đầu vào. Giá trị `name`, `cluster_name`, `cluster_uuid` và thông tin phiên bản thực tế phải lấy từ chính phản hồi của cluster; cấu trúc chi tiết có thể khác giữa các bản phát hành.

Nếu nhận được mã HTTP `401`, vấn đề trước tiên là xác thực; mã `403` thường nghĩa là danh tính đã được xác thực nhưng chưa có quyền cho API hoặc tài nguyên cụ thể. Nếu kết nối bị từ chối hoặc lỗi TLS, hãy kiểm tra endpoint, trạng thái tiến trình và cấu hình chứng chỉ trước khi kiểm tra truy vấn dữ liệu.

## 2. Kiểm tra phiên bản Elasticsearch và Lucene

### 2.1. Đọc phiên bản cluster thông qua root endpoint

```http
GET /
```

Các trường đáng quan tâm:

- `version.number`: phiên bản Elasticsearch mà endpoint công bố. Ghi lại để đối chiếu tài liệu, API và client tương ứng.
- `version.lucene_version`: phiên bản Apache Lucene mà Elasticsearch đang sử dụng, nếu phiên bản hiện tại có công bố trường này.
- `cluster_name` và `cluster_uuid`: nhận diện cluster để tránh thực hành nhầm môi trường.
- `name`: tên node đã trả lời yêu cầu, không phải danh sách mọi node trong cluster.

Không suy luận phiên bản từ giao diện Kibana, tag Docker hoặc phiên bản thư viện Java đang cài. Những giá trị đó có thể khác với phiên bản dịch vụ Elasticsearch thực sự đang chạy.

### 2.2. Xem phiên bản và vai trò của các node

```http
GET /_nodes?filter_path=cluster_name,nodes.*.name,nodes.*.version,nodes.*.roles
```

API `_nodes` cung cấp thông tin cho từng node. `filter_path` chỉ thu hẹp trường được hiển thị để dễ quan sát. Trên cluster nhiều node, so sánh `version` của từng node; sự khác nhau đôi khi có thể xảy ra trong một quy trình rolling upgrade có kiểm soát. Nếu thấy version hỗn hợp ngoài thời điểm bảo trì, cần xác minh kế hoạch nâng cấp và tính tương thích theo tài liệu của đúng phiên bản.

Có thể xem tóm tắt dạng bảng:

```http
GET /_cat/nodes?v=true
```

Trong bảng `_cat/nodes`, các cột như `name`, `ip`, `roles`, `heap.percent`, `ram.percent` và `cpu` giúp quan sát nhanh các node và tài nguyên. Tên/cột có thể thay đổi theo phiên bản và tham số `h`; `_cat` thiết kế cho người đọc, còn chương trình tích hợp nên ưu tiên JSON API có cấu trúc ổn định hơn.

**Cách ghi nhận:** ghi version từ `GET /`, danh sách node/version từ `GET /_nodes`, và cluster name/UUID. Đây là bộ thông tin tối thiểu khi đối chiếu hướng dẫn cài đặt, plugin, Java client hoặc Spring Data Elasticsearch về sau.

## 3. Kiểm tra trạng thái sức khỏe cluster

### 3.1. Đọc `_cluster/health`

```http
GET /_cluster/health
```

Những trường thường thấy:

| Trường | Ý nghĩa cần hiểu |
|---|---|
| `cluster_name` | Tên cluster đang truy cập |
| `status` | Tình trạng phân bổ primary/replica shard: `green`, `yellow`, `red` |
| `number_of_nodes` | Số node thuộc cluster |
| `number_of_data_nodes` | Số node có vai trò chứa dữ liệu |
| `active_primary_shards` | Số primary shard đang hoạt động |
| `active_shards` | Tổng số shard copy đang hoạt động, gồm primary và replica |
| `unassigned_shards` | Số shard copy chưa được phân bổ |
| `initializing_shards` | Shard đang ở giai đoạn khởi tạo |
| `relocating_shards` | Shard đang được di chuyển |
| `timed_out` | API health có bị timeout khi chờ điều kiện được yêu cầu hay không |

### 3.2. Diễn giải ba mức trạng thái

| Trạng thái | Ý nghĩa | Hướng xử lý |
|---|---|---|
| **`green`** | Tất cả primary và replica shard cần thiết đều được phân bổ | Cluster có đủ điều kiện phân bổ shard; vẫn cần kiểm thử truy vấn và tài nguyên |
| **`yellow`** | Mọi primary shard hoạt động nhưng có ít nhất một replica shard chưa được phân bổ | Xem shard nào chưa được phân bổ, số node, cấu hình replica và điều kiện cấp phát |
| **`red`** | Có ít nhất một primary shard chưa hoạt động | Có thể không truy cập được một phần dữ liệu; cần kiểm tra allocation và tình trạng node |

`green` phản ánh shard allocation, **không tự động đảm bảo** truy vấn nhanh, dữ liệu đúng, quyền truy cập đầy đủ hay dung lượng đĩa an toàn. `yellow` cũng không có nghĩa tất cả tìm kiếm đều thất bại: primary shard vẫn hoạt động, nhưng khả năng dự phòng của một số phân vùng chưa đầy đủ.

#### Tình huống hay gặp: cluster chỉ có một node

Nếu một index có **1 primary shard + 1 replica**, Elasticsearch không thể đặt primary và replica copy của cùng shard trên đúng một node. Vì thế, môi trường một node thường có replica unassigned và `yellow`, dù primary vẫn phục vụ truy vấn.

Với một **index thực hành độc lập** trên cluster một node, có thể chủ động cấu hình `number_of_replicas: 0` để index đó có khả năng đạt `green`. Đây là lựa chọn cho phòng lab; khi triển khai production cần thiết kế replica theo yêu cầu chịu lỗi và số node. Cần phân biệt health **toàn cluster** và health **riêng index**: một index mẫu `green` không làm toàn cluster `green` nếu index khác vẫn có shard chưa phân bổ.

### 3.3. Quan sát shard và health của index

```http
GET /_cat/indices?v=true
GET /_cat/shards?v=true
```

Để xem một index cụ thể sau khi tạo ở phần tiếp theo:

```http
GET /_cluster/health/es-lab-products-v1
GET /_cat/shards/es-lab-products-v1?v=true
```

Các cột như `prirep` (`p` là primary, `r` là replica), `state`, `docs` và `node` giúp biết copy nào đang nằm trên node nào. Nếu cluster đang di chuyển hoặc khởi tạo shard, con số có thể thay đổi trong thời gian quan sát.

Khi cần xác định nguyên nhân một shard không phân bổ, API `_cluster/allocation/explain` có thể cung cấp thông tin giải thích. Đây là bước chẩn đoán sâu hơn, chỉ sử dụng sau khi đã xác định shard bị unassigned từ health/cat APIs.

## 4. Kiểm tra môi trường trước khi tạo dữ liệu mẫu

Trước khi ghi thử, xác nhận những điểm sau:

1. `GET /` phản hồi với cluster name và phiên bản đúng dự kiến.
2. `GET /_cluster/health` cho thấy không có vấn đề primary shard ngoài phạm vi bạn đang xử lý; nếu status `red`, cần hiểu nguyên nhân trước khi thực hành.
3. Danh tính đang dùng có quyền tạo index, ghi document, đọc mapping và search trong namespace thực hành.
4. Kiểm tra tên `es-lab-products-v1` chưa trùng dữ liệu đang được sử dụng; nếu đã tồn tại, chọn tên lab riêng và thay nhất quán ở các ví dụ sau.

Kiểm tra index đã có hay chưa:

```http
HEAD /es-lab-products-v1
```

Thông thường, phản hồi HTTP `200` có nghĩa index tồn tại và `404` nghĩa là không tìm thấy index. Nếu danh tính bị giới hạn quyền hoặc hạ tầng có lớp proxy, mã trả về có thể phản ánh cả chính sách truy cập; đừng tự suy luận sự tồn tại từ lỗi phân quyền.

Có thể liệt kê index đang nhìn thấy với quyền hiện tại:

```http
GET /_cat/indices?v=true
```

Những ví dụ bên dưới giả định **chưa có** index `es-lab-products-v1` hoặc bạn đã đổi sang tên khác hoàn toàn mới.

## 5. Tạo index và mapping cho bộ dữ liệu mẫu

Ta dùng bộ document mô phỏng một cửa hàng sách kỹ thuật. Dữ liệu cố định giúp kiểm tra mapping, phân tích text, lọc, aggregation và sau này tích hợp Java/Spring Data Elasticsearch.

### 5.1. Thiết kế các trường

| Trường | Kiểu | Mục đích |
|---|---|---|
| `sku` | `keyword` | Mã sản phẩm: khớp chính xác, lọc |
| `title` | `text` + `title.keyword` | Tìm toàn văn theo tên và dùng giá trị đầy đủ khi cần |
| `description` | `text` | Tìm nội dung mô tả |
| `category` | `keyword` | Lọc và aggregation theo nhóm |
| `price_vnd` | `long` | Giá bằng VND, truy vấn khoảng hoặc sắp xếp |
| `in_stock` | `boolean` | Tình trạng còn hàng |
| `created_at` | `date` | Thử lọc/sắp xếp theo ngày |

Với `price_vnd`, dùng số nguyên để tránh hiểu nhầm làm tròn số thập phân của tiền. `title`/`description` dùng analyzer mặc định cho `text` nếu bạn không cấu hình thêm; việc tách từ tiếng Việt cần được kiểm chứng bằng `_analyze` trong các bài về analyzer.

### 5.2. Tạo index với một primary và không có replica cho lab một node

```http
PUT /es-lab-products-v1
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
      }
    }
  }
}
```

Phản hồi tạo thành công thường có `acknowledged: true` và thông tin index/shards. Nếu nhận `resource_already_exists_exception`, index cùng tên đã tồn tại; tránh xóa index không rõ chủ sở hữu. Hãy dùng tên index khác để tiếp tục bài thực hành.

Trong môi trường nhiều node hoặc production, không áp dụng máy móc cấu hình `number_of_replicas: 0` của ví dụ. Số primary và replica cần lựa chọn theo quy mô dữ liệu, tải và khả năng chịu lỗi.

### 5.3. Kiểm tra mapping và settings đã áp dụng

```http
GET /es-lab-products-v1/_mapping
GET /es-lab-products-v1/_settings
```

Xác nhận `sku` và `category` là `keyword`; `title` và `description` là `text`; `price_vnd` là `long`; có `title.keyword`; và phần `settings.index` có giá trị `number_of_shards`, `number_of_replicas` như đã tạo. API settings có thể trả thêm nhiều thông tin mặc định hoặc tự sinh; không cần khớp chính xác từng dòng JSON với request tạo index.

## 6. Nạp năm document mẫu bằng Bulk API

### 6.1. Dữ liệu thực hành

| ID | SKU | Tiêu đề | Category | Giá (VND) | Còn hàng |
|---|---|---|---|---:|---|
| `p01` | `ES-001` | Elasticsearch căn bản | search | 250.000 | Có |
| `p02` | `LC-002` | Lucene thực hành | search | 320.000 | Có |
| `p03` | `DB-003` | SQL thực chiến | database | 290.000 | Không |
| `p04` | `ES-004` | Elasticsearch nâng cao | search | 420.000 | Có |
| `p05` | `JV-005` | Java và Spring Data | application | 350.000 | Có |

Các mô tả/ngày tạo được điền trong lệnh Bulk bên dưới.

### 6.2. Gửi Bulk request

`_bulk` sử dụng định dạng **NDJSON**: một dòng action và một dòng document cho mỗi thao tác `index`. Không format lại mỗi document thành JSON nhiều dòng. Payload cần có ký tự xuống dòng kết thúc dòng cuối; Dev Tools hỗ trợ nhập nội dung Bulk như minh họa.

```http
POST /es-lab-products-v1/_bulk
{"index":{"_id":"p01"}}
{"sku":"ES-001","title":"Elasticsearch căn bản","description":"Nhập môn lập chỉ mục và tìm kiếm toàn văn bằng Elasticsearch","category":"search","price_vnd":250000,"in_stock":true,"created_at":"2026-09-12"}
{"index":{"_id":"p02"}}
{"sku":"LC-002","title":"Lucene thực hành","description":"Tìm hiểu analyzer, term và chỉ mục đảo trong Apache Lucene","category":"search","price_vnd":320000,"in_stock":true,"created_at":"2026-09-18"}
{"index":{"_id":"p03"}}
{"sku":"DB-003","title":"SQL thực chiến","description":"Truy vấn bảng quan hệ và tối ưu SQL","category":"database","price_vnd":290000,"in_stock":false,"created_at":"2026-10-01"}
{"index":{"_id":"p04"}}
{"sku":"ES-004","title":"Elasticsearch nâng cao","description":"Phân tích dữ liệu bằng aggregation và Query DSL trong Elasticsearch","category":"search","price_vnd":420000,"in_stock":true,"created_at":"2026-10-08"}
{"index":{"_id":"p05"}}
{"sku":"JV-005","title":"Java và Spring Data","description":"Kết nối ứng dụng Java với hệ thống tìm kiếm","category":"application","price_vnd":350000,"in_stock":true,"created_at":"2026-10-11"}

```

**Cần kiểm tra `errors` và từng `items[]` trong phản hồi Bulk.** HTTP `200` ở cấp request không đảm bảo mọi thao tác bên trong đều thành công; `errors: true` nghĩa là có item thất bại, cần đọc `items[].index.error`. Nếu chạy lại cùng 5 `_id` bằng thao tác `index`, các document có ID đó được ghi đè cập nhật, nên số document logic vẫn là 5 nếu index chỉ chứa bộ mẫu này và các item thành công.

### 6.3. Refresh để thấy dữ liệu trong search

```http
POST /es-lab-products-v1/_refresh
```

Elasticsearch tìm kiếm gần thời gian thực (**near real-time**). Ghi thành công không đồng nghĩa document mới luôn xuất hiện lập tức qua `_search`; refresh cho phép search thấy dữ liệu mới. Dùng refresh thủ công ở đây để dễ tái hiện bài lab, không nên mặc định làm sau từng document ở ứng dụng ghi tải cao.

Phân biệt một điểm quan trọng: `GET /es-lab-products-v1/_doc/p01` có thể thấy thay đổi mới thông qua cơ chế real-time GET ngay cả khi `_search` chưa thấy do refresh. Vì vậy, kiểm tra document theo ID và kiểm tra kết quả search trả lời hai câu hỏi khác nhau.

## 7. Xác minh số lượng, mapping và khả năng tìm kiếm

### 7.1. Đếm document

```http
GET /es-lab-products-v1/_count
```

Nếu tạo index mới và cả năm item thành công, kết quả mong đợi:

```json
{
  "count": 5,
  "_shards": {
    "total": 1,
    "successful": 1,
    "skipped": 0,
    "failed": 0
  }
}
```

Phần `_shards` là **mẫu minh họa** cho index có một primary shard đang phục vụ request; các chi tiết có thể thay đổi theo cluster. Giá trị cần kiểm tra là `count: 5` và `failed: 0`.

Đọc một document theo ID:

```http
GET /es-lab-products-v1/_doc/p01
```

Kiểm tra `found: true`, `_id: "p01"` và `_source.sku: "ES-001"`.

### 7.2. Search toàn văn

```http
GET /es-lab-products-v1/_search
{
  "size": 10,
  "_source": ["sku", "title", "category"],
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  }
}
```

Với mapping và dữ liệu đã tạo, kết quả dự kiến có **2 document: `p01` và `p04`**. `match` phân tích chuỗi tìm kiếm dựa trên analyzer tương ứng; `_score` và thứ tự có thể khác theo dữ liệu, phiên bản và cấu hình similarity, nên chủ yếu kiểm tra tập ID.

### 7.3. Filter chính xác theo category và tồn kho

```http
GET /es-lab-products-v1/_search
{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "term": { "in_stock": true } }
      ]
    }
  }
}
```

Kết quả dự kiến là `p01`, `p02` và `p04`: cả ba sản phẩm category `search` đều có `in_stock: true`. Filter dùng để kiểm tra điều kiện đúng/sai, không dựa vào chấm điểm full-text.

### 7.4. Kiểm tra range query theo giá

```http
GET /es-lab-products-v1/_search
{
  "_source": ["sku", "price_vnd"],
  "query": {
    "range": {
      "price_vnd": {
        "lte": 300000
      }
    }
  },
  "sort": [
    { "price_vnd": "asc" }
  ]
}
```

Kết quả dự kiến có **`p01` (250.000 VND)** và **`p03` (290.000 VND)** theo thứ tự tăng dần. Đây là ví dụ cho truy vấn số, không phải minh họa trực tiếp của analyzer văn bản.

### 7.5. Kiểm tra aggregation theo category

```http
GET /es-lab-products-v1/_search
{
  "size": 0,
  "aggs": {
    "products_by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
```

Với năm document, các bucket dự kiến là:

| `key` | `doc_count` |
|---|---:|
| `search` | 3 |
| `application` | 1 |
| `database` | 1 |

Với các bucket có cùng `doc_count`, Elasticsearch có quy tắc sắp xếp phụ; thứ tự hiển thị có thể không phải thứ tự của bảng. Hãy đối chiếu theo cặp `key`/`doc_count`. `category` dùng `keyword`, phù hợp cho aggregation theo giá trị nguyên vẹn.

## 8. Kiểm tra shard và index sau khi có dữ liệu

```http
GET /_cluster/health/es-lab-products-v1
GET /_cat/indices/es-lab-products-v1?v=true
GET /_cat/shards/es-lab-products-v1?v=true
```

Với index mẫu đã tạo trên một cluster có đủ tài nguyên và primary shard được phân bổ:

- `GET /_cluster/health/es-lab-products-v1` có thể báo `green` vì index mẫu có 1 primary shard và 0 replica.
- `_cat/shards` sẽ có một hàng primary shard `p` của index mẫu đang ở `STARTED` khi phân bổ xong.
- `_cat/indices` có thể cho thấy tên index, health, trạng thái open, `docs.count` và dung lượng lưu trữ. Giá trị dung lượng không có “đáp án đúng” cố định, do Lucene segment, metadata, refresh và hoạt động merge ảnh hưởng.
- `GET /_cluster/health` cho toàn cluster vẫn có thể `yellow`/`red` nếu **các index khác** có vấn đề. Không suy ra sức khỏe toàn hệ thống từ một index mẫu.

Đừng dùng `docs.count` trong `_cat/indices` làm phép xác minh nghiệp vụ duy nhất. Nó là thông tin ở tầng Lucene; với mapping có nested documents hoặc đang có thao tác ghi/xóa, con số có thể khác số document logic mong đợi. Trong lab phẳng này, `_count` và kiểm tra `_search` giúp xác minh kết quả rõ hơn.

### Dấu hiệu cần ghi nhận trước bài học kế tiếp

Bảng kết quả kiểm tra nên có thông tin thực tế sau, không cần lưu thông tin đăng nhập:

| Hạng mục | API | Tiêu chí |
|---|---|---|
| Cluster | `GET /` | Đúng `cluster_name`/`cluster_uuid` dự kiến; ghi phiên bản |
| Node | `GET /_nodes` | Đọc được danh sách node, phiên bản và vai trò |
| Health | `GET /_cluster/health` | Hiểu `status`, `active_primary_shards` và `unassigned_shards` |
| Index lab | `GET /es-lab-products-v1/_mapping` | Mapping đúng các field đã thiết kế |
| Shard lab | `GET /_cat/shards/es-lab-products-v1?v=true` | Primary shard được phân bổ |
| Dữ liệu | `GET /es-lab-products-v1/_count` | `count = 5` |
| Search | `match` trên `title` | Tìm thấy `p01`, `p04` |
| Filter | `term` trên `category` và `in_stock` | Tìm thấy `p01`, `p02`, `p04` |
| Aggregation | `terms` trên `category` | Các bucket có số lượng `3/1/1` |

## 9. Xử lý lỗi thường gặp theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra tiếp |
|---|---|---|
| `Connection refused` / timeout | Elasticsearch không chạy, sai hostname/port, cổng chưa publish, mạng bị chặn | Xác minh endpoint, tiến trình/container, port và kết nối mạng |
| TLS handshake hoặc certificate error | Dùng `http` nhầm `https`, certificate chain/CA không phù hợp hoặc hostname không khớp | Kiểm tra scheme, CA được tin cậy, chứng chỉ và tên host; không tắt xác minh TLS để “chữa” lỗi |
| HTTP `401` | Thiếu/sai xác thực | Kiểm tra cách cung cấp user/API key và phạm vi xác thực |
| HTTP `403` | Thiếu quyền gọi API hoặc truy cập index | Kiểm tra privileges của danh tính thực hành |
| `HEAD /index` trả `404` | Index chưa có hoặc tên sai | Kiểm tra namespace, tên, quyền và bước tạo index |
| `resource_already_exists_exception` | Tên index mẫu đã được sử dụng | Chọn tên index mới nhất quán trong mọi lệnh |
| Bulk HTTP `200` nhưng thiếu document | Một hoặc nhiều item trong Bulk thất bại | Xem `errors` và `items[].index.status/error`; sửa riêng các item lỗi |
| `_count` nhỏ hơn 5 ngay sau Bulk | Document lỗi, chưa refresh hoặc đang kiểm tra sai index | Kiểm tra Bulk item errors, refresh, index và ID |
| `_search` không thấy nhưng `GET _doc/id` thấy | Search chưa có refresh phù hợp | Chạy `POST /index/_refresh` trong lab rồi thử lại |
| `yellow` trên cluster một node | Có replica chưa phân bổ vì chỉ có một node | Đọc `_cat/shards`, xác nhận số replica và phân biệt index lab/toàn cluster |
| `red` hoặc `unassigned_shards` bất thường | Primary shard không được phân bổ, node/storage/allocation có vấn đề | Xem health, shards, node, logs; dùng allocation explain khi cần |
| Kết quả `match` khác dự kiến | Sai mapping, analyzer, field, nội dung hoặc phiên bản dữ liệu | Kiểm tra `_mapping`, `_analyze`, `_source` và query thực tế |
| Aggregation không ra bucket | Sai tên field/kiểu field hoặc dữ liệu không như nghĩ | Kiểm tra `category` là `keyword`, mapping và `_count` |

Nếu test trong cluster dùng chung, **không thay cấu hình replica hoặc xóa index khác** chỉ để làm cluster chuyển sang `green`. Với bài lab, xác minh tình trạng index được giao, sau đó báo trạng thái toàn cluster như một quan sát riêng.

### Trình tự chẩn đoán tối thiểu

```mermaid
flowchart TD
    A["GET / thành công?"] -->|Không| B["Kiểm tra URL, TLS, mạng, xác thực"]
    A -->|Có| C["GET /_cluster/health"]
    C --> D{"Primary shard của index lab sẵn sàng?"}
    D -->|Không| E["Kiểm tra shard allocation và node"]
    D -->|Có| F["Kiểm tra Bulk errors"]
    F --> G{"Có item lỗi?"}
    G -->|Có| H["Sửa item bị lỗi và nạp lại"]
    G -->|Không| I["Refresh và GET /_count"]
    I --> J{"count = 5?"}
    J -->|Không| K["Kiểm tra index, ID, mapping và dữ liệu nguồn"]
    J -->|Có| L["Chạy match, filter, aggregation"]
```

Sơ đồ giả định bạn đã tạo index lab. Khi `_cluster/health` báo `yellow` do replica của **index khác**, vẫn có thể tiếp tục thử query trên index lab nếu primary của nó sẵn sàng.

## 10. Câu hỏi tự kiểm tra

1. Tại sao cần đọc `version.number` từ `GET /` dù bạn đã biết phiên bản Kibana hoặc Docker image?
2. Cluster một node có một index `yellow` do replica chưa phân bổ. Tìm kiếm trên primary shard có nhất thiết thất bại không?
3. Giữa `GET /_cluster/health` và `GET /_cluster/health/es-lab-products-v1`, kết quả nào phản ánh toàn hệ thống, kết quả nào phản ánh phạm vi index?
4. Vì sao Bulk HTTP `200` vẫn phải kiểm tra `errors` và `items[]`?
5. Vì sao `_search` đôi khi chưa thấy document trong khi `GET /_doc/p01` có thể đã thấy?
6. Với dữ liệu bài lab, lọc `category = "search"` và `in_stock = true` trả bao nhiêu document? Vì sao?
7. Aggregation `terms` theo `category` trả những cặp `key`/`doc_count` nào?
8. Khi `_count = 5` nhưng query `match` không có kết quả mong đợi, các yếu tố nào cần đối chiếu trước?

**Đáp án định hướng:** (1) version server là bằng chứng của cluster thực tế; (2) không, primary sẵn sàng vẫn có thể phục vụ tìm kiếm; (3) toàn cluster và riêng index; (4) từng item Bulk có kết quả riêng; (5) search phụ thuộc refresh, real-time GET có thể đọc dữ liệu mới; (6) 3 document: `p01`, `p02`, `p04`; (7) `search: 3`, `application: 1`, `database: 1`; (8) mapping, analyzer, field query, giá trị thực tế trong `_source`, refresh và ID/index đang truy cập.

## 11. Kết quả cần đạt trước khi chuyển chủ đề

Một môi trường Elasticsearch dùng để học có thể coi là **sẵn sàng cho các bài tập tiếp theo** khi bạn xác định đúng endpoint và phiên bản cluster, hiểu rõ health/shard đang quan sát, tạo được index mẫu, Bulk ghi thành công cả năm document, `_count` trả 5 và các truy vấn/aggregation cho ra kết quả đã đối chiếu.

Từ nền tảng này, các bài **mapping và analyzer** sẽ giải thích vì sao từ khóa được phân tích thành term; **Query DSL, relevance scoring và aggregation** sẽ dùng chung dữ liệu mẫu để đánh giá tính đúng của truy vấn; **vector search** cần bổ sung mapping/vector phù hợp; các phần **quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch** sẽ dựa trên việc đã kiểm tra được phiên bản, cluster và dữ liệu bằng REST API.

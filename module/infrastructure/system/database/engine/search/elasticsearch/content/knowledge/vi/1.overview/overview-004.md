# Document, field, index, shard, replica, node và cluster trong Elasticsearch

## 1. Bức tranh tổng thể

Trong chương **Tổng quan** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, chúng ta xây dựng mô hình tư duy về cách Elasticsearch lưu trữ và tìm kiếm dữ liệu. Đây là nền tảng để học lập chỉ mục, tìm kiếm toàn văn, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp với Java hoặc Spring Data Elasticsearch.

Giả sử một sàn thương mại điện tử cần tìm sản phẩm theo tên, lọc theo danh mục và thống kê số sản phẩm của từng thương hiệu. Dữ liệu có thể gồm các sản phẩm như “Tai nghe Bluetooth không dây” với tên, mô tả, thương hiệu, giá và trạng thái còn hàng. Elasticsearch biểu diễn từng sản phẩm thành **document**, mỗi thuộc tính là **field**, nhóm document trong một **index**; index được chia thành các **shard**. Các shard có thể có **replica** và được phân bổ lên những **node** trong một **cluster**.

Mối quan hệ cần nhớ:

```text
Cluster (cụm Elasticsearch)
  ├── Node A (một tiến trình Elasticsearch)
  │     └── Các bản shard được phân bổ tại node A
  ├── Node B
  │     └── Các bản shard được phân bổ tại node B
  └── Node C
        └── Các bản shard được phân bổ tại node C

Index (khái niệm logic, trải trên một hay nhiều node)
  ├── Primary shard 0 ── Replica shard 0
  └── Primary shard 1 ── Replica shard 1
        └── Mỗi primary chứa một phần document của index
```

Không nên hiểu index là một thư mục nằm trọn trên một node: **index là tập dữ liệu logic; các bản shard của nó mới là đơn vị được phân bổ trên các node**.

## 2. Bảy khái niệm cốt lõi

| Khái niệm | Bản chất | Ví dụ trong hệ thống sản phẩm |
|---|---|---|
| **Document** | Đơn vị dữ liệu được lập chỉ mục và truy xuất, thường được biểu diễn bằng một đối tượng JSON. | Một sản phẩm `p001`. |
| **Field** | Thuộc tính trong document; mapping quyết định kiểu dữ liệu và cách lập chỉ mục của field. | `title`, `brand`, `price_vnd`. |
| **Index** | Tập hợp logic các document với mapping, settings và hệ thống shard tương ứng. | `catalog-products`. |
| **Shard** | Phân vùng vật lý và đơn vị phân phối dữ liệu của một index; mỗi shard là một Lucene index. | Shard 0 chứa một phần sản phẩm. |
| **Replica** | Bản sao của một primary shard, chứa cùng tập document của primary đó. | Replica 0 là bản sao của primary 0. |
| **Node** | Một tiến trình Elasticsearch tham gia cluster, có thể lưu shard và đảm nhiệm các vai trò khác. | `es-data-01`. |
| **Cluster** | Tập hợp node phối hợp dưới cùng một cluster, quản lý metadata, phân bổ shard và xử lý yêu cầu phân tán. | `search-prod`. |

### 2.1. Document: một thực thể được tìm kiếm

Một document có thể biểu diễn sản phẩm, bài viết, nhật ký truy cập, hồ sơ hay sự kiện. Ví dụ phần dữ liệu do ứng dụng gửi lên:

```json
{
  "title": "Tai nghe Bluetooth không dây",
  "description": "Tai nghe chống ồn, kết nối Bluetooth",
  "brand": "Acme Audio",
  "category": "audio",
  "price_vnd": 1299000,
  "in_stock": true,
  "tags": ["bluetooth", "wireless"],
  "created_at": "2026-11-20T08:00:00Z"
}
```

Khi lưu bằng Document API, Elasticsearch còn quản lý metadata như `_index` (index chứa document) và `_id` (định danh duy nhất **trong phạm vi index**). Dữ liệu JSON gốc thường được lưu ở `_source` theo cấu hình mặc định; các cấu trúc phục vụ tìm kiếm là biểu diễn được lập chỉ mục riêng. Vì vậy, **lưu trong `_source` không đồng nghĩa với việc field luôn có thể tìm kiếm, sắp xếp hoặc aggregation**.

Hai document khác index có thể có cùng `_id`. Nếu gửi lại document với cùng `_id` vào cùng một index bằng thao tác index, nội dung document tại ID đó được thay thế. Document không có cấu trúc cột cố định như một hàng trong bảng quan hệ, nhưng vẫn chịu ràng buộc của mapping.

### 2.2. Field: thuộc tính và cách dữ liệu được hiểu

Field là đường dẫn tới một giá trị trong document, chẳng hạn `title`, `price_vnd` hoặc `manufacturer.country`. Kiểu field quyết định những phép toán Elasticsearch có thể thực hiện:

| Kiểu field | Phù hợp cho | Lưu ý |
|---|---|---|
| `text` | Tìm kiếm toàn văn trên tên, mô tả, nội dung. | Thường qua analyzer để tạo token; kết quả có thể được chấm điểm liên quan. |
| `keyword` | Lọc chính xác, nhóm, sắp xếp theo nhãn hoặc mã. | Thích hợp với thương hiệu, mã sản phẩm, trạng thái dạng chuỗi. |
| `long`, `integer`, `float`... | Số lượng, giá, điểm, phép lọc khoảng. | Chọn kiểu theo miền giá trị; ví dụ giá VND nguyên có thể dùng `long`. |
| `date` | Thời điểm, lọc khoảng thời gian, thống kê theo ngày. | Cần gửi giá trị theo định dạng được mapping chấp nhận. |
| `boolean` | Thuộc tính đúng/sai. | Ví dụ `in_stock`. |
| `object`, `nested` | Dữ liệu có cấu trúc lồng nhau. | Mảng object thông thường có thể bị làm phẳng khi lập chỉ mục; dùng `nested` khi cần giữ tương quan giữa các trường của từng phần tử. |

Elasticsearch không có kiểu `array` riêng cho các giá trị thông thường: ví dụ `tags` có thể chứa nhiều giá trị `keyword` của cùng một field. Một field cũng có thể được lập chỉ mục theo nhiều cách qua **multi-fields**: `title` kiểu `text` để tìm toàn văn và `title.raw` kiểu `keyword` để sắp xếp hoặc gom nhóm theo toàn bộ tên.

**Mapping** mô tả kiểu dữ liệu và một số hành vi lập chỉ mục. Nếu dựa vào dynamic mapping mà không kiểm soát, Elasticsearch có thể suy luận kiểu field không phù hợp với mục đích sử dụng. Thay kiểu của field đã tồn tại thường đòi hỏi tạo index có mapping mới rồi reindex dữ liệu.

### 2.3. Index: không gian logic của một tập document

Index được gọi bằng tên, ví dụ `catalog-products`. Khi tạo index, ta thiết lập mapping và settings, trong đó có số primary shard và số replica cho mỗi primary. Một yêu cầu tìm kiếm hướng vào index sẽ được Elasticsearch phân phối tới các shard thích hợp.

Có thể liên tưởng **document gần giống một hàng dữ liệu** và **index gần giống một bảng**, nhưng đó chỉ là phép so sánh ban đầu. Elasticsearch tối ưu cho lập chỉ mục và truy vấn tìm kiếm, có cơ chế phân mảnh và đồng bộ riêng; document không mang đầy đủ các ràng buộc quan hệ của cơ sở dữ liệu SQL.

### 2.4. Shard: phân vùng dữ liệu của index

Mỗi **primary shard** chứa một phần document của index và là một Lucene index độc lập. Khi ghi document, Elasticsearch xác định primary shard đích dựa trên cơ chế routing (mặc định gắn với `_id`, hoặc theo `_routing` nếu được chỉ định). Một document thuộc **một primary shard** tại thời điểm ghi; các replica của primary đó giữ những bản sao tương ứng.

Phân shard giúp dữ liệu được phân phối qua nhiều node và cho phép xử lý truy vấn phân tán. Tuy nhiên, shard cũng tốn bộ nhớ, tài nguyên quản lý, file và chi phí phối hợp truy vấn. **Nhiều shard hơn không tự động nhanh hơn**; index nhỏ bị chia quá nhiều shard có thể chậm và tốn tài nguyên.

`index.number_of_shards` là số **primary shard**. Đây là setting tĩnh đặt khi tạo index; không thể sửa trực tiếp trên index đang có. Khi thật sự cần thay đổi bố cục primary shard, thường phải lập kế hoạch reindex hoặc sử dụng API split/shrink với các điều kiện tương ứng.

### 2.5. Replica: bản sao để tăng khả năng sẵn sàng

Mỗi primary shard có thể có `0`, `1` hoặc nhiều **replica shard**. Replica chứa cùng dữ liệu logic với primary và có thể phục vụ truy vấn tìm kiếm. Replica cũng giúp khôi phục tính sẵn sàng khi node lưu primary gặp sự cố: một replica hợp lệ có thể được thăng thành primary.

Elasticsearch không phân bổ primary và replica **của cùng một shard** lên cùng một node. Vì vậy một cluster chỉ có một node dữ liệu, khi index yêu cầu một replica, replica đó thường ở trạng thái `UNASSIGNED`. Bản sao shard không phải bản backup lịch sử: xóa nhầm hoặc cập nhật sai dữ liệu vẫn có thể lan sang replica; muốn phục hồi theo thời điểm cần dùng snapshot/backup thích hợp.

`index.number_of_replicas` là số bản replica **trên mỗi primary shard**, không phải tổng số replica của cả index. Có thể điều chỉnh setting này trong quá trình vận hành; tăng replica có thể cải thiện năng lực phục vụ một số tải đọc nhưng làm tăng nhu cầu lưu trữ, tài nguyên đồng bộ và số bản sao phải duy trì khi ghi.

### 2.6. Node: tiến trình thực thi các vai trò trong cluster

Node là một tiến trình Elasticsearch. Một máy có thể chạy nhiều node, nhưng cần hiểu rằng **tách node không nhất thiết tương đương với tách máy vật lý hoặc vùng lỗi**. Trong hệ thống thật, vị trí node trên máy, rack hay availability zone ảnh hưởng tới khả năng chịu lỗi.

Các vai trò thường gặp:

- **Data node:** giữ các shard và thực hiện phần việc đọc/ghi, tìm kiếm trên dữ liệu cục bộ.
- **Master-eligible node:** có thể tham gia bầu chọn node điều phối quản lý cluster; node được bầu chịu trách nhiệm về metadata và quyết định phân bổ shard.
- **Ingest node:** xử lý document qua ingest pipeline trước khi lập chỉ mục.
- **Coordinating node:** nhận yêu cầu, chuyển tới shard thích hợp và tổng hợp kết quả; mọi node đều có khả năng phối hợp yêu cầu, kể cả node chuyên điều phối không giữ dữ liệu.

Vai trò có thể được kết hợp tùy cấu hình. Node không phải là một index và cũng không sở hữu vĩnh viễn một shard: Elasticsearch có thể phân bổ lại các bản shard khi cluster thay đổi.

### 2.7. Cluster: ranh giới phối hợp toàn hệ thống

Cluster quản lý các node thành viên, trạng thái index, mapping, settings và việc phân bổ shard. Một cluster có thể gồm một node để thực hành hoặc nhiều node để phân tán dữ liệu và cải thiện khả năng sẵn sàng. Khi node gia nhập hoặc rời cluster, Elasticsearch có thể khôi phục và cân bằng lại các bản shard theo chính sách phân bổ, dung lượng và ràng buộc vị trí.

Không phải mọi node đều cần chứa dữ liệu; cluster cũng không nhất thiết có một index duy nhất. Một data node thường chứa nhiều shard thuộc nhiều index khác nhau.

## 3. Minh họa cách index trải trên nhiều node

Giả sử index `catalog-products` được cấu hình:

```json
{
  "number_of_shards": 2,
  "number_of_replicas": 1
}
```

Kết quả về mặt logic có **2 primary shard** (`P0`, `P1`) và **2 replica shard** (`R0`, `R1`), tức **4 bản shard**. Tổng số bản shard tính theo công thức:

```text
Tổng số bản shard = Số primary shard × (1 + Số replica mỗi primary)
                   = 2 × (1 + 1) = 4
```

Giả sử cluster có ba data node và Elasticsearch phân bổ như sau (chỉ là một phương án minh họa):

```mermaid
flowchart TB
    subgraph cluster["Cluster search-prod"]
        subgraph nodeA["Node A"]
            P0["Primary shard 0 (P0)"]
        end
        subgraph nodeB["Node B"]
            R0["Replica shard 0 (R0)"]
            P1["Primary shard 1 (P1)"]
        end
        subgraph nodeC["Node C"]
            R1["Replica shard 1 (R1)"]
        end
    end
    P0 -. "Sao chép dữ liệu" .-> R0
    P1 -. "Sao chép dữ liệu" .-> R1
```

Nếu `P0` chứa các document `p001`, `p004`, thì `R0` cũng chứa những document thuộc cùng phân vùng đó. `P1` và `R1` chứa một nhóm document khác. Replica **không làm tăng số document logic** của index và **không phải phân vùng dữ liệu mới**.

Nếu Node A ngừng hoạt động, cluster có thể thăng `R0` trên Node B thành primary mới, rồi tái tạo bản replica khi điều kiện phân bổ cho phép. Trong giai đoạn phục hồi, trạng thái sức khỏe có thể thay đổi. Khả năng tiếp tục hoạt động phụ thuộc vào bản shard còn sẵn, số node, cấu hình và loại sự cố; replica không bảo đảm an toàn tuyệt đối trước mọi hỏng hóc.

## 4. Điều gì xảy ra khi ghi và tìm kiếm?

### Luồng ghi document

1. Ứng dụng gửi yêu cầu lập chỉ mục một document đến một node nhận request.
2. Elasticsearch xác định primary shard đích dựa trên routing của document.
3. Primary shard xử lý ghi; các replica của shard đó được phối hợp để duy trì bản sao nhất quán theo cơ chế replication.
4. Sau khi ghi thành công, document có thể truy xuất bằng ID; việc xuất hiện trong kết quả **search** còn phụ thuộc vào chu kỳ **refresh** vì Elasticsearch là hệ thống tìm kiếm gần thời gian thực (*near real-time*).

### Luồng tìm kiếm document

1. Ứng dụng gửi truy vấn tới một node; node này đóng vai trò **coordinator** cho request.
2. Coordinator xác định các shard liên quan của index. Thông thường một truy vấn toàn index cần xử lý trên mỗi nhóm primary shard, dùng một bản shard khả dụng (primary **hoặc** replica) cho mỗi nhóm.
3. Các shard thực hiện tìm kiếm trên dữ liệu cục bộ và trả về kết quả trung gian.
4. Coordinator tổng hợp, sắp xếp kết quả, hợp nhất các phần aggregation nếu có, rồi phản hồi ứng dụng. Với truy vấn thông thường, Elasticsearch còn thực hiện bước lấy nội dung các document trúng tuyển từ shard.

Sơ đồ tối giản:

```mermaid
flowchart LR
    App["Ứng dụng"] --> Coord["Node điều phối"]
    Coord --> S0["Một bản shard 0"]
    Coord --> S1["Một bản shard 1"]
    S0 --> Reduce["Hợp nhất kết quả"]
    S1 --> Reduce
    Reduce --> App
```

Điều này giải thích vì sao cả **số lượng shard**, **vị trí phân bổ shard**, **số replica**, **loại truy vấn** và **năng lực của các node** đều có thể ảnh hưởng tới độ trễ truy vấn.

## 5. Thực hành với một index sản phẩm

Các lệnh dưới đây dùng cú pháp HTTP của **Kibana Dev Tools Console** (cũng có thể chuyển thành yêu cầu REST tương ứng). Cần một Elasticsearch cluster đang chạy và tài khoản có quyền tạo index, ghi document, tìm kiếm, xem trạng thái cluster. Tên index trong ví dụ là dữ liệu thực hành; không chạy lên index sản xuất có cùng tên.

### Bước 1: Tạo index, chỉ định mapping và số shard

```http
PUT /catalog-products
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "description": { "type": "text" },
      "brand": { "type": "keyword" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "in_stock": { "type": "boolean" },
      "tags": { "type": "keyword" },
      "created_at": { "type": "date" }
    }
  }
}
```

Ở đây `title` cho phép tìm kiếm toàn văn; `title.raw` lưu một dạng `keyword` để sắp xếp/gom nhóm theo tên đầy đủ. `brand` và `category` là nhãn dùng để lọc chính xác. Chúng ta khai báo hai primary shard để quan sát phân bổ dữ liệu; số shard phù hợp cho hệ thống thật cần dựa trên kích thước index và tải thực tế.

### Bước 2: Lập chỉ mục hai document

```http
PUT /catalog-products/_doc/p001
{
  "title": "Tai nghe Bluetooth không dây",
  "description": "Tai nghe chống ồn dùng khi di chuyển",
  "brand": "Acme Audio",
  "category": "audio",
  "price_vnd": 1299000,
  "in_stock": true,
  "tags": ["bluetooth", "wireless"],
  "created_at": "2026-11-20T08:00:00Z"
}

PUT /catalog-products/_doc/p002
{
  "title": "Loa Bluetooth mini",
  "description": "Loa nhỏ gọn cho bàn làm việc",
  "brand": "Acme Audio",
  "category": "audio",
  "price_vnd": 690000,
  "in_stock": false,
  "tags": ["bluetooth", "speaker"],
  "created_at": "2026-11-21T09:00:00Z"
}
```

Đọc trực tiếp một document theo ID:

```http
GET /catalog-products/_doc/p001
```

Phản hồi thông thường có `_index`, `_id`, `_version`, `found` và `_source`. Hai document có thể nằm trên hai primary shard khác nhau **hoặc cùng một primary shard**; không thể kết luận shard đích chỉ từ thứ tự chèn.

### Bước 3: Tìm kiếm và aggregation

Trong bài thực hành, có thể chủ động refresh để kết quả vừa ghi xuất hiện trong search:

```http
POST /catalog-products/_refresh
```

Thao tác refresh thủ công liên tục có chi phí; ứng dụng thực tế nên dựa vào chiến lược refresh thích hợp thay vì gọi sau mọi lượt ghi.

Tìm sản phẩm có nội dung liên quan đến “tai nghe”:

```http
GET /catalog-products/_search
{
  "query": {
    "match": {
      "title": "tai nghe"
    }
  }
}
```

Truy vấn `match` trên field `text` được phân tích thành token theo analyzer hiện có. Kết quả chứa các hit cùng điểm `_score` (trong truy vấn có tính điểm); analyzer mặc định không đồng nghĩa với việc hỗ trợ tốt mọi đặc thù tiếng Việt. Thiết kế analyzer tiếng Việt sẽ được xem xét riêng khi học về phân tích văn bản.

Lọc chính xác theo danh mục và đếm sản phẩm theo thương hiệu:

```http
GET /catalog-products/_search
{
  "size": 0,
  "query": {
    "term": { "category": "audio" }
  },
  "aggs": {
    "products_by_brand": {
      "terms": { "field": "brand" }
    }
  }
}
```

`term` phù hợp cho `category` kiểu `keyword`; `terms` aggregation nhóm trên `brand` cũng là `keyword`. Với dữ liệu mẫu và sau khi refresh, bucket `Acme Audio` có `doc_count` bằng **2**. `size: 0` giúp chỉ nhận kết quả aggregation thay vì danh sách hit.

### Bước 4: Quan sát index, shard, node và sức khỏe cluster

```http
GET /catalog-products/_mapping
GET /catalog-products/_settings
GET /_cat/indices/catalog-products?v
GET /_cat/shards/catalog-products?v
GET /_cat/nodes?v
GET /_cluster/health/catalog-products?pretty
```

Với `_cat/shards`, hãy xem cột `shard`, `prirep`, `state` và `node`:

- `prirep = p` nghĩa là bản **primary**; `prirep = r` nghĩa là bản **replica**.
- `STARTED` cho thấy bản shard đang hoạt động; `UNASSIGNED` nghĩa là bản shard chưa được gán vào node.
- Các dòng có cùng số shard và khác `prirep` thể hiện primary/replica của **cùng một phân vùng logic**.

Một **cluster một data node** với index có `number_of_replicas: 1` thường báo `yellow`, vì replica không thể được đặt trên cùng node với primary của nó. Chỉ trong môi trường thực hành một node, nếu muốn không còn replica chưa gán, có thể đặt:

```http
PUT /catalog-products/_settings
{
  "index": {
    "number_of_replicas": 0
  }
}
```

Đặt `0` replica **làm giảm khả năng chịu lỗi**; đây không phải cấu hình mặc định nên sao chép vào môi trường sản xuất. Muốn có bản sao thực sự, cần đủ data node và đáp ứng các điều kiện phân bổ.

## 6. Đọc trạng thái sức khỏe cluster

| Trạng thái | Ý nghĩa về shard | Hướng kiểm tra |
|---|---|---|
| **green** | Tất cả primary và replica shard cần thiết đều được gán. | Kiểm tra tải, dung lượng và tình trạng node như bình thường. |
| **yellow** | Các primary đều được gán nhưng còn ít nhất một replica chưa được gán. | Kiểm tra số data node, giới hạn phân bổ, dung lượng đĩa và replica. |
| **red** | Ít nhất một primary shard chưa được gán, có thể khiến một phần dữ liệu không truy cập được. | Ưu tiên xác định primary thiếu và nguyên nhân qua allocation diagnostics. |

Màu sức khỏe là cái nhìn về **việc phân bổ shard**, không phải một phép đo trực tiếp cho tốc độ truy vấn, chất lượng relevance, bảo mật hay tính toàn vẹn của backup. `green` cũng không có nghĩa ứng dụng không còn lỗi.

Khi gặp shard chưa gán, có thể bắt đầu từ:

```http
GET /_cat/shards/catalog-products?v&h=index,shard,prirep,state,node,unassigned.reason
```

Với một shard cụ thể chưa được phân bổ, API `/_cluster/allocation/explain` giúp giải thích nguyên nhân. Quyết định đặt shard còn phụ thuộc vào dung lượng đĩa, tier, điều kiện phân bổ và chính sách tách bản sao ra những vùng lỗi khác nhau.

## 7. Chọn shard và replica theo nhu cầu

| Quyết định | Lợi ích tiềm năng | Chi phí hoặc rủi ro cần cân nhắc |
|---|---|---|
| Tăng **primary shard** khi thiết kế index mới | Có thể phân phối tập dữ liệu và tải tìm kiếm lớn sang nhiều node. | Nhiều shard nhỏ gây overhead; số primary không sửa trực tiếp trên index đang có. |
| Tăng **replica** | Có thêm bản sao để phục vụ tải đọc và tăng khả năng sẵn sàng khi mất một số node. | Tăng dung lượng lưu trữ, công đồng bộ và chi phí vận hành. |
| Thêm **data node** | Có thêm tài nguyên và vị trí để phân bố shard. | Phải xét cân bằng tài nguyên, network, allocation và vùng lỗi. |
| Giảm số shard/index không cần thiết | Giảm overhead quản lý và chi phí fan-out. | Cần đo khối lượng dữ liệu, tốc độ tăng trưởng và nhu cầu truy vấn trước khi thay đổi. |

Không có một giá trị shard tối ưu cho mọi hệ thống. Hãy dựa trên kích thước shard thực tế, tốc độ tăng dữ liệu, số node, số request, độ trễ mong muốn, thời gian khôi phục và phép đo benchmark. Các bản shard thuộc những index khác nhau cùng sử dụng tài nguyên cluster, nên cần xem xét **toàn cụm**, không chỉ một index.

Replica hỗ trợ tính sẵn sàng nhưng không thay thế snapshot. Để chống mất dữ liệu trước thao tác xóa sai, lỗi ứng dụng hoặc sự cố nhiều vùng, cần có chiến lược backup/snapshot và kiểm tra khả năng khôi phục.

## 8. Các nhầm lẫn thường gặp

| Nhận định dễ nhầm | Hiểu đúng |
|---|---|
| “Index chính là một shard.” | Một index có một hoặc nhiều **primary shard**; mỗi primary có thể có replica. |
| “Replica chứa thêm document mới.” | Replica là **bản sao** của cùng phân vùng dữ liệu, không tạo thêm document logic. |
| “Mỗi node chỉ chứa một index.” | Một data node có thể chứa nhiều shard của nhiều index. |
| “Tạo nhiều shard thì tìm kiếm luôn nhanh hơn.” | Quá nhiều shard có thể tăng chi phí phân phối, tài nguyên và tổng hợp kết quả. |
| “Có replica thì không cần backup.” | Replica đồng bộ thay đổi, kể cả thay đổi sai; snapshot giải quyết nhu cầu khôi phục lịch sử. |
| “Ghi thành công là search thấy ngay.” | Search gần thời gian thực và phụ thuộc vào refresh; đọc trực tiếp bằng ID có hành vi khác search. |
| “Cluster `yellow` luôn có nghĩa primary mất dữ liệu.” | `yellow` nghĩa là primary vẫn được gán, nhưng có replica chưa được gán. |

## 9. Tự kiểm tra kiến thức

1. Index có `3` primary shard và `2` replica mỗi primary sẽ có bao nhiêu bản shard? **Đáp án:** `3 × (1 + 2) = 9` bản shard, gồm 3 primary và 6 replica.
2. Khi truy vấn toàn index, Elasticsearch có cần hỏi cả primary **lẫn** replica của từng shard để được kết quả đầy đủ không? **Không.** Thông thường một bản khả dụng của mỗi nhóm primary shard là đủ cho một lượt tìm kiếm; replica là các bản thay thế cùng dữ liệu logic.
3. Vì sao một cluster chỉ có một data node thường `yellow` khi index đặt một replica? **Vì** replica không được nằm trên cùng node với primary tương ứng, nên replica chưa có nơi phân bổ.
4. Muốn lọc chính xác `brand = "Acme Audio"`, nên chọn field `text` hay `keyword`? **`keyword`**, vì đây là nhãn cần khớp chính xác.
5. Vì sao đổi số replica thường đơn giản hơn đổi số primary shard? **Vì** số replica là setting có thể điều chỉnh, còn số primary shard của index là setting tĩnh và liên quan tới cách chia dữ liệu.

Khi đã phân biệt được **document/field** (mô hình dữ liệu), **index/shard/replica** (tổ chức và sao chép dữ liệu) và **node/cluster** (hạ tầng thực thi), bạn sẽ dễ đọc mapping, giải thích đường đi của truy vấn, đánh giá cấu hình và chẩn đoán các sự cố phân bổ shard trong những phần Elasticsearch tiếp theo.

### Tài liệu tham khảo

- [Elastic — General index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules): `number_of_shards`, `number_of_replicas` và đặc tính tĩnh/động của settings.
- [Elastic — Cluster-level shard allocation and routing settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cluster-level-shard-allocation-routing-settings): quy tắc phân bổ và di chuyển shard.
- [Elastic — Get the cluster health status](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-health): ý nghĩa trạng thái `green`, `yellow`, `red`.

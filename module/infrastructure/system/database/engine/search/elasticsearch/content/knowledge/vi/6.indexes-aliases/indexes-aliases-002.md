# Thiết lập `number_of_shards`, `number_of_replicas` và `refresh_interval` trong Elasticsearch

## Mục tiêu và bối cảnh

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, chúng ta học cách lập chỉ mục, tìm kiếm toàn văn và phân tích document bằng Elasticsearch, bao gồm mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, hiệu năng, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Một quyết định thiết kế index tưởng như nhỏ có thể tác động đến thời gian cập nhật kết quả tìm kiếm, số node cần thiết, lượng tài nguyên sử dụng và khả năng khôi phục khi có lỗi.

Bài thuộc chương **Index và alias** tập trung vào ba index settings:

- `index.number_of_shards`: số **primary shard** dùng để phân chia dữ liệu logic của một index.
- `index.number_of_replicas`: số **replica của mỗi primary shard**.
- `index.refresh_interval`: khoảng thời gian giữa các lần **refresh định kỳ** để những thay đổi đã lập chỉ mục có thể nhìn thấy trong tìm kiếm.

Sau bài học, bạn có thể:

1. Thiết lập ba giá trị khi tạo index bằng REST API và kiểm tra cấu hình thực tế.
2. Phân biệt **static setting** với **dynamic setting**; biết trường hợp phải tạo index mới.
3. Tính số shard copy, ước lượng dung lượng replica và hiểu lý do cluster `yellow`.
4. Hiểu **near real-time search**, tác dụng của `refresh_interval` và chi phí khi ép refresh.
5. Chọn thông số ban đầu theo tải dữ liệu, khả năng chịu lỗi và SLO; kiểm chứng bằng benchmark.
6. Dùng **index alias** và **index template** để thay đổi thiết kế index có kiểm soát.

> **Nguyên tắc:** Ba setting giải quyết ba bài toán khác nhau: **chia dữ liệu**, **sao chép/khả dụng** và **độ tươi của kết quả tìm kiếm**. Không dùng một setting để thay thế chức năng của setting khác.

## 1. Cần hiểu index, primary shard, replica và refresh

Một index Elasticsearch chứa document và mapping. Dữ liệu được chia cho một số **primary shard**; mỗi shard là một Lucene index độc lập. Theo yêu cầu cấu hình, Elasticsearch duy trì các **replica shard** tương ứng với mỗi primary. Các shard copy được gán lên data node theo chính sách allocation.

```mermaid
flowchart LR
    API["Ứng dụng Java / Spring Boot"] --> I["Index catalog-products-v1"]
    I --> P0["Primary 0"]
    I --> P1["Primary 1"]
    I --> P2["Primary 2"]
    P0 --> R0["Replica 0"]
    P1 --> R1["Replica 1"]
    P2 --> R2["Replica 2"]
    API -->|Search qua alias| A["Alias catalog-products-read"]
    A --> I
```

Sơ đồ biểu diễn quan hệ logic, **không mô tả vị trí vật lý**: primary và replica của cùng shard ID phải được phân bố trên các node khác nhau khi được gán. Cluster còn xét dung lượng đĩa, tier, awareness và các điều kiện khác trước khi đặt shard.

Khi ứng dụng gửi một yêu cầu ghi, Elasticsearch định tuyến document đến primary shard phù hợp rồi phối hợp sao chép tới replica đang tham gia. Thao tác ghi thành công **không nhất thiết đồng nghĩa** document có thể được tìm thấy ngay bằng `_search`: dữ liệu phải đi qua một lần **refresh** thích hợp để mở lại các cấu trúc phục vụ tìm kiếm. Refresh **khác** với transaction, flush và snapshot.

| Thông số | Điều khiển gì? | Đơn vị | Có cập nhật trực tiếp trên index đang mở? |
|---|---|---|---|
| `index.number_of_shards` | Số primary shard của index | Số nguyên dương | **Không**; đặt khi tạo index, muốn đổi thường tạo index mới hoặc dùng split/shrink theo điều kiện |
| `index.number_of_replicas` | Số replica **cho mỗi** primary | Số nguyên không âm | **Có**; cluster sẽ tạo hoặc bỏ các replica theo điều kiện phân bổ |
| `index.refresh_interval` | Lịch refresh định kỳ của shard | Khoảng thời gian, ví dụ `1s`, `5s`, `30s`; `-1` tắt refresh định kỳ | **Có**; ảnh hưởng độ trễ nhìn thấy thay đổi qua search và chi phí indexing |

Giá trị mặc định và hành vi tối ưu hóa có thể phụ thuộc phiên bản, môi trường triển khai và template. Vì vậy hãy **đọc effective settings** của index thực tế trước khi kết luận hệ thống dùng giá trị nào. Ví dụ trong bài dùng cấu hình tường minh để không phụ thuộc vào mặc định.

## 2. `number_of_shards`: số primary shard

### 2.1. Cơ chế

Nếu tạo index với:

```json
{
  "settings": {
    "number_of_shards": 3
  }
}
```

Elasticsearch tạo **ba primary shard**, thường có shard ID `0`, `1`, `2`. Mỗi document được gán vào một primary shard theo cơ chế routing. Khi truy vấn toàn index, Elasticsearch thường phối hợp kết quả từ **một shard copy của mỗi primary shard group liên quan**.

Có nhiều primary shard giúp phân bố công việc giữa nhiều data node, nhưng đồng thời tăng chi phí vận hành. **Không có công thức “càng nhiều shard càng nhanh”.**

| Thiết kế | Lợi ích có thể có | Rủi ro cần đo |
|---|---|---|
| Ít primary shard | Ít metadata, ít overhead và ít fan-out truy vấn | Mỗi shard lớn, khả năng phân tán ghi/tìm kiếm hạn chế, recovery dài |
| Nhiều primary shard | Có thêm đơn vị song song để phân phối lên node | Shard quá nhỏ, nhiều Lucene index, tốn RAM/CPU và chi phí merge/recovery |
| Primary shard kích thước hợp lý | Cân bằng khả năng phân tán và chi phí quản lý | Phải kiểm thử theo lượng dữ liệu và loại truy vấn thực tế |
| Dữ liệu phân bố lệch giữa shard | Không có lợi ích riêng | Hot shard, đĩa/node lệch, P95/P99 tăng dù số shard nhìn có vẻ đủ |

Một index nhỏ với vài nghìn document có thể chạy tốt trên **một primary shard**. Một index lớn hơn, có lượng ghi hoặc truy vấn cao, có thể cần nhiều primary shard. Hãy quyết định theo **dung lượng Lucene trên primary**, tốc độ tăng trưởng, CPU, SSD, throughput, độ trễ search, thời gian recovery và các ràng buộc routing. Những con số tham khảo về kích thước shard chỉ là điểm khởi đầu để benchmark, không phải ngưỡng tuyệt đối.

### 2.2. Có thể đổi `number_of_shards` sau khi tạo không?

**Không thể cập nhật trực tiếp** `index.number_of_shards` cho một index đã tạo bằng `PUT /{index}/_settings`. Đây là **static index setting** được quyết định lúc tạo index; đóng rồi mở lại index cũng không tự biến nó thành dynamic setting.

Khi cần đổi số primary:

- Tạo **index mới** với số shard và mapping mong muốn, **reindex/catch-up** dữ liệu, kiểm thử rồi chuyển alias.
- Xem xét **split index** hoặc **shrink index** nếu phù hợp với các điều kiện kỹ thuật cụ thể (trạng thái index, số shard đích, routing, vị trí shard và quy trình thao tác).
- Với **data stream** hoặc index theo vòng đời, chỉnh template áp dụng cho **backing index tạo sau**, kết hợp rollover theo quy trình phù hợp.

Không tự động “tăng gấp đôi shard” bằng cách thêm node: thêm node chỉ mở rộng tài nguyên cluster, không thay đổi số primary shard đã thiết kế của từng index.

### 2.3. Khi routing làm shard nóng

Routing mặc định thường dựa vào ID document. Nếu ứng dụng cung cấp custom `routing` theo tenant, nhiều document của một tenant lớn có thể dồn về cùng một shard ID. Khi đó tăng số primary cho index mới cũng chưa chắc tách được toàn bộ dữ liệu của một routing key.

Ví dụ:

```http
PUT /tenant-events/_doc/event-001?routing=tenant-a
{
  "tenant_id": "tenant-a",
  "event_type": "opened_page"
}
```

Muốn nhận diện hot shard, cần xem dung lượng, tốc độ indexing và search theo shard/node; không chỉ nhìn số lượng shard trên mỗi node. Khi dùng routing tùy biến, các thao tác GET/UPDATE/DELETE liên quan cũng cần truyền routing đúng theo mô hình đã chọn.

## 3. `number_of_replicas`: số bản sao cho mỗi primary

### 3.1. Cách tính số shard copy

Nếu `P` là số primary shard và `R` là số replica trên mỗi primary, ta có:

```text
Primary shards = P
Replica shards = P × R
Tổng shard copies = P × (R + 1)
Dung lượng shard copy ≈ D × (R + 1)
```

Trong đó `D` là dung lượng index trên **các primary shard**; công thức dung lượng là xấp xỉ và chưa bao gồm mọi thành phần vận hành, headroom cho segment merge, translog, recovery và disk watermarks.

Ví dụ index có **3 primary**, dữ liệu primary tổng cộng **90 GiB**:

| `number_of_replicas` | Primary | Replica | Tổng shard copy | Dung lượng copy ước tính |
|---:|---:|---:|---:|---:|
| `0` | 3 | 0 | 3 | ~90 GiB |
| `1` | 3 | 3 | 6 | ~180 GiB |
| `2` | 3 | 6 | 9 | ~270 GiB |

Mỗi document vẫn là **một document logic** trong index; thêm replica không làm `hits.total` của tìm kiếm tự nhân lên hai hoặc ba lần.

### 3.2. Replica giúp gì?

1. **Khả dụng và phục hồi:** Nếu node đang giữ primary hỏng, một replica đồng bộ phù hợp có thể được promote thành primary sau khi cluster điều phối.
2. **Năng lực phục vụ đọc:** Nhiều shard copy ở các node có tài nguyên có thể giúp phân phối các **request tìm kiếm đồng thời**.
3. **Khả năng chịu lỗi phần cứng:** Có thể tiếp tục phục vụ phần dữ liệu liên quan trong một số tình huống mất node khi còn copy phù hợp.

Đổi lại, mỗi replica cần dung lượng lưu trữ, network, CPU và chi phí xử lý ghi/merge. **Replica không nhất thiết làm giảm latency của một request search đơn lẻ**, vì Elasticsearch thường chọn một copy của mỗi shard group cho request đó. Nó cũng **không thay thế snapshot**: thao tác xóa nhầm hoặc cập nhật nhầm có thể lan sang mọi bản sao.

### 3.3. Cần bao nhiêu data node?

Elasticsearch không đặt primary và replica cùng shard ID lên **cùng một node**. Do đó để gán toàn bộ bản copy của một shard group, điều kiện số lượng tối thiểu thường là:

```text
number_of_data_nodes_eligible >= number_of_replicas + 1
```

Đây là **điều kiện cần**. Data node còn phải đáp ứng disk watermarks, vai trò data tier, allocation filtering, awareness và dung lượng dự phòng.

Ví dụ:

- **1 data node**, `number_of_replicas=1`: primary được gán nhưng replica thường `UNASSIGNED` → cluster/index có thể `yellow`.
- **2 data node đủ điều kiện**, `number_of_replicas=1`: có thể đặt một primary và replica của nó trên hai node; trạng thái `green` còn phụ thuộc những ràng buộc khác.
- **2 data node**, `number_of_replicas=2`: không thể gán đủ **3 shard copy** của cùng một primary vào ba node khác nhau; cần ít nhất node thứ ba đủ điều kiện.

Nếu yêu cầu chịu lỗi cả **availability zone**, không chỉ đếm node: phải thiết kế topology và allocation awareness theo zone. Hai node ở cùng zone có thể cùng mất kết nối. Replica và quorum của các master-eligible node là hai yếu tố thiết kế khác nhau.

### 3.4. `number_of_replicas` là dynamic setting

Có thể thay đổi sau khi tạo index:

```http
PUT /catalog-products-v1/_settings
{
  "index": {
    "number_of_replicas": 2
  }
}
```

Nếu thao tác cập nhật settings được chấp nhận, Elasticsearch sẽ tìm cách tạo các replica bổ sung. **Acknowledgement của request không bảo đảm tất cả replica đã hoàn thành phân bổ hoặc recovery**. Sau đó cần xem `/_cluster/health` và `/_cat/shards`.

Giảm replica từ 1 về 0 cũng có thể thực hiện động, nhưng đánh đổi khả năng chịu lỗi. Không nên giảm replica trên production chỉ để “đổi màu từ yellow sang green” mà chưa hiểu yêu cầu SLA.

Một setting liên quan là `index.auto_expand_replicas`; nếu hệ thống bật cơ chế này, số replica có thể được điều chỉnh theo số node phù hợp. Hãy kiểm tra cấu hình thực thay vì đồng thời suy đoán giá trị replica cố định và cơ chế tự động.

## 4. `refresh_interval`: độ tươi của kết quả tìm kiếm

### 4.1. Refresh là gì?

Elasticsearch có tính chất **near real-time search**. Sau khi một document được lập chỉ mục, dữ liệu đã được tiếp nhận cho thao tác ghi nhưng có thể **chưa xuất hiện trong kết quả `_search`** cho tới khi shard được refresh.

Refresh mở các segment/reader phục vụ search để nhìn thấy các thay đổi đã được lập chỉ mục. Refresh không đồng nghĩa:

- **Flush**: quy trình liên quan commit Lucene và translog, phục vụ cơ chế lưu bền/phục hồi.
- **Snapshot**: bản sao lưu có thể dùng để khôi phục index/cluster.
- **Replication**: duy trì những shard copy phù hợp trên node khác.
- **Transaction nghiệp vụ** giữa Elasticsearch và cơ sở dữ liệu quan hệ.

Ví dụ một thao tác `PUT /catalog-products-v1/_doc/P001` có thể nhận `201 Created`, nhưng ngay sau đó `GET /catalog-products-v1/_search` chưa tìm thấy P001 vì chưa refresh. Trong khi đó **Get API theo ID** có thể nhìn thấy phiên bản mới bằng cơ chế realtime GET theo ngữ nghĩa endpoint.

```mermaid
sequenceDiagram
    participant App as Spring Boot API
    participant ES as Elasticsearch
    participant Search as Search reader
    App->>ES: Index document P001
    ES-->>App: 201 Created
    App->>ES: _search
    ES->>Search: Truy vấn reader hiện tại
    Search-->>ES: Có thể chưa thấy P001
    ES-->>App: HTTP 200, không có hit P001
    Note over ES,Search: Refresh mở reader mới
    App->>ES: _search
    ES->>Search: Truy vấn reader đã refresh
    Search-->>ES: Có thể thấy P001
    ES-->>App: HTTP 200, có hit P001
```

Đây là sơ đồ minh họa thứ tự; việc tìm thấy document còn phụ thuộc Query DSL, analyzer, routing, quyền truy cập và dữ liệu thực.

### 4.2. Đặt khoảng refresh định kỳ

Ví dụ:

```json
{
  "settings": {
    "refresh_interval": "5s"
  }
}
```

Ý nghĩa:

| Giá trị | Hành vi chính | Tình huống cân nhắc |
|---|---|---|
| `"1s"` | Refresh định kỳ với khoảng mục tiêu ngắn | Cần dữ liệu mới xuất hiện khá nhanh; đánh giá chi phí refresh |
| `"5s"` hoặc `"10s"` | Giãn thời gian refresh | Chấp nhận dữ liệu tìm kiếm trễ hơn để giảm overhead |
| `"30s"` | Giãn thêm refresh, có thể phù hợp giai đoạn ingest nặng | Kiểm tra lại trải nghiệm search và kỳ vọng độ tươi |
| `"-1"` | Vô hiệu hóa **refresh định kỳ** | Bulk load hoặc xử lý đặc biệt; cần kế hoạch refresh lại |

Một số phiên bản/cấu hình Elasticsearch có cơ chế tối ưu refresh cho những shard không được tìm kiếm trong một khoảng thời gian. Do đó, **không được đồng nhất setting với cam kết “sau đúng N giây là tìm thấy document”**. Trong quá trình vận hành còn có tải node, refresh scheduler, routing, sao chép và những cơ chế refresh tường minh.

Tham số `refresh_interval` **không làm thao tác ghi kém bền vững chỉ vì đặt dài hơn**; nó chủ yếu ảnh hưởng lịch mở dữ liệu cho search. Chi tiết bảo đảm lưu bền còn phụ thuộc write acknowledgement, translog và cấu hình hệ thống.

### 4.3. Độ tươi tìm kiếm và chi phí hiệu năng

Refresh thường xuyên có thể tăng số segment nhỏ, tốn công mở reader, quản lý cache và tạo thêm nhu cầu merge khi indexing liên tục. Giãn khoảng refresh có thể giúp tăng throughput ghi trong một số workload, nhưng đổi lại các kết quả tìm kiếm và aggregation có thể chưa chứa document mới.

**Câu hỏi để chọn khoảng thời gian:**

- Người dùng có yêu cầu “vừa đăng bài là tìm thấy ngay” hay có thể chấp nhận chậm 5–10 giây?
- Dữ liệu có được đọc qua search liên tục hay chủ yếu ghi theo batch?
- Mục tiêu là indexing throughput hay search freshness?
- Màn hình nghiệp vụ có đối chiếu giá, tồn kho hoặc quyền truy cập từ nguồn dữ liệu có thẩm quyền hay không?

Ví dụ hệ thống nạp log theo batch có thể chấp nhận refresh thưa hơn; ứng dụng soạn thảo cần “lưu xong tìm thấy ngay” có thể dùng **`refresh=wait_for`** với từng thao tác cần hành vi đó, cùng đánh giá latency.

### 4.4. `refresh_interval`, `refresh=true` và `refresh=wait_for`

Đây là ba cơ chế dễ bị nhầm:

| Cơ chế | Tác dụng | Chi phí và giới hạn |
|---|---|---|
| `index.refresh_interval` | Đặt lịch refresh định kỳ | Không cam kết mỗi thao tác ghi có thể được search nhìn thấy ngay |
| `refresh=true` trong API ghi có hỗ trợ | Yêu cầu refresh trực tiếp những shard liên quan khi thao tác hoàn tất | Có thể tạo nhiều segment nhỏ, tăng chi phí ghi/search khi dùng thường xuyên |
| `refresh=wait_for` trong API ghi có hỗ trợ | Đợi một refresh phù hợp làm dữ liệu ghi mới hiển thị cho search | Tăng thời gian chờ response; không tự tạo refresh định kỳ khi đã tắt hoàn toàn |

Ví dụ index một document và đợi search visibility:

```http
PUT /catalog-products-v1/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth chống ồn",
  "price": 1590000
}
```

Khi dùng `refresh=wait_for` với `refresh_interval=-1`, **không có refresh định kỳ để đánh thức request đang chờ**. Trong nhiều tình huống phải chủ động refresh hoặc thay đổi setting trước khi chờ; không thiết kế request latency nhạy cảm phụ thuộc vào chờ không giới hạn. Một số hành vi khác có thể kích hoạt refresh trong những điều kiện nội bộ, nên không mô tả `-1` là “cấm mọi refresh”.

Refresh tường minh của index:

```http
POST /catalog-products-v1/_refresh
```

Lệnh này thường nên dùng cho **kiểm thử hoặc nhu cầu điều khiển rõ ràng**, không gọi sau từng document trong pipeline ingest. Một response refresh cho biết trạng thái thao tác trên shard, **không thay cho bảo đảm consistency xuyên hệ thống**.

## 5. Thực hành: tạo index với đủ ba settings

Giả sử xây dựng search index cho sản phẩm, có 3 primary, 1 replica và refresh interval 5 giây:

```http
PUT /catalog-products-v1
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "refresh_interval": "5s"
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "updated_at": { "type": "date" }
    }
  },
  "aliases": {
    "catalog-products-read": {},
    "catalog-products-write": {
      "is_write_index": true
    }
  }
}
```

Giải thích:

- `number_of_shards=3` quyết định cấu trúc index lúc tạo.
- `number_of_replicas=1` yêu cầu một replica cho mỗi primary, tổng **3 primary + 3 replica = 6 shard copy**.
- `refresh_interval=5s` cho phép search chấp nhận độ trễ cập nhật tùy hoạt động refresh.
- `name` dùng kiểu `text` cho full-text, `name.raw` dùng `keyword` để lọc/sắp xếp chính xác khi cần.
- Hai alias để ứng dụng làm việc với tên logic `catalog-products-read` và `catalog-products-write`, tránh phụ thuộc tên index phiên bản.

Ví dụ này giả định tên index/alias chưa tồn tại. Nếu index tồn tại hoặc alias xung đột với tên index khác, thao tác tạo có thể thất bại. Mọi request tạo hoặc sửa tài nguyên cần quyền phù hợp và nên chạy trong môi trường học tập.

### 5.1. Đọc lại index settings

```http
GET /catalog-products-v1/_settings
```

Response rút gọn, các metadata khác có thể xuất hiện:

```json
{
  "catalog-products-v1": {
    "settings": {
      "index": {
        "number_of_shards": "3",
        "number_of_replicas": "1",
        "refresh_interval": "5s"
      }
    }
  }
}
```

Các giá trị setting dạng số **có thể được biểu diễn thành chuỗi JSON** trong response. Đừng phụ thuộc vào kiểu JSON number khi parse API settings.

Để đọc có tên field phẳng:

```http
GET /catalog-products-v1/_settings?flat_settings=true
```

Nếu muốn kiểm tra cả các mặc định không khai báo tường minh:

```http
GET /catalog-products-v1/_settings?include_defaults=true
```

**Phân biệt:** setting do người dùng khai báo, default do Elasticsearch cung cấp và setting áp dụng thông qua index template. Khi debug “tại sao index mới có 1 hay 3 primary?”, hãy truy lại template được áp dụng tại thời điểm tạo, thay vì chỉ nhìn tên index.

### 5.2. Ghi document qua write alias và tìm qua read alias

```http
PUT /catalog-products-write/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth chống ồn",
  "category": "audio",
  "price": 1590000,
  "updated_at": "2026-11-29T10:00:00Z"
}
```

```http
GET /catalog-products-read/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  },
  "size": 10
}
```

Đọc phản hồi:

- Ghi mới có thể trả `201 Created` cùng `result:"created"`; ghi đè có thể trả `200 OK` và `result:"updated"`, tùy API và trạng thái document.
- Search thường trả HTTP `200` với `hits.hits[]`; không có hit vẫn là kết quả hợp lệ.
- `refresh=wait_for` được dùng để minh họa việc đợi cho document mới có thể xuất hiện qua search; không dùng đại trà nếu hệ thống cần ingest lượng lớn.
- Search query, analyzer và mapping vẫn quyết định document có khớp hay không. Có refresh không đồng nghĩa mọi query sẽ thấy document.

### 5.3. Kiểm tra số shard và trạng thái cluster

```http
GET /_cat/shards/catalog-products-v1?v&h=index,shard,prirep,state,docs,store,node
```

```http
GET /_cluster/health/catalog-products-v1?level=shards
```

Bảng `_cat/shards` cho biết shard ID, `p`/`r`, node và trạng thái như `STARTED` hoặc `UNASSIGNED`. Health API trả `green`, `yellow` hoặc `red` theo trạng thái allocation:

| Trạng thái | Giải thích ngắn |
|---|---|
| `green` | Primary và replica shard dự kiến đều được gán |
| `yellow` | Primary được gán nhưng thiếu ít nhất một replica |
| `red` | Có primary shard chưa được gán |

Nếu ví dụ chạy trên cluster **chỉ có một data node**, trạng thái có thể `yellow` vì không có node khác để đặt replica. Index vẫn có thể tìm kiếm và ghi khi primary phù hợp sẵn sàng; tình trạng này không đồng nghĩa mọi document đều mất.

Để giải thích shard chưa được gán:

```http
POST /_cluster/allocation/explain
{}
```

Phần `node_allocation_decisions` và `deciders` của response có thể chỉ ra thiếu node, giới hạn disk, tier hoặc awareness. Không nên sửa settings theo cảm tính trước khi đọc nguyên nhân.

## 6. Thay đổi dynamic settings và kiểm chứng tác động

Có thể cập nhật cả replica lẫn refresh interval của index đang hoạt động:

```http
PUT /catalog-products-v1/_settings
{
  "index": {
    "number_of_replicas": 2,
    "refresh_interval": "10s"
  }
}
```

Hệ quả dự kiến:

1. Primary vẫn là **3**.
2. Replica yêu cầu tăng thành **6**, tổng shard copy là **9**.
3. Hệ thống cần đủ data node và điều kiện allocation để tạo hai replica của mỗi primary.
4. Dung lượng lưu trữ và chi phí sao chép tăng; thời gian tạo/recovery các replica mới phụ thuộc tải và mạng.
5. Khoảng refresh định kỳ được giãn từ `5s` thành `10s`, có thể giảm overhead nhưng làm dữ liệu mới được search nhìn thấy muộn hơn.

Kiểm tra sau cập nhật:

```http
GET /catalog-products-v1/_settings?flat_settings=true
GET /_cat/shards/catalog-products-v1?v&h=shard,prirep,state,store,node
GET /_cluster/health/catalog-products-v1
```

**Lưu ý:** Elasticsearch có thể báo cập nhật settings thành công khi một số replica chưa được phân bổ. Nếu `yellow` kéo dài, phải xem allocation, capacity và số node.

### 6.1. Tạm dừng refresh định kỳ khi nạp dữ liệu lớn

Trong một pipeline nhập dữ liệu kiểm soát được, có thể cân nhắc:

```http
PUT /catalog-products-v1/_settings
{
  "index": {
    "refresh_interval": "-1"
  }
}
```

Sau khi quá trình ingest kết thúc:

```http
PUT /catalog-products-v1/_settings
{
  "index": {
    "refresh_interval": "5s"
  }
}
```

Và nếu cần đưa dữ liệu hiện có vào search ngay trong bài thực hành:

```http
POST /catalog-products-v1/_refresh
```

Dùng `-1` khi thực sự chấp nhận dữ liệu **không xuất hiện theo lịch định kỳ**. Nếu job dừng giữa chừng và không phục hồi setting, search có thể tiếp tục trả dữ liệu cũ cho tới khi refresh khác xảy ra. Do đó pipeline cần cơ chế **finally/rollback cấu hình**, observability và quy trình khôi phục sau lỗi.

Tạm tăng `refresh_interval` không giải quyết được một hệ thống quá tải do mapping phức tạp, phân bố shard lệch, disk I/O hoặc số request Bulk quá lớn; hãy đo nguyên nhân thực tế.

### 6.2. Không dùng `PUT /_settings` để sửa primary shard

Request sau là **ví dụ sai, không chạy**:

```http
PUT /catalog-products-v1/_settings
{
  "index": {
    "number_of_shards": 6
  }
}
```

Elasticsearch không chấp nhận thay đổi static setting này sau khi index được tạo. Để từ 3 primary chuyển sang 6 primary, cần thiết kế **index mới + di chuyển dữ liệu + chuyển alias**, hoặc dùng split/shrink khi điều kiện kỹ thuật cho phép. Nên xác nhận mapping, shard count, routing và alias hiện tại trước khi lập kế hoạch.

## 7. Index template: áp dụng settings cho những index tạo sau

Khi ứng dụng tạo các index mới theo phiên bản hoặc dùng rollover, thiết lập thủ công dễ dẫn đến các index có cấu hình không nhất quán. **Composable index template** cho phép khai báo settings/mappings dùng khi tạo index phù hợp với index pattern.

Ví dụ:

```http
PUT /_index_template/catalog-products-template
{
  "index_patterns": ["catalog-products-v*"],
  "priority": 200,
  "template": {
    "settings": {
      "number_of_shards": 3,
      "number_of_replicas": 1,
      "refresh_interval": "5s"
    },
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "name": { "type": "text" },
        "category": { "type": "keyword" },
        "price": { "type": "long" },
        "updated_at": { "type": "date" }
      }
    }
  }
}
```

Kiểm thử template áp dụng cho tên index mới:

```http
POST /_index_template/_simulate_index/catalog-products-v2
```

Chú ý:

- Template ảnh hưởng **index được tạo sau**, không tự đổi số primary shard của `catalog-products-v1`.
- Khi tạo index với settings/mapping tường minh, cách hợp nhất và ưu tiên có thể làm cấu hình thực tế khác template; luôn đọc lại `_settings`/`_mapping`.
- Các index pattern có thể chồng lấn; `priority` và thành phần template quyết định cấu hình kết quả. Tránh xung đột với template tích hợp sẵn bằng cách thiết kế pattern/priority có chủ đích.
- Alias có thể được khai báo trong template khi phù hợp, nhưng khi xây dựng chu trình chuyển phiên bản cần kiểm soát alias nào được gán cho index cũ/mới, đặc biệt write alias. Ví dụ trên **không gán alias tự động** để tránh nhầm hai write targets.

Nếu thay template từ `number_of_shards=3` thành `6`, chỉ các index **tạo sau khi thay đổi** mới có cơ hội nhận giá trị mới theo template hiệu lực.

## 8. Dùng alias để đổi số primary shard an toàn hơn

**Alias** là tên logic trỏ đến một hoặc nhiều index; ứng dụng có thể truy cập qua alias để tách tên index vật lý khỏi API. Alias **không tự di chuyển document** và không làm thay đổi static settings của index cũ.

Giả sử hệ thống đang có:

```text
catalog-products-read  -> catalog-products-v1 (3 primary)
catalog-products-write -> catalog-products-v1 (3 primary)
```

Sau khi đo throughput, quyết định index phiên bản mới cần **6 primary shard**. Quy trình mẫu:

1. Tạo `catalog-products-v2` với mapping, analyzer, `number_of_shards=6` và replica/refresh theo thiết kế.
2. Sao chép dữ liệu từ v1 sang v2 bằng `_reindex` hoặc pipeline dữ liệu phù hợp.
3. Xử lý mọi cập nhật xảy ra khi reindex chạy, bằng **outbox/CDC, cơ chế catch-up hoặc khoảng đóng băng ghi có kiểm soát**.
4. Kiểm tra document count, dữ liệu, analyzer, Query DSL, aggregation, truy vấn hiệu năng và khả năng phục hồi.
5. Chuyển read/write aliases trong một thao tác `_aliases` có kiểm soát; theo dõi hậu triển khai và chuẩn bị kế hoạch rollback.

Tạo index mới:

```http
PUT /catalog-products-v2
{
  "settings": {
    "number_of_shards": 6,
    "number_of_replicas": 1,
    "refresh_interval": "5s"
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "updated_at": { "type": "date" }
    }
  }
}
```

Ví dụ reindex:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2"
  }
}
```

**Quan trọng:** `_reindex` ở đây là bước sao chép một lần. Nó **không tự đồng bộ những thay đổi đến sau**, không tự bảo đảm thứ tự update/delete, và không biến quá trình chuyển index thành một transaction giữa hệ thống nguồn, Elasticsearch v1 và Elasticsearch v2. Cần bảo đảm mapping tương thích, quyền truy cập và chiến lược nhất quán dữ liệu trước khi chuyển alias.

Khi đã xác nhận v2 đầy đủ, chuyển cả hai alias bằng một request:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "catalog-products-v1",
        "alias": "catalog-products-read"
      }
    },
    {
      "add": {
        "index": "catalog-products-v2",
        "alias": "catalog-products-read"
      }
    },
    {
      "remove": {
        "index": "catalog-products-v1",
        "alias": "catalog-products-write"
      }
    },
    {
      "add": {
        "index": "catalog-products-v2",
        "alias": "catalog-products-write",
        "is_write_index": true
      }
    }
  ]
}
```

Các hành động alias được thực hiện như một cập nhật metadata cluster có tính nguyên tử của thao tác alias. Tuy vậy **atomic alias switch không đồng nghĩa đồng bộ dữ liệu xuyên index là nguyên tử**. Nếu ứng dụng vẫn ghi vào v1 trong khoảng giữa reindex và chuyển write alias, dữ liệu có thể thiếu ở v2. Thiết kế cutover phải giải quyết write race bằng tạm dừng ghi, sự kiện bù, versioning hoặc quy trình tương đương.

Kiểm tra sau chuyển:

```http
GET /_alias/catalog-products-read
GET /_alias/catalog-products-write
GET /catalog-products-v2/_settings?flat_settings=true
```

Lưu ý nếu write alias trỏ nhiều index, phải xác định đúng `is_write_index`. Với một alias đọc trỏ nhiều index, search có thể tìm trên toàn bộ index được trỏ đến; với write request, Elasticsearch cần mục tiêu ghi rõ ràng theo quy tắc alias.

Trong kiến trúc Java/Spring Data Elasticsearch, dùng read/write alias trong cấu hình repository/search service có thể giúp không phải triển khai lại code mỗi lần đổi tên index vật lý, nếu thư viện và cơ chế routing trong dự án được cấu hình phù hợp.

## 9. Quan sát, benchmark và chọn thông số có cơ sở

### 9.1. Chọn shard theo dữ liệu và độ trễ

Đặt câu hỏi:

- Sau 3, 6, 12 tháng, index sẽ có bao nhiêu GiB dữ liệu **primary**?
- Tốc độ nhập mới, cập nhật và xóa document là bao nhiêu?
- Search dùng analyzer tiếng Việt, relevance scoring, aggregation, nested document hay vector kNN không?
- P50/P95/P99 search, thông lượng ghi và thời gian phục hồi cần đạt mức nào?
- Có bao nhiêu data node, CPU, SSD, băng thông và dung lượng dự phòng?

Ví dụ hệ thống dự báo dữ liệu primary **120 GiB**:

| Phương án | Primary | Replica | Copy | Dung lượng primary/shard trung bình | Dung lượng copy ước tính |
|---|---:|---:|---:|---:|---:|
| A | 3 | 1 | 6 | 40 GiB | 240 GiB |
| B | 6 | 1 | 12 | 20 GiB | 240 GiB |
| C | 6 | 2 | 18 | 20 GiB | 360 GiB |

Cả A và B đều lưu xấp xỉ cùng số byte copy vì cùng replica count; B có nhiều shard hơn, dễ phân tán theo nhiều đơn vị nhỏ nhưng overhead và fan-out search cũng tăng. C có thể hỗ trợ thêm bản sao khi đủ node nhưng tăng lưu trữ/replication. **Không kết luận phương án thắng chỉ từ bảng**.

### 9.2. Benchmark `refresh_interval`

Trong một môi trường có dữ liệu và phần cứng tương đương production, thử cùng workload với các interval ví dụ `1s`, `5s`, `15s` rồi đo:

1. **Indexing throughput:** document/s hoặc MiB/s, latency Bulk, rejected operations và merge/refresh activity.
2. **Search latency:** P50/P95/P99, QPS và độ phức tạp của Query DSL/aggregation.
3. **Search freshness:** độ trễ từ khi API ghi được xác nhận đến khi truy vấn mục tiêu tìm thấy thay đổi.
4. **Tài nguyên:** CPU, heap, disk I/O, số segment, network và thời gian recovery.
5. **Nghiệp vụ:** tỷ lệ request cần đọc ngay sau ghi, mức độ chấp nhận dữ liệu có độ trễ và cách đồng bộ với hệ thống giao dịch.

Tối ưu `refresh_interval` có thể có lợi cho hệ thống ingest nặng, nhưng khoảng quá dài có thể khiến người dùng hiểu nhầm dữ liệu không được lưu. Thiết kế UX và SLO cần phù hợp.

### 9.3. API quan sát quan trọng

```http
GET /catalog-products-v1/_settings?include_defaults=true
GET /_cat/indices/catalog-products-v1?v&h=health,status,index,pri,rep,docs.count,store.size,pri.store.size
GET /_cat/shards/catalog-products-v1?v&h=index,shard,prirep,state,docs,store,node
GET /_cluster/health/catalog-products-v1
GET /_nodes/stats/indices/refresh
```

| Dấu hiệu | Cần kiểm tra |
|---|---|
| `pri`/`rep` không đúng kỳ vọng | Settings hiệu lực, template, index đích và trạng thái tạo index |
| Index `yellow` sau tăng replica | Số data node, disk threshold, allocation, tier, zone awareness |
| Indexing chậm sau giảm refresh interval | CPU, merge/refresh time, segment count, tốc độ Bulk |
| Search trả dữ liệu cũ | Refresh thực tế, write/read alias có trỏ cùng dữ liệu không, độ trễ ingestion |
| Search P99 cao khi tăng shard count | Fan-out, cache, shard skew, điều phối và aggregation |
| Dữ liệu sai sau chuyển alias | Reindex/catch-up, mapping/analyzer, write race, alias targets |

`_cat` tiện quan sát bằng mắt; với ứng dụng giám sát, nên dùng API JSON hoặc hệ thống monitoring phù hợp và không dựa vào việc parse cột văn bản không ổn định.

## 10. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| Chọn quá nhiều primary vì nghĩ “nhiều shard chắc chắn nhanh” | Overhead Lucene/metadata, fan-out, P99 cao | Benchmark với quy mô index thật, theo dõi overhead |
| Chọn quá ít primary cho dữ liệu tăng mạnh | Shard lớn, ít phân tán, recovery dài | Thiết kế dung lượng tương lai; chuẩn bị reindex/rollover |
| Nghĩ `number_of_shards` có thể chỉnh như replica | Gọi API update settings thất bại | Tạo index mới hoặc split/shrink theo điều kiện |
| Tăng replica nhưng không có data node đủ điều kiện | Replica `UNASSIGNED`, index `yellow` | Bổ sung capacity/điều chỉnh allocation đúng yêu cầu |
| Coi replica là backup | Xóa nhầm hoặc lỗi logic lan sang replica | Snapshot/restore và nguồn dữ liệu gốc phù hợp |
| Tưởng replica tăng tốc mọi search đơn lẻ | Không giảm latency như kỳ vọng, chi phí tăng | Đo thông lượng đọc đồng thời và tài nguyên |
| Đặt `refresh_interval=-1` rồi quên bật lại | Search có thể không thấy thay đổi mới theo lịch | Khôi phục setting và refresh có kiểm soát khi job hoàn tất |
| Gọi `refresh=true` sau từng document | Ghi chậm, nhiều segment nhỏ, chi phí merge cao | Ưu tiên Bulk, refresh interval hợp lý, `wait_for` khi cần |
| Coi refresh giống fsync/commit/backup | Đánh giá sai tính bền vững dữ liệu | Phân biệt refresh, translog, flush, replica, snapshot |
| Chuyển alias khi reindex chưa catch-up | Bỏ sót hoặc ghi đè thay đổi mới | CDC/outbox, versioning, kiểm tra dữ liệu và cutover có kế hoạch |
| Đổi template rồi mong index cũ tự đổi shard | Index cũ giữ cấu trúc cũ | Tạo backing/index mới, chuyển dữ liệu/alias |
| Chỉ kiểm tra HTTP 200 từ Search | Có thể bỏ qua timeout hoặc shard failure | Đọc `timed_out`, `_shards.failed` và SLO của ứng dụng |

## 11. Bài tập thực hành

### Bài 1 — Tạo và đọc settings

Tạo index `training-products-v1` với `number_of_shards=2`, `number_of_replicas=1`, `refresh_interval="3s"`, mapping gồm `name:text`, `category:keyword` và `price:long`. Dùng `GET /training-products-v1/_settings` và `_cat/shards` kiểm tra cấu hình. Nêu trạng thái dự kiến nếu cluster chỉ có một data node.

### Bài 2 — Tính shard copy và dung lượng

Một index có `P=4` primary shard, `R=2` replica, dung lượng primary là 160 GiB:

1. Có bao nhiêu replica shard?
2. Tổng shard copy?
3. Dung lượng copy ước tính?
4. Cần tối thiểu bao nhiêu data node đủ điều kiện để bố trí các bản copy khác node?
5. Vì sao vẫn cần thêm headroom ngoài dung lượng tính được?

**Gợi ý:** 8 replica, 12 shard copy, khoảng 480 GiB copy, tối thiểu 3 data node phù hợp khi không có ràng buộc bổ sung.

### Bài 3 — Đo refresh visibility

Tạo một document với API Index mà **không** truyền tham số `refresh`, gọi Search ngay sau đó và đo thời gian tới khi tìm thấy. Thử lại với `refresh=wait_for`. Trong môi trường thử nghiệm, đổi `refresh_interval` giữa `1s` và `10s` rồi so sánh phân bố độ trễ, không chỉ đo một lần.

Giải thích vì sao việc search tìm thấy ngay ở một lần thử **không chứng minh** index luôn refresh ngay tại thời điểm ghi.

### Bài 4 — Thay replica khi thiếu node

Trên một cluster học tập một data node, tạo index có một replica. Quan sát `yellow`, dùng `_cluster/allocation/explain` để đọc lý do. Nêu cách đạt `green` trong môi trường thử nghiệm và phân tích vì sao việc giảm replica xuống 0 khác với bổ sung node.

### Bài 5 — Tình huống đổi primary shard

Index `training-products-v1` có hai primary, cần chuyển sang `training-products-v2` bốn primary. Viết quy trình tạo index, reindex, đồng bộ thay đổi mới, kiểm tra dữ liệu, chuyển read/write alias và rollback. Chỉ ra nơi xảy ra **write race** nếu người dùng tiếp tục cập nhật document trong khi reindex.

### Bài 6 — Chọn thiết kế cho hệ thống thật

Một dịch vụ Spring Boot quản lý 1 triệu sản phẩm; dữ liệu tìm kiếm có tên, mô tả, danh mục, giá và embedding. Hệ thống có 3 data node, cập nhật giá liên tục và yêu cầu search P95 ổn định.

Đề xuất hai phương án `number_of_shards`, `number_of_replicas`, `refresh_interval`. Nêu giả định về dung lượng index và workload, thiết kế đo search latency/index throughput, và cách kiểm tra độ trễ đồng bộ. Không suy ra cấu hình tối ưu chỉ từ số lượng 1 triệu sản phẩm.

### Bài 7 — Phân tích đúng/sai

Giải thích và sửa những phát biểu sai:

- “Index có 3 primary và 2 replica tổng cộng 5 shard copy.”
- “Có thể sửa `number_of_shards` bằng `PUT /_settings` bất kỳ lúc nào.”
- “Tăng replica từ 1 lên 2 giúp throughput search đồng thời tăng gấp đôi trong mọi hệ thống.”
- “`refresh_interval=-1` nghĩa là dữ liệu không thể được lưu vào index.”
- “`refresh=wait_for` tạo transaction giữa Elasticsearch và PostgreSQL.”
- “Đổi alias sang index mới cũng tự động chuyển toàn bộ document.”
- “Cluster `yellow` luôn có nghĩa tất cả primary shard đều mất.”

**Gợi ý:** Các câu trên đều sai; hãy đối chiếu từng câu với cơ chế shard copy, static settings, refresh và alias migration đã học.

## 12. Kiến thức cần ghi nhớ

Ba cấu hình quan trọng có thể được nhớ bằng ba câu:

1. **`number_of_shards` = chia dữ liệu như thế nào?** Đây là static setting khi tạo index; ảnh hưởng phân phối, overhead và cách thay đổi kiến trúc về sau.
2. **`number_of_replicas` = giữ bao nhiêu bản sao mỗi shard?** Đây là dynamic setting; ảnh hưởng chịu lỗi, throughput đọc đồng thời, dung lượng, chi phí ghi và allocation.
3. **`refresh_interval` = bao lâu thì dữ liệu được mở cho search theo lịch?** Đây là dynamic setting; ảnh hưởng search freshness và hiệu suất indexing nhưng không thay cho flush, replication hoặc backup.

Với ứng dụng Java/Spring Data Elasticsearch, hãy lưu ý cả **API behavior**, **độ trễ tìm kiếm sau ghi**, **shard allocation** và **read/write alias**. Chọn các giá trị theo nhu cầu, đo trên workload thực tế và lập kế hoạch reindex/alias migration khi số primary shard cần thay đổi.

# Primary shard và replica shard trong phân phối dữ liệu

## Mục tiêu bài học

Trong chương **Kiến trúc phân tán** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, primary shard và replica shard là hai khái niệm nền tảng để hiểu cách Elasticsearch lưu trữ, tìm kiếm và duy trì dữ liệu khi một node gặp sự cố.

Sau bài này, bạn có thể:

1. Phân biệt **phân vùng dữ liệu** bằng primary shard với **sao chép dữ liệu** bằng replica shard.
2. Giải thích quan hệ giữa Elasticsearch index, shard group, shard copy, Lucene index và node.
3. Mô tả đường đi của một thao tác ghi và truy vấn tìm kiếm qua các shard.
4. Tính số shard copy, nhận diện các tình huống `green`, `yellow`, `red` và giải thích việc chuyển vai trò khi primary gặp sự cố.
5. Cấu hình `number_of_shards`, `number_of_replicas`, quan sát vị trí shard và thử thay đổi số replica trong phòng lab.
6. Đánh giá các đánh đổi về dung lượng, thông lượng ghi/đọc, khả năng chịu lỗi và giới hạn của replica so với snapshot.

Bài tập trung vào cơ chế phân phối dữ liệu. Mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch sẽ sử dụng các khái niệm này trong những bài chuyên sâu hơn.

## 1. Bắt đầu từ index, shard và node

Một **Elasticsearch index** là tập hợp document ở mức logic, có mapping và settings riêng. Elasticsearch chia index thành các **primary shard**. Mỗi primary shard chứa một phần document của index và được hiện thực bên dưới bằng một **Lucene index**. Elasticsearch có thể duy trì các **replica shard** là bản sao của những phần dữ liệu này.

Một **node** là một tiến trình Elasticsearch tham gia cluster. Node có vai trò dữ liệu có thể lưu các shard copy; node có thể còn mang vai trò khác, chẳng hạn tham gia quản lý cluster hoặc điều phối truy vấn, tùy cấu hình.

| Thuật ngữ | Phạm vi | Cần ghi nhớ |
|---|---|---|
| **Index** | Tập document logic | Ví dụ `products`; ứng dụng truy vấn qua tên index |
| **Primary shard** | Một phân vùng dữ liệu của index | Mỗi document logic được định tuyến đến một primary shard |
| **Replica shard** | Bản sao của một primary shard | Chứa cùng phần dữ liệu logic của shard tương ứng |
| **Shard group** | Các bản sao của cùng một phân vùng | Gồm primary và các replica của cùng shard ID |
| **Shard copy** | Một bản thực thể của shard group | Có thể đang giữ vai trò primary hoặc replica |
| **Lucene index** | Công cụ lưu và tìm kiếm bên trong shard copy | Gồm các segment và cấu trúc như inverted index |
| **Node** | Tiến trình Elasticsearch trong cluster | Có thể chứa nhiều shard copy của các shard group khác nhau |

Ví dụ index có **2 primary shard và 1 replica cho mỗi primary**:

- Shard group **0**: một `P0` và một `R0`, có cùng tập document logic thuộc phân vùng 0.
- Shard group **1**: một `P1` và một `R1`, có cùng tập document logic thuộc phân vùng 1.
- Tổng cộng **4 shard copy**, nhưng chỉ có **2 phân vùng dữ liệu độc lập**.

Một cách phân bổ có thể xảy ra trên ba node:

```mermaid
flowchart TD
    IDX["Index: es-lab-distribution-003"] --> G0["Shard group 0"]
    IDX --> G1["Shard group 1"]
    G0 --> P0["P0: primary — Node A"]
    G0 --> R0["R0: replica — Node B"]
    G1 --> P1["P1: primary — Node B"]
    G1 --> R1["R1: replica — Node C"]
```

Đây là sơ đồ **minh họa**, không phải cam kết Elasticsearch sẽ chọn đúng các node này. Bộ phân bổ shard còn xét các ràng buộc như vai trò node, tài nguyên đĩa, cân bằng tải và phân vùng chịu lỗi.

**Quy tắc quan trọng:** Elasticsearch không đặt hai shard copy của cùng một shard group lên cùng một node. Vì vậy, `P0` và `R0` phải nằm trên các node khác nhau; `P1` và `R1` cũng vậy. Một node vẫn có thể chứa các shard copy thuộc *những shard group khác nhau*, như `R0` và `P1` ở Node B trong sơ đồ.

## 2. Primary shard phân chia dữ liệu như thế nào?

### 2.1. Mỗi document thuộc về một primary shard

Giả sử index `products` có hai primary shard. Khi ứng dụng ghi các document với `_id` lần lượt là `p01`, `p02`, `p03` và `p04`, Elasticsearch chọn **một** primary shard chịu trách nhiệm cho mỗi document.

Không thể suy ra rằng `p01` luôn vào shard 0, `p02` luôn vào shard 1, hoặc document sẽ được phân đều kiểu vòng tròn. Elasticsearch sử dụng cơ chế **routing** dựa trên giá trị định tuyến và thông số của index; cách tính cụ thể còn liên quan đến `number_of_routing_shards` và cấu hình khác. Mặc định, routing thường dựa trên `_id` của document. Nếu ứng dụng truyền custom routing, giá trị đó tham gia quyết định shard đích.

Luồng khái niệm:

```mermaid
flowchart LR
    A["Document + _id / routing"] --> B["Elasticsearch tính shard đích"]
    B --> P0["Primary shard 0"]
    B --> P1["Primary shard 1"]
    P0 --> R0["Replica của shard 0"]
    P1 --> R1["Replica của shard 1"]
```

Mũi tên từ bước chọn shard tới `P0` và `P1` biểu diễn **hai khả năng thay thế**: một document cụ thể đi vào một shard group, rồi dữ liệu của shard group đó được sao chép sang replica. Document không được ghi độc lập vào cả hai primary shard.

### 2.2. Phân chia dữ liệu mang lại lợi ích gì?

- **Phân tán lưu trữ:** các phân vùng có thể nằm trên những node dữ liệu khác nhau, cho phép index lớn hơn dung lượng một node riêng lẻ.
- **Song song hóa truy vấn:** một truy vấn tìm kiếm có thể được thực hiện trên nhiều shard group.
- **Phân tán tải ghi:** các document được định tuyến đến những primary shard khác nhau; tùy mô hình ghi, các primary có thể xử lý công việc ở những node khác nhau.

Tuy vậy, tăng số primary shard không bảo đảm truy vấn nhanh hơn. Quá nhiều shard làm tăng chi phí metadata, tài nguyên và điều phối truy vấn; primary shard quá lớn có thể gây khó khăn khi phục hồi hoặc cân bằng dữ liệu. Cần đo trên khối lượng dữ liệu và tải thực tế.

### 2.3. Giới hạn cấu hình số primary shard

`index.number_of_shards` là số primary shard được thiết lập khi tạo index và **không thể sửa trực tiếp** bằng thao tác update settings thông thường. Nếu muốn đổi cách chia dữ liệu, cần xem các quy trình phù hợp như **reindex**, **split** hoặc **shrink**, mỗi cách có điều kiện và tác động riêng.

Không nhầm `number_of_shards` với số node: một cluster có ba node vẫn có thể chứa index chỉ có một primary shard, hoặc nhiều primary shard hơn số node. Số shard và số node là hai quyết định khác nhau.

## 3. Replica shard sao chép dữ liệu để làm gì?

### 3.1. Replica giữ một bản sao logic của một primary shard

Nếu có `number_of_replicas: 1`, mỗi primary shard có thêm **một replica shard**. Nếu `number_of_replicas: 2`, mỗi primary có thêm **hai replica**. Replica không chứa một phần dữ liệu mới của index; nó lưu bản sao của phần dữ liệu mà primary tương ứng quản lý.

Ví dụ, hai primary chia document của index thành hai phần A và B:

| Shard group | Dữ liệu logic | Các copy khi có 1 replica |
|---|---|---|
| 0 | Phần A | `P0` và `R0`, đều có dữ liệu phần A |
| 1 | Phần B | `P1` và `R1`, đều có dữ liệu phần B |

**Hệ quả:** tăng replica **không tăng tổng số document logic** của index. Nếu index có 1.000 document và 1 replica cho mỗi primary, truy vấn `_count` đúng phải đếm khoảng 1.000 document logic đang nhìn thấy qua search, không phải 2.000 chỉ vì có hai bản sao.

### 3.2. Hai mục đích chính của replica

**Khả năng sẵn sàng:** khi node đang giữ primary của một shard gặp sự cố, Elasticsearch có thể chọn một replica đang đồng bộ hợp lệ để đưa lên vai trò primary. Khi cụm ổn định, Elasticsearch có thể tạo replica mới để khôi phục mức dự phòng mong muốn.

**Năng lực phục vụ đọc:** trong nhiều truy vấn, Elasticsearch có thể chọn primary *hoặc* replica của mỗi shard group để xử lý truy vấn. Khi nhiều truy vấn đồng thời, các shard copy phân bố trên nhiều node có thể giúp chia tải tìm kiếm.

Replica cũng tạo chi phí: cần dung lượng lưu trữ bổ sung, lưu lượng đồng bộ, CPU, I/O và tài nguyên cho các shard copy. Replica **không** phải một bản sao lưu tách biệt có lịch sử độc lập.

### 3.3. Công thức số shard copy

Với số primary shard là `P` và số replica **trên mỗi primary** là `R`:

\[
\text{Tổng shard copy} = P \times (1 + R)
\]

| Primary `P` | Replica/primary `R` | Tổng copy | Số phân vùng dữ liệu logic |
|---:|---:|---:|---:|
| 1 | 0 | 1 | 1 |
| 1 | 1 | 2 | 1 |
| 2 | 1 | 4 | 2 |
| 3 | 2 | 9 | 3 |
| 5 | 1 | 10 | 5 |

Nếu một shard group cần có `R + 1` copy, về nguyên tắc phải có ít nhất `R + 1` node dữ liệu phù hợp để phân bổ chúng lên các node khác nhau. **Đủ số node vẫn chưa chắc đủ điều kiện phân bổ**: dung lượng đĩa, data tier, shard allocation filtering, zone awareness và các ràng buộc khác có thể khiến một số replica chưa được đặt.

## 4. Quá trình ghi: primary xử lý trước, replica theo sau

Giả sử client gửi yêu cầu:

```http
PUT /products/_doc/p01
{
  "title": "Học Elasticsearch",
  "category": "search"
}
```

Luồng tổng quan trong cơ chế ghi sử dụng primary:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Coordinating node
    participant P as Primary shard
    participant R as Replica shard

    C->>E: PUT /products/_doc/p01
    E->>P: Định tuyến thao tác đến primary đích
    P->>P: Kiểm tra và xử lý thao tác index
    P->>R: Sao chép thao tác sang replica hợp lệ
    R-->>P: Báo trạng thái xử lý
    P-->>E: Kết quả ghi và thông tin shard
    E-->>C: Phản hồi index
```

Diễn biến chính:

1. Node nhận request xác định shard đích theo routing và chuyển thao tác đến primary đang nắm quyền của shard group.
2. Primary xử lý thao tác ghi, quản lý thứ tự và trạng thái của các thay đổi. Elasticsearch sử dụng các cơ chế như sequence number và primary term để theo dõi thao tác và hỗ trợ phục hồi.
3. Dữ liệu/thao tác cần thiết được sao chép đến các replica hợp lệ theo cơ chế replication của phiên bản và cấu hình đang chạy.
4. Client nhận kết quả, trong đó metadata `_shards` có thể cho biết các shard copy thành công hoặc lỗi cho thao tác.

Không nên coi sơ đồ là một cam kết về thứ tự byte trên đĩa, thời điểm refresh hay tình huống mọi replica đều phải đã ghi xong mới trả phản hồi. Những chi tiết về độ bền ghi, translog và điều kiện xác nhận phụ thuộc cấu hình và trạng thái cluster.

### 4.1. `wait_for_active_shards` kiểm tra điều kiện khởi đầu

Một số write API hỗ trợ `wait_for_active_shards`, ví dụ:

```http
PUT /products/_doc/p01?wait_for_active_shards=all
{
  "title": "Học Elasticsearch",
  "category": "search"
}
```

Tham số này yêu cầu số shard copy hoạt động cần thiết **trước khi tiến hành** thao tác ghi. Trong nhiều cấu hình mặc định, giá trị hiệu lực là `1`, tức yêu cầu primary đang hoạt động; giá trị `all` yêu cầu tất cả shard copy đã cấu hình phải hoạt động trước khi bắt đầu.

Cần hiểu đúng: `wait_for_active_shards` là điều kiện kiểm tra **tính sẵn sàng** của shard copy, không phải bảo đảm rằng các bước sao chép sẽ thành công trên tất cả copy hay thay thế cơ chế backup. Khi thao tác bị timeout hoặc replica lỗi, phải xem cả phản hồi thao tác và tình trạng shard.

### 4.2. Ghi thành công khác với hiển thị ngay trong search

Elasticsearch là hệ thống tìm kiếm **near real-time**. Dù primary và replica đã tiếp nhận cập nhật, truy vấn `_search` có thể chưa thấy document cho đến khi refresh đưa thay đổi vào cấu trúc có thể tìm kiếm. Các shard copy có thể có thời điểm refresh khác nhau trong một khoảng ngắn.

Đối với bài lab cần kết quả dự đoán được, có thể dùng:

```http
POST /products/_refresh
```

hoặc lựa chọn `refresh=wait_for` trên write API thích hợp. Trong ứng dụng tải cao, không ép refresh từng request vì có thể tăng chi phí segment và ảnh hưởng thông lượng ghi.

## 5. Quá trình đọc: tìm kiếm trên một shard copy của mỗi nhóm

Giả sử index có hai shard group: `0` và `1`, mỗi group gồm một primary và một replica. Khi client gửi:

```http
GET /products/_search
{
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  }
}
```

Node điều phối thường thực hiện các bước:

1. Xác định những shard group liên quan đến index và truy vấn. Nếu có routing phù hợp, phạm vi shard có thể được thu hẹp.
2. Chọn **một shard copy thích hợp cho mỗi shard group** để thực thi phần tìm kiếm ở shard đó. Copy được chọn có thể là primary hoặc replica.
3. Gửi truy vấn đến các copy được chọn; mỗi copy sử dụng Lucene index và các segment của nó để tìm các hit phù hợp.
4. Gom và sắp xếp các kết quả từ nhiều shard group; trong quy trình tìm kiếm thông thường còn có pha lấy các trường cần trả về.
5. Trả tập kết quả logic cho client. Document xuất hiện trên primary và replica không bị cộng thành hai document trong cùng một kết quả tìm kiếm.

```mermaid
flowchart TD
    Q["GET /products/_search"] --> CO["Coordinating node"]
    CO --> G0["Chọn một copy của shard group 0"]
    CO --> G1["Chọn một copy của shard group 1"]
    G0 --> S0["Lucene search trên copy được chọn"]
    G1 --> S1["Lucene search trên copy được chọn"]
    S0 --> M["Gộp hits / aggregation / sắp xếp"]
    S1 --> M
    M --> RESP["Kết quả trả về cho client"]
```

Elasticsearch có cơ chế chọn shard copy dựa trên nhiều yếu tố, trong đó có tính sẵn sàng và tình trạng thực thi. Bạn không nên giả định mọi truy vấn luôn chạy trên primary hoặc luôn chạy đều qua tất cả replica.

### Replica có giúp tìm kiếm nhanh hơn không?

Replica **có thể** cải thiện thông lượng tìm kiếm khi có nhiều yêu cầu đồng thời, bởi nhiều bản sao có thể phân chia tải đọc. Nhưng thêm replica trên các node thiếu CPU/RAM/IO, hoặc không có đủ truy vấn để tận dụng, chưa chắc giảm latency của một yêu cầu đơn lẻ. Nhiều primary shard cũng có thể giúp chạy song song nhưng đồng thời tăng chi phí fan-out, merge kết quả và heap.

Đánh giá hiệu năng cần dựa vào độ lớn index, khối lượng truy vấn, mức đồng thời, số node, CPU, RAM, tốc độ đĩa, cache và số shard thực tế.

## 6. Khi node hoặc shard gặp sự cố

### 6.1. Mất primary nhưng replica còn hợp lệ

Quay lại sơ đồ ví dụ:

| Node | Shard copy đang lưu |
|---|---|
| A | `P0` |
| B | `R0`, `P1` |
| C | `R1` |

Nếu **Node A** ngừng hoạt động:

1. Cluster nhận biết node không còn tham gia theo cơ chế quản lý cluster.
2. Bản sao `R0` trên Node B có thể được **promote** thành primary mới cho shard group 0 nếu đủ điều kiện và đồng bộ hợp lệ.
3. `P1` vẫn hoạt động trên Node B; `R1` vẫn ở Node C.
4. Elasticsearch có thể phân bổ một replica mới cho group 0 khi có node và tài nguyên thích hợp.

Giai đoạn phát hiện lỗi, bầu chọn/quyết định vai trò và phục hồi có thể gây gián đoạn tạm thời. Số replica không phải lời hứa rằng mọi yêu cầu luôn thành công không có độ trễ trong suốt failover.

### 6.2. Mất replica

Nếu chỉ `R1` trên Node C bị mất, `P1` vẫn có thể nhận ghi và phục vụ đọc. Tuy nhiên shard group 1 mất dự phòng. Index có thể chuyển từ `green` sang `yellow` cho tới khi replica được tái phân bổ và phục hồi.

### 6.3. Mất mọi bản sao của một shard group

Nếu không còn shard copy hợp lệ nào cho một phân vùng, primary của shard group đó không thể hoạt động. Index có thể có trạng thái `red`; một phần dữ liệu của index không khả dụng. Tùy tình huống và cơ chế khôi phục, một số thao tác có thể thất bại hoặc cho kết quả không đầy đủ. Nếu dữ liệu không còn bản sao nào và không có snapshot thích hợp, có nguy cơ mất dữ liệu vĩnh viễn.

### 6.4. Diễn giải health theo shard allocation

| Trạng thái | Điều kiện chính | Điều cần kiểm tra |
|---|---|---|
| **`green`** | Tất cả primary và replica được cấu hình đều đang hoạt động | Chưa chắc đảm bảo truy vấn nhanh hoặc có backup |
| **`yellow`** | Tất cả primary hoạt động nhưng ít nhất một replica chưa phân bổ/không hoạt động | Số node, số replica, allocation constraints |
| **`red`** | Có ít nhất một primary chưa hoạt động | Shard nào mất primary, khả năng phục hồi và dữ liệu liên quan |

Health phản ánh việc phân bổ shard, không đồng nghĩa trực tiếp với tính đúng của tất cả truy vấn, sức khỏe phần cứng hay tình trạng backup.

### 6.5. Vì sao cluster một node thường `yellow`?

Index có `1 primary + 1 replica` cần ít nhất hai node dữ liệu phù hợp để đặt hai copy trên những node khác nhau. Nếu chỉ có một node, primary có thể ở trạng thái `STARTED` nhưng replica ở trạng thái `UNASSIGNED`; index thường là `yellow`.

Đối với phòng lab một node, nếu chủ động dùng `number_of_replicas: 0` thì index có thể `green` khi primary hoạt động. Điều này **không mang lại khả năng chịu lỗi node**. Trạng thái `green` của một index cũng không đảm bảo toàn cluster `green` nếu các index khác vẫn có shard chưa phân bổ.

## 7. Thực hành: quan sát primary và replica bằng REST API

Các lệnh dưới đây dùng cú pháp **Kibana Dev Tools Console**; có thể chuyển sang cURL/HTTP client với endpoint, TLS và xác thực phù hợp. Giả định bạn có quyền tạo index và ghi dữ liệu trong cluster thực hành.

Tên index dùng trong bài là `es-lab-distribution-003`. Trước khi tạo, kiểm tra index đã tồn tại hay chưa; nếu đang được dùng, hãy thay tên xuyên suốt bài lab thay vì xóa dữ liệu khác.

### Bước 1 — Xác nhận cluster và trạng thái ban đầu

```http
GET /
GET /_cluster/health
GET /_cat/nodes?v=true
```

Ghi lại `cluster_name`, phiên bản Elasticsearch, `number_of_data_nodes` và `status`. Nếu môi trường chỉ có một node, những ví dụ tiếp theo có replica chưa phân bổ là hành vi dự kiến, không nhất thiết là lỗi của ứng dụng.

Kiểm tra tên index:

```http
HEAD /es-lab-distribution-003
```

Nếu index chưa có, API thường trả `404`; lỗi phân quyền có thể yêu cầu kiểm tra danh tính và quyền trước khi kết luận.

### Bước 2 — Tạo index có hai primary, một replica cho mỗi primary

```http
PUT /es-lab-distribution-003
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Index có **2 shard group**, mỗi group cần có **2 shard copy**, tổng cộng **4 copy** khi tất cả được phân bổ. Hai primary là hai phân vùng dữ liệu; hai replica không tạo thêm phân vùng mới.

Kiểm tra mapping và settings thực tế:

```http
GET /es-lab-distribution-003/_settings
GET /es-lab-distribution-003/_mapping
```

Trường `index.number_of_shards` phải có giá trị `2` và `index.number_of_replicas` có giá trị `1`. Các settings mặc định khác có thể xuất hiện trong phản hồi.

### Bước 3 — Xem vị trí và trạng thái shard

```http
GET /_cluster/health/es-lab-distribution-003
GET /_cat/shards/es-lab-distribution-003?v=true
```

Quan sát các trường quan trọng:

- `index`: tên index.
- `shard`: shard ID, ở ví dụ là `0` hoặc `1`.
- `prirep`: `p` nghĩa là primary, `r` nghĩa là replica.
- `state`: ví dụ `STARTED`, `INITIALIZING`, `RELOCATING` hoặc `UNASSIGNED`.
- `node`: nơi shard copy đang được phân bổ, nếu có.

**Hai tình huống hợp lệ của bài lab:**

| Môi trường | Kết quả có thể quan sát | Diễn giải |
|---|---|---|
| Cluster có ít nhất hai data node phù hợp và đủ tài nguyên | 4 copy có thể ở `STARTED`; index `green` | Replica của từng group được đặt trên node khác primary |
| Cluster chỉ một data node | 2 primary thường `STARTED`, 2 replica `UNASSIGNED`; index `yellow` | Elasticsearch không đặt primary và replica của cùng group trên một node |

Có đủ hai hoặc nhiều data node chưa chắc khiến tất cả replica được phân bổ: data tier, disk watermark, node filter và allocation awareness vẫn có thể chặn. Hãy đọc kết quả thực tế thay vì mặc định một trạng thái cố định.

Nếu muốn giải thích replica chưa được phân bổ, ví dụ replica của shard 0 trong tình huống cluster một node:

```http
POST /_cluster/allocation/explain
{
  "index": "es-lab-distribution-003",
  "shard": 0,
  "primary": false
}
```

Phản hồi cho biết các lý do phân bổ bị từ chối hoặc trì hoãn. Chỉ áp dụng request này khi copy đã chọn đang có vấn đề cần chẩn đoán; thông điệp cụ thể tùy trạng thái cluster và chính sách allocation.

### Bước 4 — Nạp năm document thử nghiệm

`_bulk` nhận nội dung dạng **NDJSON**, mỗi thao tác `index` gồm một dòng action và một dòng document. Đảm bảo dòng cuối kết thúc bằng ký tự xuống dòng.

```http
POST /es-lab-distribution-003/_bulk
{"index":{"_id":"p01"}}
{"sku":"ES-001","title":"Elasticsearch lập chỉ mục phân tán","category":"search","created_at":"2026-09-01"}
{"index":{"_id":"p02"}}
{"sku":"LC-002","title":"Apache Lucene và shard","category":"search","created_at":"2026-09-02"}
{"index":{"_id":"p03"}}
{"sku":"JV-003","title":"Spring Data Elasticsearch","category":"application","created_at":"2026-09-03"}
{"index":{"_id":"p04"}}
{"sku":"QD-004","title":"Query DSL trong Elasticsearch","category":"search","created_at":"2026-09-04"}
{"index":{"_id":"p05"}}
{"sku":"AG-005","title":"Aggregation với Java","category":"application","created_at":"2026-09-05"}

```

Kiểm tra trường `errors` và các phần tử `items[]` trong phản hồi Bulk. HTTP `200` ở cấp request không đảm bảo từng item đã thành công; nếu `errors: true`, xem `items[].index.error`.

Vì sử dụng `_id` cố định với thao tác `index`, chạy lại cùng payload cập nhật các document logic có ID đó. Ví dụ này giả định index mới, không chứa dữ liệu ngoài năm document trên.

Đợi search nhìn thấy thay đổi bằng cách refresh index lab:

```http
POST /es-lab-distribution-003/_refresh
```

Trong môi trường nhiều thao tác ghi thực tế, thường không cần gọi refresh cưỡng bức sau mỗi request.

### Bước 5 — Kiểm tra số document, bất kể số replica

```http
GET /es-lab-distribution-003/_count
```

Với năm item thành công và index mới, giá trị `count` mong đợi là **5**. Dù index có 2 primary và 1 replica trên mỗi primary, kết quả **không** phải 10. Replica giữ bản sao để phục vụ khả năng sẵn sàng và truy vấn, không tạo thêm document logic.

Thử tìm kiếm:

```http
GET /es-lab-distribution-003/_search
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

Với dữ liệu này, dự kiến tìm thấy các ID `p01`, `p03`, `p04`. Thứ tự và `_score` có thể khác theo analyzer, thống kê term, cách đánh điểm và trạng thái thực tế. Chỉ kiểm tra số document và tập ID để xác nhận hành vi cốt lõi.

Thử aggregation theo category:

```http
GET /es-lab-distribution-003/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
```

Kết quả logic mong đợi: bucket `search` có `doc_count = 3` và bucket `application` có `doc_count = 2`, không nhân đôi vì replica. Aggregate được thực hiện trên các phân vùng dữ liệu và kết hợp thành một kết quả cho client.

### Bước 6 — Thay đổi số replica và quan sát

Số replica là setting có thể điều chỉnh động:

```http
PUT /es-lab-distribution-003/_settings
{
  "index": {
    "number_of_replicas": 0
  }
}
```

Sau đó:

```http
GET /_cluster/health/es-lab-distribution-003
GET /_cat/shards/es-lab-distribution-003?v=true
```

Index còn 2 primary copy và không có replica. Trên môi trường một node, health của **riêng index lab** có thể chuyển từ `yellow` sang `green` khi hai primary đang hoạt động. Đồng thời index này không còn replica để promote nếu node đó mất.

Khi cluster có đủ node dữ liệu phù hợp và bạn muốn trở về cấu hình của bài:

```http
PUT /es-lab-distribution-003/_settings
{
  "index": {
    "number_of_replicas": 1
  }
}
```

Elasticsearch sẽ cố tạo lại replica cho các shard group. Đợi phân bổ/khôi phục hoàn tất rồi kiểm tra health và `_cat/shards`. Nếu chỉ có một node, việc quay lại `1` thường làm index `yellow` như trước.

**Giới hạn phạm vi:** chỉ thay settings trên index lab do bạn sở hữu. Không điều chỉnh replica của index dùng chung hoặc hệ thống khác chỉ để thay màu health của cluster.

## 8. Thiết kế phân bổ shard trong môi trường thực

### 8.1. Chọn primary và replica theo mục tiêu khác nhau

| Mục tiêu | Vai trò của primary | Vai trò của replica |
|---|---|---|
| Chứa dữ liệu lớn hơn một node | Phân vùng dữ liệu ra nhiều shard, có thể đặt trên nhiều node | Sao chép các phân vùng, không tăng dung lượng dữ liệu logic |
| Tăng khả năng xử lý ghi | Cho phép các partition nhận thao tác trên nhiều primary khác nhau | Cũng phải xử lý dữ liệu sao chép, có thể tăng chi phí ghi |
| Tăng năng lực tìm kiếm đồng thời | Nhiều phân vùng có thể được tìm song song | Nhiều copy có thể chia tải đọc |
| Chịu lỗi một node | Primary bị mất cần copy khác để thay thế | Replica hợp lệ có thể được promote |
| Tối ưu dung lượng đĩa | Tổng kích thước dữ liệu phân bố trên primary | Cần thêm dung lượng cho các bản sao |
| Khôi phục khi xóa nhầm dữ liệu | Thao tác xóa logic ảnh hưởng dữ liệu primary | Xóa cũng được phản ánh trên replica; cần snapshot |

Không có cấu hình tối ưu chung cho mọi index. Cần xét dung lượng mỗi shard, lượng document, kiểu truy vấn, tốc độ ingest, số node/zone, heap, độ trễ mong muốn và mục tiêu khôi phục.

### 8.2. Phân tán node khác với phân tán vùng chịu lỗi

Primary và replica không cùng node, nhưng nếu tất cả node nằm trong cùng một máy chủ vật lý, rack hay availability zone, sự cố ở tầng hạ tầng vẫn có thể ảnh hưởng nhiều bản sao. Trong production, cần cấu hình và kiểm tra các chính sách **allocation awareness** / **forced awareness** hoặc cơ chế quản lý zone phù hợp để phân tán bản sao theo miền lỗi.

Ngay cả khi có một replica, mất đồng thời hai node chứa hai copy của cùng một shard group có thể khiến phân vùng đó không khả dụng. Replica được thiết kế để tăng tính sẵn sàng, nhưng không loại bỏ nhu cầu lập kế hoạch khôi phục.

### 8.3. Replica không thay thế snapshot

Replica và snapshot giải quyết hai câu hỏi khác nhau:

- **Replica:** nếu một shard copy hoặc node gặp sự cố, cluster có copy khác để tiếp tục phục vụ hoặc phục hồi.
- **Snapshot:** lưu trạng thái dữ liệu ra một repository được quản lý, cho phép khôi phục theo chính sách lưu giữ khi xảy ra xóa nhầm, hỏng cluster hay thảm họa lớn.

Các thay đổi logic, kể cả xóa nhầm document, có thể được nhân bản sang replica. Vì vậy, có replica không có nghĩa là vẫn còn bản cũ để khôi phục. Các bài quản trị và sao lưu sẽ học cơ chế snapshot/restore riêng.

### 8.4. Shard trong hệ thống có Query DSL, aggregation và vector search

Shard quyết định **nơi dữ liệu và công việc truy vấn được phân bố**; mapping quyết định **cách field được lập chỉ mục**. Một shard copy sử dụng Lucene để xử lý tìm kiếm văn bản, các cấu trúc dữ liệu phục vụ filter/aggregation và những cấu trúc phù hợp cho vector search.

Đối với Query DSL, node điều phối thu thập kết quả từ các shard liên quan. Với aggregation, hệ thống có thể tính kết quả cục bộ từng shard rồi tổng hợp. Với các thuật toán relevance như BM25 hoặc tìm kiếm vector gần đúng, đặc điểm phân bố dữ liệu và cách truy vấn nhiều shard có thể ảnh hưởng điểm số, chi phí và thứ tự kết quả. Vì vậy, thay số primary không phải cách đơn giản để “tăng chất lượng relevance”; cần đánh giá bằng phép thử phù hợp.

Trong ứng dụng Java hoặc Spring Data Elasticsearch, phần lớn thao tác index/search diễn ra qua Elasticsearch client/API. Ứng dụng không cần tự chọn primary node cho từng document, nhưng cần hiểu routing, định danh document, semantics của refresh và trạng thái cluster để thiết kế luồng ghi/đọc đúng.

## 9. Những hiểu nhầm thường gặp

| Nhận định sai hoặc chưa đầy đủ | Cách hiểu đúng |
|---|---|
| “Hai primary, một replica nghĩa là có ba shard.” | Có 2 primary shard **và 2 replica shard**, tổng 4 shard copy. `number_of_replicas` là số replica *trên mỗi primary*. |
| “Document được ghi vào mọi primary shard.” | Một document được định tuyến tới một shard group, rồi sao chép đến các replica của group đó. |
| “Replica là một phần khác của dữ liệu.” | Replica chứa bản sao logic của dữ liệu trong primary shard tương ứng. |
| “Có replica thì `_count` tăng gấp đôi.” | Count/search biểu diễn document logic, không cộng trùng giữa các copy của cùng shard group. |
| “Mọi node đều có một replica của mỗi primary.” | Allocation phụ thuộc số replica, node đủ điều kiện và các ràng buộc; không phải mọi node đều phải chứa mọi shard. |
| “Cluster một node có index `yellow` thì không thể search.” | Nếu tất cả primary hoạt động, search vẫn có thể chạy; replica chưa phân bổ làm mất dự phòng. |
| “Mất primary là mất toàn bộ index.” | Replica đồng bộ hợp lệ có thể được promote cho shard group; phạm vi ảnh hưởng tùy tình huống. |
| “Index `green` nghĩa là có backup.” | Green nói về allocation, không chứng minh có snapshot hay khả năng phục hồi sau xóa nhầm. |
| “Tăng replica luôn làm mọi query nhanh hơn.” | Replica thường giúp khả năng chịu tải đọc đồng thời, đổi lại chi phí lưu trữ và replication; cần benchmark. |
| “Có thể cập nhật số primary bằng `PUT _settings` như replica.” | `number_of_shards` không đổi trực tiếp; cần các quy trình như reindex/split/shrink phù hợp. |
| “`wait_for_active_shards=all` bảo đảm dữ liệu đã được backup.” | Tham số yêu cầu active copies trước khi ghi; snapshot và độ bền dữ liệu là vấn đề riêng. |

## 10. Câu hỏi tự kiểm tra

1. Index có `3 primary shard` và `2 replica` cho mỗi primary. Tổng cộng có bao nhiêu shard copy? Bao nhiêu shard group?
2. Một cluster chỉ có một data node, index có `2 primary` và `1 replica`. Tại sao index thường `yellow` dù cả hai primary đang hoạt động?
3. Trong sơ đồ ba node, Node A giữ `P0` và Node B giữ `R0`. Nếu Node A bị mất, chuyện gì có thể xảy ra với `R0`?
4. Một index chứa 5 document logic với một replica cho mỗi primary. `_count` dự kiến trả 5 hay 10? Vì sao?
5. Thêm replica có thể giúp tăng số truy vấn đồng thời bằng cơ chế nào? Tại sao không bảo đảm một truy vấn đơn lẻ chạy nhanh hơn?
6. Nếu ứng dụng gửi custom routing, có thể giả định document sẽ nằm ở shard dựa đơn thuần trên chữ số cuối của `_id` không?
7. `number_of_shards` và `number_of_replicas` khác nhau thế nào về khả năng thay đổi settings?
8. Tại sao replica không phải biện pháp khôi phục khi ai đó xóa nhầm toàn bộ dữ liệu?
9. Trong `_cat/shards`, giá trị `p`/`r` và `UNASSIGNED` giúp chẩn đoán điều gì?
10. Khi triển khai nhiều availability zone, chỉ cần primary và replica khác node đã đủ để bảo đảm chịu được sự cố toàn zone chưa?

**Đáp án định hướng:**

1. `3 × (1 + 2) = 9` shard copy; **3 shard group**.
2. Primary và replica của cùng shard group không thể cùng node, nên replica không có nơi phân bổ.
3. Replica đồng bộ hợp lệ có thể được promote thành primary mới khi cluster xử lý failover.
4. **5**, vì bản sao không làm tăng số document logic.
5. Cluster có thể phân phối nhiều truy vấn lên các shard copy khác nhau; tài nguyên và phối hợp vẫn quyết định latency của từng truy vấn.
6. **Không**; routing tuân theo thuật toán và cấu hình của Elasticsearch, custom routing cũng phải được xét.
7. Số primary không sửa trực tiếp bằng update settings thông thường; số replica có thể thay đổi động.
8. Thao tác xóa được phản ánh lên replica; cần snapshot/restore để khôi phục một trạng thái đã lưu.
9. Nhận biết bản primary/replica của từng shard group và bản sao nào không được phân bổ.
10. **Chưa đủ**; cần cấu hình và kiểm tra phân bổ theo miền lỗi (zone/rack) cùng kế hoạch khôi phục.

## 11. Ghi nhớ

**Primary shard trả lời câu hỏi “document thuộc phân vùng nào?”, replica shard trả lời câu hỏi “phân vùng đó có bao nhiêu bản sao để phục vụ truy vấn và chịu lỗi?”** Mọi document logic thuộc về một shard group; trong nhóm có một copy giữ vai trò primary và số replica tùy cấu hình. Elasticsearch điều phối routing, replication, allocation và failover để tạo thành một hệ thống tìm kiếm phân tán trên nền Lucene.

Khi thực hành các bài tiếp theo của `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, hãy kiểm tra **số primary**, **số replica**, **vị trí shard**, **cluster/index health** và **kết quả truy vấn** trước khi kết luận về độ chính xác hay hiệu năng. Những thông tin đó là nền tảng để thiết kế mapping, Query DSL, aggregation, vector search, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch trong một cluster thực tế.

# Thiết lập môi trường nhiều node để thực nghiệm phân tán

## 1. Mục tiêu và phạm vi bài thực hành

Trong chương **Môi trường** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, bài này hướng dẫn dựng một **Elasticsearch cluster gồm ba node** trên một máy bằng Docker Compose. Mục đích là quan sát trực tiếp cách các node phát hiện nhau, bầu node điều phối cluster, phân phối shard, tạo replica và phản ứng khi một node ngừng hoạt động.

Bài thực hành hỗ trợ các nội dung tiếp theo của module: lập chỉ mục document, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu hiệu năng, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Ở đây chúng ta tập trung vào **môi trường phân tán có thể quan sát và lặp lại**; những chủ đề truy vấn và vận hành nâng cao sẽ được học riêng.

Sau bài này, bạn cần làm được các việc:

- Khởi chạy ba Elasticsearch node cùng tham gia một cluster và xác nhận tình trạng bằng API.
- Phân biệt **node**, **cluster**, **primary shard**, **replica shard** và **master-eligible node**.
- Tạo index có nhiều shard/replica, quan sát phân bố bản sao trên các node.
- Tạm dừng một node, lý giải thay đổi màu sức khỏe cluster, rồi phục hồi.
- Nhận diện các lỗi thường gặp về discovery, bootstrap, bộ nhớ, networking và quyền truy cập.
- Phân biệt lab nhiều container trên **một máy chủ** với cluster nhiều máy thực sự.

> **Phạm vi an toàn:** ví dụ dùng `xpack.security.enabled=false` chỉ để giảm độ phức tạp của lab chạy cục bộ. Chỉ cổng HTTP trên `127.0.0.1` được công bố ra máy chủ; không đưa cấu hình này lên máy công khai, hệ thống dùng chung hoặc production. Cluster thực tế phải bật xác thực, phân quyền và TLS phù hợp, đặc biệt trên kết nối giữa các node.

## 2. Hiểu kiến trúc trước khi dựng

Một **cluster** là tập hợp các node Elasticsearch phối hợp quản lý metadata và dữ liệu của các index. Mỗi **node** là một tiến trình Elasticsearch có tên định danh (`node.name`) và cùng nhận `cluster.name`. Node có thể đảm nhiệm các vai trò như master-eligible, data hay ingest; trong lab này, ba node dùng vai trò mặc định để đơn giản hóa việc quan sát.

- **HTTP API (mặc định cổng 9200)** phục vụ ứng dụng, công cụ quản trị và các request như `_search`, `_cluster/health`.
- **Transport (mặc định cổng 9300)** phục vụ giao tiếp nội bộ giữa các node. Các container cùng Docker network nên trao đổi qua tên dịch vụ `es01`, `es02`, `es03`; không cần công bố cổng 9300 ra máy chủ.
- **Primary shard** chứa một phần dữ liệu logic của index và xử lý ghi cho phần đó; **replica shard** là bản sao của primary, có thể hỗ trợ truy vấn và được thăng thành primary khi cần.
- Một node được bầu làm **elected master** chịu trách nhiệm điều phối metadata và quyết định phân bổ shard. Các master-eligible node tham gia bầu cử; cluster ba master-eligible node thông thường cần **đa số (2/3)** để bầu và duy trì master.
- **Phân tán không đồng nghĩa có ba máy độc lập**: ba container trong bài đều nằm trên cùng máy. Nếu máy đó hỏng, toàn bộ lab ngừng hoạt động; không thể xem đây là khả năng chịu lỗi ở cấp máy chủ.

```mermaid
flowchart TB
  Client["Ứng dụng / PowerShell / HTTP client"] -->|"HTTP localhost:9200"| ES1
  subgraph Machine["Một máy chạy Docker"]
    subgraph Network["Docker network: es-lab-net"]
      ES1["es01: HTTP 9200, transport 9300"]
      ES2["es02: HTTP 9200, transport 9300"]
      ES3["es03: HTTP 9200, transport 9300"]
      ES1 <-->|"Transport nội bộ"| ES2
      ES2 <-->|"Transport nội bộ"| ES3
      ES1 <-->|"Transport nội bộ"| ES3
    end
    V1[("esdata01")] --- ES1
    V2[("esdata02")] --- ES2
    V3[("esdata03")] --- ES3
  end
```

Mỗi node có **volume dữ liệu riêng**. Không cho hai node dùng chung thư mục dữ liệu: Elasticsearch yêu cầu các node quản lý dữ liệu độc lập và tự trao đổi bản sao qua cluster.

## 3. Chuẩn bị máy và công cụ

### 3.1. Yêu cầu tối thiểu cho lab

| Thành phần | Khuyến nghị để thực hành |
| --- | --- |
| Công cụ | Docker Engine + Docker Compose v2; trên Windows có thể dùng Docker Desktop với WSL2 |
| RAM cho Docker | Nên cấp khoảng 4–6 GB trở lên; mỗi node mẫu dùng heap 512 MiB, ngoài heap còn có overhead và cache |
| CPU | Từ 2–4 vCPU tùy máy; nhiều CPU giúp cluster khởi động và phục hồi nhanh hơn |
| Đĩa trống | Khoảng 8–10 GB trở lên để lưu image, volume và dữ liệu thực nghiệm |
| Kết nối | Máy tải được image từ `docker.elastic.co`; cổng `127.0.0.1:9200` đang rảnh |
| Quyền hệ thống | Có thể điều chỉnh `vm.max_map_count` nếu bootstrap check yêu cầu |

Kiểm tra công cụ từ terminal hoặc PowerShell:

```powershell
docker --version
docker compose version
docker info
```

Nếu `docker info` không kết nối được daemon, hãy kiểm tra Docker Desktop hoặc dịch vụ Docker Engine trước khi tiếp tục.

### 3.2. Thiết lập `vm.max_map_count`

Elasticsearch sử dụng memory-mapped files để truy cập chỉ mục. Trên Linux, nếu giá trị kernel `vm.max_map_count` quá thấp, bootstrap check có thể từ chối chạy node. Đối với lab, có thể thiết lập giá trị tương đối cao:

```bash
sudo sysctl -w vm.max_map_count=1048576
sysctl vm.max_map_count
```

Lệnh trên có hiệu lực tạm thời. Nếu cần duy trì qua reboot, cấu hình sysctl theo cách quản trị của hệ điều hành. **Trên Windows + Docker Desktop/WSL2**, giá trị phải được áp dụng trong môi trường Linux chạy Docker/Elasticsearch, không phải bằng lệnh sysctl trên Windows. Cách thao tác phụ thuộc phiên bản Docker Desktop, cấu hình WSL2 và VM; hãy đối chiếu hướng dẫn tương ứng nếu log báo lỗi này.

Không cần thiết lập `ulimit memlock` trong ví dụ vì chúng ta **không bật** `bootstrap.memory_lock`. Ở production, các giới hạn tài nguyên cần được cấu hình có chủ đích và kiểm tra cùng hệ điều hành thực tế.

## 4. Dựng cluster ba node bằng Docker Compose

Tạo một thư mục lab riêng, ví dụ `elasticsearch-3node-lab`, rồi tạo file `compose.yaml` với nội dung sau. Bản minh họa **ghim image Elasticsearch 8.17.0** để các node đồng phiên bản; nếu chọn bản khác, cập nhật **cả ba image cùng lúc** và kiểm tra yêu cầu tương thích trước khi chạy.

```yaml
services:
  es01:
    image: docker.elastic.co/elasticsearch/elasticsearch:8.17.0
    environment:
      - node.name=es01
      - cluster.name=es-distributed-lab
      - discovery.seed_hosts=es01,es02,es03
      - cluster.initial_master_nodes=es01,es02,es03
      - network.host=0.0.0.0
      - xpack.security.enabled=false
      - "ES_JAVA_OPTS=-Xms512m -Xmx512m"
    volumes:
      - esdata01:/usr/share/elasticsearch/data
    ports:
      - "127.0.0.1:9200:9200"
    networks:
      - es-lab-net

  es02:
    image: docker.elastic.co/elasticsearch/elasticsearch:8.17.0
    environment:
      - node.name=es02
      - cluster.name=es-distributed-lab
      - discovery.seed_hosts=es01,es02,es03
      - cluster.initial_master_nodes=es01,es02,es03
      - network.host=0.0.0.0
      - xpack.security.enabled=false
      - "ES_JAVA_OPTS=-Xms512m -Xmx512m"
    volumes:
      - esdata02:/usr/share/elasticsearch/data
    networks:
      - es-lab-net

  es03:
    image: docker.elastic.co/elasticsearch/elasticsearch:8.17.0
    environment:
      - node.name=es03
      - cluster.name=es-distributed-lab
      - discovery.seed_hosts=es01,es02,es03
      - cluster.initial_master_nodes=es01,es02,es03
      - network.host=0.0.0.0
      - xpack.security.enabled=false
      - "ES_JAVA_OPTS=-Xms512m -Xmx512m"
    volumes:
      - esdata03:/usr/share/elasticsearch/data
    networks:
      - es-lab-net

networks:
  es-lab-net:
    driver: bridge

volumes:
  esdata01:
  esdata02:
  esdata03:
```

### Ý nghĩa của các thiết lập quan trọng

| Thiết lập | Vai trò |
| --- | --- |
| `node.name` | Tên duy nhất của node; dùng để đọc log, danh sách node và bootstrap |
| `cluster.name` | Tên cluster phải thống nhất trên cả ba node |
| `discovery.seed_hosts` | Các địa chỉ để node tìm peer trong quá trình discovery; DNS dịch vụ Docker phân giải tên node |
| `cluster.initial_master_nodes` | Danh sách master-eligible node dùng **chỉ khi khởi tạo cluster lần đầu** |
| `network.host=0.0.0.0` | Cho phép tiến trình lắng nghe qua giao diện mạng trong container |
| `xpack.security.enabled=false` | Vô hiệu hóa bảo mật để thao tác lab qua HTTP; chỉ dùng trong môi trường cô lập |
| `ES_JAVA_OPTS` | Đặt heap 512 MiB mỗi node cho lab; không phải khuyến nghị mặc định cho production |
| `esdata01/02/03` | Tách dữ liệu bền vững của từng node |
| `127.0.0.1:9200:9200` | Chỉ công bố HTTP của `es01` ở loopback của máy chủ |

Chỉ `es01` được mở cổng HTTP ra máy chủ; vẫn có thể gửi truy vấn tới cluster qua node này và Elasticsearch sẽ điều phối công việc phù hợp. `es02` và `es03` vẫn có HTTP API nội bộ nhưng không được xuất bản cổng 9200 ra ngoài Docker network.

### Khởi chạy lần đầu

Trong thư mục chứa `compose.yaml`, chạy:

```powershell
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=80 es01 es02 es03
```

`docker compose config` kiểm tra cú pháp và cấu hình Compose trước khi khởi chạy. Nếu một node chưa sẵn sàng, xem `docker compose logs --tail=150 es01` (thay tên node tương ứng). Lần đầu tải image và tạo cluster sẽ lâu hơn những lần khởi động sau.

**Điểm đặc biệt của bootstrap:** `cluster.initial_master_nodes` chỉ dành cho lần hình thành cluster *mới hoàn toàn*. Sau khi ba node đã tham gia cùng một cluster và metadata đã lưu vào các volume, hãy **xóa dòng `cluster.initial_master_nodes=es01,es02,es03` khỏi cả ba service** trong `compose.yaml`, rồi áp dụng lại bằng `docker compose up -d` và xác minh cluster trở lại trạng thái ổn định. Không tái sử dụng thiết lập bootstrap này khi khởi động lại cluster đã tồn tại, khi thêm node hoặc khi đang xử lý sự cố; nếu dùng sai có nguy cơ tạo cluster khác không mong muốn.

Trong môi trường production, thay đổi cấu hình nên triển khai theo trình tự kiểm soát và tuân thủ quy trình rolling restart. Việc tái tạo đồng loạt các container ở đây chỉ phù hợp với lab không yêu cầu duy trì dịch vụ liên tục.

## 5. Xác nhận ba node thực sự đã tạo thành một cluster

Các lệnh dưới đây chạy trên máy chủ (PowerShell dùng `curl.exe` để tránh alias `curl` của Windows PowerShell cũ; trên Linux/macOS thay bằng `curl`).

```powershell
curl.exe "http://localhost:9200/"
curl.exe "http://localhost:9200/_cluster/health?pretty"
curl.exe "http://localhost:9200/_cat/nodes?v&h=name,ip,roles,master,heap.percent,ram.percent"
curl.exe "http://localhost:9200/_cat/master?v"
```

Kỳ vọng sau khi cluster ổn định:

- `_cluster/health` cho biết `cluster_name` là `es-distributed-lab` và `number_of_nodes` là **3**.
- `_cat/nodes` liệt kê `es01`, `es02`, `es03`; một node có dấu `*` ở cột `master` tại thời điểm truy vấn.
- `_cat/master` cho biết node đang giữ vai trò elected master. Không dự đoán trước node nào được bầu.
- `status` có thể là `green` khi toàn bộ shard cần phân bổ đã được cấp phát; chưa tạo index nào thì trạng thái `green` chưa chứng minh rằng replica hoạt động.

**Ba mức sức khỏe cluster:**

| Màu | Diễn giải | Khả năng truy vấn |
| --- | --- | --- |
| `green` | Tất cả primary và replica được phân bổ | Thông thường đầy đủ |
| `yellow` | Tất cả primary được phân bổ, nhưng còn replica chưa được phân bổ | Thường vẫn truy vấn được, khả năng dự phòng giảm |
| `red` | Có primary chưa được phân bổ | Một phần dữ liệu có thể không sẵn sàng; cần điều tra |

Màu sức khỏe là tổng quan về **phân bổ shard**, không phải thước đo duy nhất cho hiệu năng, độ trễ đồng bộ, bảo mật hay độ bền dữ liệu.

## 6. Tạo index để quan sát shard và replica

Ví dụ này chủ ý tạo index có **3 primary shard và 2 replica cho mỗi primary**. Tổng số bản shard là:

```text
3 primary × (1 bản chính + 2 replica) = 9 bản shard
```

Với ba node và cơ chế phân bổ bình thường, mỗi bản của cùng một primary sẽ nằm trên **node khác nhau**. Đây là cấu hình dễ quan sát khi tắt một node: số replica chưa phân bổ sẽ làm cluster chuyển sang `yellow`, trong khi các primary còn khả dụng trên hai node sống.

Trong PowerShell, gửi request tạo index:

```powershell
$indexBody = @{
  settings = @{
    number_of_shards = 3
    number_of_replicas = 2
  }
  mappings = @{
    properties = @{
      name = @{ type = "text" }
      category = @{ type = "keyword" }
      price = @{ type = "long" }
    }
  }
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Method Put `
  -Uri "http://localhost:9200/lab-products" `
  -ContentType "application/json" -Body $indexBody
```

Lệnh tương đương ở dạng Elasticsearch REST API (chẳng hạn trong một API client hỗ trợ body JSON):

```http
PUT /lab-products
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 2
  },
  "mappings": {
    "properties": {
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" }
    }
  }
}
```

Thêm document mẫu và chờ lần refresh giúp document sẵn sàng cho tìm kiếm:

```powershell
$docBody = '{"name":"Tai nghe chống ồn","category":"audio","price":1490000}'
Invoke-RestMethod -Method Put `
  -Uri "http://localhost:9200/lab-products/_doc/101?refresh=wait_for" `
  -ContentType "application/json" -Body $docBody
```

Kiểm tra tình trạng và phân bổ:

```powershell
curl.exe "http://localhost:9200/_cluster/health/lab-products?pretty"
curl.exe "http://localhost:9200/_cat/shards/lab-products?v&h=index,shard,prirep,state,docs,node"
curl.exe "http://localhost:9200/_cat/indices/lab-products?v"
```

Khi ổn định, `_cat/shards` phải liệt kê **9 dòng shard** của `lab-products`: mỗi shard ID có một dòng `p` (primary) và hai dòng `r` (replica). Các bản của cùng shard ID không được phân bổ lên cùng một node.

Ví dụ minh họa, vị trí thực tế có thể khác:

```text
index         shard prirep state   node
lab-products  0     p      STARTED es01
lab-products  0     r      STARTED es02
lab-products  0     r      STARTED es03
lab-products  1     p      STARTED es02
lab-products  1     r      STARTED es01
lab-products  1     r      STARTED es03
lab-products  2     p      STARTED es03
lab-products  2     r      STARTED es01
lab-products  2     r      STARTED es02
```

`number_of_shards` thường cố định sau khi tạo index; muốn đổi số primary shard cần một chiến lược index khác (chẳng hạn reindex hoặc cơ chế split/shrink với điều kiện phù hợp). `number_of_replicas` là cấu hình có thể điều chỉnh động.

## 7. Thực nghiệm lỗi node và khả năng phục hồi

Chỉ tiến hành khi cluster có **3 node**, index `lab-products` ở trạng thái `green` và các bản shard đều `STARTED`.

### 7.1. Dừng một node

```powershell
docker compose stop es03

curl.exe "http://localhost:9200/_cluster/health/lab-products?pretty"
curl.exe "http://localhost:9200/_cat/nodes?v"
curl.exe "http://localhost:9200/_cat/shards/lab-products?v&h=shard,prirep,state,node"
```

Trong thực nghiệm với **2 replica trên 3 node**, khi `es03` dừng:

1. Hai master-eligible node còn lại thường vẫn đạt đa số để cluster duy trì elected master; nếu `es03` là master, cluster cần bầu master mới.
2. Mỗi shard vẫn có bản ở một trong hai node sống (thực tế là hai bản trước khi dừng, nếu phân bổ trước đó hoàn tất).
3. Có replica chưa thể phân bổ vì mỗi shard cần ba node khác nhau để chứa ba bản sao; màu sức khỏe của `lab-products` thường chuyển thành **`yellow`**.
4. Ứng dụng vẫn có thể đọc dữ liệu còn khả dụng và gửi request qua `es01:9200`; không có bảo đảm về độ trễ như trạng thái ban đầu.

Có thể kiểm tra document vẫn tìm được:

```powershell
curl.exe "http://localhost:9200/lab-products/_search?q=name:tai&pretty"
```

Thử đổi sang một node bất kỳ cũng cần lưu ý đường truy cập. Trong Compose hiện tại, chỉ `es01` có cổng HTTP công bố ra máy chủ. Nếu dừng **`es01`**, cluster có thể vẫn hoạt động nội bộ với `es02` và `es03`, nhưng URL `localhost:9200` sẽ **không còn kết nối được**. Đây là hạn chế của cách truy cập qua một node duy nhất; thực tế thường dùng nhiều endpoint, load balancer hoặc client có chiến lược phù hợp.

### 7.2. Khởi động lại node

```powershell
docker compose start es03
docker compose ps
curl.exe "http://localhost:9200/_cluster/health/lab-products?pretty"
curl.exe "http://localhost:9200/_cat/shards/lab-products?v"
```

Quan sát khi node tham gia lại và các replica chuyển về `STARTED`; cluster sẽ trở lại `green` nếu đủ node, tài nguyên và không có lỗi phân bổ. Quá trình phục hồi có thể cần thời gian, không nên coi một kết quả `yellow` ngay sau `start` là thất bại cuối cùng.

### 7.3. Điều chỉnh số replica và quan sát lại

Nếu thay `number_of_replicas` từ 2 xuống 1, mỗi shard chỉ cần hai bản và một cluster **hai data node còn hoạt động** có thể phân bổ đủ các bản để trở về `green`, tùy trạng thái và chính sách phân bổ.

```powershell
$replicaBody = '{"index":{"number_of_replicas":1}}'
Invoke-RestMethod -Method Put `
  -Uri "http://localhost:9200/lab-products/_settings" `
  -ContentType "application/json" -Body $replicaBody

curl.exe "http://localhost:9200/_cat/shards/lab-products?v"
```

Đây là thao tác thay đổi **mức dự phòng**. Khi số replica giảm, sức khỏe có thể chuyển `green` nhưng số bản sao ít hơn; không thể suy ra hệ thống “an toàn hơn” chỉ vì màu chuyển từ `yellow` sang `green`.

### 7.4. Giới hạn của thử nghiệm hai node lỗi

Nếu mất **hai trong ba master-eligible node**, node còn lại thường không có đa số để duy trì master; cluster không thể vận hành bình thường dù một số dữ liệu còn nằm trên đĩa. Không dùng `cluster.initial_master_nodes` để cố ép node còn lại thành cluster mới. Việc xử lý mất đa số có quy trình khôi phục riêng và phụ thuộc tình trạng dữ liệu thực tế.

## 8. Công cụ quan sát phục vụ những bài sau

Bảng sau là các endpoint hữu ích để phân biệt trạng thái cluster, tài nguyên node và phân bổ shard:

| API | Mục đích | Câu hỏi có thể trả lời |
| --- | --- | --- |
| `GET /_cluster/health` | Sức khỏe phân bổ shard toàn cluster | Có đủ primary/replica không? Có bao nhiêu node? |
| `GET /_cat/nodes?v` | Danh sách node và một số chỉ số ngắn gọn | Node nào còn sống? Node nào đang là master? |
| `GET /_cat/shards/{index}?v` | Vị trí và trạng thái từng bản shard | Replica có bị `UNASSIGNED` không? |
| `GET /_cat/indices?v` | Thống kê ngắn gọn theo index | Có bao nhiêu primary/replica? Số document và dung lượng? |
| `GET /_nodes/stats` | Thống kê chi tiết theo node | Heap, JVM, indexing, search, filesystem ra sao? |
| `GET /_cluster/allocation/explain` | Giải thích lý do phân bổ shard thất bại/chưa diễn ra | Vì sao replica chưa được cấp phát? |
| `GET /_cat/recovery/{index}?v` | Quá trình phục hồi shard | Dữ liệu đang sao chép/khôi phục đến đâu? |

Để nhờ Elasticsearch giải thích một shard cụ thể đang chưa được phân bổ, có thể gọi `GET /_cluster/allocation/explain?pretty` khi thực sự có shard unassigned; các trường phản hồi giúp tìm nguyên nhân như thiếu node hợp lệ, ràng buộc phân bổ hoặc giới hạn dung lượng.

Một số endpoint có bản JSON giàu cấu trúc hơn so với `_cat/*`. CAT API chủ yếu phục vụ kiểm tra thủ công; khi viết chương trình quản trị hoặc tích hợp Spring/Java, nên chọn API có JSON để xử lý ổn định.

## 9. Xử lý các lỗi thường gặp

| Biểu hiện | Nguyên nhân cần kiểm tra | Hướng xử lý trong lab |
| --- | --- | --- |
| `docker compose up` báo cổng 9200 đã dùng | Ứng dụng/container khác đang chiếm cổng host | Đổi cổng host, ví dụ `127.0.0.1:19200:9200`, rồi truy vấn qua `localhost:19200` |
| Container thoát kèm `vm.max_map_count` | Giới hạn kernel của môi trường Linux quá thấp | Tăng sysctl ở host/VM chạy container theo mục 3 |
| Node bị kill, báo OOM hoặc `ExitCode 137` | Máy thiếu bộ nhớ, ba JVM và Docker vượt giới hạn | Tăng RAM cấp cho Docker hoặc giảm tải thử nghiệm; đọc log để xác định nguyên nhân thực |
| `master not discovered`, cluster không hình thành | Sai `discovery.seed_hosts`, tên node, mạng hoặc cấu hình bootstrap | Soát `node.name` duy nhất, tên DNS Compose, cluster name và log cả ba node |
| `_cat/nodes` chỉ có một hoặc hai node | Node còn lại chưa khởi động, không kết nối transport hoặc tham gia cluster khác | Xem `docker compose ps`, log node thiếu, địa chỉ 9300 và cấu hình đồng nhất |
| `yellow` dù cả ba node chạy | Replica chưa phân bổ, index có quá nhiều replica hoặc shard allocation bị chặn | Xem `_cat/shards`, `_cluster/allocation/explain`, disk watermark và thông báo lỗi |
| `red` hoặc shard `UNASSIGNED` là primary | Primary không sẵn sàng, node lỗi, dữ liệu hoặc allocation gặp sự cố | Dừng thao tác gây mất dữ liệu; kiểm tra log và nguyên nhân phân bổ, ưu tiên khôi phục node/dữ liệu gốc |
| HTTP trả `401` hoặc kết nối TLS lỗi | Đang truy cập một cluster bật bảo mật, khác với cấu hình lab này | Kiểm tra endpoint và cấu hình; dùng HTTPS và credentials phù hợp với cluster thực |
| Không tìm thấy document vừa ghi | Elasticsearch tìm kiếm gần thời gian thực, chưa refresh | Dùng `refresh=wait_for` khi thực nghiệm hoặc chờ refresh tự động |

Trình tự chẩn đoán nên bắt đầu từ **trạng thái container → log node → số node trong cluster → shard allocation → tài nguyên**. Tránh xóa volume hoặc tạo cluster mới khi chưa hiểu vì sao node không tham gia được.

## 10. Quản lý dữ liệu và dọn môi trường

Các lệnh thường dùng:

```powershell
# Dừng tiến trình nhưng vẫn giữ container và volume
docker compose stop

# Bật lại các container đã tạo
docker compose start

# Dừng và gỡ container/network do Compose quản lý; giữ named volume
docker compose down

# Khởi chạy lại từ compose.yaml; dữ liệu tồn tại nhờ named volume
docker compose up -d
```

**Cẩn trọng với `docker compose down -v`:** tùy chọn `-v` xóa cả các named volume do Compose quản lý trong dự án này, đồng nghĩa **mất dữ liệu Elasticsearch đã tạo trong lab**. Chỉ dùng khi chủ ý làm lại từ đầu và chấp nhận xóa dữ liệu. Không xóa thư mục dữ liệu của từng node để “chữa” lỗi discovery, vì có thể làm mất shard và cluster metadata.

Replica có thể giúp cluster duy trì dữ liệu khi một node lỗi nhưng **không thay thế snapshot**: nếu người dùng xóa index hoặc cluster gặp lỗi logic, thay đổi có thể được phản ánh trên các replica. Khi học phần sao lưu, cần cấu hình snapshot repository và thử khôi phục để xác minh khả năng phục hồi.

### Chuyển từ lab sang môi trường nhiều máy

Mô hình Compose này phù hợp cho việc học cơ chế phân tán nhưng không có khả năng chịu lỗi máy chủ hoặc vùng sẵn sàng. Khi chạy trên nhiều máy, cần thiết kế lại:

1. Địa chỉ IP/DNS thật và transport networking; không dùng tên dịch vụ Docker Compose nội bộ làm địa chỉ giữa các host độc lập.
2. Mã hóa kết nối HTTP/transport, xác thực và phân quyền; thiết lập certificate phù hợp với danh tính node.
3. Vai trò node, số master-eligible node, khả năng đạt quorum và phân bổ primary/replica giữa các failure domain.
4. Dung lượng, heap, CPU, disk I/O, giới hạn hệ điều hành, phân vùng mạng và giám sát.
5. Snapshot repository độc lập, phương án phục hồi, quy trình nâng cấp/rolling restart và kiểm thử tải thực tế.

Khả năng mở rộng tìm kiếm, aggregation và vector search phụ thuộc cấu hình index cùng tài nguyên từng node. Một cluster ba node đang `green` chưa chứng minh hệ thống đã đáp ứng yêu cầu về latency, throughput hay khả năng phục hồi production.

## 11. Câu hỏi tự kiểm tra

1. Với một index có 4 primary shard và 1 replica, tổng cộng có bao nhiêu bản shard nếu toàn bộ được phân bổ? Các bản của cùng shard có thể nằm trên cùng node không?
2. Vì sao `es02` và `es03` vẫn giao tiếp với `es01` khi Compose không công bố cổng 9300 ra máy host?
3. Khi `es01` dừng mà hai node khác còn chạy, vì sao `localhost:9200` có thể mất kết nối dù cluster vẫn có elected master?
4. Vì sao index có `number_of_replicas=2` sẽ thường chuyển `yellow` khi chỉ còn hai node, nhưng vẫn có thể tìm kiếm dữ liệu?
5. `cluster.initial_master_nodes` dùng vào thời điểm nào? Vì sao phải bỏ thiết lập này sau lần hình thành cluster?
6. Điều gì làm lab ba container trên một laptop khác với cluster Elasticsearch trải trên ba máy vật lý?

**Kết quả mong đợi:** bạn có một môi trường Elasticsearch ba node có thể khởi chạy, xem health, kiểm tra primary/replica và thực nghiệm sự cố một node. Từ đây có thể tiếp tục các bài về mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search và quản trị cluster dựa trên quan sát thực tế.

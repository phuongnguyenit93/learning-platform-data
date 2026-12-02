# Mô phỏng node hỏng, shard chưa được gán và phục hồi snapshot

Một node Elasticsearch có thể dừng vì lỗi máy chủ, mất kết nối mạng hoặc hỏng ổ đĩa. Khi node rời cluster, Elasticsearch đánh giá lại các shard copy còn lại và quyết định có thể tiếp tục phục vụ dữ liệu hay không. Nếu shard primary không còn bản sao hợp lệ, một phần dữ liệu sẽ không thể tìm kiếm hoặc ghi cho đến khi shard được khôi phục.

Bài thực hành này dựng một cluster Elasticsearch ba node, tạo một index có primary shard nằm trên node es-a, chụp snapshot vào filesystem repository dùng chung, rồi mô phỏng hai mức sự cố: node dừng nhưng data volume còn nguyên và node mất hẳn data volume. Người học sẽ quan sát cluster health, tìm nguyên nhân shard UNASSIGNED, khôi phục node khi dữ liệu còn tồn tại và cuối cùng phục hồi index từ snapshot.

Lab dùng Docker Compose và Elasticsearch self-managed. Các lệnh xóa volume chỉ áp dụng cho những volume lab có tên riêng được khai báo trong Compose bên dưới.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

- Dựng cluster ba node và xác nhận các node đã gia nhập cùng một cluster.
- Phân biệt cluster health green, yellow và red.
- Giải thích vì sao node rời cluster có thể làm replica hoặc primary shard bị unassigned.
- Dùng CAT Shards và Cluster Allocation Explain để xác định shard, vai trò primary/replica và nguyên nhân không thể cấp phát.
- Phân biệt phục hồi từ data path còn nguyên với phục hồi khi không còn shard copy hợp lệ.
- Đăng ký filesystem snapshot repository, tạo snapshot và kiểm tra snapshot.
- Xóa index bị mất primary rồi restore index từ snapshot.
- Xác minh số document, mapping, settings và trạng thái shard sau restore.
- Gỡ quy tắc allocation chỉ dùng để mô phỏng và bật replica để trả index về trạng thái có dự phòng.

## 2. Hiểu trạng thái cluster trước khi làm lab

Cluster health phản ánh khả năng cấp phát shard:

| Trạng thái | Ý nghĩa | Ảnh hưởng |
|---|---|---|
| green | Tất cả primary và replica shard đã được cấp phát | Đủ các bản sao shard theo cấu hình |
| yellow | Tất cả primary shard đã active, nhưng ít nhất một replica chưa được cấp phát | Dữ liệu vẫn có thể truy cập; mức dự phòng giảm |
| red | Ít nhất một primary shard chưa được cấp phát | Dữ liệu thuộc shard đó không khả dụng |

green không tự động có nghĩa là dữ liệu có dự phòng. Index có number_of_replicas bằng 0 vẫn có thể green vì Elasticsearch không được yêu cầu tạo replica nào. Lab cố ý dùng cấu hình này để tạo tình huống primary shard mất bản sao duy nhất khi node bị xóa data volume.

Khi một node dừng, kết quả phụ thuộc số bản sao còn lại:

- Nếu primary còn hoạt động nhưng replica bị mất, cluster thường chuyển yellow.
- Nếu primary mất nhưng còn replica in-sync, Elasticsearch có thể promote replica thành primary.
- Nếu không còn shard copy hợp lệ, primary ở trạng thái UNASSIGNED và cluster chuyển red.

Vì vậy, không thể kết luận cần restore snapshot chỉ từ việc một node đã dừng. Trước tiên hãy kiểm tra cluster health, shard state và allocation explanation.

## 3. Kiến trúc lab

Lab sử dụng ba node master-eligible và data node. Khi một node dừng, hai node còn lại vẫn có thể duy trì quorum để bầu cluster manager.

Ba container trong bài cùng chạy trên một Docker host. Điều này mô phỏng node/process failure và quorum ở cấp cluster, nhưng không mô phỏng lỗi vật lý của host hay fault domain độc lập. Production cần đặt các node trên các máy hoặc failure domain phù hợp.

~~~mermaid
flowchart TB
    Client["REST client / PowerShell"]
    A["es-a<br/>master + data"]
    B["es-b<br/>master + data"]
    C["es-c<br/>master + data"]
    V[("Shared snapshot volume")]
    DA[("es-a data volume")]
    DB[("es-b data volume")]
    DC[("es-c data volume")]

    Client --> A
    Client --> B
    Client --> C
    A <--> B
    B <--> C
    C <--> A
    A --- V
    B --- V
    C --- V
    A --- DA
    B --- DB
    C --- DC
~~~

lab-products được tạo với một primary shard, không có replica và allocation filter yêu cầu node tên es-a. Đây là cấu hình cố ý để tái hiện mất bản sao dữ liệu một cách xác định; không dùng cách pin shard vào một node như vậy trong production.

Snapshot repository nằm trên volume riêng được mount cùng một đường dẫn vào cả ba node. Xóa data volume của es-a sẽ không xóa snapshot repository.

## 4. Chuẩn bị môi trường

Cần có Docker Engine hoặc Docker Desktop cùng Docker Compose plugin. Nên cấp ít nhất 4 GB RAM cho Docker Desktop để ba Elasticsearch node có đủ bộ nhớ chạy lab.

Trên Linux, đặt vm.max_map_count theo yêu cầu hiện hành của Elasticsearch Docker:

~~~bash
sudo sysctl -w vm.max_map_count=1048576
~~~

Với Docker Desktop dùng WSL 2, có thể cần chạy trong môi trường docker-desktop:

~~~powershell
wsl -d docker-desktop -u root -- sysctl -w vm.max_map_count=1048576
~~~

Nếu phiên bản Docker Desktop/WSL của bạn dùng cách cấu hình khác, hãy áp dụng hướng dẫn system configuration tương ứng của Elastic. Không cần chỉnh vm.max_map_count trong container ứng dụng.

Tạo một thư mục lab riêng, ví dụ elasticsearch-node-failure-lab, rồi lưu nội dung Compose ở phần tiếp theo thành compose.yaml. Không đặt lab trong thư mục chứa data Elasticsearch hiện có.

## 5. Dựng cluster ba node bằng Docker Compose

Compose dưới đây dùng Elasticsearch 9.5.7. Cả ba node dùng chung cluster name, discovery seed hosts và cấu hình path.repo. HTTP API chỉ được bind vào loopback của máy host; transport port 9300 chỉ dùng trong Docker network.

~~~yaml
services:
  es-a:
    image: docker.elastic.co/elasticsearch/elasticsearch:9.5.7
    container_name: es-a
    environment:
      - node.name=es-a
      - cluster.name=es-failure-lab
      - node.roles=master,data,ingest
      - discovery.seed_hosts=es-a,es-b,es-c
      - cluster.initial_master_nodes=es-a,es-b,es-c
      - network.host=0.0.0.0
      - xpack.security.enabled=false
      - path.repo=/usr/share/elasticsearch/snapshots
      - bootstrap.memory_lock=true
      - ES_JAVA_OPTS=-Xms512m -Xmx512m
    ports:
      - "127.0.0.1:9200:9200"
    volumes:
      - es-a-data:/usr/share/elasticsearch/data
      - snapshot-store:/usr/share/elasticsearch/snapshots
    mem_limit: 1g
    ulimits:
      memlock:
        soft: -1
        hard: -1

  es-b:
    image: docker.elastic.co/elasticsearch/elasticsearch:9.5.7
    container_name: es-b
    environment:
      - node.name=es-b
      - cluster.name=es-failure-lab
      - node.roles=master,data,ingest
      - discovery.seed_hosts=es-a,es-b,es-c
      - cluster.initial_master_nodes=es-a,es-b,es-c
      - network.host=0.0.0.0
      - xpack.security.enabled=false
      - path.repo=/usr/share/elasticsearch/snapshots
      - bootstrap.memory_lock=true
      - ES_JAVA_OPTS=-Xms512m -Xmx512m
    ports:
      - "127.0.0.1:9201:9200"
    volumes:
      - es-b-data:/usr/share/elasticsearch/data
      - snapshot-store:/usr/share/elasticsearch/snapshots
    mem_limit: 1g
    ulimits:
      memlock:
        soft: -1
        hard: -1

  es-c:
    image: docker.elastic.co/elasticsearch/elasticsearch:9.5.7
    container_name: es-c
    environment:
      - node.name=es-c
      - cluster.name=es-failure-lab
      - node.roles=master,data,ingest
      - discovery.seed_hosts=es-a,es-b,es-c
      - cluster.initial_master_nodes=es-a,es-b,es-c
      - network.host=0.0.0.0
      - xpack.security.enabled=false
      - path.repo=/usr/share/elasticsearch/snapshots
      - bootstrap.memory_lock=true
      - ES_JAVA_OPTS=-Xms512m -Xmx512m
    ports:
      - "127.0.0.1:9202:9200"
    volumes:
      - es-c-data:/usr/share/elasticsearch/data
      - snapshot-store:/usr/share/elasticsearch/snapshots
    mem_limit: 1g
    ulimits:
      memlock:
        soft: -1
        hard: -1

volumes:
  es-a-data:
    name: es-failure-lab-es-a-data
  es-b-data:
    name: es-failure-lab-es-b-data
  es-c-data:
    name: es-failure-lab-es-c-data
  snapshot-store:
    name: es-failure-lab-snapshot-store
~~~

Trong lab, security bị tắt để các REST request ngắn gọn và tập trung vào shard recovery. Các cổng HTTP chỉ lắng nghe trên 127.0.0.1. Không dùng cấu hình này cho môi trường có thể truy cập từ mạng khác hoặc chứa dữ liệu thật.

path.repo là cấu hình tĩnh và phải giống nhau trên mọi master/data node có thể tham gia snapshot. Volume snapshot-store được mount cùng đường dẫn /usr/share/elasticsearch/snapshots trên cả ba node.

## 6. Khởi động và kiểm tra cluster

Chạy trong thư mục có compose.yaml:

~~~powershell
docker compose up -d
docker compose ps
~~~

Kiểm tra node A:

~~~powershell
curl.exe http://localhost:9200/
~~~

Đợi cluster đạt green:

~~~http
GET _cluster/health?wait_for_status=green&timeout=120s
~~~

Liệt kê node:

~~~http
GET _cat/nodes?v=true&h=name,node.role,master,ip
~~~

Kết quả phải có es-a, es-b, es-c; mỗi node có role master và data. Chỉ tiếp tục khi cluster có một cluster manager được bầu và cả ba node đã tham gia cùng cluster.

### Gỡ cấu hình bootstrap sau lần khởi động đầu

cluster.initial_master_nodes chỉ dùng để bootstrap một cluster mới. Sau khi cluster hình thành, xóa dòng này khỏi cả ba service trong compose.yaml; giữ discovery.seed_hosts.

Áp dụng cấu hình mới lần lượt từng node để hai node còn lại luôn duy trì quorum:

~~~powershell
docker compose up -d --no-deps --force-recreate es-a
~~~

Đợi es-a gia nhập lại và cluster ổn định, rồi làm tương tự với es-b và es-c:

~~~powershell
docker compose up -d --no-deps --force-recreate es-b
docker compose up -d --no-deps --force-recreate es-c
~~~

Kiểm tra lại _cat/nodes và cluster health. Việc recreate container giữ nguyên named data volumes; không thêm -v vào lệnh docker compose down.

## 7. Tạo index có primary shard nằm trên es-a

Tạo index có một primary shard, không có replica và một allocation requirement theo node name:

~~~http
PUT lab-products
Content-Type: application/json

{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "index.routing.allocation.require._name": "es-a"
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "integer"
      }
    }
  }
}
~~~

Allocation filter require._name là hard constraint: primary shard chỉ có thể được cấp phát vào node có tên es-a. Đây là cách tạo lỗi có thể lặp lại trong lab, không phải cấu hình phân phối shard khuyến nghị cho production.

Kiểm tra vị trí shard:

~~~http
GET _cat/shards/lab-products?v=true&h=index,shard,prirep,state,node,unassigned.reason
~~~

Expected: shard 0, vai trò p, trạng thái STARTED, node es-a. Cluster health của index là green, dù replica count bằng 0.

## 8. Nạp dữ liệu và xác minh trước snapshot

Thêm ba document có ID cố định. refresh=wait_for giúp document xuất hiện trong search trước khi request trả về:

~~~http
PUT lab-products/_doc/P-100?refresh=wait_for
Content-Type: application/json

{
  "sku": "P-100",
  "name": "Mechanical Keyboard",
  "category": "peripheral",
  "price": 120
}
~~~

~~~http
PUT lab-products/_doc/P-101?refresh=wait_for
Content-Type: application/json

{
  "sku": "P-101",
  "name": "Wireless Mouse",
  "category": "peripheral",
  "price": 45
}
~~~

~~~http
PUT lab-products/_doc/P-102?refresh=wait_for
Content-Type: application/json

{
  "sku": "P-102",
  "name": "USB-C Hub",
  "category": "accessory",
  "price": 75
}
~~~

Kiểm tra số lượng:

~~~http
GET lab-products/_count
~~~

Expected response có count bằng 3. Kiểm tra thêm ID và nội dung:

~~~http
GET lab-products/_search
Content-Type: application/json

{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "sku": "asc"
    }
  ]
}
~~~

Ghi lại count, các ID, mapping và index settings. Đây là baseline để đối chiếu sau khi phục hồi.

## 9. Đăng ký filesystem snapshot repository

Filesystem repository phải nằm dưới một trong các đường dẫn đã khai báo trong path.repo. Trong Compose, mọi node đều mount cùng volume tại /usr/share/elasticsearch/snapshots.

Đăng ký repository:

~~~http
PUT _snapshot/lab-fs-repo
Content-Type: application/json

{
  "type": "fs",
  "settings": {
    "location": "/usr/share/elasticsearch/snapshots/lab-fs-repo"
  }
}
~~~

Kiểm tra repository:

~~~http
POST _snapshot/lab-fs-repo/_verify
~~~

Response phải liệt kê các node tham gia xác minh. Nếu repository không verify được, kiểm tra path.repo, quyền đọc/ghi của tiến trình Elasticsearch và việc mount cùng volume tại cùng đường dẫn trên tất cả node.

Filesystem repository trong bài là shared Docker volume trên cùng một Docker host. Trong production, dùng storage được hỗ trợ như shared filesystem, S3, Azure hoặc Google Cloud Storage theo deployment; không giả định một Docker local volume là kho backup có độ bền cao.

Snapshot không chứa cấu hình node hoặc thông tin đăng ký snapshot repository. Khi restore sang cluster mới, phải cấu hình path.repo trên các node đích, mount repository và đăng ký repository trước khi gửi restore request. Trong bài này, cluster metadata vẫn tồn tại trên es-b và es-c nên repository đã đăng ký tiếp tục dùng được.

## 10. Tạo snapshot trước khi gây sự cố

Chỉ snapshot khi primary shard đang hoạt động. Kiểm tra lại:

~~~http
GET _cluster/health/lab-products?wait_for_status=green&timeout=60s
~~~

Tạo snapshot chỉ chứa index lab-products, không khôi phục global cluster state:

~~~http
PUT _snapshot/lab-fs-repo/before-node-loss?wait_for_completion=true
Content-Type: application/json

{
  "indices": "lab-products",
  "include_global_state": false
}
~~~

Kiểm tra snapshot:

~~~http
GET _snapshot/lab-fs-repo/before-node-loss
~~~

Xác nhận:

- Snapshot có trạng thái SUCCESS.
- Danh sách indices có lab-products.
- Shard total bằng 1 và failed bằng 0.
- Snapshot đã hoàn tất trước khi dừng node.

Snapshot chỉ chứa dữ liệu đã có tại thời điểm snapshot. Nếu có thay đổi được ghi sau thời điểm đó nhưng trước sự cố, các thay đổi này có thể không xuất hiện trong dữ liệu phục hồi. Khoảng dữ liệu có thể mất phụ thuộc thời điểm snapshot và yêu cầu RPO của ứng dụng.

## 11. Mô phỏng node es-a bị dừng

Dừng riêng node es-a:

~~~powershell
docker compose stop es-a
~~~

Hai node es-b và es-c vẫn chạy, do đó cluster manager có thể tiếp tục được bầu. Gọi API qua cổng của es-b:

~~~powershell
curl.exe "http://localhost:9201/_cluster/health/lab-products?wait_for_status=red&timeout=60s&pretty"
~~~

Cluster es-failure-lab vẫn có quorum, nhưng index lab-products chuyển red vì primary shard duy nhất nằm trên node đã dừng.

Liệt kê node còn sống:

~~~http
GET _cat/nodes?v=true&h=name,node.role,master
~~~

Liệt kê shard:

~~~http
GET _cat/shards/lab-products?v=true&h=index,shard,prirep,state,node,unassigned.reason
~~~

Expected: primary shard 0 ở trạng thái UNASSIGNED, nguyên nhân thường là NODE_LEFT. Vì index không có replica, cluster không còn bản sao dữ liệu nào đang hoạt động.

## 12. Dùng Cluster Allocation Explain tìm nguyên nhân

Gửi request:

~~~http
POST _cluster/allocation/explain
Content-Type: application/json

{
  "index": "lab-products",
  "shard": 0,
  "primary": true
}
~~~

Đọc các trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| current_state | Trạng thái hiện tại của shard |
| unassigned_info.reason | Sự kiện làm shard trở thành unassigned |
| can_allocate | Elasticsearch có thể cấp phát shard hay không |
| allocate_explanation | Lý do tổng quát |
| node_allocation_decisions | Quyết định của từng node |
| deciders | Các quy tắc cho phép hoặc từ chối allocation |

Trong kịch bản này, node es-a không hoạt động và không có replica. Allocation explanation có thể báo no_valid_shard_copy. Đây là dấu hiệu không còn bản sao shard hợp lệ để cấp phát. Hãy đọc response thực tế vì nguyên nhân có thể khác nếu cluster đang trong một trạng thái khác.

Không dùng allocate_empty_primary để làm shard chuyển sang active trong khi chưa xác minh dữ liệu. Lệnh này tạo một primary rỗng và có thể làm mất dữ liệu đã được ghi nhận trước đó.

## 13. Nhánh A — Node quay lại và data volume vẫn còn

Ở nhánh đầu tiên, chỉ cần khởi động lại container; không xóa data volume:

~~~powershell
docker compose start es-a
~~~

Đợi cluster phục hồi:

~~~http
GET _cluster/health/lab-products?wait_for_status=green&timeout=120s
~~~

Kiểm tra shard:

~~~http
GET _cat/shards/lab-products?v=true&h=index,shard,prirep,state,node
~~~

Kiểm tra document:

~~~http
GET lab-products/_count
~~~

Expected: primary shard trở lại STARTED trên es-a và count vẫn bằng 3. Node đã quay lại cùng data path cũ nên Elasticsearch có thể sử dụng shard copy còn nguyên trên ổ đĩa.

Kịch bản này là node outage tạm thời. Snapshot không phải cơ chế đầu tiên cần dùng khi node chỉ tạm thời mất kết nối và data path vẫn còn nguyên. Hãy cho node gia nhập lại và theo dõi recovery trước khi quyết định restore.

## 14. Nhánh B — Mô phỏng mất data volume của node

Nhánh này mô phỏng node bị mất ổ đĩa chứa shard. Chỉ thực hiện trên lab vì lệnh tiếp theo xóa vĩnh viễn named volume es-failure-lab-es-a-data.

Dừng node:

~~~powershell
docker compose stop es-a
~~~

Xóa đúng data volume của node A:

~~~powershell
docker volume rm es-failure-lab-es-a-data
~~~

Khởi động lại service. Docker tạo data volume mới rỗng:

~~~powershell
docker compose up -d es-a
~~~

Đợi es-a xuất hiện lại trong cluster:

~~~http
GET _cat/nodes?v=true&h=name,node.role,master
~~~

Sau khi node mới gia nhập, kiểm tra cluster health và shard:

~~~http
GET _cluster/health/lab-products
~~~

~~~http
GET _cat/shards/lab-products?v=true&h=index,shard,prirep,state,node,unassigned.reason
~~~

Primary vẫn có thể UNASSIGNED dù node có cùng tên es-a đã quay lại. Node mới không có shard data cũ; node name không thay thế cho shard copy hợp lệ.

Gọi lại Allocation Explain:

~~~http
POST _cluster/allocation/explain
Content-Type: application/json

{
  "index": "lab-products",
  "shard": 0,
  "primary": true
}
~~~

Nếu response báo no_valid_shard_copy, điều đó phù hợp với tình huống data volume duy nhất chứa primary đã bị xóa. Đây là lúc cần phục hồi từ snapshot hoặc một bản sao dữ liệu hợp lệ khác.

## 15. Xác minh snapshot vẫn còn sau khi mất node

Snapshot repository nằm trên volume es-failure-lab-snapshot-store, tách biệt với es-failure-lab-es-a-data. Node es-b và es-c vẫn mount repository nên có thể đọc snapshot.

Kiểm tra snapshot qua cổng es-b:

~~~http
GET _snapshot/lab-fs-repo/before-node-loss
~~~

Nếu repository còn truy cập được và snapshot SUCCESS, có thể dùng snapshot này để phục hồi index.

Không sao chép, sửa hoặc xóa file bên trong repository trong khi Elasticsearch đang sử dụng nó. Snapshot repository có cấu trúc metadata và segment riêng; thao tác filesystem tùy tiện có thể làm repository hỏng.

## 16. Xóa index lỗi và restore snapshot

Elasticsearch không restore trực tiếp lên một index đang mở có cùng tên. Trong lab này, index lab-products đang red và không còn shard copy; xóa metadata index lỗi trước khi restore.

~~~http
DELETE lab-products
~~~

Xác nhận index đã biến mất:

~~~http
GET _cat/indices/lab-products?v
~~~

Index không còn trong danh sách; một số client có thể biểu diễn truy vấn index không tồn tại bằng HTTP 404.

Restore đúng index từ snapshot:

~~~http
POST _snapshot/lab-fs-repo/before-node-loss/_restore?wait_for_completion=true
Content-Type: application/json

{
  "indices": "lab-products",
  "include_global_state": false,
  "ignore_unavailable": false
}
~~~

Restore cần cluster đang hoạt động và có cluster manager được bầu. Repository phải được đăng ký, truy cập được và phiên bản snapshot phải tương thích với cluster đích.

Snapshot đã lưu index settings, bao gồm allocation requirement es-a. Node es-a đã được khởi động lại nên điều kiện này hiện có node phù hợp. Elasticsearch phục hồi primary shard từ snapshot repository.

## 17. Theo dõi quá trình recovery và xác minh dữ liệu

Đợi index trở lại green:

~~~http
GET _cluster/health/lab-products?wait_for_status=green&timeout=120s
~~~

Theo dõi shard:

~~~http
GET _cat/shards/lab-products?v=true&h=index,shard,prirep,state,node
~~~

Theo dõi chi tiết recovery:

~~~http
GET lab-products/_recovery?human=true
~~~

Xác minh count:

~~~http
GET lab-products/_count
~~~

Expected count bằng 3. Xác minh nội dung:

~~~http
GET lab-products/_search
Content-Type: application/json

{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "sku": "asc"
    }
  ]
}
~~~

Expected IDs: P-100, P-101, P-102. Đối chiếu tên, category, price và mapping với baseline trước snapshot. Chỉ xem restore là hoàn tất sau khi shard primary active và dữ liệu đã được xác minh.

## 18. Gỡ allocation pin và bật replica

Index được khôi phục vẫn có setting chỉ cho phép allocation vào es-a. Đây là cấu hình phục vụ mô phỏng. Gỡ requirement này và bật một replica:

~~~http
PUT lab-products/_settings
Content-Type: application/json

{
  "index.routing.allocation.require._name": null,
  "index.number_of_replicas": 1
}
~~~

Giá trị null xóa allocation requirement và đưa setting về trạng thái mặc định. Elasticsearch có thể đặt replica lên node data khác với primary.

Đợi cluster green:

~~~http
GET _cluster/health/lab-products?wait_for_status=green&timeout=120s
~~~

Xác nhận primary và replica nằm trên hai node khác nhau:

~~~http
GET _cat/shards/lab-products?v=true&h=index,shard,prirep,state,node
~~~

Kết quả mong đợi có một dòng p và một dòng r, đều STARTED, với hai node khác nhau. Kiểm tra lại count vẫn bằng 3.

## 19. Bài học về replica và snapshot

Replica và snapshot giải quyết hai loại rủi ro khác nhau:

| Cơ chế | Mục tiêu | Giới hạn |
|---|---|---|
| Replica shard | Duy trì bản sao online để promote khi node mất | Không phải bản backup độc lập; thao tác xóa hoặc cập nhật sai được phản ánh sang replica |
| Snapshot | Lưu bản backup ngoài data path của node | Có RPO theo lịch snapshot; cần repository và quy trình restore |
| Persistent data volume | Giữ dữ liệu khi container/node process khởi động lại | Không bảo vệ khỏi mất ổ đĩa hoặc xóa volume |
| Shared snapshot repository | Cho các node truy cập cùng backup | Phải bảo vệ tính toàn vẹn, quyền truy cập và tính sẵn sàng của storage |

Trong production, cần kết hợp replica phù hợp với topology, snapshot schedule, retention, kiểm tra restore định kỳ và giám sát dung lượng repository. Không xem green là bằng chứng backup có thể phục hồi.

## 20. RPO và RTO trong kịch bản này

RPO (Recovery Point Objective) là lượng dữ liệu tối đa có thể chấp nhận mất, thường được tính bằng thời gian từ lần thay đổi cuối cùng đến bản snapshot có thể restore.

RTO (Recovery Time Objective) là thời gian mục tiêu để dịch vụ trở lại hoạt động sau sự cố. RTO gồm phát hiện sự cố, khôi phục node hoặc cluster, restore shard, kiểm tra dữ liệu và mở lại luồng ghi.

Với lab:

- Node quay lại và data volume còn nguyên: thời gian recovery chủ yếu phụ thuộc việc node gia nhập cluster và shard recovery.
- Data volume bị mất: dữ liệu phục hồi đến thời điểm snapshot before-node-loss; các ghi nhận sau snapshot có thể mất.
- Restore snapshot: RTO phụ thuộc kích thước shard, throughput repository, network, disk và tài nguyên cluster.

Hãy ghi lại thời gian từ lúc dừng node đến khi index green, rồi từ lúc bắt đầu restore đến khi xác minh xong document. Đây là số đo của lab, không phải cam kết RTO cho production.

## 21. Troubleshooting

| Triệu chứng | Kiểm tra | Hướng xử lý |
|---|---|---|
| Node không gia nhập cluster | GET _cat/nodes, log container, discovery.seed_hosts, cluster name | Sửa discovery/network và xác nhận node join đúng cluster UUID |
| Cluster không có cluster manager | Số master-eligible node đang sống, transport connectivity | Khôi phục quorum; không bootstrap cluster mới trên data path cũ |
| Index yellow | CAT Shards để tìm replica UNASSIGNED | Kiểm tra số data node, replica count, allocation filters và disk watermark |
| Index red | CAT Shards và Allocation Explain cho primary | Xác định node/data copy còn lại trước khi restore |
| no_valid_shard_copy | Node chứa in-sync copy đã trở lại chưa | Nếu không còn bản sao hợp lệ, phục hồi từ snapshot |
| Allocation bị từ chối bởi filter | node_allocation_decisions và deciders | Kiểm tra index.routing.allocation.require/include/exclude |
| Repository không verify được | path.repo, mount path và filesystem permissions | Đồng nhất cấu hình trên master/data nodes và kiểm tra quyền đọc/ghi |
| Snapshot không có index mong muốn | Snapshot indices, state, shards.failed | Tạo snapshot mới khi primary shard hoạt động |
| Restore báo index đã tồn tại | Kiểm tra index cùng tên | Xóa index lỗi trong lab hoặc restore sang tên khác |
| Restore không allocate được | Allocation Explain và index allocation settings | Kiểm tra node phù hợp với allocation filters, disk và shard limits |
| Restore xong nhưng health chưa green | CAT Shards, _recovery, replica allocation | Chờ recovery; kiểm tra điều kiện cấp phát replica |
| Repository không thấy snapshot mới | Đăng ký repository read/write, repository path, snapshot list | Xác minh cluster đang truy cập đúng repository và snapshot name |

Khi Allocation Explain trả no_valid_shard_copy, đừng thử cấp phát một empty primary để làm cluster chuyển xanh. Cần xác định có thể khôi phục node chứa shard cũ hay phải restore snapshot.

## 22. Những thao tác không nên dùng trong sự cố thật

- Không xóa data directory hoặc Docker volume của node trước khi xác định shard copy nào còn lại.
- Không chạy docker compose down -v nếu còn cần giữ data volume hoặc snapshot volume.
- Không sao chép thư mục data Elasticsearch bằng file copy để thay thế snapshot.
- Không chỉnh sửa file trong snapshot repository bằng công cụ filesystem khi repository đang được Elasticsearch sử dụng.
- Không đăng ký cùng repository ở nhiều cluster với quyền ghi đồng thời; cluster phụ nên đăng ký read-only.
- Không restore snapshot lên index đang mở có cùng tên.
- Không restore snapshot có version không tương thích với cluster đích.
- Không dùng allocate_empty_primary để bỏ qua no_valid_shard_copy.
- Không chạy allocate_stale_primary khi chưa hiểu rõ nguy cơ loại bỏ các acknowledged writes mới hơn.
- Không bật security off hoặc publish transport port ra mạng trong môi trường production.

Snapshot là phương thức backup được hỗ trợ của Elasticsearch. Bản sao trực tiếp thư mục data node không phải phương án backup/restore được hỗ trợ vì không bảo đảm tính nhất quán toàn cluster.

## 23. Dọn dẹp lab

Nếu muốn giữ snapshot để thực hành restore lại, chỉ dừng container:

~~~powershell
docker compose stop
~~~

Nếu đã hoàn thành và không cần giữ dữ liệu lab, xóa container, network và named volumes:

~~~powershell
docker compose down -v
~~~

Lệnh -v xóa cả es-failure-lab-es-a-data, es-failure-lab-es-b-data, es-failure-lab-es-c-data và es-failure-lab-snapshot-store. Không chạy lệnh này nếu muốn giữ snapshot.

## 24. Bài tập mở rộng

**Bài 1 — So sánh replica promotion**

Tạo một index khác có một replica, phân bố primary và replica trên hai node khác nhau. Dừng node giữ primary và quan sát replica được promote. So sánh cluster health với index không có replica.

**Bài 2 — Tạo replica chưa cấp phát**

Tạo index có hai replica nhưng chỉ có hai data node. Quan sát cluster yellow, sau đó thêm data node hoặc giảm replica count để cluster có thể đạt green.

**Bài 3 — Allocation filter sai**

Đặt index.routing.allocation.require._name thành một node không tồn tại. Dùng Allocation Explain xác định decider filter, sau đó sửa hoặc xóa setting và theo dõi shard được cấp phát.

**Bài 4 — Restore sang tên khác**

Restore snapshot với rename_pattern và rename_replacement để tạo index mới. So sánh count và nội dung trước khi chuyển ứng dụng sang index phục hồi.

**Bài 5 — Đo RTO**

Đo thời gian từ lúc xóa data volume đến khi restore xong, shard active và API search trả đủ ba document. Lặp lại với snapshot lớn hơn để quan sát ảnh hưởng của kích thước shard.

**Bài 6 — Kiểm tra repository**

Chạy repository verify, liệt kê snapshot, kiểm tra shard failures và thực hành đăng ký repository read-only ở một cluster thử nghiệm khác.

## 25. Checklist hoàn thành

- [ ] Ba node gia nhập cùng cluster và cluster manager được bầu.
- [ ] Đã gỡ cluster.initial_master_nodes sau lần bootstrap đầu.
- [ ] lab-products có một primary shard trên es-a.
- [ ] Đã nạp ba document và xác nhận count bằng 3.
- [ ] Snapshot before-node-loss có trạng thái SUCCESS.
- [ ] Khi dừng es-a, đã quan sát primary UNASSIGNED và cluster red.
- [ ] Đã dùng Allocation Explain để đọc nguyên nhân.
- [ ] Khi khởi động lại node với data volume còn nguyên, shard tự phục hồi.
- [ ] Khi xóa data volume, shard không thể phục hồi từ node mới chỉ dựa vào node name.
- [ ] Snapshot repository vẫn còn sau khi data volume của node bị xóa.
- [ ] Đã xóa index lỗi và restore snapshot thành công.
- [ ] Đã xác minh ba document sau restore.
- [ ] Đã gỡ allocation pin và bật replica.
- [ ] Cluster trở lại green, primary và replica nằm trên hai node khác nhau.
- [ ] Đã ghi nhận RPO/RTO thực tế của lab.

## Tài liệu tham khảo chính thức

- [Elastic — Start a multi-node Elasticsearch cluster with Docker Compose](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/install-elasticsearch-docker-compose)
- [Elastic — Discovery and cluster formation settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/discovery-cluster-formation-settings)
- [Elastic — Snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore)
- [Elastic — Shared file system repository](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/shared-file-system-repository)
- [Elastic — Create or update a snapshot repository API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-create-repository)
- [Elastic — Create a snapshot API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-create)
- [Elastic — Restore a snapshot](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/restore-snapshot)
- [Elastic — Restore snapshot API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-snapshot-restore)
- [Elastic — Diagnose unassigned shards](https://www.elastic.co/docs/troubleshoot/elasticsearch/diagnose-unassigned-shards)
- [Elastic — Cluster allocation explain API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-allocation-explain)
- [Elastic — Shard allocation, relocation, and recovery](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery)
- [Elastic — Update index settings API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-put-settings)
- [Elastic — Important system configuration](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/important-settings-configuration)

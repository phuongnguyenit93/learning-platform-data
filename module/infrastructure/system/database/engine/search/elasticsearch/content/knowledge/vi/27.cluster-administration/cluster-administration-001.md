# Discovery, bootstrap lần đầu và cluster.initial_master_nodes

## 1. Discovery và cluster formation là gì?

Một Elasticsearch cluster gồm một hoặc nhiều node phối hợp để lưu trữ, tìm kiếm và quản lý dữ liệu. Khi node khởi động, nó cần biết cách tìm các node khác, xác định cluster mà nó thuộc về và tham gia vào quá trình bầu chọn master node. Chuỗi hoạt động này được gọi là **discovery and cluster formation**.

Quá trình có hai tình huống chính:

- **Node chưa từng tham gia cluster:** nếu đang tạo một cluster mới, các master-eligible nodes cần thực hiện bootstrap lần đầu để thống nhất cluster metadata và hình thành cluster UUID.
- **Node gia nhập cluster đã tồn tại:** node tìm các master-eligible nodes của cluster thông qua seed addresses, sau đó nhận cluster state từ elected master. Node mới không tự bootstrap một cluster khác.

Có hai cấu hình thường bị nhầm lẫn:

- **discovery.seed_hosts:** danh sách địa chỉ mạng để node bắt đầu tìm các master-eligible nodes và peer.
- **cluster.initial_master_nodes:** danh sách tên node chính xác được dùng để xác định initial voting configuration khi tạo cluster mới lần đầu.

Hai setting có mục tiêu khác nhau. Seed hosts giúp tìm đường tới peer; initial master nodes xác định những node có quyền tham gia lần bootstrap đầu tiên. Cấu hình sai có thể khiến node không tìm thấy master, cluster không bầu được master hoặc vô tình hình thành nhiều cluster riêng biệt.

Bài thuộc chương **Quản trị cluster** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối node discovery, transport networking, master-eligible roles, quorum, bootstrap configuration, cluster UUID, node enrollment, restart và troubleshooting.

Sau bài học, bạn có thể:

1. Giải thích discovery và cluster formation.
2. Phân biệt node discovery, master election và cluster-state publishing.
3. Phân biệt discovery.seed_hosts với cluster.initial_master_nodes.
4. Chọn đúng địa chỉ seed host và transport port.
5. Cấu hình bootstrap cho cluster mới có một hoặc ba master-eligible nodes.
6. Giữ cluster.name và node.name nhất quán.
7. Hiểu vì sao initial master node names phải khớp chính xác với node.name.
8. Xóa cluster.initial_master_nodes sau khi cluster hình thành.
9. Thêm node vào cluster đang chạy mà không bootstrap cluster mới.
10. Phân biệt first startup, rolling restart và full-cluster restart.
11. Hiểu quorum và nguy cơ split brain.
12. Kiểm tra cluster UUID để xác nhận các node thuộc cùng cluster.
13. Chẩn đoán master_not_discovered_exception và node join failures.
14. Xây dựng cấu hình discovery an toàn cho môi trường production.

**Quy tắc quan trọng nhất:** cluster.initial_master_nodes chỉ dùng cho lần bootstrap đầu tiên của một cluster mới. Khi cluster đã hình thành, hãy xóa setting này khỏi cấu hình của tất cả node và tuyệt đối không đặt lại cho cluster đó, kể cả khi restart toàn cluster.

## 2. Các bước hình thành cluster

### 2.1. Luồng hoạt động

Một node cần tìm được các master-eligible nodes để tham gia cluster. Khi chưa biết elected master, node khởi động discovery process:

~~~mermaid
flowchart TD
    A["Node khởi động"] --> B["Đọc cluster.name và node roles"]
    B --> C["Đọc seed addresses"]
    C --> D["Probe transport endpoints"]
    D --> E["Nhận diện master-eligible peers"]
    E --> F["Trao đổi danh sách peer"]
    F --> G{"Cluster đã bootstrap?"}
    G -->|Chưa| H["Initial master election / bootstrap"]
    G -->|Rồi| I["Tìm elected master hiện tại"]
    H --> J["Hình thành cluster và cluster UUID"]
    I --> K["Join cluster đã tồn tại"]
    J --> L["Publish cluster state"]
    K --> L
~~~

Luồng này là mô hình khái niệm. Discovery thực tế lặp lại các vòng probe, trao đổi peer và kiểm tra kết nối cho tới khi node tìm được cluster phù hợp hoặc có đủ điều kiện bootstrap.

### 2.2. Discovery

Discovery là quá trình node tìm các node khác khi chưa biết master. Quá trình có thể chạy:

- Khi Elasticsearch node vừa khởi động.
- Khi node mất kết nối với elected master.
- Khi master cũ gặp lỗi và cluster cần bầu master mới.
- Khi node mới muốn gia nhập cluster hiện có.

Node bắt đầu với các seed addresses và các peer đã biết từ lần tham gia cluster trước. Node probe địa chỉ, xác minh node từ xa và hỏi danh sách master-eligible peers mà node đó biết. Quá trình trao đổi peer giúp discovery lan rộng tới các master-eligible nodes khác.

Seed hosts không phải danh sách membership cố định và không có nghĩa mọi địa chỉ phải trả lời trong mọi discovery round. Nó là điểm khởi đầu để tìm peer. Sau khi node gia nhập cluster, elected master quản lý cluster membership và cluster state.

### 2.3. Master election

Master election là quá trình các master-eligible nodes thống nhất một node làm elected master. Chỉ node có role master mới tham gia bầu chọn master.

Elected master chịu trách nhiệm điều phối cluster state, ví dụ:

- Tạo hoặc xóa index.
- Cập nhật mapping và settings.
- Phân bổ shard.
- Theo dõi node join/leave.
- Publish cluster state tới các node khác.

Data node hoặc ingest-only node không thể trở thành elected master nếu không có role master.

### 2.4. Cluster-state publishing

Sau khi elected master thay đổi cluster state, master publish state mới tới các node trong cluster. Những thay đổi này cần được các node có quyền biểu quyết chấp nhận theo cơ chế quorum.

Nếu không có elected master ổn định, nhiều thao tác quản trị và indexing sẽ bị ảnh hưởng. Vì vậy, khi cluster báo lỗi master discovery, cần xử lý discovery/quorum trước khi điều tra các lỗi ứng dụng ở tầng cao hơn.

## 3. Node roles và master-eligible nodes

### 3.1. Master-eligible node

Node có role master có thể tham gia master election. Một cluster production thường duy trì một nhóm master-eligible nhỏ và ổn định, thường là ba dedicated master nodes đặt trên các failure domains khác nhau.

Ví dụ:

| Node | Roles | Trách nhiệm |
|---|---|---|
| es-master-a | master | Quản lý cluster state và election |
| es-master-b | master | Master-eligible dự phòng |
| es-master-c | master | Master-eligible dự phòng |
| es-data-a | data_hot, data_content | Lưu shard và phục vụ query |
| es-data-b | data_hot, data_content | Lưu shard và phục vụ query |
| es-ingest-a | ingest | Xử lý ingest pipeline |

Đây là ví dụ topology. Vai trò cụ thể cần phù hợp với workload, tier và phiên bản Elasticsearch.

### 3.2. Dedicated master nodes

Dedicated master node chỉ chạy role master, không kiêm data/ingest workload nặng. Cách tách role giúp elected master xử lý cluster state và coordination ổn định hơn khi data nodes có indexing/search load cao.

Cấu hình minh họa:

~~~yaml
node.name: es-master-a
node.roles: [ master ]
~~~

Data node:

~~~yaml
node.name: es-data-a
node.roles: [ data_hot, data_content ]
~~~

Node chỉ có role data không phải master-eligible. Node ingest-only cũng không phải master-eligible nếu không có role master.

### 3.3. Số lượng master-eligible nodes

Trong một cluster production thông dụng:

- 3 master-eligible nodes: cluster thường chịu được một node master-eligible unavailable mà vẫn còn quorum.
- 2 master-eligible nodes: khi mất một node, node còn lại không có majority để tiếp tục quyết định.
- 1 master-eligible node: không có redundancy cho master election.

Với ba master-eligible nodes, quorum là hai phiếu. Không dừng đồng thời một nửa hoặc nhiều hơn số node trong voting configuration nếu muốn cluster tiếp tục hoạt động.

Không tăng master-eligible nodes tùy tiện. Cluster tự điều chỉnh voting configuration khi node join/leave; topology cần được thiết kế và thay đổi theo quy trình quản trị.

### 3.4. Không nhầm master-eligible với elected master

Master-eligible mô tả khả năng tham gia bầu cử. Elected master là node hiện đang thắng election và điều phối cluster state. Một cluster có thể có ba master-eligible nodes nhưng chỉ có một elected master tại một thời điểm.

## 4. discovery.seed_hosts

### 4.1. Mục đích

discovery.seed_hosts cung cấp địa chỉ của các master-eligible nodes để node bắt đầu discovery.

Ví dụ:

~~~yaml
discovery.seed_hosts:
  - 10.10.0.11:9300
  - 10.10.0.12:9300
  - 10.10.0.13:9300
~~~

Có thể dùng hostname:

~~~yaml
discovery.seed_hosts:
  - es-master-a.internal.example
  - es-master-b.internal.example:9300
  - es-master-c.internal.example:9300
~~~

Địa chỉ có thể là hostname, IPv4 hoặc IPv6. Với IPv6, đặt địa chỉ trong dấu ngoặc vuông khi khai báo port, ví dụ [2001:db8::10]:9300.

### 4.2. Transport port

Elasticsearch dùng transport interface cho giao tiếp node-to-node. Port mặc định thường là 9300 nếu không cấu hình transport port khác.

Các khái niệm cần phân biệt:

| Thành phần | Vai trò |
|---|---|
| HTTP port | Client REST API, mặc định thường là 9200 |
| Transport port | Node-to-node communication, mặc định thường là 9300 |
| discovery.seed_hosts | Danh sách host/port để probe |
| transport.publish_address | Địa chỉ node quảng bá cho peer kết nối |
| network.host | Địa chỉ bind/network configuration theo node |

Node có thể trả lời REST API qua HTTP 9200 nhưng vẫn không join được cluster nếu transport 9300 bị firewall chặn hoặc publish address không thể truy cập.

### 4.3. Seed hosts không phải initial master list

Ví dụ:

~~~yaml
discovery.seed_hosts:
  - 10.10.0.11:9300
  - 10.10.0.12:9300
  - 10.10.0.13:9300
~~~

Danh sách trên là địa chỉ mạng. Nó không nói rằng node.name phải có các giá trị IP đó và không thay thế cluster.initial_master_nodes.

Seed list nên đủ đa dạng để node vẫn có thể tìm thấy cluster khi một seed host unavailable. Không nhất thiết phải liệt kê mọi data node; thường liệt kê master-eligible nodes.

### 4.4. DNS và địa chỉ publish

Khi seed host là hostname, Elasticsearch dùng DNS để resolve địa chỉ. Nếu hostname trả về nhiều IP, các địa chỉ có thể được dùng trong discovery.

Trong môi trường container/orchestrator, cần bảo đảm:

- DNS trả về địa chỉ transport có thể truy cập.
- Container có route tới publish address của peer.
- Publish address không phải localhost hoặc địa chỉ private không thể route từ node khác.
- Firewall/security group cho phép transport communication giữa các node.
- TLS certificate/SAN phù hợp với hostname/IP được sử dụng.

Không dùng HTTP URL hoặc path trong seed host. Seed host là host hoặc host:port.

## 5. cluster.initial_master_nodes

### 5.1. Mục đích

cluster.initial_master_nodes xác định initial set of master-eligible nodes có phiếu trong lần master election đầu tiên của cluster mới.

Ví dụ cluster có ba dedicated master nodes:

~~~yaml
cluster.initial_master_nodes:
  - es-master-a
  - es-master-b
  - es-master-c
~~~

Đây là danh sách node names, không phải danh sách seed host addresses. Elasticsearch dùng danh sách này để tạo bootstrap voting configuration cho cluster mới.

Setting này chỉ cần cho lần bootstrap đầu tiên. Khi cluster đã hình thành, các node lưu metadata/cluster state trên data paths và các node mới có thể lấy thông tin từ elected master.

### 5.2. Tên node phải khớp chính xác

Giả sử cấu hình node:

~~~yaml
node.name: es-master-a.internal.example
~~~

Thì initial master list phải dùng chính xác:

~~~yaml
cluster.initial_master_nodes:
  - es-master-a.internal.example
  - es-master-b.internal.example
  - es-master-c.internal.example
~~~

Nếu node.name là bare hostname:

~~~yaml
node.name: es-master-a
~~~

Thì list phải dùng es-master-a, không tự thêm suffix DNS.

Không trộn:

- es-master-a
- es-master-a.internal.example

Hai chuỗi này không giống nhau đối với bootstrap configuration.

Nếu node.name không được cấu hình, nó mặc định theo hostname của máy. Vì vậy, hãy đọc node.name thực tế trên từng host trước khi viết initial master list.

### 5.3. Danh sách phải giống nhau trên các node được cấu hình

Nếu cấu hình cluster.initial_master_nodes trên nhiều master-eligible nodes, mọi node đó phải có cùng một danh sách.

Đúng:

~~~yaml
cluster.initial_master_nodes:
  - es-master-a
  - es-master-b
  - es-master-c
~~~

Cả es-master-a, es-master-b và es-master-c dùng đúng danh sách trên.

Sai:

~~~yaml
# es-master-a
cluster.initial_master_nodes:
  - es-master-a
  - es-master-b
~~~

~~~yaml
# es-master-b
cluster.initial_master_nodes:
  - es-master-b
  - es-master-c
~~~

Các danh sách không thống nhất có thể khiến nhiều cluster độc lập được bootstrap. Một khi hai cluster đã hình thành, Elasticsearch không có thao tác merge chúng thành một cluster an toàn.

### 5.4. Không cấu hình trên master-ineligible nodes

Data-only hoặc ingest-only nodes không được cấu hình cluster.initial_master_nodes.

Ví dụ data node:

~~~yaml
node.name: es-data-a
node.roles: [ data_hot, data_content ]
cluster.name: search-prod
discovery.seed_hosts:
  - 10.10.0.11:9300
  - 10.10.0.12:9300
  - 10.10.0.13:9300
~~~

Node này tìm các master-eligible peers bằng seed hosts và join cluster đã bootstrap. Không thêm cluster.initial_master_nodes vào data node.

### 5.5. Không để setting tồn tại sau bootstrap

Ngay sau khi cluster đã hình thành thành công lần đầu:

1. Xác nhận cluster có elected master và cluster UUID.
2. Xác nhận các master-eligible nodes đã join cùng cluster.
3. Xóa cluster.initial_master_nodes khỏi elasticsearch.yml của tất cả node.
4. Giữ discovery.seed_hosts hoặc seed provider phù hợp cho lần khởi động sau.
5. Không đặt cluster.initial_master_nodes trở lại cho cluster này.

Đây là quy tắc bắt buộc. Nếu giữ setting này, một lần misconfiguration hoặc mất data path trong tương lai có thể khiến node bootstrap một cluster mới bên cạnh cluster cũ. Hậu quả có thể không khôi phục được nếu không mất dữ liệu.

### 5.6. Không dùng khi join hoặc restart

Không cấu hình cluster.initial_master_nodes trong các trường hợp:

- Node mới gia nhập cluster đã tồn tại.
- Một node của cluster đang restart.
- Rolling restart.
- Full-cluster restart.
- Nâng cấp cluster đã có cluster metadata.

Các node đã từng join cluster lưu thông tin cần thiết trong data path. Khi khởi động lại, chúng dùng metadata đã lưu và discovery settings để tìm cluster hiện tại.

## 6. Bootstrap cluster mới với ba master-eligible nodes

### 6.1. Topology ví dụ

Giả sử tạo cluster search-prod gồm:

| Node | IP | node.name | Roles |
|---|---|---|---|
| Master A | 10.10.0.11 | es-master-a | master |
| Master B | 10.10.0.12 | es-master-b | master |
| Master C | 10.10.0.13 | es-master-c | master |
| Data A | 10.10.0.21 | es-data-a | data_hot, data_content |
| Data B | 10.10.0.22 | es-data-b | data_hot, data_content |

Cả ba master nodes cùng dùng cluster.name và cùng seed list. Initial master list cũng giống nhau trên cả ba.

### 6.2. Cấu hình es-master-a

~~~yaml
cluster.name: search-prod
node.name: es-master-a
node.roles: [ master ]

network.host: 10.10.0.11
transport.port: 9300
http.port: 9200

discovery.seed_hosts:
  - 10.10.0.11:9300
  - 10.10.0.12:9300
  - 10.10.0.13:9300

cluster.initial_master_nodes:
  - es-master-a
  - es-master-b
  - es-master-c
~~~

### 6.3. Cấu hình es-master-b

~~~yaml
cluster.name: search-prod
node.name: es-master-b
node.roles: [ master ]

network.host: 10.10.0.12
transport.port: 9300
http.port: 9200

discovery.seed_hosts:
  - 10.10.0.11:9300
  - 10.10.0.12:9300
  - 10.10.0.13:9300

cluster.initial_master_nodes:
  - es-master-a
  - es-master-b
  - es-master-c
~~~

### 6.4. Cấu hình es-master-c

~~~yaml
cluster.name: search-prod
node.name: es-master-c
node.roles: [ master ]

network.host: 10.10.0.13
transport.port: 9300
http.port: 9200

discovery.seed_hosts:
  - 10.10.0.11:9300
  - 10.10.0.12:9300
  - 10.10.0.13:9300

cluster.initial_master_nodes:
  - es-master-a
  - es-master-b
  - es-master-c
~~~

### 6.5. Cấu hình data node

~~~yaml
cluster.name: search-prod
node.name: es-data-a
node.roles: [ data_hot, data_content ]

network.host: 10.10.0.21
transport.port: 9300
http.port: 9200

discovery.seed_hosts:
  - 10.10.0.11:9300
  - 10.10.0.12:9300
  - 10.10.0.13:9300
~~~

Data node không có cluster.initial_master_nodes. Nó chỉ cần tìm được master-eligible nodes để join cluster.

### 6.6. Khởi động và bootstrap

Trước khi start, xác nhận:

- Ba master nodes có cùng cluster.name.
- Mỗi node có node.name duy nhất.
- Initial master list giống nhau trên cả ba.
- Mọi entry khớp chính xác node.name.
- Seed hosts trỏ tới transport endpoints có thể truy cập.
- Port transport được mở giữa các nodes.
- TLS transport configuration phù hợp nếu security đang bật.
- Data paths của các node là data paths mới, chưa thuộc cluster khác.

Khởi động các master-eligible nodes. Khi đủ quorum của initial bootstrap configuration, một node sẽ được bầu làm master và cluster được hình thành. Sau đó start data nodes để chúng join cluster.

### 6.7. Sau khi cluster hình thành

Kiểm tra elected master và cluster health. Sau đó xóa cluster.initial_master_nodes khỏi cấu hình của cả ba master nodes. Data node vốn không có setting này.

Giữ discovery.seed_hosts trên tất cả nodes để lần restart hoặc discovery tiếp theo có thể tìm master-eligible nodes.

Không cần giữ initial master list như một danh sách thành viên thường trực. Membership và voting configuration sau bootstrap do cluster quản lý.

## 7. Bootstrap một node trước rồi mở rộng

### 7.1. Cách đơn giản

Có thể bootstrap một master-eligible node thành cluster một node trước, sau đó cho các master-eligible nodes khác join.

Ví dụ node đầu tiên:

~~~yaml
cluster.name: search-lab
node.name: es-master-a
node.roles: [ master ]

network.host: 10.20.0.11
transport.port: 9300

discovery.seed_hosts:
  - 10.20.0.11:9300

cluster.initial_master_nodes:
  - es-master-a
~~~

Không cấu hình cluster.initial_master_nodes trên các node sẽ join sau.

Cách này đơn giản để bắt đầu nhưng cluster chưa có fault tolerance cho master election cho tới khi các master-eligible nodes khác join và voting configuration được cập nhật.

### 7.2. Thêm master node thứ hai và thứ ba

Node mới có cấu hình:

~~~yaml
cluster.name: search-lab
node.name: es-master-b
node.roles: [ master ]

network.host: 10.20.0.12
transport.port: 9300

discovery.seed_hosts:
  - 10.20.0.11:9300
  - 10.20.0.12:9300
  - 10.20.0.13:9300
~~~

Không thêm cluster.initial_master_nodes. Node master-b tìm master-a qua seed hosts và join cluster đã tồn tại.

Khi thêm master-c, làm tương tự. Chờ elected master cập nhật voting configuration trước khi thực hiện thay đổi topology tiếp theo.

### 7.3. Khi nào chọn cách này?

Cách một node bootstrap trước phù hợp:

- Lab hoặc development.
- Môi trường cần cài node theo từng bước.
- Cluster mới được provision theo quy trình enrollment.
- Trường hợp chấp nhận khoảng thời gian đầu chưa có HA.

Với production, hãy thiết kế fault-tolerant bootstrap ngay từ đầu nếu có thể, và bảo đảm các initial master nodes được cấu hình đồng nhất.

## 8. Thêm node vào cluster đã tồn tại

### 8.1. Cấu hình node mới

Node mới cần:

- cluster.name khớp cluster hiện tại.
- node.name duy nhất.
- node.roles phù hợp.
- discovery.seed_hosts trỏ tới master-eligible nodes hiện tại.
- Transport network/TLS có thể giao tiếp.
- Data path chưa chứa metadata của một cluster khác.

Ví dụ:

~~~yaml
cluster.name: search-prod
node.name: es-data-c
node.roles: [ data_hot, data_content ]

network.host: 10.10.0.23
transport.port: 9300

discovery.seed_hosts:
  - 10.10.0.11:9300
  - 10.10.0.12:9300
  - 10.10.0.13:9300
~~~

Không đặt cluster.initial_master_nodes. Node joiner nhận cluster state từ elected master sau khi được chấp nhận.

### 8.2. Seed list nên chứa các master-eligible nodes

Node mới nên có khả năng tiếp cận nhiều seed addresses, tránh phụ thuộc duy nhất một host. Nếu một seed unavailable, các địa chỉ còn lại vẫn giúp discovery tiếp tục.

Seed list không nhất thiết chứa mọi node data/ingest. Điều quan trọng là có thể tìm tới các master-eligible peers.

### 8.3. Xác minh node đã join

Dùng:

~~~http
GET _cat/nodes?v&h=name,ip,node.role,master
~~~

Kiểm tra node mới xuất hiện, roles đúng và cột master xác định elected master.

Kiểm tra cluster health:

~~~http
GET _cluster/health
~~~

Kiểm tra node và cluster metadata:

~~~http
GET /
~~~

Không chỉ kiểm tra HTTP response của node mới. Một node có thể phục vụ HTTP local nhưng vẫn chưa join cluster.

## 9. cluster.name, cluster UUID và data path

### 9.1. cluster.name

cluster.name định danh logic cluster. Các node chỉ hình thành cùng cluster khi cluster.name khớp.

Ví dụ:

~~~yaml
cluster.name: search-prod
~~~

Dùng tên riêng cho dev, staging và production để tránh kết nối nhầm.

cluster.name không phải cluster UUID. Hai cluster độc lập có thể cùng cluster.name nhưng vẫn có cluster UUID khác nhau.

### 9.2. Cluster UUID

Cluster UUID được tạo khi cluster bootstrap thành công. GET / trả cluster_name và cluster_uuid.

Ví dụ response rút gọn:

~~~json
{
  "name": "es-master-a",
  "cluster_name": "search-prod",
  "cluster_uuid": "a1b2c3d4e5f6-example",
  "version": {
    "number": "9.x"
  }
}
~~~

Giá trị UUID trên chỉ minh họa. Hãy kiểm tra UUID trên các node để xác nhận chúng thuộc cùng cluster.

Nếu hai nhóm node đã bootstrap riêng, chúng sẽ có UUID khác nhau. Đổi cluster.name hoặc discovery.seed_hosts không làm hai cluster tự hợp nhất.

### 9.3. Data path lưu cluster metadata

Elasticsearch lưu metadata cần thiết để node nhận biết cluster đã tham gia trong data path. Vì vậy:

- Node restart với data path hiện có sẽ tìm lại cluster trước đó.
- Node đã thuộc cluster khác không thể đơn giản đổi seed list để gia nhập cluster mới.
- Xóa data path là hành động phá hủy metadata và dữ liệu shard cục bộ.
- Không xóa data path để thử sửa discovery nếu chưa xác định cluster state và snapshot.

Nếu vô tình bootstrap một cluster riêng thay vì join cluster dự kiến, việc khắc phục có thể yêu cầu dừng node, làm sạch data path và bootstrap/join lại đúng cách. Thao tác này có thể làm mất dữ liệu cục bộ; chỉ thực hiện khi xác nhận đó là node mới/cluster thử nghiệm hoặc đã có phương án restore snapshot và được người quản trị phê duyệt.

## 10. Quorum và voting configuration

### 10.1. Quorum là gì?

Elasticsearch yêu cầu đa số node trong voting configuration đồng ý để bầu master hoặc commit cluster state. Với N node, quorum là số phiếu lớn hơn một nửa:

\[
quorum = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Ví dụ:

| Voting nodes | Quorum | Node có thể unavailable |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

Số liệu giả định voting configuration gồm đúng số node trong bảng và không có trạng thái chuyển tiếp.

### 10.2. Ngăn split brain

Quorum ngăn hai nhóm node bị network partition tự đưa ra các quyết định cluster state trái ngược. Một nhóm chỉ có thể tiếp tục nếu có majority trong voting configuration.

Không cấu hình thủ công một "minimum master nodes" setting cũ. Cơ chế quorum/voting configuration hiện đại do Elasticsearch quản lý; cấu hình cũ từ các phiên bản trước không phải cách sửa discovery.

### 10.3. Voting configuration thay đổi theo membership

Sau khi master-eligible node join hoặc leave, elected master có thể cập nhật voting configuration. Quá trình này cần thời gian.

Khi loại bỏ nhiều master-eligible nodes, phải theo đúng hướng dẫn remove nodes và chờ voting configuration ổn định trước khi dừng node tiếp theo. Không dừng một nửa hoặc nhiều hơn số voting nodes đồng thời.

### 10.4. Initial voting configuration khác voting configuration đang chạy

cluster.initial_master_nodes chỉ định bootstrap configuration cho lần election đầu tiên. Sau khi cluster hoạt động, Elasticsearch quản lý voting configuration. Không dùng lại initial setting để thay đổi membership hoặc khôi phục quorum.

## 11. Single-node discovery và auto-bootstrap

### 11.1. Development mode

Khi không cấu hình discovery settings và node ở development mode, Elasticsearch có thể tự bootstrap thành cluster một node lần đầu.

Cơ chế auto-bootstrap tiện cho việc chạy local nhưng không nên dựa vào nó cho multi-node production cluster. Nếu cấu hình seed hosts hoặc initial master nodes, auto-bootstrap mặc định không diễn ra.

### 11.2. discovery.type: single-node

Có thể ép một node tạo cluster một node:

~~~yaml
discovery.type: single-node
~~~

Trong chế độ này, node tự bầu mình làm master và không join cluster với node khác.

Chỉ dùng cho lab, local development hoặc trường hợp single-node được chủ đích thiết kế. Không dùng setting này trên một node dự định tham gia multi-node cluster.

### 11.3. Single-node production

Một node duy nhất có thể bind transport vào interface ngoài loopback nhưng vẫn dùng single-node discovery. Cần hiểu bootstrap checks và các yêu cầu production khác; single-node discovery không tạo HA. Nếu node hỏng, cluster không có master node thay thế.

## 12. Network và transport requirements

### 12.1. Transport connectivity

Các node trong cùng cluster phải giao tiếp qua transport layer. Với cấu hình mặc định, transport port thường là 9300.

Kiểm tra:

- Firewall cho phép TCP transport giữa các node.
- Security group/network policy không chặn kết nối.
- Hostname/DNS resolve đúng.
- transport.publish_address có thể truy cập từ các peer.
- Không bind transport vào loopback trong multi-node cluster.
- TLS certificate chain và SAN phù hợp.
- Các node cùng cluster.name.

### 12.2. HTTP connectivity không đủ

Có thể gọi:

~~~http
GET http://10.10.0.21:9200/
~~~

và nhận được response, nhưng điều đó chỉ chứng minh HTTP endpoint hoạt động. Node vẫn có thể không join cluster nếu transport port không reachable.

### 12.3. Publish address sai

Trong môi trường nhiều NIC, NAT, container hoặc Kubernetes, node có thể bind đúng interface nhưng quảng bá publish address sai. Peer tìm được seed node nhưng sau đó không kết nối được publish address.

Kiểm tra node info:

~~~http
GET _nodes/transport
~~~

Xác minh publish/bound addresses trên từng node. Cấu hình network.host, transport.bind_host hoặc transport.publish_host chỉ khi cần thiết và theo topology thật.

### 12.4. Transport TLS

Trong cluster có security enabled, transport TLS bảo vệ giao tiếp node-to-node và xác thực node. Các node phải có cấu hình certificate/trust phù hợp.

Không tắt TLS để né lỗi handshake trong production. Hãy kiểm tra certificate expiry, CA trust, SAN/hostname, node certificates và cấu hình transport SSL trên toàn bộ nodes.

## 13. First startup, restart và full-cluster restart

### 13.1. So sánh các tình huống

| Tình huống | cluster.initial_master_nodes | discovery.seed_hosts |
|---|---|---|
| Bootstrap cluster mới lần đầu | Có trên các initial master-eligible nodes theo bootstrap plan | Có để tìm peers trong multi-node setup |
| Node mới join cluster đang chạy | Không | Có |
| Một node restart | Không | Có |
| Rolling restart | Không | Có |
| Full-cluster restart | Không | Có |
| Tạo cluster mới hoàn toàn sau khi bỏ cluster cũ | Chỉ dùng cho bootstrap mới sau khi có kế hoạch data path/snapshot rõ ràng | Có nếu multi-node |

### 13.2. Restart một node

Node đã join cluster có cluster metadata trên data path. Khi restart:

1. Node đọc data path hiện có.
2. Node dùng discovery seed hosts/known peers để tìm cluster.
3. Node kết nối elected master hoặc master-eligible peers.
4. Node nhận cluster state và gia nhập lại.

Không thêm cluster.initial_master_nodes để "giúp" node restart. Làm vậy có thể tạo nguy cơ bootstrap cluster mới.

### 13.3. Rolling restart

Trong rolling restart:

- Dừng một node theo thứ tự đã lập.
- Giữ đủ quorum master-eligible nodes.
- Chờ node quay lại và cluster ổn định.
- Chỉ tiếp tục node kế tiếp sau khi shard/node health phù hợp.
- Không thay initial master list.
- Không xóa data path.

Với ba voting nodes, chỉ dừng một node tại một thời điểm để giữ quorum hai node.

### 13.4. Full-cluster restart

Khi toàn bộ node được dừng rồi khởi động lại, Elasticsearch có thể phục hồi cluster từ data paths đã lưu. Không dùng cluster.initial_master_nodes cho full-cluster restart.

Nếu cluster không thể phục hồi, điều tra data paths, node discovery, quorum và logs. Không bootstrap cluster mới lên trên data path hiện có hoặc xóa metadata chỉ vì cluster khởi động chậm.

## 14. Enrollment và nền tảng triển khai

### 14.1. Enrollment workflow

Các phiên bản Elasticsearch hiện đại có thể hỗ trợ enrollment tokens và công cụ reconfigure node trong quá trình cài đặt self-managed. Workflow này có thể tự cấu hình discovery seed hosts và bảo mật cho node mới.

Khi dùng enrollment:

- Theo đúng hướng dẫn cài đặt tương ứng phiên bản.
- Không trộn cấu hình thủ công trái với enrollment flow.
- Sau khi thêm node, kiểm tra seed hosts trên toàn cluster.
- Consolidate config để các node restart và rejoin được.
- Xóa cluster.initial_master_nodes khỏi config sau bootstrap nếu còn tồn tại.

### 14.2. ECK, ECE và Elastic Cloud

Các nền tảng orchestration có thể tự quản lý discovery settings và node lifecycle. Không áp dụng trực tiếp cấu hình self-managed vào resource manifest nếu platform có controller quản lý.

Các nguyên tắc nền tảng vẫn đúng: bootstrap chỉ xảy ra một lần, cluster cần quorum và node joiner phải tìm được master. Nhưng thao tác cấu hình nên thực hiện qua cơ chế chính thức của platform.

## 15. Kiểm tra cluster sau bootstrap

### 15.1. Kiểm tra cluster identity

~~~http
GET /
~~~

Xác nhận:

- cluster_name đúng.
- cluster_uuid có giá trị.
- version phù hợp.
- Node đang trả lời đúng cluster.

Gọi trên các node và so sánh cluster_uuid. Các node thuộc cùng cluster phải báo cùng UUID.

### 15.2. Kiểm tra elected master

~~~http
GET _cat/master?v
~~~

API trả node hiện là elected master. Nếu không có master, kiểm tra logs và health API thay vì tiếp tục thay đổi mapping/index.

### 15.3. Kiểm tra node membership

~~~http
GET _cat/nodes?v&h=name,ip,node.role,master
~~~

Kiểm tra các node dự kiến đã join và roles đúng.

### 15.4. Kiểm tra cluster health

~~~http
GET _cluster/health?pretty
~~~

Các trạng thái:

- green: primary và replica shards đã allocated.
- yellow: primary shards đã allocated nhưng còn replica chưa allocated.
- red: ít nhất một primary shard chưa allocated.

Cluster health không thay thế kiểm tra master election. Một node local trả HTTP nhưng chưa join cluster không được xem là cluster đã hình thành.

### 15.5. Kiểm tra cluster settings và node info

~~~http
GET _cluster/settings?include_defaults=true
~~~

~~~http
GET _nodes?filter_path=nodes.*.name,nodes.*.roles,nodes.*.transport
~~~

Kiểm tra discovery/network config ở file node configuration hoặc deployment configuration; không phải mọi static setting đều có thể đọc lại qua cluster settings API.

## 16. Troubleshooting discovery và master election

### 16.1. master_not_discovered_exception

Khi không có elected master, REST API có thể trả HTTP 503 với master_not_discovered_exception.

Log thường có thông báo từ ClusterFormationFailureHelper, ví dụ:

~~~text
master not discovered or elected yet
~~~

Các nguyên nhân phổ biến:

- Không đủ master-eligible nodes để tạo quorum.
- cluster.initial_master_nodes sai hoặc không thống nhất.
- Node names không khớp.
- discovery.seed_hosts trỏ sai host/port.
- Transport port bị firewall chặn.
- Publish address không thể truy cập.
- cluster.name không giống nhau.
- TLS handshake hoặc certificate không hợp lệ.
- Node bị pause lâu do GC/VM/resource pressure.

### 16.2. Node name mismatch

Ví dụ log thể hiện expected node names là:

~~~text
[es-master-a, es-master-b, es-master-c]
~~~

Nhưng node được phát hiện có tên:

~~~text
es-master-a.internal.example
~~~

Nếu node.name dùng FQDN thì initial master list cũng phải dùng FQDN. Kiểm tra cấu hình thực tế và sửa đồng nhất trước khi khởi động lại bootstrap cluster mới.

### 16.3. Không đủ quorum

Nếu cluster có voting configuration ba nodes thì cần hai node để tiếp tục. Nếu chỉ còn một node, cluster không thể tự bầu master mới.

Không cố sửa bằng cách đặt cluster.initial_master_nodes thành một node còn sống. Đây không phải cách khôi phục quorum và có thể tạo cluster mới với UUID khác.

Hãy tìm và khôi phục các master-eligible nodes cũ để khôi phục quorum. Nếu không thể khôi phục quorum, cần quy trình disaster recovery dựa trên snapshot và hướng dẫn Elastic Support; không tự ý tạo cluster mới trên dữ liệu cũ.

### 16.4. Seed host không reachable

Kiểm tra:

- DNS resolve trên từng node.
- TCP connectivity tới transport port.
- Security group/firewall.
- Transport publish address.
- Routing giữa các subnet.
- IPv6 bracket syntax.
- Transport TLS handshake.

Một seed host unreachable không nhất thiết làm cluster hỏng nếu còn seed addresses khác. Nhưng nếu mọi seed host đều unreachable, node không thể khám phá cluster.

### 16.5. Master elected nhưng node không join

Nếu elected master ổn định nhưng một node không join:

- Kiểm tra logs của node bị ảnh hưởng.
- Kiểm tra logs master.
- Kiểm tra node role.
- Kiểm tra cluster.name.
- Kiểm tra transport TLS và publish address.
- Kiểm tra node có data path của cluster khác hay không.
- Dùng Health API để xem node đang thiếu điều kiện nào.

### 16.6. Master election liên tục

Nếu logs liên tục có elected-as-master rồi master node changed, master có thể không ổn định.

Kiểm tra:

- GC pauses.
- CPU saturation.
- Network latency/loss.
- VM pauses và clock discontinuity.
- Disk I/O stalls.
- Transport timeout.
- Resource pressure trên master-eligible nodes.

Thu thập logs từ tất cả master-eligible nodes trong ít nhất vài phút, không chỉ đọc một node. Tránh thay đổi các expert discovery/election timeout settings trước khi có bằng chứng.

## 17. REST lab: bootstrap cluster ba node

Lab dưới đây mô phỏng cấu hình ba master-eligible nodes. Các địa chỉ IP là ví dụ; thay bằng địa chỉ transport có thể truy cập trong môi trường thử nghiệm. Đây là hướng dẫn cấu hình, không tự khởi chạy cluster.

### 17.1. Bảng node

| Node | IP ví dụ | Name | Role |
|---|---|---|---|
| Master A | 192.168.50.11 | lab-master-a | master |
| Master B | 192.168.50.12 | lab-master-b | master |
| Master C | 192.168.50.13 | lab-master-c | master |
| Data A | 192.168.50.21 | lab-data-a | data_hot, data_content |

### 17.2. Cấu hình chung cho ba master nodes

Trên lab-master-a:

~~~yaml
cluster.name: lab-search
node.name: lab-master-a
node.roles: [ master ]
network.host: 192.168.50.11
transport.port: 9300
http.port: 9200
discovery.seed_hosts:
  - 192.168.50.11:9300
  - 192.168.50.12:9300
  - 192.168.50.13:9300
cluster.initial_master_nodes:
  - lab-master-a
  - lab-master-b
  - lab-master-c
~~~

Trên lab-master-b, thay node.name thành lab-master-b và network.host thành 192.168.50.12. Giữ nguyên seed list và initial master list.

Trên lab-master-c, thay node.name thành lab-master-c và network.host thành 192.168.50.13. Giữ nguyên seed list và initial master list.

Trong production có security, bổ sung TLS transport settings và certificate đúng hướng dẫn triển khai. Không copy cấu hình lab không TLS vào production.

### 17.3. Cấu hình data node

~~~yaml
cluster.name: lab-search
node.name: lab-data-a
node.roles: [ data_hot, data_content ]
network.host: 192.168.50.21
transport.port: 9300
http.port: 9200
discovery.seed_hosts:
  - 192.168.50.11:9300
  - 192.168.50.12:9300
  - 192.168.50.13:9300
~~~

Data node không có cluster.initial_master_nodes.

### 17.4. Xác minh sau khi start

Từ một node đã join:

~~~http
GET /
~~~

~~~http
GET _cat/nodes?v&h=name,ip,node.role,master
~~~

~~~http
GET _cat/master?v
~~~

~~~http
GET _cluster/health?pretty
~~~

Kiểm tra đủ ba master-eligible nodes và data node. Cluster UUID phải giống nhau khi gọi GET / trên từng node.

### 17.5. Gỡ initial bootstrap setting

Sau khi cluster hình thành:

1. Mở cấu hình từng master node.
2. Xóa cluster.initial_master_nodes.
3. Giữ discovery.seed_hosts.
4. Xác nhận không có node nào còn cấu hình initial setting.
5. Lưu cấu hình để lần restart sau không bootstrap lại.

Không cần restart cluster chỉ để xóa dòng config; điều quan trọng là setting không còn được nạp trong lần khởi động tiếp theo.

### 17.6. Thử thêm node mới

Cấu hình lab-data-b:

~~~yaml
cluster.name: lab-search
node.name: lab-data-b
node.roles: [ data_hot, data_content ]
network.host: 192.168.50.22
transport.port: 9300
discovery.seed_hosts:
  - 192.168.50.11:9300
  - 192.168.50.12:9300
  - 192.168.50.13:9300
~~~

Khởi động node mới và kiểm tra _cat/nodes. Không thêm cluster.initial_master_nodes.

### 17.7. Thử restart

Restart một data node hoặc master node theo quy trình bảo trì. Giữ data path hiện có, không thêm initial master list. Kiểm tra node quay lại cùng cluster UUID và elected master vẫn ổn định.

Không thử xóa data path trên cluster có dữ liệu thật để mô phỏng bootstrap lại.

## 18. Tích hợp Java và vận hành tự động

### 18.1. Discovery không được điều khiển bằng REST client

Java API Client giao tiếp với Elasticsearch qua HTTP API. Discovery và cluster formation là chức năng node-level, được cấu hình trong elasticsearch.yml, environment variables hoặc deployment platform.

Ứng dụng Java không nên cố tạo cluster bằng cách gọi một REST API thay cho bootstrap configuration.

### 18.2. Health check từ Java

Ứng dụng có thể dùng Java API Client để kiểm tra cluster health sau khi node đã chạy:

~~~java
ClusterHealthResponse health = client.cluster().health();

String clusterName = health.clusterName();
String status = health.status().jsonValue();
int numberOfNodes = health.numberOfNodes();
~~~

Cú pháp có thể thay đổi theo version Java API Client. Health check này không thay thế việc kiểm tra cluster UUID, node roles và discovery logs khi bootstrap.

### 18.3. Readiness và liveness

Trong container orchestration:

- Liveness kiểm tra process còn hoạt động.
- Readiness kiểm tra node có đủ điều kiện nhận traffic theo chính sách ứng dụng.
- Cluster health kiểm tra trạng thái shard/cluster.
- Master election/discovery cần theo dõi riêng qua API/logs.

Không restart container liên tục chỉ vì cluster chưa có quorum trong vài giây đầu. Restart loop có thể làm quá trình bootstrap khó ổn định hơn.

### 18.4. Infrastructure as Code

Đưa các cấu hình sau vào version control hoặc deployment templates:

- cluster.name.
- node.name.
- node.roles.
- discovery.seed_hosts.
- cluster.initial_master_nodes chỉ trong cấu hình bootstrap ban đầu.
- transport/network settings.
- TLS certificates và trust configuration.
- Data path/storage mapping.

Sau khi bootstrap, release config mới phải loại bỏ cluster.initial_master_nodes. Thêm node sau đó chỉ dùng discovery.seed_hosts và quy trình join hiện có.

### 18.5. Kiểm soát thay đổi

Thay đổi discovery hoặc master roles là thay đổi hạ tầng quan trọng. Trước khi deploy:

1. Xác nhận cluster UUID và cluster name.
2. Xác nhận voting configuration hiện tại.
3. Xác nhận số master-eligible nodes đang healthy.
4. Xác nhận node nào được thêm/bỏ.
5. Kiểm tra transport connectivity/TLS.
6. Lập kế hoạch restart theo quorum.
7. Có snapshot/restore plan cho tình huống disaster recovery.
8. Theo dõi logs và cluster health sau từng thay đổi.

## 19. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| master_not_discovered_exception | Không có quorum hoặc discovery thất bại | Kiểm tra master nodes, logs và transport network |
| Node không tìm thấy seed | Seed host sai, DNS lỗi hoặc transport port đóng | Kiểm tra discovery.seed_hosts và port 9300 |
| Node tìm thấy peer nhưng không join | cluster.name, TLS hoặc data path không phù hợp | Kiểm tra cluster identity và transport handshake |
| Bootstrap không hoàn tất | Initial master list sai hoặc thiếu quorum | Kiểm tra danh sách và node names |
| Cluster tạo thành nhiều UUID | Các node bootstrap bằng danh sách khác nhau | Dừng thay đổi, xác định cluster đúng và khôi phục theo quy trình |
| FQDN/bare hostname mismatch | initial master list không khớp node.name | Dùng đúng chuỗi node.name |
| Data node tự tạo cluster riêng | Cấu hình nhầm initial master hoặc single-node discovery | Gỡ cấu hình sai và đánh giá data path trước khi join |
| Restart node không join | Data path, seed hosts hoặc transport network lỗi | Kiểm tra log và metadata đã lưu |
| Full restart không có master | Thiếu quorum hoặc mất data path/metadata | Khôi phục các node cũ; không bootstrap lại tùy tiện |
| HTTP hoạt động nhưng cluster không join | Transport port không reachable | Kiểm tra TCP 9300 và publish address |
| Master election liên tục | Network, GC, CPU hoặc VM pause | Phân tích logs nhiều node và resource metrics |
| TLS handshake failure | CA, certificate, SAN hoặc expiry sai | Kiểm tra transport TLS trên tất cả node |
| Node join rồi leave | Node bị đánh giá unhealthy hoặc resource issue | Đọc logs master và node bị ảnh hưởng |
| Quorum mất sau maintenance | Dừng quá nhiều voting nodes | Khôi phục đủ majority trước khi thay đổi tiếp |
| Single-node discovery ngăn node khác join | discovery.type đặt single-node | Chỉ dùng cho cluster một node có chủ đích |

### 19.1. Quy trình chẩn đoán

1. Gọi GET / trên từng node và so sánh cluster_uuid.
2. Kiểm tra cluster.name và node.name.
3. Kiểm tra node.roles để xác định master-eligible nodes.
4. Kiểm tra cluster.initial_master_nodes chỉ trong giai đoạn bootstrap mới.
5. Kiểm tra discovery.seed_hosts và DNS.
6. Kiểm tra transport port và publish address.
7. Kiểm tra TLS transport handshake.
8. Kiểm tra elected master và quorum.
9. Thu thập logs từ tất cả master-eligible nodes trong ít nhất năm phút.
10. Kiểm tra CPU, GC pauses, network và VM pauses.
11. Không xóa data path khi chưa có kế hoạch recovery.
12. Nếu cluster UUID đã khác nhau, dừng và xác định nguồn dữ liệu chuẩn trước khi xử lý.

## 20. Checklist bootstrap và discovery

- [ ] Đã xác định đây là cluster mới hay node join cluster có sẵn.
- [ ] cluster.name giống nhau trên mọi node.
- [ ] node.name duy nhất và được ghi nhận.
- [ ] node.roles phù hợp với topology.
- [ ] Đã xác định đúng master-eligible nodes.
- [ ] discovery.seed_hosts trỏ tới transport endpoints reachable.
- [ ] Transport port được mở giữa các node.
- [ ] Publish address có thể truy cập từ peer.
- [ ] TLS transport hợp lệ nếu security được bật.
- [ ] cluster.initial_master_nodes chỉ xuất hiện trong cấu hình bootstrap mới.
- [ ] Initial master list dùng node names chính xác.
- [ ] Danh sách initial master giống nhau trên các master nodes được cấu hình.
- [ ] Không cấu hình initial master setting trên master-ineligible nodes.
- [ ] Đã có đủ quorum cho initial bootstrap.
- [ ] Đã xác nhận elected master và cluster UUID.
- [ ] Đã xóa cluster.initial_master_nodes sau khi cluster hình thành.
- [ ] Node joiner không có initial master setting.
- [ ] Restart/full restart không thêm lại initial master setting.
- [ ] Voting configuration được theo dõi khi thay đổi master nodes.
- [ ] Có kế hoạch backup/restore trước thao tác phá hủy data path.
- [ ] Có logs và monitoring để xử lý discovery failures.

## 21. Bài tập tự kiểm tra

1. Discovery khác master election như thế nào?
2. Node cần transport communication để join cluster vì sao?
3. discovery.seed_hosts chứa loại thông tin nào?
4. cluster.initial_master_nodes chứa node name hay IP address?
5. Vì sao hai setting này không thay thế nhau?
6. Vì sao initial master node names phải khớp chính xác node.name?
7. Vì sao danh sách initial master phải giống nhau trên các master nodes?
8. Điều gì có thể xảy ra nếu mỗi node bootstrap một danh sách khác nhau?
9. Vì sao không đặt cluster.initial_master_nodes trên data-only node?
10. Khi nào phải xóa cluster.initial_master_nodes?
11. Vì sao không đặt setting này khi restart một node?
12. Vì sao không đặt setting này khi full-cluster restart?
13. discovery.type: single-node ảnh hưởng node join như thế nào?
14. Cluster UUID khác cluster.name ở điểm nào?
15. Vì sao Elasticsearch không merge hai cluster UUID khác nhau?
16. Quorum của ba voting nodes là bao nhiêu?
17. Cluster có hai master-eligible nodes chịu được mất một node không?
18. HTTP 9200 hoạt động nhưng node không join, cần kiểm tra gì?
19. Seed host không reachable có luôn làm cluster thất bại không?
20. Làm sao xác nhận elected master và cluster membership?
21. Thiết kế bootstrap ba master nodes và một data node.
22. Thiết kế quy trình thêm node mới mà không bootstrap lại cluster.
23. Mô tả cách xử lý node accidental bootstrap thành cluster một node.
24. Vì sao không nên xóa data path để thử sửa lỗi discovery?
25. Lập kế hoạch rolling restart để giữ quorum.

## 22. Tài liệu tham khảo chính thức

- [Elasticsearch — Discovery and cluster formation](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation): tổng quan discovery, quorum, voting configuration và cluster-state publishing.
- [Elasticsearch — Bootstrapping a cluster](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/modules-discovery-bootstrap-cluster): cluster.initial_master_nodes, node name matching, bootstrap lần đầu và các tình huống không được dùng setting.
- [Elasticsearch — Discovery and cluster formation settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/discovery-cluster-formation-settings): discovery.seed_hosts, discovery.type và cluster.initial_master_nodes.
- [Elasticsearch — Discovery](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/discovery-hosts-providers): seed providers, peer probing và discovery process.
- [Elasticsearch — Quorum-based decision making](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/modules-discovery-quorums): majority, quorum, voting configuration và master election.
- [Elasticsearch — Troubleshoot discovery](https://www.elastic.co/docs/troubleshoot/elasticsearch/discovery-troubleshooting): master_not_discovered_exception, unstable master và node join failures.
- [Elasticsearch — Bootstrap checks](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/bootstrap-checks): production mode, network binding và discovery checks.
- [Elasticsearch — Important settings](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/important-settings-configuration): cấu hình quan trọng cho self-managed clusters.
- [Elasticsearch — Self-managed installation tutorial](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/tutorial-self-managed-install): thêm node, enrollment và consolidate discovery configuration.

**Ghi nhớ:** discovery.seed_hosts là địa chỉ để tìm peer; cluster.initial_master_nodes là danh sách node name cho initial bootstrap election. Tên phải khớp chính xác, danh sách bootstrap phải thống nhất và setting phải được xóa sau khi cluster hình thành. Node joiner và node restart chỉ dùng discovery configuration của cluster đã tồn tại. Khi troubleshooting, kiểm tra cluster UUID, quorum, transport connectivity, node names và logs từ tất cả master-eligible nodes trước khi nghĩ tới thao tác data path.

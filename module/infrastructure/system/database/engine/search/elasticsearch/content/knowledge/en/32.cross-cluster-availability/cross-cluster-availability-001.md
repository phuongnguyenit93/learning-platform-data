# Thiết kế replica theo vùng lỗi và tránh điểm lỗi đơn

Một Elasticsearch cluster chỉ thực sự sẵn sàng cao khi dữ liệu, khả năng điều phối cluster và đường truy cập của ứng dụng đều chịu được những sự cố đã dự kiến. Tạo thêm replica giúp bảo vệ shard khi một node hỏng, nhưng nếu primary và replica cùng nằm trong một rack hoặc một availability zone thì một sự cố hạ tầng có thể làm mất cả hai bản sao.

Bài này tập trung vào high availability cho Elasticsearch trong phạm vi module DATABASE_ENGINE_SEARCH_ELASTICSEARCH: xác định failure domain, phân phối primary/replica, cấu hình shard allocation awareness, bố trí master-eligible nodes, phân phối client traffic và kiểm thử khi mất node hoặc cả vùng. Phần cuối mở rộng sang snapshot và cross-cluster replication để xử lý sự cố ở cấp data center hoặc region.

## 1. Availability, redundancy và disaster recovery

Ba khái niệm này liên quan nhưng giải quyết các tình huống khác nhau:

| Khái niệm | Mục tiêu | Ví dụ |
|---|---|---|
| Redundancy | Có thành phần dự phòng để một bản sao thay thế bản bị lỗi | Một primary shard có một replica trên node khác |
| High availability (HA) | Duy trì khả năng phục vụ khi một hoặc nhiều thành phần gặp sự cố | Mất một node hoặc một availability zone nhưng cluster vẫn phục vụ |
| Disaster recovery (DR) | Khôi phục hoặc chuyển dịch vụ sang môi trường độc lập sau sự cố lớn | Mất toàn bộ data center hoặc region |

**Replica không phải bản backup.** Một thao tác xóa document hoặc cập nhật sai được sao chép sang các replica. Replica giúp chịu lỗi node và tăng khả năng phục vụ search; snapshot giúp khôi phục dữ liệu về một thời điểm trước đó. Khi cần chịu lỗi cả data center hoặc region, nên xem xét một cluster DR độc lập.

### Failure domain

Failure domain là phạm vi mà một sự cố hạ tầng có thể làm nhiều thành phần ngừng hoạt động cùng lúc.

| Cấp độ | Sự cố có thể xảy ra | Cách giảm rủi ro |
|---|---|---|
| Process | JVM crash, Elasticsearch process dừng | Restart có kiểm soát, node khác nhận shard |
| Host | Server, RAM, nguồn hoặc ổ đĩa hỏng | Đặt shard copies trên các host khác nhau |
| Rack | Switch, PDU hoặc uplink của rack hỏng | Phân bố node và shard qua các rack |
| Availability zone | Mất điện, mạng hoặc hạ tầng của một AZ | Đặt data và master-eligible nodes ở nhiều AZ |
| Data center/region | Sự cố diện rộng, mất kết nối liên vùng | Cluster DR riêng, snapshot hoặc CCR |

Các node nằm ở hai máy khác nhau nhưng dùng chung một switch, PDU hoặc storage array vẫn có thể thuộc cùng failure domain. Khi thiết kế, hãy phân loại theo hạ tầng thực tế chứ không chỉ theo tên node.

## 2. Primary shard và replica shard bảo vệ dữ liệu như thế nào?

Mỗi shard của một index có một primary và có thể có một hoặc nhiều replica. Elasticsearch phân phối các shard copies trên các node đủ điều kiện. Một shard copy không được đặt cùng node với một copy khác của chính shard đó, nhưng nếu không cấu hình awareness, primary và replica vẫn có thể nằm trên các node thuộc cùng rack hoặc zone.

Ví dụ index có một primary và một replica:

~~~text
Index: orders
Primary shard 0  -> node-a
Replica shard 0  -> node-b

Primary shard 1  -> node-c
Replica shard 1  -> node-d
~~~

Nếu node-a hỏng, replica của shard 0 có thể được promote thành primary khi cluster xác nhận bản sao còn lại hợp lệ. Ứng dụng tiếp tục đọc/ghi qua primary mới sau khi cluster hoàn tất chuyển trạng thái cần thiết.

Số replica được đặt ở cấp index:

~~~http
PUT /orders-000001/_settings
{
  "index": {
    "number_of_replicas": 1
  }
}
~~~

Để áp dụng mặc định cho các index được tạo sau này, khai báo trong index template:

~~~http
PUT /_index_template/orders-ha
{
  "index_patterns": ["orders-*"],
  "template": {
    "settings": {
      "number_of_replicas": 1
    }
  }
}
~~~

Kiểm tra cả index template lẫn setting thực tế của index. Một template khác có độ ưu tiên cao hơn có thể ghi đè số replica dự kiến.

### Chọn số replica theo số vùng lỗi

Số shard copies bằng:

~~~text
shard_copies = 1 + number_of_replicas
~~~

Với ba availability zone, có thể cân nhắc:

| Replica | Số copies | Cách phân bố minh họa | Ý nghĩa |
|---:|---:|---|---|
| 0 | 1 | AZ-A | Không có bản sao dự phòng; mất zone chứa shard có thể làm mất shard khả dụng |
| 1 | 2 | AZ-A và AZ-B | Có hai bản sao ở hai zone khác nhau; chịu được sự cố một trong hai zone chứa bản sao |
| 2 | 3 | AZ-A, AZ-B và AZ-C | Có một bản sao ở mỗi zone; còn hai bản sao nếu một zone mất |

Một replica thường là điểm khởi đầu hợp lý để chịu lỗi một node hoặc một zone. Hai replica trên ba zone tạo một bản sao ở mỗi zone, tăng khả năng phục vụ search và khả năng chịu lỗi nhưng cũng tăng dung lượng, network traffic và chi phí ghi. Số replica phù hợp phụ thuộc vào mức độ quan trọng của dữ liệu, yêu cầu RTO/RPO, tải search và ngân sách.

Khi có nhiều replica hơn số node hoặc số zone, Elasticsearch vẫn phải tuân thủ các ràng buộc phân bổ. Đừng tăng replica chỉ để làm health status xanh; hãy xác định rõ sự cố nào cần chịu được và tài nguyên nào sẽ còn lại sau sự cố đó.

## 3. Shard Allocation Awareness theo rack hoặc availability zone

Shard allocation awareness cho Elasticsearch biết node thuộc vị trí hạ tầng nào. Khi allocator chọn nơi đặt shard, nó dùng thuộc tính đó để phân phối primary và replica qua các vị trí khác nhau.

Với self-managed cluster, mỗi node cần có một node attribute. Ví dụ các data node ở ba AZ:

**AZ-A — elasticsearch.yml**

~~~yaml
node.name: es-data-a-01
node.attr.zone: az-a
node.roles: [ data ]
~~~

**AZ-B — elasticsearch.yml**

~~~yaml
node.name: es-data-b-01
node.attr.zone: az-b
node.roles: [ data ]
~~~

**AZ-C — elasticsearch.yml**

~~~yaml
node.name: es-data-c-01
node.attr.zone: az-c
node.roles: [ data ]
~~~

Thuộc tính zone phải phản ánh đúng failure domain của node. Nếu một node ở AZ-B nhưng gán nhầm thành az-a, Elasticsearch có thể đặt hai bản sao của cùng shard vào cùng AZ vật lý dù nhìn trên cấu hình chúng có vẻ khác nhau.

Sau khi các node có thuộc tính, bật awareness ở cấp cluster:

~~~http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone"
  }
}
~~~

Có thể dùng nhiều thuộc tính, ví dụ rack_id,zone, để mô tả nhiều cấp failure domain. Khi đó cần thiết kế và kiểm tra từng thuộc tính riêng, tránh gán giá trị thiếu hoặc không nhất quán giữa các node.

Phần cấu hình node attribute ở trên áp dụng cho self-managed cluster. Elastic Cloud Hosted và Elastic Cloud Enterprise quản lý zone awareness thông qua cấu hình deployment; không thể tự đặt custom node attributes theo cách self-managed. Với ECK, nên dùng cơ chế zone awareness của operator nếu phiên bản đang triển khai hỗ trợ, để lịch scheduling của Kubernetes và phân bổ shard của Elasticsearch cùng phản ánh một failure domain.

Khi awareness được bật, Elasticsearch phân phối shard copies dựa trên các giá trị thuộc tính đang tồn tại. Nếu số node giữa các zone mất cân bằng hoặc có nhiều replica, một số replica có thể chưa được gán vì allocator đang tuân thủ giới hạn phân bố. Kiểm tra trạng thái thực tế bằng /_cat/shards và allocation explain thay vì chỉ nhìn số node.

### Minh họa phân phối shard

Với một primary và một replica, hai bản sao của mỗi shard được đặt ở hai zone khác nhau:

~~~mermaid
flowchart TB
    subgraph A["AZ-A"]
      A1["Data node A1"]
      A2["Primary shard 0"]
    end
    subgraph B["AZ-B"]
      B1["Data node B1"]
      B2["Replica shard 0"]
    end
    subgraph C["AZ-C"]
      C1["Data node C1"]
      C2["Các shard khác / capacity dự phòng"]
    end
    A2 <-->|"Replication"| B2
~~~

Trong ví dụ, shard 0 có hai copies ở AZ-A và AZ-B. AZ-C không nhất thiết phải chứa copy của shard 0 khi index chỉ có một replica. Tuy nhiên, nếu AZ-A hoặc AZ-B mất, một copy vẫn còn. Với hai replica, awareness có thể phân bố ba copies qua cả ba zone.

## 4. Forced Awareness và hành vi khi mất cả một zone

Awareness thông thường cố gắng phân phối shard trên các zone hiện có. Nếu một zone biến mất, Elasticsearch có thể cấp phát lại replica bị mất vào những zone còn lại. Điều này giúp khôi phục số copies hoạt động, nhưng có thể làm các zone sống sót phải gánh thêm dung lượng và tải I/O.

Forced awareness cho phép khai báo các zone được kỳ vọng tồn tại. Khi một zone không còn node, Elasticsearch có thể để replica ở trạng thái unassigned thay vì dồn tất cả shard copies vào các zone còn lại.

Ví dụ cluster có ba zone:

~~~http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone",
    "cluster.routing.allocation.awareness.force.zone.values": "az-a,az-b,az-c"
  }
}
~~~

Khai báo đầy đủ các giá trị zone dự kiến. Khi bổ sung hoặc thay đổi zone, cập nhật danh sách tương ứng theo kế hoạch triển khai.

### So sánh hai chế độ

| Tình huống | Awareness thông thường | Forced awareness |
|---|---|---|
| Tất cả zone hoạt động | Phân phối copies theo zone | Phân phối copies theo zone |
| Một zone mất | Có thể cấp phát copies bị mất vào zone còn lại | Có thể giữ một số replica ở trạng thái unassigned |
| Tài nguyên zone còn lại | Có thể phải gánh thêm copies | Tránh dồn copies vượt kế hoạch |
| Health sau sự cố | Có thể xanh sau khi cấp phát lại, nhưng mất phân tán zone | Thường vàng nếu replica cần thiết chưa thể đặt ở zone dự kiến |
| Khi zone trở lại | Rebalance theo awareness | Replica có thể được cấp phát lại ở zone đó |

Với forced awareness, trạng thái **yellow** sau khi mất một zone có thể là kết quả được thiết kế trước. Các primary vẫn hoạt động và một số replica vẫn có thể phục vụ đọc, trong khi replica chưa được đặt đúng zone sẽ chờ hạ tầng quay lại. Đây là lựa chọn giữa duy trì số bản sao ở vùng còn sống và giữ phân tán failure domain theo thiết kế.

Không nhầm yellow với mất dữ liệu. Hãy kiểm tra từng shard: nếu primary còn active thì shard vẫn có bản sao chính để phục vụ; nếu primary unassigned thì shard đó không thể phục vụ bình thường và cluster có thể chuyển sang **red**.

Forced awareness không thay thế capacity planning. Nếu muốn cluster tiếp tục đủ hiệu năng sau khi mất một zone, phải có đủ CPU, RAM, disk và network ở các zone còn lại. Nếu không đủ tài nguyên, hệ thống có thể vẫn hoạt động nhưng throughput giảm, search latency tăng hoặc recovery kéo dài.

## 5. Thiết kế master-eligible nodes và quorum

Shard replicas bảo vệ dữ liệu. Master-eligible nodes bảo vệ khả năng điều phối cluster: bầu master, cập nhật cluster state, tạo index, thay đổi mapping và quản lý allocation.

Elasticsearch dùng quorum để tránh split brain. Một quyết định chỉ được thông qua khi có phản hồi từ **hơn một nửa** số node trong voting configuration.

~~~text
quorum = floor(voting_nodes / 2) + 1
~~~

Với ba voting nodes, cần hai phiếu. Nếu một node mất, hai node còn lại vẫn có thể bầu master và cập nhật cluster state. Nếu mất từ một nửa số node trong voting configuration trở lên cùng lúc, cluster có thể không còn quorum và không thể tiếp tục các quyết định cần master.

Một cluster HA cần ít nhất ba master-eligible nodes, trong đó ít nhất hai node không phải voting-only. Voting configuration được Elasticsearch điều chỉnh khi node tham gia hoặc rời cluster; khi bảo trì hoặc xóa node, hãy chờ quá trình cập nhật voting configuration hoàn tất trước khi tiếp tục loại bỏ node khác.

Có thể xem voting configuration hiện tại:

~~~http
GET /_cluster/state?filter_path=metadata.cluster_coordination.last_committed_config
~~~

### Bố trí master node theo số zone

**Ba zone:** đặt một master-eligible node trong mỗi zone. Nếu một zone mất, hai node còn lại vẫn có thể tạo majority. Với cluster lớn, dùng dedicated master nodes để tránh search/indexing workload làm ảnh hưởng việc điều phối cluster.

**Hai zone:** ba master-eligible nodes có thể đặt hai node ở zone-A và một node ở zone-B. Thiết kế này chịu được việc mất zone-B, nơi chỉ có một node; nó không chịu được việc mất zone-A, nơi có hai node vì phần còn lại không có majority. Không đặt số master-eligible nodes bằng nhau ở hai zone nếu mục tiêu là giữ quorum sau khi mất zone.

Nếu cần chịu được việc mất một trong hai zone, thêm một voting-only master-eligible node ở một failure domain thứ ba độc lập. Khi đó có một master-eligible node tại mỗi trong hai zone chính và một dedicated tiebreaker ở zone thứ ba. Tiebreaker không được nhận client traffic và không được dùng làm data node.

**Nhiều hơn ba zone:** chọn ba zone để đặt ba master-eligible nodes, thường một node trong mỗi zone. Không cần tăng số master-eligible nodes theo số data node; master node có vai trò điều phối và voting configuration cần được giữ nhỏ, ổn định.

### Ví dụ topology ba zone

~~~mermaid
flowchart TB
    subgraph ZA["Availability Zone A"]
      MA["Master-eligible M1"]
      DA["Data nodes A"]
      IA["Ingest nodes A"]
    end
    subgraph ZB["Availability Zone B"]
      MB["Master-eligible M2"]
      DB["Data nodes B"]
      IB["Ingest nodes B"]
    end
    subgraph ZC["Availability Zone C"]
      MC["Master-eligible M3"]
      DC["Data nodes C"]
      IC["Ingest nodes C"]
    end
    MA <-->|"Voting / cluster state"| MB
    MB <-->|"Voting / cluster state"| MC
    MA <-->|"Voting / cluster state"| MC
    DA <-->|"Shard copies"| DB
    DB <-->|"Shard copies"| DC
~~~

Các role phục vụ workload như data, ingest, machine learning và coordinating cũng cần được phân bố qua nhiều zone nếu ứng dụng phụ thuộc vào chúng. Có ba master node nhưng chỉ có một ingest node ở AZ-A vẫn tạo điểm lỗi đơn cho đường ingest.

## 6. Phân phối client traffic và các thành phần phụ trợ

Một cluster có đủ primary, replica và master nodes vẫn có thể ngừng phục vụ ứng dụng nếu mọi request đều đi qua một endpoint đơn lẻ.

### Tránh một node làm cổng vào duy nhất

Có thể cấu hình Elasticsearch client với nhiều node address hoặc dùng load balancer/reverse proxy có khả năng failover. Nếu dùng dedicated coordinating nodes, cần có nhiều node và phân phối chúng qua nhiều zone. Không gửi client request vào dedicated master hoặc voting-only node chỉ để tận dụng địa chỉ có sẵn.

Ví dụ sơ đồ truy cập:

~~~mermaid
flowchart TB
    APP["Ứng dụng / Kibana / Logstash"]
    LB["Load balancer HA"]
    subgraph A["AZ-A"]
      C1["Coordinating / data node A"]
    end
    subgraph B["AZ-B"]
      C2["Coordinating / data node B"]
    end
    subgraph C["AZ-C"]
      C3["Coordinating / data node C"]
    end
    APP --> LB
    LB --> C1
    LB --> C2
    LB --> C3
~~~

Load balancer cũng phải có tính sẵn sàng cao. Một load balancer duy nhất, một DNS resolver, một NAT gateway hoặc một firewall duy nhất có thể trở thành SPOF ở bên ngoài Elasticsearch. Dùng dịch vụ managed hoặc cặp thiết bị/instance dự phòng trải qua các failure domain; cấu hình health check để loại endpoint không khỏe và phục hồi endpoint khi node hoạt động trở lại.

### Duy trì redundancy cho các node role

| Thành phần | Rủi ro nếu chỉ có một | Thiết kế dự phòng |
|---|---|---|
| Master-eligible | Không thể bầu master khi node duy nhất mất | Ít nhất ba voting members theo quorum |
| Data | Shard có thể mất bản sao khả dụng | Nhiều data nodes, primary/replica ở zone khác |
| Ingest | Pipeline hoặc ingest endpoint dừng | Ingest nodes ở nhiều zone hoặc để data nodes đảm nhiệm |
| Coordinating | Client không có node nhận request | Nhiều coordinating nodes hoặc gửi đến nhiều node |
| Machine learning/transform | Job không chạy hoặc chậm khi node mất | Bố trí node và capacity theo yêu cầu feature |
| Load balancer | Request không đến được cluster | Endpoint hoặc LB có failover |
| Ingest source/queue | Không có dữ liệu mới dù Elasticsearch vẫn khỏe | Replicate queue, checkpoint và consumer group theo nền tảng |
| Snapshot repository | Không thể khôi phục từ backup | Repository ngoài cluster, storage có redundancy |
| DNS, secret, certificate | Client không phân giải hoặc xác thực được | Dự phòng dịch vụ và kiểm thử vòng đời credential |

Nếu tự khai báo node.roles, hãy liệt kê đầy đủ các role mà node cần. Cross-cluster search và cross-cluster replication cần remote_cluster_client; ingest pipeline cần ingest. Khi tách role, đừng để một role quan trọng chỉ còn một node hoặc chỉ tồn tại trong một zone.

## 7. Điều khiển mức sẵn sàng của shard khi ghi

Theo mặc định, thao tác ghi chỉ chờ primary shard active trước khi tiếp tục. Điều này cho phép ghi tiếp tục trong một số tình huống replica chưa được cấp phát, nhưng mức redundancy tại thời điểm ghi thấp hơn cấu hình mong muốn.

Có thể yêu cầu một số shard copies active trước khi thực hiện write:

~~~http
PUT /orders-000001/_doc/order-1001?wait_for_active_shards=all
{
  "order_id": "order-1001",
  "status": "paid",
  "total": 1250000
}
~~~

Giá trị có thể là 1, một số nguyên dương không vượt quá tổng số copies, hoặc all. Có thể đặt mặc định qua index setting index.write.wait_for_active_shards, hoặc ghi đè ở từng request.

Cần hiểu giới hạn của setting này:

- wait_for_active_shards kiểm tra số copies đang active **trước khi** thao tác ghi bắt đầu.
- Nếu thiếu copies, request sẽ chờ và retry cho đến khi copies active hoặc timeout.
- Setting này giảm khả năng ghi khi chỉ còn một bản sao, nhưng không bảo đảm mọi replica đều ghi thành công sau khi thao tác đã bắt đầu.
- Phần _shards trong response cho biết số shard copies mà thao tác replication thành công hoặc thất bại.

Dùng all có thể khiến ghi bị chờ hoặc timeout trong thời gian một zone mất và replica chưa được phục hồi. Đây là trade-off giữa write availability và yêu cầu số bản sao active trước khi ghi. Chọn theo nghiệp vụ: dữ liệu có thể chấp nhận ghi khi chỉ primary active hay phải chờ đủ copies mới cho phép tiếp tục.

## 8. Snapshot và Cross-Cluster Replication cho DR

### Snapshot: khôi phục về một thời điểm

Snapshot là bản backup của cluster được lưu ở repository ngoài cluster. Snapshot có thể khôi phục index sau khi xóa nhầm, lỗi phần cứng hoặc sự cố diện rộng. Nên lưu repository ở storage độc lập với data path của cluster để tránh cùng một sự cố làm mất cả dữ liệu lẫn backup.

Ví dụ workflow:

1. Đăng ký snapshot repository trên storage độc lập.
2. Tạo Snapshot Lifecycle Management (SLM) policy để backup tự động.
3. Theo dõi trạng thái snapshot và retention.
4. Kiểm thử restore vào cluster khác hoặc môi trường cô lập.
5. Ghi nhận thời gian backup/restore và dữ liệu có thể phục hồi.

Snapshot không phải cơ chế failover tức thời. Khi restore, cần thời gian chuyển dữ liệu và khôi phục cluster state. Snapshot cũng không tự động backup các file cấu hình node, transient cluster settings, security configuration files hoặc registered repository definitions. Kiểm tra feature states và cluster settings cần thiết trong kế hoạch DR.

### Cross-cluster replication: cluster dự phòng độc lập

Nếu cần chịu lỗi data center hoặc region, có thể triển khai hai cluster độc lập và dùng Cross-Cluster Replication (CCR):

~~~mermaid
flowchart LR
    APP["Ứng dụng ghi dữ liệu"]
    subgraph DC1["Data center / Region A"]
      LEADER["Leader index"]
      CA["Cluster A"]
    end
    subgraph DC2["Data center / Region B"]
      FOLLOWER["Follower index (read-only)"]
      CB["Cluster B"]
    end
    APP --> CA
    CA --> LEADER
    LEADER -->|"CCR: replicate operations"| FOLLOWER
    FOLLOWER --> CB
    CLIENT["Client khi failover"] --> CB
~~~

CCR dùng mô hình leader/follower. Ứng dụng ghi vào leader index; follower pull các thay đổi từ leader và ở chế độ read-only. Cách này phù hợp khi kết nối giữa các data center có độ trễ cao hơn hoặc kém tin cậy hơn mạng giữa các node trong cùng cluster.

Trong failover một chiều, nếu cluster A mất:

1. Xác định follower index ở cluster B đã theo kịp đến mức nào.
2. Trên cluster B, pause following của follower index.
3. Close follower index, gọi unfollow, sau đó mở index lại để chuyển nó thành regular index có thể ghi.
4. Chuyển ingest và search traffic sang cluster B; cập nhật client, Logstash, Beats hoặc Elastic Agent theo runbook.
5. Kiểm tra alias, index template, policy, quyền truy cập và ứng dụng trước khi mở tải.
6. Khi cluster A trở lại, thực hiện failback theo runbook để cluster A theo leader mới.

Chuỗi thao tác minh họa trên follower index:

~~~http
POST /orders/_ccr/pause_follow
POST /orders/_close
POST /orders/_ccr/unfollow
POST /orders/_open
~~~

Follower index không nhận ghi trực tiếp trước khi promote. CCR cũng không tự sao chép system indices, security settings, ILM/SLM policies, snapshot repository settings hoặc toàn bộ cấu hình cluster. Cần đồng bộ các thành phần này bằng cơ chế quản lý cấu hình và snapshot phù hợp.

Theo dõi replication lag để biết RPO thực tế. Nếu leader mất trước khi follower nhận hết thay đổi, dữ liệu mới nhất có thể chưa có ở cluster dự phòng. CCR không thay thế snapshot: hãy dùng cả replication cho failover nhanh và snapshot để khôi phục dữ liệu/feature state.

### Chọn stretched cluster hay nhiều cluster?

| Nhu cầu | Hướng thiết kế |
|---|---|
| Chịu lỗi host/rack | Replica và awareness theo rack |
| Chịu lỗi một AZ | Một cluster nhiều AZ, awareness, quorum và client routing qua nhiều AZ |
| Chịu lỗi data center gần nhau, mạng ổn định | Có thể cân nhắc một cluster trải qua các site nếu latency/bandwidth đáp ứng |
| Chịu lỗi region xa nhau hoặc mạng liên vùng không ổn định | Cluster độc lập ở mỗi region, dùng CCR/CCS theo nhu cầu |
| Khôi phục dữ liệu đã xóa hoặc bị sửa sai | Snapshot repository độc lập và quy trình restore |

Một cluster trải dài qua các site phụ thuộc mạnh vào kết nối node-to-node có latency thấp, ổn định và đủ băng thông. Nếu các site xa nhau hoặc liên kết mạng không đáng tin cậy, tách thành các cluster độc lập rồi kết nối bằng CCS/CCR thường phù hợp hơn.

## 9. Giám sát phân phối shard và quorum

Sau khi cấu hình, hãy kiểm tra cả trạng thái tổng thể lẫn vị trí thực tế của từng shard.

### Cluster health

~~~http
GET /_cluster/health?level=shards
~~~

Diễn giải:

- **green**: tất cả primary và replica shard được cấp phát.
- **yellow**: tất cả primary active nhưng còn replica unassigned.
- **red**: có ít nhất một primary shard chưa được cấp phát.

Sau khi mất một zone và bật forced awareness, cluster có thể ở trạng thái yellow có chủ đích. Cần xác nhận primary còn active, các shard quan trọng vẫn phục vụ được và replica unassigned đúng do zone thiếu. Nếu red, xác định shard primary bị mất và nguyên nhân allocation.

### Xem node và shard placement

~~~http
GET /_cat/nodes?v&h=name,ip,node.role,master
GET /_cat/shards?v&h=index,shard,prirep,state,node
GET /_cluster/settings?include_defaults=true&flat_settings=true
~~~

Dùng các API này để xác nhận:

- Node thuộc đúng zone theo cấu hình hạ tầng.
- Primary và replica của cùng shard không nằm chung failure domain.
- Số replica thực tế đúng với index/template.
- Awareness và forced awareness đang được bật với các giá trị zone dự kiến.
- Master node còn đủ quorum.

### Tìm lý do shard không được cấp phát

Khi một replica unassigned, gọi allocation explain:

~~~http
POST /_cluster/allocation/explain
{
  "index": "orders-000001",
  "shard": 0,
  "primary": false
}
~~~

Response cung cấp quyết định allocation và các decider liên quan, ví dụ awareness, disk watermark, allocation filter hoặc thiếu node phù hợp. Đừng tự động tăng replica hoặc tắt awareness chỉ để làm cluster xanh khi chưa hiểu nguyên nhân.

### Theo dõi replication và recovery

Ngoài health, theo dõi:

- Số shard đang initializing, relocating và unassigned.
- Recovery time, số byte còn phải sao chép và network throughput.
- Disk usage theo từng node/zone, không chỉ tổng dung lượng cluster.
- CPU, heap/GC, indexing pressure và write/search latency.
- Số request lỗi hoặc timeout trong lúc promote primary và recovery.
- CCR follower lag và trạng thái snapshot/SLM.

Sau một sự cố, cluster có thể vẫn phục vụ nhưng năng lực giảm. Rebalance và recovery tạo thêm tải disk/network; capacity còn lại phải đủ để xử lý workload và đồng thời phục hồi redundancy.

## 10. Kiểm thử các kịch bản lỗi

Không thể xác nhận HA chỉ bằng cách xem cấu hình. Hãy chạy failure drill trong môi trường thử nghiệm hoặc theo kế hoạch bảo trì đã phê duyệt, với dữ liệu và tải đại diện.

Trước khi thử mất node hoặc zone, xác nhận cluster đang ở trạng thái green, mỗi index quan trọng có ít nhất một replica, primary/replica được phân phối qua các zone và client traffic có đường đến nhiều zone. Nếu baseline đã yellow hoặc có primary/replica unassigned, kết quả failure drill sẽ không đại diện cho topology HA dự kiến.

| Kịch bản | Kết quả mong đợi | Điều cần đo |
|---|---|---|
| Một data node dừng | Replica được promote nếu cần; shard vẫn khả dụng | Thời gian chuyển primary, request errors, recovery time |
| Một AZ mất | Mỗi shard còn ít nhất một copy ở zone sống sót; master quorum còn đủ | Health, p95/p99, throughput, disk headroom |
| Master-eligible node dừng | Hai voting members còn lại giữ quorum trong cluster ba voting nodes | Master election time, cluster state updates |
| Một ingest node dừng | Ingest traffic được chuyển đến node còn lại | Queue, throughput, pipeline errors |
| Một coordinating node dừng | Client retry hoặc LB chuyển request đến node khác | Connection failures, request retry, latency |
| Load balancer endpoint lỗi | Endpoint dự phòng tiếp tục nhận traffic | DNS/LB failover time, client reconnect |
| Mất kết nối liên AZ | Cluster tránh split brain; có thể giảm availability cho tới khi quorum rõ ràng | Master logs, voting configuration, shard availability |
| Mất cả data center | Cluster DR được promote và client được chuyển hướng theo runbook | RPO, RTO, replication lag, missing configuration |

### Runbook khi mất một zone

Một quy trình xử lý sự cố nên có thứ tự rõ ràng:

1. Xác nhận phạm vi sự cố: node, rack, AZ hay lỗi mạng liên vùng.
2. Kiểm tra master đã được bầu và cluster có quorum.
3. Kiểm tra primary shard còn active hoặc replica nào được promote.
4. Xác nhận các shard unassigned có đúng là replica bị giữ lại do forced awareness.
5. Kiểm tra capacity của các zone còn lại, disk watermark, CPU, heap và network.
6. Kiểm tra client traffic đã được phân phối sang endpoint còn hoạt động.
7. Giảm tải hoặc giới hạn các tác vụ nền nếu recovery ảnh hưởng đến SLO.
8. Khi zone trở lại, theo dõi shard recovery, relocation và trạng thái redundancy cho đến khi cluster ổn định.

Không ép allocate stale primary hoặc xóa dữ liệu để làm cluster xanh khi chưa xác định bản sao nào có dữ liệu mới nhất. Với sự cố mất primary không có bản sao hợp lệ, thực hiện quy trình phục hồi dữ liệu theo snapshot/DR policy.

### Định nghĩa và kiểm tra RTO/RPO

- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để dịch vụ khôi phục sau sự cố.
- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường biểu diễn bằng thời gian dữ liệu.

Replica promotion trong cùng cluster thường xử lý lỗi node nhanh hơn restore snapshot, nhưng thời gian thực tế phụ thuộc vào failure detection, master election, shard promotion và client retry. CCR có thể giảm RTO ở cấp data center, nhưng RPO phụ thuộc replication lag tại thời điểm sự cố. Snapshot RPO phụ thuộc lịch backup và RTO phụ thuộc dung lượng cần restore.

Hãy đặt mục tiêu theo nghiệp vụ và đo bằng failure drill; không suy ra RTO/RPO từ số replica.

## 11. Các lỗi thiết kế thường gặp

- Đặt primary và replica trên các node khác nhau nhưng cùng rack hoặc cùng AZ.
- Bật awareness nhưng gán sai hoặc thiếu node attribute trên một số data node.
- Dùng forced awareness nhưng không khai báo đủ zone values.
- Tạo hai zone có số master-eligible nodes bằng nhau rồi kỳ vọng mất zone nào cũng giữ được quorum.
- Dùng ba master nodes nhưng đặt cả ba trong cùng một AZ.
- Có nhiều data nodes nhưng chỉ một ingest node hoặc một coordinating endpoint.
- Dùng một load balancer đơn lẻ làm cổng truy cập duy nhất.
- Tăng replica mà không tính disk, network, recovery và write overhead.
- Dùng wait_for_active_shards=all mà không hiểu request có thể chờ/timeout khi một zone mất.
- Nhầm yellow do replica unassigned với red do primary unassigned.
- Coi replica là backup và không có snapshot độc lập.
- Coi CCR là đồng bộ tức thời, không theo dõi lag và chưa có failover/failback runbook.
- Chỉ thử dừng một node, không thử mất cả failure domain hoặc đường client traffic.

## 12. Checklist thiết kế HA

- [ ] Xác định các failure domain thực tế: host, rack, AZ, data center và region.
- [ ] Chọn số replica theo số zone, yêu cầu dữ liệu và ngân sách.
- [ ] Đặt node.attr.zone chính xác trên từng node phù hợp.
- [ ] Bật cluster.routing.allocation.awareness.attributes.
- [ ] Quyết định có dùng forced awareness để giữ capacity cho zone phục hồi hay không.
- [ ] Kiểm tra primary/replica placement bằng _cat/shards.
- [ ] Có ít nhất ba master-eligible nodes cho HA và bố trí theo quorum/failure domain.
- [ ] Không đặt quá nửa voting configuration vào một zone nếu muốn chịu được việc mất zone đó.
- [ ] Phân phối ingest, coordinating và các role cần thiết qua nhiều zone.
- [ ] Cấu hình client dùng nhiều node hoặc load balancer có HA.
- [ ] Kiểm tra DNS, secret, certificate, network và snapshot repository không tạo SPOF.
- [ ] Chọn wait_for_active_shards theo yêu cầu write availability và redundancy.
- [ ] Có snapshot ngoài cluster và kiểm thử restore định kỳ.
- [ ] Nếu dùng CCR, theo dõi lag và có runbook promote/failback.
- [ ] Kiểm thử mất node, mất AZ, mất master, mất endpoint và DR cluster.
- [ ] Ghi nhận RTO/RPO đo được, resource headroom và các giới hạn còn tồn tại.

## Tài liệu tham khảo

- [Elastic: Design for resilience](https://www.elastic.co/docs/deploy-manage/production-guidance/availability-and-resilience)
- [Elastic: Resilience in small clusters](https://www.elastic.co/docs/deploy-manage/production-guidance/availability-and-resilience/resilience-in-small-clusters)
- [Elastic: Resilience in larger clusters](https://www.elastic.co/docs/deploy-manage/production-guidance/availability-and-resilience/resilience-in-larger-clusters)
- [Elastic: Shard allocation awareness](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery/shard-allocation-awareness)
- [Elastic: Voting configurations](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/modules-discovery-voting)
- [Elastic: Node roles](https://www.elastic.co/docs/deploy-manage/distributed-architecture/clusters-nodes-shards/node-roles)
- [Elastic API: Create or update a document](https://www.elastic.co/docs/api/elasticsearch/v8/operation/operation-index)
- [Elastic: Snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore)
- [Elastic: Cross-cluster replication](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication)
- [Elastic: Uni-directional disaster recovery](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication/uni-directional-disaster-recovery)
- [Elastic: Uni-directional recovery — failover when clusterA is down](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication/_failover_when_clustera_is_down)


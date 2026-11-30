# Khác biệt giữa replication và backup

Bài học thuộc chương **Sẵn sàng và liên cluster** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Nội dung cũng thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch.

Một hệ thống Elasticsearch cần duy trì khả năng phục vụ khi node hoặc cả cluster gặp sự cố, đồng thời có thể phục hồi dữ liệu khi xảy ra xóa nhầm, lỗi ứng dụng hoặc sự cố hạ tầng. Replication và backup đều tạo ra khả năng khôi phục, nhưng giải quyết những loại rủi ro khác nhau.

Replication duy trì bản sao dữ liệu gần với trạng thái hiện tại để tiếp tục phục vụ hoặc chuyển đổi sang cluster dự phòng. Backup lưu lại một mốc dữ liệu có thể khôi phục về sau. Nếu chỉ có replication, lỗi logic có thể lan sang bản sao. Nếu chỉ có backup, thời gian phục hồi có thể dài và dữ liệu phát sinh sau lần backup gần nhất có thể bị mất. Hệ thống quan trọng thường cần cả hai.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt replica shard trong một cluster, cross-cluster replication (CCR) và snapshot backup.
- Giải thích replication lag, RPO và RTO trong một kiến trúc dự phòng.
- Xác định loại sự cố mà replication có thể xử lý và loại sự cố cần backup.
- Cấu hình một follower index cơ bản bằng CCR và theo dõi tiến độ đồng bộ.
- Lập kế hoạch snapshot, retention và kiểm thử restore.
- Thiết kế failover, failback và quy trình phục hồi mà không tạo hai nguồn ghi đồng thời.
- Kết hợp replication với backup độc lập để giảm thời gian gián đoạn và nguy cơ mất dữ liệu.

## 1. Replication và backup giải quyết vấn đề gì?

### 1.1. Replication

Replication là quá trình duy trì một hoặc nhiều bản sao dữ liệu từ một nguồn. Trong Elasticsearch có hai khái niệm cần phân biệt:

- **Replica shard trong cùng cluster:** mỗi primary shard có thể có một hoặc nhiều replica shard. Replica thường được đặt trên node khác để tăng khả năng chịu lỗi node và hỗ trợ tải đọc.
- **Cross-cluster replication (CCR):** một follower index ở cluster đích liên tục nhận các thao tác đã được lập chỉ mục từ leader index ở cluster nguồn. CCR thường được dùng để dự phòng ở một cluster hoặc khu vực khác, phục vụ truy vấn gần nguồn, hoặc chuẩn bị failover.

Replica shard trong cùng cluster giúp cluster chịu được một số lỗi node. Nó không bảo vệ trước sự cố làm mất toàn bộ cluster, vùng triển khai hoặc tài khoản quản trị của cluster.

CCR mở rộng bản sao sang cluster độc lập hơn. Khi leader cluster không còn khả dụng, follower có thể được chuyển thành index có thể ghi và dùng để tiếp tục dịch vụ sau khi hoàn thành quy trình failover. Trong thời gian còn theo dõi leader, follower index được quản lý theo chế độ read-only và không phải nơi để ứng dụng ghi trực tiếp.

Replication thường là bất đồng bộ. Follower có thể chậm hơn leader một khoảng thời gian do độ trễ mạng, tải indexing, tốc độ xử lý shard hoặc lỗi kết nối. Khoảng chênh lệch này gọi là replication lag.

### 1.2. Backup

Backup là bản lưu dữ liệu tại một thời điểm, được giữ trong một repository để có thể restore khi cần. Với Elasticsearch, cơ chế backup tiêu chuẩn là snapshot.

Snapshot lưu dữ liệu index và metadata cần thiết cho việc phục hồi. Tùy cấu hình snapshot, có thể bao gồm global cluster state và feature state. Snapshot repository thường nằm trên filesystem dùng chung hoặc object storage, độc lập với thư mục dữ liệu của node Elasticsearch.

Snapshot có thể được giữ qua nhiều mốc thời gian. Khi dữ liệu bị xóa nhầm hoặc ghi sai, người vận hành có thể chọn snapshot trước thời điểm xảy ra lỗi để phục hồi. Đây là điểm khác biệt quan trọng so với replication đang liên tục chuyển các thay đổi mới sang bản sao.

Backup cũng có giới hạn. Snapshot gần nhất có thể cách thời điểm sự cố một khoảng thời gian; restore cần tài nguyên, dung lượng và thời gian. Snapshot chưa được kiểm thử restore không chứng minh rằng tổ chức có thể phục hồi trong RTO đã cam kết.

### 1.3. Bảng so sánh

| Tiêu chí | Replica shard | CCR | Snapshot backup |
|---|---|---|---|
| Phạm vi | Node trong cùng cluster | Hai cluster độc lập | Repository backup |
| Mục đích chính | Chịu lỗi node, tăng khả năng đọc | Dự phòng cluster, giảm thời gian failover | Phục hồi về một mốc dữ liệu |
| Cách cập nhật | Đồng bộ theo hoạt động shard trong cluster | Liên tục sao chép thao tác từ leader sang follower | Chụp theo lịch hoặc theo yêu cầu |
| Độ trễ dữ liệu | Theo cơ chế replication nội cluster | Có replication lag | Phụ thuộc lịch snapshot |
| Xóa nhầm hoặc ghi sai | Có thể xuất hiện trên mọi shard copy | Thường được chuyển tiếp sang follower | Có thể restore snapshot trước sự cố |
| Phục hồi | Cluster tự phân bổ shard copy | Cần chuyển follower thành index độc lập khi failover | Cần restore index hoặc feature state |
| Lưu giữ nhiều mốc lịch sử | Không | Không phải mục tiêu chính | Có retention theo chính sách |
| Phụ thuộc hạ tầng | Node và disk của cluster | Network, hai cluster và cấu hình remote | Repository, credential và quy trình restore |

Không nên dùng một cột duy nhất để đánh giá mức bảo vệ dữ liệu. Một thiết kế có thể cần replica để chịu lỗi node, CCR để chuyển đổi cluster và snapshot để phục hồi dữ liệu lịch sử.

## 2. Các loại sự cố và cơ chế phù hợp

| Sự cố | Replica shard | CCR | Snapshot backup |
|---|---|---|---|
| Một data node bị dừng | Có thể tiếp tục phục vụ nếu shard copy còn hoạt động | Không trực tiếp thay thế việc phục hồi node trong cluster nguồn | Có thể phục hồi nếu cần dựng lại dữ liệu |
| Mất toàn bộ cluster nguồn | Không đủ nếu mọi node cùng failure domain | Follower có thể được promote nếu dữ liệu đã theo kịp | Dựng cluster mới và restore |
| Mất cả vùng triển khai | Không đủ nếu replica cùng vùng | Có thể tiếp tục ở vùng khác nếu follower độc lập | Có thể restore ở vùng khác nếu repository còn truy cập |
| Người dùng xóa nhầm index hoặc document | Xóa có thể lan tới replica | Thao tác xóa có thể được replicate | Restore từ snapshot trước thời điểm xóa |
| Ứng dụng ghi dữ liệu sai | Dữ liệu sai có thể được nhân bản | Dữ liệu sai có thể được nhân bản | Có thể quay lại snapshot trước khi dữ liệu sai được ghi |
| Credential hoặc role bị thay đổi sai | Không phải cơ chế lưu lịch sử cấu hình | Không tự động thay thế backup cấu hình | Có thể phục hồi feature state hoặc cấu hình nếu snapshot đã lưu |
| Repository backup bị xóa | Không ảnh hưởng trực tiếp | Không ảnh hưởng trực tiếp | Backup có thể không còn khả dụng |

Replication bảo vệ tính sẵn sàng khi bản sao còn hoạt động. Backup bảo vệ khả năng quay về trạng thái trước đó. Cần đặt bản sao và backup trong các failure domain khác nhau để tránh một sự cố duy nhất làm mất tất cả.

## 3. Replication trong Elasticsearch

### 3.1. Replica shard trong cùng cluster

Một index có primary shard và số replica được xác định bởi `index.number_of_replicas`.

Ví dụ tạo index có ba primary shard và một replica:

```http
PUT /orders
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "created_at": { "type": "date" }
    }
  }
}
```

Mỗi replica shard là một bản sao của primary shard tương ứng. Elasticsearch không đặt primary và replica của cùng một shard trên cùng node. Khi node chứa primary gặp sự cố, một replica phù hợp có thể được promote thành primary.

Kiểm tra shard allocation:

```http
GET /_cat/shards/orders?v
GET /_cluster/health/orders
```

Nếu cluster chỉ có một node và index yêu cầu một replica, replica không thể được phân bổ cùng node với primary. Index có thể ở trạng thái yellow dù primary vẫn phục vụ. Muốn có khả năng chịu lỗi node, cần topology có đủ node và quy tắc phân bổ phù hợp.

Replica shard không phải một bản backup độc lập. Nếu ứng dụng xóa nhầm document, thao tác xóa được xử lý như thay đổi dữ liệu và các shard copy sẽ hội tụ về trạng thái mới. Replica không cung cấp lịch sử để quay lại trước thao tác xóa.

### 3.2. Cross-cluster replication (CCR)

CCR tạo quan hệ một chiều từ leader index ở cluster nguồn đến follower index ở cluster đích.

```mermaid
flowchart LR
    A["Leader cluster / orders"] -->|"operations over remote connection"| B["Follower cluster / orders-follower"]
    B --> C["Read traffic / standby"]
    B --> D["Promote during failover"]
    E["Snapshot repository"] -.->|"independent backup"| F["Restore when needed"]
```

Leader tiếp tục nhận ghi. Follower đọc các thao tác từ leader và áp dụng chúng theo thứ tự cần thiết. Ứng dụng có thể truy vấn follower để phục vụ workload đọc, nhưng không ghi trực tiếp vào follower trong khi nó còn ở trạng thái following.

CCR có thể hữu ích trong các tình huống:

- Duy trì bản sao ở một khu vực khác để chuẩn bị disaster recovery.
- Phục vụ truy vấn ở khu vực gần người dùng hơn.
- Tách tải đọc báo cáo khỏi cluster leader.
- Chuẩn bị chuyển đổi cluster trong bảo trì hoặc sự cố.

CCR không tự động đồng bộ mọi thành phần cấp cluster. Template, ingest pipeline, ILM policy, user, role, cluster settings, plugin, certificate và cấu hình ứng dụng cần được quản lý hoặc triển khai riêng. Hãy lập danh sách dependency để follower có thể tiếp tục phục vụ sau khi được promote.

### 3.3. Chuẩn bị kết nối remote cluster

Cluster follower cần khai báo cluster leader như một remote cluster. Ví dụ dưới đây dùng chế độ seed với địa chỉ transport của các node phù hợp:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.remote.production.seeds": [
      "leader-es-01.example.net:9300",
      "leader-es-02.example.net:9300"
    ]
  }
}
```

Tên `production` là alias remote cluster được dùng trong các API CCR. Địa chỉ và cổng phải truy cập được từ các node follower theo topology mạng, TLS và chính sách bảo mật của hệ thống.

Kiểm tra remote cluster:

```http
GET /_remote/info
```

Xác minh kết nối đã được thiết lập, trạng thái kết nối và thông tin remote cluster trước khi tạo follower. Nếu kết nối không ổn định, follower có thể bị trễ hoặc liên tục retry.

### 3.4. Tạo follower index

Follower index cần có cấu hình tương thích với leader, bao gồm số primary shard và mapping phù hợp. Ví dụ leader có index `orders` với ba primary shard. Tạo index follower tương ứng:

```http
PUT /orders-follower
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "created_at": { "type": "date" }
    }
  }
}
```

Sau đó bắt đầu follow:

```http
PUT /orders-follower/_ccr/follow
{
  "remote_cluster": "production",
  "leader_index": "orders"
}
```

Follower index phải được tạo và cấu hình theo yêu cầu của CCR trên phiên bản Elasticsearch đang sử dụng. Không ghi document trực tiếp vào follower trong khi nó đang follow leader.

Kiểm tra trạng thái và thống kê:

```http
GET /orders-follower/_ccr/stats
GET /_remote/info
GET /_cluster/health/orders-follower
```

Theo dõi các chỉ số liên quan đến checkpoint của leader và follower, số operation đang chờ, lỗi đọc/ghi và thời gian xử lý. Một follower có trạng thái index green nhưng vẫn có thể bị trễ so với leader; cần xem replication lag thay vì chỉ dựa vào cluster health.

### 3.5. Auto-follow index mới

Khi leader liên tục tạo index mới theo rollover, có thể dùng auto-follow pattern để follower tự theo dõi các index phù hợp. Điều này thường hữu ích với index theo ngày hoặc data stream có backing index thay đổi liên tục.

Ví dụ:

```http
PUT /_ccr/auto_follow/orders-pattern
{
  "remote_cluster": "production",
  "leader_index_patterns": ["orders-*"]
}
```

Auto-follow giúp tránh phải tạo follow request thủ công cho từng index mới. Tuy nhiên, cần kiểm tra pattern để không sao chép nhầm index ngoài phạm vi ứng dụng. Cấu hình mapping, template, alias và lifecycle ở cluster follower vẫn cần được thiết kế phù hợp.

## 4. Replication lag và khả năng mất dữ liệu

### 4.1. Vì sao follower bị trễ?

Follower có thể chậm hơn leader vì:

- Băng thông hoặc độ trễ giữa hai cluster.
- Leader có tốc độ ghi cao hơn khả năng follower xử lý.
- CPU, disk I/O hoặc heap của follower bị quá tải.
- Shard allocation hoặc recovery đang diễn ra.
- Remote cluster mất kết nối hoặc có lỗi xác thực.
- Batch replication và lịch polling chưa theo kịp workload.

Khi replication lag tăng, follower có thể vẫn trả kết quả tìm kiếm hợp lệ nhưng kết quả chưa bao gồm những thao tác mới nhất từ leader.

### 4.2. Đo lag và cảnh báo

Theo dõi CCR stats định kỳ:

```http
GET /orders-follower/_ccr/stats
```

Cần quan sát checkpoint của leader và follower, thời gian từ lần đọc gần nhất, lỗi follow task, số request retry và mức sử dụng tài nguyên trên cả hai cluster. Tên trường chi tiết có thể thay đổi theo phiên bản, vì vậy nên đối chiếu response với tài liệu của phiên bản triển khai.

Một cách diễn giải đơn giản:

```text
checkpoint_gap = leader_global_checkpoint - follower_global_checkpoint
```

Checkpoint gap lớn kéo dài là dấu hiệu follower chưa theo kịp leader. Đây là chỉ số theo số operation, không phải thời gian trực tiếp. Cần kết hợp timestamp, tốc độ ghi và thời gian đồng bộ để ước lượng độ trễ theo giây hoặc phút.

Thiết lập cảnh báo theo:

- Replication lag vượt ngưỡng RPO.
- Follow task có lỗi liên tục.
- Remote cluster mất kết nối.
- Follower disk hoặc CPU gần giới hạn.
- Follower không thể phân bổ shard.
- Khoảng cách checkpoint tăng liên tục thay vì giảm về mức ổn định.

### 4.3. RPO của CCR

RPO (Recovery Point Objective) là lượng dữ liệu tối đa tổ chức chấp nhận mất khi xảy ra sự cố.

Với CCR bất đồng bộ, RPO thực tế phụ thuộc vào replication lag tại thời điểm leader ngừng hoạt động. Nếu follower đã theo kịp leader trước khi failover, phần dữ liệu chưa sao chép sẽ nhỏ. Nếu follower chậm 90 giây, các thao tác trong khoảng đó có thể chưa hiện diện ở follower.

Không nên tuyên bố CCR có RPO bằng 0 nếu chưa có cơ chế xác nhận follower đã nhận và áp dụng mọi thao tác cần thiết trước khi xác nhận giao dịch với người dùng. Hãy đo lag trong điều kiện tải cao và đặt ngưỡng vận hành dựa trên số liệu thực tế.

## 5. Backup bằng snapshot

### 5.1. Snapshot repository

Elasticsearch dùng snapshot repository để lưu snapshot. Repository có thể đặt trên filesystem được chia sẻ hoặc object storage thông qua repository plugin phù hợp.

Đăng ký filesystem repository là ví dụ đơn giản:

```http
PUT /_snapshot/dr_repo
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots"
  }
}
```

Đường dẫn phải được khai báo trong `path.repo` trên các node cần truy cập và filesystem phải được mount đúng cách. Với object storage, dùng plugin, quyền truy cập và credential phù hợp với môi trường.

Nếu nhiều cluster cùng truy cập một repository, chỉ một cluster được phép ghi vào repository tại một thời điểm. Cluster khác nên đăng ký repository ở chế độ read-only. Không sao chép, đổi tên hoặc xóa thủ công các file nội bộ của repository.

### 5.2. Tạo snapshot

Ví dụ snapshot dữ liệu đơn hàng, không bao gồm global cluster state và feature state:

```http
PUT /_snapshot/dr_repo/orders-20261129
{
  "indices": "orders-*",
  "include_global_state": false,
  "feature_states": ["none"]
}
```

Kiểm tra snapshot:

```http
GET /_snapshot/dr_repo/orders-20261129
GET /_snapshot/dr_repo/_all
```

Snapshot được lưu theo cơ chế incremental ở cấp segment. Các snapshot sau có thể tái sử dụng segment đã tồn tại trong repository; dung lượng mới chủ yếu phát sinh từ segment mới hoặc segment được tạo lại qua merge. Vì vậy, không nên ước lượng dung lượng repository bằng cách nhân dung lượng index với số snapshot.

### 5.3. Lập lịch snapshot và retention

Snapshot Lifecycle Management (SLM) có thể tự động tạo snapshot và xóa snapshot hết hạn theo chính sách.

Ví dụ snapshot mỗi ngày và giữ theo thời gian:

```http
PUT /_slm/policy/orders-daily
{
  "schedule": "0 0 2 * * ?",
  "name": "<orders-daily-{now/d}>",
  "repository": "dr_repo",
  "config": {
    "indices": ["orders-*"],
    "include_global_state": false,
    "feature_states": ["none"]
  },
  "retention": {
    "expire_after": "30d",
    "min_count": 7,
    "max_count": 45
  }
}
```

Retention cần phản ánh yêu cầu khôi phục, thời gian lưu trữ và khả năng chịu mất dữ liệu. Nếu snapshot chạy mỗi ngày, RPO dựa trên snapshot có thể gần một ngày hoặc lớn hơn nếu lịch chạy thất bại. Với index quan trọng, có thể cần lịch snapshot thường xuyên hơn hoặc kết hợp CCR.

Backup repository cần có failure domain riêng. Nếu snapshot và cluster production cùng nằm trên một hệ thống lưu trữ hoặc cùng credential có quyền xóa, một sự cố hoặc hành vi độc hại có thể làm mất cả dữ liệu live lẫn backup. Nên cân nhắc quyền ghi tách biệt, credential giới hạn, versioning hoặc immutability của object storage theo chính sách tổ chức.

### 5.4. Kiểm thử restore

Một snapshot có trạng thái thành công vẫn cần được thử restore. Có thể restore index vào tên khác để xác minh dữ liệu mà không thay thế index đang chạy:

```http
POST /_snapshot/dr_repo/orders-20261129/_restore
{
  "indices": "orders-*",
  "include_global_state": false,
  "feature_states": ["none"],
  "rename_pattern": "orders-(.+)",
  "rename_replacement": "restore-orders-$1"
}
```

Sau restore, kiểm tra:

```http
GET /_cat/indices/restore-orders-*?v
GET /restore-orders-000001/_count
GET /restore-orders-000001/_mapping
GET /_cluster/health
```

Thử các truy vấn nghiệp vụ đại diện, so sánh document count và xác minh alias, template, pipeline hoặc cấu hình phụ thuộc. Đo thời gian restore và thời gian replica recovery để tính RTO thực tế.

## 6. Failover từ leader sang follower

Failover là quá trình chuyển dịch vụ từ cluster leader sang follower khi leader không thể tiếp tục phục vụ hoặc khi có kế hoạch chuyển vùng.

### 6.1. Chuẩn bị trước sự cố

Một cluster follower chỉ hữu ích nếu có thể vận hành độc lập. Cần chuẩn bị:

- CCR đang hoạt động và lag nằm trong giới hạn RPO.
- Đủ dung lượng, node và replica trong follower cluster.
- Template, pipeline, ILM policy, alias và các cấu hình cluster đã được triển khai.
- Tài khoản, role, API key, certificate và secret cần thiết.
- DNS, load balancer hoặc service discovery có thể chuyển traffic.
- Quy trình ngăn ứng dụng tiếp tục ghi vào leader cũ.
- Bài diễn tập promote follower và failback đã được thực hiện.

Đừng chờ tới khi leader hỏng mới kiểm tra follower. Một follower chưa được theo dõi hoặc thiếu cấu hình phụ thuộc có thể không đủ điều kiện tiếp quản.

### 6.2. Failover có kế hoạch

Với một lần chuyển vùng có kế hoạch, có thể thực hiện theo thứ tự:

1. Thông báo cửa sổ chuyển đổi và giảm hoặc tạm dừng ghi vào leader.
2. Xác nhận follower đã theo kịp checkpoint cần thiết.
3. Chặn các writer còn lại để tránh phát sinh dữ liệu mới trên leader.
4. Pause follow trên follower.
5. Đóng follower index và gọi unfollow theo quy trình CCR.
6. Mở lại index như một index độc lập.
7. Chuyển ứng dụng sang cluster mới và kiểm tra đọc/ghi.
8. Theo dõi lỗi, latency, indexing và sức khỏe cluster sau chuyển đổi.

Ví dụ API chuyển follower thành index độc lập:

```http
POST /orders-follower/_ccr/pause_follow
POST /orders-follower/_close
POST /orders-follower/_ccr/unfollow
POST /orders-follower/_open
```

Các bước phải được thực hiện tuần tự. Unfollow yêu cầu index follower ở trạng thái đóng. Hãy kiểm tra response của từng thao tác và trạng thái index trước khi chuyển traffic. Không chạy đồng thời các request này.

### 6.3. Failover khẩn cấp

Khi leader đã mất kết nối, có thể không còn khả năng xác nhận follower đã nhận mọi thao tác cuối cùng. Đội vận hành cần:

1. Xác nhận leader thực sự không thể tiếp tục ghi hoặc cô lập nó khỏi ứng dụng.
2. Kiểm tra checkpoint và replication lag cuối cùng mà follower ghi nhận.
3. Thông báo rõ thời điểm dữ liệu cuối cùng đã được replicate và RPO ước tính.
4. Pause follow, close, unfollow và open follower theo trình tự.
5. Chuyển traffic sang follower sau khi kiểm tra quyền, index và dependency.
6. Ghi nhận các giao dịch có thể bị thiếu để đối soát với nguồn dữ liệu nghiệp vụ.

Nếu leader chỉ bị phân vùng mạng mà vẫn nhận ghi, promote follower có thể tạo hai cluster cùng nhận write. Đây là tình huống split-brain ở cấp ứng dụng. Cần có cơ chế fencing hoặc quyết định rõ cluster nào là nguồn ghi duy nhất trước khi mở traffic.

### 6.4. Failback về cluster cũ

Failback là quá trình quay lại cluster ban đầu sau khi sự cố đã được xử lý. Không nên bật lại quan hệ cũ và để hai bên cùng nhận ghi.

Quy trình tổng quát:

1. Xác định cluster hiện tại là nguồn dữ liệu chính.
2. Đối soát dữ liệu được ghi trong thời gian chạy trên follower.
3. Dựng lại hoặc làm sạch cluster cũ theo kế hoạch.
4. Thiết lập hướng replication mới từ cluster đang hoạt động sang cluster cũ, hoặc dùng snapshot/restore để bootstrap lại.
5. Chờ follower mới theo kịp và xác minh lag.
6. Thực hiện chuyển đổi có kế hoạch tương tự failover.
7. Chỉ mở write trên cluster đích sau khi đã cô lập writer ở cluster nguồn.

Hướng replication sau failover phải được thiết kế lại rõ ràng. Không mặc định rằng follower cũ có thể tự trở thành leader và tự đồng bộ ngược mà không có thao tác phục hồi thích hợp.

## 7. RPO, RTO và chọn chiến lược

### 7.1. Phân biệt RPO và RTO

- **RPO:** lượng dữ liệu tối đa có thể mất, thường được biểu diễn bằng thời gian.
- **RTO:** thời gian tối đa để khôi phục dịch vụ về trạng thái chấp nhận được.

Replication lag ảnh hưởng đến RPO của CCR. Snapshot interval và thời điểm snapshot thành công ảnh hưởng đến RPO của backup. Failover sang follower thường nhanh hơn restore một cluster lớn, nhưng chỉ khi follower đủ mới và có đầy đủ cấu hình phụ thuộc.

RTO của snapshot phụ thuộc vào dung lượng dữ liệu, băng thông repository, tốc độ đĩa, số shard, mức song song của restore và thời gian kiểm tra ứng dụng. RTO không thể suy ra chỉ từ thời gian API restore trả về.

### 7.2. Ví dụ chọn chiến lược

| Yêu cầu | Chiến lược phù hợp |
|---|---|
| Chỉ cần chịu lỗi một node | Replica shard trên các node khác nhau |
| Cần chuyển vùng nhanh khi cluster hỏng | CCR sang cluster độc lập, có diễn tập failover |
| Cần quay lại trước thời điểm xóa nhầm | Snapshot có retention |
| Cần phục hồi sau ransomware hoặc xóa repository | Snapshot ở failure domain riêng, quyền xóa được kiểm soát và backup bất biến nếu phù hợp |
| Cần cả thời gian gián đoạn thấp và lịch sử dữ liệu | Kết hợp replica, CCR và snapshot |

Ví dụ, một hệ thống đặt mục tiêu RPO 1 phút và RTO 15 phút có thể dùng CCR với follower được theo dõi liên tục, đồng thời giữ snapshot mỗi giờ hoặc theo yêu cầu lưu trữ dài hạn. Tuy nhiên, phải kiểm thử tải thực tế để chứng minh lag dưới 1 phút và promote/đổi traffic hoàn tất trong 15 phút. Các con số SLA không tự đạt được chỉ bằng cách bật CCR.

### 7.3. Ma trận quyết định

Khi chọn giải pháp, đánh giá đồng thời:

- Mức mất dữ liệu chấp nhận được.
- Thời gian phục hồi dịch vụ.
- Tần suất và loại sự cố dự kiến.
- Chi phí cluster dự phòng và repository.
- Băng thông replication giữa các khu vực.
- Khả năng vận hành, giám sát và diễn tập.
- Yêu cầu lưu trữ lịch sử hoặc kiểm toán.
- Quyền truy cập và tính độc lập của backup.

Nếu yêu cầu chỉ là chịu lỗi node, replica shard có thể đủ. Nếu yêu cầu là chuyển đổi cluster, CCR phù hợp hơn. Nếu cần quay lại dữ liệu trước lỗi logic hoặc giữ lịch sử, snapshot là bắt buộc.

## 8. Giám sát và vận hành

### 8.1. Chỉ số cho replication

Theo dõi trên cả leader và follower:

| Nhóm | Chỉ số |
|---|---|
| Kết nối | Remote cluster connected, reconnect count, lỗi TLS hoặc authentication |
| Đồng bộ | Leader/follower checkpoint, checkpoint gap, thời gian từ lần đọc gần nhất |
| Tải | Operations read/write, batch size, queue và retry |
| Tài nguyên | CPU, heap, disk I/O, disk free, network throughput |
| Shard | Follower shard health, unassigned shard, recovery và allocation |
| Ứng dụng | Độ trễ search, tỷ lệ lỗi, traffic đọc/ghi và khả năng chuyển vùng |

Cảnh báo nên phản ánh cả mức lag và thời gian lag kéo dài. Một spike ngắn có thể tự phục hồi; lag liên tục tăng cho thấy follower không theo kịp tốc độ ingest.

### 8.2. Chỉ số cho backup

Theo dõi:

- Snapshot success/failure.
- Thời gian hoàn thành snapshot.
- Thời điểm snapshot thành công gần nhất.
- Dung lượng repository và tốc độ tăng theo ngày.
- Retention và số snapshot còn giữ.
- Lỗi repository, credential, quota hoặc network.
- Kết quả restore test và thời gian phục hồi đo được.

Không chỉ cảnh báo khi snapshot thất bại. Cũng cần cảnh báo khi snapshot không chạy đúng lịch, repository sắp đầy hoặc thời gian snapshot tăng vượt cửa sổ cho phép.

### 8.3. API kiểm tra thường dùng

CCR:

```http
GET /_remote/info
GET /_ccr/stats
GET /orders-follower/_ccr/stats
GET /_cat/indices?v
GET /_cluster/health
```

Snapshot:

```http
GET /_snapshot/dr_repo/_all
GET /_snapshot/dr_repo/orders-20261129
GET /_slm/status
GET /_slm/policy
```

Các API này cung cấp thông tin để dashboard hoặc automation thu thập. Cần xác định chính sách quyền phù hợp để tài khoản giám sát chỉ có quyền đọc.

## 9. Những lỗi thiết kế thường gặp

- **Coi replica shard là backup:** xóa nhầm hoặc dữ liệu sai có thể xuất hiện trên mọi shard copy.
- **Coi CCR là backup:** CCR liên tục chuyển thao tác mới, bao gồm cả update và delete. Nó không cung cấp lịch sử độc lập để quay lại trạng thái trước sự cố.
- **Không đo replication lag:** follower có thể bị trễ nhiều phút mà dashboard chỉ hiển thị cluster health green.
- **Chỉ kiểm tra kết nối remote:** remote cluster connected không có nghĩa mọi follower shard đều đang theo kịp.
- **Không chuẩn bị cluster follower độc lập:** thiếu role, template, pipeline, alias, certificate hoặc secret khiến follower không thể tiếp quản ứng dụng.
- **Cho phép hai cluster cùng ghi:** sau failover, leader cũ vẫn nhận write có thể gây phân nhánh dữ liệu.
- **Không có snapshot ngoài failure domain:** sự cố hạ tầng hoặc quyền quản trị có thể làm mất cả cluster lẫn backup.
- **Không kiểm thử restore:** snapshot có thể tồn tại nhưng restore thất bại do phiên bản, plugin, repository hoặc thiếu dung lượng.
- **Không diễn tập failover:** quy trình pause, close, unfollow, open và chuyển traffic có thể kéo dài hơn RTO.
- **Không diễn tập failback:** dữ liệu được ghi trên follower sau failover có thể không có trên cluster cũ.

## 10. Bài thực hành

Giả sử hệ thống thương mại điện tử có index `orders` trên cluster production. Yêu cầu vận hành là tiếp tục đọc/ghi nếu mất cluster ở khu vực chính và có thể khôi phục dữ liệu về trạng thái trước khi người dùng xóa nhầm.

Thực hiện trên môi trường thử nghiệm:

1. Tạo leader index `orders` với mapping và ba primary shard.
2. Dựng cluster follower ở một môi trường độc lập, cấu hình remote cluster.
3. Tạo `orders-follower` và bắt đầu follow leader.
4. Nạp document vào leader, kiểm tra follower nhận được document.
5. Theo dõi CCR stats khi tăng tải indexing và quan sát checkpoint gap.
6. Tạm ngắt kết nối remote trong môi trường lab, đo lag và thời gian follower bắt kịp sau khi kết nối lại.
7. Tạo snapshot của `orders` vào repository độc lập và xác nhận snapshot thành công.
8. Xóa một document trên leader, quan sát thay đổi được phản ánh trên follower.
9. Restore snapshot trước thời điểm xóa vào index có tên mới, xác minh document đã xuất hiện trong bản phục hồi.
10. Thực hiện failover có kế hoạch: dừng ghi leader, xác nhận follower bắt kịp, pause/close/unfollow/open follower.
11. Chuyển ứng dụng lab sang follower và kiểm tra đọc/ghi.
12. Ghi lại RPO, RTO, replication lag lớn nhất, thời gian restore và các dependency còn thiếu.

Câu hỏi thảo luận:

- Vì sao follower có thể phục vụ truy vấn nhưng vẫn chưa có những thao tác mới nhất?
- Khi xóa một document trên leader, điều gì xảy ra với follower? Snapshot trước thao tác xóa giúp ích ra sao?
- Tại sao CCR không thay thế snapshot backup?
- Khi nào replica shard trong cùng cluster là đủ?
- Trước khi promote follower, làm thế nào bảo đảm leader cũ không tiếp tục nhận write?
- Những cấu hình nào cần triển khai riêng trên cluster follower?
- Nếu snapshot thành công nhưng restore mất 2 giờ trong khi RTO là 30 phút, cần cải thiện điều gì?
- Làm thế nào để chứng minh backup có thể phục hồi chứ không chỉ tồn tại trong repository?

## 11. Checklist thiết kế replication và backup

- [ ] Đã xác định RPO và RTO cho từng workload.
- [ ] Đã phân biệt replica shard, CCR và snapshot backup.
- [ ] Đã phân bổ replica shard trên các node khác nhau.
- [ ] Đã đặt follower cluster trong failure domain phù hợp.
- [ ] Đã kiểm tra kết nối remote, TLS và quyền CCR.
- [ ] Đã theo dõi replication lag và checkpoint gap.
- [ ] Đã chuẩn bị template, pipeline, ILM, alias, role và secret cho follower.
- [ ] Đã có cơ chế ngăn hai cluster cùng nhận write sau failover.
- [ ] Đã lưu snapshot trong repository độc lập với production cluster.
- [ ] Đã thiết lập retention và quyền truy cập repository phù hợp.
- [ ] Đã kiểm tra snapshot success và thời điểm snapshot gần nhất.
- [ ] Đã diễn tập restore vào index hoặc cluster thử nghiệm.
- [ ] Đã diễn tập failover và failback.
- [ ] Đã đo RPO/RTO thực tế và cập nhật runbook sau mỗi lần diễn tập.

Replication và backup là hai lớp bảo vệ bổ sung cho nhau. Replica shard giúp cluster chịu lỗi node; CCR duy trì bản sao ở cluster khác để hỗ trợ chuyển đổi nhanh; snapshot giữ các mốc dữ liệu độc lập để phục hồi sau lỗi logic hoặc sự cố diện rộng. Hãy thiết kế cả ba theo RPO, RTO, failure domain và khả năng vận hành thực tế, sau đó diễn tập định kỳ để xác nhận hệ thống có thể phục hồi như mong đợi.


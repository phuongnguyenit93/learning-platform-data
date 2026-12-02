# Rolling restart, full-cluster restart và kiểm tra sau khởi động

## 1. Mục tiêu và phạm vi

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch vận hành dưới dạng cluster gồm các node đảm nhiệm vai trò master, data, ingest, coordinating và các role chuyên biệt khác. Cluster lưu dữ liệu trong shard, phân phối primary/replica giữa các node và dùng elected master để quản lý cluster state.

Khi cần vá hệ điều hành, thay đổi cấu hình tĩnh, cập nhật phần cứng hoặc khởi động lại dịch vụ, người vận hành phải chọn quy trình restart phù hợp. Restart sai thứ tự có thể làm mất quorum của master-eligible nodes, gây shard allocation không cần thiết, kéo dài recovery hoặc khiến cluster không hình thành lại đúng cluster cũ.

Bài học phân biệt hai quy trình:

- **Rolling restart**: lần lượt dừng và khởi động từng node trong khi các node còn lại tiếp tục phục vụ cluster. Quy trình này có thể duy trì dịch vụ nếu cluster còn đủ quorum và shard copies.
- **Full-cluster restart**: dừng toàn bộ node, sau đó khởi động lại cluster theo thứ tự có kiểm soát. Trong thời gian dừng, Elasticsearch không phục vụ request.

Phần cuối xây dựng checklist kiểm tra sau khi khởi động, bao gồm cluster identity, master election, node membership, shard health, allocation settings, recovery, pending tasks và smoke test.

Sau bài học, người học có thể:

1. Chọn rolling restart hay full-cluster restart theo mục tiêu bảo trì.
2. Đánh giá quorum của master-eligible nodes trước khi dừng node.
3. Chuẩn bị snapshot, workload và disk capacity trước restart.
4. Tạm dừng replica allocation để tránh recovery thừa trong thời gian bảo trì.
5. Thực hiện rolling restart từng node và xác nhận cluster ổn định giữa các lần dừng.
6. Dừng và khởi động full cluster theo trình tự master nodes rồi data nodes.
7. Tránh cấu hình lại `cluster.initial_master_nodes` khi restart cluster đã bootstrap.
8. Kiểm tra cluster health, node membership, shard allocation và recovery sau startup.
9. Chẩn đoán các lỗi thường gặp như thiếu quorum, node join sai cluster, disk watermark và allocation bị tắt.
10. Lập runbook có điều kiện dừng, tiêu chí tiếp tục và phương án rollback.

## 2. Chọn đúng loại restart

### 2.1. Rolling restart

Rolling restart dừng một node tại một thời điểm. Các node còn lại duy trì elected master và tiếp tục xử lý request nếu cluster còn đủ khả năng phục vụ.

Phù hợp khi:

- Cần restart node sau thay đổi cấu hình tĩnh.
- Cần bảo trì hệ điều hành hoặc phần cứng từng node.
- Cần áp dụng thay đổi cần restart mà phiên bản và quy trình hỗ trợ rolling.
- Cluster có đủ master quorum, replica copies và capacity để chịu việc một node tạm thời vắng mặt.

Trong rolling restart, shard copies trên node đang dừng có thể tạm thời unassigned. Vì vậy cluster có thể chuyển yellow trong từng giai đoạn nếu replica bị thiếu, nhưng primary phải tiếp tục active. Cần chờ node quay lại, shard ổn định và master voting configuration được cập nhật trước khi dừng node kế tiếp.

### 2.2. Full-cluster restart

Full-cluster restart dừng tất cả node rồi khởi động lại cluster. Quy trình này làm dịch vụ Elasticsearch ngừng hoạt động trong khoảng thời gian bảo trì.

Phù hợp khi:

- Thay đổi `cluster.name`, cần full restart theo yêu cầu cấu hình.
- Thay đổi đồng bộ nhiều cấu hình hoặc hạ tầng không thể triển khai rolling.
- Cần dừng toàn bộ cluster theo một maintenance window.
- Một quy trình vận hành/upgrade được tài liệu phiên bản yêu cầu full-cluster restart.

Full restart cần đặc biệt chú ý đến cluster identity, master election, local shard recovery và replica allocation. Khi các node đã được bootstrap thành một cluster, chúng phải khởi động lại và tái gia nhập cluster cũ.

### 2.3. So sánh nhanh

| Tiêu chí | Rolling restart | Full-cluster restart |
| --- | --- | --- |
| Số node dừng cùng lúc | Một node tại một thời điểm | Tất cả node |
| Thời gian gián đoạn dịch vụ | Có thể tránh gián đoạn nếu cluster đủ khả năng chịu lỗi | Dịch vụ dừng trong thời gian restart |
| Master quorum | Phải duy trì trong toàn bộ quy trình | Không cần quorum khi tất cả node đang tắt; cần đủ node để bầu master khi startup |
| Shard allocation | Tạm hạn chế replica allocation trong mỗi bước | Tạm hạn chế replica allocation trong lúc dừng và khởi động |
| Trình tự startup | Khởi động node vừa dừng, xác nhận ổn định, rồi tiếp tục | Master-eligible nodes trước nếu có dedicated masters, sau đó data nodes |
| Điều kiện tiếp tục | Node đã join, shard ổn định, voting config cập nhật | Tất cả node join, primary recovery xong rồi mới bật replica allocation |
| Rủi ro chính | Mất quorum nếu dừng quá nhiều master-eligible nodes; thiếu replica/capacity | Không hình thành lại cluster cũ, thiếu local primary copies, recovery cascade |

Rolling restart không đồng nghĩa với nâng cấp phiên bản. Với version upgrade, cần làm theo ma trận tương thích và upgrade procedure của đúng phiên bản nguồn/đích; không áp dụng máy móc runbook restart thông thường.

## 3. Chuẩn bị trước khi restart

### 3.1. Xác định cluster và node inventory

Trước maintenance, ghi lại cluster name, cluster UUID, version, số node, node roles và elected master:

```http
GET /
GET /_cat/nodes?v=true&h=name,ip,node.role,master,version
GET /_cat/master?v=true
GET /_cluster/health?level=cluster
```

Response của `GET /` có `cluster_name`, `cluster_uuid` và version. Cluster UUID giúp nhận diện cluster đã bootstrap. Không được nhầm cluster cũ với một cluster mới chỉ có cùng tên.

Ghi lại:

- Node nào là master-eligible, dedicated master, data, ingest hoặc coordinating-only.
- Node nào đang giữ primary/replica shard copies quan trọng.
- Số data nodes ở từng tier và availability zone.
- Elected master và tình trạng pending cluster-state tasks.
- Index/data stream nào đang có health yellow/red từ trước.

Không bắt đầu maintenance khi chưa hiểu các shard unassigned hoặc lỗi tồn tại trước đó. Một cluster đã yellow/red trước restart sẽ khó phân biệt lỗi cũ và lỗi do bảo trì.

### 3.2. Kiểm tra master quorum

Elasticsearch dùng voting configuration để quyết định bầu master và commit cluster state. Một quyết định cần hơn một nửa số node trong voting configuration phản hồi.

Quy tắc vận hành:

- Không dừng đồng thời một nửa hoặc nhiều hơn số node trong voting configuration.
- Với ba hoặc bốn master-eligible voting nodes, cluster có thể chịu một node unavailable.
- Nếu voting configuration có hai node hoặc ít hơn, tất cả phải duy trì hoạt động để cluster tiếp tục có quorum.
- Sau khi một master-eligible node rời hoặc gia nhập cluster, chờ elected master cập nhật voting configuration trước khi dừng node khác.

Voting configuration có thể khác với danh sách toàn bộ master-eligible nodes đang chạy. Vì vậy không chỉ đếm node từ inventory; hãy kiểm tra cluster state/logs và tuân thủ giới hạn quorum.

Master election và shard allocation là hai việc khác nhau. Việc một data node không phải master dừng vẫn có thể làm mất shard copies; việc một master-eligible node dừng có thể ảnh hưởng khả năng commit cluster state dù mọi data nodes vẫn còn.

### 3.3. Kiểm tra cluster health và shard state

```http
GET /_cluster/health?level=indices
GET /_cat/shards?v=true&h=index,shard,prirep,state,node,unassigned.reason
GET /_cluster/pending_tasks
```

Điều kiện khởi đầu nên là:

- Cluster green hoặc có ngoại lệ yellow đã được hiểu và chấp nhận.
- Không có primary shard unassigned.
- Không có recovery hoặc relocation bất thường chưa được giải thích.
- Pending tasks không tăng liên tục.
- Không có node đang mất kết nối hoặc vừa join nhưng chưa ổn định.

Nếu cluster red, dừng kế hoạch restart thông thường và xử lý primary shard trước. Nếu cluster yellow, xác định replica nào thiếu và vì sao; không giảm thêm redundancy khi chưa hiểu nguyên nhân.

### 3.4. Kiểm tra disk và capacity

Node có disk usage vượt low watermark có thể khởi động chậm hoặc không nhận shard allocation. Trước restart:

```http
GET /_cat/allocation?v=true&h=node,shards,disk.percent,disk.avail,disk.used
GET /_nodes/stats/fs,process,jvm
```

Kiểm tra:

- Disk còn đủ chỗ cho local recovery, translog và shard allocation.
- Không có node vượt low/high/flood-stage watermark.
- Node còn lại có đủ CPU, heap, disk và network để phục vụ workload trong rolling restart.
- Replica của shard quan trọng có thể được đặt ở node/failure domain khác.
- Recovery bandwidth và số recovery đồng thời không gây quá tải.

Không bắt đầu restart node khi disk đã đầy hoặc node còn lại không đủ capacity. Giải phóng/mở rộng disk và xác minh lại allocation trước.

### 3.5. Snapshot và khả năng khôi phục

Replica giúp chịu lỗi node nhưng không thay thế backup. Trước một maintenance quan trọng, xác nhận snapshot repository hoạt động và có snapshot gần đây theo RPO đã định:

```http
GET /_snapshot
GET /_snapshot/my_repository/_all
```

Tên repository trong ví dụ là placeholder. Thay bằng repository đã đăng ký của cluster.

Không dùng filesystem copy của data directory làm backup. Elasticsearch yêu cầu snapshot/restore API để sao lưu và khôi phục dữ liệu được hỗ trợ. Với thay đổi có rủi ro cao, kiểm tra cả khả năng restore trên môi trường thử nghiệm.

### 3.6. Kiểm tra cấu hình và phiên bản

Trước khi restart, đối chiếu:

- `cluster.name`, `node.name`, `node.roles`.
- `discovery.seed_hosts` và địa chỉ transport.
- TLS certificates, keystore, truststore và quyền file.
- Plugin và plugin version trên node.
- JVM options, heap, system limits và bootstrap checks.
- `path.data` và `path.logs` giữ nguyên như cấu hình đã được phê duyệt.
- Phiên bản Elasticsearch và compatibility của plugin/client.

Không thay đổi `path.data` tùy tiện và không để hai node dùng chung data path. Không xóa hoặc sửa file bên trong data directory.

### 3.7. Không bootstrap lại cluster cũ

`cluster.initial_master_nodes` chỉ dùng khi tạo một cluster mới lần đầu. Sau khi cluster bootstrap thành công, setting này phải được gỡ khỏi cấu hình và không được thêm lại khi:

- Restart một node.
- Rolling restart.
- Full-cluster restart.
- Cho node mới gia nhập cluster hiện hữu.

Nếu đặt lại setting này khi restart, có nguy cơ tạo cluster mới độc lập thay vì khôi phục cluster cũ. Hãy dùng `discovery.seed_hosts` để node tìm các master-eligible nodes hiện hữu; không thực hiện bootstrap lần đầu thêm lần nữa.

### 3.8. Chuẩn bị workload và dịch vụ phụ thuộc

Trước maintenance:

- Thông báo cửa sổ bảo trì cho các ứng dụng phụ thuộc.
- Kiểm tra load balancer/client retry và connection pool.
- Dừng hoặc giảm ingest không thiết yếu nếu cần.
- Xác định các tác vụ ML/datafeed, transform, snapshot, ILM hoặc task dài hạn đang chạy.
- Xác nhận queue phía ứng dụng đủ khả năng giữ dữ liệu trong thời gian gián đoạn.
- Ghi lại tiêu chí rollback và người có quyền quyết định dừng maintenance.

Với Machine Learning, có thể dùng upgrade mode hoặc dừng datafeeds/đóng jobs theo yêu cầu vận hành. Đây là bước tùy chọn và phụ thuộc tính năng/giấy phép đang dùng.

## 4. Rolling restart từng node

### 4.1. Hiểu setting allocation trong thời gian bảo trì

Khi một data node rời cluster, Elasticsearch có thể tạo replica thay thế trên node khác sau khoảng delayed allocation. Setting `index.unassigned.node_left.delayed_timeout` mặc định là một phút. Nếu node chỉ tạm dừng để restart, việc tạo replica mới rồi lại chuyển dữ liệu về node cũ là I/O không cần thiết.

Trước khi dừng node, giới hạn allocation trong tương lai ở primary shards:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "primaries"
  }
}
```

`primaries` cho phép allocation primary shards nhưng ngăn việc phân bổ replica mới trong thời gian bảo trì. Setting này:

- Chỉ ảnh hưởng các allocation mới; không tự di chuyển hay unassign shard đang chạy.
- Không ngăn local primary shard recovery khi node khởi động lại và allocation ID của shard phù hợp với cluster state.
- Là dynamic cluster setting, không cần restart cluster để thay đổi.

Không để setting này tồn tại sau maintenance. Khi hoàn tất một node, khôi phục allocation về mặc định bằng cách xóa persistent override:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": null
  }
}
```

Nếu cluster có transient override hoặc cấu hình khác từ automation, kiểm tra toàn bộ effective settings trước khi kết luận allocation đã được bật lại.

### 4.2. Quy trình cho một node

Lặp lại quy trình sau cho từng node, không chạy đồng thời trên nhiều node:

**Bước 1 — Xác nhận điều kiện trước khi dừng**

- Cluster vẫn có elected master.
- Master voting configuration còn quorum nếu node sắp dừng là master-eligible.
- Primary shards vẫn active.
- Node còn lại có capacity và shard copies phù hợp.
- Không có recovery bất thường hoặc cluster-state tasks đang ùn tắc.

**Bước 2 — Tạm hạn chế replica allocation**

Chạy request `cluster.routing.allocation.enable: primaries` ở mục 4.1. Có thể kiểm tra lại:

```http
GET /_cluster/settings?flat_settings=true&include_defaults=true
```

**Bước 3 — Giảm workload và flush nếu phù hợp**

Có thể tiếp tục indexing trong rolling restart. Tuy nhiên, nếu workload cho phép, dừng ingest không thiết yếu và flush để recovery sau restart nhanh hơn:

```http
POST /_flush
```

Flush là bước tối ưu thời gian recovery, không phải snapshot backup và không thay thế backup.

**Bước 4 — Dừng đúng một node**

Trên Linux dùng systemd:

```bash
sudo systemctl stop elasticsearch.service
```

Với Docker, Kubernetes hoặc Elastic Cloud, dùng cơ chế quản lý của nền tảng tương ứng. Không xóa container volume, persistent volume hoặc data directory.

**Bước 5 — Thực hiện thay đổi đã lên kế hoạch**

Ví dụ: bảo trì OS, thay đổi cấu hình node, certificate hoặc phần cứng. Chỉ thay đổi các file/setting đã được kiểm tra; bảo đảm các node khác vẫn dùng cấu hình tương thích.

**Bước 6 — Khởi động node**

Trên Linux dùng systemd:

```bash
sudo systemctl start elasticsearch.service
```

Kiểm tra log để xác nhận node qua bootstrap checks, kết nối transport và gia nhập cluster hiện hữu. Dùng API:

```http
GET /_cat/nodes?v=true&h=name,ip,node.role,master,version
GET /_cluster/health?level=cluster
```

Node xuất hiện trong `_cat/nodes` là điều kiện cần, chưa đủ để kết luận shard recovery đã xong.

**Bước 7 — Bật lại allocation**

Khi node đã join và cluster state ổn định, xóa override:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": null
  }
}
```

Theo dõi shard recovery và cluster health:

```http
GET /_cluster/health?wait_for_status=green&wait_for_no_relocating_shards=true&timeout=10m
GET /_cat/shards?v=true
GET /_cat/recovery?v=true&active_only=true
GET /_cluster/pending_tasks
```

Nếu thiết kế cluster cố ý để replica unassigned hoặc cluster có trạng thái yellow đã được phê duyệt, tiêu chí hoàn tất phải ghi rõ ngoại lệ đó. Với cluster HA thông thường, chờ green và recovery ổn định trước khi tiếp tục.

**Bước 8 — Chờ voting configuration ổn định**

Nếu node vừa restart là master-eligible, chờ elected master cập nhật voting configuration sau khi node rời/nhập cluster. Không dừng master-eligible node tiếp theo chỉ vì node trước đã xuất hiện trong `_cat/nodes`.

**Bước 9 — Chuyển sang node kế tiếp**

Chỉ bắt đầu khi node vừa restart đã ổn định, shard allocation đạt tiêu chí, recovery không còn bất thường và master quorum còn nguyên. Lặp lại từ bước 1.

### 4.3. Thứ tự node trong rolling restart

Không có một thứ tự duy nhất cho mọi topology. Cần xem node roles và failure domains:

- Master-eligible nodes: duy trì quorum; restart từng node và chờ voting configuration ổn định sau mỗi lần.
- Data nodes: bảo đảm primary/replica copies còn đủ và node khác có capacity trong lúc một node vắng mặt.
- Ingest/coordinating nodes: có thể ảnh hưởng đến request routing, pipeline và load balancer; kiểm tra upstream routing trước khi dừng.
- Node có ML workloads: quyết định để job migrate sang node khác hay tạm dừng theo kế hoạch.

Trong cluster có dedicated master nodes, không restart nhiều master-eligible nodes cùng lúc. Data node restart không nhất thiết phải chờ cluster green ở mọi bước nếu đã có tiêu chí bảo trì được thiết kế, nhưng phải giữ primary availability và capacity phù hợp.

### 4.4. Kết thúc rolling restart

Sau node cuối cùng:

1. Xác nhận mọi node đã join đúng cluster UUID và version mong muốn.
2. Xác nhận `cluster.routing.allocation.enable` đã trở về mặc định.
3. Chờ primary/replica allocation và recovery đạt trạng thái mục tiêu.
4. Kiểm tra pending tasks và logs không còn lỗi lặp.
5. Kiểm tra ingest/search smoke tests.
6. Khôi phục workload, ML jobs/datafeeds và lịch automation đã tạm dừng.
7. Lưu lại version, thời gian, node đã restart và kết quả kiểm tra.

## 5. Full-cluster restart

### 5.1. Khi nào cần full-cluster restart?

Full restart phù hợp khi maintenance yêu cầu dừng tất cả node hoặc cấu hình không thể thay đổi theo rolling procedure. Trước khi chọn, xác nhận downtime được chấp thuận và ứng dụng có cách xử lý request trong thời gian Elasticsearch không hoạt động.

Nếu chỉ thay đổi dynamic setting, thường không cần restart. Nếu chỉ một node cần bảo trì và cluster đủ điều kiện, rolling restart giảm downtime và tránh toàn cluster mất khả năng phục vụ.

### 5.2. Trình tự full-cluster restart

**Bước 1 — Chốt maintenance window và dừng ingest**

- Tạm dừng producer hoặc chuyển request vào durable queue.
- Dừng indexing và các tác vụ ghi có thể tạo thêm load.
- Chờ các request đang chạy hoàn tất hoặc timeout có kiểm soát.
- Ghi lại baseline cluster state, node list và shard health.

**Bước 2 — Tạm hạn chế replica allocation**

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "primaries"
  }
}
```

Setting này giúp tránh việc cluster bắt đầu tạo replica mới khi data nodes lần lượt dừng, vì các node sắp được khởi động lại và có thể giữ local shard copies.

**Bước 3 — Flush**

Sau khi dừng indexing, thực hiện flush:

```http
POST /_flush
```

Flush có thể rút ngắn shard recovery sau restart. Nó không bảo đảm khôi phục sau mất toàn bộ dữ liệu và không thay thế snapshot.

**Bước 4 — Tạm dừng ML jobs/datafeeds nếu cần**

Nếu cluster chạy ML jobs/datafeeds, có thể tạm bật upgrade mode:

```http
POST /_ml/set_upgrade_mode?enabled=true
```

Sau khi cluster phục hồi, tắt upgrade mode:

```http
POST /_ml/set_upgrade_mode?enabled=false
```

Đây là bước tùy chọn. Với hệ thống không dùng ML, bỏ qua. Nếu chọn đóng jobs và dừng datafeeds để lưu model state chính xác, cần ghi lại danh sách jobs/datafeeds để mở lại sau restart.

**Bước 5 — Dừng tất cả Elasticsearch nodes**

Trên từng host Linux dùng systemd:

```bash
sudo systemctl stop elasticsearch.service
```

Thực hiện dừng trên tất cả node trong cluster. Nếu dùng container/orchestrator, dùng quy trình graceful shutdown của nền tảng. Không xóa data path hoặc persistent volumes.

**Bước 6 — Thực hiện thay đổi**

Áp dụng cấu hình/hạ tầng đã được phê duyệt. Kiểm tra file cấu hình và certificate trên tất cả node liên quan. Giữ nguyên cluster identity và data paths. Không thêm `cluster.initial_master_nodes` vào cấu hình restart.

**Bước 7 — Khởi động master-eligible nodes trước**

Nếu cluster có dedicated master nodes, khởi động các master-eligible nodes trước. Chờ chúng discovery lẫn nhau và bầu được elected master trước khi khởi động data nodes.

Trên Linux dùng systemd:

```bash
sudo systemctl start elasticsearch.service
```

Kiểm tra log và API sau khi master quorum hình thành:

```http
GET /_cat/master?v=true
GET /_cat/nodes?v=true&h=name,ip,node.role,master,version
GET /_cluster/health
```

Nếu không có dedicated master nodes, khởi động đủ master-eligible nodes theo topology để cluster hình thành lại. Không khởi động một nhóm node thiếu quorum rồi cố tạo cluster mới.

**Bước 8 — Khởi động data nodes và các role còn lại**

Sau khi elected master hoạt động, khởi động data nodes. Tiếp theo khởi động ingest/coordinating nodes hoặc các role chuyên biệt theo topology. Xác nhận node gia nhập cluster cũ và local shard copies bắt đầu recovery.

**Bước 9 — Chờ tất cả local primary shards phục hồi**

Trong lúc replica allocation vẫn bị hạn chế, cluster có thể khởi đầu red rồi chuyển yellow khi các primary shards có local copies đã được phục hồi. Chờ tất cả node tham gia và primary shards active trước khi bật replica allocation.

```http
GET /_cluster/health?level=cluster
GET /_cat/shards?v=true&h=index,shard,prirep,state,node
```

Không bật replica allocation quá sớm khi data nodes vẫn chưa join và local primary recovery chưa xong; điều đó có thể khiến Elasticsearch tạo replica copies mới rồi phải di chuyển lại khi các node có local copies xuất hiện.

**Bước 10 — Bật lại replica allocation**

Khi tất cả node đã join và primary shards đã phục hồi, xóa override:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": null
  }
}
```

Elasticsearch bắt đầu tạo replica copies còn thiếu và cân bằng shard theo allocation rules. Theo dõi:

```http
GET /_cat/health?v=true
GET /_cat/recovery?v=true&active_only=true
GET /_cluster/health?wait_for_status=green&wait_for_no_relocating_shards=true&timeout=30m
GET /_cluster/pending_tasks
```

Có thể resume indexing/searching khi mọi primary shards đã active và hệ thống đã đạt điều kiện an toàn đã định. Tuy nhiên, chờ green và recovery hoàn tất thường giúp cluster nhanh chóng trở lại mức redundancy đầy đủ.

**Bước 11 — Khôi phục dịch vụ phụ thuộc**

- Tắt ML upgrade mode nếu đã bật.
- Mở lại ML jobs/datafeeds nếu đã đóng.
- Khôi phục producer và ingest pipeline.
- Khôi phục scheduled tasks, transform hoặc automation đã tạm dừng.
- Kiểm tra load balancer, client connection pools và error rate.
- Chạy smoke tests rồi mới kết thúc maintenance window.

## 6. Kiểm tra sau khởi động

### 6.1. Xác nhận node gia nhập đúng cluster

Chạy:

```http
GET /
GET /_cat/master?v=true
GET /_cat/nodes?v=true&h=name,ip,node.role,master,version
```

Đối chiếu:

- `cluster_name` và `cluster_uuid` giống baseline trước maintenance.
- Elected master đã xuất hiện.
- Số node và node roles đúng với inventory.
- Các node dùng version mong muốn và plugin/configuration tương thích.
- Không có node join nhầm cluster hoặc node trùng tên bất thường.

Nếu cluster UUID khác baseline, dừng bước tiếp theo và điều tra discovery/data path. Cùng `cluster.name` không có nghĩa là cùng một cluster. Không xóa data path hoặc tạo cluster mới để xử lý nhanh.

### 6.2. Kiểm tra master và cluster coordination

```http
GET /_cat/master?v=true
GET /_cluster/pending_tasks
GET /_cluster/state?filter_path=cluster_name,master_node,metadata.cluster_coordination
```

Xác nhận có elected master và pending tasks không bị tồn đọng kéo dài. Sau khi master-eligible node join hoặc leave, chờ voting configuration ổn định trước khi kết thúc maintenance hoặc dừng node tiếp theo.

Nếu không có master:

- Kiểm tra log discovery/election trên các master-eligible nodes.
- Xác minh transport network, DNS, port và certificate.
- Xác nhận đủ voting quorum.
- Kiểm tra cấu hình seed hosts và cluster name.
- Không thêm lại `cluster.initial_master_nodes` cho cluster đã bootstrap.

### 6.3. Kiểm tra allocation setting

Đây là bước thường bị bỏ sót sau maintenance. Đọc effective settings:

```http
GET /_cluster/settings?flat_settings=true&include_defaults=true
```

Nếu `cluster.routing.allocation.enable` còn là `primaries`, replica allocation vẫn bị hạn chế. Xóa persistent override:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": null
  }
}
```

Sau đó kiểm tra lại settings để xác nhận giá trị effective trở về mặc định `all`. Nếu có transient override hoặc automation tự đặt lại setting, xử lý nguồn cấu hình đó trước.

### 6.4. Kiểm tra cluster health

```http
GET /_cluster/health?level=cluster
GET /_cluster/health?wait_for_status=green&wait_for_no_initializing_shards=true&wait_for_no_relocating_shards=true&timeout=30m
```

Các chỉ số cần đọc:

| Field | Điều cần xác nhận |
| --- | --- |
| `status` | Green nếu mọi shard copies đã assign; yellow nếu chỉ còn replica unassigned; red nếu có primary unassigned. |
| `number_of_nodes` | Đủ node theo topology. |
| `number_of_data_nodes` | Đủ data nodes theo từng tier. |
| `active_primary_shards` | Tất cả primary shards cần thiết đã active. |
| `active_shards` | Số shard copies active tăng về mức mong muốn. |
| `initializing_shards` | Giảm về 0 sau recovery. |
| `relocating_shards` | Giảm về 0 khi rebalance hoàn tất. |
| `unassigned_shards` | Bằng 0 hoặc có ngoại lệ được hiểu và chấp nhận. |
| `number_of_pending_tasks` | Không còn backlog bất thường. |

`wait_for_status=green` là cách chờ đến khi cluster đạt green hoặc timeout. Nó không tự sửa nguyên nhân unassigned. Nếu timeout, tiếp tục điều tra allocation thay vì lặp request vô hạn.

### 6.5. Kiểm tra shard allocation

```http
GET /_cat/shards?v=true&h=index,shard,prirep,state,node,unassigned.reason
GET /_cat/allocation?v=true&h=node,shards,disk.percent,disk.avail
```

Nếu có shard unassigned, dùng Allocation Explain cho đúng index/shard/role:

```http
GET /_cluster/allocation/explain
{
  "index": "orders",
  "shard": 0,
  "primary": false
}
```

Đọc `can_allocate`, `allocate_explanation` và các `deciders`. Các nguyên nhân thường gặp gồm allocation bị disable, disk watermark, awareness/filter, thiếu node ở tier phù hợp, giới hạn shard per node hoặc recovery failure.

Nếu primary unassigned, ưu tiên khôi phục local copy hoặc xử lý node/data path liên quan. Không force-allocate stale/empty primary chỉ để đổi health sang green.

### 6.6. Kiểm tra recovery

```http
GET /_cat/recovery?v=true&active_only=true
GET /orders/_recovery?human=true&detailed=true
```

Kiểm tra recovery:

- Có đang tiến triển hay bị kẹt ở một stage.
- Source/target node có đúng không.
- File bytes và translog operations có tiếp tục tăng không.
- Có recovery failure lặp lại không.
- Disk, network và CPU còn đủ cho recovery cùng workload ứng dụng không.

Không kết luận cluster đã hoàn tất maintenance chỉ vì tất cả node đã xuất hiện. Node có thể join nhưng shard vẫn đang initializing, relocating hoặc replica chưa in-sync.

### 6.7. Kiểm tra node resources và logs

```http
GET /_nodes/stats/jvm,fs,process,thread_pool,transport,indices
```

So sánh với baseline:

- JVM heap và garbage collection.
- Disk available, disk I/O và filesystem errors.
- CPU/process health.
- Thread pool queues và rejected tasks.
- Transport connections và network errors.
- Search/indexing throughput và latency.

Đọc Elasticsearch logs trên từng node để phát hiện bootstrap check failure, plugin load failure, TLS errors, transport connection failures, corrupted shard warnings hoặc repeated allocation failures.

### 6.8. Smoke test đọc/ghi

Chạy smoke test trên canary index riêng đã được dành cho kiểm tra vận hành. Không ghi document thử vào index nghiệp vụ tùy tiện.

Ví dụ nếu index `restart-smoke-009` chưa tồn tại:

```http
PUT /restart-smoke-009
{
  "mappings": {
    "properties": {
      "check_id": {
        "type": "keyword"
      },
      "checked_at": {
        "type": "date"
      }
    }
  }
}
```

Ghi, đọc và search:

```http
PUT /restart-smoke-009/_doc/probe-1?refresh=wait_for
{
  "check_id": "post-restart",
  "checked_at": "2026-11-29T14:00:00Z"
}

GET /restart-smoke-009/_doc/probe-1

GET /restart-smoke-009/_search
{
  "query": {
    "term": {
      "check_id": "post-restart"
    }
  }
}
```

Kết thúc test, xóa index canary sau khi xác nhận đúng tên:

```http
DELETE /restart-smoke-009
```

Ngoài API test, xác nhận ứng dụng thật có thể kết nối qua load balancer, TLS/authentication hoạt động, ingest/search không có error spike và client retry không tạo duplicate nghiệp vụ.

### 6.9. Khôi phục workload theo từng nhóm

Không mở lại toàn bộ producer, batch jobs và ML tasks cùng lúc nếu cluster vừa trải qua recovery lớn. Khôi phục theo từng nhóm:

1. Bật lại ingest quan trọng và theo dõi indexing latency/rejections.
2. Bật lại search traffic và theo dõi search latency/rejections.
3. Mở lại scheduled jobs, transforms, datafeeds và ML workloads.
4. Theo dõi shard relocation, pending tasks, disk và heap.
5. Xác nhận error rate và backlog của upstream queue trở lại bình thường.

Nếu cluster chưa green nhưng tất cả primary shards đã active, chỉ resume workload khi runbook cho phép và ứng dụng chấp nhận mức redundancy giảm trong thời gian recovery.

## 7. Troubleshooting sau restart

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Không bầu được master | Thiếu voting quorum, transport network lỗi hoặc master nodes không discovery được nhau | Kiểm tra voting configuration, logs, seed hosts, DNS, port và TLS. |
| Node không join cluster | Sai cluster name, sai discovery, certificate/transport lỗi hoặc data path không đúng | So sánh cấu hình và cluster UUID; dừng node sai cấu hình, điều tra trước khi cho join lại. |
| Node tạo cluster UUID mới | Bootstrap nhầm cluster hoặc cấu hình `cluster.initial_master_nodes` bị thêm lại | Dừng node bị bootstrap nhầm, bảo toàn data path, khôi phục cấu hình cluster hiện hữu và xác minh UUID. |
| Cluster red sau startup | Một hoặc nhiều primary shards chưa được phục hồi | Kiểm tra local shard copies, node logs và Allocation Explain; không xóa shard data. |
| Cluster yellow kéo dài | Replica allocation còn disable, delayed allocation, thiếu node hoặc disk watermark | Kiểm tra effective cluster settings, allocation deciders và disk. |
| Replica không được phân bổ | `cluster.routing.allocation.enable` còn `primaries`/`none` hoặc node không đáp ứng rules | Xóa override về null khi phù hợp, sửa filter/awareness/capacity. |
| Recovery chậm | Disk/network hạn chế, shard lớn hoặc nhiều recovery đồng thời | Theo dõi CAT Recovery, disk, CPU và network trước khi thay recovery limits. |
| Bootstrap check thất bại | Host/system/JVM settings không đáp ứng production checks | Sửa file descriptors, memory map, network/discovery hoặc system settings theo log. |
| Plugin không load | Plugin version không tương thích hoặc thiếu trên node | Cài đúng plugin/version trên các node liên quan rồi restart theo quy trình. |
| TLS handshake thất bại | Certificate hết hạn, SAN/CA sai hoặc keystore khác nhau | Kiểm tra certificate chain, hostname, thời hạn và quyền file. |
| Pending tasks tăng liên tục | Cluster state update chậm, master quá tải hoặc nhiều allocation changes | Kiểm tra master resources, task backlog và allocation churn. |
| Cluster green nhưng ứng dụng lỗi | Load balancer, credentials, TLS, endpoint hoặc client pool chưa phục hồi | Chạy application-level smoke tests và kiểm tra log/client retry. |
| Node vượt low watermark | Disk gần đầy khiến startup/allocation chậm hoặc bị chặn | Giải phóng/mở rộng disk và xác minh allocation; không nâng watermark để che lỗi. |

### 7.1. Nếu allocation vẫn bị disable

Kiểm tra:

```http
GET /_cluster/settings?flat_settings=true&include_defaults=true
```

Nếu setting bị giữ ở `primaries`, khôi phục:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": null
  }
}
```

Sau đó theo dõi shard recovery. Không chỉ dựa vào cluster health ngay sau khi bật setting; allocation cần thời gian để hoàn tất.

### 7.2. Nếu cluster không có elected master

Không tiếp tục restart các node còn lại và không tạo cluster mới. Kiểm tra:

- Bao nhiêu master-eligible nodes đang chạy.
- Voting configuration cần bao nhiêu phiếu.
- Node có cùng cluster UUID và cluster name không.
- Transport addresses có resolve và kết nối được không.
- Log có báo `master not discovered`, election failure hoặc cluster UUID mismatch không.

Khôi phục đủ master-eligible nodes thuộc cluster cũ và xử lý lỗi network/configuration. Không thêm `cluster.initial_master_nodes` hoặc xóa data directory để ép bầu master.

### 7.3. Nếu primary shard chưa phục hồi

Kiểm tra shard state và allocation explanation:

```http
GET /_cat/shards?v=true&h=index,shard,prirep,state,node,unassigned.reason
GET /_cluster/allocation/explain
{
  "index": "orders",
  "shard": 0,
  "primary": true
}
```

Xác minh node cũ có thể trở lại và giữ local shard copy hợp lệ hay không. Nếu không còn in-sync copy, ưu tiên snapshot restore theo quy trình đã kiểm chứng. Force allocate stale/empty primary là thao tác chấp nhận mất dữ liệu, không phải bước troubleshooting mặc định.

## 8. Thực hành: runbook restart trên cluster lab

Lab dùng cluster Elasticsearch self-managed có ba master-eligible/data nodes hoặc một topology tương đương. Các lệnh dừng/khởi động service phải chạy trên đúng host lab. Không thực hiện trên production hoặc cluster dùng chung.

### 8.1. Ghi baseline

```http
GET /
GET /_cat/nodes?v=true&h=name,ip,node.role,master,version
GET /_cat/master?v=true
GET /_cluster/health?level=cluster
GET /_cat/shards?v=true&h=index,shard,prirep,state,node
GET /_cluster/pending_tasks
```

Ghi cluster UUID, node names, node roles, elected master, cluster health và shard allocation. Chỉ bắt đầu khi cluster ổn định và có đủ master quorum.

### 8.2. Rolling restart một data node

**1. Xác định node data cần restart** bằng `_cat/nodes` và `_cat/shards`. Xác nhận primary shards vẫn có bản sao active trên node khác.

**2. Tạm dừng replica allocation:**

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "primaries"
  }
}
```

**3. Flush nếu muốn giảm recovery work:**

```http
POST /_flush
```

**4. Dừng đúng node trên host lab:**

```bash
sudo systemctl stop elasticsearch.service
```

**5. Khởi động lại node:**

```bash
sudo systemctl start elasticsearch.service
```

**6. Xác nhận node đã join:**

```http
GET /_cat/nodes?v=true&h=name,ip,node.role,master,version
GET /_cluster/health?level=cluster
```

**7. Bật lại allocation:**

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": null
  }
}
```

**8. Chờ cluster ổn định:**

```http
GET /_cluster/health?wait_for_status=green&wait_for_no_relocating_shards=true&timeout=10m
GET /_cat/recovery?v=true&active_only=true
GET /_cluster/pending_tasks
```

Nếu node là master-eligible, kiểm tra elected master và chờ voting configuration cập nhật trước khi lặp lại. Chỉ sau đó mới restart node kế tiếp.

### 8.3. Full-cluster restart trong lab

**1. Ghi lại baseline** như bước 8.1 và xác nhận snapshot/recovery readiness.

**2. Tạm dừng indexing và hạn chế replica allocation:**

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "primaries"
  }
}

POST /_flush
```

**3. Dừng Elasticsearch trên tất cả node lab:**

```bash
sudo systemctl stop elasticsearch.service
```

Chạy trên từng host trong cluster lab. Không xóa data path hoặc volume.

**4. Khởi động master-eligible nodes trước** nếu topology có dedicated masters:

```bash
sudo systemctl start elasticsearch.service
```

Chờ elected master hình thành:

```http
GET /_cat/master?v=true
GET /_cat/nodes?v=true
```

**5. Khởi động data nodes và các role còn lại.** Xác nhận mọi node gia nhập cluster cũ và local primary shards bắt đầu recovery.

**6. Chờ tất cả primary shards active** trong khi replica allocation vẫn bị hạn chế:

```http
GET /_cluster/health?level=cluster
GET /_cat/shards?v=true&h=index,shard,prirep,state,node
```

**7. Bật lại replica allocation:**

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": null
  }
}
```

**8. Chờ green và kiểm tra recovery:**

```http
GET /_cluster/health?wait_for_status=green&wait_for_no_initializing_shards=true&wait_for_no_relocating_shards=true&timeout=30m
GET /_cat/recovery?v=true&active_only=true
GET /_cluster/pending_tasks
```

**9. Chạy smoke test** bằng canary index, sau đó khôi phục producer và workload.

### 8.4. Tiêu chí pass của lab

- Cluster UUID trước và sau restart giống nhau.
- Tất cả node đã gia nhập cluster đúng role/version.
- Có elected master và master quorum hoạt động.
- `cluster.routing.allocation.enable` đã trở về mặc định.
- Không có primary shard unassigned.
- Replica shards đã phục hồi theo cấu hình.
- Cluster đạt health mong muốn, thường là green.
- Read/write/search smoke tests thành công.
- Không có pending tasks hoặc recovery failures bất thường.

## 9. Checklist trước, trong và sau maintenance

### Trước restart

1. Đã xác định rolling hay full-cluster restart và lý do lựa chọn chưa?
2. Maintenance window, downtime và người phê duyệt đã rõ chưa?
3. Đã ghi cluster UUID, version, node roles và elected master chưa?
4. Cluster health và shard allocation có baseline rõ ràng không?
5. Master voting configuration có đủ quorum cho từng bước không?
6. Snapshot repository có snapshot gần đây và restore procedure đã được kiểm chứng chưa?
7. Disk usage có dưới low watermark và node còn lại đủ capacity không?
8. Plugin, TLS, JVM và discovery configuration có nhất quán không?
9. Có bảo đảm `cluster.initial_master_nodes` không được thêm lại khi restart cluster cũ không?
10. Producer, queue, ML jobs và scheduled tasks đã có kế hoạch chưa?

### Trong rolling restart

1. Chỉ một node được dừng tại một thời điểm chưa?
2. Replica allocation đã được hạn chế phù hợp chưa?
3. Node vừa dừng đã khởi động và join đúng cluster chưa?
4. Shard recovery và health đã đạt tiêu chí trước khi dừng node tiếp theo chưa?
5. Master voting configuration đã ổn định sau mỗi master-eligible node chưa?
6. Allocation setting đã được khôi phục trước bước tiếp theo chưa?

### Trong full-cluster restart

1. Indexing đã dừng và flush đã hoàn tất chưa?
2. Replica allocation đã được hạn chế trước khi dừng data nodes chưa?
3. Tất cả node đã dừng graceful chưa?
4. Dedicated master nodes đã khởi động và bầu master trước data nodes chưa?
5. Tất cả node đã join cluster UUID cũ chưa?
6. Local primary shards đã phục hồi trước khi bật replica allocation chưa?
7. Replica allocation đã được bật lại chưa?

### Sau restart

1. Cluster UUID, node roles và version có đúng baseline/kế hoạch không?
2. Elected master và pending tasks có ổn định không?
3. Allocation settings đã trở về mặc định chưa?
4. Không còn primary shard unassigned chứ?
5. Replica recovery và relocation đã hoàn tất hoặc có ngoại lệ được phê duyệt chưa?
6. Disk, heap, CPU, network và thread pools có bình thường không?
7. Read/write/search và ứng dụng thực tế có hoạt động không?
8. Producer, ML jobs/datafeeds và scheduled tasks đã được khôi phục chưa?
9. Error rate, latency và upstream backlog có trở về mức bình thường không?
10. Maintenance log và kết quả kiểm tra đã được lưu lại chưa?

## 10. Bài tập củng cố

1. **Chọn restart strategy:** đưa ra ba tình huống bảo trì và giải thích tình huống nào dùng rolling restart, tình huống nào cần full-cluster restart.
2. **Quorum:** với voting configuration có 3, 4 và 5 nodes, tính số node tối đa có thể unavailable cùng lúc mà cluster vẫn có quorum.
3. **Allocation:** giải thích vì sao đặt `cluster.routing.allocation.enable` thành `primaries` trước khi restart và vì sao phải khôi phục setting sau đó.
4. **Rolling lab:** restart từng node một trong cluster lab, ghi lại cluster health, master và recovery giữa các lần.
5. **Full restart:** dừng toàn cluster, khởi động dedicated master nodes trước rồi data nodes, quan sát red → yellow → green.
6. **Bootstrap:** giải thích vì sao không thêm `cluster.initial_master_nodes` khi restart cluster đã bootstrap.
7. **Startup checks:** lập danh sách API cần chạy để xác nhận cluster UUID, elected master, nodes, shards, recovery và pending tasks.
8. **Disk watermark:** mô phỏng node không đủ disk để nhận shard allocation; dùng CAT Allocation và Allocation Explain để tìm nguyên nhân.
9. **Application smoke test:** thiết kế canary index và kiểm tra create/get/search/delete sau restart.
10. **Incident runbook:** viết quy trình dừng maintenance khi node không join, quorum mất hoặc primary shard không phục hồi.

**Tiêu chí hoàn thành:** người học chọn được loại restart phù hợp, duy trì quorum trong rolling restart, khởi động full cluster theo đúng trình tự, khôi phục replica allocation và xác nhận cluster/application hoạt động qua các kiểm tra sau startup.

## 11. Tài liệu tham khảo chính thức

- [Elastic — Full Cluster restart and rolling restart procedures](https://www.elastic.co/docs/deploy-manage/maintenance/start-stop-services/full-cluster-restart-rolling-restart-procedures)
- [Elastic — Quorum-based decision making](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/modules-discovery-quorums)
- [Elastic — Important Elasticsearch settings](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/important-settings-configuration)
- [Elastic — Cluster-level shard allocation and routing settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cluster-level-shard-allocation-routing-settings)
- [Elastic — Shard allocation, relocation, and recovery](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery)
- [Elastic — Get cluster health API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-health)
- [Elastic — Get shard recovery information API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-recovery)
- [Elastic — Diagnose unassigned shards](https://www.elastic.co/docs/troubleshoot/elasticsearch/diagnose-unassigned-shards)
- [Elastic — Snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore)

Các bước restart ở đây mô tả Elasticsearch self-managed. Với Elastic Cloud hoặc Kubernetes/operator-managed deployments, dùng quy trình rolling/full restart của nền tảng quản lý tương ứng. Tên API, default và trạng thái hỗ trợ có thể thay đổi theo version; hãy xác nhận tài liệu của đúng phiên bản trước maintenance.

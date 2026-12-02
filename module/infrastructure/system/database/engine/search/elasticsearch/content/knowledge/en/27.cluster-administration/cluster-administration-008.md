# Thêm node, loại node và kế hoạch bảo trì

Elasticsearch cho phép mở rộng cluster bằng cách thêm node, phân vai trò chuyên biệt và tự cân bằng shard trên các node đủ điều kiện. Khi cần bảo trì hoặc loại node, quản trị viên phải kiểm soát shard relocation, quorum bầu master và sức chứa còn lại để cluster tiếp tục phục vụ an toàn.

Bài học thuộc chương **Quản trị cluster** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Phân biệt các vai trò node và chọn topology phù hợp.
2. Thêm node vào cluster đã hình thành bằng enrollment hoặc discovery.
3. Xác minh node mới tham gia đúng cluster và nhận đúng role.
4. Đánh giá capacity trước khi scale out hoặc loại node.
5. Drain shard khỏi data node bằng allocation filter.
6. Loại master-eligible node mà vẫn giữ quorum voting.
7. Thực hiện rolling restart, thay đổi role và full-cluster restart có kiểm soát.
8. Theo dõi recovery, allocation, health và xử lý các tình huống bảo trì thường gặp.

> Ví dụ cấu hình trong bài dành cho self-managed Elasticsearch 8.x/9.x. Elastic Cloud Hosted, ECE và ECK có cơ chế quản lý topology riêng; hãy thay đổi capacity qua deployment/operator thay vì tự sửa node trên máy chủ.

## 1. Node và cluster topology

Một Elasticsearch node là một tiến trình đang chạy. Nhiều node có cùng `cluster.name` và kết nối với nhau tạo thành cluster. Mỗi node có thể giữ một hoặc nhiều role; dù không có role chuyên biệt, mọi node vẫn có thể nhận request từ client và điều phối request tới các node giữ shard.

Thêm node thường nhằm một hoặc nhiều mục tiêu:

- Tăng CPU, RAM, disk hoặc I/O cho workload đang quá tải.
- Tăng khả năng chịu lỗi bằng cách phân tán shard và replica.
- Tách tải indexing, ingest, search coordination hoặc machine learning.
- Tách dữ liệu theo data tier và vòng đời.
- Thay phần cứng cũ, nâng cấp hệ điều hành hoặc bảo trì máy chủ.
- Tăng network throughput và giảm cạnh tranh tài nguyên giữa workload.

Elasticsearch tự cập nhật cluster state, phân bổ replica và cân bằng shard khi node tham gia hoặc rời cluster. Việc node xuất hiện trong `_cat/nodes` chưa có nghĩa là cluster đã hoàn tất recovery; cần theo dõi shard allocation và health đến khi ổn định.

### 1.1. Ví dụ topology

Một cluster production có thể tách vai trò như sau:

```mermaid
flowchart TB
    C["Ứng dụng / Kibana / API clients"] --> LB["Load balancer"]
    LB --> CO["Coordinating nodes"]
    CO --> D["Data tiers"]
    I["Ingest nodes"] --> D
    ML["ML / Transform nodes"] --> D
    M1["Master-eligible A"] <--> M2["Master-eligible B"]
    M2 <--> M3["Master-eligible C"]
    M3 <--> M1
    D --> H["Hot / Content"]
    D --> W["Warm"]
    D --> CL["Cold"]
    D --> F["Frozen"]
```

Sơ đồ thể hiện các nhóm vai trò logic; không phải mọi cluster đều cần từng nhóm node riêng. Cluster nhỏ có thể kết hợp nhiều role trên cùng node. Khi workload tăng, tách role giúp giới hạn cạnh tranh CPU, heap, disk và network.

### 1.2. Nguyên tắc mở rộng

- Thêm node có role đúng với bottleneck. Thêm data node không tự giải quyết vấn đề nếu nghẽn nằm ở ingest hoặc coordinating.
- Kiểm tra shard có thể chuyển sang node mới hay không. Allocation filters, tier preference, awareness và disk watermark có thể ngăn việc phân bổ.
- Chừa headroom cho node failure và recovery; đừng tính capacity chỉ theo trạng thái bình thường.
- Thêm node theo từng đợt có thể quan sát được. Để cluster hoàn tất relocation trước khi thêm nhiều node hoặc bắt đầu bảo trì tiếp theo.
- Không tăng số master-eligible node tùy tiện chỉ để tăng data capacity.

## 2. Các node role cần biết

Role được khai báo bằng `node.roles` trong `elasticsearch.yml`. Khi đặt danh sách này, node chỉ nhận đúng những role được liệt kê. Nếu không khai báo, Elasticsearch mặc định gán nhiều role như `master`, `data`, các data tier, `ingest`, `ml`, `remote_cluster_client` và `transform`.

Cluster cần ít nhất một node có role `master`, và cần `data_content` cùng `data_hot`, hoặc role tổng quát `data`. Một số tính năng cần thêm role tương ứng.

| Role | Nhiệm vụ | Khi nào tách riêng |
|---|---|---|
| `master` | Quản lý cluster state, node membership, index metadata và shard allocation | Cluster nhiều node hoặc cluster có workload nặng |
| `voting_only` | Tham gia quorum bầu master nhưng không được bầu làm elected master; luôn đi cùng `master` | Cần node tie-breaker |
| `data` | Giữ shard và phục vụ CRUD, search, aggregation trên mọi tier | Cluster đơn giản không dùng tier chuyên biệt |
| `data_content` | Lưu dữ liệu nội dung không cần di chuyển theo tuổi | Catalog, bài viết, hồ sơ |
| `data_hot` | Lưu dữ liệu time series mới, ingest và query thường xuyên | Logs, metrics mới |
| `data_warm` | Lưu dữ liệu cũ hơn, ít ghi hơn | Time series cần truy vấn nhưng ít cập nhật |
| `data_cold` | Lưu dữ liệu ít truy cập; có thể dùng regular index hoặc fully mounted searchable snapshot | Archive cần local data |
| `data_frozen` | Phục vụ partially mounted searchable snapshot qua shared cache | Archive rất lớn, query hiếm |
| `ingest` | Chạy ingest pipeline trước khi index | Parse/enrich workload lớn |
| `remote_cluster_client` | Tham gia kết nối remote cluster | Cross-cluster search/replication |
| `ml` | Chạy các chức năng machine learning | Anomaly detection và ML jobs |
| `transform` | Chạy transform tasks | Continuous/batch transforms |
| `node.roles: []` | Coordinating-only node, chỉ nhận và điều phối request | Cluster lớn cần offload coordination |

Mọi node đều có khả năng coordinating. Coordinating-only là một role cấu hình bằng danh sách rỗng, không phải role tên `coordinating`. Thêm quá nhiều coordinating-only node có thể tăng overhead cluster state vì elected master phải chờ acknowledgement từ mọi node.

### 2.1. Dedicated master-eligible node

Master node xử lý các tác vụ quản lý nhẹ nhưng rất quan trọng. Khi master bị quá tải bởi indexing/search hoặc workload khác, cluster có thể phản hồi chậm với thay đổi cluster state, tạo index, rollover và shard allocation.

Trong cluster lớn, nên tách ba dedicated master-eligible nodes:

```yaml
node.name: master-01
node.roles: [ master ]
```

Các node này vẫn có thể nhận và điều phối request nhưng không nên được dùng làm endpoint search/indexing chính. Dành CPU, RAM, heap và storage ổn định cho cluster metadata.

### 2.2. Voting-only node

Voting-only node tham gia bầu cử và commit cluster state nhưng không thể trở thành elected master. Có thể cấu hình một node tie-breaker chuyên biệt:

```yaml
node.name: master-voter-03
node.roles: [ master, voting_only ]
```

High availability cần ít nhất ba master-eligible nodes, trong đó ít nhất hai node không phải voting-only. Điều này cho phép cluster tiếp tục bầu master nếu một node gặp sự cố. Không dừng đồng thời một nửa hoặc nhiều hơn các node trong voting configuration.

### 2.3. Data tier và role tổng quát

Một node có thể thuộc nhiều tier. Ví dụ:

```yaml
node.name: data-hot-01
node.roles: [ data_content, data_hot ]
```

Để có data tier content và hot, phải bảo đảm cluster có role cần thiết trên các node. Với node chuyên biệt, có thể đặt `data_content` trên nhóm content và `data_hot` trên nhóm hot.

Không kết hợp role tổng quát `data` với role tier chuyên biệt trên cùng node nếu mục tiêu là ép node vào một tier cụ thể. Role `data` có độ ưu tiên bao phủ các tier chuyên biệt và có thể khiến node nhận shard ở nhiều tier hơn dự định.

### 2.4. Ingest, ML và coordinating-only

Dedicated ingest node:

```yaml
node.name: ingest-01
node.roles: [ ingest ]
```

Dedicated ML node:

```yaml
node.name: ml-01
node.roles: [ ml ]
```

Coordinating-only node:

```yaml
node.name: coord-01
node.roles: [ ]
```

Cross-cluster search/replication có thể cần `remote_cluster_client`. Nếu tự khai báo role, hãy cộng role cần thiết vào danh sách thay vì mặc định nghĩ rằng chúng vẫn được bật.

## 3. Thiết kế capacity trước khi thêm node

Thêm node không đảm bảo mọi shard sẽ chuyển đến node mới. Elasticsearch phải tuân theo các ràng buộc allocation và đánh giá tài nguyên còn lại.

Trước khi scale, đo:

- Disk sử dụng và tốc độ tăng dữ liệu theo từng tier.
- Heap, memory pressure, CPU và load average.
- Indexing throughput, search latency p95/p99.
- Số shard và kích thước shard trên mỗi node.
- Recovery bandwidth và network throughput.
- Số lượng replica, allocation awareness và allocation filters.
- Sức chứa còn lại nếu mất một node hoặc một availability zone.

### 3.1. Chọn node theo bottleneck

| Triệu chứng | Node/capacity cần xem xét | Điều cần kiểm tra |
|---|---|---|
| Disk hot tier tăng nhanh | Thêm `data_hot` hoặc điều chỉnh retention/rollover | Disk watermark, shard size, ingest rate |
| Search/aggregation CPU cao | Thêm data node phù hợp tier hoặc coordinating capacity | CPU, heap, query concurrency, shard fan-out |
| Ingest pipeline backlog | Thêm `ingest` node | Ingest processor time/failure, network, bulk size |
| Master publish/churn chậm | Kiểm tra dedicated master nodes | Heap, CPU, cluster state size, network |
| ML job tranh CPU với search | Thêm `ml` nodes | Model memory, job allocation, native memory |
| Transform backlog | Thêm `transform` capacity | Task concurrency, checkpoint time, search/index load |
| Client coordination quá tải | Cân nhắc coordinating-only node | Search reduce, response size, bulk coordination |

### 3.2. Shard allocation và headroom

Elasticsearch không đặt primary và replica của cùng shard trên một node. Shard copy (primary hoặc replica) chỉ được allocate nếu node mới thỏa tier, awareness, allocation filter, disk watermark và các ràng buộc khác. Nếu cluster chỉ có một node hoặc không có node khác đủ điều kiện, replica có thể tiếp tục unassigned.

Không chỉ kiểm tra tổng disk trống. Kiểm tra dung lượng trên từng node và tier, bởi shard relocation có thể bị chặn bởi disk watermark hoặc awareness. Cần đủ capacity để di chuyển shard khỏi node sắp bảo trì mà không đẩy node đích vượt high watermark.

### 3.3. Availability zone và rack awareness

Đặt master-eligible nodes và data nodes ở các failure domain độc lập khi hạ tầng cho phép. Dùng node attributes và shard allocation awareness để phân tán shard copies theo zone/rack.

Ví dụ node attribute:

```yaml
node.attr.zone: az-a
```

Cluster-level awareness:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone"
  }
}
```

Nếu một zone mất, forced awareness có thể giữ replica unassigned thay vì đặt cả primary và replica vào cùng zone còn lại. Điều này có thể làm cluster yellow nhưng bảo toàn mục tiêu phân tán failure domain. Đánh giá trade-off giữa availability và data-copy isolation trước khi dùng forced awareness.

## 4. Preflight trước khi thêm node

Với self-managed cluster, trước khi khởi động node mới:

1. Xác định bottleneck và role cần thêm.
2. Kiểm tra phiên bản Elasticsearch và plugin tương thích với cluster hiện tại.
3. Chọn `node.name` duy nhất; xác nhận `cluster.name` chính xác.
4. Chuẩn bị data path riêng, trống và có quyền truy cập đúng.
5. Kiểm tra DNS/IP và transport connectivity giữa node mới với master-eligible nodes.
6. Kiểm tra firewall cho transport port, thường là `9300`; HTTP API thường dùng `9200`.
7. Chuẩn bị certificate/CA hoặc enrollment token nếu security tự động được cấu hình.
8. Xác nhận `cluster.initial_master_nodes` không có trên node gia nhập cluster hiện tại.
9. Kiểm tra role list có đủ các role cần thiết cho cluster feature.
10. Ghi lại trạng thái `_cat/nodes`, `_cluster/health`, `_cat/shards` và voting configuration trước thay đổi.

Nếu cluster được quản lý bởi ECK, Elastic Cloud Hosted hoặc ECE, hãy thay đổi số lượng/instance type/tier thông qua operator hoặc deployment configuration. Không chạy enrollment thủ công bên ngoài cơ chế orchestration vì controller có thể ghi đè hoặc không quản lý node vừa thêm.

## 5. Thêm node vào cluster hiện có bằng enrollment token

Đây là cách thuận tiện cho self-managed cluster đã bật security auto-configuration.

### 5.1. Kiểm tra node hiện tại

Từ một node đang hoạt động, kiểm tra cluster:

```http
GET /
GET _cat/nodes?v
GET _cluster/health
```

Ghi lại `cluster_name`, node name và cluster UUID. Node mới phải tham gia đúng cluster UUID; các cluster đã hình thành độc lập không thể merge lại bằng cách đổi `cluster.name`.

### 5.2. Tạo enrollment token

Trên một node đang thuộc cluster, tạo token dành cho node mới:

```bash
bin/elasticsearch-create-enrollment-token -s node
```

Trên Windows, công cụ nằm trong thư mục `bin` của bản cài đặt; dùng executable tương ứng với nền tảng.

Token enrollment có thời hạn ngắn (mặc định 30 phút). Tạo token riêng cho mỗi node và bảo vệ token như secret. Không ghi token vào ticket, shell history dùng chung hoặc log.

### 5.3. Khởi động node mới

Đặt tên cluster và role mong muốn trong `elasticsearch.yml` trước khi start. Ví dụ một data hot node:

```yaml
cluster.name: prod-search
node.name: data-hot-04
node.roles: [ data_hot ]
```

Khởi động Elasticsearch với enrollment token:

```bash
bin/elasticsearch --enrollment-token <enrollment-token>
```

Enrollment process cấu hình thông tin cần thiết để node kết nối bảo mật với cluster. Nếu cài bằng RPM/DEB, công cụ `elasticsearch-reconfigure-node` có thể hỗ trợ cấu hình enrollment.

Không cấu hình `cluster.initial_master_nodes` trên node này. Setting đó chỉ dùng khi bootstrap một cluster hoàn toàn mới, không dùng để gia nhập cluster đã hình thành.

### 5.4. Xác minh node đã gia nhập

Từ cluster hiện tại:

```http
GET _cat/nodes?v
GET _cat/nodes?h=name,ip,roles,master
GET _cluster/health
GET _cat/recovery?v&active_only=true
```

Kiểm tra:

- Node mới xuất hiện với tên/IP đúng.
- Role đúng với mục tiêu.
- Cluster UUID không đổi.
- Node không tạo cluster độc lập.
- Shard được phân bổ theo tier/awareness dự kiến.
- Recovery hoàn tất và cluster trở lại trạng thái mong đợi.

## 6. Thêm node bằng discovery settings

Với môi trường dùng certificate và transport security tự quản lý, có thể cấu hình discovery thủ công. Ví dụ:

```yaml
cluster.name: prod-search
node.name: data-warm-04
node.roles: [ data_warm ]

discovery.seed_hosts:
  - master-01.internal:9300
  - master-02.internal:9300
  - master-03.internal:9300
```

`discovery.seed_hosts` chứa địa chỉ master-eligible nodes để node mới tìm cluster. Đây không phải danh sách toàn bộ data nodes. DNS có thể phân giải một hostname thành nhiều địa chỉ.

Đảm bảo transport TLS trust và certificate phù hợp với cluster; không tắt certificate verification để “sửa nhanh” lỗi join. Node phải dùng cùng `cluster.name` và kết nối được tới transport endpoint của các master-eligible nodes.

### 6.1. Không bootstrap nhầm cluster mới

`cluster.initial_master_nodes` chỉ dùng trong lần bootstrap đầu tiên của một cluster mới. Sau khi cluster đã hình thành, loại setting này khỏi cấu hình và không đặt lại cho node gia nhập hoặc node restart.

Nếu một node vô tình tự bootstrap thành cluster độc lập, Elasticsearch không thể merge cluster UUID đó vào cluster hiện tại. Dừng node, xác minh nó không chứa dữ liệu duy nhất cần giữ, sau đó làm theo quy trình rebuild node với data path sạch và cấu hình discovery đúng. Không xóa data path trước khi xác minh nguồn gốc và giá trị dữ liệu.

### 6.2. Cấu hình discovery trên các node hiện có

Sau khi thêm node vào self-managed cluster, cập nhật `discovery.seed_hosts` trên các node để chúng có thể tìm master-eligible nodes khi restart. Giữ danh sách ổn định và dùng hostname/IP có thể phân giải từ mọi node.

Không thay đổi `cluster.initial_master_nodes` để “thêm” node. Việc thay đổi voting configuration do Elasticsearch điều phối khi node master-eligible join thành công.

## 7. Theo dõi shard relocation sau khi scale out

Khi node mới tham gia, master có thể phân bổ replica và rebalance shard. Quá trình này sử dụng disk I/O, network, CPU và recovery threads; search/index latency có thể tăng trong thời gian relocation.

Các API hữu ích:

```http
GET _cluster/health
GET _cat/nodes?v
GET _cat/allocation?v
GET _cat/shards?v
GET _cat/recovery?v&active_only=true
```

Nếu shard không được allocate, dùng Allocation Explain:

```http
POST _cluster/allocation/explain
{
  "index": "orders-2026.11",
  "shard": 0,
  "primary": false
}
```

Response giải thích vì sao shard chưa thể allocate vào node cụ thể, ví dụ disk watermark, tier mismatch, awareness, allocation filter hoặc shard limit.

Không tăng `node_concurrent_recoveries` một cách tùy tiện để đẩy nhanh scale-out. Giá trị mặc định thường phù hợp; tăng concurrency có thể làm recovery tranh tài nguyên với indexing/search mà không rút ngắn đáng kể tổng thời gian. Theo dõi recovery và workload thực tế trước khi thay đổi.

## 8. Loại data node an toàn

Khi loại một data node còn hoạt động, hãy di chuyển toàn bộ shard ra khỏi node trước khi dừng tiến trình. Việc tắt node ngay có thể khiến primary/replica phải recovery qua network, tăng tải và kéo dài thời gian cluster ở trạng thái thiếu redundancy.

### 8.1. Kiểm tra node cần loại

Liệt kê node và shard:

```http
GET _cat/nodes?v
GET _cat/shards?v
GET _cluster/health
```

Xác định chính xác `node.name`, role, shard count và dung lượng đang dùng. Nếu node chỉ có role `master`, `ingest`, `ml` hoặc coordinating-only và không giữ shard data, có thể bỏ qua bước drain shard; vẫn phải xử lý quorum nếu node có role `master`.

### 8.2. Exclude node khỏi shard allocation

Nếu có thể dừng indexing trong thời gian ngắn, flush trước để recovery dễ hơn:

```http
POST /_flush
```

Sau đó đặt allocation filter để Elasticsearch không tiếp tục đặt shard mới lên node cần loại và bắt đầu chuyển shard hiện tại sang node khác:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.exclude._name": "data-hot-04"
  }
}
```

Thay `data-hot-04` bằng node name thực tế. Nếu đã có allocation exclude cho node khác, hãy giữ lại các giá trị hiện hành và chỉ bổ sung node cần loại; không ghi đè nhầm policy đang được vận hành.

`cluster.routing.allocation.exclude._name` là một filter dạng chuỗi. Nếu phải loại nhiều node, giữ tất cả node name cần exclude trong cùng giá trị phân tách bằng dấu phẩy, ví dụ `data-hot-03,data-hot-04`.

Theo dõi relocation:

```http
GET _cat/shards?v
GET _cat/recovery?v&active_only=true
GET _cat/allocation?v
```

Chỉ dừng node sau khi không còn shard nào được allocate trên node đó và cluster còn đủ capacity. Nếu shard không di chuyển, dùng `_cluster/allocation/explain` để tìm lý do; có thể thiếu disk, tier, replica target hoặc bị ràng buộc bởi awareness.

### 8.3. Dừng node và gỡ allocation filter

Khi node đã trống shard, dừng Elasticsearch bằng cơ chế service/process phù hợp với hệ điều hành:

```bash
sudo systemctl stop elasticsearch
```

Xác minh cluster health và node count:

```http
GET _cat/nodes?v
GET _cluster/health
GET _cat/shards?v
```

Sau khi node đã rời cluster, xóa allocation exclusion để các node khác được phép nhận shard trong tương lai:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.exclude._name": null
  }
}
```

Chỉ đặt giá trị về `null` nếu filter này chỉ phục vụ lần decommission vừa hoàn tất. Nếu trước đó có nhiều node bị exclude, khôi phục danh sách exclude còn hiệu lực thay vì xóa toàn bộ filter đang phục vụ kế hoạch khác.

Không xóa data path của node đã loại cho tới khi quy trình retention/backup và quyết định tái sử dụng máy chủ được phê duyệt. Nếu cần tái sử dụng node với role mới, đọc phần repurpose trước khi thay đổi role.

## 9. Master-eligible nodes và voting quorum

Master-eligible nodes tham gia voting configuration. Một quyết định cluster cần đa số phiếu, tức nhiều hơn một nửa số node trong voting configuration. Nếu không đủ quorum, cluster không thể bầu master mới hoặc commit cluster state update.

### 9.1. Kiểm tra voting configuration

Xem voting configuration đã commit:

```http
GET _cluster/state?filter_path=metadata.cluster_coordination.last_committed_config

GET _cluster/state?filter_path=metadata.cluster_coordination.voting_config_exclusions

GET _cat/nodes?v
```

Voting configuration không nhất thiết giống toàn bộ master-eligible nodes đang online. Sau khi node join/leave, Elasticsearch cần thời gian và một vòng voting để điều chỉnh cấu hình. Chờ điều chỉnh hoàn tất trước khi tiếp tục loại node master-eligible khác.

Mặc định `cluster.auto_shrink_voting_configuration` là `true`; Elasticsearch tự thu gọn voting configuration trong những điều kiện phù hợp khi cluster có ít nhất ba master-eligible nodes. Nếu setting này bị tắt, quản trị viên phải chủ động xử lý node đã rời bằng voting exclusions API.

### 9.2. Nguyên tắc loại master node

- Giữ ít nhất ba master-eligible nodes cho HA, trong đó ít nhất hai node không phải voting-only.
- Không dừng đồng thời một nửa hoặc nhiều hơn voting configuration.
- Loại master-eligible node từng node một nếu có thể; đợi voting configuration ổn định giữa các lần.
- Nên giữ số master-eligible node nhỏ và ổn định; tăng/giảm data capacity chủ yếu bằng master-ineligible nodes.
- Nếu chỉ còn hai master-eligible nodes, cả hai đều cần thiết để duy trì tiến trình cluster state. Muốn loại một node phải dùng voting exclusion trước.

Loại một trong hai node sẽ để lại cluster chỉ có một master-eligible node, không còn khả năng chịu lỗi master. Chỉ thực hiện nếu đó là thay đổi topology có chủ đích và có kế hoạch bổ sung master-eligible nodes trở lại.

### 9.3. Khi nào cần voting configuration exclusion?

Voting exclusion chỉ cần khi loại ít nhất một nửa số master-eligible nodes trong một khoảng thời gian ngắn. Không cần cho master-ineligible node hoặc khi loại ít hơn một nửa số master-eligible nodes.

Ví dụ thêm node vào exclusion list:

```http
POST _cluster/voting_config_exclusions?node_names=master-03&timeout=1m
```

API chỉ trả thành công sau khi Elasticsearch xác nhận node đã được loại khỏi voting configuration. Nếu API timeout hoặc trả lỗi, không giả định node đã được loại; kiểm tra voting configuration và retry theo trạng thái thực tế.

Một node trong exclusion list vẫn hoạt động bình thường cho tới khi dừng. Nếu node đang là elected master, nó sẽ nhường vai trò cho master-eligible node khác còn trong voting configuration khi có thể.

Sau khi node đã dừng và được loại khỏi cluster, xóa exclusion:

```http
DELETE _cluster/voting_config_exclusions
```

Exclusion list là cấu hình tồn tại trong cluster state và có giới hạn số lượng. Cluster bình thường không nên giữ các exclusion đã hết mục đích. Nếu chỉ dùng exclusion tạm thời và không loại node vĩnh viễn, có thể xóa bằng `wait_for_removal=false` sau khi đã xác nhận node vẫn cần được tham gia voting configuration trong tương lai.

Lệnh xóa exclusion tạm thời:

```http
DELETE _cluster/voting_config_exclusions?wait_for_removal=false
```

## 10. Rolling restart cho bảo trì từng node

Rolling restart dừng và khởi động lại từng node một, giữ các node còn lại phục vụ cluster. Đây là phương án thường dùng khi thay đổi hệ điều hành, cấu hình node hoặc thực hiện bảo trì theo từng máy.

### 10.1. Preflight trước mỗi node

- Cluster không ở trạng thái red; hiểu rõ mọi shard unassigned trước khi bắt đầu.
- Voting quorum vẫn đủ sau khi dừng node dự kiến.
- Các data node còn lại có đủ capacity và replica đang active.
- Disk usage dưới low watermark; node vượt low watermark có thể restart chậm.
- Không có shard relocation/recovery bất thường hoặc snapshot đang gây tải cao.
- Đã xác nhận phiên bản, plugin, certificate và cấu hình node sau bảo trì.
- Có monitoring và quyền truy cập để xác minh node quay lại.

Không bảo trì đồng thời nhiều node chỉ vì chúng nằm trong cùng rack hoặc cùng nhóm role. Đặc biệt, không dừng một nửa hoặc nhiều hơn voting configuration cùng lúc.

### 10.2. Tạm dừng replica allocation

Khi restart data node, có thể tạm thời chỉ cho phép primary shard allocation để tránh Elasticsearch bắt đầu tạo replica thay thế trong lúc node sắp quay lại:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "primaries"
  }
}
```

Thiết lập này chỉ ảnh hưởng các allocation mới. Nó không hủy shard đang được allocate và không ngăn local primary shard recovery trên node vừa restart. Không dùng `none` nếu không có lý do rất cụ thể; nó chặn mọi loại allocation mới.

Ghi lại giá trị allocation trước khi thay đổi. Nếu cluster đã có override do một maintenance khác, phối hợp với owner của thay đổi đó và khôi phục đúng giá trị ban đầu thay vì mặc định xóa override.

Nếu workload cho phép, tạm dừng indexing không thiết yếu và flush:

```http
POST /_flush
```

### 10.3. Restart một node

Dừng đúng một node:

```bash
sudo systemctl stop elasticsearch.service
```

Thực hiện bảo trì, sau đó khởi động node:

```bash
sudo systemctl start elasticsearch.service
```

Xác nhận node đã join cluster:

```http
GET _cat/nodes?v
GET _cluster/health
GET _cat/recovery?v&active_only=true
```

Không chuyển sang node tiếp theo khi node hiện tại chưa gia nhập cluster và recovery chưa đạt trạng thái mong đợi.

### 10.4. Bật lại allocation và chờ cluster ổn định

Sau khi node đã join và local primary recovery hoàn tất, xóa override allocation để khôi phục hành vi mặc định:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": null
  }
}
```

Chờ replica allocation hoàn tất. Theo dõi:

```http
GET _cluster/health
GET _cat/recovery?v&active_only=true
GET _cat/shards?v
```

Chỉ tiếp tục bảo trì node kế tiếp khi cluster đã ổn định theo SLO và redundancy mong đợi. Nếu cluster có replica, thường chờ green trước khi tiếp tục. Sau khi hoàn thành, xác nhận setting allocation đã được xóa và indexing/search workload hoạt động bình thường.

### 10.5. Rolling restart master node

Khi restart master-eligible node, ưu tiên bảo đảm quorum. Nếu có ba master-eligible nodes, chỉ dừng một node tại một thời điểm và chờ node quay lại, voting configuration ổn định trước khi tiếp tục.

Dedicated master nodes nên được restart theo trình tự riêng với data nodes. Không restart nhiều master-eligible nodes cùng lúc nếu điều đó khiến cluster mất đa số phiếu.

## 11. Full-cluster restart

Full-cluster restart chỉ dùng khi tất cả node phải dừng, ví dụ bảo trì hạ tầng chung hoặc thay đổi không thể triển khai rolling. Cluster sẽ không phục vụ trong thời gian toàn bộ node offline.

Trình tự tổng quát:

1. Lập change window và thông báo downtime.
2. Dừng indexing và các workload có thể ghi; thực hiện flush.
3. Tạm dừng replica allocation bằng `cluster.routing.allocation.enable: primaries`.
4. Dừng toàn bộ node theo kế hoạch.
5. Khởi động dedicated master-eligible nodes trước.
6. Chờ quorum, elected master và cluster formation.
7. Khởi động data nodes và các node còn lại.
8. Chờ local primary shard recovery; cluster thường chuyển từ red sang yellow.
9. Khôi phục allocation mặc định bằng cách xóa setting `cluster.routing.allocation.enable`.
10. Chờ replica recovery và trạng thái green trước khi khôi phục đầy đủ indexing/search traffic.

Kiểm tra cluster trong quá trình khởi động:

```http
GET _cat/nodes?v
GET _cat/health?v
GET _cat/recovery?v
GET _cluster/health
```

Không đặt lại `cluster.initial_master_nodes` trong full-cluster restart. Cluster đã bootstrap phải tiếp tục sử dụng cluster metadata và voting configuration hiện có. Setting bootstrap chỉ dành cho lần tạo cluster mới.

Nếu cluster có ML jobs/datafeeds, cần quyết định tạm dừng, dùng upgrade mode hoặc để chúng tự khôi phục tùy workload và subscription. Không bỏ qua các task này nếu chúng chiếm tài nguyên lớn hoặc có yêu cầu continuity riêng.

## 12. Thay đổi role và repurpose node

`node.roles` là static setting; thay đổi role cần restart node. Tuy nhiên, đổi role không chỉ là sửa YAML.

Data node giữ shard data trên `path.data`. Master-eligible node giữ index metadata và cluster metadata. Khi một node khởi động với role không còn phù hợp với dữ liệu đang có trên data path, Elasticsearch có thể từ chối khởi động để tránh nhập nhầm dữ liệu.

### 12.1. Từ data node thành node không giữ data

Trước tiên, dùng allocation filter để chuyển toàn bộ shard khỏi node. Chỉ sau khi node không còn shard mới được thay đổi role và restart.

Ví dụ thay node data thành ingest-only:

```yaml
node.name: ingest-04
node.roles: [ ingest ]
```

Nếu node vẫn còn shard data trên data path, nó có thể không khởi động với role mới. Đối với chuyển đổi phức tạp, cách an toàn thường là tạo node mới với data path trống và role mong muốn, rồi loại node cũ theo quy trình drain.

### 12.2. Từ node có master role thành node không còn master

Master-eligible nodes giữ index metadata và cluster-wide metadata trên data path. Khi bỏ cả `master` và `data`, node có thể từ chối start nếu còn index metadata. Không tái sử dụng data path cũ một cách tùy tiện.

Nếu cần repurpose, hãy làm theo quy trình chính thức và dùng `elasticsearch-node repurpose` chỉ khi đã hiểu chính xác dữ liệu công cụ sẽ xóa. Phương án đơn giản hơn là thêm một node mới với role cần thiết và data path trống, sau đó retire node cũ.

### 12.3. Thay node bằng node mới

Kịch bản thay data node:

1. Thêm node mới có cùng tier/role và đủ capacity.
2. Xác nhận node mới gia nhập đúng cluster.
3. Chờ Elasticsearch allocate/rebalance shard lên node mới.
4. Exclude node cũ khỏi allocation.
5. Chờ tất cả shard rời node cũ.
6. Dừng node cũ và xác minh cluster health.
7. Xóa allocation exclusion sau khi node cũ đã rời cluster.

Kịch bản thay master node:

1. Thêm master-eligible node mới và chờ voting configuration cập nhật.
2. Kiểm tra số phiếu và quorum sau khi thêm.
3. Nếu loại node cũ cần voting exclusion, thực hiện và chờ API xác nhận.
4. Dừng node cũ.
5. Kiểm tra voting configuration, cluster state và master election.
6. Xóa voting exclusion khi node cũ đã rời cluster.

Không copy nguyên `path.data` từ node cũ sang node mới để “thay thế” node. Cluster quản lý node identity, shard allocation và metadata; hãy để Elasticsearch phục hồi/di chuyển shard theo cơ chế được hỗ trợ.

## 13. Kế hoạch bảo trì theo change window

Một kế hoạch bảo trì tốt phải có điều kiện bắt đầu, trình tự thao tác, tiêu chí dừng và điều kiện kết thúc. Không chỉ ghi lệnh restart; cần xác định cluster sẽ chịu được node nào mất, shard nào cần di chuyển và ai xác nhận hệ thống đã phục hồi.

### 13.1. Trước change window

- Chốt mục tiêu: thêm node, loại node, đổi role, restart hay thay phần cứng.
- Xác định chính xác node name, persistent node ID, role, tier, zone và shard đang giữ.
- Ghi nhận baseline: cluster health, node count, master, voting config, shard count, disk, heap và recovery.
- Xác nhận replica coverage, allocation awareness và khả năng chịu lỗi trong lúc bảo trì.
- Kiểm tra snapshot/backup gần nhất và khả năng restore theo RPO/RTO.
- Xác nhận repository, network, certificate, plugin và phiên bản.
- Kiểm tra disk watermark, shard relocation, pending tasks và các tác vụ đang chạy.
- Chuẩn bị lệnh rollback, người trực vận hành và tiêu chí dừng change.

### 13.2. Trong change window

1. Chỉ thực hiện một thay đổi topology có thể quan sát tại một thời điểm.
2. Nếu loại data node, drain shard bằng allocation filter trước khi stop.
3. Nếu restart data node, tạm dừng replica allocation theo runbook rolling restart.
4. Nếu thay master-eligible node, bảo đảm quorum và voting configuration trước khi stop.
5. Thực hiện thay đổi phần cứng/cấu hình rồi start node.
6. Xác nhận node đã join đúng cluster, đúng role và đúng zone.
7. Khôi phục allocation settings đã thay đổi.
8. Chờ shard recovery và health ổn định trước bước tiếp theo.

### 13.3. Sau change window

- Xác nhận node count, node roles, elected master và voting configuration.
- Kiểm tra shard không còn unassigned ngoài các trường hợp đã chấp nhận.
- Kiểm tra allocation filters, `cluster.routing.allocation.enable` và voting exclusions đã được dọn đúng.
- Kiểm tra indexing/search throughput, latency và error rate.
- Kiểm tra disk usage, heap, CPU, network và recovery activity.
- Cập nhật inventory/topology/runbook để phản ánh node mới hoặc node đã loại.
- Ghi lại sự cố, thời gian recovery và điều chỉnh capacity nếu cần.

## 14. API quan sát và chẩn đoán cluster

Nhóm API sau hữu ích trong quá trình scale và maintenance.

| Mục tiêu | API |
|---|---|
| Danh sách node và role | `GET _cat/nodes?v` |
| Cluster health | `GET _cluster/health` |
| Master hiện tại | `GET _cat/master?v` |
| Shard theo node/index | `GET _cat/shards?v` |
| Disk và shard allocation | `GET _cat/allocation?v` |
| Recovery đang chạy | `GET _cat/recovery?v&active_only=true` |
| Allocation explain | `POST _cluster/allocation/explain` |
| Node stats | `GET _nodes/stats` |
| Pending cluster tasks | `GET _cluster/pending_tasks` |
| Voting configuration | `GET _cluster/state?filter_path=metadata.cluster_coordination.last_committed_config` |
| Voting exclusions | `GET _cluster/state?filter_path=metadata.cluster_coordination.voting_config_exclusions` |

### 14.1. Kiểm tra node và master

```http
GET _cat/nodes?v
GET _cat/master?v
GET _cluster/health?pretty
```

Đối chiếu node name, IP, role, heap, RAM và CPU. Nếu node mới có mặt nhưng cluster state không ổn định, xem elected master và log discovery trên node đó.

### 14.2. Kiểm tra disk và shard distribution

```http
GET _cat/allocation?v
GET _cat/shards?v
GET _cluster/stats
```

Đừng chỉ nhìn số shard. So sánh disk bytes, shard sizes, tier, primary/replica placement và node load. Số shard bằng nhau không có nghĩa là tải bằng nhau nếu shard có kích thước hoặc indexing load khác nhau.

### 14.3. Allocation explain

```http
POST _cluster/allocation/explain
{
  "index": "orders-2026.11",
  "shard": 0,
  "primary": false
}
```

Allocation Explain trả lý do shard không thể allocate hoặc không được chọn vào một node. Dùng API này trước khi thay đổi allocation settings; không xóa awareness/filter chỉ để ép shard chuyển nếu chưa hiểu mục đích của ràng buộc đó.

### 14.4. Pending tasks và node stats

```http
GET _cluster/pending_tasks
GET _nodes/stats/jvm,os,process,fs,thread_pool,transport,indices
```

Pending tasks tăng kéo dài có thể cho thấy elected master đang quá tải hoặc cluster state update chậm. Node stats giúp xác định CPU, heap, filesystem, transport và thread pool đang bị nghẽn ở đâu.

## 15. Sự cố thường gặp khi thêm, loại và bảo trì node

| Hiện tượng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Node không tìm thấy master | Sai seed hosts, DNS, firewall transport hoặc TLS | Kiểm tra `discovery.seed_hosts`, port 9300, certificate và log discovery |
| Join bị từ chối do cluster name | `cluster.name` không khớp | Đọc cấu hình node và cluster hiện tại |
| Node vô tình tạo cluster riêng | Dùng `cluster.initial_master_nodes` hoặc `discovery.type: single-node` sai mục đích | So sánh cluster UUID; dừng node và xử lý theo quy trình rebuild an toàn |
| Node join nhưng không nhận shard | Role/tier không khớp, allocation filter hoặc disk watermark | Kiểm tra `node.roles`, `_cat/allocation` và Allocation Explain |
| Shard không rời node cần loại | Thiếu capacity, awareness hoặc replica target | Đọc Allocation Explain; thêm capacity hoặc giải quyết constraint trước |
| Cluster mất master khi bảo trì | Dừng quá nhiều master-eligible nodes | Khôi phục đủ node để có quorum; không tiếp tục change |
| Voting exclusion API timeout | Cluster không thể commit voting config hoặc node không được xác định đúng | Kiểm tra committed voting config và trạng thái master |
| Node không start sau đổi role | Data path còn shard/index metadata không tương thích với role mới | Dùng node mới với data path trống hoặc quy trình repurpose chính thức |
| Cluster yellow sau rolling restart | Replica allocation đang tạm dừng hoặc recovery chưa xong | Xóa allocation override sau khi node join và theo dõi recovery |
| Cluster red sau restart | Primary shard chưa allocate hoặc node giữ primary chưa quay lại | Kiểm tra recovery, allocation explain và log |
| Disk node đích vượt watermark | Shard relocation dồn vào node không đủ dung lượng | Thêm capacity, giảm dữ liệu/retention hoặc điều chỉnh kế hoạch drain |
| Search latency tăng khi scale out | Recovery/rebalance cạnh tranh CPU, disk và network | Giảm tốc độ thay đổi, theo dõi recovery và workload |

### 15.1. Phân biệt node failure và planned removal

Khi node chết đột ngột, master phát hiện node rời cluster và bắt đầu xử lý shard theo replica/recovery policy. Khi planned removal, quản trị viên chủ động drain shard trước khi dừng tiến trình để giảm rủi ro và tải recovery.

Không dùng cùng một runbook cho hai tình huống. Với node đã mất hoàn toàn, không thể chờ drain shard từ node đó; phải kiểm tra primary/replica còn lại và allocation explain để khôi phục.

### 15.2. Nếu cluster mất quorum

Nếu không còn đa số phiếu, các node còn lại không thể tự ý commit cluster state. Khôi phục đủ master-eligible nodes từ voting configuration hoặc làm theo quy trình phục hồi cluster chính thức. Không tạo cluster mới với cùng data path để “lấy lại” dữ liệu và không bootstrap lại bằng `cluster.initial_master_nodes` trên cluster đã hình thành.

## 16. Nguyên tắc vận hành an toàn

- Giữ số master-eligible nodes nhỏ, cố định và phân tán qua failure domains.
- Tăng/giảm data capacity bằng master-ineligible nodes nếu không có lý do thay đổi quorum.
- Khai báo rõ `node.roles`; kiểm tra role bắt buộc khi dùng danh sách role tường minh.
- Không bootstrap lại cluster đã hình thành.
- Không copy data path của node này sang node khác.
- Drain shard trước khi loại data node còn hoạt động.
- Giữ quorum khi restart hoặc remove master-eligible nodes.
- Dùng voting exclusions khi thao tác loại ít nhất một nửa master-eligible nodes trong thời gian ngắn.
- Chờ recovery và voting configuration ổn định trước khi chuyển sang node tiếp theo.
- Gỡ các persistent cluster settings tạm thời sau khi bảo trì.
- Không tăng recovery concurrency hoặc tắt allocation rộng chỉ để rút ngắn change window.
- Dùng snapshot/restore và runbook được kiểm thử; không coi replica là bản backup.
- Với ECK/ECE/ECH, thay đổi topology bằng công cụ orchestration tương ứng.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Node trong Elasticsearch là gì?  
*Đáp án:* Một tiến trình Elasticsearch tham gia cluster và thực hiện một hoặc nhiều role.

**Câu 2.** `node.roles` có tác dụng gì?  
*Đáp án:* Chỉ định chính xác các role mà node được thực hiện; nếu khai báo, các role không liệt kê sẽ không được gán.

**Câu 3.** Cluster cần những role dữ liệu tối thiểu nào?  
*Đáp án:* Cần `master` và `data_content` cùng `data_hot`, hoặc role tổng quát `data`.

**Câu 4.** Coordinating-only node được cấu hình thế nào?  
*Đáp án:* Đặt `node.roles: []`; mọi node vốn đã có khả năng coordinating.

**Câu 5.** Cluster HA cần tối thiểu bao nhiêu master-eligible nodes?  
*Đáp án:* Ít nhất ba, trong đó ít nhất hai node không phải voting-only.

**Câu 6.** Vì sao không nên tăng master-eligible nodes mỗi khi tăng data capacity?  
*Đáp án:* Master nodes tham gia quorum và cluster state publication; thêm master không cần thiết làm topology/quorum phức tạp hơn.

**Câu 7.** `discovery.seed_hosts` dùng để làm gì?  
*Đáp án:* Cung cấp địa chỉ master-eligible nodes để node khám phá cluster.

**Câu 8.** `cluster.initial_master_nodes` có dùng cho node gia nhập cluster hiện có không?  
*Đáp án:* Không. Setting này chỉ dành cho bootstrap cluster mới và phải được loại bỏ sau khi cluster hình thành.

**Câu 9.** Vì sao không thể merge hai cluster đã bootstrap độc lập bằng cách đổi `cluster.name`?  
*Đáp án:* Cluster có cluster UUID và metadata riêng; Elasticsearch không hỗ trợ merge cluster đã hình thành.

**Câu 10.** Vì sao cần allocation exclude trước khi loại data node còn hoạt động?  
*Đáp án:* Để Elasticsearch di chuyển shard sang node khác trước khi tiến trình dừng, giảm rủi ro mất dữ liệu và recovery không cần thiết.

**Câu 11.** Khi nào cần voting configuration exclusion?  
*Đáp án:* Khi loại ít nhất một nửa master-eligible nodes trong một khoảng thời gian ngắn.

**Câu 12.** Vì sao phải chờ voting configuration cập nhật sau khi loại master node?  
*Đáp án:* Elasticsearch cần hoàn tất voting để bảo đảm quorum và khả năng commit cluster state cho các bước tiếp theo.

**Câu 13.** `cluster.routing.allocation.enable: primaries` làm gì trong rolling restart?  
*Đáp án:* Tạm ngăn allocation replica mới, nhưng vẫn cho phép primary allocation và local primary recovery.

**Câu 14.** Khi nào có thể tiếp tục restart node tiếp theo?  
*Đáp án:* Khi node trước đã join lại, shard recovery đạt trạng thái mong đợi, allocation được bật lại và cluster ổn định.

**Câu 15.** Vì sao đổi role của data node cần chuẩn bị data path?  
*Đáp án:* Data path còn shard/index metadata có thể khiến node từ chối khởi động khi role mới không còn tương thích.

**Câu 16.** Có nên copy `path.data` từ node cũ sang node mới để thay thế không?  
*Đáp án:* Không. Hãy để Elasticsearch quản lý shard relocation/recovery và node identity theo cơ chế cluster.

**Câu 17.** Khi cluster mất quorum, các node còn lại có thể tự bootstrap cluster mới để tiếp tục ghi không?  
*Đáp án:* Không. Cần khôi phục đủ voting nodes hoặc dùng quy trình phục hồi cluster chính thức.

## 18. Tài liệu tham khảo chính thức

1. [Add and remove Elasticsearch nodes — enrollment, shard evacuation và voting considerations](https://www.elastic.co/docs/deploy-manage/maintenance/add-and-remove-elasticsearch-nodes).
2. [Node roles — master, data tiers, ingest, ML, transform và coordinating-only](https://www.elastic.co/docs/deploy-manage/distributed-architecture/clusters-nodes-shards/node-roles).
3. [Discovery and cluster formation settings — seed hosts và initial master nodes](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/discovery-cluster-formation-settings).
4. [Voting configurations — quorum, HA và voting exclusions](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/modules-discovery-voting).
5. [Voting configuration exclusions API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-post-voting-config-exclusions).
6. [Rolling restart procedures — replica allocation, restart order và recovery](https://www.elastic.co/docs/deploy-manage/maintenance/start-stop-services/full-cluster-restart-rolling-restart-procedures).
7. [Cluster-level shard allocation and routing settings — allocation, recovery và rebalancing](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cluster-level-shard-allocation-routing-settings).
8. [Important self-managed settings — cluster bootstrap và production configuration](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/important-settings-configuration).
9. [Install a self-managed Elastic Stack — enroll additional nodes](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/tutorial-self-managed-install).

Đối chiếu tài liệu theo phiên bản Elasticsearch và loại deployment. Cấu hình self-managed không được áp dụng nguyên trạng cho ECK, ECE hoặc Elastic Cloud Hosted.

## 19. Kết luận vận hành

Thêm node là thao tác mở rộng capacity; loại node và bảo trì là thao tác thay đổi failure domain, shard placement và đôi khi cả voting quorum. Luôn xác định đúng role, kiểm tra capacity, quan sát recovery và chờ cluster ổn định trước khi chuyển sang bước kế tiếp.


# Runbook sự cố, bằng chứng chẩn đoán và cảnh báo có thể hành động

Khi Elasticsearch gặp sự cố, đội vận hành cần biết điều gì đang hỏng, phạm vi ảnh hưởng đến đâu, dữ liệu có còn an toàn không, ai chịu trách nhiệm xử lý và điều kiện nào cho phép mở lại dịch vụ. Một dashboard có nhiều biểu đồ hoặc một cảnh báo chỉ ghi “cluster unhealthy” chưa đủ để trả lời các câu hỏi đó.

Runbook tốt biến tín hiệu quan sát thành một quy trình có thể thực hiện và kiểm chứng. Mỗi cảnh báo cần mô tả triệu chứng, mức độ nghiêm trọng, phạm vi, bằng chứng ban đầu, người nhận và hành động đầu tiên. Mỗi lần xử lý cần giữ lại timeline, API response, log, cấu hình liên quan và kết quả sau thay đổi để người tiếp nhận có thể tiếp tục mà không phải tái tạo toàn bộ quá trình điều tra.

Bài học này tập trung vào vòng đời incident của Elasticsearch: chuẩn bị, phát hiện, phân loại, thu thập bằng chứng, giảm thiểu ảnh hưởng, khôi phục, xác nhận và cải tiến. Search slow log, indexing slow log và server log là các nguồn bằng chứng quan trọng; cách cấu hình và đọc chi tiết các loại log được trình bày riêng trong bài về nhật ký hệ thống.

## 1. Mục tiêu của quy trình xử lý sự cố

Một quy trình incident cần đạt năm mục tiêu:

1. **Phát hiện sớm:** nhận ra sự suy giảm trước khi người dùng bị ảnh hưởng diện rộng.
2. **Đánh giá đúng:** xác định cluster, node, index, shard, tenant và luồng nghiệp vụ bị tác động.
3. **Bảo toàn bằng chứng:** lưu dữ liệu chẩn đoán trước khi restart, reroute, thay setting hoặc xóa tài nguyên.
4. **Khôi phục có kiểm soát:** chọn hành động nhỏ nhất có thể khôi phục dịch vụ và không làm tăng nguy cơ mất dữ liệu.
5. **Ngăn tái diễn:** ghi nhận nguyên nhân gốc, khoảng trống cảnh báo, hành động khắc phục và chủ sở hữu.

Quy trình phải phân biệt sự cố về tính sẵn sàng, tính toàn vẹn dữ liệu, hiệu năng, khả năng ghi, bảo mật và backup. Một cluster đỏ do primary shard chưa được phân bổ cần cách xử lý khác với cluster xanh nhưng search p99 tăng cao. Không nên áp dụng một lệnh khắc phục chung cho mọi tình trạng.

## 2. Chuẩn bị trước khi có incident

Runbook chỉ hữu ích nếu người trực có thể truy cập và sử dụng nó khi hệ thống đang gặp lỗi. Hãy chuẩn bị trước các thông tin và quyền cần thiết.

### 2.1. Hồ sơ vận hành của cluster

Mỗi cluster production nên có hồ sơ tối thiểu:

| Thông tin | Nội dung cần lưu |
| --- | --- |
| Định danh | Cluster name, cluster UUID, environment, deployment ID và vùng triển khai |
| Phiên bản | Elasticsearch, Kibana, plugin, JDK/bundled JDK và client chính |
| Topology | Node name/ID, node roles, zone/rack, data tier và số node tối thiểu |
| Dữ liệu | Index/data stream quan trọng, alias, tenant, shard count và retention |
| Phụ thuộc | Gateway, ứng dụng ghi, ứng dụng đọc, ingest pipeline, message broker, object storage và DNS |
| SLO | Availability, search latency, indexing freshness và yêu cầu phục hồi |
| Backup | Repository, snapshot policy, recovery point gần nhất, RPO/RTO và người phụ trách |
| Truy cập | Endpoint, phương thức xác thực, CA/certificate và quy trình break-glass |
| Liên hệ | Service owner, on-call, platform team, security và escalation contact |

Không đặt password, API key hoặc private key trực tiếp trong runbook. Lưu reference đến secret manager hoặc quy trình lấy credential được kiểm soát. Runbook phải có bản sao có thể truy cập khi chính Kibana hoặc cluster đang được điều tra không hoạt động.

### 2.2. Chuẩn bị quyền chẩn đoán

Tạo danh tính riêng cho công việc monitoring và incident response. Cấp đủ quyền đọc các API cluster, node, index và task cần thiết; chỉ cấp quyền thay đổi cluster settings, reroute hoặc quản lý index cho người có trách nhiệm phù hợp.

Không dùng superuser cho dashboard, health check hoặc alert rule chạy nền. Với Elastic Alerting, các rule sử dụng API key để thực hiện các lần kiểm tra và chạy action; cần có quy trình theo dõi quyền và vòng đời API key của rule. Khi người sở hữu rule hoặc quyền nền thay đổi, kiểm tra rule execution để bảo đảm key vẫn hợp lệ.

### 2.3. Chuẩn bị bộ lệnh chỉ đọc

Người trực cần có sẵn nhóm API lấy trạng thái cơ bản. Các lệnh dưới đây là bước đầu, có thể chạy từ Kibana Dev Tools hoặc HTTP client đã xác thực:

```http
GET /
GET _cluster/health?filter_path=cluster_name,status,timed_out,number_of_nodes,number_of_data_nodes,active_primary_shards,active_shards,relocating_shards,initializing_shards,unassigned_shards,delayed_unassigned_shards
GET _cat/nodes?v&s=name
GET _cat/shards?v&h=index,shard,prirep,state,node,unassigned.reason&s=state
GET _cat/thread_pool?v&h=node_name,name,active,queue,rejected,completed
GET _cluster/pending_tasks
```

Các lệnh `GET` ở trên không thay đổi cluster state. CAT API được thiết kế để con người đọc và điều tra nhanh; automation nên ưu tiên API JSON như Cluster Health, Nodes Stats, Index Stats và Thread Pool Stats thay vì parse bảng CAT.

## 3. Phân loại mức độ nghiêm trọng

Severity nên phản ánh tác động đến dịch vụ và dữ liệu, không chỉ dựa trên một metric. Ví dụ, một cluster vàng có thể là trạng thái bình thường của môi trường một node không có replica, trong khi một primary shard unassigned trên index thanh toán có thể là sự cố nghiêm trọng.

| Mức | Mô tả | Ví dụ | Phản hồi |
| --- | --- | --- | --- |
| SEV-1 / Critical | Dịch vụ trọng yếu ngừng hoạt động hoặc có nguy cơ mất dữ liệu đáng kể | Cluster red làm mất primary shard của index trọng yếu; toàn bộ search/ingest thất bại; repository hoặc credential bị xâm nhập | Kích hoạt incident commander và đội chuyên trách ngay; cập nhật liên tục; bảo toàn bằng chứng và quyết định DR theo quy trình |
| SEV-2 / High | Một phần chức năng hoặc nhóm người dùng bị ảnh hưởng nghiêm trọng | Index quan trọng mất replica kéo dài; p99 vượt SLO; indexing liên tục bị reject; disk gần flood stage | On-call xử lý khẩn cấp, thông báo owner và theo dõi đến khi khôi phục |
| SEV-3 / Medium | Suy giảm có giới hạn, còn workaround và chưa có nguy cơ mất dữ liệu tức thời | Một node quá tải nhưng shard đã có bản sao; query nhóm ít dùng chậm; snapshot một policy lỗi nhưng còn recovery point hợp lệ | Giao người xử lý trong ca trực, theo dõi xu hướng và đặt thời hạn khắc phục |
| SEV-4 / Low | Cảnh báo sớm hoặc vấn đề không ảnh hưởng trực tiếp người dùng | Dung lượng tăng nhanh nhưng còn headroom; deprecation warning; một dashboard thiếu dữ liệu phụ | Tạo ticket, gắn owner và xử lý theo kế hoạch |

Mỗi tổ chức cần định nghĩa thời gian acknowledge, thời gian cập nhật, quyền tuyên bố incident và ngưỡng escalation theo lịch trực của mình. Các mức trong bảng là mẫu để xây dựng chính sách, không phải cam kết SLA mặc định của Elasticsearch.

## 4. Vòng đời một incident

```mermaid
flowchart TD
    A[Alert hoặc báo cáo người dùng] --> B[Validate tín hiệu và phạm vi]
    B --> C[Phân loại severity và chỉ định owner]
    C --> D[Thu thập bằng chứng ban đầu]
    D --> E[Đưa ra giả thuyết và kiểm tra]
    E --> F{Có ảnh hưởng dữ liệu hoặc dịch vụ đang tiếp diễn?}
    F -->|Có| G[Giảm thiểu theo runbook đã duyệt]
    F -->|Không| H[Tiếp tục điều tra có kiểm soát]
    G --> I[Xác minh trạng thái phục hồi]
    H --> I
    I --> J[Theo dõi ổn định và đóng incident]
    J --> K[Post-incident review và action items]
```

### 4.1. Acknowledge và xác nhận cảnh báo

Người nhận đầu tiên cần xác nhận alert có thật và đang ảnh hưởng đến cluster nào. Kiểm tra environment, cluster UUID, thời điểm, rule name, query window và nguồn dữ liệu của rule. Một alert có thể xuất phát từ metric cũ, collector bị mất kết nối hoặc rule execution thất bại.

Không đóng alert chỉ vì một lần kiểm tra hiện tại đã bình thường. Xem lịch sử trạng thái, khoảng thời gian điều kiện vi phạm và alert liên quan trong cùng thời điểm. Nếu alert là false positive, ghi rõ bằng chứng và tạo action để sửa rule hoặc dữ liệu đầu vào.

### 4.2. Chỉ định vai trò

Với SEV-1/SEV-2, nên phân tách các vai trò sau:

- **Incident commander:** điều phối, đặt ưu tiên, quyết định escalation và cập nhật trạng thái.
- **Technical lead:** điều tra Elasticsearch, đề xuất và thực hiện thay đổi kỹ thuật.
- **Communicator:** cập nhật cho ứng dụng, nghiệp vụ và các nhóm liên quan.
- **Scribe:** ghi timeline, lệnh đã chạy, bằng chứng, quyết định và kết quả.

Trong đội nhỏ, một người có thể kiêm nhiều vai trò, nhưng vẫn cần ghi rõ ai có quyền quyết định thao tác có rủi ro dữ liệu.

### 4.3. Giữ một timeline thống nhất

Ghi thời gian theo UTC hoặc một timezone thống nhất. Mỗi sự kiện nên có:

- Timestamp và người thực hiện.
- Triệu chứng hoặc alert ban đầu.
- Cluster/node/index/shard bị ảnh hưởng.
- API hoặc công cụ đã dùng, loại request và tham số quan trọng.
- Kết quả trước/sau thao tác.
- Quyết định, lý do, người phê duyệt và bước tiếp theo.

Không chỉ ghi “restart node” hoặc “reroute shard”. Ghi rõ node nào, shard nào, trạng thái trước đó, lý do chọn thao tác và kết quả kiểm chứng sau khi chạy.

## 5. Bằng chứng chẩn đoán cần thu thập

Bằng chứng cần đủ để tái dựng tình trạng tại thời điểm xảy ra sự cố. Thu thập càng sớm càng tốt trước khi restart node, xóa task, thay đổi setting hoặc reroute shard làm thay đổi trạng thái quan sát được.

### 5.1. Thông tin cluster và node

```http
GET /
GET _cluster/health?level=indices
GET _cluster/stats
GET _nodes?filter_path=nodes.*.name,nodes.*.roles,nodes.*.attributes,nodes.*.version,nodes.*.jvm
GET _nodes/stats/os,process,jvm,fs,thread_pool,indices,breaker
GET _cluster/pending_tasks
```

Lưu ý các điểm sau:

- Cluster UUID và phiên bản giúp xác nhận đúng môi trường và phát hiện node version mismatch.
- Node roles và attributes giúp hiểu shard có thể được phân bổ vào tier hoặc zone nào.
- Health ở `level=indices` giúp xác định index nào đóng góp vào trạng thái cluster.
- Node Stats cung cấp CPU/load, heap/GC, filesystem, thread pool, index metrics và breaker.
- Pending tasks giúp phát hiện cluster state update bị chậm hoặc xếp hàng.

### 5.2. Shard và allocation

```http
GET _cat/shards?v&h=index,shard,prirep,state,node,unassigned.reason&s=state
GET _cat/recovery?v&active_only=true
GET _cluster/allocation/explain
```

Nếu cần giải thích một shard cụ thể, truyền rõ index, shard và loại primary/replica:

```http
POST _cluster/allocation/explain
{
  "index": "orders-2026.11",
  "shard": 0,
  "primary": false
}
```

Allocation Explain cho biết các allocation deciders và lý do shard chưa được phân bổ hoặc chưa di chuyển. Hãy lưu toàn bộ response, bao gồm node allocation decisions, thay vì chỉ chép dòng `NO` đầu tiên.

### 5.3. Thread pool và task

```http
GET _cat/thread_pool?v&h=node_name,name,active,queue,rejected,completed
GET _tasks?detailed=true&human=true
GET _nodes/hot_threads
```

So sánh `queue`, `rejected`, `active` và `completed` theo node và theo thời gian. Một snapshot đơn lẻ có thể bỏ qua queue đã tăng rồi giảm. Với task chạy lâu, ghi task ID, action, node, running time và parent task ID nếu có.

Hot Threads là mẫu lấy tại thời điểm gọi API; chạy nhiều lần trong khoảng ngắn có thể giúp phân biệt CPU work kéo dài với một spike ngắn. Không diễn giải một stack trace đơn lẻ thành kết luận nguyên nhân gốc.

### 5.4. Index, mapping và workload

```http
GET _cat/indices?v&s=store.size:desc
GET orders-2026.11/_stats/indexing,search,merge,refresh,flush,store,segments
GET orders-2026.11/_mapping
GET orders-2026.11/_settings?flat_settings=true&include_defaults=true
```

Thu thập các thông tin liên quan đến document count, store size, indexing rate, search rate, merge, refresh, segment count, mapping và index settings. Nếu sự cố chỉ ảnh hưởng một index, so sánh nó với index tương tự đang hoạt động bình thường.

### 5.5. Log và telemetry ngoài Elasticsearch

Kết hợp các nguồn sau với API response:

- Server logs, deprecation logs, search/indexing slow logs và audit logs.
- Application logs, gateway access logs, distributed traces và request ID.
- Metrics của host/container: CPU throttling, memory limit, RSS, disk latency, IOPS, network drops và restart count.
- Metrics của storage, snapshot repository, message broker và hệ thống upstream.
- Lịch deploy, thay đổi cấu hình, rollover, ILM, snapshot, maintenance và certificate rotation.

Đối chiếu timestamp và timezone. Một thay đổi deployment ngay trước lúc latency tăng có thể là manh mối, nhưng cần xác minh bằng bằng chứng trước/sau.

## 6. Lưu và chia sẻ diagnostic bundle

Với sự cố phức tạp, có thể dùng Elasticsearch Support Diagnostic tool để thu thập snapshot thông tin cluster, phần lớn settings, node stats và log theo chế độ hỗ trợ. Công cụ này chủ yếu gọi các API GET và không thay đổi cluster state; tuy vậy, cluster có rất nhiều index có thể khiến một số truy vấn thống kê tốn thời gian hơn.

Trước khi chia sẻ diagnostic archive:

1. Xác nhận archive được tạo từ đúng cluster và khoảng thời gian.
2. Đọc diagnostic log để kiểm tra lỗi thu thập.
3. Xem xét metadata nhận diện host, IP, domain, tên index và thông tin nhạy cảm.
4. Chia sẻ qua kênh support được tổ chức phê duyệt; không tải archive lên diễn đàn công khai.
5. Giữ checksum, người thu thập, thời điểm và nơi lưu bằng chứng.

Nếu không dùng Support Diagnostic, lưu riêng API responses, log excerpts, dashboard exports và host metrics theo cùng incident ID. Bằng chứng nên được đặt trong vùng lưu trữ có phân quyền và retention rõ ràng.

## 7. Thiết kế cảnh báo có thể hành động

Một alert hữu ích phải trả lời được: điều kiện nào đã xảy ra, trên tài nguyên nào, trong bao lâu, ảnh hưởng đến ai, mức độ ra sao và người nhận cần làm gì đầu tiên.

### 7.1. Mẫu nội dung alert

Mỗi alert nên có các trường:

| Trường | Ví dụ |
| --- | --- |
| Tên | `prod-es-primary-shards-unassigned` |
| Severity | `SEV-1` hoặc `SEV-2` theo index impact |
| Environment | `production` |
| Cluster | `orders-prod` và cluster UUID |
| Resource | Index, shard, node, tenant hoặc data stream liên quan |
| Condition | `unassigned_primary_shards > 0` trong 2 lần kiểm tra liên tiếp |
| First seen / Last seen | Timestamp UTC và thời gian kéo dài |
| Impact | Search/indexing nào có thể thất bại hoặc bị suy giảm |
| Evidence | Link dashboard, query, allocation explain và log liên quan |
| First action | Runbook cụ thể và API chỉ đọc cần chạy đầu tiên |
| Owner / Escalation | Nhóm on-call và nhóm cần gọi tiếp |
| Recovery condition | Điều kiện rõ ràng để chuyển alert sang recovered |

Thông báo nên ngắn ở phần đầu, sau đó đính kèm chi tiết và link đến dashboard/runbook. Không gửi toàn bộ stack trace hoặc query source nhạy cảm vào kênh chat; hãy liên kết đến kho log có kiểm soát quyền truy cập.

### 7.2. Rule, alert và action

Trong Elastic Alerting, **rule** định nghĩa điều kiện và lịch đánh giá; **alert** biểu diễn trạng thái điều kiện; **action** gửi thông báo hoặc gọi tích hợp thông qua connector. Rule execution có thể thành công, cảnh báo hoặc thất bại. Một rule không chạy được do quyền, API key hoặc lỗi truy vấn cần tạo tín hiệu vận hành riêng; trạng thái “không có alert” không chứng minh cluster khỏe nếu rule đã ngừng chạy.

Các loại rule có sẵn phụ thuộc phiên bản, deployment và ứng dụng Kibana. Có thể dùng Observability threshold rules, Logs/Metrics rules, Elasticsearch query rules hoặc rule gắn với SLO. Xác nhận rule type phù hợp với nguồn dữ liệu và quyền của tài khoản chạy rule.

### 7.3. Alert flapping và maintenance window

Một điều kiện dao động quanh threshold có thể tạo chuỗi alert active/recovered liên tục. Dùng evaluation window, số lần vi phạm liên tiếp, recovery window hoặc flapping detection để giảm thông báo nhiễu. Không đặt khoảng chờ dài đến mức che mất sự cố nghiêm trọng.

Trong maintenance đã lên lịch, dùng maintenance window hoặc snooze đúng phạm vi và thời gian. Ghi người phê duyệt, change ID, start/end và rule bị ảnh hưởng. Tránh tắt rule vĩnh viễn để xử lý một đợt bảo trì ngắn.

### 7.4. Cảnh báo theo xu hướng và mức độ tác động

Ưu tiên tín hiệu phản ánh tác động người dùng và rủi ro dữ liệu:

- Search availability/error rate và p95/p99 latency.
- Indexing rejection, ingest lag và thời gian dữ liệu trở nên searchable.
- Unassigned primary/replica shards và node rời cluster.
- Disk free/headroom, flood-stage blocks và tốc độ tăng dung lượng.
- Heap sau GC, GC pause, CPU throttling và memory pressure.
- Thread pool queue/rejections, pending tasks và task duration.
- Snapshot success age, SLM failures và repository access errors.
- Audit/security events hoặc thay đổi cấu hình ngoài lịch được duyệt.

Một cảnh báo tốt thường kết hợp mức tuyệt đối, thời gian kéo dài, baseline và phạm vi tài nguyên. Ví dụ, disk còn 15% nhưng tăng 1% mỗi giờ có ý nghĩa khác với disk giữ ổn định ở 15% trên một node có dung lượng lớn.

## 8. Ma trận cảnh báo tham khảo

Các ngưỡng bên dưới chỉ là điểm khởi đầu để thiết kế rule. Hãy hiệu chỉnh theo SLO, kích thước cluster, workload, topology và đặc tính dữ liệu. Không áp dụng cùng một con số cho mọi deployment.

| Tín hiệu | Điều kiện cảnh báo gợi ý | Mức khởi đầu | Bằng chứng / hành động đầu tiên |
| --- | --- | --- | --- |
| Cluster red | Có unassigned primary shard kéo dài qua lần kiểm tra xác nhận | SEV-1 nếu index trọng yếu bị ảnh hưởng | Health, CAT shards, allocation explain; xác định primary và phạm vi dữ liệu |
| Cluster yellow | Replica unassigned kéo dài, vượt ngưỡng thời gian và ảnh hưởng đến fault tolerance | SEV-2/3 tùy index | Node availability, allocation explain, disk/tier/awareness |
| Node mất kết nối | Data node rời cluster hoặc restart bất thường | SEV-1/2 tùy số shard và zone | Node logs, host/container events, network và shard recovery |
| Search latency | p95/p99 vượt SLO trong nhiều cửa sổ đánh giá | SEV-2/3 | APM, query/slow log, tasks, thread pool và node stats |
| Search error rate | Timeout/rejection/5xx tăng vượt baseline | SEV-1/2 tùy tỷ lệ request lỗi | Gateway và application logs, shard failures, breaker, queue |
| Indexing rejection | Write rejections tăng liên tục hoặc ingest lag vượt SLO | SEV-2 | Bulk response, write queue, indexing pressure, pipeline và disk |
| Disk pressure | Dự báo chạm high/flood watermark trước thời gian xử lý | SEV-2/3 | FS stats, shard allocation, growth rate, retention và capacity |
| JVM pressure | Heap sau GC cao kéo dài kèm GC pause/latency | SEV-2/3 | JVM stats, GC logs, heap pools, request concurrency |
| Snapshot freshness | Không có snapshot thành công mới trong giới hạn RPO | SEV-1/2 theo dữ liệu | SLM status/history, repository access, shard failures và restore readiness |
| Rule execution failure | Rule không chạy hoặc action không gửi được qua nhiều lần | SEV-2/3 cho monitoring gap | Rule execution history, API key, privileges, connector status |

Không nên chỉ alert `cluster health != green`. Với cluster một node hoặc index cố ý không có replica, yellow có thể là trạng thái được thiết kế. Alert cần xét primary/replica, index quan trọng, thời gian kéo dài và khả năng chịu lỗi còn lại.

## 9. Runbook A: cluster red hoặc yellow

### Triệu chứng

Cluster health chuyển sang `red` hoặc `yellow`, unassigned shards tăng hoặc Kibana/ứng dụng báo lỗi đọc dữ liệu.

### Thu thập bằng chứng

```http
GET _cluster/health?level=indices
GET _cat/shards?v&h=index,shard,prirep,state,node,unassigned.reason&s=state
GET _cluster/allocation/explain
GET _cat/nodes?v
GET _cluster/pending_tasks
```

Xác định primary hay replica bị unassigned, index nào bị ảnh hưởng, shard đã từng được allocate chưa, node gần nhất giữ shard còn hoạt động không và allocation decider nào đang chặn.

### Kiểm tra nguyên nhân

- Node rời cluster do crash, restart, GC pause hoặc network partition.
- Disk watermark hoặc shard allocation filtering ngăn phân bổ.
- Awareness, tier preference hoặc node role không đáp ứng topology.
- Replica count lớn hơn số node/zone có thể nhận shard.
- Shard recovery thất bại hoặc dữ liệu shard không đọc được.
- Cluster state update đang chậm hoặc pending tasks tăng.

### Hành động

1. Nếu node chỉ tạm mất kết nối, khôi phục nguyên nhân host/network và theo dõi node rejoin cùng shard recovery.
2. Nếu allocation bị chặn bởi disk, giải phóng dung lượng an toàn hoặc bổ sung capacity; không xóa dữ liệu nghiệp vụ để làm xanh cluster khi chưa có phê duyệt.
3. Nếu allocation filter/tier sai, xác minh mục tiêu topology rồi sửa đúng setting đã xác định.
4. Nếu primary shard không thể phục hồi từ bản sao hiện có, đánh giá snapshot và quy trình DR.
5. Chỉ dùng reroute hoặc các thao tác force allocation sau khi đã hiểu trạng thái shard và rủi ro mất dữ liệu.

Không dùng `allocate_empty_primary` hoặc `allocate_stale_primary` như lệnh sửa lỗi thông thường. Các thao tác này có thể làm mất dữ liệu hoặc ghi đè bản shard mới nhất. Nếu buộc phải dùng, cần quyết định rõ chấp nhận mất dữ liệu, xác nhận snapshot/recovery options và có phê duyệt theo quy trình incident.

### Điều kiện phục hồi

- Primary shards của index trọng yếu đã started.
- Replica được phân bổ theo mục tiêu fault tolerance hoặc có exception được owner chấp thuận.
- Không còn shard failure mới và số unassigned shards ổn định.
- Query/read/write smoke test thành công.

## 10. Runbook B: search latency hoặc error rate tăng

### Triệu chứng

Search p95/p99 tăng, timeout hoặc 429/5xx tăng, trong khi cluster vẫn có thể đang xanh.

### Thu thập bằng chứng

```http
GET _cluster/health
GET _cat/thread_pool?v&h=node_name,name,active,queue,rejected,completed
GET _tasks?detailed=true&human=true
GET _nodes/stats/os,process,jvm,thread_pool,indices,breaker
GET _nodes/hot_threads
```

Nối request ID/trace ID từ ứng dụng với query log hoặc search slow log. Ghi query, index, user/service account, thời gian, `took`, shard count, timeout, partial result và response size nếu có.

### Phân loại

- **Queueing:** client latency cao nhưng thời gian xử lý query thấp; thread pool queue hoặc gateway queue tăng.
- **Query execution:** query phase chậm, CPU cao, aggregation nặng, shard fan-out lớn hoặc cache miss.
- **Fetch/response:** fetch phase chậm, nhiều hit, `_source` lớn hoặc network transfer cao.
- **Resource pressure:** heap/GC, disk I/O, CPU throttling hoặc network bão hòa.
- **Cluster coordination:** pending tasks, master instability hoặc node disconnect.

### Hành động

1. Xác định endpoint/query/index gây ảnh hưởng và phạm vi người dùng.
2. Nếu có một truy vấn bất thường, giới hạn hoặc tạm dừng caller theo cơ chế gateway/application đã thiết kế; tránh thay đổi toàn cluster khi chưa biết nguồn tải.
3. Giảm concurrency hoặc batch/aggregation workload ở caller nếu queue/rejection cho thấy backpressure.
4. Tối ưu query, routing, shard fan-out, sort và số hit sau khi có Profile/slow-log evidence.
5. Nếu một node là điểm nóng, xác minh shard distribution, node hardware và network trước khi di chuyển shard.
6. Theo dõi p95/p99, error rate, queue và throughput sau mỗi thay đổi.

### Điều kiện phục hồi

- Search error rate trở về baseline/SLO.
- p95/p99 đạt mục tiêu trong cửa sổ xác nhận.
- Thread pool queue/rejections không tiếp tục tăng.
- Các query nghiệp vụ trọng yếu trả kết quả đúng, không chỉ trả HTTP 200.

## 11. Runbook C: indexing chậm, reject hoặc ingest lag

### Triệu chứng

Bulk API latency tăng, item bị reject, write thread pool queue tăng hoặc dữ liệu mới chưa xuất hiện trong search trong giới hạn freshness.

### Thu thập bằng chứng

```http
GET _cat/thread_pool?v&h=node_name,name,active,queue,rejected,completed
GET _nodes/stats/indices,indexing_pressure,thread_pool,jvm,fs,process
GET _cat/recovery?v&active_only=true
GET _cluster/health
```

Ở tầng ứng dụng, lưu Bulk response theo từng item: status, error type, index, document ID và số lần retry. Không chỉ lưu tổng thời gian request vì Bulk API có thể thành công một phần.

### Kiểm tra nguyên nhân

- Bulk batch quá lớn hoặc số request đồng thời vượt khả năng node.
- Mapping explosion, dynamic field hoặc document parse lỗi.
- Ingest pipeline chậm, gọi processor tốn CPU hoặc phụ thuộc ngoài bị chậm.
- Refresh/merge, translog, replica hoặc recovery tạo thêm I/O.
- Disk watermark, heap pressure hoặc indexing pressure.
- Retry không có backoff tạo vòng lặp làm tăng tải.

### Hành động

1. Giữ lại item errors và phân biệt lỗi dữ liệu không retry được với lỗi quá tải có thể retry.
2. Áp dụng exponential backoff có jitter cho 429/rejected execution; giới hạn số lần retry và đưa item lỗi vĩnh viễn vào dead-letter/reconciliation flow.
3. Điều chỉnh bulk size và concurrency từng bước theo throughput cùng rejection rate.
4. Sửa mapping hoặc ingest pipeline sau khi tái hiện lỗi trên dữ liệu mẫu.
5. Nếu merge/recovery hoặc disk là nút thắt, xử lý capacity và lịch workload trước khi tăng tốc ghi.
6. Xác nhận event/source offset đã được xử lý để tránh mất hoặc ghi trùng dữ liệu.

### Điều kiện phục hồi

- Rejection rate về mức bình thường.
- Ingest lag giảm và nằm trong freshness SLO.
- Dead-letter queue có owner và không tăng không kiểm soát.
- Đối chiếu source event count với dữ liệu đã index không phát hiện khoảng trống chưa xử lý.

## 12. Runbook D: disk pressure và flood-stage block

### Triệu chứng

Disk free giảm, allocation warning xuất hiện hoặc index bị đặt `read_only_allow_delete` khi flood-stage watermark bị vượt.

### Thu thập bằng chứng

```http
GET _nodes/stats/fs
GET _cat/allocation?v
GET _cat/shards?v&s=store:desc
GET _cluster/health
GET */_settings?flat_settings=true&filter_path=*.settings.index.blocks.*
```

Ghi lại disk usage theo từng node và mount, shard size, tốc độ tăng dữ liệu, index lifecycle, snapshot repository và các file log trên host. So sánh disk usage của hệ điều hành với `store.size` của Elasticsearch vì chúng không phải cùng một đại lượng.

### Hành động

1. Xác định node và filesystem gần watermark, tính thời gian còn lại trước khi chạm ngưỡng.
2. Kiểm tra ILM/retention và dữ liệu có thể xóa theo chính sách đã được phê duyệt.
3. Bổ sung disk hoặc data node phù hợp với tier; kiểm tra allocation awareness và shard placement.
4. Giảm tốc độ ingest hoặc tạm dừng workload tạo dữ liệu nếu cần bảo vệ node.
5. Sau khi disk giảm xuống dưới ngưỡng tự động gỡ block theo điều kiện của phiên bản, xác nhận index block đã được xóa.
6. Chỉ gỡ block thủ công sau khi đã xác nhận đủ headroom và nguyên nhân disk pressure được giải quyết.

Không xóa file segment, translog hoặc blob trong snapshot repository bằng thao tác filesystem thủ công. Không xóa index theo wildcard để giải phóng dung lượng khi chưa kiểm tra phạm vi và chủ sở hữu dữ liệu.

### Điều kiện phục hồi

- Mọi node có headroom đủ để xử lý tăng trưởng và shard recovery.
- Không còn index block ngoài dự kiến.
- Allocation và merge hoạt động bình thường.
- Dự báo dung lượng cho thấy có đủ thời gian trước đợt tăng tải tiếp theo.

## 13. Runbook E: heap, GC và memory pressure

### Triệu chứng

Heap sau GC duy trì cao, GC pause tăng, node rời cluster, request timeout hoặc container bị OOM-kill.

### Thu thập bằng chứng

```http
GET _nodes/stats/jvm,process,os,breaker,thread_pool
GET _cat/nodes?v&h=name,heap.percent,ram.percent,cpu,load_1m
GET _tasks?detailed=true&human=true
```

Lưu GC logs, container/cgroup memory events, RSS, direct/mapped buffer pools, thread count và thời điểm request/aggregation nặng. Phân biệt heap used với process RSS và page cache.

### Hành động

1. Xác định heap sau GC tăng do object sống lâu hay allocation rate cao.
2. Tìm query, aggregation, fielddata, bulk batch, mapping hoặc shard count có liên quan.
3. Giảm concurrency hoặc giới hạn workload gây áp lực trong khi giữ các chức năng trọng yếu.
4. Xem xét mapping/aggregation và cache trước khi tăng heap.
5. Nếu container bị OOM-kill, so sánh tổng memory usage với cgroup limit và native memory.
6. Chỉ thay đổi heap sizing khi đã tính đủ RAM cho native memory, page cache và hệ điều hành.

### Điều kiện phục hồi

- GC pause và heap sau GC trở về baseline an toàn.
- Không còn node restart/OOM event mới.
- Search/indexing latency và thread pool ổn định dưới tải đại diện.

## 14. Runbook F: snapshot hoặc backup không đạt RPO

### Triệu chứng

SLM policy thất bại, snapshot gần nhất quá cũ, repository không truy cập được hoặc snapshot có trạng thái `PARTIAL`.

### Thu thập bằng chứng

```http
GET _slm/status
GET _slm/stats
GET _slm/policy/*
GET _snapshot
GET _snapshot/<repository>/<snapshot>?verbose=true
```

Xác nhận snapshot gần nhất có trạng thái gì, index/shard nào được chứa, thời gian capture, repository, error reason và watermark nghiệp vụ. Không tính một snapshot `PARTIAL` là recovery point đầy đủ nếu shard thiếu thuộc phạm vi bắt buộc.

### Hành động

1. Kiểm tra repository health, storage quota, network, TLS, credential và quyền.
2. Xác định lỗi đến từ policy, repository hay shard/index.
3. Khôi phục SLM/repository theo runbook backup và chạy một snapshot thử có kiểm soát.
4. Nếu RPO đã vượt giới hạn, đánh giá event replay hoặc backup nguồn khác; thông báo owner nghiệp vụ.
5. Xác nhận snapshot có thể liệt kê và thực hiện restore drill trên môi trường phù hợp.

### Điều kiện phục hồi

- Có snapshot thành công mới trong giới hạn RPO.
- Shard coverage và feature states đáp ứng phạm vi đã cam kết.
- Repository truy cập được từ các node cần thiết.
- Có bằng chứng restore test gần nhất và owner xác nhận recovery readiness.

## 15. Thiết kế dashboard theo câu hỏi vận hành

Dashboard nên tổ chức theo câu hỏi, không chỉ theo loại metric. Một trang tổng quan có thể gồm:

| Khu vực | Nội dung |
| --- | --- |
| Service health | Cluster status, availability, error rate và SLO burn rate |
| Search | Request rate, p50/p95/p99, timeout, partial result, query failures |
| Indexing | Documents/sec, bytes/sec, bulk latency, rejected items, ingest lag |
| Cluster | Node count, shard state, relocation, pending tasks và master stability |
| Resources | CPU, heap/GC, RSS, disk free, I/O latency, network và thread pool |
| Data safety | Snapshot age, SLM failures, repository status và restore drill date |
| Alerts | Active/flapping/recovered alerts, rule execution failures và owner |
| Change context | Deployment, config change, rollover, ILM, certificate và maintenance events |

Mỗi biểu đồ cần hiển thị cluster/environment, timezone, khoảng thời gian, đơn vị và nguồn metric. Dùng annotation cho deploy/maintenance để người trực dễ so sánh trước và sau thay đổi.

## 16. Xây dựng SLO và cảnh báo theo mức tiêu thụ error budget

Với dịch vụ search phục vụ ứng dụng, có thể xác định SLI như:

- Availability: tỷ lệ request hợp lệ nhận kết quả trong thời gian cho phép.
- Latency: tỷ lệ request hoàn thành dưới ngưỡng latency theo endpoint hoặc nhóm query.
- Freshness: thời gian từ lúc event được ghi ở nguồn đến lúc có thể tìm kiếm.
- Data integrity: tỷ lệ đối soát document hoặc event không có sai lệch chưa giải thích.

SLO là mục tiêu trong một cửa sổ thời gian, ví dụ availability 99,9% trong 30 ngày. Error budget là phần lỗi/gián đoạn được phép trong cửa sổ đó. Alert burn-rate giúp nhận biết khi dịch vụ đang tiêu thụ error budget nhanh hơn tốc độ chấp nhận.

Không gộp mọi chỉ số thành một SLO duy nhất. Search latency tốt không chứng minh indexing freshness tốt; cluster green không chứng minh ứng dụng có thể thực hiện query đúng. Mỗi SLI cần có định nghĩa, measurement point, filter loại bỏ traffic không hợp lệ và owner nghiệp vụ.

## 17. Chống alert fatigue và đảm bảo rule hoạt động

Các nguyên tắc giúp giảm cảnh báo nhiễu:

- Chỉ tạo alert khi có người hoặc hệ thống có thể thực hiện hành động cụ thể.
- Gộp theo cluster/index/node và dùng grouping để tránh một lỗi tạo hàng trăm thông báo.
- Dùng thời gian duy trì điều kiện và recovery criteria rõ ràng.
- Phân biệt symptom alert với cause alert; không gửi nhiều thông báo cho cùng một sự cố dây chuyền.
- Đặt mức severity theo tác động và dữ liệu, không theo tên metric.
- Định kỳ rà soát alert không có người nhận, không có action hoặc thường xuyên false positive.
- Theo dõi rule execution failures, connector failures, expired/invalid API key và độ trễ đánh giá.
- Dùng maintenance window/snooze có thời hạn và owner.

Alert flapping nên được theo dõi như một trạng thái riêng. Khi alert thay đổi trạng thái liên tục, cần điều chỉnh threshold, evaluation window, recovery condition hoặc tìm metric dao động ở nguồn. Không chỉ tắt thông báo để che đi sự bất ổn.

## 18. Post-incident review

Sau khi dịch vụ ổn định, tổ chức buổi review tập trung vào hệ thống và quy trình. Không biến review thành việc tìm người để quy trách nhiệm.

### 18.1. Nội dung cần ghi nhận

- Tác động: user, tenant, endpoint, index, vùng và thời gian bị ảnh hưởng.
- Timeline: thời điểm bắt đầu, phát hiện, acknowledge, mitigation, recovery và đóng incident.
- Nguyên nhân trực tiếp và các điều kiện góp phần.
- Vì sao monitoring/alert không phát hiện sớm hoặc gửi sai người.
- Hành động đã thực hiện, hiệu quả và rủi ro phát sinh.
- RPO/RTO thực tế nếu dữ liệu hoặc backup bị ảnh hưởng.
- Bằng chứng: API response, log, dashboard, trace, change record và checksum.

### 18.2. Action item có thể theo dõi

Mỗi action item cần có:

| Trường | Yêu cầu |
| --- | --- |
| Action | Thay đổi cụ thể có thể kiểm chứng |
| Owner | Một cá nhân hoặc nhóm chịu trách nhiệm |
| Due date | Hạn hoàn thành |
| Priority | Mức ưu tiên theo rủi ro |
| Verification | Test, metric hoặc diễn tập chứng minh đã giải quyết |
| Related incident | ID incident và bằng chứng liên quan |

Ví dụ: “Tạo alert khi write rejections vượt baseline trong 5 phút” cần kèm rule owner, data source, connector, dashboard và bài test tạo rejection trong môi trường staging. “Cải thiện monitoring” chưa đủ cụ thể để nghiệm thu.

## 19. Mẫu phiếu incident

Có thể dùng mẫu sau cho mọi incident Elasticsearch:

```text
Incident ID:
Severity:
Environment / Cluster / UUID:
Service owner:
Incident commander:
Technical lead:
Start time (UTC):
Detected time (UTC):
Acknowledged time (UTC):
Recovered time (UTC):

Symptoms:
User / tenant / index impact:
SLI / SLO impact:
Data integrity risk:
Latest successful snapshot / RPO impact:

Initial evidence:
  - Cluster health:
  - Unassigned shards:
  - Nodes affected:
  - Thread pool / tasks:
  - JVM / disk / network:
  - Logs / traces / request IDs:

Hypotheses and checks:
Actions and approvals:
Before / after evidence:
Recovery validation:
Customer / stakeholder updates:
Root cause:
Contributing factors:
Action items / owners / due dates:
Evidence archive / checksum:
```

## 20. Checklist đóng incident

- [ ] Điều kiện cảnh báo đã trở về bình thường trong cửa sổ xác nhận.
- [ ] Search/read/write nghiệp vụ đã được smoke test bằng service account thực tế.
- [ ] Primary và replica shard đạt tiêu chí fault tolerance hoặc exception đã được owner chấp thuận.
- [ ] Không còn queue/rejection, pending task hoặc memory/disk pressure tăng liên tục.
- [ ] Dữ liệu được đối soát; source event hoặc watermark không có khoảng trống chưa giải thích.
- [ ] Snapshot/repository và RPO được kiểm tra nếu incident ảnh hưởng backup hoặc dữ liệu.
- [ ] Dashboard, alert rule, connector và log shipper đang hoạt động.
- [ ] Timeline, API responses, log và diagnostic archive được lưu đúng nơi.
- [ ] Stakeholder đã nhận thông báo trạng thái cuối cùng.
- [ ] Root cause, contributing factors và action items có owner cùng due date.

## 21. Checklist vận hành định kỳ

- [ ] On-call có thể truy cập runbook, dashboard và secret reference khi Kibana/cluster gặp sự cố.
- [ ] Cluster inventory, node topology, index owner và dependency map còn cập nhật.
- [ ] Alert rules có owner, severity, action, recovery condition và test case.
- [ ] Rule execution failures và connector/API key failures được giám sát.
- [ ] Alert flapping, false positives và alert không có hành động được rà soát.
- [ ] SLO được định nghĩa theo availability, latency, freshness và integrity phù hợp.
- [ ] Bộ lệnh chẩn đoán read-only đã được kiểm thử trên phiên bản đang chạy.
- [ ] Quy trình thu thập và bảo vệ diagnostic evidence đã được thực hành.
- [ ] Runbook red/yellow, search latency, indexing rejection, disk, JVM và snapshot đã có owner.
- [ ] Đã diễn tập incident và cập nhật runbook sau thay đổi topology hoặc major upgrade.

## Tài liệu tham khảo

- [Elastic Docs: Alerting in Elastic Observability](https://www.elastic.co/docs/solutions/observability/incident-management/alerting)
- [Elastic Docs: Create and manage rules](https://www.elastic.co/docs/solutions/observability/incident-management/create-manage-rules)
- [Elastic Docs: View and manage alerts](https://www.elastic.co/docs/solutions/observability/incident-management/view-alerts)
- [Elastic Docs: Stack monitoring alerts](https://www.elastic.co/docs/deploy-manage/monitor/monitoring-data/configure-stack-monitoring-alerts)
- [Elastic Docs: Red or yellow cluster health status](https://www.elastic.co/docs/troubleshoot/elasticsearch/red-yellow-cluster-status)
- [Elastic Docs: Cluster allocation API troubleshooting](https://www.elastic.co/docs/troubleshoot/elasticsearch/cluster-allocation-api-examples)
- [Elastic Docs: Capture Elasticsearch diagnostics](https://www.elastic.co/docs/troubleshoot/elasticsearch/diagnostic)
- [Elastic Docs: Elasticsearch REST APIs](https://www.elastic.co/docs/reference/elasticsearch/rest-apis)

Một incident được xử lý tốt khi dịch vụ phục hồi, dữ liệu được xác minh, bằng chứng được lưu và hành động ngăn tái diễn có người chịu trách nhiệm. Hãy thiết kế cảnh báo để chỉ rõ hành động tiếp theo, giữ runbook gắn với từng triệu chứng và dùng kết quả diễn tập để cải thiện khả năng phản ứng của cả hệ thống lẫn đội vận hành.

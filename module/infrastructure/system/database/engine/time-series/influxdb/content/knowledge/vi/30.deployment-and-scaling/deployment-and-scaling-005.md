# Giới hạn một nút của OSS hoặc Core và lựa chọn khi cần HA

> **Chương: Triển khai và mở rộng.** Bài học thuộc module DATABASE_ENGINE_TIME_SERIES_INFLUXDB, giúp người học tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài này làm rõ giới hạn kiến trúc của InfluxDB OSS 1.x/2.x và InfluxDB 3 Core khi triển khai một nút, phân biệt mở rộng tài nguyên với tính sẵn sàng cao (HA), và chọn kiến trúc phù hợp khi một máy chủ không còn đáp ứng yêu cầu. Trọng tâm là các lựa chọn HA có thật trong InfluxDB Enterprise v1 và InfluxDB 3 Enterprise, cùng các phương án managed/Kubernetes.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt single-node, scale-up, scale-out, HA và disaster recovery (DR).
2. Giải thích vì sao InfluxDB OSS 1.x, OSS 2.x và InfluxDB 3 Core không tự tạo cluster HA.
3. Nhận diện các giới hạn của một nút về CPU, RAM, disk I/O, network, ingest và query concurrency.
4. Phân biệt object storage với replication và failover.
5. Đánh giá vì sao load balancer đơn lẻ không biến hai instance OSS/Core thành một database cluster.
6. Mô tả kiến trúc meta nodes/data nodes của InfluxDB Enterprise v1.
7. Chọn replication factor (RF) và write consistency phù hợp trong Enterprise v1.
8. Giải thích quorum Raft, hinted handoff và cách cluster phản ứng khi một node mất kết nối.
9. Mô tả HA tối thiểu hai node của InfluxDB 3 Enterprise.
10. Xác định yêu cầu shared object store, cluster ID, node ID và server modes.
11. Phân biệt ingest nodes, query nodes và compactor node.
12. Chọn giữa Enterprise tự quản lý, InfluxDB Clustered trên Kubernetes và dịch vụ managed.
13. Xây dựng lộ trình từ single-node sang HA mà không nhầm backup với replication.
14. Thiết kế kiểm thử failover, RPO/RTO và runbook vận hành.

## 2. Các khái niệm phải tách biệt

Các thuật ngữ dưới đây thường bị dùng lẫn nhau nhưng mô tả những khả năng khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Single-node | Một tiến trình/instance phục vụ dữ liệu trên một máy | InfluxDB OSS 2.x hoặc InfluxDB 3 Core |
| Scale-up (vertical scaling) | Tăng tài nguyên cho cùng một nút | Thêm CPU, RAM, NVMe, IOPS |
| Scale-out (horizontal scaling) | Thêm node để chia tải hoặc phân phối dữ liệu | Thêm data node hoặc query node |
| Replication | Duy trì nhiều bản sao dữ liệu trên các node | RF=2 trong InfluxDB Enterprise v1 |
| High availability (HA) | Dịch vụ tiếp tục phục vụ khi một thành phần/node gặp lỗi trong phạm vi thiết kế | Hai node InfluxDB 3 Enterprise dùng chung object store |
| Disaster recovery (DR) | Khôi phục sau sự cố lớn hoặc mất dữ liệu/hạ tầng | Restore backup sang máy chủ mới |
| Load balancing | Phân phối request giữa các endpoint | Load balancer trước hai query node |
| Backup | Bản sao phục vụ khôi phục về một thời điểm | Portable backup hoặc object-store backup |

### 2.1. HA không đồng nghĩa với backup

Backup giúp khôi phục dữ liệu sau khi xóa nhầm, hỏng dữ liệu hoặc mất máy. Nó không tự tiếp nhận request đang chạy khi node chính hỏng.

HA cần có node khác sẵn sàng nhận traffic và có quyền truy cập dữ liệu cần thiết. Một hệ thống có backup hàng giờ nhưng chỉ có một server vẫn có khoảng downtime đáng kể khi server mất. Ngược lại, một cluster HA vẫn cần backup độc lập để xử lý xóa nhầm, lỗi logic, hỏng catalog hoặc sự cố ở storage dùng chung.

### 2.2. Load balancer không tạo replication

Giả sử có hai instance OSS độc lập:

- Client gửi write đến node A.
- Load balancer chuyển query tiếp theo sang node B.
- Nếu A và B không có cùng dữ liệu, client có thể đọc thiếu hoặc đọc một trạng thái khác.

Load balancer chỉ phân phối network request. Nó không đồng bộ shard, metadata, user, retention policy hoặc WAL giữa các instance. Health check cũng chỉ phát hiện endpoint còn phản hồi; nó không chứng minh node dự phòng có đầy đủ dữ liệu.

Muốn dùng hai instance OSS/Core như active-passive, phải tự xây quy trình sao chép dữ liệu, xác định node authoritative, kiểm soát split-brain, chuyển traffic và đối soát dữ liệu. Đây là giải pháp do ứng dụng/vận hành sở hữu, không phải tính năng cluster native của OSS/Core.

## 3. Giới hạn single-node của từng thế hệ

| Sản phẩm | Mô hình self-managed | Cluster/replication native | Điều cần nhớ |
|---|---|---|---|
| InfluxDB OSS 1.x | Single-node | Không | OSS 1.13 không hỗ trợ clustering; replication factor trong retention policy không tạo bản sao |
| InfluxDB OSS 2.x | Single-node | Không | TSM, bucket và Flux không làm OSS thành cluster |
| InfluxDB 3 Core | Single-node | Không | Có thể lưu Parquet trên local disk hoặc object storage, nhưng Core vẫn là một node |
| InfluxDB Enterprise v1 | Cluster hoặc single-node | Có | Meta nodes, data nodes, RF và consistency |
| InfluxDB 3 Enterprise | Single-node hoặc multi-node | Có | Shared object store, read replicas, ingest/query/compact modes |
| InfluxDB Clustered | Kubernetes cluster | Có | Sản phẩm thương mại được triển khai và quản lý trên Kubernetes |
| InfluxDB Cloud Dedicated | Managed cluster | Có | InfluxData vận hành cluster single-tenant |

InfluxDB OSS 1.13 được tài liệu chính thức xác định là single-node và không hỗ trợ clustering. InfluxDB OSS v2 cũng là mô hình self-managed single-node. InfluxDB 3 Core là bản open-source single-node của engine v3.

### 3.1. Replication factor trong OSS 1.x không có tác dụng HA

Trong InfluxDB OSS 1.x, câu lệnh tạo retention policy có thể có trường REPLICATION vì InfluxQL chia sẻ cú pháp với Enterprise. Nhưng OSS 1.13 chỉ có một node; replication factor không tạo thêm bản sao. Tài liệu InfluxData yêu cầu đặt REPLICATION 1 hoặc bỏ mệnh đề này trong OSS.

Ví dụ chỉ dành cho OSS:

```sql
CREATE RETENTION POLICY "rp_30d"
ON "telemetry"
DURATION 30d
REPLICATION 1
SHARD DURATION 1d
DEFAULT
```

Câu lệnh trên thiết lập retention policy và shard duration. Nó không tạo node dự phòng. Không đặt REPLICATION 2 trong OSS rồi kết luận dữ liệu đã có hai bản sao.

### 3.2. Object storage không tự biến Core thành cluster

InfluxDB 3 Core có thể lưu dữ liệu Parquet trên local filesystem hoặc các object store được hỗ trợ như S3, Azure Blob Storage và Google Cloud Storage. Đây là lựa chọn về nơi lưu dữ liệu.

Core vẫn là single-node. Một object store dùng chung không tự cung cấp cho Core các chức năng:

- Nhiều server cùng điều phối ingest và query.
- Read replicas.
- Failover giữa các server.
- Đồng bộ trạng thái cluster.
- Phân phối workload giữa ingest node và query node.

Các khả năng multi-node và HA thuộc InfluxDB 3 Enterprise hoặc InfluxDB Clustered. Không chạy nhiều tiến trình Core cùng trỏ vào một data directory hoặc coi việc dùng S3 là cơ chế replication.

## 4. Một nút bị giới hạn ở đâu?

Single-node có thể đáp ứng tốt workload nhỏ và vừa nếu tài nguyên được chọn đúng. Giới hạn xuất hiện khi nhiều loại tải cùng cạnh tranh trên một máy.

### 4.1. CPU

CPU phục vụ các hoạt động:

- Parse line protocol và ingest.
- Xử lý tag/field, index và metadata.
- Thực thi query, filter, aggregate và serialization.
- Compaction và background maintenance.
- TLS, authentication và request handling.

Nếu ingest và query cùng tăng, CPU dành cho query có thể làm write latency tăng, hoặc ingest chiếm CPU làm dashboard chậm. Thêm core có thể kéo dài khả năng scale-up, nhưng không loại bỏ giới hạn của một máy.

### 4.2. RAM

RAM được dùng cho cache, metadata/index, query execution và buffer. TSM/TSI ở InfluxDB 1.x/2.x có chi phí quản lý series/index; cardinality tăng có thể làm tăng memory pressure. InfluxDB 3 dùng kiến trúc lưu trữ khác, nhưng một node vẫn có giới hạn memory pool, cache và query concurrency.

Một query group theo rất nhiều tag hoặc quét time range lớn có thể tiêu thụ nhiều bộ nhớ. Nếu nhiều query nặng chạy đồng thời, một node có thể bị tranh chấp tài nguyên hoặc OOM.

### 4.3. Disk và I/O

Một node phải phục vụ đồng thời:

- WAL và write path.
- TSM/Parquet files.
- Compaction và file maintenance.
- Read amplification từ query.
- Backup, restore và filesystem operations.

Disk đầy hoặc IOPS thấp có thể làm cả write và query suy giảm. Với InfluxDB 3 Core, dùng object store giúp tách nơi lưu trữ khỏi local disk nhưng không loại bỏ nhu cầu về network, CPU và tài nguyên của server duy nhất.

### 4.4. Network và failure domain

Một node đơn có một endpoint phục vụ ứng dụng. Mất network interface, VM, host, rack hoặc vùng hạ tầng có thể làm toàn bộ endpoint không truy cập được.

Đặt hai container trên cùng một máy không tạo HA ở cấp host. Đặt hai VM trên cùng một physical host cũng không bảo vệ trước sự cố máy chủ vật lý. HA phải trải node qua các failure domain độc lập phù hợp với mục tiêu bảo vệ.

### 4.5. Giới hạn là của workload, không chỉ là số điểm ghi

Đánh giá capacity bằng nhiều đại lượng:

| Đại lượng | Câu hỏi cần trả lời |
|---|---|
| Field writes/second | Tốc độ ingest thực tế và giờ cao điểm là bao nhiêu? |
| Query requests/second | Có bao nhiêu dashboard/API/batch query đồng thời? |
| p95/p99 latency | Query và write có đáp ứng SLA không? |
| Series cardinality (TSM) | Số series và tốc độ tăng series là bao nhiêu? |
| Storage growth | Dữ liệu tăng bao nhiêu GB/ngày sau nén? |
| CPU/RAM | Có headroom khi compaction và query cùng chạy không? |
| Disk IOPS/latency | Write và read có bị nghẽn storage không? |
| Network | Có đủ băng thông tới client, backup và object store không? |

Tài liệu sizing InfluxDB OSS 1 đưa ra các mức tham khảo như trên 750.000 field writes/second, hơn 100 moderate queries/second hoặc cardinality trên 10 triệu series là những dấu hiệu có thể vượt nhu cầu của một node. Đây là mốc tham khảo từ hướng dẫn sizing cho workload OSS 1, không phải giới hạn cứng hay cam kết cho mọi phần cứng, phiên bản hoặc workload. Không áp các con số này nguyên xi cho InfluxDB 2.x hoặc Core.

## 5. Khi nào single-node vẫn là lựa chọn hợp lý?

Một nút thường phù hợp khi:

- Dữ liệu phục vụ môi trường development, test hoặc lab.
- Edge gateway thu thập dữ liệu tại một nhà máy/địa điểm và có thể buffer khi mất kết nối.
- Workload có ingest/query vừa phải và đã được load test.
- Downtime trong thời gian bảo trì hoặc thay máy có thể chấp nhận.
- Có backup độc lập và quy trình restore đã diễn tập.
- Ngân sách hoặc độ phức tạp vận hành không phù hợp với cluster.

Không cần cluster chỉ vì hệ thống có nhiều measurement hoặc dashboard. Cần cluster khi yêu cầu availability, throughput, storage, workload isolation hoặc thời gian bảo trì vượt khả năng một node.

### 5.1. Scale-up trước khi scale-out

Trước khi đổi kiến trúc, kiểm tra:

1. Query có time range và filter phù hợp không?
2. Schema có gây cardinality hoặc số group quá cao không?
3. Ingest client đã gửi batch hợp lý chưa?
4. Có dashboard refresh quá thường xuyên không?
5. Retention và downsampling có phù hợp không?
6. Disk có đủ IOPS và dung lượng không?
7. RAM/CPU có headroom cho giờ cao điểm không?

Nếu nút thắt đến từ query kém hiệu quả, thêm node có thể chỉ làm chi phí tăng mà không xử lý nguyên nhân. Nếu workload đã tối ưu nhưng vẫn chạm giới hạn tài nguyên, tăng cấu hình máy có thể là bước tiếp theo trước khi chuyển sang cluster.

## 6. Các phương án HA khi OSS/Core không đủ

| Phương án | Khi phù hợp | Giới hạn chính |
|---|---|---|
| Cold standby + backup/restore | Chấp nhận RTO/RPO tính bằng thời gian phục hồi | Không failover tức thời; có thể mất dữ liệu sau backup |
| Active-passive do ứng dụng quản lý | Có thể tự quản lý replication và failover | Phải tự xử lý lag, split-brain, promotion và reconciliation |
| Dual-write tới hai OSS/Core | Workload có thể chấp nhận partial success và có cơ chế đối soát | Không có transaction chung; dữ liệu có thể lệch |
| InfluxDB Enterprise v1 | Cần giữ hệ sinh thái InfluxQL/Kapacitor và muốn cluster v1 | Thương mại; phải vận hành meta/data nodes |
| InfluxDB 3 Enterprise | Cần HA v3, read replicas, SQL/InfluxQL và scale-out | Thương mại; cần object store dùng chung đúng semantics |
| InfluxDB Clustered | Muốn cluster v3 trên Kubernetes | Thương mại; cần năng lực Kubernetes và vận hành cluster |
| InfluxDB Cloud Dedicated | Muốn cluster single-tenant do nhà cung cấp quản lý | Managed service và chi phí theo hợp đồng |

### 6.1. Cold standby

Cold standby có một máy dự phòng nhưng không phục vụ traffic thường xuyên. Khi máy chính mất:

1. Xác định backup gần nhất có thể dùng.
2. Restore lên máy dự phòng.
3. Kiểm tra database, schema và query.
4. Chuyển DNS/load balancer/client endpoint.
5. Xác nhận ingest đã tiếp tục.

Đây là DR, không phải HA tức thời. RPO phụ thuộc thời điểm backup và RTO phụ thuộc thời gian restore, xác minh và chuyển traffic.

### 6.2. Active-passive do ứng dụng quản lý

Có thể chạy một node chính và một node dự phòng, sau đó dùng công cụ bên ngoài để đồng bộ dữ liệu. Tuy nhiên, cần tự xác định:

- Cơ chế sao chép và độ trễ replication.
- Node nào được quyền nhận write.
- Cách ngăn hai node cùng trở thành primary.
- Cách xử lý write thành công ở node này nhưng thất bại ở node kia.
- Cách đồng bộ metadata, token, retention, task và cấu hình.
- Cách promotion/failback và đối soát dữ liệu.

Không dùng file sync hoặc copy data directory đang hoạt động như một replication protocol. Không mount cùng một data directory cho hai tiến trình InfluxDB.

### 6.3. Dual-write không phải transaction phân tán

Ứng dụng có thể gửi cùng một point tới hai OSS/Core độc lập. Cách này có thể hữu ích trong một số hệ thống chịu lỗi, nhưng có các tình huống:

- Node A ghi thành công, node B timeout.
- Client retry và tạo kết quả không đồng nhất.
- Một node mất kết nối trong thời gian dài.
- Hai node có cấu hình retention hoặc schema khác nhau.
- Ứng dụng đọc từ hai node và nhận kết quả khác nhau.

Nếu chọn dual-write, cần idempotent write, retry có giới hạn, durable queue, kiểm tra lag và quy trình reconciliation. Không quảng bá nó như tính năng HA native của InfluxDB OSS/Core.

## 7. HA với InfluxDB Enterprise v1: meta nodes và data nodes

InfluxDB Enterprise v1 mở rộng OSS v1 bằng cluster gồm hai nhóm tiến trình:

- **Meta nodes:** giữ metadata dùng chung của cluster.
- **Data nodes:** lưu dữ liệu time-series, replicate shard và phục vụ query.

Hai nhóm có vai trò riêng. Meta cluster dùng Raft để đạt consensus về metadata; data nodes trao đổi và replicate dữ liệu qua giao thức nội bộ.

### 7.1. Meta node và quorum

Meta nodes lưu thông tin về:

- Các node và role trong cluster.
- Database và retention policy.
- Shard/shard group và vị trí bản sao.
- User, permission và continuous query.

Raft cần quorum, vì vậy số meta node nên là số lẻ. Tài liệu InfluxData khuyến nghị ba meta nodes cho phần lớn hệ thống HA:

- Ba meta nodes có thể tiếp tục quorum khi mất một node.
- Mất hai trong ba meta nodes làm mất quorum cho các thao tác metadata.
- Trong tình huống mất quorum, cluster có thể vẫn xử lý một số read/write cơ bản, nhưng không thể thực hiện các thay đổi metadata như tạo database, user hoặc shard mới cho đến khi quorum được khôi phục.

Ba meta nodes phải được đặt trên các server/failure domain độc lập. Chạy ba tiến trình trên cùng một host không bảo vệ được trước lỗi host.

### 7.2. Data nodes và replication factor

Data nodes chứa dữ liệu time-series. Replication factor của retention policy xác định số bản sao của mỗi shard được lưu trên các data nodes.

Ví dụ:

- Hai data nodes, RF=2: mỗi shard có hai bản sao trên hai node.
- Bốn data nodes, RF=2: các shard được phân phối trên cluster và mỗi shard có hai bản sao.
- RF=1: không có bản sao thứ hai; cluster không bảo vệ shard khỏi mất node sở hữu bản sao duy nhất.

Để dữ liệu của một shard vẫn có thể truy cập, replication factor phải lớn hơn số data nodes đang không khả dụng mà shard đó phụ thuộc. RF=2 có thể duy trì một bản sao còn truy cập khi một trong hai data nodes giữ shard bị mất.

Tạo retention policy có RF=2:

```sql
CREATE RETENTION POLICY "rp_30d"
ON "telemetry"
DURATION 30d
REPLICATION 2
SHARD DURATION 1d
DEFAULT
```

Câu lệnh này dành cho InfluxDB Enterprise v1 cluster. Trong OSS v1, REPLICATION không tạo thêm bản sao vì chỉ có một node.

### 7.3. Write consistency

InfluxDB Enterprise v1 hỗ trợ consistency level trên HTTP write request. Mức consistency ảnh hưởng thời điểm server trả success cho client:

| Consistency | Điều kiện trả success | Trade-off |
|---|---|---|
| any | Có replica ghi thành công hoặc receiving node lưu write vào hinted handoff queue | Ưu tiên nhận write; có thể success trước khi mọi replica nhận dữ liệu |
| one | Ít nhất một replica thực sự ghi thành công | Không chấp nhận chỉ queue hinted handoff |
| quorum | Phần lớn replica ghi thành công | Hữu ích khi RF lớn hơn 2 |
| all | Tất cả replica ghi thành công | Chặt hơn nhưng dễ trả lỗi khi một replica không khả dụng |

Với RF=2, quorum tương đương all vì cần đa số trong hai replica, tức cả hai. Với RF=3, quorum cần ít nhất hai replica.

Consistency level không thay thế replication factor. RF xác định số bản sao; consistency xác định điều kiện trả kết quả write. Chọn mức phù hợp với yêu cầu durability và khả năng chấp nhận write failure của ứng dụng.

### 7.4. Hinted handoff

Khi một data node tạm thời không truy cập được, node nhận write có thể đưa write vào hinted handoff queue trên đĩa. Khi node đích hoạt động lại, queue được phát lại để đồng bộ bản sao.

Điều cần theo dõi:

- Dung lượng và tuổi của hinted handoff queue.
- Tốc độ queue tăng và tốc độ drain.
- Write latency khi node phục hồi.
- Disk headroom trên các node còn hoạt động.

Node quay lại phải xử lý cả traffic mới lẫn hinted writes tồn đọng. Nếu tài nguyên không đủ headroom, thời gian phục hồi replication có thể kéo dài.

### 7.5. Thêm data node không tự phân phối lại shard hiện có

Trong Enterprise v1, placement và replication của shard group được quyết định khi shard group được tạo. Thêm data node không tự thay đổi vị trí của các shard group đã tồn tại.

Shard group mới sẽ dùng cấu hình cluster/retention policy hiện hành. Nếu cần thay đổi shard group đang mở, Enterprise có công cụ quản trị như `influxd-ctl truncate-shards` để đóng shard group hiện tại và tạo shard group mới theo cấu hình mới. Đây là thao tác vận hành cần kế hoạch và đọc hướng dẫn đúng phiên bản; không chạy chỉ để thử trên production.

### 7.6. Query trong cluster v1

Data node nhận query điều phối việc đọc shard từ các node giữ replica. Các phần query có thể chạy song song trên node sở hữu shard, sau đó node điều phối hợp nhất kết quả.

Do đó, cluster có thể mở rộng năng lực query khi dữ liệu được phân bố trên nhiều data nodes. Tuy nhiên, query fan-out có network cost và coordinator vẫn phải hợp nhất kết quả. Không phải query nào cũng nhanh hơn khi thêm node; cần benchmark workload thực tế.

### 7.7. Topology Enterprise v1 tham khảo

```mermaid
flowchart TB
    C[Clients / Telegraf / Dashboards] --> LB[Load balancer]
    LB --> D1[Data node 1]
    LB --> D2[Data node 2]
    D1 <--> D2
    D1 --> M1[Meta node 1]
    D1 --> M2[Meta node 2]
    D1 --> M3[Meta node 3]
    D2 --> M1
    D2 --> M2
    D2 --> M3
    M1 <--> M2
    M2 <--> M3
    M1 <--> M3
```

Topology khởi đầu cho HA v1 thường gồm ba meta nodes và ít nhất hai data nodes. Meta nodes và data nodes cần đặt trên các host độc lập. Load balancer đưa request tới data nodes; các node tự phối hợp theo metadata và replication configuration.

## 8. HA với InfluxDB 3 Enterprise

InfluxDB 3 Core là single-node. InfluxDB 3 Enterprise bổ sung khả năng HA, read replicas và multi-node deployment.

Khác biệt quan trọng so với Enterprise v1 là kiến trúc dữ liệu v3 dùng object storage làm nơi lưu trữ chung. Trong multi-node deployment, các node kết nối tới cùng object store và cùng cluster ID. Không chia sẻ một local data directory cho nhiều tiến trình.

### 8.1. HA cơ bản cần tối thiểu hai node

Tài liệu InfluxDB 3 Enterprise mô tả cấu hình HA cơ bản với ít nhất hai node:

- Cả hai node nhận write và phục vụ query.
- Cả hai cùng kết nối tới object store dùng chung.
- Các node hoạt động như read replicas, có thể đọc dữ liệu từ vùng object store chung.
- Một node được chỉ định chạy compaction trong topology cơ bản.

Khi một node dừng, node còn lại có thể tiếp tục nhận traffic nếu object store và phần hạ tầng chung vẫn khả dụng.

Hai tiến trình chạy trên cùng host không phải HA cấp host. Đặt node trên các host/zone độc lập để bảo vệ trước failure domain tương ứng.

### 8.2. Shared object store là điều kiện bắt buộc

Multi-node InfluxDB 3 Enterprise cần object store chung, ví dụ:

- Amazon S3 hoặc S3-compatible storage như MinIO.
- Azure Blob Storage.
- Google Cloud Storage.

Object store `file` chỉ hỗ trợ single-node. Không chia sẻ `--data-dir` giữa nhiều node, kể cả thông qua NFS hoặc network filesystem.

Mọi node trong cluster cần:

- Cùng `--cluster-id`.
- `--node-id` riêng biệt và duy nhất.
- Cùng cấu hình object store/bucket/container.
- Credential có quyền phù hợp với object store.
- Kết nối mạng ổn định tới object store và các node khác.

Ví dụ hai node dùng chung S3 bucket:

```bash
# Node 1: ingest, query và compaction
influxdb3 serve \
  --node-id node-01 \
  --cluster-id telemetry-prod \
  --mode ingest,query,compact \
  --object-store s3 \
  --bucket influxdb-prod

# Node 2: ingest và query
influxdb3 serve \
  --node-id node-02 \
  --cluster-id telemetry-prod \
  --mode ingest,query \
  --object-store s3 \
  --bucket influxdb-prod
```

Ví dụ minh họa cấu trúc topology. Cấu hình credential S3 bằng các biến môi trường/secret manager theo hướng dẫn của môi trường; không hard-code access key vào script hoặc repository. Hai node phải chạy trên các host riêng và cùng truy cập đúng bucket. Node ID không được trùng.

### 8.3. Object store là thành phần critical của HA

Trong InfluxDB 3 Enterprise, object store là source of truth cho catalog state. Cluster phụ thuộc vào các semantics nhất quán của object store:

- Strong read-after-write: GET sau PUT thành công phải nhìn thấy object mới.
- Strong list-after-write: LIST sau PUT thành công phải nhìn thấy key mới.
- Conditional PUT: thao tác tạo cùng key phải được serialize; chỉ một request tạo thành công.

Nếu object store không đáp ứng các semantics này, cluster có thể gặp stale catalog, node startup warning hoặc catalog split-brain. Vì vậy, không chọn object store chỉ dựa trên việc nó có API tương thích S3.

Từ InfluxDB 3 Enterprise 3.10, có lệnh kiểm tra semantics object store:

```bash
influxdb3 debug object-store-check \
  --object-store s3 \
  --bucket influxdb-prod \
  --check-prefix ha-validation
```

Lệnh kiểm tra tạo và xóa synthetic test objects dưới prefix chỉ định. Credential cần quyền đọc, ghi, liệt kê và xóa trong prefix đó. Chạy theo quy trình change/test đã duyệt và chọn prefix dành riêng cho kiểm tra; không dùng prefix chứa dữ liệu nghiệp vụ.

Ngoài semantics, object store phải được cấu hình durability, redundancy, lifecycle và network availability phù hợp. Nếu object store ngừng hoạt động, nhiều InfluxDB nodes cùng mất nguồn dữ liệu chung; thêm query node không giải quyết được sự cố ở shared storage.

### 8.4. Server modes: ingest, query, compact và process

InfluxDB 3 Enterprise cho phép tách vai trò node bằng `--mode`:

| Mode | Vai trò |
|---|---|
| ingest | Nhận write và parse line protocol |
| query | Thực thi query và trả dữ liệu |
| compact | Compaction và tối ưu dữ liệu lưu trữ |
| process | Chạy Processing Engine plugins |
| all | Chạy toàn bộ chức năng; dành cho single-node Enterprise, không dùng làm mode mặc định cho từng node trong cluster |

Một node có thể chạy nhiều mode. Single-node Enterprise thường dùng `--mode all`; trong cluster, liệt kê rõ mode của từng node thay vì dùng `all`. Khi cluster lớn hơn, tách ingest và query giúp mỗi nhóm node tối ưu tài nguyên theo workload.

### 8.5. Hai node read-write cho HA cơ bản

Topology đơn giản:

```mermaid
flowchart TB
    Clients[Telegraf / Applications / Dashboards] --> LB[Load balancer]
    LB --> N1[Enterprise node 1: ingest + query + compact]
    LB --> N2[Enterprise node 2: ingest + query]
    N1 --> S3[(Shared S3 / Azure / GCS)]
    N2 --> S3
```

Hai node cùng ghi và đọc dữ liệu trên object store. Một node đảm nhiệm compaction. Nếu node đang compact bị lỗi, ingest/query trên node còn lại vẫn có thể phục vụ theo topology; tuy nhiên compaction có thể bị gián đoạn cho đến khi vai trò này được khôi phục hoặc chuyển theo hướng dẫn của phiên bản.

### 8.6. Tách compactor để giảm tranh chấp tài nguyên

Compaction có thể tiêu tốn CPU, memory và I/O. Với workload lớn, thêm một node chuyên compact:

- Hai read-write nodes phục vụ ingest/query.
- Một compactor-only node chạy `--mode compact`.
- Tất cả cùng cluster ID và object store.

Trong topology Parquet tiêu chuẩn được tài liệu clustering mô tả, chỉ một node được chạy compaction trong cluster. Storage engine nâng cấp có cơ chế distributed compaction riêng và phụ thuộc release; không tự bật nhiều compactor dựa trên ví dụ của engine khác.

### 8.7. Scale ingest và query độc lập

Với cluster chuyên biệt:

- Gửi write tới các ingest nodes.
- Gửi query tới các query nodes.
- Đặt load balancer hoặc service discovery trước từng nhóm endpoint.
- Scale số ingest nodes theo writer concurrency và tốc độ parse line protocol.
- Scale query nodes theo query concurrency, DataFusion threads và memory pool.

Ví dụ cấu hình hai ingest nodes:

```bash
influxdb3 serve \
  --node-id ingest-01 \
  --cluster-id telemetry-prod \
  --mode ingest \
  --object-store s3 \
  --bucket influxdb-prod

influxdb3 serve \
  --node-id ingest-02 \
  --cluster-id telemetry-prod \
  --mode ingest \
  --object-store s3 \
  --bucket influxdb-prod
```

Ví dụ hai query nodes:

```bash
influxdb3 serve \
  --node-id query-01 \
  --cluster-id telemetry-prod \
  --mode query \
  --object-store s3 \
  --bucket influxdb-prod

influxdb3 serve \
  --node-id query-02 \
  --cluster-id telemetry-prod \
  --mode query \
  --object-store s3 \
  --bucket influxdb-prod
```

Các lệnh trên là ví dụ mode và cluster identity. Production cần thêm cấu hình credential, bind address, internode connectivity, memory/thread allocation, TLS và service management theo đúng release.

### 8.8. Topology workload isolation

```mermaid
flowchart TB
    Writers[Telegraf / Write clients] --> WLB[Write load balancer]
    WLB --> I1[Ingest node 1]
    WLB --> I2[Ingest node 2]
    I1 --> OS[(Shared object store)]
    I2 --> OS
    OS --> Q1[Query node 1]
    OS --> Q2[Query node 2]
    OS --> CP[Compactor node]
    Readers[Dashboards / SQL clients] --> QLB[Query load balancer]
    QLB --> Q1
    QLB --> Q2
```

Topology này cô lập write và query workload. Query node có thể tăng số lượng khi dashboard/report tăng, còn ingest nodes có thể tăng khi số writer hoặc tốc độ ingest tăng. Object store vẫn là dependency chung nên phải được giám sát và thiết kế độ sẵn sàng riêng.

## 9. Enterprise v1 và Enterprise v3 khác nhau thế nào?

| Chủ đề | InfluxDB Enterprise v1 | InfluxDB 3 Enterprise |
|---|---|---|
| Storage engine | TSM/TSI | Parquet/object storage và DataFusion |
| Metadata/control | Meta nodes, Raft quorum | Catalog trên object store và cơ chế đồng bộ cluster |
| Data placement | Shard groups phân bố trên data nodes | Nodes cùng truy cập object store chung |
| Replication/HA | RF trên retention policy, data replicas | Read replicas và multi-node shared object store |
| Scale query | Data nodes phân phối query theo shard/replica | Thêm query nodes đọc shared object store |
| Scale ingest | Thêm data nodes, RF và shard placement | Thêm ingest nodes sau load balancer |
| Compaction | TSM compaction theo từng data node/shard | Compactor mode, phụ thuộc storage engine/release |
| Metadata quorum | Ba meta nodes thường dùng để chịu lỗi một node | Không áp dụng mô hình ba meta nodes Raft của v1 |
| HA tối thiểu | Thường 3 meta + 2 data nodes | Tối thiểu 2 nodes cho HA cơ bản |

Không áp mô hình replication factor của Enterprise v1 sang Enterprise v3. Hai thế hệ có storage architecture và cơ chế HA khác nhau.

## 10. Enterprise một node vẫn không phải HA

Cài InfluxDB Enterprise trên một server có thể mở khóa các tính năng Enterprise của phiên bản đó, nhưng một server duy nhất vẫn là single point of failure.

Với Enterprise v1, một meta node và một data node không tận dụng cluster HA. Với Enterprise v3, một node chạy `--mode all` là single-node Enterprise deployment. Muốn HA cần nhiều node theo topology và điều kiện object store tương ứng.

Giấy phép Enterprise không tự động tạo redundancy. HA đến từ số node, replication/read replicas, storage chung đủ tin cậy, routing và failover được thiết kế đúng.

## 11. Lựa chọn sản phẩm theo nhu cầu

| Nhu cầu | Lựa chọn phù hợp | Lý do |
|---|---|---|
| Lab, development, edge nhỏ | InfluxDB OSS hoặc Core | Single-node đơn giản, không yêu cầu HA |
| OSS 1.x hiện tại, chưa cần HA | Tiếp tục OSS 1.x | Không cần đổi kiến trúc nếu workload và RPO/RTO phù hợp |
| OSS 1.x cần cluster nhưng giữ InfluxQL/Kapacitor | InfluxDB Enterprise v1 | Cluster v1, meta/data nodes và RF |
| OSS 2.x cần Flux và workload vừa phải | Tiếp tục OSS 2.x single-node hoặc chọn dịch vụ managed phù hợp | Không có cluster HA trong OSS v2 |
| Core đủ chức năng nhưng cần HA v3 | Nâng cấp lên InfluxDB 3 Enterprise | Bổ sung multi-node, read replicas và HA |
| Sản phẩm v3 tự quản lý, không dùng Kubernetes | InfluxDB 3 Enterprise | Multi-node trên VM/hardware và shared object store |
| Tổ chức đã vận hành Kubernetes | InfluxDB Clustered | Cluster v3 được triển khai/quản lý trên Kubernetes |
| Muốn managed single-tenant cluster | InfluxDB Cloud Dedicated | Nhà cung cấp vận hành cluster |
| Workload nhỏ, multi-tenant, self-service | InfluxDB Cloud Serverless | Managed v3 đa tenant; kiểm tra SLA và tính năng phù hợp workload |

Tài liệu lựa chọn sản phẩm hiện hành khuyến nghị InfluxDB 3 Enterprise cho workload production mới cần các khả năng v3; Core dành cho free/open-source single-node, edge hoặc non-critical workload. Nếu cần dịch vụ managed single-tenant, đánh giá Cloud Dedicated. Không nhầm Cloud Serverless đa tenant với Cloud Dedicated single-tenant cluster.

## 12. Lộ trình từ Core sang Enterprise

InfluxDB 3 Core có lộ trình nâng cấp lên Enterprise. Tài liệu hiện hành cho biết data và plugins tương thích, không cần data migration khi thực hiện đúng quy trình upgrade. Tuy nhiên:

- Phải backup data directory trước khi nâng cấp.
- Ghi lại các startup options và plugin configuration.
- Enterprise yêu cầu cluster ID.
- Sau khi nâng cấp, downgrade về Core không được hỗ trợ; muốn quay lại Core phải restore backup trước nâng cấp.
- Nâng cấp binary lên Enterprise single-node chưa tự tạo topology HA.
- Muốn multi-node cần lập kế hoạch shared object store, node identity, network, load balancing và mode assignment.

Nâng cấp sản phẩm và mở rộng topology là hai bước cần lập kế hoạch riêng. Không thêm node vào production chỉ bằng cách sao chép data directory của Core sang máy khác.

## 13. Quy trình quyết định chuyển từ single-node

### Bước 1 — Xác định yêu cầu availability

Trả lời:

- Dịch vụ được phép downtime bao lâu mỗi tháng?
- Có chấp nhận downtime khi nâng cấp hoặc bảo trì không?
- Mất một host có được phép dừng ingest không?
- Dashboard/query có cần phục vụ khi một node lỗi không?
- RPO và RTO mục tiêu là bao nhiêu?

Nếu ứng dụng chấp nhận phục hồi từ backup trong vài giờ, single-node với DR tốt có thể đủ. Nếu cần tiếp tục nhận write/query khi một node hỏng, phải chọn HA architecture.

### Bước 2 — Xác định nguyên nhân chạm giới hạn

Phân biệt:

- CPU bão hòa do ingest.
- Query concurrency hoặc query plan quá nặng.
- RAM/index/cardinality pressure.
- Disk IOPS hoặc dung lượng.
- Network hoặc object-store latency.
- Downtime do một node là failure domain duy nhất.

Nếu chỉ query bị nghẽn, InfluxDB 3 Enterprise có thể scale query nodes độc lập. Nếu ingest bị nghẽn, thêm ingest nodes hoặc tối ưu batching/IO threads. Nếu mục tiêu là chống host failure, cần topology HA chứ không chỉ thêm CPU.

### Bước 3 — Chọn mô hình dữ liệu và sản phẩm

- Workload InfluxQL/Kapacitor v1 đã ổn định: đánh giá Enterprise v1 cluster.
- Workload mới hoặc cần SQL/object store: đánh giá InfluxDB 3 Enterprise.
- Core hiện tại đủ cho một node nhưng cần HA: đánh giá upgrade Enterprise.
- Muốn vận hành trên Kubernetes: đánh giá InfluxDB Clustered.
- Không muốn quản trị server: đánh giá Cloud Dedicated.

### Bước 4 — Thiết kế failure domains

- Đặt node trên host/VM độc lập.
- Nếu cần chịu lỗi zone, phân bố node theo zone.
- Không để mọi node và object store phụ thuộc một rack hoặc một đường mạng duy nhất.
- Xác định cách client tìm endpoint mới sau failover.
- Xác định hành vi khi load balancer hoặc DNS gặp lỗi.

### Bước 5 — Load test và failover test

Không chọn số node chỉ từ số lượng điểm ghi trung bình. Dùng workload gần production, bao gồm giờ cao điểm, query nặng, backup và compaction. Sau đó mô phỏng mất một node để xác nhận SLA.

## 14. Kiểm thử HA và DR

Một cluster chỉ được coi là đáp ứng yêu cầu sau khi đã thử tình huống lỗi.

### 14.1. Kiểm thử Enterprise v1

Trong môi trường staging:

1. Xác nhận ba meta nodes và quorum.
2. Xác nhận số data nodes và RF của từng retention policy.
3. Ghi dữ liệu vào các shard có RF=2.
4. Tạm dừng một data node.
5. Kiểm tra query trên shard có replica còn lại.
6. Gửi write với consistency level đã chọn.
7. Theo dõi hinted handoff queue.
8. Khởi động lại node và xác nhận queue được drain.
9. Kiểm tra metadata operation và quorum sau khi node trở lại.
10. Ghi lại downtime, write error, query latency và dữ liệu bị thiếu nếu có.

Không cố tình dừng hai meta nodes trên production để thử quorum. Thực hiện test failover trong môi trường cô lập có kế hoạch.

### 14.2. Kiểm thử Enterprise v3

Trong môi trường staging:

1. Kiểm tra hai node có cùng cluster ID và node ID khác nhau.
2. Xác nhận cả hai truy cập cùng object store.
3. Chạy object-store semantic check theo version hỗ trợ.
4. Gửi write và query qua load balancer.
5. Dừng một node.
6. Xác nhận client được route tới node còn lại.
7. Kiểm tra query đọc được dữ liệu mới và dữ liệu lịch sử theo tính năng/version.
8. Xác nhận compaction và catalog vẫn hoạt động theo topology.
9. Khởi động lại node và kiểm tra trạng thái đồng bộ.
10. Kiểm tra object-store availability riêng biệt.

Nếu object store bị lỗi, hai InfluxDB nodes có thể cùng không truy cập được dữ liệu. Cần test cả tình huống storage/network chung, không chỉ dừng một tiến trình database.

### 14.3. Đo RPO và RTO

| Chỉ số | Cách đo |
|---|---|
| RPO thực tế | Khoảng cách giữa timestamp dữ liệu cuối cùng có thể xác minh và thời điểm lỗi |
| RTO thực tế | Thời gian từ khi lỗi bắt đầu đến khi ứng dụng đọc/ghi thành công trở lại |
| Write availability | Tỷ lệ write request thành công trong cửa sổ failover |
| Query availability | Tỷ lệ query thành công và p95/p99 latency trong failover |
| Recovery lag | Thời gian replication/hinted handoff/object-store state trở lại bình thường |

So sánh kết quả với SLA đã thống nhất. Nếu RPO/RTO không đạt, thay đổi replication, consistency, storage, routing hoặc quy trình DR rồi thử lại.

## 15. Những lỗi thiết kế thường gặp

| Triệu chứng/thiết kế | Vì sao sai | Cách xử lý |
|---|---|---|
| Hai OSS nodes sau một load balancer | Không có replication hoặc shared metadata | Dùng Enterprise cluster hoặc tự xây replication/failover có đối soát |
| Hai Core nodes cùng bucket S3 và cho rằng đã HA | Core vẫn là single-node; object store không tự điều phối node | Dùng InfluxDB 3 Enterprise multi-node |
| Ba container trên cùng một host | Một lỗi host làm mất cả ba | Phân bố node qua host/failure domain độc lập |
| Enterprise v1 chỉ có một data node | Không có data replica để chịu lỗi node | Dùng ít nhất hai data nodes và RF phù hợp |
| Enterprise v1 chỉ có một meta node | Không có quorum HA | Dùng ba meta nodes độc lập |
| RF=2 nhưng consistency=all | Một replica lỗi có thể làm write bị trả lỗi | Chọn consistency theo durability và availability yêu cầu |
| Chỉ tăng RF nhưng không tăng data nodes | Không đủ node để đặt bản sao độc lập | Đảm bảo số data nodes đáp ứng RF |
| Chia sẻ local data-dir giữa nhiều Core/Enterprise processes | Không phải shared storage cluster protocol | Dùng shared object store đúng kiến trúc Enterprise; data-dir riêng từng node |
| Dùng NFS làm shared data-dir | Không phải cách triển khai multi-node được hỗ trợ | Dùng S3/Azure/GCS theo yêu cầu Enterprise |
| Object store không có strong consistency | Catalog có thể stale hoặc split-brain | Kiểm tra semantics và chạy object-store-check |
| Hai compactor cùng ghi chung object store | Có thể gây xung đột/corruption trong topology chỉ hỗ trợ một compactor | Chỉ định đúng compactor theo storage engine/version |
| Backup cùng volume với database | Mất host/volume có thể làm mất cả hai | Có bản sao offsite/immutable và restore test |
| Không thử failover | Không biết load balancer, client và storage phản ứng thế nào | Diễn tập định kỳ, ghi RPO/RTO |

## 16. Bài thực hành: chọn HA cho nền tảng metrics

Một nền tảng giám sát thu thập metrics từ 2.000 máy chủ và cảm biến. Dashboard vận hành cần đọc liên tục; hệ thống ghi dữ liệu 24/7. Nhóm vận hành đặt mục tiêu: một node database có thể hỏng mà write/query vẫn tiếp tục.

### 16.1. Phân tích yêu cầu

- Availability: cần tiếp tục phục vụ khi một database node lỗi.
- Ingest: có writer liên tục, cần routing tới node khỏe.
- Query: nhiều dashboard và truy vấn điều tra.
- Storage: dữ liệu cần lưu lâu dài, backup độc lập.
- Operations: cần giám sát node, object store, queue và failover.

Single-node OSS/Core không đáp ứng yêu cầu HA native này. Tăng CPU/RAM chỉ cải thiện capacity, không loại bỏ single point of failure.

### 16.2. Lựa chọn cho workload v1 hiện hữu

Nếu ứng dụng phụ thuộc InfluxQL và Kapacitor:

- Dùng InfluxDB Enterprise v1 cluster.
- Bố trí ba meta nodes.
- Bố trí ít nhất hai data nodes.
- Chọn RF=2 cho retention policy cần redundancy.
- Chọn write consistency theo yêu cầu của ứng dụng.
- Theo dõi hinted handoff và shard availability.
- Đặt load balancer trước các data nodes.

### 16.3. Lựa chọn cho workload v3 mới

Nếu workload phù hợp SQL/InfluxQL và kiến trúc v3:

- Dùng InfluxDB 3 Enterprise multi-node.
- Dùng shared object store có consistency semantics được hỗ trợ.
- Tối thiểu hai node read-write cho HA cơ bản.
- Cấu hình unique node IDs và shared cluster ID.
- Thêm query nodes nếu dashboard/query cần scale độc lập.
- Tách compactor nếu compaction cạnh tranh tài nguyên.
- Dùng load balancer route write/query theo mode.
- Backup catalog và dữ liệu theo quy trình riêng.

### 16.4. Lập bảng kiểm chứng

| Kiểm tra | Kết quả cần đạt |
|---|---|
| Một node dừng | Node còn lại vẫn nhận write/query |
| Object store hoạt động | Catalog và dữ liệu vẫn truy cập được |
| Load balancer | Không gửi request tới node unhealthy |
| Write test | Không mất dữ liệu vượt RPO |
| Query test | Query dashboard thành công trong giới hạn SLA |
| Node phục hồi | Node quay lại và đọc trạng thái cluster đúng |
| Compaction | Không có hai compactor trái quy định cùng ghi |
| Backup/restore | Có thể phục hồi độc lập với HA cluster |

## 17. Checklist trước khi đưa production

### Kiến trúc

- [ ] Đã xác định rõ OSS 1.x, OSS 2.x, Core, Enterprise v1 hay Enterprise v3.
- [ ] Đã xác định yêu cầu HA khác với yêu cầu DR.
- [ ] Đã xác định RPO, RTO và downtime bảo trì chấp nhận được.
- [ ] Không coi load balancer là replication.
- [ ] Không coi object storage đơn lẻ là HA cho Core.
- [ ] Node đặt trên failure domains phù hợp.

### Enterprise v1

- [ ] Có ba meta nodes độc lập cho quorum.
- [ ] Có ít nhất hai data nodes khi cần redundancy.
- [ ] RF của retention policy phù hợp số data nodes.
- [ ] Write consistency được chọn theo semantics nghiệp vụ.
- [ ] Hinted handoff được giám sát và có disk headroom.
- [ ] Đã hiểu shard group hiện có không tự scale-out khi thêm node.

### Enterprise v3

- [ ] Có ít nhất hai node cho HA cơ bản.
- [ ] Mỗi node có node ID riêng, cùng cluster ID.
- [ ] Các node dùng chung object store được hỗ trợ.
- [ ] Không dùng file object store cho multi-node.
- [ ] Không chia sẻ data directory giữa các node.
- [ ] Object store đáp ứng GET/LIST read-after-write và conditional PUT.
- [ ] Đã chạy object-store-check nếu version hỗ trợ.
- [ ] Ingest/query routing đúng server modes.
- [ ] Compactor được bố trí theo storage engine/version.
- [ ] Có backup catalog và data độc lập.

### Vận hành

- [ ] Có health checks và load balancer failover.
- [ ] Có dashboard node, ingest, query, storage và object-store latency.
- [ ] Có cảnh báo replication lag/hinted handoff hoặc node state.
- [ ] Có quy trình rolling upgrade phù hợp version.
- [ ] Đã test mất một node trong staging.
- [ ] Đã test object-store outage hoặc network partition có kiểm soát.
- [ ] Đã đo RPO/RTO thực tế.
- [ ] Có backup ngoài cluster và restore test định kỳ.

## 18. Phạm vi phiên bản và lưu ý tương thích

| Sản phẩm/phiên bản | Lưu ý triển khai |
|---|---|
| InfluxDB OSS 1.13 | Single-node; không hỗ trợ clustering |
| InfluxDB OSS 2.x | Self-managed single-node; không có cluster HA native |
| InfluxDB 3 Core | Open-source single-node; local hoặc object storage không biến thành cluster |
| InfluxDB Enterprise v1 | Cluster meta/data nodes; RF và consistency theo retention policy |
| InfluxDB 3 Enterprise | Single-node hoặc multi-node; HA/read replicas dùng shared object store |
| InfluxDB 3 Enterprise 3.10+ | Có object-store-check để xác minh semantics object store |
| InfluxDB 3 Enterprise 3.11+ | Storage engine mặc định cho cluster mới có thay đổi so với Parquet engine cũ; kiểm tra tài liệu cấu hình đúng engine |
| InfluxDB Clustered | Cluster v3 thương mại được triển khai và quản lý bằng Kubernetes |
| InfluxDB Cloud Dedicated | Dịch vụ managed single-tenant cluster |

Các tùy chọn mode, compaction, storage engine và upgrade order thay đổi theo release. Khi nâng cấp cluster, đọc release notes và upgrade guide của đúng phiên bản; không trộn cấu hình của Parquet storage engine cũ với upgraded storage engine mới.

## 19. Kết luận

InfluxDB OSS 1.x, OSS 2.x và InfluxDB 3 Core đều phù hợp cho triển khai một nút khi workload và yêu cầu availability cho phép. Một nút có thể được scale-up bằng CPU, RAM và storage tốt hơn, nhưng vẫn là single point of failure. Backup và load balancer không tự tạo replication hay failover.

Khi cần HA native, chọn kiến trúc có hỗ trợ clustering: Enterprise v1 dùng ba meta nodes, data nodes và replication factor; InfluxDB 3 Enterprise dùng tối thiểu hai node, shared object store và read replicas, sau đó có thể tách ingest/query/compaction để scale theo workload. Object store là dependency quan trọng của cluster v3 nên phải đáp ứng consistency semantics và được vận hành như một thành phần production.

Quyết định cuối cùng phải dựa trên SLA, RPO/RTO, workload, phiên bản và năng lực vận hành. Chỉ đưa kiến trúc vào production sau khi đã kiểm thử mất node, storage/network failure, failover routing và restore độc lập.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB OSS 1 — High availability and clustering limitation: https://docs.influxdata.com/influxdb/v1/high_availability/
2. InfluxDB OSS 1 — Hardware sizing guidelines, single-node vs cluster: https://docs.influxdata.com/influxdb/v1/guides/hardware_sizing/
3. InfluxDB OSS 1 — Replication factor behavior in OSS: https://docs.influxdata.com/influxdb/v1/query_language/manage-database/
4. InfluxDB Enterprise v1 — Clustering architecture, meta nodes and data nodes: https://docs.influxdata.com/enterprise_influxdb/v1/concepts/clustering/
5. InfluxDB Enterprise v1 — Features, replication and availability: https://docs.influxdata.com/enterprise_influxdb/v1/features/
6. InfluxDB Enterprise v1 — Meta node installation and HA requirements: https://docs.influxdata.com/enterprise_influxdb/v1/introduction/installation/meta_node_installation/
7. InfluxDB 3 — Which InfluxDB 3 should I use?: https://docs.influxdata.com/influxdb3/which-influxdb-3/
8. InfluxDB 3 Core — Install and single-node deployment: https://docs.influxdata.com/influxdb3/core/install/
9. InfluxDB 3 Enterprise — Create a multi-node cluster: https://docs.influxdata.com/influxdb3/enterprise/get-started/multi-server/
10. InfluxDB 3 Enterprise — Configure specialized cluster nodes and scale ingest/query: https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/
11. InfluxDB 3 Enterprise — Object storage consistency requirements: https://docs.influxdata.com/influxdb3/enterprise/admin/object-storage/
12. InfluxDB 3 Enterprise — Upgrade from Core: https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade-from-core/
13. InfluxDB Clustered — Kubernetes-based HA deployment: https://docs.influxdata.com/influxdb3/clustered/
14. InfluxDB Cloud Dedicated — Managed InfluxDB 3 cluster: https://docs.influxdata.com/influxdb3/cloud-dedicated/
15. InfluxDB Enterprise v1 — Single-server Enterprise is not HA: https://docs.influxdata.com/enterprise_influxdb/v1/introduction/installation/single-server/
16. InfluxData platform — Product deployment models, including OSS v2 single-node: https://docs.influxdata.com/platform/introduction/

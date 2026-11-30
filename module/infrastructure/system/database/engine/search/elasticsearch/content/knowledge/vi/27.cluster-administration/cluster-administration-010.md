# Phân tách vai trò node theo tải ingest, search và lưu trữ

Một cluster Elasticsearch có thể phải tiếp nhận hàng triệu event mỗi ngày, phục vụ truy vấn tương tác và giữ dữ liệu trong nhiều tháng hoặc nhiều năm. Ba loại tải này có đặc điểm khác nhau: ingest tiêu thụ CPU để parse và chuẩn hóa dữ liệu, search cần CPU và bộ nhớ để chạy truy vấn cũng như tổng hợp kết quả, còn lưu trữ cần dung lượng đĩa, I/O và chính sách giữ dữ liệu phù hợp. Nếu mọi tải cùng cạnh tranh trên một nhóm node, một đợt bulk ingest lớn hoặc một truy vấn aggregation nặng có thể ảnh hưởng đến các luồng còn lại.

Elasticsearch cho phép gán role cho node để phân tách trách nhiệm. Có thể dành node cho ingest pipeline, dùng coordinating-only node làm điểm tiếp nhận và điều phối truy vấn, đồng thời phân tầng data node theo đặc tính lưu trữ như hot, warm, cold và frozen. Master-eligible node nên có tài nguyên ổn định để quản lý cluster state. Thiết kế tốt giúp mở rộng từng loại tải độc lập, nhưng cần giữ kiến trúc đủ đơn giản để vận hành và giám sát.

## 1. Phân biệt role của node và loại workload

Node role xác định node có thể đảm nhiệm những chức năng nào. Một số role quan trọng:

| Role | Trách nhiệm | Tải thường gặp |
|---|---|---|
| `master` | Tham gia bầu master và quản lý cluster state | Điều phối cluster, metadata, allocation |
| `ingest` | Thực thi ingest pipeline processor | Parse, enrich, chuẩn hóa và biến đổi event trước khi lập chỉ mục |
| `data_hot` | Lưu dữ liệu đang được ghi thường xuyên và truy vấn nhiều | Ingest/indexing, search nóng, I/O cao |
| `data_warm` | Lưu dữ liệu ít thay đổi hơn nhưng vẫn cần truy cập thường xuyên | Search lịch sử, dung lượng lớn hơn và chi phí thấp hơn hot |
| `data_cold` | Lưu dữ liệu ít được truy vấn, vẫn cần khả năng tìm kiếm | Search không thường xuyên, ưu tiên chi phí lưu trữ |
| `data_frozen` | Phục vụ dữ liệu frozen, thường dựa trên searchable snapshots | Dung lượng lớn, truy vấn thưa và có độ trễ cao hơn |
| `data_content` | Lưu dữ liệu không theo mô hình time series | Dữ liệu nội dung, catalog, hồ sơ hoặc dữ liệu ứng dụng |

Elasticsearch không có một node role độc lập tên `search`. Tác vụ search thường được phân chia giữa coordinating node và data node: coordinating node nhận request, phân phối truy vấn đến các shard phù hợp, thu thập và reduce kết quả; data node thực hiện phần truy vấn trên shard mà nó lưu. Vì vậy, khi nói đến “tách node search”, kiến trúc thường dùng coordinating-only node chuyên nhận search traffic, kết hợp với data node có tài nguyên phù hợp cho query execution.

Một node có thể mang nhiều role. Trong cluster nhỏ, cách này giúp giảm số máy và chi phí. Trong cluster lớn, tách role chuyên dụng giúp cô lập tài nguyên và mở rộng theo workload. Role chỉ định khả năng của node; nó không tự động bảo đảm traffic được gửi đúng nơi. Load balancer, client endpoint, allocation policy và ILM phải được cấu hình đồng bộ.

## 2. Kiến trúc phân tách ingest, search và storage

Một kiến trúc tham chiếu có thể tổ chức như sau:

```mermaid
flowchart TB
    P[Ứng dụng, Agent, Beats, Logstash] --> ILB[Ingest Load Balancer]
    ILB --> IN[Dedicated ingest nodes]
    IN --> HOT[Hot data tier]
    C[Search clients] --> SLB[Search Load Balancer]
    SLB --> CO[Coordinating-only nodes]
    CO --> HOT
    CO --> WARM[Warm data tier]
    CO --> COLD[Cold data tier]
    CO --> FROZEN[Frozen tier / searchable snapshots]
    M[Admin và cluster coordination] --> MASTER[Dedicated master-eligible nodes]
    HOT --> WARM
    WARM --> COLD
    COLD --> FROZEN
```

Luồng ingest đi qua ingest node để thực thi pipeline, sau đó document được index vào primary shard trên data node thích hợp, thường là hot tier đối với dữ liệu mới. Luồng search đi qua coordinating-only node để phân phối truy vấn đến shard trên các data tier và tổng hợp kết quả. Master-eligible node quản lý cluster state và không nên bị kéo vào các workload dữ liệu nặng.

Sơ đồ chỉ là mô hình tham khảo. Một số hệ thống không cần cold/frozen tier; một số khác không cần dedicated ingest node vì pipeline đơn giản và lưu lượng thấp. Nên bắt đầu từ số liệu tải thực tế, xác định điểm tranh chấp tài nguyên rồi mới tách role.

## 3. Dedicated ingest node

Ingest node thực thi các processor trong Elasticsearch ingest pipeline trước khi document được lập chỉ mục. Những processor như `grok`, `date`, `geoip`, `rename`, `set`, `script` hoặc `enrich` có thể tiêu thụ CPU và bộ nhớ, đặc biệt khi xử lý log có cấu trúc phức tạp hoặc enrichment lớn.

Khi pipeline trở thành nút thắt, có thể tách ingest node để phần tiền xử lý không cạnh tranh trực tiếp với workload search và lưu trữ. Ví dụ cấu hình node chỉ có ingest role:

```yaml
cluster.name: production-search
node.name: es-ingest-01
node.roles: [ ingest ]
network.host: 10.0.10.11
discovery.seed_hosts:
  - es-master-01.internal:9300
  - es-master-02.internal:9300
  - es-master-03.internal:9300
```

Đưa ingest traffic qua một endpoint riêng hoặc load balancer trỏ đến các ingest node. Ví dụ Logstash có thể gửi dữ liệu đến ingest endpoint và chọn pipeline khi ghi:

```ruby
output {
  elasticsearch {
    hosts => [
      "https://es-ingest-01.internal:9200",
      "https://es-ingest-02.internal:9200"
    ]
    index => "logs-orders-%{+YYYY.MM.dd}"
    pipeline => "orders-normalize"
  }
}
```

Khi ứng dụng hoặc Agent ghi trực tiếp, cấu hình output tương tự cần trỏ đến ingest endpoint. Nếu request yêu cầu chạy ingest pipeline, phải bảo đảm request được gửi qua node có ingest role. Với pipeline mặc định của index hoặc pipeline chỉ định ở request, hãy kiểm tra luồng request và cấu hình node role để tránh lỗi khi không có ingest node phù hợp.

Dedicated ingest node chỉ giảm tải phần xử lý pipeline. Sau khi pipeline hoàn tất, document vẫn cần được chuyển đến primary shard trên data node; hot data node vẫn chịu chi phí indexing, translog, refresh, merge và lưu trữ. Vì vậy, thêm ingest node không thay thế việc mở rộng hot tier nếu bottleneck nằm ở indexing hoặc disk I/O của data node.

### Khi nào nên tách ingest?

- Pipeline có nhiều `grok`, script, enrich hoặc bước parse tốn CPU.
- Bulk request lớn làm CPU data node tăng mạnh trước khi thao tác đến shard.
- Ingest traffic có thể tăng đột biến và cần scale độc lập.
- Cần giới hạn tài nguyên của bước tiền xử lý để bảo vệ search latency.

Nếu pipeline chỉ gồm vài processor nhẹ và ingest rate thấp, dùng ingest role trên các node hiện có có thể đơn giản hơn. Theo dõi ingest count, current, failed và time để quyết định có cần tách.

## 4. Coordinating-only node cho search traffic

Mọi node trong Elasticsearch đều có khả năng đảm nhiệm vai trò coordinating ở mức cơ bản. Một coordinating-only node là node không mang các role chuyên biệt khác; nó nhận request từ client, phân phối request đến shard, thu thập kết quả và thực hiện reduce/final aggregation trước khi trả response.

Ví dụ cấu hình coordinating-only node:

```yaml
cluster.name: production-search
node.name: es-search-coord-01
node.roles: []
network.host: 10.0.20.11
discovery.seed_hosts:
  - es-master-01.internal:9300
  - es-master-02.internal:9300
  - es-master-03.internal:9300
```

`node.roles: []` có nghĩa node không nhận các role chuyên biệt như master, data hay ingest. Node vẫn tham gia cluster và làm coordinating node. Nếu môi trường cần remote cluster client hoặc một role khác, phải khai báo role tương ứng thay vì dùng mảng rỗng.

Đưa search clients qua search load balancer trỏ đến các coordinating-only node. Khi nhận search request, coordinating node xác định shard cần truy vấn, gửi request đến các shard copy phù hợp, thu thập top hits hoặc aggregation result rồi reduce kết quả. Phần truy vấn trên từng shard vẫn chạy ở data node.

Coordinating-only node hữu ích khi:

- Có nhiều client và cần một tầng endpoint riêng cho search.
- Truy vấn có nhiều shard, nhiều aggregation hoặc response lớn khiến bước reduce tiêu tốn CPU và heap.
- Cần tách connection handling và request coordination khỏi ingest endpoint.
- Muốn scale số lượng request coordinator độc lập với dung lượng shard.

Không nên xem coordinating-only node là nơi thực thi toàn bộ search. Nếu data node thiếu CPU, heap, cache hoặc I/O, thêm coordinator sẽ không giải quyết được nút thắt ở shard. Với truy vấn aggregation lớn, coordinator cũng có thể cần nhiều heap và network bandwidth; không nên cấp cấu hình quá nhỏ.

### Phân tách endpoint theo loại traffic

Một hệ thống có thể công bố ba endpoint nội bộ:

| Endpoint | Node pool | Client điển hình | Mục đích |
|---|---|---|---|
| `es-ingest.internal` | Ingest nodes | Elastic Agent, Beats, Logstash, producer | Thực thi ingest pipeline và chuyển document đến data tier |
| `es-search.internal` | Coordinating-only nodes | API backend, dashboard, analytics client | Điều phối search và reduce kết quả |
| `es-admin.internal` | Master-eligible hoặc endpoint quản trị được kiểm soát | Công cụ quản trị, automation | Cluster management và thao tác vận hành có quyền cao |

Không nhất thiết phải mở endpoint quản trị trực tiếp đến master node; có thể dùng coordinating endpoint riêng với quyền hạn chế. Điểm quan trọng là tách luồng và quyền truy cập, đồng thời bảo đảm client có thể retry khi một node trong pool tạm thời không sẵn sàng.

## 5. Phân tầng data node theo đặc tính lưu trữ

Data tier cho phép đặt dữ liệu theo vòng đời và tần suất truy cập. Thay vì buộc mọi index ở cùng nhóm node, có thể đưa dữ liệu mới vào hot tier rồi chuyển dần sang warm hoặc cold khi ít thay đổi và ít được truy vấn.

| Data tier | Đặc tính dữ liệu | Phần cứng thường cân nhắc | Workload phù hợp |
|---|---|---|---|
| Hot (`data_hot`) | Dữ liệu mới, đang ingest và được truy vấn thường xuyên | SSD nhanh, CPU và IOPS cao | Indexing liên tục, dashboard realtime, truy vấn gần thời gian thực |
| Warm (`data_warm`) | Dữ liệu ít thay đổi, vẫn được truy vấn tương đối thường xuyên | SSD dung lượng lớn hoặc storage cân bằng | Log vài ngày/tuần, báo cáo lịch sử |
| Cold (`data_cold`) | Dữ liệu ít truy vấn, vẫn cần tìm kiếm | Storage dung lượng lớn, chi phí thấp hơn | Audit/log lưu giữ dài hạn có truy vấn không thường xuyên |
| Frozen (`data_frozen`) | Dữ liệu rất ít truy vấn, thường dùng searchable snapshots | Cache và storage cho searchable snapshots; độ trễ có thể cao | Điều tra hiếm gặp, tuân thủ lưu trữ dài hạn |
| Content (`data_content`) | Dữ liệu không theo vòng đời time series | Cân bằng giữa dung lượng và hiệu năng | Catalog, sản phẩm, hồ sơ và nội dung ứng dụng |

Các tier là chính sách phân bổ và đặc tính node; chúng không tự động biến storage chậm thành storage có hiệu năng như SSD. Cold và frozen có các trade-off riêng. Frozen tier thường dựa trên searchable snapshots và repository snapshot đã cấu hình; cần tính đến độ trễ cache, chi phí truy cập repository và khả năng phục hồi.

Ví dụ cấu hình hot và warm node:

```yaml
# Hot data node
node.name: es-hot-01
node.roles: [ data_hot ]
```

```yaml
# Warm data node
node.name: es-warm-01
node.roles: [ data_warm ]
```

Node tier có thể được triển khai trên các nhóm máy khác nhau. Cần bảo đảm cluster có đủ node trong từng tier để đáp ứng replica, shard allocation awareness và mức chịu lỗi. Một tier chỉ có một node có thể khiến replica không thể được phân bổ trong cùng tier hoặc làm mất dự phòng khi node đó gặp sự cố.

## 6. Đưa index vào đúng data tier bằng ILM

Với dữ liệu time series, Index Lifecycle Management (ILM) thường là cơ chế phù hợp để chuyển index qua các phase theo tuổi hoặc ngưỡng dung lượng. Ví dụ: dữ liệu mới được ghi ở hot tier, sau rollover chuyển sang warm để giảm shard count và tối ưu segment, rồi được xóa khi hết thời hạn lưu giữ.

Ví dụ policy đơn giản:

```http
PUT _ilm/policy/orders-logs-policy
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "50gb",
            "max_age": "1d"
          }
        }
      },
      "warm": {
        "min_age": "7d",
        "actions": {
          "shrink": {
            "number_of_shards": 1
          },
          "forcemerge": {
            "max_num_segments": 1
          }
        }
      },
      "delete": {
        "min_age": "30d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
```

Gắn policy vào data stream template bằng setting `index.lifecycle.name`:

```http
PUT _index_template/orders-logs-template
{
  "index_patterns": ["logs-orders-*"],
  "data_stream": {},
  "template": {
    "settings": {
      "index.lifecycle.name": "orders-logs-policy"
    }
  }
}
```

Trong các cấu hình data tier hiện đại, ILM có thể tự điều phối việc migrate index sang tier phù hợp ở warm/cold phase nếu không bị thay thế bởi allocation action tùy chỉnh. Hãy kiểm tra `index.routing.allocation.include._tier_preference` và trạng thái ILM để xác nhận index đang được đặt đúng tier.

Ví dụ kiểm tra index và tier preference:

```http
GET orders-logs-*/_settings?flat_settings=true&filter_path=*.settings.index.lifecycle.*,*.settings.index.routing.allocation.*
GET orders-logs-*/_ilm/explain
```

Không nên đặt allocation filter thủ công xung đột với tier preference hoặc policy ILM. Nếu một index bị ép vào tier không tồn tại hoặc không đủ node, shard có thể unassigned và health chuyển yellow/red. Với data stream, rollover tạo backing index mới; các backing index cũ có thể đi qua warm/cold theo policy trong khi write index tiếp tục ở hot tier.

## 7. Kết hợp role trong cluster nhỏ và cluster production

Không phải cluster nào cũng cần năm nhóm node tách biệt. Số role và cách tách cần dựa trên tải, SLA, dung lượng và fault domain.

| Quy mô | Kiến trúc có thể cân nhắc | Ghi chú |
|---|---|---|
| Development một node | Một node có các role mặc định | Đơn giản để học; không có khả năng chịu lỗi và thường đặt replica bằng 0 |
| Cluster nhỏ ba node | Ba node vừa master/data/ingest theo nhu cầu | Giảm chi phí, nhưng ingest/search/storage cạnh tranh tài nguyên |
| Production tải vừa | Ba master chuyên dụng; data hot/warm; ingest role trên data hoặc node riêng; coordinating pool khi cần | Tách master trước, sau đó tách ingest/coordinator khi có số liệu chứng minh |
| Production tải lớn | Master riêng; ingest pool; coordinating pool; hot/warm/cold/frozen data tiers | Scale từng pool theo CPU, I/O, query, ingest rate và retention |

Một cấu hình production tham khảo có thể gồm ba master-eligible node, hai ingest node, hai coordinating-only node, ba hot data node và một nhóm warm/cold node. Số lượng này chỉ là ví dụ topology; cần tính shard count, replica, dung lượng tăng trưởng và số node tối thiểu cho mỗi tier trước khi triển khai.

Tránh tạo quá nhiều pool nhỏ. Mỗi pool thêm chi phí triển khai, TLS, giám sát, nâng cấp và xử lý sự cố. Một node chuyên dụng nhưng không có đủ tải vẫn tiêu tốn tài nguyên và làm tăng độ phức tạp.

## 8. Lập kế hoạch capacity theo từng loại tải

Khi tách role, cần đo tải của từng tầng thay vì chỉ nhìn CPU tổng thể:

**Ingest:** theo dõi event/second, bulk size, thời gian pipeline, số event failed, processor tốn CPU và queue/rejection. Pipeline `grok` phức tạp hoặc enrich lookup lớn có thể cần nhiều CPU và heap. Kiểm tra ingest stats:

```http
GET _nodes/stats/ingest?filter_path=nodes.*.name,nodes.*.ingest
```

**Search coordination:** theo dõi request/second, latency p95/p99, số shard tham gia mỗi query, kích thước response, aggregation reduce time, heap và circuit breaker. Coordinator cần network throughput và heap đủ cho kết quả từ nhiều shard.

**Data tier:** theo dõi dung lượng disk, disk watermark, IOPS, indexing/search thread pool, merge, refresh, translog, shard size và recovery. Hot tier thường cần tốc độ ghi cao; warm/cold cần cân đối dung lượng và khả năng phục vụ truy vấn lịch sử.

**Master:** theo dõi heap, CPU, pending cluster tasks, thời gian publish cluster state và log election. Master không nên chạy pipeline nặng hoặc nhận search traffic trực tiếp nếu mục tiêu là cô lập điều phối.

Một số API tổng quan:

```http
GET _nodes/stats/ingest,indices,thread_pool,jvm,fs,process
GET _cat/nodes?v&h=name,roles,cpu,heap.percent,ram.percent,disk.used_percent
GET _cat/allocation?v
GET _cluster/health?level=indices
```

Scale ingest node khi pipeline processing là bottleneck; scale coordinator khi request coordination/reduce là bottleneck; scale data tier khi shard-level query, indexing hoặc disk là bottleneck. Không scale một tầng chỉ vì CPU của tầng khác cao.

## 9. Bảo mật và định tuyến traffic

Khi có nhiều endpoint, cần bảo vệ từng pool bằng TLS và xác thực. Dùng API key hoặc user role với quyền tối thiểu cho producer, search service và automation. Ví dụ producer chỉ cần quyền ghi vào một data stream; search service chỉ cần quyền đọc index liên quan. Không cấp quyền cluster admin cho client ingest hoặc client search thông thường.

Một số nguyên tắc:

- Dùng DNS hoặc load balancer riêng cho ingest và search, health check theo node pool.
- Cấu hình timeout và retry hợp lý; tránh retry vô hạn khiến tải tăng gấp bội khi cluster đang quá tải.
- Với Bulk API, xử lý lỗi từng item và chỉ retry lỗi tạm thời.
- Không để client bên ngoài truy cập trực tiếp node master.
- Giữ transport TLS cho giao tiếp node-to-node và HTTP TLS cho client.
- Khi thay đổi node role, bảo đảm discovery seed, firewall và security configuration cho phép node tham gia cluster đúng cách.

## 10. Triển khai thay đổi role an toàn

Node role là cấu hình tĩnh của node và thay đổi thường yêu cầu restart. Không nên thay role đồng loạt trên nhiều node, đặc biệt với master-eligible node hoặc data node đang giữ shard quan trọng.

Quy trình thay đổi có kiểm soát:

1. Ghi nhận role hiện tại, node ID, shard allocation, cluster health và tải của node.
2. Xác định role mới và kiểm tra node đó có đáp ứng yêu cầu disk, CPU, heap, network và fault domain không.
3. Với node data, kiểm tra replica và khả năng di chuyển shard trước khi dừng node. Với master-eligible node, kiểm tra quorum và voting configuration.
4. Cập nhật `node.roles` trong cấu hình, giữ nguyên cluster name, transport TLS và discovery settings phù hợp.
5. Restart từng node theo rolling procedure; chờ node join lại, role xuất hiện đúng và shard recovery ổn định trước khi tiếp tục.
6. Cập nhật load balancer hoặc client endpoint để traffic đi đến pool mới.
7. Theo dõi ingest latency, search p95/p99, indexing rejection, disk watermark, cluster health và pending tasks.

Kiểm tra role sau khi node tham gia:

```http
GET _cat/nodes?v&h=name,ip,node.role,master
GET _nodes?filter_path=nodes.*.name,nodes.*.roles
```

Nếu node mới không join, không xóa data path hoặc bootstrap cluster mới để khắc phục. Kiểm tra cluster name, transport TLS, discovery, version compatibility và log node trước khi thử lại.

## 11. Những lỗi thiết kế thường gặp

| Lỗi | Tác động | Cách khắc phục |
|---|---|---|
| Gửi pipeline-heavy ingest đến coordinating-only node không có ingest role | Pipeline không có node phù hợp để thực thi | Định tuyến request qua ingest node hoặc giữ ingest role trên node nhận request |
| Thêm ingest node nhưng hot data tier vẫn quá tải | Pipeline nhẹ hơn nhưng indexing vẫn nghẽn tại data node | Đo indexing pressure, merge, disk I/O và mở rộng hot tier nếu cần |
| Nghĩ coordinating-only node thực hiện query trên shard | Scale coordinator nhưng data node vẫn là bottleneck | Theo dõi query execution và shard-level load trên data node |
| Dùng một node cho cả master, ingest, search và storage trong production lớn | Các loại tải tranh chấp CPU, heap và I/O | Tách role theo bottleneck và SLA |
| Chuyển index sang warm/cold bằng allocation filter xung đột ILM | Shard unassigned, health yellow/red | Dùng tier preference/ILM nhất quán và kiểm tra Explain API |
| Cold/frozen tier không có đủ node hoặc snapshot repository | Không thể cấp phát hoặc phục vụ searchable snapshot | Kiểm tra topology, repository, cache và cấu hình tier trước khi chuyển dữ liệu |
| Tách quá nhiều node pool nhỏ | Tăng chi phí và độ phức tạp vận hành | Chỉ tách khi số liệu cho thấy lợi ích rõ ràng |

## 12. Checklist chọn kiến trúc

- [ ] Đã phân loại workload: ingest pipeline, search coordination, shard-level query và storage.
- [ ] Đã xác định role cần thiết: master, ingest, coordinating-only và data tiers.
- [ ] Đã chọn endpoint/load balancer riêng cho ingest và search nếu cần cô lập traffic.
- [ ] Đã xác định hot/warm/cold/frozen theo tần suất ghi, truy vấn, retention và chi phí.
- [ ] Đã kiểm tra replica, số node tối thiểu, fault domain và allocation awareness của từng tier.
- [ ] Đã gắn ILM/data stream policy và xác minh tier preference.
- [ ] Đã đo CPU, heap, I/O, latency, queue, ingest stats và disk trước khi scale.
- [ ] Đã lập rolling procedure và kiểm tra quorum trước khi thay đổi master role.
- [ ] Đã cấu hình TLS, API key và quyền tối thiểu cho từng client pool.
- [ ] Đã kiểm tra health, truy vấn, ingest và khả năng phục hồi sau khi chuyển traffic.

Phân tách node role hiệu quả khi nó gắn với một loại tải có thể đo được. Ingest node xử lý tiền xử lý, coordinating-only node điều phối request và tổng hợp kết quả, data tier lưu shard theo vòng đời, còn master node giữ vai trò điều phối cluster. Khi phân vai rõ ràng, định tuyến đúng endpoint và theo dõi từng tầng, Elasticsearch có thể mở rộng ingest, search và storage độc lập mà vẫn giữ được khả năng vận hành ổn định.

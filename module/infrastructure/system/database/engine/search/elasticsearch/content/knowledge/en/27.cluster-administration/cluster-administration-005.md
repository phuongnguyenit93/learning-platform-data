# Allocation Awareness và phân bổ replica theo vùng lỗi

## 1. Vì sao cần phân bổ shard theo vùng lỗi?

Một cluster Elasticsearch có thể chạy trên nhiều máy chủ, rack hoặc availability zone. Nếu primary và replica của cùng một shard nằm trong cùng một vùng hạ tầng, một sự cố tại vùng đó có thể làm mất khả năng truy cập tất cả bản sao của shard.

Ví dụ một index có một primary và một replica. Nếu cả hai copies nằm trong cùng rack, lỗi nguồn điện hoặc switch của rack đó có thể khiến cả hai cùng biến mất. Replica chỉ tăng khả năng chịu lỗi khi nó được đặt ở một failure domain độc lập với primary.

**Shard Allocation Awareness** cho Elasticsearch biết node nào thuộc cùng rack, zone hoặc vị trí vật lý. Elasticsearch sử dụng thông tin này khi phân bổ và cân bằng shard để giảm nguy cơ đặt các copies của cùng một shard vào cùng failure domain.

**Forced Awareness** bổ sung chính sách về các giá trị location được mong đợi. Khi một zone mất, Elasticsearch có thể để replica ở trạng thái unassigned thay vì dồn các bản sao còn thiếu vào zone sống sót. Cách này giữ nguyên sự tách biệt failure domain và tránh làm quá tải vùng còn lại, đổi lại số replica active giảm trong thời gian sự cố.

Bài học thuộc chương **Quản trị cluster** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch. Allocation awareness là một thành phần quan trọng trong thiết kế cluster phân tán có khả năng chịu lỗi.

Sau bài học, bạn có thể gắn custom node attributes cho zone/rack, bật awareness, cấu hình forced awareness, hiểu trạng thái replica khi một vùng mất, kiểm tra quyết định allocation và lựa chọn cách triển khai phù hợp với self-managed, ECK hoặc Elastic Cloud.

## 2. Shard copies và failure domain

Mỗi primary shard có thể có một hoặc nhiều replica shard. Primary và replica tạo thành các shard copies của cùng một shard ID.

Ví dụ index có một primary và một replica:

```text
Index: orders
Shard 0:
  zone-a / node-1: primary
  zone-b / node-3: replica
```

Nếu zone-a gặp sự cố, replica ở zone-b vẫn có thể được promote thành primary. Nếu cả hai copies cùng ở zone-a, sự cố của zone-a có thể làm mất cả hai.

**Failure domain** là một phạm vi hạ tầng mà một sự cố chung có thể ảnh hưởng đến nhiều node cùng lúc. Các cấp thường gặp:

- **Host**: một máy chủ vật lý hoặc virtual machine host.
- **Rack**: một nhóm máy chủ dùng chung nguồn điện, switch hoặc hạ tầng rack.
- **Availability zone**: một vùng hạ tầng độc lập trong một region cloud.
- **Region**: một khu vực địa lý lớn hơn, thường có mạng và hạ tầng độc lập.

Awareness chỉ có thể phân phối theo những thuộc tính mà cluster được cung cấp. Nếu các node được gắn nhãn sai hoặc các zone thực tế vẫn dùng chung một failure domain, Elasticsearch không thể tự phát hiện điều đó.

## 3. Allocation awareness hoạt động thế nào?

Allocation awareness dùng custom node attributes để nhóm các node theo location. Khi bật một awareness attribute, Elasticsearch cố gắng phân phối shard copies qua các giá trị khác nhau của attribute đó.

Ví dụ mỗi node có thuộc tính:

```text
node-1: zone = zone-a
node-2: zone = zone-a
node-3: zone = zone-b
node-4: zone = zone-b
```

Bật awareness theo `zone`:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone"
  }
}
```

Nếu index có một primary và một replica, Elasticsearch sẽ cố gắng đặt hai copies ở hai zone khác nhau khi có đủ node và các điều kiện allocation khác cho phép.

Awareness không phải một thuật toán bắt buộc chia đều số shard trên từng node. Nó bổ sung ràng buộc về failure domain vào quyết định allocation; các quy tắc khác như disk watermark, allocation filtering, shard limits và data tier vẫn được áp dụng.

## 4. Awareness và Forced Awareness khác nhau

| Tiêu chí | Awareness | Forced awareness |
|---|---|---|
| Cấu hình | `cluster.routing.allocation.awareness.attributes` | `cluster.routing.allocation.awareness.force.<attribute>.values` |
| Mục đích | Phân tán shard copies theo các location đang có | Khai báo các location bắt buộc được tính đến khi phân bổ |
| Khi một zone mất | Có thể chuyển copies sang zone còn lại | Có thể để một số replica unassigned |
| Ưu tiên | Phân phối shard theo topology hiện có | Giữ ranh giới failure domain đã khai báo |
| Rủi ro cần cân nhắc | Copies có thể tập trung vào vùng còn sống sau sự cố | Số replica active giảm trong thời gian một vùng vắng mặt |

Nếu không dùng forced awareness, khi một zone mất, Elasticsearch mặc định có thể phân bổ các shard copies bị mất sang các zone còn lại. Điều này giúp phục hồi số copies nhưng có thể làm các zone còn lại phải chứa nhiều shard hơn và khiến các copies cùng shard nằm trong một zone.

Khi bật forced awareness và khai báo đầy đủ các zone có thể tồn tại, Elasticsearch ưu tiên để một số replica unassigned khi zone cần thiết không còn. Replica sẽ được phân bổ khi node thuộc zone còn thiếu quay lại hoặc được bổ sung.

Không có lựa chọn nào tốt cho mọi workload. Hãy quyết định dựa trên dung lượng còn lại khi mất zone, yêu cầu chịu lỗi, khả năng chấp nhận replica unassigned và mục tiêu phục hồi.

## 5. Phạm vi theo kiểu triển khai

Cách cấu hình awareness phụ thuộc nơi cluster được vận hành:

| Kiểu triển khai | Cách sử dụng |
|---|---|
| Self-managed | Có thể tự cấu hình `node.attr.*` trên từng node và cluster awareness settings. |
| Elastic Cloud Hosted / Elastic Cloud Enterprise | Không thể đặt custom node attributes tùy ý; nền tảng tự quản lý availability-zone awareness theo cấu hình deployment. |
| Elastic Cloud on Kubernetes (ECK) trước 3.4 | Có thể cấu hình thủ công node attributes, shard awareness và Kubernetes scheduling. |
| ECK 3.4 trở lên | Ưu tiên trường `zoneAwareness` trên NodeSet để operator cấu hình cả pod scheduling và Elasticsearch awareness. |

Trên Elastic Cloud Hosted và ECE, không cố áp dụng hướng dẫn tự đặt `node.attr.zone` như cluster self-managed. Nền tảng đã quản lý phân bố availability zone ở cấp deployment.

Trên ECK 3.4 trở lên, `zoneAwareness` là cách được khuyến nghị vì operator phối hợp topology spread constraints, node label và Elasticsearch allocation awareness. Nên bật nhất quán trên tất cả NodeSets; thay đổi này có thể kích hoạt một lần rolling restart trên toàn bộ NodeSets. Cấu hình thủ công chỉ nên dùng khi cần một topology đặc biệt mà trường built-in chưa đáp ứng.

## 6. Thiết kế topology trước khi cấu hình

Trước khi bật awareness, lập bảng ánh xạ node với hạ tầng thực tế:

| Node | Zone | Rack | Vai trò |
|---|---|---|---|
| es-data-1 | zone-a | rack-a1 | data |
| es-data-2 | zone-a | rack-a2 | data |
| es-data-3 | zone-b | rack-b1 | data |
| es-data-4 | zone-b | rack-b2 | data |

Các thuộc tính phải phản ánh failure domain thật. Ví dụ, nếu hai VM nằm trên cùng một host vật lý, gắn chúng vào hai rack khác nhau sẽ tạo cảm giác an toàn sai.

Hãy xác định:

- Có bao nhiêu zone/rack độc lập?
- Mỗi zone có bao nhiêu data node và dung lượng lưu trữ?
- Mỗi index có bao nhiêu replica?
- Khi mất một zone, vùng còn lại có đủ CPU, memory, disk và network để tiếp tục workload không?
- Có bao nhiêu master-eligible node và chúng được phân bố ra sao?
- Client có thể kết nối qua nhiều zone hoặc load balancer có khả năng chịu lỗi không?

Allocation awareness bảo vệ vị trí shard copies. Nó không tự bảo đảm cluster vẫn bầu được master, client vẫn kết nối được hoặc dung lượng còn lại đủ cho workload.

## 7. Gắn custom node attributes

Với self-managed cluster, khai báo thuộc tính riêng cho từng node trong `elasticsearch.yml`.

Node thuộc zone-a, rack-a1:

```yaml
node.name: es-data-1
node.attr.zone: zone-a
node.attr.rack_id: rack-a1
```

Node thuộc zone-b, rack-b1:

```yaml
node.name: es-data-3
node.attr.zone: zone-b
node.attr.rack_id: rack-b1
```

Có thể dùng tham số dòng lệnh khi khởi động node:

```bash
./bin/elasticsearch -Enode.attr.zone=zone-a -Enode.attr.rack_id=rack-a1
```

Các node có cùng location phải dùng cùng một giá trị thuộc tính. Giá trị phân biệt chữ hoa/thường và phải nhất quán; ví dụ `zone-a` và `Zone-A` được xem là hai giá trị khác nhau.

Nếu dùng nhiều awareness attributes, khai báo từng thuộc tính trên node. Không gắn giá trị giả hoặc giá trị ngẫu nhiên chỉ để làm node đủ điều kiện allocation.

## 8. Bật awareness theo zone

Sau khi các node có thuộc tính `zone`, bật awareness ở cấp cluster:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone"
  }
}
```

Setting này là dynamic, có thể cập nhật qua Cluster Update Settings API mà không cần restart cluster. Nên dùng `persistent` để giữ cấu hình qua restart.

Nếu muốn awareness theo rack:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "rack_id"
  }
}
```

Nếu cần xét cả zone và rack:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone,rack_id"
  }
}
```

Khi khai báo nhiều thuộc tính, Elasticsearch xét từng attribute riêng trong quyết định allocation. Vì vậy, cần thiết kế giá trị zone và rack sao cho phản ánh đúng topology và không tạo các nhóm mâu thuẫn.

## 9. Xác minh node attributes

Dùng Nodes Info API để đọc attributes:

```http
GET /_nodes?filter_path=nodes.*.name,nodes.*.attributes
```

Response rút gọn:

```json
{
  "nodes": {
    "node-id-1": {
      "name": "es-data-1",
      "attributes": {
        "zone": "zone-a",
        "rack_id": "rack-a1"
      }
    },
    "node-id-2": {
      "name": "es-data-3",
      "attributes": {
        "zone": "zone-b",
        "rack_id": "rack-b1"
      }
    }
  }
}
```

Kiểm tra cluster settings:

```http
GET /_cluster/settings?include_defaults=true&filter_path=*.cluster.routing.allocation.awareness*
```

Nếu một data node không có `zone`, hoặc tên attribute bị gõ sai, node đó không tham gia allocation theo awareness attribute tương ứng. Hãy kiểm tra toàn bộ node đủ điều kiện chứa shard, không chỉ một node đại diện.

## 10. Quan sát shard placement trước và sau awareness

Dùng CAT Shards API:

```http
GET /_cat/shards/orders?v&h=index,shard,prirep,state,node
```

Ví dụ placement trước khi awareness được bật:

```text
index  shard  prirep  state    node
orders 0      p       STARTED  es-data-1
orders 0      r       STARTED  es-data-2
```

Nếu `es-data-1` và `es-data-2` đều ở `zone-a`, primary và replica đang cùng failure domain.

Sau khi awareness hoạt động và cluster đủ node, placement có thể trở thành:

```text
index  shard  prirep  state    node
orders 0      p       STARTED  es-data-1
orders 0      r       STARTED  es-data-3
```

Ở đây primary nằm trong `zone-a`, replica nằm trong `zone-b`. Thứ tự primary/replica không quyết định zone nào được ưu tiên; mục tiêu là phân tán copies theo các location.

## 11. Awareness tự cân bằng khi thêm zone

Giả sử cluster ban đầu chỉ có hai node trong `zone-a`. Khi bật awareness theo zone, Elasticsearch chưa thể tách primary và replica sang hai zone vì chỉ có một giá trị location đang tồn tại.

Khi thêm node ở `zone-b`, Elasticsearch có thể di chuyển shard copies để phân bố chúng giữa hai zone.

Ví dụ:

```text
Ban đầu:
  es-data-1: zone-a
  es-data-2: zone-a

Sau khi thêm zone-b:
  es-data-1: zone-a
  es-data-2: zone-a
  es-data-3: zone-b
  es-data-4: zone-b
```

Với một primary và một replica, Elasticsearch cố gắng đặt một copy ở mỗi zone. Việc di chuyển vẫn chịu ảnh hưởng của disk watermarks, shard allocation filters, node roles, shard limits và các decider khác.

Không nên kỳ vọng thay đổi placement diễn ra ngay tức thời. Theo dõi recovery và relocation cho đến khi cluster đạt trạng thái mong muốn.

## 12. Bật Forced Awareness

Giả sử awareness attribute là `zone`, các zone hợp lệ là `zone-a` và `zone-b`.

Cấu hình forced awareness:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone",
    "cluster.routing.allocation.awareness.force.zone.values": "zone-a,zone-b"
  }
}
```

Danh sách forced values phải liệt kê tất cả giá trị location có thể xuất hiện trong topology. Nếu bổ sung `zone-c`, cần cập nhật danh sách forced values trước hoặc trong quy trình mở rộng zone để Elasticsearch tính đến zone mới.

Forced awareness không tạo node ở zone còn thiếu. Nó chỉ ảnh hưởng quyết định allocation khi một hoặc nhiều giá trị location được khai báo không hiện diện.

## 13. Điều gì xảy ra khi một zone mất?

Giả sử index có một primary và một replica, hai copies được đặt ở hai zone khác nhau:

```text
Trước sự cố:
  zone-a: primary shard 0
  zone-b: replica shard 0
```

Nếu `zone-b` mất:

- Replica ở zone-b biến mất cùng node.
- Primary ở zone-a vẫn có thể tiếp tục phục vụ.
- Forced awareness không cho phép đặt replica đó vào zone-a chỉ để đủ số copies.
- Replica ở zone-b ở trạng thái unassigned cho đến khi location phù hợp quay lại hoặc có thể được phân bổ hợp lệ.
- Khi zone-b phục hồi, Elasticsearch có thể recovery replica và đưa cluster trở lại trạng thái đủ copies.

Với awareness không có forced values, Elasticsearch mặc định có thể phân bổ replica sang zone-a. Khi đó số copies được phục hồi nhanh hơn, nhưng cả primary và replica có thể cùng nằm trong zone-a trong thời gian zone-b vắng mặt.

## 14. Ví dụ so sánh khi mất một zone

| Trạng thái | Awareness thường | Forced awareness |
|---|---|---|
| Cả zone-a và zone-b hoạt động | Primary/replica được phân tán giữa hai zone | Primary/replica được phân tán giữa hai zone |
| Zone-b mất | Replica có thể được phân bổ lại sang zone-a | Replica được giữ unassigned |
| Số copies active | Có thể trở lại đủ số copies nếu còn capacity | Giảm trong thời gian zone thiếu |
| Tải lên zone-a | Có thể tăng vì nhận thêm shard copies | Tránh tự động dồn thêm replica do zone-b mất |
| Phục hồi zone-b | Có thể cần relocation để phân tán lại | Replica có thể được phân bổ trở lại zone-b |

Forced awareness là một quyết định chính sách. Nếu mục tiêu là tiếp tục đủ số replica bằng mọi giá, awareness thường có thể phù hợp hơn. Nếu mục tiêu là giữ failure-domain separation và không dồn toàn bộ bản sao vào vùng còn lại, forced awareness phù hợp hơn.

Trong cả hai trường hợp, cần đánh giá khả năng đọc/ghi khi mất zone, replica recovery time và capacity của vùng còn lại.

## 15. Số zone, số replica và khả năng chịu lỗi

Số shard copies được cấu hình cho mỗi shard là:

```text
number_of_copies = 1 + number_of_replicas
```

Một index có một primary và một replica có hai copies. Khi có hai zone, awareness có thể phân tán hai copies qua hai zone.

Ví dụ thiết kế:

| Số zone | Replica | Tổng copies | Mục tiêu |
|---:|---:|---:|---|
| 2 | 0 | 1 | Không có bản sao dự phòng. |
| 2 | 1 | 2 | Có thể đặt một copy ở mỗi zone. |
| 3 | 1 | 2 | Hai copies có thể nằm ở hai zone khác nhau; vẫn còn zone không chứa copy. |
| 3 | 2 | 3 | Có thể phân phối copies qua cả ba zone nếu capacity và các rule cho phép. |

Bảng chỉ mô tả khả năng bố trí về mặt topology. Không có nghĩa tăng replica tự động bảo đảm chịu lỗi nếu thiếu node, dung lượng hoặc master quorum.

Số lượng giá trị của awareness attribute ảnh hưởng cách Elasticsearch phân phối copies giữa các location. Nếu số node giữa các location mất cân đối hoặc index có nhiều replica, một số replica có thể vẫn unassigned dù cluster còn node. Hãy kiểm tra số copies, số location, số node và allocation decisions thay vì chỉ nhìn tổng số node.

Nếu cần chịu lỗi của bất kỳ một zone, điều quan trọng là mọi shard phải còn ít nhất một copy hợp lệ khi một zone bất kỳ biến mất. Với nhiều zone, awareness giúp trải các copies qua các location; số replica cần thiết phụ thuộc số zone và số zone có thể mất đồng thời.

## 16. Kết hợp nhiều awareness attributes

Có thể dùng nhiều thuộc tính để xét nhiều cấp failure domain, ví dụ:

```text
zone-a / rack-a1
zone-a / rack-a2
zone-b / rack-b1
zone-b / rack-b2
```

Bật cả hai:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone,rack_id",
    "cluster.routing.allocation.awareness.force.zone.values": "zone-a,zone-b",
    "cluster.routing.allocation.awareness.force.rack_id.values": "rack-a1,rack-a2,rack-b1,rack-b2"
  }
}
```

Elasticsearch xét từng attribute riêng. Vì vậy, cấu hình này không có nghĩa nó hiểu các cặp zone/rack như một khóa duy nhất. Hãy đảm bảo giá trị rack thực sự có ý nghĩa trên toàn cluster và tránh tái sử dụng tên gây hiểu nhầm.

Nếu mục tiêu chính là tránh mất cả hai copies khi một zone mất, `zone` thường là awareness attribute quan trọng nhất. Thêm rack awareness khi topology và số lượng copies cho phép phân tán sâu hơn.

## 17. Phân biệt awareness với allocation filtering

Awareness là quy tắc phân phối shard copies theo location. Allocation filtering là cơ chế giới hạn hoặc loại node dựa trên thuộc tính.

Ví dụ allocation filter ở cấp index:

```http
PUT /orders/_settings
{
  "index.routing.allocation.require.zone": "zone-a"
}
```

Cấu hình này yêu cầu shard của index chỉ được phân bổ trên node có `zone=zone-a`. Nếu đồng thời bật awareness để phân tán qua `zone-a` và `zone-b`, hai yêu cầu có thể mâu thuẫn và khiến replica unassigned.

Không dùng allocation filtering để mô phỏng awareness. Nếu mục tiêu là tránh đặt primary và replica cùng zone, hãy dùng awareness. Chỉ dùng require/include/exclude filters khi thật sự muốn giới hạn nơi index được phép nằm.

Kiểm tra index settings trước khi thay đổi:

```http
GET /orders/_settings?include_defaults=true
```

## 18. same_shard.host và giới hạn theo host

Elasticsearch vốn không đặt hai copies của cùng một shard lên cùng một node. Tuy nhiên, nếu chạy nhiều Elasticsearch node trên cùng một máy chủ vật lý, hai copies vẫn có thể nằm trên hai node khác nhau nhưng cùng host.

Setting:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.same_shard.host": true
  }
}
```

Khi bật, Elasticsearch không cho phép nhiều copies của cùng một shard được phân bổ lên các node khác nhau nhưng có cùng network address/host.

Setting này hữu ích khi chạy nhiều node trên một host. Nó không thay thế zone awareness: hai host khác nhau vẫn có thể nằm trong cùng rack hoặc availability zone.

## 19. Các allocation deciders có thể ảnh hưởng kết quả

Awareness chỉ là một trong nhiều decider tham gia quyết định allocation. Một replica có thể vẫn unassigned dù topology đã đúng.

| Decider hoặc điều kiện | Ý nghĩa |
|---|---|
| `awareness` | Giới hạn phân phối theo location values. |
| `same_shard` | Không đặt primary và replica của cùng shard trên cùng node. |
| `filter` | Index hoặc cluster allocation filters loại node khỏi tập ứng viên. |
| `disk_threshold` | Disk watermark ngăn node nhận thêm shard. |
| `shards_limit` | Node đạt giới hạn số shard. |
| `max_retry` | Shard đã vượt số lần allocation retry tự động. |
| `throttling` | Recovery hoặc relocation bị giới hạn concurrency. |
| `data_tier` | Node không thuộc data tier phù hợp với index. |

Đừng gỡ awareness chỉ vì một replica không được phân bổ. Hãy đọc allocation explanation để biết decider nào trả về `NO` hoặc `THROTTLE`.

## 20. Chẩn đoán bằng Cluster Allocation Explain API

Khi replica ở trạng thái unassigned, gọi:

```http
POST /_cluster/allocation/explain
{
  "index": "orders",
  "shard": 0,
  "primary": false
}
```

API trả về thông tin như:

- `current_state`: trạng thái hiện tại của shard.
- `unassigned_info`: lý do shard trở thành unassigned.
- `can_allocate`: kết luận tổng quát về khả năng phân bổ.
- `allocate_explanation`: giải thích chính.
- `node_allocation_decisions`: quyết định theo từng node.
- `deciders`: danh sách decider cùng lý do `YES`, `NO` hoặc `THROTTLE`.

Ví dụ một node bị từ chối bởi awareness:

```json
{
  "node_name": "es-data-2",
  "node_decision": "no",
  "deciders": [
    {
      "decider": "awareness",
      "decision": "NO",
      "explanation": "node does not satisfy shard allocation awareness"
    }
  ]
}
```

Response trên chỉ minh họa cấu trúc. Hãy đọc thông báo thực tế từ cluster vì lý do cụ thể phụ thuộc topology, settings và phiên bản.

API yêu cầu cluster privilege phù hợp; tài liệu API liệt kê `monitor` và `manage`. Dùng quyền tối thiểu phù hợp cho người vận hành.

## 21. Quy trình kiểm tra khi replica unassigned

Khi một replica không được phân bổ, làm theo thứ tự:

1. Kiểm tra node và attributes bằng `GET /_nodes`.
2. Kiểm tra awareness và forced values bằng `GET /_cluster/settings`.
3. Kiểm tra trạng thái shard bằng `GET /_cat/shards`.
4. Gọi Allocation Explain cho shard unassigned.
5. Đọc các decider `NO` và `THROTTLE`.
6. Kiểm tra node thuộc zone còn thiếu có thật sự hoạt động không.
7. Kiểm tra disk watermark, allocation filters, shard limits và data tier.
8. Sửa nguyên nhân gốc, sau đó để Elasticsearch tự allocation/recovery.
9. Xác minh placement mới bằng CAT Shards và cluster health.

Nếu `can_allocate` là `no_valid_shard_copy`, vấn đề không chỉ là awareness. Elasticsearch không tìm thấy bản sao dữ liệu hợp lệ; cần kiểm tra các node từng giữ in-sync copies và khôi phục từ snapshot nếu không còn bản sao tốt.

Nếu shard đã vượt số lần retry allocation, cần sửa nguyên nhân trước rồi mới dùng reroute retry. Không chạy reroute liên tục khi điều kiện awareness hoặc capacity vẫn không cho phép allocation.

## 22. Phục hồi sau khi zone quay lại

Khi zone bị mất trở lại hoạt động:

- Các node gia nhập cluster và công bố lại node attributes.
- Elasticsearch kiểm tra lại các shard copies cần phân bổ.
- Forced awareness cho phép replica được phân bổ khi location value cần thiết hiện diện.
- Replica recovery đồng bộ dữ liệu từ primary hoặc nguồn shard hợp lệ.
- Rebalancing tiếp tục cho đến khi placement đáp ứng awareness và các allocation rules.

Theo dõi:

```http
GET /_cluster/health/orders
GET /_cat/recovery/orders?v
GET /_cat/shards/orders?v&h=index,shard,prirep,state,node
```

Không coi node vừa gia nhập là bằng chứng cluster đã phục hồi hoàn toàn. Chờ replica recovery hoàn tất, kiểm tra shard state và xác nhận cluster health theo mục tiêu vận hành.

## 23. Best practices

- **Gắn attribute theo hạ tầng thật**: dùng zone/rack độc lập, không đặt nhãn tùy tiện.
- **Đặt replica phù hợp**: index không có replica thì awareness không tạo ra bản sao dự phòng.
- **Bảo đảm capacity**: tính dung lượng zone còn lại khi một zone mất.
- **Chọn forced awareness có chủ đích**: chấp nhận replica unassigned nếu ưu tiên giữ failure-domain separation.
- **Dùng persistent settings**: quản lý cấu hình cluster qua API và lưu lại trong quy trình vận hành.
- **Đồng bộ node attributes**: mọi data node đủ điều kiện phải khai báo đúng location.
- **Kiểm tra các decider khác**: disk, filters, shard limits và data tier có thể chặn allocation.
- **Kiểm thử zone failure ở staging**: quan sát replica, tải, read/write và recovery.
- **Theo dõi master quorum**: shard awareness không thay thế thiết kế master-eligible nodes đa vùng.
- **Giữ snapshot độc lập**: replica không thay thế backup.
- **Dùng cấu hình được operator hỗ trợ**: với ECK 3.4+, ưu tiên `zoneAwareness`; với Cloud Hosted/ECE, để nền tảng quản lý availability zone.
- **Ghi lại topology và quyết định**: lưu sơ đồ zone, rack, số replica và kết quả allocation explain để hỗ trợ audit.

## 24. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Replica không tách khỏi primary | Awareness chưa bật hoặc node attributes không đúng. | Kiểm tra `node.attr.zone` và cluster awareness setting. |
| Tất cả copies nằm ở một zone sau sự cố | Không bật forced awareness nên Elasticsearch phân bổ lại vào zone còn lại. | Cấu hình forced values nếu cần giữ replica unassigned khi thiếu zone. |
| Replica vẫn unassigned dù zone đã có node | Attribute thiếu/sai, filter, disk watermark hoặc shard limit. | Dùng Allocation Explain và sửa decider trả `NO`. |
| Một node không nhận shard nào | Node không có giá trị cho awareness attribute được yêu cầu. | Bổ sung đúng node attribute và xác minh node info. |
| Thêm zone mới nhưng shard chưa di chuyển | Recovery/rebalance chưa hoàn tất hoặc decider khác chặn. | Theo dõi CAT recovery, allocation explain và cluster health. |
| Bật rack và zone cùng lúc tạo placement bất ngờ | Các attributes được xét riêng, không phải một cặp khóa duy nhất. | Thiết kế lại giá trị và kiểm thử topology nhiều thuộc tính. |
| Allocation filter làm awareness không thể thỏa | Filter chỉ cho phép một zone nhưng awareness cần nhiều location. | Điều chỉnh index-level filters theo mục tiêu thực tế. |
| Nhiều node cùng host chứa copies | `same_shard.host` đang false trong mô hình nhiều node/host. | Cân nhắc bật setting và vẫn dùng awareness theo rack/zone. |
| ECK tự khởi động lại NodeSets sau thay đổi | `zoneAwareness` áp dụng cấu hình cluster-wide. | Bật cấu hình đồng nhất trên các NodeSets và lên lịch rolling restart. |
| Không thể cấu hình custom attributes trên Cloud Hosted | Nền tảng không cho người dùng đặt node attributes tùy ý. | Dùng availability-zone configuration do Cloud quản lý. |

## 25. Bài tập thực hành

**Bài 1 — Mục tiêu.** Vì sao cần shard allocation awareness?

*Đáp án:* Để Elasticsearch biết các node thuộc cùng failure domain và phân phối primary/replica sang các location khác nhau, giảm nguy cơ mất mọi bản sao khi một vùng gặp sự cố.

**Bài 2 — Node attributes.** Hai node cùng rack cần khai báo `rack_id` như thế nào?

*Đáp án:* Cả hai phải dùng cùng giá trị, ví dụ `node.attr.rack_id: rack-a1`.

**Bài 3 — Bật awareness.** Setting nào bật awareness theo zone?

*Đáp án:* `cluster.routing.allocation.awareness.attributes: zone`.

**Bài 4 — Forced awareness.** Cluster có `zone-a` và `zone-b`. Setting nào khai báo cả hai location bắt buộc?

*Đáp án:* `cluster.routing.allocation.awareness.force.zone.values: zone-a,zone-b`.

**Bài 5 — Mất zone.** Với một primary và một replica, forced awareness đang bật, zone chứa replica bị mất. Replica sẽ đi đâu?

*Đáp án:* Replica có thể ở trạng thái unassigned thay vì được chuyển sang zone còn lại. Nó được phân bổ lại khi location phù hợp quay lại và các điều kiện allocation thỏa mãn.

**Bài 6 — Không có forced awareness.** Khi một zone mất, Elasticsearch có thể làm gì với replica?

*Đáp án:* Mặc định có thể phân bổ shard copies sang zone còn lại nếu các decider và capacity cho phép.

**Bài 7 — Nhiều attributes.** `zone,rack_id` có nghĩa Elasticsearch coi cặp này là một giá trị duy nhất không?

*Đáp án:* Không. Elasticsearch xét từng awareness attribute riêng.

**Bài 8 — Cloud Hosted.** Có thể tự cấu hình custom node attributes như self-managed trên Elastic Cloud Hosted không?

*Đáp án:* Không. Hosted/ECE tự quản lý availability-zone awareness theo cấu hình deployment.

**Bài 9 — Chẩn đoán.** API nào giải thích vì sao một replica unassigned?

*Đáp án:* `POST /_cluster/allocation/explain`, truyền index, shard ID và `primary: false`.

**Bài 10 — Giới hạn.** Awareness có thay thế replica, master quorum hoặc snapshot không?

*Đáp án:* Không. Awareness chỉ điều khiển placement; cần replica để có shard copy dự phòng, master-eligible nodes để duy trì cluster coordination và snapshot để backup/restore.

## 26. Tài liệu tham khảo

- [Elastic — Shard allocation awareness](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery/shard-allocation-awareness): node attributes, awareness, forced awareness và phạm vi deployment.
- [Elastic — Cluster-level shard allocation and routing settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cluster-level-shard-allocation-routing-settings): awareness settings, forced values, allocation filters, same-shard-host và rebalancing.
- [Elastic — Node settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/node-settings): custom node attributes.
- [Elastic — Explain the shard allocations API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-allocation-explain): giải thích shard unassigned và quyết định theo từng node.
- [Elastic — Troubleshooting allocation with the cluster allocation API](https://www.elastic.co/docs/troubleshoot/elasticsearch/cluster-allocation-api-examples): các tình huống unassigned, allocation delay, max retry và no valid shard copy.
- [Elastic — Advanced Elasticsearch node scheduling (ECK)](https://www.elastic.co/docs/deploy-manage/deploy/cloud-on-k8s/advanced-elasticsearch-node-scheduling): zone awareness, topology spread constraints và cấu hình ECK 3.4+.
- [Elastic — Resilience in larger clusters](https://www.elastic.co/docs/deploy-manage/production-guidance/availability-and-resilience/resilience-in-larger-clusters): yêu cầu về zone, replica, master-eligible nodes và khả năng chịu lỗi.

**Ghi nhớ:** Awareness giúp phân phối shard copies theo rack hoặc zone. Forced awareness giữ các failure domain đã khai báo và có thể để replica unassigned khi một zone mất, thay vì dồn bản sao sang vùng còn lại. Hãy xác minh node attributes, cluster settings, replica count và allocation explain; awareness chỉ là một phần của thiết kế HA, cần đi cùng capacity, master quorum, client routing và snapshot.


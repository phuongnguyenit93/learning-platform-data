# Allocation Explain API và chẩn đoán unassigned shard

## 1. Vì sao shard có thể ở trạng thái UNASSIGNED?

Elasticsearch chia index thành primary shards và replica shards. Mỗi shard copy phải được đặt trên một node đủ điều kiện, tuân theo quy tắc phân bổ, dung lượng đĩa, data tier, awareness và giới hạn tài nguyên.

Một shard ở trạng thái **UNASSIGNED** là shard đã tồn tại trong cluster metadata nhưng chưa được cấp phát lên node nào. Nếu đó là replica, primary tương ứng vẫn có thể phục vụ dữ liệu nhưng redundancy giảm. Nếu chính primary UNASSIGNED, dữ liệu của shard đó không khả dụng cho search và indexing.

Trạng thái này ảnh hưởng trực tiếp đến cluster health:

- **Yellow**: có ít nhất một replica shard chưa được cấp phát. Primary shards vẫn hoạt động nên dữ liệu hiện có vẫn có thể được phục vụ, nhưng khả năng chịu lỗi đã giảm.
- **Red**: có ít nhất một primary shard chưa được cấp phát. Một phần dữ liệu không khả dụng và các index bị ảnh hưởng không thể hoạt động đầy đủ.
- **Green**: mọi primary và replica shard đều đã được cấp phát.

Không phải mọi unassigned shard đều có nghĩa dữ liệu đã mất. Replica có thể đang chờ node quay lại, node đích có thể hết disk, hoặc allocation rule đang giới hạn vị trí hợp lệ. Với primary shard không còn bản sao hợp lệ, cần quy trình phục hồi dữ liệu riêng.

**Allocation Explain API** giúp trả lời câu hỏi quan trọng nhất: Elasticsearch đang từ chối hoặc trì hoãn việc đặt shard vì quyết định nào, trên node nào và do allocation decider nào?

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt unassigned primary và unassigned replica.
2. Đọc `unassigned_info` và hiểu lý do shard chuyển sang UNASSIGNED.
3. Gọi `GET/POST _cluster/allocation/explain`.
4. Diễn giải `can_allocate`, `node_allocation_decisions` và `deciders`.
5. Phân biệt quyết định `YES`, `NO`, `THROTTLE` và trạng thái allocation tổng thể.
6. Chẩn đoán disk watermark, allocation filters, data tiers và awareness.
7. Nhận biết delayed allocation, recovery throttling và `max_retry`.
8. Điều tra `no_valid_shard_copy` mà không vô tình làm mất dữ liệu.
9. Sử dụng Cluster Reroute API sau khi nguyên nhân đã được xử lý.
10. Xây dựng quy trình kiểm tra và phục hồi shard an toàn.

## 2. Vòng đời allocation của shard

Khi index được tạo, Elasticsearch tạo primary shard và có thể tạo replica tương ứng. Cluster allocation service chọn node phù hợp cho từng shard copy dựa trên trạng thái cluster và các allocation deciders.

Một shard có thể đi qua các trạng thái chính:

- `UNASSIGNED`: chưa có node giữ shard.
- `INITIALIZING`: đang khôi phục dữ liệu hoặc tạo shard trên node đích.
- `STARTED`: shard đã hoạt động.
- `RELOCATING`: shard đang được chuyển từ node này sang node khác.

Sơ đồ đơn giản:

```mermaid
stateDiagram-v2
    [*] --> UNASSIGNED
    UNASSIGNED --> INITIALIZING: Allocation được chấp nhận
    INITIALIZING --> STARTED: Recovery hoàn tất
    STARTED --> RELOCATING: Rebalance hoặc relocate
    RELOCATING --> STARTED: Bản sao ở node đích đã sẵn sàng
    STARTED --> UNASSIGNED: Node rời cluster hoặc shard failure
    RELOCATING --> UNASSIGNED: Recovery/relocation thất bại
```

### 2.1. Primary và replica có vai trò khác nhau

Primary shard là bản sao chính nhận các thao tác ghi được điều phối cho shard. Replica là bản sao bổ sung để tăng khả năng chịu lỗi và năng lực đọc.

Nếu primary đang STARTED nhưng replica UNASSIGNED, index thường ở trạng thái yellow. Nếu primary UNASSIGNED, index bị ảnh hưởng và cluster health có thể chuyển red.

### 2.2. Unassigned reason không nhất thiết là nguyên nhân hiện tại

`unassigned_info.reason` ghi nhận sự kiện khiến shard trở thành unassigned, ví dụ `NODE_LEFT` hoặc `INDEX_CREATED`. Nguyên nhân khiến shard chưa được cấp phát lúc này có thể nằm ở allocation decider như `disk_threshold`, `filter`, `same_shard` hoặc `max_retry`.

Hãy đọc cả reason, allocation status và node decisions. Chỉ nhìn reason thường chưa đủ để quyết định cách sửa.

## 3. Bắt đầu bằng Cluster Health và Cat Shards

Trước khi gọi Allocation Explain, hãy xác định cluster health và shard nào đang gặp vấn đề.

Kiểm tra health:

```http
GET /_cluster/health
```

Xem health theo từng index:

```http
GET /_cluster/health?level=indices
```

Liệt kê shard chưa được cấp phát:

```http
GET /_cat/shards?v=true&h=index,shard,prirep,state,node,unassigned.reason&s=state
```

Có thể lấy JSON để xử lý bằng script:

```http
GET /_cat/shards?format=json&h=index,shard,prirep,state,node,unassigned.reason&s=state
```

Các cột quan trọng:

| Cột | Ý nghĩa |
| --- | --- |
| `index` | Tên index |
| `shard` | Số thứ tự shard |
| `prirep` | `p` là primary, `r` là replica |
| `state` | Trạng thái shard |
| `node` | Node đang giữ shard; thường rỗng khi UNASSIGNED |
| `unassigned.reason` | Sự kiện khiến shard chuyển sang UNASSIGNED |

### 3.1. Ưu tiên primary shard khi cluster red

Khi cluster red, hãy xác định primary shard UNASSIGNED trước vì dữ liệu của shard đó đang không khả dụng. Replica UNASSIGNED cũng cần xử lý, nhưng thường không gây mất khả năng đọc dữ liệu nếu primary tương ứng vẫn hoạt động.

### 3.2. Ghi lại phạm vi ảnh hưởng

Ghi index, shard ID, primary/replica, thời điểm chuyển trạng thái và node liên quan. Nếu nhiều shard cùng UNASSIGNED sau một sự kiện, hãy tìm nguyên nhân chung như node rời cluster, disk watermark hoặc allocation setting.

## 4. Gọi Allocation Explain API

Allocation Explain API hỗ trợ cả GET và POST:

```http
GET /_cluster/allocation/explain
```

Khi gọi không có tham số, Elasticsearch chọn một unassigned shard bất kỳ để giải thích; primary shard được ưu tiên trước. Nếu cluster không có unassigned shard, API trả lỗi vì không có shard phù hợp để giải thích.

Trong vận hành, nên chỉ định rõ index, shard và loại bản sao:

```http
POST /_cluster/allocation/explain
{
  "index": "orders-v1",
  "shard": 0,
  "primary": false
}
```

Request trên giải thích replica shard số 0 của index `orders-v1`.

Có thể truyền các tham số qua query string hoặc request body. Không gửi cùng một tham số như `index`, `shard`, `primary` hoặc `current_node` đồng thời ở cả hai nơi.

### 4.1. Bổ sung thông tin disk

Thêm `include_disk_info=true` để nhận thêm thông tin dung lượng đĩa và shard size:

```http
POST /_cluster/allocation/explain?include_disk_info=true
{
  "index": "orders-v1",
  "shard": 0,
  "primary": false
}
```

`include_yes_decisions=true` có thể thêm các quyết định YES vào response. Tùy chọn này hữu ích khi cần xem đầy đủ lý do một node được chấp nhận.

### 4.2. Phân quyền

API cần cluster privilege phù hợp, thường là `monitor` và `manage` theo API authorization của Elasticsearch. Cấp quyền theo nguyên tắc least privilege và chỉ cho tài khoản vận hành cần thực hiện chẩn đoán.

### 4.3. Giải thích shard đang được cấp phát

Allocation Explain không chỉ dùng cho UNASSIGNED. Với shard đã được cấp phát, có thể chỉ định `current_node` để hiểu vì sao shard vẫn ở node đó hoặc vì sao chưa thể rebalance:

```http
POST /_cluster/allocation/explain
{
  "index": "orders-v1",
  "shard": 0,
  "primary": true,
  "current_node": "data-node-1"
}
```

Khi đó response có thể chứa `can_remain_on_current_node`, `can_move_to_other_node` và `rebalance_explanation`.

## 5. Đọc cấu trúc response

Response có nhiều phần. Hãy đọc theo thứ tự từ trạng thái shard đến quyết định từng node.

Ví dụ rút gọn cho một replica đang bị trì hoãn sau khi node rời cluster:

```json
{
  "index": "orders-v1",
  "shard": 0,
  "primary": false,
  "current_state": "unassigned",
  "unassigned_info": {
    "reason": "NODE_LEFT",
    "at": "2026-11-29T10:00:00Z",
    "details": "node_left[data-node-2]",
    "delayed": true,
    "allocation_status": "no_attempt"
  },
  "can_allocate": "allocation_delayed",
  "configured_delay": "1m",
  "remaining_delay": "35s",
  "allocate_explanation": "Waiting for the node that previously held the replica to return."
}
```

Các giá trị trên chỉ minh họa cấu trúc; response thực tế phụ thuộc phiên bản và trạng thái cluster.

### 5.1. Các trường cấp shard

| Trường | Ý nghĩa |
| --- | --- |
| `index` | Index chứa shard |
| `shard` | Shard ID |
| `primary` | Có phải primary không |
| `current_state` | Trạng thái hiện tại |
| `unassigned_info` | Lý do và metadata khi shard thành unassigned |
| `can_allocate` | Kết luận allocation ở cấp shard |
| `allocate_explanation` | Diễn giải tổng thể của Elasticsearch |
| `node_allocation_decisions` | Quyết định của từng node ứng viên |

### 5.2. Các trường trong unassigned_info

| Trường | Ý nghĩa |
| --- | --- |
| `reason` | Sự kiện khiến shard chuyển sang UNASSIGNED |
| `at` | Thời điểm xảy ra sự kiện |
| `details` | Thông tin bổ sung |
| `failed_allocation_attempts` | Số lần allocation thất bại |
| `delayed` | Shard có đang chờ delayed allocation không |
| `allocation_status` | Trạng thái thử allocation |
| `last_allocation_status` | Kết quả allocation gần nhất nếu được trả về |

Một số giá trị reason thường gặp:

- `INDEX_CREATED`: index mới được tạo.
- `NODE_LEFT`: node giữ shard đã rời cluster.
- `ALLOCATION_FAILED`: allocation hoặc recovery thất bại.
- `PRIMARY_FAILED`: primary shard gặp lỗi.
- `REPLICA_ADDED`: replica mới được thêm.
- `CLUSTER_RECOVERED`: cluster đang phục hồi trạng thái.
- `NEW_INDEX_RESTORED` hoặc `EXISTING_INDEX_RESTORED`: shard liên quan đến thao tác restore.
- `REROUTE_CANCELLED` hoặc `MANUAL_ALLOCATION`: thao tác reroute thủ công làm thay đổi trạng thái.

Danh sách reason có thể mở rộng theo phiên bản. Luôn xem response thực tế.

### 5.3. Đọc node decision khi filter chặn allocation

Ví dụ response rút gọn khi index yêu cầu một node name không tồn tại:

```json
{
  "can_allocate": "no",
  "allocate_explanation": "No node is permitted to receive this shard.",
  "node_allocation_decisions": [
    {
      "node_name": "data-node-1",
      "node_decision": "no",
      "deciders": [
        {
          "decider": "filter",
          "decision": "NO",
          "explanation": "Node does not match the index allocation require filter."
        }
      ]
    }
  ]
}
```

Ở đây, `can_allocate: no` là kết luận cấp shard; `node_decision: no` là kết luận cho node cụ thể; `decider: filter` xác định rule đang chặn. Chuỗi `explanation` thường chỉ ra setting cần kiểm tra.

## 6. Hiểu can_allocate và node decisions

`can_allocate` là kết luận ở cấp shard. Các giá trị thường gặp:

| Giá trị | Ý nghĩa thực hành |
| --- | --- |
| `yes` | Có thể cấp phát |
| `no` | Không node nào hiện đủ điều kiện |
| `throttled` | Có thể cấp phát nhưng đang bị giới hạn tốc độ recovery |
| `allocation_delayed` | Đang chờ hết thời gian trì hoãn |
| `no_valid_shard_copy` | Không tìm thấy bản sao shard hợp lệ |
| `awaiting_info` | Đang chờ thông tin cần thiết |
| `no_attempt` | Chưa có lần thử allocation phù hợp |
| `worse_balance` | Chuyển shard không cải thiện cân bằng cluster |

Các giá trị chính xác có thể khác theo tình huống và phiên bản.

### 6.1. node_allocation_decisions

Mỗi node ứng viên có thể trả về:

- `node_name`, `node_id`, roles và attributes.
- `node_decision`: quyết định tổng thể cho node đó.
- `deciders`: các allocation decider đã tham gia.
- `weight_ranking`: thứ hạng ưu tiên nếu được cung cấp.
- `store`: thông tin về shard copy trên node nếu có.

Không chỉ nhìn node có `weight_ranking` cao nhất. Hãy tìm node có quyết định `no` và đọc decider cùng explanation để hiểu lý do.

### 6.2. Decision của từng decider

| Decision | Ý nghĩa |
| --- | --- |
| `YES` | Decider cho phép |
| `NO` | Decider từ chối node |
| `THROTTLE` | Decider tạm giới hạn vì tài nguyên hoặc tải |
| `ALWAYS` | Quyết định luôn cho phép trong ngữ cảnh đó |

Một node chỉ có thể nhận shard nếu các quy tắc bắt buộc đều cho phép. Một quyết định NO từ decider liên quan có thể đủ để loại node đó.

### 6.3. Tập trung vào nguyên nhân có thể hành động

Nếu nhiều node đều bị từ chối, nhóm các explanation theo decider. Ví dụ mọi node đều có `filter: NO` thường cho thấy allocation filter không khớp. Nếu một số node bị `disk_threshold: NO` và số khác bị `same_shard: NO`, cluster có thể thiếu node đích đủ điều kiện.

## 7. Allocation decider thường gặp

Allocation decider là thành phần quyết định shard có thể được đặt ở node nào.

| Decider | Tình huống thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `filter` | Node không khớp include/require/exclude | Index settings và cluster allocation filters |
| `disk_threshold` | Disk watermark không cho phép allocation | Disk usage, watermark và shard size |
| `same_shard` | Node đã có một bản sao của cùng shard | Số data node và replica count |
| `awareness` | Awareness/forced awareness yêu cầu phân bố theo zone/rack | Node attributes và awareness values |
| `throttling` | Quá nhiều shard recovery đồng thời | Incoming/outgoing recovery limits |
| `max_retry` | Shard đã vượt số lần allocation retry | Sửa lỗi gốc rồi retry_failed |
| `shards_limit` | Chạm giới hạn shard theo node/index/cluster | Shard count và `cluster.routing.allocation.total_shards_per_node` |
| `data_tier` hoặc filter liên quan tier | Không có node thuộc tier phù hợp | Node roles và `index.routing.allocation.include._tier_preference` |
| `enable` | Allocation bị tắt ở cấp cluster hoặc index | `cluster.routing.allocation.enable` và index setting |

Tên decider và cách diễn giải có thể thay đổi giữa các phiên bản. Hãy dùng chuỗi `explanation` trong response làm bằng chứng chính.

### 7.1. Giới hạn tổng shard trên mỗi node

Setting `cluster.routing.allocation.total_shards_per_node` giới hạn tổng primary và replica shards được cấp phát trên một node. Giá trị mặc định thường là `-1`, nghĩa là không đặt giới hạn từ setting này. Nếu decider `shards_limit` trả `NO`, kiểm tra setting ở cấp cluster và mọi giới hạn liên quan đến index trước khi thêm node hoặc thay đổi giới hạn.

```http
GET /_cluster/settings?flat_settings=true&include_defaults=true
GET /_cat/shards?v
```

## 8. Chẩn đoán disk watermark

Disk allocation decider ngăn Elasticsearch đặt shard lên node có disk không đủ an toàn.

Trong cấu hình mặc định phổ biến, các mốc phần trăm thường là:

| Watermark | Mốc mặc định thường gặp | Hành vi |
| --- | ---: | --- |
| `low` | 85% đã sử dụng | Ngừng cấp phát shard mới vào node vượt ngưỡng, với một số ngoại lệ như primary mới |
| `high` | 90% đã sử dụng | Cố gắng di chuyển shard khỏi node vượt ngưỡng |
| `flood_stage` | 95% đã sử dụng | Đặt write block `read_only_allow_delete` lên index có shard trên node |

Ngưỡng thực tế có thể được cấu hình theo phần trăm hoặc dung lượng byte còn trống, kèm `max_headroom`. Hãy đọc cluster settings và tài liệu của phiên bản thay vì giả định các con số mặc định luôn đang được dùng.

### 8.1. Kiểm tra disk trên từng node

```http
GET /_cat/allocation?v
```

Kiểm tra filesystem và node stats:

```http
GET /_nodes/stats/fs
```

Xem disk information trực tiếp trong Allocation Explain:

```http
POST /_cluster/allocation/explain?include_disk_info=true
{
  "index": "orders-v1",
  "shard": 0,
  "primary": false
}
```

### 8.2. Cách xử lý disk watermark

- Xác định node và data path vượt ngưỡng.
- Kiểm tra index/shard đang chiếm dung lượng.
- Xóa dữ liệu hết retention hoặc chuyển dữ liệu sang tier phù hợp theo lifecycle.
- Tăng dung lượng disk hoặc thêm data node phù hợp.
- Kiểm tra shard allocation và recovery sau khi có headroom.

Không chỉ nâng watermark để ép shard vào node gần đầy. Điều đó có thể làm node hết disk, khiến index bị block ghi hoặc cluster mất ổn định.

### 8.3. Flood stage và write block

Khi node vượt flood-stage, Elasticsearch chặn ghi lên các index có shard trên node đó. Block thường được gỡ tự động sau khi disk usage giảm xuống dưới high watermark. Nếu vẫn còn lỗi ghi, kiểm tra index settings và disk allocation trước khi tự thay đổi block.

## 9. Chẩn đoán allocation filter và data tier

Allocation filter cho phép giới hạn shard của index vào một nhóm node dựa trên node attributes hoặc thuộc tính dựng sẵn.

Ví dụ index chỉ được đặt trên node có `box_type=hot`:

```http
PUT /logs-2026/_settings
{
  "index.routing.allocation.require.box_type": "hot"
}
```

Nếu không node nào có attribute tương ứng, shard có thể UNASSIGNED.

### 9.1. Đọc index settings

```http
GET /logs-2026/_settings?flat_settings=true&include_defaults=true
```

Tập trung vào:

- `index.routing.allocation.include.*`
- `index.routing.allocation.require.*`
- `index.routing.allocation.exclude.*`
- `index.routing.allocation.enable`
- `index.routing.allocation.include._tier_preference`

### 9.2. Đọc cluster settings

```http
GET /_cluster/settings?flat_settings=true&include_defaults=true
```

Kiểm tra:

- `cluster.routing.allocation.include.*`
- `cluster.routing.allocation.require.*`
- `cluster.routing.allocation.exclude.*`
- `cluster.routing.allocation.enable`
- `cluster.routing.allocation.awareness.attributes`
- `cluster.routing.allocation.awareness.force.*`

Cluster-level filter và index-level filter được áp dụng cùng nhau. Một filter ở bất kỳ cấp nào không khớp cũng có thể loại node.

### 9.3. Data tiers

Index có thể yêu cầu tier như `data_hot`, `data_warm`, `data_cold` hoặc tier preference khác. Nếu cluster không có node thuộc tier cần thiết, hoặc tier preference bị cấu hình sai, shard có thể không được cấp phát.

Kiểm tra roles của node:

```http
GET /_cat/nodes?v&h=name,ip,node.role,attr.*
```

Không sửa filter bằng cách xóa tất cả quy tắc một cách tùy tiện. Hãy xác định index cần ở tier nào và bảo đảm cluster có node phù hợp.

## 10. Chẩn đoán allocation awareness

Allocation awareness giúp phân bố primary và replica trên các rack, zone hoặc failure domain khác nhau.

Ví dụ node có thuộc tính:

```yaml
node.attr.zone: zone-a
```

Cluster dùng awareness attribute:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone"
  }
}
```

Nếu chỉ còn node ở một zone, replica có thể ở trạng thái UNASSIGNED khi cấu hình forced awareness yêu cầu giữ bản sao ở các zone đã khai báo. Đây có thể là hành vi bảo vệ availability thay vì lỗi cấu hình.

### 10.1. Forced awareness

Forced awareness khai báo các giá trị zone dự kiến:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone",
    "cluster.routing.allocation.awareness.force.zone.values": "zone-a,zone-b"
  }
}
```

Nếu một zone bị mất, Elasticsearch có thể giữ một số replica UNASSIGNED thay vì đặt nhiều bản sao của cùng shard vào một failure domain còn lại. Điều này bảo vệ mục tiêu chịu lỗi khi zone phục hồi.

### 10.2. Không nhầm unassigned replica với mất dữ liệu

Với forced awareness, replica có thể chưa được cấp phát vì không còn zone phù hợp. Nếu primary vẫn STARTED, dữ liệu vẫn có thể được phục vụ nhưng redundancy giảm. Cần khôi phục zone hoặc capacity đúng thiết kế.

## 11. Chẩn đoán same_shard và số node

Elasticsearch không đặt primary và replica của cùng một shard lên cùng node. Decider `same_shard` trả NO khi node đã giữ một bản sao của shard đó.

Ví dụ:

- Cluster chỉ có một data node.
- Index có một primary và một replica.
- Primary được cấp phát lên node duy nhất.
- Replica không thể nằm trên cùng node nên vẫn UNASSIGNED.

Đây là cấu hình không đủ số node để thỏa redundancy mong muốn.

### 11.1. Cách xử lý

- Thêm data node phù hợp để nhận replica.
- Kiểm tra node roles và tier.
- Nếu môi trường lab một node, có thể đặt `number_of_replicas: 0` cho index thử nghiệm.
- Trong production, không giảm replica chỉ để làm cluster chuyển xanh nếu điều đó vi phạm yêu cầu chịu lỗi.

Kiểm tra node và shard:

```http
GET /_cat/nodes?v
GET /_cat/shards/my-index?v
```

## 12. Delayed allocation khi node rời cluster

Khi một node rời cluster, Elasticsearch thường trì hoãn việc tạo replica thay thế trong một khoảng thời gian. Mục đích là chờ node cũ quay lại, tránh truyền toàn bộ shard qua network rồi lại chuyển ngược về node cũ.

Setting điều khiển:

`index.unassigned.node_left.delayed_timeout`

Giá trị mặc định thường là `1m`, nhưng cần kiểm tra cấu hình index và phiên bản.

Allocation Explain có thể trả:

- `can_allocate: allocation_delayed`
- `configured_delay`
- `remaining_delay`
- `unassigned_info.delayed: true`

### 12.1. Khi node có thể quay lại

Nếu node đang restart hoặc mất kết nối tạm thời, thường nên chờ delay hết hạn hoặc node quay lại. Không cần ép allocation ngay lập tức vì việc đó có thể tạo recovery traffic không cần thiết.

### 12.2. Khi node đã bị loại bỏ vĩnh viễn

Nếu đã xác nhận node không quay lại, có thể điều chỉnh delayed timeout để allocation bắt đầu sớm hơn:

```http
PUT /my-index/_settings
{
  "index.unassigned.node_left.delayed_timeout": "0"
}
```

Đây là thay đổi runtime; chỉ áp dụng cho index và tình huống đã xác nhận. Nếu thay đổi trên nhiều index, kiểm soát phạm vi bằng wildcard hoặc `_all` theo quy trình vận hành.

## 13. Recovery throttling

Elasticsearch giới hạn số shard recovery chạy đồng thời để bảo vệ disk, network và CPU. Khi vượt giới hạn, Allocation Explain có thể trả `can_allocate: throttled` và decider `throttling` với `THROTTLE`.

Ví dụ explanation có thể nêu số incoming shard recoveries hiện tại và setting giới hạn tương ứng.

Kiểm tra recovery:

```http
GET /_cat/recovery?v&active_only=true
```

Kiểm tra cluster health:

```http
GET /_cluster/health
```

### 13.1. THROTTLE không đồng nghĩa lỗi vĩnh viễn

Nếu recovery đang tiến triển, thường nên theo dõi và chờ. Tăng số recovery đồng thời có thể tăng tốc trong một số tình huống nhưng cũng làm disk I/O, network và CPU cạnh tranh mạnh hơn.

### 13.2. Đo trước khi tăng concurrency

Theo dõi incoming/outgoing recoveries, recovery bytes, disk utilization, network throughput và latency của workload đang chạy. Điều chỉnh recovery settings chỉ khi có số liệu và capacity phù hợp.

## 14. Allocation bị tắt

Allocation có thể bị giới hạn ở cấp cluster hoặc index, thường trong quá trình rolling restart hoặc bảo trì.

Cluster setting:

```http
GET /_cluster/settings?flat_settings=true
```

Các giá trị `cluster.routing.allocation.enable` thường gồm:

| Giá trị | Ý nghĩa |
| --- | --- |
| `all` | Cho phép allocation mọi loại shard |
| `primaries` | Chỉ cho phép allocation primary |
| `new_primaries` | Chỉ cho phép primary của index mới |
| `none` | Không cho phép allocation shard |

Index-level setting `index.routing.allocation.enable` cũng có thể giới hạn allocation của index.

### 14.1. Khôi phục sau bảo trì

Sau khi xác nhận bảo trì đã kết thúc, kiểm tra và khôi phục setting về `all` nếu đó là cấu hình dự kiến:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "all"
  }
}
```

Không ghi đè setting hiện tại nếu chưa biết vì sao nó được đặt. Có thể có quy trình rolling restart đang diễn ra.

### 14.2. Setting này ảnh hưởng allocation mới

`cluster.routing.allocation.enable` điều khiển allocation trong tương lai; nó không tự unassign các shard đang hoạt động. Sau khi cho phép allocation, theo dõi shard recovery và cluster health.

## 15. max_retry và failed allocation

Elasticsearch giới hạn số lần thử allocation liên tiếp cho shard. Mặc định thường là 5 lần thông qua `index.allocation.max_retries`.

Nếu shard liên tục thất bại do lỗi recovery hoặc lỗi cấu trúc, Elasticsearch dừng retry để tránh lặp vô hạn và tạo thêm tải.

Allocation Explain có thể hiển thị:

- `reason: ALLOCATION_FAILED`
- `failed_allocation_attempts`
- Decider `max_retry` với `NO`

### 15.1. Sửa nguyên nhân trước

Ví dụ lỗi có thể đến từ analyzer tham chiếu stopword file không tồn tại trên một node, shard corruption, disk hoặc lỗi recovery. Đọc `details`, node logs và recovery failure để tìm nguyên nhân gốc.

### 15.2. Retry sau khi đã sửa

Sau khi xử lý nguyên nhân, có thể yêu cầu retry:

```http
POST /_cluster/reroute?retry_failed=true
```

Request này yêu cầu Elasticsearch thử lại các shard bị chặn bởi số lần allocation failure liên tiếp. Nó không sửa lỗi gốc và chỉ nên chạy sau khi nguyên nhân đã được khắc phục.

### 15.3. Không lặp retry_failed liên tục

Nếu recovery vẫn thất bại, gọi lại chỉ tạo thêm một vòng thử và log. Hãy đọc lỗi mới, kiểm tra node và xử lý nguyên nhân trước lần retry tiếp theo.

## 16. no_valid_shard_copy: trường hợp cần thận trọng nhất

`no_valid_shard_copy` có nghĩa Elasticsearch không tìm được shard copy hợp lệ trong cluster để cấp phát primary.

Các bước điều tra:

1. Xác định node nào từng giữ primary hoặc replica.
2. Kiểm tra node có đang offline hoặc bị loại khỏi cluster không.
3. Xác minh toàn bộ node chứa in-sync shard copies có thể quay lại không.
4. Kiểm tra snapshot gần nhất và khả năng restore.
5. Đối chiếu nguồn dữ liệu gốc nếu có thể reindex.

### 16.1. Ưu tiên phục hồi bản sao hợp lệ

Nếu node có in-sync copy chỉ đang mất kết nối, khôi phục node hoặc network để Elasticsearch tìm lại bản sao tốt. Không force allocate một stale copy khi bản sao mới hơn có thể quay lại.

### 16.2. Restore từ snapshot hoặc nguồn dữ liệu gốc

Nếu mọi in-sync copies đã mất, phục hồi index/shard từ snapshot hoặc nạp lại từ nguồn dữ liệu gốc là hướng an toàn hơn nếu còn dữ liệu.

### 16.3. Force allocate primary có thể mất dữ liệu

Cluster Reroute API có các lệnh `allocate_stale_primary` và `allocate_empty_primary`. Chúng yêu cầu `accept_data_loss: true` vì có thể làm mất dữ liệu:

- `allocate_stale_primary` dùng một bản sao cũ; các thao tác đã có trên bản sao mới hơn có thể mất.
- `allocate_empty_primary` tạo primary rỗng và làm mất toàn bộ dữ liệu trước đó của shard.

Chỉ xem xét khi đã xác nhận không thể phục hồi bản sao tốt, có phê duyệt phục hồi dữ liệu và đã hiểu phạm vi mất dữ liệu. Không dùng chúng như cách thông thường để làm cluster chuyển green.

## 17. Sử dụng Cluster Reroute API an toàn

Cluster Reroute API cho phép thực hiện thao tác allocation thủ công, nhưng allocation deciders vẫn được áp dụng cho các thao tác phù hợp.

### 17.1. Dry run và explain

Có thể mô phỏng command trước khi thực thi:

```http
POST /_cluster/reroute?dry_run=true&explain=true
{
  "commands": [
    {
      "allocate_replica": {
        "index": "orders-v1",
        "shard": 0,
        "node": "data-node-2"
      }
    }
  ]
}
```

`dry_run=true` tính kết quả giả định mà không thực hiện thay đổi. `explain=true` yêu cầu response giải thích vì sao command được hoặc không được chấp nhận.

### 17.2. Allocate replica

Nếu replica UNASSIGNED và đã xác định node đích phù hợp, có thể thử `allocate_replica`. Lệnh này vẫn tuân theo allocation deciders:

```http
POST /_cluster/reroute?dry_run=true&explain=true
{
  "commands": [
    {
      "allocate_replica": {
        "index": "orders-v1",
        "shard": 0,
        "node": "data-node-2"
      }
    }
  ]
}
```

Chỉ bỏ `dry_run=true` sau khi kiểm tra node đích, shard copy, disk, tier và các rule khác.

### 17.3. Reroute không thay thế allocation service

Sau khi xử lý command, Elasticsearch vẫn tiếp tục quá trình rebalance bình thường theo các setting hiện hành. Một shard có thể tiếp tục di chuyển nếu thuật toán cân bằng thấy cần thiết.

## 18. Ma trận nguyên nhân và hướng xử lý

| Dấu hiệu trong Explain | Nguyên nhân thường gặp | Hành động tiếp theo |
| --- | --- | --- |
| `disk_threshold: NO` | Node không đủ disk theo watermark | Giải phóng/thêm disk, xem watermark và allocation |
| `filter: NO` | Node không khớp allocation filter | Sửa filter hoặc bổ sung node có attribute phù hợp |
| `same_shard: NO` | Node đã có primary/replica cùng shard | Thêm node phù hợp hoặc điều chỉnh replica theo thiết kế |
| `awareness: NO` | Không có failure domain phù hợp | Khôi phục zone/rack hoặc xem lại forced awareness |
| `throttling: THROTTLE` | Recovery đang vượt concurrency limit | Theo dõi recovery, đánh giá capacity trước khi tăng limit |
| `allocation_delayed` | Đang chờ node cũ quay lại | Chờ delay hoặc xác nhận node mất vĩnh viễn |
| `max_retry: NO` | Đã vượt số lần allocation failure | Sửa nguyên nhân, sau đó `retry_failed` |
| `no_valid_shard_copy` | Không có bản sao hợp lệ | Khôi phục node, snapshot hoặc nguồn gốc |
| `enable: NO` | Allocation bị tắt | Kiểm tra bảo trì và khôi phục setting đúng |
| Tier/filter mismatch | Không có node đúng tier | Khôi phục node/tier hoặc sửa preference có kiểm soát |
| `shards_limit: NO` | Đã chạm giới hạn shard | Bổ sung node/capacity hoặc giảm shard hợp lý |

## 19. Quy trình runbook cho unassigned shard

Dùng trình tự sau trong production:

### Bước 1 — Xác định mức độ ảnh hưởng

- Kiểm tra cluster health.
- Liệt kê unassigned shards.
- Xác định primary hay replica.
- Ưu tiên primary nếu cluster red.

### Bước 2 — Gọi Allocation Explain

- Chỉ định index, shard và primary.
- Thêm `include_disk_info=true` nếu nghi disk.
- Đọc `unassigned_info`, `can_allocate`, `allocate_explanation`.
- Xem node decisions và deciders.

### Bước 3 — Kiểm tra trạng thái cluster

- `_cat/nodes` để xem node roles và attributes.
- `_cat/allocation` để xem disk.
- `_cat/recovery` để xem recovery.
- `_cluster/settings` để xem cluster allocation.
- `index/_settings` để xem index allocation.

### Bước 4 — Sửa nguyên nhân gốc

Ví dụ: khôi phục node, thêm data node, sửa filter, bổ sung disk, khôi phục tier hoặc sửa lỗi shard recovery.

### Bước 5 — Chờ allocation tự động

Sau khi điều kiện được đáp ứng, allocation service thường tự thử lại. Theo dõi initializing/relocating và recovery progress.

### Bước 6 — Retry có kiểm soát nếu max_retry

Nếu shard đã dừng retry và nguyên nhân đã được sửa, gọi `_cluster/reroute?retry_failed=true` một lần rồi theo dõi.

### Bước 7 — Xác minh kết quả

- Cluster health chuyển về trạng thái mong muốn.
- Shard state trở thành STARTED.
- Replica count và redundancy được khôi phục.
- Không còn allocation failure mới.
- Search và indexing hoạt động bình thường.

## 20. Theo dõi sau khi khắc phục

Kiểm tra cluster health:

```http
GET /_cluster/health?level=indices
```

Kiểm tra shard:

```http
GET /_cat/shards?v
```

Kiểm tra recovery:

```http
GET /_cat/recovery?v&active_only=true
```

Kiểm tra node allocation:

```http
GET /_cat/allocation?v
```

Một shard ở trạng thái INITIALIZING hoặc RELOCATING có thể cần thời gian để recovery. Không đánh giá thao tác thất bại chỉ vì health chưa chuyển green ngay sau khi sửa cấu hình.

### 20.1. Theo dõi log và metrics

Theo dõi các lỗi recovery, node disconnect, disk threshold, failed allocation và JVM pressure. Ghi nhận thời gian từ khi shard unassigned đến khi STARTED để xây SLO phục hồi.

### 20.2. Ghi lại thay đổi vận hành

Mỗi lần sửa cluster nên ghi:

- Shard và index bị ảnh hưởng.
- Allocation Explain trước khi sửa.
- Decider và explanation gốc.
- Setting hoặc node đã thay đổi.
- Kết quả sau thay đổi.
- Người thực hiện và thời điểm.

Điều này giúp phân biệt nguyên nhân tái diễn và tránh thay đổi cấu hình chồng chéo.

## 21. Lab: tạo và sửa lỗi allocation filter

Lab cố ý tạo một index yêu cầu node không tồn tại để thấy Allocation Explain hoạt động. Chỉ chạy trên cluster lab.

### Bài A — Tạo index với filter không khớp

```http
PUT /allocation-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "index.routing.allocation.require._name": "node-that-does-not-exist"
  },
  "mappings": {
    "properties": {
      "message": {
        "type": "text"
      }
    }
  }
}
```

Index được tạo nhưng primary shard không thể đặt lên node nào nếu không có node mang tên đó.

### Bài B — Quan sát unassigned shard

```http
GET /_cat/shards/allocation-lab?v
```

Ghi lại trạng thái và `unassigned.reason`.

### Bài C — Gọi Allocation Explain

```http
POST /_cluster/allocation/explain
{
  "index": "allocation-lab",
  "shard": 0,
  "primary": true
}
```

Tìm decider `filter`, decision `NO` và explanation nêu setting `index.routing.allocation.require`.

### Bài D — Kiểm tra settings

```http
GET /allocation-lab/_settings?flat_settings=true&include_defaults=true
GET /_cluster/settings?flat_settings=true&include_defaults=true
```

Xác nhận filter đang áp dụng ở cấp index hay cluster.

### Bài E — Gỡ filter lab

```http
PUT /allocation-lab/_settings
{
  "index.routing.allocation.require._name": null
}
```

Đây là thay đổi dành cho index lab vừa tạo. Với index production, chỉ sửa filter sau khi xác định đúng tập node đích.

### Bài F — Xác minh allocation

```http
GET /_cluster/health/allocation-lab
GET /_cat/shards/allocation-lab?v
```

Primary shard sẽ được cấp phát nếu còn node phù hợp và không có decider khác chặn.

### Bài G — Ghi kết quả

| Nội dung | Giá trị quan sát |
| --- | --- |
| Trạng thái ban đầu | … |
| unassigned reason | … |
| can_allocate | … |
| Decider từ chối | … |
| Explanation | … |
| Setting gây lỗi | … |
| Trạng thái sau khi sửa | … |
| Thời gian allocation | … |

Ghi response thực tế từ cluster, không điền giá trị dự đoán.

## 22. Những lỗi thường gặp khi chẩn đoán

| Lỗi | Vì sao không hiệu quả | Cách làm đúng |
| --- | --- | --- |
| Chỉ xem cluster health | Không biết shard và node nào bị ảnh hưởng | Kết hợp Cat Shards và Allocation Explain |
| Chỉ nhìn unassigned reason | Reason ghi sự kiện, không nhất thiết là nguyên nhân hiện tại | Đọc deciders và explanation |
| Chọn nhầm primary/replica trong request | Phân tích sai shard copy | Kiểm tra `prirep` trước khi gọi API |
| Chỉ xem tổng disk cluster | Một node riêng lẻ có thể vượt watermark | Xem disk theo node và include_disk_info |
| Xóa mọi allocation filter | Có thể đưa dữ liệu vào sai tier hoặc failure domain | Sửa đúng rule không khớp |
| Tắt disk threshold để ép allocation | Có thể làm node đầy disk | Tạo headroom hoặc thêm capacity |
| Tăng recovery concurrency ngay | Có thể làm disk/network quá tải | Đo recovery và tài nguyên trước |
| Gọi retry_failed liên tục | Không sửa nguyên nhân gốc | Sửa lỗi rồi mới retry |
| Force allocate stale/empty primary | Có thể làm mất dữ liệu | Ưu tiên node recovery hoặc snapshot |
| Giảm replica chỉ để green | Giảm redundancy và có thể che lỗi capacity | Khôi phục node/capacity phù hợp |
| Thay setting khi rolling restart | Có thể làm gián đoạn quy trình bảo trì | Xác nhận trạng thái vận hành trước |
| Không kiểm tra sau khi sửa | Không biết shard đã STARTED hay vẫn lỗi | Theo dõi health, shards và recovery |

## 23. Checklist vận hành

- [ ] Xác định cluster health và index bị ảnh hưởng.
- [ ] Liệt kê tất cả shard UNASSIGNED.
- [ ] Phân biệt primary và replica.
- [ ] Gọi Allocation Explain cho đúng shard.
- [ ] Kiểm tra `unassigned_info.reason` và `allocation_status`.
- [ ] Đọc `can_allocate` và `allocate_explanation`.
- [ ] Kiểm tra từng node decision và decider.
- [ ] Kiểm tra disk watermark và free disk trên từng node.
- [ ] Kiểm tra allocation filters và data tier preference.
- [ ] Kiểm tra awareness attributes và forced awareness.
- [ ] Kiểm tra `same_shard` và số data node.
- [ ] Kiểm tra allocation enable ở cluster và index.
- [ ] Kiểm tra delayed allocation sau node leave.
- [ ] Kiểm tra recovery throttling và failed attempts.
- [ ] Chỉ chạy `retry_failed` sau khi đã sửa lỗi.
- [ ] Ưu tiên khôi phục in-sync shard copy hoặc restore snapshot.
- [ ] Không force allocate stale/empty primary nếu chưa chấp nhận data loss.
- [ ] Theo dõi health, recovery và shard state sau xử lý.
- [ ] Ghi lại nguyên nhân, thay đổi và kết quả.

## 24. Câu hỏi tự kiểm tra

1. Unassigned shard là gì?
2. Replica UNASSIGNED ảnh hưởng cluster health thế nào?
3. Primary UNASSIGNED ảnh hưởng cluster health thế nào?
4. Allocation Explain API hỗ trợ những HTTP method nào?
5. API có thể giải thích shard đang STARTED không?
6. `include_disk_info` và `include_yes_decisions` dùng để làm gì?
7. `unassigned_info.reason` khác `allocate_explanation` thế nào?
8. `can_allocate` có những giá trị phổ biến nào?
9. Decider `NO` có ý nghĩa gì?
10. Vì sao cần đọc `node_allocation_decisions`?
11. `disk_threshold` thường xuất hiện khi nào?
12. Low, high và flood-stage watermark có tác động khác nhau thế nào?
13. Allocation filter có thể khiến shard UNASSIGNED ra sao?
14. `same_shard` ngăn điều gì?
15. Allocation awareness có thể khiến replica chờ node khác zone thế nào?
16. Delayed allocation giải quyết vấn đề gì sau khi node rời cluster?
17. `throttling` khác `max_retry` thế nào?
18. Khi nào dùng `POST /_cluster/reroute?retry_failed=true`?
19. `no_valid_shard_copy` cần được xử lý ra sao?
20. Vì sao `allocate_stale_primary` và `allocate_empty_primary` có thể gây mất dữ liệu?
21. Dry run của Cluster Reroute API có tác dụng gì?
22. Cần kiểm tra những API nào sau khi khắc phục?
23. Vì sao không nên tắt disk threshold để ép shard allocation?
24. Một runbook tốt cần ghi lại những thông tin nào?

**Ghi nhớ:** Allocation Explain cho biết shard không được cấp phát vì lý do gì và từng node bị decider nào từ chối. Hãy xác định primary hay replica, đọc `unassigned_info`, `can_allocate` và node decisions, rồi kiểm tra disk, filter, tier, awareness, delayed allocation và recovery. Sửa nguyên nhân gốc trước khi retry. Với `no_valid_shard_copy`, ưu tiên phục hồi node hoặc snapshot; force allocate stale/empty primary chỉ là lựa chọn cuối cùng vì có thể làm mất dữ liệu.

## Tài liệu tham khảo

- [Explain the shard allocations — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-allocation-explain)
- [Diagnose unassigned shards — Elastic Docs](https://www.elastic.co/docs/troubleshoot/elasticsearch/diagnose-unassigned-shards)
- [Using the cluster allocation API for troubleshooting — Elastic Docs](https://www.elastic.co/docs/troubleshoot/elasticsearch/cluster-allocation-api-examples)
- [Watermark errors — Elastic Docs](https://www.elastic.co/docs/troubleshoot/elasticsearch/fix-watermark-errors)
- [Cluster-level shard allocation and routing settings — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cluster-level-shard-allocation-routing-settings)
- [Shard allocation awareness — Elastic Docs](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery/shard-allocation-awareness)
- [Reroute the cluster — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-reroute)
- [Delaying allocation when a node leaves — Elasticsearch Guide](https://www.elastic.co/guide/en/elasticsearch/reference/current/delayed-allocation.html)

Tên field, allocation deciders và default setting có thể thay đổi theo phiên bản hoặc loại deployment. Luôn đối chiếu response và tài liệu của cluster đang vận hành trước khi thay đổi cấu hình.

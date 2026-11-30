# Xử lý read-only index, disk watermark và shard chưa được gán

Bài học thuộc chương **Quan sát và xử lý lỗi** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Nội dung cũng thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch.

Khi Elasticsearch thiếu dung lượng, hệ thống có thể lần lượt ngừng phân bổ shard mới, di chuyển shard khỏi node đầy và chặn ghi vào index để bảo vệ dữ liệu. Người vận hành thường nhìn thấy index chuyển sang read-only, cluster yellow hoặc red, replica không được gán, recovery kéo dài và indexing request bị từ chối. Những triệu chứng này liên quan với nhau nhưng cần chẩn đoán theo đúng nguyên nhân.

Bài học này giải thích disk watermark, cơ chế flood-stage block, cách xác định lý do shard chưa được gán và quy trình xử lý để khôi phục khả năng ghi mà vẫn bảo toàn dữ liệu.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích low, high và flood-stage disk watermark.
- Phân biệt phần trăm dung lượng đã dùng với ngưỡng dung lượng trống tính bằng byte.
- Nhận biết block `index.blocks.read_only_allow_delete` do flood stage và block read-only được đặt thủ công.
- Kiểm tra dung lượng theo node, data path, shard và data tier.
- Dùng Allocation Explain để tìm quyết định ngăn shard được gán.
- Xử lý unassigned primary và replica theo mức độ rủi ro.
- Khôi phục ghi sau khi giải quyết áp lực đĩa.
- Xây dựng cảnh báo và quy trình phòng ngừa disk watermark tái diễn.

## 1. Hiểu disk watermark

Elasticsearch theo dõi dung lượng filesystem trên các data node để quyết định có thể phân bổ shard vào node hay không. Các ngưỡng này được gọi là disk watermark.

Có ba mức chính:

| Watermark | Vai trò | Hành vi điển hình |
|---|---|---|
| Low | Giữ dung lượng dự phòng khi phân bổ shard | Hạn chế gán thêm shard vào node đã vượt ngưỡng |
| High | Giảm tải trên node gần đầy | Cố gắng di chuyển shard khỏi node vượt ngưỡng |
| Flood stage | Bảo vệ node khỏi hết dung lượng | Đặt index block read-only allow delete cho index có shard trên node |

Các watermark được đánh giá theo từng node và filesystem chứa dữ liệu shard. Tổng dung lượng trống của toàn cluster không đủ để kết luận cluster còn khả năng phân bổ shard. Một node có thể đầy trong khi các node khác vẫn còn nhiều dung lượng.

### 1.1. Phần trăm đã dùng và dung lượng trống

Watermark có thể được cấu hình theo phần trăm hoặc theo dung lượng byte. Hai kiểu biểu diễn có ý nghĩa khác nhau:

- Giá trị phần trăm biểu thị tỷ lệ dung lượng **đã sử dụng**. Ví dụ `85%` nghĩa là filesystem đã dùng 85% và còn khoảng 15% trống.
- Giá trị byte biểu thị dung lượng **còn trống**. Ví dụ `50gb` nghĩa là cần giữ 50 GB trống; khi dung lượng khả dụng thấp hơn ngưỡng này, watermark tương ứng bị vượt.

Không được đọc nhầm `50gb` thành 50 GB đã sử dụng. Với phần trăm, con số càng cao thì node càng đầy. Với byte còn trống, con số càng cao thì yêu cầu dự phòng càng nghiêm ngặt.

Các watermark trong cùng cấu hình phải dùng nhất quán một kiểu đơn vị: phần trăm hoặc byte. Không trộn phần trăm với byte giữa low, high và flood stage. Với ngưỡng phần trăm, cấu hình `max_headroom` có thể giới hạn lượng dung lượng trống tối đa mà watermark yêu cầu trên filesystem lớn. Cơ chế này không áp dụng theo cùng cách khi dùng ngưỡng byte.

### 1.2. Giá trị mặc định và phiên bản

Các giá trị mặc định phổ biến trong nhiều phiên bản Elasticsearch là low 85%, high 90% và flood stage 95%, nhưng giá trị hiệu lực còn phụ thuộc phiên bản, data tier và setting đã được người vận hành ghi đè. Một số phiên bản cũng áp dụng mặc định `max_headroom` cho ngưỡng phần trăm.

Không nên dựa vào con số mặc định được nhớ từ một phiên bản khác. Hãy đọc cấu hình hiệu lực trên cluster:

```http
GET /_cluster/settings?include_defaults=true&flat_settings=true
```

Chú ý các setting:

- `cluster.routing.allocation.disk.threshold_enabled`
- `cluster.routing.allocation.disk.watermark.low`
- `cluster.routing.allocation.disk.watermark.high`
- `cluster.routing.allocation.disk.watermark.flood_stage`
- Các setting `max_headroom` tương ứng nếu phiên bản hỗ trợ.

Nếu setting xuất hiện trong `persistent` hoặc `transient`, đó là giá trị được ghi đè. Phần `defaults` giúp đối chiếu giá trị mặc định của phiên bản đang chạy.

### 1.3. Cơ chế low watermark

Low watermark ngăn Elasticsearch tiếp tục phân bổ shard vào node đã sử dụng quá nhiều dung lượng. Mục tiêu là giữ chỗ cho indexing, merge và recovery.

Khi một node vượt low watermark, shard mới thường không được phân bổ vào node đó. Có ngoại lệ đối với một số trường hợp phân bổ primary shard mới được tạo; vì vậy, không nên kết luận rằng low watermark chặn tuyệt đối mọi loại allocation.

Nếu các node còn lại không đủ dung lượng hoặc không đủ điều kiện nhận shard, shard có thể ở trạng thái unassigned dù cluster vẫn có tổng dung lượng trống.

### 1.4. Cơ chế high watermark

High watermark kích hoạt hành vi di chuyển shard khỏi node có dung lượng đã sử dụng vượt ngưỡng. Elasticsearch tìm node đích đáp ứng các điều kiện allocation, data tier, awareness và disk watermark.

Nếu không có node đích phù hợp, shard có thể tiếp tục nằm trên node vượt high watermark. Việc thêm node chỉ có ích khi node mới có đúng data role, đủ dung lượng và được phép nhận shard theo các allocation rule.

### 1.5. Cơ chế flood stage

Khi filesystem của node vượt flood-stage watermark, Elasticsearch đặt block `index.blocks.read_only_allow_delete` cho các index có ít nhất một shard được phân bổ trên node đó. Mục đích là ngăn các thao tác ghi làm filesystem đầy hoàn toàn.

Block này cho phép xóa index hoặc document để hỗ trợ giải phóng dữ liệu, nhưng các thao tác ghi thông thường sẽ bị chặn. Ứng dụng có thể nhận lỗi khi index, update hoặc bulk write.

Khi disk usage giảm xuống dưới high watermark, Elasticsearch có thể tự động gỡ block được đặt do flood stage. Nếu dung lượng vẫn vượt ngưỡng, block có thể tiếp tục được áp dụng. Vì vậy, xử lý block trước khi giải phóng dung lượng thường chỉ làm lỗi xuất hiện trở lại.

## 2. Nhận biết index read-only

### 2.1. Triệu chứng thường gặp

Một index bị block do flood stage có thể biểu hiện qua:

- Index hoặc bulk request trả về lỗi ghi bị chặn.
- Response có thông báo index đang bị read-only hoặc read-only-allow-delete.
- Index setting có `blocks.read_only_allow_delete: true`.
- Một hoặc nhiều data node vượt flood-stage watermark.
- Shard allocation hoặc recovery gặp khó khăn do thiếu dung lượng.
- Cluster có thể chuyển sang yellow hoặc red nếu shard không thể được phân bổ.

Không phải mọi index read-only đều do disk watermark. Block có thể được đặt thủ công, bởi automation, quy trình bảo trì hoặc một chính sách khác. Cần kiểm tra setting và tình trạng disk trước khi quyết định gỡ block.

### 2.2. Kiểm tra block trên index

Đọc setting của index:

```http
GET /orders-*/_settings?filter_path=*.settings.index.blocks.*
```

Có thể kiểm tra một index cụ thể:

```http
GET /orders-2026.11.29/_settings
```

Các block thường cần phân biệt:

| Setting | Ý nghĩa |
|---|---|
| `index.blocks.write` | Chặn thao tác ghi |
| `index.blocks.read_only` | Đặt index ở chế độ read-only |
| `index.blocks.read_only_allow_delete` | Chặn ghi thông thường nhưng cho phép xóa để hỗ trợ tình huống thiếu dung lượng |
| `index.blocks.metadata` | Chặn các thay đổi metadata của index |

Nếu `read_only_allow_delete` đang bật, hãy kiểm tra disk watermark và lịch sử vận hành trước khi gỡ. Nếu `read_only` hoặc `write` được đặt bởi quản trị viên hay automation, cần tìm chủ thể đã đặt block và xác nhận mục đích của nó.

### 2.3. Phân biệt block tự động và block thủ công

Một block xuất hiện cùng lúc node vượt flood stage thường liên quan đến disk threshold monitor. Tuy nhiên, chỉ nhìn giá trị `true` không đủ để xác định ai đã đặt nó.

Quy trình chẩn đoán:

1. Kiểm tra setting block trên index.
2. Kiểm tra dung lượng từng data node và data path.
3. Kiểm tra log Elasticsearch quanh thời điểm block xuất hiện.
4. Đọc cluster settings và lịch sử thay đổi cấu hình nếu có.
5. Kiểm tra automation, ILM hoặc thao tác quản trị có thể đã đặt block.
6. Chỉ gỡ block sau khi xác định nguyên nhân và đã xử lý điều kiện gây block.

## 3. Đo dung lượng theo node và shard

### 3.1. Xem dung lượng phân bổ trên từng node

CAT Allocation cung cấp tổng quan số shard và disk usage theo node:

```http
GET /_cat/allocation?v
```

Có thể xem các trường cần thiết của node:

```http
GET /_cat/nodes?v&h=name,roles,disk.total,disk.used,disk.avail,disk.used_percent
```

Nếu một node có tỷ lệ sử dụng cao hơn hẳn các node còn lại, hãy tìm shard đang chiếm dung lượng và kiểm tra allocation rule. Một cluster có dung lượng trống lớn ở cold tier vẫn có thể gặp flood stage trên hot tier nếu dữ liệu không thể chuyển giữa các tier theo cấu hình hiện tại.

### 3.2. Kiểm tra filesystem statistics

Node Stats cho biết dung lượng filesystem mà Elasticsearch quan sát được:

```http
GET /_nodes/stats/fs
```

Để xem thêm index và shard activity:

```http
GET /_nodes/stats/fs,indices
```

Đối chiếu số liệu này với hệ điều hành hoặc hệ thống giám sát hạ tầng. Các nguyên nhân chênh lệch có thể gồm filesystem dùng chung, nhiều data path, file log hoặc dữ liệu ngoài Elasticsearch trên cùng volume.

Không chỉ kiểm tra tổng disk của máy chủ. Cần xác định filesystem thực sự chứa data path của Elasticsearch và node nào đang sử dụng filesystem đó.

### 3.3. Tìm shard lớn và shard phân bố lệch

Liệt kê shard của index:

```http
GET /_cat/shards/orders?v&h=index,shard,prirep,state,docs,store,node,unassigned.reason
```

Liệt kê shard lớn trên toàn cluster:

```http
GET /_cat/shards?v&s=store:desc&h=index,shard,prirep,state,store,node
```

Nếu một index có shard lớn bất thường, kiểm tra routing, document size, retention và cách chọn số primary shard. Một shard lớn có thể làm node chứa nó vượt watermark dù các node khác còn nhiều dung lượng.

### 3.4. Kiểm tra recovery và pending tasks

```http
GET /_cat/recovery?v
GET /_cluster/pending_tasks
GET /_cluster/health?level=shards
```

Recovery có thể sử dụng đáng kể disk I/O và network. Khi xử lý sự cố, hãy theo dõi recovery đang chạy, shard nào đang di chuyển và liệu node đích có đủ dung lượng để hoàn thành quá trình.

## 4. Xử lý index bị read-only do flood stage

Quy trình an toàn gồm giải phóng hoặc mở rộng dung lượng, chờ watermark được đáp ứng, sau đó xác minh và gỡ block còn sót lại.

### Bước 1: Xác định node vượt flood stage

Dùng CAT Allocation, CAT Nodes và Node Stats để xác định node hoặc filesystem đang đầy. Xem shard nào trên node đó thuộc index bị block.

Không chỉ nhìn tổng dung lượng cluster. Xác định đúng node và data path đang kích hoạt flood stage.

### Bước 2: Ngăn dung lượng tiếp tục tăng

Tùy workload, có thể tạm thời:

- Giảm tốc độ bulk indexing hoặc dừng batch không thiết yếu.
- Tạm dừng ingest nguồn đang tạo dữ liệu bất thường.
- Giảm concurrency của job reindex hoặc update-by-query.
- Tạm ngừng tác vụ tạo index mới có tốc độ tăng cao.
- Kiểm tra log, translog và file hệ thống tăng bất thường.

Mục tiêu là ngăn node tiếp tục tiến sâu vào vùng nguy hiểm trong lúc chuẩn bị capacity.

### Bước 3: Giải phóng hoặc bổ sung dung lượng

Các lựa chọn thường dùng:

- Mở rộng volume hoặc filesystem của data node.
- Thêm data node có role và tier phù hợp.
- Xóa index hết retention sau khi xác nhận không còn cần dùng và đã có backup nếu cần.
- Điều chỉnh ILM để rollover và xóa dữ liệu theo chính sách.
- Di chuyển workload hoặc shard sang tier có dung lượng và điều kiện allocation phù hợp.

Xóa document không đồng nghĩa dung lượng filesystem được trả lại ngay. Lucene đánh dấu document đã xóa và dung lượng chỉ được thu hồi sau merge phù hợp. Force merge trên index đang thiếu disk có thể cần thêm dung lượng tạm và làm tình hình tệ hơn.

Đóng index cũng không phải cách giải phóng disk đáng tin cậy: shard data vẫn nằm trên filesystem. Chỉ xóa index khi đã xác nhận phạm vi dữ liệu được phép loại bỏ.

### Bước 4: Chờ disk usage xuống dưới high watermark

Sau khi mở rộng hoặc giải phóng dung lượng, theo dõi lại:

```http
GET /_cat/allocation?v
GET /_cat/nodes?v&h=name,disk.used_percent,disk.avail,disk.total
GET /_cluster/health
```

Đợi disk threshold monitor cập nhật số liệu và Elasticsearch hoàn tất các relocation cần thiết. Không nên lập tức gỡ block trong khi node vẫn vượt high watermark.

### Bước 5: Kiểm tra và gỡ block còn sót lại

Nếu dung lượng đã nằm dưới high watermark nhưng index vẫn bị block, kiểm tra setting và xác định block còn lại có đúng là flood-stage block hay không.

Có thể reset block trên index hoặc phạm vi index đã xác định:

```http
PUT /orders-2026.11.29/_settings
{
  "index.blocks.read_only_allow_delete": null
}
```

Nếu có nhiều index đã được kiểm kê và cần gỡ cùng lúc, dùng pattern hẹp và xác nhận danh sách index trước khi gửi request. Tránh áp dụng wildcard quá rộng khi chưa biết index nào đang bị block vì lý do khác.

Không gỡ block bằng cách đặt tất cả block về false một cách mù quáng. Điều đó có thể xóa một giới hạn ghi được thiết lập có chủ đích.

### Bước 6: Xác minh ghi và theo dõi

Kiểm tra setting:

```http
GET /orders-2026.11.29/_settings?filter_path=*.settings.index.blocks.*
```

Thử một thao tác ghi có kiểm soát trên index thử nghiệm hoặc qua luồng nghiệp vụ phù hợp. Theo dõi bulk rejection, disk usage, allocation và cluster health sau khi mở lại ingest.

Nếu block xuất hiện lại, node vẫn đang vượt flood stage hoặc còn một node khác trong cùng index có áp lực đĩa. Quay lại bước xác định node và xử lý capacity thay vì liên tục reset setting.

## 5. Shard chưa được gán (unassigned shard)

Shard có trạng thái unassigned khi Elasticsearch chưa thể đặt shard copy lên node phù hợp. Unassigned shard không phải lúc nào cũng là lỗi nghiêm trọng, nhưng primary unassigned có thể làm index không phục vụ được dữ liệu tương ứng.

### 5.1. Phân biệt primary và replica

- **Primary unassigned:** shard chính chưa được gán. Index có thể chuyển red nếu primary chưa có bản sao hợp lệ để phục hồi.
- **Replica unassigned:** primary vẫn hoạt động nhưng một hoặc nhiều bản sao chưa được gán. Cluster thường ở yellow.
- **Replica không thể đặt cùng node với primary:** nếu cluster không có đủ node phù hợp, replica sẽ tiếp tục unassigned. Điều này thường gặp trong cluster thử nghiệm chỉ có một data node.

Kiểm tra trạng thái:

```http
GET /_cat/shards?v&h=index,shard,prirep,state,unassigned.reason,node
GET /_cluster/health?level=shards
```

Trường `unassigned.reason` giúp phân loại sự kiện dẫn đến trạng thái unassigned, ví dụ node rời cluster, index mới được tạo, replica được thêm hoặc allocation bị hủy.

### 5.2. Nguyên nhân phổ biến

| Nguyên nhân | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Disk watermark | Node đích không đủ dung lượng trống | Giải quyết disk pressure hoặc bổ sung node |
| Không đủ data node | Replica không thể nằm cùng node với primary | Thêm node phù hợp hoặc điều chỉnh số replica theo SLA |
| Allocation filter | Node không khớp include/exclude/require | Kiểm tra index và cluster allocation filters |
| Data tier không phù hợp | Node không có role/tier được yêu cầu | Bổ sung node đúng tier hoặc điều chỉnh tier preference |
| Shard awareness | Không thỏa zone/rack awareness | Khôi phục topology hoặc xem lại awareness policy |
| Allocation bị tắt | Cluster setting đang hạn chế allocation | Khôi phục setting theo runbook |
| Vượt shard limit | Node không được nhận thêm shard | Điều chỉnh shard count hoặc capacity theo giới hạn |
| Allocation failure | Shard liên tục lỗi khi khởi tạo | Đọc failure details và sửa nguyên nhân trước khi retry |
| Node vừa rời cluster | Replica allocation đang trì hoãn | Chờ delayed allocation hoặc xác nhận node đã mất hẳn |

### 5.3. Dùng Allocation Explain

Allocation Explain là công cụ quan trọng để biết vì sao một shard không thể được gán. Ví dụ kiểm tra replica shard 0 của index orders:

```http
POST /_cluster/allocation/explain
{
  "index": "orders",
  "shard": 0,
  "primary": false
}
```

Đối với primary shard:

```http
POST /_cluster/allocation/explain
{
  "index": "orders",
  "shard": 0,
  "primary": true
}
```

Đọc các phần:

- `can_allocate`: kết luận allocation có thể thực hiện hay không.
- `allocate_explanation`: giải thích tổng quát.
- `node_allocation_decisions`: quyết định của từng node ứng viên.
- `deciders`: từng điều kiện cho phép hoặc từ chối allocation.

Các decider có thể chỉ ra disk threshold, same shard, filter, awareness, data tier, shard limit hoặc allocation setting. Hãy xử lý điều kiện bị từ chối thay vì đoán và chạy reroute liên tục.

### 5.4. Kiểm tra allocation settings

Đọc cluster settings:

```http
GET /_cluster/settings?include_defaults=true&flat_settings=true
```

Chú ý các setting liên quan:

- `cluster.routing.allocation.enable`
- `cluster.routing.rebalance.enable`
- `cluster.routing.allocation.include.*`
- `cluster.routing.allocation.exclude.*`
- `cluster.routing.allocation.require.*`
- `cluster.routing.allocation.disk.*`
- `cluster.max_shards_per_node` nếu phiên bản và cấu hình đang dùng có setting này.

Kiểm tra cả index-level allocation setting:

```http
GET /orders/_settings?filter_path=*.settings.index.routing.*
```

Một setting allocation filter được đặt ở index có thể ngăn shard đến một node dù node đó còn nhiều disk. Hãy kiểm tra cả persistent/transient cluster settings và index settings.

## 6. Xử lý unassigned shard theo nguyên nhân

### 6.1. Unassigned do disk watermark

Nếu Allocation Explain cho thấy disk threshold decider từ chối node, xử lý dung lượng trước. Mở rộng volume, thêm data node đúng tier hoặc loại bỏ index hết retention. Sau đó theo dõi relocation và chạy Allocation Explain lại.

Không giảm watermark xuống thấp chỉ để ép shard được gán. Cách đó có thể đưa node tới tình trạng hết disk và gây gián đoạn toàn cluster.

### 6.2. Unassigned replica do thiếu node

Một shard primary và replica không thể được đặt trên cùng node. Nếu cluster chỉ có một data node, replica sẽ unassigned dù node còn dung lượng.

Nếu môi trường production cần chịu lỗi node, bổ sung data node và đảm bảo replica có thể nằm trên failure domain khác. Chỉ giảm số replica khi SLA cho phép và có phương án bảo vệ dữ liệu tương ứng.

### 6.3. Unassigned do allocation filter hoặc data tier

Kiểm tra:

- Index có setting `index.routing.allocation.require.*` hoặc `include/exclude` không.
- Cluster có setting `cluster.routing.allocation.require/include/exclude` không.
- Index có `index.routing.allocation.include._tier_preference` phù hợp với node hiện có không.
- Node có data role tương ứng với tier cần nhận shard không.
- Awareness attribute như zone hoặc rack có đủ giá trị trên topology hiện tại không.

Nếu filter yêu cầu một zone không còn node, shard sẽ không được phân bổ. Điều chỉnh filter chỉ sau khi xác nhận yêu cầu sẵn sàng và failure-domain policy.

### 6.4. Unassigned do allocation bị tắt

Setting `cluster.routing.allocation.enable` có thể nhận các giá trị như:

- `all`: cho phép mọi loại shard allocation.
- `primaries`: chỉ cho phép primary shard.
- `new_primaries`: chỉ cho phép primary shard mới.
- `none`: tắt allocation.

Một số quy trình rolling restart hoặc bảo trì có thể tạm thay đổi setting này. Nếu bảo trì đã kết thúc nhưng setting chưa được khôi phục, shard sẽ tiếp tục unassigned.

Khôi phục giá trị phù hợp với chính sách cluster, ví dụ:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "all"
  }
}
```

Chỉ thực hiện nếu đã xác nhận việc tắt allocation là nguyên nhân và không còn quy trình bảo trì cần giữ setting đó.

### 6.5. Unassigned sau allocation failure

Nếu shard thất bại nhiều lần, đọc failure details bằng Allocation Explain. Sửa lỗi filesystem, corruption, plugin, mapping hoặc tài nguyên trước khi yêu cầu retry.

Sau khi nguyên nhân được khắc phục, có thể yêu cầu Elasticsearch thử lại các shard allocation đã thất bại:

```http
POST /_cluster/reroute?retry_failed=true
```

Request này không sửa nguyên nhân gốc. Nếu lỗi vẫn còn, shard sẽ tiếp tục thất bại.

### 6.6. Primary không có shard copy hợp lệ

Đây là tình huống có rủi ro mất dữ liệu cao. Nếu không còn bản shard in-sync hợp lệ, Elasticsearch không thể tự phục hồi primary từ một replica không tồn tại hoặc không hợp lệ.

Trước khi xem xét thao tác khôi phục thủ công:

1. Kiểm tra node cũ có thể quay lại và cung cấp shard copy hay không.
2. Kiểm tra snapshot gần nhất và khả năng restore.
3. Đối chiếu nguồn dữ liệu gốc hoặc bản sao ở cluster khác nếu có.
4. Xác định rõ mức dữ liệu có thể mất và được chủ hệ thống chấp nhận.
5. Chọn phương án phục hồi có kiểm soát và ghi lại quyết định.

Các lệnh allocate stale primary hoặc allocate empty primary có thể làm mất dữ liệu. Empty primary tạo shard rỗng và bỏ dữ liệu cũ; stale primary có thể chọn bản sao cũ hơn, làm mất các ghi nhận mới hơn. Không dùng chúng như cách sửa nhanh cho cluster red.

## 7. Quy trình xử lý sự cố end-to-end

Khi cluster gặp disk watermark và unassigned shard cùng lúc, nên xử lý theo thứ tự sau:

1. **Đánh giá mức độ:** xem cluster health, index bị ảnh hưởng, primary/replica unassigned và lỗi ghi từ ứng dụng.
2. **Xác định node đầy:** dùng CAT Allocation, CAT Nodes và Node Stats để tìm filesystem vượt watermark.
3. **Tìm shard liên quan:** liệt kê shard trên node đầy, dung lượng từng shard và index đang bị block.
4. **Đọc Allocation Explain:** xác định disk threshold hay một decider khác đang ngăn shard được gán.
5. **Ngăn tăng trưởng bất thường:** throttle ingest, bulk, reindex hoặc job đang làm disk tăng nhanh.
6. **Khôi phục capacity:** mở rộng volume, thêm data node đúng tier hoặc xóa index đã hết retention sau khi xác minh.
7. **Theo dõi relocation và recovery:** chờ disk usage giảm và shard được phân bổ.
8. **Gỡ read-only block còn tồn tại:** chỉ sau khi node đã dưới high watermark và đã xác định block thuộc flood stage.
9. **Xác minh primary/replica:** kiểm tra cluster health, shard state, số bản sao và khả năng ghi.
10. **Mở lại traffic theo từng bước:** tăng dần ingest, theo dõi disk usage và lỗi ghi.
11. **Ghi nhận hậu kiểm:** nguyên nhân, dung lượng tăng, thời gian phục hồi, dữ liệu có nguy cơ mất và hành động phòng ngừa.

Sơ đồ quyết định:

```mermaid
flowchart TD
    A["Index write bị chặn hoặc shard unassigned"] --> B["Kiểm tra disk usage từng data node"]
    B --> C{"Node vượt flood stage?"}
    C -->|Có| D["Flood-stage read_only_allow_delete"]
    D --> E["Throttle ingest và bổ sung / giải phóng disk"]
    E --> F["Disk usage xuống dưới high watermark"]
    F --> G["Kiểm tra và gỡ block còn lại"]
    C -->|Không| H["Allocation Explain"]
    H --> I{"Decider từ chối?"}
    I -->|Disk threshold| E
    I -->|Filter / tier / awareness| J["Sửa topology hoặc allocation rule"]
    I -->|Replica thiếu node| K["Thêm node phù hợp hoặc rà soát replica"]
    I -->|Allocation failure| L["Sửa nguyên nhân rồi retry"]
    I -->|Primary không có bản sao hợp lệ| M["Khôi phục từ shard copy hoặc snapshot"]
    G --> N["Kiểm tra shard và thử ghi"]
    J --> N
    K --> N
    L --> N
    M --> N
```

## 8. Những thao tác dễ làm sự cố nặng hơn

- **Chỉ gỡ read-only block:** nếu disk vẫn vượt flood stage, block có thể được áp dụng lại và write tiếp tục thất bại.
- **Tắt disk threshold allocation:** Elasticsearch có thể tiếp tục phân bổ shard vào node gần hết dung lượng, làm tăng nguy cơ filesystem đầy.
- **Giảm watermark quá thấp:** có thể khiến node nhận thêm shard dù không đủ headroom cho merge và recovery.
- **Xóa document để mong disk giảm ngay:** Lucene có thể chỉ thu hồi dung lượng sau merge.
- **Force merge trên node đầy:** merge cần disk tạm và I/O, có thể làm node thiếu dung lượng nghiêm trọng hơn.
- **Đóng index để giải phóng dung lượng:** dữ liệu shard vẫn nằm trên disk.
- **Xóa index mà chưa xác minh retention hoặc snapshot:** có thể làm mất dữ liệu cần thiết.
- **Retry allocation liên tục:** nếu decider vẫn từ chối, retry không giải quyết được nguyên nhân.
- **Allocate empty primary tùy tiện:** có thể loại bỏ dữ liệu shard cũ.
- **Chỉ nhìn tổng dung lượng cluster:** node hoặc tier riêng lẻ vẫn có thể vượt watermark.

## 9. Phòng ngừa disk watermark tái diễn

### 9.1. Theo dõi theo node và data tier

Dashboard cần có:

| Nhóm | Chỉ số |
|---|---|
| Disk | Total, used, available và used percent theo node/data path |
| Shard | Shard size, số shard mỗi node, unassigned và relocation |
| Cluster | Health, pending tasks, allocation decisions |
| Index | Primary store, total store, document count, deleted docs |
| Ingest | Document/byte mỗi phút, bulk rejection, tốc độ tăng index |
| Recovery | Recovery duration, bytes recovered, tốc độ network và disk |
| Lifecycle | Index age, rollover, retention, số index theo tier |

Đặt cảnh báo trước low watermark để có thời gian xử lý. Cảnh báo cần tính cả tốc độ tăng dung lượng, không chỉ ngưỡng hiện tại.

### 9.2. Dự báo thời gian còn lại

Có thể ước lượng thời gian tới ngưỡng capacity:

```text
time_to_threshold =
    (available_bytes - reserved_headroom_bytes)
    / disk_growth_bytes_per_second
```

Đây là phép ước lượng tuyến tính. Cần điều chỉnh theo ngày cao điểm, merge, reindex, recovery và thay đổi retention. Nếu tốc độ tăng trưởng thay đổi mạnh, dùng trung bình trượt và kịch bản tải cao.

### 9.3. Quản lý vòng đời index

Dùng ILM hoặc data stream lifecycle để:

- Rollover index theo tuổi hoặc kích thước primary shard.
- Chuyển index sang tier phù hợp với tần suất truy cập.
- Xóa dữ liệu hết retention theo yêu cầu nghiệp vụ.
- Giữ snapshot theo chính sách backup độc lập.

Retention là cách kiểm soát tăng trưởng dài hạn. Không chờ đến flood stage mới quyết định dữ liệu nào có thể xóa.

### 9.4. Thiết kế capacity và shard

Khi lập kế hoạch:

- Tính dung lượng primary và replica theo retention.
- Dành headroom cho segment merge, translog, recovery và relocation.
- Chọn số primary shard để tránh shard quá lớn hoặc quá nhỏ.
- Phân bố shard theo node, zone và data tier.
- Bảo đảm có node đích đủ disk để nhận shard khi một node vượt high watermark.
- Kiểm tra volume growth và cảnh báo của hệ điều hành.

Thêm node nhưng không thêm đúng data role hoặc không thỏa allocation filter có thể không giúp shard rời node đầy. Capacity plan phải kiểm tra khả năng nhận shard của node đích.

## 10. Bài thực hành

Tạo một cluster thử nghiệm có ít nhất hai data node. Nạp dữ liệu vào index có primary và replica để quan sát allocation.

1. Kiểm tra watermark hiệu lực bằng Cluster Settings API.
2. Đọc disk usage theo node bằng CAT Allocation và Node Stats.
3. Xem shard allocation và xác định primary/replica trên từng node.
4. Trong môi trường lab có thể kiểm soát, tạo disk pressure để quan sát low, high và flood-stage behavior. Không thực hiện thao tác làm đầy disk trên production.
5. Ghi nhận index block được áp dụng khi node vượt flood stage.
6. Giải phóng hoặc mở rộng dung lượng và quan sát block được tự động gỡ sau khi disk xuống dưới high watermark.
7. Tạo một tình huống replica unassigned bằng cách dùng cluster chỉ có một data node hoặc cấu hình topology thử nghiệm.
8. Gọi Allocation Explain để xác định decider từ chối.
9. Khôi phục node/topology hoặc setting phù hợp, theo dõi shard recovery.
10. Ghi lại thời gian từ lúc xử lý disk đến khi index ghi được và cluster đạt trạng thái mong muốn.

Câu hỏi thảo luận:

- Vì sao low watermark không đồng nghĩa index lập tức bị read-only?
- Khi dùng byte watermark, con số biểu thị disk đã dùng hay dung lượng còn trống?
- Vì sao gỡ `index.blocks.read_only_allow_delete` trước khi giải phóng disk không giải quyết được sự cố?
- Tại sao cluster còn nhiều dung lượng tổng nhưng một shard vẫn không được gán?
- Replica unassigned trong cluster một node có phải luôn là lỗi dữ liệu không?
- Allocation Explain giúp phân biệt disk pressure với allocation filter như thế nào?
- Vì sao force merge có thể làm sự cố disk watermark nghiêm trọng hơn?
- Khi nào cần dùng snapshot để phục hồi thay vì allocate stale hoặc empty primary?

## 11. Checklist xử lý read-only và unassigned shard

- [ ] Đã xác định index block là do flood stage hay được đặt bởi một nguồn khác.
- [ ] Đã kiểm tra disk usage theo từng node và data path.
- [ ] Đã đọc watermark hiệu lực và xác nhận đơn vị phần trăm/byte.
- [ ] Đã xác định node vượt low, high hoặc flood-stage watermark.
- [ ] Đã kiểm tra shard lớn và shard đang nằm trên node đầy.
- [ ] Đã dùng Allocation Explain cho shard chưa được gán.
- [ ] Đã kiểm tra allocation filters, data tier, awareness và shard limits.
- [ ] Đã xác nhận cluster allocation không bị tắt ngoài dự kiến.
- [ ] Đã throttle workload gây tăng disk bất thường.
- [ ] Đã mở rộng hoặc giải phóng disk theo retention và backup policy.
- [ ] Đã chờ disk usage xuống dưới high watermark.
- [ ] Đã kiểm tra và gỡ block còn sót lại đúng phạm vi.
- [ ] Đã xác minh primary/replica allocation và thử ghi.
- [ ] Đã theo dõi disk, recovery và cảnh báo sau khi mở lại ingest.

Read-only index và unassigned shard thường là tín hiệu cho thấy Elasticsearch đang bảo vệ cluster hoặc không tìm được node đáp ứng điều kiện allocation. Hãy đo dung lượng ở cấp node, đọc quyết định allocation và xử lý nguyên nhân trước khi thay đổi setting. Khi capacity, topology và lifecycle được quản lý đúng, cluster có thể phục hồi khả năng ghi và phân bổ shard mà không phải đánh đổi dữ liệu một cách thiếu kiểm soát.


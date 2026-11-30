# Disk watermark, flood-stage block và quản lý dung lượng

## 1. Vì sao Elasticsearch cần disk watermarks?

Elasticsearch lưu shard trên các data nodes. Mỗi node sử dụng filesystem để chứa Lucene segments, translog, metadata và các tệp vận hành khác. Khi filesystem gần đầy, node có thể không ghi được segment mới, không hoàn tất merge, không phục hồi shard và thậm chí làm hỏng khả năng hoạt động của các dịch vụ khác cùng dùng ổ đĩa.

Elasticsearch có **disk-based shard allocation** để theo dõi dung lượng trống và điều phối shard. Cơ chế này dùng ba ngưỡng chính:

- **Low watermark:** hạn chế phân bổ shard mới vào node đã dùng nhiều dung lượng.
- **High watermark:** yêu cầu di chuyển shard khỏi node có disk usage cao.
- **Flood-stage watermark:** biện pháp bảo vệ cuối cùng; đặt index block để ngăn ghi vào các index có shard trên node bị cạn dung lượng.

Các ngưỡng mặc định theo phần trăm thường là 85%, 90% và 95% dung lượng đã sử dụng. Đây là ngưỡng mặc định, không phải mục tiêu sử dụng disk cần đạt. Hãy giữ khoảng trống đủ lớn cho ingest, translog, merge, recovery và các hoạt động nền.

Khi node chạm flood stage, Elasticsearch tự đặt block có tên **index.blocks.read_only_allow_delete** trên mọi index có ít nhất một shard nằm trên node bị ảnh hưởng. Search vẫn có thể hoạt động, nhưng các thao tác ghi/update bị từ chối. Block được tự động gỡ khi disk usage của node giảm xuống dưới high watermark.

Bài thuộc chương **Quản trị cluster** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối disk allocation decider, shard relocation, data tiers, index blocks, dung lượng filesystem, monitoring, capacity planning, ILM, snapshots và quy trình xử lý sự cố.

Sau bài học, bạn có thể:

1. Giải thích low, high và flood-stage watermark.
2. Phân biệt ngưỡng theo phần trăm với ngưỡng theo byte.
3. Hiểu vai trò của max_headroom và giá trị mặc định.
4. Xác định node, filesystem và shard đang gây disk pressure.
5. Giải thích vì sao shard không thể relocation dù node đã vượt high watermark.
6. Hiểu block read_only_allow_delete và giới hạn của nó.
7. Khôi phục ghi dữ liệu bằng cách giải phóng hoặc bổ sung dung lượng.
8. Theo dõi disk, shard relocation, recovery và allocation decisions.
9. Lập capacity plan theo data tier, replica và retention.
10. Tránh các thao tác làm disk pressure nghiêm trọng hơn.
11. Tích hợp cảnh báo và xử lý lỗi trong ứng dụng Java/Spring.
12. Thực hành kiểm tra watermark bằng REST API trên cluster lab.

**Nguyên tắc vận hành:** giữ disk headroom trước khi chạm ngưỡng; khi flood stage xuất hiện, giải phóng hoặc bổ sung dung lượng để node xuống dưới high watermark. Không vô hiệu hóa disk allocation protection chỉ để bỏ lỗi ghi.

## 2. Ba mức disk watermark

### 2.1. Bảng hành vi mặc định

| Ngưỡng | Mặc định | Hành vi của Elasticsearch | Ý nghĩa vận hành |
|---|---:|---|---|
| Low | 85% used | Không phân bổ thêm shard vào node vượt ngưỡng, ngoại trừ primary shard của index mới | Hạn chế đưa thêm dữ liệu lên node |
| High | 90% used | Cố gắng relocation shard ra khỏi node vượt ngưỡng | Giảm dung lượng sử dụng trên node |
| Flood stage | 95% used | Đặt index.blocks.read_only_allow_delete lên index có shard trên node bị ảnh hưởng | Chặn write để tránh filesystem đầy |

Các giá trị trên là mặc định phổ biến của Elasticsearch hiện hành. Cluster có thể được cấu hình khác, vì vậy hãy đọc effective settings trước khi phân tích một cảnh báo.

### 2.2. Low watermark

Khi node vượt low watermark, disk allocation decider ngăn phân bổ shard mới vào node đó. Điều này giúp node không tiếp tục nhận thêm shard khi disk đã gần ngưỡng cao.

Có một ngoại lệ quan trọng: low watermark không ngăn primary shard của index mới được tạo trên node, nhưng replica của index đó vẫn có thể bị ngăn phân bổ. Vì vậy, index mới có thể có primary nhưng replica ở trạng thái unassigned do disk threshold.

Low watermark không tự di chuyển những shard đang nằm trên node. Nó chủ yếu ngăn nhận thêm shard. Việc di chuyển shard được kích hoạt bởi high watermark.

### 2.3. High watermark

Khi disk usage vượt high watermark, Elasticsearch cố gắng relocation shard ra khỏi node. Mục tiêu là đưa disk usage xuống dưới high watermark.

Việc di chuyển không xảy ra tức thời. Elasticsearch cần:

- Tìm node đích phù hợp trong cùng data tier.
- Kiểm tra allocation filtering, awareness và replica placement.
- Kiểm tra node đích còn disk headroom.
- Thực hiện shard recovery và truyền dữ liệu.
- Chờ shard chuyển trạng thái theo quy trình allocation.

Do đó, node có thể tạm thời vượt high watermark trong khi relocation đang diễn ra.

### 2.4. Flood-stage watermark

Flood stage là biện pháp bảo vệ cuối cùng. Khi node vượt ngưỡng, Elasticsearch đặt block index.blocks.read_only_allow_delete trên mọi index có ít nhất một shard nằm trên node đó.

Một index có thể có primary shard trên node khỏe và replica shard trên node bị flood stage. Toàn bộ index vẫn bị block ghi vì index có shard trên node vượt ngưỡng.

Block này giúp ngăn các thao tác ghi tiếp tục làm filesystem đầy. Nó không sửa nguyên nhân thiếu dung lượng. Người vận hành vẫn phải giải phóng disk hoặc tăng capacity.

### 2.5. Thời điểm kiểm tra disk

Elasticsearch định kỳ kiểm tra disk usage theo setting cluster.info.update.interval, mặc định 30 giây. Vì vậy, cảnh báo và hành vi watermark có thể xuất hiện trễ so với thời điểm filesystem vừa vượt ngưỡng.

Ingest có thể tiếp tục tăng dung lượng trong khoảng thời gian này. Hãy thiết kế headroom và cảnh báo sớm thay vì dựa vào flood stage làm cơ chế kiểm soát bình thường.

## 3. Hiểu phần trăm used và byte free

### 3.1. Watermark theo phần trăm

Giá trị phần trăm mô tả phần disk đã sử dụng:

- 85% nghĩa là đã dùng 85%, còn khoảng 15% trống trước khi xét max_headroom.
- 90% nghĩa là đã dùng 90%, còn khoảng 10% trống.
- 95% nghĩa là đã dùng 95%, còn khoảng 5% trống.

Ví dụ filesystem 1 TB:

| Used | Free gần đúng | Watermark |
|---:|---:|---|
| 80% | 200 GB | Dưới low |
| 86% | 140 GB | Vượt low |
| 91% | 90 GB | Vượt high |
| 96% | 40 GB | Vượt flood stage |

Bảng chỉ minh họa cách tính phần trăm, chưa áp dụng max_headroom. Với filesystem có kích thước lớn, max_headroom có thể làm ngưỡng thực tế khác phép tính phần trăm đơn giản.

### 3.2. Watermark theo byte

Có thể cấu hình ngưỡng bằng lượng dung lượng trống còn lại. Khi dùng byte, ý nghĩa so sánh đảo chiều so với phần trăm:

- Low 100gb: ngăn phân bổ shard khi free disk thấp hơn 100 GB.
- High 50gb: relocation shard khi free disk thấp hơn 50 GB.
- Flood stage 20gb: block index khi free disk thấp hơn 20 GB.

Với ngưỡng byte, low phải yêu cầu lượng free space lớn hơn high, và high phải lớn hơn flood stage.

Ví dụ:

~~~json
{
  "persistent": {
    "cluster.routing.allocation.disk.watermark.low": "100gb",
    "cluster.routing.allocation.disk.watermark.high": "50gb",
    "cluster.routing.allocation.disk.watermark.flood_stage": "20gb"
  }
}
~~~

Đây chỉ là ví dụ về thứ tự ngưỡng byte, không phải cấu hình mặc định hay khuyến nghị áp dụng chung.

### 3.3. Không trộn phần trăm và byte

Ba setting low, high và flood stage phải cùng dùng một loại:

- Tất cả là percentage/ratio; hoặc
- Tất cả là absolute byte values.

Không cấu hình low bằng 85%, high bằng 50gb và flood stage bằng 95%. Elasticsearch cần các giá trị có thể so sánh để xác minh thứ tự ngưỡng.

### 3.4. Ratio values

Có thể biểu diễn phần trăm dưới dạng ratio:

~~~yaml
cluster.routing.allocation.disk.watermark.low: 0.85
cluster.routing.allocation.disk.watermark.high: 0.90
cluster.routing.allocation.disk.watermark.flood_stage: 0.95
~~~

Ratio 0.85 tương đương 85%. Dùng một quy ước nhất quán trong cấu hình để người vận hành dễ đọc.

## 4. max_headroom

### 4.1. Mục đích

Với disk rất lớn, phần trăm watermark có thể yêu cầu quá nhiều free space. Ví dụ 5% của ổ 100 TB là 5 TB. max_headroom giới hạn lượng free space tối đa cần duy trì theo watermark percentage/ratio.

Ví dụ flood stage 95% với max_headroom 100 GB:

- Disk 100 GB: ngưỡng 95% tương ứng 5 GB free, nhỏ hơn giới hạn 100 GB nên trigger ở khoảng 5 GB free.
- Disk 100 TB: 95% tương ứng 5 TB free, nhưng max_headroom giới hạn yêu cầu free space ở 100 GB.

max_headroom chỉ áp dụng khi watermark dùng percentage hoặc ratio. Nó không áp dụng cho ngưỡng byte tuyệt đối.

### 4.2. Giá trị mặc định

Khi watermark tương ứng không được cấu hình tường minh, max_headroom mặc định thường là:

| Setting | Watermark mặc định | max_headroom mặc định |
|---|---:|---:|
| low | 85% | 200 GB |
| high | 90% | 150 GB |
| flood_stage | 95% | 100 GB |
| flood_stage.frozen | 95% | 20 GB |

Giá trị frozen flood stage chỉ áp dụng cho dedicated frozen nodes.

Một chi tiết dễ bỏ sót: nếu bạn đặt watermark tường minh, giá trị mặc định max_headroom tương ứng không còn tự động được áp dụng. Nếu cần giới hạn headroom, hãy cấu hình nó tường minh và tính toán theo kích thước disk thực tế.

### 4.3. Ví dụ đọc hiệu lực setting

~~~http
GET _cluster/settings?include_defaults=true&flat_settings=true&filter_path=defaults.cluster.routing.allocation.disk.watermark*,persistent.cluster.routing.allocation.disk.watermark*,transient.cluster.routing.allocation.disk.watermark*
~~~

Response cho biết giá trị ở defaults, persistent và transient. Persistent/transient override default. Khi debug, đừng chỉ đọc defaults rồi kết luận cluster đang dùng đúng các ngưỡng đó.

### 4.4. Frozen tier

Dedicated frozen nodes có setting flood stage riêng:

- cluster.routing.allocation.disk.watermark.flood_stage.frozen
- cluster.routing.allocation.disk.watermark.flood_stage.frozen.max_headroom

Frozen tier có đặc tính lưu trữ và cache khác các data tiers thông thường. Không lấy ngưỡng của hot/warm node để suy ra ngưỡng frozen. Đọc effective settings và tài liệu deployment tương ứng.

## 5. Disk allocation hoạt động cùng shard allocation

### 5.1. Low và high không hoạt động độc lập

Disk allocation decider là một phần của shard allocation. Một shard chỉ được chuyển nếu thỏa mọi allocation rules.

Các điều kiện khác có thể ngăn relocation:

- Node đích thuộc sai data tier.
- Allocation filtering loại node đích.
- Forced awareness yêu cầu giữ shard trên failure domains khác nhau.
- Primary và replica của cùng shard không được đặt cùng node.
- Node đích thiếu dung lượng.
- Shard recovery đang bị giới hạn hoặc node đang quá tải.
- Số shard trên node đạt giới hạn cấu hình.

Vì vậy, high watermark không đảm bảo mọi shard sẽ lập tức rời node. Nó yêu cầu allocator tìm phương án hợp lệ.

### 5.2. Cần node còn dưới low watermark

Nếu mọi node trong cùng data tier đều vượt low watermark, không còn node đích đủ điều kiện nhận shard mới. Elasticsearch không thể di chuyển shard ra khỏi node cao disk bằng cách đưa nó sang một node cũng đã vượt low.

Đây là lý do capacity planning phải xem tổng dung lượng của từng tier và phân bổ headroom giữa các node. Chỉ nhìn tổng free disk toàn cluster có thể che giấu tình trạng một tier đã cạn dung lượng.

### 5.3. Data tiers

Với data tiers, Elasticsearch áp dụng allocation filtering để đặt shard trong tier thích hợp. Disk allocator hoạt động độc lập trong từng tier.

Ví dụ:

- Hot tier vượt high watermark.
- Warm tier còn nhiều disk trống.
- Index có allocation preference chỉ tới hot tier.

Shard không nhất thiết được di chuyển thẳng sang warm tier nếu lifecycle/allocation rules chưa cho phép. Hãy kiểm tra tier preference, ILM phase và node roles.

### 5.4. Không cố cân bằng disk theo phần trăm bằng mọi giá

Các node có thể có disk usage khác nhau mà cluster vẫn cân bằng theo shard size, write load, số shard và allocation rules. Mục tiêu là giữ capacity và hiệu năng ổn định, không phải làm mọi node có cùng phần trăm disk used.

## 6. Flood-stage block và read_only_allow_delete

### 6.1. Block được tự động đặt

Khi flood stage bị vượt, Elasticsearch tự đặt:

~~~json
{
  "index.blocks.read_only_allow_delete": true
}
~~~

Block áp dụng cho index có shard trên node bị ảnh hưởng. Nó có thể khiến indexing, update và ingest pipeline ghi document thất bại.

Ví dụ lỗi:

~~~json
{
  "type": "cluster_block_exception",
  "reason": "index [orders-2026.11] blocked by: [TOO_MANY_REQUESTS/12/disk usage exceeded flood-stage watermark, index has read-only-allow-delete block];"
}
~~~

Ứng dụng thường nhận HTTP 429 cho lỗi này. Không xử lý nó như lỗi transient thông thường để retry liên tục; retry chỉ làm tăng áp lực khi dung lượng chưa được giải phóng.

### 6.2. Block cho phép gì?

read_only_allow_delete gần giống write block, nhưng vẫn cho phép xóa toàn bộ index để giải phóng dung lượng.

Khi block này bật:

- Search/read vẫn hoạt động.
- Indexing và update bị chặn.
- Xóa document riêng lẻ không được phép vì thao tác đó có thể làm index lớn thêm tạm thời.
- Xóa toàn bộ index được phép vì giải phóng storage mà không cần tạo thêm tombstones cho từng document.

Đừng nhầm nó với index.blocks.write, index.blocks.read_only hoặc index.blocks.read.

### 6.3. Tự động gỡ block

Khi disk usage trên node bị ảnh hưởng giảm xuống dưới high watermark, Elasticsearch tự gỡ flood-stage block.

Nếu index có shard trên nhiều node, cần kiểm tra mọi node liên quan. Một node khác vẫn vượt high watermark có thể khiến index tiếp tục bị block.

Không tự đặt hoặc xóa block này để né disk allocation decider. Trước tiên hãy giải quyết disk pressure và để Elasticsearch tự quản lý block.

### 6.4. Vì sao delete document không phải cách cứu disk ở flood stage?

Xóa document tạo thay đổi trong Lucene index và có thể làm dung lượng tăng tạm thời do tombstones/merge. Khi block read_only_allow_delete bật, thao tác delete document bị từ chối.

Nếu cần giải phóng dung lượng ngay, hãy xem xét xóa index cũ không còn cần thiết sau khi xác minh retention/snapshot, hoặc bổ sung capacity. Không gửi hàng loạt delete-by-query với hy vọng vượt qua block.

## 7. Giám sát disk usage

### 7.1. CAT allocation

API thường dùng để kiểm tra dung lượng từng node:

~~~http
GET _cat/allocation?v=true&h=node,shards,disk.percent,disk.used,disk.avail,disk.total,disk.indices
~~~

Các cột:

| Cột | Ý nghĩa |
|---|---|
| node | Tên node |
| shards | Số shard primary và replica trên node |
| disk.percent | Phần trăm disk đã dùng |
| disk.used | Tổng dung lượng OS báo đã sử dụng |
| disk.avail | Dung lượng còn trống mà Elasticsearch có thể dùng |
| disk.total | Tổng dung lượng filesystem |
| disk.indices | Dung lượng shard data trên node |

Disk allocation sử dụng available disk từ OS. Hãy chú ý disk.avail và disk.percent, không chỉ disk.indices.

### 7.2. disk.indices khác disk.used

disk.indices chỉ tính dung lượng các shard của Elasticsearch, không gồm translog, unassigned shards, OS và các file ứng dụng khác. Giá trị này cũng có thể double-count hard-linked files trong một số thao tác index.

disk.used lấy từ OS và bao gồm Elasticsearch, translog, unassigned shard data, OS và các file khác trên node. disk.avail là free disk có thể dùng cho Elasticsearch.

Vì vậy, node có thể báo disk.used cao dù tổng disk.indices thấp hơn nhiều. Hãy kiểm tra filesystem và log OS khi số liệu Elasticsearch không giải thích được phần dung lượng đã dùng.

### 7.3. CAT nodes

~~~http
GET _cat/nodes?v=true&h=name,ip,node.role,disk.used_percent,disk.avail,disk.total,cpu,heap.percent
~~~

CAT APIs phù hợp cho người vận hành đọc trong Kibana Console/terminal. Với ứng dụng cần dữ liệu có cấu trúc, dùng Nodes Info/Stats API thay vì phụ thuộc định dạng CAT.

### 7.4. Nodes Stats filesystem

~~~http
GET _nodes/stats/fs
~~~

API cung cấp thông tin filesystem theo node và data path, gồm total/free/available space. Dùng khi node có nhiều data paths hoặc cần xác định filesystem cụ thể đang cạn.

### 7.5. Theo dõi shard relocation

Cluster health:

~~~http
GET _cluster/health
~~~

Chú ý:

- relocating_shards: số shard đang chuyển.
- initializing_shards: shard đang phục hồi/khởi tạo.
- unassigned_shards: shard chưa được phân bổ.
- status: green/yellow/red.

CAT recovery:

~~~http
GET _cat/recovery?v=true&expand_wildcards=all&active_only=true&h=time,tb,bp,top,ty,st,snode,tnode,idx,sh&s=time:desc
~~~

Theo dõi bytes recovered, phần trăm tiến độ và source/target node. Recovery tạo network/disk I/O nên có thể ảnh hưởng search và indexing.

### 7.6. Kiểm tra shard trên node

~~~http
GET _cat/shards?v=true&h=index,shard,prirep,state,store,node
~~~

Dùng để xác định shard nào đang chiếm disk trên node vượt ngưỡng. Sau đó chọn shard phù hợp để giải thích allocation decision.

### 7.7. Allocation explain

~~~http
POST _cluster/allocation/explain?include_disk_info=true
Content-Type: application/json

{
  "index": "orders-2026.11",
  "shard": 0,
  "primary": false
}
~~~

API giải thích vì sao shard chưa được phân bổ hoặc vì sao shard vẫn ở node hiện tại thay vì được chuyển đi. Xem các deciders như disk_threshold, filter, awareness, same_shard và node constraints.

### 7.8. Đọc effective watermark settings

~~~http
GET _cluster/settings?include_defaults=true&flat_settings=true
~~~

Khi cần kiểm tra nhanh nhóm disk watermark:

~~~http
GET _cluster/settings?include_defaults=true&flat_settings=true&filter_path=*.cluster.routing.allocation.disk.watermark*
~~~

Kiểm tra cả defaults, persistent và transient để biết giá trị thực tế. Một persistent override có thể khiến cluster không dùng ngưỡng mặc định mà đội vận hành đang giả định.

## 8. Xử lý sự cố theo thứ tự ưu tiên

### 8.1. Bước 1: xác định node và filesystem bị ảnh hưởng

Lấy:

~~~http
GET _cat/allocation?v=true&h=node,disk.percent,disk.used,disk.avail,disk.total,disk.indices,shards
~~~

~~~http
GET _nodes/stats/fs
~~~

Xác định node nào vượt low/high/flood và data path nào có free space thấp. Nếu nhiều data paths cùng node, kiểm tra từng filesystem.

### 8.2. Bước 2: giảm tốc độ tiêu thụ dung lượng

Nếu ingest đang tăng nhanh:

- Giảm bulk concurrency ở ứng dụng.
- Tạm hoãn batch backfill hoặc reindex không khẩn cấp.
- Giảm tốc độ ingest theo backpressure.
- Tạm dừng workload tạo thêm dữ liệu nếu business cho phép.
- Kiểm tra retry loop khiến cùng payload được gửi lặp lại.

Không dừng toàn cluster theo phản xạ. Hãy kiểm soát writer đang tạo áp lực và bảo đảm các dịch vụ quan trọng còn hoạt động.

### 8.3. Bước 3: tìm nguồn sử dụng disk

Xem xét:

- Index cũ đã hết retention nhưng chưa xóa.
- Replica count cao làm nhân dung lượng.
- Shard quá lớn hoặc phân bổ lệch.
- Bulk ingest tăng đột biến.
- Translog hoặc merge backlog.
- Snapshot/restore tạm thời trên filesystem.
- Log, dump hoặc file ngoài Elasticsearch trên cùng volume.
- Index có stored fields, doc values hoặc source lớn hơn dự kiến.
- Reindex/force merge chạy đồng thời.

Dùng index stats và cat indices để xếp hạng index theo dung lượng:

~~~http
GET _cat/indices?v=true&s=store.size:desc&h=health,status,index,pri,rep,docs.count,store.size
~~~

Kết hợp với allocation API để xác định index nào đang nằm trên node bị ảnh hưởng.

### 8.4. Bước 4: giải phóng hoặc bổ sung capacity

Các phương án dài hạn:

1. **Tăng disk cho node:** mở rộng volume hoặc chuyển sang disk lớn hơn.
2. **Thêm data node cùng tier:** tạo thêm capacity để allocator có đích relocation.
3. **Xóa index không còn cần:** xác nhận retention và snapshot trước khi xóa.
4. **Điều chỉnh ILM:** rollover sớm hơn, chuyển dữ liệu sang tier rẻ hơn hoặc xóa đúng hạn.
5. **Giảm replica có chủ đích:** chỉ khi hiểu rõ mức suy giảm availability và có kế hoạch khôi phục replica.
6. **Tối ưu index footprint:** mapping, source, shard size và dữ liệu trùng lặp.

Khi thêm node, hãy bảo đảm node có role/tier phù hợp. Thêm một node không thuộc tier của index không giúp shard đó relocation.

### 8.5. Bước 5: chờ allocator di chuyển shard

Theo dõi:

~~~http
GET _cluster/health
~~~

~~~http
GET _cat/recovery?v=true&active_only=true
~~~

~~~http
GET _cat/allocation?v=true&h=node,shards,disk.percent,disk.avail,disk.total
~~~

Nếu shard không di chuyển, gọi allocation explain. Không dùng reroute thủ công trước khi biết allocation decider nào đang từ chối.

### 8.6. Bước 6: xác nhận flood-stage block được gỡ

Khi tất cả node liên quan đã xuống dưới high watermark, Elasticsearch tự gỡ read_only_allow_delete.

Kiểm tra một index cụ thể:

~~~http
GET orders-2026.11/_settings?filter_path=*.settings.index.blocks.*
~~~

Nếu block vẫn xuất hiện:

- Xác nhận disk usage trên mọi node có shard của index.
- Đọc effective high watermark và max_headroom.
- Chờ chu kỳ cập nhật disk stats.
- Kiểm tra node còn relocation hoặc data path khác đang vượt ngưỡng.
- Đọc logs và cluster state để xác định block còn do flood stage hay do operator setting khác.

Không xóa block thủ công khi disk vẫn vượt ngưỡng. Nếu block vẫn còn sau khi điều kiện đã được khôi phục, làm theo quy trình recovery được Elastic hỗ trợ cho phiên bản cluster.

### 8.7. Bước 7: khôi phục ingest từ từ

Sau khi ghi được trở lại:

- Bắt đầu bulk nhỏ.
- Tăng concurrency từng bước.
- Theo dõi disk percent/available.
- Theo dõi indexing latency và rejected requests.
- Theo dõi shard relocation/recovery.
- Đặt cảnh báo sớm hơn low watermark.
- Kiểm tra growth rate để tránh lặp lại flood stage.

Không bật lại toàn bộ backlog ngay lập tức nếu disk headroom vẫn thấp.

## 9. Những thao tác không nên dùng để chữa flood stage

### 9.1. Không vô hiệu hóa disk threshold decider

Setting:

~~~yaml
cluster.routing.allocation.disk.threshold_enabled: false
~~~

vô hiệu hóa disk-based allocation decider. Theo tài liệu Elasticsearch hiện hành, thao tác này cũng gỡ các read_only_allow_delete blocks hiện có. Điều đó không làm filesystem có thêm dung lượng; nó chỉ bỏ cơ chế bảo vệ và cho phép cluster tiếp tục ghi trên disk đang cạn.

Không dùng setting này như cách sửa nhanh lỗi flood stage.

### 9.2. Không tăng watermark để che cảnh báo

Tăng low/high/flood-stage threshold làm Elasticsearch chờ tới mức disk usage cao hơn mới hành động. Điều này có thể khiến node hết disk trước khi shard kịp relocation hoặc block được đặt.

Elastic khuyến nghị giữ mặc định trong phần lớn trường hợp. Chỉ thay đổi khi có capacity plan, benchmark và hiểu rõ lượng free space còn lại cho merge, recovery và ingest.

### 9.3. Không xóa document hàng loạt khi read_only_allow_delete đang bật

Block cho phép xóa index nhưng không cho xóa từng document. Delete-by-query không phải đường giải phóng disk trong trạng thái này.

Nếu cần giải phóng ngay, xác định index không còn cần và xóa toàn bộ index theo retention/snapshot policy, hoặc tăng dung lượng.

### 9.4. Không force merge khi disk đã gần đầy

Force merge có thể cần dung lượng tạm thời để ghi segment mới trong khi segment cũ còn tồn tại. Chạy force merge trên node gần flood stage có thể làm tình trạng thiếu disk tệ hơn.

Force merge chỉ phù hợp với index read-only và khi có đủ disk headroom theo shard size. Đây không phải công cụ chữa cháy cho disk full.

### 9.5. Không xóa file trực tiếp trong data path

Không dùng shell để xóa Lucene segment, translog hoặc file shard khỏi data directory. Điều này phá vỡ metadata và có thể làm shard không phục hồi được.

Dùng Elasticsearch APIs để quản lý index/shard và thao tác filesystem chỉ theo hướng dẫn chính thức của Elastic.

## 10. Capacity planning

### 10.1. Ước tính dữ liệu cần giữ

Tính theo từng data tier:

- Ingest bytes/ngày.
- Số ngày retention.
- Tỷ lệ tăng trưởng.
- Primary shard storage.
- Replica multiplier.
- Translog và merge overhead.
- Temporary space cho recovery/force merge.
- System indices và dữ liệu vận hành.
- Headroom trước low/high/flood watermark.

Công thức sơ bộ:

\[
Storage_{primary} \approx ingest_{daily} \times retention_{days} \times compression\_factor
\]

\[
Storage_{cluster} \approx Storage_{primary} \times (1 + replicas)
\]

Đây là mô hình ước lượng, không thay thế đo đạc trên dữ liệu thực. Compression factor cần được lấy từ index mẫu sau khi ingest và merge.

### 10.2. Tính usable capacity

Giả sử node có 2 TB disk và low watermark 85%, thì mức sử dụng cần duy trì dưới ngưỡng đó trước khi xét max_headroom. Với max_headroom mặc định, ngưỡng free-space requirement có thể được cap trên disk lớn.

Không coi toàn bộ 2 TB là dung lượng index có thể sử dụng. Cần dành chỗ cho:

- OS và log.
- Translog.
- Segment merge.
- Shard recovery.
- Snapshot/restore staging nếu dùng cùng filesystem.
- Dung lượng tăng đột biến.
- Headroom do watermark yêu cầu.

### 10.3. Replica multiplier

Một primary shard có một replica cần lưu hai bản shard trên hai node khác nhau. Replica tăng khả năng chịu lỗi và phục vụ search, nhưng cũng tiêu thụ dung lượng gần tương đương primary.

Không giảm replica chỉ để làm biểu đồ disk đẹp hơn. Trước tiên đánh giá yêu cầu availability, khả năng mất node và thời gian phục hồi.

### 10.4. Shard size và relocation

Shard quá lớn làm recovery lâu và khó di chuyển khi node vượt high watermark. Nếu một node chỉ còn 20 GB free nhưng shard nhỏ nhất cần di chuyển là 150 GB, allocator không thể tạo đủ headroom bằng cách chuyển shard đó sang node đích không đủ chỗ.

Chọn shard size theo workload, retention và recovery objective. Tránh quá nhiều shard nhỏ và tránh shard quá lớn.

### 10.5. Growth rate và time-to-flood

Không chỉ cảnh báo theo phần trăm disk. Hãy ước lượng thời gian còn lại trước khi chạm ngưỡng:

\[
TimeToThreshold \approx \frac{FreeSpace - RequiredHeadroom}{NetGrowthRate}
\]

Trong đó:

- FreeSpace: dung lượng hiện có.
- RequiredHeadroom: dung lượng cần giữ theo watermark/headroom.
- NetGrowthRate: tốc độ tăng disk ròng sau khi tính delete/merge/relocation.

Ví dụ node còn 300 GB free, cần giữ tối thiểu 100 GB headroom và tăng ròng 20 GB/giờ. Thời gian tới ngưỡng ước lượng là 10 giờ. Đây là dự báo tuyến tính; ingest burst và merge có thể làm kết quả thay đổi nhanh.

### 10.6. Autoscaling và data lifecycle

Các cách phòng ngừa:

- Bật autoscaling nếu deployment hỗ trợ.
- Tăng disk trước khi workload đạt ngưỡng.
- Thêm node đúng data tier.
- Rollover index theo tuổi/kích thước.
- Dùng ILM chuyển dữ liệu khỏi hot tier.
- Xóa dữ liệu hết retention.
- Dùng searchable snapshots hoặc snapshot repository khi phù hợp.
- Giữ shard size và replica phù hợp.
- Kiểm tra forecast ingest và storage định kỳ.

## 11. Data tiers, ILM và retention

### 11.1. Hot tier

Hot tier nhận write và thường có tốc độ tăng disk cao. Theo dõi ingest rate, rollover, primary shard size và replica count. Nếu hot tier vượt high watermark, warm/cold capacity không tự động nhận shard nếu index lifecycle chưa chuyển tier.

### 11.2. Warm/cold tiers

Index ít thay đổi có thể chuyển sang warm/cold tier theo ILM. Việc này giảm áp lực lên hot tier, nhưng cần đảm bảo tier đích còn dung lượng và đáp ứng search latency.

### 11.3. ILM delete phase

Retention policy phải xóa index cũ đúng hạn. Một cluster có retention dài hơn business requirement sẽ tích lũy dữ liệu không cần thiết và chạm watermark dù ingest rate ổn định.

Kiểm tra ILM explain và policy để xác định index đang ở phase nào. Không xóa index thủ công nếu còn phụ thuộc snapshot, compliance hoặc alias.

### 11.4. Snapshot và xóa index

Nếu cần giữ dữ liệu nhưng giải phóng disk của cluster, có thể snapshot index ra repository phù hợp rồi xóa index local theo retention/restore plan.

Snapshot repository phải có capacity và retention riêng. Xóa index sau snapshot chỉ nên thực hiện khi snapshot thành công và restore đã được kiểm chứng theo chính sách.

## 12. Cấu hình watermark và quản trị settings

### 12.1. Đọc trước khi sửa

~~~http
GET _cluster/settings?include_defaults=true&flat_settings=true&filter_path=*.cluster.routing.allocation.disk.*
~~~

Đọc:

- disk.threshold_enabled.
- watermark.low/high/flood_stage.
- max_headroom tương ứng.
- cluster.info.update.interval.

### 12.2. Watermark settings là dynamic

Các setting watermark chính là dynamic cluster settings và có thể cập nhật bằng Cluster Update Settings API. Ví dụ minh họa đặt các giá trị percentage:

~~~http
PUT _cluster/settings
Content-Type: application/json

{
  "persistent": {
    "cluster.routing.allocation.disk.watermark.low": "85%",
    "cluster.routing.allocation.disk.watermark.low.max_headroom": "200GB",
    "cluster.routing.allocation.disk.watermark.high": "90%",
    "cluster.routing.allocation.disk.watermark.high.max_headroom": "150GB",
    "cluster.routing.allocation.disk.watermark.flood_stage": "95%",
    "cluster.routing.allocation.disk.watermark.flood_stage.max_headroom": "100GB"
  }
}
~~~

Đây là ví dụ cấu hình tường minh tương ứng các mặc định phổ biến, không phải yêu cầu phải ghi đè defaults. Khi đặt watermark tường minh, hãy đặt max_headroom tường minh nếu muốn giữ mức headroom tương ứng.

### 12.3. Trở về defaults

Nếu cluster có persistent override không còn cần thiết, có thể reset từng setting về default bằng cách đặt null:

~~~http
PUT _cluster/settings
Content-Type: application/json

{
  "persistent": {
    "cluster.routing.allocation.disk.watermark.low": null,
    "cluster.routing.allocation.disk.watermark.low.max_headroom": null,
    "cluster.routing.allocation.disk.watermark.high": null,
    "cluster.routing.allocation.disk.watermark.high.max_headroom": null,
    "cluster.routing.allocation.disk.watermark.flood_stage": null,
    "cluster.routing.allocation.disk.watermark.flood_stage.max_headroom": null
  }
}
~~~

Nếu đã tùy chỉnh frozen flood-stage settings, reset chúng riêng theo cấu hình thực tế. Sau khi reset, đọc lại settings với include_defaults để xác nhận.

### 12.4. Tránh transient override khó truy vết

Transient settings chỉ tồn tại trong cluster state hiện tại và có thể biến mất sau restart. Persistent settings tồn tại qua restart cho tới khi bị thay đổi.

Đối với cấu hình capacity dài hạn, quản lý qua persistent settings và version control/change management. Tránh để transient override tồn tại mà không có owner hoặc thời hạn.

## 13. REST lab: đọc và diễn giải disk watermark

Lab chỉ đọc cluster stats và tạo một index nhỏ tùy chọn. Không cố tình làm đầy disk hoặc thay đổi watermark thật để tạo flood-stage event.

### 13.1. Chuẩn bị

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_disk_watermark_006"
~~~

Các giá trị là placeholder. Không commit API key hoặc đưa secret vào URL/log. Dùng cluster lab được phép truy cập.

### 13.2. Đọc effective watermark settings

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_cluster/settings?include_defaults=true&flat_settings=true&filter_path=defaults.cluster.routing.allocation.disk.watermark*,persistent.cluster.routing.allocation.disk.watermark*,transient.cluster.routing.allocation.disk.watermark*" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Ghi lại low/high/flood stage và max_headroom. Nếu persistent hoặc transient có giá trị, chúng có thể override defaults.

### 13.3. Đọc dung lượng theo node

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_cat/allocation?v=true&h=node,shards,disk.percent,disk.used,disk.avail,disk.total,disk.indices" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Sắp xếp node theo disk.avail để tìm node còn ít dung lượng. Đối chiếu disk.used và disk.indices để phát hiện dung lượng ngoài shard data.

### 13.4. Đọc filesystem theo data path

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_nodes/stats/fs?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Nếu node có nhiều data paths, xác định filesystem nào đang gần ngưỡng. Không gộp free space của các volume nếu Elasticsearch đang kiểm tra chúng riêng.

### 13.5. Kiểm tra relocation

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_cluster/health?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_cat/recovery?v=true&active_only=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Ghi lại relocating_shards, initializing_shards và recovery progress. Nếu không có relocation dù node vượt high watermark, chuyển sang allocation explain.

### 13.6. Giải thích một shard cụ thể

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_cluster/allocation/explain?include_disk_info=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "index": "orders-2026.11",
    "shard": 0,
    "primary": false
  }'
~~~

Thay index/shard bằng giá trị thật từ _cat/shards. Đọc decisions và node-level disk information. API có thể cần cluster privileges phù hợp.

### 13.7. Tạo index lab nhỏ (tùy chọn)

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 0
    },
    "mappings": {
      "properties": {
        "event_id": { "type": "keyword" },
        "message": { "type": "text" },
        "created_at": { "type": "date" }
      }
    }
  }'
~~~

Replica bằng 0 chỉ để lab một node. Production cần replica theo yêu cầu availability.

### 13.8. Ghi và kiểm tra index lab

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_doc?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "event_id": "evt-001",
    "message": "disk watermark lab event",
    "created_at": "2026-11-29T10:00:00Z"
  }'
~~~

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_cat/indices/$INDEX?v=true&h=health,status,index,pri,rep,docs.count,store.size" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Lab này xác nhận quyền truy cập, mapping và cách đọc dung lượng. Nó không tạo flood-stage event và không thay đổi cluster watermark.

### 13.9. Xem index blocks

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_settings?filter_path=*.settings.index.blocks.*" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Nếu index không có block, response có thể không chứa các trường blocks. Không tự đặt read_only_allow_delete để mô phỏng flood stage trên cluster dùng chung.

### 13.10. Dọn index lab

Chỉ xóa index do bạn tạo và không còn cần:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Lệnh xóa toàn bộ index lab. Không chạy trên index nghiệp vụ hoặc index dùng chung.

## 14. Tích hợp Java và Spring Data Elasticsearch

### 14.1. Ứng dụng cần phân loại lỗi flood stage

Khi Elasticsearch từ chối ghi do flood-stage block, response có thể là HTTP 429 với cluster_block_exception. Ứng dụng nên phân biệt lỗi này với 429 do thread pool rejection hoặc rate limiting ở tầng khác.

Các bước xử lý ở service:

1. Ghi nhận index, operation, HTTP status và Elasticsearch error type.
2. Phân loại cluster_block_exception với reason chứa flood-stage/read-only-allow-delete.
3. Dừng retry liên tục cho cùng request.
4. Đưa event vào retry queue có backoff hoặc dead-letter flow theo yêu cầu nghiệp vụ.
5. Phát cảnh báo cho đội vận hành kèm index và thời điểm.
6. Chỉ retry sau khi cluster đã khôi phục khả năng ghi.

Không tự động đổi index settings hoặc xóa index block từ service nghiệp vụ.

### 14.2. Java API Client

Ví dụ minh họa bắt lỗi từ Java API Client:

~~~java
try {
    client.index(request);
} catch (ElasticsearchException ex) {
    String errorType = ex.response().error().type();
    String reason = ex.response().error().reason();

    if ("cluster_block_exception".equals(errorType)
            && reason != null
            && reason.contains("read-only-allow-delete")) {
        // Dừng retry nóng; phát cảnh báo và chuyển vào retry flow có kiểm soát.
        throw new StorageCapacityBlockedException(reason, ex);
    }

    throw ex;
}
~~~

Đây là mã minh họa. Cấu trúc exception/response có thể khác theo version client; hãy kiểm tra API đang dùng và bảo toàn nguyên nhân gốc.

### 14.3. Spring Data Elasticsearch

Với Spring Data Elasticsearch:

- Repository/ElasticsearchOperations có thể ném exception được wrap từ Elasticsearch Java API Client.
- Kiểm tra root cause và structured error type, không chỉ so khớp chuỗi message.
- Tách retry policy cho lỗi transient và lỗi capacity/flood-stage.
- Không retry đồng bộ liên tục trong request thread.
- Theo dõi bulk item errors riêng vì một bulk request có thể có item thành công và item lỗi.

### 14.4. Backpressure và retry queue

Khi flood-stage block xảy ra, producer nên áp dụng backpressure:

- Giảm tốc độ nhận event nếu có thể.
- Tạm dừng consumer hoặc giảm concurrency.
- Lưu payload vào durable queue.
- Áp dụng exponential backoff với jitter.
- Giới hạn thời gian retry và cảnh báo khi backlog tăng.
- Phát lại theo batch nhỏ sau khi cluster hồi phục.

Không gửi lại toàn bộ backlog ngay khi block vừa được gỡ. Disk có thể vẫn còn ít headroom và tiếp tục chạm high/flood stage.

### 14.5. Phân quyền

Service nghiệp vụ chỉ nên có quyền ghi vào index cần thiết. Quyền quản trị cluster settings, allocation và index deletion thuộc về operational role riêng.

Tách quyền giúp tránh ứng dụng tự ý:

- Tăng watermark.
- Tắt disk threshold.
- Gỡ block.
- Xóa index.
- Thay đổi replica count.

## 15. Dashboard và cảnh báo

### 15.1. Chỉ số cần theo dõi

| Nhóm | Chỉ số | Mục đích |
|---|---|---|
| Disk | disk.percent | Cảnh báo phần trăm sử dụng |
| Disk | disk.avail | Headroom thực tế |
| Disk | disk.total | Capacity node |
| Shard | shards per node | Nhận diện phân bổ lệch |
| Allocation | relocating_shards | Theo dõi shard movement |
| Recovery | bytes recovered / percent | Theo dõi tiến độ recovery |
| Index | store size by index | Xác định index tăng nhanh |
| Cluster | unassigned_shards | Phát hiện allocation problem |
| Application | 429 cluster_block_exception | Phát hiện flood-stage write block |
| Ingest | indexing rate | Ước lượng tốc độ tăng disk |

### 15.2. Cảnh báo nhiều tầng

Không chờ flood stage mới gửi cảnh báo:

- Warning trước low watermark để xem growth rate.
- Critical khi node vượt low hoặc time-to-high thấp.
- Page/on-call khi node vượt high và relocation không tiến triển.
- Emergency khi flood stage hoặc write block xuất hiện.

Ngưỡng cảnh báo nội bộ có thể đặt sớm hơn Elasticsearch watermark, ví dụ 70%, 80%, 85%, tùy workload và growth rate. Đây là alert thresholds do tổ chức lựa chọn, không phải các watermark mặc định của Elasticsearch.

### 15.3. Theo dõi xu hướng

Một snapshot disk percent không cho biết node sẽ đầy sau bao lâu. Lưu time series để tính:

- Tốc độ tăng disk theo giờ/ngày.
- Tốc độ ingest.
- Tốc độ shard relocation.
- Thời gian trung bình recovery.
- Thời gian còn lại tới low/high/flood.
- Tỷ lệ replica và retention.

Cảnh báo dựa trên time-to-flood giúp đội vận hành có thời gian tăng capacity trước khi write bị block.

### 15.4. Stack Monitoring và AutoOps

Có thể dùng Stack Monitoring, metrics pipeline hoặc AutoOps tùy loại deployment. Với self-managed cluster, bật monitoring metrics/logs để theo dõi disk và allocation. Với Elastic Cloud, dùng dashboard/alert tích hợp nếu có.

Đảm bảo cảnh báo vẫn hoạt động khi Kibana hoặc system indices bị ảnh hưởng bởi flood-stage block. Với sự cố nghiêm trọng, cần có alert path bên ngoài cluster.

## 16. Các tình huống thực tế

### 16.1. Một hot node vượt high watermark

Tình huống:

- Hot node A dùng 92%.
- Hot node B dùng 65%.
- Cả hai thuộc cùng tier và có thể nhận shard.
- Allocation rules không cấm relocation.

Hướng xử lý:

1. Kiểm tra shard trên node A.
2. Theo dõi relocating_shards và recovery.
3. Đọc allocation explain nếu shard không di chuyển.
4. Đánh giá recovery throughput và disk headroom của node B.
5. Theo dõi node A xuống dưới high watermark.

Không cần đổi watermark nếu allocator có thể tự di chuyển shard.

### 16.2. Tất cả hot nodes vượt low watermark

Tình huống:

- Hot A dùng 88%.
- Hot B dùng 87%.
- Hot C dùng 89%.
- Warm tier còn trống nhưng index đang yêu cầu hot tier.

Không node hot nào đủ điều kiện nhận shard mới theo low watermark. Allocator không thể giảm disk usage bằng relocation trong tier này.

Hướng xử lý:

- Tăng disk cho hot tier hoặc thêm hot node.
- Điều chỉnh ILM để dữ liệu cũ chuyển tier đúng thời điểm.
- Xóa index hết retention.
- Giảm ingest/backfill tạm thời.
- Kiểm tra allocation filtering có đang quá chặt không.

### 16.3. Flood stage trên node chứa replica

Tình huống:

- Primary shard nằm trên node A.
- Replica shard nằm trên node B.
- Node B vượt flood stage.

Index bị block ghi dù primary vẫn nằm trên node A khỏe mạnh, vì index có một shard trên node B. Hãy giải phóng disk hoặc di chuyển shard để node B xuống dưới high watermark; sau đó block được tự động gỡ.

### 16.4. Disk OS đầy nhưng disk.indices nhỏ

Tình huống:

- disk.indices báo 300 GB.
- disk.used báo 900 GB trên volume 1 TB.
- Chỉ số disk.percent là 90%.

Nguyên nhân có thể là log, translog, snapshot staging, file ngoài Elasticsearch hoặc dữ liệu khác cùng filesystem. Hãy kiểm tra filesystem/OS và data paths. Không kết luận Elasticsearch shard data là nguồn duy nhất.

### 16.5. Thêm node nhưng shard không di chuyển

Nguyên nhân có thể:

- Node mới thuộc tier khác.
- Allocation filter không cho index tới node mới.
- Awareness yêu cầu failure domain khác.
- Node mới chưa có đủ disk.
- Replica/primary placement không hợp lệ.
- Recovery đang bị giới hạn.
- Index đang có routing/allocation settings riêng.

Dùng allocation explain và kiểm tra node roles/tier trước khi tăng recovery concurrency.

### 16.6. Flood stage lặp lại sau khi block được gỡ

Nguyên nhân thường gặp:

- Ingest tiếp tục nhanh hơn capacity.
- Backlog được phát lại quá nhanh.
- ILM retention không xóa/chuyển dữ liệu.
- Replica count quá cao.
- Shard placement lệch.
- Disk volume quá nhỏ.
- Alerting chỉ cảnh báo ở flood stage.

Cần giải quyết growth rate và capacity, không chỉ gỡ block.

## 17. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không allocate replica | Node vượt low watermark | Kiểm tra disk.avail và capacity tier |
| Primary của index mới vẫn được allocate | Low watermark có ngoại lệ với primary mới | Kiểm tra replica allocation và high watermark |
| Shard không rời node vượt high | Không có node đích đủ điều kiện hoặc allocation rules chặn | Dùng allocation explain |
| Node vẫn vượt high trong lúc recovery | Relocation chưa hoàn tất | Theo dõi CAT recovery và free space |
| Index bị read-only | Flood-stage watermark đã bị vượt trên node chứa shard | Giải phóng/tăng disk và chờ tự gỡ block |
| Delete document bị từ chối | read_only_allow_delete không cho xóa document | Xóa index không cần hoặc tăng capacity |
| Xóa index không giải phóng disk ngay như dự kiến | Filesystem còn shard copies/segment refs khác hoặc OS chưa cập nhật | Kiểm tra disk stats, node và các index khác |
| disk.indices thấp nhưng disk.used cao | OS/translog/log/file khác chiếm dung lượng | Kiểm tra filesystem và data paths |
| max_headroom không như dự kiến | Watermark đã override nên default headroom không còn áp dụng | Cấu hình max_headroom tường minh |
| Cấu hình watermark bị từ chối | Trộn percentage với byte hoặc sai thứ tự | Dùng cùng loại đơn vị và kiểm tra thứ tự |
| Thêm node không giúp relocation | Node sai tier hoặc bị allocation filter | Kiểm tra roles, tier và allocation explain |
| Block không tự gỡ | Một node liên quan vẫn trên high hoặc effective settings khác dự kiến | Kiểm tra mọi node có shard của index |
| Retry liên tục nhận HTTP 429 | Ứng dụng retry flood-stage block không kiểm soát | Dừng retry nóng, backpressure và queue |
| Force merge làm disk đầy hơn | Merge cần temporary space | Không force merge khi thiếu headroom |
| Tắt disk threshold làm cluster rủi ro hơn | Bỏ cơ chế bảo vệ nhưng không tăng disk | Khôi phục protection và bổ sung capacity |

### 17.1. Quy trình chẩn đoán ngắn

1. Đọc effective watermark và max_headroom.
2. Xác định node/filesystem vượt ngưỡng.
3. Xem disk.avail, disk.used và disk.indices.
4. Xác định shard/index trên node.
5. Kiểm tra relocating/recovery.
6. Dùng allocation explain khi shard không di chuyển.
7. Giảm ingest/backfill nếu disk tăng nhanh.
8. Xóa index hết retention hoặc tăng capacity.
9. Chờ disk xuống dưới high watermark.
10. Xác nhận block tự gỡ.
11. Khôi phục ingest theo batch nhỏ.
12. Điều chỉnh alert/capacity để ngăn tái diễn.

## 18. Checklist quản lý disk watermark

- [ ] Đã đọc effective low/high/flood-stage settings.
- [ ] Đã hiểu watermark percentage đo disk used.
- [ ] Đã hiểu byte thresholds đo disk free.
- [ ] Không trộn percentage và byte values.
- [ ] Đã kiểm tra max_headroom khi dùng percentage/ratio.
- [ ] Đã kiểm tra frozen flood-stage setting nếu có frozen tier.
- [ ] Có node còn dưới low watermark trong mỗi tier cần nhận shard.
- [ ] Đã kiểm tra disk.avail và disk.used theo node.
- [ ] Đã phân biệt disk.indices với disk.used.
- [ ] Đã kiểm tra nhiều filesystem/data paths nếu node có nhiều volume.
- [ ] Có cảnh báo trước low/high/flood stage.
- [ ] Có time-to-flood dựa trên growth rate.
- [ ] Theo dõi relocating_shards và recovery progress.
- [ ] Dùng allocation explain khi shard không di chuyển.
- [ ] ILM/retention được cấu hình và giám sát.
- [ ] Replica count phù hợp yêu cầu availability.
- [ ] Có capacity plan cho ingest burst, merge và recovery.
- [ ] Ứng dụng có backpressure và retry policy.
- [ ] Không retry nóng khi gặp flood-stage block.
- [ ] Không xóa document hàng loạt khi read_only_allow_delete đang bật.
- [ ] Không vô hiệu hóa disk threshold decider để bỏ block.
- [ ] Không tăng watermark khi chưa có capacity calculation.
- [ ] Không force merge khi disk gần đầy.
- [ ] Không xóa file trực tiếp trong Elasticsearch data path.
- [ ] Chờ Elasticsearch tự gỡ block sau khi xuống dưới high watermark.
- [ ] Đã xác nhận write path bằng batch nhỏ trước khi mở ingest toàn tốc độ.

## 19. Bài tập tự kiểm tra

1. Disk watermark giải quyết vấn đề vận hành nào?
2. Low watermark ngăn hành động gì?
3. Vì sao primary shard của index mới có thể được allocate khi node vượt low?
4. High watermark kích hoạt hành động nào?
5. Flood stage khác high watermark ở điểm nào?
6. Vì sao một index có thể bị block dù chỉ replica shard nằm trên node flood stage?
7. read_only_allow_delete cho phép thao tác nào?
8. Vì sao delete document bị từ chối khi block này bật?
9. Khi nào Elasticsearch tự gỡ block?
10. Percentage watermark và byte watermark đo đại lượng nào?
11. Vì sao không thể trộn percentage và byte values?
12. max_headroom giới hạn điều gì?
13. Vì sao max_headroom default không còn được dùng khi watermark tương ứng được override?
14. Tại sao mọi node trong một tier vượt low có thể khiến relocation không thể tiến triển?
15. Allocation filtering và forced awareness có thể ngăn di chuyển shard ra sao?
16. disk.indices khác disk.used như thế nào?
17. Khi nào cần dùng Nodes Stats FS API?
18. Dùng allocation explain để chẩn đoán shard relocation thế nào?
19. Vì sao thêm data node sai tier không giải quyết disk pressure?
20. Thiết kế quy trình xử lý flood-stage block mà không retry nóng.
21. Tính time-to-flood từ free space và net growth rate.
22. Thiết kế alert tiers trước low/high/flood.
23. Vì sao force merge có thể làm disk pressure nặng hơn?
24. Xây dựng capacity plan có tính replica, retention, merge và recovery.
25. Khi nào có thể xóa index để giải phóng disk và cần xác minh gì trước đó?

## 20. Tài liệu tham khảo chính thức

- [Elasticsearch — Cluster-level shard allocation and routing settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cluster-level-shard-allocation-routing-settings): disk-based allocation, low/high/flood-stage, max_headroom, byte thresholds và allocation rules.
- [Elasticsearch — Watermark errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/fix-watermark-errors): hành vi mặc định, flood-stage block, monitoring, relocation và remediation.
- [Elasticsearch — Index blocks](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-block): read_only_allow_delete, read-only/write blocks và thao tác được phép.
- [Elasticsearch — CAT allocation API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-allocation): disk.percent, disk.used, disk.avail, disk.total và disk.indices.
- [Elasticsearch — Nodes Stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats): filesystem stats theo node/data path.
- [Elasticsearch — Cluster allocation explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-allocation-explain): giải thích shard allocation decisions.
- [Elasticsearch — CAT recovery API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-recovery): theo dõi shard recovery và relocation.
- [Elasticsearch — Increase capacity of data nodes](https://www.elastic.co/docs/troubleshoot/elasticsearch/increase-capacity-data-node): ước tính và bổ sung dung lượng data tier.
- [Elasticsearch — Tune for disk usage](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/disk-usage): tối ưu dung lượng index và storage footprint.

**Ghi nhớ:** low ngăn nhận thêm shard, high kích hoạt relocation, flood stage đặt read_only_allow_delete để chặn ghi. Với percentage watermark, max_headroom giới hạn free-space requirement; với byte watermark, giá trị thể hiện lượng disk trống. Hãy kiểm tra disk.avail, node/tier placement và allocation decisions, giải phóng hoặc bổ sung capacity, rồi để Elasticsearch tự gỡ block khi xuống dưới high watermark.

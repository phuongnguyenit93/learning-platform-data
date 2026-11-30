# Indexing buffer, merge pressure và tốc độ thiết bị lưu trữ

Tốc độ ghi của Elasticsearch phụ thuộc vào cả CPU, heap, số shard, cách gửi request và khả năng đọc ghi của thiết bị lưu trữ. Khi document được index, Elasticsearch phải giữ dữ liệu tạm trong bộ nhớ, tạo Lucene segment, ghi translog và hợp nhất các segment nhỏ thành segment lớn hơn. Nếu ingest nhanh hơn khả năng ghi và merge của ổ đĩa trong thời gian dài, hàng đợi merge sẽ tăng, indexing bị throttling và độ trễ ghi có thể tăng mạnh.

Ba yếu tố cần hiểu cùng nhau là **indexing buffer**, **merge pressure** và **hiệu năng storage**. Tăng buffer có thể giảm số lần flush segment nhỏ, nhưng không giải quyết được ổ đĩa chậm. Thêm IOPS cũng không tự sửa được workload tạo quá nhiều segment hoặc quá nhiều shard. Cách tối ưu hiệu quả bắt đầu bằng việc đo đúng tầng đang nghẽn, sau đó điều chỉnh batch, refresh, replica, heap và storage theo đặc điểm dữ liệu.

## 1. Luồng ghi từ document đến Lucene segment

Khi một request index/update/delete đến Elasticsearch, thao tác được định tuyến đến primary shard. Primary xử lý operation, ghi vào translog và phối hợp với replica theo cấu hình. Với thao tác index, nội dung document được phân tích theo mapping và analyzer, sau đó được Lucene quản lý trong bộ đệm index của shard. Khi refresh hoặc khi buffer cần được flush, Lucene tạo segment mới. Segment là cấu trúc dữ liệu bất biến phục vụ tìm kiếm; các segment nhỏ sau đó được merge thành segment lớn hơn.

```mermaid
flowchart TD
    A[Bulk hoặc Index request] --> B[Primary shard]
    B --> C[Translog và xử lý document]
    C --> D[Indexing buffer trong Lucene]
    D --> E[Refresh / flush buffer]
    E --> F[Segment mới có thể tìm kiếm]
    F --> G[Background merge]
    G --> H[Segment lớn hơn, ít segment hơn]
    B --> R[Replica shard nhận operation]
    R --> RT[Replica translog và indexing buffer]
    RT --> RS[Replica segment và merge]
```

Các cơ chế trong luồng này có mục tiêu khác nhau:

| Thành phần | Vai trò | Ảnh hưởng khi quá tải |
|---|---|---|
| Indexing buffer | Giữ dữ liệu đang được index trong bộ nhớ trước khi tạo segment | Buffer nhỏ hoặc bị chia cho quá nhiều shard có thể tạo nhiều segment nhỏ |
| Translog | Ghi lại operation để hỗ trợ durability và recovery | Storage latency cao có thể làm tăng thời gian ghi và sync |
| Refresh | Mở searcher mới để document mới có thể tìm kiếm | Refresh quá thường xuyên làm tăng số segment và merge work |
| Merge | Hợp nhất segment nhỏ thành segment lớn hơn | Merge backlog tiêu thụ CPU và disk I/O, có thể làm chậm indexing/search |
| Filesystem cache | Cache dữ liệu segment để đọc nhanh | Thiếu RAM cho cache có thể làm tăng disk read và query latency |

Refresh không giống flush. Refresh làm dữ liệu mới có thể tìm kiếm bằng cách tạo/mở segment và searcher mới; flush tạo Lucene commit và xử lý vòng đời translog. Translog cũng không phải indexing buffer: nó lưu operation phục vụ phục hồi, còn indexing buffer là bộ nhớ làm việc của Lucene để xây dựng segment.

## 2. Indexing buffer hoạt động như thế nào?

Indexing buffer là vùng bộ nhớ dùng cho quá trình xây dựng index của Lucene. Elasticsearch quản lý buffer ở cấp node và chia sẻ cho các shard đang index trên node đó. Theo cấu hình mặc định phổ biến, `indices.memory.index_buffer_size` là 10% heap. Giá trị này là ngân sách tổng cho indexing buffer của node, không phải 10% heap cho từng shard.

Ví dụ node có heap 16 GB thì 10% tương ứng khoảng 1,6 GB dành cho indexing buffer. Nếu node có nhiều shard cùng nhận ghi, các shard chia sẻ ngân sách này. Khi số shard đang index tăng, mỗi shard có thể nhận ít phần buffer hơn và tạo segment thường xuyên hơn.

Có thể xem các node và số shard đang được phân bổ:

```http
GET _cat/nodes?v&h=name,heap.percent,ram.percent,cpu,disk.used_percent
GET _cat/shards?v&h=index,shard,prirep,state,node
```

Kiểm tra cấu hình node trong `elasticsearch.yml`:

```yaml
indices.memory.index_buffer_size: 10%
```

Setting này có thể được tăng hoặc giảm theo nhu cầu, nhưng không nên coi tăng buffer là bước tối ưu mặc định. Heap còn phải phục vụ metadata, query coordination, aggregation, indexing structures và các hoạt động JVM khác. Nếu dành quá nhiều heap cho buffer, garbage collection có thể tăng và làm search hoặc cluster coordination kém ổn định.

### Dấu hiệu buffer không phù hợp

- Ingest tạo rất nhiều segment nhỏ dù bulk size và refresh interval hợp lý.
- Node có nhiều shard đang ghi đồng thời, khiến indexing buffer bị chia nhỏ.
- Indexing throughput thấp trong khi CPU và storage chưa được sử dụng hết, đồng thời số segment tăng nhanh.
- Heap còn dư đáng kể và thống kê cho thấy indexing buffer là giới hạn thực tế.

Không thể kết luận buffer thiếu chỉ từ heap usage hoặc số segment. Segment count còn phụ thuộc refresh interval, bulk pattern, số shard, merge policy và tốc độ ingest. Hãy đọc các chỉ số merge, refresh, indexing và filesystem trước khi điều chỉnh.

## 3. Segment và merge pressure

Mỗi lần refresh có thể tạo thêm segment cho các document mới. Nếu refresh diễn ra thường xuyên và ingest liên tục, index có thể tích lũy nhiều segment nhỏ. Elasticsearch chạy background merge để hợp nhất các segment theo merge policy của Lucene.

Merge cần đọc các segment đầu vào, ghi segment đầu ra mới và sau đó giải phóng segment cũ khi không còn searcher sử dụng. Quá trình này tiêu thụ disk I/O, CPU và dung lượng tạm thời. Khi ingest tạo segment nhanh hơn tốc độ merge xử lý, merge backlog tăng. Đây là một dạng merge pressure.

Merge pressure có thể biểu hiện qua:

- `current` hoặc `current_size_in_bytes` trong merge stats duy trì ở mức cao.
- `total_throttled_time_in_millis` tăng nhanh, cho thấy indexing bị merge throttling.
- Disk utilization, I/O wait hoặc latency tăng trong khi indexing throughput giảm.
- Số segment cao kéo dài, search tốn thêm công mở và xử lý nhiều segment.
- Node có thể gặp write rejection hoặc request latency tăng khi các tài nguyên bị cạnh tranh.

Merge throttling là cơ chế bảo vệ để merge không chiếm toàn bộ I/O và làm hệ thống mất ổn định. Elasticsearch điều chỉnh tốc độ merge tự động theo tải; không nên tắt hoặc tăng giới hạn merge một cách tùy tiện. Nếu merge đang bị throttling, cần xác định nguyên nhân gốc như refresh quá thường xuyên, shard quá nhiều, ingest vượt khả năng storage hoặc phần cứng không đủ IOPS/throughput.

### Xem merge và segment stats

```http
GET _nodes/stats/indices/merges
GET _nodes/stats/fs
GET _nodes/stats/thread_pool
GET orders-logs-*/_stats/merges,segments,refresh,indexing,flush,translog,store
GET _cat/segments/orders-logs-000001?v
```

Các trường đáng chú ý trong merge stats:

| Trường | Ý nghĩa |
|---|---|
| `current` | Số merge đang chạy |
| `current_docs` | Số document đang tham gia các merge hiện tại |
| `current_size_in_bytes` | Tổng kích thước segment đang được merge |
| `total` | Tổng số merge đã thực hiện kể từ khi node/index khởi động hoặc stats được khởi tạo |
| `total_time_in_millis` | Tổng thời gian merge đã tiêu tốn |
| `total_throttled_time_in_millis` | Thời gian indexing bị throttling do merge |
| `total_auto_throttle_in_bytes` | Tổng số byte được ghi nhận trong thống kê auto-throttle của merge scheduler |

Các bộ đếm là số tích lũy. Khi đánh giá, lấy hai mẫu ở các thời điểm khác nhau và so sánh delta trong một khoảng thời gian; một giá trị tổng lớn không tự nó chứng minh đang có sự cố hiện tại.

## 4. Tốc độ thiết bị lưu trữ ảnh hưởng đến indexing ra sao?

Elasticsearch sử dụng storage cho nhiều hoạt động cùng lúc:

- Ghi segment mới khi refresh hoặc buffer được flush.
- Đọc và ghi segment trong quá trình merge.
- Ghi translog và đồng bộ dữ liệu theo durability setting.
- Recovery shard, relocation và snapshot.
- Đọc segment khi search, đặc biệt khi dữ liệu không nằm trong filesystem cache.

Vì vậy, cần đánh giá cả **throughput**, **IOPS** và **latency**. Throughput là lượng dữ liệu có thể đọc/ghi mỗi giây; IOPS là số thao tác I/O mỗi giây; latency là thời gian hoàn thành một thao tác. Một volume có throughput lớn nhưng latency cao vẫn có thể làm request ghi chậm. Một ổ đĩa có IOPS tốt ở kích thước block nhỏ nhưng không đủ throughput khi merge các segment lớn cũng có thể trở thành bottleneck.

SSD/NVMe local hoặc volume cloud được provisioned IOPS/throughput phù hợp thường phù hợp với workload indexing nặng hơn ổ đĩa chậm. Tuy nhiên, kết quả còn phụ thuộc controller, filesystem, giới hạn của instance/volume, queue depth và cấu hình RAID/cloud storage. Hãy benchmark bằng workload đại diện thay vì chỉ dựa vào thông số quảng cáo.

### Disk headroom và watermark

Merge tạo segment mới trước khi segment cũ được giải phóng hoàn toàn. Recovery và relocation cũng cần dung lượng tạm. Vì vậy, disk không chỉ cần đủ chỗ cho dữ liệu cuối cùng mà còn cần headroom để xử lý merge, recovery và tăng trưởng.

Kiểm tra dung lượng:

```http
GET _cat/allocation?v
GET _nodes/stats/fs?filter_path=nodes.*.name,nodes.*.fs.data
GET _cluster/settings?include_defaults=true&flat_settings=true
```

Khi node tiến gần disk watermark, Elasticsearch có thể hạn chế hoặc từ chối allocation để tránh hết đĩa. Nếu volume thường xuyên gần đầy, merge và recovery có thể khó hoàn tất. Không nên chỉ tăng watermark để che thiếu dung lượng; cần giải phóng dữ liệu hết hạn, tăng volume, phân phối shard hoặc điều chỉnh retention.

## 5. Đo storage từ hệ điều hành

Node stats cho biết góc nhìn của Elasticsearch, còn công cụ hệ điều hành giúp xác định độ trễ và mức bận của thiết bị. Trên Linux, `iostat` có thể được dùng để theo dõi:

```bash
iostat -xz 1
```

Một số cột hữu ích:

- `r/s`, `w/s`: số thao tác đọc/ghi mỗi giây.
- `rkB/s`, `wkB/s`: throughput đọc/ghi.
- `r_await`, `w_await`: thời gian chờ trung bình của thao tác đọc/ghi.
- `aqu-sz`: độ dài hàng đợi I/O trung bình.
- `%util`: tỷ lệ thời gian thiết bị bận; cần diễn giải theo loại thiết bị và kiến trúc storage, không xem 100% là thước đo duy nhất cho mọi SSD/NVMe.

Khi kiểm tra cloud volume, xem thêm metric của nhà cung cấp như burst balance, provisioned IOPS, throughput cap, queue length và throttling. Nếu volume bị giới hạn theo burst credit, tốc độ có thể giảm rõ rệt sau một giai đoạn ingest nhanh.

Hãy đối chiếu timestamp giữa iostat, Elasticsearch merge stats, indexing stats và application latency. Nếu `w_await` và merge throttling tăng cùng lúc, storage write path là nghi phạm đáng xem xét. Nếu disk latency bình thường nhưng CPU pipeline hoặc JVM tăng, cần kiểm tra processor, bulk concurrency và GC trước khi nâng cấp volume.

## 6. Điều chỉnh indexing buffer có căn cứ

Trước khi thay `indices.memory.index_buffer_size`, hãy kiểm tra:

1. Heap có đủ headroom sau khi phục vụ query, metadata và GC không?
2. Có quá nhiều shard active trên cùng node không?
3. Refresh interval có quá ngắn so với nhu cầu tìm kiếm không?
4. Merge stats có cho thấy backlog hoặc throttling không?
5. Storage có đủ throughput và latency phù hợp không?

Nếu node còn heap dư, số shard hợp lý và storage đủ nhanh nhưng segment vẫn được tạo quá nhỏ do buffer thiếu, có thể thử tăng buffer từng bước trong môi trường kiểm thử. Theo dõi heap pressure, GC, merge rate, segment count và indexing throughput sau mỗi thay đổi. Nếu heap/GC xấu đi hoặc throughput không tăng, khôi phục giá trị trước.

Không tăng buffer chỉ để giảm segment count trong một thời điểm ngắn. Merge vẫn phải xử lý tổng lượng dữ liệu; buffer lớn hơn chỉ thay đổi thời điểm và kích thước batch segment được tạo. Nếu storage không theo kịp merge, backlog vẫn hình thành.

## 7. Giảm merge pressure từ phía workload

Thay đổi cách producer ghi thường đem lại lợi ích rõ rệt hơn việc chỉnh sâu merge scheduler.

### Dùng Bulk API với batch hợp lý

Gửi từng document bằng request riêng tạo overhead HTTP và làm tăng số lần xử lý request. Bulk API gom nhiều thao tác trong một request:

```http
POST orders-logs-000001/_bulk
{ "index": { "_id": "evt-1001" } }
{ "@timestamp": "2026-11-29T10:00:00Z", "level": "INFO", "message": "Order accepted" }
{ "index": { "_id": "evt-1002" } }
{ "@timestamp": "2026-11-29T10:00:01Z", "level": "WARN", "message": "Payment retry" }
```

Điều chỉnh batch theo byte size và thời gian xử lý, không chỉ theo số document. Document có payload lớn hoặc nhiều field có thể làm request phình to. Bắt đầu với batch vừa phải, tăng dần cho đến khi throughput không còn tăng tương ứng hoặc latency/rejection bắt đầu xấu đi. Duy trì concurrency có giới hạn và dùng backoff khi gặp `429`.

Bulk API response cần được kiểm tra từng item. Không retry toàn bộ batch mù quáng nếu một phần đã thành công, vì có thể tạo dữ liệu trùng hoặc ghi đè ngoài ý muốn.

### Điều chỉnh refresh interval

Refresh quá thường xuyên tạo nhiều segment nhỏ và tăng merge work. Nếu nghiệp vụ chấp nhận search chậm hơn một chút, có thể tăng `index.refresh_interval`:

```http
PUT orders-logs-000001/_settings
{
  "index.refresh_interval": "5s"
}
```

Với bulk load lớn vào index mới hoặc index có thể tái tạo, có thể tạm tắt refresh tự động:

```http
PUT orders-logs-000001/_settings
{
  "index.refresh_interval": "-1"
}
```

Sau khi nạp dữ liệu xong, khôi phục interval và refresh một lần:

```http
PUT orders-logs-000001/_settings
{
  "index.refresh_interval": "5s"
}

POST orders-logs-000001/_refresh
```

Trong thời gian refresh bị tắt, document mới chưa xuất hiện trong search cho đến khi refresh. Chỉ áp dụng khi ứng dụng chấp nhận độ trễ đó và có quy trình khôi phục setting kể cả khi job nạp dữ liệu thất bại.

### Cân nhắc replica trong bulk load

Replica cũng phải xử lý operation, xây segment và tham gia merge. Với index mới có thể tái tạo từ nguồn dữ liệu bền vững, một số quy trình bulk load tạm đặt replica bằng 0 rồi bật lại sau khi nạp xong:

```http
PUT orders-logs-000001/_settings
{
  "number_of_replicas": 0
}

# Thực hiện bulk load và xác minh dữ liệu

PUT orders-logs-000001/_settings
{
  "number_of_replicas": 1
}
```

Trong thời gian replica bằng 0, index không có shard copy dự phòng. Chỉ dùng cho giai đoạn nạp dữ liệu có kiểm soát, có nguồn dữ liệu để xây dựng lại và có kế hoạch khôi phục replica ngay sau đó. Không áp dụng tùy tiện cho index production đang phục vụ ghi liên tục.

## 8. Shard count và merge workload

Mỗi shard có Lucene IndexWriter, segment và hoạt động merge riêng. Quá nhiều shard nhỏ làm tăng metadata, thread, file handle và số tiến trình merge. Khi nhiều shard cùng ghi trên một node, chúng cũng chia sẻ indexing buffer, heap, CPU và storage bandwidth.

Hãy chọn số primary shard theo dung lượng dữ liệu dự kiến, tốc độ ingest, kích thước shard, khả năng phân phối trên node và yêu cầu truy vấn. Tránh tạo một index mỗi tenant hoặc mỗi loại event với hàng nghìn shard rất nhỏ nếu không có nhu cầu cách ly rõ ràng.

Kiểm tra shard và segment:

```http
GET _cat/indices?v&h=health,index,pri,rep,docs.count,store.size,pri.store.size
GET _cat/shards?v&h=index,shard,prirep,state,node,store
GET _cat/segments?v
```

Nếu một node chứa quá nhiều shard active và merge current cao, xem xét rollover hợp lý, giảm số shard mới tạo, điều chỉnh shard allocation hoặc tăng data node. Không shrink index đang ghi liên tục chỉ để giảm merge pressure; shrink phù hợp hơn với index đã ổn định và không còn nhận ghi.

## 9. Force merge: chỉ dùng đúng thời điểm

Force merge yêu cầu Elasticsearch hợp nhất segment theo mục tiêu cụ thể, thường dùng cho index đã rollover và không còn được ghi. Ví dụ tối ưu index lịch sử thành một segment mỗi shard:

```http
POST orders-logs-000001/_forcemerge?max_num_segments=1
```

Force merge có thể tiêu thụ nhiều CPU, I/O và dung lượng tạm thời. Nếu chạy trên index đang ghi, những segment mới được tạo sau đó có thể phải merge tiếp; chi phí có thể lớn và không đem lại lợi ích bền vững. Với index time series, hãy đợi rollover và đảm bảo backing index cũ không còn là write index trước khi force merge.

Force merge không phải công cụ chữa merge backlog trên toàn cluster. Nếu merge pressure đang cao, chạy thêm force merge có thể làm tình trạng tệ hơn. Đánh giá disk headroom, workload và thời gian bảo trì trước khi thực hiện.

## 10. Quy trình chẩn đoán indexing chậm

Khi indexing throughput giảm hoặc write latency tăng, hãy điều tra theo thứ tự:

1. **Xác nhận phạm vi:** xác định node/index/shard bị ảnh hưởng, thời điểm bắt đầu và liệu chỉ một workload hay toàn cluster gặp vấn đề.
2. **Đo ingest:** kiểm tra bulk request size, concurrency, processor time, số item lỗi, `429` và retry.
3. **Đo indexing và refresh:** đọc indexing, refresh, flush và translog stats để biết số operation, thời gian refresh và hoạt động ghi.
4. **Đo merge:** so sánh `current`, `current_size_in_bytes`, `total_throttled_time_in_millis` và segment count theo thời gian.
5. **Đo storage:** kiểm tra filesystem usage, IOPS, throughput, latency, queue depth và throttling của volume.
6. **Đo heap/CPU:** kiểm tra heap pressure, GC, CPU saturation và số shard active trên node.
7. **Thay đổi từng yếu tố:** điều chỉnh batch/concurrency, refresh interval, shard count hoặc storage; sau mỗi thay đổi đo lại cùng workload.

Các API thường dùng:

```http
GET _nodes/stats/indices
GET _nodes/stats/fs,jvm,thread_pool
GET orders-logs-000001/_stats/indexing,merges,segments,refresh,flush,translog,store
GET _cat/nodes?v&h=name,cpu,heap.percent,ram.percent,disk.used_percent
GET _cat/allocation?v
```

Khi lấy số liệu, so sánh delta theo cùng khoảng thời gian và cùng lượng dữ liệu. Ví dụ, nếu `total_throttled_time_in_millis` tăng nhanh cùng lúc `w_await` tăng và throughput giảm, storage/merge là hướng điều tra chính. Nếu merge stats ổn định nhưng CPU và ingest processor time tăng, tối ưu pipeline hoặc scale ingest có thể phù hợp hơn.

## 11. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tiếp cận phù hợp |
|---|---|---|
| Tăng indexing buffer ngay khi thấy indexing chậm | Có thể làm heap pressure và GC tăng mà không xử lý storage bottleneck | Đọc merge, refresh, heap và disk stats trước |
| Refresh sau mỗi document | Tạo nhiều segment nhỏ, tăng merge work | Dùng bulk và refresh interval phù hợp với yêu cầu NRT |
| Chạy force merge trên write index | Tốn I/O, segment mới tiếp tục được tạo và merge lại | Chỉ force merge index read-only sau rollover |
| Tăng bulk size vô hạn | Tăng memory, latency và nguy cơ request timeout/rejection | Benchmark batch theo byte, concurrency và backpressure |
| Giảm replica trên production để tăng tốc ghi | Giảm khả năng chịu lỗi và độ an toàn khi node mất | Chỉ cân nhắc trong bulk rebuild có kiểm soát |
| Chỉ nhìn disk utilization | Bỏ qua latency, IOPS, throughput cap và queue depth | Đo đầy đủ các chỉ số storage cùng Elasticsearch stats |
| Tạo quá nhiều shard nhỏ | Tăng overhead và merge cạnh tranh trên node | Thiết kế shard count theo dung lượng và throughput |

## 12. Checklist tối ưu ghi và storage

- [ ] Xác định node và index đang có indexing latency hoặc merge pressure.
- [ ] Đọc indexing buffer setting, heap pressure và số shard active trên node.
- [ ] Kiểm tra refresh interval và yêu cầu thời gian dữ liệu xuất hiện trong search.
- [ ] Dùng Bulk API với batch size/concurrency được đo bằng workload thực tế.
- [ ] Theo dõi merge current, throttled time, segment count và I/O wait.
- [ ] Kiểm tra storage throughput, IOPS, latency, queue depth, burst limit và disk headroom.
- [ ] Xác minh replica và shard count phù hợp với yêu cầu chịu lỗi và tải ghi.
- [ ] Chỉ force merge index đã rollover/read-only và còn đủ dung lượng tạm.
- [ ] Thay đổi từng thông số, so sánh số liệu trước/sau và theo dõi GC, search latency cùng write rejection.
- [ ] Ghi lại cấu hình tốt và ngưỡng cảnh báo để phát hiện merge backlog sớm.

Indexing buffer, merge và storage tạo thành một chuỗi phụ thuộc. Buffer giúp Lucene gom dữ liệu trước khi tạo segment; refresh quyết định khi nào dữ liệu có thể tìm kiếm; merge kiểm soát số lượng và kích thước segment; storage phải đáp ứng cả ghi segment, translog và I/O merge. Tối ưu bền vững cần phối hợp cách gửi bulk, tần suất refresh, shard topology và hiệu năng thiết bị lưu trữ dựa trên số liệu đo được.

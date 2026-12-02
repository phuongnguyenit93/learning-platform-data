# Hot Threads, pending tasks và tác vụ đang chạy

Khi Elasticsearch phản hồi chậm, CPU tăng cao hoặc thao tác quản trị bị treo, ba câu hỏi cần được trả lời là: **node đang tiêu tốn thời gian vào đâu, cluster đang chờ việc gì và tác vụ nào vẫn đang chạy**. Elasticsearch cung cấp ba nhóm API giúp quan sát các góc nhìn đó: Hot Threads để lấy mẫu stack trace của thread bận, Pending Tasks để xem hàng đợi cập nhật cluster state và Tasks API để liệt kê tác vụ đang thực thi.

Ba nguồn dữ liệu này bổ sung cho nhau nhưng không thay thế nhau. Hot Threads cho biết thread đang làm gì tại thời điểm lấy mẫu; Pending Tasks phản ánh các thay đổi cluster state đang chờ master xử lý; Tasks API cho biết các operation có thể theo dõi ở cấp task như search, reindex, snapshot hoặc một số thao tác quản trị. Kết hợp chúng với thread pool, JVM, indexing/search stats và log sẽ giúp khoanh vùng nguyên nhân có căn cứ hơn.

## 1. Phân biệt ba loại tín hiệu

| Công cụ | Trả lời câu hỏi | Phạm vi | Ví dụ vấn đề có thể phát hiện |
|---|---|---|---|
| Hot Threads API | Thread nào đang bận và stack trace cho thấy đang thực thi gì? | Thread trên một hoặc nhiều node | CPU bị chiếm bởi search, indexing, merge, script hoặc GC |
| Pending Tasks API | Những cập nhật cluster state nào đang chờ được xử lý? | Hàng đợi cluster coordination, thường do master xử lý | Tạo index hàng loạt, cập nhật mapping/settings hoặc node churn tạo backlog |
| Tasks API | Operation nào đang chạy, chạy bao lâu, trên node nào và có thể hủy không? | Task đang thực thi trên các node | Reindex dài, search/report nặng, snapshot hoặc task quản trị kéo dài |

Một request search có thể xuất hiện trong Tasks API khi còn chạy, đồng thời tiêu thụ CPU trên data node và tạo stack trace trong Hot Threads. Pending Tasks lại là loại công việc khác: nó tập trung vào các thay đổi cluster state chờ xử lý, không phải danh sách mọi truy vấn search hay bulk request đang chạy.

```mermaid
flowchart TD
    A[Triệu chứng: latency cao, CPU cao hoặc thao tác quản trị chậm] --> B[Hot Threads]
    A --> C[Pending Tasks]
    A --> D[Tasks API]
    B --> E[Thread / stack trace đang bận]
    C --> F[Cluster state update queue]
    D --> G[Operation đang chạy và task ID]
    E --> H[Đối chiếu thread pool, JVM, disk và workload]
    F --> H
    G --> H
    H --> I[Xác định nguyên nhân và chọn hành động an toàn]
```

## 2. Hot Threads API: xem thread đang tiêu tốn tài nguyên

Hot Threads API lấy nhiều mẫu stack trace trong một khoảng thời gian ngắn rồi hiển thị các thread bận nhất. Đây là công cụ chẩn đoán nhanh khi một node có CPU cao, search latency tăng hoặc indexing/merge gây áp lực tài nguyên.

Lấy mẫu trên toàn cluster:

```http
GET _nodes/hot_threads?threads=10&interval=500ms&snapshots=10&ignore_idle_threads=true&type=cpu
```

Các tham số thường dùng:

| Tham số | Ý nghĩa | Gợi ý sử dụng |
|---|---|---|
| `threads` | Số thread nóng nhất được trả về cho mỗi node | Bắt đầu với 5–10 thread |
| `interval` | Khoảng thời gian giữa các lần lấy mẫu | `500ms` hoặc `1s` thường đủ cho lần kiểm tra ban đầu |
| `snapshots` | Số lần lấy mẫu stack trace | Tăng khi cần thấy hoạt động kéo dài qua nhiều mẫu |
| `ignore_idle_threads` | Bỏ qua thread đang idle | Để `true` khi tập trung vào hoạt động thực tế |
| `type` | Loại thread cần lấy mẫu | `cpu`, `wait`, `block` hoặc `all` tùy tình huống và phiên bản |

Khi đã xác định node có vấn đề, chỉ lấy mẫu node đó để giảm lượng output:

```http
GET _nodes/es-data-03/hot_threads?threads=10&interval=1s&snapshots=5&type=cpu
```

Có thể đổi kiểu lấy mẫu để điều tra nguyên nhân khác:

```http
# Thread tiêu tốn CPU
GET _nodes/es-data-03/hot_threads?type=cpu&threads=10&snapshots=5

# Thread đang chờ
GET _nodes/es-data-03/hot_threads?type=wait&threads=10&snapshots=5

# Thread bị block
GET _nodes/es-data-03/hot_threads?type=block&threads=10&snapshots=5
```

Tên loại và chi tiết output có thể khác theo phiên bản. Hãy đối chiếu API reference của phiên bản đang chạy nếu tham số không được hỗ trợ.

### Đọc kết quả Hot Threads

Output thường nhóm theo node, sau đó liệt kê thread, mức sử dụng CPU hoặc thời gian hoạt động và stack trace lấy mẫu. Khi đọc, tập trung vào các frame xuất hiện lặp lại trong nhiều snapshot:

- **Search:** stack có các lớp Lucene query, collector, aggregation hoặc search execution có thể cho thấy truy vấn/aggregation tốn CPU.
- **Indexing:** stack liên quan đến indexing, analysis, ingest hoặc write có thể phản ánh lượng ghi lớn hay processor tốn CPU.
- **Merge:** thread tên gần với `Lucene Merge Thread` hoặc stack merge cho thấy segment đang được hợp nhất.
- **Script:** stack script execution lặp lại có thể chỉ ra runtime script hoặc query script tốn tài nguyên.
- **GC/JVM:** stack liên quan garbage collection hoặc safepoint cần được đối chiếu với JVM stats và GC log.
- **Transport/network:** thread chờ hoặc xử lý transport có thể gợi ý nghẽn giao tiếp, nhưng cần đối chiếu network và node khác trước khi kết luận.

Một stack trace đơn lẻ không chứng minh nguyên nhân gốc. Hot Threads là lấy mẫu trong thời gian ngắn; tác vụ có thể kết thúc trước khi API lấy mẫu hoặc chỉ xuất hiện ở một số snapshot. Hãy lấy nhiều mẫu cách nhau một khoảng thời gian và đối chiếu với thời điểm metric tăng.

## 3. Pending Tasks API: kiểm tra hàng đợi cluster state

Pending Tasks API cho biết các tác vụ cập nhật cluster state đang chờ được xử lý. Những tác vụ này thường được điều phối qua master, ví dụ tạo hoặc xóa index, cập nhật mapping/settings, thay đổi allocation hoặc phản ứng với node tham gia/rời cluster.

Gọi API:

```http
GET _cluster/pending_tasks
```

Response có thể chứa các trường như:

| Trường | Ý nghĩa |
|---|---|
| `insert_order` | Thứ tự task được đưa vào hàng đợi |
| `priority` | Mức ưu tiên của task |
| `source` | Mô tả nguồn gốc thay đổi cluster state |
| `time_in_queue_millis` | Thời gian task đã chờ trong hàng đợi |
| `time_in_queue` | Biểu diễn thời gian chờ theo định dạng dễ đọc, nếu phiên bản trả về |

Ví dụ response rút gọn:

```json
{
  "tasks": [
    {
      "insert_order": 42,
      "priority": "NORMAL",
      "source": "put-mapping [orders]",
      "time_in_queue_millis": 12500
    },
    {
      "insert_order": 43,
      "priority": "HIGH",
      "source": "shard-started",
      "time_in_queue_millis": 3200
    }
  ]
}
```

Đây là dữ liệu minh họa. Các giá trị ưu tiên và task thực tế phụ thuộc hoạt động cluster.

### Khi nào pending tasks đáng lo?

Một vài task chờ trong thời gian ngắn có thể bình thường, nhất là khi cluster vừa khởi động, đang recovery hoặc có thay đổi index. Cần điều tra khi:

- Số lượng pending task tăng liên tục thay vì giảm sau khi workload ổn định.
- `time_in_queue_millis` tăng kéo dài.
- Task có priority cao chờ lâu.
- Các thao tác quản trị như tạo index, cập nhật mapping hoặc thay đổi allocation bị chậm.
- Master node có CPU/heap cao hoặc cluster state publish kéo dài.

Pending Tasks không phải queue chung của mọi request. Search request chạy lâu thường được quan sát bằng Tasks API và search thread pool, không phải bằng `_cluster/pending_tasks`.

### Tìm nguyên nhân backlog

Đọc `source` để hiểu loại thay đổi đang chờ. Nếu nhiều task liên quan tạo index hoặc cập nhật mapping, kiểm tra automation có đang tạo quá nhiều index hoặc template update không. Nếu task liên quan shard started/failed hoặc reroute, kiểm tra shard recovery, node churn và allocation. Nếu backlog tập trung quanh master, xem Hot Threads, JVM, cluster state size và log master.

Không nên gửi thêm hàng loạt thay đổi cluster state trong lúc queue đã tăng cao. Tạm dừng automation không cần thiết, giảm số thay đổi đồng thời và chờ master xử lý backlog trước khi tiếp tục.

## 4. Tasks API: liệt kê operation đang chạy

Tasks API cho phép xem các operation đang thực thi trên node, thời điểm bắt đầu, thời gian chạy, action, mô tả và khả năng hủy. Đây là công cụ phù hợp khi một reindex, search, snapshot hoặc thao tác quản trị chạy lâu hơn dự kiến.

Liệt kê task trên toàn cluster:

```http
GET _tasks?detailed=true&group_by=nodes
```

Liệt kê dạng gọn bằng CAT API:

```http
GET _cat/tasks?v&detailed=true
```

Response Tasks API thường có cấu trúc theo node, mỗi task có những thông tin như:

| Trường | Ý nghĩa |
|---|---|
| `node` | Node đang thực thi task |
| `id` | Task ID cục bộ trên node |
| `action` | Loại operation, ví dụ search, reindex hoặc snapshot |
| `description` | Mô tả bổ sung về task |
| `start_time_in_millis` | Thời điểm task bắt đầu |
| `running_time_in_nanos` | Thời gian task đã chạy |
| `cancellable` | Task có hỗ trợ cancellation hay không |
| `cancelled` | Trạng thái cancellation được ghi nhận |
| `parent_task_id` | Task cha nếu đây là task con |

Task ID đầy đủ thường có dạng `node_id:task_id`. Hãy lưu đúng ID này khi cần xem chi tiết hoặc yêu cầu hủy task.

### Lọc task theo action hoặc node

Không nên đọc toàn bộ danh sách nếu cluster có nhiều task. Có thể lọc theo action pattern:

```http
# Các task reindex
GET _tasks?detailed=true&actions=*reindex

# Các task search
GET _tasks?detailed=true&actions=indices:data/read/search*

# Task trên một node cụ thể
GET _tasks?nodes=es-data-03&detailed=true
```

Action name thực tế có thể thay đổi theo loại operation và phiên bản. Nếu bộ lọc không trả kết quả, xem `action` trong response tổng quan rồi dùng pattern phù hợp. Task ngắn có thể kết thúc trước khi truy vấn API; Tasks API là ảnh chụp trạng thái tại thời điểm gọi, không phải lịch sử đầy đủ của mọi request.

### Xem chi tiết một task

Khi đã có task ID, truy vấn riêng:

```http
GET _tasks/node_id:12345
```

Thay `node_id:12345` bằng ID thực tế. Chi tiết task giúp xác định operation, node thực thi, thời gian chạy và trạng thái. Với task cha/con, cần xem `parent_task_id` để hiểu một operation được chia thành nhiều task trên các node.

## 5. Hủy task đang chạy một cách an toàn

Một số task hỗ trợ cancellation, nhưng không phải mọi task đều có thể hủy. Trước khi gửi yêu cầu, kiểm tra `cancellable: true`, xác định task thuộc workload nào và đánh giá tác động đến ứng dụng.

Ví dụ gửi yêu cầu hủy:

```http
POST _tasks/node_id:12345/_cancel
```

API trả về thông tin về task được yêu cầu hủy. Cancellation có thể diễn ra bất đồng bộ và task không nhất thiết dừng ngay lập tức. Kiểm tra lại Tasks API để xác nhận task đã kết thúc hoặc trạng thái cancellation đã được ghi nhận.

Các lưu ý quan trọng:

- Hủy reindex có thể để lại index đích chứa một phần dữ liệu. Kiểm tra và quyết định giữ, xóa hoặc chạy lại theo quy trình ứng dụng.
- Hủy search có thể làm request phía client thất bại; cần xác định request có phải truy vấn nghiệp vụ quan trọng không.
- Hủy snapshot hoặc thao tác quản trị có thể để lại trạng thái đang cleanup hoặc cần kiểm tra lại repository/index.
- Task không hỗ trợ cancellation sẽ không dừng chỉ vì gửi request cancel.
- Không hủy task chỉ vì nó chạy lâu; có thể đó là recovery, snapshot hoặc reindex hợp lệ.

Ưu tiên dừng producer hoặc automation tạo thêm tải trước khi hủy operation đang chạy. Nếu một task có tác động dữ liệu, hãy ghi lại task ID, action, node, mục tiêu và lý do trước khi thao tác.

## 6. Kết hợp với thread pool và node stats

Hot Threads, Pending Tasks và Tasks API cho biết hoạt động; thread pool và node stats cung cấp bối cảnh về tài nguyên.

Xem thread pool:

```http
GET _cat/thread_pool?v
```

Các cột thường cần quan sát gồm `active`, `queue`, `rejected` và `completed`. `queue` tăng kéo dài có thể cho thấy pool đang nhận nhiều công việc hơn khả năng xử lý. `rejected` tăng là dấu hiệu request bị từ chối do pool hoặc giới hạn tài nguyên. Tên pool và loại thread có thể khác theo phiên bản.

Xem thread pool theo node:

```http
GET _nodes/stats/thread_pool
```

Đọc JVM, process, filesystem và indexing/search stats:

```http
GET _nodes/stats/jvm,process,fs,indices,thread_pool
```

Một số tín hiệu cần đối chiếu:

| Tín hiệu | Có thể gợi ý | Cần kiểm tra thêm |
|---|---|---|
| CPU cao, Hot Threads lặp stack search | Query hoặc aggregation nặng | Search latency, shard count, query profile, search pool |
| CPU cao, stack merge | Lucene merge đang tiêu tốn CPU | Merge stats, refresh interval, disk throughput và segment count |
| Write queue/rejected tăng | Ingest vượt năng lực xử lý | Bulk size/concurrency, indexing pressure, ingest pipeline và storage |
| Search queue/rejected tăng | Search concurrency quá cao hoặc query chậm | Coordinating/data node load, shard fan-out, aggregation và timeout |
| Pending tasks tăng, master CPU/heap cao | Cluster state update backlog | Master hot threads, cluster state publish, index churn và allocation |
| JVM heap/GC tăng cùng latency | Áp lực bộ nhớ hoặc allocation nhiều | Heap pressure, GC logs, fielddata, aggregation và cache |
| Disk latency cao cùng merge/recovery | Storage bottleneck | IOPS, throughput, queue depth, watermark và node allocation |

Không kết luận nguyên nhân từ một metric đơn lẻ. Ví dụ CPU cao có thể là search, indexing, merge hoặc GC; queue tăng có thể do request burst hoặc một task kéo dài. Cần ghép timestamp của metric với hot threads và task details.

## 7. Quy trình điều tra khi cluster chậm

Khi nhận cảnh báo latency hoặc node CPU cao, thực hiện theo trình tự để giữ được mối liên hệ giữa triệu chứng và dữ liệu quan sát:

1. **Ghi nhận thời điểm và phạm vi:** node nào, index nào, loại request nào, bắt đầu lúc nào; so sánh với deploy, rollover, snapshot hoặc job định kỳ.
2. **Kiểm tra cluster health và node:** xác nhận node còn trong cluster, shard có recovery/relocation hay không và master có ổn định không.
3. **Lấy Hot Threads:** bắt đầu với `type=cpu`, sau đó dùng `wait` hoặc `block` nếu cần phân biệt CPU-bound với thread đang chờ.
4. **Kiểm tra Pending Tasks:** xác định cluster state update có đang xếp hàng và `time_in_queue_millis` có tăng không.
5. **Kiểm tra Tasks API:** tìm operation chạy lâu, action, node, thời gian và khả năng cancellation.
6. **Đối chiếu thread pool và node stats:** xem queue/rejection, JVM, GC, CPU, filesystem và indexing/search/merge metrics.
7. **Khoanh vùng thay đổi gần nhất:** kiểm tra query mới, bulk concurrency, pipeline, mapping update, index creation, shard movement hoặc snapshot.
8. **Thực hiện một thay đổi có kiểm soát:** giảm concurrency, dừng job không cần thiết, tối ưu query hoặc xử lý allocation; đo lại sau mỗi thay đổi.
9. **Xác nhận phục hồi:** queue giảm, pending tasks được xử lý, task hoàn tất, latency trở lại ngưỡng và không phát sinh lỗi dữ liệu.

Các API tổng quan có thể gọi trong một lần điều tra:

```http
GET _cluster/health?pretty
GET _cat/nodes?v&h=name,ip,node.role,cpu,heap.percent,ram.percent
GET _nodes/hot_threads?threads=10&interval=1s&snapshots=5&type=cpu
GET _cluster/pending_tasks
GET _tasks?detailed=true&group_by=nodes
GET _cat/thread_pool?v
```

Nếu cluster có nhiều node, giới hạn Hot Threads vào node đang có vấn đề để giảm output và tập trung phân tích. Lưu timestamp của mỗi lần gọi để so sánh với monitoring dashboard và log.

## 8. Một số tình huống thực tế

### Tình huống A: Search latency tăng và CPU data node cao

Hot Threads cho thấy nhiều stack liên quan Lucene search hoặc aggregation trên cùng data node. Tasks API có thể cho thấy một số search task chạy lâu. Kiểm tra search thread pool, số shard tham gia truy vấn, aggregation cardinality và query mới được triển khai.

Hành động có thể gồm giới hạn concurrency, tối ưu filter/query, giảm fan-out shard, phân trang phù hợp hoặc tách workload search nặng. Không hủy hàng loạt task nếu chưa xác định request nào có thể bỏ.

### Tình huống B: Cluster state update bị chậm

Pending Tasks có nhiều task `put-mapping`, `create-index`, `shard-started` hoặc allocation update với thời gian chờ tăng. Master Hot Threads cho thấy hoạt động cluster coordination hoặc xử lý metadata. Kiểm tra automation có tạo index quá thường xuyên, mapping update lặp lại, node churn hoặc shard recovery bất thường không.

Tạm giảm các thay đổi metadata không cần thiết, hạn chế job tạo index hàng loạt và để master xử lý queue. Không restart master chỉ vì pending tasks cao; restart có thể làm gián đoạn coordination và kéo dài thời gian xử lý.

### Tình huống C: Reindex chạy lâu làm ảnh hưởng ingest

Tasks API hiển thị reindex task chạy trên nhiều node. Thread pool write/search và Hot Threads cho thấy CPU hoặc disk bị cạnh tranh. Kiểm tra tốc độ reindex, batch/slices, throttling và indexing pressure.

Nếu cần, điều chỉnh `requests_per_second` bằng Reindex task rethrottle API khi task hỗ trợ, giảm concurrency hoặc tạm dừng job theo kế hoạch. Nếu quyết định hủy, kiểm tra index đích có dữ liệu một phần và xử lý rõ ràng trước khi chạy lại.

### Tình huống D: CPU thấp nhưng thao tác vẫn chậm

Hot Threads với `type=wait` hoặc `block` có thể cho thấy thread đang chờ. Đối chiếu disk latency, network, thread pool queue, shard recovery và log. CPU thấp không có nghĩa node khỏe; node có thể bị giới hạn bởi I/O hoặc đang chờ tài nguyên bên ngoài.

## 9. Các lỗi diễn giải thường gặp

| Hiểu nhầm | Thực tế |
|---|---|
| Hot Threads chỉ ra chính xác request gây tải | API lấy mẫu stack của thread; cần ghép với task, log và metric để tìm request |
| Pending Tasks là danh sách mọi request đang chạy | Đây là queue của các cập nhật cluster state, không phải search/index request queue |
| Task chạy lâu chắc chắn bị treo | Snapshot, recovery hoặc reindex lớn có thể chạy lâu hợp lệ |
| Gửi cancel là task dừng ngay | Cancellation có thể bất đồng bộ và chỉ áp dụng cho task hỗ trợ hủy |
| Không có task trong Tasks API nghĩa là không có tải | Task ngắn có thể kết thúc trước lúc truy vấn; thread pool và metrics vẫn cần kiểm tra |
| Queue/rejected tăng luôn là thiếu node | Có thể do burst, query chậm, bulk concurrency, giới hạn pool hoặc storage bottleneck |
| Restart node là cách xử lý pending task | Restart có thể tạo thêm node churn, shard recovery và cluster state updates |

## 10. Checklist vận hành

- [ ] Ghi lại timestamp, node, triệu chứng và loại workload bị ảnh hưởng.
- [ ] Kiểm tra cluster health, node roles và shard recovery.
- [ ] Lấy Hot Threads trên node nghi vấn với nhiều snapshot và loại phù hợp.
- [ ] Kiểm tra Pending Tasks và thời gian chờ của từng cluster state update.
- [ ] Liệt kê Tasks API, lọc action/node và ghi lại task ID quan trọng.
- [ ] Chỉ gửi cancel khi task có `cancellable: true` và đã đánh giá tác động.
- [ ] Đối chiếu thread pool queue/rejected với JVM, CPU, filesystem và indexing/search stats.
- [ ] Kiểm tra deploy, automation, mapping/index churn, bulk job, reindex và snapshot gần thời điểm lỗi.
- [ ] Thay đổi từng yếu tố, đo lại và xác nhận queue/latency phục hồi.
- [ ] Ghi nguyên nhân gốc, task ID, hành động đã thực hiện và kết quả vào incident/runbook.

Hot Threads, Pending Tasks và Tasks API cung cấp ba góc nhìn cần thiết khi điều tra Elasticsearch: hoạt động của thread, hàng đợi cluster state và operation đang chạy. Khi kết hợp chúng với thread pool, JVM, disk, search/indexing stats và log, quản trị viên có thể phân biệt CPU-bound, I/O-bound, cluster coordination backlog và workload chạy lâu, từ đó chọn biện pháp xử lý an toàn thay vì restart hoặc hủy task theo cảm tính.

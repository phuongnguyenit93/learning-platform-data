# Theo dõi consumer lag, mất cân bằng partition và broker quá tải

Một group consumer có lag tăng chưa chắc do thiếu worker. Partition nóng có thể bị giới hạn bởi một key hoặc một tác vụ chậm; broker có thể đang thiếu I/O; sink có thể làm consumer ngừng nhận thêm. Ngược lại, consumer lag thấp cũng chưa chứng minh báo cáo đã đủ nếu checkpoint chỉ đại diện phần raw đã tiếp nhận.

Quan sát broker cần nối ba lớp: tiến độ từng group, phân bố công việc theo partition và sức khỏe tài nguyên broker. Mục tiêu là tìm nơi dữ liệu ngừng tiến, dự báo đường giữ dữ liệu còn an toàn bao lâu và chọn hành động cải thiện đúng nút thắt. Bài này đặt việc đó trong pipeline warehouse/lakehouse, với xử lý Spark, mô hình dbt và vận hành DataOps.

Các tên metric, kiến trúc và con số là minh họa. Không phải mọi broker dùng cùng mô hình log, partition, replica hoặc consumer group; khi triển khai phải ánh xạ vào khả năng thực tế của nền tảng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Định nghĩa consumer lag theo vị trí, lượng công việc và tuổi dữ liệu.
- Phân biệt consumer lag với replica lag nội bộ và độ mới sản phẩm.
- Tìm partition/key/worker hoặc broker đang tạo giới hạn.
- Tính tốc độ tăng tồn đọng và khả năng bắt kịp trong một mô hình tự chứa.
- Thiết kế dashboard, cảnh báo và runbook có xét retention, metric cũ và phạm vi thiếu.
- Kiểm chứng phục hồi bằng dữ liệu, không chỉ bằng lag giảm hoặc process RUNNING.

## 2. Định nghĩa consumer lag trước khi vẽ biểu đồ

### 2.1. Khoảng từ đầu log tới tiến độ nào

Trong mô hình log có partition, consumer lag thường diễn tả khoảng giữa head nguồn và một mốc consumer theo từng partition. Mốc đó có thể là vị trí đã fetch, checkpoint engine hoặc vị trí group đã commit.

Ba mốc khác nhau có thể cho ba số lag khác nhau. Cần đặt tên và ghi rõ semantics thay vì dùng một trường `lag` cho tất cả.

```text
Head nguồn đã quan sát
  → vị trí đã fetch/giao cho ứng dụng
  → raw được giữ bền vững
  → phần áp dụng hoàn tất
  → tiến độ được commit theo giao thức
  → dữ liệu sản phẩm được công bố
```

Thứ tự và cách lưu metadata phụ thuộc kiến trúc. Một commit group có thể đại diện raw durable trong thiết kế này nhưng đại diện apply trong thiết kế khác.

### 2.2. Lag theo committed offset có thể gồm công việc đã làm

Nếu record đã áp sink nhưng checkpoint chưa commit, nó vẫn có thể nằm trong khoảng lag theo committed position. Nếu xử lý song song bị một record cũ chặn frontier, các record sau đã làm cũng có thể còn trong khoảng đó.

Vì vậy committed lag khác số record chưa được tính toán. Cần quan sát thêm in-flight, completed-but-uncommitted và oldest pending nếu có.

Những tập này có thể chồng nhau. Không cộng mọi số đếm trên dashboard rồi gọi là tổng dữ liệu chưa xử lý.

### 2.3. Offset không mặc định là record count hoặc giây

Một offset có thể là số, token hoặc vị trí có semantics riêng. Có cơ chế log có metadata, record abort, khoảng đã rút gọn hoặc vị trí không ứng với một record nghiệp vụ được đọc.

Chỉ dùng hiệu vị trí như record count khi giao thức/metric thực tế định nghĩa đúng đơn vị đó. Không đổi chênh offset trực tiếp thành giây trễ.

Nếu dùng byte backlog, phải biết byte thuộc log chưa nén, payload, transport hay file raw. Không dùng tốc độ ở một lớp byte khác để chia mà không có phép quy đổi được xác nhận.

### 2.4. Namespace phải đúng

Offset P0 không cùng trục với offset P1. Group audit có tiến độ riêng với group current state. Topic hoặc cluster được tạo lại có thể cần danh tính/generation khác để hiểu checkpoint.

Giữ scope nguồn/topic/partition/group và thời điểm quan sát. Không lấy MAX offset giữa các namespace rồi coi đó là tiến độ toàn hệ thống.

## 3. Ba loại “chậm” thường bị nhầm

| Loại | Câu hỏi chính | Điều chưa tự được chứng minh |
|---|---|---|
| Consumer lag | Group/application đã theo kịp log tới đâu? | Sink và sản phẩm đã đúng/đủ theo cùng phạm vi |
| Replica lag nội bộ | Bản sao broker theo kịp lịch sử nội bộ tới đâu theo cơ chế nền tảng? | Consumer nghiệp vụ có đang áp dụng nhanh không |
| Product freshness/latency | Thay đổi nguồn tới được dữ liệu người dùng sau bao lâu? | Tài nguyên broker hoặc mọi lịch sử đều khỏe |

Consumer có thể chậm vì sink trong khi replica hoàn toàn khỏe. Broker replica có thể chậm trong khi một consumer đang đọc cache vẫn chưa tăng lag rõ. Một pipeline capture có lag gần 0 nhưng các model dbt chưa chạy vẫn làm sản phẩm cũ.

Đừng chọn hành động chỉ từ từ khóa lag. Cần xác định ranh giới, scope và unit của metric đang báo động.

## 4. Đo thời gian mà không tạo kết luận sai

### 4.1. Độ trễ của event đã hoàn tất

Với một event có identity và timestamp có nghĩa, có thể đo source commit → durable raw, raw → apply hoặc source → publication. Cần đồng hồ đủ tin cậy và định nghĩa mốc nhất quán.

Phân bố p50/p95/p99 hữu ích, nhưng chỉ trên event đã hoàn tất có thể bỏ qua phần đang mắc kẹt. Đặt cạnh oldest pending age và số/phạm vi chưa hoàn tất.

Không cộng p99 các chặng rồi gọi là p99 đầu cuối chính xác. Đo đầu cuối bằng cùng event hoặc phương pháp quan sát tương ứng.

### 4.2. Tuổi event nghiệp vụ cuối không tự là lag

Nếu nguồn không có nghiệp vụ trong ba giờ, timestamp bản ghi cuối có thể cũ ba giờ dù consumer đã bắt kịp hoàn toàn. Cần head nguồn/điều kiện không backlog cùng tính sống của tuyến để phân biệt.

Một heartbeat có thể giúp quan sát một phạm vi theo cách nó được đưa qua tuyến. Nó không tự chứng minh mọi bảng/partition đã đầy đủ nếu thiết kế không bảo đảm điều đó.

### 4.3. Event time khác source commit time

Một event có thời gian nghiệp vụ hôm qua nhưng được nguồn xác nhận hôm nay có thể là dữ liệu nhập muộn hoặc hồi tố, không phải broker chậm một ngày.

Đo transmission/processing lag và đo mức muộn nghiệp vụ cần hai định nghĩa. Nếu timestamp tương lai hoặc clock skew làm lag âm, cần xử lý chất lượng thời gian thay vì ép số âm thành 0 rồi tô xanh.

### 4.4. Dự báo theo thời gian cần giả định

Chia backlog cho một tốc độ có thể cho ước lượng thời gian, nhưng phải biết đang tính gì. B/mu có thể là thời gian phục vụ số việc trước một event trong mô hình FIFO, còn bắt kịp khi nguồn tiếp tục phát cần xét mu - lambda.

Dự báo không phải timestamp quan sát thực. Ghi cửa sổ đo tốc độ, giả định tải và độ tin cậy của số liệu để người vận hành không xem nó như một cam kết chắc chắn.

## 5. Bộ dữ liệu tải giả định có một partition nóng

### 5.1. Cấu hình mô hình

Có topic `orders.events.demo` với bốn partition, group `order_projection_demo` và bốn worker active, mỗi worker xử lý một partition. Mỗi event có chi phí tương đương, payload trung bình 2 KiB. Trong mô hình, mỗi vị trí ứng với một event logic và không có duplicate, filter, abort hoặc khoảng offset đặc biệt.

Đầu ra được tính hoàn tất khi sink đã áp đúng và frontier đủ điều kiện tiến theo hợp đồng. Tốc độ trong bảng là năng lực bền vững giả định của từng tuyến ở cấu hình hiện tại, không tự chuyển phần dư giữa worker.

| Partition | Tải mới lambda, event/giây | Năng lực hoàn tất mu, event/giây | Backlog đầu kỳ |
|---|---:|---:|---:|
| P0 | 1200 | 800 | 240000 |
| P1 | 400 | 600 | 0 |
| P2 | 400 | 600 | 0 |
| P3 | 400 | 600 | 0 |

Giả định tốc độ không đổi trong 600 giây, dữ liệu còn đủ retained, không có thời gian khởi động/rebalance hoặc lỗi ghi. Những con số là dữ kiện học tập, không phải thông số của broker thật.

### 5.2. Tổng năng lực nhìn tốt nhưng không dùng thay cho từng partition

Tổng tải mới là 2400 event/giây. Tổng các năng lực danh nghĩa là 2600, nhưng P0 vẫn nhận 1200 và chỉ hoàn tất 800.

Các partition khác không có backlog, nên throughput thực của chúng chỉ cần 400 mỗi nơi. Tổng completion thực theo mô hình là `800 + 400 + 400 + 400 = 2000 event/giây`, không phải 2600.

Phần năng lực nhàn ở P1–P3 không tự xử lý thay P0 khi quyền sở hữu, key và cách phân chia công việc giữ nguyên.

### 5.3. Backlog sau mười phút

P0 tăng:

```text
1200 - 800 = 400 event/giây
400 × 600 = 240000 event trong 600 giây
```

Vì ban đầu đã có 240000, cuối kỳ P0 có 480000 event pending. Các partition khác vẫn có thể ở 0 trong mô hình.

| Partition | Backlog t = 0 | Backlog t = 600 giây |
|---|---:|---:|
| P0 | 240000 | 480000 |
| P1 | 0 | 0 |
| P2 | 0 | 0 |
| P3 | 0 | 0 |

Tổng tăng 240000, khớp chênh input - completion toàn tuyến là 400/giây. Đây là mất cân bằng làm tồn đọng, dù tổng năng lực lý thuyết lớn hơn tổng tải.

### 5.4. Dung lượng payload và giới hạn suy luận

Với 2 KiB/event, backlog P0 cuối kỳ tương ứng:

```text
480000 × 2048 = 983040000 byte = 937,5 MiB payload
```

Đây không phải RAM cần cho worker hay tổng disk broker. Chưa tính compression, metadata, replica, index, bản sao raw và các phần dữ liệu đã đọc nhưng chưa commit.

Không lấy 937,5 MiB rồi so với một disk free khác lớp để kết luận còn chính xác bao nhiêu phút an toàn.

### 5.5. Nhánh khắc phục bằng tăng năng lực P0

Giả sử sau điều tra đã chứng minh nút thắt ở consumer P0, và một thay đổi thực sự đưa mu của P0 lên 1600 event/giây trong khi broker/sink/ordering vẫn đáp ứng. Đây là nhánh giả định sau t = 600, không phải mặc định thêm worker sẽ đạt được.

Tải P0 vẫn 1200, nên khả năng thu hẹp là 400/giây. Với backlog 480000:

```text
T_catch_up = 480000 / (1600 - 1200) = 1200 giây = 20 phút
```

Nếu chỉ đưa mu lên 1200 thì backlog đứng yên trong mô hình. Nếu dưới 1200 thì vẫn tăng. Cần đo năng lực hoàn tất thật sau thay đổi để cập nhật dự báo.
## 6. Phân biệt các loại mất cân bằng

### 6.1. Lệch dữ liệu theo key/partition

Một key nóng hoặc thuật toán ánh xạ có thể đưa nhiều record/byte vào một partition. Nếu yêu cầu cùng key nằm trong một miền thứ tự, thêm consumer không tự chia key đó ra nhiều phần.

Cần xem rate theo partition và phân bố key ở nơi điều tra phù hợp. Số key nhiều không tự bảo đảm tải đều: một key có thể chiếm phần lớn dữ liệu.

Tăng partition có thể giảm va chạm giữa nhiều key, nhưng một key vẫn được định tuyến vào một partition thì giới hạn của chính key đó chưa tự biến mất. Đổi key cần bảo vệ semantics và cutover.

### 6.2. Lệch chi phí xử lý

Hai partition nhận cùng số event có thể dùng tài nguyên khác nhau nếu record lớn, transaction phức tạp, join nhiều hoặc sink conflict nhiều. Count rate đều không đủ kết luận công việc đều.

So record rate, byte rate, processing time, retry và commit latency. Nếu có mô hình đơn vị công việc quy đổi, nêu rõ cách tính và giới hạn của nó.

### 6.3. Lệch assignment consumer

Một worker có thể được giao nhiều partition nặng hơn worker khác. Cùng số partition cũng chưa bảo đảm cân bằng nếu chi phí khác nhau.

Xem assignment thực tại thời điểm đo, tài nguyên của instance, batch đang bay và lifecycle/rebalance. Một worker vừa nhận partition có thể đang tải state hoặc đọc lại, khác với trạng thái ổn định.

Nếu assignment/engine cho phép cải thiện, cần thay theo cách được hỗ trợ và đo tác động. Không để việc rebalance liên tục tạo thêm thời gian đứng hoặc duplicate ngoài hợp đồng.

### 6.4. Lệch placement/tài nguyên broker

Ở nền tảng có leader/owner và replica, các partition nặng có thể tập trung ở một broker hoặc một thiết bị. Group assignment đều không tự làm broker placement đều.

Theo dõi tải và role thực theo broker, disk/interface và partition. CPU trung bình toàn cluster có thể thấp trong khi một disk hoặc broker đang bão hòa.

Việc di chuyển/rebuild replica cũng có thể tiêu thụ I/O và network. Một thay đổi để cân bằng cần có headroom và quy trình hỗ trợ, không chỉ đếm số partition rồi chuyển hàng loạt.

### 6.5. Chỉ số phân bố giúp tìm chỗ cần xem

Có thể dùng max, median, percentile, tỷ trọng hoặc tỷ số max/mean theo cùng unit và scope. Trong bộ tải, input mean là 600 event/giây/partition, max là 1200, tỷ số là 2.

Tỷ số đó cho biết phân bố, không tự nói một partition đã quá tải. Cần so với năng lực và mục tiêu tương ứng. Nếu mean bằng 0 hoặc metric thiếu partition, không tự tạo một tỷ số có nghĩa.

## 7. Nhận diện broker quá tải bằng nhiều tín hiệu

### 7.1. Quan sát hành vi request trước khi chỉ nhìn CPU

Broker quá tải có thể thể hiện qua request latency tăng, request chờ, timeout, throttle/quota hoặc tốc độ phục vụ không theo kịp nhu cầu. Cần tách loại request và chiều producer/consumer nếu nền tảng cung cấp.

CPU cao có thể là nguyên nhân hoặc hệ quả, nhưng CPU thấp không loại trừ bão hòa disk, network, lock hoặc giới hạn quota. Nguồn metric phải có định nghĩa và thời điểm đo rõ.

### 7.2. Các nhóm tài nguyên

| Nhóm | Tín hiệu cần xem | Câu hỏi điều tra |
|---|---|---|
| CPU/thread | Utilization, thời gian phục vụ, queue theo cơ chế broker | Có thiếu compute/thread hoặc tác vụ nền cạnh tranh không? |
| Memory/cache/runtime | Pressure, pause, cache behavior, lỗi cấp phát theo công cụ | Có mất ổn định hoặc đọc phải đường chậm hơn không? |
| Disk capacity | Free/used theo thiết bị, tốc độ tăng, retention | Có sắp hết vùng giữ log hoặc không dọn được không? |
| Disk I/O | Latency, throughput, queue/saturation theo thiết bị | Có một disk hoặc workload nền đang giới hạn không? |
| Network | Bytes, request, lỗi/retransmit/limit nếu có | Ingress, egress, replication hay quota đang chạm giới hạn? |
| Internal replication | Replica progress, trạng thái bản sao theo nền tảng | Có rủi ro độ bền hoặc giảm khả năng phục vụ không? |
| Request/quota | Latency, queue, timeout, throttled time | Đang thiếu năng lực thật hay bị ngân sách cấu hình chặn? |
| Storage maintenance | Rebuild, relocation, cleanup/compaction nếu có | Tác vụ nền có tranh tài nguyên hoặc giữ thêm dung lượng không? |

Không áp tên metric hoặc ngưỡng của một sản phẩm sang mọi broker. Ánh xạ từ câu hỏi điều tra tới số đo được nền tảng hỗ trợ.

### 7.3. Replica lag khác consumer lag

Replica chậm có thể ảnh hưởng khả năng xác nhận hoặc độ bền theo cấu hình, nhưng nó không cho biết một consumer đã ghi warehouse tới đâu. Cần dashboard/cảnh báo có tên rõ để không xử lý nhầm owner.

Ngược lại, consumer sink chậm có thể làm lag tăng mà broker vẫn phục vụ request bình thường. Thêm broker trong tình huống đó có thể không làm apply nhanh hơn.

### 7.4. Quan sát nhiều group/producer giúp khoanh vùng

Nếu một group chậm còn group khác đọc cùng phạm vi bình thường, cần ưu tiên xem worker, sink, quota/phạm vi của group đó. Nếu nhiều group cùng chậm ở một partition và produce/fetch latency liên quan cũng tăng, giả thuyết broker/partition cần được kiểm tra.

Đây là bằng chứng khoanh vùng, không phải kết luận tuyệt đối: các group có thể đọc vị trí khác nhau, cache khác nhau, cùng chịu một sink ngoài hoặc có quota riêng. Luôn kiểm tra tài nguyên và cấu hình thực.

## 8. Mô hình byte để hiểu tải broker

### 8.1. Kịch bản độc lập

Xét một mô hình khác, không cộng vào bộ partition nóng ở mục 5:

```text
6000 event logic mới/giây
Payload mỗi event là 2 KiB
Broker giữ 3 bản payload theo giả định replication của mô hình
Có 2 group độc lập, mỗi group đọc đủ toàn bộ event ở cùng tốc độ
Không có retry, nén, metadata, index hoặc traffic phục hồi trong phép tính
```

Đây chỉ là tính payload theo giả định. Nó không dự báo disk/NIC/chi phí hạ tầng thực tế.

### 8.2. Input payload

```text
6000 × 2048 = 12288000 byte/giây
= 11,71875 MiB/giây
```

Đây là lượng payload mới từ producer. Không gọi nó là toàn bộ network broker.

### 8.3. Lưu bản sao và lưu lượng đọc

Ba bản payload trong mô hình tạo lượng ghi payload tổng các bản sao ở cỡ:

```text
3 × 11,71875 = 35,15625 MiB/giây
```

Hai group mỗi nơi đọc đủ tạo client egress payload:

```text
2 × 11,71875 = 23,4375 MiB/giây
```

Nếu tính hai lần chuyển tới hai replica bổ sung theo giả định, payload transfer nội bộ là 23,4375 MiB/giây. Đếm byte qua hai đầu interface có thể có quy tắc khác; không cộng các chỉ số mạng khác semantics rồi so trực tiếp với một giới hạn NIC.

Số record giao cho hai group có thể là 12000/giây trong khi event mới chỉ là 6000/giây. Đây là hai workload đọc độc lập, không tự là duplicate nghiệp vụ của nguồn.

### 8.4. Những phần làm tải thật khác mô hình

Nén, protocol overhead, batch size, ACK, retry, transaction metadata, index, cache, rebuild/relocation và lịch tác vụ đều có thể thay đổi lượng I/O/network và latency.

Producer idempotent có thể tránh một số bản sao log do retry nhưng request thử lại vẫn có thể dùng tài nguyên. Transaction abort có thể không thành output committed mà vẫn đã tạo công việc nội bộ theo nền tảng.

Mô hình payload giúp đặt câu hỏi đúng. Chọn cấu hình hạ tầng cần số đo ở lớp tài nguyên thật và kịch bản tải/khôi phục đã xác minh.

## 9. Thiết kế dashboard theo các lớp điều tra

### 9.1. Lớp sản phẩm

Hiển thị scope đã công bố, độ mới/độ trễ đầu cuối, pending và chất lượng dữ liệu liên quan. Người xem cần biết sản phẩm có dùng được tới phạm vi nào, không chỉ consumer nào RUNNING.

Nếu lag group chỉ đại diện capture, ghi rõ và đặt cạnh apply/publication. Không dùng màu xanh của capture lag để thay điều kiện đủ của model downstream.

### 9.2. Lớp group và partition

Giữ một bảng hoặc heatmap theo topic/partition/group với head, committed/applied boundary theo khả năng có, lag unit rõ, slope, oldest pending, input/completion rate và assignment.

Có tổng để nhìn quy mô, max/percentile để thấy lệch và drill-down để tìm partition chặn. Một đường average duy nhất có thể làm ba partition bằng 0 che một partition đang tăng nhanh.

Theo dõi số partition mong đợi và số có mẫu hợp lệ. Nếu P0 mất metric, tổng của P1–P3 bằng 0 không được coi là toàn topic lag 0.

### 9.3. Lớp broker và tài nguyên

Hiển thị request latency/queue, bytes, throttle, errors, disk/network/CPU/memory cùng role/placement của partition theo nền tảng.

Đặt sự kiện rollout, rebalance, quota, thay key/partition, reset, restore, backfill và tác vụ bảo trì cạnh timeline. Nếu không, một thay đổi scope có thể bị đọc nhầm thành consumer vừa bắt kịp.

### 9.4. Độ mới và nguồn của metric

Mỗi phép đo cần timestamp/cửa sổ tính rate. Một lag cũ 30 phút khác một lag mới lấy cách đây vài giây, dù cùng giá trị.

Counter reset, topic tạo lại hoặc group đổi tên cần được xử lý theo cơ chế hệ thống đo. Rate âm hoặc lag biến mất không tự là tiến độ hợp lệ.

Thông tin chưa biết cần được hiển thị là chưa biết. Không thay missing bằng 0 để giữ dashboard đẹp.

## 10. Cảnh báo theo tác động và thời gian phản ứng

### 10.1. Ba câu hỏi ưu tiên

Một cảnh báo nên giúp trả lời:

```text
Dữ liệu nào/sản phẩm nào bị ảnh hưởng?
Giới hạn nào sẽ chạm trước nếu trạng thái tiếp diễn?
Owner có hành động gì trong khoảng thời gian còn lại?
```

Không chọn ngưỡng lag count chung cho tất cả topic có payload, tốc độ và mục tiêu khác nhau. Một nghìn event có thể là vài mili giây hoặc nhiều giờ công việc tùy workload.

### 10.2. Nhóm cảnh báo nên tách

| Nhóm | Ví dụ điều kiện cần xem xét | Owner/hành động hướng tới |
|---|---|---|
| Freshness | Phần pending hoặc đầu ra vượt mục tiêu | Pipeline/sản phẩm tìm chặng bị chậm |
| Không bắt kịp | Backlog tăng bền vững, completion không vượt tải mới | Nhóm xử lý/capacity sửa nút thắt |
| Retention/capacity | Vị trí cần sắp ngoài đường giữ hoặc disk headroom giảm | Broker/nguồn/pipeline bảo vệ replay và tài nguyên |
| Broker service | Request latency/timeout/queue tăng cùng saturation | Broker/platform kiểm tra tài nguyên và workload |
| Replication/durability | Bản sao/trạng thái bảo đảm suy giảm theo nền tảng | Broker/platform xử lý khả năng chịu lỗi |
| Ownership/liveness | Rebalance lặp, consumer dừng, assignment bất thường | Pipeline/engine kiểm tra lifecycle và lỗi |
| Observability | Mẫu đo cũ/thiếu scope hoặc exporter lỗi | Nhóm quan sát phục hồi khả năng biết trạng thái |

Các nhóm có thể cùng kích hoạt trong một sự cố. Correlation giúp giảm thông báo trùng nhưng không được che một rủi ro tài nguyên đang tới nhanh.

### 10.3. Mức và xu hướng cần đi cùng nhau

Lag cao nhưng đang giảm ổn định khác lag còn nhỏ nhưng tăng nhanh khi headroom rất ngắn. Theo dõi slope trong cửa sổ phù hợp, đồng thời có điều kiện bảo vệ giới hạn cứng sắp chạm.

Hysteresis hoặc thời gian xác nhận có thể giảm bật/tắt do dao động. Tuy nhiên, kéo dài xác nhận quá mức có thể làm mất thời gian ứng phó. Ngưỡng phải xét phát hiện, phân công, chẩn đoán, sửa và kiểm chứng.

### 10.4. Nội dung cảnh báo cần có căn cứ

Nên ghi scope, stage, unit lag, thời điểm mẫu, tốc độ tăng, partition lớn nhất, headroom cùng giả định dự báo, owner và runbook.

Nếu không biết retention thực hoặc thiếu một partition, nói rõ độ tin cậy suy giảm. Không xuất một “thời gian còn lại” chính xác giả từ dữ kiện không đủ.

## 11. Ma trận khoanh vùng nguyên nhân

| Biểu hiện | Giả thuyết cần kiểm tra | Bằng chứng thêm |
|---|---|---|
| Một group chậm, group khác tương đối bình thường | Worker/sink/quota riêng hoặc vị trí đọc khác | Assignment, resource, sink commit, fetch profile và scope |
| Một partition lag tăng, các partition khác thấp | Key skew, record đắt, owner chậm hoặc broker placement | Rate/byte/key distribution, processing time, broker liên quan |
| Nhiều group cùng chậm, producer/fetch latency tăng | Broker hoặc tài nguyên dùng chung bị giới hạn | Request queue, disk/network, quota, thay đổi tải |
| Group input giảm nhưng upstream lag tăng | Backpressure hoặc rate limit đang chặn | Pause, credit, queue/in-flight và sink latency |
| Đã apply nhưng committed lag vẫn cao | Commit/frontier bị chặn hoặc lỗi | Completed-but-uncommitted, pending hole, commit errors |
| Lag về 0 sau reset nhưng đối soát sai | Phạm vi bị bỏ hoặc cursor đổi nghĩa | Reset log, raw, source cutoff và dữ liệu đích |
| CPU cluster thấp nhưng latency cao | Disk/network/quota/lock hoặc một broker nóng | Metric theo broker/device/request, không chỉ average |
| Replica lag tăng, consumer lag chưa rõ | Internal replication có vấn đề riêng | Trạng thái bản sao, write/ACK latency và tài nguyên |
| Lag âm/nhảy bất thường | Timestamp, reset, generation hoặc unit sai | Identity, clock, counter lifecycle, cách tính metric |
| Tổng lag thấp nhưng thiếu mẫu của partition nóng | Mất quan sát che backlog | Expected/observed scope, exporter/API/permission errors |

Mỗi hàng là hướng điều tra, không phải một kết luận tự động. Cần kiểm tra giả thuyết bằng dữ kiện đúng scope và thời điểm.

## 12. Quy trình điều tra một sự cố lag tăng

### 12.1. Xác nhận sự cố và phạm vi

Kiểm tra sản phẩm bị chậm, group/topic/partition liên quan và metric có mới không. Xác định lag dựa trên fetched, committed, raw hay apply.

Ghi lại timeline trước khi thay cấu hình. So với deployment, schema, key mapping, quota, backfill, restore hoặc thay broker placement gần thời điểm phát sinh.

### 12.2. Tìm ranh giới ngừng tiến

So offered/input, fetch, durable raw, compute completion, sink commit và publication theo khả năng quan sát. Nếu capture vẫn nhanh nhưng sink đứng, ưu tiên điều tra apply thay vì tăng broker theo lag sản phẩm.

Nếu client fetch chậm cùng request latency broker tăng, kiểm tra broker/network/quota. Nếu task compute chậm trong khi broker phục vụ bình thường, xem tài nguyên, skew, transaction lớn hoặc lỗi record.

### 12.3. Drill-down tới partition, owner và broker

Tìm partition có slope/oldest pending lớn nhất, xem worker sở hữu và broker/device phục vụ nó theo nền tảng. Xác định là input lớn, xử lý đắt, commit chặn hay nguồn phục vụ chậm.

Không chỉ đếm partition trên worker hoặc broker. So tải có trọng số phù hợp và state cần tải lại khi assignment đổi.

### 12.4. Kiểm tra đường giữ backlog

Xác định dữ liệu đang chờ ở broker, raw hay RAM và phần nào được ACK/checkpoint bảo vệ. Theo dõi vị trí đầu còn đọc được, headroom dung lượng/thời gian và tốc độ backlog.

Nếu đã có gap, không xử lý như một hàng đợi chỉ cần chạy nhanh hơn. Cần quy trình phục hồi dữ liệu có phạm vi và evidence riêng.
## 13. Chọn hành động theo nút thắt đã có bằng chứng

### 13.1. Consumer/sink chậm

Nếu profiler, commit latency và tài nguyên cho thấy compute/sink là giới hạn, có thể cần tối ưu xử lý, sửa query/write conflict, điều chỉnh batch hoặc tăng tài nguyên đúng chặng.

Tăng số consumer chỉ giúp khi có partition/phạm vi công việc để chia và downstream chịu được. Với mô hình bốn partition đã có bốn active owner, thêm bốn consumer không tự chia P0 thành nhiều miền đọc độc lập trong group.

Nếu sink đang quá tải, nhiều worker hơn còn có thể tăng request, retry và contention. Giới hạn concurrency/rate phù hợp để giữ hệ thống có kiểm soát trong lúc sửa nguyên nhân.

### 13.2. Key/partition skew

Kiểm tra key có đang gom phạm vi rộng hơn thứ tự thực sự cần không. Ví dụ key theo customer có thể tập trung nhiều order, trong khi nghiệp vụ chỉ cần thứ tự từng order; thay đổi có thể là một hướng thiết kế, nhưng phải xét state và consumer phụ thuộc.

Không thêm suffix ngẫu nhiên chỉ để phân tán rồi coi dữ liệu vẫn đúng. Nếu chia nhỏ một thực thể hoặc một phép tổng hợp, cần thuật toán hợp nhất/version và tiêu chí correctness phù hợp.

Thay key/partition mapping là thay hợp đồng định tuyến: có dữ liệu đang bay, producer cũ/mới và lịch sử ở vị trí cũ. Cần cutover, version cấu hình và đối soát theo phạm vi.

### 13.3. Assignment hoặc instance không đồng đều

Nếu một worker nhận tải nặng hơn, có thể cần điều chỉnh phân công theo khả năng công cụ, tối ưu state hoặc thay tài nguyên instance. Đo thời gian rebalance/tải state và ảnh hưởng lên lag trong quá trình chuyển.

Một assignment mới không tự dừng request sink của owner cũ. Ownership/fencing, idempotency và checkpoint phải chịu được giai đoạn đó.

Tránh liên tục thêm/bớt consumer theo một metric nhiễu khiến group không ổn định. Autoscaling cần nhìn backlog, slope, khả năng xử lý và thời gian khởi động, cùng ngân sách broker/sink.

### 13.4. Broker quá tải hoặc placement lệch

Nếu request queue, disk/network và phân bố role cho thấy giới hạn ở broker, xem workload cạnh tranh, quota, batch/compression theo khả năng client, tài nguyên và phân bố partition/replica.

Di chuyển hoặc tái tạo dữ liệu có thể tạo thêm traffic. Thực hiện qua cơ chế hỗ trợ với ngân sách tài nguyên và theo dõi tiến độ, thay vì chạy nhiều thao tác phục hồi cùng lúc khi disk/network đã chạm giới hạn.

Không tự giảm retention hoặc xóa dữ liệu để làm disk free nếu chưa biết consumer nào còn cần phần đó. Một thay đổi giảm áp lực hạ tầng có thể phá đường replay của sản phẩm.

### 13.5. Quota, retry và tác vụ nền

Nếu bị throttle theo ngân sách đã đặt, phân biệt nhu cầu hợp lệ tăng với client retry/cấu hình lỗi. Tăng quota có thể chỉ chuyển quá tải sang tài nguyên chung nếu nền tảng không còn headroom.

Retry cần backoff/ngân sách phù hợp và phân loại lỗi. Poison record không được giải quyết bằng retry vô hạn; giữ raw/reason và trạng thái pending để sửa/redrive.

Điều phối backfill, rebuild, tối ưu bảng hoặc bảo trì để không chiếm toàn bộ tài nguyên của luồng cần freshness. Khi dùng chung sink, group riêng chưa đủ cô lập tài nguyên.

## 14. Retention và headroom quyết định mức khẩn

### 14.1. Backlog lớn chỉ còn xử lý được khi còn dữ liệu

Lag là công việc chưa theo kịp; gap là một phần cần thiết không còn đọc được qua đường hiện tại hoặc chưa chứng minh có đủ. Không dùng cùng runbook “tăng worker” cho cả hai.

Xác minh vị trí cần tiếp tục so với phần còn truy cập qua giao thức nền tảng. Một khoảng offset không liên tiếp hoặc lỗi quyền không tự chứng minh gap; một checkpoint tồn tại cũng không tự chứng minh log còn retained.

### 14.2. Khoảng giữ thời gian và dung lượng là hai giới hạn

Nếu có chính sách thời gian hiệu lực đã được xác nhận, có thể dự báo khoảng còn lại khi không tiến từ tuổi phần sớm nhất còn cần. Nhưng cần giữ điều kiện: con trỏ đứng yên, chính sách không đổi và không có giới hạn khác đến sớm.

Với dung lượng, dự báo cơ bản theo một kịch bản tăng đều là:

```text
Thời gian tới ngưỡng dung lượng
  = dung lượng còn tới ngưỡng / tốc độ tăng ròng, khi tốc độ tăng ròng > 0
```

Tốc độ tăng phải là ở lớp disk đang xét, gồm tác động lưu bản sao/dọn/di chuyển theo số đo thực. Không lấy slope consumer lag nhân payload rồi mặc định bằng tốc độ disk tăng.

Ngưỡng vận hành có dự phòng khác giới hạn tài nguyên thật. Chạm ngưỡng cảnh báo không tự nghĩa đã mất dữ liệu; đó là thời điểm cần đủ thời gian hành động trước rủi ro.

### 14.3. Consumer bắt kịp chưa chắc giải phóng disk ngay

Cơ chế giữ dữ liệu có thể theo time/size, consumer state hoặc quy tắc khác tùy nền tảng. Đọc nhanh hơn không tự làm log vật lý được dọn ngay trong mọi broker.

Nếu consumer đã bắt kịp nhưng disk vẫn tăng, kiểm tra chính sách giữ, replica/rebuild, record mới, tác vụ nền và dữ liệu khác trên thiết bị. Không reset group để cố giải phóng một phần disk vốn không phụ thuộc group đó.

### 14.4. Backpressure chuyển nơi chờ

Khi giảm reader để bảo vệ sink, phần chưa đọc còn ở broker nếu retention cho phép. Queue RAM ổn định có thể đi cùng broker lag và tuổi dữ liệu tăng.

Nếu capture đã ACK vì raw durable, raw phải giữ đủ phần chưa apply. Việc dọn raw theo ngày ingest mà không biết pending có thể làm mất đường khôi phục đã dùng để biện minh cho ACK.

Cần headroom của mọi nơi giữ dữ liệu bắt buộc: broker, raw, state và sink theo kiến trúc. Một tầng khỏe không thay các tầng còn lại.

### 14.5. Khi đã xác nhận có gap

Tìm raw/broker trung gian/backup/export còn đủ payload, key, identity, schema và context. Nếu không, có thể cần snapshot/bootstrap nối log đúng giao thức.

Snapshot hiện tại có thể sửa current state nhưng không tự phục hồi mọi hành động lịch sử. Xác định phần nào dựng được, phần nào không và trạng thái sản phẩm tương ứng theo quyết định owner.

Không chuyển latest rồi coi catch-up thành công. Ghi cutover/gap, điều kiện công bố và kết quả đối soát để người dùng biết phạm vi dữ liệu có thể dùng.

## 15. Dự báo phục hồi và xác minh kết thúc sự cố

### 15.1. Tính bằng năng lực thu hẹp thực

Với một partition có backlog B, tốc độ mới lambda và completion mu ổn định, nếu mu > lambda:

```text
T_catch_up ≈ B / (mu - lambda)
```

Nếu mu = lambda, backlog không giảm; nếu mu < lambda, còn tăng. Với nhiều partition, phải xét từng nơi và các ràng buộc dùng chung, không lấy tổng năng lực dư làm bằng chứng mọi partition sẽ bắt kịp.

Dùng nhiều cửa sổ đo/kịch bản tải khi tốc độ biến động. Ghi giả định và cập nhật sau mỗi thay đổi; một dự báo từ mẫu rất ngắn có thể sai khi gặp transaction lớn hoặc workload nền.

### 15.2. Xem cả quá trình, không chỉ thời điểm cuối

Recovery có thể làm đọc/ghi/replication tăng mạnh. Một kế hoạch bắt kịp ở consumer nhưng làm broker hoặc raw chạm giới hạn giữa chừng chưa phải kế hoạch đủ.

Tính phần backlog sẽ tăng ở các chặng downstream, thời gian khởi động/rebalance, khả năng commit và retention. Khi nâng năng lực một chặng, nút thắt có thể chuyển sang chặng khác.

### 15.3. Lag giảm cần có lời giải thích

Lag có thể giảm do xử lý thành công, reset offset, đổi group, đổi scope, metric mất partition hoặc dữ liệu bị dọn. Chỉ một đường biểu đồ đi xuống không phân biệt được các trường hợp này.

Đối chiếu counters/positions đúng namespace, event/commit evidence, cấu hình và log vận hành. Nếu lag giảm nhưng source key/version/delete ở đích sai, sự cố dữ liệu chưa được xử lý.

### 15.4. Điều kiện kết thúc theo sản phẩm

Một bộ điều kiện cần phù hợp phạm vi có thể gồm:

- Backlog và oldest pending trở về mức được chấp nhận, không có khoảng thiếu bị che.
- Đường replay còn hợp lệ hoặc recovery/bootstrap đã hoàn tất có kiểm chứng.
- Key/version/operation và các giá trị quan trọng khớp cutoff đã chọn.
- Broker/consumer/sink có headroom và khả năng giữ ổn định khi tải mới tiếp tục.
- Các model, kiểm tra và phiên bản công bố downstream đạt điều kiện sử dụng.
- Metric đủ mới và scope bắt buộc được quan sát đầy đủ.

Không bắt buộc mọi topic lúc nào cũng lag bằng 0 nếu sản phẩm thiết kế theo lô hoặc chấp nhận một độ trễ. Điều kiện cần dựa trên hợp đồng, tính đầy đủ và rủi ro thực.

## 16. Spark, dbt, lakehouse và DataOps

### 16.1. Spark và tiến độ theo batch/state

Engine như Spark có thể xuất input/progress/batch/checkpoint metrics riêng. Cần ánh xạ chúng với broker fetch/commit và sink apply trong chế độ triển khai thực tế.

Một batch có input rate thấp có thể đang bị backpressure hoặc chờ sink; không suy nguồn hết tải. Một batch duration cao có thể thuộc compute, I/O, checkpoint hoặc commit, nên cần phân rã bằng dữ kiện.

Khi thay mức song song hoặc checkpoint, dùng cơ chế hỗ trợ và kiểm chứng semantics. Không sửa một số offset trong state nội bộ để làm lag biến mất.

### 16.2. Lakehouse và broker cùng có tài nguyên riêng

Consumer ghi lakehouse có thể chậm do commit conflict, transaction lớn, file layout, tác vụ tối ưu hoặc catalog/engine theo cấu hình. Broker vẫn phục vụ bình thường trong khi apply lag tăng.

Ghi qua giao thức bảng/engine/catalog tương thích, giữ operation/version/identity cần để replay không nhân hoặc hạ trạng thái. Không đi tắt qua tệp nền để làm nhanh mà bỏ metadata delete/update của bảng.

Nếu nhiều group/job ghi chung bảng, phối hợp scope và ngân sách. Group tách biệt không tự tạo isolated sink hoặc transaction nhiều bảng.

### 16.3. dbt và độ mới sau tiếp nhận

Một model dbt có thể còn chờ lịch, dependency hoặc kiểm tra dù consumer capture đã bắt kịp. Theo dõi input scope, run state và publication scope thay vì dùng lag broker làm cờ hoàn tất mọi model.

Model incremental cần nhận correction/redrive và cập nhật ở thời điểm nghiệp vụ cũ. Nếu chỉ lọc business timestamp lớn hơn lần chạy trước, phần vừa được phục hồi có thể tiếp tục bị bỏ.

Đầu ra dựa trên ảnh current hoặc aggregate revision cũng cần semantics phù hợp; không append mọi ảnh rồi SUM như các event độc lập.

### 16.4. DataOps nối giám sát với trách nhiệm

Ghi owner broker, producer, consumer, raw, sink và sản phẩm. Cảnh báo phải có đường chuyển tới nhóm có thể tác động nút thắt, kèm scope và bằng chứng.

Quản lý contract/key/partition mapping, group/checkpoint identity, retention, quota, runbook và kế hoạch capacity/recovery. Đặt phiên bản cấu hình cạnh số đo để giải thích thay đổi hành vi.

Lineage nối dữ liệu công bố với source/raw/commit và rule version giúp xác minh một lần lag về 0 là xử lý đủ hay đổi phạm vi. Giữ timeline, kết quả đối soát và phần chưa đủ sau mỗi sự cố.

## 17. Tình huống nghiệm thu hệ thống quan sát

Các ca bên dưới là thiết kế kiểm tra, không phải kết quả đã chạy. Dùng dữ liệu và tài nguyên thử có phạm vi rõ, không cố làm đầy broker/nguồn đang phục vụ người dùng.

| Ca độc lập | Bằng chứng cần có |
|---|---|
| Nguồn im lặng, consumer đã bắt kịp | Không báo lag chỉ vì timestamp nghiệp vụ cuối cũ |
| Dừng một consumer | Lag/oldest pending và ownership phản ánh đúng partition bị ảnh hưởng |
| Một key nóng | Metric tổng không che partition có slope dương |
| Record count đều nhưng kích thước/chi phí lệch | Byte/time metrics phát hiện được dạng lệch khác count |
| Sink chậm, broker còn khỏe | Khoanh vùng apply/backpressure thay vì kết luận broker quá tải |
| Broker service chậm trong môi trường thử | Request/resource metrics liên kết với ảnh hưởng producer/consumer |
| Replica chậm theo cơ chế thử hỗ trợ | Phân biệt internal replication với consumer lag và owner liên quan |
| Commit frontier bị một record chặn | Không gọi toàn khoảng committed lag là công việc chưa tính |
| Exporter mất P0 hoặc sample cũ | Dashboard/cảnh báo thể hiện thiếu scope, không thay bằng lag 0 |
| Counter reset/đổi group | Slope/giảm lag không bị đọc nhầm thành catch-up |
| Rebalance và writer đang bay | Ownership/duplicate handling cùng progress được kiểm chứng |
| Live cùng backfill | Broker/sink budgets và freshness phản ánh cạnh tranh tài nguyên |
| Hết retention cần đọc | Phát hiện gap và chuyển recovery, không tự nhảy latest |
| Restore hoặc replay dữ liệu | Đối soát key/version/operation đạt cutoff trước khi công bố |

Với bộ tải mục 5, kỳ vọng P0 tăng từ 240000 lên 480000 trong 600 giây, các partition khác có thể giữ 0 và tổng completion thực là 2000/giây theo giả định. Sau nhánh nâng P0 lên 1600, mô hình cần 1200 giây để bắt kịp khi tải mới vẫn 1200.

Các phép thử cần trạng thái đầu, mốc đo, thao tác, kỳ vọng và cách khôi phục môi trường. Kiểm thử hữu hạn không thay bảo đảm nền tảng hoặc chứng minh mọi lịch lỗi/đồng thời đều an toàn.

## 18. Bài tập tự kiểm tra

### Bài 1: Hiểu metric lag

Một group báo lag 0 theo checkpoint capture sau khi raw đã bền vững, nhưng applier còn pending và model tổng hợp chưa chạy. Có thể kết luận sản phẩm mới đầy đủ không?

Vì sao lag theo committed offset có thể bao gồm cả record đã được sink xử lý? Có nên cộng broker lag với mọi queue depth không?

### Bài 2: Partition nóng

Dùng bảng mục 5, tính tổng offered rate, tổng năng lực danh nghĩa và throughput hoàn tất thực theo mô hình. Vì sao vẫn có backlog dù tổng năng lực danh nghĩa lớn hơn offered rate?

Sau 600 giây, P0 có bao nhiêu event pending? Payload tương đương là bao nhiêu MiB và vì sao đó không là tổng disk broker?

### Bài 3: Thời gian bắt kịp

Sau mười phút, P0 có backlog 480000; năng lực được nâng thật lên 1600, tải mới giữ 1200. Cần bao lâu để bắt kịp? Nếu chỉ nâng lên 1200 thì sao?

Tại sao `480000 / 1600` không phải thời gian bắt kịp trong bài toán này?

### Bài 4: Broker traffic

Dùng mô hình độc lập 6000 event/giây, 2 KiB/event, ba bản payload, hai group đọc đầy đủ. Tính input payload, tổng ghi payload các bản sao và client egress payload theo MiB/giây.

Hai group nhận tổng 12000 record/giây có nghĩa nguồn tạo 12000 event nghiệp vụ mới không? Vì sao không dùng các số này làm ngay thông số NIC/disk yêu cầu?

### Bài 5: Khoanh vùng

Một group tăng lag, group khác đọc tương đối bình thường; broker request latency thấp, sink commit của group chậm tăng mạnh. Giả thuyết nào cần ưu tiên kiểm tra?

Một tình huống khác có nhiều group cùng chậm, produce/fetch latency tăng và một disk broker bão hòa. Có nên chỉ tăng consumer không? Cần thêm bằng chứng gì?

### Bài 6: Scope và dữ liệu đo

P0 đang nóng nhưng exporter mất metric P0. Dashboard chỉ cộng P1–P3 và hiện tổng lag 0. Trạng thái nào nên được thể hiện?

Nếu nguồn không phát nghiệp vụ trong ba giờ, `now - timestamp bản ghi cuối` có tự là consumer lag ba giờ không? Cần quan sát gì khác?

### Bài 7: Hành động và kết thúc sự cố

Lag giảm về 0 ngay sau reset latest, raw không đủ đoạn bị bỏ và chưa có đối soát. Có thể kết thúc sự cố không?

Tăng consumer hoặc thêm partition có tự giải quyết một key vẫn phải nằm trong một miền thứ tự không? Trước khi đổi key/retention hoặc di chuyển replica cần xét những phạm vi nào?

## 19. Gợi ý tự đối chiếu

**Bài 1:** Không. Capture lag chỉ bảo vệ ranh giới raw theo hợp đồng; apply và publication còn cần điều kiện riêng. Record đã apply nhưng chưa commit hoặc nằm sau một khoảng pending vẫn có thể ở committed lag. Queue/in-flight/committed lag có thể chồng nhau nên không cộng tùy ý; cần định nghĩa tập hoặc đối soát input - completion cùng scope.

**Bài 2:** Offered là 2400/giây; tổng năng lực danh nghĩa 2600; completion thực trong mô hình là 2000 vì P0 chỉ 800 còn ba partition không backlog chỉ cần 400 mỗi nơi. Dư công suất ở nơi khác không tự xử lý P0. Backlog P0 cuối là 480000, tương đương 937,5 MiB payload. Chưa có compression/replica/metadata/index và nhiều phần lưu khác nên không là disk broker hoặc RAM worker.

**Bài 3:** Phần thu hẹp là `1600 - 1200 = 400 event/giây`, cần `480000 / 400 = 1200 giây`, tức 20 phút. Nâng tới đúng 1200 chỉ giữ backlog đứng yên trong mô hình. Chia cho 1600 bỏ qua input mới tiếp tục tới; nó không trả lời thời gian toàn phần tồn đọng bắt kịp khi nguồn vẫn hoạt động.

**Bài 4:** Input payload là 11,71875 MiB/giây. Ba bản ghi payload tổng khoảng 35,15625 MiB/giây; hai group client egress khoảng 23,4375 MiB/giây. Nguồn vẫn có 6000 event mới; 12000 là hai workload giao nhận đọc. Mô hình bỏ compression, protocol, retry, metadata, cache, phục hồi và cách đếm interface/device, nên cần số đo tài nguyên thật để chọn cấu hình.

**Bài 5:** Ưu tiên xem sink/worker/quota/phạm vi riêng của group chậm, đồng thời xác minh vị trí đọc và cấu hình. Ở tình huống nhiều group cùng chậm với disk bão hòa, broker/tài nguyên dùng chung là giả thuyết mạnh cần kiểm chứng; chỉ tăng consumer có thể thêm tải. Cần request queue, device I/O/capacity, role/placement, quota, traffic và thay đổi gần sự cố cùng dữ kiện sink/consumer để kết luận.

**Bài 6:** Tổng không đầy đủ/không biết trạng thái toàn scope, kèm expected/observed partition và sample age, thay vì lag 0 xanh. Nguồn im lặng làm tuổi bản ghi cuối tăng nhưng không tự chứng minh backlog. Cần head nguồn đã quan sát, consumer frontier, điều kiện có/không backlog, tính sống tuyến và độ mới metric.

**Bài 7:** Không đủ bằng chứng. Reset latest thay phạm vi và có thể bỏ event cần; phải ghi gap, tìm đường recovery/giới hạn dữ liệu và đối soát trước công bố. Thêm worker/partition không tự chia key còn bắt buộc một miền thứ tự. Cần xét contract/key/version/state, dữ liệu đang bay, ownership, retention/replay của các group, tài nguyên broker/sink và tác động di chuyển/cutover.

## 20. Ghi nhớ

Consumer lag, partition imbalance và broker overload là ba lớp quan sát liên quan nhưng không thay thế nhau. Giữ rõ scope, đơn vị, frontier và tuổi số đo; drill-down theo partition/owner/broker trước khi chọn hành động.

Một biểu đồ lag giảm chỉ có ý nghĩa khi đường giữ dữ liệu còn đủ và hiệu ứng đích được xác minh. Phục hồi cần cả năng lực thu hẹp backlog, headroom trong quá trình xử lý và điều kiện dữ liệu/công bố của sản phẩm.
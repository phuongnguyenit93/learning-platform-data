# JVM heap, garbage collection và bộ nhớ ngoài heap

Elasticsearch chạy trên JVM, nhưng bộ nhớ mà một node sử dụng lớn hơn nhiều so với Java heap. Heap chứa các object Java như metadata cluster, cấu trúc phục vụ indexing và search, cache, trạng thái request và kết quả trung gian. Ngoài heap còn có direct buffer, thread stack, metaspace, code cache, vùng nhớ native và bộ nhớ hệ điều hành dùng làm page cache cho các file Lucene.

Khi chỉ nhìn vào `heap.percent`, quản trị viên có thể bỏ sót nguyên nhân gây thiếu RAM hoặc OOM. Một node có heap còn thấp vẫn có thể bị hệ điều hành kết thúc vì tổng RSS vượt giới hạn container; ngược lại, RAM được dùng làm page cache cao thường là điều có lợi cho tốc độ đọc segment. Muốn quản lý bộ nhớ đúng, cần phân biệt các vùng nhớ, hiểu garbage collection (GC), theo dõi cả JVM lẫn hệ điều hành và điều chỉnh workload trước khi thay đổi JVM flags.

## 1. Các vùng bộ nhớ của một Elasticsearch node

### 1.1. Java heap

Java heap là vùng bộ nhớ JVM cấp phát để lưu object Java. Elasticsearch dùng heap cho nhiều thành phần, ví dụ:

- Cluster state, metadata index, mapping, thông tin shard và cấu trúc quản lý node.
- Các object và buffer phục vụ indexing, bulk request, parsing và xử lý document.
- Trạng thái truy vấn, aggregation, sort, fetch và các kết quả trung gian.
- Fielddata, query cache, request cache và những cache hoặc cấu trúc nội bộ khác.
- Các object quản lý thread, task, transport và những thành phần của ứng dụng.

Không phải mọi dữ liệu index đều được nạp thành object trên heap. Lucene lưu phần lớn dữ liệu index trong các file segment; doc values và nhiều cấu trúc khác được đọc từ file, thường thông qua hệ thống bộ nhớ đệm của hệ điều hành. Tuy nhiên, truy vấn có thể tạo ra lượng object tạm thời lớn, đặc biệt khi aggregation có cardinality cao, request trả về nhiều kết quả hoặc nhiều truy vấn chạy đồng thời.

### 1.2. Bộ nhớ ngoài heap trong tiến trình JVM

Ngoài heap, tiến trình Elasticsearch cần các vùng nhớ khác:

| Vùng nhớ | Công dụng | Dấu hiệu khi thiếu hoặc tăng bất thường |
| --- | --- | --- |
| Direct buffers | Buffer ngoài heap dùng cho I/O và networking, ví dụ các đường truyền dựa trên NIO/Netty | Có thể gặp lỗi cấp phát direct buffer dù Java heap chưa đầy |
| Thread stacks | Stack riêng của mỗi thread để lưu frame gọi hàm và biến cục bộ | Quá nhiều thread làm tăng native memory; có thể gặp lỗi tạo thread |
| Metaspace | Metadata của class do JVM nạp | Tăng bất thường có thể liên quan đến classloader hoặc nạp class quá nhiều |
| Code cache | Mã máy được JIT compiler tạo ra | Thường được JVM quản lý; không nên tùy tiện thay đổi giới hạn |
| Native allocations | Bộ nhớ do JVM, thư viện native hoặc thành phần I/O cấp phát | RSS có thể tăng dù heap đã ổn định |
| Memory-mapped regions | Ánh xạ file vào không gian địa chỉ của tiến trình | Virtual memory có thể lớn; mức RAM thực dùng phụ thuộc trang được truy cập và page cache |

Các vùng này thường được gọi chung là native memory hoặc off-heap, nhưng chúng không phải một pool duy nhất có một bộ đếm đơn giản. Direct memory, thread stacks, metaspace, vùng ánh xạ file và native allocation có cách cấp phát, giới hạn và cách quan sát khác nhau.

### 1.3. Page cache của hệ điều hành

Page cache là bộ nhớ RAM mà hệ điều hành dùng để giữ các trang dữ liệu của file đã đọc hoặc ghi gần đây. Lucene đọc các file segment thường xuyên, vì vậy page cache giúp giảm số lần phải đọc từ thiết bị lưu trữ. Dữ liệu doc values, postings, stored fields và các file segment khác có thể được hưởng lợi từ cache này.

Page cache nằm ngoài Java heap và được quản lý bởi hệ điều hành. Nó có thể chiếm phần RAM còn lại sau khi cấp heap và các nhu cầu khác. Khi hệ điều hành cần RAM cho tác vụ khác, một phần cache có thể được thu hồi. Vì vậy, RAM được dùng nhiều không tự động đồng nghĩa với rò rỉ bộ nhớ; cần xem xét `available memory`, swap, page faults, I/O latency và giới hạn container.

### 1.4. Phân biệt heap, RSS và virtual memory

Ba chỉ số thường bị nhầm lẫn:

- **Heap used:** lượng Java heap đang được object sử dụng tại thời điểm đo.
- **RSS (resident set size):** lượng trang bộ nhớ của tiến trình hiện đang nằm trong RAM, có thể bao gồm heap, native memory và các trang file đã được map.
- **Virtual memory:** không gian địa chỉ tiến trình đã map hoặc reserve; con số này có thể lớn hơn nhiều so với RAM thực sự đang sử dụng.

Do đó, không thể cộng `heap used` với `heap committed` hoặc virtual memory để suy ra chính xác RAM thực tế. Khi chạy trong container, cần xem thêm memory usage và memory limit của cgroup vì container có thể bị OOM-kill trước khi JVM ném ra `OutOfMemoryError`.

## 2. Heap hoạt động và garbage collection

### 2.1. Object allocation và vòng đời object

Khi Elasticsearch xử lý request hoặc indexing document, JVM tạo nhiều object. Object không còn được tham chiếu có thể được garbage collector thu hồi. Phần lớn object tạm thời có vòng đời ngắn; một số object tồn tại lâu hơn như metadata, cache hoặc cấu trúc phục vụ truy vấn.

JVM thường chia heap thành các vùng phục vụ object mới và object sống lâu. Với collector thế hệ như G1, object mới thường được cấp phát ở các vùng young generation; object còn sống qua nhiều chu kỳ có thể được chuyển sang old generation. Khi vùng cấp phát đầy, GC xác định object nào còn reachable, thu hồi phần không còn dùng và có thể di chuyển object còn sống để giảm phân mảnh.

GC là công việc bình thường của JVM. Điều cần quan tâm là tần suất, thời gian dừng, lượng object được giữ lại và tốc độ tạo object. Một node có GC thường xuyên nhưng ngắn và heap sau GC thấp có thể hoạt động tốt hơn node có ít lần GC nhưng mỗi lần dừng lâu.

### 2.2. Garbage collector và pause time

Garbage collector chịu trách nhiệm tìm và thu hồi object không còn được sử dụng. Các phiên bản Elasticsearch hiện đại chạy trên JDK đi kèm và sử dụng cấu hình JVM được Elastic hỗ trợ. G1 là collector phổ biến trên các JDK hiện đại, nhưng collector cụ thể phụ thuộc phiên bản JDK và cấu hình được hỗ trợ của bản Elasticsearch đang chạy.

Trong lúc GC thực hiện một số pha, ứng dụng có thể bị tạm dừng (stop-the-world pause). Pause kéo dài có thể làm tăng latency, khiến request timeout, làm chậm xử lý transport và gây hiện tượng node phản hồi chậm. GC còn có thể tiêu thụ CPU, cạnh tranh với search và indexing.

Khi phân tích GC, hãy xem đồng thời:

- Thời gian và tần suất young GC, old/mixed GC hoặc các chu kỳ concurrent của collector.
- Heap used trước và sau GC, đặc biệt là mức old generation sau khi GC hoàn tất.
- Tốc độ cấp phát object và số request/bulk đang chạy đồng thời.
- CPU usage, search/indexing latency, thread pool queue và thời điểm GC pause.

Nếu heap giảm đáng kể sau GC rồi tăng lại nhanh, node có thể đang tạo nhiều object tạm thời. Nếu heap sau GC liên tục tăng và không trở về mức nền, có thể có cache lớn, dữ liệu được giữ tham chiếu lâu, workload thay đổi hoặc memory leak. Cần xác định object nào chiếm heap trước khi tăng dung lượng.

### 2.3. Khi nào GC trở thành vấn đề?

Các dấu hiệu thường gặp gồm:

1. GC pause kéo dài và xuất hiện cùng thời điểm search/indexing latency tăng.
2. Old generation luôn ở mức cao sau nhiều chu kỳ GC.
3. Allocation rate cao khiến GC diễn ra liên tục, CPU bị tiêu thụ đáng kể.
4. JVM báo `OutOfMemoryError: Java heap space` hoặc `GC overhead limit exceeded`.
5. Node rời cluster, request timeout hoặc thread pool bị nghẽn trong các đợt GC dài.

Không nên kết luận rằng cứ có GC nhiều là cần tăng heap. Tăng heap có thể kéo dài thời gian thu gom, che lấp việc một aggregation tạo quá nhiều bucket hoặc một cache tăng không kiểm soát. Trước hết cần xác định loại object, request và workload gây áp lực.

## 3. Cấu hình heap cho Elasticsearch

### 3.1. Ưu tiên automatic heap sizing

Elasticsearch đi kèm JDK và có cơ chế tự cấu hình heap dựa trên tài nguyên mà tiến trình nhìn thấy cùng các đặc điểm của node. Với phiên bản hỗ trợ automatic heap sizing, nên giữ cấu hình mặc định nếu chưa có số liệu cho thấy cần thay đổi. Cách này giúp JVM nhận cấu hình phù hợp với môi trường và tránh áp dụng một con số cứng cho mọi node.

Nếu tự khai báo `-Xms` hoặc `-Xmx`, cấu hình tự động có thể bị ghi đè. Chỉ chuyển sang cấu hình thủ công khi hiểu rõ giới hạn RAM, vai trò node, workload và phần bộ nhớ cần dành cho hệ điều hành cũng như native memory.

### 3.2. Quy tắc khi cấu hình thủ công

Nếu phải đặt heap thủ công, hãy áp dụng các nguyên tắc sau:

- Đặt `Xms` bằng `Xmx` để heap có kích thước cố định, tránh JVM phải thay đổi heap trong quá trình chạy.
- Heap thường không nên vượt quá khoảng 50% RAM khả dụng dành cho Elasticsearch node. Phần còn lại cần cho page cache, direct/native memory, thread stacks và hệ điều hành.
- Với container, tính theo memory limit thực tế của container, không theo tổng RAM của máy host.
- Nếu máy chạy thêm dịch vụ khác, phải trừ phần RAM dành cho các dịch vụ đó trước khi tính heap.
- Tránh heap quá lớn làm JVM mất compressed ordinary object pointers (compressed oops). Ngưỡng chính xác phụ thuộc JDK, nền tảng và cấu hình heap alignment; kiểm tra log JVM thay vì áp dụng một mốc GB cố định cho mọi máy.

Ví dụ, nếu một node được cấp 16 GB RAM riêng và workload cần cấu hình heap thủ công, có thể bắt đầu đánh giá ở mức 8 GB:

```text
# config/jvm.options.d/heap.options
-Xms8g
-Xmx8g
```

Đây là ví dụ cấu hình, không phải giá trị tối ưu mặc định cho mọi node 16 GB. Cần giữ đủ RAM cho native memory, file-system cache và hệ điều hành; kiểm tra áp lực bộ nhớ dưới tải thực tế trước khi áp dụng rộng rãi.

Đặt các tùy chọn bổ sung trong file riêng dưới `config/jvm.options.d/` để dễ quản lý và tránh chỉnh trực tiếp file JVM options mặc định do bản phân phối cung cấp. Tên file và đường dẫn cấu hình thực tế phụ thuộc cách cài đặt Elasticsearch.

### 3.3. Vì sao không nên cấp gần hết RAM cho heap?

Elasticsearch dựa nhiều vào Lucene và page cache để đọc segment. Nếu cấp gần hết RAM cho heap, hệ điều hành có ít chỗ hơn để cache dữ liệu index. Khi truy vấn phải đọc dữ liệu từ ổ đĩa thường xuyên, latency có thể tăng dù heap còn dư.

Heap lớn cũng làm tăng lượng object mà GC có thể phải xử lý. Một heap lớn không đảm bảo query nhanh hơn nếu nút thắt nằm ở disk I/O, shard fan-out, CPU, mạng hoặc truy vấn tạo quá nhiều bucket. Hãy cân bằng heap và page cache dựa trên workload thực tế.

### 3.4. Container và giới hạn cgroup

Trong Docker hoặc Kubernetes, JVM hiện đại thường nhận biết giới hạn tài nguyên của container, nhưng cần kiểm tra cấu hình runtime và phiên bản JDK. Hãy đặt memory limit đủ cho tổng nhu cầu của Elasticsearch, sau đó để automatic heap sizing chọn heap hoặc cấu hình thủ công theo chính giới hạn đó.

Ví dụ, container có memory limit 8 GiB không thể được xem như một máy ảo 8 GiB chỉ dành cho Java heap. Heap, direct memory, thread stacks, mapped pages và các thành phần native đều có thể tính vào giới hạn bộ nhớ của container. Nếu heap chiếm gần toàn bộ 8 GiB, tiến trình có nguy cơ bị kernel OOM-kill dù heap chưa chạm `Xmx`.

Khi container bị OOM-kill, có thể thấy exit code hoặc trạng thái kết thúc như 137 trong môi trường Docker/Kubernetes, nhưng mã thoát riêng lẻ chưa đủ để kết luận nguyên nhân. Hãy kiểm tra cgroup memory events, pod/container status, log kernel và log Elasticsearch quanh thời điểm sự cố.

## 4. Quản lý và quan sát bộ nhớ ngoài heap

### 4.1. Direct memory và buffer

Các thành phần networking và I/O có thể dùng direct buffer để trao đổi dữ liệu mà không phải lưu toàn bộ trong Java heap. Vì vậy, lỗi như `OutOfMemoryError: Direct buffer memory` có thể xuất hiện khi heap còn dung lượng. Khi gặp lỗi này, kiểm tra số lượng request đồng thời, kích thước payload, hoạt động transport, cấu hình và giới hạn direct memory của JVM.

Không tự đặt `-XX:MaxDirectMemorySize` thành một giá trị lớn để né lỗi. Giới hạn này có thể làm giảm phần RAM còn lại cho heap, page cache và các native allocation khác; nếu nguyên nhân là request quá lớn hoặc concurrency cao thì lỗi vẫn có thể xuất hiện ở vùng nhớ khác.

### 4.2. Thread stacks và số lượng thread

Mỗi thread của JVM cần stack native. Một node có quá nhiều thread sẽ tiêu thụ thêm native memory và làm tăng chi phí scheduling. Khi gặp lỗi `unable to create native thread`, hãy kiểm tra số thread, giới hạn process/thread của hệ điều hành hoặc container, giới hạn user process và kích thước stack.

Không giảm stack size hoặc tăng giới hạn thread một cách tùy tiện. Elasticsearch quản lý nhiều thread pool cho các loại công việc khác nhau; cần xác định thread pool hoặc plugin nào tạo ra thread bất thường, đồng thời kiểm tra queue và concurrency.

### 4.3. Memory-mapped files và page cache

Lucene có thể dùng memory mapping để truy cập file segment. Việc map file tạo vùng địa chỉ trong tiến trình, nhưng không có nghĩa toàn bộ kích thước file lập tức chiếm RAM vật lý. Các trang được truy cập sẽ được hệ điều hành đưa vào page cache và có thể được giữ lại để tăng tốc những lần đọc tiếp theo.

Vì vậy, virtual memory của tiến trình có thể rất lớn trong khi RSS thấp hơn nhiều. Khi phân tích RAM, hãy xem số liệu resident memory và file cache của hệ điều hành thay vì chỉ nhìn kích thước vùng map. Trong container, page cache có thể vẫn được tính vào giới hạn memory của cgroup.

### 4.4. Metaspace, code cache và native allocation

Metaspace chứa metadata class; code cache lưu mã máy do JIT compiler tạo. Các vùng này thường do JVM quản lý. Mức tăng đột biến có thể liên quan đến plugin, classloader, số lượng class hoặc thay đổi phiên bản. Nếu cần điều tra sâu, dùng công cụ chẩn đoán phù hợp với JDK và môi trường, sau đó kiểm tra tác động trước khi thay đổi giới hạn.

Native Memory Tracking (NMT) của HotSpot có thể hỗ trợ phân tích phân bổ native memory nếu được bật khi JVM khởi động. NMT có overhead và không phải lúc nào cũng được bật sẵn; không thể bật đầy đủ cho một tiến trình đang chạy chỉ bằng một REST API. Chỉ bật trong môi trường điều tra có kế hoạch, theo hướng dẫn của JDK và bản Elasticsearch đang dùng.

## 5. Giảm áp lực bộ nhớ từ workload

Khi heap hoặc native memory tăng, thay đổi workload thường an toàn và hiệu quả hơn việc tăng giới hạn bộ nhớ ngay lập tức.

### 5.1. Kiểm soát bulk indexing

Bulk request quá lớn có thể tạo nhiều object tạm thời khi parse và xử lý. Gửi quá nhiều bulk request đồng thời cũng làm tăng số payload và buffer cùng tồn tại trong bộ nhớ. Hãy điều chỉnh kích thước bulk và concurrency bằng benchmark: tăng dần đến khi throughput không còn cải thiện hoặc latency/memory pressure tăng rõ rệt.

Ví dụ, thay vì gửi một bulk chứa hàng trăm nghìn document trong một request, hãy chia thành batch có kích thước phù hợp với document size và khả năng xử lý của node. Theo dõi cả thời gian bulk, rejected request, indexing pressure và GC.

### 5.2. Kiểm soát query và aggregation

Aggregation có cardinality cao, nhiều bucket, nhiều sub-aggregation hoặc khoảng thời gian rộng có thể tạo ra cấu trúc dữ liệu lớn. Một truy vấn có `size` nhỏ vẫn có thể tiêu thụ nhiều heap nếu aggregation cần giữ nhiều bucket.

Các biện pháp thường hữu ích:

- Dùng filter để giới hạn tập document trước khi aggregation.
- Giảm số bucket, số field aggregation và độ sâu sub-aggregation nếu nghiệp vụ cho phép.
- Dùng `composite` aggregation và phân trang bucket khi cần duyệt tập bucket lớn.
- Tránh truy vấn đồng thời quá nhiều truy vấn nặng trên cùng node.
- Xem xét `search.max_buckets` như một giới hạn bảo vệ, không phải công cụ thay thế thiết kế query hợp lý.

### 5.3. Quản lý fielddata và mapping

Fielddata trên field `text` có thể sử dụng nhiều heap. Nếu cần sort hoặc aggregation trên giá trị chuỗi, ưu tiên field `keyword`/doc values phù hợp thay vì bật fielddata trên `text` trừ khi đã hiểu chi phí. Theo dõi fielddata và cache eviction khi điều tra heap pressure.

Mapping có quá nhiều field, dynamic field tăng không kiểm soát hoặc metadata quá lớn cũng có thể làm tăng heap. Dùng explicit mapping, quản lý dynamic templates và kiểm soát số lượng field giúp hạn chế metadata tăng theo thời gian.

### 5.4. Kiểm soát số shard và cache

Mỗi shard có cấu trúc quản lý và chi phí bộ nhớ riêng. Quá nhiều shard nhỏ có thể làm tăng heap dùng cho metadata, segment và quản lý shard, đồng thời tạo thêm overhead cho cluster state. Thiết kế kích thước shard hợp lý và tránh tạo index/shard quá mức.

Cache có thể tăng hiệu năng nhưng cũng chiếm tài nguyên. Không tăng giới hạn cache chỉ để giảm cache miss nếu heap đang chịu áp lực. Hãy xác định cache nào đang tăng, tỷ lệ hit/miss và chi phí tái tạo dữ liệu trước khi điều chỉnh.

## 6. Theo dõi heap, GC và native memory

### 6.1. Quan sát nhanh các node

Cat Nodes cung cấp góc nhìn nhanh về heap và RAM:

```http
GET _cat/nodes?v&h=name,heap.percent,ram.percent,cpu,load_1m,node.role,master
```

`heap.percent` là tỷ lệ heap đang dùng so với heap được cấp cho JVM; `ram.percent` là chỉ số bộ nhớ của hệ điều hành/node theo cách Elasticsearch báo cáo. Hai chỉ số này không thay thế việc xem RSS, page cache hoặc memory limit của container.

### 6.2. Đọc Node Stats

Node Stats cung cấp số liệu chi tiết hơn về JVM, process, OS, index và circuit breaker:

```http
GET _nodes/stats/jvm,process,os,indices,breaker
```

Một số trường cần theo dõi:

| Nhóm | Trường hoặc chỉ số | Ý nghĩa |
| --- | --- | --- |
| JVM | `jvm.mem.heap_used_in_bytes` | Heap đang được sử dụng |
| JVM | `jvm.mem.heap_max_in_bytes` | Giới hạn heap tối đa |
| JVM | `jvm.mem.heap_used_percent` | Tỷ lệ heap đang sử dụng |
| JVM | `jvm.gc.collectors` | Số lần và tổng thời gian GC theo collector |
| JVM | `jvm.buffer_pools` | Thông tin buffer pool như direct và mapped nếu được JVM báo cáo |
| Process | `process.mem` | Bộ nhớ tiến trình theo các trường process stats được hỗ trợ |
| OS | `os.mem` | Thông tin bộ nhớ hệ điều hành nhìn thấy được |
| Breaker | `breakers` | Ước lượng, giới hạn và trạng thái circuit breaker |

Tên và cấu trúc trường chi tiết có thể khác giữa các phiên bản Elasticsearch. Hãy đối chiếu API reference của đúng phiên bản đang vận hành và so sánh số liệu theo thời gian, thay vì dựa vào một snapshot đơn lẻ.

### 6.3. Theo dõi GC log và log JVM

GC log giúp xác định collector đang làm gì, thời gian pause và tình trạng heap trước/sau mỗi chu kỳ. Elasticsearch thường cấu hình log JVM theo bản phân phối; vị trí file phụ thuộc cấu hình logging và cách cài đặt. Khi điều tra, đối chiếu timestamp GC log với search latency, indexing latency, CPU và sự kiện node rời cluster.

Không nên thay đổi GC flags theo bài viết chung trên Internet. JVM options được Elastic kiểm thử theo phiên bản JDK đi kèm. Nếu cần thay đổi, hãy dùng tài liệu tương ứng với phiên bản Elasticsearch/JDK và thử trên môi trường staging trước.

### 6.4. Circuit breaker

Elasticsearch có circuit breaker để từ chối một số thao tác khi ước tính bộ nhớ cần dùng vượt ngưỡng an toàn. Request breaker, fielddata breaker và parent breaker giúp hạn chế nguy cơ một thao tác làm node hết heap. Circuit breaker là cơ chế bảo vệ dựa trên ước lượng; nó không đo hoặc ngăn được mọi loại native memory allocation và không đảm bảo tiến trình không bao giờ OOM.

Khi breaker mở, hãy xác định request, aggregation, fielddata hoặc workload gây áp lực. Tăng giới hạn breaker có thể khiến node tiến gần OOM hơn. Thường nên giảm độ nặng của request, concurrency hoặc lượng dữ liệu cần giữ trong bộ nhớ trước khi cân nhắc điều chỉnh ngưỡng.

## 7. Quy trình xử lý sự cố bộ nhớ

### Trường hợp A: Heap cao và GC pause kéo dài

1. Lấy Node Stats để xem heap used, heap max, old/young pools và GC counters.
2. Đối chiếu thời điểm GC với latency, CPU, thread pool queue và workload bulk/search.
3. Kiểm tra circuit breaker, fielddata, cache, aggregation và số request đồng thời.
4. Xác định query hoặc index gây tăng allocation; giảm bucket, concurrency hoặc batch size phù hợp.
5. Chỉ tăng heap khi đã xác nhận node có đủ RAM và page cache vẫn được cấp đủ sau thay đổi.

### Trường hợp B: Heap thấp nhưng container bị OOM-kill

1. Kiểm tra container memory usage, memory limit và cgroup OOM events.
2. So sánh RSS với heap used để xác định phần bộ nhớ nằm ngoài heap.
3. Kiểm tra direct/mapped buffer pools, số thread, native allocation và file cache.
4. Kiểm tra các tiến trình khác cùng container/pod và mức memory request/limit.
5. Điều chỉnh heap hoặc memory limit theo tổng nhu cầu thực tế; không tăng heap khi native memory đã chiếm phần lớn giới hạn.

### Trường hợp C: `Direct buffer memory` hoặc `unable to create native thread`

1. Xác định đúng loại lỗi từ log JVM và thời điểm phát sinh.
2. Với direct buffer, kiểm tra transport traffic, kích thước request và concurrency.
3. Với native thread, kiểm tra số thread, thread pool, giới hạn process/thread và stack size.
4. Xem xét plugin hoặc tác vụ tạo tải bất thường.
5. Chỉ thay đổi giới hạn JVM/OS sau khi đã xác định thành phần tiêu thụ và đánh giá tổng memory budget.

### Trường hợp D: RAM gần đầy nhưng heap ổn định

Kiểm tra page cache, RSS, mapped files, swap và memory available. Nếu RAM chủ yếu được dùng làm page cache và hệ điều hành vẫn có thể thu hồi trang khi cần, mức sử dụng cao có thể là bình thường và có lợi cho đọc Lucene. Nếu available memory thấp kéo dài, swap tăng hoặc container tiến sát memory limit, cần giảm các nguồn tiêu thụ hoặc tăng tài nguyên.

## 8. Cấu hình và vận hành an toàn

### 8.1. Tránh swap

Swap có thể khiến tiến trình Elasticsearch bị chậm mạnh và latency tăng khó dự đoán. Trong môi trường production, nên cấu hình hệ điều hành/container để hạn chế hoặc tránh swap theo hướng dẫn triển khai của Elasticsearch. Có thể dùng `bootstrap.memory_lock: true` để yêu cầu khóa bộ nhớ tiến trình, nhưng cấu hình này cần giới hạn `memlock` phù hợp ở hệ điều hành hoặc container.

Memory locking không làm tăng RAM và không thay thế việc tính heap/native/page-cache budget. Nếu hệ thống không cấp đủ RAM, khóa bộ nhớ có thể khiến tiến trình không khởi động được hoặc làm các tiến trình khác thiếu tài nguyên.

### 8.2. Giữ JVM options ở mức tối thiểu

Không thêm hàng loạt flags để ép GC, tăng direct memory hoặc thay đổi stack size khi chưa có số liệu. Mỗi flag có thể thay đổi hành vi JVM và làm khó quá trình nâng cấp. Ưu tiên bundled JDK, automatic heap sizing và các giá trị mặc định được hỗ trợ; ghi lại lý do, phạm vi và kết quả benchmark cho mọi thay đổi cần thiết.

### 8.3. Lập ngân sách bộ nhớ cho node

Khi sizing một node, cần tính tổng RAM cho các nhóm sau:

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| Heap | JVM cần bao nhiêu dung lượng cho metadata, cache và workload hiện tại? |
| Native memory | Direct buffer, thread stack, metaspace và native allocation cần bao nhiêu? |
| Page cache | Còn đủ RAM để cache segment và dữ liệu Lucene được truy cập thường xuyên không? |
| Hệ điều hành/agent | Có process giám sát, backup, sidecar hoặc dịch vụ nào dùng chung RAM không? |
| Headroom | Có đủ khoảng trống cho bulk, merge, recovery, relocation và tải đột biến không? |

Sizing phải dựa trên peak workload và hoạt động vận hành như shard recovery, relocation, snapshot hoặc rolling restart, không chỉ dựa trên mức dùng RAM trung bình lúc nhàn rỗi.

## 9. Checklist vận hành

- [ ] Biết rõ heap, direct/native memory, thread stacks, mapped files và page cache khác nhau thế nào.
- [ ] Dùng JDK đi kèm Elasticsearch và giữ automatic heap sizing nếu chưa có lý do đo đạc để thay đổi.
- [ ] Nếu cấu hình heap thủ công, đặt `Xms` bằng `Xmx` và dành đủ RAM cho native memory cùng page cache.
- [ ] Với container, sizing theo memory limit và theo dõi cgroup OOM events.
- [ ] Theo dõi heap sau GC, GC pause, allocation pressure và latency theo cùng một timeline.
- [ ] Kiểm tra direct buffer, thread count, RSS và page cache khi heap không giải thích được mức RAM.
- [ ] Dùng Node Stats và circuit breaker để tìm workload gây áp lực.
- [ ] Kiểm soát bulk size, concurrency, aggregation cardinality, fielddata, mapping và số shard.
- [ ] Tránh swap; chỉ bật memory locking khi OS/container đã cấp quyền và giới hạn phù hợp.
- [ ] Không thay đổi GC flags hoặc native memory limits khi chưa có bằng chứng và thử nghiệm.

Quản lý bộ nhớ Elasticsearch là bài toán cân bằng giữa heap, GC, native memory và page cache. Heap đủ lớn giúp node giữ metadata và xử lý workload ổn định; heap quá lớn có thể làm giảm page cache và tăng chi phí GC. Theo dõi JVM cùng hệ điều hành, tìm đúng nguồn allocation và điều chỉnh workload theo số liệu sẽ giúp node duy trì throughput và latency ổn định hơn.

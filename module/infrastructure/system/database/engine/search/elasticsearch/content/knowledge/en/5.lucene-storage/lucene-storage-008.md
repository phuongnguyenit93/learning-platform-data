# Filesystem cache, bộ nhớ JVM và chi phí truy cập đĩa

## 1. Bài toán: vì sao Elasticsearch có thể chậm dù CPU chưa quá tải?

Trong chương **Lucene và lưu trữ** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, chúng ta cần hiểu mối quan hệ giữa dữ liệu Lucene trên đĩa, **filesystem cache của hệ điều hành**, **JVM heap** và các dạng bộ nhớ khác. Đây là một nền tảng quan trọng để vận hành Elasticsearch ổn định khi lập chỉ mục document, tìm kiếm toàn văn bằng Query DSL, tính relevance scoring, chạy aggregation hoặc vector search.

Hãy xét một hệ thống tìm kiếm sản phẩm có hàng triệu document. Buổi sáng, các truy vấn đầu tiên mất nhiều thời gian. Sau một thời gian truy cập, cùng loại truy vấn trở nên nhanh hơn. Đến lúc một tiến trình nhập dữ liệu lớn chạy, độ trễ tìm kiếm tăng trở lại mặc dù mức sử dụng CPU không đổi nhiều. Một khả năng là dữ liệu trước đó nằm trong **page cache** đã bị đẩy ra, trong khi Lucene phải đọc thêm từ thiết bị lưu trữ hoặc cạnh tranh I/O với quá trình ghi và merge.

Một hiểu lầm dễ gặp là: “Tăng JVM heap càng lớn thì Elasticsearch càng nhanh”. Thực tế, nếu dành quá nhiều RAM cho heap, phần còn lại cho filesystem cache giảm; các truy vấn cần đọc chỉ mục Lucene có thể phải đến đĩa thường xuyên hơn. Ngược lại, heap quá nhỏ khiến JVM thường xuyên GC, không đủ bộ nhớ cho dữ liệu truy vấn và các bộ đệm cần thiết.

Bài này tập trung trả lời bốn câu hỏi:

1. **Dữ liệu được đặt ở đâu?** Trong các tệp segment của Lucene, OS page cache, JVM heap và vùng nhớ native.
2. **Một truy vấn phải đọc những gì?** Từ điển thuật ngữ, postings, doc values, stored fields, điểm/vector và các cấu trúc chỉ mục khác.
3. **Điều gì tạo chi phí I/O?** Cache miss, tra cứu ngẫu nhiên, ghi translog, refresh, flush, merge, cạnh tranh tài nguyên và số lượng shard/segment.
4. **Làm sao kiểm chứng nút thắt?** Đo heap, GC, cache, page fault, disk I/O, search latency, merge và thử nghiệm dưới tải thực tế.

Sau bài học, bạn nên có thể phân biệt được các dấu hiệu **thiếu heap**, **thiếu filesystem cache** và **đĩa bị quá tải**, đồng thời tránh thay đổi cấu hình chỉ dựa trên một chỉ số đơn lẻ.

## 2. Bản đồ bộ nhớ của một Elasticsearch node

Một Elasticsearch node chạy trong JVM nhưng không phải toàn bộ RAM mà node sử dụng đều thuộc **Java heap**. Với Lucene, phần lớn chỉ mục lâu dài được lưu ở các tệp trên filesystem. Khi tiến trình đọc chúng, hệ điều hành có thể giữ các trang tệp trong RAM để tái sử dụng.

```mermaid
flowchart TB
    Q["Ứng dụng: _search / _bulk"] --> E["Elasticsearch JVM"]
    subgraph JVM["Bên trong tiến trình Elasticsearch"]
      H["JVM heap: objects, query/request cache, indexing buffer, fielddata..."]
      N["Native/off-heap: thread stack, direct buffers, code cache, mmap mappings..."]
    end
    E --> H
    E --> N
    E --> R["Đọc/ghi các tệp Lucene và translog"]
    subgraph OS["RAM và filesystem của hệ điều hành"]
      PC["Filesystem page cache: các trang tệp đang ở RAM"]
      DISK[("SSD/HDD: segment, translog, metadata")]
    end
    R --> PC
    PC <-->|"Cache miss / writeback"| DISK
```

Sơ đồ cố ý đơn giản hóa. Trang tệp được memory-map (**mmap**) có thể hiện trong số liệu bộ nhớ của tiến trình đồng thời được quản lý bởi page cache của hệ điều hành. **Không cộng mọi con số RSS, cached và mapped như các vùng RAM hoàn toàn độc lập**, vì chúng có thể chồng lấn cách hạch toán.

### 2.1. Bốn nhóm tài nguyên cần phân biệt

| Thành phần | Ai quản lý? | Ví dụ nội dung | Tác động khi thiếu |
| --- | --- | --- | --- |
| **JVM heap** | JVM/GC, giới hạn bởi cấu hình heap | Object, cấu trúc dữ liệu truy vấn, indexing buffer, một số cache của Elasticsearch, fielddata | Áp lực GC, circuit breaker, `OutOfMemoryError` hoặc node không ổn định |
| **Native/off-heap** | JVM native, Lucene, OS và thư viện | Direct buffer, thread stack, JIT code cache, thông tin ánh xạ tệp | Tiến trình có thể hết bộ nhớ dù heap chưa đầy |
| **Filesystem page cache** | Kernel | Các trang đọc từ segment và tệp khác | Cache miss tăng, nhiều thao tác phải chờ thiết bị lưu trữ |
| **Thiết bị lưu trữ** | Filesystem/khối đĩa | Segment, translog, cluster/node data trên disk | I/O latency, queue, throughput hoặc không gian trống trở thành giới hạn |

Khi đo RAM, cần biết máy chạy **một node hay nhiều node**, có đang chạy thêm Kibana, agent giám sát, ứng dụng Java hay tiến trình khác không, và container/VM đang áp dụng giới hạn bộ nhớ nào. Elasticsearch không có quyền độc chiếm toàn bộ RAM của host nếu các tiến trình khác cùng sử dụng.

## 3. Filesystem cache hoạt động như thế nào?

**Filesystem cache**, thường được gọi là **OS page cache**, là bộ nhớ RAM mà kernel dùng để giữ các trang dữ liệu của tệp vừa truy cập hoặc có khả năng truy cập lại. Khi Lucene đọc một phần segment:

1. Nếu trang tương ứng đã có trong page cache, lần đọc có thể được đáp ứng từ RAM.
2. Nếu chưa có, kernel phải lấy dữ liệu từ thiết bị lưu trữ trước khi tiến trình sử dụng được.
3. Kernel có thể nạp thêm trang theo cơ chế đọc trước (*readahead*) tùy kiểu truy cập.
4. Khi hệ thống chịu áp lực RAM, các trang cache có thể bị thu hồi để dành bộ nhớ cho nhu cầu khác.

Page cache là **cache do hệ điều hành quản lý**. Elasticsearch không cần tự lưu toàn bộ inverted index trong heap mới có thể đọc chỉ mục nhanh.

### 3.1. Mô hình cache hit và cache miss

```text
Truy vấn cần đọc postings của token "bluetooth"
           |
           v
      Trang tệp đã có trong page cache?
         /                       \
        Có                       Chưa
        |                         |
   Đọc từ RAM                Đọc từ SSD/HDD
        |                         |
        +-----------+-------------+
                    |
            Lucene xử lý kết quả
```

Cùng một Query DSL không bảo đảm cùng một hành vi I/O ở hai lần chạy. Dữ liệu được truy cập, trạng thái cache, lượng index vừa ghi, số shard, segment và tác vụ nền có thể thay đổi giữa các lần đo.

Tương tự, **không thể kết luận mọi truy vấn thứ hai chắc chắn nhanh hơn truy vấn thứ nhất**: query/aggregation cache của Elasticsearch có điều kiện kích hoạt, hệ thống có thể đang thiếu RAM hoặc phải đọc các vùng tệp khác.

### 3.2. Đọc qua `mmap` và vai trò của kernel

Lucene có thể truy cập nhiều tệp chỉ mục bằng **memory-mapped I/O**. Một tệp được ánh xạ vào **không gian địa chỉ ảo** của tiến trình; khi cần đọc trang chưa có trong RAM, hệ điều hành đưa dữ liệu tệp vào bộ nhớ.

Điều quan trọng:

- **Dung lượng địa chỉ ảo đã ánh xạ không bằng lượng RAM vật lý đã sử dụng.** Một node có thể ánh xạ nhiều tệp lớn mà không nạp toàn bộ nội dung vào RAM.
- Page cache và các trang file-backed qua `mmap` đều nằm dưới sự quản lý của kernel; chúng có thể được thu hồi khi hệ thống cần RAM.
- `mmap` không làm biến mất chi phí I/O. Lần truy cập trang chưa nằm trong bộ nhớ có thể phát sinh **major page fault** và đợi đọc dữ liệu từ thiết bị.
- Không phải mọi tệp và mọi kiểu truy cập của Lucene đều dùng cùng cơ chế I/O; Elasticsearch có thể dùng sự kết hợp các cách đọc theo loại tệp và cấu hình lưu trữ.

Elasticsearch/Lucene có các lựa chọn về cách truy cập tệp; cấu hình store mặc định trên các bản triển khai phổ biến thường kết hợp nhiều chiến lược. Không cần chỉnh `index.store.type` chỉ để “bật cache”. Hãy đo trên phiên bản và môi trường thực tế trước khi can thiệp vào cơ chế I/O.

### 3.3. RAM “đang dùng” có thể là một dấu hiệu tốt

Trên Linux, nhiều RAM có thể hiển thị là **used** vì kernel tận dụng RAM nhàn rỗi cho file cache. Phần cache này thường có thể được thu hồi khi ứng dụng cần bộ nhớ. Do đó:

- `free` thấp nhưng `MemAvailable` còn cao **chưa đủ để kết luận thiếu RAM**.
- `ram.percent` cao trong Elasticsearch CAT API **không đồng nghĩa JVM heap đã đầy**.
- Cần kết hợp `MemAvailable`, mức swap, page fault, I/O và các chỉ số JVM khi đánh giá.
- Trong container, bộ nhớ dùng cho cache có thể được hạch toán vào **memory cgroup**, nên phải kiểm tra giới hạn của container chứ không chỉ RAM vật lý của máy.

Kernel quản lý page cache theo toàn hệ thống hoặc giới hạn cgroup tương ứng; cache của Elasticsearch sẽ cạnh tranh với dữ liệu của các tiến trình cùng dùng filesystem.

## 4. JVM heap thực sự dùng vào việc gì?

**JVM heap** là nơi các đối tượng Java được quản lý bởi garbage collector (GC). Elasticsearch dùng heap cho nhiều cấu trúc phục vụ ghi, truy vấn và điều phối.

| Hoạt động | Vì sao cần heap? | Ví dụ áp lực |
| --- | --- | --- |
| Lập chỉ mục | Đệm dữ liệu/document trước khi thành segment, object xử lý pipeline | Bulk lớn, nhiều shard đang ghi đồng thời |
| Tìm kiếm | Object, collector, priority queue cho top hits, xử lý request | Truy vấn phức tạp, `from/size` sâu, nhiều shard |
| Aggregation | Tập dữ liệu/bucket và cấu trúc trung gian | `terms` cardinality cao, nhiều bucket |
| Query cache | Cache một số kết quả truy vấn/điều kiện theo segment | Working set của filter lớn |
| Request cache | Cache phản hồi cấp shard của các search đủ điều kiện | Nhiều truy vấn thống kê được lặp lại |
| Fielddata/global ordinals | Cấu trúc đọc giá trị field hoặc sắp xếp danh mục phục vụ aggregation | Nhiều giá trị `keyword`, bật fielddata trên `text` |
| Metadata, cluster state | Cấu trúc quản lý index/shard và tác vụ cluster | Quá nhiều index, shard, mapping field |

JVM heap **không thay thế** page cache: nhiều cấu trúc Lucene như postings, doc values hay stored fields được lưu trong tệp và có thể được hệ điều hành cache bên ngoài heap.

### 4.1. Garbage collection là tín hiệu cần quan sát

Nếu heap gần chạm giới hạn thường xuyên, JVM có thể phải thu gom rác nhiều hơn. Tùy tình huống, điều đó làm giảm throughput, tăng độ trễ hoặc gây thất bại vì thiếu bộ nhớ.

Nhưng một thời điểm `heap_used_percent` cao **không tự động đồng nghĩa lỗi**: GC có thể chưa chạy ở thời điểm đo. Quan trọng hơn là **xu hướng sau GC**, số lần và tổng thời gian GC, việc heap có tăng liên tục hay không, số circuit breaker bị kích hoạt và tỷ lệ request lỗi.

Các dấu hiệu đáng điều tra cùng nhau:

- Heap tăng rồi **không giảm đủ** sau nhiều chu kỳ GC.
- GC có thời gian dừng lớn, kéo theo tăng search/indexing latency.
- Xuất hiện `circuit_breaking_exception`, lỗi từ chối vì bộ nhớ hoặc `OutOfMemoryError`.
- Các query/aggregation mới tạo nhiều bucket, fielddata hoặc object lớn trên heap.

Việc tăng heap chỉ là một hướng xử lý có điều kiện. Nếu nguyên nhân nằm ở aggregation quá nhiều bucket, mapping sai hoặc quá nhiều shard, sửa truy vấn/thiết kế dữ liệu có thể hữu ích hơn.

### 4.2. Fielddata và doc values không giống nhau

Hai khái niệm thường bị nhầm trong bài toán sort/aggregation:

- **Doc values:** cấu trúc dữ liệu theo cột lưu trên đĩa, được bật mặc định cho nhiều kiểu field phù hợp (như `keyword`, số, ngày). Khi truy cập, dữ liệu có thể hưởng lợi từ page cache.
- **Fielddata:** cấu trúc thường được nạp vào heap để có thể thao tác trên trường dạng `text`. Bật `fielddata=true` cho trường `text` không cần thiết có thể ngốn nhiều heap.
- **Global ordinals:** ánh xạ thuật ngữ phục vụ một số aggregation/joins, đặc biệt với `keyword`; quá trình xây dựng và cấu trúc liên quan có thể sử dụng đáng kể heap, kể cả khi field có doc values.

Ví dụ mapping cho sản phẩm:

```http
PUT /products-memory-lab
{
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "created_at": { "type": "date" }
    }
  }
}
```

`name` dành cho full-text search; `name.keyword` và `category` phù hợp hơn khi cần thao tác giá trị nguyên khối (trong giới hạn mapping đã thiết kế). Không bật fielddata trên `name` chỉ để có thể aggregation nếu một trường `keyword` đáp ứng yêu cầu.

## 5. Bộ nhớ native, off-heap và giới hạn thực của tiến trình

Ngoài heap, Elasticsearch còn dùng bộ nhớ cho:

- **Thread stacks** của các luồng JVM.
- **JIT-compiled code, class metadata/metaspace** và các thành phần JVM native.
- **Direct byte buffers** và một số hoạt động I/O.
- **Memory mappings** của tệp Lucene và các cấu trúc native khác tùy phiên bản/cấu hình.
- Các thành phần hệ điều hành và container, không nằm trong giới hạn `-Xmx`.

Vì vậy, khi cấu hình `-Xmx8g`, **không có nghĩa node chỉ cần đúng 8 GiB RAM**. Phải để đủ bộ nhớ cho phần còn lại của tiến trình, hệ điều hành và các trang tệp được cache.

Cũng không nên so sánh trực tiếp `virtual memory size` của node với RAM vật lý. Không gian địa chỉ ảo có thể rất lớn vì các tệp được memory-map; để hiểu áp lực thật, cần kiểm tra resident memory, hoạt động reclaim, swap, page fault, memory cgroup và tác động lên latency.

Trong hệ thống nhiều node trên cùng host, mỗi node có heap và bộ nhớ native riêng, nhưng các node vẫn cạnh tranh RAM, bộ nhớ cache và I/O của máy đó. Việc chia một máy thành nhiều container **không tạo thêm tài nguyên vật lý**.

## 6. Lucene lưu dữ liệu trong những cấu trúc nào?

Elasticsearch dựa trên Apache Lucene. Mỗi shard của Elasticsearch tương ứng một Lucene index, chứa một hoặc nhiều **segment**. Segment phần lớn được xử lý theo hướng **bất biến**: ghi thành segment mới, dùng metadata đánh dấu xóa/cập nhật và hợp nhất các segment về sau.

| Cấu trúc | Phục vụ việc gì? | Kiểu truy cập điển hình |
| --- | --- | --- |
| **Term dictionary** | Tìm danh sách thuật ngữ đã lập chỉ mục | Tra cứu các thuật ngữ của truy vấn |
| **Inverted index / postings** | Từ token tìm document chứa token; có thể có vị trí/tần suất | Full-text `match`, phrase query, tính BM25 |
| **Doc values** | Đọc giá trị theo document/column | Sort, aggregation, script đọc field phù hợp |
| **Stored fields / `_source`** | Trả dữ liệu document cho client | Fetch top hits, xem chi tiết document |
| **Point/BKD structures** | Tìm khoảng giá trị số, ngày, tọa độ theo kiểu field | `range`, geo/range query |
| **Vector structures** | Tìm kiếm gần đúng theo embedding, ví dụ HNSW khi cấu hình phù hợp | kNN/vector search, có thể cần đọc nhiều vùng dữ liệu |
| **Segment metadata/livings docs** | Theo dõi cấu trúc segment, document đã xóa | Khởi tạo reader, lọc document còn hiệu lực |
| **Translog** | Hỗ trợ độ bền thay đổi chưa được commit đầy đủ vào Lucene | Ghi, fsync, phục hồi sau sự cố |

Không nên đồng nhất mọi phần của một truy vấn với một kiểu đọc đĩa duy nhất. Ví dụ:

- Một `term`/`match` query cần đọc term dictionary, postings và thông tin scoring.
- `range` trên số có thể truy cập cấu trúc point/BKD.
- `terms` aggregation đọc giá trị field, thường qua doc values và cấu trúc ordinals phù hợp.
- Việc trả nhiều trường `_source` có thể tăng chi phí **fetch phase** dù query phase nhanh.
- Vector kNN có thể đọc graph, vector data và các cấu trúc phụ; hành vi I/O và bộ nhớ phụ thuộc mapping, engine/phiên bản, cách lượng tử hóa và cấu hình truy hồi.

### 6.1. Một truy vấn thường có hai nhóm công việc khác nhau

```mermaid
flowchart LR
    Q["GET /products/_search"] --> QUERY["Query phase"]
    QUERY --> T["Term dictionary / postings / BKD / vector"]
    T --> SCORE["Tính điểm, lấy top document IDs"]
    SCORE --> FETCH["Fetch phase"]
    FETCH --> SRC["_source / stored fields"]
    SRC --> RESP["Trả hits và aggregation"]
```

Đây là cách mô hình hóa để hiểu I/O, không phải thứ tự I/O cố định cho mọi loại truy vấn. Nếu response chỉ cần thống kê với `size: 0` thì việc fetch `_source` của hits không diễn ra như trường hợp trả danh sách document.

### 6.2. Khi nào một chỉ mục “nằm trong RAM”?

Một số trang tệp thường xuyên truy cập có thể được giữ trong page cache; phần hiếm dùng vẫn nằm trên đĩa. Không có ranh giới tuyệt đối rằng “index phải vừa toàn bộ trong RAM”. Với chỉ mục lớn hơn RAM, ứng dụng vẫn có thể hoạt động tốt nếu **working set** (những trang thực sự truy cập lặp lại) vừa trong bộ nhớ khả dụng và storage có hiệu năng phù hợp.

Ngược lại, một index nhỏ vẫn có thể gây latency nếu truy vấn đắt, mapping sai, cache không ổn định, GC cao hoặc cluster đang merge dữ liệu với tốc độ lớn.

## 7. Đường đọc: cache lạnh, cache ấm và chi phí truy cập đĩa

Hãy xét truy vấn tìm sản phẩm theo tên và lọc theo giá:

```http
GET /products-memory-lab/_search
{
  "size": 10,
  "_source": ["name", "category", "price"],
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ],
      "filter": [
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  }
}
```

Một cách nhìn đơn giản về thời gian thực thi:

```text
Tổng thời gian request
 ≈ network + queue + scheduling
   + CPU xử lý truy vấn
   + thời gian đọc dữ liệu Lucene (RAM hoặc đĩa)
   + fetch + hợp nhất kết quả + serialization
```

Đây là cách phân rã để **định hướng đo lường**, không phải công thức cộng chính xác cho mọi hệ thống; một phần công việc có thể chạy song song.

### 7.1. Cache lạnh (*cold*)

Khi các trang dữ liệu chưa nằm trong page cache, kernel phải đọc từ thiết bị lưu trữ. Độ trễ có thể tăng đặc biệt với nhiều truy cập nhỏ và rải rác (random I/O), dữ liệu phân tán trên nhiều segment hoặc nhiều shard.

Một index vừa được tạo hoặc sau khi node mới tham gia cluster có thể xuất hiện nhiều lần đọc đĩa. Tuy vậy, **khởi động lại tiến trình Elasticsearch không luôn làm page cache biến mất** vì cache thuộc hệ điều hành, và khởi động node còn ảnh hưởng nhiều yếu tố khác.

### 7.2. Cache ấm (*warm*)

Khi các trang được truy cập nhiều đã có trong RAM, Lucene có thể đọc nhanh hơn; query/request cache và các cấu trúc đã xây dựng cũng có thể làm giảm chi phí. Thời gian đo sau nhiều lần chạy thường phản ánh **cả warmup của hệ thống**, chứ không phải riêng filesystem cache.

Muốn kết luận hiệu ứng của page cache, cần xem thêm **disk reads, major faults, cache/reclaim và activity của hệ thống**. Chỉ nhìn một con số `took` giảm không chứng minh được nguyên nhân.

### 7.3. Chi phí random I/O và sequential I/O

Đọc tìm kiếm thường có thể truy cập các đoạn dữ liệu rải rác. Ghi segment và merge thường tạo các luồng đọc/ghi lớn, tuần tự hơn, nhưng hành vi phụ thuộc dữ liệu và filesystem. SSD/NVMe thường xử lý random I/O tốt hơn HDD; tuy nhiên SSD cũng có giới hạn băng thông, IOPS, queue depth và latency, đặc biệt khi đồng thời chạy indexing, merge và search.

Thước đo cần theo dõi gồm:

- **IOPS**: số thao tác đọc/ghi mỗi giây.
- **Throughput**: số byte đọc/ghi mỗi giây.
- **Latency**: thời gian của một thao tác I/O.
- **Queue depth / I/O pressure**: lượng công việc chờ hoặc bị nghẽn.
- **Read/write mix**: tỷ lệ hoạt động đọc so với ghi.
- **Working set và cache hit**: lượng tệp được tái sử dụng trong RAM.

Một ổ đĩa có thông số throughput cao chưa chắc cho latency tốt khi phải xử lý rất nhiều random reads nhỏ.

## 8. Đường ghi: indexing buffer, translog, refresh, flush và merge

Không nên chỉ nhìn tìm kiếm khi nói về chi phí đĩa. Elasticsearch vừa phục vụ đọc vừa có thể nạp document mới, cập nhật, xóa và định kỳ hợp nhất segment.

### 8.1. Khi một document được ghi

Ở mức khái quát, một lần ghi document trải qua các cơ chế:

1. Request đến shard chịu trách nhiệm; nội dung được xử lý thành cấu trúc Lucene trong bộ đệm lập chỉ mục.
2. Thao tác được ghi vào **translog** để hỗ trợ phục hồi các thay đổi chưa được commit đầy đủ vào Lucene.
3. Theo chính sách độ bền, translog được đồng bộ với lưu trữ (**fsync**) vào những thời điểm thích hợp; hành vi mặc định thường ưu tiên độ bền theo request, nhưng cần xem cấu hình thực tế.
4. Một lần **refresh** mở các segment mới để searcher nhìn thấy document mới. Đây là cơ chế **near real-time search**.
5. **Flush/Lucene commit** và vòng đời translog giúp tạo điểm khôi phục bền vững; **merge** về sau hợp nhất nhiều segment để tối ưu hoạt động đọc/ghi và thu hồi dữ liệu đã xóa.

```mermaid
flowchart TB
    W["Index/Bulk request"] --> IB["Indexing buffer trong JVM"]
    W --> TL["Translog trên filesystem"]
    IB --> RF["Refresh: tạo/mở segment có thể tìm kiếm"]
    RF --> SG[("Lucene segments")]
    SG --> MR["Background merge"]
    MR --> NS[("Các segment hợp nhất")]
    TL --> FS["Fsync theo chính sách độ bền"]
    SG --> FL["Flush / Lucene commit"]
```

Sơ đồ lược giản để phân biệt vai trò. Thứ tự, tính đồng thời và chi tiết ghi thực tế phức tạp hơn, có replication và nhiều shard tham gia; **refresh không đồng nghĩa fsync** và **flush không đồng nghĩa merge**.

### 8.2. Phân biệt ba hoạt động dễ nhầm

| Hoạt động | Mục đích chính | Có ảnh hưởng I/O? | Điều thường bị hiểu sai |
| --- | --- | --- | --- |
| **Refresh** | Làm thay đổi đã lập chỉ mục trở nên nhìn thấy được trong tìm kiếm | Có thể tạo/mở segment và thêm chi phí hệ thống | “Refresh là bảo đảm ghi bền vững” |
| **Flush** | Commit trạng thái Lucene và quản lý vòng đời translog | Có ghi dữ liệu và đồng bộ trên storage | “Flush chỉ là làm kết quả search mới hơn” |
| **Merge** | Hợp nhất segment, xử lý phần dữ liệu đã xóa/cập nhật | Đọc segment cũ, ghi segment mới; có thể tiêu tốn nhiều I/O | “Merge là thao tác nhẹ và nên gọi thủ công thường xuyên” |

**Merge** có thể tạo **write amplification**: ngoài byte gốc từ dữ liệu mới, hệ thống có thể phải đọc rồi ghi lại nhiều segment trong quá trình hợp nhất. Nếu đang ingest khối lượng lớn, merge có thể cạnh tranh thiết bị lưu trữ với truy vấn đang chạy.

### 8.3. Vì sao không nên ép refresh liên tục?

Ví dụ trong lab, ta hay dùng:

```http
PUT /products-memory-lab/_doc/101?refresh=wait_for
{
  "name": "Tai nghe Bluetooth chống ồn",
  "category": "audio",
  "price": 1490000,
  "created_at": "2026-11-01"
}
```

`refresh=wait_for` yêu cầu đợi đến khi lần refresh liên quan khiến ghi được nhìn thấy trong search. Nó thường phù hợp khi **kiểm thử cần đọc ngay sau ghi**. Trong pipeline nạp nhiều document, ép refresh quá thường xuyên có thể tạo thêm segment nhỏ, tăng công việc merge và làm giảm hiệu năng.

Hãy phân biệt:

- **Ghi thành công:** API xác nhận thao tác theo cơ chế độ bền đã cấu hình.
- **Search nhìn thấy document:** phụ thuộc refresh.
- **Commit/flush:** thuộc cơ chế duy trì điểm phục hồi của Lucene.
- **Replica:** tăng tính sẵn sàng và phục hồi khi shard/node lỗi.
- **Snapshot:** sao lưu độc lập, không thay thế bằng replica hoặc translog.

## 9. Ba lớp cache khác nhau trong Elasticsearch

Khi cần tối ưu truy vấn, có ít nhất ba cơ chế cache dễ bị nhầm:

| Cơ chế | Nằm chủ yếu ở đâu? | Đơn vị được cache | Khi nào hữu ích? |
| --- | --- | --- | --- |
| **OS filesystem cache** | RAM do kernel quản lý | Trang dữ liệu của tệp Lucene | Khi nhiều truy vấn cần đọc lại vùng chỉ mục giống nhau |
| **Node query cache** | JVM heap, giới hạn bởi cấu hình | Kết quả phù hợp điều kiện truy vấn ở mức segment trong các tình huống đủ điều kiện | Filter lặp lại trên dữ liệu ít thay đổi |
| **Shard request cache** | JVM heap, giới hạn bởi cấu hình | Kết quả cấp shard của search request đủ điều kiện, thường là tìm kiếm thống kê `size: 0` | Dashboard/aggregation chạy lặp lại và ổn định |

Ngoài ra còn fielddata/global ordinals cùng các dạng cấu trúc dữ liệu có chi phí bộ nhớ riêng. Không phải mọi cache đều do ứng dụng điều khiển trực tiếp.

### 9.1. Điều gì khiến cache không có tác dụng?

- Query/cache key thay đổi liên tục do timestamp động, phân trang hoặc tham số khác nhau.
- Truy vấn không đủ điều kiện sử dụng query/request cache.
- Refresh và segment lifecycle khiến một số cache cần cập nhật hoặc bị vô hiệu hóa.
- Working set vượt khả năng chứa của cache, gây **eviction**.
- Shard quá nhiều, truy vấn phân tán quá rộng, áp lực heap hoặc OS memory cao.
- Dữ liệu được cập nhật liên tục nên kết quả của truy vấn ít được tái sử dụng.

**Tăng heap không đồng nghĩa tăng hit rate của filesystem cache.** Một query cache lớn hơn có thể có lợi cho một workload nhưng cũng làm giảm RAM còn lại cho page cache.

### 9.2. Chú ý tới cache khi dùng aggregation

Một dashboard chạy lặp lại aggregation trên cùng dữ liệu ít cập nhật có thể được hưởng lợi từ shard request cache khi search đủ điều kiện. Nhưng truy vấn có `now`, dữ liệu liên tục thay đổi, aggregation nặng hoặc refresh thường xuyên có thể không được cache theo cách bạn kỳ vọng.

Cần xem cache hit/miss, eviction, thời gian xử lý và tần suất refresh trước khi thay đổi thiết lập. Nếu một aggregation có cardinality cao gây áp lực heap, chỉ “bật cache” không giải quyết được nguyên nhân gốc.

## 10. Phân bổ RAM giữa heap và filesystem cache

Elasticsearch có khả năng tự xác định kích thước heap trong nhiều môi trường và phiên bản hiện đại. Nếu có thể, nên **bắt đầu từ cấu hình heap tự động được hỗ trợ**, sau đó đo thực tế. Với môi trường phải cấu hình thủ công, kinh nghiệm thường dùng là **không dành hết RAM cho JVM heap** và để chỗ cho filesystem cache.

### 10.1. Một ví dụ có tính minh họa

Giả sử host có **32 GiB RAM**, chỉ chạy một data node Elasticsearch và rất ít tiến trình khác. Ta có thể dành khoảng **16 GiB** cho JVM heap theo một điểm xuất phát tham khảo, còn phần RAM khác cho native memory, OS và page cache.

Đây **không phải công thức bảo đảm tối ưu** cho mọi cụm:

- Cấu hình và vai trò node thay đổi nhu cầu heap.
- Tỷ lệ đọc/ghi, kích thước working set và số shard ảnh hưởng nhu cầu page cache.
- JVM/Elasticsearch có ràng buộc về compressed ordinary object pointers (compressed oops); ngưỡng hiệu quả phụ thuộc JVM và cấu hình, không nên lấy một “con số tối đa” cố định áp dụng cho mọi phiên bản.
- RAM cho OS, native và ứng dụng khác phải được trừ ra trước khi xem lượng còn lại dành cho cache.
- Container bị giới hạn RAM thấp hơn host: giá trị này cần được tính theo **memory limit mà node thực sự nhìn thấy**.

Một cách nhìn về ngân sách bộ nhớ:

```text
RAM vật lý / giới hạn container
  ≈ JVM heap
    + native/direct/stack/JVM overhead
    + filesystem cache khả dụng
    + OS và tiến trình khác
```

Đây chỉ là **mô hình lập ngân sách**, không phải phép cộng chính xác trong mọi công cụ đo; có thể có hạch toán chồng lấn đối với trang file-backed.

### 10.2. Nếu tăng heap từ 16 GiB lên 28 GiB thì sao?

Có thể giảm GC hoặc circuit breaker nếu workload thực sự thiếu heap. Tuy nhiên, phần RAM còn lại cho page cache, native/OS và các tiến trình khác trở nên nhỏ hơn. Với workload tìm kiếm trên index lớn, cache miss và disk reads có thể tăng; toàn node thậm chí **chậm hơn**.

Vì thế, quyết định phải dựa trên cả:

- Heap sau GC, GC pause và breaker.
- Disk read latency, major faults và page reclaim.
- Throughput/latency ở mức ứng dụng.
- Kích thước/index layout, số shard, lượng working set nóng.
- Số node mỗi host và giới hạn bộ nhớ trên VM/container.

### 10.3. Khi nào nên bổ sung RAM hoặc data node?

Nếu heap ổn, CPU chưa quá tải nhưng truy vấn bị giới hạn bởi I/O, tăng RAM khả dụng cho page cache hoặc phân phối dữ liệu sang các data node với working set nhỏ hơn **có thể** cải thiện hiệu năng.

Tuy nhiên, thêm node không tự giúp nếu:

- Số shard hoặc routing không cho phép phân phối tải hợp lý.
- Storage dùng chung vẫn là nút thắt.
- Truy vấn tạo quá nhiều phép đọc hoặc fetch không cần thiết.
- Cluster phải chịu thêm overhead metadata và network.
- Một truy vấn đơn vốn bị giới hạn bởi xử lý tuần tự hoặc độ trễ một nguồn dữ liệu.

Hãy đo trước/sau trên cùng workload, tránh kết luận từ một phép đo đơn lẻ.

## 11. Quan sát vấn đề bằng Elasticsearch API

### 11.1. Kiểm tra mức heap và RAM theo node

```http
GET /_cat/nodes?v&h=name,ip,heap.percent,ram.percent,cpu,load_1m
```

Trong phản hồi CAT, `heap.percent` phản ánh mức dùng heap tại thời điểm lấy mẫu, còn `ram.percent` liên quan tới RAM hệ thống mà node nhìn thấy; nó có thể cao vì OS cache.

Muốn phân tích tự động, ưu tiên các API JSON thay vì parse bảng CAT:

```http
GET /_nodes/stats/jvm,fs,indices,breaker?pretty
```

Các nhóm dữ liệu đáng chú ý:

| Nhóm trong node stats | Tín hiệu cần xem | Diễn giải ban đầu |
| --- | --- | --- |
| `jvm.mem` | Heap used/max và vùng nhớ JVM | Heap cao kéo dài, ít headroom |
| `jvm.gc.collectors` | Số lần và thời gian GC | GC tăng có tương quan với latency không? |
| `indices.segments` | Bộ nhớ cấu trúc segment, số segment | Segment/metadata có tăng nhiều không? |
| `indices.fielddata` | Bộ nhớ fielddata và eviction | Aggregation/sort có gây gánh nặng heap? |
| `indices.query_cache` | Hit, miss, eviction, memory | Filter được tái dùng hiệu quả không? |
| `indices.request_cache` | Hit, miss, eviction, memory | Search/aggregation đủ điều kiện có được cache không? |
| `indices.search` | Số lượt tìm kiếm, thời gian và current | Search đang chậm/ùn ứ ở đâu? |
| `indices.indexing` | Số lượng/thời gian lập chỉ mục | Indexing có đang chạy mạnh không? |
| `indices.merges` | Merge current/total/time và bytes | Merge có chiếm I/O không? |
| `indices.refresh` / `indices.flush` | Số lần/thời gian hoạt động | Tần suất flush/refresh có bất thường? |
| `fs` | Dung lượng đĩa và một số thống kê I/O tùy môi trường | Disk đầy, hoạt động đọc/ghi cao? |
| `breaker` | Trạng thái bộ ngắt bảo vệ bộ nhớ | Có truy vấn vượt dự toán bộ nhớ không? |

Tên trường con và dữ liệu được trả về thay đổi theo phiên bản, hệ điều hành và loại node; không phải mọi môi trường đều cung cấp số liệu I/O giống nhau.

Có thể giới hạn thống kê:

```http
GET /_nodes/stats/indices/search,segments,query_cache,request_cache,fielddata,merges,refresh,flush?pretty
```

Với một index đang thử nghiệm:

```http
GET /products-memory-lab/_stats/search,segments,merges,refresh,flush,translog?pretty
GET /_cat/segments/products-memory-lab?v
```

Dùng `_cat/segments` để xem số segment, kích thước và trạng thái theo shard. **Không** suy ra “ít segment luôn tốt hơn” rồi force-merge một index đang ghi: merge thủ công có thể tốn nhiều disk và tăng write amplification về sau.

### 11.2. Quan sát query cache và request cache

```http
GET /_nodes/stats/indices/query_cache,request_cache?pretty
```

Một số metrics là **bộ đếm tích lũy** từ khi node khởi chạy; muốn hiểu tải hiện tại, hãy đo **chênh lệch theo thời gian**. Ví dụ, 10.000 cache hit tổng cộng không cho biết 5 phút gần nhất cache có còn hiệu quả hay không.

Hit rate cao cũng chưa chắc nghĩa là latency ứng dụng thấp: một số request có thể vẫn tốn fetch, aggregation khác, network hoặc bị queue.

### 11.3. Dùng Search Profile đúng mục đích

```http
GET /products-memory-lab/_search
{
  "profile": true,
  "query": {
    "match": {
      "name": "tai nghe"
    }
  }
}
```

**Search Profile API** giúp phân tích thời gian thực thi các thành phần query trên shard. Profile có chi phí bổ sung và không phản ánh toàn bộ thời gian end-to-end của request, ví dụ không thể dùng riêng nó để kết luận độ trễ mạng hoặc từng lần cache miss trên storage.

Kết hợp profile với node stats, chỉ số I/O của hệ điều hành và số đo latency phía client. Để kiểm tra sự cố JVM, cũng có thể dùng hot threads khi thích hợp:

```http
GET /_nodes/hot_threads?threads=3
```

Hot threads hữu ích cho dấu hiệu CPU/GC/đồng bộ luồng, nhưng không thay thế profiler hay I/O metrics.

## 12. Quan sát từ hệ điều hành và container

Các công cụ dưới đây phù hợp với máy Linux chạy Elasticsearch. Trên Docker Desktop/WSL2 hoặc Kubernetes, cần quan sát **đúng Linux VM/container và cgroup** nơi node thực thi, thay vì chỉ nhìn Task Manager trên Windows.

```bash
# RAM tổng quan: chú ý available, không chỉ free
free -h

# Bộ nhớ, swap, CPU và một số hoạt động I/O theo mẫu
vmstat 1 5

# Disk utilization, await/latency và queue; thường cần gói sysstat
iostat -xz 1 5

# Xem trường chi tiết như Cached, MemAvailable
grep -E 'MemTotal|MemAvailable|Cached|SwapTotal|SwapFree' /proc/meminfo
```

Đây là lệnh **quan sát**, không thay đổi dữ liệu Elasticsearch. Tên thiết bị, trường chỉ số và tính sẵn có phụ thuộc hệ điều hành/công cụ.

| Tín hiệu từ OS | Cần diễn giải như thế nào? |
| --- | --- |
| `MemAvailable` giảm sâu kéo dài | Kernel còn ít khả năng đáp ứng bộ nhớ mới mà không reclaim mạnh |
| Swap-in/swap-out diễn ra thường xuyên | Truy cập bộ nhớ có thể chậm nghiêm trọng; xem lại RAM và cấu hình swap |
| Major page faults tăng | Có thể phải nạp trang file-backed từ storage; cần đối chiếu disk reads và tiến trình |
| Disk read bytes/IOPS tăng đồng thời search latency tăng | Có dấu hiệu truy vấn đang chịu chi phí đọc I/O |
| Disk write bytes và merge time tăng | Ingest/merge có thể cạnh tranh I/O với search |
| I/O await, queue tăng kéo dài | Thiết bị/hạ tầng storage có thể đang nghẽn |
| Container memory gần limit, OOM kill | Bài toán bộ nhớ cấp container, kể cả khi heap chưa chạm `-Xmx` |

**Không nên cố làm “page cache trống” bằng cách drop cache trên host dùng chung** chỉ để thử nghiệm. Thao tác đó ảnh hưởng các tiến trình khác và có thể làm sai kết luận vì trạng thái hệ thống thay đổi mạnh. Muốn đo cold/warm một cách khoa học, cần môi trường kiểm thử cô lập, phương pháp đo lặp lại và kiểm soát tác vụ nền.

## 13. Thực hành có kiểm soát: đo trước và sau khi dữ liệu được truy cập

Bài lab này thiên về **quan sát hành vi**, không khẳng định một thời gian đáp ứng cố định. Giả định bạn có index `products-memory-lab` ở mục 4 và cluster thử nghiệm có đủ tài nguyên.

### Bước 1 — Thêm dữ liệu mẫu

```http
PUT /products-memory-lab/_doc/102?refresh=wait_for
{
  "name": "Bàn phím cơ không dây",
  "category": "accessories",
  "price": 890000,
  "created_at": "2026-11-02"
}

PUT /products-memory-lab/_doc/103?refresh=wait_for
{
  "name": "Tai nghe chụp tai có micro",
  "category": "audio",
  "price": 990000,
  "created_at": "2026-11-03"
}
```

Bạn có thể nạp thêm dữ liệu hợp lệ bằng Bulk API nếu cần khối lượng đủ lớn để quan sát I/O. Không suy luận hiệu năng production từ ba document: dữ liệu nhỏ gần như chắc chắn không đại diện cho working set thực.

### Bước 2 — Ghi nhận baseline

```http
GET /_nodes/stats/jvm,fs,indices?pretty
GET /products-memory-lab/_stats/search,segments,merges,refresh?pretty
GET /_cat/segments/products-memory-lab?v
```

Ghi thời gian và tải hệ thống. Nếu có quyền truy cập host Linux, đồng thời đo `iostat`/`vmstat`. Lưu ý thời điểm, số shard/segment, trạng thái index và các request nền.

### Bước 3 — Thực hiện cùng một truy vấn nhiều lần

```http
GET /products-memory-lab/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "filter": [
        { "term": { "category": "audio" } }
      ]
    }
  }
}
```

Chạy theo một khoảng thời gian/khối lượng lặp phù hợp với lab, đo `took` và **latency phía client**. Có thể xem bộ đếm query/request cache và disk reads trước/sau.

Đừng mặc định rằng việc lần chạy sau nhanh hơn chứng minh **chỉ** filesystem cache có tác dụng; còn có JIT warmup, search cache, scheduling và sự thay đổi tải.

### Bước 4 — So sánh với truy vấn có aggregation

```http
GET /products-memory-lab/_search
{
  "size": 0,
  "aggs": {
    "categories": {
      "terms": { "field": "category", "size": 10 }
    },
    "avg_price": {
      "avg": { "field": "price" }
    }
  }
}
```

Truy vấn `size: 0` không fetch document hits như một danh sách kết quả thông thường. Nếu chạy lặp lại trên dữ liệu không đổi và đủ điều kiện, request cache có thể phát huy tác dụng. Quan sát cache hit/miss, heap, GC và latency.

### Bước 5 — Đưa thêm thao tác ghi để tạo cạnh tranh I/O

Trong lab riêng, gửi một đợt Bulk gồm số document vừa phải và chạy truy vấn trong lúc ingest. Quan sát `indices.merges`, `refresh`, throughput ghi, disk writes, queue/await và query latency.

**Không force-merge, xóa volume, dừng node hoặc xóa cache toàn host** để tạo hiệu ứng khi chưa có môi trường kiểm thử cô lập. Những thao tác này có thể gây tốn tài nguyên hoặc mất dữ liệu nếu thực hiện nhầm trên hệ đang dùng.

### Bước 6 — Ghi lại kết quả thực nghiệm

| Mốc đo | Search latency client | `took` | Heap/GC | Disk reads | Disk writes/merge | Ghi chú |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline | … | … | … | … | … | … |
| Query lặp lại | … | … | … | … | … | … |
| Aggregation lặp lại | … | … | … | … | … | … |
| Query + Bulk | … | … | … | … | … | … |

So sánh bằng **phân bố nhiều mẫu** (ví dụ trung vị, p95) thay vì chọn một lần đo nhanh/chậm nhất. Nếu dữ liệu quá nhỏ để thấy biến động đáng kể, ghi rõ giới hạn của bài lab thay vì tạo số liệu giả.

## 14. Chẩn đoán ba tình huống thực tế

### Trường hợp A: heap cao, GC tăng, search chậm

**Triệu chứng:** `heap.percent` cao kéo dài, sau GC vẫn không giảm nhiều; xuất hiện breaker hoặc GC pause; aggregation trên trường cardinality lớn đang chạy.

**Các bước điều tra:**

1. Xem `jvm.gc`, `fielddata`, `segments`, cache memory và breaker.
2. Kiểm tra mapping: có bật fielddata trên `text`? Có aggregation `terms` với kích thước bucket quá lớn?
3. Kiểm tra số lượng shard/index và những truy vấn tạo nhiều object.
4. Giảm tiêu thụ heap ở truy vấn/mapping trước, rồi đánh giá nhu cầu thay đổi heap hoặc phân tải.

**Vì sao không nên chỉ tăng heap?** Heap lớn hơn có thể làm page cache nhỏ đi, còn nguồn tiêu tốn heap gốc vẫn tồn tại.

### Trường hợp B: heap ổn nhưng disk reads cao và p95 tăng

**Triệu chứng:** heap/GC không bất thường; disk I/O await tăng, major faults cao, query latency tăng trong lúc tìm trên index lớn.

**Các khả năng:**

- Working set của Lucene vượt RAM khả dụng cho page cache.
- Các node hoặc ứng dụng khác trên host gây memory reclaim.
- Truy vấn chọn quá nhiều shard/index, fetch quá nhiều `_source` hoặc đọc những vùng dữ liệu không được tái sử dụng.
- Storage có random-read latency cao hoặc bị tải nền tranh chấp.

**Hướng xử lý:** đo OS cache và disk I/O; giảm phạm vi truy vấn, tối ưu fetch/sort/aggregation, cân nhắc SSD, tăng RAM hoặc phân tán data node nếu kiểm thử chứng minh có lợi.

### Trường hợp C: tìm kiếm chậm trong lúc ingest lớn

**Triệu chứng:** throughput ghi tăng, merge time/size tăng, disk writes và queue cao; search latency xấu đi nhưng heap không nhất thiết đầy.

**Các khả năng:**

- Indexing và merge cạnh tranh băng thông/IOPS với search.
- Refresh quá thường xuyên tạo nhiều segment nhỏ.
- Số shard và pipeline ingest không phù hợp.
- Storage không đủ tốc độ cho tải đọc/ghi kết hợp.

**Hướng xử lý:** đo `indices.indexing`, `merges`, `refresh`, disk I/O; điều chỉnh kích thước và concurrency Bulk, chiến lược refresh hợp lý, cân bằng shard/host và năng lực lưu trữ. Không ép merge thủ công như phương pháp chữa cháy mặc định.

## 15. Nguyên tắc tối ưu trước khi thay đổi cấu hình bộ nhớ

| Nhóm giải pháp | Khi nào cân nhắc | Điều cần đánh giá |
| --- | --- | --- |
| **Giữ heap hợp lý** | GC hoặc breaker có bằng chứng thiếu heap | Headroom cho native/OS/page cache, cấu hình tự động |
| **Tăng RAM vật lý hoặc memory limit** | Working set nóng bị đẩy khỏi RAM, có memory pressure | Hiệu quả giảm disk reads và giảm latency |
| **Ưu tiên storage có random I/O tốt** | Cache miss nhiều, SSD/HDD là nút thắt | IOPS, latency, throughput và tải nền |
| **Giảm số shard/segment không cần thiết** | Nhiều index nhỏ, coordination overhead, merge nặng | Kế hoạch index/shard, tính toàn vẹn và chi phí di chuyển |
| **Tối ưu Query DSL và phạm vi tìm** | Truy vấn quét rộng, fetch/sort/aggregation lớn | `profile`, shard count, latency và relevance |
| **Thiết kế mapping phù hợp** | Fielddata cao, doc values không được dùng hiệu quả | Kiểu field, analyzer, khả năng reindex |
| **Điều tiết indexing** | Merge cạnh tranh I/O với search | Bulk batch, concurrency, refresh, ingest schedule |
| **Phân tán dữ liệu sang node mới** | Node quá tải, shard có thể phân phối, storage độc lập | Network, rebalance, cluster overhead và HA |
| **Theo dõi cache có điều kiện** | Dashboard/filter lặp lại | Cache hit/miss/eviction, tốc độ refresh |

### 15.1. Những việc dễ làm tình hình xấu đi

- Gán **gần như toàn bộ RAM** cho `-Xmx` rồi cho rằng node không cần filesystem cache.
- Giảm heap quá thấp khi workload có aggregation hoặc indexing phức tạp.
- Bật fielddata trên hàng loạt trường `text` để sửa lỗi aggregation mà không xem memory cost.
- Tăng số shard vô hạn với kỳ vọng tìm kiếm luôn chạy song song nhanh hơn.
- Chạy `_forcemerge` thường xuyên trên index đang ghi để “dọn” segment; merge quá mức có thể tăng I/O và tạo segment lớn khó quản lý.
- Tắt các cơ chế bảo vệ bộ nhớ, ép tắt swap hoặc thay đổi sysctl mà không đánh giá ảnh hưởng lên hệ điều hành/container.
- Nhìn `ram.percent=95` rồi kết luận hết RAM mà không kiểm tra `MemAvailable`, swap và disk pressure.
- Dựa vào một lần query warm để cam kết SLA cho workload thực tế.

### 15.2. Vì sao replica không thay thế page cache?

Replica shard có **các bản tệp Lucene riêng** trên node khác. Tùy cách điều phối, một search có thể sử dụng bản primary hoặc replica. Replica giúp phân phối khả năng đọc và tăng tính sẵn sàng, nhưng mỗi node vẫn cần tài nguyên bộ nhớ/I/O riêng; cache nóng ở node A không tự nhiên “chuyển sang” node B.

Khi một node gặp sự cố, truy vấn chuyển sang replica có thể chạm vào các trang chưa được cache trên node thay thế. Do đó, failover có thể kéo theo biến động latency ngay cả khi cluster vẫn đáp ứng request.

Và quan trọng hơn, **replica không phải bản sao lưu**: thay đổi hoặc xóa document có thể được phản ánh ở replica; muốn có điểm khôi phục độc lập cần **snapshot** được cấu hình và kiểm tra phù hợp.

## 16. Liên hệ với các chủ đề khác của module Elasticsearch

- **Mapping và analyzer:** quyết định cách văn bản được phân tích, cấu trúc postings/term dictionary và dữ liệu cần đọc; mapping kém có thể tăng I/O hoặc heap.
- **Query DSL và relevance scoring:** quyết định những posting lists, BKD points, document values hay trường `_source` nào được truy cập; BM25 cần thống kê từ vựng từ chỉ mục.
- **Aggregation:** thường dùng doc values và cấu trúc heap trung gian; cardinality cao có thể gây memory pressure.
- **Vector search:** dữ liệu vector và cấu trúc tìm kiếm gần đúng có kiểu truy cập bộ nhớ/đĩa khác full-text; đo trên mô hình embedding, cấu hình index và phiên bản cụ thể.
- **Quản trị shard:** shard là Lucene index độc lập; quá nhiều shard có chi phí heap, segment, file handle và điều phối.
- **Hiệu năng:** tốc độ chịu tác động đồng thời của CPU, heap, filesystem cache, storage, network và thiết kế truy vấn.
- **Bảo mật/sao lưu:** filesystem cache không thay thế quyền truy cập, encryption hay snapshot; các tệp có thể nằm trên ổ đĩa và cần bảo vệ đúng mức.
- **Java / Spring Data Elasticsearch:** client có thể điều chỉnh batch size, concurrency và hình dạng Query DSL, nhưng không trực tiếp điều khiển kernel page cache của server.

Sự liên hệ này giúp bạn nhận biết có những “lỗi tưởng như do Elasticsearch chậm” nhưng nguyên nhân là **cách dữ liệu được lập chỉ mục**, **khối lượng công việc đồng thời** hoặc **cấu hình bộ nhớ của máy chạy Elasticsearch**.

## 17. Câu hỏi tự kiểm tra và bài tập tư duy

### Câu hỏi 1 — Phân biệt heap với page cache

Một node có `heap.percent=55`, `ram.percent=96` nhưng `MemAvailable` còn đáng kể và không có swap activity. Có đủ bằng chứng để kết luận node thiếu RAM hay cần tăng heap không?

**Gợi ý:** `ram.percent` bao gồm lượng RAM dùng cho cache; xem xu hướng và chỉ số OS thay vì một ảnh chụp thời điểm.

### Câu hỏi 2 — Tăng heap có thể làm search chậm hơn?

Một data node 32 GiB RAM được tăng heap từ 12 GiB lên 28 GiB. GC giảm nhưng disk reads và p95 search latency tăng. Hãy giải thích một nguyên nhân hợp lý và đề xuất các chỉ số xác nhận.

**Gợi ý:** phân bổ RAM giữa heap, native, OS và filesystem cache thay đổi.

### Câu hỏi 3 — Vì sao `size: 0` có thể giúp?

Dashboard chỉ cần tổng sản phẩm theo category và giá trung bình. Tại sao dùng `size: 0` thường phù hợp hơn việc trả 10.000 hits rồi nhóm ở client? Dữ liệu nào có thể vẫn phải được Elasticsearch đọc?

**Gợi ý:** phân biệt fetch `_source` với query/aggregation; nghĩ đến doc values và request cache.

### Câu hỏi 4 — Refresh, flush và merge

Một ứng dụng gọi `refresh=true` cho từng document trong luồng ingest lớn. Chuyện gì có thể xảy ra với số segment và chi phí merge? Vì sao refresh không đồng nghĩa dữ liệu được snapshot?

### Câu hỏi 5 — Tìm nguyên nhân bằng bằng chứng

Bạn thấy `search` tăng độ trễ nhưng CPU bình thường. Hãy nêu ít nhất **ba phép đo độc lập** để phân biệt:

1. Thiếu heap/GC.
2. Page cache bị thu hồi thường xuyên.
3. Đĩa đang bận vì merge hoặc I/O khác.

### Bài tập thực hành — Bảng chẩn đoán

Điền dự đoán rồi xác minh bằng chỉ số trên môi trường thực nghiệm:

| Tình huống | Heap/GC | Page cache hoặc disk read | Merge/write I/O | Giả thuyết |
| --- | --- | --- | --- | --- |
| Truy vấn đầu sau khi nhiều dữ liệu được chạm lần đầu | … | … | … | … |
| Query lặp lại trên index không đổi | … | … | … | … |
| Aggregation cardinality cao | … | … | … | … |
| Bulk ingest lớn chạy đồng thời search | … | … | … | … |
| Một node replica mới nhận lưu lượng đọc | … | … | … | … |

Chú ý: mỗi dòng có **nhiều nguyên nhân khả dĩ**. Kết luận cần gắn với số đo thực tế và phiên bản Elasticsearch, thay vì áp một đáp án tuyệt đối cho mọi máy.

**Ghi nhớ:** Elasticsearch cần **cân bằng** giữa JVM heap để xử lý truy vấn/lập chỉ mục và RAM cho **filesystem cache** để Lucene đọc segment hiệu quả. Mọi lần cache miss có thể biến truy cập dữ liệu thành I/O tới ổ đĩa; đồng thời ingest, refresh và merge cũng cạnh tranh tài nguyên lưu trữ. Muốn tối ưu, hãy đo **heap + GC + cache/reclaim + I/O + latency ứng dụng** cùng nhau, rồi điều chỉnh dữ liệu, truy vấn, bộ nhớ hoặc storage theo nút thắt đã xác nhận.

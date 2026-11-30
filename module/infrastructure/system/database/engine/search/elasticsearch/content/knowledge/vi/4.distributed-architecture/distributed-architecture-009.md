# Phân biệt khả năng chịu lỗi, khả năng mở rộng và độ trễ tìm kiếm trong Elasticsearch

Elasticsearch là hệ thống lưu trữ và tìm kiếm document phân tán. Một cluster có thể chia dữ liệu thành **primary shard**, tạo **replica shard** và phân bổ các bản sao trên nhiều **node**. Kiến trúc này giúp hệ thống có cơ sở để chịu lỗi, tăng năng lực lưu trữ/xử lý và phục vụ truy vấn. Tuy vậy, **chịu lỗi**, **mở rộng** và **độ trễ tìm kiếm** là ba mục tiêu khác nhau: thêm node hoặc replica có thể có lợi cho mục tiêu này nhưng chưa chắc cải thiện mục tiêu khác.

Bài học thuộc chương **Kiến trúc phân tán** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối kiến thức shard/replica với mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, tối ưu truy vấn, bảo mật, sao lưu và ứng dụng Java/Spring Data Elasticsearch. Sau bài học, bạn có thể:

1. Giải thích chính xác **fault tolerance/availability**, **scalability** và **search latency**, phân biệt chúng với tính bền vững dữ liệu và độ mới của kết quả.
2. Mô tả đường đi của một truy vấn giữa coordinating node và các shard copies.
3. Phân tích replica, primary shard, cluster-manager quorum, failure domain và tài nguyên dự phòng ảnh hưởng thế nào đến khả năng chịu lỗi.
4. Chọn giữa mở rộng theo chiều dọc, thêm data node, tăng replica và thay đổi thiết kế shard khi gặp áp lực lưu trữ hoặc QPS.
5. Đo độ trễ bằng p50/p95/p99, throughput, saturation và kiểm tra bằng REST API thay vì suy luận từ số node.

> **Phạm vi:** Ví dụ hướng tới Elasticsearch 8.19/9.x ở mô hình **self-managed** hoặc Elastic Cloud Hosted có hỗ trợ tương đương. Với **Elastic Cloud Serverless**, Elastic tự quản lý node, shard, replica và tự mở rộng; các thao tác trực tiếp lên phân bổ shard và cấu hình node trong bài không áp dụng theo cách tương tự.

## 1. Ba thuộc tính không đồng nghĩa

| Thuộc tính | Câu hỏi trọng tâm | Đơn vị/tiêu chí thường dùng | Biện pháp kiến trúc thường liên quan |
|---|---|---|---|
| **Khả năng chịu lỗi** (*fault tolerance*) và **tính sẵn sàng** (*availability*) | Khi node, ổ đĩa, vùng triển khai hoặc đường mạng bị lỗi, ứng dụng có tiếp tục đọc/ghi được không? | Tỷ lệ request thành công, uptime, RTO, RPO, thời gian phục hồi, vùng lỗi chịu được | Replica trên node/vùng khác, master quorum, routing nhiều endpoint, capacity dự phòng, snapshot |
| **Khả năng mở rộng** (*scalability*) | Khi dữ liệu hoặc lượng request tăng, hệ thống có tăng năng lực mà vẫn đáp ứng yêu cầu không? | QPS/RPS, throughput index, dung lượng, số request đồng thời, chi phí mỗi đơn vị tải | Thêm data node, chọn shard phù hợp, replica cho read capacity, nâng CPU/RAM/SSD |
| **Độ trễ tìm kiếm** (*search latency*) | Một request search mất bao lâu từ lúc bắt đầu đến khi có kết quả? | Millisecond, **p50/p95/p99**, timeout rate; kèm tải đo | Tối ưu Query DSL/mapping, cache, shard layout, CPU, I/O, giảm fan-out và contention |

**Ba quan sát điển hình:**

- Cluster có **3 node, replica đầy đủ, health green** có thể chịu lỗi một node nếu cấu hình quorum, phân bổ bản sao và tài nguyên đúng; nhưng một aggregation rất nặng vẫn có **p99 cao**.
- Cluster có **rất nhiều node** nhưng chỉ **1 primary shard, không replica** không tự biến thành hệ thống chịu lỗi hay mở rộng tốt cho workload của index đó.
- Truy vấn chạy **30 ms** trên một node trong lab vẫn có thể ngừng hoàn toàn khi node đó hỏng. Độ trễ thấp không chứng minh tính sẵn sàng.

Phân biệt thêm hai khái niệm dễ lẫn:

- **Durability/độ bền dữ liệu:** dữ liệu đã ghi có được giữ lại khi lỗi hay không. Replica hỗ trợ khôi phục sau hỏng một node, nhưng xóa nhầm hoặc ghi dữ liệu sai vẫn có thể được sao chép sang các replica. Vì vậy **replica không thay thế snapshot/backup**.
- **Freshness/độ mới dữ liệu:** thời gian từ khi document được ghi đến khi tìm kiếm nhìn thấy nó. Elasticsearch là hệ thống *near-real-time search*; thời gian chờ **refresh** không phải độ trễ **thực thi một truy vấn search**. Hai đại lượng nên được đo riêng.

## 2. Nền tảng kiến trúc: cluster, node, primary và replica

### 2.1. Một index được chia và nhân bản như thế nào?

Một **index** logic được chia thành một hoặc nhiều **primary shard**. Mỗi document được định tuyến đến **một** primary shard logic. Mỗi primary có thể có không, một hoặc nhiều **replica** chứa bản sao dữ liệu của cùng logical shard.

Ví dụ index có **3 primary shards** và **1 replica cho mỗi primary**:

```text
                     INDEX: learning_articles
                 3 primaries, 1 replica mỗi primary

                 Logical shard 0: [P0] [R0]
                 Logical shard 1: [P1] [R1]
                 Logical shard 2: [P2] [R2]

   Node A / AZ-1          Node B / AZ-2          Node C / AZ-3
   +---------------+      +---------------+      +---------------+
   | P0            |      | R0            |      | P1            |
   | R1            |      | P2            |      | R2            |
   +---------------+      +---------------+      +---------------+

   P = primary copy; R = replica copy; AZ = availability zone
   Các bản sao cùng số shard ở hai node khác nhau.
```

Số shard copies dự kiến là:

\[
\text{Số bản sao shard} = P \times (1 + R)
\]

với \(P\) là số primary shards của index và \(R\) là số replicas **trên mỗi primary**. Ví dụ \(3\times(1+1)=6\) shard copies; đây là phép đếm **bản sao logic được cấu hình**, không bảo đảm tất cả đã cấp phát thành công trên cluster thực tế.

**Số primary shards** quyết định cách chia dữ liệu ban đầu, không thể tùy ý tăng bằng lệnh cập nhật `index.number_of_shards` thông thường sau khi tạo index. Khi cần thay đổi cấu trúc chia dữ liệu, xem các quy trình **split/shrink/reindex và chuyển alias** theo điều kiện từng API. **Số replicas** là cài đặt động: có thể điều chỉnh `index.number_of_replicas` trong giới hạn tài nguyên và điều kiện cấp phát.

### 2.2. Vai trò node không giống nhau

| Vai trò | Nhiệm vụ | Liên hệ với ba thuộc tính |
|---|---|---|
| **Data node** | Lưu shard và thực thi index/search/aggregation trên shard | Cung cấp dung lượng, CPU/I/O và nơi đặt các bản sao chịu lỗi |
| **Master-eligible node** | Tham gia bầu master và xuất bản cluster state | Quyết định khả năng cluster tiếp tục điều phối khi node mất |
| **Elected master** | Điều phối trạng thái cluster, phân bổ shard và cập nhật metadata | Nếu master hỏng, cluster cần bầu lại thành công |
| **Coordinating node** | Nhận request, phân phát đến shard copies, tổng hợp kết quả | Có thể ảnh hưởng độ trễ, CPU/memory và tải mạng ở bước hợp nhất |
| **Ingest node** | Xử lý ingest pipeline trước khi index | Ảnh hưởng throughput ingest và độ trễ ghi, không thay thế replica |

Một node có thể giữ **nhiều vai trò**, kể cả vừa data vừa master-eligible và coordinating. Không phải mọi cluster cần một node riêng chỉ để coordinate. Khi thiết kế production, vai trò nên dựa vào kích thước cluster và dạng tải.

## 3. Khả năng chịu lỗi: có bản sao là cần, nhưng chưa đủ

### 3.1. Khi data node bị lỗi

Trong sơ đồ trên, giả sử **Node B** ngừng hoạt động:

1. Cluster phát hiện node mất và các shard copies trên B không còn phục vụ.
2. `R0` bị mất nhưng `P0` trên A vẫn còn; `P2` bị mất nhưng `R2` trên C còn và có thể được **promote thành primary**.
3. Nếu cluster vẫn có **master quorum** và client kết nối được đến node khỏe, phần dữ liệu có bản sao còn tồn tại có thể tiếp tục được phục vụ sau khi cluster cập nhật trạng thái.
4. Một thời gian cluster có thể **yellow** do thiếu replica. Elasticsearch tìm cách tạo bản sao thay thế trên các node đủ điều kiện, nếu còn dung lượng và luật phân bổ cho phép.

Đây là khả năng **chịu lỗi một node trong một cấu hình cụ thể**, không phải cam kết rằng mọi request đều thành công trong quá trình chuyển đổi. Một số request đang chạy có thể lỗi hoặc cần retry; năng lực còn lại cũng giảm vì mất CPU, RAM và I/O của node B.

Màu health và điều chúng xác nhận:

| Màu | Trạng thái cấp phát shard | Điều **không** thể suy ra |
|---|---|---|
| **Green** | Mọi primary và replica shards được cấp phát | Không bảo đảm HA nếu toàn bộ node ở cùng vùng lỗi; không bảo đảm latency hay backup |
| **Yellow** | Mọi primary được cấp phát, nhưng có replica chưa được cấp phát | Không đồng nghĩa toàn bộ truy vấn lỗi; index vẫn có thể tìm kiếm, nhưng giảm mức dự phòng |
| **Red** | Ít nhất một primary shard chưa được cấp phát | Không nhất thiết *mọi* index không hoạt động, nhưng một phần dữ liệu có thể không truy cập được |

Ví dụ **một node + một replica**: primary có thể hoạt động nhưng replica không được đặt trên cùng node với primary; index thường **yellow**. Đổi replica về 0 có thể giúp index chuyển green, song **mất khả năng chịu lỗi node**. Đừng điều chỉnh con số chỉ để có health green trên môi trường production.

### 3.2. Quorum của master: điều kiện độc lập với dữ liệu replica

Elasticsearch dùng **voting configuration** để bầu elected master và chấp nhận thay đổi cluster state; quyết định cần **đa số** phiếu. Một bản sao dữ liệu còn tồn tại không đủ để hệ thống hoạt động bình thường nếu cluster không bầu được master.

Theo hướng dẫn Elastic, một cluster HA cần **ít nhất ba master-eligible nodes**, trong đó **ít nhất hai không phải voting-only**. Ví dụ với 3 voting nodes, 2 node còn sống tạo được quorum; một cluster chỉ có 2 master-eligible nodes không thể bảo đảm tiếp tục hoạt động nếu một node mất. Voting-only node có thể dùng làm node thứ ba để phá thế hòa, nhưng bản thân nó không thể trở thành elected master.

Vì vậy, khi đánh giá chịu lỗi phải xem **đồng thời**:

1. Có bản sao **mỗi** logical shard trên các node/vùng lỗi khác nhau?
2. Có đủ **master quorum** để điều phối cluster sau sự cố?
3. Client có đường kết nối dự phòng (load balancer hoặc nhiều endpoint) và timeout/retry hợp lý?
4. Các node sống sót có đủ CPU/RAM/disk/network để vừa phục vụ lưu lượng vừa recovery?
5. Có snapshot để phục hồi trước lỗi logic, xóa nhầm, mã độc hoặc mất toàn bộ bản sao?

### 3.3. Chịu lỗi node chưa chắc chịu lỗi vùng

**Failure domain** là phạm vi có thể cùng gặp một lỗi: máy chủ vật lý, rack, availability zone, vùng địa lý hoặc nhóm mạng/điện chung. Hai shard copies đặt trên hai VM khác nhau nhưng cùng một host vật lý vẫn có thể cùng bị mất khi host đó hỏng.

Trong **self-managed**, có thể sử dụng **shard allocation awareness** theo thuộc tính zone/rack để phân bố primary và replica sang các vùng lỗi khác nhau. Elastic Cloud Hosted/Enterprise quản lý awareness theo cấu hình vùng của deployment; không tự áp các thông số node attribute giống hệt self-managed. Nếu cần chống mất **toàn bộ một zone**, còn phải cân nhắc nơi đặt master votes, capacity, mạng và traffic routing.

**Replica không phải snapshot:** lỗi ứng dụng xóa nhầm index, cập nhật sai document hoặc xóa dữ liệu qua API sẽ ảnh hưởng đến cluster dù có replica. Snapshot định kỳ và **kiểm thử restore** là tầng phục hồi khác. Cũng không thể coi mọi cấu hình có replica là bảo đảm **RPO=0, RTO=0**; đây là kết quả cần kiểm chứng theo thiết kế và kịch bản lỗi.

## 4. Khả năng mở rộng: tăng dữ liệu, tăng lượng truy vấn và tăng ingest

### 4.1. Phân biệt vertical và horizontal scaling

**Vertical scaling (scale up):** tăng CPU, RAM, disk hoặc năng lực I/O cho một node. Ưu điểm là không nhất thiết phải tăng shard count, có thể giảm contention trên node hiện tại. Giới hạn là trần cấu hình một máy, chi phí phần cứng và thao tác nâng cấp.

**Horizontal scaling (scale out):** thêm data node, phân bố shard copies và tải lên nhiều node. Đây là cơ chế quan trọng của Elasticsearch, nhưng **thêm node không tự bảo đảm index sử dụng được thêm CPU** nếu số lượng primary/replica và ràng buộc allocation khiến dữ liệu không phân bố sang node mới.

| Áp lực chính | Thay đổi có thể cân nhắc | Lợi ích kỳ vọng | Đánh đổi/điều kiện |
|---|---|---|---|
| Dữ liệu tăng, disk sắp đầy | Thêm data node, ILM/retention, thay đổi thiết kế index/shard | Thêm dung lượng, phân bố shard | Cần shard phù hợp để cân bằng; recovery và rebalancing tiêu tốn mạng, I/O |
| Truy vấn đồng thời tăng, CPU cao | Thêm replica trên node khác, thêm data node | Thêm **shard copies** có thể phục vụ các request search song song | Thêm dung lượng cho bản sao, tăng chi phí ingest/refresh và cache |
| Một query đơn lẻ quá chậm | Tối ưu DSL/mapping, giảm số shard liên quan, tăng CPU/I/O/cache hoặc đổi thiết kế dữ liệu | Giảm công việc của từng query | Replica nhiều hơn **không bảo đảm** query đơn nhanh hơn |
| Ingest throughput thấp | Tối ưu bulk size, pipeline, refresh, phân bố primary shards, tài nguyên | Tăng tốc ghi | Replica cũng nhận hoạt động ghi; bulk quá lớn có thể gây áp lực |
| Index quá nhiều shard nhỏ | Consolidation, rollover/ILM, shrink/reindex khi phù hợp | Giảm overhead metadata, heap và search fan-out | Đòi hỏi kế hoạch dữ liệu/index lifecycle |
| Shard quá lớn và khó di chuyển | Điều chỉnh thiết kế cho index mới, rollover, split/reindex khi hỗ trợ | Rút ngắn recovery hoặc phân bố dữ liệu tốt hơn | Nhiều shard hơn làm tăng overhead; cần benchmark theo dữ liệu thực |

### 4.2. Primary shard và replica giải quyết những gì?

Giả sử có index **1 primary**:

```text
Tình huống A: 1 data node
Node A: [P0]                         => 1 copy

Tình huống B: 3 data nodes, vẫn 1 primary, 0 replica
Node A: [P0]   Node B: [ ]   Node C: [ ]
                                        => 1 copy, node mới không nhận shard này

Tình huống C: 3 data nodes, 1 primary + 2 replicas
Node A: [P0]   Node B: [R0]  Node C: [R0]
                                        => 3 copies phục vụ read, có dự phòng
```

Trong tình huống C, các request tìm kiếm **khác nhau** có thể được phân phối tới các shard copies khác nhau, giúp tăng **throughput hoặc khả năng xử lý đồng thời** khi có đủ tài nguyên. Tuy nhiên, **một request search thông thường chỉ chọn một bản sao cho mỗi logical shard**; request không đồng thời tìm cả ba copies rồi cộng kết quả. Thêm replica không nhân ba tốc độ **một** truy vấn. Có trường hợp nhiều replica làm giảm hiệu suất vì tranh CPU, heap, page cache và lưu trữ.

Nếu index có nhiều primary shard, một request search có thể chạy trên nhiều shard theo cơ chế phân tán; điều này tạo cơ hội song song nhưng đồng thời tăng **fan-out**, overhead coordinator, network, search thread pool và heap. Mỗi shard thường thực thi một phép tìm kiếm trên một thread; tăng shard quá mức có thể **giảm throughput và tăng latency**.

**Quy tắc:** chọn số primary shard theo **kích thước dữ liệu, mô hình tăng trưởng, phân bố truy vấn và recovery time**; chọn replica theo **mục tiêu chịu lỗi và read capacity**. Không tồn tại công thức số node = số shard tối ưu cho mọi workload.

### 4.3. Scale được đo bằng hiệu năng khi tải tăng

Một hệ thống được coi là mở rộng tốt khi tăng tài nguyên làm tăng công suất xử lý **ở một mức latency được chấp nhận**. Cần benchmark ở nhiều mức tải, ví dụ 20, 50, 100, 200 requests/giây và đo p95/p99 ở cùng tỷ lệ cache hit, loại truy vấn, kích thước index và mức ingest.

Nếu sau khi thêm node, throughput chỉ tăng 10% nhưng p99 tăng mạnh, có thể hệ thống đã chạm giới hạn ở nơi khác: coordinator, hot shard, storage, mạng, aggregation, script, fan-out, kết nối ứng dụng hoặc cache. Chỉ nhìn số node và CPU trung bình sẽ bỏ sót các nút nghẽn này.

## 5. Độ trễ tìm kiếm hình thành như thế nào?

### 5.1. Đường đi của một request Search API

```text
Client (Java / Spring Boot / Kibana)
        |
        | HTTP request + TLS + network
        v
Coordinating node
        |
        | Chọn một eligible copy của mỗi logical shard
        +----------+----------+----------+
        v          v          v
     Shard 0    Shard 1    Shard 2
       query      query      query
        |          |          |
        +----------+----------+
        |    reduce / merge top hits, aggregations
        v
   Fetch phase (lấy _source / fields khi cần)
        |
        v
Coordinating node gửi response về client
```

Ở dạng tìm kiếm phổ biến, coordinator phân phát **query phase** đến các shard cần thiết, hợp nhất kết quả, sau đó **fetch phase** lấy dữ liệu từ các shard chứa hit được chọn. Cấu hình và loại truy vấn có thể thêm giai đoạn hoặc tối ưu đặc biệt; sơ đồ này giúp hình dung **scatter/gather**, không phải bản đồ chi tiết của mọi API. Khi truy vấn aggregation, coordinator còn phải thực hiện thao tác giảm/gộp bucket giữa các shard.

Thời gian phản hồi có thể được diễn giải ở mức khái niệm:

\[
T_{\text{client}} \approx T_{\text{network/TLS}} +
T_{\text{coordination}} + T_{\text{shard work}} +
T_{\text{fetch/reduce}} + T_{\text{transfer}}
\]

Thành phần **shard work** xảy ra đồng thời ở nhiều nơi và phụ thuộc shard chậm nhất/giới hạn song song, nên không được cộng đơn giản mọi thời gian của từng shard hoặc coi công thức trên là một mô hình đo chính xác.

### 5.2. Search latency, throughput và queueing

| Chỉ số | Định nghĩa thực tế | Ý nghĩa |
|---|---|---|
| **End-to-end latency** | Thời gian ứng dụng đo từ gửi request đến nhận được toàn bộ phản hồi (hoặc thời điểm hoàn tất được định nghĩa) | Phản ánh trải nghiệm client, mạng, TLS, retry và server |
| **`took`** trong `_search` | Số mili-giây server báo cho thực thi truy vấn | Hữu ích chẩn đoán phía Elasticsearch; không bao gồm toàn bộ network và xử lý ứng dụng |
| **p50/p95/p99** | Phân vị latency ở 50%, 95%, 99% request | p95=200ms nghĩa là khoảng 95% request hoàn thành trong ≤200ms trong mẫu đo, **không** phải trung bình 200ms |
| **Throughput/QPS** | Số query/request được phục vụ mỗi giây | Đo khả năng tải, cần xét cùng phân phối độ trễ và lỗi |
| **Concurrency** | Số request đang xử lý cùng thời điểm | Tăng concurrency có thể dẫn đến queueing và làm p99 xấu đi |
| **Timeout/error/rejection rate** | Tỷ lệ request thất bại hoặc bị từ chối | Latency thấp của các request **thành công** có thể đánh lừa nếu bỏ qua request lỗi |

**Lưu ý đặc biệt:** nếu request bị timeout, dropped hay retry, không loại khỏi báo cáo SLO mà không định nghĩa rõ cách xử lý. Một dashboard chỉ vẽ p95 của request 200 OK có thể nhìn rất đẹp ngay khi người dùng liên tục nhận lỗi.

### 5.3. Vì sao một truy vấn có thể chậm?

1. **Truy vấn đắt:** wildcard leading, nhiều điều kiện, script, high-cardinality aggregation, nested join, truy vấn vector kNN trên tập lớn hoặc lấy quá nhiều hits.
2. **Mapping/analyzer chưa phù hợp:** tìm trên field sai kiểu, không có keyword cho lọc/aggregation, script thay vì tiền tính trường cần thiết.
3. **Sharding không hợp lý:** quá nhiều shard nhỏ dẫn đến overhead, hoặc shard quá lớn/hot shard làm chậm phần công việc trọng yếu.
4. **CPU, heap, GC, filesystem cache, disk I/O:** shard nóng không nằm trong page cache, ổ đĩa chậm, memory pressure và merge/background work.
5. **Nhiều request đồng thời:** search thread pool và queue bị đầy, coordinator phải gộp nhiều kết quả, tiến trình ingest/refresh cạnh tranh tài nguyên.
6. **Mạng và topology:** coordinator, data node và client ở xa; mất node dẫn đến request được chuyển đường, shard recovery tạo tải bổ sung.
7. **Cấu hình truy vấn:** `size` quá lớn, deep pagination bằng `from/size`, tra nhiều index không cần thiết, lấy `_source` nặng, không dùng filter hiệu quả.

Tăng số replicas có thể giúp phân tải giữa nhiều truy vấn nhưng không tự sửa Query DSL tốn CPU hoặc độ lớn một hit. Ngược lại, tối ưu mapping/query có thể giảm latency mạnh dù không tăng node.

### 5.4. Caching và adaptive replica selection

Elasticsearch có nhiều tầng cache: **filesystem cache** của hệ điều hành, **query cache**, **request cache** và các cơ chế liên quan. Chạy một query nhiều lần trên dữ liệu đã được làm nóng cache có thể nhanh hơn nhiều lần đầu tiên. Khi benchmark, cần tách **cold cache** và **warm cache**.

Theo mặc định, Elasticsearch dùng **adaptive replica selection** để chọn shard copy đủ điều kiện dựa trên latency trước đó, thời gian xử lý truy vấn và hàng đợi của node, cùng quy tắc allocation awareness. Cơ chế này có thể giảm search latency khi có lựa chọn replica tốt hơn. Tuy nhiên nó **không thay thế capacity planning, cache sizing hay tối ưu query**.

Một vài tham số có ích để nghiên cứu:

- `preference` trong Search API giúp định hướng thứ tự shard copies, hữu ích khi muốn cache ổn định theo user/session; không nên vô tình biến nó thành điểm nóng.
- `max_concurrent_shard_requests` giới hạn số shard requests song song trên mỗi node cho một search; điều chỉnh nên dựa trên benchmark, vì cả quá cao và quá thấp đều có thể ảnh hưởng kết quả.
- `_search` với `profile: true` giúp phân tích các phần thực thi Query DSL trên shard, nhưng **Profile API tạo thêm overhead** và không phản ánh tất cả network, queue, thời gian fetch hay coordinator; không dùng số liệu profile làm thước đo latency production.

## 6. Phân tích các tình huống đánh đổi

### Tình huống A — “Có replica rồi, vì sao p99 vẫn cao?”

Cluster có 3 data nodes, mỗi primary có 1 replica và health green. Search p99 tăng khi chạy `terms aggregation` có nhiều bucket.

**Giải thích:** replica cải thiện độ sẵn sàng của shard copies và có thể phân tải các request, nhưng **độ phức tạp aggregation** và reduce trên coordinator vẫn còn. Cần đo thời gian truy vấn, số shard được hit, thread pool, heap, CPU, I/O và cấu trúc aggregation. Hành động hợp lý có thể là lọc dữ liệu sớm, giảm cardinality/bucket, thay mapping hoặc thiết kế index, rồi benchmark lại.

### Tình huống B — “Thêm ba node nhưng index vẫn chậm”

Index chỉ có 1 primary và 0 replica, workload search tập trung vào index đó. Thêm node không tự di chuyển một phần logical shard lên node khác dưới dạng nhiều primary. Hệ thống có thêm tài nguyên nhưng **index có thể vẫn tập trung trên một data node**.

**Giải thích:** muốn tăng read concurrency có thể thêm replica trên node phù hợp; muốn chia dữ liệu thành nhiều primary cần kế hoạch split/reindex/index lifecycle tương ứng. Trước khi làm, phải xác định query đơn chậm do shard lớn hay do quá nhiều truy vấn đồng thời.

### Tình huống C — “Có hai node và một replica, mất một node có HA không?”

Primary và replica ở hai data nodes khác nhau. Xét **dữ liệu**, một bản sao vẫn sống sau mất một node. Nhưng nếu chỉ có **hai master-eligible nodes** thì quorum không bảo đảm khi mất một node. Nếu client chỉ kết nối đến node vừa hỏng, mọi request cũng thất bại dù node còn lại giữ shard.

**Giải thích:** HA là thuộc tính **toàn đường đi** gồm data copies, master coordination, network/load balancer và capacity sau lỗi. Một cấu hình nhỏ có hai data nodes và node thứ ba chỉ giữ vai trò voting-only có thể giải quyết phần quorum, tùy thiết kế và tài nguyên.

### Tình huống D — “Cluster vừa mất node, p99 tăng”

Trước lỗi cluster phục vụ 100 QPS với p95 ổn định. Khi một node hỏng, shard copies còn lại tiếp tục đọc nhưng toàn bộ traffic dồn lên ít CPU hơn, đồng thời quá trình recovery tốn disk/network. Vì vậy **availability có thể được duy trì** nhưng **latency tăng** và throughput dự phòng giảm.

**Giải thích:** không chỉ benchmark ở trạng thái đủ node; cần đo **degraded mode** sau mất một failure domain và đảm bảo năng lực dư đủ lớn cho SLO trong giai đoạn phục hồi.

### Tình huống E — “Document index xong nhưng search chưa thấy”

Lệnh index thành công, ngay sau đó chạy `_search` chưa thấy document mới. Đây có thể là hiện tượng **refresh chưa diễn ra**, khác với việc request `_search` có thời gian thực thi lâu.

**Giải thích:** dùng `refresh=wait_for` khi trường hợp nghiệp vụ thực sự cần read-after-search-visibility, hoặc thiết kế cơ chế chờ refresh phù hợp. Không liên tục gọi `_refresh` cho từng document trong production vì refresh có chi phí tài nguyên; tăng refresh interval cũng là đánh đổi giữa ingest throughput và độ mới dữ liệu.

## 7. Thực hành bằng Elasticsearch REST API

Mục tiêu lab: **quan sát cấu hình shard/replica**, đo một số chỉ số tìm kiếm và biết ranh giới của từng phép đo. Các lệnh sau dùng **Kibana Dev Tools → Console**, tài khoản có quyền tạo index/ghi dữ liệu và xem trạng thái cluster. Tạo một index riêng tên `da_arch_lab`; **không dừng node, không xóa index ngoài lab và không điều chỉnh cluster-wide settings** trong bài.

### Bước 1 — Tạo index minh họa

```http
PUT /da_arch_lab
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "published_at": { "type": "date" }
    }
  }
}
```

Đây là cấu hình để **quan sát phân bổ**, không phải khuyến cáo mặc định mọi index cần 3 primary. Với lab một data node, health thường **yellow** vì không thể đặt replica cùng primary trên chính node đó. Nếu bạn có ba data nodes, health có thể green nếu tài nguyên và các điều kiện phân bổ phù hợp.

### Bước 2 — Index tài liệu mẫu

```http
PUT /da_arch_lab/_doc/1?refresh=wait_for
{
  "title": "Elasticsearch lưu trữ document phân tán",
  "category": "architecture",
  "published_at": "2026-11-29"
}

PUT /da_arch_lab/_doc/2?refresh=wait_for
{
  "title": "Tìm kiếm toàn văn và relevance scoring",
  "category": "search",
  "published_at": "2026-11-29"
}

PUT /da_arch_lab/_doc/3?refresh=wait_for
{
  "title": "Aggregation và phân tích dữ liệu",
  "category": "analytics",
  "published_at": "2026-11-29"
}
```

`refresh=wait_for` giúp document xuất hiện ở lần refresh tiếp theo trước khi chuyển sang bước search. Đây là lựa chọn cho tính dễ quan sát của lab; với luồng ingest lớn, phải benchmark chi phí và chiến lược refresh riêng.

### Bước 3 — Quan sát fault tolerance và shard placement

```http
GET /_cluster/health/da_arch_lab?level=shards
GET /da_arch_lab/_settings?filter_path=*.settings.index.number_of_shards,*.settings.index.number_of_replicas
GET /_cat/shards/da_arch_lab?v=true&h=index,shard,prirep,state,node
GET /_cat/nodes?v=true&h=name,roles,cpu,heap.percent
```

Hãy ghi nhận:

- `number_of_nodes` của cluster và trạng thái `green`/`yellow`/`red` của index.
- Mỗi shard có một dòng primary (`p`) và một dòng replica (`r`) trong CAT shards khi hệ thống hiển thị đầy đủ; replica có thể ở trạng thái `UNASSIGNED`.
- Nếu có nhiều node, primary và replica **cùng shard ID** có nằm trên các node khác nhau không?
- Khi xem node roles, cluster có cơ chế master quorum phù hợp với thiết kế HA mong muốn chưa?

Một kết quả minh họa cho **index 3 primaries, 1 replica** trên cluster một node là có 3 primary `STARTED` và 3 replica `UNASSIGNED`. Đây là ví dụ, không phải kết quả bắt buộc trong mọi cluster.

Với replica đang unassigned, API dưới đây có thể giải thích nguyên nhân phân bổ (nếu có quyền):

```http
POST /_cluster/allocation/explain
{
  "index": "da_arch_lab",
  "shard": 0,
  "primary": false
}
```

Nếu replica shard số 0 đã được cấp phát thì request có thể không còn phù hợp cho trạng thái unassigned; chỉ dùng khi tình huống tương ứng thật sự tồn tại. Không tự “chữa” lỗi phân bổ bằng cách tắt allocation awareness.

### Bước 4 — Quan sát một truy vấn tìm kiếm

```http
GET /da_arch_lab/_search
{
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  },
  "track_total_hits": true,
  "size": 10
}
```

Kỳ vọng document số 1 khớp từ khóa “Elasticsearch”. Đọc các trường `took`, `timed_out`, `_shards.total`, `_shards.successful`, `_shards.failed` và `hits.hits`. Search chạy trên **một copy đủ điều kiện của mỗi logical shard liên quan**, không nhân đôi hit chỉ vì có replica.

Thử một aggregation để đối chiếu tính chất công việc:

```http
GET /da_arch_lab/_search
{
  "size": 0,
  "query": {
    "match_all": {}
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
```

Kỳ vọng có ba bucket `architecture`, `search`, `analytics`, mỗi bucket một document. Dùng `size=0` giảm phần hit cần truyền về nhưng aggregation vẫn thực thi. Với dữ liệu nhỏ, `took` rất thấp và không đủ để rút kết luận hiệu năng production.

### Bước 5 — Thu thập chỉ số vận hành liên quan đến latency

```http
GET /_nodes/stats/indices,thread_pool?filter_path=nodes.*.name,nodes.*.indices.search.*,nodes.*.thread_pool.search.*
GET /da_arch_lab/_stats?filter_path=indices.*.primaries.search.*,indices.*.primaries.store.size_in_bytes
GET /_cluster/health?filter_path=status,number_of_nodes,active_shards,unassigned_shards,relocating_shards,initializing_shards
```

Quan sát các nhóm số liệu:

| Số liệu | Câu hỏi phục vụ |
|---|---|
| `indices.search.query_total` và `query_time_in_millis` | Tổng số query phase và thời gian đã tích lũy trên node/shard |
| `thread_pool.search.active`, `queue`, `rejected` | Có nguy cơ nghẽn do số truy vấn đồng thời/hàng đợi không? |
| `_shards.failed`, `timed_out` trong phản hồi search | Truy vấn có bị timeout hoặc lỗi một phần không? |
| `_cluster/health`: `relocating_shards`, `initializing_shards` | Cluster có đang recovery/rebalance, ảnh hưởng tài nguyên không? |
| `took` của từng `_search` | Thời gian server-side một request cụ thể |
| End-to-end latency đo từ Java/app/load generator | Trải nghiệm người dùng cuối, bao gồm mạng và client |

Các thống kê `query_time_in_millis` là **bộ đếm tích lũy**, không phải latency của một request, không dùng để suy ra p95/p99. Muốn thấy p95/p99, cần thu **nhiều quan sát riêng biệt** ở lớp ứng dụng/proxy hoặc hệ thống đo tải và tính phân vị trên từng khoảng thời gian. Các bộ đếm còn có thể reset khi node restart; phải xử lý reset đúng khi tính rate.

### Bước 6 — So sánh cấu hình replica một cách có kiểm soát

**Tùy chọn chỉ cho lab**: thử thay replica trên `da_arch_lab`:

```http
PUT /da_arch_lab/_settings
{
  "index": {
    "number_of_replicas": 0
  }
}

GET /_cluster/health/da_arch_lab
GET /_cat/shards/da_arch_lab?v=true
```

Trên cluster một node, health index có thể chuyển từ yellow sang green do không còn replica cần cấp phát. Điều này **không** chứng minh cấu hình mới chịu lỗi hơn — thực tế index không còn bản sao dự phòng cho primary. Muốn khôi phục số replica trong lab:

```http
PUT /da_arch_lab/_settings
{
  "index": {
    "number_of_replicas": 1
  }
}
```

Không dùng thay đổi replica như “nút tăng tốc” chung cho production. Nếu thử nghiệm throughput, phải so ở **cùng số data nodes, cùng phần cứng, cùng dữ liệu, cùng workload, cùng mức ingest** và quan sát CPU, page cache, disk, queue và p95/p99.

### Bước 7 — Dọn dữ liệu lab khi hoàn tất

```http
DELETE /da_arch_lab
```

Lệnh này xóa index và dữ liệu; chỉ thực hiện với tài nguyên lab do bạn vừa tạo.

## 8. Thiết kế phép đo để phân biệt đúng ba mục tiêu

Một phép đo có thể chứng minh **throughput tăng**, nhưng chưa đủ chứng minh **fault tolerance** hoặc **single-query latency giảm**. Hãy ghi nhận từng mục tiêu một cách độc lập.

| Thử nghiệm | Điều giữ cố định | Số liệu chính | Kết luận hợp lệ |
|---|---|---|---|
| **Chịu lỗi một data node** | Dữ liệu, workload, routing client, mục tiêu HA | Tỷ lệ lỗi, thời gian mất dịch vụ, shard states, quorum, RTO/RPO | Mức chịu lỗi trong **kịch bản đã kiểm thử**, không bảo đảm mọi lỗi khác |
| **Mở rộng đọc** | Query mix, dữ liệu, target latency, số user/connection | QPS tối đa dưới ngưỡng p95/p99 và error rate | Read capacity cải thiện tới mức đo được |
| **Độ trễ một query** | Query, mapping, dữ liệu, cache state, tải đồng thời | p50/p95/p99 end-to-end + `took` | Tối ưu có làm giảm thời gian phản hồi trong điều kiện so sánh không |
| **Mở rộng lưu trữ** | Tốc độ tăng dữ liệu, chính sách retention, kích thước index | Disk use, shard size, thời gian recovery, heap | Dữ liệu có phân bố và phát triển bền vững không |
| **Khả năng xử lý khi mất một node** | QPS, loại query, cluster ban đầu và phần cứng còn lại | p95/p99, timeout, rejected, error rate, recovery time | SLO có giữ được ở **degraded mode** không |

### 8.1. Ví dụ định nghĩa SLO

Ứng dụng tìm bài học bằng Spring Boot có mục tiêu minh họa:

- **Availability:** ít nhất 99,9% request tìm kiếm thành công trong cửa sổ đánh giá đã định.
- **Search latency:** p95 end-to-end của truy vấn tìm kiếm phổ biến ≤ 250 ms ở tải mục tiêu 100 RPS.
- **Độ mới dữ liệu:** 99% document mới hiển thị trong search sau ≤ 5 giây.
- **Chịu lỗi:** sau mất một data node hoặc một AZ theo phạm vi thiết kế, dịch vụ vẫn phục vụ đọc ở mức đáp ứng được mục tiêu.

**Các con số trên chỉ là SLO giả định để luyện tập**, không phải cam kết hiệu năng Elasticsearch. Availability, latency, freshness và degraded-mode là **bốn phép kiểm** khác nhau. SLO thực tế còn phải nêu rõ loại request, tỷ lệ cache nóng/lạnh, vùng mạng, timeout, tập dữ liệu, cách xử lý lỗi và thời gian đo.

### 8.2. Quy trình benchmark công bằng

1. **Xác định workload:** tỷ lệ `match`/`term`/aggregation/vector kNN, `size`, filter, số index được search, tần suất indexing đồng thời, mức truy vấn lặp lại.
2. **Giữ điều kiện so sánh:** cùng tập document và mapping, cùng data growth, cùng công cụ load test, cùng số client connection, loại bỏ biến động bất thường ngoài thử nghiệm.
3. **Đo trạng thái ban đầu:** p50/p95/p99 end-to-end, `took`, QPS, lỗi/timeout, CPU, heap/GC, filesystem cache, disk I/O, network, search thread pool.
4. **Thay đổi một yếu tố có chủ đích:** thêm data node, tăng replicas, đổi shard strategy hoặc tối ưu DSL; ghi rõ thao tác và kỳ vọng.
5. **Chờ phân bổ/recovery ổn định:** không so kết quả warm cluster với cluster đang relocate mà không ghi nhận trạng thái.
6. **Lặp lại nhiều lần:** có cả cold/warm cache, tải thấp/cao và giờ cao điểm dự kiến; so phân vị cùng khoảng đo.
7. **Kiểm tra kịch bản lỗi** trong staging riêng đã chuẩn bị: xác nhận quorum và client failover, quan sát hiệu năng sau sự cố và recovery. Không cố tình làm gián đoạn production để thử.

Elastic có công cụ [Elasticsearch Rally](https://esrally.readthedocs.io/en/stable/) phục vụ benchmark với track/workload xác định. Ngoài số liệu Rally, ứng dụng Java/Spring Boot vẫn nên có metrics riêng để đo **end-to-end latency**, lỗi và retry từ điểm nhìn của người dùng.

## 9. Quyết định kiến trúc theo sự cố quan sát được

| Quan sát | Cần kiểm tra trước | Hướng xử lý có cơ sở |
|---|---|---|
| Cluster yellow trên một node | Replica unassigned có đúng do thiếu node không? | Mở rộng deployment để có node dự phòng; chỉ dùng replica=0 cho lab không cần chịu lỗi |
| Sau mất data node, truy vấn vẫn chạy nhưng chậm | Quorum có ổn không? recovery, CPU/disk/queue thế nào? | Duy trì headroom và phân bố tải; đo p95/p99 ở degraded mode |
| Thêm node mà CPU vẫn dồn trên một node | Index có bao nhiêu primary/replica? Có hot shard/routing lệch không? | Xem shard layout, replica/read distribution hoặc split/reindex có kế hoạch |
| p99 cao, p50 bình thường | Queueing, GC, I/O spikes, slow shards, cold cache, aggregation nặng | Phân tích tail latency và hot shard, tối ưu query/mapping, giảm contention |
| Ingest nhanh nhưng search không thấy document mới ngay | `refresh_interval` và cơ chế refresh thế nào? | Đặt freshness SLO riêng; dùng `refresh=wait_for` đúng chỗ |
| Search throughput chưa tăng khi tăng replica | Đã có data node đủ tài nguyên chưa? Hệ thống có dùng replicas để chia request không? | Đo QPS, CPU/page cache và shard routing; tránh kết luận theo replica count |
| Green nhưng mất một AZ thì ngừng dịch vụ | Replica có cùng failure domain? Master votes có phân tán? Gateway có dự phòng? | Thiết kế awareness/zone, quorum, client routing và capacity theo failure domain |
| Thêm nhiều primary khiến latency xấu đi | Shard count, overhead coordinator/search thread pool, kích thước shard | Đánh giá lại sizing và vòng đời index; giảm fan-out nếu hợp lý |

## 10. Câu hỏi kiểm tra hiểu biết

**Câu 1.** Index có 2 primary, 1 replica/primary. Có bao nhiêu shard copies được cấu hình? Nếu chỉ có một data node thì health index có thể ra sao?  
*Đáp án:* \(2 \times (1+1)=4\) copies; hai replica không được đặt trên cùng node với primary của chúng nên thường **yellow**, nếu hai primary đã active.

**Câu 2.** Một index có một primary, hai replicas trên ba node. Một truy vấn search thông thường có chạy trên cả ba shard copies rồi gộp kết quả không?  
*Đáp án:* Không; thường Elasticsearch chọn **một bản sao đủ điều kiện** cho logical shard ở mỗi request. Các request khác nhau có thể đi tới các copies khác nhau.

**Câu 3.** Vì sao cluster health green không chứng minh chịu lỗi mất một availability zone?  
*Đáp án:* Green chỉ xác nhận shards đã được cấp phát, không xác nhận primary và replicas nằm trên các **failure domains độc lập** hay master quorum, gateway và tài nguyên dự phòng còn đủ sau mất zone.

**Câu 4.** Vì sao thêm replica có thể tăng search throughput nhưng không giảm search latency của một truy vấn đơn?  
*Đáp án:* Replica cung cấp thêm copies để phục vụ **nhiều request**, trong khi một request vẫn chỉ gửi đến một copy của mỗi logical shard; query cost, fan-out và coordinator vẫn quyết định độ trễ.

**Câu 5.** Khi p95 search 100 ms nhưng người dùng nói tài liệu mới chưa thấy ngay, nên điều tra tham số nào?  
*Đáp án:* **Refresh/freshness** và quá trình index, trước khi kết luận search latency có vấn đề.

**Câu 6.** Cluster có hai data nodes lưu primary/replica nhưng chỉ có hai master-eligible nodes. Lý do chưa bảo đảm HA khi mất một node?  
*Đáp án:* Khả năng bầu master có thể mất **quorum**, dù vẫn còn một bản sao dữ liệu. Cần thiết kế voting configuration đủ khả năng chịu lỗi.

**Câu 7.** Benchmark tăng từ 50 lên 200 QPS; p99 tăng 5 lần và search queue dài. Có thể kết luận hệ thống đã mở rộng thành công chỉ vì đạt số request/giây cao hơn?  
*Đáp án:* Chưa. Cần xem **latency SLO, tỷ lệ lỗi/timeout, rejected** và tính bền vững của tải mục tiêu; throughput đơn lẻ chưa đủ.

## 11. Tài liệu tham khảo chính thức

1. [Elasticsearch distributed architecture — cluster, node, shard](https://www.elastic.co/docs/deploy-manage/distributed-architecture).
2. [Shard allocation, relocation và recovery](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery).
3. [Shard allocation awareness theo rack/zone](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery/shard-allocation-awareness).
4. [Quorum và voting configuration của master-eligible nodes](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/modules-discovery-voting).
5. [Resilience in small clusters](https://www.elastic.co/docs/deploy-manage/production-guidance/availability-and-resilience/resilience-in-small-clusters) và [Resilience in larger clusters](https://www.elastic.co/docs/deploy-manage/production-guidance/availability-and-resilience/resilience-in-larger-clusters).
6. [Design for resilience](https://www.elastic.co/docs/deploy-manage/production-guidance/availability-and-resilience).
7. [Node roles và coordinating node](https://www.elastic.co/docs/deploy-manage/distributed-architecture/clusters-nodes-shards/node-roles).
8. [Search shard routing và adaptive replica selection](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-shard-routing).
9. [Tune for search speed: cache, replicas, throughput, latency](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/search-speed).
10. [Size your shards](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/size-shards).
11. [General index settings — refresh interval](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules).
12. [Search API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search), [Cluster health API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-health) và [Nodes stats API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-nodes-stats).
13. [Search Profile API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile) và [Search slow log](https://www.elastic.co/docs/reference/elasticsearch/index-settings/slow-log).

Các tài liệu về node/shard/quorum trong self-managed không nên áp nguyên xi cho Elasticsearch **Serverless**, nơi Elasticsearch tự quản lý phân bổ và autoscaling; luôn kiểm tra tài liệu đúng phiên bản và mô hình triển khai của cluster.

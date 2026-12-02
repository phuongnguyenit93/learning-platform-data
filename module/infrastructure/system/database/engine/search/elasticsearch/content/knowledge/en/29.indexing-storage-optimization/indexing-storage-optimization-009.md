# Thread pool, indexing pressure và lỗi 429

Khi Elasticsearch nhận nhiều thao tác ghi hơn mức cluster có thể xử lý, các request bắt đầu xếp hàng, bộ nhớ dành cho thao tác index tăng và node có thể từ chối công việc mới bằng HTTP `429 Too Many Requests`. Đây là cơ chế backpressure: Elasticsearch báo cho client giảm tốc độ gửi dữ liệu để node có thời gian hoàn tất công việc đang nhận.

Trong module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, nội dung tối ưu ghi và dung lượng cần được nhìn cùng nhau. Tốc độ indexing phụ thuộc vào thread pool, số shard, replica, refresh, merge, ingest pipeline, mapping, CPU, heap, đĩa và mạng. Tăng concurrency ở client có thể tăng throughput đến một ngưỡng, nhưng sau ngưỡng đó nó thường làm queue dài hơn, memory pressure cao hơn và tỷ lệ 429 tăng. Bài này giải thích cách đọc các tín hiệu đó, xử lý lỗi có kiểm soát và điều chỉnh workload theo năng lực thực tế của cluster.

## 1. Đường đi của một thao tác ghi

Một request index, update, delete hoặc bulk có thể đi qua nhiều node và shard. Node nhận request từ client thường đóng vai trò coordinating node: nó phân tích request, chia thao tác theo shard đích và gửi phần việc đến primary shard. Primary thực hiện thay đổi và chuyển các thao tác tương ứng đến replica shard. Sau khi các bước cần thiết hoàn tất, kết quả được trả về client.

```mermaid
flowchart LR
    C[Client / Bulk producer] --> N[Coordinating node]
    N -->|Chia request theo shard| P[Primary shard]
    P -->|Replication| R1[Replica shard 1]
    P -->|Replication| R2[Replica shard 2]
    R1 --> P
    R2 --> P
    P --> N
    N --> C
    N -.-> Q[Thread pool và queue]
    P -.-> I[Indexing pressure]
    R1 -.-> I
    R2 -.-> I
```

Các giai đoạn có thể tiêu thụ tài nguyên trên nhiều node:

- Coordinating node phải nhận payload, phân tích bulk, nhóm thao tác theo shard và quản lý các request đang chờ kết quả.
- Primary shard phải áp dụng mapping, analyzer, ingest hoặc xử lý document, ghi Lucene và điều phối replication.
- Replica shard phải áp dụng các thao tác được replication và ghi dữ liệu cục bộ.
- Refresh và merge tạo thêm công việc nền trên các shard. Merge có thể cạnh tranh CPU và disk I/O với indexing mới.

Một bulk request lớn có thể tạo nhiều shard-level request. Vì thế, chỉ kiểm tra node mà ứng dụng kết nối vào là chưa đủ: primary hoặc replica nằm trên node khác cũng có thể là nơi phát sinh nghẽn.

## 2. Thread pool là gì?

Elasticsearch dùng thread pool để giới hạn số tác vụ thuộc từng nhóm được thực thi đồng thời. Mỗi pool có một số worker thread và thường có queue hữu hạn để giữ các tác vụ đang chờ. Cách tổ chức cụ thể phụ thuộc loại pool và phiên bản Elasticsearch.

Một số pool thường gặp khi điều tra tải:

| Thread pool | Nhóm công việc | Khi nào cần quan sát |
|---|---|---|
| `write` | Thực thi thao tác ghi như index, update và delete trên shard | Bulk indexing hoặc write traffic tăng cao |
| `write_coordination` | Điều phối thao tác ghi ở các phiên bản có pool này | Node nhận nhiều bulk request và phải phân phối đến shard |
| `search` | Thực thi các phần việc tìm kiếm trên shard | Search cạnh tranh CPU với indexing |
| `search_coordination` | Điều phối hoặc reduce kết quả tìm kiếm ở các phiên bản có pool này | Node coordinating bị nhiều request tìm kiếm làm quá tải |
| `get` | Đọc document theo ID | Tải đọc realtime tăng cao |
| `management` | Một số tác vụ quản trị và công việc nền | Theo dõi khi cluster có hoạt động quản trị dày đặc |

Tên và cách phân chia pool có thể thay đổi giữa các phiên bản. Luôn xem danh sách pool thực tế qua API thay vì giả định mọi cluster có cùng tên.

### 2.1. Đọc các chỉ số của thread pool

Các trường quan trọng thường có ý nghĩa như sau:

- `active`: số worker thread đang thực thi công việc tại thời điểm lấy mẫu.
- `queue`: số tác vụ đang chờ được worker xử lý.
- `rejected`: tổng số tác vụ đã bị từ chối kể từ khi node khởi động hoặc bộ đếm được reset.
- `completed`: tổng số tác vụ đã hoàn tất.

Lấy snapshot của các pool trên toàn cluster:

```http
GET _cat/thread_pool?v&h=node_name,name,active,queue,rejected,completed&s=node_name,name
```

Hoặc lấy thống kê dạng JSON để lưu và phân tích theo thời gian:

```http
GET _nodes/stats/thread_pool
```

`active` cao trong một snapshot chưa đủ để kết luận có sự cố. Dấu hiệu đáng chú ý là `queue` liên tục tăng, `active` duy trì ở mức tối đa và `rejected` tăng qua các lần lấy mẫu. Vì `rejected` và `completed` thường là bộ đếm tích lũy, hãy so sánh mức tăng giữa hai thời điểm thay vì chỉ nhìn con số tuyệt đối.

### 2.2. Vì sao queue đầy lại tạo ra HTTP 429?

Khi worker của một pool đều bận, tác vụ mới có thể được đưa vào queue. Nếu queue đạt giới hạn, Elasticsearch từ chối tác vụ thay vì giữ một lượng công việc không giới hạn. Client có thể nhận lỗi `es_rejected_execution_exception` với HTTP status `429`.

Queue là vùng đệm ngắn hạn, không phải năng lực xử lý bổ sung. Queue lớn hơn có thể làm request chờ lâu hơn, tăng lượng công việc đang giữ trong bộ nhớ và khiến độ trễ tăng mạnh khi tải kéo dài. Nếu tốc độ đến liên tục lớn hơn tốc độ xử lý, queue chỉ trì hoãn thời điểm từ chối.

Không nên mặc định tăng queue size là cách sửa lỗi 429. Thread pool được Elasticsearch cấu hình theo loại pool và phiên bản; một số thiết lập là static hoặc không được khuyến nghị thay đổi. Trước khi điều chỉnh bất kỳ thiết lập thread pool nào, cần kiểm tra tài liệu đúng phiên bản và chứng minh rằng giới hạn hiện tại mới là nguyên nhân.

## 3. Indexing pressure bảo vệ bộ nhớ như thế nào?

Thread pool giới hạn số tác vụ đồng thời và queue. **Indexing pressure** theo dõi lượng bộ nhớ mà các thao tác indexing đang sử dụng trên một node. Cơ chế này giúp Elasticsearch từ chối request trước khi các thao tác ghi đang chờ hoặc đang thực thi chiếm quá nhiều heap.

Indexing pressure tính đến công việc ở các giai đoạn của luồng ghi, gồm coordinating, primary và replica. Một request bulk có thể chiếm bộ nhớ trên node nhận request, node primary và các node replica. Vì vậy, node nhận HTTP request không nhất thiết là node duy nhất chịu indexing pressure.

Thiết lập chính thường được nhắc đến là:

```yaml
indexing_pressure.memory.limit: 10%
```

Giá trị mặc định thường là 10% heap trên mỗi node; cần xác nhận với phiên bản đang chạy. Đây là giới hạn cho phần bộ nhớ indexing pressure theo dõi, không phải giới hạn tổng heap của JVM và cũng không phải dung lượng heap có thể cấp phát tùy ý cho ứng dụng. Setting này có thể được điều chỉnh theo phiên bản, nhưng tăng nó không làm node có thêm RAM hoặc CPU.

### 3.1. Các giai đoạn được theo dõi

- **Coordinating:** node nhận request và chuẩn bị, phân phối thao tác đến shard đích. Bulk lớn hoặc quá nhiều request đồng thời có thể làm bộ nhớ ở giai đoạn này tăng.
- **Primary:** primary shard xử lý thao tác ghi. Mapping phức tạp, ingest, phân tích văn bản, document lớn hoặc nhiều thao tác dồn vào cùng shard có thể làm công việc kéo dài.
- **Replica:** replica nhận và áp dụng thao tác replication. Nếu node replica chậm do CPU, heap, disk I/O hoặc network, dữ liệu indexing đang chờ hoàn tất có thể giữ tài nguyên lâu hơn.

Elasticsearch dùng số liệu pressure để áp dụng backpressure ở những giai đoạn phù hợp. Tên trường chi tiết trong Node Stats có thể thay đổi theo phiên bản, nhưng API cung cấp lượng byte đang được sử dụng và các bộ đếm rejection cho những giai đoạn liên quan.

### 3.2. Xem indexing pressure

Lấy thống kê thread pool và indexing pressure trong cùng một lần kiểm tra:

```http
GET _nodes/stats/thread_pool,indexing_pressure
```

Có thể lấy riêng phần indexing pressure để theo dõi định kỳ:

```http
GET _nodes/stats/indexing_pressure
```

Trong kết quả, chú ý các nhóm thông tin về:

- Bộ nhớ hiện đang được giữ cho thao tác indexing.
- Mức sử dụng theo coordinating, primary, replica hoặc nhóm kết hợp mà phiên bản đang cung cấp.
- Tổng số lần từ chối do indexing pressure ở từng giai đoạn.
- Node nào có mức sử dụng hoặc số lần từ chối tăng bất thường.

Đối chiếu các bộ đếm với `thread_pool` và tải CPU, heap, disk, network. Nếu indexing pressure rejection tăng nhưng queue của `write` không đầy, request vẫn có thể bị từ chối bởi giới hạn bộ nhớ. Ngược lại, write queue có thể đầy trong khi indexing pressure chưa chạm ngưỡng. Hai cơ chế bảo vệ các loại tài nguyên khác nhau và có thể cùng xảy ra.

## 4. Hiểu đúng HTTP 429 và lỗi trong Bulk API

HTTP `429 Too Many Requests` cho biết server đang từ chối tải gửi đến. Trong Elasticsearch, một nguyên nhân phổ biến là thread pool queue đầy hoặc indexing pressure vượt giới hạn. Tuy nhiên, không nên suy ra nguyên nhân chỉ từ status code. Cần đọc error type, reason và vị trí request bị lỗi.

### 4.1. Request bị từ chối ở cấp HTTP

Một request có thể bị từ chối trước khi Elasticsearch xử lý các item trong bulk. Khi đó client nhận HTTP 429 cho toàn request và không có danh sách kết quả item để phân loại.

Ví dụ rút gọn:

```json
{
  "error": {
    "type": "es_rejected_execution_exception",
    "reason": "rejected execution ..."
  },
  "status": 429
}
```

Đây là ví dụ cấu trúc lỗi. Nội dung `reason` thực tế phụ thuộc pool, node và phiên bản.

### 4.2. Bulk có thể trả HTTP 200 nhưng một số item bị 429

Bulk API xử lý nhiều thao tác trong một request. Khi request đã được xử lý, response có thể trả HTTP 200 dù một hoặc nhiều item thất bại. Client phải kiểm tra trường `errors` và từng phần tử trong `items`.

```http
POST _bulk
{ "index": { "_index": "products", "_id": "p-100" } }
{ "name": "Keyboard", "price": 850000 }
{ "index": { "_index": "products", "_id": "p-101" } }
{ "name": "Mouse", "price": 320000 }
```

Một response minh họa khi item thứ hai bị từ chối:

```json
{
  "took": 18,
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products",
        "_id": "p-100",
        "status": 201
      }
    },
    {
      "index": {
        "_index": "products",
        "_id": "p-101",
        "status": 429,
        "error": {
          "type": "es_rejected_execution_exception",
          "reason": "rejected execution ..."
        }
      }
    }
  ]
}
```

Client cần giữ quan hệ giữa từng item response và thao tác gốc theo đúng thứ tự trong bulk. Khi response có item-level failure, chỉ đưa những item có thể retry vào batch tiếp theo. Gửi lại toàn bộ batch sẽ lặp lại những thao tác đã thành công và tạo thêm tải không cần thiết.

### 4.3. Phân biệt các nhóm lỗi

| Dấu hiệu | Diễn giải | Hành động ban đầu |
|---|---|---|
| `es_rejected_execution_exception`, status 429 | Pool không nhận thêm tác vụ hoặc cơ chế backpressure từ chối | Kiểm tra thread pool, queue, indexing pressure và node liên quan |
| Indexing pressure rejection | Lượng indexing memory đang được giữ vượt ngưỡng bảo vệ | Giảm bulk concurrency/size, tìm giai đoạn coordinating, primary hoặc replica bị nghẽn |
| Mapping hoặc parsing error, thường là 400 | Document không phù hợp mapping hoặc dữ liệu sai | Sửa document hoặc mapping; không retry vô hạn |
| Version conflict, thường là 409 | Điều kiện version/OCC không còn đúng | Đọc lại dữ liệu hoặc áp dụng chính sách conflict của nghiệp vụ |
| Authentication/authorization error, thường là 401/403 | Thiếu xác thực hoặc quyền | Sửa credentials/role; retry không giải quyết được |
| Timeout hoặc lỗi kết nối | Kết quả có thể chưa rõ client đã nhận hay chưa | Kiểm tra tính idempotent trước khi gửi lại |

Status code là điểm bắt đầu. Luôn giữ lại `error.type`, `error.reason`, index, shard hoặc node liên quan nếu response cung cấp các trường đó.

## 5. Backpressure và retry đúng cách

Khi Elasticsearch trả 429, client nên giảm tốc độ gửi và retry có giới hạn. Retry tức thì theo vòng lặp chặt sẽ tạo thêm request đúng lúc cluster đang quá tải, khiến queue và pressure tăng thêm.

Một chính sách retry tốt có các đặc điểm:

1. Chỉ retry lỗi tạm thời như 429 và một số lỗi 5xx được xác định là có thể phục hồi.
2. Với Bulk API có item response, chỉ retry item thất bại; giữ nguyên thứ tự liên hệ giữa response và thao tác gốc.
3. Dùng exponential backoff: thời gian chờ tăng theo số lần retry, có giới hạn tối đa.
4. Thêm jitter ngẫu nhiên để nhiều producer không cùng thức dậy và gửi lại tại một thời điểm.
5. Đặt giới hạn số lần retry và tổng thời gian retry. Khi vượt giới hạn, đưa item vào dead-letter queue hoặc luồng xử lý lỗi để điều tra.
6. Giảm concurrency hoặc kích thước batch khi 429 tăng; retry không thay thế việc giảm tải đầu vào.

Ví dụ về lịch chờ, chỉ mang tính minh họa:

| Lần retry | Backoff cơ sở |
|---:|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1.600 ms |

Có thể thêm jitter vào mỗi khoảng chờ và đặt một mức trần. Các con số cần được điều chỉnh theo SLA, tốc độ phục hồi của cluster và loại workload.

### 5.1. Mẫu xử lý Bulk response

Đoạn mã sau thể hiện logic ở mức giả mã Java; tên accessor có thể khác đôi chút tùy phiên bản Java API Client:

```java
List<BulkOperation> retryOperations = new ArrayList<>();

for (int i = 0; i < response.items().size(); i++) {
    BulkResponseItem item = response.items().get(i);

    if (item.status() == 429 || item.status() >= 500) {
        // Giữ đúng operation gốc tương ứng với response item.
        retryOperations.add(originalOperations.get(i));
    } else if (item.error() != null) {
        // Lỗi dữ liệu hoặc nghiệp vụ: ghi nhận để xử lý riêng.
        recordPermanentFailure(originalOperations.get(i), item.error());
    }
}

if (!retryOperations.isEmpty()) {
    // Đưa vào retry scheduler có backoff, jitter và giới hạn số lần.
    retryScheduler.submit(retryOperations);
}
```

Đây là minh họa thuật toán, không phải một lớp retry hoàn chỉnh. Trong code thực tế cần phân loại lỗi 5xx cụ thể, theo dõi số lần retry của từng item và bảo toàn metadata cần thiết.

### 5.2. Retry phải an toàn với tính idempotent

Client có thể mất kết nối sau khi server đã ghi thành công nhưng trước khi response đến nơi. Khi đó client không biết chắc thao tác đã được áp dụng hay chưa. Retry một thao tác không idempotent có thể làm thay đổi dữ liệu hai lần.

- `index` với `_id` xác định và cùng payload thường có thể gửi lại an toàn vì document được ghi về cùng ID với cùng nội dung.
- `create` có thể trả 409 ở lần gửi lại nếu lần trước đã tạo document thành công. Client cần xử lý kết quả này theo semantics của ứng dụng.
- `update` dùng script tăng counter hoặc cộng tiền không tự động idempotent. Retry có thể áp dụng phép cộng hai lần.
- `delete` theo ID thường có thể gửi lại, nhưng ứng dụng vẫn cần phân biệt `deleted` và `not_found` nếu nghiệp vụ quan tâm.
- Với đồng bộ dữ liệu có thứ tự, cân nhắc optimistic concurrency control bằng `_seq_no` và `_primary_term`, hoặc external versioning theo hợp đồng dữ liệu.

Một chiến lược an toàn là gán `_id` ổn định từ event hoặc khóa nghiệp vụ, lưu trạng thái retry theo item, và thiết kế update để có điều kiện version rõ ràng. Không giả định mọi lỗi timeout đều có nghĩa thao tác chưa được thực thi.

## 6. Điều chỉnh tốc độ indexing từ phía client

Client thường là nơi dễ kiểm soát tốc độ phát request nhất. Hãy xem batch size và concurrency là hai nút điều chỉnh riêng biệt.

### 6.1. Tối ưu batch size theo byte

Bulk giúp giảm overhead HTTP và tăng hiệu quả ghi theo lô, nhưng batch quá lớn làm tăng payload cần parse, lượng bộ nhớ tạm, thời gian xử lý và chi phí retry khi một phần thao tác thất bại.

- Đo kích thước payload theo byte, không chỉ đếm số document. Document có kích thước rất khác nhau.
- Bắt đầu với batch vừa phải rồi tăng dần trong benchmark có kiểm soát.
- Quan sát throughput, latency, heap, indexing pressure và 429 ở từng mức.
- Chọn điểm mà throughput còn cải thiện nhưng latency và rejection vẫn nằm trong ngưỡng chấp nhận.
- Tránh tạo một bulk khổng lồ để tiết kiệm số request; nó có thể gây đỉnh bộ nhớ và làm retry tốn kém.

Không có một batch size tối ưu cho mọi cluster. Kích thước document, mapping, số shard, ingest pipeline, replica và phần cứng đều làm thay đổi điểm tối ưu.

### 6.2. Giới hạn số bulk request đồng thời

Nếu một producer phát quá nhiều bulk song song, request sẽ cạnh tranh cùng thread pool và tài nguyên shard. Hãy bắt đầu với concurrency thấp, tăng từng bước và quan sát kết quả. Khi 429 hoặc queue tăng, giảm concurrency và cho hệ thống thời gian thoát backlog.

Với nhiều producer hoặc nhiều ứng dụng cùng ghi một cluster, mỗi producer nên có giới hạn riêng và có thể cần một bộ điều phối tốc độ chung. Nếu mỗi ứng dụng tự tăng concurrency khi thấy throughput chậm, tổng tải có thể tăng vượt xa khả năng cluster.

### 6.3. Dùng adaptive concurrency

Một producer có thể điều chỉnh concurrency dựa trên tín hiệu gần đây:

- Khi throughput tăng và p95 ổn định, tăng concurrency từng bước nhỏ.
- Khi queue tăng liên tục, 429 xuất hiện hoặc p95 tăng nhanh, giảm concurrency.
- Khi 429 ngừng tăng và backlog giảm, thử tăng lại từ từ.
- Đặt giới hạn trên/dưới để tránh dao động quá mạnh.

Đây là nguyên tắc điều khiển phản hồi. Không nên điều chỉnh theo một mẫu đo đơn lẻ; dùng cửa sổ thời gian đủ dài để tránh phản ứng với dao động ngắn hạn.

## 7. Tìm nguyên nhân gây nghẽn ở cluster

Giảm tải client thường giúp cluster hồi phục, nhưng để cải thiện throughput bền vững cần tìm nguyên nhân khiến thời gian xử lý mỗi thao tác tăng.

### 7.1. Kiểm tra thread pool và indexing pressure

Chụp snapshot các chỉ số:

```http
GET _cat/thread_pool?v&h=node_name,name,active,queue,rejected,completed
GET _nodes/stats/thread_pool,indexing_pressure
```

Lấy ít nhất hai mẫu theo thời gian để biết queue và rejection có đang tăng hay không. Tập trung vào node có `queue` cao hoặc số rejection tăng, sau đó xác định node đó đang nhận vai trò coordinating, primary hay replica cho những index liên quan.

### 7.2. Kiểm tra CPU, heap và hot threads

```http
GET _nodes/stats/jvm,process,os,fs,thread_pool
GET _nodes/hot_threads?threads=10&ignore_idle_threads=true
```

CPU cao kéo dài có thể do analyzer, ingest pipeline, script, mapping phức tạp, merge hoặc lượng thao tác ghi quá lớn. Heap pressure và GC kéo dài có thể làm worker xử lý chậm, giữ request lâu hơn và khiến indexing pressure tăng. Hot threads giúp nhận diện stack đang tiêu tốn CPU tại thời điểm lấy mẫu; cần kết hợp với metrics theo thời gian.

### 7.3. Kiểm tra shard và phân bố dữ liệu

```http
GET _cat/shards?v&h=index,shard,prirep,state,docs,store,node&s=index,shard
GET _cat/allocation?v
```

Tìm shard có dung lượng hoặc số document chênh lệch lớn, nhiều shard nóng tập trung trên cùng node, shard đang relocating hoặc replica chưa active. Custom routing có thể giúp truy vấn chọn lọc nhưng cũng có thể dồn ghi vào một hot shard nếu routing key bị lệch.

### 7.4. Kiểm tra refresh và merge

```http
GET _nodes/stats/indices/indexing,refresh,merge,segments
GET _cat/segments?v
```

Refresh thường xuyên có thể tạo nhiều segment nhỏ trong workload ghi liên tục. Merge tiêu thụ CPU và disk I/O; khi merge backlog tăng, indexing và search có thể cùng chậm. Đặt `refresh_interval` theo yêu cầu độ mới dữ liệu, cân nhắc bulk indexing theo đợt và tránh force merge trên index vẫn đang nhận ghi.

### 7.5. Kiểm tra dung lượng đĩa và network

Ghi dữ liệu và replication đều cần disk I/O cùng network. Node có disk latency cao, throughput đĩa thấp hoặc network bão hòa có thể làm primary/replica xử lý chậm và giữ thao tác indexing lâu hơn. Kiểm tra hệ điều hành, monitoring của hạ tầng và node stats thay vì chỉ nhìn heap.

## 8. Cách giảm áp lực ghi ở cấp index

Sau khi xác định bottleneck, có thể giảm công việc cần thiết cho mỗi document:

- **Mapping gọn:** chỉ index field cần tìm kiếm hoặc aggregation; tránh tạo quá nhiều field động và kiểu dữ liệu không cần thiết.
- **Analyzer phù hợp:** analyzer phức tạp làm tăng CPU indexing. Dùng đúng analyzer theo yêu cầu tìm kiếm.
- **Ingest pipeline:** kiểm tra processor nặng, gọi dịch vụ ngoài hoặc script tốn CPU. Nếu có thể, chuyển phép biến đổi phù hợp sang upstream hoặc tối ưu pipeline.
- **Số shard hợp lý:** quá nhiều shard làm tăng overhead và fan-out; quá ít shard có thể tạo shard lớn hoặc giới hạn khả năng phân phối tải. Chọn theo dung lượng, tốc độ tăng trưởng và concurrency.
- **Replica:** mỗi thao tác ghi phải được replication đến replica theo cấu hình và chính sách hoạt động. Nhiều replica tăng chi phí ghi, network và storage; lựa chọn số replica theo yêu cầu sẵn sàng và năng lực đọc.
- **Refresh:** nếu SLA cho phép, tăng `refresh_interval` trong giai đoạn bulk để giảm áp lực refresh và số segment nhỏ. Khôi phục giá trị phù hợp sau đợt nhập dữ liệu.
- **Routing:** phân phối document và lưu lượng hợp lý. Kiểm tra hot key trước khi áp dụng custom routing.
- **Bulk thay vì request đơn lẻ:** gom các thao tác độc lập thành lô vừa phải để giảm overhead, đồng thời giới hạn concurrency.

Ví dụ tạo index cho một đợt nhập dữ liệu lớn:

```http
PUT catalog-import-v1
{
  "settings": {
    "number_of_shards": 4,
    "number_of_replicas": 1,
    "refresh_interval": "30s"
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "name": { "type": "text" },
      "price": { "type": "scaled_float", "scaling_factor": 100 },
      "updated_at": { "type": "date" }
    }
  }
}
```

Đây là cấu hình minh họa. Số shard và refresh interval phải được chọn từ workload thật. Sau khi nhập dữ liệu, điều chỉnh refresh theo SLA và xác nhận replica đã hoạt động bình thường trước khi chuyển ứng dụng sang index mới.

Nếu cân nhắc tạm thời đặt `number_of_replicas` về 0 để tăng tốc bulk, cần hiểu rằng cluster không còn bản sao dự phòng trong thời gian đó. Chỉ áp dụng khi có kế hoạch phục hồi rõ ràng, dữ liệu nguồn có thể phát lại và môi trường chấp nhận mức rủi ro đó; sau đợt nhập phải khôi phục replica và chờ shard active trước khi coi dữ liệu sẵn sàng.

## 9. Quy trình xử lý sự cố 429

Khi tỷ lệ 429 tăng đột ngột, hãy xử lý theo thứ tự sau:

1. **Giảm tốc độ gửi.** Hạ concurrency của producer và tạm ngừng tăng batch size. Dùng backoff có jitter cho các request/item có thể retry.
2. **Xác định phạm vi lỗi.** Phân biệt HTTP 429 toàn request với item-level 429 trong Bulk API. Ghi nhận error type, reason, index, shard và thời điểm.
3. **Tìm node bị nghẽn.** So sánh `_cat/thread_pool` và `_nodes/stats/thread_pool,indexing_pressure` trên tất cả node. Xác định pool hoặc giai đoạn có rejection tăng.
4. **Tìm nguyên nhân tài nguyên.** Kiểm tra CPU, heap/GC, hot threads, disk I/O, network, merge, ingest pipeline và shard allocation.
5. **Khắc phục bottleneck.** Giảm batch/concurrency, tối ưu mapping/pipeline, điều chỉnh refresh, xử lý hot shard hoặc tăng năng lực hạ tầng khi metrics chứng minh thiếu tài nguyên.
6. **Retry có kiểm soát.** Với Bulk API, retry item thất bại và bảo toàn idempotency. Đưa lỗi vĩnh viễn vào luồng xử lý riêng.
7. **Tăng tải trở lại từ từ.** Chỉ tăng concurrency sau khi queue ổn định, rejection không tăng và latency trở về ngưỡng mục tiêu.
8. **Ghi lại baseline và thay đổi.** Lưu throughput, p95/p99, queue, rejection, indexing pressure và tài nguyên trước/sau để xác nhận hiệu quả.

Không khởi động lại node hoặc xóa queue để xử lý 429 thông thường. Việc đó có thể làm gián đoạn shard và không giải quyết nguyên nhân khiến tốc độ xử lý thấp.

## 10. Ví dụ thực hành: bulk import có kiểm soát

Giả sử ứng dụng cần nhập 2 triệu sản phẩm. Phiên bản đầu gửi một bulk rất lớn với nhiều request đồng thời. Sau vài phút, một số node có `write.queue` tăng, `indexing_pressure` cao và Bulk API trả nhiều item 429.

Một cách thử nghiệm có kiểm soát:

1. Ghi lại cấu hình index, số shard/replica, refresh interval và phân bố shard trên node.
2. Chia nguồn thành các batch theo byte, bắt đầu ở kích thước nhỏ vừa phải.
3. Chỉ chạy một số ít bulk request đồng thời; ghi throughput và latency của từng batch.
4. Nếu queue và pressure ổn định, tăng concurrency từng bước nhỏ.
5. Khi 429 xuất hiện hoặc queue tăng kéo dài, giảm concurrency, giữ batch size và chờ backlog giảm.
6. Chỉ retry item 429 theo exponential backoff có jitter; ghi lỗi mapping hoặc validation vào danh sách xử lý riêng.
7. Sau mỗi vòng, so sánh throughput thực tế, p95/p99, rejection delta, CPU, heap, disk I/O và merge activity.
8. Khi nhập xong, xác nhận số document, shard health, replica và khả năng tìm kiếm theo yêu cầu độ mới dữ liệu.

Ví dụ cách theo dõi snapshot:

```http
GET _cat/thread_pool?v&h=node_name,name,active,queue,rejected,completed
GET _nodes/stats/indexing_pressure,thread_pool,jvm,fs
GET _cat/shards/catalog-import-v1?v
```

Không có một throughput cố định để áp dụng cho mọi cluster. Mục tiêu là tìm mức tải bền vững mà queue không tăng mãi, rejection gần như không tăng, latency đáp ứng SLA và tài nguyên còn khoảng dự phòng.

## 11. Những cách xử lý dễ làm tình hình tệ hơn

| Cách làm | Vì sao không hiệu quả | Cách thay thế |
|---|---|---|
| Retry ngay lập tức và không giới hạn | Tạo thêm request khi node đang quá tải | Exponential backoff, jitter, giới hạn retry và giảm concurrency |
| Gửi lại toàn bộ bulk dù chỉ vài item lỗi | Lặp lại thao tác thành công, tăng tải và có thể tạo side effect | Retry đúng item thất bại |
| Tăng queue size ngay khi thấy 429 | Tăng thời gian chờ và lượng công việc đang giữ trong bộ nhớ | Tìm nguyên nhân pool bão hòa và giảm tốc độ đầu vào |
| Tăng `indexing_pressure.memory.limit` để hết lỗi | Dời ngưỡng từ chối nhưng không tăng năng lực CPU, heap hoặc I/O | Giảm in-flight bytes và khắc phục bottleneck |
| Tăng số replica để tăng tốc ghi | Replica cũng cần nhận và áp dụng thao tác ghi | Chọn replica theo availability/read load và benchmark write cost |
| Tăng số primary shard tùy tiện | Có thể tăng overhead và số shard-level request | Thiết kế shard theo dung lượng và workload |
| Tắt refresh vô thời hạn | Dữ liệu mới không searchable cho đến khi refresh | Chỉ điều chỉnh theo giai đoạn có SLA rõ ràng và khôi phục sau đó |
| Chỉ nhìn CPU trung bình toàn cluster | Có thể bỏ sót hot node hoặc shard | So sánh metrics theo node và shard |

## 12. Checklist vận hành

**Khi triển khai producer:**

- Có giới hạn batch size theo byte và số bulk request đồng thời.
- Có retry policy cho 429/5xx với backoff, jitter và giới hạn số lần.
- Có logic retry riêng cho item-level failure của Bulk API.
- Có idempotency key hoặc cơ chế version phù hợp với thao tác có side effect.
- Có dead-letter path và log đủ thông tin để phát lại item lỗi.

**Khi giám sát cluster:**

- Theo dõi `active`, `queue`, `rejected`, `completed` theo node và thread pool.
- Theo dõi indexing pressure hiện tại và rejection delta theo node.
- Theo dõi CPU, heap/GC, disk I/O, network, merge, refresh và shard allocation.
- Cảnh báo khi queue tăng liên tục, rejection bắt đầu tăng hoặc p95/p99 vượt ngưỡng.
- Phân biệt lỗi toàn request với lỗi từng item trong bulk response.

**Sau khi thay đổi:**

- Đo lại throughput và latency dưới cùng một query/write mix.
- Xác nhận queue không tiếp tục tích lũy và rejection không tăng theo thời gian.
- Kiểm tra document count, replica health và khả năng tìm kiếm.
- Ghi lại cấu hình, kết quả benchmark và giới hạn tải đã xác nhận.

## 13. Kết luận

Thread pool kiểm soát số tác vụ ghi có thể chạy và chờ trên node; indexing pressure kiểm soát lượng bộ nhớ mà các thao tác indexing đang giữ qua những giai đoạn coordinating, primary và replica. HTTP 429 là tín hiệu backpressure cho biết client cần giảm tải và điều tra nguyên nhân. Với Bulk API, phải kiểm tra từng item vì HTTP 200 vẫn có thể chứa item thất bại.

Một hệ thống ghi ổn định cần batch vừa phải, concurrency có giới hạn, retry có backoff và idempotency rõ ràng. Khi rejection tăng, hãy đối chiếu thread pool, indexing pressure, CPU, heap, disk, merge và phân bố shard để tìm node hoặc giai đoạn bị nghẽn. Tăng queue hay tăng giới hạn pressure chỉ nên được cân nhắc sau khi có số liệu và hiểu rõ tác động; cách khắc phục bền vững là đưa tốc độ đầu vào về mức cluster xử lý ổn định.

## Tài liệu tham khảo

- [Elasticsearch thread pools](https://www.elastic.co/guide/en/elasticsearch/reference/current/modules-threadpool.html)
- [Indexing pressure](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-modules-indexing-pressure.html)
- [Bulk API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-bulk.html)
- [Tune for indexing speed](https://www.elastic.co/guide/en/elasticsearch/reference/current/tune-for-indexing-speed.html)
- [CAT thread pool API](https://www.elastic.co/guide/en/elasticsearch/reference/current/cat-thread-pool.html)
- [Nodes stats API](https://www.elastic.co/guide/en/elasticsearch/reference/current/cluster-nodes-stats.html)

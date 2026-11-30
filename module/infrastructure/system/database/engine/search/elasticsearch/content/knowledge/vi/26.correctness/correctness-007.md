# Replica promotion, primary term và phục hồi khi node hỏng

## 1. Bài toán tính đúng đắn khi node dữ liệu gặp sự cố

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch phân phối document qua primary shard và replica shard để mở rộng khả năng lưu trữ, tìm kiếm và duy trì tính sẵn sàng. Khi một data node dừng đột ngột, shard copy trên node đó không còn phục vụ được. Cluster phải quyết định bản sao nào có thể tiếp tục làm primary, cách xử lý những thao tác ghi đang dang dở và cách tạo lại replica để khôi phục mức dự phòng.

Đây không chỉ là bài toán chuyển vai trò. Nếu chọn nhầm một bản sao cũ làm primary, các thao tác ghi mới có thể bị mất hoặc bị ghi đè. Nếu node cũ quay lại sau khi cluster đã promote replica khác, hai bản sao không được tự do tiếp tục nhận ghi như hai primary độc lập. Elasticsearch dùng cluster state, in-sync allocation IDs, primary term, sequence numbers và checkpoints để quản lý quyền ghi và lịch sử của từng shard.

Bài học này giải thích quá trình từ lúc node rời cluster đến lúc replica được promote, shard được phục hồi và replica mới trở lại trạng thái in-sync.

Sau bài học, người học có thể:

1. Phân biệt primary shard, replica shard và shard allocation.
2. Giải thích in-sync allocation IDs và vì sao chúng quyết định bản sao nào được phép promote.
3. Mô tả primary promotion và vai trò của primary term.
4. Phân biệt sequence number, local checkpoint và global checkpoint.
5. Hiểu cách Elasticsearch xử lý write đang dang dở khi primary hoặc replica lỗi.
6. Phân biệt `wait_for_active_shards` với replication acknowledgment.
7. Mô tả peer recovery theo operation-based và file-based recovery.
8. Giải thích delayed allocation, allocation awareness và các điều kiện khiến shard không thể phục hồi.
9. Dùng Cluster Health, CAT Shards, Allocation Explain và Recovery API để điều tra.
10. Lập quy trình xử lý an toàn khi primary mất, replica mất hoặc toàn bộ bản sao in-sync không còn.

## 2. Primary và replica trong một shard group

### 2.1. Mỗi shard có một primary đang giữ quyền ghi

Một index được chia thành các primary shards. Mỗi primary shard có thể có zero hoặc nhiều replica copies. Các bản sao thuộc cùng một shard group chứa cùng logical history của document, dù Lucene segment và file trên từng node có thể khác nhau do merge độc lập.

- **Primary shard** nhận write operation đầu tiên, gán sequence number và điều phối việc replicate operation.
- **Replica shard** nhận operation từ primary, áp dụng cùng lịch sử và có thể phục vụ search/read.
- **Shard copy** là một bản vật lý của shard trên một node.
- **Shard allocation** là quyết định shard copy được đặt trên node nào và giữ vai trò primary hay replica.

Elasticsearch không đặt primary và replica của cùng một shard trên cùng một node. Điều này tránh việc một node hỏng làm mất tất cả bản sao của shard đó.

Ví dụ một index có một primary và hai replicas:

```mermaid
flowchart LR
    subgraph N1["Data node A"]
      P["Shard 0 · Primary"]
    end
    subgraph N2["Data node B"]
      R1["Shard 0 · Replica 1"]
    end
    subgraph N3["Data node C"]
      R2["Shard 0 · Replica 2"]
    end
    P -->|"replicate operations"| R1
    P -->|"replicate operations"| R2
```

Khi primary nhận một operation, nó gán sequence number rồi chuyển operation đến các replica đang tham gia replication group. Replica không tự quyết định một lịch sử ghi riêng. Primary là điểm điều phối cho shard group.

### 2.2. Vai trò của master node

Master-eligible nodes tham gia bầu chọn elected master. Elected master quản lý cluster state, bao gồm node membership, shard routing, primary/replica assignments và metadata như primary terms, in-sync allocation IDs.

Khi data node rời cluster:

1. Cluster phát hiện node không còn tham gia.
2. Elected master cập nhật cluster state và đánh dấu các shard copy trên node đó là không còn active.
3. Với shard có primary bị mất, master chọn một replica hợp lệ để promote nếu có bản sao in-sync.
4. Với replica bị mất, master có thể trì hoãn việc tạo replica thay thế trong một khoảng thời gian.
5. Khi node trở lại hoặc node mới được thêm, shard allocation và recovery tiếp tục.

Master election và primary promotion là hai sự kiện khác nhau. Nếu master node bị mất nhưng data node đang giữ primary shard vẫn hoạt động, cluster có thể bầu master mới mà không cần thay primary của shard đó. Primary term chỉ tăng khi primary shard được gán lại/promote theo quy tắc của Elasticsearch.

### 2.3. Cluster health sau sự cố

| Health | Trạng thái shard | Ý nghĩa |
| --- | --- | --- |
| `green` | Tất cả primary và replica được assign | Cluster đạt số bản sao được cấu hình. |
| `yellow` | Tất cả primary được assign, có replica chưa assign | Dữ liệu chính vẫn phục vụ được nhưng khả năng chịu lỗi giảm. |
| `red` | Ít nhất một primary chưa assign | Một phần dữ liệu không khả dụng cho một số thao tác đọc/ghi. |

`yellow` không có nghĩa là mất document. Nó báo rằng cluster không còn đủ shard copies như cấu hình. `red` có nghĩa là ít nhất một primary shard không hoạt động; search/indexing trên các shard bị ảnh hưởng có thể thất bại.

## 3. In-sync allocation IDs: điều kiện an toàn để promote

### 3.1. Allocation ID nhận diện từng shard copy

Mỗi shard copy có allocation ID riêng. Elected master duy trì tập **in-sync allocation IDs** trong cluster state cho từng shard. Tập này đại diện cho các shard copies được xem là có thể tiếp tục lịch sử ghi của shard.

In-sync allocation IDs là metadata nội bộ do Elasticsearch quản lý. Người vận hành không tự sửa danh sách này để ép một node làm primary.

Khi master cần gán một shard copy làm primary từ dữ liệu đã tồn tại trên disk, nó kiểm tra allocation ID của bản sao đó có nằm trong tập in-sync hiện tại hay không. Cơ chế này ngăn một bản sao cũ, đã bị loại khỏi tập in-sync, tự trở thành primary chỉ vì node của nó vừa quay lại.

### 3.2. Vì sao cần đánh dấu bản sao cũ là stale?

Giả sử shard có primary trên node A và replica trên node B. Cả hai đang in-sync. Node A gặp sự cố; B được promote thành primary và tiếp tục nhận write. Khi đó, dữ liệu trên disk của A có thể thiếu các operation được ghi sau thời điểm A rời cluster.

Nếu A quay lại và được phép trở thành primary chỉ dựa trên việc nó có một shard store hợp lệ, những operation mới đã ghi trên B có thể biến mất khỏi lịch sử shard. Vì vậy, Elasticsearch dùng cluster state để xác định bản sao nào còn thuộc tập in-sync; bản sao cũ không còn hợp lệ phải được phục hồi từ primary hiện tại trước khi trở lại làm replica.

### 3.3. Kịch bản promotion an toàn

Giả sử:

| Thời điểm | Node A | Node B | Primary term |
| --- | --- | --- | --- |
| Bình thường | Primary, in-sync | Replica, in-sync | 7 |
| A rời cluster | Không khả dụng | Replica đang hoạt động | 7 |
| B được promote | Không khả dụng | Primary mới | 8 |
| A quay lại | Copy cũ, cần recovery | Primary hiện tại | 8 |
| Recovery hoàn tất | Replica mới, in-sync | Primary | 8 |

Các con số chỉ minh họa. Primary term là số tăng đơn điệu theo từng shard; không phải một version chung cho toàn cluster hay toàn index.

### 3.4. Khi không còn bản sao in-sync

Nếu tất cả node đang giữ in-sync copies của một shard đều mất, Elasticsearch không thể tự chọn một bản sao cũ hoặc rỗng làm primary mà vẫn bảo đảm lịch sử ghi. Shard có thể ở trạng thái unassigned với allocation status `no_valid_shard_copy`.

Các hướng xử lý:

1. Khôi phục node từng giữ bản sao in-sync và để Elasticsearch kiểm tra shard store.
2. Nếu node không thể trở lại, restore index từ snapshot phù hợp.
3. Chỉ khi đã chấp nhận nguy cơ mất dữ liệu, xem xét force-allocate một stale primary.
4. Allocate empty primary là lựa chọn cuối cùng, vì nó khởi tạo shard rỗng và bỏ dữ liệu shard cũ.

Không dùng `allocate_stale_primary` hoặc `allocate_empty_primary` để chữa `red` một cách máy móc. Hai thao tác này có thể làm mất dữ liệu và cần xác nhận rõ `accept_data_loss`.

## 4. Primary promotion và primary term

### 4.1. Primary term là thế hệ quyền ghi của shard

**Primary term** là số thế hệ của primary shard. Khi primary được gán sau full cluster restart hoặc một replica được promote thành primary, term của shard được tăng. Mọi operation được primary xử lý đều gắn với primary term tại thời điểm operation đó được thực hiện.

Primary term giúp phân biệt operation từ primary cũ và primary hiện tại. Khi một replica được promote, term mới cao hơn term cũ. Cơ chế này giúp ngăn operation cũ từ primary trước đó ghi đè lịch sử mới.

Primary term:

- Được theo dõi trong metadata của index/cluster state.
- Tăng theo từng shard khi primary được gán/promote.
- Được trả về trong response của một số write/get APIs dưới trường `_primary_term`.
- Được dùng cùng sequence number cho optimistic concurrency control.
- Không phải document version và cũng không phải sequence number.

### 4.2. Sequence number xác định operation trong lịch sử shard

Mỗi index, update hoặc delete operation được primary shard gán một sequence number. Sequence number tăng theo lịch sử operation của shard, giúp Elasticsearch phát hiện operation nào mới hơn và đồng bộ replica.

Ví dụ response của một lệnh index:

```http
PUT /products/_doc/p-100
{
  "name": "Mechanical keyboard",
  "price": 120
}
```

Response có thể chứa:

```json
{
  "_index": "products",
  "_id": "p-100",
  "_version": 1,
  "_seq_no": 42,
  "_primary_term": 3,
  "result": "created",
  "_shards": {
    "total": 2,
    "successful": 2,
    "failed": 0
  }
}
```

Số `42` và `3` là ví dụ minh họa, không phải giá trị cố định. Sequence number xác định vị trí operation trong history; primary term xác định thế hệ primary đã tạo operation.

### 4.3. So sánh primary term, sequence number và document version

| Khái niệm | Phạm vi | Mục đích |
| --- | --- | --- |
| Primary term | Một shard | Phân biệt thế hệ primary và operation do thế hệ đó tạo. |
| Sequence number | Lịch sử operation của một shard | Thứ tự operation và đồng bộ các shard copies. |
| `_version` | Một document | Versioning nội bộ của document qua các lần sửa/xóa. |
| Allocation ID | Một shard copy | Nhận diện shard copy và xác định copy thuộc tập in-sync. |

Không so sánh `_version` của hai document khác nhau để suy ra thứ tự operation của shard. Cũng không dùng primary term như một số version của toàn index.

### 4.4. Optimistic concurrency control

Client có thể đọc document, lấy `_seq_no` và `_primary_term`, sau đó gửi update chỉ khi document chưa bị thay đổi kể từ lần đọc đó:

```http
GET /products/_doc/p-100
```

Giả sử response trả `_seq_no: 42` và `_primary_term: 3`. Client gửi:

```http
PUT /products/_doc/p-100?if_seq_no=42&if_primary_term=3
{
  "name": "Mechanical keyboard",
  "price": 110,
  "status": "discounted"
}
```

Nếu document đã được cập nhật bởi client khác, cặp điều kiện cũ không còn khớp và Elasticsearch trả `409 version_conflict_engine_exception`. Client phải đọc lại document và quyết định cách hợp nhất thay đổi.

Khi search cần thông tin này, có thể thêm `seq_no_primary_term=true` để từng hit trả sequence number và primary term:

```http
GET /products/_search?seq_no_primary_term=true
{
  "query": {
    "term": {
      "status": "active"
    }
  }
}
```

Optimistic concurrency control không thay thế replication. Nó bảo vệ thao tác cập nhật của client khỏi ghi đè một phiên bản document mới hơn.

## 5. Local checkpoint và global checkpoint

### 5.1. Local checkpoint

Các operation trên shard được gắn sequence number. Do request được xử lý đồng thời, operation có thể hoàn tất không theo thứ tự sequence number. Vì vậy, chỉ biết sequence number lớn nhất đã thấy là chưa đủ để kết luận toàn bộ lịch sử trước đó đã được áp dụng.

**Local checkpoint** là sequence number cao nhất mà shard copy đã xử lý đầy đủ tất cả operation có sequence number nhỏ hơn hoặc bằng nó. Nếu copy đã xử lý operation 10, 11 và 13 nhưng còn thiếu 12, local checkpoint vẫn là 11, dù max sequence number đã thấy là 13.

### 5.2. Global checkpoint

**Global checkpoint** là ranh giới sequence number mà tất cả shard copies đang thuộc replication group đã xử lý đầy đủ. Primary theo dõi local checkpoint của các copy để cập nhật global checkpoint.

Global checkpoint giúp Elasticsearch biết phần lịch sử nào đã được xác nhận trên các shard copies đang in-sync và phần nào có thể còn thiếu ở một copy. Những operation mới hơn global checkpoint có thể cần được replay hoặc xử lý khi một shard copy phục hồi sau sự cố.

Ví dụ minh họa:

| Shard copy | Local checkpoint |
| --- | ---: |
| Primary A | 105 |
| Replica B | 103 |
| Replica C | 104 |
| Global checkpoint | 103 |

Trong ví dụ, tất cả copy đều đã xử lý liên tục đến sequence number 103. Primary đã tiến xa hơn, nhưng chưa thể đẩy global checkpoint vượt 103 vì replica B chưa xác nhận các operation tiếp theo.

### 5.3. Global checkpoint không phải max sequence number

Phân biệt:

- `max_seq_no`: sequence number lớn nhất đã được cấp/quan sát trên shard copy.
- `local_checkpoint`: ranh giới liên tục mà một shard copy đã xử lý.
- `global_checkpoint`: ranh giới liên tục mà mọi copy trong replication group đã xử lý.

Một operation có sequence number cao có thể đã tồn tại trên primary nhưng chưa được tất cả replica áp dụng. Vì vậy, max sequence number không phải bằng chứng rằng operation đã an toàn trên mọi bản sao.

Các operation nằm sau global checkpoint có thể chưa được xác nhận trên mọi shard copy đang in-sync. Nếu primary lỗi ở thời điểm này, Elasticsearch phải đối chiếu history khi promotion/recovery; client cũng không nên suy ra kết quả của một request timeout chỉ từ max sequence number.

### 5.4. Checkpoint và phục hồi

Khi một replica quay lại, Elasticsearch so sánh lịch sử và checkpoint của replica với primary hiện tại. Nếu những operation còn thiếu vẫn được giữ trong history có thể replay, hệ thống có thể đồng bộ phần operation thiếu thay vì copy toàn bộ shard data.

Nếu không thể replay đủ history, recovery phải chuyển sang phương án đồng bộ file. Global checkpoint giúp xác định ranh giới an toàn của operation history; retention leases và soft deletes hỗ trợ giữ operation cần thiết cho recovery trong khoảng thời gian phù hợp.

## 6. Write operation khi replica hoặc primary gặp sự cố

### 6.1. Luồng ghi cơ bản

Một write operation đi qua các bước khái quát:

1. Coordinating node định tuyến request đến primary shard.
2. Primary kiểm tra operation, gán sequence number và áp dụng operation.
3. Primary gửi operation đến các replica shard copies liên quan.
4. Replica áp dụng operation và báo kết quả/checkpoint cho primary.
5. Elasticsearch tổng hợp kết quả replication và trả response cho client.

Các bước thực tế có xử lý retry, concurrency, shard failure và cluster-state changes. Không nên coi việc gửi operation đến replica là một thao tác đồng bộ đơn giản theo từng request.

### 6.2. Primary lỗi trong lúc một write đang chạy

Nếu primary lỗi giữa lúc xử lý write, client có thể nhận timeout hoặc lỗi dù operation đã được áp dụng trên một hoặc nhiều shard copies. Sau promotion, operation history và sequence numbers giúp Elasticsearch xác định trạng thái shard copies.

Ứng dụng không nên tự suy luận rằng request timeout chắc chắn chưa ghi dữ liệu. Với thao tác có thể retry, hãy thiết kế idempotency ở tầng nghiệp vụ, ví dụ dùng document ID ổn định, external event ID hoặc kiểm tra trạng thái trước khi gửi lại.

Nếu retry một lệnh tạo document với cùng ID, có thể dùng Create API để tránh ghi đè document đã tồn tại. Với cập nhật có điều kiện, dùng optimistic concurrency control.

### 6.3. Replica lỗi trong lúc write

Primary có thể tiếp tục phục vụ khi một replica lỗi, sau khi cluster cập nhật trạng thái replication group và loại copy không còn hợp lệ khỏi tập in-sync theo cơ chế của Elasticsearch. Replica đó phải được phục hồi lại từ primary hiện tại trước khi trở lại trạng thái in-sync.

Response write có trường `_shards` để báo số shard copies thành công/thất bại. Hãy đọc cả `successful`, `failed` và `failures`; chỉ nhìn HTTP status có thể bỏ qua thông tin replication quan trọng.

### 6.4. wait_for_active_shards không phải bảo đảm replication cuối cùng

`wait_for_active_shards` xác định số shard copies phải active trước khi write bắt đầu:

| Giá trị | Ý nghĩa |
| --- | --- |
| `1` (mặc định) | Chỉ cần primary active trước khi bắt đầu. |
| `2` | Cần primary và ít nhất một replica active trước khi bắt đầu. |
| `all` | Cần mọi shard copies đã cấu hình active trước khi bắt đầu. |

Ví dụ:

```http
PUT /orders/_doc/order-500?wait_for_active_shards=all
{
  "status": "paid",
  "amount": 125.5
}
```

Đặt `wait_for_active_shards=all` làm request chờ nếu chưa đủ shard copies active. Nhưng điều kiện này được kiểm tra trước khi operation bắt đầu; một replica vẫn có thể lỗi trong khi replication đang diễn ra. Response `_shards` cho biết số copy thực sự thành công/thất bại.

Do đó:

- `wait_for_active_shards` là precondition về availability trước write.
- `_shards` là kết quả replication của operation.
- Primary term và sequence numbers giúp giữ đúng lịch sử operation.
- Replica count không thay thế snapshot backup.

## 7. Peer recovery: đưa shard copy trở lại in-sync

### 7.1. Khi nào peer recovery chạy?

Peer recovery đồng bộ dữ liệu từ primary shard hiện tại sang một shard copy mới hoặc shard copy hiện có. Elasticsearch tự chạy peer recovery khi:

- Tạo lại shard copy bị mất sau node failure.
- Tạo replica mới.
- Relocate shard copy sang node khác để rebalance hoặc đáp ứng allocation settings.

Recovery source là primary shard hiện tại. Replica target không tự lấy dữ liệu từ một bản sao tùy ý khác để quyết định lịch sử mới.

### 7.2. Operation-based recovery

Nếu primary còn giữ operation history cần thiết và target có thể đối chiếu checkpoint, Elasticsearch có thể replay các operation bị thiếu. Cách này tránh phải truyền lại toàn bộ Lucene segment khi phần lớn dữ liệu trên target đã đúng.

Soft deletes và retention leases giúp giữ operation history trong khoảng thời gian cần thiết cho một số luồng recovery. Khả năng dùng operation-based recovery phụ thuộc trạng thái shard, history còn được giữ và khả năng đối chiếu source/target.

### 7.3. File-based recovery

Nếu operation history không còn đủ để đưa target bắt kịp primary, Elasticsearch có thể phải đồng bộ file từ primary. Các shard copy là các Lucene index độc lập; segment files của chúng có thể khác nhau do merge, ngay cả khi logical documents giống nhau.

File-based recovery có thể bao gồm:

1. So sánh danh sách file giữa source và target.
2. Truyền những file cần thiết sang target.
3. Xác minh index files.
4. Đồng bộ và replay translog operations còn cần thiết.
5. Hoàn tất recovery và đưa shard copy vào trạng thái started/in-sync.

Recovery thực tế có thể kết hợp các phương thức phù hợp với dữ liệu hiện có. Không nên giả định mọi recovery đều copy toàn bộ shard hoặc đều chỉ replay operation.

### 7.4. Theo dõi tiến trình recovery

Liệt kê recovery đang chạy và đã hoàn tất:

```http
GET /_cat/recovery?v=true&active_only=true
```

Xem recovery chi tiết của một index:

```http
GET /orders/_recovery?human=true&detailed=true
```

Các trường hữu ích tùy API/version:

- `type`: nguồn recovery, ví dụ peer hoặc snapshot.
- `stage`: giai đoạn recovery.
- `source` và `target`: node tham gia.
- `files`: số file cần/đã copy.
- `translog`: operation cần/đã replay.
- `bytes`: lượng dữ liệu đã truyền.
- `time`: thời gian recovery.

Recovery là công việc nền. Trong lúc recovery diễn ra, cluster có thể tiếp tục nhận search và write, nhưng CPU, disk I/O và network bandwidth sẽ bị chia sẻ với workload bình thường.

### 7.5. Giới hạn băng thông recovery

Setting `indices.recovery.max_bytes_per_sec` giới hạn tổng inbound/outbound recovery traffic trên mỗi node. Tài liệu hiện hành nêu default `40mb`, tương đương 40 MiB/s, cho phần lớn node; dedicated cold/frozen nodes có default phụ thuộc dung lượng memory.

Không tăng recovery bandwidth một cách tự động khi recovery chậm. Tốc độ cao hơn có thể cạnh tranh network, disk và CPU với indexing/search, thậm chí làm cluster kém ổn định. Trước tiên hãy kiểm tra:

- Disk latency và disk utilization.
- Network throughput và packet loss.
- Số lượng recovery đồng thời.
- Kích thước shard và số file/operation cần phục hồi.
- Ingest/search workload đang chạy.

Các setting expert như `indices.recovery.max_concurrent_file_chunks` hoặc `indices.recovery.max_concurrent_operations` cần benchmark kỹ trước khi thay đổi.

## 8. Delayed allocation khi node rời cluster

### 8.1. Vì sao không lập tức tạo lại mọi replica?

Khi một node tạm thời mất kết nối, Elasticsearch cần cân bằng hai mục tiêu:

- Khôi phục khả năng chịu lỗi bằng cách tạo replica thay thế.
- Tránh truyền lại nhiều shard data nếu node cũ chỉ mất kết nối trong thời gian ngắn và sắp quay lại.

Vì vậy, Elasticsearch hỗ trợ **delayed allocation** cho replica shard bị unassigned do node rời cluster. Default hiện hành là một phút thông qua setting `index.unassigned.node_left.delayed_timeout`.

Điểm quan trọng: delayed allocation chỉ trì hoãn việc tạo replica thay thế. Nó không trì hoãn việc promote một replica đang in-sync thành primary khi primary hiện tại bị mất.

### 8.2. Timeline khi primary node rời cluster

Giả sử primary shard ở node A, replica ở node B:

1. Node A rời cluster.
2. Elected master phát hiện A không còn hoạt động.
3. Replica trên B được promote thành primary nếu nó là bản sao in-sync.
4. Replica copy bị mất trên A được đánh dấu unassigned.
5. Elasticsearch chờ delayed allocation trước khi tạo replica thay thế trên node khác.
6. Nếu A quay lại trước khi timeout hết, shard copy trên A có thể được dùng lại và đồng bộ theo trạng thái hiện tại.
7. Nếu A không quay lại đúng hạn, cluster bắt đầu recovery replica mới trên node phù hợp.

Trong khoảng chờ, cluster thường ở trạng thái yellow vì primary vẫn active nhưng thiếu replica.

### 8.3. Cấu hình delayed timeout

Kiểm tra setting của index:

```http
GET /orders/_settings?flat_settings=true&include_defaults=true
```

Đặt thời gian chờ cho một index:

```http
PUT /orders/_settings
{
  "index.unassigned.node_left.delayed_timeout": "5m"
}
```

Setting này là dynamic. Chỉ tăng thời gian khi node thường xuyên mất kết nối ngắn hạn và việc tạo lại shard ngay lập tức gây nhiều network/disk traffic không cần thiết. Nếu node đã bị loại bỏ vĩnh viễn, thời gian chờ dài chỉ làm cluster ở trạng thái yellow lâu hơn.

Không nhầm delayed allocation với delayed primary promotion. Nếu shard primary lỗi và có replica in-sync, replica được promote ngay khi cluster state cập nhật.

### 8.4. Khi node cũ quay lại

Node cũ không được mặc định trở lại vai trò primary chỉ vì thư mục data của nó còn tồn tại. Cluster kiểm tra routing metadata, allocation ID và lịch sử shard. Nếu bản sao cũ không còn in-sync, Elasticsearch phục hồi nó từ primary hiện tại.

Nếu shard copy trên node cũ vẫn tương thích và chưa cần tạo bản sao mới, Elasticsearch có thể tận dụng dữ liệu sẵn có để giảm lượng file phải truyền. Nếu dữ liệu đã stale, peer recovery sẽ đưa nó về cùng lịch sử với primary.

## 9. Chẩn đoán shard sau node failure

### 9.1. Bắt đầu bằng cluster health

```http
GET /_cluster/health?filter_path=status,*_shards,delayed_unassigned_shards
```

Đọc:

- `status`: green, yellow hoặc red.
- `active_primary_shards`: số primary đang hoạt động.
- `active_shards`: tổng shard copies active.
- `unassigned_shards`: số shard chưa được gán.
- `delayed_unassigned_shards`: số shard đang chờ delayed allocation.
- `initializing_shards` và `relocating_shards`: tiến trình phục hồi/di chuyển.

Cluster health cho biết mức độ ảnh hưởng tổng quát, nhưng không giải thích đầy đủ lý do một shard không được assign.

### 9.2. Xem shard nào đang unassigned

```http
GET /_cat/shards?v=true&h=index,shard,prirep,state,node,unassigned.reason&s=state
```

Các cột quan trọng:

| Cột | Ý nghĩa |
| --- | --- |
| `index` | Index chứa shard. |
| `shard` | Số thứ tự shard. |
| `prirep` | `p` là primary, `r` là replica. |
| `state` | STARTED, INITIALIZING, RELOCATING hoặc UNASSIGNED. |
| `node` | Node hiện đang giữ shard copy. |
| `unassigned.reason` | Nguyên nhân shard bị unassign, ví dụ NODE_LEFT hoặc ALLOCATION_FAILED. |

Nếu primary unassigned, dữ liệu của shard đó không phục vụ bình thường. Nếu chỉ replica unassigned, primary vẫn có thể phục vụ nhưng cluster giảm khả năng chịu lỗi.

### 9.3. Dùng Cluster Allocation Explain

API này giải thích vì sao shard được assign hoặc chưa được assign:

```http
GET /_cluster/allocation/explain
{
  "index": "orders",
  "shard": 0,
  "primary": false
}
```

Với primary, đổi `primary` thành `true`. Response có thể cho biết:

- `can_allocate`: yes, no, throttled, allocation_delayed hoặc no_valid_shard_copy.
- `allocate_explanation`: giải thích tổng quát.
- `unassigned_info`: lý do và thời điểm shard bị unassign.
- `node_allocation_decisions`: quyết định của từng node.
- `deciders`: quy tắc cụ thể đã chấp nhận/từ chối node, ví dụ disk threshold, filter, awareness hoặc max retry.

Allocation Explain cần cluster privileges phù hợp, thường gồm `monitor` và `manage`. Cấp quyền theo nhu cầu vận hành, không dùng tài khoản superuser trong ứng dụng thông thường.

### 9.4. Kiểm tra allocation settings và disk

```http
GET /_cluster/settings?flat_settings=true&include_defaults=true
GET /orders/_settings?flat_settings=true&include_defaults=true
GET /_cat/allocation?v=true&h=node,shards,disk.*
```

Các nguyên nhân phổ biến:

- Không đủ data nodes trong tier để đặt primary/replica ở các node khác nhau.
- Allocation filtering hoặc awareness yêu cầu node/zone không còn tồn tại.
- Disk watermark ngăn node nhận shard mới.
- Node đạt giới hạn số shard hoặc recovery concurrency.
- Shard recovery liên tục thất bại do file, plugin, analyzer hoặc dữ liệu hỏng.
- Index bị đóng hoặc có allocation setting xung đột.

Không tăng disk watermark để ép shard allocation khi disk đang đầy. Hãy giải phóng hoặc mở rộng dung lượng, sau đó kiểm tra lại quyết định allocation.

### 9.5. Theo dõi recovery

```http
GET /_cat/recovery?v=true&active_only=true
GET /orders/_recovery?human=true&detailed=true
```

Nếu recovery chưa tiến triển, xem stage, số file, bytes, translog operations và thời gian. Phân biệt recovery đang chờ allocation/throttling với recovery thực sự thất bại.

## 10. Khôi phục shard an toàn

### 10.1. Xử lý theo nguyên nhân, không ép allocation ngay

Quy trình điều tra đề xuất:

1. Xác định primary hay replica bị unassigned.
2. Kiểm tra node rời cluster có đang khởi động lại hoặc mất mạng tạm thời không.
3. Xác minh có in-sync copy nào đang hoạt động hay không.
4. Chạy Allocation Explain để đọc decider đang chặn allocation.
5. Sửa nguyên nhân gốc: node health, disk, network, allocation filter, awareness hoặc plugin/configuration.
6. Theo dõi recovery tự động.
7. Chỉ retry allocation sau khi đã sửa nguyên nhân.

### 10.2. Retry allocation sau khi sửa lỗi

Elasticsearch giới hạn số lần retry liên tiếp cho một shard allocation thất bại. Default hiện hành là 5 lần qua setting `index.allocation.max_retries`. Khi vượt giới hạn, cluster có thể dừng thử lại để tránh lặp vô hạn.

Sau khi nguyên nhân đã được khắc phục, yêu cầu retry:

```http
POST /_cluster/reroute?retry_failed=true
```

API này yêu cầu quyền quản trị cluster. Chỉ chạy sau khi đọc Allocation Explain và xác nhận nguyên nhân đã được sửa; nếu chưa sửa, shard sẽ tiếp tục thất bại.

### 10.3. Khi không có in-sync copy: ưu tiên snapshot

Nếu Allocation Explain báo `no_valid_shard_copy`, hãy xác nhận tất cả node có thể chứa in-sync copy đã tham gia cluster hay chưa. Một node đang offline có thể vẫn giữ dữ liệu cần thiết.

Nếu không thể khôi phục bất kỳ in-sync copy nào:

1. Tìm snapshot gần nhất có chứa index/shard.
2. Kiểm tra snapshot repository và trạng thái snapshot.
3. Restore vào index đích theo quy trình đã kiểm thử.
4. Xác nhận mapping, settings, aliases và số document sau restore.

Snapshot là bản backup độc lập với replica. Replica bảo vệ trước một số lỗi node; snapshot giúp phục hồi sau lỗi logic, xóa nhầm, hỏng dữ liệu hoặc mất tất cả shard copies.

### 10.4. Force allocate stale primary

Nếu không còn in-sync copy và snapshot không có/không thể dùng, có thể cân nhắc force allocate stale primary. Thao tác này chọn một shard store cũ và chấp nhận mất những operation mà bản sao đó chưa nhận được:

```http
POST /_cluster/reroute
{
  "commands": [
    {
      "allocate_stale_primary": {
        "index": "orders",
        "shard": 0,
        "node": "data-node-2",
        "accept_data_loss": true
      }
    }
  ]
}
```

Đây là ví dụ cú pháp để hiểu API, không phải lệnh nên chạy trong lab thông thường. Chỉ thực hiện sau khi đã xác nhận không thể phục hồi in-sync copy hoặc snapshot, xác định rõ shard/node được chọn và được chủ sở hữu dữ liệu chấp thuận rủi ro mất dữ liệu.

### 10.5. Allocate empty primary

Allocate empty primary tạo một primary shard rỗng khi không còn bản sao có thể phục hồi:

```http
POST /_cluster/reroute
{
  "commands": [
    {
      "allocate_empty_primary": {
        "index": "orders",
        "shard": 0,
        "node": "data-node-2",
        "accept_data_loss": true
      }
    }
  ]
}
```

Thao tác này làm mất toàn bộ dữ liệu trước đó của shard. Chỉ dùng khi nghiệp vụ chấp nhận shard rỗng và đã có kế hoạch nạp lại dữ liệu từ nguồn có thẩm quyền. Không dùng nó để làm cluster chuyển từ red sang green cho đẹp trạng thái.

### 10.6. Không tự xóa shard data directory

Không xóa thủ công thư mục shard, file Lucene hoặc translog để ép Elasticsearch tạo replica mới. Cách này có thể phá hủy bản sao duy nhất còn chứa dữ liệu cần phục hồi. Hãy dùng allocation/recovery APIs và snapshot restore theo quy trình được hỗ trợ.

## 11. Thực hành REST API: quan sát replica promotion

Lab cần một cluster thử nghiệm có ít nhất ba data nodes để primary và replica có thể đặt trên các node khác nhau, sau đó tạo replica thay thế trên node còn lại. Không thực hiện bước dừng node trên production.

### Bước 1 — Kiểm tra cluster và node

```http
GET /
GET /_cluster/health
GET /_cat/nodes?v=true&h=name,ip,node.role
```

Xác nhận cluster đang green, có ít nhất ba data nodes và không có allocation issue tồn tại từ trước. Ghi lại tên node để nhận diện node giữ primary và node giữ replica.

### Bước 2 — Tạo index có một replica

Chỉ tạo index nếu tên lab chưa tồn tại. Nếu đã có, chọn tên khác và thay tên nhất quán trong mọi request.

```http
PUT /replica_promotion_lab_007?wait_for_active_shards=all
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 1,
    "index.write.wait_for_active_shards": "all",
    "index.unassigned.node_left.delayed_timeout": "1m"
  },
  "mappings": {
    "properties": {
      "event_id": {
        "type": "keyword"
      },
      "message": {
        "type": "text"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Đợi index có primary và replica active. Sau đó xem allocation:

```http
GET /_cat/shards/replica_promotion_lab_007?v=true&h=index,shard,prirep,state,node
```

Ghi lại node giữ primary và node giữ replica. Hai shard copies phải nằm trên hai node khác nhau.

### Bước 3 — Index document và ghi lại sequence number/term

```http
PUT /replica_promotion_lab_007/_doc/event-1?wait_for_active_shards=all&refresh=wait_for
{
  "event_id": "event-1",
  "message": "Write before node failure",
  "created_at": "2026-11-29T10:00:00Z"
}
```

Lưu lại `_seq_no`, `_primary_term` và phần `_shards` trong response. Đọc lại document:

```http
GET /replica_promotion_lab_007/_doc/event-1
```

Đọc thêm shard allocation để xác định node đang giữ primary. Không suy ra primary term hiện tại của shard chỉ từ một document cũ; `_primary_term` trên GET document mô tả operation gần nhất đã thay đổi document đó.

### Bước 4 — Mô phỏng mất primary node

Dùng công cụ quản lý môi trường lab để dừng đúng data node đang giữ primary. Chỉ dừng node lab đã xác định ở bước 3. Không xóa data path và không dừng đồng thời node đang giữ replica.

Chờ cluster phát hiện node rời đi rồi kiểm tra:

```http
GET /_cluster/health?level=shards
GET /_cat/shards/replica_promotion_lab_007?v=true&h=index,shard,prirep,state,node,unassigned.reason
```

Kết quả mong đợi:

- Replica trên node còn hoạt động được promote thành primary.
- Primary term của shard tăng.
- Replica copy bị mất trên node đã dừng chuyển sang unassigned.
- Cluster có thể ở trạng thái yellow trong thời gian chờ delayed allocation.

### Bước 5 — Ghi operation sau promotion

Trong thời gian chỉ còn primary active, index một document mới với yêu cầu chờ primary:

```http
PUT /replica_promotion_lab_007/_doc/event-2?wait_for_active_shards=1&refresh=wait_for
{
  "event_id": "event-2",
  "message": "Write after replica promotion",
  "created_at": "2026-11-29T10:05:00Z"
}
```

So sánh `_primary_term` trong response với term đã lưu ở bước 3. Operation mới phải mang primary term mới. Đọc lại cả hai document để xác nhận primary hiện tại phục vụ dữ liệu:

```http
GET /replica_promotion_lab_007/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "event_id": "asc"
    }
  ]
}
```

Trong thời gian index chỉ còn một shard copy active, request yêu cầu `wait_for_active_shards=all` sẽ phải chờ hoặc timeout vì replica chưa được khôi phục. Điều này khác với request dùng `wait_for_active_shards=1`.

### Bước 6 — Thử optimistic concurrency control

Sau khi promotion, đọc document event-1 để lấy cặp sequence number và primary term hiện tại của chính document đó:

```http
GET /replica_promotion_lab_007/_doc/event-1
```

Dùng cặp giá trị vừa nhận trong một update có điều kiện. Lưu ý `_primary_term` trả về bởi GET là term của operation gần nhất đã thay đổi document; nếu document chưa được sửa sau promotion, giá trị này có thể vẫn là term cũ. Đây là hành vi đúng của optimistic concurrency control:

```http
POST /replica_promotion_lab_007/_update/event-1?if_seq_no=42&if_primary_term=2
{
  "doc": {
    "message": "Updated by the promoted primary"
  }
}
```

Thay `42` và `2` bằng giá trị thực trong response GET của môi trường lab. Sau khi update thành công, thử gửi lại cùng cặp điều kiện cũ. Request thứ hai phải nhận conflict vì document đã được thay đổi sau lần đọc trước.

### Bước 7 — Khởi động lại node cũ và theo dõi recovery

Dùng công cụ quản lý môi trường lab để khởi động lại node đã dừng. Theo dõi:

```http
GET /_cluster/health?level=shards
GET /_cat/shards/replica_promotion_lab_007?v=true&h=index,shard,prirep,state,node,unassigned.reason
GET /_cat/recovery?v=true&active_only=true
GET /replica_promotion_lab_007/_recovery?human=true&detailed=true
```

Node cũ không được lấy lại vai trò primary một cách tự động. Shard copy trên node cũ phải đồng bộ với primary hiện tại và trở thành replica in-sync. Khi recovery hoàn tất, cluster trở lại green nếu mọi shard copies theo cấu hình đều active.

### Bước 8 — Xác minh dữ liệu và dọn lab

Đọc lại các document event-1 và event-2, xác nhận nội dung sau update và các sequence number/primary term tương ứng.

Chỉ xóa index khi đã xác nhận đúng index lab:

```http
DELETE /replica_promotion_lab_007
```

Không xóa node data directory hoặc shard files để kết thúc lab.

## 12. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Cluster yellow sau khi node rời | Replica copy bị mất và đang delayed/unassigned | Kiểm tra delayed_unassigned_shards, node recovery và allocation explain. |
| Cluster red sau khi node rời | Primary không còn bản sao in-sync có thể promote | Kiểm tra mọi node giữ shard copy; restore snapshot nếu không thể khôi phục in-sync copy. |
| Replica không được assign sau timeout | Disk watermark, allocation filter, awareness, thiếu node hoặc recovery failure | Đọc Allocation Explain và sửa decider đang chặn. |
| Shard báo no_valid_shard_copy | Không tìm thấy shard copy thuộc tập in-sync có thể dùng | Khôi phục node cũ hoặc restore snapshot; chỉ force allocate khi chấp nhận data loss. |
| Primary term tăng sau sự cố | Replica được promote hoặc primary được gán lại | Đây là thay đổi thế hệ primary bình thường; kiểm tra operation mới và OCC. |
| Update trả 409 conflict | seq_no/primary_term đã cũ | GET lại document, xử lý thay đổi đồng thời rồi gửi update mới. |
| Write timeout khi cluster yellow | Request đòi nhiều active copies hơn số đang có | Xác định yêu cầu HA; dùng wait_for_active_shards phù hợp và theo dõi response. |
| Recovery chậm | Shard lớn, disk/network hạn chế hoặc nhiều recovery đồng thời | Theo dõi recovery stage, disk, network và concurrency trước khi tăng limit. |
| Allocation không retry nữa | Đã vượt index.allocation.max_retries | Sửa nguyên nhân trước, sau đó mới gọi reroute retry_failed. |
| Node cũ quay lại nhưng shard vẫn recover | Copy trên disk đã stale hoặc không còn phù hợp | Để peer recovery đồng bộ từ primary hiện tại; không ép copy cũ làm primary. |
| Một node còn dữ liệu nhưng cluster không promote | Allocation ID không còn nằm trong tập in-sync | Không sửa cluster metadata thủ công; khôi phục in-sync copy hoặc snapshot. |
| Cluster green nhưng mất operation vừa timeout | Client không xử lý trạng thái request không chắc chắn/idempotency | Kiểm tra document theo ID/event ID và thiết kế retry an toàn. |

## 13. Checklist vận hành sau node failure

### Tính đúng đắn và promotion

1. Primary bị mất có active replica in-sync để promote không?
2. Primary term của shard có tăng sau promotion không?
3. Có bản sao cũ nào quay lại nhưng không còn in-sync không?
4. Operation mới có sequence number và primary term hợp lệ không?
5. Client có xử lý timeout/unknown outcome và retry idempotent không?
6. Update có điều kiện có dùng đúng if_seq_no và if_primary_term không?

### Allocation và recovery

1. Cluster health là green, yellow hay red?
2. Có shard primary hoặc replica unassigned không?
3. Delayed allocation có đang chờ node cũ quay lại không?
4. Allocation Explain có chỉ ra decider chặn nào không?
5. Disk watermark, allocation awareness/filter và tier capacity có phù hợp không?
6. Recovery đang chạy theo operation-based, file-based hay snapshot-based path?
7. Recovery throughput có ảnh hưởng search/indexing workload không?
8. Sau recovery, replica đã trở lại in-sync và cluster đạt health mong muốn chưa?

### Khả năng phục hồi dữ liệu

1. Có ít nhất một replica cho primary shard quan trọng không?
2. Replica có được đặt ở failure domain khác như node/rack/zone không?
3. Snapshot repository có bản backup gần đây và đã kiểm thử restore chưa?
4. Quy trình xử lý no_valid_shard_copy có ưu tiên khôi phục node hoặc snapshot không?
5. Force allocate stale/empty primary có yêu cầu chấp thuận data loss rõ ràng không?

## 14. Bài tập củng cố

1. **Replica promotion:** tạo index có một primary và một replica, dừng node giữ primary trong cluster lab và xác nhận replica được promote.
2. **Primary term:** ghi document trước/sau promotion, so sánh _primary_term và giải thích vì sao term thay đổi.
3. **Sequence number:** cập nhật một document nhiều lần, quan sát _seq_no và giải thích thứ tự operation.
4. **Optimistic concurrency:** gửi hai update với cùng cặp if_seq_no/if_primary_term; giải thích vì sao request thứ hai conflict.
5. **Global checkpoint:** cho replica chậm hơn primary trong một workload thử nghiệm, so sánh local/global checkpoint và giải thích ranh giới operation đã đồng bộ.
6. **wait_for_active_shards:** thử giá trị 1 và all khi replica bị unassigned. Ghi lại khác biệt giữa precondition và kết quả replication.
7. **Delayed allocation:** thay đổi node_left.delayed_timeout trong lab, quan sát delayed_unassigned_shards và ảnh hưởng khi node cũ quay lại.
8. **Peer recovery:** theo dõi CAT Recovery và Index Recovery API; xác định file/operation được đồng bộ.
9. **Allocation Explain:** tạo tình huống replica không thể allocate do thiếu node hoặc allocation filter; tìm decider cụ thể và sửa nguyên nhân.
10. **No valid shard copy:** mô tả quy trình khôi phục node cũ, restore snapshot và điều kiện cuối cùng mới cân nhắc stale/empty primary.
11. **Failure-domain design:** thiết kế allocation awareness cho ba availability zones và giải thích hành vi khi mất một zone.
12. **Incident runbook:** viết runbook xử lý node failure gồm phát hiện, promotion, health check, recovery, xác nhận dữ liệu và đóng sự cố.

**Tiêu chí hoàn thành:** người học giải thích được vì sao chỉ bản sao in-sync mới được promote, phân biệt primary term với sequence number/checkpoint, theo dõi được recovery và delayed allocation, chẩn đoán shard unassigned bằng Allocation Explain, đồng thời chọn phương án phục hồi phù hợp mà không ép dữ liệu stale thành primary một cách tùy tiện.

## 15. Tài liệu tham khảo chính thức

- [Elastic — Shard allocation, relocation, and recovery](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery)
- [Elastic — Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elastic — Index recovery settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/index-recovery-settings)
- [Elastic — Explain the shard allocations API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-allocation-explain)
- [Elastic — Reroute the cluster API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-reroute)
- [Elastic — Red or yellow cluster health status](https://www.elastic.co/docs/troubleshoot/elasticsearch/red-yellow-cluster-status)
- [Elastic — Diagnose unassigned shards](https://www.elastic.co/docs/troubleshoot/elasticsearch/diagnose-unassigned-shards)
- [Elastic — Create a document and wait for active shards](https://www.elastic.co/docs/api/elasticsearch/operation/operation-create)
- [Elastic — Tracking in-sync shard copies](https://www.elastic.co/blog/tracking-in-sync-shard-copies)

Primary promotion, in-sync allocation IDs, primary terms, checkpoints và recovery là các cơ chế nội bộ phối hợp với nhau. Tên setting, API response và chi tiết recovery có thể thay đổi theo phiên bản Elasticsearch. Hãy xác nhận tài liệu của phiên bản đang chạy, thử quy trình trên cluster lab và duy trì snapshot restore đã được kiểm chứng.

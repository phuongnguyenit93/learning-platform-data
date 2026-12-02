# Checkpoint, lịch sử thao tác và đồng bộ shard

Elasticsearch giữ các bản sao của mỗi shard đồng bộ bằng một lịch sử thao tác có thứ tự. Mỗi thao tác ghi trên primary được gán **sequence number**; **primary term** xác định thế hệ primary đã tạo thao tác. Trên từng shard copy, **local checkpoint** cho biết đến sequence number nào mọi thao tác trước đó đã được xử lý liên tục. **Global checkpoint** thể hiện ranh giới mà mọi shard copy đang thuộc nhóm in-sync đã xử lý xong. Những mốc này giúp Elasticsearch phát hiện bản sao bị chậm, chọn thao tác cần phát lại và tránh đưa một bản sao cũ thành primary.

Bài học thuộc chương **Tính đúng đắn** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung đi từ write path primary/replica, sequence number, primary term, local/global checkpoint đến translog, soft deletes, retention leases, peer recovery và optimistic concurrency control. Bài cũng phân biệt durability, refresh, flush và Lucene commit; đây là các khái niệm liên quan nhưng có mục tiêu khác nhau.

Checkpoint được theo dõi **riêng cho từng shard**. Một index có nhiều primary shards thì mỗi shard có sequence number và checkpoint riêng. Không cộng hoặc so sánh checkpoint của hai shard khác nhau như thể chúng thuộc một bộ đếm toàn index.

## 1. Vì sao cần lịch sử thao tác và checkpoint?

Một Elasticsearch index được chia thành primary shards. Mỗi primary shard có thể có một hoặc nhiều replica copies. Các bản sao trong cùng replication group cần giữ cùng lịch sử ghi để bất kỳ bản sao in-sync nào được chọn phục vụ đọc hoặc được promote thành primary đều có dữ liệu nhất quán.

Nếu chỉ so sánh số document hoặc dung lượng segment, Elasticsearch không thể biết chính xác bản sao đã xử lý thao tác nào. Ví dụ hai replica có cùng số document nhưng một bản sao thiếu thao tác cập nhật và bản sao kia thiếu thao tác xóa; số lượng document vẫn có thể bằng nhau nhưng nội dung khác nhau.

Elasticsearch dùng một số metadata để theo dõi lịch sử:

- `seq_no`: thứ tự thao tác trong lịch sử của một shard.
- `primary_term`: thế hệ primary tạo thao tác.
- `max_seq_no`: sequence number lớn nhất đã được cấp trên shard copy.
- `local_checkpoint`: sequence number lớn nhất mà mọi thao tác từ đầu lịch sử đến mốc đó đã được xử lý trên shard copy.
- `global_checkpoint`: sequence number lớn nhất đã được xử lý trên tất cả shard copies thuộc in-sync set.
- `history_uuid`: định danh lịch sử thao tác của shard, giúp xác nhận các bản sao đang tham chiếu cùng một lịch sử.

Nhờ các mốc này, Elasticsearch có thể xác định replica nào đã theo kịp, phần lịch sử nào cần phát lại và khi nào cần thực hiện recovery bằng cách sao chép file dữ liệu.

## 2. Primary, replica và in-sync copies

Mỗi shard replication group có một primary đang hoạt động và zero hoặc nhiều replica. Primary là nơi tiếp nhận và điều phối thao tác index/update/delete; replica giữ các bản sao dữ liệu để tăng khả năng chịu lỗi và hỗ trợ đọc.

### 2.1. Luồng ghi cơ bản

Một thao tác index đi qua các bước:

1. Coordinating node xác định shard đích dựa trên routing, thường từ `_id`.
2. Request được chuyển tới primary của shard.
3. Primary xác thực và thực thi thao tác, gán sequence number.
4. Primary gửi thao tác tới các replica thuộc **in-sync set**.
5. Mỗi replica thực thi thao tác trên bản sao cục bộ và trả kết quả.
6. Primary chỉ xác nhận thành công sau khi các in-sync copies đã xử lý thành công, hoặc một bản sao lỗi đã được loại khỏi in-sync set theo quy trình cluster coordination.

Sơ đồ:
~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Coordinating node
    participant P as Primary shard
    participant R1 as Replica 1
    participant R2 as Replica 2
    C->>N: Index request
    N->>P: Route to primary
    P->>P: Validate, assign seq_no
    par Replicate in parallel
        P->>R1: Apply operation
        R1-->>P: Ack + local checkpoint
    and
        P->>R2: Apply operation
        R2-->>P: Ack + local checkpoint
    end
    P-->>N: Acknowledge operation
    N-->>C: Success response
~~~

Primary không gửi thao tác cho mọi replica từng được tạo trong quá khứ. Nó gửi tới những shard copies đang được cluster xem là in-sync. Một replica bị mất kết nối có thể bị loại khỏi in-sync set sau khi cluster manager xác nhận thay đổi; sau đó Elasticsearch sẽ khởi tạo replica mới để khôi phục số bản sao mong muốn.

### 2.2. In-sync set là gì?

In-sync set là danh sách allocation IDs của các shard copies được cluster công nhận là có thể tham gia lịch sử nhất quán. Primary phải duy trì bảo đảm rằng thao tác đã được xác nhận cho client đã được xử lý bởi mọi copy trong danh sách này.

Khi một replica không xử lý được thao tác, primary yêu cầu cluster manager loại copy đó khỏi in-sync set. Chỉ sau khi việc loại bỏ được xác nhận, primary mới có thể hoàn tất acknowledgement cho thao tác. Điều này ngăn Elasticsearch xác nhận một write trong khi một bản sao vẫn được coi là in-sync nhưng chưa nhận write.

### 2.3. Điều gì xảy ra khi primary lỗi?

Nếu primary lỗi, cluster manager có thể promote một replica in-sync thành primary mới. Replica được promote tiếp tục lịch sử shard với primary term mới. Replica cũ không được phép tiếp tục ghi như primary hợp lệ; các request đến từ primary đã bị demote sẽ bị từ chối.

Nếu chỉ còn một primary copy và không có replica, cluster vẫn có thể tiếp tục nhận ghi. Tuy nhiên, dữ liệu chỉ còn một bản sao vật lý; hỏng ổ đĩa hoặc mất node có thể làm mất dữ liệu. Replica tăng khả năng chịu lỗi nhưng không thay thế snapshot backup.

## 3. Sequence number và primary term

Mỗi thao tác thay đổi dữ liệu trên một shard được primary gán sequence number. Sequence number tăng theo lịch sử của shard và giúp xác định thứ tự thao tác, kể cả khi các request được xử lý đồng thời hoặc replica nhận chúng không theo thứ tự.

Primary term là bộ đếm thế hệ primary. Khi primary mới được promote, term tăng. Kết hợp `seq_no` và `primary_term` giúp phân biệt thao tác trong các thế hệ primary khác nhau.

### 3.1. Sequence number

Ví dụ một shard nhận các thao tác:

| Thao tác | Sequence number |
| --- | ---: |
| Tạo document A | 40 |
| Cập nhật document B | 41 |
| Xóa document C | 42 |
| Tạo document D | 43 |

Sequence number có phạm vi **một shard**, không phải một counter chung cho toàn cluster. Hai thao tác có `seq_no = 43` ở hai shard khác nhau không phải cùng một thao tác.

Sequence number được cấp trên primary. Replica áp dụng thao tác mang sequence number đó; replica không tự cấp một sequence number độc lập cho cùng thao tác.

### 3.2. Primary term

Giả sử primary ban đầu hoạt động với term 5. Sau khi node primary lỗi, một replica in-sync được promote và term tăng lên 6. Các thao tác mới do primary mới tạo sẽ mang term 6.

Term mới giúp phân biệt lịch sử của primary cũ và primary mới. Một primary cũ bị cô lập khỏi cluster có thể vẫn còn chạy trong thời gian ngắn, nhưng replica sẽ từ chối các thao tác đến từ primary đã bị demote.

### 3.3. Hai giá trị trong response

Index API trả metadata tương tự:

~~~json
{
  "_index": "orders",
  "_id": "order-100",
  "_version": 3,
  "_seq_no": 43,
  "_primary_term": 6,
  "result": "updated",
  "_shards": {
    "total": 2,
    "successful": 2,
    "failed": 0
  }
}
~~~

- `_seq_no` xác định vị trí thao tác trong lịch sử shard.
- `_primary_term` xác định thế hệ primary tạo thao tác.
- `_version` là metadata versioning của document; không thay thế sequence number và primary term cho optimistic concurrency control.
- `_shards` cho biết kết quả replication của request.

## 4. Local checkpoint

Local checkpoint là sequence number lớn nhất mà shard copy đã xử lý **đầy đủ mọi thao tác từ đầu lịch sử cho đến sequence number đó**. Nó không đơn giản là sequence number lớn nhất copy từng nhìn thấy.

### 4.1. Vì sao cần checkpoint liên tục?

Replica có thể nhận các thao tác song song. Ví dụ replica đã xử lý sequence number 51, 52 và 54 nhưng chưa nhận hoặc chưa hoàn thành 53. `max_seq_no` có thể là 54, nhưng local checkpoint vẫn là 52 vì lịch sử còn một khoảng trống.

Khi thao tác 53 hoàn tất, local checkpoint có thể nhảy từ 52 lên 54.

Ví dụ:

| Thời điểm | Các seq_no đã xử lý | max_seq_no | local_checkpoint |
| --- | --- | ---: | ---: |
| T0 | 50, 51, 52 | 52 | 52 |
| T1 | 50, 51, 52, 54 | 54 | 52 |
| T2 | 50, 51, 52, 53, 54 | 54 | 54 |

Local checkpoint biểu thị tính liên tục của lịch sử, không chỉ biểu thị thao tác mới nhất đã đến.

### 4.2. Ví dụ trên primary và replica

Giả sử primary và hai replica có trạng thái:

| Shard copy | max_seq_no | local_checkpoint | Diễn giải |
| --- | ---: | ---: | --- |
| Primary | 108 | 108 | Đã xử lý liên tục đến 108 |
| Replica A | 108 | 108 | Đã theo kịp primary |
| Replica B | 108 | 106 | Đã nhìn thấy 108 nhưng còn thiếu thao tác 107 |

Replica B có `max_seq_no` bằng primary nhưng vẫn chưa theo kịp vì local checkpoint thấp hơn. Đây là lý do chỉ so sánh `max_seq_no` không đủ để đánh giá đồng bộ.

### 4.3. Checkpoint không phải refresh

Local checkpoint theo dõi thao tác đã được xử lý trong lịch sử shard. Nó không cho biết document đã searchable qua Search API hay chưa. Search visibility phụ thuộc refresh. Một thao tác có thể đã được xử lý và checkpoint tiến lên nhưng vẫn chưa xuất hiện trong search response cho đến lần refresh tiếp theo.

## 5. Global checkpoint

Global checkpoint là sequence number lớn nhất mà **mọi shard copy trong in-sync set** đã xử lý đầy đủ. Primary tính mốc này từ tiến độ local checkpoint của các in-sync copies và đồng bộ mốc tới replica.

Nếu local checkpoint của các in-sync copies lần lượt là 108, 108 và 106 thì global checkpoint không thể vượt quá 106.

### 5.1. Ví dụ tính global checkpoint

| Shard copy | local_checkpoint |
| --- | ---: |
| Primary | 108 |
| Replica A | 108 |
| Replica B | 106 |
| Global checkpoint | **106** |

Khi Replica B xử lý hết các thao tác còn thiếu và local checkpoint lên 108, global checkpoint có thể tiến tới 108.

### 5.2. Ý nghĩa của global checkpoint

Global checkpoint đánh dấu ranh giới mà mọi bản sao đang in-sync đều đã xử lý xong. Các thao tác sau mốc này có thể vẫn đang được replicate hoặc có thể cần kiểm tra khi xảy ra failover. Các thao tác ở hoặc dưới mốc đã được xử lý trên toàn bộ in-sync set tại thời điểm checkpoint được xác lập.

Global checkpoint hỗ trợ:

- Xác định phần lịch sử đã an toàn trên các in-sync copies.
- Giới hạn lịch sử thao tác cần giữ cho replica recovery.
- Xác định tiến độ đồng bộ giữa primary và replicas.
- Hỗ trợ recovery và replication dựa trên sequence numbers.

Global checkpoint **không phải** Lucene commit, refresh checkpoint hay snapshot backup. Nó nói về tiến độ xử lý lịch sử thao tác giữa shard copies.

### 5.3. Khi replica bị loại khỏi in-sync set

Global checkpoint được tính dựa trên in-sync set hiện tại. Nếu một replica không thể theo kịp và được cluster manager loại khỏi in-sync set, nó không còn giữ global checkpoint lại. Elasticsearch sẽ cần tạo hoặc phục hồi replica để khôi phục số bản sao cấu hình.

Vì vậy, khi quan sát global checkpoint, hãy xem cùng trạng thái shard và allocation. Không kết luận dữ liệu mất chỉ vì một replica tạm thời unassigned; cần kiểm tra primary, in-sync copies và recovery state.

## 6. Lịch sử thao tác, soft deletes và retention leases

Elasticsearch cần giữ đủ lịch sử thao tác để replica bị chậm có thể bắt kịp mà không phải sao chép lại toàn bộ dữ liệu. Cơ chế này dựa trên sequence numbers, soft deletes và retention leases.

### 6.1. Operation history

Operation history là chuỗi thao tác đã xảy ra trên shard: index, update, delete và các thao tác nội bộ cần thiết để duy trì lịch sử. Mỗi thao tác có sequence number và primary term.

Lịch sử không được giữ vô hạn. Khi thao tác đã an toàn và không còn consumer nào cần replay, Elasticsearch có thể dọn phần lịch sử cũ theo cơ chế retention và merge.

### 6.2. Soft deletes

Soft delete giữ dấu vết thao tác xóa/cập nhật trong lịch sử Lucene thay vì loại bỏ ngay mọi thông tin cần cho replication. Cơ chế này cho phép replica hoặc follower lấy lại các thao tác đã bỏ lỡ khi history vẫn còn.

Trên các index mới của Elasticsearch hiện đại, soft deletes được bật mặc định. Đây là cơ chế nền tảng cho peer recovery dựa trên operation history và cross-cluster replication. Không tắt soft deletes nếu chưa hiểu rõ các tính năng phụ thuộc vào nó.

### 6.3. Retention leases

Retention lease là cam kết giữ lịch sử thao tác từ một sequence number nhất định trong một khoảng thời gian để consumer có cơ hội đọc lại. Replica recovery và cross-cluster replication sử dụng retention lease để tránh merge xóa mất lịch sử cần thiết.

`index.soft_deletes.retention_lease.period` xác định thời gian tối đa một lease được giữ trước khi bị xem là hết hạn. Giá trị mặc định thường là 12 giờ. Đây là thời hạn của lease, không phải chính sách retention document hay thời gian lưu translog.

Nếu consumer offline quá lâu, lease hết hạn và lịch sử cũ có thể bị loại bỏ trong merge. Khi đó Elasticsearch có thể phải dùng file-based recovery thay vì chỉ replay operation history. Với cross-cluster replication, nếu leader không còn giữ các thao tác cần thiết, follower có thể phải được tạo lại theo hướng dẫn recovery.

### 6.4. Global checkpoint và retention không đồng nghĩa

Global checkpoint giúp xác định thao tác đã được xử lý trên in-sync copies. Retention lease có thể yêu cầu giữ một phần lịch sử để replica/follower chậm vẫn đọc được. Do đó, một thao tác đã nằm dưới global checkpoint vẫn có thể được giữ trong soft deletes vì một retention lease còn hiệu lực.

Đừng diễn giải global checkpoint là “mọi operation cũ đã bị xóa” hoặc retention lease là “mọi document được giữ lại”. Đây là metadata và cơ chế giữ lịch sử thao tác, không phải retention policy của dữ liệu nghiệp vụ.

## 7. Đồng bộ replica và shard recovery

Khi replica mới được tạo, node quay lại cluster hoặc shard được relocate, Elasticsearch phải đưa shard copy đích về trạng thái nhất quán với primary.

Có hai hướng recovery chính:

1. **Operation-based recovery**: phát lại các thao tác còn được giữ trong lịch sử từ điểm replica đã xử lý.
2. **File-based recovery**: sao chép các segment/file dữ liệu cần thiết từ shard copy nguồn, sau đó bắt kịp các thao tác mới phát sinh.

### 7.1. Operation-based recovery

Khi primary còn giữ history phù hợp và replica có thể xác định điểm tiếp tục, Elasticsearch có thể gửi các operation còn thiếu. Cách này thường giảm lượng dữ liệu phải truyền khi replica chỉ chậm một khoảng ngắn.

### 7.2. File-based recovery

Nếu history không còn đủ, Elasticsearch cần sao chép dữ liệu Lucene từ shard copy nguồn. Sau khi các file cần thiết được chuyển, recovery áp dụng những thao tác phát sinh trong lúc sao chép để bắt kịp.

File-based recovery thường truyền nhiều dữ liệu hơn nhưng vẫn đưa shard copy về trạng thái đúng. Tốc độ phụ thuộc dung lượng shard, disk throughput, network, recovery throttling và tải cluster.

### 7.3. Recovery không chỉ là copy file

Trong quá trình recovery, Elasticsearch cần giữ nhất quán giữa:

- Dữ liệu Lucene đã commit.
- Các thao tác trong translog.
- Sequence number và local checkpoint.
- Global checkpoint.
- History/retention lease nếu dùng operation-based recovery.

Sau khi recovery hoàn tất, shard copy mới chuyển sang trạng thái started và có thể phục vụ search/indexing theo vai trò được cấp phát.

## 8. Translog và durability

Translog là transaction log của mỗi shard copy. Các thao tác index/delete được ghi vào translog để có thể phục hồi sau khi process hoặc node gặp sự cố trước khi chúng được bao gồm trong một Lucene commit.

### 8.1. Vì sao cần translog?

Lucene commit là thao tác tương đối tốn kém. Elasticsearch không thực hiện một Lucene commit cho từng document. Translog ghi lại thao tác mới để nếu node restart, Elasticsearch có thể replay những thao tác đã được ghi log nhưng chưa nằm trong Lucene commit cuối cùng.

Translog và operation history có quan hệ nhưng không đồng nhất:

- Translog là log phục hồi cục bộ cho shard copy.
- Operation history/soft deletes phục vụ đồng bộ và recovery giữa các shard copies.
- Lucene segments/commit là cấu trúc dữ liệu tìm kiếm đã được commit.

### 8.2. index.translog.durability

Mặc định, `index.translog.durability` là `request`:

- Elasticsearch fsync và commit translog cho request ghi.
- Với replication, việc ghi translog được xác nhận trên primary và các replica được cấp phát/in-sync theo write path.
- Request chỉ được xác nhận thành công sau khi điều kiện durability và replication tương ứng hoàn tất.

Nếu đặt `index.translog.durability: async`, translog được fsync theo chu kỳ `index.translog.sync_interval` thay vì sau mỗi request. Một số thao tác vừa được client nhận acknowledgement có thể mất nếu node hoặc hệ điều hành gặp sự cố trước lần sync tiếp theo.

`async` là đánh đổi durability để tăng throughput. Chỉ dùng khi nghiệp vụ chấp nhận mất một khoảng writes gần nhất và đã có cơ chế tái tạo dữ liệu từ nguồn khác.

### 8.3. Translog settings

Có thể xem cấu hình:

~~~http
GET /orders/_settings?include_defaults=true&filter_path=*.settings.index.translog.*
~~~

Các setting thường gặp:

| Setting | Vai trò |
| --- | --- |
| `index.translog.durability` | `request` hoặc `async` |
| `index.translog.sync_interval` | Chu kỳ fsync khi dùng async; mặc định thường là 5 giây |
| `index.translog.flush_threshold_size` | Ngưỡng translog khiến Elasticsearch thực hiện flush |

Không tăng ngưỡng translog tùy tiện để “giữ lịch sử lâu hơn”. Translog lớn có thể làm thời gian recovery dài hơn; retention history và retention lease có cơ chế riêng.

## 9. Refresh, flush, fsync và Lucene commit

Các thao tác này thường bị nhầm lẫn vì đều liên quan đến dữ liệu mới được ghi. Chúng giải quyết các vấn đề khác nhau.

| Cơ chế | Mục tiêu | Điều nó không bảo đảm |
| --- | --- | --- |
| Refresh | Làm thay đổi mới searchable qua Search API | Không phải Lucene commit hoặc snapshot |
| Translog fsync | Đảm bảo translog được đẩy xuống storage theo durability setting | Không làm document xuất hiện ngay trong search |
| Flush | Tạo Lucene commit và bắt đầu translog generation mới | Không thay thế refresh semantics |
| Lucene commit | Ghi điểm commit của Lucene để phục hồi segment | Không đồng nghĩa snapshot backup |

### 9.1. Refresh

Refresh mở reader mới trên dữ liệu Lucene đã xử lý để Search API nhìn thấy document mới. Elasticsearch mặc định refresh định kỳ cho index đang được search; khoảng thời gian phụ thuộc cấu hình và điều kiện hoạt động.

Index request có thể dùng:

~~~http
PUT /orders/_doc/100?refresh=wait_for
Content-Type: application/json

{
  "status": "paid",
  "amount": 250000
}
~~~

`refresh=wait_for` đợi refresh tiếp theo làm document searchable trước khi trả response. Nó không có nghĩa là client đang yêu cầu một Lucene commit sau từng request.

### 9.2. Flush

Flush tạo Lucene commit và bắt đầu translog generation mới. Elasticsearch tự flush theo heuristic để giới hạn kích thước translog và thời gian replay khi recovery. Manual flush API có tồn tại nhưng thường không cần gọi trong ứng dụng:

~~~http
POST /orders/_flush
~~~

Không gọi flush sau từng document. Flush thường xuyên làm tăng chi phí I/O và commit mà không phải cách tối ưu để cải thiện search visibility.

### 9.3. Fsync translog

Fsync yêu cầu hệ điều hành đẩy dữ liệu translog xuống storage theo durability policy. Với `request`, đây là một phần của write acknowledgement. Với `async`, thao tác fsync được gom theo chu kỳ, nên có cửa sổ mất dữ liệu khi sự cố xảy ra.

### 9.4. Ba câu hỏi độc lập

Khi kiểm tra một write, hãy tách ba câu hỏi:

1. **Đã được acknowledge và durable chưa?** Kiểm tra translog durability và write response.
2. **Đã searchable chưa?** Kiểm tra refresh semantics.
3. **Các replica đã theo kịp chưa?** Kiểm tra in-sync copies, checkpoints và shard state.

Một câu trả lời “yes” không tự động trả lời hai câu còn lại.

## 10. Đọc dữ liệu và tính nhất quán

Elasticsearch dùng mô hình near-real-time search. Search request có thể được phục vụ bởi primary hoặc một replica đang active của mỗi shard. Trong điều kiện bình thường, các in-sync copies giữ lịch sử giống nhau, ngoại trừ thao tác đang bay trong quá trình replication.

### 10.1. Search có thể thấy write trước acknowledgement

Primary thực thi thao tác trước rồi mới chờ replica. Một search đồng thời có thể đọc từ primary sau khi thao tác đã được áp dụng cục bộ nhưng trước khi write response được trả về client. Đây là hệ quả của xử lý đồng thời, không phải bằng chứng replica đã đồng bộ.

### 10.2. Search và GET by ID

Search phụ thuộc refresh nên có thể chưa thấy document mới. GET by ID là realtime theo mặc định và có thể đọc thay đổi mới từ shard, kể cả khi chưa có refresh. Hai API có semantics visibility khác nhau.

### 10.3. Replica selection

Coordinating node chọn một active shard copy cho từng shard liên quan đến search. Mặc định Elasticsearch dùng adaptive replica selection để chọn bản sao phù hợp dựa trên tải và độ trễ. Search không nhất thiết luôn đọc primary.

### 10.4. Kiểm tra partial results

Search có thể trả HTTP 200 dù một hoặc nhiều shard gặp lỗi và kết quả chỉ là partial. Hãy kiểm tra:

- `timed_out`.
- `_shards.total`.
- `_shards.successful`.
- `_shards.failed`.
- Mảng `_shards.failures` nếu có.

Nếu ứng dụng yêu cầu kết quả đầy đủ, không được chỉ kiểm tra HTTP status. Cần xử lý shard failures theo chính sách nghiệp vụ.

### 10.5. wait_for_active_shards

Tham số `wait_for_active_shards` quy định số shard copies phải active trước khi thao tác ghi bắt đầu:

~~~http
PUT /orders/_doc/100?wait_for_active_shards=all
Content-Type: application/json

{
  "status": "created"
}
~~~

Giá trị mặc định là `1`, tức primary phải active. `all` yêu cầu primary và toàn bộ replicas được cấu hình phải active trước khi bắt đầu ghi; request có thể timeout nếu replica chưa được cấp phát.

Đây là điều kiện trước khi write chạy. Nó không thay thế replication acknowledgement, translog durability hoặc refresh. Kiểm tra active copies diễn ra trước khi thao tác bắt đầu; một replica vẫn có thể gặp sự cố ngay sau thời điểm kiểm tra, vì vậy setting này giảm rủi ro nhưng không loại bỏ hoàn toàn khả năng write chỉ còn ít bản sao hơn dự kiến. Nếu muốn search thấy document ngay sau write, cần thêm refresh semantics phù hợp.

### 10.6. Cluster health

- `green`: tất cả primary và replica shards được cấp phát.
- `yellow`: tất cả primary shards được cấp phát nhưng có replica chưa được cấp phát.
- `red`: ít nhất một primary shard chưa được cấp phát.

Yellow không tự động có nghĩa primary đang mất dữ liệu; nó cho biết cluster chưa có đủ shard copies theo cấu hình. Red có thể khiến một phần dữ liệu không khả dụng. Luôn kiểm tra allocation và recovery thay vì chỉ nhìn màu health.
## 11. Optimistic concurrency control

Sequence number và primary term cũng được dùng để ngăn một client ghi đè thay đổi mới hơn của client khác. Cơ chế này gọi là **optimistic concurrency control (OCC)**.

### 11.1. Vấn đề lost update

Giả sử hai client đọc cùng một document ở trạng thái `pending`:

1. Client A đọc document và chuẩn bị chuyển status thành `paid`.
2. Client B cũng đọc document và chuẩn bị chuyển status thành `cancelled`.
3. A ghi trước.
4. B ghi sau bằng dữ liệu cũ và vô tình ghi đè thay đổi của A.

Nếu không kiểm tra phiên bản đọc, thao tác sau có thể xóa mất thay đổi của thao tác trước.

### 11.2. Đọc sequence number và primary term

GET API trả về `_seq_no` và `_primary_term`:

~~~http
GET /orders/_doc/order-100
~~~

Response ví dụ:

~~~json
{
  "_index": "orders",
  "_id": "order-100",
  "_seq_no": 43,
  "_primary_term": 6,
  "found": true,
  "_source": {
    "status": "pending",
    "amount": 250000
  }
}
~~~

Search API cũng có thể trả hai trường này cho mỗi hit bằng `seq_no_primary_term=true`.

### 11.3. Ghi có điều kiện

Client chỉ cập nhật nếu document vẫn ở đúng sequence number và primary term đã đọc:

~~~http
POST /orders/_update/order-100?if_seq_no=43&if_primary_term=6
Content-Type: application/json

{
  "doc": {
    "status": "paid"
  }
}
~~~

Nếu một client khác đã cập nhật document trước đó, sequence number không còn khớp và Elasticsearch trả HTTP 409 version conflict. Client cần đọc lại dữ liệu, áp dụng lại logic nghiệp vụ trên trạng thái mới và thử lại theo giới hạn retry.

### 11.4. OCC không phải replication checkpoint

- OCC kiểm soát xung đột khi nhiều client thay đổi cùng document.
- Local/global checkpoint theo dõi tiến độ lịch sử giữa các shard copies.
- Primary term bảo vệ lịch sử khi primary thay đổi.
- Refresh quyết định khi nào Search API nhìn thấy thay đổi.

Không dùng `_version` hoặc timestamp tự tạo để thay thế OCC bằng `if_seq_no` và `if_primary_term` khi cần bảo vệ thay đổi đồng thời.

## 12. Quan sát checkpoint và trạng thái shard

Elasticsearch cung cấp API để kiểm tra sequence numbers, shard state, recovery và translog. Khi điều tra replica chậm, nên xem nhiều nguồn cùng lúc thay vì dựa vào một con số.

### 12.1. CAT shards

Để quan sát trạng thái từng shard copy:

~~~http
GET /_cat/shards/orders?v&h=index,shard,prirep,state,node,seq_no.max,seq_no.local_checkpoint,seq_no.global_checkpoint
~~~

Các cột chính:

| Cột | Ý nghĩa |
| --- | --- |
| `prirep` | `p` là primary, `r` là replica |
| `state` | Trạng thái shard copy |
| `node` | Node đang giữ shard copy |
| `seq_no.max` | Sequence number lớn nhất đã được cấp/nhìn thấy |
| `seq_no.local_checkpoint` | Mốc liên tục đã xử lý trên shard copy |
| `seq_no.global_checkpoint` | Mốc toàn cục của replication group |

CAT APIs được thiết kế cho người vận hành đọc trong terminal hoặc Kibana Dev Tools. Với ứng dụng cần dữ liệu có cấu trúc, dùng Stats/Recovery APIs thay vì parse CAT output.

### 12.2. Index stats theo shard

~~~http
GET /orders/_stats?level=shards
~~~

Response chứa thống kê theo index, primary/total và từng shard copy. Có thể thu hẹp output:

~~~http
GET /orders/_stats?level=shards&filter_path=indices.*.shards.*.seq_no,indices.*.shards.*.translog
~~~

Đối chiếu `seq_no.max`, `local_checkpoint`, `global_checkpoint` giữa primary và replicas. Các giá trị có thể thay đổi trong lúc ghi; hãy đọc lại sau một khoảng ổn định nếu đang điều tra lag.

### 12.3. Recovery API

~~~http
GET /orders/_recovery?human=true
~~~

API cho biết recovery đang chạy hoặc recovery gần nhất của shard copies hiện tồn tại. Với data stream, API trả thông tin cho backing indices. Nó giúp quan sát:

- Recovery type và source/target node.
- File bytes đã phục hồi.
- Translog operations đã phát lại.
- Thời gian và trạng thái recovery.

Thông tin recovery không phải lịch sử vô hạn; API chỉ phản ánh các recovery được lưu trong cluster state và các shard copies hiện còn tồn tại.

### 12.4. CAT recovery

~~~http
GET /_cat/recovery/orders?v
~~~

CAT recovery hữu ích để đọc nhanh tiến độ trong lúc vận hành. Với hệ thống giám sát hoặc ứng dụng, dùng Recovery API có cấu trúc.

### 12.5. Translog stats

~~~http
GET /_nodes/stats/indices/translog
~~~

Hoặc xem stats của index:

~~~http
GET /orders/_stats?level=shards
~~~

Theo dõi translog operations, size, uncommitted operations và thời gian sync. Một translog lớn có thể làm tăng công việc recovery; cần kiểm tra indexing rate, flush, disk và node pressure trước khi thay đổi setting.

### 12.6. Cluster health và allocation

~~~http
GET /_cluster/health/orders?level=shards
~~~

Nếu replica unassigned hoặc recovery không tiến triển, xem lý do allocation:

~~~http
POST /_cluster/allocation/explain
Content-Type: application/json

{
  "index": "orders",
  "shard": 0,
  "primary": false
}
~~~

Allocation explain giúp phân biệt thiếu node, disk watermark, allocation filter, awareness rule hoặc lỗi shard store. Không ép allocate một bản sao stale làm primary chỉ để chuyển cluster sang green.

## 13. Phân tích các tình huống lỗi

### 13.1. Replica có max_seq_no bằng primary nhưng local checkpoint thấp hơn

Điều này có thể xảy ra khi thao tác được nhận không theo thứ tự. Replica đã thấy sequence number mới nhất nhưng còn một sequence number ở giữa chưa hoàn thành. Local checkpoint chưa thể tiến qua khoảng trống.

Hãy xem:

- Primary và replica local checkpoint.
- Global checkpoint.
- Recovery state.
- Indexing/recovery thread pool và network/disk pressure.

Đừng chỉ so sánh `max_seq_no`.

### 13.2. Global checkpoint đứng yên

Global checkpoint có thể đứng yên khi một in-sync copy chưa xử lý hết các thao tác trước đó. Kiểm tra replica có đang INITIALIZING, bị nghẽn I/O, gặp lỗi mapping/operation hay bị network partition không.

Nếu replica không thể phục hồi, Elasticsearch có thể cần loại nó khỏi in-sync set theo quy trình cluster coordination. Không tự sửa allocation metadata hoặc xóa shard data path để ép checkpoint tiến lên.

### 13.3. Replica unassigned và cluster yellow

Yellow thường nghĩa là primary hoạt động nhưng một hoặc nhiều replicas chưa được cấp phát. Kiểm tra:

1. `GET /_cluster/health/orders?level=shards`.
2. `GET /_cat/shards/orders?v`.
3. `POST /_cluster/allocation/explain` cho shard unassigned.
4. Disk watermarks, số node, allocation awareness và recovery logs.

Nếu chỉ có một data node nhưng index có một replica, replica không thể được cấp phát cùng node với primary; yellow là trạng thái dự kiến cho cấu hình đó.

### 13.4. Search trả HTTP 200 nhưng thiếu shard results

Search API có thể trả partial results. Kiểm tra `timed_out`, `_shards.failed` và `_shards.failures`. Nếu kết quả đầy đủ là yêu cầu nghiệp vụ, ứng dụng phải xem partial response là không hoàn chỉnh và có chính sách retry/fail phù hợp.

### 13.5. Write được acknowledge nhưng Search chưa tìm thấy document

Đây thường là khác biệt giữa durability và visibility. Write có thể đã được xử lý và translog đã được sync, nhưng refresh chưa diễn ra. Dùng `refresh=wait_for` khi cần đợi search visibility; không dùng flush để thay thế refresh.

### 13.6. Replica recovery truyền nhiều dữ liệu

Nếu history cần thiết không còn trong soft deletes/retention window, Elasticsearch có thể phải dùng file-based recovery. Kiểm tra recovery API, shard size, retention lease, disk throughput và network. Đừng tăng retention lease vô hạn mà không tính dung lượng và chi phí merge.

### 13.7. HTTP 409 khi dùng OCC

Một client khác đã thay đổi document sau lần đọc. Đọc lại document, kiểm tra thay đổi có ảnh hưởng logic hay không, sau đó áp dụng lại thao tác trên trạng thái mới. Không tự động retry cùng `if_seq_no` và `if_primary_term` cũ vì chúng vẫn không hợp lệ.

## 14. Lab: quan sát sequence number và checkpoint

Lab tạo index có một primary và một replica. Để quan sát hai shard copies trên hai node, cluster cần ít nhất hai data nodes có thể giữ hai bản sao. Nếu chỉ có một node, replica sẽ unassigned và cluster yellow; có thể đặt `number_of_replicas: 0` để thực hành primary trước.

### Bước 1. Tạo index

~~~http
PUT /checkpoint-lab
Content-Type: application/json

{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "amount": {
        "type": "long"
      },
      "updated_at": {
        "type": "date"
      }
    }
  }
}
~~~

### Bước 2. Index một số document

~~~http
POST /checkpoint-lab/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"index":{"_id":"order-1"}}
{"order_id":"order-1","status":"pending","amount":100000,"updated_at":"2026-11-29T10:00:00Z"}
{"index":{"_id":"order-2"}}
{"order_id":"order-2","status":"paid","amount":250000,"updated_at":"2026-11-29T10:01:00Z"}
{"index":{"_id":"order-3"}}
{"order_id":"order-3","status":"cancelled","amount":75000,"updated_at":"2026-11-29T10:02:00Z"}
~~~

Lưu `_seq_no` và `_primary_term` từ response của từng item. Sequence number của ba document thuộc cùng shard vì lab chỉ có một primary shard.

### Bước 3. Quan sát primary và replica

~~~http
GET /_cat/shards/checkpoint-lab?v&h=index,shard,prirep,state,node,seq_no.max,seq_no.local_checkpoint,seq_no.global_checkpoint
~~~

Khi hai bản sao đã theo kịp, local checkpoint của primary và replica thường bằng nhau và global checkpoint không vượt quá mốc liên tục chung. Các request ghi mới có thể khiến số liệu thay đổi giữa hai lần quan sát.

### Bước 4. Kiểm tra index stats

~~~http
GET /checkpoint-lab/_stats?level=shards
~~~

Tìm phần `seq_no` và `translog` cho từng shard copy. So sánh `max_seq_no`, `local_checkpoint` và `global_checkpoint`.

### Bước 5. Search kèm metadata concurrency

~~~http
GET /checkpoint-lab/_search?seq_no_primary_term=true
Content-Type: application/json

{
  "query": {
    "match_all": {}
  }
}
~~~

Mỗi hit có `_seq_no` và `_primary_term`. So sánh metadata với kết quả index request ở bước 2.

### Bước 6. So sánh realtime GET và Search

~~~http
GET /checkpoint-lab/_doc/order-1
~~~

Sau đó search:

~~~http
GET /checkpoint-lab/_search
Content-Type: application/json

{
  "query": {
    "term": {
      "order_id": "order-1"
    }
  }
}
~~~

GET by ID là realtime; Search phụ thuộc refresh. Trong lab đã dùng `refresh=wait_for` nên document được làm searchable trước khi bulk request trả về.

### Bước 7. Quan sát recovery và translog

~~~http
GET /checkpoint-lab/_recovery?human=true
~~~

~~~http
GET /checkpoint-lab/_settings?include_defaults=true&filter_path=*.settings.index.translog.*
~~~

Ghi lại recovery type, translog size và durability setting. Không thay đổi durability chỉ để thử nghiệm trên cluster có dữ liệu quan trọng.

### Bước 8. Thử OCC

Đọc document:

~~~http
GET /checkpoint-lab/_doc/order-1
~~~

Lấy `_seq_no` và `_primary_term` từ response, rồi dùng hai giá trị đó trong update:

~~~http
POST /checkpoint-lab/_update/order-1?if_seq_no=SEQ_NO&if_primary_term=PRIMARY_TERM
Content-Type: application/json

{
  "doc": {
    "status": "paid"
  }
}
~~~

Thực hiện lại request cũ với cùng sequence number và primary term. Request thứ hai phải nhận version conflict vì document đã thay đổi. Đọc lại document, lấy metadata mới và quyết định thao tác tiếp theo.

### Bước 9. Xem trạng thái shard sau các thao tác

~~~http
GET /_cluster/health/checkpoint-lab?level=shards
~~~

~~~http
GET /_cat/shards/checkpoint-lab?v
~~~

Nếu cluster có hai data nodes và replica đã active, health có thể green. Nếu chỉ có một node, replica unassigned và health yellow là đúng với cấu hình lab.

## 15. Thực hành phân tích kịch bản đồng bộ

Bảng dưới đây mô tả các giá trị giả định để luyện cách đọc checkpoint; đây không phải output cố định của Elasticsearch.

### Kịch bản A: replica xử lý đủ thứ tự

| Copy | max_seq_no | local_checkpoint |
| --- | ---: | ---: |
| Primary | 200 | 200 |
| Replica A | 200 | 200 |
| Global checkpoint | — | **200** |

Tất cả in-sync copies đã xử lý liên tục đến 200. Không còn khoảng trống lịch sử trong phạm vi đó.

### Kịch bản B: replica nhận thao tác lệch thứ tự

| Copy | max_seq_no | local_checkpoint |
| --- | ---: | ---: |
| Primary | 205 | 205 |
| Replica A | 205 | 203 |
| Global checkpoint | — | **203** |

Replica A đã nhìn thấy sequence number 205 nhưng còn thiếu 204. Local checkpoint của replica giữ ở 203; global checkpoint không thể vượt quá 203.

### Kịch bản C: replica bị loại khỏi in-sync set

| Copy | Trạng thái | local_checkpoint |
| --- | --- | ---: |
| Primary | In-sync | 210 |
| Replica A | In-sync | 210 |
| Replica B | Đã bị loại khỏi in-sync set | 190 |
| Global checkpoint | — | **210** |

Global checkpoint được tính theo in-sync set hiện tại. Replica B không còn tham gia phép tính sau khi việc loại bỏ được cluster manager xác nhận. Replica này phải recovery trước khi trở lại trạng thái in-sync.

### Kịch bản D: replica offline lâu, history không còn

Replica quay lại sau thời gian dài. Nếu retention lease hết hạn và các thao tác cần thiết đã bị merge khỏi history, operation-based recovery có thể không thực hiện được. Elasticsearch sẽ dùng file-based recovery để đồng bộ dữ liệu từ shard copy nguồn.

## 16. Nguyên tắc vận hành và tối ưu

- Giữ replica count phù hợp với yêu cầu availability và số data nodes.
- Theo dõi cluster health, unassigned shards và recovery state; một replica chậm có thể làm tăng latency ghi vì primary phải chờ các in-sync copies xử lý thao tác.
- Dùng translog durability mặc định `request` nếu chưa có yêu cầu rõ ràng về đánh đổi durability.
- Chỉ dùng `async` khi nghiệp vụ chấp nhận cửa sổ mất writes và có thể tái tạo dữ liệu.
- Không flush thủ công sau mỗi write; để Elasticsearch tự quản lý flush.
- Dùng `refresh=wait_for` cho các luồng cần search visibility ngay, tránh ép refresh liên tục ở tải cao.
- Theo dõi local/global checkpoints để phát hiện replica lag, nhưng đọc cùng shard state và recovery metrics.
- Giữ mapping nhất quán giữa index generations để replica không gặp lỗi khi áp dụng operation.
- Không thao tác trực tiếp lên data path của node hoặc chỉnh cluster metadata để “sửa” checkpoint.
- Dùng snapshot repository để backup; replica và checkpoint không thay thế backup.
- Dùng OCC cho các document bị nhiều client cập nhật đồng thời.
- Với cross-cluster replication, theo dõi follower lag, retention leases và khả năng giữ operation history trên leader.

## 17. Lỗi thường gặp

| Nhầm lẫn hoặc thao tác sai | Hậu quả | Cách hiểu/cách xử lý |
| --- | --- | --- |
| Coi `max_seq_no` là checkpoint liên tục | Bỏ sót sequence number bị thiếu | So sánh `local_checkpoint` |
| Coi global checkpoint là max sequence number của primary | Đánh giá sai replication progress | Global checkpoint dựa trên mọi in-sync copies |
| So sánh checkpoint giữa hai shard khác nhau | Kết luận sai vì mỗi shard có lịch sử riêng | So sánh primary/replicas trong cùng replication group |
| Coi primary term là document version | Dùng sai metadata khi OCC | Kết hợp `if_seq_no` và `if_primary_term` |
| Coi global checkpoint là Lucene commit | Hiểu sai durability và history retention | Phân biệt checkpoint với translog và commit |
| Coi refresh là fsync | Search visibility bị nhầm với durability | Refresh mở reader; fsync đồng bộ translog xuống storage |
| Gọi flush để làm document searchable ngay | Tăng chi phí mà không giải quyết đúng vấn đề | Dùng refresh semantics |
| Coi HTTP 200 search là tất cả shard đều thành công | Chấp nhận partial results ngoài ý muốn | Kiểm tra `_shards.failed` và `timed_out` |
| Coi `wait_for_active_shards=all` là read-after-write | Nhầm precondition với refresh | Dùng refresh nếu cần search visibility |
| Tắt soft deletes để giảm dung lượng | Làm hỏng khả năng recovery/CCR phụ thuộc history | Giữ soft deletes mặc định |
| Tăng retention lease vô hạn | Tăng chi phí giữ lịch sử và merge | Chọn thời hạn theo recovery/follower downtime thực tế |
| Retry OCC với token cũ | Tiếp tục nhận 409 | Đọc lại và tạo thao tác mới dựa trên state mới |
| Chỉ nhìn cluster health color | Bỏ qua nguyên nhân allocation | Dùng CAT shards và allocation explain |
| Coi replica là backup | Mất cả primary và replica khi lỗi miền lưu trữ | Tạo và kiểm tra snapshot định kỳ |

## 18. Checklist kiểm tra tính đúng đắn

Khi thiết kế hoặc điều tra replication:

- [ ] Đã xác định đúng primary shard và các replica thuộc cùng replication group.
- [ ] Đã phân biệt `seq_no`, `primary_term`, `max_seq_no`, `local_checkpoint` và `global_checkpoint`.
- [ ] Đã so sánh checkpoint trong cùng một shard, không so sánh chéo shard.
- [ ] Đã kiểm tra in-sync set và trạng thái allocation.
- [ ] Đã xem `_shards` trong write response và search response.
- [ ] Đã kiểm tra `timed_out` và partial search failures.
- [ ] Đã phân biệt refresh, translog fsync, flush và Lucene commit.
- [ ] Đã hiểu tác động của `index.translog.durability`.
- [ ] Đã kiểm tra soft deletes và retention lease khi recovery cần operation history.
- [ ] Đã xem Recovery API nếu replica đang initializing hoặc recovering.
- [ ] Đã dùng OCC cho cập nhật đồng thời khi cần.
- [ ] Đã hiểu `wait_for_active_shards` là precondition trước write.
- [ ] Đã dùng snapshot cho backup và khôi phục thảm họa.
- [ ] Đã có cảnh báo cho unassigned shards, recovery duration và replica lag.

## 19. Bài tập tự kiểm tra

1. Vì sao Elasticsearch cần sequence number thay vì chỉ dùng document count để kiểm tra replica?
2. Sequence number có phạm vi toàn cluster hay từng shard?
3. Primary term thay đổi trong tình huống nào?
4. Local checkpoint khác `max_seq_no` thế nào?
5. Vì sao replica đã nhận sequence number 54 nhưng còn thiếu 53 thì local checkpoint vẫn dừng ở 52?
6. Global checkpoint được xác định dựa trên những shard copies nào?
7. Khi một replica bị loại khỏi in-sync set, global checkpoint có thể thay đổi thế nào?
8. Global checkpoint có đồng nghĩa với Lucene commit không?
9. Soft deletes và retention leases hỗ trợ operation-based recovery ra sao?
10. Khi nào Elasticsearch phải dùng file-based recovery?
11. Translog phục vụ mục đích gì và khác operation history như thế nào?
12. So sánh `index.translog.durability=request` và `async`.
13. Phân biệt refresh, flush, fsync và Lucene commit.
14. Vì sao Search API có thể chưa thấy document dù write đã được acknowledge?
15. `wait_for_active_shards=all` bảo đảm điều gì và không bảo đảm điều gì?
16. Vì sao search HTTP 200 vẫn có thể là partial result?
17. Làm thế nào OCC ngăn lost update?
18. Khi nhận HTTP 409 từ OCC, client nên xử lý ra sao?
19. Một replica có `max_seq_no` bằng primary nhưng local checkpoint thấp hơn. Bạn sẽ kiểm tra những API nào?
20. Thiết kế dashboard theo dõi checkpoint lag, shard recovery, translog và cluster health cho một index quan trọng.

## 20. Tổng kết

Elasticsearch duy trì tính đúng đắn giữa các shard copies bằng sequence number, primary term, in-sync set và checkpoint. Sequence number sắp thứ tự thao tác trong lịch sử của một shard; primary term nhận diện thế hệ primary. Local checkpoint đánh dấu mốc liên tục đã xử lý trên một shard copy, còn global checkpoint đánh dấu mốc đã được xử lý trên tất cả in-sync copies.

Operation history, soft deletes và retention leases cho phép replica bị chậm bắt kịp bằng cách replay thao tác khi lịch sử còn đủ. Nếu history không còn, Elasticsearch có thể phải sao chép file dữ liệu trong file-based recovery. Translog hỗ trợ phục hồi write cục bộ; durability `request` mặc định fsync translog trước acknowledgement. Refresh quyết định search visibility, flush tạo Lucene commit và translog generation mới, còn snapshot mới là cơ chế backup.

Khi vận hành, hãy đọc checkpoint cùng trạng thái shard, recovery và cluster health; kiểm tra partial results; dùng OCC để tránh lost update; và không đánh đồng active shard precondition, durability, refresh với nhau. Nắm rõ các ranh giới này giúp chẩn đoán replica lag, failover và recovery mà không làm sai lệch lịch sử dữ liệu.

### Tài liệu tham khảo

- [Elasticsearch – Reading and writing documents](https://www.elastic.co/docs/deploy-manage/distributed-architecture/reading-and-writing-documents)
- [Elasticsearch – Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elasticsearch – Translog settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/translog)
- [Elasticsearch – Flush API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-flush)
- [Elasticsearch – Shard allocation, relocation, and recovery](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery)
- [Elasticsearch – Index recovery API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-recovery)
- [Elasticsearch – CAT shards API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-shards)
- [Elasticsearch – History retention settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/history-retention)
- [Elasticsearch – General index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules)
- [Elasticsearch – Cross-cluster replication](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication)
# Độ trễ sao chép, chuyển vùng và quy trình khôi phục dịch vụ

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, bạn học cách dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Bài học thuộc chương **Sẵn sàng và liên cluster**, tập trung vào việc đo độ trễ sao chép dữ liệu giữa các cluster, chuyển ứng dụng sang cluster dự phòng khi có sự cố và đưa hệ thống trở lại trạng thái vận hành bình thường.

Cross-cluster replication (CCR) giúp duy trì một bản sao index ở cluster khác. Khi cluster chính gặp sự cố, cluster dự phòng có thể tiếp tục phục vụ truy vấn; sau khi chuyển follower thành index thông thường, ứng dụng cũng có thể ghi dữ liệu tại đó. Tuy nhiên, CCR sao chép bất đồng bộ. Vì vậy, thiết kế khôi phục phải xác định rõ lượng dữ liệu có thể mất, thời gian cho phép để khôi phục, cách ngăn hai cluster cùng nhận ghi và cách đồng bộ lại sau failover.

## 1. Mô hình leader và follower

CCR hoạt động ở cấp index nhưng thực hiện sao chép theo từng shard. Một index trên cluster nguồn là **leader index**; index tương ứng trên cluster đích là **follower index**. Mỗi shard follower đọc lịch sử thao tác từ shard leader tương ứng, sau đó ghi các thao tác đó vào shard của mình.

~~~mermaid
flowchart LR
    subgraph A["Cluster A - Site chính"]
      APP["Ứng dụng ghi dữ liệu"]
      L["Leader index<br/>orders"]
      APP --> L
    end
    subgraph B["Cluster B - Site dự phòng"]
      F["Follower index<br/>orders-dr"]
      READ["Ứng dụng truy vấn dự phòng"]
      F --> READ
    end
    L -->|"CCR: đọc operation history"| F
~~~

Trong mô hình một chiều:

- Ứng dụng ghi vào leader index.
- Follower index chỉ đọc khi đang theo dõi leader; mọi thao tác ghi trực tiếp vào follower bị từ chối.
- Các thao tác tạo, cập nhật và xóa document ở leader được sao chép sang follower.
- Mỗi shard follower theo dõi shard leader tương ứng. Vì vậy, số primary shard của follower phải phù hợp với leader.
- Follower có thể phục vụ truy vấn tìm kiếm ở cluster gần người dùng hơn hoặc làm bản sao dự phòng.

Khi tạo follower, Elasticsearch thực hiện remote recovery để dựng trạng thái shard ban đầu từ leader. Sau khi khởi tạo xong, follower tiếp tục kéo các thao tác mới. Remote recovery ban đầu có thể truyền lượng lớn dữ liệu qua mạng; cần tính băng thông và tài nguyên cho giai đoạn bootstrap.

### 1.1. CCR là sao chép bất đồng bộ

Leader có thể xác nhận một lần ghi cho ứng dụng trước khi follower nhận được thao tác đó. Follower liên tục đọc các operation mới từ leader, ghi vào buffer và gửi bulk write tới shard đích. Khi buffer ghi của follower đạt giới hạn, follower tạm ngừng đọc thêm cho đến khi buffer giảm xuống. Cơ chế này tạo backpressure nội bộ để follower không nhận dữ liệu nhanh hơn khả năng ghi của nó.

Điều đó có nghĩa follower thường gần với leader, nhưng không nhất thiết giống leader tại mọi thời điểm. Nếu leader nhận một đợt ghi lớn, follower có thể chậm lại trong một khoảng thời gian rồi bắt kịp khi tốc độ ghi giảm.

## 2. Hiểu độ trễ sao chép

Độ trễ sao chép (replication lag) là khoảng cách giữa tiến độ thao tác đã được xác nhận trên leader và tiến độ follower đã áp dụng. Lag có thể được nhìn theo số thao tác còn thiếu hoặc theo thời gian dữ liệu.

Hai khái niệm thường dùng:

- **Operation lag:** số sequence operation follower chưa áp dụng so với checkpoint tương ứng trên leader.
- **Time lag:** khoảng thời gian từ lúc dữ liệu được ghi ở nguồn đến lúc dữ liệu đó có thể đọc được ở follower.

Elasticsearch cung cấp checkpoint và thống kê tác vụ CCR để đo tiến độ theo shard. Việc chuyển operation lag thành time lag cần thêm thông tin về tốc độ ingest hoặc timestamp nghiệp vụ; không thể lấy số operation còn thiếu làm số giây chậm.

### 2.1. Global checkpoint và sequence number

Mỗi shard theo dõi sequence number của các thao tác. Global checkpoint biểu thị tiến độ mà các bản sao của shard đã xác nhận một cách an toàn. CCR stats cung cấp các trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| `leader_global_checkpoint` | Global checkpoint trên leader mà tác vụ follower đang biết |
| `follower_global_checkpoint` | Global checkpoint hiện tại của follower |
| `leader_max_seq_no` | Sequence number lớn nhất trên leader mà follower task biết |
| `follower_max_seq_no` | Sequence number lớn nhất hiện tại trên follower |
| `last_requested_seq_no` | Sequence number bắt đầu của batch thao tác gần nhất follower yêu cầu |
| `total_global_checkpoint_lag` | Tổng độ lệch checkpoint được tổng hợp ở cấp follower index |

Độ lệch checkpoint giữa leader và follower là một chỉ báo về số thao tác follower đang chậm. Cần so sánh checkpoint của cùng shard và cùng thời điểm quan sát. Không dùng `leader_max_seq_no` thay cho `leader_global_checkpoint` trong phép so sánh checkpoint.

Ví dụ minh họa một shard:

~~~text
leader_global_checkpoint   = 120000
follower_global_checkpoint = 119700
checkpoint gap             = 300 operations
~~~

Trong ví dụ này, follower đang chậm khoảng 300 thao tác đã được xác nhận ở checkpoint. Con số này không có nghĩa follower chậm 300 giây. Nếu hệ thống ghi 30 operation/giây, 300 operation tương đương khoảng 10 giây theo tốc độ trung bình đó; nếu tốc độ ghi thay đổi, phép quy đổi cũng thay đổi.

### 2.2. Đo lag theo từng shard

Lag ở cấp index có thể che khuất một shard bị chậm. Một follower có nhiều shard; phần lớn shard có thể theo kịp trong khi một shard gặp lỗi mạng, write queue hoặc dữ liệu nóng. Hãy xem số liệu từng shard để tìm điểm nghẽn.

Các trường bổ sung hữu ích:

- `operations_read`, `bytes_read`: số thao tác và byte follower đã đọc từ leader.
- `operations_written`, `bytes_written`: số thao tác và byte follower đã ghi.
- `failed_read_requests`, `failed_write_requests`: số request đọc/ghi thất bại.
- `read_exceptions`: ngoại lệ phát sinh trong quá trình đọc từ leader.
- `fatal_exception`: lỗi nghiêm trọng khiến tác vụ theo dõi không thể tiếp tục tự động.
- `outstanding_read_requests`, `outstanding_write_requests`: số request đang chờ xử lý.
- `write_buffer_operation_count`, `write_buffer_size_in_bytes`: lượng dữ liệu đang chờ trong buffer ghi.
- `time_since_last_read_millis`: thời gian từ lần đọc gần nhất.

`time_since_last_read_millis` thấp không tự động chứng minh follower đang bắt kịp. Khi không có dữ liệu mới, follower vẫn có thể gửi các lần đọc dài hạn và không nhận thêm operation. Hãy kết hợp checkpoint gap, hoạt động ghi ở leader, lỗi đọc/ghi và trạng thái tác vụ.

## 3. RPO, RTO và mục tiêu khôi phục

Trước khi cấu hình CCR cho disaster recovery, cần định nghĩa hai mục tiêu:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất khi chuyển sang cluster dự phòng. RPO thường được diễn đạt bằng thời gian, ví dụ chấp nhận mất tối đa 30 giây dữ liệu.
- **RTO (Recovery Time Objective):** thời gian tối đa từ lúc dịch vụ gặp sự cố đến lúc ứng dụng hoạt động trở lại ở cluster dự phòng.

Ví dụ một hệ thống đặt RPO 30 giây và RTO 10 phút. Điều này có nghĩa tổ chức chấp nhận khôi phục tới điểm dữ liệu gần nhất trong phạm vi tối đa 30 giây trước sự cố và muốn dịch vụ hoạt động lại trong 10 phút. Đây là mục tiêu vận hành cần kiểm chứng bằng diễn tập; CCR không tự bảo đảm các con số này.

### 3.1. Liên hệ CCR lag với RPO

CCR là sao chép bất đồng bộ. Nếu leader hỏng ngay sau khi xác nhận một đợt ghi, một phần thao tác có thể chưa tới follower. Do đó:

- Khi lag gần bằng 0 và follower đã áp dụng tới checkpoint mong muốn, rủi ro mất dữ liệu do sao chép thấp hơn.
- Khi lag tăng, khoảng dữ liệu có nguy cơ mất nếu phải promote follower cũng tăng.
- Nếu cluster chính hoàn toàn không truy cập được, số liệu cuối cùng trên dashboard trước sự cố có thể là căn cứ duy nhất để ước lượng điểm khôi phục.
- Nếu ứng dụng có Kafka, message broker, transactional outbox hoặc log nghiệp vụ, có thể đối chiếu offset/event ID để xác định và phát lại dữ liệu còn thiếu sau failover.

Không thể cam kết RPO bằng 0 chỉ dựa vào CCR. Nếu yêu cầu không mất bất kỳ ghi nào đã được ứng dụng xác nhận, cần thiết kế thêm cơ chế lưu bền vững ở nguồn hoặc giao thức đồng bộ phù hợp với yêu cầu nghiệp vụ.

### 3.2. Liên hệ failover với RTO

Thời gian khôi phục thường gồm nhiều phần:

\[
RTO = T_{\text{detect}} + T_{\text{decide}} + T_{\text{promote}} + T_{\text{route}} + T_{\text{validate}}
\]

Trong đó:

- `T_detect`: thời gian phát hiện sự cố và xác nhận phạm vi ảnh hưởng.
- `T_decide`: thời gian quyết định có chuyển vùng hay chờ cluster chính hồi phục.
- `T_promote`: thời gian chuyển follower thành index có thể ghi.
- `T_route`: thời gian chuyển endpoint, producer và traffic tìm kiếm sang cluster dự phòng.
- `T_validate`: thời gian kiểm tra ứng dụng, dữ liệu và các luồng nghiệp vụ.

Tự động hóa có thể giảm thời gian phát hiện và định tuyến, nhưng thao tác promote vẫn phải bảo đảm cluster cũ đã được fencing. Một failover nhanh nhưng để hai cluster cùng nhận ghi có thể tạo ra dữ liệu phân nhánh và khó hợp nhất.

## 4. Theo dõi CCR trong vận hành

### 4.1. Xem thống kê toàn cluster

API sau trả thống kê CCR của cluster, bao gồm trạng thái auto-follow và follower index:

~~~http
GET /_ccr/stats
~~~

Ví dụ một phần phản hồi:

~~~json
{
  "follow_stats": {
    "indices": [
      {
        "index": "orders-dr",
        "total_global_checkpoint_lag": 300,
        "shards": [
          {
            "remote_cluster": "primary",
            "leader_index": "orders",
            "follower_index": "orders-dr",
            "shard_id": 0,
            "leader_global_checkpoint": 120000,
            "follower_global_checkpoint": 119700,
            "operations_read": 50000,
            "operations_written": 49700,
            "failed_read_requests": 0,
            "failed_write_requests": 0,
            "read_exceptions": []
          }
        ]
      }
    ]
  }
}
~~~

Số liệu JSON trên là ví dụ minh họa, không phải kết quả đo từ một cluster thật. Phản hồi thực tế có thể chứa thêm trường và nhiều shard hơn.

### 4.2. Xem thống kê một follower index

~~~http
GET /orders-dr/_ccr/stats
GET /orders-dr/_ccr/info
~~~

Stats cho biết tiến độ theo shard và các lỗi replication. Info cho biết thông tin follower và cấu hình theo dõi, chẳng hạn remote cluster và leader index.

### 4.3. Kết hợp với monitoring khác

Một dashboard CCR nên có các nhóm số liệu:

| Nhóm | Chỉ số | Câu hỏi cần trả lời |
|---|---|---|
| Tiến độ | Checkpoint gap theo từng shard | Follower đang thiếu bao nhiêu operation? |
| Độ trễ | Operation lag và ước lượng time lag | Có vượt ngưỡng RPO không? |
| Lỗi | Read exceptions, fatal exception, failed requests | Tác vụ có đang chạy hay đã pause? |
| Buffer | Write buffer size và operation count | Follower có đang ghi chậm hơn tốc độ đọc? |
| Leader | CPU, disk I/O, indexing rate, retention lease | Leader có giữ đủ lịch sử để follower bắt kịp? |
| Mạng | Latency, throughput, packet loss, connection reset | Đường liên cluster có ổn định? |
| Follower | CPU, disk, write queue, recovery | Cluster đích có đủ năng lực xử lý? |
| Auto-follow | Số index tạo thành công/thất bại và lỗi gần đây | Index mới có được theo dõi tự động? |

Trong Stack Monitoring, mục CCR hiển thị follower index, index leader, cảnh báo đọc và sync lag theo operation. Dù dùng dashboard hay API, nên lưu lịch sử metric để biết lag tăng trong bao lâu và tốc độ bắt kịp sau khi tải giảm.

### 4.4. Đặt cảnh báo theo ngưỡng

Không nên chỉ cảnh báo khi follower đã dừng hẳn. Có thể thiết lập nhiều mức:

- **Warning:** checkpoint gap tăng liên tục trong nhiều chu kỳ hoặc time lag vượt mục tiêu cảnh báo.
- **Critical:** time lag vượt RPO hoặc operation lag vượt ngưỡng đã quy đổi theo tốc độ ingest; đồng thời theo dõi read exception lặp lại và failed write request tăng.
- **Incident:** xuất hiện fatal exception, follower chuyển sang paused hoặc không còn khả năng bắt kịp trước khi lịch sử leader bị dọn.

Ngưỡng cụ thể phải dựa trên tốc độ ingest, RPO, kích thước index và khả năng của cluster. Với index ít dữ liệu, operation lag nhỏ cũng có thể đáng chú ý; với luồng ingest lớn, cần nhìn thêm thời gian và tỷ lệ lag trên tốc độ ghi.

## 5. Những nguyên nhân làm follower chậm

### 5.1. Mạng liên cluster

Độ trễ mạng cao làm mỗi lượt đọc từ leader mất nhiều thời gian hơn. Mất kết nối hoặc firewall đóng connection có thể tạo lỗi đọc. CCR duy trì các request đọc dài hạn để giữ kết nối hoạt động, nhưng mạng chập chờn vẫn có thể khiến follower retry hoặc pause.

Kiểm tra:

- RTT và packet loss giữa hai cluster.
- Băng thông thực tế so với tốc độ ingest.
- Firewall, NAT, proxy và timeout của load balancer.
- DNS và remote cluster connection health.
- Số connection đang mở và lỗi TLS/authentication.

### 5.2. Follower thiếu tài nguyên

Follower nhận operation nhưng không ghi kịp khi CPU, disk I/O, heap hoặc write queue đã bão hòa. Buffer ghi tăng là tín hiệu cần kiểm tra năng lực cluster đích.

Có thể cần tăng năng lực node, disk throughput hoặc phân bố shard hợp lý. Không nên chỉ tăng số request đọc của CCR khi follower chưa có khả năng ghi dữ liệu đã nhận.

### 5.3. Leader nhận ingest đột biến

Khi tốc độ ghi tăng nhanh, follower có thể tích lũy lag. Hãy so sánh ingest rate, `operations_read`, `operations_written` và checkpoint gap theo thời gian. Nếu tốc độ ghi mới cao hơn năng lực bền vững của follower, lag sẽ tiếp tục tăng dù tác vụ không báo lỗi.

### 5.4. Retention lease và soft deletes

CCR dựa trên lịch sử thao tác của shard leader. Elasticsearch dùng soft deletes và retention lease để giữ các thao tác mà follower chưa đọc. Cấu hình `index.soft_deletes.retention_lease.period` xác định thời gian lease có thể tồn tại trước khi hết hạn; giá trị mặc định được tài liệu hóa hiện nay thường là 12 giờ, nhưng cần kiểm tra phiên bản và cấu hình thực tế.

Nếu follower offline quá lâu, lease hết hạn và lịch sử cần thiết đã bị merge/prune khỏi leader, follower có thể không tiếp tục từ vị trí cũ. Khi lịch sử không còn đầy đủ, cần tạo lại follower để remote recovery sao chép trạng thái shard hiện tại từ leader. Không xem retention lease như một bản backup hoặc cam kết giữ mọi operation vô thời hạn.

### 5.5. Lỗi không thể retry tự động

Một số lỗi mạng tạm thời được CCR retry. Lỗi khác có thể làm following task pause và yêu cầu người vận hành xử lý rồi resume. Kiểm tra `fatal_exception`, `read_exceptions` và log thay vì chỉ nhìn trạng thái index.

## 6. Xây dựng cluster dự phòng

### 6.1. Chuẩn bị trước khi tạo follower

Một thiết kế DR cần xác định:

1. Cluster leader và follower nằm ở các vùng lỗi độc lập.
2. Remote cluster connection và quyền truy cập CCR đã được cấu hình.
3. Phiên bản Elasticsearch của hai cluster tương thích theo ma trận phiên bản đang áp dụng.
4. Follower cluster có đủ dung lượng disk, CPU, memory và shard capacity.
5. Mapping, shard count và dữ liệu ban đầu được kiểm tra trước khi đưa vào vận hành.
6. Các cấu hình ngoài phạm vi CCR được triển khai riêng ở cluster dự phòng.
7. Ứng dụng có cách đổi endpoint đọc và ghi trong tình huống khẩn cấp.

Trong mô hình CCR một chiều, cluster local chứa follower phải chạy phiên bản tương thích với cluster remote chứa leader. Quy tắc tương thích có thể thay đổi giữa các major version; kiểm tra bảng tương thích hiện hành trước khi nâng cấp hoặc tạo follower.

Khả năng sử dụng CCR còn phụ thuộc loại deployment và subscription. Tài liệu Elastic hiện đánh dấu CCR không khả dụng trên Elasticsearch Serverless; hãy xác nhận mô hình triển khai trước khi xây dựng runbook dựa trên CCR.

### 6.2. Tạo follower index thủ công

Giả sử cluster dự phòng đã cấu hình remote cluster tên `primary`, còn leader index tên `orders`:

~~~http
PUT /orders-dr/_ccr/follow
{
  "remote_cluster": "primary",
  "leader_index": "orders"
}
~~~

Sau khi tạo, kiểm tra thông tin và trạng thái:

~~~http
GET /orders-dr/_ccr/info
GET /orders-dr/_ccr/stats
GET /_cluster/health
~~~

Follower chưa sẵn sàng phục vụ đầy đủ cho tới khi remote recovery khởi tạo xong. Hãy theo dõi recovery, trạng thái shard và lag trước khi xem cluster dự phòng là sẵn sàng.

### 6.3. Tự động theo dõi index mới

Với index time-series được rollover định kỳ, auto-follow pattern tạo follower mới khi index trên remote cluster khớp pattern.

Ví dụ:

~~~http
PUT /_ccr/auto_follow/logs-pattern
{
  "remote_cluster": "primary",
  "leader_index_patterns": [
    "logs-app-*"
  ],
  "follow_index_pattern": "{{leader_index}}-dr"
}
~~~

Auto-follow pattern chỉ áp dụng cho index được tạo sau khi pattern được cấu hình; index cũ đang tồn tại không tự động được theo dõi chỉ vì tên khớp. Pattern chỉ khớp các index mở và có primary shard đã khởi động. Các index bị block đọc/ghi hoặc không đủ điều kiện CCR có thể không được auto-follow.

Kiểm tra trạng thái auto-follow:

~~~http
GET /_ccr/auto_follow
GET /_ccr/stats
~~~

Nếu một index cũ cần được sao chép, tạo follower thủ công hoặc thực hiện một quy trình backfill phù hợp.

## 7. Quy trình failover một chiều

Giả sử:

- Cluster A là cluster chính, chứa leader index `orders`.
- Cluster B là cluster dự phòng, chứa follower index `orders-dr`.
- Ứng dụng đang đọc và ghi tại cluster A.

Khi A gặp sự cố, B cần được promote thành cluster có thể ghi. Trong CCR một chiều, không có thao tác chuyển vai trò tức thời làm follower trở thành leader trong khi vẫn tiếp tục follow. Cần dừng following task, đóng index, unfollow rồi mở index lại.

### 7.1. Xác nhận sự cố và fencing cluster cũ

Trước khi promote:

1. Xác nhận cluster A thực sự không thể tiếp tục phục vụ hoặc đã được cô lập theo quy trình sự cố.
2. Dừng hoặc chặn producer gửi dữ liệu tới A.
3. Nếu A vẫn truy cập được, áp dụng cơ chế write fencing để không còn request mới ghi vào leader cũ.
4. Cô lập endpoint cũ khỏi load balancer, DNS/service discovery hoặc lớp routing ứng dụng.
5. Ghi nhận checkpoint/lag cuối cùng đã quan sát được và ước lượng dữ liệu có thể chưa sao chép.

Fencing rất quan trọng khi nguyên nhân là network partition. Nếu một phần ứng dụng vẫn kết nối được A trong khi phần khác chuyển sang B, hai nơi có thể cùng nhận ghi và tạo hai lịch sử dữ liệu khác nhau. Không promote B chỉ dựa trên việc một health check từ một máy không kết nối được A.

### 7.2. Promote follower index

Trên cluster B, thực hiện theo thứ tự:

~~~http
POST /orders-dr/_ccr/pause_follow
POST /orders-dr/_close
POST /orders-dr/_ccr/unfollow
POST /orders-dr/_open
~~~

Ý nghĩa từng bước:

1. `pause_follow` dừng việc follower lấy operation mới từ leader.
2. `_close` đóng follower index để chuẩn bị chuyển đổi.
3. `_ccr/unfollow` xóa metadata và setting của CCR, chuyển follower thành index thông thường.
4. `_open` mở index để nhận truy vấn và ghi dữ liệu.

Thao tác unfollow là không thể đảo ngược đối với index đó. Sau khi chuyển thành index thông thường, không thể dùng chính index hiện tại để tiếp tục follow leader cũ. Hãy xác nhận index đúng, checkpoint cuối cùng và kế hoạch dữ liệu trước khi chạy.

### 7.3. Chuyển traffic ứng dụng

Sau khi index được mở:

- Chuyển endpoint đọc/search sang cluster B.
- Chuyển producer, Logstash, Beats, Elastic Agent hoặc ứng dụng ghi sang B.
- Cập nhật alias hoặc write index nếu workload sử dụng alias. Alias write index trên follower không được giữ như một write index trong quá trình replication, vì follower không nhận ghi.
- Với data stream, sử dụng quy trình promote data stream tương ứng thay vì giả định thao tác unfollow index thông thường đã xử lý toàn bộ metadata của data stream.
- Kiểm tra quyền, template, ingest pipeline và cấu hình ứng dụng trên B.

Thử một thao tác ghi và một truy vấn đọc có kiểm soát. Kiểm tra document vừa ghi xuất hiện ở index đúng, các luồng ingest tiếp tục và không còn traffic ghi tới A.

~~~mermaid
flowchart TD
    A["Phát hiện cluster A gặp sự cố"] --> B["Xác nhận phạm vi và RPO"]
    B --> C["Fence cluster A và dừng producer"]
    C --> D["Pause follower trên B"]
    D --> E["Close follower index"]
    E --> F["Unfollow index"]
    F --> G["Open index trên B"]
    G --> H["Chuyển read/write traffic sang B"]
    H --> I["Kiểm tra dữ liệu và dịch vụ"]
~~~

## 8. Quy trình failback

Failback là đưa hệ thống trở lại site ban đầu sau khi cluster A được phục hồi. Trong thời gian A ngừng hoạt động, B đã trở thành nơi nhận ghi mới. Vì vậy, B phải tiếp tục là nguồn dữ liệu có thẩm quyền trong suốt giai đoạn đồng bộ ngược.

### 8.1. Phục hồi cluster A

Khi A hoạt động trở lại:

1. Giữ A ở trạng thái không nhận ghi từ ứng dụng.
2. Xác minh cluster B đang chứa dữ liệu mới nhất và ứng dụng vẫn ghi vào B.
3. Kiểm tra tình trạng index cũ trên A và sao lưu nếu cần giữ lại để điều tra hoặc đối soát.
4. Chuẩn bị remote cluster connection từ A tới B.
5. Xác định index trên B sẽ đóng vai trò leader trong giai đoạn failback.

Không cho A tự nhận ghi chỉ vì node đã khởi động thành công. Dữ liệu cũ trên A không tự động nhận các thao tác phát sinh trên B.

### 8.2. Tạo follower mới trên A

CCR không hỗ trợ chuyển một regular index hiện có thành follower index. Vì vậy, index cũ trên A phải được xử lý trước khi tạo follower mới. Chỉ xóa dữ liệu cũ sau khi đã xác minh B có bản dữ liệu mới nhất và đã quyết định cách lưu giữ bản cũ.

Ví dụ, sau khi thiết lập remote cluster tên `recovery` trên A, tạo follower:

~~~http
DELETE /orders

PUT /orders/_ccr/follow
{
  "remote_cluster": "recovery",
  "leader_index": "orders-dr"
}
~~~

Lệnh DELETE ở đây minh họa điều kiện cần để tạo lại index follower với cùng tên. Đây là thao tác phá hủy dữ liệu index cũ trên A. Trong vận hành thật, hãy snapshot hoặc đổi tên/lưu trữ dữ liệu cũ trước khi xóa và chỉ thực hiện sau khi B đã được xác nhận là nguồn dữ liệu có thẩm quyền.

Theo dõi remote recovery và checkpoint lag cho đến khi A đã đồng bộ đủ. Nếu follower không thể lấy lại lịch sử do retention lease hết hạn hoặc soft delete history đã bị dọn, cần thực hiện quy trình recreate follower từ leader B.

### 8.3. Chuyển lại traffic về A

Khi A đã theo kịp B, có thể lập kế hoạch chuyển lại:

1. Thông báo maintenance window hoặc chế độ chuyển đổi cho ứng dụng.
2. Tạm dừng ingest mới vào B hoặc đưa producer vào hàng đợi bền vững.
3. Chờ follower trên A đạt checkpoint mục tiêu và xác nhận lag trong ngưỡng cho phép.
4. Pause follower trên A, close index, unfollow và open index để A trở thành regular index.
5. Kiểm tra alias/write index, data stream, template và quyền truy cập.
6. Chuyển read/write routing về A.
7. Gửi lại dữ liệu đang chờ từ producer và xác minh ứng dụng hoạt động.
8. Nếu muốn khôi phục mô hình DR một chiều ban đầu, tạo lại follower trên B theo leader mới ở A.

Không thực hiện cutback chỉ dựa vào trạng thái cluster health. Cần kiểm tra checkpoint, số liệu ingest và một số bản ghi nghiệp vụ gần nhất.

## 9. Giữ mô hình DR sau failback

Sau khi A trở thành leader mới, B cần được chuẩn bị lại thành follower nếu kiến trúc mục tiêu là A → B. Index B trước đó đã được unfollow và nhận ghi trong thời gian failover; nó không thể trở lại follower bằng cách gọi resume.

Quy trình tái lập:

1. Giữ B không nhận ghi từ ứng dụng.
2. Lưu trữ hoặc xóa index regular cũ trên B sau khi xác nhận A là nguồn dữ liệu chính.
3. Cấu hình remote cluster từ B tới A.
4. Tạo follower index mới trên B, trỏ về leader index trên A.
5. Chờ remote recovery hoàn tất và theo dõi checkpoint lag.
6. Kiểm tra lại auto-follow pattern, monitoring, quyền truy cập và cảnh báo.

Nếu B có dữ liệu chỉ được ghi trong thời gian failover mà chưa kịp chuyển về A, phải đối soát hoặc phát lại dữ liệu đó trước khi xóa index B. Không bỏ qua dữ liệu phát sinh trong giai đoạn hai site đổi vai trò.

## 10. Mô hình hai chiều và các lựa chọn kiến trúc

CCR cũng có thể được cấu hình theo mô hình hai chiều, trong đó mỗi cluster có cả leader index và follower index. Cách này có thể hỗ trợ một số workload index-only hoặc data stream được thiết kế riêng cho chuyển vùng tự động.

Tuy nhiên, hai chiều không biến một index thành cơ sở dữ liệu multi-master cho mọi kiểu cập nhật. Cần thiết kế tên index, pattern loại trừ và hướng replication để tránh sao chép vòng lặp. Tài liệu Elastic mô tả mô hình hai chiều phù hợp nhất với workload mà document được index theo kiểu bất biến; cập nhật và xóa cần tuân thủ các giới hạn của mô hình và thực hiện trên leader tương ứng.

| Mô hình | Hành vi | Phù hợp khi |
|---|---|---|
| Một chiều | A ghi, B đọc; failover cần promote và đổi routing | Ứng dụng có thể thực hiện quy trình failover có kiểm soát |
| Một chiều, nhiều follower | Một leader sao chép tới nhiều site chỉ đọc | Cần nhiều bản DR hoặc phục vụ truy vấn gần người dùng |
| Chained replication | B nhận từ A rồi C nhận từ B | Cần phân phối dữ liệu qua nhiều vùng và đã đánh giá độ trễ tích lũy |
| Hai chiều với pattern tách biệt | Mỗi cluster có leader/follower cho các tập dữ liệu được thiết kế | Workload index-only hoặc data stream có quy tắc chống vòng lặp rõ ràng |

Đối với yêu cầu DR đơn giản, mô hình một chiều thường dễ hiểu và dễ kiểm soát hơn. Mô hình hai chiều có thể giảm thao tác chuyển vùng cho một số workload, nhưng cần thiết kế và diễn tập riêng.

## 11. Những dữ liệu CCR không tự sao chép

CCR tập trung vào index do người dùng tạo. Nhiều cấu hình ở cấp cluster không được tự động sao chép:

- System indices và trạng thái bảo mật như user, role, role mapping, API key.
- Index templates và component templates.
- ILM policy và SLM policy.
- Machine learning jobs.
- Cluster settings.
- Snapshot repository settings.
- Searchable snapshots như một bản sao dữ liệu hoàn chỉnh.

Các thành phần này cần được quản lý bằng cấu hình triển khai, automation hoặc snapshot/restore theo thiết kế riêng. Cấu hình bảo mật phải được thiết lập độc lập trên từng cluster. Nếu cluster dự phòng thiếu user, role, API key hoặc quyền truy cập, index có thể đã được sao chép nhưng ứng dụng vẫn không hoạt động.

CCR sao chép thao tác xóa document nhưng không truyền thao tác xóa index. Xóa leader index không tự động xóa follower index tương ứng. Vì vậy, retention và lifecycle của hai cluster cần được quản lý độc lập; không giả định xóa index ở site chính sẽ giải phóng dung lượng ở site DR.

Snapshot vẫn cần thiết. CCR giúp giảm thời gian đưa bản sao dữ liệu sang cluster khác, còn snapshot cung cấp điểm khôi phục lịch sử và bảo vệ trước lỗi logic hoặc thao tác xóa ngoài ý muốn được sao chép. Hai cơ chế bổ sung cho nhau.

## 12. Xử lý follower bị pause hoặc không thể bắt kịp

### 12.1. Follower pause do lỗi

Nếu following task bị pause vì lỗi không thể retry tự động:

1. Xem `GET /{index}/_ccr/stats` và `GET /{index}/_ccr/info`.
2. Đọc `fatal_exception`, `read_exceptions` và log của follower.
3. Kiểm tra remote cluster connection, quyền CCR, mapping/settings, network và tài nguyên.
4. Sửa nguyên nhân trước khi resume.
5. Gọi resume follower và theo dõi lag cho tới khi ổn định.

~~~http
POST /orders-dr/_ccr/resume_follow
~~~

Resume chỉ khởi động lại following task. Nó không tự sửa dữ liệu hoặc khắc phục một lỗi mapping/quyền truy cập còn tồn tại.

### 12.2. Follower đã mất operation history

Nếu follower chậm quá lâu và leader không còn giữ đủ soft-delete history, CCR không thể tiếp tục từ sequence number cũ. Khi đó cần recreate follower để remote recovery lấy trạng thái shard hiện tại từ leader.

Quy trình tổng quát:

1. Xác nhận leader index vẫn đầy đủ và là nguồn dữ liệu chính xác.
2. Đánh giá follower cũ có cần giữ lại để điều tra hay đối soát.
3. Pause và unfollow follower theo API.
4. Đóng và xóa follower cũ khi đã xác nhận việc xóa là chấp nhận được.
5. Tạo follower mới trỏ tới leader hiện tại.
6. Theo dõi remote recovery và xác nhận dữ liệu sau khi khởi tạo.

Recreate follower là thao tác phá hủy dữ liệu index hiện có trên cluster follower. Không chạy quy trình này trên index duy nhất còn giữ các document chưa được đối soát.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Checkpoint lag tăng liên tục | Ingest nhanh hơn tốc độ follower xử lý | So sánh operations read/written, buffer, CPU, disk và network; tăng năng lực follower hoặc điều tiết ingest |
| Follower không nhận index mới | Auto-follow pattern tạo sau index hoặc pattern không khớp | Kiểm tra pattern và trạng thái auto-follow; tạo follower thủ công cho index đã tồn tại |
| Read exception lặp lại | Remote cluster, mạng, quyền hoặc TLS có vấn đề | Kiểm tra remote connection, credentials, firewall và log hai cluster |
| Fatal exception, follower paused | Lỗi không thể retry tự động | Đọc exception, sửa nguyên nhân rồi resume hoặc recreate nếu mất history |
| Follower không nhận ghi | Follower vẫn đang follow leader | Chỉ ghi sau khi pause, close, unfollow và open thành công |
| Unfollow API thất bại | Follower chưa pause hoặc chưa close | Xác nhận thứ tự pause → close → unfollow |
| Failback không tạo được follower | Index cũ trên cluster phục hồi vẫn là regular index | Sao lưu/đối soát dữ liệu cũ, xử lý index cũ rồi tạo follower mới |
| Follower thiếu user/role hoặc template | Metadata cluster không nằm trong phạm vi CCR | Triển khai cấu hình cluster riêng hoặc restore từ snapshot phù hợp |
| Follower không thể bắt kịp sau outage dài | Retention lease hết hạn và operation history đã bị dọn | Recreate follower từ leader sau khi xác nhận nguồn dữ liệu |
| Hai cluster có dữ liệu khác nhau sau failover | Cả hai cùng nhận ghi hoặc có operation chưa replicate | Fence cluster cũ, xác định nguồn dữ liệu có thẩm quyền và đối soát từ event log |

## 14. Runbook failover mẫu

Runbook nên được lưu cùng quy trình trực vận hành và kiểm thử định kỳ. Ví dụ dưới đây dùng cluster A làm primary và cluster B làm DR.

### Trước sự cố

- [ ] Xác nhận CCR đang chạy cho mọi index cần khôi phục.
- [ ] Theo dõi checkpoint lag và đặt cảnh báo theo RPO.
- [ ] Kiểm tra auto-follow pattern cho index/data stream mới.
- [ ] Triển khai template, pipeline, ILM, user, role và API key riêng trên B.
- [ ] Kiểm tra dung lượng và khả năng xử lý tải của B.
- [ ] Chuẩn bị cơ chế fencing và chuyển endpoint ứng dụng.
- [ ] Lưu snapshot và kiểm tra khả năng restore.
- [ ] Diễn tập failover và failback theo lịch.

### Khi sự cố xảy ra

1. Ghi nhận thời điểm, phạm vi và trạng thái hai cluster.
2. Xác định cluster A có còn nhận ghi ở bất kỳ đường mạng nào không.
3. Fence A và dừng producer hướng tới A.
4. Ghi lại lag cuối cùng, RPO ước lượng và dữ liệu cần đối soát.
5. Promote follower trên B theo thứ tự pause, close, unfollow, open.
6. Chuyển search và ingest traffic sang B.
7. Xác minh quyền, alias/write index, pipeline, template và data stream.
8. Chạy kiểm tra nghiệp vụ, mở lại producer và theo dõi lỗi.
9. Ghi nhận thời gian khôi phục thực tế để so sánh với RTO.

### Sau khi dịch vụ ổn định

- [ ] B tiếp tục là nguồn dữ liệu có thẩm quyền.
- [ ] A được giữ ở chế độ không nhận ghi khi đang phục hồi.
- [ ] Lập kế hoạch đồng bộ dữ liệu từ B về A.
- [ ] Đối soát event/offset nếu RPO thực tế lớn hơn 0.
- [ ] Tạo follower mới trên A từ B khi sẵn sàng.
- [ ] Chỉ chuyển lại traffic sau khi follower đạt checkpoint mục tiêu.
- [ ] Tái lập mô hình DR và kiểm tra cảnh báo.
- [ ] Viết post-incident review và cập nhật runbook.

## 15. Bài thực hành: mô phỏng lag và failover

### Mục tiêu

Thiết lập một leader index và follower index, quan sát checkpoint lag, mô phỏng gián đoạn replication, sau đó promote follower và kiểm tra khả năng ghi.

### Chuẩn bị

- Hai cluster Elasticsearch có remote cluster connection.
- Một index leader tên `orders`.
- Một index follower tên `orders-dr`.
- Tài khoản có quyền CCR và quyền quản lý index.
- Một nguồn ingest thử nghiệm có thể phát lại dữ liệu.

### Các bước thực hiện

1. Tạo leader index và ghi một tập document thử nghiệm có ID ổn định.
2. Tạo follower index trên cluster B bằng CCR API.
3. Chờ remote recovery hoàn tất và kiểm tra số document, shard health.
4. Ghi thêm document vào leader và gọi stats định kỳ.
5. Ghi lại `leader_global_checkpoint`, `follower_global_checkpoint`, operations read/written và read exceptions.
6. Tạm dừng follower bằng pause-follow API trong lab.
7. Tiếp tục ghi thêm document vào leader để tạo checkpoint gap.
8. Resume follower và quan sát lag giảm dần khi follower bắt kịp.
9. Trong một lượt thử riêng, pause, close, unfollow và open follower.
10. Thử ghi một document vào index đã promote và xác minh thao tác thành công.
11. Chuyển hướng client thử nghiệm sang cluster B.
12. Ghi nhận thời gian thực hiện các bước để ước lượng RTO của runbook.

### Ví dụ kiểm tra

~~~http
GET /orders-dr/_ccr/stats

POST /orders-dr/_ccr/pause_follow

GET /orders-dr/_ccr/stats

POST /orders-dr/_ccr/resume_follow

GET /orders-dr/_ccr/stats
~~~

Khi hoàn thành bài lab, follower phải bắt kịp leader trước khi chuyển sang bước promotion. Sau khi unfollow và open, index phải nhận được ghi mới. Không thể resume CCR trên index đã unfollow; muốn đồng bộ lại phải tạo follower index mới theo leader đang có thẩm quyền.

## 16. Checklist đánh giá mức sẵn sàng

- [ ] RPO và RTO được định nghĩa, có chủ sở hữu và được diễn tập.
- [ ] CCR hoạt động cho mọi index cần bảo vệ.
- [ ] Lag được giám sát theo shard và có cảnh báo.
- [ ] Retention lease và khả năng recreate follower được hiểu rõ.
- [ ] Cluster dự phòng có đủ năng lực đọc và ghi sau failover.
- [ ] Metadata ngoài phạm vi CCR được triển khai riêng.
- [ ] Có cơ chế fencing cluster cũ.
- [ ] Runbook promote follower đã được thử nghiệm.
- [ ] Ứng dụng có thể chuyển endpoint đọc và ghi.
- [ ] Alias, data stream và write index được xử lý trong kế hoạch.
- [ ] Có quy trình failback và đối soát dữ liệu.
- [ ] Snapshot được duy trì độc lập với CCR.

## 17. Tài liệu tham khảo

- [Cross-cluster replication](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication) — cơ chế CCR, giới hạn, follower và kiến trúc multi-cluster.
- [Inspect replication statistics](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication/inspect-replication-statistics) — theo dõi checkpoint, operation lag và lỗi replication.
- [Manage cross-cluster replication](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication/manage-cross-cluster-replication) — pause, resume, recreate và terminate follower.
- [Uni-directional disaster recovery](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication/uni-directional-disaster-recovery) — quy trình failover và failback một chiều.
- [Failover when clusterA is down](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication/_failover_when_clustera_is_down) — thứ tự promote follower và chuyển traffic.
- [Failback when clusterA comes back](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication/_failback_when_clustera_comes_back) — tạo follower mới từ cluster đã trở thành leader.
- [Get follower stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ccr-follow-stats) — thống kê theo shard của follower.
- [Get CCR stats API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-ccr-stats) — thống kê tổng thể và global checkpoint lag.
- [Cross-cluster replication settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cross-cluster-replication-settings) — giới hạn băng thông và remote recovery.

Tên API, quyền và khả năng triển khai có thể thay đổi theo phiên bản Elasticsearch hoặc mô hình deployment. Luôn đối chiếu tài liệu đúng phiên bản trước khi thực hiện failover trên production.

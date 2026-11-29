# So sánh Pub/Sub, Streams và hàng đợi tác vụ trong Redis

## 1. Một thông điệp, ba cách thiết kế hệ thống khác nhau

Redis là cơ sở dữ liệu khóa–giá trị có String, Hash, Set, Sorted Set, Streams, TTL, cơ chế replication, clustering và nhiều Java client. Ngoài việc lưu và đọc dữ liệu, Redis còn có thể truyền **thông báo trực tiếp**, giữ **nhật ký sự kiện** hoặc cung cấp nguyên liệu để triển khai **hàng đợi tác vụ**. Ba nhu cầu này nhìn giống nhau vì cùng có producer và consumer, nhưng **hợp đồng giao nhận không giống nhau**.

Xét hệ thống bán khóa học trực tuyến:

1. Giảng viên bấm “Bắt đầu phát trực tiếp”, các trình duyệt đang mở cần thấy thông báo ngay. Người không trực tuyến không cần nhận lại thông báo cũ.
2. Khi thanh toán thành công, dịch vụ học tập, dịch vụ email và dịch vụ thống kê **đều** cần quan sát sự kiện; dịch vụ tạm dừng phải có cơ hội đọc bù.
3. Người dùng tải video lên; công việc chuyển mã cần được **một trong nhiều worker** nhận, có thể retry khi worker chết và không được xử lý mất kiểm soát.

Ba mô hình ban đầu cần cân nhắc:

| Mục đích | Hướng phù hợp |
| --- | --- |
| Phát ngay cho những người **đang lắng nghe** | **Redis Pub/Sub** |
| Ghi sự kiện có ID để đọc lại, nhiều nhóm tiêu thụ độc lập | **Redis Streams** |
| Phân phối từng công việc cho một worker, có trạng thái hoàn thành và retry | **Task queue**, có thể xây bằng **Redis List**, **Streams consumer group**, hoặc hệ thống queue chuyên dụng |

**Không nên đồng nhất “task queue” với một kiểu dữ liệu Redis riêng.** Đây là *mô hình xử lý công việc*; Redis List và Streams đều có thể tham gia triển khai queue, nhưng khác nhau về khả năng ack, quan sát, replay và recovery.

**Mục tiêu học tập**

- Phân biệt fan-out với competing consumers, dữ liệu tạm thời với dữ liệu đọc lại được.
- Hiểu cú pháp `PUBLISH`, `SUBSCRIBE`, `PSUBSCRIBE`; `XADD`, `XREAD`, `XREADGROUP`, `XACK`, `XPENDING`, `XAUTOCLAIM`; `LPUSH`, `BRPOP`, `BLMOVE`, `LREM`.
- Mô tả thời điểm một message có thể mất, bị giao lặp hoặc còn pending.
- Chọn cách làm fan-out, queue, retry, dead-letter và retention có căn cứ.
- Tích hợp Java client đúng với blocking, ack và idempotency.
- Hiểu ảnh hưởng của TTL, memory, Redis Cluster, replication và failover.

## 2. Tư duy cốt lõi: thông báo, nhật ký và nhiệm vụ

```text
                 PRODUCER
                    |
         +----------+-----------+
         |          |           |
         v          v           v
      PUB/SUB     STREAM      TASK QUEUE
         |          |           |
      SUB A       Group A     Worker 1
      SUB B       Group B     Worker 2
      SUB C                    Worker 3

   Mỗi SUB        Mỗi group    Mỗi job thường
   đang online    đọc độc lập  được giao cho
   đều nhận       và có cursor một worker
```

### Fan-out và competing consumers

**Fan-out** là phát một thông tin cho nhiều người nhận: dashboard, email notifier và analytics có thể đều thấy sự kiện của cùng một đơn hàng.

**Competing consumers** là nhiều worker cùng làm chung một tập công việc: một job chuyển mã được một worker thực hiện tại một thời điểm, không phải mọi worker đều chuyển mã một lần.

Một **Pub/Sub channel** tự nhiên thực hiện fan-out tới subscriber đang kết nối. **Nhiều consumer trong cùng một Stream consumer group** tự nhiên chia sẻ công việc của group. Nếu cần **cả fan-out lẫn xử lý độc lập**, tạo **nhiều consumer group** trên cùng Stream: mỗi group nhận tập entry theo tiến độ riêng, còn các worker trong một group chia nhau xử lý.

### Độ bền và ACK là hai trục khác nhau

**Lưu message** (message retention) không đồng nghĩa **đã xử lý message**. Redis Streams có thể còn giữ entry đã được `XACK`; ngược lại, một entry chưa được `XACK` có thể mất payload nếu bị trim/xóa theo chính sách. List có thể giữ job trong key Redis nhưng không tự có một Pending Entries List như Streams.

Trong ứng dụng thật phải tách rõ:

- *Accepted*: producer được Redis xác nhận lệnh ghi.
- *Delivered*: Redis đã đưa message cho consumer.
- *Processed*: nghiệp vụ đã xử lý thành công.
- *Acknowledged*: consumer đã báo hoàn tất theo giao thức queue/group.
- *Durable*: dữ liệu đã được lưu an toàn ở mức đáp ứng RPO/RTO của hệ thống.

Không gộp năm trạng thái này thành một cờ `success`.

## 3. Pub/Sub: truyền thông báo trực tiếp cho subscriber đang kết nối

Pub/Sub trong Redis dùng các **channel**. Producer gọi:

```redis
PUBLISH lab:events:live '{"type":"lesson.started","lessonId":"42"}'
```

Subscriber đang lắng nghe một channel:

```redis
SUBSCRIBE lab:events:live
```

Một subscriber có thể đăng ký nhiều channel hoặc pattern:

```redis
SUBSCRIBE lab:events:live lab:events:alerts
PSUBSCRIBE lab:events:*
```

`PSUBSCRIBE` dùng pattern kiểu glob, không phải regex SQL. Một client đăng ký cả channel chính xác lẫn pattern phù hợp có thể nhận nhiều thông báo cho cùng lần publish vì đó là các subscription độc lập.

### Thử bằng hai cửa sổ redis-cli

**Terminal A — subscriber:**

```bash
redis-cli
```

Sau khi kết nối:

```redis
SUBSCRIBE lab:events:live
```

**Terminal B — publisher:**

```bash
redis-cli
```

Sau khi kết nối:

```redis
PUBLISH lab:events:live '{"type":"lesson.started","lessonId":"42"}'
```

Nếu Terminal A đã đăng ký trước, nó nhận một message cùng channel và payload. Hãy thử đóng subscriber, publish lần thứ hai, rồi subscribe lại: **message của lúc vắng mặt không được phát lại**.

Trong RESP2, kết nối ở chế độ subscribed bị giới hạn các lệnh được phép gửi; thông thường ứng dụng dùng **một connection dành riêng để nhận** và một connection khác để publish/đọc dữ liệu. RESP3 mở rộng khả năng gửi lệnh trong trạng thái subscribed, nhưng không làm Pub/Sub thành hàng đợi lưu bền.

### PUBLISH trả về điều gì?

`PUBLISH` trả số subscriber được Redis ghi nhận theo ngữ nghĩa lệnh và cấu hình cluster. **Nó không xác nhận callback Java đã xử lý thành công**, không phải số người dùng cuối đã hiển thị thông báo, và không tạo biên nhận có thể retry.

Ví dụ:

```redis
PUBLISH lab:events:live "ping"
```

Giá trị trả `0` có thể đơn giản là chưa có subscriber hiện hành phù hợp. **Đây không phải lỗi Redis** và Redis không cất `ping` để gửi khi một subscriber mới kết nối.

## 4. Giới hạn giao nhận Pub/Sub: nhanh nhưng không có replay

Redis Pub/Sub thường được mô tả với ngữ nghĩa giao nhận **at-most-once**:

- Redis phát message tới những subscriber đang hoạt động.
- Không có consumer cursor/pending list dành cho từng subscriber.
- Không có `XACK`, retry hay lưu tồn hàng đợi built-in để đợi một subscriber offline.
- Nếu subscriber mất kết nối, chậm hoặc xử lý lỗi sau khi nhận, message có thể **mất đối với subscriber đó**.
- Không có cơ chế hỏi “những message tôi bỏ lỡ 5 phút trước là gì?” chỉ bằng channel.

Thông báo có thứ tự theo cách Redis xử lý/publish trong luồng tương ứng, nhưng không suy ra thứ tự tuyệt đối của mọi sự kiện nghiệp vụ phát từ nhiều nguồn, qua nhiều channel hoặc node, cũng không nên phụ thuộc vào việc tất cả callback Java xử lý theo đúng thứ tự nếu ứng dụng tự dispatch bất đồng bộ.

### Khi nào nên dùng Pub/Sub?

- Báo trạng thái UI theo thời gian thực khi người dùng đang trực tuyến.
- Phát tín hiệu làm mới cache, biết rằng client phải có đường tải lại từ nguồn tin cậy.
- Thông báo có thể bỏ lỡ và được khôi phục bằng cách đọc lại trạng thái hiện tại.
- Các sự kiện chỉ mang tính gợi ý, đo đạc không yêu cầu giữ lịch sử.

### Khi nào không nên dùng Pub/Sub làm kênh duy nhất?

- Đơn hàng thanh toán, phát hành hóa đơn hoặc thao tác tiền.
- Công việc phải được xử lý sau khi worker khởi động lại.
- Audit log, replay lịch sử, theo dõi message chưa ACK.
- Hệ thống phải chứng minh một event đã được dịch vụ nhận và xử lý.

Một thiết kế phổ biến là **ghi trạng thái bền vững trước**, rồi `PUBLISH` tín hiệu “hãy làm mới”. Subscriber mất tín hiệu có thể đọc trạng thái hiện tại về sau. Nếu **cả sự kiện** phải được bảo toàn, cần log/queue có retention chứ không chỉ Pub/Sub.

## 5. Sharded Pub/Sub trong Redis Cluster

Redis Cluster có **global Pub/Sub** và **sharded Pub/Sub** (từ Redis 7.0 với các lệnh phù hợp). Sharded Pub/Sub dùng:

```redis
SSUBSCRIBE lab:live:shard:42
SPUBLISH lab:live:shard:42 "lesson-started"
```

Chúng khác `SUBSCRIBE`/`PUBLISH` thông thường. Một sharded channel được gắn với **hash slot**; cơ chế phân phối message giới hạn phạm vi trong shard theo mô hình Cluster, giúp tránh phát lan rộng toàn cluster khi lưu lượng rất lớn.

**Lưu ý:**

- `SSUBSCRIBE`/ `SPUBLISH` cần phiên bản và client hỗ trợ.
- Một sharded channel không tự lưu message hoặc cung cấp ACK/replay.
- Không được tự coi `PUBLISH` và `SPUBLISH` là cùng một channel delivery domain.
- Tên channel, định tuyến theo slot, ACL channel pattern và client cluster-aware cần được kiểm thử.
- Các dịch vụ Redis được quản lý có thể có giới hạn tính năng và định tuyến riêng.

Số subscriber nhìn thấy từ các lệnh quan sát Pub/Sub trong Cluster có thể mang tính node-local; không nên coi `PUBSUB NUMSUB` hoặc kết quả `PUBLISH` là một số đo toàn cục chính xác cho số người dùng đã nhận thông báo.

## 6. Streams: lưu entry có ID và cho phép đọc lại

**Redis Streams** lưu chuỗi entry có thứ tự theo ID. Mỗi entry chứa các cặp field/value và tồn tại trong key Stream cho tới khi có thao tác xóa, trim, hết hạn hoặc key bị mất theo điều kiện vận hành.

```redis
XADD lab:stream:orders * type order.created orderId 42 eventId evt-001
XADD lab:stream:orders * type order.paid orderId 42 eventId evt-002
XLEN lab:stream:orders
XRANGE lab:stream:orders - +
```

`XADD ... *` để Redis sinh ID tăng dần theo quy tắc Stream, thường có dạng `milliseconds-sequence`. `XRANGE` đọc tăng dần, `XREVRANGE` đọc giảm dần. `XLEN` trả số entry **đang còn lưu**, không phải tổng số event từng được sản xuất.

Khác Pub/Sub, một consumer có thể đọc lại entry còn tồn tại sau khi nó **mất kết nối**, bằng việc lưu cursor ID hoặc dùng consumer group.

### Đọc không có consumer group với XREAD

```redis
XREAD COUNT 10 STREAMS lab:stream:orders 0-0
```

Lệnh đọc entry có ID **lớn hơn** `0-0`, không tạo pending state và không `XACK`. Để theo dõi thông điệp mới sau ID cuối đã xử lý:

```redis
XREAD BLOCK 2000 COUNT 10 STREAMS lab:stream:orders 1700000000000-0
```

ID minh họa phải được thay bằng ID cuối **thực tế** trong ứng dụng. `BLOCK 2000` yêu cầu Redis đợi tối đa 2.000 mili giây khi chưa có entry phù hợp. `XREAD` không tạo cursor được Redis lưu riêng cho client; nếu muốn resume an toàn, ứng dụng phải lưu và khôi phục last-processed ID.

**Cảnh báo:** `XREAD ... STREAMS key $` dùng `$` làm mốc mới nhất lúc bắt đầu chờ, không phải “đọc lại toàn bộ lịch sử”. Nếu lần đầu reconnect dùng `$`, ứng dụng có thể bỏ qua những entry xuất hiện khi nó offline.

## 7. Streams consumer group: chia việc và ghi nhận pending

Consumer group cho phép nhiều worker cùng chia nhau xử lý các entry của **một Stream**; Redis lưu trạng thái giao hàng và các ID đang pending.

### Tạo group

```redis
XGROUP CREATE lab:stream:orders group:email 0 MKSTREAM
```

`0` có nghĩa group mới có thể nhận lại các entry còn lưu từ đầu khi tiêu thụ. Nếu dùng `$`, group bắt đầu từ những entry **được thêm sau thời điểm tạo group**, bỏ qua lịch sử cũ đối với luồng delivery mới.

`MKSTREAM` cho phép tạo key Stream rỗng nếu chưa tồn tại. Lệnh `XGROUP CREATE` báo lỗi nếu group cùng tên đã tồn tại; chỉ khởi tạo trong provisioning hoặc xử lý lỗi group tồn tại có kiểm soát.

### Đọc qua group

```redis
XREADGROUP GROUP group:email worker-a COUNT 2 BLOCK 2000 STREAMS lab:stream:orders >
```

Trong đó:

- `group:email`: tên consumer group.
- `worker-a`: tên consumer cụ thể, nên ổn định theo vòng đời worker.
- `>`: yêu cầu những entry **group chưa giao tới consumer nào** theo cách đọc mới.
- `COUNT 2`: số entry tối đa trong một phản hồi của lệnh.
- `BLOCK 2000`: chờ tối đa 2 giây khi không có entry mới.

Khi entry được giao qua `XREADGROUP`, Redis theo dõi nó trong **Pending Entries List (PEL)** của group cho đến khi được xác nhận. Sau khi hoàn thành nghiệp vụ:

```redis
XACK lab:stream:orders group:email <entry-id>
```

`<entry-id>` là placeholder, cần dùng ID **do `XREADGROUP` trả về**. Lệnh `XACK` xóa tham chiếu pending của group cho ID đó; **không xóa entry khỏi Stream**.

### Hai worker trong cùng một group

```text
Stream orders:  E1   E2   E3   E4   E5
                  \  |    |   /     /
                   \ |    |  /     /
               Group:email
                  /       \
              worker-a  worker-b

E1 được giao cho worker-a thì không tự giao E1 cho worker-b
qua XREADGROUP ... > của cùng group.
```

Đây là **work sharing trong group**, không phải broadcast từng entry đến **mọi worker**. Khi worker-a chết hoặc xử lý lâu, nhóm phải có cơ chế **claim pending**, không chỉ tiếp tục đọc `>` trên worker-b rồi mặc định Redis giao lại E1.

## 8. Pending, retry và khôi phục công việc bằng XAUTOCLAIM

Khi worker nhận một entry rồi chết trước `XACK`, entry có thể vẫn nằm trong PEL của group. Redis **không tự biết công việc đã thật sự hoàn thành ở hệ thống bên ngoài hay chưa**.

Quan sát group:

```redis
XPENDING lab:stream:orders group:email
XINFO GROUPS lab:stream:orders
XINFO CONSUMERS lab:stream:orders group:email
```

Các lệnh này giúp quan sát tổng pending, consumer, trạng thái delivery và những con số thống kê theo khả năng/phiên bản Redis. Khi worker đã mất, có thể chuyển ownership của các entry idle đủ lâu:

```redis
XAUTOCLAIM lab:stream:orders group:email worker-b 60000 0-0 COUNT 10
```

- `60000` là **thời gian idle tối thiểu 60.000 ms**, không phải thời gian blocking.
- `0-0` là cursor bắt đầu quét các pending IDs; phản hồi có cursor để tiếp tục quét.
- `worker-b` là consumer nhận ownership mới của các entry được claim.
- `COUNT 10` giới hạn lượng work của một vòng theo ngữ nghĩa lệnh; cần kiểm tra cursor trả về và tiếp tục khi phù hợp.

`XAUTOCLAIM` có từ Redis 6.2. `XCLAIM` cho phép claim ID xác định; chọn cách phù hợp với recovery worker. Redis 8.8 còn có những cơ chế nack/release mở rộng trên các triển khai hỗ trợ, nhưng không giả định các lệnh mới hiện diện ở mọi Redis version.

### Cần ACK lúc nào?

```text
XREADGROUP
    |
    v
Validate payload và idempotency key
    |
    v
Thực hiện tác vụ nghiệp vụ (có thể ghi SQL / gọi service)
    |
    +--- Lỗi tạm thời ---> Để pending hoặc xử lý retry có kiểm soát
    |
    +--- Lỗi vĩnh viễn -> Ghi DLQ + đối soát, rồi xử lý ACK theo policy
    |
    v
XACK sau khi side effect đã được ghi nhận an toàn
```

Không `XACK` trước khi hoàn thành tác vụ chỉ để giảm số pending: nếu worker chết sau ACK nhưng trước khi làm xong, group không còn trạng thái chờ cho entry đó. Ngược lại, nếu side effect thành công rồi worker chết **trước khi ACK**, một consumer khác có thể xử lý lại entry. Vì vậy **idempotency vẫn bắt buộc** với công việc có tác dụng ngoài Redis.

### Poison message và dead-letter queue

Message sai schema hoặc luôn gây lỗi sẽ bị xử lý lặp mãi nếu chỉ claim rồi retry. Cần quy định:

1. Số attempt tối đa, lỗi transient và permanent.
2. Backoff/delay và thời hạn xử lý.
3. Nơi giữ thông tin lỗi, payload đã được làm sạch, event ID, stacktrace phù hợp.
4. Dead-letter Stream/key hoặc hệ thống DLQ riêng.
5. Thao tác xác nhận message gốc sau khi đã ghi nhận DLQ theo hợp đồng.

`XPENDING` cung cấp thông tin delivery/idle; không thể mặc định một lần `XAUTOCLAIM` thành công là tác vụ chắc chắn sẽ xử lý thành công. Một vòng recovery phải có metrics, rate limit và xử lý duplicate.

## 9. Retention của Streams: có lịch sử nhưng không tự vô hạn hay bất biến

Streams có thể giữ entry rất lâu **nếu key còn tồn tại, memory/durability phù hợp và không bị trim/xóa**. Producer thường chủ động giới hạn độ dài:

```redis
XADD lab:stream:bounded MAXLEN ~ 10000 * type lesson.viewed lessonId 42
XLEN lab:stream:bounded
```

Ký hiệu `~` là **trimming gần đúng**, cho phép Redis cắt theo ranh giới cấu trúc hiệu quả hơn; `XLEN` không được bảo đảm luôn bằng 10.000. Redis cũng hỗ trợ `XTRIM` theo `MAXLEN` hoặc `MINID` trong phiên bản tương ứng.

```redis
XTRIM lab:stream:bounded MAXLEN ~ 5000
EXPIRE lab:stream:bounded 86400
```

`EXPIRE` đặt TTL cho **toàn key Stream**; nó không tự đặt TTL 24 giờ cho từng entry. Nếu key hết hạn, nhóm consumer, pending và dữ liệu liên quan tới key đó không còn để đọc lại theo cách trước.

**Rủi ro lớn:** việc cắt/xóa entry quá sớm có thể làm payload biến mất trong khi consumer group vẫn còn pending ID (tùy cơ chế/phiên bản và chính sách xóa). Khi đó worker có thể thấy pending reference nhưng không lấy lại được nội dung nghiệp vụ.

Redis 8.2 bổ sung các cơ chế kiểm soát xóa kết hợp trạng thái consumer group như `XACKDEL`/`XDELEX` và các chính sách tham chiếu phù hợp, nhưng chúng **không thay thế** việc thiết kế retention, quan sát lag và tương thích phiên bản. Đối với kho kiểm toán pháp lý, nên dùng hệ thống lưu trữ có yêu cầu bất biến/bền vững tương ứng, không chỉ dựa vào một Stream có trim.

## 10. Hàng đợi tác vụ cơ bản bằng Redis List

Redis List có thể hoạt động như một queue đơn giản:

```redis
LPUSH lab:queue:ready job-001
LPUSH lab:queue:ready job-002
LLEN lab:queue:ready
BRPOP lab:queue:ready 5
```

Trong mô hình này:

- Producer dùng `LPUSH` thêm job ở bên trái.
- Worker dùng `BRPOP` lấy job ở bên phải; các phần tử được lấy theo thứ tự FIFO trong ví dụ này.
- `5` là timeout đợi tối đa **5 giây** khi List rỗng; hết hạn trả nil, không có job.
- Nhiều worker cùng `BRPOP` trên một queue sẽ tranh công việc; một phần tử **chỉ được pop bởi một lời gọi thành công**.

Đây là **competing-consumer queue** tối giản, không phải fan-out: hai worker không đều nhận `job-001`.

### Vì sao List pop trực tiếp dễ mất việc?

```text
T1 Redis List: [job-001, job-002]
T2 worker-a BRPOP -> nhận job-001; job-001 bị xóa khỏi List
T3 worker-a chết trước khi chuyển mã video
T4 Redis List: chỉ còn job-002
```

Redis không có bản ghi pending tự động cho `BRPOP`, nên `job-001` đã biến mất khỏi ready queue. Một hệ thống **không được phép mất job** cần mở rộng mô hình bằng processing list/lease/ack hoặc dùng Streams consumer group.

Các lệnh List này không tạo event log có ID ổn định, cũng không cho phép consumer mới replay những job đã pop và ACK. Nếu sản phẩm cần audit tiến độ và history của mỗi job, List đơn có thể không đủ.

## 11. Reliable queue bằng BLMOVE: từ ready sang processing

Redis 6.2+ có `LMOVE` và `BLMOVE`; `BLMOVE` là biến thể blocking. Mẫu **reliable queue với Lists** di chuyển job **nguyên tử trong Redis** từ danh sách đang chờ sang danh sách đang xử lý:

```redis
LPUSH lab:queue:ready job-101
LPUSH lab:queue:ready job-102

BLMOVE lab:queue:ready lab:queue:processing RIGHT LEFT 5
```

`BLMOVE source destination RIGHT LEFT timeout` lấy phần tử **bên phải** source và đẩy vào **bên trái** destination bằng một lệnh. Khi ready rỗng, chờ tối đa 5 giây, hoặc dùng `0` để chờ không giới hạn (phải chú ý timeout client và shutdown).

Sau khi xử lý thành công, worker xóa job khỏi processing list:

```redis
LREM lab:queue:processing 1 job-101
```

**Đây là ACK do ứng dụng tự quy ước**, không phải `XACK`. Lệnh `LREM` trả số phần tử bị xóa; `1` có nghĩa xóa nhiều nhất một phần tử bằng giá trị được chỉ định theo chiều tìm kiếm của lệnh.

### Điều đã cải thiện

Nếu worker crash giữa lúc nhận và ACK, job vẫn nằm trong **processing list** thay vì biến mất ngay khỏi Redis. Một tiến trình recovery có thể kiểm tra processing list và quyết định đưa job về ready hoặc đánh dấu lỗi.

### Điều vẫn phải tự xây

- **Job ID duy nhất:** nếu hai job có cùng string payload, `LREM` có thể xóa nhầm phần tử; sử dụng ID bất biến và dữ liệu job ở key riêng/bao bọc payload.
- **Ownership:** Redis List không tự biết job nào thuộc worker nào hoặc worker còn sống hay không.
- **Lease/deadline:** cần lưu `startedAt`, `leaseUntil`, heartbeat hoặc processing list riêng theo worker.
- **Retry:** khi quá hạn, một watchdog cần chuyển lại job an toàn, tránh claim đồng thời hoặc hai worker cùng làm.
- **DLQ:** job hỏng liên tục cần chuyển sang hàng đợi lỗi theo chính sách.
- **Observability:** `LLEN` đếm phần tử, không cung cấp Pending Entries List/idle/retry count giống Streams.
- **Cluster:** `BLMOVE` là lệnh đa key; source/destination phải thỏa điều kiện **cùng hash slot** trong Redis Cluster tiêu chuẩn.

Ví dụ Redis Cluster:

```text
jobs:{video}:ready
jobs:{video}:processing:worker-a
```

Hai key có cùng `{video}` nằm trong một slot. Nhưng dồn mọi job toàn hệ thống vào cùng một hash tag có thể tạo hot shard. Phân vùng theo đơn vị workload và cân nhắc ràng buộc move giữa các key.

**Không mặc định dùng `BRPOPLPUSH` cho code mới:** từ Redis 6.2, `BLMOVE RIGHT LEFT` là cách kế thừa cho thao tác tương đương; `BRPOPLPUSH` đã được đánh dấu deprecated trên các bản mới.

## 12. List queue và Stream consumer group khác nhau ở chỗ nào?

| Khả năng | List `BRPOP` | List `BLMOVE` + processing | Stream consumer group |
| --- | --- | --- | --- |
| Cấp một job cho một worker | Có | Có | Có trong **một** group |
| Chặn khi chưa có job | `BRPOP timeout` | `BLMOVE timeout` | `XREADGROUP BLOCK ms` |
| Không xóa hẳn job khi bắt đầu xử lý | Không | Có, chuyển sang processing | Có, entry vẫn nằm trong Stream |
| Pending/ACK do Redis hỗ trợ sẵn | Không | Không; tự `LREM` và quản lý | Có, `XPENDING` và `XACK` |
| Recovery worker chết | Không tự có | Tự xây watchdog/lease/requeue | Có `XCLAIM`/`XAUTOCLAIM`, vẫn cần worker recovery |
| Replay toàn bộ lịch sử còn lưu | Không | Không có log sự kiện tự nhiên | Có, `XRANGE`/`XREAD` nếu chưa trim |
| Nhiều nhóm xử lý độc lập | Cần tạo nhiều queue/nhân message | Cần nhân bản queue/logic | Một Stream có thể có nhiều group |
| Theo dõi retry, idle của message | Tự xây | Tự xây | Có PEL và metadata delivery |
| Bộ nhớ/chi phí vận hành | Thường đơn giản nhất | Cần thêm list/metadata | Phong phú tính năng, nhiều trạng thái cần vận hành |

List không phải sai hoặc lỗi thời. Nó hợp với queue **đơn giản, giới hạn quy mô** và có thể có recovery tự xây rõ ràng. Streams thường hợp hơn khi cần quan sát pending, nhiều group, audit/replay và cơ chế claim.

Ngược lại, nếu hệ thống có yêu cầu phức tạp như trì hoãn job theo lịch, retry chính sách đa cấp, ưu tiên, phân phối vùng địa lý, giới hạn concurrency và workflow nhiều bước, **Streams vẫn chưa phải một queue framework hoàn chỉnh**. Có thể cân nhắc một job library như BullMQ (tùy nền tảng), hoặc message broker chuyên dụng; mọi lựa chọn vẫn cần thiết kế idempotency và kiểm thử failover.

## 13. Bảng quyết định tổng hợp Pub/Sub, Streams và task queues

| Câu hỏi | Pub/Sub | Streams | Task queue bằng List |
| --- | --- | --- | --- |
| Có message storage sau khi publish không? | **Không** | **Có**, tới khi trim/xóa/hết hạn/mất dữ liệu | Có khi job chưa pop hoặc còn processing |
| Consumer offline có tự nhận message cũ? | **Không** | Có thể, nếu entry còn và cursor/group đúng | Chưa pop thì còn ready; job đang processing cần recovery |
| Broadcast cho nhiều người nhận? | Tự nhiên với active subscribers | Nhiều group hoặc độc lập đọc cursor | Phải nhân bản job vào nhiều queue |
| Nhiều worker xử lý một tập job? | Không phải semantics queue; mọi subscriber đều nhận | Cùng group chia entry | Nhiều worker cùng pop/BLMOVE |
| Có ACK built-in? | Không | Có: `XACK` trong group | Không, `LREM` do app tự quy ước |
| Có ID lịch sử và truy vấn khoảng? | Không | Có, `XRANGE`/`XREVRANGE` | Không ở mức List |
| Có retry/claim pending hỗ trợ? | Không | Có primitive PEL/`XAUTOCLAIM` | Tự thiết kế processing/lease |
| Có thể mất message khi consumer crash? | Có, và không replay | Có thể khôi phục theo group nếu entry còn | Pop trực tiếp có thể mất; BLMOVE giúp giữ lại |
| Có thể bị xử lý trùng? | Callback/client logic có thể tạo trùng; Pub/Sub không tự replay | Có khi redelivery/recovery/timeout | Có khi requeue/retry |
| Thích hợp cho tín hiệu realtime có thể bỏ lỡ? | **Rất phù hợp** | Có thể dùng nếu cần lưu thêm | Thường không cần |
| Thích hợp cho sự kiện cần đọc bù? | Không | **Phù hợp** | Cần tự xây log |
| Thích hợp cho task phải có ACK/retry? | Không | **Phù hợp** | Chỉ khi có reliable queue/recovery |

**Nguyên tắc ngắn:** cần *ngay bây giờ* → Pub/Sub; cần *còn đó để đọc lại* → Streams; cần *một worker làm xong công việc* → Queue, ưu tiên Streams consumer group nếu muốn sẵn primitive pending/ack/reclaim, hoặc List khi kiến trúc đơn giản và chấp nhận tự xây recovery.

## 14. At-most-once, at-least-once và exactly-once

Ba thuật ngữ phổ biến về giao nhận cần được hiểu theo **phạm vi nào** đang được bảo đảm:

| Mô hình | Ý nghĩa | Đánh đổi |
| --- | --- | --- |
| **At-most-once** | Message được giao tối đa một lần theo hợp đồng giao nhận; có thể không đến. | Tránh redelivery tự động, có thể mất message. |
| **At-least-once** | Message có thể được giao lại để có cơ hội xử lý thành công; do đó **có thể trùng**. | Cần dedup/idempotency. |
| **Exactly-once effect** | Một hành động nghiệp vụ tạo tác dụng đúng một lần dù có retry. | Cần cơ chế giao dịch/idempotency ở nơi side effect xảy ra; không tự có chỉ vì dùng Redis. |

### Pub/Sub

Redis Pub/Sub có ngữ nghĩa **at-most-once** về message delivery. Subscriber offline không có pending để đọc bù. Nếu publisher nhận phản hồi đã có subscriber, **không suy ra subscriber đã commit SQL, gửi email hoặc hiển thị giao diện thành công**.

### Streams

Streams giữ entry và consumer group theo dõi pending, vì vậy có thể **xây mô hình at-least-once** bằng `XREADGROUP`, `XPENDING`/`XAUTOCLAIM` và `XACK`. Tuy nhiên:

- Nếu consumer `XACK` trước khi hoàn thành side effect, công việc có thể bị mất logic.
- Nếu hoàn thành side effect rồi chết trước ACK, công việc có thể được xử lý lại.
- Nếu entry bị trim/xóa quá sớm, quá hạn TTL hay Redis mất dữ liệu chưa durable, recovery có thể thất bại.
- Nếu không chạy recovery worker, pending có thể treo mãi dù cơ chế claim tồn tại.

### List queues

`BRPOP` trực tiếp là mô hình **remove-on-delivery**, dễ mất job khi worker chết. `BLMOVE` sang processing list giữ lại job để có thể retry, nhưng at-least-once thực tế phụ thuộc watchdog, lease, timeout và việc đưa job về ready đúng cách.

**Exactly-once không được suy ra từ “một Redis command nguyên tử”.** Nếu một tác vụ gửi email hoặc ghi database rồi client timeout trước ACK, kết quả bên ngoài Redis có thể đã xảy ra. Người triển khai phải quyết định side effect có được phép lặp lại hay không.

## 15. Idempotency: cách chịu được message bị giao lặp

Giả sử hai worker lần lượt nhận cùng `eventId = evt-002` do một lần retry/reclaim:

```text
Worker A: đọc evt-002
Worker A: ghi SQL tạo invoice 42
Worker A: chết trước XACK
Worker B: XAUTOCLAIM evt-002
Worker B: muốn tạo invoice 42 lần nữa   <-- nguy hiểm
```

Một cách tiếp cận là dùng **operationId/eventId ổn định** và một **unique constraint** trong database sở hữu side effect:

```sql
-- Ví dụ minh họa, cú pháp cụ thể tùy database:
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(150) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Trong **một transaction của database đích**, consumer:

1. Thử tạo marker `(consumer_name, event_id)` theo constraint unique.
2. Nếu đã có marker được commit, coi event là duplicate và không tạo lại side effect.
3. Nếu chưa có, thực hiện side effect và ghi marker **cùng transaction**.
4. Chỉ sau khi database commit thành công mới `XACK` ở Redis.

**Tính đúng đắn phụ thuộc vào việc marker và side effect nằm cùng đơn vị giao dịch.** Nếu ghi Redis marker rồi gọi HTTP ở lệnh khác, process có thể chết giữa hai bước; nếu ghi HTTP trước rồi Redis marker sau, retry có thể gọi HTTP trùng. Khi không có transaction chung, cần idempotency key được dịch vụ đích chấp nhận, outbox/saga hoặc đối soát nghiệp vụ.

### Khi một message có nhiều người xử lý

Nếu cùng một Stream được dùng cho `group:email` và `group:analytics`, cả hai group đều phải xử lý `evt-002`. Không dùng một marker `eventId` **chung cho mọi group** khiến email xử lý xong lại làm analytics hiểu nhầm đã xử lý. Idempotency key cần phản ánh **effect/consumer scope**.

### Producer có thể ghi trùng trước khi consumer đọc

Producer gọi `XADD` rồi timeout có thể đã thêm entry nhưng không nhận ID. Nếu gửi lại `XADD ... *`, Stream có thể có **hai entry với hai ID khác nhau** cho một `eventId`. Đặt ID nghiệp vụ bên trong payload và thiết kế chống trùng ở producer/consumer phù hợp; **Stream ID** không tự là idempotency key xuyên retry khi mỗi lần dùng `*`.

## 16. Khi cần cả fan-out và tác vụ xử lý độc lập

Cùng một sự kiện `order.paid` phải phục vụ ba mục tiêu:

1. Giao diện cập nhật trạng thái đơn hàng ngay.
2. Email service gửi thư xác nhận sau khi khôi phục từ sự cố.
3. Analytics service cập nhật thống kê mà không phụ thuộc email.

### Phương án A — Chỉ Pub/Sub

```text
PUBLISH orders:paid
    |--------> Websocket gateway
    |--------> Email service
    +--------> Analytics service
```

Phù hợp cho **Websocket gateway** nếu nó có thể phục hồi trạng thái bằng cách đọc lại database. **Không đủ** cho email/analytics khi việc bỏ sót event là không chấp nhận được.

### Phương án B — Một Stream, nhiều consumer group

```text
XADD orders:events * type order.paid eventId evt-002 ...
    |
    +---- group:email --------> worker-email-1 / worker-email-2
    |
    +---- group:analytics ----> worker-stats-1 / worker-stats-2
    |
    +---- group:notifications -> worker-gateway-1
```

Mỗi group có cursor/PEL độc lập, vì vậy email chậm không bắt analytics phải chờ. Bên trong `group:email`, hai email workers **chia** các entry; chúng không cùng gửi một email cho mọi entry theo ý tưởng fan-out.

Với notification gateway, có thể dùng Stream để đọc sự kiện đáng lưu rồi **chủ động Pub/Sub** tín hiệu realtime:

```text
Database commit -> Outbox/Event relay -> Stream orders:events
                                             |
                                  notification consumer
                                             |
                                         PUBLISH
                                             |
                                   online WebSocket nodes
```

Pub/Sub ở đây là **lớp báo nhanh**, Streams là **lớp giữ event**. UI mất một push có thể gọi API tải trạng thái mới; service email có thể đọc bù Stream.

### Điểm khó: nguyên tử giữa SQL và XADD

Nếu nghiệp vụ thanh toán được commit trong SQL nhưng tiến trình chết **trước `XADD`**, việc chỉ gọi hai hệ thống lần lượt có thể làm mất event. Một cách tiếp cận thường dùng là **transactional outbox**: ghi trạng thái đơn hàng và record outbox trong cùng transaction SQL, sau đó relay có retry đưa event vào Redis Streams. Relay và consumer vẫn cần xử lý duplicate.

Không mặc định Redis Streams giải quyết giao dịch phân tán với database chỉ nhờ một `XADD`.

## 17. Thứ tự xử lý, partition và các job phụ thuộc nhau

**Thứ tự lưu trong Stream không đồng nghĩa thứ tự hoàn thành ở worker.** Nếu `E1` được giao worker A và `E2` giao worker B, B có thể hoàn thành `E2` trước A.

```text
Stream IDs:        E1 --------> E2 --------> E3
Delivery:          worker-A    worker-B    worker-C
Processing time:   800 ms      20 ms       100 ms
Completion:        E2, E3, E1
```

Tương tự, List queue FIFO mô tả **thứ tự pop**, không cam kết thứ tự hoàn thành khi nhiều worker chạy song song.

### Khi cần thứ tự theo thực thể

Ví dụ mỗi order phải tuân trạng thái `CREATED → PAID → SHIPPED`:

- Phân vùng theo `orderId` để các event cùng order được đưa đến cùng stream/shard/worker có thứ tự.
- Hoặc duy trì `version`/sequence cho mỗi order và dùng conditional update trong nguồn dữ liệu chính.
- Giảm parallelism cho cùng thực thể, tăng parallelism giữa các thực thể khác nhau.
- Với retry, tránh việc message cũ cập nhật ngược trạng thái mới.

Không so sánh ID của các **Stream key khác nhau** rồi mặc định suy ra một thứ tự nghiệp vụ toàn cục. ID có ý nghĩa thứ tự bên trong Stream tương ứng, không cung cấp total order xuyên shard.

### Pub/Sub và thứ tự

Một publisher gửi `PUBLISH E1` rồi `PUBLISH E2` theo một kết nối tuần tự có thể quan sát thứ tự tương ứng ở subscriber đang online; nhưng nhiều publisher, nhiều channel/shard, failover và callback async của Java làm bài toán thứ tự nghiệp vụ khác đi. Nếu thứ tự là invariant quan trọng, nên có **sequence/version** độc lập và kiểm tra ở nơi xử lý.

## 18. Backpressure, blocking và giới hạn tải

Một producer nhanh hơn consumer liên tục sẽ tạo **backlog** nếu message được lưu lại.

| Cơ chế | Khi consumer chậm | Cách phát hiện/điều tiết |
| --- | --- | --- |
| Pub/Sub | Subscriber có thể bị dồn output buffer, mất kết nối hoặc mất message; không có backlog durable để tự khôi phục. | Theo dõi buffer, reconnect, dropped notifications, throughput; không dùng làm queue bắt buộc. |
| Streams | Entry và pending tăng nếu không có retention/backpressure phù hợp. | `XLEN`, `XINFO GROUPS`, `XPENDING`, lag nếu được hỗ trợ, memory. |
| List trực tiếp | Ready length có thể tăng; job đã pop không còn trong ready. | `LLEN ready`, tốc độ producer/consumer. |
| List reliable | Ready và processing đều cần giám sát. | `LLEN ready`, `LLEN processing`, tuổi job, lease timeout. |

### Blocking không có nghĩa dùng được vô hạn

```redis
BRPOP lab:queue:ready 5
BLMOVE lab:queue:ready lab:queue:processing RIGHT LEFT 5
XREADGROUP GROUP group:email worker-a COUNT 10 BLOCK 5000 STREAMS lab:stream:orders >
```

- `BRPOP`/`BLMOVE`: timeout được biểu diễn bằng **giây** (các bản Redis hỗ trợ số thập phân theo quy tắc của lệnh).
- `XREADGROUP BLOCK`: timeout được biểu diễn bằng **mili giây**.
- `0` trong các ví dụ blocking có thể có nghĩa chờ **không giới hạn**; cần chiến lược shutdown/đóng kết nối.
- Java command timeout **không nên ngắn hơn** blocking timeout mà server được yêu cầu trong đường hoạt động bình thường, nếu không sẽ gây lỗi client không cần thiết.

Không busy-loop liên tục với `XREADGROUP` không `BLOCK` khi không có message; cần delay hoặc chọn lệnh blocking. Đặt `COUNT`/batch size phù hợp, giới hạn concurrency và có shutdown policy để không làm worker chết giữa xử lý và ACK mà không có log.

### Xử lý backlog tăng nhanh

1. Kiểm tra producer rate, consumer throughput và thời gian side effect.
2. Tăng worker trong giới hạn hệ thống đích; không chỉ tăng số kết nối Redis.
3. Giảm kích thước payload, batch hoặc sử dụng reference tới blob ở storage chuyên dụng.
4. Với Streams, điều chỉnh retention sau khi xác định tốc độ tiêu thụ chậm nhất; không trim bừa để “sửa” `XLEN`.
5. Với task queue, áp admission control, rate limit, priority/delay/DLQ theo yêu cầu.

## 19. Durability, TTL, eviction và Redis Cluster

### Redis dữ liệu bền tới đâu?

Pub/Sub message **không trở thành dữ liệu stored** chỉ vì Redis đã bật AOF/RDB; khi không có subscriber, không có message để replay.

Streams và List chứa **dữ liệu Redis keys** có thể được persistence qua RDB/AOF nếu deployment được cấu hình phù hợp. Tuy nhiên:

- Ghi được primary xác nhận **không chứng minh** đã bền trên mọi replica/đĩa.
- Replication thường bất đồng bộ; failover có thể gây mất một số ghi chưa được sao chép.
- AOF fsync policy và snapshot interval ảnh hưởng RPO; cần kiểm chứng recovery.
- `MAXLEN`, `XTRIM`, `XDEL`, `EXPIRE`, `DEL` hoặc eviction vẫn có thể loại dữ liệu.
- Với `maxmemory` và chính sách eviction, key queue/Stream có thể bị ảnh hưởng tùy chính sách; cần cấu hình và giám sát để dữ liệu nghiệp vụ không bị loại bất ngờ.

Nếu hệ thống yêu cầu không mất event qua mọi sự cố, phải mô tả RPO/RTO cụ thể, backup/restore, replay và source of truth. **Không gọi Redis Streams “durable tuyệt đối”** mà chưa kiểm tra persistence.

### TTL key khác retention theo entry/job

```redis
EXPIRE lab:stream:orders 86400
EXPIRE lab:queue:ready 86400
```

Hai lệnh này làm hết hạn **toàn key**, không đặt TTL cho riêng event cũ nhất hoặc job cũ nhất. Nếu giữ được một log trong 30 ngày nhưng muốn xóa từng message sau khi đủ các group đã xử lý, cần chính sách retention/xóa theo điều kiện cụ thể. Queue List cũng phải có cách dọn processing/DLQ key mà không xóa job chưa hoàn tất.

### Redis Cluster

- **Pub/Sub thường:** cơ chế phân phối theo thiết kế Pub/Sub cluster, không nên đánh đồng với Redis key Hash slot. **Sharded Pub/Sub** dùng shard channel và slot riêng theo khả năng Redis 7+.
- **Streams:** mỗi Stream **key** thuộc một hash slot. Tăng node không tự chia một Stream key cực nóng thành nhiều node; có thể shard theo tenant/order/topic khi cần.
- **List reliable:** `BLMOVE source destination` cần keys tương thích hash slot trong Redis Cluster.
- **Đa Stream trong một lệnh:** `XREAD`/`XREADGROUP` với nhiều Stream keys phải xem giới hạn đa key trong Cluster; cách thường đơn giản là mỗi lời gọi tập trung một Stream/shard.
- **ACL:** giới hạn quyền publish/subscribe channel, lệnh `XADD`/`XREADGROUP`/`XACK` và pattern key theo vai trò; không dùng wildcard quá rộng cho tenant nhạy cảm.

Từng instance Java phải dùng Redis client **cluster-aware**, định tuyến đúng slot, xử lý `MOVED`/`ASK` và reconnect. Khi consumer group/processing list chạy trên node có failover, cần kịch bản resume, retry và kiểm soát duplicate.

## 20. Java Jedis: subscriber realtime và publisher

Ví dụ dưới đây chỉ dành cho **thông báo realtime có thể bỏ lỡ**. Ứng dụng dùng Jedis và Redis thử nghiệm.

### Subscriber.java

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPubSub;

public class LiveSubscriber {
    public static void main(String[] args) {
        // Dedicated connection: subscribe blocks while listening.
        try (Jedis subscriberConnection = new Jedis("localhost", 6379)) {
            JedisPubSub listener = new JedisPubSub() {
                @Override
                public void onMessage(String channel, String message) {
                    System.out.println("Received " + channel + " : " + message);
                    // Do not assume this callback is a durable job receipt.
                }
            };
            subscriberConnection.subscribe(listener, "lab:events:live");
        }
    }
}
```

### Publisher.java

```java
import redis.clients.jedis.Jedis;

public class LivePublisher {
    public static void main(String[] args) {
        try (Jedis publisherConnection = new Jedis("localhost", 6379)) {
            long subscriberCount = publisherConnection.publish(
                    "lab:events:live",
                    "{\"type\":\"lesson.started\",\"lessonId\":\"42\"}"
            );
            System.out.println("Subscribers seen by Redis: " + subscriberCount);
        }
    }
}
```

**Cách thử:** chạy `LiveSubscriber` trước, để nó giữ kết nối, rồi chạy `LivePublisher` trên một tiến trình khác. Thử ngắt subscriber và publish một message; khi subscriber reconnect, nó không nhận lại message vừa bỏ lỡ.

**Lưu ý khi chuyển sang production:**

- Subscriber cần connection dành riêng hoặc cơ chế listener được thư viện hỗ trợ; không dùng chung một kết nối đang bị chặn cho request GET/SET ngẫu nhiên.
- Xử lý lỗi callback, reconnect, unsubscribe khi shutdown và giám sát kênh subscription.
- Một publisher gọi `publish` thành công **không xác nhận** Java listener đã xử lý nghiệp vụ xong.
- Khi cần tải lại trạng thái sau reconnect, subscriber phải truy vấn nguồn dữ liệu khác.
- Cấu hình TLS, ACL, timeout, kết nối và client lifecycle theo hạ tầng thực.

## 21. Java Lettuce: worker có consumer group và ACK

Ví dụ này dùng Lettuce để đọc event có thể phục hồi bằng **Redis Stream consumer group**. Bước provisioning group thực hiện **một lần** trên Redis thử nghiệm:

```redis
XGROUP CREATE lab:stream:orders group:email 0 MKSTREAM
XADD lab:stream:orders * type order.paid orderId 42 eventId evt-002
```

Nếu đã tạo group trong bài trước, dùng tên group mới hoặc kiểm tra tình trạng hiện có; đừng xóa Stream chứa dữ liệu người khác. `MKSTREAM` không có nghĩa Redis tự tạo group khi một consumer chạy `XREADGROUP`.

### StreamEmailWorker.java

```java
import io.lettuce.core.Consumer;
import io.lettuce.core.RedisClient;
import io.lettuce.core.StreamMessage;
import io.lettuce.core.XReadArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.List;

public class StreamEmailWorker {
    public static void main(String[] args) {
        final String streamKey = "lab:stream:orders";
        final String group = "group:email";
        final String consumerName = "worker-a";

        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            var redis = connection.sync();

            // This reads NEW deliveries for the group (CLI offset '>').
            List<StreamMessage<String, String>> messages = redis.xreadgroup(
                    Consumer.from(group, consumerName),
                    XReadArgs.Builder.count(10).block(2000),
                    XReadArgs.StreamOffset.lastConsumed(streamKey)
            );

            if (messages == null || messages.isEmpty()) {
                System.out.println("No new entries in this polling window");
                return;
            }

            for (StreamMessage<String, String> msg : messages) {
                System.out.println("Event " + msg.getId() + " " + msg.getBody());

                // Production: validate, deduplicate by eventId,
                // and commit the business side effect BEFORE XACK.
                boolean processedSuccessfully = processEvent(msg);
                if (processedSuccessfully) {
                    redis.xack(streamKey, group, msg.getId());
                }
                // Otherwise leave pending; a recovery worker can claim it.
            }
        } finally {
            client.shutdown();
        }
    }

    private static boolean processEvent(
            StreamMessage<String, String> message) {
        // Demonstration only; no external email is actually sent.
        return message.getBody().containsKey("eventId");
    }
}
```

Đoạn Java **minh họa cơ chế delivery và ACK**, không phải chương trình gửi email thực tế. `processEvent` chỉ kiểm tra có `eventId`, nên trong hệ thống thật phải thay bằng logic xác thực, idempotency, ghi side effect và log. Nếu method này ném exception, worker không nên ACK; cần retry/claim trong recovery worker riêng với giới hạn thời gian và số lần thử.

Với Lettuce, `XReadArgs.StreamOffset.lastConsumed(streamKey)` tương ứng `>` của `XREADGROUP`. Đọc **pending của chính consumer** là một chế độ khác và không được giải quyết chỉ bằng việc gọi `>` lần nữa. Recovery worker có thể dùng `XPENDING`/`XAUTOCLAIM` theo phiên bản Redis/Lettuce đang chạy.

**Thời gian chờ:** ví dụ `block(2000)` tối đa 2.000 ms trên server; Java command timeout cần đủ dài để không biến lần chờ bình thường thành timeout kết nối. Không đưa một connection đang block vào pool dùng cho các request latency thấp nếu chưa thiết kế tách workload.

## 22. Mô hình payload, versioning và lựa chọn key

Đừng gửi event chỉ gồm chuỗi `"OK"` rồi kỳ vọng consumer biết nó thuộc đơn hàng nào. Một message thực thường cần:

```json
{
  "eventId": "evt-002",
  "type": "order.paid",
  "schemaVersion": 1,
  "tenantId": "tenant-42",
  "aggregateId": "order-42",
  "occurredAt": "2026-11-29T01:00:00Z",
  "correlationId": "req-a1",
  "payload": {
    "orderId": "42",
    "currency": "VND",
    "total": 125000
  }
}
```

### Vai trò các trường

| Field | Mục đích |
| --- | --- |
| `eventId` | Chống trùng/đối soát, giữ nguyên qua producer retry. |
| `type` | Định tuyến handler, phân biệt `order.created` và `order.paid`. |
| `schemaVersion` | Reader biết cách parse và migrate payload. |
| `tenantId` | Phân vùng dữ liệu và kiểm tra authorization. |
| `aggregateId` | Giữ thứ tự theo thực thể, phân vùng, truy vết. |
| `occurredAt` | Thời gian nghiệp vụ; khác thời điểm Redis nhận event. |
| `correlationId` | Theo dõi một workflow qua nhiều dịch vụ. |
| `payload` | Dữ liệu tối thiểu để consumer làm việc hoặc reference tới object store. |

Trong Pub/Sub, có thể encode event thành JSON String; với Streams, dùng các cặp field/value phẳng hoặc lưu một trường `payload` chứa JSON, theo schema đã thỏa thuận; với List task queue, thường lưu **job ID** và lấy metadata từ key/database riêng để ACK/retry an toàn.

**Không đặt thông tin bí mật, token, dữ liệu thanh toán hoặc dữ liệu cá nhân quá mức trong event** chỉ vì Redis có ACL. Người nhận, log, DLQ, retention, backup và đội vận hành cũng phải tuân chính sách bảo vệ dữ liệu.

### Gợi ý đặt tên key

```text
course:live:events                  # Pub/Sub channel realtime
orders:{tenant42}:events            # Stream per tenant/shard
jobs:{video}:ready                  # List ready queue
jobs:{video}:processing:worker-a    # List processing
jobs:{video}:dead-letter            # Queue/List lỗi
```

Các pattern này là ví dụ, không phải một schema bắt buộc. Hash tag trong tên key chỉ hữu ích khi cần giữ các lệnh đa key trong cùng slot; không chọn một tag chung cho toàn hệ thống gây hot slot.

## 23. Quan sát và chẩn đoán hệ thống message

### Những lệnh kiểm tra hữu ích

```redis
PUBSUB CHANNELS
PUBSUB NUMSUB lab:events:live
XLEN lab:stream:orders
XINFO STREAM lab:stream:orders
XINFO GROUPS lab:stream:orders
XPENDING lab:stream:orders group:email
LLEN lab:queue:ready
LLEN lab:queue:processing
INFO memory
INFO commandstats
```

| Chỉ số | Điều muốn biết | Bẫy diễn giải |
| --- | --- | --- |
| Subscriber count | Có bao nhiêu kết nối đang subscribe? | Không phải số người dùng đã xử lý message, và Cluster có góc nhìn node-local. |
| Pub/Sub disconnects | Có mất kênh realtime? | Một subscriber reconnect không nhận bù message cũ. |
| Stream `XLEN` | Có bao nhiêu entry còn được giữ? | Không phải toàn bộ event từng phát hoặc số chưa ACK. |
| Group lag/last-delivered | Group đang chậm đến đâu? | Có thể khác pending; tùy Redis version/cách tạo group. |
| `XPENDING` và oldest pending age | Worker có nhận nhưng chưa ACK? | Không tự chứng minh worker đang làm tiến triển. |
| Ready queue length | Có bao nhiêu job chưa pop? | Không bao gồm job trong processing list. |
| Processing queue length và lease age | Có bao nhiêu job đang xử lý/chờ recovery? | Cần metadata ứng dụng để biết worker chết. |
| Retry/DLQ count | Có bao nhiêu job lỗi lặp hoặc bị cách ly? | Không nên tự động retry vô hạn. |
| p95/p99 processing time | Worker tốn bao lâu để xử lý? | Khác latency đưa message tới consumer. |
| Redis memory/evictions | Có nguy cơ hết RAM hoặc mất dữ liệu không? | Cần xem chính sách maxmemory và persistence. |

### Các dấu hiệu cần cảnh báo

**Pub/Sub:** subscriber liên tục reconnect, output buffer phình, message bỏ lỡ làm UI stale; giải pháp là hỗ trợ refresh từ nguồn tin cậy và giới hạn tốc độ publish.

**Streams:** pending tăng đều, nhiều entry idle lâu, nhóm không ACK, độ dài Stream tăng vượt ngân sách; cần kiểm tra handler, reclaim, retention và poison messages.

**List queue:** ready không giảm hoặc processing tăng mãi; cần kiểm tra worker, watchdog, timeout và jobId. Không coi `LLEN ready = 0` là “không còn công việc” khi processing còn hàng nghìn job.

**Toàn hệ thống:** timeout, failover, `CROSSSLOT`, ACL, memory fragmentation, AOF/durability và độ trễ hệ thống đích. `MONITOR` có thể hỗ trợ thử nghiệm nhưng không dùng lâu dài trên production vì overhead và rủi ro lộ dữ liệu.

## 24. Bài thực hành theo tình huống

### Bài A — Phân biệt Pub/Sub và Stream khi consumer offline

1. Mở một subscriber `SUBSCRIBE lab:practice:news`, sau đó publish `"event-1"`.
2. Đóng subscriber, publish `"event-2"`, rồi subscribe lại.
3. Ghi nhận subscriber có nhận lại event-2 hay không.
4. Tạo Stream khác bằng `XADD lab:practice:news:stream * type event id 1` và thêm entry thứ hai.
5. Dùng `XRANGE lab:practice:news:stream - +` để đọc lại cả hai entry.

**Đáp án:** Pub/Sub không replay event-2 cho subscriber offline; Stream giữ entry còn tồn tại để client có thể đọc lại.

### Bài B — Hai group và hai worker

Trên Redis thử nghiệm, tạo Stream và hai group độc lập:

```redis
XGROUP CREATE lab:practice:orders group:email 0 MKSTREAM
XGROUP CREATE lab:practice:orders group:analytics 0
XADD lab:practice:orders * type order.paid orderId 42 eventId evt-101
```

1. `XREADGROUP GROUP group:email worker-a COUNT 10 STREAMS lab:practice:orders >`.
2. `XREADGROUP GROUP group:analytics worker-x COUNT 10 STREAMS lab:practice:orders >`.
3. Kiểm tra mỗi group có thể nhận cùng `evt-101`.
4. Trong `group:email`, thử đọc `>` bằng worker-b rồi nhận xét vì sao entry vừa giao worker-a không được giao mới tới worker-b.
5. ACK chỉ ở `group:email`, xem `XPENDING` của cả hai group và giải thích sự khác nhau.

**Đáp án:** group email và analytics có cursor/PEL độc lập; ACK ở một group **không** ACK group còn lại.

### Bài C — Worker crash, pending và claim

1. Tạo Stream và group test như bài B.
2. Đọc một entry bằng worker-a nhưng **chưa XACK**.
3. Kiểm tra `XPENDING` thấy entry đang pending.
4. Chờ đủ ngưỡng idle kiểm thử (ví dụ 1.000 ms), dùng `XAUTOCLAIM key group worker-b 1000 0-0 COUNT 10`.
5. Kiểm tra ownership mới và `XACK` sau khi xử lý thành công.

**Thảo luận:** nếu worker-a đã gọi HTTP thành công trước khi crash, worker-b cần làm gì để không tạo side effect lần hai? Vì sao không nên chọn `min-idle-time` nhỏ hơn nhiều so với thời gian xử lý bình thường?

### Bài D — Từ queue đơn giản sang reliable List queue

```redis
LPUSH lab:practice:queue:ready job-1
LPUSH lab:practice:queue:ready job-2
BLMOVE lab:practice:queue:ready lab:practice:queue:processing RIGHT LEFT 5
LLEN lab:practice:queue:ready
LLEN lab:practice:queue:processing
```

1. Quan sát job chuyển **nguyên tử** từ ready sang processing.
2. Giả lập worker crash trước `LREM`.
3. Thiết kế watchdog tìm job đã quá lease và requeue có kiểm soát.
4. Giải thích vì sao `LREM processing 1 job-1` không đủ an toàn khi nhiều job có payload trùng và tại sao jobId phải duy nhất.
5. So sánh số bước tự xây với `XPENDING`/`XAUTOCLAIM` của Streams.

### Bài E — Chọn công nghệ theo yêu cầu

Chọn **một giải pháp ban đầu** và chỉ ra tình huống phải nâng cấp:

| Tình huống | Gợi ý quyết định |
| --- | --- |
| Bật banner “giảng viên đang live” cho những tab đang mở | Pub/Sub hoặc Sharded Pub/Sub; có API đọc trạng thái hiện tại khi reconnect. |
| Gửi email sau thanh toán, cần retry sau outage | Streams consumer group hoặc queue chuyên dụng, có idempotency. |
| 10 worker cùng chuyển mã video, chỉ một worker chạy mỗi job | Task queue bằng Streams group hoặc List reliable, có retry/lease/DLQ. |
| Ba dịch vụ độc lập cùng cần xử lý mỗi order event | Một Stream với ba consumer group, hoặc broker tương đương. |
| Audit 1 năm có yêu cầu pháp lý | Kho sự kiện bền vững/immutable phù hợp; Streams chỉ là một phần pipeline khi đáp ứng retention/durability. |
| Đẩy số lượt xem tức thời, bỏ lỡ được và có API đọc lại | Pub/Sub làm tín hiệu; số đếm chính lưu trong Redis/DB. |

### Bài F — Thiết kế hệ thống end-to-end

Thiết kế hệ thống “đơn hàng thanh toán → ghi nhận → gửi email → cập nhật dashboard”:

- Xác định **source of truth** cho đơn hàng và event producer dùng outbox khi cần.
- Chọn Stream key, consumer group, worker name và event schema.
- Nêu thời điểm gọi `XACK`, chiến lược idempotency, retry và DLQ.
- Thiết kế kênh Pub/Sub báo UI làm mới và cách UI đồng bộ lại nếu mất tín hiệu.
- Đặt giới hạn retention dựa trên **consumer chậm nhất**, cấu hình Redis persistence và backup.
- Dự kiến metric/cảnh báo cho lag, pending, lỗi handler, reconnect và dữ liệu bị trim quá sớm.

## 25. Câu hỏi tự đánh giá

1. Pub/Sub khác Streams ở điểm nào khi consumer mất kết nối trong 10 phút?
2. Vì sao `PUBLISH` trả số subscriber lớn hơn 0 không chứng minh email đã gửi thành công?
3. Một message được gửi tới ba subscriber Pub/Sub có tương đương một job được ba worker cùng queue tiêu thụ không?
4. `XREAD` và `XREADGROUP` có cùng cơ chế pending/ACK không?
5. `>` trong `XREADGROUP` nghĩa là gì? Vì sao nó không tự trả pending của worker chết?
6. `XACK` có xóa entry khỏi Stream không?
7. Vì sao cần `XPENDING` và `XAUTOCLAIM` khi consumer group có nhiều worker?
8. Với một Stream có hai group, ACK ở group A ảnh hưởng trạng thái pending của group B không?
9. Điều gì xảy ra nếu `XTRIM` xóa payload khi một group còn pending entry?
10. Vì sao `LPUSH` + `BRPOP` không đủ an toàn với job phải chạy chắc chắn?
11. `BLMOVE` bảo vệ bước nào, và những bước retry/lease nào vẫn do ứng dụng tự làm?
12. Vì sao jobId riêng quan trọng khi dùng `LREM` làm ACK của List queue?
13. At-least-once có cho phép xử lý trùng không? Exactly-once effect cần điều kiện gì ở nguồn side effect?
14. Nếu producer timeout sau `XADD`, việc gửi lại với ID `*` có nguy cơ gì?
15. Khi các worker xử lý song song, thứ tự `XADD` có bảo đảm thứ tự hoàn thành không?
16. Khi nào nên dùng Sharded Pub/Sub thay vì global Pub/Sub trong Redis Cluster?
17. TTL trên key Stream có phải TTL cho từng entry không?
18. Vì sao Redis có AOF không biến Pub/Sub thành hàng đợi durable?
19. Với backlog tăng, nên đo gì trước khi tăng số worker hoặc trim Stream?
20. Trường hợp nào nên chọn một queue framework/broker chuyên dụng thay vì chỉ dùng Redis List/Streams?

## 26. Tổng kết

**Redis Pub/Sub** phục vụ thông báo trực tiếp cho những subscriber đang kết nối. Nó đơn giản, có khả năng fan-out tự nhiên, nhưng **at-most-once**, không lưu message, không có ACK và không replay cho subscriber offline.

**Redis Streams** lưu event thành các entry có ID, cho phép đọc lại lịch sử còn giữ và có **consumer group** để phân phối công việc. `XREADGROUP` ghi nhận pending, `XACK` xác nhận đã xử lý, `XPENDING` và `XAUTOCLAIM` hỗ trợ quan sát/khôi phục. Nhiều group có thể xử lý cùng một sự kiện độc lập. Khả năng này tạo nền cho **at-least-once**, không tự mang lại exactly-once, durability tuyệt đối hoặc retention vô hạn.

**Task queue bằng Redis List** gọn và dễ hiểu cho competing consumers. `BRPOP` trực tiếp có thể làm mất job khi worker chết; `BLMOVE` sang processing list giữ công việc để recovery, nhưng cần tự xây lease, retry, ACK, dead-letter và observability. Khi yêu cầu queue phức tạp, cân nhắc Streams group hoặc hệ thống queue/broker chuyên dụng.

Trong ứng dụng Java, hãy chọn công nghệ theo **fan-out hay chia việc, có cần replay hay không, cách ACK/retry, độ bền, thứ tự, quy mô và chi phí vận hành**. Với mọi thao tác có side effect quan trọng, phải thêm **idempotency**, kiểm tra kết quả chưa rõ khi timeout, retention và kế hoạch phục hồi. **Một message đến Redis không đồng nghĩa nghiệp vụ đã xử lý xong.**

### Tài liệu tham khảo

- Redis Docs — [Pub/Sub](https://redis.io/docs/latest/develop/pubsub/): delivery at-most-once, subscription, giới hạn subscriber.
- Redis Docs — [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/): ID, consumer group, pending, claim, retention.
- Redis Docs — [BLMOVE](https://redis.io/docs/latest/commands/blmove/): lệnh reliable List queue, tham số và timeout.
- Redis Docs — [XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/), [XACK](https://redis.io/docs/latest/commands/xack/), [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/).
- Redis Docs — [Redis streaming with Lettuce](https://redis.io/docs/latest/develop/use-cases/streaming/java-lettuce/): ví dụ consumer group, ACK, recovery và Java.
- Redis Docs — [Sharded Pub/Sub](https://redis.io/docs/latest/develop/pubsub/): cơ chế shard channels trong Redis Cluster.

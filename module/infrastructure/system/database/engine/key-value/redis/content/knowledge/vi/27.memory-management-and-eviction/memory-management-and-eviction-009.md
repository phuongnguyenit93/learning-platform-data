# Lazy freeing, UNLINK và giải phóng đối tượng lớn trong Redis

Redis lưu phần lớn dữ liệu làm việc trong RAM để phục vụ lệnh rất nhanh. Tuy nhiên, **xóa một key không chỉ là xóa tên key khỏi bảng tra cứu**: Redis còn phải giải phóng những vùng nhớ được cấp phát cho value, field, member, node của cấu trúc dữ liệu và các metadata liên quan. Với một String nhỏ, chi phí ấy thường không đáng kể; với một Hash có hàng triệu field, Set lớn hoặc Stream chứa nhiều entry, việc giải phóng có thể làm luồng xử lý lệnh bị chậm đáng kể nếu thực hiện đồng bộ.

Redis hỗ trợ **lazy freeing** để tách một phần công việc thu hồi bộ nhớ ra khỏi đường xử lý lệnh chính. Lệnh tiêu biểu là **`UNLINK`**: gỡ key ra khỏi keyspace ngay để lệnh đọc sau đó không còn tìm thấy key, còn phần giải phóng object có chi phí lớn có thể được đưa sang luồng nền. Đây là công cụ quan trọng khi làm mới cache, xóa dữ liệu theo tenant, dọn namespace và hạn chế độ trễ p99. Nhưng dùng `UNLINK` không đồng nghĩa RAM vật lý lập tức giảm, không loại bỏ giới hạn `maxmemory` và cũng không tạo một thao tác xóa phân tán nguyên tử giữa các shard của Redis Cluster.

Bài thuộc chương **Bộ nhớ và thu hồi** trong mô-đun Redis. Nội dung liên hệ mô hình String/Hash/Set/Sorted Set/Streams, TTL, eviction, RDB/AOF, replication, clustering, Java Lettuce và quan sát hiệu năng. Mục tiêu là biết **khi nào dùng `DEL`, khi nào dùng `UNLINK`, nên cấu hình lazy freeing ra sao và xác minh việc giải phóng bằng chỉ số nào**.

> **Lưu ý vận hành:** Tất cả ví dụ xóa, thay `CONFIG SET` và tạo dữ liệu lớn chỉ thực hiện trên Redis lab cô lập. Không dùng `FLUSHALL`, `FLUSHDB` hoặc quy trình quét/xóa hàng loạt trên Redis production hay môi trường chia sẻ khi chưa được phê duyệt. Các giá trị cấu hình mặc định có thể thay đổi theo Redis version hoặc nhà cung cấp managed Redis; luôn kiểm tra `CONFIG GET` thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **key biến mất khỏi keyspace** với **đối tượng trong RAM được giải phóng** và **RSS hệ điều hành giảm xuống**.
2. Giải thích vì sao `DEL` có thể tốn thời gian với object lớn, trong khi `UNLINK` ưu tiên tách đường xử lý xóa khỏi việc free bộ nhớ tốn kém.
3. Nêu vai trò của bộ đệm công việc và các luồng nền `BIO_LAZY_FREE`, đồng thời hiểu lazy freeing **không miễn phí về CPU/RAM**.
4. Sử dụng `UNLINK`, `EXISTS`, `MEMORY USAGE` và `INFO memory` để xác minh hành vi quan sát được.
5. Hiểu các cấu hình `lazyfree-lazy-user-del`, `lazyfree-lazy-server-del`, `lazyfree-lazy-expire`, `lazyfree-lazy-eviction`, `lazyfree-lazy-user-flush` và `replica-lazy-flush`.
6. Phân biệt xóa ứng dụng, hết hạn TTL, eviction do `maxmemory`, overwrite và xóa toàn keyspace.
7. Dùng `SCAN` cùng `UNLINK` theo batch giới hạn thay vì `KEYS *` và một đợt xóa quá lớn.
8. Đọc `lazyfree_pending_objects`, `used_memory`, `used_memory_rss`, fragmentation và eviction metrics đúng ngữ cảnh.
9. Nhận biết tình huống lazy freeing có thể làm memory tăng tạm thời hoặc làm CPU nền quá tải.
10. Thiết kế xử lý xóa dữ liệu lớn trong Redis Cluster, replication và môi trường có persistence.
11. Viết ví dụ Java Lettuce có xóa key bằng `UNLINK` và giám sát trạng thái thay vì đợi RSS giảm ngay.
12. Xây dựng kế hoạch thử nghiệm có latency, peak RAM và điều kiện dừng rõ ràng.

## 2. Vì sao xóa một key có thể đắt?

Một key Redis gồm ít nhất **tên key**, **value** và metadata cần thiết để quản lý object, TTL, kiểu dữ liệu, mã hóa bộ nhớ và các cấu trúc nội bộ.

Với một String nhỏ:

```text
demo:lazy:greeting  ->  "hello"
```

Redis có thể giải phóng các allocation rất nhanh khi xóa. Nhưng một Hash lớn có thể chứa nhiều field và value được cấp phát; một Sorted Set lớn có cấu trúc tra cứu và thứ tự; một Stream có nhiều node và entry. **Chi phí giải phóng không chỉ phụ thuộc số byte**, mà còn phụ thuộc **số allocation và cấu trúc dữ liệu nội bộ**.

### 2.1. Ví dụ hai key khác nhau rất nhiều

| Key | Kiểu dữ liệu | Nội dung | Nhận xét về việc free |
| --- | --- | --- | --- |
| `cache:flag:42` | String | `"1"` | Thường rất ít công việc |
| `cache:profile:42` | Hash | 8 field nhỏ | Tương đối nhẹ |
| `analytics:daily:2026-11-29` | Hash | Hàng trăm nghìn field | Có thể nhiều allocation |
| `followers:user42` | Set | Hàng triệu member | Có thể tốn CPU khi giải phóng |
| `rank:global` | Sorted Set | Hàng triệu member/score | Cấu trúc phức tạp |
| `events:tenant42` | Stream | Nhiều segment/entry | Phải giải phóng cấu trúc Stream |

**Không có ngưỡng “key lớn hơn 1 MB thì DEL chắc chắn chậm”** áp dụng cho mọi type. Một String lớn được lưu trong một số ít allocation có thể khác xa Hash cùng số byte nhưng hàng triệu field.

### 2.2. Chi phí latency hay chi phí tài nguyên?

Khi dùng `DEL`, công việc free lớn có thể diễn ra trên đường thực thi lệnh và kéo dài thời gian các client khác phải đợi. Khi dùng `UNLINK`, một phần công việc đó được chuyển sang nền; **tổng CPU tiêu thụ không tự biến mất** mà được dời tới thread và thời điểm khác.

Đây là tối ưu **độ trễ và cách phân bố công việc**, không phải thuật toán nén dữ liệu hoặc tăng dung lượng RAM.

## 3. Hai pha cần tách: unlink keyspace và free object

Hình dung một Redis node chứa một Hash lớn:

```mermaid
flowchart TD
    Client["Client gửi UNLINK bigHash"] --> Main["Luồng xử lý lệnh Redis"]
    Main --> Lookup["Tìm key trong keyspace"]
    Lookup --> Remove["Gỡ key khỏi dictionary / TTL metadata"]
    Remove --> Cost{"Chi phí free object đáng kể?"}
    Cost -->|"Không"| Inline["Giải phóng nhanh ngay"]
    Cost -->|"Có"| Queue["Đưa object vào hàng đợi lazyfree"]
    Queue --> BIO["BIO_LAZY_FREE thread"]
    BIO --> Free["Giải phóng allocations"]
    Remove --> Reply["Client nhận số key đã xóa"]
    Inline --> Reply
```

Nhìn từ ứng dụng:

- **Logical deletion:** key đã được gỡ khỏi keyspace của node, `GET`/`HGETALL`/`EXISTS` không còn truy cập dữ liệu cũ đó.
- **Physical object reclamation:** vùng nhớ cho object được giải phóng bởi allocator, có thể chạy sau phản hồi `UNLINK`.
- **Process RSS:** số trang nhớ vật lý gắn với tiến trình Redis theo hệ điều hành; không nhất thiết giảm cùng lúc với allocator được báo đã free.

### 3.1. Một key không thể đọc lại ngay khi UNLINK đã xóa nó

```bash
redis-cli SET demo:lazy:single value
redis-cli UNLINK demo:lazy:single
redis-cli EXISTS demo:lazy:single
```

Kết quả hợp lý:

```text
SET      -> OK
UNLINK   -> (integer) 1
EXISTS   -> (integer) 0
```

**`UNLINK` không có nghĩa “key vẫn tồn tại cho đến khi background thread xong”**. Key đã bị bỏ khỏi keyspace; phần có thể trì hoãn là chi phí giải phóng object.

### 3.2. Có thể free đồng bộ đối tượng nhỏ

Không phải mọi `UNLINK` đều phải tạo một job nền. Redis có thể giải phóng đồng bộ object có chi phí rất nhỏ, tránh overhead scheduling/background work không cần thiết. Quyết định này dựa trên ước lượng chi phí nội bộ, vốn phụ thuộc loại object, encoding, số allocation và phiên bản Redis.

**Không dùng số key/byte đơn lẻ để suy luận chắc chắn rằng một `UNLINK` sẽ được free ở background.**

## 4. DEL và UNLINK: giống nhau ở logic, khác nhau ở đường free

Hai lệnh đều xóa key khỏi keyspace, và đều trả **số key thực sự tồn tại đã được xóa**.

```bash
redis-cli SET demo:lazy:a A
redis-cli SET demo:lazy:b B

redis-cli DEL demo:lazy:a demo:lazy:missing
redis-cli UNLINK demo:lazy:b demo:lazy:missing
```

Kết quả dự kiến:

```text
DEL    -> 1
UNLINK -> 1
```

| Tiêu chí | `DEL` | `UNLINK` |
| --- | --- | --- |
| Xóa key ngay khỏi keyspace | Có | Có |
| Trả số key đã xóa | Có | Có |
| Chờ toàn bộ công việc free lớn trong lệnh | Có thể | Thường giảm bớt nhờ background free |
| Độ phức tạp free object | Có thể tăng theo kích thước/cấu trúc | Công việc nặng có thể dời ra nền |
| Phản hồi đồng nghĩa RSS giảm | **Không** | **Không** |
| Có thể xóa nhiều key một lệnh | Có | Có |
| Có đảm bảo toàn hệ thống không còn bản sao replica/client cache ngay | Không | Không |
| Có giữ lại bản ghi để khôi phục | Không | Không |

### 4.1. Độ phức tạp tính toán

Theo ngữ nghĩa Redis:

- `DEL` có thể cần công việc tỷ lệ với cấu trúc object được giải phóng, ví dụ số phần tử của List/Set/Hash/Sorted Set, với chi tiết phụ thuộc encoding.
- `UNLINK` gỡ mỗi key khỏi keyspace với chi phí ngắn trên đường lệnh, còn phần giải phóng tốn công có thể thực hiện bất đồng bộ.
- Tổng thời gian làm sạch RAM vẫn phụ thuộc số allocation/object mà Redis cần giải phóng; không thể nói chi phí tổng của `UNLINK` luôn là O(1).

**Phân biệt latency của command với tổng CPU cần giải phóng bộ nhớ.** Đó là điều quan trọng khi benchmark.

### 4.2. Trường hợp vẫn dùng DEL

`DEL` không phải lệnh “sai” hay đã lỗi thời. Nó phù hợp khi:

- Key nhỏ, số allocation ít, chi phí free không đáng kể.
- Bạn muốn hành vi đơn giản và đã đo `DEL` không ảnh hưởng tail latency.
- Đang vận hành một phiên bản/cấu hình mà đường free của `UNLINK` không đem lại lợi ích đáng kể.
- Workflow đã được kiểm chứng với `DEL` và không có nhu cầu thay đổi.

Ngược lại, với key lớn có nguy cơ gây spike latency, **`UNLINK` thường là ứng viên ưu tiên thử nghiệm**.

## 5. Vì sao UNLINK không phải phép giải phóng RAM tức thì?

Giả sử ứng dụng có Hash chiếm nhiều RAM. Sau `UNLINK`:

```text
T0   UNLINK demo:lazy:large-hash trả 1
T1   EXISTS demo:lazy:large-hash trả 0
T2   lazyfree_pending_objects có thể còn > 0
T3   Background thread hoàn thành free
T4   used_memory có thể giảm
T5   used_memory_rss có thể chưa giảm vì allocator giữ trang
```

Thứ tự thời điểm mang tính khái niệm. Việc tài khoản bộ nhớ được cập nhật và cách job được gom phụ thuộc Redis implementation; không xây hệ thống dựa vào một lịch hẹn chính xác giữa T2–T5.

### 5.1. `used_memory` và RSS phản ánh hai lớp khác nhau

- **`used_memory`:** lượng bộ nhớ Redis allocator báo đang sử dụng theo cách Redis thống kê.
- **`used_memory_rss`:** lượng resident memory của tiến trình Redis từ hệ điều hành.
- **`mem_fragmentation_ratio`:** chỉ số ước lượng phân mảnh/độ chênh, dễ bị ảnh hưởng bởi overhead và trạng thái allocator.
- **`allocator_allocated`, `allocator_active`, `allocator_resident`:** các lớp thông tin allocator có thể có theo build/version.
- **`lazyfree_pending_objects`:** số object còn trong backlog công việc lazy freeing ở thời điểm đo.

Khi object được free, Redis allocator có thể giữ các trang memory để tái sử dụng. Do đó **RSS không giảm ngay không đủ chứng minh `UNLINK` bị lỗi**.

### 5.2. `MEMORY USAGE` sau khi key biến mất

```bash
redis-cli MEMORY USAGE demo:lazy:large-hash
```

Nếu key không còn tồn tại, phản hồi sẽ là null. Điều này nói rằng **key không còn trong keyspace**, chứ không phải chứng nhận toàn bộ memory của tiến trình hoặc hệ điều hành đã được trả lại.

### 5.3. Không coi Redis free giống giải phóng disk

`UNLINK` không tự xóa file `dump.rdb` hay rewrite AOF ngay lập tức. Persistence được quản lý theo đường riêng; một RDB/AOF hiện có có thể vẫn chứa dữ liệu theo thời điểm ghi snapshot/log trước đó cho tới khi lifecycle persistence cập nhật.

Nếu bài toán là tuân thủ xóa dữ liệu nhạy cảm khỏi mọi bản sao/backup, **xóa key trên primary không tự hoàn thành toàn bộ quy trình data retention/purge**.

## 6. BIO_LAZY_FREE và thread nền

Redis sử dụng các **background I/O workers** cho một số tác vụ ngoài luồng lệnh chính. Lazy freeing có đường xử lý nền riêng, thường được gọi là **BIO_LAZY_FREE**, nhằm giải phóng object tốn kém mà không giữ main thread chờ toàn bộ việc free.

```mermaid
sequenceDiagram
    participant App as Java client
    participant Main as Redis command thread
    participant Queue as Lazyfree queue
    participant BIO as BIO_LAZY_FREE
    App->>Main: UNLINK key:large
    Main->>Main: Gỡ key khỏi keyspace
    Main->>Queue: Gửi object cần free
    Main-->>App: (integer) 1
    App->>Main: EXISTS key:large
    Main-->>App: (integer) 0
    Queue->>BIO: Chuyển job
    BIO->>BIO: Giải phóng allocations
    Note over BIO: RAM allocator/RSS có thể giảm sau
```

### 6.1. Lợi ích thực tế

- Giảm nguy cơ một lần xóa object rất lớn làm tăng **p99 latency** của các command khác.
- Hữu ích với cache theo tenant, session data nhiều field, kết quả batch lớn, Stream/Sorted Set hoặc dữ liệu nhập/xóa theo đợt.
- Giúp tách công việc free lớn khỏi thời gian phản hồi của lệnh xóa.

### 6.2. Giới hạn cần hiểu

- Thread nền cũng dùng **CPU** và cạnh tranh cache/memory bandwidth với main thread.
- Một queue lazyfree lớn có thể giữ nhiều object còn chờ free, khiến **RAM thực tế tăng tạm thời**.
- Một key có object lớn có thể tốn thời gian free dù main thread đã trả reply.
- Số thread, chính sách scheduling và cách Redis ước lượng free effort thay đổi theo phiên bản; không thiết kế SLA dựa vào số thread nội bộ cố định.
- **Không** thay thế kế hoạch limit, TTL, eviction, data modeling hay capacity.

### 6.3. Không có “async” cho mọi thứ

`UNLINK` **không** làm thao tác tìm key, xóa entry khỏi dictionary và phần metadata liên quan chạy hoàn toàn nền. Một phần công việc vẫn nằm trên đường command; đó là lý do batch nhiều key hoặc một lượng request UNLINK cực lớn vẫn có thể gây latency spike.

## 7. Redis ước lượng đối tượng cần lazy free như thế nào?

Redis có thể đánh giá **ước lượng số allocation** hoặc công việc free của value và quyết định:

- Free ngay vì object nhỏ.
- Đưa sang background vì object lớn/cấu trúc tốn công.

Một số implementation có ngưỡng nội bộ để tránh overhead thread khi chỉ có ít allocation. **Đây không phải tham số application được bảo đảm ổn định giữa phiên bản**. Nếu muốn biết một loại dữ liệu thực tế có hưởng lợi, hãy đo trên phiên bản Redis đã triển khai.

### 7.1. Số member không luôn bằng số allocation

Một Hash được lưu bằng encoding nén, một List dạng quicklist, một Set dạng cấu trúc khác nhau có thể có tỷ lệ allocation khác nhau. Vì thế:

```text
50.000 field trong một Hash
≠ 50.000 allocation chắc chắn cần free
```

Tương tự, một String rất lớn nhưng bố trí trong một allocation khác một Set gồm rất nhiều member nhỏ. Đừng thiết kế “khi `HLEN > 1000` thì dùng UNLINK, còn dưới đó DEL” như quy tắc tuyệt đối nếu chưa benchmark.

### 7.2. Dùng đo thực nghiệm thay suy luận chủ quan

Một thử nghiệm đúng phải giữ tương đương:

- Cùng data type và encoding.
- Cùng số phần tử và kích thước value.
- Cùng Redis version và allocator.
- Cùng tải nền.
- Cùng cách đo command latency, server CPU, peak RAM và pending lazyfree.

Nếu chỉ đo thời gian round-trip của `UNLINK` nhỏ hơn `DEL`, bạn **chưa đo được** chi phí tổng của việc free.

## 8. Cấu hình lazy freeing: nhiều nguồn xóa khác nhau

Các option `lazyfree-*` cho Redis biết khi nào nên ưu tiên đường lazy freeing cho những **nguồn xóa cụ thể**.

| Cấu hình | Kịch bản chính | Ý nghĩa |
| --- | --- | --- |
| `lazyfree-lazy-user-del` | Lệnh `DEL` do client gửi | Cho phép DEL theo đường xóa bất đồng bộ tương tự UNLINK khi phù hợp |
| `lazyfree-lazy-server-del` | Xóa object cũ ngầm do Redis xử lý, ví dụ overwrite | Giảm chi phí free trên server-side implicit deletions |
| `lazyfree-lazy-expire` | Key hết hạn TTL | Có thể đưa free object hết hạn sang nền |
| `lazyfree-lazy-eviction` | Key bị evict do maxmemory | Có thể đưa free object bị evict sang nền |
| `lazyfree-lazy-user-flush` | `FLUSHDB`/`FLUSHALL` không chỉ rõ SYNC/ASYNC | Ảnh hưởng hành vi mặc định của flush do user |
| `replica-lazy-flush` | Replica cần loại dataset cũ khi đồng bộ đầy đủ | Có thể dùng đường giải phóng nền trong các trường hợp được hỗ trợ |

**Đây không phải một công tắc “bật lazyfree cho mọi hoạt động”.** Một số lệnh như `UNLINK` và `FLUSHDB ASYNC` đã có ngữ nghĩa riêng, còn các option quyết định nguồn implicit delete hoặc hành vi mặc định cụ thể.

### 8.1. Xem cấu hình thực tế

```bash
redis-cli CONFIG GET lazyfree-lazy-user-del
redis-cli CONFIG GET lazyfree-lazy-server-del
redis-cli CONFIG GET lazyfree-lazy-expire
redis-cli CONFIG GET lazyfree-lazy-eviction
redis-cli CONFIG GET lazyfree-lazy-user-flush
redis-cli CONFIG GET replica-lazy-flush
```

Các cấu hình có thể bị chặn trên managed Redis hoặc bởi ACL. Một bản Redis hoặc dịch vụ không hỗ trợ option được nêu có thể trả lỗi; hãy **kiểm tra version** thay vì giả định mọi option đều có trên mọi instance.

### 8.2. Khi nào dùng `CONFIG SET`?

Chỉ thực hiện trên lab hoặc change window đã được phê duyệt:

```bash
redis-cli CONFIG SET lazyfree-lazy-user-del yes
redis-cli CONFIG GET lazyfree-lazy-user-del
```

Khi bật option này, client vẫn có thể gửi `DEL`, nhưng Redis có thể áp dụng cách xóa “lazy” theo cấu hình cho object phù hợp. Không khẳng định mọi DEL nhất thiết tạo một job background.

**Khác với `UNLINK`:** `UNLINK` biểu đạt rõ ý định xóa key theo hướng asynchronous freeing; bật `lazyfree-lazy-user-del` thay đổi hành vi mặc định khi **ứng dụng đang gửi DEL**.

### 8.3. Cấu hình runtime không chắc tồn tại qua restart

`CONFIG SET` thay đổi trạng thái đang chạy. Tùy cách triển khai Redis, thay đổi có thể phải được lưu bằng cấu hình khai báo/qua quản lý container, ConfigMap hoặc cơ chế tương đương.

Đừng bật option trong production một lần rồi giả định restart/rolling deployment vẫn giữ. Đồng thời, `CONFIG REWRITE` chỉ dùng khi file config và quyền ghi được quản lý phù hợp, không phải lệnh cần thiết cho bài lab.

## 9. Xóa ngầm khi overwrite: lazyfree-lazy-server-del

Một thao tác ghi có thể **thay thế** object cũ bằng object mới. Ví dụ:

```bash
redis-cli HSET demo:lazy:profile:42 name Linh tier gold
redis-cli SET demo:lazy:profile:42 "replaced"
```

Nếu Redis cho phép overwrite key với kiểu/value mới, object Hash cũ cần được giải phóng. Cấu hình `lazyfree-lazy-server-del` có thể ảnh hưởng đường giải phóng ở những trường hợp **server-side implicit deletion** được hỗ trợ.

Điểm cần phân biệt:

- `UNLINK`: ứng dụng chủ động yêu cầu xóa key.
- `DEL`: ứng dụng chủ động yêu cầu xóa key, có thể chịu `lazyfree-lazy-user-del`.
- **Overwrite**: Redis cần xử lý object cũ dù application không gọi DEL/UNLINK.
- `EXPIRE`: key hết hạn do thời gian, không phải overwrite.
- **Eviction**: Redis chọn key để loại theo chính sách bộ nhớ.

### 9.1. Đừng suy rằng mọi update field đều xóa toàn object

`HSET` một field của Hash thường cập nhật value/field trong cùng object; `SET` lên một Hash key thay toàn key là tình huống khác. Mỗi lệnh có logic cấp phát/giải phóng riêng, không nhất thiết chịu mọi config lazyfree giống nhau.

**Không** cố tạo một key mới dưới cùng tên mỗi lần chỉ vì muốn kích hoạt lazyfree; cách này có thể gây memory peak, invalidation và thay đổi TTL ngoài ý muốn.

## 10. TTL expiration và lazyfree-lazy-expire

Redis loại key hết hạn bằng các cơ chế expiration, gồm kiểm tra khi truy cập và quá trình chủ động quét/thu hồi key hết hạn. Khi một **key lớn** hết hạn, công việc giải phóng nó có thể gây độ trễ nếu thực hiện đồng bộ.

`lazyfree-lazy-expire yes` cho phép Redis dùng đường lazy freeing cho những object bị xóa vì hết hạn, khi phù hợp.

### 10.1. TTL vẫn quyết định thời điểm key không còn hợp lệ

```bash
redis-cli SET demo:lazy:session "token" EX 10
redis-cli TTL demo:lazy:session
```

Sau khi hết TTL, key không được trả như giá trị còn hợp lệ. Nhưng điều đó không có nghĩa Redis luôn đã giải phóng mọi page RSS của key vào đúng mili giây TTL = 0.

### 10.2. Phân biệt ba thời điểm

1. **Deadline TTL** theo metadata của key.
2. **Thời điểm Redis nhận ra/loại key** bằng passive hoặc active expiration.
3. **Thời điểm allocations được free và allocator/RSS phản ánh thay đổi**.

Bật lazyfree chỉ tác động phần giải phóng có thể trì hoãn, **không biến expiration thành hệ thống scheduler chính xác đến từng mili giây**.

### 10.3. Không thay mô hình TTL bằng background deletion

Nếu cache lớn hết hạn đồng loạt, hệ thống có thể gặp:

- Nhiều cache miss cùng lúc.
- Tải rebuild đổ xuống database.
- Nhiều object cần free.
- Nhiều key được tạo mới trong khi object cũ còn chờ giải phóng.

Lazyfree giảm một phần chi phí free trên luồng lệnh, nhưng **không giải quyết cache stampede hay tăng tải nguồn**. Cần TTL jitter, single-flight/locking hợp lý và giới hạn concurrency.

## 11. Eviction và lazyfree-lazy-eviction

**Eviction** là Redis tự loại key để tuân thủ `maxmemory` theo `maxmemory-policy`. Không phải mọi key bị xóa do TTL đều là eviction, và không phải mọi `UNLINK` đều là eviction.

Ví dụ cấu hình lab:

```bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
```

Các nhóm chính sách phổ biến:

- `noeviction`: khi memory limit bị chạm, những thao tác cần thêm bộ nhớ có thể bị từ chối.
- `allkeys-lru`, `allkeys-lfu`, `allkeys-random`: chọn key trong phạm vi toàn keyspace theo ước lượng/chiến lược tương ứng.
- `volatile-lru`, `volatile-lfu`, `volatile-random`, `volatile-ttl`: chỉ xét key có TTL theo chính sách.
- Các policy có cách đánh đổi hit rate và độ ổn định khác nhau, không có một policy tốt nhất cho mọi workload.

### 11.1. Khi bật lazyfree-lazy-eviction

`lazyfree-lazy-eviction yes` có thể chuyển việc giải phóng object bị evict sang background, giảm tác động của một số thao tác thu hồi object lớn lên main thread.

Tuy nhiên, **eviction đang xảy ra vì Redis cần có bộ nhớ**. Nếu chỉ gỡ key khỏi keyspace mà bytes còn chờ free, memory có thể tiếp tục cao hoặc tạm thời vượt mục tiêu trong lúc background thread xử lý.

Kết quả có thể là:

- `evicted_keys` tăng, nhưng `used_memory` chưa giảm tương ứng ngay.
- `lazyfree_pending_objects` tăng.
- Áp lực memory/allocator/RSS vẫn lớn, đặc biệt khi ghi nhanh.
- Những command cần thêm RAM vẫn có thể lỗi hoặc latency cao theo chính sách và trạng thái thực.

### 11.2. Đừng dùng lazy eviction để chữa maxmemory cấu hình quá nhỏ

Nếu dataset làm việc bình thường đã lớn hơn RAM khả dụng, lazyfree không tạo ra bộ nhớ mới. Cần điều chỉnh:

- Dung lượng dữ liệu/TTL/định dạng key.
- Chính sách cache và chiến lược loại dữ liệu.
- Phân phối shard/hot keys trong Redis Cluster.
- `maxmemory` so với RAM hệ điều hành và overhead/replication/persistence.
- Resource headroom cho fork, COW, buffer và background free.

**Chỉ tăng `maxmemory` hay bật lazyfree** mà không tính headroom vật lý có thể làm OOM-killer can thiệp vào tiến trình.

## 12. FLUSHDB/FLUSHALL ASYNC: xóa toàn keyspace theo hai tầng

Redis hỗ trợ `FLUSHDB` và `FLUSHALL` với các lựa chọn như `SYNC` và `ASYNC` trên những phiên bản hỗ trợ.

```redis
FLUSHDB ASYNC
FLUSHDB SYNC
FLUSHALL ASYNC
FLUSHALL SYNC
```

**Đây là các lệnh phá hủy dữ liệu.** Không thực hiện trên môi trường dùng chung chỉ để kiểm tra lazy freeing.

### 12.1. `FLUSHDB ASYNC` hoạt động ở mức logical keyspace

Khi bắt đầu flush bất đồng bộ, Redis có thể tách cấu trúc keyspace cũ để các key đó **không còn truy cập được theo database**, rồi background thread giải phóng dữ liệu cũ. Tức là client có thể bắt đầu sử dụng database mới trong khi old allocations vẫn còn chờ free.

Một điểm quan trọng được Redis nêu cho asynchronous flushing: **các key mới được tạo sau thời điểm bắt đầu flush không bị xóa bởi chính đợt flush cũ đó**.

### 12.2. FLUSHDB khác FLUSHALL

- `FLUSHDB`: xóa database được chọn.
- `FLUSHALL`: xóa mọi database của instance.
- Redis Cluster chỉ dùng database 0, và một `FLUSHDB` chạy trên một node **không phải thao tác “xóa toàn cluster” có transaction toàn cục**.
- Những command này **không thay retention/backup/compliance workflow**.

### 12.3. `lazyfree-lazy-user-flush`

Cấu hình này ảnh hưởng hành vi mặc định của `FLUSHDB`/`FLUSHALL` **khi không chỉ rõ `ASYNC` hay `SYNC`**. Đừng dựa vào giá trị mặc định giả định trên một phiên bản hoặc managed service khác:

```bash
redis-cli CONFIG GET lazyfree-lazy-user-flush
```

Trong automation thật, nên chọn rõ sync/async nếu Redis version hỗ trợ và cách thức xóa đã được chấp thuận, tránh thay đổi ngữ nghĩa do môi trường khác cấu hình.

## 13. Replica và replica-lazy-flush trong full synchronization

Khi replica phải **đồng bộ đầy đủ** từ primary, nó có thể cần loại bỏ dataset trước đó rồi nạp snapshot RDB mới. Với dataset lớn, việc free các object cũ có thể tạo chi phí đáng kể.

Cấu hình `replica-lazy-flush` (tên trường hợp dùng trong Redis) ảnh hưởng cách replica giải phóng dữ liệu cũ trong những đường full synchronization được hỗ trợ.

### 13.1. Không nhầm với replication backlog

- **Replication backlog:** giữ phần recent replication stream trên primary để có cơ hội partial resync sau outage.
- **replica-lazy-flush:** liên quan cách giải phóng dataset cũ khi replica full sync.
- **UNLINK:** lệnh ứng dụng chủ động xóa một hoặc nhiều key.
- **FLUSHDB ASYNC:** xóa logical keyspace của một Redis database trên một instance.

Backlog nhỏ làm replica dễ phải full sync; `replica-lazy-flush` có thể ảnh hưởng chi phí loại dataset cũ **khi full sync xảy ra**, nhưng không sửa được nguyên nhân backlog thiếu.

### 13.2. Memory peak lúc full sync

Một replica đang nạp RDB mới có thể cần memory cho snapshot mới trong lúc object cũ còn được giữ để lazy free. Do đó phải tính headroom cho:

- Dataset cũ chờ free.
- Dữ liệu/snapshot mới được nạp.
- Replication buffers.
- Cấu trúc quản lý keyspace.
- RSS/allocator chưa hoàn trả trang.
- AOF/RDB/persistence, nếu cấu hình có áp lực bổ sung.

Đừng bật replica-lazy-flush trên một replica đã sát giới hạn RAM rồi giả định nó sẽ dùng ít bộ nhớ hơn ở mọi thời điểm.

## 14. Xóa theo namespace: SCAN kết hợp UNLINK, không dùng KEYS *

Một yêu cầu vận hành hay gặp là: “Xóa tất cả cache có prefix `demo:lazy:report:`”. Cách sai dễ thấy:

```redis
KEYS demo:lazy:report:*
```

`KEYS` phải duyệt keyspace theo cách có thể gây tác động đáng kể khi key nhiều và đưa toàn bộ danh sách key về client. Đây không phải công cụ thích hợp cho cleanup production.

### 14.1. Dùng SCAN theo batch

```bash
redis-cli SCAN 0 MATCH 'demo:lazy:report:*' COUNT 100
```

Trả một **cursor mới** và một nhóm key, không bảo đảm đúng 100 key. Tăng `COUNT` chỉ là gợi ý về lượng công việc, không phải page size tuyệt đối.

Lặp với cursor cho tới khi nhận lại cursor `0`. Ứng dụng cần hiểu:

- Một vòng SCAN hoàn chỉnh có thể trả một key nhiều lần.
- Những key thêm/xóa trong lúc scan tạo ra tình huống nhất quán đặc thù; SCAN không là snapshot cố định.
- Pattern có thể match key được tạo mới sau khi cleanup bắt đầu, nên cần chiến lược generation/prefix swap nếu muốn xóa theo “đợt dữ liệu cũ”.
- Đừng giữ mọi key trong một danh sách Java khổng lồ trước khi xóa.

### 14.2. Dọn một nhóm key cụ thể bằng UNLINK

```bash
redis-cli UNLINK \
  demo:lazy:report:2026-11-25 \
  demo:lazy:report:2026-11-26 \
  demo:lazy:report:2026-11-27
```

Đây chỉ là ví dụ tên key đã xác định. Để tự động hóa một namespace lớn:

1. SCAN lấy một nhóm key (ví dụ tối đa vài trăm key ứng viên).
2. Validate prefix hoặc metadata để tránh xóa nhầm.
3. UNLINK nhóm đó theo giới hạn count và bytes dự kiến.
4. Quan sát latency, pending free, memory và error.
5. Throttle nếu Redis/Java chịu tải cao.
6. Tiếp tục tới khi hết cursor; có thể scan lần kiểm tra bổ sung.
7. Nếu có nhiều writer, dùng namespace có generation hoặc cơ chế phối hợp để không xóa dữ liệu vừa tạo của thế hệ mới.

Không đưa arbitrary key từ nguồn không tin cậy vào command xóa mà không kiểm tra quyền/tenant.

### 14.3. Một ví dụ Java SCAN cần quản lý cursor

Nếu viết worker Java, nên dùng API scan có trả cursor và giữ vòng lặp theo từng node. Đừng sử dụng `SCAN 0` lặp đi lặp lại mà không cập nhật cursor; cách đó sẽ quét mãi page đầu.

Với Redis Cluster, phải **SCAN từng primary** hoặc dùng Cluster client/công cụ hỗ trợ quét các node phù hợp. SCAN trên một node không tự tìm hết key ở tất cả shard.

## 15. Xóa hàng loạt có an toàn không khi dùng UNLINK?

`UNLINK` giúp giảm free time trên luồng lệnh, nhưng **một command có hàng trăm nghìn tên key** vẫn cần:

- Parse command và tra cứu từng key.
- Gỡ entry khỏi keyspace.
- Xử lý replication/AOF/notifications phù hợp.
- Trả response cho command.
- Đẩy các object cần free vào job queue.

Vì thế “dùng UNLINK” không đồng nghĩa “có thể xóa vô hạn không ảnh hưởng latency”.

### 15.1. Giới hạn batch dựa trên số lượng và byte

Các ngưỡng vận hành gợi ý, cần thử nghiệm:

```text
maxKeysPerBatch
maxEstimatedBytesToDelete
maxConcurrentBatches
maxLazyfreePendingObjects
maxP99Latency
maxAllowedRSS
```

Nếu pending free hoặc RSS tăng nhanh, giảm tốc producer để background worker xử lý dần. Không có con số batch size chung cho mọi encoding và loại key.

### 15.2. Không tạo job frees nhanh hơn khả năng xử lý nền

Nếu mỗi giây ứng dụng tạo nhiều object lớn rồi UNLINK chúng, Redis có thể bị “đốt” CPU cho cả tạo mới và free. Background thread chỉ dịch chuyển thời gian free, không xóa chi phí.

Cần giảm **churn** của dữ liệu, thiết kế TTL hợp lý, dùng incremental updates hoặc reuse một phần cấu trúc nếu phù hợp nghiệp vụ.

## 16. Quan sát: INFO memory, MEMORY STATS và latency

Trên Redis lab:

```bash
redis-cli INFO memory
redis-cli INFO stats
redis-cli MEMORY STATS
redis-cli MEMORY DOCTOR
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

### 16.1. Metric chính cần ghi

| Metric / nhóm | Ý nghĩa | Điều không thể suy ra |
| --- | --- | --- |
| `used_memory` | Bộ nhớ allocator Redis đang tính | Tổng RSS lập tức bằng số này |
| `used_memory_rss` | Resident memory tiến trình | Mọi byte đang thuộc key còn truy cập |
| `lazyfree_pending_objects` | Công việc object lazyfree đang chờ tại thời điểm đo | Chính xác số byte còn phải free |
| `used_memory_dataset` | Phần bộ nhớ dataset theo cách Redis thống kê | Tổng application payload bytes trên mạng |
| `used_memory_overhead` | Overhead metadata/structures | Toàn bộ memory OS ngoài Redis |
| `mem_fragmentation_ratio` | Gợi ý phân mảnh/chênh lệch | Có lỗi memory leak chỉ từ một mẫu |
| `allocator_active`/`allocator_resident` | Thông tin allocator khi được expose | RSS phải xuống ngay khi object free |
| `evicted_keys` | Tổng số key bị eviction theo thống kê | Có bao nhiêu key vừa UNLINK |
| `expired_keys` | Tổng số key bị expiration | Số key đang chờ free |
| `keyspace_hits` / `keyspace_misses` | Hiệu quả lookup cache theo thống kê | Tất cả cache hit/miss của Java local cache |
| `total_error_replies` | Một chỉ số reply lỗi theo version | Chắc chắn do memory pressure |

`lazyfree_pending_objects` có thể thay đổi nhanh; một giá trị bằng 0 tại thời điểm đọc **không chứng minh Redis chưa bao giờ xếp job free nền**. Đo theo thời gian và kết hợp `used_memory`, CPU và latency.

### 16.2. SLOWLOG không cho biết toàn bộ chi phí free nền

`SLOWLOG` ghi các command được Redis xử lý chậm theo ngưỡng cấu hình, không đo trọn network round-trip. Với `UNLINK`, command có thể trả nhanh dù thread nền vẫn đang free object.

Do đó cần:

- Command latency từ Java và Redis.
- Pending lazyfree count.
- CPU system/process.
- Used memory và RSS.
- Application p95/p99.
- GC, network hoặc client timeouts nếu có.

### 16.3. Thời gian thực và đường đi của bộ nhớ

```mermaid
flowchart LR
    Delete["UNLINK xóa logical key"] --> Pending["Pending lazyfree tăng<br/>nếu có job nền"]
    Pending --> Freed["Allocator free hoàn tất"]
    Freed --> Reuse["Pages có thể được Redis tái sử dụng"]
    Reuse --> RSS["RSS có thể giảm hoặc giữ cao"]
```

Nếu Redis vẫn giữ memory pages để phục vụ lượt cấp phát sau, `used_memory_rss` có thể không giảm. Cần phân biệt **memory leak thật**, **allocator fragmentation** và **pages còn resident để tái sử dụng**.

## 17. MEMORY USAGE và big key: xác định đối tượng cần tối ưu

Để tìm object gây memory/latency lớn, dùng kết hợp:

```bash
redis-cli TYPE demo:lazy:large-hash
redis-cli HLEN demo:lazy:large-hash
redis-cli MEMORY USAGE demo:lazy:large-hash
redis-cli OBJECT ENCODING demo:lazy:large-hash
```

Với Set/List/Sorted Set/Stream có thể dùng `SCARD`, `LLEN`, `ZCARD`, `XLEN` để biết số phần tử; **không** có nghĩa số phần tử trực tiếp quy ra bytes.

### 17.1. `MEMORY USAGE` có thể lấy mẫu

Đối với aggregate types, Redis có thể sử dụng sampling để ước lượng memory usage cho nested structures; có tùy chọn `SAMPLES` theo phiên bản:

```bash
redis-cli MEMORY USAGE demo:lazy:large-hash SAMPLES 0
```

`SAMPLES 0` có thể yêu cầu khảo sát đầy đủ theo ngữ nghĩa Redis, làm lệnh tốn chi phí trên key rất lớn. **Không chạy bừa trên production**. Nếu cần điều tra, giới hạn key và chấp nhận chi phí, hoặc dùng sampling mặc định để giảm tác động.

### 17.2. Quét big keys có kiểm soát

`redis-cli --bigkeys` có thể giúp khảo sát những key lớn theo phương pháp SCAN, nhưng vẫn tạo tải duyệt keyspace và command kiểm tra trên node. Với Cluster, phải xem topology và quét từng primary phù hợp. Dùng trong maintenance window hoặc môi trường lab có tải được kiểm soát.

Một điều cần tách: **big key** có thể gây vấn đề khi đọc/serialize (`HGETALL` lớn), ngay cả khi xóa bằng `UNLINK` rất nhanh. UNLINK không làm các command khác trên key lớn trở nên nhẹ hơn.

## 18. Lab Docker: so sánh DEL và UNLINK theo đúng ngữ nghĩa

Lab dùng một container Redis riêng, image `redis:7.4` làm ví dụ. Không bật persistence để dễ dọn dữ liệu; các kết quả đo phụ thuộc máy/Redis version.

### Bước 1. Chạy Redis lab cô lập

```bash
docker run -d --name redis-lazy-lab \
  -p 127.0.0.1:6391:6379 \
  redis:7.4 redis-server --save "" --appendonly no
```

Trên máy Windows có thể chạy lệnh Docker tương đương trong terminal phù hợp; cú pháp nhiều dòng với `\` minh họa Bash.

### Bước 2. Chuẩn bị key nhỏ

```bash
docker exec redis-lazy-lab redis-cli SET demo:lazy:small hello
docker exec redis-lazy-lab redis-cli DEL demo:lazy:small
docker exec redis-lazy-lab redis-cli EXISTS demo:lazy:small
```

Kỳ vọng `DEL` trả 1 và `EXISTS` trả 0.

### Bước 3. Tạo một Hash tương đối lớn trong lab

Để không cần thêm file, có thể dùng một script Lua **hữu hạn, chỉ 5.000 field** trên Redis lab:

```bash
docker exec redis-lazy-lab redis-cli EVAL \
  "for i=1,5000 do redis.call('HSET',KEYS[1],'field:'..i,'value:'..i) end; return redis.call('HLEN',KEYS[1])" \
  1 demo:lazy:large-hash
```

Kỳ vọng `HLEN` là 5000. Script chạy trên luồng Redis và cần xử lý 5000 lệnh `HSET`, nên **chỉ chạy trong container lab**, không dùng để xây dataset production bằng Lua loop dài.

### Bước 4. Đo memory trước khi xóa

```bash
docker exec redis-lazy-lab redis-cli MEMORY USAGE demo:lazy:large-hash
docker exec redis-lazy-lab redis-cli INFO memory
docker exec redis-lazy-lab redis-cli HLEN demo:lazy:large-hash
```

Ghi lại `used_memory`, `used_memory_rss`, `lazyfree_pending_objects`. Với object 5000 field trên máy nhanh, pending có thể trở về 0 trước khi bạn kịp đọc; **đừng dùng pending = 0 làm bằng chứng lazyfree không chạy**.

### Bước 5. Dùng UNLINK

```bash
docker exec redis-lazy-lab redis-cli UNLINK demo:lazy:large-hash
docker exec redis-lazy-lab redis-cli EXISTS demo:lazy:large-hash
docker exec redis-lazy-lab redis-cli INFO memory
```

Kỳ vọng `UNLINK` trả 1, `EXISTS` trả 0. `used_memory` có thể giảm sau khi background free hoàn tất; RSS có thể giảm chậm hoặc hầu như không đổi.

### Bước 6. Đối chứng DEL

Tạo lại một Hash cùng cấu trúc:

```bash
docker exec redis-lazy-lab redis-cli EVAL \
  "for i=1,5000 do redis.call('HSET',KEYS[1],'field:'..i,'value:'..i) end; return redis.call('HLEN',KEYS[1])" \
  1 demo:lazy:large-hash

docker exec redis-lazy-lab redis-cli DEL demo:lazy:large-hash
docker exec redis-lazy-lab redis-cli INFO memory
```

**Không kết luận từ hai lần command latency trên CLI**. Để benchmark đúng, lặp nhiều vòng với dataset tương đương, khống chế tải nền và đo p50/p95/p99 cùng peak RSS/pending objects. Lệnh EVAL tạo dữ liệu cũng gây tải, nên tách giai đoạn tạo/ổn định khỏi giai đoạn đo xóa.

### Bước 7. Dọn lab

```bash
docker rm -f redis-lazy-lab
```

Chỉ xóa container lab do bạn tạo; tránh xóa container khác cùng tên nếu đang được sử dụng bởi service nào đó.

## 19. Thí nghiệm mở rộng: thay cấu hình lazyfree trong lab

Với container lab đang chạy, có thể thử:

```bash
docker exec redis-lazy-lab redis-cli CONFIG GET lazyfree-lazy-user-del
docker exec redis-lazy-lab redis-cli CONFIG SET lazyfree-lazy-user-del yes
docker exec redis-lazy-lab redis-cli CONFIG GET lazyfree-lazy-user-del
```

Sau đó tạo một Hash tương đương và dùng `DEL` thay `UNLINK`. Đo:

1. Thời gian command trả lời.
2. `lazyfree_pending_objects` theo nhiều mẫu liên tục.
3. `used_memory` sau khi toàn bộ free hoàn tất.
4. Peak RSS, CPU và latency của các lệnh `PING`/`GET` chạy song song.
5. Tổng thời gian từ bắt đầu xóa tới khi memory ổn định.

**Quan trọng:** bật `lazyfree-lazy-user-del yes` không thay tính đúng đắn xóa key khỏi keyspace, nhưng đổi cách Redis tổ chức công việc free cho object được hỗ trợ. Kết quả sẽ rất khác nếu dùng String nhỏ thay vì Hash/Set lớn.

Để xem các option khác trong lab:

```bash
docker exec redis-lazy-lab redis-cli CONFIG GET 'lazyfree-*'
docker exec redis-lazy-lab redis-cli CONFIG GET replica-lazy-flush
```

Không bật tất cả option cùng lúc chỉ để “thấy nhanh hơn”. Muốn phân tích tác động, **thay một biến một lần**, ghi số đo và so với baseline.

## 20. Java Lettuce: xóa cache lớn an toàn và đọc trạng thái

Ví dụ Java 17/Lettuce (API Redis standalone) cho thấy `UNLINK` trả **số key đã được gỡ**, chứ không phải số bytes đã giải phóng. Chương trình dùng connection bình thường, không cần chạy Redis-specific script.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisLazyFreeExample {
    public static void main(String[] args) {
        RedisClient client =
                RedisClient.create("redis://127.0.0.1:6391");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String key = "demo:lazy:java:large-profile";

            // Chỉ dùng key demo của ứng dụng; không xóa namespace lạ.
            redis.hset(key, "name", "Linh");
            redis.hset(key, "tier", "gold");

            Long removed = redis.unlink(key);
            System.out.println("Keys logically removed = " + removed);

            Long exists = redis.exists(key);
            System.out.println("Key still exists = " + exists);

            // Quan sát memory ở server, không dùng RSS để quyết định
            // rằng UNLINK chưa hoàn thành phần xóa logical key.
            String memoryInfo = redis.info("memory");
            System.out.println(memoryInfo);
        } finally {
            client.shutdown();
        }
    }
}
```

**Điều cần nhớ:**

- `redis.unlink(key)` là command xóa key trong Redis, còn `redis.del(key)` là command DEL.
- Số `removed` là **số key thực sự bị xóa**, không phải số object vẫn đang pending.
- `exists(key) == 0` chứng minh key không còn truy cập được ở node đang hỏi theo trạng thái tại thời điểm đo.
- `INFO memory` có thể có nhiều metric/version-specific fields; ở production cần parse có kiểm tra và sử dụng hệ thống metrics tập trung.
- Với Redis Cluster, dùng `RedisClusterClient` để route theo slot, không dùng một endpoint standalone cố định và mong nó tự xóa toàn cluster.
- Nếu một request timeout sau UNLINK, có thể key đã xóa; retry xóa cùng key nhìn chung idempotent về trạng thái không tồn tại, **nhưng một writer khác có thể đã tạo lại key** dưới cùng tên.

### 20.1. Khi xử lý nhiều key trong Java

Lặp hàng triệu lần gọi `redis.unlink` đồng bộ một key/lần có thể tốn nhiều round-trip. Có thể:

- Gộp một số key theo batch **trong giới hạn cùng slot** nếu dùng Redis Cluster.
- Dùng async/pipeline cho những lệnh UNLINK độc lập, quản lý backpressure.
- SCAN theo cursor để lấy key, tránh nạp mọi key vào RAM JVM.
- Giới hạn số key/estimated bytes và theo dõi pending free sau mỗi batch.
- Không retry mù một đợt xóa namespace khi có writer đang tạo dữ liệu mới.

**Không nhầm Lettuce async API với server lazyfree:** gửi command theo nonblocking Java chỉ giải quyết **thread của Java**, còn `UNLINK`/`DEL` và `lazyfree-*` mới quyết định Redis free object trên đường nào.

## 21. Redis Cluster, replication và tính đúng đắn khi UNLINK

### 21.1. Nhiều key khác hash slot

Một `UNLINK key1 key2` gửi nguyên gốc tới Redis Cluster phải tuân thủ quy tắc nhiều key cùng slot, tương tự nhiều multi-key command khác.

Ví dụ key có cùng tag:

```text
cache:{user42}:profile
cache:{user42}:permissions
```

Hai key này cùng slot, nên có thể được xóa trong một command UNLINK trên primary sở hữu slot (khi topology ổn định). Nhưng:

```text
cache:{user42}:profile
cache:{user99}:profile
```

thường nằm ở slot khác nhau; một command nhiều key qua Cluster có thể gặp `CROSSSLOT`. Khi đó dùng Cluster-aware client để gửi **những command riêng** tới từng key/slot, không cố chuyển mọi key sang cùng hash tag global.

### 21.2. Một UNLINK trên primary không đồng nghĩa replica đọc đã hội tụ

Redis replication thường bất đồng bộ. Sau khi primary đã xóa key và trả phản hồi, một replica có thể chưa nhận/applied thay đổi tương ứng.

Nếu ứng dụng lập tức đọc từ replica, nó có thể **tạm thấy key cũ**. Cần route những thao tác cần consistency mạnh tới primary hoặc dùng cơ chế version/WAIT/read routing phù hợp, không dựa vào việc sử dụng `UNLINK` thay `DEL`.

### 21.3. UNLINK không thay ACL hoặc phạm vi tenant

Một client chỉ nên được phép xóa key thuộc đúng namespace. Redis ACL có thể giới hạn command/key patterns phù hợp triển khai; tầng ứng dụng vẫn phải validate tenant và user authorization.

Đừng cho người dùng cuối truyền một pattern tự do rồi chạy `SCAN + UNLINK` trên tất cả primary; lỗi namespace có thể xóa dữ liệu của tenant khác.

## 22. Race condition: xóa cache rồi một writer khác tạo lại key

Giả sử luồng A muốn dọn cache cũ, trong khi luồng B đang xây cache mới:

```mermaid
sequenceDiagram
    participant A as Cleanup
    participant R as Redis
    participant B as Cache writer
    A->>R: SCAN tìm cache:report:42
    B->>R: SET cache:report:42 new-value
    A->>R: UNLINK cache:report:42
    R-->>A: 1
    Note over R: Giá trị mới cũng bị xóa, dù tên key được scan lúc cũ
```

`UNLINK` không hiểu một key đã được tái tạo từ lúc `SCAN` trả tên. Xóa theo tên key là xóa **object hiện tại dưới tên ấy**, không phải xóa đúng “phiên bản object từng được scan”.

### 22.1. Namespace có generation

Một cách thiết kế:

```text
cache:report:v41:...
cache:report:v42:...
```

Ứng dụng chuyển đọc/ghi sang `v42`, rồi cleanup chỉ quét và UNLINK `v41`. Cách này tránh cleanup cũ xóa nhầm key thuộc thế hệ mới, với điều kiện version/generation được quản lý chặt.

### 22.2. Xóa có điều kiện theo version

Nếu business logic bắt buộc “xóa chỉ khi version còn là 41”, **UNLINK riêng lẻ không có tùy chọn compare-and-delete**. Có thể dùng Lua/Redis Function hoặc transaction với optimistic check trên cùng key/slot, nhưng cần cân nhắc free object và retry.

Ví dụ minh họa:

```lua
local value = redis.call('GET', KEYS[1])

if value == ARGV[1] then
    -- Redis có thể cho phép UNLINK trong script trên phiên bản phù hợp.
    return redis.call('UNLINK', KEYS[1])
end

return 0
```

Đoạn script so sánh **toàn bộ String value**, không phù hợp mặc định với Hash/JSON hoặc object lớn cần version riêng. Dùng một field version hoặc key metadata riêng có điều kiện và cùng slot khi cần mở rộng.

**Một race khác:** client đã đọc một bản cũ trước khi UNLINK, sau đó ghi lại giá trị cũ. Để tránh stale cache repopulation, cần generation/version/fencing ở đường ghi, không chỉ xóa key nhanh.

## 23. COW, persistence và giới hạn của lazy freeing

Khi Redis tạo RDB hoặc tiến hành AOF rewrite bằng child process, hệ điều hành có thể dùng **copy-on-write (COW)**. Hoạt động ghi/xóa/tái phân bổ bộ nhớ trong parent có thể làm số trang bị copy tăng, dẫn tới peak RSS cao trong một khoảng.

### 23.1. Xóa lớn không tự là cách giải cứu RAM trước fork

Một plan sai:

```text
UNLINK 10 GiB cache
ngay lập tức chạy BGSAVE
giả định RSS đã giảm đủ 10 GiB
```

Thực tế object có thể còn chờ free, allocator có thể giữ resident pages, và fork/COW có thể làm memory peak thêm. Cần quan sát cả `lazyfree_pending_objects`, RSS, COW metrics và thời gian background free trước khi chạy tác vụ memory-intensive kế tiếp.

### 23.2. Async freeing có thể đổi thời điểm chi phí, không đổi RPO

`UNLINK` là thao tác **xóa logic key** và sẽ tham gia đường persistence/replication theo ngữ nghĩa Redis, nhưng nó không bảo đảm dữ liệu xóa đã fsync bền vào disk tại thời điểm trả reply.

Một crash/failover trước khi các tiến trình liên quan hội tụ có thể ảnh hưởng trạng thái dữ liệu theo chính sách persistence/replication. Đừng nhầm **background free memory** với **durability của thao tác xóa**.

### 23.3. Không xóa dữ liệu khỏi backup

Xóa bằng `UNLINK` trên primary không tự xóa dữ liệu khỏi RDB backup cũ, snapshot của cloud provider, bản sao lưu ngoài hay log ứng dụng. Quy trình tuân thủ retention cần xử lý riêng backup lifecycle, access logs và các nguồn dữ liệu khác.

## 24. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/xử lý |
| --- | --- | --- |
| `UNLINK` trả 1 nhưng `used_memory_rss` không giảm | Background free chưa xong hoặc allocator giữ trang | Xem pending/used_memory/allocator stats theo thời gian |
| `UNLINK` trả 0 | Key không tồn tại tại thời điểm thực thi | `EXISTS`/đường key đúng; kiểm tra TTL/race |
| `DEL` một Hash lớn gây spike latency | Free nhiều allocations trên đường lệnh | Đo DEL vs UNLINK, xem encoding/HLEN |
| `UNLINK` vẫn làm CPU cao | Free chạy nền tiêu tốn CPU | Theo dõi CPU, giảm churn/batch |
| Pending objects tăng kéo dài | Producer tạo job nhanh hơn background free | Throttle, giới hạn queue, điều chỉnh workload |
| Eviction tăng nhưng memory vẫn cao | Lazyfree eviction và tốc độ ghi cao | Xem maxmemory, used_memory, RSS, eviction/reject |
| `maxmemory-policy=noeviction` khiến write lỗi | Không đủ bộ nhớ cho thao tác | Capacity, TTL, cấu hình eviction có chủ đích |
| RSS không giảm sau nhiều giờ dù used_memory giảm | Allocator fragmentation/resident pages | MEMORY STATS, workload, xem quy trình defrag/purge thích hợp |
| TTL key hết rồi nhưng memory chưa giảm ngay | Expiration và freeing khác thời điểm | INFO memory, latency/expired_keys, TTL jitter |
| `UNLINK` nhiều key lỗi `CROSSSLOT` | Keys thuộc nhiều slot khác nhau | Tách theo slot hoặc xóa từng key qua Cluster client |
| Ứng dụng đọc replica vẫn thấy key | Replication lag hoặc route sai node | Kiểm tra primary/replica offset, read routing |
| `FLUSHDB ASYNC` xóa không hết Cluster | Chỉ thao tác node/database được gọi | Hiểu scope per-node, không chạy flush tùy tiện |
| Cleanup theo SCAN xóa key mới | Cùng tên key được tái sử dụng giữa scan và delete | Namespace generations/version/fencing |
| Thay `CONFIG SET` rồi restart mất hiệu lực | Runtime config chưa được khai báo bền | Kiểm tra config management |
| Quét key bằng `KEYS *` làm chậm Redis | Duyệt keyspace lớn đồng bộ | SCAN có cursor + rate limit |
| MEMORY USAGE key trả null, RSS vẫn cao | Key đã xóa logic nhưng allocator chưa trả pages | Không suy ra memory leak từ một metric |
| Cùng một large String nhưng UNLINK không tạo nhiều pending | Số allocation/effort free nhỏ | Đo type/encoding, không dựa vào kích thước value |
| Java async xóa nhanh nhưng server p99 vẫn cao | Async phía client không thay semantics DEL | Dùng UNLINK/lazyfree thích hợp và đo server |

## 25. Case study: dọn cache tenant trước giờ cao điểm

Một dịch vụ báo cáo Redis giữ mỗi tenant dưới những key:

```text
report:{tenant42}:summary
report:{tenant42}:events
report:{tenant42}:ranking
report:{tenant42}:metadata
```

Trong đó:

- `summary` là String nhỏ.
- `events` là Stream lớn.
- `ranking` là Sorted Set hàng trăm nghìn member.
- `metadata` là Hash vài chục field.

Khi tenant cập nhật báo cáo, ứng dụng cần xóa cache cũ nhưng không muốn một `DEL` của Stream/ranking làm tăng p99 latency.

### 25.1. Phương án thô, có rủi ro

```text
SCAN report:{tenant42}:*
DEL tất cả key trong một batch cực lớn
ngay lập tức bắt đầu tạo lại dữ liệu
```

Rủi ro:

- DEL object lớn làm main thread chậm.
- SCAN và delete có race với cache refill.
- Rebuild tạo memory mới trong khi memory cũ chưa hẳn đã được trả.
- Nếu nhiều tenant đồng thời, CPU/RAM/network spike.

### 25.2. Phương án được kiểm soát

1. **Chuyển namespace sang version mới** hoặc dùng version key để những request mới không ghi lại key của thế hệ cũ.
2. Quét key của version cũ theo cursor/batch hữu hạn.
3. Ưu tiên `UNLINK` cho object lớn hoặc dùng `lazyfree-lazy-user-del` đã được benchmark.
4. Giới hạn số batch đồng thời và số byte ước lượng cần free.
5. Theo dõi `lazyfree_pending_objects`, `used_memory`, RSS và p99.
6. Nếu queue/p99/CPU vượt ngưỡng, giảm tốc cleanup và dời rebuild.
7. Sau cleanup, xác minh các key cũ đã biến mất theo logic ứng dụng.
8. Giữ metric/alert để phát hiện background free backlog kéo dài.

### 25.3. Kết quả cần báo cáo

Không chỉ nói “đã xóa 100.000 key”. Nên báo:

- Số key thực tế đã xóa và loại dữ liệu.
- Tổng số batch, max batch size, duration.
- Peak command p99 và application p99.
- Peak pending lazyfree.
- Used memory/RSS trước, trong và sau.
- Số lỗi TIMEOUT, OOM, CROSSSLOT.
- Thời gian cache mới sẵn sàng và tỷ lệ stale/error.
- Hành động rollback/retry nếu cleanup bị gián đoạn.

**Thông điệp:** Lazy freeing giúp điều khiển thời điểm free object, còn **tính đúng đắn của việc thay thế thế hệ cache** cần versioning và phối hợp writer/reader.

## 26. Câu hỏi vận dụng có đáp án

**Câu 1.** `UNLINK largeKey` trả 1; ngay sau đó `EXISTS largeKey` trả 0. Có thể kết luận toàn bộ RAM của key đã được trả về OS không?

**Đáp án:** Không. Key đã mất khỏi keyspace, nhưng object có thể chờ background free; allocator cũng có thể giữ các trang trong RSS.

**Câu 2.** `DEL` có luôn chậm hơn `UNLINK` không?

**Đáp án:** Không. Với object nhỏ, chi phí free thấp và `DEL` có thể rất nhanh; `UNLINK` cũng có overhead riêng. Cần benchmark cùng loại dữ liệu và workload.

**Câu 3.** Tại sao một Hash 100.000 field có thể free khác một String cùng kích thước byte?

**Đáp án:** Chi phí free phụ thuộc cấu trúc/encoding và số allocation, không chỉ số bytes. Hash có thể chứa nhiều allocation liên quan field/value.

**Câu 4.** `lazyfree-lazy-user-del yes` có biến mọi `DEL` thành job nền không?

**Đáp án:** Không bảo đảm. Redis có thể free những object nhỏ ngay; config cho phép dùng đường lazyfree cho deletion từ client khi phù hợp.

**Câu 5.** Bật `lazyfree-lazy-eviction yes` có tăng dung lượng RAM thật không?

**Đáp án:** Không. Nó có thể làm công việc free theo eviction chạy nền nhưng không tạo RAM mới. Nếu xóa không kịp tốc độ ghi, memory pressure vẫn còn.

**Câu 6.** `FLUSHDB ASYNC` đã trả thành công, một client tạo key mới ngay sau đó. Đợt flush cũ có tự xóa key mới không?

**Đáp án:** Không theo ngữ nghĩa asynchronous flush được Redis mô tả: các key tạo **sau** thời điểm bắt đầu flush không thuộc dataset cũ được flush.

**Câu 7.** `repl-backlog-size` có giải quyết được `lazyfree_pending_objects` cao không?

**Đáp án:** Không. Replication backlog giữ lịch sử stream để partial resync; lazyfree pending là công việc giải phóng object. Hai cơ chế khác nhau.

**Câu 8.** Khi xóa hàng triệu key, vì sao `SCAN` tốt hơn `KEYS *`?

**Đáp án:** SCAN cho phép duyệt tăng dần theo cursor để chia công việc; KEYS duyệt keyspace theo một lệnh có thể chặn lâu và trả danh sách lớn. SCAN vẫn cần giới hạn batch và xử lý key trùng.

**Câu 9.** `UNLINK k1 k2` qua Redis Cluster gặp CROSSSLOT. Nên retry nguyên command tới node khác không?

**Đáp án:** Không. CROSSSLOT là ràng buộc các key không cùng slot. Hãy tách command theo slot hoặc xóa từng key qua client Cluster-aware.

**Câu 10.** `used_memory` đã giảm mạnh nhưng RSS chưa giảm. Đây có chắc là memory leak không?

**Đáp án:** Không. Allocator có thể giữ trang để tái sử dụng; cần phân tích fragmentation, allocator stats và xu hướng dài hạn trước khi kết luận.

**Câu 11.** Một application đặt `lazyfree-lazy-expire yes` nhưng cache stampede sau lúc TTL hết vẫn xảy ra. Vì sao?

**Đáp án:** Lazyfree xử lý chi phí giải phóng object, không giảm số request cache miss đồng loạt. Cần TTL jitter, single-flight/lock và quản lý rebuild.

**Câu 12.** Xóa bằng UNLINK trên primary rồi đọc ngay từ replica, dữ liệu cũ có thể còn hiện không?

**Đáp án:** Có nếu replication chưa hội tụ. UNLINK không thay tính chất replication bất đồng bộ.

**Câu 13.** Nếu Java dùng async API `redis.del`, vậy đã có server lazy freeing chưa?

**Đáp án:** Không thể suy ra. Async Java chỉ không block thread client; server-side freeing vẫn phụ thuộc `DEL` và cấu hình `lazyfree-lazy-user-del`. Dùng `UNLINK` khi muốn yêu cầu server unlink theo ngữ nghĩa của nó.

**Câu 14.** Khi cleanup đang SCAN tên key v41, worker khác ghi lại một value v42 dưới cùng tên, UNLINK có xóa value v42 không?

**Đáp án:** Có thể có. UNLINK theo tên key hiện tại, không kiểm tra object version được thấy lúc scan. Dùng namespace version/generation hoặc compare-and-delete để tránh race.

**Câu 15.** Trong khi Redis đang tạo RDB, có nên giả định UNLINK vài GB sẽ lập tức giải cứu headroom cho fork/COW?

**Đáp án:** Không. Object có thể chờ free, allocator/RSS có thể giữ trang; cần đo memory/COW và quản lý tải, không xây kế hoạch theo giả định giảm RSS ngay.

## 27. Checklist triển khai production

Trước khi chọn `UNLINK` hay bật lazyfree trong hệ thống Redis/Java:

1. **Mục tiêu:** cần giảm p99 latency khi xóa, giảm RAM, hay dọn namespace? Ba mục tiêu khác nhau.
2. **Data type:** key là String, Hash, Set, Sorted Set, List hay Stream; encoding và số allocation ước lượng?
3. **Benchmark:** `DEL` trên loại object hiện tại có thực sự tạo spike latency không?
4. **Logical deletion:** client có phân biệt key đã mất khỏi keyspace với object chờ free không?
5. **Metrics:** đã đo `lazyfree_pending_objects`, `used_memory`, RSS, fragmentation và server CPU?
6. **Memory limit:** `maxmemory` và RAM host còn headroom cho lazyfree backlog, AOF/RDB/fork/COW?
7. **Config:** các option `lazyfree-*`/`replica-lazy-flush` được kiểm tra đúng Redis version?
8. **Change scope:** thay `CONFIG SET` runtime hay thay config bền vững, rollback thế nào?
9. **Batching:** giới hạn key count/bytes, số lệnh đang in-flight, concurrency và retry?
10. **SCAN:** cleanup có cursor đúng, pattern đúng tenant, xử lý duplicate và key được tạo trong lúc scan?
11. **Race:** có generation/version để không xóa nhầm cache mới?
12. **TTL:** lazyfree-expire không thay yêu cầu chống cache stampede, TTL jitter và single-flight.
13. **Eviction:** lazyfree-eviction có thể để memory cao tạm thời; đã theo dõi eviction/oom?
14. **Replica:** read-after-delete có thể stale; API nào cần đọc primary?
15. **Cluster:** key multi-delete có cùng slot không? Có SCAN từng primary và dùng client Cluster-aware?
16. **Persistence:** đã tính snapshot/AOF/backup và vấn đề dữ liệu nhạy cảm tồn tại ngoài Redis?
17. **Security:** người chạy cleanup có quyền keyspace phù hợp, không xóa nhầm tenant?
18. **Latency:** đo p50/p95/p99 trong lúc dọn big key, không chỉ command UNLINK latency.
19. **Observability:** có alert khi pending free tăng kéo dài, RSS sát giới hạn, write error hoặc p99 tăng?
20. **Kill switch:** có cách dừng producer cleanup/giảm batch khi Redis căng tải?
21. **Verification:** sau cleanup, kiểm tra key logic biến mất và workload thật vẫn hoạt động.
22. **Rollback:** xóa dữ liệu không tự undo; có source-of-truth và quy trình rebuild/restoration?
23. **Documentation:** lưu Redis version, allocator, configs, workload và kết quả benchmark để so sau nâng cấp.

## 28. Ghi nhớ

- **`DEL` và `UNLINK` đều xóa key khỏi keyspace ngay theo ngữ nghĩa lệnh.** Điểm khác là phần giải phóng object lớn có thể được `UNLINK` chuyển ra background.
- **Lazy freeing là tối ưu cách phân bố công việc**, không làm tổng CPU bằng 0 và không tạo thêm RAM.
- **`UNLINK` trả số key đã xóa**, không phải bytes freed hoặc số job đã hoàn tất.
- **Object nhỏ có thể được free đồng bộ** ngay cả khi dùng UNLINK; hành vi cụ thể phụ thuộc Redis implementation.
- **`lazyfree_pending_objects`** giúp quan sát backlog lazyfree, nhưng cần xem cùng `used_memory`, RSS, CPU và latency.
- **RSS không giảm ngay không có nghĩa UNLINK thất bại.** Allocator có thể giữ memory pages cho lần cấp phát sau.
- **`lazyfree-lazy-user-del`, `lazyfree-lazy-expire`, `lazyfree-lazy-eviction`, `lazyfree-lazy-server-del`** tác động lên những nguồn xóa khác nhau; đừng bật bừa mọi option.
- **Eviction do maxmemory không được chữa bằng lazyfree.** Memory pressure vẫn có thể rất cao khi việc giải phóng chưa bắt kịp.
- **`FLUSHDB ASYNC`/`FLUSHALL ASYNC`** là thao tác phá hủy dữ liệu và khác phạm vi với UNLINK một số key; không dùng để dọn cache tùy tiện.
- **SCAN + UNLINK theo batch hữu hạn** thường phù hợp hơn KEYS + DEL hàng loạt, nhưng vẫn phải có rate limit và xử lý race.
- **Redis Cluster yêu cầu cùng hash slot cho multi-key command**; không có một UNLINK toàn cluster nguyên tử.
- **Replication bất đồng bộ khiến replica có thể thấy dữ liệu cũ** sau khi primary xóa key; phải thiết kế read routing/consistency riêng.
- **Dữ liệu nhạy cảm có thể còn ở backup/persistence**, nên deletion compliance không kết thúc bằng UNLINK.
- **Phải đo trước/sau trên dữ liệu thật**: p99 latency, memory peak, pending lazyfree, throughput và khả năng rebuild cache.

Lựa chọn `UNLINK` đúng giúp Redis tránh để việc giải phóng một đối tượng lớn chặn luồng xử lý lệnh quá lâu. Nhưng một thiết kế vận hành tốt phải nhìn **cả ba lớp: tính đúng đắn của keyspace, tiến độ background free và áp lực RAM/CPU của tiến trình**, kèm giới hạn batch, chính sách cache và phương án phục hồi.

### Tài liệu tham khảo Redis

- [UNLINK command](https://redis.io/docs/latest/commands/unlink/)
- [DEL command](https://redis.io/docs/latest/commands/del/)
- [FLUSHDB command](https://redis.io/docs/latest/commands/flushdb/)
- [Redis eviction and maxmemory](https://redis.io/docs/latest/develop/reference/eviction/)
- [Redis key expiration](https://redis.io/docs/latest/develop/use/keyspace/)
- [INFO command](https://redis.io/docs/latest/commands/info/)
- [MEMORY USAGE command](https://redis.io/docs/latest/commands/memory-usage/)
- [SCAN command](https://redis.io/docs/latest/commands/scan/)


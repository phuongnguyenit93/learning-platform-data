# Tác vụ nền, luồng I/O và các công việc ngoài luồng lệnh chính của Redis

Redis thường được mô tả là hệ thống dữ liệu khóa–giá trị “đơn luồng” và rất nhanh. Câu này dễ gây hiểu lầm: **việc thực thi phần lớn lệnh trên dữ liệu** trong kiến trúc Redis OSS truyền thống được tuần tự hóa qua luồng chính, nhưng **toàn bộ tiến trình Redis không chỉ có một luồng và không phải mọi công việc đều chạy trong vòng lặp xử lý lệnh**.

Redis có thể dùng các luồng hỗ trợ I/O mạng, luồng làm việc nền (*background I/O*), tiến trình con để tạo RDB hoặc viết lại AOF, cùng nhiều công việc bảo trì được thực hiện theo lượt ngay trên vòng lặp sự kiện. Hiểu từng cơ chế giúp giải thích vì sao `GET`, `SET`, `INCR` thường có độ trễ thấp, vì sao `BGSAVE` không chặn xử lý lệnh suốt thời gian ghi tệp, và vì sao một tác vụ “nền” vẫn có thể gây độ trễ hoặc tiêu tốn RAM.

Bài thuộc phần **Kiến trúc xử lý** của mô-đun Redis: từ cấu trúc String, Hash, Set, Sorted Set, Stream, TTL và lưu bền, đến cache, giao dịch, replication, clustering, Java client và chẩn đoán hiệu năng. Nội dung tập trung vào kiến trúc Redis OSS thông dụng, đặc biệt mô hình Redis 6/7; chi tiết song song hóa có thể thay đổi theo phiên bản và tính năng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **luồng thực thi lệnh chính**, **luồng I/O mạng**, **luồng background I/O (BIO)** và **tiến trình con** phục vụ lưu bền.
2. Mô tả một yêu cầu mạng được Redis tiếp nhận, thực thi và trả phản hồi như thế nào.
3. Giải thích ý nghĩa và giới hạn của I/O threading, `UNLINK`, `FLUSHDB ASYNC`, `BGSAVE` và `BGREWRITEAOF`.
4. Nhận ra những công việc vẫn xảy ra trên luồng chính, chẳng hạn xử lý TTL, eviction hoặc lệnh có chi phí lớn.
5. Kết nối kiến trúc xử lý với tính nguyên tử của lệnh, độ trễ, lưu bền và replication.
6. Dùng `INFO`, `SLOWLOG`, `LATENCY` và các lệnh kiểm tra liên quan để định hướng chẩn đoán.

## 2. Sơ đồ tổng quan: Redis vừa có đường lệnh chính vừa có đường công việc hỗ trợ

```mermaid
flowchart TB
    Client["Ứng dụng / redis-cli / Java client"] <--> Socket["Socket TCP/Unix, giao thức RESP"]
    Socket <--> Network["Xử lý I/O mạng<br/>event loop và I/O threads tùy cấu hình"]
    Network <--> Main["Luồng chính<br/>điều phối sự kiện và thực thi phần lớn lệnh"]
    Main <--> Memory[("Dữ liệu đang hoạt động<br/>trong RAM")]
    Main -->|"Giao một số việc"| BIO["Luồng BIO nền<br/>fsync, giải phóng bộ nhớ, đóng tệp..."]
    Main -->|"fork khi cần"| Child["Tiến trình con<br/>RDB / AOF rewrite"]
    Main -->|"Sự kiện, buffer, socket"| Repl["Đường replication<br/>đến replica"]
    BIO --> Disk[("Thiết bị lưu trữ")]
    Child --> Disk
    Main -->|"Lập lịch và từng bước xử lý"| Cron["Bảo trì trên event loop<br/>expire, cron, eviction liên quan lệnh..."]
```

Sơ đồ mang tính **khái niệm**: thao tác trên keyspace và việc điều phối sự kiện có thể cùng xảy ra ở luồng chính; I/O threads không nhất thiết được bật. Các mũi tên đến ổ đĩa mô tả công việc có thể thực hiện bằng luồng hoặc tiến trình phụ trợ, chứ không bảo đảm hệ điều hành đã ghi dữ liệu xuống thiết bị vật lý ngay lúc lệnh trả thành công.

| Thành phần | Thực thi ở đâu? | Ví dụ công việc | Điều không nên suy ra |
| --- | --- | --- | --- |
| **Main thread / event loop** | Luồng chính của Redis server | Nhận sự kiện, điều phối client, thực thi phần lớn lệnh, xử lý một phần bảo trì | Không có nghĩa mọi việc trên luồng chính đều O(1) hoặc không gây chờ |
| **I/O threads** | Các luồng hỗ trợ được cấu hình theo phiên bản | Hỗ trợ đọc/ghi dữ liệu socket, xử lý giao thức ở các đường đi được hỗ trợ | Không biến mọi `HGETALL`, `SORT` hay script thành lệnh chạy song song |
| **BIO worker threads** | Luồng nền riêng | Một số `fsync` của AOF, lazy-free, xử lý đóng tệp theo nhu cầu | Không phải mạng lưới worker thực thi lệnh Redis thay luồng chính |
| **Background child process** | Tiến trình con hệ điều hành, thường được tạo bằng `fork` | Tạo RDB snapshot, viết lại AOF | Không đồng nghĩa “không có chi phí”: `fork`, I/O và copy-on-write vẫn tốn tài nguyên |
| **Công việc bảo trì định kỳ** | Thường diễn ra từng lượt trong event loop | Quét khóa hết hạn, tác vụ định kỳ của server | Từ “định kỳ” không có nghĩa công việc chạy ở background thread |

Một câu hỏi hữu ích khi nhìn vào bất kỳ hoạt động Redis nào là: **Redis đang chờ mạng, đang thực thi lệnh, đang bảo trì dữ liệu, đang đồng bộ ra đĩa hay đang sao chép sang node khác?** Mỗi loại có nguyên nhân gây độ trễ và cách kiểm tra khác nhau.

## 3. Luồng lệnh chính và vòng lặp sự kiện

### 3.1. Redis không tạo một luồng xử lý lệnh riêng cho mỗi client

Ở mô hình Redis OSS phổ biến, Redis dùng **event loop** để theo dõi nhiều kết nối mạng bằng I/O không chặn (*non-blocking I/O*) và các cơ chế sẵn sàng I/O của hệ điều hành. Thay vì để mỗi client chiếm một worker chuyên biệt thực thi lệnh, Redis nhận các sự kiện, đọc yêu cầu, xử lý lệnh và ghi phản hồi theo từng lượt.

Một luồng xử lý đơn giản:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Event loop / mạng
    participant M as Luồng thực thi lệnh
    participant D as Keyspace trong RAM
    C->>E: Gửi INCR stats:views
    E->>M: Yêu cầu đã sẵn sàng để thực thi
    M->>D: Đọc số và tăng nguyên tử
    D-->>M: Giá trị mới
    M-->>E: Tạo phản hồi
    E-->>C: Trả số lượt xem mới
```

Giả sử `stats:views` đang bằng `10`. Hai client gửi `INCR stats:views`. Nếu hai lệnh đều thành công và không có thay đổi khác, chúng sẽ lần lượt trả giá trị `11` và `12`. Phần thực thi của từng lệnh `INCR` không bị một lệnh khác chen vào giữa thao tác đọc và tăng số.

**Cần tách hai ý:**

- **Một lệnh nguyên tử**: các client khác không quan sát trạng thái sửa dở bên trong một lệnh Redis thông thường.
- **Nhiều lệnh của ứng dụng**: chuỗi `GET` rồi `SET` không tự động nguyên tử, vẫn có tranh chấp khi client đồng thời. Khi cần, xem xét `MULTI`/`EXEC`, `WATCH`, Lua script hoặc Redis Functions phù hợp.

Mô hình tuần tự hóa thao tác dữ liệu giúp giảm nhu cầu khóa phức tạp ở các lệnh thường gặp. Nó cũng khiến **một lệnh xử lý quá lâu có thể trì hoãn phản hồi của nhiều client khác**, dù Redis vẫn có các luồng hỗ trợ hoạt động.

### 3.2. “Blocking command” không luôn có nghĩa chặn cả Redis server

Các lệnh như `BLPOP` hoặc `XREAD BLOCK` có thể đặt **một kết nối client** vào trạng thái chờ dữ liệu. Redis vẫn có thể xử lý lệnh của client khác trong khi kết nối đó đang chờ.

Ngược lại, một lệnh làm nhiều việc tính toán trong luồng chính, chẳng hạn truy vấn toàn bộ tập lớn bằng `SMEMBERS`, `LRANGE` với phạm vi rất rộng, hoặc `KEYS *` trên keyspace lớn, có thể kéo dài lượt thực thi lệnh và làm tăng độ trễ cho các client khác.

Do đó cần hỏi **client nào bị chờ và phần việc nào chiếm luồng chính** thay vì chỉ nhìn chữ “blocking” trong tên nhóm lệnh.

## 4. Luồng I/O mạng: làm nhanh bước truyền dữ liệu, không thay lõi thực thi lệnh

### 4.1. I/O mạng khác xử lý câu lệnh Redis

Khi client gọi `HGET user:42 name`, Redis phải thực hiện những việc khác nhau:

1. Nhận byte từ socket và nhận biết yêu cầu theo RESP.
2. Xác định lệnh, đối số, quyền truy cập và trạng thái kết nối phù hợp.
3. Thực thi thao tác tìm khóa/field trong dữ liệu của Redis.
4. Mã hóa và gửi phản hồi về client.

Các bước đọc/ghi socket thường dễ chịu ảnh hưởng của số kết nối, kích thước request/response và chi phí kernel/network. **I/O threading** được thiết kế để phân bổ một phần công việc I/O lên nhiều luồng CPU thay vì bắt luồng chính làm toàn bộ việc đọc/ghi trên mọi kết nối.

Trong cấu hình Redis 6/7 thông dụng:

- `io-threads` xác định số luồng tham gia mô hình I/O threading; cấu hình mặc định thường để I/O threading ở mức tối thiểu.
- Đường xử lý **ghi phản hồi** có thể được phân cho I/O threads khi bật nhiều luồng.
- Tùy cấu hình `io-threads-do-reads yes`, một số công việc **đọc và parse yêu cầu** cũng có thể dùng I/O threads.
- **Phần lớn việc thực thi lệnh và sửa keyspace vẫn được điều phối tuần tự ở luồng chính.**

Chi tiết nội bộ, phạm vi lệnh hoặc tính năng song song hóa thay đổi theo phiên bản Redis. Khi tối ưu hệ thống cụ thể, cần kiểm tra tài liệu và thực tế triển khai của **đúng phiên bản**.

### 4.2. Ví dụ cấu hình I/O threading

Ví dụ minh họa trong `redis.conf` cho môi trường được phép thử nghiệm:

```conf
# Ví dụ cấu hình tham khảo; giá trị tối ưu phụ thuộc tải và phiên bản Redis.
io-threads 4
io-threads-do-reads yes
```

Các tên tham số trên có ý nghĩa cấu hình, **không phải lệnh Redis để gõ trực tiếp vào `redis-cli`**. Việc áp dụng có thể cần chỉnh cấu hình dịch vụ và khởi động lại tùy tham số/phiên bản.

Có thể xem cấu hình của instance, nếu tài khoản được phép:

```bash
redis-cli CONFIG GET io-threads
redis-cli CONFIG GET io-threads-do-reads
```

Không nên tự động đặt `io-threads` bằng toàn bộ số CPU hiện có. Thread I/O thêm chi phí phối hợp và tranh chấp tài nguyên với luồng chính, luồng BIO, tiến trình lưu bền và tác vụ hệ điều hành. Nếu bottleneck là lệnh O(N), script dài hoặc bộ nhớ, bật thêm I/O threads không giải quyết trực tiếp nguyên nhân.

### 4.3. Phân biệt tối ưu I/O với tối ưu lệnh

| Triệu chứng | Nghi vấn nên kiểm tra | I/O threading có thể giúp không? |
| --- | --- | --- |
| Nhiều client, phản hồi lớn, CPU dành nhiều cho socket/read/write | Chi phí I/O mạng, số kết nối, kích thước phản hồi | **Có thể**, sau khi đo kiểm trên tải thực tế |
| Lệnh `HGETALL` trả cả Hash rất lớn | Chi phí thực thi lệnh và truyền phản hồi | Chỉ có thể hỗ trợ một phần I/O; cần giảm phạm vi dữ liệu |
| Lua script xử lý nhiều vòng lặp | Thời gian chạy script trên đường thực thi lệnh | **Không** giải quyết vấn đề cốt lõi |
| `BGSAVE` làm disk I/O tăng mạnh | Tiến trình con, cạnh tranh CPU/đĩa, copy-on-write | Không phải nút điều chỉnh trực tiếp |
| Replica đọc dữ liệu cũ | Độ trễ đồng bộ replication | Không thể bảo đảm read-after-write chỉ bằng I/O threads |

## 5. Background I/O (BIO): xử lý một số công việc nặng ở luồng phụ

Redis có các **luồng background I/O** dành cho những thao tác phù hợp để tách khỏi đường phản hồi lệnh. Trong các phiên bản Redis OSS thông dụng, nhóm này bao gồm một số công việc như:

- Đồng bộ AOF xuống hệ thống tệp bằng `fsync` theo chính sách lưu bền.
- Giải phóng đối tượng/dữ liệu lớn theo cơ chế **lazy freeing**.
- Một số thao tác đóng tệp, phụ thuộc đường xử lý và phiên bản.

Những công việc này không đồng nghĩa với việc một lệnh Redis được “chuyển sang worker” để thực thi toàn bộ. Thông thường **luồng chính vẫn xác định hiệu ứng logic của lệnh**; chỉ một phần việc đắt đỏ có thể được bàn giao.

### 5.1. Lazy freeing: xóa logic trước, thu hồi bộ nhớ sau

Với lệnh `DEL`, Redis phải xóa khóa và giải phóng bộ nhớ liên quan; khi giá trị chứa rất nhiều phần tử hoặc nhiều vùng cấp phát, việc giải phóng có thể tốn CPU.

`UNLINK` cho phép Redis **tách khóa khỏi keyspace theo đường lệnh** rồi đưa việc thu hồi bộ nhớ đủ điều kiện sang nền. Nếu giá trị đơn giản hoặc chi phí giải phóng thấp, Redis vẫn có thể thu hồi ngay trong luồng chính. Vì vậy, “UNLINK luôn chạy 100% ngoài luồng chính” là cách hiểu sai.

Ví dụ thực hành trên dữ liệu thử:

```bash
redis-cli RPUSH demo:queue m1 m2 m3
redis-cli EXISTS demo:queue
redis-cli UNLINK demo:queue
redis-cli EXISTS demo:queue
redis-cli INFO memory
```

Sau `UNLINK` thành công, khóa đã được gỡ khỏi keyspace nên lần `EXISTS` sau trả `0`, dù một phần bộ nhớ có thể chưa được thu hồi hoàn toàn. Trong `INFO memory`, chỉ số như `lazyfree_pending_objects` giúp quan sát lượng đối tượng đang chờ lazy-free (tên và cách hiển thị phụ thuộc phiên bản).

Có thể gặp các lệnh và tùy chọn khác:

```bash
# Chỉ minh họa: không chạy trên dữ liệu cần giữ.
redis-cli FLUSHDB ASYNC
```

`FLUSHDB ASYNC` tách dữ liệu cũ khỏi database rồi thu hồi bất đồng bộ. Đây là **lệnh xóa dữ liệu toàn database**, chỉ nên thực hiện trên môi trường thực hành hoặc khi đã có chủ đích rõ ràng. Cơ chế tương tự có thể được áp dụng trong vài đường xóa khóa tự động, tùy các cấu hình `lazyfree-lazy-*` và phiên bản.

**Điểm phân biệt:** một lệnh có thể **hoàn tất xóa ở góc nhìn ứng dụng** trước khi hoàn tất **giải phóng bộ nhớ vật lý**.

### 5.2. Background fsync không giống xóa lazy-free

AOF có thể ghi các thao tác làm thay đổi dữ liệu vào tệp theo cấu hình lưu bền. Việc yêu cầu hệ điều hành đồng bộ dữ liệu tệp xuống thiết bị lưu trữ (`fsync` hoặc cơ chế tương ứng) có thể gây chờ I/O. Với chính sách phổ biến `appendfsync everysec`, Redis thường dùng đường background fsync để giảm thời gian luồng chính phải chờ công việc đồng bộ này.

Tuy nhiên:

- `appendfsync everysec` là **mục tiêu chính sách đồng bộ theo chu kỳ**, không bảo đảm một thời điểm ghi thành công cụ thể đã bền vững ngay.
- Hệ thống tệp, tải đĩa và trạng thái hàng đợi có thể làm thời gian đồng bộ dao động.
- Khi backlog hoặc I/O lưu trữ bị nghẽn, độ trễ vẫn có thể ảnh hưởng Redis.
- Chính sách `appendfsync always` ưu tiên độ bền hơn, nhưng có thể tăng chi phí trên đường ghi; `appendfsync no` giao việc flush nhiều hơn cho hệ điều hành.

BIO giúp **chuyển một số tác vụ khỏi đường thực thi lệnh**, nhưng không xóa bỏ giới hạn phần cứng hoặc ý nghĩa của lựa chọn durability.

## 6. Tiến trình con cho RDB và AOF rewrite

Một lớp tác vụ nền khác không dựa chủ yếu vào I/O threads: Redis có thể tạo **tiến trình con** để thực hiện công việc lưu bền tốn nhiều thời gian.

### 6.1. RDB: `BGSAVE` và snapshot

RDB là ảnh chụp dữ liệu tại một thời điểm. Trong cơ chế truyền thống, Redis thực hiện:

1. Luồng chính nhận yêu cầu `BGSAVE` (hoặc trigger snapshot theo cấu hình).
2. Redis tạo tiến trình con bằng cơ chế `fork` của hệ điều hành.
3. Tiến trình con ghi dữ liệu snapshot ra tệp RDB.
4. Tiến trình cha tiếp tục phục vụ client và xử lý các ghi mới.
5. Redis ghi nhận kết quả khi tiến trình con hoàn tất.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Redis parent
    participant F as Redis child
    participant Disk as Disk / filesystem
    C->>P: BGSAVE
    P->>F: fork tiến trình con
    P-->>C: Phản hồi đã bắt đầu/lên lịch lưu
    par Redis cha tiếp tục
        C->>P: SET session:a ...
        P-->>C: OK
    and Tạo snapshot
        F->>Disk: Ghi snapshot RDB
        F-->>P: Hoàn tất / kết quả
    end
```

Điểm quan trọng là **`BGSAVE` trả phản hồi trước khi snapshot nhất thiết được ghi xong**. Cần xem trạng thái trong `INFO persistence` hoặc thời điểm thành công gần nhất, chứ không coi phản hồi khởi động là bằng chứng backup đã hoàn thành.

**Chi phí còn tồn tại:**

- `fork` có thể tạo một khoảng dừng khi Redis chuẩn bị tiến trình con, nhất là trên dataset lớn hoặc hệ thống chịu áp lực bộ nhớ.
- Hệ điều hành thường dùng **copy-on-write (COW)**: cha và con ban đầu chia sẻ trang nhớ; khi cha sửa dữ liệu, các trang liên quan có thể bị sao chép, làm tăng RAM trong thời gian snapshot.
- Tiến trình con tranh chấp CPU, băng thông bộ nhớ và đĩa với tiến trình chính.
- Nếu đĩa hết dung lượng hoặc thao tác ghi lỗi, job nền có thể thất bại dù Redis vẫn phục vụ lệnh.

Lệnh `SAVE` tạo snapshot theo cách đồng bộ và có thể chặn việc phục vụ lệnh trong thời gian tạo tệp; cần phân biệt rõ với `BGSAVE`.

### 6.2. AOF rewrite: `BGREWRITEAOF`

AOF ghi lại những thao tác thay đổi dữ liệu để khôi phục trạng thái sau khi khởi động lại. Qua thời gian, nhật ký này có thể chứa nhiều lệnh cũ không còn cần thiết. **AOF rewrite** tạo biểu diễn gọn hơn của trạng thái dữ liệu, thay vì đơn giản phát lại và giữ mọi lệnh lịch sử.

Trong kiến trúc Redis OSS thông dụng, `BGREWRITEAOF` sử dụng tiến trình con để tạo nội dung AOF mới, trong khi Redis cha tiếp tục phục vụ lệnh và lưu giữ các thay đổi phát sinh theo cơ chế phù hợp với phiên bản. Khi đủ điều kiện, Redis hoàn tất việc chuyển sang các tệp AOF mới.

```bash
# Các lệnh quan sát và ví dụ dành cho môi trường thực hành.
redis-cli INFO persistence
redis-cli BGSAVE
redis-cli INFO persistence
redis-cli LASTSAVE
```

Với AOF đã được bật và cấu hình đúng, có thể kiểm tra:

```bash
redis-cli INFO persistence
# Chỉ chủ động chạy khi hiểu tác động lên CPU, RAM và disk I/O:
redis-cli BGREWRITEAOF
redis-cli INFO persistence
```

Một số chỉ số hữu ích:

| Nhóm chỉ số trong `INFO persistence` | Diễn giải |
| --- | --- |
| `rdb_bgsave_in_progress` | Có tiến trình snapshot RDB đang chạy hay không |
| `rdb_last_bgsave_status` | Trạng thái của lần BGSAVE gần nhất |
| `rdb_last_bgsave_time_sec` | Thời gian chạy BGSAVE gần nhất |
| `aof_rewrite_in_progress` | Có tác vụ AOF rewrite đang diễn ra hay không |
| `aof_last_bgrewrite_status` | Trạng thái lần rewrite gần nhất |
| `aof_pending_bio_fsync` | Công việc fsync AOF đang chờ ở đường BIO (nếu phiên bản cung cấp) |
| `aof_delayed_fsync` | Số lần fsync bị trì hoãn theo cách Redis ghi nhận |

Tên/khả năng xuất hiện của chỉ số có thể khác theo phiên bản và cấu hình. Không có AOF thì các mục AOF có thể bằng 0 hoặc không mang ý nghĩa vận hành.

### 6.3. “Background persistence” khác “durability đã được cam kết”

Có ít nhất ba thời điểm cần phân biệt:

- **Lệnh ghi được chấp nhận:** Redis đã cập nhật dữ liệu trong bộ nhớ và trả phản hồi cho client.
- **Dữ liệu được sao chép/ghi vào bộ đệm:** AOF, bộ đệm hệ thống tệp hoặc replica có thể đang tiến hành nhận thay đổi, tùy cấu hình.
- **Dữ liệu đạt mức lưu bền mong muốn:** điều này phụ thuộc chính sách `appendfsync`, RDB/AOF, hệ điều hành và tình trạng lưu trữ.

Một lệnh `SET` trả `OK` **không mặc định** có nghĩa RDB đã ghi xong, AOF đã fsync hoặc mọi replica đã nhận dữ liệu. Thông số durability và các biện pháp xác nhận bổ sung phải được thiết kế theo mức mất dữ liệu chấp nhận được.

## 7. Công việc định kỳ trên event loop: không phải tất cả đều “ngoài luồng”

Một nguồn nhầm lẫn lớn là xem mọi việc không do client gọi trực tiếp đều chạy trên background thread. Redis còn có các lượt bảo trì định kỳ (thường được thực hiện từ **event loop/luồng chính**) để duy trì hệ thống.

### 7.1. TTL và xóa khóa hết hạn

Redis có hai cơ chế hết hạn khóa quan trọng:

- **Passive expiration:** khi truy cập một khóa đã hết hạn, Redis có thể phát hiện và xử lý khóa hết hạn ngay trên đường xử lý yêu cầu.
- **Active expiration:** Redis chủ động lấy mẫu/quét các khóa có TTL theo ngân sách công việc định kỳ để loại bỏ khóa hết hạn mà chưa bị truy cập.

```text
SET cache:product:9 "..." EX 60
       |
       +--> Redis ghi TTL vào metadata
       |
       +--> Sau 60 giây, khóa hết hiệu lực
             |
             +--> Có thể được phát hiện khi truy cập (passive)
             |
             +--> Hoặc được xử lý trong lượt quét định kỳ (active)
```

**Active expiration không có nghĩa toàn bộ thao tác hết hạn chạy ở worker thread.** Phần kiểm tra và điều phối thường thuộc công việc của server trên event loop; việc giải phóng bộ nhớ của đối tượng có thể được đẩy sang BIO nếu cấu hình lazy-free phù hợp.

Hệ quả: Redis không nhất thiết dọn sạch ngay mọi byte bộ nhớ của tất cả khóa đúng tại mốc TTL. TTL là hạn hiệu lực của khóa; chi phí dọn dẹp và thời điểm thu hồi RAM thực tế phụ thuộc khối lượng dữ liệu và đường thực thi.

### 7.2. Eviction khi giới hạn bộ nhớ

Redis có thể cấu hình `maxmemory` và chính sách eviction như `allkeys-lru`, `allkeys-lfu` hay các chính sách khác. Khi vượt ngưỡng bộ nhớ áp dụng, Redis có thể cần chọn và loại bỏ khóa để có chỗ cho ghi mới.

Việc kiểm tra bộ nhớ/chọn khóa cần loại bỏ **không nên mặc định coi là một background job độc lập**. Nó có thể nằm trên đường thực thi lệnh và tác động độ trễ, trong khi phần giải phóng bộ nhớ của đối tượng có thể được lazy-free theo cấu hình.

```bash
redis-cli INFO memory
redis-cli INFO stats
```

Quan sát `used_memory`, `maxmemory`, `evicted_keys` và xu hướng các chỉ số giúp phân biệt áp lực bộ nhớ với chậm do network hoặc persistence. Việc eviction xảy ra không chứng minh rằng cấu hình cache đúng; ứng dụng cần đặt TTL, chọn kiểu dữ liệu và chính sách eviction phù hợp.

### 7.3. Các công việc bảo trì khác

Redis còn xử lý định kỳ những công việc như quản lý kết nối, thống kê, một số việc liên quan replication và theo dõi tiến trình nền. Các công việc này có thể được chia thành nhiều lượt ngắn, nhưng mỗi lượt vẫn có chi phí CPU và cơ hội làm chậm các lệnh khác.

Không nên suy ra từ tên gọi “cron”, “timer” hay “background task” rằng có một thread chuyên dụng thực hiện tất cả.

## 8. Replication và Cluster: mạng, tiến trình nền và tính nhất quán

Trong replication, primary truyền dữ liệu và những thay đổi cho replica. Việc này liên quan đường xử lý mạng, buffer và các trạng thái kết nối. **Replication không đồng nghĩa với việc tất cả công việc đồng bộ chạy ở luồng nền riêng**.

Khi replica mới đồng bộ toàn phần, Redis có thể cần tạo hoặc truyền một snapshot RDB theo cơ chế có/không qua đĩa tùy cấu hình. Điều đó có thể sử dụng tiến trình con và băng thông mạng đáng kể. Trong giai đoạn ổn định, primary tiếp tục chuyển các thay đổi cho replica; việc truyền và áp dụng có thể **bất đồng bộ** so với thời điểm client nhận `OK`.

Với Redis Cluster, mỗi primary phụ trách phần khóa/hash slot của mình và có thể có replica. Thêm shard giúp phân chia tập khóa và tải ghi qua nhiều primary; thêm replica giúp tăng khả năng sẵn sàng và có thể mở rộng đọc nhưng **không khiến một lệnh nặng trên primary tự động được chạy song song trên replica**.

### 8.1. Ví dụ tình huống đọc sau ghi

```text
Client A --> Primary: SET order:1001:status "paid"
Primary --> Client A: OK
Primary --[replication bất đồng bộ]--> Replica

Client B --> Replica: GET order:1001:status
Replica --> Client B: Có thể vẫn là giá trị cũ
```

Hệ quả thực tế: nếu nghiệp vụ yêu cầu đọc ngay trạng thái mới sau khi ghi, phải chọn nguồn đọc và thiết kế nhất quán phù hợp. I/O threads, BIO, AOF rewrite hoặc có replica **không tự tạo bảo đảm read-after-write**.

## 9. Khi lệnh trả nhanh nhưng hệ thống vẫn có công việc chưa xong

Đây là ba ví dụ cho thấy **thời điểm API trả kết quả** khác **thời điểm công việc hậu trường hoàn tất**.

| Thao tác | Kết quả nhìn thấy ngay sau lệnh thành công | Công việc còn có thể tiếp diễn | Rủi ro cần theo dõi |
| --- | --- | --- | --- |
| `UNLINK large:key` | Khóa đã bị gỡ khỏi keyspace | Giải phóng bộ nhớ nếu đối tượng đủ phức tạp | Hàng đợi lazy-free, RAM chưa giảm ngay |
| `BGSAVE` | Tác vụ snapshot được khởi chạy hoặc lên lịch | Child ghi RDB rồi báo trạng thái hoàn tất | `fork`, COW, disk I/O, snapshot lỗi |
| `BGREWRITEAOF` | Bắt đầu/lên lịch rewrite khi được phép | Child tạo AOF mới, tiến trình cha hòa nhập thay đổi | CPU/đĩa, rewrite kéo dài, áp lực bộ nhớ |
| `SET key value` với `appendfsync everysec` | Giá trị mới có hiệu lực trong keyspace của primary | I/O và fsync AOF theo chính sách | Mất dữ liệu chưa bền nếu sự cố đúng thời điểm |
| `SET key value EX 60` | Giá trị mới có TTL 60 giây | Dọn khóa hết hạn sau đó theo cơ chế expire | Bộ nhớ giải phóng chậm, áp lực quét TTL |

Lưu ý `BGSAVE` và `BGREWRITEAOF` có thể bị từ chối hoặc trì hoãn vì trạng thái persistence, tài nguyên hay cấu hình; bảng mô tả đường đi **khi lệnh được chấp nhận**.

## 10. Tác động lên độ trễ: đừng chỉ nhìn CPU luồng chính

Một số triệu chứng thường thấy:

| Triệu chứng | Giả thuyết cần kiểm tra | Dấu hiệu và hướng xử lý |
| --- | --- | --- |
| Độ trễ tăng đúng lúc snapshot | `fork`, copy-on-write, cạnh tranh CPU/đĩa | Xem `INFO persistence`, RAM trống, chỉ số COW, I/O hệ điều hành |
| Bộ nhớ giảm chậm sau xóa cấu trúc lớn | Lazy-free đang chờ hoặc bộ cấp phát chưa trả RAM cho OS | Xem `lazyfree_pending_objects` và `used_memory`; phân biệt bộ nhớ Redis quản lý với RSS |
| Một số request chậm bất thường | Lệnh xử lý nhiều phần tử/script dài | Xem `SLOWLOG`, `INFO commandstats`; giới hạn kích thước kết quả, chia việc thành lệnh nhỏ |
| Client thấy lúc nhanh lúc chậm nhưng `SLOWLOG` không có bất thường | Network, socket, disk, fork hoặc scheduling | Kết hợp `LATENCY`, thời gian ứng dụng, hệ điều hành và metrics máy chủ |
| Ghi bị nghẽn trong thời điểm AOF hoạt động mạnh | Fsync chậm, bộ đệm và đĩa quá tải | Xem `aof_pending_bio_fsync`, `aof_delayed_fsync`, mức sử dụng và độ trễ đĩa |
| Đọc từ replica ra dữ liệu cũ | Replica lag hoặc nguồn đọc chưa phù hợp | Xem `INFO replication`, chính sách đọc và nhu cầu nhất quán |
| Tăng `io-threads` nhưng không nhanh hơn | Nút thắt ở thực thi lệnh hoặc overhead phối hợp | Benchmark p50/p95/p99, CPU, mạng, response size; kiểm tra lệnh chậm |

### 10.1. Những công cụ quan sát nên biết

Chạy trên instance thực hành mà bạn có quyền truy cập:

```bash
# Tổng quan đường xử lý và số kết nối:
redis-cli INFO server
redis-cli INFO clients
redis-cli INFO cpu

# Những lệnh gây thời gian thực thi đáng kể:
redis-cli SLOWLOG LEN
redis-cli SLOWLOG GET 10
redis-cli INFO commandstats

# Lưu bền, bộ nhớ, lượng khóa hết hạn và eviction:
redis-cli INFO persistence
redis-cli INFO memory
redis-cli INFO stats

# Dấu hiệu latency monitor (chỉ hữu ích khi đã bật thu thập):
redis-cli LATENCY LATEST
redis-cli LATENCY DOCTOR

# Nếu sử dụng replication:
redis-cli INFO replication
```

**Cách đọc:**

- `SLOWLOG` tập trung vào **thời gian thực thi lệnh trong Redis**, không bao gồm toàn bộ thời gian chờ network hay trả dữ liệu về client. SLOWLOG trống **không chứng minh** client không trải nghiệm latency cao.
- `LATENCY LATEST` và `LATENCY DOCTOR` cần bộ thu thập độ trễ được cấu hình; không có sự kiện không tự động chứng minh hệ thống không gặp jitter.
- `INFO persistence` cho thấy trạng thái BGSAVE/AOF rewrite và một số dấu hiệu fsync; kết hợp với biểu đồ disk I/O và RAM để giải thích.
- `INFO cpu`, `INFO clients` và `INFO commandstats` giúp khoanh vùng số client, tải CPU và loại lệnh đang phổ biến. Chúng là **đầu mối**, cần kết hợp đo ở ứng dụng để kết luận.

Để quan sát thêm, `redis-cli --latency` có thể đo round-trip trên một kết nối. Đây là phép đo qua client/network, không chỉ thời gian xử lý lệnh ở server.

### 10.2. Đọc p95/p99 thay vì chỉ trung bình

Một tác vụ `fork` đôi khi xảy ra rất ngắn nhưng làm tăng độ trễ ở đuôi phân phối. Nếu chỉ nhìn trung bình, có thể bỏ qua ảnh hưởng với người dùng. Hãy ghi nhận **p50, p95, p99**, thời điểm RDB/AOF, độ bận CPU, network và disk I/O trong cùng một khoảng thời gian.

Một phép thử `SET`/`GET` đơn giản cũng chưa đủ đánh giá môi trường có Hash lớn, Stream tăng trưởng, nhiều client, replica hoặc Cluster. Cần workload giống thực tế về kích thước giá trị, số kết nối, tần suất ghi, TTL và cách đọc dữ liệu.

## 11. Kịch bản thực hành: hệ thống cache có TTL và persistence

Giả sử một dịch vụ Java dùng Redis để cache sản phẩm và đếm lượt xem. Redis vừa phục vụ hàng nghìn request vừa bật AOF hoặc RDB theo chính sách vận hành.

```bash
redis-cli SET cache:product:9 "{\"name\":\"Keyboard\",\"price\":120}" EX 300
redis-cli INCR stats:product:9:views
redis-cli TTL cache:product:9
redis-cli GET cache:product:9

# Thực hành xóa một khóa cache đã biết:
redis-cli UNLINK cache:product:9

# Xem công việc nền liên quan:
redis-cli INFO memory
redis-cli INFO persistence
redis-cli INFO stats
```

Hãy lần theo đường đi:

1. **`SET ... EX 300`**: Redis nhận lệnh qua network, cập nhật khóa và TTL trên đường thực thi lệnh. Lệnh trả `OK` khi việc cập nhật logic đã hoàn tất; việc lưu bền phụ thuộc cấu hình.
2. **`INCR`**: việc tăng bộ đếm là thao tác nguyên tử của lệnh trên luồng xử lý dữ liệu; hai client không cùng sửa dở một giá trị.
3. **`TTL`**: trả thời gian còn lại cho khóa; một lượt active expiration có thể dọn khóa đã hết hạn về sau.
4. **`UNLINK`**: xóa khóa khỏi keyspace; một phần bộ nhớ của đối tượng có thể được xử lý ở BIO thay vì giữ luồng chính chờ.
5. **Persistence**: nếu Redis cần snapshot, child có thể ghi RDB song song với Redis cha; nếu AOF bật, fsync tuân theo cấu hình. Phản hồi `SET` không có nghĩa các job này đã hoàn tất.
6. **Ứng dụng client**: thời gian request người dùng cảm nhận bao gồm thời gian mạng, xếp hàng, thực thi lệnh, trả phản hồi và phần xử lý phía Java. Nếu replica được dùng để đọc, độ trễ replication có thể làm giá trị chưa được cập nhật.

Từ kịch bản này, có ba quyết định thiết kế rõ ràng: đặt TTL để giới hạn vòng đời cache, dùng lệnh nguyên tử cho counter và chọn persistence/replication theo yêu cầu mất dữ liệu chấp nhận được. I/O threads hoặc BIO chỉ là những thành phần hỗ trợ vận hành của quyết định đó.

## 12. Bảng phân loại nhanh các thao tác dễ nhầm

| Hoạt động | Đường xử lý điển hình | Kết luận quan trọng |
| --- | --- | --- |
| `GET` / `SET` / `INCR` / `HSET` | Luồng thực thi lệnh chính | Nguyên tử ở cấp lệnh; vẫn có chi phí phụ thuộc dữ liệu |
| Đọc request / gửi response trên socket | Event loop; có thể có I/O threads | Song song hóa I/O không đồng nghĩa song song hóa toàn bộ command |
| `BLPOP` khi chưa có dữ liệu | Client ở trạng thái chờ được Redis quản lý | Các client khác vẫn có thể được phục vụ |
| `KEYS *`, truy vấn cấu trúc rất lớn | Đường thực thi lệnh | Có thể chặn event loop lâu; cần tránh trên keyspace lớn |
| `UNLINK` với giá trị lớn | Tách khóa ở luồng chính; có thể lazy-free ở BIO | Khóa biến mất trước khi RAM hoàn toàn được thu hồi |
| `FLUSHDB ASYNC` | Xóa logic và dọn bộ nhớ bất đồng bộ | Có thể giải phóng dần; vẫn là lệnh phá hủy dữ liệu |
| `BGSAVE` | Parent fork child, child tạo RDB | Parent tiếp tục phục vụ; vẫn có chi phí fork/COW/đĩa |
| `BGREWRITEAOF` | Background child tạo lại AOF | Rewrite không phải lệnh ghi mới thông thường |
| AOF `fsync` với `everysec` | Thường qua đường background fsync | Không cam kết mọi lệnh vừa trả `OK` đã bền vững |
| Quét TTL chủ động | Công việc định kỳ trên event loop | “Định kỳ” không nhất thiết là worker thread |
| Eviction khi vượt `maxmemory` | Có thể diễn ra trên đường xử lý lệnh | Lazy-free có thể giảm chi phí thu hồi, không loại bỏ mọi chi phí |
| Replication | Network, buffer, và đôi khi cơ chế snapshot nền | Bản sao có thể trễ; không mặc định đồng bộ ngay |

## 13. Câu hỏi vận dụng kèm đáp án

**Câu 1.** Một nhóm bật `io-threads 4`, nhưng vẫn thấy `KEYS *` làm mọi request chậm. Vì sao?

**Trả lời:** I/O threads chủ yếu giúp các bước mạng được hỗ trợ; `KEYS *` vẫn thực hiện quét keyspace trên đường xử lý lệnh và có thể tiêu tốn nhiều thời gian. Nên thay đổi thiết kế truy vấn, ví dụ dùng `SCAN` từng đợt cho công việc duyệt khóa, và không xem cấu hình I/O threads là cách chữa lệnh nặng.

**Câu 2.** Gọi `UNLINK big:hash` trả thành công, `EXISTS big:hash` đã bằng `0`, nhưng RSS của tiến trình chưa giảm. Có mâu thuẫn không?

**Trả lời:** Không. Khóa có thể đã bị gỡ khỏi keyspace trong khi việc giải phóng bộ nhớ còn đang chờ BIO; ngoài ra bộ cấp phát bộ nhớ và hệ điều hành có thể giữ những trang đã giải phóng để tái sử dụng. Cần xem `lazyfree_pending_objects`, `used_memory` và RSS trước khi kết luận rò rỉ.

**Câu 3.** Lệnh `BGSAVE` trả phản hồi cho biết đã bắt đầu. Có thể ngay lập tức khẳng định tệp RDB mới hoàn thành không?

**Trả lời:** Không. Cần theo dõi `rdb_bgsave_in_progress` và trạng thái lần lưu gần nhất. Việc tạo child, ghi snapshot và kết thúc đều có thể xảy ra sau phản hồi.

**Câu 4.** Một khóa cache có TTL đã hết hạn, vì sao Redis chưa thu hồi toàn bộ bộ nhớ dành cho khóa đó ngay tại giây cuối cùng?

**Trả lời:** Redis phát hiện hết hạn theo cơ chế passive hoặc active expiration; phần giải phóng cũng có thể được xử lý lazy-free. Tính hợp lệ của khóa và thời điểm trả tài nguyên bộ nhớ là hai khía cạnh khác nhau.

**Câu 5.** SLOWLOG ít lệnh chậm, nhưng ứng dụng Java đo p99 rất cao đúng lúc AOF rewrite. Nên kiểm tra gì?

**Trả lời:** Kiểm tra `INFO persistence`, dấu hiệu `fork`, COW, I/O đĩa, RAM, CPU, network và số client; so sánh biểu đồ cùng thời điểm. SLOWLOG không bao quát toàn bộ thời gian đi qua mạng và hệ điều hành.

**Câu 6.** Hai client đồng thời `INCR` bộ đếm, trong khi một replica nhận dữ liệu bất đồng bộ. Có thể khẳng định điều gì?

**Trả lời:** Trên primary, mỗi `INCR` hợp lệ là một lệnh nguyên tử, nên hai lượt tăng không ghi đè nhau theo kiểu đọc–sửa–ghi từ client. Nhưng replica có thể hiển thị giá trị cũ cho tới khi nhận được thay đổi; tính nguyên tử trên primary không tự tạo tính nhất quán tức thì giữa các node.

## 14. Ghi nhớ

- **Đường lệnh chính** giải quyết phần lớn thao tác dữ liệu của Redis OSS thông dụng; hiệu quả của nó đến từ thực thi ngắn, cấu trúc dữ liệu phù hợp và ít tranh chấp khóa giữa worker thực thi lệnh.
- **I/O threads** hỗ trợ mạng; **BIO threads** hỗ trợ một số tác vụ I/O hoặc giải phóng bộ nhớ; **child process** thường phục vụ BGSAVE/AOF rewrite. Ba cơ chế này có vai trò và chi phí khác nhau.
- **Background không đồng nghĩa không gây độ trễ**: `fork`, copy-on-write, fsync, I/O đĩa, mạng, lịch của hệ điều hành và job backlog đều có thể ảnh hưởng Redis.
- **Expire, eviction và bảo trì định kỳ** có thể diễn ra ở event loop hoặc đường thực thi lệnh. Cần xác định công việc thực tế thay vì giả định mọi tác vụ không do client gọi đều chạy trên thread nền.
- **Phản hồi thành công, bộ nhớ đã thu hồi, bản sao đã cập nhật và dữ liệu đã bền vững** là bốn sự kiện có ngữ nghĩa khác nhau. Thiết kế cache, giao dịch, replication và lưu bền phải phân biệt chúng.
- Khi điều tra độ trễ, kết hợp **SLOWLOG + LATENCY + INFO + đo từ Java client + số liệu CPU/RAM/đĩa/mạng** trước khi kết luận cần tăng số I/O threads hay tăng số node.

Nắm vững những ranh giới xử lý này sẽ giúp lựa chọn cấu trúc String/Hash/Set/Sorted Set/Stream, đặt TTL, thiết kế cache, điều chỉnh persistence và replication, đồng thời nhận diện nút thắt thật sự trong quá trình chẩn đoán hiệu năng Redis.


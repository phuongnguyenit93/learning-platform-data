# Vai trò hệ điều hành, CPU, RAM và ổ đĩa trong kiến trúc xử lý Redis

Redis là hệ thống dữ liệu khóa–giá trị hoạt động chủ yếu trong bộ nhớ, hỗ trợ các cấu trúc String, Hash, Set, Sorted Set, List và Streams. Ở mức ứng dụng, ta thường thấy Redis qua những lệnh như `GET`, `SET`, `HGET` hoặc `ZADD`. Ở mức hạ tầng, tốc độ và khả năng phục hồi của các lệnh đó phụ thuộc trực tiếp vào **hệ điều hành, CPU, RAM, thiết bị lưu trữ và mạng**.

Trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`, việc hiểu kiến trúc xử lý này giúp thiết kế cache, TTL, persistence, replication, Redis Cluster và Java client phù hợp; đồng thời giúp phân biệt nguyên nhân khi ứng dụng gặp chậm, hết bộ nhớ hoặc mất dữ liệu sau sự cố.

**Mục tiêu học tập:** sau bài này, bạn có thể giải thích đường đi của một lệnh Redis qua hệ điều hành và event loop, phân biệt nhiệm vụ của CPU/RAM/đĩa, mô tả chi phí của snapshot và AOF, dự trù tài nguyên và kiểm tra các chỉ số vận hành tương ứng.

## 1. Bức tranh tổng thể: Redis đứng trên hệ điều hành

Một lệnh Redis không đi thẳng từ ứng dụng vào RAM. Hệ điều hành cung cấp socket, TCP/IP, lập lịch tiến trình, quản lý bộ nhớ ảo, hệ thống tệp và thao tác I/O. Redis dùng các khả năng đó để tiếp nhận yêu cầu, thao tác dữ liệu và ghi trạng thái cần lưu bền.

```mermaid
flowchart TB
    Client["Ứng dụng Java / client Redis"] -->|"TCP: lệnh RESP"| OSNet["Hệ điều hành: network stack, socket buffers"]
    OSNet --> Loop["Redis: event loop, nhận yêu cầu và trả phản hồi"]
    Loop -->|"Thực thi phần lớn lệnh"| CPU["CPU: xử lý lệnh, cấu trúc dữ liệu"]
    CPU <-->|"Đọc/ghi keyspace"| RAM["RAM: key, value, metadata, buffers"]
    Loop -->|"Tác vụ nền khi cần"| BG["Background jobs / tiến trình con"]
    RAM -->|"Snapshot RDB qua tiến trình con"| BG
    BG -->|"Ghi tệp, rewrite"| FS["Hệ điều hành: page cache, filesystem, I/O"]
    Loop -->|"AOF: ghi dữ liệu theo chính sách"| FS
    FS --> Disk[("SSD / HDD / volume lưu trữ")]
    OSNet -->|"Phản hồi TCP"| Client
```

Sơ đồ có tính khái quát: việc phân công I/O mạng, AOF và tác vụ nền có thể thay đổi theo phiên bản và cấu hình. Điểm quan trọng là **đa số thao tác trên keyspace diễn ra trong RAM**, còn đĩa được dùng chủ yếu cho lưu bền và khôi phục, không phải để đọc lại dữ liệu từ đĩa trong mỗi lệnh `GET`.

| Thành phần | Vai trò chính với Redis | Dấu hiệu trục trặc thường gặp |
| --- | --- | --- |
| **Hệ điều hành** | Socket/TCP, lịch CPU, bộ nhớ ảo, page cache, filesystem, tiến trình | Nhiều context switch, thiếu file descriptor, swap, áp lực cgroup |
| **CPU** | Giải mã lệnh, tìm khóa, cập nhật cấu trúc dữ liệu, chạy script, mã hóa/phân phối dữ liệu | Lệnh lớn, event loop bị chặn, CPU bị giới hạn, p99 latency tăng |
| **RAM** | Giữ keyspace và các cấu trúc đang phục vụ, client buffers, replication buffers | OOM, eviction, fragmentation, tăng RSS, fork khó thành công |
| **Đĩa** | Chứa snapshot RDB, AOF và các bản sao phục vụ khôi phục | `fsync` chậm, hết dung lượng, rewrite lâu, lỗi persistence |
| **Mạng** | Chuyển yêu cầu/phản hồi, replication, trao đổi cluster | RTT cao, packet loss, băng thông hoặc kết nối bị nghẽn |

## 2. Hệ điều hành: nền tảng cho networking và event loop

### 2.1. Socket, TCP và cơ chế chờ I/O hiệu quả

Redis nhận lệnh từ client thông qua kết nối mạng, thường là TCP. Hệ điều hành đảm nhiệm việc nhận gói tin, tập hợp thành luồng byte, lưu vào socket buffers và thông báo cho Redis khi socket sẵn sàng đọc/ghi.

Thay vì cần một luồng riêng chỉ để chờ từng kết nối, Redis sử dụng kiến trúc **event loop** và cơ chế báo sự kiện I/O do hệ điều hành cung cấp, chẳng hạn `epoll` trên Linux hoặc `kqueue` trên một số hệ Unix. Event loop đăng ký và xử lý nhiều socket có dữ liệu sẵn sàng.

Một đường đi đơn giản:

1. Ứng dụng Java gửi lệnh `GET product:42` qua kết nối Redis.
2. TCP/IP stack của hệ điều hành nhận byte và đưa dữ liệu vào vùng đệm socket.
3. Redis nhận sự kiện socket có thể đọc, phân tích giao thức Redis (RESP) và xác định lệnh.
4. Redis tra khóa trong cấu trúc dữ liệu tại RAM, tạo phản hồi.
5. Redis và hệ điều hành gửi phản hồi qua socket về client.

Thời gian mà client quan sát được gồm **network round trip + thời gian chờ trong Redis + thời gian thực thi + truyền/đọc phản hồi**. Việc Redis xử lý nhanh ở server không bảo đảm độ trễ client thấp nếu mạng hoặc ứng dụng đang nghẽn.

### 2.2. File descriptor, kết nối và bộ đệm

Mỗi socket tiêu thụ tài nguyên hệ điều hành, thường gồm **file descriptor (FD)** và bộ đệm. Nhiều client kết nối cùng lúc làm tăng số FD và mức dùng RAM, ngay cả khi từng client gửi ít lệnh.

Những tham số/cấu hình liên quan:

- `maxclients` giới hạn số kết nối client Redis chấp nhận; mức thực tế còn phụ thuộc giới hạn FD của tiến trình do hệ điều hành cấp.
- `tcp-backlog` và thiết lập networking của hệ điều hành ảnh hưởng hàng đợi kết nối; cần phân biệt với giới hạn kết nối đã được accept.
- `timeout` và `tcp-keepalive` có thể giúp quản lý kết nối nhàn rỗi hoặc phát hiện kết nối chết, tùy yêu cầu ứng dụng.
- Client pool cho Java giúp tái sử dụng kết nối khi thư viện/client và kiểu sử dụng yêu cầu; không nên liên tục mở TCP connection cho mỗi thao tác ngắn.

Trong ứng dụng Spring/Lettuce, cách dùng kết nối thường có cơ chế chia sẻ kết nối an toàn theo thiết kế client; pooling chỉ cần cho các trường hợp thích hợp như kết nối blocking hoặc yêu cầu cô lập. Không nên mở pool thật lớn với suy nghĩ càng nhiều kết nối sẽ càng tăng tốc.

### 2.3. CPU scheduling và tiến trình con

Hệ điều hành phân phối thời gian CPU giữa Redis, tiến trình ứng dụng, kernel và những dịch vụ khác. Nếu Redis chạy trên VM hoặc container có giới hạn CPU, tiến trình có thể **bị throttle** dù máy vật lý còn tài nguyên.

Hệ điều hành cũng tham gia xử lý `fork` khi Redis tạo tiến trình con cho snapshot RDB hoặc AOF rewrite. `fork` tạo không gian địa chỉ ảo cho tiến trình con và dùng *copy-on-write* để giảm việc sao chép ngay lập tức; tuy nhiên việc tạo process và quản lý các trang bộ nhớ vẫn có chi phí.

## 3. CPU: xử lý lệnh nhanh nhưng không phải mọi việc đều song song

### 3.1. “Redis single-threaded” nghĩa là gì?

Trong kiến trúc Redis truyền thống, **phần lớn lệnh trên keyspace được thực thi tuần tự trên luồng xử lý chính**. Vì mỗi lệnh chỉ cần thao tác trên cấu trúc dữ liệu trong RAM, Redis tránh được nhiều chi phí locking khi thực thi lệnh.

Điều này **không có nghĩa Redis chỉ dùng đúng một luồng hoặc một core cho mọi hoạt động**:

- Redis có các tác vụ nền như giải phóng bộ nhớ bất đồng bộ trong một số tình huống, lưu AOF và các hoạt động duy trì khác.
- Một số phiên bản/cấu hình hỗ trợ I/O threads cho những phần việc mạng; việc thực thi phần lớn lệnh trên keyspace vẫn được tuần tự hóa qua đường xử lý chính.
- Snapshot RDB hoặc AOF rewrite có thể tạo tiến trình con; hệ điều hành có thể lập lịch tiến trình con trên core khác.

Vì vậy, thêm CPU core **có thể** giúp tác vụ nền, I/O hoặc nhiều instance Redis, nhưng không tự động tăng tuyến tính khả năng xử lý một lệnh hay một hot key bị giới hạn bởi luồng thực thi chính.

### 3.2. Độ phức tạp thuật toán ảnh hưởng trực tiếp đến độ trễ

Không phải mọi lệnh Redis đều O(1). Ví dụ:

| Lệnh / mẫu thao tác | Chi phí cần để ý | Ảnh hưởng nếu dùng sai |
| --- | --- | --- |
| `GET key` / `SET key value` | Thông thường có chi phí trung bình thấp; còn phụ thuộc kích thước giá trị và truyền mạng | Value lớn vẫn làm tăng copy/serialization/network |
| `HGET hash field` | Truy xuất một trường trong Hash | Thường hiệu quả hơn trả về cả Hash |
| `HGETALL big_hash` | O(N) theo số trường | Có thể tạo phản hồi lớn, chiếm CPU và mạng |
| `SMEMBERS big_set` | O(N) theo số phần tử | Tăng thời gian phục vụ và kích thước phản hồi |
| `KEYS pattern` | Quét keyspace O(N) | Có thể chặn event loop trên dữ liệu lớn |
| `SCAN cursor` | Duyệt tăng dần theo các đợt | Giảm thời gian chặn mỗi đợt nhưng tổng số việc vẫn lớn |
| Lua script hoặc Redis Function lâu | Thời gian xử lý của script | Có thể ngăn các lệnh khác được thực thi trong khoảng đó |

`ZADD`, `ZREM`, các lệnh Sorted Set, Stream hay tập hợp có độ phức tạp phụ thuộc số phần tử/kiểu thao tác; khi thiết kế leaderboard, queue hoặc cache, cần xem độ phức tạp **của đúng lệnh đang dùng**.

Ví dụ:

```redis
# Đọc một trường thay vì toàn bộ Hash lớn
HGET user:42:profile displayName

# Tìm danh sách top 10 trong Sorted Set thay vì tải toàn bộ leaderboard
ZREVRANGE leaderboard:season:7 0 9 WITHSCORES
```

Nếu một lệnh tốn 200 ms trên luồng thực thi chính, các request khác có thể phải đợi trong khoảng đó, kể cả khi chúng chỉ cần `GET` một key nhỏ. Đây là lý do cần theo dõi **p95/p99 latency** và slow log, thay vì chỉ nhìn throughput trung bình.

### 3.3. Khi CPU trở thành nút thắt

Những nguyên nhân thường gặp: lệnh O(N), hot key, Lua script lâu, mã hóa/giải mã giá trị lớn, số lượng lệnh quá cao, xử lý giao thức và băng thông mạng. Tạo snapshot hoặc rewrite trong thời điểm tải cao còn khiến Redis và tiến trình nền cạnh tranh CPU.

Có thể kiểm tra:

```bash
redis-cli INFO cpu
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
redis-cli LATENCY DOCTOR
```

`SLOWLOG` ghi thời gian thực thi lệnh theo cách Redis đo tại server; nó **không bao gồm mọi yếu tố của network latency**. Vì vậy slow log trống không chứng minh toàn bộ request client đang nhanh. Phải so sánh với metric ở ứng dụng và mạng.

## 4. RAM: nơi chứa dữ liệu đang phục vụ

RAM là yếu tố khác biệt lớn của Redis so với nhiều cơ sở dữ liệu dựa trên ổ đĩa. Keyspace trong RAM bao gồm tên khóa, kiểu dữ liệu, các giá trị, bảng tra cứu và metadata phục vụ expiration/eviction.

Một cấu hình Redis dùng RAM cho nhiều nhóm:

| Nhóm sử dụng RAM | Ví dụ |
| --- | --- |
| Dữ liệu và metadata của keyspace | String, Hash, Set, Sorted Set, Stream, TTL |
| Bộ đệm network | Input/output buffers của client và các kết nối |
| Replication | Buffer cho việc đồng bộ và truyền thay đổi đến replica |
| Memory allocator | Overhead cấp phát và fragmentation |
| Chi phí nền | Copy-on-write khi tạo RDB hoặc rewrite, dữ liệu tạm và các tác vụ liên quan |

### 4.1. `used_memory` khác `used_memory_rss`

`used_memory` là mức sử dụng bộ nhớ theo bộ cấp phát mà Redis theo dõi; `used_memory_rss` là dung lượng resident theo hệ điều hành. Hai con số có thể khác nhau do fragmentation, hành vi allocator, page cache không nằm cùng phạm vi đo hoặc cách hệ điều hành quản lý bộ nhớ.

Ví dụ, ứng dụng xóa nhiều key lớn nhưng RSS không giảm ngay về mức mong đợi vì allocator giữ lại vùng đã cấp phát để tái sử dụng. Ngược lại, một tiến trình có nhiều bộ nhớ ảo được ánh xạ không có nghĩa mọi trang đều đang cư trú trong RAM vật lý.

```bash
redis-cli INFO memory
redis-cli MEMORY STATS
redis-cli MEMORY DOCTOR

# Đo footprint ước lượng cho một key cụ thể
redis-cli MEMORY USAGE user:42:profile
```

Các chỉ số như `used_memory`, `used_memory_rss`, `mem_fragmentation_ratio` và `allocator_*` giúp nhận diện mức tiêu thụ và hiệu ứng phân mảnh; cần đọc chúng trong ngữ cảnh tổng bộ nhớ và cách Redis được triển khai.

### 4.2. `maxmemory` và eviction

`maxmemory` là giới hạn Redis dùng để quyết định khi nào áp dụng chính sách thu hồi bộ nhớ hoặc báo lỗi trên một số thao tác; **không phải một giới hạn cứng cho mọi byte RAM thực tế của cả tiến trình**. Redis có thể cần bộ nhớ cho hệ thống, client buffers, replication và công việc nền ngoài phần dữ liệu được tính để eviction.

| Chính sách | Hành vi chính | Phù hợp khi |
| --- | --- | --- |
| `noeviction` | Từ chối các thao tác cấp phát bị giới hạn thay vì tự loại bỏ key | Dữ liệu không được phép mất do eviction, client biết xử lý lỗi |
| `allkeys-lru` / `allkeys-lfu` | Chọn key để loại bỏ theo ước lượng sử dụng gần đây/tần suất | Cache có nguồn dữ liệu tái tạo |
| `volatile-ttl` | Chỉ chọn key có TTL, ưu tiên những key sắp hết hạn | Tập key có TTL phù hợp và có thể loại bỏ |

Redis không dùng ổ đĩa như một tầng cache tự động khi `maxmemory` đầy. **Key bị eviction khỏi Redis không còn được truy vấn trở lại từ RDB/AOF như một “bản trên đĩa”.** Với dữ liệu lâu dài không thể tái tạo, cần đánh giá nguồn dữ liệu chính và chính sách retention thích hợp.

### 4.3. Swap, memory pressure, NUMA và giới hạn container

Hệ điều hành có thể swap các trang bộ nhớ ít được dùng ra ổ đĩa. Điều này đặc biệt bất lợi cho Redis: một lệnh vốn dựa vào truy cập RAM nhanh có thể phải chờ page fault để kéo dữ liệu từ đĩa, tạo các đợt độ trễ rất cao.

Một số yếu tố vận hành đáng chú ý:

- **Swap:** cần quan sát hoạt động swap-in/swap-out và major page faults; không nên coi swap là cách thường xuyên mở rộng dung lượng keyspace Redis.
- **Transparent Huge Pages (THP), trên Linux:** có thể làm tăng chi phí bộ nhớ/latency với một số workload liên quan `fork` và copy-on-write; Redis thường có khuyến nghị cấu hình hệ điều hành tương ứng. Cần kiểm tra trên phiên bản OS và môi trường thực tế.
- **Memory overcommit, trên Linux:** ảnh hưởng khả năng `fork` cho RDB/AOF rewrite; nếu không cấu hình phù hợp, tiến trình có thể gặp lỗi fork dù tổng bộ nhớ chưa thực sự dùng hết.
- **NUMA:** trên máy nhiều socket, vị trí CPU và trang RAM có thể ảnh hưởng độ trễ truy cập; cân nhắc locality khi khối lượng công việc lớn.
- **Container/cgroup:** OOM killer có thể dừng tiến trình nếu vượt giới hạn container, kể cả khi máy host còn RAM. Giới hạn container và `maxmemory` phải được thiết kế cùng nhau.

Những thiết lập kernel nêu trên là vấn đề vận hành phụ thuộc hạ tầng; không nên áp dụng một giá trị sysctl hàng loạt khi chưa kiểm tra hướng dẫn của phiên bản Redis, hệ điều hành và nền tảng triển khai.

## 5. Ổ đĩa: nơi lưu trạng thái để có thể phục hồi

**Redis vẫn đọc và xử lý keyspace chủ yếu trong RAM khi bật persistence.** Ổ đĩa lưu thông tin cần thiết cho khởi động lại hoặc phục hồi, chứ không tự thay RAM bằng cơ chế truy xuất từng key từ SSD.

### 5.1. RDB: snapshot

RDB tạo ảnh chụp dữ liệu tại một thời điểm, thường nhờ tác vụ `BGSAVE`. Trong môi trường hỗ trợ `fork`, tiến trình con ghi snapshot trong khi tiến trình chính tiếp tục xử lý request. Bản snapshot được hoàn tất và thay thế theo quy trình an toàn của Redis.

**Tác động tài nguyên:** CPU cho tiến trình con, I/O ghi tệp, bộ nhớ và chi phí copy-on-write trong lúc keyspace bị sửa. Những thay đổi sau snapshot gần nhất có thể không có trong bản khôi phục nếu hệ thống crash trước snapshot kế tiếp.

### 5.2. AOF: nhật ký thay đổi

AOF lưu thông tin các thao tác ghi để dựng lại trạng thái khi Redis khởi động. Việc ghi và đồng bộ dữ liệu xuống thiết bị lưu trữ phụ thuộc `appendfsync`:

| Chính sách | Cách hoạt động ở mức ý tưởng | Đánh đổi |
| --- | --- | --- |
| `always` | Yêu cầu đồng bộ với mỗi thao tác ghi liên quan | Giảm cửa sổ mất dữ liệu, tăng áp lực I/O và độ trễ |
| `everysec` | Đồng bộ định kỳ, thường khoảng mỗi giây | Cân bằng phổ biến; vẫn có thể mất các ghi rất gần lúc crash |
| `no` | Để hệ điều hành quyết định lịch đồng bộ | Ít kiểm soát hơn với thời điểm dữ liệu thực sự bền vững |

`write()` vào file không đồng nghĩa mọi byte đã nằm an toàn trên thiết bị vật lý: dữ liệu có thể đang ở **page cache của hệ điều hành**. `fsync()` yêu cầu đồng bộ theo ngữ nghĩa filesystem/hệ điều hành và chính sách lưu trữ; bản thân lệnh này vẫn phụ thuộc trạng thái thiết bị và hạ tầng.

AOF được **rewrite** để tránh lịch sử thao tác tăng mãi. Trên các phiên bản Redis mới, AOF có thể có tệp nền và các tệp tăng dần đi cùng metadata/manifest. Khi backup, cần dùng quy trình phù hợp định dạng và phiên bản, không mặc định chỉ cần chép một file đơn lẻ.

### 5.3. Đĩa chậm ảnh hưởng gì đến Redis?

Độ trễ `fsync`, disk queue, throughput, dung lượng trống và filesystem đều quan trọng. Đĩa nghẽn có thể khiến thao tác lưu bền kéo dài hoặc tác động đến độ trễ theo đường xử lý AOF, dù bản thân tra cứu khóa vẫn diễn ra trong RAM.

Ngoài ra, RDB/AOF rewrite kéo dài làm tiến trình con tồn tại lâu hơn. Nếu dữ liệu liên tục thay đổi, nhiều trang bộ nhớ bị copy-on-write trong thời gian đó, khiến **I/O chậm gián tiếp làm RAM tăng**.

Một hệ thống có SSD nhanh nhưng hết dung lượng vẫn gặp lỗi persistence. Cần theo dõi dung lượng trống, lỗi ghi, thời gian lưu nền và diễn tập restore. Replication nâng tính sẵn sàng nhưng không thay thế backup độc lập và không bảo đảm mọi ghi vừa được xác nhận đều tồn tại sau failover.

## 6. CPU, RAM và đĩa liên quan nhau như thế nào khi `BGSAVE` chạy?

Giả sử Redis đang có dữ liệu trong RAM và ứng dụng liên tục cập nhật các key:

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Parent as Redis chính
    participant Child as Redis child (BGSAVE)
    participant OS as Hệ điều hành/RAM
    participant Disk as Ổ đĩa
    App->>Parent: SET session:42 value
    Parent->>OS: Cập nhật dữ liệu RAM
    Parent->>Child: fork để tạo snapshot
    Note over Parent,Child: Ban đầu chia sẻ nhiều trang qua copy-on-write
    Child->>Disk: Ghi trạng thái snapshot RDB
    App->>Parent: SET session:42 newValue
    Parent->>OS: Ghi trang bị thay đổi, phát sinh copy-on-write
    OS-->>Parent: Có thể tăng lượng RAM cần dùng
    Disk-->>Child: Snapshot hoàn tất
    Child-->>Parent: Báo kết quả
```

**Điều xảy ra đồng thời:**

1. **CPU:** tiến trình chính tiếp tục thực thi lệnh; tiến trình con tiêu thụ CPU cho việc tạo snapshot.
2. **RAM:** lúc `fork` các trang thường được chia sẻ; khi tiến trình chính thay đổi dữ liệu, trang tương ứng có thể được sao chép theo cơ chế copy-on-write.
3. **Đĩa:** child ghi bản snapshot; tốc độ ghi và khả năng đáp ứng của filesystem quyết định công việc nền hoàn tất nhanh hay chậm.
4. **Hệ điều hành:** tạo và lên lịch tiến trình, quản lý bộ nhớ ảo/COW, page cache và thực hiện I/O.

Với workload có nhiều thay đổi và snapshot/rewrite kéo dài, bộ nhớ tăng thêm có thể đáng kể. Đây là một trong các lý do cần **headroom RAM**, không phân bổ toàn bộ RAM của host cho `maxmemory`.

Ví dụ định tính: hai Redis instance cùng giữ 2 GiB dữ liệu nhưng có thể cần mức RAM dự phòng khác nhau nếu instance A chỉ đọc cache còn instance B liên tục ghi, tạo RDB/AOF rewrite và có nhiều replica/client.

## 7. Khi nào nút thắt nằm ở CPU, RAM, đĩa hay mạng?

Một triệu lệnh `GET` nhỏ không tương đương một triệu lệnh truyền những giá trị nhiều MB; cũng không tương đương hàng nghìn lệnh quét một cấu trúc lớn. Nên xem triệu chứng và các phép đo cùng nhau:

| Triệu chứng | Khả năng liên quan | Nên kiểm tra đầu tiên |
| --- | --- | --- |
| P99 tăng, CPU luồng chính gần bão hòa | Lệnh nặng, script lâu, hot key, nhiều lệnh nhỏ | `INFO cpu`, `SLOWLOG`, `INFO commandstats`, profile ứng dụng |
| `used_memory` tăng, xảy ra eviction | Dữ liệu tăng, TTL không phù hợp, giới hạn bộ nhớ | `INFO memory`, `INFO stats`, cấu hình `maxmemory-policy` |
| RSS lớn hơn mức mong đợi | Fragmentation, allocator, memory overhead, hoạt động nền | `INFO memory`, RSS của OS, lịch sử fork/rewrite |
| Redis bị kill khi snapshot | Container hết RAM, COW, giới hạn cgroup, áp lực host | Log OOM của OS/container, headroom, thời điểm `BGSAVE` |
| Latency tăng khi AOF fsync hoặc rewrite | Storage I/O chậm, page cache/writeback, competing I/O | `INFO persistence`, latency event, disk metrics |
| Client chậm nhưng slow log ít lệnh | Network RTT, client pool, phản hồi lớn, TCP hoặc queue | P95/p99 client, RTT, số kết nối, bytes in/out |
| Replica trễ primary | Network, CPU, I/O hoặc áp lực trên replica | `INFO replication`, lưu lượng và backlog |

**Không suy luận chỉ từ một chỉ số.** Ví dụ CPU Redis thấp nhưng p99 cao có thể do hệ điều hành throttling CPU, swap, network hoặc client bị nghẽn. Đĩa vẫn có thể là nguyên nhân tăng latency dù Redis không đọc bản ghi từ đĩa cho từng `GET`.

### Các lệnh Redis quan sát hữu ích

```bash
# Tài nguyên Redis
redis-cli INFO cpu
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO clients
redis-cli INFO persistence
redis-cli INFO replication

# Thời gian lệnh và sự kiện độ trễ
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
redis-cli LATENCY DOCTOR

# Cấu hình giới hạn và lưu bền (có thể bị hạn chế bởi ACL)
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfsync
redis-cli CONFIG GET save
```

`LATENCY DOCTOR` có ích khi đã bật hệ thống giám sát latency event phù hợp; thiếu sự kiện không có nghĩa hệ thống chắc chắn không bị chậm. Số liệu `INFO` có cách đo và trường hiển thị thay đổi theo phiên bản, vì vậy cần đọc metric cùng tài liệu phiên bản Redis đang triển khai.

### Công cụ hệ điều hành (ví dụ Linux)

```bash
# CPU, chạy chờ, swap và bộ nhớ (các công cụ tùy hệ thống)
vmstat 1 5
free -h

# Nếu có gói sysstat: xem thời gian phản hồi và tải trên thiết bị lưu trữ
iostat -xz 1 3

# Dung lượng phân vùng và số lượng socket
df -h
ss -s

# Giới hạn file descriptor của shell (không nhất thiết là của dịch vụ Redis)
ulimit -n

# Thiết lập kernel liên quan đến fork và bộ nhớ (Linux)
sysctl vm.overcommit_memory
cat /sys/kernel/mm/transparent_hugepage/enabled
```

Lệnh `ulimit -n` trong shell chỉ phản ánh giới hạn của shell đó; Redis chạy qua systemd/Kubernetes có thể có giới hạn riêng. Tương tự, quan sát tài nguyên từ bên trong container có thể không phản ánh toàn bộ host. Các lệnh trên để **quan sát**, không phải hướng dẫn thay đổi cấu hình kernel ngay trên máy production.

## 8. Ví dụ thiết kế tài nguyên cho hai loại workload

### Trường hợp A — Redis làm cache sản phẩm

Yêu cầu: nhiều lượt đọc, phần lớn key có TTL và dữ liệu có thể lấy lại từ database nguồn. Khi RAM đầy, được phép bỏ một số cache entry để giảm tải.

Một cấu hình minh họa:

```conf
# Chỉ để minh họa trên instance cache riêng
maxmemory 4gb
maxmemory-policy allkeys-lfu
```

Điểm cần làm khi triển khai:

- Dự trù RAM host/container lớn hơn `maxmemory` để còn chỗ cho OS, buffer, allocator và tác vụ nền.
- Chọn TTL và cách invalidation để tránh cache cũ và cache stampede.
- Quan sát cache hit ratio, `evicted_keys` và độ trễ khi cache miss.
- Nếu cache có thể tái tạo từ nguồn, cân nhắc persistence dựa trên thời gian làm nóng lại cache và mục tiêu phục hồi; không mặc nhiên cần AOF.

### Trường hợp B — Redis giữ trạng thái cần khôi phục

Yêu cầu: bộ đếm hoặc trạng thái phiên quan trọng hơn cache, một số ghi không được phép mất do eviction. Hệ thống chấp nhận giới hạn mất dữ liệu theo chính sách đã đánh giá và có backup/restore.

Ví dụ:

```conf
# Chỉ để minh họa: điều chỉnh theo workload, RAM và mục tiêu RPO/RTO
maxmemory 4gb
maxmemory-policy noeviction
save 300 10
appendonly yes
appendfsync everysec
```

Cấu hình trên giúp lưu snapshot và AOF nhưng **không bảo đảm tuyệt đối không mất dữ liệu**. Với `appendfsync everysec`, các cập nhật sát thời điểm sự cố vẫn có thể chưa được đồng bộ; với `noeviction`, thao tác cần cấp phát mới có thể bị từ chối khi chạm giới hạn. Ứng dụng Java phải xử lý lỗi ghi và retry có kiểm soát, thay vì giả định Redis luôn trả `OK`.

Nếu chứa dữ liệu cần cam kết giao dịch rất chặt chẽ, cần xem xét hệ thống lưu trữ chính có ngữ nghĩa transaction/durability đáp ứng nghiệp vụ; Redis có thể đóng vai trò lớp tăng tốc hoặc trạng thái bổ trợ.

Hai ví dụ đều dùng `4gb` để làm rõ cú pháp, **không phải khuyến nghị dùng 4 GB cho mọi máy**. Giới hạn phù hợp phải dựa trên số key, phân bố kích thước, client buffers, replication, độ tăng trưởng và mức memory headroom trong lúc fork.

## 9. Mô hình thử nghiệm để kiểm chứng kiến trúc

Trên một instance Redis thực hành **tách biệt production**, có thể quan sát thay đổi RAM, CPU và persistence trước/sau các thao tác:

```bash
# 1. Quan sát trạng thái ban đầu
redis-cli INFO memory
redis-cli INFO persistence
redis-cli INFO cpu

# 2. Ghi một số dữ liệu nhỏ
redis-cli SET lab:architecture:counter 0
redis-cli INCR lab:architecture:counter
redis-cli HSET lab:architecture:user:42 name Mai score 100
redis-cli EXPIRE lab:architecture:user:42 600

# 3. Xem keyspace và TTL
redis-cli GET lab:architecture:counter
redis-cli HGETALL lab:architecture:user:42
redis-cli TTL lab:architecture:user:42
redis-cli MEMORY USAGE lab:architecture:user:42

# 4. Xem kết quả thống kê sau ghi
redis-cli INFO memory
redis-cli INFO cpu
redis-cli INFO persistence
```

Có thể thử tạo một snapshot bằng `BGSAVE` **chỉ trên instance thực hành** rồi theo dõi `rdb_bgsave_in_progress`, `rdb_last_bgsave_status`, `rdb_last_save_time` và dấu vết memory/RSS trong lúc dữ liệu thay đổi. Sau đó khởi động lại instance theo quy trình an toàn để quan sát restore.

Lưu ý: shutdown có kiểm soát có thể dẫn đến hành vi lưu khác với crash/mất nguồn. Không dùng thao tác tắt tiến trình đột ngột trên Redis đang phục vụ thật để chứng minh persistence.

### Câu hỏi tự kiểm tra

1. Vì sao tăng RAM có thể cải thiện độ ổn định của Redis ngay cả khi `used_memory` chưa chạm `maxmemory`?
2. Vì sao một lệnh `HGETALL` trả dữ liệu rất lớn có thể khiến các lệnh `GET` đơn giản của client khác bị chậm?
3. Khi `BGSAVE` chạy, CPU, RAM, đĩa và hệ điều hành tương tác thế nào? Vì sao COW có thể làm tăng mức RAM?
4. `appendfsync everysec` đã bật thì lệnh `SET` được xác nhận có luôn bền vững sau khi máy mất nguồn không?
5. Redis có CPU thấp và slow log trống, nhưng Java client vẫn có p99 latency cao. Bạn sẽ đo thêm những gì ở network, hệ điều hành và ứng dụng?
6. `maxmemory` bằng giới hạn RAM của container có thể gây ra rủi ro gì khi Redis fork hoặc các client buffers tăng?

**Kết luận:** hệ điều hành cung cấp socket, scheduling và quản lý bộ nhớ/I/O; **CPU** thực thi lệnh và tác vụ nền; **RAM** giữ keyspace để Redis có độ trễ thấp; **ổ đĩa** lưu snapshot và nhật ký phục vụ khôi phục. Một vấn đề ở bất kỳ lớp nào đều có thể ảnh hưởng những lớp khác. Hiểu mối liên hệ đó giúp cấu hình Redis đúng với workload, chọn RDB/AOF và eviction hợp lý, đồng thời chẩn đoán hiệu năng dựa trên bằng chứng.

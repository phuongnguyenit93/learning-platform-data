# Dự phòng bộ nhớ cho nhân bản, lưu bền và tải tăng đột biến trong Redis

Redis xử lý dữ liệu chủ yếu trong RAM. Vì vậy, khi thiết kế một hệ thống cache, bộ đếm, hàng đợi Redis Streams hoặc kho khóa–giá trị dùng chung cho các dịch vụ Java, câu hỏi không chỉ là **“dataset chiếm bao nhiêu GiB?”** mà còn là **“cần dành bao nhiêu bộ nhớ để Redis tiếp tục hoạt động khi có replica đồng bộ, AOF rewrite, RDB snapshot hoặc lượng truy cập tăng đột biến?”**

Một cấu hình `maxmemory 12gb` trên máy có 12 GiB RAM **không phải** cấu hình an toàn. Redis còn cần bộ đệm kết nối, replication backlog, vùng đệm phục vụ replica/client, bộ nhớ khi fork và copy-on-write (COW), allocator overhead, những phần bộ nhớ do hệ điều hành quản lý và khoảng dự phòng cho tải bất thường. Nếu chỉ dựa vào `maxmemory`, ứng dụng có thể gặp tăng latency, lệnh ghi bị từ chối, replica rớt kết nối hoặc tiến trình bị **OOM killer** kết thúc ngay khi tưởng rằng Redis vẫn “chưa đầy”.

Bài học thuộc chương **Bộ nhớ và thu hồi** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`, kết nối với replication, AOF/RDB, Redis Cluster, TTL, eviction, Java client và giám sát hiệu năng. Mục tiêu là thiết kế một **memory budget có bằng chứng**, phân biệt giới hạn dữ liệu với giới hạn RAM thực tế, ước lượng chi phí nền, xác định điều kiện cảnh báo và kiểm thử an toàn trên Redis lab.

**Nguyên tắc:** `maxmemory` là **ngưỡng phục vụ chính sách quản lý/thu hồi bộ nhớ Redis**, không phải một tấm chắn cứng bảo đảm RSS, RAM host hoặc memory cgroup không bao giờ vượt quá con số đó.

## 1. Bốn lớp bộ nhớ thường bị đánh đồng

```mermaid
flowchart TD
    A["Redis key/value và cấu trúc dữ liệu"] --> U["used_memory: allocator theo Redis"]
    B["Metadata, client/replication buffers, internal state"] --> U
    U --> R["used_memory_rss: RAM resident của tiến trình"]
    F["Fragmentation / allocator pages"] --> R
    R --> H["RAM host hoặc memory cgroup"]
    C["Fork child + copy-on-write khi BGSAVE/BGREWRITEAOF"] --> H
    D["OS/kernel + filesystem page cache + dịch vụ khác"] --> H
```

Mỗi lớp trả lời một câu hỏi khác nhau:

| Lớp | Ý nghĩa | Ví dụ chỉ số |
| --- | --- | --- |
| **Dữ liệu ứng dụng** | String/Hash/Set/ZSET/Stream và metadata key | `used_memory_dataset`, `MEMORY USAGE` mẫu key |
| **Bộ nhớ Redis quản lý** | Dữ liệu, overhead, buffers nội bộ được Redis allocator ghi nhận | `used_memory`, `used_memory_overhead`, `mem_not_counted_for_evict` |
| **Resident của process** | Các trang RAM đang resident của Redis, có thể bao gồm fragmentation | `used_memory_rss`, `mem_fragmentation_ratio` |
| **Giới hạn hệ điều hành/container** | RAM cấp cho Redis và thành phần OS/cgroup liên quan | Docker/Kubernetes memory limit, RSS/cgroup usage |

**Không cộng bừa các trường trong `INFO memory`.** Nhiều trường là **thành phần con** của `used_memory` hoặc các dạng trình bày khác nhau của cùng lượng cấp phát. Ví dụ không cộng `used_memory_dataset + used_memory_overhead + used_memory` thành tổng, vì dễ đếm trùng.

### Vì sao giới hạn dataset không bằng giới hạn tiến trình?

Giả sử Redis đang giữ 9 GiB key/value nhưng dùng thêm replication buffers, allocator metadata, connection buffers và vùng resident chưa được trả lại OS. RAM tiến trình có thể vượt 9 GiB. Nếu cùng lúc có một tiến trình con đang tạo RDB/AOF base, hệ điều hành còn phải duy trì những trang **copy-on-write** bị sao chép khi Redis tiếp tục ghi.

Một hệ thống có thể gặp **OOM của cgroup** dù eviction policy vẫn hoạt động đúng với các key thuộc diện được thu hồi.

## 2. maxmemory điều khiển điều gì?

Cấu hình minh họa:

```conf
maxmemory 9gb
maxmemory-policy allkeys-lru
```

`maxmemory` đặt một ngưỡng để Redis áp dụng chính sách thu hồi hoặc từ chối thao tác cần thêm bộ nhớ. `maxmemory-policy` quyết định Redis được xóa key nào khi cần giải phóng phần bộ nhớ thuộc diện tính toán eviction.

Các chính sách phổ biến:

| Chính sách | Những key có thể được chọn | Đặc điểm |
| --- | --- | --- |
| `noeviction` | Không thu hồi key tự động vì maxmemory | Những thao tác tăng bộ nhớ có thể trả lỗi OOM |
| `allkeys-lru` | Mọi key | Ước lượng key ít được dùng gần đây |
| `allkeys-lfu` | Mọi key | Ước lượng key ít được dùng thường xuyên |
| `allkeys-random` | Mọi key | Chọn ngẫu nhiên |
| `volatile-lru` | Chỉ key có TTL | Dựa vào tính gần đây trong tập key có TTL |
| `volatile-lfu` | Chỉ key có TTL | Dựa vào tần suất trong tập key có TTL |
| `volatile-ttl` | Chỉ key có TTL | Ưu tiên key có thời hạn sắp tới |
| `volatile-random` | Chỉ key có TTL | Chọn ngẫu nhiên trong tập key có TTL |

Nếu dùng chính sách `volatile-*` nhưng **không có đủ key được đặt TTL**, Redis có thể không tìm được đối tượng thu hồi phù hợp và một số lệnh ghi cần bộ nhớ sẽ trả lỗi kiểu OOM. Đây không phải bug của thuật toán eviction.

### Cạm bẫy quan trọng

- **Eviction không phải backup.** Key bị thu hồi mất khỏi Redis, có thể làm cache miss hoặc làm mất trạng thái nếu Redis bị dùng như nguồn sự thật.
- Redis có thể **vượt ngưỡng tạm thời** do lệnh lớn, chi phí nội bộ hoặc cách đo; `maxmemory` không chặn mọi byte cấp phát.
- Eviction có thể làm bộ nhớ allocator được giải phóng để tái sử dụng nhưng **RSS không giảm ngay**, do allocator/fragmentation.
- `noeviction` không bảo đảm dữ liệu được bảo toàn nếu OS OOM kill Redis.
- Không nên bật `allkeys-lru` đối với key nghiệp vụ không được phép mất chỉ vì muốn ứng dụng ít báo lỗi.

## 3. mem_not_counted_for_evict: phần phải dự phòng ngoài ngưỡng

Redis có trường `mem_not_counted_for_evict` trong `INFO memory`. Trường này cho thấy **một số lượng bộ nhớ được loại khỏi phép tính dùng để kích hoạt eviction**. Điều đó giúp tránh vòng lặp gây hại: Redis thu hồi key để giảm RAM, việc xóa lại phát sinh dữ liệu replication/AOF, làm buffer tăng, rồi tiếp tục thu hồi nhiều hơn.

```redis
INFO memory
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Mô hình tư duy:

```text
                       used_memory (Redis allocator)
                         /                 \
    Phần tính cho eviction           Một số phần không tính
    theo cơ chế Redis               cho eviction
                                     (mem_not_counted_for_evict)

    maxmemory không tự chặn phần thứ hai,
    cũng không chặn RSS/COW/file cache của OS.
```

**Không diễn giải `mem_not_counted_for_evict` là tổng mọi bộ nhớ cần dự phòng.** Nó chỉ là một metric Redis cung cấp cho những thành phần được loại khỏi phép tính eviction theo phiên bản và kiến trúc bộ đệm hiện hành. Nó **không bao gồm mặc nhiên toàn bộ RSS fragmentation, COW của tiến trình con hoặc page cache OS**.

### Ví dụ diễn giải, không phải công thức kế toán tuyệt đối

```text
maxmemory                 = 9 GiB
used_memory               = 9.5 GiB
mem_not_counted_for_evict = 0.8 GiB

Một số bộ nhớ không tính vào eviction.
used_memory > maxmemory không tự chứng minh Redis
đang bỏ qua cấu hình hoặc xảy ra memory leak.
```

Để kết luận phải xem **cả các trường**, thời điểm đo, chính sách eviction, RSS, cgroup và trạng thái background task. Đừng tự triển khai alert “`used_memory > maxmemory` = memory leak” mà thiếu ngữ cảnh.

## 4. Nhân bản cần RAM ngay cả khi dataset không tăng

Redis replication không chỉ cần bộ nhớ chứa key trên primary/replica. Nó còn cần bộ đệm và trạng thái để truyền và duy trì replication stream.

```mermaid
flowchart LR
    P["Primary: dữ liệu + stream"] --> B["Replication backlog"]
    B --> R1["Replica 1"]
    B --> R2["Replica 2"]
    P --> O["Connection/output buffers"]
    O --> R1
    O --> R2
```

Những nguồn tải quan trọng:

1. **Replication backlog:** lưu phần stream gần đây để replica bị ngắt có cơ hội bắt kịp bằng partial resync.
2. **Replica client/output buffers:** khi replica chậm nhận dữ liệu hoặc network có vấn đề, dữ liệu chờ gửi có thể tích lũy.
3. **Full resynchronization:** khi backlog không đủ, primary/replica có thể cần truyền lại một snapshot cùng phần thay đổi mới.
4. **Replica data memory:** node replica riêng thường cũng phải có bộ nhớ cho phần dataset tương ứng, cộng overhead và công việc đồng bộ của nó.
5. **Failover:** replica được promote thành primary sẽ phải phục vụ tải ghi/đọc và các buffer mới, không chỉ giữ bản sao thụ động.

**Không tính bộ nhớ replica bằng cách chia dataset primary cho số replica.** Một replica toàn phần cần đủ sức chứa dữ liệu mà nó nhân bản; nhiều replica làm tăng chi phí RAM **của toàn hệ thống**, dù mỗi node riêng không cần chứa dữ liệu của những shard khác.

### INFO replication và INFO memory

```redis
INFO replication
INFO memory
```

Trong `INFO memory`, những trường liên quan có thể gồm `mem_replication_backlog`, `mem_total_replication_buffers`, `mem_clients_slaves` hoặc tên tương đương theo phiên bản. Redis 7+ đã thay đổi cách chia sẻ/quản lý một số replication buffers; **không tự cộng tất cả những trường này với nhau** để ước lượng RAM vì có thể có phần chồng lấp.

## 5. Ước lượng replication backlog theo write stream

Backlog giữ các byte replication stream, **không** phải số key cố định. Có thể ước lượng:

\[
\text{backlog cần thiết} \approx
\text{tốc độ replication bytes/s}
\times \text{thời gian replica bị ngắt tối đa muốn chịu}
\]

Ví dụ primary tạo trung bình **4 MiB/s** replication stream, muốn replica ngắt **30 giây** vẫn có cơ hội partial resync:

\[
4\ \text{MiB/s}\times 30\ \text{s}=120\ \text{MiB}
\]

Nếu write traffic có lúc tăng gấp ba, backlog 120 MiB có thể không còn đủ. Thêm hệ số dự phòng sau khi đo **đỉnh thực tế**, không chỉ lấy trung bình.

```redis
CONFIG GET repl-backlog-size
CONFIG GET repl-backlog-ttl
INFO replication
```

| Chỉ số | Cách diễn giải |
| --- | --- |
| `repl_backlog_size` | Dung lượng buffer đã cấu hình |
| `repl_backlog_histlen` | Số byte lịch sử hiện được giữ |
| `repl_backlog_first_byte_offset` | Mốc byte đầu tiên còn trong backlog |
| `sync_partial_ok` / `sync_full` trong `INFO stats` | Theo dõi partial/full resync theo thời gian |

**Backlog lớn hơn** có thể giảm nhu cầu full resync khi sự cố mạng ngắn nhưng cũng **chiếm thêm RAM**. Không tự tăng lên vài GiB trên primary đang sát giới hạn memory chỉ vì muốn giảm full sync; phải tính vào budget và đo lợi ích.

### Backlog không chữa được replica quá chậm

Nếu replica xử lý chậm hơn tốc độ primary sinh stream trong thời gian dài, khoảng cách offset tiếp tục tăng; buffer có thể bị giới hạn hoặc replica phải kết nối lại. Tăng backlog chỉ giúp **kéo dài lịch sử có thể replay**, không tăng CPU/network của replica.

## 6. Output buffer khi replica hoặc client đọc chậm

Một Redis primary có thể trả hàng nghìn lệnh mỗi giây, trong khi một client hoặc replica đọc socket chậm. Các phản hồi và dữ liệu replication **chờ gửi** làm bộ đệm tăng.

```text
Primary tạo dữ liệu nhanh
      |
      v
Output / replication buffers tăng
      |
      +--> Replica xử lý kịp: buffer giảm
      |
      +--> Replica chậm hoặc network nghẽn:
            buffer có thể tăng tới giới hạn, kết nối bị ngắt
```

Cấu hình liên quan:

```redis
CONFIG GET client-output-buffer-limit
INFO clients
INFO memory
CLIENT LIST
```

`CLIENT LIST` có thể cho biết các connection có output buffer bất thường; tên trường và ý nghĩa thay đổi theo Redis version. **Chỉ dùng khi có quyền quản trị**, vì có thể chứa địa chỉ client và metadata vận hành nhạy cảm.

Không vội nâng `client-output-buffer-limit` lên rất cao để “tránh disconnect”. Điều đó có thể thay tình trạng replica reconnect thành **OOM của primary**. Cần xử lý nguyên nhân như network, disk, CPU, pause dài hoặc client tiêu thụ reply chậm.

### Hot key đọc cũng tác động đến output buffers

Một `GET` trả payload 10 MiB hoặc `HGETALL` trả hàng trăm nghìn field có thể đẩy bộ nhớ/băng thông lớn qua kết nối. Lệnh có ít CPU nhưng **reply lớn** vẫn gây pressure; nên giới hạn payload, phân trang và chọn truy vấn theo nhu cầu.

## 7. Full resync có thể tạo đỉnh RAM

Khi replica mới tham gia hoặc thiếu backlog để partial resync, primary có thể phải tạo/truyền một ảnh dữ liệu để replica đồng bộ toàn phần.

```mermaid
sequenceDiagram
    participant P as Primary
    participant R as Replica
    R->>P: Kết nối / PSYNC
    P-->>R: FULLRESYNC nếu không thể partial
    Note over P: Có thể fork để tạo RDB snapshot
    P-->>R: Truyền snapshot / dữ liệu nền
    Note over P: Tiếp tục ghi, cần giữ phần thay đổi mới
    R->>R: Nạp snapshot và áp dụng stream
    R-->>P: ACK offset
```

Những chi phí có thể đồng thời xuất hiện:

- **Fork/COW trên primary:** memory peak khi vừa tạo snapshot vừa nhận lệnh ghi mới.
- **Replication buffers:** giữ những thay đổi phát sinh trong thời gian đồng bộ.
- **RAM replica:** phải nạp dataset và dùng thêm memory cho quá trình sync.
- **Network và disk:** truyền ảnh dữ liệu, có thể tăng latency.

**Diskless replication** có thể thay đổi đường tạo/truyền RDB (không nhất thiết ghi snapshot ra một file trung gian trên đĩa), nhưng **không đồng nghĩa không có fork hoặc không cần memory COW**. Cần kiểm tra cấu hình, phiên bản và phương thức full sync thực tế.

### Kế hoạch khi thêm replica

Đừng thêm nhiều replica cùng một lúc ở giờ cao điểm rồi chỉ đo memory khi idle. Hãy dự phòng cho **full sync đầu tiên**, tải ghi phát sinh trong lúc sync và memory peak của từng node. Trên Redis Cluster, bổ sung replica ở từng shard còn kéo theo áp lực lên **primary của shard đó**.

## 8. RDB BGSAVE: fork và copy-on-write là chi phí thực

Khi Redis tạo RDB snapshot bằng `BGSAVE` trên hệ điều hành hỗ trợ `fork`, một tiến trình con nhìn thấy ảnh bộ nhớ tại thời điểm fork. Ban đầu nhiều trang được chia sẻ giữa parent và child. Nhưng khi parent tiếp tục thay đổi dữ liệu, cơ chế **copy-on-write** có thể tạo bản sao những trang bộ nhớ bị sửa.

```text
Trước BGSAVE:
  Redis parent -> RAM pages A, B, C, D

Sau fork:
  Parent + Child cùng tham chiếu nhiều trang

Trong lúc child đang ghi snapshot:
  Parent sửa trang B -> OS tạo bản sao B'
  Parent sửa trang C -> OS tạo bản sao C'

RAM bổ sung ~ các trang COW, không chỉ số key mới.
```

Các yếu tố ảnh hưởng:

1. Tốc độ ghi và số trang memory bị sửa khi snapshot còn chạy.
2. Thời gian tạo ảnh snapshot.
3. Kích thước dataset, allocator và cơ chế quản lý trang của OS.
4. Tốc độ disk/volume và mức cạnh tranh I/O.
5. Chính sách transparent huge pages (THP) và cấu hình bộ nhớ của host.
6. Thời điểm nhiều tác vụ nền xảy ra trên **nhiều node của cùng máy**.

**COW không bằng “dataset nhân đôi mỗi lần BGSAVE”.** Trường hợp ít ghi, nhiều trang vẫn được chia sẻ; trường hợp ghi mạnh hoặc snapshot kéo dài, memory peak có thể cao. Phải đo trên workload thực.

### Đo trong Redis

```redis
INFO persistence
INFO memory
```

Các trường có thể hữu ích theo phiên bản: `rdb_bgsave_in_progress`, `rdb_last_cow_size`, `current_cow_size`, `current_cow_peak` và thời gian fork. Các số liệu sau tác vụ là **lịch sử của tác vụ vừa kết thúc**, không phải bảo đảm tất cả lần sau sẽ cùng mức.

## 9. AOF rewrite cũng cần headroom COW

AOF giúp Redis khôi phục dữ liệu sau restart theo chính sách lưu bền. Nhưng bộ AOF có thể lớn dần; `BGREWRITEAOF` tạo một biểu diễn cô đọng hơn của trạng thái.

```redis
CONFIG GET appendonly
CONFIG GET appendfsync
INFO persistence
BGREWRITEAOF
```

**Lệnh `BGREWRITEAOF` ở đây chỉ được thực hành trên lab**, không chạy tùy tiện trên production. Rewrite có thể sử dụng tiến trình con/fork và COW tương tự quá trình tạo ảnh. Nó còn phát sinh:

- I/O khi ghi base AOF và incremental AOF.
- Bộ đệm AOF/replication theo cách Redis version quản lý.
- Tải CPU, allocator và copy-on-write do parent tiếp tục xử lý ghi.
- Nhu cầu dung lượng đĩa tạm/thành phần AOF trong thời gian rewrite.

Redis 7+ thường dùng **multi-part AOF** gồm base, incremental và manifest. Không tự xóa file khi thấy nhiều file AOF, cũng không tự hiểu một lần rewrite thành công có nghĩa bộ nhớ của tiến trình giảm.

### Vì sao persistence và replication có thể làm peak trùng thời điểm?

```text
12:00  Workload tăng đột biến
12:01  Replica mất link, sau đó reconnect
12:02  Full resync xảy ra trên primary
12:03  AOF rewrite hoặc snapshot được kích hoạt/đang chạy

RAM cần gồm dataset + replication state + COW + buffers + margin.
```

Redis có những quy tắc điều phối công việc nền; **không mặc định mọi tác vụ fork chạy song song**. Tuy vậy, nhu cầu memory và I/O của các **pha liên tiếp hoặc chồng lấn trong cùng cửa sổ sự cố**, cộng với các process khác trên host, vẫn có thể đẩy tổng hệ thống tới giới hạn.

## 10. Phân biệt used_memory, used_memory_rss và fragmentation

```redis
INFO memory
MEMORY STATS
```

Một số trường thường dùng:

| Trường | Cách đọc đúng |
| --- | --- |
| `used_memory` | Bộ nhớ do allocator của Redis thống kê |
| `used_memory_human` | Cùng thông tin dưới dạng dễ đọc |
| `used_memory_peak` | Đỉnh bộ nhớ Redis allocator từng ghi nhận |
| `used_memory_dataset` | Phần ước tính dành cho dữ liệu |
| `used_memory_overhead` | Overhead Redis theo cách phân loại của phiên bản |
| `used_memory_rss` | Bộ nhớ resident của tiến trình Redis |
| `mem_fragmentation_ratio` | Tỷ số chẩn đoán liên quan fragmentation/RSS |
| `mem_fragmentation_bytes` | Phần sai khác liên quan fragmentation theo định nghĩa Redis |
| `allocator_frag_ratio` / `allocator_rss_ratio` | Chi tiết allocator fragmentation/residency nếu có |
| `mem_not_counted_for_evict` | Bộ nhớ Redis loại khỏi một phần phép tính eviction |
| `maxmemory` | Ngưỡng quản lý bộ nhớ cấu hình |
| `maxmemory_policy` | Chính sách eviction hiện tại |

Không lấy một tỷ số `mem_fragmentation_ratio` cao trên instance rất nhỏ để kết luận “leak 200% RAM”. Fixed overhead có thể làm tỷ số lớn khi dataset ít. Cũng không suy rằng RSS luôn giảm ngay khi `DEL` hoặc `UNLINK` key: allocator có thể giữ trang để tái sử dụng, OS còn page cache/fragmentation.

### Một cách tiếp cận khi nghi memory leak

1. Xem **xu hướng theo thời gian**, không chỉ snapshot.
2. Phân biệt `used_memory_dataset` tăng vì key hợp lệ với overhead/buffer tăng.
3. Xem `used_memory_rss` và cgroup usage có tăng cùng lúc không.
4. Kiểm tra số client, replication lag, output buffer, AOF rewrite và full sync.
5. Kiểm tra key không có TTL, Stream không trim, giant Hash/ZSET, request tạo key không giới hạn.
6. Chỉ gọi đây là “memory leak” khi loại trừ tăng dữ liệu hợp lệ, retained pages và buffer tạm.

## 11. Tải tăng đột biến: key mới, request mới và buffer mới

Một đợt mở đăng ký khóa học có thể làm Redis gặp **nhiều nguồn tăng RAM cùng lúc**:

```text
Học viên truy cập tăng mạnh
       |
       +--> SET nhiều key cache mới
       +--> INCR các counter hot
       +--> XADD vào Stream đăng ký
       +--> GET/HGETALL nhiều response lớn
       +--> Pool Java mở thêm kết nối
       +--> Replica cần nhận replication stream nhanh hơn
       +--> TTL đồng loạt hết hạn, cache miss dồn về nguồn
```

Các tác động:

- Dataset tăng và đụng `maxmemory`.
- Eviction tăng gây **cache miss amplification** và thêm tải lên database.
- Stream/list không trim hoặc giant Hash/ZSET vẫn có thể chiếm nhiều RAM.
- Replication backlog quay nhanh hơn, replica vừa ngắt khó partial resync.
- Output buffer của client/replica tăng.
- Fork diễn ra trong lúc write rate cao khiến COW peak lớn.
- Request timeout có thể tạo retry storm, nhân đôi side effect nếu `INCR`/`XADD` retry không idempotent.

**Không chỉ dự phòng cho số key mới.** Một đợt tăng đọc với response lớn có thể gây áp lực buffer/network dù số key gần như không đổi.

## 12. Công thức capacity planning: ngân sách, không phải một phép cộng máy móc

Một mô hình bảo thủ để lập kế hoạch:

\[
\begin{aligned}
M_{\text{limit}} \gtrsim\;&
M_{\text{Redis counted}}
+ M_{\text{extra buffers}}\\
&+ M_{\text{peak COW}}
+ M_{\text{OS/cache/overhead}}
+ M_{\text{burst margin}}
\end{aligned}
\]

Trong đó:

- `M_limit`: memory budget thực sự dành cho Redis trong host/cgroup.
- `M_Redis counted`: phần được kiểm soát gần `maxmemory` theo cơ chế Redis, không phải chỉ payload của key.
- `M_extra buffers`: phần chưa nằm trong tính toán eviction/memory budget cơ sở.
- `M_peak COW`: dự phòng khi snapshot/rewrite/full sync có fork và workload ghi tiếp tục.
- `M_OS/cache/overhead`: chi phí tiến trình và OS/cgroup liên quan chưa được tính vào những dòng trước.
- `M_burst margin`: đệm an toàn cho biến động bất thường, đo lại theo đỉnh thực tế.

**Đây là công thức lập ngân sách với các phần đã được tách để không trùng**, không phải công thức đọc các trường `INFO` rồi cộng trực tiếp. Trên Linux, Docker và Kubernetes, các chỉ số RSS, allocator và cgroup file cache có thể **chồng lấp**; phải chọn một hệ quy chiếu thống nhất để tránh double counting.

### Ví dụ máy dành cho Redis có budget 16 GiB

Giả sử các số là **giả định thiết kế để thảo luận**, không phải cấu hình được khuyến nghị chung:

| Khoản ngân sách | Dự kiến |
| --- | ---: |
| Phần Redis chịu kiểm soát gần `maxmemory` | 9 GiB |
| Bộ đệm/overhead bổ sung chưa tính ở khoản trên | 1 GiB |
| COW peak khi fork dưới workload thử nghiệm | 2 GiB |
| Phần OS/cgroup/cache chưa nằm trong khoản khác | 1 GiB |
| Biên an toàn cho burst và sai số | 3 GiB |
| **Tổng ngân sách** | **16 GiB** |

Nếu `maxmemory` được chọn là 9 GiB, không có nghĩa Redis “chỉ dùng 9 GiB”. Trong sự cố, cần đủ chỗ cho những thành phần còn lại. Khi đo thật thấy buffers hoặc COW lớn hơn giả định, phải **giảm maxmemory, tăng RAM hoặc điều chỉnh workload/topology**.

### Không dùng một hệ số cố định cho mọi workload

Quy tắc “luôn chừa đúng 20%” không đáng tin cho mọi Redis:

- Dataset chủ yếu read-only, không rewrite thường xuyên: COW có thể ít.
- Workload cập nhật lượng lớn dữ liệu khi BGSAVE: COW có thể đáng kể.
- Primary có nhiều replica chậm: buffer pressure có thể cao.
- Hệ thống vừa restore/full sync: resident và disk/network cần headroom khác.
- Redis cùng host với nhiều container: cgroup/host tổng có thể chạm giới hạn trước Redis.

**Hãy đo theo workload đỉnh**, lấy phân vị cao/đỉnh tác vụ nền và chọn margin theo rủi ro kinh doanh, không đo một buổi sáng nhàn rỗi rồi suy cho Black Friday.

## 13. Docker, Kubernetes, OOM killer và giới hạn container

Có ít nhất ba phạm vi cần so sánh:

```text
maxmemory trong Redis
       !=
RSS của Redis process
       !=
Memory usage / limit của cgroup hoặc pod
       !=
Tổng RAM host còn dùng được
```

Một container có `--memory 512m` nhưng Redis được cấu hình `--maxmemory 512mb` là cấu hình rủi ro: ngoài key/value vẫn còn buffers, allocator, page cache và COW. Cgroup có thể đạt giới hạn và kernel kết thúc process, **bất kể eviction policy**.

Trong Kubernetes, kiểm tra:

- Memory **request** để scheduler đặt pod.
- Memory **limit** và cơ chế OOM kill khi vượt limit.
- Số Redis process trong cùng pod, sidecar hoặc service khác dùng chung budget.
- `OOMKilled`/restart count, probes và khả năng khôi phục persistence.
- Node pressure, khả năng scheduler đưa replica/primary vào cùng host/zone.

**Đừng dùng liveness probe quá nhạy khi Redis đang fork/full sync** rồi tạo vòng restart làm tình trạng tệ hơn. Probes phải phân biệt downtime tạm thời và process thực sự không thể phục vụ.

### Linux fork, overcommit và THP

Redis có hướng dẫn vận hành Linux liên quan `vm.overcommit_memory` và transparent huge pages (THP). Những setting này ảnh hưởng khả năng fork và COW. Nhưng **không thay đổi sysctl/THP trên host dùng chung chỉ theo bài lab**: chúng có tác động toàn hệ thống và yêu cầu quyền/quy trình vận hành.

Nếu Redis log cảnh báo fork không thành công hoặc COW tăng bất thường, kiểm tra RAM/cgroup, kernel settings, THP, storage và chính sách nền trên đúng platform rồi mới quyết định điều chỉnh.

## 14. Redis Cluster: mỗi primary/replica cần headroom riêng

Redis Cluster phân 16.384 slot qua nhiều primary. Khi lập kế hoạch bộ nhớ, **không chỉ lấy tổng key chia đều số primary**. Một primary có hot slot, một giant Stream hoặc Hash có thể dùng RAM/CPU vượt xa primary khác.

```mermaid
flowchart LR
    A["Primary A: nhiều hot keys"] --> R1["Replica A"]
    B["Primary B: trung bình"] --> R2["Replica B"]
    C["Primary C: ít tải"] --> R3["Replica C"]
    D["Shard migration / failover"] -.-> A
    D -.-> B
    D -.-> C
```

Lập budget theo **từng shard**:

| Thành phần | Lý do cần tính |
| --- | --- |
| Primary mỗi shard | Dataset và write traffic thực |
| Replica mỗi shard | Dataset tương đương, sync/full resync và promotion |
| Hash slot hot | RAM/CPU phân bố không đều |
| Reshard | MIGRATE key/slot, buffer, network và latency |
| Failover | Replica nhận tải primary; node mới có thể cần sync lại |
| Rebalancing | Nhu cầu headroom trên node **đích** trước khi di chuyển |

Nếu một node đang 90% RAM và cần nhận thêm slot từ node khác, **cluster_state:ok** không chứng minh thao tác rebalance sẽ đủ bộ nhớ.

### Giảm lệch tải trước khi thêm RAM

- Giảm hot reads bằng cache L1 ở Java với TTL/invalidation.
- Tránh một hash tag quá rộng khiến cả tenant nằm cùng slot.
- Tách Stream/leaderboard theo partition nếu semantics cho phép.
- Điều chỉnh TTL và retention, trim Stream phù hợp.
- Chọn lại key design khi một key/slot không thể chia chỉ bằng reshard.

## 15. Chọn eviction policy theo loại dữ liệu và hậu quả mất key

Redis thường chứa nhiều loại dữ liệu trong một hệ thống:

| Loại key | Có thể bị eviction? | Rủi ro nếu bị xóa |
| --- | --- | --- |
| Cache metadata có thể dựng từ DB | Thường có | Cache miss tăng tải DB |
| Kết quả query/HTML fragment | Thường có | Thêm thời gian render |
| Session chỉ lưu Redis | Tùy hợp đồng | User bị đăng xuất/phiên mất |
| Lock phân tán | Không nên để eviction tùy ý | Mất ngữ nghĩa đồng bộ |
| Counter nghiệp vụ | Nếu là nguồn sự thật: không | Mất số liệu |
| Redis Streams giữ event chưa xử lý | Không được xem như cache bỏ được | Mất event và trạng thái xử lý |
| Thông tin quyền/thu hồi token | Phải có policy nghiêm | Sai phân quyền khi key mất/stale |

**Không có chính sách eviction hoàn hảo cho một instance vừa chứa cache được phép mất vừa chứa trạng thái không được mất.** Trong nhiều hệ thống, nên **tách Redis cache** và **Redis state/queue** ở instance/cluster có budget, persistence và alert khác nhau.

Với data store quan trọng, `noeviction` có thể làm lệnh cần thêm RAM thất bại thay vì mất key; nhưng điều đó đòi hỏi ứng dụng có **xử lý lỗi ghi/giảm tải**, không được coi từ chối ghi là hành vi vô hại.

## 16. Java client: tránh tạo thêm áp lực khi Redis thiếu RAM

Trong Java, retry, pipeline, connection pool và cache-aside có thể khuếch đại sự cố:

```text
Redis hết headroom
   |
   +--> SET trả OOM / timeout
   +--> Java retry ngay 10 lần
   +--> QPS tăng, connection buffers tăng
   +--> P99 xấu hơn, upstream cũng quá tải
```

Một lớp client tốt nên:

1. Giới hạn **max connections**, số request đang chờ và tổng thời gian chờ.
2. Có timeout, backoff + jitter, retry budget; **không retry vô hạn**.
3. Phân loại lỗi Redis OOM, timeout không rõ kết quả, `READONLY`/failover và network.
4. **Không retry `INCR`, `XADD` hoặc thao tác có side effect mù quáng** khi không biết lệnh đã chạy chưa.
5. Dùng cache L1, batching/pipelining có giới hạn để giảm request nhưng **không đẩy batch khổng lồ** gây output buffers.
6. Có circuit breaker/rate limit tại API hoặc producer khi Redis đang áp lực.
7. Log request ID và metric, không log toàn bộ payload/key nhạy cảm.
8. Nếu cache Redis bị eviction nhiều, điều tiết cache miss để tránh stampede vào database.

### Java Jedis đọc metric, không sửa cấu hình

```java
import redis.clients.jedis.Jedis;
import java.util.HashMap;
import java.util.Map;

public class RedisMemorySnapshot {
    static Map<String, Long> parseNumericInfo(String info) {
        Map<String, Long> result = new HashMap<>();
        for (String line : info.split("\\r?\\n")) {
            if (line.isEmpty() || line.startsWith("#")) continue;
            int separator = line.indexOf(':');
            if (separator <= 0) continue;
            String key = line.substring(0, separator);
            String value = line.substring(separator + 1).trim();
            try {
                result.put(key, Long.parseLong(value));
            } catch (NumberFormatException ignored) {
                // Bỏ qua các field không phải số, như maxmemory_human.
            }
        }
        return result;
    }

    public static void main(String[] args) {
        // Endpoint chỉ là ví dụ. Cấu hình TLS/ACL/timeout phù hợp thực tế.
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            Map<String, Long> m = parseNumericInfo(jedis.info("memory"));
            for (String name : new String[] {
                    "used_memory", "used_memory_rss", "maxmemory",
                    "mem_not_counted_for_evict", "used_memory_peak"
            }) {
                if (m.containsKey(name)) {
                    System.out.println(name + "=" + m.get(name));
                } else {
                    System.out.println(name + "=UNKNOWN");
                }
            }
        }
    }
}
```

Ví dụ minh họa với Jedis; cách cấu hình connection, auth, TLS, module và dependency thay đổi theo phiên bản. **Không mặc định field vắng mặt bằng 0**: đó là khác biệt quan trọng giữa “Redis không có số liệu này” và “số liệu bằng 0”. Với Redis Cluster, phải lấy metric **từ từng node/shard** chứ không chỉ hỏi một entry node.

## 17. Monitoring: ngưỡng cảnh báo dựa vào headroom thực tế

Một dashboard cần nhiều lớp:

| Nhóm | Metric gợi ý | Tín hiệu cần xem |
| --- | --- | --- |
| Dataset | `used_memory_dataset`, keyspace | Dữ liệu tăng ngoài dự kiến |
| Eviction | `evicted_keys` trong `INFO stats` | Thu hồi tăng, cache miss tăng |
| Eviction budget | `maxmemory`, `maxmemory_policy`, `mem_not_counted_for_evict` | Dữ liệu gần ngưỡng, buffer ngoài ngưỡng |
| Process RSS | `used_memory_rss` và memory cgroup | Tiến sát OOM limit |
| Fragmentation | `mem_fragmentation_ratio` và allocator stats | RSS cao dù dữ liệu ổn định |
| Replication | `INFO replication`, backlog, replica lag | Full sync và output pressure |
| Persistence | `INFO persistence`, COW, rewrite/snapshot | Memory peak khi fork |
| Clients | `connected_clients`, output buffers | Connection tăng hoặc đọc chậm |
| Latency | p95/p99 Redis/Java, `LATENCY LATEST` | Tail latency khi memory/disk bận |
| OS | RAM/cgroup usage, OOMKilled, swap, page cache | Redis sắp bị kill |
| Workload | QPS, read/write ratio, top-key, payload | Nguyên nhân thực của pressure |

**Đừng dùng duy nhất `used_memory / maxmemory` làm cảnh báo.** Nó bỏ qua bộ nhớ không tính cho eviction, RSS, COW và hệ điều hành. Một hệ thống có `used_memory` tương đối thấp vẫn có thể chết vì RSS/cgroup hoặc fork không đủ memory.

### Một bộ cảnh báo khởi điểm để hiệu chỉnh

- **Warning** khi cgroup memory usage tăng liên tục và khoảng cách tới limit gần mức COW peak đã từng đo.
- **Warning** khi `mem_not_counted_for_evict`/replication buffers tăng bất thường.
- **Warning** khi `evicted_keys` tăng nhanh cùng cache miss và DB load.
- **Warning** khi `aof_rewrite_in_progress` hoặc `rdb_bgsave_in_progress` kéo dài hơn baseline, COW peak cao.
- **Critical** khi xuất hiện OOMKilled/restart, Redis write OOM hoặc lỗi persistence/fork lặp lại.
- **Critical** khi replica không theo kịp, full sync liên tục đẩy primary vào nguy cơ OOM.

Ngưỡng % cụ thể phải lấy từ benchmark, peak write traffic, memory limit, SLO và margin của chính hệ thống. Không gán “80% là an toàn cho mọi Redis” vì 20% của 512 MiB và 20% của 64 GiB là những lượng headroom rất khác nhau.

## 18. Runbook khi RAM tăng đột ngột

Trước khi thay cấu hình hoặc restart, thu thập **thời điểm, phạm vi và các loại số liệu**:

```redis
INFO memory
INFO stats
INFO clients
INFO replication
INFO persistence
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
CONFIG GET repl-backlog-size
CONFIG GET client-output-buffer-limit
```

Một trình tự xử lý có kiểm soát:

1. **Xác định loại áp lực:** dataset, replication buffers, client output, COW, fragmentation hay cgroup khác.
2. **Giảm tải an toàn:** rate-limit producer/client, giảm response lớn, hạn chế cache stampede; ưu tiên giữ tính đúng nghiệp vụ.
3. **Kiểm tra persistence:** AOF write/rewrite, RDB snapshot, disk space, fork failure; không tắt AOF mù quáng.
4. **Kiểm tra replication:** link, output buffers, full sync, backlog; không cứ tăng buffer limit để che tình trạng chậm.
5. **Đánh giá eviction:** loại key được phép mất, `maxmemory-policy`, tỷ lệ bị evict, write OOM.
6. **Thêm headroom hoặc tách workload** nếu nguyên nhân là capacity thật sự.
7. **Theo dõi hồi phục:** RSS/cgroup, p99, replica link, AOF, độ trễ đọc/ghi, dữ liệu nghiệp vụ.
8. **Rút kinh nghiệm:** cập nhật memory budget và kịch bản kiểm thử cho peak kế tiếp.

**Không mặc định chạy `FLUSHALL`/`FLUSHDB`, restart hoặc hạ policy bảo mật chỉ để giảm RAM.** Những hành động đó có thể phá dữ liệu hoặc khiến hệ thống nạp lại toàn bộ cache rồi tiếp tục quá tải.

## 19. Lab Docker: kiểm tra maxmemory, eviction và headroom

Lab sử dụng **hai Redis container riêng**, giới hạn memory và không publish port lên host. Các lệnh bên dưới là **hướng dẫn để tự thực hành**, không phải kết quả đã được chạy khi soạn bài.

### Bước A — Tạo network, primary và replica

Trên host có Docker:

```bash
docker pull redis:7.4
docker network create redis-memory-lab-net

docker run --name redis-memory-primary-lab --rm \
  --network redis-memory-lab-net --memory 512m \
  -d redis:7.4 redis-server \
  --maxmemory 192mb --maxmemory-policy allkeys-lru \
  --repl-backlog-size 16mb \
  --appendonly yes --appendfsync everysec --save "" \
  --protected-mode no

docker run --name redis-memory-replica-lab --rm \
  --network redis-memory-lab-net --memory 512m \
  -d redis:7.4 redis-server \
  --replicaof redis-memory-primary-lab 6379 \
  --maxmemory 192mb --maxmemory-policy allkeys-lru \
  --appendonly yes --appendfsync everysec --save "" \
  --protected-mode no
```

**An toàn:** `--protected-mode no` chỉ chấp nhận được trong **Docker network lab riêng, không có cổng publish, không kết nối mạng không tin cậy**. Không dùng cấu hình này trên production hoặc expose Redis ra Internet. Tính tổng hai container giới hạn 512 MiB và bộ nhớ Docker/host còn đủ trước khi chạy; lệnh không được dùng làm stress test trên máy đang thiếu RAM.

`--maxmemory 192mb` nhỏ hơn `--memory 512m` có chủ đích để **chừa headroom**. Khoảng chênh 320 MiB không bảo đảm an toàn trong mọi workload; nó chỉ là thiết lập lab để quan sát.

### Bước B — Đọc baseline cả Redis và cgroup

```bash
docker exec redis-memory-primary-lab redis-cli PING
docker exec redis-memory-replica-lab redis-cli PING

docker exec redis-memory-primary-lab redis-cli CONFIG GET maxmemory
docker exec redis-memory-primary-lab redis-cli CONFIG GET maxmemory-policy
docker exec redis-memory-primary-lab redis-cli INFO memory
docker exec redis-memory-primary-lab redis-cli INFO replication
docker exec redis-memory-primary-lab redis-cli INFO persistence
docker exec redis-memory-replica-lab redis-cli INFO replication

docker stats --no-stream redis-memory-primary-lab redis-memory-replica-lab
```

Đối chiếu `used_memory`, `used_memory_rss`, `mem_not_counted_for_evict`, `maxmemory` và số liệu Docker. **Không cố ép các số cộng đúng nhau**, vì phạm vi kế toán khác nhau.

### Bước C — Tạo một số dữ liệu rồi quan sát

```bash
docker exec redis-memory-primary-lab redis-cli SET lab:memory:course:42 "Redis"
docker exec redis-memory-primary-lab redis-cli HSET lab:memory:stats:42 students 100 completed 23
docker exec redis-memory-primary-lab redis-cli SET lab:memory:temporary "expires" EX 60

docker exec redis-memory-primary-lab redis-cli INFO memory
docker exec redis-memory-replica-lab redis-cli GET lab:memory:course:42
```

Replica có thể cần một khoảng thời gian để đồng bộ. Nếu GET trên replica chưa có giá trị ngay, kiểm tra `master_link_status`/`master_sync_in_progress`, không tự cho rằng dữ liệu vừa ghi bị mất.

### Bước D — Chỉ trên lab, hạ maxmemory để quan sát eviction

**Không hạ maxmemory trên production.** Trong lab, đổi runtime:

```bash
docker exec redis-memory-primary-lab redis-cli CONFIG SET maxmemory 6mb
docker exec redis-memory-primary-lab redis-cli CONFIG GET maxmemory
docker exec redis-memory-primary-lab redis-cli INFO stats
```

Tạo khối lượng ghi **có giới hạn** bằng Redis benchmark trong container. Lệnh này tạo khoảng 12.000 thao tác SET với payload 1 KiB và key ngẫu nhiên; số key duy nhất có thể ít hơn số thao tác:

```bash
docker exec redis-memory-primary-lab redis-benchmark \
  -h 127.0.0.1 -p 6379 -t set \
  -n 12000 -r 20000 -d 1024 -c 4 -q
```

`redis-benchmark` sẽ dùng key mẫu riêng của công cụ. **Chỉ chạy trong Redis lab cô lập**, vì nó tạo dữ liệu và có thể kích hoạt eviction trên toàn database của lab. Không kết luận số key bị evict cố định, vì overhead, phiên bản và cách lấy mẫu key ảnh hưởng kết quả.

Kiểm tra:

```bash
docker exec redis-memory-primary-lab redis-cli INFO memory
docker exec redis-memory-primary-lab redis-cli INFO stats
docker exec redis-memory-primary-lab redis-cli INFO replication
docker stats --no-stream redis-memory-primary-lab redis-memory-replica-lab
```

Kỳ vọng có thể quan sát `evicted_keys` tăng khi chạm ngưỡng. **Nếu chưa có eviction**, đừng lập tức tăng tải vô hạn; trước tiên đọc `used_memory`, `maxmemory` và xem có bao nhiêu key thực đã được tạo. Số đo RSS có thể không giảm theo số key bị evict.

### Bước E — Quan sát AOF rewrite và COW khi lab còn headroom

Trước khi thử rewrite, **khôi phục maxmemory rộng hơn trong lab**:

```bash
docker exec redis-memory-primary-lab redis-cli CONFIG SET maxmemory 192mb
docker exec redis-memory-primary-lab redis-cli BGREWRITEAOF
docker exec redis-memory-primary-lab redis-cli INFO persistence
docker exec redis-memory-primary-lab redis-cli INFO memory
docker stats --no-stream redis-memory-primary-lab redis-memory-replica-lab
```

`BGREWRITEAOF` bắt đầu công việc nền; `INFO persistence` có thể cho thấy rewrite **đang chạy**. Chỉ kết luận thành công sau khi trạng thái cuối thể hiện hoàn tất. Dataset lab nhỏ có thể tạo **COW rất thấp**, do đó không thể dùng kết quả này thay cho phép đo production có tốc độ ghi cao.

Không đồng thời tạo tải vô hạn để ép COW trên host yếu. Nếu rewrite thất bại vì memory/disk, dừng bài thử và xem log/cgroup, không liên tục gọi lại.

### Bước F — Quan sát replica và dọn lab

```bash
docker exec redis-memory-primary-lab redis-cli INFO replication
docker exec redis-memory-replica-lab redis-cli INFO replication
docker exec redis-memory-primary-lab redis-cli INFO memory
docker exec redis-memory-replica-lab redis-cli INFO memory
```

Hai node có thể có kích thước `used_memory`/RSS khác nhau vì role và các buffer khác nhau, dù dataset được nhân bản. Không suy rằng một replica phải có **byte RAM y hệt primary**.

Dọn đúng tài nguyên tạo cho bài:

```bash
docker stop redis-memory-replica-lab
docker stop redis-memory-primary-lab
docker network rm redis-memory-lab-net
```

Hai container dùng `--rm`, không gắn volume nên dữ liệu lab được bỏ khi stop. **Chỉ dừng container/network do bạn tạo.** Không dùng `FLUSHALL`/`FLUSHDB` trên hệ thống khác và không sao chép cấu hình Docker bảo mật yếu sang production.

## 20. Những bài toán thực tế và lựa chọn kiến trúc

### Tình huống A — Dataset chiếm 70% maxmemory, RSS sát cgroup limit

Redis `used_memory` chưa chạm maxmemory nhưng cgroup báo chỉ còn ít RAM; `mem_not_counted_for_evict` và output buffers đang tăng vì replica chậm.

**Hướng xử lý:** kiểm tra replica network/CPU, buffer limit, RSS và COW; giảm tải hoặc tăng headroom. **Chỉ tăng `maxmemory` có thể làm OOM sớm hơn.**

### Tình huống B — BGSAVE làm Redis OOMKilled

Ngày thường process ổn định, nhưng khi BGSAVE chạy đồng thời với nhiều lệnh ghi, COW tăng và cgroup hết memory.

**Hướng xử lý:** kiểm tra `rdb_last_cow_size`, tiến độ snapshot, peak write rate, host cgroup và disk speed; giảm `maxmemory` hoặc tăng RAM, đổi lịch snapshot/tải khi có cơ sở. Không tự xóa RDB/AOF để giảm RAM.

### Tình huống C — Evicted keys tăng mạnh, PostgreSQL quá tải

Redis là cache-aside, `allkeys-lru` thu hồi key liên tục trong giờ mở đăng ký; ứng dụng Java cache miss và đồng loạt truy cập PostgreSQL.

**Hướng xử lý:** thêm headroom phù hợp, tối ưu TTL, cache L1/single-flight, giới hạn refill request và xem lại hot key. Chỉ thay eviction policy không chữa toàn bộ cache stampede.

### Tình huống D — Streams không được trim và noeviction trả OOM

Hệ thống dùng Redis Streams làm hàng đợi công việc. Producer liên tục `XADD`, consumer chậm và retention không được kiểm soát; `used_memory` tăng tới ngưỡng, lệnh ghi thất bại.

**Hướng xử lý:** đo throughput, PEL, retained entries, chính sách `XTRIM`/retention phù hợp, thêm consumer/công suất và kiểm tra nghiệp vụ có cho phép xóa entry đã xử lý không. Không bật `allkeys-lru` để xóa ngẫu nhiên event chưa xử lý.

### Tình huống E — Thêm replica dẫn đến full sync và latency tăng

Primary đang gần giới hạn RAM, đội vận hành thêm replica vào giờ cao điểm. Full resync và write traffic sinh ra COW/buffers khiến primary latency tăng.

**Hướng xử lý:** dự phòng memory khi thêm replica, đo replication backlog, full sync, COW, network, disk; thử ở staging và lên lịch thích hợp. Không coi thêm replica là thao tác chỉ ảnh hưởng RAM trên replica.

### Tình huống F — Redis Cluster cân RAM nhưng một shard thường xuyên OOM

Một tenant lớn dùng cùng hash tag, tạo giant Hash và một Stream; shard đó vừa tốn RAM vừa write-hot.

**Hướng xử lý:** đo per-shard, thay key/partition theo workload, retention và reshard có kiểm soát. Việc rebalance nhiều slot rảnh **không chia được một hot key**.

## 21. Checklist triển khai và vận hành

1. Xác định Redis là **cache có thể mất** hay giữ **dữ liệu nghiệp vụ cần bảo toàn**; tách instance khi cần.
2. Chọn `maxmemory` **thấp hơn** limit RAM thực tế, dựa vào đo overhead/buffers/COW thay vì một tỷ lệ cố định.
3. Đọc `INFO memory` và phân biệt `used_memory`, `used_memory_rss`, `mem_not_counted_for_evict`.
4. Dự trù replication backlog theo **bytes/s và thời gian gián đoạn**, không theo số key.
5. Theo dõi output buffers, replica lag và full resync; không tăng buffer limit vô hạn.
6. Dự phòng COW khi `BGSAVE`/`BGREWRITEAOF` và backup/replica mới đồng bộ.
7. Có headroom cho burst, TTL đồng loạt, cache stampede và retry storm.
8. Đánh giá `maxmemory-policy` theo **hậu quả nghiệp vụ của việc mất key**.
9. Giám sát cả Redis và host/cgroup: RSS, OOMKilled, page cache, fragmentation, CPU, disk, network.
10. Trong Redis Cluster, lập budget **từng primary và replica**, không chỉ toàn cluster.
11. Không coi replication, AOF và eviction là những cơ chế có thể thay nhau.
12. Java phải có timeout, backpressure, pool bound và idempotent retry.
13. Kiểm thử riêng lúc replica full sync, AOF rewrite, peak writes và failover.
14. Có runbook xử lý OOM/eviction mà **không xóa dữ liệu mù quáng**.
15. Đối chiếu peak thực tế với budget định kỳ và cập nhật ngưỡng cảnh báo.

## 22. Câu hỏi tự kiểm tra

1. Vì sao `maxmemory 12gb` trên máy chỉ có 12 GiB RAM không bảo đảm an toàn?
2. Phân biệt `used_memory`, `used_memory_rss` và memory cgroup.
3. `mem_not_counted_for_evict` đại diện cho toàn bộ memory ngoài Redis dataset không?
4. Vì sao Redis có thể dùng RAM trên mức `maxmemory` mà eviction policy vẫn đúng?
5. Khi `volatile-lru` nhưng hầu hết key không có TTL, lệnh ghi có thể gặp điều gì?
6. Tại sao `noeviction` không bảo đảm Redis không bị OOMKilled?
7. Replication backlog giữ key hay bytes trong stream? Tính backlog sơ bộ cho 4 MiB/s và 30 giây.
8. Vì sao tăng backlog có thể giảm full resync nhưng làm memory budget cao hơn?
9. Nếu replica đọc chậm, điều gì có thể xảy ra với output buffers và kết nối của primary?
10. Full sync có thể tạo áp lực memory nào **trên primary**, ngoài RAM replica?
11. Copy-on-write khi BGSAVE/BGREWRITEAOF có luôn nhân đôi dataset không? Phụ thuộc yếu tố gì?
12. Tại sao diskless replication không có nghĩa “không cần COW”?
13. Vì sao Redis RSS có thể chưa giảm ngay sau khi `DEL` hoặc eviction nhiều key?
14. Tại sao cộng `used_memory + used_memory_dataset + mem_replication_backlog` trực tiếp dễ đếm trùng?
15. Những chỉ số nào cần thu thập trước khi kết luận Redis có memory leak?
16. Khi cache miss tăng vì eviction, vì sao PostgreSQL có thể quá tải theo?
17. Một Stream chứa event chưa xử lý có nên dùng `allkeys-lru` giống cache metadata không?
18. Vì sao replica cũng cần dự phòng memory khi sắp được promote thành primary?
19. Trong Redis Cluster, vì sao cân bằng số slot không chắc cân bằng RAM/headroom?
20. Khi Redis gần OOM, Java retry `INCR` vô hạn có thể tạo lỗi gì?
21. Vì sao chỉ dùng `used_memory/maxmemory` để alert là thiếu?
22. Lab `docker stop` với Redis có AOF có tự chứng minh khả năng chịu mất điện không?
23. Khi memory tăng lúc AOF rewrite, bạn sẽ so những chỉ số Redis/OS nào để tìm nguyên nhân?

**Ghi nhớ:** Redis cần một **ngân sách RAM tổng thể**, không chỉ `maxmemory`. Replication backlog và output buffers, AOF/RDB, fork/COW, allocator fragmentation, bộ nhớ OS/cgroup và workload tăng đột biến đều có thể đẩy RSS vượt phần dữ liệu mà eviction đang kiểm soát. `mem_not_counted_for_evict` giúp nhìn một phần buffer ngoài phép tính eviction nhưng **không thay thế phép đo RSS/COW**. Chọn eviction policy dựa vào dữ liệu được phép mất, tính headroom cho từng primary/replica, theo dõi memory peak và kiểm thử full sync/rewrite/burst ở lab. Khi Redis có vai trò giữ trạng thái nghiệp vụ, **thêm RAM không thay thế backup, persistence, idempotency hay kiểm soát dữ liệu**.

### Tài liệu tham khảo chính thức

- [Redis key eviction và maxmemory](https://redis.io/docs/latest/develop/reference/eviction/).
- [INFO — memory, clients, persistence, stats](https://redis.io/docs/latest/commands/info/).
- [MEMORY STATS — chi tiết thống kê RAM](https://redis.io/docs/latest/commands/memory-stats/).
- [Redis persistence — RDB, AOF và fork/COW](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).
- [Redis replication — backlog và full/partial synchronization](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- [BGREWRITEAOF — rewrite AOF trong nền](https://redis.io/docs/latest/commands/bgrewriteaof/).
- [Redis Cluster — kiến trúc shard/replica và mở rộng](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/).

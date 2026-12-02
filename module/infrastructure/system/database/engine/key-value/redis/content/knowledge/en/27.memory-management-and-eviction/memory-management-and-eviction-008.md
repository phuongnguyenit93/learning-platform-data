# Phân mảnh, allocator và active defragmentation trong Redis

> **Chương:** Bộ nhớ và thu hồi  
> **Dịch vụ:** `DATABASE_ENGINE_KEY_VALUE_REDIS`  
> **Chủ đề:** Phân mảnh bộ nhớ, allocator (đặc biệt jemalloc), phân tích `used_memory` và RSS, `INFO memory`, `MEMORY STATS`, active defragmentation, `MEMORY PURGE`, cấu hình ngưỡng/CPU và những đánh đổi độ trễ.  
> **Bối cảnh:** Redis là hệ thống khóa–giá trị trong bộ nhớ cho String, Hash, Set, Sorted Set, Streams, TTL và cache, có persistence, replication, clustering và Java client. Khi ứng dụng thêm/xóa/sửa key liên tục, bộ nhớ Redis **đang sử dụng theo thống kê** có thể giảm nhưng **RAM hệ điều hành nhìn thấy** vẫn cao.

Một dịch vụ Java dùng Redis để lưu cache sản phẩm. Trong giờ cao điểm, Redis cấp phát khoảng 8 GiB cho nhiều key và Hash. Đến nửa đêm, ứng dụng xóa hoặc để hết hạn phần lớn key; `used_memory` giảm về 3 GiB, nhưng công cụ giám sát vẫn báo tiến trình Redis giữ gần 7 GiB RAM (RSS). Đã có “memory leak” hay chưa? Có cần gọi `FLUSHALL`, tăng `maxmemory`, restart Redis hay bật active defragmentation?

**Chưa thể kết luận.** Redis cấp phát thông qua **memory allocator**. Khi key được xóa, Redis trả vùng nhớ cho allocator; allocator có thể **giữ lại** các trang để tái sử dụng, vì trên trang ấy vẫn có những object sống hoặc việc trả trang cho OS chưa thuận lợi. Đây có thể là **phân mảnh bộ nhớ**, **bộ nhớ rảnh trong allocator chưa được purge**, hoặc **overhead khác** chứ không nhất thiết là leak.

Để xử lý đúng, cần trả lời lần lượt:

1. Redis thực sự đang giữ bao nhiêu dữ liệu/overhead theo `used_memory`?
2. Bao nhiêu **trang active** vượt trên lượng allocator đang cấp cho đối tượng?
3. Bao nhiêu trang allocator còn resident nhưng có thể trả cho OS?
4. Bao nhiêu RSS thuộc về stack, mã chương trình, thư viện, buffers hoặc thành phần không thuộc allocator?
5. Có đang xảy ra RDB/AOF fork, copy-on-write, replication backlog, client buffers hay memory pressure ở container?
6. Nếu thật sự **external fragmentation**, Redis build có hỗ trợ **active defragmentation** không; bật nó có cải thiện RAM mà không làm p99 latency xấu hơn không?

Bài này đào sâu cách quan sát và quyết định, không mặc định mọi tỷ lệ RSS/used_memory cao đều cần “dồn bộ nhớ”.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt dữ liệu logic, allocation, resident memory và giới hạn RAM hệ điều hành.
2. Giải thích **internal** và **external fragmentation** trong Redis allocator.
3. Nêu tác dụng của jemalloc, size classes, arenas, pages và allocator caches ở mức vận hành.
4. Đọc `used_memory`, `used_memory_rss`, `used_memory_peak`, `mem_allocator` và `maxmemory`.
5. Diễn giải `allocator_allocated`, `allocator_active`, `allocator_resident` cùng ba nhóm ratio/bytes.
6. Biết vì sao `mem_fragmentation_ratio` **không** là thước đo trực tiếp duy nhất của phân mảnh allocator.
7. Sử dụng `MEMORY STATS`, `MEMORY DOCTOR`, `MEMORY USAGE` và `MEMORY MALLOC-STATS` phù hợp.
8. Phân biệt **active defragmentation** với `MEMORY PURGE` và cơ chế eviction.
9. Kiểm tra Redis build hỗ trợ active defrag và hiểu các cấu hình ngưỡng/CPU của nó.
10. Thiết kế rollout bật/tắt `activedefrag` có quan sát và ngưỡng rollback.
11. Hiểu liên hệ giữa xóa key, TTL, lazy freeing, RDB/AOF fork và copy-on-write.
12. Dự toán headroom cho container, Linux host và Redis Cluster/replicas.
13. Dùng Java Jedis đọc memory metrics và phân loại thay vì phản ứng theo một ratio.
14. Thực hiện lab an toàn, không dùng lệnh phá dữ liệu production để tạo phân mảnh.
15. Viết checklist giám sát, sự cố và kiểm tra trước khi tối ưu.

## 2. Bức tranh tổng thể: dữ liệu, allocator, RSS và giới hạn máy

Redis quản lý nhiều lớp bộ nhớ:

```mermaid
flowchart TB
    A["Ứng dụng: key, value, TTL, client buffers"] --> B["Redis objects và cấu trúc dữ liệu"]
    B --> C["Allocator allocations: allocated bytes"]
    C --> D["Allocator active pages"]
    D --> E["Allocator resident pages"]
    E --> F["Process RSS nhìn từ hệ điều hành"]
    F --> G["RAM host/container và headroom"]
    H["RDB/AOF fork, COW, system buffers, code/stack"] --> G
```

Các đại lượng không cùng ý nghĩa:

| Lớp | Câu hỏi | Ví dụ metric |
| --- | --- | --- |
| Payload/keyspace | Có bao nhiêu key và cấu trúc dữ liệu? | `DBSIZE`, `INFO keyspace` |
| Redis allocator demand | Redis đang cấp phát bao nhiêu byte? | `used_memory`, `allocator_allocated` |
| Allocator active pages | Allocator giữ bao nhiêu trang active cho allocations hiện có? | `allocator_active` |
| Allocator resident pages | Bao nhiêu bộ nhớ allocator còn resident? | `allocator_resident` |
| Toàn Redis process resident | OS đang thấy tiến trình Redis dùng bao nhiêu RAM resident? | `used_memory_rss` |
| Giới hạn logic Redis | Ngưỡng eviction/OOM trên memory accounting của Redis | `maxmemory`, `maxmemory_policy` |
| Giới hạn thực tế | RAM/cgroup limit mà OS áp dụng | Host/container memory metrics |

**Quan trọng:** `maxmemory` không phải một hard cap cho **RSS của toàn tiến trình/cả host**, nhất là khi có phân mảnh, client/replication buffers hoặc RDB/AOF child process. Cần đặt `maxmemory` **thấp hơn đáng kể** memory limit thực tế theo workload và các loại overhead được quan sát.

### 2.1. Vì sao memory không giảm ngay sau DEL?

Giả sử một trang allocator chứa nhiều object A, B, C. Redis xóa B, nhưng A/C vẫn sống. Allocator có thể tái sử dụng vùng B cho lần cấp phát sau, song **không thể trả nguyên trang** về OS chỉ vì B đã biến mất.

```text
Trang RAM trước xóa:
+--------------------------+
|  A  |  B  |   C   |  D   |
+--------------------------+

Trang RAM sau xóa B:
+--------------------------+
|  A  |free |   C   |  D   |
+--------------------------+

=> Redis không dùng B nữa; allocator có chỗ tái sử dụng.
=> Trang vẫn chứa A/C/D, nên RSS có thể không giảm.
```

Đó là hành vi quản lý bộ nhớ bình thường, không tự chứng minh leak.

## 3. Phân mảnh bộ nhớ là gì?

Phân mảnh xảy ra khi cấu trúc cấp phát khiến dung lượng thực tế cần dùng vượt dung lượng ứng dụng có thể khai thác hiệu quả.

### 3.1. Internal fragmentation: lãng phí bên trong block

Allocator thường nhóm kích thước allocation vào các **size classes**. Một object cần 70 bytes có thể được đặt vào block lớn hơn một chút tùy allocator và alignment; phần chênh là **internal fragmentation**.

Ví dụ:

```text
Object cần 70 B
Allocator cấp block 80 B
Lãng phí bên trong block = 10 B (minh họa)
```

Đây chỉ là ví dụ giải thích, **không khẳng định jemalloc luôn cấp 80 B cho yêu cầu 70 B**. Size classes khác theo bản build/architecture. Thống kê `allocator_allocated` có thể đã bao hàm lãng phí nội bộ ở mức allocator; không lấy tỷ lệ RSS/used_memory để tách chính xác mỗi block.

### 3.2. External fragmentation: khoảng trống giữa các allocations đang sống

Khi các key có kích thước khác nhau bị xóa/sửa liên tục, các trang active còn nhiều vùng rỗng xen kẽ với object chưa xóa. Các vùng rỗng có thể không ghép thành trang có thể trả OS.

```text
Page 1: [LIVE] [free] [LIVE] [free]
Page 2: [free] [LIVE] [free] [LIVE]
Page 3: [LIVE] [free] [LIVE] [free]

Tổng free bytes có thể khá lớn,
nhưng không có toàn trang dễ trả OS.
```

**`allocator_frag_ratio` và `allocator_frag_bytes`** là chỉ số gần hơn với **external fragmentation** so với `mem_fragmentation_ratio` tổng quát.

### 3.3. Churn làm tăng rủi ro phân mảnh

Các workload dễ tạo churn:

- Tạo và xóa nhiều key nhỏ trong cùng phút.
- Giá trị String thường xuyên thay đổi kích thước.
- Hash/Set/Sorted Set được thêm và xóa phần tử với kích thước không đều.
- Streams có retention/trimming liên tục.
- Session TTL ngắn, có hàng loạt expire và recreate.
- Cache LRU/LFU có nhiều evictions.
- Keys thay đổi giữa compact encoding và cấu trúc lớn.
- Traffic tăng đột biến rồi giảm mạnh sau peak.

**Không phải** mọi churn đều tạo phân mảnh nghiêm trọng; allocator thường tái sử dụng chunk hiệu quả, và đặc tính workload thực tế mới quyết định.

## 4. Allocator: jemalloc, libc malloc và môi trường triển khai

Redis cấp phát bộ nhớ thông qua một allocator như **jemalloc**, **libc malloc** hoặc allocator khác được chọn khi build.

`jemalloc` được Redis dùng phổ biến trên Linux do khả năng quản lý các nhóm allocation và thống kê chi tiết. Redis còn có tính năng **active defragmentation** tận dụng các API/khả năng đặc thù của **jemalloc được build cùng Redis**.

Lệnh quan sát:

```redis
INFO memory
```

Tìm trường:

```text
mem_allocator:jemalloc-...
```

Giá trị cụ thể phụ thuộc binary, version và môi trường. Không khẳng định “mọi Redis Linux đều có jemalloc” — bản Redis build riêng hoặc một server Redis-compatible có thể khác.

### 4.1. Vì sao allocator thường không trả toàn bộ RAM?

Allocator muốn tái sử dụng nhanh những block vừa giải phóng; trả trang về OS có chi phí và không phải trang nào cũng có thể trả khi còn object sống.

Điều này tạo ba hiện tượng khác nhau:
1. **Có free chunks nằm trong active pages:** external fragmentation.
2. **Có pages allocator giữ resident nhưng chưa active:** memory có thể được purge/returned.
3. **Có RSS ngoài allocator:** code, libraries, stack, các thành phần tiến trình.

Mỗi hiện tượng cần chẩn đoán và biện pháp khác nhau.

### 4.2. jemalloc có phải bản sửa của Redis không?

Với Redis Open Source tự build, cơ chế active defrag yêu cầu bản Redis được biên dịch với **jemalloc được Redis hỗ trợ cho defragmentation** (theo tài liệu cấu hình Redis). Có `mem_allocator:jemalloc...` là tín hiệu hữu ích nhưng vẫn nên xác minh lệnh config trên đúng binary; không mặc định mọi phiên bản jemalloc/binary đều tương thích.

### 4.3. Allocator không thay database semantics

Active defrag chỉ sắp xếp/cấp phát lại vùng nhớ để giảm lãng phí; về contract, nó **không đổi key/value, TTL, kiểu dữ liệu hoặc nội dung Streams**. Nếu ứng dụng dùng script/module native tự giữ con trỏ vào cấu trúc nội bộ Redis sai cách, module phải tuân thủ API/ABI của Redis, không được dựa vào địa chỉ object bất biến.

## 5. INFO memory: các trường cần đọc trước khi quyết định

```redis
INFO memory
```

Một tập trường thường hữu ích:

| Trường | Ý nghĩa | Lỗi diễn giải hay gặp |
| --- | --- | --- |
| `used_memory` | Bytes Redis đã cấp phát qua allocator | Không phải RAM thật OS cần |
| `used_memory_human` | Dạng dễ đọc của `used_memory` | Làm tròn, không dùng cho phép tính chính xác |
| `used_memory_rss` | Resident set size của Redis process theo OS | Không chỉ là fragmentation |
| `used_memory_peak` | Đỉnh allocated memory của process | Không phải chính xác RSS peak của container |
| `used_memory_overhead` | Overhead quản lý dữ liệu/cấu trúc Redis | Không phải mọi RSS overhead |
| `used_memory_dataset` | Phần dataset theo cách Redis tính | Không phải disk size RDB |
| `maxmemory` | Giới hạn memory accounting cho eviction/OOM | Không phải cgroup memory limit |
| `maxmemory_policy` | Chính sách chọn key evict hoặc noeviction | Không giảm allocator fragmentation trực tiếp |
| `mem_allocator` | Allocator được build cùng Redis | Không chứng minh active defrag đã bật |
| `mem_fragmentation_ratio` | `used_memory_rss / used_memory` | Không phải true external-fragmentation ratio |
| `mem_fragmentation_bytes` | Chênh `used_memory_rss − used_memory` | Chứa overhead ngoài allocator |
| `allocator_allocated` | Allocator bytes đã cấp phát | Có thể gần `used_memory` |
| `allocator_active` | Các trang active của allocator | Có thể > allocated do external frag |
| `allocator_resident` | Các trang allocator vẫn resident | Có thể > active do trang chưa purge |
| `allocator_frag_ratio` | `active / allocated` | Đo external fragmentation gần hơn |
| `allocator_frag_bytes` | `active − allocated` | Cần xem lượng tuyệt đối |
| `allocator_rss_ratio` | `resident / active` | Thường phản ánh các trang có thể được trả OS |
| `allocator_rss_bytes` | `resident − active` | Không nhất thiết toàn bộ purge được ngay |
| `rss_overhead_ratio` | `process RSS / allocator resident` | Không nhất thiết do allocator |
| `rss_overhead_bytes` | `process RSS − allocator resident` | Mã chương trình, stack, libraries... |
| `active_defrag_running` | Mức CPU effort active defrag đang cố dùng | Không tự bằng measured CPU% thực |
| `mem_not_counted_for_evict` | Một số bộ nhớ buffer không được tính vào eviction | Không thể bỏ khỏi RAM sizing |

**Phiên bản Redis/allocator/managed edition có thể thiếu một số field.** Parser giám sát cần chịu được field không tồn tại, ghi rõ thiếu dữ liệu thay vì thay bằng 0 và kết luận sai.

## 6. Tách RSS thành ba khoảng chênh lệch

Ba tầng allocator hữu ích:

```text
allocator_allocated
        |
        | + allocator_frag_bytes
        v
allocator_active
        |
        | + allocator_rss_bytes
        v
allocator_resident
        |
        | + rss_overhead_bytes
        v
used_memory_rss
```

Trong những trường hợp thông thường có các quan hệ gần đúng:

```text
allocator_frag_ratio = allocator_active / allocator_allocated
allocator_frag_bytes = allocator_active - allocator_allocated

allocator_rss_ratio  = allocator_resident / allocator_active
allocator_rss_bytes  = allocator_resident - allocator_active

rss_overhead_ratio   = used_memory_rss / allocator_resident
rss_overhead_bytes   = used_memory_rss - allocator_resident

mem_fragmentation_ratio = used_memory_rss / used_memory
mem_fragmentation_bytes = used_memory_rss - used_memory
```

Vì `allocator_allocated` thường gần `used_memory`, tổng ba loại chênh lệch (frag, allocator RSS, RSS overhead) thường **giải thích phần lớn** sự khác biệt RSS/used_memory. Không ép bằng nhau tuyệt đối trên mọi allocator, version, thời điểm lấy mẫu hoặc trường hợp swap/OS accounting khác thường.

### 6.1. “Allocator frag” và “Allocator RSS” khác nhau

- `allocator_frag_bytes`: khoảng chênh giữa trang **active** và allocation **còn dùng**. Đây là mục tiêu chính của active defrag.
- `allocator_rss_bytes`: khoảng chênh giữa trang **resident** và trang **active**. Đây là nơi việc purge trả trang cho OS có thể hữu ích.
- `rss_overhead_bytes`: vùng resident của **tiến trình** mà allocator stats không bao gồm.

Nếu vấn đề chủ yếu là `allocator_rss_bytes`, chỉ bật active defrag có thể không nhắm đúng nguyên nhân. Nếu vấn đề chủ yếu là `rss_overhead_bytes`, càng không nên gọi đó là external fragmentation của jemalloc.

## 7. Ví dụ số: cùng RSS cao nhưng nguyên nhân khác nhau

Các giá trị dưới đây **minh họa**, không phải phép đo từ một Redis instance thật.

### 7.1. Trường hợp A: external fragmentation nổi bật

| Metric | Giá trị |
| --- | ---: |
| `used_memory` | 4,0 GiB |
| `allocator_allocated` | 4,0 GiB |
| `allocator_active` | 5,4 GiB |
| `allocator_resident` | 5,6 GiB |
| `used_memory_rss` | 5,8 GiB |

Suy ra:
- `allocator_frag_ratio = 5,4 / 4,0 = 1,35`, dư **1,4 GiB** ở active pages.
- `allocator_rss_ratio = 5,6 / 5,4 ≈ 1,037`, retained pages ngoài active không lớn.
- `mem_fragmentation_ratio = 5,8 / 4,0 = 1,45`.

Ở đây **active defragmentation có thể đáng thử** nếu build hỗ trợ và chi phí CPU/p99 cho phép. Không có nghĩa “bật là reclaim chắc chắn 1,4 GiB”, vì cấu trúc allocation và workload còn tiếp diễn.

### 7.2. Trường hợp B: pages chưa được trả OS

| Metric | Giá trị |
| --- | ---: |
| `used_memory` | 4,0 GiB |
| `allocator_allocated` | 4,0 GiB |
| `allocator_active` | 4,2 GiB |
| `allocator_resident` | 6,1 GiB |
| `used_memory_rss` | 6,3 GiB |

Tỷ lệ:
- `allocator_frag_ratio = 4,2 / 4,0 = 1,05`: external fragmentation thấp.
- `allocator_rss_ratio = 6,1 / 4,2 ≈ 1,45`: retained allocator RSS đáng kể.
- `mem_fragmentation_ratio = 6,3 / 4,0 = 1,575`: trông rất cao.

Đây **không phải lý do tốt để bật active defrag ngay**; cần xem jemalloc purge/background reclaim, peak history, khả năng tái sử dụng memory và `MEMORY PURGE` trong lab/cửa sổ bảo trì phù hợp.

### 7.3. Trường hợp C: dataset rất nhỏ

Redis dùng 8 MiB, RSS 25 MiB, nên `mem_fragmentation_ratio≈3,125`. Chênh chỉ 17 MiB có thể chủ yếu từ process startup, code, stacks hoặc libraries. Đánh dấu “fragmentation khẩn cấp” chỉ vì ratio >3 sẽ tạo false alert.

### 7.4. Bài học từ ba ví dụ

**Xem cả bytes và ratio**, cùng kích thước nền, peak và xu hướng qua nhiều mẫu. Không đặt một ngưỡng cứng `mem_fragmentation_ratio > 1.5` cho mọi Redis.

## 8. MEMORY STATS: phân tích cấu trúc theo tầng

```redis
MEMORY STATS
```

Lệnh trả nhiều thông tin (trong RESP2 thường là danh sách tên–giá trị, trong RESP3 có thể là map) như:

- `peak.allocated`: đỉnh allocation của Redis.
- `total.allocated`: bytes hiện tại.
- `startup.allocated`: overhead ban đầu.
- `overhead.total`: overhead quản lý/keyspace/buffers.
- `dataset.bytes` và `dataset.percentage`.
- `keys.count` và `keys.bytes-per-key`.
- `allocator.allocated` / `allocator.active` / `allocator.resident`.
- `allocator-fragmentation.ratio` và `allocator-fragmentation.bytes`.
- `allocator-rss.ratio` / `allocator-rss.bytes`.
- `rss-overhead.ratio` / `rss-overhead.bytes`.
- `fragmentation` / `fragmentation.bytes`.

Đây là một ảnh đo chi tiết hơn `INFO memory`, không phải bảng cho biết chính xác “key nào tạo bao nhiêu external fragmentation”.

### 8.1. Không so các field khác tên như thể cùng nghĩa

Ví dụ:
- `dataset.bytes` không bằng `used_memory_rss`.
- `keys.bytes-per-key` là trung bình theo dataset, không phải mỗi String nhỏ tiêu tốn đúng bấy nhiêu.
- `allocator-fragmentation.bytes` không bằng `fragmentation.bytes`.
- `peak.allocated` không bằng RSS peak toàn host.

Nếu một metric thiếu trên phiên bản hiện hành, tránh thay bằng phép suy đoán không căn cứ.

## 9. MEMORY USAGE, DOCTOR, MALLOC-STATS: chọn đúng công cụ

```redis
MEMORY USAGE lab:memory:008:product
MEMORY STATS
MEMORY DOCTOR
MEMORY MALLOC-STATS
```

| Lệnh | Câu hỏi trả lời | Chi phí/lưu ý |
| --- | --- | --- |
| `MEMORY USAGE key` | Key/value cùng overhead cấp phát dùng bao nhiêu bytes? | Với aggregate dùng sampling; không là RSS của key |
| `MEMORY USAGE key SAMPLES 0` | Ước tính toàn bộ nested elements | Có thể đắt trên Hash/Set/ZSet rất lớn |
| `MEMORY STATS` | Redis allocation/overhead/allocator fragments toàn instance | Tập field tùy version |
| `MEMORY DOCTOR` | Heuristic report về vấn đề memory | Không thay dữ liệu đo hoặc diagnosis |
| `MEMORY MALLOC-STATS` | Thống kê allocator chi tiết (jemalloc build) | Output dài, có thể tốn thời gian, hạn chế production |
| `MEMORY PURGE` | Yêu cầu allocator trả các pages rảnh về OS | Có thể chậm; không là defrag các object sống |

### 9.1. MEMORY USAGE không định vị được “key gây phân mảnh”

`MEMORY USAGE` báo lượng memory key cần theo Redis allocations, gồm overhead, không báo “vị trí các trang RAM được chia sẻ với key khác”. Xóa key lớn chưa chắc trả tương ứng số byte về OS ngay.

Lệnh có option `SAMPLES`: mặc định sample 5 nested values đối với aggregate; `SAMPLES 0` duyệt mọi phần tử để ước tính đầy đủ. **Không chạy `SAMPLES 0` trên cấu trúc hàng triệu phần tử giữa giờ cao điểm** chỉ để tìm một vài byte chênh lệch.

### 9.2. MEMORY DOCTOR là gợi ý

`MEMORY DOCTOR` đưa ra chẩn đoán heuristics. Nó có thể thông báo ratio bất thường, peak allocator hoặc gợi ý xử lý. Vẫn cần kiểm tra `INFO`, OS memory, COW, container limits và workload để xác định nguyên nhân gốc.

### 9.3. Managed Redis có thể giới hạn lệnh

Redis Cloud/Software có chính sách compatibility riêng; không giả định `MEMORY STATS`, `MEMORY DOCTOR`, `MEMORY PURGE` hoặc `CONFIG SET activedefrag` đều được cho phép như Redis Open Source tự quản lý. Hãy dùng metrics/control plane và hướng dẫn từ nhà cung cấp nếu command bị hạn chế.

## 10. Active defragmentation là gì?

Redis hỗ trợ **active defragmentation** (online defrag) từ Redis Open Source 4.0 trong build hỗ trợ jemalloc đặc thù. Đây là cơ chế để Redis **di chuyển một số allocations còn sống sang vị trí hợp lý hơn**, nhờ vậy các trang cũ có thể trở nên rỗng, sau đó allocator có thể thu hồi/tái sử dụng chúng hiệu quả hơn.

```text
Trước active defrag:
Page A: [LIVE1][free  ][LIVE2][free  ]
Page B: [free ][LIVE3][free ][LIVE4]

Trong quá trình:
Redis kiểm tra allocations, có thể chuyển những object phù hợp
sang các vùng giúp trang cũ dần ít bị giữ lại.

Sau khi đủ điều kiện:
Page A: [free ][free ][free ][free ] -> có thể được allocator trả OS
Page B: [LIVE1][LIVE2][LIVE3][LIVE4]
```

Sơ đồ mang tính khái niệm; thuật toán thực tế phụ thuộc jemalloc API, size class, trang/bins và cấu trúc dữ liệu Redis. Không có đảm bảo sắp xếp mọi key vào một trang hoàn hảo.

### 10.1. “Active” không đồng nghĩa background worker không tốn CPU

Redis thực hiện công việc defrag **tăng dần, có giới hạn effort**, trong logic của server. Công việc này tiêu CPU và có thể cạnh tranh với xử lý lệnh, khiến p95/p99 latency tăng nếu quá tích cực. Nó không phải một thao tác hoàn toàn miễn phí hoặc một garbage collector Java riêng biệt.

### 10.2. Defrag bảo toàn logic dữ liệu, nhưng có chi phí tạm thời

Mục tiêu là **giữ nguyên giá trị dữ liệu** khi thay vị trí cấp phát. Trong lúc move/reallocate vẫn có overhead CPU, thao tác memory và tác động lên cache hierarchy/COW. Tỷ lệ tiết kiệm RAM không cố định và có thể thay đổi khi workload tiếp tục churn.

### 10.3. Không tự động chạy khi có bất kỳ free byte nào

Active defrag dùng **ngưỡng lãng phí tính theo bytes và tỷ lệ**, cùng ngân sách CPU. Một instance RAM nhỏ hoặc fragmentation không đáng kể có thể không được kích hoạt dù config `activedefrag yes`.

## 11. Điều kiện bật active defragmentation

Trước khi cân nhắc bật, xác nhận:

1. Redis build là **Redis Open Source** hoặc sản phẩm được tài liệu hóa có hỗ trợ feature.
2. Allocator phù hợp, thường là jemalloc được Redis build hỗ trợ.
3. Version/config có `activedefrag` và các tham số đi kèm.
4. `allocator_frag_bytes` và `allocator_frag_ratio` cho thấy external fragmentation thực sự đáng kể.
5. CPU p99/latency ngân sách đủ để dành effort cho defrag.
6. Memory headroom đủ cho các tác vụ background, replication, RDB/AOF.
7. Có rollback nếu p99 tăng, cpu saturation hoặc memory không cải thiện.

Kiểm tra **read-only**:

```redis
INFO server
INFO memory
CONFIG GET activedefrag
CONFIG GET active-defrag-*
```

`CONFIG GET active-defrag-*` là dạng pattern cho Redis Open Source khi ACL cho phép. Nếu phiên bản/edition không liệt kê một option, không đoán nó đã mặc định theo một tài liệu của bản khác.

### 11.1. Khi Redis không hỗ trợ jemalloc cần thiết

Nếu chạy lệnh `CONFIG SET activedefrag yes` trên binary không hỗ trợ, Redis có thể trả lỗi rằng active defragmentation yêu cầu Redis được biên dịch với bản **jemalloc** phù hợp. Đừng cố sửa bằng flag OS tùy tiện; lựa chọn là dùng build được hỗ trợ hoặc tối ưu workload/capacity và quy trình thay node.

### 11.2. Default thay đổi theo bản phân phối

Trong file `redis.conf` chính thức của một số dòng Redis OSS, ví dụ config `activedefrag no` được chú thích là **disabled by default**. Nhưng với Redis Software/Cloud, bản build và các bản Redis khác, không nên tuyên bố một giá trị mặc định chung. **Luôn đọc config đang chạy** và lịch thay đổi của sản phẩm.

## 12. Cấu hình điều khiển active defrag

Ví dụ các directive trong Redis Open Source hỗ trợ:

```conf
# Chỉ minh họa — KHÔNG thay config production theo các con số này
activedefrag no
active-defrag-ignore-bytes 100mb
active-defrag-threshold-lower 10
active-defrag-threshold-upper 100
active-defrag-cycle-min 1
active-defrag-cycle-max 25
active-defrag-max-scan-fields 1000
```

| Tham số | Ý nghĩa | Đánh đổi |
| --- | --- | --- |
| `activedefrag` | Cho phép/tắt active defragmentation | Tăng CPU khi thực hiện; có thể giảm external frag |
| `active-defrag-ignore-bytes` | Lượng fragmentation lãng phí tối thiểu trước khi bắt đầu | Tránh chạy vì vài MiB không đáng kể |
| `active-defrag-threshold-lower` | Ngưỡng % external frag bắt đầu effort | Quá thấp có thể tăng hoạt động không cần |
| `active-defrag-threshold-upper` | Mốc % external frag dùng effort tối đa | Nên lớn hơn lower |
| `active-defrag-cycle-min` | Mức CPU effort tối thiểu khi bắt đầu | Ảnh hưởng p99 ngay cả khi frag vừa chạm ngưỡng |
| `active-defrag-cycle-max` | Mức CPU effort tối đa khi fragmentation cao | Quá cao có thể làm tăng latency |
| `active-defrag-max-scan-fields` | Giới hạn số phần tử cấu trúc lớn xử lý trong một lần scan | Điều hòa pause/tiến độ defrag |

Các giá trị trên là **ví dụ thường thấy trong redis.conf**, không khẳng định default trên mọi version/managed deployment. `active-defrag-threshold-lower 10` nghĩa **10%**, không phải ratio 10 lần. `active-defrag-ignore-bytes 100mb` nghĩa khoảng 100 MB bộ nhớ phân mảnh bị lãng phí, không phải “Redis chỉ hoạt động khi total RAM >100 MB”.

### 12.1. Điều kiện khởi động gồm tỷ lệ và lượng tuyệt đối

Một trường hợp minh họa:
- `allocator_frag_ratio` khoảng `1.20` → external fragmentation tương đương ~20%.
- `allocator_frag_bytes` chỉ 8 MiB.
- `active-defrag-ignore-bytes=100mb`.

Dù tỷ lệ > lower=10%, lãng phí chỉ 8 MiB không đạt ngưỡng bytes; defrag có thể **không chạy**. Đây là hành vi có chủ đích để tránh CPU overhead khi lợi ích quá nhỏ.

### 12.2. Mức effort tăng theo fragmentation

Khi fragmentation nằm gần `threshold-lower`, Redis dùng effort gần `cycle-min`. Khi tăng về `threshold-upper`, effort có thể nâng tới `cycle-max`. Đó là **CPU budget/effort mục tiêu** cho hoạt động trong Redis, **không phải giới hạn tổng CPU của container** và không bảo đảm đường thẳng đơn giản với bytes được giải phóng.

### 12.3. Không tinh chỉnh đồng thời tất cả thông số

Nếu kết quả p99 xấu đi sau khi bật:
1. Xem `active_defrag_running` và CPU host.
2. Xem fragmentation có thật sự giảm không.
3. Hạ effort hoặc tắt lại `activedefrag` theo rollback.
4. Chỉ chỉnh một biến chính mỗi giai đoạn để có dữ liệu nhân quả.
5. Tái đánh giá trong giờ peak và giờ ít tải.

## 13. INFO stats và active_defrag_running đo cái gì?

Theo Redis `INFO`, một số field liên quan:

```redis
INFO memory
INFO stats
```

| Field | Cách đọc | Lưu ý |
| --- | --- | --- |
| `active_defrag_running` | Mức phần trăm effort CPU mà Redis định dùng cho active defrag, 0 khi không active | Không bằng chính xác process CPU |
| `active_defrag_hits` | Các lần reallocation value do active defrag thực hiện | Có thể phụ thuộc version |
| `active_defrag_misses` | Các lần reallocation bị bỏ qua/không thành công | Không tự là lỗi dữ liệu |
| `active_defrag_key_hits` | Số key đã được defrag | Không phải số key toàn DB |
| `active_defrag_key_misses` | Số key bị bỏ qua trong xử lý | Không suy ra “mất key” |
| `total_active_defrag_time` | Thời gian lũy kế ở điều kiện kích hoạt fragmentation | Tùy Redis version |
| `current_active_defrag_time` | Thời gian kể từ lần fragmentation vượt ngưỡng gần nhất | Không là thời gian còn lại |
| `allocator_frag_bytes` | External frag bytes | Metric mục tiêu để xem hiệu quả |
| `used_memory_rss` | Process resident bytes | Đích cuối, có độ trễ khi OS reclaim |

Không lấy `active_defrag_hits tăng` làm bằng chứng duy nhất rằng defrag hiệu quả; phải xem **RSS/allocator bytes, CPU, p99, eviction rate** trước và sau.

### 13.1. Defrag không phải hoạt động trong mọi thời điểm

`activedefrag=yes` nhưng `active_defrag_running=0` có thể hoàn toàn bình thường: fragmentation chưa đủ ngưỡng, không có đối tượng cần di chuyển hoặc feature không active tại thời điểm lấy mẫu.

### 13.2. Memory giảm chậm không đồng nghĩa lỗi

Ngay cả khi `allocator_frag_bytes` giảm, `used_memory_rss` có thể không giảm lập tức do allocator resident pages chưa purge, system accounting hoặc áp lực task khác. Hãy theo dõi xu hướng nhiều phút/giờ và các tầng metric.

## 14. MEMORY PURGE: trả trang rảnh, không dồn object sống

```redis
MEMORY PURGE
```

Redis mô tả lệnh này là **yêu cầu allocator cố trả những dirty pages có thể reclaim**. Nó được triển khai hữu ích khi dùng **jemalloc**; với allocator khác có thể là **no-op trả OK**.

### 14.1. Khác nhau giữa PURGE và active defrag

| Vấn đề | Active defrag | `MEMORY PURGE` |
| --- | --- | --- |
| Mục tiêu | Dồn các allocations còn sống để giảm **external frag** | Trả trang đã rảnh trong allocator về OS |
| Target metric gần nhất | `allocator_frag_bytes` | `allocator_rss_bytes` / process RSS |
| Điều kiện | Redis build hỗ trợ jemalloc defrag | jemalloc purge implementation |
| Tính chất | Có thể chạy tăng dần theo ngưỡng | Lệnh chủ động, có thể tốn thời gian |
| Gây biến đổi key? | Không đổi logic dữ liệu | Không |
| Bảo đảm RSS giảm N bytes? | Không | Không |
| Thay eviction? | Không | Không |

### 14.2. Vì sao PURGE trả OK mà RSS không thay đổi?

- Không có trang rảnh đủ điều kiện reclaim.
- Trang vẫn chứa các objects đang sống.
- Allocator thực hiện no-op vì build khác jemalloc.
- OS/allocator reclaim theo lịch riêng hoặc metric có độ trễ.
- Phần RSS cao nằm ngoài allocator và không phải đối tượng purge.

`MEMORY PURGE` **không thể lấy lại RAM của key đang dùng**, không sửa leak application/Redis module và không thay memory sizing.

### 14.3. Không gọi PURGE từ request path

Time complexity phụ thuộc lượng memory allocator, có thể chậm; đây là **lệnh quản trị**. Không gọi từ mỗi HTTP request, cron mỗi vài giây hoặc mọi khi `mem_fragmentation_ratio > 1.2`.

Nếu phải dùng trên Redis OSS tự quản lý, làm trong **lab/staging hoặc cửa sổ vận hành được phê duyệt**, đo thời gian lệnh và p99, và có rollback chiến lược nếu độ trễ tăng.

## 15. maxmemory và eviction khác hẳn phân mảnh

Redis cho phép cấu hình:
- `maxmemory`: ngưỡng logic dùng cho admission/eviction/OOM.
- `maxmemory-policy`: chọn key evict (như `allkeys-lru`, `allkeys-lfu`, `volatile-ttl`) hoặc `noeviction`.

**Eviction loại dữ liệu khỏi keyspace** để Redis có thể tiếp tục cấp phát cho write trong giới hạn. **Active defrag thay cách sắp xếp vùng nhớ của những object còn sống**. Hai mục tiêu khác nhau.

### 15.1. Ví dụ “used_memory thấp nhưng host OOM”

```text
maxmemory = 6 GiB
used_memory = 5.2 GiB
used_memory_rss = 7.5 GiB
container limit = 7 GiB
```

Redis có thể **chưa đạt maxmemory**, nhưng container đã thiếu RAM và có nguy cơ OOMKill do RSS/cgroup accounting. Bật `allkeys-lru` chưa chắc giải quyết ngay vì:
- Eviction kích hoạt theo memory accounting phù hợp, không theo RSS toàn tiến trình.
- Xóa key có thể tạo free chunks chứ chưa trả trang cho OS.
- RDB/AOF fork, buffers và OS overhead vẫn tồn tại.

Giải pháp cần xác định tầng memory, tăng headroom, giới hạn workload và theo dõi allocator/OS.

### 15.2. mem_not_counted_for_evict

Redis có `mem_not_counted_for_evict` cho các vùng bộ nhớ như buffer replication/AOF không được tính khi quyết định eviction, tránh một số vòng lặp tự khuếch đại. **Không coi vùng này là không tiêu tốn RAM thực.**

### 15.3. Vì sao tăng maxmemory không chữa phân mảnh?

Tăng `maxmemory` cho phép Redis lưu **nhiều allocation logic hơn**, nhưng không làm các trang allocator đang phân mảnh tự gộp lại. Khi RSS đã sát RAM thật, tăng maxmemory có thể đẩy tiến trình đến OOMKill.

## 16. DEL, UNLINK, TTL và lazy freeing

`DEL` xóa key và trả allocation cho Redis/allocator, trong đó một số cấu trúc lớn có thể làm main thread tốn thời gian giải phóng. `UNLINK` tách key khỏi keyspace nhanh và để phần lớn reclaim memory xảy ra **bất đồng bộ**.

```redis
DEL lab:memory:008:small
UNLINK lab:memory:008:large
INFO memory
```

### 16.1. UNLINK không làm RSS giảm ngay

Có hai độ trễ:
1. **Lazy free:** object chưa được worker thread giải phóng hoàn tất.
2. **Allocator/OS:** dù memory logic đã free, trang resident chưa được trả OS.

Có thể theo dõi:

```redis
INFO memory
INFO stats
```

Các field `lazyfree_pending_objects` và `lazyfreed_objects` giúp quan sát lazyfree. Khi pending lớn, đừng vội kết luận Redis “không nhả RAM” nếu asynchronous cleanup chưa xong.

### 16.2. TTL expiration và eviction cũng tạo churn

Khi nhiều key TTL ngắn hết hạn cùng lúc, Redis có thể giải phóng hàng loạt allocations với kích thước khác nhau. Điều này có thể tạo ra sự phân mảnh ngoài, đặc biệt khi key sống xen key đã xóa.

Dàn đều TTL có thể giúp workload ổn định hơn trong một số thiết kế cache, nhưng không nên đổi TTL của session/auth chỉ để giảm fragmentation nếu làm sai semantics nghiệp vụ.

### 16.3. Không xóa dữ liệu thật để “tạo chỗ”

Không dùng `FLUSHDB`, `FLUSHALL` hoặc xóa ồ ạt keys trên production chỉ để làm giảm ratio. Nó phá dữ liệu và có thể tạo thêm churn, trong khi RSS vẫn không giảm ngay.

## 17. Data types và encoding ảnh hưởng allocation pattern

Redis tối ưu bộ nhớ bằng nhiều encoding/representation. Ví dụ:
- String nhỏ, số nguyên và String lớn có allocation khác.
- Hash nhỏ có thể dùng encoding compact; Hash lớn chuyển sang hash table.
- Set, Sorted Set, List và Streams có cấu trúc nội bộ với node/field metadata.
- Redis Streams với nhiều entries/trim có churn khác cache String thông thường.

Khi dữ liệu nhỏ được lưu thành nhiều keys riêng, overhead dictionary và key metadata có thể cao hơn lưu một số field trong Hash phù hợp. Tuy nhiên, không gom tất cả vào một Hash khổng lồ chỉ để giảm overhead:
- Hash quá lớn ảnh hưởng chi phí cập nhật và vận hành.
- TTL theo key không trực tiếp tương đương TTL từng field ở mọi version.
- Một hot key có thể trở thành bottleneck.
- Migration encoding có thể làm tăng memory/CPU tạm thời.

### 17.1. MEMORY USAGE đo key, OBJECT ENCODING đo representation

Trong **lab**:

```redis
SET lab:memory:008:counter 12345
HSET lab:memory:008:profile a 1 b 2 c 3
MEMORY USAGE lab:memory:008:counter
MEMORY USAGE lab:memory:008:profile
OBJECT ENCODING lab:memory:008:profile
```

Giá trị bytes/encoding khác theo Redis version/build/architecture và config thresholds. Không cứng hóa số đo của một máy thành tiêu chuẩn cho mọi server.

### 17.2. Chia nhỏ hay gộp key là quyết định nghiệp vụ

Tối ưu key design có thể giảm `used_memory` và overhead, nhưng **không nhất thiết giảm trực tiếp `allocator_frag_ratio`**. Đánh giá đồng thời update patterns, TTL, lệnh atomic cần thiết, Redis Cluster hash slots và Java access patterns.

## 18. RDB/AOF fork, copy-on-write và memory fragmentation

Redis persistence `BGSAVE` và `BGREWRITEAOF` thường liên quan tạo child process bằng `fork()`. Sau fork, parent và child có thể chia sẻ memory pages cho tới khi có write; **copy-on-write (COW)** giữ phiên bản trang cũ cho child.

```text
Trước fork:
Parent -> Page A

Sau fork:
Parent ---+
          +--> Page A (chung)
Child  ---+

Parent sửa dữ liệu trên Page A:
Parent ------> Page A' (COW)
Child  ------> Page A  (để ghi snapshot/rewrite)
```

### 18.1. Fragmentation và COW là hai loại overhead khác nhau

- **External fragmentation:** lãng phí trong allocator active pages.
- **COW:** trang memory bị sao chép do parent write khi child đang dùng ảnh cũ.
- **RSS parent vs RSS child:** hai process có thể cùng map trang vật lý, vì vậy **không cộng ngây thơ hai RSS** làm RAM thật; dùng host/cgroup metrics, PSS/USS nếu cần.
- **Container memory:** cần headroom cho child, buffers và memory pressure.

COW không phải “memory leak”. Active defrag có thể tạo thêm memory writes/reallocations và tương tác với fork; chính sách phiên bản Redis có thể điều tiết hoạt động này khi child đang chạy. Không mặc định “cứ bật activedefrag là BGSAVE chắc chắn chạy đồng thời bình thường và không tốn thêm RAM”.

### 18.2. Metric cần kết hợp

```redis
INFO memory
INFO persistence
INFO stats
```

Theo dõi:
- `rdb_bgsave_in_progress`, `aof_rewrite_in_progress`.
- `rdb_last_cow_size`, `aof_last_cow_size` khi version hỗ trợ.
- `latest_fork_usec` (thời gian fork).
- Peak RSS của Redis/container và OOM events.
- `allocator_frag_bytes`, `allocator_rss_bytes` trước/sau fork.
- p99 latency khi child process đang hoạt động.

### 18.3. Transparent Huge Pages và swapping

Theo hướng dẫn vận hành Redis Linux, Transparent Huge Pages (THP) có thể tăng độ trễ/COW sau fork. Swapping cũng tạo latency spikes. Khi thấy RSS cao hoặc p99 xấu, kiểm tra OS-level THP, page faults/swap I/O và memory pressure trước khi chỉ đổ lỗi allocator.

**Không tự chạy lệnh chỉnh kernel sysctl/THP trên production** từ bài học; thay đổi hạ tầng phải được SRE kiểm chứng trên đúng OS/container.

## 19. Container và Kubernetes: maxmemory không phải cgroup limit

Trong Kubernetes, giả sử container memory limit là 8 GiB còn Redis `maxmemory=7.8 GiB`. Đây thường là cấu hình **thiếu headroom** nếu Redis còn:
- allocator fragmentation/retained pages,
- server code/stack,
- replication backlog và client output buffers,
- AOF/RDB child/COW,
- transient operations và module memory.

Nếu cgroup đạt giới hạn, container có thể bị **OOMKilled** dù Redis chưa trả `OOM command not allowed` cho client.

### 19.1. Bộ chỉ số nên giám sát

| Tầng | Chỉ số |
| --- | --- |
| Redis logical | `used_memory`, `maxmemory`, `used_memory_peak` |
| Allocator | `allocator_frag_bytes`, `allocator_rss_bytes` |
| Process | `used_memory_rss`, CPU và page faults |
| Pod/container | Memory working set/usage, OOMKilled, limits/requests |
| Host | Free RAM, swap, page cache, THP/fork events |
| Persistence | COW bytes, child process duration |
| Application | Redis command latency, connection errors, cache hit/eviction |

### 19.2. Không đặt ngưỡng bằng một phần trăm cố định

Mức headroom hợp lý phụ thuộc dataset, write churn, RDB/AOF strategy, replicas, client count, cgroup và overhead. Một chiến lược an toàn hơn là **đo peak thực tế** trong load test/chaos drill và đặt `maxmemory` sao cho host/container vẫn còn chỗ cho phần RSS khác và COW.

### 19.3. Khi node còn ổn nhưng pod bị OOMKilled

Host có thể còn RAM trống, nhưng container đã chạm **cgroup limit riêng**. Đọc metrics cgroup và sự kiện Pod, không chỉ `free -m` của host. Redis active defrag không thể giải quyết mọi nguyên nhân container OOM khi workload/lệnh đang tăng quá nhanh.

## 20. Replication và Redis Cluster: quản lý memory theo node

Trong Redis Cluster, mỗi primary/replica là một Redis process có:
- dataset của shard,
- allocator riêng,
- RSS/fragmentation riêng,
- memory limit và eviction policy riêng,
- client/replication buffers riêng.

Không cộng `mem_fragmentation_ratio` của các node rồi chia số node để đo tỷ lệ fragmentation của cluster. Nếu cần bức tranh tổng, dùng **bytes có trọng số**, xem từng shard và đặc biệt các node nóng.

### 20.1. Replica cũng có thể phân mảnh

Replica áp dụng write stream, xóa key và cấp phát allocations; do đó nó có fragmentation và allocator resident overhead riêng. Một primary `allocator_frag_ratio=1.03` không bảo đảm replica cùng shard cũng 1.03.

### 20.2. Resharding làm memory thay đổi không đều

Khi chuyển slot, source/destination có giai đoạn cùng phát sinh memory overhead cho migration, buffers và key movement. Sau khi slot rời source, `used_memory` có thể giảm nhưng RSS không giảm ngay. Không kết luận “resharding thất bại” chỉ vì source RSS vẫn cao trong vài phút.

### 20.3. Failover và thay role

Sau promotion, node trước đây là replica trở thành primary, workload read/write thay đổi. Nhiều kết nối/TTL/eviction patterns cũng thay đổi, nên fragmentation theo node có thể khác. Cần alert theo **role và node identity**, không dựa vào một địa chỉ cứng.

## 21. Java Jedis: thu thập số liệu mà không can thiệp Redis

Một service Java có thể đọc `INFO memory` và `INFO stats` từ Redis. Ví dụ dùng `JedisPool` và API phổ biến của Jedis:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class RedisMemoryProbe {
    private final JedisPool pool;

    public RedisMemoryProbe(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public Map<String, String> getMemoryInfo() {
        try (Jedis jedis = pool.getResource()) {
            return parseInfo(jedis.info("memory"));
        }
    }

    public Map<String, String> getDefragStats() {
        try (Jedis jedis = pool.getResource()) {
            return parseInfo(jedis.info("stats"));
        }
    }

    public static Map<String, String> parseInfo(String content) {
        Map<String, String> result = new HashMap<>();
        if (content == null) return result;
        for (String line : content.split("\\r?\\n")) {
            if (line.isEmpty() || line.charAt(0) == '#') continue;
            int pos = line.indexOf(':');
            if (pos < 0) continue;
            result.put(line.substring(0, pos).trim(),
                       line.substring(pos + 1).trim());
        }
        return result;
    }

    public static long requiredLong(Map<String, String> info, String field) {
        String value = info.get(field);
        if (value == null) {
            throw new IllegalStateException("Missing Redis metric: " + field);
        }
        return Long.parseLong(value);
    }
}
```

Đoạn code chỉ **đọc INFO**, không chạy `CONFIG SET` hoặc `MEMORY PURGE`. Tùy Jedis version, client có thể có API RedisClient/RedisClusterClient khác; kiểm tra dependency khi triển khai thật.

### 21.1. Tính ratio đúng trong Java

```java
var m = probe.getMemoryInfo();
long allocated = RedisMemoryProbe.requiredLong(m, "allocator_allocated");
long active = RedisMemoryProbe.requiredLong(m, "allocator_active");
long resident = RedisMemoryProbe.requiredLong(m, "allocator_resident");
long rss = RedisMemoryProbe.requiredLong(m, "used_memory_rss");

if (allocated <= 0 || active <= 0 || resident <= 0) {
    throw new IllegalStateException("Invalid allocator measurements");
}

double externalFragRatio = (double) active / allocated;
long externalFragBytes = active - allocated;
double retainedRatio = (double) resident / active;
long retainedBytes = resident - active;
double rssOverheadRatio = (double) rss / resident;

System.out.printf(
    "frag=%.2f, fragBytes=%d, retained=%.2f, retainedBytes=%d, rssOverhead=%.2f%n",
    externalFragRatio, externalFragBytes, retainedRatio, retainedBytes,
    rssOverheadRatio
);
```

**Lưu ý:** đây là đoạn code phân tích **một mẫu INFO tại một thời điểm**, không phải bộ giám sát hoàn chỉnh. Metric chụp liên tục trong lúc Redis cấp phát/xóa có thể thay đổi, nên cần time series và ngưỡng ổn định.

### 21.2. Với Redis Cluster

Đối với Cluster, mỗi node có memory metrics riêng. Không gọi một `INFO memory` trên một seed node và coi đó là toàn bộ cluster. Thu thập bằng các kết nối tới từng node được phép hoặc hệ thống metrics đã hỗ trợ cluster-aware scraping.

### 21.3. Không tự động “chữa” bằng CONFIG SET từ HTTP API

Một HTTP API không nên quyết định `CONFIG SET activedefrag yes` khi một mẫu metric vượt ngưỡng. Tác vụ này cần quyền quản trị, thử nghiệm hiệu năng và change control. Tách account chỉ-đọc cho observability khỏi account có quyền thay đổi cấu hình Redis.

## 22. Bài thực hành an toàn — chỉ quan sát memory

**Điều kiện:** Redis Open Source **dành riêng cho lab** hoặc endpoint mà bạn được cấp quyền quan sát. Nếu dùng managed Redis, lệnh `MEMORY STATS`/`CONFIG GET` có thể bị hạn chế; chỉ sử dụng số liệu được sản phẩm cho phép.

### 22.1. Lấy baseline

```redis
PING
INFO server
INFO memory
INFO stats
MEMORY STATS
```

Ghi:
- `mem_allocator`, Redis version.
- `used_memory`, `used_memory_rss`, `used_memory_peak`.
- `allocator_allocated`, `allocator_active`, `allocator_resident`.
- `allocator_frag_bytes`, `allocator_rss_bytes`, `rss_overhead_bytes`.
- `active_defrag_running` và `active_defrag_hits` nếu có.

### 22.2. Xem cấu hình nhưng không thay đổi

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
CONFIG GET activedefrag
CONFIG GET active-defrag-*
```

Nếu trả `NOPERM`, ghi nhận hạn chế quyền và dừng bước này. Không yêu cầu quyền admin rộng chỉ để làm lab.

### 22.3. Tạo vài key nhỏ trong namespace lab

```redis
SET lab:memory:008:product:1 keyboard
SET lab:memory:008:product:2 mouse
HSET lab:memory:008:profile:1 name demo age 25 role student
SADD lab:memory:008:tags red green blue
ZADD lab:memory:008:scores 10 user1 20 user2
EXPIRE lab:memory:008:product:1 600
```

Đo theo key:

```redis
MEMORY USAGE lab:memory:008:product:1
MEMORY USAGE lab:memory:008:profile:1
OBJECT ENCODING lab:memory:008:profile:1
MEMORY STATS
```

So sánh bytes từng kiểu dữ liệu và tổng memory toàn server. **Không kỳ vọng năm key tạo fragmentation đủ lớn cho active defrag chạy**; chúng chỉ chứng minh cách đọc metric và hiểu allocator overhead.

### 22.4. Xóa đúng key lab bằng UNLINK

```redis
UNLINK lab:memory:008:product:1
UNLINK lab:memory:008:product:2
UNLINK lab:memory:008:profile:1
UNLINK lab:memory:008:tags
UNLINK lab:memory:008:scores
```

Quan sát:

```redis
INFO memory
INFO stats
```

Đặt câu hỏi:
- `used_memory` có giảm không?
- `used_memory_rss` có giảm ngay không?
- `allocator_frag_bytes` có khác không?
- Có `lazyfree_pending_objects` không?

**Lưu ý:** khác biệt vài KiB/MiB ở Redis process nhỏ có thể bị noise và startup overhead chi phối; không lấy một lần đọc để kết luận defrag.

## 23. Bài thực hành mở rộng — phân tích churn trên máy cô lập

Để thấy fragmentation rõ cần workload đủ lớn, churn lặp và phân bố allocation đa dạng. Tuy nhiên **không cần tự tạo hàng triệu key** hoặc tăng Redis lab gần OOM để học.

Một mô phỏng giới hạn trong **Redis lab hoàn toàn cô lập** có thể dùng một shell Bash:

```bash
# Chỉ trên Redis LAB local, KHÔNG chạy trên production/shared instance.
# Giới hạn 200 keys nhỏ, không ép Redis dùng nhiều RAM.
for i in $(seq 1 200); do
  redis-cli -h 127.0.0.1 -p 6379 SET \
    "lab:memory:008:churn:$i" "payload-$i" >/dev/null
done

redis-cli -h 127.0.0.1 -p 6379 INFO memory

# Xóa một nửa key để tạo churn nhỏ, không bảo đảm thấy fragmentation.
for i in $(seq 1 2 199); do
  redis-cli -h 127.0.0.1 -p 6379 UNLINK \
    "lab:memory:008:churn:$i" >/dev/null
done

redis-cli -h 127.0.0.1 -p 6379 INFO memory

# Dọn nửa còn lại.
for i in $(seq 2 2 200); do
  redis-cli -h 127.0.0.1 -p 6379 UNLINK \
    "lab:memory:008:churn:$i" >/dev/null
done
```

### 23.1. Vì sao lab nhỏ có thể không thay đổi RSS?

- Redis process có startup memory cố định.
- Allocator tái sử dụng blocks nhỏ rất hiệu quả.
- Dữ liệu có thể vừa đủ nằm trong một vài trang.
- `active-defrag-ignore-bytes` thường yêu cầu lượng lãng phí lớn hơn rất nhiều.
- Metric RSS theo OS có độ phân giải/overhead cố định.

Kết quả “không thấy thay đổi đáng kể” là **hợp lệ**. Đừng vô hạn tăng key count hoặc vô tình chạy ở production chỉ để tạo ra một đồ thị đẹp.

### 23.2. Nếu cần benchmark thực sự

Dùng staging với dataset đại diện, giới hạn RAM/cgroup, monitoring, load test có deadline và rollback. Đo churn nhiều giờ, không ép lab vài trăm key phản ánh allocator behavior của một service hàng chục GiB.

## 24. Bật thử active defrag trên staging — runbook có kiểm soát

Đây là **quy trình vận hành tham khảo**, không phải lệnh cần chạy trong bài lab cơ bản.

### 24.1. Kiểm tra trước thay đổi

- Đã xác minh external fragmentation **bằng cả `allocator_frag_bytes` và `allocator_frag_ratio`**.
- Đã xác minh Redis Open Source build hỗ trợ jemalloc defrag.
- Có baseline ít nhất vài chu kỳ workload, gồm peak/off-peak.
- Có SLO p95/p99, CPU, RSS/heap, evictions và memory headroom.
- Có snapshot/backup và HA/failover strategy phù hợp.
- Có phê duyệt thay đổi và rollback.

### 24.2. Thay đổi mẫu — chỉ trên staging được phép

```redis
CONFIG GET activedefrag
CONFIG GET active-defrag-*
CONFIG SET activedefrag yes
```

Nếu không hỗ trợ, Redis có thể trả lỗi về jemalloc; **dừng lại**, không đổi binary/allocator ngay giữa production.

Sau khi bật, theo dõi:

```redis
INFO memory
INFO stats
```

Các tham số `active-defrag-cycle-min`/`max` có thể tinh chỉnh **chỉ sau khi đo**, và thay đổi runtime có thể không tồn tại sau restart nếu cấu hình deployment chưa cập nhật.

### 24.3. Điều kiện rollback

Tắt lại trên staging/production theo change control nếu:
- p99 Redis/API tăng vượt ngân sách.
- CPU saturation hoặc timeout tăng.
- Fragmentation bytes không giảm đáng kể sau workload đủ dài.
- COW/RDB/AOF overhead tăng không chấp nhận.
- Replica lag, client errors hoặc Cluster health xấu đi.

Ví dụ rollback:

```redis
CONFIG SET activedefrag no
```

Chỉ có ý nghĩa nếu trước đó thay đổi trên instance được phép và có log cấu hình ban đầu. Nếu thay đổi có cả tham số cycle/threshold, rollback cần khôi phục **toàn bộ giá trị trước đó** từ change record.

## 25. Thu thập time series và đánh giá bằng số liệu

Một thí nghiệm có thể có ba giai đoạn:

| Giai đoạn | Cấu hình | Bằng chứng cần thu |
| --- | --- | --- |
| A — baseline | `activedefrag no` | Phân bố `allocator_frag_bytes`, RSS và p99 theo churn |
| B — controlled rollout | `activedefrag yes`, effort mặc định | Tốc độ giảm fragmentation, CPU, p99, RDB COW |
| C — tuning/rollback | Điều chỉnh một tham số hoặc tắt | So sánh dưới workload tương đương |

### 25.1. Các KPI tránh tối ưu sai

1. **Allocator frag bytes/ratio**: external frag có cải thiện thực?
2. **Allocator resident / RSS**: RAM OS có được trả lại hay chỉ tái sử dụng?
3. **Latency p95/p99/p999**: chất lượng phục vụ request có bị ảnh hưởng?
4. **CPU system/user** và event loop latency.
5. **Evictions/OOM/failed writes**: có giảm rủi ro capacity thật?
6. **Replica lag**, `latest_fork_usec` và COW khi BGSAVE.
7. **Cache hit rate** và request throughput: không làm hệ thống chậm chỉ để đạt RSS đẹp.

### 25.2. Đừng so các giai đoạn có tải khác nhau

Nếu giai đoạn A là giờ cao điểm, B là đêm ít traffic, RSS/latency giảm có thể do workload chứ không do active defrag. Dùng canary/paired comparison khi có thể, chạy đủ thời lượng và ghi nhận key count, average object size, write churn.

### 25.3. Cảnh báo không dùng một ratio đơn lẻ

Ví dụ cảnh báo phối hợp (minh họa):
- `allocator_frag_bytes > 512 MiB` **và** `allocator_frag_ratio > 1.25` trong 20 phút.
- Redis/container memory headroom giảm mạnh.
- API p99/cpu đang vượt SLO.

Các ngưỡng **512 MiB, 1.25, 20 phút chỉ là giả định thiết kế**, không phải quy định Redis. Phải căn cứ dữ liệu thực, kích thước instance, page size, churn và error budgets.

## 26. Sơ đồ chẩn đoán: chọn đúng biện pháp

```mermaid
flowchart TD
    A["OS RSS cao hoặc OOM risk"] --> B["Đọc INFO memory + MEMORY STATS"]
    B --> C{"used_memory tăng cùng key/data?"}
    C -->|Có| D["Kiểm tra key design, buffers, TTL, maxmemory/policy"]
    C -->|Không| E{"allocator_frag_bytes lớn?"}
    E -->|Có| F["Xác minh jemalloc defrag support"]
    F --> G["Thử activedefrag trên staging; đo CPU/p99/RSS"]
    E -->|Không| H{"allocator_rss_bytes lớn?"}
    H -->|Có| I["Xem allocator purge/peak; MEMORY PURGE có kiểm soát"]
    H -->|Không| J["Xem rss_overhead, host/cgroup, fork/COW, swap"]
    D --> K["Theo dõi sau thay đổi và kiểm tra RPO/SLO"]
    G --> K
    I --> K
    J --> K
```

### 26.1. Bước 0: xác minh process/node

Trong Redis Cluster, một node source sau resharding có RSS cao nhưng các node đích đã nhận key. Đọc `INFO memory` trên **node có vấn đề**, không trên proxy hoặc một seed ngẫu nhiên.

### 26.2. Nếu used_memory và RSS đều tăng

Rất có thể có tăng dữ liệu/buffers thật hoặc memory leak; cần:
- Key count và `MEMORY USAGE` theo mẫu key.
- Client buffers, replicas, AOF/replication backlog.
- Module allocations hoặc dataset.
- TTL/eviction policy, app rate và data retention.

**Active defrag không xóa dữ liệu hợp lệ**; nếu data demand thật tăng, nó không thay capacity planning.

### 26.3. Nếu allocator active ≫ allocated

External frag là ứng viên chính, đủ điều kiện để thảo luận active defrag.

### 26.4. Nếu allocator resident ≫ active

Bộ nhớ rảnh còn ở allocator có thể trả/reuse; xem purge/background jemalloc behavior và peak. Bật defrag không nhất thiết tăng tốc trả trang.

### 26.5. Nếu RSS ≫ allocator resident

Đừng kết luận jemalloc frag. Xem process overhead, OS maps, stack/libraries, các vùng không thông qua Redis allocator, child/COW hoặc bug/module và container accounting.

## 27. Các tình huống sự cố thực tế

### 27.1. Sau chiến dịch sale, RSS không giảm

- Trong sale: Redis allocated 12 GiB.
- Sau sale: Redis allocated giảm còn 5 GiB.
- RSS vẫn khoảng 10 GiB.
- `allocator_frag_ratio` chỉ 1.05, `allocator_rss_ratio` 1.7.

Nhận định: phân mảnh active **không lớn**; retained allocator pages sau peak đáng xem hơn. Không restart production ngay. Cần đo khả năng tái sử dụng memory, cân nhắc purge có kiểm soát hoặc thay đổi chu kỳ capacity.

### 27.2. RSS cao với allocator_frag_ratio 1.45

- `allocator_allocated` 8 GiB.
- `allocator_active` 11.6 GiB.
- `allocator_resident` 12 GiB.
- Read/write chậm vào giờ peak.

Nhận định: external frag đáng kể; active defrag có thể là phương án thử. Nhưng vì p99 đang cao, cần **thử canary/staging với effort thấp** trước khi bật lớn trên tất cả shard.

### 27.3. OOMKill ngay khi BGSAVE

- `used_memory=7 GiB`, `used_memory_rss=8.5 GiB`.
- Container limit 9 GiB.
- BGSAVE fork tạo COW và memory spike.
- Pod bị OOMKilled.

Nhận định: không đủ headroom cho persistence/fragmentation/churn. Chỉ bật defrag sau sự cố chưa chắc chữa nguyên nhân; cần đo peak COW, memory limit, workload và cấu hình persistence.

### 27.4. MEMORY PURGE OK nhưng RSS vẫn cao

Nếu `allocator_frag_bytes` cao và `allocator_rss_bytes` thấp, các trang đang **active** và chứa object còn sống; PURGE không thể chuyển object để giải phóng trang. Active defrag mới là khả năng phù hợp hơn nếu build hỗ trợ.

### 27.5. Redis có ratio 2.8 nhưng chỉ sử dụng 5 MiB

RSS 14 MiB với startup overhead 9 MiB có thể hoàn toàn bình thường. Không nâng cảnh báo P1 trên một Redis test process nhỏ chỉ vì ratio lớn; cần ngưỡng bytes và impact thực.

## 28. Những nhầm lẫn thường gặp

| Nhầm lẫn | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| `mem_fragmentation_ratio > 1.5` nghĩa chắc chắn fragmentation | False positive khi peak/overhead | Xem allocator_frag + RSS layers |
| RSS lớn hơn used_memory là leak | Restart/xóa dữ liệu vô ích | Allocator giữ pages để reuse |
| `allocator_frag_ratio` là cùng metric với `allocator_rss_ratio` | Tuning sai mục tiêu | Active pages vs resident pages |
| `maxmemory` là hard cap của RSS | Container OOMKilled | Cần headroom |
| Tăng maxmemory chữa fragmentation | Tăng RAM risk | Giảm frag/retained pages hoặc scale |
| `MEMORY PURGE` dồn mọi object sống | Không giải quyết external frag | PURGE chỉ pages reclaimable |
| `MEMORY PURGE OK` nghĩa RAM chắc giảm | Sai reporting | Có thể NOOP/không có page |
| `activedefrag yes` là background miễn phí | p99 xấu đi | Có CPU effort và latency tradeoff |
| Bật defrag dù bytes lãng phí rất nhỏ | Overhead > lợi ích | Ngưỡng bytes + ratio |
| `active_defrag_running=0` nghĩa feature hỏng | Alert sai | Có thể chưa đạt ngưỡng |
| Xóa key thì RSS giảm ngay | Kết luận Redis lỗi | Xem lazyfree + allocator reuse |
| Dùng `UNLINK` xong đọc RSS ngay | Đo chưa ổn định | Đợi pending free và lấy time series |
| Chạy `MEMORY USAGE ... SAMPLES 0` trên Hash cực lớn | Chậm main thread | Sampling có kiểm soát |
| Bật defrag trên build libc malloc | Command lỗi | Xác minh jemalloc support |
| So RSS parent+child sau fork như hai bản RAM độc lập | Overestimate RAM | Kiểm tra cgroup/PSS/COW |
| Tất cả node Cluster có frag giống nhau | Bỏ sót hot shard | Đo từng node |
| Dùng một giá trị p99 trước/sau khi tải khác nhau | Kết luận sai hiệu năng | Benchmark workload tương đương |
| Redis Cloud luôn cho CONFIG SET | Lỗi quyền/unsupported | Dùng provider control plane |
| FLUSHALL để “giảm fragmentation” | Mất dữ liệu | Không xóa dữ liệu thật để xử lý |
| Tăng số replica là chữa frag primary | Vẫn mất RAM | Replica tạo memory riêng |
| THP/swap chỉ là vấn đề allocator | Bỏ sót OS root cause | Kiểm tra kernel/host metrics |

## 29. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `used_memory` giảm sau `DEL` nhưng `used_memory_rss` vẫn có thể cao?

**Câu 2.** Internal fragmentation khác external fragmentation như thế nào?

**Câu 3.** `allocator_allocated`, `allocator_active` và `allocator_resident` lần lượt đo gì?

**Câu 4.** Nếu `allocator_frag_ratio=1.30` nhưng `allocator_rss_ratio=1.02`, vấn đề chính có thể là gì?

**Câu 5.** Nếu `allocator_frag_ratio=1.03` nhưng `allocator_rss_ratio=1.50`, bật active defrag có phải lựa chọn đầu tiên tốt nhất không?

**Câu 6.** `mem_fragmentation_ratio=2.0` trên Redis chỉ dùng 10 MiB có đáng báo động ngay không?

**Câu 7.** `MEMORY USAGE key` có đo đúng RAM physical RSS riêng của key không?

**Câu 8.** `SAMPLES 0` có thể gây điều gì với Hash rất lớn?

**Câu 9.** `MEMORY PURGE` làm gì? Nó có chuyển các objects còn sống sang trang khác không?

**Câu 10.** Vì sao `MEMORY PURGE` trả OK nhưng RSS không đổi?

**Câu 11.** Active defragmentation cần allocator/build như thế nào?

**Câu 12.** `active-defrag-ignore-bytes` và `active-defrag-threshold-lower` giải quyết hai điều kiện nào?

**Câu 13.** `active-defrag-cycle-max` có nghĩa Redis luôn dùng chính xác N% tổng CPU container không?

**Câu 14.** Vì sao `active_defrag_running=0` dù `activedefrag=yes` vẫn có thể bình thường?

**Câu 15.** Eviction và active defrag khác nhau ở mục tiêu và dữ liệu bị ảnh hưởng như thế nào?

**Câu 16.** Redis `maxmemory=7.8GiB` trong container giới hạn 8GiB có an toàn không? Vì sao?

**Câu 17.** Vì sao RDB/AOF fork có thể làm cgroup memory tăng dù `used_memory` không đổi nhiều?

**Câu 18.** `UNLINK` có làm tất cả memory được trả OS đồng bộ ngay lúc lệnh trả không?

**Câu 19.** Khi Cluster resharding, tại sao source shard RSS có thể không giảm ngay sau khi key rời đi?

**Câu 20.** Tại sao không dùng `FLUSHALL`/restart production như cách xử lý fragmentation mặc định?

**Câu 21.** Vì sao Redis Cloud/Software có thể không hỗ trợ một số lệnh `MEMORY`/`CONFIG SET`?

**Câu 22.** Khi chọn bật active defrag, tối thiểu cần theo dõi ba metric/chỉ số nào ngoài frag ratio?

**Câu 23.** Nếu RSS cao nhưng `rss_overhead_bytes` lớn còn `allocator_frag_bytes` thấp, điều tra ở đâu?

**Câu 24.** Tại sao tăng số lượng key trong lab lên hàng triệu chỉ để thấy fragmentation là không cần thiết?

### Gợi ý đáp án

1. Redis trả allocations cho allocator, allocator có thể giữ trang để reuse hoặc không thể trả vì còn objects sống.
2. Internal là lãng phí trong block cấp phát; external là khoảng trống giữa allocations trong trang active.
3. Bytes cấp phát; active pages; pages allocator còn resident.
4. External fragmentation trong active pages là ứng viên chính.
5. Không nhất thiết; retained pages cao, xem purge/allocator lifecycle.
6. Không; kiểm tra bytes tuyệt đối, startup overhead và impact.
7. Không; đo Redis allocation ước tính cho key/value và overhead, không phải RSS riêng.
8. Duyệt nhiều phần tử, tăng độ trễ.
9. Thử trả trang allocator rảnh về OS; không compact objects sống.
10. Không có trang reclaimable, no-op hoặc RSS khác allocator.
11. Redis build có jemalloc phù hợp với active defrag.
12. Ngưỡng bytes lãng phí tối thiểu và ngưỡng tỷ lệ external frag.
13. Không; đây là effort của defrag, không hard cap toàn CPU.
14. Chưa vượt ngưỡng hoặc không có công việc hữu ích.
15. Eviction loại key/dữ liệu; defrag di chuyển allocations sống mà không đổi dữ liệu logic.
16. Thường thiếu headroom cho RSS, allocator overhead, buffers và COW.
17. Copy-on-write, child process và allocations phụ.
18. Không; lazyfree bất đồng bộ rồi allocator/OS reclaim riêng.
19. Allocator giữ trang và reuse, migration buffers và overhead có thể còn.
20. Phá dữ liệu/downtime, không bảo đảm sửa gốc và không phù hợp RPO.
21. Managed product có ACL/control plane/implementation và compatibility khác.
22. `allocator_frag_bytes`, process RSS, CPU, p99, COW, latency/errors.
23. Process/OS overhead, thread stacks/libraries, COW/host/container và module.
24. Rủi ro memory/CPU/production; lab nhỏ đủ học cách đọc metric, benchmark lớn cần staging.

## 30. Checklist trước khi tối ưu production

| Hạng mục | Điều kiện cần có | Bằng chứng |
| --- | --- | --- |
| Đúng node | Node Redis/Cluster shard có RSS cao được xác định | Node ID và `INFO memory` |
| Allocator | Xác nhận jemalloc và build hỗ trợ defrag | `mem_allocator`, bản build |
| Baseline | Có dữ liệu nhiều chu kỳ peak/off-peak | Time series metrics |
| Phân loại nguyên nhân | Tách frag, retained pages, RSS overhead | `MEMORY STATS` |
| Quy mô | Đã xem ratio **và** bytes | `allocator_frag_bytes` |
| Headroom | RSS/cgroup còn dư cho buffers và COW | Host/container metrics |
| Policy | `maxmemory`/eviction không bị nhầm với RSS cap | Config review |
| Persistence | BGSAVE/BGREWRITEAOF/COW đã được tính | `INFO persistence` |
| Performance | p95/p99/CPU baseline và rollback threshold | Load test |
| Feature support | `activedefrag`/jemalloc tương thích Redis version | Staging config test |
| Tuning | Chỉ thay đổi một tham số mỗi lần | Change record |
| Observability | Có `active_defrag_running`, hits, frag bytes | Dashboard |
| Memory purge | Nếu cần, chỉ làm có kiểm soát, không request path | Change approval |
| Cluster | Đã đo từng primary/replica, kể cả hot shard | Per-node reports |
| Data security | ACL giới hạn lệnh admin, không log key nhạy cảm | Security review |
| Container | cgroup OOMKill và peak RSS được giám sát | Kubernetes metrics |
| Recovery | Không dựa vào restart để “chữa tạm” và bỏ qua RPO | Backup/restore drill |
| Rollback | Có thể tắt defrag/quay lại config cũ | Tested plan |
| Nghiệm thu | RSS hoặc allocator frag giảm mà SLO vẫn đạt | Before/after report |

## Tài liệu tham khảo

- [Redis INFO — các trường used_memory, RSS, allocator fragmentation, active defrag](https://redis.io/docs/latest/commands/info/)
- [Redis MEMORY STATS — chi tiết allocator và cấu trúc dataset](https://redis.io/docs/latest/commands/memory-stats/)
- [Redis MEMORY USAGE — ước tính bytes cho một key và SAMPLES](https://redis.io/docs/latest/commands/memory-usage/)
- [Redis MEMORY DOCTOR — chẩn đoán heuristic](https://redis.io/docs/latest/commands/memory-doctor/)
- [Redis MEMORY MALLOC-STATS — thông tin allocator](https://redis.io/docs/latest/commands/memory-malloc-stats/)
- [Redis MEMORY PURGE — nhờ jemalloc trả trang rảnh](https://redis.io/docs/latest/commands/memory-purge/)
- [Redis memory optimization — allocation, fragmentation và peak RSS](https://redis.io/docs/latest/management/optimization/memory-optimization/)
- [Redis key eviction — maxmemory, eviction policies và memory budget](https://redis.io/docs/latest/develop/reference/eviction/)
- [Redis CONFIG GET — đọc cấu hình đang chạy](https://redis.io/docs/latest/commands/config-get/)
- [Redis CONFIG SET — thay đổi runtime có kiểm soát](https://redis.io/docs/latest/commands/config-set/)
- [Redis latency diagnosis — fork, THP, swap và CPU latency](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)
- [Redis persistence — RDB/AOF, fork và copy-on-write](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis UNLINK — bất đồng bộ giải phóng key](https://redis.io/docs/latest/commands/unlink/)
- [Redis OBJECT ENCODING — representation của key](https://redis.io/docs/latest/commands/object-encoding/)
- [Redis Cluster specification — sharding và replication](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis Jedis — client Java và quản lý connection](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis configuration reference — active defragmentation và jemalloc](https://github.com/redis/redis/blob/unstable/redis.conf)

**Ghi nhớ:** `used_memory`, `allocator_active`, `allocator_resident` và `used_memory_rss` mô tả **những tầng RAM khác nhau**. `mem_fragmentation_ratio` cao chưa đủ để kết luận external fragmentation; phải xem `allocator_frag_ratio`/`allocator_frag_bytes`, `allocator_rss_bytes`, RSS overhead, peak memory và container/host metrics. **Active defragmentation** tận dụng jemalloc để di chuyển allocations sống và giảm external fragmentation, nhưng tiêu CPU và có thể ảnh hưởng độ trễ. `MEMORY PURGE` chỉ đề nghị trả trang allocator rảnh, còn **eviction/xóa key** thay đổi dữ liệu nhưng không buộc OS thu hồi RAM ngay. Giải pháp tốt phải **chẩn đoán đúng tầng, đánh giá bằng bytes và ratio, tính memory headroom/COW, đo p99, thử staging có rollback và quản lý theo từng Redis node**.

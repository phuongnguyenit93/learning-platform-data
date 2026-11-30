# Giới hạn tài nguyên, cạn bộ nhớ, cạn dung lượng và các dạng thất bại

Một nền tảng học trực tuyến vẫn chạy tốt khi có 100 học viên, nhưng đột nhiên chậm hoặc ngừng phục vụ khi 10.000 học viên cùng nộp bài. Trong log có thể xuất hiện `MemoryError`, `OSError: [Errno 28] No space left on device`, `Too many open files` hoặc `Connection refused`. Một container bị kết thúc vì vượt giới hạn RAM dù máy chủ còn bộ nhớ trống; một tiến trình không tạo thêm luồng dù CPU chưa đầy; một lần ghi báo thành công nhưng sau mất điện dữ liệu lại thiếu.

Những hiện tượng này cùng dẫn tới bài học quan trọng: **tài nguyên của hệ thống là hữu hạn, có nhiều phạm vi giới hạn, và một thao tác có thể thất bại ở bất kỳ ranh giới nào**. Thiết kế đúng không chỉ là “tối ưu để dùng ít tài nguyên”, mà còn là **xác định giới hạn, đo mức sử dụng, bảo toàn dữ liệu khi lỗi và phục hồi có kiểm soát**.

Bài thuộc chương **Hệ điều hành** của module **COMPUTER_SCIENCE_FUNDAMENTALS**. Theo định hướng của module, người học phát triển nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp, đồng thời kết nối với việc chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế. Ta dùng **Python 3.10+**, thuật ngữ hệ điều hành và ví dụ lệnh **Linux** để giải thích; đặc tính khác biệt của Windows/macOS, container và môi trường phân tán được nêu riêng.

**Phạm vi:** bài cung cấp kiến thức nền, mã minh họa và quy trình chẩn đoán. Những giá trị cấu hình, con số và kịch bản sự cố được ghi là **ví dụ giả định**, không phải kết quả đo trên máy người học. Không chạy thí nghiệm cố tình làm đầy RAM/ổ đĩa hoặc tạo vô hạn tiến trình trên máy đang dùng chung.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tài nguyên**, **mức đang dùng**, **giới hạn**, **quota**, **khả năng cấp mới**, **áp lực tài nguyên** và **sự cố cạn kiệt**.
2. Xác định phạm vi giới hạn: **một lời gọi, process/thread, người dùng, cgroup/container, filesystem, host, dịch vụ hoặc hệ thống phân tán**.
3. Giải thích khác biệt giữa **thiếu bộ nhớ cấp phát**, **OOM kill**, **RSS tăng**, **swap/thrashing**, **địa chỉ ảo hết chỗ** và **vượt memory limit của container**.
4. Phân biệt **hết byte trên filesystem**, **hết inode**, **quota**, **filesystem chỉ đọc**, **file quá lớn**, **hết FD** và **lỗi thiết bị I/O**.
5. Nhận diện lỗi do **số tiến trình/luồng**, **CPU quota**, **connection pool**, **cổng mạng**, **socket buffers**, **I/O bandwidth** hoặc **queue quá tải**.
6. Hiểu các trường hợp **thao tác thất bại một phần**, **lỗi được báo trễ**, **timeout không chứng minh thao tác chưa hoàn thành**, và **retry tạo trùng**.
7. Thiết kế xử lý theo nguyên tắc **bounded resource**, **backpressure**, **deadline**, **idempotency**, **cleanup** và **tính nguyên tử trong phạm vi được bảo đảm**.
8. Sử dụng đúng mục đích các số liệu như `RSS`, `MemAvailable`, `memory.current`, `memory.events`, `df`, `df -i`, `ulimit`, số FD, số task và latency.
9. Viết mã Python đọc/ghi theo luồng, giới hạn mức đồng thời và xử lý lỗi tài nguyên mà không làm mất dữ liệu âm thầm.
10. Lập **runbook** chẩn đoán và bài kiểm tra các tình huống lỗi an toàn, phân biệt giải pháp tạm thời với khắc phục nguyên nhân gốc.

## 2. Tài nguyên là gì và giới hạn được áp đặt ở đâu?

**Tài nguyên** là thứ chương trình cần để làm công việc: thời gian CPU, trang RAM, vùng địa chỉ ảo, dung lượng lưu trữ, inode, file descriptor, socket, kết nối DB, băng thông, thread, process, bộ đệm hoặc thời gian chờ. Chúng thường có một **năng lực hoặc ngưỡng hữu hạn**, nhưng không phải ngưỡng nào cũng là số byte RAM.

### 2.1. Bốn khái niệm dễ nhầm

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Capacity** | Hệ thống có thể cung cấp tối đa bao nhiêu trong điều kiện nhất định? | Dung lượng ổ, số lõi CPU, khả năng xử lý của DB |
| **Usage** | Đang sử dụng hoặc bị tính phí bao nhiêu? | RSS của process, cgroup `memory.current` |
| **Limit/quota** | Chính sách cho phép tối đa bao nhiêu? | Memory limit 512 MiB, FD soft limit |
| **Pressure/contention** | Việc thiếu tài nguyên có khiến hệ thống phải chờ/thu hồi/cạnh tranh không? | CPU throttling, memory PSI, I/O wait |

**Usage dưới limit** không bảo đảm thao tác cấp mới thành công: yêu cầu có thể quá lớn, tài nguyên bị phân mảnh, có quota khác, hoặc hệ thống thay đổi trước khi thao tác diễn ra. Ngược lại, **usage cao** không tự nói hệ thống bị lỗi nếu đó là cache có thể thu hồi hoặc workload đúng thiết kế.

### 2.2. Các phạm vi giới hạn

```mermaid
flowchart TB
    HOST["Host: CPU, RAM, thiết bị, filesystem"] --> USER["Người dùng / nhóm / policy"]
    HOST --> CG["Cgroup / container / VM budget"]
    USER --> PROC["Process / service"]
    CG --> PROC
    PROC --> TH["Threads, handles, mappings"]
    PROC --> TASK["Request, job, queue, buffer"]
    HOST --> DB["DB / network / tài nguyên từ xa"]
    TASK --> DB
```

Ví dụ một request nộp bài có thể đồng thời chịu:

- Memory limit của container.
- Giới hạn số file descriptor của tiến trình.
- Pool DB tối đa 20 kết nối.
- Số request đồng thời tối đa 100.
- Dung lượng phân vùng chứa file tạm.
- Rate limit từ dịch vụ thông báo bên ngoài.

Khi request thất bại, phải xác định **giới hạn thực sự bị chạm**, không chỉ nhìn tài nguyên host.

### 2.3. Giới hạn cứng và điều tiết

| Loại | Hành vi thường gặp | Ví dụ |
| --- | --- | --- |
| **Hard limit** | Cấp thêm bị từ chối, thao tác lỗi hoặc workload bị kết thúc | FD limit, cgroup `memory.max` |
| **Soft/administrative limit** | Có thể nâng trong phạm vi policy hoặc cần quyền phù hợp | POSIX `RLIMIT_NOFILE` soft/hard |
| **Throttling** | Tốc độ xử lý bị hãm, chưa nhất thiết trả lỗi | CPU quota, I/O rate limit |
| **Backpressure** | Producer phải chờ/từ chối khi consumer không theo kịp | Queue hữu hạn |
| **Best-effort capacity** | Không có cam kết tài nguyên cố định, phụ thuộc tải | Shared CPU của host |

Không được suy rằng mỗi giới hạn chỉ có một loại biểu hiện. Ví dụ vượt ngưỡng `memory.high` trên cgroup v2 có thể làm tăng reclaim/throttling, còn tình huống chạm `memory.max` có thể tiến tới OOM nếu không thu hồi đủ.

## 3. Phân loại các dạng thất bại

Một **lỗi tài nguyên** không nhất thiết đồng nghĩa “chương trình crash”. Nó có thể là:

1. **Thất bại khi yêu cầu cấp thêm:** tạo socket hoặc malloc không được chấp nhận.
2. **Chậm hoặc treo vì áp lực:** queue dài, swap liên tục, CPU bị throttle.
3. **Thất bại trong lúc I/O:** ghi một phần rồi `ENOSPC`, kết nối bị reset.
4. **Thất bại được báo trễ:** buffered write thành công nhưng lỗi xuất hiện khi flush/fsync/close.
5. **Bị kết thúc từ ngoài:** kernel/cgroup OOM kill, service supervisor dừng vì deadline.
6. **Dữ liệu sai hoặc thiếu dù chương trình vẫn chạy:** retry tạo tác dụng trùng, bỏ event mà không thông báo.
7. **Suy giảm lan truyền:** một dependency nghẽn làm cạn thread, FD và queue của cả hệ thống.

### 3.1. Phản ứng phù hợp phụ thuộc loại lỗi

| Loại | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Có thể thử lại sau, với điều kiện | Hạn mức dịch vụ tạm thời; kết nối mất | Backoff, deadline, kiểm tra idempotency |
| Sai cấu hình/quyền | `EACCES`, không có quyền ghi | Sửa cấu hình/quyền; không retry vô hạn |
| Hết nguồn lực bền vững | Hết quota disk, backlog không ngừng tăng | Dọn/giảm tải/cấp dung lượng hợp lệ |
| Nội dung không hợp lệ | File sai định dạng, input quá lớn | Từ chối đầu vào đúng hợp đồng |
| Trạng thái không rõ | Timeout sau khi gửi giao dịch | Xác minh trạng thái hoặc retry bằng idempotency key |
| Bị kill đột ngột | Container OOM kill | Phục hồi từ state bền vững, phân tích peak và giới hạn |

**Đừng bắt mọi ngoại lệ rồi tiếp tục như thể đã thành công.** Một hệ thống còn chạy nhưng âm thầm làm mất bài nộp thường nguy hiểm hơn một lỗi được công bố rõ.

## 4. Nguyên tắc: một request có thể tiêu thụ nhiều tài nguyên

Giả sử API nhận một file 50 MiB và xử lý:

```text
Đọc toàn bộ request body vào RAM
    -> giải mã / parse dữ liệu
    -> tạo object trung gian
    -> tạo bản sao trong hàng đợi
    -> ghi file tạm
    -> gọi DB
    -> gửi thông báo
```

Nếu có N request đang xử lý, chỉ tính **một buffer B byte cho mỗi request**, ngân sách đã gần:

\[
M_{\text{payload}} \approx N \times B.
\]

Ví dụ **giả định** N = 100, B = 50 MiB:

\[
M_{\text{payload}} \approx 5{,}000\ \text{MiB}.
\]

Đây mới là buffer tối thiểu trong mô hình. Có thể còn bản sao khi parse, object, thread stack, TLS buffers, kernel socket buffers và page cache. **Số request đồng thời** có thể tác động tới RAM mạnh ngang với kích thước một request.

### 4.1. Lỗi lan truyền theo chuỗi

```mermaid
flowchart LR
    DB["DB bị chậm"] --> W["Worker chờ"]
    W --> Q["Queue tích backlog"]
    Q --> M["RAM tăng"]
    M --> O["OOM / restart"]
    O --> RET["Client retry"]
    RET --> Q
```

Điều bắt đầu là **DB chậm** có thể kết thúc thành **memory OOM**. Nếu chỉ tăng memory limit mà không sửa backpressure hoặc nguyên nhân DB chậm, sự cố có thể tái diễn ở quy mô lớn hơn.

## 5. Bộ nhớ: phải phân biệt cấp phát, địa chỉ ảo và RAM resident

Chương trình thường thấy **không gian địa chỉ ảo**, trong khi hệ điều hành cấp phát và quản lý các trang vật lý; runtime còn có allocator riêng. Vì vậy “hết bộ nhớ” có thể biểu hiện ở nhiều tầng.

### 5.1. Những đại lượng liên quan

| Thuật ngữ | Ý nghĩa | Không được suy ra |
| --- | --- | --- |
| **VMS/VSZ** | Dung lượng không gian địa chỉ ảo của process theo API đo | Không phải số byte RAM đã dùng |
| **RSS** | Các trang của process đang resident trong RAM, có thể gồm shared pages | Không phải chỉ bộ nhớ riêng của process |
| **USS** | Phần resident riêng của process theo phép đo | Không tự là toàn bộ cgroup usage |
| **PSS** | Chi phí trang shared chia tỷ lệ giữa process | Không phải số object heap Python |
| **Heap used** | Bộ nhớ các đối tượng runtime đang dùng theo cách profiler đo | Không bao trùm mọi native allocations |
| **Commit/committed** | Tài nguyên bộ nhớ ảo đã được cam kết theo policy OS | Không nhất thiết đang resident |
| **Swap used** | Những trang được quản lý qua cơ chế hoán đổi theo phép đo | Không đồng nghĩa RSS |
| **Peak memory** | Đỉnh đã được ghi nhận của metric cụ thể | Không phải current |

Hai tiến trình cùng ánh xạ thư viện 100 MiB có thể cùng ghi nhận trang đó trong RSS. Vì thế **cộng thẳng RSS của nhiều worker có thể đếm đôi shared pages**, và không thể dùng tổng RSS như đại lượng chính xác của RAM riêng.

### 5.2. Cấp phát không đồng nghĩa lập tức resident

Một runtime có thể reserve vùng địa chỉ nhưng chưa đụng tới mọi trang. Chỉ khi chương trình truy cập, page fault và cơ chế phân trang có thể khiến trang resident. Ngược lại, OS có thể đưa một số trang ra khỏi RAM hoặc thu hồi cache.

Một mapping 2 GiB với RSS 80 MiB **không nhất thiết là lỗi**; phải xét kiểu mapping, mức truy cập và chính sách commit.

### 5.3. Bộ nhớ của ứng dụng không chỉ là heap

```text
Process memory
├── Đối tượng do runtime quản lý
├── Native malloc/direct buffers
├── Stack cho các thread
├── Mã và thư viện được ánh xạ
├── Memory-mapped files
└── Allocator pool/cache và metadata

Cgroup / host còn có thể tính
├── Các process khác
├── File cache được charge
└── Một phần kernel memory theo accounting
```

Ví dụ `tracemalloc` của Python có thể phẳng khi RSS tăng do native library hoặc mmap; không kết luận “profiler sai” hay “chắc chắn rò rỉ” chỉ từ một cặp biểu đồ.

## 6. Hết bộ nhớ trong chương trình: allocation failure

Khi xin một vùng bộ nhớ mới, bộ cấp phát của ngôn ngữ hoặc hệ điều hành có thể không đáp ứng yêu cầu theo **giới hạn, policy và trạng thái tại thời điểm đó**.

Trong Python, nhiều yêu cầu cấp phát thất bại có thể phát sinh `MemoryError`. Trong C, `malloc` thường trả con trỏ null khi không thể cấp phát theo hợp đồng; trong C++ `new` có thể ném `std::bad_alloc`. Tuy vậy, những lỗi này **không bảo đảm luôn được thông báo trước mọi dạng thiếu RAM**.

### 6.1. Vì sao không nên nghĩ “chỉ cần catch MemoryError”?

1. Có thể **kernel kết thúc process** bằng OOM killer, không ném ngoại lệ Python cho code bắt.
2. Khi gần cạn bộ nhớ, ngay cả **tạo log, exception object hoặc buffer để phục hồi** cũng có thể thất bại.
3. Tác vụ có thể đã **thay đổi một phần trạng thái** trước khi allocation mới lỗi.
4. Native extension hoặc runtime khác có thể có cơ chế lỗi không giống `MemoryError`.
5. Trên một số hệ, allocation có thể được chấp nhận trước, nhưng trang thật không cấp được khi truy cập sau đó.

**Thiết kế phòng tránh bằng giới hạn đầu vào và concurrency thường quan trọng hơn việc bắt ngoại lệ ở phút cuối.**

### 6.2. Một ví dụ cấp phát có kiểm soát

```python
def make_buffer(size: int, *, max_size: int = 8 * 1024 * 1024) -> bytearray:
    if not 0 <= size <= max_size:
        raise ValueError("Kích thước ngoài giới hạn cho phép")
    return bytearray(size)


buffer = make_buffer(1024)
assert len(buffer) == 1024

try:
    make_buffer(20 * 1024 * 1024)
except ValueError:
    pass
else:
    raise AssertionError("Phải từ chối dữ liệu vượt giới hạn")
```

Đoạn mã đặt **giới hạn nghiệp vụ trước khi cấp phát**; nó không hứa `bytearray` luôn thành công trong mọi hoàn cảnh khi `size` hợp lệ. Một hệ thống thật còn phải xét tổng bộ nhớ **của tất cả request đồng thời**.

### 6.3. Đừng cố bắt chước OOM bằng cách cấp phát vô hạn

Không chạy vòng:

```python
# KHÔNG CHẠY:
# while True:
#     chunks.append(bytearray(100_000_000))
```

Thao tác như vậy có thể khiến máy treo, container bị kill hoặc ảnh hưởng người khác. Để kiểm tra đường lỗi, hãy **mô phỏng allocator trả lỗi** hoặc dùng **môi trường thử nghiệm cách ly** với giới hạn được cấp phép.

## 7. Linux overcommit, page fault và OOM killer

Linux có thể chấp nhận một số yêu cầu quản lý vùng nhớ ảo dựa trên **chính sách overcommit**: việc một chương trình yêu cầu địa chỉ ảo hoặc commit không nhất thiết gây cấp phát đầy đủ trang vật lý ngay lập tức.

### 7.1. Một chuỗi tình huống có thể xảy ra

```text
Ứng dụng xin vùng nhớ ảo
        |
        v
Kernel/runtime có thể cho phép mapping
        |
        v
Ứng dụng ghi vào các trang lần đầu
        |
        v
OS cần trang vật lý / thu hồi / swap
        |
        +-- Có tài nguyên -> tiếp tục
        |
        +-- Không thể đáp ứng -> lỗi cấp phát / OOM xử lý
```

Không phải mọi lỗi đều đến qua cùng một đường. Việc một `mmap` thành công không thể dùng để chứng minh **mọi byte sẽ luôn được cấp khi chạm tới** trong mọi cấu hình.

### 7.2. OOM killer làm gì?

Khi hệ thống hoặc một miền giới hạn không thể phục hồi đủ tài nguyên, kernel có thể chọn kết thúc một hoặc nhiều process theo **chính sách OOM**. Trên Linux, việc chọn nạn nhân có thể liên quan tới phạm vi OOM, điểm đánh giá, chính sách kernel và cấu hình như `oom_score_adj`. Không nên coi một điểm số đơn lẻ là dự đoán chắc chắn process nào sẽ bị kill.

**OOM kill không giống `MemoryError`:** process bị kết thúc có thể không ghi log ứng dụng, không gọi `finally` và không chạy shutdown hook bình thường.

### 7.3. Host OOM khác container OOM

Một container có giới hạn 512 MiB có thể bị xử lý OOM khi vượt giới hạn đó dù host còn vài GiB RAM. Ngược lại, host có thể bị pressure do tổng tải hoặc chương trình ngoài container.

Khi xem log, cần xác định **OOM thuộc cgroup nào, process nào bị kill, khi nào và workload lúc đó là gì**.

### 7.4. Khi nào allocation trả lỗi sớm?

Trong những chế độ kiểm soát commit chặt hoặc giới hạn không gian địa chỉ, yêu cầu cấp phát có thể thất bại **trước khi toàn bộ trang được truy cập**. Không có quy tắc tổng quát “Linux luôn overcommit” hoặc “malloc thành công chắc chắn chạm mọi trang được”.

## 8. Cgroup v2 và giới hạn RAM container

Trên Linux dùng cgroup v2, hệ điều hành có thể quản lý bộ nhớ theo nhóm task. Những chỉ số cần phân biệt:

| Tệp/metric | Vai trò |
| --- | --- |
| `memory.current` | Dung lượng bộ nhớ đang bị charge cho cgroup và con cháu theo kernel |
| `memory.max` | Giới hạn cứng; có thể là `max` khi không giới hạn |
| `memory.high` | Ngưỡng điều tiết/reclaim; vượt ngưỡng không tự là OOM |
| `memory.peak` | Đỉnh mức sử dụng được ghi nhận theo phạm vi accounting |
| `memory.stat` | Phân loại như anonymous, file, kernel và các trường theo kernel |
| `memory.events` | Bộ đếm sự kiện ngưỡng, OOM hoặc OOM kill theo kernel |
| `memory.swap.current` | Bộ nhớ swap bị charge trong cgroup theo cơ chế hỗ trợ |

### 8.1. Cách đọc thông tin (chỉ đọc)

```bash
# Chỉ áp dụng khi /sys/fs/cgroup là đúng cgroup cần xem.
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
```

Đường dẫn mount và vị trí cgroup thực tế tùy hệ thống/container. Không nên đọc file ở một cgroup tùy ý rồi giả đó là giới hạn của ứng dụng. Trong cgroup v1, tên và ngữ nghĩa một số tệp khác.

### 8.2. Tại sao `memory.current` không bằng RSS PID chính?

Cgroup có thể tính:

- Bộ nhớ của nhiều process thuộc nhóm.
- Một phần bộ nhớ cache file và kernel được charge.
- Những hạng mục khác theo accounting của kernel.

RSS chỉ là chỉ số resident của **một process**, và có thể gồm trang shared; cách kế toán hai tầng khác nhau. Do vậy **không có công thức đơn giản áp dụng mọi hệ là cgroup usage = tổng RSS**.

### 8.3. “Working set” trong dashboard không phải USS

Một số dashboard container dùng metric “working set” tính bằng cgroup usage trừ **một phần inactive file cache**. Đây là cách ước lượng bộ nhớ ít dễ thu hồi hơn theo định nghĩa exporter, không đồng nghĩa **USS, RSS hoặc số byte heap live**.

Khi đồ thị Docker/Kubernetes và lệnh `ps` khác nhau, hãy đối chiếu **nguồn metric, scope, đơn vị, thời gian lấy mẫu và cách tính** trước khi gọi là bất thường.

### 8.4. `memory.high` và `memory.max` khác nhau

Vượt `memory.high` có thể gây **reclaim/throttling**, tăng độ trễ mà service chưa bị kết thúc. Khi yêu cầu mới không thể được đáp ứng trong phạm vi `memory.max`, hệ có thể xử lý **cgroup OOM** theo chính sách.

Nên quan sát cả **độ trễ, pressure, events và peak**, không chỉ tỷ lệ phần trăm usage so với hard limit.

## 9. Swap, reclaim, page fault và memory pressure

OS tận dụng bộ nhớ trống cho cache; khi có nhu cầu, một số trang có thể thu hồi, còn những trang khác cần ghi hoặc swap tùy loại và trạng thái.

### 9.1. MemFree và MemAvailable khác nhau

Trên Linux:

- `MemFree` nói lượng RAM chưa dùng theo accounting.
- `MemAvailable` ước lượng lượng RAM có thể cấp cho workload mới **mà không cần swap đáng kể**, có xét những loại cache có thể thu hồi.

Do đó **free thấp** chưa tự chứng minh RAM sắp hết. Ngược lại, memory pressure cao, swap I/O tăng và độ trễ tăng có thể chỉ ra thiếu tài nguyên thật ngay cả khi có cache.

### 9.2. Minor và major page fault

**Page fault** là sự kiện CPU cần kernel giải quyết trạng thái truy cập trang, không tự là bug:

- **Minor fault:** thường xử lý mà không cần đọc dữ liệu trang từ thiết bị lưu trữ.
- **Major fault:** thường phải thực hiện hoạt động I/O phù hợp để đưa dữ liệu cần thiết vào RAM.

Một lượt truy cập đầu vào trang vừa được ánh xạ có thể gây fault bình thường. Chỉ xem tổng page fault tăng từ lúc process khởi động chưa đủ; hãy xét **tốc độ fault, latency và loại fault**.

### 9.3. Thrashing

**Thrashing** xảy ra khi hệ thống dành quá nhiều thời gian di chuyển/thu hồi trang so với thực hiện công việc hữu ích. Dấu hiệu có thể là swap I/O, major faults, latency và memory pressure tăng, không chỉ là con số swap-used > 0.

### 9.4. Memory PSI trên Linux

Một số hệ Linux cung cấp **Pressure Stall Information**:

```bash
cat /proc/pressure/memory
```

PSI mô tả **tỷ lệ thời gian tác vụ bị stall** vì pressure theo phạm vi và định nghĩa của kernel. Nó không phải một số byte. Tùy cgroup/host, còn có nguồn PSI tương ứng; nên dùng đúng phạm vi khi giải thích.

## 10. Ngăn OOM bằng bộ nhớ hữu hạn thay vì xử lý vô hạn

Cách phòng ngừa cơ bản:

1. Giới hạn **kích thước một input/payload**.
2. Giới hạn **số request/job đang hoạt động**.
3. Giới hạn **số event đang chờ trong queue**.
4. Tránh tạo **bản sao lớn** khi parse hoặc chuyển đổi dữ liệu.
5. Dùng **streaming/chunk** cho file và dữ liệu lớn.
6. Có **backpressure hoặc reject** khi không còn ngân sách.
7. Đo **peak memory trong tải thực tế**, không chỉ trung bình.

### 10.1. Đọc một tệp theo từng khối

```python
from pathlib import Path


def count_bytes(path: Path, *, chunk_size: int = 64 * 1024) -> int:
    if chunk_size <= 0 or chunk_size > 1024 * 1024:
        raise ValueError("chunk_size ngoài giới hạn")
    total = 0
    with path.open("rb") as source:
        while True:
            block = source.read(chunk_size)
            if not block:
                break
            total += len(block)
    return total
```

Hàm chỉ cần buffer một khối đọc mỗi lượt, thay vì `source.read()` không giới hạn. Tuy nhiên, **tệp có thể thay đổi trong khi đọc**, và tổng byte tăng không ngăn một tệp vô hạn/nguồn chảy vô hạn làm công việc chạy mãi. Nếu cần giới hạn *tổng* dữ liệu cho phép, phải thêm `max_total_bytes` và chính sách từ chối.

### 10.2. Streaming không tự giải quyết mọi loại cạn kiệt

Một parser streaming vẫn có thể giữ toàn bộ kết quả trong một list cuối, tạo hàng triệu object hoặc lưu mỗi record vào queue không giới hạn. Phải xét **đường đi toàn bộ của dữ liệu**, không chỉ API đọc.

### 10.3. Concurrency budget

Nếu một request cần trung bình 4 MiB buffer, 20 request cùng lúc có thể cần khoảng 80 MiB chỉ cho phần đó. Nhưng **dung lượng đỉnh** có thể cao hơn nhiều nếu một số request chứa nội dung không đồng đều hoặc tạo bản sao trung gian.

Đặt giới hạn đồng thời dựa trên **peak per-request và memory headroom**, không chỉ trung bình.

## 11. Thất bại trong Python: đừng dựa vào `MemoryError` để dọn hết

Ví dụ này minh họa **tự bảo vệ trước input lớn**, không cố tạo OOM:

```python
def parse_bounded_lines(
    lines,
    *,
    max_lines: int = 10_000,
    max_line_chars: int = 10_000,
) -> list[str]:
    if max_lines <= 0 or max_line_chars <= 0:
        raise ValueError("Các giới hạn phải dương")
    result: list[str] = []
    for raw_line in lines:
        if len(result) >= max_lines:
            raise ValueError("Quá số dòng cho phép")
        if len(raw_line) > max_line_chars:
            raise ValueError("Dòng vượt giới hạn")
        result.append(raw_line.rstrip("\n"))
    return result


assert parse_bounded_lines(["A\n", "B\n"]) == ["A", "B"]
```

Giới hạn hai chiều không tự bảo đảm tối đa RAM chính xác: đối tượng Python có overhead, chuỗi có cách biểu diễn tùy runtime, và nguồn đọc có thể đã được tải sẵn. Nhưng nó giúp giảm một lớp nguy cơ đầu vào không giới hạn.

### 11.1. `finally` có ích nhưng không là hàng rào trước kill

```python
def using_resource(resource) -> None:
    try:
        resource.perform()
    finally:
        resource.close()
```

`finally` giúp cleanup khi **luồng điều khiển Python đi qua ngoại lệ thông thường**. Khi OS **kill -9/OOM kill**, process không có cơ hội chạy `finally`. Với nguồn dữ liệu quan trọng cần phục hồi sau crash, phải sử dụng **trạng thái bền vững/transaction** thích hợp, không chỉ cleanup in-memory.

### 11.2. Khôi phục sau lỗi khi trạng thái đã thay đổi một phần

Nếu chương trình thêm một item vào danh sách, ghi file rồi lỗi khi cấp phát buffer cuối, rollback toàn bộ tác động **không được bảo đảm** chỉ bằng việc bắt `MemoryError`. Thiết kế tốt:

- Tính/kiểm tra điều kiện trước khi commit nếu có thể.
- Tạo kết quả mới rồi **thay thế trạng thái tại điểm commit rõ ràng**.
- Dùng transaction DB hoặc atomic replacement cho file khi phù hợp.
- Ghi nhận request ID để xử lý lại sau crash mà không tạo trùng.

## 12. Khi nào RSS tăng là leak, khi nào là cache?

**Memory leak** theo nhu cầu ứng dụng là trạng thái bộ nhớ bị giữ quá lâu hoặc không thể thu hồi dù không còn hữu ích. Nhưng RSS cao không tự chứng minh leak:

- Runtime/allocator có thể giữ pool/arena để tái sử dụng.
- Page cache/mapping vẫn resident.
- Cache ứng dụng được giữ có chủ đích.
- Thư viện native cấp phát bộ nhớ ngoài heap tracer.
- Nhiều thread hoặc buffer làm tăng footprint.
- Cơ chế copy-on-write có thể tạo private pages khi worker ghi.

### 12.1. Quan sát nhiều chu kỳ cùng workload

```text
Ví dụ A:
  RSS sau từng chu kỳ = 100, 145, 150, 151, 151 MiB
  -> Có thể warm-up rồi ổn định.

Ví dụ B:
  RSS sau từng chu kỳ = 100, 150, 200, 250, 300 MiB
  -> Đáng điều tra xu hướng giữ thêm dữ liệu.
```

Đây chỉ là mô hình giả định. Với B, vẫn chưa biết dữ liệu tăng là **có chủ đích** hay leak, nếu workload làm số bản ghi thật tăng. Phải kết hợp **live objects, cache size, USS/PSS, native allocations, số worker và input**.

### 12.2. Đỉnh quan trọng hơn số cuối

Một batch có thể cần 1,5 GiB trong 200 ms rồi quay về 200 MiB. Dashboard lấy mẫu 15 giây có thể không quan sát đỉnh và báo tình hình “ổn”, trong khi container bị kill tại spike.

Khi đánh giá memory limit nên đo **peak cgroup/process** ở phạm vi và tần suất phù hợp. Các chỉ số “peak” khác nhau (heap peak, peak RSS, cgroup memory.peak) **không đồng nghĩa nhau**.

## 13. Cạn dung lượng lưu trữ: không chỉ là hết byte

Hệ điều hành trừu tượng hóa thiết bị lưu trữ qua **filesystem, file, directory, metadata và namespace**. Một lời gọi tạo/ghi tệp có thể thất bại vì nhiều nguyên nhân khác nhau, dù người dùng thường gọi chung là “đầy ổ”.

### 13.1. Những nguyên nhân cần phân biệt

| Nguyên nhân | Triệu chứng thông dụng | Giải thích |
| --- | --- | --- |
| **Filesystem hết block/byte** | `ENOSPC`, “No space left on device” | Không còn không gian khả dụng theo chính sách filesystem |
| **Hết inode hoặc metadata** | Có thể cũng báo `ENOSPC` | Không còn tài nguyên để tạo đối tượng/tệp mới |
| **Quota người dùng/nhóm/dự án** | `EDQUOT` hoặc lỗi hạn mức tương ứng | Toàn filesystem có thể vẫn còn chỗ |
| **Filesystem read-only** | `EROFS` | Không được ghi, khác với hết dung lượng |
| **Permission denied** | `EACCES`/`EPERM` | Bị từ chối theo quyền/chính sách |
| **Giới hạn kích thước file** | `EFBIG` hoặc phản ứng theo OS/API | Vượt giới hạn file hoặc policy |
| **I/O error** | `EIO` hoặc lỗi tương ứng | Lỗi đường thiết bị/filesystem, không nhất thiết là đầy |
| **Đường dẫn hoặc thư mục không tồn tại** | `ENOENT` | Sai namespace/path hoặc đối tượng bị xóa |

**Mã errno phụ thuộc hệ điều hành, API và vị trí lỗi**. Không phải mọi failure storage đều luôn đi qua đúng một mã hoặc cùng loại Python exception.

### 13.2. Vì sao còn “free space” mà vẫn không tạo được file?

- Inode/metadata đã hết.
- Quota riêng đã đạt ngưỡng.
- Filesystem có vùng dành riêng cho hệ thống hoặc mục đích khác.
- File đang ghi vào **filesystem/mount khác** với nơi vừa đo.
- Container có writable layer, volume hoặc tmpfs với giới hạn riêng.
- Có vấn đề permission, read-only hoặc policy.
- Không gian có thể bị thay đổi bởi process khác giữa lúc kiểm tra và ghi.

Không dùng một ảnh chụp `df -h /` để kết luận mọi đường dẫn trên máy đều có thể ghi được.

## 14. Dung lượng filesystem, inode, quota và thư mục tạm

Trên Linux/Unix-like, những lệnh **chỉ đọc** thường giúp phân biệt:

```bash
# Xem filesystem thực sự chứa đường dẫn đích:
df -h /path/to/target

# Xem inode usage trên filesystem tương ứng:
df -i /path/to/target

# Xem kích thước cây thư mục theo công cụ du:
du -sh /path/to/directory
```

Lệnh ví dụ cần thay đường dẫn bằng đường dẫn thực sự tồn tại. `du` đo kích thước cây tệp theo quy tắc riêng, không phải số byte còn ghi thêm được. Việc có quyền xem quota và lệnh hỗ trợ sẽ phụ thuộc hệ thống.

### 14.1. Hết inode dù vẫn còn byte

Một filesystem truyền thống có thể có dung lượng block chưa dùng nhưng hết số inode cần để tạo thêm file. Ví dụ hệ thống lưu **hàng triệu file cực nhỏ** có thể gặp thất bại khi tạo thêm mục mới dù `df -h` còn dung lượng.

Giải pháp có thể là giới hạn số file tạm, gom dữ liệu, xóa những file thực sự không cần hoặc điều chỉnh thiết kế filesystem/lưu trữ. Không nên xóa ngẫu nhiên file khi chưa biết ứng dụng khác đang dùng chúng.

### 14.2. Quota và không gian chung

Quota có thể gắn theo **user, group, project, volume hoặc chính sách dịch vụ**. Một tài khoản bị `EDQUOT` không có nghĩa cả máy hết chỗ. Tăng dung lượng filesystem **chưa chắc** tự sửa hạn mức của tài khoản nếu quota vẫn giữ nguyên.

### 14.3. `/tmp` không nhất thiết nằm trên cùng disk

Một thư mục tạm có thể nằm trên **tmpfs**, một volume riêng hoặc filesystem của container. Ghi file tạm lớn có thể:

- Chạm giới hạn tmpfs.
- Tăng memory charge của cgroup theo cơ chế kernel.
- Làm ứng dụng bị OOM hoặc `ENOSPC` tùy phạm vi.

Do đó “chuyển dữ liệu từ RAM sang `/tmp`” không luôn là cách tránh memory limit, nhất là khi `/tmp` được mount dưới dạng memory-backed filesystem.

## 15. Ghi file có thể thất bại ở giữa hoặc sau lời gọi

Một người mới học dễ nghĩ `file.write(data)` hoặc `close()` luôn là thao tác toàn vẹn. Thực tế có nhiều tầng:

```text
Ứng dụng / runtime buffer
        |
write / flush
        |
Kernel page cache / filesystem
        |
writeback / journal / device cache
        |
Thiết bị lưu trữ
```

Một số lời gọi có thể chỉ **đưa dữ liệu vào buffer**, không cam kết nó đã bền vững trên thiết bị. Với I/O ở mức thấp, `write` cũng có thể chỉ ghi **một phần** byte được yêu cầu, hoặc lỗi sau khi đã ghi một phần.

### 15.1. Một file có thể bị bỏ dở

```text
Trước:
  results.json = bản hợp lệ cũ

Ứng dụng mở results.json bằng chế độ truncate/ghi đè
  -> file cũ bị rút ngắn
  -> ghi một phần nội dung mới
  -> ENOSPC hoặc process crash

Sau:
  results.json có thể thiếu hoặc hỏng
```

Nếu dữ liệu là trạng thái tiến độ học viên, đây có thể là **mất dữ liệu dù ứng dụng đã xử lý lỗi**. Cần một cơ chế **commit** phù hợp thay vì ghi đè trực tiếp.

### 15.2. `flush`, `fsync`, `close` khác nhau

- **Flush buffer ngôn ngữ:** đẩy dữ liệu từ buffer của runtime tới tầng OS theo hợp đồng stream.
- **`fsync`/cơ chế tương đương:** yêu cầu đồng bộ dữ liệu và metadata phù hợp với storage theo bảo đảm API.
- **`close`:** giải phóng file descriptor/handle; có thể phát hiện một số lỗi chậm.

Không có thao tác nào bảo đảm “sống sót sau mọi lỗi phần cứng và mất điện” một cách vô điều kiện. Tính bền vững còn phụ thuộc **filesystem, thiết bị, cache và môi trường ảo hóa**.

### 15.3. Không tin hoàn toàn vào kiểm tra “còn chỗ trước khi ghi”

`os.statvfs` hoặc `df` giúp ước lượng chỗ trống tại thời điểm đo, nhưng:

1. Một process khác có thể dùng hết chỗ ngay sau đó.
2. Quota/permissions/metadata có thể áp thêm hạn chế.
3. Kích thước dữ liệu có thể tăng sau nén/biến đổi và metadata có overhead.
4. Filesystem có delayed allocation, COW hoặc chính sách dự phòng không hiển thị đầy đủ.

Đây là một dạng **TOCTOU** (*time-of-check to time-of-use*). **Kiểm tra trước không thay thế xử lý lỗi của thao tác ghi thật**.

## 16. Ghi thay thế tệp an toàn hơn bằng tệp tạm

Với một file cấu hình/trạng thái nhỏ, một mẫu thường dùng là **ghi vào file tạm cùng thư mục, flush/fsync file tạm, rồi thay đường dẫn đích bằng một thao tác rename/replace** trên cùng filesystem.

```python
import os
import tempfile
from pathlib import Path


def replace_file_safely(target: Path, data: bytes) -> None:
    """Minh họa: ghi trọn tệp mới rồi thay tên đích.

    Giả định thư mục đích tồn tại; cần quyền ghi, và filesystem hỗ trợ
    hành vi thay tên phù hợp. Đây không phải transaction nhiều file.
    """
    parent = target.parent
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.",
        dir=parent,
    )
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, target)
    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)
```

### 16.1. Cách hoạt động

1. Tệp cũ không bị truncate ngay khi mở tệp tạm.
2. Nếu ghi tệp tạm thất bại **trước replace**, tệp đích cũ thường vẫn còn.
3. `os.replace` thay đường dẫn đích bằng bản hoàn chỉnh theo ngữ nghĩa rename/replace được OS và filesystem hỗ trợ.
4. `finally` dọn file tạm còn sót trong đường lỗi **khi Python có cơ hội chạy**.

**Giới hạn quan trọng:**

- Tệp tạm cần đủ **dung lượng bổ sung** để tồn tại cạnh bản cũ trước khi thay.
- Tính **atomic visibility** của replace không đồng nghĩa tính **durability sau mất điện**.
- Trên nhiều filesystem POSIX, để tăng bảo đảm **tính bền vững của tên sau rename**, còn cần `fsync` **thư mục cha** khi hỗ trợ.
- Trên Windows, mở handle/chính sách chia sẻ file có thể ảnh hưởng khả năng replace.
- Có thể mất khác biệt quyền/ownership/metadata nếu không chuẩn bị; không coi ví dụ là trình ghi cấu hình an toàn cho mọi hệ.
- Nếu `os.replace` thành công rồi bước xác nhận sau đó lỗi, không được mặc định trạng thái vẫn là bản cũ.
- Không dùng thẳng mã này để ghi lên đường dẫn do đối tượng không đáng tin điều khiển trong môi trường có đối thủ thay đổi symlink; cần thiết kế chống race và kiểm soát thư mục.

### 16.2. Về `fsync` thư mục cha

Trên một số filesystem POSIX, sau khi `os.replace` thành công, chương trình có thể mở thư mục cha và gọi `fsync` cho directory descriptor để yêu cầu đồng bộ cập nhật tên. Hành vi và mức bảo đảm **không đồng nhất trên mọi OS, filesystem hoặc backend lưu trữ**. Nếu dự án đòi hỏi độ bền quan trọng, phải có **đặc tả và thử nghiệm crash/recovery theo nền tảng cụ thể**.

### 16.3. File nhiều GB cần streaming thay vì giữ toàn bộ `data`

Hàm minh họa nhận `bytes` đã nằm trong RAM. Với upload lớn, nên **đọc từng chunk từ nguồn rồi ghi vào file tạm**, kiểm tra quota kích thước và checksum theo hợp đồng, sau đó commit bằng replace/transaction nếu phù hợp.

## 17. File descriptor và handle cũng có thể cạn

Mỗi lần mở file, socket, pipe hoặc tài nguyên tương tự thường cần một **file descriptor (FD)** trên Unix-like, hoặc **handle** trên Windows. Số lượng có giới hạn riêng theo process, hệ thống hoặc policy.

### 17.1. Hai lỗi Unix-like thường gặp

| Errno | Ý nghĩa thường gặp |
| --- | --- |
| **`EMFILE`** | Process đã đạt giới hạn FD mở của chính nó |
| **`ENFILE`** | Giới hạn/khả năng của bảng file mở ở mức hệ thống theo cơ chế OS |

Việc process còn nhiều RAM **không giúp** mở thêm FD nếu đã chạm `RLIMIT_NOFILE`. Một ứng dụng có thể bị `EMFILE` ngay cả khi disk còn trống.

### 17.2. Một ví dụ leak FD

```python
# Không nên để kết nối mở mãi sau mỗi request:
#
# open_files = []
# def on_request(path):
#     f = open(path, "rb")
#     open_files.append(f)
#     return f.read()
#
# Danh sách giữ file objects sống -> FD vẫn mở.
```

Thay vào đó:

```python
from pathlib import Path


def read_small_file(path: Path, *, max_size: int = 1024 * 1024) -> bytes:
    if max_size <= 0:
        raise ValueError("max_size phải dương")
    with path.open("rb") as source:
        data = source.read(max_size + 1)
    if len(data) > max_size:
        raise ValueError("File vượt giới hạn")
    return data
```

`with` đóng file qua context manager cả khi đọc gây ngoại lệ thông thường. **Giới hạn đọc** tránh đưa cả một file tùy ý vào RAM, nhưng không chứng minh kích thước file trên disk bằng kết quả đọc nếu file đang thay đổi hoặc nguồn có ngữ nghĩa đặc biệt.

### 17.3. Quan sát FD limit (Linux/POSIX)

```bash
# Soft limit của shell hiện tại; cú pháp phụ thuộc shell:
ulimit -n

# Các rlimit của process đang quan sát:
cat /proc/self/limits

# Danh sách FD của chính process lệnh đang chạy:
ls -l /proc/self/fd
```

**Cẩn thận:** `/proc/self` trong một lệnh shell con có thể trỏ tới process đang thực thi lệnh, **không phải process ứng dụng cần giám sát**. Để xem ứng dụng hãy dùng `/proc/<PID>/fd` và `/proc/<PID>/limits` đúng PID, nếu có quyền.

### 17.4. Tăng limit không thay thế sửa leak

Nếu ứng dụng mở thêm 1.000 socket mỗi phút nhưng không đóng, nâng limit từ 1.024 lên 100.000 chỉ **kéo dài thời gian tới sự cố**. Phải kiểm tra lifecycle, connection pool, trường hợp timeout/error và cleanup.

## 18. Số process, thread và tài nguyên stack

OS phải tạo cấu trúc quản lý cho mỗi task và hỗ trợ stack, trạng thái scheduler, không gian địa chỉ hoặc tài nguyên process. Tạo process/thread vì vậy **không miễn phí**.

### 18.1. Những giới hạn liên quan

- Giới hạn số task/process theo user hoặc policy (`RLIMIT_NPROC` trên những POSIX hỗ trợ, với những chi tiết riêng về quyền/tài khoản).
- Giới hạn PID/task group bằng **cgroup pids** (`pids.max` trên Linux v2).
- Vùng địa chỉ ảo và bộ nhớ dành cho stack.
- Các giới hạn triển khai của runtime, thư viện hoặc OS.

Khi vượt, tạo thread/process có thể trả lỗi như `EAGAIN` hoặc API tương ứng; cũng có trường hợp thiếu tài nguyên bộ nhớ làm việc tạo task thất bại.

### 18.2. Mỗi thread có stack riêng

Giả sử một process có 1.000 thread. Dù mỗi thread đang ngủ, hệ thống vẫn phải quản lý stack và dữ liệu runtime cho từng thread. **Kích thước stack được reserve không đồng nghĩa toàn bộ stack đang resident**, nhưng số thread quá lớn vẫn tăng overhead và áp lực địa chỉ ảo/RAM.

### 18.3. Dùng pool thay vì “mỗi request một thread vô hạn”

```python
from concurrent.futures import ThreadPoolExecutor


def normalize(lesson_id: str) -> str:
    return lesson_id.strip().lower()


items = [" CS-01 ", " LOGIC-01 ", " DB-01 "]

with ThreadPoolExecutor(max_workers=4) as pool:
    result = list(pool.map(normalize, items))

assert result == ["cs-01", "logic-01", "db-01"]
```

Pool giới hạn **số thread làm việc cùng lúc**, nhưng không tự giới hạn **số task được submit hoặc lượng dữ liệu đầu vào trong bộ nhớ**. Một số executor có hàng đợi nội bộ không bị ràng buộc dung lượng theo cách người lập trình mong muốn; cần kiểm soát cả **backlog**.

### 18.4. CPU count không nói được quota

`os.cpu_count()` có thể trả số logical CPUs nhìn thấy trong môi trường, không nhất thiết bằng phần CPU quota mà container được cấp. Không nên tăng worker dựa duy nhất vào số CPU host mà bỏ qua **affinity, cgroup CPU quota và đặc tính workload**.

## 19. CPU có thể bị giới hạn mà không phát sinh exception

Khi CPU đang bận hoặc một cgroup đã dùng hết ngân sách thời gian trong một chu kỳ, task có thể phải **chờ được lập lịch**. Đây là một dạng **suy giảm hiệu năng**, không nhất thiết trả `OSError`.

### 19.1. Ba nguyên nhân chậm dễ nhầm

| Hiện tượng | Bản chất | Dấu hiệu cần xem |
| --- | --- | --- |
| **CPU-bound** | Đang chạy tính toán thực sự | CPU time, profiling |
| **CPU throttling** | Muốn chạy nhưng bị chính sách quota giới hạn | Cgroup `cpu.stat`, thời gian bị throttle |
| **Waiting/blocked** | Chờ I/O, mutex, DB, network hoặc timer | Thread state, tracing, latency, queue |

Một request mất 10 giây nhưng chỉ dùng 50 ms CPU có thể đã **chờ DB** hoặc lock rất lâu. Tăng số lõi chưa chắc giúp.

### 19.2. CPU quota khác priority

- **Quota** giới hạn tổng thời gian CPU trong khoảng theo policy.
- **Priority/weight** điều chỉnh cách cạnh tranh hoặc phân phối CPU.
- **Affinity** quy định task được chạy trên tập CPU nào.

Ba cơ chế khác nhau. Một service có priority cao nhưng hard quota thấp vẫn có thể bị throttle khi dùng hết thời gian được cấp.

### 19.3. Đọc cgroup CPU (chỉ đọc)

```bash
# Đúng vị trí cgroup v2 cần giám sát mới có ý nghĩa:
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
```

Tên trường và ý nghĩa có thể khác theo phiên bản kernel. **Đừng so một số %CPU của host với quota container mà chưa chuẩn hóa đơn vị và phạm vi**.

## 20. I/O có thể nghẽn dù còn dung lượng

Một SSD còn 500 GiB trống vẫn có thể bị **bão hòa IOPS/băng thông**; một máy còn RAM vẫn có thể chậm vì **fsync đồng thời quá nhiều** hoặc thiết bị gặp độ trễ lớn.

### 20.1. Dung lượng, throughput và latency không phải một chỉ số

| Đại lượng | Câu hỏi |
| --- | --- |
| **Capacity** | Còn lưu được bao nhiêu byte/file? |
| **IOPS** | Xử lý bao nhiêu thao tác I/O mỗi giây? |
| **Throughput** | Chuyển bao nhiêu byte mỗi giây? |
| **Latency** | Một thao tác I/O mất bao lâu? |
| **Queue depth** | Có bao nhiêu yêu cầu I/O đang chờ/đang xử lý? |
| **Error rate** | Bao nhiêu thao tác thất bại? |

Đọc hàng triệu file nhỏ khác với đọc một file lớn tuần tự, dù tổng byte tương đương. Một DB cũng có thể bị chậm do **lock contention, transaction hoặc query plan** trước khi chạm giới hạn thiết bị vật lý.

### 20.2. “I/O wait” không tự đo toàn bộ I/O bị nghẽn

Chỉ số CPU I/O wait trên Linux liên quan thời gian CPU nhàn rỗi mà có I/O chờ theo kế toán kernel; nó không trực tiếp là “phần trăm SSD đã dùng”, đặc biệt trên máy nhiều lõi. Cần ghép với **độ trễ I/O, queue, request rate và load**.

### 20.3. Hàng đợi dài làm lỗi lan truyền

Nếu tốc độ gửi yêu cầu ổn định lớn hơn tốc độ thiết bị xử lý, backlog tăng; sau đó timeout/retry có thể tăng tải hơn nữa. Chính sách cần có:

- Giới hạn request đồng thời tới storage.
- Batch khi phù hợp.
- Backpressure.
- Timeout và retry có điều kiện.
- Cảnh báo trước khi độ trễ vượt SLA.

## 21. Mạng, cổng, socket buffer và các giới hạn kết nối

Lỗi mạng có thể do:

- Không có kết nối tới dịch vụ hoặc sai địa chỉ/cổng.
- Firewall, policy hoặc DNS.
- Connection pool cạn.
- Socket/FD cạn.
- Vùng ephemeral ports tạm thời không đủ cho kiểu kết nối hiện tại.
- Socket buffer/đường truyền bị nghẽn.
- Đích từ chối, reset hoặc timeout.

### 21.1. Phân biệt một số errno thường gặp

| Lỗi điển hình | Ý nghĩa cần điều tra |
| --- | --- |
| **`EADDRINUSE`** | Địa chỉ/cổng yêu cầu đã được sử dụng hoặc không thể bind theo chính sách |
| **`EADDRNOTAVAIL`** | Địa chỉ nguồn yêu cầu không khả dụng trong ngữ cảnh đó; đôi khi liên quan cấp cổng tạm |
| **`ECONNREFUSED`** | Kết nối bị từ chối theo đường đi/giao thức |
| **`ECONNRESET`** | Kết nối bị reset bởi peer hoặc mạng |
| **`ETIMEDOUT`** | Thao tác vượt thời hạn theo định nghĩa API |
| **`EPIPE`** | Ghi vào pipe/socket ở trạng thái đầu nhận không còn nhận theo cơ chế |
| **`ENOBUFS`** | Không đủ buffer hệ thống theo ngữ cảnh OS/API |

Các errno này **không phải sơ đồ một-một hoàn hảo** từ nguyên nhân gốc tới mã lỗi; để chẩn đoán cần context, socket state và log mạng.

### 21.2. TCP không cung cấp ranh giới thông điệp ứng dụng

Một lần `send` có thể cần nhiều lần `recv` để nhận đủ payload, hoặc một `recv` có thể nhận dữ liệu của nhiều lần `send`. Một lời gọi gửi thành công cũng **không** bảo đảm nghiệp vụ phía server đã commit.

Vì vậy ứng dụng phải có **framing, timeout, xác nhận cấp ứng dụng và idempotency** khi cần.

### 21.3. Ephemeral port exhaustion và TIME_WAIT

Một client tạo rất nhiều kết nối TCP ngắn có thể chịu áp lực lên **tập cổng nguồn tạm** và các trạng thái kết nối như `TIME_WAIT`. Chi tiết phụ thuộc tổ hợp địa chỉ/port, cơ chế reuse, OS và cấu hình. Không nên giải quyết bằng cách tùy tiện tắt cơ chế bảo vệ TCP.

Những biện pháp thường cần cân nhắc:

- Tái sử dụng kết nối qua **connection pooling/keep-alive**.
- Giới hạn concurrency và tốc độ tạo kết nối.
- Đặt timeout và đóng kết nối đúng vòng đời.
- Đo socket states và ephemeral range thực tế.

### 21.4. Socket buffer không vô hạn

Khi bên nhận chậm, dữ liệu có thể tích tụ ở buffer mạng. Đường gửi có thể **chặn**, trả trạng thái “would block”, báo lỗi hoặc cần backpressure theo API. Việc ứng dụng vô hạn tạo bản tin và giữ trong RAM **không được kernel tự giải quyết giúp**.

## 22. Cơ sở dữ liệu và giới hạn từ xa

Một dịch vụ có thể còn CPU/RAM/FD nhưng **không lấy được kết nối DB** vì pool đã dùng hết hoặc server đạt số kết nối tối đa.

### 22.1. Connection pool

Giả sử pool có tối đa 20 kết nối. Request thứ 21 có thể phải:

- Chờ kết nối được trả lại.
- Hết hạn chờ và trả lỗi.
- Bị từ chối sớm vì dịch vụ đang quá tải.

Đây là **giới hạn cấp ứng dụng/DB**, không nhất thiết là giới hạn TCP của kernel. Nâng pool từ 20 lên 500 có thể làm DB server **quá tải hơn**, chưa chắc tăng throughput.

### 22.2. Lock, transaction và storage

Một truy vấn chậm có thể do:

- Row/table lock hoặc deadlock trong DB.
- Thiếu index hoặc query plan không phù hợp.
- Storage I/O latency.
- Memory của DB, cache hoặc buffer pool.
- Kết nối tới DB bị chậm.

Không kết luận tất cả đều do “hết RAM” hoặc “disk đã đầy” chỉ từ timeout.

### 22.3. Cạn tài nguyên giao dịch

Mỗi transaction có thể giữ lock, version, log và kết nối. Một tác vụ mở transaction rồi chờ network quá lâu có thể **kéo dài thời gian giữ tài nguyên**, gây tắc nghẽn các request khác.

Quy tắc thực hành: giữ transaction **ngắn nhất theo nhu cầu nhất quán**, đóng/rollback ở đường lỗi, tránh làm tác vụ mạng không cần thiết trong transaction và giám sát wait time.

## 23. Queue và backlog: nguồn cạn bộ nhớ gián tiếp

Producer tạo 2.000 job/giây; consumer chỉ hoàn thành 1.500 job/giây. Trong 60 giây đầu, bỏ qua các biến động, backlog có thể tăng:

\[
(2000 - 1500)\times60 = 30{,}000\ \text{job}.
\]

Nếu mỗi job chiếm trung bình 2 KiB payload chưa tính overhead, chỉ phần dữ liệu đã:

\[
30{,}000\times2\ \text{KiB}\approx58.6\ \text{MiB}.
\]

Queue và metadata thực tế có thể dùng thêm nhiều bộ nhớ; retry và fan-out còn tăng tải.

### 23.1. Queue hữu hạn chưa đủ nếu producer tạo task chờ vô hạn

`asyncio.Queue(maxsize=100)` chỉ giới hạn số **phần tử trong queue**, không tự chặn ứng dụng tạo **một triệu coroutine đang chờ put()**. Những task chờ vẫn chiếm RAM và trạng thái scheduler.

Phải giới hạn cả:

- Số request được nhận/đang xử lý.
- Số producer đồng thời.
- Số job chờ submit.
- Số job đang được consumer thực thi.

### 23.2. Không phải event nào cũng được bỏ

| Loại | Có thể cân nhắc |
| --- | --- |
| Vị trí chuột thay đổi liên tục | Giữ mẫu mới nhất, throttle hoặc drop nếu nghiệp vụ cho phép |
| Telemetry không quan trọng, độ phân giải cao | Sampling với số lượng bị bỏ được theo dõi |
| Bài nộp đã được API xác nhận bền vững | Không được âm thầm drop; cần queue/recovery đủ tin cậy |
| Giao dịch đã nhận cam kết xử lý | Bảo toàn dữ liệu, idempotency và log phù hợp |

**Backpressure là cơ chế biểu đạt năng lực của consumer cho producer**, không chỉ là thủ thuật tăng tốc.

## 24. Phân loại lỗi trước khi retry

Một khung tư duy:

```mermaid
flowchart TD
    E["Thao tác thất bại"] --> A{"Trạng thái có chắc chưa thực hiện?"}
    A -->|Không rõ| U["Tra cứu trạng thái / idempotency key"]
    A -->|Có| B{"Lỗi có thể hồi phục nhờ đợi?"}
    B -->|Không| X["Báo lỗi và xử lý nguyên nhân"]
    B -->|Có| D{"Còn retry budget / deadline?"}
    D -->|Không| X
    D -->|Có| R["Backoff + jitter; retry có kiểm soát"]
    U --> D
```

Sơ đồ chỉ diễn đạt cách ra quyết định; **không phải mọi trường hợp trạng thái không rõ đều có thể retry**. Nếu operation không idempotent và không có cơ chế kiểm tra, cần **quy trình reconciliation** thay vì phát lại vô điều kiện.

### 24.1. Ví dụ phân loại

| Lỗi | Retry có thể hợp lý? | Lưu ý |
| --- | --- | --- |
| `ENOSPC` trên volume đã đầy | Thường không đến khi có chỗ hoặc đổi storage | Không retry dồn dập |
| `EDQUOT` | Không đến khi thay quota/usage | Thao tác khác có thể thành công nếu quota khác |
| `EACCES` | Thường không đến khi sửa quyền/cấu hình | Không che lỗi bảo mật |
| `EMFILE` | Có thể khi FD được đóng | Sửa leak, giới hạn kết nối; tránh loop vô hạn |
| Timeout mạng | Chỉ khi có deadline và xử lý trạng thái không rõ | Có thể server đã thực thi |
| Rate limit 429/503 | Có thể theo server policy, `Retry-After` nếu có | Backoff, jitter và tải toàn cục |
| DB deadlock victim | Thường có thể thử lại **toàn transaction** | Phải tái lập state và không lặp hiệu ứng ngoài |
| Input không hợp lệ | Không nếu input không đổi | Trả lỗi rõ cho caller |
| OOM kill | Không có handler tại process bị kill | Recovery ngoài process; sửa budget |

### 24.2. Backoff và jitter

Thử lại ngay lập tức từ hàng nghìn client có thể tạo **retry storm**. Mẫu thông dụng:

```text
attempt 1 -> chờ một khoảng nhỏ
attempt 2 -> chờ lâu hơn
attempt 3 -> chờ lâu hơn, đến mức tối đa
...
thêm jitter để tránh client thức dậy đồng loạt
```

Phải có **giới hạn số lần thử, tổng thời gian và tỷ lệ request**, không lấy “retry có thể giúp” làm lý do tạo tải vô hạn.

## 25. Thao tác thành công một phần và trạng thái không rõ

Một trong những dạng lỗi nguy hiểm nhất là **caller không biết thao tác có thực sự hoàn tất hay chưa**.

Ví dụ:

```text
Client: POST /submit-assignment
          |
          v
Server: lưu bài nộp vào DB -> COMMIT thành công
          |
          X mất kết nối trước khi gửi HTTP response
          |
          v
Client: timeout
```

**Timeout ở client không chứng minh commit thất bại.** Nếu client gửi lại và server tạo bản ghi mới mỗi lần, một lần nộp có thể thành hai bản ghi hoặc hai tác động phụ.

### 25.1. Idempotency

Một thao tác được gọi là **idempotent về trạng thái quan sát** nếu lặp lại cùng yêu cầu không thay đổi kết quả sau lần đầu theo hợp đồng:

\[
f(f(S, x), x) = f(S, x).
\]

Ví dụ “đánh dấu bài đã hoàn thành” bằng phép hợp tập `completed ∪ {lesson_id}` có tính idempotent về tập. “Tăng bộ đếm lượt nộp thêm 1” không idempotent nếu lặp lại cùng yêu cầu.

### 25.2. Idempotency key

Với request có tác động quan trọng, client có thể gửi **request_id** ổn định cho cùng một thao tác logic. Server:

1. Kiểm tra ID đã được xử lý chưa.
2. Nếu đã xử lý, trả trạng thái/kết quả phù hợp từ lần trước.
3. Nếu mới, thực hiện tác động và **ghi nhận ID trong cùng transaction** khi được kiến trúc hỗ trợ.
4. Khi retry, không áp dụng tác động lần hai.

**ID chỉ có tác dụng nếu cơ chế kiểm tra và ghi nhận thực sự nhất quán khi có nhiều request đồng thời.** Một dict trong RAM của từng worker không đủ bảo đảm chống trùng xuyên restart hoặc nhiều instance.

### 25.3. Phân biệt “đã nhận” và “đã hoàn thành”

| Trạng thái phản hồi | Ý nghĩa có thể cam kết |
| --- | --- |
| **Rejected** | Hệ thống không chấp nhận thực hiện theo hợp đồng |
| **Accepted/queued** | Yêu cầu đã được nhận để xử lý sau theo một cam kết cụ thể |
| **Committed** | Thay đổi đã được xác nhận ở nguồn sự thật theo transaction |
| **Completed** | Quy trình và các hiệu ứng được hứa đã hoàn tất |
| **Unknown** | Không biết kết quả cuối, cần tra cứu/reconciliation |

API phải công bố **điểm cam kết** của mình. HTTP 202, 200, 201, 500 hay timeout chỉ có ý nghĩa khi biết hợp đồng ứng dụng và cách quản lý tình huống lỗi giữa các bước.

### 25.4. Transaction không bao trùm mọi hệ thống

Transaction trong một database không tự bao gồm **gửi email, ghi object storage hoặc cập nhật một dịch vụ khác**. Nếu cần bảo đảm công bố sự kiện sau commit, có thể dùng **transactional outbox**:

```text
Trong cùng DB transaction:
    lưu tiến độ
    lưu bản ghi outbox
COMMIT

Relay:
    đọc outbox, publish message
    ghi nhận kết quả phát

Consumer:
    chống xử lý trùng và cập nhật state phù hợp
```

Relay có thể **phát trùng** khi mất kết nối sau publish nhưng trước khi ghi nhận đã phát. Vì vậy outbox giúp bảo toàn ý định phát, không tự đem lại “đúng một lần” cho mọi tác động ngoài.

## 26. Deadline, timeout, cancellation và quyền sở hữu tài nguyên

**Timeout** là giới hạn thời gian của **một thao tác** theo API. **Deadline** là mốc cuối mà toàn bộ công việc còn có ích. **Cancellation** là yêu cầu dừng công việc; nó có thể không dừng ngay hoặc không hoàn tác tác động đã xảy ra.

### 26.1. Timeout từng bước có thể vượt deadline tổng

```text
API budget = 3 giây

DB timeout = 2 giây
HTTP call timeout = 2 giây
retry 2 lần

Nếu áp riêng từng timeout mà không trừ ngân sách chung,
request có thể kéo dài quá 3 giây.
```

Nên truyền **deadline/budget còn lại** qua các bước phù hợp, hủy công việc khi không còn hữu ích và dừng retry khi hết ngân sách.

### 26.2. Đồng hồ monotonic

```python
import time


def remaining_seconds(deadline: float) -> float:
    return max(0.0, deadline - time.monotonic())


deadline = time.monotonic() + 2.0
assert remaining_seconds(deadline) >= 0
```

`time.monotonic()` hữu ích cho khoảng thời gian và timeout vì không bị điều chỉnh theo giờ dân sự như wall clock trong ngữ cảnh thông thường. Mốc monotonic không dùng làm timestamp lịch để lưu “ngày nộp bài”.

### 26.3. Hủy tác vụ không đồng nghĩa rollback

Một client hủy coroutine sau khi gửi yêu cầu DB có thể không ngăn DB **commit**; một thread bị bỏ chờ không tự biến thao tác remote thành chưa xảy ra. Vì vậy:

- Đặt idempotency key cho tác vụ có thể retry.
- Truy vấn trạng thái sau timeout khi cần.
- Dọn tài nguyên local có thể dọn.
- Không tiếp tục phát hiệu ứng mà người gọi không còn cần nếu hợp đồng cho phép.

### 26.4. Cleanup qua context manager

```python
from contextlib import closing
import io

def consume_memory_stream(data: bytes) -> int:
    with closing(io.BytesIO(data)) as source:
        return len(source.read())

assert consume_memory_stream(b"abc") == 3
```

Context manager giúp **đóng tài nguyên trên đường thoát bình thường và ngoại lệ Python**, nhưng không xử lý trường hợp process bị kill đột ngột. Cần cả **vòng đời tài nguyên và cơ chế phục hồi bền vững**.

## 27. Suy giảm có kiểm soát thay vì sập dây chuyền

Khi năng lực không đủ, một dịch vụ có thể lựa chọn:

- **Từ chối sớm** request mới với phản hồi quá tải rõ, tránh nhận rồi làm mất.
- **Giới hạn đồng thời** để giữ hệ thống ổn định.
- **Giảm tính năng tùy chọn**, chẳng hạn trì hoãn gợi ý cá nhân hóa.
- **Ưu tiên công việc quan trọng** theo policy minh bạch.
- **Dùng cache có giới hạn** hoặc dữ liệu cũ nếu hợp đồng cho phép.
- **Circuit breaker** tạm ngừng gọi dependency đang lỗi theo policy.
- **Queue bền vững** cho công việc bắt buộc xử lý sau, với giám sát lag.

### 27.1. Fail fast và load shedding

**Load shedding** chủ động từ chối hoặc giảm một phần công việc khi vượt ngưỡng năng lực. Nó chỉ an toàn khi hệ thống **không cam kết xử lý thành công những công việc đã bị bỏ**.

Ví dụ API từ chối yêu cầu với trạng thái quá tải và hướng dẫn thử lại có kiểm soát; không gửi “đã nộp thành công” khi request chưa được lưu bền.

### 27.2. Circuit breaker không tự giải quyết gốc lỗi

Circuit breaker có thể làm giảm số cuộc gọi tới dependency đang thất bại, hạn chế cascade. Nhưng nếu mọi client sau đó retry cùng lúc, dependency có thể bị **thundering herd** khi mở lại. Cần backoff, jitter và giới hạn retry toàn hệ thống.

### 27.3. Những việc không thể bỏ qua

Trong nền tảng học tập, việc tạo báo cáo phân tích theo thời gian thực có thể là **tính năng tùy chọn**; ghi nhận bài nộp đã được hệ thống xác nhận có thể là **nghĩa vụ dữ liệu**. Phải chia nhóm theo hợp đồng nghiệp vụ thay vì drop mọi event khi queue đầy.

## 28. Thước đo quan sát: triệu chứng và nguyên nhân

Để chẩn đoán, đừng chỉ theo dõi “mức dùng %”. Cần kết hợp **mức dùng, giới hạn, áp lực, tốc độ thay đổi và hậu quả lên người dùng**.

### 28.1. Bộ metric tối thiểu

| Nhóm | Metrics thường có ích |
| --- | --- |
| Bộ nhớ process | RSS, private/PSS khi cần, heap current/peak, count thread |
| Container | `memory.current`, `memory.peak`, `memory.max`, `memory.events`, restart/OOM |
| Host memory | `MemAvailable`, swap-in/out, major faults, PSI |
| CPU | CPU time/usage, throttled periods/time, run queue latency |
| Storage capacity | Available bytes, inode/quota, free theo mount |
| Storage performance | IOPS, throughput, request latency, queue depth, errors |
| FD/socket | FD open count, soft/hard limit, connection states |
| Process/thread | Task count, PID limit, create failure |
| DB | Active/idle connections, pool wait time, transaction latency |
| Queue | Backlog length, oldest age, incoming/completed rates |
| API/SLA | Request rate, latency p50/p95/p99, timeout, reject, error ratio |

### 28.2. Ba kiểu số liệu không được trộn

- **Gauge:** giá trị tại thời điểm đo, ví dụ RSS hiện tại, queue depth.
- **Counter:** tổng số sự kiện tích lũy, ví dụ OOM kill hoặc lỗi cấp phát; cần tính **tốc độ tăng** khi phân tích theo thời gian.
- **Histogram/distribution:** phân bố latency, payload sizes hoặc kích thước batch; nhìn **phân vị cao** có thể phát hiện tail latency bị che bởi trung bình.

Một counter không giảm sau khi khắc phục lỗi **không chứng minh lỗi vẫn đang xảy ra**; cần xem nó **còn tăng hay không**.

### 28.3. Peak và sampling

Nếu một request dùng thêm 800 MiB trong 50 ms rồi xong, dashboard lấy mẫu mỗi 15 giây có thể bỏ lỡ toàn bộ spike. Cần high-water mark hoặc profiler/khoảng đo phù hợp.

**Peak RSS** của process khác **peak heap allocations** và **peak cgroup memory**. Báo cáo phải nói rõ đỉnh của đại lượng nào.

## 29. Bộ công cụ Linux để quan sát (chỉ đọc)

Những lệnh dưới đây là **ví dụ đọc thống kê**, không thay đổi giới hạn và không cố tình làm đầy tài nguyên.

### 29.1. Bộ nhớ và OOM

```bash
free -h
grep -E '^(MemTotal|MemFree|MemAvailable|SwapTotal|SwapFree):' /proc/meminfo

# Chỉ đúng nếu /sys/fs/cgroup là cgroup cần xem:
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
```

### 29.2. File và filesystem

```bash
df -h /path/to/target
df -i /path/to/target
du -sh /path/to/directory

# Quan sát giới hạn FD của shell:
ulimit -n
```

### 29.3. Process và cgroup

```bash
ps -eo pid,ppid,stat,comm,rss,vsz
cat /proc/self/limits
cat /proc/pressure/memory
cat /proc/pressure/cpu

# cgroup v2, nếu là đúng cgroup:
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.current
```

### 29.4. Mạng và kết nối

```bash
ss -s
ss -lnt
```

Một số lệnh yêu cầu cài công cụ, quyền truy cập, hoặc không tồn tại trong container tối giản. **Đường dẫn có thể khác giữa các hệ thống**. Đừng đưa địa chỉ hoặc đường dẫn giả định vào script giám sát rồi coi dữ liệu thu được là của service thật.

### 29.5. Cách đọc `/proc/<PID>/status`

```bash
# Thay 12345 bằng PID thực cần xem nếu có quyền:
grep -E '^(Name|Pid|Threads|VmSize|VmRSS|VmHWM|VmSwap):' /proc/12345/status
```

Trên Linux, `VmSize` là kích thước ảo, `VmRSS` là resident theo thống kê, `VmHWM` là high-water RSS và `Threads` là số thread theo kernel. Những con số này **không mô tả đầy đủ mức dùng của cả container hoặc toàn dịch vụ nhiều process**.

### 29.6. Lệnh chỉ đọc cũng có chi phí

Đọc `smaps`/`smaps_rollup` liên tục cho hàng nghìn process hoặc duyệt một filesystem khổng lồ bằng `du` có thể tạo overhead. Với môi trường đang sự cố, chọn **phương pháp thu thập vừa đủ**, tránh khiến dịch vụ chậm thêm.

## 30. Windows và macOS có hệ thống tên gọi khác

Không nên chuyển nguyên bảng chỉ số Linux sang Windows/macOS rồi cho là nghĩa hoàn toàn giống nhau.

### 30.1. Windows

Các khái niệm có thể gặp:

- **Working Set / Private Working Set:** các trang vật lý theo phép đo của Windows.
- **Private Bytes / Commit Size:** bộ nhớ private committed, không phải toàn bộ resident.
- **Handles:** tài nguyên kernel được process giữ, giới hạn và loại khác FD POSIX.
- **Job Objects:** cơ chế nhóm/giới hạn/quản lý process ở Windows.
- **Page file / commit limit:** liên quan chính sách cam kết bộ nhớ.

Task Manager, Resource Monitor, Performance Monitor, Event Viewer và công cụ profiler giúp quan sát. Cần chọn **tên cột/metric đúng**, không lấy một số “Memory” mặc định để suy toàn bộ.

### 30.2. macOS

Các nguồn như Activity Monitor, `top`, `vm_stat` và profiler có thể thể hiện **memory pressure, physical footprint, compressed memory, swap, process memory** theo cách đo của nền tảng. Những từ “Memory” hoặc “footprint” không tự bằng `RSS` Linux.

### 30.3. Sự khác nhau của lỗi và quyền

Windows có error code và kiểu ngoại lệ riêng cho storage, file locks, handles và memory. POSIX errno trong ví dụ chủ yếu áp dụng cho API Unix-like. Khi viết ứng dụng đa nền tảng, cần ánh xạ **lỗi theo semantics**, không chỉ so chuỗi thông báo tiếng Anh.

## 31. Kubernetes: restart, OOMKilled và resource requests/limits

Trong Kubernetes, một container có thể được cấu hình **resource requests** và **limits** theo quy tắc nền tảng; chúng phục vụ những mục đích khác nhau.

### 31.1. Requests khác limits

| Thuật ngữ | Vai trò khái quát |
| --- | --- |
| **Resource request** | Tín hiệu năng lực cần để scheduler đặt Pod theo chính sách |
| **Resource limit** | Giới hạn tiêu thụ được thực thi bằng cơ chế runtime/OS phù hợp |
| **Usage/working set** | Số đo trong lúc thực thi, định nghĩa tùy exporter |
| **Restart count** | Số lần container được khởi động lại theo trạng thái ghi nhận |

**Request không tự là lượng tài nguyên được đặt riêng bất biến trong mọi thời điểm**, và CPU/memory limit có cơ chế vượt khác nhau: CPU thường có thể bị **throttle**; vượt memory limit có thể dẫn tới **OOM kill**.

### 31.2. OOMKilled không đồng nghĩa leak

Một process có **peak hợp lệ** cao hơn giới hạn vẫn có thể bị kill. Cần kiểm tra:

1. Peak theo workload đại diện.
2. Số worker và concurrency.
3. Memory usage phân rã theo anonymous/file/kernel.
4. Kích thước input và buffer.
5. Thời điểm và mức tăng `memory.events`.
6. Tần suất restart và ảnh hưởng tới request.

Nâng limit có thể hợp lý nếu nhu cầu peak là thật và hệ thống còn ngân sách; nhưng tăng limit cho một queue không giới hạn chỉ trì hoãn vấn đề.

### 31.3. Restart không khôi phục bộ nhớ ứng dụng đã mất

Restart có thể giải phóng tài nguyên process, nhưng **state chỉ giữ trong RAM biến mất**. Những request đã ACK thành công nhưng chưa được lưu bền vững có nguy cơ mất. Kiến trúc phải định nghĩa:

- Dữ liệu nào bắt buộc lưu bền trước ACK.
- Job nào được retry từ queue/log.
- Đâu là trạng thái có thể dựng lại.
- Làm sao tránh gửi hiệu ứng trùng sau restart.

### 31.4. Pod nhiều container

Nếu Pod có sidecar, hoặc service có nhiều worker/process, nhìn **một container/process** có thể bỏ sót phần sử dụng đáng kể. Hãy đo ở **scope phù hợp** với giới hạn đang được áp đặt và tác vụ đang thất bại.

## 32. Xây ngân sách tài nguyên trước khi mở rộng

Để dự báo, cần ước lượng **nhu cầu cơ bản + nhu cầu theo tải + headroom**.

### 32.1. Một mô hình đơn giản

\[
M_{\text{required}} \approx
M_{\text{base}} + N \times M_{\text{request,peak}}
+ M_{\text{cache}} + M_{\text{overhead}} + M_{\text{headroom}}.
\]

Trong đó:

- `M_base`: interpreter/runtime, thư viện, worker khởi động.
- `N`: số request/job thực sự chạy đồng thời.
- `M_request,peak`: bộ nhớ đỉnh **tăng thêm** mỗi request theo điều kiện đo.
- `M_cache`: cache có giới hạn.
- `M_overhead`: allocator, stack, buffers, kernel charges.
- `M_headroom`: dự phòng cho biến động và spike.

**Cảnh báo:** các thành phần trên có thể chia sẻ/đếm trùng, và peak của nhiều request có thể không độc lập. Đây là **mô hình lập ngân sách**, không phải công thức chính xác cho RSS/cgroup trong mọi trường hợp. Cần xác nhận bằng phép đo theo workload.

### 32.2. Ví dụ giả định

```text
M_base                = 120 MiB
N = 25
M_request,peak        =  6 MiB
M_cache               =  80 MiB
M_overhead            =  40 MiB
M_headroom            =  90 MiB

Budget ước lượng = 120 + 25×6 + 80 + 40 + 90
                 = 480 MiB.
```

Nếu container limit 512 MiB, ngân sách trên chỉ để hình dung **gần ngưỡng**, cần thử tải có cùng profile, đặc biệt phân bố payload lớn và nhiều worker. Không kết luận an toàn chỉ vì phép tính nhỏ hơn limit 32 MiB.

### 32.3. Có thể điều chỉnh những biến nào?

| Biến | Can thiệp |
| --- | --- |
| `M_request,peak` | Streaming, chunk, tránh copy không cần thiết |
| `N` | Semaphore, queue hữu hạn, load shedding |
| `M_cache` | LRU/TTL, giới hạn dung lượng/số phần tử |
| `M_base` | Giảm số worker/runtime không cần thiết |
| `M_overhead` | Giới hạn thread, FD, buffer, native pools |
| `M_headroom` | Dự phòng theo SLO và độ biến động thực nghiệm |

### 32.4. Little's Law để nhận diện backlog

Ở trạng thái ổn định, với phạm vi và đơn vị nhất quán:

\[
L = \lambda W,
\]

với L là số công việc trung bình trong hệ, \(\lambda\) là throughput trung bình, W là thời gian trung bình trong hệ. Quan hệ này cho thấy **thời gian chờ dài** có thể làm số request đồng thời tăng, kéo theo áp lực RAM/FD.

Nó **không** nói chỉ cần tăng concurrency thì throughput tăng vô hạn. Khi dependency đã bão hòa, concurrency cao hơn có thể chỉ làm tăng queue và độ trễ.

## 33. Case study: hệ thống nộp bài bị đầy đĩa và OOM cùng lúc

Giả sử dịch vụ nộp bài của nền tảng học tập có thiết kế ban đầu:

```text
HTTP upload 100 MiB
  -> đọc toàn bộ vào RAM
  -> ghi /tmp/submission.tmp
  -> lưu metadata vào DB
  -> gửi event "AssignmentSubmitted"
  -> trả 200
```

Khi 200 học viên nộp cùng lúc:

- Payload trong RAM lý tưởng có thể tới 20 GiB nếu mỗi request giữ 100 MiB, chưa tính bản sao.
- `/tmp` có thể là tmpfs hoặc volume nhỏ.
- Pool DB có thể bị cạn.
- Retry do timeout tạo thêm request.
- Một số file tạm có thể bị bỏ lại sau crash nếu không có cơ chế thu hồi.

### 33.1. Xác định thứ tự hứa hẹn nghiệp vụ

Không nên báo “nộp bài thành công” trước khi hệ thống có bằng chứng **bài nộp đã được nhận và lưu theo hợp đồng**.

Một thiết kế khả thi:

1. Xác thực người dùng, quyền và **giới hạn kích thước upload**.
2. Giới hạn số request upload đồng thời.
3. **Stream từng chunk** vào vùng lưu trữ có quota và lifecycle rõ.
4. Ghi checksum/metadata, xác minh đã có đủ dữ liệu.
5. Tại **điểm commit** được định nghĩa, công bố bản ghi nộp bài.
6. Ghi yêu cầu phát event bằng outbox hoặc cơ chế đáng tin phù hợp.
7. Trả trạng thái cho client theo **mức cam kết** đã đạt.
8. Dọn các file tạm chưa commit bằng chính sách cleanup/reconciliation.

Chi tiết commit giữa **object storage/file và DB** cần chiến lược phù hợp vì hai hệ không tự chia sẻ một transaction. Có thể dùng đối tượng lưu trữ tạm có trạng thái, chuyển sang “ready” sau xác minh, cùng cơ chế sửa sai khi một bước lỗi.

### 33.2. Bảng thất bại từng giai đoạn

| Bước lỗi | Rủi ro | Hành vi cần thiết |
| --- | --- | --- |
| Trước khi nhận file | Không có dữ liệu | Từ chối/đề nghị thử lại có kiểm soát |
| Đang ghi file tạm | File thiếu, disk/tmpfs đầy | Dọn tệp tạm nếu có thể, báo chưa thành công |
| Đã lưu file, DB commit thất bại | File mồ côi | Ghi dấu/cleanup sau, không báo nộp thành công |
| DB commit xong, response timeout | Client không rõ trạng thái | Tra cứu request_id / idempotency key |
| DB commit xong, publish event lỗi | Consumer khác chưa biết | Outbox + relay/retry |
| Consumer nhận trùng event | Có thể chấm bài/gửi mail lặp | Dedup/idempotency của consumer |
| Container OOM kill giữa request | Không chạy cleanup trong process | State bền vững, timeout/cleanup bên ngoài |

### 33.3. Không giải quyết bằng “thêm một nút retry”

Một retry không giới hạn khi disk đã đầy hoặc DB đang chậm có thể làm hệ thống **tắc hơn**, tạo nhiều file tạm và khiến OOM đến nhanh hơn. Retry chỉ có ích nếu:

- Nguyên nhân có thể hồi phục.
- Mỗi thao tác có idempotency.
- Có deadline/budget.
- Producer không vượt năng lực consumer.

### 33.4. Ưu tiên xử lý sự cố

Nếu hệ thống đang từ chối nộp bài:

1. **Đóng bớt đường nhận tải** để ngăn mất dữ liệu mới.
2. Kiểm tra dữ liệu nào đã được **commit/ACK**.
3. Xác định tài nguyên bị chạm thực sự (`memory.max`, disk quota, FD, DB pool).
4. Khôi phục năng lực và **xử lý các request còn trạng thái chưa rõ**.
5. Đo, đặt giới hạn và sửa nguồn gây quá tải trước khi mở hoàn toàn.

Không tùy tiện xóa file tạm khi chưa biết file nào chứa upload **đã cam kết với người dùng**.

## 34. Kiểm thử đường lỗi bằng mô phỏng, không gây cạn tài nguyên thật

Để kiểm tra chương trình phản ứng đúng khi hết đĩa, cạn FD hoặc timeout, **không cần** làm đầy ổ, tạo vô hạn process hay chiếm hết RAM. Ta có thể truyền **adapter giả** và cấu hình nó trả lỗi ở bước đã định.

### 34.1. Mô phỏng `ENOSPC` giữa hai lần ghi

```python
import errno


class FakeLimitedSink:
    """Vùng ghi giả có giới hạn byte; không chạm tới disk."""

    def __init__(self, capacity: int) -> None:
        self.capacity = capacity
        self.content = bytearray()

    def write(self, chunk: bytes) -> int:
        available = self.capacity - len(self.content)
        if available <= 0:
            raise OSError(errno.ENOSPC, "No space left (simulated)")
        count = min(len(chunk), available)
        self.content.extend(chunk[:count])
        return count


def write_all(sink, data: bytes) -> None:
    view = memoryview(data)
    offset = 0
    while offset < len(view):
        count = sink.write(view[offset:])
        if not isinstance(count, int) or count <= 0:
            raise OSError(errno.EIO, "Không có tiến triển khi ghi")
        if count > len(view) - offset:
            raise ValueError("Writer báo số byte vượt dữ liệu")
        offset += count


fake = FakeLimitedSink(capacity=3)
try:
    write_all(fake, b"abcdef")
except OSError as error:
    assert error.errno == errno.ENOSPC
else:
    raise AssertionError("Phải phát hiện hết dung lượng giả lập")

assert fake.content == b"abc"  # Đã ghi được một phần.
```

**Bài học:** một thao tác ghi có thể hoàn thành **một phần** rồi mới thất bại. Code phải xử lý điều đó. `write_all` trên chỉ cố gửi đủ bytes vào adapter; nó **không có transaction/rollback**, không thể khôi phục phần đã ghi khi exception. Đây là lý do cần thiết kế **tệp tạm + commit**, hoặc transaction thích hợp cho dữ liệu quan trọng.

### 34.2. Kiểm thử “không báo thành công giả”

```python
def save_then_ack(sink, data: bytes, acknowledgements: list[str]) -> None:
    write_all(sink, data)
    acknowledgements.append("stored")


ack: list[str] = []
sink = FakeLimitedSink(capacity=2)
try:
    save_then_ack(sink, b"12345", ack)
except OSError as error:
    assert error.errno == errno.ENOSPC
else:
    raise AssertionError("Lỗi thử nghiệm phải được báo")

assert ack == []  # Không xác nhận thành công khi ghi thiếu.
```

Hợp đồng `ack` ở đây chỉ là **dữ liệu đã được fake sink chấp nhận đủ bytes**; nó không giả vờ là đã fsync hoặc lưu bền sau mất điện. Muốn nói “đã lưu bền”, adapter thật phải công bố và kiểm chứng ngữ nghĩa commit/durability.

### 34.3. Các lỗi có thể tiêm theo cách tương tự

| Lỗi giả | Tác động mong đợi được kiểm tra |
| --- | --- |
| `ENOSPC` ở lần ghi thứ ba | Không tạo status thành công; giữ hoặc dọn bản tạm |
| `EDQUOT` | Báo quota; không retry ngay vô hạn |
| `EMFILE` khi mở tệp | Đóng tài nguyên đang sở hữu; giảm concurrency |
| Allocation adapter báo lỗi | Không giữ trạng thái chuyển tiếp dở dang |
| DB timeout sau bước commit | Xác minh request ID trước khi retry |
| HTTP 429/503 | Thực hiện backoff và dừng theo retry budget |
| Consumer bị hủy | Không ACK thành công khi chưa commit theo hợp đồng |
| Event được giao hai lần | Không tạo hiệu ứng nghiệp vụ trùng |

### 34.4. Giới hạn của mock test

Fake giúp kiểm tra **logic ứng dụng** trong tình huống được chọn; nó không chứng minh rằng kernel, filesystem, DB và message broker thật sẽ có cùng mọi hành vi khi mất điện, race hoặc OOM kill.

Đối với ứng dụng quan trọng, cần thêm:

- Integration test trên filesystem/container được **cách ly**.
- Kiểm thử crash/restart có kiểm soát.
- Kiểm tra quyền/quota/timeout thật trong môi trường thử.
- Kiểm tra cgroup throttling, pressure và giám sát.

Không triển khai thí nghiệm làm đầy tài nguyên trên host sản xuất hoặc máy dùng chung.

## 35. Runbook: khi hệ thống báo thiếu tài nguyên, bắt đầu từ đâu?

**Runbook** là chuỗi thao tác có thể lặp lại để nhận diện, giảm thiểu và giải quyết sự cố.

### 35.1. Bước 1 — Xác định triệu chứng và phạm vi

Ghi:

- Error code và lời gọi bị lỗi, không chỉ câu thông báo.
- Thời điểm, request ID, PID, container/cgroup/host.
- Người dùng nào bị ảnh hưởng, tỷ lệ lỗi và latency.
- Có restart/OOM kill không, hay request chỉ chậm?
- Thay đổi gần đây: release, input size, số worker, quota.

Không giả định **dịch vụ vừa restart** nghĩa là OOM; cần xem nguyên nhân dừng/restart của runtime và supervisor.

### 35.2. Bước 2 — Phân loại tài nguyên

```mermaid
flowchart TD
    S["Service lỗi hoặc chậm"] --> E{"Có error cụ thể?"}
    E -->|MemoryError/OOM| M["Process RSS, cgroup memory, events, pressure"]
    E -->|ENOSPC/EDQUOT| D["Mount đích, free bytes, inodes, quota"]
    E -->|EMFILE/ENFILE| F["FD count, limits, socket lifecycle"]
    E -->|EAGAIN tạo task| T["Thread/PID counts, pids limit, memory"]
    E -->|Timeout| W["CPU throttling, DB pool, I/O, network, locks"]
    E -->|Không rõ| O["Tracing, logs, metrics và trạng thái process"]
```

### 35.3. Bước 3 — Bảo toàn dữ liệu trước khi dọn

Nếu có file tạm hoặc message đang xử lý:

1. Xác định trạng thái **đã cam kết** và **chưa cam kết**.
2. Lưu metadata phục hồi nếu cần.
3. Giới hạn nhận thêm tải và giảm retry storm.
4. Không xóa bừa file, queue hoặc log đang chứa dữ liệu chưa được xử lý.
5. Chỉ làm cleanup sau khi xác minh ownership/vòng đời và khả năng dựng lại.

Trong sự cố thật, “giải phóng disk nhanh” bằng cách xóa nhầm file dữ liệu có thể tạo thiệt hại lớn hơn lỗi dung lượng ban đầu.

### 35.4. Bước 4 — Khôi phục có kiểm soát

Tùy nguyên nhân:

- **Hết đĩa:** xóa/dịch chuyển dữ liệu không còn cần theo quy trình, mở rộng storage nếu hợp lệ, sửa retention.
- **Memory OOM:** giảm concurrency/batch, sửa leak/cache, điều chỉnh giới hạn theo peak thật.
- **Hết FD:** đóng leak, giảm số kết nối, chỉnh pool/limit có căn cứ.
- **CPU bị throttle:** tối ưu CPU-bound work, điều chỉnh quota/scheduling theo năng lực.
- **DB nghẽn:** giảm concurrency/transaction hold time, phân tích query/lock.
- **Network timeout:** kiểm tra kết nối, phụ thuộc, request ID, retry có giới hạn.

### 35.5. Bước 5 — Xác nhận sự cố đã hết

Không kết luận chỉ vì một request đã thành công. Theo dõi:

- Error rate giảm và không tăng lại khi mở tải.
- Queue lag quay về mức có thể kiểm soát.
- Số retry và số job lỗi/không rõ trạng thái được giải quyết.
- Memory peak và budget còn headroom.
- FD/task count ổn định qua chu kỳ tải.
- Dung lượng/inode/quota còn dư và retention hoạt động.
- Latency p95/p99 và throughput trở lại mức mong đợi.

Sau đó ghi **root cause**, nguyên nhân lan truyền và guardrail cần bổ sung để tránh lặp lại.

## 36. Những hiểu nhầm thường gặp

| Hiểu nhầm | Vấn đề | Cách hiểu đúng |
| --- | --- | --- |
| Hết RAM luôn tạo `MemoryError` | OOM killer có thể kết thúc process | Quan sát OOM kill, cgroup và trạng thái runtime |
| VMS lớn là đang dùng đúng số đó RAM | VMS gồm vùng ảo chưa resident | Xem RSS/PSS/USS và loại mapping |
| RSS cao chắc chắn leak | Có cache, allocator, shared pages | Phân tích trend, live objects và scope |
| `gc.collect()` sẽ trả hết RAM | Allocator có thể giữ pool; native memory ngoài GC | Xác định đúng đối tượng và allocator |
| Host còn RAM thì container không OOM | Cgroup có hard limit riêng | Xem `memory.max`/`memory.events` |
| CPU chậm sẽ luôn phát exception | Có thể chỉ bị throttle hoặc chờ scheduler | Đo CPU quota/throttling/latency |
| Ổ còn byte thì luôn tạo file mới | Hết inode/quota/metadata hoặc read-only | Xem đúng filesystem, `df -i`, quota |
| `ENOSPC` là hết RAM | Thường thuộc storage/filesystem context | Xác định syscall và mount |
| Mọi lỗi ghi đều xảy ra lúc `write` | Có buffered/delayed writeback | Xử lý flush/fsync/close và cam kết |
| `write` thành công nghĩa là bền sau mất điện | Có nhiều tầng cache và thiết bị | Theo hợp đồng durability cụ thể |
| Kiểm tra `df` trước là đủ | TOCTOU, quota và race | Bắt lỗi thao tác ghi thật |
| `os.replace` là transaction mọi thứ | Chỉ áp cho namespace theo giới hạn API | Phân biệt atomic visibility, durability, nhiều file |
| Mở file không hao tài nguyên | FD/handle có limit | Dùng context manager và quản lý vòng đời |
| Tăng `ulimit -n` sửa được FD leak | Leak vẫn tăng cho tới limit mới | Sửa lifecycle |
| Thêm thread luôn nhanh hơn | Tốn stack, PID, scheduler, lock | Giới hạn và đo concurrency |
| Queue giới hạn 100 thì toàn hệ chỉ giữ 100 job | Còn task đang chờ put và request chưa đưa vào queue | Giới hạn tổng pipeline |
| Tăng connection pool luôn giúp DB | DB có thể nghẽn hơn | Đo DB throughput, locks và wait time |
| Timeout chứng minh server chưa thực thi | Response có thể mất sau commit | Kiểm tra trạng thái/idempotency |
| Retry càng nhiều càng chắc thành công | Retry storm và hiệu ứng trùng | Deadline, backoff, jitter, reconciliation |
| Container restart khôi phục công việc | State in-memory bị mất | Persist, queue/replay, dedup |
| Đồ thị hiện tại thấp là không có peak | Sampling có thể bỏ qua spike | Đo high-water và peak theo scope |
| Một error code luôn chỉ ra một nguyên nhân | Ngữ cảnh và API khác nhau | Dùng log, metric và đường gọi |
| Tất cả lỗi tài nguyên là lỗi kernel | Có quota/pool/cache và policy ở ứng dụng/DB | Xác định tầng chịu trách nhiệm |

## 37. Bài tập vận dụng có đáp án

### Bài 1 — Phạm vi giới hạn

**Đề:** Host còn 8 GiB RAM có thể cấp, nhưng container bị OOM kill ở memory limit 512 MiB. Có mâu thuẫn không?

**Đáp án:** **Không.** Cgroup/container có giới hạn riêng. Phải xem mức charge và events của đúng cgroup, không lấy RAM khả dụng của host để phủ nhận OOM trong container.

### Bài 2 — VMS và RSS

**Đề:** VMS=4 GiB, RSS=120 MiB. Có thể kết luận 4 GiB RAM đang bị chiếm không?

**Đáp án:** Không. VMS bao gồm vùng địa chỉ ảo chưa resident; RSS mới gần với trang resident của process ở thời điểm đo, nhưng có thể bao gồm trang shared.

### Bài 3 — RSS không giảm

**Đề:** `del big_list; gc.collect()`, lượng object sống giảm nhưng RSS vẫn cao. Có chứng minh leak không?

**Đáp án:** **Không.** Allocator có thể giữ pool, fragmentations và một số trang vẫn resident. Cần đo live objects, USS/PSS, native memory và xu hướng nhiều chu kỳ.

### Bài 4 — Peak vs current

**Đề:** RAM process lần lượt 100, 900, 150 MiB, nhưng dashboard chỉ lấy mẫu đầu/cuối. Điều gì bị bỏ sót?

**Đáp án:** Đỉnh **900 MiB** có thể không được quan sát; một container limit 512 MiB có thể thất bại ngay trong spike. Phải có phép đo peak phù hợp.

### Bài 5 — Allocation failure

**Đề:** Vì sao bắt `MemoryError` không bảo vệ đầy đủ process trước OOM?

**Đáp án:** Kernel có thể kill process không cho Python chạy handler, cấp phát có thể thất bại sau khi một phần trạng thái đã đổi, và runtime/native library có cơ chế lỗi khác.

### Bài 6 — Cgroup high và max

**Đề:** Service chậm khi `memory.current` vượt `memory.high` nhưng chưa tới `memory.max`. Có chắc bị OOM kill chưa?

**Đáp án:** Không. `memory.high` có thể gây reclaim/throttling; cần xem PSI, latency, events và trạng thái process. `memory.max` là giới hạn cứng có cơ chế khác.

### Bài 7 — Free space

**Đề:** `df -h` còn 20 GiB nhưng tạo file mới trả `ENOSPC`. Nêu ba nguyên nhân khả dĩ.

**Đáp án:** Hết inode/metadata; ghi vào mount khác với mount vừa đo; giới hạn/quota hoặc reserved space. Cần kiểm tra `df -i`, mount đích và quota/policy.

### Bài 8 — Quota

**Đề:** Một user nhận `EDQUOT` khi ghi file dù filesystem chung vẫn còn dung lượng. Có nên tăng RAM của process không?

**Đáp án:** **Không.** Đây là hạn mức storage theo user/group/project; cần điều chỉnh usage/quota hoặc vị trí lưu trữ theo chính sách.

### Bài 9 — Read-only filesystem

**Đề:** Viết file nhận `EROFS`. Có nên retry mỗi 10 ms để chờ disk tự có chỗ?

**Đáp án:** Không phù hợp nếu filesystem vẫn read-only. Cần xác định mount/policy và xử lý cấu hình; retry dồn dập không sửa được quyền ghi.

### Bài 10 — Partial write

**Đề:** Adapter ghi 5 trong 10 byte rồi `ENOSPC`. Sau khi handler catch lỗi, có thể nói không byte nào được ghi không?

**Đáp án:** **Không.** Ghi đã có **tác động một phần**. Cần cơ chế file tạm/transaction hoặc xử lý rollback cụ thể, không coi exception tự hoàn tác.

### Bài 11 — Atomic replacement

**Đề:** Tại sao ghi file tạm rồi `os.replace` thường an toàn hơn truncate trực tiếp file cấu hình?

**Đáp án:** Nếu ghi tệp tạm thất bại trước replace, bản cũ thường không bị truncate. Nhưng atomic replace trong phạm vi filesystem **không đồng nghĩa durability sau mất điện**, không bảo đảm transaction nhiều file và có thể cần fsync thư mục.

### Bài 12 — Kiểm tra trước ghi

**Đề:** Vì sao `df` báo còn 1 GiB không chứng minh ghi file 900 MiB sẽ thành công?

**Đáp án:** Quota, metadata, reserved space, concurrent writers và delayed allocation có thể ảnh hưởng. **TOCTOU:** trạng thái đổi giữa lúc kiểm tra và ghi.

### Bài 13 — File descriptor

**Đề:** Process có `RLIMIT_NOFILE` là 1.024 và đã mở gần hết FD. Mở file mới lỗi `EMFILE`, dù RAM và disk còn nhiều. Giải pháp?

**Đáp án:** Đóng các FD không còn cần, sửa leak, quản lý pool/concurrency. Nâng limit chỉ nếu có căn cứ và chính sách cho phép, không thay sửa vòng đời.

### Bài 14 — Hết task

**Đề:** Một container có `pids.max=256`, ứng dụng tạo thêm thread bị lỗi dù CPU còn rảnh. Có thể vì sao?

**Đáp án:** Task/thread có thể bị tính vào giới hạn PID của cgroup; số process/thread hiện hành đã đạt quota, hoặc có giới hạn khác. CPU nhàn rỗi không phủ nhận lỗi task count.

### Bài 15 — CPU throttling

**Đề:** Service có request latency tăng nhưng không có exception; cgroup `cpu.stat` cho thấy thời gian throttled tăng. Điều đó gợi ý gì?

**Đáp án:** Workload có thể đang **chạm CPU quota**, phải chờ lịch CPU. Cần đối chiếu CPU time, request rate và quota, tối ưu workload hoặc điều chỉnh tài nguyên phù hợp.

### Bài 16 — Disk throughput

**Đề:** Filesystem còn 1 TB nhưng request ghi DB chậm. Có chắc cần thêm dung lượng ổ?

**Đáp án:** Không. Có thể do **IOPS, latency, queue depth, locks, fsync hoặc truy vấn**. Phải đo hiệu năng I/O, không chỉ capacity.

### Bài 17 — Port exhaustion

**Đề:** Client tạo hàng nghìn kết nối TCP rất ngắn, gặp lỗi cấp địa chỉ/cổng tạm. Nêu hai cách giảm áp lực.

**Đáp án:** Tái sử dụng kết nối/connection pool với keep-alive và giới hạn tốc độ/concurrency. Cần xem ephemeral port range, TIME_WAIT và cơ chế OS trước khi đổi cấu hình.

### Bài 18 — DB pool

**Đề:** DB pool tối đa 20 connection, 100 request cùng truy vấn lâu. Nâng pool lên 500 có chắc cải thiện?

**Đáp án:** Không. DB có thể không chịu nổi số connection/truy vấn song song; cần đo pool wait, query, lock và throughput, giới hạn request và cải thiện transaction.

### Bài 19 — Queue backlog

**Đề:** Producer 2.000 job/s, consumer 1.500 job/s trong 60 giây. Giả sử không có drop/retry, backlog tăng bao nhiêu?

**Đáp án:** `(2.000−1.500)×60 = 30.000 job`. Queue hữu hạn sẽ chạm giới hạn và cần backpressure/reject phù hợp.

### Bài 20 — Queue và task chờ

**Đề:** Có `asyncio.Queue(maxsize=100)` nhưng ứng dụng tạo 1 triệu task `put` đang chờ. Bộ nhớ hệ thống chắc chắn bị giới hạn chỉ bởi 100 phần tử không?

**Đáp án:** **Không.** Mỗi task chờ cũng tiêu thụ bộ nhớ. Cần giới hạn producer, số request được nhận và backlog toàn pipeline.

### Bài 21 — Retry sai

**Đề:** Ghi file trả `ENOSPC`, một worker retry liên tục không chờ. Vì sao nguy hiểm?

**Đáp án:** Tạo tải không giúp khôi phục dung lượng, có thể làm nghẽn log/CPU và che sự cố. Cần báo lỗi, khắc phục storage hoặc chuyển luồng công việc theo policy.

### Bài 22 — Timeout sau commit

**Đề:** Server DB commit xong nhưng client timeout trước response. Client retry request “tạo lượt nộp”. Rủi ro gì?

**Đáp án:** Tạo **bản ghi/hiệu ứng trùng**. Cần request ID/idempotency key, ràng buộc nhất quán và tra cứu trạng thái trước/tại retry.

### Bài 23 — Outbox

**Đề:** Relay publish event thành công nhưng crash trước khi ghi nhận đã gửi. Nó có thể publish lại không?

**Đáp án:** **Có.** Outbox giúp bảo toàn ý định phát khi commit, nhưng consumer vẫn cần idempotency để xử lý event có thể bị giao lại.

### Bài 24 — Cancellation

**Đề:** Coroutine bị hủy ngay sau khi gửi lệnh thanh toán tới dịch vụ khác. Có thể khẳng định giao dịch chưa thực hiện không?

**Đáp án:** Không. Cancellation local không tự hủy thao tác remote đã gửi. Cần idempotency, truy vấn trạng thái hoặc cơ chế reconciliation.

### Bài 25 — Resource budget

**Đề:** `M_base=100 MiB`, 20 request × 5 MiB/request, cache 70 MiB, overhead 40 MiB, headroom 90 MiB. Budget ước lượng?

**Đáp án:** `100 + 20×5 + 70 + 40 + 90 = 400 MiB`. Đây là **mô hình** cần xác thực với peak cgroup và shared memory thực tế, không là số đo.

### Bài 26 — Giữ dữ liệu đã cam kết

**Đề:** Upload file thành công vào storage nhưng DB transaction thất bại. Có nên gửi event `AssignmentSubmitted` và trả “thành công” không?

**Đáp án:** Không nếu hợp đồng yêu cầu bản ghi DB đã commit. Cần dọn/đánh dấu đối tượng mồ côi, retry/reconciliation thích hợp, và chỉ phát event nghiệp vụ theo điểm commit thực.

### Bài 27 — Observability

**Đề:** Dashboard RSS lấy mẫu mỗi 30 giây, container OOM vì spike trong 100 ms. Cần thêm dữ liệu gì?

**Đáp án:** Peak cgroup/process, `memory.events`, thời điểm OOM kill, workload/payload, phân rã memory.stat và độ phân giải đo phù hợp. **Sample hiện tại** không đủ phủ nhận spike.

### Bài 28 — Windows Private Bytes

**Đề:** Windows báo Private Bytes 600 MiB, Private Working Set 200 MiB. Có mâu thuẫn không?

**Đáp án:** Không. Committed private virtual memory và private resident working set là **hai đại lượng khác nhau** theo Windows.

### Bài 29 — Dọn trước khi phân tích

**Đề:** Ổ gần đầy, kỹ sư định xóa mọi file tạm của service nộp bài. Rủi ro?

**Đáp án:** Một số file tạm có thể chứa upload đã được cam kết hoặc đang cần phục hồi; xóa không kiểm tra có thể gây **mất dữ liệu**. Phải phân loại ownership, trạng thái commit và chính sách retention trước khi dọn.

### Bài 30 — Thiết kế phục hồi

**Đề:** Một service thường bị kill khi queue lên cao. Nêu ít nhất bốn biện pháp hệ thống thay vì chỉ tăng RAM.

**Đáp án:** Giới hạn concurrency và queue, backpressure/reject sớm, streaming/batch nhỏ, phân tích consumer/dependency chậm, idempotency/retry budget, cache có giới hạn, lưu bền request được ACK và đo peak/pressure.

## 38. Checklist vận hành và thiết kế

1. **Scope:** lỗi thuộc request, PID, user, cgroup, filesystem, host hay dịch vụ ngoài?
2. **Resource:** đang thiếu RAM, địa chỉ ảo, CPU, FD, PID, storage bytes, inode, quota, socket hay DB connection?
3. **Limit:** soft limit, hard limit, cgroup max, pool size hay policy?
4. **Metric:** current, peak, counter, rate hay latency?
5. **Đơn vị:** byte, KiB, MiB, MB, pages, file count, CPU time?
6. **Shared resources:** có đếm trùng RSS/shared memory hoặc bỏ sót worker không?
7. **Memory:** phân biệt heap, native, RSS, cgroup và swap?
8. **Disk:** đã xem đúng mount, free bytes, inodes, quota và read-only state?
9. **FD/tasks:** có leak handle, thread, process hoặc task chờ không?
10. **CPU:** bận tính toán hay bị quota throttle, blocked trên I/O/lock?
11. **I/O:** hết capacity hay nghẽn throughput/latency/IOPS?
12. **Network:** timeout, reset, refused, port range hay buffer?
13. **DB:** pool, lock, query plan, transaction lifetime hay I/O?
14. **Input limits:** một request có thể giữ bao nhiêu byte/bản ghi?
15. **Concurrency:** tổng request/task/queue/in-flight có giới hạn không?
16. **Partial effects:** thao tác lỗi có thể đã ghi một phần hay commit từ xa?
17. **ACK:** chỉ báo thành công sau điểm cam kết đúng hợp đồng?
18. **Retry:** idempotent, deadline, exponential backoff và jitter?
19. **Durability:** dữ liệu cần tồn tại sau crash đã được lưu theo cơ chế phù hợp?
20. **Cleanup:** tài nguyên tạm nào có thể dọn, ai sở hữu?
21. **Security:** quyền tài khoản, sandbox, quota và ranh giới tin cậy?
22. **Observability:** request ID, metrics, logs và counters lỗi đủ để điều tra?
23. **Testing:** có tiêm lỗi/timeout một cách an toàn không?
24. **Recovery:** restart có khôi phục công việc cần thiết và tránh trùng không?
25. **Verification:** sau khi sửa, đã đo lại peak, latency và error rate theo tải thật chưa?

### Bảng tra cứu ngắn: lỗi → kiểm tra đầu tiên

| Triệu chứng | Kiểm tra trước |
| --- | --- |
| `MemoryError` | Kích thước yêu cầu, allocator/runtime, giới hạn memory/address space |
| OOMKilled | Cgroup `memory.max`, `memory.peak`, `memory.events`, số worker |
| `ENOSPC` | Filesystem đích, `df -h`, `df -i`, metadata/quota |
| `EDQUOT` | Quota user/group/project/volume |
| `EROFS` | Mount đang read-only, policy và trạng thái filesystem |
| `EMFILE` | FD count vs process soft/hard limit, leak socket/file |
| `ENFILE` | Tài nguyên bảng file mức hệ thống theo OS |
| Tạo thread/process thất bại | `pids.max`, task limits, stack/virtual memory |
| CPU chậm nhưng không lỗi | CPU quota/stat, wait state, profiling |
| Ghi disk chậm | Latency/IOPS, fsync, filesystem, DB locks |
| Socket không tạo kết nối | Errno, cổng/địa chỉ, FD limit, network policy |
| Pool DB timeout | Pool wait, active connections, transaction/lock |
| Queue backlog tăng | Producer rate, consumer rate, capacity, retry |
| Client timeout sau gửi | Tìm trạng thái commit, idempotency/reconciliation |

## 39. Kết luận

**Giới hạn tài nguyên** không chỉ là số RAM hoặc dung lượng ổ đĩa. Mỗi chương trình còn dùng CPU time, địa chỉ ảo, process/thread, file descriptor, socket, cổng mạng, bộ đệm, inode, connection pool và hàng đợi. Giới hạn có thể nằm ở **process, user, cgroup/container, filesystem, host hoặc một dịch vụ từ xa**. Vì vậy, một request thất bại dù máy “vẫn còn tài nguyên” là tình huống có thể hoàn toàn hợp lý khi **một giới hạn hẹp hơn** đã bị chạm.

**Cạn bộ nhớ** có thể biểu hiện bằng allocation failure, memory pressure, swap/thrashing hoặc **OOM kill không có ngoại lệ ở ứng dụng**. **Cạn dung lượng** có thể là hết byte, inode, quota, giới hạn kích thước file hoặc chỉ là filesystem read-only. Các dạng thất bại khác như **hết FD/task, CPU throttling, nghẽn I/O, cạn socket/connection và queue tăng vô hạn** có thể kéo theo nhau, khiến triệu chứng cuối cùng không phản ánh nguyên nhân gốc ban đầu.

Thiết kế có khả năng phục hồi đòi hỏi **giới hạn tài nguyên trước khi cấp phát, quản lý vòng đời, streaming, concurrency budget, backpressure, error handling rõ ràng, điểm commit bền vững, idempotency và retry có giới hạn**. Khi đo, phải ghi rõ **metric, phạm vi, đơn vị, current/peak và độ phân giải thời gian**, rồi đối chiếu với hậu quả thực tế như latency, error rate và dữ liệu bị ảnh hưởng. Những nguyên tắc này nối trực tiếp tư duy về thuật toán và cấu trúc dữ liệu với thực tế vận hành của hệ điều hành, mạng và cơ sở dữ liệu: **một chương trình đúng không chỉ cho kết quả đúng khi còn tài nguyên, mà còn cần thất bại có kiểm soát và bảo toàn những cam kết đã đưa ra khi tài nguyên không còn đủ.**

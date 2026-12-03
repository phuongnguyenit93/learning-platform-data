# Bộ đệm CPU và tính nhất quán giữa các bản sao dữ liệu

## 1. Vì sao một dữ liệu có thể có nhiều bản sao?

CPU hiện đại có thể thực thi lệnh nhanh hơn rất nhiều so với thời gian truy cập RAM. Để giảm khoảng cách này, hệ thống dùng nhiều tầng **cache (bộ đệm)**. Một core có thể giữ bản sao của dữ liệu trong cache riêng; các core khác cũng có thể giữ bản sao của cùng vùng nhớ. RAM vẫn là nơi lưu trữ chính theo mô hình bộ nhớ của hệ thống, nhưng các bản sao trong cache giúp CPU đọc và ghi nhanh hơn.

Khi nhiều core cùng truy cập một địa chỉ, hệ thống phải bảo đảm chúng không sử dụng những bản sao mâu thuẫn theo cách phá vỡ tính đúng đắn của chương trình. Cơ chế phần cứng thực hiện việc phối hợp các bản sao cache được gọi là **cache coherence (tính nhất quán bộ đệm)**. Tuy nhiên, cache coherence không tự giải quyết mọi vấn đề về thứ tự đọc/ghi giữa các luồng; đó còn là vấn đề của **memory consistency model (mô hình nhất quán bộ nhớ)** và các cơ chế đồng bộ của phần mềm.

Bài học thuộc chương **Mô hình bộ nhớ** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Trọng tâm là hiểu vì sao có nhiều bản sao dữ liệu, cache coherence duy trì chúng như thế nào, và vì sao lập trình đa luồng vẫn cần atomic operation, lock hoặc memory barrier.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **CPU cache** | Bộ nhớ nhỏ, nhanh, lưu bản sao dữ liệu/lệnh gần core |
| **Cache line** | Đơn vị dữ liệu thường được cache nạp, ghi nhận và phối hợp nhất quán |
| **Cache coherence** | Quy tắc phối hợp các bản sao của cùng vị trí bộ nhớ giữa các cache |
| **Coherence protocol** | Giao thức trạng thái/thông điệp để các cache phối hợp đọc và ghi |
| **Memory consistency/ordering** | Quy tắc xác định thứ tự mà các thao tác bộ nhớ có thể được quan sát giữa các core |
| **Store buffer** | Bộ đệm giữ các thao tác ghi trước khi chúng được truyền/hoàn tất ở các tầng bộ nhớ tiếp theo |
| **Invalidation** | Đánh dấu một bản sao cache không còn hợp lệ để lần đọc sau phải lấy dữ liệu mới |
| **False sharing** | Hai core sửa dữ liệu logic khác nhau nhưng dữ liệu nằm trên cùng cache line, gây phối hợp cache không cần thiết |

**Cache coherence và memory consistency có liên quan nhưng là hai vấn đề khác nhau.** Coherence tập trung vào các bản sao của cùng một vị trí hoặc cache line; consistency/ordering quy định thứ tự quan sát giữa nhiều thao tác trên các vị trí khác nhau.

## 2. Từ RAM tới các tầng CPU cache

### 2.1. Vì sao cần cache?

Nếu mỗi lệnh load phải đi tới RAM, CPU có thể phải chờ rất lâu so với tốc độ thực thi của core. Cache giữ dữ liệu có khả năng được dùng lại gần CPU:

- **L1 cache:** thường nhỏ và rất nhanh, thường tách thành cache lệnh và cache dữ liệu.
- **L2 cache:** thường lớn hơn L1 và có độ trễ cao hơn.
- **L3/Last-Level Cache (LLC):** thường lớn hơn và có thể được nhiều core chia sẻ, tùy thiết kế CPU.
- **RAM:** dung lượng lớn hơn nhiều nhưng có độ trễ cao hơn cache.

~~~mermaid
flowchart TD
    C["CPU core"] --> L1["L1 cache"]
    L1 --> L2["L2 cache"]
    L2 --> L3["L3 / LLC"]
    L3 --> R["Main memory (RAM)"]
~~~

Sơ đồ là mô hình khái quát. Một số CPU có cấu trúc cache khác, L2 hoặc L3 có thể được chia sẻ theo nhóm core, và đường truy cập thực tế còn có interconnect, memory controller, NUMA node cùng các cơ chế prefetch.

### 2.2. Cache line là đơn vị phối hợp quan trọng

CPU cache thường không nạp riêng từng byte được yêu cầu. Nó nạp một khối liên tiếp gọi là **cache line**. Kích thước thường gặp trên nhiều CPU hiện đại là 64 byte, nhưng kích thước thực tế phụ thuộc kiến trúc.

Ví dụ, nếu chương trình đọc một byte ở địa chỉ `0x1008`, cache có thể nạp cả cache line chứa địa chỉ đó. Các byte lân cận cũng có sẵn để truy cập nhanh nếu chương trình dùng chúng.

~~~text
Một cache line 64 byte (minh họa):
+---------------------------------------------------------------+
| byte 0 | byte 1 | byte 2 | ... | byte 62 | byte 63             |
+---------------------------------------------------------------+
^
Địa chỉ đầu cache line
~~~

Coherence thường được quản lý ở granularity của cache line. Vì vậy, hai biến riêng biệt nhưng nằm cùng một line vẫn có thể ảnh hưởng tới nhau khi các core ghi chúng.

### 2.3. Cache riêng và cache chia sẻ

Một hệ thống đa core có thể có cache riêng cho từng core và một tầng cache chia sẻ:

~~~mermaid
flowchart TD
    subgraph C0["Core 0"]
        A0["L1 / L2 cache"]
    end
    subgraph C1["Core 1"]
        A1["L1 / L2 cache"]
    end
    subgraph C2["Core 2"]
        A2["L1 / L2 cache"]
    end
    A0 --> LLC["Shared LLC (nếu có)"]
    A1 --> LLC
    A2 --> LLC
    LLC --> RAM["Memory controller / RAM"]
~~~

Nếu Core 0 và Core 1 cùng đọc một biến, cả hai có thể giữ bản sao trong cache riêng. Nếu Core 0 ghi biến đó, hệ thống cần phối hợp để Core 1 không tiếp tục đọc bản sao cũ như thể nó vẫn hợp lệ.

## 3. Cache coherence giải quyết vấn đề gì?

### 3.1. Tình huống hai core cùng giữ một bản sao

Giả sử biến `counter` có giá trị 10 trong RAM. Core 0 đọc nó vào cache riêng; Core 1 cũng đọc cùng địa chỉ vào cache của mình:

~~~text
RAM:       counter = 10
Core 0:    cache copy counter = 10
Core 1:    cache copy counter = 10
~~~

Sau đó Core 0 ghi `counter = 11`. Nếu Core 1 tiếp tục đọc bản sao 10 mà không có cơ chế phối hợp, nó có thể quan sát giá trị cũ trong khi hệ thống đã chấp nhận ghi mới.

Cache coherence dùng giao thức để phối hợp quyền sở hữu và trạng thái của các cache line. Một cách phổ biến là khi một core muốn ghi, các bản sao khác bị invalidated hoặc phải nhường quyền theo giao thức. Core ghi có quyền sở hữu phù hợp; core khác phải lấy bản sao hợp lệ trước khi đọc lại.

### 3.2. Coherence không nhất thiết cập nhật đồng thời mọi cache

Một hiểu lầm phổ biến là khi Core 0 ghi, phần cứng phải lập tức ghi giá trị mới vào tất cả cache và RAM. Thực tế, giao thức có thể **invalidate** bản sao của core khác. Khi core đó đọc lại, nó yêu cầu dữ liệu mới từ cache đang giữ quyền sở hữu, cache chia sẻ hoặc tầng bộ nhớ phù hợp.

Điều cần bảo đảm là các core không tiếp tục sử dụng bản sao đã bị đánh dấu không hợp lệ như một bản sao cache hợp lệ. Cách truyền dữ liệu và thời điểm ghi về RAM phụ thuộc giao thức, chính sách write-back/write-through và kiến trúc.

### 3.3. Coherence thường xét theo từng cache line

Giao thức không nhất thiết theo dõi từng biến ở cấp ngôn ngữ. Nếu hai biến `x` và `y` nằm trên cùng cache line, việc ghi `x` có thể làm bản sao line ở core khác bị invalidate dù core đó chỉ đang dùng `y`.

Đây là nguyên nhân phần cứng phối hợp nhiều hơn mức mà logic chương trình cần; hiện tượng đó liên quan tới false sharing ở phần sau.

## 4. Giao thức coherence: ý tưởng trạng thái cache line

Một cách triển khai phổ biến là gắn trạng thái cho mỗi cache line. Trạng thái cho biết line đang sạch hay đã sửa, có thể chia sẻ hay đang được một cache giữ quyền ghi độc quyền.

### 4.1. MESI: Modified, Exclusive, Shared, Invalid

**MESI** là một giao thức coherence kinh điển. Bốn trạng thái cơ bản:

| Trạng thái | Ý nghĩa khái quát |
|---|---|
| **M – Modified** | Cache đang giữ bản sao đã sửa; bản sao này có thể khác dữ liệu ở tầng bộ nhớ thấp hơn và cache có trách nhiệm ghi dữ liệu mới khi cần |
| **E – Exclusive** | Cache giữ bản sao sạch và độc quyền; chưa có cache khác giữ bản sao chia sẻ theo trạng thái giao thức |
| **S – Shared** | Nhiều cache có thể giữ bản sao sạch của cùng line |
| **I – Invalid** | Bản sao trong cache không hợp lệ, không được dùng để đáp ứng truy cập như dữ liệu hiện hành |

Đây là cách giải thích khái quát. CPU hiện đại có thể dùng biến thể như MESIF, MOESI hoặc giao thức riêng; còn có trạng thái tạm thời và chi tiết chuyển trạng thái phức tạp hơn bốn trạng thái cơ bản.

### 4.2. Đọc một cache line

Nếu core không có line trong cache, nó yêu cầu line từ hệ thống cache/bộ nhớ. Nếu không có core nào đang giữ quyền sửa độc quyền, line có thể được đưa vào trạng thái Shared hoặc Exclusive tùy việc có bản sao ở nơi khác hay không.

### 4.3. Ghi một cache line

Để ghi, core cần quyền phù hợp. Nếu line đang Shared, core có thể gửi yêu cầu nâng quyền, khiến các bản sao ở core khác bị invalidate. Sau khi có quyền ghi, core thực hiện store và line có thể chuyển sang Modified.

~~~mermaid
stateDiagram-v2
    [*] --> I
    I --> E: Read miss, không có bản sao khác
    I --> S: Read miss, có bản sao khác
    E --> M: Ghi
    E --> S: Có core khác đọc
    S --> I: Core khác lấy quyền ghi
    S --> M: Upgrade quyền, invalidate bản sao khác
    M --> S: Downgrade / chia sẻ theo giao thức
    M --> I: Bản sao bị thay thế hoặc nhường quyền
~~~

Sơ đồ chỉ minh họa một số chuyển trạng thái, không phải bảng chuyển đầy đủ của mọi giao thức MESI. Các thao tác thực tế có thể gồm request, response, acknowledgment và trạng thái transient.

### 4.4. Invalidation và update

Hai cách phối hợp khái quát:

- **Invalidate-based protocol:** khi một core muốn ghi, các bản sao khác bị đánh dấu không hợp lệ. Khi cần đọc lại, core đó lấy dữ liệu mới.
- **Update-based protocol:** một số giao thức có thể gửi giá trị mới tới các cache đang chia sẻ thay vì chỉ invalidate.

Invalidate-based thường phù hợp với nhiều workload vì một core có thể ghi nhiều lần liên tiếp mà không cần gửi dữ liệu mới tới mọi reader sau mỗi store. Nhưng reader sau đó sẽ phải lấy lại line nếu cần.

## 5. Snooping và directory-based coherence

### 5.1. Snooping protocol

Trong hệ thống dùng **snooping**, cache theo dõi các giao dịch trên bus/interconnect dùng chung. Khi một core phát yêu cầu đọc hoặc lấy quyền ghi, các cache khác quan sát giao dịch và cập nhật trạng thái line của mình theo giao thức.

Ưu điểm là mô hình tương đối trực tiếp khi số core và cấu trúc interconnect phù hợp. Hạn chế là broadcast/traffic theo dõi có thể trở nên tốn kém khi hệ thống mở rộng.

### 5.2. Directory-based protocol

Trong hệ thống nhiều core hoặc nhiều socket, **directory** có thể lưu thông tin cache nào đang giữ một line hoặc quyền sở hữu hiện tại. Khi core muốn ghi, directory gửi yêu cầu invalidate tới các cache liên quan thay vì broadcast tới toàn bộ hệ thống.

~~~mermaid
flowchart TD
    C0["Core 0 cache"] --> D["Coherence directory"]
    C1["Core 1 cache"] --> D
    C2["Core 2 cache"] --> D
    C3["Core 3 cache"] --> D
    D --> M["Memory / shared fabric"]
    C0 -. "request write" .-> D
    D -. "invalidate sharers" .-> C1
    D -. "invalidate sharers" .-> C2
~~~

Directory giảm nhu cầu broadcast trong một số topology, nhưng cần lưu và quản lý metadata, đồng thời có chi phí truyền thông giữa các node.

### 5.3. Coherence traffic

Khi nhiều core liên tục đọc/ghi cùng cache line, hệ thống có thể phát sinh nhiều giao dịch:

- Request lấy quyền ghi.
- Invalidation tới cache đang chia sẻ.
- Acknowledgment xác nhận quyền đã được thu hồi.
- Chuyển dữ liệu giữa cache hoặc node.
- Writeback khi line Modified bị thay thế hoặc cần chuyển quyền.

Một chương trình có thể sử dụng ít RAM nhưng vẫn chậm do coherence traffic và tranh chấp quyền sở hữu cache line.

## 6. Write-through và write-back là chính sách ghi, không phải giao thức coherence

Hai khái niệm thường bị nhầm:

- **Write-through:** khi ghi cache, dữ liệu được truyền tiếp tới tầng cache/bộ nhớ thấp hơn theo chính sách.
- **Write-back:** cache giữ line đã sửa ở trạng thái dirty/Modified và chỉ ghi dữ liệu xuống tầng thấp hơn khi cần, chẳng hạn khi eviction hoặc chuyển quyền.

Đây là chính sách ghi của tầng cache. **Cache coherence** là cơ chế bảo đảm các bản sao giữa cache không mâu thuẫn theo quy tắc giao thức. Hai khía cạnh có thể phối hợp nhưng không phải một khái niệm.

Trong nhiều CPU hiện đại, cache data thường dùng write-back; nhưng chi tiết phụ thuộc tầng cache và kiến trúc. Việc một store đã hoàn tất ở góc nhìn lệnh CPU không nhất thiết có nghĩa dữ liệu đã được ghi ngay vào RAM.

## 7. Store buffer và thời điểm ghi trở nên quan sát được

### 7.1. Vì sao CPU dùng store buffer?

Khi một core thực hiện store, nó có thể chưa thể ngay lập tức lấy quyền ghi hoặc hoàn tất mọi giao dịch cache. **Store buffer** cho phép core ghi nhận thao tác store và tiếp tục một phần công việc trong khi dữ liệu đang được truyền tới cache/coherence subsystem.

Store buffer giúp giảm thời gian core phải chờ, nhưng tạo ra một khoảng thời gian mà thao tác ghi đã được thực hiện cục bộ theo đường đi của core nhưng chưa nhất thiết được các core khác quan sát theo cùng thứ tự.

### 7.2. Store-to-load forwarding

Nếu cùng core ghi một địa chỉ rồi đọc lại địa chỉ đó trước khi store buffer được drain, CPU có thể chuyển giá trị từ store buffer cho load thay vì chờ dữ liệu đi hết các tầng cache. Cơ chế này gọi là **store-to-load forwarding**.

Nó giúp thực thi nhanh hơn, nhưng cũng cho thấy thứ tự mà một core tự quan sát không nhất thiết giống cách các core khác quan sát mọi thao tác tại cùng thời điểm.

### 7.3. Coherence không đồng nghĩa mọi store được công bố ngay

Coherence bảo đảm các bản sao của cùng một vị trí được phối hợp theo một thứ tự nhất quán. Nó không nhất thiết yêu cầu mọi store lập tức được tất cả core nhìn thấy tại đúng thời điểm lệnh store được phát ra. Store buffer, cache hierarchy và memory ordering cùng quyết định khi nào thao tác được công bố và những thao tác khác có thể quan sát theo thứ tự nào.

## 8. Cache coherence khác memory consistency như thế nào?

### 8.1. Coherence: thứ tự đối với cùng một vị trí

Cache coherence thường bảo đảm các core có một cách nhất quán để quan sát các lần ghi vào cùng một cache line/vị trí bộ nhớ. Ví dụ, nếu hai core ghi cùng biến theo một thứ tự được giao thức chấp nhận, các lần đọc tiếp theo không được tùy tiện quan sát một chuỗi giá trị mâu thuẫn với thứ tự coherence đó.

### 8.2. Consistency/ordering: thứ tự giữa nhiều vị trí

Memory consistency model trả lời câu hỏi rộng hơn: nếu một thread ghi `data` rồi ghi `ready`, thread khác đọc `ready` rồi đọc `data`, liệu thread thứ hai có chắc chắn thấy dữ liệu mới không?

~~~text
Thread A:
    data = 42
    ready = 1

Thread B:
    if ready == 1:
        print(data)
~~~

Nếu các thao tác là truy cập thường và không có synchronization phù hợp, CPU/compiler/runtime có thể cho phép một số thứ tự quan sát khác với thứ tự trực giác của mã nguồn, tùy memory model. Thread B có thể thấy `ready == 1` nhưng chưa có bảo đảm rằng nó quan sát `data == 42` theo hợp đồng của mô hình bộ nhớ.

Cache coherence trên từng vị trí không tự tạo quan hệ **happens-before** giữa hai biến `ready` và `data`. Cần atomic operation với ordering phù hợp, lock hoặc primitive đồng bộ khác.

### 8.3. Ví dụ: hai biến và thứ tự quan sát

~~~mermaid
sequenceDiagram
    participant A as Core / Thread A
    participant B as Core / Thread B
    A->>A: Store data = 42
    A->>A: Store ready = 1
    B->>B: Load ready
    B->>B: Load data
    Note over A,B: Cần synchronization để bảo đảm thứ tự công bố và quan sát
~~~

Sơ đồ biểu diễn thứ tự trong mã nguồn, không khẳng định mọi memory model đều quan sát đúng theo thứ tự đó nếu thiếu đồng bộ.

### 8.4. So sánh ngắn gọn

| Câu hỏi | Cache coherence | Memory consistency |
|---|---|---|
| Trọng tâm | Các bản sao của cùng vị trí/cache line | Thứ tự quan sát của nhiều thao tác bộ nhớ |
| Phạm vi | Thường theo cache line/địa chỉ | Quan hệ giữa các load/store/atomic trên nhiều vị trí |
| Cơ chế | MESI và giao thức coherence tương đương | Quy tắc ISA, compiler/runtime memory model, atomic và barrier |
| Đảm bảo | Không dùng bản sao cache lỗi thời trái giao thức | Xác định thứ tự và quan hệ đồng bộ có thể quan sát |
| Không tự bảo đảm | Không tự làm chương trình đa luồng đúng | Không tự bảo vệ dữ liệu nếu chương trình có race ngoài hợp đồng |

## 9. Memory ordering: relaxed, acquire, release và sequential consistency

Ngôn ngữ, runtime và ISA có thể cung cấp nhiều mức ordering cho atomic operation. Các tên sau thường gặp trong mô hình bộ nhớ hiện đại:

### 9.1. Relaxed ordering

**Relaxed atomic** bảo đảm thao tác trên chính atomic object là nguyên tử theo hợp đồng, nhưng không tạo thứ tự đồng bộ mạnh với các thao tác bộ nhớ khác. Nó phù hợp với bộ đếm hoặc thống kê khi chỉ cần cập nhật nguyên tử và không dùng nó để công bố dữ liệu liên quan.

### 9.2. Release và acquire

Một **release store** có thể công bố những thao tác trước nó; một **acquire load** đọc được giá trị được công bố theo quan hệ đồng bộ tương ứng có thể bảo đảm các thao tác sau load quan sát dữ liệu đã công bố.

Ví dụ giả mã:

~~~text
Thread A:
    data = 42
    atomic_store_release(ready, 1)

Thread B:
    if atomic_load_acquire(ready) == 1:
        use(data)   // thấy data đã được công bố theo hợp đồng
~~~

Đây là giả mã khái niệm. Điều kiện đồng bộ phải thực sự được thiết lập, ví dụ acquire đọc giá trị được release store công bố hoặc qua chuỗi release sequence phù hợp. Cú pháp cụ thể phụ thuộc API/ngôn ngữ.

### 9.3. Sequential consistency

**Sequentially consistent (SC) atomic operations** cung cấp một thứ tự toàn cục cho các thao tác SC theo quy tắc của memory model, đồng thời vẫn phải tuân thủ các quan hệ phụ thuộc và đồng bộ liên quan. Đây là mô hình dễ lập luận hơn nhưng có thể hạn chế một số tối ưu hoặc tăng chi phí trên một số kiến trúc.

Không nên dùng SC cho mọi thao tác theo thói quen nếu workload yêu cầu hiệu năng cao; cũng không nên hạ ordering xuống relaxed khi correctness cần công bố dữ liệu. Cần chọn ordering theo hợp đồng đồng bộ, không dựa vào giả định về cache.

## 10. Memory barrier/fence làm gì?

**Memory barrier (memory fence)** là cơ chế đặt ràng buộc thứ tự đối với thao tác bộ nhớ. Nó có thể ngăn một số load/store vượt qua ranh giới fence theo memory model và kiến trúc.

Các loại fence thường được mô tả theo hướng:

- **Load barrier:** ràng buộc thứ tự load.
- **Store barrier:** ràng buộc thứ tự store.
- **Full fence:** ràng buộc cả load và store theo quy tắc của nền tảng.

Tên gọi và hiệu lực chính xác tùy ISA/API. Một số atomic acquire/release đã bao hàm ràng buộc fence cần thiết; không phải lúc nào cũng cần thêm fence tường minh.

### 10.1. Fence không phải lệnh “xóa toàn bộ cache”

Một nhầm lẫn khác là nghĩ memory fence buộc CPU ghi mọi cache line xuống RAM và xóa cache. Mục tiêu chính của fence là **thứ tự và khả năng quan sát thao tác bộ nhớ**, không phải làm sạch toàn bộ cache. Cache coherence vẫn hoạt động độc lập để phối hợp các bản sao.

Các lệnh cache clean/flush/invalidate có mục đích khác và thường cần cho persistence, DMA hoặc vùng nhớ không coherent theo nền tảng; không nên dùng chúng thay cho atomic/lock trong code đa luồng thông thường.

## 11. False sharing: hai biến khác nhau nhưng tranh chấp cùng cache line

### 11.1. Ví dụ

Giả sử mỗi thread cập nhật một bộ đếm riêng:

~~~text
struct Counters:
    counter_A
    counter_B
~~~

Về logic, Thread A chỉ ghi `counter_A`, Thread B chỉ ghi `counter_B`. Nếu hai trường nằm trong cùng cache line, mỗi lần một core lấy quyền ghi line, bản sao ở core còn lại có thể bị invalidate. Hai thread liên tục làm line chuyển quyền qua lại dù không ghi cùng một biến.

Đây là **false sharing**.

### 11.2. Cách giảm false sharing

- Đặt dữ liệu được cập nhật độc lập trên các cache line riêng khi có bằng chứng tranh chấp.
- Dùng padding hoặc alignment theo cache line trên target phù hợp.
- Gom dữ liệu theo thread/worker rồi tổng hợp sau.
- Giảm tần suất cập nhật shared counter bằng batching hoặc local counter.
- Đo cache misses/coherence traffic và throughput trước, sau thay đổi.

Padding làm tăng footprint bộ nhớ và có thể làm cache locality xấu đi ở nơi khác. Kích thước cache line cũng phụ thuộc nền tảng; không nên mặc định 64 byte là đúng trên mọi CPU.

### 11.3. False sharing không phải data race

Hai thread có thể ghi hai biến độc lập, không có data race theo memory model, nhưng vẫn chịu chi phí false sharing ở phần cứng. Ngược lại, hai thread ghi cùng một biến không đồng bộ là data race dù biến đó nằm trên cache line riêng biệt so với dữ liệu khác.

## 12. NUMA và chi phí truy cập dữ liệu giữa các node

Trong hệ thống nhiều socket hoặc nhiều node bộ nhớ, **NUMA (Non-Uniform Memory Access)** nghĩa là độ trễ/băng thông truy cập RAM phụ thuộc node CPU đang chạy và node chứa trang vật lý.

Một thread chạy trên node A có thể truy cập bộ nhớ local nhanh hơn bộ nhớ gắn với node B. Nếu dữ liệu được cấp phát ở node B rồi thread liên tục chạy ở node A, chi phí truy cập có thể tăng. Cache coherence giữa các socket còn cần giao tiếp qua interconnect.

Các hệ thống có thể dùng:

- First-touch placement: trang được đặt theo node của CPU đầu tiên chạm vào, tùy OS.
- Thread/process affinity: giữ công việc gần node dữ liệu khi phù hợp.
- NUMA-aware allocation: chọn node cấp phát.
- Data partitioning: chia dữ liệu để mỗi worker chủ yếu truy cập vùng local.

NUMA locality và cache coherence là hai khía cạnh liên quan nhưng khác nhau. Coherence phối hợp bản sao cache; NUMA quyết định vị trí và chi phí truy cập bộ nhớ giữa các node.

## 13. CPU cache coherence với DMA và thiết bị I/O

Không phải mọi thiết bị truy cập RAM đều tự động tham gia cùng giao thức coherence của CPU. Thiết bị có thể đọc/ghi bộ nhớ qua **DMA (Direct Memory Access)**. Trên hệ thống coherent DMA, phần cứng phối hợp cache với thiết bị theo cơ chế nền tảng. Trên hệ thống non-coherent DMA, driver có thể phải clean hoặc invalidate cache theo API OS trước/sau thao tác DMA.

Một quy trình khái quát với non-coherent DMA:

1. CPU chuẩn bị buffer và dữ liệu cần thiết.
2. Driver thực hiện thao tác đồng bộ cache phù hợp trước khi thiết bị đọc/ghi.
3. Driver giao địa chỉ/descriptor cho thiết bị.
4. Thiết bị DMA truy cập buffer.
5. Khi thiết bị hoàn tất, driver thực hiện đồng bộ/invalidate cần thiết trước khi CPU đọc dữ liệu mới.

Thứ tự chính xác phụ thuộc hướng DMA, kiến trúc, OS và API driver. **Không tự gọi lệnh flush/invalidate tùy tiện trong ứng dụng thông thường**; dùng API đồng bộ DMA do nền tảng cung cấp để tránh làm mất dữ liệu hoặc đọc bản sao cũ.

## 14. Coherence không thay thế synchronization trong phần mềm

### 14.1. Data race vẫn có thể xảy ra

Cache coherence bảo đảm các bản sao cache phối hợp theo giao thức, nhưng nếu hai thread ghi cùng biến thường mà không có synchronization, chương trình vẫn có data race theo memory model của môi trường. Coherence không tự biến phép `counter = counter + 1` thành thao tác nguyên tử.

Phép tăng thường gồm:

1. Load giá trị hiện tại.
2. Cộng 1.
3. Store kết quả.

Hai core có thể cùng đọc một giá trị rồi ghi kết quả giống nhau, làm mất một lần tăng. Cần atomic fetch-add hoặc lock phù hợp.

### 14.2. Lock vừa bảo vệ dữ liệu vừa tạo quan hệ ordering

Mutex/lock không chỉ ngăn hai thread cùng vào critical section; thao tác unlock/lock theo hợp đồng đồng bộ còn tạo quan hệ visibility/order để thread sau thấy dữ liệu mà thread trước đã công bố.

~~~text
Thread A:
    lock(m)
    shared_data = new_value
    unlock(m)

Thread B:
    lock(m)
    read(shared_data)
    unlock(m)
~~~

Nếu hai thread dùng cùng mutex đúng cách, lock/unlock tạo ranh giới đồng bộ. Phần cứng có thể dùng atomic instruction, fence hoặc cache-coherence transaction để thực hiện. Ứng dụng không cần tự flush cache line để làm cho dữ liệu chia sẻ qua mutex nhìn thấy được.

### 14.3. Volatile không thay thế atomic hoặc lock

Một số ngôn ngữ/ABI có từ khóa hoặc thuộc tính `volatile`. Nó thường liên quan tới việc compiler phải thực hiện các truy cập quan sát được theo quy tắc của môi trường, ví dụ memory-mapped I/O hoặc biến thay đổi ngoài luồng tối ưu của compiler. **Volatile không mặc nhiên bảo đảm thao tác nguyên tử, không tự tạo happens-before và không thay thế synchronization** trong chương trình đa luồng.

Ý nghĩa chính xác của `volatile` khác nhau giữa các ngôn ngữ và môi trường. Khi cần giao tiếp giữa thread, dùng atomic/lock/fence theo memory model của nền tảng.

## 15. Ví dụ tổng hợp: công bố một object cho thread khác

Giả sử Thread A khởi tạo một object rồi báo cho Thread B rằng object đã sẵn sàng:

~~~text
Thread A:
    object.field1 = 10
    object.field2 = 20
    ready.store(1, release)

Thread B:
    if ready.load(acquire) == 1:
        use(object.field1, object.field2)
~~~

Các ý cần bảo đảm:

- Object phải được khởi tạo trước khi công bố.
- `ready` cần là atomic hoặc cơ chế đồng bộ tương đương.
- Release/acquire phải thiết lập quan hệ đồng bộ theo memory model.
- Lifetime của object phải được giữ trong khi Thread B sử dụng.
- Nếu object tiếp tục bị sửa, cần thêm quy tắc đồng bộ cho những lần ghi/đọc sau.

Cache coherence giúp các core phối hợp bản sao của các cache line chứa `ready` và object fields. Memory ordering bảo đảm các thao tác khởi tạo được công bố và quan sát theo quan hệ đồng bộ. Ownership/lifetime bảo đảm object chưa bị thu hồi trong lúc Thread B sử dụng. Đây là ba trách nhiệm khác nhau nhưng cùng cần thiết.

## 16. Đo lường và chẩn đoán vấn đề cache/coherence

Một chương trình có thể chậm dù CPU utilization cao và không có nhiều page fault. Nguyên nhân có thể là cache miss, coherence traffic, false sharing hoặc truy cập NUMA xa.

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Throughput giảm khi tăng thread | False sharing, lock contention, coherence traffic | Profile cache/coherence events, lock wait và scaling |
| Một counter shared làm chậm nhiều worker | Nhiều core tranh quyền ghi cùng cache line | Dùng local counters hoặc batching |
| Workload chậm khi chạy nhiều socket | NUMA remote memory hoặc interconnect traffic | Kiểm tra CPU affinity và memory placement |
| Latency tăng khi ghi dữ liệu chia sẻ | Cache line ownership phải chuyển qua lại | Xem tần suất ghi và vị trí field |
| Kết quả đa luồng không ổn định | Data race hoặc thiếu memory ordering | Audit atomic/lock/fence và memory model |
| Chậm dù cache hit rate có vẻ cao | Coherence/serialization hoặc lock contention | Đo cache-to-cache transfer, stalled cycles nếu có |

### 16.1. Công cụ phần cứng và hệ điều hành

Tùy nền tảng, có thể dùng:

- Performance counters của CPU để quan sát cache misses, stalled cycles và một số coherence events.
- Profiler như `perf` trên Linux khi CPU và kernel cung cấp event phù hợp.
- Công cụ phân tích NUMA và memory locality.
- Profiler lock contention và thread scheduling.
- CPU vendor performance monitoring tools.

Tên event, khả năng đếm và ý nghĩa khác nhau giữa thế hệ CPU. Không nên so sánh trực tiếp một event cùng tên trên các kiến trúc khác nhau mà chưa đọc tài liệu tương ứng.

### 16.2. Đo trước và sau tối ưu

1. Dùng workload đại diện, giữ nguyên dữ liệu và số worker.
2. Ghi throughput, p95/p99 latency và CPU utilization.
3. Thu thập cache miss/coherence/NUMA metrics nếu có.
4. Thay đổi một yếu tố như padding, data partitioning hoặc batching.
5. Chạy lại nhiều lần và so sánh cả hiệu năng lẫn footprint bộ nhớ.

Không nên thêm padding hoặc thay đổi memory ordering chỉ dựa trên suy đoán. Tối ưu coherence cần có bằng chứng từ workload và kiến trúc mục tiêu.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Mỗi core đọc trực tiếp RAM mỗi lần load.” | CPU thường lấy dữ liệu từ cache nếu có bản sao phù hợp. |
| “Khi một core ghi, mọi cache được cập nhật ngay lập tức.” | Nhiều giao thức invalidate bản sao khác; core đọc lại sẽ lấy dữ liệu hợp lệ. |
| “Cache coherence bảo đảm thứ tự mọi biến.” | Coherence tập trung vào cùng vị trí/cache line; ordering giữa nhiều vị trí thuộc memory consistency model. |
| “TLB và cache dữ liệu là một.” | TLB cache bản dịch địa chỉ; data cache giữ dữ liệu. |
| “Write-back nghĩa là không có coherence.” | Write policy và coherence protocol là hai khía cạnh khác nhau. |
| “Store hoàn tất nghĩa RAM đã có giá trị mới.” | Store có thể còn trong store buffer/cache và chưa được ghi về RAM. |
| “Memory fence xóa cache.” | Fence chủ yếu đặt ràng buộc thứ tự; cache clean/invalidate là thao tác khác. |
| “Hai biến khác nhau không thể gây tranh chấp cache.” | Nếu cùng cache line, chúng có thể gây false sharing. |
| “False sharing là data race.” | False sharing là chi phí coherence; data race là vấn đề truy cập đồng thời theo memory model. |
| “Atomic chỉ cần coherence là đủ.” | Atomic operation còn cần ordering và quy tắc đồng bộ theo memory model. |
| “Volatile làm biến thread-safe.” | Volatile không mặc nhiên tạo atomicity hoặc happens-before. |
| “CPU nào cũng có MESI đúng bốn trạng thái.” | MESI là mô hình kinh điển; CPU có thể dùng biến thể hoặc giao thức riêng. |
| “DMA luôn coherent với CPU cache.” | Một số hệ thống cần driver đồng bộ cache qua API nền tảng. |

## 18. Tổng hợp cách các cơ chế phối hợp

~~~mermaid
flowchart TD
    A["Thread trên Core 0 đọc/ghi dữ liệu"] --> B["L1/L2 cache Core 0"]
    C["Thread trên Core 1 đọc/ghi dữ liệu"] --> D["L1/L2 cache Core 1"]
    B <--> E["Coherence protocol / interconnect"]
    D <--> E
    E <--> F["Shared cache / memory hierarchy"]
    F <--> G["RAM"]
    H["Atomic / lock / memory fence"] --> I["Memory ordering contract"]
    I --> A
    I --> C
~~~

Các tầng giải quyết những phần khác nhau:

- **Cache hierarchy** giảm độ trễ truy cập dữ liệu.
- **Coherence protocol** phối hợp các bản sao cache của cùng vùng dữ liệu.
- **Memory consistency model** xác định thứ tự thao tác có thể được quan sát.
- **Atomic/lock/fence** giúp phần mềm thiết lập đồng bộ theo hợp đồng.
- **Ownership/lifetime** bảo đảm vùng dữ liệu còn tồn tại khi thread truy cập.

Cache coherence là nền tảng phần cứng quan trọng cho chia sẻ dữ liệu giữa các core, nhưng không phải cơ chế đồng bộ hoàn chỉnh cho ứng dụng. Khi thiết kế phần mềm đa luồng, hãy xác định **dữ liệu nào được chia sẻ, cache line nào bị nhiều core ghi, thao tác nào cần nguyên tử, quan hệ ordering nào phải có và lifetime của object được bảo vệ ra sao**. Phân biệt rõ các lớp này giúp tránh data race, giảm false sharing và hiểu hiệu năng của runtime phần mềm nói chung, độc lập với ngôn ngữ lập trình.

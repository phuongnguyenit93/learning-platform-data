# Máy đơn lõi, đa lõi, đa bộ xử lý và cấu trúc NUMA

Một máy tính có thể có một lõi xử lý, nhiều lõi trong cùng một bộ xử lý, hoặc nhiều bộ xử lý vật lý cùng tham gia thực thi. Khi số lõi tăng, hệ thống có thêm khả năng chạy song song, nhưng hiệu năng không tự động tăng theo số lõi. Các lõi có thể tranh chấp cache, bộ nhớ, băng thông liên kết và tài nguyên I/O. Trong máy nhiều socket, khoảng cách từ lõi tới vùng RAM cũng có thể khác nhau.

**NUMA (Non-Uniform Memory Access)** là kiến trúc trong đó thời gian truy cập bộ nhớ phụ thuộc vào vị trí của lõi và vùng RAM. Lõi thường truy cập RAM gắn với node của nó nhanh hơn RAM ở node khác. Vì vậy, hệ điều hành và ứng dụng cần quan tâm cả nơi luồng chạy lẫn nơi trang bộ nhớ được đặt.

Bài này thuộc chương **Kiến trúc máy tính** trong lộ trình nền tảng hệ thống. Người học sẽ phân biệt lõi, bộ xử lý, socket và luồng phần cứng; so sánh máy đơn lõi, đa lõi, đa bộ xử lý; hiểu UMA, NUMA và cache coherence; rồi quan sát topology, CPU affinity và memory locality bằng công cụ Linux.

## 1. Những thuật ngữ cần phân biệt

Trong hội thoại hằng ngày, từ CPU có thể chỉ chip xử lý, lõi xử lý hoặc toàn bộ hệ thống. Khi phân tích kiến trúc, cần dùng thuật ngữ chính xác:

| Thuật ngữ | Ý nghĩa |
|---|---|
| Core (lõi) | Đơn vị xử lý có pipeline và tài nguyên thực thi để chạy luồng lệnh |
| Logical CPU / hardware thread | Luồng phần cứng mà hệ điều hành có thể lập lịch; có thể là một context SMT trên một core |
| CPU package | Gói chip vật lý được lắp trên bo mạch; có thể chứa một hoặc nhiều die/chiplet |
| Socket | Vị trí kết nối một package/bộ xử lý với bo mạch chủ |
| Processor | Thuật ngữ có thể chỉ package hoặc bộ xử lý; cần xem ngữ cảnh |
| NUMA node | Nhóm CPU và vùng bộ nhớ có khoảng cách truy cập tương đối gần nhau |
| Multiprocessor system | Hệ thống có nhiều bộ xử lý cùng tham gia thực thi |

Một package có thể chứa nhiều core. Một core có thể cung cấp nhiều logical CPU nhờ simultaneous multithreading (SMT). Một máy nhiều socket có thể có nhiều package, mỗi package lại có nhiều core. Vì vậy, số logical CPU hiển thị trong hệ điều hành không nhất thiết bằng số core vật lý.

## 2. Máy đơn lõi (single-core)

Máy đơn lõi có một core thực thi lệnh. Nếu core không hỗ trợ SMT, tại một thời điểm nó thực thi một luồng lệnh; scheduler có thể chuyển đổi giữa nhiều process/thread. Nếu core hỗ trợ SMT, nhiều hardware thread context có thể cùng phát hành lệnh nhưng chia sẻ tài nguyên thực thi của cùng một core.

~~~mermaid
flowchart TB
    OS["Hệ điều hành"] --> CORE["Một core xử lý"]
    CORE --> REG["Registers"]
    CORE --> EXEC["Execution units"]
    CORE --> CACHE["Cache"]
    CACHE --> RAM["RAM"]
~~~

Đặc điểm:

- Kiến trúc đơn giản hơn để hình dung và điều phối.
- Nhiều tiến trình vẫn có thể cùng tồn tại; scheduler chia thời gian CPU giữa chúng.
- Tác vụ CPU-bound cạnh tranh cùng một core.
- Tăng số process không tạo thêm năng lực thực thi song song trên core đó.

Máy đơn lõi vẫn có thể dùng I/O overlap: trong khi một tiến trình chờ đĩa hoặc mạng, CPU chạy tiến trình khác. Đây là concurrency nhờ xen kẽ thực thi, không phải parallelism trên nhiều core.

Một số bộ xử lý đơn lõi có SMT. Khi đó hệ điều hành có thể thấy nhiều logical CPU, nhưng các hardware thread vẫn chia sẻ nhiều tài nguyên của cùng một core. SMT không biến một core vật lý thành hai core độc lập.

## 3. Máy đa lõi (multi-core)

Máy đa lõi có từ hai core trở lên trong một package hoặc một cụm chip xử lý. Các core có thể thực thi nhiều luồng song song, thường chia sẻ một số tài nguyên như last-level cache, memory controller hoặc liên kết tới RAM.

~~~mermaid
flowchart TB
    PKG["CPU package"]
    PKG --> C0["Core 0"]
    PKG --> C1["Core 1"]
    PKG --> C2["Core 2"]
    PKG --> C3["Core 3"]
    C0 --> L2A["Private cache"]
    C1 --> L2B["Private cache"]
    C2 --> L2C["Private cache"]
    C3 --> L2D["Private cache"]
    L2A --> LLC["Shared last-level cache / interconnect"]
    L2B --> LLC
    L2C --> LLC
    L2D --> LLC
    LLC --> MC["Memory controller"]
    MC --> RAM["Main memory"]
~~~

Hình minh họa là một cấu hình thường gặp, không phải sơ đồ bắt buộc cho mọi CPU. Một số kiến trúc có cache dùng chung theo nhóm core, nhiều die, nhiều memory controller hoặc cache topology phức tạp hơn.

Ưu điểm:

- Có thể chạy nhiều thread thực sự đồng thời.
- Tăng throughput cho workload có thể chia nhỏ.
- Giữ nhiều tác vụ tương tác cùng phản hồi mà ít phải chờ một core.
- Chia sẻ không gian địa chỉ và dữ liệu trong cùng hệ thống bộ nhớ.

Giới hạn:

- Các thread có thể tranh chấp cache, memory bandwidth và execution resources.
- Đồng bộ hóa giữa thread có chi phí.
- Phần tuần tự của chương trình không tự tăng tốc khi thêm core.
- Nhiều core có thể tiêu thụ thêm điện năng và tạo nhiệt.

## 4. SMT không đồng nghĩa với thêm core

Simultaneous Multithreading cho phép một core duy trì nhiều hardware thread context. Khi một thread bị stall, core có thể sử dụng một số slot thực thi cho thread khác; khi có tài nguyên phù hợp, các thread có thể cùng phát hành lệnh.

Ví dụ, một core hỗ trợ hai-way SMT có thể xuất hiện như hai logical CPU trong hệ điều hành. Hai logical CPU này vẫn chia sẻ một phần front-end, execution units, cache và băng thông core. Mức tăng throughput phụ thuộc workload; không mặc định gấp đôi.

| Cấu hình | Core vật lý | Logical CPU có thể thấy |
|---|---:|---:|
| 1 core, không SMT | 1 | 1 |
| 1 core, 2-way SMT | 1 | 2 |
| 4 core, không SMT | 4 | 4 |
| 4 core, 2-way SMT | 4 | 8 |

Số logical CPU cũng có thể bị giới hạn bởi BIOS, firmware, hypervisor hoặc cấu hình hệ điều hành. Hãy xem topology thực tế thay vì suy ra số core từ một con số duy nhất.

## 5. Máy đa bộ xử lý (multiprocessor)

Hệ đa bộ xử lý có nhiều bộ xử lý vật lý cùng hoạt động trong một hệ thống. Theo cách dùng truyền thống, mỗi processor có thể là một package/socket riêng; mỗi package hiện đại thường chứa nhiều core.

~~~mermaid
flowchart TB
    OS["Hệ điều hành / scheduler"]
    OS --> S0["Socket 0"]
    OS --> S1["Socket 1"]
    S0 --> C00["Core 0"]
    S0 --> C01["Core 1"]
    S0 --> C02["Core ..."]
    S1 --> C10["Core 0"]
    S1 --> C11["Core 1"]
    S1 --> C12["Core ..."]
    S0 <--> LINK["Inter-socket link"]
    LINK <--> S1
~~~

Hệ nhiều socket thường được dùng trong máy chủ cần nhiều core, dung lượng RAM lớn và băng thông bộ nhớ cao. Các socket phải phối hợp qua interconnect để duy trì cache coherence và trao đổi dữ liệu.

Không nên hiểu “đa bộ xử lý” luôn có nghĩa “nhiều core”. Một hệ thống có thể có nhiều package, mỗi package đơn lõi hoặc đa lõi. Ngược lại, một package đa lõi vẫn là máy đa lõi dù chỉ có một socket.

| Cấu hình | Đơn vị thực thi | Mô hình bộ nhớ thường gặp |
|---|---|---|
| Đơn lõi | Một core | Một miền bộ nhớ |
| Đa lõi một package | Nhiều core trong một package | Shared memory; có thể UMA hoặc có nhiều miền locality nội bộ |
| Đa bộ xử lý nhiều socket | Nhiều package, mỗi package có thể có nhiều core | Thường là shared-memory NUMA/ccNUMA ở máy chủ hiện đại |
| Cluster nhiều máy | Nhiều node độc lập | Distributed memory; trao đổi qua mạng |

## 6. SMP và shared-memory multiprocessor

**Symmetric Multiprocessing (SMP)** mô tả hệ thống trong đó nhiều processor/core cùng chia sẻ một không gian bộ nhớ chính và hệ điều hành có thể lập lịch công việc trên các CPU đó theo mô hình đối xứng.

Trong hệ SMP cổ điển, các processor có quyền truy cập tương tự tới bộ nhớ dùng chung. Một số hệ nhiều socket hiện đại vẫn cung cấp shared-memory programming model nhưng thời gian truy cập RAM không đồng nhất; đó là hệ shared-memory NUMA hoặc ccNUMA.

SMP nói về mô hình nhiều bộ xử lý cùng hoạt động và cách hệ điều hành quản lý chúng. UMA/NUMA mô tả đặc tính truy cập bộ nhớ. Hai cách phân loại này liên quan nhưng không đồng nghĩa.

## 7. UMA — truy cập bộ nhớ đồng nhất

**UMA (Uniform Memory Access)** là mô hình trong đó các processor có thời gian truy cập bộ nhớ chính tương đối đồng nhất, không phụ thuộc vùng RAM nằm gần processor nào.

~~~mermaid
flowchart TB
    CPU0["CPU 0"] --> FABRIC["Shared interconnect"]
    CPU1["CPU 1"] --> FABRIC
    CPU2["CPU 2"] --> FABRIC
    FABRIC --> MEM["Shared memory"]
~~~

UMA giúp mô hình lập trình đơn giản hơn vì một địa chỉ RAM không có “node gần” và “node xa” theo cách NUMA. Tuy vậy, nhiều processor vẫn có thể tranh chấp memory controller và băng thông dùng chung.

UMA không có nghĩa mọi truy cập có độ trễ bằng nhau tuyệt đối. Cache hit/miss, hàng đợi bộ nhớ, tranh chấp và trạng thái hệ thống vẫn làm latency thay đổi. “Uniform” nói về tính tương đối đồng nhất theo vị trí trong topology.

| Tiêu chí | UMA | NUMA |
|---|---|---|
| Độ trễ theo vị trí RAM | Tương đối đồng nhất | Local thường nhanh hơn remote |
| Bố trí bộ nhớ | Một miền truy cập đồng nhất về mặt logic | Nhiều node với RAM local |
| Tối ưu locality | Ít phụ thuộc vị trí node | Cần quan tâm nơi thread chạy và trang được đặt |
| Khả năng mở rộng | Có thể bị giới hạn bởi tài nguyên dùng chung | Có thể mở rộng tổng băng thông qua nhiều node |
| Độ phức tạp vận hành | Đơn giản hơn | Cần theo dõi placement, affinity và remote access |

## 8. NUMA — truy cập bộ nhớ không đồng nhất

Trong **NUMA**, hệ thống chia thành các node. Mỗi node có một nhóm core và vùng RAM local. Một core có thể truy cập RAM local với độ trễ thấp hơn RAM thuộc node khác; truy cập remote phải đi qua interconnect.

~~~mermaid
flowchart LR
    subgraph N0["NUMA node 0"]
        C0["Các core của node 0"]
        M0["Local RAM 0"]
        C0 <--> M0
    end
    subgraph N1["NUMA node 1"]
        C1["Các core của node 1"]
        M1["Local RAM 1"]
        C1 <--> M1
    end
    C0 <--> LINK["NUMA interconnect"]
    LINK <--> C1
    LINK <--> M1
    LINK <--> M0
~~~

NUMA thường xuất hiện trong máy nhiều socket, nhưng ranh giới NUMA node không phải lúc nào cũng trùng đúng với socket. Một socket có thể được chia thành nhiều NUMA node; một số hệ thống có topology phức tạp do chiplet, memory controller hoặc chế độ firmware.

NUMA vẫn là shared-memory architecture: các CPU có thể truy cập cùng không gian địa chỉ bộ nhớ dùng chung, trong khi các trang RAM vật lý được đặt tại những node khác nhau. Khác biệt nằm ở chi phí truy cập và vị trí vật lý của trang RAM.

## 9. Local memory và remote memory

Với một thread chạy trên node 0:

- Truy cập trang RAM đặt tại node 0 là local access.
- Truy cập trang RAM đặt tại node 1 là remote access.

Remote access thường có độ trễ cao hơn và sử dụng băng thông của liên kết giữa các node. Tỷ lệ chênh lệch phụ thuộc CPU, số node, tải interconnect, loại truy cập và chính sách bộ nhớ.

| Khía cạnh | Local access | Remote access |
|---|---|---|
| Đường đi | Core tới memory controller local | Qua interconnect tới node khác |
| Độ trễ | Thường thấp hơn | Thường cao hơn |
| Băng thông | Dùng băng thông local node | Có thể chia sẻ liên kết liên node |
| Tranh chấp | Tranh chấp trong node | Tranh chấp cả liên kết và node đích |
| Tối ưu | Giữ thread gần dữ liệu | Giảm truy cập remote hoặc phân bố dữ liệu hợp lý |

Remote không có nghĩa truy cập thất bại hay không hợp lệ. Phần cứng và hệ điều hành hỗ trợ truy cập đó; nó chỉ có chi phí hiệu năng khác.

## 10. NUMA node và interconnect

Một NUMA node là miền gần nhau về mặt truy cập bộ nhớ. Nó thường có:

- Một nhóm logical CPU/core.
- Một hoặc nhiều memory controller hoặc vùng RAM local.
- Cache hierarchy riêng hoặc một phần cache dùng chung.
- Liên kết tới các node khác.

Interconnect mang request đọc/ghi, dữ liệu cache line và thông điệp coherence giữa các node. Các nền tảng khác nhau có công nghệ liên kết khác nhau; ví dụ có thể gặp các liên kết giữa socket của nhà sản xuất CPU, nhưng tên giao thức không quan trọng bằng đặc tính latency, bandwidth và coherence.

Số node và khoảng cách giữa node do firmware, BIOS và kernel phát hiện. Không nên suy ra topology chỉ từ số socket hoặc số thanh RAM.

Khoảng cách NUMA giữa các node có thể khác nhau trong hệ nhiều node; remote access tới một node không nhất thiết có cùng chi phí với remote access tới node khác. Trên Linux, numactl --hardware thường hiển thị ma trận khoảng cách để quan sát quan hệ này.

## 11. ccNUMA và cache coherence

Nhiều hệ NUMA hiện đại là **ccNUMA (cache-coherent NUMA)**. Các core có cache riêng nhưng phần cứng phối hợp để các bản sao cache line không tạo ra giá trị xung đột khi nhiều core đọc/ghi cùng vùng nhớ.

Một giao thức coherence có thể theo dõi trạng thái cache line như Modified, Exclusive, Shared và Invalid. MESI là một ví dụ giao thức phổ biến trong giáo trình, dù triển khai thực tế có thể dùng biến thể hoặc giao thức khác.

~~~mermaid
sequenceDiagram
    participant C0 as Core node 0
    participant I as Coherence interconnect
    participant C1 as Core node 1
    C0->>C0: Ghi cache line X
    C0->>I: Yêu cầu quyền sở hữu độc quyền
    I->>C1: Invalidate bản sao X
    C1-->>I: Xác nhận coherence
    I-->>C0: Cho phép ghi
    Note over C0,C1: Core khác không tiếp tục dùng bản sao cũ như dữ liệu hợp lệ
~~~

Cache coherence giải quyết tính nhất quán của các bản sao cache line. Nó không tự giải quyết mọi race condition trong chương trình. Ứng dụng vẫn cần mutex, atomic operation hoặc quy tắc đồng bộ để bảo đảm thứ tự và tính đúng đắn của truy cập chia sẻ.

## 12. False sharing

False sharing xảy ra khi hai core cập nhật các biến khác nhau nhưng các biến nằm trên cùng cache line. Phần cứng coherence quản lý quyền sở hữu theo cache line, không theo biến riêng lẻ. Vì vậy, các core có thể liên tục làm mất hiệu lực bản sao cache line của nhau dù không truy cập cùng biến logic.

Ví dụ hai thread tăng hai bộ đếm nằm cạnh nhau trong một struct:

~~~c
struct counters {
    long count_a;
    long count_b;
};
~~~

Nếu count_a và count_b cùng nằm trên một cache line, cập nhật đồng thời có thể tạo cache-line bouncing. Padding hoặc bố trí dữ liệu theo thread có thể giảm false sharing, nhưng cần đo trước khi tối ưu vì padding cũng làm tăng footprint bộ nhớ.

Ví dụ này giả định mỗi thread sở hữu một counter riêng và không có thread khác đọc/ghi cùng biến khi chưa đồng bộ. False sharing khác với data race: hai thread có thể cập nhật hai biến riêng biệt, không vi phạm quyền truy cập logic, nhưng hiệu năng vẫn giảm do coherence traffic.

## 13. Shared memory và distributed memory

Hai mô hình thường dùng để lập trình song song:

- **Shared memory:** các thread truy cập vùng địa chỉ chung; đồng bộ bằng mutex, atomic, semaphore hoặc primitive khác.
- **Distributed memory:** mỗi process/node có không gian bộ nhớ riêng; trao đổi dữ liệu qua message passing hoặc network.

~~~mermaid
flowchart TB
    SH["Shared-memory model"]
    SH --> T0["Thread 0"]
    SH --> T1["Thread 1"]
    T0 --> MEM["Shared address space"]
    T1 --> MEM
    DM["Distributed-memory model"] --> P0["Process / node 0"]
    DM --> P1["Process / node 1"]
    P0 <-->|"Messages"| P1
~~~

NUMA là shared-memory model về mặt lập trình, dù RAM được chia theo node và có chi phí truy cập khác nhau. Distributed-memory cluster không tự trở thành NUMA chỉ vì các máy được kết nối qua mạng; mỗi máy vẫn có bộ nhớ riêng và phải trao đổi message.

## 14. Scheduler và CPU affinity

Hệ điều hành lập lịch thread lên logical CPU. Trong hệ NUMA, scheduler có thể cố giữ thread gần node chứa dữ liệu mà thread thường truy cập. Điều này được gọi là NUMA-aware scheduling hoặc locality-aware scheduling.

**CPU affinity** giới hạn những CPU mà một thread/process có thể chạy. Affinity có thể:

- Giảm migration giữa các core hoặc node.
- Giữ cache nóng và dữ liệu gần CPU.
- Giúp benchmark ổn định hơn.
- Nhưng cũng có thể làm mất cân bằng tải nếu giới hạn quá chặt.

Không nên pin mọi thread một cách máy móc. Scheduler có thông tin về tải hệ thống; pin sai có thể khiến một nhóm core quá tải trong khi core khác nhàn rỗi. Cần đo latency, throughput và CPU utilization trước/sau khi đặt affinity.

## 15. Memory placement và first-touch policy

Trên Linux, chính sách NUMA mặc định thường ưu tiên cấp trang bộ nhớ tại node local với CPU đang xử lý page fault đầu tiên, trong điều kiện chính sách và tài nguyên cho phép. Cách phân bố theo lần chạm đầu tiên này thường được gọi là **first touch**.

Điều này có hệ quả quan trọng:

1. Thread 0 cấp phát vùng nhớ ảo, nhưng malloc chưa chắc đã làm tất cả trang vật lý được cấp ngay.
2. Thread nào ghi vào một trang lần đầu có thể gây page fault.
3. Kernel chọn node vật lý theo NUMA policy và trạng thái hệ thống.
4. Nếu một thread duy nhất khởi tạo toàn bộ mảng, nhiều trang có thể tập trung tại node của thread đó.
5. Các thread khác chạy trên node khác sẽ truy cập remote khi xử lý phần dữ liệu của mình.

First touch là quy tắc thường gặp, không phải bảo đảm tuyệt đối trong mọi cấu hình. Memory policy, cpuset, thiếu bộ nhớ local và automatic NUMA balancing có thể thay đổi placement hoặc di chuyển trang.

Đơn vị placement thường là page, không phải từng biến hoặc từng phần tử mảng. Nếu hệ thống dùng transparent huge pages hoặc huge pages tường minh, kích thước đơn vị và hành vi placement có thể khác page cơ sở.

## 16. Chính sách đặt bộ nhớ NUMA

Các hệ Linux cung cấp công cụ và API để điều khiển memory placement:

| Chính sách | Ý nghĩa khái quát |
|---|---|
| Default/local | Theo chính sách mặc định, thường ưu tiên node local |
| Bind | Yêu cầu cấp phát trong một tập node được chỉ định |
| Preferred | Ưu tiên một node; có thể dùng node khác nếu cần theo policy |
| Interleave | Phân bố trang luân phiên qua tập node để chia băng thông |

Interleave có thể hữu ích khi nhiều thread đọc/ghi một tập dữ liệu lớn từ nhiều node. Nhưng nếu mỗi thread chủ yếu xử lý dữ liệu riêng, đặt dữ liệu local theo thread có thể tốt hơn. Bind một process vào node có ít RAM có thể gây áp lực hoặc thất bại cấp phát.

## 17. Automatic NUMA balancing

Linux có cơ chế automatic NUMA balancing trên các cấu hình hỗ trợ. Kernel có thể theo dõi truy cập trang, phát hiện thread thường chạy ở node khác với trang bộ nhớ, rồi cân nhắc di chuyển task hoặc page để cải thiện locality.

Việc di chuyển có chi phí:

- Phải di chuyển nội dung trang qua interconnect.
- Có thể làm mất hoặc làm mới cache state.
- Trong lúc migration có thể phát sinh độ trễ.
- Nếu workload thay đổi nhanh, quyết định placement có thể không còn phù hợp.

Vì vậy, automatic balancing không bảo đảm mọi trang luôn local và không thay thế việc đo. Trước khi tắt/bật hoặc can thiệp policy ở cấp hệ thống, cần hiểu workload và cấu hình kernel.

## 18. Hiệu năng song song: speedup và efficiency

Với cùng một công việc:

\[
Speedup(N)=\frac{T(1)}{T(N)}
\]

Trong đó \(T(1)\) là thời gian chạy với một đơn vị xử lý và \(T(N)\) là thời gian khi dùng N core/processor theo phép đo.

Hiệu suất song song:

\[
Efficiency(N)=\frac{Speedup(N)}{N}.
\]

Nếu dùng 8 core và đạt speedup 6 lần, efficiency là 75%. Phần chênh lệch có thể đến từ phần tuần tự, đồng bộ, tranh chấp tài nguyên, memory bandwidth, cache miss hoặc mất cân bằng tải.

**Throughput** là số công việc hoàn tất trong một đơn vị thời gian; **latency** là thời gian hoàn tất một công việc. Thêm core có thể tăng throughput của nhiều request độc lập mà không làm latency của một request đơn lẻ giảm tương ứng. Với workload NUMA, remote access và contention còn có thể làm latency đuôi tăng dù throughput tổng tăng.

## 19. Định luật Amdahl

Định luật Amdahl ước lượng giới hạn tăng tốc khi một phần chương trình không thể song song hóa. Nếu tỷ lệ phần tuần tự là \(S\), phần song song là \(1-S\), số core là \(N\):

\[
Speedup(N)=\frac{1}{S+\frac{1-S}{N}}.
\]

Ví dụ 10% công việc là tuần tự và 90% có thể chia đều:

\[
Speedup(8)=\frac{1}{0,1+\frac{0,9}{8}}
\approx 4,71.
\]

Tăng từ 8 lên 16 core:

\[
Speedup(16)=\frac{1}{0,1+\frac{0,9}{16}}
\approx 6,40.
\]

Số core tăng gấp đôi nhưng speedup chỉ tăng từ khoảng 4,71 lên 6,40. Trong hệ NUMA, truy cập remote memory và đồng bộ có thể làm kết quả thực tế thấp hơn mô hình Amdahl lý tưởng.

## 20. Memory bandwidth và giới hạn mở rộng

Một chương trình có thể chạy nhiều thread hơn nhưng không nhanh hơn nếu tất cả thread đã bão hòa băng thông RAM. Khi đó thêm core chỉ làm tăng số request tranh chấp cùng memory controller.

Phân biệt:

- **Compute-bound:** thời gian chủ yếu dùng cho phép tính; thêm core có thể giúp nếu phần việc song song.
- **Memory-bound:** thời gian bị giới hạn bởi độ trễ hoặc băng thông bộ nhớ.
- **Synchronization-bound:** thread dành nhiều thời gian chờ lock, barrier hoặc atomic contention.
- **Communication-bound:** dữ liệu phải trao đổi nhiều qua interconnect hoặc mạng.

NUMA có thể tăng tổng băng thông bộ nhớ bằng cách phân bố truy cập qua nhiều node. Nhưng nếu thread trên node 0 liên tục truy cập RAM node 1, interconnect có thể thành bottleneck và làm giảm lợi ích.

## 21. Ví dụ thực tế: máy chủ hai socket

Giả sử máy chủ có hai socket, mỗi socket 16 core và RAM gắn gần socket tương ứng. Hệ thống có thể biểu diễn thành hai NUMA node:

| Thành phần | Node 0 | Node 1 | Tổng |
|---|---:|---:|---:|
| Core vật lý | 16 | 16 | 32 |
| RAM local | 128 GiB | 128 GiB | 256 GiB |

Một service có 32 worker thread và dữ liệu 200 GiB. Nếu tất cả trang được khởi tạo bởi một worker ở node 0, phần lớn dữ liệu có thể nằm ở node 0 theo first-touch mặc định. Worker ở node 1 sẽ tạo nhiều remote access.

Một thiết kế tốt hơn có thể:

- Khởi tạo từng vùng dữ liệu bằng thread sẽ xử lý vùng đó.
- Đặt worker gần node chứa dữ liệu.
- Chia partition theo NUMA node nếu workload có locality.
- Dùng interleave nếu tất cả node cùng quét toàn bộ tập dữ liệu và phép đo cho thấy lợi ích.
- Theo dõi memory bandwidth và remote access để xác định bottleneck.

Đây là ví dụ minh họa. Cần kiểm tra topology và chính sách thực tế trước khi kết luận số socket tương ứng chính xác hai node.

## 22. Quan sát topology trên Linux

Các công cụ sau giúp xác định CPU, socket, core và NUMA node:

~~~bash
lscpu
lscpu -e=CPU,CORE,SOCKET,NODE,ONLINE
numactl --hardware
~~~

Ý nghĩa:

- lscpu tóm tắt kiến trúc CPU mà kernel nhìn thấy.
- lscpu -e hiển thị từng logical CPU và quan hệ core/socket/node nếu các cột được hỗ trợ.
- numactl --hardware liệt kê node, CPU thuộc node và dung lượng bộ nhớ theo node.

Có thể xem trực tiếp sysfs:

~~~bash
cat /sys/devices/system/node/node0/cpulist
cat /sys/devices/system/node/node0/meminfo
cat /sys/devices/system/node/node1/cpulist
cat /sys/devices/system/node/online
~~~

Tên node và số lượng node phụ thuộc máy. Không giả định mọi hệ thống đều có node0 và node1; hãy liệt kê các thư mục node có thật trước khi chạy lệnh.

## 23. Theo dõi placement và affinity

Một số lệnh hữu ích:

~~~bash
numactl --show
numastat
numastat -m
numastat -p PID
taskset -cp PID
~~~

- numactl --show hiển thị policy NUMA hiện hành của process.
- numastat hiển thị các bộ đếm hoạt động cấp phát NUMA ở mức hệ thống; đây không phải bộ đếm trực tiếp cho từng lần load/store remote.
- numastat -p PID hiển thị lượng bộ nhớ của process theo node nếu kernel cung cấp.
- taskset -cp PID cho biết CPU affinity của process/thread theo PID được chọn.
- /proc/PID/numa_maps cho biết placement theo từng memory mapping trên Linux.

Các số liệu này cần được đọc cùng nhau. Một process có nhiều trang ở node0 chưa chắc sai nếu thread chủ yếu chạy node0. Cần so sánh vị trí CPU, placement bộ nhớ, remote access và workload thực tế.

## 24. Điều khiển placement bằng numactl

numactl có thể áp dụng CPU binding và memory policy cho một tiến trình:

~~~bash
# Chạy trên CPU thuộc node 0 và ưu tiên cấp RAM từ node 0
numactl --cpunodebind=0 --membind=0 ./program

# Chạy trên node 0 và ưu tiên node 0 cho cấp phát
numactl --cpunodebind=0 --preferred=0 ./program

# Cho phép CPU trên node 0 và 1, phân bố trang qua cả hai node
numactl --cpunodebind=0,1 --interleave=0,1 ./program
~~~

Các ví dụ giả định máy có node 0 và node 1, đồng thời numactl được cài đặt. --membind chặt hơn --preferred: nếu node được bind không đủ bộ nhớ, cấp phát có thể thất bại thay vì tự do dùng node khác. Interleave phân bố trang theo node được chỉ định; nó không tự bảo đảm thread truy cập local.

Không dùng lệnh bind trên máy sản xuất khi chưa hiểu tác động lên RAM và workload. Thử trong môi trường lab hoặc với một tiến trình benchmark riêng.

## 25. Ví dụ first-touch với OpenMP

Chương trình sau cấp phát một mảng lớn, khởi tạo song song và tính tổng song song. Trên Linux với policy mặc định, các thread ghi trang lần đầu có thể ảnh hưởng node chứa trang đó. Phân bố thực tế còn phụ thuộc OpenMP runtime, CPU affinity, memory policy và automatic NUMA balancing.

~~~c
#include <omp.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int main(void) {
    const size_t n = 1u << 24;
    if (n > SIZE_MAX / sizeof(double)) {
        fprintf(stderr, "array size overflow\n");
        return 1;
    }

    double *values = malloc(n * sizeof(*values));
    if (values == NULL) {
        perror("malloc");
        return 1;
    }

    /* First-touch: các thread khởi tạo những phần tử được chia cho mình. */
    #pragma omp parallel for schedule(static)
    for (size_t i = 0; i < n; i++) {
        values[i] = (double)i * 0.5;
    }

    /* Chi bat pause khi can quan sat placement trong lab. */
    if (getenv("NUMA_LAB_PAUSE") != NULL)
        sleep(10);

    double sum = 0.0;
    #pragma omp parallel for reduction(+:sum) schedule(static)
    for (size_t i = 0; i < n; i++) {
        sum += values[i];
    }

    printf("max_threads=%d sum=%.0f\n", omp_get_max_threads(), sum);
    free(values);
    return 0;
}
~~~

Biên dịch, sau đó mở hai terminal để quan sát placement:

~~~bash
gcc -O2 -Wall -Wextra -fopenmp numa_first_touch.c -o numa_first_touch
# Terminal A: giữ process 10 giây sau khi khởi tạo trang
NUMA_LAB_PAUSE=1 OMP_NUM_THREADS=16 OMP_PLACES=cores OMP_PROC_BIND=spread ./numa_first_touch
~~~

Trong terminal B, lấy PID đang chạy rồi xem phân bố trang:

~~~bash
pgrep -n numa_first_touch
numastat -p PID
cat /proc/PID/numa_maps
~~~

Thay PID bằng kết quả của lệnh pgrep. Không bật NUMA_LAB_PAUSE khi đo thời gian benchmark. OMP_PROC_BIND=spread yêu cầu runtime phân bố thread qua các place có sẵn; không bảo đảm place map đúng một thread cho mỗi NUMA node. Hãy kiểm tra topology và affinity thay vì suy đoán.

## 26. NUMA trong môi trường ảo hóa

Máy ảo có thể được cấp một topology vCPU và vNUMA để guest OS nhìn thấy nhiều node. Hypervisor ánh xạ vCPU và trang RAM của guest lên CPU vật lý và node vật lý.

Nếu topology guest không khớp với host:

- Guest có thể nghĩ RAM là local nhưng hypervisor đặt trang ở node xa.
- vCPU có thể bị scheduler di chuyển giữa các node host.
- Guest NUMA policy có thể không phản ánh chính xác placement vật lý.
- Overcommit CPU/RAM có thể tạo thêm contention.

Khi chạy workload NUMA-sensitive trong VM, cần xem cả topology guest lẫn cấu hình host/hypervisor. Pin vCPU hoặc cấu hình vNUMA không đúng có thể làm locality xấu hơn.

## 27. Chọn kiến trúc và cách lập trình theo workload

| Workload | Điều cần quan tâm |
|---|---|
| Một tác vụ tuần tự, latency thấp | Hiệu năng một core, cache và clock behavior |
| Nhiều request độc lập | Số core, SMT, scheduler và contention |
| Tính toán song song lớn | Khả năng chia việc, memory bandwidth, synchronization |
| Database in-memory lớn | NUMA placement, locality, remote access và allocator |
| Phân tích mảng lớn | First-touch, interleave, cache locality và bandwidth |
| Nhiều process trao đổi message | IPC/network, CPU affinity và chi phí copy |
| Workload đa socket | NUMA-aware scheduling và partition theo node |

Không có lựa chọn “nhiều core luôn tốt hơn” cho mọi bài toán. Một workload tuần tự có thể hưởng lợi từ core nhanh hơn; một workload song song có thể cần nhiều core; một workload memory-bound có thể bị giới hạn bởi RAM trước khi dùng hết core.

## 28. Quy trình phân tích một hệ thống NUMA

Khi điều tra hiệu năng:

1. Xác định số package/socket, core vật lý, logical CPU và NUMA node.
2. Xem node nào có CPU và dung lượng RAM nào.
3. Đo CPU affinity và vị trí chạy thực tế của thread.
4. Xem phân bố trang bộ nhớ theo node.
5. Đo throughput, latency, CPU utilization và memory bandwidth.
6. Xác định workload compute-bound, memory-bound hay synchronization-bound.
7. Thử first-touch, binding, preferred hoặc interleave trên bản benchmark.
8. So sánh với cấu hình mặc định bằng cùng đầu vào và số lần chạy.
9. Kiểm tra cả p95/p99 latency, không chỉ throughput trung bình.
10. Chỉ triển khai policy cố định khi kết quả ổn định qua các điều kiện tải đại diện.

Không kết luận remote access là nguyên nhân chỉ từ một con số numastat. Cần kết hợp placement, CPU topology, counters và benchmark để tìm quan hệ nhân quả.

## 29. Những nhầm lẫn thường gặp

1. **Một socket bằng một core:** socket chứa package, package có thể có nhiều core.
2. **Logical CPU bằng core vật lý:** SMT có thể tạo nhiều logical CPU trên một core.
3. **Đa lõi luôn nhanh gấp số core:** phần tuần tự và tranh chấp tài nguyên giới hạn speedup.
4. **Máy nhiều socket luôn là UMA:** nhiều hệ nhiều socket là NUMA/ccNUMA.
5. **NUMA là bộ nhớ riêng biệt như cluster:** NUMA vẫn cung cấp mô hình shared-memory.
6. **Mọi NUMA node tương ứng một socket:** topology có thể chia một socket thành nhiều node.
7. **Remote memory không truy cập được:** remote access hợp lệ nhưng thường có chi phí cao hơn.
8. **Cache coherence bảo đảm chương trình không có race:** coherence không thay thế synchronization và memory-ordering rules.
9. **First-touch luôn quyết định placement cuối cùng:** memory policy, balancing và áp lực tài nguyên có thể thay đổi kết quả.
10. **Pin thread luôn tăng tốc:** affinity sai có thể làm mất cân bằng tải.
11. **Interleave luôn tốt nhất:** nó có thể tăng băng thông tổng nhưng làm tăng remote access cho workload có locality.
12. **Số logical CPU là đủ để đánh giá máy:** cần xem socket, core, SMT, node và memory topology.
13. **Máy ảo thấy NUMA giống host:** vNUMA và placement host có thể khác nhau.

## 30. Bài thực hành

Thực hiện trên một máy Linux có hỗ trợ NUMA. Nếu máy chỉ có một node, vẫn có thể hoàn thành phần khảo sát topology và giải thích giới hạn của môi trường.

### Khảo sát topology

~~~bash
lscpu
lscpu -e=CPU,CORE,SOCKET,NODE,ONLINE
numactl --hardware
~~~

Ghi lại:

- Số socket.
- Số core mỗi socket nếu topology cung cấp.
- Số logical CPU.
- Số NUMA node.
- Dung lượng RAM mỗi node.
- CPU list thuộc mỗi node.

### Quan sát placement

Chạy chương trình OpenMP ở mục 25. So sánh ba cách chạy nếu máy có ít nhất hai NUMA node:

~~~bash
./numa_first_touch
numactl --cpunodebind=0 --membind=0 ./numa_first_touch
numactl --cpunodebind=0,1 --interleave=0,1 ./numa_first_touch
~~~

Quan sát thời gian, CPU utilization và numastat -p trong lúc tiến trình chạy. Nếu chương trình kết thúc quá nhanh, tăng kích thước dữ liệu hoặc thêm thời gian chờ chỉ trong bản lab. Không so sánh các lần chạy với số thread hoặc đầu vào khác nhau.

### Câu hỏi phân tích

1. Vì sao máy có 32 logical CPU chưa chắc có 32 core vật lý?
2. Một thread ở node 0 đọc trang nằm ở node 1 phải đi qua thành phần nào?
3. Vì sao khởi tạo toàn bộ mảng trên một thread có thể làm các thread khác truy cập remote?
4. Khi nào interleave có thể tốt hơn first-touch local?
5. Tại sao tăng số core không giúp nhiều nếu workload đã bão hòa memory bandwidth?
6. False sharing khác data race như thế nào?
7. CPU affinity có thể cải thiện locality nhưng cũng gây bất lợi trong trường hợp nào?
8. Vì sao topology vNUMA trong guest cần được đối chiếu với host?

## 31. Ghi nhớ

Máy đơn lõi có một core thực thi; máy đa lõi có nhiều core, thường trong một package; hệ đa bộ xử lý có nhiều processor/package cùng hoạt động. SMT tạo nhiều logical CPU context trên một core và không tương đương thêm core vật lý. SMP mô tả mô hình nhiều processor cùng chia sẻ bộ nhớ; UMA và NUMA mô tả đặc tính truy cập bộ nhớ theo vị trí.

Trong NUMA, mỗi node có CPU và RAM local; truy cập remote qua interconnect thường có độ trễ cao hơn và có thể tranh chấp băng thông. ccNUMA phối hợp cache coherence giữa các node nhưng ứng dụng vẫn cần đồng bộ đúng. Scheduler, CPU affinity, first-touch và memory policy ảnh hưởng locality; Linux cung cấp lscpu, numactl, numastat và taskset để quan sát, thử nghiệm.

Hiệu năng đa lõi bị giới hạn bởi phần tuần tự, đồng bộ, cache coherence, memory bandwidth và remote access. **Hãy xác định topology trước, đặt thread gần dữ liệu phù hợp, đo trên workload thực tế rồi mới chọn policy NUMA hoặc pin CPU.**

# Ảnh hưởng của hạn mức CPU, tải hệ thống và vị trí bộ nhớ

Một chương trình có thể tạo nhiều luồng và chia công việc rất tốt nhưng vẫn chạy chậm khi được triển khai trên máy có giới hạn CPU, đang chịu tải từ các ứng dụng khác hoặc truy cập dữ liệu nằm xa CPU đang thực thi. Hiệu năng khi đó không chỉ phụ thuộc vào thuật toán hay số luồng của chương trình; nó còn phụ thuộc vào cách hệ điều hành phân phối thời gian CPU, giới hạn tài nguyên của tiến trình và vị trí vật lý của dữ liệu.

Ba yếu tố cần xem xét cùng nhau là:

- **Hạn mức CPU (CPU limits):** tiến trình hoặc nhóm tiến trình được phép sử dụng bao nhiêu năng lực xử lý trong một khoảng thời gian và trên những CPU nào.
- **Tải hệ thống (system load):** mức cạnh tranh tài nguyên giữa các luồng, tiến trình và dịch vụ đang hoạt động.
- **Vị trí bộ nhớ (memory locality):** dữ liệu nằm ở cache, node bộ nhớ hay vùng vật lý nào so với CPU đang truy cập.

Bài học thuộc chương **Lập lịch** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các khái niệm áp dụng cho ứng dụng đa luồng, dịch vụ, worker pool, tiến trình trong container/VM và hệ thống đa lõi; chi tiết hạn mức, scheduler và chính sách NUMA phụ thuộc hệ điều hành cùng nền tảng phần cứng.

## 1. Vì sao số luồng không quyết định trực tiếp hiệu năng?

Một luồng chỉ có thể thực thi khi được scheduler cấp một CPU logic. Nếu có nhiều luồng runnable hơn số CPU logic sẵn sàng phục vụ chúng, các luồng phải chờ lượt hoặc chia sẻ thời gian.

Ví dụ, một ứng dụng tạo 32 worker nhưng môi trường chỉ cấp cho nó năng lực xử lý tương đương 2 CPU. Nếu công việc chủ yếu tính toán, 32 worker không thể thực thi đồng thời trên 32 CPU; chúng phải tranh nhau khoảng năng lực được cấp.

~~~mermaid
flowchart TD
    A["Ứng dụng tạo nhiều worker"] --> B["Các worker trở thành runnable"]
    B --> C["Scheduler và giới hạn CPU"]
    C --> D{"Năng lực CPU còn sẵn sàng?"}
    D -- "Có" --> E["Một số worker được chạy"]
    D -- "Không" --> F["Worker chờ trong hàng đợi"]
    E --> G["Hoàn thành một phần công việc / chờ / bị preempt"]
    G --> C
    F --> C
~~~

Số worker là một quyết định ở cấp ứng dụng hoặc runtime; số CPU được phép dùng và thời điểm được chạy lại do hệ thống cùng chính sách tài nguyên quyết định. Tạo thêm worker có thể tăng concurrency cho công việc đang chờ I/O, nhưng có thể làm tăng context switch, contention và bộ nhớ khi công việc chủ yếu dùng CPU.

## 2. Phân biệt CPU capacity, CPU limit và CPU availability

Các thuật ngữ này có liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa |
| --- | --- |
| **CPU capacity** | Năng lực xử lý mà phần cứng có thể cung cấp, xét theo số lõi, tốc độ và đặc điểm CPU. |
| **CPU availability** | Năng lực CPU hiện có thể sử dụng sau khi xét các giới hạn, affinity, tải cạnh tranh và trạng thái hệ thống. |
| **CPU limit / quota** | Mức sử dụng CPU tối đa hoặc ngân sách CPU mà một tiến trình/nhóm được phép tiêu thụ theo chính sách. |
| **CPU request / weight / shares** | Mức ưu tiên tương đối hoặc trọng số phân phối CPU khi có cạnh tranh; thường không phải giới hạn cứng. |
| **CPU affinity / cpuset** | Tập CPU mà luồng hoặc nhóm luồng được phép chạy trên đó. |

Một máy có 16 CPU logic không có nghĩa mọi tiến trình đều được dùng cả 16. Tiến trình có thể bị giới hạn ở 2 CPU tương đương, bị ràng buộc vào một nhóm CPU hoặc phải chia sẻ CPU với các tiến trình khác.

Ngược lại, một tiến trình không đặt CPU limit cứng vẫn có thể chỉ nhận được ít CPU vì hệ thống đang bận hoặc chính sách ưu tiên phân phối phần lớn thời gian cho công việc khác.

## 3. Hạn mức CPU cứng và trọng số phân phối CPU

### 3.1. CPU quota / bandwidth limit

Một số hệ thống giới hạn tổng thời gian CPU mà một nhóm tiến trình được dùng trong một chu kỳ. Đây là giới hạn về **CPU bandwidth**.

Ví dụ khái niệm: một nhóm có ngân sách tương đương 2 CPU trong mỗi chu kỳ. Nhóm có thể dùng ngân sách đó trên một hoặc nhiều CPU được phép chạy; điều này không nhất thiết có nghĩa nhóm được gắn cố định vào đúng hai lõi vật lý.

Khi nhóm tiêu thụ hết ngân sách trước khi chu kỳ tiếp theo bắt đầu, hệ thống có thể throttle nhóm: các luồng bị tạm ngừng chạy cho đến khi ngân sách được làm mới. Vì vậy, có thể xuất hiện khoảng thời gian CPU của máy còn rảnh nhưng nhóm vẫn bị throttle do đã dùng hết quota.

~~~mermaid
sequenceDiagram
    participant Q as Ngân sách CPU
    participant W as Nhóm worker
    participant S as Scheduler
    Q->>W: Cấp ngân sách cho chu kỳ
    W->>S: Các worker yêu cầu thời gian CPU
    S-->>W: Cho chạy và tiêu thụ ngân sách
    W->>Q: Ngân sách đã cạn
    Q-->>S: Throttle nhóm đến chu kỳ tiếp theo
    S-->>W: Cho chạy lại khi có ngân sách mới
~~~

Đây là mô hình của một loại quota theo chu kỳ. Không phải mọi hệ điều hành hoặc nền tảng đều triển khai cùng cách; cần xem cơ chế giới hạn thực tế.

### 3.2. CPU weight / shares

Trọng số CPU thường quyết định cách chia năng lực xử lý tương đối giữa các nhóm khi chúng cùng cạnh tranh. Nhóm có trọng số cao hơn có thể nhận phần CPU lớn hơn nhóm có trọng số thấp hơn trong điều kiện cạnh tranh.

Trọng số thường không phải lời hứa rằng một nhóm luôn nhận đúng một tỷ lệ CPU cố định. Nếu nhóm khác không cần CPU, nhóm đang hoạt động có thể sử dụng phần năng lực còn trống tùy chính sách.

### 3.3. CPU request trong hệ thống điều phối

Một nền tảng điều phối workload có thể phân biệt:

- **Request:** lượng tài nguyên mong muốn hoặc được dùng làm cơ sở lập lịch/đặt chỗ.
- **Limit:** mức tối đa được phép tiêu thụ.

Request không nhất thiết là phần CPU vật lý độc quyền được dành riêng; semantics phụ thuộc nền tảng. Khi đọc cấu hình container hoặc job, cần biết trường nào ảnh hưởng placement, trường nào ảnh hưởng quota và trường nào chỉ ảnh hưởng trọng số.

### 3.4. Không đồng nhất quota với số lõi

Một quota tương đương 2 CPU có thể cho phép một nhóm chạy trên nhiều CPU trong một phần chu kỳ rồi bị throttle, tùy cơ chế. Nó không tự bảo đảm:

- Hai lõi riêng biệt luôn dành cho nhóm.
- Mỗi worker có một lõi cố định.
- Độ trễ của từng tác vụ ổn định.
- Hai CPU tương đương có cùng hiệu năng vật lý.

Vì vậy, khi thiết kế worker pool, nên xét ngân sách CPU thực tế và đo hành vi throttle, thay vì chỉ đọc số CPU logic mà máy báo.

## 4. CPU affinity và tập CPU được phép chạy

**CPU affinity** là ràng buộc một luồng hoặc tiến trình vào một tập CPU được phép chạy. **Cpuset** hoặc cơ chế tương tự có thể giới hạn tập CPU khả dụng cho một nhóm.

Affinity có thể hữu ích khi:

- Muốn giảm di chuyển luồng giữa các CPU.
- Muốn giữ worker gần dữ liệu hoặc thiết bị gắn với một CPU/node.
- Muốn tách workload nhạy latency khỏi workload khác.
- Muốn benchmark trên một tập CPU có kiểm soát.

Nhưng affinity quá chặt có thể làm giảm khả năng cân bằng tải. Nếu một CPU trong tập bị bận còn CPU khác rảnh nhưng không được phép dùng, luồng có thể phải chờ dù hệ thống còn năng lực xử lý.

Affinity cũng không tự tạo thêm CPU time và không vượt qua CPU quota. Nó chỉ giới hạn nơi luồng được phép chạy.

## 5. Scheduler phân phối CPU như thế nào?

Scheduler của hệ điều hành chọn luồng runnable nào được thực thi trên CPU. Quyết định có thể xét:

- Trạng thái runnable, blocked hoặc waiting.
- Mức ưu tiên và chính sách scheduling.
- Thời gian đã chạy và tính công bằng.
- CPU affinity, nhóm tài nguyên và quota.
- Deadline hoặc yêu cầu thời gian thực nếu được cấu hình.
- Tải trên từng CPU và khả năng cân bằng.

Khi luồng đang chạy bị preempt, chờ I/O hoặc nhường CPU, scheduler có thể chọn luồng khác. Việc chuyển đổi này giúp nhiều luồng cùng tiến triển nhưng có chi phí lưu/khôi phục trạng thái, cập nhật scheduler và ảnh hưởng cache.

### 5.1. Run queue và runnable threads

Một luồng runnable đã sẵn sàng chạy nhưng chưa được cấp CPU. Scheduler hoặc cơ chế tương đương quản lý các luồng này trong hàng đợi theo chính sách của hệ thống.

Nếu số luồng runnable thường xuyên lớn hơn năng lực CPU được phép dùng, thời gian chờ trong run queue có thể tăng. Khi đó, thêm worker có thể chỉ làm hàng đợi dài hơn.

### 5.2. Context switch và migration

- **Context switch:** CPU chuyển từ thực thi một luồng sang luồng khác.
- **Thread migration:** một luồng được chạy trên CPU khác so với CPU trước đó.

Context switch không nhất thiết kéo theo migration; một luồng có thể bị chuyển ra rồi chạy lại trên cùng CPU. Migration có thể làm mất một phần lợi ích cache cục bộ của CPU trước, nhưng cũng giúp scheduler cân bằng tải hoặc đưa luồng tới CPU phù hợp hơn.

Không nên cố loại bỏ mọi context switch hoặc migration. Mục tiêu là tránh mức điều phối không cần thiết và giữ đủ linh hoạt để sử dụng tài nguyên hiệu quả.

## 6. Tải hệ thống ảnh hưởng đến thời gian chạy

**System load** là cách mô tả mức công việc và nhu cầu tài nguyên của hệ thống. Tùy nền tảng, load metric có thể tính các luồng runnable, luồng đang chờ một số loại tài nguyên hoặc các trạng thái khác. Vì vậy, không nên coi một chỉ số load là phần trăm CPU sử dụng.

Một hệ thống có thể có:

- CPU utilization cao do nhiều công việc CPU-bound.
- CPU utilization thấp nhưng latency cao do các luồng chờ I/O.
- Run queue dài do nhiều luồng runnable cạnh tranh CPU.
- Memory pressure khiến tiến trình chờ reclaim hoặc page-in.
- I/O contention khiến worker bị block dù CPU còn rảnh.
- Lock contention khiến nhiều luồng chờ một vùng tới hạn.

### 6.1. CPU-bound và I/O-bound

| Loại công việc | Đặc điểm | Tác động tới scheduling |
| --- | --- | --- |
| **CPU-bound** | Chủ yếu cần thời gian tính toán trên CPU. | Nhiều worker hơn CPU capacity có thể tăng cạnh tranh và run queue. |
| **I/O-bound** | Thường chờ mạng, đĩa hoặc dịch vụ khác. | Có thể cần nhiều tác vụ đồng thời, nhưng không nhất thiết cần một thread hệ điều hành cho mỗi tác vụ. |
| **Memory-bound** | Bị giới hạn bởi độ trễ hoặc băng thông bộ nhớ. | Thêm worker có thể làm tăng tranh chấp memory bandwidth mà throughput không tăng. |
| **Lock-bound** | Thường chờ khóa hoặc đồng bộ. | Thêm worker có thể làm tăng contention và thời gian chờ. |

Một ứng dụng thường kết hợp nhiều loại công việc. Cần profile từng giai đoạn để hiểu worker đang tính toán, chờ I/O, chờ lock hay chờ dữ liệu từ bộ nhớ.

### 6.2. Tải cạnh tranh từ tiến trình khác

Scheduler phân phối CPU giữa các luồng thuộc nhiều tiến trình. Một dịch vụ có thể chạy nhanh trong môi trường thử nghiệm riêng nhưng chậm khi triển khai cùng database, agent giám sát, sidecar hoặc workload khác.

Ngay cả khi ứng dụng không thay đổi số worker, thời gian chờ CPU có thể tăng do:

- Tiến trình khác tiêu thụ CPU.
- Nhóm workload khác có trọng số hoặc ưu tiên cao hơn.
- CPU bị giới hạn bởi quota ở cấp container/job.
- CPU affinity khiến ứng dụng chỉ dùng được một tập CPU nhỏ.
- VM bị cạnh tranh CPU với các máy ảo khác hoặc bị hypervisor trì hoãn.

Trong môi trường ảo hóa, **CPU steal time** hoặc metric tương đương có thể cho biết thời gian máy ảo muốn chạy nhưng hypervisor chưa cấp CPU. Tên và cách đo phụ thuộc nền tảng.

## 7. Hạn mức CPU có thể làm tăng latency như thế nào?

CPU quota thường được xét theo một khoảng thời gian. Nếu workload tạo burst ngắn và dùng hết quota sớm, các worker có thể bị throttle phần còn lại của chu kỳ. Điều này làm latency không đều:

- Một số yêu cầu đầu chu kỳ được xử lý nhanh.
- Nhóm worker dùng hết ngân sách.
- Các yêu cầu đến sau phải chờ đến khi quota được làm mới.
- Độ trễ tăng dù máy chủ còn CPU vật lý rảnh ở thời điểm đó.

Với workload tương tác hoặc deadline nhạy cảm, cần đo phân phối latency, đặc biệt p95/p99, thay vì chỉ nhìn throughput trung bình hoặc CPU utilization trung bình.

## 8. Vị trí bộ nhớ và locality

CPU có thể truy cập dữ liệu ở nhiều tầng với chi phí khác nhau:

1. Thanh ghi CPU.
2. Cache gần lõi như L1/L2.
3. Cache dùng chung hoặc cache tầng cuối.
4. Bộ nhớ chính (DRAM).
5. Bộ nhớ ở NUMA node khác hoặc vùng có chi phí truy cập cao hơn.
6. Dữ liệu cần nạp từ thiết bị lưu trữ khi chưa resident trong RAM.

**Memory locality** mô tả mức độ gần gũi về mặt truy cập giữa CPU đang chạy và vùng dữ liệu. Dữ liệu ở cache hoặc node bộ nhớ gần có thể được truy cập nhanh hơn dữ liệu ở node xa.

### 8.1. Cache locality

Nếu một worker liên tục xử lý cùng một vùng dữ liệu, cache của CPU có thể giữ những dòng dữ liệu cần thiết. Nếu worker bị di chuyển sang CPU khác, cache của CPU mới có thể chưa chứa dữ liệu đó và phải nạp lại từ tầng cache khác hoặc RAM.

Điều này không có nghĩa migration luôn xấu. CPU mới có thể rảnh hơn, hoặc dữ liệu đã nằm trong cache dùng chung. Scheduler phải cân bằng giữa tải CPU và lợi ích locality.

### 8.2. NUMA locality

Trên máy **NUMA (Non-Uniform Memory Access)**, bộ nhớ được chia thành các node gắn với nhóm CPU. Một CPU truy cập bộ nhớ local của node mình thường có độ trễ/băng thông thuận lợi hơn truy cập bộ nhớ ở node khác qua liên kết liên node.

~~~mermaid
flowchart TB
    subgraph N0["NUMA node 0"]
        C0["CPU cores 0..N"]
        M0["Local memory 0"]
        C0 <--> M0
    end
    subgraph N1["NUMA node 1"]
        C1["CPU cores N+1..M"]
        M1["Local memory 1"]
        C1 <--> M1
    end
    C0 <-->|"Remote access qua interconnect"| M1
    C1 <-->|"Remote access qua interconnect"| M0
~~~

Sơ đồ minh họa hai node. Số node, cấu trúc kết nối, độ trễ và băng thông phụ thuộc máy. Một hệ thống nhỏ có thể không có NUMA hoặc hệ điều hành có thể trình bày topology khác với cách nhìn vật lý đơn giản.

### 8.3. Remote memory access

Nếu luồng chạy trên node 0 nhưng dữ liệu được cấp phát trên node 1, các lần truy cập có thể phải đi qua liên kết giữa node. Khi truy cập lặp lại trên lượng dữ liệu lớn, chi phí remote access có thể ảnh hưởng latency và băng thông.

Một chương trình có thể có CPU utilization cao nhưng throughput thấp vì worker phải chờ dữ liệu từ bộ nhớ. Tăng số worker đôi khi làm tình trạng tệ hơn nếu tất cả cùng tạo thêm lưu lượng tới một node hoặc một vùng nhớ.

## 9. First-touch và chính sách đặt trang bộ nhớ

Trên nhiều hệ thống NUMA, trang bộ nhớ có thể được đặt vào node theo chính sách cấp phát; một chính sách thường gặp là **first-touch**: node của CPU đầu tiên ghi hoặc chạm vào trang có ảnh hưởng đến vị trí trang được cấp.

Ví dụ:

1. Một luồng khởi tạo toàn bộ mảng lớn trên node 0.
2. Các worker sau đó được chạy trên node 0 và node 1.
3. Worker ở node 1 truy cập phần dữ liệu đã được đặt trên node 0.
4. Một phần lớn truy cập trở thành remote memory access.

Nếu dữ liệu được phân vùng theo worker, có thể khởi tạo từng phần trên node nơi worker tương ứng sẽ xử lý. Tuy nhiên, chính sách first-touch không phải quy tắc phổ quát cho mọi OS/allocator; một số hệ thống dùng interleave, explicit NUMA policy hoặc cơ chế riêng.

### 9.1. CPU affinity và memory affinity cần phối hợp

Gắn worker vào một tập CPU mà không xét nơi dữ liệu nằm có thể làm worker truy cập bộ nhớ xa. Ngược lại, đặt dữ liệu trên node gần nhưng cho phép worker di chuyển tự do sang node khác cũng có thể làm locality thay đổi.

Một thiết kế NUMA-aware thường phối hợp:

- Phân vùng dữ liệu theo node.
- Gắn nhóm worker với CPU thuộc node tương ứng khi có lợi.
- Cấp phát/first-touch dữ liệu trên node đó.
- Giảm chia sẻ và cập nhật xuyên node ở đường nóng.
- Cho phép scheduler cân bằng tải khi một node quá bận.

## 10. Thread migration và dữ liệu cục bộ

Khi một luồng di chuyển giữa các CPU:

- Cache riêng của CPU trước có thể không còn được tận dụng.
- Cache của CPU mới có thể phải nạp lại working set.
- Dữ liệu trong NUMA node cũ có thể trở thành remote đối với CPU mới.
- Tài nguyên gắn với CPU hoặc node có thể cần truy cập qua liên kết khác.

CPU affinity có thể giảm một số lần migration và cải thiện locality trong workload ổn định. Nhưng pinning quá chặt có thể gây mất cân bằng: một CPU bận trong khi CPU khác rảnh, còn worker bị giới hạn không thể chuyển sang nơi rảnh.

Một cách trung gian là pin theo nhóm CPU hoặc NUMA node thay vì một CPU duy nhất. Điều này giữ worker trong vùng locality tương đối gần nhưng vẫn cho scheduler một mức linh hoạt.

## 11. Memory pressure cũng ảnh hưởng đến scheduling

Khi bộ nhớ vật lý chịu áp lực, hệ thống có thể cần:

- Thu hồi page cache hoặc các trang có thể reclaim.
- Ghi dữ liệu bẩn xuống lưu trữ.
- Nạp trang trở lại khi tiến trình truy cập.
- Di chuyển hoặc compact vùng nhớ theo cơ chế nền tảng.
- Từ chối cấp phát hoặc kết thúc tiến trình khi vượt giới hạn.

Nếu worker truy cập trang không resident, nó có thể bị block trong lúc hệ thống xử lý page fault hoặc I/O. CPU có thể được cấp cho worker khác trong thời gian đó; khi trang sẵn sàng, worker được đánh thức.

Vì vậy, workload có thể chậm dù CPU limit không thay đổi. Nguyên nhân nằm ở memory pressure, page fault, swap hoặc giới hạn bộ nhớ.

Trong runtime có garbage collection, memory pressure cũng có thể làm tăng tần suất hoặc chi phí thu gom. Đây là tương tác ở cấp runtime; không phải mọi ứng dụng hoặc mọi allocator đều có GC.

## 12. CPU capacity, memory bandwidth và điểm bão hòa

Thêm worker chỉ giúp tăng throughput khi còn tài nguyên phù hợp. Nếu workload bị giới hạn bởi băng thông bộ nhớ, thêm CPU không tạo thêm băng thông DRAM tương ứng.

Ví dụ, nhiều worker cùng quét các mảng lớn có thể khiến bộ điều khiển bộ nhớ đạt gần giới hạn. Khi đó:

- CPU utilization có thể vẫn cao.
- Throughput tăng ít hoặc không tăng khi thêm worker.
- Độ trễ truy cập bộ nhớ có thể tăng.
- Cache miss và memory traffic có thể tăng.

Một workload khác có thể bị giới hạn bởi quota CPU, trong khi bộ nhớ vẫn còn dư. Cần phân biệt **CPU-bound**, **memory-bandwidth-bound**, **latency-bound** và **I/O-bound** trước khi thay đổi số worker.

## 13. CPU limit và kích thước worker pool

Kích thước worker pool nên xét năng lực CPU thực tế, loại công việc và giới hạn tài nguyên.

### 13.1. Công việc CPU-bound

Với công việc chủ yếu tính toán, số worker runnable quá lớn so với CPU capacity thường làm tăng:

- Thời gian chờ run queue.
- Context switch.
- Cạnh tranh cache và memory bandwidth.
- Khả năng bị throttle khi có quota.

Một pool gần với năng lực CPU sẵn có có thể là điểm bắt đầu để benchmark. Nhưng không có công thức duy nhất: CPU có thể khác hiệu năng, worker có thể chờ lock, và một số giai đoạn có thể không dùng CPU liên tục.

### 13.2. Công việc I/O-bound

Với tác vụ thường xuyên chờ mạng hoặc lưu trữ, số tác vụ đồng thời có thể lớn hơn số CPU. Tuy nhiên, không nhất thiết phải tạo một thread hệ điều hành cho mỗi tác vụ; event loop, asynchronous I/O hoặc pool có giới hạn có thể quản lý concurrency với chi phí thấp hơn.

### 13.3. Pool cần nhận biết hạn mức

Nếu ứng dụng chạy trong container hoặc job có CPU quota, việc lấy số CPU logic của host rồi tạo pool theo con số đó có thể dẫn đến oversubscription. Runtime hoặc ứng dụng nên dùng thông tin về CPU được phép sử dụng nếu nền tảng cung cấp, đồng thời theo dõi quota/throttling thực tế.

Không nên chỉ đọc một giá trị tại startup rồi coi đó là bất biến nếu giới hạn có thể thay đổi khi workload được điều phối hoặc cấu hình lại.

## 14. Ví dụ: worker pool trong container có CPU quota

Giả sử host có 16 CPU logic, nhưng container của dịch vụ được cấp ngân sách CPU tương đương 2 CPU. Ứng dụng khởi tạo 16 worker CPU-bound vì đọc được 16 CPU từ thông tin host.

Điều có thể xảy ra:

1. Nhiều worker trở thành runnable cùng lúc.
2. Scheduler phân phối các worker trên tập CPU được phép.
3. Nhóm nhanh chóng tiêu thụ hết quota trong chu kỳ.
4. Nhóm bị throttle đến khi ngân sách được làm mới.
5. Run queue và latency tăng; thêm worker không tăng tổng CPU time được phép.

Một hướng điều chỉnh:

- Lấy giới hạn CPU hiệu lực của container/job nếu có thể.
- Thử pool nhỏ hơn cho công việc CPU-bound.
- Đo số lần và thời gian throttling.
- Dùng queue có backpressure để không tạo quá nhiều công việc runnable.
- Tách tác vụ I/O-bound khỏi worker tính toán nếu cần.

Đây là ví dụ minh họa; cách container báo CPU quota và cách runtime nhận biết nó tùy nền tảng.

## 15. Ví dụ: NUMA và khởi tạo dữ liệu

Giả sử máy có hai NUMA node, mỗi node có một nhóm CPU và bộ nhớ local. Ứng dụng xử lý mảng lớn bằng hai nhóm worker:

~~~text
Group 0:
    workers run on NUMA node 0
    process data partition 0

Group 1:
    workers run on NUMA node 1
    process data partition 1
~~~

Nếu một luồng trên node 0 khởi tạo cả hai partition, trang của cả hai vùng có thể được đặt gần node 0 theo first-touch policy. Worker node 1 sau đó đọc/ghi partition 1 từ xa.

Một cách bố trí khác:

~~~text
Node 0 worker initializes and processes partition 0
Node 1 worker initializes and processes partition 1

Each group mostly accesses its local partition
Results are combined at a controlled aggregation point
~~~

Thiết kế này có thể giảm remote access nhưng cần cân bằng tải. Nếu partition 0 có nhiều việc hơn partition 1, việc giữ worker cố định theo node có thể làm node 0 quá tải trong khi node 1 rảnh. Có thể cần chia nhỏ công việc, steal task có kiểm soát hoặc cân bằng dữ liệu theo node.

## 16. Đo lường: cần quan sát nhiều lớp cùng lúc

Không nên kết luận nguyên nhân chỉ từ một chỉ số CPU utilization. Một bộ quan sát hữu ích gồm:

| Nhóm | Chỉ số cần xem | Câu hỏi |
| --- | --- | --- |
| CPU capacity | CPU logic, CPU quota, cpuset/affinity | Tiến trình thực sự được dùng những CPU nào và bao nhiêu năng lực? |
| CPU use | CPU time, utilization theo CPU/nhóm | Công việc có đang sử dụng hết ngân sách được cấp không? |
| Throttling | Thời gian/số lần bị throttle | Có lúc nào nhóm hết quota dù máy còn năng lực? |
| Scheduling | Run queue, runnable time, context switches | Worker chờ CPU bao lâu? |
| Migration | Thread migrations, CPU affinity | Luồng có di chuyển nhiều giữa CPU hoặc node không? |
| VM | Steal time hoặc metric tương đương | Hypervisor có trì hoãn cấp CPU cho VM không? |
| Memory locality | NUMA local/remote access, page placement | Worker có truy cập dữ liệu ở node xa không? |
| Memory pressure | Page faults, reclaim, swap, allocation failures | Worker có bị chờ do thiếu bộ nhớ hoặc nạp trang không? |
| Memory bandwidth | DRAM traffic, bandwidth utilization | Workload có đạt giới hạn băng thông bộ nhớ không? |
| Application | Throughput, p50/p95/p99 latency, queue depth | Hiệu năng người dùng có thay đổi tương ứng không? |

Tên metric và độ chính xác của chúng phụ thuộc hệ điều hành, hypervisor, CPU và công cụ quan sát.

### 16.1. Đọc CPU utilization đúng cách

CPU utilization cao có thể biểu thị workload đang tận dụng tốt CPU, nhưng cũng có thể là spin loop, lock contention hoặc xử lý quá nhiều công việc điều phối.

CPU utilization thấp không đồng nghĩa hệ thống rảnh. Luồng có thể đang chờ I/O, page fault, lock hoặc bị giới hạn ở một CPU trong khi các CPU khác không được phép dùng.

Hãy ghép CPU utilization với run queue, throttle time, blocked time và latency để hiểu phần thời gian còn lại được dùng vào đâu.

### 16.2. Đọc load metric đúng cách

Load average hoặc metric tương tự không phải phần trăm CPU. Một giá trị load cần được diễn giải cùng số CPU khả dụng, trạng thái luồng được tính vào metric và loại workload.

Load cao trên máy nhiều CPU có thể vẫn cho phép nhiều công việc chạy; load thấp trên nhóm CPU bị giới hạn hẹp vẫn có thể đi kèm thời gian chờ đáng kể. Cần xem metric theo định nghĩa của hệ thống.

## 17. Quy trình chẩn đoán một dịch vụ chạy chậm

Khi latency tăng hoặc throughput không đạt mục tiêu, có thể kiểm tra theo thứ tự:

1. **Xác nhận workload:** cùng dữ liệu đầu vào, số yêu cầu và điều kiện đo hay không?
2. **Xác định CPU capacity hiệu lực:** số CPU được phép dùng, quota, weight và affinity là gì?
3. **Đo throttling:** nhóm có bị giới hạn CPU theo chu kỳ không?
4. **Kiểm tra scheduler:** run queue, runnable wait, context switch và migration có tăng không?
5. **Phân loại công việc:** CPU-bound, I/O-bound, memory-bound hay lock-bound?
6. **Kiểm tra locality:** worker chạy trên node nào và dữ liệu nằm ở đâu?
7. **Kiểm tra memory pressure:** có page fault, reclaim, swap hoặc cấp phát thất bại không?
8. **Đo ứng dụng:** throughput, queue depth và p95/p99 latency thay đổi thế nào?
9. **Thử một thay đổi có kiểm soát:** giảm pool, đổi affinity, phân vùng dữ liệu hoặc điều chỉnh batch.
10. **Đo lại cùng điều kiện:** xác nhận lợi ích và kiểm tra tác động phụ.

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| CPU máy còn rảnh nhưng dịch vụ bị ngừng chạy theo đợt | CPU quota đã cạn và nhóm bị throttle | Kiểm tra quota period và throttled time. |
| Nhiều worker nhưng throughput không tăng | Oversubscription, run queue hoặc lock contention | So sánh pool size, runnable wait và lock profile. |
| CPU thấp nhưng latency cao | I/O, page fault, lock hoặc CPU affinity quá hẹp | Xem blocked time, wait reason và tập CPU được phép. |
| Chạy nhanh trên một socket, chậm trên nhiều socket | NUMA remote access hoặc coherence traffic | Kiểm tra page placement và local/remote memory. |
| Hiệu năng giảm sau khi thêm worker | Memory bandwidth hoặc cache contention | Đo DRAM traffic, cache events và throughput. |
| Latency p99 cao theo chu kỳ | CPU throttling, reclaim hoặc tác vụ nền | Đối chiếu timeline quota, memory pressure và latency. |
| VM chậm dù host có CPU rảnh | Hypervisor scheduling/steal hoặc giới hạn VM | Kiểm tra metric phía guest và host nếu có. |
| Một node CPU bận, node khác rảnh | Affinity/partition mất cân bằng | Xem cpuset, worker placement và phân phối công việc. |

## 18. Chiến lược cải thiện hiệu năng

### 18.1. Điều chỉnh số worker theo CPU capacity

Với công việc CPU-bound, bắt đầu bằng một pool có kích thước gần năng lực CPU hiệu lực rồi benchmark. Nếu worker thường xuyên chờ I/O, có thể cần concurrency lớn hơn nhưng nên cân nhắc tác vụ bất đồng bộ và backpressure.

### 18.2. Hạn chế công việc runnable không cần thiết

Queue có giới hạn, admission control và backpressure giúp ứng dụng không tạo vô hạn công việc chờ CPU. Điều này có thể giảm latency và bộ nhớ ngay cả khi throughput tối đa không đổi.

### 18.3. Dùng affinity có chọn lọc

Affinity có thể giảm migration và giữ worker gần dữ liệu, nhưng chỉ nên áp dụng sau khi đo. Cần để lại đủ linh hoạt cho scheduler cân bằng tải, đặc biệt khi các worker có thời gian xử lý không đồng đều.

### 18.4. Phân vùng dữ liệu theo NUMA node

Với workload lớn trên máy NUMA, chia dữ liệu theo node và khởi tạo tại node xử lý có thể giảm remote access. Cần kiểm tra workload có cân bằng giữa các node và cách tổng hợp kết quả.

### 18.5. Giảm memory pressure

Giảm working set, tránh giữ buffer quá lâu, tái sử dụng vùng nhớ phù hợp và giới hạn queue có thể giảm reclaim/page-in. Với runtime có GC, cần quan sát thêm allocation rate và thời gian GC.

### 18.6. Giảm chia sẻ trạng thái nóng

Sharding, local accumulation, batching và cấu trúc dữ liệu ít tranh chấp có thể giảm cache coherence traffic và lock contention. Đây là tối ưu ở cấp dữ liệu, bổ sung cho tối ưu scheduling.

### 18.7. Đo cả throughput và tail latency

Tăng throughput trung bình đôi khi làm p99 xấu đi do hàng đợi dài hoặc burst quota. Với dịch vụ tương tác, cần chọn cấu hình đáp ứng cả throughput và mục tiêu latency.

## 19. Những đánh đổi khi pin luồng và đặt dữ liệu

| Lựa chọn | Lợi ích tiềm năng | Rủi ro/đánh đổi |
| --- | --- | --- |
| Pin worker vào một CPU | Giảm migration, locality ổn định | CPU đó có thể quá tải trong khi CPU khác rảnh |
| Pin worker vào một NUMA node | Tăng khả năng dùng bộ nhớ local | Có thể mất cân bằng tải giữa các node |
| First-touch theo worker | Đặt trang gần nơi xử lý | Phụ thuộc policy; khởi tạo sai luồng có thể đặt trang sai node |
| Pool nhỏ hơn | Giảm oversubscription và queueing | Có thể không che được latency I/O |
| Pool lớn hơn | Tăng concurrency cho tác vụ chờ | Tăng bộ nhớ, context switch và contention |
| Interleave bộ nhớ | Phân tán traffic qua nhiều node | Một worker có thể thường xuyên truy cập remote memory |
| Local accumulation | Giảm ghi dùng chung | Cần bước merge và bộ nhớ cho trạng thái cục bộ |

Không có cấu hình tối ưu cho mọi máy và mọi workload. Cần xem topology, quota, đặc điểm dữ liệu và mục tiêu dịch vụ.

## 20. Ví dụ xuyên suốt: dịch vụ xử lý ảnh trên máy đa socket

Một dịch vụ nhận ảnh, giải mã, áp dụng bộ lọc và lưu kết quả. Nó chạy trên máy hai NUMA node và được triển khai trong container có CPU limit.

Các giai đoạn có đặc điểm khác nhau:

- Nhận ảnh: thường chờ mạng, thiên về I/O-bound.
- Giải mã và lọc: dùng CPU và truy cập buffer lớn.
- Lưu kết quả: chờ I/O.
- Cache ảnh: giữ dữ liệu có thể được nhiều worker đọc.

Nếu ứng dụng tạo một thread cho mỗi yêu cầu, số thread có thể tăng cao trong lúc nhiều yêu cầu chờ. Nếu pool CPU-bound lấy số CPU logic của host thay vì quota container, nhóm có thể bị oversubscribe và throttle.

Một cách tổ chức có thể là:

1. Giới hạn số yêu cầu đang xử lý bằng admission control.
2. Dùng cơ chế I/O bất đồng bộ hoặc pool phù hợp cho nhận/lưu dữ liệu.
3. Dùng pool tính toán có kích thước dựa trên CPU capacity hiệu lực.
4. Phân vùng buffer theo worker hoặc NUMA node nếu profiling cho thấy remote access đáng kể.
5. Khởi tạo buffer trên node sẽ xử lý nó, nếu chính sách bộ nhớ hỗ trợ.
6. Đo throttling, run queue, memory bandwidth, NUMA locality và p99 latency.

Sau khi thay đổi, cần xác minh cả throughput lẫn tail latency. Nếu pool nhỏ hơn giảm throttling nhưng làm queue chờ dài, cần điều chỉnh admission control hoặc tách giai đoạn I/O khỏi tính toán.

## 21. Những ngộ nhận thường gặp

**“Máy có 16 CPU thì ứng dụng có thể dùng 16 CPU.”** Không nhất thiết. Quota, cpuset, affinity, VM và chính sách hệ thống có thể giới hạn năng lực hiệu lực.

**“CPU quota tương đương số lõi được dành riêng.”** Không. Quota có thể là ngân sách CPU theo chu kỳ, không phải lõi độc quyền cố định.

**“CPU weight là giới hạn cứng.”** Không. Trọng số thường quyết định phân phối tương đối khi có cạnh tranh; semantics tùy nền tảng.

**“CPU utilization thấp nghĩa là ứng dụng không bị giới hạn CPU.”** Không. Ứng dụng có thể bị giới hạn vào một tập CPU nhỏ, bị throttle theo chu kỳ hoặc đang chờ tài nguyên khác.

**“Tạo nhiều worker luôn tận dụng CPU tốt hơn.”** Không. Worker CPU-bound dư thừa có thể tăng run queue, context switch và contention.

**“Pin worker vào CPU luôn nhanh hơn.”** Không. Pinning có thể giảm migration nhưng làm mất cân bằng tải và ngăn worker dùng CPU rảnh khác.

**“NUMA chỉ quan trọng với hệ thống rất lớn.”** Không. Khi dữ liệu lớn và truy cập thường xuyên, remote memory access có thể ảnh hưởng rõ trên máy đa socket hoặc nền tảng NUMA.

**“CPU affinity tự đặt dữ liệu vào bộ nhớ local.”** Không. CPU placement và memory placement là hai chính sách liên quan nhưng khác nhau.

**“First-touch luôn quyết định vị trí trang trên mọi hệ thống.”** Không. Đây là một policy phổ biến ở một số môi trường; hệ thống có thể dùng policy khác hoặc cho phép chỉ định tường minh.

**“CPU còn rảnh thì nhóm bị throttle là không thể xảy ra.”** Có thể xảy ra với quota theo chu kỳ: nhóm đã dùng hết ngân sách được cấp dù CPU vật lý còn rảnh.

## 22. Câu hỏi tự kiểm tra

**Tình huống 1.** Host có 16 CPU logic, container được giới hạn ở mức tương đương 2 CPU. Ứng dụng tạo 16 worker CPU-bound. Vì sao throughput có thể không tăng?

Vì nhóm chỉ có ngân sách CPU tương đương 2 CPU. Các worker phải cạnh tranh ngân sách, tạo run queue và có thể bị throttle khi quota cạn. Thêm worker không tăng tổng CPU time được phép.

**Tình huống 2.** Một nhóm bị throttle dù một số CPU trên host đang rảnh. Có thể giải thích thế nào?

Với quota theo chu kỳ, nhóm có thể đã tiêu thụ hết ngân sách trong chu kỳ hiện tại. Hệ thống tạm throttle nhóm đến khi ngân sách được làm mới; CPU rảnh không tự xóa giới hạn quota.

**Tình huống 3.** Worker chạy trên NUMA node 1 nhưng buffer được khởi tạo trên node 0. Điều gì có thể xảy ra?

Worker có thể phải truy cập remote memory qua liên kết giữa node, làm tăng latency hoặc tranh chấp băng thông. Có thể phân vùng và khởi tạo dữ liệu gần node xử lý nếu workload và policy cho phép.

**Tình huống 4.** Pin tất cả worker vào một node có luôn cải thiện hiệu năng không?

Không. Nó có thể tăng locality nhưng cũng tập trung tải vào một node, khiến node đó quá tải trong khi node khác rảnh. Cần đo cả locality và cân bằng tải.

**Tình huống 5.** CPU utilization thấp nhưng p99 latency cao. Nên xem gì tiếp theo?

Kiểm tra blocked time, I/O, lock contention, page faults, CPU affinity, quota/throttling theo chu kỳ và queue depth. CPU utilization riêng lẻ không giải thích đầy đủ thời gian chờ.

**Tình huống 6.** Một workload quét mảng lớn không tăng throughput khi tăng worker, dù còn CPU capacity. Nguyên nhân nào cần kiểm tra?

Có thể đã đạt giới hạn memory bandwidth hoặc gặp NUMA remote access/cache contention. Cần đo DRAM traffic, vị trí trang và local/remote access trước khi thêm worker.

## Tổng kết

Hiệu năng lập lịch phụ thuộc vào **năng lực CPU thực sự được cấp, mức cạnh tranh của hệ thống và vị trí dữ liệu mà luồng truy cập**. CPU quota có thể throttle nhóm theo chu kỳ; CPU weight ảnh hưởng phân phối tương đối; affinity giới hạn nơi luồng được chạy. Tải hệ thống có thể làm tăng thời gian chờ dù ứng dụng không đổi số worker.

Trên hệ thống đa lõi hoặc NUMA, thread migration và memory placement còn ảnh hưởng cache locality, remote memory access và băng thông. Muốn cải thiện hiệu năng, cần đo đồng thời CPU capacity, throttling, run queue, migration, memory pressure, NUMA locality, throughput và tail latency. **Kích thước worker pool, CPU affinity và cách phân vùng dữ liệu cần được chọn theo giới hạn cùng topology thực tế**, không chỉ theo số CPU mà máy chủ công bố.

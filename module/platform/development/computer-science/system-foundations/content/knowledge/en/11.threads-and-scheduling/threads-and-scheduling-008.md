# Lập lịch đa lõi, gắn luồng với CPU và cân bằng tải

Máy tính hiện đại thường có nhiều lõi CPU và mỗi lõi có thể hỗ trợ một hoặc nhiều luồng phần cứng. Hệ điều hành phải quyết định luồng phần mềm nào chạy trên CPU logic nào, khi nào chuyển luồng và khi nào di chuyển công việc sang CPU khác. Việc chọn vị trí chạy ảnh hưởng tới mức sử dụng CPU, độ trễ, tính công bằng, cache, bộ nhớ NUMA và năng lượng.

**Lập lịch đa lõi** (*multicore scheduling*) là quá trình phân phối các luồng có thể chạy tới nhiều CPU logic. **CPU affinity** mô tả tập CPU mà một luồng được phép hoặc được ưu tiên chạy trên đó. **Cân bằng tải** (*load balancing*) điều chỉnh vị trí công việc để tránh một CPU quá tải trong khi CPU khác nhàn rỗi. Ba khái niệm liên hệ chặt chẽ: scheduler cần cân bằng tải nhưng cũng phải cân nhắc chi phí di chuyển luồng và dữ liệu.

Bài học thuộc chương **Luồng và lập lịch** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Nội dung kết nối tiến trình, luồng, scheduler, cache CPU, SMT, NUMA và hệ điều hành để giải thích cách một hệ thống đa lõi phân phối công việc. Người học sẽ biết cách đọc CPU topology, hiểu affinity mask, phân tích migration và chọn chính sách phù hợp với workload.

Sau bài này, bạn có thể:

- Phân biệt package, physical core, logical CPU và hardware thread.
- Mô tả cách scheduler phân phối luồng trên hệ thống nhiều CPU.
- Phân biệt global run queue và per-CPU run queue.
- Giải thích CPU affinity, hard affinity và soft affinity.
- Mô tả push balancing, pull balancing và work stealing.
- Phân tích lợi ích và chi phí của CPU migration.
- Giải thích ảnh hưởng của SMT, cache hierarchy và NUMA tới vị trí chạy.
- Nhận diện khác biệt giữa CPU có năng lực đồng nhất và kiến trúc heterogeneous.
- Dùng công cụ hệ điều hành để quan sát topology, affinity và migration.
- Đề xuất cách cân bằng tải mà vẫn giữ locality và độ trễ phù hợp.

## 1. CPU đa lõi và các đơn vị xử lý

Trước khi nói về lập lịch, cần phân biệt các khái niệm phần cứng. Một hệ thống có thể có nhiều socket, mỗi socket có nhiều lõi, và mỗi lõi có thể cung cấp nhiều CPU logic thông qua SMT.

### 1.1. Package, core và logical CPU

- **CPU package/socket:** cụm bộ xử lý vật lý được lắp trên bo mạch chủ.
- **Physical core:** lõi xử lý độc lập bên trong package, có pipeline và một phần tài nguyên thực thi riêng.
- **Logical CPU:** đơn vị mà hệ điều hành nhìn thấy và có thể lập lịch một luồng phần mềm lên đó.
- **Hardware thread/SMT thread:** một luồng phần cứng trong một physical core; một core có thể cung cấp nhiều logical CPU bằng SMT.

Ví dụ một CPU có 8 physical core và SMT 2-way có thể hiển thị 16 logical CPU. Điều đó không có nghĩa máy có hiệu năng tương đương 16 physical core: hai logical CPU cùng core chia sẻ một số tài nguyên như execution units, cache hoặc bandwidth nội bộ.

### 1.2. SMP và hệ thống nhiều bộ xử lý

Trong mô hình **SMP (Symmetric Multiprocessing)**, các CPU có vai trò tương đương và hệ điều hành có thể lập lịch công việc trên bất kỳ CPU nào trong tập được phép, tùy affinity và chính sách.

Các hệ thống hiện đại còn có topology phức tạp:

- Nhiều socket với kết nối liên socket.
- Nhiều cache domain hoặc shared last-level cache.
- Nhiều NUMA node với vùng RAM có độ trễ truy cập khác nhau.
- Core có năng lực khác nhau trong kiến trúc heterogeneous.

Vì vậy, scheduler không chỉ nhìn thấy “có bao nhiêu CPU”; nó còn cần biết CPU nào gần nhau, chia sẻ tài nguyên nào và có năng lực xử lý ra sao.

### 1.3. CPU logic không phải đơn vị hiệu năng đồng nhất

Hai logical CPU có thể khác nhau vì:

- Một logical CPU là SMT sibling của CPU khác.
- Một CPU nằm trên NUMA node khác.
- Một core có xung nhịp hoặc năng lực khác.
- CPU đang bị giới hạn bởi nhiệt độ, power limit hoặc cgroup quota.

Số lượng CPU logic là thông tin cần thiết nhưng chưa đủ để dự đoán throughput.

## 2. Scheduler phân phối luồng như thế nào?

Scheduler chọn một luồng runnable để chạy trên CPU logic. Một luồng đang blocked vì chờ I/O hoặc lock không thể được chọn cho tới khi điều kiện chờ được đáp ứng.

### 2.1. Run queue

**Run queue** là nơi quản lý các luồng đủ điều kiện chạy. Tùy thiết kế hệ điều hành, có thể có:

- Một hàng đợi toàn cục cho nhiều CPU.
- Một run queue riêng cho từng CPU.
- Nhiều hàng đợi theo nhóm, ưu tiên, deadline hoặc scheduling class.

Scheduler chọn luồng từ hàng đợi phù hợp rồi chuyển trạng thái của luồng sang Running.

### 2.2. Global run queue

Với một hàng đợi toàn cục, mọi CPU có thể lấy công việc từ cùng một nguồn.

Ưu điểm:

- Công việc dễ chia sẻ giữa CPU.
- Ít cần cơ chế cân bằng giữa nhiều hàng đợi riêng.
- Một luồng runnable có thể được CPU rảnh lấy ngay.

Nhược điểm:

- Nhiều CPU có thể tranh chấp lock hoặc cấu trúc hàng đợi.
- Việc truy cập cấu trúc toàn cục có thể tạo contention.
- Khó giữ locality nếu luồng liên tục được chạy trên CPU khác nhau.

### 2.3. Per-CPU run queue

Nhiều scheduler hiện đại dùng run queue riêng cho từng CPU hoặc từng nhóm CPU. CPU thường ưu tiên chạy luồng đang nằm trong queue cục bộ của nó.

Ưu điểm:

- Giảm tranh chấp trên một hàng đợi toàn cục.
- Dễ giữ luồng gần cache và dữ liệu đã dùng.
- Có thể cải thiện khả năng mở rộng trên máy nhiều lõi.

Nhược điểm:

- Một CPU có thể có queue dài trong khi CPU khác rảnh.
- Cần cơ chế cân bằng tải để di chuyển luồng.
- Di chuyển luồng có thể làm mất cache locality hoặc NUMA locality.

### 2.4. Luồng được chọn theo nhiều yếu tố

Scheduler có thể xét:

- Mức ưu tiên và scheduling class.
- Thời gian đã chạy, thời gian chờ và fairness.
- CPU affinity và tập CPU khả dụng.
- CPU đang rảnh hay bận.
- Cache topology, NUMA node và SMT sibling.
- Năng lực CPU và trạng thái năng lượng.
- Deadline hoặc giới hạn thời gian thực nếu có.

Không có một thuật toán duy nhất tối ưu cho mọi workload.

## 3. Mục tiêu của lập lịch đa lõi

Một scheduler thường phải cân bằng nhiều mục tiêu có thể xung đột.

### 3.1. Tận dụng CPU

Nếu một CPU có nhiều luồng runnable trong khi CPU khác rảnh, hệ thống có thể chưa tận dụng hết năng lực xử lý. Cân bằng tải giúp phân phối công việc để tăng throughput.

### 3.2. Giảm thời gian chờ và tail latency

Một request tương tác có thể bị chậm nếu thread của nó nằm trong run queue dài. Đưa công việc tới CPU rảnh có thể giảm thời gian chờ, nhưng migration và cache cold có thể làm request tiếp theo chạy chậm hơn.

### 3.3. Fairness

Scheduler cần tránh để một nhóm luồng chiếm CPU quá lâu khiến luồng khác bị đói tài nguyên. Fairness có thể được xét theo thread, process, user, cgroup hoặc scheduling class.

### 3.4. Giữ locality

Luồng thường chạy hiệu quả hơn trên CPU gần dữ liệu và cache mà nó đã sử dụng. Scheduler có thể ưu tiên giữ luồng ở CPU cũ nếu việc di chuyển không đem lại lợi ích đủ lớn.

### 3.5. Năng lượng và nhiệt độ

Trên thiết bị di động hoặc hệ thống có power budget, scheduler có thể gom tải vào ít core hoặc chọn core tiết kiệm năng lượng. Khi cần độ trễ thấp hoặc throughput cao, nó có thể ưu tiên core mạnh hơn.

Một quyết định cân bằng tải tốt không nhất thiết là làm số luồng runnable trên mọi CPU bằng nhau; nó cần xét năng lực CPU và mục tiêu hệ thống.

## 4. CPU affinity là gì?

**CPU affinity** là ràng buộc hoặc gợi ý về tập CPU mà một luồng có thể chạy. Affinity có thể do ứng dụng, quản trị viên, runtime, container hoặc scheduler thiết lập.

### 4.1. Affinity mask

Affinity thường được biểu diễn bằng một bit mask hoặc tập ID CPU. Nếu một luồng có affinity mask gồm CPU 0, 2 và 4, scheduler chỉ được chạy luồng trên các CPU trong tập đó, miễn các ràng buộc khác cũng cho phép.

```text
CPU khả dụng:  0  1  2  3  4  5  6  7
Affinity mask: 1  0  1  0  1  0  0  0

Luồng được phép chạy trên: CPU 0, CPU 2, CPU 4
```

Affinity mask không bảo đảm luồng sẽ chạy trên mọi CPU trong tập; nó chỉ giới hạn nơi luồng được phép chạy.

### 4.2. Hard affinity

**Hard affinity** là ràng buộc bắt buộc. Scheduler không được chạy luồng ngoài tập CPU được phép.

Hard affinity hữu ích khi:

- Ứng dụng cần giữ thread trong một tập CPU đã dành riêng.
- Cần giảm migration để giữ cache locality.
- Workload realtime cần kiểm soát CPU placement.
- Một process phải tuân theo cpuset hoặc giới hạn của container.

Nếu tập CPU quá hẹp, các luồng có thể tranh chấp trên vài CPU trong khi CPU khác rảnh.

### 4.3. Soft affinity

**Soft affinity** là xu hướng hoặc gợi ý giữ luồng trên CPU đã chạy trước đó hoặc CPU gần dữ liệu của nó. Scheduler có thể bỏ qua gợi ý nếu cần cân bằng tải, đáp ứng ưu tiên hoặc tránh CPU quá tải.

Soft affinity cho phép scheduler giữ locality mà vẫn có quyền di chuyển luồng khi lợi ích cân bằng lớn hơn chi phí migration.

### 4.4. Affinity của thread và process

Trên nhiều hệ điều hành, affinity được đặt ở cấp thread. Một process đa luồng có thể có các thread với affinity khác nhau. Một số giao diện cho phép đặt affinity cho process và áp dụng cho các thread hiện có hoặc mới theo quy tắc riêng của hệ điều hành.

Không nên giả định đặt affinity một lần cho process luôn tự động áp dụng giống nhau cho mọi thread trong mọi runtime. Cần kiểm tra API và hành vi cụ thể.

## 5. Cân bằng tải giữa các CPU

Khi dùng per-CPU run queue, scheduler cần phát hiện mất cân bằng và di chuyển công việc khi phù hợp.

### 5.1. Push balancing

**Push balancing** xảy ra khi một CPU hoặc bộ cân bằng chủ động đẩy một hay nhiều luồng khỏi CPU đang quá tải sang CPU ít tải hơn.

Ví dụ, CPU 0 có nhiều luồng runnable trong khi CPU 3 đang rảnh. Bộ cân bằng có thể chọn một luồng phù hợp trên CPU 0 và chuyển nó sang CPU 3.

### 5.2. Pull balancing

**Pull balancing** xảy ra khi CPU rảnh hoặc ít tải tìm và lấy luồng từ CPU khác đang quá tải.

Cách này giúp CPU rảnh tự tìm việc khi không có đủ công việc cục bộ.

### 5.3. Work stealing

**Work stealing** là một biến thể phổ biến trong runtime song song: worker không còn việc sẽ lấy một phần công việc từ queue của worker khác. Cách triển khai có thể dùng deque, lấy từ đầu hoặc cuối queue để giảm tranh chấp.

Work stealing thường được dùng trong task scheduler của runtime, thư viện song song và hệ thống xử lý tác vụ. Nó có liên quan tới load balancing nhưng không đồng nghĩa hoàn toàn với thuật toán scheduler của kernel.

### 5.4. Cân bằng định kỳ và khi CPU rảnh

Scheduler có thể cân bằng:

- Định kỳ để phát hiện queue bị lệch.
- Khi CPU rảnh và không có luồng runnable cục bộ.
- Khi một luồng được đánh thức hoặc trở nên runnable.
- Khi có thay đổi affinity hoặc CPU topology.

Cân bằng quá thường xuyên gây migration không cần thiết; cân bằng quá chậm có thể để một CPU quá tải trong thời gian dài.

### 5.5. Scheduler domain và topology

Hệ điều hành có thể tổ chức CPU thành các nhóm theo topology:

- SMT siblings trong cùng physical core.
- Các core chia sẻ last-level cache.
- Các core trong cùng socket.
- Các socket hoặc NUMA node khác nhau.

Scheduler có thể ưu tiên cân bằng trong nhóm gần nhau trước, sau đó mới di chuyển qua nhóm xa hơn. Điều này giữ locality tốt hơn nhưng đôi khi làm một nhóm CPU bận trong khi nhóm khác còn dư năng lực.

## 6. Đo tải: không chỉ đếm số thread

Hai CPU có cùng số luồng runnable vẫn có thể có tải khác nhau nếu mỗi luồng dùng lượng CPU khác nhau hoặc CPU có năng lực khác nhau.

### 6.1. Run queue length

Run queue length cho biết số luồng runnable đang chờ hoặc được quản lý để chạy trên CPU. Chỉ số này hữu ích nhưng không trực tiếp biểu diễn mức sử dụng CPU hay độ phức tạp công việc.

Một queue có 4 luồng CPU-bound có thể tạo tải khác queue có 4 luồng sắp block vì I/O.

### 6.2. CPU utilization

CPU utilization cho biết tỷ lệ thời gian CPU bận trong khoảng đo. CPU 100% có thể đang xử lý công việc hữu ích hoặc lãng phí thời gian trong spin loop, lock contention và busy polling.

### 6.3. Load average

Trên Linux, load average phản ánh số tác vụ runnable và một số tác vụ ở trạng thái uninterruptible sleep trong các cửa sổ thời gian. Nó không phải phần trăm CPU utilization và cần được diễn giải theo số CPU, trạng thái I/O và loại workload.

Ví dụ load average 8 trên máy 8 CPU khác với load average 8 trên máy 2 CPU. Nhưng ngay cả tỷ lệ này cũng không cho biết đầy đủ độ trễ hay nguyên nhân nghẽn.

### 6.4. Capacity-aware load

Trên hệ thống có core năng lực khác nhau, scheduler cần xét năng lực CPU. Một luồng CPU-bound trên core nhỏ có thể chiếm tỷ lệ utilization cao hơn nhưng hoàn thành ít công việc hơn so với cùng luồng trên core mạnh.

Vì vậy, cân bằng tải hiện đại có thể dùng capacity, utilization và mức bận tương đối thay vì chỉ đếm số thread.

## 7. CPU migration và chi phí locality

**CPU migration** là việc một luồng được chuyển từ CPU logic này sang CPU logic khác. Migration có thể là kết quả của load balancing, affinity change, CPU hotplug hoặc scheduler placement.

### 7.1. Lợi ích của migration

- Chuyển công việc khỏi CPU quá tải.
- Tận dụng CPU đang rảnh.
- Đưa luồng tới core có năng lực cao hơn.
- Đáp ứng affinity hoặc chính sách quản lý tài nguyên.
- Giúp hệ thống đạt throughput hoặc latency mục tiêu.

### 7.2. Cache locality bị ảnh hưởng

Luồng thường tái sử dụng instruction và data đã nằm trong cache của CPU trước đó. Khi di chuyển sang CPU khác, luồng có thể phải nạp lại working set từ cache chia sẻ hoặc RAM.

Migration không tự động xóa toàn bộ cache. Cache line vẫn có thể còn trong LLC hoặc được chia sẻ theo topology. Nhưng CPU đích có thể không có các line nóng trong cache riêng, dẫn tới cache miss và tăng latency.

### 7.3. TLB và address-space locality

TLB giữ translation địa chỉ ảo sang địa chỉ vật lý. Khi luồng chạy trên CPU khác, TLB của CPU đích có thể chưa có translation cần thiết. Một số kiến trúc dùng ASID/PCID để giữ translation theo address space; dù vậy, TLB miss và page-table walk vẫn có thể phát sinh.

### 7.4. Migration và context switch không giống nhau

Context switch là CPU chuyển từ một luồng sang luồng khác trên CPU logic. CPU migration là một luồng chuyển từ CPU logic này sang CPU logic khác.

Hai sự kiện có thể xảy ra cùng nhau: luồng A bị deschedule trên CPU 0 rồi được schedule trên CPU 2. Nhưng một context switch có thể xảy ra mà không migration, và migration có thể được thực hiện qua lần deschedule/reschedule phù hợp.

### 7.5. Khi nào nên tránh migration?

Nếu luồng có working set lớn và CPU hiện tại chưa quá tải, giữ luồng tại chỗ có thể tốt hơn. Nếu CPU hiện tại quá tải nghiêm trọng hoặc luồng cần deadline, lợi ích chuyển sang CPU rảnh có thể vượt chi phí cache cold.

Không nên tối ưu bằng cách giảm mọi migration xuống 0. Mục tiêu là tránh migration không có ích, đồng thời vẫn cân bằng được tải.

## 8. SMT và chia sẻ tài nguyên trong một core

SMT cho phép một physical core duy trì trạng thái của nhiều hardware thread và phát lệnh từ nhiều luồng để tăng khả năng sử dụng execution resources.

### 8.1. SMT sibling

Hai logical CPU là SMT sibling nếu chúng thuộc cùng physical core. Hệ điều hành có thể lập lịch hai software thread lên hai logical CPU này, nhưng chúng chia sẻ một phần tài nguyên phần cứng.

### 8.2. Lợi ích

- Tận dụng execution unit khi một hardware thread bị stall.
- Tăng throughput tổng thể cho một số workload.
- Giảm thời gian CPU core nhàn rỗi do phụ thuộc dữ liệu hoặc cache miss.

### 8.3. Tranh chấp

- Hai thread CPU-bound có thể tranh chấp execution ports, cache và bandwidth.
- Một thread memory-intensive có thể ảnh hưởng thread sibling.
- Tổng throughput có thể tăng nhưng latency của từng thread có thể xấu đi.

Scheduler có thể cân nhắc dùng physical core riêng trước khi dùng SMT sibling, hoặc dùng SMT để lấp đầy tài nguyên còn trống. Chính sách phù hợp tùy workload và CPU.

### 8.4. SMT không nhân đôi năng lực core

Một core có hai logical CPU không tương đương hai physical core. Mức tăng throughput phụ thuộc workload; có workload gần như không được lợi hoặc thậm chí chậm hơn do contention.

## 9. NUMA và vị trí bộ nhớ

**NUMA (Non-Uniform Memory Access)** là kiến trúc trong đó thời gian truy cập bộ nhớ phụ thuộc vị trí CPU và vùng RAM. Mỗi NUMA node thường có CPU và memory gần nhau; CPU có thể truy cập memory node khác qua liên kết liên node với độ trễ hoặc băng thông khác.

### 9.1. Local và remote memory

Nếu thread chạy trên CPU thuộc node 0 và truy cập trang RAM thuộc node 0, đó thường là local memory access. Nếu trang nằm ở node 1, CPU có thể phải truy cập remote memory.

Remote access không nhất thiết luôn chậm hơn rất nhiều, nhưng có thể tăng latency và tiêu thụ băng thông liên kết giữa các node.

### 9.2. First-touch placement

Một số hệ điều hành dùng chính sách first-touch: trang vật lý thường được cấp từ NUMA node của CPU đầu tiên chạm/ghi vào trang đó, tùy policy và cấu hình.

Nếu một thread khởi tạo toàn bộ mảng trên node 0 rồi nhiều thread trên node 1 xử lý mảng, các thread node 1 có thể truy cập remote memory thường xuyên.

### 9.3. CPU affinity và memory affinity

Giữ thread gần CPU không đủ nếu dữ liệu của thread nằm ở node khác. Với workload NUMA-sensitive, cần cân nhắc đồng thời:

- CPU affinity hoặc CPU placement.
- Memory policy và vị trí cấp phát trang.
- Cách phân chia dữ liệu giữa worker.
- Cách khởi tạo dữ liệu song song theo node.

### 9.4. Cân bằng CPU có thể làm locality bộ nhớ xấu đi

Di chuyển thread sang CPU rảnh ở node khác có thể giảm run queue nhưng tăng remote memory access. Scheduler và runtime phải cân bằng giữa tải CPU và memory locality.

Với workload lớn, phân vùng dữ liệu theo NUMA node và giữ worker gần dữ liệu thường có lợi. Tuy nhiên, nếu một node quá tải, migration vẫn có thể cần thiết.

## 10. Heterogeneous multicore và capacity-aware scheduling

Một số bộ xử lý có các core với năng lực và đặc tính năng lượng khác nhau, ví dụ nhóm core hiệu năng cao và nhóm core tiết kiệm năng lượng.

### 10.1. Core mạnh và core tiết kiệm

Core hiệu năng cao có thể xử lý nhanh tác vụ nặng nhưng tiêu thụ năng lượng lớn hơn. Core tiết kiệm phù hợp tác vụ nền hoặc tải nhẹ kéo dài.

### 10.2. Scheduler cần hiểu capacity

Scheduler có thể xem xét:

- Mức utilization của thread.
- Năng lực tương đối của từng core.
- Yêu cầu latency và deadline.
- Trạng thái nhiệt và power budget.
- Mức tiêu thụ năng lượng của placement.

Đưa mọi thread lên core mạnh nhất có thể gây tiêu thụ điện và nhiệt cao. Đưa mọi thread lên core tiết kiệm có thể làm tác vụ tương tác chậm.

### 10.3. Placement có thể thay đổi theo tải

Một thread có thể được chạy trên core tiết kiệm khi tải thấp và chuyển sang core mạnh khi cần phản hồi nhanh hoặc có burst CPU. Việc di chuyển vẫn có chi phí locality; scheduler cần cân nhắc lợi ích hiệu năng/năng lượng so với chi phí đó.

### 10.4. Không đồng nhất heterogeneous với NUMA

NUMA nói về tính không đồng đều của truy cập bộ nhớ giữa các node. Heterogeneous core nói về khác biệt năng lực hoặc đặc tính core. Một hệ thống có thể có một trong hai hoặc cả hai; scheduler cần xét đúng topology của nền tảng.

## 11. Affinity, isolation và workload đặc biệt

Affinity có thể hữu ích cho workload nhạy latency hoặc cần kiểm soát tài nguyên, nhưng ràng buộc CPU quá chặt có thể làm hệ thống kém linh hoạt.

### 11.1. CPU isolation

Một số hệ thống dành riêng một tập CPU cho workload nhất định để giảm nhiễu từ tác vụ nền. CPU isolation có thể kết hợp:

- Affinity/cpuset để giới hạn task.
- Điều chỉnh IRQ affinity để định tuyến interrupt phù hợp.
- Quản lý kernel thread và housekeeping task.
- Giảm timer tick hoặc tác vụ nền trên CPU được cô lập theo cấu hình hệ điều hành.

Isolation không chỉ là đặt affinity cho một process. Nếu interrupt, kernel thread hoặc housekeeping vẫn chạy trên CPU đó, workload vẫn có thể bị gián đoạn.

### 11.2. Realtime workload

Thread realtime có deadline hoặc yêu cầu latency nghiêm ngặt. Affinity có thể giúp dự đoán vị trí chạy, nhưng cần cân nhắc:

- CPU có đủ capacity cho worst-case execution time không.
- Interrupt và kernel activity có gây jitter không.
- Các thread ưu tiên cao có thể làm thread khác bị starvation không.
- Lock và shared resource có gây priority inversion không.

Pin một thread realtime vào CPU bận không bảo đảm nó chạy đúng hạn.

### 11.3. Cgroup và cpuset

Trên Linux, cpuset/cgroup có thể giới hạn tập CPU và NUMA memory node mà một nhóm tiến trình được sử dụng. Đây là cơ chế quản lý tài nguyên ở cấp nhóm, thường được container runtime hoặc orchestrator dùng.

Một thread có affinity mask rộng nhưng bị cgroup giới hạn hẹp vẫn chỉ chạy được trên phần giao của các tập CPU cho phép. Khi chẩn đoán affinity, cần xem cả ràng buộc thread, process và cgroup.

## 12. Quan sát topology và affinity trên Linux

Các lệnh sau giúp quan sát cấu hình; đầu ra phụ thuộc kernel, CPU, quyền và bản phân phối.

### 12.1. Xem topology CPU

```bash
lscpu

# Xem CPU, core, socket và NUMA theo dạng bảng
lscpu -e

# Xem các NUMA node và bộ nhớ tương ứng
numactl --hardware
```

Lệnh lscpu giúp nhận diện CPU logic, core, socket và cache topology. numactl --hardware hiển thị node NUMA và khoảng cách truy cập nếu nền tảng cung cấp.

### 12.2. Xem thread đang chạy trên CPU nào

```bash
# Cột PSR thường hiển thị CPU logic mà thread gần đây đang chạy
ps -eLo pid,tid,psr,comm

# Quan sát thống kê CPU theo khoảng thời gian
mpstat -P ALL 1
```

Một mẫu PSR là ảnh chụp tại thời điểm quan sát; thread có thể được migration ngay sau đó. Không nên suy ra affinity chỉ từ một giá trị PSR.

### 12.3. Đặt affinity cho một chương trình

```bash
# Chạy chương trình trên CPU 2 và CPU 3
taskset -c 2,3 ./workload

# Xem affinity của một PID
taskset -pc 1234

# Đặt affinity cho PID
taskset -pc 2,3 1234
```

Các lệnh là ví dụ thao tác trên Linux. Cần xác nhận CPU ID nằm trong tập được phép bởi hệ thống và cgroup; việc thay đổi affinity trên máy production có thể ảnh hưởng latency hoặc throughput. Bài học không thực hiện các lệnh này trên máy.

### 12.4. Xem memory placement

```bash
numastat
numastat -p 1234
```

numastat có thể giúp nhận diện phân bố memory theo NUMA node, nhưng cần kết hợp với topology, CPU placement và workload. Phân bố memory không đồng đều tự nó chưa chứng minh có vấn đề.

## 13. Ví dụ: cân bằng một server 8 CPU logic

Giả sử một máy có 8 logical CPU được chia thành hai nhóm cache/NUMA gần nhau. Server có 12 worker thread:

- Worker 0–5 xử lý CPU-bound.
- Worker 6–11 xử lý request chờ I/O xen kẽ với xử lý CPU ngắn.
- Ban đầu, 10 worker tập trung ở CPU 0–3 và chỉ 2 worker ở CPU 4–7.

### 13.1. Nhận diện mất cân bằng

Giả sử trong một cửa sổ đo:

| Nhóm CPU | Runnable worker trung bình | CPU utilization |
| --- | ---: | ---: |
| CPU 0–3 | 6 | 95% |
| CPU 4–7 | 1 | 25% |

Các con số giả định cho thấy nhóm đầu có thể quá tải trong khi nhóm sau còn dư năng lực. Tuy nhiên, cần kiểm tra worker đang runnable hay blocked, affinity mask, CPU capacity, SMT sibling và NUMA placement trước khi di chuyển.

### 13.2. Thực hiện cân bằng

Scheduler có thể:

1. Tìm worker runnable có thể di chuyển mà không vi phạm hard affinity.
2. Ưu tiên CPU đích còn capacity và gần dữ liệu của worker.
3. Di chuyển một số worker sang CPU 4–7.
4. Theo dõi run queue, latency, cache miss và remote memory access sau migration.
5. Dừng di chuyển nếu chi phí locality lớn hơn lợi ích giảm queue.

### 13.3. Vì sao không chia đều máy móc?

Nếu CPU 0–3 nằm gần memory node chứa dữ liệu nóng còn CPU 4–7 ở node khác, chuyển tất cả worker sang nhóm sau có thể làm remote memory access tăng. Nếu các CPU là SMT sibling của ít physical core hơn, số logical CPU cũng không đại diện cho capacity độc lập.

Mục tiêu là phân phối tải theo capacity và locality, không chỉ làm số worker trên mỗi CPU bằng nhau.

## 14. Quy trình phân tích và tinh chỉnh affinity

Khi một ứng dụng đa luồng có throughput thấp hoặc tail latency cao, nên thực hiện theo trình tự:

1. Xác định CPU topology: socket, physical core, SMT sibling, cache và NUMA.
2. Đo CPU utilization, run queue, context switch, migration và latency.
3. Kiểm tra affinity mask, cpuset, quota và scheduling policy.
4. Phân biệt CPU-bound, I/O-bound và thời gian chờ lock.
5. Xác định working set và vị trí memory của workload.
6. Đặt giả thuyết: quá tải, migration nhiều, remote memory hay SMT contention.
7. Thay đổi một yếu tố tại một thời điểm, ví dụ worker count hoặc affinity.
8. Đo lại throughput, p95/p99, CPU, cache miss, migration và NUMA counters.
9. Giữ thay đổi chỉ khi cải thiện được mục tiêu mà không vi phạm fairness hoặc SLO khác.

### 14.1. Khi nào nên dùng affinity?

- Workload có locality mạnh và thread ổn định.
- Benchmark cần kiểm soát CPU placement để giảm nhiễu.
- Hệ thống realtime hoặc latency-sensitive cần giới hạn tập CPU.
- Ứng dụng NUMA-aware đã phân vùng dữ liệu theo node.
- Cần cô lập workload khỏi tác vụ nền hoặc noisy neighbor.

### 14.2. Khi nào nên để scheduler tự quyết định?

- Workload thay đổi theo thời gian.
- Thread thường block và wake up ở nhiều CPU.
- Hệ thống có nhiều loại core hoặc topology phức tạp mà ứng dụng không hiểu rõ.
- Cần scheduler tự cân bằng tải và xử lý CPU hotplug.
- Chưa có số liệu chứng minh affinity thủ công cải thiện hiệu năng.

### 14.3. Những lỗi khi pin thread

- Pin quá nhiều thread vào một CPU hoặc một nhóm nhỏ CPU.
- Pin thread vào SMT sibling đang chạy workload nặng.
- Đặt CPU affinity mà bỏ qua cgroup/cpuset.
- Giữ thread trên CPU gần nhưng dữ liệu ở NUMA node xa.
- Cô lập CPU nhưng quên IRQ và kernel housekeeping.
- Dùng một cấu hình affinity cho mọi máy có topology khác nhau.

## 15. Những nhầm lẫn thường gặp

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “8 logical CPU nghĩa là 8 physical core.” | Logical CPU có thể bao gồm SMT sibling; cần xem số physical core và topology. |
| “Affinity bảo đảm thread luôn chạy trên CPU được chọn.” | Affinity chỉ giới hạn tập CPU; scheduler vẫn chọn CPU cụ thể và có thể bị ràng buộc khác chi phối. |
| “Pin thread luôn tăng hiệu năng.” | Pin có thể giảm locality disruption nhưng gây mất cân bằng và tranh chấp. |
| “Load balancing chỉ cần chia đều số thread.” | Cần xét runnable time, CPU capacity, SMT, cache và NUMA. |
| “CPU migration luôn xóa toàn bộ cache.” | Cache line có thể vẫn nằm trong cache chia sẻ; migration chủ yếu có thể làm locality kém và tăng miss. |
| “Context switch và CPU migration là một.” | Context switch đổi luồng trên CPU; migration đổi CPU logic mà luồng chạy. |
| “CPU 100% luôn là làm việc hữu ích.” | CPU có thể bận spin, polling, lock contention hoặc xử lý retry. |
| “Load average là phần trăm CPU.” | Load average là chỉ số số tác vụ runnable và một số tác vụ uninterruptible, không phải utilization percentage. |
| “SMT nhân đôi năng lực của core.” | SMT chia sẻ tài nguyên; throughput tăng tùy workload và có thể có contention. |
| “NUMA chỉ là có nhiều socket.” | NUMA mô tả độ trễ/băng thông truy cập memory không đồng nhất; một số hệ thống có thể có nhiều node trong một socket. |
| “Cô lập CPU chỉ cần taskset.” | Còn cần xem cpuset, IRQ, kernel thread và housekeeping task. |
| “Cân bằng tải luôn nên di chuyển thread sang CPU rảnh nhất.” | CPU rảnh có thể ở xa dữ liệu hoặc là core yếu; cần cân nhắc capacity và locality. |

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Phân biệt physical core và logical CPU.

**Trả lời:** Physical core là lõi xử lý vật lý; logical CPU là đơn vị scheduler nhìn thấy. Một core có thể cung cấp nhiều logical CPU qua SMT.

**Câu 2.** CPU affinity có tác dụng gì?

**Trả lời:** Giới hạn hoặc định hướng tập CPU mà thread được phép chạy, giúp kiểm soát placement và có thể giữ locality.

**Câu 3.** Phân biệt hard affinity và soft affinity.

**Trả lời:** Hard affinity là ràng buộc bắt buộc; soft affinity là xu hướng scheduler cố gắng giữ nhưng có thể bỏ qua để cân bằng tải.

**Câu 4.** Push balancing và pull balancing khác nhau thế nào?

**Trả lời:** Push chủ động đẩy thread khỏi CPU quá tải; pull để CPU rảnh tìm và lấy thread từ CPU khác.

**Câu 5.** Vì sao CPU migration có thể làm latency tăng?

**Trả lời:** CPU đích có thể chưa có cache line hoặc TLB translation cần thiết; dữ liệu cũng có thể nằm ở NUMA node xa.

**Câu 6.** Tại sao không thể dùng số thread runnable để cân bằng tải một cách máy móc?

**Trả lời:** Thread có mức sử dụng CPU khác nhau và CPU có capacity khác nhau; cần xét utilization, workload, SMT và topology.

**Câu 7.** SMT có lợi ích và giới hạn gì?

**Trả lời:** SMT có thể tận dụng execution unit khi một hardware thread stall, nhưng các sibling chia sẻ tài nguyên nên không tương đương hai physical core.

**Câu 8.** First-touch NUMA placement có thể gây vấn đề gì?

**Trả lời:** Nếu một thread trên node này khởi tạo dữ liệu mà thread trên node khác thường xuyên dùng, các lần truy cập có thể trở thành remote memory access.

**Câu 9.** Vì sao đặt affinity cho thread nhưng bỏ qua cpuset có thể không đạt kết quả mong muốn?

**Trả lời:** Tập CPU thực sự được phép là giao của affinity và các giới hạn cấp nhóm như cpuset/cgroup; ràng buộc ngoài có thể thu hẹp tập CPU.

**Câu 10.** Khi nào nên để scheduler tự cân bằng thay vì pin thread thủ công?

**Trả lời:** Khi workload biến động, topology phức tạp, chưa có bằng chứng pin thread cải thiện hiệu năng hoặc cần scheduler thích nghi với tải và CPU availability.

## Ghi nhớ

Scheduler đa lõi phân phối các luồng runnable trên logical CPU, đồng thời cân nhắc ưu tiên, fairness, capacity và topology. CPU affinity giới hạn hoặc định hướng vị trí chạy; hard affinity là ràng buộc, soft affinity là xu hướng. Per-CPU run queue giúp giảm contention nhưng cần push/pull balancing hoặc work stealing để xử lý mất cân bằng.

Di chuyển luồng có thể tận dụng CPU rảnh nhưng cũng làm cache, TLB và NUMA locality kém đi. Logical CPU qua SMT không tương đương physical core; NUMA làm chi phí truy cập bộ nhớ phụ thuộc vị trí; heterogeneous core có capacity và đặc tính năng lượng khác nhau. Hãy quan sát topology, affinity, run queue, migration, cache và memory placement trước khi pin thread. Mục tiêu là cân bằng tải theo năng lực và locality, đồng thời đáp ứng throughput, latency, fairness và năng lượng của workload.

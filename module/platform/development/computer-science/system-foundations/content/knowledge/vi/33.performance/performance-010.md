# Hồ sơ CPU, bộ nhớ, I/O và phân biệt thời gian chạy với thời gian bị chặn

Khi một chương trình phản hồi chậm, nhìn vào một chỉ số như CPU usage hoặc dung lượng RAM thường chưa đủ để tìm nguyên nhân. Chương trình có thể dùng hết CPU để tính toán, chờ ổ đĩa đọc dữ liệu, đợi phản hồi từ mạng, bị chặn bởi mutex hoặc bị hệ điều hành trì hoãn vì thiếu thời gian CPU. Các trường hợp này đều làm thời gian hoàn tất tăng, nhưng cần cách đo và cách xử lý khác nhau.

Bài học này thuộc module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, nơi người học kết nối CPU, bộ nhớ, hệ điều hành, lưu trữ và mạng để giải thích vấn đề hiệu năng và độ tin cậy. Ta sẽ tìm hiểu cách lập hồ sơ (*profiling*) CPU, bộ nhớ và I/O; phân biệt thời gian thực đã trôi qua với thời gian CPU thực sự chạy; và nhận diện khoảng thời gian chương trình bị chặn hoặc chờ được lập lịch.

Sau bài học, người học có thể:

- Phân biệt wall-clock time, CPU time, user time, system time, runnable wait và blocked time.
- Giải thích vì sao CPU profile thông thường có thể bỏ sót thời gian chờ.
- Chọn công cụ phù hợp để lập hồ sơ CPU, cấp phát bộ nhớ, system call và I/O.
- Đọc các chỉ số như CPU utilization, allocation rate, RSS, page fault, I/O throughput, latency và queue depth.
- Phân biệt chương trình tính toán nhiều, cấp phát quá nhiều, chờ I/O và bị chặn do đồng bộ.
- Xây dựng quy trình đo lường có thể lặp lại, xác định nút thắt và kiểm chứng hiệu quả sau tối ưu.

## 1. Profiling dùng để trả lời câu hỏi nào?

**Profiling** là quá trình thu thập dữ liệu về hành vi thực thi của chương trình trong một khoảng thời gian hoặc khi chạy một kịch bản cụ thể. Mục tiêu là xác định phần nào tiêu thụ tài nguyên, phần nào đóng góp vào độ trễ và hệ thống đang bị giới hạn bởi thành phần nào.

Profiling khác với việc chỉ kiểm tra chương trình có chạy đúng hay không. Một chương trình có thể cho kết quả chính xác nhưng chậm vì thuật toán tốn CPU, truy cập bộ nhớ không hiệu quả, gọi system call quá nhiều, đọc ghi nhỏ lẻ hoặc chờ một dịch vụ bên ngoài.

Các câu hỏi profiling thường cần trả lời:

- CPU đang dành phần lớn thời gian cho hàm hoặc đường gọi nào?
- Chương trình có dùng CPU liên tục hay phần lớn thời gian đang chờ?
- Có quá nhiều lần cấp phát bộ nhớ, giữ quá nhiều đối tượng hay tăng RSS bất thường không?
- I/O bị giới hạn bởi dung lượng truyền, độ trễ từng thao tác hay hàng đợi thiết bị?
- Luồng đang chờ vì I/O, mutex, condition variable, sleep hay vì chưa được scheduler cấp CPU?
- Sau khi thay đổi mã hoặc cấu hình, hiệu năng có cải thiện trong cùng điều kiện đo không?

Một hồ sơ có ý nghĩa cần gắn với workload cụ thể. Kết quả đo một lần chạy thử nhỏ có thể không đại diện cho hệ thống thật với dữ liệu lớn, nhiều luồng hoặc tải đồng thời.

## 2. Wall-clock time và CPU time

Hai khái niệm nền tảng khi phân tích hiệu năng là **wall-clock time** và **CPU time**.

**Wall-clock time** (*thời gian thực đã trôi qua*) là khoảng thời gian từ lúc bắt đầu đến khi kết thúc một thao tác, đo theo đồng hồ. Nó bao gồm thời gian chương trình chạy trên CPU, chờ I/O, chờ khóa, ngủ, chờ scheduler và các khoảng chờ khác.

**CPU time** là tổng thời gian CPU thực sự thực thi mã thay mặt cho tiến trình hoặc luồng được đo. CPU time thường được chia thành:

- **User time:** thời gian CPU chạy mã ở chế độ người dùng, chẳng hạn mã ứng dụng và thư viện thông thường.
- **System time:** thời gian CPU chạy mã kernel thay mặt cho tiến trình, chẳng hạn xử lý system call, quản lý bộ nhớ hoặc thao tác I/O trong kernel.

Với một tiến trình đơn luồng chạy trên một CPU, CPU time thường nhỏ hơn hoặc bằng wall-clock time. Nếu tiến trình có nhiều luồng chạy đồng thời trên nhiều lõi, tổng CPU time của các luồng có thể lớn hơn wall-clock time.

Ví dụ, một yêu cầu mất 5 giây theo đồng hồ. Trong thời gian đó, tiến trình tiêu thụ 0,8 giây user CPU và 0,2 giây system CPU. Tổng CPU time là 1 giây; phần còn lại của wall-clock time không phải thời gian CPU thực thi tiến trình. Nó có thể bao gồm thời gian chờ I/O, chờ khóa, chờ phản hồi mạng hoặc chờ được lập lịch. Chỉ lấy phép trừ 5 - 1 không đủ để biết chính xác từng loại chờ chiếm bao lâu.

| Chỉ số | Đo điều gì? | Ví dụ diễn giải |
|---|---|---|
| Wall-clock time | Thời gian hoàn tất quan sát từ bên ngoài. | API mất 5 giây mới trả lời. |
| User CPU time | CPU chạy mã người dùng. | Thuật toán nén dữ liệu tiêu thụ 0,8 giây CPU. |
| System CPU time | CPU chạy mã kernel thay mặt tiến trình. | Nhiều system call hoặc xử lý bộ nhớ tiêu thụ 0,2 giây CPU. |
| Total CPU time | Tổng user và system CPU time. | Tiến trình tiêu thụ 1 giây CPU. |
| Blocked time | Thời gian luồng không thể tiếp tục vì đang chờ một sự kiện hoặc tài nguyên. | Chờ đọc socket, chờ đĩa hoặc chờ mutex được mở khóa. |
| Runnable wait | Thời gian luồng đã sẵn sàng chạy nhưng chưa được scheduler cấp CPU. | CPU bão hòa khiến luồng phải chờ đến lượt. |

### Công thức sử dụng CPU

Với một tiến trình, tỷ lệ CPU tương đối so với một lõi trong khoảng đo có thể ước lượng bằng:

\[
CPU\ utilization \approx \frac{CPU\ time}{Wall\ time} \times 100\%
\]

Nếu một tiến trình dùng tổng cộng 2 giây CPU trong 1 giây wall-clock time, tỷ lệ theo cách tính một lõi là 200%, nghĩa là trung bình nó đã dùng tương đương hai lõi trong khoảng đo. Một số công cụ hiển thị CPU theo tổng năng lực máy, một số hiển thị theo một lõi; cần đọc quy ước của công cụ trước khi so sánh.

### Đo thời gian bằng đồng hồ phù hợp

Khi đo thời lượng, nên dùng đồng hồ đơn điệu (*monotonic clock*) vì giá trị của nó không nhảy lùi hoặc tiến do đồng bộ thời gian hệ thống. Đồng hồ lịch (*wall clock*) hữu ích để ghi thời điểm theo ngày giờ, nhưng có thể bị điều chỉnh. Tên gọi wall-clock time trong phân tích hiệu năng nói đến thời gian trôi qua của một phép đo, không nhất thiết có nghĩa phải dùng đồng hồ lịch có thể thay đổi.

## 3. Luồng chạy, luồng sẵn sàng và luồng bị chặn

Để hiểu phần thời gian không tiêu thụ CPU, cần quan sát trạng thái của luồng (*thread*). Ở mức khái quát, một luồng có thể ở các trạng thái:

1. **Running:** đang được CPU thực thi.
2. **Runnable/Ready:** đã đủ điều kiện chạy nhưng đang chờ scheduler cấp CPU.
3. **Blocked/Waiting:** không thể tiếp tục cho đến khi một sự kiện xảy ra, chẳng hạn I/O hoàn tất, khóa được mở hoặc timer hết hạn.

Sơ đồ trạng thái đơn giản:

```text
             Được tạo / đánh thức
                      |
                      v
                 RUNNABLE
                      |
               Scheduler cấp CPU
                      |
                      v
                   RUNNING
                  /   |   \
       Hết quantum   |    Chờ I/O/khóa/sự kiện
             |       |            |
             v       |            v
          RUNNABLE   |         BLOCKED
                     |            |
                     |      Sự kiện hoàn tất
                     |            |
                     +<-----------+
```

Khi luồng ở trạng thái runnable, nó muốn chạy nhưng chưa được cấp CPU. Khi luồng blocked, chạy thêm CPU không làm điều kiện chờ biến mất; cần sự kiện tương ứng xảy ra. Phân biệt hai trường hợp giúp chọn giải pháp đúng: tăng năng lực CPU hoặc giảm tranh chấp có thể giúp runnable wait, trong khi tối ưu I/O, khóa hoặc giao thức mới giúp blocked time.

### Những nguyên nhân làm luồng bị chặn

- **I/O wait:** chờ đĩa, socket, pipe hoặc thiết bị hoàn thành thao tác.
- **Lock contention:** chờ mutex, read-write lock hoặc một cơ chế đồng bộ khác.
- **Condition wait:** chờ condition variable, semaphore, event hoặc message.
- **Sleep/timer:** chủ động ngủ hoặc chờ thời điểm được hẹn.
- **Page fault:** chờ hệ điều hành xử lý lỗi trang; page fault có thể được xử lý nhanh nếu trang đã ở RAM hoặc lâu hơn nếu cần đọc dữ liệu từ lưu trữ.
- **Network wait:** chờ dữ liệu hoặc phản hồi từ peer; đây thường là dạng I/O wait ở cấp tiến trình.

Không phải mọi thời gian không chạy CPU đều là blocked time. Luồng có thể đang runnable nhưng không được chạy vì CPU bận. Ngoài ra, một luồng có thể đang chờ trong thư viện hoặc runtime mà trạng thái hệ điều hành quan sát được phụ thuộc cách thư viện triển khai.

## 4. CPU profiling: tìm nơi tiêu thụ thời gian xử lý

CPU profiling giúp xác định phần mã nào đang sử dụng CPU. Hai cách thu thập thường gặp là sampling và instrumentation.

### Sampling profiler

Sampling profiler định kỳ lấy mẫu trạng thái chương trình, thường ghi instruction pointer hoặc stack trace tại thời điểm lấy mẫu. Sau đủ nhiều mẫu, phần mã xuất hiện thường xuyên hơn có thể được xem là nơi tiêu thụ nhiều CPU hơn.

Ưu điểm của sampling là thường có overhead thấp hơn so với ghi lại mọi lần gọi hàm. Nó phù hợp để khảo sát chương trình đang chạy lâu hoặc workload lớn. Hạn chế là kết quả mang tính thống kê; đoạn mã rất ngắn hoặc hiếm khi chạy có thể không xuất hiện trong mẫu.

Các công cụ thường gặp:

- `perf` trên Linux để lấy mẫu CPU, stack và một số sự kiện phần cứng.
- CPU profiler tích hợp trong IDE hoặc runtime, chẳng hạn profiler của Java, .NET hoặc trình duyệt.
- Công cụ tạo flame graph từ stack samples để quan sát cây lời gọi.

### Instrumentation profiler

Instrumentation profiler chèn hoặc sử dụng mã đo tại các điểm vào/ra hàm, method hoặc sự kiện. Nó có thể ghi số lần gọi, thời lượng và quan hệ gọi hàm chính xác hơn đối với những điểm đã được instrument.

Ưu điểm là có thể đo chi tiết một hàm hoặc đường đi nghiệp vụ. Hạn chế là chi phí đo có thể lớn, làm thay đổi timing và gây sai lệch đối với workload nhạy với độ trễ. Nên chỉ instrument phạm vi cần thiết và kiểm tra overhead.

### Đọc flame graph

Flame graph biểu diễn các stack trace được lấy mẫu. Trục ngang thể hiện số mẫu hoặc trọng số tương đối của các stack; chiều rộng một khung thường biểu thị phần mẫu liên quan đến hàm đó. Chiều dọc thể hiện các tầng gọi hàm. Một khung rộng cho thấy hàm xuất hiện trong nhiều mẫu, nhưng không nhất thiết chứng minh hàm đó tự tiêu thụ toàn bộ thời gian; nó có thể chứa các hàm con bên dưới.

Khi đọc flame graph, hãy tìm:

- Các khung rộng ở tầng thấp: ứng viên tiêu thụ CPU trực tiếp.
- Các nhánh rộng lặp lại: một đường gọi được thực hiện rất nhiều lần.
- Hàm cấp phát, copy hoặc parse xuất hiện rộng: có thể có chi phí dữ liệu trung gian.
- Hàm khóa hoặc scheduler: có thể gợi ý tranh chấp, nhưng cần profile off-CPU hoặc lock contention để xác nhận thời gian chờ.

CPU sampling thông thường chủ yếu ghi nhận thời điểm luồng đang chạy trên CPU. Nó có thể bỏ qua thời gian luồng bị block. Vì vậy, một hàm chờ socket 4 giây có thể chỉ xuất hiện trong CPU profile vài micro giây khi gọi `recv`, dù nó đóng góp phần lớn vào wall-clock latency.

### Ví dụ dùng perf trên Linux

Đo tổng quan các bộ đếm cho một lệnh:

```bash
perf stat -- ./my_program --input data.bin
```

Lấy mẫu CPU và stack trace trong lúc chạy:

```bash
perf record -g -- ./my_program --input data.bin
perf report
```

Nếu chương trình đã chạy, có thể lấy mẫu theo PID:

```bash
perf record -g -p 1234 -- sleep 30
perf report
```

Các lệnh minh họa cho Linux. Quyền truy cập `perf`, cấu hình `perf_event_paranoid`, symbol và frame pointer có thể ảnh hưởng dữ liệu. Nếu thiếu symbol debug hoặc stack unwind không đầy đủ, cây gọi có thể bị rút ngắn hoặc không hiện tên hàm. Không nên suy luận từ một profile thiếu stack mà chưa kiểm tra chất lượng dữ liệu.

## 5. Off-CPU profiling: tìm thời gian chờ

**Off-CPU profiling** ghi nhận khoảng thời gian luồng không chạy trên CPU và có thể phân loại nguyên nhân chờ nếu công cụ thu thập được sự kiện phù hợp. Nó bổ sung cho CPU profile bằng cách trả lời: luồng đã ở đâu trong lúc không chạy?

Các cách thu thập có thể gồm:

- Theo dõi thời điểm scheduler chuyển luồng ra khỏi CPU và khi nó chạy lại.
- Ghi nhận trạng thái ngủ/chờ và stack trace tại thời điểm luồng bị chuyển ra.
- Theo dõi thời gian chờ mutex hoặc các primitive đồng bộ.
- Quan sát system call như `read`, `write`, `poll`, `epoll_wait`, `futex` và thời lượng của chúng.

Một số công cụ Linux dùng eBPF hoặc tracepoint để xây dựng off-CPU profile. Việc sử dụng phụ thuộc kernel, quyền và công cụ được cài đặt. Khi phân tích, cần phân biệt thời gian blocked với thời gian runnable wait: cả hai đều không phải CPU time, nhưng nguyên nhân và biện pháp xử lý khác nhau.

### Ví dụ phân loại một yêu cầu chậm

Giả sử một API mất 4 giây theo đồng hồ:

| Thành phần thời gian | Thời lượng minh họa | Diễn giải |
|---|---:|---|
| CPU chạy mã ứng dụng | 0,35 s | Parse request, xử lý logic và đóng gói phản hồi. |
| CPU chạy trong kernel | 0,05 s | System call và hoạt động kernel liên quan. |
| Chờ phản hồi database | 2,50 s | Luồng bị chặn chờ I/O mạng/phản hồi. |
| Chờ mutex | 0,70 s | Luồng chờ một luồng khác nhả khóa. |
| Runnable wait và lịch trình khác | 0,40 s | Luồng sẵn sàng nhưng chưa được chạy hoặc các khoảng chờ khác. |
| **Tổng wall-clock** | **4,00 s** | Thời gian người gọi quan sát. |

Các số trên chỉ minh họa một phép phân rã đơn luồng. Trên hệ thống nhiều luồng, các khoảng thời gian có thể chồng lấp; tổng CPU time của nhiều luồng không nhất thiết cộng trực tiếp thành latency của một request. Cần gắn trace hoặc request ID với từng đường đi nếu muốn phân tích thời gian đầu cuối chính xác.

## 6. Memory profiling: cấp phát, giữ lại và bộ nhớ cư trú

Memory profiling giúp hiểu chương trình xin bộ nhớ khi nào, giữ đối tượng nào, giải phóng ra sao và phần bộ nhớ nào làm tăng mức sử dụng. Không nên chỉ nhìn tổng RAM mà bỏ qua sự khác nhau giữa cấp phát, dung lượng đối tượng còn sống và bộ nhớ vật lý đang cư trú.

### Các khái niệm bộ nhớ cần phân biệt

| Chỉ số | Ý nghĩa |
|---|---|
| Allocation count | Số lần cấp phát trong khoảng đo. |
| Allocation rate | Số byte được cấp phát mỗi giây hoặc theo đơn vị workload. |
| Live/retained heap | Bộ nhớ của các đối tượng còn sống hoặc còn được giữ tham chiếu tại thời điểm đo. |
| Peak memory | Mức bộ nhớ cao nhất trong một giai đoạn. |
| RSS | Các trang của tiến trình hiện đang cư trú trong RAM theo cách hệ điều hành báo cáo. |
| Virtual size | Không gian địa chỉ ảo mà tiến trình đã ánh xạ hoặc dành chỗ. |
| Page faults | Số lỗi trang; cần phân biệt minor fault và major fault theo hệ điều hành. |

Một chương trình có allocation rate cao nhưng live heap ổn định có thể đang tạo và hủy rất nhiều đối tượng ngắn hạn. Đây là **allocation churn**: nó có thể làm tăng CPU, áp lực garbage collection hoặc chi phí allocator dù không nhất thiết là memory leak.

Ngược lại, nếu live heap tăng liên tục sau mỗi chu kỳ workload và các đối tượng cũ vẫn được giữ tham chiếu, chương trình có thể bị rò rỉ bộ nhớ hoặc cache không có giới hạn. RSS tăng cũng có thể do allocator giữ vùng đã giải phóng để tái sử dụng, do thư viện native, do stack hoặc do trang đã được chạm vào; RSS không đồng nghĩa với kích thước heap của runtime.

### Heap snapshot và allocation profile

**Heap snapshot** chụp trạng thái đối tượng còn sống tại một thời điểm. Nó giúp tìm loại đối tượng chiếm nhiều bộ nhớ và đường tham chiếu khiến đối tượng được giữ lại.

**Allocation profile** ghi nhận nơi đối tượng được tạo ra, số byte hoặc số lần cấp phát theo call site. Nó giúp tìm đường mã tạo ra quá nhiều đối tượng, kể cả khi các đối tượng đó sau này được giải phóng.

Hai loại profile trả lời hai câu hỏi khác nhau:

- Heap snapshot: “Bộ nhớ đang được giữ bởi những đối tượng nào và ai giữ tham chiếu đến chúng?”
- Allocation profile: “Mã nào đang tạo ra nhiều đối tượng hoặc cấp phát nhiều byte?”

Với ngôn ngữ có garbage collector, snapshot có thể giúp phát hiện object retention và đường tham chiếu gốc. Với C/C++ hoặc ứng dụng dùng native allocation, các công cụ như heap profiler, allocator statistics hoặc AddressSanitizer/LeakSanitizer có thể giúp tìm lỗi cấp phát và vòng đời. Sanitizer chủ yếu phục vụ phát hiện lỗi; overhead có thể lớn và kết quả không đại diện cho hiệu năng production.

### Page fault và áp lực bộ nhớ

Khi chương trình truy cập một trang ảo chưa có ánh xạ vật lý phù hợp, CPU phát sinh page fault để kernel xử lý. Page fault không phải lúc nào cũng là lỗi nghiêm trọng:

- **Minor/soft fault:** có thể được xử lý mà không cần đọc dữ liệu từ thiết bị lưu trữ, chẳng hạn ánh xạ một trang đã có sẵn trong RAM hoặc cấp trang zero-fill.
- **Major/hard fault:** cần hoạt động I/O để nạp nội dung trang, ví dụ đọc từ file mapping hoặc swap trên hệ thống hỗ trợ.

Số page fault tăng có thể phản ánh chương trình lần đầu chạm nhiều trang, thay đổi working set, truy cập bộ nhớ kém locality hoặc bị áp lực RAM. Cần xem cùng major fault, I/O latency, RSS và hành vi paging để hiểu tác động.

### Công cụ quan sát bộ nhớ trên Linux

```bash
/usr/bin/time -v ./my_program --input data.bin
```

Lệnh trên báo cáo một số thống kê như thời gian CPU, wall time và maximum resident set size trong quá trình chạy.

```bash
pidstat -r -p 1234 1
```

Lệnh `pidstat` có thể hiển thị thống kê bộ nhớ của tiến trình theo chu kỳ, tùy phiên bản sysstat.

Với ứng dụng managed runtime, hãy dùng profiler phù hợp với runtime để lấy heap snapshot, allocation profile và GC events. Với ứng dụng native, cần chọn công cụ có thể theo dõi allocator mà chương trình thực sự sử dụng. Một số allocator có arena hoặc cache riêng khiến thống kê từ một công cụ không bao quát toàn bộ bộ nhớ native.

## 7. I/O profiling: tìm thời gian chờ thiết bị và dịch vụ

I/O profiling phân tích cách chương trình đọc, ghi hoặc trao đổi dữ liệu. I/O có thể liên quan đến ổ đĩa, filesystem, socket mạng, pipe, thiết bị hoặc dịch vụ bên ngoài.

Một thao tác I/O có thể được đánh giá qua nhiều khía cạnh:

- **Throughput:** số byte truyền trong một đơn vị thời gian.
- **IOPS:** số thao tác I/O mỗi giây.
- **Latency:** thời gian hoàn tất một thao tác hoặc một yêu cầu.
- **Queue depth:** số thao tác đang chờ hoặc đang được xử lý đồng thời.
- **System call rate:** số lần chương trình gọi các hàm kernel liên quan đến I/O.
- **Blocking duration:** thời gian luồng bị chặn trong khi chờ thao tác.

Thông lượng cao không đồng nghĩa với độ trễ thấp. Một thiết bị có thể truyền tổng cộng nhiều GB mỗi giây nhưng một yêu cầu nhỏ vẫn chờ lâu do hàng đợi hoặc truy cập ngẫu nhiên. Ngược lại, workload có nhiều thao tác nhỏ có thể đạt IOPS cao nhưng throughput thấp.

### Buffering, batching và kích thước thao tác

Gọi `write` cho từng byte hoặc từng bản ghi nhỏ có thể tạo nhiều system call và chi phí chuyển chế độ. Gom dữ liệu thành batch có thể giảm số lần gọi và tăng throughput. Tuy nhiên, batch quá lớn có thể tăng bộ nhớ, độ trễ chờ gom đủ dữ liệu và thời gian xử lý mỗi lần.

Buffering cũng ảnh hưởng cách đo. Một lời gọi `write` thành công có thể chỉ sao chép dữ liệu vào page cache, chưa có nghĩa dữ liệu đã được ghi bền vững xuống thiết bị. Nếu ứng dụng cần bảo đảm độ bền, các thao tác như `fsync` hoặc cơ chế tương đương có thể làm thay đổi latency đáng kể.

Với network I/O, một lần `send` thành công không có nghĩa ứng dụng phía nhận đã xử lý dữ liệu. Nó thường chỉ cho biết dữ liệu đã được chấp nhận vào buffer của tầng socket hoặc hệ điều hành. Để đo thời gian nghiệp vụ đầu cuối, cần theo dõi phản hồi ở tầng ứng dụng.

### Công cụ quan sát I/O trên Linux

```bash
iostat -xz 1
```

Lệnh này hiển thị thống kê thiết bị I/O theo chu kỳ, gồm thông lượng, số thao tác, độ trễ và một số chỉ số hàng đợi tùy phiên bản.

```bash
pidstat -d -p 1234 1
```

Lệnh này theo dõi hoạt động I/O của tiến trình theo chu kỳ nếu phiên bản công cụ và kernel hỗ trợ các bộ đếm tương ứng.

```bash
strace -f -ttT -p 1234
```

Lệnh này theo dõi system call và thời lượng của chúng. Nó hữu ích để nhận diện lời gọi như `read`, `write`, `poll`, `epoll_wait`, `connect` hoặc `fsync` mất nhiều thời gian. Tuy nhiên, `strace` có overhead và có thể làm thay đổi timing; không nên để tracing chi tiết chạy lâu trên dịch vụ nhạy với độ trễ nếu chưa đánh giá tác động.

Các chỉ số thiết bị như `%util` cần được diễn giải theo loại thiết bị và kernel. Với thiết bị lưu trữ có khả năng xử lý song song cao, `%util` gần 100% không phải lúc nào cũng đồng nghĩa với toàn bộ năng lực thiết bị đã cạn. Hãy xem cùng latency, queue depth, throughput và giới hạn phần cứng.

## 8. Phân biệt CPU-bound, I/O-bound và synchronization-bound

Một cách phân loại hữu ích là xác định loại tài nguyên đang giới hạn tốc độ:

| Loại workload | Dấu hiệu thường gặp | Hướng điều tra |
|---|---|---|
| CPU-bound | CPU usage cao, CPU time gần wall time trên một luồng hoặc tổng CPU time cao trên nhiều luồng. | CPU profile, flame graph, thuật toán, vectorization, locality và số luồng. |
| Memory-bound | CPU không nhất thiết bão hòa nhưng hiệu năng nhạy với cache miss, bandwidth RAM hoặc page fault. | Cache miss, memory bandwidth, access pattern, allocation profile và page fault. |
| I/O-bound | CPU usage thấp hoặc vừa phải, nhiều thời gian chờ I/O, latency/queue depth tăng. | I/O profile, syscall duration, thiết bị, network latency và batching. |
| Lock/synchronization-bound | Nhiều luồng chờ mutex, futex hoặc barrier; CPU có thể không cao dù throughput thấp. | Lock contention profile, critical section, thứ tự khóa và thiết kế chia sẻ dữ liệu. |
| Scheduler-bound | Luồng runnable nhiều nhưng phải chờ được cấp CPU; CPU hoặc quota có thể bão hòa. | Run queue, context switch, CPU throttling, affinity và giới hạn container. |
| Dependency-bound | Thời gian chờ tập trung ở lời gọi dịch vụ ngoài hoặc database. | Distributed tracing, request timeline, connection pool và timeout của dependency. |

Các loại này có thể cùng tồn tại. Ví dụ, một dịch vụ có thể vừa CPU-bound khi nén dữ liệu vừa I/O-bound khi ghi kết quả. Cần phân tích từng giai đoạn hoặc từng request thay vì gán một nhãn cho toàn bộ chương trình.

### Ví dụ so sánh hai chương trình cùng mất 3 giây

**Chương trình A:** wall time 3 giây, CPU time 2,8 giây, CPU usage cao. Khả năng lớn là chương trình dành phần lớn thời gian để tính toán. CPU profile sẽ giúp tìm hàm tốn nhiều mẫu nhất.

**Chương trình B:** wall time 3 giây, CPU time 0,2 giây, phần lớn thời gian chờ phản hồi database. Tối ưu vòng lặp CPU có thể không làm request nhanh hơn đáng kể; cần xem query, network, connection pool và thời gian chờ.

Hai chương trình có cùng wall time nhưng nút thắt khác nhau. Đo CPU time cùng wall time là bước phân loại ban đầu rất hữu ích.

## 9. Quy trình profiling có thể lặp lại

Một quy trình đo tốt nên có giả thuyết rõ, workload đại diện và cách so sánh trước/sau nhất quán.

1. **Xác định mục tiêu.** Chẳng hạn giảm P95 latency, tăng throughput, giảm RSS hoặc giảm thời gian xử lý một batch.
2. **Chọn workload đại diện.** Dùng dữ liệu, số người dùng đồng thời và cấu hình gần với tình huống cần cải thiện.
3. **Đo baseline.** Ghi wall time, CPU time, memory, I/O, latency percentile và tỷ lệ lỗi.
4. **Phân loại nút thắt.** Dùng CPU profile, memory profile, off-CPU profile hoặc I/O profile tùy dấu hiệu.
5. **Đặt giả thuyết.** Ví dụ: một hàm parse chiếm 40% CPU; một query chờ 1,5 giây; hoặc allocation churn làm GC thường xuyên.
6. **Thay đổi một yếu tố chính.** Giữ các điều kiện khác ổn định để có thể quy kết kết quả.
7. **Đo lại cùng workload.** So sánh cùng đơn vị, cùng môi trường và cùng thời gian warm-up.
8. **Kiểm tra đánh đổi.** Một thay đổi có thể giảm latency nhưng tăng RAM, hoặc tăng throughput nhưng làm P99 xấu đi.
9. **Lưu dữ liệu và bối cảnh.** Ghi phiên bản mã, cấu hình, dữ liệu đầu vào, tải nền và cách thu thập profile.

### Vì sao cần nhiều lần đo?

Hiệu năng chịu ảnh hưởng của trạng thái cache, JIT warm-up, garbage collection, tải nền, tần số CPU, nhiệt độ, trạng thái thiết bị lưu trữ và mạng. Một lần chạy có thể bị lệch bởi nhiễu. Nên thực hiện nhiều lần, so sánh phân bố và báo cáo các percentile hoặc khoảng dao động thay vì chỉ chọn kết quả tốt nhất.

Khi benchmark dịch vụ, nên tách thời gian warm-up khỏi thời gian đo nếu runtime có JIT hoặc cache cần khởi tạo. Cần tránh chạy nhiều benchmark cạnh tranh cùng tài nguyên trên một máy nếu mục tiêu là so sánh chính xác.

### Hiểu overhead của profiler

Profiler cũng tiêu thụ CPU, bộ nhớ và I/O. Instrumentation quá chi tiết có thể làm chương trình chậm đáng kể; tracing mọi system call có thể tạo lượng dữ liệu lớn; heap snapshot có thể tạm dừng runtime hoặc tăng bộ nhớ. Chọn mức thu thập đủ trả lời câu hỏi, kiểm tra overhead và cân nhắc lấy mẫu khi quan sát hệ thống production.

## 10. Một số công cụ tổng quan trên Linux

Các lệnh sau giúp thu thập dấu hiệu ban đầu. Chúng không thay thế profile chuyên sâu và đầu ra phụ thuộc kernel, quyền, phiên bản công cụ cùng cấu hình máy.

| Công cụ/lệnh | Mục đích chính |
|---|---|
| `top` hoặc `htop` | Quan sát CPU, memory và tiến trình theo thời gian. |
| `pidstat -u -p PID 1` | Theo dõi CPU user/system của tiến trình theo chu kỳ. |
| `vmstat 1` | Quan sát run queue, bộ nhớ, swap, block I/O và CPU ở mức hệ thống. |
| `iostat -xz 1` | Theo dõi thông lượng, IOPS, latency và hàng đợi thiết bị. |
| `perf stat` | Thu thập bộ đếm hiệu năng cho một workload. |
| `perf record -g` | Lấy mẫu CPU và stack trace. |
| `strace -T` | Theo dõi system call và thời lượng. |
| `/usr/bin/time -v` | Đo thời gian, CPU time và một số thống kê tài nguyên của lệnh. |
| `ss -ti` | Quan sát trạng thái và thông tin TCP của socket. |

Ví dụ kết hợp quan sát tiến trình và hệ thống:

```bash
pidstat -u -r -d -p 1234 1
vmstat 1
iostat -xz 1
```

Các lệnh có thể chạy trong những terminal riêng để quan sát cùng một workload. Cần ghi rõ thời điểm bắt đầu/kết thúc và tránh để công cụ giám sát tạo tải đáng kể.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| “Wall time trừ CPU time chính là I/O wait.” | Phần chênh lệch còn gồm blocked time, runnable wait, sleep, lock wait và các khoảng chờ khác. |
| “CPU profile không thấy hàm nào tốn thời gian nghĩa là chương trình không có nút thắt.” | CPU sampling chủ yếu thấy thời gian on-CPU; cần off-CPU, I/O hoặc tracing để tìm thời gian chờ. |
| “CPU time của tiến trình luôn nhỏ hơn wall time.” | Tổng CPU time của nhiều luồng chạy song song có thể lớn hơn wall time. |
| “RSS chính là kích thước heap.” | RSS gồm các trang đang cư trú của tiến trình, có thể chứa heap, stack, thư viện và mapping khác. |
| “Allocation rate cao chắc chắn là memory leak.” | Có thể là allocation churn; cần xem live/retained heap và đường tham chiếu. |
| “Nhiều page fault luôn là lỗi.” | Minor fault thường được xử lý không cần đọc từ thiết bị lưu trữ; cần xem loại fault và tác động. |
| “I/O throughput cao nghĩa là mọi thao tác nhanh.” | Throughput, IOPS, latency và queue depth đo các khía cạnh khác nhau. |
| “Một lần benchmark nhanh hơn chứng minh tối ưu đã thành công.” | Nhiễu và trạng thái hệ thống có thể ảnh hưởng kết quả; cần đo lặp lại cùng workload và so sánh phân bố. |
| “Càng bật nhiều profiler càng tìm ra nguyên nhân nhanh.” | Công cụ có overhead; thu thập không đúng câu hỏi có thể làm nhiễu và tạo quá nhiều dữ liệu. |

## 12. Tự kiểm tra

**Câu 1.** Một request mất 4 giây wall time nhưng chỉ tiêu thụ 0,5 giây CPU time. Có thể kết luận ngay 3,5 giây còn lại là I/O wait không?

**Gợi ý:** Không. Phần chênh lệch có thể gồm I/O wait, lock wait, sleep, runnable wait và các khoảng chờ khác. Cần off-CPU profile hoặc trace để phân loại.

**Câu 2.** Một tiến trình có 4 luồng, mỗi luồng chạy CPU trung bình 0,8 giây trong một khoảng wall time 1 giây. Tổng CPU time có thể là bao nhiêu?

**Gợi ý:** Có thể xấp xỉ 3,2 giây CPU time, tương đương sử dụng trung bình 3,2 lõi trong khoảng đo nếu các luồng thực sự chạy song song.

**Câu 3.** CPU profile cho thấy hàm `recv` hầu như không xuất hiện, nhưng request mất nhiều giây chờ server khác. Vì sao?

**Gợi ý:** CPU profiler lấy mẫu khi luồng đang chạy. Khi `recv` chặn luồng, thời gian chờ không tiêu thụ CPU nên không xuất hiện nhiều trong CPU profile.

**Câu 4.** Allocation rate tăng mạnh nhưng live heap ổn định có thể chỉ ra điều gì?

**Gợi ý:** Chương trình tạo và giải phóng nhiều đối tượng ngắn hạn, gây allocation churn. Cần kiểm tra allocation profile và chi phí GC/allocator.

**Câu 5.** Vì sao I/O throughput cao vẫn có thể đi kèm P99 latency cao?

**Gợi ý:** Một số thao tác có thể phải chờ hàng đợi dài hoặc truy cập chậm, dù tổng dữ liệu truyền trong một giây vẫn lớn. Cần xem latency phân vị và queue depth.

**Câu 6.** Nếu nhiều luồng ở trạng thái runnable nhưng CPU quota của container đã bị dùng hết trong chu kỳ, cần điều tra chỉ số nào?

**Gợi ý:** Kiểm tra CPU throttling, quota cgroup, run queue và thời gian chờ scheduler. Tối ưu I/O không giải quyết trực tiếp tình trạng chưa được cấp CPU.

## Kết luận

Profiling hiệu quả bắt đầu bằng việc phân biệt thời gian hoàn tất với thời gian CPU thực sự chạy. CPU profile cho biết mã nào tiêu thụ CPU; off-CPU profile giúp tìm thời gian chờ; memory profile phân tích cấp phát và đối tượng được giữ; I/O profile làm rõ throughput, latency và hàng đợi. Wall-clock time trừ CPU time không tự động bằng I/O wait vì còn nhiều trạng thái chờ khác. Khi kết hợp các phép đo theo workload đại diện, người phát triển có thể xác định đúng nút thắt, chọn thay đổi phù hợp và kiểm chứng kết quả mà không tối ưu nhầm thành phần.

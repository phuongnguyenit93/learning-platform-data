# Theo dõi lời gọi hệ thống, stack và hồ sơ lấy mẫu

Khi một chương trình chạy chậm, treo hoặc tiêu thụ CPU bất thường, chỉ nhìn vào mã nguồn thường chưa đủ để xác định nguyên nhân. Chương trình có thể đang tính toán trong không gian người dùng, chờ kernel hoàn tất I/O, tranh chấp khóa giữa các luồng hoặc liên tục chuyển đổi giữa user mode và kernel mode. Theo dõi lời gọi hệ thống, thu thập stack trace và lập hồ sơ lấy mẫu cung cấp ba góc nhìn bổ sung để tìm ra đường đi thực tế của chương trình.

Bài này tập trung vào ba câu hỏi:

- **Chương trình yêu cầu hệ điều hành làm gì?** Theo dõi system call cho biết lời gọi, đối số, kết quả và thời gian thực hiện.
- **Mã nào đã dẫn chương trình đến vị trí hiện tại?** Stack trace cho biết chuỗi hàm đang hoạt động tại một thời điểm hoặc tại một sự kiện.
- **CPU dành thời gian ở đâu?** Sampling profiler lấy mẫu định kỳ để ước lượng những hàm và nhánh gọi đang tiêu thụ CPU.

Các ví dụ lệnh sử dụng Linux và công cụ **strace**, **gdb**, **perf**. Khái niệm có thể áp dụng cho hệ điều hành và công cụ quan sát khác, dù tên lệnh và cơ chế thu thập sẽ khác nhau.

## 1. Vị trí của các kỹ thuật trong hệ thống

Một tiến trình thông thường chạy mã ứng dụng ở **user mode**. Ở chế độ này, mã ứng dụng bị giới hạn quyền truy cập phần cứng và tài nguyên hệ thống. Khi cần mở tệp, đọc dữ liệu từ socket, tạo tiến trình, chờ sự kiện hoặc yêu cầu một dịch vụ được kernel quản lý, chương trình đi qua giao diện **system call** để chuyển quyền điều khiển sang **kernel mode**.

Một lời gọi thư viện như **fopen()** có thể thực hiện nhiều thao tác nội bộ và cuối cùng gọi một hoặc nhiều system call như **openat()**, **read()** và **close()**. Ngược lại, nhiều hàm thư viện chỉ tính toán trong user mode nên không tạo system call. Vì vậy, số lượng lời gọi hàm trong mã nguồn không đồng nghĩa với số lượng lần chuyển vào kernel.

Trong quá trình thực thi, mỗi luồng có ngăn xếp lời gọi riêng. Stack lưu các khung gọi hàm (stack frame), thường chứa địa chỉ quay về, dữ liệu phục vụ lời gọi và một phần trạng thái của hàm. Khi chương trình chuyển vào kernel, kernel cũng sử dụng ngăn xếp dành cho hoạt động trong kernel. Stack trace thường trình bày các khung hàm theo thứ tự từ vị trí đang chạy ngược về các hàm đã gọi nó.

Ba kỹ thuật quan sát nhìn vào các phần khác nhau:

| Kỹ thuật | Dữ liệu quan sát | Câu hỏi phù hợp |
|---|---|---|
| Theo dõi system call | Tên lời gọi, đối số, giá trị trả về, lỗi và thời gian | Tiến trình đang tương tác với kernel như thế nào? |
| Stack trace | Chuỗi hàm tại một thời điểm hoặc khi có sự kiện | Đường gọi nào dẫn đến thao tác hoặc trạng thái này? |
| Sampling profile | Các mẫu vị trí CPU và call stack theo thời gian | Hàm nào chiếm phần lớn thời gian CPU? |

Không kỹ thuật nào tự giải thích toàn bộ hệ thống. Kết hợp chúng giúp nối hành vi ở cấp kernel với đường gọi trong ứng dụng và chi phí CPU.

## 2. Theo dõi lời gọi hệ thống

### 2.1. System call cung cấp thông tin gì?

Một system call thường có các thành phần có thể quan sát:

- **Tên lời gọi:** ví dụ **openat**, **read**, **write**, **futex**, **connect**, **poll** hoặc **epoll_wait**.
- **Đối số:** chẳng hạn đường dẫn tệp, file descriptor, địa chỉ socket, kích thước dữ liệu hoặc thời gian chờ.
- **Kết quả:** số byte đã đọc, file descriptor mới, số sự kiện sẵn sàng hoặc giá trị trả về.
- **Lỗi:** khi lời gọi thất bại, công cụ có thể hiển thị mã lỗi như **ENOENT**, **EACCES** hoặc **ECONNREFUSED**.
- **Thời gian:** khoảng thời gian từ lúc vào lời gọi đến lúc lời gọi trả quyền điều khiển về user mode.

Ví dụ, một dòng đầu ra minh họa của **strace** có thể trông như sau:

    14:22:10.123456 openat(AT_FDCWD, "/var/data.bin", O_RDONLY) = 3 <0.000091>
    14:22:10.123610 read(3, ..., 4096) = 4096 <0.000084>
    14:22:10.124001 connect(5, ..., ...) = -1 ECONNREFUSED <0.000327>

Dòng đầu cho biết chương trình mở tệp và nhận file descriptor **3**. Dòng thứ hai đọc được 4096 byte. Dòng cuối cho biết kết nối thất bại với lỗi **ECONNREFUSED**. Thời gian trong dấu ngoặc nhọn là thời gian quan sát được cho lời gọi, không phải phép đo riêng phần CPU kernel đã sử dụng.

### 2.2. Dùng strace để quan sát một tiến trình

Có thể chạy một chương trình dưới sự theo dõi:

    strace -f -ttT -yy -o trace.log ./my-app

Các tùy chọn thường dùng:

- **-f:** theo dõi cả tiến trình con được tạo ra.
- **-tt:** in dấu thời gian với độ phân giải cao.
- **-T:** in thời lượng của từng system call.
- **-yy:** bổ sung thông tin diễn giải file descriptor khi có thể.
- **-o trace.log:** ghi kết quả vào tệp.

Nếu chương trình đã chạy, có thể gắn vào PID của nó:

    strace -f -ttT -p "$PID" -e trace=read,write,openat,connect,accept4,poll,ppoll,epoll_wait,futex

Tùy chọn **-e trace=...** giới hạn những system call được ghi nhận. Lọc theo nhóm lời gọi liên quan giúp log ngắn hơn và giảm chi phí quan sát. Tên lời gọi có thể khác nhau giữa các phiên bản kernel, kiến trúc và ứng dụng.

Để xem thống kê tổng hợp thay vì từng sự kiện:

    strace -c -f -- ./my-app

Bảng tổng hợp thường có số lần gọi, số lỗi, thời gian tích lũy và thời gian trung bình. Nó giúp nhận ra lời gọi nào xuất hiện nhiều hoặc chiếm nhiều thời gian quan sát. Tuy nhiên, số lần gọi lớn chưa chắc là nguyên nhân chính: một lời gọi có thể rất nhanh, còn một lời gọi hiếm có thể chờ lâu.

### 2.3. Đọc dấu hiệu trong kết quả

Một số mẫu thường gặp:

- Nhiều **openat()** hoặc **stat()** có thể cho thấy chương trình liên tục tra cứu tệp hoặc metadata. Cần kiểm tra đường đi dữ liệu và khả năng tái sử dụng kết quả.
- Nhiều **read()** và **write()** nhỏ có thể gợi ý kích thước I/O chưa phù hợp hoặc cách gom dữ liệu chưa hiệu quả. Nhưng số lần gọi tự nó chưa chứng minh I/O vật lý đang xảy ra; dữ liệu đọc có thể đã nằm trong page cache.
- **futex()** thường xuất hiện khi runtime hoặc thư viện đồng bộ hóa luồng. Nó có thể phản ánh chờ khóa, đánh thức luồng hoặc hoạt động đồng bộ bình thường. Cần xem thời lượng, tần suất và stack gọi trước khi kết luận có tranh chấp khóa.
- **poll()**, **ppoll()** và **epoll_wait()** thường cho thấy chương trình đang chờ sự kiện I/O. Thời gian chờ dài có thể là hành vi mong đợi của một máy chủ nhàn rỗi.
- **connect()** thất bại với **ECONNREFUSED** cho biết kết nối bị từ chối tại đích hoặc trên đường đi. Cần kết hợp với cấu hình mạng và trạng thái dịch vụ đích để tìm nguyên nhân.

Thời lượng system call là thời gian trôi qua trong lúc lời gọi chưa trả về. Khoảng thời gian này có thể bao gồm xử lý trong kernel, chờ thiết bị hoặc mạng, chờ một luồng khác và thời gian bị scheduler tạm dừng. Vì vậy, thời gian tích lũy trong **strace** không đồng nghĩa với lượng CPU mà tiến trình đã tiêu thụ.

### 2.4. Giới hạn của system call tracing

**strace** thường dựa vào cơ chế **ptrace** để quan sát tiến trình. Việc dừng và tiếp tục tiến trình tại các điểm vào/ra system call có thể làm thay đổi thời gian chạy, đặc biệt với ứng dụng có tần suất system call cao. Đây là **observer effect**: công cụ quan sát có thể tác động đến đối tượng đang đo.

Ngoài ra, system call trace có thể chứa đường dẫn tệp, địa chỉ mạng, nội dung bộ đệm hoặc dữ liệu nhạy cảm trong đối số. Khi thu thập trên hệ thống thật, hãy giới hạn lời gọi, PID và thời gian theo dõi; bảo vệ tệp log như dữ liệu vận hành có kiểm soát truy cập.

## 3. Stack trace và cách đọc đường gọi

### 3.1. Stack trace biểu diễn điều gì?

Stack trace là ảnh chụp chuỗi khung gọi hàm của một luồng tại một thời điểm. Một stack trace minh họa có thể có dạng:

    #0  wait_for_event()
    #1  event_loop()
    #2  serve_connection()
    #3  worker_thread()
    #4  start_thread()

Đọc từ trên xuống dưới, luồng đang ở **wait_for_event()**, được gọi bởi **event_loop()**, rồi **serve_connection()** và các hàm khởi tạo luồng. Stack trace cho biết đường gọi đã dẫn đến vị trí hiện tại. Nó không cho biết toàn bộ lịch sử trước đó, cũng không tự chứng minh hàm phía trên là nguyên nhân gốc.

Stack trace hữu ích khi:

- Một tiến trình bị treo hoặc một luồng chờ quá lâu.
- Ứng dụng gặp lỗi và cần biết chuỗi hàm dẫn đến vị trí lỗi.
- Cần xác định system call nào được gọi từ đường mã nào.
- Cần xem các luồng đang chạy hoặc chờ ở những điểm nào.
- Cần giải thích vì sao một hàm xuất hiện trong hồ sơ lấy mẫu.

### 3.2. Thu thập stack của các luồng

Với ứng dụng native có symbol phù hợp, **gdb** có thể lấy backtrace của từng luồng:

    gdb -q -batch -ex "thread apply all bt" -p "$PID"

Lệnh yêu cầu debugger gắn vào tiến trình và in backtrace của mọi luồng. Việc attach có thể tạm dừng tiến trình trong lúc thu thập, vì vậy cần cân nhắc tác động lên dịch vụ có yêu cầu độ trễ nghiêm ngặt.

Để diễn giải stack tốt hơn, cần có symbol và thông tin gỡ lỗi phù hợp. Nếu binary đã bị loại bỏ symbol, stack có thể chỉ hiện địa chỉ hoặc tên thư viện mà thiếu tên hàm và số dòng. Bản build có debug information thường giúp ánh xạ địa chỉ về hàm và mã nguồn chính xác hơn.

### 3.3. Vì sao stack trace có thể thiếu hoặc sai lệch?

Việc dựng lại stack (stack unwinding) cần thông tin về cách khôi phục khung gọi. Một số yếu tố làm kết quả không đầy đủ:

- **Compiler optimization:** hàm có thể được inline, tail-call hoặc tái sắp xếp; khung hàm trong mã nguồn không nhất thiết xuất hiện thành một frame riêng.
- **Frame pointer:** một số bản build tối ưu hóa hoặc loại bỏ frame pointer. Công cụ cần thông tin unwind khác, chẳng hạn DWARF, để dựng stack.
- **Thiếu symbol:** địa chỉ máy vẫn có thể thu thập được nhưng khó quy về tên hàm.
- **JIT và runtime:** mã được biên dịch khi chạy cần cơ chế cung cấp symbol và ánh xạ địa chỉ riêng.
- **Stack của luồng khác:** mỗi luồng có call stack riêng. Một stack trace chỉ đại diện cho luồng hoặc mẫu đã được thu thập.
- **Lập trình bất đồng bộ:** callback, coroutine hoặc task có thể tiếp tục trên luồng khác. Stack vật lý tại một thời điểm có thể không thể hiện đầy đủ chuỗi quan hệ logic của task.

Cần phân biệt stack trace với nội dung thô của vùng nhớ stack. Stack trace là cách công cụ diễn giải các frame gọi hàm; nó không phải bản sao đầy đủ của mọi byte trong vùng nhớ stack.

## 4. Hồ sơ lấy mẫu (sampling profile)

### 4.1. Cơ chế lấy mẫu

Sampling profiler ghi nhận trạng thái chương trình theo những khoảng thời gian định kỳ hoặc tại các sự kiện đã chọn. Với CPU sampling, công cụ lấy mẫu bộ đếm lệnh (program counter) và thường cố gắng thu thập call stack tại thời điểm lấy mẫu. Sau nhiều mẫu, công cụ tổng hợp số mẫu gắn với từng hàm hoặc nhánh gọi.

Giả sử profiler lấy 99 mẫu mỗi giây trong 30 giây, tổng cộng có khoảng 2970 mẫu. Nếu một hàm xuất hiện trong 900 mẫu, tỷ lệ mẫu gắn với hàm đó xấp xỉ 30%. Đây là ước lượng thống kê về phần thời gian CPU được lấy mẫu ở đường thực thi đó, không phải số lần hàm được gọi.

Lấy mẫu thường ít xâm lấn hơn việc ghi mọi lời gọi hàm hoặc mọi system call, nhưng vẫn có chi phí. Tần suất lấy mẫu cao hơn tạo nhiều dữ liệu và có thể tăng overhead. Mẫu ít thì kết quả nhiễu hơn, đặc biệt với các hàm chạy rất ngắn hoặc workload biến động mạnh.

### 4.2. Tạo CPU profile bằng perf

Có thể thu thập profile khi khởi chạy chương trình:

    perf record -F 99 -g -- ./my-app
    perf report

Hoặc thu thập một tiến trình đang chạy trong khoảng 30 giây:

    perf record -F 99 -g -p "$PID" -- sleep 30
    perf report

Trong đó:

- **record** thu thập các mẫu và lưu vào tệp dữ liệu perf.
- **-F 99** yêu cầu tần suất lấy mẫu khoảng 99 Hz.
- **-g** yêu cầu thu thập call graph để xem các frame gọi hàm.
- **-p "$PID"** giới hạn việc thu thập vào tiến trình có PID tương ứng.
- **sleep 30** xác định khoảng thời gian thu thập trong ví dụ attach tiến trình.

Nếu môi trường thiếu frame pointer hoặc cần phương pháp unwind khác, có thể thử DWARF:

    perf record -F 99 --call-graph dwarf -p "$PID" -- sleep 30

Phương pháp phù hợp phụ thuộc cách binary được biên dịch, kiến trúc, phiên bản kernel và cấu hình **perf**. Việc đọc symbol cũng phụ thuộc quyền truy cập và gói debug information đã cài đặt.

### 4.3. Đọc profile và flame graph

Trong **perf report**, có thể sắp xếp các hàm theo tỷ lệ mẫu để tìm điểm nóng. Hai khái niệm cần phân biệt:

- **Self time:** mẫu được quy trực tiếp cho hàm đang xét, không tính các hàm con.
- **Inclusive time:** tổng mẫu trong hàm và toàn bộ nhánh hàm con của nó.

Một hàm có inclusive time cao có thể chỉ là hàm điều phối gọi đến một hàm con đắt đỏ. Khi tìm nơi cần tối ưu, hãy xem cả self time và các nhánh con.

Flame graph biểu diễn call stack bằng các khung xếp chồng. Chiều cao thể hiện độ sâu của chuỗi gọi; chiều rộng của một khung thể hiện tỷ lệ mẫu thuộc nhánh đó. Trục ngang thường dùng để sắp xếp các stack, **không phải trục thời gian**. Một khung rộng cho thấy nhánh đó chiếm nhiều mẫu hơn trong khoảng thu thập.

Khi đọc flame graph:

1. Tìm các khung rộng ở phía trên hoặc trong nhánh đang quan tâm.
2. Mở rộng xuống các hàm con để phân biệt hàm điều phối với điểm nóng thực sự.
3. So sánh self time và inclusive time.
4. Đối chiếu với workload và thời điểm thu thập để tránh tối ưu một đường chạy không đại diện.

### 4.4. CPU sampling không đo mọi loại độ trễ

CPU sampling chủ yếu cho biết tiến trình đang chạy trên CPU ở đâu khi mẫu được lấy. Nếu luồng đang ngủ chờ mạng, chờ ổ đĩa hoặc chờ khóa, nó có thể không xuất hiện trong CPU profile trong phần lớn thời gian chờ.

Do đó:

- CPU profile tập trung ở một hàm tính toán có thể chỉ ra CPU-bound workload.
- CPU profile không có điểm nóng rõ ràng trong khi độ trễ cao có thể gợi ý chương trình đang chờ I/O, khóa hoặc tài nguyên khác.
- Muốn biết luồng đã chờ ở đâu, có thể cần system call tracing, scheduler tracing hoặc off-CPU profiling.
- Muốn đo độ trễ end-to-end, cần thêm timestamp hoặc tracing ở ranh giới request và các thành phần phụ thuộc.

Không nên kết luận rằng ứng dụng không có vấn đề chỉ vì CPU profile không có hàm nào chiếm tỷ lệ lớn. Công cụ có thể đang trả lời một câu hỏi khác với câu hỏi về độ trễ.

## 5. Kết hợp system call, stack và sampling profile

Ba loại dữ liệu trở nên hữu ích nhất khi được thu thập có mục đích và đối chiếu với nhau.

| Dấu hiệu | Góc nhìn cần kiểm tra | Hướng điều tra |
|---|---|---|
| CPU cao, một nhánh chiếm nhiều mẫu | CPU profile và stack | Xác định hàm tính toán hoặc vòng lặp nóng |
| Độ trễ cao, CPU thấp | System call và trạng thái luồng | Tìm I/O, chờ sự kiện, khóa hoặc phụ thuộc bên ngoài |
| Nhiều **futex()** kéo dài | System call và stack của các luồng | Kiểm tra khóa, thứ tự đồng bộ và điểm tranh chấp |
| Nhiều **read()**/**write()** nhỏ | System call và profile | Xem cách gom dữ liệu, bộ đệm và chi phí xử lý |
| Nhiều lần mở cùng đường dẫn | System call và stack | Tìm nơi lặp lại thao tác tra cứu hoặc mở tệp |
| Một system call chậm | Thời lượng syscall và stack người gọi | Xác định luồng gọi, đối số và tài nguyên đang chờ |

Một quy trình điều tra thực tế có thể tiến hành như sau:

1. **Xác định triệu chứng và phạm vi.** Ghi lại PID, loại workload, khoảng thời gian, mức CPU, độ trễ và tỷ lệ lỗi. Chọn một khoảng thu thập đại diện.
2. **Đặt giả thuyết.** Ví dụ: ứng dụng chờ I/O, tranh chấp khóa hoặc tiêu thụ CPU trong bước giải mã dữ liệu.
3. **Quan sát system call có chọn lọc.** Dùng **strace** trên một tiến trình hoặc một nhóm system call phù hợp. Tìm lời gọi có tần suất hoặc thời lượng đáng chú ý.
4. **Lấy stack tại vị trí cần giải thích.** Nếu một system call hoặc trạng thái chờ đáng chú ý, tìm stack của luồng liên quan để xác định đường gọi trong ứng dụng.
5. **Thu thập CPU profile.** Dùng **perf** trong khoảng thời gian tương ứng để tìm nhánh thực thi chiếm CPU.
6. **Đối chiếu theo thời gian và luồng.** Kiểm tra PID/TID, timestamp, container và workload. Không ghép hai kết quả khác thời điểm như thể chúng mô tả cùng một sự kiện.
7. **Kiểm chứng giả thuyết.** Thay đổi một yếu tố có kiểm soát, chạy lại workload tương đương và so sánh độ trễ, CPU cùng các dấu hiệu quan sát.

### 5.1. Ví dụ: độ trễ cao nhưng CPU thấp

Giả sử một dịch vụ có độ trễ phản hồi tăng, trong khi CPU vẫn thấp. CPU profile không cho thấy một hàm tính toán nào chiếm ưu thế. Khi theo dõi system call, thấy các luồng thường xuyên chờ trong **epoll_wait()** hoặc **poll()**.

Dấu hiệu này cho biết các luồng dành thời gian chờ sự kiện. Nó chưa xác định sự kiện nào bị chậm. Bước tiếp theo là xem stack của các luồng, kiểm tra thời gian chờ, số kết nối đang hoạt động và trạng thái dịch vụ phụ thuộc. Nếu ứng dụng chờ phản hồi từ dịch vụ khác, cần tiếp tục đo ở ranh giới request và kết nối mạng.

Kết luận hợp lý ở giai đoạn này là ứng dụng đang dành nhiều thời gian chờ. Chưa đủ bằng chứng để quy trách nhiệm cho CPU, ổ đĩa hoặc mạng nếu chưa đo các thành phần đó.

### 5.2. Ví dụ: CPU cao trong một nhánh gọi

Một chương trình xử lý tệp có CPU tăng mạnh. **perf report** cho thấy nhiều mẫu nằm trong **parse_record()** và các hàm con của nó. Flame graph cũng có một nhánh rộng bắt nguồn từ hàm phân tích dữ liệu.

Stack cho biết đường gọi từ vòng xử lý tệp đến **parse_record()**. Nếu system call trace cho thấy số lần **read()** không tăng tương ứng, khả năng đáng kiểm tra là chi phí phân tích sau khi dữ liệu đã được đọc vào bộ nhớ. Có thể đo riêng bước parse, kiểm tra thuật toán, cấp phát bộ nhớ và xử lý chuỗi.

Profile giúp ưu tiên vùng mã có chi phí CPU cao. Sau khi tối ưu, cần chạy lại cùng loại dữ liệu và so sánh profile mới để xác nhận thay đổi đã giảm chi phí thực tế.

## 6. Các yếu tố môi trường ảnh hưởng đến kết quả

### 6.1. Tiến trình, luồng và container

PID trong container có thể khác PID nhìn từ host do PID namespace. Một công cụ chạy trên host và một công cụ chạy trong container có thể hiển thị các định danh khác nhau cho cùng tiến trình. Khi ghép dữ liệu, cần xác định đúng host PID, container PID và TID.

Giới hạn CPU, memory và I/O trong cgroup cũng ảnh hưởng đến hành vi. Một tiến trình có thể chờ vì bị giới hạn tài nguyên hoặc vì các tiến trình khác cùng chia sẻ tài nguyên. Profile chỉ nhìn vào một PID có thể bỏ qua nguyên nhân nằm ở môi trường chạy.

### 6.2. Quyền và cấu hình kernel

Các công cụ quan sát có thể bị giới hạn bởi quyền người dùng, cấu hình bảo mật, **perf_event_paranoid**, chính sách container hoặc khả năng hỗ trợ của kernel. Nếu công cụ không thu thập được kernel stack hay symbol, cần kiểm tra cấu hình và quyền trước khi diễn giải dữ liệu thiếu.

Việc cần quyền cao không có nghĩa là nên chạy mọi công cụ với quyền cao trên hệ thống sản xuất. Hãy dùng quyền tối thiểu đủ cho câu hỏi đang điều tra và tuân thủ chính sách vận hành.

### 6.3. Chi phí và quyền riêng tư

Ghi mọi system call có thể tạo log rất lớn và làm thay đổi timing. Sampling profile tạo ít sự kiện hơn nhưng vẫn tiêu tốn CPU và bộ nhớ. Stack và symbol cũng có thể để lộ tên hàm, cấu trúc nội bộ và thông tin triển khai.

Khi thu thập trên môi trường thật:

- Giới hạn tiến trình, system call, tần suất và thời lượng.
- Ưu tiên lấy mẫu hoặc lọc sự kiện trước khi tăng mức chi tiết.
- Tránh ghi nội dung bộ đệm hoặc đối số có thể chứa thông tin bí mật.
- Giới hạn quyền đọc và thời gian lưu log/profile.
- So sánh với số liệu trước khi bật công cụ để nhận biết observer effect.

## 7. Chọn kỹ thuật theo câu hỏi

Có thể dùng các câu hỏi sau để chọn công cụ:

- Cần biết tiến trình mở tệp, kết nối mạng hay chờ khóa? Bắt đầu bằng system call tracing.
- Cần biết hàm nào đã gọi một system call hoặc luồng đang dừng ở đâu? Thu thập stack trace.
- Cần tìm nhánh tiêu thụ CPU trong một workload? Dùng sampling profiler.
- Cần tìm nguyên nhân độ trễ khi CPU thấp? Kết hợp system call, stack, scheduler hoặc off-CPU tracing và tracing ở cấp request.
- Cần quan sát có chọn lọc trên hệ thống tải cao? Có thể xem xét các công cụ dựa trên eBPF hoặc tracepoint, sau khi đánh giá hỗ trợ kernel, quyền và overhead.

Không nên chọn công cụ chỉ vì nó tạo ra nhiều dữ liệu. Hãy bắt đầu từ câu hỏi, chọn tín hiệu có thể trả lời câu hỏi đó, rồi tăng độ chi tiết khi bằng chứng cho thấy cần thiết.

## 8. Kiểm tra mức độ hiểu

Một kỹ sư quan sát một tiến trình và thấy **strace** ghi nhận một số lần **futex()** có thời lượng dài. CPU profile lại không cho thấy một hàm tính toán nào chiếm nhiều mẫu.

Cách diễn giải phù hợp là tiến trình có thể đang dành thời gian chờ đồng bộ hoặc một luồng khác. Cần kiểm tra stack của các luồng, tần suất và ngữ cảnh **futex()** để tìm đường gọi và loại chờ. Chỉ riêng tên system call chưa chứng minh có deadlock; một lần chờ khóa ngắn hoặc chờ điều kiện có thể là hoạt động bình thường.

Một trường hợp khác: CPU profile cho thấy **compress_block()** chiếm tỷ lệ mẫu lớn, trong khi system call trace chỉ có ít thao tác I/O. Khi đó, cần ưu tiên xem thuật toán nén, kích thước khối và cách cấp phát bộ nhớ. Việc tăng số lần đọc tệp sẽ không giải quyết điểm nóng đã được profile chỉ ra.

Có thể tự kiểm tra bằng cách trả lời:

1. Vì sao một lời gọi thư viện không nhất thiết tạo system call?
2. Thời lượng của system call khác CPU time như thế nào?
3. Stack trace cho biết thông tin gì và không cho biết thông tin gì?
4. Vì sao sampling profile là ước lượng thống kê thay vì bộ đếm chính xác số lần gọi hàm?
5. Vì sao CPU profile có thể không chỉ ra nguyên nhân của một độ trễ cao?
6. Khi nào cần kết hợp system call tracing với stack trace và sampling profile?

Khi trả lời được các câu hỏi này, người học có thể chọn đúng loại bằng chứng để phân biệt chi phí tính toán, chi phí tương tác với kernel và thời gian chờ trong một hệ thống đang chạy.


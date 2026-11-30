# Phân biệt chương trình, tiến trình, luồng, lõi xử lý và máy chủ

Khi mở một ứng dụng, hệ điều hành nạp chương trình vào bộ nhớ và tạo môi trường để mã lệnh chạy. Một ứng dụng có thể gồm một hoặc nhiều tiến trình; mỗi tiến trình có thể có một hoặc nhiều luồng; các luồng được bộ lập lịch phân phối lên những lõi xử lý hoặc bộ xử lý logic của CPU. Nếu ứng dụng cung cấp dịch vụ qua mạng, nó có thể chạy trên một máy chủ vật lý, máy ảo hoặc hạ tầng đám mây.

Các khái niệm **chương trình (program)**, **tiến trình (process)**, **luồng (thread)**, **lõi xử lý (CPU core)** và **máy chủ (server)** liên quan với nhau nhưng không cùng một loại đối tượng:

- Chương trình là tập lệnh và dữ liệu được lưu trữ để máy tính có thể thực thi.
- Tiến trình là một thực thể thực thi do hệ điều hành quản lý, có không gian địa chỉ và tài nguyên riêng.
- Luồng là một dòng thực thi bên trong tiến trình.
- Lõi xử lý là phần cứng trong CPU có khả năng thực thi lệnh.
- Máy chủ là máy tính hoặc môi trường tính toán đảm nhiệm vai trò cung cấp dịch vụ cho các client.

Hiểu đúng các khái niệm này giúp giải thích vì sao một chương trình có thể mở nhiều tiến trình, vì sao một tiến trình có thể dùng nhiều luồng, vì sao nhiều luồng phải chia sẻ thời gian CPU và vì sao một máy chủ có thể chạy nhiều dịch vụ cùng lúc.

## 1. Nhìn nhanh mối quan hệ giữa năm khái niệm

| Khái niệm | Bản chất | Câu hỏi giúp nhận diện |
|---|---|---|
| Chương trình | Mã lệnh và dữ liệu được lưu trong tệp hoặc được cung cấp cho môi trường thực thi | Máy tính cần thực thi nội dung nào? |
| Tiến trình | Một lần thực thi được hệ điều hành quản lý | Chương trình đang chạy dưới danh tính và tài nguyên nào? |
| Luồng | Một dòng lệnh đang được lập lịch bên trong tiến trình | Phần nào của tiến trình đang thực hiện công việc? |
| Lõi xử lý | Đơn vị phần cứng thực thi lệnh trong CPU | Phần cứng nào đang thực hiện lệnh? |
| Máy chủ | Máy hoặc môi trường đảm nhiệm vai trò cung cấp dịch vụ | Dịch vụ đang được triển khai và phục vụ ở đâu? |

Mối quan hệ thường gặp:

    Tệp chương trình
          |
          | khởi chạy
          v
      Tiến trình
       /      \
      v        v
   Luồng 1   Luồng 2   ...   Luồng N
      \        |                 /
       \       |                /
        Bộ lập lịch của hệ điều hành
                   |
                   v
       Các CPU logic / lõi xử lý
                   |
                   v
             Phần cứng CPU

Máy chủ là môi trường triển khai bao quanh các tiến trình và tài nguyên phần cứng. Một máy chủ có thể chạy nhiều chương trình, tiến trình và dịch vụ; nó không phải là một cấp nằm bên trong tiến trình hoặc luồng.

## 2. Chương trình (Program)

**Chương trình** là tập hợp lệnh và dữ liệu được biểu diễn theo định dạng mà một môi trường thực thi có thể xử lý. Chương trình có thể là:

- Tệp thực thi đã được biên dịch, chẳng hạn một chương trình native.
- Mã nguồn hoặc bytecode được một trình thông dịch hay máy ảo thực thi.
- Script chạy thông qua một runtime, chẳng hạn Python hoặc shell.
- Một gói ứng dụng gồm nhiều tệp thực thi, thư viện, cấu hình và tài nguyên.

Chương trình thường tồn tại trên thiết bị lưu trữ trước khi chạy. Nó có thể được sao chép, cài đặt, cập nhật hoặc xóa mà không nhất thiết đang có tiến trình tương ứng hoạt động.

### 2.1. Mã lệnh và dữ liệu

Một tệp thực thi có thể chứa nhiều vùng hoặc phần khác nhau:

- Mã lệnh (code/text): các chỉ thị mà CPU hoặc runtime thực thi.
- Dữ liệu khởi tạo: các biến toàn cục hoặc dữ liệu có giá trị ban đầu.
- Dữ liệu chưa khởi tạo: vùng được cấp phát và thường được khởi tạo về 0 khi nạp.
- Thông tin liên kết và metadata: thư viện phụ thuộc, symbol, quyền, định dạng và thông tin phục vụ loader.

Khi chạy, hệ điều hành và loader tạo các ánh xạ cần thiết vào không gian địa chỉ của tiến trình. Các trang mã lệnh thường được đặt quyền chỉ đọc và thực thi; dữ liệu có thể được đọc/ghi theo nhu cầu.

### 2.2. Một chương trình có thể tạo nhiều tiến trình

Giả sử tệp chương trình editor được khởi chạy hai lần. Hệ điều hành có thể tạo hai tiến trình riêng:

    Tệp chương trình editor
          |             |
       khởi chạy      khởi chạy
          v             v
      Process A      Process B

Hai tiến trình có thể chạy cùng một mã chương trình nhưng có trạng thái, không gian địa chỉ, luồng và tài nguyên riêng. Thay đổi dữ liệu riêng trong Process A không tự động làm thay đổi dữ liệu riêng của Process B.

Vì vậy, không nên đồng nhất một tệp chương trình với một tiến trình. Chương trình là nội dung có thể thực thi; tiến trình là một lần thực thi cụ thể.

## 3. Tiến trình (Process)

**Tiến trình** là một môi trường thực thi được hệ điều hành tạo và quản lý. Một tiến trình thường có:

- Không gian địa chỉ ảo riêng.
- Một hoặc nhiều luồng.
- Trạng thái CPU cần lưu khi tạm dừng và tiếp tục.
- Các tài nguyên kernel như file descriptor/handle, socket và đối tượng đồng bộ.
- Thông tin định danh và bảo mật như PID, UID/GID hoặc access token tùy hệ điều hành.
- Thông tin lập lịch, giới hạn tài nguyên và quan hệ với tiến trình khác.

Tiến trình tạo ranh giới quản lý và bảo vệ giữa các chương trình. Kernel và MMU giúp một tiến trình không thể tùy ý đọc hoặc ghi bộ nhớ riêng của tiến trình khác.

### 3.1. Không gian địa chỉ của tiến trình

Không gian địa chỉ ảo là tập địa chỉ mà tiến trình nhìn thấy. Nó có thể gồm các vùng:

- Mã lệnh và thư viện được ánh xạ.
- Dữ liệu toàn cục.
- Heap dùng cho cấp phát động.
- Stack của từng luồng.
- Vùng ánh xạ tệp hoặc shared memory.
- Các vùng dành cho runtime và hệ thống.

Sơ đồ đơn giản hóa:

    Không gian địa chỉ ảo của một tiến trình
    +-------------------------------+
    | Mã lệnh và thư viện           |
    +-------------------------------+
    | Dữ liệu toàn cục              |
    +-------------------------------+
    | Heap                          |
    |          tăng theo nhu cầu    |
    +-------------------------------+
    | Vùng ánh xạ                   |
    +-------------------------------+
    | Stack của các luồng           |
    +-------------------------------+

Sơ đồ chỉ mang tính khái niệm. Bố trí thực tế phụ thuộc hệ điều hành, kiến trúc, runtime, ASLR và cách nạp chương trình. Stack không nhất thiết chỉ có một vùng: mỗi luồng thường có stack riêng trong cùng không gian địa chỉ tiến trình.

Hai tiến trình có thể có cùng địa chỉ ảo nhưng ánh xạ đến các trang vật lý khác nhau. Điều này tạo cách ly bộ nhớ. Nếu cần chia sẻ, hệ điều hành có thể ánh xạ cùng một vùng nhớ vào nhiều tiến trình theo cơ chế được cấp phép.

### 3.2. Tài nguyên của tiến trình

Ngoài bộ nhớ, tiến trình có thể sở hữu hoặc tham chiếu:

- Tệp đang mở.
- Socket mạng.
- Pipe và hàng đợi thông điệp.
- Bộ định thời và timer.
- Mutex, semaphore hoặc các đối tượng đồng bộ khác.
- Quyền truy cập và danh tính bảo mật.
- Thông tin giới hạn CPU, bộ nhớ hoặc I/O.

Một số tài nguyên được chia sẻ hoặc kế thừa giữa tiến trình cha và con tùy cách tạo tiến trình và quy tắc hệ điều hành. Ví dụ, trên Unix-like systems, tiến trình con tạo bằng fork() có thể kế thừa các file descriptor đang mở; trên Windows, việc kế thừa handle phụ thuộc cách tạo tiến trình và cờ cho phép kế thừa.

### 3.3. Thông tin quản lý tiến trình

Kernel lưu cấu trúc dữ liệu để theo dõi tiến trình và các luồng của nó. Giáo trình thường dùng thuật ngữ **Process Control Block (PCB)** để mô tả tập thông tin quản lý một tiến trình, chẳng hạn:

- PID và quan hệ cha/con.
- Trạng thái tiến trình.
- Thông tin bộ nhớ và bảng trang.
- Danh sách luồng.
- Thông tin tài nguyên và bảo mật.
- Thông tin lập lịch.

PCB là mô hình khái niệm trong giáo trình. Tên, cách tổ chức và số lượng cấu trúc nội bộ khác nhau giữa các hệ điều hành.

## 4. Vòng đời và trạng thái tiến trình

Tiến trình trải qua nhiều trạng thái trong quá trình chạy. Mô hình cơ bản thường có:

- **New:** đang được tạo.
- **Ready:** đã sẵn sàng chạy, chờ CPU.
- **Running:** đang được CPU thực thi.
- **Waiting/Blocked:** đang chờ sự kiện, I/O hoặc tài nguyên.
- **Terminated:** đã kết thúc.

    New
      |
      v
    Ready <----------+
      |              |
      | được lập lịch|
      v              |
    Running ---------+
      |   bị thu hồi CPU
      |
      +------> Waiting/Blocked
      |              |
      |              | sự kiện hoàn tất
      |              v
      +----------> Ready
      |
      v
    Terminated

Các hệ điều hành thực tế có thể dùng nhiều trạng thái chi tiết hơn, chẳng hạn trạng thái ngủ có thể ngắt, không ngắt, dừng hoặc zombie.

### 4.1. Vì sao tiến trình rời CPU?

Một tiến trình hoặc luồng đang chạy có thể rời CPU khi:

- Hết quantum (lát thời gian) được cấp.
- Bị một luồng có ưu tiên cao hơn chiếm quyền theo chính sách lập lịch.
- Chờ đọc/ghi thiết bị hoặc chờ sự kiện.
- Chờ mutex, semaphore hoặc tài nguyên khác.
- Tự nhường CPU.
- Bị kết thúc hoặc bị hệ điều hành dừng.

Khi một luồng chờ I/O, scheduler có thể chạy luồng khác đang ở trạng thái Ready. Nhờ vậy, CPU vẫn có thể làm việc trong lúc thiết bị hoàn tất yêu cầu.

### 4.2. PID và định danh tiến trình

Hệ điều hành gán định danh cho tiến trình, thường gọi là PID. PID giúp công cụ quản trị, debugger và ứng dụng hệ thống tham chiếu đến tiến trình.

PID có thể được tái sử dụng sau khi tiến trình kết thúc. Vì vậy, trong hệ thống quản trị lâu dài, không nên chỉ lưu PID rồi giả định nó luôn đại diện cho cùng một tiến trình. Một số nền tảng cung cấp thêm start time hoặc process handle để xác định đối tượng chắc chắn hơn.

## 5. Luồng (Thread)

**Luồng** là một dòng thực thi bên trong tiến trình. Một tiến trình có thể có một luồng hoặc nhiều luồng cùng chia sẻ tài nguyên tiến trình.

Mỗi luồng thường có trạng thái thực thi riêng:

- Program Counter (PC) hoặc instruction pointer: vị trí lệnh đang thực hiện.
- Bộ thanh ghi CPU của luồng.
- Stack riêng để lưu lời gọi hàm, biến cục bộ và địa chỉ quay về.
- Trạng thái lập lịch và thông tin đồng bộ.
- Thread-local storage nếu ứng dụng hoặc runtime sử dụng.

Các luồng trong cùng tiến trình thường chia sẻ:

- Không gian địa chỉ ảo.
- Mã lệnh và dữ liệu toàn cục.
- Heap.
- Các file descriptor/handle và tài nguyên tiến trình theo quy tắc nền tảng.

Sơ đồ:

    Một tiến trình
    +--------------------------------------+
    | Không gian địa chỉ chung             |
    | Code | Global data | Heap | Libraries|
    |                                      |
    | Thread A       Thread B       Thread C
    | PC/registers   PC/registers   PC/registers
    | Stack A        Stack B        Stack C
    +--------------------------------------+

Các luồng có thể đọc/ghi dữ liệu trên heap chung. Điều này giúp trao đổi dữ liệu nhanh, nhưng cũng tạo nguy cơ race condition nếu nhiều luồng cùng sửa trạng thái mà không đồng bộ.

### 5.1. Vì sao dùng nhiều luồng?

Một chương trình có thể dùng nhiều luồng để:

- Giữ giao diện phản hồi trong khi một luồng làm việc nền.
- Xử lý nhiều kết nối mạng.
- Thực hiện nhiều tác vụ I/O đang chờ.
- Chia một phép tính thành các phần có thể chạy đồng thời.
- Tách luồng nhận yêu cầu, xử lý và ghi log.

Nhiều luồng không tự động làm chương trình nhanh hơn. Nếu công việc phụ thuộc lẫn nhau, tranh chấp một khóa hoặc chủ yếu chờ cùng một tài nguyên, thêm luồng có thể tăng chi phí thay vì tăng hiệu năng.

### 5.2. Context switch của luồng

Khi CPU chuyển từ một luồng sang luồng khác, hệ điều hành phải lưu trạng thái thực thi của luồng cũ và khôi phục trạng thái của luồng mới. Việc này gọi là **context switch**.

Thông tin có thể được lưu/khôi phục gồm thanh ghi, instruction pointer, stack pointer, trạng thái điều khiển và thông tin lập lịch. Một số trạng thái như không gian địa chỉ hoặc bảng trang có thể cần thay đổi tùy luồng mới thuộc cùng hay khác tiến trình.

Chuyển giữa hai luồng cùng tiến trình thường không cần đổi sang một không gian địa chỉ tiến trình khác, nhưng vẫn có chi phí lưu/khôi phục trạng thái và tác động đến cache CPU.

## 6. Tiến trình và luồng khác nhau thế nào?

| Tiêu chí | Tiến trình | Luồng |
|---|---|---|
| Vai trò | Môi trường thực thi và ranh giới quản lý tài nguyên | Dòng thực thi bên trong tiến trình |
| Không gian địa chỉ | Thường có không gian địa chỉ riêng | Chia sẻ không gian địa chỉ với luồng khác cùng tiến trình |
| Stack | Mỗi luồng có stack riêng trong tiến trình | Có stack riêng |
| Heap và dữ liệu toàn cục | Thuộc không gian địa chỉ tiến trình | Chia sẻ với các luồng cùng tiến trình |
| Tài nguyên kernel | Có tập tài nguyên được quản lý | Thường dùng tài nguyên chung của tiến trình và trạng thái riêng của luồng |
| Cách ly lỗi | Lỗi bộ nhớ ở một tiến trình thường được cô lập tốt hơn | Lỗi nghiêm trọng trong một luồng có thể làm hỏng hoặc kết thúc cả tiến trình |
| Trao đổi dữ liệu | Thường cần IPC hoặc vùng nhớ chia sẻ | Có thể dùng trực tiếp dữ liệu chung, cần đồng bộ |
| Chi phí tạo/chuyển đổi | Thường cao hơn do quản lý không gian địa chỉ và tài nguyên riêng | Thường thấp hơn trong cùng tiến trình, nhưng vẫn có chi phí |

Đây là so sánh tổng quát. Chi phí thực tế phụ thuộc hệ điều hành, runtime, cách tạo luồng/tiến trình và lượng tài nguyên phải thiết lập.

### 6.1. Khi nào chọn nhiều tiến trình?

Nhiều tiến trình phù hợp khi cần:

- Cách ly bộ nhớ và lỗi mạnh hơn.
- Chạy các thành phần có vòng đời độc lập.
- Tận dụng nhiều lõi cho công việc CPU-bound trong runtime có giới hạn song song theo luồng.
- Tách thành phần tin cậy và không tin cậy.
- Khởi động hoặc triển khai các dịch vụ độc lập.

Đổi lại, các tiến trình cần cơ chế giao tiếp như pipe, socket, message queue, shared memory hoặc RPC. Việc truyền dữ liệu có thể phức tạp hơn so với chia sẻ biến trong cùng tiến trình.

### 6.2. Khi nào chọn nhiều luồng?

Nhiều luồng phù hợp khi:

- Các tác vụ cần chia sẻ dữ liệu và trạng thái trong cùng tiến trình.
- Cần xử lý nhiều I/O đồng thời.
- Muốn tách công việc nền khỏi luồng giao diện.
- Công việc có thể chia nhỏ và đồng bộ được.

Đổi lại, lập trình viên phải xử lý race condition, deadlock, starvation và các vấn đề về vòng đời luồng.

## 7. Đồng thời và song song

Hai khái niệm này thường bị dùng thay thế nhau nhưng có ý nghĩa khác nhau:

- **Concurrency (đồng thời):** nhiều tác vụ có tiến độ thực thi chồng lấn theo thời gian. CPU có thể luân phiên giữa chúng, dù chỉ có một lõi xử lý.
- **Parallelism (song song):** nhiều tác vụ thực sự thực thi cùng một thời điểm trên các đơn vị xử lý khác nhau.

Ví dụ với một lõi:

    Thời gian  ------>
    CPU:      A A A | B B | A A | C C | B B

Các tác vụ A, B, C cùng tiến triển theo thời gian nhờ scheduler luân phiên. Đây là concurrency, không phải chạy song song tại cùng thời điểm.

Ví dụ với nhiều lõi:

    Thời gian  ------>
    Core 0:   A A A A A A A
    Core 1:   B B B B B B B

Hai tác vụ A và B có thể chạy đồng thời trên hai lõi. Đây là parallelism.

Một chương trình đa luồng có thể có concurrency ngay cả trên CPU một lõi. Để có parallelism thực sự, hệ thống cần có nhiều đơn vị xử lý có thể chạy đồng thời và các luồng phải đủ điều kiện được lập lịch trên đó.

## 8. Lõi xử lý (CPU Core)

**CPU core** là một đơn vị phần cứng thực thi lệnh bên trong bộ xử lý. Một lõi có các thành phần thực thi như pipeline, đơn vị số học logic, đơn vị tải/lưu và các tài nguyên điều khiển cần thiết.

CPU hiện đại thường có nhiều lõi trong một package. Ví dụ, CPU 8 lõi có thể thực thi nhiều luồng phần cứng hơn nếu hỗ trợ Simultaneous Multithreading (SMT).

### 8.1. CPU package, core và logical processor

Các thuật ngữ:

- **CPU package/socket:** bộ xử lý vật lý được lắp vào bo mạch chủ.
- **Core:** lõi xử lý vật lý trong package.
- **Hardware thread / logical processor:** ngữ cảnh luồng phần cứng mà hệ điều hành có thể lập lịch lên; với SMT, một lõi có thể cung cấp nhiều logical processor.
- **Software thread:** luồng do ứng dụng hoặc runtime tạo ra, được hệ điều hành lập lịch.

Ví dụ một CPU có 8 core và SMT 2-way có thể hiển thị 16 logical processors. Điều đó không có nghĩa CPU có 16 lõi vật lý. Hai hardware thread trên cùng lõi chia sẻ một số tài nguyên thực thi nên mức tăng hiệu năng không nhất thiết gấp đôi.

### 8.2. SMT và Hyper-Threading

**Simultaneous Multithreading (SMT)** cho phép một lõi vật lý duy trì nhiều trạng thái luồng phần cứng và khai thác các đơn vị thực thi khi một luồng chưa sử dụng hết tài nguyên lõi.

Intel gọi một triển khai SMT phổ biến là **Hyper-Threading**. Các thuật ngữ này liên quan nhưng Hyper-Threading là tên công nghệ của Intel; không phải mọi CPU SMT đều mang tên đó.

SMT có thể tăng thông lượng tổng thể, đặc biệt khi một hardware thread thường xuyên chờ dữ liệu hoặc chưa tận dụng hết tài nguyên lõi. Tuy nhiên, hai hardware thread trên cùng lõi có thể cạnh tranh cache, băng thông và đơn vị thực thi. Vì vậy, SMT không tương đương hai lõi vật lý độc lập.

## 9. Bộ lập lịch phân phối luồng lên CPU

Hệ điều hành duy trì hàng đợi các luồng có thể chạy. Bộ lập lịch (scheduler) chọn luồng phù hợp và gán nó lên một logical processor khả dụng theo chính sách lập lịch.

Một cách hình dung:

    Ready threads
      T1  T2  T3  T4  T5
           |
           v
       Scheduler
        /     \
       v       v
   Logical CPU 0   Logical CPU 1
       |               |
       v               v
     Core 0          Core 1

Scheduler không nhất thiết gán cố định một luồng vào một lõi. Luồng có thể chạy trên logical processor khác ở lần được lập lịch tiếp theo, trừ khi có ràng buộc affinity hoặc chính sách đặc biệt.

### 9.1. Time slice và preemption

Trong hệ thống chia sẻ CPU, scheduler có thể cho một luồng chạy trong một khoảng thời gian hoặc đến khi có sự kiện lập lịch. Khi hết quantum hoặc có luồng ưu tiên cao hơn cần CPU, luồng hiện tại có thể bị preempt (thu hồi CPU).

Preemption giúp hệ thống phản hồi và chia sẻ tài nguyên. Tuy nhiên, chuyển đổi quá thường xuyên có thể tạo overhead và làm giảm hiệu năng do cache lạnh hoặc chi phí context switch.

### 9.2. CPU-bound và I/O-bound

- **CPU-bound:** tác vụ chủ yếu cần tính toán CPU, ví dụ mã hóa video hoặc mô phỏng số.
- **I/O-bound:** tác vụ dành nhiều thời gian chờ mạng, đĩa hoặc thiết bị, ví dụ máy chủ xử lý nhiều kết nối.

Một luồng I/O-bound có thể bị block khi chờ dữ liệu, nhường CPU cho luồng khác. Một tác vụ CPU-bound thường cần thời gian CPU liên tục hơn.

Số luồng tối ưu phụ thuộc loại workload. Tạo quá nhiều luồng CPU-bound có thể gây oversubscription, trong khi I/O-bound có thể cần nhiều tác vụ đang chờ hơn số logical processor.

### 9.3. Oversubscription

**Oversubscription** xảy ra khi có nhiều luồng runnable hơn số logical processor có thể chạy đồng thời. Scheduler phải luân phiên giữa chúng.

Ví dụ, máy có 8 logical processors nhưng ứng dụng có 100 luồng CPU-bound luôn sẵn sàng chạy. Tại một thời điểm, chỉ tối đa 8 luồng có thể chạy trên 8 logical processors; các luồng còn lại chờ được lập lịch.

Oversubscription không phải lúc nào cũng xấu: nhiều luồng I/O-bound có thể chờ phần lớn thời gian. Nhưng quá nhiều luồng runnable có thể làm tăng context switch, tranh chấp cache và thời gian chờ.

## 10. Máy chủ (Server)

Từ **server** có thể chỉ vai trò cung cấp dịch vụ hoặc chỉ máy tính chạy dịch vụ đó. Trong mô hình client-server:

- **Client** gửi yêu cầu.
- **Server** lắng nghe, nhận yêu cầu, xử lý và trả phản hồi.

Ví dụ:

- Web server nhận HTTP request và trả HTML, JSON hoặc tệp.
- Database server nhận truy vấn và trả kết quả.
- File server cung cấp quyền truy cập tệp qua mạng.
- DNS server trả lời truy vấn tên miền.
- Game server duy trì trạng thái trò chơi và xử lý hành động của người chơi.

Một máy chủ không nhất thiết là một máy vật lý riêng biệt. Nó có thể là:

- Máy chủ vật lý trong trung tâm dữ liệu.
- Máy ảo chạy trên hypervisor.
- Máy chủ ảo hoặc instance do nhà cung cấp cloud cấp.
- Một tiến trình/dịch vụ server chạy trong container trên một host.
- Một dịch vụ được phân tán trên nhiều máy.

### 10.1. Máy chủ vật lý và máy chủ logic

Một máy vật lý có thể chạy nhiều máy ảo. Mỗi máy ảo có hệ điều hành khách và có thể chạy nhiều tiến trình, luồng và dịch vụ.

Một container thường chia sẻ kernel của host nhưng có namespace và giới hạn tài nguyên để tạo môi trường triển khai riêng. Container không phải một lõi CPU và cũng không tự động là một máy ảo.

Do đó, cần phân biệt:

- Máy chủ vật lý: phần cứng thực tế.
- Máy chủ ảo: môi trường máy tính được ảo hóa.
- Container: môi trường triển khai cô lập ở mức hệ điều hành.
- Server process/service: chương trình đang cung cấp chức năng máy chủ.

### 10.2. Một máy chủ có thể chạy nhiều dịch vụ

Ví dụ một host có thể chạy:

| Dịch vụ | Tiến trình/luồng có thể có |
|---|---|
| Web server | Một hoặc nhiều worker process, mỗi process có nhiều thread |
| Database | Tiến trình chính và các worker/background thread |
| Cache service | Một hoặc nhiều process phục vụ yêu cầu |
| Monitoring agent | Tiến trình thu thập số liệu |
| Logging agent | Tiến trình nhận và chuyển log |

Đây là ví dụ kiến trúc khái quát; số lượng tiến trình và luồng phụ thuộc phần mềm, cấu hình và tải. Các dịch vụ cùng chia sẻ CPU, RAM, lưu trữ và mạng của máy chủ, trừ khi được cô lập hoặc giới hạn bằng cơ chế hệ thống.

### 10.3. Server là vai trò, không phải một loại CPU

Một máy tính thông thường có thể đóng vai trò server nếu chạy phần mềm cung cấp dịch vụ và được cấu hình để client truy cập. Máy chủ chuyên dụng thường có phần cứng, nguồn điện, lưu trữ và mạng phù hợp với tải và yêu cầu sẵn sàng, nhưng bản chất server đến từ vai trò trong hệ thống.

## 11. Ví dụ tích hợp: một web server xử lý yêu cầu

Giả sử máy chủ có CPU 8 lõi vật lý và 16 logical processors. Một ứng dụng web được triển khai dưới dạng hai worker process, mỗi process có một luồng nhận kết nối và nhiều luồng xử lý.

    Máy chủ vật lý
    +--------------------------------------------------+
    | CPU: 8 cores / 16 logical processors             |
    |                                                  |
    | Hệ điều hành                                     |
    |   +----------------------+                       |
    |   | Web worker process A |                       |
    |   | accept / worker threads                      |
    |   +----------------------+                       |
    |   +----------------------+                       |
    |   | Web worker process B |                       |
    |   | accept / worker threads                      |
    |   +----------------------+                       |
    |                                                  |
    | Database process, logging, monitoring ...        |
    +--------------------------------------------------+
                    ^
                    |
             HTTP requests
                    |
             Clients / browsers

Khi client gửi yêu cầu:

1. Card mạng nhận gói tin và hệ điều hành xử lý dữ liệu mạng.
2. Socket của server trở nên có dữ liệu; tiến trình server được đánh thức hoặc nhận sự kiện.
3. Một luồng trong worker nhận yêu cầu.
4. Luồng có thể phân tích request, truy vấn database hoặc giao việc cho worker khác.
5. Các luồng trong cùng process chia sẻ heap và trạng thái ứng dụng, nên cần đồng bộ khi cùng cập nhật dữ liệu.
6. Scheduler phân phối các luồng runnable lên logical processors.
7. Server gửi phản hồi qua socket.

Hai worker process có không gian địa chỉ riêng. Nếu cần chia sẻ trạng thái giữa chúng, ứng dụng có thể dùng database, cache service, IPC hoặc shared memory được thiết lập rõ ràng.

## 12. Ví dụ mã: một tiến trình tạo nhiều luồng

Ví dụ Python sau tạo một tiến trình có hai luồng thực hiện công việc:

~~~python
import threading

def worker(name):
    print("Xin chào từ", name)

thread_a = threading.Thread(target=worker, args=("thread-A",))
thread_b = threading.Thread(target=worker, args=("thread-B",))

thread_a.start()
thread_b.start()

thread_a.join()
thread_b.join()

print("Luồng chính kết thúc")
~~~

Khi chạy chương trình:

- Hệ điều hành tạo một tiến trình cho lần chạy Python này.
- Tiến trình có luồng chính và hai luồng worker.
- Các luồng chia sẻ không gian địa chỉ của tiến trình.
- start() yêu cầu runtime khởi chạy luồng; join() đợi luồng hoàn tất.
- Thứ tự các dòng in của hai worker có thể thay đổi vì scheduler quyết định thời điểm chạy.

Ví dụ minh họa vòng đời luồng. Nó không bảo đảm hai worker chạy song song trên hai lõi.

### 12.1. Ví dụ nhiều tiến trình

Module multiprocessing tạo các tiến trình riêng:

~~~python
from multiprocessing import Process

def worker(name):
    print("Xin chào từ", name)

if __name__ == "__main__":
    process_a = Process(target=worker, args=("process-A",))
    process_b = Process(target=worker, args=("process-B",))

    process_a.start()
    process_b.start()

    process_a.join()
    process_b.join()

    print("Tiến trình cha kết thúc")
~~~

Trên một số nền tảng và phương thức khởi tạo, điều kiện if __name__ == "__main__": cần thiết để tránh tiến trình con lặp lại phần tạo tiến trình khi module được import. Hai tiến trình có trạng thái và không gian địa chỉ riêng; dữ liệu Python thông thường không tự chia sẻ giữa chúng.

Các ví dụ dùng Python để minh họa khái niệm. Hiệu năng thực tế phụ thuộc runtime và nền tảng. Với các bản CPython truyền thống có GIL, nhiều luồng Python chạy mã bytecode CPU-bound thường không thực thi song song trên nhiều lõi; multiprocessing có thể dùng nhiều tiến trình để tận dụng nhiều lõi. Một số bản dựng Python mới có chế độ free-threaded, nên cần kiểm tra runtime cụ thể thay vì áp dụng kết luận này cho mọi môi trường Python.

## 13. Quan sát tiến trình, luồng và CPU trên hệ điều hành

Có thể dùng công cụ hệ thống để kiểm tra chương trình đang chạy và cách nó sử dụng CPU.

### 13.1. Linux

Một số lệnh thường dùng:

~~~sh
# Liệt kê tiến trình
ps -ef

# Xem luồng thuộc một tiến trình
ps -T -p <PID>

# Xem tiến trình và mức sử dụng CPU/RAM theo thời gian
top

# Xem thông tin CPU, lõi và logical processor
lscpu

# Đếm số CPU logic mà tiến trình hiện tại có thể nhìn thấy
nproc
~~~

ps -T hiển thị các task/thread theo cách trình bày của procps trên Linux. Trong Linux, kernel biểu diễn luồng như các task có định danh riêng; ps có thể nhóm chúng theo tiến trình hoặc hiển thị từng LWP/TID.

### 13.2. Windows

Có thể dùng Task Manager:

- Tab Processes hiển thị ứng dụng và tiến trình.
- Tab Details hiển thị PID.
- Tab Performance hiển thị CPU, số core và logical processors.
- Resource Monitor hoặc công cụ chuyên sâu có thể hiển thị thread và mức sử dụng chi tiết hơn.

PowerShell:

~~~powershell
# Liệt kê tiến trình
Get-Process

# Xem số luồng của một tiến trình
Get-Process -Id <PID> | Select-Object Id, ProcessName, Threads

# Xem thông tin CPU logic
Get-CimInstance Win32_Processor |
  Select-Object Name, NumberOfCores, NumberOfLogicalProcessors
~~~

Các trường hiển thị có thể khác nhau theo phiên bản Windows và cấu hình CPU.

### 13.3. Cách đọc số liệu

Nếu một máy có 8 logical processors và một tiến trình hiển thị 200% CPU trên công cụ tính theo một lõi = 100%, điều đó có thể có nghĩa tiến trình đang dùng tương đương hai logical processors trong khoảng đo. Cách hiển thị phần trăm CPU khác nhau giữa công cụ và hệ điều hành; cần đọc quy ước của công cụ trước khi so sánh.

Một tiến trình có nhiều thread không có nghĩa tất cả đều đang chạy. Nhiều thread có thể ở trạng thái chờ, ngủ, blocked hoặc runnable chờ CPU.

## 14. Chọn tiến trình hay luồng cho một công việc

| Nhu cầu | Hướng thiết kế thường cân nhắc | Lý do |
|---|---|---|
| Tách lỗi và bộ nhớ giữa các thành phần | Nhiều process | Có không gian địa chỉ và vòng đời độc lập |
| Chia sẻ dữ liệu nhanh trong một ứng dụng | Nhiều thread | Có thể truy cập dữ liệu chung, nhưng cần đồng bộ |
| Xử lý nhiều kết nối I/O | Event loop, thread pool hoặc nhiều worker process | Phụ thuộc runtime, số kết nối và yêu cầu độ trễ |
| Tính toán CPU-bound trên nhiều lõi | Nhiều thread hoặc process tùy ngôn ngữ/runtime | Phải bảo đảm runtime cho phép thực thi song song |
| Chạy dịch vụ độc lập và triển khai riêng | Nhiều service/process/container | Có thể quản lý, mở rộng và khởi động riêng |

Không có quy tắc rằng mọi ứng dụng phải dùng nhiều thread hoặc nhiều process. Thiết kế tốt cần cân bằng khả năng cách ly, chi phí giao tiếp, mức song song, độ phức tạp đồng bộ và khả năng vận hành.

## 15. Những nhầm lẫn thường gặp

- **Chương trình không phải tiến trình.** Một chương trình có thể được chạy nhiều lần để tạo nhiều tiến trình.
- **Tiến trình không phải luồng.** Tiến trình là môi trường thực thi; luồng là dòng thực thi bên trong tiến trình.
- **Một tiến trình không nhất thiết chỉ có một luồng.** Nó có thể tạo nhiều luồng worker và luồng nền.
- **Các luồng cùng tiến trình chia sẻ heap và dữ liệu toàn cục.** Mỗi luồng vẫn có stack và trạng thái thanh ghi riêng.
- **Nhiều luồng không đồng nghĩa nhiều lõi.** Một lõi có thể luân phiên thực thi nhiều luồng; nhiều lõi mới cho phép chạy song song ở mức phần cứng.
- **Logical processor không đồng nghĩa core vật lý.** SMT có thể tạo nhiều logical processors trên cùng một core.
- **SMT không gấp đôi hiệu năng trong mọi workload.** Các hardware thread chia sẻ một số tài nguyên lõi.
- **Nhiều tiến trình không tự chia sẻ biến thông thường.** Cần IPC hoặc shared memory được thiết lập rõ ràng.
- **Máy chủ không nhất thiết là một máy vật lý chuyên dụng.** Server có thể là máy ảo, instance cloud hoặc môi trường container.
- **Một máy chủ có thể chạy nhiều server process và nhiều loại dịch vụ.** Vai trò server không chỉ định số lượng tiến trình hoặc luồng.
- **Nhiều thread đang tồn tại không có nghĩa tất cả đang chạy.** Scheduler chỉ chạy số luồng giới hạn bởi logical processors khả dụng.

## 16. Tự kiểm tra

1. Chương trình khác tiến trình ở điểm nào?
2. Vì sao cùng một tệp chương trình có thể tạo nhiều tiến trình với trạng thái độc lập?
3. Tiến trình thường sở hữu những loại tài nguyên nào?
4. Vì sao hai tiến trình có thể dùng cùng địa chỉ ảo nhưng không truy cập cùng dữ liệu vật lý?
5. Một luồng có những trạng thái thực thi riêng nào và chia sẻ những gì với luồng khác?
6. Vì sao lỗi ghi bộ nhớ trong một luồng có thể ảnh hưởng toàn bộ tiến trình?
7. Phân biệt concurrency và parallelism bằng ví dụ một lõi và nhiều lõi.
8. Core vật lý, hardware thread và logical processor khác nhau như thế nào?
9. SMT/Hyper-Threading có thể cải thiện thông lượng bằng cách nào và có giới hạn gì?
10. Scheduler chọn luồng runnable lên CPU ra sao? Context switch là gì?
11. Máy chủ khác tiến trình server ở điểm nào? Một máy chủ có thể chạy bao nhiêu dịch vụ?
12. Khi nào nên dùng nhiều tiến trình, khi nào nên dùng nhiều luồng?

Khi trả lời được các câu hỏi này, người học có thể theo dõi đường đi từ một chương trình được khởi chạy đến tiến trình và các luồng của nó, giải thích cách hệ điều hành phân phối luồng lên CPU, phân biệt lõi vật lý với bộ xử lý logic và hiểu máy chủ như môi trường cung cấp dịch vụ.

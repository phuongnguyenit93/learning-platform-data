# Chương trình, tiến trình, luồng và vòng đời thực thi

Khi mở trình duyệt, bạn nhìn thấy một ứng dụng. Nhưng hệ điều hành có thể đang quản lý nhiều **tiến trình** của trình duyệt; trong từng tiến trình có thể có nhiều **luồng** đang thực thi, chờ mạng, xử lý giao diện hoặc làm việc khác. Một tab đứng im không đồng nghĩa toàn bộ CPU dừng; một luồng chờ đọc tệp không nhất thiết làm mọi luồng khác ngừng; và đóng cửa sổ chưa chắc một dịch vụ nền đã kết thúc.

Để hiểu những tình huống ấy, cần phân biệt ba lớp:

- **Chương trình (program):** tập chỉ dẫn, dữ liệu và tài nguyên cần thiết để mô tả công việc; thường được lưu thành tệp thực thi, script hoặc gói phần mềm.
- **Tiến trình (process):** một **thực thể thực thi** được hệ điều hành quản lý, với ngữ cảnh, không gian địa chỉ và tài nguyên riêng theo mô hình của OS.
- **Luồng (thread):** một **luồng điều khiển thực thi** trong tiến trình, có trạng thái CPU/stack riêng nhưng thường chia sẻ nhiều tài nguyên của tiến trình.

Sự phân biệt này không chỉ phục vụ môn kiến trúc hệ điều hành. Nó giải thích vì sao một máy chạy nhiều chương trình, vì sao chương trình có thể bị tạm dừng rồi tiếp tục, tại sao có lỗi **race condition**, tại sao phải đóng tài nguyên khi dừng dịch vụ và tại sao một lời gọi API **đã timeout** không chắc chưa được xử lý ở tiến trình phía server.

Trong chương **Hệ điều hành** của mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**, bài học kết nối khái niệm máy tính thực thi chương trình với **tư duy thuật toán, cấu trúc dữ liệu, độ phức tạp, bộ nhớ, cơ sở dữ liệu và mạng**. Python 3 được dùng cho những ví dụ dễ kiểm tra; các khái niệm OS được diễn giải ở mức **trừu tượng chung**, và khi nhắc đến POSIX/Linux, Windows hay CPython sẽ nêu rõ giới hạn áp dụng.

Sau bài học, bạn có thể:

1. So sánh chính xác **file chương trình, instance của tiến trình, luồng và tác vụ bất đồng bộ**.
2. Giải thích **tạo → sẵn sàng → chạy → chờ → kết thúc** và các bước chuyển trạng thái.
3. Phân biệt **lập lịch, chuyển ngữ cảnh, song song và đồng thời**.
4. Nhận diện các tài nguyên **riêng theo tiến trình**, **chia sẻ giữa luồng** và **tồn tại ngoài tiến trình**.
5. Phân tích các cơ chế tạo, chờ, hủy và thu hồi tiến trình/luồng; sử dụng ví dụ Python an toàn.
6. Phát hiện **data race, deadlock, starvation**, chọn khóa, hàng đợi, giao tiếp liên tiến trình và quy tắc shutdown thích hợp.
7. Liên hệ vòng đời thực thi với **server, worker, mạng, CSDL, deadline, logging và kiểm thử**.

## 1. Chương trình không đồng nghĩa tiến trình

Một tệp chương trình có thể nằm trên đĩa mà **không có tiến trình nào đang chạy nó**. Ngược lại, cùng một chương trình có thể được khởi động **nhiều lần**, tạo nhiều instance thực thi.

~~~text
Trên hệ thống tệp:

    application.exe / app.py / binary
                  |
         +--------+--------+
         |                 |
         v                 v
    Process P1         Process P2
    PID riêng         PID riêng
    bộ nhớ riêng      bộ nhớ riêng
    tài nguyên P1     tài nguyên P2
         |                 |
    các thread P1     các thread P2
~~~

### 1.1. Chương trình là mô tả, tiến trình là sự thực thi

Ví dụ một script:

~~~python
# greet.py
name = "Computer Science"
print("Xin chào", name)
~~~

Nội dung `greet.py` là **mã nguồn** của chương trình. Khi một trình thông dịch Python được khởi chạy để thực thi script, OS quản lý **tiến trình Python**, tiến trình có trạng thái runtime và thực hiện hành vi mà script mô tả.

Nếu mở hai terminal và chạy script hai lần, thường có **hai tiến trình Python khác nhau**. Chúng có thể dùng chung byte của cùng một tệp chương trình trên đĩa, nhưng không mặc nhiên chia sẻ các biến trong RAM.

### 1.2. Một tiến trình không nhất thiết có một tệp thực thi riêng biệt

Một tiến trình có thể chạy trình thông dịch, máy ảo ngôn ngữ hoặc runtime; ứng dụng ở dạng script/bytecode được thực thi bởi runtime ấy. Trong một hệ thống, code của nhiều thư viện còn có thể được ánh xạ vào tiến trình.

Do đó, định nghĩa **“một process = một file exe”** quá hẹp. Tiến trình là **đơn vị do OS quản lý trong quá trình thực thi**, không chỉ là tên tệp.

### 1.3. Một chương trình có thể tạo nhiều tiến trình

Trình duyệt hiện đại có thể tách các thành phần theo nhiều tiến trình để tăng cách ly lỗi và khả năng bảo vệ. Một server có thể khởi động nhiều worker process để xử lý yêu cầu. Một chương trình biên dịch có thể tạo tiến trình khác để thực hiện một công cụ con.

Không có bảo đảm **mỗi ứng dụng giao diện = đúng một process** hoặc **mỗi process = đúng một cửa sổ**.

### 1.4. Đơn vị sở hữu và đơn vị thực thi

Một mô hình hữu ích:

> **Process** thường là ranh giới quản lý tài nguyên và cách ly địa chỉ; **thread** thường là đơn vị có dòng điều khiển mà scheduler cho chạy.

Hệ điều hành thực tế có thể có task, kernel thread, process group, job object, lightweight process và nhiều cách tổ chức khác. Mô hình trên là điểm xuất phát, không áp đặt một cấu trúc kernel duy nhất lên mọi OS.

## 2. Một tiến trình cần giữ những thông tin nào?

Để chạy, dừng tạm thời rồi tiếp tục, hệ điều hành cần quản lý **ngữ cảnh (context)** của thực thể thực thi và các tài nguyên gắn với nó.

| Nhóm thông tin | Ví dụ | Vai trò |
| --- | --- | --- |
| Định danh | PID, thông tin quan hệ cha–con | Nhận diện và quản lý vòng đời |
| Địa chỉ/bộ nhớ | Các vùng ánh xạ, code, data, stack, heap | Cho phép chạy mã và truy cập dữ liệu |
| Ngữ cảnh CPU | Program counter, thanh ghi, trạng thái kiến trúc | Tiếp tục thực thi đúng chỗ |
| Thông tin lập lịch | Trạng thái, ưu tiên, thống kê CPU | Chọn thực thể được chạy |
| Tài nguyên I/O | File descriptor hoặc handle, socket, pipe | Truy cập tệp/thiết bị/giao tiếp |
| Quyền và bảo vệ | Danh tính bảo mật, quyền, giới hạn | Kiểm soát truy cập tài nguyên |
| Tín hiệu/sự kiện | Sự kiện chờ, tín hiệu, mã thoát | Đồng bộ và xử lý kết thúc |
| Thông tin runtime | Đối số, môi trường, dữ liệu khởi tạo | Cung cấp ngữ cảnh cho chương trình |

Đây là **danh sách chức năng**, không phải khẳng định mọi OS có một cấu trúc với đúng các trường ấy.

### 2.1. Process Control Block (PCB)

Giáo trình thường dùng thuật ngữ **PCB** để chỉ cấu trúc mà OS sử dụng lưu thông tin quản lý một tiến trình. PCB trong sơ đồ học tập có thể có:

~~~text
+----------------------------------------+
| Process Control Block (minh họa)       |
|----------------------------------------|
| PID / quan hệ tiến trình               |
| Trạng thái lập lịch                    |
| Thông tin không gian địa chỉ           |
| Các tài nguyên đã mở                   |
| Thông tin kế toán và quyền             |
| Tham chiếu đến thread/CPU context      |
| Trạng thái thoát / chờ                 |
+----------------------------------------+
~~~

Hệ thống thực có thể tách thông tin thành **nhiều cấu trúc và đối tượng kernel**. Không nên hiểu PCB là **một bản sao chứa mọi byte bộ nhớ của tiến trình**, hay rằng thread luôn được chứa nguyên vẹn trong PCB.

### 2.2. PID chỉ là một định danh trong phạm vi xác định

PID thường là số dùng để tham chiếu tiến trình trong một **không gian định danh**. Trên hệ điều hành và môi trường container khác nhau, cách cấp, thời gian sống và phạm vi hiển thị PID có thể khác.

Một PID có thể **được tái sử dụng** sau khi tiến trình cũ đã kết thúc. Vì vậy, không dùng chỉ một PID lưu lâu trong CSDL như danh tính bền vững của một phiên xử lý; nếu cần nhận diện an toàn qua thời gian, phải dùng cơ chế handle/ID phiên và kiểm tra vòng đời thích hợp.

### 2.3. Process không nhất thiết là “đang chiếm CPU”

Một tiến trình có thể:

- Đang chạy.
- Sẵn sàng chạy nhưng chưa được chọn.
- Chờ I/O hoặc một sự kiện.
- Đã kết thúc nhưng OS vẫn giữ thông tin trạng thái thoát để cha thu hồi theo cơ chế của hệ điều hành.

**Tồn tại trong bảng quản lý của OS không đồng nghĩa đang thực thi lệnh CPU tại thời điểm đó.**

## 3. Luồng là gì và khác gì với tiến trình?

Một **thread** là một dòng thực thi chỉ dẫn với **điểm thực thi hiện tại** và **ngữ cảnh riêng**. Nhiều thread trong cùng process thường chia sẻ:

- Không gian địa chỉ của tiến trình.
- Các vùng code và dữ liệu có thể truy cập.
- Nhiều tài nguyên đã mở theo mô hình OS.
- Một số quyền và cấu hình gắn với process.

Nhưng mỗi thread cần trạng thái riêng để biết **đang chạy ở lệnh nào**.

### 3.1. Sơ đồ tiến trình có hai luồng

~~~text
Process P:

 +--------------------------------------------------+
 | Không gian địa chỉ được chia sẻ                  |
 |  Code  Data  Heap  Object  Mappings ...         |
 |                                                  |
 | Thread T1                     Thread T2           |
 | +--------------------+       +------------------+ |
 | | PC / registers     |       | PC / registers   | |
 | | Stack T1           |       | Stack T2         | |
 | | Trạng thái chờ     |       | Trạng thái chờ   | |
 | +--------------------+       +------------------+ |
 +--------------------------------------------------+
~~~

Thông thường **stack của T1 và stack của T2 là các vùng riêng**, nhưng các vùng đó vẫn nằm trong không gian địa chỉ của process; mã không an toàn có thể truy cập vùng stack của thread khác nếu biết địa chỉ và được phép, chứ không có ranh giới bảo vệ tương đương hai process riêng.

### 3.2. Một thread có stack riêng để làm gì?

Hai thread có thể cùng gọi `calculate_score()` nhưng ở những thời điểm, lời gọi lồng nhau và dữ liệu cục bộ khác nhau.

~~~text
Thread T1                       Thread T2
-----------                     -----------
handle_request(A)               handle_request(B)
  -> parse(A)                      -> parse(B)
  -> grade(A)                      -> grade(B)

PC/stack T1                     PC/stack T2
~~~

Nếu chỉ có **một stack chung không được tổ chức phù hợp**, hai chuỗi lời gọi sẽ ghi đè lên ngữ cảnh quay về của nhau. Mỗi thread cần khả năng bảo toàn **ngăn xếp thực thi** độc lập.

### 3.3. Chia sẻ mã không đồng nghĩa chia sẻ mọi biến

Nhiều thread dùng chung **mã của hàm** nhưng có các **biến cục bộ ở những lần gọi khác nhau** theo ngữ nghĩa runtime. Tuy nhiên, các biến cục bộ có thể giữ **tham chiếu đến cùng một object trên heap**, dẫn tới trạng thái chia sẻ.

Ví dụ một thread giữ `course` trong biến local, thread khác cũng giữ `course` trỏ đến cùng dictionary. Hai tên local riêng không khiến dictionary trở thành hai bản sao.

### 3.4. Phân biệt biến local và thread-local storage

- **Biến local trong lời gọi hàm:** thuộc ngữ cảnh lời gọi cụ thể.
- **Thread-local storage (TLS):** cơ chế cho một tên/khóa có **giá trị riêng với mỗi thread**, có thể truy cập xuyên nhiều lời gọi trong thread đó.
- **Global mutable state:** có thể chia sẻ giữa nhiều thread cùng process.

TLS không tự giải quyết mọi vấn đề: object mà TLS tham chiếu vẫn có thể được chuyển cho thread khác, và truy cập CSDL/đối tượng ngoài process vẫn cần quy tắc đồng bộ riêng.

### 3.5. Bảng so sánh khởi đầu

| Câu hỏi | Process khác nhau | Thread trong cùng process |
| --- | --- | --- |
| Không gian địa chỉ mặc định | Thường cách ly | Thường chia sẻ |
| Program counter | Mỗi thread thực thi có PC riêng | Mỗi thread có PC riêng |
| Stack thực thi | Tách theo các thread của mỗi process | Mỗi thread có stack riêng |
| Truy cập object heap chung bằng pointer thường | Không trực tiếp qua địa chỉ riêng | Có thể qua tham chiếu chung |
| Giao tiếp | IPC, mạng, vùng nhớ chia sẻ được cấu hình | Bộ nhớ chia sẻ, queue, lock... |
| Hậu quả lỗi truy cập bộ nhớ nghiêm trọng | Thường bị giới hạn bởi ranh giới process | Có thể ảnh hưởng toàn process |
| Chi phí tạo và chuyển | Tùy OS, thường có thêm tài nguyên/cách ly | Tùy OS, thường nhẹ hơn nhiều process |

Không có quy luật tuyệt đối “thread luôn nhanh hơn process” hay “process luôn an toàn”: tùy **khối lượng công việc, cơ chế chia sẻ, tính cách ly và chi phí đồng bộ**.

## 4. Một chương trình được khởi chạy như thế nào?

Chu trình khởi động **có nhiều tầng**:

~~~text
Người dùng / service manager / tiến trình cha
                     |
                     v
Yêu cầu OS tạo tiến trình hoặc khởi chạy chương trình
                     |
                     v
Chuẩn bị thông tin process / không gian địa chỉ
                     |
                     v
Nạp hoặc ánh xạ executable + thư viện cần thiết
                     |
                     v
Thiết lập stack, tham số, môi trường, entry point
                     |
                     v
Luồng ban đầu ở trạng thái sẵn sàng
                     |
                     v
Scheduler cấp CPU khi thích hợp
                     |
                     v
Runtime khởi tạo và chạy code ứng dụng
~~~

Sơ đồ là một **quy trình khái niệm**. Thứ tự và cách OS tạo process, nạp thư viện động, tổ chức runtime khác nhau giữa POSIX, Windows, firmware và môi trường container.

### 4.1. Mã trên đĩa, trạng thái khi chạy

Tệp chứa chỉ dẫn thực thi không phải toàn bộ trạng thái khi chương trình chạy. Khi khởi động, tiến trình còn cần:

- Ngữ cảnh các thanh ghi và vị trí bắt đầu.
- Stack và dữ liệu khởi tạo.
- Vùng heap/cấp phát động khi cần.
- Các handle/descriptor được kế thừa hoặc mở mới.
- Biến môi trường và đối số.
- Quyền truy cập và thông tin phiên.

Một lần chạy mới có thể tạo trạng thái khác dù **tệp chương trình không đổi**.

### 4.2. Hệ điều hành không phải lúc nào nạp toàn bộ executable vào RAM ngay

Hệ thống có bộ nhớ ảo thường có thể **ánh xạ file vào không gian địa chỉ** và nạp trang theo nhu cầu. Mã và dữ liệu được truy cập khi CPU hoặc runtime cần; việc trang nào hiện đang nằm trong RAM vật lý là vấn đề quản lý bộ nhớ.

Không nên coi “process đã khởi động” là “mọi byte của executable chắc chắn đã được chép vào RAM”.

### 4.3. Entry point và hàm main

Ở nhiều ngôn ngữ biên dịch, `main` là hàm chính của ứng dụng nhưng **entry point cấp binary** có thể là mã khởi tạo runtime trước khi gọi `main`. Với Python, code script thường do **trình thông dịch** thực thi, chứ OS không trực tiếp nhảy tới dòng `print` trong tệp `.py` như một chỉ dẫn CPU.

### 4.4. Khởi tạo cũng có thể thất bại

Tạo process có thể thất bại do:

- Không tìm được executable hoặc phụ thuộc bắt buộc.
- Không có quyền chạy/truy cập.
- Hết tài nguyên hoặc vượt giới hạn số process/thread.
- Cấu hình môi trường sai.
- Không thể nạp thư viện hoặc runtime.

Thực hiện một lời gọi `start()` không tự đảm bảo chương trình con đã **khởi động thành công và sẵn sàng nhận yêu cầu**. Cần phân biệt **đã tạo**, **đã bắt đầu thực thi**, **đã khởi tạo ứng dụng** và **đã sẵn sàng phục vụ**.

## 5. Vòng đời tiến trình: mô hình năm trạng thái

Mô hình cổ điển dùng năm trạng thái:

- **New:** đang được tạo/khởi tạo.
- **Ready:** sẵn sàng chạy nhưng chưa có CPU.
- **Running:** đang được CPU thực thi.
- **Waiting/Blocked:** phải chờ I/O hoặc sự kiện trước khi chạy tiếp.
- **Terminated/Exit:** đã kết thúc theo ngữ nghĩa thực thi.

~~~text
                +-------+
                |  NEW  |
                +---+---+
                    |
                    | admitted
                    v
              +-----------+
         +--->|   READY   |<------------------+
         |    +-----+-----+                   |
         |          | dispatch                | I/O hoặc sự kiện
         |          v                         | hoàn tất
         |    +-----------+             +-----+------+
         +----|  RUNNING  |------------>|  WAITING   |
     preempt  +-----+-----+  wait/I/O   +------------+
                    |
                    | exit / termination
                    v
              +------------+
              | TERMINATED |
              +------------+
~~~

### 5.1. New → Ready

Sau khi OS và runtime tạo các phần cần thiết, thực thể thực thi có thể được đưa vào **hàng đợi sẵn sàng**. Nó chưa nhất thiết đã chạy, chỉ **đủ điều kiện được chọn**.

### 5.2. Ready → Running

**Scheduler** chọn một thực thể có thể chạy, rồi **dispatcher** thực hiện những thao tác cần thiết để đưa nó lên CPU. Trên máy nhiều lõi, nhiều thread có thể thực sự chạy cùng lúc.

### 5.3. Running → Ready

Khi bị **preempted** (thu hồi CPU), ví dụ do hết time slice hoặc hệ thống chọn thực thể ưu tiên hơn, luồng trở về trạng thái sẵn sàng. Nó **không phải bị xóa** hay được khởi động lại từ đầu.

### 5.4. Running → Waiting

Nếu thread cần một dữ liệu chưa sẵn sàng — ví dụ đợi đọc tệp, nhận gói tin, chờ khóa hoặc điều kiện — nó có thể chuyển sang **blocked/waiting**. Trong nhiều mô hình, một thread đang blocked **không chiếm CPU để chạy các chỉ dẫn của chính nó** cho tới khi có sự kiện đánh thức.

Không phải mọi API “chờ” đều khiến OS blocked thread: **busy wait/polling** có thể liên tục thực thi mã kiểm tra, còn cơ chế async có thể nhường một nhiệm vụ mà không chặn thread OS.

### 5.5. Waiting → Ready

Khi I/O hoặc điều kiện chờ được đáp ứng, thực thể thường quay lại **Ready**, không nhảy thẳng thành Running trong mọi trường hợp. Scheduler vẫn phải cấp CPU.

### 5.6. Running → Terminated

Kết thúc có thể do:

- Trả về từ điểm vào chính theo hợp đồng runtime.
- Gọi cơ chế thoát.
- Ngoại lệ/sự cố không được xử lý.
- Tín hiệu hoặc yêu cầu hủy/terminate.
- Hành động quản lý của hệ thống.

**Terminated** ở mức thực thi không đồng nghĩa mọi metadata của process đã bị xóa ngay lập tức; trên POSIX, trạng thái thoát có thể còn tồn tại để process cha thu hồi.

### 5.7. Các sơ đồ khác có thêm trạng thái

Hệ điều hành thực có thể phân biệt **sleeping interruptible/uninterruptible, stopped, suspended, zombie, idle** và những trạng thái cụ thể khác. Vì vậy năm trạng thái là **mô hình nhập môn**, không phải danh sách API hoặc mã trạng thái chính xác của Windows/Linux.

## 6. Lập vết vòng đời qua một yêu cầu đọc mạng

Giả sử một server xử lý yêu cầu cần lấy dữ liệu từ một dịch vụ khác.

~~~text
Thời điểm    Hành động của worker thread       Trạng thái khái niệm
---------    --------------------------------   ----------------------
t0           Được đưa vào hàng chờ CPU         READY
t1           CPU bắt đầu chạy handler          RUNNING
t2           Gửi yêu cầu mạng                   RUNNING / vào kernel
t3           Chờ phản hồi bằng API blocking    WAITING
t4           Phản hồi tới, điều kiện sẵn sàng  READY
t5           Được cấp CPU để parse JSON         RUNNING
t6           Ghi kết quả, trả về                RUNNING / tiến tới kết thúc task
~~~

### 6.1. Chờ mạng không tự động là sử dụng 100% CPU

Với một lời gọi blocking phù hợp, thread có thể được OS cho ngủ, nhường CPU cho công việc khác. **Thời gian trôi qua (wall-clock time)** vẫn tăng, nhưng **thời gian CPU thực chạy chỉ dẫn của thread** có thể nhỏ.

### 6.2. Thực thể nào chờ?

Nếu một worker process có nhiều thread, **một thread blocked** không nhất thiết chặn toàn bộ process. Nếu worker chỉ có **một thread xử lý**, cả năng lực xử lý handler của worker đó có thể đang bị kẹt chờ.

Nếu dùng async runtime, một coroutine chờ socket có thể **nhường quyền cho event loop** để xử lý nhiệm vụ khác, không cần một OS thread riêng cho mỗi request.

### 6.3. Chờ xong chưa chắc chạy ngay

Một packet tới làm socket trở nên sẵn sàng có thể chỉ khiến thread trở lại **Ready**. Nếu CPU đang bận và scheduler chưa chọn nó, có thêm **độ trễ lập lịch**.

### 6.4. Kết thúc request không đồng nghĩa process kết thúc

Trong một server chạy lâu, **handler của request** kết thúc nhưng **worker process** thường tiếp tục tồn tại để nhận request khác. Cần phân biệt vòng đời **task/request**, vòng đời **thread** và vòng đời **process**.

## 7. Lập lịch CPU: ai được chạy, chạy bao lâu?

Với nhiều tác vụ sẵn sàng nhưng số lõi hữu hạn, OS cần chọn thực thể thực thi. **CPU scheduling** ảnh hưởng:

- **Throughput:** số công việc hoàn thành trên đơn vị thời gian.
- **Turnaround time:** thời gian từ lúc công việc được nộp tới khi hoàn thành.
- **Waiting time:** thời gian ở trạng thái sẵn sàng nhưng chưa được cấp CPU, theo cách định nghĩa bài toán.
- **Response time:** thời gian tới phản hồi đầu tiên hoặc bắt đầu xử lý, theo mô hình đo.
- **Fairness:** mức độ các công việc được cấp cơ hội.
- **Deadline/latency:** đáp ứng các giới hạn thời gian cụ thể.

### 7.1. FCFS — First Come, First Served

Giả sử ba công việc CPU-bound đều đến lúc 0:

| Công việc | CPU burst giả định |
| --- | ---: |
| A | 8 |
| B | 3 |
| C | 1 |

Nếu chạy FCFS theo thứ tự A, B, C:

~~~text
Thời gian   0           8     11    12
            |---- A ----|-- B --|- C -|
~~~

Waiting time:

- A: 0.
- B: 8.
- C: 11.

Trung bình:

\[
\overline{W}_{FCFS}=\frac{0+8+11}{3}=\frac{19}{3}.
\]

Một việc dài ở đầu có thể làm những việc ngắn sau **đợi lâu**; đây là một biểu hiện của **convoy effect**.

### 7.2. SJF — Shortest Job First

Nếu **biết trước chính xác** burst và chọn C, B, A:

~~~text
Thời gian   0   1     4           12
            |-C-|-- B --|---- A ----|
~~~

Waiting time tương ứng là 0, 1, 4; trung bình:

\[
\overline{W}_{SJF}=\frac{0+1+4}{3}=\frac{5}{3}.
\]

Với giả thiết tất cả công việc có mặt ngay từ đầu và burst biết trước, chọn việc ngắn trước tối ưu **thời gian chờ trung bình** trong lớp chính sách phù hợp. Nhưng trong hệ thống thật, burst CPU tương lai thường **không biết chính xác**, và ưu tiên việc ngắn mãi có thể làm việc dài bị đói tài nguyên.

### 7.3. Round Robin

**Round Robin (RR)** chia thời gian CPU thành **quantum**, sau đó đưa việc chưa xong về hàng đợi để chờ lượt kế. Với quantum \(q=2\) và A=8, B=3, C=1:

~~~text
0-2   A     (còn 6)
2-4   B     (còn 1)
4-5   C     (xong)
5-7   A     (còn 4)
7-8   B     (xong)
8-10  A     (còn 2)
10-12 A     (xong)
~~~

Sơ đồ này bỏ qua overhead đổi ngữ cảnh và giả định công việc cùng sẵn sàng lúc 0. RR có thể cải thiện **khả năng phản hồi** của các tác vụ tương tác vì không để một việc CPU-bound chiếm CPU mãi.

Quantum quá nhỏ tăng **chi phí chuyển ngữ cảnh**; quantum quá lớn có thể làm RR gần với FCFS. Không có quantum tối ưu cho mọi phần cứng và workload.

### 7.4. Priority scheduling

OS có thể chọn công việc theo **ưu tiên**, kết hợp nhiều hàng đợi và chính sách động. Nếu chỉ ưu tiên việc mức cao mà không bảo đảm cơ hội cho việc mức thấp, tác vụ thấp có thể **starvation**.

Các kỹ thuật giảm rủi ro có thể gồm **aging**, cấp hạn ngạch hoặc chính sách fair-share theo thiết kế.

### 7.5. Mục tiêu chính sách phụ thuộc workload

Một server giao diện cần response time tốt; một hệ thống batch có thể tối ưu throughput; một hệ thống điều khiển thời gian thực cần **deadline có ý nghĩa nghiêm ngặt**.

Do vậy, “bộ lập lịch tốt nhất” chỉ xác định được sau khi nêu:

1. Mô hình đầu vào và thời điểm đến.
2. Số CPU/lõi.
3. Có preemption hay không.
4. Chi phí chuyển ngữ cảnh.
5. Mục tiêu hiệu năng và công bằng.

## 8. Chuyển ngữ cảnh (context switch) thật sự thay đổi gì?

Khi một lõi ngừng chạy thread T1 và chạy T2, hệ thống phải bảo đảm **T1 có thể tiếp tục đúng** khi được cấp CPU lần sau, và **T2 nhận ngữ cảnh thích hợp**.

~~~text
Trước:
 CPU core: T1
 PC = PC1, thanh ghi của T1

Lập lịch/chuyển ngữ cảnh:
 - bảo toàn trạng thái kiến trúc cần thiết của T1
 - chọn T2
 - khôi phục trạng thái cần thiết của T2

Sau:
 CPU core: T2
 PC = PC2, thanh ghi của T2
~~~

### 8.1. Phải lưu những gì?

Tùy ISA và OS, có thể cần lưu/khôi phục:

- Instruction pointer/program counter.
- Stack pointer.
- Các thanh ghi đa dụng.
- Một số trạng thái đặc biệt, SIMD/FPU.
- Tham chiếu tới không gian địa chỉ và cấu hình bảo vệ.

Không nhất thiết OS sao chép **toàn bộ heap** của một process mỗi lần chuyển CPU. Phần lớn dữ liệu tiến trình **vẫn ở nơi lưu trữ được quản lý**, chỉ ngữ cảnh CPU và cấu hình cần thiết được chuyển.

### 8.2. Chuyển thread khác process và cùng process

Hai thread trong cùng process thường dùng cùng **không gian địa chỉ**, nên chuyển giữa chúng có thể tránh một số công việc liên quan đến thay đổi address space. Chuyển giữa hai process có thể cần thay đổi ánh xạ/bảo vệ và ảnh hưởng tới TLB/cache.

Nhưng **không có một con số cố định** rằng một loại context switch luôn nhanh hơn loại kia trên mọi hệ điều hành và phần cứng. Scheduler, CPU affinity, bộ nhớ đệm và workload đều ảnh hưởng.

### 8.3. Context switch và chuyển từ user mode sang kernel mode

Một **system call** chuyển quyền điều khiển vào kernel, nhưng **không nhất thiết thay đổi thread đang chạy**. Ngược lại, chuyển giữa hai thread là context switch ngay cả khi sau đó cả hai cùng chạy user code.

Hai khái niệm liên quan nhưng không đồng nhất:

~~~text
System call / privilege transition:
    user mode -> kernel mode -> user mode

Context switch:
    thực thể thực thi T1 -> T2
~~~

### 8.4. Tại sao quá nhiều thread có thể gây chậm?

Nếu nhiều thread CPU-bound hơn số lõi có thể chạy, chúng phải tranh CPU. Thêm thread có thể tăng:

- Chi phí lập lịch và context switch.
- Bộ nhớ stack và metadata.
- Cạnh tranh cache/bộ nhớ.
- Chi phí khóa và contention.

Vì vậy **nhiều thread không tự động tăng tốc**; mức song song phù hợp phải dựa vào số lõi, công việc và tài nguyên.

## 9. Đồng thời và song song không giống nhau

**Concurrency (đồng thời)** nghĩa là nhiều công việc có tiến triển xen kẽ hoặc cùng tồn tại trong một khoảng thời gian. **Parallelism (song song)** nghĩa là các thao tác thực sự được thực hiện cùng lúc trên những đơn vị thực thi khác nhau.

### 9.1. Một CPU đơn lõi, hai thread

~~~text
Thời gian --->
CPU:  [T1][T2][T1][T2][T1][T2]
~~~

Trong mô hình này, **không có hai thread chạy lệnh CPU đồng thời** tại một thời điểm; scheduler tạo cảm giác nhiều công việc cùng tiến triển.

### 9.2. Hai lõi, hai thread

~~~text
Thời gian --->
Core 1: [T1][T1][T1][T1]
Core 2: [T2][T2][T2][T2]
~~~

Hai luồng có thể chạy **song song thực sự** nếu điều kiện hệ thống và runtime cho phép.

### 9.3. Thời gian chờ I/O có thể được che bằng đồng thời

Nếu T1 đang blocked khi đọc mạng, scheduler có thể cho T2 chạy. Một server có thể xử lý nhiều yêu cầu đang chờ I/O mà không cần mỗi yêu cầu độc chiếm CPU.

Nhưng khi mọi yêu cầu đều tạo truy vấn CSDL đắt, tăng mức đồng thời quá cao có thể làm CSDL **quá tải và tăng độ trễ**, chứ không tăng throughput mãi.

### 9.4. Async không đồng nghĩa song song CPU

Một event loop đơn luồng có thể điều phối hàng nghìn coroutine chờ I/O, nhưng những đoạn Python CPU-bound chạy trong event loop vẫn tranh **một thread thực thi** nếu không offload hoặc dùng một môi trường khác.

Async phù hợp để **không lãng phí thread khi chờ**, không phải phép biến một CPU thành nhiều CPU.

## 10. Tạo tiến trình: các mô hình POSIX và Windows

Việc tạo process có cơ chế khác nhau tùy OS. Hai mô hình thường được nhắc:

### 10.1. POSIX: `fork`

Trong môi trường POSIX có `fork()`, một process gọi `fork` để tạo process con. Sau khi gọi thành công:

- Cả **cha và con** có thể tiếp tục từ điểm thích hợp sau `fork`.
- Giá trị trả về giúp phân biệt cha với con.
- Chúng có PID khác nhau và ngữ nghĩa tài nguyên/kế thừa theo POSIX.
- Con có **không gian địa chỉ logic riêng**; không nên coi mọi phép sửa biến trong con là sửa biến của cha.

Trên nhiều hệ thống, **copy-on-write (COW)** giúp tránh sao chép ngay mọi trang vật lý. Đây là **tối ưu triển khai phổ biến**, không phải quy tắc phải tưởng tượng “toàn bộ RAM được copy byte-by-byte tức thì”.

### 10.2. POSIX: `exec`

Họ lời gọi `exec` thường **thay thế ảnh chương trình thực thi trong cùng process** khi thành công, không đơn thuần tạo một PID mới. Vì vậy mô hình kinh điển để chạy một chương trình khác là:

~~~text
Process cha
   |
   +-- fork --> Process con
                   |
                   +-- exec --> chạy chương trình đích
~~~

`exec` thành công **không quay lại** luồng mã cũ như một lời gọi hàm bình thường. Tài nguyên nào còn tồn tại qua `exec` phụ thuộc các quy tắc kế thừa và cờ descriptor/handle.

### 10.3. Windows: tạo tiến trình theo cơ chế khác

Trên Windows, các API như `CreateProcess` cung cấp cơ chế **tạo process mới và khởi chạy chương trình**, không có nghĩa Windows phải dùng đúng chuỗi `fork + exec` kiểu POSIX.

Các chi tiết như kế thừa handle, tham số và cách quản lý vòng đời phụ thuộc API.

### 10.4. Python: dùng `subprocess` để khởi chạy an toàn

Python cung cấp `subprocess` để làm việc đa nền tảng ở mức phù hợp:

~~~python
import subprocess
import sys

completed = subprocess.run(
    [sys.executable, "-c", "print(2 + 3)"],
    capture_output=True,
    text=True,
    timeout=5,
    check=True,
)

assert completed.stdout.strip() == "5"
assert completed.returncode == 0
~~~

Ví dụ gọi **trình thông dịch Python hiện tại** chạy một đoạn mã ngắn, chờ nó kết thúc và lấy stdout; thời hạn `timeout=5` là **giới hạn đợi của API**, không phải một lời hứa chính xác đến từng mili-giây kể cả thời gian hệ điều hành tạo process.

### 10.5. Không nối dữ liệu không đáng tin thành lệnh shell

Với đối số là dữ liệu, truyền **danh sách đối số** và dùng API phù hợp thường giúp tránh nhiều lỗi phân tách/escape. Nếu dùng `shell=True`, đặc biệt với dữ liệu người dùng, phải hiểu **ngữ nghĩa shell injection** và quy tắc escaping của môi trường.

Không nên lấy chuỗi người dùng ghép vào lệnh shell rồi coi đó là một cách khởi chạy process bình thường, an toàn.

### 10.6. Khởi chạy không phải khởi tạo thành công

`Popen(...)` trả một đối tượng quản lý process con sau bước khởi chạy theo hợp đồng, nhưng ứng dụng con có thể:

- Thoát ngay do thiếu cấu hình.
- Chưa mở socket lắng nghe.
- Đang tải dữ liệu.
- Đã bị lỗi trong phần khởi tạo.

Nếu cần biết một service **đã sẵn sàng**, phải có **readiness protocol/health check** hoặc dấu hiệu rõ hơn việc chỉ có PID.

## 11. Kết thúc, mã thoát và thu hồi tiến trình con

Khi chương trình kết thúc, OS phải quản lý trạng thái thoát và giải phóng tài nguyên theo quy tắc hệ thống.

### 11.1. Exit status

Thông thường một chương trình có thể trả **exit status** để process cha hoặc bộ điều phối biết kết quả.

Một quy ước phổ biến:

- `0`: thành công.
- Khác 0: một loại thất bại hoặc mã riêng.

Nhưng **ý nghĩa chi tiết của mã thoát do chương trình/giao thức quy định**, không có bản đồ mọi mã nonzero giống nhau trên mọi OS. Trên POSIX, status của tiến trình có thể còn mã hóa thông tin về **kết thúc do tín hiệu**; API cấp cao thường chuyển nó thành trường/giá trị phù hợp.

### 11.2. `wait`, `join` và thời điểm nhận kết quả

Nếu process cha cần chờ tiến trình con kết thúc, nó dùng cơ chế `wait` hoặc tương đương. Trong Python:

~~~python
import subprocess
import sys

proc = subprocess.Popen(
    [sys.executable, "-c", "print('child ready')"],
    stdout=subprocess.PIPE,
    text=True,
)
stdout, _ = proc.communicate(timeout=5)

assert "child ready" in stdout
assert proc.returncode == 0
~~~

`communicate` xử lý trao đổi qua pipe và chờ kết thúc phù hợp hơn việc gọi `wait` trực tiếp trong một số trường hợp con đang ghi nhiều dữ liệu vào pipe.

Nếu có nguy cơ timeout, mã ứng dụng thật phải có chính sách **terminate/kill, cleanup và thu hồi con** theo hợp đồng; không để tiến trình con hoặc pipe bị bỏ quên.

### 11.3. Zombie process trên hệ POSIX

Ở nhiều hệ POSIX, sau khi con **đã kết thúc** nhưng cha chưa lấy trạng thái thoát, OS có thể giữ một mục thông tin tối thiểu của con ở trạng thái thường gọi là **zombie**.

~~~text
Child: Running -> Exit
                   |
                   v
         Status còn chờ cha thu hồi
                   |
              parent wait()
                   |
                   v
           Kernel reaps child
~~~

Zombie **không còn chạy các lệnh của process con** và không giữ nguyên toàn bộ vùng nhớ hoạt động như trước khi exit; rủi ro là giữ mục trạng thái/định danh và tài nguyên quản lý tương ứng nếu không được thu hồi.

### 11.4. Orphan process khác zombie

**Orphan** là một tiến trình **còn sống** mà process cha ban đầu đã kết thúc hoặc không còn quan hệ cha như trước; trên hệ POSIX, nó thường được reparent theo cơ chế OS và có thể tiếp tục chạy.

**Zombie** là tiến trình **đã kết thúc** nhưng trạng thái thoát chưa được thu hồi. Hai thuật ngữ **không đồng nghĩa**.

### 11.5. Đóng cửa sổ và kết thúc tiến trình

Một ứng dụng giao diện có thể tạo **nhiều process**, có service nền hoặc worker chưa kết thúc ngay khi cửa sổ chính đóng. Phải dựa vào **quy tắc vòng đời ứng dụng và quan sát OS**, không suy luận một-một từ giao diện.

## 12. Vòng đời thread: bắt đầu, chờ, kết thúc

Thread cũng có các thời điểm quan trọng:

~~~text
Tạo đối tượng quản lý thread
          |
          v
Yêu cầu bắt đầu thread
          |
          v
Chờ được cấp CPU / chạy
          |
          +----> Chờ khóa / I/O / condition
          |                |
          |<---------------+
          |
          v
Hàm mục tiêu return / lỗi không xử lý / cơ chế dừng
          |
          v
Thread kết thúc, nơi khác có thể join
~~~

### 12.1. Ví dụ Python `threading.Thread`

~~~python
import threading

results: list[int] = []
lock = threading.Lock()


def worker(value: int) -> None:
    result = value * value
    with lock:
        results.append(result)


threads = [
    threading.Thread(target=worker, args=(x,))
    for x in (2, 3, 4)
]

for t in threads:
    t.start()

for t in threads:
    t.join()

assert sorted(results) == [4, 9, 16]
~~~

Các điểm quan trọng:

- `Thread(...)` tạo đối tượng quản lý thread; `start()` yêu cầu bắt đầu thực thi.
- `join()` đợi **thread kết thúc**, không tự khởi động hay dừng nó.
- Thứ tự hoàn thành ba thread **không được bảo đảm**; vì vậy kiểm tra bằng `sorted(results)` thay vì yêu cầu đúng thứ tự.
- `Lock` bảo vệ danh sách kết quả theo hợp đồng đồng bộ được chọn.

### 12.2. `join` không phải “gộp bộ nhớ”

`join` chỉ chờ một thread hoàn thành. Vì các thread trong Python cùng process đã có thể chia sẻ object, không cần “merge” hai bản sao địa chỉ riêng như hai process.

Điều `join` giúp là đảm bảo **điểm sau khi đợi có thể dựa trên việc hàm mục tiêu đã kết thúc**, theo quy tắc đồng bộ của runtime.

### 12.3. Thread kết thúc vì exception

Nếu một exception thoát khỏi hàm mục tiêu và không được xử lý, thread có thể kết thúc, nhưng **process chưa chắc kết thúc** và luồng gọi `join` không tự động nhận lại cùng exception như một return value.

Với `concurrent.futures.ThreadPoolExecutor`, đối tượng `Future` cung cấp cơ chế nhận **kết quả hoặc exception** thông qua `result()` theo hợp đồng.

### 12.4. Daemon thread không phải chiến lược dọn dẹp dữ liệu

Python có thuộc tính daemon cho thread. Trong CPython, chương trình có thể kết thúc khi chỉ còn daemon threads; các thread ấy có thể bị dừng không theo quy trình cleanup của ứng dụng.

Do đó, không nên dùng daemon thread cho **ghi dữ liệu quan trọng** rồi giả định nó luôn có cơ hội hoàn thành và đóng mọi tài nguyên. Nếu cần shutdown đáng tin, thiết kế **tín hiệu dừng, join và deadline**.

## 13. CPU-bound, I/O-bound và chọn mô hình thực thi

Hai loại công việc:

- **CPU-bound:** phần lớn thời gian để tính toán trên CPU, ví dụ nén dữ liệu, phép toán lớn, xử lý ảnh.
- **I/O-bound:** thường chờ thiết bị/mạng/CSDL, ví dụ tải tài liệu hoặc đọc nhiều API.

| Mô hình | Có thể phù hợp | Điều cần lưu ý |
| --- | --- | --- |
| Một thread tuần tự | Script nhỏ, luồng xử lý tuyến tính | Công việc chờ có thể ngăn các tác vụ khác cùng thread tiến triển |
| Nhiều OS thread | I/O blocking, thư viện cần thread, một số tác vụ native | Bộ nhớ stack, khóa, race, scheduler |
| Nhiều process | Song song CPU, cách ly lỗi, nhiều runtime | IPC/serialize, tài nguyên và tạo process |
| Event loop + coroutine | Nhiều I/O có hỗ trợ async | Phải tránh chặn event loop bằng CPU/blocking call |
| Thread/process pool | Giới hạn số worker và tái sử dụng | Backpressure, shutdown, timeout, quota |

### 13.1. CPython và Global Interpreter Lock (GIL)

Trong nhiều bản build CPython truyền thống, **GIL** giới hạn việc thực thi Python bytecode song song bởi nhiều thread trong cùng interpreter theo cơ chế của phiên bản đó. Nó không có nghĩa **thread không thể đồng thời chờ I/O**, cũng không có nghĩa mọi extension native đều không thể thực thi song song.

Một số phiên bản/bản build CPython hỗ trợ **free-threaded execution** với đặc điểm đồng bộ khác. Vì vậy, không nên khẳng định “Python thread **luôn** không thể dùng nhiều lõi” hoặc “GIL **bảo đảm** mọi thao tác trên dữ liệu của tôi an toàn”.

Để quyết định CPU parallelism cần xem **runtime/bản build, thư viện native và workload thực tế**.

### 13.2. Asyncio không phải một thread trên mỗi coroutine

~~~python
import asyncio


async def simulated_io(label: str) -> str:
    await asyncio.sleep(0.01)
    return f"done: {label}"


async def main() -> list[str]:
    return await asyncio.gather(
        simulated_io("A"),
        simulated_io("B"),
    )


if __name__ == "__main__":
    assert asyncio.run(main()) == ["done: A", "done: B"]
~~~

Đây là ví dụ **đồng thời cooperative** trong một event loop, dùng `sleep` mô phỏng chờ I/O. Nó **không tạo hai process** và không chứng minh hai phép tính Python CPU-bound chạy song song.

### 13.3. Vì sao `time.sleep` trong async function có thể gây lỗi hiệu năng?

Trong một coroutine đang chạy trên event loop đơn luồng, gọi `time.sleep(...)` kiểu blocking sẽ chặn thread đó, khiến các coroutine khác của loop không tiến triển trong lúc chờ.

`await asyncio.sleep(...)` **nhường điều khiển cho event loop** theo cơ chế async. Đối với thư viện I/O không hỗ trợ async, có thể cần offload hoặc dùng phiên bản API async phù hợp.

### 13.4. Process pool có overhead

Chia một phép cộng rất nhỏ thành 10.000 process/task có thể chậm vì:

- Khởi tạo worker.
- Serialize/deserialze đối số.
- Giao tiếp giữa tiến trình.
- Lập lịch.
- Đồng bộ kết quả.

**Parallel speedup** chỉ có ích khi lợi ích tính toán lớn hơn overhead và phù hợp giới hạn tài nguyên.

## 14. Không gian địa chỉ và tài nguyên: riêng ở đâu, chung ở đâu?

Một trong những mục đích quan trọng của process là tạo **ranh giới bảo vệ và quản lý tài nguyên**. Nhiều thread cùng process lại có thể truy cập **cùng không gian địa chỉ**. Tuy nhiên, phạm vi chia sẻ tài nguyên có nhiều trường hợp cần phân biệt.

### 14.1. Dữ liệu trong RAM của hai process

Giả sử có hai tiến trình độc lập cùng chạy:

~~~python
completed = 0
completed += 1
~~~

Mỗi tiến trình có thể có biến `completed` của **chính ngữ cảnh thực thi nó**. Cả hai cùng có kết quả 1 nhưng không có nghĩa một biến của process A là **ô nhớ cùng địa chỉ vật lý, cùng nội dung** với biến của B.

Nếu muốn hai process cập nhật **cùng một bộ đếm**, cần sử dụng một cơ chế đồng bộ qua **shared memory, IPC, CSDL hoặc một dịch vụ có thẩm quyền**.

### 14.2. Code và thư viện có thể được chia sẻ vật lý

Hệ điều hành có thể ánh xạ các trang mã **chỉ đọc** của cùng executable hoặc thư viện vào nhiều process mà không phải giữ một bản sao vật lý hoàn toàn độc lập cho mỗi process.

Điều đó **không làm mất cách ly không gian địa chỉ logic**: mỗi process vẫn có ánh xạ và quyền riêng. Chia sẻ vật lý một số trang code không tương đương cho phép process A tùy ý sửa dữ liệu của B.

### 14.3. Stack và heap có nghĩa gì ở cấp thread?

- **Stack**: thường chứa dữ liệu lời gọi và thông tin điều khiển theo cơ chế runtime.
- **Heap**: thường là vùng/cơ chế cấp phát object động, có thể truy cập qua tham chiếu trong process.

Hai thread thường có **stack riêng** nhưng dùng chung một hoặc nhiều cơ chế cấp phát heap của process. Tuy nhiên, không nên khẳng định **mọi biến local đều có một ô trên stack**: compiler có thể để giá trị trong thanh ghi hoặc tối ưu bỏ.

### 14.4. File descriptor và handle chia sẻ

Trên POSIX, `fork` có thể khiến cha và con **kế thừa file descriptor** trỏ tới cùng *open file description*; một số trạng thái như **file offset** có thể được chia sẻ trong trường hợp này.

~~~text
Cha: FD 3 -----+
               +----> cùng open file description
Con: FD 3 -----+      (ví dụ offset)
~~~

Đây không phải quy tắc rằng “mọi con trỏ dữ liệu được chia sẻ sau fork”. Cần phân biệt **fd number**, **open file description**, **nội dung tệp**, **vùng RAM riêng** và quy tắc kế thừa descriptor.

Trên Windows, khái niệm **handle** và cơ chế kế thừa/duplicate có hợp đồng riêng. Đừng áp dụng máy móc toàn bộ ngữ nghĩa `fork` của POSIX sang Windows.

### 14.5. Thread có thể chia sẻ trạng thái I/O

Hai thread dùng chung một object file hoặc socket theo giao diện cho phép. Nếu cùng ghi vào một stream không có cơ chế sắp thứ tự, các phần ghi có thể **xen kẽ** hoặc gây kết quả không mong muốn, tùy API và buffering.

Một chương trình đa luồng nên quy định rõ:

1. Ai **sở hữu** tài nguyên.
2. Ai được **đọc/ghi**.
3. Thao tác nào cần **khóa hoặc tuần tự hóa**.
4. Khi nào tài nguyên được **đóng**.

### 14.6. Bộ nhớ dùng chung không có nghĩa tính nhất quán tự động

Một vùng shared memory cho hai process cùng truy cập dữ liệu nhưng **không tự cung cấp transaction hoặc lock**. Nếu hai process cùng cập nhật một cấu trúc mutable, vẫn cần cơ chế đồng bộ giữa process và memory ordering phù hợp.

## 15. Giao tiếp liên tiến trình (IPC)

**Inter-Process Communication (IPC)** cung cấp cách các process truyền thông tin hoặc phối hợp hoạt động mà không giả định chúng cùng dùng một namespace biến.

| Cơ chế | Ý tưởng | Phù hợp | Điều phải xử lý |
| --- | --- | --- | --- |
| **Pipe** | Luồng byte/kênh truyền giữa đầu đọc và ghi | Kết nối các process, dòng dữ liệu một chiều theo cấu hình | Đóng đầu pipe, EOF, backpressure |
| **Message queue** | Gửi/nhận các thông điệp | Phân phối công việc hoặc sự kiện | Thứ tự, kích thước, retry, tính bền vững |
| **Shared memory** | Ánh xạ vùng dữ liệu chung | Dữ liệu lớn, truyền ít sao chép | Lock, cấu trúc, lifetime, đồng bộ |
| **Socket** | Giao tiếp qua giao thức endpoint | Cùng máy hoặc qua mạng | Kết nối, framing, timeout, bảo mật |
| **File / database** | Cùng truy cập dữ liệu bền vững | Chia sẻ trạng thái cần lưu | Khóa, transaction, nhất quán |
| **Signal / event** | Thông báo sự kiện hoặc yêu cầu điều khiển | Dừng, đánh thức, báo sự kiện | Handler, trạng thái mất/trùng tín hiệu |

### 15.1. Pipe không tự mô tả thông điệp nghiệp vụ

Đối với pipe kiểu **luồng byte**, process nhận chỉ thấy những byte. Nếu bên gửi truyền:

~~~text
42|CS-101|complete
~~~

thì bên nhận phải biết **encoding, dấu phân cách, kích thước, cách xử lý ký tự đặc biệt và EOF**. Một lần `read` không có bảo đảm trả đúng **một “message logic”** theo mọi giao diện.

### 15.2. IPC khác gọi hàm trong cùng process

~~~text
Gọi hàm:
    function(argument_object)
    thường truyền tham chiếu/giá trị theo runtime

IPC:
    serialize / copy / share buffer
    qua kernel, queue, socket hoặc vùng memory mapping
    rồi bên nhận parse/nhận diện dữ liệu
~~~

Với IPC, **object identity** và con trỏ trong process gửi thường không có ý nghĩa trực tiếp ở process nhận. Một địa chỉ như `0x1000` ở A không định danh cùng object ở B.

### 15.3. Ví dụ parent giao tiếp với child qua stdout

~~~python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c", "print('lesson-ready')"],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    timeout=5,
    check=True,
)

assert result.stdout.strip() == "lesson-ready"
~~~

Ở đây stdout là kênh **dữ liệu do child tạo ra và parent đọc**. Nếu child thất bại, `check=True` yêu cầu Python báo `CalledProcessError` khi status không phải 0.

### 15.4. Backpressure

Một producer có thể phát thông điệp nhanh hơn consumer xử lý. Nếu queue không có giới hạn hoặc chính sách, lượng dữ liệu chờ có thể tăng quá lớn và **hết RAM/đĩa**.

Cần cân nhắc:

- Hàng đợi có giới hạn.
- Producer đợi khi queue đầy.
- Từ chối/làm chậm yêu cầu mới.
- Gộp/loại các thông điệp được phép bỏ theo hợp đồng.
- Theo dõi **queue length, age và thời gian xử lý**.

Backpressure không chỉ là tối ưu; nó là một phần thiết kế **vòng đời và khả năng phục hồi** của worker.

### 15.5. Serialization an toàn

Khi nhận dữ liệu từ process khác hoặc mạng, không nên dùng cơ chế giải tuần tự hóa có thể thực thi mã tùy ý với **payload không đáng tin**.

Ví dụ trong Python, `pickle` không phù hợp để nạp dữ liệu từ nguồn không đáng tin; JSON hoặc định dạng có schema và giới hạn rõ thường thích hợp hơn trong nhiều API. Tuy nhiên, JSON cũng cần **kiểm tra kiểu, kích thước, độ sâu, quyền và nội dung** sau khi parse.

## 16. Đồng bộ thread: race condition, critical section và lock

Vì thread cùng process có thể chia sẻ object, tính đúng của một đoạn mã không chỉ phụ thuộc **những lệnh** được viết mà còn phụ thuộc **lịch xen kẽ thực thi**.

### 16.1. Lost update

Giả sử `count = 0`. Hai thread thực hiện logic:

~~~text
read count
compute count + 1
write count
~~~

Lịch thực thi có thể là:

~~~text
T1 đọc 0
T2 đọc 0
T1 tính 1
T2 tính 1
T1 ghi 1
T2 ghi 1
~~~

Kết quả cuối 1 thay vì 2. Đây là **lost update**.

### 16.2. Critical section

**Critical section** là vùng thao tác với tài nguyên chung cần thực thi theo một chính sách loại trừ/đồng bộ để bảo toàn bất biến.

~~~python
import threading


class SafeCounter:
    def __init__(self) -> None:
        self._value = 0
        self._lock = threading.Lock()

    def increment(self) -> None:
        with self._lock:
            self._value += 1

    def read(self) -> int:
        with self._lock:
            return self._value


counter = SafeCounter()
counter.increment()
assert counter.read() == 1
~~~

Trong phạm vi **các thread tuân thủ giao diện này trên cùng instance**, lock bảo vệ phép đọc–sửa–ghi. Không có lock Python cục bộ nào tự bảo vệ một bản ghi CSDL được nhiều process/máy cập nhật.

### 16.3. Race condition không chỉ là lỗi bộ đếm

Ví dụ:

~~~text
T1: kiểm tra seats > 0
T2: kiểm tra seats > 0
T1: tạo đăng ký
T2: tạo đăng ký
~~~

Hai request có thể cùng nhìn một chỗ cuối còn trống rồi cùng tạo đăng ký. Nếu dữ liệu có thẩm quyền ở CSDL, phải bảo vệ bằng **transaction, cập nhật có điều kiện, constraint và chính sách isolation** phù hợp; chỉ khóa object RAM ở một worker là chưa đủ.

### 16.4. Mutex, semaphore và condition variable

| Công cụ | Ý tưởng | Ví dụ |
| --- | --- | --- |
| **Mutex/Lock** | Loại trừ truy cập đồng thời vào vùng quan trọng | Bảo vệ cấu trúc chung |
| **Semaphore** | Quản lý số lượng quyền/slot vào một khu vực | Giới hạn số request đang dùng tài nguyên |
| **Condition variable** | Đợi điều kiện dữ liệu được bảo vệ thay đổi | Consumer chờ queue không rỗng |
| **Event** | Thông báo một trạng thái/tín hiệu giữa các thread | Yêu cầu shutdown |
| **Barrier** | Đồng bộ nhiều participant tại một pha | Chờ tất cả hoàn tất một bước |
| **Thread-safe queue** | Trao đổi item với cơ chế đồng bộ tích hợp | Producer–consumer |

Một semaphore đếm cho phép tối đa \(k\) tác vụ cùng qua, **không đồng nghĩa nó bảo đảm các thao tác trên một object là nguyên tử** nếu nhiều tác vụ còn ghi đè trạng thái chung.

### 16.5. Producer–consumer với queue

~~~python
import queue
import threading

jobs: queue.Queue[int | None] = queue.Queue(maxsize=8)
results: list[int] = []


def consumer() -> None:
    while True:
        item = jobs.get()
        try:
            if item is None:
                return
            results.append(item * item)
        finally:
            jobs.task_done()


t = threading.Thread(target=consumer)
t.start()

for value in (2, 3, 4):
    jobs.put(value)
jobs.put(None)             # Sentinel báo consumer kết thúc

jobs.join()               # Đợi mọi item đã được task_done()
t.join()                  # Đợi thread thật sự kết thúc

assert results == [4, 9, 16]
~~~

Lưu ý:

- `Queue` cung cấp cơ chế giao tiếp có đồng bộ giữa thread.
- `maxsize=8` đặt giới hạn backlog trong ví dụ.
- Sentinel `None` được dùng vì **giá trị công việc hợp lệ chỉ là int**, không phải `None`.
- `jobs.join()` chờ số item **được đánh dấu xử lý xong** qua `task_done()`, không tự chứng minh kết quả đã lưu bền vững hay xử lý nghiệp vụ thành công.
- Chỉ có **một consumer** nên việc thêm vào `results` ở đây có thứ tự theo item mà consumer nhận; nếu nhiều consumer, kết quả có thể hoàn thành khác thứ tự và cần đồng bộ thêm tùy hợp đồng.

### 16.6. Vì sao không dùng vòng lặp kiểm tra liên tục?

~~~python
# Ví dụ phản mẫu: busy wait
while not ready:
    pass
~~~

Đoạn này có thể **tiêu CPU** để kiểm tra cờ. Nếu cờ nằm trong trạng thái chia sẻ qua nhiều luồng, còn phải xét **memory visibility** và quy tắc đồng bộ; không được coi vòng lặp bận này là giải pháp di động, đúng.

Hãy dùng **event, condition, queue hoặc primitive đồng bộ** thích hợp.

## 17. Deadlock, livelock, starvation và priority inversion

Các dạng “không tiến triển” khác nhau cần được nhận diện chính xác.

### 17.1. Deadlock: các tác vụ chờ nhau theo chu trình

Giả sử hai lock A, B:

~~~text
Thread T1                     Thread T2
---------                     ---------
giữ Lock A                   giữ Lock B
đợi Lock B                   đợi Lock A
       |                          |
       +------ không tiến triển --+
~~~

Nếu không có cơ chế tự phá hoặc timeout, cả hai có thể **chờ vô thời hạn**.

### 17.2. Bốn điều kiện kinh điển

Một mô tả kinh điển về những điều kiện **cần cùng tồn tại** để có deadlock tài nguyên:

1. **Mutual exclusion:** ít nhất một tài nguyên không thể chia sẻ tự do.
2. **Hold and wait:** tác vụ giữ tài nguyên trong khi đợi tài nguyên khác.
3. **No preemption:** không thể tùy ý cưỡng đoạt tài nguyên đã cấp.
4. **Circular wait:** có chu trình chờ giữa các tác vụ.

Làm mất một điều kiện theo thiết kế có thể giúp ngăn deadlock trong phạm vi mô hình. Tuy nhiên, đây là một **khung lý thuyết**, không phải thuật toán tự động phát hiện mọi dạng nghẽn trong hệ thống phân tán.

### 17.3. Thứ tự lấy khóa toàn cục

Một quy tắc thường hữu ích: **mọi thread lấy các lock theo cùng thứ tự**.

~~~python
import threading

lock_a = threading.Lock()
lock_b = threading.Lock()


def update_both() -> None:
    with lock_a:
        with lock_b:
            # Thao tác cần cả A và B,
            # ở đây không thay đổi dữ liệu thực.
            pass
~~~

Nếu mọi đường code cần cả hai đều lấy `lock_a` trước `lock_b`, chu trình chờ kiểu **T1 giữ A đợi B / T2 giữ B đợi A** sẽ không xuất hiện do đảo thứ tự hai lock ấy.

### 17.4. Starvation

Một tác vụ có thể vẫn sẵn sàng nhưng **không được cấp tài nguyên đủ lâu** vì các tác vụ khác luôn được ưu tiên. Ví dụ trong chính sách ưu tiên tuyệt đối, công việc ưu tiên thấp có thể chờ vô hạn.

Điều này khác **deadlock**: trong starvation, **các tác vụ khác vẫn tiến triển**.

### 17.5. Livelock

Hai tác vụ có thể liên tục **thay đổi hành động để né nhau** nhưng vẫn không hoàn thành công việc. Chúng vẫn chạy nhưng **không đạt tiến triển nghiệp vụ**.

Livelock khác deadlock ở chỗ tác vụ **không nhất thiết bị blocked**; chúng có thể bận thực thi.

### 17.6. Priority inversion

Một tác vụ ưu tiên cao cần tài nguyên do tác vụ ưu tiên thấp đang giữ. Nếu nhiều tác vụ ưu tiên trung bình liên tục chiếm CPU, tác vụ thấp có thể không được chạy để **nhả tài nguyên**, làm tác vụ cao bị chờ lâu.

Một số hệ thống thời gian thực dùng **priority inheritance** hoặc **priority ceiling** trong các primitive đồng bộ để giảm tình huống này. Không nên nghĩ chỉ đặt ưu tiên cao là đủ bảo đảm deadline.

### 17.7. Timeout không đồng nghĩa không deadlock

Timeout có thể cho phép một lời gọi **bỏ cuộc** thay vì đợi mãi, nhưng nếu hệ thống giữ khóa sai, không giải phóng tài nguyên hoặc tiếp tục retry quá nhanh, vấn đề có thể chuyển thành **livelock, starvation hoặc tải lặp**.

Cần thiết kế:

- Quy tắc lấy/trả khóa.
- Chủ sở hữu tài nguyên.
- Ranh giới transaction.
- Timeout và cleanup.
- Mã lỗi phản ánh trạng thái thực tế.

## 18. Coroutine, task và thread: không nhầm các tầng điều phối

Từ “task” có nhiều nghĩa theo hệ điều hành/framework. Trong Python `asyncio`, **Task** là đối tượng lập lịch cho một **coroutine** trên event loop; nó **không nhất thiết là OS thread hay process**.

### 18.1. Coroutine nhường quyền hợp tác

~~~python
import asyncio


async def fetch_lesson(index: int) -> str:
    await asyncio.sleep(0.01)
    return f"Lesson-{index}"


async def main() -> list[str]:
    tasks = [
        asyncio.create_task(fetch_lesson(i))
        for i in range(3)
    ]
    return await asyncio.gather(*tasks)


if __name__ == "__main__":
    assert asyncio.run(main()) == [
        "Lesson-0", "Lesson-1", "Lesson-2"
    ]
~~~

Ở đây ba task có thể **tiến triển xen kẽ trên một event loop**. Một `await` phù hợp cho runtime cơ hội điều phối task khác.

### 18.2. Một coroutine CPU-bound có thể chặn event loop

~~~python
async def bad_cpu_work() -> int:
    total = 0
    for i in range(10_000_000):
        total += i
    return total
~~~

Không có `await` trong vòng lặp. Khi coroutine này chạy trên một event loop đơn luồng, nó chiếm quyền thực thi thread loop cho tới khi hoàn thành hoặc bị ngắt theo cơ chế runtime. Các task khác không thể tiến triển như mong muốn trong thời gian đó.

Đổi chữ `def` thành `async def` **không làm tính toán CPU tự song song**.

### 18.3. Cancellation là yêu cầu, không phải bảo đảm kết thúc tức thời

Một task async có thể được yêu cầu hủy. Runtime thường đưa tín hiệu hủy qua cơ chế exception/cancellation khi task tới điểm phù hợp. Nếu task không hợp tác hoặc có tác dụng phụ đang diễn ra ở dịch vụ ngoài, **yêu cầu hủy** không đồng nghĩa mọi hoạt động đã được đảo ngược.

### 18.4. So sánh bốn khái niệm

| Khái niệm | Ai điều phối? | Bộ nhớ | Cách dừng/chờ |
| --- | --- | --- | --- |
| Process | OS và runtime | Thường address space riêng | exit, wait, terminate theo OS |
| OS thread | OS scheduler và runtime | Thường chung address space của process | return, join, cơ chế tín hiệu |
| Async task/coroutine | Event loop/runtime | Trong process, theo ngữ nghĩa runtime | await, cancellation |
| Job trong queue | Hệ thống điều phối công việc | Dữ liệu payload/trạng thái lưu tùy hệ thống | ack, retry, fail, cancel theo hợp đồng |

Một **job** có thể lần lượt được xử lý bởi nhiều process qua retry. Một **task async** có thể sống ngắn trong một process. Chúng không phải các tên thay thế cho cùng thực thể.

## 19. Server dài hạn: startup, readiness, running và shutdown

Một web server không chỉ “được tạo rồi chạy mãi”. Nó có **vòng đời vận hành** thường phức tạp hơn mô hình process năm trạng thái.

~~~text
STARTING
    |
    | nạp cấu hình, thiết lập tài nguyên
    v
INITIALIZING
    |
    | kết nối phụ thuộc cần thiết / chuẩn bị
    v
READY
    |
    | nhận và xử lý yêu cầu
    v
SERVING
    |
    | nhận yêu cầu dừng / thay phiên bản
    v
DRAINING
    |
    | ngừng nhận việc mới, chờ việc cũ
    v
STOPPING
    |
    | đóng tài nguyên, trả exit status
    v
STOPPED
~~~

Đây là các **trạng thái logic của ứng dụng**, không phải những trạng thái process kernel có tên giống hệt. Trong OS, thread của server có thể **Running, Ready hoặc Waiting** ở bất kỳ pha ứng dụng nào.

### 19.1. Readiness khác liveness

- **Liveness**: tiến trình/dịch vụ còn hoạt động đến mức nào theo tiêu chí giám sát?
- **Readiness**: dịch vụ **có nên nhận yêu cầu mới** ở thời điểm này không?

Ví dụ, một process còn sống nhưng chưa hoàn thành nạp dữ liệu có thể **live nhưng chưa ready**. Một service đang **draining** có thể còn sống để hoàn tất request cũ nhưng không muốn nhận request mới.

### 19.2. Không báo ready quá sớm

Nếu service mở port trước khi tải cấu hình thiết yếu hoặc chạy migration bắt buộc, hệ thống điều phối có thể gửi request và nhận hàng loạt lỗi. Readiness nên dựa trên **điều kiện đủ để phục vụ theo hợp đồng**, không chỉ “PID tồn tại”.

### 19.3. Draining

Trong **graceful shutdown**, một service thường:

1. Ngừng nhận công việc mới hoặc báo **not ready**.
2. Tiếp tục xử lý những việc đã nhận, tới deadline.
3. Thực hiện bước lưu/trả kết quả cần thiết.
4. Đóng kết nối/worker/tài nguyên.
5. Kết thúc tiến trình.

Không phải mọi request đều có thể được hoàn tất trước deadline. Hệ thống phải có chính sách cho **việc chưa hoàn tất** để client/queue có thể nhận biết hoặc thử lại an toàn.

### 19.4. Worker pool và số lượng công việc

Giả sử server có 8 worker thread, mỗi thread blocking chờ một yêu cầu mạng 2 giây. Chỉ riêng thread không quyết định throughput tối đa: còn độ trễ, CPU, giới hạn kết nối, database, queue và tài nguyên ngoài.

Nếu nhận việc quá nhanh mà không giới hạn, queue có thể dài ra dù process còn sống. Thiết kế vận hành phải xét **capacity, backpressure, timeout và số lượng việc đang chạy**.

## 20. Yêu cầu dừng, graceful termination và forceful termination

Khi muốn dừng một chương trình, cần phân biệt:

- **Yêu cầu dừng:** gửi tín hiệu hoặc đặt cờ để ứng dụng tự kết thúc.
- **Kết thúc có kiểm soát:** ứng dụng có thời gian dọn dẹp.
- **Cưỡng bức kết thúc:** OS hoặc quản trị viên ngừng process mà ứng dụng có thể không kịp cleanup.

### 20.1. POSIX signals và giới hạn áp dụng

Trên nhiều hệ POSIX:

- `SIGTERM` thường được dùng để **yêu cầu chấm dứt** và ứng dụng có thể thiết lập handler phù hợp.
- `SIGKILL` thường dẫn tới **kết thúc cưỡng bức không thể bắt/ignore** theo ngữ nghĩa POSIX.
- `SIGINT` thường gắn với ngắt tương tác, ví dụ Ctrl+C trong terminal.

Từng process có thể có hành vi mặc định/handler phù hợp, quyền gửi signal cũng bị kiểm soát. **Không áp dụng nguyên xi quy tắc signal POSIX cho Windows.**

### 20.2. Không trông chờ `finally` chạy sau mọi kiểu dừng

~~~python
resource = acquire_resource()
try:
    do_work(resource)
finally:
    resource.close()
~~~

Đây là mẫu ý tưởng; hai hàm cần được định nghĩa trong chương trình thật. `finally` chạy khi chương trình **rời khối theo cơ chế ngôn ngữ thông thường**, nhưng không phải bảo đảm trong mọi trường hợp như **cưỡng bức giết process, mất điện hoặc crash nghiêm trọng**.

Với tài nguyên bền vững, cần để **OS/CSDL/worker supervisor** có cách xử lý an toàn ngay cả khi không nhận được callback cleanup.

### 20.3. Ví dụ stop event cho một thread

~~~python
import threading


def worker(stop_event: threading.Event) -> None:
    while not stop_event.is_set():
        # Đợi tối đa 0.05 giây hoặc tới khi được báo dừng.
        if stop_event.wait(0.05):
            break
        # Nơi thực hiện một đơn vị công việc nhỏ.


stop = threading.Event()
t = threading.Thread(target=worker, args=(stop,))
t.start()

stop.set()
t.join(timeout=2)
assert not t.is_alive()
~~~

Đây là ví dụ **cooperative cancellation**: thread thường xuyên kiểm tra tín hiệu và tự quay về. Một thread bị kẹt trong lời gọi I/O blocking không có deadline có thể không phản hồi nhanh với `Event`.

### 20.4. `join(timeout)` không tự giết thread

Một thread vẫn có thể sống sau khi `join(timeout)` trả về. Muốn biết đã dừng, cần kiểm tra **`is_alive()`** và có chính sách tiếp theo. Không nên viết mã giả định “đợi 2 giây” nghĩa là thread đã chắc chắn thoát.

### 20.5. Kết thúc process con có timeout

Đối với một child do ứng dụng tạo bằng `subprocess.Popen`, cơ chế `terminate`/`kill` có tác động khác nhau theo nền tảng. Ứng dụng phải:

1. Đặt **deadline** rõ ràng.
2. Gửi yêu cầu dừng phù hợp.
3. Đợi tới hạn.
4. Nếu chính sách cho phép, áp dụng biện pháp cưỡng bức.
5. **Thu hồi process con** và đóng các stream/pipe.

Một lần hủy cục bộ cũng không tự hoàn tác **yêu cầu CSDL/mạng** mà child đã gửi.

## 21. Cha–con, giám sát và vòng đời nhóm tiến trình

Trong hệ thống có nhiều child process, process cha hoặc supervisor cần theo dõi:

- Child nào còn sống?
- Child nào thoát thành công/thất bại?
- Có nên khởi động lại không?
- Những task nào cần retry?
- Khi shutdown, dừng **từng child**, **nhóm process** hay toàn bộ service?

### 21.1. Cây tiến trình

~~~text
Service manager
       |
       +-- Web server (parent)
               |
               +-- Worker P1
               |
               +-- Worker P2
               |
               +-- Worker P3
~~~

Đây là quan hệ tổ chức phổ biến, không phải mọi hệ điều hành đều có API/chính sách quản lý nhóm giống nhau.

### 21.2. Parent chết trước child

Trên POSIX, khi một process cha kết thúc, child còn sống có thể **được nhận làm con** bởi process quản lý thích hợp theo cơ chế OS. Chúng không nhất thiết tự chết ngay cùng cha.

Vì vậy, “đã hủy parent” **không tự bảo đảm mọi descendant đã bị dừng**. Với nhiều tiến trình con, cần cơ chế process group/job object/supervisor phù hợp và giới hạn quyền an toàn.

### 21.3. Supervisor và restart policy

Một supervisor có thể theo dõi worker và khởi động lại khi crash. Nhưng **restart vô hạn, không backoff** có thể tạo vòng lặp lỗi liên tục gây tải và che nguyên nhân.

Chính sách khởi động lại nên xét:

- Lỗi tạm thời hay cấu hình sai vĩnh viễn?
- Số lần thử và backoff.
- Deadline và giám sát tiến triển.
- Task đang chạy đã commit hay chưa?
- Việc xử lý lại có idempotent không?

### 21.4. Container không thay thế vòng đời process

Container thường cung cấp **ranh giới đóng gói/cách ly** theo cơ chế OS, không biến tất cả process bên trong thành một process duy nhất. Một container có thể chạy nhiều process/luồng, dù thực hành vận hành thường khuyến khích quản lý **PID 1 và tín hiệu dừng** rõ ràng.

Nếu PID 1 của container không chuyển tiếp tín hiệu hoặc không thu hồi child theo cách cần thiết, shutdown có thể bị kẹt hoặc để lại trạng thái không mong muốn.

### 21.5. Dừng ứng dụng không đồng nghĩa xóa dữ liệu

Khi tất cả process server dừng, dữ liệu **đã commit trong CSDL** thường được kỳ vọng còn tồn tại. Ngược lại, những dữ liệu chỉ có trong **RAM hoặc queue nội bộ chưa bền vững** có thể mất.

Phân biệt vòng đời process với **lifetime và durability của dữ liệu** là điều tối quan trọng.

## 22. Bảo vệ và quyền thực thi

Process được OS dùng như một ranh giới quan trọng của **cách ly, quyền và giới hạn tài nguyên**.

### 22.1. Không gian địa chỉ ảo

Trong nhiều OS hiện đại, tiến trình có **không gian địa chỉ ảo riêng**:

~~~text
Process A: VA 0x1000 --> Physical page X
Process B: VA 0x1000 --> Physical page Y
~~~

Hai process có thể sử dụng **cùng giá trị địa chỉ ảo** mà không truy cập cùng trang vật lý. Nếu tạo shared memory theo cơ chế OS, có thể cho phép chúng chia sẻ những trang đã được ánh xạ, kèm quyền thích hợp.

### 22.2. Quyền bộ nhớ

Trang/vùng có thể có quyền đọc, ghi và thực thi. Truy cập không hợp lệ có thể dẫn tới ngoại lệ phần cứng hoặc cơ chế xử lý của OS.

Điều này làm cho việc một process ghi sai vào vùng của process khác **khó xảy ra chỉ bằng một con trỏ thông thường**, khác với hai thread trong cùng process thường không có ranh giới bảo vệ bộ nhớ riêng.

Tuy nhiên, process isolation không bảo vệ trước mọi rủi ro: chia sẻ file, socket, database, quyền hệ thống sai hoặc lỗ hổng kernel vẫn có thể ảnh hưởng nhiều process.

### 22.3. Privilege và sandbox

Một tiến trình được chạy với một **danh tính và quyền** nào đó. Nguyên tắc **least privilege** yêu cầu cấp đủ quyền để thực hiện công việc, tránh cấp khả năng đọc/ghi quá rộng.

Tạo thêm một process không tự biến mã không đáng tin thành an toàn. Cần kiểm soát quyền hệ thống tệp, network, tài nguyên, syscall, IPC và dữ liệu đi vào/ra tùy môi trường.

### 22.4. Giới hạn tài nguyên

OS, container hoặc service manager có thể giới hạn:

- CPU.
- Bộ nhớ.
- Số file descriptor/handle.
- Số process/thread.
- I/O hoặc tốc độ.
- Thời gian CPU hoặc thời hạn tác vụ theo cơ chế quản lý.

Một process có thể bị dừng do **vượt giới hạn tài nguyên** mà không kịp chạy mã xử lý lỗi cao cấp của ứng dụng. Vì vậy hệ thống cần **theo dõi và có kế hoạch phục hồi** ngoài việc bắt exception.

## 23. Độ trễ, hàng đợi và sức chứa của worker

Tổ chức process/thread ảnh hưởng đến **throughput và latency**, nhưng cần mô hình đúng.

### 23.1. Thời gian CPU và thời gian chờ

Một request có thể gồm:

~~~text
Parse input                  2 ms CPU
Query DB                    80 ms chờ/I/O
Validate result              3 ms CPU
Write response               5 ms chờ/I/O
~~~

Các số chỉ là **ví dụ giả định**, không phải benchmark của dịch vụ cụ thể.

Tổng thời gian quan sát đơn giản xấp xỉ 90 ms, trong khi CPU tính toán ứng dụng trực tiếp chỉ ~5 ms (chưa tính những CPU khác và overhead). Dùng nhiều thread/coroutine có thể giúp che thời gian chờ, nhưng CSDL vẫn có thể là nút nghẽn.

### 23.2. Little's Law

Trong một hệ ổn định với cách đo phù hợp, một quan hệ hữu ích là:

\[
L=\lambda W,
\]

với:

- \(L\): số công việc trung bình đang ở trong hệ.
- \(\lambda\): throughput trung bình (công việc/giây).
- \(W\): thời gian một công việc ở trong hệ, bao gồm chờ theo phạm vi đo.

Ví dụ giả định: 100 yêu cầu/giây và thời gian ở hệ trung bình 0,2 giây, ta kỳ vọng:

\[
L=100\cdot0.2=20.
\]

Điều này **không khẳng định phải dùng đúng 20 OS thread**: request có thể được điều phối bởi async, nhiều process hoặc chia giai đoạn; số đang trong hệ khác số đang chiếm CPU.

### 23.3. Vì sao tải quá cao làm thời gian chờ tăng?

Khi tốc độ yêu cầu đến gần hoặc vượt khả năng phục vụ bền vững, **hàng đợi tăng**. Nếu không giới hạn backlog, thời gian chờ có thể phình to dù CPU/process vẫn còn chạy.

Thêm worker đôi khi cải thiện throughput; nhưng nếu tất cả cùng tranh **một bảng CSDL bị khóa hoặc một API rate-limited**, thêm worker có thể làm cạnh tranh trầm trọng hơn.

### 23.4. Amdahl's Law

Nếu một phần chương trình phải thực hiện tuần tự, tốc độ tăng khi song song hóa có giới hạn. Trong mô hình đơn giản, với phần tuần tự \(s\) và \(p\) đơn vị xử lý:

\[
\mathrm{Speedup}(p)\le
\frac{1}{s+\frac{1-s}{p}}.
\]

Ví dụ nếu \(s=0.2\), khi \(p\to\infty\) thì speedup lý tưởng không vượt \(1/0.2=5\) theo mô hình này.

Hệ thức không tính mọi overhead giao tiếp, đồng bộ, cache và I/O, nên tốc độ thực có thể thấp hơn.

### 23.5. Những chỉ số nên theo dõi

Một worker service có thể quan sát:

- Số worker đang chạy.
- Số job chờ, đang chạy, lỗi và hoàn tất.
- Độ trễ queue và thời gian xử lý.
- CPU time, memory, số file descriptor/handle.
- Tỷ lệ timeout/retry.
- Số thread blocked, contention/lock wait nếu có công cụ.
- Thời gian graceful shutdown và số job chưa xử lý.

Đừng dựa vào một chỉ số **“CPU sử dụng thấp”** để kết luận hệ thống không có vấn đề; có thể nó đang **chờ CSDL, mạng, khóa hoặc queue**.

## 24. Case study: hệ thống chấm bài có nhiều worker

Một nền tảng học tập nhận bài làm từ học viên. Một bài chấm có thể cần:

1. Nhận yêu cầu và kiểm tra người nộp.
2. Lưu **ID lượt làm bài (attempt ID)**.
3. Đưa yêu cầu chấm vào hàng đợi.
4. Worker đọc bài, tính điểm.
5. Ghi kết quả vào CSDL.
6. Thông báo/cho client tra cứu kết quả.

Những bước này có thể do **nhiều process/thread/task** thực hiện. Ví dụ một web server xử lý HTTP, một broker giữ hàng đợi và một số worker process tính điểm.

### 24.1. Kiến trúc minh họa

~~~text
                  Người học
                     |
                     v
               HTTP API server
                     |
          xác thực, tạo attempt_id
                     |
                     v
             Database / outbox
                     |
                     v
                 Job Queue
                /    |     \
               v     v      v
          Worker 1 Worker 2 Worker 3
               \     |      /
                \    |     /
                     v
             Results Database
                     |
                     v
                Status API
                     |
                     v
                  Người học
~~~

Đây là một kiến trúc khái niệm. Với ứng dụng nhỏ, việc chấm điểm có thể chạy trong cùng tiến trình API; chỉ nên thêm queue và worker process khi **quy mô, thời gian xử lý hoặc tính cách ly** tạo đủ lợi ích.

### 24.2. Trạng thái của một job khác trạng thái OS

Đối với ứng dụng chấm bài, ta có thể định nghĩa:

~~~text
CREATED -> QUEUED -> PROCESSING -> COMPLETED
                       |
                       +-------> RETRY_PENDING -> QUEUED
                       |
                       +-------> FAILED_FINAL
                       |
                       +-------> CANCELLATION_REQUESTED
~~~

Đây là **state machine nghiệp vụ** của một job, không phải trạng thái process kernel.

Một worker process có thể đang **Running trên CPU** trong lúc job ở `PROCESSING`; hoặc worker đang **Waiting I/O** trong khi job vẫn được ghi là `PROCESSING` trong CSDL.

### 24.3. Trạng thái job phải có nguồn có thẩm quyền

Nếu lưu `status = "PROCESSING"` chỉ trong dictionary RAM của một worker, khi worker crash trạng thái ấy có thể mất. Với job cần phục hồi, cần một nơi lưu phù hợp (CSDL hoặc queue bền vững) và quy tắc **lease, ack, retry hoặc reconciliation**.

Không thể dựa vào mỗi **PID đang sống** để suy ra job còn tiến triển đúng.

### 24.4. Vì sao cần idempotency?

Giả sử worker đã tính và **commit kết quả** nhưng bị dừng trước khi gửi xác nhận hoàn tất cho broker. Broker có thể phát lại job:

~~~text
Worker P1 tính điểm
       |
       v
Commit result vào CSDL
       |
       X  process crash trước ack

Broker giao lại job
       |
       v
Worker P2 tính lại / đối soát
~~~

Nếu lần chạy lại **tự tạo một bản ghi kết quả thứ hai** hoặc tăng số lần nộp bài, hệ thống sai. Một thiết kế tốt có **attempt ID ổn định**, ràng buộc duy nhất và thao tác cập nhật theo điều kiện để xử lý job trùng an toàn.

Không nên chỉ kiểm tra “job chưa có trong RAM của worker” vì worker khác có RAM riêng.

### 24.5. Bảo vệ khóa nghiệp vụ

Ví dụ một bảng logic:

~~~sql
CREATE TABLE grading_results (
    attempt_id VARCHAR(100) PRIMARY KEY,
    learner_id VARCHAR(100) NOT NULL,
    score INTEGER NOT NULL,
    graded_at TIMESTAMP NOT NULL
);
~~~

Schema chỉ minh họa **khóa duy nhất theo attempt ID**. Trong hệ thống thật cần thêm các bảng/khóa ngoại, chính sách quyền, giới hạn điểm, transaction và quy tắc phiên bản kết quả.

### 24.6. Khi shutdown worker giữa chừng

Một chu trình dừng phù hợp có thể:

1. Không nhận job mới.
2. Cho job đang xử lý kết thúc tới deadline.
3. Commit những kết quả đã hoàn thành.
4. Ack/đánh dấu job đã hoàn tất **theo cơ chế queue**.
5. Trả lại hoặc để job chưa hoàn tất được giao lại.
6. Đóng kết nối và thoát.

Nếu worker bị **force kill**, không nên trông chờ bước cleanup nào cũng được chạy. Broker/CSDL phải đủ thông tin để **phát hiện lease hết hạn và tái giao việc**, nếu hợp đồng bảo đảm điều đó.

### 24.7. Phân biệt timeout API với trạng thái job

Người học gọi API chấm bài và chờ 3 giây. Nếu API trả timeout nhưng job còn chạy trong queue, không được báo **“bài làm chắc chắn chưa được nhận”**. Thiết kế có thể trả **attempt ID** ngay khi nhận hợp lệ, và endpoint:

~~~text
GET /attempts/{attempt_id}
~~~

để client tra cứu trạng thái. Lựa chọn HTTP status cụ thể phụ thuộc hợp đồng API; điểm cốt lõi là không gộp **request timeout** với **job failed**.

### 24.8. Bất biến cần kiểm thử

Ví dụ:

- Mỗi `attempt_id` thuộc về đúng thực thể người học theo quy tắc.
- Một attempt không tạo **hai kết quả cuối cùng mâu thuẫn**.
- Worker chỉ chấm **đáp án đúng được lấy từ nguồn đáng tin**.
- Job được gửi lại không làm tăng điểm, số lần làm hoặc phí ngoài ý muốn.
- Khi đã báo `COMPLETED`, dữ liệu kết quả phải truy cập được theo hợp đồng.
- Job `FAILED_FINAL` cần có lý do đủ để chẩn đoán, không chứa thông tin nhạy cảm lộ cho người học.

### 24.9. Process lifecycle liên quan ở đâu?

- **Create process:** service manager khởi động worker.
- **Ready:** worker có thể chờ scheduler cấp CPU.
- **Blocked:** worker chờ message broker hoặc CSDL.
- **Running:** worker parse và tính điểm.
- **Exit:** worker kết thúc theo yêu cầu hoặc crash.
- **Supervisor:** theo dõi và quyết định restart.

Nhiều khái niệm OS cùng ảnh hưởng đến **một yêu cầu nghiệp vụ đơn giản**.

## 25. Quan sát và gỡ lỗi vòng đời thực thi

Khi một chương trình “treo”, điều đầu tiên là xác định **thực thể nào đang ở trạng thái nào**.

### 25.1. Những câu hỏi chẩn đoán

1. Process có tồn tại không? Đúng process hay một PID đã được tái sử dụng?
2. Nó đã hoàn thành khởi tạo và **ready** chưa?
3. Có bao nhiêu thread?
4. Thread đang chạy CPU, chờ I/O, chờ lock hay chờ queue?
5. CPU có bão hòa không?
6. Bộ nhớ, descriptor/handle có vượt giới hạn không?
7. Có nhiều child chưa được thu hồi, hoặc worker liên tục restart không?
8. Có giao dịch CSDL, socket hoặc lock nào đang giữ/chờ quá lâu?
9. Deadline đã hết, nhưng có thao tác bên ngoài nào **có thể đã commit** chưa?

### 25.2. Công cụ thường dùng

Tùy hệ điều hành:

- Linux/Unix-like: các công cụ như `ps`, `top`, `htop`, `pidstat`, `strace`, `lsof`, debugger, profiler theo môi trường được hỗ trợ.
- Windows: Task Manager, Resource Monitor, Process Explorer, Performance Monitor và các công cụ gỡ lỗi phù hợp.
- Trong ứng dụng: thread dump, trace, log có request ID, metric queue, connection pool, trạng thái task.

Không công cụ nào **tự động giải thích ý nghĩa nghiệp vụ**. CPU thấp có thể do đang chờ I/O; CPU cao có thể do vòng lặp busy wait; trạng thái thread trong OS có thể không đủ để biết **job nào bị mắc kẹt**.

### 25.3. Log có tương quan

Một log sự kiện có thể ghi:

~~~json
{
  "event": "grading_started",
  "attempt_id": "attempt-482",
  "worker_id": "grading-worker-2",
  "pid": 3142,
  "request_id": "req-812"
}
~~~

Các giá trị là ví dụ giả định. `attempt_id` là định danh nghiệp vụ có thể bền vững, còn PID là metadata **ngắn hạn** của môi trường thực thi.

Không nên log **mật khẩu, access token, toàn bộ bài làm riêng tư** hoặc bí mật để đổi lấy dễ chẩn đoán. Giới hạn thông tin theo nhu cầu vận hành và quyền truy cập.

### 25.4. Thread dump và stack trace

Một thread dump có thể cho thấy:

~~~text
Thread-1: đang chờ Lock A
Thread-2: đang chờ Lock B
Thread-3: đang đọc socket
~~~

Cần kết hợp với **chủ sở hữu lock**, chuỗi lời gọi và lịch sử trạng thái để xác định deadlock hay chờ có chủ đích. Một ảnh chụp tại một thời điểm không tự chứng minh một tác vụ **sẽ không bao giờ tiến triển**.

### 25.5. Dữ liệu đo cần gắn với thời gian

Nếu cần phân tích hiện tượng tăng RAM, mở quá nhiều socket hoặc worker không kết thúc, hãy quan sát **chuỗi thời gian**:

- Mức cơ sở khi khởi động.
- Số request/job.
- Số thread/process đang sống.
- Mức bộ nhớ/descriptor.
- Khi nào bắt đầu shutdown.
- Bao nhiêu giây sau shutdown còn tài nguyên.

Một snapshot duy nhất có thể bỏ sót xu hướng tích lũy tài nguyên.

## 26. Kiểm thử vòng đời: không chỉ kiểm thử hàm tính toán

Unit test của hàm tính điểm không đủ chứng minh một worker process có thể khởi động, hủy và khôi phục đúng.

### 26.1. Kiểm thử process con và mã thoát

~~~python
import subprocess
import sys


def run_child_and_get_status() -> int:
    result = subprocess.run(
        [sys.executable, "-c", "import sys; sys.exit(3)"],
        timeout=5,
        check=False,
    )
    return result.returncode


assert run_child_and_get_status() == 3
~~~

Ca này xác minh parent có thể **nhận mã thoát** theo API. Nó không kiểm tra tất cả tín hiệu, crash hay giới hạn tài nguyên.

### 26.2. Kiểm thử thread đã hoàn thành

~~~python
import threading

flag = threading.Event()


def mark_done() -> None:
    flag.set()


thread = threading.Thread(target=mark_done)
thread.start()
thread.join(timeout=2)

assert not thread.is_alive()
assert flag.is_set()
~~~

`join(timeout)` không có nghĩa chắc chắn thread đã xong; vì thế phải **kiểm tra trạng thái sau đợi**.

### 26.3. Kiểm thử deadline

Khi kiểm thử timeout:

- Dùng deadline có giới hạn rõ.
- Không tạo vòng chờ vô hạn trong test.
- Dọn child/worker còn sống theo hợp đồng.
- Tách **timeout của thao tác** khỏi **timeout của chính bộ kiểm thử**.
- Tránh phụ thuộc tuyệt đối vào lịch CPU và các mốc mili-giây quá sát.

Một test mong thread luôn hoàn thành trong đúng 1 ms có thể bị **flaky** do scheduling và tải hệ thống dù code đúng.

### 26.4. Kiểm thử race condition

Chỉ chạy hai thread một lần chưa đủ xác nhận không có race. Cần:

- Xác định bất biến dữ liệu.
- Tạo nhiều lịch xen kẽ trong kiểm thử thích hợp.
- Dùng stress test và công cụ phát hiện data race nếu môi trường hỗ trợ.
- Có **đồng bộ/transaction đúng về mặt thiết kế** thay vì trông cậy vào xác suất thử trúng lỗi.

Một stress test qua 10.000 lần **không chứng minh** tính đúng cho mọi lịch thực thi.

### 26.5. Kiểm thử graceful shutdown

Ví dụ một worker đang thực hiện job khi nhận yêu cầu dừng:

~~~text
T0: worker đang PROCESSING job A
T1: yêu cầu shutdown
T2: worker ngừng nhận job mới
T3: job A hoàn thành và commit
T4: worker ack và đóng kết nối
T5: process exit
~~~

Phải kiểm tra **trạng thái job A và những job chờ** sau shutdown. Nếu worker chết tại T3 trước khi ack, **job A có thể được giao lại**, nên việc xử lý trùng cũng phải được kiểm thử.

### 26.6. Test phân lớp

| Mức kiểm thử | Điều có thể kiểm tra | Điều không tự chứng minh |
| --- | --- | --- |
| Unit test | Hàm tính điểm, chuyển trạng thái job | Process shutdown, I/O thực |
| Integration test | Queue, CSDL, transaction, worker | Mọi sự cố hạ tầng có thể có |
| Concurrency test | Race ở một tập lịch thử | Mọi lịch xen kẽ |
| Fault injection | Crash, timeout, mất kết nối mô phỏng | Tất cả kiểu lỗi của thế giới thực |
| End-to-end test | Từ API tới kết quả người học | Bảo đảm hình thức vô hạn đầu vào |

Mỗi mức đóng góp một loại bằng chứng về **tính đúng và khả năng phục hồi**.

## 27. Những hiểu lầm phổ biến

| Nhận định sai | Vì sao sai | Diễn giải đúng hơn |
| --- | --- | --- |
| “Chương trình và tiến trình là một.” | Một file có thể chạy nhiều lần hoặc chưa chạy. | Program là mô tả; process là thực thể đang được OS quản lý khi thực thi. |
| “Một ứng dụng có đúng một PID.” | Ứng dụng có thể tạo nhiều process. | Định nghĩa ranh giới ứng dụng khác ranh giới process. |
| “Có PID là đang chạy CPU.” | Process/thread có thể Ready, Waiting, Stopped... | Quan sát trạng thái lập lịch. |
| “Waiting và Ready giống nhau.” | Ready đủ điều kiện chạy; Waiting còn đợi sự kiện. | Phân biệt nguyên nhân chưa được chạy. |
| “I/O blocking làm mọi process trên máy dừng.” | Thường chỉ thread chờ bị blocked. | OS lập lịch công việc khác. |
| “Context switch là chép toàn bộ RAM.” | Chủ yếu bảo toàn/khôi phục ngữ cảnh CPU và cấu hình cần thiết. | Bộ nhớ process không phải bị sao chép mỗi lần đổi CPU. |
| “System call luôn là context switch.” | Chuyển user/kernel không nhất thiết đổi thread. | Phân biệt chuyển đặc quyền và đổi thực thể. |
| “Thread luôn chạy song song.” | Trên một lõi có thể chỉ xen kẽ; runtime còn có giới hạn. | Concurrency khác parallelism. |
| “Thread có biến local nên không thể có race.” | Các biến local có thể tham chiếu cùng object heap. | Xác định tài nguyên thực sự được chia sẻ. |
| “GIL luôn đảm bảo dữ liệu Python thread-safe.” | GIL không thay thế hợp đồng đồng bộ; runtime có biến thể. | Dùng lock/queue/atomic theo yêu cầu. |
| “Nhiều thread luôn nhanh hơn.” | Context switch, contention, bộ nhớ và GIL có thể giới hạn. | Đo theo CPU-bound/I/O-bound và workload. |
| “`join(timeout)` sẽ dừng thread sau timeout.” | Nó chỉ đợi giới hạn, thread có thể vẫn chạy. | Kiểm tra trạng thái và dùng cooperative cancellation. |
| “Thread daemon luôn được cleanup đúng.” | Có thể bị dừng đột ngột khi interpreter kết thúc. | Dùng shutdown và join có kế hoạch. |
| “Async task là OS thread.” | Coroutine được runtime/event loop điều phối. | Phân biệt ba cấp task/thread/process. |
| “`fork` luôn chép ngay toàn bộ RAM.” | Nhiều OS dùng COW. | Phân biệt bản sao logic với tối ưu vật lý. |
| “`exec` luôn tạo process mới.” | POSIX `exec` thay ảnh chương trình trong process hiện tại khi thành công. | Phân biệt fork và exec. |
| “Parent chết thì mọi child chết theo.” | Orphan có thể tiếp tục theo cơ chế OS. | Cần quản lý nhóm process/supervisor. |
| “Orphan và zombie giống nhau.” | Orphan còn sống, zombie đã exit chưa được reaped. | Xét trạng thái và quan hệ cha–con. |
| “Exit của child luôn tự xóa mọi thông tin.” | Trên POSIX có thể chờ parent lấy status. | Chờ/reap con theo API. |
| “SIGTERM và SIGKILL đều dọn dẹp như nhau.” | SIGKILL không cho chương trình xử lý theo cách thông thường trên POSIX. | Phân biệt graceful và forceful termination. |
| “Dừng process tự rollback mọi giao dịch mạng.” | Remote server có thể đã commit. | Idempotency và đối soát. |
| “Một mutex trong web worker đủ bảo vệ CSDL.” | Các worker có thể là process/máy khác nhau. | Bảo vệ bất biến tại nguồn có thẩm quyền. |
| “CPU thấp nghĩa là dịch vụ khỏe.” | Có thể blocked do DB, lock hoặc queue. | Theo dõi latency, backlog và tình trạng phụ thuộc. |
| “Container là process.” | Container là cơ chế đóng gói/cách ly, có thể chứa nhiều process. | Phân biệt container lifecycle với process tree. |

### 27.1. Phương pháp kiểm tra một khẳng định

Khi nghe “worker này đang chạy”, hãy hỏi:

1. “Đang chạy” là **OS thread thực sự đang chiếm CPU** hay chỉ **job đã được gán**?
2. Process đã **khởi tạo xong và ready** chưa?
3. Task có đang **chờ I/O hoặc lock** không?
4. Bất biến nào bảo đảm kết quả **không trùng** khi retry?
5. Nếu tiến trình dừng ngay bây giờ, **tài nguyên và dữ liệu nào còn**?

Trả lời được các câu hỏi ấy thường quan trọng hơn việc chỉ nhớ tên năm trạng thái.

## 28. Bài tập thực hành có hướng dẫn giải

### Bài 1 — Chương trình hay tiến trình?

**Đề:** Một file `grade.py` nằm trên đĩa. Hai terminal chạy file bằng Python ở hai thời điểm chồng lấn. Có bao nhiêu chương trình và bao nhiêu tiến trình?

**Gợi ý giải:** có **một nội dung chương trình/script** được sử dụng, nhưng có thể có **hai tiến trình Python đang thực thi** script đó. Mỗi tiến trình có ngữ cảnh và PID riêng theo OS.

### Bài 2 — Một tab và nhiều process

**Đề:** Một trình duyệt mở một cửa sổ nhưng hệ điều hành hiển thị nhiều PID có liên quan. Đây có phải lỗi?

**Gợi ý giải:** không nhất thiết. Ứng dụng có thể dùng nhiều process để cách ly chức năng, sandbox hoặc tổ chức công việc. Số cửa sổ không bắt buộc bằng số process.

### Bài 3 — Ready và Waiting

**Đề:** Thread T đã có tất cả dữ liệu nhưng đang chờ scheduler cấp CPU. T ở trạng thái nào của mô hình năm trạng thái? Nếu nó đang chờ socket có dữ liệu thì sao?

**Gợi ý giải:** trường hợp đầu là **Ready**, trường hợp sau là **Waiting/Blocked** nếu API blocking khiến thread thực sự chờ sự kiện.

### Bài 4 — Thao tác I/O hoàn tất

**Đề:** Một thread đang Waiting do đọc tệp. Khi dữ liệu sẵn sàng, nó có lập tức Running không?

**Gợi ý giải:** không bắt buộc. Trong mô hình năm trạng thái, nó trở về **Ready**, rồi scheduler cấp CPU trước khi thực thi tiếp.

### Bài 5 — Preemption

**Đề:** Thread đang chạy bị hết time slice và chưa hoàn tất. Nó chuyển trạng thái nào?

**Gợi ý giải:** thông thường **Running → Ready**. Context CPU được giữ theo cơ chế OS để có thể tiếp tục từ chỗ thích hợp.

### Bài 6 — FCFS

**Đề:** A, B, C cùng đến lúc 0, CPU burst lần lượt 8, 3, 1. FCFS chạy A–B–C có thời gian chờ trung bình bao nhiêu?

**Gợi ý giải:** waiting time là 0, 8, 11; trung bình \((0+8+11)/3=19/3\).

### Bài 7 — SJF

**Đề:** Với ba công việc ở bài 6 và burst biết trước, nếu chạy C–B–A, waiting time trung bình là bao nhiêu?

**Gợi ý giải:** 0, 1, 4; trung bình \(5/3\). Lợi ích dựa trên giả thiết đã biết burst và các công việc cùng có mặt lúc đầu.

### Bài 8 — Round Robin

**Đề:** Với A=8, B=3, C=1 và quantum 2, thứ tự bắt đầu là A–B–C. C kết thúc lúc nào?

**Gợi ý giải:** A chạy 0–2, B chạy 2–4, C chạy 4–5 nên C kết thúc tại thời điểm 5, nếu bỏ qua overhead và không có I/O.

### Bài 9 — Thread và process chia sẻ RAM

**Đề:** Hai thread cùng giữ tham chiếu đến một dictionary. Một thread sửa `dict["count"]`. Thread kia có thể thấy thay đổi không? Hai process độc lập thì sao?

**Gợi ý giải:** hai thread cùng process có thể quan sát thay đổi của object chung, với đồng bộ thích hợp để bảo đảm tính đúng; hai process độc lập không tự chia sẻ dictionary RAM chỉ vì cùng tên biến.

### Bài 10 — Context switch

**Đề:** Vì sao đổi từ T1 sang T2 không cần sao chép toàn bộ heap của T1 vào một bộ nhớ khác?

**Gợi ý giải:** hệ thống bảo toàn/khôi phục **ngữ cảnh CPU và cấu hình** cần thiết; dữ liệu trong không gian địa chỉ của T1 vẫn được OS quản lý. Không có lý do sao chép toàn heap mỗi lần đổi thread.

### Bài 11 — System call khác context switch

**Đề:** Thread gọi một system call rồi quay về user mode mà không chạy thread khác. Đã có chuyển đặc quyền chưa? Đã có context switch giữa thread chưa?

**Gợi ý giải:** có chuyển **user/kernel privilege context** theo cơ chế syscall; không nhất thiết có **thread context switch**.

### Bài 12 — `fork` và `exec`

**Đề:** Trong mô hình POSIX kinh điển, `fork` và `exec` có khác nhau thế nào?

**Gợi ý giải:** `fork` tạo process con; `exec` thay ảnh chương trình đang chạy trong process gọi khi thành công. Nhiều shell dùng mô hình tạo child rồi child exec chương trình đích.

### Bài 13 — Zombie hay orphan?

**Đề:** Child đã exit nhưng parent chưa `wait`. Child thuộc dạng nào trong thuật ngữ POSIX thường gặp? Nếu parent exit trong khi child còn chạy thì sao?

**Gợi ý giải:** child đã exit nhưng chưa được thu hồi status là **zombie**. Child còn chạy sau khi cha kết thúc là **orphan** theo cách gọi thông thường và có thể được reparent.

### Bài 14 — `join(timeout)`

**Đề:** `t.join(timeout=1)` trả về sau một giây. Có thể khẳng định `t` đã dừng không?

**Gợi ý giải:** không. Cần kiểm tra `t.is_alive()` hoặc cơ chế nhận kết quả thích hợp; `join` với timeout không tự giết thread.

### Bài 15 — Thread daemon

**Đề:** Vì sao một thread nền có nhiệm vụ ghi kết quả CSDL không nên chỉ dựa vào thuộc tính daemon để bảo đảm hoàn tất?

**Gợi ý giải:** daemon thread có thể bị dừng mà không chạy đủ cleanup khi interpreter kết thúc. Cần hợp đồng shutdown, quản lý transaction và xác nhận commit/đối soát.

### Bài 16 — Race condition

**Đề:** T1 và T2 cùng đọc count=0, đều tính 1 rồi ghi 1. Đây là lỗi gì?

**Gợi ý giải:** **lost update** do hai thao tác đọc–sửa–ghi xen kẽ không được đồng bộ. Dùng khóa hoặc phép cập nhật nguyên tử ở đúng ranh giới chia sẻ.

### Bài 17 — Deadlock

**Đề:** T1 giữ lock A đợi B; T2 giữ B đợi A. Đó là loại lỗi tiến triển nào?

**Gợi ý giải:** **deadlock** do chu trình chờ tài nguyên. Có thể ngăn trường hợp này bằng quy tắc **lấy A trước B** ở mọi code cần cả hai.

### Bài 18 — Starvation và livelock

**Đề:** Một thread ưu tiên thấp không bao giờ được chọn dù thread khác chạy liên tục. Một cặp thread khác liên tục nhường nhau nhưng không hoàn thành. Gọi hai tình huống là gì?

**Gợi ý giải:** trường hợp thứ nhất là **starvation**; thứ hai có thể là **livelock**. Cả hai khác với deadlock bị chờ chu trình không hoạt động.

### Bài 19 — Semaphore

**Đề:** Một semaphore có 3 permit giúp tối đa bao nhiêu tác vụ cùng vào vùng được giới hạn, giả sử mỗi tác vụ phải lấy một permit và trả khi rời?

**Gợi ý giải:** tối đa 3. Nó **không tự bảo đảm** ba tác vụ cùng sửa một bộ đếm sẽ không race; cần cơ chế đồng bộ dữ liệu riêng.

### Bài 20 — Async và CPU-bound

**Đề:** Một coroutine dùng `async def` nhưng vòng lặp tính toán kéo dài không có `await`. Nó có tự chạy song song với coroutine khác không?

**Gợi ý giải:** không. Trong event loop đơn luồng, nó có thể chặn tiến triển của các coroutine khác. Cần nhường điều khiển hoặc offload công việc CPU-bound khi phù hợp.

### Bài 21 — Readiness

**Đề:** Một web process đã khởi tạo PID nhưng chưa nạp cấu hình và chưa mở endpoint. Nên báo ready chưa?

**Gợi ý giải:** chưa, nếu nó chưa đáp ứng tiêu chí đủ để phục vụ yêu cầu. **Liveness** và **readiness** là hai khái niệm vận hành khác nhau.

### Bài 22 — Shutdown có kiểm soát

**Đề:** Khi nhận yêu cầu dừng, worker đang xử lý một job quan trọng nên làm những gì?

**Gợi ý giải:** ngừng nhận việc mới, hoàn thành hoặc bàn giao việc đang xử lý theo deadline, commit/ack theo hợp đồng, dọn tài nguyên, rồi exit. Nếu bị cưỡng bức dừng phải có cơ chế **retry/idempotency** từ bên ngoài.

### Bài 23 — Process chết giữa commit và ack

**Đề:** Worker đã commit điểm nhưng chết trước khi ack queue. Broker giao lại job. Rủi ro nào xuất hiện?

**Gợi ý giải:** có thể ghi điểm hai lần hoặc tăng số lượt làm bài sai. Cần attempt ID và ràng buộc/đối soát **idempotent**; không chỉ kiểm tra RAM của worker mới.

### Bài 24 — Địa chỉ ảo

**Đề:** Process A và B cùng có địa chỉ ảo `0x1000`. Có chắc chúng dùng cùng trang RAM không?

**Gợi ý giải:** không. Không gian địa chỉ ảo thường riêng; chỉ khi được cấu hình shared memory phù hợp mới có thể cùng ánh xạ một vùng.

### Bài 25 — Little's Law

**Đề:** Một dịch vụ ổn định xử lý trung bình 50 request/giây; mỗi request có thời gian trong hệ trung bình 0,4 giây. Số request trung bình trong hệ là bao nhiêu?

**Gợi ý giải:** \(L=\lambda W=50\cdot0.4=20\). Không suy ra dịch vụ bắt buộc có 20 OS thread.

### Bài 26 — Amdahl

**Đề:** Nếu 10% workload không thể song song hóa, speedup lý tưởng tối đa khi số bộ xử lý tiến tới vô hạn là bao nhiêu?

**Gợi ý giải:** với \(s=0.1\), giới hạn \(1/s=10\), theo mô hình Amdahl đơn giản, chưa tính overhead.

### Bài 27 — Process đang chờ hay CPU bận?

**Đề:** CPU của web server chỉ dùng 5% nhưng request mất vài giây. Có nên kết luận do thuật toán tính điểm chậm?

**Gợi ý giải:** chưa. Có thể đang chờ CSDL, network, lock, queue hoặc giới hạn kết nối. Cần đo CPU time, wall time, trạng thái chờ và phụ thuộc ngoài.

### Bài 28 — Sự khác biệt giữa ba vòng đời

**Đề:** Một API request kết thúc, nhưng worker process còn chạy và thread phục vụ đã sẵn sàng nhận việc mới. Điều này có mâu thuẫn không?

**Gợi ý giải:** không. **Vòng đời request** kết thúc trong khi **vòng đời process và thread** vẫn tiếp diễn. Mỗi lớp có trạng thái và điều kiện kết thúc khác nhau.

## 29. Quy trình suy luận về một lỗi vòng đời

Khi nhận báo cáo “ứng dụng bị treo”, “task chạy hai lần” hoặc “process không tắt”, có thể dùng các bước sau:

**Bước 1 — Xác định đúng thực thể.** Đây là file chương trình, process, thread, async task hay job trong queue?

**Bước 2 — Xác định trạng thái.** Nó đang Running, Ready, Waiting, đã Exit, hay chỉ mang trạng thái logic `PROCESSING` trong CSDL?

**Bước 3 — Xác định nguồn chờ.** CPU, I/O, lock, condition, network, database hay queue?

**Bước 4 — Xác định quyền sở hữu.** Ai tạo thực thể, ai phải `join/wait/reap`, ai đóng resource?

**Bước 5 — Vẽ các phụ thuộc.** Thread nào giữ khóa nào, job nào chờ response nào, service nào gọi service nào?

**Bước 6 — Xem ranh giới chia sẻ.** Các thread có cùng RAM, các process có chung CSDL, có shared memory hoặc IPC không?

**Bước 7 — Phân biệt các mốc hoàn thành.** “Đã gửi”, “đã nhận”, “đã commit”, “đã ack” và “đã trả phản hồi” khác nhau thế nào?

**Bước 8 — Xác định deadline và khả năng hủy.** Nếu hết hạn thì ai dừng, ai vẫn có thể đang thực hiện, cần đối soát gì?

**Bước 9 — Đo bằng công cụ phù hợp.** CPU, memory, process tree, thread dump, lock wait, queue backlog, trace ID.

**Bước 10 — Kiểm tra lại bất biến bằng test.** Thử restart, timeout, crash và concurrency; không chỉ kiểm thử kết quả khi mọi thứ thuận lợi.

Quy trình này áp dụng với cả script chạy một lần lẫn service xử lý yêu cầu từ nhiều người học.

## 30. Checklist chương trình – tiến trình – luồng

~~~text
[ ] Tôi phân biệt tệp chương trình với tiến trình đang thực thi.
[ ] Tôi không giả định một ứng dụng là đúng một process.
[ ] Tôi biết process nào sở hữu không gian địa chỉ và tài nguyên.
[ ] Tôi biết thread nào có PC/stack riêng, dữ liệu nào được chia sẻ.
[ ] Tôi phân biệt biến cục bộ với object mutable dùng chung.
[ ] Tôi hiểu New, Ready, Running, Waiting, Terminated.
[ ] Tôi không nhầm Waiting với Ready hay đang chiếm CPU.
[ ] Tôi biết thế nào là preemption và context switch.
[ ] Tôi phân biệt system call với context switch.
[ ] Tôi hiểu scheduler có nhiều mục tiêu/tradeoff.
[ ] Tôi phân biệt concurrency với parallelism.
[ ] Tôi phân loại được việc CPU-bound và I/O-bound.
[ ] Tôi không coi async task là OS thread.
[ ] Tôi không giả định GIL giúp mọi dữ liệu an toàn đa luồng.
[ ] Tôi có cơ chế khóa/queue/transaction ở đúng nơi chia sẻ.
[ ] Tôi nhận diện deadlock, starvation, livelock và priority inversion.
[ ] Tôi biết IPC nào thích hợp và hợp đồng dữ liệu qua IPC.
[ ] Tôi có giới hạn queue, worker, timeout và backpressure.
[ ] Tôi biết ai khởi tạo, ai chờ và thu hồi child process.
[ ] Tôi phân biệt zombie, orphan và process đang chạy.
[ ] Tôi kiểm tra mã thoát, không chỉ PID từng tồn tại.
[ ] Tôi biết join(timeout) không tự giết thread.
[ ] Tôi có tín hiệu dừng hợp tác và deadline shutdown.
[ ] Tôi không trông chờ finally chạy sau mọi force kill.
[ ] Tôi phân biệt liveness với readiness của dịch vụ.
[ ] Tôi biết job được ack/commit theo hợp đồng như thế nào.
[ ] Tôi có idempotency khi queue hoặc client có thể gửi lại.
[ ] Tôi không dùng mutex cục bộ thay cho ràng buộc CSDL.
[ ] Tôi theo dõi thread/process/queue và nguyên nhân chờ.
[ ] Tôi kiểm thử cả restart, shutdown, crash và concurrency.
~~~

**Kết luận:** **Chương trình** mô tả công việc cần thực hiện; **tiến trình** cung cấp một thực thể được hệ điều hành quản lý cùng không gian địa chỉ và tài nguyên; **luồng** là dòng điều khiển thực thi với ngữ cảnh riêng, có thể chia sẻ dữ liệu và tài nguyên trong tiến trình. Hệ điều hành điều phối những thực thể ấy qua **tạo, sẵn sàng, chạy, chờ, đánh thức và kết thúc**, đồng thời bảo vệ bộ nhớ, cấp quyền và tổ chức giao tiếp giữa các phần mềm.

Nhìn sâu hơn, một ứng dụng thật còn có **vòng đời yêu cầu, job, giao dịch và dịch vụ**, không trùng hoàn toàn với vòng đời process/thread. Khi nhiều công việc xen kẽ, tính đúng đòi hỏi **đồng bộ, quyền sở hữu tài nguyên, xử lý lỗi, hủy có giới hạn, thu hồi process con và bảo toàn trạng thái bền vững**. Hiểu đúng **thực thể nào đang tiến triển, trạng thái nào đang được chia sẻ và ai chịu trách nhiệm kết thúc công việc** là nền tảng để xây dựng chương trình vận hành ổn định trên hệ điều hành, mạng và cơ sở dữ liệu.

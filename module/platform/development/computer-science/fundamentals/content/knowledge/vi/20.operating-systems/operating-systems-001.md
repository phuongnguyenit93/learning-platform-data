# Hệ điều hành quản lý và trừu tượng hóa những tài nguyên nào

Khi bạn nhấn **Chạy** một chương trình, một số việc quan trọng xảy ra mà bản thân mã ứng dụng không trực tiếp thực hiện: hệ thống tạo hoặc khởi động một tiến trình, cấp một không gian địa chỉ, đặt các luồng lên CPU, cho phép đọc tệp, trao đổi dữ liệu qua mạng và thực thi quy tắc quyền truy cập. Nếu hai chương trình cùng muốn dùng CPU hoặc một thiết bị lưu trữ, cần có thành phần điều phối. Nếu một chương trình lỗi, hệ thống phải cố gắng bảo vệ những chương trình khác và dữ liệu được phép bảo vệ.

**Hệ điều hành (Operating System — OS)** là lớp phần mềm hệ thống cung cấp **các cơ chế và giao diện** để chương trình sử dụng phần cứng và những tài nguyên liên quan một cách được quản lý. OS không chỉ “giúp máy chạy”: nó **trừu tượng hóa** những chi tiết phức tạp thành các đối tượng dễ lập trình — như *tiến trình, luồng, không gian địa chỉ ảo, tệp, thư mục, socket, đồng hồ và định danh bảo mật* — đồng thời **phân phối, bảo vệ, theo dõi vòng đời** của những tài nguyên này.

Bài thuộc chương **Hệ điều hành** của module **COMPUTER_SCIENCE_FUNDAMENTALS**. Theo phạm vi module, người học xây dựng nền tảng khoa học máy tính từ tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp, rồi liên hệ những khái niệm đó với cách chương trình hoạt động trên hệ điều hành, mạng và cơ sở dữ liệu. Bài tập trung vào **OS quản lý cái gì, cung cấp abstraction nào, đặt giới hạn nào và có những bảo đảm gì**. Ví dụ sử dụng Python 3.10+ và một số lệnh Linux; khác biệt Windows/macOS sẽ được ghi rõ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tài nguyên vật lý**, **tài nguyên logic/trừu tượng**, **cơ chế** và **chính sách** trong hệ điều hành.
2. Mô tả trách nhiệm của OS với **CPU, tiến trình, luồng, bộ nhớ, lưu trữ, thiết bị I/O, mạng, đồng hồ, người dùng và quyền truy cập**.
3. Giải thích vì sao tiến trình có **không gian địa chỉ ảo riêng**, và vì sao kích thước địa chỉ ảo không đồng nghĩa với số byte RAM đang dùng.
4. Phân biệt **process** và **thread**, **đa nhiệm** với **song song**, **lập lịch CPU** với **phân phối giới hạn tài nguyên**.
5. Hiểu mối quan hệ giữa **đường dẫn, tệp, file descriptor/handle, page cache, quyền truy cập và dữ liệu bền vững**.
6. Mô tả luồng dữ liệu khi ứng dụng dùng **socket**, gọi API, dùng **pipe** hoặc yêu cầu thao tác I/O.
7. Phân biệt **system call, API thư viện, đặc quyền kernel và phần mềm userspace**; tránh coi mọi chức năng máy tính đều do kernel trực tiếp làm.
8. Giải thích các lớp **bảo vệ, kiểm soát quyền, quota, cgroup, namespace, container và virtual machine** ở mức nền tảng.
9. Chọn công cụ quan sát phù hợp khi gặp vấn đề **CPU cao, memory pressure, tệp không mở được, mạng timeout, hết chỗ lưu trữ hoặc thiếu quyền**.
10. Phân tích một yêu cầu thực tế từ chương trình tới kernel, thiết bị và ngược lại; nhận ra giới hạn của các bảo đảm như **thứ tự, an toàn, tính bền vững và độ trễ**.

## 2. Hình dung tổng thể: OS đứng giữa ứng dụng và tài nguyên

Một chương trình thường muốn gọi `read()`, `open()`, `send()` hoặc tạo một luồng mà không cần tự cài lại toàn bộ bộ điều khiển đĩa, bảng trang, trình lập lịch hay giao thức của phần cứng.

```mermaid
flowchart TB
    A["Ứng dụng: browser, Python, DB, game"] --> L["Thư viện / runtime / API hệ thống"]
    L --> K["Kernel và giao diện system call"]
    K --> C["Lập lịch CPU và quản lý tiến trình"]
    K --> M["Bộ nhớ ảo và quản lý trang"]
    K --> F["Hệ thống tệp và I/O"]
    K --> N["Ngăn xếp mạng và socket"]
    K --> S["Quyền truy cập, cô lập, giới hạn"]
    C --> H["CPU, RAM, SSD, NIC, thiết bị"]
    M --> H
    F --> H
    N --> H
    S --> H
```

**Sơ đồ là mô hình khái niệm**, không khẳng định tất cả thành phần nằm trong cùng một kernel hoặc mọi đường I/O luôn đi qua cùng một tuyến. Chẳng hạn một phần driver, file system, network stack hay service có thể nằm ở userspace trong một thiết kế OS khác; một số đường I/O chuyên dụng có thể bỏ qua cache hoặc hỗ trợ phần cứng trực tiếp theo cơ chế được bảo vệ.

### 2.1. Ba câu hỏi luôn phải phân biệt

| Câu hỏi | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Tài nguyên thật là gì?** | Có giới hạn vật lý hoặc do môi trường đặt ra | 8 lõi CPU, 16 GiB RAM, ổ SSD, NIC |
| **OS cung cấp abstraction gì?** | Đối tượng/giao diện chương trình được phép sử dụng | Process, virtual address, file, socket |
| **OS quyết định hoặc thực thi chính sách nào?** | Ai được dùng, dùng bao nhiêu, khi nào, ưu tiên gì | Scheduling, permission, quota, isolation |

Đừng nhầm “tệp” là một ổ đĩa vật lý hay “mỗi process có CPU” là mỗi process được sở hữu một CPU thật.

### 2.2. OS không tạo thêm tài nguyên vật lý vô hạn

Hệ điều hành có thể tạo **cảm giác** mỗi tiến trình có CPU và bộ nhớ riêng bằng cách lập lịch và ánh xạ tài nguyên. Nhưng nhiều chương trình vẫn phải **chia sẻ số lõi CPU hữu hạn**, **RAM hữu hạn**, băng thông đĩa/mạng hữu hạn. Khi tổng nhu cầu vượt khả năng, hệ thống cần hàng đợi, thu hồi, trì hoãn, giới hạn hoặc từ chối.

## 3. Cơ chế, chính sách và abstraction

Ba từ này thường xuất hiện cùng nhau nhưng không đồng nghĩa:

- **Abstraction (trừu tượng):** mô hình mà chương trình nhìn thấy, chẳng hạn “tệp là dãy byte có tên” hoặc “tiến trình là không gian thực thi được cô lập”.
- **Mechanism (cơ chế):** cách hệ thống thực hiện chức năng, chẳng hạn context switch, page table, interrupt, system call, quản lý handle.
- **Policy (chính sách):** quy tắc chọn khi có nhiều cách, chẳng hạn nên chạy luồng nào tiếp theo, ưu tiên tiến trình nào, giới hạn bao nhiêu bộ nhớ.

Ví dụ: CPU chỉ có một lõi nhưng có ba process sẵn sàng chạy. **Abstraction** của mỗi process là chương trình có luồng thực thi riêng; **cơ chế** gồm interrupt timer và context switching; **chính sách** xác định luồng nào được CPU tiếp theo và trong bao lâu.

### 3.1. Một bảng ánh xạ tài nguyên

| Tài nguyên/vấn đề | Abstraction thường gặp | Cơ chế/chính sách OS |
| --- | --- | --- |
| CPU | Process, thread | Scheduler, context switch, priority |
| RAM | Virtual address space, mapping | Page table, page fault, reclaim, protection |
| SSD/HDD | File, directory, filesystem | Block I/O, caching, journaling theo FS |
| Bàn phím/chuột/GPU/USB | Device interface, driver, event | Interrupt, driver, DMA, permissions |
| NIC và kết nối | Socket, IP endpoint | Network stack, routing, buffers |
| Thời gian | Clock, timer, sleep | Timer interrupt, clock source, scheduler |
| Giao tiếp giữa process | Pipe, socket, shared memory | IPC, buffering, synchronization |
| Người dùng và tiến trình | Identity, permissions, credentials | Access control, privilege boundaries |
| Nhiều nhóm ứng dụng | Quota, namespace, resource group | Accounting, throttling, limit, isolation |

Các abstraction thường do **kernel kết hợp thư viện/runtime/service** cung cấp. Ví dụ giao thức HTTP thông thường ở tầng ứng dụng; kernel thường cung cấp socket/transport ở tầng thấp hơn, chứ không hiểu mọi chi tiết HTTP nghiệp vụ.

## 4. Phần cứng, firmware, kernel và userspace

Để một ứng dụng chạy, có nhiều lớp phần mềm:

```text
Người dùng / ứng dụng
        |
Runtime và thư viện (Python, libc, Win32 API...)
        |
================ RANH GIỚI ĐẶC QUYỀN ================
        |
Kernel: scheduling / memory / files / network / security
        |
Driver và giao diện thiết bị / CPU / MMU / controller
        |
Phần cứng: lõi CPU, RAM, SSD, NIC, thiết bị ngoại vi
```

**Firmware** (chẳng hạn UEFI hoặc firmware thiết bị) có vai trò khởi tạo và hỗ trợ phần cứng ở những giai đoạn khác nhau. **Bootloader** giúp nạp hệ thống theo thiết kế máy. **Kernel** là thành phần cốt lõi chạy với đặc quyền để quản lý tài nguyên và thực thi các biên bảo vệ.

### 4.1. Kernel mode và user mode

CPU hiện đại thường cung cấp những **mức đặc quyền** hoặc cơ chế bảo vệ phần cứng:

- Mã kernel được phép thực hiện những thao tác đặc quyền theo kiến trúc.
- Mã ứng dụng thông thường chạy ở **user mode** với khả năng bị giới hạn.
- Khi cần thao tác có kiểm soát, ứng dụng gọi **system call**, chuyển qua ranh giới được kiểm soát tới kernel.

Nhờ đó một ứng dụng không được tự do sửa bảng trang của mọi tiến trình, điều khiển đĩa của người khác hoặc phá mọi cơ chế kiểm soát truy cập chỉ bằng một phép gán trong mã.

### 4.2. Kernel không bằng toàn bộ OS

Nhiều chức năng mà người dùng gọi là “hệ điều hành” nằm ở **userspace**: công cụ dòng lệnh, màn hình đăng nhập, shell, trình quản lý dịch vụ, desktop, thư viện hệ thống và các daemon. Hệ thống có thể có kernel đang chạy mà không có giao diện đồ họa.

Với mục tiêu học về **quản lý tài nguyên**, ta sẽ nói rõ khi nào một khả năng do **kernel** thực hiện và khi nào do **dịch vụ hoặc thư viện trên OS** cung cấp.

## 5. CPU: OS chia thời gian tính toán như thế nào?

CPU thực thi lệnh máy, nhưng chương trình không cần tự quyết định khi nào được đặt lên lõi CPU. **Bộ lập lịch (scheduler)** quyết định những luồng có khả năng chạy sẽ được cấp tài nguyên CPU như thế nào.

### 5.1. Một lõi CPU vẫn có thể phục vụ nhiều chương trình

Giả sử ba tác vụ đều cần CPU:

```text
Thời gian  ------> 
CPU lõi 0:  [A][A][B][C][A][B][C][C][A]...
```

Hệ thống thực hiện **chuyển ngữ cảnh** (*context switch*) để lưu/khôi phục trạng thái cần thiết rồi chuyển CPU sang tác vụ khác. Khi quan sát ở khoảng thời gian đủ lớn, A/B/C như đều tiến triển.

**Đa nhiệm (multitasking)** không đồng nghĩa mọi chương trình thực sự chạy đồng thời trong cùng một tích tắc trên một lõi. Với nhiều lõi, có thể có **song song (parallelism)** thực sự giữa những luồng trên các lõi khác nhau.

### 5.2. Vì sao có lập lịch ưu tiên và preemption?

Một tác vụ CPU-bound có thể chạy liên tục rất lâu. Cơ chế **preemptive scheduling** cho phép kernel lấy lại CPU ở thời điểm phù hợp để những tác vụ khác có cơ hội chạy; một số hệ thống hoặc vùng đặc biệt dùng lịch khác.

Chính sách phải cân bằng:

- **Throughput:** tổng công việc hoàn thành.
- **Latency / responsiveness:** phản hồi tác vụ tương tác.
- **Fairness:** chia sẻ tài nguyên tương đối công bằng theo chính sách.
- **Priority:** xử lý tác vụ quan trọng hơn.
- **Overhead:** chuyển ngữ cảnh và cache locality.

Không có chính sách nào tối ưu mọi mục tiêu. Lịch tối ưu cho GUI có thể khác lịch phù hợp cho hệ thống điều khiển thời gian thực.

### 5.3. Các trạng thái thực thi cơ bản

```mermaid
flowchart LR
    NEW["New"] --> READY["Ready / runnable"]
    READY --> RUN["Running"]
    RUN --> READY
    RUN --> WAIT["Waiting / blocked"]
    WAIT --> READY
    RUN --> DONE["Exited"]
```

Đây là mô hình giáo khoa, không phải danh sách trạng thái/định danh chính xác của mọi kernel. Một task có thể **blocked** vì đợi I/O, khóa, điều kiện hoặc bộ định thời; khi sự kiện cần thiết xảy ra, nó có thể trở lại hàng đợi runnable.

### 5.4. CPU usage cao có phải lỗi scheduler?

Không nhất thiết. Một thuật toán tính toán nặng có thể tiêu thụ CPU theo đúng công việc. Cũng có thể có busy-wait không cần thiết, vòng lặp vô hạn hoặc số worker quá lớn.

Để kết luận, cần xem **mục đích công việc, thời gian CPU, thời gian chờ, mức đáp ứng và số lõi khả dụng**, không chỉ biểu đồ “CPU 100%”.

## 6. Process: đơn vị cô lập và sở hữu tài nguyên

**Tiến trình (process)** là một đối tượng thực thi được hệ điều hành quản lý. Trong mô hình điển hình, process có:

- **PID/định danh** tiến trình.
- **Không gian địa chỉ ảo** và những vùng mapping.
- **Một hoặc nhiều luồng thực thi**.
- **Tập file descriptor/handle** mở, socket và tài nguyên liên quan.
- **Ngữ cảnh bảo mật**, quyền, giới hạn và thông tin phiên.
- **Thông tin vòng đời:** được tạo, đang chạy/đợi, kết thúc.

Hai process thường có **không gian địa chỉ riêng** theo cách OS bảo vệ, nên một process không thể trực tiếp coi địa chỉ ảo `0x1000` của process khác là đối tượng của chính mình.

### 6.1. Process không phải file chương trình

Một file executable trên đĩa có thể được nạp thành **nhiều tiến trình** đang chạy. Ngược lại, một process có thể nạp nhiều module/thư viện và thay đổi vùng nhớ trong thời gian sống.

```text
File executable / interpreter
          |
          +--> Process 101 (PID riêng, memory, handles)
          +--> Process 102 (PID riêng, memory, handles)
          +--> Process 103 (PID riêng, memory, handles)
```

Các tiến trình có thể cùng dùng chung một số trang mã/thư viện nhưng **không tự có quyền sửa dữ liệu riêng của nhau**.

### 6.2. Một ví dụ Python xem định danh process

```python
import os
import sys

print("Python version:", sys.version.split()[0])
print("Platform:", sys.platform)
print("PID:", os.getpid())
print("Parent PID:", os.getppid())
print("Logical CPU count:", os.cpu_count())
```

Kết quả phụ thuộc môi trường. **`os.cpu_count()` không nhất thiết bằng số lõi CPU thực được phép sử dụng** khi tiến trình chịu affinity hoặc quota của container. `os.getppid()` có thể có ý nghĩa khác nhau tùy hệ điều hành và quá trình tái gán cha.

### 6.3. Tạo process con

```python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c", "print('process con dang chay')"],
    capture_output=True,
    text=True,
    check=True,
    timeout=10,
)

assert "process con" in result.stdout
print("Return code:", result.returncode)
```

`subprocess.run` đề nghị OS khởi chạy **một tiến trình riêng**. Thư viện Python xử lý các khác biệt hệ thống phía dưới. Dùng danh sách đối số và tránh `shell=True` khi không cần làm giảm một số rủi ro injection, nhưng vẫn phải kiểm soát **chương trình được phép chạy** và **dữ liệu truyền vào**.

## 7. Vòng đời process, mã thoát và resource cleanup

Khi chương trình bắt đầu, OS/runtime thiết lập bối cảnh thực thi. Trong thời gian chạy, process có thể mở file, tạo thread, cấp phát bộ nhớ và socket. Khi process kết thúc, OS xử lý nhiều tài nguyên gắn với nó theo quy tắc hệ thống.

### 7.1. Exit status

Một tiến trình thường có **trạng thái kết thúc (exit status)**:

- `0` thường thể hiện thành công theo quy ước phổ biến Unix và nhiều công cụ.
- Giá trị khác 0 thường báo thất bại hoặc trạng thái riêng của ứng dụng.
- Khi bị kết thúc bởi tín hiệu, mã trả về ở API có thể được biểu diễn khác, phụ thuộc nền tảng.

Trong Python, `subprocess.run(..., check=True)` có thể ném `CalledProcessError` nếu process con trả mã thất bại; `TimeoutExpired` nếu quá hạn theo API này.

### 7.2. Khi process kết thúc, dữ liệu đã ghi có luôn bền vững?

**Không.** OS có thể đóng các handle và thu hồi không gian địa chỉ, nhưng việc một lệnh `write` trả về không tự chứng minh byte đã nằm an toàn trên thiết bị lưu trữ trước mọi tình huống mất điện. Tính bền vững phụ thuộc **flush/fsync, filesystem, thiết bị và hợp đồng lưu trữ**.

Hơn nữa, tài nguyên bên ngoài như **bản ghi DB đã commit, email đã gửi, job từ xa** không tự bị hoàn tác khi process của ứng dụng thoát.

### 7.3. Zombie/orphan: chi tiết hệ Unix

Trong họ Unix, một process con đã kết thúc có thể còn thông tin trạng thái chờ process cha **reap/wait**, thường được gọi là *zombie*. Process mất cha có thể được nhận nuôi/tái quản lý theo cơ chế hệ thống. Những chi tiết này không đồng nhất trên mọi OS; điều quan trọng là **process cha có trách nhiệm quan sát/kết thúc tiến trình con theo API mình dùng**.

## 8. Thread: một process có nhiều luồng thực thi

**Thread (luồng)** là một đơn vị thực thi có trạng thái điều khiển riêng, thường được scheduler quản lý. Các thread cùng process thường chia sẻ **không gian địa chỉ** và nhiều tài nguyên của process, trong khi có **stack và ngữ cảnh thực thi riêng**.

```text
Process
  ├─ Virtual address space / heap / open handles (chung)
  ├─ Thread A: instruction pointer + registers + stack A
  ├─ Thread B: instruction pointer + registers + stack B
  └─ Thread C: instruction pointer + registers + stack C
```

### 8.1. So sánh process và thread

| Khía cạnh | Process | Thread trong cùng process |
| --- | --- | --- |
| Không gian địa chỉ | Thường riêng và được bảo vệ | Thường chia sẻ với thread cùng process |
| Tài nguyên mở | Bảng handle/descriptor gắn với process | Thường dùng chung tài nguyên process |
| Chi phí tạo/chuyển | Phụ thuộc OS/runtime; thường nặng hơn thread cùng process | Thường nhẹ hơn process, nhưng không miễn phí |
| Giao tiếp | Cần IPC hoặc shared memory có cơ chế phù hợp | Có thể truy cập biến chung, cần đồng bộ |
| Cách lỗi lan | Lỗi nghiêm trọng trong process có thể ảnh hưởng chính process đó | Một thread lỗi native/ghi sai bộ nhớ có thể làm hỏng cả process |

Đây là so sánh điển hình. Không nên lấy “thread luôn nhanh hơn process” như một định luật: đo thực tế còn phụ thuộc runtime, dữ liệu truyền, scheduler và workload.

### 8.2. Dữ liệu chung tạo race condition

```python
# Mã minh họa hành vi có nguy cơ race:
#
# counter = 0
# def worker():
#     global counter
#     for _ in range(100_000):
#         counter += 1
#
# Nhiều thread chạy worker() không được phép coi phép
# "đọc - cộng - ghi" là một thao tác nguyên tử tổng quát.
```

OS cung cấp primitives như **mutex, semaphore, event, condition variable** hoặc cơ chế nguyên tử phù hợp; ngôn ngữ/runtime còn có primitives của riêng mình. Cần quy định quyền sở hữu trạng thái chung, thứ tự khóa và khả năng dừng.

### 8.3. Python và GIL

Trên các bản CPython truyền thống có **Global Interpreter Lock (GIL)**, nhiều thread không tự đem lại song song CPU-bound Python bytecode như nhiều lõi chạy độc lập; I/O và thư viện native có thể có hành vi khác. Các phiên bản và build CPython có thể có chế độ GIL khác, nên kết luận hiệu năng phải gắn với **runtime thực tế**. GIL **không thay thế khóa ứng dụng** hoặc bảo đảm mọi phép chuyển trạng thái nhiều bước là nguyên tử.

## 9. Lập lịch, đồng bộ và deadlock

Khi hai thread cùng truy cập tài nguyên, thứ tự thực hiện có thể thay đổi giữa các lần chạy vì scheduler, I/O, interrupts và CPU multicore. **Tính đúng của chương trình đồng thời không được phụ thuộc vào một thứ tự ngẫu nhiên đã tình cờ quan sát được.**

### 9.1. Critical section

**Critical section** là vùng mã truy cập trạng thái chung và cần một quy tắc đồng bộ để bảo toàn bất biến.

```python
import threading


class Counter:
    def __init__(self) -> None:
        self._value = 0
        self._lock = threading.Lock()

    def increment(self) -> None:
        with self._lock:
            self._value += 1

    def read(self) -> int:
        with self._lock:
            return self._value


c = Counter()
threads = [
    threading.Thread(target=lambda: [c.increment() for _ in range(1_000)])
    for _ in range(4)
]
for t in threads:
    t.start()
for t in threads:
    t.join()
assert c.read() == 4_000
```

Ví dụ dùng khóa để bao cả thao tác cập nhật/read. Nó không nhằm so benchmark thread hay chứng minh mọi mã đồng thời được tự động an toàn khi thêm một `Lock`.

### 9.2. Deadlock

Một **deadlock** có thể xảy ra khi các tác vụ chờ nhau theo chu trình:

```text
Thread A: giữ Lock X, đợi Lock Y
Thread B: giữ Lock Y, đợi Lock X
        => cả hai không tiến triển
```

Phòng tránh phổ biến: thống nhất **thứ tự lấy khóa**, hạn chế thời gian giữ khóa, dùng timeout hoặc thiết kế giảm chia sẻ trạng thái. Không nên giải thích deadlock là “CPU không đủ nhanh”; tăng số lõi thường không giải quyết chu trình chờ.

### 9.3. Bối cảnh hệ điều hành

OS cung cấp và hỗ trợ các cơ chế đồng bộ, nhưng **ứng dụng phải thiết kế quy tắc khóa và bất biến của mình**. OS không tự biết một phép chuyển trạng thái nghiệp vụ “trừ tiền rồi ghi hóa đơn” phải nguyên tử xuyên nhiều dịch vụ.

## 10. Bộ nhớ ảo: mỗi process thấy một không gian địa chỉ

Khi một chương trình truy cập biến hoặc vùng cấp phát, nó thường làm việc với **địa chỉ ảo**. Hardware Memory Management Unit (MMU), bảng trang và kernel phối hợp để dịch địa chỉ và bảo vệ vùng nhớ.

```mermaid
flowchart LR
    VA["Địa chỉ ảo của process A"] --> PT["Page table / MMU"]
    PT --> R1["Trang RAM vật lý"]
    PT --> R2["Mapping chia sẻ"]
    PT --> F["Trang chưa resident: xử lý fault"]
```

### 10.1. Tại sao không cấp địa chỉ vật lý trực tiếp?

- Process được **cô lập**: một địa chỉ ảo ở process A không mặc nhiên truy cập bộ nhớ process B.
- Dữ liệu có thể **di chuyển hoặc được ánh xạ** theo cơ chế OS mà ứng dụng không cần biết chi tiết phần cứng.
- Nhiều process có thể **chia sẻ có kiểm soát** những trang nhất định.
- OS có thể dùng **paging, lazy allocation, swap và memory-mapped files**.
- Những trang mã có thể có quyền **read/execute** mà không cho ghi, hoặc các quy tắc khác.

### 10.2. Địa chỉ ảo lớn không tự bằng RAM đã dùng

Giả sử process ánh xạ 1 GiB nhưng mới truy cập 4 MiB; không phải toàn bộ 1 GiB nhất thiết đã resident trong RAM. Vì vậy nên phân biệt:

| Khái niệm | Hỏi điều gì? |
| --- | --- |
| **Virtual memory size (VMS/VSZ)** | Bao nhiêu không gian địa chỉ ảo được ánh xạ/reserve theo phép đo? |
| **Resident Set Size (RSS)** | Bao nhiêu trang của process đang resident trong RAM theo OS? |
| **Private / shared** | Bao nhiêu trang là riêng hoặc được chia sẻ theo cách kernel tính? |
| **Peak** | Giá trị lớn nhất đã được ghi nhận trong khoảng đo? |

Trạng thái chính xác tùy OS/API. Một vùng ảo không resident **chưa chắc lỗi hoặc rò rỉ**; một RSS cao cũng có thể gồm trang thư viện/file-backed được chia sẻ.

### 10.3. Page fault

**Page fault** xảy ra khi CPU cần kernel xử lý một truy cập trang (ví dụ trang chưa resident hoặc truy cập vi phạm quyền). Một số fault được xử lý bình thường bằng cách cấp/trả trang; một số gây lỗi bảo vệ.

Không phải mọi page fault đều là lỗi ứng dụng; nhưng một truy cập địa chỉ không hợp lệ có thể dẫn đến lỗi như segmentation fault trên hệ Unix-like. Cơ chế cụ thể và phản ứng phụ thuộc OS.

## 11. OS quản lý RAM và những trang vật lý như thế nào?

RAM là tài nguyên hữu hạn. Hệ điều hành quản lý **cấp phát/trả trang**, **trang sạch/bẩn**, **mapping**, **tái sử dụng trang**, và chính sách thu hồi khi có nhu cầu.

### 11.1. Những nguồn chiếm RAM có thể khác nhau

- Anonymous memory của process: heap/stack và những vùng không trực tiếp ánh xạ tới file thường.
- File-backed pages và **page cache** phục vụ I/O.
- Bộ nhớ kernel, các cấu trúc quản lý process, socket và driver.
- Shared memory giữa process.
- Buffers hoặc vùng pin không dễ thu hồi theo một số cơ chế.

Không thể cộng máy móc mọi chỉ số từ các công cụ khác nhau vì có thể **đếm trùng trang shared/file-backed**.

### 11.2. Thu hồi và swap

Khi thiếu RAM, OS có thể thu hồi trang sạch dễ tái tạo, ghi trang bẩn theo chính sách hoặc chuyển một số trang ra **swap**. Khả năng và hiệu quả phụ thuộc OS, loại trang, thiết bị, quota và mức tải.

**Swap tăng** không tự có nghĩa hệ thống đang lỗi, nhưng áp lực nhớ kéo dài kèm đọc/ghi swap nhiều có thể gây **thrashing**: CPU và thiết bị dành quá nhiều thời gian chuyển trang thay vì làm công việc hữu ích.

### 11.3. Memory pressure khác “RAM free thấp”

RAM chưa dùng có thể được OS tận dụng làm cache. Vì vậy trên Linux, `MemAvailable` thường hữu ích hơn `MemFree` để ước lượng khả năng cấp RAM mới; khi chẩn đoán cần xem thêm **pressure, swap, page fault, độ trễ và lỗi cấp phát**.

### 11.4. Runtime và OS phân chia trách nhiệm

Khi Python `list.append` cần chỗ mới, **Python allocator** quyết định chiến lược tăng danh sách và lấy/trả các vùng bộ nhớ từ lớp thấp hơn. Kernel **không quản lý trực tiếp từng phần tử Python**; nó quản lý những vùng/trang và ranh giới mà runtime dùng.

Do vậy `del list` hoặc garbage collection giảm đối tượng sống **không bảo đảm RSS giảm ngay**, vì allocator có thể giữ vùng để tái sử dụng.

## 12. Quản lý lưu trữ: từ block device đến filesystem

SSD/HDD lưu dữ liệu theo những cơ chế thiết bị cụ thể; ứng dụng thường muốn **tệp có tên** thay vì phải tự định vị block và xử lý mọi chi tiết phần cứng.

**Filesystem** biến vùng lưu trữ và metadata thành những abstraction như:

- **File:** đối tượng chứa dữ liệu và metadata.
- **Directory:** tổ chức tên và liên hệ tới các đối tượng.
- **Path:** cách chỉ tới một mục trong namespace tệp.
- **Permission/ownership:** quy tắc ai được đọc/ghi/truy cập.
- **Open file handle/descriptor:** tham chiếu tài nguyên đang mở.

```mermaid
flowchart TB
    APP["Ứng dụng open/read/write"] --> FS["Filesystem API"]
    FS --> NS["Đường dẫn, metadata, quyền"]
    FS --> CACHE["Page cache / buffering"]
    FS --> BLOCK["Block I/O / driver"]
    BLOCK --> DISK["SSD/HDD/thiết bị lưu trữ"]
```

### 12.1. File không phải bản thân một block vật lý

Một file có thể trải trên nhiều block hoặc extent; filesystem có thể có metadata, journal, snapshot, checksum hoặc COW. Những tính năng đó tùy filesystem. Người gọi thường dùng đường dẫn và descriptor thay vì tự quyết định block nào chứa dữ liệu.

### 12.2. File và directory còn là abstraction về tên

Một đường dẫn dạng:

```text
/home/student/data/results.csv
```

được diễn giải theo namespace và mount của process. Trong container hoặc chroot, cùng chuỗi đường dẫn có thể trỏ tới dữ liệu khác. Đường dẫn tương đối còn phụ thuộc **current working directory (CWD)**.

### 12.3. Permission trên file khác với dữ liệu có hợp lệ không

OS có thể cho phép một process đọc tệp CSV nhưng **không kiểm chứng rằng CSV chứa điểm số đúng miền giá trị**. Việc parse, kiểm tra schema, tính đúng nghiệp vụ thường thuộc về thư viện/ứng dụng.

## 13. File descriptor/handle: tham chiếu tới tài nguyên đang mở

Trên nhiều hệ Unix-like, **file descriptor (FD)** là một số nguyên nhỏ trong phạm vi process, tham chiếu một đối tượng mở do kernel quản lý. Trên Windows, API dùng **handle** với cơ chế và kiểu dữ liệu khác; không nên đồng nhất mọi chi tiết.

Một process có thể:

- Mở file và nhận FD/handle.
- Đọc/ghi qua FD/handle.
- Đóng FD/handle khi không cần nữa.
- Chuyển/nhân đôi handle/descriptor theo cơ chế được phép.

### 13.1. Vòng đời cơ bản

```text
open(path, flags)
      |
      v
FD/handle -> kernel open-file state -> file/device/pipe/socket
      |
 read/write/seek (nếu hỗ trợ)
      |
      v
close() / release
```

**Descriptor** không phải toàn bộ dữ liệu file; nó là tham chiếu đến một tài nguyên/đối tượng mở. Hai FD có thể trỏ tới cùng một file nhưng có **trạng thái offset** chia sẻ hoặc độc lập tùy được tạo/nhân đôi như thế nào.

### 13.2. Python `with` để đóng tài nguyên

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as folder:
    output = Path(folder) / "progress.txt"

    with output.open("w", encoding="utf-8") as stream:
        stream.write("sv-01:logic-01\n")

    with output.open("r", encoding="utf-8") as stream:
        text = stream.read()

    assert text == "sv-01:logic-01\n"
```

`with` gọi cơ chế cleanup của context manager ngay cả khi có ngoại lệ trong khối (theo hợp đồng context manager). Nó giúp tránh để file mở lâu, nhưng **không tự bảo đảm thao tác ghi chịu được mất điện**.

### 13.3. File descriptor exhaustion

Nếu ứng dụng mở hàng nghìn file/socket nhưng không đóng, có thể chạm **giới hạn số descriptor/handle**, dẫn tới lỗi như `EMFILE` trên POSIX. Đây là một loại “hết tài nguyên” **khác với hết RAM hoặc hết dung lượng ổ đĩa**.

Khi gặp lỗi, cần kiểm tra số FD mở, vòng đời connection, giới hạn process và đường lỗi không giải phóng tài nguyên.

## 14. Standard input, standard output, standard error và pipe

Nhiều môi trường dòng lệnh quy ước ba luồng tiêu chuẩn cho process:

| Luồng | Số FD thông dụng trên Unix | Ý nghĩa |
| --- | --- | --- |
| **stdin** | 0 | Nguồn dữ liệu đầu vào |
| **stdout** | 1 | Dữ liệu đầu ra thông thường |
| **stderr** | 2 | Thông báo lỗi/chẩn đoán |

Những luồng này có thể kết nối với terminal, file, pipe, socket hoặc một đối tượng khác theo cách process được khởi chạy.

### 14.1. Chuyển hướng mà không sửa chương trình

Trên một shell kiểu POSIX:

```bash
python3 app.py > output.txt 2> errors.txt
```

Shell thiết lập nơi ghi stdout và stderr trước hoặc trong quá trình khởi chạy, nên ứng dụng tiếp tục ghi ra các luồng quen thuộc nhưng dữ liệu được **chuyển tới các tệp**. Cú pháp có thể khác trong PowerShell hoặc môi trường khác.

### 14.2. Pipe tạo chuỗi xử lý

```bash
printf 'A\nB\nC\n' | grep 'B'
```

Pipe nối đầu ra của lệnh trước với đầu vào của lệnh sau. Chương trình nhận dữ liệu như **luồng byte**, không nhất thiết hiểu ranh giới “một lần write = một lần read”. Kernel quản lý bộ đệm, trạng thái kết nối và việc chờ khi chưa có dữ liệu hoặc khi buffer đầy.

### 14.3. Vì sao cần phân biệt stdout và stderr?

Một pipeline đọc stdout như **dữ liệu** có thể bị phá nếu chương trình trộn cả log lỗi vào đó. Đưa log/chẩn đoán ra stderr giúp người dùng và chương trình khác xử lý đầu ra chính một cách nhất quán.

## 15. Thiết bị I/O: abstraction che giấu chi tiết phần cứng

Ứng dụng có thể đọc bàn phím, ghi dữ liệu ra SSD, gửi gói mạng hoặc sử dụng một thiết bị mà không phải tự cài cho từng chip điều khiển. OS cung cấp **device interfaces** và cơ chế điều phối thiết bị.

### 15.1. Vai trò của driver

**Driver** là thành phần biết giao tiếp với một lớp thiết bị/controller theo giao thức phù hợp. Nó chuyển những yêu cầu trừu tượng thành thao tác mà phần cứng hiểu, đồng thời xử lý trạng thái, lỗi và interrupt/completion.

Ví dụ một chương trình ghi file thường không cần biết:

- SSD dùng giao thức điều khiển nào.
- Block vật lý nào chứa dữ liệu.
- Bộ điều khiển báo hoàn tất ra sao.
- Có bao nhiêu yêu cầu I/O đang được gộp/xếp hàng.

### 15.2. Interrupt, polling và DMA

| Cơ chế | Vai trò |
| --- | --- |
| **Interrupt** | Thiết bị hoặc hệ thống báo cho CPU một sự kiện cần xử lý |
| **Polling** | CPU/phần mềm kiểm tra trạng thái theo chu kỳ hoặc vòng lặp |
| **DMA** | Thiết bị/controller có thể truyền dữ liệu tới/từ vùng nhớ theo cơ chế được thiết lập mà CPU không phải sao chép từng byte bằng lệnh thông thường |

Không phải mọi I/O đều dùng cùng cơ chế. Hệ thống có thể kết hợp interrupt và polling để tối ưu throughput/latency, đặc biệt dưới tải mạng cao.

### 15.3. I/O đồng bộ và bất đồng bộ

Một lời gọi đọc file có thể **chặn luồng** đến khi có dữ liệu hoặc lỗi. Một API bất đồng bộ có thể trả quyền điều khiển trước rồi báo **completion/readiness** sau.

Điều quan trọng là đọc hợp đồng API:

- **Readiness** thường chỉ nói có thể thử thao tác mà không chờ theo cách tương ứng.
- **Completion** thường nói một yêu cầu I/O đã hoàn tất theo ngữ nghĩa của API.
- **Success** ở tầng API chưa chắc là **dữ liệu đã bền vững trên thiết bị**.

OS hỗ trợ nhiều kiểu I/O, nhưng việc phối hợp chúng với logic nghiệp vụ vẫn thuộc trách nhiệm ứng dụng/runtime.

## 16. Mạng: OS cung cấp socket, địa chỉ và ngăn xếp giao thức

Một ứng dụng muốn trao đổi qua mạng thường không trực tiếp điều khiển từng bit trên card mạng. OS/network stack cung cấp những abstraction như **socket**, địa chỉ IP, cổng, kết nối và bộ đệm.

```mermaid
flowchart TB
    HTTP["Ứng dụng: HTTP client/server"] --> SOCK["Socket API"]
    SOCK --> TCP["TCP/UDP và giao thức hệ thống hỗ trợ"]
    TCP --> IP["IP, định tuyến, đóng gói"]
    IP --> NIC["NIC / driver / đường truyền"]
    NIC --> OTHER["Thiết bị và hệ thống mạng khác"]
```

### 16.1. Socket không phải một “file trên ổ”

Socket là một **endpoint giao tiếp**. Trên Unix-like, nó thường có FD để tích hợp với những thao tác I/O, nhưng không có nghĩa dữ liệu socket tồn tại như một tệp regular trên SSD.

Khi socket nhận dữ liệu, kernel có thể giữ dữ liệu trong buffer; ứng dụng dùng `recv/read` để lấy bytes hoặc nhận trạng thái đóng/lỗi.

### 16.2. TCP là luồng byte, không có ranh giới thông điệp ứng dụng

Nếu server gửi hai lần:

```text
send("HELLO")
send("WORLD")
```

Client **không được bảo đảm** nhận đúng hai lần `recv` lần lượt là `"HELLO"` và `"WORLD"`. Một lần `recv` có thể lấy ít hơn, nhiều hơn hoặc cắt ở ranh giới khác. Ứng dụng phải thiết kế **framing** như độ dài thông điệp, dấu phân cách hoặc một giao thức lớp trên.

### 16.3. UDP và TCP có hợp đồng khác nhau

- **TCP:** cung cấp luồng byte có thứ tự và cơ chế truyền tin cậy trong phạm vi giao thức, nhưng không tự cung cấp ranh giới thông điệp hoặc bảo đảm dịch vụ ứng dụng luôn hoạt động.
- **UDP:** cung cấp datagram và giao diện gửi/nhận phù hợp, nhưng không tự bảo đảm mỗi datagram đến nơi, đến đúng thứ tự hoặc chỉ tới một lần.

Không thể chỉ đổi socket sang UDP rồi mong giữ nguyên mọi hợp đồng của ứng dụng TCP.

### 16.4. HTTP là tầng trên socket

OS cung cấp nền tảng mạng, nhưng việc **parse HTTP, xác thực token, phân quyền API, xử lý JSON, trả mã 404/500** thông thường do thư viện và ứng dụng thực hiện. Đừng coi mỗi lỗi HTTP là lỗi kernel/network.

### 16.5. Cổng mạng không phải tài nguyên vô hạn

Một server có thể gặp giới hạn:

- Số file descriptor/socket.
- Số kết nối được hỗ trợ và mức backlog.
- Bộ đệm mạng, RAM, CPU.
- Số cổng tạm/ephemeral ports trong những kiểu kết nối nhất định.
- Giới hạn firewall, quota, chính sách namespace.

“Server không nhận thêm kết nối” không tự nói băng thông mạng đã đầy; cần quan sát đúng tầng tài nguyên.

## 17. Đồng hồ, timer và các loại thời gian

OS cung cấp **clock và timer** để chương trình biết thời điểm hoặc đo khoảng thời gian.

### 17.1. Thời gian đồng hồ thực và thời gian đơn điệu

Hai câu hỏi khác nhau:

1. “Bây giờ là ngày giờ nào?” → **wall clock / realtime clock**.
2. “Tác vụ mất bao lâu?” → **monotonic clock** (đồng hồ dùng đo khoảng, được định nghĩa theo API).

Wall clock có thể được điều chỉnh bởi đồng bộ thời gian hoặc quản trị; trên một số nền tảng có thể có bước nhảy. Monotonic clock thường không bị thay đổi bởi thao tác chỉnh giờ hệ thống như wall clock, nên phù hợp hơn cho đo duration/timeouts.

```python
import time

start = time.monotonic()
time.sleep(0.05)
elapsed = time.monotonic() - start

assert elapsed >= 0
print(f"Elapsed: {elapsed:.6f} s")
```

**Không khẳng định elapsed bằng đúng 0,05 giây**. `sleep` diễn đạt yêu cầu chờ ít nhất hoặc gần một khoảng theo semantics API và lịch của OS, nhưng tác vụ có thể được lập lịch chạy lại muộn hơn.

### 17.2. `time.time()` và `time.monotonic()`

```python
import time

print("Wall timestamp:", time.time())
print("Monotonic reference:", time.monotonic())
```

Giá trị monotonic **không có ý nghĩa lịch dân sự** và mốc tham chiếu không nên dùng làm timestamp để lưu “ngày nộp bài”. Ngược lại, thời gian lịch không phải lựa chọn tốt nhất để tính timeout nếu nó có thể bị chỉnh.

### 17.3. Timer là “đến hạn”, không phải “đúng giây hoàn tất”

Khi đặt một timer sau 100 ms, OS/runtime có thể cho callback chạy **trễ** vì tải hệ thống, tick/timer coalescing, sleep hoặc scheduling. Hệ thống yêu cầu deadline cứng phải dùng cơ chế thời gian thực và phân tích worst-case phù hợp; ứng dụng desktop/web thông thường **không có bảo đảm độ trễ tuyệt đối** chỉ vì đã gọi một API timer.

## 18. IPC: giao tiếp giữa tiến trình

Vì các process thường có không gian địa chỉ riêng, chúng cần **Inter-Process Communication (IPC)** để trao đổi dữ liệu hoặc đồng bộ.

| Cơ chế | Hình thức | Đặc điểm |
| --- | --- | --- |
| **Pipe** | Dòng byte giữa các process | Phổ biến cho shell pipeline và parent–child |
| **Named pipe / FIFO** | Điểm IPC có tên theo cơ chế OS | Vòng đời và API phụ thuộc hệ thống |
| **Unix-domain socket** | Giao tiếp socket nội máy | Hữu ích giữa process local; có cơ chế quyền |
| **TCP/UDP socket** | Giao tiếp qua network stack, có thể local | Dễ tách thành các máy khác, cần framing/protocol |
| **Shared memory** | Ánh xạ chung vùng nhớ giữa process | Ít copy, phải đồng bộ truy cập đúng |
| **Message queue** | Trao đổi bản tin qua hàng | Chính sách thứ tự/độ bền tùy kernel/broker |
| **Signal/event primitive** | Báo sự kiện hoặc trạng thái | Không thay thế cấu trúc truyền dữ liệu lớn |

### 18.1. Shared memory nhanh nhưng khó đúng

Hai process có thể ánh xạ cùng vùng RAM để tránh nhiều lần sao chép dữ liệu. Tuy nhiên, cả hai cùng sửa dữ liệu có thể gây **race condition**. Cần mutex/semaphore/atomic/định dạng bộ nhớ chung theo hợp đồng OS; chỉ dùng shared memory **không tự cho tính nhất quán**.

### 18.2. Pipe không nhất thiết bảo toàn bản ghi ứng dụng

Pipe truyền bytes. Nếu ứng dụng cần biết ranh giới từng đối tượng JSON hoặc từng message, phải xác định delimiter, length prefix hoặc một định dạng record phù hợp. Các quy tắc về **atomic write có giới hạn kích thước** phụ thuộc loại pipe và OS, không nên lấy làm quy tắc chung cho mọi giao thức.

### 18.3. Một mẫu IPC qua subprocess

```python
import subprocess
import sys

code = (
    "import sys\n"
    "text = sys.stdin.read()\n"
    "sys.stdout.write(text.upper())\n"
)
result = subprocess.run(
    [sys.executable, "-c", code],
    input="hello os\n",
    text=True,
    capture_output=True,
    timeout=10,
    check=True,
)
assert result.stdout == "HELLO OS\n"
```

`input` và `capture_output` sử dụng các luồng/pipe theo cơ chế của `subprocess`. Đây là giao tiếp parent–child, **không phải shared memory trực tiếp**.

## 19. Người dùng, định danh, quyền và biên bảo vệ

Hệ điều hành không chỉ phân phối tài nguyên, mà còn thực thi chính sách **ai được làm gì** trong phạm vi khả năng của nó.

Các khái niệm thường gặp:

- **User identity / UID / account:** danh tính mà OS gắn với ngữ cảnh thực thi.
- **Group membership:** tập quyền nhóm theo chính sách.
- **File permissions / ACL:** điều kiện để đọc, ghi, thực thi hoặc truy cập.
- **Process credentials:** thông tin bảo mật theo process/token.
- **Privilege / capability:** quyền thực hiện một lớp thao tác nhạy cảm.
- **Isolation/sandbox:** giới hạn tài nguyên và thao tác mà chương trình có thể truy cập.

### 19.1. Ví dụ quyền file theo kiểu POSIX

```text
-rw-r-----  owner:course  grades.csv
  ||| |||
  ||| ||+-- other: không có quyền
  ||| +---- group: đọc
  +++------ owner: đọc và ghi
```

Biểu diễn này chỉ là một phần mô hình Unix permissions. Quyền truy cập thực còn phụ thuộc **đường dẫn thư mục cha, ACL, chính sách MAC, mount option, quyền process và cơ chế khác**. Không phải Windows dùng cùng mô hình `rwx` này.

### 19.2. Authentication và authorization

- **Authentication:** xác định một chủ thể là ai hoặc chứng minh quyền sử dụng danh tính.
- **Authorization:** quyết định chủ thể có được thực hiện thao tác lên tài nguyên cụ thể hay không.

OS có cơ chế danh tính và kiểm soát tài nguyên, nhưng một ứng dụng vẫn cần **phân quyền nghiệp vụ**. Một tài khoản hệ điều hành có quyền đọc tệp dữ liệu ứng dụng không tự đồng nghĩa mọi học viên đăng nhập được phép xem điểm của người khác.

### 19.3. Nguyên tắc đặc quyền tối thiểu

Một worker chỉ đọc bài học không nên có quyền xóa toàn bộ database hoặc truy cập mọi secret. Có thể hạn chế bằng:

- Tài khoản hệ thống chuyên biệt.
- Quyền tệp/thư mục và mount.
- Token/capability với phạm vi phù hợp.
- Namespace, sandbox, seccomp hoặc cơ chế tương ứng khi thích hợp.
- Cấu hình quyền ứng dụng ở tầng nghiệp vụ.

**Không có lớp bảo vệ nào tự thay thế việc xác thực dữ liệu đầu vào và thiết kế bảo mật ứng dụng.**

## 20. Định mức tài nguyên: quota, limit, priority và accounting

Khi nhiều process cùng chạy, OS cần **đo và giới hạn** tài nguyên theo process, người dùng hoặc nhóm.

| Tài nguyên | Giới hạn/điều tiết ví dụ | Rủi ro khi vượt |
| --- | --- | --- |
| CPU | Quota, affinity, priority | Throttling, latency tăng |
| RAM | Giới hạn process/cgroup, commit policy | Allocation failure, reclaim, OOM |
| File descriptor | Per-process FD/handle limits | Không mở được file/socket mới |
| Process/thread count | PID/task limit | Không tạo thêm worker/thread |
| Disk space | Filesystem capacity, quota | Không ghi thêm dữ liệu |
| Disk I/O | Throttling/bandwidth/IOPS policy | Hàng đợi và độ trễ cao |
| Network | Rate limit, firewall, socket buffers | Từ chối/chậm gửi nhận |
| Time | CPU time limit, deadline, timeout ứng dụng | Tác vụ bị hủy/lỗi quá hạn |

### 20.1. CPU quota khác số lõi nhìn thấy

Một container có thể thấy nhiều logical CPUs nhưng chỉ được cấp **một phần thời gian CPU tương ứng một số lõi** theo quota. Ngược lại, CPU affinity có thể giới hạn tập CPU được phép chạy. Đọc `os.cpu_count()` chưa đủ mô tả **CPU capacity thực** của workload.

### 20.2. Disk quota khác bộ nhớ

Một ứng dụng bị lỗi **“No space left on device”** có thể do filesystem đầy hoặc hết inode/quota, **không phải do RAM**. Trong nhiều filesystem kiểu Unix, dung lượng byte và số inode đều là các loại tài nguyên cần quản lý.

### 20.3. Mở rộng worker không miễn phí

Thêm worker có thể tăng throughput cho tải phù hợp, nhưng đồng thời tăng:

- Thread stacks/process overhead.
- Kết nối DB và FD.
- Mức dùng RAM riêng và cache.
- Context switching hoặc tranh chấp khóa.
- Áp lực CPU, storage và network.

Không phải bài toán nào cũng nhanh hơn khi tăng số worker. Phải đo **điểm nghẽn**, không chỉ dựa vào số lõi.

## 21. Namespace và cgroup: nền tảng cho container trên Linux

Trên Linux, **namespace** giúp các process quan sát những không gian tài nguyên được cô lập hoặc thay đổi góc nhìn, còn **cgroup** giúp theo dõi và điều tiết mức tiêu thụ của nhóm task.

### 21.1. Namespace: cô lập tầm nhìn

Các ví dụ namespace thường gặp:

- **PID namespace:** cách nhìn số PID và cây process.
- **Mount namespace:** các ánh xạ mount và cấu trúc thư mục nhìn thấy.
- **Network namespace:** tập interface, routing, socket namespace theo cơ chế.
- **UTS namespace:** hostname/domain name theo ngữ cảnh.
- **IPC namespace:** một số tài nguyên IPC.
- **User namespace:** ánh xạ danh tính và quyền theo phạm vi.
- **Cgroup namespace:** góc nhìn cây cgroup.

**Namespace không tự có nghĩa mọi tài nguyên vật lý đã được tách riêng.** Hai container trên cùng host vẫn chia sẻ kernel và phần cứng; cần các cơ chế khác để bảo vệ và giới hạn.

### 21.2. Cgroup: kế toán và giới hạn

Trong Linux cgroup v2, những tệp/khái niệm như `memory.current`, `memory.max`, `cpu.max`, `pids.max` phản ánh các chính sách/đồng hồ đo theo nhóm.

```text
Host Linux
├── cgroup A: app service
│   ├── worker 1
│   └── worker 2
└── cgroup B: background job
    └── batch worker
```

Một process có RSS 200 MiB không phải toàn bộ usage cgroup; cgroup có thể tính thêm bộ nhớ của process khác và một số trang cache/kernel theo quy tắc hệ thống.

### 21.3. Container không phải một kernel mới

Một **container hệ điều hành** thường dùng **kernel của host** với cấu hình cô lập, filesystem image/layers và cơ chế tài nguyên của host. Vì vậy container “thấy” PID 1 hoặc root filesystem riêng **không đồng nghĩa** nó có một kernel Linux mới tách biệt như một máy ảo phần cứng đầy đủ.

### 21.4. Hạn mức không đồng nghĩa bảo đảm an toàn tuyệt đối

Giới hạn memory có thể dẫn tới **OOM kill trong container** dù host còn RAM. Mức độ cô lập bảo mật còn phụ thuộc user namespace, capability, cấu hình container, các syscall được phép, kernel và lớp quản trị. Không nên coi “chạy trong container” là bằng chứng chương trình độc hại không thể ảnh hưởng host.

## 22. Virtual machine và hypervisor khác container

**Virtual machine (VM)** thường cung cấp một môi trường phần cứng ảo để chạy **hệ điều hành khách (guest OS)**, còn container thường **chia sẻ kernel của host**.

| Khía cạnh | VM điển hình | Container hệ điều hành điển hình |
| --- | --- | --- |
| Kernel | Guest có kernel riêng | Thường dùng kernel host |
| Abstraction chính | Máy/phần cứng ảo | Góc nhìn tài nguyên/process được cô lập |
| Cơ chế | Hypervisor, CPU/memory/device virtualization | Namespace, cgroup, filesystem, permissions |
| Khởi động | Có khởi động guest OS theo cách triển khai | Thường khởi chạy process ứng dụng |
| Bảo vệ và overhead | Phụ thuộc hypervisor, cấu hình, phần cứng | Phụ thuộc kernel và cấu hình isolation |

Đây là cách phân biệt nền tảng, không phải so sánh tuyệt đối về tốc độ hoặc độ an toàn. Có hybrid như microVM, unikernel, sandbox runtime; cần xem **ranh giới tin cậy và API được bảo đảm**.

### 22.1. OS vẫn có trong cả hai trường hợp

Trong VM, guest OS quản lý process, file và bộ nhớ bên trong nó; hypervisor quản lý tài nguyên máy ảo theo host. Trong container, host OS vẫn quản lý CPU, bộ nhớ, namespace, mạng và filesystem mapping cho các process container.

## 23. Khởi động máy, dịch vụ và quản lý năng lượng

Nhiệm vụ của hệ điều hành không dừng ở lời gọi `open` và `send`.

### 23.1. Boot và khởi tạo dịch vụ

Một chuỗi điển hình:

```text
Firmware / boot manager
        |
        v
Nạp kernel và khởi tạo phần cứng cần thiết
        |
        v
Thiết lập memory, scheduler, filesystem, device interfaces
        |
        v
Khởi động tiến trình hệ thống / service manager
        |
        v
Các dịch vụ, đăng nhập và ứng dụng người dùng
```

Thứ tự thực tế phụ thuộc kiến trúc máy, hệ điều hành và chế độ khởi động. **Service manager** thường là chương trình hệ thống trong userspace giúp khởi động, giám sát, restart và cấu hình dịch vụ; không nên gán toàn bộ logic service manager vào kernel.

### 23.2. Power management

OS thường phối hợp với firmware/thiết bị để:

- Đưa CPU vào trạng thái tiết kiệm điện khi không tải.
- Điều chỉnh tần số/hiệu năng theo chính sách.
- Quản lý sleep/wake, pin và nhiệt độ.
- Đánh thức thiết bị hoặc tác vụ khi có sự kiện.

Những cơ chế này có thể làm **độ trễ hoặc throughput của benchmark thay đổi** dù thuật toán không đổi. Vì thế cần ghi điều kiện nguồn điện, nhiệt độ và chế độ hiệu năng khi đo công việc nhạy cảm.

## 24. System call: ranh giới ứng dụng yêu cầu kernel làm việc

**System call** là một giao diện được bảo vệ để chương trình yêu cầu kernel thực hiện thao tác thuộc thẩm quyền kernel. API trong thư viện ngôn ngữ thường **bọc** lời gọi hệ thống và cung cấp cấu trúc thuận tiện hơn.

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant L as Runtime / libc
    participant K as Kernel
    participant D as Thiết bị / filesystem
    A->>L: open("data.txt")
    L->>K: system call theo OS/ABI
    K->>K: Kiểm tra đường dẫn, quyền, tài nguyên
    K->>D: Thực hiện thao tác cần thiết
    D-->>K: Kết quả / lỗi
    K-->>L: FD/handle hoặc mã lỗi
    L-->>A: Đối tượng file hoặc exception
```

**Không phải mỗi câu lệnh Python là một syscall**. Nhiều thao tác số học/chuyển đổi/đọc object chạy hoàn toàn trong userspace. Ngược lại, một lời gọi thư viện có thể thực hiện **nhiều syscall** hoặc dùng cache để không gọi ngay.

### 24.1. Vì sao cần boundary?

Kernel phải:

1. Xác định tác vụ/tiến trình gọi.
2. Kiểm tra đối số và quyền truy cập.
3. Đồng bộ/điều phối tài nguyên dùng chung.
4. Thực hiện thao tác hoặc yêu cầu driver.
5. Trả kết quả/lỗi theo ABI/API.

Nếu ứng dụng được phép tùy ý sửa memory mapping và quyền process khác, khả năng bảo vệ giữa các chương trình sẽ bị phá.

### 24.2. System call có thể thất bại

Ví dụ khi mở một tệp:

| Loại lỗi | Ý nghĩa minh họa |
| --- | --- |
| Không tồn tại | Đường dẫn không chỉ tới file hợp lệ ở thời điểm truy cập |
| Không đủ quyền | Credentials/policy không cho thao tác |
| Quá nhiều file đang mở | Vượt giới hạn descriptor/handle |
| Không còn dung lượng | Không thể tạo/ghi dữ liệu cần tài nguyên lưu trữ |
| I/O error | Thiết bị hoặc đường lưu trữ báo lỗi |

Ứng dụng phải **xử lý theo ngữ nghĩa lỗi**, không chỉ retry vô hạn; chẳng hạn retry “không đủ quyền” thường không giúp gì nếu quyền không thay đổi.

### 24.3. API portable và ABI không giống nhau

`pathlib.Path.open` có vẻ giống nhau trên nhiều OS, nhưng hệ thống bên dưới có thể dùng syscall và cấu trúc handle khác nhau. **API của ngôn ngữ là một abstraction bổ sung**, không chứng minh Windows và Linux có cùng kernel ABI.

## 25. Ai quản lý tài nguyên? OS hay ứng dụng?

Một cách nhầm phổ biến là coi OS tự quyết định mọi chính sách của chương trình.

| Vấn đề | OS thường chịu trách nhiệm | Ứng dụng/runtime thường chịu trách nhiệm |
| --- | --- | --- |
| Cấp CPU | Lập lịch luồng, quota và bảo vệ | Số worker, chia công việc, tránh busy-wait |
| Bộ nhớ | Ánh xạ trang, permission, reclaim | Chọn cấu trúc dữ liệu, lifecycle object, cache |
| Dữ liệu trên đĩa | File API, block I/O, filesystem behavior | Schema, transaction DB, ghi/đọc đúng định dạng |
| Mạng | Socket/network stack theo API | HTTP/gRPC, retry, auth, message framing |
| Định danh/quyền | User/process credentials và access control hệ thống | Quyền nghiệp vụ của học viên, tenant, role |
| Thời gian | Clock/timer và scheduling | Deadline nghiệp vụ, timeout và hành vi khi trễ |
| Sự cố | Error codes, process isolation, signal/notification | Phục hồi, quan sát, idempotency, báo lỗi |
| Độ bền | Cơ chế flush, filesystem, block device | Khi nào gọi flush, commit, backup và xác nhận |

**Một ứng dụng chạy trên OS tốt vẫn có thể sai** vì race, cache vô hạn, SQL query chậm, quyền nghiệp vụ sai hoặc xử lý lỗi thiếu sót.

## 26. Khi nào OS bảo vệ tốt, và giới hạn của sự cô lập

OS cố gắng thực thi ranh giới giữa tiến trình và tài nguyên, nhưng:

- Mỗi process có thể **tiêu tốn quota hợp lệ rất lớn**, gây cạnh tranh tài nguyên nếu không giới hạn.
- Các chương trình có quyền cao hoặc driver lỗi có thể gây tác động rộng hơn chương trình user thông thường.
- **Shared memory** cho phép chia sẻ có chủ đích nhưng đòi hỏi đồng bộ.
- Các lỗ hổng phần mềm/hardware hoặc cấu hình sai có thể phá giả định bảo vệ.
- File được phép đọc vẫn có thể chứa dữ liệu nhạy cảm mà ứng dụng phải xử lý đúng.
- Network traffic đã được socket nhận vẫn có thể độc hại đối với parser.

Do vậy **process isolation không đồng nghĩa sandbox hoàn hảo**, và sandbox không thay thế kiểm thử, cập nhật bảo mật hoặc thiết kế quyền tối thiểu.

### 26.1. Một chương trình lỗi có làm hỏng chương trình khác?

Trong mô hình protected memory điển hình, một lỗi truy cập địa chỉ trong process thường không trực tiếp ghi đè không gian địa chỉ private của process khác. Tuy nhiên:

- Cả hai có thể dùng chung **file/dữ liệu/DB** và một chương trình có quyền có thể ghi thay.
- Một process có thể tạo **áp lực CPU/RAM/I/O** ảnh hưởng độ trễ chung.
- Một lỗi trong kernel/driver hoặc tài nguyên được chia sẻ có thể có phạm vi nghiêm trọng hơn.

Không suy từ “bộ nhớ riêng” ra “mọi tác động đều riêng”.

## 27. Phân biệt bảo đảm và chính sách cụ thể của từng OS

Linux, Windows, macOS, Android, iOS, RTOS và những hệ nhúng cùng phải quản lý tài nguyên nhưng có API, kiến trúc và chính sách khác nhau.

### 27.1. Một số điểm chung

- Cung cấp môi trường thực thi và abstraction tài nguyên.
- Phối hợp CPU, bộ nhớ và I/O.
- Có cơ chế quyền và xử lý lỗi.
- Cung cấp giao diện hệ thống cho chương trình.

### 27.2. Những khác biệt quan trọng

| Khía cạnh | Linux/Unix-like điển hình | Windows điển hình |
| --- | --- | --- |
| Định danh tiến trình | PID, process credentials | PID, access token/handle |
| Tài nguyên mở | File descriptor | Handle với nhiều loại đối tượng |
| Filesystem path | `/`, mount và permission theo cơ chế hệ thống | Drive/volume, ACL và naming rules tương ứng |
| Tạo process | API như `fork/exec` hoặc `posix_spawn` tùy nền tảng | API tạo process theo Win32/NT |
| I/O readiness/completion | `select/poll/epoll/kqueue` ở các OS khác nhau | Các API I/O completion phù hợp, ví dụ IOCP |
| Quản lý nhóm tài nguyên | cgroup trên Linux, quota/cơ chế khác | Job Objects và cơ chế quản trị tương ứng |

Không nên coi bảng là một danh sách đầy đủ hoặc xem `kqueue` là thành phần của Linux: `kqueue` phổ biến ở các hệ BSD/macOS, trong khi Linux thường có `epoll`.

### 27.3. RTOS chú trọng tính dự đoán được

Một hệ điều hành thời gian thực (**Real-Time OS — RTOS**) thường chú trọng thời hạn và hành vi lập lịch **có thể phân tích giới hạn**, chứ không phải luôn đạt throughput cao nhất. Một chương trình hoàn thành rất nhanh **trung bình** nhưng đôi khi trễ deadline nghiêm trọng có thể không phù hợp hệ thời gian thực.

### 27.4. Hệ điều hành di động bổ sung vòng đời ứng dụng

OS di động thường có chính sách nghiêm ngặt về **pin, quyền cảm biến, hoạt động nền, bộ nhớ và lifecycle**. Ứng dụng có thể bị tạm dừng hoặc dọn khi không còn foreground; lập trình viên cần lưu state và xử lý khôi phục theo API của nền tảng.

## 28. Quan sát tài nguyên: chọn chỉ số theo câu hỏi

Đo hệ thống cần xác định **đang quan sát CPU, RAM, địa chỉ ảo, I/O, mạng, PID hay cgroup**, và số liệu là **current, peak, cumulative hay rate**.

### 28.1. Công cụ Linux thường gặp

| Công cụ hoặc nguồn | Câu hỏi thường trả lời | Lưu ý |
| --- | --- | --- |
| `ps` | Process nào đang chạy, PID, trạng thái và thông tin tài nguyên? | Một ảnh chụp tại thời điểm đọc |
| `top`/`htop` | Tác vụ CPU/RAM thay đổi theo thời gian? | Định nghĩa cột tùy công cụ |
| `/proc/<pid>/status` | VmRSS, VmSize, thread count và nhiều trường process? | Thống kê không nhất thiết nguyên tử |
| `/proc/<pid>/fd` | Process có những FD nào đang mở? | Cần quyền đọc |
| `free` và `/proc/meminfo` | RAM host, available, cache, swap? | Host không đồng nghĩa cgroup |
| `df` | Filesystem còn bao nhiêu dung lượng? | Có thể chịu quota và mount riêng |
| `du` | Các cây thư mục đang chứa bao nhiêu dữ liệu theo phép đo? | Không tự bằng số block đã cấp cho FS |
| `ss` | Socket và kết nối mạng theo trạng thái? | Không thay thế phân tích ứng dụng |
| `vmstat` | Một số thống kê process, memory, paging và CPU? | Các trường/tốc độ phụ thuộc chế độ |
| `iostat` (nếu có) | Lưu lượng, thời gian, tải thiết bị I/O? | Thường là công cụ ngoài bộ tối thiểu |
| `/sys/fs/cgroup` | Quota, memory.current, cpu.max và sự kiện của nhóm? | Phải dùng đúng cgroup |

### 28.2. Ví dụ một số lệnh Linux (chỉ đọc)

```bash
# Thông tin chung về process ở các cột phù hợp:
ps -eo pid,ppid,comm,stat,%cpu,%mem,rss,vsz

# RAM toàn host:
free -h

# Dung lượng filesystem theo điểm mount:
df -h

# Socket đang lắng nghe, nếu đủ quyền sẽ có thông tin process:
ss -lnt
```

Một số lệnh có thể thiếu trên bản Linux tối giản hoặc trong container. `ps` hiển thị `%CPU` theo quy ước công cụ và khoảng quan sát; trên hệ nhiều lõi, cách chuẩn hóa có thể làm giá trị vượt 100% hoặc khiến tổng khác kỳ vọng.

### 28.3. Windows và macOS

**Windows:** Task Manager, Resource Monitor, Performance Monitor, Event Viewer, PowerShell và các công cụ chuyên sâu có thể quan sát process, working set, private bytes, I/O, socket và tài nguyên Job Object.

**macOS:** Activity Monitor, các công cụ dòng lệnh như `ps`, `top`, `vm_stat`, `lsof` hoặc công cụ profiler có thể quan sát memory pressure, CPU, I/O và process.

Những cột có tên **gần giống nhau** không nhất thiết tính theo cùng định nghĩa; luôn xem **tài liệu công cụ, OS version và scope đo**.

### 28.4. Vì sao một biểu đồ không đủ?

Ví dụ “CPU thấp nhưng request chậm” có thể do:

- Đợi mạng/DB.
- Lock contention, I/O chậm, queue quá dài.
- Worker bị quota throttling, một số tác vụ không có cơ hội chạy.
- Thread blocked hoặc deadlock.

Ngược lại, “CPU 100%” có thể là batch job sử dụng CPU đúng mục đích. Cần kết hợp **throughput, latency, CPU time, wait time, memory pressure và error rate**.

## 29. Ví dụ thực hành: đọc thông tin tài nguyên bằng Python

Không cần quyền quản trị để quan sát một số thông tin của **chính process hiện tại**. Những ví dụ sau có phạm vi rõ ràng và không sửa tệp hệ thống.

### 29.1. Thông tin process và thư mục hiện tại

```python
import os
import platform


def describe_context() -> dict[str, object]:
    return {
        "os": platform.system(),
        "platform_release": platform.release(),
        "pid": os.getpid(),
        "cwd": os.getcwd(),
        "logical_cpus_reported": os.cpu_count(),
    }


context = describe_context()
assert isinstance(context["pid"], int)
assert context["pid"] > 0
print(context)
```

**CWD là trạng thái của process**, thường ảnh hưởng cách giải đường dẫn tương đối. Nếu ứng dụng thay `os.chdir`, các đoạn mã cùng dùng đường dẫn tương đối có thể bị ảnh hưởng; vì vậy việc dùng đường dẫn tuyệt đối hoặc đưa thư mục gốc qua cấu hình thường rõ ràng hơn.

### 29.2. CPU time khác wall time

```python
import time


def cpu_and_wall_example() -> None:
    wall_start = time.perf_counter()
    cpu_start = time.process_time()

    time.sleep(0.10)

    wall_elapsed = time.perf_counter() - wall_start
    cpu_elapsed = time.process_time() - cpu_start

    print("Wall seconds:", wall_elapsed)
    print("CPU seconds:", cpu_elapsed)


cpu_and_wall_example()
```

- **Wall time** là thời gian trôi qua ngoài đời của đoạn công việc.
- **CPU time** đo thời gian CPU được hạch toán cho process theo API, không bao gồm toàn bộ thời gian ngủ/chờ I/O.

Với đoạn `sleep`, wall time thường tăng rõ rệt trong khi CPU time có thể tăng rất ít. Nhưng không nên viết assertion số giây chính xác vì OS còn lịch CPU, overhead đo và nhiễu hệ thống.

### 29.3. Kiểm tra giới hạn FD trên POSIX (nếu hỗ trợ)

```python
# Chỉ dùng trên hệ Unix-like có module resource.
try:
    import resource
except ImportError:
    print("Không có module resource trên nền tảng này")
else:
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    print("FD soft limit:", soft)
    print("FD hard limit:", hard)
```

Giá trị giới hạn không nói **hiện đang mở bao nhiêu FD**. Cũng không nên tự ý nâng giới hạn mà không điều tra vòng đời file/socket và năng lực hệ thống.

## 30. Một request web đi qua những abstraction OS nào?

Xét chức năng **học viên nộp một bài tập** qua giao diện web. Một lần nộp đi qua nhiều tầng:

```mermaid
sequenceDiagram
    participant U as Browser
    participant N as Network stack OS
    participant S as Server process
    participant R as Runtime/Worker
    participant D as Database process
    participant F as Filesystem/Storage
    U->>N: TCP/TLS/HTTP bytes (theo các tầng)
    N->>S: Socket readable / nhận bytes
    S->>R: Parse, xác thực, kiểm tra nghiệp vụ
    R->>D: Request dữ liệu qua socket/IPC
    D->>F: Ghi log/trang dữ liệu theo DB/OS
    F-->>D: Trạng thái I/O theo hợp đồng
    D-->>R: Commit success hoặc lỗi
    R-->>S: Kết quả ứng dụng
    S->>N: Trả HTTP response
    N-->>U: Response bytes
```

Sơ đồ **không cố mô tả mọi syscall**: TLS có thể ở userspace hoặc offload; DB dùng bộ đệm và cơ chế bền vững riêng; kernel có thể không thực hiện I/O đĩa đồng bộ tại mỗi lệnh DB. Tình huống minh họa mối liên hệ giữa **socket, process, thread, CPU, RAM, file, disk và quyền truy cập**.

### 30.1. Mỗi bước dùng tài nguyên nào?

| Bước | Abstraction OS | Rủi ro/điểm nghẽn |
| --- | --- | --- |
| Mở kết nối từ browser | Socket/network stack | Timeout, packet loss, backlog đầy |
| Server nhận request | FD/socket + scheduler | Worker không được lập lịch, FD limit |
| Parse JSON, xác thực | CPU + virtual memory | CPU tăng, payload quá lớn |
| Lấy tiến độ từ DB | Network/IPC + DB process | Lock, connection pool, query chậm |
| Cập nhật và commit | File/storage + DB transaction | I/O latency, hết chỗ, xung đột |
| Trả response | Socket + buffer | Client ngắt kết nối, timeout |
| Gửi thông báo tiếp | Queue/socket/process khác | Giao lại, lỗi mạng, trùng thông báo |

### 30.2. “Request đã thành công” thuộc tầng nào?

Nếu API trả HTTP 200 ngay khi mới **đưa công việc vào queue**, nhưng chưa lưu bài nộp thành công, ứng dụng phải công bố đó là **“đã nhận xử lý”**, không được tự đồng nhất với “đã lưu bền vững”.

OS cung cấp cơ chế I/O/IPC, nhưng tính **đúng của trạng thái nghiệp vụ** do database và ứng dụng xác định theo hợp đồng.

### 30.3. Vì sao error handling cần biết tầng?

- `PermissionError` khi mở file: điều tra quyền process, đường dẫn, sandbox, mount.
- `ConnectionRefusedError`: dịch vụ đích có thể không lắng nghe hoặc bị policy chặn; cần quan sát network/listener.
- `TimeoutError`: không nhất thiết host chết; có thể nghẽn queue hoặc mạng.
- `MemoryError`: khác với OOM kill của cgroup.
- DB báo conflict: vấn đề **transaction/phiên bản nghiệp vụ**, không tự là lỗi scheduler.

Người vận hành cần ánh xạ triệu chứng tới **tài nguyên và abstraction cụ thể**, không đặt mọi lỗi vào một nhóm “hệ điều hành có vấn đề”.

## 31. Case study: chạy 500 công việc tải dữ liệu cùng lúc

Giả sử dịch vụ cần tải 500 tệp nhỏ từ các server khác nhau. Có vài cách:

1. **Tuần tự:** tải tệp A xong mới tải B; dễ suy luận nhưng có thể tốn thời gian chờ I/O.
2. **Mỗi tệp một thread:** tận dụng blocking I/O, nhưng có overhead stack, FD, scheduling và connection.
3. **Event loop bất đồng bộ:** một hoặc ít thread có thể đợi nhiều socket; cần API I/O không chặn và quản lý số tác vụ.
4. **Worker pool giới hạn:** cố định số tải đồng thời, đặt queue và chính sách retry/backpressure.

### 31.1. OS không tự chọn concurrency nghiệp vụ thay bạn

Scheduler điều phối thread, nhưng không tự biết “mỗi website chỉ được tối đa 5 request đồng thời” hay “chỉ tải tổng cộng 500 MiB vào RAM”. Ứng dụng phải đặt:

- Concurrency limit.
- Per-request timeout.
- Tổng kích thước buffer/batch.
- Retry và cancellation.
- Connection pool và giới hạn FD.

### 31.2. Công thức ngân sách gần đúng

Giả sử N tác vụ đồng thời, mỗi tác vụ giữ trung bình B byte buffer đầu vào, bỏ qua overhead:

\[
M_{\text{buffers}} \approx N \times B.
\]

Với N = 500 và B = 2 MiB:

\[
M_{\text{buffers}} \approx 1000\ \text{MiB}.
\]

Đây chỉ là **payload buffer**, chưa gồm runtime, kernel socket buffers, metadata, thread stacks, queue và bộ nhớ khác. Nếu container limit 512 MiB, thiết kế giữ 2 MiB cho mỗi tác vụ đồng thời có nguy cơ vượt ngân sách. Giảm số tác vụ đồng thời hoặc xử lý streaming có thể phù hợp hơn.

### 31.3. Little's Law và hàng đợi

Trong hệ ổn định với phạm vi đo nhất quán, một quan hệ thường dùng trong phân tích hệ thống là:

\[
L = \lambda W,
\]

trong đó L là số công việc trung bình trong hệ, \(\lambda\) là tốc độ hoàn thành/đến trung bình trong trạng thái ổn định, W là thời gian trung bình mỗi công việc ở trong hệ. Công thức **không** cho phép suy rằng cứ mở vô hạn worker thì latency giảm; nó giúp nhận diện sự liên hệ giữa **số việc đang chờ, tốc độ và độ trễ**.

### 31.4. CPU vs I/O-bound

| Workload | Giới hạn hay gặp | Cách tiếp cận |
| --- | --- | --- |
| Tính toán số học nặng | CPU / bộ nhớ / cache CPU | Thuật toán hiệu quả, worker/process phù hợp, profiling |
| Chờ HTTP/DB | Network/I/O latency | Concurrency có giới hạn, async I/O hoặc pool |
| Nhiều ghi file nhỏ | FS metadata / storage IOPS | Batch, thiết kế lưu trữ đúng |
| Truyền payload lớn | Bandwidth / bộ đệm RAM | Streaming, chunk, backpressure |
| Nhiều process khởi động | RAM, FD, context switch | Pool, tái sử dụng process, giới hạn |

Phân loại CPU-bound/I/O-bound là **bước đầu**, không phải quy tắc tuyệt đối; một tác vụ thường có cả parse, network và DB.

## 32. Khi một chương trình bị chậm, nên tìm tài nguyên nào?

Đừng bắt đầu bằng việc tăng RAM hoặc CPU mù quáng. Một chuỗi kiểm tra:

1. **Tải và phạm vi:** request nào chậm, process/container nào, thời điểm nào?
2. **CPU:** runnable nhưng thiếu CPU, bị quota throttle hay thực sự CPU-bound?
3. **Memory:** pressure, swap, page faults, OOM, kích thước batch?
4. **I/O:** hàng đợi đĩa, latency filesystem, network RTT/bandwidth?
5. **Lock/IPC:** thread đang blocked trên mutex/queue/DB transaction?
6. **Quota:** FD, PID, connection, disk space, memory.max/cpu.max?
7. **Code ứng dụng:** vòng lặp, query, serialization, cache, retry storm?
8. **Kết quả:** thay đổi một yếu tố và đo lại cùng metric, cùng workload.

### 32.1. Một cây quyết định giản lược

```mermaid
flowchart TD
    S["Request chậm"] --> C{"CPU có bận hoặc bị throttle?"}
    C -->|Có| CPU["Profile CPU, thuật toán, quota và số worker"]
    C -->|Không rõ/Không| W{"Luồng đang chờ gì?"}
    W -->|I/O| IO["Đo mạng, DB, file, socket queue"]
    W -->|Lock| LOCK["Xem contention, deadlock, thứ tự khóa"]
    W -->|Memory| MEM["Đo pressure, swap, RSS/cgroup"]
    W -->|Khác| TRACE["Tracing theo request và thời gian thực thi"]
```

Đây là **gợi ý định hướng**, không phải bộ chẩn đoán tự động. Có thể có nhiều điểm nghẽn cùng lúc, và giới hạn một tài nguyên có thể biểu hiện thành các triệu chứng ở tài nguyên khác.

### 32.2. Tín hiệu thường bị hiểu sai

| Tín hiệu | Kết luận vội | Giải thích đúng hơn |
| --- | --- | --- |
| CPU thấp | CPU không liên quan | Task có thể bị chờ I/O/lock hoặc quota |
| Free RAM thấp | Máy hết RAM | Cache có thể thu hồi; xem available/pressure |
| RSS lớn | Memory leak | Có thể có shared pages/cache/allocator |
| VMS rất lớn | Process đã dùng tương ứng RAM vật lý | VMS gồm vùng ảo chưa resident |
| Disk space còn | File luôn ghi được | Có thể hết inode, quota hoặc permission |
| Socket có kết nối | Ứng dụng đã xử lý request | Network connection chỉ là một tầng |
| HTTP trả 200 | Mọi side effect đã hoàn tất | Phụ thuộc hợp đồng API và transaction |
| Container có 4 CPU hiện diện | Được phép dùng trọn 4 CPU | Có thể bị affinity/quota hạn chế |

## 33. Các bảo đảm OS không tự cung cấp cho nghiệp vụ

Hệ điều hành là nền tảng mạnh nhưng không thể hiểu các quy tắc như “mỗi học viên chỉ được nhận một chứng chỉ”, “điểm phải nằm trong [0,100]” hay “thông báo không được gửi hai lần”.

### 33.1. Tính nguyên tử

Kernel có thể cung cấp các thao tác nguyên tử nhất định theo API, nhưng một quy trình **ghi DB + gửi email + ghi file log** không trở thành một giao dịch nguyên tử chỉ vì mọi bước chạy trên cùng máy.

### 33.2. Tính bền vững

`write` vào file có thể đi vào bộ đệm userspace/kernel. Một ứng dụng cần cam kết độ bền phải hiểu các tầng **flush/fsync, rename, journal, DB commit, thiết bị và hệ thống tập tin**. Các bảo đảm khác nhau giữa OS và filesystem; không thể khẳng định “đã gọi write thì mất điện vẫn an toàn”.

### 33.3. Thứ tự và tính đúng đồng thời

Scheduler không tự bảo đảm hai request cập nhật một bản ghi DB theo thứ tự ý nghĩa nghiệp vụ. Ứng dụng/DB phải thiết kế **transaction, lock, version hoặc cơ chế kiểm soát cạnh tranh**.

### 33.4. Timeout và retry

OS cung cấp timer, socket, interrupt, nhưng không biết một HTTP request có **idempotent** hay không. Retry sau timeout có thể gửi thao tác thanh toán hai lần nếu ứng dụng thiếu khóa idempotency hoặc transaction phù hợp.

### 33.5. Security business logic

Kernel có thể kiểm tra quyền file/socket theo process identity, nhưng không biết một tài khoản có được xem **bảng điểm của lớp khác** hay không. Lớp ứng dụng phải có quy tắc authorization của dữ liệu nghiệp vụ.

### 33.6. Resource leak trong ứng dụng

OS có thể thu hồi nhiều tài nguyên sau khi process kết thúc, nhưng một server **chạy liên tục và quên đóng FD, không giới hạn cache** vẫn có thể làm cạn tài nguyên **trước khi bị dừng**.

## 34. Ba thí nghiệm nhỏ để quan sát abstraction của OS

Các thí nghiệm dưới đây chỉ tạo process/file tạm hoặc quan sát thời gian; chúng không yêu cầu quyền root và tránh sửa file ngoài thư mục tạm của ví dụ.

### 34.1. Thí nghiệm A — Cùng chương trình, PID khác nhau

```python
import os
import subprocess
import sys

parent_pid = os.getpid()
child = subprocess.run(
    [sys.executable, "-c", "import os; print(os.getpid())"],
    capture_output=True,
    text=True,
    check=True,
    timeout=10,
)
child_pid = int(child.stdout.strip())
assert parent_pid != child_pid

print("Parent:", parent_pid)
print("Child:", child_pid)
```

**Quan sát:** cùng interpreter thực thi code Python nhưng process có PID riêng. PID có thể được hệ điều hành **tái sử dụng ở những thời điểm khác**, nên không coi số PID là định danh toàn cục vĩnh viễn của một tác vụ.

### 34.2. Thí nghiệm B — File là abstraction tên và handle

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as folder:
    path = Path(folder) / "data.bin"
    with path.open("wb") as writer:
        writer.write(b"ABC")

    with path.open("rb") as reader:
        first = reader.read(1)
        remaining = reader.read()

    assert first == b"A"
    assert remaining == b"BC"
```

**Quan sát:** file được OS/filesystem trình bày như dãy byte có offset, trong khi code không cần biết block vật lý hay controller. Offset tăng theo thao tác đọc; người gọi có thể yêu cầu seek nếu file/handle hỗ trợ.

### 34.3. Thí nghiệm C — Sleep khác CPU time

```python
import time

cpu_before = time.process_time()
wall_before = time.monotonic()

time.sleep(0.1)

cpu_used = time.process_time() - cpu_before
wall_used = time.monotonic() - wall_before

print(f"CPU {cpu_used:.6f}s; Wall {wall_used:.6f}s")
assert cpu_used >= 0
assert wall_used >= 0
```

**Quan sát dự kiến:** wall elapsed thường tăng gần hoặc hơn khoảng sleep, còn CPU time của process thấp hơn nhiều nếu không có việc nền. Không áp một ngưỡng tuyệt đối lên mọi nền tảng và môi trường tải nặng; mục đích là phân biệt **thời gian chờ với thời gian thực thi CPU**.

### 34.4. Cách ghi báo cáo

| Thí nghiệm | Metric/câu hỏi | Kết luận dựa trên quan sát |
| --- | --- | --- |
| A | PID cha và con | Process khác nhau; PID chỉ có phạm vi và vòng đời |
| B | Byte được đọc theo offset | File abstraction độc lập khỏi block vật lý |
| C | CPU time và wall time | Chờ lịch/I/O không tự tiêu thụ CPU tương ứng |

Không kết luận sâu về hiệu năng chỉ bằng một lần chạy; thí nghiệm là cách xác nhận **ngữ nghĩa abstraction**, không phải benchmark toàn bộ OS.

## 35. Bài tập vận dụng có đáp án

### Bài 1 — Abstraction và tài nguyên thật

**Đề:** Một laptop có 4 lõi CPU vật lý và đang chạy 20 process. Có phải OS đã tạo 20 lõi CPU vật lý cho 20 process không?

**Đáp án:** **Không.** OS tạo/trừu tượng hóa **bối cảnh thực thi** và điều phối những thread của process trên số CPU hữu hạn bằng scheduler. Với nhiều lõi có thể có song song, nhưng không có một CPU vật lý riêng cho mỗi process.

### Bài 2 — Cơ chế và chính sách

**Đề:** Trong ba khái niệm “process”, “context switch”, “ưu tiên tác vụ tương tác”, đâu là abstraction, mechanism và policy?

**Đáp án:** **Process** là abstraction thực thi có tài nguyên; **context switch** là mechanism chuyển CPU giữa các ngữ cảnh; **ưu tiên tác vụ tương tác** là một policy lập lịch.

### Bài 3 — CPU busy và blocked

**Đề:** Một server đang chờ kết quả query DB trong 2 giây. Trong 2 giây đó, thread phải chiếm một lõi CPU liên tục không?

**Đáp án:** Không nhất thiết. Với I/O blocking thông thường, thread có thể được đặt ở trạng thái **waiting/blocked**, để CPU chạy tác vụ khác. Wall time vẫn trôi qua, nhưng CPU time của thread/process có thể tăng ít.

### Bài 4 — Multitasking và parallelism

**Đề:** Một lõi CPU chạy xen kẽ A và B. Có gọi là hai tác vụ chạy song song theo nghĩa cùng lúc trên hai lõi không?

**Đáp án:** **Không.** Đây là **concurrency/multitasking qua xen kẽ thời gian**, không phải parallelism thực sự trên hai lõi tại cùng thời điểm.

### Bài 5 — Process khác file executable

**Đề:** Hai cửa sổ ứng dụng đều khởi chạy từ cùng một executable. Chúng có luôn cùng PID và cùng vùng heap không?

**Đáp án:** Không. Nếu là hai process riêng, mỗi process có **PID và không gian địa chỉ ảo riêng** theo hệ thống, dù có thể chia sẻ trang mã/thư viện và các tài nguyên được chia sẻ có chủ đích.

### Bài 6 — Process và thread

**Đề:** Trong một process có hai thread, chúng thường chia sẻ gì và có gì riêng?

**Đáp án:** Chúng thường chia sẻ **không gian địa chỉ, dữ liệu heap và bảng handle** của process, còn có **stack và trạng thái điều khiển** riêng. Cần đồng bộ khi cùng sửa dữ liệu mutable.

### Bài 7 — Race condition

**Đề:** Hai thread cùng chạy `balance = balance - amount`. OS có tự biết nghiệp vụ không được chi tiêu vượt số dư không?

**Đáp án:** Không. OS lập lịch và cung cấp primitives đồng bộ, nhưng quy tắc nghiệp vụ và thao tác cập nhật nguyên tử phải do ứng dụng/DB thiết kế. Cần transaction, lock hoặc kiểm soát phiên bản phù hợp.

### Bài 8 — Deadlock

**Đề:** Thread A giữ Lock X chờ Y; B giữ Y chờ X. Tăng số lõi CPU có chắc giải quyết được không?

**Đáp án:** **Không.** Hai thread chờ một chu trình phụ thuộc; cần thay chính sách khóa, thống nhất thứ tự lấy khóa hoặc cơ chế ngăn/phát hiện/khôi phục phù hợp.

### Bài 9 — Không gian địa chỉ ảo

**Đề:** Một process ánh xạ 8 GiB địa chỉ ảo nhưng chỉ có 200 MiB resident. Có thể kết luận nó dùng 8 GiB RAM vật lý không?

**Đáp án:** Không. VMS và RSS là **hai phép đo khác nhau**. Vùng ánh xạ chưa truy cập hoặc chưa resident có thể chiếm địa chỉ ảo nhưng không sử dụng tương ứng 8 GiB RAM vật lý.

### Bài 10 — Hai process và cùng địa chỉ ảo

**Đề:** Process A và B đều có con trỏ mang giá trị địa chỉ ảo `0x1000`. Có nghĩa cả hai chắc chắn đang truy cập cùng một byte vật lý không?

**Đáp án:** **Không.** Mỗi process có mapping không gian địa chỉ riêng. Chỉ khi được hệ thống **ánh xạ chung có chủ đích** thì hai địa chỉ ảo có thể trỏ đến cùng trang vật lý.

### Bài 11 — Page fault

**Đề:** Một chương trình `mmap` tệp lớn, lần đầu đọc một trang gây page fault. Đây có chắc là lỗi chương trình không?

**Đáp án:** Không. Page fault có thể là thao tác bình thường để OS làm resident trang hoặc xử lý mapping. Chỉ những fault vi phạm bảo vệ/không thể xử lý mới có thể dẫn tới lỗi thực thi.

### Bài 12 — RAM free thấp

**Đề:** Linux báo `MemFree` thấp nhưng `MemAvailable` cao và dịch vụ không bị pressure. Có đủ cơ sở gọi là thiếu RAM không?

**Đáp án:** Chưa. Hệ thống có thể dùng RAM làm page cache có thể thu hồi. Cần xem **available memory, pressure, swap, lỗi phân bổ và hiệu năng**.

### Bài 13 — File khác block device

**Đề:** Tại sao chương trình đọc `report.csv` không phải tự chọn block vật lý trên SSD?

**Đáp án:** **Filesystem** cung cấp abstraction file, directory, path và metadata; OS/filesystem/driver quản lý việc ánh xạ dữ liệu tới block và thiết bị theo cơ chế tương ứng.

### Bài 14 — Đường dẫn tương đối

**Đề:** Hai process cùng gọi `open("data.txt")` nhưng CWD khác nhau. Có chắc đọc cùng một file không?

**Đáp án:** **Không.** Đường dẫn tương đối được giải từ **current working directory** và namespace filesystem của process; thêm mount/namespace/container có thể khiến cùng chuỗi path trỏ tới đối tượng khác.

### Bài 15 — File descriptor và tài nguyên

**Đề:** Server mở socket mới cho từng request nhưng quên đóng mọi socket sau khi hoàn tất. Kể cả còn nhiều RAM, lỗi gì có thể xuất hiện?

**Đáp án:** Có thể hết **FD/handle limit**, socket, connection/buffer hoặc các giới hạn liên quan. Ví dụ POSIX có lỗi `EMFILE` khi process mở quá nhiều FD. Cần sửa **vòng đời đóng tài nguyên** và quan sát số descriptor mở.

### Bài 16 — Pipe và ranh giới message

**Đề:** Một chương trình ghi hai bản tin JSON liên tiếp vào pipe. Reader có bảo đảm hai lần `read` trả đúng từng bản tin không?

**Đáp án:** **Không.** Pipe là luồng bytes, cần **framing** bằng length prefix, delimiter hoặc protocol để xác định ranh giới bản tin. Tương tự, TCP không bảo đảm mỗi `send` ứng với một `recv`.

### Bài 17 — Socket và HTTP

**Đề:** Kernel cung cấp socket TCP, vậy kernel có tự kiểm tra JWT, JSON schema và quyền học viên xem điểm không?

**Đáp án:** Thông thường **không**. Đây là trách nhiệm của lớp ứng dụng, middleware hoặc thư viện giao thức. OS cung cấp network stack và cơ chế tài nguyên/bảo vệ ở tầng của nó.

### Bài 18 — Timer

**Đề:** Chương trình dùng `time.sleep(0.1)`. Có thể khẳng định chính xác sau 100.000 microsecond nó sẽ được scheduler chạy lại không?

**Đáp án:** Không. Timer/wakeup và scheduling chịu ảnh hưởng độ phân giải, tải CPU và chính sách OS. `sleep` không phải deadline thực thi cứng tuyệt đối.

### Bài 19 — Monotonic và wall clock

**Đề:** Dùng đồng hồ nào để đo thời gian một truy vấn? Dùng đồng hồ nào để ghi ngày giờ nộp bài?

**Đáp án:** Đo **duration/timeout** nên dùng clock **monotonic** phù hợp. Ghi ngày giờ có ý nghĩa lịch/dịch vụ nên dùng **wall clock** theo timezone/quy tắc hệ thống. Không dùng giá trị monotonic như timestamp lịch.

### Bài 20 — IPC và shared memory

**Đề:** Hai process chia sẻ một vùng nhớ qua shared memory. Có cần cơ chế đồng bộ khi cùng sửa một biến đếm nhiều bước không?

**Đáp án:** Có, nếu nhiều phép đọc/sửa/ghi cùng lúc có thể xung đột. Shared memory chỉ tạo **khả năng cùng truy cập**, không tự bảo đảm thao tác nghiệp vụ nguyên tử.

### Bài 21 — Authentication và authorization

**Đề:** OS xác nhận process chạy dưới user `student`. Điều đó có tự chứng minh user này được xem điểm của mọi học viên không?

**Đáp án:** Không. OS identity là một tầng. Quyền **xem dữ liệu nghiệp vụ của từng học viên/lớp** phải được ứng dụng xác thực và phân quyền theo hợp đồng, ngoài những quyền OS.

### Bài 22 — Container và kernel

**Đề:** Hai container Linux thông thường trên cùng host có tự mang hai kernel Linux độc lập không?

**Đáp án:** **Không.** Container hệ điều hành thường **chia sẻ host kernel**, dùng namespace/cgroup và các cơ chế khác để cô lập góc nhìn/giới hạn. VM điển hình có **guest OS/kernel** riêng.

### Bài 23 — CPU quota

**Đề:** Trong container, `os.cpu_count()` trả 16, nhưng CPU quota tương đương 2 lõi. Có nên mặc định khởi 16 worker CPU-bound vì `cpu_count=16` không?

**Đáp án:** Không nên suy như vậy. Số logical CPU nhìn thấy **có thể khác capacity được cấp**. Cần xem quota, affinity, tải, overhead và đo throughput/latency trước khi quyết định worker count.

### Bài 24 — Container OOM

**Đề:** Host còn 20 GiB RAM nhưng container memory.max là 1 GiB và bị OOM kill. Có mâu thuẫn không?

**Đáp án:** Không. **Giới hạn của cgroup/container độc lập với lượng RAM host còn lại** theo cơ chế kiểm soát. Container có thể vượt giới hạn riêng và bị xử lý OOM.

### Bài 25 — Disk đầy hay RAM đầy?

**Đề:** `write` báo “No space left on device” trong khi hệ thống báo còn RAM. Cần xem tài nguyên nào?

**Đáp án:** Trước hết xem **dung lượng filesystem, inode/quota, mount/volume** và trạng thái lưu trữ; đây là vấn đề khác với thiếu RAM resident.

### Bài 26 — Độ bền của `write`

**Đề:** Một hàm ghi bytes ra file và trả thành công. Có thể hứa dữ liệu chắc chắn sống sót sau mọi mất điện không?

**Đáp án:** Không. Cần hiểu **buffering, flush/fsync, filesystem, journal, transaction và đặc tính thiết bị**. Lời hứa bền vững phải dựa trên hợp đồng cụ thể của hệ thống lưu trữ.

### Bài 27 — Chậm vì I/O

**Đề:** Request mất 3 giây nhưng CPU time chỉ tăng 10 ms. Nêu ba hướng điều tra trước khi tăng CPU.

**Đáp án:** **DB/network latency**, đợi disk I/O hoặc **lock/queue** là các khả năng. Cũng cần xem quota/throttling và tracing theo request. CPU thấp không có nghĩa ứng dụng không có bottleneck.

### Bài 28 — Workload quá tải

**Đề:** Một chương trình tạo 10.000 thread tải URL, mỗi thread giữ 1 MiB buffer. Tại sao vấn đề không chỉ là “OS sẽ tự lập lịch”?

**Đáp án:** Chỉ riêng payload buffer lý tưởng đã khoảng **10.000 MiB**, chưa kể stack, descriptor, kernel buffers và scheduler overhead. Ứng dụng cần **concurrency limit, backpressure, streaming và timeout**, OS không tự suy ra giới hạn nghiệp vụ phù hợp.

### Bài 29 — CPU-bound hay I/O-bound?

**Đề:** (a) Tính số nguyên tố cỡ lớn; (b) đợi hàng nghìn HTTP response. Nhóm tài nguyên hạn chế điển hình khác nhau thế nào?

**Đáp án:** (a) thường nặng **CPU/thuật toán**; (b) thường nặng **latency/network/I/O và quản lý nhiều kết nối**. Kỹ thuật concurrency thích hợp, số worker và giới hạn RAM khác nhau; cả hai vẫn có thể xuất hiện nhiều bottleneck kết hợp.

### Bài 30 — OS và tính đúng nghiệp vụ

**Đề:** OS cung cấp bộ khóa mutex và socket đáng tin theo API. Có tự bảo đảm một học viên chỉ nhận đúng một chứng chỉ khi hai request đến đồng thời không?

**Đáp án:** **Không.** Ứng dụng/DB cần đặc tả **bất biến duy nhất** và cơ chế cập nhật nguyên tử, chẳng hạn khóa/transaction/unique constraint hoặc idempotency key phù hợp.

## 36. Những hiểu nhầm thường gặp

| Hiểu nhầm | Vì sao sai hoặc thiếu? | Cách hiểu đúng |
| --- | --- | --- |
| OS là một giao diện desktop | Kernel và dịch vụ hệ thống vẫn chạy không có GUI | OS cung cấp quản lý tài nguyên và API cho chương trình |
| Một process sở hữu một CPU riêng | CPU được chia qua scheduler | Process là abstraction với luồng thực thi |
| Có nhiều thread là sẽ nhanh hơn | Có overhead, lock, GIL hoặc I/O | Tối ưu theo workload và môi trường |
| Thread và process giống nhau | Phạm vi địa chỉ và tài nguyên khác | Thread thường chia sẻ tài nguyên trong process |
| Mỗi biến Python nằm trực tiếp trên stack | Runtime quản lý object khác ABI native | Phân biệt tên, object, stack và heap theo runtime |
| VMS bằng RAM đã dùng | VMS gồm vùng ảo chưa resident | Dùng RSS/private/PSS khi câu hỏi liên quan RAM resident |
| `del` chắc chắn trả RAM cho OS | Allocator có thể giữ arena | Theo dõi live objects và RSS riêng |
| File là các block mà ứng dụng tự chọn | Filesystem trừu tượng hóa tên và dữ liệu | Dùng file API, FS quản lý block mapping |
| Một lần `write` chắc chắn bền qua mất điện | Có buffer, cache, thiết bị và transaction | Theo hợp đồng flush/commit/durability |
| Mọi FD là file trên ổ | FD có thể trỏ pipe/socket/device | FD là tham chiếu tới tài nguyên đang mở |
| Một lần TCP `send` ứng với một `recv` | TCP là luồng byte | Cần framing ở tầng ứng dụng |
| Kernel tự parse và phân quyền mọi HTTP request | HTTP/JSON thường ở userspace | Ứng dụng cần xử lý giao thức và quyền |
| `sleep` chạy lại đúng thời điểm tuyệt đối | Scheduler/timer có độ trễ | Dùng deadline với dung sai và đo thực tế |
| Shared memory tự thread/process-safe | Đồng thời có thể race | Cần primitives và quy tắc đồng bộ |
| Namespace tạo CPU/RAM mới | Chỉ cô lập góc nhìn/phạm vi | Cgroup/quota và tài nguyên host vẫn quyết định |
| Container có kernel riêng | Container thường chia host kernel | VM điển hình chạy guest kernel riêng |
| Host còn RAM thì container không thể OOM | Cgroup có memory limit riêng | Kiểm tra cgroup usage/limit/events |
| Free RAM thấp nghĩa là lỗi | OS có thể tận dụng page cache | Xem available, pressure và latency |
| CPU thấp là đủ tài nguyên | Process có thể đợi I/O/lock hoặc bị quota | Đo wait state, latency và queue |
| OS tự ngăn trùng giao dịch nghiệp vụ | OS không biết ý nghĩa của “chứng chỉ” | Dùng transaction/unique constraint/idempotency |
| System call không bao giờ thất bại | Quota, permission và lỗi thiết bị | Kiểm tra mã lỗi, thiết kế đường phục hồi |
| Có nhiều worker thì throughput luôn tăng | Cạnh tranh tài nguyên và overhead | Benchmark với giới hạn và tải thật |

## 37. Checklist: giải bài toán bằng tư duy tài nguyên OS

Khi thiết kế hay gỡ lỗi một chương trình, hãy tự kiểm:

1. **Tài nguyên thật:** CPU, RAM, disk, NIC, FD, timer, identity hay một hệ bên ngoài?
2. **Abstraction:** process, thread, address space, file, socket hay transaction DB?
3. **Ranh giới:** thao tác thuộc kernel, runtime, thư viện, ứng dụng hay dịch vụ từ xa?
4. **Phạm vi:** một thread, một PID, nhiều worker, một cgroup/container hay toàn host?
5. **Quota:** có giới hạn CPU, RAM, FD, PID, disk hoặc mạng không?
6. **Ownership:** ai tạo, ai dùng, ai có trách nhiệm đóng/giải phóng?
7. **State:** dữ liệu mutable có bị nhiều thread/process truy cập không?
8. **Đồng bộ:** cần lock, queue, atomic update hay transaction?
9. **I/O semantics:** blocking, nonblocking, readiness hay completion?
10. **Dữ liệu:** file và TCP là byte stream; có cần message framing không?
11. **Memory:** đang đo VMS, RSS, peak, heap hay cgroup usage?
12. **Latency:** tác vụ dùng CPU hay chủ yếu đợi I/O/lock/queue?
13. **Thời gian:** dùng wall clock để timestamp và monotonic để đo duration chưa?
14. **Bền vững:** return success ở mức file API, DB commit hay broker ACK?
15. **Bảo vệ:** ai có quyền OS và quyền nghiệp vụ nào?
16. **Thứ tự:** scheduler/network/queue có bảo đảm thứ tự cần thiết không?
17. **Lỗi:** thiếu quyền, quá quota, timeout, OOM hay lỗi parse/logic?
18. **Cô lập:** container hay VM, kernel chung hay khác, namespace/cgroup nào?
19. **Quan sát:** công cụ đo đúng phạm vi và đơn vị chưa?
20. **Tối ưu:** đã xác định bottleneck và đo lại bằng workload đại diện chưa?

### Bảng tra nhanh: nguồn tài nguyên và abstraction

| Tài nguyên | Cái chương trình nhìn thấy | OS giúp làm gì? |
| --- | --- | --- |
| Lõi CPU | Process/thread, CPU time | Lập lịch, ưu tiên, context switch |
| RAM | Virtual memory, mapping | Dịch trang, bảo vệ, resident/reclaim |
| SSD/HDD | File, directory, path | Filesystem, block I/O, cache, permission |
| Thiết bị | Driver/device API | Giao tiếp, interrupt, DMA, giới hạn quyền |
| Network | Socket, endpoint | Routing/transport/buffers theo stack |
| Thời gian | Clock, timer | Nguồn thời gian, lịch đánh thức |
| Giao tiếp process | Pipe, socket, shared memory | IPC và các primitive đồng bộ |
| Tài khoản | Credentials, ACL, capabilities | Xác thực/quyền hệ thống theo cơ chế |
| Nhóm process | Namespace, cgroup, quota | Cô lập góc nhìn, accounting và throttling |
| Vòng đời | PID, exit status, signal/handle | Tạo, theo dõi và kết thúc tài nguyên |

## 38. Kết luận

Hệ điều hành **quản lý tài nguyên hữu hạn** và **trừu tượng hóa chúng thành những giao diện dễ lập trình**: CPU trở thành process/thread được lập lịch; RAM được trình bày bằng không gian địa chỉ ảo; thiết bị lưu trữ trở thành file/directory; thiết bị I/O hoạt động qua driver và API; mạng được truy cập qua socket; thời gian qua clock/timer; và quyền truy cập được thực thi bằng những ranh giới đặc quyền. OS còn theo dõi **vòng đời, quota, trạng thái chờ, lỗi và việc chia sẻ** giữa nhiều chương trình.

Khi phân tích hành vi của chương trình, cần phân biệt **tài nguyên vật lý, abstraction, cơ chế và chính sách**, cũng như **kernel, thư viện/runtime, ứng dụng và dịch vụ**. Một process có không gian địa chỉ riêng nhưng vẫn chia sẻ CPU và một số trang/tài nguyên; một ứng dụng có thể dùng socket nhưng phải tự định nghĩa thông điệp HTTP; một thao tác ghi file thành công theo API chưa chắc đồng nghĩa giao dịch nghiệp vụ đã bền vững trước mọi sự cố.

Hiểu ranh giới này giúp người học xác định đúng nơi cần giải quyết vấn đề: scheduler/quota khi thiếu CPU, page/memory pressure khi thiếu RAM, filesystem và handle khi lỗi tệp, network stack/socket khi mất kết nối, transaction/lock khi cập nhật đồng thời và quyền OS kết hợp quyền nghiệp vụ khi cần bảo mật. **Hệ điều hành tạo nền tảng để phần mềm chạy an toàn và hiệu quả hơn; tính đúng của từng bài toán vẫn phải được thiết kế trên các hợp đồng mà nền tảng đó thực sự cung cấp.**

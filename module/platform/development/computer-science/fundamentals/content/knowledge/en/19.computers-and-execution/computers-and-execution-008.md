# Phần cứng, hệ điều hành và môi trường thực thi phối hợp như thế nào

Khi ta viết `print("Xin chào")` hoặc nhấn nút “Đăng nhập” trên một ứng dụng, nhiều tầng của máy tính cùng tham gia thực hiện yêu cầu. **CPU** thực thi chỉ thị, **RAM và cache** giữ dữ liệu đang dùng, **hệ điều hành** quản lý tiến trình và quyền tiếp cận tài nguyên, còn **môi trường thực thi** của ngôn ngữ (runtime) cung cấp các quy tắc vận hành phù hợp cho chương trình. Khi cần tệp, màn hình, mạng hay cơ sở dữ liệu, yêu cầu tiếp tục đi qua những giao diện và thiết bị khác.

Ba tầng này **không làm cùng một việc**, cũng không hoạt động hoàn toàn độc lập. CPU không tự hiểu khái niệm “tệp Python”; kernel không tự biết ý nghĩa nghiệp vụ của một đơn hàng; còn Python interpreter không thể tự cho phép một tiến trình truy cập mọi vùng nhớ hoặc thiết bị. Chúng phối hợp nhờ **hợp đồng giao diện, chỉ thị máy, cơ chế bảo vệ, lời gọi hệ thống và những cấu trúc dữ liệu dùng chung theo quy tắc**.

Trong học phần **Máy tính và thực thi** của nền tảng khoa học máy tính, bài này giúp trả lời:

- Một dòng mã nguồn được chuyển thành hoạt động của CPU ra sao?
- Vì sao chương trình cần kernel và các dịch vụ hệ điều hành?
- Process, thread, địa chỉ ảo, cache, system call và runtime liên quan nhau thế nào?
- Khi chương trình đọc tệp, gửi HTTP hoặc truy vấn database, những thành phần nào được sử dụng?
- CPU-bound, memory-bound và I/O-bound khác nhau ra sao?
- Tại sao cùng một chương trình có thể chạy nhanh/chậm hoặc lỗi khác nhau tùy phần cứng, hệ điều hành và môi trường?

Các ví dụ chủ yếu theo **máy tính hiện đại có CPU, hệ điều hành đa nhiệm và bộ nhớ ảo**. Một số thiết bị nhúng, bộ tăng tốc, kernel chuyên dụng và runtime đặc biệt có thiết kế khác; không nên xem mọi sơ đồ dưới đây là ABI hoặc kiến trúc vật lý duy nhất.

## 1. Bức tranh tổng thể: từ ý định đến tác động vật lý

Hãy hình dung người dùng yêu cầu ứng dụng đọc một tệp cấu hình, tính một kết quả và gửi kết quả qua mạng.

```mermaid
flowchart TB
    U["Người dùng / yêu cầu"] --> APP["Chương trình ứng dụng"]
    APP --> RT["Runtime / thư viện ngôn ngữ"]
    RT --> API["API hệ điều hành / system calls"]
    API --> K["Kernel: tiến trình, bộ nhớ, I/O, quyền"]
    K --> DRV["Driver và giao thức thiết bị"]
    DRV --> HW["CPU / RAM / SSD / NIC và thiết bị"]
    HW -. "Sự kiện, dữ liệu, hoàn tất" .-> K
    K -. "Kết quả, lỗi, đánh thức" .-> RT
    RT -. "Giá trị / ngoại lệ" .-> APP
```

Sơ đồ chỉ thể hiện **con đường logic**. Trong thực tế:

- Mã của ứng dụng và runtime **đều được CPU thực thi**, không phải runtime nằm trên một CPU riêng.
- Kernel cũng được CPU thực thi khi xử lý system call, interrupt, page fault và các công việc của hệ điều hành.
- Không phải mọi phép toán đều đi qua kernel: phép cộng hai giá trị trong thanh ghi có thể thực hiện hoàn toàn trong **user mode**.
- Không phải mọi I/O đều di chuyển từng byte “qua CPU”: thiết bị có thể dùng **DMA** để chuyển dữ liệu giữa thiết bị và vùng RAM theo sự quản lý, bảo vệ phù hợp.
- Một số runtime dùng JIT, sandbox, syscall trực tiếp hoặc cơ chế I/O chuyên biệt; đường thực tế có thể khác mà vẫn giữ nguyên các ý tưởng nền tảng.

### Trách nhiệm của từng tầng

| Tầng | Vai trò chính | Ví dụ |
| --- | --- | --- |
| **Phần cứng** | Thực thi lệnh máy, lưu/chuyển bit, phát tín hiệu và cơ chế bảo vệ phần cứng | CPU, thanh ghi, cache, RAM, SSD, NIC, MMU |
| **Kernel hệ điều hành** | Điều phối tài nguyên, bảo vệ giữa các tiến trình, cung cấp trừu tượng hóa và giao diện dịch vụ | Scheduler, process, virtual memory, file descriptor, socket, driver |
| **Runtime ngôn ngữ** | Hiện thực ngữ nghĩa của ngôn ngữ và quản lý đối tượng/tác vụ theo cơ chế riêng | Python interpreter, JVM, .NET runtime, JS engine |
| **Thư viện** | Cung cấp API tiện dụng trên nền runtime và dịch vụ OS | Đọc tệp, JSON, HTTP client, thư viện SQL |
| **Ứng dụng** | Quyết định thuật toán và hành vi nghiệp vụ | Đếm, sắp xếp, kiểm tra đăng nhập, lập đơn hàng |

Một ứng dụng có thể kết hợp nhiều tầng trong một process, như chương trình Java chạy trên JVM gọi thư viện native và kernel. **Tên tầng biểu thị trách nhiệm, không phải nhất thiết một file, một thread hoặc một tiến trình riêng.**

## 2. Phần cứng: CPU thực thi chỉ thị, không thực thi trực tiếp mã nguồn

CPU thực hiện các **chỉ thị của kiến trúc tập lệnh** (*Instruction Set Architecture — ISA*). Một ISA quy định những thao tác máy có thể biểu đạt, các thanh ghi, cách định địa chỉ, quy tắc ngoại lệ và những đặc điểm quan sát được của chương trình máy.

Ví dụ các thao tác khái niệm:

```text
LOAD   r1, [address]    ; nạp dữ liệu từ bộ nhớ theo ISA
ADD    r2, r1, r3       ; tính tổng
STORE  [address2], r2   ; ghi kết quả
BRANCH condition, L     ; chuyển điều khiển nếu điều kiện đúng
```

Đây là **mã giả assembly**, không phải cú pháp hợp lệ chung cho tất cả CPU. x86-64, AArch64, RISC-V và nhiều ISA khác có quy tắc và mã lệnh riêng. Các CPU thực tế còn có thể giải mã thành micro-operations, chạy ngoài thứ tự (*out-of-order execution*) và dùng pipeline, trong khi vẫn phải đáp ứng **ngữ nghĩa kiến trúc** thích hợp.

### Chu kỳ thực thi khái niệm

1. **Lấy chỉ thị (fetch):** xác định và lấy các byte chỉ thị.
2. **Giải mã (decode):** xác định thao tác và toán hạng.
3. **Thực thi (execute):** tính toán, so sánh, đọc/ghi bộ nhớ hoặc điều khiển luồng.
4. **Cập nhật trạng thái kiến trúc:** thanh ghi, cờ và kết quả quan sát được thay đổi theo quy tắc ISA.

Chuỗi trên là mô hình để học, **không phải khẳng định mọi CPU hoàn thành tuần tự bốn bước cho từng lệnh**. CPU hiện đại có nhiều chỉ thị đang xử lý song song, cơ chế dự đoán nhánh và lưu kết quả theo thứ tự đã quy định.

### Thanh ghi, ALU và cache

- **Thanh ghi (register):** vùng trạng thái rất nhỏ, được CPU truy cập trực tiếp theo ISA.
- **ALU/FPU/vector units:** đơn vị thực hiện phép toán số nguyên, dấu phẩy động hoặc SIMD.
- **Cache:** các tầng bộ nhớ nhanh giữa CPU và DRAM, tận dụng tính cục bộ không gian/thời gian.
- **RAM/DRAM:** lưu mã và dữ liệu của nhiều tiến trình dưới sự quản lý bộ nhớ.
- **Thiết bị lưu trữ:** SSD/HDD lưu dữ liệu bền hơn RAM thông thường nhưng có đặc tính độ trễ và giao thức I/O khác.

CPU có thể tính rất nhanh nhưng phải **chờ dữ liệu** nếu nó không nằm ở tầng bộ nhớ gần. Đó là lý do lựa chọn cấu trúc dữ liệu và mẫu truy cập đôi khi quan trọng không kém số phép toán.

### ISA khác microarchitecture

**ISA** là giao diện tập lệnh mà mã máy dựa vào. **Microarchitecture** là cách một CPU hiện thực giao diện ấy: số lõi, cache, pipeline, khả năng thực thi song song, prefetcher...

Hai CPU cùng hỗ trợ một ISA có thể chạy **cùng chương trình máy** nhưng có hiệu năng và giới hạn phần cứng khác nhau. Ngược lại, một chương trình được biên dịch riêng cho các ISA khác nhau có thể có **mã máy khác** dù cùng mã nguồn.

## 3. Từ mã nguồn đến chỉ thị CPU: không chỉ một con đường

Chương trình được viết bằng Python, C, Java hoặc JavaScript không được CPU “đọc” như văn bản thông thường. Cần một chuỗi thành phần chuyển đổi/diễn giải để cuối cùng **có chỉ thị máy thực sự chạy**.

### Con đường thường gặp của chương trình C

```mermaid
flowchart LR
    SRC["Mã nguồn C"] --> PP["Tiền xử lý / biên dịch"]
    PP --> OBJ["Mã đối tượng"]
    OBJ --> LINK["Linker"]
    LIB["Thư viện"] --> LINK
    LINK --> EXE["Executable / thư viện"]
    EXE --> LOAD["OS loader + dynamic linker"]
    LOAD --> PROC["Process đã ánh xạ mã/dữ liệu"]
    PROC --> CPU["CPU thực thi mã máy"]
```

Trong hệ thống thông thường:

1. Compiler phân tích mã nguồn, kiểm tra quy tắc ngôn ngữ và tạo mã đối tượng/mã máy cho kiến trúc đích.
2. Linker ghép các object và giải quyết nhiều liên kết ký hiệu, thư viện theo quy tắc công cụ.
3. Loader và các thành phần của hệ điều hành ánh xạ executable/thư viện vào không gian địa chỉ tiến trình.
4. CPU thực thi chỉ thị ở điểm bắt đầu thích hợp, với runtime khởi tạo C và các thành phần cần thiết trước khi gọi `main`.

Quy trình có biến thể: compile-time optimization, static linking, dynamic linking, interpreters, cross-compilation và các executable format như ELF, PE/COFF hoặc Mach-O. Không phải mọi hệ đều đi qua đúng thứ tự hoặc định dạng trong sơ đồ.

### Python: interpreter là chương trình đã chạy trên CPU

```python
total = 2 + 3
print(total)
```

Với CPython thông thường, mã Python được biên dịch thành **bytecode CPython**, rồi máy ảo/interpreter thực thi bytecode bằng **mã máy của chính runtime CPython**. Những thao tác runtime như phép cộng object, quản lý tham chiếu hoặc gọi hàm thư viện vẫn phải được hiện thực bằng hoạt động của CPU.

Không nên nói “Python không được biên dịch”: CPython có giai đoạn tạo bytecode, chỉ khác hệ thống biên dịch thành executable native kiểu C. Những triển khai Python khác có thể dùng JIT hoặc mô hình khác.

### Java và JavaScript

- **Java:** mã nguồn thường được biên dịch thành bytecode JVM; JVM có thể thông dịch và JIT-biên dịch những đoạn phù hợp thành mã máy.
- **JavaScript:** engine có thể parse, tạo biểu diễn trung gian/bytecode, thông dịch, JIT và tối ưu/giải tối ưu tùy engine.
- **WebAssembly:** một định dạng chỉ thị máy ảo cần runtime/engine hoặc môi trường thích hợp để kiểm tra, biên dịch/diễn giải và thực thi trên phần cứng đích.

**“Biên dịch” và “thông dịch” là chiến lược thực thi; chúng không phải hai loại ngôn ngữ loại trừ nhau tuyệt đối.** Runtime có thể phối hợp cả hai.

## 4. Runtime: hiện thực ngữ nghĩa ngôn ngữ trên máy tính

Một **môi trường thực thi (runtime)** có thể gồm mã, thư viện, metadata và các thành phần quản lý cần thiết để một chương trình tuân theo ngữ nghĩa của ngôn ngữ hoặc nền tảng.

Tùy ngôn ngữ, runtime có thể xử lý:

- Tạo/giải phóng đối tượng, cấp phát heap, đếm tham chiếu hoặc **garbage collection**.
- Nạp module/class, giải quyết ký hiệu, quản lý ngoại lệ.
- Điều phối interpreter/VM hoặc mã JIT.
- Thực thi lời gọi thư viện và FFI.
- Quản lý luồng, coroutine hoặc event loop theo mô hình của runtime.
- Cung cấp các kiểu số, chuỗi, collection và quy tắc thao tác.

### Thư viện, runtime và kernel không phải một thứ

```python
data = [1, 2, 3]
total = sum(data)
```

Tạo list và gọi `sum` được runtime/thư viện Python thực hiện; phép tính không cần gọi kernel ở từng phép cộng. Kernel vẫn có thể tham gia **gián tiếp** khi runtime cần thêm bộ nhớ, khi tiến trình bị scheduler ngắt hoặc khi xảy ra page fault.

```python
with open("settings.txt", encoding="utf-8") as handle:
    text = handle.read()
```

Lời gọi `open` của Python dùng các tầng thư viện và cuối cùng cần **dịch vụ hệ điều hành** để truy cập tệp trong mô hình OS thông thường. Khi tệp đã mở, runtime còn có thể giữ **bộ đệm đọc**: một `read` ở tầng Python không nhất thiết tương ứng đúng một system call.

### Garbage collector không thay thế kernel

Một GC quyết định object nào không còn được truy cập theo cơ chế của runtime và quản lý vùng heap của runtime. Kernel quản lý **trang bộ nhớ, bảo vệ địa chỉ và tài nguyên hệ thống**. Giải phóng object trong GC có thể chỉ trả vùng nhớ cho allocator của tiến trình, **không lập tức trả mọi trang vật lý về hệ điều hành**.

### Những phần không có “runtime lớn”

Một chương trình C tối giản vẫn thường dựa vào thư viện khởi tạo, ABI và dịch vụ OS, nhưng không bắt buộc có VM hoặc GC. Một ứng dụng nhúng **bare-metal** có thể chạy không có kernel đa nhiệm, dùng startup code và trực tiếp điều khiển thiết bị theo phần cứng cho phép.

Vì vậy “mọi chương trình đều phải chạy qua JVM hoặc interpreter” là sai. Điều phổ quát hơn là **mọi hành vi phần mềm cuối cùng phải được hiện thực bằng cơ chế thực thi của phần cứng và môi trường mà nó phụ thuộc**.

## 5. Hệ điều hành cung cấp trừu tượng hóa và phân chia quyền lực

Nếu mỗi chương trình được phép tự ý ghi vào mọi địa chỉ RAM, sửa trạng thái thiết bị hoặc đọc tất cả tệp, các chương trình khó hoạt động an toàn cùng nhau. **Hệ điều hành** giúp tổ chức việc dùng chung tài nguyên, che giấu phần khác nhau của thiết bị và kiểm soát quyền truy cập.

Những trách nhiệm thường thấy của kernel hiện đại:

| Trách nhiệm | Cơ chế hoặc giao diện | Lợi ích |
| --- | --- | --- |
| Quản lý thực thi | Process, thread, scheduler | Nhiều công việc có thể sử dụng CPU |
| Quản lý bộ nhớ | Virtual memory, page table, memory mapping | Cô lập địa chỉ, cấp phát/bảo vệ và quản lý trang |
| Hệ thống tệp | File, directory, descriptor/handle, filesystem | Tổ chức dữ liệu bền vững và quyền truy cập |
| I/O thiết bị | Driver, interrupt, DMA, request queue | Giao tiếp nhiều loại thiết bị |
| Giao tiếp | Pipe, socket, IPC, signal | Phối hợp tiến trình hoặc máy |
| Bảo mật | User identity, permissions, isolation, credentials | Hạn chế truy cập tài nguyên |
| Quan sát/quản trị | Process accounting, logging, tracing, counters | Theo dõi và chẩn đoán vận hành |

**Hệ điều hành không chỉ là giao diện cửa sổ**. Một máy chủ chạy không có màn hình đồ họa vẫn có kernel, scheduler, virtual memory, network stack và nhiều dịch vụ khác.

### User mode và kernel mode

Nhiều kiến trúc CPU hỗ trợ các mức đặc quyền. Trên hệ điều hành đa nhiệm thông thường:

- **User mode:** tiến trình chạy mã ứng dụng với quyền hạn bị giới hạn.
- **Kernel mode:** mã kernel có thể thực hiện các thao tác đặc quyền cần để điều phối bộ nhớ, thiết bị và hệ thống.

Khi ứng dụng muốn một dịch vụ hệ thống như mở tệp, nó đi qua **system call**. Phần cứng hỗ trợ chuyển quyền theo cơ chế có kiểm soát; kernel xác minh tham số và quyền trước khi thao tác.

```text
Ứng dụng: read(fd, buffer, size)
     |
     v
System-call interface / trap
     |
     v
Kernel kiểm tra descriptor, quyền và buffer
     |
     +--> Filesystem / page cache / driver khi cần
     |
     v
Trả số byte, trạng thái lỗi hoặc kết quả thích hợp
     |
     v
Ứng dụng tiếp tục trong user mode
```

**Không phải cứ chuyển user→kernel là tạo process mới**. Trong system call thông thường, cùng thread thực thi qua một ranh giới đặc quyền rồi trở về; việc scheduler đổi sang thread khác là một cơ chế khác có thể xảy ra khi cần.

### Kernel khác dịch vụ chạy ở user space

Một hệ điều hành thực tế thường gồm **kernel và các dịch vụ chạy bên ngoài kernel**: daemon, service manager, trình quản lý cửa sổ, DNS resolver, service log... Một ứng dụng có thể gọi thư viện người dùng, kết nối daemon hoặc gửi syscall tùy chức năng.

Không phải tất cả thứ “thuộc hệ điều hành” đều phải chạy ở kernel mode. Điều này quan trọng khi chẩn đoán: lỗi có thể ở ứng dụng, thư viện, daemon, kernel, driver hoặc thiết bị.

## 6. Process: một chương trình đang được thực thi trong môi trường riêng

Một **process (tiến trình)** là một đơn vị thực thi do OS quản lý, thường bao gồm **không gian địa chỉ ảo, tài nguyên mở, danh tính/quyền truy cập và một hoặc nhiều thread**.

Tệp executable nằm trên đĩa **không phải chính process**. Một executable có thể được chạy thành hai process khác nhau, mỗi process có:

- Không gian địa chỉ ảo riêng theo mức cô lập OS cung cấp.
- Trạng thái tiến trình, các thread và ngăn xếp của chúng.
- Bảng mô tả những tài nguyên như file descriptor/handle.
- Thông tin môi trường, tham số, quyền và metadata.

### Chạy cùng chương trình hai lần

```python
# counter.py
counter = 0
counter += 1
print(counter)
```

Nếu khởi động **hai process Python riêng biệt** để chạy tệp này, thông thường mỗi process in `1`. Chúng không có một biến toàn cục `counter` của Python được tự động chia sẻ giữa hai process.

Để chúng cùng tăng một bộ đếm toàn hệ thống, cần thiết kế một nguồn trạng thái chung: database, shared memory, file với giao thức đồng bộ, server quản lý trạng thái hoặc một cơ chế IPC khác.

### Bảng khái niệm

| Khái niệm | Ý nghĩa | Có thể chia sẻ? |
| --- | --- | --- |
| Executable trên disk | Mã và dữ liệu tĩnh để nạp | Có thể được ánh xạ cho nhiều process theo cơ chế OS |
| Process | Đơn vị tài nguyên và cách ly thực thi | Có thể trao đổi qua IPC, shared memory |
| Thread | Một luồng điều khiển có ngăn xếp/trạng thái CPU riêng | Thường chia sẻ address space của process |
| File descriptor | Tham chiếu tới tài nguyên do kernel quản lý | Có thể kế thừa/chuyển giao/chia sẻ theo cơ chế OS |
| Mã nguồn | Văn bản mô tả chương trình | Không phải một thực thể đang chạy |

### PID không phải danh tính vĩnh viễn

Hệ điều hành thường gán một **process ID (PID)** để quản lý tiến trình. PID có thể được tái sử dụng sau khi process kết thúc; không nên xem PID một mình là định danh toàn cầu bền vững cho hồ sơ nghiệp vụ.

## 7. Thread: nhiều luồng điều khiển trong một tiến trình

Một **thread** có trạng thái thực thi như program counter, thanh ghi và stack; các thread trong cùng process thông thường chia sẻ **không gian địa chỉ và nhiều tài nguyên process**.

Ví dụ hai thread cùng truy cập một dictionary Python có thể nhìn thấy cùng object. Đây là lợi thế khi cần phối hợp nhưng cũng tạo **nguy cơ tranh chấp** nếu đồng thời đọc/sửa dữ liệu mà không có quy tắc thích hợp.

### Process và thread trên sơ đồ

```text
Process P — không gian địa chỉ ảo
+--------------------------------------------+
| Code, heap, globals, shared libraries       |
|                                            |
| Thread A             Thread B               |
| +---------+          +---------+            |
| | stack A |          | stack B |            |
| | PC, reg |          | PC, reg |            |
| +---------+          +---------+            |
|                                            |
| File descriptors, process resources         |
+--------------------------------------------+
```

Đây là mô hình khái niệm. Vị trí stack, TLS, mapping và cách runtime triển khai thread có thể khác; một số “thread” ở cấp ngôn ngữ là **green thread/coroutine** do runtime điều phối, không tương ứng một-một với OS thread.

### Concurrency và parallelism

- **Concurrency (đồng thời):** nhiều tác vụ có tiến triển xen kẽ hoặc chồng lấp về thời gian.
- **Parallelism (song song):** nhiều tác vụ thực sự thực hiện tính toán đồng thời trên nhiều đơn vị xử lý.

Một CPU chỉ có một lõi vẫn có thể thực thi nhiều thread **đồng thời theo nghĩa xen kẽ lịch**. Để thực hiện hai chuỗi lệnh cùng lúc theo nghĩa vật lý, cần tài nguyên thực thi phù hợp như nhiều core hoặc SMT với những giới hạn tương ứng.

### Scheduler quyết định ai được chạy

Scheduler chọn thread/tác vụ có thể chạy để cấp thời gian CPU dựa trên chính sách, độ ưu tiên, mức tải và ràng buộc OS. Một thread có thể:

1. **Running:** đang chiếm đơn vị xử lý.
2. **Runnable/ready:** đủ điều kiện nhưng đang chờ CPU.
3. **Blocked/waiting:** chờ I/O, lock, timer hoặc điều kiện khác.
4. **Terminated:** đã kết thúc.

Tên và cách chia trạng thái cụ thể thay đổi theo hệ điều hành. Một thread **blocked** không đồng nghĩa nó đang chiếm 100% CPU: nó có thể được đánh thức khi sự kiện chờ hoàn thành.

### Context switch là gì?

Khi scheduler chuyển việc thực thi từ một thread/process sang thread/process khác, hệ thống phải bảo toàn/cập nhật **trạng thái thực thi cần thiết**, như thanh ghi và thông tin điều khiển. Có thể có chi phí cache/TLB và đồng bộ liên quan.

**Context switch** không đồng nghĩa mọi lần gọi hàm hay mọi lần syscall. System call có thể hoàn tất mà vẫn quay về cùng thread; ngược lại ngắt timer hoặc chờ I/O có thể khiến scheduler chọn thread khác.

## 8. Virtual memory: mỗi process nhìn thấy không gian địa chỉ của mình

CPU chạy lệnh truy cập bộ nhớ nhưng ứng dụng thường sử dụng **địa chỉ ảo (virtual address)**, không thao tác trực tiếp trên mọi địa chỉ vật lý RAM. Với kiến trúc hỗ trợ **MMU**, CPU dùng các cấu trúc dịch địa chỉ do OS cấu hình để ánh xạ địa chỉ ảo sang địa chỉ vật lý phù hợp.

```mermaid
flowchart LR
    App["Lệnh load/store dùng địa chỉ ảo"] --> MMU["MMU + TLB"]
    PT["Page tables do kernel quản lý"] --> MMU
    MMU --> RAM["Trang vật lý trong RAM"]
    MMU -. "Không có ánh xạ / vi phạm quyền" .-> FAULT["Page fault / protection fault"]
    FAULT --> K["Kernel xử lý hoặc báo lỗi"]
```

### Trang và phân quyền

Hệ thống thường chia không gian địa chỉ thành **trang (pages)**; một số nền tảng dùng trang 4 KiB phổ biến, đồng thời có thể hỗ trợ kích thước lớn hơn. Kernel thiết lập thuộc tính như:

- Trang có ánh xạ hợp lệ hay không.
- Quyền đọc, ghi, thực thi.
- Mức chia sẻ/cơ chế copy-on-write trong những cấu hình phù hợp.
- Quan hệ tới RAM, tệp ánh xạ hoặc bộ nhớ được quản lý theo cơ chế OS.

Nhờ vậy, process A thường không thể tự ý đọc/ghi không gian địa chỉ riêng của process B chỉ bằng một con trỏ thường trong user mode.

### TLB và page fault không phải cùng một sự kiện

**TLB (Translation Lookaside Buffer)** là cache cho kết quả dịch địa chỉ. Khi TLB không có một mục cần thiết, CPU/hệ thống có thể thực hiện page-table walk để tìm ánh xạ hợp lệ.

**TLB miss không đồng nghĩa page fault.** Nếu page table có ánh xạ hợp lệ, việc thiếu mục trong TLB có thể được giải quyết mà không phải lấy trang từ đĩa. **Page fault** xảy ra khi cơ chế truy cập trang gặp tình huống cần hệ thống xử lý theo quy tắc; nó có thể là:

- **Minor fault:** ví dụ thiết lập ánh xạ tới trang đã có trong RAM, không cần I/O đĩa.
- **Major fault:** cần I/O để đưa dữ liệu trang từ backing storage vào RAM.
- **Protection/invalid access:** có thể dẫn tới tín hiệu/lỗi truy cập nếu kernel không thể hoặc không cho phép xử lý như yêu cầu.

Các thuật ngữ phân loại và số liệu báo cáo có thể khác theo OS; **page fault không tự động là lỗi chương trình**, nhưng lỗi bảo vệ không thể khắc phục thường làm chương trình bị báo lỗi.

### Virtual memory không đồng nghĩa toàn bộ chương trình đã ở RAM

Một vùng địa chỉ ảo có thể:

- Chưa được gắn trang vật lý cho tới lần truy cập đầu.
- Được backed bởi file và nạp theo nhu cầu.
- Được chia sẻ giữa nhiều process.
- Bị hoán đổi theo chính sách hệ thống.

Ứng dụng có thể **cấp phát không gian địa chỉ lớn hơn lượng RAM thực đang chiếm**, nhưng chính sách overcommit, cgroup, commit charge và hành vi khi thiếu bộ nhớ khác nhau tùy nền tảng.

## 9. Stack, heap, globals và memory mapping

Trong mô hình lập trình quen thuộc, người ta chia vùng nhớ của process thành:

- **Code/text:** chỉ thị máy và có thể một số hằng số.
- **Data/BSS:** dữ liệu tĩnh đã khởi tạo và chưa khởi tạo theo quy tắc toolchain.
- **Stack:** lời gọi hàm, địa chỉ trở về, biến cục bộ hoặc thông tin frame theo ABI/runtime.
- **Heap:** cấp phát động và các object có vòng đời không gắn đơn giản với một frame.
- **Mapped regions:** shared libraries, file mappings, vùng stack của thread, memory allocations...

```text
Không gian địa chỉ ảo (minh họa, không đúng thứ tự cho mọi OS)
+-------------------------------------+
| Kernel / vùng không khả dụng user    |
|          ...                        |
| Thread stacks                       |
| Mapped files / shared libraries      |
| Heap / anonymous memory             |
| Static data / BSS                    |
| Program code                         |
|          ...                        |
+-------------------------------------+
```

**Không được suy từ sơ đồ rằng mọi stack luôn tăng xuống, heap luôn tăng lên hoặc các vùng nằm sát nhau.** ASLR, architecture, allocator và loader có thể tạo những layout khác nhau.

### Stack không phải nơi mọi biến cục bộ tồn tại

Compiler có thể giữ một biến cục bộ trong **thanh ghi**, tối ưu bỏ nó hoặc đặt dữ liệu vào vùng khác theo quy tắc ngôn ngữ. Trong Python, local name có thể tham chiếu tới một object được quản lý trên heap CPython; điều đó không biến toàn bộ object thành “dữ liệu trên stack” chỉ vì tên được khai báo trong hàm.

### Heap của runtime nằm trên cơ sở bộ nhớ do OS cung cấp

Một runtime có thể gọi allocator, và allocator có thể dùng những cơ chế như `mmap`, `brk` hoặc API nền tảng để lấy vùng nhớ. Sau đó nó quản lý object và khối nhớ trong phạm vi process.

Khi chương trình gọi hàm “free object”, có thể chỉ có metadata allocator thay đổi; trang vật lý không nhất thiết được trả ngay. Ngược lại, hệ điều hành có thể thu hồi trang backed bởi file khi thích hợp dù dữ liệu vẫn có thể được nạp lại.

## 10. System call: ranh giới giữa chương trình và kernel

Một **system call (lời gọi hệ thống)** là một giao diện để chương trình yêu cầu kernel thực hiện một dịch vụ cần quyền hoặc tài nguyên do OS quản lý.

Ví dụ điển hình:

- Mở/đọc/ghi/đóng file.
- Tạo process/thread hoặc thiết lập một số tài nguyên.
- Tạo và sử dụng socket.
- Ánh xạ/cấp phát vùng bộ nhớ ảo.
- Chờ sự kiện I/O hoặc timer.

### Ví dụ mức C trên hệ POSIX

```c
#include <fcntl.h>
#include <unistd.h>

int main(void) {
    int fd = open("example.txt", O_RDONLY);
    if (fd < 0) {
        return 1;
    }
    char buffer[128];
    ssize_t count = read(fd, buffer, sizeof(buffer));
    if (count < 0) {
        close(fd);
        return 2;
    }
    /* Chỉ count byte đầu của buffer chứa dữ liệu đọc thành công.
       Đây chưa chắc là chuỗi kết thúc bằng NUL. */
    close(fd);
    return 0;
}
```

**Chú ý phạm vi:** đây là mẫu API POSIX, không phải ví dụ portable nguyên vẹn sang Windows. Lời gọi `open` trả file descriptor là số nguyên không âm khi thành công, âm khi lỗi. `read` có thể trả **ít byte hơn số đã yêu cầu**, bằng 0 nếu EOF trong tình huống file thông thường, hoặc giá trị âm báo lỗi. Một lần `read` không bảo đảm lấy đủ toàn bộ tệp.

### Điều gì xảy ra khi gọi `read`?

Mô hình tuần tự khái niệm:

1. Ứng dụng gọi hàm `read` của thư viện/runtime.
2. Lớp gọi hệ thống chuyển yêu cầu tới kernel theo ABI/syscall convention.
3. Kernel kiểm tra descriptor, quyền và vùng đích hợp lệ theo cơ chế OS.
4. Hệ thống tệp/driver có thể cung cấp dữ liệu từ **page cache** hoặc cần yêu cầu I/O thiết bị.
5. Khi dữ liệu sẵn sàng, kernel sao chép/chuyển dữ liệu phù hợp vào buffer của user, cập nhật vị trí đọc và trả kết quả.
6. Runtime chuyển giá trị/errno thành giao diện phù hợp của ngôn ngữ, đôi khi thành exception.

Không phải mọi bước đều xảy ra trên cùng CPU, cùng thời điểm hoặc cùng lần đọc. Nếu dữ liệu đã có trong bộ đệm runtime, lời gọi mức cao có thể **không cần syscall mới**; nếu đợi I/O, thread có thể bị block và scheduler chuyển sang việc khác.

### Kernel kiểm tra tham số vì ranh giới tin cậy

Con trỏ buffer từ user space **không được tự tin cậy**. Kernel không nên tùy ý dereference mọi địa chỉ do process cung cấp như một địa chỉ kernel. Các cơ chế copy từ/to user, xác thực địa chỉ và bảo vệ vùng nhớ giúp ngăn một tiến trình thông thường đọc/ghi bộ nhớ kernel chỉ bằng cách truyền con trỏ xấu.

Đây là một ví dụ quan trọng của **hardware protection + OS checking**: phần cứng tạo cơ chế phân quyền, kernel thực thi chính sách.

## 11. Thiết bị, driver, interrupt và DMA phối hợp thế nào?

Máy tính có nhiều thiết bị: bàn phím, SSD, ổ mạng, GPU, USB. Chúng khác nhau về giao thức, tốc độ, hàng đợi và khả năng truy cập bộ nhớ.

### Driver là gì?

**Device driver** là thành phần phần mềm giúp kernel/hệ thống giao tiếp với một loại thiết bị hoặc giao diện phần cứng cụ thể, gửi yêu cầu và xử lý trạng thái/kết quả của thiết bị. Một số driver ở kernel, một số kiến trúc cho phép driver hoặc phần của driver chạy ở user space.

Chương trình muốn đọc tệp không cần biết chính xác command register của từng loại SSD. Nó sử dụng **file abstraction**; kernel, filesystem, block layer và driver phối hợp với thiết bị theo những tầng phù hợp.

### Interrupt khác polling

- **Interrupt:** thiết bị hoặc thành phần phần cứng tạo sự kiện làm CPU/hệ thống thực thi một trình xử lý ngắt phù hợp.
- **Polling:** phần mềm chủ động kiểm tra trạng thái thiết bị hoặc hàng đợi theo chu kỳ/logic.

Hệ thống hiệu năng cao có thể **kết hợp interrupt và polling**, hoặc dùng các kỹ thuật giảm số interrupt, để cân bằng độ trễ và tải CPU.

### DMA: thiết bị chuyển dữ liệu không cần CPU copy từng byte

**Direct Memory Access (DMA)** cho phép controller/thiết bị chuyển dữ liệu tới/từ vùng bộ nhớ đã được chuẩn bị và cấp quyền thích hợp, thường không yêu cầu CPU thực hiện một chỉ thị load/store cho từng byte.

Một vòng đời khái niệm khi đọc từ thiết bị:

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant K as Kernel / driver
    participant D as Thiết bị I/O
    participant M as RAM
    A->>K: Yêu cầu đọc
    K->>D: Đặt lệnh I/O và buffer phù hợp
    D->>M: DMA dữ liệu vào vùng được cấp quyền
    D-->>K: Thông báo hoàn tất / lỗi
    K-->>A: Đánh thức / trả số byte và trạng thái
```

Sơ đồ không có nghĩa DMA bỏ qua mọi **chi phí CPU**, mọi bước sao chép buffer hoặc mọi cơ chế bảo vệ. Hệ thống vẫn phải thiết lập descriptor, mapping IOMMU khi dùng, quản lý cache coherency, xử lý interrupt/completion và có thể copy sang buffer của ứng dụng.

### Vì sao DMA cần bảo vệ?

Nếu thiết bị có thể ghi tùy ý vào RAM, nó có thể phá dữ liệu process khác hoặc kernel. **IOMMU**, quyền truy cập DMA, driver và các quy tắc quản lý buffer giúp giới hạn vùng bộ nhớ thiết bị được phép truy cập. Mức độ bảo vệ phụ thuộc phần cứng và cấu hình hệ thống.

## 12. Đọc tệp từ Python: nhiều lớp nhưng chỉ một lời gọi ở mã nguồn

Xét:

```python
from pathlib import Path

content = Path("config.txt").read_text(encoding="utf-8")
print(content)
```

Đây là mã nguồn rất ngắn, nhưng nhiều bước có thể diễn ra:

```text
Ứng dụng Python
  |
  +-- pathlib -> lớp I/O/text decoding của Python
  |
  +-- API mở/đọc/đóng file của hệ điều hành
         |
         +-- Xác định đường dẫn, quyền, metadata, descriptor
         |
         +-- Filesystem / page cache
                |
                +-- Nếu cần: driver -> SSD/HDD -> dữ liệu trong RAM
  |
  +-- Decode bytes bằng UTF-8 -> Python str
  |
  +-- Print -> stdout stream / terminal / nơi nhận khác
```

### Mỗi tầng diễn giải dữ liệu khác nhau

| Tầng | Đơn vị chính | Có thể phát sinh lỗi gì? |
| --- | --- | --- |
| File system | Path, inode/metadata, file bytes | Không có tệp, quyền bị từ chối |
| Block device/driver | Request, block, buffer | I/O lỗi, thiết bị không phản hồi |
| Python binary I/O | Byte stream | EOF, read lỗi |
| Text decoder | Byte sequence và encoding | `UnicodeDecodeError` nếu dữ liệu sai UTF-8 theo chính sách |
| Ứng dụng | Cấu hình hoặc nội dung có ý nghĩa | Sai định dạng, thiếu trường, giá trị không hợp lệ |

Lỗi “không đọc được file” có thể đến từ **nhiều tầng**. Khi một file chứa bytes hợp lệ nhưng sai JSON, kernel và driver có thể hoàn thành nhiệm vụ đúng; lỗi thuộc **parser hoặc hợp đồng ứng dụng**.

### Page cache giải thích vì sao lần đọc thứ hai có thể nhanh hơn

Hệ điều hành thường có **page cache** để giữ những trang dữ liệu tệp đã đọc trong RAM. Khi chương trình đọc lại, kernel có thể đáp ứng từ cache thay vì phát sinh lượt đọc thiết bị mới.

Điều đó không bảo đảm lần thứ hai luôn nhanh hơn: hiệu năng còn phụ thuộc cạnh tranh bộ nhớ, cache eviction, filesystem, trạng thái thiết bị, buffering của ngôn ngữ và chi phí xử lý nội dung.

### `flush` và độ bền

Một chương trình gọi `file.write(...)` hoặc `flush()` có thể đã đưa dữ liệu qua các tầng bộ đệm nhưng **không nhất thiết bảo đảm dữ liệu đã bền vững trên thiết bị lưu trữ**. Để đạt bảo đảm phù hợp có thể cần `fsync` hoặc API đồng bộ bền vững cùng quy trình đúng về metadata và giao dịch/tệp.

Ngay cả như vậy, độ bền thực còn phụ thuộc filesystem, firmware, thiết bị, cách ghi và các bảo đảm của hệ thống. Phải phân biệt **“lệnh write thành công”**, **“người khác đọc thấy”** và **“mất điện vẫn còn”**.

## 13. Mạng: socket nối chương trình với ngăn xếp giao thức

Một client HTTP không tự đưa trực tiếp chuỗi JSON lên dây mạng. Trong hệ điều hành thông thường, nó dùng thư viện mạng và **socket API**, còn OS và card mạng xử lý nhiều bước của truyền nhận.

Ví dụ:

```python
import urllib.request

with urllib.request.urlopen(
    "https://example.org/", timeout=5
) as response:
    body = response.read()

print(len(body))
```

Ví dụ chỉ mô tả cách sử dụng API; muốn chạy thành công cần mạng, DNS, chứng chỉ, quyền truy cập và máy chủ phản hồi. Nó có thể phát sinh timeout, lỗi TLS hoặc HTTP, và không phù hợp để khẳng định luôn trả kết quả trong 5 giây tổng cộng: ý nghĩa timeout chi tiết phụ thuộc thư viện và các giai đoạn.

### Những thành phần có thể tham gia

1. **Ứng dụng/HTTP client:** tạo yêu cầu, header, body và xử lý response.
2. **DNS resolver:** tìm địa chỉ thích hợp từ tên miền, có thể dùng cache và dịch vụ mạng.
3. **TLS stack:** thiết lập/kiểm tra phiên bảo mật phù hợp nếu dùng HTTPS.
4. **TCP/IP hoặc giao thức khác:** quản lý kết nối, truyền gói, định tuyến, truyền lại theo giao thức.
5. **Socket/kernel network stack:** hàng đợi send/receive, sự kiện và quản lý kết nối.
6. **NIC/driver:** giao tiếp vật lý/ảo với mạng.
7. **Máy chủ đối diện:** cũng có CPU, OS, runtime, socket và logic ứng dụng của riêng nó.

### Đường đi khái niệm của request HTTP

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant R as Runtime / TLS
    participant K as Kernel network stack
    participant N as NIC + mạng
    participant S as Máy chủ
    C->>R: Tạo request
    R->>K: Gửi bytes qua socket
    K->>N: Đóng gói/truyền
    N->>S: Đưa dữ liệu tới máy chủ
    S-->>N: Response bytes
    N-->>K: Nhận gói
    K-->>R: Bytes có sẵn trên socket
    R-->>C: Parse/giải mã response
```

Sơ đồ đơn giản hóa: một HTTP request có thể tái dùng kết nối, dùng HTTP/2 hoặc HTTP/3 (QUIC), proxy, CDN, nhiều lần trao đổi và các cơ chế TLS/giao thức khác. Không phải mọi bước luôn nằm ở cùng lớp user/kernel như minh họa.

### Vì sao socket write không đồng nghĩa phía bên kia xử lý thành công?

Khi một lời gọi `send` hoàn tất, điều đó thường thể hiện những bytes đã được chấp nhận vào **cơ chế gửi** theo hợp đồng API, không tự bảo đảm:

- Gói đã qua toàn bộ mạng.
- Phía nhận đã đọc bytes.
- Ứng dụng máy chủ đã xử lý nghiệp vụ.
- Giao dịch database đã commit.
- Phản hồi sẽ đến đúng thời hạn.

Vì vậy, giao thức ứng dụng cần **xác nhận, idempotency, timeout và retry** theo loại tác dụng phụ. Không thể suy “đã gọi hàm gửi” đồng nghĩa “khách đã thanh toán”.

## 14. Khởi động máy, khởi chạy ứng dụng và kết thúc tiến trình

Để hiểu hệ điều hành có mặt từ đâu, hãy phân biệt **boot máy tính** với **start một ứng dụng**.

### Boot máy tính (khái quát)

```text
Power on / reset
   |
   v
Firmware (ví dụ UEFI hoặc firmware khác)
   |
   v
Boot manager / bootloader theo nền tảng
   |
   v
Kernel khởi tạo quản lý CPU, memory, thiết bị
   |
   v
Init/service manager và dịch vụ hệ thống
   |
   v
Ứng dụng và tương tác người dùng
```

Không phải mọi máy có cùng firmware, bootloader hoặc dịch vụ init; nhiều thiết bị nhúng có chuỗi khác. **Secure Boot**, TPM, chữ ký và đo lường khởi động có thể được bổ sung để xây dựng chuỗi tin cậy tùy nền tảng.

### Bắt đầu một process

Khi một chương trình được yêu cầu khởi chạy, OS và runtime phối hợp:

1. Kiểm tra quyền/chính sách tạo process và đường dẫn executable.
2. Tạo hoặc thiết lập không gian địa chỉ và tài nguyên process.
3. Ánh xạ executable, thư viện, stack, dữ liệu khởi tạo theo định dạng và ABI.
4. Cung cấp đối số, biến môi trường và những handle/descriptor theo quy tắc kế thừa hoặc truyền giao.
5. Khởi tạo runtime/loader và đưa thread tới điểm bắt đầu.
6. Scheduler cho thread chạy khi có tài nguyên CPU thích hợp.

Trên Unix/POSIX, các cơ chế như `fork`, `execve`, `posix_spawn` có ngữ nghĩa khác nhau. Trên Windows thường dùng họ API như `CreateProcess`. Không nên mô tả một lời gọi `fork` là bước **bắt buộc trên mọi hệ điều hành**.

### Kết thúc process và thu hồi tài nguyên

Khi process kết thúc, OS quản lý việc thu hồi không gian địa chỉ, đóng/release nhiều tài nguyên OS và ghi nhận trạng thái kết thúc theo quy tắc. Nhưng:

- Dữ liệu đã ghi xuống file/database có thể **vẫn tồn tại**, tùy độ bền.
- Kết nối mạng của đối tác không tự nhận một cam kết nghiệp vụ “đã hoàn tất”.
- Process có thể kết thúc bất thường trước khi kịp flush user-space buffers.
- Một process con có thể cần được parent thu nhận trạng thái để tránh những tài nguyên trạng thái còn giữ theo mô hình OS.

**Phạm vi sống của đối tượng runtime, thread, process và dữ liệu bền vững là bốn khái niệm khác nhau.** Đừng dùng “chương trình đã thoát” làm bằng chứng mọi tác dụng phụ trước đó thành công.

## 15. Đa nhiệm, đồng thời và vấn đề dữ liệu chia sẻ

Khi một hệ điều hành cho phép nhiều thread cùng hoạt động, các thao tác trên **trạng thái dùng chung** cần được thiết kế cẩn thận. Một biểu thức ngắn trong mã nguồn không nhất thiết là một thao tác **nguyên tử** ở máy.

Xét mã giả:

```text
shared_counter = 0

Thread A: shared_counter = shared_counter + 1
Thread B: shared_counter = shared_counter + 1
```

Nếu mỗi phép tăng thực chất gồm **đọc → cộng → ghi**, có thể xảy ra:

| Bước | Thread A | Thread B | Bộ nhớ dùng chung |
| --- | --- | --- | --- |
| 1 | Đọc 0 | | 0 |
| 2 | | Đọc 0 | 0 |
| 3 | Tính 1 | | 0 |
| 4 | | Tính 1 | 0 |
| 5 | Ghi 1 | | 1 |
| 6 | | Ghi 1 | 1 |

Hai lần tăng nhưng kết quả chỉ 1: **lost update**.

### Race condition và data race

- **Race condition:** tính đúng hoặc hành vi phụ thuộc vào thứ tự/timing thực thi không được kiểm soát đúng.
- **Data race:** thuật ngữ có định nghĩa chặt theo **mô hình bộ nhớ của ngôn ngữ**, thường liên quan các truy cập đồng thời xung đột thiếu đồng bộ theo quy tắc.

Hai khái niệm có liên hệ nhưng không hoàn toàn đồng nhất. Chẳng hạn một hệ thống dùng các biến **atomic** có thể không có data race theo mô hình C++ nhưng vẫn có **race condition ở cấp nghiệp vụ** nếu kiểm tra “còn hàng” và “đặt hàng” tách rời.

### Cơ chế đồng bộ

| Cơ chế | Bảo vệ/điều phối gì? | Rủi ro/đánh đổi |
| --- | --- | --- |
| Mutex/lock | Bảo vệ vùng thao tác tới hạn | Chờ khóa, deadlock, contention |
| Semaphore | Giới hạn số tác vụ được phép vào vùng tài nguyên | Cần giữ đúng số permit và thứ tự |
| Atomic operation | Thao tác trên biến theo memory model | Không tự làm nhiều bước thành một transaction |
| Condition variable | Chờ một điều kiện liên quan trạng thái chia sẻ | Cần vòng kiểm tra điều kiện và khóa theo giao thức |
| Channel/message queue | Truyền dữ liệu tới tác vụ sở hữu trạng thái | Thứ tự, độ bền, backpressure và xử lý trùng |
| Database transaction | Đồng bộ nhiều thao tác dữ liệu theo mức cô lập | Khóa/phiên bản, deadlock, rollback và chi phí |

**Khóa phải bao toàn bộ bất biến**. Nếu chỉ khóa lúc đọc số dư rồi thả khóa trước khi ghi, hai thread vẫn có thể chồng lấp kiểm tra và cập nhật sai.

### Memory model: thứ tự quan sát cũng quan trọng

Compiler và CPU có thể sắp xếp lại hoặc thực hiện thao tác theo cơ chế tối ưu, trong khi vẫn giữ các ràng buộc về thứ tự quan sát được của ngôn ngữ/ISA. Trong mã concurrent, việc chỉ “nhìn thấy dòng lệnh theo thứ tự” không đảm bảo các thread khác nhìn thấy các thay đổi cùng thứ tự.

C++, Java, Rust và nhiều ngôn ngữ có **memory model** quy định quan hệ như *happens-before*, atomic và synchronization. Một chương trình C/C++ có data race trên biến thông thường có thể rơi vào **undefined behavior**; trong các ngôn ngữ runtime quản lý, các bảo đảm khác nhau.

Không nên tự thay lock bằng `sleep(0.01)` hoặc dựa vào “CPU thường chạy đúng thứ tự này”. Thời gian chờ không tạo ra hợp đồng đồng bộ.

## 16. OS thread, coroutine, async và event loop

Một ứng dụng mạng có hàng nghìn kết nối có nhiều cách tổ chức:

1. **Nhiều OS thread:** mỗi thread có thể chặn để chờ một hoặc nhiều thao tác.
2. **Event loop / async I/O:** một hoặc vài thread tiếp tục xử lý những coroutine đã sẵn sàng, khi I/O chưa xong thì tạm nhường.
3. **Nhiều process:** tách không gian địa chỉ để dùng nhiều core hoặc tăng khả năng cô lập.
4. **Kết hợp:** event loop có thread pool/process pool cho công việc blocking hoặc CPU-bound.

### Async không có nghĩa CPU tự chạy nhiều lệnh cùng lúc

```python
import asyncio


async def job(name: str, delay: float) -> None:
    print(f"Start {name}")
    await asyncio.sleep(delay)
    print(f"Done {name}")


async def main() -> None:
    await asyncio.gather(job("A", 0.1), job("B", 0.1))


asyncio.run(main())
```

Hai coroutine có thể cùng chờ timer, không cần giữ một OS thread riêng để **bận quay vòng** trong mỗi lần chờ. Nhưng ví dụ này không minh họa hai phép tính CPU-heavy chạy song song trên hai core.

Nếu một coroutine dùng vòng lặp CPU dài **không có điểm nhường**, nó có thể **chặn event loop** và làm các coroutine khác không được tiếp tục đúng thời gian kỳ vọng.

### Blocking và non-blocking

- **Blocking operation:** lời gọi có thể giữ thread chờ trước khi trả về.
- **Non-blocking I/O:** lời gọi có thể trả ngay với thông tin chưa có dữ liệu, kết hợp cơ chế thông báo sẵn sàng hoặc completion.
- **Asynchronous interface:** cho phép thể hiện công việc chưa xong và xử lý kết quả về sau; không có nghĩa mọi bước bên trong đều non-blocking.

Các hệ điều hành có cơ chế hỗ trợ như `select/poll/epoll/kqueue` hoặc asynchronous I/O APIs theo nền tảng. Runtime có thể xây dựng event loop trên những cơ chế đó và hỗ trợ timer, socket, task scheduling.

### GIL và thực thi Python

Trong các cấu hình CPython truyền thống có **Global Interpreter Lock (GIL)**, nhiều Python thread không mặc định thực thi bytecode Python đồng thời trên nhiều core theo cách tăng tốc tác vụ CPU-bound thuần Python. Nhưng thread có thể hữu ích cho I/O, và một số thư viện native giải phóng GIL khi thực hiện công việc.

Các phiên bản/build CPython mới có thể có cấu hình **free-threaded** hoặc chiến lược khác, nên không nên khẳng định “mọi Python luôn chỉ dùng một core”. **Đánh giá concurrency cần nêu runtime/version/build và workload cụ thể.**

## 17. Bảo vệ tài nguyên: OS phối hợp phần cứng để cô lập ứng dụng

Một ứng dụng lỗi không nên dễ dàng làm hỏng mọi process khác. Hệ điều hành dùng **cơ chế phần cứng và chính sách phần mềm** để tạo các ranh giới.

### Các lớp bảo vệ

1. **MMU/page protection:** kiểm soát trang được đọc/ghi/thực thi theo quyền.
2. **Privilege levels:** cản mã user thực hiện một số thao tác đặc quyền.
3. **Identity/permissions:** người dùng/nhóm/ACL, chính sách truy cập tài nguyên.
4. **Process isolation:** không gian địa chỉ và tài nguyên được quản lý theo process.
5. **Sandboxing:** giới hạn system calls, namespace, tài nguyên hoặc quyền của chương trình.
6. **Application security:** xác thực, ủy quyền, validation, xử lý input và secret.

Phần cứng tạo **cơ chế bảo vệ nền**, OS áp dụng **chính sách hệ thống**, còn ứng dụng phải bảo vệ **hợp đồng nghiệp vụ**. Kernel không thể tự biết một người dùng có được xem hóa đơn của người khác hay không nếu ứng dụng cung cấp API truy vấn không kiểm tra quyền.

### Virtual memory không chống mọi lỗi bảo mật

Trong cùng một process, các thư viện thường có thể truy cập nhiều vùng dữ liệu cùng address space theo quyền của process. Một lỗi tràn buffer trong mã native hoặc code độc hại chạy với quyền của ứng dụng có thể làm hỏng dữ liệu process đó dù vẫn không thể ghi thẳng trang kernel được bảo vệ.

Các biện pháp như ASLR, DEP/NX, stack canaries, memory-safe languages và sandbox giúp giảm rủi ro ở các lớp khác nhau, nhưng **không phải một công tắc duy nhất bảo đảm an toàn tuyệt đối**.

### Container và máy ảo khác nhau

**Container** trên Linux thường dùng namespace, cgroups, capability, filesystem isolation và những cơ chế khác để cô lập/quản lý process; các container thông thường **chia sẻ kernel host**.

**Virtual machine (VM)** được hỗ trợ bởi hypervisor và phần cứng ảo hóa có thể chạy **guest OS/kernel riêng**, với ranh giới cô lập kiểu khác.

```text
Container:
App A / runtime    App B / runtime
       |                 |
     Container isolation & resources
                    |
               Host kernel
                    |
                Hardware

Virtual machine:
Guest app
    |
Guest OS / kernel
    |
Virtual hardware interface
    |
Hypervisor / host infrastructure
    |
Hardware
```

**Container không mặc nhiên là “máy ảo nhẹ có kernel riêng”**. Ngược lại, một VM không tự giải quyết lỗi phân quyền nghiệp vụ bên trong ứng dụng.

### Quyền truy cập I/O và syscall

Process không được mặc định mở mọi file chỉ vì có đường dẫn. Kernel kiểm tra quyền OS, nhưng còn có thể có **sandbox policy, MAC, container restrictions và các cơ chế bảo vệ khác**. Một API HTTP có thể bị từ chối bởi ứng dụng/máy chủ dù socket và mạng hoạt động bình thường.

## 18. CPU-bound, memory-bound và I/O-bound

Khi một chương trình chạy chậm, hỏi “CPU có mạnh không?” chưa đủ. Ta cần tìm **tài nguyên chi phối độ trễ hoặc thông lượng của công việc**.

### CPU-bound: chi phí tính toán chi phối

Ví dụ tính một hàm số học rất nhiều lần trên dữ liệu đã nằm trong cache. Thời gian có thể phụ thuộc số chỉ thị, pipeline, vectorization, khả năng song song và hiệu suất CPU.

Tối ưu thường hướng vào:

- Chọn thuật toán có ít thao tác hữu ích hơn.
- Tránh tính toán lặp không cần thiết.
- Dùng thuật toán vector hóa, batch hoặc phần cứng phù hợp.
- Phân bổ công việc trên nhiều core khi dữ liệu và hợp đồng cho phép.

### Memory-bound: truy cập/chuyển dữ liệu chi phối

Ví dụ quét hàng trăm GB dữ liệu với rất ít phép toán trên mỗi byte. CPU có thể còn năng lực tính toán nhưng phải chờ dữ liệu từ cache/DRAM.

Tối ưu thường hướng vào:

- Giảm **byte cần đọc/ghi**.
- Duyệt liên tiếp để tăng locality.
- Chọn cấu trúc dày đặc thay vì pointer chasing không cần thiết.
- Nén/phân khối dữ liệu khi chi phí giải nén cho phép.
- Tận dụng cache và NUMA awareness khi workload lớn.

### I/O-bound: thiết bị hoặc mạng chi phối

Ví dụ gọi database từ xa 1.000 lần tuần tự; nếu mỗi lượt có overhead/latency mạng, CPU có thể dành nhiều thời gian chờ.

Tối ưu:

- **Batch** nhiều truy vấn khi API và nghiệp vụ cho phép.
- Dùng concurrency/async cho các tác vụ độc lập.
- Giảm request/round-trip, chọn chỉ mục và cấu trúc truy vấn phù hợp.
- Sử dụng caching với quy tắc độ mới và nhất quán rõ ràng.

### Bảng quan sát

| Dấu hiệu | Giả thuyết đáng thử | Cần đo thêm |
| --- | --- | --- |
| Một core bận liên tục, ít chờ I/O | CPU-bound | CPU time, cycles, flame graph |
| Nhiều cache miss, băng thông RAM cao | Memory-bound | Cache/TLB, memory bandwidth, bytes touched |
| Thread ngủ/chờ nhiều, CPU thấp | I/O-bound hoặc lock-bound | Blocked time, request latency, lock contention |
| Bộ nhớ tăng nhanh và GC dày | Allocation/GC pressure | Heap profile, allocation rate, pause/latency |
| Disk latency cao | Storage bottleneck | IOPS, throughput, queue depth, filesystem metrics |
| p99 tăng khi lưu lượng cao | Queueing/contended resource | Queue depth, utilization, tail latency |

Chỉ số CPU thấp không **tự chứng minh** I/O-bound: thread có thể đang chờ lock, timer, scheduler hoặc rate limit. Cần quan sát thực tế thay vì gán nhãn từ một chỉ số.

### Mô hình hiệu năng định lượng đơn giản

Nếu cần xử lý `B` byte với băng thông hiệu dụng `R` byte/giây và bỏ qua phần chồng lấp, thời gian chuyển dữ liệu có cận mang tính trực giác:

\[
T_{\mathrm{transfer}}\gtrsim \frac{B}{R}.
\]

Nếu phải thực hiện `n` lượt gọi mạng **tuần tự**, mỗi lượt có độ trễ `L` trong mô hình giản lược:

\[
T_{\mathrm{network}}\approx nL + T_{\mathrm{payload}}.
\]

Các biểu thức này không phải công thức chính xác cho mọi workload: cache, truyền song song, pipelining, retransmission, queueing và server-side work có thể thay đổi đáng kể.

### Amdahl: song song không giúp phần tuần tự biến mất

Nếu tỉ lệ `p` của thời gian công việc có thể tăng tốc vô hạn, trong khi `1-p` là phần vẫn tuần tự, tốc độ tăng tối đa theo mô hình Amdahl là:

\[
S_{\max}=\frac{1}{1-p}.
\]

Ví dụ `p=0.8` thì `S_{\max}=5`. Dù có rất nhiều core, phần tuần tự còn lại ngăn tốc độ tăng vô hạn. Trên thực tế còn có chi phí tạo task, đồng bộ, truyền dữ liệu và cạnh tranh bộ nhớ.

## 19. Quan sát chương trình theo tầng: đo trước khi tối ưu

Khi ứng dụng chậm, một câu hỏi quan trọng không phải “mã có bao nhiêu dòng?”, mà là **thời gian đã trôi qua ở tầng nào**. Tập trung vào tầng sai có thể làm chương trình phức tạp hơn nhưng không nhanh hơn.

### Thời gian thực và thời gian CPU

- **Wall-clock time (thời gian thực):** khoảng thời gian từ khi tác vụ bắt đầu tới khi kết thúc, bao gồm lúc chờ CPU, I/O, lock và dịch vụ khác.
- **CPU time:** lượng thời gian CPU thực thi mã trong chế độ người dùng/kernel cho process hoặc thread theo cách OS đo.
- **Latency:** thời gian một request/tác vụ phản hồi.
- **Throughput:** số đơn vị công việc hoàn tất mỗi giây.

Một process có thể mất 5 giây wall-clock để đợi một yêu cầu mạng, trong khi CPU time rất nhỏ. Ngược lại, một vòng lặp CPU-bound có CPU time gần với wall-clock trong những điều kiện giản lược.

### Ví dụ đo bằng Python

```python
from time import perf_counter, process_time


def measure(task):
    wall_start = perf_counter()
    cpu_start = process_time()

    result = task()

    return {
        "result": result,
        "wall_seconds": perf_counter() - wall_start,
        "cpu_seconds": process_time() - cpu_start,
    }
```

`perf_counter` thích hợp cho đo khoảng thời gian trôi qua; `process_time` đo CPU time process, không tính thời gian ngủ theo ngữ nghĩa Python. Đây là khung minh họa; benchmark nghiêm túc cần chạy lặp, xử lý warm-up, thống nhất dữ liệu và quan sát phân bố.

### Dùng công cụ theo tầng

| Mục tiêu | Phương pháp/công cụ thường dùng | Ghi chú |
| --- | --- | --- |
| Tìm hàm tốn CPU | Profiler, sampling, flame graph | Phân biệt user-space/native/JIT khi có |
| Tìm lời gọi OS | Syscall tracing, ETW hoặc cơ chế tương đương | Chi phí tracing có thể ảnh hưởng chương trình |
| Tìm memory pressure | RSS, heap profiling, allocation profiling | RSS khác tổng kích thước object của runtime |
| Phân tích cache/TLB | Hardware counters, performance profiler | Cần hiểu định nghĩa counter và phần cứng |
| Đo I/O storage | IOPS, bytes, queue depth, latency | Phải phân biệt page cache với truy cập thiết bị |
| Đo network | RTT, retransmissions, throughput, socket queues | Độ trễ server cũng có thể chi phối |
| Tìm contention | Thread traces, lock metrics, blocked time | CPU thấp không tự kết luận là lỗi network |
| Theo dõi request | Logs có correlation ID, metrics, distributed traces | Tránh log dữ liệu nhạy cảm |

Ví dụ tên công cụ thường gặp là `strace` hoặc `perf` trên Linux, Windows Performance Recorder/Analyzer hoặc ETW trên Windows. Công cụ cụ thể thay đổi theo OS và yêu cầu quyền truy cập; ở đây không cần chạy lệnh hệ thống để hiểu mô hình.

### Phân biệt “runtime lỗi” với “kernel lỗi”

Một ứng dụng Python bị `MemoryError` có thể gặp giới hạn heap/runtime, giới hạn process hoặc thiếu bộ nhớ OS. Một chương trình C bị segmentation fault có thể do truy cập địa chỉ không hợp lệ. Một lời gọi I/O trả lỗi có thể xuất phát từ quyền, quota, thiết bị hoặc định dạng đường dẫn.

Không có quy tắc rằng **tên ngoại lệ chỉ ra duy nhất thành phần bị hỏng**. Cần phối hợp stack trace, trạng thái tài nguyên và nhật ký ở các tầng.

## 20. Case study: một request “tạo đơn hàng” đi qua toàn hệ thống

Giả sử một dịch vụ web nhận JSON:

```json
{
  "order_id": "OD-1001",
  "lines": [
    {"unit_price_minor": 1250, "quantity": 2},
    {"unit_price_minor": 300, "quantity": 3}
  ]
}
```

Yêu cầu là kiểm tra dữ liệu, tính tổng, lưu vào database rồi trả kết quả. Ta xét **đường đi khái niệm** từ thiết bị mạng tới phản hồi.

### Bước 1 — NIC nhận dữ liệu, OS quản lý packet/socket

Thiết bị mạng nhận khung dữ liệu phù hợp và chuyển dữ liệu vào vùng bộ nhớ/queue theo cơ chế driver/DMA. Kernel network stack và các tầng bảo mật/giao thức liên quan xử lý cho tới khi các bytes cần thiết sẵn sàng để ứng dụng nhận qua socket.

**Lưu ý:** Nếu HTTP server sử dụng TLS termination ở proxy hoặc QUIC, đường đi có thể phân chia giữa nhiều process/máy và nhiều thành phần khác. Cấu trúc cụ thể không cố định.

### Bước 2 — Scheduler cho thread hoặc event-loop task tiến hành

Khi socket có dữ liệu hoặc I/O hoàn tất, server được thông báo/đánh thức theo mô hình API. Scheduler cấp CPU cho thread phù hợp; runtime server cho một coroutine hoặc request handler tiếp tục nếu dùng async.

Không phải server phải tạo một OS thread mới cho từng request. Nó có thể dùng worker thread pool, process pool hoặc event loop.

### Bước 3 — Runtime và thư viện phân tích giao thức

HTTP server/framework đọc bytes, phân tích header/body, kiểm tra độ dài/encoding và chuyển JSON thành kiểu dữ liệu của ngôn ngữ. Ví dụ trong Python có thể nhận `dict` và `list`.

Nếu JSON sai cú pháp hoặc body quá lớn, yêu cầu có thể bị từ chối **trước khi chạy logic đơn hàng**. Nếu có JSON hợp lệ nhưng `quantity=-3`, cần **validation nghiệp vụ** ở tầng ứng dụng.

### Bước 4 — CPU thực hiện tính toán và runtime quản lý object

Giả sử đầu vào đã được xác nhận là hai dòng số nguyên không âm:

\[
T=1250\times2+300\times3=3400.
\]

Runtime tạo/truy cập object số, list và dict theo ngôn ngữ; CPU thực thi chỉ thị máy của runtime hoặc mã đã biên dịch. Nếu một số giá trị nằm trong cache, phép cộng có thể gần như không cần I/O; không có lý do để gọi kernel **cho từng phép nhân**.

### Bước 5 — Gọi database qua network hoặc IPC

Thư viện database biến thao tác lưu thành giao thức của hệ quản trị. Nếu database là một process khác hoặc ở máy khác, OS xử lý socket/IPC. Máy chủ database có scheduler, runtime/native code, buffer pool, transaction manager và đường I/O đĩa của riêng nó.

Một câu lệnh SQL có thể dẫn đến:

- Tra cứu chỉ mục.
- Kiểm tra khóa duy nhất và ràng buộc.
- Giữ lock hoặc kiểm tra phiên bản.
- Ghi log giao dịch (WAL) và quản lý commit.
- Trả xác nhận thành công hoặc lỗi.

**“Ứng dụng đã gửi câu SQL” không tương đương “database đã commit”.** Phải chờ/kiểm tra phản hồi theo giao thức và quy định độ bền, nhất quán.

### Bước 6 — Server tạo response

Sau khi lưu thành công, handler xây object phản hồi, serialize thành JSON bytes, rồi dùng HTTP server/socket gửi đi. CPU thực hiện những bước tính/serialize, OS và thiết bị chuyển dữ liệu.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as NIC / OS network
    participant A as App runtime + handler
    participant D as Database service
    C->>N: HTTP POST JSON
    N->>A: Bytes sẵn sàng
    A->>A: Parse và validate
    A->>A: Tính total_minor = 3400
    A->>D: INSERT/transaction
    D-->>A: Commit/ack hoặc lỗi
    A->>N: Serialize response
    N-->>C: HTTP response
```

### Các lớp lỗi có thể xuất hiện

| Điểm hỏng | Biểu hiện có thể | Cần xử lý ở đâu? |
| --- | --- | --- |
| Network/client | Timeout, kết nối đứt, packet loss | Client/server timeout và giao thức |
| HTTP/parser | JSON sai, body quá lớn | Framework và validation |
| Business logic | Giá âm, số lượng quá giới hạn | Hợp đồng ứng dụng |
| Runtime | Thiếu bộ nhớ, lỗi kiểu | Runtime/error handling |
| Database | Trùng `order_id`, deadlock, hết quota | DB adapter/transaction/retry |
| Storage | Thiết bị lỗi, đầy đĩa | OS/DB và giám sát |
| Concurrency | Hai request tạo cùng đơn | Idempotency và uniqueness/transaction |

### Tại sao cần idempotency?

Nếu database **đã commit**, nhưng phản hồi HTTP bị mất, client có thể retry. Nếu server tạo thêm đơn hoặc thu tiền lần nữa, nghiệp vụ bị lặp.

Một thiết kế dùng `order_id` hoặc một **idempotency key** có phạm vi rõ có thể đảm bảo những yêu cầu lặp được nhận biết và trả kết quả phù hợp, kết hợp **ràng buộc duy nhất và giao dịch**. Retry “trên lỗi mạng” không tự biến một lệnh có tác dụng phụ thành thao tác an toàn lặp.

### Tối ưu tại đúng điểm nghẽn

Nếu mất 3 ms để parse/tính tổng nhưng 200 ms để chờ database, tối ưu phép cộng nhanh hơn 50% chỉ tiết kiệm tối đa khoảng 1,5 ms theo mô hình đơn giản. Có thể cần giảm round trip, sửa truy vấn/index, giới hạn tải hoặc tối ưu transaction trước.

**Sức mạnh của tư duy nhiều tầng** là tìm đúng nơi cần can thiệp mà vẫn giữ nguyên hợp đồng kết quả.

## 21. Case study thứ hai: chương trình dòng lệnh xử lý tệp lớn

Một chương trình cần tính tổng số dòng hợp lệ trong tệp văn bản rất lớn. Hai cách:

```python
# Cách 1: có thể giữ toàn bộ nội dung dưới dạng str trong RAM.
with open("events.txt", encoding="utf-8") as f:
    lines = f.readlines()
valid_count = sum(1 for line in lines if line.startswith("OK "))
```

```python
# Cách 2: đọc và xử lý từng dòng, không giữ toàn bộ tệp.
valid_count = 0
with open("events.txt", encoding="utf-8") as f:
    for line in f:
        if line.startswith("OK "):
            valid_count += 1
```

Hai cách đều duyệt `n` dòng theo một mô hình đơn giản, nhưng cách 1 giữ nhiều object chuỗi và tham chiếu list cùng lúc, còn cách 2 chỉ cần lưu dữ liệu dòng đang xử lý và buffer liên quan ở tầng I/O.

### Phân tích theo từng tầng

- **Ứng dụng/thuật toán:** kiểm tra tiền tố dòng.
- **Runtime Python:** cấp phát chuỗi, thực hiện vòng lặp, decode UTF-8 và buffer.
- **Kernel:** quyền tệp, file descriptor, page cache và yêu cầu đọc.
- **Phần cứng:** DRAM/cache, thiết bị lưu trữ khi cần, CPU thực hiện kiểm tra.

### Vì sao cách 2 thường tiết kiệm RAM?

Nếu tệp có hàng triệu dòng, `readlines()` giữ một list tham chiếu tới nhiều chuỗi. Cách đọc streaming **không cần giữ mọi dòng**, do đó footprint ứng dụng có thể nhỏ hơn nhiều.

Tuy nhiên, không nên nói “streaming chỉ dùng đúng O(1) byte với mọi đầu vào”: nếu có một dòng cực dài, buffer/chuỗi của dòng ấy có thể rất lớn; chi phí tính theo **độ dài dòng tối đa** và buffering. Nếu bài toán cần sắp xếp toàn bộ dữ liệu, việc xử lý streaming đơn giản còn có thể không đủ.

### Khi nào nút thắt thay đổi?

- Với ổ đĩa lạnh và tệp rất lớn, đọc storage có thể chi phối.
- Với dữ liệu đã nằm trong page cache, CPU decode và phân tích dòng có thể chi phối.
- Với tệp nén, chi phí giải nén có thể thay đổi cân bằng CPU/I/O.
- Với nhiều process cùng đọc, RAM bandwidth và I/O queue có thể trở thành giới hạn chung.

Vì vậy trước khi tối ưu, cần đo đúng môi trường và workload.

## 22. ISA, ABI, API và runtime contract khác nhau thế nào?

Một nguồn nhầm lẫn lớn là nhiều tầng đều có “giao diện”, nhưng **đối tượng sử dụng và nội dung bảo đảm** khác nhau.

### ISA — giao diện phần cứng cho mã máy

**Instruction Set Architecture** mô tả chỉ thị, thanh ghi, cơ chế ngoại lệ và những hành vi kiến trúc mà mã máy sử dụng. Một executable chứa mã máy x86-64 không tự chạy trực tiếp như mã native AArch64 nếu không có biên dịch lại, binary translation hoặc môi trường tương thích.

### ABI — quy ước tương tác ở mức nhị phân

**Application Binary Interface** có thể quy định:

- Cách truyền tham số và trả kết quả qua thanh ghi/stack.
- Cách bố trí stack frame, alignment, layout của kiểu dữ liệu.
- Tên symbol, quy tắc liên kết thư viện và một số quy ước xử lý ngoại lệ.
- Giao diện syscall hoặc binary interface khác theo nền tảng.

Hai thư viện được biên dịch cho cùng ISA nhưng **ABI không tương thích** có thể vẫn không gọi nhau đúng. Ví dụ có thể khác về calling convention, cách đặt tên symbol hoặc layout một struct.

### API — hợp đồng lập trình ở mức nguồn

Một API như:

```python
def read_config(path: str) -> dict[str, str]:
    ...
```

cam kết về cách gọi và ý nghĩa kết quả ở mức chương trình. Hai implementation có thể cung cấp cùng API nhưng được biên dịch cho ISA khác nhau, hoặc dùng OS syscall khác nhau.

### Runtime contract — ngữ nghĩa ngôn ngữ và thư viện

Python `list.append`, Java `synchronized`, JavaScript `Promise` hay Rust ownership dựa trên các quy tắc ngôn ngữ/runtime. Cách hiện thực có thể dùng CPU, kernel, heap và thư viện native theo nhiều cách mà vẫn phải giữ **ngữ nghĩa được cam kết**.

### Bảng phân biệt

| Lớp hợp đồng | Người dùng chính | Ví dụ lỗi khi không tương thích |
| --- | --- | --- |
| ISA | Mã máy và CPU | Chạy chỉ thị không được CPU hỗ trợ |
| ABI | Object code, thư viện native, loader | Tham số bị đọc sai, struct khác layout |
| OS system-call API | Runtime/thư viện/ứng dụng gọi OS | Syscall không có hoặc tham số không hợp lệ |
| Language runtime | Mã ngôn ngữ, thư viện | Bytecode/runtime version không tương thích |
| Application API | Các module/client nghiệp vụ | Đổi đơn vị tiền, thay ngữ nghĩa lỗi |

**Tính portable** có nhiều cấp: mã nguồn có thể portable, binary chưa chắc portable; API có thể giống nhau, hành vi của filesystem hoặc OS scheduler vẫn có điểm khác.

## 23. Khi hệ thống lỗi: truy tìm đúng tầng

Hãy giả sử một dịch vụ thỉnh thoảng trả HTTP 500 khi lưu dữ liệu. Không nên lập tức kết luận “CPU hỏng”, “Python chậm” hay “database luôn sai”. Cần đặt giả thuyết theo đường dữ liệu và kiểm chứng.

### Một sơ đồ chẩn đoán khái niệm

```mermaid
flowchart TD
    A["Request lỗi hoặc chậm"] --> B{"Handler đã được gọi?"}
    B -- "Không" --> C["Kiểm tra proxy, kết nối, TLS, server queue"]
    B -- "Có" --> D{"Lỗi trước khi truy vấn DB?"}
    D -- "Có" --> E["Kiểm tra parse, validation, runtime exceptions"]
    D -- "Không" --> F{"DB đã commit?"}
    F -- "Không rõ" --> G["Trace transaction, timeout, idempotency"]
    F -- "Đã commit" --> H["Kiểm tra serialize, network response và retry"]
    F -- "Chưa commit" --> I["Kiểm tra constraint, lock, storage và DB error"]
```

### Đừng nhầm lỗi tầng thấp với ý nghĩa nghiệp vụ

| Biểu hiện | Có thể bắt nguồn từ | Cách kiểm tra |
| --- | --- | --- |
| `PermissionError` khi mở tệp | Quyền filesystem/sandbox hoặc đường dẫn | Quyền hiệu lực, owner, path, sandbox |
| `UnicodeDecodeError` | Bytes không đúng encoding đã chọn | Encoding và dữ liệu nguồn |
| `ConnectionTimeout` | Network, server load, policy timeout | RTT, logs, trace, queue |
| `MemoryError`/OOM | Object growth, giới hạn RAM/cgroup, allocator | Heap/RSS, usage, cgroup/OS logs |
| Tăng CPU bất thường | Vòng lặp, GC, spin lock, retry | CPU profiler, stack traces |
| Ghi dữ liệu thành công nhưng client báo lỗi | Mất response hoặc lỗi sau commit | Transaction IDs, idempotency keys |
| Kết quả sai dù không exception | Logic, kiểu số, concurrency, cache stale | Contract tests, tracing, invariants |

Không có dấu hiệu nào xác định **một nguyên nhân duy nhất**. Cần đủ dữ liệu: log theo request, trace theo span, số liệu hệ thống, kết quả kiểm tra và điều kiện tái hiện.

### Thiết lập ngân sách thời gian của một request

Một request có thể gồm:

\[
T_{\mathrm{total}}
=T_{\mathrm{queue}}+T_{\mathrm{parse}}+T_{\mathrm{compute}}
+T_{\mathrm{DB}}+T_{\mathrm{serialize}}+T_{\mathrm{network}}.
\]

Đây là phép phân rã *khái niệm* cho các bước chủ yếu tuần tự. Trong hệ thống có chồng lấp I/O/tính toán, không thể luôn cộng các số đo span một cách đơn giản do thời gian có thể trùng lặp.

Một số câu hỏi chẩn đoán tốt:

1. Thời gian chủ yếu dành **chạy CPU** hay **chờ**?
2. Nếu chờ, đang chờ **I/O, khóa, CPU, bộ nhớ hay giới hạn ngoài**?
3. Đã có **trạng thái phía máy chủ** đổi trước khi timeout chưa?
4. Có bản ghi/sự kiện nào xác nhận transaction thành công không?
5. Có phát sinh nhiều request lặp vì retry, khiến tải tăng thêm?

### Cơ chế retry có thể khuếch đại lỗi

Nếu database chậm, ứng dụng tăng retry không giới hạn, số request có thể tăng và làm database càng chậm. Hệ thống cần **giới hạn retry, backoff, jitter, timeout và kiểm soát idempotency** theo loại thao tác.

Tất cả đều là vấn đề phối hợp giữa **logic ứng dụng, runtime quản lý request, scheduler và tài nguyên phần cứng/OS**.

## 24. Những ngộ nhận thường gặp

### “CPU đọc trực tiếp và hiểu mã Python”

Không. CPU thực thi mã máy; interpreter, compiler hoặc runtime hiện thực ý nghĩa của Python bằng mã máy và các dịch vụ liên quan.

### “Kernel là một chương trình chạy trên CPU thứ hai”

Không mặc định. Kernel và mã user được các CPU core thực thi theo cơ chế đặc quyền, ngắt và lập lịch. Kernel không phải một máy tính riêng.

### “Mọi phép toán đều cần system call”

Không. Tính toán trong thanh ghi/cache và nhiều thao tác user-space chạy không cần vào kernel tại mỗi bước.

### “Một system call đồng nghĩa tạo process mới”

Không. System call chuyển quyền thực thi để dùng dịch vụ OS; process creation chỉ là **một nhóm chức năng** cụ thể.

### “System call luôn làm thread bị context switch”

Không. Kernel có thể phục vụ rồi trả về cùng thread; context switch xảy ra khi scheduler thực sự chuyển luồng thực thi.

### “Process và thread là một”

Không. Process là ranh giới tài nguyên/address space; thread là luồng điều khiển. Nhiều thread thường chia sẻ address space trong cùng process.

### “Đồng thời nghĩa là nhiều core chạy cùng lúc”

Không. Đồng thời có thể là xen kẽ trên một core. Song song vật lý cần khả năng thực thi đồng thời thực tế.

### “Thread bị block là đang dùng hết một CPU core”

Không. Chờ I/O hoặc lock có thể cho phép scheduler chạy thread khác. Tuy nhiên polling/spin loop lại có thể tiêu tốn CPU.

### “Biến cục bộ luôn lưu trên stack”

Không. Compiler có thể dùng register hoặc tối ưu bỏ biến, và object được tham chiếu bởi local name có thể nằm trên heap.

### “Heap là toàn bộ RAM của tiến trình”

Không. Process còn có stack, code, mapping, dữ liệu tĩnh, page cache liên quan và các vùng tài nguyên khác.

### “TLB miss nghĩa là phải đọc đĩa”

Không. TLB miss có thể được xử lý bằng page-table walk khi trang đã ánh xạ hợp lệ trong RAM.

### “Page fault luôn là segmentation fault”

Không. Nhiều page fault hợp lệ được OS xử lý để cấp trang hoặc nạp dữ liệu. Truy cập trái quyền/không hợp lệ có thể dẫn tới lỗi bị báo cho tiến trình.

### “`malloc` luôn gọi kernel và cấp phát RAM vật lý ngay”

Không. Allocator có thể dùng vùng nhớ đã lấy trước, OS có thể cấp phát trang theo nhu cầu và các nền tảng có quy tắc khác nhau.

### “Đọc tệp lần hai nhanh hơn là vì CPU đã ghi nhớ toàn bộ”

Không hẳn. Page cache của OS, cache thiết bị và buffering runtime có thể góp phần. CPU cache không phải nơi duy nhất lưu dữ liệu được đọc lại.

### “File `write` thành công nghĩa là mất điện không mất dữ liệu”

Không. Các tầng buffer, cache, filesystem và thiết bị có bảo đảm bền vững riêng. `flush` user-space cũng không nhất thiết tương đương `fsync`.

### “DMA nghĩa là CPU không làm gì cho I/O”

Không. CPU vẫn có thể phải cấu hình yêu cầu, quản lý bộ đệm, driver, completion, copy dữ liệu, đồng bộ và error handling.

### “Một socket send thành công nghĩa là server đã xử lý request”

Không. Send không tự xác nhận ứng dụng bên kia đã nhận và commit nghiệp vụ.

### “Async tự làm đoạn mã CPU-bound nhanh hơn trên nhiều core”

Không. Async chủ yếu giúp **phối hợp chờ bất đồng bộ**; CPU parallelism cần cơ chế và tài nguyên thực thi phù hợp.

### “GIL bảo đảm mọi cập nhật trạng thái Python đều nguyên tử”

Không. Các thao tác nhiều bước trên trạng thái chia sẻ vẫn cần thiết kế đồng bộ đúng; cách triển khai Python còn có thể thay đổi theo phiên bản/build.

### “Container có kernel riêng như VM”

Không trong mô hình Linux container thông thường. Container chia sẻ kernel host, còn VM có thể chạy guest kernel riêng trên phần cứng ảo hóa.

### “Có kiểu dữ liệu hợp lệ thì nghiệp vụ luôn đúng”

Không. Hệ thống kiểu giúp loại trừ một số thao tác sai, nhưng không chứng minh phân quyền, số dư, thứ tự hoặc giao dịch chính xác.

### “Chỉ cần tăng số core là hệ thống tăng tốc tuyến tính”

Không. Phần tuần tự, memory bandwidth, lock, I/O, queue và overhead song song hạn chế tăng tốc.

### “CPU thấp nghĩa là chương trình không có vấn đề hiệu năng”

Không. Nó có thể đang chờ network, disk, lock, timer hoặc bị rate limit. Đo đúng bottleneck mới là bước đầu.

## 25. Bài tập thực hành: lần theo các tầng thực thi

Hãy làm trước khi xem đáp án. Với mỗi bài, chỉ rõ **phần nào do ứng dụng, runtime, kernel hay phần cứng đảm trách**; nếu cần đưa ra số liệu, ghi các giả định của phép tính.

**Bài 1 — Các tầng.** Một chương trình Python gọi `print("OK")`. Hãy mô tả ít nhất ba tầng liên quan từ mã nguồn tới việc ký tự xuất hiện ở terminal. CPU có hiểu trực tiếp từ khóa `print` của Python không?

**Bài 2 — ISA và ABI.** Hai máy có CPU cùng ISA nhưng hệ điều hành và ABI khác nhau. Có thể khẳng định cùng một executable native luôn chạy được trên cả hai không? Vì sao?

**Bài 3 — Biên dịch và thông dịch.** Giải thích vì sao nói “Python không bao giờ biên dịch” là sai đối với CPython thông thường. Bytecode CPython có phải chính là lệnh CPU của mọi kiến trúc không?

**Bài 4 — System call.** Một ứng dụng tính `a+b` rồi mở tệp. Phần nào có thể chạy hoàn toàn trong user mode và phần nào thường cần kernel? Một system call có bắt buộc tạo process mới không?

**Bài 5 — Process và thread.** Một máy chủ chạy hai process của cùng executable, mỗi process có bốn OS thread. Hỏi có bao nhiêu process và bao nhiêu thread trong ví dụ? Những thread nào thường chia sẻ không gian địa chỉ?

**Bài 6 — Context switch.** Hãy phân biệt (a) thread gọi `read` và nhận kết quả ngay, (b) thread gọi `read` và bị block đợi dữ liệu, scheduler chuyển sang thread khác. Trường hợp nào rõ ràng có context switch?

**Bài 7 — TLB và page fault.** Một CPU tra cứu địa chỉ ảo không thấy trong TLB nhưng page table có ánh xạ hợp lệ. Có nhất thiết xảy ra page fault hoặc truy cập đĩa không?

**Bài 8 — Đếm trang.** Một vùng dữ liệu liên tiếp 64 KiB được căn chỉnh trang, trang có kích thước 4 KiB. Vùng đó cần bao nhiêu trang để chứa dữ liệu? Con số ấy có tự bảo đảm các trang đã có sẵn trong RAM không?

**Bài 9 — Cache line.** Một mảng số nguyên 64 bit được căn chỉnh và lưu liên tiếp, cache line 64 byte. Mỗi line tối đa chứa bao nhiêu phần tử nguyên vẹn theo giả định không có padding? Điều này liên quan gì tới locality?

**Bài 10 — Bộ nhớ và bố trí dữ liệu.** Một mảng dày đặc 2 triệu phần tử, mỗi phần tử 8 byte. Tính payload thập phân MB. Vì sao một `list[int]` Python không nhất thiết có footprint đúng bằng phép tính đó?

**Bài 11 — Blocking.** Trong mô hình thread OS thông thường, một thread đợi I/O trong trạng thái blocked có phải đang dùng 100% CPU core không? Khi nào một cách đợi có thể tiêu tốn CPU cao?

**Bài 12 — Async.** Hai coroutine mỗi cái `await asyncio.sleep(1)` có thể có khoảng thời gian chờ chồng lấp. Từ điều đó có thể kết luận hai phép tính CPU-bound thuần Python sẽ được chạy song song trên hai core nhờ cùng một event loop không?

**Bài 13 — Lost update.** Hai thread cùng đọc bộ đếm 10, tính 11 rồi ghi 11. Kết quả cuối là bao nhiêu? Cần loại cơ chế nào để hai phép tăng liên tiếp có thể được bảo đảm đúng?

**Bài 14 — Cập nhật tồn kho.** Một cửa hàng chỉ còn 1 sản phẩm. Hai request đồng thời gọi `if stock > 0: stock -= 1`. Vì sao check riêng và update riêng không đủ? Nêu một giải pháp trong một tiến trình và một giải pháp trong SQL.

**Bài 15 — File read.** Khi chương trình đọc file lần thứ hai nhanh hơn lần đầu, có thể là nhờ những cache/buffer nào? `read` ở Python có bắt buộc tương ứng chính xác một syscall `read` của OS không?

**Bài 16 — File và encoding.** Kernel đọc thành công bytes của file, nhưng Python báo `UnicodeDecodeError` khi dùng UTF-8. Tầng nào đang báo dữ liệu không thỏa quy tắc? Điều đó có chứng minh SSD hỏng không?

**Bài 17 — Độ bền.** Một lời gọi `write` trả thành công và `flush` đã được gọi ở user space. Có thể kết luận dữ liệu chắc chắn còn nguyên sau khi mất điện đột ngột không? Cần xem thêm gì?

**Bài 18 — DMA.** Một NIC sử dụng DMA để đưa dữ liệu vào RAM. CPU có hoàn toàn không tham gia quá trình nhận không? Vì sao quyền truy cập DMA quan trọng?

**Bài 19 — HTTP.** Client gọi `socket.send` thành công, nhưng response bị timeout. Có thể chắc chắn server chưa xử lý hoặc database chưa commit không? Khi retry thao tác tạo đơn, cần bảo vệ gì?

**Bài 20 — CPU và I/O.** Một ứng dụng thực hiện 1.000 request mạng tuần tự, mỗi request có khoảng 5 ms latency tính trong mô hình giản lược, bỏ qua chi phí khác. Thời gian tối thiểu theo phép cộng tuần tự xấp xỉ bao nhiêu giây? Vì sao batching/concurrency có thể giúp nhưng không miễn phí?

**Bài 21 — Amdahl.** Nếu `75%` thời gian có thể song song hóa vô hạn, phần còn lại không đổi, tốc độ tăng tối đa theo Amdahl là bao nhiêu? Có đạt được mức đó với bốn core thực tế không?

**Bài 22 — Quan sát.** Một request mất 2 giây wall-clock nhưng process chỉ dùng 20 ms CPU time cho yêu cầu trong điều kiện cô lập. Nên điều tra những nguồn chờ nào trước khi tối ưu phép nhân và phép cộng?

**Bài 23 — Container và VM.** Một container Linux và một VM dùng cùng máy chủ có sử dụng kernel theo cùng cách không? Cần tránh nhầm lẫn nào khi chọn biện pháp cô lập?

**Bài 24 — Vòng đời dữ liệu.** Một process kết thúc bất thường sau khi ghi vào bộ đệm Python nhưng trước khi gọi các thao tác bảo đảm ghi bền phù hợp. Có thể suy rằng mọi bytes đã vào disk không? Những tài nguyên nào thường được OS thu hồi khi process kết thúc?

**Bài 25 — Tính tổng đơn hàng.** Với hai dòng `(1250,2)` và `(300,3)`, tính tổng. Nếu database đã commit nhưng client không nhận được response, logic tính tổng có cần thay đổi để xử lý retry không? Hệ thống cần thêm cam kết nào?

**Bài 26 — Stream file lớn.** Vì sao `for line in f` thường cần RAM ứng dụng ít hơn `f.readlines()`? Có được khẳng định cách streaming dùng hằng số byte không phụ thuộc độ dài dòng không?

**Bài 27 — Lỗi phân quyền.** Một process có con trỏ hợp lệ trong vùng heap của chính nó nhưng user không có quyền đọc file `secret.txt`. Vì sao việc sở hữu địa chỉ heap không cho phép bypass cơ chế bảo vệ file của OS?

**Bài 28 — Số core và năng suất.** Một chương trình xử lý mảng liên tiếp lớn, CPU không sử dụng hết ALU nhưng băng thông DRAM đã ở giới hạn. Tăng số thread tính toán có chắc tăng throughput không? Nêu giải pháp khác.

**Bài 29 — ABI/đường gọi.** Một thư viện native được biên dịch với quy ước truyền tham số và layout struct khác chương trình gọi. Dù hai bên cùng ISA, điều gì có thể xảy ra? API ở mã nguồn có đủ để bảo đảm binary compatibility không?

**Bài 30 — Câu hỏi tổng hợp.** Hãy tự vẽ đường đi của một request HTTP nhận JSON, phân tích dữ liệu, truy vấn SQL rồi trả JSON. Gắn nhãn **CPU, RAM/cache, runtime, kernel, socket/NIC, database, storage** và nêu một lỗi có thể phát sinh tại mỗi tầng.

## 26. Đáp án và giải thích bài tập

### Bài 1 — Mã nguồn tới terminal

Runtime/interpreter Python hiểu và thực thi lời gọi `print`; mã máy của runtime chạy trên CPU, xử lý chuỗi và gọi giao diện output. Thư viện I/O và OS chuyển bytes đến stdout (terminal, pipe hoặc file tùy cấu hình), thiết bị/ứng dụng terminal hiển thị ký tự. **CPU không trực tiếp hiểu tên `print` của Python**.

### Bài 2 — ISA không đồng nghĩa ABI

**Không.** Dù cùng ISA, executable có thể dùng định dạng file, ABI, loader, thư viện và syscall khác. Có thể cần biên dịch lại hoặc một lớp tương thích. Ví dụ một binary nhắm vào ABI Windows không mặc định chạy trực tiếp theo native ABI Linux chỉ vì cùng CPU x86-64.

### Bài 3 — CPython và bytecode

CPython thông thường biên dịch mã nguồn Python thành bytecode cho máy ảo Python; interpreter chạy bytecode bằng mã máy của CPython. **Bytecode CPython không phải lệnh máy chung cho mọi CPU** và không được bảo đảm tương thích giữa mọi phiên bản triển khai.

### Bài 4 — System call

`a+b` có thể được tính trong user mode bằng chỉ thị CPU/routine runtime mà không cần syscall riêng cho phép cộng. Mở tệp thường cần OS kiểm tra path, quyền và cấp descriptor/handle. **System call không mặc định tạo process**.

### Bài 5 — Process và thread

Có **2 process, 8 OS thread** theo đề bài. Bốn thread trong **cùng một process** thường chia sẻ address space và nhiều tài nguyên process; thread của hai process khác nhau không tự chia sẻ biến toàn cục trong RAM, dù có thể dùng shared memory hoặc IPC.

### Bài 6 — Context switch

(a) Syscall có thể được kernel phục vụ rồi trả về cùng thread; không nhất thiết đổi thread. (b) Thread block và scheduler chuyển CPU cho thread khác thì **có context switch** theo mô hình khái niệm. Không phải mọi syscall đều block.

### Bài 7 — TLB miss

**Không.** CPU/hệ thống có thể thực hiện page-table walk, tìm ánh xạ hợp lệ rồi tiếp tục. TLB miss không tự đồng nghĩa page fault và không đòi đọc đĩa khi mapping hợp lệ sẵn.

### Bài 8 — Số trang

\[
64\ \mathrm{KiB}/4\ \mathrm{KiB}=16\ \text{trang}.
\]

Đây là số trang **địa chỉ** cần để phủ vùng đã căn chỉnh. Không bảo đảm cả 16 trang đều đã được cấp khung trang vật lý hoặc đang cư trú trong RAM. Cấp phát theo nhu cầu, file mapping và swap có thể tác động.

### Bài 9 — Cache line

Mỗi phần tử 8 byte, cache line 64 byte nên có thể chứa **8 phần tử** liên tiếp theo giả định căn chỉnh và không padding. Duyệt tuần tự có thể tận dụng nhiều phần tử trong một line; truy cập ngẫu nhiên/stride lớn có thể bỏ lỡ lợi ích đó.

### Bài 10 — Payload mảng

\[
2\,000\,000\times8=16\,000\,000\ \text{byte}=16\ \text{MB thập phân}.
\]

Một `list[int]` Python (đặc biệt ở CPython phổ biến) thường chứa **tham chiếu tới object số nguyên**, với thêm object header, allocator và overhead container, không chỉ 16 MB payload dày đặc.

### Bài 11 — Thread chờ I/O

Thread blocked thường **không dùng liên tục một CPU core** chỉ để chờ: scheduler có thể chạy thread khác. Nếu phần mềm dùng **busy-wait/polling liên tục hoặc spin lock**, nó có thể tiêu tốn CPU cao dù đang “chờ”.

### Bài 12 — Async và tính toán song song

**Không.** `await` trên timer/I/O giúp các khoảng chờ chồng lấp; một event loop đơn thread không tự chạy hai đoạn CPU-heavy đồng thời trên hai core. Có thể cần thread/process pool, nhiều process hoặc runtime có hỗ trợ parallel execution phù hợp.

### Bài 13 — Lost update

Kết quả cuối có thể là **11** thay vì 12. Để bảo đảm hai lần tăng, cần atomic increment, lock bao thao tác đọc–sửa–ghi, hoặc một cơ chế đồng bộ phù hợp theo memory model.

### Bài 14 — Đặt hàng còn một đơn vị

Hai request có thể cùng thấy `stock=1` rồi cùng chấp nhận. Trong một process có thể dùng lock để **check và decrement trong cùng critical section**. Trong SQL, có thể dùng transaction hoặc cập nhật có điều kiện kiểu `UPDATE ... SET stock=stock-1 WHERE stock>0` và **kiểm tra affected rows**, kết hợp chính sách cô lập và khóa phù hợp.

### Bài 15 — Đọc tệp lần hai

Page cache của OS, cache lưu trữ và buffering của thư viện/runtime có thể tham gia. **Một lời gọi `read` của Python không bắt buộc tương ứng một system call `read`**, vì có buffer, decoding, đọc trước hoặc nhiều lần đọc tùy lớp I/O.

### Bài 16 — Encoding

Kernel đã cung cấp bytes; **text decoder ở runtime/thư viện Python** phát hiện chuỗi byte không hợp lệ theo UTF-8 và chính sách decode đang dùng. Điều đó **không tự chứng minh thiết bị lưu trữ hỏng**: file có thể được tạo bằng encoding khác hoặc chứa dữ liệu không phải văn bản UTF-8.

### Bài 17 — Ghi bền vững

**Không thể chắc chắn.** Cần xem flush buffer ở tầng nào, `fsync` hoặc API tương đương, filesystem, metadata, storage cache và bảo đảm của thiết bị. Hoàn tất lời gọi API ở tầng ứng dụng khác với bảo đảm dữ liệu tồn tại sau sự cố nguồn điện.

### Bài 18 — DMA

CPU vẫn có thể cấu hình DMA descriptors, ra lệnh driver, xử lý interrupt/completion, quản lý memory mapping/IOMMU và giao tiếp với ứng dụng. Quyền DMA quan trọng để thiết bị không ghi/đọc vượt vùng RAM được phép.

### Bài 19 — Send và commit

**Không.** Máy chủ có thể đã nhận, xử lý và commit nhưng response bị mất. Retry phải gắn với idempotency key hoặc quy tắc nhận biết yêu cầu lặp, transaction và ràng buộc duy nhất/đối soát phù hợp với nghiệp vụ.

### Bài 20 — Thời gian mạng tuần tự

\[
1000\times5\ \mathrm{ms}=5000\ \mathrm{ms}=5\ \mathrm{s}.
\]

Theo mô hình tuần tự bỏ qua các chi phí khác, khoảng **5 giây**. Batching/concurrency có thể giảm thời gian đợi chồng lấp, nhưng bị giới hạn bởi tải server, số connection, rate limit, backpressure và yêu cầu thứ tự/tính đúng.

### Bài 21 — Amdahl

Với `p=0.75`:

\[
S_{\max}=\frac{1}{1-0.75}=4.
\]

**4×** là cận tối đa khi phần song song nhanh vô hạn trong mô hình, không phải cam kết có thể đạt bằng đúng 4 core. Với `N=4` và không tính overhead, mô hình:

\[
S(4)=\frac{1}{0.25+0.75/4}
=\frac{16}{7}\approx2.29.
\]

Trên máy thật còn chi phí scheduling, contention và giới hạn băng thông.

### Bài 22 — Wall-clock lớn, CPU nhỏ

Nên kiểm tra **I/O/DB/network latency, hàng đợi, lock contention, timer/sleep, giới hạn tài nguyên, thời gian chờ scheduler** và dịch vụ bên ngoài trước khi tối ưu phần CPU. Cần xem dữ liệu tracing/profiling vì hai số đo đơn lẻ không xác định đúng nút thắt.

### Bài 23 — Container và VM

Container Linux thông thường dùng **kernel host** với isolation/resource control; VM có thể chạy **guest OS/kernel riêng** qua hypervisor. Không coi container là máy ảo có kernel độc lập, và không coi VM tự giải quyết mọi vấn đề phân quyền ứng dụng.

### Bài 24 — Dữ liệu và kết thúc process

Không thể suy rằng mọi bytes đã bền trên đĩa; có thể còn ở user-space buffer hoặc OS/device cache. Khi process kết thúc, OS thường thu hồi address space và nhiều handle/tài nguyên theo quy tắc, nhưng **không tự biến các ghi chưa commit thành giao dịch thành công**.

### Bài 25 — Tổng đơn hàng và retry

\[
1250\times2+300\times3=2500+900=3400.
\]

Công thức tính tổng vẫn đúng; vấn đề nằm ở **hợp đồng tạo đơn và trạng thái giao dịch**, không phải phép cộng. Cần idempotency key, uniqueness/transaction và đường xử lý “đã commit nhưng response mất”.

### Bài 26 — Streaming file

`readlines()` có thể giữ tất cả dòng trong RAM dưới dạng list chuỗi; `for line in f` thường đọc/giải mã dần, giảm bộ nhớ ứng dụng. Không thể hứa hằng số byte **độc lập độ dài dòng**: một dòng dài bất thường có thể vẫn cần buffer/chuỗi rất lớn.

### Bài 27 — Quyền file khác địa chỉ RAM

Con trỏ hợp lệ cho vùng heap chỉ cho phép truy cập theo quyền memory mapping của process. Mở `secret.txt` là yêu cầu tới **file abstraction và chính sách quyền của OS**; có con trỏ không tự cho phép bypass quyền tệp hoặc sandbox.

### Bài 28 — Giới hạn DRAM

**Không chắc.** Nếu memory bandwidth đã là điểm nghẽn, thêm thread có thể tăng tranh chấp và không tăng throughput. Có thể giảm byte đọc/ghi, thay layout để tăng locality, nén dữ liệu khi có lợi, chia block hoặc dùng cache hiệu quả hơn.

### Bài 29 — ABI

Các bên có thể truyền/đọc sai tham số, stack không khớp, diễn giải sai trường struct, gây lỗi hoặc hành vi không xác định tùy môi trường. **API nguồn giống nhau không đủ bảo đảm tương thích nhị phân**; cần cùng ABI/calling convention/layout và những ràng buộc liên kết liên quan.

### Bài 30 — Sơ đồ nhiều tầng

Một sơ đồ đáp án:

```text
NIC -> kernel network/socket -> HTTP server/runtime
    -> parse JSON/validation -> tính toán trên CPU/RAM/cache
    -> database client -> socket/IPC -> DB process
    -> DB transaction/buffer pool -> storage qua kernel/driver
    -> DB response -> application serialize JSON
    -> socket/kernel/NIC -> client
```

Ví dụ lỗi theo tầng:

- NIC/network: packet loss hoặc link down.
- Kernel/socket: thiếu descriptor, timeout hoặc bộ đệm/hàng đợi bị nghẽn.
- Runtime: exception khi parse hoặc thiếu bộ nhớ.
- Ứng dụng: số lượng âm hoặc sai công thức.
- CPU/RAM: memory pressure hoặc access violation trong mã native.
- Database: unique constraint, transaction deadlock hoặc kết quả không nhất quán theo hợp đồng.
- Storage: đầy đĩa hoặc I/O failure.

Đáp án tốt không chỉ gọi tên tầng mà còn **phân biệt dữ liệu, kết quả, lỗi và trạng thái đã commit** ở mỗi ranh giới.

## 27. Checklist khi phân tích đường thực thi của một chương trình

Trước khi tối ưu, chẩn đoán hoặc triển khai một ứng dụng, hãy trả lời:

1. **Ứng dụng đang thực hiện công việc gì?** Có đặc tả đầu vào, đầu ra và lỗi nghiệp vụ không?
2. **Chương trình được thực thi bằng cơ chế nào?** Native executable, interpreter, VM, JIT, WebAssembly hay mô hình kết hợp?
3. **Mã máy tương thích với ISA và ABI nào?** Binary, thư viện native và runtime có đúng nền tảng không?
4. **Quá trình nạp/chạy gồm những thành phần nào?** Loader, dynamic linker, thư viện, runtime startup và quyền process đã phù hợp chưa?
5. **Có bao nhiêu process và thread?** Những trạng thái nào được chia sẻ, những vùng nào được cô lập?
6. **Scheduler đang cho task chạy hay task đang chờ?** Có thể phân biệt runnable, running và blocked không?
7. **Ứng dụng truy cập những vùng nhớ nào?** Heap, stack, mappings, cache và object runtime có chi phí ra sao?
8. **Có hiểu địa chỉ ảo và quyền bộ nhớ không?** TLB miss, page fault và lỗi protection có bị nhầm lẫn không?
9. **Các syscall quan trọng là gì?** Mở/đọc file, socket, memory mapping, process creation có thể gây chi phí/lỗi nào?
10. **Lớp runtime có buffering hoặc GC không?** Một lời gọi API có tương ứng nhiều/không có syscall không?
11. **I/O có thể được đáp ứng từ cache không?** Có phân biệt cache CPU, page cache, buffer runtime và cache database không?
12. **Thiết bị và driver tham gia thế nào?** Interrupt, DMA, I/O queue, filesystem và quyền thiết bị có thể ảnh hưởng gì?
13. **Giao thức mạng có bảo đảm điều gì?** Gửi bytes thành công có đủ để kết luận đối tác đã xử lý nghiệp vụ không?
14. **Độ bền dữ liệu được định nghĩa rõ chưa?** Write, flush, fsync, database commit và backup có ý nghĩa khác nhau như thế nào?
15. **Có trạng thái mutable dùng chung không?** Check–then–act, lost update, race và data race cần cơ chế gì?
16. **Thread, process hay async có phù hợp workload không?** Có cần CPU parallelism hay chỉ cần chồng lấp thời gian chờ?
17. **Có giới hạn quyền và tài nguyên không?** File permissions, sandbox, cgroup, container, VM và user identity có tác động gì?
18. **Bottleneck hiện tại là gì?** CPU, cache/RAM, allocation/GC, I/O, lock, queue hay database?
19. **Đã đo đúng đại lượng chưa?** Wall-clock, CPU time, throughput, p95/p99, RSS, bytes và tracing có sẵn không?
20. **Tối ưu có giữ hợp đồng nghiệp vụ không?** Kết quả, thứ tự, tính nhất quán, timeout, idempotency và transaction có thay đổi không?
21. **Thử nghiệm đã đúng môi trường chưa?** ISA, OS, runtime version, dữ liệu, tải nền và trạng thái cache có giống triển khai thực không?
22. **Kế hoạch xử lý lỗi đã rõ chưa?** Có retry có giới hạn, backpressure, logging thích hợp và đường phục hồi khi lỗi từng phần không?
23. **Có phụ thuộc nào ngoài process không?** DNS, proxy, filesystem, container runtime, database, cloud storage, identity provider?
24. **Khi process chết giữa chừng, điều gì còn tồn tại?** Dữ liệu bền, connection, lock, cache, transaction và trạng thái request được xử lý theo quy tắc nào?

### Bảng kiểm tra nhanh: thành phần và câu hỏi thường gặp

| Thành phần | Câu hỏi cần biết | Không nên mặc định |
| --- | --- | --- |
| CPU | ISA, số core, các thao tác đang thực hiện | CPU hiểu ngôn ngữ nguồn |
| Cache/RAM/MMU | Locality, address translation, protection | Tất cả địa chỉ ảo đều đã nằm trong RAM |
| Kernel | Syscall, scheduling, resource permission | Mọi phép cộng đều gọi kernel |
| Loader/ABI | Binary format, linking, calling convention | Cùng ISA thì binary chắc chắn tương thích |
| Runtime | Object, GC, VM/JIT, buffer, event loop | Runtime luôn có GC hoặc interpreter |
| Process/thread | Isolation, shared state, lifecycle | Thread và process như nhau |
| File I/O | Buffer, encoding, page cache, durability | `write` trả về là dữ liệu bền sau mất điện |
| Network | Socket, timeout, protocol, peer acknowledgment | `send` thành công nghĩa là DB đã commit |
| Database | Transaction, consistency, indexing, disk I/O | SQL đã gửi nghĩa là đã lưu |
| Công cụ đo | Wall/CPU, heap, tracing, queue và counters | Một chỉ số là đủ để biết root cause |

## 28. Tổng hợp: ghép các tầng thành một mô hình đúng

Hãy quay lại câu hỏi mở đầu: **Điều gì xảy ra khi một chương trình Python xử lý yêu cầu rồi trả kết quả?**

1. **Người lập trình** diễn đạt thuật toán bằng cú pháp và kiểu dữ liệu của ngôn ngữ.
2. **Compiler/interpreter/runtime** chuyển diễn đạt ấy thành những thao tác có thể được CPU thực thi, quản lý object và ngoại lệ theo ngữ nghĩa ngôn ngữ.
3. **OS loader** cùng runtime thiết lập process và không gian thực thi; **scheduler** cấp CPU cho những thread/tác vụ có thể chạy.
4. **CPU** thực hiện chỉ thị, dùng thanh ghi/cache và truy cập bộ nhớ ảo qua **MMU/TLB**.
5. **Kernel** cung cấp những dịch vụ như file, socket, page mapping, I/O và bảo vệ quyền, phối hợp với driver/thiết bị.
6. **Thư viện ứng dụng** chuyển các dịch vụ đó thành giao diện quen thuộc như `open`, HTTP client hoặc database driver.
7. **Ứng dụng** xác thực dữ liệu, giữ bất biến, thực hiện thuật toán và xử lý lỗi theo hợp đồng nghiệp vụ.
8. **Hệ thống vận hành** cần kiểm soát độ trễ, thông lượng, tính đồng thời, độ bền và các lỗi một phần trong suốt vòng đời.

### Sơ đồ nhớ nhanh

```text
Người dùng / sự kiện / dữ liệu
             |
             v
Ứng dụng (thuật toán, cấu trúc dữ liệu, hợp đồng)
             |
             v
Runtime + thư viện (VM/JIT, object, GC, I/O API)
             |
       +-----+----------------------------------+
       |                                        |
       v                                        v
CPU thực thi mã máy                  System call / dịch vụ OS
       |                                        |
       v                                        v
Thanh ghi / cache / MMU             Kernel + scheduler + memory
       |                                        |
       +----------------+-----------------------+
                        |
                        v
              RAM / driver / SSD / NIC
                        |
                        v
          Tệp, mạng, database, người dùng
```

Đây không phải thứ tự vật lý cứng. CPU thực thi cả mã runtime lẫn mã kernel; memory subsystem hoạt động xuyên suốt các bước; nhiều công việc I/O và tính toán có thể chồng lấp.

### Từ vựng then chốt

| Thuật ngữ | Nghĩa ngắn |
| --- | --- |
| **ISA** | Tập chỉ thị và ngữ nghĩa kiến trúc cho mã máy |
| **ABI** | Quy ước tương tác nhị phân giữa mã máy/thư viện/hệ thống |
| **Runtime** | Môi trường hiện thực ngữ nghĩa ngôn ngữ và dịch vụ thực thi |
| **Kernel** | Thành phần lõi OS quản lý tài nguyên và bảo vệ |
| **System call** | Cơ chế ứng dụng yêu cầu dịch vụ từ kernel |
| **Process** | Đơn vị tài nguyên thực thi, thường có address space riêng |
| **Thread** | Luồng điều khiển có trạng thái CPU/stack và có thể chia sẻ process resources |
| **Context switch** | Chuyển ngữ cảnh thực thi giữa các thread/process theo scheduler |
| **Virtual memory** | Cơ chế trừu tượng và bảo vệ không gian địa chỉ |
| **MMU/TLB** | Cơ chế dịch địa chỉ và cache kết quả dịch |
| **Page fault** | Sự kiện truy cập trang cần xử lý theo cơ chế memory management |
| **Cache locality** | Khả năng tái sử dụng dữ liệu/địa chỉ gần nhau ở tầng bộ nhớ nhanh |
| **DMA** | Thiết bị chuyển dữ liệu trực tiếp với vùng nhớ được chuẩn bị theo quyền |
| **Blocking/async** | Các cách tổ chức chờ và hoàn tất công việc |
| **Data race** | Truy cập xung đột thiếu đồng bộ theo memory model của ngôn ngữ |
| **Transaction** | Nhóm thao tác có bảo đảm về nguyên tử/nhất quán theo hệ thống dữ liệu |
| **Idempotency** | Khả năng lặp yêu cầu mà không lặp hiệu ứng nghiệp vụ không mong muốn |
| **Throughput/latency** | Tốc độ hoàn tất công việc và thời gian phản hồi |

### Kết luận

**Phần cứng** cung cấp khả năng tính toán, lưu trữ, truyền dữ liệu và bảo vệ ở mức máy. **Hệ điều hành** phân phối những khả năng ấy thành các trừu tượng hóa an toàn hơn như process, thread, virtual memory, file và socket. **Runtime** hiện thực các quy tắc của ngôn ngữ trên nền mã máy và dịch vụ OS, để **ứng dụng** có thể tập trung vào thuật toán và nghiệp vụ.

Khi những tầng này phối hợp đúng, một vài dòng mã nguồn có thể phục vụ hàng nghìn yêu cầu, lưu dữ liệu và trao đổi thông tin qua mạng. Khi gặp lỗi hoặc chậm, cần xác định **tầng nào giữ dữ liệu, tầng nào thực thi, tầng nào đang chờ và hợp đồng nào chưa được đáp ứng**. Cách nhìn đó kết nối khoa học máy tính cơ bản với việc thiết kế, kiểm thử và vận hành phần mềm đáng tin cậy trong thực tế.

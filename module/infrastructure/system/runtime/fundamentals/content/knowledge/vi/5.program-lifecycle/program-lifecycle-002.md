# Từ yêu cầu chạy chương trình đến việc tạo đơn vị thực thi

## 1. Một yêu cầu “chạy chương trình” thực sự có nghĩa gì?

Khi người dùng nhấp vào biểu tượng ứng dụng, gõ lệnh trong terminal, khởi động một dịch vụ hoặc khi bộ lập lịch gọi tác vụ định kỳ, hệ thống nhận được **yêu cầu làm cho phần mềm bắt đầu thực hiện một công việc**. Từ yêu cầu này đến lúc CPU thực hiện lệnh máy có một chuỗi phối hợp giữa bên yêu cầu, bộ khởi chạy, hệ điều hành, bộ nạp chương trình, cơ chế cấp phát tài nguyên và bộ lập lịch.

Bài học thuộc chương **Vòng đời chương trình** của mô-đun **RUNTIME_FUNDAMENTALS**, nhằm tìm hiểu **runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình**. Chúng ta quan tâm cơ chế tạo thực thể có thể thực thi, chứ không phụ thuộc cú pháp lệnh chạy của một ngôn ngữ hoặc framework cụ thể.

Ở hệ điều hành đa nhiệm phổ biến, yêu cầu khởi chạy ứng dụng độc lập thường dẫn tới **tiến trình (process)** mới và ít nhất một **luồng (thread)**. Tuy nhiên, không phải mọi yêu cầu thực hiện mã đều sinh tiến trình: một tiến trình đang chạy có thể nhận thêm request, tạo task hoặc thực thi thêm một hàm. Đó là lý do cần xác định chính xác **đơn vị thực thi** trong từng mô hình.

| Khái niệm | Vai trò | Điều dễ nhầm |
|---|---|---|
| **Chương trình (program)** | Mô tả hành vi, lệnh và dữ liệu; có thể tồn tại như một hoặc nhiều tạo tác | Chương trình trên ổ đĩa chưa phải một tiến trình |
| **Executable/image** | Tạo tác được chuẩn bị để hệ thống hỗ trợ có thể nạp và bắt đầu chạy | Có byte lệnh máy chưa chắc đã là executable hoàn chỉnh |
| **Tiến trình (process)** | Thực thể do OS quản lý, gắn với không gian địa chỉ, tài nguyên, bảo vệ và trạng thái | Không đồng nghĩa một nhân CPU hay một luồng đơn nhất |
| **Luồng (thread)** | Luồng điều khiển có thanh ghi và ngăn xếp riêng; thường là đơn vị OS lập lịch | Có luồng chưa bảo đảm đang được CPU chạy |
| **Tác vụ (task)** | Thuật ngữ phụ thuộc hệ thống; có thể là OS task, async task hoặc phần việc trong runtime | Không phải task nào cũng là process hay OS thread |
| **Bộ lập lịch (scheduler)** | Chọn đơn vị nào được cấp CPU hoặc tài nguyên thực hiện | Tạo xong không có nghĩa được chạy ngay |

**Một chương trình có thể được chạy nhiều lần và tạo ra nhiều tiến trình**. Ngược lại, một tiến trình có thể nạp nhiều thư viện, chạy nhiều luồng và phục vụ nhiều công việc.

## 2. Yêu cầu khởi chạy bắt đầu từ đâu?

| Nguồn phát sinh | Ví dụ | Thành phần nhận hoặc chuyển tiếp |
|---|---|---|
| **CLI** | Người dùng gõ lệnh cùng tham số | Shell, terminal, bộ phân giải đường dẫn |
| **GUI** | Nhấp biểu tượng ứng dụng hoặc chọn “Open with” | Desktop launcher, bộ quản lý liên kết tệp |
| **Dịch vụ nền** | Khởi chạy ứng dụng khi hệ thống bật | Service manager hoặc supervisor |
| **Bộ lập lịch** | Chạy công việc theo giờ hoặc khi có sự kiện | Scheduler cấp OS hoặc ứng dụng |
| **Phần mềm khác** | Ứng dụng gọi công cụ xử lý dữ liệu riêng | API tạo process, quản lý input/output |
| **Container/orchestrator** | Khởi chạy một workload đã cấu hình | Container runtime, service manager, OS host |

Trong nhiều trường hợp, yêu cầu bao gồm **chương trình đích**, **đối số**, **thư mục làm việc**, **biến môi trường**, **quyền**, **giới hạn tài nguyên** và cách nối **standard input/output/error**. Những giá trị đó là một phần của **ngữ cảnh khởi chạy**, giúp chương trình biết phải làm việc với dữ liệu và dịch vụ nào.

### 2.1. Shell và terminal không giống nhau

**Terminal** thường là giao diện nhận/hiển thị ký tự, còn **shell** diễn giải chuỗi lệnh, tìm executable, xử lý chuyển hướng và yêu cầu OS chạy chương trình. Một lệnh có thể là **shell builtin** được xử lý ngay trong tiến trình shell, không tạo tiến trình con. Tương tự, nhấp biểu tượng ứng dụng có thể chỉ gửi thông điệp cho một instance đang chạy.

Vì thế, mô hình tiếp theo mô tả trường hợp **yêu cầu chạy một chương trình độc lập**. Nếu yêu cầu chỉ kích hoạt công việc trong một tiến trình đã có, một số bước tạo process sẽ không xuất hiện.

## 3. Bức tranh từ lời yêu cầu đến những lệnh máy đầu tiên

~~~mermaid
flowchart TD
    A["Người dùng / service manager / ứng dụng khác"] --> B["Shell, launcher hoặc runtime"]
    B --> C["Xác định tệp đích, đối số và môi trường"]
    C --> D["Gọi API/cơ chế hệ điều hành"]
    D --> E{"Kiểm tra yêu cầu và khả năng cấp tài nguyên"}
    E -->|"Không hợp lệ"| X["Báo lỗi cho bên gọi"]
    E -->|"Có thể tiếp tục"| F["Thiết lập tiến trình, bộ nhớ và tài nguyên"]
    F --> G["Nạp image, thư viện, dữ liệu khởi động"]
    G --> H["Chuẩn bị luồng và ngữ cảnh CPU ban đầu"]
    H --> I["Luồng sẵn sàng để lập lịch"]
    I --> J["Được cấp CPU để chạy"]
    J --> K["Mã khởi động → mã ứng dụng"]
~~~

Đây là **trật tự phụ thuộc khái niệm**, không phải một thứ tự API cố định. OS có thể tạo đối tượng tiến trình và luồng trước một số việc của loader, hoặc để dynamic linker thực hiện công việc sau khi luồng bắt đầu chạy. Lỗi có thể xuất hiện **trước khi có tiến trình**, **trong giai đoạn nạp** hoặc **sau khi mã ứng dụng bắt đầu chạy**.

Có thể tách bốn trách nhiệm:

1. **Bên yêu cầu/launcher** quyết định chạy chương trình gì, với điều kiện gì.
2. **Kernel** tạo hoặc biến đổi ngữ cảnh thực thi và quản lý quyền/tài nguyên.
3. **Loader và runtime khởi động** chuẩn bị image, phụ thuộc, trạng thái ban đầu và điểm vào.
4. **Scheduler và CPU** quyết định khi nào một luồng thực sự được thực thi.

## 4. Từ tên chương trình đến một tạo tác có thể nạp

### 4.1. Xác định đúng đích chạy

Yêu cầu có thể chỉ tới đường dẫn tuyệt đối, tương đối, tên lệnh cần tìm trong môi trường, hoặc định danh ứng dụng. Bộ khởi chạy có thể phải:

- Xác định đường dẫn thực tế dựa trên **working directory** hoặc cấu hình tìm kiếm.
- Tách **tên chương trình, đối số, cú pháp đặc biệt** theo quy tắc shell/launcher.
- Xác định tạo tác là **native executable**, script, bytecode, hay tệp cần mở bằng một ứng dụng.
- Áp dụng chính sách chọn phiên bản, quyền thực thi, xác thực hoặc hạn chế của môi trường.

Không có một quy tắc tìm kiếm chung trên mọi OS. Chẳng hạn, cấu hình `PATH` được nhiều shell dùng để tìm executable, nhưng quy tắc ưu tiên tên lệnh, phần mở rộng và liên kết tệp khác nhau giữa các môi trường.

### 4.2. Những thông tin đi kèm lệnh chạy

| Thành phần | Vai trò lúc khởi chạy | Lưu ý |
|---|---|---|
| **Arguments** | Truyền giá trị đầu vào như tên tệp, chế độ chạy | Cách từ một chuỗi lệnh thành danh sách đối số phụ thuộc nền tảng |
| **Environment** | Cung cấp các cặp tên–giá trị cấu hình | Có thể được kế thừa hoặc chỉ định riêng; không tự đồng bộ ngược với process cha |
| **Working directory** | Làm gốc cho đường dẫn tương đối | Không nhất thiết là thư mục chứa executable |
| **Standard I/O** | Kết nối đầu vào/ra/lỗi đến terminal, file, pipe... | Không phải chương trình nào cũng có cửa sổ terminal |
| **Security context** | Quyền, danh tính, sandbox, giới hạn | Do OS, launcher và chính sách xác định |
| **Handles/descriptors** | Truyền quyền truy cập một số tài nguyên đã mở | Có điều kiện kế thừa; không tự động sao chép mọi tài nguyên |

Đối số và environment là **dữ liệu** cho chương trình; chúng không phải những lệnh CPU tự thực thi. Chương trình có thể đọc chúng sau khi bước khởi động đến mã ứng dụng.

## 5. Từ launcher đến hệ điều hành: kiểm tra và cấp quyền

Ở OS có bảo vệ tiến trình, ứng dụng người dùng không thể tự tạo một không gian địa chỉ được kernel quản lý chỉ bằng cách ghi các byte vào RAM. Nó phải sử dụng **API khởi tạo tiến trình hoặc cơ chế hệ thống tương đương**.

Các điều kiện có thể được kiểm tra ở nhiều mốc:

1. **Tạo tác có tồn tại và truy cập được không?** Đường dẫn, loại tệp, quyền và chính sách.
2. **Định dạng có phù hợp không?** OS loader hỗ trợ image này, CPU hỗ trợ ISA và các tính năng yêu cầu.
3. **Phụ thuộc có đáp ứng không?** Runtime, dynamic libraries, API và phiên bản OS cần thiết.
4. **Chính sách bảo mật có cho phép không?** Quyền tài khoản, sandbox, cơ chế hạn chế thực thi.
5. **Tài nguyên có đủ không?** Bộ nhớ, thông tin quản lý, quota tiến trình/luồng và handles.

| Khía cạnh tương thích | Câu hỏi chính |
|---|---|
| **ISA** | CPU có hiểu những lệnh máy mà binary dùng không? |
| **Executable format** | Loader có đọc được cấu trúc tệp và xác định điểm vào không? |
| **ABI** | Quy ước nhị phân, gọi hàm và giao tiếp thư viện có khớp không? |
| **OS và thư viện** | Dịch vụ, APIs, loader và phụ thuộc có phù hợp không? |
| **Quyền và cấu hình** | Có được phép thực thi, cấp phát và truy cập tài nguyên không? |

**Tệp chứa mã máy hợp lệ chưa chắc là executable được hệ điều hành đích chấp nhận.** Ví dụ, hai binary cùng dùng x86-64 nhưng dành cho những OS khác nhau có thể khác định dạng executable, ABI và cách gọi dịch vụ hệ thống.

Một API tạo process **có thể trả về thành công rồi ứng dụng vẫn thất bại** khi khởi tạo hoặc nạp phụ thuộc sau đó. Vì vậy không thể dùng riêng kết quả lời gọi khởi chạy để kết luận chương trình đã chạy đúng.

## 6. Tạo tiến trình: thiết lập một phạm vi tài nguyên

Trên OS đa nhiệm thông dụng, **process** là thực thể quản lý tài nguyên, không gian địa chỉ và bảo vệ. Kernel có thể thiết lập những thông tin sau:

- **Process ID (PID)** và các đối tượng quản lý liên quan; PID là định danh trong một phạm vi và thời điểm, có thể được tái sử dụng.
- **Quan hệ với bên gọi hoặc supervisor**, nếu hệ thống theo dõi quan hệ đó.
- **Không gian địa chỉ ảo** dành cho mã, dữ liệu, stack, heap và vùng ánh xạ.
- **Tài nguyên hệ thống** như file descriptors, handles và các đối tượng I/O được phép sử dụng.
- **Ngữ cảnh bảo mật**, danh tính, hạn mức, chính sách cô lập.
- **Trạng thái để quản lý và theo dõi**: tra cứu, chờ, báo hiệu, kết thúc và thu hồi tài nguyên.

Process là **thực thể có vòng đời**, còn executable là **tạo tác**. Hai lần chạy cùng một executable có thể tạo ra hai tiến trình, với trạng thái và bộ nhớ logic khác nhau. Mã chương trình đọc-only của chúng vẫn có thể được OS ánh xạ vào cùng các trang vật lý để giảm chi phí bộ nhớ.

### 6.1. Không gian địa chỉ ảo

Một image ứng dụng bản địa có thể sử dụng các vùng logic:

| Vùng | Nội dung/vai trò thường gặp |
|---|---|
| **Text/code** | Lệnh máy; thường được đặt quyền đọc/thực thi |
| **Read-only data** | Hằng số và dữ liệu không cho sửa theo chính sách của chương trình |
| **Data/BSS** | Dữ liệu tĩnh được khởi tạo và chưa khởi tạo |
| **Heap và mapped allocations** | Dữ liệu cấp phát khi chương trình chạy |
| **Stack của luồng** | Ngăn xếp lời gọi và dữ liệu luồng |
| **Shared libraries và vùng khác** | Thư viện, ánh xạ file, vùng đặc thù của OS |

Đây là sơ đồ **logic**, không phải bố cục địa chỉ giống nhau ở mọi máy. Hệ điều hành thường hỗ trợ **bộ nhớ ảo**, ánh xạ trang theo nhu cầu và các biện pháp như **ASLR**. Không phải toàn bộ executable được sao chép vào RAM trước khi bắt đầu; một số trang có thể được đưa vào RAM khi thực sự được truy cập.

### 6.2. Kế thừa và chia sẻ tài nguyên

Process mới có thể nhận working directory, environment, một số handles/descriptors hoặc trạng thái khác từ bên gọi, tùy API và tùy chọn. Quy tắc **kế thừa** không giống nhau trên các OS. Trên POSIX, một file descriptor đánh dấu đóng khi `exec` sẽ không tồn tại trong image sau khi `exec` thành công; trên Windows, các cơ chế quản lý handle có quy tắc chọn kế thừa riêng.

Hai tiến trình không mặc nhiên có quyền ghi vào bộ nhớ của nhau. Một số cơ chế như **copy-on-write** giúp tối ưu việc tạo process; **shared memory** cung cấp vùng dùng chung có kiểm soát. Điều đó khác với việc hai luồng cùng process thường chia sẻ không gian địa chỉ.

## 7. Loader: chuẩn bị image cho việc thực thi

**Loader** phối hợp chuyển một executable lưu trên thiết bị thành trạng thái có thể bắt đầu chạy. Những công việc có thể gồm:

1. Đọc **header** và metadata để xác định ISA, vùng mã/dữ liệu, cách ánh xạ và entry point.
2. Ánh xạ những vùng cần thiết với quyền bộ nhớ phù hợp.
3. Chuẩn bị dữ liệu khởi động, stack, đối số và environment theo ABI của môi trường.
4. Nạp **shared libraries**, xử lý tham chiếu và relocation qua dynamic linker nếu cần.
5. Thiết lập thông tin để luồng đầu tiên bắt đầu ở điểm vào thích hợp.

~~~mermaid
flowchart LR
    F["Executable và metadata"] --> L["OS loader"]
    L --> M["Các vùng địa chỉ ảo"]
    M --> D{"Có phụ thuộc động?"}
    D -->|"Có"| DL["Dynamic linker / shared libraries"]
    D -->|"Không"| EP["Entry point"]
    DL --> EP
    EP --> RT["Mã khởi động runtime và ứng dụng"]
~~~

Đường đi thực tế có thể phân chia công việc giữa **kernel** và **bộ nạp động ở user space**. Mã máy của các thư viện động có thể chỉ được nạp hoặc giải quyết một phần khi thật sự cần. Tất cả tùy kiến trúc OS, executable format và phương thức liên kết.

### 7.1. Entry point có nhất thiết là hàm `main`?

**Không.** Entry point có thể dẫn vào **startup code**: thiết lập trạng thái runtime, khởi tạo dữ liệu tĩnh, gọi các hàm khởi tạo thư viện và cuối cùng chuyển tới hàm xử lý chính hoặc callback của ứng dụng. Không phải chương trình nào cũng có một hàm mang tên `main`.

Do đó cần phân biệt:

1. **Process đã được tạo**: kernel quản lý một thực thể tiến trình.
2. **Mã máy đã bắt đầu chạy**: luồng đã được lập lịch và CPU thực hiện chỉ thị.
3. **Ứng dụng đã sẵn sàng**: khởi tạo xong các thành phần cần thiết và có thể nhận công việc.

Một dịch vụ có thể có PID nhưng chưa mở cổng mạng hoặc chưa tải dữ liệu; **process tồn tại không đồng nghĩa service ready**.

## 8. Từ process đến thread, scheduler và CPU

Trong nhiều OS, **thread** là đơn vị được bộ lập lịch gán CPU. Khi tạo luồng ban đầu, hệ thống cần chuẩn bị:

- **Trạng thái thanh ghi**: instruction pointer/program counter, stack pointer và các thanh ghi cần thiết.
- **Stack riêng cho luồng**, vùng lưu trạng thái theo kiến trúc.
- **Thông tin lập lịch**: ưu tiên, chính sách, affinity và trạng thái sẵn sàng/chờ.
- **Quan hệ với process** để sử dụng không gian địa chỉ và những tài nguyên được chia sẻ.

~~~mermaid
stateDiagram-v2
    [*] --> Created: Được tạo
    Created --> Ready: Có thể lập lịch
    Ready --> Running: Được cấp CPU
    Running --> Ready: Bị thu hồi CPU / nhường CPU
    Running --> Waiting: Đợi I/O, khóa hoặc sự kiện
    Waiting --> Ready: Điều kiện chờ hoàn tất
    Running --> Finished: Kết thúc
    Finished --> [*]
~~~

Sơ đồ là **mô hình trạng thái khái niệm**, không phải các tên trạng thái chuẩn cho mọi OS. Một thread có thể được tạo ở trạng thái **suspended** và chưa được đưa vào lịch chạy. Scheduler lựa chọn thread khi CPU sẵn sàng theo chính sách; sau đó bộ xử lý bắt đầu/tiếp tục thực thi tại địa chỉ lệnh của luồng.

### 8.1. Context switch và nhiều nhân CPU

Khi OS chuyển từ thread này sang thread khác, nó lưu và khôi phục phần trạng thái cần thiết của các luồng (**context switch**). Một thread có thể chạy trên các core khác nhau nếu cấu hình affinity và lịch chạy cho phép. Nhiều thread trong cùng process có thể thực hiện công việc đồng thời trên nhiều core, nhưng không bảo đảm chúng **luôn chạy song song**: còn phụ thuộc số nhân khả dụng, chính sách lập lịch và việc chờ tài nguyên.

**Chương trình có nhiều luồng** không đồng nghĩa **mỗi luồng là một process**. Những luồng trong cùng process thường chia sẻ không gian địa chỉ, nhưng có stack và tiến độ thực hiện riêng.

## 9. Hai ví dụ về API khởi chạy trên các hệ điều hành

### 9.1. POSIX/Unix: `fork`, `execve` và `posix_spawn`

Một quy trình phổ biến là **tạo tiến trình con**, rồi **thay image của tiến trình con**:

~~~text
Tiến trình đang chạy
        |
        | fork()
        v
Tiến trình con mới (PID mới)
        |
        | execve(path, argv, envp)
        v
Vẫn tiến trình con đó, nhưng image được thay bằng chương trình mới
        |
        v
Loader / runtime startup / mã ứng dụng
~~~

- **`fork()`** tạo tiến trình con, với những thuộc tính được kế thừa theo quy tắc POSIX. Hệ thống có thể dùng **copy-on-write** để giảm chi phí sao chép bộ nhớ vật lý.
- **`execve()`** khi thành công **thay image chương trình trong tiến trình hiện có**; nó **không tạo một PID mới**. Nếu không thành công, lời gọi báo lỗi theo quy ước API.
- **`posix_spawn()`** cung cấp một giao diện khởi chạy chương trình mới ở cấp API; chi tiết hiện thực không nhất thiết là hai lời gọi `fork` và `execve` đúng như mô hình minh họa.

Không nên khẳng định **mọi** chương trình Unix khởi chạy bằng đúng chuỗi `fork` rồi `exec`. Shell và thư viện hệ thống có nhiều cách tổ chức khác nhau; một số trường hợp dùng `exec` ngay trong tiến trình hiện tại.

### 9.2. Windows: `CreateProcess`

Trên Windows, API **`CreateProcess`** có thể yêu cầu tạo **process và thread khởi đầu** cùng những thông tin khởi chạy đi kèm. Bên gọi có thể nhận **handle và định danh**, dùng để theo dõi, chờ và quản lý vòng đời theo quyền hạn được cấp.

Windows không bắt buộc áp dụng cặp API `fork`/`execve` của POSIX. Một số lựa chọn riêng như tạo thread khởi đầu **ở trạng thái suspended**, chọn environment hoặc chỉ định handles được kế thừa có thể thay đổi cách ứng dụng khởi chạy.

| Khía cạnh | POSIX/Unix điển hình | Windows điển hình |
|---|---|---|
| Cơ chế khởi chạy thường gặp | `fork` + `execve` hoặc `posix_spawn` | `CreateProcess` |
| Tiến trình mới | `fork`/`posix_spawn` tạo tiến trình | API tạo process mới |
| `exec` có tạo PID? | **Không**, chỉ thay image khi thành công | Không có yêu cầu API phải tương đương mô hình POSIX |
| Đầu vào/kế thừa | `argv`, environment, file descriptors, cwd... | Command line, environment, handles, cwd... |
| Theo dõi | PID, `wait`, signals hoặc cơ chế liên quan | Handles, PID, đối tượng chờ và exit code |

Đây là so sánh **ở mức nguyên lý**, không thay thế tài liệu tham chiếu chi tiết về API và từng phiên bản OS.

## 10. Khi chương trình cần interpreter, VM hoặc runtime chuyên biệt

Không phải mọi yêu cầu chạy đều trỏ tới **executable bản địa của chính ứng dụng**.

### 10.1. Script thông qua interpreter

Một launcher có thể chọn interpreter và truyền **script** làm đầu vào. Trên một số hệ Unix, một script có **shebang** hợp lệ có thể được cơ chế xử lý executable của kernel chuyển tới interpreter được chỉ định. **CPU chạy mã máy của interpreter**, và interpreter xử lý nội dung script theo ngữ nghĩa của nó.

Quy tắc shebang và việc nạp script **không giống nhau trên mọi OS**. Một số môi trường đòi hỏi chỉ rõ interpreter khi gọi chương trình.

### 10.2. Bytecode chạy trong máy ảo

Một tạo tác bytecode có thể được chuyển cho **VM** để thông dịch, JIT biên dịch hoặc dùng mã đã được AOT compile. Process được OS nhìn thấy có thể là **process của VM**, còn ứng dụng bên trong là một **instance hoặc task cấp runtime**.

~~~mermaid
flowchart LR
    A["Yêu cầu chạy bytecode"] --> B["Chọn VM / runtime"]
    B --> C["OS tạo process VM hoặc dùng process đã có"]
    C --> D["VM nạp mã và dữ liệu"]
    D --> E["Thông dịch / JIT / AOT"]
    E --> F["CPU thực thi mã máy"]
~~~

Điều này cho thấy **“chạy bytecode” không có nghĩa CPU nhận bytecode như tập lệnh vật lý của nó**. CPU chạy mã máy của runtime, hoặc mã máy mà runtime/compiler đã sinh.

### 10.3. Không phải lúc nào cũng có process mới

Một web server có thể xử lý request bằng **task hoặc coroutine** trong process đã chạy; một ứng dụng có thể nạp **plugin** và gọi mã ngay trong cùng không gian địa chỉ. Có trường hợp runtime quản lý nhiều luồng hoặc instance mà OS không xem như nhiều process ứng dụng độc lập.

Trên hệ thống **nhúng/RTOS**, chương trình có thể nằm trong firmware và quá trình khởi động đi từ reset, mã khởi tạo phần cứng đến scheduler của RTOS. Một RTOS có thể tạo task với stack riêng mà không tạo không gian địa chỉ riêng như process desktop.

Vì vậy, **đơn vị thực thi** có thể là process, thread, VM instance hoặc task, tùy **bên quản lý, cách lập lịch và phạm vi tài nguyên**.

## 11. Ví dụ xuyên suốt: khởi chạy công cụ xử lý dữ liệu

Giả sử người dùng yêu cầu chạy công cụ bản địa để đọc dữ liệu và xuất báo cáo. Lệnh sau chỉ là **cú pháp minh họa**:

~~~text
run-report --input records.dat --output summary.dat
~~~

| Bước | Điều xảy ra | Ai đảm nhận chính? |
|---|---|---|
| **1. Tiếp nhận** | Nhận tên công cụ, hai tham số và lựa chọn I/O | Shell/launcher |
| **2. Xác định đích** | Tìm đúng executable, xác định working directory, environment | Shell/launcher |
| **3. Yêu cầu OS** | Gọi API tạo/khởi chạy chương trình với ngữ cảnh đã chuẩn bị | Launcher và OS API |
| **4. Tạo ngữ cảnh** | Tạo process/luồng, đặt quyền và trạng thái tài nguyên cần thiết | Kernel |
| **5. Nạp image** | Ánh xạ executable, xử lý thư viện phụ thuộc và điểm vào | Loader, runtime startup |
| **6. Lập lịch** | Luồng khởi đầu sẵn sàng; được chọn để chạy trên CPU | Scheduler, CPU |
| **7. Thực hiện logic** | Đọc đối số, mở `records.dat`, xử lý và ghi `summary.dat` | Mã ứng dụng và dịch vụ OS |
| **8. Theo dõi** | Bên gọi có thể chờ chương trình kết thúc hoặc tiếp tục việc khác | Launcher/supervisor |

Mốc **có process** xảy ra trước khi kết luận mã ứng dụng **hoạt động thành công**. Nếu tệp đầu vào bị thiếu, chương trình vẫn có thể được tạo và bắt đầu chạy bình thường, rồi chỉ **thất bại tại bước xử lý I/O**.

### Cùng yêu cầu nhưng có nhiều kết quả

- **Không tìm thấy executable:** lỗi có thể xuất hiện trước khi process ứng dụng được tạo.
- **Thiếu thư viện động:** process có thể được tạo nhưng thoát rất sớm trong giai đoạn loader.
- **Process đã khởi chạy nhưng chưa có CPU:** thread có thể còn chờ lịch chạy hoặc đang bị suspended.
- **Ứng dụng đã chạy nhưng đang chờ đĩa:** thread có thể bị chặn do I/O trong khi process vẫn tồn tại.
- **Ứng dụng desktop có cơ chế single-instance:** lần kích hoạt thứ hai có thể gửi một thông điệp tới process sẵn có.

## 12. Quan sát để biết chương trình dừng ở đâu

| Mốc | Dấu hiệu thường thấy | Cần kiểm tra |
|---|---|---|
| **Trước khi yêu cầu tới OS** | Không nhận dạng tên lệnh, sai cú pháp | Đường dẫn, tên công cụ, quy tắc tìm kiếm của launcher |
| **OS kiểm tra** | Permission denied, sai định dạng | Quyền, bảo mật, ISA, OS/ABI, dạng executable |
| **Cấp phát tiến trình/luồng** | Vượt quota hoặc không đủ tài nguyên | Process/thread limit, bộ nhớ, handles, sandbox |
| **Nạp image/thư viện** | Thiếu shared library, lỗi symbol | Kiến trúc, phiên bản thư viện, dynamic linker, đường dẫn nạp |
| **Khởi tạo runtime** | Có PID rồi thoát ngay | Entry point, mã startup, cấu hình và lỗi khởi tạo |
| **Đợi CPU/chờ tài nguyên** | Thread ready, waiting hoặc suspended | Scheduler, I/O, khóa đồng bộ, affinity |
| **Ứng dụng xử lý** | File lỗi, network lỗi, crash sau startup | Đối số, working directory, environment, logic ứng dụng |
| **Ứng dụng chưa sẵn sàng** | Process tồn tại nhưng dịch vụ chưa nhận kết nối | Quá trình khởi tạo, trạng thái readiness/health |

Tùy OS, công cụ quan sát có thể cho biết PID, cây tiến trình, command line, memory mappings, handles, thư viện đã nạp, thread states và exit code. Điều quan trọng là **đối chiếu triệu chứng với từng mốc**, bởi vì thông báo “không chạy được” có thể chỉ nhiều nguyên nhân khác nhau.

### Ba câu hỏi chẩn đoán có ích

1. **Có yêu cầu process mới thật không?** Hay công việc được xử lý trong shell, service hoặc VM đang tồn tại?
2. **Kernel/loader đã hoàn tất đến đâu?** Có process, thread và image hợp lệ chưa?
3. **Mã ứng dụng đã bắt đầu và sẵn sàng chưa?** Hay đang khởi tạo, chờ tài nguyên hoặc lỗi I/O?

## 13. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Bấm Run thì CPU lập tức chạy ứng dụng.” | Phải qua launcher, OS, loader, thread và scheduler; có thể thất bại hoặc phải chờ. |
| “Mỗi lần gọi hàm đều sinh process.” | Gọi hàm thường diễn ra trong luồng hiện tại; process mới chỉ được tạo theo cơ chế riêng. |
| “Một chương trình tương ứng đúng một process.” | Một executable có thể có nhiều process; một process cũng chạy mã của nhiều thư viện. |
| “CPU lập lịch process theo đúng nghĩa trên mọi OS.” | Trong nhiều OS hiện đại, **thread** là đơn vị lập lịch, còn process quản lý tài nguyên. |
| “Có PID nghĩa là ứng dụng chạy thành công.” | PID chỉ chứng minh một thực thể quản lý đã hình thành; ứng dụng có thể chưa chạy hoặc thoát sớm. |
| “OS luôn nạp toàn bộ executable vào RAM trước khi chạy.” | Có thể sử dụng ánh xạ file và **demand paging**. |
| “`exec` trên POSIX tạo PID mới.” | `exec` thay image trong process hiện tại khi thành công; `fork`/`posix_spawn` mới tạo process. |
| “Windows cũng phải dùng `fork` rồi `exec`.” | Windows có API và mô hình tạo process riêng. |
| “Script/bytecode là mã lệnh CPU chạy trực tiếp.” | Interpreter/VM/compiler xử lý chúng; CPU vẫn thực thi mã máy phù hợp ISA. |
| “Process đã tồn tại nghĩa là service đã ready.” | Phải tách mốc tạo process, bắt đầu chạy, hoàn tất khởi tạo và ready. |
| “Container tự chạy được mọi binary.” | Container thông dụng vẫn phụ thuộc kernel, ISA/ABI và các tài nguyên môi trường host. |
| “Mọi đơn vị thực thi đều là process OS.” | Runtime và hệ nhúng có thể tổ chức tasks, coroutines hoặc instances theo mô hình riêng. |

## 14. Sơ đồ ghi nhớ và kết luận

~~~text
        YÊU CẦU KHỞI CHẠY
     (người dùng / phần mềm)
                |
         Shell / launcher
                |
     Chọn image, args, env
                |
      API và chính sách OS
                |
  Ngữ cảnh process + tài nguyên
                |
   Loader / thư viện / startup
                |
     Thread + ngữ cảnh CPU
                |
          Scheduler
                |
     CPU thực thi mã máy
                |
       Ứng dụng khởi tạo
                |
       Ứng dụng sẵn sàng
~~~

Sơ đồ là **mô hình chung cho ứng dụng độc lập trên OS đa nhiệm**. Các bước có thể xen kẽ; một số bước không xuất hiện nếu công việc chạy trong process hiện có, VM hoặc firmware. Tuy vậy, nó cho thấy ba ranh giới cần phân biệt:

- **Chương trình/tạo tác** mô tả những gì có thể được chạy.
- **Process, thread hoặc task** là đơn vị mang tài nguyên, trạng thái và tiến độ thực thi, được OS hoặc runtime quản lý.
- **CPU** chỉ thực sự chạy lệnh máy khi scheduler/cơ chế điều phối đưa một luồng hoặc đơn vị thích hợp lên bộ xử lý.

Khi nghiên cứu runtime bất kỳ, hãy hỏi **ai nhận yêu cầu chạy, ai tạo/quản lý đơn vị thực thi và ai chuyển quyền điều khiển tới những lệnh máy đầu tiên**. Tách được những trách nhiệm đó sẽ giúp hiểu rõ điểm đầu của vòng đời chương trình, cách hệ điều hành làm việc với runtime và lý do một yêu cầu khởi chạy có thể thất bại ở nhiều giai đoạn khác nhau.

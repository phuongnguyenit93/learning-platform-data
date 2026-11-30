# Bộ điều khiển thiết bị, trình điều khiển và giao diện của nhân

Một chương trình có thể gọi `read()` để nhận dữ liệu từ ổ lưu trữ hoặc `send()` để truyền gói tin; người dùng cũng có thể nhấn một phím để thấy ký tự xuất hiện trên màn hình. Đằng sau các thao tác có vẻ đơn giản ấy là nhiều thành phần phối hợp: **bộ điều khiển thiết bị** ở phía phần cứng, **trình điều khiển** ở phía phần mềm và **các giao diện của nhân hệ điều hành** kết nối chúng với phần còn lại của hệ thống.

Bài học thuộc chương **Thiết bị và vào ra** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Kiến thức này nối các khái niệm CPU, bộ nhớ, biểu diễn dữ liệu, tiến trình, luồng và hệ điều hành với cơ chế lưu trữ, mạng, ảo hóa và hệ phân tán. Hiểu đường đi của một yêu cầu I/O giúp giải thích tại sao thiết bị có băng thông cao vẫn có thể phản hồi chậm, vì sao một driver lỗi có thể làm treo hệ thống và vì sao đồng bộ, cách ly bộ nhớ hay xử lý lỗi lại quan trọng.

Sau bài này, bạn có thể:

- Phân biệt **thiết bị**, **bộ điều khiển**, **firmware**, **trình điều khiển** và **nhân hệ điều hành**.
- Giải thích CPU giao tiếp với thiết bị qua thanh ghi, MMIO, hàng đợi, ngắt và DMA.
- Mô tả trách nhiệm của driver trong phát hiện thiết bị, nhận yêu cầu, xử lý hoàn tất và lỗi.
- Phân biệt **giao diện nhân dành cho driver** và **giao diện nhân cung cấp cho chương trình người dùng**.
- Lần theo yêu cầu đọc ổ đĩa hoặc nhận gói tin qua nhiều lớp và nhận diện nút thắt hiệu năng, các tình huống đồng bộ và rủi ro an toàn.

## 1. Bản đồ tổng thể: chương trình không điều khiển phần cứng theo cách tùy ý

Trong một hệ điều hành đa nhiệm, nhiều tiến trình cùng muốn dùng ổ đĩa, card mạng, bàn phím, GPU và các thiết bị khác. Nếu mỗi chương trình tự ý ghi thanh ghi phần cứng hoặc cấp quyền DMA, hệ thống khó kiểm soát xung đột, quyền truy cập và tính ổn định. Nhân hệ điều hành cung cấp các cơ chế chung, còn driver biết chi tiết của thiết bị cụ thể.

```text
Ứng dụng (user space)
      |
      | open/read/write, socket/send/recv, ioctl, mmap, ...
      v
Giao diện hệ thống của nhân (kernel interface)
      |
      | VFS, block layer, network stack, TTY, USB, ...
      v
Trình điều khiển thiết bị (device driver)
      |
      | thanh ghi, hàng đợi lệnh, DMA, ngắt
      v
Bộ điều khiển thiết bị (device controller)
      |
      v
Thiết bị / môi trường vật lý: SSD, cáp mạng, bàn phím, ...
```

Đây là sơ đồ logic. Đường đi thực tế có thể thêm nhiều lớp, hoặc rẽ sang bộ nhớ đệm và hoàn thành mà không chạm tới thiết bị. Một số thiết bị là **thiết bị ảo**: driver nói chuyện với hypervisor hoặc một tiến trình dịch vụ thay vì thiết bị vật lý riêng.

| Thành phần | Là gì? | Trách nhiệm chính | Ví dụ |
| --- | --- | --- | --- |
| **Thiết bị (device)** | Phần cứng cung cấp chức năng | Lưu, nhận, truyền hoặc hiển thị dữ liệu | SSD, bàn phím, NIC |
| **Bộ điều khiển (controller)** | Mạch logic điều khiển việc vận hành và trao đổi dữ liệu của thiết bị | Nhận lệnh, cập nhật trạng thái, truyền dữ liệu và thông báo hoàn tất | NVMe controller, USB host controller |
| **Firmware** | Chương trình chạy trên bộ xử lý/logic tích hợp trong thiết bị | Triển khai giao thức và hành vi nội bộ của bộ điều khiển | Firmware SSD hoặc NIC |
| **Trình điều khiển (driver)** | Phần mềm biết cách điều khiển một loại thiết bị | Khởi tạo, lập lệnh, cấp tài nguyên, xử lý ngắt/lỗi | NVMe driver, driver USB HID |
| **Nhân (kernel)** | Thành phần cốt lõi của hệ điều hành | Điều phối tài nguyên, bảo vệ, lập lịch I/O, cung cấp API và syscall | Linux kernel |
| **Ứng dụng** | Chương trình sử dụng dịch vụ I/O | Yêu cầu đọc/ghi/truyền, xử lý kết quả | Trình duyệt, cơ sở dữ liệu |

**Không nên đồng nhất bộ điều khiển với trình điều khiển.** Controller chủ yếu là phần cứng hoặc logic thiết bị; driver là phần mềm chạy trên CPU của hệ thống chủ (thường trong kernel, nhưng không phải luôn luôn). Firmware lại là chương trình chạy trong chính thiết bị hoặc bộ điều khiển. Cả ba phối hợp nhưng có vòng đời cập nhật, quyền hạn và nơi thực thi khác nhau.

## 2. Bộ điều khiển thiết bị làm gì?

CPU không nhất thiết biết cách phát xung điện để truy cập từng ô nhớ flash hoặc tự tạo dạng sóng của một gói Ethernet. Nó giao việc cụ thể cho **bộ điều khiển** thông qua giao thức lệnh. Bộ điều khiển có thể thực hiện một hoặc nhiều chức năng:

1. **Đưa ra thanh ghi điều khiển/trạng thái** để phần mềm cấu hình và theo dõi hoạt động.
2. **Nhận lệnh** hoặc các mục trong hàng đợi lệnh từ driver.
3. **Di chuyển dữ liệu** giữa thiết bị và bộ nhớ chính, đôi khi bằng DMA.
4. **Thông báo sự kiện** như hoàn thành I/O, lỗi, cắm/rút thiết bị hoặc thay đổi trạng thái.
5. **Thực thi giao thức thiết bị** và, tùy loại, chạy firmware, đệm dữ liệu hay kiểm tra lỗi.

Ví dụ, bộ điều khiển NVMe trong SSD nhận các lệnh đọc/ghi khối qua PCIe, còn bộ điều khiển chủ USB (*USB host controller*) quản lý việc giao tiếp qua bus USB với các thiết bị ngoại vi. Tên “controller” có thể chỉ một chức năng nằm tích hợp trong chip lớn, không nhất thiết là một chip riêng nhìn thấy được.

### 2.1. Bus là kênh kết nối và phát hiện thiết bị

Các bus/giao tiếp như **PCI Express (PCIe)**, **USB**, **SATA**, **I²C** hoặc **SPI** định nghĩa cách những thành phần kết nối, nhận dạng và trao đổi thông tin. Bus là **phương thức kết nối/giao tiếp**; controller là **thành phần vận hành** một chức năng qua phương thức đó.

- Với PCIe, hệ điều hành có thể phát hiện một *function* nhờ thông tin cấu hình, xác định tài nguyên thanh ghi, ngắt và chọn driver thích hợp.
- Với USB, hệ điều hành thường giao tiếp qua USB host controller; khi cắm thiết bị, USB stack nhận mô tả thiết bị, tìm driver theo lớp thiết bị hoặc thông tin định danh.
- Với I²C/SPI trên hệ thống nhúng, một số thiết bị cần thông tin mô tả từ firmware của nền tảng (chẳng hạn device tree/ACPI) thay vì tự khai báo toàn bộ như PCIe.

Chi tiết phát hiện và khởi tạo phụ thuộc bus, kiến trúc, thiết bị và hệ điều hành; không có một quy trình chung áp dụng nguyên vẹn cho mọi trường hợp.

### 2.2. Thanh ghi: cổng điều khiển giữa CPU và thiết bị

Bộ điều khiển thường phơi bày một tập **thanh ghi (register)**: bit trạng thái, bit bật/tắt, địa chỉ hàng đợi, độ dài bộ đệm hoặc tín hiệu “đã có lệnh mới”. Phần mềm đọc/ghi thanh ghi theo mô tả của thiết bị.

Hai hình thức thường gặp:

| Hình thức | Cách truy cập | Ghi chú |
| --- | --- | --- |
| **Memory-mapped I/O (MMIO)** | Vùng địa chỉ dành cho thiết bị được ánh xạ vào không gian địa chỉ của CPU/kernel | Phổ biến trên hệ thống hiện đại; vùng này không vận hành như RAM thông thường |
| **Port-mapped I/O** | Không gian cổng I/O và chỉ thị chuyên biệt của CPU, ví dụ `in`/`out` trên x86 | Thường gặp ở một số thiết bị/tương thích cũ |

Trong tài liệu, chữ **PIO** có thể được dùng cho *port I/O* hoặc *programmed I/O* (CPU trực tiếp thực hiện truyền dữ liệu từng lần), nên cần đọc ngữ cảnh. Cả MMIO lẫn port I/O đều là cách truy cập giao diện phần cứng; chúng không tự quyết định dữ liệu có dùng DMA hay không.

Quy trình giả lập sau minh họa ý tưởng điều khiển bằng thanh ghi; **không phải chương trình C chạy được cho một phần cứng bất kỳ**:

```text
device_reset()
configure_request_queue(queue_address, queue_length)
enable_device()

request = prepare_read_command(block=..., destination=...)
place_in_submission_queue(request)
memory_barrier_as_required()
write_device_doorbell()     // báo controller có lệnh mới

wait_for_completion()       // ngắt hoặc polling
check_completion_status()
```

Trình tự cụ thể, thứ tự ghi thanh ghi và các rào chắn bộ nhớ phụ thuộc đặc tả thiết bị. Driver phải dùng **các API MMIO và quy tắc thứ tự bộ nhớ phù hợp**; việc coi địa chỉ thanh ghi như con trỏ RAM bình thường hoặc chỉ thêm `volatile` không đủ để giải quyết vấn đề thứ tự truy cập, đồng bộ DMA và thuộc tính cache.

### 2.3. DMA: chuyển dữ liệu mà CPU không phải sao chép từng byte

**Direct Memory Access (DMA)** cho phép một bộ điều khiển hoặc tác nhân DMA đọc/ghi trực tiếp một vùng bộ nhớ được chuẩn bị cho I/O theo những ràng buộc do phần cứng và hệ điều hành quy định.

Ví dụ với một yêu cầu đọc từ SSD:

```text
CPU / driver: tạo yêu cầu + cấp/ánh xạ buffer phù hợp
                       |
                       v
Controller NVMe: nhận lệnh và đưa dữ liệu vào RAM bằng DMA
                       |
                       v
CPU / kernel: nhận trạng thái hoàn tất và xử lý dữ liệu
```

CPU vẫn chịu trách nhiệm tạo lệnh, quản lý bộ đệm, kiểm soát quyền, đồng bộ và xử lý kết quả. DMA giúp giảm công việc sao chép giữa thiết bị và RAM, nhưng không có nghĩa CPU “không tham gia” hoặc mọi yêu cầu đều nhanh hơn. Một số thiết bị nhỏ hoặc tình huống đặc biệt truyền dữ liệu theo cách khác.

**An toàn bộ nhớ:** vùng DMA thường cần được ánh xạ qua cơ chế của hệ điều hành; địa chỉ DMA mà thiết bị dùng không nhất thiết là địa chỉ ảo trong tiến trình. **IOMMU** có thể chuyển đổi, giới hạn phạm vi địa chỉ bộ nhớ mà thiết bị được phép truy cập. Driver còn phải xử lý nhất quán cache (cache coherence), vòng đời buffer và việc dỡ ánh xạ sau hoàn tất tùy nền tảng.

### 2.4. Ngắt và polling: hai cách phát hiện sự kiện

Khi thao tác hoàn tất, driver cần biết để trả kết quả cho lớp phía trên:

- **Ngắt (interrupt):** controller gửi tín hiệu; CPU chạy phần xử lý ngắt do kernel điều phối. Thiết bị PCIe hiện đại thường hỗ trợ MSI/MSI-X.
- **Polling:** CPU hoặc một vòng xử lý chủ động kiểm tra trạng thái/hàng đợi hoàn tất theo chu kỳ hoặc liên tục.

Ngắt thường tiết kiệm công chờ khi lưu lượng thấp; polling liên tục có thể giảm một phần độ trễ chuyển ngữ cảnh khi tải lớn nhưng tiêu tốn thời gian CPU. Nhiều thiết kế thực tế dùng **kết hợp**, ví dụ nhận ngắt rồi xử lý một lô gói tin bằng polling.

**DMA và ngắt không phải hai phương án thay thế nhau.** DMA trả lời “dữ liệu di chuyển thế nào”; ngắt/polling trả lời “phần mềm biết sự kiện đã xảy ra thế nào”. Một thiết bị có thể dùng DMA và ngắt cùng lúc.

## 3. Trình điều khiển: cầu nối biết giao thức phần cứng

**Trình điều khiển thiết bị** chuyển các yêu cầu có ý nghĩa đối với hệ điều hành thành lệnh và thao tác mà bộ điều khiển hiểu. Để cung cấp một chức năng hữu ích, driver thường đi qua các giai đoạn:

1. **Khám phá và ghép thiết bị:** nhận thông tin từ bus hoặc firmware nền tảng, xác định driver có hỗ trợ không.
2. **Khởi tạo:** đặt lại hoặc cấu hình controller, lấy tài nguyên thanh ghi, thiết lập hàng đợi, ngắt, buffer và chế độ hoạt động.
3. **Đăng ký khả năng với kernel:** làm cho thiết bị xuất hiện qua một lớp chung như block, network, input, TTY hoặc USB.
4. **Phục vụ yêu cầu:** chuyển lệnh đọc/ghi/truyền và quản lý thời điểm có thể thực hiện.
5. **Xử lý hoàn tất và bất thường:** thu hồi tài nguyên DMA, thông báo thành công/lỗi, thực hiện timeout, retry hoặc reset có kiểm soát.
6. **Quản lý vòng đời:** xử lý thiết bị bị rút, tạm ngủ, đánh thức, tắt máy, cập nhật trạng thái hoặc tháo driver.

Các bước không nhất thiết diễn ra tuần tự một lần duy nhất: thiết bị có thể được reset và khởi tạo lại sau lỗi, và yêu cầu có thể đến đồng thời từ nhiều tiến trình/CPU.

### 3.1. Tại sao cần tách driver khỏi logic ứng dụng?

Xét hai loại SSD dùng hai giao thức controller khác nhau. Ứng dụng vẫn muốn “đọc N byte ở offset X” từ một tệp, trong khi các lệnh mà controller nhận có thể hoàn toàn khác nhau. Nhân hệ điều hành và các lớp driver che đi chi tiết phần cứng để:

- Ứng dụng dùng API ổn định theo mục đích, không cần biết thanh ghi thiết bị.
- Kernel kiểm tra quyền truy cập và điều phối tài nguyên dùng chung.
- Nhà sản xuất có thể phát triển driver/firmware cho thiết bị mới mà không phải sửa mọi ứng dụng.
- Hệ điều hành có thể thêm cache, lập lịch, thống kê, khôi phục lỗi và ảo hóa ở các lớp chung.

**Tách lớp không xóa bỏ toàn bộ khác biệt.** Tính năng chuyên dụng đôi khi cần giao diện mở rộng (chẳng hạn `ioctl`), và hành vi thực tế còn phụ thuộc khả năng thiết bị, hệ thống tệp hay cấu hình.

### 3.2. Driver chạy ở đâu?

Phần lớn driver cốt lõi của Linux chạy trong **kernel space**: có thể được biên dịch trực tiếp vào kernel hoặc nạp động dưới dạng **kernel module**. Một module không phải một tiến trình tách biệt; mã của nó thường có quyền như mã kernel, nên lỗi truy cập bộ nhớ hoặc đồng bộ có thể ảnh hưởng toàn hệ thống.

Tuy nhiên, không phải **mọi** driver đều phải nằm trong nhân. Một số kiến trúc cung cấp driver trong user space, dịch vụ riêng hoặc cơ chế như VFIO/UIO. Khi đó vẫn cần kernel cung cấp các chức năng tối thiểu về ánh xạ tài nguyên, phân phối ngắt và cách ly quyền truy cập. Khả năng và mức an toàn phụ thuộc thiết kế cụ thể.

### 3.3. Driver dựa vào các API nội bộ của nhân

Driver không nên tự ý cấp phát mọi địa chỉ hoặc tự quản lý toàn bộ ngắt. Nhân cung cấp những **giao diện dành cho driver**, thường theo từng lớp và bus:

| Nhu cầu driver | Hỗ trợ của kernel (ví dụ Linux) | Tại sao cần |
| --- | --- | --- |
| Phát hiện và ghép thiết bị | PCI/USB/platform driver framework | Quản lý vòng đời và quyền sở hữu thiết bị |
| Ánh xạ thanh ghi | MMIO/resource management API | Đúng thuộc tính truy cập và tránh dùng chung sai tài nguyên |
| Cấp/ánh xạ buffer DMA | DMA mapping API | Địa chỉ phù hợp và an toàn nhất quán bộ nhớ |
| Đăng ký, phân phối ngắt | IRQ framework | Xử lý sự kiện từ phần cứng |
| Khóa và đồng bộ | Mutex, spinlock, completion, wait queue | Bảo vệ trạng thái trong nhiều ngữ cảnh thực thi |
| Công việc trì hoãn | Workqueue và cơ chế deferred work thích hợp | Giảm thao tác nặng tại ngữ cảnh ngắt |
| Đưa yêu cầu block vào driver | Block layer / blk-mq | Gộp, sắp xếp và quản lý hàng đợi request |

Tên API, khả năng gọi trong ngữ cảnh ngắt và quy tắc vòng đời thay đổi theo phiên bản kernel. Đây là **giao diện nội bộ phục vụ mã kernel**, khác với các lời gọi hệ thống ổn định hơn mà ứng dụng sử dụng.

## 4. “Giao diện của nhân” có hai chiều cần phân biệt

Khi nói “kernel interface”, có ít nhất hai góc nhìn:

1. **Từ ứng dụng xuống nhân:** các *system call* và API người dùng cho phép truy cập I/O được kiểm soát.
2. **Từ driver vào các phân hệ của nhân:** các hàm, cơ chế đăng ký và callback giúp driver tích hợp với hệ điều hành.

Ứng dụng không được phép gọi trực tiếp hàm nội bộ dành cho driver; driver cũng không đơn giản phục vụ mọi thao tác bằng một lời gọi `read()` duy nhất.

### 4.1. Giao diện ứng dụng: lời gọi hệ thống và lớp trừu tượng

Ở hệ thống kiểu Unix/Linux, ứng dụng thường dùng API thư viện/POSIX tương ứng với các lời gọi vào kernel:

| Nhóm thao tác | Giao diện tiêu biểu | Công dụng |
| --- | --- | --- |
| Mở/đóng đối tượng | `open()`, `close()` | Lấy và giải phóng *file descriptor* |
| Đọc/ghi byte | `read()`, `write()`, `pread()`, `pwrite()` | Chuyển dữ liệu qua descriptor |
| Điều khiển riêng | `ioctl()` | Gửi lệnh riêng cho kiểu thiết bị hoặc subsystem |
| Ánh xạ vùng nhớ | `mmap()` | Ánh xạ file hoặc vùng do driver cung cấp nếu được hỗ trợ |
| Chờ có thể I/O | `poll()`, `select()`, `epoll` | Theo dõi trạng thái sẵn sàng của nhiều descriptor |
| Mạng | `socket()`, `send()`, `recv()` | Truyền/nhận qua network stack |

**Lưu ý:** API như `read()` thường được gọi qua thư viện C trước khi đi vào kernel; tên hàm thư viện không nhất thiết có quan hệ một-một với syscall trên mọi hệ điều hành. Bảng minh họa cách lập trình, không tuyên bố mọi lời gọi đều là syscall trực tiếp.

Nhân có thể đưa nhiều loại đối tượng vào mô hình **file descriptor**, nhưng đặc tính khác nhau: đọc một tệp thường hỗ trợ offset, đọc một socket thường là luồng hoặc datagram, và đọc một thiết bị có thể mang tính sự kiện. Chương trình phải xử lý giá trị trả về theo hợp đồng của từng đối tượng.

### 4.2. VFS, thiết bị ký tự, thiết bị khối và mạng

Trong Linux, **Virtual File System (VFS)** tạo một giao diện tệp chung cho nhiều hệ thống tệp và đối tượng. Các lớp chuyên biệt vẫn đóng vai trò quan trọng:

- **Thiết bị ký tự (character device):** cung cấp luồng byte hoặc thao tác đặc thù; ví dụ terminal hay một số giao diện điều khiển. Chúng không nhất thiết chỉ đọc/ghi từng ký tự một lần.
- **Thiết bị khối (block device):** truy cập dữ liệu khối có địa chỉ; thông thường phục vụ hệ thống tệp và lớp lưu trữ, ví dụ ổ đĩa. Nhiều I/O do các lớp trung gian sinh ra.
- **Giao diện mạng (network interface):** đi qua network stack và socket, không mặc nhiên được truy cập bằng `read("/dev/eth0")`.
- **Thiết bị nhập liệu, đồ họa, âm thanh:** có thể dùng subsystem và giao diện riêng; một số có nút trong `/dev`, một số chủ yếu đi qua dịch vụ/thư viện cấp trên.

**Driver không đồng nghĩa một file trong `/dev`.** File thiết bị chỉ là một cách nhân và user space công khai chức năng; driver có thể đăng ký qua block/network/input và không cung cấp nút thiết bị trực tiếp cho ứng dụng.

### 4.3. `/dev`, `/sys` và `/proc` trên Linux

Ba vị trí này hay xuất hiện khi quan sát thiết bị nhưng phục vụ các mục đích khác nhau:

| Vị trí | Vai trò điển hình | Ví dụ |
| --- | --- | --- |
| `/dev` | Các nút thiết bị và endpoint I/O do kernel/không gian người dùng quản lý | `/dev/null`, `/dev/zero`, `/dev/nvme0n1` (nếu có) |
| `/sys` | **sysfs**: thông tin và thuộc tính của đối tượng thiết bị, bus, driver, lớp thiết bị | `/sys/class/block/`, `/sys/bus/` |
| `/proc` | **procfs**: thông tin tiến trình và nhiều số liệu kernel | `/proc/interrupts` |

Với nút thiết bị ký tự/khối, Linux thường dùng **major/minor number** để xác định cặp loại handler và thiết bị cụ thể, theo cơ chế đăng ký của kernel. Dịch vụ **udev** trên nhiều bản phân phối phản ứng trước sự kiện thiết bị để tạo quy tắc đặt tên, phân quyền hoặc symlink trong `/dev`. Các đường dẫn hiển thị, quyền truy cập và việc có thiết bị thật hay không tùy hệ thống.

Ví dụ một số lệnh **chỉ quan sát, không thay đổi thiết bị** trên Linux:

```bash
ls -l /dev/null /dev/zero
ls /sys/class/block
cat /proc/interrupts
```

`/dev/null` và `/dev/zero` là những **thiết bị đặc biệt do kernel cung cấp**, hữu ích để hiểu sự trừu tượng hóa: có thể dùng giao diện file descriptor mà không cần một controller vật lý tương ứng. Không nên dựa vào tên nút `/dev/nvme0n1` hay số ngắt cố định trên mọi máy.

## 5. Đi trọn đường của một yêu cầu đọc từ SSD

Hãy xét một tiến trình gọi `pread(fd, buffer, 4096, offset)` để đọc 4 KiB từ một tệp trên hệ thống tệp đặt trên SSD NVMe. Có **hai đường đi quan trọng**:

**Trường hợp 1 — dữ liệu đã có trong page cache:** kernel có thể lấy dữ liệu trực tiếp từ bộ nhớ đệm của hệ thống tệp rồi đưa vào buffer của tiến trình, không cần tạo yêu cầu tới SSD.

**Trường hợp 2 — cần I/O vật lý:** một đường đi điển hình gồm các bước sau:

1. **Ứng dụng** gọi hàm đọc, đi qua ranh giới bảo vệ tiến trình/nhân.
2. **VFS và hệ thống tệp** kiểm tra descriptor, quyền, offset, ánh xạ vị trí tệp sang dữ liệu trên thiết bị; có thể phối hợp với page cache.
3. **Lớp block** lập yêu cầu I/O khối; tùy trường hợp có thể gộp, chia nhỏ hoặc sắp lịch các yêu cầu.
4. **Driver NVMe** chuẩn bị lệnh đọc, địa chỉ buffer DMA và đặt entry vào submission queue, sau đó thông báo controller có lệnh mới (ví dụ qua thanh ghi doorbell).
5. **NVMe controller** thực hiện lệnh. Dữ liệu được chuyển vào RAM qua DMA theo giao thức thiết bị, có thể đi qua cache/bộ xử lý nội bộ SSD.
6. **Controller** ghi kết quả hoàn tất vào completion queue và thông báo bằng ngắt hoặc được driver phát hiện qua polling.
7. **Driver và block layer** kiểm tra trạng thái, quản lý hoàn tất, giải phóng tài nguyên; kernel hoàn tất yêu cầu đọc cho tiến trình và trả số byte đọc được hoặc lỗi.

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant V as VFS / page cache
    participant B as Block layer
    participant D as NVMe driver
    participant C as NVMe controller
    participant M as RAM
    A->>V: pread(fd, buffer, 4096, offset)
    alt Dữ liệu đã trong page cache
        V-->>A: Trả dữ liệu từ RAM
    else Cần đọc từ SSD
        V->>B: Yêu cầu dữ liệu khối
        B->>D: Giao request
        D->>C: Đặt lệnh và thông báo hàng đợi
        C->>M: DMA dữ liệu vào buffer
        C-->>D: Completion: ngắt hoặc polling
        D-->>B: Hoàn tất / lỗi
        B-->>V: Hoàn tất yêu cầu khối
        V-->>A: Dữ liệu / lỗi
    end
```

Sơ đồ được giản lược có chủ đích: thực tế có quản lý page cache, page table, lớp bảo vệ, ánh xạ DMA, retry, checksum, volume manager, mã hóa hoặc lớp ảo hóa. I/O trực tiếp (*direct I/O*) có thể đi đường khác và không luôn sử dụng page cache như I/O có đệm.

### 5.1. Request queue và completion queue giải quyết vấn đề gì?

Một chương trình có thể phát hàng nghìn thao tác I/O mà không muốn đứng chờ từng thao tác rồi mới gửi cái tiếp theo. Controller/driver hỗ trợ cấu trúc hàng đợi để:

- Phân biệt **yêu cầu đã gửi** và **yêu cầu đã hoàn tất**.
- Cho phép **nhiều yêu cầu đang chờ đồng thời**, tận dụng song song của controller/thiết bị.
- **Ghép kết quả** với đúng yêu cầu, bao gồm mã lỗi.
- Hỗ trợ nhiều CPU hoặc queue trong thiết kế cho phép.

Trong NVMe, submission queue và completion queue là các cấu trúc được định nghĩa bởi giao thức. Với USB hay thiết bị khác, định dạng hàng đợi và cách controller thực hiện có thể khác; không nên áp dụng tên thanh ghi hay bộ mô tả của NVMe cho mọi thiết bị.

### 5.2. Tại sao phải quan tâm đồng bộ và thứ tự bộ nhớ?

Giả sử driver ghi nội dung lệnh mới vào một vùng RAM dùng chung với controller rồi ghi thanh ghi “doorbell”. Nếu phần cứng nhìn thấy tín hiệu doorbell **trước khi** nội dung lệnh được công bố theo đúng quy tắc bộ nhớ, controller có thể đọc dữ liệu chưa nhất quán. Driver phải tuân thủ memory ordering, DMA barriers và cơ chế cache-coherence tương ứng.

Tương tự, CPU không được đọc nội dung buffer DMA như dữ liệu mới hợp lệ trước khi hoàn tất và các bước đồng bộ cần thiết; driver cũng không được giải phóng buffer khi controller còn có thể ghi vào đó. Những lỗi này thường khó tái hiện vì phụ thuộc timing, tải và kiến trúc CPU.

## 6. Một yêu cầu nhập bàn phím và một gói tin mạng có gì khác?

### 6.1. Bàn phím USB: luồng dữ liệu sự kiện

Ví dụ đơn giản đối với bàn phím USB:

1. Khi cắm bàn phím, USB stack nhận diện thiết bị và ghép driver phù hợp.
2. USB host controller quản lý các giao dịch với thiết bị; dữ liệu báo cáo trạng thái phím đến host theo cơ chế truyền của USB.
3. Driver HID/input giải mã báo cáo theo quy tắc thiết bị và đẩy sự kiện vào input subsystem.
4. Dịch vụ đồ họa hoặc ứng dụng nhận sự kiện đã được xử lý theo mô hình tương tác của hệ điều hành.

Bàn phím không nhất thiết gửi **một ngắt phần cứng tới CPU cho mỗi phím**. Ngắt từ controller, chu kỳ thăm dò ở mức USB và sự kiện phím ở tầng ứng dụng là **ba khái niệm khác nhau**. Cách sinh ký tự hiển thị còn cần bố cục bàn phím, bộ gõ và trạng thái ứng dụng.

### 6.2. NIC: dữ liệu đi qua network stack

Với card mạng (**NIC — network interface controller**):

1. NIC nhận frame từ mạng và đưa nội dung vào buffer RAM, thường bằng DMA.
2. Driver xử lý thông báo nhận dữ liệu; trong Linux hiệu năng cao, đường nhận thường kết hợp ngắt với cơ chế thăm dò theo lô như NAPI.
3. Network stack kiểm tra và định tuyến dữ liệu qua các lớp giao thức, nhận diện socket nhận phù hợp.
4. Ứng dụng gọi `recv()` hoặc cơ chế tương đương để lấy dữ liệu.

Đường gửi đi theo hướng ngược ở mức khái quát: ứng dụng → socket/network stack → driver → NIC → mạng. Các tính năng như segmentation offload, checksum offload, nhiều queue, firewall hoặc ảo hóa có thể thêm xử lý khác. Không có quy tắc rằng **mỗi gói tin luôn tương ứng một interrupt hay một syscall**; batching và offload làm thay đổi mối quan hệ này.

### 6.3. So sánh ba loại I/O điển hình

| Đặc điểm | SSD / thiết bị khối | Bàn phím USB / input | NIC / mạng |
| --- | --- | --- | --- |
| Dữ liệu chính | Các khối byte ở vị trí được đánh địa chỉ | Báo cáo trạng thái/sự kiện nhập | Frame/gói qua network stack |
| Lớp kernel nổi bật | Block layer, VFS, filesystem | USB + HID + input subsystem | Network stack |
| API ứng dụng thường thấy | `read()`, `pread()` trên tệp | API sự kiện từ terminal/GUI/input | `socket()`, `send()`, `recv()` |
| Ràng buộc hiệu năng | IOPS, thông lượng, độ trễ khối | Độ trễ sự kiện, phản hồi người dùng | Packet rate, băng thông, độ trễ, mất gói |
| Cách hoàn tất | Queue và completion, IRQ/polling | Báo cáo dữ liệu và sự kiện input | Ring/queue nhận-gửi, IRQ/polling |

## 7. Các mô hình I/O và cách chúng tác động đến hiệu năng

### 7.1. I/O đồng bộ, không chặn và bất đồng bộ

Các thuật ngữ này nói về **hợp đồng giữa ứng dụng và hệ điều hành**, không nói driver có sử dụng DMA hay không:

- **I/O đồng bộ kiểu chặn (blocking):** lệnh gọi có thể ngủ đợi cho tới khi thao tác trả về dữ liệu, kết thúc, hoặc báo lỗi.
- **I/O không chặn (nonblocking):** khi chưa thể thực hiện ngay, lệnh gọi có thể trả về lỗi như `EAGAIN`/`EWOULDBLOCK` thay vì ngủ; ứng dụng dùng `poll/epoll` hoặc cơ chế tương đương để chờ sẵn sàng.
- **I/O bất đồng bộ (asynchronous):** ứng dụng gửi yêu cầu và nhận thông báo/kết quả hoàn tất riêng; Linux có các giao diện như `io_uring` với những quy tắc và khả năng tùy loại thao tác.

Một syscall đọc tệp có thể được trả lời ngay từ cache, trong khi một syscall “không chặn” trên loại thiết bị khác có thể không dùng được theo cách mong đợi. Không nên suy ra nonblocking, asynchronous, DMA hay polling là cùng một cơ chế.

### 7.2. Tách độ trễ khỏi thông lượng và IOPS

Ba chỉ số thường dùng cho I/O:

- **Latency (độ trễ):** thời gian một yêu cầu từ lúc phát tới lúc có kết quả.
- **Throughput/bandwidth (thông lượng):** lượng dữ liệu truyền trong một giây (ví dụ MB/s).
- **IOPS:** số thao tác I/O hoàn tất mỗi giây, thường dùng cho thiết bị lưu trữ.

Nếu **100.000 thao tác/giây**, mỗi thao tác truyền **4 KiB** dữ liệu:

```text
4 KiB = 4.096 byte
Thông lượng dữ liệu = 100.000 × 4.096 = 409.600.000 B/s
                    = 409,6 MB/s (hệ thập phân)
                    ≈ 390,625 MiB/s (hệ nhị phân)
```

Con số là phép quy đổi lý tưởng trên dữ liệu hữu ích; chưa bao gồm metadata, lỗi hoặc khác biệt mẫu truy cập. Cũng không thể suy ra độ trễ từ MB/s nếu chưa biết số yêu cầu đồng thời và cách thiết bị thực hiện.

**Độ sâu hàng đợi** (*queue depth*) cho biết số yêu cầu đang chờ/đang thực thi. Trong một hệ thống ổn định, định luật Little mô tả quan hệ trung bình `L = λ × W`: số yêu cầu trung bình trong hệ thống bằng tốc độ hoàn tất nhân thời gian trung bình ở trong hệ thống. Ví dụ, nếu ổn định tại **50.000 IOPS**, thời gian trung bình mỗi yêu cầu là **2 ms**, số yêu cầu trung bình đang trong hệ thống xấp xỉ **100**. Đây là quan hệ quan sát, không có nghĩa tăng queue depth lên 100 luôn tạo ra 50.000 IOPS hoặc độ trễ 2 ms.

### 7.3. Nút thắt nằm ở lớp nào?

Thời gian từ lúc ứng dụng gửi yêu cầu đến khi nhận kết quả có thể bao gồm:

```text
Tổng độ trễ quan sát được
≈ chờ ở ứng dụng / scheduler
 + xử lý syscall và phân hệ kernel
 + xếp hàng / tranh chấp tài nguyên
 + giao tiếp bus + thời gian controller/thiết bị
 + hoàn tất, wake-up và sao chép/ánh xạ dữ liệu
```

Không phải mọi hạng mục đều cộng độc lập hay diễn ra nối tiếp trong tất cả hệ thống; một số được chồng lấp nhờ batching và pipeline. Cần đo **tại đúng lớp**: chỉ số latency của SSD không bao gồm mọi thời gian hàng đợi của ứng dụng; thời gian `read()` từ đầu đến cuối có thể bao gồm cache, page fault hoặc scheduling.

Một controller mạnh vẫn có thể chậm ở cấp ứng dụng nếu driver tạo quá nhiều ngắt, lock contention cao, buffer bị sao chép nhiều lần, số yêu cầu chưa đủ để khai thác song song hoặc CPU đang bận. Ngược lại, queue depth quá cao có thể làm độ trễ đuôi (*tail latency*) tăng mạnh vì hàng đợi dài.

## 8. Ví dụ mã: chương trình gọi kernel qua file descriptor

Đoạn C sau đọc đúng **16 byte từ `/dev/zero` trên Linux**. Nó không đụng tới controller vật lý, nhưng cho thấy mô hình giao diện người dùng–nhân và cách đọc kết quả syscall:

```c
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    int fd = open("/dev/zero", O_RDONLY);
    if (fd < 0) {
        perror("open");
        return 1;
    }

    unsigned char buffer[16];
    size_t total = 0;

    while (total < sizeof buffer) {
        ssize_t n = read(fd, buffer + total, sizeof buffer - total);
        if (n > 0) {
            total += (size_t)n;
            continue;
        }
        if (n == 0) {
            fprintf(stderr, "Ket thuc du lieu truoc du kien\n");
            close(fd);
            return 1;
        }
        if (errno == EINTR) {
            continue; // Bi ngat boi tin hieu: thu lai
        }
        perror("read");
        close(fd);
        return 1;
    }

    printf("Da doc %zu byte, byte dau = %u\n",
           total, (unsigned)buffer[0]);
    if (close(fd) < 0) {
        perror("close");
        return 1;
    }
    return 0;
}
```

Trong môi trường Linux thông thường, kết quả sẽ báo đọc đủ **16 byte** và byte đầu tiên bằng **0**. Điểm cần chú ý:

- `open()` trả về một **file descriptor**, không phải địa chỉ thanh ghi phần cứng.
- `read()` trả về **số byte thực đọc**, có thể nhỏ hơn số yêu cầu trên nhiều loại đối tượng. Cần kiểm tra và, khi hợp lý, gọi tiếp.
- Giá trị trả về `-1` báo lỗi; `errno` cho biết nguyên nhân. `EINTR` là một lỗi có thể thử lại; với descriptor không chặn cần xử lý thêm `EAGAIN`/`EWOULDBLOCK` theo thiết kế.
- `close()` giải phóng descriptor. Mã xử lý đơn giản này đủ minh họa, không thay thế quy trình đóng/đồng bộ dữ liệu bền vững cho tệp quan trọng.

Ví dụ này khẳng định rằng giao diện file descriptor có thể che giấu hoàn toàn việc phần bên dưới là **thiết bị ảo**. Nếu đổi sang một tệp hay thiết bị thật, giao diện gọi có thể tương tự nhưng ngữ nghĩa, quyền và đường đi nội bộ khác nhau.

## 9. Lỗi, cạnh tranh và bảo vệ: những việc driver bắt buộc xử lý

Driver có thể chạy đồng thời với tiến trình gọi I/O, CPU khác, luồng kernel và ngắt phần cứng. Những bất thường thường xảy ra trong vận hành thực:

| Tình huống | Nguy cơ | Cách hệ thống/driver cần xử lý |
| --- | --- | --- |
| Hai CPU cập nhật cùng hàng đợi | Mất lệnh, trùng completion, trạng thái sai | Khóa/cấu trúc không khóa đúng chuẩn, quản lý producer/consumer và memory ordering |
| Controller hoàn tất khi tiến trình đã hủy yêu cầu | Ghi vào buffer không còn hợp lệ | Quản lý vòng đời yêu cầu, tham chiếu, đồng bộ DMA và hoàn tất/hủy an toàn |
| Hết thời gian chờ thiết bị | Tiến trình chờ vô hạn, yêu cầu mắc kẹt | Timeout, kiểm tra trạng thái, reset/recovery và thông báo lỗi hợp lý |
| USB rút trong lúc đang đọc | Dữ liệu/đường dẫn biến mất, tài nguyên bị hủy | Hot-unplug, hủy yêu cầu, chặn yêu cầu mới, thu hồi tài nguyên |
| Ngắt đến với tần suất lớn | Quá tải CPU, latency tăng | Interrupt moderation, batching, NAPI hoặc polling có điều kiện |
| Thiết bị DMA tới vùng sai | Hỏng bộ nhớ và vi phạm cách ly | DMA mapping đúng vòng đời, IOMMU khi có, quản lý quyền và buffer |
| Ứng dụng không có quyền truy cập | Rò rỉ thông tin, thay đổi cấu hình trái phép | Kiểm tra quyền file/device, capability, phân quyền và hạn chế `ioctl` |
| Suspend/resume hoặc reset | Thanh ghi/hàng đợi bị mất cấu hình | Ngừng I/O an toàn, khởi tạo lại phần cứng, khôi phục hoặc trả lỗi |

**Xử lý ngắt phải nhanh và đúng ngữ cảnh.** Trong nhiều kernel, không thể ngủ hoặc thực hiện tác vụ chặn tùy ý trong *hard interrupt context*; việc tốn thời gian thường được chuyển sang một cơ chế xử lý hoãn phù hợp. Ngược lại, một mutex có thể ngủ không được dùng như spinlock trong ngữ cảnh không cho phép ngủ. Đây là lý do mã driver đòi hỏi hiểu rõ đồng bộ và đặc tính của nhân.

### 9.1. Ranh giới an toàn giữa ứng dụng và thiết bị

Kernel thường xác thực quyền, ánh xạ bộ nhớ và giới hạn truy cập thiết bị bởi từng tiến trình. Tuy vậy, **mã driver chạy ở kernel space thường có đặc quyền cao**; driver lỗi hoặc bị khai thác có thể làm hỏng bộ nhớ kernel. Thiết kế user-space driver với cơ chế cách ly phù hợp có thể giảm phạm vi ảnh hưởng của một số lỗi, nhưng điều đó còn phụ thuộc kiểu thiết bị, IOMMU, cách cấp quyền và kiến trúc của hệ thống.

Trong môi trường container, một container thường **dùng chung kernel với host**; nó không có kernel riêng tự điều khiển thiết bị vật lý. Việc truy cập các nút thiết bị hoặc subsystem vẫn bị chi phối bởi quyền của host, cgroups, capabilities và các cơ chế cách ly thích hợp. Trong máy ảo, guest có thể thấy **thiết bị ảo** qua driver chuyên dụng (ví dụ virtio), hoặc được gán thiết bị thật với điều kiện cách ly phù hợp; lớp hypervisor/host có thể tham gia vào đường I/O.

## 10. Các hiểu nhầm phổ biến

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Controller và driver là một.” | Controller là phần cứng/logic thiết bị; driver là mã phần mềm giao tiếp với nó. Firmware là một lớp khác. |
| “Một thiết bị tương ứng đúng một file trong `/dev`.” | Linux có nhiều subsystem; một số thiết bị cung cấp nhiều nút, số khác không phơi bày nút thiết bị trực tiếp. |
| “Dùng DMA thì không cần ngắt.” | DMA và ngắt phục vụ các mục đích khác nhau; có thể dùng đồng thời. |
| “Có interrupt tức là CPU đã xử lý xong dữ liệu.” | Ngắt báo một sự kiện; driver vẫn cần kiểm tra completion, trạng thái lỗi và đồng bộ buffer. |
| “`read()` luôn tạo một lệnh đọc đĩa.” | Page cache hoặc lớp khác có thể hoàn thành từ RAM, và một lệnh gọi có thể sinh không, một hoặc nhiều yêu cầu I/O vật lý. |
| “Không chặn nghĩa là bất đồng bộ.” | Nonblocking và asynchronous có hợp đồng khác nhau, tùy API và loại đối tượng. |
| “Mọi driver đều là kernel module.” | Driver có thể built-in, là module, hoặc có các thành phần trong user space. |
| “MMIO là RAM nên đọc/ghi như biến C bình thường.” | Vùng MMIO có thứ tự, hiệu ứng phụ, quyền truy cập và quy tắc cache riêng. |
| “Tốc độ ghi ổ cao thì mọi lần `write()` đều bền vững ngay.” | Kernel và thiết bị có thể đệm dữ liệu; độ bền cần cơ chế đồng bộ thích hợp như `fsync()` và phụ thuộc ngữ nghĩa của hệ thống tệp/thiết bị. |
| “Nhìn thiết bị trong máy ảo nghĩa là có thiết bị vật lý tương ứng.” | Thiết bị có thể được mô phỏng hoặc ảo hóa qua host/hypervisor. |

## 11. Câu hỏi tự kiểm tra và cách lập luận

**Câu 1.** Một chương trình gọi `read()` trên một tệp, nhận đủ dữ liệu gần như tức thì. Có thể kết luận controller SSD rất nhanh không?

**Trả lời:** Không. Dữ liệu có thể nằm trong page cache nên không có yêu cầu tới SSD. Muốn đánh giá thiết bị phải đo tại lớp thích hợp và nêu rõ cache, loại thao tác, queue depth, kích thước request.

**Câu 2.** Một NIC đã chuyển gói tin vào RAM bằng DMA. Vì sao driver còn phải chạy?

**Trả lời:** Driver cần xử lý completion/thông báo nhận, kiểm tra buffer và trạng thái, chuyển quyền quản lý dữ liệu sang network stack, bổ sung các buffer sẵn sàng nhận mới và quản lý lỗi. DMA chỉ thực hiện phần truyền dữ liệu.

**Câu 3.** Một driver ghi lệnh vào RAM rồi “bấm chuông” controller nhưng thỉnh thoảng controller đọc lệnh cũ. Nên kiểm tra gì trước?

**Trả lời:** Kiểm tra cơ chế công bố descriptor, memory barriers, DMA synchronization, tính nhất quán cache và thứ tự ghi doorbell theo đặc tả nền tảng; đồng thời kiểm tra cạnh tranh trên queue và vòng đời bộ đệm.

**Câu 4.** Vì sao một chương trình trong container có thể nhìn thấy kernel host nhưng vẫn không mở được `/dev/...` của một thiết bị?

**Trả lời:** Container dùng chung kernel nhưng bị giới hạn quyền, namespace, cgroups/capabilities và cấu hình thiết bị. Có khả năng truy cập một đường dẫn không đồng nghĩa được phép sử dụng mọi chức năng của thiết bị.

**Câu 5.** Một ứng dụng báo I/O chậm khi queue depth tăng, dù thông lượng đạt cao hơn. Đây có phải mâu thuẫn?

**Trả lời:** Không. Nhiều yêu cầu đồng thời giúp khai thác thiết bị, nhưng hàng đợi dài cũng tăng thời gian chờ của từng yêu cầu và có thể làm tail latency tăng. Thông lượng và độ trễ là hai đại lượng khác nhau, cần quan sát đồng thời.

## 12. Ghi nhớ và kết nối với các chủ đề tiếp theo

**Controller** nhận lệnh và vận hành thiết bị, **driver** chuyển yêu cầu thành thao tác phần cứng và quản lý vòng đời, còn **nhân hệ điều hành** tạo các giao diện dùng chung, cấp phát tài nguyên, kiểm tra quyền và phối hợp hoàn tất. Với I/O hiện đại, **MMIO, hàng đợi, DMA, ngắt và polling** thường phối hợp thay vì loại trừ nhau.

Để phân tích một vấn đề thực, trước tiên xác định **đường đi dữ liệu** và **lớp đang đo**: ứng dụng, syscall, VFS/block/network stack, driver, controller, RAM hay thiết bị vật lý. Tiếp theo kiểm tra **thứ tự bộ nhớ, hàng đợi, đồng bộ, quyền truy cập và xử lý lỗi**. Cách suy luận này sẽ tiếp tục hữu ích khi học hệ thống tệp, mạng, lập lịch CPU, bộ nhớ ảo, ảo hóa, container và thiết kế hệ phân tán có yêu cầu cao về hiệu năng, đồng bộ và độ tin cậy.

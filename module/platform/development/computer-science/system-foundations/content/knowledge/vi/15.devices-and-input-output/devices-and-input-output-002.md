# Port-mapped I/O, memory-mapped I/O và truy cập thanh ghi thiết bị

CPU cần trao đổi dữ liệu với các thiết bị như bộ điều khiển lưu trữ, card mạng, bàn phím, bộ định thời và bộ điều khiển USB. Thiết bị thường cung cấp một tập **thanh ghi** (*registers*) để phần mềm gửi lệnh, đọc trạng thái hoặc truyền dữ liệu. Câu hỏi quan trọng là CPU định địa chỉ những thanh ghi này bằng cách nào.

Hai mô hình phổ biến là **port-mapped I/O** (I/O ánh xạ cổng, hay I/O tách biệt) và **memory-mapped I/O** (I/O ánh xạ bộ nhớ). Với port-mapped I/O, thiết bị có không gian địa chỉ I/O riêng và CPU dùng các lệnh chuyên biệt để truy cập. Với memory-mapped I/O, thanh ghi thiết bị xuất hiện trong không gian địa chỉ bộ nhớ vật lý và được truy cập bằng các thao tác đọc/ghi bộ nhớ thông thường theo quy tắc của kiến trúc.

Bài này thuộc chương **Thiết bị và vào ra** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ phân biệt hai mô hình địa chỉ, hiểu vai trò của thanh ghi dữ liệu/trạng thái/điều khiển, theo dõi một giao dịch I/O và nhận biết các lưu ý về quyền truy cập, thứ tự thao tác và tác dụng phụ khi đọc hoặc ghi thanh ghi.

## 1. Thiết bị trao đổi với CPU qua thanh ghi

Một thiết bị ngoại vi thường có bộ điều khiển (*device controller*) làm cầu nối giữa thiết bị và hệ thống. Bộ điều khiển cung cấp giao diện mà CPU hoặc driver có thể sử dụng. Giao diện này có thể gồm:

- **Thanh ghi dữ liệu (data register):** nhận dữ liệu gửi tới thiết bị hoặc cung cấp dữ liệu thiết bị vừa nhận được.
- **Thanh ghi trạng thái (status register):** cho biết thiết bị sẵn sàng, đang bận, có dữ liệu mới, đã hoàn tất hoặc gặp lỗi.
- **Thanh ghi điều khiển/lệnh (control/command register):** nhận các bit cấu hình hoặc lệnh bắt đầu, dừng, reset và chọn chế độ hoạt động.
- **Thanh ghi cấu hình hoặc mặt nạ ngắt:** điều khiển các tính năng và loại sự kiện có thể phát sinh ngắt.

Tên gọi và số lượng thanh ghi tùy thiết bị. Một thiết bị phức tạp có thể cung cấp nhiều hàng đợi, vùng bộ nhớ đệm, bộ mô tả DMA và nhiều nhóm thanh ghi.

~~~mermaid
flowchart LR
    CPU["CPU"] --> BUS["Liên kết / bus hệ thống"]
    BUS --> CTRL["Bộ điều khiển thiết bị"]
    CTRL --> DEV["Thiết bị ngoại vi"]
    CTRL --> DATA["Data register"]
    CTRL --> STATUS["Status register"]
    CTRL --> CONTROL["Control register"]
~~~

Driver thiết bị (*device driver*) là phần mềm hiểu giao thức và ý nghĩa các thanh ghi. Driver đọc trạng thái, ghi lệnh, xử lý ngắt và phối hợp với hệ điều hành để cung cấp giao diện ổn định cho ứng dụng.

## 2. Không gian địa chỉ I/O và không gian địa chỉ bộ nhớ

Trước khi đọc/ghi thanh ghi, CPU cần xác định thiết bị nào và thanh ghi nào đang được nhắm tới. Việc này phụ thuộc mô hình địa chỉ.

### Port-mapped I/O: không gian địa chỉ I/O riêng

Trong mô hình **port-mapped I/O**, các thanh ghi thiết bị được đặt trong một không gian địa chỉ I/O tách biệt với không gian địa chỉ bộ nhớ. Mỗi thanh ghi hoặc nhóm thanh ghi có một số cổng (*I/O port*) xác định. CPU sử dụng lệnh I/O chuyên biệt để đọc hoặc ghi cổng.

Trên kiến trúc x86, các lệnh IN và OUT là ví dụ điển hình:

- IN đọc dữ liệu từ một cổng I/O vào thanh ghi CPU.
- OUT ghi dữ liệu từ thanh ghi CPU ra một cổng I/O.

Không gian cổng I/O và không gian địa chỉ bộ nhớ là hai miền khác nhau. Vì vậy, một số cổng I/O và một địa chỉ bộ nhớ có thể mang cùng giá trị số nhưng vẫn chỉ tới hai đối tượng khác nhau.

~~~mermaid
flowchart TB
    CPU["CPU"]
    INS["Lệnh IN / OUT"]
    PORT["Không gian địa chỉ I/O"]
    MEM["Không gian địa chỉ bộ nhớ"]
    DEVICE["Thanh ghi thiết bị"]
    RAM["RAM"]
    CPU --> INS --> PORT --> DEVICE
    CPU --> MEM --> RAM
~~~

Ví dụ giả định: bộ điều khiển có thanh ghi trạng thái tại cổng 0x60 và thanh ghi điều khiển tại cổng 0x64. CPU phải dùng lệnh I/O thích hợp để truy cập các cổng đó. Các số cổng này chỉ là ví dụ minh họa, không phải mô tả một thiết bị cụ thể.

### Memory-mapped I/O: thanh ghi nằm trong không gian địa chỉ bộ nhớ

Trong mô hình **memory-mapped I/O (MMIO)**, các thanh ghi thiết bị được gán vào một vùng địa chỉ vật lý. CPU truy cập chúng bằng các lệnh đọc/ghi bộ nhớ, tương tự thao tác với RAM về mặt cú pháp lệnh. Tuy nhiên, vùng địa chỉ này được giải mã để chuyển giao dịch tới thiết bị thay vì tới các chip RAM.

~~~mermaid
flowchart TB
    CPU["CPU thực hiện lệnh load/store"]
    VA["Địa chỉ ảo của kernel"]
    PA["Địa chỉ vật lý"]
    DEC{"Bộ giải mã địa chỉ"}
    RAM["Vùng RAM"]
    MMIO["Vùng thanh ghi MMIO"]
    DEVICE["Bộ điều khiển thiết bị"]
    CPU --> VA --> PA --> DEC
    DEC -->|"Địa chỉ RAM"| RAM
    DEC -->|"Địa chỉ MMIO"| MMIO --> DEVICE
~~~

Ví dụ giả định: một bộ điều khiển có vùng thanh ghi bắt đầu tại địa chỉ vật lý 0xF0000000. Thanh ghi trạng thái ở offset 0x00, thanh ghi điều khiển ở offset 0x04 và thanh ghi dữ liệu ở offset 0x08. Địa chỉ thực tế được driver sử dụng phụ thuộc vào bản đồ tài nguyên do firmware, bus và hệ điều hành cung cấp; không nên tự chọn một địa chỉ cố định rồi truy cập tùy ý.

MMIO phổ biến trong nhiều hệ thống hiện đại, đặc biệt trên các kiến trúc ARM và trong thiết bị PCI/PCIe. Các nền tảng x86 cũng sử dụng MMIO rộng rãi bên cạnh port-mapped I/O.

## 3. So sánh port-mapped I/O và memory-mapped I/O

| Tiêu chí | Port-mapped I/O | Memory-mapped I/O |
|---|---|---|
| Không gian địa chỉ | Không gian I/O riêng | Không gian địa chỉ bộ nhớ vật lý |
| Lệnh truy cập | Lệnh I/O chuyên biệt, ví dụ IN/OUT trên x86 | Lệnh load/store theo kiến trúc |
| Địa chỉ | Số cổng I/O | Địa chỉ vật lý của vùng thanh ghi |
| Cách nhìn từ phần mềm | Thao tác I/O riêng | Thao tác đọc/ghi địa chỉ được ánh xạ |
| Tài nguyên địa chỉ | Dùng miền cổng I/O | Chiếm một vùng trong bản đồ địa chỉ vật lý |
| Hỗ trợ nền tảng | Có trên một số kiến trúc, nổi bật là x86 | Rất phổ biến trên kiến trúc hiện đại |

Không nên kết luận MMIO là RAM. Cả hai có thể được truy cập bằng lệnh load/store, nhưng RAM lưu dữ liệu thông thường còn MMIO đại diện cho giao diện điều khiển thiết bị. Đọc hoặc ghi MMIO có thể kích hoạt hành động phần cứng, thay đổi trạng thái hoặc tiêu thụ dữ liệu.

## 4. Đọc và ghi thanh ghi thiết bị

Driver thường thực hiện một chuỗi thao tác theo đặc tả thiết bị. Ví dụ, để gửi một byte tới bộ điều khiển:

1. Đọc thanh ghi trạng thái để kiểm tra thiết bị có sẵn sàng nhận dữ liệu không.
2. Nếu thiết bị đang bận, chờ hoặc xử lý công việc khác.
3. Ghi byte vào thanh ghi dữ liệu.
4. Ghi bit thích hợp vào thanh ghi điều khiển để báo có dữ liệu mới hoặc bắt đầu thao tác.
5. Theo dõi trạng thái hoàn tất hoặc nhận ngắt khi thiết bị xử lý xong.

~~~mermaid
sequenceDiagram
    participant CPU as CPU / Driver
    participant REG as Thanh ghi thiết bị
    participant DEV as Thiết bị
    CPU->>REG: Đọc status
    REG-->>CPU: Ready = 1
    CPU->>REG: Ghi data
    CPU->>REG: Ghi command / start
    REG->>DEV: Bộ điều khiển bắt đầu thao tác
    DEV-->>REG: Cập nhật trạng thái
    REG-->>CPU: Hoàn tất hoặc phát ngắt
~~~

Đây là trình tự khái quát. Một thiết bị thực tế có thể yêu cầu ghi dữ liệu trước, cấu hình nhiều thanh ghi, kiểm tra lỗi, gửi mô tả DMA hoặc xác nhận ngắt theo thứ tự cụ thể trong tài liệu phần cứng.

### Polling: liên tục kiểm tra trạng thái

Với **polling**, CPU hoặc driver lặp lại thao tác đọc thanh ghi trạng thái cho tới khi thiết bị sẵn sàng hoặc hoàn tất:

~~~c
while ((read_status() & DEVICE_READY) == 0) {
    /* Chờ thiết bị sẵn sàng */
}
write_data(value);
~~~

Polling đơn giản và có thể phù hợp khi thời gian chờ rất ngắn hoặc cần độ trễ phản hồi thấp. Tuy nhiên, nếu chờ lâu, vòng lặp tiêu thụ CPU mà không làm công việc hữu ích. Driver có thể dùng timeout để tránh chờ vô hạn khi thiết bị lỗi hoặc không phản hồi.

### Interrupt-driven I/O: dùng ngắt

Với I/O dựa trên ngắt, driver cấu hình thiết bị phát ngắt khi có sự kiện, chẳng hạn hoàn tất thao tác hoặc dữ liệu đã sẵn sàng. CPU có thể chạy công việc khác trong lúc thiết bị hoạt động. Khi ngắt đến, CPU tạm dừng luồng thực thi hiện tại theo cơ chế kiến trúc, chuyển tới trình xử lý ngắt và thực hiện công việc cần thiết.

Ngắt giảm nhu cầu polling liên tục, nhưng có chi phí chuyển ngữ cảnh, xử lý ngắt và đồng bộ. Một số thiết bị tốc độ cao dùng kết hợp ngắt với polling theo lô hoặc cơ chế như NAPI trong hệ thống mạng.

## 5. Thanh ghi dữ liệu, trạng thái và điều khiển

Một giao diện thiết bị thường có nhiều loại thanh ghi. Ý nghĩa của từng bit phải lấy từ tài liệu kỹ thuật của thiết bị.

| Loại thanh ghi | Vai trò | Ví dụ nội dung |
|---|---|---|
| Data | Truyền dữ liệu vào/ra | Byte nhận được, từ dữ liệu cần gửi |
| Status | Báo trạng thái và lỗi | Ready, Busy, Done, Error |
| Control/Command | Điều khiển hoạt động | Start, Reset, Enable, Mode |
| Interrupt mask | Cho phép hoặc che sự kiện ngắt | Bật ngắt khi hoàn tất |
| Descriptor/base address | Chỉ tới vùng mô tả hoặc bộ đệm | Địa chỉ vòng descriptor DMA |

Một số thanh ghi có **tác dụng phụ khi đọc hoặc ghi**:

- *Read-to-clear:* đọc thanh ghi làm xóa một hoặc nhiều bit trạng thái.
- *Write-one-to-clear (W1C):* ghi giá trị 1 vào bit tương ứng để xóa cờ.
- *Write-only:* chỉ hỗ trợ ghi; đọc có thể không hợp lệ hoặc trả giá trị không xác định.
- *Read-only:* chỉ hỗ trợ đọc; ghi bị bỏ qua hoặc gây hành vi được đặc tả.
- *Self-clearing bit:* bit tự trở về 0 sau khi phần cứng nhận lệnh.

Ví dụ, nếu status là W1C, driver có thể phải ghi một bit 1 để xác nhận đã xử lý ngắt. Nếu driver dùng thao tác read-modify-write không phù hợp, nó có thể vô tình xóa các cờ khác vừa được thiết bị đặt. Vì vậy, cần đọc kỹ quy tắc của từng thanh ghi trước khi thao tác.

## 6. Ánh xạ MMIO trong hệ điều hành

Địa chỉ MMIO thường được firmware hoặc bus phát hiện và mô tả cho hệ điều hành. Driver nhận vùng tài nguyên của thiết bị, yêu cầu hệ điều hành ánh xạ vùng đó vào không gian địa chỉ ảo của kernel rồi mới truy cập.

Luồng khái quát:

1. Hệ điều hành phát hiện thiết bị và vùng tài nguyên của nó.
2. Driver nhận địa chỉ vật lý và kích thước vùng MMIO được cấp.
3. Driver yêu cầu ánh xạ vùng MMIO sang địa chỉ ảo kernel bằng API phù hợp.
4. Driver đọc/ghi thanh ghi thông qua API truy cập I/O của hệ điều hành.
5. Khi tháo thiết bị hoặc kết thúc vòng đời tài nguyên, driver giải phóng ánh xạ và tài nguyên theo quy tắc nền tảng.

Trong Linux kernel, các API như ioremap, readl và writel được dùng cho nhiều trường hợp MMIO. Tên hàm và quy tắc cụ thể phụ thuộc kiến trúc và kernel version; ví dụ minh họa:

~~~c
/* Mã giả theo phong cách Linux kernel; cần resource do kernel cấp */
void __iomem *regs = ioremap(device_phys_addr, resource_size);
if (!regs)
    return -ENOMEM;

u32 status = readl(regs + STATUS_OFFSET);
if (status & DEVICE_READY)
    writel(command, regs + CONTROL_OFFSET);

iounmap(regs);
~~~

Đoạn mã trên minh họa ý tưởng, không phải driver hoàn chỉnh. Trong driver thực tế cần kiểm tra vùng tài nguyên, độ rộng thanh ghi, căn chỉnh, quy tắc truy cập, thứ tự I/O và xử lý lỗi. Không được thay địa chỉ giả định vào một chương trình người dùng rồi dereference trực tiếp.

### Vì sao ứng dụng thông thường không tự truy cập mọi địa chỉ MMIO?

MMIO có thể điều khiển thiết bị thật. Nếu tiến trình tùy ý ghi vào một thanh ghi, nó có thể reset thiết bị, làm mất dữ liệu, thay đổi cấu hình hoặc ảnh hưởng toàn hệ thống. Hệ điều hành giới hạn quyền truy cập và để driver được cấp quyền quản lý vùng tài nguyên.

Một số hệ thống cho phép ứng dụng truy cập vùng thiết bị thông qua cơ chế được kiểm soát, ví dụ ánh xạ tài nguyên từ driver hoặc giao diện thiết bị chuyên dụng. Việc này cần quyền, kiểm tra phạm vi và đồng bộ phù hợp; không phải mọi thiết bị đều có thể hoặc nên được ánh xạ trực tiếp cho user space.

## 7. Đặc tính bộ nhớ của vùng MMIO

Vùng MMIO không có cùng ngữ nghĩa với RAM thông thường. Kiến trúc CPU và hệ điều hành có thể áp dụng các thuộc tính bộ nhớ đặc biệt cho vùng này:

- **Không cache hoặc cache theo chính sách thiết bị:** tránh CPU giữ một bản sao cache không phản ánh trạng thái thanh ghi mới nhất của thiết bị.
- **Device memory / uncached mapping:** chỉ định vùng địa chỉ có ngữ nghĩa thiết bị theo kiến trúc.
- **Thứ tự truy cập:** một số thao tác đọc/ghi có thể được CPU hoặc bus sắp xếp lại nếu không có quy tắc hay barrier phù hợp.
- **Độ rộng và căn chỉnh:** thiết bị có thể chỉ chấp nhận truy cập 8, 16, 32 hoặc 64 bit tại các offset được quy định.

Ví dụ, nếu driver ghi thanh ghi địa chỉ bộ đệm trước rồi ghi bit START, thiết bị phải nhìn thấy địa chỉ mới trước khi nhận lệnh bắt đầu. Nếu thứ tự giao dịch không được bảo đảm, thiết bị có thể đọc địa chỉ cũ. Driver cần dùng API và memory barrier đúng theo nền tảng để bảo đảm thứ tự mà giao thức yêu cầu.

**Volatile không giải quyết mọi vấn đề đồng bộ MMIO.** Trong C, volatile chủ yếu yêu cầu trình biên dịch thực hiện các lần truy cập quan sát được theo quy tắc ngôn ngữ; nó không tự bảo đảm mọi thứ tự giữa CPU, cache, bus và thiết bị. Trong kernel, nên dùng các primitive I/O chuyên dụng của nền tảng thay vì tự tạo con trỏ volatile rồi giả định đã an toàn.

### Posted write và đọc xác nhận

Một số bus hoặc cầu nối có thể ghi nhận một thao tác ghi trước khi thiết bị đích thực sự xử lý nó. Đây là **posted write**. Nếu driver cần chắc chắn thao tác trước đã tới thiết bị trước khi tiếp tục, nền tảng có thể yêu cầu một thao tác đọc xác nhận (*readback*) hoặc barrier thích hợp. Quy tắc này phải theo tài liệu bus, CPU và driver framework; không phải mọi thiết bị đều cần cùng một mẫu.

## 8. Port I/O và MMIO trong bối cảnh bus

Địa chỉ CPU phát ra cần được định tuyến tới đúng đích. Bộ giải mã địa chỉ (*address decoder*) và cầu nối bus xác định giao dịch thuộc RAM hay vùng thiết bị. Với MMIO, một dải địa chỉ vật lý được dành cho thiết bị; với port-mapped I/O, giao dịch dùng miền địa chỉ I/O riêng.

Trên PCI/PCIe, thiết bị có thể khai báo các vùng tài nguyên thông qua Base Address Registers (BAR). BAR có thể mô tả vùng MMIO hoặc vùng I/O port tùy thiết bị và nền tảng. Hệ điều hành phân bổ vùng tài nguyên, tránh xung đột và cung cấp thông tin cho driver.

PCIe là một liên kết nối tiếp theo gói, không phải bus song song đơn giản theo nghĩa lịch sử. Tuy nhiên, khái niệm không gian địa chỉ và giao dịch đọc/ghi vẫn hữu ích để hiểu cách CPU và thiết bị trao đổi dữ liệu.

## 9. Ví dụ minh họa một bộ điều khiển

Giả sử bộ điều khiển giả định có bản đồ thanh ghi MMIO sau:

| Offset | Thanh ghi | Quyền | Ý nghĩa |
|---:|---|---|---|
| 0x00 | STATUS | Read | Bit 0: READY; bit 1: ERROR |
| 0x04 | CONTROL | Read/Write | Bit 0: START; bit 1: RESET |
| 0x08 | DATA | Read/Write | Dữ liệu gửi hoặc nhận |
| 0x0C | IRQ_STATUS | Read/Write theo W1C | Cờ sự kiện ngắt |

Địa chỉ vật lý cơ sở được cấp cho thiết bị là 0xF0000000. Thanh ghi CONTROL ở địa chỉ cơ sở cộng offset 0x04, tức 0xF0000004. Khi driver ghi START, thiết bị bắt đầu thao tác theo giao thức giả định.

~~~mermaid
sequenceDiagram
    participant D as Driver
    participant C as Controller
    participant P as Peripheral
    D->>C: Đọc STATUS
    C-->>D: READY = 1
    D->>C: Ghi DATA
    D->>C: Ghi CONTROL.START = 1
    C->>P: Thực hiện thao tác
    P-->>C: Hoàn tất
    C->>C: Đặt IRQ_STATUS
    C-->>D: Phát ngắt
    D->>C: Đọc trạng thái và xác nhận cờ
~~~

Đây chỉ là mô hình học tập. Một thiết bị thật có thể dùng FIFO, DMA descriptor, nhiều hàng đợi hoặc cơ chế xác nhận khác. Không thể suy ra bản đồ thanh ghi của phần cứng thật từ ví dụ này.

## 10. Liên hệ với DMA

Không phải mọi dữ liệu đều cần CPU đọc hoặc ghi từng byte qua thanh ghi. Với **Direct Memory Access (DMA)**, driver cấu hình thiết bị hoặc bộ điều khiển DMA để truyền một vùng dữ liệu giữa thiết bị và RAM. CPU có thể tiếp tục làm việc khác trong lúc truyền.

Một quy trình DMA khái quát:

1. Driver chuẩn bị buffer và mô tả vùng dữ liệu.
2. Hệ điều hành hoặc driver thiết lập ánh xạ DMA phù hợp để thiết bị truy cập bộ nhớ.
3. Driver ghi địa chỉ descriptor và lệnh bắt đầu vào các thanh ghi thiết bị.
4. Thiết bị truyền dữ liệu trực tiếp giữa thiết bị và RAM theo cơ chế DMA.
5. Khi hoàn tất, thiết bị cập nhật trạng thái hoặc phát ngắt.
6. Driver đồng bộ bộ nhớ và xử lý dữ liệu theo quy tắc DMA của nền tảng.

~~~mermaid
flowchart LR
    CPU["CPU / Driver"] -->|"Cấu hình descriptor và lệnh"| REG["Thanh ghi thiết bị"]
    REG --> DEV["Thiết bị"]
    DEV <-->|"DMA"| RAM["RAM"]
    DEV -->|"Hoàn tất / ngắt"| CPU
~~~

DMA giúp giảm công việc sao chép do CPU thực hiện, nhưng không loại bỏ nhu cầu đồng bộ cache và quyền truy cập. Trên hệ thống có cache không nhất quán với DMA, driver cần dùng API DMA để đồng bộ buffer trước và sau khi thiết bị truy cập. Không nên tự giả định địa chỉ ảo của CPU có thể dùng trực tiếp làm địa chỉ DMA; hệ thống có thể dùng địa chỉ bus hoặc IOVA qua IOMMU.

## 11. Các lỗi thường gặp khi truy cập thanh ghi

1. **Dùng sai mô hình địa chỉ:** dùng lệnh IN/OUT cho địa chỉ MMIO hoặc dereference địa chỉ bộ nhớ như thể nó là cổng I/O.
2. **Dùng sai độ rộng truy cập:** đọc 32 bit ở thanh ghi chỉ hỗ trợ 8 bit hoặc truy cập không đúng căn chỉnh.
3. **Bỏ qua tác dụng phụ:** đọc một thanh ghi read-to-clear hoặc ghi sai mẫu W1C làm mất cờ sự kiện.
4. **Không kiểm tra trạng thái:** gửi lệnh khi thiết bị chưa sẵn sàng hoặc chưa xử lý xong lệnh trước.
5. **Không bảo đảm thứ tự:** ghi lệnh START trước khi địa chỉ hoặc dữ liệu liên quan đã tới thiết bị.
6. **Dùng volatile thay cho API I/O:** cho rằng volatile tự bảo đảm cache coherence, memory ordering và thứ tự bus.
7. **Truy cập vùng không được cấp:** dùng địa chỉ MMIO đoán trước hoặc vùng tài nguyên không thuộc driver.
8. **Chờ vô hạn:** polling mà không có timeout hoặc đường xử lý lỗi.
9. **Bỏ qua đồng bộ DMA:** CPU và thiết bị cùng truy cập buffer nhưng driver không thực hiện đồng bộ theo yêu cầu nền tảng.

## 12. Cách tiếp cận khi đọc tài liệu thanh ghi thiết bị

Khi được giao một datasheet hoặc tài liệu lập trình thiết bị, hãy đi theo trình tự:

1. **Xác định mô hình giao tiếp:** thiết bị dùng port I/O, MMIO, PCI BAR, bus ngoại vi hay một giao diện khác.
2. **Đọc bản đồ tài nguyên:** tìm địa chỉ cơ sở, kích thước vùng và các offset thanh ghi.
3. **Đọc bảng bit:** xác định quyền đọc/ghi, ý nghĩa bit, giá trị reset và các tác dụng phụ như W1C hoặc read-to-clear.
4. **Xác định độ rộng và căn chỉnh:** biết thanh ghi hỗ trợ truy cập 8/16/32/64 bit và yêu cầu địa chỉ.
5. **Theo dõi trình tự thao tác:** xem thứ tự ghi lệnh, dữ liệu, xác nhận và xử lý ngắt.
6. **Kiểm tra thứ tự bộ nhớ:** xác định API đọc/ghi, barrier hoặc readback cần dùng.
7. **Xác định cơ chế truyền dữ liệu:** polling, interrupt hay DMA; kiểm tra timeout và đường xử lý lỗi.
8. **Đối chiếu với driver framework:** dùng API của hệ điều hành để ánh xạ, truy cập và giải phóng tài nguyên.

## 13. Ghi nhớ

Port-mapped I/O dùng không gian địa chỉ I/O riêng và lệnh truy cập chuyên biệt như IN/OUT trên x86. Memory-mapped I/O đặt thanh ghi thiết bị trong không gian địa chỉ bộ nhớ vật lý và cho phép CPU truy cập bằng load/store theo thuộc tính thiết bị. Trong cả hai mô hình, phần mềm cần hiểu bản đồ thanh ghi và giao thức của thiết bị.

Thanh ghi dữ liệu, trạng thái và điều khiển tạo thành giao diện cơ bản giữa driver với bộ điều khiển. Truy cập thanh ghi có thể có tác dụng phụ, yêu cầu độ rộng và thứ tự cụ thể. **MMIO không phải RAM**, và volatile không thay thế các API I/O cùng cơ chế barrier của nền tảng. Khi hiểu đúng không gian địa chỉ, quyền truy cập và trình tự giao dịch, người học có thể giải thích cách CPU điều khiển thiết bị và cách hệ điều hành tổ chức I/O an toàn.

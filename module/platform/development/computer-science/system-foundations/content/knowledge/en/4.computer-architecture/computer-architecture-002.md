# CPU, bộ nhớ, bộ điều khiển và thiết bị ngoại vi phối hợp ra sao

Trong module **Computer Science System Foundations**, kiến trúc máy tính giải thích cách các thành phần phần cứng phối hợp để thực thi chương trình. Một chương trình đang chạy không chỉ cần CPU. CPU phải lấy lệnh và dữ liệu từ hệ thống bộ nhớ; thiết bị ngoại vi phải trao đổi dữ liệu với bộ nhớ hoặc CPU; các bộ điều khiển phải điều phối hoạt động của thiết bị; và các đường kết nối phải đưa dữ liệu, địa chỉ cùng tín hiệu điều khiển đến đúng nơi.

Có thể hình dung máy tính như một hệ thống gồm bốn nhóm thành phần: **CPU** xử lý lệnh, **bộ nhớ** giữ chương trình và dữ liệu đang được sử dụng, **bộ điều khiển** quản lý việc truy cập và hoạt động của các thiết bị, còn **thiết bị ngoại vi** thực hiện nhập, xuất, lưu trữ hoặc truyền thông tin. Các thành phần này liên hệ qua bus hoặc những dạng liên kết và mạng kết nối bên trong máy tính.

Bài học tập trung giải thích vai trò từng thành phần và cách chúng phối hợp trong các tình huống như CPU đọc dữ liệu từ RAM, bàn phím gửi sự kiện, hoặc ổ SSD chuyển dữ liệu vào bộ nhớ bằng DMA.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô tả vai trò của CPU, bộ nhớ, bộ điều khiển và thiết bị ngoại vi.
- Giải thích chu trình lấy lệnh, giải mã và thực thi ở mức khái quát.
- Phân biệt thanh ghi, cache, RAM và bộ nhớ lưu trữ lâu dài.
- Trình bày vai trò của bộ điều khiển bộ nhớ và bộ điều khiển thiết bị.
- Phân biệt bus địa chỉ, bus dữ liệu và bus điều khiển trong mô hình kiến trúc cơ bản.
- Giải thích cách thiết bị trao đổi dữ liệu với CPU và RAM qua polling, ngắt và DMA.
- Mô tả một luồng nhập xuất hoàn chỉnh có sự tham gia của hệ điều hành và driver.

## 1. Bốn nhóm thành phần chính

### CPU: thực thi lệnh và điều phối xử lý

**CPU** (*Central Processing Unit*, bộ xử lý trung tâm) thực thi các lệnh máy của chương trình. CPU thực hiện phép toán số học và logic, so sánh, rẽ nhánh, tính địa chỉ, điều khiển luồng thực thi và phối hợp với các thành phần khác để đọc hoặc ghi dữ liệu.

Một CPU hiện đại có thể chứa nhiều lõi (*core*). Mỗi lõi có các đơn vị thực thi và tập thanh ghi riêng hoặc được tổ chức theo kiến trúc cụ thể; các lõi có thể chia sẻ một số mức cache và tài nguyên khác. CPU cũng thường chứa bộ quản lý bộ nhớ, bộ điều khiển bộ nhớ hoặc các giao tiếp tốc độ cao tùy thiết kế hệ thống.

Những thành phần logic cơ bản thường được dùng để mô tả một lõi CPU gồm:

- **Bộ điều khiển (Control Unit, CU):** giải mã lệnh và phát ra các tín hiệu điều khiển để điều phối hoạt động của các đơn vị trong CPU.
- **Đơn vị số học và logic (Arithmetic Logic Unit, ALU):** thực hiện phép toán số học, phép toán logic và các phép so sánh cơ bản.
- **Thanh ghi (register):** vùng lưu trữ rất nhỏ và nhanh bên trong CPU, dùng giữ toán hạng, địa chỉ, kết quả trung gian và trạng thái thực thi.
- **Đường dữ liệu (datapath):** các đơn vị và đường truyền nội bộ đưa dữ liệu giữa thanh ghi, ALU và những thành phần thực thi khác.

CPU không tự mình lưu toàn bộ chương trình và dữ liệu lâu dài. Nó liên tục lấy thông tin từ hệ thống bộ nhớ và trao đổi với các bộ điều khiển khi cần truy cập thiết bị.

### Bộ nhớ: giữ lệnh và dữ liệu

**Bộ nhớ** cung cấp nơi lưu chương trình và dữ liệu để CPU truy cập. Hệ thống máy tính có nhiều loại bộ nhớ với tốc độ, dung lượng, giá thành và mục đích khác nhau.

- **Thanh ghi** nằm trong lõi CPU, có độ trễ rất thấp và dung lượng nhỏ.
- **Cache** giữ bản sao của các lệnh hoặc dữ liệu được dùng gần đây để giảm số lần CPU phải truy cập RAM. Cache thường được tổ chức thành nhiều mức như L1, L2 và L3.
- **RAM** (*Random Access Memory*) giữ chương trình và dữ liệu đang hoạt động. RAM thường mất nội dung khi mất điện.
- **Bộ nhớ lưu trữ** như SSD và HDD giữ dữ liệu lâu dài hơn RAM, nhưng thường có độ trễ truy cập cao hơn nhiều so với thanh ghi, cache và RAM.

Các loại bộ nhớ tạo thành một **hệ thống phân cấp bộ nhớ** (*memory hierarchy*). CPU thường tìm dữ liệu ở thanh ghi và cache trước; khi cache không có dữ liệu cần thiết, phần cứng tiếp tục lấy dữ liệu từ cấp bộ nhớ thấp hơn, thường là RAM. Nếu dữ liệu chưa nằm trong RAM, hệ điều hành có thể cần đọc nó từ thiết bị lưu trữ.

### Bộ điều khiển: quản lý truy cập và hoạt động

**Bộ điều khiển** (*controller*) là phần cứng hoặc logic chuyên trách quản lý một thành phần hay một đường trao đổi dữ liệu. Ví dụ:

- **Bộ điều khiển bộ nhớ** (*memory controller*) xử lý yêu cầu đọc/ghi RAM, lập lịch truy cập và phát các lệnh cần thiết đến bộ nhớ DRAM.
- **Bộ điều khiển thiết bị** quản lý hoạt động của một thiết bị hoặc nhóm thiết bị, nhận lệnh, theo dõi trạng thái và trao đổi dữ liệu.
- **Bộ điều khiển lưu trữ** quản lý giao tiếp với thiết bị như SSD hoặc HDD; nhiều thiết bị hiện đại có bộ điều khiển riêng ở bên trong thiết bị.
- **Bộ điều khiển USB** hoặc các khối điều khiển I/O khác quản lý việc giao tiếp với thiết bị ngoại vi qua chuẩn tương ứng.

Bộ điều khiển có thể nằm trong CPU, chipset, SoC, thiết bị ngoại vi hoặc được phân chia qua nhiều thành phần. Vì vậy, không phải máy tính nào cũng có một chip riêng cho từng bộ điều khiển.

### Thiết bị ngoại vi: tương tác với thế giới bên ngoài

**Thiết bị ngoại vi** (*peripheral device*) là thiết bị cung cấp dữ liệu cho máy tính, nhận dữ liệu từ máy tính hoặc thực hiện một chức năng nhập xuất. Ví dụ gồm bàn phím, chuột, màn hình, máy in, card mạng, webcam, ổ SSD, cảm biến và thiết bị âm thanh.

Thiết bị ngoại vi có tốc độ và cách hoạt động rất khác nhau. CPU có thể thực hiện hàng tỷ thao tác mỗi giây, trong khi bàn phím chỉ phát sinh dữ liệu khi người dùng nhấn phím. Card mạng có thể nhận dữ liệu liên tục theo lưu lượng mạng, còn ổ lưu trữ chuyển dữ liệu theo từng yêu cầu đọc hoặc ghi. Bộ điều khiển giúp CPU làm việc với các thiết bị có đặc tính riêng mà không cần CPU trực tiếp quản lý từng tín hiệu điện ở mức thấp.

## 2. Chu trình lấy lệnh, giải mã và thực thi

Một chương trình đã được nạp vào bộ nhớ được CPU thực thi thông qua chu trình lệnh (*instruction cycle*). Mô hình nhập môn thường chia chu trình thành ba bước:

1. **Fetch (lấy lệnh):** CPU dùng bộ đếm chương trình (*Program Counter*, PC) để xác định địa chỉ lệnh kế tiếp, rồi lấy lệnh từ cache hoặc bộ nhớ.
2. **Decode (giải mã):** bộ điều khiển giải mã mã lệnh để xác định thao tác cần thực hiện, toán hạng và nguồn dữ liệu.
3. **Execute (thực thi):** các đơn vị thực thi thực hiện phép toán, tính địa chỉ, truy cập dữ liệu hoặc thay đổi luồng điều khiển.

Sau khi thực thi, CPU cập nhật trạng thái và tiếp tục với lệnh kế tiếp. Một số lệnh cần nhiều bước, chẳng hạn đọc dữ liệu từ bộ nhớ, thực hiện phép toán rồi ghi kết quả. CPU hiện đại còn dùng pipeline, thực thi ngoài thứ tự và nhiều kỹ thuật khác, nên nhiều phần của các lệnh khác nhau có thể hoạt động chồng lấp. Chu trình ba bước là mô hình khái niệm giúp hiểu vai trò của các thành phần, không phải lịch trình vi mô đầy đủ của mọi CPU.

Ví dụ, với một phép cộng hai giá trị đã có trong thanh ghi:

```text
Thanh ghi A ----+
                +----> ALU thực hiện phép cộng ----> Thanh ghi kết quả
Thanh ghi B ----+
```

Nếu một toán hạng chưa có trong thanh ghi, CPU cần nạp dữ liệu từ cache hoặc RAM trước. Việc nạp dữ liệu có thể mất nhiều chu kỳ hơn phép cộng trong ALU, vì vậy hệ thống phân cấp bộ nhớ có ảnh hưởng lớn đến hiệu năng chương trình.

## 3. CPU truy cập bộ nhớ như thế nào?

CPU cần một cách xác định vị trí dữ liệu và truyền nội dung cần đọc hoặc ghi. Trong mô hình kiến trúc cơ bản, giao tiếp giữa CPU, bộ nhớ và các thành phần khác thường được giải thích bằng ba nhóm tín hiệu:

| Nhóm | Chức năng | Ví dụ |
|---|---|---|
| Bus địa chỉ (*address bus*) | Chỉ ra vị trí hoặc thiết bị mà thao tác hướng tới | Địa chỉ ô nhớ cần đọc |
| Bus dữ liệu (*data bus*) | Mang dữ liệu giữa các thành phần | Giá trị đọc từ RAM hoặc dữ liệu CPU cần ghi |
| Bus điều khiển (*control bus*) | Mang tín hiệu điều khiển và trạng thái thao tác | Đọc/ghi, xác nhận, yêu cầu hoặc ngắt |

Khi CPU đọc một vị trí nhớ, nó phát ra yêu cầu với địa chỉ cần truy cập và tín hiệu đọc. Bộ điều khiển bộ nhớ tiếp nhận yêu cầu, điều phối thao tác với DRAM nếu cần, rồi dữ liệu được trả về CPU. Khi ghi, CPU cung cấp địa chỉ, dữ liệu và tín hiệu ghi tương ứng.

Trong máy tính hiện đại, không phải lúc nào cũng có ba bó dây bus dùng chung theo đúng mô hình đơn giản này. Nhiều hệ thống sử dụng liên kết điểm-điểm, mạng kết nối chuyển mạch hoặc fabric nội bộ. Tuy nhiên, việc phân biệt **địa chỉ**, **dữ liệu** và **điều khiển** vẫn hữu ích để hiểu thông tin nào cần được trao đổi.

### Bộ điều khiển bộ nhớ

Bộ điều khiển bộ nhớ (*memory controller*) là cầu nối logic giữa yêu cầu truy cập bộ nhớ từ CPU hoặc thiết bị DMA với các mô-đun RAM. Nó chuyển yêu cầu thành các thao tác phù hợp với công nghệ bộ nhớ, điều phối thời điểm truy cập và quản lý một số đặc tính như hàng nhớ, làm mới DRAM và tranh chấp giữa nhiều nguồn truy cập.

Trong nhiều CPU hiện đại, bộ điều khiển RAM được tích hợp ngay trong CPU hoặc SoC. Điều này giúp giảm độ trễ và tăng khả năng phối hợp giữa lõi xử lý với bộ nhớ. Một số hệ thống vẫn có các thành phần điều khiển hoặc mở rộng khác trong chipset.

### MMU không phải memory controller

Hai thành phần dễ bị nhầm lẫn là **MMU** và **memory controller**:

- **Memory Management Unit (MMU)** hỗ trợ dịch địa chỉ ảo mà chương trình sử dụng sang địa chỉ vật lý, đồng thời thực thi các quyền truy cập bộ nhớ theo cơ chế của kiến trúc.
- **Memory controller** xử lý các yêu cầu truy cập bộ nhớ vật lý và điều khiển giao tiếp với RAM.

Ví dụ, một lệnh của chương trình truy cập địa chỉ ảo. MMU và các cấu trúc dịch địa chỉ xác định địa chỉ vật lý tương ứng. Sau đó, yêu cầu truy cập có thể đi qua cache; nếu cần truy cập RAM, bộ điều khiển bộ nhớ sẽ điều phối thao tác với DRAM.

## 4. Liên kết nội bộ và bus kết nối

CPU, RAM và bộ điều khiển cần các đường kết nối để trao đổi dữ liệu. **Bus** là thuật ngữ thường dùng cho một tập đường truyền và quy tắc giao tiếp giữa các thành phần. Trong các mô hình cổ điển, nhiều thành phần có thể dùng chung một bus. Trong máy tính hiện đại, kết nối nội bộ thường kết hợp nhiều loại liên kết và cấu trúc chuyển mạch để đáp ứng băng thông và khả năng mở rộng.

Một sơ đồ khái quát có thể biểu diễn như sau:

```mermaid
flowchart TB
    CPU[CPU: lõi xử lý và cache] <-->|Yêu cầu / dữ liệu| MC[Bộ điều khiển bộ nhớ]
    MC <-->|Đọc / ghi| RAM[RAM]
    CPU <-->|Liên kết I/O| IO[Bộ điều khiển I/O / chipset]
    IO <-->|PCIe, USB hoặc liên kết phù hợp| DEV[Thiết bị ngoại vi]
    DEV -.->|DMA khi được hỗ trợ| RAM
```

Sơ đồ là mô hình chức năng. Trong một máy cụ thể, bộ điều khiển bộ nhớ có thể nằm trong CPU, bộ điều khiển I/O có thể phân tán trong SoC hoặc chipset, và thiết bị có thể kết nối qua nhiều tầng switch hoặc bridge.

Một số công nghệ kết nối phổ biến:

- **PCI Express (PCIe):** liên kết tốc độ cao thường dùng cho card đồ họa, card mạng, bộ điều khiển và SSD NVMe.
- **USB:** chuẩn kết nối phổ biến cho bàn phím, chuột, webcam, thiết bị lưu trữ ngoài và nhiều loại ngoại vi khác.
- **SATA:** giao tiếp thường gặp ở ổ lưu trữ SATA.
- **DDR memory interface:** giao tiếp giữa bộ điều khiển bộ nhớ và DRAM.
- **Interconnect nội bộ SoC:** kết nối CPU, GPU, bộ điều khiển bộ nhớ và các khối chức năng trong một chip hệ thống.

Mỗi công nghệ quy định cách thiết bị gửi dữ liệu, nhận dữ liệu, trao đổi trạng thái và phối hợp quyền sử dụng liên kết. Chuẩn giao tiếp giúp các thành phần tương thích ở mức tín hiệu và giao thức.

## 5. Bộ điều khiển thiết bị và thanh ghi điều khiển

CPU thường giao tiếp với bộ điều khiển thiết bị thông qua một tập thanh ghi hoặc hàng đợi lệnh. Những thanh ghi này có thể chứa:

- **Thanh ghi điều khiển:** CPU ghi lệnh hoặc cấu hình để yêu cầu thiết bị thực hiện công việc.
- **Thanh ghi trạng thái:** thiết bị hoặc bộ điều khiển cập nhật để báo sẵn sàng, đang bận, hoàn tất hoặc gặp lỗi.
- **Thanh ghi dữ liệu:** chứa dữ liệu hoặc thông tin liên quan đến thao tác I/O.
- **Thanh ghi địa chỉ/bộ đệm:** xác định vùng nhớ hoặc bộ đệm liên quan đến thao tác, tùy thiết kế thiết bị.

Ví dụ, driver có thể ghi lệnh đọc vào hàng đợi của bộ điều khiển SSD, sau đó thông báo cho bộ điều khiển biết có lệnh mới. Bộ điều khiển thực hiện yêu cầu và cập nhật trạng thái khi hoàn tất.

### Memory-mapped I/O

Với **memory-mapped I/O (MMIO)**, một vùng địa chỉ vật lý được dành cho các thanh ghi hoặc vùng bộ nhớ của thiết bị. CPU dùng các thao tác đọc/ghi địa chỉ để truy cập chúng. Vùng MMIO không phải RAM thông thường: thao tác đọc hoặc ghi có thể kích hoạt hành động phần cứng hoặc trả về trạng thái thiết bị.

Ví dụ, driver đọc thanh ghi trạng thái để biết thiết bị đã hoàn tất hay chưa, hoặc ghi vào thanh ghi điều khiển để bắt đầu thao tác. Các truy cập MMIO cần tuân thủ quy tắc về thứ tự, kích thước truy cập và bộ nhớ đệm do kiến trúc cùng thiết bị quy định. Driver thường dựa vào API của hệ điều hành thay vì tự ý đọc/ghi địa chỉ vật lý.

Một số kiến trúc còn hỗ trợ **port-mapped I/O**, nơi thiết bị có không gian địa chỉ I/O riêng và CPU sử dụng lệnh chuyên biệt để truy cập. Cách triển khai phụ thuộc kiến trúc bộ xử lý và nền tảng.

## 6. Ba cách phối hợp I/O: polling, ngắt và DMA

CPU và thiết bị có tốc độ, nhịp hoạt động khác nhau. Hệ thống cần cơ chế để biết khi nào thiết bị sẵn sàng, nhận dữ liệu hoặc hoàn thành công việc. Ba kỹ thuật cơ bản là polling, interrupt và DMA.

### Polling: CPU chủ động kiểm tra

**Polling** là cách CPU hoặc driver đọc thanh ghi trạng thái theo chu kỳ để kiểm tra thiết bị đã sẵn sàng hay chưa.

```text
CPU/driver                    Bộ điều khiển thiết bị
    |                                  |
    |------ đọc trạng thái ----------->|
    |<----- đang bận ------------------|
    |                                  |
    |------ đọc trạng thái ----------->|
    |<----- đã hoàn tất ---------------|
    |                                  |
    +------ xử lý kết quả               |
```

Polling có thể đơn giản và hiệu quả khi thiết bị phản hồi rất nhanh hoặc khi hệ thống cần kiểm soát chặt thời điểm kiểm tra. Tuy nhiên, nếu kiểm tra quá thường xuyên, CPU tiêu tốn chu kỳ để hỏi trạng thái dù chưa có việc cần xử lý. Nếu kiểm tra quá thưa, hệ thống có thể phát hiện sự kiện chậm.

### Interrupt: thiết bị báo sự kiện

**Ngắt** (*interrupt*) cho phép thiết bị hoặc bộ điều khiển thông báo cho CPU khi có sự kiện cần xử lý, chẳng hạn thao tác I/O hoàn tất hoặc có dữ liệu mới. CPU tạm dừng luồng thực thi hiện tại tại một điểm kiến trúc phù hợp, lưu trạng thái cần thiết và chuyển đến trình xử lý ngắt (*interrupt handler*). Sau khi xử lý phần cần thiết, CPU có thể tiếp tục công việc trước đó.

```text
Thiết bị / controller            CPU
        |                         |
        |--- phát interrupt ----->|
        |                         | lưu trạng thái cần thiết
        |                         | chạy interrupt handler
        |                         | xác nhận / xử lý sự kiện
        |                         | tiếp tục luồng trước đó
```

Ngắt giúp CPU không phải liên tục hỏi thiết bị. Tuy nhiên, ngắt cũng có chi phí: CPU phải chuyển ngữ cảnh xử lý, chạy handler và có thể cần trì hoãn hoặc gom nhiều sự kiện để tránh quá tải. Một số thiết bị sử dụng ngắt theo thông điệp như MSI/MSI-X thay vì chỉ dùng đường tín hiệu ngắt vật lý riêng.

### DMA: thiết bị trao đổi dữ liệu trực tiếp với bộ nhớ

**Direct Memory Access (DMA)** cho phép bộ điều khiển hoặc thiết bị có khả năng DMA chuyển dữ liệu giữa thiết bị và RAM mà không cần CPU sao chép từng byte hoặc từng từ dữ liệu. CPU vẫn tham gia thiết lập thao tác, nhưng phần truyền dữ liệu lớn có thể được phần cứng thực hiện độc lập.

Một chu trình DMA điển hình:

1. Driver chuẩn bị bộ đệm trong RAM và kiểm tra các yêu cầu của nền tảng.
2. CPU/driver cấu hình địa chỉ bộ đệm, chiều truyền, kích thước và các tham số cho thiết bị hoặc bộ điều khiển DMA.
3. Thiết bị thực hiện truyền dữ liệu giữa thiết bị và bộ nhớ.
4. Khi hoàn tất hoặc gặp lỗi, thiết bị báo trạng thái, thường thông qua interrupt.
5. Driver xác nhận kết quả và chuyển dữ liệu đến phần còn lại của hệ điều hành hoặc ứng dụng.

DMA giảm công việc sao chép trực tiếp của CPU và có thể tăng thông lượng I/O. Tuy nhiên, DMA không có nghĩa CPU hoàn toàn không tham gia. CPU vẫn thiết lập yêu cầu, quản lý bộ đệm, xử lý hoàn tất và bảo đảm quyền truy cập dữ liệu phù hợp.

Với hệ thống có cache, nền tảng cần bảo đảm tính nhất quán giữa dữ liệu DMA và cache CPU. Một số hệ thống có DMA coherent, nơi phần cứng duy trì tính nhất quán; hệ thống khác cần driver hoặc API DMA thực hiện thao tác đồng bộ cache. Driver cũng phải dùng địa chỉ DMA phù hợp: địa chỉ mà thiết bị nhìn thấy có thể khác địa chỉ ảo của CPU, đặc biệt khi có IOMMU.

### So sánh ba kỹ thuật

| Kỹ thuật | Ai chủ động phát hiện hoàn tất? | Ưu điểm | Chi phí hoặc hạn chế |
|---|---|---|---|
| Polling | CPU/driver kiểm tra trạng thái | Đơn giản, kiểm soát được thời điểm kiểm tra | Có thể tiêu tốn CPU hoặc phát hiện chậm |
| Interrupt | Thiết bị/controller báo cho CPU | CPU có thể làm việc khác trong lúc chờ | Có chi phí xử lý ngắt và nguy cơ quá nhiều ngắt |
| DMA | Phần cứng chuyển dữ liệu; CPU xử lý thiết lập và hoàn tất | Hiệu quả với khối dữ liệu lớn | Cần quản lý bộ đệm, địa chỉ DMA và tính nhất quán cache |

Các kỹ thuật có thể kết hợp. Ví dụ, card mạng dùng DMA để đưa gói vào RAM và dùng interrupt để báo có dữ liệu; khi tải cao, driver có thể chuyển sang cơ chế polling hoặc gom nhiều gói để giảm số lần ngắt.

## 7. Vai trò của hệ điều hành và driver

Phần cứng cung cấp khả năng đọc, ghi và điều khiển thiết bị, nhưng ứng dụng thường không thao tác trực tiếp với thanh ghi thiết bị. Hệ điều hành cung cấp lớp trừu tượng và quyền truy cập có kiểm soát.

**Driver thiết bị** (*device driver*) là phần mềm trong hệ điều hành biết cách giao tiếp với một loại thiết bị hoặc bộ điều khiển cụ thể. Driver chuyển yêu cầu ở mức hệ điều hành thành lệnh và thao tác phù hợp với phần cứng, đồng thời xử lý trạng thái, ngắt, lỗi và hoàn tất I/O.

Một luồng I/O đơn giản có thể diễn ra như sau:

```mermaid
flowchart TD
    APP[Ứng dụng] --> SYS[System call / API I/O]
    SYS --> OS[Nhân hệ điều hành]
    OS --> DRV[Driver thiết bị]
    DRV --> CTRL[Bộ điều khiển thiết bị]
    CTRL <--> DEV[Thiết bị ngoại vi]
    CTRL <-->|DMA / dữ liệu| RAM[RAM]
    CTRL -->|Interrupt / trạng thái hoàn tất| DRV
    DRV --> OS
    OS --> APP
```

Ví dụ khi ứng dụng đọc tệp từ SSD, ứng dụng gọi API đọc tệp. Hệ điều hành kiểm tra quyền truy cập, tìm thông tin tệp và chuyển yêu cầu đến driver lưu trữ. Driver gửi lệnh đến bộ điều khiển SSD. Bộ điều khiển lấy dữ liệu từ bộ nhớ flash và có thể dùng DMA để ghi dữ liệu vào RAM. Khi thao tác hoàn tất, thiết bị báo trạng thái; hệ điều hành cập nhật trạng thái I/O và đánh thức tiến trình đang chờ. Ứng dụng sau đó tiếp tục xử lý dữ liệu.

Luồng thực tế có thể phức tạp hơn vì có cache của hệ điều hành, hàng đợi I/O, nhiều lớp driver, bộ đệm và cơ chế bất đồng bộ. Tuy vậy, ví dụ cho thấy CPU không cần trực tiếp điều khiển từng thao tác điện tử bên trong SSD.

## 8. Ví dụ: từ một lần nhấn phím đến ứng dụng

Khi người dùng nhấn một phím trên bàn phím USB, một chuỗi hoạt động khái quát có thể diễn ra:

1. Mạch trong bàn phím phát hiện thay đổi ở ma trận phím và tạo dữ liệu đầu vào.
2. Bộ điều khiển USB của bàn phím đóng gói dữ liệu theo giao thức thiết bị.
3. Bộ điều khiển USB của máy tính trao đổi dữ liệu với bàn phím qua liên kết USB.
4. Host controller cập nhật vùng dữ liệu hoặc trạng thái theo cơ chế của nó và báo sự kiện cho CPU theo cách hệ thống hỗ trợ.
5. Driver USB và driver thiết bị nhập xử lý dữ liệu, chuyển thành sự kiện phím ở mức hệ điều hành.
6. Hệ điều hành gửi sự kiện đến ứng dụng đang nhận tiêu điểm nhập liệu.
7. Ứng dụng xử lý sự kiện, chẳng hạn hiển thị ký tự trong ô văn bản.

Sơ đồ luồng:

```mermaid
flowchart LR
    KEY[Bàn phím] --> USB[Liên kết USB]
    USB --> HC[Bộ điều khiển USB]
    HC -->|Ngắt / dữ liệu| CPU[CPU]
    CPU --> DRV[Driver và hệ điều hành]
    DRV --> APP[Ứng dụng]
```

Chi tiết giao thức và cách host controller lập lịch truyền phụ thuộc loại USB và thiết bị. Điểm cần hiểu là dữ liệu từ ngoại vi đi qua bộ điều khiển và driver trước khi trở thành sự kiện mà ứng dụng sử dụng.

## 9. Vì sao các thành phần cần phối hợp?

Không thành phần nào có thể một mình thực hiện toàn bộ công việc của máy tính:

- CPU xử lý lệnh nhưng cần bộ nhớ cung cấp lệnh và dữ liệu.
- RAM giữ dữ liệu đang hoạt động nhưng cần CPU hoặc thiết bị đọc/ghi.
- Bộ điều khiển bộ nhớ điều phối truy cập DRAM và giải quyết nhiều yêu cầu cạnh tranh.
- Bộ điều khiển thiết bị che giấu chi tiết giao tiếp và quản lý trạng thái ngoại vi.
- Thiết bị ngoại vi tạo hoặc tiêu thụ dữ liệu nhưng cần liên kết và phần mềm hệ thống để trao đổi với ứng dụng.
- Hệ điều hành và driver phân phối quyền truy cập, xếp hàng yêu cầu và xử lý lỗi.

Hiệu năng toàn hệ thống thường bị giới hạn bởi thành phần chậm hoặc đang tranh chấp. CPU nhanh hơn không giúp nhiều nếu chương trình liên tục chờ RAM hoặc thiết bị lưu trữ. Một SSD nhanh cũng không phát huy hết khả năng nếu bus, bộ điều khiển, driver hoặc đường truyền bị giới hạn. Ngược lại, DMA, cache, hàng đợi I/O và liên kết tốc độ cao giúp các thành phần làm việc chồng lấp, giảm thời gian CPU phải chờ.

## 10. Những nhầm lẫn thường gặp

**Cho rằng CPU trực tiếp điều khiển mọi thiết bị.** CPU gửi yêu cầu thông qua bộ điều khiển và driver. Bộ điều khiển xử lý chi tiết giao tiếp với thiết bị.

**Coi RAM và SSD là cùng một loại bộ nhớ.** RAM là bộ nhớ làm việc có độ trễ thấp và thường mất dữ liệu khi mất điện; SSD là thiết bị lưu trữ lâu dài với cơ chế truy cập và đặc tính khác.

**Nhầm MMU với bộ điều khiển bộ nhớ.** MMU hỗ trợ dịch và kiểm soát địa chỉ bộ nhớ; memory controller điều phối truy cập vật lý đến RAM.

**Cho rằng bus chỉ có một đường dây duy nhất.** Bus là mô hình khái niệm cho đường truyền và quy tắc giao tiếp. Máy hiện đại có thể dùng nhiều liên kết điểm-điểm, switch và fabric.

**Cho rằng DMA không cần CPU.** CPU/driver vẫn thiết lập thao tác, chuẩn bị bộ đệm và xử lý kết quả; DMA giúp phần cứng chuyển dữ liệu mà không cần CPU sao chép từng phần.

**Cho rằng interrupt là một tiến trình hoặc luồng riêng.** Interrupt là cơ chế báo sự kiện cho CPU. Hệ điều hành có thể xử lý một phần công việc trong ngữ cảnh ngắt rồi hoãn phần còn lại sang cơ chế xử lý khác.

**Cho rằng thiết bị luôn có một chip controller tách rời.** Bộ điều khiển có thể được tích hợp trong CPU, SoC, chipset hoặc chính thiết bị.

## 11. Quy trình phân tích một hoạt động của máy tính

Khi phân tích một hoạt động phần cứng, hãy lần theo các câu hỏi sau:

1. **Ai tạo yêu cầu?** Ứng dụng, CPU, hệ điều hành hay một thiết bị khác?
2. **Dữ liệu đang ở đâu?** Trong thanh ghi, cache, RAM hay thiết bị lưu trữ?
3. **Thành phần nào xử lý?** CPU, bộ điều khiển bộ nhớ, bộ điều khiển I/O hay chính thiết bị?
4. **Dữ liệu đi qua đâu?** Qua bus, PCIe, USB, giao tiếp bộ nhớ hay liên kết nội bộ nào?
5. **Cơ chế hoàn tất là gì?** Polling, interrupt, DMA hay sự kết hợp?
6. **Phần mềm nào tiếp nhận kết quả?** Driver, nhân hệ điều hành và ứng dụng phối hợp ra sao?
7. **Nút thắt có thể nằm ở đâu?** CPU, cache, RAM, liên kết, bộ điều khiển, thiết bị hoặc hàng đợi I/O?

Phân tích theo luồng dữ liệu và luồng điều khiển giúp tránh quy mọi vấn đề hiệu năng cho CPU. Nó cũng tạo nền tảng để tìm hiểu sâu hơn về phân cấp bộ nhớ, thiết bị nhập xuất, hệ điều hành và kiến trúc hệ thống.

## Ghi nhớ

CPU thực thi lệnh và điều phối xử lý; bộ nhớ cung cấp lệnh và dữ liệu; bộ điều khiển quản lý truy cập RAM hoặc hoạt động thiết bị; thiết bị ngoại vi thực hiện nhập, xuất, lưu trữ và giao tiếp. Các thành phần trao đổi địa chỉ, dữ liệu và tín hiệu điều khiển qua bus hoặc liên kết nội bộ. Khi làm I/O, CPU có thể kiểm tra trạng thái bằng polling, nhận thông báo bằng interrupt hoặc giao việc chuyển dữ liệu cho phần cứng bằng DMA. Hệ điều hành và driver kết nối yêu cầu của ứng dụng với cơ chế phần cứng. Hiểu rõ luồng dữ liệu và luồng điều khiển giúp giải thích cách máy tính hoạt động cũng như xác định vị trí gây nghẽn hoặc lỗi.

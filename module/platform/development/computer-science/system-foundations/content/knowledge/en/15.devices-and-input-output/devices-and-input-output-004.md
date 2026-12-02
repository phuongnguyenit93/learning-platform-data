# DMA và truyền dữ liệu giữa thiết bị với bộ nhớ

Khi một chương trình đọc dữ liệu từ ổ đĩa, nhận gói tin mạng hoặc thu âm thanh, dữ liệu phải được chuyển từ thiết bị vào bộ nhớ để CPU và ứng dụng sử dụng. Nếu CPU phải tự đọc hoặc ghi từng đơn vị dữ liệu, nó sẽ tiêu tốn nhiều chu kỳ cho công việc vận chuyển thay vì xử lý nội dung. **Direct Memory Access (DMA)** cho phép bộ điều khiển thiết bị hoặc bộ điều khiển DMA chuyển dữ liệu trực tiếp giữa thiết bị và bộ nhớ mà CPU không cần tham gia vào từng lần truyền.

DMA không loại bỏ vai trò của CPU. CPU vẫn chuẩn bị bộ đệm, mô tả yêu cầu, cấu hình thiết bị và xử lý kết quả khi truyền hoàn tất. Điểm thay đổi là phần cứng thực hiện phần lớn thao tác di chuyển dữ liệu. Nhờ đó, DMA đặc biệt hữu ích với truyền dữ liệu khối lượng lớn hoặc luồng dữ liệu liên tục như lưu trữ, mạng, âm thanh và video.

Bài học này giải thích nguyên lý DMA, trình tự phối hợp giữa CPU, thiết bị và bộ nhớ, các kiểu truyền, descriptor và scatter-gather, vấn đề cache coherence, IOMMU, quyền sở hữu bộ đệm và những lỗi cần tránh khi lập trình thiết bị.

## 1. Vì sao cần DMA?

CPU có thể giao tiếp với thiết bị bằng cách đọc hoặc ghi các thanh ghi điều khiển và dữ liệu của thiết bị. Với một lượng dữ liệu nhỏ, cách này có thể đủ đơn giản. Nhưng nếu mỗi byte hoặc mỗi từ dữ liệu đều cần một thao tác của CPU, chi phí xử lý sẽ tăng nhanh.

Ví dụ, một thiết bị mạng nhận frame Ethernet dài 1.500 byte. Nếu CPU phải đọc từng từ từ thanh ghi dữ liệu của thiết bị rồi ghi vào RAM, nó phải thực hiện nhiều lần đọc/ghi và điều khiển vòng lặp. Trong thời gian đó, CPU khó dành toàn bộ năng lực cho các công việc khác.

DMA cho phép thiết bị hoặc bộ điều khiển DMA:

- Đọc dữ liệu từ RAM và gửi đến thiết bị.
- Nhận dữ liệu từ thiết bị rồi ghi vào RAM.
- Chuyển một khối dữ liệu mà không cần CPU xử lý từng byte.
- Thông báo cho CPU khi hoàn tất, khi có lỗi hoặc khi cần xử lý thêm.

DMA thường cải thiện thông lượng và giảm số thao tác CPU cho mỗi byte dữ liệu. Tuy nhiên, nó vẫn tiêu thụ băng thông bộ nhớ, tài nguyên bus/interconnect và có chi phí thiết lập. Với dữ liệu rất nhỏ, chi phí khởi tạo DMA đôi khi lớn hơn lợi ích.

## 2. DMA là gì?

**Direct Memory Access (DMA)** là cơ chế cho phép một tác nhân phần cứng chuyển dữ liệu giữa thiết bị vào/ra và bộ nhớ hệ thống mà CPU không phải thực hiện từng thao tác đọc/ghi dữ liệu.

Tác nhân thực hiện DMA có thể là:

- Bộ điều khiển DMA dùng chung trên hệ thống.
- Bộ điều khiển DMA tích hợp trong thiết bị, chẳng hạn card mạng hoặc bộ điều khiển lưu trữ.
- Một thiết bị có khả năng làm bus master, tức có thể chủ động phát giao dịch đọc/ghi trên bus hoặc interconnect.

CPU thường lập trình các thanh ghi hoặc vùng cấu hình của bộ điều khiển để cung cấp:

- Địa chỉ bộ nhớ dùng làm nguồn hoặc đích.
- Địa chỉ hoặc kênh thiết bị.
- Chiều truyền dữ liệu.
- Số byte hoặc số đơn vị cần truyền.
- Các tùy chọn như ngắt khi hoàn tất, chế độ lặp hoặc danh sách descriptor.

Sau khi nhận cấu hình hợp lệ, phần cứng thực hiện truyền dữ liệu. Khi kết thúc, nó có thể cập nhật trạng thái và phát ngắt để CPU xử lý.

### DMA không có nghĩa là CPU hoàn toàn không tham gia

Một giao dịch DMA thường vẫn cần CPU ở các bước:

1. Cấp phát hoặc chuẩn bị vùng đệm.
2. Chuyển địa chỉ bộ nhớ sang dạng địa chỉ thiết bị có thể truy cập.
3. Cấu hình bộ điều khiển hoặc điền descriptor.
4. Bàn giao quyền sử dụng vùng đệm cho thiết bị.
5. Chờ hoặc nhận thông báo hoàn tất.
6. Kiểm tra trạng thái, xử lý lỗi và bàn giao dữ liệu cho ứng dụng.

CPU không phải sao chép từng byte, nhưng vẫn điều phối vòng đời của giao dịch.

## 3. So sánh Programmed I/O, Interrupt-driven I/O và DMA

Ba cách tổ chức vào/ra thường được giới thiệu:

| Cơ chế | Cách chuyển dữ liệu | Vai trò CPU | Trường hợp phù hợp |
|---|---|---|---|
| Programmed I/O (PIO) | CPU đọc/ghi dữ liệu qua thanh ghi thiết bị | Tham gia trực tiếp vào từng lần chuyển | Dữ liệu nhỏ, thiết bị đơn giản |
| Interrupt-driven I/O | CPU khởi động thao tác; thiết bị phát ngắt khi cần phục vụ hoặc hoàn tất | Xử lý từng sự kiện/ngắt và có thể chuyển dữ liệu trong handler | Thiết bị có lưu lượng vừa phải hoặc thao tác theo sự kiện |
| DMA | Phần cứng chuyển cả khối dữ liệu giữa thiết bị và RAM | Thiết lập giao dịch và xử lý kết quả | Truyền dữ liệu lớn hoặc liên tục |

Interrupt-driven I/O và DMA không loại trừ nhau. Một thiết bị có thể dùng DMA để chuyển dữ liệu, rồi phát interrupt để báo rằng descriptor hoặc một khối dữ liệu đã hoàn tất. Ngắt là cơ chế thông báo; DMA là cơ chế di chuyển dữ liệu.

### Ví dụ với một khối dữ liệu

Giả sử ứng dụng cần đọc 64 KiB từ thiết bị lưu trữ:

- Với PIO, CPU liên tục đọc dữ liệu từ giao diện thiết bị và ghi vào RAM.
- Với interrupt-driven I/O kiểu đơn giản, thiết bị có thể báo sẵn sàng theo từng phần; CPU xử lý ngắt và chuyển dữ liệu.
- Với DMA, CPU cung cấp địa chỉ vùng đệm và độ dài 64 KiB; bộ điều khiển chuyển dữ liệu vào RAM rồi báo hoàn tất.

Các thiết bị hiện đại thường kết hợp hàng đợi yêu cầu, DMA và ngắt để xử lý nhiều giao dịch đồng thời.

## 4. Luồng hoạt động DMA cơ bản

Xét thiết bị nhận dữ liệu và cần ghi dữ liệu vào RAM:

    CPU                 Bộ điều khiển DMA/thiết bị              RAM
     |                              |                            |
     |-- cấp phát buffer ---------->|                            |
     |-- địa chỉ, chiều, độ dài --->|                            |
     |-- ra lệnh bắt đầu ---------->|                            |
     |                              |<------ ghi dữ liệu --------|
     |                              |<------ ghi dữ liệu --------|
     |                              |<------ ghi dữ liệu --------|
     |<--------- interrupt --------|                            |
     |-- kiểm tra trạng thái ------>|                            |
     |-- xử lý dữ liệu trong buffer                            |

Trình tự khái quát:

1. **Chuẩn bị bộ đệm:** hệ điều hành hoặc driver chọn vùng RAM đủ kích thước và đáp ứng yêu cầu thiết bị.
2. **Chuẩn bị địa chỉ DMA:** driver dùng API của nền tảng để lấy địa chỉ mà thiết bị được phép sử dụng.
3. **Cấu hình giao dịch:** ghi địa chỉ, độ dài, chiều truyền và các cờ điều khiển vào thanh ghi hoặc descriptor.
4. **Bàn giao cho thiết bị:** driver thông báo descriptor đã sẵn sàng, thường bằng cách ghi thanh ghi doorbell hoặc cập nhật chỉ số hàng đợi.
5. **Truyền dữ liệu:** phần cứng đọc/ghi RAM qua bus hoặc interconnect.
6. **Hoàn tất:** thiết bị cập nhật descriptor hoặc thanh ghi trạng thái và có thể phát ngắt.
7. **Thu hồi bộ đệm:** driver xác nhận hoàn tất, đồng bộ cache nếu cần, rồi chuyển dữ liệu cho lớp phần mềm tiếp theo hoặc tái sử dụng vùng đệm.

Chi tiết chính xác phụ thuộc kiến trúc bus, thiết bị, hệ điều hành và driver. Không phải mọi hệ thống đều có một bộ điều khiển DMA trung tâm riêng; nhiều thiết bị tự thực hiện bus mastering.

### Cách DMA chia sẻ bus hoặc interconnect

Khi CPU và thiết bị cùng cần truy cập bộ nhớ, hệ thống phải phân xử quyền sử dụng bus hoặc interconnect. Một số bộ điều khiển DMA cổ điển cung cấp các chế độ truyền như:

- **Burst mode:** DMA giành quyền truy cập bus rồi truyền liên tiếp một khối dữ liệu. Cách này có thông lượng tốt cho DMA nhưng CPU hoặc tác nhân khác có thể phải chờ bus trong khoảng truyền.
- **Cycle stealing:** DMA lấy từng chu kỳ bus hoặc từng lượt truy cập xen giữa hoạt động của CPU. CPU vẫn có thể chạy nhưng bị giảm cơ hội truy cập bộ nhớ.
- **Transparent mode:** DMA chỉ dùng bus khi CPU không cần đến bus theo điều kiện của bộ điều khiển. Cách này giảm ảnh hưởng đến CPU nhưng tốc độ truyền có thể không đều.
- **Demand mode:** thiết bị giữ yêu cầu DMA ở trạng thái kích hoạt; bộ điều khiển tiếp tục truyền khi còn yêu cầu và dừng khi thiết bị ngừng yêu cầu hoặc giao dịch kết thúc.

Đây là các thuật ngữ thường gặp trong mô hình bộ điều khiển DMA truyền thống. Hệ thống bus/interconnect hiện đại có thể dùng nhiều hàng đợi, ưu tiên, bộ phân xử và cơ chế truyền riêng, nên không phải thiết bị nào cũng công khai đúng các chế độ trên.

## 5. Hai chiều truyền dữ liệu

Chiều DMA được xác định theo góc nhìn của thiết bị hoặc API DMA. Cần đọc đúng quy ước của API đang dùng vì tên gọi có thể gây nhầm lẫn.

### 5.1. Thiết bị ghi vào bộ nhớ (Device-to-Memory)

Ví dụ: card mạng nhận gói tin và ghi payload vào RAM; bộ điều khiển lưu trữ đọc sector từ thiết bị rồi đưa dữ liệu vào bộ đệm.

    Thiết bị  ───── DMA write ─────>  RAM

CPU chuẩn bị vùng đệm và bàn giao cho thiết bị. Sau khi thiết bị ghi xong, driver xác nhận dữ liệu đã sẵn sàng rồi mới cho phần mềm đọc.

### 5.2. Bộ nhớ gửi đến thiết bị (Memory-to-Device)

Ví dụ: card mạng gửi một gói tin, bộ điều khiển âm thanh phát mẫu âm thanh hoặc bộ điều khiển lưu trữ ghi dữ liệu ra thiết bị.

    RAM  ───── DMA read ─────>  Thiết bị

CPU hoặc driver chuẩn bị dữ liệu trong RAM, đồng bộ cache theo yêu cầu rồi bàn giao vùng đệm cho thiết bị. Sau khi phần cứng đọc xong, vùng đệm có thể được tái sử dụng theo quy tắc của driver.

### 5.3. Vì sao cần xác định đúng chiều?

Chiều truyền quyết định thời điểm CPU được phép đọc hoặc sửa bộ đệm:

- Với device-to-memory, CPU không được đọc vùng đích như dữ liệu hoàn chỉnh trước khi thiết bị báo đã ghi xong và cache đã được đồng bộ.
- Với memory-to-device, CPU không được sửa dữ liệu sau khi đã bàn giao cho thiết bị, trừ khi giao thức cho phép và đã thu hồi quyền sử dụng.

Sai chiều đồng bộ cache hoặc bàn giao buffer có thể tạo lỗi dữ liệu dù địa chỉ và độ dài DMA đều đúng.

## 6. Địa chỉ CPU và địa chỉ DMA

Một lỗi phổ biến là giả định địa chỉ con trỏ CPU luôn có thể ghi trực tiếp vào thanh ghi DMA. Điều này không được bảo đảm.

Hệ thống có thể có nhiều không gian địa chỉ:

- **CPU virtual address:** địa chỉ ảo mà chương trình hoặc kernel dùng.
- **CPU physical address:** địa chỉ vật lý sau khi dịch qua bảng trang.
- **DMA/bus address:** địa chỉ mà thiết bị phát trên bus hoặc interconnect để truy cập bộ nhớ.

Địa chỉ ảo của CPU thường phải được dịch qua bảng trang. Thiết bị DMA có thể không dùng cùng cơ chế dịch địa chỉ đó. Nếu có IOMMU, địa chỉ DMA do thiết bị phát có thể được dịch qua bảng ánh xạ riêng của IOMMU đến trang RAM vật lý.

    CPU virtual address
            |
            v
        CPU MMU
            |
            v
      Physical memory

    Device DMA address
            |
            v
          IOMMU
            |
            v
      Physical memory

Không nên tự ép kiểu con trỏ CPU thành địa chỉ DMA. Driver phải dùng API DMA của hệ điều hành để ánh xạ và nhận địa chỉ phù hợp. API có thể trả về một địa chỉ khác địa chỉ vật lý hoặc địa chỉ ảo ban đầu.

## 7. IOMMU và bảo vệ truy cập DMA

**Input-Output Memory Management Unit (IOMMU)** là phần cứng quản lý dịch và kiểm soát truy cập bộ nhớ từ thiết bị vào/ra. Nó đóng vai trò tương tự MMU của CPU nhưng dành cho các giao dịch DMA.

IOMMU có thể:

- Ánh xạ địa chỉ DMA của thiết bị đến các trang RAM được phép.
- Giới hạn thiết bị chỉ truy cập những vùng bộ nhớ đã được cấp quyền.
- Cô lập không gian địa chỉ DMA giữa các thiết bị hoặc nhóm thiết bị.
- Phát hiện hoặc chặn truy cập DMA đến vùng không được ánh xạ.
- Hỗ trợ ảo hóa thiết bị và các môi trường có thiết bị được gán trực tiếp cho máy ảo.

Nếu không có IOMMU hoặc cơ chế bảo vệ tương đương, thiết bị có khả năng bus mastering có thể có phạm vi truy cập bộ nhớ rộng hơn dự kiến. Một thiết bị lỗi hoặc bị kiểm soát có thể ghi đè dữ liệu quan trọng hoặc đọc dữ liệu nhạy cảm.

IOMMU không tự động làm mọi giao dịch an toàn. Hệ điều hành vẫn phải cấu hình mapping đúng, thu hồi mapping khi hoàn tất và tránh để thiết bị tiếp tục DMA vào buffer đã được tái sử dụng cho mục đích khác.

## 8. Descriptor và hàng đợi DMA

Với truyền dữ liệu thường xuyên, CPU không nhất thiết phải cấu hình lại toàn bộ thanh ghi cho từng giao dịch. Thay vào đó, driver chuẩn bị một hoặc nhiều **descriptor** (bản mô tả giao dịch) trong RAM.

Descriptor có thể chứa:

- Địa chỉ DMA của buffer.
- Độ dài dữ liệu.
- Chiều truyền hoặc loại thao tác.
- Cờ báo descriptor cuối, ngắt khi hoàn tất hoặc trạng thái đặc biệt.
- Thông tin liên kết đến descriptor kế tiếp hoặc chỉ số hàng đợi.

Ví dụ cấu trúc khái niệm:

    Descriptor:
      buffer_dma_address
      length
      flags
      status

Driver ghi descriptor vào hàng đợi, sau đó thông báo cho thiết bị rằng có công việc mới. Thiết bị đọc descriptor bằng DMA, chuyển dữ liệu và ghi trạng thái hoàn tất trở lại.

### Ring buffer

Một **ring buffer** (bộ đệm vòng) dùng một vùng descriptor có kích thước cố định. Khi đến cuối vùng, chỉ số quay về đầu. Cách tổ chức này giúp tái sử dụng vùng nhớ mà không phải dịch chuyển toàn bộ phần tử.

    +------------------------------------------+
    | D0 | D1 | D2 | D3 | D4 | D5 | D6 | D7   |
    +------------------------------------------+
        ^                ^              ^
        |                |              |
      Consumer         Producer       cuối vòng

Trong nhiều thiết kế, producer index cho biết vị trí phần mềm đã điền descriptor; consumer index cho biết vị trí thiết bị đã xử lý. Có thể có thêm completion ring để thiết bị ghi kết quả hoàn tất. Tên gọi và bên sở hữu từng chỉ số phụ thuộc giao thức thiết bị.

Ring buffer xuất hiện trong card mạng, bộ điều khiển lưu trữ, âm thanh và nhiều thiết bị tốc độ cao.

## 9. Scatter-gather DMA

Một vùng dữ liệu logic có thể nằm ở nhiều đoạn bộ nhớ vật lý không liên tiếp. Nếu thiết bị chỉ nhận một địa chỉ và một độ dài, driver có thể phải sao chép dữ liệu vào một vùng liên tục trước khi DMA.

**Scatter-gather DMA** cho phép một giao dịch tham chiếu nhiều đoạn bộ nhớ:

    Segment 1: địa chỉ A, độ dài 4 KiB
    Segment 2: địa chỉ B, độ dài 2 KiB
    Segment 3: địa chỉ C, độ dài 8 KiB

Thiết bị xử lý các segment theo thứ tự như một luồng dữ liệu logic. Lợi ích:

- Giảm sao chép dữ liệu giữa các vùng nhớ.
- Cho phép truyền dữ liệu từ nhiều buffer không liên tiếp.
- Hữu ích cho gói tin mạng có header và payload ở các vùng riêng.
- Có thể cải thiện hiệu quả quản lý bộ nhớ và thông lượng.

Scatter-gather cần tuân thủ giới hạn descriptor, số segment tối đa, alignment và kích thước mỗi segment của thiết bị. Nếu thiết bị không hỗ trợ hoặc giới hạn không đáp ứng, driver có thể cần gộp segment hoặc dùng bounce buffer.

## 10. Cache coherence và đồng bộ bộ đệm DMA

CPU hiện đại thường có cache dữ liệu. Khi CPU ghi vào một vùng RAM, dữ liệu mới có thể còn nằm trong cache; khi thiết bị DMA đọc RAM, nó có thể không nhìn thấy dữ liệu mới nếu hệ thống không bảo đảm coherence hoặc không thực hiện thao tác đồng bộ cần thiết.

Tương tự, khi thiết bị DMA ghi dữ liệu vào RAM, cache CPU có thể đang giữ bản sao cũ của cùng vùng nhớ. Nếu CPU đọc cache mà không làm mới hoặc invalidate theo quy tắc nền tảng, nó có thể nhìn thấy dữ liệu cũ thay vì dữ liệu thiết bị vừa ghi.

### 10.1. DMA coherent

Trên hệ thống có DMA coherence, phần cứng hoặc nền tảng duy trì tính nhất quán giữa cache CPU và truy cập DMA theo các quy tắc kiến trúc. Điều này giảm nhu cầu driver phải tự làm sạch hoặc invalidate cache cho từng lần truyền.

Tuy nhiên, coherent không có nghĩa mọi thứ tự truy cập tự động đúng. Driver vẫn phải tuân thủ memory ordering, ownership và các quy tắc đồng bộ của API.

### 10.2. DMA non-coherent

Trên hệ thống non-coherent, driver có thể phải đồng bộ cache rõ ràng:

- Trước khi thiết bị đọc vùng nhớ do CPU chuẩn bị, cần clean/flush các cache line chứa dữ liệu mới để dữ liệu được ghi ra vùng thiết bị có thể quan sát.
- Sau khi thiết bị ghi vào vùng nhớ, cần invalidate hoặc đồng bộ cache theo hướng dẫn nền tảng trước khi CPU đọc dữ liệu mới.

Tên thao tác và thời điểm thực hiện phụ thuộc kiến trúc, hệ điều hành và API DMA. Không nên tự gọi lệnh cache tùy ý khi đã dùng API DMA chuẩn; API thường biết cách thực hiện thao tác phù hợp.

### 10.3. Đồng bộ theo chiều truyền

| Chiều DMA | Trước khi bàn giao cho thiết bị | Sau khi thiết bị hoàn tất |
|---|---|---|
| Memory-to-device | CPU hoàn tất ghi dữ liệu; đồng bộ để thiết bị đọc được nội dung mới | CPU có thể tái sử dụng sau khi xác nhận thiết bị đã ngừng đọc |
| Device-to-memory | Chuẩn bị vùng đích; đồng bộ/đảm bảo không còn dữ liệu cache cũ gây che khuất dữ liệu DMA | Đồng bộ để CPU nhìn thấy dữ liệu thiết bị vừa ghi |

Với buffer dùng chung hai chiều hoặc được tái sử dụng liên tục, cần theo dõi chính xác thời điểm chuyển quyền giữa CPU và thiết bị.

## 11. Ownership: ai được phép dùng buffer?

Trong DMA, một vùng bộ nhớ thường có hai bên sử dụng: CPU và thiết bị. Tại một thời điểm, bên nào có quyền đọc/ghi phụ thuộc chiều truyền và trạng thái giao dịch.

Một quy tắc an toàn là coi việc bàn giao descriptor hoặc buffer cho thiết bị như chuyển quyền sở hữu:

1. CPU chuẩn bị dữ liệu và metadata.
2. CPU đồng bộ cache và memory ordering theo API.
3. CPU công bố descriptor cho thiết bị.
4. Thiết bị được phép truy cập buffer theo giao dịch.
5. Thiết bị báo hoàn tất.
6. CPU xác nhận trạng thái, đồng bộ dữ liệu và lấy lại quyền sử dụng.

Nếu CPU sửa buffer trong khi thiết bị đang đọc, thiết bị có thể nhận dữ liệu pha trộn giữa giá trị cũ và mới. Nếu CPU đọc buffer trong khi thiết bị đang ghi, ứng dụng có thể thấy dữ liệu chưa hoàn chỉnh. Nếu CPU tái sử dụng buffer quá sớm, thiết bị có thể DMA vào vùng nhớ đã được cấp cho đối tượng khác.

Đây là lỗi đồng bộ và quản lý vòng đời, không chỉ là lỗi tính địa chỉ.

## 12. Ngắt hoàn tất, polling và interrupt moderation

Sau khi xử lý descriptor hoặc hoàn thành một khối dữ liệu, thiết bị cần thông báo cho CPU. Có hai cách phổ biến:

- **Interrupt:** thiết bị phát ngắt để CPU chạy interrupt handler hoặc deferred work tương ứng.
- **Polling:** CPU hoặc driver định kỳ kiểm tra trạng thái hay completion queue.

Interrupt phù hợp khi sự kiện không xảy ra liên tục hoặc cần phản hồi khi có công việc. Polling có thể giảm độ trễ và tránh chi phí ngắt dày đặc khi tải cao, nhưng tiêu tốn CPU nếu phải kiểm tra liên tục.

Thiết bị tốc độ cao thường dùng **interrupt moderation/coalescing**: gộp nhiều lần hoàn tất thành một ngắt, hoặc chỉ phát ngắt sau một khoảng thời gian/số lượng descriptor. Cách này giảm số lần vào interrupt handler nhưng có thể tăng độ trễ của một số gói hoặc giao dịch.

Nhiều driver kết hợp ngắt để báo có công việc và polling để xử lý một lô completion. Ví dụ, card mạng có thể phát một ngắt rồi driver xử lý nhiều descriptor nhận trong một lượt.

## 13. Ví dụ vòng đời DMA trong driver

Đoạn mã sau là giả mã, không phải API có thể biên dịch trực tiếp. Nó mô tả các bước quan trọng khi thiết bị ghi dữ liệu vào buffer:

    buffer = allocate_dma_buffer(size)
    dma_addr = map_buffer_for_device(buffer, DEVICE_WRITES)

    descriptor.address = dma_addr
    descriptor.length = size
    descriptor.flags = INTERRUPT_ON_COMPLETION
    descriptor.status = OWNED_BY_DEVICE

    publish_descriptor_with_required_memory_ordering()
    ring_device_doorbell()

    wait_for_completion_interrupt_or_poll()

    verify_descriptor_status()
    sync_buffer_for_cpu_if_required()
    process_received_data(buffer)

    unmap_buffer_from_device(dma_addr)
    free_dma_buffer(buffer)

Trong ví dụ:

- allocate_dma_buffer cấp vùng nhớ phù hợp cho DMA.
- map_buffer_for_device tạo mapping và trả về địa chỉ DMA mà thiết bị sử dụng.
- Descriptor mô tả vùng dữ liệu và trạng thái sở hữu.
- Memory ordering bảo đảm thiết bị không nhìn thấy descriptor chưa được ghi đầy đủ trước khi nhận doorbell.
- Sau completion, driver đồng bộ dữ liệu cho CPU nếu cần.
- Mapping chỉ được gỡ sau khi thiết bị chắc chắn đã ngừng truy cập buffer.

Driver thực tế phải xử lý thêm lỗi thiết bị, timeout, hủy giao dịch, reset thiết bị, nhiều descriptor đang hoạt động và các race condition giữa ngắt với luồng xử lý.

## 14. DMA trong Linux: nguyên tắc dùng API

Trong Linux kernel, driver nên dùng DMA mapping API thay vì tự chuyển con trỏ kernel thành địa chỉ vật lý hoặc địa chỉ bus. API có thể chọn direct mapping, IOMMU mapping hoặc bounce buffering tùy nền tảng.

Một số khái niệm thường gặp:

- **Coherent DMA allocation:** cấp phát vùng nhớ mà CPU và thiết bị có thể quan sát dữ liệu nhất quán theo hợp đồng API. Các hàm như dma_alloc_coherent() thường trả về cả địa chỉ CPU và dma_addr_t cho thiết bị.
- **Streaming DMA mapping:** ánh xạ một buffer hiện có cho một giao dịch theo chiều cụ thể. Các API như dma_map_single() hoặc dma_map_sg() được dùng tùy buffer và cấu trúc dữ liệu.
- **DMA direction:** DMA_TO_DEVICE, DMA_FROM_DEVICE và DMA_BIDIRECTIONAL mô tả hướng dữ liệu theo góc nhìn thiết bị.
- **Unmap/sync:** dma_unmap_*() hoặc dma_sync_*_for_cpu() và dma_sync_*_for_device() thực hiện các bước cần thiết khi chuyển quyền sử dụng theo loại mapping.

Tên API, điều kiện sử dụng và quy tắc đồng bộ phải được kiểm tra theo phiên bản kernel và loại bộ nhớ. Ví dụ, streaming mapping có thể cần unmap sau giao dịch; mapping tồn tại lâu có thể cần sync rõ ràng trước khi đổi bên sử dụng.

Theo góc nhìn của Linux DMA API, DMA_TO_DEVICE có nghĩa dữ liệu đi từ bộ nhớ đến thiết bị; DMA_FROM_DEVICE có nghĩa thiết bị ghi dữ liệu vào bộ nhớ. Cách đặt tên này mô tả hướng dữ liệu so với thiết bị, không phải hướng nhìn của CPU.

Không được giả định dma_addr_t luôn giống địa chỉ vật lý CPU. Driver cũng không được truy cập buffer theo cách vi phạm ownership trong khi thiết bị đang sở hữu mapping.

## 15. Bounce buffer và giới hạn phần cứng

Không phải thiết bị nào cũng truy cập được mọi địa chỉ RAM. Một số thiết bị có giới hạn độ rộng địa chỉ DMA, alignment hoặc kích thước giao dịch. Ví dụ, thiết bị cũ chỉ phát được địa chỉ DMA 32 bit trong khi máy có RAM nằm ngoài phạm vi địa chỉ đó.

**Bounce buffer** là vùng nhớ trung gian nằm trong phạm vi mà thiết bị có thể truy cập:

1. Khi truyền memory-to-device, CPU sao chép dữ liệu từ buffer gốc sang bounce buffer rồi thiết bị DMA đọc bounce buffer.
2. Khi truyền device-to-memory, thiết bị ghi vào bounce buffer; sau đó CPU hoặc cơ chế nền tảng sao chép dữ liệu sang buffer gốc.

Bounce buffering làm tăng số lần sao chép và chi phí CPU, nhưng giúp thiết bị hoạt động trên hệ thống có giới hạn địa chỉ hoặc yêu cầu đặc biệt. IOMMU có thể giải quyết nhiều vấn đề ánh xạ địa chỉ, nhưng không phải mọi nền tảng hay thiết bị đều có cùng khả năng.

Driver cần kiểm tra giới hạn phần cứng như:

- Độ rộng địa chỉ DMA.
- Alignment của buffer và descriptor.
- Kích thước tối đa mỗi giao dịch.
- Số lượng segment scatter-gather.
- Ranh giới không được phép vượt qua, chẳng hạn boundary theo trang hoặc theo kích thước thiết bị quy định.

## 16. Lỗi và rủi ro thường gặp

Các lỗi DMA có thể khó chẩn đoán vì dữ liệu được phần cứng truy cập độc lập với luồng lệnh CPU:

- **Dùng địa chỉ CPU thay cho địa chỉ DMA:** thiết bị truy cập nhầm vùng nhớ hoặc phát sinh lỗi bus/IOMMU.
- **Sai chiều DMA:** cache được đồng bộ sai hướng hoặc thiết bị đọc/ghi không đúng vùng mong muốn.
- **Buffer bị giải phóng quá sớm:** thiết bị vẫn DMA vào vùng nhớ đã được tái sử dụng, gây hỏng dữ liệu hoặc lỗi bảo mật.
- **Thiếu memory barrier:** thiết bị thấy trạng thái descriptor mới trước khi thấy các trường địa chỉ/độ dài đã được cập nhật.
- **Không đồng bộ cache trên hệ non-coherent:** CPU đọc dữ liệu cũ hoặc thiết bị đọc dữ liệu chưa được ghi ra RAM.
- **Sai độ dài hoặc alignment:** thiết bị đọc/ghi vượt giới hạn buffer hoặc không đáp ứng yêu cầu phần cứng.
- **Xử lý completion nhiều lần:** driver không quản lý trạng thái descriptor đúng cách và xử lý cùng một giao dịch lặp lại.
- **Hủy giao dịch không an toàn:** driver unmap hoặc giải phóng buffer trong khi thiết bị chưa dừng truy cập.
- **Cấu hình IOMMU quá rộng:** thiết bị được cấp quyền DMA đến vùng nhớ không cần thiết.

Khi chẩn đoán, cần kiểm tra cả trạng thái thiết bị, descriptor, mapping, hướng truyền, ownership, cache synchronization và thông tin lỗi IOMMU. Chỉ nhìn dữ liệu đầu ra sai thường không đủ để tìm nguyên nhân.

## 17. Ứng dụng DMA trong hệ thống thực tế

### Card mạng

Card mạng dùng DMA để ghi gói tin nhận được vào các buffer trong RAM và đọc buffer chứa gói tin cần gửi. Driver quản lý RX/TX descriptor ring, cập nhật chỉ số hàng đợi và xử lý completion. Cơ chế này cho phép card mạng xử lý nhiều gói mà CPU không phải sao chép từng byte qua thanh ghi thiết bị.

### Bộ điều khiển lưu trữ

NVMe và các bộ điều khiển lưu trữ hiện đại dùng hàng đợi lệnh và DMA để trao đổi dữ liệu giữa thiết bị với bộ nhớ. CPU tạo lệnh và descriptor, thiết bị đọc lệnh, truyền dữ liệu rồi cập nhật completion queue.

### Âm thanh và video

Thiết bị âm thanh thường đọc mẫu âm thanh từ buffer RAM để phát hoặc ghi mẫu thu vào buffer. DMA theo chu kỳ giúp duy trì luồng dữ liệu liên tục. Nếu buffer không được bổ sung hoặc xử lý kịp, có thể xảy ra underrun hoặc overrun.

Thiết bị video và camera cũng có thể DMA khung hình vào vùng nhớ để CPU hoặc GPU xử lý tiếp.

### Bộ tăng tốc và thiết bị ngoại vi

GPU, bộ tăng tốc AI, bộ điều khiển USB và nhiều thiết bị khác có thể dùng DMA hoặc cơ chế truyền tương tự để truy cập buffer hệ thống. Các thiết bị có thể có nhiều kênh, hàng đợi và quy tắc đồng bộ riêng.

## 18. Tự kiểm tra

1. DMA giải quyết hạn chế nào của Programmed I/O?
2. Vì sao interrupt-driven I/O và DMA có thể được dùng cùng nhau?
3. Mô tả các bước từ lúc CPU chuẩn bị buffer đến khi thiết bị báo hoàn tất DMA.
4. Phân biệt chiều memory-to-device và device-to-memory theo quyền đọc/ghi buffer.
5. Vì sao địa chỉ ảo CPU không nhất thiết dùng trực tiếp làm địa chỉ DMA?
6. IOMMU dịch và giới hạn truy cập DMA như thế nào?
7. Descriptor và ring buffer giúp thiết bị xử lý nhiều giao dịch ra sao?
8. Scatter-gather DMA giảm sao chép dữ liệu trong trường hợp nào?
9. Vì sao cache coherence và memory ordering vẫn quan trọng khi dùng DMA?
10. Điều gì có thể xảy ra nếu CPU tái sử dụng buffer trước khi thiết bị hoàn tất?
11. Bounce buffer được dùng khi thiết bị có giới hạn địa chỉ DMA như thế nào?
12. Vì sao driver phải dùng DMA mapping API thay vì tự chuyển con trỏ thành địa chỉ bus?

Khi trả lời được các câu hỏi này, người học có thể mô tả cách thiết bị trao đổi dữ liệu trực tiếp với bộ nhớ, phân biệt vai trò CPU và phần cứng DMA, hiểu địa chỉ DMA, descriptor, cache coherence và IOMMU, đồng thời nhận diện các lỗi ownership và đồng bộ thường gặp trong driver.

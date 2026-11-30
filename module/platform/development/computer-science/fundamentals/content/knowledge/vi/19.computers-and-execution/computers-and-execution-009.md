# Ngắt, ngoại lệ bộ xử lý và phản ứng với sự kiện

> **Chương:** Máy tính và thực thi  
> **Phạm vi:** Từ lệnh đang chạy trên CPU đến ngắt phần cứng, ngoại lệ do lệnh gây ra, chuyển quyền điều khiển sang nhân hệ điều hành, rồi các cơ chế thông báo và xử lý sự kiện ở tầng ứng dụng. Ví dụ sử dụng sơ đồ máy tính khái niệm và Python để mô phỏng hành vi; những chi tiết cụ thể phụ thuộc kiến trúc CPU và hệ điều hành.

Bạn đang gõ một phím trong trình soạn thảo. Trong khi ấy, một chương trình khác tính toán, card mạng nhận gói tin, bộ định thời của máy tính phát tín hiệu và một tiến trình cố truy cập trang bộ nhớ chưa có trong RAM. Làm sao máy tính phản ứng với các việc ấy mà không cần mỗi chương trình tự kiểm tra mọi thiết bị sau từng lệnh?

Một phần câu trả lời nằm ở **ngắt** (*interrupt*) và **ngoại lệ bộ xử lý** (*processor exception*). Chúng là các cơ chế làm thay đổi luồng thực thi bình thường theo quy tắc của phần cứng và hệ điều hành, giúp xử lý những sự kiện đúng lúc và bảo vệ ranh giới thực thi.

Để hiểu đúng, cần tách:

- **Ngắt phần cứng:** thường báo một sự kiện đến từ ngoài luồng lệnh hiện tại, chẳng hạn thiết bị đã hoàn thành một thao tác.
- **Ngoại lệ bộ xử lý:** thường phát sinh đồng bộ với lệnh đang thực thi, chẳng hạn phép chia không hợp lệ hoặc truy cập bộ nhớ cần xử lý.
- **Lời gọi hệ thống:** một cách có chủ đích để chương trình người dùng yêu cầu dịch vụ của nhân, thường dùng một lệnh/cơ chế chuyển quyền điều khiển được kiến trúc quy định.
- **Sự kiện ở ứng dụng:** chẳng hạn callback nút bấm, socket sẵn sàng đọc, thông điệp trong hàng đợi; chúng có thể được tạo ra nhờ các cơ chế hệ thống bên dưới nhưng không nhất thiết tương ứng một–một với từng ngắt CPU.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả một CPU đang thực thi lệnh bình thường và lý do cần cơ chế chuyển quyền điều khiển.
2. Phân biệt **ngắt bất đồng bộ**, **ngoại lệ đồng bộ**, **trap có chủ đích**, **system call** và sự kiện cấp ứng dụng.
3. Giải thích các khái niệm **interrupt vector**, **handler**, **interrupt controller**, **trạng thái CPU** và **đường quay lại**.
4. Hiểu khác biệt giữa **fault**, **trap** và **abort** theo phân loại quen thuộc của x86, đồng thời tránh áp đặt thuật ngữ này cho mọi CPU.
5. Theo dõi đường đi từ thiết bị I/O đến nhân hệ điều hành và cuối cùng đến chương trình người dùng.
6. Giải thích vai trò ngắt đồng hồ/bộ định thời, bộ lập lịch, chuyển ngữ cảnh và các giới hạn của việc ngắt một chương trình.
7. Hiểu rằng **page fault** có thể là một bước bình thường của bộ nhớ ảo, không luôn là lỗi chương trình.
8. Phân biệt xử lý tức thời trong ngữ cảnh ngắt và xử lý trì hoãn/đưa vào hàng đợi.
9. So sánh **polling**, **interrupt-driven I/O**, **DMA** và **I/O completion** theo chi phí và độ trễ.
10. Liên hệ với **event loop**, callback, `async/await`, tín hiệu tiến trình và ngoại lệ ngôn ngữ lập trình.
11. Nhận diện nguy cơ mất sự kiện, interrupt storm, deadlock, starvation, race condition và lỗi tái nhập.
12. Phân tích ví dụ thực tế từ bàn phím, mạng, ổ lưu trữ, bộ định thời và hệ điều hành; xây dựng kiểm thử/tình huống quan sát phù hợp.

## 2. CPU thực thi lệnh bình thường như thế nào?

Một mô hình đơn giản của CPU là vòng lặp:

```text
Lấy lệnh ở vị trí hiện hành
        |
        v
Giải mã lệnh
        |
        v
Đọc toán hạng / thực hiện thao tác
        |
        v
Cập nhật thanh ghi, bộ nhớ, cờ và vị trí lệnh tiếp theo
        |
        v
Tiếp tục lệnh kế tiếp
```

**Program counter** (*PC*, trên x86 thường liên hệ với thanh ghi `RIP/EIP`) chỉ vị trí thực thi; các thanh ghi khác giữ dữ liệu và trạng thái. Một chương trình có thể thay đổi luồng điều khiển bằng nhảy có điều kiện, gọi hàm hoặc trả về.

Tuy nhiên, **nhảy trong chương trình** khác với **chuyển quyền điều khiển do ngắt/ngoại lệ**:

- Lệnh gọi hàm thường được phần mềm tổ chức theo quy tắc gọi hàm và stack của chương trình.
- Ngắt hoặc ngoại lệ dùng **cơ chế đặc biệt của kiến trúc** để chuyển tới handler phù hợp, lưu đủ trạng thái cần thiết và áp dụng quy tắc quyền truy cập/ưu tiên.
- Một handler có thể chạy trong chế độ đặc quyền và trên stack riêng hoặc stack được chuyển đổi, tùy thiết kế kiến trúc/OS.

### 2.1. Vì sao không để mọi chương trình liên tục hỏi thiết bị?

Giả sử một chương trình cứ hỏi:

```text
while true:
    nếu bàn phím có phím: xử lý
    nếu mạng có gói: xử lý
    nếu đĩa hoàn thành: xử lý
    nếu bộ định thời đến hạn: xử lý
```

Đây là ý tưởng **polling** (*thăm dò*). Nó có thể phù hợp với hệ thống đơn giản hoặc những tình huống cần độ trễ rất thấp, nhưng nếu cứ kiểm tra liên tục khi không có việc sẽ tốn thời gian CPU và năng lượng.

Ngắt cho phép một thiết bị hoặc bộ điều khiển **báo sự kiện cần chú ý** mà CPU không phải cứ chạy vòng hỏi từng thiết bị ở mọi thời điểm. Dẫu vậy, thực tế nhiều hệ thống phối hợp **ngắt và polling**, không phải chọn một cách cho mọi hoàn cảnh.

### 2.2. Ngắt không phải một luồng chạy song song tự động

Khi handler bắt đầu chạy trên một lõi, luồng lệnh thông thường trên lõi đó thường bị **tạm chuyển quyền thực thi**. CPU cần xử lý handler rồi quay về hoặc chuyển sang nhiệm vụ khác. Ngắt không tự tạo một lõi CPU mới và cũng không bảo đảm chương trình ứng dụng xử lý song song ngay lập tức.

Trong máy đa lõi, những lõi khác có thể vẫn đang chạy; điều này dẫn tới các vấn đề đồng bộ và phân phối ngắt sẽ được xem xét sau.

## 3. Ba lớp sự kiện thường dễ bị nhầm

| Khái niệm | Nguồn kích hoạt điển hình | Đồng bộ với lệnh hiện tại? | Đối tượng xử lý đầu tiên thường gặp |
| --- | --- | --- | --- |
| **Ngắt phần cứng** | Bộ định thời, NIC, controller thiết bị. | Thường **bất đồng bộ** đối với luồng lệnh đang chạy. | Cơ chế CPU/interrupt controller rồi handler hệ điều hành. |
| **Ngoại lệ bộ xử lý** | Lệnh chia không hợp lệ, truy cập trang bộ nhớ, lệnh đặc quyền sai. | Thường **đồng bộ** với một lệnh hoặc thao tác thực thi. | Cơ chế CPU rồi handler phù hợp, thường do nhân thiết lập. |
| **System call/trap chủ đích** | Chương trình yêu cầu đọc tệp, ghi mạng, tạo tiến trình. | Do chương trình chủ động thực hiện tại vị trí xác định. | Entry point của nhân theo ABI và cơ chế phần cứng. |
| **Sự kiện ứng dụng** | Người dùng click, socket readable, timer callback, message queue. | Phụ thuộc mô hình thực thi ứng dụng. | Event loop, framework, runtime hoặc callback được đăng ký. |

Điều cần nhớ: **cùng một thao tác người dùng có thể đi qua nhiều lớp**. Một phím bấm có thể dẫn đến ngắt thiết bị, driver cập nhật bộ đệm, hệ điều hành đánh thức tiến trình, và thư viện giao diện tạo sự kiện “key pressed”. Chúng không phải các tên khác nhau cho đúng **một handler duy nhất**.

### 3.1. “Interrupt” và “exception” có thể được định nghĩa khác nhau giữa kiến trúc

Trên một số kiến trúc, “exception” là thuật ngữ bao quát cả ngắt và sự kiện đồng bộ; trên tài liệu khác, “interrupt” chỉ những sự kiện bất đồng bộ. ARM và x86 có cách phân loại, tên thanh ghi và entry path không hoàn toàn giống nhau.

Trong bài, ta dùng cách phân biệt khái niệm **ngắt ngoài luồng lệnh** và **ngoại lệ gắn với lệnh**, đồng thời nêu rõ khi một phân loại chỉ áp dụng cho x86. Khi đọc tài liệu phần cứng cụ thể, **ưu tiên thuật ngữ của kiến trúc ấy**.

### 3.2. Một ngoại lệ CPU không đồng nhất với `try/except` trong Python

```python
try:
    value = int("khong-la-so")
except ValueError:
    value = 0

assert value == 0
```

`ValueError` là **ngoại lệ ngôn ngữ/runtime** được phát sinh theo quy tắc Python. Nó không nhất thiết đòi CPU tạo một ngoại lệ phần cứng. Ngược lại, một page fault có thể được kernel xử lý và ứng dụng **không bao giờ thấy một exception Python**.

Từ “ngoại lệ” ở hai tầng diễn đạt **việc rời luồng xử lý thông thường**, nhưng cơ chế và đơn vị xử lý khác nhau.

## 4. Ngắt phần cứng: từ thiết bị tới CPU

Một thiết bị như card mạng có thể hoàn thành nhận một gói hoặc cần thông báo rằng hàng đợi đã có dữ liệu. Thay vì ứng dụng trực tiếp gọi handler phần cứng, luồng xử lý thường qua controller và kernel.

```mermaid
flowchart LR
    DEV["Thiết bị / timer"] --> CTRL["Interrupt controller"]
    CTRL --> CPU["CPU chấp nhận ngắt"]
    CPU --> K["Kernel interrupt entry"]
    K --> ISR["Driver / ISR"]
    ISR --> Q["Đánh dấu việc, đánh thức, xử lý tiếp"]
    Q --> APP["Ứng dụng được đánh thức / đọc dữ liệu"]
```

Đây là mô hình khái quát; CPU hiện đại có nhiều dạng ngắt và đường phân phối khác nhau. Có thiết bị báo qua đường tín hiệu truyền thống; có thiết bị PCIe dùng **message-signaled interrupt** (MSI/MSI-X), trong đó một giao dịch ghi theo cơ chế đã quy định báo sự kiện tới hạ tầng ngắt.

### 4.1. Interrupt request và interrupt controller

Thiết bị tạo **yêu cầu ngắt** (*interrupt request*, IRQ theo thuật ngữ phổ biến). Một **interrupt controller** giúp:

- Tiếp nhận/thể hiện các yêu cầu đang chờ.
- Phân phối ngắt đến một hoặc nhiều lõi theo cấu hình.
- Điều khiển mặt nạ/độ ưu tiên của các nguồn ngắt.
- Hỗ trợ quy tắc xác nhận hoặc báo đã xử lý.

Chi tiết này khác nhau giữa kiến trúc, ví dụ các họ PIC/APIC/GIC; không có một sơ đồ phần cứng duy nhất áp dụng nguyên xi cho mọi máy.

### 4.2. Ngắt được chấp nhận ở điểm nào?

Một mô hình nhập môn nói CPU **thường nhận ngắt ngoài ở các ranh giới thực thi xác định**, nhằm duy trì trạng thái có thể khôi phục. Điều này không đồng nghĩa toàn bộ vi kiến trúc phải “đợi mọi hoạt động vật lý hoàn tất” trước khi quan sát ngắt: CPU pipeline, out-of-order và cơ chế **precise architectural state** cho phép phần cứng trình bày một trạng thái có thứ tự theo kiến trúc.

Ngoại lệ đồng bộ gắn với lệnh có thể cần cách xử lý khác ngắt ngoài; cơ chế ưu tiên sự kiện và thời điểm chấp nhận do kiến trúc định nghĩa.

### 4.3. Vector và handler

Một **interrupt/exception vector** là số/định danh dùng để chọn đường xử lý tương ứng theo cơ chế kiến trúc. Hệ điều hành thiết lập bảng hoặc cấu trúc chứa các điểm vào handler và thông tin bảo vệ cần thiết.

Trên x86, ví dụ bảng **IDT** (*Interrupt Descriptor Table*) mô tả các điểm vào; kiến trúc khác có **exception vector table** với cách biểu diễn riêng. Không nên coi số IRQ của thiết bị là **luôn đồng nhất** với số vector dùng ở CPU: có thể tồn tại tầng ánh xạ/định tuyến.

### 4.4. Một nguồn ngắt không luôn tương ứng một “sự kiện ứng dụng”

Thiết bị có thể:

- Gộp nhiều hoàn tất I/O thành một thông báo.
- Tạo ngắt khi có nhiều gói chờ trong hàng đợi.
- Được driver tạm tắt ngắt rồi polling một loạt công việc.
- Chia nhiều queue/ngắt để phân phối trên nhiều lõi.

Do vậy đếm 1.000 IRQ **không đủ** để suy máy đã xử lý chính xác 1.000 gói tin, 1.000 nhấn phím hay 1.000 callback ứng dụng.

## 5. Khi CPU nhận ngắt, điều gì xảy ra?

Mô hình khái quát:

1. **Nhận sự kiện đủ điều kiện** theo mặt nạ, ưu tiên và trạng thái CPU.
2. **Xác định vector/đường vào** và đặc quyền cần sử dụng.
3. **Lưu một phần trạng thái kiến trúc** đủ để có thể quay lại, theo quy tắc CPU.
4. **Chuyển tới handler** đã được thiết lập, thường với môi trường đặc quyền.
5. **Handler nhận biết nguồn và thực hiện thao tác thiết yếu**, có thể xếp phần việc dài sang ngữ cảnh khác.
6. **Khôi phục trạng thái phù hợp và trở lại**, hoặc cho phép bộ lập lịch chuyển sang nhiệm vụ khác khi cơ chế OS cho phép.

```text
Chương trình đang chạy
      |
      | Ngắt / ngoại lệ
      v
CPU entry mechanism
      |
      v
Lưu trạng thái cần thiết / thiết lập handler context
      |
      v
Handler của OS / driver
      |
      +--> hoàn tất nhanh
      |          |
      |          v
      |     trả quyền điều khiển
      |
      +--> đánh thức / xếp việc tiếp theo
                 |
                 v
           bộ lập lịch quyết định ai chạy
```

### 5.1. CPU tự lưu những gì và phần mềm phải lưu những gì?

Không có danh sách thanh ghi cố định áp dụng mọi kiến trúc. Một CPU có thể tự lưu vị trí lệnh, cờ trạng thái và thông tin liên quan khi vào exception; **handler/kernel** có thể phải lưu thêm thanh ghi đa dụng, trạng thái vector/FPU hoặc cấu trúc ngữ cảnh khác theo ABI và nhu cầu.

Không nên viết “CPU luôn đẩy tất cả thanh ghi vào stack ngay khi ngắt”: thông thường đó là **một giả định quá rộng**.

### 5.2. Đổi chế độ đặc quyền

Chương trình người dùng không được tự ý thực hiện mọi thao tác cấu hình thiết bị hay bộ nhớ của nhân. Ngắt, ngoại lệ và system call có thể tạo đường chuyển sang **mã đặc quyền** theo quy tắc kiến trúc.

CPU có thể đồng thời đổi **stack** hoặc ngữ cảnh lưu trữ khi chuyển từ user mode sang kernel mode, để không phụ thuộc vào stack người dùng đang có thể bị hỏng hoặc không đủ tin cậy.

**Chuyển mode không nhất thiết là chuyển tiến trình.** Hệ điều hành có thể chạy kernel code thay mặt **chính tiến trình hiện tại**, rồi trả về tiến trình ấy; việc chuyển sang tiến trình khác là một quyết định khác của bộ lập lịch.

### 5.3. Trở lại vị trí nào?

Tùy loại sự kiện:

- Ngắt ngoài thường có thể quay lại luồng thực thi bị tạm dừng ở vị trí thích hợp.
- Một **fault** có thể quay lại **thử thực hiện lại lệnh gây fault** sau khi điều kiện đã được khắc phục.
- Một **trap** sau một lệnh có chủ đích có thể quay lại **lệnh tiếp theo**.
- Lỗi không thể khôi phục có thể dẫn tới tín hiệu lỗi, chấm dứt tiến trình hoặc biện pháp bảo vệ khác.

Phải xem quy tắc **địa chỉ trả về** của kiến trúc; không có quy luật “mọi interrupt/exception đều quay lại lệnh kế tiếp”.

### 5.4. Không phải lúc nào chương trình bị ngắt cũng tiếp tục ngay

Ngắt bộ định thời có thể đưa CPU vào kernel, tại đó bộ lập lịch đánh giá xem có nên cho một tiến trình khác chạy. Khi đó **trạng thái của tiến trình cũ được bảo toàn**, nhưng nó có thể phải đợi trước khi tiếp tục.

Ngắt có thể là **một điểm để kernel giành quyền điều khiển**, không phải lời hứa rằng tiến trình bị ngắt tiếp tục ngay sau ISR.

## 6. Ngoại lệ bộ xử lý: sự kiện đồng bộ với thực thi lệnh

**Ngoại lệ CPU** thường được phát sinh bởi việc thực thi lệnh hoặc truy cập bộ nhớ theo quy tắc phần cứng. Ví dụ:

- Phép chia với toán hạng không hợp lệ theo lệnh/kiến trúc.
- Truy cập một địa chỉ ảo chưa được ánh xạ hợp lệ.
- Vi phạm đặc quyền khi thực hiện một lệnh.
- Một lệnh bất hợp lệ.
- Một breakpoint hoặc thao tác debug được hỗ trợ.

Khác ngắt ngoài, ngoại lệ đồng bộ thường **gắn với vị trí cụ thể trong luồng lệnh**, nên CPU/OS có thể xác định nguyên nhân và lựa chọn thử lại, bỏ qua, sửa ngữ cảnh hoặc báo lỗi cho chương trình.

### 6.1. Fault, trap, abort theo phân loại x86

| Loại quen thuộc trên x86 | Mô hình địa chỉ trở lại | Ví dụ điển hình | Ý nghĩa |
| --- | --- | --- | --- |
| **Fault** | Trạng thái lưu cho phép xử lý rồi thường **thử lại lệnh gây fault**, khi có khả năng khắc phục. | Page fault, nhiều dạng lỗi bảo vệ. | Có thể phục hồi hoặc chuyển thành lỗi tiến trình. |
| **Trap** | Thường báo sự kiện **sau lệnh**, quay lại vị trí tiếp theo theo quy tắc. | Breakpoint/tracing trong những cơ chế cụ thể. | Hữu ích cho debug, giám sát, thao tác có chủ đích. |
| **Abort** | Không bảo đảm đủ thông tin để khôi phục/trở lại chính xác. | Một số lỗi nghiêm trọng của CPU/hệ thống. | Thường cần xử lý mức nghiêm trọng. |

Đây là **phân loại khái niệm của x86** chứ không phải tên bắt buộc của mọi ARM, RISC-V hoặc vi điều khiển. Một trap/exception trong tài liệu kiến trúc khác có thể bao quát nhiều trường hợp.

### 6.2. Phép chia không hợp lệ và chương trình người dùng

Hãy xét một lệnh máy thực hiện chia số nguyên mà phần cứng xác định là không hợp lệ. CPU có thể phát sinh ngoại lệ đồng bộ. Kernel nhận thông tin, quyết định khả năng xử lý rồi có thể gửi thông báo lỗi cho tiến trình hoặc kết thúc tiến trình theo chính sách OS.

Nhưng:

```python
try:
    result = 7 // 0
except ZeroDivisionError:
    result = None

assert result is None
```

Đây là ví dụ về **ngoại lệ runtime Python**. Cách Python phát hiện và nâng `ZeroDivisionError` phụ thuộc runtime và phép toán được cài, nên không được suy rằng đoạn mã này **bắt buộc tạo chính một ngoại lệ chia của CPU**.

## 7. Page fault: không phải lần nào cũng là lỗi chết chương trình

Đây là ví dụ quan trọng nhất về ngoại lệ đồng bộ được **hệ điều hành xử lý như hoạt động bình thường**.

### 7.1. Bộ nhớ ảo và ánh xạ trang

Một tiến trình thường làm việc với **địa chỉ ảo**. CPU/MMU và bảng trang giúp dịch địa chỉ ảo thành địa chỉ vật lý, đồng thời kiểm tra quyền đọc/ghi/thực thi.

Một lần truy cập có thể gặp trang **chưa có ánh xạ sẵn** hoặc vi phạm quyền. CPU báo **page fault** hoặc cơ chế tương ứng cho kernel; kernel xem lý do.

```mermaid
flowchart TD
    A["Lệnh truy cập địa chỉ ảo"] --> B{"Ánh xạ/quyền hợp lệ trong cơ chế MMU?"}
    B -->|Có| C["Tiếp tục truy cập"]
    B -->|Không| D["Ngoại lệ page fault"]
    D --> E{"Kernel có thể xử lý hợp lệ?"}
    E -->|Có| F["Cấp trang, tải dữ liệu, COW hoặc cập nhật ánh xạ"]
    F --> G["Trở lại thử lại lệnh theo kiến trúc"]
    G --> C
    E -->|Không| H["Báo lỗi/bảo vệ tiến trình theo chính sách OS"]
```

### 7.2. Những trường hợp page fault có thể xử lý thành công

- **Demand paging:** trang được cấp hoặc nạp khi cần.
- **Memory-mapped file:** trang dữ liệu tương ứng được đưa vào bộ nhớ khi truy cập.
- **Copy-on-write:** trang đang dùng chung cần được sao chép khi có thao tác ghi hợp lệ.
- **Lazy allocation:** vùng nhớ ảo đã được cấp về mặt địa chỉ nhưng chưa có trang vật lý tại thời điểm truy cập.

Nếu điều kiện hợp lệ và còn tài nguyên, kernel có thể cập nhật bảng trang rồi cho lệnh thực hiện lại. Chương trình có thể **không biết** đã xảy ra một page fault.

### 7.3. Khi page fault là lỗi thực sự

Nếu chương trình truy cập địa chỉ không được phép hoặc quyền truy cập vi phạm mà kernel không thể khắc phục, OS có thể gửi tín hiệu/báo ngoại lệ hoặc chấm dứt tiến trình. Trên hệ Unix-like, lỗi truy cập bộ nhớ thường liên hệ tới tín hiệu như `SIGSEGV` hoặc `SIGBUS` tùy nguyên nhân.

Nhưng **không phải mọi page fault đều tạo `SIGSEGV`**; cũng không phải mọi lỗi truy cập đều được biểu diễn giống hệt giữa hệ điều hành.

### 7.4. Page fault khác TLB miss

**TLB** là bộ nhớ đệm địa chỉ dịch. Một **TLB miss** có thể được xử lý bằng cách tra bảng trang theo cơ chế CPU, **không nhất thiết** chuyển vào kernel như một page fault.

Ở vài kiến trúc/cấu hình, TLB miss có thể dẫn tới trap/phần mềm xử lý riêng. Do đó không được đồng nhất “TLB không tìm thấy entry” với “chương trình truy cập trang không hợp lệ”.

### 7.5. Liên hệ tới hiệu năng

Page fault có thể chỉ cần cấp trang hoặc có thể cần đọc từ lưu trữ, gây độ trễ lớn hơn nhiều so với truy cập RAM thông thường. Vì vậy chương trình có những vòng truy cập dữ liệu lớn có thể nhạy với **mẫu truy cập bộ nhớ**, page working set, cache và chính sách paging.

Số lần page fault là một tín hiệu hiệu năng **cần diễn giải theo loại fault**, không thể coi mọi fault là bug.

## 8. System call: yêu cầu dịch vụ, không chỉ là một “lỗi”

Các chương trình người dùng thường không được tự thay bảng trang của kernel, điều khiển trực tiếp mọi thiết bị hoặc tự cấp phát tài nguyên hệ điều hành tùy ý. Thay vào đó, chúng dùng **system call** để yêu cầu dịch vụ có kiểm soát.

Một system call có thể thực hiện:

- Đọc hoặc ghi vào file descriptor.
- Tạo, kết thúc hoặc điều khiển tiến trình/luồng.
- Cấp phát hoặc thay đổi ánh xạ bộ nhớ ảo.
- Gửi/nhận dữ liệu mạng.
- Chờ tín hiệu, bộ định thời hoặc điều kiện I/O.

### 8.1. Đường đi khái quát

```text
Ứng dụng gọi API đọc dữ liệu
        |
        v
Thư viện runtime / libc chuẩn bị tham số
        |
        v
Lệnh / cơ chế vào kernel theo ABI
        |
        v
Kernel kiểm tra tham số, quyền, đối tượng
        |
        +--> thao tác hoàn thành ngay
        |          |
        |          v
        |       trả kết quả
        |
        +--> cần chờ thiết bị / dữ liệu / khóa
                   |
                   v
              tiến trình có thể bị block
                   |
                   v
         kernel đánh thức khi có điều kiện
                   |
                   v
               trả kết quả
```

Ví dụ:

```python
def read_first_line(path: str) -> str:
    with open(path, "r", encoding="utf-8") as stream:
        return stream.readline()
```

Đây là mã Python cấp ứng dụng. `open` và `readline` có thể dẫn tới các system call ở tầng dưới, nhưng **không nhất thiết mỗi lời gọi Python tương ứng chính xác một system call**: thư viện có bộ đệm, giải mã ký tự và các lớp trừu tượng khác.

### 8.2. Trap chủ đích và lệnh dành riêng cho system call

Những kiến trúc khác nhau dùng cơ chế riêng cho entry vào kernel, chẳng hạn `syscall` trên một số cấu hình x86-64, `SVC` trên ARM, hay `ecall` trên RISC-V. Trong tài liệu lịch sử, nhiều hệ thống mô tả system call như một loại **software interrupt** hoặc **trap**.

Điểm chung là **chương trình chủ động yêu cầu** chuyển qua ranh giới đặc quyền theo giao thức được quy định. Không nên gộp toàn bộ system call hiện đại vào mô hình “thiết bị phát IRQ”, vì nguồn và cơ chế khác nhau.

### 8.3. Kiểm tra quyền và dữ liệu không tin cậy

Kernel cần đối xử với đối số từ user mode như **đầu vào cần kiểm tra**: địa chỉ bộ nhớ, số hiệu đối tượng, quyền đọc/ghi và các điều kiện hợp lệ. User mode không được dùng system call để bỏ qua mô hình phân quyền.

Một system call hợp lệ về cú pháp vẫn có thể thất bại vì file không tồn tại, thiếu quyền, hết tài nguyên hoặc I/O lỗi. Chuyển được sang kernel **không đồng nghĩa** thao tác chắc chắn thành công.

### 8.4. System call, chuyển mode và context switch

| Khái niệm | Điều gì thay đổi? | Có bắt buộc thay tiến trình? |
| --- | --- | --- |
| Chuyển user → kernel | Cấp đặc quyền/đường thực thi thay đổi theo kiến trúc. | **Không.** |
| System call | Ứng dụng yêu cầu dịch vụ, thường qua kernel entry. | **Không.** |
| CPU interrupt/exception | CPU chuyển tới đường xử lý theo loại sự kiện. | **Không.** |
| Context switch | OS ngừng chạy một nhiệm vụ và tiếp tục một nhiệm vụ khác, lưu/khôi phục trạng thái phù hợp. | Thường đổi task/thread; không nhất thiết đổi address space nếu là hai luồng cùng tiến trình. |

Một system call đọc dữ liệu có thể chặn tiến trình, tạo cơ hội context switch; nhưng một system call rất nhanh có thể trở về **cùng tiến trình** mà không cần đổi nhiệm vụ.

## 9. Ngắt bộ định thời và lập lịch CPU

Nếu một tiến trình tính toán dài không tự nhường CPU, làm sao hệ điều hành vẫn có cơ hội điều phối tiến trình khác? **Ngắt bộ định thời** là một cơ chế quan trọng.

### 9.1. Từ timer tới scheduler

```mermaid
flowchart TD
    RUN["Task A đang chạy"] --> TIMER["Timer event / timer interrupt"]
    TIMER --> K["Kernel xử lý thời gian, công việc đến hạn"]
    K --> DECIDE{"Có cần lập lịch lại?"}
    DECIDE -->|Không| RESUME["Quay lại Task A"]
    DECIDE -->|Có| SAVE["Bảo toàn ngữ cảnh Task A"]
    SAVE --> PICK["Bộ lập lịch chọn task phù hợp"]
    PICK --> NEXT["Chạy task tiếp theo"]
```

Tùy hệ điều hành, chính sách lập lịch và loại timer, một sự kiện timer có thể kích hoạt việc cập nhật accounting, chạy timer đã đến hạn, đánh thức task hoặc xem xét lịch lại. **Không phải mọi timer interrupt đều buộc context switch**.

### 9.2. Timeslice là chính sách, không phải toàn bộ bản chất interrupt

Trong nhiều hệ điều hành chia sẻ thời gian, scheduler có thể chia CPU thành các khoảng thực thi (*time quantum/timeslice*), rồi cân nhắc luân chuyển giữa các runnable tasks.

Tuy nhiên:

- Không có quantum cố định bắt buộc trên mọi hệ điều hành hoặc lớp tác vụ.
- Một số kernel có mô hình tickless hoặc timer được lập lịch theo thời điểm cần thiết, không bắt buộc ngắt với chu kỳ cố định liên tục.
- Task có thể tự block, nhường CPU hoặc bị preempt vì lý do khác ngoài hết quantum.

Ngắt timer cung cấp **cơ hội để OS phản ứng với thời gian**, còn thuật toán lập lịch quyết định thực thi task nào.

### 9.3. Điều gì được lưu trong context switch?

Khi chuyển từ task A sang B, hệ điều hành cần bảo toàn những phần trạng thái mà B không được thay đổi thay A: thanh ghi, stack, thông tin lập lịch, và có thể trạng thái địa chỉ ảo hoặc phần mở rộng CPU.

Chi tiết lưu/khôi phục phụ thuộc kiến trúc, ABI, chính sách “lưu khi cần” và loại chuyển đổi. Một số trạng thái khác như cache CPU hoặc TLB có thể chịu ảnh hưởng hiệu năng mà không được “sao chép nguyên bộ” theo cách giải thích nhập môn.

### 9.4. Khái niệm “preemption”

**Preemption** là việc hệ điều hành có thể lấy lại quyền thực thi từ một task tại điểm cho phép, không cần task tự gọi một hàm nhường CPU.

Một interrupt có thể giúp kernel lấy được quyền điều khiển; nhưng quyết định preempt còn phụ thuộc **độ ưu tiên, trạng thái nhân, preemption policy, interrupt mask và ràng buộc đồng bộ**.

Trong hệ thống thời gian thực, khả năng dự đoán độ trễ và các đoạn không thể preempt có thể quan trọng hơn thông lượng tối đa.

## 10. I/O theo ngắt: từ thiết bị đến tiến trình chờ

Giả sử một tiến trình gọi đọc dữ liệu từ thiết bị và dữ liệu chưa sẵn sàng:

1. Tiến trình gửi yêu cầu I/O qua driver/kernel.
2. Kernel có thể đưa tiến trình vào trạng thái **chờ**, cho task khác chạy.
3. Thiết bị hoặc controller hoàn tất một phần công việc.
4. Thiết bị **báo hoàn tất/sẵn sàng** bằng interrupt hoặc cơ chế thông báo thích hợp.
5. Driver/kernel xử lý trạng thái thiết bị, cập nhật hàng đợi.
6. Kernel **đánh thức** tiến trình hoặc công bố điều kiện I/O.
7. Scheduler đưa tiến trình trở lại CPU khi phù hợp.
8. Tiến trình đọc kết quả hoặc xử lý lỗi từ I/O.

```text
Task A: yêu cầu đọc ----------- chờ ------------- tiếp tục
                    |              ^                ^
                    v              |                |
Thiết bị:        thực hiện I/O ---- hoàn thành        |
                                     |               |
                                     v               |
Kernel:                         handler / wake -----+
```

Đây là một trường hợp **đồng bộ hóa giữa phần mềm và thiết bị**, không phải giả định “ngắt làm chương trình A chạy ngay lập tức”. CPU còn có thể đang xử lý task ưu tiên khác.

### 10.1. “I/O hoàn tất” khác “dữ liệu đã được ứng dụng xử lý”

Một NIC có thể đã ghi gói vào vùng bộ đệm mà driver quản lý và báo bằng ngắt. Nhưng:

- Kernel còn phải xử lý descriptor/hàng đợi, giao thức và phân loại gói.
- Socket của ứng dụng có thể chưa được lập lịch để đọc.
- Ứng dụng có thể không muốn đọc hoặc đọc không kịp.
- Dữ liệu có thể bị loại theo chính sách hoặc vì bộ đệm quá tải.

Vì vậy **thông báo phần cứng hoàn tất** và **callback ứng dụng thành công** là hai cột mốc khác nhau.

### 10.2. Đọc có chặn và không chặn

- **Blocking I/O:** thao tác có thể khiến task đang gọi phải chờ cho đến khi có dữ liệu, hoàn tất, lỗi hoặc sự kiện ngắt chờ khác theo API.
- **Nonblocking I/O:** thao tác có thể trả ngay với trạng thái “chưa sẵn sàng” hoặc trả phần dữ liệu hiện có, để ứng dụng quay lại sau.
- **Asynchronous I/O/completion API:** ứng dụng đăng ký hoặc phát yêu cầu và nhận tín hiệu hoàn tất theo API.

Các thuật ngữ có nhiều chi tiết theo OS/thư viện. Một socket nonblocking **không tự tương đương** với `async/await`; còn `async/await` là cú pháp runtime ngôn ngữ có thể xây trên nhiều cơ chế I/O.

## 11. Polling, ngắt và DMA không phải ba lựa chọn thay thế hoàn toàn

### 11.1. Polling

CPU hoặc phần mềm định kỳ kiểm tra trạng thái thiết bị:

```text
kiểm tra status
  nếu chưa xong: kiểm tra lại
  nếu xong: xử lý kết quả
```

Ưu điểm có thể là ít overhead chuyển ngắt khi sự kiện xuất hiện liên tục; nhược điểm là tiêu tốn CPU nếu liên tục hỏi mà ít việc. Polling có thể chủ động **ngủ một khoảng** hoặc theo lịch thay vì busy-wait vô hạn.

### 11.2. Interrupt-driven I/O

Thiết bị báo khi có việc; handler bắt đầu quy trình xử lý hoặc đánh thức tầng khác. Cách này giúp CPU không phải thăm dò liên tục khi nhàn rỗi, nhưng mỗi ngắt tạo overhead liên quan đến chuyển quyền điều khiển, bảo vệ trạng thái và xử lý driver.

Khi tốc độ sự kiện rất cao, số lượng IRQ có thể trở thành vấn đề và OS/driver có thể chuyển sang **batching, coalescing hoặc polling theo đợt**.

### 11.3. DMA (Direct Memory Access)

**DMA** cho phép một thiết bị/controller truyền dữ liệu giữa thiết bị và bộ nhớ theo cơ chế do hệ thống quy định, giảm nhu cầu CPU trực tiếp sao chép từng đơn vị dữ liệu.

```text
CPU: thiết lập buffer/descriptor, ra lệnh I/O
          |
          v
Device/DMA: chuyển dữ liệu tới/từ vùng nhớ được cấp quyền
          |
          v
Device/Controller: báo hoàn tất hoặc trạng thái
          |
          v
Driver: xử lý metadata, đồng bộ buffer và thông báo lên tầng trên
```

**DMA và ngắt bổ sung nhau:** DMA giải quyết **đường đi dữ liệu**; ngắt có thể là **đường báo hoàn tất**. DMA không bắt buộc luôn phát IRQ cho từng thao tác và IRQ không đồng nghĩa thiết bị đã dùng DMA.

### 11.4. Bảng đối chiếu

| Cơ chế | Ý tưởng chính | Điểm cần lưu ý |
| --- | --- | --- |
| Busy polling | CPU kiểm tra liên tục cho tới khi xong. | Độ trễ có thể thấp nhưng hao CPU. |
| Polling định kỳ | Kiểm tra theo chu kỳ hoặc sau khi ngủ. | Đánh đổi độ trễ với chi phí thăm dò. |
| Interrupt | Thiết bị/controller tạo thông báo cần xử lý. | Có overhead interrupt; cần mask, priority, acknowledge. |
| DMA | Thiết bị chuyển dữ liệu không cần CPU thao tác từng byte. | Cần cấp quyền vùng nhớ, xử lý cache/coherency và bảo vệ thiết bị. |
| Completion queue | Driver/runtime ghi kết quả vào hàng đợi được kiểm tra/nhận. | Có thể dùng polling, interrupt hoặc phối hợp. |

### 11.5. Tại sao mạng tốc độ cao có thể dùng hybrid?

Khi ít gói, ngắt giúp tiết kiệm công sức thăm dò. Khi hàng đợi gói rất dày, xử lý từng gói bằng một IRQ có thể tạo overhead lớn; driver có thể **giảm phát ngắt rồi polling một lô gói** trong giới hạn ngân sách.

Đây là một mẫu thích nghi theo workload. Kết luận cụ thể phụ thuộc NIC, driver và OS, không thể chỉ nhìn chữ “interrupt-driven” để đoán hiệu năng.

## 12. Handler ngắt: cần ngắn, phù hợp ngữ cảnh

**Interrupt Service Routine** (ISR) hoặc handler ngắt là mã thực thi khi kernel/firmware xử lý một sự kiện ngắt. Nguyên tắc thiết kế thường là **hoàn thành phần việc tối thiểu có tính khẩn cấp**, rồi đẩy những việc dài sang ngữ cảnh phù hợp.

### 12.1. Công việc thường cần xử lý sớm

Tùy thiết bị và cơ chế:

- Xác định nguồn ngắt thực sự.
- Đọc hoặc xác nhận một thanh ghi trạng thái.
- Acknowledge/mask nguồn ngắt theo đúng giao thức.
- Ghi nhận descriptor hay hoàn tất vào hàng đợi.
- Lên lịch một công việc sẽ thực hiện sau.

Không phải mọi thiết bị cần tất cả bước trên; **thứ tự acknowledge và cách quên trạng thái** rất quan trọng và do phần cứng quy định.

### 12.2. Vì sao không nên làm việc quá lâu trong hard IRQ?

Ở nhiều kernel, hard-interrupt context có những ràng buộc như:

- Không được thực hiện thao tác có thể **ngủ/chờ** theo cách dành cho thread thông thường.
- Khó hoặc không an toàn khi dùng những API cấp phát/khóa vốn có thể block.
- Một số nguồn ngắt khác hoặc preemption có thể bị hạn chế theo mức priority/mask.
- Handler dài tăng độ trễ cho các sự kiện khác.

Những quy tắc chính xác phụ thuộc OS, kiến trúc và **ngữ cảnh handler**. Trên Linux thông thường, hard IRQ handler khác **threaded IRQ**; không nên áp mọi hạn chế của hard IRQ lên handler đã được chuyển sang thread.

### 12.3. Xử lý trì hoãn

```mermaid
flowchart LR
    IRQ["Hard IRQ entry"] --> FAST["Acknowledge / ghi nhận tối thiểu"]
    FAST --> QUEUE["Đưa việc tiếp vào cơ chế trì hoãn"]
    QUEUE --> WORK["Thread/worker/softirq hoặc cơ chế phù hợp"]
    WORK --> WAKE["Cập nhật trạng thái / đánh thức consumer"]
```

Các hệ thống có nhiều thuật ngữ: *top half/bottom half*, softirq, tasklet, workqueue, threaded interrupt, DPC, deferred procedure call... Chúng **không hoàn toàn tương đương** về khả năng sleep và ưu tiên; không nên dùng lẫn tên API giữa các OS.

### 12.4. Pseudocode handler và worker

```text
on_interrupt():
    status = device.read_status()
    if status indicates relevant event:
        acknowledge_interrupt_according_to_device_protocol()
        queue_deferred_work()
    return_from_interrupt()

deferred_worker():
    while work_available_and_within_budget:
        process_completed_descriptors()
    notify_waiting_consumer_if_needed()
```

Đây là **pseudocode**, không phải đoạn driver chạy được: thanh ghi, barrier, memory ordering, cách acknowledge và API đưa việc vào queue cần được triển khai theo tài liệu thiết bị/OS.

### 12.5. Vì sao race condition có thể phát sinh?

Handler và worker có thể chạy xen kẽ hoặc trên nhiều lõi, cùng truy cập hàng đợi/descriptors. Ví dụ:

1. Worker kiểm tra hàng đợi rỗng.
2. Thiết bị ghi thêm hoàn tất và phát ngắt.
3. Handler báo có việc, worker chuẩn bị tắt thông báo.
4. Nếu thao tác kiểm tra/cập nhật không đồng bộ đúng, một thông báo có thể bị **mất**.

Để tránh lỗi, phải có **giao thức trạng thái và memory ordering** đúng với phần cứng/driver, không chỉ thêm một biến Boolean tùy tiện.

## 13. Mặt nạ ngắt, ưu tiên và ngắt lồng nhau

Không phải mọi ngắt đều được xử lý ngay khi nguồn phát tín hiệu. CPU/controller có quy tắc về:

- **Masking:** một số nguồn có thể bị tạm chặn/tắt nhận.
- **Priority:** ưu tiên giữa các sự kiện đang chờ.
- **Pending state:** sự kiện được ghi nhận để xử lý khi đủ điều kiện.
- **Nesting:** handler đang chạy có thể bị một sự kiện ưu tiên khác ngắt theo quy tắc kiến trúc/OS.

### 13.1. Mask không đồng nghĩa xóa sự kiện

Tùy controller, một IRQ bị mask có thể vẫn được ghi là pending để xử lý sau; ở cơ chế khác, việc báo lại phụ thuộc trạng thái thiết bị và kiểu tín hiệu. Không được suy rằng “mask 10 ms thì mất tất cả sự kiện” hoặc “chắc chắn nhận được đúng 10 sự kiện sau khi bật lại”.

### 13.2. Edge-triggered và level-triggered

Hai cơ chế phổ biến:

- **Edge-triggered:** nhận biết một **chuyển trạng thái** của tín hiệu.
- **Level-triggered:** nguồn ngắt được xem là đang yêu cầu xử lý khi **mức tín hiệu còn được giữ**.

Hậu quả thiết kế:

- Với level-triggered, nếu handler chưa xử lý nguyên nhân khiến tín hiệu còn ở mức yêu cầu, ngắt có thể tiếp tục được báo.
- Với edge-triggered, nếu quy trình xử lý/lưu trạng thái không đúng, một chuyển tiếp có thể bị bỏ lỡ.

Thiết bị dùng cơ chế MSI có đặc điểm khác dây tín hiệu truyền thống, nên không nên giản lược mọi IRQ thành một chân điện có cạnh/mức.

### 13.3. Interrupt storm

**Interrupt storm** là tình huống số lượng ngắt quá lớn hoặc nguồn ngắt lặp lại bất thường khiến CPU dành quá nhiều thời gian xử lý IRQ. Nguyên nhân có thể do:

- Thiết bị liên tục báo một trạng thái chưa được acknowledge đúng.
- Tải I/O quá cao không có cơ chế batching.
- Driver xử lý không đúng kiểu tín hiệu hoặc hàng đợi.
- Lỗi phần cứng hoặc cấu hình.

Phản ứng cần dựa trên bằng chứng: xem IRQ rate, nguồn/ngắt, log driver, coalescing và trạng thái thiết bị. Tắt ngắt bừa bãi có thể làm mất khả năng xử lý I/O.

### 13.4. Ngắt không mask được và sự kiện nghiêm trọng

Một số kiến trúc có **NMI** (*non-maskable interrupt*) hoặc các sự kiện lỗi cấp cao không chịu cùng quy tắc mask với IRQ thông thường. Các sự kiện này thường được dành cho tình huống cần ưu tiên đặc biệt.

Tên “non-maskable” không có nghĩa **bất kỳ mã NMI nào cũng an toàn làm mọi thao tác**; ngữ cảnh xử lý còn hạn chế hơn và phụ thuộc kiến trúc.

## 14. Độ trễ ngắt và bài toán thời gian thực

Để đánh giá hệ thống phản ứng đúng hạn, cần phân biệt một vài đại lượng:

- **Interrupt latency:** thời gian từ sự kiện đủ điều kiện đến khi CPU bắt đầu handler tương ứng, theo định nghĩa đo cụ thể.
- **Handler execution time:** thời gian thực thi phần xử lý tương ứng.
- **Wakeup/scheduling latency:** thời gian từ khi task được đánh thức đến lúc được chạy.
- **End-to-end response time:** thời gian từ sự kiện vật lý đến khi ứng dụng hoàn tất phản ứng cần thiết.

Một mô hình gần đúng:

\[
T_{\text{response}}
=T_{\text{irq-latency}}
+T_{\text{kernel-work}}
+T_{\text{queue/wakeup}}
+T_{\text{app-work}},
\]

trong đó những hạng có thể chồng lấn hoặc đo ở điểm khác nhau tùy kiến trúc. Đây là **mô hình phân rã để phân tích**, không phải công thức tính chính xác cho mọi ứng dụng.

### 14.1. Trung bình thấp chưa đủ cho deadline cứng

Một hệ thống có độ trễ trung bình 0,1 ms nhưng đôi khi dừng 500 ms có thể không đáp ứng yêu cầu điều khiển thiết bị phải phản ứng trong 2 ms.

Với hệ thống thời gian thực, cần xem:

- Độ trễ **tệ nhất theo mô hình/điều kiện đã định**.
- Tính ưu tiên và các vùng không cho preempt.
- Khả năng task ưu tiên cao bị kẹt bởi khóa hoặc tài nguyên ưu tiên thấp.
- Interrupt masking, nesting và thời gian handler.
- Lượng công việc được trì hoãn sang task.

### 14.2. Priority inversion

Một task ưu tiên cao cần khóa do task ưu tiên thấp giữ. Trong khi ấy task ưu tiên trung bình chiếm CPU khiến task thấp không được chạy để nhả khóa. Kết quả là task ưu tiên cao phải chờ lâu dù không có nhiều công việc tính toán.

Đây là **priority inversion**, có thể cần các kỹ thuật như **priority inheritance** ở hệ thống phù hợp. Ngắt ưu tiên cao **không tự giải quyết** mọi quan hệ chờ khóa của task.

### 14.3. Interrupt affinity và nhiều lõi

Trên hệ đa lõi, hệ điều hành/controller có thể định tuyến một số nguồn ngắt tới lõi cụ thể hoặc nhóm lõi (*interrupt affinity*). Chọn phân phối hợp lý có thể giúp locality/cache và cân bằng tải; chọn sai có thể tạo một lõi bị quá tải.

Tuy nhiên, thiết lập affinity là quyết định hiệu năng của hệ thống thực tế, không có cấu hình “mỗi IRQ một lõi” luôn tốt.

## 15. Sự kiện trong hệ điều hành: từ IRQ tới đối tượng chờ

Ứng dụng thông thường không nhận **IRQ phần cứng trực tiếp**. Hệ điều hành xây các lớp trừu tượng để chương trình chờ những điều kiện như:

- Một file descriptor có thể đọc/ghi mà không phải block theo điều kiện hiện tại.
- Một tác vụ I/O hoàn tất.
- Một bộ định thời đạt hạn.
- Một tiến trình con đổi trạng thái.
- Một sự kiện đồng bộ hoặc thông điệp đến.

### 15.1. Kernel có thể đánh thức tiến trình, không chạy callback ứng dụng trong ISR

Một đường đi ví dụ:

```text
Card mạng có gói mới
       |
       v
Phần cứng/driver xử lý interrupt hoặc cơ chế hoàn tất
       |
       v
Network stack đặt dữ liệu vào socket receive queue
       |
       v
Kernel đánh dấu socket có thể đọc / đánh thức nơi đang chờ
       |
       v
Scheduler cho tiến trình người dùng chạy
       |
       v
Runtime/event loop gọi handler của ứng dụng
```

Giữa IRQ và callback có thể có **hàng đợi, giao thức, scheduler, chuyển ngữ cảnh và thời gian chờ**. Không nên coi callback ứng dụng như “ISR viết bằng Python”.

### 15.2. Readiness khác completion

- **Readiness:** thông báo một đối tượng I/O hiện có điều kiện cho thao tác, ví dụ socket **có thể đọc** mà không phải đợi vô hạn tại thời điểm quan sát. Nó **không cam kết** một lệnh đọc cụ thể luôn lấy được toàn bộ thông điệp ứng dụng.
- **Completion:** thông báo một yêu cầu I/O đã gửi trước đó **hoàn thành hoặc trả kết quả/lỗi**.

Một API có thể sử dụng readiness, completion hoặc kết hợp. Các cơ chế như `select`, `poll`, `epoll`, `kqueue`, IOCP và nhiều API I/O khác có ngữ nghĩa riêng; không nên đánh đồng chúng.

### 15.3. Level-triggered và edge-triggered ở API readiness

Một số API readiness có thể hỗ trợ:

- **Level-triggered:** tiếp tục báo khi điều kiện còn đúng.
- **Edge-triggered:** báo khi trạng thái chuyển sang sẵn sàng theo quy tắc API.

Đây là thuật ngữ **cấp API ứng dụng**, có liên hệ ý tưởng với tín hiệu phần cứng nhưng **không đồng nghĩa** cấu hình IRQ edge/level của thiết bị.

Trong các API edge-triggered, người lập trình thường phải đọc/ghi đến điều kiện “chưa sẵn sàng” theo hướng dẫn để không bỏ sót dữ liệu còn nằm trong hàng đợi. Quy tắc cụ thể thuộc tài liệu API.

## 16. Event loop: phản ứng với sự kiện trong chương trình

**Event loop** là vòng điều phối:

1. Kiểm tra tác vụ/callback đã sẵn sàng.
2. Chờ hoặc nhận thông báo I/O/timer nếu chưa có việc phù hợp.
3. Chọn và thực thi một callback/bước coroutine.
4. Cập nhật trạng thái hàng đợi rồi lặp.

```mermaid
flowchart TD
    A["Event loop"] --> B{"Có callback/task sẵn sàng?"}
    B -->|Có| C["Thực thi một đơn vị công việc"]
    C --> A
    B -->|Không| D["Chờ I/O, timer hoặc notification"]
    D --> E["Đánh dấu sự kiện sẵn sàng"]
    E --> A
```

### 16.1. Mô phỏng event loop đơn giản bằng Python

```python
from collections import deque
from collections.abc import Callable


def run_events(actions: list[Callable[[], None]]) -> None:
    queue = deque(actions)
    while queue:
        callback = queue.popleft()
        callback()


events: list[str] = []


def on_key() -> None:
    events.append("KEY")


def on_network() -> None:
    events.append("NETWORK")


run_events([on_key, on_network])
assert events == ["KEY", "NETWORK"]
```

Đây chỉ là **mô phỏng hàng đợi callback**: chưa có sleep, I/O multiplexing, timer, scheduler, cancellation hoặc đa luồng. Mục tiêu là thấy một callback được gọi vì **nằm trong hàng đợi phần mềm**, không phải vì CPU tự nhảy vào hàm Python mỗi khi thiết bị gửi IRQ.

### 16.2. Callback có thể chạy ở thread của event loop

Trong nhiều framework GUI/async, callback chạy trên một **thread xử lý event loop**. Nếu một callback tính toán đồng bộ quá lâu, các event khác phải chờ.

```python
def slow_callback() -> None:
    total = 0
    for i in range(5_000_000):
        total += i
    # Không nhường quyền điều phối cho event loop trong vòng lặp này.
```

Sự kiện phần cứng vẫn có thể được kernel nhận và buffer, nhưng **UI hoặc coroutine khác không nhất thiết được xử lý kịp** nếu event loop bị chặn trong callback.

### 16.3. Event queue có thể đầy

Nếu tốc độ sự kiện tới lớn hơn tốc độ callback xử lý, hàng đợi có thể tăng hoặc bắt đầu loại/gộp sự kiện theo chính sách. Đây là bài toán **backpressure**.

Sự kiện đến “một lần” không đồng nghĩa ứng dụng nhận đủ, theo thứ tự mong muốn hoặc không có trùng lặp. Khi thông điệp có ý nghĩa nghiệp vụ, cần xác định **delivery guarantee**, định danh sự kiện, retry và idempotency theo giao thức.

## 17. `async/await` không phải câu lệnh bật/tắt interrupt

Trong Python và nhiều ngôn ngữ, `async/await` là mô hình tổ chức **coroutine** và sự phối hợp việc chờ kết quả. Nó không tạo phần cứng ngắt mới cho mỗi `await`.

### 17.1. Ví dụ `asyncio` có timer của runtime

```python
import asyncio


async def job(name: str, delay: float) -> str:
    await asyncio.sleep(delay)
    return name


async def main() -> list[str]:
    results = await asyncio.gather(
        job("A", 0.01),
        job("B", 0.02),
    )
    return results


assert asyncio.run(main()) == ["A", "B"]
```

`asyncio.sleep` cho phép coroutine tạm nhường điều phối, để event loop xử lý những công việc khác tới lúc timer của runtime đến hạn. **Không có bảo đảm rằng mọi `await` sẽ gọi system call hoặc sinh IRQ**, và thời gian sleep thực tế có thể dài hơn yêu cầu.

### 17.2. Coroutine và thread khác nhau

- **Coroutine:** một đơn vị công việc có thể tạm dừng/tái tiếp tục tại những điểm được mô hình async cho phép; thường do event loop điều phối.
- **Thread hệ điều hành:** một ngữ cảnh thực thi có thể được scheduler nhân cấp CPU và preempt tại những điểm thích hợp.

Một event loop có thể chạy trong một thread, hoặc nhiều thread cùng sở hữu những event loop khác nhau theo framework. **Nhiều coroutine** không tự có nghĩa **nhiều lõi chạy song song**.

### 17.3. `await` không bảo đảm mã xung quanh là atomic

```python
import asyncio


async def update_balance(state: dict[str, int]) -> None:
    value = state["balance"]
    await asyncio.sleep(0)
    state["balance"] = value + 1
```

Nếu hai coroutine cùng gọi hàm trên với cùng `state`, cả hai có thể đọc giá trị cũ trước `await` rồi cùng ghi `value + 1`, gây **lost update**. Đây là ví dụ race ở cấp coroutine.

Giải pháp có thể là khóa async, thực thi tuần tự qua một owner hoặc cập nhật có điều kiện trong DB tùy nguồn trạng thái. **Tính bất đồng bộ không xóa bài toán đồng bộ**.

### 17.4. I/O event và phần cứng có thể không có quan hệ một–một

Một runtime async có thể:

- Dùng API readiness/completion của kernel.
- Dùng thread pool cho một loại thao tác blocking.
- Dùng timer phần mềm.
- Lập lịch callback ngay trong hàng đợi.

Không thể suy từ tên hàm `await something()` rằng dưới đó có **một IRQ tương ứng**, hoặc mọi mã async đều tránh blocking I/O nếu thư viện triển khai không thích hợp.

## 18. Signal của tiến trình: thông báo cấp OS, không đồng nhất IRQ

Trên các hệ Unix-like, **signal** là cơ chế thông báo tới tiến trình/thread về một số sự kiện hoặc yêu cầu. Ví dụ `SIGINT` thường xuất hiện khi người dùng yêu cầu ngắt chương trình từ terminal; `SIGTERM` thường được dùng để yêu cầu chấm dứt có kiểm soát.

### 18.1. Một nguồn signal không nhất thiết là interrupt từ thiết bị

Signal có thể được tạo bởi:

- Hành động terminal/người dùng theo quy tắc driver.
- Một tiến trình khác gửi signal theo quyền thích hợp.
- Kernel phát hiện điều kiện lỗi hoặc sự kiện liên quan đến tiến trình.
- Một API timer hoặc cơ chế OS.

Vì vậy **signal là đối tượng điều khiển của OS**, không phải chính IRQ vector của CPU. Một signal cũng không bảo đảm xuất hiện ngay khi thiết bị tạo ngắt liên quan.

### 18.2. Python handler cho `SIGINT`

```python
import signal


stop_requested = False


def handle_sigint(signum, frame) -> None:
    global stop_requested
    stop_requested = True


# Ví dụ minh họa, không cài signal handler khi chỉ đọc tài liệu.
# signal.signal(signal.SIGINT, handle_sigint)
```

Trên CPython, Python-level signal handlers có cơ chế được runtime kiểm tra/thực thi ở những điểm phù hợp, thường bởi main thread của main interpreter. **Không thể coi hàm Python handler là hard IRQ ISR chạy trực tiếp tại thời điểm điện tử của thiết bị**.

### 18.3. Quy tắc signal handler phụ thuộc môi trường

Trong mã C/POSIX, asynchronous signal handler chịu những hạn chế nghiêm ngặt về thao tác an toàn (*async-signal-safe*). Không nên gọi tùy tiện mọi hàm thư viện, cấp phát hoặc khóa trong signal handler.

Python có mô hình signal riêng, khác với handler C ở mức thấp. Khi cần dừng một chương trình an toàn, hướng thường tốt là **đánh dấu yêu cầu dừng và thực hiện cleanup trong luồng điều khiển phù hợp**, thay vì làm mọi I/O phức tạp ngay trong signal handler.

### 18.4. Không phải mọi sự kiện lỗi người dùng đều do signal

Windows có những cơ chế như structured exception handling và API thông báo/điều khiển riêng. Thao tác JavaScript trong trình duyệt có thể nhận `AbortSignal`, nhưng `AbortSignal` không phải POSIX `SIGINT` và cũng không phải CPU interrupt.

**Tên gần giống không tạo ra cùng bảo đảm về timing, thread hay cleanup.**

## 19. Ngoại lệ ngôn ngữ lập trình và ngoại lệ CPU

Một chương trình có thể sử dụng `try/except`, `try/catch` hoặc cơ chế Result/Either để mô hình hóa lỗi. Chúng thường chạy **trên runtime/language semantics**, không nhất thiết liên hệ trực tiếp một ngoại lệ do phần cứng phát ra.

### 19.1. Ngoại lệ runtime

```python
def parse_quantity(text: str) -> int:
    value = int(text)
    if value < 1:
        raise ValueError("Số lượng phải dương")
    return value


try:
    result = parse_quantity("khong-hop-le")
except ValueError:
    result = None

assert result is None
```

Phép `int("khong-hop-le")` được runtime thư viện xử lý và ném `ValueError` theo quy tắc Python. Không cần giả định CPU phải tạo fault.

### 19.2. Hardware fault có thể được chuyển thành tín hiệu hoặc exception cấp OS

Một lệnh native truy cập bộ nhớ sai có thể tạo ngoại lệ CPU; OS sau đó quyết định gửi signal hoặc chuyển tới cơ chế ngoại lệ phù hợp. Tùy môi trường, runtime có thể sử dụng một số cơ chế để xử lý tình huống đặc thù, nhưng **không có ánh xạ đơn giản**:

```text
Mọi CPU exception  <=>  một Exception object của Python
```

Ví dụ segmentation fault của mã native thường **không được** khắc phục bằng `except ValueError` hay `except Exception` Python. Chương trình có thể bị kết thúc bởi OS.

### 19.3. Không dùng exception handler thay cho kiểm tra miền dữ liệu

Một hàm xử lý đơn mượn sách nên kiểm tra số lượng, quyền và tồn kho trước khi ghi DB. Bắt mọi exception rồi trả “thành công” sẽ che lỗi và có thể khiến dữ liệu bị hỏng.

Kiểm tra **kiểu, giá trị, quyền và bất biến nghiệp vụ** thuộc tầng ứng dụng; cơ chế CPU fault chủ yếu bảo vệ/khôi phục những vi phạm và điều kiện ở mức thực thi.

## 20. Từ bàn phím tới một sự kiện giao diện

Hãy theo dõi một tình huống khái quát:

1. Người dùng nhấn phím.
2. Bộ điều khiển bàn phím hoặc lớp giao tiếp ngoại vi ghi nhận dữ liệu đầu vào.
3. Hệ điều hành nhận thông báo thiết bị theo cơ chế phần cứng/driver thích hợp.
4. Driver nhập dữ liệu vào tầng input của OS, có thể qua buffer/hàng đợi.
5. Window system hoặc thư viện giao diện chuyển thông tin thành một **sự kiện phím**.
6. Ứng dụng nhận sự kiện qua event loop và gọi callback.

```text
Phím vật lý
    |
    v
Thiết bị / bộ điều khiển / driver
    |
    v
Kernel input subsystem
    |
    v
Window system / UI framework
    |
    v
Application event queue
    |
    v
on_key_pressed(...)
```

### 20.1. Vì sao ký tự không bằng mã phần cứng?

Một phím vật lý có thể tạo thông tin như scan code; chuyển thành ký tự còn phụ thuộc keyboard layout, tổ hợp phím, bộ gõ, dead key, IME và thiết lập ngôn ngữ.

Do vậy ứng dụng cần phân biệt **sự kiện phím vật lý** với **sự kiện nhập văn bản**. Đừng xử lý input Unicode bằng cách giả định “một IRQ = một ký tự UTF-8”.

### 20.2. Callback có thể trễ hơn sự kiện vật lý

Nếu event loop đang chạy tác vụ nặng hoặc UI thread bị chặn, sự kiện đã được OS ghi nhận nhưng callback vẫn chưa chạy. Đây là lỗi **độ trễ ứng dụng**, không nhất thiết nghĩa là phần cứng không phát ngắt.

Khi thiết kế UX, nên tránh xử lý tính toán dài trong thread giao diện và có cơ chế phản hồi/giới hạn sự kiện phù hợp.

## 21. Từ gói mạng tới handler ứng dụng

Một máy chủ TCP nhận dữ liệu:

```mermaid
flowchart TD
    W["Gói tin đi vào NIC"] --> N["NIC nhận dữ liệu / buffer / DMA"]
    N --> IRQ["Thông báo thiết bị, ngắt hoặc xử lý theo đợt"]
    IRQ --> D["Driver và network stack"]
    D --> S["Socket receive buffer và trạng thái đọc"]
    S --> R["Readiness/completion được kernel cung cấp"]
    R --> L["Runtime/event loop/worker"]
    L --> H["Xử lý yêu cầu trong ứng dụng"]
```

### 21.1. TCP là luồng byte, không phải “mỗi IRQ một request”

Một HTTP request có thể trải qua nhiều segment TCP; một lần `recv` có thể trả một phần yêu cầu hoặc nhiều byte nằm trong nhiều thông điệp ứng dụng. Phân khung thông điệp do HTTP hoặc giao thức ứng dụng quyết định.

Không thể viết hệ thống mạng đúng chỉ bằng quy tắc “nhận một IRQ thì xử lý một yêu cầu”.

### 21.2. Lỗi tầng dưới và phản ứng tầng trên

Các lỗi có thể xuất hiện ở nhiều tầng:

- NIC/driver có thể báo lỗi thiết bị.
- Network stack có thể bỏ gói hoặc xử lý retransmission.
- Socket API có thể báo timeout, reset hoặc trạng thái đóng.
- HTTP parser có thể báo request sai cú pháp.
- Ứng dụng có thể từ chối quyền hoặc dữ liệu sai nghiệp vụ.

Việc “CPU nhận interrupt thành công” **không bảo đảm** request của ứng dụng thành công. Hệ thống cần báo lỗi đúng tầng và có chiến lược retry/idempotency phù hợp.

### 21.3. Backpressure trong dịch vụ mạng

Nếu server nhận nhanh hơn khả năng xử lý, buffer và hàng đợi có thể tăng. Những cách bảo vệ gồm giới hạn số kết nối/request đang xử lý, giới hạn payload, timeout, điều chỉnh đọc và điều phối công việc.

Đó là quyết định của **kernel, runtime và ứng dụng**, không phải vấn đề một handler IRQ đơn lẻ có thể giải quyết.

## 22. Kết hợp sự kiện với cơ sở dữ liệu: thời điểm nào cần nhất quán?

Giả sử một máy chủ xử lý sự kiện “mượn sách” khi nhận request HTTP. Cần phân biệt:

- IRQ NIC: thông báo thiết bị có dữ liệu/hoàn tất.
- Socket readable: kernel cho ứng dụng biết có điều kiện I/O.
- HTTP request: framework đã phân tích được thông điệp.
- Domain event `BookBorrowed`: nghiệp vụ đã thay đổi thành công theo quy tắc.
- Message-broker event: một thông báo có thể được gửi sau khi giao dịch xác nhận.

### 22.1. Sự kiện kỹ thuật không phải sự kiện nghiệp vụ

Một IRQ hoàn tất I/O không chứng minh “đã mượn sách thành công”. Chỉ sau khi kiểm tra quyền, tồn kho và hoàn tất cập nhật dữ liệu đúng bất biến mới có cơ sở phát biểu sự kiện nghiệp vụ.

### 22.2. Không phát sự kiện nghiệp vụ “thành công” trước khi ghi bền vững

Nếu ứng dụng gửi thông báo “đã mượn sách” trước khi DB commit, sau đó commit thất bại, hệ thống khác có thể tin một sự kiện chưa từng được xác nhận.

Trong hệ thống phân tán, có thể cần cơ chế như **transactional outbox**, idempotency key hoặc workflow khôi phục, tùy đặc tả nhất quán. Các cơ chế đó giải quyết **tính đúng của luồng sự kiện nghiệp vụ**, không phải việc CPU có xử lý IRQ nhanh hay chậm.

### 22.3. Retry phải xét xử lý trùng

Một thông điệp có thể được gửi lại vì timeout dù thao tác trước đã thành công. Nếu server tạo thêm phiếu mỗi lần nhận thông điệp, dữ liệu có thể trùng.

Kiểu event và cơ chế giao nhận phải quy định **idempotency, thứ tự, ghi nhận đã xử lý và mức bảo đảm giao nhận**. Khả năng phản ứng với event không tự đồng nghĩa xử lý chính xác một lần.

## 23. Trục thời gian: từ IRQ đến ứng dụng

Để tránh nói chung chung rằng “sự kiện xảy ra ngay”, hãy đặt ra các mốc thời gian:

```text
t0  Thiết bị có dữ liệu mới
 |
t1  CPU nhận ngắt đủ điều kiện
 |
t2  Handler bắt đầu; driver xử lý trạng thái tối thiểu
 |
t3  Kernel đưa dữ liệu/điều kiện vào hàng đợi I/O
 |
t4  Tiến trình đang chờ được đánh dấu runnable
 |
t5  Scheduler thực sự cho tiến trình đó chạy
 |
t6  Event loop nhận thông báo và dispatch callback
 |
t7  Callback hoàn tất xử lý ứng dụng
```

Không phải đường đi nào cũng có tất cả bước trên: có thể không có IRQ trên đường mà ứng dụng quan sát, có thể polling, và một số bước có thể chồng lấn trên nhiều lõi. Mô hình này chỉ giúp đặt **câu hỏi đo đúng vị trí**.

### 23.1. Độ trễ từ thiết bị tới IRQ

\[
\Delta_{\text{irq}}=t_1-t_0
\]

Độ trễ này có thể liên quan tới interrupt masking, ưu tiên, điều phối của controller hoặc chế độ coalescing của thiết bị.

### 23.2. Độ trễ từ kernel tới task

\[
\Delta_{\text{schedule}}=t_5-t_4.
\]

Nếu kernel đã đánh thức task nhưng nó không được chạy ngay vì ưu tiên, tải CPU hoặc cgroup/scheduling policy, tăng tối ưu ISR không nhất thiết sửa được nguyên nhân chính.

### 23.3. Độ trễ do event loop bận

\[
\Delta_{\text{app-queue}}=t_6-t_5
\]

theo cách gắn mốc cụ thể. Nếu thread event loop đang chạy callback đồng bộ rất dài, tác vụ ứng dụng có thể bị trễ dù kernel đã cấp quyền thực thi cho thread từ trước.

### 23.4. Độ trễ end-to-end

\[
\Delta_{\text{total}}=t_7-t_0.
\]

Đo tổng thời gian mà không có các mốc trung gian giúp biết **có vấn đề**, nhưng khó xác định vấn đề ở IRQ, driver, scheduler, mạng hay mã ứng dụng.

Khi thu thập timestamp từ các thành phần khác nhau, phải xét **độ đồng bộ đồng hồ, độ phân giải và sai số đo**. Không thể cộng/trừ tùy tiện timestamp từ những máy khác nhau nếu đồng hồ không có quy ước tương thích.

## 24. Mô phỏng chuỗi sự kiện bằng Python

Không thể biến vài dòng Python user-space thành một ISR phần cứng thật. Ta chỉ mô phỏng **những hàng đợi và sự chuyển trạng thái** để kiểm tra lập luận.

### 24.1. Mô hình đơn giản: controller, kernel queue và ứng dụng

```python
from collections import deque
from dataclasses import dataclass, field


@dataclass
class ToyComputer:
    pending_irqs: deque[str] = field(default_factory=deque)
    ready_events: deque[str] = field(default_factory=deque)
    log: list[str] = field(default_factory=list)

    def device_raise_irq(self, kind: str) -> None:
        self.pending_irqs.append(kind)
        self.log.append(f"device:{kind}")

    def service_irq(self) -> bool:
        if not self.pending_irqs:
            return False
        kind = self.pending_irqs.popleft()
        self.log.append(f"kernel:handle:{kind}")
        self.ready_events.append(kind)
        return True

    def dispatch_app_event(self) -> bool:
        if not self.ready_events:
            return False
        kind = self.ready_events.popleft()
        self.log.append(f"app:handle:{kind}")
        return True


computer = ToyComputer()
computer.device_raise_irq("KEY")
computer.device_raise_irq("NETWORK")

assert computer.service_irq() is True
assert computer.service_irq() is True
assert computer.service_irq() is False

assert computer.dispatch_app_event() is True
assert computer.dispatch_app_event() is True
assert computer.dispatch_app_event() is False

assert computer.log == [
    "device:KEY",
    "device:NETWORK",
    "kernel:handle:KEY",
    "kernel:handle:NETWORK",
    "app:handle:KEY",
    "app:handle:NETWORK",
]
```

Ví dụ có dụng ý:

1. **Sự kiện thiết bị được ghi nhận** không có nghĩa ứng dụng đã xử lý.
2. Có thể gom **nhiều thông báo** trước khi dispatch.
3. Kernel queue và app queue có thể có nhịp xử lý khác nhau.

Những điều mà mô hình **không mô phỏng**: interrupt mask/priority, precise CPU state, DMA, driver thực, OS scheduler, đa lõi, tín hiệu mất/gộp, thời gian vật lý hoặc backpressure.

### 24.2. Thêm giả định về độ ưu tiên để suy luận

Giả sử ta sửa mô hình để ưu tiên `TIMER` hơn `NETWORK`. Khi nhiều IRQ đang pending, thứ tự xử lý có thể không còn FIFO. Đó không phải “mất sự kiện” nếu cả hai vẫn được xử lý sau đó, nhưng có thể gây **starvation** cho sự kiện ưu tiên thấp nếu nguồn ưu tiên cao liên tục bận.

Trong phần cứng thật, cơ chế ưu tiên còn phụ thuộc mask, nesting, affinity và trạng thái CPU. Không nên lấy một `priority_queue` trong mô phỏng làm bằng chứng rằng kiến trúc cụ thể xử lý ngắt theo đúng cách ấy.

### 24.3. Vì sao các mô hình đơn giản hữu ích?

Chúng cho phép thử những **bất biến**:

- Chỉ dispatch sự kiện ứng dụng đã được kernel đưa vào hàng đợi.
- Trong mô hình FIFO không coalescing, số sự kiện đã dispatch không vượt số đã được handle.
- Sau khi xử lý hết, hai queue về rỗng.

Nếu muốn mô phỏng sự kiện **có thể bị gộp**, phải đổi bất biến đếm theo chính sách mới. Một mô hình tốt là mô hình nói rõ **điều gì được giả định**, thay vì cố giả làm toàn bộ phần cứng.

## 25. Các lỗi thường gặp trong thiết kế phản ứng với sự kiện

### 25.1. Busy-wait gây lãng phí

```python
# Ý tưởng nguy hiểm khi không có cách sleep/backoff:
# while not work_ready():
#     pass
```

Một vòng thăm dò liên tục có thể làm CPU bận dù chưa có công việc. Với ứng dụng thông thường, chờ qua condition variable, blocking I/O hoặc event loop thường tiết kiệm hơn. Tuy nhiên, trong hệ thống độ trễ rất thấp, **busy polling có thể là lựa chọn có chủ đích**, nên cần đánh giá theo workload.

### 25.2. Handler làm việc quá lâu

Nếu một ISR dành thời gian chạy thuật toán dài hoặc đợi I/O, các sự kiện ưu tiên khác có thể bị trễ. Khi được OS hỗ trợ, nên đẩy công việc dài sang worker/thread theo **đúng ngữ cảnh và hạn chế API**.

### 25.3. Quên acknowledge ngắt

Với một thiết bị/kiểu IRQ cụ thể, nếu nguồn chưa được acknowledge/clear đúng thứ tự, bộ điều khiển có thể tiếp tục báo ngắt. Điều này có thể dẫn đến storm hoặc khiến nguồn khác bị trễ.

**Không có chuỗi thao tác acknowledge chuẩn cho mọi thiết bị.** Phải dựa vào datasheet, driver và API interrupt controller.

### 25.4. Chặn nguồn ngắt quá lâu

Mask quá lâu có thể làm tăng độ trễ xử lý và gây tràn buffer; với những loại báo theo cạnh hoặc controller cụ thể, có thể xảy ra việc bỏ lỡ thông báo nếu giao thức không lưu trạng thái đầy đủ.

Nhưng bật ngắt quá sớm khi dữ liệu chia sẻ chưa nhất quán cũng có thể tạo race. Cần xác định **điểm khôi phục an toàn** của giao thức.

### 25.5. Gọi API có thể ngủ ở hard IRQ context

Ở hệ thống có hạn chế không được sleep trong hard IRQ, việc đợi mutex kiểu ngủ hoặc thao tác có thể block là lỗi nghiêm trọng. Những việc cần chờ phải chuyển sang **thread/worker** thích hợp.

Không tự áp một quy tắc chung cho mọi RTOS và mọi đường IRQ; hãy đọc hợp đồng ngữ cảnh của kernel tương ứng.

### 25.6. Nhầm event thành trạng thái duy nhất

Một sự kiện `SOCKET_READABLE` là thông báo điều kiện, không có nghĩa một thông điệp HTTP hoàn chỉnh đang chờ. Nếu parser giả định mỗi notification mang trọn request, có thể xử lý sai dữ liệu bị chia thành nhiều lần đọc.

Phải dùng **buffer và framing** của giao thức.

### 25.7. Callback đồng bộ làm nghẽn event loop

Một handler UI chạy phép tính lâu có thể khiến ứng dụng không phản hồi. Dù OS vẫn nhận IRQ, phần mềm ứng dụng không dispatch kịp.

Giải pháp có thể là chia nhỏ công việc, sử dụng worker thread/process khi phù hợp hoặc chuyển sang phép tính không chặn event loop, đồng thời bảo đảm đồng bộ kết quả.

### 25.8. Race ở thời điểm đánh thức

Một worker kiểm tra “không có việc” rồi ngủ; ngay trước khi ngủ, một handler báo có việc nhưng thông báo không được ghi đúng. Worker có thể ngủ mãi dù queue không rỗng.

Các primitive như condition variable, atomic, eventfd hoặc API wakeup có những **giao thức tránh lost wakeup**, đòi hỏi kiểm tra trạng thái và ngủ/đánh thức được phối hợp đúng.

### 25.9. Thông báo bị trùng hoặc mất

Trong hệ thống thông điệp, một broker có thể gửi lại vì timeout. Việc nhận sự kiện **không bảo đảm xử lý chính xác một lần**. Khi có tác dụng phụ không thể lặp tùy tiện, cần định danh request, idempotency và chiến lược ghi nhận kết quả.

### 25.10. Gộp “interrupt”, “signal”, “exception” và “event” làm một

Một thiết kế nói “bất kỳ exception nào cũng phải retry” là rủi ro:

- Page fault hợp lệ có thể được kernel khắc phục.
- Lỗi truy cập trái quyền có thể dẫn tới chấm dứt tiến trình.
- `ValueError` Python có thể biểu thị đầu vào sai.
- Network timeout có thể có chính sách retry.
- Tín hiệu chấm dứt yêu cầu cleanup.

Các tình huống ấy khác về **nguồn, khả năng phục hồi và quyền sở hữu**. Cần phân loại theo đúng tầng.

## 26. Quan sát và gỡ lỗi trên hệ thống thực tế

Khi ứng dụng “không nhận được sự kiện”, không nên bắt đầu bằng việc tăng ưu tiên IRQ mà chưa có bằng chứng.

### 26.1. Những lớp cần quan sát

| Tầng | Câu hỏi | Ví dụ dữ liệu hữu ích |
| --- | --- | --- |
| Phần cứng | Thiết bị có ghi nhận dữ liệu/trạng thái hoàn tất không? | Device counters, trạng thái queue. |
| Interrupt controller/CPU | IRQ có được nhận và phân phối tới lõi không? | IRQ counters, affinity, masking. |
| Kernel/driver | Handler có xử lý, acknowledge và đưa việc sang worker không? | Driver logs, event trace, queue depth. |
| Scheduler | Task chờ đã được đánh thức chưa, bao lâu mới được chạy? | Wakeup/scheduling latency, run queue. |
| Runtime/event loop | Callback đã được xếp hàng và dispatch chưa? | Event loop lag, pending tasks, callback duration. |
| Ứng dụng | Xử lý sự kiện có đúng dữ liệu và hợp đồng không? | Trace ID, metrics request, kết quả xử lý. |
| Lưu trữ/DB | Sự kiện nghiệp vụ có commit và ghi nhận đúng không? | Transaction logs, idempotency records. |

### 26.2. Phân biệt một số số đo

- **IRQ count:** số lần một loại IRQ được ghi nhận theo nguồn đo, không phải số request.
- **CPU utilization:** tỷ lệ thời gian CPU bận, không tự phân biệt user/kernel/IRQ nếu chưa tách số liệu.
- **Interrupt rate:** có thể thay đổi do batching/coalescing, không đồng nghĩa thiết bị xử lý ít dữ liệu hơn.
- **Event-loop lag:** độ trễ điều phối callback, có thể lớn dù CPU không liên tục xử lý IRQ.
- **End-to-end latency:** bao gồm nhiều tầng, phải gắn với mốc và clock rõ ràng.

### 26.3. Các dấu hiệu thường gợi ý nguyên nhân

| Triệu chứng | Khả năng cần điều tra | Không nên kết luận vội |
| --- | --- | --- |
| IRQ tăng nhanh, thông lượng ứng dụng thấp. | Interrupt storm, nhiều ngắt nhỏ, driver queue lỗi hoặc ứng dụng không tiêu thụ. | “CPU chắc chắn không đủ mạnh”. |
| IRQ thấp, thông lượng mạng cao. | Interrupt coalescing, batching, DMA, polling theo đợt. | “Thiết bị không báo sự kiện”. |
| Socket readable nhưng parse HTTP chưa có request. | Chưa đủ bytes/framing, cần đọc tiếp. | “Kernel mất dữ liệu”. |
| Timer đến hạn nhưng callback trễ. | Event loop bị chặn, scheduler lag, hàng đợi nhiều việc. | “Đồng hồ phần cứng bị hỏng”. |
| Page faults tăng khi truy cập mảng lớn. | Demand paging, working set, page cache, thiếu RAM. | “Mọi lần fault là truy cập sai”. |
| Ứng dụng crash với SIGSEGV. | Truy cập native sai, memory corruption, quyền trang. | “Python exception handler đã bắt được”. |

### 26.4. Công cụ phụ thuộc hệ điều hành

Trên Linux, những công cụ/cơ chế như `/proc/interrupts`, ftrace/tracepoints, perf, eBPF hoặc thống kê scheduler có thể cung cấp các góc nhìn phù hợp. Trên Windows và hệ khác có công cụ quan sát tương ứng.

Đây là **ví dụ về loại công cụ**, không phải một lệnh đo đúng trên mọi phiên bản và cấu hình. Cần quyền phù hợp, hiểu giới hạn overhead của tracing và đọc tài liệu API thực tế trước khi kết luận.

### 26.5. Đừng quên lỗi quan sát

Nếu timestamp thiết bị, kernel và ứng dụng dùng các clock hoặc tần suất lấy mẫu khác nhau, kết luận “kernel mất 10 ms” có thể chỉ là sai phương pháp đo.

Một báo cáo hiệu năng nên ghi:

- Điều kiện tải, máy/OS/runtime.
- Mốc bắt đầu/kết thúc và đơn vị đo.
- Clock dùng để tính khoảng thời gian.
- Phân bố độ trễ (median, percentiles, worst observed), không chỉ trung bình.
- Cách xử lý outlier và overhead tracing.

## 27. Bài toán tổng hợp: máy chủ nhận dữ liệu, cập nhật tồn kho và phản hồi

Giả sử một hệ thống có service nhận lệnh mượn sách qua HTTP. Người dùng gửi yêu cầu và mong nhận phản hồi trong thời hạn nhất định.

### 27.1. Đường đi có thể xảy ra

```mermaid
flowchart TD
    A["Client gửi HTTP request"] --> B["NIC nhận gói / DMA"]
    B --> C["Interrupt, batching hoặc polling"]
    C --> D["Driver + TCP/IP stack"]
    D --> E["Socket readable / completion"]
    E --> F["Event loop / worker"]
    F --> G["Parse và validate request"]
    G --> H{"Đủ quyền và còn hàng?"}
    H -->|Không| I["Trả lỗi nghiệp vụ"]
    H -->|Có| J["Transaction cập nhật có điều kiện"]
    J --> K{"Commit thành công?"}
    K -->|Không| L["Rollback / xử lý lỗi"]
    K -->|Có| M["Ghi nhận event nghiệp vụ"]
    M --> N["Trả response"]
```

Sơ đồ là **một đường đi giả định**, không có nghĩa mọi thư viện HTTP phải dùng đúng một IRQ, một transaction hay một event loop.

### 27.2. Phân loại năm sự kiện

1. **NIC báo có dữ liệu:** sự kiện cấp thiết bị.
2. **Kernel thông báo socket đọc được:** sự kiện/điều kiện cấp OS.
3. **Framework gọi handler HTTP:** sự kiện cấp runtime/ứng dụng.
4. **DB ghi tồn kho thành công:** kết quả của giao dịch.
5. **`BookBorrowed` được phát hành:** sự kiện nghiệp vụ, chỉ có nghĩa sau khi các điều kiện cam kết được bảo đảm theo thiết kế.

Chúng có **điều kiện kích hoạt khác nhau**. Nếu ứng dụng bị lỗi sau bước 3, không thể kết luận 4–5 đã xảy ra.

### 27.3. Những nhánh lỗi cần tính tới

- Gói tin đến nhưng network stack từ chối hoặc timeout.
- Socket có dữ liệu nhưng HTTP payload chưa đủ hoặc sai cú pháp.
- Request đúng kiểu nhưng tài khoản không có quyền.
- Tồn kho đọc được nhưng hai request tranh chấp bản cuối.
- Transaction thất bại sau khi phần tính toán thuần đã thành công.
- Response gửi đi một phần rồi kết nối bị đóng.
- Client retry vì không thấy response, dù transaction đã commit.

### 27.4. Ràng buộc nhất quán

Một ví dụ bất biến:

\[
\text{available}\ge0
\]

và số phiếu mượn đang mở không được vượt số bản vật lý có thể cho mượn, theo mô hình dữ liệu đã chọn. Ứng dụng phải bảo vệ điều đó **trong thao tác có thẩm quyền** chứ không kỳ vọng event loop hay interrupt controller tự kiểm tra nghiệp vụ.

### 27.5. Cơ hội phân lớp kiểm thử

| Phạm vi test | Điều kiểm tra |
| --- | --- |
| Unit test của parser/logic | Dữ liệu hợp lệ/sai, kiểm tra số lượng và quyền. |
| Driver/OS integration | Đường hoàn tất I/O, queue, timeout và wakeup thích hợp. |
| API integration | Gửi payload nhiều phần, request lớn, đóng kết nối sớm. |
| DB concurrency test | Hai người cùng mượn bản cuối, xác minh bất biến. |
| End-to-end latency | Các mốc xử lý và phân bố độ trễ dưới tải. |
| Recovery/retry | Retry không tạo phiếu trùng, xử lý kết quả commit không chắc chắn. |

Điểm mấu chốt: **chạy đúng một IRQ handler** không chứng minh dịch vụ xử lý đúng request; **API test thành công** không thay thế việc thiết kế driver/OS đúng ở tầng dưới.

## 28. Những ngộ nhận thường gặp

| Ngộ nhận | Điều cần hiểu chính xác |
| --- | --- |
| “Ngắt là lệnh gọi hàm thông thường.” | CPU sử dụng đường chuyển điều khiển đặc biệt, lưu trạng thái/đặc quyền theo kiến trúc; gọi hàm chỉ tuân theo ABI/cú pháp thông thường. |
| “Mọi ngắt đều do thiết bị ngoài gây ra.” | Có các ngoại lệ đồng bộ, trap chủ đích và những thuật ngữ kiến trúc khác nhau; cần xác định nguồn. |
| “Interrupt và processor exception là một nghĩa trên mọi kiến trúc.” | Phân loại/từ ngữ khác nhau giữa x86, ARM, RISC-V và OS. |
| “CPU luôn lưu toàn bộ thanh ghi ngay khi IRQ tới.” | CPU lưu phần trạng thái do kiến trúc định nghĩa; phần còn lại có thể do entry code/handler lưu. |
| “Ngắt xong luôn chạy đúng lệnh tiếp theo.” | Fault có thể thử lại lệnh; trap có thể quay lại sau lệnh; timer có thể dẫn đến task khác. |
| “Page fault luôn gây crash.” | Demand paging/COW có thể được kernel xử lý rồi thử lại lệnh. |
| “TLB miss luôn là page fault.” | Một TLB miss có thể được phần cứng xử lý bằng page-table walk mà không chuyển OS vào page-fault handler. |
| “System call là IRQ từ card mạng.” | System call là entry có chủ đích từ ứng dụng tới kernel, khác nguồn thông báo phần cứng. |
| “Chuyển sang kernel nghĩa là đã context switch.” | Kernel có thể thực thi thay mặt task hiện tại rồi trở về task đó. |
| “Timer interrupt luôn đổi tiến trình.” | Scheduler có thể giữ task cũ; policy và runnable state mới quyết định. |
| “Một IRQ = một gói tin = một HTTP request.” | NIC/driver coalescing, batching; TCP là luồng byte, HTTP là giao thức cao hơn. |
| “DMA thay thế interrupt.” | DMA chuyển dữ liệu; interrupt có thể báo hoàn tất. Có thể dùng cả hai. |
| “Không có IRQ tức là thiết bị không có I/O.” | Driver có thể polling hoặc dùng cơ chế completion/batching phù hợp. |
| “Mask IRQ là xóa mọi sự kiện.” | Pending và edge/level semantics phụ thuộc controller/thiết bị. |
| “Mọi ISR đều có thể ngủ và gọi API giống worker.” | Hard IRQ context trên nhiều OS không cho phép blocking; threaded IRQ/worker có quy tắc riêng. |
| “Ngắt càng nhiều thì throughput càng cao.” | Interrupt storm/overhead có thể làm thông lượng giảm; đo dữ liệu thật. |
| “IRQ ưu tiên cao tự bảo đảm deadline ứng dụng.” | Còn wakeup/scheduling latency, event loop, khóa, I/O và xử lý nghiệp vụ. |
| “Event-loop callback chạy ngay khi thiết bị phát IRQ.” | Có nhiều tầng kernel, queue, scheduler và runtime. |
| “`await` tạo một phần cứng interrupt.” | `await` là cú pháp coroutine/điều phối; runtime có nhiều nguồn đánh thức. |
| “`async` nghĩa là luôn chạy song song trên nhiều lõi.” | Concurrency không tự đồng nghĩa parallel CPU execution. |
| “Một `recv` trả trọn một HTTP message.” | TCP là stream; cần parser/buffer/framing. |
| “POSIX signal là cùng object với IRQ vector.” | Signal là giao diện thông báo của OS tới tiến trình/thread; nguồn có thể rất khác. |
| “Mọi `except` Python bắt được hardware fault.” | Nhiều lỗi CPU/native được kernel xử lý hoặc dẫn tới signal/process termination ngoài ngoại lệ Python bình thường. |
| “Lỗi khi xử lý event chỉ do phần cứng.” | Có thể từ data validation, giao dịch DB, race, retry và application state. |
| “Số event bằng số lần gọi handler trên mọi tầng.” | Gộp, retry, lọc và điều phối tạo quan hệ không một–một. |
| “Ngắt được ghi nhận là giao dịch nghiệp vụ đã commit.” | Điều kiện commit, quyền và tính nhất quán được xử lý ở tầng nghiệp vụ/DB. |
| “Độ trễ trung bình thấp là bảo đảm thời gian thực.” | Cần xem deadline, worst-case theo giả định, jitter và các nguồn trì hoãn. |

## 29. Bài tập thực hành và hướng giải

### Bài 1 — Phân biệt ngắt và ngoại lệ đồng bộ

Xác định loại sự kiện điển hình: (a) card mạng báo dữ liệu; (b) lệnh truy cập trang chưa hiện diện; (c) chương trình thực hiện syscall; (d) callback giao diện nhận click.

**Đáp án:** (a) nguồn phần cứng/IRQ hoặc cơ chế thông báo thiết bị; (b) ngoại lệ đồng bộ, có thể là page fault; (c) entry có chủ đích tới kernel; (d) sự kiện ứng dụng. Các cơ chế có thể liên hệ thành chuỗi nhưng không đồng nhất.

### Bài 2 — Phạm vi quay lại sau fault

CPU phát hiện page fault khi thực hiện lệnh đọc một địa chỉ ảo hợp lệ nhưng trang chưa có trong RAM. Nếu kernel cấp/nạp trang thành công, chương trình tiếp tục ra sao?

**Đáp án:** trong mô hình fault có thể phục hồi, kernel cập nhật ánh xạ rồi trở lại để **thử lại lệnh gây fault** theo cơ chế kiến trúc, thay vì tự ý bỏ qua lệnh đọc.

### Bài 3 — Page fault nào không thể khắc phục?

Hai trường hợp: (1) trang hợp lệ có cơ chế demand paging; (2) chương trình cố ghi vào vùng memory bị cấm ghi mà không có cơ chế khắc phục hợp lệ. Trường hợp nào có thể tiếp tục bình thường?

**Hướng giải:** (1) có thể được kernel xử lý nếu đủ tài nguyên. (2) thường không được phép; OS có thể báo lỗi/chấm dứt tiến trình. Quyết định dựa vào **trạng thái ánh xạ và quyền**, không chỉ tên sự kiện page fault.

### Bài 4 — Page fault và TLB miss

Một địa chỉ ảo đã có ánh xạ hợp lệ nhưng translation không nằm trong TLB. Có nhất thiết hệ điều hành nhận page fault không?

**Đáp án:** không. Trên nhiều CPU, TLB miss được phần cứng giải quyết qua page-table walk; chỉ khi điều kiện trang/quyền theo kiến trúc không hợp lệ mới phát sinh fault tương ứng.

### Bài 5 — Chuyển mode khác chuyển process

Một chương trình gọi `read` và kernel có sẵn dữ liệu trong bộ đệm, trả về rất nhanh. Có bắt buộc xảy ra context switch từ tiến trình A sang tiến trình B không?

**Đáp án:** không. Có thể có user–kernel transition rồi trở về chính task A, không có chuyển task. Nếu I/O cần chờ, kernel có thể block A và lập lịch task khác.

### Bài 6 — Tại sao không gán “mọi ngoại lệ” cho `try/except`?

Một chương trình Python phát sinh `ValueError` khi chuyển chuỗi không phải số. Một thư viện native khác truy cập địa chỉ sai và bị OS kết thúc tiến trình. Có cùng đường xử lý không?

**Đáp án:** không bắt buộc. `ValueError` thuộc cơ chế ngoại lệ Python. Lỗi native có thể bắt đầu từ CPU fault rồi được OS chuyển thành signal/exception cấp tiến trình; `except ValueError` không phải bảo vệ chung cho mọi lỗi native.

### Bài 7 — Timer interrupt có luôn gây preemption?

Task A đang chạy thì timer đến hạn. Kernel xử lý timer rồi quyết định tiếp tục A. Điều này có hợp lệ không?

**Đáp án:** có. Timer đem quyền điều khiển đến kernel, còn scheduler quyết định task chạy tiếp. Không phải mọi tick có nghĩa chuyển task.

### Bài 8 — Vì sao không dùng `sleep` trong hard IRQ?

Trên một kernel có quy tắc hard IRQ context không được block, driver muốn đợi disk I/O trong handler. Nguy cơ?

**Đáp án:** API chờ có thể cần scheduler hoặc context có thể ngủ, trái với giới hạn hard IRQ và có thể gây deadlock/lỗi kernel. Nên ghi nhận tối thiểu rồi chuyển phần việc có thể chờ sang thread/worker thích hợp.

### Bài 9 — Lấy nguồn gốc khi bị interrupt storm

Một lõi bận gần hết thời gian với IRQ từ NIC, nhưng thông lượng HTTP giảm. Hai giả thuyết cần đo?

**Hướng giải:** kiểm tra thiết bị/driver báo ngắt quá dày do không coalescing hoặc chưa acknowledge; kiểm tra thời gian xử lý IRQ, queue/ring, drop và khả năng worker/ứng dụng tiêu thụ. Không kết luận chỉ từ số IRQ.

### Bài 10 — Polling và interrupt

Một thiết bị có event mỗi 10 giây. Cách nào có thể tiết kiệm CPU hơn: busy polling liên tục hay chờ interrupt?

**Đáp án:** thường chờ interrupt tiết kiệm CPU hơn khi rất ít sự kiện vì không liên tục hỏi. Nhưng cần cân nhắc độ trễ và cơ chế phần cứng; polling có sleep hoặc theo lịch cũng là lựa chọn.

### Bài 11 — DMA có loại bỏ CPU không?

Driver dùng DMA chuyển 4 KiB dữ liệu. CPU còn việc gì?

**Hướng giải:** có thể phải thiết lập descriptor/buffer/quyền DMA, đồng bộ cache/coherency, xử lý hoàn tất, kiểm tra lỗi và báo lên OS/ứng dụng. DMA giảm thao tác copy trực tiếp do CPU, không loại bỏ toàn bộ quản lý I/O.

### Bài 12 — Một IRQ có phải một packet?

NIC dùng interrupt coalescing để báo sau 32 gói. Nếu quan sát 10 IRQ, có được kết luận đã nhận đúng 10 gói không?

**Đáp án:** không. Một IRQ có thể đại diện cho nhiều gói, và số gói cần đo từ queue/driver/NIC. Ngay cả công thức 10×32 cũng không đảm bảo chính xác nếu ngưỡng/timer coalescing thay đổi.

### Bài 13 — Edge-triggered và level-triggered

Một sự kiện readiness có thể được báo theo edge hoặc level. Vì sao ứng dụng edge-triggered thường cần đọc tới khi API cho biết “chưa sẵn sàng”?

**Hướng giải:** nếu chỉ đọc một phần rồi chờ một chuyển tiếp mới, có thể không nhận thêm notification theo quy tắc edge dù buffer còn dữ liệu. Cần tuân thủ API, dùng I/O nonblocking và xử lý điều kiện hết dữ liệu hiện có thích hợp.

### Bài 14 — Phân biệt ngắt phần cứng với readiness

NIC đã có gói nhưng socket ứng dụng chưa đủ một dòng kết thúc bằng `\\n` của giao thức tùy biến. Kernel báo socket readable. Có được xử lý một bản ghi hoàn chỉnh ngay không?

**Đáp án:** chưa. Readiness chỉ cho biết có điều kiện đọc; phải tích lũy bytes và kiểm tra framing (ví dụ dấu kết thúc dòng) trước khi coi một bản ghi đầy đủ.

### Bài 15 — Callback chạy chậm

Một UI nhận hàng trăm phím mỗi giây nhưng callback xử lý mỗi phím mất 0,5 giây. Nguyên nhân UI bị trễ nằm ở đâu?

**Hướng giải:** event loop không tiêu thụ kịp queue; sự kiện phần cứng có thể đã được OS nhận. Cần giảm công việc trong callback, gộp thao tác phù hợp, tách xử lý nặng sang worker và quản lý thứ tự cập nhật UI.

### Bài 16 — `async/await` và ngắt

Trong Python:

```python
import asyncio


async def f():
    await asyncio.sleep(0.01)
    return 7
```

Lệnh `await asyncio.sleep(...)` có bắt buộc tạo một IRQ hardware riêng không?

**Đáp án:** không. Nó tạm nhường điều phối cho runtime/event loop và chờ timer theo cơ chế runtime/OS. Không có quan hệ “một `await` = một IRQ”.

### Bài 17 — Race trong coroutine

Hai coroutine cùng đọc `balance=0` rồi đều `await` trước khi gán `balance=1`. Giá trị cuối có thể là bao nhiêu nếu cả hai cùng định tăng một đơn vị?

**Đáp án:** có thể là 1 thay vì 2 vì **lost update**. Có thể dùng khóa async, một task owner tuần tự hoặc cập nhật atomic/transaction phù hợp. Concurrency không tự bảo đảm thao tác đọc–sửa–ghi là nguyên tử.

### Bài 18 — Tín hiệu `SIGINT`

Người dùng nhấn Ctrl+C trong terminal. Trên một hệ Unix-like phù hợp, chương trình nhận `SIGINT`. Có được khẳng định Python-level handler chạy trực tiếp trong hardware ISR không?

**Đáp án:** không. Terminal/OS và cơ chế signal xử lý sự kiện; Python runtime có cách phân phối handler cấp ngôn ngữ. Không thể coi đó là hàm đang chạy trong hard IRQ context.

### Bài 19 — Sự kiện ứng dụng có thể được tạo mà không có thiết bị

Một ứng dụng tự gọi `queue.put("REFRESH")` rồi event loop xử lý callback cập nhật dữ liệu. Có bắt buộc có IRQ thiết bị tương ứng?

**Đáp án:** không. Sự kiện có thể được tạo bởi phần mềm trong cùng tiến trình, dù hoạt động runtime chung có thể cần scheduling hay timer ở tầng dưới.

### Bài 20 — Thread ưu tiên cao bị chặn

Một task ưu tiên cao chờ khóa do task ưu tiên thấp giữ; task ưu tiên trung bình chiếm CPU. Đây là hiện tượng gì?

**Đáp án:** **priority inversion**. Cơ chế priority inheritance hoặc chính sách nhận khóa thích hợp có thể giúp trong hệ thống hỗ trợ; đặt mọi IRQ ở ưu tiên cao không sửa được quan hệ chờ khóa này.

### Bài 21 — Tính tổng độ trễ

Giả sử một mô hình đo tách được:

- IRQ latency: 0,2 ms.
- Kernel/driver xử lý: 0,3 ms.
- Wakeup/scheduling: 1,5 ms.
- App callback: 3,0 ms.

Nếu các đoạn nối tiếp, không chồng lấn và đo trên cùng clock, thời gian end-to-end xấp xỉ bao nhiêu?

**Đáp án:** \(0{,}2+0{,}3+1{,}5+3{,}0=5{,}0\) ms. Đây là phép cộng theo **giả định mô hình**, không chứng minh rằng mọi hệ thống thật phân rã đúng như vậy.

### Bài 22 — Deadline và độ trễ trung bình

Một hệ thống có response trung bình 0,5 ms, đôi khi trễ 30 ms. Tác vụ điều khiển phải phản ứng trong 5 ms. Dùng trung bình để xác nhận deadline đã được đảm bảo được không?

**Đáp án:** không. Deadline yêu cầu giới hạn độ trễ trong điều kiện đã xác định; cần phân tích worst-case/tail latency và những nguyên nhân làm vượt hạn, không chỉ average.

### Bài 23 — Context switch sau ngắt

Task A bị ngắt, kernel xử lý timer, quyết định chạy task B. Tại sao phải lưu trạng thái A?

**Đáp án:** để A có thể tiếp tục đúng vị trí và dữ liệu khi được lập lịch lại. Trạng thái cần lưu phụ thuộc CPU/OS; không nhất thiết phải sao chép toàn bộ cache hay RAM tiến trình.

### Bài 24 — Ngắt trong hệ đa lõi

Một NIC báo IRQ trên lõi 0 còn luồng xử lý HTTP chạy trên lõi 2. Điều này có mâu thuẫn không?

**Đáp án:** không. Kernel có thể định tuyến IRQ và đánh thức task trên những lõi khác; xử lý nhiều tầng không bắt buộc nằm cùng lõi. Điều phối ảnh hưởng locality, locking, cache và độ trễ.

### Bài 25 — Lỗi mất đánh thức

Một thread kiểm tra hàng đợi rỗng, sau đó chuẩn bị sleep. Một producer thêm việc và gửi notification vào đúng khoảng giữa nhưng notification không được lưu đúng cách. Rủi ro?

**Đáp án:** **lost wakeup**, thread có thể ngủ dù còn việc. Dùng primitive synchronization có giao thức kiểm tra trạng thái/đợi/đánh thức đúng, không dựa vào một Boolean không đồng bộ.

### Bài 26 — Tách lớp lỗi mạng

Một HTTP request thất bại vì:

1. TCP connection reset.
2. JSON sai cú pháp.
3. Người dùng không có quyền.
4. Hai request cùng tranh bản sách cuối.

Hãy phân loại.

**Đáp án:** (1) kết nối/transport; (2) parser/validation; (3) authorization; (4) concurrency/transaction invariant. Tất cả có thể xuất hiện sau đường I/O ban đầu, nhưng **không phải CPU exception của cùng một loại**.

### Bài 27 — Sự kiện nghiệp vụ sau commit

Service đã nhận request và ghi dòng log “BookBorrowed” **trước khi** DB commit. Sau đó commit thất bại. Có thể coi sự kiện nghiệp vụ thành công không?

**Đáp án:** không, nếu hợp đồng quy định sự kiện chỉ phát sau khi trạng thái được xác nhận. Cần thiết kế ranh giới commit và phát hành tin cậy (có thể cân nhắc outbox), đồng thời xử lý retry/idempotency.

### Bài 28 — Các phép đo bị trộn

Một báo cáo nói “100 interrupt mỗi giây nên mạng tối đa 100 gói/giây”. Lập luận sai ở đâu?

**Đáp án:** một IRQ có thể đại diện cho nhiều gói, các gói có thể được xử lý qua polling/coalescing hoặc queue khác. Phải đo gói/byte/thông lượng theo NIC và network stack; không suy trực tiếp từ IRQ count.

### Bài 29 — Bảo vệ ngữ cảnh handler

Một driver dùng mutex có thể sleep bên trong hard IRQ handler theo thiết kế OS không cho phép ngủ trong ngữ cảnh ấy. Sửa bằng cách nào?

**Hướng giải:** handler làm phần thiết yếu không blocking, ghi nhận trạng thái bằng primitive phù hợp và lên lịch worker/thread để xử lý công việc cần sleep. Cần tuân thủ API đồng bộ và memory ordering của OS/thiết bị.

### Bài 30 — Điền đường đi từ phím tới ứng dụng

Sắp xếp các bước: callback giao diện; controller/driver; nhấn phím; event queue ứng dụng; OS input subsystem.

**Đáp án khái quát:** nhấn phím → controller/driver và cơ chế thông báo thiết bị → OS input subsystem → event queue ứng dụng → callback giao diện. Có thể có window system/IME và những tầng khác xen vào tùy môi trường.

### Bài 31 — Trường hợp “đã có dữ liệu” nhưng chưa có thông điệp

Một giao thức của bạn dùng độ dài 4 byte ở đầu mỗi message; trong socket buffer hiện chỉ có 2 byte. Kernel báo readable. Có được parse một message không?

**Đáp án:** chưa. Phải tích lũy đủ phần header 4 byte rồi mới biết độ dài payload, sau đó đọc đủ payload theo framing. Readable không bảo đảm thông điệp hoàn chỉnh.

### Bài 32 — Khi nào dùng polling có chủ đích?

Một thiết bị sinh dữ liệu tốc độ rất cao, ứng dụng đang xử lý lô hàng liên tục, chi phí nhận IRQ cho từng mẩu dữ liệu cao. Có thể cân nhắc gì?

**Hướng giải:** batching, polling theo budget, interrupt coalescing hoặc cơ chế hybrid nếu OS/driver cho phép. Đo thông lượng, CPU và tail latency; không áp một kỹ thuật cho mọi tải.

### Bài 33 — ISR không thay thế kiểm tra an toàn

Một controller báo đã nhận dữ liệu từ thiết bị. Ứng dụng thấy `quantity=-3` trong request. Có được nói “IRQ hợp lệ nên request hợp lệ” không?

**Đáp án:** không. IRQ chỉ báo sự kiện thiết bị ở tầng thấp. Ứng dụng vẫn phải kiểm tra schema, kiểu, miền giá trị và quy tắc nghiệp vụ trước khi ghi trạng thái.

### Bài 34 — Dự đoán output mô phỏng

Với mô hình `ToyComputer` ở mục 24, nếu gọi:

```python
computer = ToyComputer()
computer.device_raise_irq("TIMER")
computer.service_irq()
assert computer.ready_events[0] == "TIMER"
assert not any(entry.startswith("app:") for entry in computer.log)
```

Vì sao chưa có log `app:handle:TIMER`?

**Đáp án:** ví dụ có hai bước tách biệt: `service_irq` thêm sự kiện vào hàng đợi ứng dụng, còn `dispatch_app_event` mới gọi xử lý app. Chỉ nhận/handle IRQ không đồng nghĩa callback đã chạy.

### Bài 35 — Phân loại ngoại lệ x86

Trong phân loại x86 quen thuộc, trường hợp nào thường cho phép thử lại lệnh gây lỗi sau khi kernel khắc phục: fault hay trap?

**Đáp án:** **fault**, ví dụ page fault có thể phục hồi. Trap thường báo sau lệnh theo cơ chế loại trap tương ứng. Cần xem quy tắc kiến trúc cụ thể, không áp máy móc cho mọi CPU.

### Bài 36 — Phân tích ranh giới trách nhiệm

Trong dịch vụ mượn sách, nhóm kernel đảm bảo socket thức dậy đúng, nhưng cuối cùng có hai phiếu mượn cho một bản. Nhóm nào và loại bất biến nào cần điều tra?

**Hướng giải:** xử lý đúng I/O không chứng minh DB/ứng dụng đúng. Điều tra transaction isolation, conditional update, unique constraint và logic tạo phiếu; xác minh bất biến “không cho mượn vượt số bản” trên nguồn dữ liệu có thẩm quyền.

## 30. Bảng kiểm khi thiết kế hoặc phân tích hệ thống sự kiện

| Câu hỏi | Điều cần xác định |
| --- | --- |
| Sự kiện phát sinh từ đâu? | Thiết bị, lệnh hiện tại, system call, OS signal hay application queue? |
| Ngắt ngoài hay ngoại lệ đồng bộ? | Phân biệt nguồn và khả năng gắn với lệnh. |
| Thuật ngữ thuộc kiến trúc nào? | Không mang nguyên phân loại x86 sang mọi CPU. |
| CPU lưu trạng thái gì? | Trạng thái theo kiến trúc, phần do entry/handler lưu thêm. |
| Sau handler quay lại đâu? | Thử lại lệnh, tiếp theo, chuyển task hay kết thúc tiến trình? |
| Có thay đặc quyền không? | Chuyển user/kernel và chuyển task là hai quyết định khác nhau. |
| Nguồn IRQ có mask/priority/nesting không? | Hiểu controller, pending, acknowledge và nguồn device. |
| Sự kiện có bị gộp không? | Đừng đếm IRQ như message hoặc packet. |
| Có DMA không? | Hiểu luồng dữ liệu, vùng bộ nhớ, đồng bộ và thông báo hoàn tất. |
| Handler có được block/sleep không? | Tuân thủ hard IRQ/threaded worker context tương ứng. |
| Việc nào cần xử lý trì hoãn? | Đẩy phần dài sang worker có quyền chờ phù hợp. |
| Có hàng đợi dùng chung không? | Kiểm tra race, memory ordering, lost wakeup và backlog. |
| Timer có yêu cầu deadline không? | Đo cả kernel, scheduler và ứng dụng, không chỉ average. |
| I/O API báo readiness hay completion? | Xử lý nonblocking, framing và retry theo API. |
| Event loop có bị chặn không? | Quan sát callback duration, lag, pending task. |
| Async task có thể bị hủy không? | Có đường cleanup và quy tắc quyền sở hữu tài nguyên. |
| Có signal hoặc runtime exception không? | Không nhầm với hardware IRQ handler. |
| Sự kiện nghiệp vụ được phát sau điều kiện gì? | Phụ thuộc transaction, quyền, tính nhất quán và idempotency. |
| Có metrics cho từng tầng không? | IRQ, queue, scheduler, runtime, API, DB và end-to-end. |
| Có test thất bại và tải cao không? | Timeout, client disconnect, race, queue đầy, lỗi driver nếu trong phạm vi. |

## 31. Tổng kết

**Ngắt, ngoại lệ bộ xử lý và phản ứng với sự kiện** là những cơ chế ở các tầng khác nhau cùng giúp máy tính xử lý điều kiện bên ngoài luồng lệnh bình thường. Chúng cần được nối với nhau bằng một mô hình chính xác thay vì dùng từ “interrupt” cho mọi callback hoặc lỗi.

Các kết luận quan trọng:

- **Ngắt phần cứng** thường thông báo một sự kiện bất đồng bộ từ thiết bị/controller tới CPU. **Ngoại lệ bộ xử lý** thường gắn với một lệnh hay thao tác đang thực thi. **System call** là một chuyển điều khiển có chủ đích qua ranh giới đặc quyền.
- **CPU dùng vector/entry và cơ chế lưu trạng thái** để thực thi handler; trạng thái nào được tự lưu tùy kiến trúc. Chuyển sang kernel **không tự đồng nghĩa** chuyển tiến trình.
- **Fault không nhất thiết là lỗi chết.** Page fault do demand paging hoặc copy-on-write có thể được kernel xử lý, rồi thử lại lệnh. Phải phân biệt fault với trap/abort theo thuật ngữ kiến trúc.
- **Ngắt timer** có thể trao cơ hội cho scheduler điều phối task. Nó không bắt buộc tạo context switch ở mỗi lần phát sinh.
- **I/O dùng nhiều cơ chế bổ sung:** polling, IRQ, DMA, batching, readiness và completion. Một IRQ **không tương ứng một gói tin, một system call hay một event ứng dụng**.
- **ISR có ngữ cảnh hạn chế.** Nhiều OS yêu cầu hard IRQ handler ngắn và không blocking, chuyển việc dài sang worker hoặc cơ chế deferred phù hợp.
- **Event loop và `async/await` là cơ chế phần mềm.** Callback có thể chạy muộn hơn thông báo thiết bị; coroutine có thể gặp race khi chia sẻ trạng thái.
- **Signal, runtime exception và business event khác CPU exception.** Ví dụ `ValueError` Python và sự kiện `BookBorrowed` có những nguồn, quyền xử lý và quy tắc đúng sai riêng.
- **Độ trễ phải được đo end-to-end.** IRQ latency thấp không bảo đảm response ứng dụng đáp ứng deadline nếu scheduler, event queue hoặc DB đang chậm.
- **An toàn và nhất quán không được cấp bởi IRQ.** Xác thực đầu vào, phân quyền, bảo vệ giao dịch và xử lý retry phải được thiết kế ở đúng tầng.

Khi quan sát một sự kiện, hãy hỏi bốn câu theo thứ tự: **“Sự kiện này xuất hiện ở tầng nào? Ai tiếp nhận và xếp việc? Bằng cơ chế nào công việc được chạy tiếp? Và điều kiện nào chứng minh tác dụng mong muốn thực sự hoàn tất?”**. Trả lời rõ bốn câu ấy giúp nối kiến thức kiến trúc máy tính với hệ điều hành, mạng, cơ sở dữ liệu, thuật toán và thiết kế ứng dụng có khả năng phản ứng đúng thời điểm.

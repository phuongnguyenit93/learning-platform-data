# Ngắt, ngoại lệ và bẫy đồng bộ: nguồn phát sinh và cách xử lý

CPU không chỉ thực thi tuần tự các lệnh trong chương trình. Trong lúc một chương trình đang chạy, thiết bị có thể hoàn tất thao tác I/O, bộ định thời có thể báo hết một khoảng thời gian, hoặc một lõi CPU khác có thể yêu cầu lõi hiện tại phối hợp. Bản thân một lệnh cũng có thể gây ra lỗi như chia cho 0, truy cập trang nhớ chưa được ánh xạ hoặc thực hiện một thao tác không hợp lệ. CPU cần cơ chế chuyển quyền điều khiển sang mã xử lý sự kiện, lưu đủ trạng thái để hệ thống tiếp tục hoặc kết thúc chương trình đúng cách.

Cơ chế đó được tổ chức quanh ngắt (interrupt), ngoại lệ (exception) và các lối vào đồng bộ do lệnh chủ động kích hoạt, thường được gọi là bẫy (trap). Chúng kết nối tập lệnh với kiến trúc CPU, nhân hệ điều hành, bộ điều khiển thiết bị và bộ lập lịch. Hiểu rõ nguồn phát sinh và cách xử lý giúp giải thích vì sao hệ điều hành có thể phản hồi thiết bị, cô lập lỗi của một tiến trình và chuyển từ chế độ người dùng sang chế độ nhân.

Sau bài học, người học có thể:

- Phân biệt sự kiện bất đồng bộ do phần cứng với ngoại lệ đồng bộ do lệnh gây ra.
- Giải thích ý nghĩa của interrupt, exception, trap, fault, breakpoint và system call.
- Mô tả vai trò của vector ngắt, bảng mô tả, bộ điều khiển ngắt và trình xử lý.
- Theo dõi các bước CPU chuyển vào handler, lưu ngữ cảnh và quay lại chương trình.
- Giải thích cách hệ điều hành xử lý lỗi ở user mode, lỗi trong kernel mode và công việc xử lý ngắt bị trì hoãn.
- Đọc ví dụ đơn giản trên x86 và ARM để nhận diện nguồn phát sinh sự kiện.

## 1. Vì sao CPU cần cơ chế chuyển điều khiển?

Một chương trình bình thường chạy theo luồng điều khiển được xác định bởi bộ đếm chương trình (program counter, thường gọi là PC hoặc instruction pointer). CPU lấy lệnh, giải mã, thực thi rồi chuyển sang lệnh tiếp theo. Nếu chỉ có luồng tuần tự này, CPU sẽ khó phản hồi kịp thời những sự kiện không biết trước thời điểm xảy ra.

Ví dụ, một tiến trình yêu cầu đọc dữ liệu từ ổ đĩa. Thiết bị có thể mất vài mili giây để hoàn tất, trong khi CPU thực hiện hàng triệu chu kỳ trong khoảng thời gian đó. CPU không nên liên tục hỏi thiết bị xem dữ liệu đã sẵn sàng chưa. Thay vào đó, hệ điều hành cho tiến trình chờ, lập lịch cho công việc khác và để bộ điều khiển thiết bị phát tín hiệu khi thao tác hoàn tất.

Một ví dụ khác là bộ định thời. Nếu một tiến trình chiếm CPU quá lâu, hệ điều hành cần cơ hội giành lại CPU để lập lịch cho tiến trình khác. Bộ định thời phát sinh ngắt định kỳ hoặc theo cơ chế lập lịch đã cấu hình, giúp nhân hệ điều hành cập nhật thời gian và quyết định có chuyển tiến trình hay không.

Ngoại lệ có nguồn gốc khác. Nếu một lệnh chia cho 0 hoặc truy cập địa chỉ không hợp lệ, CPU phát hiện vấn đề trong quá trình thực thi lệnh đó. CPU chuyển sang handler để hệ điều hành quyết định có thể sửa lỗi, báo lỗi cho chương trình hay dừng tiến trình.

Có thể nhóm các tình huống chính như sau:

| Tình huống | Nguồn phát sinh | Tính chất | Mục đích xử lý |
|---|---|---|---|
| Thiết bị mạng nhận được gói tin | Thiết bị và bộ điều khiển ngắt | Thường bất đồng bộ với lệnh đang chạy | Đưa dữ liệu vào hàng đợi và đánh thức công việc mạng |
| Bộ định thời báo hết chu kỳ | Timer phần cứng | Bất đồng bộ | Cập nhật thời gian, xử lý timeout hoặc lập lịch |
| Lệnh chia cho 0 | Lệnh đang thực thi | Đồng bộ | Báo lỗi số học cho hệ điều hành |
| Truy cập trang nhớ chưa hiện diện | Lệnh đang thực thi và MMU | Đồng bộ | Ánh xạ trang, nạp dữ liệu hoặc báo lỗi bảo vệ |
| Lệnh breakpoint | Chương trình hoặc trình gỡ lỗi | Đồng bộ, có chủ đích | Tạm dừng để kiểm tra trạng thái |
| Lệnh gọi hệ thống | Chương trình người dùng | Đồng bộ, có chủ đích | Chuyển sang nhân để yêu cầu dịch vụ được bảo vệ |

## 2. Ngắt, ngoại lệ và bẫy đồng bộ

### Ngắt bất đồng bộ

Ngắt (interrupt) theo nghĩa thường gặp là sự kiện được báo từ bên ngoài luồng lệnh hiện tại, chẳng hạn thiết bị I/O hoặc bộ định thời. Sự kiện có thể xuất hiện trong khi CPU đang thực thi một chương trình khác. CPU thường tiếp nhận ngắt tại một ranh giới lệnh thích hợp, sau khi hoàn tất lệnh hiện tại hoặc tại điểm kiến trúc cho phép.

Ví dụ:

- Bộ điều khiển mạng báo có dữ liệu cần xử lý.
- Bộ điều khiển lưu trữ báo một yêu cầu DMA đã hoàn tất.
- Timer phát ngắt để hệ điều hành cập nhật tick hoặc kiểm tra lịch chạy.
- Một lõi CPU gửi inter-processor interrupt (IPI) để yêu cầu lõi khác thực hiện công việc như làm mất hiệu lực TLB hoặc phối hợp lập lịch.

Ngắt giúp CPU phản ứng với sự kiện mà không phải liên tục thăm dò thiết bị. Tuy nhiên, việc nhận ngắt có chi phí: CPU phải chuyển ngữ cảnh tối thiểu, chạy handler và có thể làm gián đoạn luồng công việc đang thực hiện.

### Ngoại lệ đồng bộ

Ngoại lệ (exception) thường phát sinh trực tiếp từ việc thực thi một lệnh. Vì gắn với lệnh cụ thể, nó có tính đồng bộ: nếu cùng trạng thái chương trình và cùng điều kiện đầu vào được lặp lại, ngoại lệ thường xuất hiện tại cùng vị trí lệnh.

Các nguồn phổ biến gồm:

- Chia số nguyên cho 0 hoặc tràn trong một số phép toán có kiểm tra.
- Thực thi mã lệnh không hợp lệ.
- Truy cập vùng nhớ không được phép.
- Lỗi dịch địa chỉ hoặc lỗi phân trang.
- Vi phạm căn chỉnh dữ liệu trên kiến trúc có yêu cầu alignment.
- Breakpoint hoặc chế độ thực thi từng bước do trình gỡ lỗi thiết lập.

Ngoại lệ không nhất thiết có nghĩa chương trình đã hỏng. Page fault là ví dụ quan trọng: lệnh truy cập một trang hợp lệ về mặt logic nhưng trang đó chưa được nạp vào RAM hoặc chưa được ánh xạ vào bảng trang của tiến trình. Hệ điều hành có thể nạp trang, cập nhật page table và cho CPU thực hiện lại lệnh. Ngược lại, nếu địa chỉ không hợp lệ hoặc quyền truy cập bị vi phạm, hệ điều hành có thể báo lỗi cho tiến trình.

### Bẫy đồng bộ và lệnh chủ động chuyển vào nhân

Bẫy (trap) là thuật ngữ được dùng theo nhiều cách tùy kiến trúc và tài liệu. Trong cách phân loại quen thuộc của x86, trap là một loại ngoại lệ được báo sau khi lệnh liên quan đã thực thi; địa chỉ quay về thường trỏ đến lệnh tiếp theo. Breakpoint là ví dụ điển hình. Trong cách nói rộng hơn, bẫy đồng bộ có thể chỉ một lối vào handler do chương trình chủ động kích hoạt bằng một lệnh đặc biệt.

Lệnh gọi hệ thống (system call) thuộc nhóm chuyển điều khiển đồng bộ có chủ đích. Chương trình người dùng thực hiện một lệnh như SYSCALL trên x86-64 hoặc SVC trên AArch64. CPU chuyển sang mức đặc quyền của hệ điều hành và đi vào điểm vào đã cấu hình. Nhân kiểm tra tham số, thực hiện dịch vụ được yêu cầu rồi trả kết quả về chương trình.

Một số tài liệu cũ gọi cơ chế này là software interrupt hoặc trap instruction. Cách gọi cụ thể phụ thuộc ISA; không nên suy ra rằng mọi system call hiện đại đều được triển khai bằng cùng một vector ngắt phần cứng.

### So sánh ba nhóm sự kiện

| Tiêu chí | Ngắt phần cứng | Ngoại lệ đồng bộ | Bẫy/lối vào đồng bộ có chủ đích |
|---|---|---|---|
| Nguồn | Thiết bị, timer, lõi CPU khác | Điều kiện khi thực thi lệnh | Lệnh đặc biệt của chương trình hoặc trình gỡ lỗi |
| Quan hệ với lệnh hiện tại | Không do lệnh hiện tại trực tiếp gây ra | Gắn với một lệnh cụ thể | Gắn với lệnh kích hoạt |
| Thời điểm | CPU tiếp nhận tại điểm kiến trúc cho phép | Khi CPU phát hiện điều kiện | Khi CPU thực hiện lệnh kích hoạt |
| Ví dụ | IRQ từ NIC, timer IRQ, IPI | Page fault, divide error, invalid opcode | SYSCALL, SVC, breakpoint |
| Mục đích thường gặp | Phản hồi sự kiện bên ngoài | Xử lý lỗi hoặc điều kiện đặc biệt | Yêu cầu dịch vụ, debug hoặc chuyển chế độ có chủ đích |

Điểm cần nhớ là thuật ngữ giữa các ISA không hoàn toàn đồng nhất. Khi đọc tài liệu kiến trúc, cần xác định tác giả đang dùng “trap” theo nghĩa phân loại exception cụ thể hay theo nghĩa rộng là một lối vào đồng bộ.

## 3. Phân loại fault, trap và abort

Trong tài liệu x86, ngoại lệ đồng bộ thường được chia thành fault, trap và abort. Đây là cách phân loại hữu ích để suy luận địa chỉ quay về và khả năng thực hiện lại lệnh.

| Loại | Thời điểm phát hiện | Địa chỉ lệnh khi quay về | Khả năng tiếp tục |
|---|---|---|---|
| Fault | Trước khi lệnh hoàn tất về mặt kiến trúc | Thường trỏ đến lệnh gây lỗi | Có thể sửa điều kiện rồi thực hiện lại lệnh |
| Trap | Sau khi lệnh liên quan đã hoàn tất | Thường trỏ đến lệnh kế tiếp | Tiếp tục từ lệnh sau khi handler hoàn tất |
| Abort | Lỗi nghiêm trọng, không bảo đảm khôi phục chính xác | Có thể không xác định hoặc không hữu ích để tiếp tục | Thường không thể tiếp tục an toàn |

**Fault** thường cho phép hệ điều hành sửa nguyên nhân rồi cho CPU chạy lại lệnh. Page fault là ví dụ quan trọng. Nếu trang hợp lệ nhưng chưa có trong RAM, handler có thể nạp trang và cập nhật bảng trang. Khi quay về, CPU thực hiện lại lệnh truy cập ban đầu. Nếu lỗi do quyền truy cập, hệ điều hành có thể gửi tín hiệu lỗi cho tiến trình thay vì thử lại.

**Trap** thường được báo sau khi lệnh hoàn tất. Breakpoint là ví dụ: trình gỡ lỗi muốn dừng chương trình tại một điểm đã xác định để quan sát trạng thái. Sau khi xử lý breakpoint, chương trình tiếp tục từ vị trí tiếp theo theo quy tắc của ISA và debugger.

**Abort** biểu thị tình huống nghiêm trọng mà trạng thái thực thi có thể không khôi phục đáng tin cậy. Machine check trong một số trường hợp lỗi phần cứng nghiêm trọng là ví dụ. Hệ điều hành có thể ghi nhận thông tin chẩn đoán, cô lập CPU hoặc thiết bị, dừng tiến trình hay panic toàn hệ thống tùy mức độ.

Cách phân loại và tên gọi cụ thể thay đổi theo kiến trúc. Không phải mọi ISA đều dùng chính xác ba nhãn fault/trap/abort như x86. Vì vậy, hãy xem tài liệu ISA khi cần xác định chính xác PC được lưu và quy tắc quay về.

## 4. Vector sự kiện và bảng handler

CPU cần biết phải chuyển đến đâu khi một sự kiện xảy ra. Mỗi loại ngắt hoặc ngoại lệ được gắn với một số hiệu vector hoặc một vị trí trong bảng vector. Phần cứng và hệ điều hành phối hợp để ánh xạ vector đó tới handler phù hợp.

### Trên x86

Trong chế độ bảo vệ và long mode, x86 dùng Interrupt Descriptor Table (IDT). IDT chứa các descriptor mô tả điểm vào cho từng vector. Khi có exception hoặc interrupt, CPU dùng vector để tra descriptor, kiểm tra thuộc tính và chuyển đến handler. Descriptor có thể xác định interrupt gate hoặc trap gate; các cổng này có quy tắc ảnh hưởng đến trạng thái cho phép nhận ngắt khi vào handler.

Một số vector x86 được kiến trúc quy định cho các ngoại lệ như divide error, invalid opcode, breakpoint và page fault. Các vector còn lại có thể được hệ điều hành và nền tảng sử dụng cho ngắt phần cứng hoặc mục đích khác theo cấu hình.

### Trên ARM AArch64

AArch64 dùng bảng vector exception. Điểm vào phụ thuộc loại exception và mức đặc quyền nguồn/đích. Các nhóm quan trọng gồm synchronous exception, IRQ, FIQ và SError. Mỗi nhóm có vùng điểm vào riêng trong vector table. Lệnh SVC tạo synchronous exception để chuyển vào nhân; IRQ thường dùng cho ngắt phần cứng có thể che; FIQ có mức ưu tiên và mục đích riêng theo cấu hình nền tảng; SError báo một số lỗi hệ thống bất đồng bộ.

### Vai trò của bộ điều khiển ngắt

Thiết bị thường không tự chọn trực tiếp hàm handler của hệ điều hành. Một bộ điều khiển ngắt quản lý việc định tuyến, ưu tiên, che/mở và phân phối ngắt tới lõi CPU.

- Trên hệ thống x86 đa lõi, Local APIC nhận và điều phối ngắt cho từng lõi; I/O APIC hoặc cơ chế MSI/MSI-X hỗ trợ định tuyến ngắt từ thiết bị.
- Trên hệ thống ARM, Generic Interrupt Controller (GIC) phân phối IRQ/FIQ tới các lõi và quản lý trạng thái ưu tiên, mục tiêu và xác nhận ngắt.
- Thiết bị PCIe có thể phát MSI/MSI-X bằng cách ghi thông điệp vào địa chỉ được cấu hình, thay vì kéo một đường tín hiệu IRQ vật lý riêng.

Vector CPU và số IRQ của bộ điều khiển không nhất thiết là cùng một con số. Bộ điều khiển có thể ánh xạ một IRQ thiết bị sang vector CPU đã được hệ điều hành cấp phát. Điều này giúp hệ điều hành phân phối tải và tránh xung đột giữa các thiết bị.

## 5. CPU chuyển vào handler như thế nào?

Khi nhận một sự kiện, CPU phải chuyển quyền điều khiển sang mã xử lý nhưng vẫn giữ đủ thông tin để có thể tiếp tục, báo lỗi hoặc dừng an toàn. Các chi tiết phụ thuộc ISA và chế độ đặc quyền, nhưng luồng tổng quát thường gồm:

1. CPU xác định loại sự kiện và vector tương ứng.
2. CPU hoàn tất hoặc dừng lệnh theo quy tắc của sự kiện.
3. CPU lưu một phần trạng thái điều khiển, chẳng hạn địa chỉ quay về và các cờ cần thiết.
4. Nếu cần chuyển từ user mode sang kernel mode, kiến trúc có thể tự chuyển sang stack đặc quyền hoặc để mã entry của kernel thực hiện việc chuyển stack theo quy tắc ISA.
5. CPU lấy địa chỉ handler từ IDT, vector table hoặc cơ chế entry riêng của ISA (chẳng hạn MSR cấu hình cho SYSCALL) rồi chuyển thực thi đến đó.
6. Phần mở đầu handler lưu thêm các thanh ghi cần thiết và tạo khung ngữ cảnh cho nhân.
7. Handler xử lý sự kiện, xác nhận ngắt với bộ điều khiển nếu cần và lên lịch công việc tiếp theo.
8. Phần kết thúc khôi phục trạng thái phù hợp và dùng lệnh quay về đặc quyền như IRETQ, ERET hoặc SRET tùy kiến trúc.

~~~mermaid
flowchart TD
    A[Chương trình đang chạy] --> B{Sự kiện nào xảy ra?}
    B -->|Thiết bị hoặc timer| C[Ngắt bất đồng bộ]
    B -->|Lệnh gây điều kiện đặc biệt| D[Ngoại lệ đồng bộ]
    B -->|Lệnh chủ động| E[Bẫy hoặc system call]
    C --> F[Chọn vector và điểm vào]
    D --> F
    E --> F
    F --> G[CPU lưu trạng thái và chuyển đặc quyền nếu cần]
    G --> H[Handler của nhân]
    H --> I[Xử lý, xác nhận hoặc lập lịch công việc]
    I --> J[Khôi phục trạng thái và quay về]
    J --> K[Tiếp tục, thử lại lệnh hoặc kết thúc tiến trình]
~~~

CPU không nhất thiết tự lưu toàn bộ mọi thanh ghi. Trạng thái được phần cứng lưu tự động thường chỉ là phần tối thiểu theo ISA; mã vào handler hoặc quy ước gọi của nhân chịu trách nhiệm lưu thêm những thanh ghi cần bảo toàn. Vì vậy, mã assembly của entry stub và interrupt handler phải tuân thủ chặt chẽ quy ước của kiến trúc và ABI nội bộ của kernel.

Nếu sự kiện xảy ra khi CPU đang ở kernel mode, việc chuyển vào handler không nhất thiết có chuyển đặc quyền mới. Kernel cũng phải phân biệt lỗi có thể khôi phục với lỗi không thể khôi phục. Ví dụ, một page fault trong kernel có thể là lỗi lập trình nghiêm trọng, nhưng một số vùng mã được đánh dấu có thể có exception table để chuyển lỗi truy cập bộ nhớ thành kết quả có thể xử lý.

## 6. Xử lý ngắt phần cứng trong hệ điều hành

Một interrupt handler cần phản hồi đủ nhanh để thiết bị không bị mất sự kiện hoặc dữ liệu. Tuy nhiên, không phải mọi công việc liên quan đến thiết bị đều cần làm ngay trong ngữ cảnh ngắt.

### Phần xử lý nhanh và công việc trì hoãn

Nhiều hệ điều hành chia xử lý ngắt thành phần nhanh (top half hoặc hard IRQ handler) và phần công việc trì hoãn (bottom half hoặc deferred work). Tên gọi và cơ chế cụ thể khác nhau giữa các kernel, nhưng ý tưởng chung là:

- Phần nhanh xác nhận nguồn ngắt, đọc trạng thái cần thiết, lấy dữ liệu tối thiểu hoặc đưa sự kiện vào hàng đợi.
- Phần trì hoãn thực hiện công việc dài hơn như xử lý gói mạng, hoàn tất I/O phức tạp hoặc cập nhật cấu trúc dữ liệu có thể chờ.
- Khi công việc trì hoãn hoàn tất, hệ điều hành có thể đánh thức tiến trình đang chờ kết quả.

Trên Linux, các cơ chế liên quan gồm softirq, tasklet trong những phiên bản/cấu hình còn hỗ trợ, workqueue và threaded IRQ. Trên hệ điều hành khác, tên và quy tắc thực thi có thể khác.

Handler ở ngữ cảnh ngắt cứng thường không được ngủ chờ (sleep), vì nó có thể đang giữ CPU ở trạng thái không cho phép lập lịch bình thường. Handler nên ngắn, hạn chế cấp phát bộ nhớ có thể chặn và dùng cơ chế đồng bộ phù hợp với ngữ cảnh. Nếu cần thao tác có thể ngủ, công việc nên được chuyển sang thread hoặc worker thích hợp.

### Xác nhận và kết thúc ngắt

Bộ điều khiển ngắt thường cần được thông báo rằng CPU đã nhận hoặc xử lý xong một ngắt. Trong nhiều thiết kế, handler hoặc mã điều phối của kernel thực hiện thao tác end-of-interrupt (EOI) vào thời điểm phù hợp. Nếu không xác nhận đúng cách, bộ điều khiển có thể tiếp tục giữ ngắt ở trạng thái đang phục vụ hoặc không phân phối các ngắt tiếp theo theo dự kiến.

Một số thiết bị yêu cầu driver đọc thanh ghi trạng thái hoặc xóa bit pending trước khi kết thúc ngắt. Nếu không, đường IRQ có thể vẫn được khẳng định và tạo ra interrupt storm: CPU liên tục vào cùng handler mà không có tiến triển hữu ích.

### Ưu tiên và che ngắt

Hệ thống có thể phân loại ngắt theo mức ưu tiên. Một ngắt ưu tiên cao có thể được phép chen vào handler ưu tiên thấp, tùy kiến trúc và chính sách kernel. Một số ngắt có thể được che tạm thời để bảo vệ vùng dữ liệu hoặc tránh tái nhập không an toàn. NMI (non-maskable interrupt) trên x86 là ví dụ về loại ngắt không bị vô hiệu hóa bằng cơ chế che ngắt thông thường; nó dành cho một số tình huống đặc biệt như giám sát lỗi phần cứng hoặc chẩn đoán.

Che ngắt quá lâu làm tăng interrupt latency: khoảng thời gian từ khi thiết bị phát sự kiện đến khi CPU bắt đầu xử lý. Độ trễ cao có thể làm giảm hiệu năng I/O hoặc khiến thiết bị mất dữ liệu nếu bộ đệm của nó bị tràn.

## 7. Xử lý ngoại lệ và lỗi chương trình

Khi ngoại lệ xảy ra, handler của nhân phải xác định nguồn phát sinh, ngữ cảnh thực thi và khả năng phục hồi.

### Ngoại lệ trong chương trình người dùng

Nếu một tiến trình ở user mode gây ra lỗi, hệ điều hành thường cô lập lỗi trong phạm vi tiến trình đó. Trên Unix-like, kernel có thể chuyển ngoại lệ thành signal gửi cho tiến trình. Một số ánh xạ quen thuộc trên Linux gồm:

| Nguyên nhân | Signal thường gặp | Ý nghĩa |
|---|---|---|
| Chia cho 0 hoặc một số lỗi số học | SIGFPE | Lỗi phép toán số học |
| Truy cập bộ nhớ không hợp lệ hoặc vi phạm quyền | SIGSEGV | Vi phạm phân đoạn/bảo vệ bộ nhớ |
| Truy cập địa chỉ không căn chỉnh trong trường hợp kiến trúc và cấu hình hỗ trợ báo lỗi | SIGBUS | Lỗi bus hoặc truy cập bộ nhớ |
| Thực thi opcode không hợp lệ | SIGILL | Lệnh không hợp lệ |
| Breakpoint hoặc single-step | SIGTRAP | Sự kiện phục vụ debug |

Các ánh xạ này phụ thuộc kiến trúc, hệ điều hành và chi tiết lỗi; không phải mọi ngoại lệ đều ánh xạ một-một sang một signal. Tiến trình có thể cài signal handler cho một số signal, nhưng không thể bỏ qua mọi lỗi hay tiếp tục an toàn từ mọi địa chỉ. Nếu handler không xử lý được hoặc signal có hành động mặc định kết thúc, kernel dừng tiến trình và có thể tạo core dump theo cấu hình.

### Ngoại lệ trong kernel mode

Lỗi trong kernel mode cần thận trọng hơn vì kernel chia sẻ không gian thực thi đặc quyền và quản lý tài nguyên toàn hệ thống. Một lỗi dereference con trỏ sai trong driver có thể làm hỏng dữ liệu của nhiều tiến trình.

Tùy loại lỗi và vị trí phát sinh, kernel có thể:

- Khôi phục bằng exception table hoặc cơ chế fixup đã được thiết kế trước.
- Ghi log, báo lỗi cho tiến trình đang gọi và trả về mã lỗi.
- Dừng một thành phần hoặc cô lập thiết bị bị lỗi.
- Phát sinh kernel oops hoặc panic nếu trạng thái hệ thống không còn an toàn để tiếp tục.

Không nên xem việc bắt mọi exception trong kernel là cách sửa lỗi. Nếu trạng thái dữ liệu đã bị hỏng, tiếp tục chạy có thể gây hậu quả nghiêm trọng hơn việc dừng hệ thống có kiểm soát.

### Page fault: ví dụ về ngoại lệ có thể phục hồi

Khi lệnh truy cập một địa chỉ ảo, MMU tra cứu page table và kiểm tra quyền. Nếu trang chưa hiện diện hoặc quyền chưa cho phép, CPU phát sinh page fault. Trên x86, địa chỉ gây lỗi được ghi trong CR2 và mã lỗi page fault cung cấp thông tin về loại truy cập và nguyên nhân theo kiến trúc.

Handler của kernel kiểm tra vùng nhớ ảo mà tiến trình sở hữu:

1. Nếu địa chỉ thuộc vùng hợp lệ và trang chỉ chưa được nạp, kernel có thể cấp frame, đọc nội dung từ file hoặc swap, cập nhật page table.
2. Nếu lỗi là copy-on-write, kernel có thể cấp một trang riêng, sao chép dữ liệu và cập nhật quyền ghi.
3. Nếu địa chỉ nằm ngoài vùng hợp lệ hoặc vi phạm quyền, kernel báo lỗi cho tiến trình.
4. Nếu handler sửa được nguyên nhân, CPU quay lại lệnh gây page fault để thực hiện lại.

Điều này cho thấy page fault không đồng nghĩa với segmentation fault. Page fault là sự kiện phần cứng; sau khi xem xét ngữ cảnh, kernel mới quyết định đó là tình huống bình thường cần xử lý hay lỗi truy cập cần báo cho chương trình.

## 8. System call là lối vào đồng bộ có chủ đích

Chương trình người dùng không được phép trực tiếp thực hiện mọi thao tác đặc quyền như truy cập thiết bị tùy ý, thay đổi page table hoặc điều khiển bộ lập lịch. Thay vào đó, nó yêu cầu kernel cung cấp dịch vụ qua system call.

Một system call thường có các bước:

1. Chương trình đặt số hiệu system call và tham số vào các thanh ghi theo ABI.
2. Chương trình thực hiện lệnh chuyển đặc quyền, chẳng hạn SYSCALL trên x86-64 hoặc SVC trên AArch64.
3. CPU chuyển đến điểm vào kernel đã cấu hình và lưu trạng thái theo quy tắc ISA.
4. Mã entry của kernel lưu thêm thanh ghi, xác định số hiệu và kiểm tra tham số.
5. Kernel thực hiện dịch vụ được yêu cầu, ví dụ đọc file, tạo tiến trình hoặc gửi dữ liệu qua socket.
6. Kernel đặt mã kết quả, khôi phục trạng thái và quay lại user mode.

Ví dụ ở mức C:

~~~c
#include <unistd.h>

int main(void) {
    const char message[] = "Xin chao tu user mode\n";
    write(STDOUT_FILENO, message, sizeof(message) - 1);
    return 0;
}
~~~

Lời gọi write() trong thư viện C thường đi qua wrapper thực hiện system call phù hợp với ABI của hệ thống. Chương trình không cần tự viết lệnh SYSCALL; thư viện và runtime đảm nhiệm chi tiết gọi hệ thống.

Ví dụ lệnh minh họa trên kiến trúc:

~~~asm
; x86-64: lệnh SYSCALL chuyển vào điểm vào system call của kernel
mov eax, 1          ; số hiệu system call write trên Linux x86-64
mov edi, 1          ; file descriptor stdout
lea rsi, [rel msg]  ; địa chỉ bộ đệm
mov edx, 6          ; số byte của chuỗi Hello và ký tự xuống dòng
syscall

; AArch64: SVC tạo synchronous exception để vào kernel
mov x8, #64         // số hiệu write trên Linux AArch64
mov x0, #1          // file descriptor stdout
adr x1, message     // địa chỉ bộ đệm
mov x2, #6          // số byte của chuỗi Hello và ký tự xuống dòng
svc #0
~~~

Trong đoạn lệnh rút gọn, msg và message là địa chỉ của bộ đệm 6 byte chứa chuỗi Hello và ký tự xuống dòng; bộ đệm được khai báo riêng trong vùng dữ liệu. Các số hiệu và thanh ghi trong ví dụ là quy ước Linux cho từng ABI, không phải quy tắc chung của mọi hệ điều hành. Một system call cũng không đảm bảo thành công: kernel phải kiểm tra quyền, địa chỉ bộ nhớ, kích thước và trạng thái tài nguyên trước khi thực hiện.

System call khác với ngắt thiết bị ở tính chủ động và đồng bộ. Chương trình biết thời điểm nó gọi system call; ngắt thiết bị có thể đến khi một luồng bất kỳ đang chạy. Tuy vậy, cả hai đều dùng cơ chế chuyển điều khiển vào mã đặc quyền và cần quy tắc lưu/khôi phục trạng thái.

## 9. Đọc ví dụ ngoại lệ trên x86

Một số lệnh x86 thường dùng khi học hoặc gỡ lỗi:

~~~asm
; Chia cho 0: tạo divide error (#DE)
mov eax, 10
xor edx, edx
xor ecx, ecx
div ecx

; Opcode không hợp lệ theo kiến trúc: tạo invalid opcode (#UD)
ud2

; Breakpoint: tạo breakpoint exception (#BP)
int3
~~~

Ba trường hợp minh họa ba mục đích khác nhau:

- DIV với mẫu số bằng 0 tạo ngoại lệ đồng bộ do điều kiện toán học không hợp lệ.
- UD2 luôn tạo invalid opcode exception, thường được dùng để đánh dấu đường thực thi không được phép tới hoặc để kiểm thử handler.
- INT3 tạo breakpoint exception để debugger dừng chương trình tại điểm đã đặt.

Trên ARM AArch64, các lệnh tương đương về mục đích có thể gồm BRK để tạo breakpoint và SVC để yêu cầu dịch vụ kernel. Không nên giả định opcode, vector hoặc quy tắc PC của x86 áp dụng nguyên vẹn cho ARM.

## 10. Độ trễ, mất ngắt và các lỗi vận hành

Ngắt giúp hệ thống phản hồi nhanh, nhưng xử lý ngắt cũng có thể trở thành nguồn gây lỗi hoặc giảm hiệu năng.

| Hiện tượng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| CPU dành nhiều thời gian trong handler | Ngắt đến quá dày hoặc handler làm quá nhiều việc | Đo tần suất IRQ, rút ngắn phần xử lý nhanh, chuyển việc sang worker |
| Thiết bị liên tục phát cùng một ngắt | Driver chưa xóa trạng thái pending hoặc xác nhận sai | Kiểm tra thanh ghi thiết bị, quy trình acknowledge và EOI |
| Dữ liệu I/O bị mất | Độ trễ xử lý cao hoặc bộ đệm thiết bị tràn | Kiểm tra interrupt latency, DMA ring và cơ chế điều tiết |
| Một lõi CPU quá tải bởi IRQ | Ngắt tập trung vào một CPU hoặc affinity chưa phù hợp | Quan sát phân phối IRQ, cân nhắc RSS, MSI-X và IRQ affinity |
| Tiến trình nhận SIGSEGV | Truy cập vùng nhớ sai hoặc vi phạm quyền | Kiểm tra địa chỉ lỗi, backtrace, core dump và page fault code |
| Hệ thống panic sau exception | Lỗi nghiêm trọng trong kernel hoặc driver | Đọc log kernel, xác định ngữ cảnh và tái hiện với symbol phù hợp |

Một số khái niệm giúp đánh giá hiệu năng:

- **Interrupt latency**: thời gian từ khi sự kiện được phát đến khi CPU bắt đầu handler.
- **Handler execution time**: thời gian CPU dành cho xử lý ngắt.
- **Interrupt storm**: ngắt xuất hiện liên tục với tốc độ cao, thường do thiết bị hoặc driver không xử lý/xác nhận đúng.
- **IRQ affinity**: chính sách gán một IRQ cho một hoặc nhiều CPU cụ thể.
- **Interrupt coalescing**: thiết bị gom nhiều sự kiện thành một lần báo ngắt để giảm overhead, đổi lại có thể tăng độ trễ từng sự kiện.

Không phải mọi hệ thống đều tối ưu theo cùng một hướng. Thiết bị mạng tốc độ cao có thể ưu tiên throughput và gom ngắt; thiết bị điều khiển thời gian thực có thể ưu tiên độ trễ thấp và khả năng phản hồi dự đoán được.

## 11. Quy trình quan sát và gỡ lỗi

Khi điều tra một lỗi liên quan đến ngắt hoặc ngoại lệ, hãy bắt đầu từ loại sự kiện rồi lần theo đường đi đến handler.

**Với ngắt phần cứng:**

1. Xác định thiết bị hoặc nguồn timer phát ngắt.
2. Quan sát số lượng IRQ và CPU nhận IRQ. Trên Linux có thể xem /proc/interrupts.
3. Kiểm tra driver đã đăng ký handler và bộ điều khiển đã định tuyến đúng chưa.
4. Xác định handler có xác nhận trạng thái thiết bị và EOI đúng lúc không.
5. Đo thời gian xử lý, tần suất và mức độ phân phối tải giữa các CPU.

**Với ngoại lệ đồng bộ:**

1. Ghi nhận loại exception, địa chỉ lệnh và địa chỉ dữ liệu liên quan.
2. Xác định tiến trình đang ở user mode hay kernel mode.
3. Đọc backtrace và thanh ghi tại thời điểm lỗi.
4. Với page fault, kiểm tra địa chỉ lỗi, quyền vùng nhớ và trạng thái page table.
5. Với lỗi user mode, kiểm tra signal, core dump và vị trí lệnh gây lỗi.
6. Với lỗi kernel mode, xác định driver hoặc đường gọi liên quan trước khi kết luận nguyên nhân.

Trên Linux, các công cụ và nguồn thông tin thường hữu ích gồm:

~~~sh
cat /proc/interrupts
dmesg
journalctl -k
strace -f -e trace=read,write,openat,close ./program
~~~

/proc/interrupts cho thấy số lần ngắt theo CPU và tên nguồn IRQ đã đăng ký. dmesg và journalctl -k hiển thị thông điệp kernel. strace giúp quan sát system call và signal mà tiến trình gặp phải; nó không thay thế debugger khi cần xem chính xác thanh ghi hoặc lệnh CPU gây exception.

## 12. Những điểm cần nhớ

- Ngắt phần cứng thường bất đồng bộ với luồng lệnh; ngoại lệ phát sinh đồng bộ từ việc thực thi một lệnh.
- Bẫy đồng bộ thường là lối vào có chủ đích, chẳng hạn breakpoint hoặc system call; cách dùng thuật ngữ phụ thuộc ISA.
- Fault có thể cho phép sửa nguyên nhân rồi thực hiện lại lệnh; trap thường được báo sau lệnh; abort biểu thị lỗi nghiêm trọng khó khôi phục.
- Vector và bảng handler ánh xạ sự kiện đến mã xử lý; bộ điều khiển ngắt quản lý định tuyến và ưu tiên IRQ.
- CPU lưu một phần trạng thái khi chuyển vào handler; entry code của kernel lưu thêm trạng thái theo quy ước kiến trúc.
- Handler phần cứng cần ngắn và xác nhận ngắt đúng cách; công việc dài thường được trì hoãn sang worker hoặc ngữ cảnh có thể lập lịch.
- Ngoại lệ ở user mode thường được cô lập trong tiến trình; ngoại lệ ở kernel mode có thể ảnh hưởng toàn hệ thống.
- System call là cơ chế chuyển đặc quyền đồng bộ để chương trình yêu cầu dịch vụ của kernel.

## 13. Tự kiểm tra cách hiểu

1. Một card mạng báo đã nhận dữ liệu trong khi CPU đang chạy một tiến trình tính toán. Đây là ngắt hay ngoại lệ? Vì sao?
2. Một lệnh truy cập trang nhớ hợp lệ nhưng trang chưa được nạp vào RAM gây page fault. Vì sao kernel có thể xử lý xong rồi cho chạy lại chính lệnh đó?
3. Khi debugger đặt breakpoint bằng lệnh INT3, tại sao đây là sự kiện đồng bộ?
4. Vì sao interrupt handler thường chỉ làm công việc tối thiểu rồi chuyển phần xử lý dài sang worker?
5. Một thiết bị liên tục phát IRQ dù driver đã chạy handler. Những bước nào giúp xác định thiết bị chưa xóa trạng thái pending hay kernel chưa gửi EOI?
6. Vì sao system call là một lối vào đồng bộ có chủ đích, trong khi timer interrupt là bất đồng bộ?
7. Nếu page fault xảy ra trong kernel mode, tại sao không thể mặc định gửi SIGSEGV cho một tiến trình người dùng?

Hãy dùng các câu hỏi này để kiểm tra khả năng nối ba lớp: ISA quy định CPU phát hiện và chuyển sự kiện như thế nào; kiến trúc phần cứng định tuyến sự kiện ra sao; và hệ điều hành xử lý, cô lập hoặc phục hồi sự kiện trong từng ngữ cảnh thực thi.


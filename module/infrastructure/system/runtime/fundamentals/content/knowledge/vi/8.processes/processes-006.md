# Chuyển ngữ cảnh giữa các tiến trình và chi phí liên quan

## 1. Vì sao hệ điều hành phải chuyển ngữ cảnh?

Một máy tính thường phải phục vụ nhiều chương trình cùng lúc: trình duyệt chờ mạng, dịch vụ nền xử lý yêu cầu, trình soạn thảo nhận thao tác người dùng và các tác vụ hệ thống thực hiện công việc riêng. Trong khi mỗi nhân CPU chỉ thực thi một luồng lệnh tại một thời điểm, hệ điều hành vẫn tạo cảm giác nhiều chương trình cùng hoạt động bằng cách **phân chia thời gian CPU và chuyển quyền thực thi giữa các luồng**.

Khi hệ điều hành tạm dừng một luồng và cho luồng khác tiếp tục, nó phải bảo toàn trạng thái cần thiết của luồng cũ, chọn luồng tiếp theo, khôi phục trạng thái của luồng đó và tiếp tục thực thi. Quá trình này gọi là **context switch (chuyển ngữ cảnh)**.

Bài học thuộc chương **Tiến trình** của mô-đun **RUNTIME_FUNDAMENTALS**, tập trung vào runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Trọng tâm là cách OS quản lý các đơn vị thực thi, tại sao cần chuyển ngữ cảnh và chi phí có thể xuất hiện ở CPU, bộ nhớ, độ trễ và hiệu năng tổng thể.

Trước hết cần phân biệt:

| Khái niệm | Vai trò |
|---|---|
| **Program (chương trình)** | Mã và dữ liệu mô tả công việc cần thực hiện |
| **Process (tiến trình)** | Thực thể OS quản lý, gắn với không gian địa chỉ và tài nguyên |
| **Thread (luồng)** | Luồng điều khiển có trạng thái CPU riêng; thường là đơn vị OS lập lịch |
| **Context (ngữ cảnh)** | Trạng thái cần bảo toàn để một luồng hoặc đơn vị thực thi có thể tiếp tục đúng vị trí |
| **Context switch** | Chuyển CPU từ luồng đang chạy sang luồng khác, kèm việc lưu/khôi phục trạng thái cần thiết |
| **Scheduler (bộ lập lịch)** | Chọn luồng nào được cấp CPU và thời điểm được chạy |

Trong nhiều hệ điều hành đa nhiệm hiện đại, scheduler **lập lịch thread**, không đơn giản chuyển một process như một khối duy nhất. Vì vậy, cụm từ “chuyển ngữ cảnh giữa các tiến trình” thường nói đến trường hợp CPU chuyển từ một thread thuộc process A sang thread thuộc process B. Một context switch cũng có thể xảy ra giữa hai thread **cùng một process**.

## 2. Context là những trạng thái nào?

Để một luồng tiếp tục như thể nó chưa bị tạm dừng, hệ thống phải giữ được trạng thái kiến trúc và trạng thái quản lý liên quan.

| Thành phần trạng thái | Vai trò |
|---|---|
| **Program counter / instruction pointer (PC/IP)** | Địa chỉ lệnh tiếp theo cần thực thi |
| **Stack pointer (SP)** | Vị trí stack hiện tại của luồng |
| **General-purpose registers** | Các giá trị trung gian, địa chỉ và toán hạng đang sử dụng |
| **Flags / status register** | Cờ điều kiện và trạng thái kiến trúc cần thiết |
| **Floating-point/vector state** | Trạng thái FPU, SIMD/vector nếu luồng đã sử dụng |
| **Thread-local state** | Thông tin gắn với luồng như TLS và trạng thái runtime liên quan |
| **Kernel execution state** | Kernel stack, trạng thái chờ, thông tin lập lịch và quyền tiếp tục |
| **Memory-management context** | Thông tin không gian địa chỉ, page-table root hoặc định danh địa chỉ tùy kiến trúc |

Không phải mọi trường đều được sao chép vào một cấu trúc duy nhất ở mọi lần chuyển. Phần cứng và kernel có thể lưu một số trạng thái tự động khi vào ngắt hoặc trap; phần còn lại được lưu theo quy ước kiến trúc và hệ điều hành. Một số trạng thái mở rộng có thể được quản lý tối ưu theo cách riêng.

**Context không phải toàn bộ RAM của process.** Khi chuyển thread, hệ thống không sao chép toàn bộ heap hoặc mọi trang bộ nhớ. Nó bảo toàn trạng thái thực thi và chuyển sang không gian địa chỉ phù hợp; các trang bộ nhớ vẫn tồn tại theo vòng đời của process và cơ chế quản lý bộ nhớ.

## 3. Điều gì khiến một context switch xảy ra?

Có hai nhóm tình huống lớn: luồng tự nguyện nhường CPU hoặc hệ điều hành quyết định tạm dừng luồng đang chạy.

### 3.1. Chuyển ngữ cảnh tự nguyện (voluntary)

Luồng hiện tại không thể hoặc không muốn tiếp tục chạy ngay, nên chuyển sang trạng thái chờ hoặc nhường quyền:

- Chờ đọc/ghi file, mạng hoặc thiết bị I/O.
- Chờ mutex, semaphore, condition variable hoặc sự kiện đồng bộ.
- Gọi thao tác sleep hoặc chờ timer.
- Chủ động yield CPU.
- Chờ một thread, process hoặc tác vụ khác hoàn tất.

Ví dụ, một luồng yêu cầu đọc dữ liệu từ thiết bị. Nếu dữ liệu chưa sẵn sàng, luồng có thể bị block. Scheduler chọn một luồng khác đang sẵn sàng để sử dụng CPU trong thời gian chờ.

### 3.2. Chuyển ngữ cảnh không tự nguyện (involuntary)

Luồng đang chạy vẫn muốn tiếp tục, nhưng hệ điều hành quyết định chuyển CPU:

- Hết quantum/time slice theo chính sách lập lịch.
- Một luồng có ưu tiên cao hơn trở nên sẵn sàng.
- Kernel cần cân bằng tải giữa các CPU.
- Có sự kiện hệ thống hoặc chính sách lập lịch yêu cầu preemption.

Luồng bị preempt thường được đưa về trạng thái sẵn sàng, giữ trạng thái để tiếp tục sau đó.

### 3.3. Ngắt không đồng nghĩa luôn có context switch

**Interrupt** làm CPU chuyển sang xử lý một sự kiện, thường thông qua mã handler của kernel. Sau khi xử lý, CPU có thể quay lại chính luồng trước đó. Context switch chỉ xảy ra nếu kernel quyết định tiếp tục một luồng khác.

Tương tự, một system call làm CPU chuyển từ user mode sang kernel mode, nhưng **không tự động đồng nghĩa đổi thread hoặc process**. Kernel có thể xử lý system call rồi trả về cùng luồng. Chỉ khi luồng bị block, bị preempt hoặc scheduler chọn luồng khác thì mới có context switch.

| Sự kiện | Có chắc chắn đổi thread không? | Giải thích |
|---|---|---|
| System call ngắn | Không | Có thể xử lý xong và quay lại cùng thread |
| Interrupt phần cứng | Không | Handler kết thúc có thể khôi phục thread cũ |
| Chờ I/O chưa hoàn tất | Thường có | Thread bị block, scheduler chọn thread khác |
| Hết time slice | Thường có nếu có thread khác phù hợp | Thread hiện tại bị preempt |
| Yield | Có thể | Scheduler có cơ hội chọn thread khác |
| Thread đang chạy tiếp tục tính toán | Không | Không có lý do chuyển quyền thực thi |

## 4. Các bước cơ bản của một lần chuyển ngữ cảnh

Một context switch giữa hai thread có thể hình dung như sau:

1. **Đi vào kernel:** sự kiện, trap, system call hoặc cơ chế preemption đưa CPU vào chế độ xử lý của kernel.
2. **Bảo toàn trạng thái thread hiện tại:** lưu những thanh ghi và trạng thái cần thiết vào vùng quản lý thread hoặc kernel stack.
3. **Cập nhật trạng thái lập lịch:** thread hiện tại được đánh dấu ready, waiting hoặc trạng thái phù hợp khác.
4. **Chọn thread tiếp theo:** scheduler xem hàng chờ, ưu tiên, affinity, deadline và chính sách đang áp dụng.
5. **Chuyển tài nguyên thực thi cần thiết:** nếu thread tiếp theo thuộc process khác, hệ thống có thể chuyển page-table context, memory-management context và thông tin bảo vệ tương ứng.
6. **Khôi phục trạng thái thread mới:** khôi phục PC/IP, SP, thanh ghi và trạng thái kiến trúc cần thiết.
7. **Tiếp tục thực thi:** CPU trở lại luồng mới tại điểm mà luồng đó cần tiếp tục.

~~~mermaid
sequenceDiagram
    participant T1 as Thread A
    participant K as Kernel / Scheduler
    participant T2 as Thread B
    T1->>K: Trap, block, yield hoặc bị preempt
    K->>K: Lưu trạng thái A
    K->>K: Cập nhật trạng thái và chọn B
    K->>K: Chuyển memory context nếu cần
    K->>T2: Khôi phục trạng thái B
    T2->>T2: Tiếp tục tại PC/IP của B
~~~

Đây là mô hình khái niệm, không phải danh sách lệnh máy hay thứ tự thao tác cố định cho mọi kernel. Một số phần được phần cứng thực hiện, một số được kernel thực hiện; scheduler cũng có thể dùng cấu trúc dữ liệu và chính sách phức tạp hơn hàng đợi đơn giản.

## 5. Chuyển thread trong cùng process và chuyển giữa hai process

Hai trường hợp đều là context switch, nhưng chi phí có thể khác nhau.

### 5.1. Chuyển giữa hai thread cùng process

Hai thread trong cùng process thường chia sẻ:

- Không gian địa chỉ ảo và các vùng code/data/heap.
- Các thư viện được nạp và phần lớn tài nguyên process.
- File descriptors hoặc handles theo quy tắc hệ điều hành.

Mỗi thread vẫn có PC/IP, SP, thanh ghi, stack và trạng thái lập lịch riêng. Khi scheduler chuyển từ thread A1 sang A2 trong cùng process, nó vẫn phải bảo toàn/khôi phục trạng thái thread. Tuy nhiên, hệ thống thường **không cần chuyển sang một không gian địa chỉ process khác**.

### 5.2. Chuyển từ thread của process A sang thread của process B

Khi thread mới thuộc process khác, hệ thống phải bảo đảm CPU sử dụng đúng không gian địa chỉ, quyền và tài nguyên của process mới. Tùy kiến trúc, điều đó có thể liên quan tới:

- Thay đổi page-table root hoặc memory-management context.
- Chuyển định danh không gian địa chỉ (ASID/PCID hoặc cơ chế tương đương).
- Thay đổi thông tin bảo vệ và mapping cần thiết.
- Tác động tới TLB và locality của cache.

Không phải mọi chuyển process đều buộc xóa toàn bộ TLB hoặc CPU cache. CPU có thể gắn tag translation theo address-space identifier để giữ lại một số bản dịch hợp lệ; cache dữ liệu/lệnh cũng có thể chứa dòng từ process trước mà không cần xóa toàn bộ. Tác động thực tế tùy CPU, kernel và cấu hình bảo mật.

| Trường hợp | Trạng thái thread cần chuyển | Chuyển address space? |
|---|---|---|
| Thread A1 → A2 cùng process | Có | Thường không |
| Thread A1 → B1 khác process | Có | Thường có |
| Vào kernel rồi quay về cùng thread | Có thể cần lưu/khôi phục một phần trạng thái | Không nhất thiết |
| Interrupt handler rồi tiếp tục thread cũ | Phụ thuộc kiến trúc và đường xử lý | Không nhất thiết |

**Process switch** thường là cách nói ngắn cho context switch giữa các thread thuộc hai process khác nhau. Đơn vị thực thi được scheduler chọn vẫn thường là thread.

## 6. Chi phí trực tiếp của context switch

Một lần chuyển ngữ cảnh tiêu tốn công việc hệ thống ngay tại thời điểm chuyển:

### 6.1. Lưu và khôi phục trạng thái

Kernel và phần cứng phải bảo toàn trạng thái của thread cũ và thiết lập trạng thái thread mới. Việc này tiêu tốn lệnh CPU, truy cập bộ nhớ và thao tác quản lý. Số trạng thái cần xử lý có thể phụ thuộc vào kiến trúc CPU, việc thread có sử dụng floating-point/vector state hay không và các tối ưu của kernel.

### 6.2. Chạy scheduler

Scheduler phải:

- Xác định thread hiện tại có còn được chạy không.
- Cập nhật trạng thái và cấu trúc hàng chờ.
- Tìm thread đủ điều kiện tiếp theo.
- Áp dụng ưu tiên, affinity, deadline hoặc chính sách chia sẻ CPU.

Chi phí phụ thuộc số lượng thread, cấu trúc dữ liệu scheduler, số CPU và mức tranh chấp. Một scheduler hiện đại có thể dùng nhiều run queue và cơ chế cân bằng tải, nên không thể mô tả mọi lần chọn thread bằng một phép tìm kiếm đơn giản.

### 6.3. Chuyển memory-management context

Nếu chuyển sang process khác, kernel có thể phải chuyển cấu hình không gian địa chỉ và các trạng thái liên quan. Thay đổi này có thể làm một phần thông tin dịch địa chỉ không còn dùng được hoặc cần kiểm tra lại. Một số kiến trúc dùng ASID/PCID để tránh phải loại bỏ toàn bộ TLB, nhưng vẫn có chi phí quản lý và hiệu ứng locality.

### 6.4. Thời gian không trực tiếp làm công việc ứng dụng

Trong lúc kernel lưu/khôi phục trạng thái và scheduler quyết định, CPU đang làm công việc quản lý thay vì thực hiện phần tính toán hữu ích của ứng dụng. Với workload có nhiều lần chuyển ngữ cảnh, tổng phần thời gian này có thể trở nên đáng kể.

## 7. Chi phí gián tiếp: locality, TLB và cache

Chi phí của context switch không chỉ là số lệnh kernel chạy trong lúc chuyển. Sau khi thread mới bắt đầu, nó có thể phải trả thêm chi phí vì dữ liệu và trạng thái phần cứng không còn thuận lợi như trước.

### 7.1. TLB và dịch địa chỉ

**TLB (Translation Lookaside Buffer)** lưu các bản dịch địa chỉ ảo sang địa chỉ vật lý để CPU không phải thực hiện page-table walk cho mọi truy cập. Khi chuyển address space, một số bản dịch có thể không còn phù hợp với process mới. Nếu chúng bị loại bỏ hoặc không được tag để phân biệt không gian địa chỉ, truy cập tiếp theo có thể gây **TLB miss** và cần tra cứu page table.

TLB miss làm tăng độ trễ truy cập bộ nhớ, nhưng **không phải mọi context switch đều xóa TLB**. Một số CPU hỗ trợ ASID/PCID hoặc cơ chế tagging tương đương để giữ translation của nhiều address space. Việc kernel sử dụng chúng thế nào phụ thuộc nền tảng.

### 7.2. CPU cache và working set

CPU cache giữ dữ liệu/lệnh có khả năng được dùng lại. Thread vừa bị dừng có thể đã làm nóng cache với dữ liệu của nó. Khi thread khác chạy, nó có working set khác và có thể thay thế một phần dòng cache hữu ích cho thread trước. Khi thread cũ được chạy lại, một số dữ liệu có thể phải nạp lại từ mức cache thấp hơn hoặc RAM.

Đây là **hiệu ứng locality**, không phải quy tắc rằng context switch sẽ xóa sạch cache. Cache coherence và các cơ chế phần cứng vẫn hoạt động; điều thay đổi là dữ liệu nào có khả năng còn nằm gần CPU khi thread cần dùng.

### 7.3. Instruction cache, branch predictor và pipeline

Thread mới có thể thực thi luồng lệnh khác, mẫu nhánh khác và dữ liệu khác. Instruction cache, branch predictor và trạng thái pipeline có thể không còn phù hợp với workload mới. CPU sẽ tiếp tục nạp lệnh và dự đoán nhánh theo luồng mới; trong một số trường hợp cần thời gian để trạng thái dự đoán trở nên hữu ích.

Các biện pháp bảo mật chống rò rỉ dữ liệu qua thực thi suy đoán có thể yêu cầu làm sạch hoặc cô lập một số trạng thái vi kiến trúc ở ranh giới nhất định. Những thao tác này **phụ thuộc CPU, kernel và chính sách bảo mật**, không phải bước bắt buộc giống nhau trong mọi context switch.

### 7.4. Tổng hợp hiệu ứng gián tiếp

| Tài nguyên/trạng thái | Tác động có thể gặp | Lưu ý |
|---|---|---|
| **TLB** | Translation không còn phù hợp, phát sinh TLB miss/page-table walk | ASID/PCID có thể giữ lại một phần translation |
| **Data cache** | Working set mới thay thế dòng hữu ích của thread khác | Không mặc định bị flush toàn bộ |
| **Instruction cache** | Luồng mã mới cần nạp lệnh khác | Phụ thuộc kích thước và locality của code |
| **Branch predictor** | Mẫu nhánh khác làm giảm độ chính xác dự đoán trong một thời gian | Phụ thuộc kiến trúc và workload |
| **Pipeline/đơn vị thực thi** | Công việc trước không còn tiếp tục theo cùng luồng lệnh | CPU tự điều phối pipeline; không đồng nghĩa toàn bộ cache bị xóa |
| **Memory bandwidth** | Nạp lại working set có thể tăng lưu lượng bộ nhớ | Cạnh tranh với các core và workload khác |

## 8. Chi phí độ trễ và ảnh hưởng tới hiệu năng hệ thống

### 8.1. Context-switch overhead và scheduling latency

Hai khái niệm cần phân biệt:

- **Context-switch overhead:** chi phí CPU và kernel phải bỏ ra để lưu/khôi phục trạng thái, cập nhật scheduler và chuyển tài nguyên.
- **Scheduling latency:** khoảng thời gian một thread đủ điều kiện chạy phải chờ trước khi thực sự được cấp CPU.

Một thread có thể chờ lâu vì có nhiều thread khác đang runnable, dù mỗi context switch riêng lẻ không tốn nhiều thời gian. Ngược lại, một hệ thống có scheduling latency thấp vẫn có thể tiêu tốn nhiều CPU nếu liên tục chuyển qua lại giữa các thread.

### 8.2. Ảnh hưởng đến throughput

**Throughput** là lượng công việc hoàn thành trong một đơn vị thời gian. Nếu một workload tạo quá nhiều thread runnable, CPU có thể dành nhiều thời gian cho scheduling và chuyển trạng thái. Cache/TLB locality cũng có thể kém hơn. Kết quả là số request hoặc công việc hoàn thành mỗi giây giảm dù số thread tăng.

Tuy nhiên, tăng số thread từ một lên vài thread có thể cải thiện throughput nếu trước đó CPU thường xuyên rảnh do I/O hoặc có nhiều core chưa được sử dụng. Mục tiêu không phải loại bỏ mọi context switch, mà là tìm điểm cân bằng giữa **mức song song hữu ích và chi phí điều phối**.

### 8.3. Ảnh hưởng tới latency và tail latency

Một request có thể bị chậm do:

- Thread xử lý request đang chờ CPU.
- Thread bị preempt trước khi hoàn tất.
- Lock contention khiến thread phải block.
- Cache/TLB miss tăng sau khi chuyển workload.
- Hệ thống bị oversubscription và run queue dài.

Những sự kiện hiếm nhưng kéo dài có thể làm **p95/p99 latency** tăng dù latency trung bình ít thay đổi. Vì vậy, đo trung bình đơn thuần có thể bỏ qua vấn đề mà người dùng cảm nhận rõ.

## 9. Ví dụ: quá nhiều worker trong một dịch vụ

Giả sử một dịch vụ nhận request và tạo một OS thread cho mỗi kết nối. Khi số kết nối tăng nhanh, số thread cũng tăng. Nếu phần lớn thread runnable hoặc thường xuyên thức dậy tranh chấp cùng tài nguyên, scheduler phải quản lý nhiều đơn vị thực thi hơn.

~~~mermaid
flowchart TD
    R["Nhiều request đồng thời"] --> T["Tạo nhiều OS thread"]
    T --> Q["Run queue dài / nhiều thread chờ"]
    Q --> S["Scheduler chuyển qua lại thường xuyên"]
    S --> C["Context switch và locality kém"]
    C --> P["CPU dành ít thời gian hơn cho xử lý hữu ích"]
    P --> L["Throughput giảm hoặc tail latency tăng"]
~~~

Đây là một **kịch bản có thể xảy ra**, không phải cứ nhiều thread là xấu. Nếu thread chủ yếu bị block chờ I/O, nhiều thread có thể giúp che giấu độ trễ. Nhưng nếu lượng thread vượt xa khả năng xử lý đồng thời và tạo nhiều tranh chấp, chi phí điều phối có thể lấn át lợi ích.

### 9.1. Một phép tính minh họa

Giả sử một workload có 8 CPU core khả dụng và tạo 400 thread runnable. Tại một thời điểm, tối đa khoảng 8 thread có thể chạy trên 8 core đó; những thread còn lại phải chờ hoặc bị chuyển ra khỏi CPU. Nếu mỗi thread chỉ thực hiện một lượng công việc rất nhỏ rồi yield hoặc block, tần suất điều phối có thể tăng mạnh.

Con số 8 và 400 chỉ là **ví dụ giả định**, không phải ngưỡng khuyến nghị. Số thread hợp lý phụ thuộc thời gian CPU mỗi tác vụ, tỷ lệ chờ I/O, giới hạn tài nguyên, số core, chính sách scheduler và workload thực tế.

### 9.2. Producer-consumer và context switch

Giả sử một producer đưa công việc vào hàng đợi, nhiều consumer lấy việc ra xử lý. Nếu consumer thường xuyên chờ trên một mutex hoặc condition variable, thread có thể chuyển sang trạng thái waiting; khi producer báo hiệu, chúng trở lại ready. Nếu hàng đợi nhỏ và công việc rất ngắn, chi phí đồng bộ và chuyển ngữ cảnh có thể chiếm tỷ lệ lớn so với phần xử lý.

Một số cải tiến có thể xem xét:

- Gộp nhiều phần việc nhỏ thành batch để giảm số lần đánh thức.
- Điều chỉnh số consumer theo năng lực CPU và tỷ lệ I/O.
- Giảm thời gian giữ khóa và giảm tranh chấp trên hàng đợi.
- Dùng queue hoặc cơ chế signaling phù hợp với workload.
- Đo xem bottleneck nằm ở lock, scheduler, CPU hay I/O trước khi thay mô hình.

## 10. Phân biệt context switch, mode switch và IPC

Ba khái niệm thường xuất hiện cùng nhau nhưng không giống nhau:

| Khái niệm | Điều thay đổi | Ví dụ |
|---|---|---|
| **Mode switch** | CPU chuyển mức đặc quyền, ví dụ user mode sang kernel mode | System call hoặc interrupt |
| **Context switch** | CPU chuyển luồng thực thi và bảo toàn/khôi phục trạng thái cần thiết | Thread A bị block, Thread B được chạy |
| **IPC (inter-process communication)** | Các process trao đổi dữ liệu hoặc tín hiệu | Pipe, socket, shared memory, message queue |

Một system call gửi dữ liệu qua pipe có thể gây **mode switch**, thực hiện công việc IPC, rồi dẫn tới **context switch** nếu thread gửi bị block và scheduler chọn thread khác. Nhưng một system call hoàn tất ngay có thể chỉ có mode switch mà không đổi thread.

IPC cũng có chi phí riêng: copy dữ liệu, serialization, kernel buffer, đồng bộ, đánh thức bên nhận và bảo vệ ranh giới process. Nếu IPC làm thread chờ, nó có thể kéo theo context switch; không nên gộp mọi chi phí IPC vào một con số context-switch overhead.

## 11. Vì sao context switch vẫn cần thiết?

Context switch có chi phí, nhưng nó là cơ chế nền tảng để hệ thống đa nhiệm:

- **Chia sẻ CPU:** nhiều chương trình có cơ hội thực thi trên số core hữu hạn.
- **Đáp ứng tương tác:** một ứng dụng đang chờ I/O không cần chiếm CPU vô ích.
- **Ưu tiên công việc quan trọng:** scheduler có thể cấp CPU cho thread phù hợp hơn.
- **Cách ly và bảo vệ:** khi chuyển giữa process, OS duy trì không gian địa chỉ và quyền của từng process.
- **Khả năng phản hồi:** hệ thống có thể tiếp tục xử lý các công việc khác trong lúc một thread chờ sự kiện.

Không có context switch, một luồng chạy dài có thể chiếm CPU và làm các chương trình khác không có cơ hội tiến triển trong mô hình đa nhiệm thông thường. Vì vậy, **context switch không phải lỗi hay dấu hiệu xấu tự thân**. Chỉ nên coi nó là vấn đề khi tần suất, chi phí hoặc độ trễ liên quan vượt mức phù hợp với mục tiêu hệ thống.

## 12. Đo lường context switch và tìm bottleneck

### 12.1. Các chỉ số nên quan sát

| Chỉ số | Ý nghĩa | Cần đọc cùng |
|---|---|---|
| **Context switches per second** | Số lần chuyển ngữ cảnh trong khoảng thời gian | CPU utilization, throughput, số thread |
| **Voluntary context switches** | Thread tự nhường/chuyển sang chờ | I/O wait, lock wait, condition variable |
| **Involuntary context switches** | Thread bị preempt hoặc chuyển theo quyết định scheduler | Run queue, CPU contention, priority |
| **Runnable threads / run queue length** | Số thread đang sẵn sàng chờ CPU | Số core, CPU saturation |
| **CPU time / utilization** | Thời gian CPU thực thi và mức sử dụng | Phân biệt user time, kernel time và idle |
| **Scheduling latency** | Thời gian từ khi ready tới khi được chạy | p95/p99 latency, priority, load |
| **Cache/TLB miss** | Dấu hiệu locality và chi phí truy cập bộ nhớ | Workload, số core, memory bandwidth |

**Số context switch cao không tự chứng minh hiệu năng kém.** Một server có thể có nhiều chuyển ngữ cảnh vì I/O hiệu quả, nhưng throughput vẫn tốt. Cần so sánh cùng workload, cùng thời gian đo và các chỉ số hoàn thành công việc.

### 12.2. Quan sát bằng công cụ hệ thống

Trên Linux, có thể dùng một số công cụ phổ biến:

~~~bash
vmstat 1
pidstat -w -p <PID> 1
perf stat -e context-switches,cpu-migrations,page-faults -- <command>
~~~

- `vmstat` có thể hiển thị số context switch toàn hệ thống theo chu kỳ ở cột tương ứng.
- `pidstat -w` giúp quan sát chuyển ngữ cảnh của process/thread theo khả năng công cụ.
- `perf stat` thu thập các event phần cứng/kernel được hệ thống hỗ trợ; event và quyền truy cập phụ thuộc cấu hình.

Đây là ví dụ công cụ **trên Linux**, không phải giao diện chung của mọi OS. Trên Windows, công cụ như Performance Monitor, Windows Performance Recorder/Analyzer hoặc bộ đếm hiệu năng có thể giúp phân tích scheduling và context switch. Trên hệ thống khác cần dùng công cụ tương ứng.

### 12.3. Đo trước và sau thay đổi

Một quy trình thực tế:

1. Chọn workload đại diện và xác định mục tiêu: throughput, p95/p99 latency, CPU hoặc độ phản hồi.
2. Đo baseline: context switch, số thread, run queue, CPU time, lock/I/O wait.
3. Thay đổi một yếu tố, chẳng hạn số worker hoặc kích thước batch.
4. Chạy lại cùng workload, cùng môi trường và đủ số lần để tránh kết luận từ một mẫu nhiễu.
5. So sánh cả kết quả ứng dụng lẫn chỉ số hệ thống; kiểm tra xem bottleneck có chuyển sang nơi khác không.

## 13. Cách giảm chi phí không cần thiết

Không có kỹ thuật nào loại bỏ mọi context switch mà vẫn giữ đầy đủ tính đáp ứng và chia sẻ CPU. Mục tiêu là **giảm chuyển đổi không hữu ích**, đồng thời vẫn cho phép các thread chờ và nhường CPU khi cần.

### 13.1. Tránh oversubscription

Không tạo số lượng thread CPU-bound lớn hơn nhiều so với khả năng xử lý song song nếu không có lý do. Có thể dùng worker pool với số worker được cấu hình theo workload, hoặc điều chỉnh giới hạn concurrency dựa trên số core khả dụng và phép đo.

Đối với workload I/O-bound, số thread có thể lớn hơn số core vì nhiều thread đang chờ. Tuy vậy, cần cân nhắc stack memory, handles, scheduler và chi phí đánh thức.

### 13.2. Tăng lượng công việc hữu ích mỗi lần chạy

- Gộp các thao tác nhỏ thành batch khi độ trễ cho phép.
- Giảm yield hoặc sleep quá thường xuyên trong vòng lặp ngắn.
- Tránh tạo và hủy thread liên tục nếu có thể tái sử dụng worker.
- Đưa công việc có thể gom nhóm qua queue thay vì đánh thức nhiều thread cho từng phần tử nhỏ.

### 13.3. Giảm block và lock contention

- Rút ngắn vùng critical section.
- Tránh giữ khóa trong khi thực hiện I/O chậm.
- Chọn cơ chế đồng bộ phù hợp, giảm tranh chấp trên một khóa toàn cục.
- Xem xét chia nhỏ dữ liệu hoặc dùng trạng thái cục bộ rồi tổng hợp sau.

Không nên thay mọi khóa bằng spinlock: spinning vẫn tiêu thụ CPU khi tài nguyên chưa sẵn sàng và có thể làm tình hình tệ hơn nếu thời gian chờ dài.

### 13.4. Dùng mô hình bất đồng bộ hoặc task khi phù hợp

Với nhiều thao tác I/O, mô hình event loop hoặc async task có thể cho phép **nhiều công việc logic chia sẻ ít OS thread hơn**. Khi một task chờ I/O, runtime có thể chạy task khác trên thread hiện tại thay vì block thread.

Điều này có thể giảm số OS thread và context switch ở cấp kernel, nhưng không loại bỏ mọi chuyển đổi: vẫn có scheduling giữa OS threads, task scheduling trong runtime, đồng bộ và chi phí callback/state machine. Lựa chọn mô hình cần phù hợp với thư viện, khả năng xử lý CPU-bound và yêu cầu độ trễ.

### 13.5. Affinity và locality chỉ nên điều chỉnh khi có bằng chứng

CPU affinity có thể giữ thread trên một nhóm core để cải thiện locality hoặc giảm migration. Nhưng pin thread quá cứng có thể làm mất cân bằng tải, khiến một core bận trong khi core khác rảnh. Chỉ nên điều chỉnh sau khi đo, hiểu NUMA/cache topology và kiểm tra workload thực tế.

## 14. Những hiểu lầm thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Mỗi context switch đều chuyển process.” | Có thể chỉ chuyển giữa hai thread cùng process. |
| “Scheduler lập lịch process, không phải thread.” | Trong nhiều OS hiện đại, thread là đơn vị được lập lịch; process quản lý tài nguyên và không gian địa chỉ. |
| “System call luôn gây context switch.” | System call thường gây mode switch; context switch chỉ xảy ra nếu chuyển sang thread khác. |
| “Mọi interrupt đều chuyển thread.” | Handler có thể hoàn tất rồi quay lại thread cũ. |
| “Context switch xóa sạch CPU cache.” | Cache thường không bị xóa toàn bộ; locality có thể giảm và dữ liệu bị thay thế theo hoạt động. |
| “Chuyển process luôn flush toàn bộ TLB.” | ASID/PCID và cơ chế tagging có thể giữ translation của nhiều address space. |
| “Context switch càng ít càng tốt trong mọi trường hợp.” | Quá ít yield/block có thể làm giảm khả năng phản hồi và khiến một thread chiếm CPU. |
| “Nhiều thread luôn tăng throughput.” | Oversubscription và contention có thể làm giảm throughput, tăng tail latency. |
| “Số context switch cao chắc chắn là nguyên nhân gốc.” | Nó có thể là hệ quả của I/O, lock contention hoặc tải; cần tìm nguyên nhân gây chuyển đổi. |
| “Context switch và IPC là cùng một chi phí.” | IPC có chi phí riêng; chỉ một số đường IPC kéo theo context switch. |

## 15. Kết nối toàn bộ cơ chế

~~~text
          THREAD ĐANG CHẠY
                 |
       Block / yield / preempt
                 |
        Đi vào kernel mode
                 |
       Lưu trạng thái thread cũ
                 |
        Scheduler chọn thread mới
                 |
   Chuyển address space nếu cần
                 |
      Khôi phục trạng thái mới
                 |
           CPU tiếp tục
                 |
    Chi phí trực tiếp + locality
                 |
      Ảnh hưởng latency/throughput
~~~

**Context switch là cơ chế chuyển tiến độ thực thi giữa các thread**. Khi chuyển giữa hai process, OS còn phải bảo đảm đúng không gian địa chỉ và quyền của process mới; nhưng không nên suy luận rằng mọi cache đều bị xóa hoặc mọi lần chuyển đều có cùng chi phí.

Khi điều tra hiệu năng, hãy tách **số lần chuyển**, **chi phí xử lý chuyển đổi**, **thời gian thread phải chờ CPU** và **chi phí locality sau chuyển đổi**. Đối chiếu các yếu tố đó với throughput, latency, run queue, I/O và lock contention sẽ giúp xác định liệu context switch là nguyên nhân, hệ quả hay chỉ là hoạt động bình thường của một hệ thống đa nhiệm.

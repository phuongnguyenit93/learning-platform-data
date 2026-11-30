# Chuyển ngữ cảnh tiến trình và các thành phần chi phí

Một hệ điều hành đa nhiệm cho phép nhiều tiến trình và luồng cùng tiến triển trên một số lượng CPU hữu hạn. Khi CPU chuyển từ việc thực thi một luồng sang luồng khác, hệ điều hành phải lưu trạng thái thực thi của luồng đang chạy, chọn luồng tiếp theo và khôi phục trạng thái của luồng đó. Quá trình này gọi là **chuyển ngữ cảnh** (*context switch*).

Chuyển ngữ cảnh giúp chia sẻ CPU, tăng khả năng phản hồi và cho phép một luồng khác chạy trong khi luồng hiện tại chờ I/O. Tuy nhiên, nó tiêu tốn thời gian xử lý và có thể làm giảm hiệu quả của cache, TLB và các cấu trúc vi kiến trúc. Muốn đánh giá hiệu năng hệ thống, cần phân biệt chi phí trực tiếp của thao tác chuyển đổi với chi phí gián tiếp xuất hiện sau khi luồng mới bắt đầu chạy.

Bài học thuộc chương **Tiến trình** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Nội dung kết nối tiến trình, luồng, bộ lập lịch, thanh ghi CPU, không gian địa chỉ, MMU, cache và cơ chế I/O để giải thích vì sao context switch xảy ra và chi phí của nó đến từ đâu.

Sau bài này, bạn có thể:

- Giải thích context switch và các trạng thái thực thi cần được lưu/khôi phục.
- Phân biệt chuyển ngữ cảnh với chuyển chế độ đặc quyền (*mode switch*).
- Mô tả vai trò của scheduler, PCB/TCB và kernel stack.
- So sánh chuyển giữa hai luồng cùng tiến trình với chuyển giữa hai tiến trình khác nhau.
- Giải thích tác động của page table, MMU và TLB khi đổi không gian địa chỉ.
- Phân biệt chi phí trực tiếp và chi phí gián tiếp của context switch.
- Nhận diện nguyên nhân chuyển ngữ cảnh tự nguyện và bị cưỡng bức.
- Đọc các chỉ số context switch và đề xuất cách giảm chuyển đổi không cần thiết.

## 1. Ngữ cảnh thực thi là gì?

CPU thực thi một luồng lệnh với trạng thái cụ thể. Để có thể tạm dừng rồi tiếp tục đúng vị trí, hệ điều hành phải bảo toàn những thông tin cần thiết để khôi phục trạng thái đó.

Một **ngữ cảnh thực thi** (*execution context*) thường bao gồm:

- Program counter / instruction pointer: địa chỉ lệnh tiếp theo.
- Stack pointer: vị trí stack hiện tại.
- Các thanh ghi đa dụng và thanh ghi trạng thái/flags.
- Trạng thái của thanh ghi dấu phẩy động, SIMD/vector khi cần.
- Thông tin liên quan tới chế độ thực thi, TLS và trạng thái kiến trúc khác.
- Thông tin quản lý mà kernel dùng để lập lịch và khôi phục luồng.

Danh sách chính xác phụ thuộc ISA, ABI, kiến trúc kernel và cách hệ điều hành triển khai. Không phải mọi trường đều được sao chép vào cùng một cấu trúc trong một thao tác duy nhất.

### 1.1. Tiến trình và luồng

**Tiến trình** (*process*) là môi trường thực thi có tài nguyên và không gian địa chỉ riêng theo mô hình hệ điều hành. Tiến trình thường sở hữu:

- Không gian địa chỉ ảo và cấu trúc page table.
- Các file descriptor/handle đang mở.
- Thông tin bảo mật, quyền và định danh.
- Các tài nguyên dùng chung như vùng nhớ ánh xạ, socket và đối tượng kernel.
- Một hoặc nhiều luồng thực thi.

**Luồng** (*thread*) là đơn vị thực thi được scheduler lập lịch. Mỗi luồng có trạng thái CPU và stack riêng, nhưng các luồng trong cùng tiến trình thường chia sẻ không gian địa chỉ và nhiều tài nguyên tiến trình.

Vì vậy, trạng thái tiến trình và trạng thái luồng có phần khác nhau:

| Thành phần | Thuộc tiến trình | Thuộc luồng |
| --- | --- | --- |
| Không gian địa chỉ | Thường có | Dùng chung trong tiến trình |
| Heap và vùng dữ liệu toàn cục | Dùng chung giữa các luồng | Truy cập theo quy tắc đồng bộ |
| Program counter | Không có một PC duy nhất cho mọi luồng | Mỗi luồng có PC riêng |
| Register set | Không phải trạng thái dùng chung của mọi luồng | Mỗi luồng có trạng thái thanh ghi riêng |
| User stack | Có thể có nhiều stack | Mỗi luồng có stack riêng |
| Scheduling state | Tiến trình có thể tổng hợp trạng thái | Scheduler quản lý trạng thái từng luồng |

PCB (*Process Control Block*) và TCB (*Thread Control Block*) là các tên khái niệm thường dùng để mô tả metadata mà kernel quản lý. Hệ điều hành thực tế có thể tổ chức chúng thành nhiều cấu trúc khác nhau; không nhất thiết có đúng hai struct với tên này.

### 1.2. Vì sao phải lưu ngữ cảnh?

Giả sử luồng A đang chạy một phép tính nhưng hết quantum. Scheduler chọn luồng B. CPU cần bảo toàn điểm thực thi và thanh ghi của A để khi A được chạy lại, nó tiếp tục từ đúng vị trí với đúng giá trị biến nằm trong thanh ghi.

Nếu không lưu trạng thái, luồng B có thể ghi đè thanh ghi mà A đang dùng. Khi A chạy lại, kết quả tính toán sẽ sai hoặc chương trình tiếp tục từ địa chỉ không phù hợp.

## 2. Một lần context switch diễn ra như thế nào?

Chi tiết khác nhau giữa các hệ điều hành và kiến trúc CPU. Một trình tự khái quát:

```mermaid
flowchart TD
    A["Luồng A đang chạy ở user mode"] --> B["Interrupt, exception, block hoặc preemption"]
    B --> C["CPU vào kernel mode"]
    C --> D["Lưu trạng thái cần thiết của A"]
    D --> E["Kernel cập nhật trạng thái và lập lịch"]
    E --> F["Chọn luồng B"]
    F --> G["Đổi address space nếu cần"]
    G --> H["Khôi phục trạng thái của B"]
    H --> I["Return to user mode / tiếp tục B"]
```

### 2.1. Có sự kiện khiến luồng hiện tại không thể hoặc không nên tiếp tục

Một context switch có thể được kích hoạt khi:

- Luồng gọi thao tác blocking và phải chờ I/O hoặc tài nguyên.
- Luồng tự nhường CPU (*yield*).
- Hết time slice/quantum.
- Luồng có ưu tiên cao hơn trở nên runnable.
- Interrupt hoặc kernel event làm scheduler quyết định chạy luồng khác.
- Luồng kết thúc hoặc bị dừng.

Interrupt không đồng nghĩa luôn có context switch. CPU có thể vào kernel để xử lý interrupt rồi quay lại chính luồng đang chạy nếu scheduler không chọn luồng khác.

### 2.2. Lưu trạng thái của luồng hiện tại

CPU và kernel lưu các thanh ghi cần thiết, program counter, stack pointer và trạng thái kiến trúc vào vùng lưu trữ phù hợp. Trên nhiều hệ thống, một phần trạng thái được đặt trên kernel stack của luồng, phần khác nằm trong cấu trúc quản lý luồng hoặc vùng lưu trữ riêng.

Kernel cũng cập nhật trạng thái của luồng, ví dụ chuyển từ Running sang Runnable, Blocked hoặc Terminated tùy nguyên nhân.

### 2.3. Scheduler chọn luồng tiếp theo

Scheduler xem xét các luồng đủ điều kiện chạy, mức ưu tiên, CPU affinity, fairness, deadline và chính sách lập lịch. Nó chọn luồng tiếp theo cho CPU logic đang xử lý.

Việc chọn luồng cũng có chi phí: truy cập run queue, cập nhật accounting, xử lý ưu tiên và có thể khóa cấu trúc scheduler. Cấu trúc cụ thể phụ thuộc hệ điều hành và chính sách scheduler.

### 2.4. Khôi phục trạng thái của luồng được chọn

Kernel khôi phục thanh ghi, stack pointer và trạng thái cần thiết của luồng mới. Nếu luồng thuộc một tiến trình có không gian địa chỉ khác, kernel có thể phải chuyển page table hoặc cập nhật thông tin MMU tương ứng.

Sau đó kernel trở về ngữ cảnh thực thi của luồng mới. Luồng tiếp tục từ điểm nó đã bị dừng hoặc từ điểm vào đã được thiết lập nếu đây là lần chạy đầu tiên.

## 3. Những thành phần trạng thái được lưu và khôi phục

Context switch không sao chép toàn bộ bộ nhớ của tiến trình. Phần chính là trạng thái CPU cần thiết để tiếp tục thực thi, cùng metadata kernel liên quan.

| Thành phần | Vai trò |
| --- | --- |
| Program counter / instruction pointer | Xác định vị trí tiếp tục thực thi |
| Stack pointer | Khôi phục stack của luồng |
| General-purpose registers | Giữ biến, địa chỉ và giá trị trung gian đang nằm trong thanh ghi |
| Flags / status register | Giữ trạng thái điều kiện và một số trạng thái kiến trúc |
| FPU/SIMD/vector state | Giữ dữ liệu floating-point và vector nếu luồng sử dụng |
| Kernel stack pointer | Cho kernel tiếp tục xử lý trong stack riêng của luồng |
| Scheduling metadata | Trạng thái runnable/blocked, ưu tiên, CPU affinity và accounting |
| Address-space metadata | Xác định page table hoặc không gian địa chỉ cần dùng |

### 3.1. Không phải mọi thanh ghi đều được lưu theo cùng cách

ABI và ISA phân loại thanh ghi theo quy ước caller-saved/callee-saved cho lời gọi hàm, nhưng context switch là ranh giới khác. Kernel phải bảo đảm luồng có thể tiếp tục với trạng thái kiến trúc cần thiết theo quy tắc hệ điều hành và CPU, không chỉ dựa vào quy ước gọi hàm của ứng dụng.

Một số trạng thái đặc biệt có thể được lưu khi cần hoặc dùng cơ chế tối ưu hóa phụ thuộc CPU. Ví dụ, trạng thái FPU/vector có thể có cơ chế quản lý riêng; không nên giả định mọi context switch đều ghi toàn bộ trạng thái SIMD tối đa vào RAM theo một cách giống nhau.

### 3.2. Kernel stack và user stack

Mỗi luồng thường có user stack để chạy mã ứng dụng và kernel stack để chạy mã kernel khi luồng đi vào system call, exception hoặc interrupt theo cơ chế kiến trúc. Kernel stack tách biệt giúp kernel xử lý trạng thái đặc quyền mà không phụ thuộc stack của ứng dụng.

Khi chuyển sang luồng khác, kernel phải sử dụng đúng kernel stack và trạng thái lưu của luồng đó. User stack được khôi phục khi luồng quay lại user mode.

### 3.3. Ngữ cảnh không chỉ là thanh ghi

Một luồng còn có trạng thái kernel như wait queue, lock đang chờ, signal mask, trạng thái I/O và thông tin scheduling. Những dữ liệu này không phải tất cả đều là “CPU registers”, nhưng có thể ảnh hưởng việc luồng được chọn và cách nó tiếp tục.

## 4. Context switch và mode switch

Hai khái niệm thường bị nhầm:

- **Mode switch:** CPU chuyển giữa các mức đặc quyền, thường là user mode và kernel mode.
- **Context switch:** hệ điều hành chuyển CPU từ một luồng thực thi sang một luồng khác.

Một system call thông thường làm CPU chuyển từ user mode sang kernel mode để xử lý yêu cầu. Nhưng khi system call hoàn tất, kernel có thể quay lại chính luồng gọi; khi đó có mode switch mà không nhất thiết có context switch.

```text
Trường hợp A: system call, không đổi luồng
  Thread A user
      -> kernel xử lý syscall
      -> Thread A user tiếp tục
  Có mode switch, không có thread context switch.

Trường hợp B: system call blocking
  Thread A user
      -> kernel xử lý syscall
      -> A chờ I/O, scheduler chọn B
      -> Thread B chạy
  Có mode switch và context switch.
```

Interrupt cũng có thể đưa CPU vào kernel mode mà không thay đổi luồng được lập lịch. Ngược lại, scheduler có thể chuyển giữa hai luồng trong kernel tùy thời điểm và trạng thái thực thi.

## 5. Vì sao context switch xảy ra?

### 5.1. Chuyển ngữ cảnh tự nguyện

**Voluntary context switch** xảy ra khi luồng tự đi vào trạng thái chờ hoặc chủ động nhường CPU:

- Chờ đọc file hoặc nhận dữ liệu socket.
- Chờ mutex, semaphore, condition variable hoặc event.
- Chờ timer hoặc sleep.
- Gọi yield để nhường CPU.
- Chờ một tiến trình con hoặc một tác vụ khác.

Trong trường hợp này, luồng không thể tiếp tục công việc hiện tại cho tới khi điều kiện chờ được đáp ứng. Chạy luồng khác giúp CPU làm công việc hữu ích thay vì quay vòng chờ.

### 5.2. Chuyển ngữ cảnh bị cưỡng bức

**Involuntary context switch** thường xảy ra khi kernel quyết định tạm dừng luồng đang chạy:

- Hết quantum.
- Có luồng ưu tiên cao hơn cần CPU.
- Scheduler cân bằng tải giữa các CPU.
- Một interrupt hoặc kernel event khiến scheduler chọn luồng khác.

Luồng bị preempt có thể vẫn runnable và sẽ được chạy tiếp khi scheduler chọn lại.

### 5.3. Blocking có thể tiết kiệm CPU

Nếu một luồng chờ I/O trong khi giữ CPU, nó có thể lãng phí thời gian xử lý. Đưa luồng vào trạng thái blocked và chạy luồng khác có thể tăng mức sử dụng CPU tổng thể. Vì vậy, không phải mọi context switch đều là lãng phí; nhiều lần chuyển đổi là cần thiết để chia sẻ tài nguyên và giữ hệ thống phản hồi tốt.

### 5.4. Quá nhiều context switch

Nếu luồng quá nhỏ hoặc liên tục đánh thức nhau, hệ thống có thể dành nhiều thời gian cho scheduler, đồng bộ và chuyển trạng thái thay vì công việc hữu ích. Hiện tượng này có thể xuất hiện khi:

- Tạo quá nhiều thread so với số CPU và đặc điểm workload.
- Dùng lock có contention cao.
- Có nhiều thread polling hoặc yield liên tục.
- Chuyển message quá nhỏ giữa các thread.
- Hệ thống bị oversubscription nặng.

## 6. Chuyển giữa hai luồng cùng tiến trình và giữa hai tiến trình

Chuyển từ luồng A sang luồng B luôn cần thay đổi trạng thái CPU của luồng. Nhưng mức công việc liên quan tới không gian địa chỉ có thể khác nhau.

### 6.1. Hai luồng trong cùng tiến trình

Hai luồng cùng tiến trình thường chia sẻ page table, code, heap và dữ liệu toàn cục. Khi scheduler chuyển giữa chúng:

- Phải lưu/khôi phục trạng thái CPU và stack của từng luồng.
- Phải chuyển kernel stack và metadata scheduling.
- Thường không cần chuyển sang một page table khác nếu cả hai dùng cùng address space.
- TLB có thể tiếp tục giữ các translation liên quan tới cùng không gian địa chỉ.

Điều này không có nghĩa chuyển giữa hai thread là miễn phí. Register state, scheduler, stack và cache working set vẫn có thể tạo chi phí.

### 6.2. Hai luồng thuộc hai tiến trình khác nhau

Khi chuyển sang luồng của tiến trình khác, kernel có thể phải:

- Chuyển page-table root hoặc address-space context.
- Cập nhật quyền và metadata quản lý bộ nhớ.
- Thay đổi thông tin bảo vệ hoặc trạng thái kiến trúc liên quan.
- Làm mất hiệu lực một phần TLB nếu CPU không hỗ trợ tag address-space phù hợp.
- Chịu cache và working-set disruption khi tiến trình mới truy cập dữ liệu khác.

Chi phí chính xác phụ thuộc kiến trúc và tối ưu của CPU/OS. Không phải mọi lần đổi tiến trình đều buộc xóa toàn bộ TLB; các cơ chế ASID/PCID có thể giữ translation của nhiều address space cùng lúc.

### 6.3. So sánh khái quát

| Thành phần | Chuyển thread cùng process | Chuyển sang thread process khác |
| --- | --- | --- |
| Lưu/khôi phục CPU registers | Có | Có |
| Đổi stack của thread | Có | Có |
| Scheduler chọn thread | Có | Có |
| Đổi address space/page table | Thường không | Thường có |
| Tác động TLB | Có thể nhỏ hơn | Có thể lớn hơn, tùy ASID/PCID và kiến trúc |
| Tác động cache | Có thể xảy ra | Có thể lớn hơn nếu working set khác |

Đây là so sánh điển hình, không phải quy tắc tuyệt đối cho mọi hệ điều hành.

## 7. Không gian địa chỉ, MMU và TLB

Mỗi tiến trình thường nhìn thấy một không gian địa chỉ ảo riêng. MMU dịch địa chỉ ảo sang địa chỉ vật lý dựa trên page table và các quyền truy cập. CPU dùng TLB để cache các kết quả dịch địa chỉ thường dùng.

### 7.1. Vì sao đổi address space có thể tốn chi phí?

Khi CPU chuyển từ tiến trình A sang tiến trình B, page table đang hoạt động có thể phải thay đổi. Nếu các TLB entry không được phân biệt theo address space, hệ thống cần invalidation phù hợp để tránh dùng translation cũ của A cho địa chỉ ảo trong B.

Nếu TLB bị flush hoặc nhiều entry không còn dùng được, B sẽ gặp TLB miss khi truy cập các trang chưa có translation trong TLB. CPU/kernel phải đi qua page-table walk hoặc cơ chế dịch tương ứng; điều này làm tăng độ trễ bộ nhớ.

### 7.2. ASID và PCID

Một số kiến trúc hỗ trợ gắn tag address-space vào TLB entry:

- **ASID (Address Space Identifier):** định danh không gian địa chỉ trên các kiến trúc hỗ trợ.
- **PCID (Process-Context Identifier):** cơ chế định danh context trong một số CPU x86.

Tag cho phép CPU giữ translation của nhiều address space và phân biệt chúng, giảm nhu cầu flush toàn bộ TLB mỗi lần đổi tiến trình. Tuy vậy, tag có số lượng hữu hạn, cần quản lý vòng đời và vẫn có thể phải invalidate khi page table thay đổi.

### 7.3. Ví dụ đường đi địa chỉ

```text
Thread A của Process A
  virtual address 0x4000
        |
        v
  Page table của A
        |
        v
  physical frame X

Scheduler chuyển sang Thread B của Process B
  virtual address 0x4000
        |
        v
  Page table của B
        |
        v
  physical frame Y
```

Cùng một địa chỉ ảo có thể ánh xạ tới frame vật lý khác nhau trong hai tiến trình. Việc chuyển address space bảo đảm CPU diễn giải địa chỉ theo page table và quyền truy cập của tiến trình hiện tại.

### 7.4. Chuyển address space không sao chép toàn bộ bộ nhớ

Kernel không sao chép toàn bộ heap, stack và code của tiến trình mỗi lần context switch. Nó chuyển hoặc chọn cấu trúc dịch địa chỉ phù hợp; dữ liệu vẫn nằm trong RAM hoặc các tầng cache. Việc đổi page table và tác động TLB là công việc quản lý translation, không phải copy toàn bộ address space.

## 8. Các thành phần chi phí của context switch

Chi phí thường được chia thành **trực tiếp** và **gián tiếp**. Phân chia này giúp tránh kết luận sai rằng thời gian lưu/khôi phục thanh ghi là toàn bộ chi phí.

### 8.1. Chi phí trực tiếp

Chi phí trực tiếp là công việc kernel/CPU thực hiện để chuyển từ luồng này sang luồng khác:

- Vào kernel và xử lý đường đi scheduler nếu chưa ở kernel.
- Lưu trạng thái CPU của luồng cũ.
- Cập nhật trạng thái runnable/blocked và accounting.
- Chọn luồng mới, xử lý run queue và chính sách ưu tiên.
- Đổi kernel stack và khôi phục trạng thái CPU của luồng mới.
- Đổi address space/page table nếu cần.
- Thực hiện các thao tác đồng bộ hoặc cập nhật metadata liên quan.

### 8.2. Chi phí gián tiếp

Sau khi luồng mới bắt đầu chạy, hiệu năng có thể giảm do các cấu trúc phần cứng không còn chứa dữ liệu phù hợp:

- **Cache miss:** dữ liệu/instruction của luồng mới chưa có trong cache.
- **TLB miss:** translation cần thiết chưa có hoặc đã bị invalidate.
- **Branch predictor disruption:** lịch sử nhánh của luồng cũ có thể không phù hợp với luồng mới.
- **Pipeline refill:** front-end cần nạp và giải mã lại luồng lệnh mới.
- **NUMA effects:** luồng chạy trên node CPU khác có thể truy cập dữ liệu ở node nhớ xa.
- **Lock/cache-line contention:** nhiều luồng tranh chấp cache line hoặc lock có thể làm cache coherence traffic tăng.

Các tác động này không phải lúc nào cũng xuất hiện đầy đủ. Nếu luồng mới vừa chạy gần đây và working set còn trong cache, chi phí gián tiếp có thể nhỏ. Nếu hai luồng có working set rất khác nhau, tác động có thể đáng kể.

### 8.3. Context switch không phải lúc nào cũng làm flush toàn bộ cache

Cache CPU thường được gắn với địa chỉ vật lý hoặc có cơ chế tag riêng; context switch không đồng nghĩa xóa toàn bộ L1/L2/L3. Dữ liệu cũ có thể vẫn nằm trong cache và được tái sử dụng. Chi phí chủ yếu là cạnh tranh dung lượng, thay thế cache line, locality kém hoặc thay đổi working set.

Tương tự, TLB không nhất thiết bị flush toàn bộ nếu kiến trúc hỗ trợ ASID/PCID. Cần phân biệt cơ chế phần cứng cụ thể với mô hình đơn giản trong giáo trình.

## 9. Mô hình hóa và tính chi phí

Để ước lượng, có thể mô hình hóa tổng chi phí một lần chuyển:

```text
C_switch =
    C_save_restore
  + C_scheduler
  + C_address_space
  + C_sync
  + C_indirect
```

Trong đó:

- `C_save_restore`: lưu và khôi phục trạng thái CPU.
- `C_scheduler`: cập nhật trạng thái và chọn luồng tiếp theo.
- `C_address_space`: chi phí đổi page table/TLB nếu cần.
- `C_sync`: chi phí lock, run queue hoặc đồng bộ kernel liên quan.
- `C_indirect`: tổn thất hiệu năng sau khi chuyển, như cache/TLB miss và pipeline refill.

Đây là mô hình khái niệm. Một số thành phần có thể chồng lấp hoặc đã được tính trong metric đo; không nên cộng các số đo độc lập nếu chúng đếm trùng cùng một khoảng thời gian.

### 9.1. Ví dụ tính tỷ lệ CPU dành cho chuyển đổi

Giả sử một hệ thống có 20.000 context switch mỗi giây. Nếu chi phí trực tiếp trung bình được ước lượng là 4 microsecond mỗi lần:

```text
CPU time per second =
  20,000 switches/s × 4 microseconds/switch
  = 80,000 microseconds/s
  = 0.08 seconds/s

Tỷ lệ một CPU logical dành cho phần chi phí này:
  0.08 / 1.0 = 8%
```

Đây là ví dụ giả định để minh họa cách tính, không phải chi phí phổ quát của Linux hay CPU cụ thể. Nếu số 4 microsecond chỉ tính save/restore mà bỏ qua scheduler và cache effects, tỷ lệ thực tế có thể cao hơn; nếu các thao tác chồng lấp hoặc đo trên nhiều CPU, cách quy đổi cũng cần điều chỉnh.

### 9.2. Chi phí theo số lần chuyển và thời gian hữu ích

Nếu mỗi lần chuyển có chi phí trực tiếp trung bình C và hệ thống thực hiện S lần mỗi giây, phần CPU time xấp xỉ:

$$
T_{switch} \\approx S \\times C
$$

Để so sánh với một giây CPU:

$$
U_{switch} \\approx \\frac{S \\times C}{1\\text{ second}}
$$

Nếu S tăng gấp đôi và C gần như không đổi, chi phí trực tiếp xấp xỉ tăng gấp đôi. Nhưng C có thể thay đổi theo cache state, loại chuyển đổi, CPU migration và tải hệ thống.

### 9.3. Chi phí cơ hội

Trong lúc kernel chuyển ngữ cảnh, CPU đang dùng chu kỳ cho công việc quản lý thay vì thực hiện lệnh hữu ích của ứng dụng. Sau khi chuyển xong, luồng mới còn có thể mất thêm chu kỳ để nạp lại dữ liệu và instruction. Vì vậy, context switch làm giảm thông lượng hữu ích ngay cả khi phần save/restore có vẻ ngắn.

## 10. Tác động của workload và oversubscription

### 10.1. CPU-bound workload

Luồng CPU-bound có nhiều công việc tính toán và ít chờ I/O. Nếu số luồng runnable lớn hơn số CPU logic, scheduler phải luân phiên chúng. Quantum quá ngắn hoặc số luồng quá lớn có thể làm tần suất preemption tăng và giảm thời gian CPU liên tục dành cho từng luồng.

### 10.2. I/O-bound workload

Luồng I/O-bound thường block khi chờ thiết bị hoặc mạng. Context switch sang luồng khác giúp CPU tiếp tục làm việc trong lúc I/O diễn ra. Trong tình huống này, nhiều context switch có thể là dấu hiệu hệ thống đang tận dụng thời gian chờ hiệu quả, không nhất thiết là vấn đề.

### 10.3. Oversubscription

**Oversubscription** xảy ra khi có nhiều luồng runnable hơn số CPU logic có thể chạy chúng đồng thời. Nó thường xuất hiện khi thread pool quá lớn, ứng dụng tạo thread cho từng request hoặc nhiều dịch vụ cùng tranh CPU.

Hệ quả có thể gồm:

- Tăng số lần preemption và context switch.
- Tăng thời gian chờ trong run queue.
- Cache working set bị thay thế thường xuyên.
- Tăng lock contention và thời gian hoàn tất request.
- Throughput không tăng dù số thread tăng.

Số thread tối ưu phụ thuộc tỷ lệ CPU-bound/I/O-bound, thời gian chờ, số CPU, giới hạn tài nguyên và đặc điểm runtime. Không có một công thức “một thread cho mỗi core” phù hợp với mọi ứng dụng.

### 10.4. Context switch và CPU migration

Context switch là đổi luồng trên một CPU logic; CPU migration là một luồng được chuyển từ CPU logic này sang CPU logic khác. Hai sự kiện có thể xảy ra cùng nhau nhưng không đồng nghĩa.

Migration có thể làm luồng mất locality của cache riêng CPU, truy cập dữ liệu NUMA xa hơn hoặc phải làm nóng lại cache ở CPU đích. Affinity có thể giảm migration nhưng nếu ràng buộc quá chặt, tải có thể mất cân bằng.

## 11. Giảm chi phí chuyển ngữ cảnh

Mục tiêu không phải loại bỏ mọi context switch. Cần giảm những lần chuyển không cần thiết trong khi vẫn giữ tính phản hồi, fairness và khả năng tận dụng CPU.

### 11.1. Chọn số lượng thread hợp lý

- Dùng thread pool thay vì tạo thread mới cho từng công việc ngắn.
- Giới hạn số worker theo đặc điểm workload và tài nguyên.
- Tránh tạo hàng nghìn thread runnable cho một lượng nhỏ CPU.
- Theo dõi queue depth và thời gian chờ để điều chỉnh pool.

### 11.2. Gom công việc và giảm trao đổi quá nhỏ

Gom nhiều đơn vị nhỏ thành một batch có thể giảm số lần đánh thức, lock/unlock, gửi message và chuyển qua kernel. Ví dụ, một worker có thể xử lý một nhóm event trước khi trả quyền điều khiển cho scheduler.

Batching cần giới hạn kích thước và thời gian chờ; batch quá lớn có thể làm latency tăng và khiến một worker giữ CPU quá lâu.

### 11.3. Dùng I/O bất đồng bộ khi phù hợp

Với nhiều kết nối chờ I/O, mô hình event loop hoặc async I/O có thể quản lý nhiều tác vụ bằng ít thread hơn. Khi một thao tác chờ, event loop chuyển sang xử lý sự kiện khác thay vì giữ một thread riêng bị block cho từng kết nối.

Async không loại bỏ context switch của kernel, interrupt hoặc worker; nó thay đổi cách ứng dụng sử dụng thread và chờ I/O. Nếu callback thực hiện tính toán dài, event loop vẫn có thể bị chặn.

### 11.4. Giảm contention

Lock contention có thể làm nhiều thread liên tục block, wake up và chuyển ngữ cảnh. Có thể:

- Giảm vùng critical section.
- Chia nhỏ lock theo dữ liệu hoặc shard.
- Dùng cấu trúc dữ liệu phù hợp với mức tranh chấp.
- Tránh đánh thức nhiều worker khi chỉ một worker có thể xử lý.
- Dùng batching hoặc queue có cơ chế phối hợp hiệu quả.

Lock-free không mặc định nhanh hơn. Nó có thể tăng retry, cache-line bouncing và độ phức tạp; phải đo trên workload thực tế.

### 11.5. Affinity và NUMA

CPU affinity có thể giữ thread trên một tập CPU để tận dụng cache locality. Trên máy NUMA, đặt thread gần vùng nhớ mà nó thường truy cập có thể giảm chi phí truy cập remote memory. Nhưng pin thread quá chặt có thể gây mất cân bằng tải hoặc làm một CPU bận trong khi CPU khác rảnh.

### 11.6. User-level scheduling

Coroutine, fiber hoặc green thread có thể chuyển giữa các tác vụ ở user space mà không cần kernel schedule một kernel thread khác cho mỗi lần chuyển. Chuyển đổi user-level thường nhẹ hơn vì không cần đổi kernel execution context, nhưng các tác vụ vẫn chạy trên một hoặc một số kernel thread nền.

Nếu một user-level task thực hiện blocking system call trên kernel thread mà runtime không hỗ trợ async/nonblocking, nó có thể chặn cả kernel thread chứa nhiều task khác. Runtime cần quản lý I/O và scheduling phù hợp.

## 12. Đo lường context switch

Không nên kết luận hệ thống chậm chỉ vì số context switch cao. Cần xem số lần chuyển cùng CPU utilization, run queue, latency, CPU migration, cache miss và loại workload.

### 12.1. Các chỉ số cần quan sát

| Chỉ số | Ý nghĩa |
| --- | --- |
| Context switches/s | Số lần chuyển ngữ cảnh trong một giây |
| Voluntary switches | Luồng tự block hoặc nhường CPU |
| Involuntary switches | Luồng bị preempt hoặc bị scheduler thay thế |
| Run queue length | Số luồng runnable đang chờ CPU |
| CPU utilization | Mức sử dụng CPU |
| CPU migrations | Số lần luồng chuyển CPU logic |
| Cache/TLB miss | Dấu hiệu locality hoặc translation bị ảnh hưởng |
| p95/p99 latency | Tác động lên thời gian phản hồi |

Số liệu cần được đọc trong cùng khoảng thời gian và cùng phạm vi (toàn hệ thống hay một tiến trình). Một giá trị tổng cao trên máy nhiều core có thể bình thường hơn trên máy chỉ có một core.

### 12.2. Công cụ trên Linux

Một số lệnh quan sát:

```bash
# Tổng quan số context switch, interrupt và run queue
vmstat 1

# Thống kê context switch theo tiến trình/luồng
pidstat -w 1

# Đếm sự kiện context switch trong một workload
perf stat -e context-switches,cpu-migrations taskset -c 0 ./workload
```

Tên sự kiện perf và khả năng hỗ trợ phụ thuộc kernel, CPU và quyền truy cập performance counter. Các lệnh chỉ là ví dụ; khi chạy trên hệ thống production cần chọn đúng tiến trình, cửa sổ đo và tải thử.

### 12.3. Đọc số liệu cẩn thận

- Context switch tăng cùng run queue và latency có thể chỉ ra CPU contention.
- Voluntary switch cao có thể phản ánh workload I/O-bound hoặc chờ lock; cần biết nguyên nhân block.
- Involuntary switch cao có thể liên quan quantum, ưu tiên hoặc oversubscription.
- CPU migration cao có thể làm locality giảm, nhưng migration thấp không tự chứng minh hiệu năng tốt.
- Cache miss tăng sau khi tăng thread có thể là dấu hiệu working set bị tranh chấp.

Hãy so sánh trước/sau trên cùng workload, dữ liệu và điều kiện máy. Nếu chỉ quan sát một chỉ số riêng lẻ, rất dễ tối ưu nhầm nguyên nhân.

## 13. Ví dụ phân tích một server nhiều thread

Giả sử một server có 8 CPU logic và tạo 200 worker thread. Mỗi request cần khoảng 2 ms CPU và 20 ms chờ database. Khi traffic tăng, nhiều worker cùng chờ database, rồi được đánh thức gần nhau.

Một số hiện tượng có thể xuất hiện:

1. Nhiều worker chuyển từ Running sang Blocked khi chờ database.
2. Khi database trả kết quả, nhiều worker trở thành Runnable.
3. Scheduler luân phiên các worker trên 8 CPU logic.
4. Nếu 200 worker cùng runnable, run queue và context switch có thể tăng.
5. Các worker tranh chấp cache, connection pool và lock của ứng dụng.

Các hướng kiểm tra:

- Đo thời gian chờ database so với CPU time của request.
- Kiểm tra kích thước connection pool và số query đồng thời.
- Đo voluntary/involuntary context switch theo process/thread.
- Theo dõi run queue, CPU migration, p95/p99 và cache miss.
- Thử giới hạn worker hoặc áp dụng backpressure để tránh đánh thức quá nhiều worker cùng lúc.

Nếu workload chủ yếu chờ database, tăng worker từ 200 lên 1.000 có thể làm queue và contention nặng hơn mà không tăng throughput database. Nếu workload CPU-bound, số worker runnable quá lớn cũng có thể làm scheduler phải chuyển đổi thường xuyên.

## 14. Những nhầm lẫn thường gặp

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Mỗi system call đều tạo context switch.” | System call thường gây mode switch; kernel có thể quay lại cùng luồng mà không đổi luồng. |
| “Mỗi interrupt đều đổi tiến trình.” | Interrupt đưa CPU vào kernel; scheduler chỉ đổi luồng nếu quyết định chọn luồng khác. |
| “Context switch sao chép toàn bộ RAM của tiến trình.” | Kernel chủ yếu lưu/khôi phục trạng thái CPU và metadata; không copy toàn bộ address space. |
| “Chuyển giữa hai thread cùng process miễn phí.” | Không phải đổi address space trong trường hợp điển hình, nhưng vẫn có save/restore, scheduler, stack và tác động cache. |
| “Chuyển process luôn flush toàn bộ TLB.” | ASID/PCID và cơ chế tag có thể giữ translation của nhiều address space; hành vi phụ thuộc kiến trúc. |
| “Context switch càng ít thì hệ thống luôn càng nhanh.” | Chuyển đổi là cần thiết khi block/yield; giảm quá mức có thể làm CPU chờ hoặc giảm tính phản hồi. |
| “Voluntary switch là lãng phí.” | Nó thường xảy ra khi luồng chờ I/O hoặc lock và cho phép luồng khác sử dụng CPU. |
| “CPU migration và context switch là một.” | Context switch đổi luồng trên CPU; migration đổi CPU logic mà luồng chạy. |
| “Tăng số thread luôn tăng throughput.” | Oversubscription có thể tăng run queue, contention và latency mà không tăng công việc hoàn tất. |
| “User-level thread không bao giờ bị kernel block.” | Blocking system call có thể chặn kernel thread nền nếu runtime không dùng I/O bất đồng bộ phù hợp. |

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Context switch là gì?

**Trả lời:** Là quá trình CPU/hệ điều hành chuyển từ luồng đang chạy sang luồng khác bằng cách lưu trạng thái của luồng cũ, chọn luồng mới và khôi phục trạng thái của nó.

**Câu 2.** Một system call có nhất thiết gây context switch không?

**Trả lời:** Không. System call thường gây chuyển user mode sang kernel mode và quay lại; nếu kernel tiếp tục chạy cùng luồng thì không có context switch.

**Câu 3.** Vì sao chuyển giữa hai thread cùng tiến trình thường nhẹ hơn chuyển sang thread của tiến trình khác?

**Trả lời:** Hai thread cùng tiến trình thường chia sẻ address space nên không cần đổi page table như khi chuyển sang tiến trình khác. Tuy vậy vẫn có chi phí lưu/khôi phục thanh ghi, stack và scheduler.

**Câu 4.** Kể tên ba thành phần trạng thái CPU cần được bảo toàn.

**Trả lời:** Program counter, stack pointer và general-purpose registers; ngoài ra còn có flags, FPU/SIMD state và trạng thái kiến trúc khác.

**Câu 5.** Vì sao TLB có thể làm tăng chi phí sau khi đổi tiến trình?

**Trả lời:** Nếu translation không còn hợp lệ hoặc TLB bị invalidate, luồng mới gặp TLB miss và cần thực hiện page-table walk. ASID/PCID có thể giảm nhu cầu flush.

**Câu 6.** Phân biệt voluntary và involuntary context switch.

**Trả lời:** Voluntary xảy ra khi luồng tự block/yield; involuntary xảy ra khi scheduler preempt luồng, ví dụ hết quantum hoặc có luồng ưu tiên cao hơn.

**Câu 7.** Nếu có 10.000 context switch/s và chi phí trực tiếp trung bình 5 microsecond/switch, CPU time xấp xỉ mỗi giây là bao nhiêu?

**Trả lời:** 10.000 × 5 microsecond = 50.000 microsecond = 0,05 giây CPU mỗi giây, tương đương khoảng 5% một CPU logic theo giả định đơn giản.

**Câu 8.** Vì sao context switch nhiều không nhất thiết chứng minh hệ thống có vấn đề?

**Trả lời:** Workload I/O-bound có thể block thường xuyên để nhường CPU cho công việc khác. Cần xem loại switch, run queue, CPU utilization, latency và nguyên nhân chờ.

**Câu 9.** CPU affinity có thể giúp gì và có rủi ro gì?

**Trả lời:** Affinity có thể giữ thread gần cache hoặc vùng nhớ NUMA phù hợp, nhưng pin quá chặt có thể gây mất cân bằng tải.

## Ghi nhớ

Context switch lưu trạng thái thực thi của luồng hiện tại, cho scheduler chọn luồng khác rồi khôi phục trạng thái của luồng được chọn. Trạng thái này gồm program counter, stack pointer, thanh ghi, flags và phần trạng thái kiến trúc cần thiết. Chuyển ngữ cảnh khác với mode switch: system call hoặc interrupt có thể vào kernel rồi quay lại cùng luồng mà không đổi luồng.

Chi phí trực tiếp gồm save/restore, scheduler, đồng bộ và đổi address space nếu cần. Chi phí gián tiếp có thể đến từ cache/TLB miss, branch predictor và locality. Chuyển giữa thread cùng process thường tránh đổi address space; chuyển sang process khác có thể cần thay page table và quản lý TLB. Context switch là cơ chế cần thiết của đa nhiệm, nhưng oversubscription, contention và công việc quá nhỏ có thể làm số lần chuyển tăng không hữu ích. Hãy đo cùng run queue, CPU time, migration, cache miss và latency trước khi thay đổi số thread hoặc chính sách scheduling.

# Bộ nhớ chứa mã sinh ra, đồng bộ và quyền thực thi

## 1. Mã máy cũng cần một vòng đời bộ nhớ

Chương trình thường được nạp từ executable hoặc shared library đã có sẵn trên đĩa. Tuy nhiên, một runtime còn có thể tạo mã máy trong lúc chương trình đang chạy: bộ biên dịch động sinh một đoạn mã tối ưu, runtime tạo trampoline để chuyển lời gọi, hệ thống instrumentation chèn stub, hoặc một engine tạo code block chuyên biệt cho workload hiện tại.

Các byte mã máy đó phải được đặt trong vùng nhớ mà CPU có thể fetch instruction. Vùng nhớ cần được cấp phát hoặc ánh xạ, ghi nội dung, hoàn tất các relocation, đồng bộ instruction cache nếu kiến trúc yêu cầu, thiết lập quyền thực thi và chỉ sau đó mới cho thread khác nhảy vào. Khi mã không còn được dùng, runtime phải chờ các thread rời khỏi vùng mã trước khi tái sử dụng hoặc giải phóng nó.

Đây là một vấn đề của runtime phần mềm nói chung, độc lập với ngôn ngữ lập trình. Nó xuất hiện trong JIT compiler, dynamic binary translator, runtime instrumentation, emulator, plugin engine và cả những hệ thống tạo stub/trampoline ở mức thấp.

Bài học thuộc chương **Tối ưu mã** của mô-đun **RUNTIME_FUNDAMENTALS**, tập trung vào ba hợp đồng cần phối hợp:

- **Bộ nhớ chứa mã (code memory):** nơi lưu instruction và dữ liệu phụ trợ mà mã cần.
- **Đồng bộ mã (code synchronization):** bảo đảm CPU và các thread quan sát đúng phiên bản mã đã được tạo/cập nhật.
- **Quyền thực thi (execution permission):** quy định trang nhớ nào được CPU phép fetch instruction.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Executable memory** | Vùng nhớ được phép dùng làm nguồn fetch instruction |
| **Generated code** | Mã máy được tạo trong lúc chương trình chạy |
| **Code cache** | Vùng hoặc tập vùng nhớ giữ mã đã sinh/biên dịch |
| **Page protection** | Quyền đọc, ghi và thực thi gắn với trang nhớ |
| **W^X** | Chính sách tránh một vùng nhớ vừa writable vừa executable cùng lúc |
| **Instruction cache (I-cache)** | Cache chứa instruction mà CPU chuẩn bị thực thi |
| **Data cache (D-cache)** | Cache phục vụ đọc/ghi dữ liệu |
| **Code publication** | Thời điểm mã hoàn chỉnh được công bố để thread khác sử dụng |
| **Relocation** | Điều chỉnh địa chỉ tham chiếu trong mã theo vị trí nạp thực tế |
| **Code reclamation** | Thu hồi vùng nhớ mã sau khi không còn execution context sử dụng |

## 2. Những loại mã có thể nằm trong executable memory

Executable memory không chỉ dành cho JIT. Một runtime có thể cần các vùng mã cho:

- **JIT-compiled code:** mã native được biên dịch từ bytecode, IR hoặc biểu diễn trung gian khác.
- **Dynamic translation:** mã native được tạo từ instruction của kiến trúc khác.
- **Trampoline:** đoạn mã ngắn chuyển tiếp lời gọi, thay đổi calling context hoặc chuyển sang một implementation khác.
- **Dispatch stub:** đoạn mã chọn target dựa trên type, cache hoặc trạng thái runtime.
- **Instrumentation stub:** đoạn mã hỗ trợ profiling, tracing, coverage hoặc runtime patching.
- **Runtime helper:** đoạn mã nhỏ do runtime tạo để thực hiện một thao tác đặc biệt.
- **Generated thunk:** đoạn mã thích nghi giữa hai calling convention hoặc hai interface.

Không phải mọi byte trong code cache đều là instruction. Runtime có thể đặt literal pool, constant table, relocation metadata, stack map hoặc dữ liệu phụ trợ ở vùng riêng. Dữ liệu không cần CPU fetch như instruction nên thường không cần quyền execute.

## 3. Bộ nhớ mã được quản lý theo trang

### 3.1. Virtual memory và page

Process thường thao tác với địa chỉ ảo. OS quản lý ánh xạ địa chỉ ảo tới physical page hoặc backing store. Quyền đọc/ghi/thực thi thường được thiết lập theo page hoặc đơn vị bảo vệ tương ứng.

~~~text
Process virtual address space
    |
    +-- data pages:       R/W
    +-- read-only data:   R
    +-- generated code:   R/X
    +-- guard/unmapped:   no access
~~~

Một runtime có thể yêu cầu vùng nhớ mới, ánh xạ file hoặc anonymous memory, rồi thiết lập quyền phù hợp. Chi tiết API và granularity phụ thuộc OS.

### 3.2. Page size và alignment

Memory protection thường áp dụng ở granularity của page, không phải từng byte. Nếu code block chỉ chiếm một phần page, quyền bảo vệ có thể ảnh hưởng toàn bộ page đó. Vì vậy code cache cần:

- Căn địa chỉ và kích thước theo page/alignment yêu cầu.
- Không đặt dữ liệu nhạy cảm cần quyền khác chung page với code nếu có thể tránh.
- Quản lý padding và vùng trống giữa các code block.
- Tránh thay đổi quyền của page đang chứa dữ liệu khác cần ghi.

Một số kiến trúc hoặc API hỗ trợ page size lớn/huge page. Chúng có thể giảm chi phí translation trong workload phù hợp, nhưng làm tăng granularity bảo vệ và có thể gây lãng phí nếu code block nhỏ.

### 3.3. Quyền R, W và X

Ba quyền cơ bản thường được mô tả:

| Quyền | Ý nghĩa |
|---|---|
| **R (Read)** | CPU/process được đọc dữ liệu trong trang |
| **W (Write)** | CPU/process được ghi dữ liệu vào trang |
| **X (Execute)** | CPU được fetch instruction từ trang |

Quyền thực tế có thể có thêm trạng thái như no-access, copy-on-write hoặc policy đặc biệt. Trên một số nền tảng, quyền read và execute có thể liên hệ theo cách khác nhau; không nên giả định mọi OS có cùng ma trận permission.

## 4. Tạo và nạp vùng nhớ chứa mã

Một vòng đời khái quát của generated code:

~~~mermaid
flowchart TD
    A["Reserve / allocate memory"] --> B["Writable code buffer"]
    B --> C["Emit machine instructions"]
    C --> D["Apply relocations and constants"]
    D --> E["Validate code block"]
    E --> F["Synchronize instruction visibility"]
    F --> G["Set executable protection"]
    G --> H["Publish entry point"]
    H --> I["Execute from code block"]
    I --> J["Retire and reclaim later"]
~~~

Các bước có thể được runtime gộp hoặc triển khai theo API khác nhau, nhưng thứ tự logic rất quan trọng. Không nên công bố entry point trước khi instruction, relocation và quyền trang đã sẵn sàng.

### 4.1. Cấp phát hoặc ánh xạ

Runtime lấy một vùng địa chỉ ảo đủ lớn cho code block. Vùng đó có thể dựa trên anonymous memory, shared backing object hoặc code cache đã reserve trước. Một số OS có policy riêng cho việc tạo executable mapping.

### 4.2. Ghi instruction

Emitter hoặc compiler ghi byte mã máy vào vùng writable. Ở giai đoạn này, vùng nhớ thường chưa cần quyền execute. Tách giai đoạn ghi và thực thi giúp giảm nguy cơ một lỗi ghi dữ liệu biến thành khả năng thực thi code ngoài ý muốn.

### 4.3. Hoàn tất relocation

Nếu mã tham chiếu helper, constant, global data hoặc code block khác, runtime có thể cần điều chỉnh địa chỉ theo vị trí cuối cùng. Relocation nên hoàn tất trước khi code được công bố và chuyển sang trạng thái chỉ đọc/thực thi.

### 4.4. Thiết lập quyền

Sau khi nội dung hoàn chỉnh, runtime thay protection để CPU có thể fetch instruction. Chính sách thường hướng tới trang code ở trạng thái read + execute, không writable.

### 4.5. Công bố entry point

Chỉ sau khi code hoàn tất, đồng bộ cần thiết và quyền execute đã có hiệu lực, runtime mới công bố địa chỉ entry point cho dispatcher hoặc thread khác.

## 5. W^X: không vừa ghi vừa thực thi cùng một vùng

### 5.1. Ý nghĩa của W^X

W^X (Write XOR Execute) là nguyên tắc bảo vệ bộ nhớ: một vùng code không nên đồng thời writable và executable. Mục tiêu là giảm khả năng dữ liệu bị ghi đè tùy ý rồi lập tức được CPU thực thi như mã.

Một chu trình phổ biến:

~~~text
Allocate page as RW
    |
Write generated instructions
    |
Finalize relocations
    |
Flush/synchronize instruction cache if required
    |
Change protection to RX
    |
Execute
~~~

Khi page ở trạng thái RX, runtime không thể tiếp tục sửa trực tiếp nội dung theo quyền thông thường. Nếu cần cập nhật, có thể dùng một chu trình chuyển quyền có đồng bộ hoặc thiết kế code cache theo block bất biến.

### 5.2. Vì sao RWX rủi ro?

Nếu trang vừa writable vừa executable, một lỗi memory corruption hoặc primitive ghi dữ liệu có thể sửa instruction rồi chạy nội dung vừa ghi. W^X không loại bỏ mọi dạng code injection, nhưng làm giảm một lớp đường tấn công và giúp quyền bộ nhớ phản ánh đúng mục đích sử dụng.

### 5.3. W^X không phải quy tắc triển khai giống nhau trên mọi OS

Một số hệ thống cho phép RWX nhưng policy bảo mật có thể chặn hoặc cảnh báo. Runtime hardened có thể bị yêu cầu dùng API đặc biệt, code signing, entitlement hoặc cơ chế JIT memory riêng. Vì vậy runtime phải kiểm tra contract nền tảng thay vì giả định mọi process đều được phép tạo RWX mapping.

### 5.4. Hai mapping cho cùng backing memory

Một số thiết kế dùng hai virtual mapping cho cùng backing pages: một alias writable để emitter ghi và một alias executable để CPU chạy. Điều này có thể tránh đổi protection liên tục, nhưng không có nghĩa mọi nền tảng cho phép hoặc chính sách W^X luôn chấp nhận cách đó. Runtime vẫn phải quản lý alias, cache coherency, đồng bộ publication và quyền truy cập cẩn thận.

## 6. DEP/NX và quyền thực thi của trang

DEP (Data Execution Prevention) hoặc NX (No-eXecute) là cơ chế giúp đánh dấu trang dữ liệu không được dùng làm nguồn fetch instruction. Khi CPU/OS hỗ trợ và policy được bật, stack/heap/data pages thường không executable trừ khi có lý do được cấp quyền.

### 6.1. Quyền execute phải được cấp có chủ đích

Một vùng heap bình thường không nên tự động executable. Runtime tạo code phải yêu cầu quyền execute qua API phù hợp và chỉ cho đúng vùng code cần thiết.

### 6.2. Execute permission không xác thực nội dung

Trang RX chỉ có nghĩa CPU được phép fetch instruction từ đó. Nó không chứng minh byte mã:

- Được tạo từ source đáng tin cậy.
- Đúng ISA hoặc ABI.
- Không có lỗi logic.
- Không truy cập vượt phạm vi.
- Không chứa hành vi nguy hiểm.

Kiểm tra tính hợp lệ của code, kiểm soát nguồn đầu vào và sandbox vẫn cần thiết.

### 6.3. Permission granularity

Nếu code và writable metadata dùng chung page, việc đặt page thành RX có thể khiến runtime không ghi được metadata. Nếu để RWX để tiếp tục ghi, W^X bị suy yếu. Vì vậy nên tách code, constants và mutable metadata theo quyền cần thiết.

## 7. Đồng bộ instruction cache

### 7.1. CPU có thể có cache riêng cho instruction và data

CPU có thể dùng data cache để ghi/đọc byte mà emitter vừa tạo và instruction cache để fetch lệnh. Trên một số kiến trúc, việc ghi byte qua data path không tự động bảo đảm instruction fetch path nhìn thấy nội dung mới ngay lập tức.

~~~text
Code emitter
    |
    v
Data-side writes / D-cache
    |
    |  cache maintenance / synchronization
    v
Instruction fetch / I-cache
    |
    v
CPU executes generated instructions
~~~

### 7.2. Instruction-cache coherency phụ thuộc kiến trúc

Trên một số CPU, instruction và data cache có cơ chế coherent đủ để việc ghi code mới được nhìn thấy sau các bước đồng bộ thích hợp. Trên kiến trúc khác, runtime phải clean data cache tới point of unification/coherency, invalidate instruction cache hoặc gọi primitive do compiler/OS cung cấp.

Không nên suy luận rằng “ghi xong rồi đổi page thành RX” luôn đủ trên mọi CPU. Phải dùng API/platform primitive được tài liệu hóa cho việc đồng bộ instruction cache.

### 7.3. API đồng bộ code

Một số compiler/platform cung cấp primitive tương tự `clear instruction cache` hoặc `flush instruction cache`. Primitive có thể thực hiện thao tác khác nhau theo kiến trúc và đôi khi là no-op nếu phần cứng bảo đảm coherency. Runtime nên dùng abstraction chuẩn của toolchain/OS thay vì tự giả định cache line size hay tự viết thao tác cache maintenance thiếu đầy đủ.

### 7.4. Cache line và vùng cần đồng bộ

Nếu API nhận start/end address, runtime phải truyền đúng range code vừa ghi và tuân theo yêu cầu alignment/rounding của API. Đồng bộ thiếu một phần có thể khiến một số instruction cũ còn được fetch. Đồng bộ quá rộng có thể làm tăng chi phí nhưng thường an toàn hơn nếu API quy định.

## 8. Memory ordering và publication giữa các thread

Instruction-cache synchronization và memory ordering là hai vấn đề liên quan nhưng khác nhau.

### 8.1. Thread tạo code và thread chạy code

Giả sử thread A tạo code, thread B sẽ gọi entry point. A cần bảo đảm:

1. Byte instruction và relocation đã hoàn tất.
2. Cache maintenance đã hoàn tất theo contract kiến trúc.
3. Page protection cho phép execute.
4. Entry point được công bố sau các bước trên.

B cần nhận entry point qua cơ chế đồng bộ thích hợp, không đọc một pointer chưa được publish.

### 8.2. Release/acquire publication

Một mô hình khái quát:

~~~text
Thread A:
    emit_code(buffer)
    synchronize_instruction_visibility(buffer)
    set_page_RX(buffer)
    atomic_store_release(entry_pointer, entry)

Thread B:
    entry = atomic_load_acquire(entry_pointer)
    call(entry)
~~~

Release/acquire giúp thiết lập quan hệ thứ tự bộ nhớ giữa thao tác ghi metadata/code và việc thread khác quan sát pointer, theo memory model của hệ thống. Nhưng release/acquire không tự thay thế instruction-cache maintenance nếu kiến trúc yêu cầu thao tác riêng.

### 8.3. Không công bố pointer quá sớm

Nếu thread B thấy pointer trước khi code hoàn tất, nó có thể chạy byte chưa được ghi đầy đủ, relocation chưa xong hoặc trang chưa executable. Đây là race condition có thể gây crash hoặc thực thi instruction sai.

### 8.4. Publication không đồng nghĩa lifetime được bảo đảm

Acquire pointer chỉ giúp thread B thấy code đã được publish. Nó không bảo đảm thread A hoặc GC code cache sẽ không thu hồi page trong lúc B đang chạy. Lifetime cần cơ chế riêng như reference, epoch, safepoint hoặc quiescence.

## 9. Thay đổi code đang được thực thi

### 9.1. Live patching khó hơn tạo code mới

Khi code block đã được thread khác thực thi, sửa trực tiếp byte của nó có thể khiến CPU fetch một phần instruction cũ và một phần instruction mới. Một lệnh máy có thể dài nhiều byte; ghi một phần không nhất thiết atomic theo quy tắc CPU.

Rủi ro gồm:

- Thread đang chạy qua vùng code đúng lúc bị sửa.
- Instruction cache của core khác còn giữ nội dung cũ.
- Một thread thấy branch mới nhưng target chưa sẵn sàng.
- Relocation hoặc metadata không còn khớp code.
- Stack frame hiện tại vẫn trỏ vào code version cũ.

### 9.2. Tạo bản mới rồi chuyển entry point

Một chiến lược an toàn hơn là:

1. Tạo code version mới ở vùng riêng.
2. Hoàn tất relocation và cache synchronization.
3. Chuyển protection sang RX.
4. Publish entry point mới bằng cơ chế atomic/ordered phù hợp.
5. Ngăn call mới vào version cũ.
6. Chờ mọi thread đang chạy version cũ rời khỏi nó.
7. Reclaim vùng code cũ.

### 9.3. Safepoint hoặc stop-the-world

Runtime có thể yêu cầu các thread đi tới safepoint, nơi chúng tạm dừng ở trạng thái đã biết. Khi mọi thread không còn nằm trong code cần patch, runtime có thể sửa hoặc thay code. Stop-the-world đơn giản hóa đồng bộ nhưng có thể tạo pause đáng kể.

### 9.4. Patchpoint và trampoline

Một số runtime thiết kế trước các patchpoint có kích thước và alignment xác định, hoặc chuyển hướng qua trampoline/dispatch cell. Thay đổi một pointer/slot được đồng bộ có thể ít rủi ro hơn sửa chuỗi instruction đang chạy. Cơ chế cụ thể phải phù hợp ISA và ABI.

Không nên giả định ghi một instruction bằng một store thông thường luôn atomic trên mọi kiến trúc hoặc mọi alignment.

## 10. Thu hồi code memory an toàn

Một code block không thể được giải phóng chỉ vì runtime đã đổi entry point. Có thể vẫn tồn tại thread:

- Đang thực thi instruction trong block.
- Có return address trỏ về block.
- Có stack frame hoặc exception/unwind metadata tham chiếu block.
- Đang giữ callback/trampoline tới block.
- Đã đọc pointer nhưng chưa bắt đầu gọi.

### 10.1. Quiescence

Quiescent state là mốc mà runtime biết không còn execution context nào có thể truy cập code cũ. Sau khi đạt mốc này, vùng nhớ có thể được reclaim.

### 10.2. Epoch/RCU-style reclamation

Runtime có thể gắn code version với epoch. Khi thay version, nó đánh dấu code cũ retired và chỉ giải phóng sau khi mọi thread đã đi qua quiescent point hoặc rời epoch cũ. Đây là ý tưởng tương tự read-copy-update (RCU).

### 10.3. Reference counting hoặc hazard protection

Một số thiết kế theo dõi số lượt sử dụng code block hoặc dùng hazard pointer/guard để thread công bố vùng code đang truy cập. Khi không còn reference/guard, runtime mới reclaim. Cần xử lý cẩn thận race giữa load pointer và đăng ký protection.

### 10.4. Safepoint và stack scanning

Runtime có thể dừng hoặc quan sát thread tại safepoint, kiểm tra instruction pointer/return address và xác định code version còn được sử dụng. Stack map/unwind metadata có thể hỗ trợ việc nhận diện frame.

### 10.5. Không reclaim theo thời gian cố định một cách tùy tiện

Chờ “một vài millisecond” sau khi đổi entry point không chứng minh mọi thread đã rời code cũ. Thread có thể bị deschedule lâu hoặc giữ callback/return address. Cần cơ chế quiescence có bằng chứng theo concurrency model.

## 11. Code cache: tổ chức và quản lý mã sinh ra

Code cache giữ các code block đã biên dịch để có thể gọi lại mà không phải sinh mã từ đầu. Runtime cần quản lý:

- Capacity và giới hạn memory.
- Allocation theo block hoặc slab.
- Alignment và page boundary.
- Metadata ánh xạ code address tới source/IR/function.
- Relocation và dependency giữa block.
- Code version và invalidation.
- Eviction/reclamation.
- Permission transitions và cache synchronization.

### 11.1. Code cache đầy

Khi code cache đầy, runtime có thể:

- Tăng vùng cache nếu memory budget cho phép.
- Loại bỏ code không còn được dùng sau khi quiescent.
- Giữ code hot, bỏ code cold.
- Recompile khi cần.
- Hạ tier tối ưu hoặc dùng interpreter/fallback.
- Từ chối tạo code mới và báo resource exhaustion.

Eviction không thể chỉ reset allocator nếu còn thread đang chạy trong block bị loại bỏ.

### 11.2. Fragmentation

Các code block có kích thước khác nhau được cấp phát và thu hồi theo thời gian có thể tạo khoảng trống khó tái sử dụng. Runtime có thể dùng slab/arena, free list, size class hoặc compact/move code nếu có cơ chế cập nhật mọi reference an toàn.

Di chuyển code phức tạp hơn di chuyển data object vì còn branch target, return address, relocation, metadata và instruction cache.

### 11.3. Tiered compilation

Runtime có thể tạo code nhanh ở tier thấp trước, rồi biên dịch lại code hot ở tier tối ưu cao hơn. Code version mới được publish và code cũ chỉ reclaim sau khi không còn thread dùng. Đây là một lý do code memory cần quản lý version/lifetime rõ ràng.

## 12. Relocation, literal pool và metadata

### 12.1. Relocation

Code có thể chứa địa chỉ tham chiếu tới:

- Runtime helper.
- Global data hoặc constant.
- Code block khác.
- External symbol.
- Literal pool.
- Stub/trampoline.

Nếu địa chỉ code/data thay đổi khi nạp hoặc di chuyển block, runtime phải cập nhật các tham chiếu theo relocation rule.

### 12.2. PC-relative và absolute reference

Một instruction có thể dùng địa chỉ tương đối theo program counter hoặc địa chỉ tuyệt đối. PC-relative code có thể dễ di chuyển trong một phạm vi nhất định; absolute reference có thể cần patch theo base address. Giới hạn displacement của ISA cũng ảnh hưởng việc đặt code và constant.

### 12.3. Literal pool

Một số ISA hoặc compiler đặt hằng số gần instruction trong literal pool. Nếu code và literal pool có quyền khác nhau, runtime cần tách page hoặc tổ chức layout để vừa đáp ứng quyền vừa bảo đảm địa chỉ truy cập hợp lệ.

### 12.4. Unwind và debug metadata

Generated code có thể cần metadata mô tả stack frame, register save, exception unwinding, stack map hoặc source mapping. Metadata phải được đăng ký trước khi code có thể tạo stack frame/exception mà runtime cần unwind. Khi code reclaim, metadata tương ứng cũng phải được deregister sau khi không còn frame nào cần nó.

Không nên giải phóng metadata ngay khi entry point bị thay nếu stack frame cũ vẫn tồn tại.

## 13. Quyền thực thi và các chính sách bảo mật khác

### 13.1. ASLR

Address Space Layout Randomization (ASLR) làm thay đổi vị trí các vùng memory giữa các lần chạy để giảm khả năng dự đoán địa chỉ. Code generator phải dùng relocation hoặc cơ chế địa chỉ phù hợp thay vì giả định code luôn nằm ở một địa chỉ cố định.

### 13.2. Control-flow protection

Một số nền tảng có cơ chế kiểm soát indirect branch/call target, shadow stack hoặc pointer authentication. Generated code và trampoline có thể cần đăng ký valid target hoặc tuân theo landing pad/instruction sequence theo policy của nền tảng.

### 13.3. Code signing và JIT policy

Hệ điều hành hoặc môi trường hardened có thể giới hạn việc tạo executable memory, yêu cầu code signing hoặc cấp quyền JIT đặc biệt. Một runtime chạy được trên desktop developer không có nghĩa sẽ được phép tạo code động trên mọi thiết bị hoặc policy enterprise.

### 13.4. Sandbox và nguồn code

Nếu code được sinh từ input không tin cậy, cần validate bytecode/IR và giới hạn capability trước khi sinh native code. Execute permission không phải sandbox; code đã được phép execute vẫn có thể đọc/ghi những vùng process mà nó có quyền truy cập.

### 13.5. Tách code khỏi mutable data

Giữ instruction trong RX pages và dữ liệu thay đổi trong RW pages giúp thu hẹp quyền. Nếu code cần đọc constant, có thể dùng read-only data pages. Không nên gộp code, mutable dispatch table và secret data trong cùng vùng quyền quá rộng.

## 14. Tối ưu chi phí tạo và bảo vệ code

Thay đổi page protection, cache maintenance và synchronization đều có chi phí. Runtime cần cân bằng:

- Tạo code block lớn hơn để giảm số lần protection transition.
- Gom relocation và cache flush theo batch.
- Dùng code cache đã reserve để giảm allocation syscall.
- Chỉ tạo code cho path đủ hot.
- Tránh sửa code đã publish nếu có thể tạo version mới.
- Tách metadata/data khỏi executable pages.
- Dùng code reuse và tiering để hạn chế memory pressure.

### 14.1. Batch emission

Thay vì tạo từng stub nhỏ rồi đổi permission liên tục, runtime có thể emit nhiều block vào một vùng RW, hoàn tất relocation, đồng bộ instruction visibility cho range phù hợp rồi chuyển vùng sang RX. Cần bảo đảm không có block chưa hoàn tất bị publish.

### 14.2. Chọn kích thước code cache

Cache quá nhỏ gây eviction/recompile thường xuyên; cache quá lớn chiếm virtual/physical memory và có thể tăng chi phí quản lý. Nên đo code cache occupancy, code hotness, compile rate và reclaim rate.

### 14.3. Reuse page

Sau khi mọi thread đã rời code cũ, page có thể được tái sử dụng theo lifecycle. Trước khi ghi nội dung mới, runtime phải chuyển quyền về writable, ghi code mới, đồng bộ instruction cache và publish version mới. Không được bỏ qua cache maintenance chỉ vì page đã từng chứa code.

## 15. Ví dụ: tạo và công bố một code block

Giả mã sau minh họa thứ tự các bước, không phải API portable:

~~~text
page = allocate_memory(size, READ | WRITE)

emit_instructions(page)
apply_relocations(page)
validate_generated_code(page)

synchronize_instruction_cache(page, code_range)
protect_memory(page, READ | EXECUTE)

entry = address_of_entry(page)
publish_entry_with_release_semantics(entry)
~~~

Thread sử dụng:

~~~text
entry = load_entry_with_acquire_semantics()
call(entry)
~~~

Khi thay code:

~~~text
new_page = build_and_publish_new_version()
redirect_new_calls_to(new_page)
retire(old_page)
wait_until_no_thread_can_execute(old_page)
unregister_old_metadata(old_page)
release_memory(old_page)
~~~

Điểm quan trọng:

- Không dùng `READ | WRITE | EXECUTE` như mặc định.
- Không publish entry trước khi code và permission sẵn sàng.
- Không coi atomic pointer publication là thay thế I-cache synchronization.
- Không free old page ngay sau khi đổi pointer.

## 16. Ví dụ: nhiều thread cùng gọi code cache

Một dispatcher có thể ánh xạ function ID tới code entry:

~~~mermaid
flowchart TD
    A["Thread 1"] --> D["Dispatch table"]
    B["Thread 2"] --> D
    C["Thread 3"] --> D
    D --> E["Code version V2 (RX)"]
    F["Compiler thread"] --> G["Build V3 in RW page"]
    G --> H["Relocate + I-cache sync + RX"]
    H --> I["Publish V3 entry"]
    I --> D
    E --> J["Retire V2"]
    J --> K["Wait for quiescence"]
    K --> L["Reclaim V2"]
~~~

Thread đang chạy V2 có thể tiếp tục tới khi kết thúc theo policy. Thread mới sau publication sẽ nhận V3. Runtime chỉ reclaim V2 sau khi chứng minh không còn thread nào có thể quay lại V2 qua return address hoặc callback.

## 17. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Crash khi gọi code vừa sinh | Page chưa executable, instruction sai hoặc relocation thiếu | Kiểm tra code bytes, permission và relocation |
| Chạy code cũ sau khi patch | I-cache chưa đồng bộ hoặc thread đang dùng version cũ | Kiểm tra cache maintenance và publication protocol |
| Access violation khi emitter ghi | Page đã chuyển RX hoặc mapping không writable | Kiểm tra protection state và lifecycle |
| Crash ngẫu nhiên sau eviction | Reclaim khi thread vẫn đang execute/return vào block | Kiểm tra safepoint/epoch/quiescence |
| Code cache tăng liên tục | Không reclaim, leak hoặc hot code quá nhiều | Theo dõi allocation/retire/reclaim và code age |
| Permission change thất bại | OS policy, JIT entitlement hoặc mapping restriction | Kiểm tra error code và policy nền tảng |
| Chỉ lỗi trên ARM/kiến trúc khác | Thiếu I-cache maintenance, ABI hoặc instruction encoding khác | Kiểm tra platform cache API và target ISA |
| Nhiều thread thấy code không nhất quán | Publish race hoặc patch không atomic | Kiểm tra synchronization và version transition |
| Crash khi unwind qua JIT frame | Metadata chưa đăng ký hoặc đã bị reclaim sớm | Kiểm tra unwind/stack map lifetime |
| Hiệu năng giảm khi tạo nhiều stub | Syscall/protection/cache flush quá thường xuyên | Batch emission và đo chi phí từng phase |

### 17.1. Metrics nên thu thập

- Số byte và page executable đang dùng.
- Số lần allocate/protect/free code pages.
- Thời gian compile/emission/relocation.
- Thời gian instruction-cache synchronization.
- Số lần code version được publish/retire.
- Code cache occupancy và fragmentation.
- Số lần eviction/recompile.
- Thời gian chờ quiescence/reclamation.
- Permission failures và generated-code faults.
- JIT/code cache memory theo process hoặc tenant.

## 18. Kiểm thử code memory qua nhiều kiến trúc

Một runtime tạo code cần kiểm tra trên từng target được hỗ trợ:

1. ISA và CPU feature baseline.
2. OS memory protection và page granularity.
3. API tạo executable mapping.
4. W^X/hardened runtime policy.
5. Instruction-cache synchronization.
6. Calling convention và alignment.
7. Relocation range và literal pool.
8. Multi-thread publication.
9. Live patch hoặc code version replacement.
10. Safe reclamation khi có thread bị pause lâu.
11. Unwind/debug metadata lifetime.
12. Process shutdown khi code block còn được tham chiếu.

Kiểm thử chỉ trên một CPU x86 có thể bỏ sót lỗi cache coherency hoặc instruction alignment xuất hiện trên kiến trúc khác. Cần dùng abstraction chuẩn của compiler/OS và test trên target thực tế hoặc emulator phù hợp.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Ghi byte vào heap là CPU có thể chạy ngay.” | Trang cần quyền execute và có thể cần đồng bộ instruction cache. |
| “Đổi page sang RX luôn đủ trên mọi CPU.” | Cache coherency và synchronization phụ thuộc kiến trúc/API. |
| “RWX là cách đơn giản và vô hại.” | RWX làm tăng bề mặt tấn công; W^X khuyến khích tách ghi và thực thi. |
| “DEP/NX xác minh code an toàn.” | NX chỉ kiểm soát quyền fetch instruction, không xác thực logic hoặc nguồn code. |
| “Release/acquire thay thế flush I-cache.” | Memory ordering và instruction-cache maintenance giải quyết vấn đề khác nhau. |
| “Publish pointer xong là code có thể free version cũ.” | Thread đang chạy hoặc giữ return address cũ vẫn có thể cần code đó. |
| “Một store luôn patch instruction atomic.” | Atomicity phụ thuộc ISA, alignment, kích thước và instruction sequence. |
| “Finalizer/GC sẽ thu hồi code cache an toàn.” | Runtime cần quản lý execution lifetime và quiescence, không chỉ object reachability. |
| “Page protection áp dụng từng byte.” | Thường áp dụng theo page hoặc granularity của OS. |
| “Mọi nền tảng đều cho phép tạo executable memory.” | Hardened policy, code signing hoặc JIT entitlement có thể giới hạn. |
| “Code cache chỉ chứa instruction.” | Nó có thể cần relocation, literal pool và metadata riêng. |
| “Eviction chỉ cần bỏ entry khỏi dispatch table.” | Cần chờ mọi execution context rời code trước khi reclaim. |
| “x86 và ARM xử lý generated code giống nhau.” | Instruction cache, memory ordering và instruction encoding có thể khác. |

## 20. Cách tư duy về bộ nhớ chứa mã sinh ra

~~~text
             GENERATE CODE
                  |
          ALLOCATE / MAP RW
                  |
       EMIT + RELOCATE + VALIDATE
                  |
       INSTRUCTION VISIBILITY SYNC
                  |
             PROTECT RX
                  |
       PUBLISH WITH THREAD SYNC
                  |
             EXECUTE CODE
                  |
        RETIRE OLD CODE VERSION
                  |
       WAIT FOR QUIESCENCE
                  |
         RECLAIM CODE MEMORY
~~~

Generated code cần một vòng đời rõ ràng: tạo trong vùng có thể ghi, hoàn tất relocation, đồng bộ instruction visibility theo kiến trúc, chuyển sang quyền thực thi và công bố bằng cơ chế đồng bộ thread phù hợp. Khi thay thế hoặc loại bỏ code, runtime phải chờ mọi thread rời khỏi version cũ trước khi thu hồi memory và metadata.

Khi thiết kế code cache, hãy xác định **page nào được ghi, page nào được execute, policy W^X của nền tảng là gì, I-cache cần đồng bộ ra sao, code được publish cho thread khác thế nào, patch có thể xảy ra khi đang execute không và cơ chế nào chứng minh code cũ đã hết người dùng**. Quản lý đúng bộ nhớ mã, đồng bộ và quyền thực thi giúp runtime tối ưu code an toàn trên nhiều kiến trúc, độc lập với một ngôn ngữ lập trình cụ thể.

# Breakpoint, thực thi từng bước và quan sát trạng thái

Khi một chương trình cho kết quả sai, bị treo hoặc đi vào một nhánh không mong muốn, người gỡ lỗi cần dừng việc thực thi tại một thời điểm có ý nghĩa, quan sát trạng thái hiện tại rồi lần theo cách trạng thái đó thay đổi. **Breakpoint (điểm dừng)** cho phép tạm dừng chương trình khi một điều kiện xảy ra; **stepping (thực thi từng bước)** cho phép điều khiển cách chương trình tiếp tục; **state inspection (quan sát trạng thái)** giúp kiểm tra call stack, biến, bộ nhớ, thread và các tài nguyên runtime.

Ba khả năng này kết hợp thành một vòng điều tra: dừng đúng chỗ, hiểu chương trình đang ở đâu và đang giữ dữ liệu gì, sau đó tiến từng bước để xác định thao tác nào dẫn tới kết quả bất thường.

Bài học thuộc chương **Gỡ lỗi** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các ví dụ áp dụng cho process, thread, task, worker, service, module và hệ thống chạy trên nhiều nền tảng. Tên lệnh debugger, cách đặt breakpoint và mức độ quan sát được phụ thuộc công cụ, compiler, runtime và hệ điều hành.

## 1. Debugger quan sát chương trình như thế nào?

**Debugger (trình gỡ lỗi)** là công cụ giúp kiểm soát và quan sát quá trình thực thi. Tùy nền tảng, debugger có thể làm việc với:
 
- Process đang chạy.
- Executable và các module đã nạp.
- Source code và thông tin ánh xạ source-to-machine-code.
- Thread và trạng thái scheduler.
- Register, stack và memory.
- Exception, signal hoặc runtime event.
- Symbol và debug metadata.

Debugger thường phối hợp với operating system, runtime hoặc cơ chế debug của process để dừng, tiếp tục, đọc trạng thái và điều khiển luồng thực thi.

### 1.1. Breakpoint không nhất thiết là một dòng source code

Một breakpoint hiển thị ở dòng source thường được debugger ánh xạ tới một hoặc nhiều vị trí thực thi. Tùy compiler và runtime, một dòng có thể:
 
- Tương ứng với nhiều instruction.
- Không tạo ra instruction nào.
- Được gộp với dòng khác.
- Được inline vào một hàm khác.
- Có nhiều vị trí thực thi do optimization hoặc code generation.

Vì vậy, debugger có thể đặt breakpoint ở vị trí gần dòng được chọn, hoặc báo rằng vị trí đó không có code thực thi phù hợp.

### 1.2. Stop, inspect và continue

Một phiên gỡ lỗi thường có ba trạng thái thao tác:
 
1. **Stop:** chương trình tạm dừng tại breakpoint, exception hoặc yêu cầu dừng.
2. **Inspect:** debugger đọc trạng thái để người gỡ lỗi quan sát.
3. **Continue/step:** tiếp tục toàn bộ chương trình hoặc thực hiện một phần nhỏ theo chế độ stepping.

Dừng chương trình không có nghĩa process đã kết thúc. Process thường vẫn giữ memory, handle và các tài nguyên cho tới khi tiếp tục hoặc bị terminate.

## 2. Breakpoint là gì?

**Breakpoint** là một điều kiện hoặc vị trí mà khi đạt tới, debugger tạm dừng thực thi để người gỡ lỗi quan sát trạng thái.

Breakpoint có thể được đặt:
 
- Tại một dòng source.
- Tại một instruction hoặc địa chỉ machine code.
- Khi một hàm được gọi.
- Khi một exception được ném hoặc không được xử lý.
- Khi một biến hoặc vùng memory bị đọc/ghi.
- Khi một điều kiện logic trở thành đúng.
- Sau một số lần hit nhất định.

Một breakpoint có thể được bật/tắt mà không cần sửa logic nghiệp vụ. Nó là công cụ điều khiển phiên debug, không phải điều kiện mà chương trình bình thường cần dựa vào.

~~~mermaid
flowchart TD
    A["Chương trình thực thi"] --> B{"Đạt breakpoint?"}
    B -- "Không" --> A
    B -- "Có" --> C["Debugger tạm dừng"]
    C --> D["Quan sát trạng thái"]
    D --> E{"Chọn hành động"}
    E -- "Continue" --> A
    E -- "Step" --> F["Thực hiện bước kế tiếp"]
    F --> D
    E -- "Terminate" --> G["Kết thúc process"]
~~~

## 3. Các loại breakpoint phổ biến

### 3.1. Line breakpoint

Line breakpoint dừng khi chương trình thực thi tới vị trí source được chọn. Đây là loại dễ dùng nhất khi điều tra logic.

Nên đặt tại:
 
- Đầu một nhánh điều kiện.
- Trước hoặc sau thao tác làm thay đổi state.
- Trước khi gọi dependency.
- Điểm tạo object hoặc cấp phát resource.
- Nơi phát hiện giá trị sai.
 
Nếu dòng source không tạo instruction hoặc đã bị tối ưu, debugger có thể không đặt được breakpoint chính xác.

### 3.2. Function breakpoint

Function breakpoint dừng khi một hàm hoặc symbol được gọi. Nó hữu ích khi:
 
- Chưa biết call site nào dẫn tới hàm.
- Muốn theo dõi mọi lần gọi một API.
- Cần điều tra constructor, destructor hoặc callback.
- Source chưa có sẵn nhưng symbol vẫn tồn tại.

Function name có thể bị overload, name mangling hoặc xuất hiện trong nhiều module. Cần chọn đúng symbol và module.

### 3.3. Conditional breakpoint

Conditional breakpoint chỉ dừng khi biểu thức điều kiện đúng.

Ví dụ khái niệm:
 
~~~text
break at process_item when item.id == target_id
~~~

Nó hữu ích khi lỗi chỉ xảy ra với một input, tenant, index hoặc trạng thái cụ thể.

Điều kiện nên:
 
- Đơn giản và rẻ.
- Không gây side effect.
- Chỉ truy cập giá trị hợp lệ tại vị trí đó.
- Tránh gọi hàm có thể thay đổi trạng thái hoặc block.
 
Một số debugger đánh giá điều kiện trong context của thread đang dừng. Nếu biểu thức gọi function, nó có thể chạy code ứng dụng ngay trong lúc inspect và làm thay đổi hành vi đang điều tra.

### 3.4. Hit-count breakpoint

Hit-count breakpoint dừng sau một số lần breakpoint được chạm tới, ví dụ lần thứ 100 hoặc mỗi lần thứ 50.

Nó hữu ích khi:
 
- Lỗi chỉ xuất hiện sau nhiều vòng lặp.
- Một function được gọi quá thường xuyên.
- Muốn bỏ qua giai đoạn warmup.
- Cần quan sát trạng thái ở lần gọi thứ N.

Cần biết hit count được đếm theo breakpoint, thread, process hay phạm vi khác theo công cụ. Một số debugger có thể đặt điều kiện theo số lần hit; một số hỗ trợ ignore count.

### 3.5. Temporary breakpoint

Temporary breakpoint tự được gỡ sau khi hit một lần. Nó hữu ích để:
 
- Dừng ở điểm đến sau một thao tác.
- Chạy tới một function hoặc địa chỉ.
- Dừng tại điểm thoát mà không giữ breakpoint lâu dài.
 
Loại này giảm việc vô tình dừng ở những lần chạy sau.

### 3.6. Logpoint hoặc tracepoint

Logpoint/tracepoint ghi thông tin khi vị trí được chạm tới nhưng không nhất thiết dừng process. Nó hữu ích khi pause làm thay đổi timing hoặc khi muốn quan sát một vòng lặp nhiều lần.

Ví dụ:
 
~~~text
at worker_loop:
    log("worker", worker_id, "queue_depth", queue.depth)
    continue without pausing
~~~

Một số debugger hỗ trợ logpoint ở source level; một số cần instrumentation hoặc trace facility riêng. Cần kiểm tra overhead và tránh log payload nhạy cảm.

### 3.7. Exception breakpoint

Exception breakpoint dừng khi một exception hoặc runtime error xảy ra. Công cụ có thể phân biệt:
 
- Khi exception được ném.
- Khi exception chưa được xử lý.
- Khi exception đi qua một loại handler.
- Khi một runtime-specific error xảy ra.

Dừng ngay khi throw giúp tìm nguồn phát sinh; dừng khi unhandled giúp tập trung vào lỗi không có handler. Một exception được ném rồi xử lý bình thường có thể không phải bug.

### 3.8. Data breakpoint hoặc watchpoint

Data breakpoint dừng khi một vùng dữ liệu được đọc hoặc ghi theo điều kiện mà debugger/hardware hỗ trợ.

Ví dụ, một biến ban đầu đúng nhưng bị thay đổi ở đâu đó. Watchpoint có thể giúp dừng đúng lúc có thao tác ghi thay vì phải đặt breakpoint ở mọi nơi có thể sửa biến.

Watchpoint thường bị giới hạn về số lượng, kích thước và loại truy cập; phần cứng có thể chỉ hỗ trợ một số vị trí/alignment nhất định. Runtime hoặc debugger có thể mô phỏng bằng cách khác với chi phí cao hơn.

## 4. Đặt breakpoint tại vị trí có giá trị

Breakpoint đặt quá sớm hoặc quá nhiều có thể làm phiên debug nhiễu. Nên bắt đầu từ một điểm có thể phân biệt trạng thái đúng và sai.

Một quy trình:
 
1. Xác định output hoặc invariant đang sai.
2. Tìm nơi giá trị sai được tiêu thụ.
3. Đặt breakpoint trước thao tác đó.
4. Kiểm tra input và state liên quan.
5. Lùi dần về nơi giá trị được tạo hoặc thay đổi.
6. Dùng watchpoint hoặc conditional breakpoint nếu có quá nhiều call site.

### 4.1. Breakpoint trước và sau một thao tác

Giả sử một function cập nhật số dư:
 
~~~text
validate(transaction)
update_balance(account, transaction.amount)
record_audit(transaction)
~~~

Có thể đặt breakpoint trước update_balance để kiểm tra input và sau nó để xác nhận state. Nếu giá trị trước đúng nhưng sau sai, vùng cần điều tra nằm trong thao tác hoặc dependency được gọi.

### 4.2. Breakpoint theo invariant

Một invariant là điều kiện phải luôn đúng tại một điểm hoặc trong một giai đoạn của chương trình.

Ví dụ:
 
~~~text
queue_size >= 0
active_workers <= worker_limit
resource_owner is not null while resource is in use
balance_after >= 0
~~~

Conditional breakpoint có thể dừng khi invariant bị vi phạm. Cách này hữu ích khi không biết trước input nào gây lỗi.

## 5. Stepping là gì?

**Stepping** là điều khiển chương trình thực hiện từng phần nhỏ sau khi đã dừng. Các chế độ cơ bản:
 
- **Step Into:** đi vào lời gọi hàm tiếp theo nếu có thể.
- **Step Over:** thực hiện lời gọi trên dòng hiện tại nhưng không dừng bên trong hàm đó.
- **Step Out:** tiếp tục tới khi hàm hiện tại trả về.
- **Continue:** chạy tiếp cho tới breakpoint hoặc sự kiện dừng tiếp theo.
- **Instruction Step:** thực hiện từng machine instruction thay vì từng source statement.

Tên lệnh có thể khác nhau giữa debugger. Cần hiểu semantics của công cụ đang dùng.

~~~mermaid
flowchart TD
    A["Đang dừng tại một dòng"] --> B{"Chọn stepping"}
    B -- "Step Into" --> C["Đi vào callee nếu có"]
    B -- "Step Over" --> D["Chạy hết dòng / call hiện tại"]
    B -- "Step Out" --> E["Chạy tới khi frame hiện tại return"]
    B -- "Continue" --> F["Chạy tới breakpoint kế tiếp"]
    C --> G["Inspect trạng thái mới"]
    D --> G
    E --> G
    F --> G
~~~

## 6. Step Into

Step Into yêu cầu debugger đi vào hàm được gọi tại vị trí hiện tại nếu debugger có thể theo dõi được code đó.

Dùng khi:
 
- Nghi ngờ lỗi nằm trong hàm được gọi.
- Muốn kiểm tra cách dependency xử lý input.
- Cần quan sát callback hoặc helper function.
- Muốn lần theo call chain.

Nếu hàm thuộc thư viện không có symbol/source, debugger có thể vào assembly, dừng ở stub hoặc không thể step vào theo cách source-level.

### 6.1. Step Into có thể đi vào code không mong muốn

Một dòng có thể gọi nhiều hàm ngầm định, operator, accessor, allocator hoặc runtime helper. Step Into có thể đưa debugger vào code thư viện hoặc runtime thay vì phần logic đang quan tâm.

Có thể dùng Step Over để hoàn tất dòng, rồi chỉ Step Into tại lời gọi cụ thể cần điều tra.

## 7. Step Over

Step Over thực hiện dòng hiện tại, bao gồm lời gọi hàm trên dòng đó, rồi dừng ở vị trí source tiếp theo trong frame hiện tại.

Dùng khi:
 
- Tin rằng dependency được gọi hoạt động đúng.
- Muốn theo dõi logic của function hiện tại.
- Không muốn đi vào thư viện hoặc helper không liên quan.
 
Step Over không có nghĩa lời gọi hàm chạy tức thì hoặc không thể block. Nếu function mất 10 giây, debugger có thể tiếp tục chờ cho tới khi call hoàn tất hoặc có sự kiện dừng khác.

## 8. Step Out

Step Out tiếp tục thực thi cho tới khi function hiện tại trả về caller. Nó hữu ích khi đã đi quá sâu vào một function và muốn quay lại mức logic trước đó.

Step Out có thể:
 
- Chạy qua phần còn lại của function.
- Thực hiện cleanup hoặc destructor.
- Ném exception thay vì return bình thường.
- Không tới caller dự kiến nếu stack unwind do exception.
 
Nếu function đang block hoặc chờ I/O, Step Out có thể chờ lâu. Trong trường hợp đó, cần quan sát thread state hoặc dùng breakpoint khác.

## 9. Instruction stepping và source stepping

**Source stepping** điều khiển theo statement hoặc dòng source. **Instruction stepping** điều khiển từng machine instruction.

Source stepping dễ hiểu ở mức logic nhưng có thể bỏ qua:
 
- Nhiều instruction được tạo từ một dòng.
- Inline function.
- Runtime helper.
- Branch được compiler tạo.
- Register/memory operation.
 
Instruction stepping cho phép xem chính xác PC, register và instruction, nhưng khó liên hệ trực tiếp với ý nghĩa source.

Khi source stepping có vẻ nhảy dòng hoặc bỏ qua function, có thể do compiler optimization, inline hoặc source mapping không đầy đủ.

### 9.1. Program counter

Program counter (PC), đôi khi được gọi là instruction pointer, xác định vị trí instruction tiếp theo hoặc vị trí CPU/runtime đang thực thi theo kiến trúc.

Khi debugger dừng, PC giúp xác định machine code location. Symbol và debug metadata có thể ánh xạ nó về function, source file và dòng tương ứng.

### 9.2. Một dòng có thể được thực thi nhiều lần

Một dòng trong loop có thể tương ứng với cùng instruction nhưng được thực thi nhiều iteration. Debugger có thể hiển thị cùng một dòng nhiều lần khi stepping. Hit count và local state giúp phân biệt các lần thực thi.

## 10. Call stack và stack frame

**Call stack** là cấu trúc thể hiện các lời gọi hàm đang hoạt động trong một thread. Mỗi lần gọi thường tạo hoặc tương ứng với một **stack frame** chứa thông tin cần thiết cho việc thực thi và quay lại caller.

Một frame có thể liên quan tới:
 
- Function/method đang hoạt động.
- Return address.
- Arguments.
- Local variables.
- Saved registers.
- Exception/cleanup metadata.
- Runtime-specific frame information.

Ví dụ:
 
~~~text
main()
  -> handle_request()
       -> validate_input()
            -> parse_header()
~~~

Nếu debugger dừng trong parse_header, call stack cho biết các caller đã dẫn tới vị trí đó.

### 10.1. Chọn frame để inspect

Khi chọn một frame khác trong call stack, debugger có thể hiển thị local variables và arguments theo context của frame đó. Chọn frame không nhất thiết làm chương trình quay về thời điểm đó; nó chỉ thay đổi context đang được quan sát.

Cần phân biệt:
 
- **Current frame:** frame nơi thread đang dừng.
- **Selected frame:** frame mà debugger đang dùng để hiển thị biến.
- **Caller frame:** frame đã gọi function hiện tại.
- **Callee frame:** frame được tạo bởi lời gọi tiếp theo.

### 10.2. Frame không luôn tương ứng một hàm source

Inlining có thể gộp nhiều function vào một machine frame. Tail-call optimization có thể loại bỏ frame của caller. Coroutine hoặc async runtime có thể lưu continuation ở heap thay vì giữ toàn bộ trạng thái trên native stack.

Debugger có thể dựng logical frames từ metadata, nhưng không phải lúc nào cũng có đủ thông tin.

## 11. Quan sát local variables và arguments

Khi dừng tại breakpoint, debugger thường hiển thị:
 
- Parameters/arguments.
- Local variables.
- Fields hoặc properties của object.
- Giá trị tạm nếu debug metadata hỗ trợ.
- Giá trị trong frame được chọn.

Khi kiểm tra một giá trị, cần hỏi:
 
- Giá trị có đúng kiểu và representation không?
- Nó có nằm trong lifetime hợp lệ không?
- Nó có bị thay đổi bởi thread khác không?
- Nó là snapshot tại thời điểm dừng hay giá trị được debugger đọc lại?
- Nó có được compiler tối ưu và giữ ở vị trí khác không?

### 11.1. Variable optimized out

Compiler có thể loại bỏ biến, gộp biến, giữ giá trị trong register hoặc tính lại khi cần. Debugger có thể hiển thị optimized out, không xác định hoặc một giá trị không thể tin cậy.

Điều đó không nhất thiết là bug của debugger. Debug build với optimization thấp và debug symbols đầy đủ thường giúp quan sát source variable dễ hơn, nhưng hành vi có thể khác bản release.

### 11.2. Inspect expression

Debugger có thể cho phép đánh giá expression trong context hiện tại. Đây là tính năng tiện lợi nhưng cần thận trọng:
 
- Expression có thể gọi function.
- Function có thể ghi memory hoặc gửi request.
- Getter có thể có side effect.
- Đánh giá expression có thể block.
- Đọc object không hợp lệ có thể gây lỗi.
 
Ưu tiên xem giá trị đã có trong frame trước khi gọi expression phức tạp.

## 12. Watch window và theo dõi giá trị

**Watch** là vùng theo dõi một tập expression hoặc biến qua các lần dừng. Nó giúp so sánh state mà không phải tìm lại từng biến.

Có thể theo dõi:
 
- Counter hoặc index.
- Object field.
- Queue length.
- Resource state.
- Pointer/reference.
- Return value.
- Một biểu thức kiểm tra invariant.

Watch thường đánh giá expression khi debugger dừng; nó không nhất thiết theo dõi mọi thay đổi theo thời gian thực.

### 12.1. Watch và data breakpoint khác nhau

- Watch expression: hiển thị hoặc tính giá trị tại các thời điểm debugger cập nhật.
- Data breakpoint/watchpoint: dừng khi một memory location bị đọc/ghi theo điều kiện được hỗ trợ.

Tên giao diện của debugger có thể dùng từ Watch cho cả hai chức năng, nên cần xem semantics cụ thể.

## 13. Data breakpoint và theo dõi nơi thay đổi state

Khi một biến bị thay đổi ở nơi chưa biết, data breakpoint có thể dừng tại instruction gây thay đổi.

Ví dụ:
 
1. Dừng tại nơi khởi tạo active_workers.
2. Xác nhận giá trị ban đầu là 0.
3. Đặt watchpoint cho vùng nhớ chứa biến.
4. Tiếp tục.
5. Khi có thao tác ghi, debugger dừng tại code gây thay đổi.

Điều này đặc biệt hữu ích cho:
 
- Counter tăng bất thường.
- Pointer bị ghi đè.
- Flag chuyển trạng thái sai.
- Field của object bị sửa ngoài dự kiến.
- Buffer bị ghi vượt giới hạn.

### 13.1. Giới hạn của watchpoint

Hardware watchpoint thường có số slot hữu hạn và có ràng buộc về kích thước/alignment. Một biến có thể di chuyển do stack frame đổi, object relocation hoặc garbage collection; watchpoint trên địa chỉ cũ có thể không còn theo đúng logical variable.

Với dữ liệu được cấp phát lại hoặc di chuyển, cần đặt lại watchpoint theo địa chỉ hiện tại hoặc dùng công cụ runtime-aware.

## 14. Quan sát memory và pointer

Debugger có thể hiển thị memory tại địa chỉ hoặc object reference. Đây là cách kiểm tra:
 
- Buffer contents.
- Struct/object layout.
- Pointer target.
- Header/metadata.
- Stack và heap region.
- Memory corruption.
 
Một địa chỉ memory chỉ có ý nghĩa trong process và thời điểm cụ thể. Không nên giả định cùng một địa chỉ sẽ giữ cùng object qua lần chạy khác.

### 14.1. Pointer và lifetime

Trước khi dereference một pointer trong debugger, cần biết:
 
- Pointer có null không?
- Vùng nhớ còn được cấp phát không?
- Kích thước vùng hợp lệ là bao nhiêu?
- Thread khác có thể giải phóng hoặc thay thế không?
- Object có bị move bởi GC không?
- Debugger có đang đọc đúng process/address space không?

Đọc memory không hợp lệ có thể làm debugger báo lỗi hoặc trong một số tình huống làm thay đổi trạng thái target.

### 14.2. Memory view không phải object model

Raw memory cho thấy byte và layout vật lý. Object view có thể diễn giải các byte theo type metadata. Nếu type metadata sai hoặc binary version không khớp, debugger có thể hiển thị object sai dù raw memory đúng.

## 15. Registers và CPU state

Register là vùng lưu trữ nhỏ, tốc độ cao bên trong CPU. Khi debugger dừng ở instruction-level, có thể quan sát:
 
- General-purpose registers.
- Stack pointer.
- Frame/base pointer nếu kiến trúc sử dụng.
- Program counter/instruction pointer.
- Flags/status register.
- Floating-point hoặc vector registers.
 
Register giúp kiểm tra giá trị đang được machine code sử dụng, đặc biệt khi source variable đã bị tối ưu.

### 15.1. Register và source variable

Một source variable có thể:
 
- Nằm trong register.
- Chuyển từ register này sang register khác.
- Được lưu xuống stack.
- Được tính lại.
- Bị loại bỏ hoàn toàn.
 
Debug metadata mô tả mapping theo từng instruction range. Vì vậy, cùng một biến có thể có location khác nhau ở các vị trí thực thi khác nhau.

## 16. Quan sát thread và process state

Một process có thể chứa nhiều thread; mỗi thread có call stack và trạng thái riêng. Khi debugger dừng process, cần biết:
 
- Thread nào hit breakpoint.
- Các thread khác đang chạy hay đã bị suspend.
- Thread nào đang chờ lock.
- Thread nào đang chờ I/O.
- Worker nào đang xử lý request.
- Thread nào giữ resource hoặc lock liên quan.

Các trạng thái phổ biến:
 
- Running/runnable.
- Sleeping/waiting.
- Blocked on lock.
- Waiting for I/O.
- Suspended.
- Terminated.
 
Tên và cách biểu diễn phụ thuộc hệ điều hành/runtime.

### 16.1. All-stop và non-stop debugging

Trong **all-stop mode**, khi một thread hit breakpoint, debugger có thể dừng toàn bộ thread trong process. Điều này giúp quan sát state nhất quán hơn nhưng có thể làm thay đổi timing và tạo deadlock giả.

Trong **non-stop mode**, một số thread có thể tiếp tục chạy trong khi thread khác dừng. Cách này hữu ích cho hệ thống cần tiếp tục hoạt động, nhưng state có thể thay đổi trong lúc inspect.

Cần biết debugger đang dùng chế độ nào trước khi kết luận về concurrency.

### 16.2. Pause có thể làm thay đổi hành vi

Dừng một thread đang giữ lock có thể khiến thread khác chờ vô hạn trong lúc debug. Dừng toàn bộ process có thể làm timeout ở dependency hoặc client bên ngoài. Một race condition có thể biến mất khi pause làm timing thay đổi.

Đây là lý do logpoint, tracepoint, sampling profiler hoặc record/replay debugger đôi khi phù hợp hơn breakpoint thông thường.

## 17. Debugging bất đồng bộ và coroutine

Trong hệ thống async, một operation có thể bắt đầu trên thread này, suspend, rồi tiếp tục trên thread khác. Native call stack tại một thời điểm có thể không thể hiện toàn bộ logical call chain.

Runtime có thể lưu continuation hoặc coroutine state gồm:
 
- Program position tiếp theo.
- Local values cần giữ qua suspension.
- Awaited operation.
- Cancellation state.
- Parent task hoặc request context.

Debugger runtime-aware có thể hiển thị logical async stack, task tree hoặc coroutine state. Debugger chỉ hiểu native stack có thể không dựng được toàn bộ quan hệ này.

### 17.1. Step qua await hoặc yield

Khi stepping qua một điểm await/yield:
 
- Task có thể suspend.
- Một thread khác có thể thực hiện công việc.
- Completion callback có thể chạy sau.
- Continuation có thể được schedule vào worker khác.
- Breakpoint tiếp theo có thể hit ở thread khác.

Không nên giả định Step Over một async call sẽ luôn dừng ngay ở dòng kế tiếp theo thời gian thực. Nó có thể chỉ thực hiện phần khởi tạo và trả quyền điều khiển trước khi continuation tiếp tục.

### 17.2. Context propagation

Khi task chuyển thread hoặc queue, request ID và trace context có thể cần được truyền cùng task. Debugger có thể hiển thị task context riêng với thread-local state. Khi điều tra, nên kiểm tra cả task identity lẫn thread identity.

## 18. Exception, signal và runtime failure

Exception breakpoint giúp tìm nơi lỗi được tạo ra. Ngoài exception, debugger có thể dừng khi:
 
- Process nhận signal.
- Access violation hoặc memory fault.
- Assertion thất bại.
- Unhandled runtime error.
- Thread gặp termination bất thường.
- Runtime phát fatal event.

Khi dừng, cần kiểm tra:
 
- Exception/signal type.
- Faulting instruction hoặc source position.
- Call stack.
- Input và local values.
- Memory address liên quan.
- Thread gây lỗi.
- Exception đã được xử lý hay chưa.
 
Một exception có thể là control flow bình thường. Cần phân biệt exception được dùng cho luồng nghiệp vụ với exception không được xử lý hoặc làm hỏng invariants.

## 19. Debug symbols và source mapping

Debugger cần metadata để chuyển từ địa chỉ machine code sang tên function, source file, dòng và variable location.

Các thành phần thường gặp:
 
- Symbol names.
- Debug information.
- Source mapping.
- Build ID hoặc binary identity.
- Type metadata.
- Inline frame metadata.
- Line table và variable location ranges.

Nếu binary và symbol file không cùng build, debugger có thể hiển thị source line hoặc biến sai.

### 19.1. Source phải khớp binary

Cần xác nhận:
 
- Binary version.
- Build ID/hash.
- Compiler flags.
- Debug symbol version.
- Source revision.
- Module/dependency versions.

Chỉ mở source cùng tên file không bảo đảm đó là source đã tạo ra binary đang chạy.

### 19.2. Debug build và release build

Debug build thường giữ nhiều thông tin quan sát và ít tối ưu hơn. Release build có thể inline, reorder, eliminate variable hoặc thay đổi layout.

Debug build giúp điều tra logic; release-like build giúp tái hiện vấn đề gần môi trường thật. Một số lỗi chỉ xuất hiện khi optimization bật, nên cần debug symbols phù hợp với release build nếu có thể.

## 20. JIT code và runtime-generated code

Một runtime có thể tạo machine code trong lúc chạy. Khi đó debugger cần hỗ trợ:
 
- Đăng ký code range mới.
- Tạo symbol cho generated function.
- Ánh xạ generated code về source/bytecode.
- Theo dõi code version.
- Hiển thị inline frame.
- Xử lý code bị invalidated hoặc thu hồi.

Nếu debugger không hiểu JIT metadata, breakpoint source có thể không bind được hoặc stack chỉ hiển thị địa chỉ không có tên. Runtime integration và symbol registration giúp cải thiện khả năng quan sát.

### 20.1. Optimization ảnh hưởng stepping

Optimized code có thể:
 
- Gộp nhiều source statement.
- Reorder instruction.
- Inline function.
- Loại bỏ local variable.
- Chuyển control flow.
 
Vì vậy, stepping có thể nhảy qua dòng, quay lại dòng đã thấy hoặc hiển thị biến unavailable. Khi cần, hãy so sánh debug build và optimized build, đồng thời giữ đúng binary/symbol pair.

## 21. Quan sát resource và external state

Một lỗi runtime có thể xuất phát từ tài nguyên bên ngoài stack và biến local:
 
- File descriptor hoặc handle.
- Socket/connection state.
- Database transaction.
- Lock hoặc semaphore.
- Queue depth.
- Worker pool.
- Memory pool.
- Device context.
- Runtime configuration.
 
Debugger có thể không hiển thị mọi resource. Có thể cần kết hợp process inspection, runtime diagnostics, OS tools, metrics, logs và trace.

### 21.1. Không đọc trạng thái bên ngoài như một snapshot đồng nhất

Trong khi process dừng, database hoặc service khác vẫn có thể tiếp tục thay đổi. Một connection có thể timeout, lease có thể hết hạn và queue có thể nhận thêm message. State trong debugger không phải snapshot của toàn hệ thống phân tán.

Cần ghi timestamp và correlation ID, đồng thời đối chiếu telemetry từ dependency.

## 22. Quy trình gỡ lỗi với breakpoint và stepping

Một quy trình thực tế:

1. **Tái hiện:** xác định input, môi trường và bước gây lỗi.
2. **Đặt breakpoint:** chọn nơi state có thể được quan sát trước khi sai.
3. **Dừng và xác nhận:** kiểm tra process, thread, frame và input.
4. **Inspect:** xem arguments, local values, object, resource và invariants.
5. **Step:** dùng Into/Over/Out để theo dõi thay đổi.
6. **So sánh:** kiểm tra state trước/sau thao tác.
7. **Thu hẹp:** đặt conditional breakpoint hoặc watchpoint tại nơi giá trị thay đổi.
8. **Xác minh giả thuyết:** tái hiện với input khác hoặc một lần chạy sạch.
9. **Sửa và kiểm thử:** kiểm tra regression và side effect.
10. **Gỡ breakpoint tạm:** tránh để cấu hình debug vô tình ảnh hưởng lần chạy sau.

~~~mermaid
flowchart TD
    A["Tái hiện lỗi"] --> B["Đặt breakpoint"]
    B --> C["Dừng tại vị trí có ý nghĩa"]
    C --> D["Inspect stack và state"]
    D --> E["Step Into / Over / Out"]
    E --> F{"Tìm thấy điểm state sai?"}
    F -- "Chưa" --> D
    F -- "Rồi" --> G["Xác định nguyên nhân"]
    G --> H["Sửa và regression test"]
~~~

## 23. Ví dụ: tìm nơi một biến bị thay đổi sai

Giả sử active_workers có giá trị 4 nhưng tăng thành 9 trong khi giới hạn là 8.

Một cách điều tra:
 
1. Đặt breakpoint tại nơi khởi tạo hoặc nơi giá trị đang đúng.
2. Xác nhận địa chỉ/identity của biến nếu cần dùng data breakpoint.
3. Đặt watchpoint cho thao tác ghi.
4. Continue tới lần ghi tiếp theo.
5. Xem call stack và thread gây ghi.
6. Kiểm tra điều kiện admission và đồng bộ.
7. Xác định có hai thread cùng tăng counter mà không dùng atomic/lock hay không.
8. Kiểm thử lại với concurrency phù hợp.

Nếu biến là một field trong object được GC di chuyển, watchpoint trên raw address có thể mất hiệu lực; cần dùng runtime-aware data breakpoint hoặc instrument tại setter.

## 24. Ví dụ: điều tra một request đi vào nhánh sai

Giả sử request có mode=read nhưng chương trình lại thực hiện nhánh write.

Có thể:
 
- Đặt breakpoint trước điều kiện chọn mode.
- Kiểm tra raw input và parsed representation.
- Step Over qua parsing.
- So sánh mode trước và sau normalization.
- Step Into hàm chuyển đổi nếu giá trị thay đổi bất thường.
- Kiểm tra config hoặc default value được áp dụng.
- Dùng conditional breakpoint để chỉ dừng với request ID đang lỗi.

Cách này giúp phân biệt lỗi ở parsing, defaulting, config merge hay branch condition.

## 25. Debugging remote process

Debugger có thể attach tới process trên máy khác, container hoặc thiết bị. Remote debugging thường cần:
 
- Target process hoặc debug agent.
- Kết nối được bảo vệ.
- Binary và symbol đúng phiên bản.
- Source mapping đúng.
- Quyền attach phù hợp.
- Kiểm soát port và authentication.
 
Không nên expose debug endpoint công khai. Debugger có thể đọc memory, sửa state hoặc điều khiển process; quyền debug thường tương đương quyền rất nhạy cảm.

### 25.1. Attach vào process đang chạy

Attach có thể tạm dừng process trong lúc debugger kết nối và thu thập state. Điều này có thể gây timeout hoặc ảnh hưởng request đang xử lý. Nên cân nhắc thời điểm, phạm vi và tác động vận hành trước khi attach vào production.

### 25.2. Container và namespace

Trong container hoặc sandbox, debugger có thể cần quyền truy cập namespace, process ID và filesystem chứa binary/symbol. Process ID trong container có thể khác PID nhìn từ host. Cần xác định đúng target và không suy luận từ PID đơn lẻ.

## 26. Postmortem debugging: khi process đã kết thúc

Nếu process crash trước khi debugger attach, có thể dùng:
 
- Core dump.
- Crash dump.
- Minidump.
- Thread dump nếu runtime tạo được.
- Log và event trước crash.
- Trace đã được export.
- Binary, symbol và source revision tương ứng.

Dump lưu lại một phần trạng thái tại thời điểm lỗi. Nó giúp xem call stack, register và memory mà không cần process còn chạy.

### 26.1. Dump không chứa mọi thứ

Dump có thể không chứa:
 
- Toàn bộ memory.
- Dữ liệu ở process khác.
- Trạng thái database hoặc network peer.
- Log chưa flush.
- File đã bị xóa.
- Secret hoặc dữ liệu đã bị scrub.
 
Cần kết hợp dump với telemetry và thông tin deployment.

### 26.2. Dump cần bảo vệ như dữ liệu nhạy cảm

Memory dump có thể chứa token, credential, nội dung người dùng và dữ liệu nội bộ. Phải giới hạn quyền truy cập, truyền tải, lưu trữ và retention; chỉ chia sẻ với người có thẩm quyền.

## 27. Breakpoint có thể làm thay đổi hành vi

Breakpoint thường làm chậm hoặc tạm dừng thread/process. Điều này có thể:
 
- Làm timeout request.
- Thay đổi thứ tự scheduling.
- Khiến race condition biến mất.
- Làm lease hết hạn.
- Khiến watchdog restart process.
- Làm lock bị giữ lâu.
- Làm client retry.
 
Hiện tượng bug thay đổi khi quan sát đôi khi được gọi là **Heisenbug**: hành vi phụ thuộc timing hoặc cách quan sát.

### 27.1. Khi breakpoint không phù hợp

Cân nhắc:
 
- Logpoint/tracepoint.
- Runtime event hoặc tracing.
- Sampling profiler.
- Record/replay debugging.
- Snapshot hoặc dump.
- Instrumentation có điều kiện.
 
Các công cụ này có thể giảm pause nhưng vẫn có overhead và giới hạn riêng.

## 28. Đánh giá state mà không làm thay đổi nó

Khi inspect, cần ưu tiên thao tác đọc:
 
- Xem biến đã có.
- Xem call stack.
- Xem register và memory.
- Xem thread state.
- Xem resource count.
 
Hạn chế:
 
- Gọi function có side effect trong watch expression.
- Thay đổi biến để thử khi chưa ghi nhận state ban đầu.
- Resume một thread đang giữ lock khi chưa hiểu tác động.
- Thực hiện I/O hoặc network call từ debugger evaluation.
- Sửa memory trong production chỉ để quan sát.

Nếu cần sửa state để thử nghiệm, nên dùng môi trường tái hiện có kiểm soát và ghi rõ thay đổi nào do debugger thực hiện.

## 29. Breakpoint và stepping trong hệ thống nhiều process

Một request có thể đi qua nhiều process hoặc service. Breakpoint trong một process chỉ dừng process đó hoặc các thread theo chế độ debugger; các service khác có thể tiếp tục.

Điều này tạo ra các tình huống:
 
- Caller timeout trong lúc callee đang dừng.
- Queue tiếp tục nhận message.
- Lease hoặc lock phân tán hết hạn.
- Service khác retry.
- Một worker khác nhận cùng job.
 
Cần liên kết debugger với trace/request ID để hiểu operation xuyên process. Đôi khi trace và distributed breakpoint coordination phù hợp hơn việc dừng một process đơn lẻ.

## 30. Troubleshooting khi debugger không hoạt động như mong đợi

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Breakpoint không hit | Sai binary/source, code path không chạy, breakpoint chưa bind | Kiểm tra build ID, module và breakpoint status |
| Breakpoint hit ở dòng khác | Source mapping hoặc optimization | Xem disassembly và debug metadata |
| Biến hiển thị unavailable | Optimized out hoặc lifetime kết thúc | Dùng build có debug info hoặc inspect register/memory |
| Step Into không vào hàm | Không có symbol/source hoặc hàm đã inline | Kiểm tra symbol và machine code |
| Step Over dừng rất lâu | Call đang block hoặc chờ dependency | Xem thread state và call stack |
| Watchpoint không hit | Địa chỉ đổi, giới hạn hardware hoặc access không được hỗ trợ | Kiểm tra object lifetime, address và watchpoint scope |
| Biến đổi nhưng không rõ thread | Data race hoặc thread khác ghi | Inspect all thread stacks và synchronization |
| Bug biến mất khi debug | Timing-sensitive race/timeout | Dùng tracepoint, logging hoặc record/replay |
| Async stack thiếu frame | Runtime không expose continuation metadata | Dùng task/coroutine-aware debugger và trace |
| Symbol hiển thị sai | Symbol không khớp binary | Kiểm tra build ID/version |
| Attach bị từ chối | Thiếu quyền hoặc policy hệ điều hành | Xác minh identity và debug permission |
| Process treo sau breakpoint | Thread giữ lock hoặc timeout bên ngoài | Kiểm tra thread state, lock owner và watchdog |

## 31. Những ngộ nhận thường gặp

**“Breakpoint luôn dừng đúng tại dòng được chọn.”** Không. Source line phải được ánh xạ tới instruction; compiler có thể gộp, inline hoặc loại bỏ code.

**“Step Into luôn đi vào hàm kế tiếp.”** Không. Hàm có thể đã inline, không có symbol hoặc được runtime xử lý đặc biệt.

**“Step Over nghĩa là function call không được thực hiện.”** Không. Call vẫn chạy; debugger chỉ không dừng bên trong call đó theo chế độ source stepping.

**“Step Out luôn quay lại caller bình thường.”** Không. Exception, long jump hoặc process termination có thể làm stack unwind theo đường khác.

**“Watch window tự động dừng khi biến thay đổi.”** Không. Watch expression thường chỉ hiển thị giá trị khi debugger cập nhật; muốn dừng khi ghi cần data breakpoint/watchpoint.

**“Chọn frame khác nghĩa là quay lại thời điểm đó.”** Không. Nó chỉ đổi context được hiển thị; chương trình vẫn đang dừng tại vị trí hiện tại của thread.

**“Mọi local variable đều có thể xem trong debugger.”** Không. Optimization, lifetime và thiếu debug metadata có thể khiến biến unavailable.

**“Dừng một thread không ảnh hưởng thread khác.”** Không nhất thiết. Debugger có thể dùng all-stop mode hoặc việc dừng thread giữ lock có thể làm thread khác bị block.

**“Breakpoint không làm thay đổi kết quả.”** Không. Pause có thể thay đổi timing, timeout và scheduling, đặc biệt với concurrency.

**“Raw memory luôn cho biết object hợp lệ.”** Không. Cần biết lifetime, layout, GC movement và process/address space.

**“Debug build tái hiện chính xác release build.”** Không. Optimization và layout khác nhau có thể làm lỗi xuất hiện hoặc biến mất.

**“Attach vào production chỉ là thao tác đọc.”** Không. Debugger có thể dừng, điều khiển hoặc sửa process; quyền và tác động cần được kiểm soát.

## 32. Câu hỏi tự kiểm tra

**Tình huống 1.** Một function chỉ gây lỗi với request ID cụ thể. Làm thế nào tránh dừng ở mọi request?

Dùng conditional breakpoint theo request ID hoặc điều kiện input tương ứng, bảo đảm biểu thức không có side effect.

**Tình huống 2.** Bạn muốn biết hàm dependency trả về gì nhưng không cần xem code bên trong. Nên dùng chế độ nào?

Step Over để thực hiện call rồi dừng ở vị trí tiếp theo trong frame hiện tại; sau đó inspect return value và state.

**Tình huống 3.** Một biến đúng lúc khởi tạo nhưng bị ghi sai ở nơi chưa biết. Công cụ nào phù hợp?

Data breakpoint/watchpoint nếu biến có địa chỉ và nền tảng hỗ trợ; nếu không, instrument setter hoặc các điểm ghi để thu hẹp.

**Tình huống 4.** Debugger báo một local variable đã optimized out. Điều đó có chứng minh biến chưa từng tồn tại không?

Không. Compiler có thể đã loại bỏ storage riêng, giữ giá trị trong register, gộp hoặc tính lại. Cần xem debug metadata và machine code.

**Tình huống 5.** Khi dừng tại breakpoint, các thread khác đều dừng và một lock không được nhả. Có thể đang dùng chế độ nào?

Có thể debugger dùng all-stop mode; thread giữ lock bị suspend nên thread khác không thể tiến triển. Cần kiểm tra thread state và chế độ debug.

**Tình huống 6.** Step Over một lời gọi async và debugger dừng ở dòng kế tiếp, nhưng công việc chưa hoàn tất. Vì sao?

Lời gọi có thể chỉ khởi tạo task rồi suspend tại await/yield. Continuation sẽ chạy sau khi dependency hoàn tất, có thể trên thread khác.

**Tình huống 7.** Breakpoint không hit dù source có dòng đó. Cần kiểm tra gì?

Xác nhận code path được chạy, binary và symbol đúng build, breakpoint đã bind, source mapping và optimization có làm dòng đó không có instruction hay không.

**Tình huống 8.** Bug chỉ xuất hiện khi không bật debugger. Nên làm gì?

Nghi ngờ lỗi phụ thuộc timing như race hoặc timeout. Dùng logpoint, tracing, sampling hoặc record/replay để quan sát với ít tác động pause hơn.

## Tổng kết

Breakpoint giúp dừng chương trình tại một vị trí hoặc điều kiện có ý nghĩa; stepping điều khiển việc tiếp tục bằng Step Into, Step Over, Step Out hoặc instruction stepping; state inspection cho biết call stack, frame, biến, memory, register, thread và resource tại thời điểm quan sát. Conditional breakpoint, hit count, watchpoint và exception breakpoint giúp thu hẹp phạm vi điều tra khi lỗi chỉ xuất hiện trong một trường hợp cụ thể.

Kết quả quan sát phải được diễn giải theo compiler, debug symbols, runtime và concurrency model. Optimization có thể làm source stepping và variable inspection không trực quan; async execution có thể tách logical task khỏi native thread; breakpoint có thể thay đổi timing và tạo hoặc che khuất race condition. **Gỡ lỗi hiệu quả là dừng đúng điểm, hiểu đúng trạng thái và tiến từng bước có chủ đích, đồng thời luôn tính tới tác động mà chính hoạt động quan sát tạo ra.**

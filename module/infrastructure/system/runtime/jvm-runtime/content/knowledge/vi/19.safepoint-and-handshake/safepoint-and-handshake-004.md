# Safepoint polling trong mã thông dịch và mã đã biên dịch

JVM cần đưa các luồng Java đến những trạng thái mà runtime có thể kiểm tra và thao tác an toàn. Ví dụ, một số pha garbage collection, deoptimization, class redefinition hoặc thao tác quản lý runtime cần biết chính xác luồng đang thực thi ở đâu và những tham chiếu object nào còn sống. Cơ chế phối hợp để các luồng đạt trạng thái đó được gọi là **safepoint**.

Safepoint không có nghĩa JVM dừng luồng tại một instruction bất kỳ. Runtime và compiler xác định những điểm kiểm tra mà tại đó trạng thái của luồng có thể được mô tả đầy đủ. **Safepoint polling** là cách luồng kiểm tra xem JVM có đang yêu cầu nó tham gia safepoint hay không.

Cách polling phụ thuộc đường thực thi:

- **Interpreter:** đường dispatch bytecode có các điểm kiểm tra trạng thái safepoint; interpreter có thể chuyển luồng sang runtime để tham gia rendezvous.
- **Compiled code:** compiler chèn các poll tại những vị trí an toàn, đặc biệt là backedge của vòng lặp và các điểm chuyển tiếp phù hợp. Mã máy kiểm tra trạng thái poll trước khi tiếp tục.

Điểm cốt lõi là interpreter và mã đã biên dịch đều phải hợp tác với runtime. Chúng có cách biểu diễn frame và cách kiểm tra khác nhau, nhưng cùng phục vụ mục tiêu để JVM biết luồng đang ở trạng thái có thể dừng an toàn.

## 1. Safepoint giải quyết vấn đề gì?

Một luồng Java có thể đang thực thi bytecode, chạy mã máy JIT, chờ monitor, thực hiện I/O hoặc gọi native method. JVM không thể tùy ý dừng luồng ở bất kỳ vị trí nào rồi giả định trạng thái stack và object reference đều có thể được diễn giải chính xác.

Ở một số hoạt động runtime, JVM cần:

- Xác định stack frame và program counter của các luồng.
- Xác định vị trí các object reference trong stack, register và frame.
- Đảm bảo không có luồng Java tiếp tục thay đổi cấu trúc heap trong pha cần trạng thái nhất quán.
- Thực hiện công việc VM cần phối hợp toàn bộ hoặc một nhóm luồng.

Safepoint là một trạng thái phối hợp mà tại đó các luồng Java liên quan đã dừng ở những vị trí được JVM công nhận là an toàn, hoặc đang ở trạng thái runtime mà JVM có thể xử lý theo quy tắc tương ứng.

Ví dụ điển hình là một số pha stop-the-world của GC. Khi cần quét và cập nhật object references, collector cần một góc nhìn nhất quán về các root và heap. JVM yêu cầu các Java thread đi đến safepoint, sau đó thực hiện pha công việc cần dừng ứng dụng.

### 1.1. Safepoint không phải lúc nào cũng là GC

Safepoint có thể được dùng cho nhiều hoạt động runtime:

| Hoạt động | Vì sao có thể cần safepoint |
|---|---|
| Stop-the-world GC phase | Cần trạng thái heap và root nhất quán |
| Deoptimization | Cần chuyển frame đang chạy sang biểu diễn interpreter hoặc tier thấp hơn |
| Một số thao tác class redefinition/retransformation | Cần phối hợp trạng thái thực thi của các luồng |
| Một số thao tác VM operation | Cần thực hiện thay đổi runtime trong trạng thái được kiểm soát |
| Một số thao tác kiểm tra hoặc quản trị JVM | Cần snapshot hoặc trạng thái đồng bộ theo yêu cầu của thao tác |

Không phải mọi GC phase đều dừng toàn bộ ứng dụng, và không phải mọi thao tác runtime đều yêu cầu một global safepoint. Chi tiết phụ thuộc collector, JDK và loại VM operation.

## 2. Safepoint polling là gì?

**Safepoint poll** là điểm mà luồng kiểm tra xem có yêu cầu safepoint đang chờ hay không. Nếu không có yêu cầu, luồng tiếp tục thực thi. Nếu có yêu cầu, luồng đi vào đường xử lý của JVM, cập nhật trạng thái thread và chờ hoặc phối hợp theo protocol.

~~~mermaid
flowchart TD
    A["Thread đang thực thi Java"] --> B["Đến safepoint poll"]
    B --> C{"Có yêu cầu safepoint?"}
    C -- "Không" --> D["Tiếp tục bytecode / mã máy"]
    D --> B
    C -- "Có" --> E["Chuyển vào runtime safepoint path"]
    E --> F["Công bố trạng thái và root information"]
    F --> G["Chờ VM operation hoàn tất"]
    G --> H["Tiếp tục thực thi Java"]
~~~

Poll không phải một lần gọi API mà lập trình viên phải tự chèn vào mọi vòng lặp. JVM và compiler quản lý các điểm poll theo implementation. Ứng dụng Java thông thường không cần gọi một phương thức “check safepoint” trong source.

### 2.1. Polling cần rẻ khi không có yêu cầu

Safepoint poll thường xảy ra nhiều lần trong chương trình, đặc biệt ở loop hot. Nếu mỗi lần poll đều phải gọi một hàm runtime nặng, chi phí sẽ ảnh hưởng đáng kể đến throughput.

Do đó, đường fast path được thiết kế để kiểm tra nhanh khi không có safepoint request. Khi có request, luồng mới đi vào slow path để phối hợp với VM.

Chi tiết instruction, memory load, branch, trap hoặc polling state phụ thuộc JVM implementation và kiến trúc CPU. Điều cần hiểu ở mức JMM/runtime là poll kiểm tra yêu cầu tại một vị trí an toàn, không phải mỗi poll đều dẫn đến việc dừng luồng.

## 3. Polling trong mã thông dịch (interpreter)

Interpreter thực thi bytecode bằng một vòng dispatch: đọc opcode, xử lý opcode, rồi chuyển sang bytecode tiếp theo hoặc nhảy đến vị trí khác.

Đường dispatch của interpreter có thể kiểm tra trạng thái safepoint tại các điểm kiểm tra do JVM định nghĩa. Khi có yêu cầu, interpreter chuyển qua runtime path để thread tham gia safepoint. Do interpreter đã quản lý frame và trạng thái bytecode, JVM có thể xác định vị trí thực thi và các local/reference slot theo metadata của interpreter.

~~~mermaid
flowchart TD
    A["Interpreter dispatch"] --> B["Đọc và xử lý bytecode"]
    B --> C["Dispatch tới bytecode tiếp theo"]
    C --> D{"Safepoint state cần xử lý?"}
    D -- "Không" --> A
    D -- "Có" --> E["Interpreter safepoint check"]
    E --> F["Runtime cập nhật trạng thái thread"]
    F --> G["Đợi VM operation nếu cần"]
    G --> A
~~~

Sơ đồ mô tả ý tưởng, không phải mô tả chính xác từng template hoặc instruction của mọi interpreter. Vị trí và tần suất kiểm tra phụ thuộc JVM, phiên bản và implementation.

### 3.1. Vì sao interpreter có thể tham gia safepoint?

Interpreter kiểm soát việc chuyển từ bytecode này sang bytecode khác. Runtime có thể sử dụng các điểm dispatch/transition để kiểm tra request mà không cần phân tích mã máy tối ưu hóa như với compiled code.

Khi thread tham gia safepoint, JVM cần biết:

- Bytecode index hoặc vị trí thực thi hiện tại.
- Frame và local variables đang hoạt động.
- Các slot nào chứa object references.
- Operand stack và trạng thái cần thiết để tiếp tục sau safepoint.

Interpreter có metadata frame theo mô hình JVM nên việc mô tả trạng thái có thể dựa trên cấu trúc frame và thông tin bytecode.

### 3.2. Một vòng lặp interpreter dài

Ví dụ:

~~~java
static long sum(int[] values) {
    long total = 0;
    for (int value : values) {
        total += value;
    }
    return total;
}
~~~

Khi method chưa được biên dịch, interpreter thực thi bytecode của loop. Các điểm dispatch cho phép runtime kiểm tra safepoint request trong quá trình xử lý. Nếu GC hoặc VM operation yêu cầu safepoint, thread có cơ hội tham gia trong đường thực thi interpreter.

Khi method trở nên hot và được biên dịch, đường kiểm tra sẽ do compiled code và compiler-generated poll sites đảm nhiệm.

## 4. Polling trong mã đã biên dịch (compiled code)

JIT compiler chuyển bytecode thành mã máy. Mã máy chạy trực tiếp trên CPU nên không còn đi qua vòng dispatch bytecode của interpreter. Vì vậy, compiler phải đảm bảo compiled code cũng có các điểm mà thread có thể kiểm tra safepoint request.

HotSpot thường đặt safepoint polls tại những vị trí được xác định là an toàn. Một vị trí quan trọng là **loop backedge** — nhánh quay về đầu vòng lặp. Ngoài ra, compiler và runtime có thể sử dụng các điểm kiểm tra ở method entry, return hoặc các transition/call site phù hợp tùy loại code và phiên bản.

Không nên giả định mọi method đều có cùng một tập poll sites hoặc poll xuất hiện sau mỗi N instruction. Compiler chọn vị trí dựa trên cấu trúc control flow, yêu cầu runtime và khả năng mô tả trạng thái tại điểm đó.

~~~mermaid
flowchart TD
    A["Compiled method entry"] --> B["Mã máy thực thi"]
    B --> C{"Đến safepoint poll site?"}
    C -- "Không" --> B
    C -- "Có" --> D["Đọc polling state"]
    D --> E{"Có request?"}
    E -- "Không" --> B
    E -- "Có" --> F["Safepoint slow path"]
    F --> G["Công bố compiled frame state"]
    G --> H["Chờ VM operation"]
    H --> B
~~~

### 4.1. Loop backedge là điểm poll quan trọng

Một method có thể được gọi một lần nhưng vòng lặp chạy rất lâu:

~~~java
static long calculate(long limit) {
    long result = 0;
    for (long i = 0; i < limit; i++) {
        result += transform(i);
    }
    return result;
}
~~~

Khi JIT biên dịch method, compiler cần bảo đảm vòng lặp dài không khiến thread tránh safepoint vô hạn. Poll ở loop backedge cho phép thread kiểm tra request mỗi khi control flow quay lại vòng lặp.

Đây cũng là lý do một loop nóng có thể được OSR (On-Stack Replacement) và tiếp tục chạy bằng compiled code nhưng vẫn phải có safepoint poll. OSR không loại bỏ nghĩa vụ hợp tác với safepoint.

### 4.2. Không phải mỗi iteration đều có cùng chi phí cố định

Poll ở backedge không đồng nghĩa một lời gọi Java method hoặc một syscall được thực hiện mỗi vòng. Trong fast path, poll thường là một thao tác kiểm tra rất nhỏ. Khi không có request, thread tiếp tục chạy. Khi có request, slow path mới thực hiện công việc đồng bộ.

Chi phí poll thực tế phụ thuộc:

- Số lượng poll sites và tần suất đi qua chúng.
- Cách JVM hiện thực polling trên CPU.
- Branch prediction và cache behavior.
- Mức tối ưu hóa của compiler.
- Workload có thường xuyên yêu cầu safepoint hay không.

Không nên suy luận overhead chỉ từ số vòng lặp trong source; hãy đo bằng benchmark và profiler trong môi trường mục tiêu.

## 5. Polling page và cơ chế kiểm tra của HotSpot

Một cách hiện thực phổ biến trong HotSpot là dùng **polling page** hoặc polling state mà compiled code có thể kiểm tra bằng thao tác load tại poll site.

Ở mức khái niệm:

1. Khi không có safepoint request, poll site đọc một vùng nhớ ở trạng thái bình thường và tiếp tục.
2. Khi VM yêu cầu safepoint, runtime thay đổi trạng thái poll để các thread sẽ nhận biết request khi tới poll.
3. Trên các cấu hình dùng protected polling page, VM có thể thay đổi quyền truy cập trang để một lần load tại poll site gây page fault có kiểm soát.
4. Trap/handler chuyển thread sang safepoint slow path.
5. Sau khi VM operation hoàn tất, trạng thái poll được khôi phục và thread tiếp tục.

~~~mermaid
flowchart TD
    A["Compiled code thực hiện poll load"] --> B{"Polling page/state bình thường?"}
    B -- "Có" --> C["Tiếp tục mã máy"]
    B -- "Không / page được bảo vệ" --> D["Trap hoặc poll slow path"]
    D --> E["Thread tham gia safepoint"]
    E --> F["VM operation hoàn tất"]
    F --> G["Khôi phục trạng thái poll"]
    G --> C
~~~

Đây là mô hình minh họa cho polling-page mechanism. Các bản HotSpot và kiến trúc khác nhau có thể dùng cách kiểm tra hoặc địa chỉ polling khác nhau; không nên giả định một implementation duy nhất cho mọi JVM.

### 5.1. Vì sao dùng polling page?

Polling page cho phép fast path trong mã máy tương đối nhỏ. Khi không có safepoint request, load/check có thể tiếp tục nhanh. Khi có request, VM có thể làm cho poll phát hiện trạng thái cần xử lý thông qua cơ chế bộ nhớ hoặc trap.

Lợi ích của thiết kế này là không cần chèn một lời gọi runtime nặng vào mỗi poll. Cái giá là JVM phải quản lý trạng thái trang, handler và các quy tắc chuyển trạng thái thread phù hợp với OS/CPU.

### 5.2. Polling page không phải vùng heap

Polling page là chi tiết runtime/OS phục vụ cơ chế kiểm tra. Nó không phải object Java, không thuộc object graph của ứng dụng và không được tính như một object trong heap dump.

Khi phân tích heap, không tìm polling page như một object giữ reference. Khi phân tích safepoint, hãy xem log và runtime event thay vì suy luận từ heap histogram.

## 6. Stack map và khả năng dừng an toàn trong compiled code

Một compiled method có thể giữ object reference trong register, stack slot hoặc vị trí đã được compiler tối ưu. Để GC và runtime thao tác an toàn, JVM cần biết tại safepoint:

- Program counter đang ở vị trí nào trong compiled method.
- Register/stack slot nào đang chứa object reference.
- Frame nào đang hoạt động và quan hệ caller/callee.
- Có thể deoptimize frame về interpreter state như thế nào nếu cần.

Compiler tạo metadata như **oop map** và thông tin debug/deoptimization tương ứng với các safepoint. Oop map cho biết vị trí object reference mà GC cần xem xét tại điểm cụ thể.

Điều này giải thích vì sao compiler không thể đặt poll ở một vị trí tùy ý giữa mọi machine instruction. Poll site phải tương thích với metadata và khả năng mô tả frame.

### 6.1. Interpreter frame và compiled frame

| Khía cạnh | Interpreter | Compiled code |
|---|---|---|
| Đơn vị thực thi | Bytecode dispatch | Machine instruction |
| Trạng thái frame | Interpreter frame và bytecode state | Compiled frame, register/stack state |
| Mô tả reference | Local/operand slots và metadata interpreter | Oop maps tại safepoint |
| Polling | Các điểm kiểm tra của interpreter dispatch/transition | Compiler-generated poll sites |
| Chuyển trạng thái | Đi qua interpreter/runtime path | Có thể đi vào poll slow path; đôi khi cần deoptimization |

Hai đường thực thi có biểu diễn khác nhau, nhưng đều phải cung cấp đủ thông tin để runtime xử lý stack và object references.

## 7. Safepoint poll và thread state

Khi VM yêu cầu global safepoint, các Java thread cần đạt trạng thái được runtime chấp nhận. Một thread đang chạy interpreted hoặc compiled Java code có thể kiểm tra request tại poll site rồi tham gia.

Các thread đang ở trạng thái khác có quy tắc riêng:

- Thread đang chờ monitor hoặc park có thể đã không thực thi Java code và được runtime xử lý theo trạng thái tương ứng.
- Thread đang ở native code có thể được xem là safe đối với một số VM operation nếu runtime có thể xử lý root và transition đúng cách.
- Khi thread chuyển từ native trở lại Java, nó phải tuân theo kiểm tra/transition cần thiết trước khi tiếp tục chạy Java code.
- Một số vùng JNI critical hoặc native operation đặc biệt có thể hạn chế khả năng dừng và ảnh hưởng thời gian đạt safepoint.

Không nên kết luận mọi thread đều phải chạy đến cùng một poll instruction. Safepoint synchronization tính đến thread state và protocol của JVM.

## 8. Safepoint polling khác với thread-local handshake

Safepoint và handshake có liên quan nhưng không đồng nghĩa:

- **Global safepoint:** JVM phối hợp các Java thread liên quan để cùng đạt trạng thái an toàn cho một VM operation cần phạm vi toàn cục.
- **Thread-local handshake:** JVM yêu cầu một thao tác trên một thread cụ thể mà không nhất thiết dừng tất cả Java thread.

Thread-local handshake có thể tận dụng các cơ chế polling/transition của thread để thực hiện thao tác khi thread tới điểm thích hợp. Điều này giúp một số công việc runtime tránh phải yêu cầu global safepoint.

| Đặc điểm | Global safepoint | Thread-local handshake |
|---|---|---|
| Phạm vi | Nhiều hoặc toàn bộ Java thread liên quan | Một thread mục tiêu |
| Mục tiêu | VM operation cần trạng thái đồng bộ rộng | Thao tác runtime chỉ cần phối hợp với thread cụ thể |
| Tác động ứng dụng | Có thể tạo pause toàn ứng dụng | Thường tránh pause toàn cục, nhưng thread mục tiêu vẫn cần phối hợp |
| Cơ chế tham gia | Các thread đến safepoint hoặc trạng thái được chấp nhận | Thread mục tiêu xử lý handshake ở poll/transition phù hợp |

Không phải mọi handshake đều yêu cầu cùng cách polling với global safepoint; chi tiết phụ thuộc HotSpot và JDK. Cần đọc đúng loại event/log thay vì gọi mọi lần thread dừng là “Stop-The-World”.

## 9. Điều gì xảy ra khi safepoint được yêu cầu?

Một chu kỳ global safepoint có thể được mô tả theo các bước:

1. VM thread hoặc runtime khởi tạo VM operation yêu cầu safepoint.
2. Runtime phát tín hiệu/request thông qua cơ chế safepoint.
3. Các Java thread đang chạy tiếp tục đến poll site hoặc transition phù hợp.
4. Mỗi thread xử lý request, công bố trạng thái và chờ.
5. Khi các thread cần thiết đã an toàn, VM operation thực hiện công việc.
6. VM kết thúc safepoint và giải phóng các thread.
7. Các thread tiếp tục thực thi Java.

~~~mermaid
sequenceDiagram
    participant VM as VM thread
    participant T1 as Java thread 1
    participant T2 as Java thread 2
    participant T3 as Java thread 3
    VM->>T1: Yêu cầu safepoint
    VM->>T2: Yêu cầu safepoint
    VM->>T3: Yêu cầu safepoint
    T1->>T1: Đến poll site, tham gia
    T2->>T2: Đến poll site, tham gia
    T3->>T3: Đến transition/state an toàn
    Note over VM,T3: VM chờ các thread cần thiết
    VM->>VM: Thực hiện VM operation
    VM-->>T1: Kết thúc safepoint
    VM-->>T2: Kết thúc safepoint
    VM-->>T3: Kết thúc safepoint
~~~

Sơ đồ không biểu diễn thời gian thực tế hoặc thứ tự cố định giữa các thread. Một thread có thể đến safepoint nhanh, thread khác mất nhiều thời gian hơn.

## 10. Safepoint latency và thời gian dừng ứng dụng

Khi đọc GC/safepoint log, cần phân biệt:

- **Time to safepoint (TTSP):** thời gian từ khi yêu cầu safepoint bắt đầu đến khi các thread cần thiết đã đạt trạng thái an toàn.
- **Time at safepoint:** khoảng thời gian VM giữ các thread ở safepoint để thực hiện operation và các công việc liên quan.
- **Total pause:** khoảng thời gian ứng dụng bị dừng hoặc bị ảnh hưởng theo cách được log ghi nhận; định nghĩa cụ thể tùy log/operation.

Nếu TTSP cao, vấn đề có thể nằm ở một hoặc vài thread mất nhiều thời gian để đến poll hoặc chuyển sang trạng thái an toàn. Nếu time-at-safepoint cao, công việc thực hiện khi đã dừng có thể là phần chiếm thời gian.

Ví dụ:

~~~text
Safepoint "Cleanup" 120.0 ms
  Reaching safepoint: 95.0 ms
  At safepoint:       25.0 ms
~~~

Đây là log minh họa, không phải output chuẩn cố định. Trong ví dụ, phần lớn thời gian nằm ở giai đoạn chờ các thread đạt safepoint. Chỉ tối ưu công việc GC bên trong safepoint sẽ không xử lý được nguyên nhân TTSP cao.

### 10.1. Poll site dày hay thưa ảnh hưởng thế nào?

Nếu một loop có poll ở backedge, thread có thể kiểm tra request theo nhịp vòng lặp. Một đoạn code dài không có poll site tương ứng có thể làm thời gian phản hồi request phụ thuộc vào điểm kiểm tra tiếp theo hoặc transition runtime.

Tuy nhiên, không thể nhìn source và đếm số dòng để suy ra TTSP. JIT có thể unroll loop, vectorize, inline method hoặc tạo control flow khác. Compiler phải bảo đảm các poll và metadata cần thiết theo quy tắc JVM implementation.

### 10.2. Poll overhead và safepoint pause là hai thứ khác nhau

- Poll overhead là chi phí fast path phát sinh khi thread kiểm tra request nhưng không cần dừng.
- Safepoint synchronization time là thời gian VM chờ các thread đến trạng thái an toàn.
- Time-at-safepoint là thời gian VM operation thực hiện khi ứng dụng đã ở safepoint.

Một ứng dụng có nhiều poll sites không đồng nghĩa có nhiều pause. Khi không có request, poll thường chỉ thực hiện fast-path check.

## 11. Vòng lặp dài, native code và các trường hợp cần chú ý

### 11.1. Vòng lặp Java chạy lâu

Compiled loop dài thường có safepoint poll tại backedge để không giữ thread trong Java code vô hạn mà không kiểm tra request. Nếu loop có nhiều nhánh hoặc được tối ưu phức tạp, vị trí poll cụ thể do compiler quyết định.

Không nên tự thêm `Thread.sleep()` hoặc `yield()` chỉ để “cho GC cơ hội chạy”. Những API đó không thay thế safepoint polling và có thể làm thay đổi semantics/hiệu năng của ứng dụng.

### 11.2. Native method chạy lâu

Khi Java thread thực thi native method, runtime cần biết thread đang ở native state và quản lý JNI references theo quy tắc. Một native call thông thường không nhất thiết ngăn global safepoint, nhưng các tình huống như JNI critical section hoặc native code không tuân thủ protocol có thể gây trì hoãn hoặc giới hạn một số hoạt động.

Nếu native code chạy rất lâu, cần xem JNI transition, critical region và cách thư viện native quản lý thread. Safepoint poll trong compiled Java code không thể tự chèn vào vòng lặp C/C++ tùy ý.

### 11.3. JNI critical section

Các API như `GetPrimitiveArrayCritical` có thể yêu cầu vùng critical trong đó JVM bị hạn chế một số hoạt động liên quan đến di chuyển hoặc truy cập array. Giữ critical section quá lâu có thể ảnh hưởng GC hoặc runtime coordination. Hãy release đúng cách và giữ vùng critical ngắn theo hợp đồng JNI.

## 12. Quan sát safepoint bằng unified logging

Trên HotSpot hỗ trợ unified logging, có thể bật log safepoint:

~~~bash
java -Xlog:safepoint=info -jar app.jar
~~~

Muốn xem chi tiết hơn, có thể thử mức debug trên JDK hỗ trợ:

~~~bash
java -Xlog:safepoint*=debug -jar app.jar
~~~

Tag và mức log cụ thể có thể khác theo phiên bản. Xem trợ giúp của JVM:

~~~bash
java -Xlog:help
~~~

Để ghi log GC kèm thời gian và safepoint:

~~~bash
java -Xlog:gc*,safepoint:file=gc-safepoint.log:time,uptime,level,tags -jar app.jar
~~~

Khi phân tích:

1. Tìm thời điểm VM bắt đầu yêu cầu safepoint.
2. Đọc thời gian reaching/synchronization để biết thread rendezvous mất bao lâu.
3. Đọc time-at-safepoint để biết VM operation chiếm bao lâu.
4. Tương quan với GC phase, allocation spike, deoptimization hoặc hoạt động runtime khác.
5. So sánh nhiều lần xảy ra, không kết luận từ một event đơn lẻ.

Format log có thể khác giữa các JDK. Không parse cứng một regex nếu chưa xác định phiên bản runtime và format thực tế.

## 13. Dùng JFR để phân tích pause và thread behavior

Java Flight Recorder có thể ghi sự kiện liên quan safepoint, GC, thread, compilation và runtime. Tên event và mức chi tiết phụ thuộc JDK và recording configuration.

Bắt recording bằng jcmd:

~~~bash
jcmd <pid> JFR.start name=safepoint-observation settings=profile duration=120s filename=safepoint.jfr
~~~

Sau đó xem summary:

~~~bash
jfr summary safepoint.jfr
~~~

Mở file trong Java Mission Control để tương quan:

- Safepoint begin/end hoặc state synchronization events nếu recording có.
- GC pause và GC phases.
- Thread execution sample và thread state.
- Monitor contention hoặc thread park.
- Compilation và deoptimization activity.

JFR có thể giúp xác định thời điểm và tương quan, nhưng không phải lúc nào cũng ghi từng poll instruction hoặc từng lần poll fast path. Để xem poll placement trong compiled code cần công cụ compiler/JIT phù hợp.

## 14. Thread dump giúp gì khi safepoint chậm?

Thread dump là snapshot stack của các thread tại thời điểm lấy. Nó không hiển thị đầy đủ mọi poll site và không trực tiếp chứng minh một thread đang “kẹt tại safepoint poll”, nhưng có thể giúp xác định:

- Thread đang chạy Java code dài.
- Thread đang ở native method.
- Thread đang BLOCKED, WAITING hoặc TIMED_WAITING.
- Stack trace của worker đang xử lý một tác vụ bất thường.
- Thread pool có nhiều worker bị chặn cùng một dependency.

Lấy thread dump trên HotSpot:

~~~bash
jcmd <pid> Thread.print
~~~

Hoặc:

~~~bash
jstack <pid>
~~~

Nếu TTSP cao, hãy thu thập nhiều thread dump trong lúc vấn đề xảy ra và đối chiếu với safepoint log/JFR. Một dump đơn lẻ có thể bỏ lỡ thread đã đến poll ngay sau thời điểm chụp.

## 15. Kiểm tra hoạt động runtime bằng jcmd

Một số lệnh hữu ích:

~~~bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> Thread.print
~~~

Để xem lệnh được JVM cụ thể hỗ trợ:

~~~bash
jcmd <pid> help
~~~

`jcmd` không cung cấp một lệnh phổ quát để liệt kê mọi poll site trong compiled code. Nó giúp lấy trạng thái và log liên quan; phân tích poll placement cần compiler log, disassembly hoặc công cụ chuyên biệt.

## 16. Thí nghiệm: interpreter và compiled loop

Có thể quan sát sự khác nhau giữa interpreter và compiled code trong một môi trường thử nghiệm:

~~~java
public class SafepointLoopDemo {
    static volatile long sink;

    static long work(long limit) {
        long result = 0;
        for (long i = 0; i < limit; i++) {
            result += (i * 31) ^ (i >>> 2);
        }
        return result;
    }

    public static void main(String[] args) {
        long result = work(1_000_000_000L);
        sink = result;
        System.out.println(sink);
    }
}
~~~

Thí nghiệm có thể chạy trong hai cấu hình:

- Interpreter-only hoặc giới hạn JIT trong process thử nghiệm.
- Cấu hình HotSpot mặc định với tiered compilation.

Ví dụ một tùy chọn chẩn đoán:

~~~bash
java -Xint SafepointLoopDemo
~~~

`-Xint` yêu cầu chế độ interpreter trên HotSpot, nhưng thay đổi lớn hiệu năng và không đại diện cho production. Không so sánh thời gian tuyệt đối giữa hai chế độ rồi kết luận overhead polling; mục tiêu là quan sát đường thực thi và log.

Để quan sát compilation:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation SafepointLoopDemo
~~~

Để quan sát safepoint:

~~~bash
java -Xlog:safepoint=debug SafepointLoopDemo
~~~

Kết quả phụ thuộc JDK, thời lượng loop, CPU và chính sách compilation. Có thể cần một workload đủ dài để method trở nên hot. Thí nghiệm này minh họa interpreter/compiled execution và log; nó không trực tiếp đo số poll instruction chính xác.

## 17. Đọc safepoint log: ví dụ diễn giải

Giả sử log giả định:

~~~text
[info][safepoint] Safepoint "G1CollectFull", Reaching safepoint: 18.4 ms, At safepoint: 42.7 ms
~~~

Cách đọc:

- VM yêu cầu một safepoint cho operation có tên được log.
- Reaching safepoint mất 18,4 ms: thời gian rendezvous của các thread.
- At safepoint mất 42,7 ms: thời gian operation/công việc liên quan trong khoảng dừng.

Nếu reaching time tăng cao ở một số lần, hãy tìm thread đến safepoint muộn hoặc transition/native path bất thường. Nếu at-safepoint time cao, phân tích operation tương ứng, ví dụ GC work, cleanup hoặc deoptimization.

Tên operation và format dòng log không cố định. Hãy diễn giải theo output thật của JDK đang chạy.

## 18. Các nguyên nhân thường làm tăng time-to-safepoint

Một số hướng điều tra:

| Dấu hiệu | Khả năng cần kiểm tra |
|---|---|
| Một Java thread chạy loop dài hoặc workload CPU-bound | Poll site và compiler-generated loop path; xác minh bằng log/profile |
| Thread ở native method lâu | JNI transition, native library và trạng thái thread |
| JNI critical section kéo dài | Thời gian giữ critical region và release protocol |
| Thread pool có worker bị kẹt trong native/I/O | Thread state, downstream và timeout |
| Compilation/deoptimization trùng thời điểm | Compiler activity và runtime transitions |
| TTSP chỉ cao trong một workload cụ thể | Input path, loop shape, branch behavior và số thread |

Đây là các giả thuyết điều tra, không phải nguyên nhân chắc chắn. Không nên sửa code bằng cách thêm sleep/yield hoặc tắt JIT trước khi có bằng chứng.

## 19. Tối ưu khi safepoint polling hoặc rendezvous gây vấn đề

Trước hết phải xác định phần thời gian nào đang cao:

- Poll fast-path overhead trên mỗi thao tác?
- Time-to-safepoint do một thread đến muộn?
- Time-at-safepoint do VM operation kéo dài?

Các hướng xử lý khác nhau:

### Nếu TTSP cao

- Xác định thread đến safepoint muộn bằng log/JFR/thread dump.
- Kiểm tra native method, JNI critical region và thread state.
- Tách hoặc giới hạn workload CPU-bound dài nếu nó gây ra vấn đề đã được chứng minh.
- Kiểm tra JDK version và JVM bugfix liên quan nếu có bằng chứng phù hợp.

### Nếu time-at-safepoint cao

- Xác định VM operation cụ thể.
- Nếu liên quan GC, xem collector, live set, allocation rate và heap configuration.
- Nếu liên quan class unloading hoặc deoptimization, phân tích hoạt động tương ứng.

### Nếu poll overhead đáng kể

- Đo trên workload đại diện và CPU mục tiêu.
- Dùng profiler/assembly tooling nếu cần kiểm tra poll instruction.
- So sánh JDK hoặc cấu hình đã kiểm soát.
- Không tự loại bỏ safepoint poll hoặc sửa JVM internals trong ứng dụng.

Safepoint poll là một phần của hợp đồng runtime để GC và các VM operation hoạt động đúng. Tắt hoặc làm suy yếu cơ chế này không phải một tối ưu ứng dụng an toàn.

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Safepoint là một instruction cố định trong Java source | Đây là trạng thái runtime; poll sites do interpreter/compiler/runtime quản lý. |
| JVM dừng thread ở bất kỳ instruction nào | Thread cần đến điểm an toàn hoặc trạng thái runtime được chấp nhận. |
| Interpreter và compiled code polling giống hệt nhau | Interpreter kiểm tra qua dispatch/transition; compiled code dùng poll sites do compiler tạo. |
| Mỗi bytecode đều cần gọi một hàm safepoint | Poll fast path được tích hợp vào đường thực thi; không phải lời gọi runtime nặng mỗi instruction. |
| Mỗi iteration của loop đều thực hiện syscall | Poll thường là kiểm tra nhanh; slow path chỉ khi có request. |
| Loop nóng không thể bị dừng khi đang chạy | Compiled loop có safepoint poll, đặc biệt ở backedge. |
| Polling page là object trên Java heap | Đây là chi tiết runtime/OS, không phải object trong heap graph. |
| Safepoint và handshake là một | Global safepoint có phạm vi rộng; handshake có thể nhắm một thread. |
| Thread dump hiển thị đầy đủ mọi poll site | Thread dump là snapshot stack/state, không phải disassembly. |
| TTSP và time-at-safepoint là cùng một thời gian | TTSP là thời gian chờ rendezvous; at-safepoint là thời gian VM operation khi thread đã an toàn. |
| Thêm `Thread.sleep()` giúp JVM safepoint nhanh hơn | Sleep không thay thế poll protocol và có thể làm thay đổi hành vi ứng dụng. |
| Tắt JIT sẽ giải quyết safepoint latency | Có thể thay đổi workload và làm chậm ứng dụng; cần chẩn đoán nguyên nhân cụ thể. |

## Ghi nhớ

Safepoint polling cho phép JVM yêu cầu các luồng đang chạy Java code tham gia trạng thái an toàn. Interpreter kiểm tra request trong đường dispatch/transition của bytecode; compiled code dựa vào poll sites do compiler tạo, trong đó loop backedge là vị trí quan trọng. Khi không có request, poll thường đi qua fast path rẻ; khi có request, thread chuyển vào slow path, công bố trạng thái và phối hợp với VM.

Compiled code cần metadata như oop maps để runtime xác định object references trong frame và register tại safepoint. Polling page là một kỹ thuật hiện thực thường gặp trong HotSpot, nhưng chi tiết phụ thuộc JDK và kiến trúc. Hãy phân biệt global safepoint với thread-local handshake, time-to-safepoint với time-at-safepoint, và dùng unified safepoint logging, JFR cùng thread dump để tìm bằng chứng. Không suy ra poll placement hoặc nguyên nhân pause chỉ từ hình dạng source code.

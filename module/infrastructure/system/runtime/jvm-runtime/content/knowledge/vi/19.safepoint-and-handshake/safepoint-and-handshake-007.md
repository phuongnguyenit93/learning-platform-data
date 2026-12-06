# Quan hệ giữa safepoint, GC và việc quan sát stack

JVM cần biết các thread đang ở trạng thái nào trước khi thực hiện một số công việc nội bộ. Ví dụ, garbage collector (GC) phải xác định các object còn được tham chiếu từ stack, register, static field và JNI handle. Runtime cũng có thể cần đi qua stack frame để deoptimize mã JIT, lấy thông tin thread hoặc thực hiện một VM operation yêu cầu trạng thái thread ổn định.

**Safepoint** là cơ chế phối hợp để các Java thread đi đến trạng thái mà JVM có thể quan sát và thao tác an toàn. Với một global safepoint, các thread đang chạy Java phải dừng tại những điểm kiểm tra thích hợp; thread đã ở trạng thái an toàn như blocked hoặc native theo quy tắc JVM có thể được xem là đã rendezvous. Sau khi tất cả thread liên quan đã an toàn, JVM thực hiện VM operation rồi cho ứng dụng tiếp tục.

Safepoint đặc biệt quan trọng với GC và stack walking, nhưng bản thân nó không phải một lệnh đồng bộ Java và không tự tạo quan hệ happens-before cho code ứng dụng. Hiểu đúng điều này giúp giải thích vì sao một GC pause cần thời gian để các thread cùng đến safepoint, vì sao JVM phải có metadata để nhận diện reference trong frame đã JIT, và vì sao thread-local handshake có thể thực hiện một số thao tác trên từng thread mà không dừng toàn bộ ứng dụng.

## 1. Safepoint là gì?

### 1.1 Trạng thái an toàn để JVM thực hiện VM operation

Một safepoint là trạng thái phối hợp của JVM tại đó các thread liên quan đã đi đến vị trí hoặc trạng thái mà runtime có thể kiểm tra và thao tác mà không làm hỏng trạng thái thực thi Java. Khi global safepoint được yêu cầu, JVM cần đảm bảo không còn Java thread nào tiếp tục chạy qua một vùng code không an toàn cho VM operation đó.

Safepoint không nhất thiết là một dòng lệnh Java hoặc một vị trí cố định trong source code. Compiler và runtime tạo các điểm kiểm tra (poll/check) tại những vị trí thích hợp. Khi không có yêu cầu safepoint, thread đi qua điểm kiểm tra với chi phí thấp; khi có yêu cầu, thread tham gia giao thức dừng.

### 1.2 Vì sao JVM cần dừng thread?

Một số thao tác nội bộ cần trạng thái thread ổn định, chẳng hạn:

- GC cần xác định chính xác object reference còn sống trong stack và register.
- Một số pha của collector cần dừng ứng dụng để quét root, hoàn tất marking hoặc thực hiện evacuation/relocation theo thiết kế collector.
- Runtime cần deoptimize compiled frame hoặc thay đổi trạng thái thực thi của thread.
- Một số thao tác quản lý lớp, code cache hoặc cấu trúc runtime cần phối hợp nhiều thread.
- JVM cần lấy một góc nhìn nhất quán về stack của các thread cho một số hoạt động chẩn đoán hoặc quản trị.

Không phải mọi thao tác trên đều luôn cần global safepoint trong mọi JVM hoặc mọi phiên bản. HotSpot có thể dùng handshake, barrier hoặc cơ chế phối hợp khác cho một số việc có phạm vi nhỏ hơn.

### 1.3 Safepoint không đồng nghĩa với GC

GC là một nhóm thuật toán quản lý reachability và thu hồi bộ nhớ. Safepoint là cơ chế phối hợp thread của JVM. GC có thể yêu cầu safepoint cho một số pha, nhưng safepoint cũng được dùng cho các VM operation không phải GC.

Ngược lại, collector concurrent có thể thực hiện nhiều công việc trong lúc ứng dụng vẫn chạy. Nó vẫn có thể cần các pause ngắn tại safepoint để bắt đầu, kết thúc hoặc đồng bộ một pha cụ thể. Vì vậy:

- Có safepoint không có nghĩa một full GC đang chạy.
- Có GC không có nghĩa toàn bộ công việc GC đều diễn ra khi tất cả thread bị dừng.
- Stop-the-world pause là một khoảng ứng dụng không thực thi Java bình thường trong lúc VM operation cần global coordination được thực hiện.

## 2. Global safepoint diễn ra như thế nào?

### 2.1 Request, poll, rendezvous và VM operation

Quy trình khái quát gồm các bước:

1. JVM hoặc VM thread yêu cầu một global safepoint.
2. Runtime công bố yêu cầu để các Java thread nhận biết tại poll/check hoặc khi chuyển trạng thái.
3. Thread đang chạy Java đi đến safepoint poll; thread đã ở trạng thái an toàn được tính là đã đến rendezvous.
4. JVM đợi đến khi tất cả thread liên quan đều an toàn.
5. VM thread thực hiện VM operation, ví dụ một pha GC cần stop-the-world.
6. JVM kết thúc safepoint và cho các Java thread tiếp tục.

```mermaid
sequenceDiagram
    participant VM as JVM / VM thread
    participant A as Java thread A
    participant B as Java thread B
    participant C as Java thread C
    VM->>A: Request global safepoint
    VM->>B: Request global safepoint
    VM->>C: Request global safepoint
    A->>VM: Reach poll / safe state
    C->>VM: Already in safe blocked/native state
    B->>VM: Reach poll / safe state
    Note over VM,C: All relevant threads are safe
    VM->>VM: Execute VM operation (for example GC root scan)
    VM-->>A: Resume application execution
    VM-->>B: Resume application execution
    VM-->>C: Resume application execution
```

Sơ đồ mô tả giao thức khái niệm. Cách JVM gửi request, theo dõi thread và triển khai poll phụ thuộc implementation.

### 2.2 Safepoint poll trong mã thực thi

Interpreter và JIT-generated code cần có cơ hội kiểm tra yêu cầu safepoint. Trong HotSpot, poll thường được đặt tại những điểm runtime lựa chọn, chẳng hạn loop backedge và một số điểm chuyển tiếp method/call. Compiler có thể dùng polling page hoặc cơ chế tương đương để kiểm tra nhanh khi không có request.

Khi không có safepoint request, poll thường có chi phí nhỏ. Khi request được bật, thread phát hiện yêu cầu và chuyển sang đường xử lý safepoint. Đây là một trong những lý do vòng lặp dài vẫn cần các điểm poll: nếu thread chạy mã Java mà không có cơ hội phối hợp trong thời gian dài, global operation sẽ phải chờ.

Không nên cố gọi `Thread.yield()`, `sleep()` hoặc thêm một API Java giả định là “safepoint” để sửa vấn đề này. Safepoint poll là cơ chế do JVM/compiler quản lý; code ứng dụng không điều khiển trực tiếp vị trí poll.

### 2.3 Thread đã blocked hoặc native

Thread đang chờ monitor, parked hoặc ở một số trạng thái runtime an toàn có thể không cần chạy đến poll Java thông thường để được tính là đã rendezvous. Thread đang ở native state thường được JVM xem là không thực thi Java heap access theo cách của compiled/interpreted Java code; khi quay lại Java, nó phải đi qua giao thức chuyển trạng thái thích hợp.

Có ngoại lệ và ràng buộc quan trọng. Một số JNI critical region hoặc native operation giữ quyền truy cập đặc biệt vào heap có thể trì hoãn hoặc hạn chế một số GC/VM operation. Không nên kết luận mọi native call đều luôn vô hại với safepoint latency; cần xem loại JNI API và runtime state cụ thể.

## 3. Safepoint có hai khoảng thời gian cần phân biệt

### 3.1 Thời gian đạt đến safepoint

Khi request được gửi, các thread không nhất thiết dừng cùng một lúc. JVM phải chờ thread chậm nhất đến poll hoặc chuyển sang trạng thái an toàn. Khoảng này thường được gọi là **time to reach safepoint** hoặc **safepoint synchronization time**.

Một thread bị scheduler trì hoãn, chạy một đoạn native đặc biệt hoặc không đến poll đúng lúc có thể kéo dài thời gian này. Vì vậy, tổng thời gian pause quan sát được không chỉ phụ thuộc vào thuật toán GC.

### 3.2 Thời gian thực hiện tại safepoint

Sau khi tất cả thread liên quan đã an toàn, JVM thực hiện VM operation. Thời gian này có thể gồm:

- Công việc cleanup hoặc bookkeeping của runtime.
- Quét GC roots và các thao tác GC stop-the-world.
- Công việc VM operation cụ thể.
- Phần đồng bộ và kết thúc trước khi resume thread.

Khoảng thời gian này thường được gọi là **time at safepoint**. Một VM operation có thể ngắn dù mất nhiều thời gian để thread đạt tới safepoint; hoặc ngược lại, thread đạt safepoint nhanh nhưng công việc bên trong safepoint kéo dài.

### 3.3 Ví dụ cách diễn giải

Giả sử log cho thấy:

```text
Reaching safepoint:  35 ms
At safepoint:        12 ms
Total stopped time:  47 ms
```

Đây là số minh họa, không phải format cố định. Nó cho thấy khoảng chờ thread đạt safepoint lớn hơn thời gian VM operation tại safepoint. Nếu chỉ tối ưu thuật toán GC mà không điều tra thread chậm đến poll, tổng pause có thể không cải thiện đáng kể.

## 4. Vì sao GC cần safepoint để quét root?

### 4.1 GC phải tìm object còn reachable

GC không thể thu hồi object chỉ vì object không còn được dùng trong source code theo suy đoán của người đọc. Nó phải xác định object còn reachable từ tập root theo quy tắc của collector.

Các nhóm root thường gặp gồm:

- Object reference còn sống trong Java stack của các thread.
- Object reference được giữ trong register hoặc spill slot của compiled frame.
- Static field và các cấu trúc class/runtime liên quan.
- JNI global/local handles và một số VM handles.
- Các root nội bộ của JVM như thread, monitor hoặc cấu trúc runtime có tham chiếu object.

Tập root chính xác phụ thuộc JVM và collector. Điều cốt lõi là GC phải có cách nhận diện chính xác các reference đang hoạt động trước khi đánh dấu hoặc di chuyển object.

### 4.2 Vì sao không thể chỉ đọc stack như một mảng số nguyên?

Một stack frame có thể chứa số nguyên, số thực, địa chỉ, reference và giá trị tạm. Nếu GC coi mọi word trong stack là object pointer, nó có thể giữ nhầm object hoặc truy cập địa chỉ không hợp lệ. Nếu bỏ sót một reference thực sự, GC có thể thu hồi object vẫn đang được chương trình sử dụng.

Vì vậy, JVM cần metadata mô tả vị trí nào trong frame/register đang chứa object reference tại điểm thực thi có thể quan sát. Đây là nền tảng cho precise stack scanning.

## 5. Quan sát stack của interpreter và mã JIT

### 5.1 Interpreter frame

Interpreter quản lý trạng thái method theo mô hình JVM: local variables, operand stack, constant pool reference và thông tin cần thiết để tiếp tục thực thi. Vì interpreter biết bytecode đang ở vị trí nào và cách frame được tổ chức, runtime có thể xác định vị trí các reference trong frame theo metadata và trạng thái bytecode.

Ví dụ:

```java
void process() {
    Customer customer = loadCustomer();
    int retryCount = 2;
    send(customer, retryCount);
}
```

Trong frame, `customer` là reference; `retryCount` là primitive. GC cần nhận diện reference còn sống trong frame, không được coi primitive integer là object pointer.

### 5.2 Compiled frame và register allocation

Sau JIT compilation, local variable trong source không nhất thiết nằm ở một slot stack cố định. Compiler có thể:

- Giữ reference trong CPU register.
- Spill reference xuống stack slot native khi thiếu register.
- Loại bỏ biến không còn live.
- Inline method khiến nhiều logical Java frame gộp vào một compiled frame.
- Scalar-replace object và loại bỏ object allocation nếu điều kiện tối ưu phù hợp.

Vì vậy, việc quét stack compiled code phức tạp hơn đọc một danh sách local variable. JVM cần metadata gắn với các điểm safepoint để biết register hoặc stack slot nào chứa oop (ordinary object pointer) tại program counter hiện tại.

### 5.3 OopMap và register map

Trong HotSpot, compiler tạo **OopMap** cho các safepoint của compiled code. OopMap mô tả vị trí các object reference cần được GC/runtime nhận diện, ví dụ register hoặc stack slot. Khi stack walker đi qua compiled frame, JVM dùng metadata này cùng program counter để xác định reference chính xác.

Register map hỗ trợ quá trình lần theo trạng thái register qua các frame. Tên gọi và cấu trúc nội bộ thay đổi theo implementation, nhưng nguyên tắc chung là runtime cần ánh xạ vị trí vật lý của giá trị sang loại dữ liệu Java tương ứng.

OopMap không phải danh sách mọi biến source code. Nó chỉ mô tả reference còn liên quan tại điểm máy có thể dừng/quan sát. Một local variable đã chết theo liveness analysis có thể không còn là root dù stack slot cũ vẫn chứa bit pattern giống một địa chỉ.

### 5.4 Phân biệt OopMap với StackMapTable

Hai tên dễ bị nhầm:

| Metadata | Mục đích | Nơi sử dụng chính |
|---|---|---|
| `StackMapTable` trong class file | Cung cấp type state tại các basic block để bytecode verifier kiểm tra tính hợp lệ của bytecode. | Class loading/verification. |
| OopMap của compiled code | Mô tả vị trí object reference trong register/stack slot tại các safepoint của mã máy. | GC, stack walking và một số VM operation trên compiled frame. |

`StackMapTable` không thay thế OopMap cho GC. Một cái phục vụ verification bytecode; cái còn lại phục vụ runtime nhận diện reference trong mã máy đã biên dịch.

## 6. Stack walking là gì?

### 6.1 Đi qua chuỗi frame

Stack walking là quá trình runtime hoặc công cụ lần theo call stack của thread để xác định các frame đang hoạt động. Mỗi frame có thể tương ứng với method Java, native method hoặc một trạng thái runtime đặc biệt.

Stack walking được dùng cho:

- Tạo stack trace và thread dump.
- GC root scanning.
- Deoptimization và tái dựng logical frame.
- Profiler, JFR và công cụ chẩn đoán.
- Debugger, JVMTI và một số hoạt động quản trị JVM.

Các mục đích khác nhau có yêu cầu khác nhau. GC cần nhận diện chính xác object reference; profiler có thể chấp nhận sampling và stack trace gần đúng hơn tùy chế độ; debugger cần thông tin source-level và local variable khi metadata có sẵn.

### 6.2 Stack walking tại safepoint

Khi tất cả Java thread đã đến global safepoint, trạng thái frame của chúng ổn định theo giao thức JVM. Runtime có thể lần theo stack và sử dụng metadata tương ứng với program counter để xác định reference hoặc logical call chain.

Đây là điều đặc biệt quan trọng với GC: trong lúc root scanning cần trạng thái nhất quán, các thread Java không được tiếp tục thay đổi stack/register theo cách làm mất tính chính xác của tập root.

### 6.3 Stack walking không nhất thiết luôn cần global safepoint

Không phải mọi stack trace đều yêu cầu dừng toàn bộ ứng dụng. JVM có thể dùng handshake trên thread đích hoặc cơ chế asynchronous stack walking/profiling với metadata thích hợp. Một số công cụ lấy stack trace của thread đang chạy mà không yêu cầu global stop-the-world.

Tuy nhiên, khả năng và độ chính xác phụ thuộc API, JVM, trạng thái thread và mục đích quan sát. Không nên suy ra rằng mọi stack walk đều có thể đọc mọi register/local variable tại mọi instruction một cách chính xác như khi ở safepoint.

## 7. Inlining, deoptimization và logical stack frames

### 7.1 Một compiled frame có thể chứa nhiều method Java

JIT có thể inline method callee vào caller. Khi đó, mã máy có thể chỉ có một compiled frame vật lý cho nhiều logical Java method. Ví dụ:

```java
int calculate(Order order) {
    return order.totalWithTax();
}

int totalWithTax() {
    return subtotal() + tax();
}
```

Nếu JIT inline `totalWithTax()`, `subtotal()` hoặc `tax()`, stack vật lý không nhất thiết có frame native riêng cho từng method. Runtime vẫn cần metadata để tái dựng logical inline frames cho stack trace, exception hoặc deoptimization.

### 7.2 ScopeDesc và debug metadata trong HotSpot

HotSpot lưu metadata cho compiled method để ánh xạ program counter về method/BCI và trạng thái logical frame, bao gồm thông tin inline. Khi cần deoptimize, runtime có thể dùng metadata này để dựng lại các interpreter frame tương ứng.

OopMap phục vụ nhận diện object reference; debug/deoptimization metadata phục vụ tái dựng logical Java state. Chúng liên quan nhưng không phải cùng một thứ.

### 7.3 Vì sao deoptimization cần stack state chính xác?

Compiled code có thể dựa trên giả định speculative, chẳng hạn một call site chỉ nhận một receiver type. Nếu giả định không còn đúng, JVM có thể deoptimize. Để tiếp tục thực thi bằng interpreter hoặc compiled version khác, JVM phải tái dựng local variables, operand stack, method chain và vị trí bytecode.

Safepoint là một trong những điểm runtime có thể phối hợp trạng thái thread để thực hiện thao tác như vậy. Không phải mọi deoptimization đều đồng nghĩa một global safepoint; chi tiết phụ thuộc đường runtime và implementation.

## 8. Mối quan hệ giữa safepoint và các loại GC

### 8.1 Stop-the-world collector

Với collector chủ yếu thực hiện collection khi ứng dụng dừng, global safepoint là bước quan trọng trước khi quét root và thực hiện các pha thu gom. Tất cả Java thread phải ở trạng thái an toàn để collector có thể làm việc với heap và reference graph theo giả định của thuật toán.

### 8.2 Concurrent collector

Concurrent collector thực hiện một phần công việc trong lúc Java thread tiếp tục chạy. Để duy trì tính đúng đắn, collector dùng barrier hoặc cơ chế theo dõi thay đổi reference. Dù vậy, collector vẫn có thể cần các safepoint ngắn để:

- Bắt đầu một pha concurrent với snapshot/root set nhất quán.
- Hoàn tất hoặc xác minh marking.
- Thực hiện một số thao tác relocation/forwarding hoặc remapping tùy thuật toán.
- Đồng bộ metadata và trạng thái thread.

Số lượng, thời lượng và mục đích pause phụ thuộc collector và phiên bản JDK. G1, ZGC và Shenandoah có chiến lược khác nhau; không nên suy luận chỉ từ tên collector rằng nó không bao giờ dừng thread.

### 8.3 GC root scanning và concurrent marking

Một collector có thể dừng thread để lấy root snapshot rồi tiếp tục marking concurrent. Trong lúc ứng dụng chạy, reference graph có thể thay đổi; write barrier, SATB hoặc remembered set tùy collector giúp collector xử lý thay đổi đó.

Safepoint đảm bảo điểm đồng bộ cần thiết cho pha cụ thể. Nó không có nghĩa toàn bộ heap được quét xong tại thời điểm đó.

## 9. JNI, native code và safepoint latency

### 9.1 Native transition

Thread Java có thể chuyển từ Java state sang native state khi gọi JNI hoặc native method. Khi ở native state, thread không thực thi bytecode/compiled Java như bình thường. JVM có thể xem thread là safe đối với một số global safepoint, nhưng thread phải tuân thủ quy tắc chuyển trạng thái trước khi quay lại Java.

### 9.2 JNI critical region

Một số JNI API như `GetPrimitiveArrayCritical` và `GetStringCritical` có hợp đồng đặc biệt để native code truy cập dữ liệu mà JVM có thể cần hạn chế việc di chuyển/thu hồi tương ứng trong thời gian critical. Native code phải giữ vùng critical ngắn và tuân thủ giới hạn của JNI; không được thực hiện thao tác blocking hoặc gọi API JNI không được phép trong vùng đó.

Nếu native code giữ critical region quá lâu, nó có thể gây áp lực lên GC hoặc làm một số VM operation bị trì hoãn. Đây là lý do phải điều tra JNI critical usage khi safepoint/GC latency bất thường.

### 9.3 Native method chạy lâu không đồng nghĩa luôn chặn safepoint

Một native call bình thường có thể chạy lâu nhưng thread ở native state và JVM có thể xem là safe cho một số global safepoint. Tuy nhiên, khi native code gọi lại JVM/JNI để truy cập heap hoặc chuyển về Java, nó phải tham gia giao thức runtime phù hợp. JNI critical region và các trạng thái đặc biệt có thể thay đổi hành vi.

Do đó, khi thấy một thread native chạy lâu, hãy xác định nó đang ở JNI state nào, có giữ critical array/string hay không và VM operation nào đang bị chậm. Không nên kết luận chỉ dựa trên thời lượng native call.

## 10. Safepoint và thread-local handshake

### 10.1 Vì sao cần handshake?

Một global safepoint dừng tất cả Java thread. Nhưng có những công việc chỉ cần thực hiện trên một thread hoặc một tập thread nhỏ. Dừng toàn bộ ứng dụng cho một thao tác như vậy có thể tạo pause không cần thiết.

**Thread-local handshake** cho phép JVM yêu cầu một thread cụ thể thực hiện callback hoặc một hành động runtime khi thread đó đi đến điểm phối hợp an toàn. Các thread khác có thể tiếp tục chạy Java.

### 10.2 Handshake khác global safepoint

| Đặc điểm | Global safepoint | Thread-local handshake |
|---|---|---|
| Phạm vi | Tất cả Java thread liên quan đến VM operation. | Một thread hoặc một nhóm thread được chọn. |
| Mục tiêu | Thao tác cần trạng thái toàn JVM ổn định. | Thao tác có thể thực hiện độc lập theo từng thread. |
| Tác động ứng dụng | Có thể tạo stop-the-world pause. | Tránh dừng toàn bộ thread; thread đích vẫn cần đến điểm phối hợp. |
| Ví dụ khái quát | Một pha GC cần global root coordination. | Một hành động runtime chỉ cần kiểm tra/cập nhật trạng thái của thread đích. |

Handshake không có nghĩa JVM có thể sửa stack của thread đang chạy ở bất kỳ instruction nào. Thread đích vẫn phải tham gia tại điểm mà runtime có thể quan sát và xử lý an toàn.

### 10.3 Thread-Local Handshakes trong HotSpot

JEP 312 giới thiệu Thread-Local Handshakes trong JDK 10. Cơ chế này cho phép VM thực thi một callback trên một Java thread mà không cần đưa tất cả Java thread đến global safepoint. Nó là chi tiết implementation của HotSpot/JDK, không phải API Java thông thường để ứng dụng tự yêu cầu handshake tùy ý.

Một số công việc runtime có thể tận dụng handshake để thu hẹp phạm vi phối hợp. Công việc nào thực sự dùng handshake thay vì global safepoint phụ thuộc JDK, collector và implementation.

## 11. Vì sao một safepoint có thể đến chậm?

### 11.1 Thread chậm đến poll

Một thread đang chạy Java cần đến safepoint poll hoặc một trạng thái chuyển tiếp thích hợp. Nếu thread bị scheduler trì hoãn, chạy loop/native path đặc biệt hoặc đang ở đoạn code có poll spacing dài, thời gian rendezvous có thể tăng.

### 11.2 Native/JNI critical operation

JNI critical region hoặc native code giữ trạng thái đặc biệt có thể cản trở một số VM operation. Hãy kiểm tra stack trace, JNI usage và thời gian thread ở native state.

### 11.3 Thread count và scheduling

Nhiều thread không đồng nghĩa pause sẽ tăng tuyến tính, nhưng số lượng thread lớn làm tăng công việc phối hợp và khả năng có một thread chậm đến safepoint. Container CPU quota, host oversubscription và scheduler delay cũng có thể làm request-to-rendezvous lâu hơn.

### 11.4 VM operation và cleanup

Đôi khi thời gian thread đạt safepoint ngắn, nhưng VM operation hoặc cleanup tại safepoint dài. Hai loại thời gian này cần được tách ra khi đọc log.

## 12. Đọc safepoint log trên HotSpot

### 12.1 Unified Logging

Trên JDK 9 trở lên, có thể bật log safepoint và GC bằng Unified Logging:

```bash
java \
  -Xlog:safepoint*=debug,gc*=info:file=runtime-gc.log:time,uptime,level,tags \
  -jar app.jar
```

Tên tag và mức chi tiết có thể khác giữa các bản build. Kiểm tra tùy chọn được hỗ trợ bằng:

```bash
java -Xlog:help
```

Log safepoint có thể cho biết thời gian ứng dụng chạy giữa các safepoint, thời gian reaching/synchronizing, thời gian ở safepoint, loại VM operation và một số thông tin thread/cleanup tùy mức log.

### 12.2 Cách đọc

Khi thấy pause dài, phân loại trước:

| Dấu hiệu | Hướng điều tra |
|---|---|
| Reaching/synchronizing time cao | Thread chậm đến poll, scheduling, native/JNI state hoặc thread count. |
| At-safepoint time cao | VM operation, GC root scan, evacuation/cleanup hoặc công việc runtime tại safepoint. |
| GC pause cao nhưng safepoint sync thấp | Tập trung vào pha GC tại safepoint. |
| Safepoint do VM operation không phải GC | Xác định loại operation; không quy mọi pause cho GC. |
| Pause biến động theo tải CPU | Kiểm tra CPU quota, oversubscription và scheduling delay. |

Không nên chỉ lấy một dòng tổng thời gian pause để kết luận GC chậm. Hãy đối chiếu safepoint log với GC log, JFR và trạng thái thread trong cùng khoảng thời gian.

## 13. Quan sát stack và thread bằng công cụ

### 13.1 Thread dump

Trên HotSpot, có thể lấy thread dump bằng:

```bash
jcmd <pid> Thread.print -l
```

Hoặc:

```bash
jstack -l <pid>
```

Thread dump giúp xem:

- Thread đang `RUNNABLE`, `BLOCKED`, `WAITING` hay `TIMED_WAITING`.
- Java stack trace và native frame được hiển thị.
- Monitor đang bị giữ hoặc thread đang chờ.
- Thread pool, GC thread và VM thread đang ở trạng thái nào tại snapshot.

Thread dump là snapshot, không phải bản ghi liên tục. Lấy nhiều dump cách nhau một khoảng thời gian giúp phân biệt thread đang tiến triển với thread bị mắc kẹt.

### 13.2 JFR

Java Flight Recorder có thể ghi nhận các sự kiện liên quan đến GC pause, safepoint/VM operation, thread state, CPU sample và monitor contention tùy JDK/settings. Bắt đầu recording trên tiến trình đang chạy:

```bash
jcmd <pid> JFR.start name=runtime settings=profile duration=60s filename=runtime.jfr
```

Sau đó xem danh sách sự kiện và metadata của recording:

```bash
jfr summary runtime.jfr
jfr metadata runtime.jfr
```

Tên event safepoint và field có thể thay đổi theo phiên bản JDK. Dùng metadata của chính recording để xác định event hiện có; không dựa vào một danh sách event cố định cho mọi runtime.

### 13.3 StackWalker và JVMTI

`StackWalker` là Java API để code ứng dụng quan sát stack của thread hiện tại theo các tùy chọn được hỗ trợ. Nó không phải API để tùy ý quét chính xác stack/register của tất cả thread đang chạy.

JVMTI cung cấp các API cho agent/debugger/profiler để quan sát thread và stack theo hợp đồng của VM. Một số thao tác có giới hạn về thread state, khả năng lấy local variable hoặc yêu cầu đồng bộ. Công cụ phải tuân thủ API và không giả định mọi local variable đều có thể đọc được ở mọi thời điểm.

### 13.4 Kết hợp bằng chứng

| Công cụ | Câu hỏi phù hợp |
|---|---|
| Safepoint log | Thread mất bao lâu để đến safepoint và VM operation kéo dài bao lâu? |
| GC log | Pause thuộc pha GC nào, heap thay đổi ra sao? |
| Thread dump | Thread nào đang chạy, chờ, block hoặc ở native frame? |
| JFR | Sự kiện xảy ra theo thời gian thế nào, stack trace nào liên quan? |
| StackWalker/JVMTI | Stack của thread hoặc frame cụ thể được quan sát theo API nào? |

## 14. Safepoint không phải Java synchronization action

Safepoint là giao thức nội bộ của JVM để phối hợp thread. Việc một thread đến safepoint không tự tạo quan hệ happens-before cho các lần đọc/ghi biến Java của ứng dụng.

Ví dụ, không thể viết code có data race rồi dựa vào việc “GC thỉnh thoảng dừng tất cả thread” để mong thread khác nhìn thấy giá trị mới. JMM chỉ cung cấp visibility/order khi chương trình dùng đúng synchronization action như volatile, monitor, thread start/join, lock hoặc concurrent API.

Safepoint cũng không thay thế:

- `synchronized` hoặc `Lock` để bảo vệ invariant.
- `volatile` hoặc release/acquire để công bố dữ liệu.
- CAS/RMW để cập nhật nguyên tử.
- `wait/notify` hoặc `Condition` để phối hợp điều kiện.

Đừng đưa safepoint vào reasoning của code ứng dụng như một hàng rào bộ nhớ được lập trình viên kiểm soát.

## 15. Ví dụ phân tích một pause bất thường

Giả sử một dịch vụ có tail latency tăng mỗi khi JVM thực hiện một VM operation. GC log cho thấy thời gian pause tổng cộng cao, nhưng thời gian ở safepoint ngắn hơn nhiều so với thời gian reaching safepoint.

Quy trình điều tra:

1. Bật safepoint logging và GC logging trên cùng khoảng tải đại diện.
2. Phân tách thời gian đạt safepoint và thời gian thực hiện VM operation.
3. Nếu reaching time cao, lấy thread dump gần thời điểm pause và tìm thread chạy Java/native lâu hoặc bị scheduler trì hoãn.
4. Kiểm tra thread có đang ở JNI critical region hoặc native transition đặc biệt không.
5. Đối chiếu JFR CPU sample, thread state và container CPU throttling.
6. Nếu at-safepoint time cao, xem loại VM operation và pha GC tương ứng; kiểm tra root scanning, live set, object graph và collector behavior.
7. Chỉ thay đổi GC flags hoặc heap sau khi đã xác định phần thời gian nào chi phối.

Trường hợp ngược lại: reaching safepoint rất nhanh nhưng at-safepoint time cao. Khi đó, tìm nguyên nhân trong VM operation/GC phase; tăng số poll hoặc thay đổi thread scheduling không giải quyết phần công việc đang diễn ra khi mọi thread đã dừng.

## 16. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Safepoint là một phần của GC. | Safepoint là cơ chế phối hợp runtime; GC chỉ là một trong các lý do yêu cầu nó. |
| Mọi GC đều dừng toàn bộ ứng dụng trong toàn bộ thời gian. | Collector concurrent thực hiện nhiều pha khi ứng dụng chạy và chỉ dùng pause cần thiết theo thuật toán. |
| Thread native chạy lâu luôn ngăn safepoint. | Native state thường có thể được xem là safe; JNI critical region và trạng thái đặc biệt mới cần điều tra riêng. |
| Khi notify safepoint, mọi thread dừng ngay lập tức. | JVM phải chờ các thread đến poll hoặc trạng thái an toàn. |
| OopMap giống StackMapTable. | OopMap mô tả reference trong compiled frame; StackMapTable phục vụ bytecode verification. |
| Mọi local variable trong source đều là GC root. | Chỉ reference còn live tại điểm quan sát mới cần được nhận diện; JIT có thể loại bỏ biến chết. |
| Một compiled frame tương ứng một method Java. | Inlining có thể gộp nhiều logical method vào một frame vật lý; metadata giúp tái dựng. |
| Thread dump luôn cần global safepoint. | Runtime có thể dùng handshake hoặc cơ chế khác; yêu cầu phụ thuộc công cụ và implementation. |
| Safepoint tạo happens-before cho code ứng dụng. | Safepoint không phải synchronization action theo JMM. |
| Pause dài chắc chắn do GC algorithm. | Có thể do thread mất nhiều thời gian đến safepoint, scheduling hoặc native/JNI state. |

## 17. Quy trình đọc quan hệ safepoint, GC và stack

1. Xác định VM operation gây pause từ safepoint log.
2. Tách thời gian reaching/synchronizing và at-safepoint.
3. Nếu reaching time cao, tìm thread chậm đến poll, trạng thái native/JNI và scheduling delay.
4. Nếu at-safepoint time cao, xác định công việc GC/runtime đang chạy.
5. Khi cần hiểu GC root scan, nhớ rằng JVM phải nhận diện reference trong interpreter frame, compiled frame, register và native handles.
6. Phân biệt OopMap của compiled code với StackMapTable của class file.
7. Khi stack trace có inline method, nhớ rằng logical frame có thể được tái dựng từ metadata chứ không tương ứng frame vật lý riêng.
8. Xem xét liệu thao tác cần global safepoint hay thread-local handshake có thể đủ.
9. Kết hợp safepoint log, GC log, thread dump và JFR để xây dựng timeline.
10. Không dùng safepoint như một cơ chế đồng bộ ứng dụng; sửa data race bằng API JMM phù hợp.

## 18. Những điểm cần ghi nhớ

- Safepoint là trạng thái phối hợp để JVM thực hiện một số VM operation an toàn.
- Global safepoint yêu cầu các Java thread liên quan đều đến poll hoặc trạng thái safe; VM operation chạy sau rendezvous.
- Safepoint poll do JVM/compiler quản lý, thường đặt tại các điểm runtime lựa chọn như loop backedge và điểm chuyển tiếp.
- Thời gian reaching safepoint khác với thời gian at safepoint; hai khoảng này dẫn đến hướng điều tra khác nhau.
- GC cần quét roots chính xác từ stack, register, static fields, JNI handles và các cấu trúc runtime liên quan.
- Interpreter frame có trạng thái theo mô hình JVM; compiled frame cần metadata như OopMap để nhận diện reference ở register/stack slot.
- OopMap khác `StackMapTable`: một cái phục vụ runtime GC/stack walking, một cái phục vụ bytecode verification.
- Inlining có thể gộp nhiều logical Java method vào một compiled frame; metadata giúp stack walking và deoptimization tái dựng trạng thái.
- Concurrent GC vẫn có thể cần safepoint ngắn; safepoint không đồng nghĩa full GC hoặc mọi công việc GC đều stop-the-world.
- Native state thường có thể được xem là safe, nhưng JNI critical region và các trạng thái đặc biệt có thể ảnh hưởng đến VM operation.
- Thread-local handshake cho phép thao tác trên thread đích mà không dừng toàn bộ Java thread; JEP 312 đưa cơ chế này vào HotSpot từ JDK 10.
- Safepoint không phải Java synchronization action và không tạo happens-before cho code ứng dụng.
- Dùng safepoint log, GC log, thread dump, JFR và API stack inspection để phân biệt chậm do rendezvous, VM operation, GC hay trạng thái thread.

Khi phân tích một GC pause hoặc stack snapshot, hãy hỏi hai câu riêng: JVM mất bao lâu để đưa các thread đến trạng thái có thể quan sát an toàn, và sau khi đã đạt trạng thái đó, VM operation cần bao lâu để hoàn tất? Sau đó xem JVM dùng metadata nào để nhận diện reference và dựng lại logical stack. Cách phân tách này giúp tránh quy mọi độ trễ cho GC, đồng thời giải thích được vai trò của safepoint và handshake trong quản lý runtime.

# Thread-local handshake và tác vụ chỉ nhắm tới một số luồng

JVM có những công việc cần phối hợp với các Java thread đang chạy. Một số công việc đòi hỏi toàn bộ Java threads tạm dừng tại trạng thái an toàn; đó là mô hình **global safepoint** quen thuộc. Nhưng nhiều thao tác chỉ cần xem hoặc cập nhật trạng thái của một thread cụ thể. Dừng tất cả thread cho một công việc cục bộ như vậy sẽ tạo ra chi phí không cần thiết.

HotSpot cung cấp cơ chế **thread-local handshake** để yêu cầu một thread tham gia thực hiện một thao tác tại điểm an toàn, trong khi các Java threads không liên quan vẫn có thể tiếp tục chạy. Cơ chế này giúp runtime phối hợp các công việc theo từng thread mà không phải luôn đưa toàn bộ VM vào global safepoint.

Handshake không thay thế safepoint. Nếu thao tác cần trạng thái nhất quán trên toàn heap, class metadata hoặc toàn bộ thread set, JVM vẫn cần một cơ chế phối hợp rộng hơn. Handshake cũng không phải một API Java công khai để ứng dụng tùy ý gọi; đây là cơ chế nội bộ của JVM, đặc biệt được mô tả trong HotSpot từ JDK 10 qua JEP 312.

Bài học này thuộc chương **Safepoint và handshake** của module RUNTIME_JVM_RUNTIME. Trọng tâm là hiểu vì sao một tác vụ chỉ nhắm tới một số luồng có thể dùng handshake, cách request/acknowledgement được phối hợp, những giới hạn khi thread đang chạy hoặc ở native code, và cách quan sát runtime mà không nhầm handshake với global safepoint hay context switch.

Sau bài học, bạn có thể:

- Phân biệt global safepoint, thread-local handshake và thread scheduling.
- Giải thích mục tiêu của handshake và vì sao nó tránh dừng các thread không liên quan.
- Mô tả vòng đời request, poll/transition, callback và acknowledgement ở mức khái niệm.
- Nhận diện các tình huống thread đang chạy Java, đang block hoặc đang ở native state.
- Hiểu vì sao handshake vẫn có latency và có thể phải chờ một thread mục tiêu.
- Chọn handshake hay global safepoint theo phạm vi trạng thái mà tác vụ cần quan sát/cập nhật.
- Dùng safepoint log, JFR, thread dump và `jcmd` để điều tra thời gian dừng và trạng thái thread.
- Tránh các kết luận sai về pause time, stop-the-world và hiệu năng chỉ từ một log hoặc một thread dump.

## 1. Vì sao cần cơ chế nhắm tới từng thread?

Một JVM có nhiều Java threads. Mỗi thread có trạng thái riêng như PC, stack, thread-local runtime data, trạng thái monitor và thông tin thực thi. Trong khi đó, một số cấu trúc như Java heap được chia sẻ.

Giả sử runtime cần đọc hoặc cập nhật một phần trạng thái chỉ thuộc thread A. Nếu mọi thao tác nội bộ đều yêu cầu dừng tất cả Java threads, thread B, C và D cũng phải tham gia dù chúng không liên quan. Global safepoint có thể cần thiết cho công việc toàn cục, nhưng quá rộng cho nhiều thao tác theo thread.

Thread-local handshake giải quyết bài toán hẹp hơn:

- Xác định thread mục tiêu.
- Đăng ký một thao tác cần được thực hiện trong ngữ cảnh an toàn của thread đó.
- Chờ thread mục tiêu nhận và hoàn tất thao tác theo giao thức handshake.
- Cho phép các thread khác tiếp tục thực thi nếu chúng không cần tham gia.

Điều này giảm phạm vi phối hợp. Nó không có nghĩa thao tác luôn tức thời hoặc hoàn toàn không ảnh hưởng đến hiệu năng: thread mục tiêu vẫn phải đến được điểm có thể xử lý handshake, requester có thể phải chờ, và callback có thể cần đồng bộ với dữ liệu runtime khác.

## 2. Global safepoint là gì?

Global safepoint là trạng thái phối hợp trong đó các Java threads có thể thực thi mã Java được đưa đến các trạng thái an toàn để JVM thực hiện một VM operation yêu cầu tính nhất quán toàn cục. Trong khoảng dừng này, các Java threads không tiếp tục chạy application Java code như bình thường.

Một số công việc có thể cần global safepoint tùy implementation và collector:

- Một số pha của garbage collection cần trạng thái thread/heap nhất quán.
- Một số thao tác liên quan đến class redefinition hoặc metadata toàn cục.
- Một số thao tác runtime cần đồng bộ toàn bộ Java threads.
- Một số thao tác quản lý VM hoặc code cần điều kiện toàn cục.

Không phải mọi GC đều dừng toàn bộ ứng dụng trong toàn bộ thời gian thu gom. Collector concurrent có thể thực hiện nhiều pha trong khi application threads tiếp tục chạy, nhưng vẫn có thể có các pha ngắn cần global safepoint.

### 2.1. Safepoint không có nghĩa mỗi thread phải đứng ở cùng một dòng Java

Safepoint là trạng thái mà JVM có thể dừng hoặc kiểm tra thread an toàn theo quy tắc runtime. Với compiled code, JVM dùng metadata và safepoint polls để biết trạng thái register/reference cần thiết. Với interpreter, runtime có thông tin thực thi tương ứng.

Thread có thể đến safepoint ở các điểm khác nhau trong chương trình. Không cần tất cả thread đang ở cùng một method hoặc cùng một bytecode index.

### 2.2. Stop-the-world là khoảng dừng application threads

Trong global safepoint, VM operation chạy khi các Java threads liên quan đã phối hợp đến trạng thái an toàn. Thời gian pause quan sát được có thể gồm thời gian đồng bộ để các thread đến safepoint, thời gian thực hiện VM operation và các pha cleanup/đồng bộ liên quan.

Khi đọc log, cần phân biệt:

- **Time to safepoint / synchronization time:** thời gian đưa các thread đến trạng thái cần thiết.
- **VM operation time:** thời gian thực hiện công việc của VM trong safepoint.
- **Total pause:** khoảng thời gian ứng dụng bị ảnh hưởng bởi safepoint theo cách log/runtime báo cáo.

Tên trường và cách tính phụ thuộc JDK. Một pause dài có thể do thread đến safepoint chậm, do VM operation lâu, hoặc cả hai.

## 3. Thread-local handshake là gì?

Thread-local handshake là giao thức nội bộ của HotSpot để thực hiện một callback hoặc thao tác trên một thread mục tiêu mà không cần dừng tất cả Java threads tại một global safepoint.

JEP 312 giới thiệu cơ chế này trong HotSpot từ JDK 10. Ý tưởng chính là biến một số thao tác từng cần global safepoint thành thao tác có thể nhắm tới từng Java thread. JVM theo dõi trạng thái handshake của thread và phối hợp để callback được thực hiện trong một trạng thái an toàn.

Ở mức khái niệm, một handshake có các thành phần:

1. **Requester:** thành phần runtime yêu cầu thao tác.
2. **Target thread:** Java thread cần thực hiện hoặc tham gia thao tác.
3. **Handshake operation/closure:** phần công việc được yêu cầu thực hiện.
4. **Poll hoặc state transition:** cơ hội để target thread nhận biết request và xử lý nó an toàn.
5. **Completion/acknowledgement:** tín hiệu cho biết thao tác đã hoàn tất theo giao thức.

Handshake không phải message Java được gửi qua queue thông thường. Nó là cơ chế phối hợp nội bộ của VM, có quy tắc riêng về thread state, synchronization và callback.

### 3.1. Sơ đồ vòng đời handshake

```mermaid
sequenceDiagram
    participant R as Runtime requester
    participant T as Target Java thread
    participant O as Other Java threads
    R->>T: Đăng ký handshake request
    Note over O: Các thread không liên quan tiếp tục chạy
    T->>T: Đến handshake poll / trạng thái phù hợp
    T->>T: Thực hiện callback an toàn
    T-->>R: Acknowledge hoàn tất
    R->>R: Tiếp tục công việc phụ thuộc kết quả
```

Đây là luồng khái niệm. Implementation có thể thực hiện callback trên target thread hoặc xử lý thay mặt target trong một số trạng thái native an toàn; requester cũng có thể phải phối hợp nhiều target nếu thao tác nhắm đến một tập thread.

### 3.2. Handshake chỉ ảnh hưởng thread mục tiêu theo phạm vi yêu cầu

Nếu một thao tác chỉ nhắm đến thread A, các thread B và C không cần dừng chỉ vì A đang xử lý handshake. Đây là khác biệt quan trọng so với global safepoint.

Tuy vậy, nếu một tác vụ cần xử lý từng thread trong toàn bộ thread set, runtime có thể thực hiện nhiều handshake riêng hoặc chọn global safepoint nếu thao tác cần một trạng thái nhất quán đồng thời trên toàn VM. Không nên suy luận rằng “handshake” luôn có nghĩa chỉ một thread bị ảnh hưởng trong mọi tình huống.

## 4. Cơ chế request, poll và acknowledgement

HotSpot theo dõi trạng thái handshake ở mức thread. Requester đặt yêu cầu cho target; target cần nhận biết yêu cầu tại một điểm mà runtime có thể xử lý callback an toàn.

Một luồng khái quát:

1. Requester tạo handshake operation và xác định target.
2. JVM đánh dấu target có handshake đang chờ.
3. Target đến điểm kiểm tra phù hợp, chẳng hạn handshake/safepoint poll hoặc chuyển trạng thái qua ranh giới Java/native.
4. Runtime điều phối callback theo giao thức.
5. Target hoặc thành phần runtime thực hiện thay mặt target hoàn tất thao tác.
6. Trạng thái request được cập nhật và requester được thông báo/cho phép tiếp tục.

Các chi tiết cấu trúc dữ liệu, memory barriers, lock và trạng thái handshake là implementation detail của HotSpot; không phải API mà ứng dụng Java có thể phụ thuộc.

### 4.1. Vì sao cần poll?

Một thread đang chạy Java code không thể bị runtime tùy ý chèn callback vào giữa mọi instruction mà không xét đến trạng thái register, stack và invariant runtime. Poll là điểm phối hợp để JVM nhận biết request khi trạng thái thực thi có thể được xử lý an toàn.

Compiled code có thể chứa poll ở các vị trí do compiler/runtime bố trí. Interpreter cũng có cơ chế kiểm tra trạng thái tương ứng. Vì vậy, handshake latency có thể phụ thuộc vào thời điểm target đến poll phù hợp.

### 4.2. Requester có thể phải chờ

Thread-local không đồng nghĩa không blocking. Requester có thể phải chờ target acknowledge. Nếu target đang chạy một đoạn code dài ít poll, bị giữ trong native call hoặc bị scheduler trì hoãn, handshake có thể mất thời gian.

Do đó, khi điều tra latency, hãy hỏi:

- Target thread nào đang được yêu cầu?
- Target đang chạy Java, block, park hay ở native state?
- Nó có đến điểm xử lý handshake kịp thời không?
- Requester chờ bao lâu và có nhiều target cùng lúc không?
- Callback có làm công việc dài hoặc chờ tài nguyên khác không?

## 5. Thread đang chạy Java, đang block và đang ở native state

Khả năng xử lý handshake phụ thuộc trạng thái target. Cần phân biệt các trường hợp thay vì giả định mọi thread đều nhận request theo cùng một cách.

### 5.1. Target đang chạy Java code

Target có thể nhận handshake tại điểm poll thích hợp. Khi xử lý callback, nó thực hiện thao tác theo quy tắc runtime rồi tiếp tục application code.

Một vòng lặp compiled dài vẫn cần có cơ hội poll theo quy tắc compiler/JVM. Nếu target không đến điểm xử lý trong thời gian dự kiến, requester phải chờ lâu hơn.

### 5.2. Target đang chờ hoặc bị park

Một thread có thể đang chờ monitor, condition, queue hoặc một sự kiện khác. Tùy trạng thái và implementation, VM có thể xử lý handshake khi thread chuyển trạng thái hoặc khi nó được đánh thức/đi qua điểm phối hợp phù hợp.

Không nên khẳng định mọi thread `WAITING` hoặc `BLOCKED` đều lập tức hoàn tất handshake. Trạng thái Java-level trong thread dump không cung cấp đủ chi tiết về handshake protocol.

### 5.3. Target đang ở native code

JNI hoặc native/foreign code có thể giữ thread ngoài vùng thực thi Java trong một khoảng thời gian. Khi thread đang ở native state, VM có thể có cách xử lý handshake thay mặt target nếu trạng thái native và loại operation cho phép; hoặc cần chờ target quay lại vùng runtime có thể phối hợp.

Khả năng này phụ thuộc operation và implementation. Không phải callback nào cũng có thể chạy an toàn trên VM thread thay cho target, đặc biệt nếu callback cần truy cập trạng thái chỉ hợp lệ khi target đang ở Java state.

Nếu native call kéo dài, hãy kiểm tra native stack, JNI transition và thời gian quay lại Java. Handshake không phải cơ chế cưỡng bức dừng một native library bất kỳ tại instruction tùy ý.

## 6. Handshake và global safepoint khác nhau thế nào?

| Tiêu chí | Global safepoint | Thread-local handshake |
|---|---|---|
| Phạm vi | Phối hợp toàn bộ Java threads liên quan đến VM operation. | Nhắm tới một thread hoặc một tập thread cụ thể. |
| Mục tiêu | Đạt trạng thái nhất quán toàn cục. | Thực hiện thao tác cục bộ theo thread mà không dừng toàn VM. |
| Application threads không liên quan | Phải đến trạng thái safepoint trong khoảng phối hợp. | Có thể tiếp tục chạy. |
| Cơ chế | Safepoint coordination và polls trên các thread. | Request/handshake state, target poll/transition và acknowledgement. |
| Latency | Phụ thuộc thread chậm nhất đến safepoint và VM operation. | Phụ thuộc target thread(s), poll/transition và callback. |
| Phù hợp | GC/global metadata hoặc thao tác yêu cầu trạng thái toàn cục. | Tác vụ có thể hoàn thành an toàn trên từng thread riêng lẻ. |
| Tác động | Có thể tạo stop-the-world pause. | Tránh global pause cho thao tác cục bộ, nhưng target/requester vẫn có thể chịu chi phí. |

Một handshake có thể diễn ra trong lúc các thread khác tiếp tục application code. Một global safepoint có thể vẫn cần thiết cho một thao tác lớn hơn. Hai cơ chế giải quyết hai phạm vi phối hợp khác nhau.

## 7. Khi nào handshake hữu ích?

Handshake phù hợp với công việc mà runtime chỉ cần trạng thái của thread mục tiêu hoặc có thể xử lý độc lập từng thread.

Các ví dụ ở mức khái niệm gồm:

- Kiểm tra hoặc xử lý một phần trạng thái gắn với một Java thread.
- Thực hiện công việc thread-local trong runtime mà không cần dừng mọi thread.
- Một số thao tác stack inspection hoặc quản lý trạng thái thread được HotSpot triển khai bằng handshake.
- Phối hợp cập nhật metadata/trạng thái chỉ liên quan đến target thread khi operation cho phép.
- Các cơ chế runtime cần phản hồi từ một thread cụ thể trước khi requester tiếp tục.

JEP 312 đưa ra cơ chế nền tảng để giảm các global safepoints không cần thiết cho một số thao tác. Các use case chính xác thay đổi theo phiên bản HotSpot và tính năng runtime; không nên coi mọi ví dụ trên là cam kết rằng một API công khai cụ thể sẽ phát sinh handshake có thể quan sát trực tiếp.

### 7.1. Khi nào không nên dùng handshake thay safepoint?

Nếu operation cần:

- Quan sát đồng thời toàn bộ object graph hoặc heap trong một trạng thái nhất quán.
- Thực hiện thay đổi toàn cục mà mọi Java thread phải phối hợp.
- Bảo đảm không có thread nào đang truy cập một cấu trúc chung trong suốt operation.
- Thực hiện một VM operation mà implementation yêu cầu global safepoint.

thì thread-local handshake đơn lẻ không đủ. JVM phải dùng cơ chế global coordination phù hợp.

## 8. Handshake không phải Java synchronization primitive

Các cơ chế dưới đây đều có thể liên quan đến phối hợp thread nhưng không tương đương nhau:

| Cơ chế | Ai sử dụng? | Mục tiêu |
|---|---|---|
| `synchronized` | Ứng dụng Java và JVM | Bảo vệ critical section và tạo happens-before qua monitor. |
| `volatile` | Ứng dụng Java và JVM | Bảo đảm visibility/ordering theo JMM cho field. |
| `LockSupport.park/unpark` | Ứng dụng và concurrent utilities | Park/unpark thread theo permit. |
| `Thread.interrupt()` | Ứng dụng Java | Báo hiệu interruption theo semantics của Java thread. |
| Global safepoint | JVM runtime | Phối hợp toàn cục để thực hiện VM operation an toàn. |
| Thread-local handshake | JVM runtime, đặc biệt HotSpot | Phối hợp một thread hoặc một tập thread cho tác vụ nội bộ. |
| OS context switch | Hệ điều hành | Chuyển CPU từ một OS thread sang thread khác. |

Handshake không thay thế `volatile` hay `synchronized` trong code ứng dụng. Việc JVM hoàn tất một handshake nội bộ không tự tạo ra một hợp đồng publication cho các biến Java của ứng dụng ngoài các semantics mà API/JMM công khai quy định.

## 9. Handshake không phải context switch

Một handshake có thể yêu cầu thread xử lý callback, nhưng điều đó không có nghĩa OS scheduler phải chuyển CPU sang một thread khác. Target có thể xử lý handshake trong chính luồng thực thi của nó khi đến poll.

Ngược lại, requester có thể block chờ target; OS scheduler có thể chuyển CPU sang thread khác trong thời gian đó. Đây là hệ quả scheduling, không phải định nghĩa của handshake.

Với virtual threads, việc mount/unmount lên carrier là một cơ chế JVM khác. Không nên đếm một handshake request, một Java method call, một virtual-thread mount hay một OS context switch như cùng một loại sự kiện.

## 10. Callback của handshake cần giới hạn gì?

Handshake callback là code nội bộ của VM và phải tuân thủ các invariant runtime. Nó không phải chỗ để chạy logic ứng dụng tùy ý hoặc chờ vô hạn.

Các nguyên tắc thiết kế ở mức khái niệm:

- **Ngắn gọn:** giữ callback nhỏ để target sớm tiếp tục application work.
- **Không block không cần thiết:** tránh chờ I/O, lock ứng dụng hoặc callback khác.
- **Tôn trọng thread affinity:** một số trạng thái chỉ hợp lệ khi thao tác được thực hiện trên target thread.
- **Không giả định global quiescence:** thread khác vẫn có thể chạy và thay đổi shared state.
- **Xác định rõ dữ liệu cần bảo vệ:** nếu callback cần dữ liệu chia sẻ, dùng cơ chế đồng bộ phù hợp ngoài handshake protocol.
- **Xử lý completion rõ ràng:** requester cần biết operation hoàn tất, thất bại hoặc không còn áp dụng.

Các quy tắc cụ thể về allocation, locking và trạng thái Java/VM phụ thuộc loại closure và implementation; callback nội bộ không thể suy rộng thành một hợp đồng Java chung.

## 11. Handshake và nhiều target threads

Một yêu cầu có thể cần tác động đến nhiều thread, nhưng vẫn có thể được triển khai như các handshake thread-local nếu operation cho phép xử lý độc lập.

Ví dụ khái niệm: runtime cần kiểm tra một trạng thái local trên từng thread trong tập worker. Nó có thể gửi handshake đến từng worker, chờ mỗi worker hoàn tất và tổng hợp kết quả.

Điều này khác với global safepoint:

- Các target có thể xử lý ở các thời điểm khác nhau.
- Thread không nằm trong tập target không cần dừng.
- Snapshot tổng hợp không nhất thiết phản ánh cùng một thời điểm toàn cục.
- Nếu yêu cầu tính nhất quán đồng thời giữa mọi thread, phải dùng giao thức khác hoặc global safepoint.

Đây là một trade-off quan trọng: handshake giảm phạm vi dừng nhưng không tự tạo một snapshot nhất quán toàn VM.

## 12. Tại sao handshake vẫn có latency?

Thread-local handshake tránh dừng các thread không liên quan, nhưng vẫn chịu các giới hạn thực thi:

1. **Target chưa đến poll:** request phải chờ đến điểm xử lý thích hợp.
2. **Target bị scheduler trì hoãn:** thread không được cấp CPU thì không thể tự xử lý callback ở Java state.
3. **Native call kéo dài:** target có thể ở native state và operation cần chờ transition hoặc cách xử lý thay mặt phù hợp.
4. **Callback mất thời gian:** thao tác nội bộ có thể cần đọc stack, cập nhật state hoặc đồng bộ với cấu trúc khác.
5. **Nhiều target:** requester phải chờ target chậm nhất hoặc tập hợp kết quả theo giao thức.
6. **Contention:** lock hoặc tài nguyên runtime khác có thể làm chậm request/completion.

Vì thế, handshake latency cao không đồng nghĩa global safepoint pause cao. Cần xác định loại cơ chế đang chờ và target thread cụ thể.

## 13. Quan sát safepoint và handshake trong HotSpot

Không phải mọi JDK đều cung cấp một log public đơn giản liệt kê mọi handshake request/ack. Một số thông tin có thể xuất hiện trong diagnostic logging, JFR hoặc công cụ nội bộ tùy build. Bắt đầu bằng cách kiểm tra khả năng của đúng runtime.

### 13.1. Xác nhận JDK và flags

```bash
java -version
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
```

Đảm bảo `jcmd` đang attach đúng process và tương thích với JDK mục tiêu. Một service có thể dùng JDK khác với terminal mặc định.

### 13.2. Kiểm tra unified logging tags

HotSpot hỗ trợ unified logging từ JDK 9. Trước khi chọn tag, xem danh sách trên runtime:

```bash
java -Xlog:help
```

Để quan sát global safepoint:

```bash
java -Xlog:safepoint=info -jar app.jar
```

Khi cần chi tiết hơn và tag có trên build:

```bash
java -Xlog:safepoint*=debug -jar app.jar
```

Log safepoint cho biết các lần global safepoint và thông tin liên quan theo cấu hình. Nó không nên được hiểu là một bản ghi đầy đủ của mọi thread-local handshake. Tag, level và chi tiết thay đổi theo JDK build; hãy dùng `-Xlog:help` để xác nhận.

### 13.3. Đọc log safepoint

Một dòng log minh họa có thể báo thời gian đồng bộ, thời gian VM operation và tổng thời gian pause. Khi phân tích:

- So sánh nhiều sự kiện thay vì chỉ một pause.
- Tách thời gian chờ thread đến safepoint khỏi thời gian operation.
- Kiểm tra thread có native call dài hoặc loop ít poll không.
- Đối chiếu với GC log để biết safepoint gắn với GC hay VM operation khác.
- Không quy mọi pause thành “GC chậm”.

### 13.4. Dùng JFR

Java Flight Recorder có thể ghi các sự kiện liên quan safepoint, thread, park, monitor và runtime activity tùy JDK/profile. Event có sẵn và tên field có thể khác nhau. Hãy kiểm tra metadata trước:

```bash
jfr metadata recording.jfr
jfr summary recording.jfr
```

Nếu recording có các event safepoint, có thể in chúng bằng:

```bash
jfr print --events jdk.SafepointBegin,jdk.SafepointEnd recording.jfr
```

Chỉ dùng tên event có trong metadata của runtime/file thực tế. Không giả định mọi phiên bản đều ghi một event riêng cho từng thread-local handshake. Nếu không có event handshake chuyên biệt, dùng JFR để tương quan thread state, park, monitor và global safepoint, đồng thời kiểm tra diagnostic logging của build.

### 13.5. Thread dump

Lấy thread dump:

```bash
jcmd <pid> Thread.print -l
```

Thread dump giúp xem thread nào đang chạy, blocked, waiting, park hoặc ở native frame tại thời điểm chụp. Nó không phải nhật ký handshake và không trực tiếp chứng minh target đang có handshake request.

Chụp nhiều dump cách nhau một khoảng ngắn có thể giúp phát hiện một thread liên tục mắc kẹt trong native call hoặc một loop dài. Hãy ghép kết quả với JFR/log để xác định mối liên hệ.

## 14. Quy trình điều tra khi một tác vụ runtime bị chậm

Giả sử một thao tác nội bộ cần xử lý trạng thái của một thread nhưng mất nhiều thời gian. Hãy điều tra theo trình tự:

1. **Xác nhận loại pause:** đây là global safepoint, handshake wait hay application-level blocking?
2. **Ghi nhận runtime:** JDK vendor/build, VM flags, collector, OS và container limits.
3. **Thu global safepoint log:** xác định có pause toàn cục xảy ra trong cùng khoảng thời gian không.
4. **Thu JFR:** ghi thread activity, park, monitor, CPU samples và các event runtime khả dụng.
5. **Lấy nhiều thread dumps:** xác định target có ở Java code, native call, monitor wait hay park.
6. **Xác định target set:** thao tác nhắm đến một thread hay nhiều thread? Thread không liên quan có tiếp tục chạy không?
7. **Kiểm tra poll/transition:** target có cơ hội nhận request không, có bị scheduler trì hoãn hoặc ở native state kéo dài không?
8. **Đánh giá callback:** công việc nội bộ có dài hoặc chờ lock/tài nguyên khác không?
9. **Đối chiếu application metrics:** latency, throughput, CPU và tail latency thay đổi thế nào?
10. **Tái hiện có kiểm soát:** giữ nguyên workload và chỉ thay một yếu tố để kiểm chứng giả thuyết.

### 14.1. Dấu hiệu và giả thuyết

| Quan sát | Giả thuyết cần kiểm tra |
|---|---|
| Global safepoint pause dài | Thread đến safepoint chậm hoặc VM operation lâu. |
| Safepoint log không có pause tương ứng nhưng một thao tác chờ lâu | Có thể là handshake/thread-local coordination hoặc blocking khác; cần xác định target và diagnostic evidence. |
| Một thread ở native frame lâu | Native call kéo dài hoặc transition về Java chậm. |
| Một thread CPU-bound trong loop | Kiểm tra poll placement, compiler/runtime behavior và scheduling. |
| Nhiều thread `BLOCKED` trên cùng monitor | Lock contention có thể làm chậm target hoặc requester. |
| Thread dump thay đổi nhưng latency vẫn cao | Cần JFR/OS metrics để phân biệt scheduling, CPU saturation và I/O wait. |
| GC log có pause cùng thời điểm | Kiểm tra liệu pause đó có thực sự giải thích latency hay chỉ trùng thời điểm. |

Các quan sát chỉ tạo giả thuyết. Không có global safepoint log không chứng minh chắc chắn một handshake đã xảy ra; có thể thao tác chậm do lock, native call, scheduler hoặc một cơ chế khác.

## 15. Ví dụ tình huống: chỉ cần kiểm tra một worker

Giả sử một runtime quản lý bốn worker Java threads: A, B, C và D. Một thao tác chẩn đoán chỉ cần lấy trạng thái local của worker B.

Nếu dùng global safepoint, cả A, B, C và D phải tham gia quá trình phối hợp dừng an toàn, dù chỉ B là đối tượng cần kiểm tra. Nếu dùng thread-local handshake, runtime có thể yêu cầu B thực hiện callback và chờ B acknowledge; A, C và D tiếp tục chạy.

```mermaid
flowchart TB
    R[Runtime yêu cầu kiểm tra worker B]
    R --> H[Thread-local handshake đến B]
    H --> B[Worker B xử lý callback tại điểm an toàn]
    H --> A[Worker A tiếp tục chạy]
    H --> C[Worker C tiếp tục chạy]
    H --> D[Worker D tiếp tục chạy]
    B --> ACK[Worker B acknowledge]
    ACK --> R2[Requester tiếp tục]
```

Điểm cần chú ý: trạng thái tổng hợp sau khi B hoàn tất không phải snapshot đồng thời của A, B, C và D. Trong lúc B xử lý callback, A/C/D có thể đã thay đổi state. Nếu yêu cầu là snapshot nhất quán của toàn bộ worker set, handshake riêng B không đủ.

## 16. Handshake, GC và stack processing

GC cần biết object nào còn reachable từ roots, trong đó có các reference được giữ trong thread execution state. Các collector có chiến lược khác nhau về thời điểm và cách phối hợp thread.

Global safepoint có thể được dùng ở những pha cần trạng thái thread/heap nhất quán. Một số thao tác thread-local liên quan stack hoặc thread state có thể tận dụng handshake để tránh dừng toàn bộ ứng dụng. Nhưng không nên kết luận mọi GC root scan đều được thực hiện bằng handshake hoặc mọi collector đều dùng cùng một giao thức.

Các yếu tố cần phân biệt:

- **GC root processing:** xác định các điểm bắt đầu của object graph.
- **Stack walking:** duyệt trạng thái frame/reference của một thread.
- **Handshake:** phối hợp để thao tác trên target thread ở trạng thái an toàn.
- **Safepoint:** trạng thái phối hợp toàn cục cho VM operation.
- **Concurrent GC phase:** collector chạy đồng thời với application threads theo thuật toán riêng.

Một runtime có thể dùng kết hợp các cơ chế trên. Chi tiết phụ thuộc collector, JDK và operation cụ thể.

## 17. Các giới hạn và rủi ro khi diễn giải

- Handshake chỉ nhắm tới target nhưng requester vẫn có thể phải chờ.
- Một thao tác cần nhiều target có thể có tổng latency gần với target chậm nhất hoặc phụ thuộc cách runtime gom kết quả.
- Handshake không tự tạo snapshot nhất quán toàn VM.
- Thread dump không cho biết trực tiếp mọi request/ack nội bộ.
- Safepoint log không nhất thiết ghi mọi handshake.
- JFR event set thay đổi theo JDK và recording profile.
- Native code có thể làm chậm transition và giới hạn khả năng thực hiện callback.
- Callback dài hoặc phụ thuộc lock có thể tạo latency ngoài dự kiến.
- Handshake không thay thế synchronization trong ứng dụng.
- Tên và chi tiết implementation của HotSpot không phải bảo đảm của mọi JVM vendor.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Handshake là một global safepoint nhỏ. | Handshake nhắm tới thread cụ thể; các thread không liên quan có thể tiếp tục chạy. |
| Handshake luôn tức thời vì chỉ tác động một thread. | Target vẫn cần đến poll/transition phù hợp; requester có thể phải chờ. |
| Handshake thay thế hoàn toàn safepoint. | Operation cần trạng thái nhất quán toàn cục vẫn có thể cần global safepoint. |
| Handshake là `Thread.interrupt()`. | Interrupt là tín hiệu Java-level; handshake là cơ chế phối hợp nội bộ JVM. |
| Handshake là `volatile` hoặc `synchronized`. | Chúng có semantics JMM cho ứng dụng; handshake là protocol runtime riêng. |
| Một handshake request đồng nghĩa OS context switch. | Target có thể xử lý callback trong chính luồng thực thi của nó; context switch là quyết định scheduler. |
| Thread dump hiển thị handshake request đang chờ. | Thread dump chủ yếu hiển thị stack/state; không phải nhật ký đầy đủ handshake protocol. |
| Không có safepoint log thì chắc chắn không có handshake. | Log global safepoint và handshake không đồng nghĩa; cần diagnostic evidence khác. |
| Một loạt handshake riêng tạo snapshot toàn cục nhất quán. | Target có thể được xử lý ở các thời điểm khác nhau; thread khác vẫn chạy. |
| Callback handshake có thể chạy logic ứng dụng tùy ý. | Callback nội bộ phải tuân thủ invariant và trạng thái an toàn của VM. |
| Mọi thread trong native code đều được xử lý ngay bởi VM thread. | Cách xử lý phụ thuộc trạng thái native và loại operation; có trường hợp phải chờ transition. |

## 19. Checklist chẩn đoán

Khi nghi ngờ handshake hoặc safepoint gây chậm, hãy kiểm tra:

1. JDK vendor/build và HotSpot version có được ghi nhận chính xác không?
2. Có global safepoint trong đúng khoảng thời gian xảy ra latency không?
3. Thời gian pause chủ yếu nằm ở synchronization hay VM operation?
4. Thao tác runtime đang nhắm tới một thread, một tập thread hay toàn VM?
5. Target thread đang chạy Java, native, blocked hay parked?
6. Có nhiều thread dumps để xác định trạng thái kéo dài không?
7. JFR có thread/park/monitor/CPU events cần thiết không?
8. Event metadata và logging tags có thực sự được hỗ trợ trên JDK này không?
9. Callback hoặc target có bị lock contention hay scheduler delay không?
10. Kết luận có phân biệt handshake, safepoint, blocking và OS context switch không?
11. Có application metrics để xác nhận tác động tới latency/throughput không?
12. Nếu thay đổi flags hoặc workload, đã thay một yếu tố mỗi lần và ghi lại baseline chưa?

## 20. Tự kiểm tra

**Tình huống 1:** Runtime cần kiểm tra trạng thái riêng của worker B. Vì sao handshake có thể phù hợp hơn global safepoint?

**Gợi ý:** Chỉ B cần tham gia; các Java threads khác có thể tiếp tục chạy, giảm phạm vi phối hợp dừng toàn VM.

**Tình huống 2:** Requester gửi handshake đến B nhưng B đang chạy một vòng lặp dài. Vì sao requester có thể phải chờ?

**Gợi ý:** B cần đến điểm poll hoặc trạng thái phù hợp để nhận và xử lý request; scheduler cũng có thể trì hoãn B.

**Tình huống 3:** B đang ở native call kéo dài. Có thể khẳng định callback sẽ chạy ngay trên VM thread không?

**Gợi ý:** Không. Khả năng thực hiện thay mặt target phụ thuộc trạng thái native và loại operation; một số trường hợp cần chờ transition về trạng thái phù hợp.

**Tình huống 4:** Runtime handshake lần lượt A, B và C để đọc counter của từng thread. Kết quả có phải snapshot đồng thời không?

**Gợi ý:** Không. Các thread khác vẫn chạy giữa các lần handshake; giá trị được lấy ở những thời điểm khác nhau.

**Tình huống 5:** Global safepoint log không có pause nhưng một diagnostic operation vẫn mất nhiều thời gian. Có thể kết luận không liên quan JVM coordination không?

**Gợi ý:** Không. Có thể là thread-local handshake, lock contention, native transition hoặc scheduler delay; cần thêm evidence.

**Tình huống 6:** Handshake có thay thế `volatile` khi publish dữ liệu giữa hai thread ứng dụng không?

**Gợi ý:** Không. Dùng các cơ chế JMM công khai như volatile, monitor hoặc concurrent utilities.

**Tình huống 7:** Vì sao một GC operation toàn cục vẫn có thể cần safepoint dù HotSpot hỗ trợ handshake?

**Gợi ý:** Handshake chỉ phối hợp target threads; operation cần trạng thái nhất quán toàn heap/thread set có phạm vi lớn hơn.

## Kết luận

Thread-local handshake cho phép HotSpot phối hợp một thao tác với một thread hoặc một tập thread cụ thể mà không phải luôn dừng toàn bộ Java threads. Requester đăng ký operation, target nhận request tại poll hoặc transition phù hợp, callback được thực hiện theo trạng thái an toàn và completion được acknowledge. Cơ chế này giảm phạm vi phối hợp so với global safepoint, nhưng vẫn có latency do target chưa đến poll, native call, scheduler hoặc callback. Handshake không tạo snapshot toàn VM, không thay thế safepoint cho operation toàn cục và không phải synchronization primitive của ứng dụng. Khi chẩn đoán, hãy ghép safepoint log, JFR, thread dump, runtime version và OS/application metrics để xác định đúng cơ chế đang chờ.

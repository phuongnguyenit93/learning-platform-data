# Những hoạt động VM có thể yêu cầu phối hợp toàn bộ luồng

JVM không chỉ thực thi bytecode của từng thread. Runtime còn phải thực hiện các công việc quản lý toàn tiến trình như thu gom bộ nhớ, deoptimization, thay đổi metadata lớp, kiểm tra trạng thái thread và một số thao tác chẩn đoán. Có những công việc cần một thời điểm mà các Java thread không tiếp tục chạy code ứng dụng để VM quan sát hoặc thay đổi trạng thái nhất quán. HotSpot gọi điểm phối hợp đó là **safepoint**.

Không phải mọi công việc của VM đều cần dừng toàn bộ Java thread. Một số thao tác chỉ cần phối hợp với một thread cụ thể, dùng cơ chế **handshake**. Handshake cho phép VM yêu cầu một thread thực hiện hoặc xác nhận một thao tác tại điểm an toàn của chính thread đó mà không nhất thiết đưa toàn bộ tiến trình vào global safepoint.

Hiểu sự khác nhau giữa safepoint và handshake giúp giải thích vì sao một thao tác nhỏ đôi khi làm cả ứng dụng tạm dừng, vì sao thời gian chờ tới safepoint (time to safepoint) có thể lớn hơn thời gian VM operation, và vì sao một số thao tác thread-local có thể tránh global stop-the-world. Đây là kiến thức nền tảng khi đọc log GC, JFR, thread dump và điều tra latency trong JVM.

## 1. Vì sao VM cần phối hợp với thread?

Một Java thread có thể đang thực thi bytecode, chạy mã JIT, giữ reference trong register, cập nhật object trên heap hoặc đi qua một vùng mã native. Trong khi đó, VM có thể cần:

- Di chuyển hoặc kiểm tra object trong heap.
- Quét stack để tìm GC roots.
- Thay đổi trạng thái compiled code hoặc deoptimize frame.
- Cập nhật cấu trúc runtime có liên hệ với class, method hoặc thread.
- Thực hiện một thao tác chẩn đoán cần trạng thái thread nhất quán.
- Đồng bộ một thay đổi VM-wide mà các thread ứng dụng không được quan sát trạng thái nửa cũ, nửa mới.

Nếu VM đọc hoặc thay đổi trạng thái trong lúc thread khác đang sửa cùng dữ liệu, runtime có thể nhìn thấy trạng thái không nhất quán. Một cơ chế phối hợp xác định thời điểm thread dừng hoặc thực hiện callback giúp VM bảo vệ các invariant nội bộ.

### 1.1 Safepoint không phải một lệnh Java

Safepoint là khái niệm của JVM implementation. Ứng dụng không gọi một phương thức safepoint như API Java thông thường. Runtime đặt các điểm kiểm tra hoặc cơ chế tương đương vào đường thực thi để thread có thể nhận biết yêu cầu phối hợp và chuyển tới trạng thái an toàn.

Trong HotSpot, safepoint polling có thể xuất hiện ở các vị trí do compiler/runtime quản lý, chẳng hạn tại backedge của loop, method entry hoặc một số điểm chuyển tiếp. Cách bố trí cụ thể phụ thuộc compiler, phiên bản và kiến trúc.

### 1.2 Safepoint không đồng nghĩa mọi thread đều đang chạy

Khi VM yêu cầu global safepoint, các Java thread cần đạt trạng thái mà VM có thể kiểm tra an toàn. Một thread có thể:

- Đang chạy Java code và phải đi tới poll/điểm an toàn.
- Đang blocked hoặc waiting ở một trạng thái mà VM đã biết cách xử lý.
- Đang ở native code và được quản lý theo quy tắc chuyển trạng thái native/VM tương ứng.
- Đã dừng hoặc chưa được lập lịch.

Vì vậy, “dừng toàn bộ thread” thường là cách nói ngắn gọn cho việc phối hợp toàn bộ Java thread có liên quan. Nó không có nghĩa mọi OS thread trong tiến trình, kể cả thread native không thuộc phạm vi Java thread, đều phải dừng theo cùng một cách.

## 2. Safepoint là gì?

**Safepoint** là trạng thái hoặc thời điểm mà JVM có thể thực hiện một số thao tác VM với giả định các Java thread liên quan đã dừng ở vị trí an toàn. Trong HotSpot, khi một global safepoint được yêu cầu, VM điều phối các Java thread đi tới safepoint rồi thực hiện VM operation cần điều kiện đó.

Một global safepoint thường được liên hệ với stop-the-world (STW): các Java thread ứng dụng không tiếp tục thực thi Java code trong khoảng VM yêu cầu và duy trì safepoint. Tuy nhiên, không phải mọi công việc của GC hay mọi hoạt động VM đều diễn ra trong một STW duy nhất. Nhiều collector thực hiện phần lớn công việc concurrent, xen kẽ các pha STW ngắn.

### 2.1 Global safepoint theo từng bước

Quy trình khái quát:

1. Một thread VM yêu cầu thực hiện VM operation cần global safepoint.
2. VM yêu cầu các Java thread liên quan đi tới safepoint.
3. Các thread đang chạy Java code nhận yêu cầu tại safepoint poll hoặc điểm phối hợp tương đương.
4. Thread blocked/native được xử lý theo trạng thái và giao thức runtime.
5. Khi tất cả thread cần thiết đã an toàn, VM bắt đầu thao tác.
6. VM hoàn tất thao tác và giải phóng global safepoint.
7. Các Java thread tiếp tục thực thi.

~~~mermaid
sequenceDiagram
    participant VM as VM thread
    participant A as Java thread A
    participant B as Java thread B
    participant C as Java thread C

    VM->>A: Yêu cầu tới safepoint
    VM->>B: Yêu cầu tới safepoint
    VM->>C: Yêu cầu tới safepoint
    A->>VM: Đã tới điểm an toàn
    B->>VM: Đã tới điểm an toàn
    C->>VM: Đã ở trạng thái an toàn
    Note over VM: Thực hiện global VM operation
    VM-->>A: Rời safepoint
    VM-->>B: Rời safepoint
    VM-->>C: Rời safepoint
~~~

Sơ đồ mô tả ý tưởng phối hợp, không khẳng định VM gửi một message mạng hay mỗi thread có một lời gọi Java tường minh. Giao thức thực tế là chi tiết nội bộ của JVM.

### 2.2 Những công việc thường cần global safepoint

Một số ví dụ trong HotSpot có thể yêu cầu global safepoint:

- Một số pha của garbage collection, đặc biệt khi cần quét roots hoặc cập nhật trạng thái heap đồng bộ.
- Một số thao tác deoptimization hoặc xử lý dependency toàn VM.
- Class redefinition/retransformation trong các tình huống cần phối hợp trạng thái thực thi.
- Một số thao tác heap inspection hoặc diagnostic cần snapshot nhất quán.
- Một số thay đổi cấu trúc runtime hoặc thao tác VM-wide khác.

Không nên coi danh sách này là hợp đồng cố định cho mọi phiên bản hoặc mọi VM. Một thao tác cụ thể có thể được tối ưu hoặc chuyển sang cơ chế handshake ở bản dựng mới. Khi cần biết chính xác lệnh nào tạo safepoint trong runtime đang chạy, hãy kiểm tra log/JFR và tài liệu đúng phiên bản.

## 3. Safepoint polling và khả năng thread phản hồi

### 3.1 Polling là gì?

Thread đang chạy Java code cần một cách nhận biết VM đang yêu cầu safepoint. Trong HotSpot, compiler có thể tạo polling point vào mã máy. Khi không có yêu cầu, poll thường có chi phí nhỏ; khi VM yêu cầu, thread chuyển sang đường xử lý để báo đã tới trạng thái an toàn và chờ VM cho phép tiếp tục.

Một polling point không nhất thiết tương ứng một dòng bytecode hoặc một câu lệnh source. Compiler có thể đặt poll tại method entry, loop backedge hoặc vị trí phù hợp với yêu cầu runtime.

### 3.2 Vì sao loop dài có thể làm chậm safepoint?

Giả sử một thread chạy vòng lặp lớn hoặc một đoạn mã native-like rất dài mà không có điểm poll phù hợp. Khi VM yêu cầu safepoint, thread đó có thể mất thời gian mới đi tới điểm phối hợp tiếp theo. Các thread khác đã sẵn sàng nhưng VM vẫn phải chờ thread chậm nhất trong tập cần dừng.

Đây là một nguyên nhân khiến **time to safepoint** tăng. Không nhất thiết VM operation nặng; thời gian chờ có thể đến từ một thread chưa phản hồi.

### 3.3 Safepoint polling trong loop

HotSpot thường có cơ chế poll ở loop backedge để các vòng lặp nóng vẫn có cơ hội phản hồi yêu cầu safepoint. Nhưng không nên dựa vào một tần suất poll cụ thể như cam kết Java. JIT, compiler flags và cấu trúc loop ảnh hưởng cách đặt poll.

Một loop Java thông thường:

~~~java
long checksum = 0;
for (int i = 0; i < limit; i++) {
    checksum += transform(i);
}
~~~

Compiler có thể tối ưu loop, unroll hoặc vectorize một phần. Runtime vẫn phải giữ cơ chế để thread có thể phối hợp với VM theo các invariant cần thiết. Nếu loop chứa native method dài hoặc code JNI giữ thread trong native state, quy tắc phối hợp có thể khác.

## 4. Time to safepoint và thời gian ở safepoint

Khi đọc safepoint log, cần phân biệt:

- **Time to safepoint (TTSP):** thời gian từ lúc VM bắt đầu yêu cầu cho tới khi các thread cần thiết đã tới trạng thái an toàn.
- **Time at safepoint:** thời gian VM giữ global safepoint để thực hiện công việc.
- **Tổng thời gian ứng dụng bị ảnh hưởng:** có thể bao gồm thời gian chờ tới safepoint, thời gian ở safepoint và overhead xung quanh tùy cách đo.

Một VM operation rất ngắn vẫn có thể tạo một khoảng dừng dài nếu TTSP lớn. Ngược lại, thread có thể tới safepoint nhanh nhưng công việc bên trong safepoint mất nhiều thời gian.

| Quan sát | Nguyên nhân cần kiểm tra |
|---|---|
| TTSP cao, time-at-safepoint thấp | Một hoặc vài thread chậm tới poll; loop dài, native transition hoặc thread scheduling. |
| TTSP thấp, time-at-safepoint cao | VM operation thực sự tốn thời gian; GC phase, heap operation hoặc diagnostic. |
| Cả hai cao | Có thể vừa chậm phối hợp vừa có VM operation nặng. |
| Nhiều safepoint ngắn | Tần suất VM operation cao; cần xem loại operation và workload. |

Không nên gộp mọi con số thành “GC pause”. Safepoint có thể được yêu cầu bởi công việc khác GC; một số GC phase lại chạy concurrent ngoài khoảng safepoint.

## 5. Handshake là gì?

**Handshake** là cơ chế phối hợp nhắm tới một Java thread cụ thể. VM yêu cầu thread đó thực hiện một thao tác hoặc đi qua điểm an toàn của chính nó, trong khi các thread Java khác không nhất thiết phải dừng.

HotSpot giới thiệu thread-local handshakes trong JDK 10 qua JEP 312. Mục tiêu là cho phép một số thao tác trước đây có thể cần global safepoint được thực hiện theo phạm vi thread, giảm tác động dừng toàn tiến trình.

### 5.1 Handshake theo từng bước

1. VM xác định thread đích cần phối hợp.
2. VM gắn yêu cầu/callback với thread đó.
3. Thread đích nhận yêu cầu tại điểm phối hợp phù hợp.
4. Thread thực hiện thao tác thread-local hoặc xác nhận trạng thái.
5. Thread báo hoàn tất; VM tiếp tục công việc gọi.
6. Các Java thread không liên quan tiếp tục chạy trong phần lớn thời gian.

~~~mermaid
sequenceDiagram
    participant VM as VM thread
    participant A as Java thread A
    participant B as Java thread B
    participant C as Java thread C

    VM->>B: Yêu cầu handshake
    Note over A,C: Tiếp tục chạy nếu không có yêu cầu khác
    B->>B: Nhận callback tại điểm an toàn
    B-->>VM: Hoàn tất handshake
    VM->>VM: Tiếp tục thao tác
~~~

Handshake không có nghĩa VM có thể thực thi code tùy ý trên thread khác ở bất kỳ instruction nào. Callback vẫn phải tuân thủ giới hạn runtime, trạng thái thread và invariant của thao tác cụ thể.

### 5.2 Handshake không phải global safepoint thu nhỏ theo cùng semantics

Global safepoint yêu cầu phối hợp toàn bộ tập Java thread liên quan. Handshake chỉ nhắm một thread hoặc một tập thread được chỉ định. Một thao tác có thể dùng handshake cho mỗi thread lần lượt, nhưng điều đó không tự động tạo một snapshot toàn cục giống global safepoint.

Nếu yêu cầu cần tất cả thread ở cùng một trạng thái nhất quán, handshake đơn lẻ có thể không đủ. VM vẫn cần global safepoint hoặc một protocol khác bảo đảm invariant tương đương.

### 5.3 Những thao tác có thể phù hợp với handshake

Các thao tác thread-local có thể được triển khai bằng handshake, ví dụ:

- Một số hoạt động liên quan tới stack của một thread.
- Một số thao tác cập nhật hoặc kiểm tra trạng thái thread-local của runtime.
- Một số hoạt động cần thread đích tự thực hiện callback tại điểm an toàn.
- Một số thao tác chẩn đoán hoặc runtime maintenance đã được thiết kế để chạy theo thread.

Phạm vi chính xác phụ thuộc HotSpot/JDK. Không nên khẳng định một API cụ thể luôn dùng handshake; cách triển khai có thể đổi theo phiên bản và điều kiện thực thi.

## 6. So sánh global safepoint và handshake

| Đặc điểm | Global safepoint | Thread-local handshake |
|---|---|---|
| Phạm vi | Tập Java thread liên quan trên toàn VM. | Một thread hoặc tập thread được chọn. |
| Mục đích | Cho phép VM operation cần trạng thái toàn cục nhất quán. | Thực hiện/kiểm tra thao tác gắn với thread cụ thể. |
| Thread không liên quan | Thường phải dừng Java execution trong khoảng safepoint. | Có thể tiếp tục chạy. |
| Chi phí phối hợp | Có thể phụ thuộc thread chậm nhất trong tập cần dừng. | Thường giới hạn ở thread mục tiêu, nhưng vẫn có chi phí gửi/nhận và chờ. |
| Snapshot toàn cục | Có thể cung cấp điểm dừng chung cho thao tác cần invariant toàn VM. | Không tự tạo snapshot toàn cục. |
| Ví dụ | Một số GC phase hoặc VM operation toàn cục. | Một số thao tác stack/thread-local trong HotSpot. |

Điểm cốt lõi không phải handshake luôn nhanh hơn. Nếu thread đích bị kẹt trong native code hoặc không tới điểm phối hợp, handshake đó vẫn có thể chờ. Lợi ích là tránh dừng các thread không cần tham gia.

## 7. Safepoint, handshake và JMM là ba khái niệm khác nhau

Safepoint và handshake là cơ chế nội bộ để VM phối hợp thread. JMM quy định quan hệ bộ nhớ giữa các thao tác Java. Không được dùng việc “đã qua safepoint” làm cơ chế công bố dữ liệu nghiệp vụ giữa các thread.

Ví dụ, nếu thread A ghi field thường và thread B đọc field thường, việc một global safepoint tình cờ xảy ra giữa hai thao tác không phải cách ứng dụng tạo happens-before theo hợp đồng Java. Để công bố dữ liệu, hãy dùng volatile, monitor, atomic, thread lifecycle hoặc concurrent API có memory consistency effects.

| Cơ chế | Câu hỏi mà nó giải quyết |
|---|---|
| Safepoint | VM có thể dừng các Java thread liên quan để thực hiện VM operation toàn cục chưa? |
| Handshake | Một thread cụ thể đã thực hiện callback/đạt trạng thái cần thiết chưa? |
| Happens-before | Các thao tác ghi của thread này có được bảo đảm visible và ordered đối với thread kia không? |

Một ứng dụng không nên dựa vào chi tiết safepoint polling hoặc handshake để sửa data race. Các cơ chế đó có thể thay đổi giữa JVM implementation và phiên bản.

## 8. Những công việc VM có thể yêu cầu phối hợp

### 8.1 Garbage collection

Các collector hiện đại thường kết hợp pha STW với pha concurrent. Ví dụ, một collector có thể cần dừng thread để khởi tạo marking, xử lý remark hoặc thực hiện một số bước cập nhật/di chuyển; các pha khác chạy concurrent với ứng dụng.

Không phải mọi lần GC đều có một pause duy nhất, và không phải mọi VM operation đều là GC. Khi xem log, hãy nhận diện loại operation và phân biệt TTSP với thời gian xử lý ở safepoint.

### 8.2 Deoptimization và compiled code

JIT có thể tạo mã dựa trên giả định profiling hoặc dependency. Khi giả định không còn đúng, runtime có thể cần deoptimize frame đang chạy mã biên dịch. Việc khôi phục trạng thái frame, cập nhật dependency hoặc thực hiện một thao tác liên quan có thể cần phối hợp thread; cơ chế cụ thể phụ thuộc tình huống.

### 8.3 Class redefinition và instrumentation

Java instrumentation cho phép agent redefine/retransform class trong các giới hạn JVMTI/API. Runtime cần bảo đảm các thread không quan sát trạng thái metadata/code không nhất quán. Một số thao tác có thể cần global safepoint hoặc giao thức đồng bộ nội bộ.

### 8.4 Thread stack inspection và diagnostics

Một số thao tác cần lấy stack trace, kiểm tra frame hoặc quan sát trạng thái thread. Tùy API, JVM version và yêu cầu nhất quán, VM có thể dùng handshake, safepoint hoặc cơ chế khác. Không suy ra mọi thread dump đều luôn tạo global safepoint.

### 8.5 Runtime maintenance

VM có nhiều công việc nội bộ như cập nhật cấu trúc, xử lý dependency, quản lý code và thread state. Một số công việc cần global invariant; một số chỉ cần thread-local cooperation. Đây là lý do HotSpot có nhiều cơ chế phối hợp thay vì một lệnh dừng duy nhất cho mọi hoạt động.

## 9. Native code và thread không phản hồi

Thread có thể chuyển giữa Java state, VM state và native state. Khi VM yêu cầu safepoint hoặc handshake, cách xử lý thread đang ở native code phụ thuộc trạng thái và hợp đồng JNI/JVM.

Một native method dài không gọi JNI hoặc không quay về JVM có thể ảnh hưởng khả năng phối hợp trong một số tình huống. JNI cung cấp các quy tắc cho native code và một số hàm có thể gây safepoint/GC hoặc cho phép VM xử lý thread. Native code phải tuân thủ JNI specification, không giữ pointer tới object heap trái quy tắc và không chặn các transition cần thiết.

Nếu thread bị kẹt trong native call:

- Xác định thread state và native stack trong thread dump.
- Kiểm tra native library có đang chờ I/O, lock hoặc callback không.
- Kiểm tra thời gian native call và các JNI API được dùng.
- Xác minh thread có quay lại VM hoặc đi qua transition phù hợp không.
- Dùng profiler/OS tools để tìm native blocking nếu Java stack không đủ thông tin.

Không phải mọi thread native đều là blocker của safepoint. JVM có thể xem một số trạng thái native là an toàn theo giao thức runtime. Cần dùng log và tài liệu đúng implementation để kết luận thread nào đang trì hoãn thao tác.

## 10. Safepoint latency và ứng dụng

### 10.1 Stop-the-world ảnh hưởng latency như thế nào?

Trong global safepoint, Java application threads không tiếp tục xử lý request. Nếu pause xảy ra trong lúc service có traffic, request đang chờ có thể tăng latency. Một pause ngắn cũng có thể ảnh hưởng p99 nếu nó trùng với request nhạy thời gian hoặc làm hàng đợi tích tụ.

TTSP cũng có thể kéo dài khoảng từ lúc VM bắt đầu yêu cầu tới lúc operation bắt đầu. Một số log ghi nhận khoảng dừng ứng dụng theo cách tính bao gồm nhiều thành phần; cần đọc format của phiên bản JVM.

### 10.2 Safepoint frequency và pause duration

Hai chỉ số cần phân biệt:

- **Frequency:** số lần global safepoint xảy ra trong một khoảng thời gian.
- **Duration:** thời gian mỗi safepoint và phân bố của chúng.

Một ứng dụng có nhiều safepoint rất ngắn có thể chịu overhead tổng đáng kể. Một ứng dụng có ít safepoint nhưng mỗi lần kéo dài có thể tạo tail latency lớn.

### 10.3 Handshake cũng có chi phí

Handshake tránh dừng toàn bộ ứng dụng khi chỉ một thread cần phối hợp, nhưng không miễn phí. VM phải quản lý request/callback, thread mục tiêu phải nhận yêu cầu và có thể cần chờ thread đi tới poll. Nếu nhiều thread lần lượt cần handshake, tổng thời gian vẫn có thể đáng kể.

Không nên tối ưu chỉ bằng cách giảm số global safepoint mà bỏ qua handshake latency, thread scheduling, native blocking hoặc chi phí callback.

## 11. Đọc safepoint log trong HotSpot

HotSpot unified logging cung cấp tag safepoint trên các bản JDK hiện đại. Có thể bật log ở mức phù hợp:

~~~bash
java -Xlog:safepoint=info -jar service.jar
~~~

Khi cần thêm chi tiết, kiểm tra các tag/mức có sẵn:

~~~bash
java -Xlog:help
~~~

Một số bản dựng có thể hỗ trợ mức debug/trace hoặc tag thống kê bổ sung:

~~~bash
java -Xlog:safepoint*=debug -jar service.jar
~~~

Không phải mọi tag đều có ở mọi JDK. Log chi tiết có thể tạo nhiều dữ liệu và ảnh hưởng hiệu năng, nên bật trong khoảng điều tra có kiểm soát.

### 11.1 Đọc các mốc thời gian

Safepoint log của HotSpot thường cung cấp thông tin về lý do VM operation, thời gian đạt safepoint, thời gian ở safepoint và các pha đồng bộ/cleanup tùy phiên bản.

Khi đọc, hãy tìm:

1. Operation/reason nào yêu cầu safepoint?
2. TTSP có lớn không?
3. Time-at-safepoint có lớn không?
4. Có thread nào làm chậm quá trình đạt safepoint không?
5. Sự kiện có lặp lại theo chu kỳ GC, class loading, deoptimization hoặc diagnostic không?

Không cộng hoặc so sánh các cột thời gian khi chưa hiểu chúng có bao gồm nhau hay không. Format log thay đổi theo JDK.

### 11.2 Ví dụ cách diễn giải

Giả sử log cho thấy:

~~~text
Safepoint "Cleanup", Reaching safepoint: 1200 us, At safepoint: 300 us
~~~

Ví dụ minh họa này cho thấy thời gian chờ thread đạt safepoint lớn hơn thời gian VM giữ safepoint. Hướng điều tra đầu tiên là thread chưa phản hồi poll/transition, không phải mặc định VM operation cleanup nặng.

Ngược lại, nếu Reaching safepoint thấp nhưng At safepoint cao, hãy tìm công việc VM thực hiện trong khoảng dừng, chẳng hạn GC phase hoặc thao tác toàn cục.

Các con số trên chỉ để minh họa cách đọc; không phải output cố định của mọi HotSpot.

## 12. Quan sát bằng JFR và công cụ chẩn đoán

Java Flight Recorder có thể cung cấp các sự kiện liên quan safepoint trên một số JDK, ví dụ sự kiện bắt đầu/kết thúc safepoint hoặc trạng thái đồng bộ. Tên, schema và mức chi tiết phụ thuộc phiên bản.

Khởi động recording:

~~~bash
java -XX:StartFlightRecording=filename=safepoint.jfr,settings=profile,duration=120s -jar service.jar
~~~

Hoặc attach vào tiến trình:

~~~bash
jcmd <pid> JFR.start name=safepoint settings=profile duration=120s filename=safepoint.jfr
~~~

Sau đó mở recording trong Java Mission Control, tìm các event safepoint có sẵn và đối chiếu timestamp với GC, compilation, deoptimization, thread park và latency của ứng dụng.

Có thể xem summary:

~~~bash
jfr summary safepoint.jfr
~~~

Để kiểm tra event có tồn tại trong recording:

~~~bash
jfr metadata safepoint.jfr
~~~

Không giả định một tên event có sẵn trên mọi phiên bản. Nếu JFR không ghi event mong muốn, dùng unified logging hoặc công cụ được hỗ trợ bởi JDK hiện tại.

### 12.1 Kết hợp với thread dump

Thread dump giúp xác định:

- Thread nào đang RUNNABLE, BLOCKED, WAITING hoặc TIMED_WAITING.
- Thread nào đang ở native method hoặc native frame.
- Thread có stack dài trong loop hoặc đang chờ I/O/lock.
- Deadlock hoặc lock contention có liên quan.

Thread dump là snapshot tại một thời điểm và không tự chứng minh nguyên nhân safepoint latency. Hãy chụp nhiều dump cách nhau một khoảng hợp lý, đối chiếu thread identity và stack, rồi so sánh timestamp với safepoint log/JFR.

### 12.2 Công cụ jcmd

Một số lệnh hữu ích tùy JDK:

~~~bash
jcmd <pid> Thread.print
jcmd <pid> VM.info
jcmd <pid> JFR.check
~~~

Các lệnh diagnostic có thể có tác động khác nhau và một số thao tác có thể cần phối hợp VM. Không chạy liên tục với tần suất cao trong production nếu chưa đánh giá overhead.

## 13. Quy trình điều tra safepoint chậm

Khi service có pause hoặc tail latency bất thường, có thể đi theo quy trình:

1. **Xác nhận runtime:** ghi lại JDK vendor/version, VM implementation, collector và flags.
2. **Bật safepoint logging:** dùng -Xlog:safepoint=info; tăng verbosity có kiểm soát nếu cần.
3. **Phân tách thời gian:** đo TTSP riêng với time-at-safepoint.
4. **Xác định VM operation:** GC, cleanup, deoptimization, class redefinition hay diagnostic.
5. **Nếu TTSP cao:** tìm thread chậm phản hồi, loop dài, native call hoặc thread scheduling delay.
6. **Nếu time-at-safepoint cao:** điều tra pha VM operation, heap size/live set, GC roots hoặc công việc metadata liên quan.
7. **Đối chiếu JFR:** so sánh safepoint với GC, compilation, deoptimization, allocation và latency.
8. **Chụp thread dump khi phù hợp:** xác định stack/state của thread đáng nghi; không kết luận chỉ từ một snapshot.
9. **Thay đổi một yếu tố:** sửa native call, giảm operation frequency hoặc điều chỉnh cấu hình dựa trên bằng chứng.
10. **Đo lại:** so sánh pause distribution, TTSP, p95/p99, throughput và CPU trên workload đại diện.

### 13.1 Ví dụ: một loop làm TTSP tăng

Giả sử service có worker thread chạy một phép tính rất dài. GC log cho thấy một safepoint có TTSP cao nhưng time-at-safepoint ngắn. Thread dump/JFR cho thấy worker đang chạy một loop nóng.

Các câu hỏi:

- Thread có đi qua polling point phù hợp không?
- Loop có gọi native method hoặc giữ thread trong trạng thái đặc biệt không?
- Có CPU starvation khiến thread không được scheduler cấp CPU để phản hồi không?
- Có JIT compilation hoặc code shape bất thường làm poll placement thay đổi không?

Không nên tự ý thêm Thread.sleep() để ép thread phản hồi. Sleep không phải cơ chế safepoint và có thể làm thay đổi workload. Hãy xác định đường thực thi gây chậm, sau đó dùng API/runtime pattern phù hợp.

### 13.2 Ví dụ: VM operation dài

Nếu TTSP thấp nhưng time-at-safepoint cao và reason là GC operation, hãy xem GC log để tìm phase cụ thể, heap occupancy, số lượng roots, remembered set hoặc công việc collector liên quan. Nếu reason là class redefinition hoặc heap inspection, hãy xem công cụ/agent nào yêu cầu thao tác đó và tần suất sử dụng.

Không mặc định mọi safepoint dài đều là vấn đề GC; operation reason là đầu mối quan trọng.

## 14. Các hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Safepoint là một API Java mà ứng dụng gọi. | Đây là cơ chế nội bộ của JVM implementation. |
| Mọi VM operation đều dừng toàn bộ thread. | Một số thao tác có thể dùng handshake hoặc cơ chế thread-local. |
| Handshake là global safepoint nhỏ hơn. | Handshake nhắm thread cụ thể và không tự tạo snapshot toàn cục. |
| Khi VM yêu cầu safepoint, mọi thread dừng ngay lập tức. | VM phải đợi các thread liên quan đạt trạng thái an toàn. |
| Time-at-safepoint chính là TTSP. | TTSP là thời gian đạt safepoint; time-at-safepoint là thời gian VM giữ safepoint. |
| Safepoint luôn do GC gây ra. | Deoptimization, class operation, diagnostics và runtime maintenance cũng có thể cần phối hợp. |
| Concurrent GC không có safepoint. | Collector concurrent vẫn có thể cần các pha STW ngắn. |
| Thread đang native luôn chặn safepoint. | Xử lý phụ thuộc native/VM state và giao thức runtime; không phải mọi native thread đều blocker. |
| Đã qua safepoint nghĩa là field thường được công bố giữa các thread. | Safepoint không thay thế happens-before của JMM. |
| Handshake luôn không gây latency. | Thread mục tiêu vẫn phải nhận yêu cầu; native blocking hoặc scheduling có thể làm chậm. |
| Một thread dump đủ để tìm thread chậm safepoint. | Cần đối chiếu nhiều snapshot, safepoint log và JFR theo thời gian. |

## 15. Những điểm cần ghi nhớ

- Safepoint cho phép VM phối hợp các Java thread liên quan để thực hiện thao tác cần trạng thái toàn cục an toàn.
- Global safepoint thường tạo khoảng stop-the-world đối với Java application threads, nhưng không có nghĩa mọi OS thread trong tiến trình đều dừng giống nhau.
- Safepoint polling cho phép thread đang chạy Java code nhận yêu cầu; vị trí poll là chi tiết compiler/runtime.
- TTSP là thời gian chờ thread đạt safepoint; time-at-safepoint là thời gian VM thực hiện công việc khi giữ safepoint.
- Handshake nhắm một thread hoặc tập thread cụ thể, giúp tránh dừng các thread không liên quan khi thao tác chỉ cần thread-local cooperation.
- Handshake không tạo snapshot toàn cục và không thể thay global safepoint khi VM operation cần invariant toàn VM.
- GC concurrent vẫn có thể chứa các pha STW; không phải mọi safepoint đều do GC.
- Safepoint/handshake là cơ chế VM, khác với happens-before của JMM; không dùng chúng để công bố dữ liệu nghiệp vụ.
- Thread native cần được phân tích theo JNI/VM state; không mặc định mọi native call đều chặn safepoint.
- Dùng -Xlog:safepoint, JFR, thread dump và GC log để tách nguyên nhân TTSP cao khỏi VM operation dài.
- Chỉ thay đổi cấu hình hoặc code sau khi xác định operation reason, thread chậm phản hồi và ảnh hưởng latency trên workload thực.

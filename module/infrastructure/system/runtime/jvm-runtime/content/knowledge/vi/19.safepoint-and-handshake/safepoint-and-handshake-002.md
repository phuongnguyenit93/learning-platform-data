# Phân biệt thời gian đi tới safepoint với thời gian dừng tại safepoint

Safepoint là một trạng thái phối hợp của JVM, tại đó các luồng Java liên quan đã đi tới những điểm mà runtime có thể thực hiện một thao tác cần trạng thái thực thi ổn định. Nhiều thao tác quản trị runtime, chẳng hạn một số pha garbage collection, deoptimization hoặc xử lý metadata, cần trạng thái này.

Khi JVM yêu cầu safepoint, ứng dụng không dừng đồng loạt ngay tại thời điểm yêu cầu. Các thread đang chạy Java phải đi tới điểm kiểm tra an toàn và xác nhận trạng thái. Khoảng thời gian từ lúc yêu cầu tới khi mọi thread cần thiết đã tới trạng thái an toàn được gọi là **time-to-safepoint (TTSP)** hoặc thời gian đi tới safepoint. Sau đó JVM mới thực hiện công việc tại safepoint. Khoảng thời gian runtime giữ các thread ở trạng thái dừng để thực hiện công việc này là **time-at-safepoint**.

Hai khoảng thời gian trả lời hai câu hỏi khác nhau:

- TTSP: Vì sao JVM mất nhiều thời gian để đưa các thread tới trạng thái an toàn?
- Time-at-safepoint: Vì sao công việc mà JVM thực hiện khi các thread đã dừng lại mất nhiều thời gian?

Nếu chỉ nhìn tổng thời gian dừng mà không tách hai phần, rất dễ tối ưu sai chỗ. TTSP dài thường hướng điều tra tới thread chưa tới poll, lịch CPU hoặc đường thực thi khó dừng. Time-at-safepoint dài hướng điều tra tới chính VM operation, GC, cleanup hoặc công việc runtime được thực hiện trong vùng dừng.

Bài học này tập trung vào cơ chế safepoint, cách đọc thời gian đồng bộ hóa và thời gian thực thi tại safepoint, khác biệt với thread-local handshake, cách thu thập log/JFR và quy trình xác định đúng nguyên nhân trước khi tuning.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích safepoint và vì sao JVM cần đưa các thread tới trạng thái an toàn.
2. Phân biệt TTSP với time-at-safepoint và tổng thời gian safepoint.
3. Mô tả cơ chế safepoint request, polling, thread acknowledgement và VM operation.
4. Nhận diện các yếu tố làm TTSP tăng mà không nhầm với thời gian GC.
5. Nhận diện các yếu tố làm time-at-safepoint tăng sau khi mọi thread đã dừng.
6. Phân biệt global safepoint với thread-local handshake.
7. Hiểu giới hạn của JNI/native code, critical section và các đường thực thi đặc biệt.
8. Thu thập và đọc safepoint log, GC log, thread dump và Java Flight Recorder.
9. Xây dựng quy trình chẩn đoán theo số liệu thay vì phỏng đoán.
10. Tránh các tuning sai như tăng heap hoặc thay GC khi vấn đề thực tế nằm ở TTSP.

## 1. Safepoint là gì?

### 1.1. Trạng thái an toàn cho hoạt động của JVM

Safepoint là một trạng thái phối hợp, nơi JVM biết các thread Java liên quan đang ở những vị trí mà runtime có thể quan sát hoặc thay đổi trạng thái thực thi một cách an toàn.

JVM cần biết các thông tin như:

- Stack frame và vị trí thực thi của thread.
- Những reference đang được thread giữ và có thể là GC root.
- Trạng thái của compiled code, interpreter frame và deoptimization.
- Các invariant nội bộ cần giữ khi VM operation chạy.

Khi mọi thread cần thiết đã tới trạng thái an toàn, JVM có thể thực hiện một số thao tác không thể tiến hành an toàn khi các thread vẫn tùy ý thay đổi trạng thái Java.

Safepoint không phải là một lệnh Java mà ứng dụng gọi để đồng bộ các thread. Đây là cơ chế nội bộ của JVM.

### 1.2. Safepoint thường được dùng khi nào?

Các ví dụ có thể cần global safepoint gồm:

- Một số pha garbage collection cần dừng ứng dụng để xử lý root hoặc heap.
- Một số thao tác deoptimization và thay đổi trạng thái compiled code.
- Một số thao tác class unloading, class redefinition hoặc xử lý metadata.
- Một số VM operation cần trạng thái stack/thread ổn định.
- Một số thao tác chẩn đoán hoặc quản trị JVM, tùy lệnh và phiên bản.

Không phải mọi thao tác GC đều là stop-the-world. Các collector concurrent có thể thực hiện nhiều công việc khi ứng dụng vẫn chạy, xen kẽ với các pha dừng ngắn cần safepoint. Cũng không phải mọi VM operation đều cần global safepoint.

### 1.3. Safepoint không đồng nghĩa với garbage collection

Một safepoint có thể được yêu cầu vì lý do không liên quan GC. Ngược lại, một chu kỳ GC có thể chứa các pha concurrent chạy ngoài safepoint và một số pha stop-the-world.

Vì vậy, không nên kết luận "safepoint lâu nghĩa là GC lâu" nếu chưa đọc tên VM operation và breakdown thời gian.

### 1.4. Global safepoint ảnh hưởng ứng dụng như thế nào?

Trong một global safepoint, các thread Java liên quan bị giữ ở trạng thái an toàn để JVM thực hiện thao tác. Các thread ứng dụng không thể tiếp tục phần Java code bình thường trong khoảng dừng đó.

Tuy nhiên, quá trình đưa thread tới safepoint diễn ra dần dần. Trong thời gian TTSP, một số thread có thể đã dừng hoặc đã tới poll, trong khi thread khác vẫn đang chạy để đi tới điểm an toàn. Do đó TTSP không giống một khoảng thời gian mà toàn bộ ứng dụng đã đứng yên hoàn toàn.

## 2. Vòng đời của một yêu cầu safepoint

### 2.1. Bước 1 — JVM yêu cầu safepoint

Một VM thread hoặc cơ chế điều phối runtime khởi tạo VM operation cần safepoint. JVM phát tín hiệu để các thread Java đi tới trạng thái an toàn.

Ở mức khái niệm:

~~~text
VM operation cần safepoint
          |
          v
JVM phát safepoint request
          |
          v
Các thread nhận biết request tại điểm kiểm tra
~~~

### 2.2. Bước 2 — Các thread đi tới safepoint

Một thread đang chạy Java cần tới safepoint poll hoặc một trạng thái mà JVM đã biết là an toàn. Khi thread nhận biết request, nó thực hiện phần phối hợp cần thiết và không tiếp tục Java code bình thường cho tới khi được phép chạy lại.

~~~text
Thread A: đang chạy ----> poll ----> đã tới safepoint
Thread B: đang chạy ---------> poll ----> đã tới safepoint
Thread C: đang chạy -> poll ----------------> đã tới safepoint
                                      |
                                      v
                           Mọi thread cần thiết đã sẵn sàng
~~~

Thread tới trước có thể phải chờ thread tới sau. Thời gian chờ của quá trình phối hợp là thành phần quan trọng của TTSP.

### 2.3. Bước 3 — JVM thực hiện VM operation

Sau khi các thread cần thiết đã tới trạng thái an toàn, JVM thực hiện VM operation. Công việc có thể bao gồm xử lý GC, quét root, cleanup hoặc thay đổi trạng thái runtime.

~~~text
Tất cả thread cần thiết đã an toàn
              |
              v
       VM operation chạy
              |
              v
     Cleanup/hoàn tất công việc
~~~

Thời gian của giai đoạn này đóng góp vào time-at-safepoint.

### 2.4. Bước 4 — Các thread được tiếp tục

Khi VM operation hoàn tất và JVM kết thúc safepoint, các thread được phép tiếp tục thực thi. Ứng dụng trở lại trạng thái hoạt động bình thường.

~~~text
Safepoint kết thúc
       |
       v
Các thread được release
       |
       v
Ứng dụng tiếp tục
~~~

### 2.5. Tổng quan hai khoảng thời gian

~~~mermaid
flowchart LR
    A["Safepoint request"] --> B["TTSP: các thread đi tới poll và xác nhận"]
    B --> C["Mọi thread cần thiết đã an toàn"]
    C --> D["Time-at-safepoint: VM operation và cleanup"]
    D --> E["Release threads"]
~~~

Điểm phân chia quan trọng là thời điểm mọi thread cần thiết đã tới trạng thái an toàn. Trước điểm đó là quá trình đi tới safepoint; sau điểm đó là công việc được thực hiện khi safepoint đang hoạt động.

## 3. TTSP — thời gian đi tới safepoint

### 3.1. Định nghĩa

TTSP là khoảng thời gian từ khi JVM bắt đầu yêu cầu safepoint cho tới khi các thread cần thiết đã tới trạng thái an toàn và quá trình đồng bộ hóa hoàn tất.

TTSP không đo thời gian GC đang xử lý object. Nó đo chi phí đưa các thread tới một trạng thái mà VM operation có thể bắt đầu.

### 3.2. Vì sao TTSP có thể dài?

Các yếu tố thường gặp:

1. **Thread chưa tới safepoint poll:** một thread đang chạy đường code mà chưa tới điểm kiểm tra phù hợp.
2. **CPU-bound execution:** thread chạy liên tục và lịch CPU khiến nó chậm tiến tới poll.
3. **Scheduling delay:** thread đã cần phối hợp nhưng không được hệ điều hành cấp CPU kịp thời.
4. **Số lượng thread lớn:** JVM cần phối hợp với nhiều thread platform liên quan; chi phí điều phối có thể tăng.
5. **Đường thực thi dài hoặc đặc biệt:** một số compiled/native/runtime path có thể trì hoãn điểm an toàn tùy JVM và trạng thái thread.
6. **JNI critical region hoặc resource constraint:** các API/đường thực thi đặc biệt có thể giới hạn những thao tác runtime được phép thực hiện.
7. **Máy đang quá tải:** CPU contention, throttling, host pause hoặc VM/container scheduling làm thread không tiến triển nhanh.

Đây là các hướng điều tra, không phải kết luận mặc định. Phải đối chiếu log, stack và workload để tìm thread thực sự làm chậm quá trình.

### 3.3. Safepoint poll

HotSpot chèn các điểm kiểm tra vào đường thực thi Java. Compiled code có thể chứa poll tại các vị trí như method entry hoặc loop backedge; interpreter và runtime có cơ chế kiểm tra tương ứng.

Khi không có safepoint request, poll thường có chi phí thấp. Khi có request, thread nhận biết tín hiệu và đi vào phần xử lý safepoint.

Cách triển khai poll, vị trí poll và chi tiết code generation là nội bộ JVM, có thể thay đổi theo phiên bản và kiến trúc. Không nên dựa vào một layout máy cụ thể để viết ứng dụng.

### 3.4. Vòng lặp dài có luôn làm TTSP cao không?

Không. Các vòng lặp Java thông thường được JVM thiết kế để có cơ hội kiểm tra safepoint. Một vòng lặp có số lần lặp lớn không tự động chứng minh rằng thread không thể tới safepoint.

Tuy vậy, các đường thực thi đặc biệt, compiled code có ít điểm kiểm tra hơn dự kiến, hoặc code native không phối hợp đúng có thể làm thời gian đáp ứng request dài hơn. Cần xác định thread và stack cụ thể thay vì chỉ nhìn số vòng lặp.

### 3.5. Số lượng thread và scheduling

Nếu một ứng dụng tạo quá nhiều platform thread, hệ điều hành phải lập lịch cho nhiều native thread. Khi VM yêu cầu safepoint, việc chờ các thread được schedule và xác nhận có thể góp phần làm TTSP tăng.

Với virtual thread, không nên đồng nhất số virtual thread với số native carrier thread. Virtual thread được lập lịch trên carrier platform thread; cơ chế safepoint của HotSpot không đơn giản là một native thread riêng cho mỗi virtual thread. Hãy đo cả số virtual thread, carrier và platform thread thay vì dùng một con số duy nhất để giải thích TTSP.

### 3.6. Thread đang ở trạng thái native hoặc blocked

Không phải thread nào đang ở native code cũng tự động làm global safepoint bị chặn. JVM theo dõi trạng thái thread và có thể xem một số trạng thái native/blocked là an toàn cho VM operation.

Tuy nhiên, JNI critical API như các vùng truy cập mảng/chuỗi critical có các ràng buộc riêng và phải được kết thúc nhanh chóng theo contract. Một số đường native/foreign hoặc trạng thái chuyển tiếp có thể ảnh hưởng đến hoạt động runtime khác. Không nên quy mọi JNI call thành nguyên nhân TTSP; cần xác định đúng trạng thái thread và API đang dùng.

### 3.7. TTSP cao không đồng nghĩa ứng dụng đã dừng toàn bộ trong suốt khoảng đó

Trong khi JVM chờ thread cuối cùng tới safepoint, một số thread khác có thể đã dừng còn một số thread khác vẫn tiến triển. Vì vậy TTSP có thể làm tăng độ trễ của một thao tác VM và làm ứng dụng phản hồi không đều, nhưng không nên cộng cơ học TTSP vào một khoảng "toàn bộ ứng dụng đã đứng im" nếu chưa xác định cách metric được đo.

## 4. Time-at-safepoint — thời gian dừng tại safepoint

### 4.1. Định nghĩa

Time-at-safepoint là thời gian JVM giữ các thread liên quan ở trạng thái dừng để thực hiện VM operation và các công việc đi kèm.

Khi log đã ghi nhận mọi thread cần thiết tới safepoint, thời gian của VM operation, cleanup và các pha liên quan sẽ đóng góp vào phần này. Breakdown cụ thể phụ thuộc collector, VM operation và phiên bản JVM.

### 4.2. Các nguyên nhân làm time-at-safepoint tăng

- GC pause phải quét nhiều root hoặc xử lý nhiều object.
- Heap lớn, live set lớn hoặc cấu trúc heap phức tạp làm tăng công việc của pha stop-the-world.
- Class unloading, metadata cleanup hoặc code deoptimization tốn thời gian.
- VM operation thực hiện nhiều thao tác đồng bộ/cleanup.
- CPU bị giới hạn hoặc máy đang tranh chấp tài nguyên trong lúc VM operation chạy.
- Một thao tác chẩn đoán hoặc quản trị cần xử lý nhiều dữ liệu.

Time-at-safepoint dài cần được gắn với tên VM operation. Nếu operation là GC pause, phân tích GC. Nếu là deoptimization hoặc thao tác khác, điều tra đúng subsystem đó.

### 4.3. Time-at-safepoint không phải toàn bộ thời gian một request bị ảnh hưởng

Một request có thể bị ảnh hưởng bởi việc thread chưa được schedule, TTSP, thời gian VM operation và thời gian sau khi release để thread tiếp tục chạy. Độ trễ quan sát ở ứng dụng còn phụ thuộc queueing, CPU contention, GC allocation pressure và thời điểm request được xử lý.

Do đó, safepoint duration và request latency là hai metric khác nhau. Cần correlate theo timestamp thay vì coi chúng là một đại lượng.

## 5. Đọc safepoint log

### 5.1. Bật unified logging

Trên JDK dùng unified logging (JDK 9 trở lên), có thể bật log safepoint khi khởi động:

~~~bash
-Xlog:safepoint=info
~~~

Để thu đồng thời GC và safepoint log:

~~~bash
-Xlog:gc*,safepoint=info:file=gc-safepoint.log:time,uptime,level,tags
~~~

Khi cần chi tiết hơn, có thể xem xét:

~~~bash
-Xlog:safepoint*=debug
~~~

Log debug có thể tạo nhiều dữ liệu hơn và tăng overhead. Chỉ bật trong khoảng điều tra phù hợp, nhất là trên production.

### 5.2. Nhận diện các thành phần thời gian

Tùy phiên bản và mức logging, safepoint log có thể thể hiện các trường như:

| Thành phần | Ý nghĩa |
|---|---|
| Safepoint/VM operation | Lý do hoặc tên thao tác cần safepoint |
| Reaching safepoint | Thời gian các thread đi tới trạng thái an toàn — TTSP |
| At safepoint | Thời gian thực hiện công việc khi đã ở safepoint |
| Cleanup | Công việc cleanup liên quan, nếu được hiển thị riêng |
| Total | Tổng thời gian của các giai đoạn được định dạng log tính vào |

Tên trường, thứ tự và cách tính `Total` có thể thay đổi giữa các JDK/build. Luôn đọc dòng log đầy đủ cùng tài liệu của phiên bản JVM đang chạy.

### 5.3. Ví dụ minh họa cách phân tích

Giả sử một bản log minh họa có breakdown:

~~~text
VM operation: G1CollectForAllocation
Reaching safepoint: 18.7 ms
At safepoint:       1.2 ms
Total:             19.9 ms
~~~

Đây là số liệu giả lập để giải thích cách đọc, không phải output chuẩn cố định của mọi JVM.

Diễn giải:

- Phần lớn thời gian nằm ở Reaching safepoint.
- Khi tất cả thread đã tới trạng thái an toàn, VM operation chỉ mất 1.2 ms tại safepoint.
- Tối ưu GC pause trong trường hợp này có thể không giải quyết được phần lớn thời gian.
- Cần tìm thread hoặc điều kiện scheduling khiến TTSP lên tới 18.7 ms.

Ngược lại, nếu Reaching safepoint chỉ 0.5 ms nhưng At safepoint là 80 ms, quá trình phối hợp thread nhanh; phần lớn thời gian nằm trong VM operation hoặc cleanup.

### 5.4. Không suy luận chỉ từ Total

Một dòng Total dài không chỉ ra nguyên nhân. Luôn tách:

1. TTSP có lớn không?
2. At-safepoint có lớn không?
3. VM operation tên gì?
4. Có cleanup riêng không?
5. Cùng thời điểm đó CPU, GC và application latency ra sao?

Nếu log không có đủ breakdown, tăng mức logging có kiểm soát hoặc dùng JFR để bổ sung dữ liệu.

## 6. Safepoint và thread-local handshake

### 6.1. Global safepoint và handshake khác nhau ở phạm vi

Global safepoint yêu cầu các thread Java liên quan đi tới trạng thái an toàn để một VM operation có thể chạy trên phạm vi toàn cục.

Thread-local handshake chỉ nhắm tới một thread cụ thể. JVM yêu cầu thread đích thực hiện một thao tác callback nội bộ khi thread đó tới một trạng thái phù hợp. Các thread không liên quan không cần cùng dừng toàn cục chỉ để thực hiện thao tác đó.

### 6.2. Vì sao JVM cần handshake?

Có những thao tác runtime chỉ cần xử lý trạng thái của một thread, ví dụ một số công việc liên quan stack hoặc thread-local runtime state. Nếu dùng global safepoint cho mọi thao tác như vậy, ứng dụng phải trả chi phí dừng tất cả thread không cần thiết.

Thread-local handshake cho phép JVM thu hẹp phạm vi phối hợp khi chỉ cần một thread đích.

JEP 312 — Thread-Local Handshakes được đưa vào HotSpot từ JDK 10. Đây là cơ chế nội bộ JVM, không phải API đồng bộ hóa thông thường dành cho ứng dụng.

### 6.3. Luồng xử lý handshake

~~~text
JVM gửi handshake request cho Thread A
                |
                v
Thread A tới điểm xử lý handshake phù hợp
                |
                v
Thread A thực hiện callback runtime
                |
                v
Handshake hoàn tất
~~~

Thread B và Thread C không cần bị dừng toàn cục chỉ vì request nhắm tới Thread A. Tuy nhiên, thread đích vẫn cần tới điểm có thể xử lý request; handshake không cho phép JVM thực thi callback tùy tiện giữa một instruction không an toàn.

### 6.4. Handshake không phải Java happens-before primitive

Không được dùng từ "handshake" trong JVM để suy ra rằng hai đoạn code ứng dụng đã có quan hệ happens-before.

Thread-local handshake là cơ chế nội bộ để JVM phối hợp thao tác trên thread. Nó không thay thế volatile, monitor, lock, atomic variable, queue hoặc các API concurrency có memory consistency guarantee.

### 6.5. Handshake không loại bỏ mọi safepoint

Handshake có thể tránh global safepoint cho các thao tác phù hợp. Nhưng những VM operation cần trạng thái toàn cục vẫn cần global coordination.

Vì vậy, sự tồn tại của thread-local handshake không có nghĩa mọi pause đều biến mất hoặc mọi thao tác runtime đều chạy đồng thời với ứng dụng.

### 6.6. So sánh nhanh

| Tiêu chí | Global safepoint | Thread-local handshake |
|---|---|---|
| Phạm vi | Các thread Java liên quan trên toàn JVM | Một thread đích |
| Mục tiêu | VM operation cần trạng thái toàn cục | Thao tác chỉ cần trạng thái một thread |
| Thread không liên quan | Có thể phải dừng | Thường tiếp tục chạy |
| Điểm phối hợp | Các thread tới safepoint-safe state | Thread đích xử lý handshake request |
| Tác động | Có thể tạo stop-the-world interval | Tránh dừng toàn cục nếu thao tác phù hợp |
| Phạm vi sử dụng | Runtime operation toàn cục | Runtime operation theo thread |

## 7. Safepoint, GC và độ trễ ứng dụng

### 7.1. Phân biệt ba loại thời gian

Khi điều tra một spike latency, nên phân biệt:

1. **TTSP:** thời gian từ request tới khi các thread cần thiết đã an toàn.
2. **Time-at-safepoint:** thời gian VM operation chạy khi thread đang dừng.
3. **Application latency:** thời gian request thực tế trải qua trong hệ thống.

Application latency có thể bao gồm queueing trước safepoint, ảnh hưởng trong lúc một số thread đã dừng, thời gian stop-the-world, scheduling sau khi release và các yếu tố không liên quan safepoint.

### 7.2. GC pause ngắn nhưng tổng safepoint dài

Một GC operation có thể chỉ mất ít thời gian sau khi tất cả thread đã dừng, nhưng TTSP dài làm tổng thời gian được log cho safepoint tăng.

Nếu chỉ nhìn GC work duration, ta có thể bỏ qua vấn đề. Nếu chỉ nhìn total, ta có thể nhầm TTSP thành GC chậm.

### 7.3. Concurrent collector vẫn có safepoint

Các collector concurrent giảm lượng công việc cần thực hiện khi tất cả application thread dừng. Tuy vậy, chúng vẫn có thể cần một số pha stop-the-world ngắn để thiết lập hoặc hoàn tất công việc.

Nếu pha concurrent kéo dài, cần phân tích concurrent phase. Nếu safepoint kéo dài, cần tách TTSP và at-safepoint. Hai vấn đề có thể liên quan nhưng không đồng nhất.

### 7.4. Không dùng tăng heap làm thuốc chữa TTSP

Tăng `-Xmx` có thể thay đổi tần suất GC hoặc khối lượng công việc GC, nhưng không tự sửa một thread chậm tới safepoint. Nếu TTSP là phần lớn tổng thời gian, tăng heap có thể không cải thiện đáng kể và đôi khi làm live set hoặc GC work tăng.

## 8. Quy trình chẩn đoán TTSP cao

### Bước 1 — Xác nhận TTSP thực sự cao

Thu safepoint log và tách Reaching safepoint khỏi At safepoint. Đừng bắt đầu bằng việc thay GC hoặc tăng heap.

### Bước 2 — Xác định VM operation

Đọc tên operation. Xác định nó là GC, deoptimization, class operation, cleanup hay một thao tác khác.

### Bước 3 — Tìm thread chưa tới điểm an toàn

Dùng log debug trong thời gian ngắn nếu cần. Kết hợp thread dump/JFR để tìm các thread đang chạy lâu hoặc có stack bất thường. Một thread dump đơn lẻ có thể không bắt đúng thời điểm TTSP; lấy nhiều snapshot có kiểm soát nếu cần.

### Bước 4 — Kiểm tra scheduling và CPU

Đối chiếu:

- CPU utilization và run queue.
- Container CPU quota/throttling.
- Host contention và virtual machine pause.
- Số lượng platform thread.
- Thread đang RUNNABLE nhưng ít được schedule.
- Workload CPU-bound hoặc native-bound.

Nếu thread không được cấp CPU, sửa code không nhất thiết giải quyết nguyên nhân gốc.

### Bước 5 — Kiểm tra đường thực thi đặc biệt

Tìm JNI/foreign call, JNI critical API, native transition và các đoạn code có yêu cầu runtime đặc biệt. Không giả định tất cả native method đều ngăn safepoint; cần xác định trạng thái cụ thể.

### Bước 6 — Correlate với workload

Đánh dấu timestamp của safepoint spike rồi đối chiếu với request rate, batch job, class loading, JIT/deoptimization và GC activity. Xác định sự kiện có lặp lại theo một đường code hoặc một thời điểm tải hay không.

### Bước 7 — Thử thay đổi một yếu tố

Ví dụ:

- Giảm platform thread dư thừa.
- Sửa CPU saturation hoặc container throttling.
- Rút ngắn native critical region.
- Điều chỉnh workload CPU-bound.
- Giảm hoạt động gây VM operation không cần thiết.

Sau mỗi thay đổi, đo lại phân bố TTSP, p95/p99 latency và throughput. Không thay nhiều flag cùng lúc.

## 9. Quy trình chẩn đoán time-at-safepoint cao

### Bước 1 — Xác nhận phần at-safepoint chiếm ưu thế

Nếu Reaching safepoint ngắn nhưng At safepoint dài, tập trung vào công việc runtime sau khi mọi thread đã an toàn.

### Bước 2 — Đọc tên VM operation

Nếu là GC operation, chuyển sang phân tích GC log, collector phase, root scan, live set và heap. Nếu là deoptimization hoặc class operation, tìm nguyên nhân trong subsystem tương ứng.

### Bước 3 — Đọc breakdown của operation

Nếu log có cleanup hoặc phase breakdown, xác định thành phần chiếm thời gian. Không gộp mọi phần thành "GC pause".

### Bước 4 — Đối chiếu heap và allocation

Với GC operation, so sánh:

- Heap trước/sau collection.
- Live set và object count.
- Allocation rate.
- Root count và các pha GC.
- Class unloading hoặc metadata activity.
- Thời gian cleanup.

### Bước 5 — Kiểm tra CPU trong thời gian operation

Một VM operation có thể tốn thời gian vì lượng công việc lớn hoặc vì CPU bị giới hạn. Đối chiếu CPU quota, host load và GC worker activity.

### Bước 6 — Đo lại sau thay đổi

Tối ưu đúng pha: giảm allocation hoặc live set nếu GC work chiếm ưu thế; giảm deoptimization churn nếu VM operation liên quan compiled code; xử lý class metadata nếu class operation là nguyên nhân.

## 10. Công cụ quan sát

### 10.1. Unified safepoint và GC logging

Cấu hình mẫu:

~~~bash
-Xlog:gc*,safepoint=info:file=gc-safepoint.log:time,uptime,level,tags
~~~

Dùng log để:

- Xác định thời điểm safepoint.
- Phân biệt TTSP với thời gian tại safepoint.
- Nhận diện VM operation.
- Đối chiếu GC pause và safepoint total.
- Tìm các spike lặp lại.

Log có thể làm tăng I/O và dung lượng file. Hãy đặt rotation và thời gian lưu phù hợp với môi trường.

### 10.2. JFR

Có thể ghi JFR trong một khoảng ngắn:

~~~bash
jcmd PID JFR.start name=safepoint settings=profile duration=60s filename=safepoint.jfr
jfr summary safepoint.jfr
~~~

Trong JDK/JFR hỗ trợ các event tương ứng, kiểm tra event safepoint begin/end, state synchronization, cleanup, thread scheduling và CPU load. Tên event, availability và detail phụ thuộc JDK, recording configuration và vendor build.

JFR giúp tương quan sự kiện theo thời gian, nhưng không phải lúc nào cũng cung cấp đầy đủ danh sách thread đang trì hoãn TTSP. Kết hợp với safepoint log và thread dump.

### 10.3. Thread dump

Có thể lấy thread dump:

~~~bash
jcmd PID Thread.print
~~~

Quan sát các thread RUNNABLE, stack trong loop, native method, monitor contention và trạng thái chờ. Nếu cần, lấy nhiều snapshot để tìm thread có stack lặp lại.

Thread dump là snapshot, không phải timeline hoàn chỉnh. Nó không tự chứng minh thread nào đã làm TTSP cao, cũng không thay thế log safepoint.

### 10.4. GC log

Khi operation là GC, bật GC log cùng safepoint log để biết:

- Collector đang chạy.
- Pha stop-the-world nào diễn ra.
- Thời gian từng pha.
- Heap occupancy trước và sau.
- Allocation pressure và live set.

Không dùng riêng GC log để kết luận TTSP nếu log không tách thời gian đi tới safepoint.

### 10.5. OS/container metrics

Thu thập CPU usage, throttling, run queue, context switch và host contention. Safepoint coordination là công việc có thread và scheduling; môi trường không cấp CPU kịp thời có thể làm thời gian phối hợp tăng.

## 11. Ví dụ phân tích hai tình huống

### 11.1. Tình huống A — TTSP cao, at-safepoint thấp

Giả sử một VM operation có:

~~~text
Reaching safepoint: 42 ms
At safepoint:        3 ms
Total:              45 ms
~~~

Phân tích:

1. VM mất 42 ms để đưa các thread cần thiết tới trạng thái an toàn.
2. Khi đã tới safepoint, operation chỉ mất 3 ms.
3. Không nên bắt đầu bằng việc đổi GC collector nếu operation không chứng minh GC work là phần chiếm thời gian.
4. Cần tìm thread chậm tới poll, scheduling delay, CPU throttling hoặc đường thực thi đặc biệt.
5. Đo lại TTSP sau khi xử lý nguyên nhân.

### 11.2. Tình huống B — TTSP thấp, at-safepoint cao

~~~text
Reaching safepoint: 0.8 ms
At safepoint:       95 ms
Total:              95.8 ms
~~~

Phân tích:

1. Các thread tới trạng thái an toàn nhanh.
2. VM operation hoặc cleanup chiếm phần lớn thời gian.
3. Đọc tên operation và phase breakdown.
4. Nếu là GC, phân tích root scan, live set, collector phase và heap.
5. Nếu không phải GC, điều tra đúng VM subsystem.
6. Chỉ tuning phần công việc chiếm thời gian.

### 11.3. Tình huống C — cả hai đều cao

~~~text
Reaching safepoint: 35 ms
At safepoint:       80 ms
Total:             115 ms
~~~

Đây có thể là hai vấn đề cùng xuất hiện: một hoặc nhiều thread chậm tới poll, và VM operation sau đó cũng tốn nhiều thời gian.

Hãy điều tra riêng từng phần. Sửa TTSP không tự giảm GC work; giảm GC work cũng không tự sửa scheduling delay.

## 12. Những nhầm lẫn cần tránh

1. **Cho rằng TTSP là thời gian GC chạy.** TTSP đo thời gian đưa thread tới trạng thái an toàn.
2. **Cho rằng time-at-safepoint là thời gian các thread đi tới poll.** Đây là phần công việc sau khi quá trình đồng bộ hóa hoàn tất.
3. **Cho rằng tổng safepoint duration cho biết nguyên nhân.** Cần tách TTSP, at-safepoint, cleanup và VM operation.
4. **Cho rằng mọi safepoint đều là GC pause.** Nhiều VM operation khác cũng cần safepoint.
5. **Cho rằng mọi pha GC đều stop-the-world.** Concurrent collector có pha chạy trong lúc ứng dụng hoạt động.
6. **Cho rằng một vòng lặp Java dài luôn chặn safepoint.** JVM có cơ chế polling; phải điều tra stack và đường thực thi thực tế.
7. **Cho rằng mọi JNI call đều làm TTSP tăng.** Trạng thái native và JNI critical API có contract khác nhau.
8. **Cho rằng thread đang blocked luôn là thủ phạm TTSP.** Một số trạng thái blocked được JVM xem là an toàn.
9. **Cho rằng nhiều virtual thread đồng nghĩa nhiều native thread.** Virtual thread được multiplex trên carrier; phải đo đúng loại thread.
10. **Cho rằng handshake là một global safepoint nhỏ.** Thread-local handshake nhắm tới thread cụ thể và không yêu cầu mọi thread cùng dừng.
11. **Cho rằng JVM handshake tạo Java happens-before cho application data.** Đây là cơ chế nội bộ, không thay thế synchronization của ứng dụng.
12. **Cho rằng thread-local handshake loại bỏ mọi stop-the-world.** VM operation toàn cục vẫn cần global safepoint.
13. **Cho rằng thread dump một lần đủ tìm thủ phạm.** Nó chỉ là snapshot; cần correlate nhiều nguồn dữ liệu.
14. **Cho rằng tăng `-Xmx` sửa TTSP.** Heap sizing không tự làm thread tới safepoint nhanh hơn.
15. **Cho rằng giảm TTSP chắc chắn giảm time-at-safepoint.** Hai thành phần có nguyên nhân riêng.
16. **Cho rằng log có cùng format ở mọi JDK.** Trường và breakdown có thể thay đổi theo phiên bản/build.
17. **Cho rằng bật debug logging liên tục không có chi phí.** Logging chi tiết có thể tạo overhead và I/O.
18. **Cho rằng có thể tắt safepoint polling để tránh pause.** Polling là một phần quan trọng của cơ chế an toàn JVM; không nên vô hiệu hóa bằng tuning tùy tiện.

## 13. Checklist vận hành

Khi có safepoint spike, hãy kiểm tra theo thứ tự:

- [ ] Thu thập timestamp và tên VM operation.
- [ ] Tách Reaching safepoint và At safepoint.
- [ ] Xác định phần nào chiếm ưu thế.
- [ ] Đối chiếu GC log nếu operation liên quan GC.
- [ ] Thu JFR recording có thời lượng phù hợp.
- [ ] Lấy thread dump và tìm các stack lặp lại hoặc thread RUNNABLE lâu.
- [ ] Đối chiếu CPU quota, throttling, run queue và host load.
- [ ] Kiểm tra JNI/foreign/critical API nếu có bằng chứng liên quan.
- [ ] Thay đổi một yếu tố và đo lại.
- [ ] So sánh p50/p95/p99 latency, throughput, TTSP và at-safepoint sau thay đổi.

## Kết luận

Safepoint gồm hai giai đoạn cần được phân tích riêng. **Time-to-safepoint** là thời gian JVM chờ các thread cần thiết đi tới trạng thái an toàn; **time-at-safepoint** là thời gian VM operation và công việc liên quan chạy khi các thread đã dừng. Tổng thời gian safepoint không đủ để chỉ ra nguyên nhân nếu không có breakdown.

Khi TTSP cao, hãy tìm thread chậm tới poll, scheduling delay, CPU throttling và các đường thực thi đặc biệt. Khi time-at-safepoint cao, hãy tìm VM operation và phase thực sự đang tốn thời gian — GC, deoptimization, cleanup hay thao tác runtime khác. Không thay GC hoặc tăng heap trước khi xác định đúng phần chiếm thời gian.

Thread-local handshake là cơ chế khác: JVM có thể yêu cầu một thread cụ thể thực hiện callback runtime mà không cần dừng toàn bộ thread liên quan. Nó giúp thu hẹp phạm vi phối hợp cho một số thao tác, nhưng không thay thế global safepoint khi VM operation cần trạng thái toàn cục và cũng không phải Java synchronization primitive cho application code.

Trong vận hành, hãy kết hợp unified safepoint logging, GC log, JFR, thread dump và OS/container metrics. Đo trước, tách hai loại thời gian, xác định đúng subsystem, thay đổi một yếu tố rồi đo lại. Đây là cách tránh tối ưu nhầm GC khi vấn đề nằm ở TTSP, hoặc tối ưu scheduling khi phần lớn thời gian thực sự nằm trong VM operation.

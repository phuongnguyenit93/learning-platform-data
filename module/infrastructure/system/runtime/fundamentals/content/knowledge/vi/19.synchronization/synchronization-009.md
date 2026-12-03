# Đảo ưu tiên, tranh chấp khóa và đoàn chờ

Khi nhiều luồng cùng cần truy cập một tài nguyên dùng chung, chương trình thường dùng khóa hoặc cơ chế đồng bộ để bảo vệ trạng thái. Nhưng khóa không chỉ ảnh hưởng đến tính đúng đắn. Nó còn ảnh hưởng đến thời gian chờ, khả năng đáp ứng và mức sử dụng CPU. Một luồng ưu tiên cao có thể phải chờ luồng ưu tiên thấp đang giữ khóa; nhiều luồng có thể tranh nhau cùng một khóa; hoặc một luồng vừa được đánh thức lại phải chờ vì luồng khác đã lấy khóa trước.

Ba hiện tượng cần phân biệt:

- **Priority inversion (đảo ưu tiên):** luồng ưu tiên cao bị chặn gián tiếp bởi luồng ưu tiên thấp, đôi khi vì một luồng ưu tiên trung bình liên tục chiếm CPU khiến luồng đang giữ khóa không thể chạy để nhả khóa.
- **Lock contention (tranh chấp khóa):** nhiều luồng cùng muốn lấy một khóa tại thời điểm gần nhau, khiến một số luồng phải chờ.
- **Lock convoy (đoàn chờ khóa):** một nhóm luồng xếp hàng chờ cùng khóa; khi khóa được nhả, việc đánh thức và chuyển quyền qua nhiều luồng tạo thành chuỗi chờ kéo dài, làm giảm throughput.

Bài học thuộc chương **Đồng bộ hóa** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các hiện tượng có thể xuất hiện trong ứng dụng đa luồng, hệ điều hành, runtime, dịch vụ và hệ thống thời gian thực. Cách triển khai mutex, scheduler và chính sách ưu tiên phụ thuộc nền tảng.

## 1. Vì sao cần khóa và đồng bộ?

Nhiều luồng có thể cùng truy cập một trạng thái dùng chung như:

- Bộ đếm hoặc số dư.
- Cấu trúc dữ liệu trong bộ nhớ.
- Hàng đợi công việc.
- Metadata của allocator hoặc runtime.
- Tài nguyên I/O, thiết bị hoặc kết nối.

Nếu nhiều luồng đọc/ghi không theo một quy tắc đồng bộ, dữ liệu có thể bị race, mất cập nhật hoặc rơi vào trạng thái không nhất quán.

Một **mutex (mutual exclusion lock)** thường bảo đảm tại một thời điểm chỉ một luồng sở hữu khóa và được phép đi vào critical section tương ứng. Các luồng khác phải chờ cho đến khi khóa được nhả.

~~~text
lock(shared_state)
    read shared_state
    update shared_state
unlock(shared_state)
~~~

Đoạn mã là pseudocode. Mục tiêu là bảo vệ vùng thao tác cần tính nguyên tử ở cấp logic. Tuy nhiên, mỗi lần lấy khóa và nhả khóa cũng có chi phí: kiểm tra trạng thái, cập nhật metadata, đồng bộ bộ nhớ, đưa luồng vào hàng đợi, đánh thức luồng và lập lịch lại.

Khóa cần thiết để bảo đảm tính đúng đắn, nhưng thiết kế khóa không phù hợp có thể tạo ra độ trễ và giới hạn khả năng mở rộng.

## 2. Priority inversion là gì?

**Priority inversion (đảo ưu tiên)** xảy ra khi một luồng có mức ưu tiên cao phải chờ một luồng ưu tiên thấp, khiến thứ tự ưu tiên dự kiến của hệ thống không còn phản ánh thứ tự tiến triển thực tế.

Một tình huống kinh điển có ba luồng:

- **L (Low):** ưu tiên thấp, đang giữ mutex M.
- **H (High):** ưu tiên cao, cần mutex M nên bị block.
- **M (Medium):** ưu tiên trung bình, không cần mutex M nhưng vẫn runnable.

Diễn biến:

1. L lấy mutex M và bắt đầu critical section.
2. H trở thành runnable, cần M nhưng bị block vì L đang giữ khóa.
3. M trở thành runnable.
4. Vì M có ưu tiên cao hơn L, scheduler chạy M và có thể preempt L.
5. L không được chạy nên không thể hoàn tất critical section và nhả M.
6. H tiếp tục bị block, dù H có ưu tiên cao hơn M và L.

~~~mermaid
sequenceDiagram
    participant L as L: ưu tiên thấp
    participant H as H: ưu tiên cao
    participant M as M: ưu tiên trung bình
    L->>L: L lấy mutex M và giữ khóa
    H->>L: H yêu cầu mutex M
    L-->>H: H bị block, chờ khóa
    M->>M: M trở thành runnable và được chạy
    Note over L,H: L không có CPU để nhả khóa
    Note over H,M: H vẫn chờ dù ưu tiên cao nhất
    M-->>M: M hoàn tất hoặc block
    L->>L: L chạy lại, hoàn tất critical section
    L-->>H: L nhả mutex M
    H->>H: H lấy khóa và tiếp tục
~~~

Đây là đảo ưu tiên: công việc của H bị trì hoãn bởi M thông qua việc M ngăn L chạy. M không giữ khóa mà H cần, nhưng vẫn kéo dài thời gian H phải chờ.

## 3. Vì sao đảo ưu tiên nguy hiểm?

Đảo ưu tiên làm cho thời gian hoàn thành của luồng quan trọng phụ thuộc vào hoạt động của những luồng có ưu tiên thấp hơn. Trong hệ thống thời gian thực hoặc hệ thống có mục tiêu latency nghiêm ngặt, điều này có thể khiến deadline bị trễ.

Ví dụ:

- Luồng điều khiển thiết bị ưu tiên cao cần khóa chứa trạng thái thiết bị.
- Luồng nền ưu tiên thấp đang cập nhật trạng thái và giữ khóa.
- Một luồng xử lý log hoặc giao diện có ưu tiên trung bình chiếm CPU.
- Luồng điều khiển thiết bị không thể tiếp tục cho đến khi luồng nền được chạy lại và nhả khóa.

Nếu thời gian chờ không có giới hạn rõ ràng, việc phân tích worst-case response time trở nên khó khăn. Một luồng ưu tiên cao có thể bị trì hoãn lâu hơn nhiều so với thời gian critical section thực tế.

### 3.1. Đảo ưu tiên trực tiếp và gián tiếp

- **Đảo ưu tiên trực tiếp:** H chờ khóa do L đang giữ; thời gian chờ ít nhất bao gồm thời gian L cần để hoàn tất và nhả khóa.
- **Đảo ưu tiên gián tiếp:** một hoặc nhiều luồng trung gian như M làm L không được chạy, kéo dài thời gian H chờ dù các luồng trung gian không cần khóa đó.

Trong tình huống gián tiếp, thời gian trì hoãn có thể phụ thuộc vào lượng công việc của nhiều luồng khác và khó dự đoán hơn.

### 3.2. Đảo ưu tiên không phải deadlock

Priority inversion và deadlock khác nhau:

| Hiện tượng | Đặc điểm |
| --- | --- |
| **Priority inversion** | Luồng ưu tiên cao bị trì hoãn bởi luồng ưu tiên thấp thông qua khóa hoặc lịch chạy. Các luồng vẫn có thể tiếp tục khi điều kiện thay đổi. |
| **Deadlock** | Một nhóm luồng chờ lẫn nhau theo chu trình phụ thuộc; không luồng nào trong chu trình có thể tự tiến triển để phá thế chờ. |
| **Starvation** | Một luồng liên tục không được cấp tài nguyên hoặc CPU vì các luồng khác luôn được ưu tiên. |
| **Lock contention** | Nhiều luồng cạnh tranh cùng khóa; đây là trạng thái tranh chấp, không nhất thiết là lỗi hoặc deadlock. |

Một hệ thống có thể đồng thời gặp nhiều hiện tượng. Ví dụ, lock contention kéo dài có thể gây starvation; priority inversion có thể xuất hiện trong lúc một luồng đang chờ khóa; deadlock có thể làm một phần hệ thống ngừng tiến triển hoàn toàn.

## 4. Priority inheritance (kế thừa ưu tiên)

**Priority inheritance** là cơ chế tạm thời nâng mức ưu tiên của luồng đang giữ khóa để nó có thể chạy và nhả khóa sớm hơn.

Trong ví dụ L, H và M:

1. L đang giữ mutex M.
2. H ưu tiên cao bị block khi yêu cầu mutex.
3. Hệ thống phát hiện L là chủ sở hữu khóa mà H đang chờ.
4. Ưu tiên hiệu lực của L được nâng lên ít nhất bằng mức ưu tiên của H theo chính sách.
5. L có thể được scheduler chọn chạy trước M.
6. L hoàn tất critical section và nhả khóa.
7. H nhận khóa; ưu tiên tạm thời của L được khôi phục theo các waiter/khóa còn lại.

~~~mermaid
flowchart TD
    A["L ưu tiên thấp đang giữ mutex"] --> B["H ưu tiên cao chờ mutex"]
    B --> C["Priority inheritance nâng ưu tiên hiệu lực của L"]
    C --> D["L được chạy trước M ưu tiên trung bình"]
    D --> E["L hoàn tất critical section và nhả khóa"]
    E --> F["H nhận mutex và tiếp tục"]
    F --> G["Ưu tiên tạm thời của L được khôi phục theo trạng thái còn lại"]
~~~

Priority inheritance không làm cho H lấy được khóa ngay lập tức. Nó giúp luồng đang giữ khóa được chạy sớm hơn để rút ngắn thời gian khóa bị giữ.

### 4.1. Ưu tiên cơ sở và ưu tiên hiệu lực

Một luồng có thể có:

- **Base priority:** mức ưu tiên được cấu hình ban đầu.
- **Effective priority:** mức ưu tiên scheduler đang dùng tại thời điểm hiện tại, có thể thay đổi do inheritance hoặc chính sách khác.

Khi không còn waiter cần kế thừa ưu tiên, effective priority có thể trở về base priority hoặc mức được kế thừa từ một khóa khác mà luồng vẫn đang giữ.

### 4.2. Kế thừa ưu tiên theo chuỗi

Một luồng có thể giữ khóa A và chờ khóa B do luồng khác đang giữ. Nếu một luồng ưu tiên cao chờ A, ưu tiên có thể cần được truyền qua chuỗi chủ sở hữu:

~~~text
H waits for Lock A owned by L1
L1 waits for Lock B owned by L2

H's priority may propagate:
H -> L1 -> L2
~~~

Đây là **priority inheritance chain**. Hệ thống cần cập nhật ưu tiên hiệu lực của các chủ sở hữu liên quan để luồng cuối chuỗi có cơ hội chạy và giải phóng tài nguyên.

### 4.3. Giới hạn của priority inheritance

Priority inheritance giảm một dạng đảo ưu tiên nhưng không giải quyết mọi vấn đề:

- Không làm critical section ngắn hơn về mặt thuật toán.
- Không ngăn deadlock.
- Không bảo đảm khóa được nhả nếu chủ sở hữu bị treo hoặc chờ I/O vô hạn.
- Có chi phí quản lý waiter và cập nhật ưu tiên.
- Chỉ hoạt động nếu mutex/runtime/scheduler hỗ trợ và được cấu hình đúng.
- Không tự giải quyết contention khi có nhiều luồng cùng ưu tiên.

Vì vậy, cần kết hợp inheritance với thiết kế critical section ngắn, tránh blocking không cần thiết và có timeout/chính sách lỗi phù hợp.

## 5. Priority ceiling protocol

**Priority ceiling** là một nhóm giao thức đồng bộ nhằm hạn chế đảo ưu tiên và hỗ trợ phân tích thời gian chờ trong hệ thống có ưu tiên. Mỗi mutex hoặc tài nguyên được gán một mức ceiling dựa trên mức ưu tiên cao nhất của luồng có thể cần tài nguyên đó.

Tùy biến thể, khi luồng lấy khóa, ưu tiên hiệu lực của nó có thể được nâng lên mức ceiling tương ứng; một số giao thức còn áp dụng điều kiện để một luồng được phép bắt đầu critical section.

Mục tiêu:

- Giảm khả năng một luồng ưu tiên trung bình trì hoãn luồng ưu tiên cao qua chủ sở hữu khóa.
- Hạn chế chuỗi chờ khóa và một số dạng deadlock trong mô hình giao thức tương ứng.
- Giúp phân tích giới hạn blocking trong hệ thống thời gian thực.

Không nên coi mọi cơ chế có tên "ceiling" là giống nhau. Có các biến thể như immediate ceiling và original priority ceiling protocol với quy tắc khác nhau. Cần theo tài liệu RTOS hoặc hệ thống đang sử dụng.

### 5.1. Ví dụ khái niệm

Giả sử mutex M có thể được sử dụng bởi các luồng ưu tiên 3, 5 và 8. Ceiling của M được đặt theo mức ưu tiên cao nhất trong nhóm đó. Khi một luồng lấy M, giao thức có thể nâng effective priority của luồng lên ceiling để tránh bị một luồng không liên quan chen vào theo cách gây đảo ưu tiên.

Con số chỉ minh họa thứ tự ưu tiên; một số hệ thống dùng số nhỏ hơn để biểu thị ưu tiên cao hơn. Cần xác định quy ước của scheduler cụ thể.

## 6. Lock contention là gì?

**Lock contention** xảy ra khi nhiều luồng muốn sở hữu cùng một khóa trong khoảng thời gian chồng lấn. Một luồng lấy được khóa; các luồng còn lại phải chờ, spin hoặc được đưa vào hàng đợi tùy cách triển khai.

Contention có thể tăng khi:

- Nhiều worker thường xuyên truy cập cùng một cấu trúc dùng chung.
- Critical section dài.
- Khóa bảo vệ phạm vi dữ liệu quá rộng.
- Một luồng giữ khóa trong khi thực hiện I/O hoặc thao tác có độ trễ cao.
- Tần suất cập nhật cao.
- Số worker vượt quá năng lực CPU hoặc tạo nhiều yêu cầu cùng lúc.
- Một khóa toàn cục bảo vệ nhiều hoạt động không liên quan.

Ví dụ:

~~~text
Worker 0 ----\
Worker 1 -----\
Worker 2 ------> [ one shared mutex ] ---> shared state
Worker 3 -----/
Worker 4 ----/
~~~

Nếu mỗi worker chỉ giữ khóa vài lệnh nhưng phải lấy khóa hàng triệu lần, tổng thời gian chờ vẫn có thể lớn. Nếu critical section dài, một worker có thể giữ các worker còn lại chờ trong thời gian đáng kể.

### 6.1. Contention khác với chi phí lấy khóa thông thường

Một mutex không tranh chấp có thể có fast path rất ngắn: kiểm tra và lấy khóa bằng atomic operation. Khi khóa đã bị giữ, đường slow path có thể cần:

- Đưa luồng vào hàng đợi waiter.
- Chuyển luồng sang trạng thái blocked.
- Gọi scheduler hoặc primitive của hệ điều hành.
- Đánh thức luồng khi khóa được nhả.
- Cạnh tranh lại quyền sở hữu khóa.

Chi phí của đường tranh chấp thường lớn hơn nhiều so với thao tác lấy khóa không tranh chấp.

### 6.2. Độ dài critical section và tần suất

Contention phụ thuộc cả thời gian giữ khóa và tốc độ các luồng yêu cầu khóa. Một critical section ngắn nhưng được gọi với tần suất rất cao vẫn có thể tạo hàng đợi.

Ngược lại, critical section dài nhưng chỉ được một luồng sử dụng hiếm khi có thể không tạo contention đáng kể. Cần đo workload thực tế thay vì chỉ đếm số mutex.

## 7. Lock convoy là gì?

**Lock convoy (đoàn chờ khóa)** là tình trạng nhiều luồng xếp hàng chờ một khóa và liên tục thay nhau nhận khóa. Khi luồng đang giữ khóa nhả khóa, một waiter được đánh thức hoặc được chọn; các waiter khác tiếp tục chờ. Nếu quá trình này lặp lại với chi phí scheduling/wakeup lớn, throughput có thể giảm và độ trễ của cả nhóm tăng.

Một tình huống thường gặp:

1. Nhiều worker cùng chờ mutex.
2. Một worker được đánh thức khi mutex được nhả.
3. Worker vừa thức có thể phải chờ CPU hoặc tranh khóa lại.
4. Scheduler chuyển qua lại giữa các worker.
5. Khóa tiếp tục được chuyển giao trong khi nhiều worker vẫn chờ.

~~~mermaid
flowchart TD
    A["Nhiều worker yêu cầu cùng mutex"] --> B["Một worker giữ khóa"]
    B --> C["Các worker còn lại xếp hàng"]
    C --> D["Khóa được nhả"]
    D --> E["Một waiter được đánh thức / cạnh tranh"]
    E --> F{"Lấy được khóa?"}
    F -- "Có" --> G["Worker chạy critical section"]
    F -- "Chưa" --> C
    G --> D
~~~

Đoàn chờ không nhất thiết có nghĩa mutex bị lỗi. Nó thường là dấu hiệu cấu trúc đồng bộ đang trở thành điểm tập trung và chi phí wakeup/scheduling có thể chiếm phần đáng kể.

### 7.1. Lock convoy và thundering herd

**Thundering herd** là tình huống nhiều luồng hoặc tiến trình cùng được đánh thức cho một sự kiện hoặc tài nguyên, nhưng chỉ một hoặc một số ít có thể tiếp tục. Các luồng còn lại lại phải ngủ hoặc cạnh tranh.

Một số cơ chế khóa đánh thức một waiter; một số có thể đánh thức nhiều waiter tùy primitive và chính sách. Nếu quá nhiều luồng thức cùng lúc để tranh một khóa, chi phí scheduling và cache traffic có thể tăng.

Lock convoy và thundering herd có thể liên quan nhưng không đồng nghĩa:

- Convoy nhấn mạnh chuỗi luồng chờ và chuyển quyền quanh khóa.
- Thundering herd nhấn mạnh nhiều bên được đánh thức cùng lúc cho một cơ hội tài nguyên hạn chế.

### 7.2. Fairness và throughput

Một mutex công bằng có thể phục vụ waiter theo thứ tự gần FIFO hoặc theo chính sách hàng đợi. Điều này giúp giảm starvation nhưng có thể làm giảm throughput nếu waiter đầu hàng chưa được chạy hoặc CPU của nó đang bận.

Một mutex không công bằng có thể cho luồng mới lấy khóa trước waiter cũ nếu khóa vừa được nhả. Điều này đôi khi cải thiện throughput nhờ luồng đang chạy có thể giữ cache locality, nhưng có nguy cơ một waiter bị trì hoãn lâu.

Không có một chính sách luôn tốt nhất. Cần cân nhắc fairness, latency, throughput và yêu cầu deadline.

## 8. Ba hiện tượng có thể kết hợp như thế nào?

Priority inversion, lock contention và lock convoy mô tả các khía cạnh khác nhau:

| Hiện tượng | Trọng tâm | Câu hỏi chẩn đoán |
| --- | --- | --- |
| **Priority inversion** | Quan hệ giữa mức ưu tiên và chủ sở hữu khóa | Vì sao luồng ưu tiên cao bị chặn bởi luồng ưu tiên thấp? |
| **Lock contention** | Nhiều luồng cùng muốn lấy một khóa | Khóa nào có nhiều waiter hoặc thời gian chờ cao? |
| **Lock convoy** | Chuỗi chờ, đánh thức và chuyển quyền quanh khóa | Vì sao nhiều worker liên tục chờ và chuyển lượt nhưng throughput thấp? |

Một khóa toàn cục có thể tạo contention. Nếu waiter có ưu tiên cao bị block bởi owner ưu tiên thấp và một luồng trung gian preempt owner, priority inversion xuất hiện. Nếu hàng chục waiter liên tục được đánh thức và xếp hàng, convoy có thể xuất hiện đồng thời.

## 9. Nguyên nhân thiết kế thường tạo contention

### 9.1. Một khóa bảo vệ quá nhiều dữ liệu

Nếu một mutex bảo vệ toàn bộ cấu trúc dữ liệu lớn, thao tác độc lập trên hai phần khác nhau vẫn phải xếp hàng. Phạm vi khóa quá rộng làm giảm concurrency.

### 9.2. Giữ khóa trong lúc chờ I/O

Một luồng lấy khóa rồi gọi dịch vụ mạng, đọc tệp hoặc chờ thiết bị. Trong thời gian đó, các luồng khác không thể dùng tài nguyên được bảo vệ dù phần thao tác cần khóa đã hoàn tất.

### 9.3. Thực hiện công việc nặng trong critical section

Tính toán dài, cấp phát bộ nhớ, ghi log hoặc gọi callback bên ngoài khi đang giữ khóa làm tăng thời gian giữ khóa và có thể tạo phụ thuộc khó dự đoán.

### 9.4. Cập nhật một trạng thái toàn cục quá thường xuyên

Một bộ đếm, registry hoặc queue dùng chung được cập nhật ở mọi bước có thể trở thành điểm nóng. Số worker tăng làm số lần yêu cầu khóa tăng theo.

### 9.5. Lồng nhiều khóa

Giữ khóa A rồi chờ khóa B làm thời gian sở hữu A kéo dài. Nếu luồng khác lấy B rồi chờ A, có thể tạo deadlock. Ngay cả khi không deadlock, chuỗi khóa làm tăng thời gian chờ và độ phức tạp.

## 10. Giảm thời gian giữ khóa

Một biện pháp thường hiệu quả là giảm phần công việc phải thực hiện khi đang sở hữu khóa.

Trước:

~~~text
lock(state)
    read state
    perform_expensive_calculation()
    call_external_service()
    update state
unlock(state)
~~~

Sau khi tách phần không cần bảo vệ:

~~~text
lock(state)
    snapshot = copy_required_fields(state)
unlock(state)

result = perform_expensive_calculation(snapshot)
call_external_service(result)

lock(state)
    apply_update_if_still_valid(state, result)
unlock(state)
~~~

Cách thứ hai giảm thời gian giữ khóa nhưng cần xử lý trường hợp trạng thái đã thay đổi giữa lúc snapshot và lúc cập nhật. Có thể cần version check, optimistic validation hoặc retry.

Không nên đưa công việc ra ngoài khóa nếu việc đó làm mất tính nguyên tử cần thiết. Cần xác định invariant nào phải được bảo vệ xuyên suốt.

## 11. Các chiến lược giảm lock contention

### 11.1. Thu hẹp phạm vi khóa

Chỉ bảo vệ dữ liệu và thao tác thực sự cần đồng bộ. Tránh giữ một khóa chung quanh toàn bộ hàm nếu chỉ vài thao tác đọc/ghi cần bảo vệ.

### 11.2. Sharding hoặc lock striping

Chia trạng thái thành nhiều phần độc lập, mỗi phần có khóa riêng. Các worker truy cập shard khác nhau có thể tiến triển đồng thời.

Đánh đổi là thao tác cần nhiều shard phải xác định thứ tự lấy khóa; số lượng khóa lớn làm tăng metadata và độ phức tạp.

### 11.3. Per-thread hoặc per-worker state

Mỗi worker cập nhật dữ liệu cục bộ, sau đó tổng hợp tại một điểm xác định. Cách này giảm cập nhật dùng chung trong đường nóng, nhưng cần xử lý việc đọc tổng thể và lifetime của trạng thái cục bộ.

### 11.4. Read-write lock

Nếu có nhiều thao tác đọc và ít thao tác ghi, read-write lock có thể cho phép nhiều reader cùng truy cập, trong khi writer cần quyền độc quyền.

Tuy nhiên, read-write lock có chi phí quản lý cao hơn mutex đơn giản trong một số workload; writer có thể bị starvation nếu reader liên tục đến, hoặc reader có thể phải chờ writer theo chính sách. Cần benchmark theo tỷ lệ đọc/ghi thực tế.

### 11.5. Immutable snapshot và copy-on-write

Nếu dữ liệu thường xuyên được đọc nhưng ít thay đổi, có thể tạo snapshot bất biến để reader truy cập mà không cần khóa dài. Khi cập nhật, tạo phiên bản mới rồi công bố theo cơ chế an toàn.

Đánh đổi là chi phí copy, bộ nhớ và quản lý lifetime các phiên bản cũ.

### 11.6. Message passing và single-owner

Thay vì nhiều luồng cùng khóa một cấu trúc, có thể giao quyền sở hữu cho một worker/actor. Các luồng khác gửi thông điệp yêu cầu cập nhật.

Cách này giảm chia sẻ trực tiếp nhưng tạo queue, communication overhead và yêu cầu xử lý backpressure. Nếu owner xử lý không kịp, queue vẫn có thể trở thành bottleneck.

### 11.7. Atomic operations

Một phép cập nhật đơn giản như tăng bộ đếm có thể dùng atomic thay cho mutex nếu semantics của thao tác phù hợp. Nhưng atomic không thay thế được khóa khi cần bảo vệ invariant gồm nhiều biến hoặc nhiều bước.

Atomic contention vẫn có thể cao nếu nhiều lõi liên tục cập nhật cùng một cache line. Có thể cần sharding hoặc local accumulation.

## 12. Giảm nguy cơ priority inversion

### 12.1. Dùng mutex hỗ trợ priority inheritance khi cần

Trong hệ thống có ưu tiên rõ ràng, đặc biệt hệ thống thời gian thực, chọn primitive có hỗ trợ priority inheritance nếu yêu cầu latency/worst-case blocking đòi hỏi.

Cần xác minh:

- Mutex có hỗ trợ protocol đó không?
- Cơ chế có được bật khi khởi tạo không?
- Có hỗ trợ kế thừa theo chuỗi không?
- Quy tắc khôi phục ưu tiên là gì?
- Có giới hạn về loại mutex hoặc ngữ cảnh sử dụng không?

### 12.2. Dùng priority ceiling khi mô hình phù hợp

Priority ceiling có thể giúp kiểm soát blocking theo mô hình hệ thống và tập tài nguyên đã biết. Cần gán ceiling đúng theo tập luồng có thể dùng tài nguyên và tuân thủ giao thức của RTOS/hệ điều hành.

### 12.3. Giữ critical section ngắn và có giới hạn

Tránh I/O, chờ event, cấp phát có thể block hoặc gọi code không kiểm soát khi giữ khóa. Trong hệ thống thời gian thực, cần có giới hạn trên có thể phân tích cho thời gian giữ khóa.

### 12.4. Tránh khóa dùng chung giữa các mức ưu tiên không cần thiết

Có thể tách dữ liệu theo mức ưu tiên, dùng queue hoặc chuyển thông điệp giữa luồng nền và luồng thời gian thực. Điều này giảm khả năng luồng quan trọng phải chờ trạng thái do công việc nền giữ.

### 12.5. Không dùng spinlock cho critical section có thể block

Spinlock làm luồng tiếp tục tiêu thụ CPU trong lúc chờ. Nếu chủ sở hữu bị preempt hoặc phải chờ I/O, waiter có thể đốt CPU mà không giúp khóa được nhả nhanh hơn. Spinlock chỉ phù hợp trong những vùng ngắn, có điều kiện thực thi và chính sách preemption được kiểm soát.

## 13. Fairness, starvation và chính sách mutex

Mutex có thể có chính sách chọn waiter khác nhau:

- **FIFO-like fairness:** waiter lâu nhất có thể được ưu tiên.
- **Priority-based wakeup:** waiter ưu tiên cao được chọn trước.
- **Unfair / barging:** luồng mới có thể lấy khóa trước waiter đã chờ.
- **Adaptive mutex:** thử spin trong một khoảng ngắn rồi chuyển sang block nếu khóa chưa sẵn sàng.

Các chính sách có thể ảnh hưởng tới throughput, latency và starvation:

| Chính sách | Lợi ích tiềm năng | Đánh đổi |
| --- | --- | --- |
| FIFO-like | Dễ dự đoán thứ tự, giảm một số dạng starvation | Có thể giảm throughput khi waiter đầu chưa được chạy. |
| Priority-based | Phù hợp với workload có mức ưu tiên | Luồng ưu tiên thấp có thể chờ lâu nếu luồng cao liên tục đến. |
| Unfair | Có thể tận dụng cache locality và giảm handoff overhead | Waiter cũ có thể bị trì hoãn. |
| Adaptive spin-then-block | Tránh ngủ/thức nếu khóa sắp được nhả | Spin lãng phí CPU nếu chủ sở hữu không chạy sớm. |

Không nên giả định một mutex công bằng hoặc ưu tiên theo một quy tắc cụ thể nếu tài liệu API không bảo đảm điều đó.

## 14. Lock convoy và chi phí đánh thức

Khi khóa được nhả, runtime/hệ điều hành có thể đánh thức một waiter hoặc nhiều waiter. Luồng được đánh thức vẫn cần CPU để chạy và thử lấy khóa. Nếu CPU đang bận, nó có thể nằm trong run queue; nếu một luồng khác lấy khóa trước, waiter vừa thức có thể phải chờ lại.

Một vòng handoff có thể gồm:

1. Owner thực hiện unlock.
2. Primitive cập nhật trạng thái khóa.
3. Một waiter được đánh thức.
4. Scheduler đưa waiter vào trạng thái runnable.
5. Waiter được cấp CPU.
6. Waiter thử lấy khóa.
7. Nếu lấy được, waiter trở thành owner; nếu không, nó quay lại hàng đợi.

Khi thời gian critical section rất ngắn, chi phí đánh thức và scheduling có thể lớn hơn phần công việc được bảo vệ.

### 14.1. Giảm wakeup không cần thiết

Một số hướng thiết kế:

- Chỉ đánh thức số waiter phù hợp với số đơn vị tài nguyên vừa sẵn sàng.
- Dùng semaphore hoặc counting primitive nếu tài nguyên có nhiều slot, thay vì một mutex duy nhất.
- Batch nhiều cập nhật trong một lần giữ khóa.
- Dùng queue có cơ chế handoff phù hợp với workload.
- Tránh đánh thức toàn bộ worker khi chỉ một worker có thể tiến triển.

Việc chọn primitive phải khớp semantics. Không thể thay mutex bằng semaphore chỉ để giảm wakeup nếu cần bảo vệ invariant độc quyền.

## 15. Deadlock và lock ordering

Giảm contention không được làm mất quy tắc an toàn khi lấy nhiều khóa.

Một deadlock kinh điển:

~~~text
Thread A: lock(L1) -> wait for L2
Thread B: lock(L2) -> wait for L1
~~~

Mỗi luồng giữ một khóa và chờ khóa còn lại. Không luồng nào có thể tiến triển để giải phóng khóa đang giữ.

Một biện pháp là định nghĩa thứ tự toàn cục khi lấy khóa, ví dụ luôn lấy L1 trước L2. Mọi luồng tuân thủ cùng thứ tự sẽ tránh chu trình chờ kiểu này trong phạm vi các khóa đó.

Priority inheritance không tự giải quyết deadlock. Nó có thể nâng ưu tiên các chủ sở hữu nhưng không phá được chu trình phụ thuộc nếu không có luồng nào có thể nhả khóa.

## 16. Ví dụ: một khóa toàn cục trong worker pool

Giả sử một dịch vụ có nhiều worker xử lý yêu cầu. Mọi worker đều cần cập nhật một registry dùng chung:

~~~text
function process_request(request):
    result = compute(request)

    lock(registry_mutex)
        registry.add(result)
        update_global_statistics(result)
        write_audit_record(result)
    unlock(registry_mutex)

    return result
~~~

Nếu write_audit_record thực hiện I/O hoặc chờ dịch vụ ngoài, mutex bị giữ trong thời gian dài. Worker khác không thể cập nhật registry dù thao tác add của chúng rất ngắn.

Một hướng thiết kế:

~~~text
result = compute(request)
audit_message = build_audit_message(result)

lock(registry_mutex)
    registry.add(result)
    update_global_statistics(result)
unlock(registry_mutex)

audit_queue.submit(audit_message)
~~~

Việc ghi audit được chuyển sang queue riêng. Cần xác định semantics: nếu audit phải được ghi bền vững trước khi trả response, queue cần acknowledgment hoặc một cơ chế commit tương ứng. Tách I/O ra ngoài khóa giảm thời gian giữ khóa nhưng không được làm mất yêu cầu nghiệp vụ.

## 17. Ví dụ: priority inversion trong bộ điều khiển thiết bị

Một thiết bị có ba luồng:

- Luồng H xử lý sự kiện điều khiển với deadline ngắn.
- Luồng L cập nhật cấu hình thiết bị dưới mutex.
- Luồng M xử lý telemetry với ưu tiên trung bình.

Nếu H cần mutex đang được L giữ, H phải chờ. Nếu M liên tục runnable và được scheduler ưu tiên hơn L, L có thể không chạy để nhả khóa. H bị trì hoãn dù sự kiện điều khiển là công việc quan trọng nhất.

Các hướng xử lý:

- Dùng mutex có priority inheritance hoặc protocol ceiling nếu nền tảng hỗ trợ.
- Giữ critical section cập nhật cấu hình ngắn và không chứa I/O.
- Tách dữ liệu telemetry khỏi trạng thái điều khiển.
- Chuyển yêu cầu cập nhật qua message queue để một luồng sở hữu trạng thái.
- Đo worst-case blocking time và kiểm tra deadline dưới tải cạnh tranh.

Không nên chỉ tăng ưu tiên của H. Nếu H bị block trên khóa, tăng ưu tiên của H không giúp owner L chạy nhanh hơn; cần xử lý quan hệ giữa owner, waiter và scheduler.

## 18. Đo lường contention và convoy

Để tìm khóa gây bottleneck, cần đo nhiều góc độ:

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Lock wait time** | Tổng hoặc phân phối thời gian luồng chờ lấy khóa. |
| **Lock hold time** | Thời gian một luồng giữ khóa. |
| **Waiter count** | Số luồng đang chờ một khóa tại thời điểm quan sát. |
| **Acquisition rate** | Tần suất lấy khóa. |
| **Wakeup / handoff count** | Số lần đánh thức và chuyển quyền quanh khóa. |
| **Owner thread** | Luồng đang giữ khóa khi waiter bị block. |
| **Owner scheduling delay** | Thời gian owner runnable nhưng chưa được chạy. |
| **Priority distribution** | Mức ưu tiên của owner và waiter. |
| **CPU utilization / run queue** | Khả năng owner hoặc waiter đang chờ CPU. |
| **Throughput / tail latency** | Ảnh hưởng cuối cùng tới công việc và người dùng. |

### 18.1. Phân biệt wait time và hold time

Nếu hold time cao, cần xem critical section có làm quá nhiều việc hoặc chờ I/O không. Nếu hold time thấp nhưng wait time cao, có thể acquisition rate lớn, nhiều waiter hoặc scheduling/wakeup overhead cao.

Nếu owner ưu tiên thấp và waiter ưu tiên cao, cần xem priority inversion. Nếu nhiều waiter liên tục được đánh thức rồi chờ lại, cần xem lock convoy hoặc thundering herd.

### 18.2. Dùng tracing và profiling

Một số công cụ có thể ghi nhận:

- Sự kiện lock acquire/release.
- Thời gian block/unblock.
- Thread scheduling và context switch.
- Stack trace của nơi lấy khóa.
- Chủ sở hữu khóa hoặc địa chỉ khóa.
- CPU priority và thời gian owner runnable.

Tên event và mức chi tiết phụ thuộc hệ điều hành/runtime. Instrumentation cũng có overhead; nên đo với cấu hình phù hợp và tránh kết luận từ một lần chạy có tracing quá nặng.

## 19. Quy trình chẩn đoán

Khi dịch vụ chậm hoặc luồng ưu tiên cao trễ deadline, có thể thực hiện:

1. **Xác định triệu chứng:** throughput giảm, p99 tăng, deadline miss hay một nhóm luồng bị block?
2. **Tìm khóa nóng:** khóa nào có nhiều waiter hoặc tổng wait time lớn?
3. **Đo hold time:** owner giữ khóa bao lâu và làm gì bên trong?
4. **Xác định owner:** luồng nào đang giữ khóa khi waiter chờ?
5. **So sánh ưu tiên:** owner có ưu tiên thấp hơn waiter hoặc luồng trung gian không?
6. **Kiểm tra scheduler:** owner có runnable nhưng chưa được cấp CPU không?
7. **Kiểm tra chuỗi khóa:** owner có đang chờ khóa khác không?
8. **Phân biệt convoy:** waiter có bị đánh thức liên tục nhưng không lấy được khóa không?
9. **Kiểm tra tải:** số worker, CPU quota, run queue và I/O có làm owner chậm không?
10. **Thử thay đổi có kiểm soát:** rút ngắn critical section, sharding, inheritance hoặc đổi primitive nếu semantics cho phép.
11. **Đo lại:** xác nhận throughput, tail latency và correctness đều được cải thiện.

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Luồng ưu tiên cao chờ owner ưu tiên thấp | Priority inversion | Xem owner, waiter, luồng trung gian và hỗ trợ inheritance. |
| Nhiều worker chờ một khóa toàn cục | Lock contention | Đo wait/hold time và tìm điểm cập nhật tập trung. |
| Waiter thức dậy rồi lại ngủ | Convoy, barging hoặc thundering herd | Xem wakeup/handoff và chính sách mutex. |
| CPU cao nhưng tiến triển ít | Spin contention hoặc critical section lặp | Profile spin loop, atomic và lock acquisition. |
| Owner giữ khóa trong lúc I/O | Critical section chứa blocking operation | Tách I/O khỏi vùng bảo vệ nếu semantics cho phép. |
| Một waiter chờ rất lâu dù khóa thường được nhả | Starvation hoặc unfair mutex | Xem fairness, priority và thứ tự waiter. |
| Các luồng chờ khóa theo chu trình | Deadlock | Dựng đồ thị wait-for và kiểm tra lock ordering. |
| Latency tăng khi tăng worker | Contention/convoy/oversubscription | So sánh queue depth, wait time và throughput. |

## 20. Lựa chọn primitive đồng bộ theo nhu cầu

| Primitive / cách tổ chức | Khi phù hợp | Lưu ý |
| --- | --- | --- |
| **Mutex** | Một luồng cần truy cập độc quyền trạng thái | Kiểm soát thời gian giữ khóa và ownership. |
| **Priority-inheritance mutex** | Hệ thống có ưu tiên và cần giảm đảo ưu tiên | Phải được hỗ trợ/cấu hình bởi nền tảng. |
| **Priority-ceiling protocol** | Hệ thống thời gian thực có tập tài nguyên và ưu tiên phân tích được | Cần tuân thủ đúng biến thể protocol. |
| **Read-write lock** | Nhiều reader, ít writer | Có thể có writer/reader starvation và overhead. |
| **Semaphore / counting primitive** | Quản lý số lượng tài nguyên hoặc slot hữu hạn | Không thay mutex nếu cần invariant độc quyền. |
| **Condition variable / event** | Chờ một điều kiện trạng thái thay đổi | Luôn kiểm tra lại điều kiện sau khi thức dậy. |
| **Atomic operation** | Cập nhật trạng thái nhỏ với semantics phù hợp | Không thay thế khóa cho invariant nhiều bước. |
| **Message passing / single owner** | Muốn tránh nhiều luồng cùng sửa trạng thái | Queue và owner có thể trở thành bottleneck. |
| **Sharding / per-worker state** | Có thể chia trạng thái thành phần độc lập | Cần merge và quản lý dữ liệu cục bộ. |

Không nên chọn primitive chỉ dựa trên tên gọi hoặc lời quảng cáo hiệu năng. Cần hiểu semantics, fairness, memory ordering, blocking behavior và hỗ trợ priority inheritance của API cụ thể.

## 21. Những ngộ nhận thường gặp

**“Luồng ưu tiên cao luôn chạy trước luồng ưu tiên thấp.”** Không. Nếu luồng ưu tiên cao bị block trên khóa, nó không thể chạy tiếp; luồng đang giữ khóa phải được chạy để nhả khóa.

**“Tăng ưu tiên waiter sẽ tự giải quyết priority inversion.”** Không. Waiter đang block; cần cơ chế tác động đến owner hoặc thay đổi thiết kế khóa.

**“Priority inheritance làm khóa không còn contention.”** Không. Nó giúp owner được chạy với ưu tiên hiệu lực cao hơn trong tình huống phù hợp; các waiter khác vẫn phải chờ.

**“Priority inheritance giải quyết deadlock.”** Không. Nó không phá chu trình chờ khóa.

**“Lock contention luôn là lỗi.”** Không. Một mức contention nhỏ có thể là chi phí chấp nhận được để bảo vệ trạng thái. Vấn đề là khi nó trở thành bottleneck hoặc vi phạm latency.

**“Critical section càng nhỏ càng tốt trong mọi trường hợp.”** Cần ngắn nhưng vẫn phải bảo vệ invariant. Chia khóa quá mức có thể tăng độ phức tạp và nguy cơ deadlock.

**“Lock convoy và thundering herd là một hiện tượng.”** Không. Chúng có thể liên quan nhưng nhấn mạnh các khía cạnh khác nhau của hàng đợi và wakeup.

**“Mutex FIFO luôn có throughput tốt nhất.”** Không. Fairness có thể làm tăng chi phí handoff hoặc khiến waiter đầu hàng chặn các waiter khác.

**“Spinlock nhanh hơn mutex.”** Không luôn đúng. Nếu owner bị preempt hoặc critical section dài, spinlock có thể lãng phí CPU đáng kể.

**“Atomic thay thế được mọi mutex.”** Không. Atomic phù hợp với một số thao tác; invariant nhiều bước hoặc nhiều biến có thể vẫn cần khóa.

## 22. Câu hỏi tự kiểm tra

**Tình huống 1.** Luồng L ưu tiên thấp giữ khóa; H ưu tiên cao chờ khóa; M ưu tiên trung bình không cần khóa nhưng liên tục chạy. Vì sao H bị trì hoãn?

M preempt L khiến L không thể chạy để nhả khóa. H bị block bởi khóa do L giữ, nên công việc ưu tiên trung bình gián tiếp trì hoãn công việc ưu tiên cao. Đây là priority inversion.

**Tình huống 2.** Priority inheritance giúp gì trong tình huống trên?

Khi H chờ khóa của L, hệ thống tạm nâng effective priority của L để L có thể chạy trước M, hoàn tất critical section và nhả khóa. H sau đó có thể tiếp tục.

**Tình huống 3.** Nhiều worker cùng chờ một mutex và lần lượt được đánh thức, lấy khóa rồi nhả. Hiện tượng nào cần xem xét?

Đó là lock contention; nếu chuỗi chờ, wakeup và handoff liên tục tạo overhead lớn, có thể hình thành lock convoy.

**Tình huống 4.** Một mutex được nhả nhưng waiter vừa thức không được chạy ngay. Điều này có thể làm gì tăng lên?

Waiter vẫn phải chờ scheduler cấp CPU. Nếu việc đánh thức và chuyển ngữ cảnh lặp lại, wakeup/scheduling overhead có thể làm convoy nặng hơn.

**Tình huống 5.** Một luồng giữ khóa A rồi chờ B; luồng khác giữ B rồi chờ A. Priority inheritance có tự giải quyết được không?

Không. Đây là deadlock do chu trình chờ. Cần thay đổi thứ tự lấy khóa hoặc thiết kế ownership để phá chu trình.

**Tình huống 6.** Wait time cao nhưng hold time thấp. Nên kiểm tra gì?

Kiểm tra tần suất acquisition, số waiter, scheduling/wakeup overhead, fairness, barging và việc nhiều worker cùng cập nhật trạng thái nóng.

**Tình huống 7.** Vì sao không nên thực hiện network I/O trong critical section?

I/O có độ trễ khó dự đoán và có thể block lâu, khiến khóa bị giữ trong thời gian các luồng khác không thể tiến triển. Nên tách I/O khỏi vùng bảo vệ nếu vẫn giữ được invariant nghiệp vụ.

## Tổng kết

**Priority inversion** là vấn đề quan hệ giữa ưu tiên, chủ sở hữu khóa và scheduler; priority inheritance hoặc priority ceiling có thể giảm blocking trong những hệ thống hỗ trợ giao thức tương ứng. **Lock contention** là sự cạnh tranh khi nhiều luồng cùng cần khóa; **lock convoy** là chuỗi chờ, đánh thức và chuyển quyền có thể làm chi phí scheduling lấn át công việc hữu ích.

Để giảm các vấn đề này, cần xác định owner và waiter, đo thời gian giữ/chờ khóa, rút ngắn critical section, tránh I/O khi giữ khóa, phân vùng trạng thái, chọn primitive phù hợp và bảo đảm thứ tự lấy khóa. Với workload có ưu tiên hoặc deadline, phải xem cả priority inheritance, ceiling protocol và worst-case blocking. **Đồng bộ tốt vừa bảo vệ tính đúng đắn vừa giới hạn thời gian chờ**, thay vì chỉ làm cho các luồng không truy cập dữ liệu cùng lúc.

# Thứ tự lấy khóa, phạm vi giữ khóa và phòng tránh deadlock

## 1. Vì sao thứ tự lấy khóa quan trọng?

Khi nhiều luồng cùng truy cập dữ liệu dùng chung, khóa (lock) giúp giới hạn số luồng được vào một vùng tới hạn tại cùng thời điểm. Tuy nhiên, một chương trình có thể dùng từng khóa riêng lẻ đúng cách mà vẫn bị kẹt nếu các luồng lấy nhiều khóa theo thứ tự không nhất quán hoặc giữ khóa quá lâu.

Ví dụ, luồng A đang giữ khóa L1 và chờ L2; luồng B đang giữ L2 và chờ L1. Cả hai đều không thể tiếp tục để nhả khóa đang giữ. Tình trạng này là **deadlock (bế tắc)**. Một hệ thống khác có thể không deadlock nhưng vẫn phản hồi chậm vì khóa được giữ trong lúc chờ I/O, gọi callback hoặc thực hiện công việc tốn thời gian.

Thiết kế đồng bộ vì thế cần trả lời ba câu hỏi:

- **Thứ tự lấy khóa:** nếu một thao tác cần nhiều khóa, phải lấy chúng theo quy tắc nào?
- **Phạm vi giữ khóa (lock scope):** bắt đầu và kết thúc giữ khóa ở đâu?
- **Phòng tránh deadlock:** làm thế nào để loại bỏ vòng chờ hoặc phát hiện và xử lý khi có nguy cơ?

Bài thuộc chương **Đồng bộ hóa** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho thread, process, worker, runtime task, thiết bị và hệ thống dịch vụ; API khóa cụ thể phụ thuộc hệ điều hành, runtime và thư viện.

Sau bài này, người học có thể:

- Mô tả deadlock và các điều kiện cần dẫn tới deadlock.
- Xây dựng thứ tự khóa toàn cục và áp dụng lock hierarchy.
- Phân biệt lock scope với lifetime của dữ liệu được bảo vệ.
- Giữ critical section ngắn và tránh gọi thao tác không dự đoán được khi đang giữ khóa.
- Dùng try-lock, rollback và backoff đúng cách.
- Phân tích wait-for graph, chu trình chờ và cách phát hiện deadlock.
- Phân biệt prevention, avoidance, detection và recovery.
- Nhận diện các rủi ro với nested locks, callbacks, condition variables và khóa đọc/ghi.

## 2. Lock bảo vệ điều gì?

Một lock thường bảo vệ một **invariant** — điều kiện phải luôn đúng đối với trạng thái dùng chung. Ví dụ, một cấu trúc hàng đợi có thể có các trường head, tail và count; khi cập nhật một phần, các trường còn lại phải tương ứng để cấu trúc không bị hỏng.

Lock không chỉ bảo vệ một biến đơn lẻ. Nó có thể bảo vệ:

- Nhiều trường phải thay đổi như một trạng thái nhất quán.
- Một cấu trúc dữ liệu có liên kết hoặc chỉ mục nội bộ.
- Quan hệ giữa dữ liệu và metadata.
- Quy tắc chỉ một luồng được thực hiện một thao tác tại một thời điểm.

~~~text
Không có lock:
Thread A đọc count
Thread B đọc count
Thread A cập nhật head và count
Thread B cập nhật tail và count
=> invariant của queue có thể bị phá vỡ

Có lock:
lock(queue)
    đọc/cập nhật head, tail, count
unlock(queue)
~~~

Lock chỉ có ích khi mọi đường truy cập liên quan tuân thủ cùng giao thức. Nếu một luồng đọc hoặc ghi dữ liệu được bảo vệ mà không lấy khóa, invariant vẫn có thể bị vi phạm.

### 2.1. Lock ownership

Với mutex thông thường, tại một thời điểm chỉ một luồng được sở hữu khóa. Luồng sở hữu có quyền vào critical section; luồng khác phải chờ hoặc xử lý nhánh không lấy được khóa.

Một số primitive có semantics khác:

- Semaphore đếm số slot/tài nguyên khả dụng, không nhất thiết gắn quyền sở hữu với một thread.
- Read-write lock cho phép nhiều reader hoặc một writer theo quy tắc.
- Spinlock làm luồng chờ quay vòng thay vì ngủ.
- Distributed lock điều phối quyền truy cập qua nhiều process/máy và cần xử lý lease, timeout, lỗi mạng.

Không nên dùng từ “lock” như thể mọi primitive có cùng quy tắc sở hữu, đệ quy, fairness và thời điểm release.

## 3. Deadlock là gì?

**Deadlock** là trạng thái một nhóm đơn vị thực thi không thể tiếp tục vì mỗi đơn vị đang chờ một điều kiện hoặc tài nguyên chỉ có thể được giải phóng bởi một đơn vị khác trong cùng nhóm. Không có thành viên nào trong vòng chờ có thể tự tiến triển để phá bế tắc.

Ví dụ với hai mutex:

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant B as Thread B
    participant L1 as Lock L1
    participant L2 as Lock L2
    A->>L1: acquire
    B->>L2: acquire
    A->>L2: chờ L2
    B->>L1: chờ L1
    Note over A,B: A chờ B nhả L2; B chờ A nhả L1
~~~

Thread A không thể nhả L1 nếu nó đang bị chặn trong thao tác lấy L2. Thread B cũng không thể nhả L2 vì đang chờ L1. Nếu không có timeout, cancellation hoặc can thiệp ngoài, cả hai tiếp tục chờ.

Deadlock có thể liên quan đến mutex, semaphore, tài nguyên phần cứng, kết nối, transaction, queue slot hoặc giao thức giữa các dịch vụ. Khóa là ví dụ phổ biến nhưng không phải nguồn duy nhất.

## 4. Bốn điều kiện Coffman

Mô hình kinh điển mô tả bốn điều kiện cần cùng tồn tại để deadlock xảy ra trong hệ thống tài nguyên:

1. **Mutual exclusion (loại trừ tương hỗ):** tài nguyên tại một thời điểm chỉ được một đơn vị sử dụng theo cơ chế độc quyền.
2. **Hold and wait (giữ và chờ):** đơn vị đang giữ ít nhất một tài nguyên lại chờ thêm tài nguyên khác.
3. **No preemption (không thu hồi cưỡng bức):** tài nguyên không thể bị lấy khỏi đơn vị đang giữ theo cách tùy ý; đơn vị phải tự nhả theo giao thức.
4. **Circular wait (chờ vòng):** tồn tại một chuỗi đơn vị, mỗi đơn vị chờ tài nguyên do đơn vị kế tiếp trong chuỗi giữ.

~~~mermaid
flowchart TD
    A["Mutual exclusion"]
    B["Hold and wait"]
    C["No preemption"]
    D["Circular wait"]
    E["Deadlock có thể xảy ra"]
    A --> E
    B --> E
    C --> E
    D --> E
~~~

Trong mô hình này, nếu loại bỏ được ít nhất một điều kiện thì có thể ngăn deadlock kiểu đó. Đây là nền tảng của các chiến lược prevention. Tuy nhiên, không phải mọi hệ thống thực tế đều chỉ có tài nguyên độc quyền đơn giản; cần mô hình hóa đúng loại tài nguyên và quy tắc thu hồi.

### 4.1. Phân tích một ví dụ theo bốn điều kiện

Với A giữ L1 và chờ L2, B giữ L2 và chờ L1:

- Mutual exclusion: mỗi mutex chỉ có một owner.
- Hold and wait: mỗi thread giữ một mutex và yêu cầu mutex còn lại.
- No preemption: thread không thể tự ý lấy mutex khỏi owner khác.
- Circular wait: A chờ B, B chờ A.

Cả bốn điều kiện cùng có mặt nên deadlock có thể xảy ra.

## 5. Thứ tự lấy khóa toàn cục (lock ordering)

Một cách phòng tránh đơn giản và hiệu quả là định nghĩa **thứ tự tổng thể** cho các khóa. Mọi luồng phải lấy nhiều khóa theo cùng một thứ tự, bất kể điểm bắt đầu của thao tác.

Ví dụ quy ước:

\[
L_1 < L_2 < L_3 < L_4
\]

Nếu một thao tác cần L1 và L3, nó lấy L1 trước L3. Nếu thao tác khác cần L2 và L3, nó lấy L2 trước L3. Không có luồng nào được lấy L3 rồi quay lại chờ L1 hoặc L2.

~~~mermaid
flowchart LR
    A["L1"] --> B["L2"] --> C["L3"] --> D["L4"]
    E["Thao tác cần L1 và L3"] --> A
    A --> C
    F["Thao tác cần L2 và L4"] --> B
    B --> D
~~~

Khi mọi cạnh chờ đều đi theo chiều tăng của cùng một thứ tự nghiêm ngặt, không thể tạo chu trình chờ. Đây là lập luận cốt lõi của lock hierarchy.

### 5.1. Quy tắc áp dụng

- Gán rank hoặc thứ tự ổn định cho từng loại khóa.
- Khi cần nhiều khóa, sắp xếp theo rank rồi lấy theo thứ tự tăng.
- Không lấy khóa rank thấp hơn khi đang giữ khóa rank cao hơn.
- Ghi rõ ngoại lệ và kiểm tra chúng bằng review hoặc công cụ debug.
- Áp dụng cùng quy tắc trong callback, cleanup và error path, không chỉ đường chạy bình thường.

Rank có thể dựa trên thứ bậc tài nguyên, loại đối tượng hoặc ID ổn định. Không nên dựa trên địa chỉ có thể thay đổi nếu điều đó làm thứ tự không ổn định giữa các lần chạy.

### 5.2. Khóa cùng loại cho hai đối tượng

Một thao tác chuyển dữ liệu từ object A sang object B có thể cần khóa cả hai object. Nếu một luồng khóa A rồi B, luồng khác khóa B rồi A, deadlock vẫn xảy ra dù hai khóa thuộc cùng một lớp.

Một cách là sắp xếp theo ID bất biến:

~~~text
first  = object có ID nhỏ hơn
second = object có ID lớn hơn

lock(first)
lock(second)
    chuyển dữ liệu
unlock(second)
unlock(first)
~~~

Hai luồng xử lý cặp A/B theo cùng thứ tự sẽ không tạo cạnh chờ ngược nhau. Cần bảo đảm ID duy nhất và ổn định trong lifetime của object.

## 6. Lock hierarchy trong hệ thống nhiều lớp

Trong ứng dụng lớn, khóa thường thuộc nhiều subsystem: cấu hình, cache, session, hàng đợi, thiết bị và logging. Nếu mỗi nhóm tự đặt thứ tự mà không phối hợp, các đường gọi chéo có thể tạo chu trình.

Ví dụ hierarchy:

| Rank | Nhóm khóa | Quy tắc |
| ---: | --- | --- |
| 10 | Registry/global metadata | Có thể lấy trước các khóa đối tượng. |
| 20 | Khóa container | Lấy sau registry, trước khóa phần tử. |
| 30 | Khóa object/record | Lấy sau khóa container. |
| 40 | Khóa cache cục bộ | Lấy sau object nếu giao thức yêu cầu. |

Các rank chỉ là ví dụ. Thiết kế thật phải dựa vào quan hệ phụ thuộc của hệ thống.

### 6.1. Gọi hàm lồng nhau và lock order ẩn

Một hàm có thể lấy khóa bên trong mà caller không biết. Nếu caller đã giữ một khóa khác, thứ tự thực tế có thể vi phạm hierarchy.

~~~text
caller:
    lock(L2)
    update_registry()   # bên trong hàm này lấy L1
    unlock(L2)

update_registry:
    lock(L1)
    ...
~~~

Nếu thứ tự yêu cầu L1 trước L2, đoạn gọi trên đã lấy sai thứ tự. Vì vậy API cần ghi rõ khóa mà nó có thể lấy, hoặc thiết kế để caller gọi hàm ở ngoài vùng đang giữ khóa.

Một cách tốt là phân biệt hàm yêu cầu caller đã giữ khóa với hàm tự lấy khóa, và đặt tên/hợp đồng đủ rõ để tránh lock lồng nhau bất ngờ.

## 7. Phạm vi giữ khóa (lock scope)

**Lock scope** là khoảng thời gian từ khi một luồng acquire khóa đến khi release khóa. Scope nên bao phủ chính xác thao tác cần bảo vệ để giữ invariant, đồng thời tránh kéo dài sang công việc không cần khóa.

~~~text
lock(state_lock)
    kiểm tra trạng thái
    cập nhật các trường liên quan
unlock(state_lock)

gửi log / gọi mạng / xử lý định dạng bên ngoài lock
~~~

Giữ khóa quá rộng làm giảm concurrency và tăng khả năng chờ. Giữ khóa quá hẹp có thể khiến trạng thái được quan sát ở giữa một cập nhật chưa hoàn chỉnh.

### 7.1. Critical section phải bảo vệ invariant

Không nên chọn scope chỉ dựa vào số dòng code. Hãy xác định:

- Trạng thái nào cần nhất quán khi được đọc?
- Những thao tác nào phải diễn ra như một đơn vị?
- Có thể chuẩn bị dữ liệu ngoài khóa rồi chỉ commit ngắn bên trong không?
- Có thể copy snapshot ra ngoài rồi xử lý sau khi nhả khóa không?
- Các callback hoặc hàm gọi tiếp có thể truy cập cùng trạng thái không?

Scope đúng là scope đủ để invariant không bị phá vỡ. Tối ưu thời gian giữ khóa chỉ được thực hiện sau khi giữ đúng tính nhất quán.

## 8. Vì sao cần giữ critical section ngắn?

Thời gian giữ khóa càng dài, xác suất luồng khác phải chờ càng cao. Trong lúc chờ, worker có thể nhàn rỗi, queue tăng và latency của yêu cầu tăng.

Những thao tác thường nên tránh khi đang giữ khóa nếu không thật sự cần:

- Chờ I/O, mạng, thiết bị hoặc timer.
- Gọi dịch vụ từ xa.
- Chờ một future, task hoặc callback.
- Thực hiện cấp phát lớn hoặc thao tác có thời gian không dự đoán.
- Ghi log đồng bộ tới nơi có thể bị chặn.
- Gọi mã bên ngoài không kiểm soát được.
- Lấy thêm khóa khác ngoài hierarchy đã định.

Không phải mọi allocator hay thao tác logging đều luôn chậm; vấn đề là thời gian và lock dependency của chúng có thể không dự đoán được. Nếu thao tác phải diễn ra trong critical section, cần hiểu rõ tác động và chứng minh không tạo chu trình chờ.

### 8.1. Chuẩn bị ngoài khóa, commit trong khóa

Một mẫu hữu ích:

1. Đọc/copy dữ liệu cần thiết dưới khóa.
2. Nhả khóa.
3. Tính toán hoặc thực hiện I/O ngoài khóa.
4. Lấy lại khóa.
5. Kiểm tra version/trạng thái còn phù hợp.
6. Commit kết quả ngắn gọn.

Nếu trạng thái có thể đổi trong lúc khóa được nhả, cần kiểm tra lại version hoặc điều kiện trước khi commit. Không được dùng snapshot cũ như thể nó vẫn luôn đúng.

## 9. Lấy nhiều khóa an toàn

Khi một thao tác cần nhiều khóa, có một số mẫu:

### 9.1. Acquire theo hierarchy

Lấy từng khóa theo thứ tự rank đã quy định. Đây là cách đơn giản khi toàn hệ thống có thể duy trì thứ tự ổn định.

### 9.2. Acquire all-or-nothing bằng try-lock

Một cách khác là thử lấy khóa thứ nhất, rồi thử khóa tiếp theo. Nếu không lấy được khóa tiếp theo, nhả các khóa đã lấy và thử lại sau.

~~~text
loop:
    nếu không try_lock(L1):
        backoff
        thử lại

    nếu try_lock(L2):
        thực hiện thao tác
        unlock(L2)
        unlock(L1)
        kết thúc

    unlock(L1)
    backoff
~~~

Try-lock có thể tránh việc giữ L1 trong khi chờ L2, nhưng không tự bảo đảm fairness. Nhiều luồng có thể liên tục va chạm và nhả khóa, tạo **livelock** hoặc starvation nếu retry không có chiến lược phù hợp.

### 9.3. Backoff và jitter

Sau khi thất bại, một luồng có thể chờ một khoảng thời gian tăng dần hoặc thêm jitter ngẫu nhiên trước khi thử lại. Điều này giảm khả năng nhiều luồng đồng bộ retry cùng thời điểm.

Backoff cần có giới hạn, deadline và chính sách hủy. Nếu retry vô hạn mà không có giới hạn, hệ thống có thể không deadlock nhưng vẫn không hoàn tất công việc.

## 10. Deadlock prevention, avoidance, detection và recovery

Bốn hướng tiếp cận khác nhau:

| Chiến lược | Ý tưởng | Ví dụ |
| --- | --- | --- |
| **Prevention** | Thiết kế để ít nhất một điều kiện Coffman không thể xảy ra. | Lock hierarchy loại bỏ circular wait. |
| **Avoidance** | Chỉ cấp tài nguyên nếu trạng thái sau cấp vẫn an toàn theo mô hình đã biết. | Banker-style resource allocation với nhu cầu tối đa đã khai báo. |
| **Detection** | Cho phép yêu cầu tài nguyên rồi định kỳ tìm chu trình chờ. | Wait-for graph hoặc resource allocation graph. |
| **Recovery** | Khi phát hiện bế tắc, chọn cách phá trạng thái chờ. | Hủy tác vụ, rollback transaction, thu hồi tài nguyên có thể phục hồi. |

### 10.1. Prevention

Prevention thường dễ áp dụng trong codebase bằng thứ tự khóa, giới hạn giữ khóa, tránh hold-and-wait hoặc thay primitive. Đổi lại, nó có thể hạn chế linh hoạt hoặc cần tái cấu trúc API.

### 10.2. Avoidance

Avoidance cần biết trước hoặc ước lượng nhu cầu tài nguyên của từng tác vụ. Hệ thống chỉ cấp nếu trạng thái còn an toàn theo mô hình. Cách này phù hợp với một số hệ thống tài nguyên có giới hạn và workload có thể mô tả, nhưng khó áp dụng khi nhu cầu thay đổi động hoặc tài nguyên không thể khai báo trước.

### 10.3. Detection và recovery

Một hệ thống có thể cho phép cấp phát linh hoạt rồi kiểm tra đồ thị chờ. Nếu phát hiện chu trình, nó cần chính sách recovery: hủy một tác vụ, rollback transaction hoặc yêu cầu một bên nhả tài nguyên. Recovery không phải lúc nào cũng an toàn; một thao tác đã tạo hiệu ứng bên ngoài có thể không rollback được.

## 11. Wait-for graph và phát hiện chu trình

**Wait-for graph** mô hình hóa mỗi thread/task như một nút. Cạnh A → B nghĩa là A đang chờ tài nguyên do B giữ. Nếu đồ thị có chu trình, nhóm task trong chu trình có thể đang deadlock trong mô hình mutex đơn instance.

~~~mermaid
flowchart LR
    A["Thread A"] --> B["Thread B"]
    B --> C["Thread C"]
    C --> A
~~~

Chu trình A → B → C → A biểu thị A chờ B, B chờ C và C chờ A. Nếu mỗi cạnh tương ứng một tài nguyên độc quyền mà owner trong chu trình không thể nhả, đây là deadlock.

### 11.1. Resource allocation graph

Một resource allocation graph có thể biểu diễn cả task và tài nguyên:

- Cạnh task → resource: task đang yêu cầu/chờ tài nguyên.
- Cạnh resource → task: tài nguyên đã được cấp cho task.

Với một instance cho mỗi loại tài nguyên, chu trình trong đồ thị là điều kiện cần và đủ cho deadlock theo mô hình chuẩn. Với nhiều instance cùng loại, chu trình là dấu hiệu cần phân tích thêm, không luôn đủ để kết luận deadlock.

### 11.2. Snapshot có thể bỏ lỡ deadlock ngắn

Deadlock có thể xuất hiện rồi biến mất nếu timeout, cancellation hoặc một cơ chế recovery tự giải phóng tài nguyên. Một lần chụp wait-for graph không thấy chu trình không chứng minh hệ thống không bao giờ deadlock. Cần kết hợp tracing, thời gian chờ và lịch sử acquire/release.

## 12. Condition variable và quy tắc nhả khóa khi chờ

Condition variable cho phép một luồng chờ đến khi điều kiện trên trạng thái dùng chung trở thành đúng. Thao tác wait thường phối hợp nhả mutex trong lúc ngủ và lấy lại mutex trước khi trả quyền điều khiển cho caller, theo hợp đồng của API.

~~~text
lock(mutex)
while queue_is_empty:
    condition.wait(mutex)

item = queue.pop()
unlock(mutex)
~~~

Khi producer thêm item, nó cập nhật queue dưới cùng mutex rồi thông báo condition. Consumer phải kiểm tra điều kiện trong vòng lặp vì:

- Có thể có wakeup giả (spurious wakeup).
- Một luồng khác có thể lấy item trước khi consumer chạy lại.
- Notification không nhất thiết có nghĩa điều kiện vẫn đúng khi được thức dậy.

Không nên chờ condition trong khi giữ thêm những khóa khác nếu điều đó có thể tạo chu trình với luồng phát tín hiệu. Cần phân tích các khóa được giữ, khóa được nhả và thứ tự khi wait trở về.

## 13. Read-write lock và nguy cơ nâng cấp khóa

Read-write lock cho phép nhiều reader cùng giữ khóa đọc, nhưng writer cần quyền độc quyền theo semantics của primitive. Nó hữu ích khi đọc nhiều, ghi ít, nhưng có thể tạo starvation cho writer hoặc reader tùy chính sách.

### 13.1. Upgrade từ read sang write

Một mẫu nguy hiểm là hai luồng cùng giữ read lock rồi cùng yêu cầu nâng lên write lock. Mỗi luồng chờ reader còn lại nhả khóa, nhưng cả hai vẫn giữ read lock trong lúc chờ. Điều này có thể tạo deadlock.

Các cách xử lý tùy API:

- Nhả read lock rồi lấy write lock, sau đó kiểm tra lại dữ liệu.
- Dùng primitive hỗ trợ upgrade nguyên tử với semantics rõ.
- Dùng một khóa riêng điều phối quyền upgrade để chỉ một luồng thử nâng tại một thời điểm.
- Thay thiết kế bằng snapshot/versioning nếu phù hợp.

Việc nhả read rồi lấy write có thể khiến trạng thái thay đổi; luôn phải kiểm tra lại điều kiện sau khi lấy write lock.

### 13.2. Writer starvation

Nếu reader mới liên tục được phép vào trong khi writer đang chờ, writer có thể bị trì hoãn vô hạn. Một số read-write lock ưu tiên writer, một số ưu tiên reader hoặc không cam kết fairness. Chọn primitive cần xét mẫu tải và yêu cầu latency.

## 14. Reentrant lock và khóa lồng nhau

**Reentrant lock** cho phép cùng một thread lấy lại khóa mà nó đang sở hữu theo một cơ chế đếm số lần acquire. Nó có thể hữu ích khi hàm gọi lồng nhau và cùng một khóa được dùng lại.

Nhưng reentrancy không giải quyết deadlock giữa nhiều khóa. Một thread vẫn có thể giữ L1 rồi chờ L2 trong khi thread khác giữ L2 rồi chờ L1. Reentrant lock cũng có thể che giấu lock scope quá rộng hoặc phụ thuộc gọi hàm khó thấy.

Một mutex không reentrant có thể deadlock ngay nếu cùng thread cố acquire lại nó mà không release trước. Không nên giả định mutex nào cũng reentrant; phải biết loại primitive đang dùng.

## 15. Lock scope gắn với lifetime của tài nguyên

Khóa cần được release trên mọi đường thoát sau khi acquire thành công:

- Đường hoàn tất bình thường.
- Nhánh trả lỗi.
- Thoát sớm.
- Ngoại lệ hoặc lỗi runtime.
- Cancellation.
- Timeout.

Một số môi trường có scope guard, RAII, defer hoặc cơ chế tương tự để gắn release với việc rời phạm vi. Dù dùng cơ chế nào, cần bảo đảm khóa được release đúng một lần và không release khi chưa acquire thành công.

~~~text
lock(mutex)
try:
    cập nhật trạng thái
    nếu có lỗi:
        trả lỗi
finally:
    unlock(mutex)
~~~

Đây là mã giả. Trong triển khai thực tế, cần dùng abstraction phù hợp để tránh nhánh return/exception bỏ qua unlock. Không nên viết cleanup theo cách có thể gọi unlock trên mutex mà luồng hiện tại không sở hữu.

### 15.1. Không giữ khóa qua ranh giới async

Một thao tác async có thể tạm dừng và tiếp tục trên worker thread khác. Nếu khóa được giữ qua await/yield, có thể:

- Giữ tài nguyên trong suốt thời gian I/O dài.
- Block tác vụ khác cần cùng lock.
- Vi phạm quy tắc owner thread của một số mutex.
- Tạo deadlock khi continuation cần một worker đang bị chặn.

Thông thường nên lấy snapshot dưới khóa, nhả khóa trước khi await, rồi lấy lại và xác minh trạng thái trước khi commit. Nếu bắt buộc giữ quyền độc quyền qua một workflow async, cần primitive được thiết kế rõ cho async coordination, chẳng hạn async mutex/semaphore, và phân tích cancellation/lifetime.

## 16. Callback và gọi mã bên ngoài khi đang giữ khóa

Gọi callback trong critical section nguy hiểm vì callback có thể:

- Gọi ngược vào đối tượng và cố lấy lại cùng khóa.
- Lấy một khóa khác sai thứ tự.
- Chờ I/O hoặc tác vụ cần lock đang giữ.
- Thực thi mã của plugin hoặc thành phần không kiểm soát được.
- Phát sinh lỗi làm cleanup phức tạp.

Một mẫu an toàn hơn là copy danh sách callback hoặc dữ liệu cần thiết dưới khóa, nhả khóa rồi mới gọi:

~~~text
lock(registry_lock)
callbacks = copy_registered_callbacks()
unlock(registry_lock)

for callback in callbacks:
    callback(event)
~~~

Nếu callback có thể bị hủy đăng ký đồng thời, bản sao cần có semantics lifetime rõ ràng: shared ownership, handle có generation hoặc cơ chế chờ callback đang chạy kết thúc. Không được giữ raw pointer tới callback đã bị giải phóng.

## 17. Granularity của khóa

**Lock granularity** mô tả phạm vi dữ liệu mà một khóa bảo vệ.

- **Coarse-grained lock:** một khóa bảo vệ một vùng trạng thái lớn.
- **Fine-grained lock:** nhiều khóa bảo vệ các phần nhỏ hơn.

| Tiêu chí | Coarse-grained | Fine-grained |
| --- | --- | --- |
| Thiết kế ban đầu | Thường đơn giản hơn. | Phức tạp hơn, cần quy tắc giữa các khóa. |
| Mức song song | Có thể thấp vì nhiều thao tác tranh cùng khóa. | Có thể cao hơn khi thao tác trên vùng độc lập. |
| Deadlock risk | Ít quan hệ giữa nhiều khóa hơn, nhưng vẫn có thể chờ lâu. | Tăng nguy cơ lock-order cycle nếu lấy nhiều khóa. |
| Chi phí quản lý | Ít lock/metadata hơn. | Nhiều lock và thao tác đồng bộ hơn. |
| Khả năng mở rộng | Có thể thành bottleneck. | Có thể mở rộng tốt nếu phân vùng đúng. |

Không phải cứ chia khóa nhỏ là nhanh hơn. Fine-grained locking có thể tăng contention trên metadata, false sharing, chi phí acquire/release và độ phức tạp kiểm thử. Hãy bắt đầu từ invariant và đo đạc trước khi chia nhỏ.

## 18. Tránh hold-and-wait bằng thiết kế giao thức

Một cách phòng tránh là yêu cầu tác vụ lấy tất cả tài nguyên cần thiết trước khi bắt đầu, hoặc không giữ tài nguyên hiện tại khi chờ tài nguyên tiếp theo.

Ví dụ, nếu tác vụ cần hai khóa nhưng không thể lấy khóa thứ hai, nó nhả khóa thứ nhất rồi thử lại. Cách này loại bỏ trạng thái giữ một khóa trong khi chờ khóa khác, nhưng có thể tạo livelock nếu các luồng liên tục tranh nhau.

Một số tài nguyên không thể lấy trước vì nhu cầu chỉ được biết sau khi xử lý. Khi đó, lock hierarchy hoặc transaction/rollback có thể phù hợp hơn.

## 19. Timeout, cancellation và try-lock

Timeout giúp một thao tác không chờ vô hạn theo một giới hạn thời gian. Tuy nhiên, timeout không tự giải quyết deadlock:

- Một luồng có thể timeout rồi tiếp tục giữ khóa khác nếu cleanup sai.
- Nhiều luồng có thể cùng timeout và retry đồng bộ, tạo livelock.
- Timeout quá ngắn có thể gây false failure dưới tải bình thường.
- Timeout không làm cho một giao dịch đã thực hiện hiệu ứng bên ngoài tự động rollback.

Khi dùng try-lock hoặc timed-lock, cần xác định:

1. Nếu thất bại, những khóa nào đang được giữ?
2. Có nhả tất cả khóa đã lấy một phần không?
3. Trạng thái đã thay đổi một phần cần rollback thế nào?
4. Retry có giới hạn và backoff không?
5. Khi cancellation xảy ra, ai chịu trách nhiệm release?

## 20. Deadlock ngoài phạm vi mutex

Deadlock có thể xuất hiện trong các hệ thống khác:

- Hai process chờ nhau gửi thông điệp.
- Hai dịch vụ giữ tài nguyên/transaction lock rồi gọi nhau.
- Producer chờ queue trống trong khi consumer chờ dữ liệu từ producer khác.
- Hai tác vụ chờ future/promise của nhau.
- Một worker pool bị cạn vì mọi worker đều block chờ task mới được lên lịch trên chính pool đó.
- Hai transaction khóa các bản ghi theo thứ tự khác nhau.

### 20.1. Thread-pool starvation deadlock

Giả sử một pool có hai worker. Cả hai worker chạy task cha, mỗi task cha submit task con vào cùng pool rồi block chờ kết quả. Hai worker đều bị chiếm bởi task cha; task con nằm trong queue nhưng không có worker rảnh để chạy.

Đây có thể được gọi là thread-pool starvation hoặc thread-starvation deadlock. Cách khắc phục có thể là không block worker khi chờ task con, dùng async continuation, tách pool, work-stealing scheduler có hỗ trợ helping hoặc bảo đảm đủ worker theo mô hình tải.

## 21. Transaction và deadlock trong cơ sở dữ liệu

Database transaction có thể giữ lock trên nhiều hàng/bảng. Nếu transaction A khóa bản ghi X rồi Y, còn transaction B khóa Y rồi X, chúng có thể deadlock giống hai mutex.

Hệ quản trị cơ sở dữ liệu thường có deadlock detector và chọn một transaction làm victim để rollback. Ứng dụng cần xử lý lỗi deadlock bằng retry có giới hạn và bảo đảm thao tác có thể lặp an toàn (idempotent) hoặc có khóa chống trùng phù hợp.

Một cách giảm rủi ro là truy cập bản ghi theo thứ tự khóa ổn định, giữ transaction ngắn và tránh chờ người dùng hoặc dịch vụ bên ngoài trong transaction đang giữ khóa.

### 21.1. Retry transaction không được lặp hiệu ứng ngoài

Nếu transaction đã gửi email, trừ tiền qua dịch vụ khác hoặc ghi file ngoài database rồi sau đó bị rollback, retry toàn bộ có thể tạo hiệu ứng lặp. Cần outbox, idempotency key, giao dịch phân tán hoặc quy trình bù trừ tùy yêu cầu. Deadlock recovery phải xét cả trạng thái ngoài transaction.

## 22. Phát hiện và chẩn đoán deadlock

Khi hệ thống treo hoặc một số request không hoàn tất, hãy thu thập:

- Thread/task nào đang giữ khóa nào?
- Thread/task nào đang chờ khóa nào?
- Owner của mỗi khóa là ai?
- Thứ tự acquire thực tế trong từng call stack?
- Có callback, I/O, await hoặc queue wait trong lúc giữ khóa không?
- Có chu trình trong wait-for graph không?
- Một số task khác có còn tiến triển không?
- Deadlock xảy ra cố định hay chỉ dưới tải cao?

### 22.1. Lock tracing

Có thể ghi lại sự kiện acquire, acquire success/failure, wait start, release, thread ID, lock ID và stack trace. Khi ghép các sự kiện, công cụ có thể dựng wait-for graph hoặc phát hiện lock-order inversion.

Log cần đủ thông tin nhưng tránh làm thay đổi timing quá nhiều. Logging đồng bộ ngay trong critical section có thể tự tạo thêm contention hoặc deadlock nếu logger dùng khóa khác.

### 22.2. Deadlock detector

Một detector có thể theo dõi cạnh chờ và tìm chu trình bằng thuật toán đồ thị. Với lock hierarchy, có thể ghi nhận thứ tự lấy khóa và cảnh báo khi một luồng cố lấy rank thấp hơn rank đang giữ.

Detector không thay thế thiết kế đúng: nó có thể chỉ phát hiện sau khi hệ thống đã kẹt, có thể bỏ lỡ cửa sổ ngắn hoặc tạo overhead. Dùng trong debug/test và telemetry có chọn lọc giúp phát hiện lỗi sớm hơn.

## 23. Những nhầm lẫn thường gặp

**“Chỉ cần mỗi mutex được dùng đúng là không có deadlock.”** Không. Deadlock có thể xuất hiện do thứ tự lấy nhiều mutex không nhất quán.

**“Lấy khóa theo thứ tự trong từng hàm là đủ.”** Chưa đủ nếu hàm gọi lồng nhau lấy khóa ẩn hoặc callback đi qua subsystem khác. Cần thứ tự toàn cục ở cấp hệ thống.

**“Giữ khóa lâu chỉ làm chậm, không gây deadlock.”** Không. Chờ I/O, callback hoặc task khác khi giữ khóa có thể tạo vòng chờ.

**“Try-lock luôn tránh deadlock.”** Không. Nó có thể tránh block trong một thao tác nhưng retry thiếu backoff có thể tạo livelock hoặc starvation.

**“Timeout bảo đảm mọi deadlock tự hết.”** Không. Timeout cần cleanup và chính sách retry; các tác vụ có thể lặp lại cùng vòng chờ.

**“Một chu trình trong mọi resource graph luôn chứng minh deadlock.”** Không. Với nhiều instance của một loại tài nguyên, chu trình có thể chưa đủ để kết luận; cần xét số lượng và trạng thái tài nguyên.

**“Reentrant mutex giải quyết lock ordering.”** Không. Nó chỉ thay đổi hành vi khi cùng thread lấy lại một khóa; vòng chờ giữa nhiều thread/lock vẫn có thể tồn tại.

**“Fine-grained locking luôn tăng hiệu năng.”** Không. Nhiều khóa hơn có thể tăng overhead, contention và nguy cơ deadlock.

**“GC hoặc async runtime tự giải quyết deadlock.”** Không. Thu hồi bộ nhớ và điều phối tác vụ không tự phá vòng chờ tài nguyên.

## 24. Tình huống tự kiểm tra

**Tình huống A — Hai khóa đảo thứ tự.** Thread A lấy L1 rồi chờ L2; thread B lấy L2 rồi chờ L1. Điều kiện nào trong Coffman xuất hiện rõ nhất? **Circular wait**, cùng với mutual exclusion, hold-and-wait và no preemption.

**Tình huống B — Lock hierarchy.** Quy ước L1 trước L2 trước L3. Một thao tác cần L1 và L3 phải lấy theo thứ tự nào? **L1 rồi L3.**

**Tình huống C — Cặp object.** Hai luồng chuyển dữ liệu giữa A/B và B/A. Làm sao tránh deadlock? **Sắp xếp hai object theo ID ổn định rồi mọi luồng lấy khóa theo cùng thứ tự.**

**Tình huống D — I/O trong critical section.** Một thread giữ khóa trạng thái trong lúc chờ mạng. Vì sao nguy hiểm? **Khóa bị giữ lâu, làm tăng chờ và có thể tạo vòng chờ nếu luồng hoàn tất I/O cần cùng khóa.**

**Tình huống E — Callback.** Callback được gọi trong khi registry lock đang giữ; callback gọi ngược vào registry. Rủi ro gì? **Deadlock do re-acquire mutex không reentrant hoặc do thứ tự khóa lồng nhau.**

**Tình huống F — Try-lock.** Hai thread cùng lấy L1, thử L2; nếu thất bại đều nhả L1 và lập tức retry. Có thể xảy ra gì? **Livelock hoặc starvation do hai bên liên tục va chạm.** Backoff/jitter và quy tắc ưu tiên có thể giúp.

**Tình huống G — Read-to-write upgrade.** Hai reader cùng giữ read lock và cùng chờ nâng thành writer. Vì sao có thể deadlock? **Mỗi bên giữ read lock khiến bên kia không thể lấy write lock.**

**Tình huống H — Wait-for graph.** A chờ B, B chờ C, C chờ A. Đồ thị có gì? **Một chu trình chờ**, biểu thị deadlock trong mô hình tài nguyên mutex đơn instance.

**Tình huống I — Worker pool.** Tất cả worker đều chạy task cha và block chờ task con trong cùng pool. Vì sao task con không chạy? **Không còn worker rảnh để thực thi task con; đây là thread-pool starvation/deadlock.**

**Tình huống J — Database retry.** Transaction bị chọn làm victim và rollback. Ứng dụng retry nhưng đã gửi email trước khi rollback. Rủi ro gì? **Email có thể được gửi lặp; cần idempotency hoặc tách hiệu ứng ngoài bằng outbox/compensation.**

## 25. Ghi nhớ

Deadlock thường xuất hiện khi nhiều đơn vị giữ tài nguyên và chờ lẫn nhau. Bốn điều kiện Coffman giúp phân tích nguồn gốc; **lock hierarchy** loại bỏ circular wait bằng cách yêu cầu mọi luồng lấy nhiều khóa theo cùng thứ tự. **Lock scope** cần đủ rộng để bảo vệ invariant nhưng đủ ngắn để tránh giữ khóa qua I/O, callback, await hoặc công việc không cần bảo vệ.

Khi phải lấy nhiều khóa, dùng thứ tự toàn cục hoặc giao thức try-lock/rollback/backoff có giới hạn. Dùng wait-for graph để tìm chu trình; phân biệt prevention, avoidance, detection và recovery. Luôn xét đường lỗi, cancellation, callback, read-write lock, worker pool và transaction. Các nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.

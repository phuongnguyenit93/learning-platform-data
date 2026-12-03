# Vùng tới hạn và bất biến cần bảo vệ

## 1. Vì sao cần vùng tới hạn?

Một chương trình đa luồng có thể để nhiều thread cùng truy cập một cấu trúc dữ liệu. Ví dụ, hai yêu cầu cùng cập nhật số dư tài khoản, hai worker cùng lấy phần tử khỏi queue hoặc nhiều thread cùng sửa danh sách kết nối. Nếu các thao tác xen kẽ không đúng lúc, cấu trúc có thể rơi vào trạng thái sai dù từng lệnh riêng lẻ đều hợp lệ.

Một đoạn mã cần được thực hiện theo quy tắc phối hợp để tránh trạng thái dùng chung bị hỏng được gọi là **vùng tới hạn (critical section)**. Vùng tới hạn thường được bảo vệ bằng mutex, lock, monitor hoặc một cơ chế đồng bộ tương đương.

Điều cần bảo vệ sâu hơn một đoạn mã là **bất biến (invariant)**: điều kiện phải luôn đúng tại những ranh giới mà các thành phần khác được phép quan sát trạng thái. Ví dụ, tổng số dư của hai tài khoản phải được bảo toàn sau một giao dịch chuyển tiền; số phần tử trong queue phải khớp với cấu trúc lưu trữ; một tài nguyên không thể đồng thời được cấp cho hai owner độc quyền.

Bài học thuộc chương **Đồng bộ hóa** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong bài là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Các nguyên lý áp dụng cho thread, process, worker, task, runtime native, máy ảo và dịch vụ có trạng thái dùng chung.

**Ý chính:** hãy xác định bất biến trước, rồi mới xác định vùng tới hạn và cơ chế đồng bộ cần thiết. Một lock chỉ có ích nếu mọi đường truy cập có thể phá vỡ bất biến đều tuân theo cùng quy tắc bảo vệ.

## 2. Bất biến là gì?

**Invariant (bất biến)** là một điều kiện phải đúng đối với trạng thái của hệ thống tại những thời điểm được xem là trạng thái hợp lệ. Bất biến có thể liên quan tới một biến, nhiều trường dữ liệu, quan hệ giữa các đối tượng hoặc quyền sở hữu tài nguyên.

Ví dụ:

| Thành phần | Bất biến cần giữ |
| --- | --- |
| **Tài khoản** | Số dư không được thấp hơn giới hạn cho phép; tổng tiền giữa tài khoản nguồn và đích được bảo toàn khi chuyển nội bộ |
| **Queue** | Số phần tử logic bằng số node đang được queue quản lý; head/tail phản ánh đúng cấu trúc |
| **Connection pool** | Số kết nối đang dùng cộng số kết nối nhàn rỗi không vượt giới hạn pool |
| **Reference count** | Bộ đếm phản ánh đúng số owner/reference mạnh theo hợp đồng |
| **Job state** | Một job không thể đồng thời ở hai trạng thái loại trừ nhau như completed và running |
| **Inventory** | Số lượng tồn không âm và mỗi đơn vị hàng chỉ được phân bổ trong giới hạn tồn |

Một bất biến thường liên quan đến **nhiều thao tác**. Nếu chỉ bảo vệ từng phép ghi riêng lẻ mà không bảo vệ quan hệ giữa các trường, trạng thái tổng thể vẫn có thể sai.

### Invariant khác với điều kiện đầu vào

Điều kiện đầu vào kiểm tra dữ liệu có được chấp nhận hay không. Bất biến mô tả điều kiện mà hệ thống phải duy trì sau khi chấp nhận và xử lý dữ liệu. Một hàm có thể kiểm tra đầu vào đúng nhưng vẫn phá bất biến nếu cập nhật trạng thái dùng chung không an toàn.

## 3. Trạng thái ổn định và trạng thái trung gian

Trong một thao tác nhiều bước, trạng thái có thể tạm thời chưa thỏa bất biến trong lúc cập nhật. Điều này có thể chấp nhận nếu:

1. Các thread khác không thể quan sát trạng thái trung gian đó.
2. Thao tác hoàn tất việc khôi phục bất biến trước khi nhả cơ chế bảo vệ.
3. Nếu có lỗi, exception hoặc cancellation, hệ thống có đường phục hồi để không để trạng thái sai bị công bố.

Ví dụ chuyển tiền từ A sang B:

    lock(A và B)
    A.balance = A.balance - amount
    B.balance = B.balance + amount
    unlock(A và B)

Giữa hai phép ghi, tổng số dư tạm thời giảm đi amount. Nếu không thread nào được phép quan sát trạng thái trong khoảng đó, bất biến có thể được xem là được duy trì ở các ranh giới bên ngoài giao dịch. Nếu mở khóa sau khi trừ A nhưng trước khi cộng B, thread khác có thể quan sát trạng thái không hợp lệ.

**Bất biến cần đúng tại ranh giới công bố trạng thái**, và vùng tới hạn phải bao trùm toàn bộ chuỗi thay đổi cần thiết để đưa trạng thái từ hợp lệ này sang hợp lệ khác.

## 4. Vùng tới hạn là gì?

**Critical section** là đoạn thực thi truy cập hoặc thay đổi tài nguyên dùng chung mà tính đúng đắn phụ thuộc vào việc kiểm soát truy cập đồng thời.

Một vùng tới hạn có thể:

- Đọc trạng thái dùng chung để đưa ra quyết định rồi cập nhật trạng thái đó.
- Thực hiện nhiều phép ghi cần được xem như một thay đổi logic thống nhất.
- Cập nhật cấu trúc dữ liệu có nhiều trường liên quan.
- Chuyển quyền sở hữu một tài nguyên.
- Kiểm tra điều kiện rồi tiêu thụ một tài nguyên theo cách không thể tách rời.

Vùng tới hạn không nhất thiết là một hàm riêng hoặc một block có tên đặc biệt. Nó là **ranh giới đồng bộ về mặt ngữ nghĩa**. Cùng một cấu trúc dữ liệu có thể có nhiều vùng tới hạn khác nhau, miễn là tất cả đường truy cập đều tuân thủ cùng invariant và giao thức.

### Ví dụ kiểm tra rồi cập nhật

    if inventory.available >= quantity:
        inventory.available -= quantity
        create_reservation(quantity)

Nếu hai thread chạy đoạn này đồng thời, cả hai có thể cùng đọc thấy đủ hàng trước khi một thread trừ tồn. Cả hai cùng tạo reservation và hệ thống bán vượt tồn kho.

Vùng tới hạn phải bao gồm cả **kiểm tra điều kiện và cập nhật**. Chỉ khóa phép trừ tồn sau khi kiểm tra không giải quyết được race.

## 5. Mutual exclusion: chỉ một bên vào vùng tới hạn

**Mutual exclusion (loại trừ tương hỗ)** bảo đảm tại một thời điểm chỉ một thread được vào vùng tới hạn được bảo vệ bởi cùng một lock.

Mô hình:

    Thread A                 Thread B
       |                        |
       v                        v
    lock(L)                  lock(L)
       |                        |
    critical section         wait
       |                        |
    unlock(L)                   |
                                v
                             lock(L)
                                |
                             critical section
                                |
                             unlock(L)

Mutex thường được dùng để thực hiện mutual exclusion. Khi thread A giữ lock, thread B phải chờ hoặc nhận kết quả thất bại/tạm thời không lấy được lock tùy API.

Mutual exclusion giúp ngăn các thao tác được bảo vệ xen kẽ theo cách phá invariant. Nó không tự bảo vệ dữ liệu nếu có đường truy cập khác bỏ qua lock.

## 6. Lock phải bảo vệ bất biến, không chỉ bảo vệ một dòng lệnh

Một sai lầm phổ biến là khóa từng phép ghi riêng lẻ trong khi logic cần bảo vệ là một chuỗi thao tác.

Ví dụ không đủ:

    lock(counter_lock)
    current = counter
    unlock(counter_lock)

    current = current + 1

    lock(counter_lock)
    counter = current
    unlock(counter_lock)

Hai thread vẫn có thể cùng đọc một giá trị rồi ghi đè kết quả của nhau. Lock cần bao trọn thao tác đọc-sửa-ghi, hoặc dùng atomic operation phù hợp nếu invariant chỉ liên quan tới một giá trị.

Ví dụ:

    lock(counter_lock)
    counter = counter + 1
    unlock(counter_lock)

### Quy tắc thực hành

- Bảo vệ cả bước kiểm tra và bước sử dụng kết quả kiểm tra.
- Bảo vệ toàn bộ nhóm cập nhật cần giữ quan hệ giữa các trường.
- Không nhả lock giữa chừng nếu trạng thái đang ở dạng trung gian mà thread khác có thể quan sát.
- Đảm bảo mọi đường đọc cần thấy trạng thái nhất quán cũng tuân theo giao thức đồng bộ.

## 7. Ví dụ: chuyển tiền giữa hai tài khoản

Giả sử hệ thống có hai tài khoản A và B. Một thao tác chuyển amount từ A sang B cần duy trì:

- Số dư không âm theo chính sách nghiệp vụ.
- Tổng số dư trước và sau giao dịch không đổi, nếu không có phí hoặc điều chỉnh khác.
- Mỗi giao dịch chỉ được áp dụng một lần.

### Cách sai: khóa từng tài khoản riêng nhưng không bảo vệ toàn giao dịch

    lock(A)
    A.balance = A.balance - amount
    unlock(A)

    lock(B)
    B.balance = B.balance + amount
    unlock(B)

Một thread khác có thể đọc A sau khi đã trừ nhưng trước khi B được cộng. Một giao dịch khác có thể chen vào và đưa ra quyết định từ trạng thái trung gian.

### Cách đúng về mặt nguyên tắc

    acquire locks for A and B
    validate A.balance >= amount
    A.balance -= amount
    B.balance += amount
    record transaction
    release locks

Toàn bộ thao tác cần giữ invariant được bảo vệ như một đơn vị logic. Trong hệ thống thực tế, còn cần transaction bền vững, rollback, idempotency và xử lý lỗi lưu trữ; mutex trong bộ nhớ không thay thế transaction database.

### Khóa nhiều tài nguyên

Nếu nhiều giao dịch khóa hai tài khoản, cần một thứ tự khóa nhất quán, chẳng hạn luôn khóa theo account ID tăng dần. Nếu thread 1 khóa A rồi chờ B, trong khi thread 2 khóa B rồi chờ A, hai thread có thể deadlock.

## 8. Ví dụ: invariant của linked list

Một linked list có thể có các trường:

- head: node đầu tiên.
- tail: node cuối cùng.
- size: số node.

Các bất biến:

- Nếu size bằng 0 thì head và tail đều rỗng.
- Nếu size lớn hơn 0 thì head và tail đều trỏ tới node hợp lệ.
- tail.next phải rỗng trong danh sách đơn.
- Đếm số node từ head phải khớp size.

Khi thêm node cuối danh sách, chương trình có thể phải:

1. Tạo node mới.
2. Nếu danh sách rỗng, cập nhật head.
3. Nếu không rỗng, nối tail.next tới node mới.
4. Cập nhật tail.
5. Tăng size.

Nếu thread khác đọc danh sách giữa bước 3 và bước 4, nó có thể nhìn thấy tail cũ nhưng liên kết đã thay đổi. Nếu bước 5 bị bỏ qua, size không còn khớp số node.

Lock cần bảo vệ toàn bộ thay đổi cấu trúc liên quan, trừ khi cấu trúc được thiết kế với thuật toán concurrent riêng có invariant và memory reclamation phù hợp.

## 9. Bất biến của queue producer-consumer

Một queue có thể dùng buffer vòng với:

- read_index: vị trí consumer sẽ lấy.
- write_index: vị trí producer sẽ ghi.
- count hoặc quy tắc phân biệt đầy/rỗng.
- Dữ liệu tại từng slot.

Một số bất biến có thể là:

- Consumer không đọc slot chưa được producer công bố.
- Producer không ghi đè slot còn chứa phần tử chưa được consumer lấy.
- read_index và write_index luôn nằm trong giới hạn buffer.
- count luôn nằm trong khoảng từ 0 tới capacity.

Nếu queue dùng một mutex chung, producer và consumer cập nhật dữ liệu cùng metadata trong vùng tới hạn. Nếu dùng queue lock-free, thuật toán phải bảo đảm các bất biến bằng atomic, ordering và giao thức riêng; không thể chỉ bỏ lock mà giữ nguyên các phép cập nhật thường.

## 10. Đọc cũng có thể cần vùng bảo vệ

Không phải chỉ thao tác ghi mới cần đồng bộ. Một thread đọc nhiều trường trong khi thread khác cập nhật có thể thấy một tổ hợp giá trị không tương ứng với bất kỳ trạng thái hợp lệ nào.

Ví dụ:

    // Thread A
    account.balance = new_balance
    account.status = new_status

    // Thread B
    print(account.balance, account.status)

Nếu B đọc balance mới nhưng status cũ, nó có thể diễn giải sai trạng thái tài khoản. Nếu hai trường phải được quan sát như một snapshot nhất quán, reader cũng cần dùng cùng lock, snapshot/version protocol hoặc cơ chế đồng bộ phù hợp.

### Read lock và write lock

Read-write lock cho phép nhiều reader cùng đọc khi không có writer, nhưng writer cần quyền độc quyền. Cơ chế này có thể hữu ích khi đọc nhiều và ghi ít, nhưng có overhead và nguy cơ writer starvation tùy chính sách.

Không nên dùng read-write lock chỉ vì có nhiều thao tác đọc. Hãy đo chi phí và kiểm tra semantics của thư viện/runtime.

## 11. Atomic operation có thay thế critical section không?

Atomic operation bảo đảm một thao tác trên giá trị được thực hiện nguyên tử theo hợp đồng của runtime/CPU. Nó phù hợp với một số invariant đơn giản:

- Tăng/giảm counter.
- Chuyển cờ trạng thái.
- Cập nhật một con trỏ hoặc chỉ số bằng compare-and-swap.

Nhưng atomic trên từng trường không tự bảo vệ invariant gồm nhiều trường.

Ví dụ, một object có:

    available
    reserved

Invariant:

    available + reserved = total

Nếu hai trường được cập nhật bằng hai atomic riêng biệt, thread đọc vẫn có thể quan sát một tổ hợp trung gian khiến tổng không bằng total. Cần một cơ chế bảo vệ toàn bộ thay đổi, snapshot nhất quán hoặc thuật toán atomic nhiều trường được thiết kế cẩn thận.

### Khi nào atomic phù hợp?

- Trạng thái có thể biểu diễn bằng một biến atomic.
- Phép cập nhật có thể thực hiện bằng một primitive read-modify-write.
- Không cần bảo vệ một chuỗi thao tác dài hoặc nhiều cấu trúc liên quan.
- Ordering và memory reclamation đã được hiểu rõ.

Nếu phải ghép nhiều thao tác để duy trì invariant, mutex thường dễ kiểm chứng hơn.

## 12. Phạm vi lock (lock granularity)

**Lock granularity** mô tả mức dữ liệu hoặc công việc được bảo vệ bởi một lock.

| Kiểu | Đặc điểm | Đánh đổi |
| --- | --- | --- |
| **Coarse-grained lock** | Một lock bảo vệ vùng dữ liệu lớn hoặc nhiều cấu trúc | Dễ suy luận, ít lock; nhưng nhiều thread có thể phải chờ nhau |
| **Fine-grained lock** | Nhiều lock nhỏ bảo vệ các phần độc lập | Có thể tăng concurrency; nhưng phức tạp về thứ tự khóa và deadlock |
| **Per-object lock** | Mỗi đối tượng có lock riêng | Giảm tranh chấp giữa object; tăng metadata và chi phí quản lý |
| **Striped lock** | Một nhóm lock được phân phối theo key/hash | Cân bằng số lock và contention; có thể hai key không liên quan vẫn dùng cùng lock |

### Chọn phạm vi thế nào?

- Bắt đầu từ invariant: các trường nào phải thay đổi cùng nhau?
- Xác định các thao tác nào có thể chạy độc lập.
- Giữ vùng tới hạn ngắn nhưng vẫn bao trọn invariant.
- Tránh gọi I/O, callback không kiểm soát hoặc hàm bên ngoài lâu dài khi đang giữ lock.
- Chỉ tách lock khi có bằng chứng contention và có thể chứng minh invariant vẫn được bảo vệ.

Vùng tới hạn quá rộng làm giảm concurrency; vùng quá hẹp có thể để lộ trạng thái trung gian.

## 13. Thời gian giữ lock và công việc bên ngoài

Một lock nên được giữ trong thời gian cần thiết để bảo vệ trạng thái dùng chung. Nếu giữ lock trong lúc gọi network, ghi file, chờ database hoặc chờ callback bên ngoài, các thread khác có thể bị chặn lâu.

Một cách tổ chức thường tốt hơn:

1. Lấy dữ liệu cần thiết và xác định công việc trong vùng bảo vệ.
2. Cập nhật trạng thái hoặc đánh dấu công việc theo invariant.
3. Nhả lock.
4. Thực hiện I/O hoặc công việc dài bên ngoài lock.
5. Lấy lock lại để công bố kết quả nếu cần, kiểm tra version/trạng thái để bảo đảm kết quả vẫn hợp lệ.

Tuy nhiên, không thể luôn đưa I/O ra ngoài lock nếu thao tác bên ngoài phải nguyên tử cùng với trạng thái trong bộ nhớ. Khi đó cần transaction, state machine hoặc giao thức bền vững phù hợp.

## 14. Lock ordering và deadlock

**Deadlock (bế tắc)** có thể xảy ra khi các thread giữ lock mà thread khác cần, đồng thời chờ lock mà thread kia đang giữ.

Ví dụ:

    Thread A: lock(L1) -> wait(L2)
    Thread B: lock(L2) -> wait(L1)

Không thread nào có thể tiếp tục.

### Quy tắc thứ tự khóa

Nếu một thao tác cần nhiều lock, định nghĩa thứ tự toàn cục, ví dụ:

    acquire lock with lower resource ID first
    acquire lock with higher resource ID second

Mọi đường code phải tuân theo cùng thứ tự. Cách này loại bỏ một nguyên nhân phổ biến của circular wait.

### Các cách giảm rủi ro

- Giữ lock trong thời gian ngắn.
- Không gọi callback không tin cậy khi đang giữ lock.
- Tránh chờ I/O hoặc join thread trong vùng tới hạn.
- Dùng timeout/try-lock khi phù hợp và có đường xử lý thất bại rõ ràng.
- Ghi nhận lock ownership và thứ tự khóa trong tài liệu/diagnostics.
- Dùng công cụ phát hiện deadlock hoặc thread dump khi sự cố xảy ra.

## 15. Giải phóng lock an toàn khi có lỗi

Nếu một thread lấy lock rồi gặp exception, return sớm hoặc cancellation mà không nhả lock, các thread khác có thể bị chặn vô thời hạn.

Một quy tắc quan trọng là **lock phải được nhả trong mọi đường thoát**. Tùy môi trường, có thể dùng:

- RAII/scope guard.
- try/finally.
- defer/cleanup handler.
- Lock guard hoặc context manager.

Pseudocode:

    lock(mutex)
    try:
        update_shared_state()
    finally:
        unlock(mutex)

Không nên tự quản lý cặp lock/unlock rải rác nếu runtime có cơ chế scope-based cleanup an toàn.

### Exception safety của bất biến

Nhả lock đúng lúc vẫn chưa đủ nếu exception xảy ra sau khi chỉ cập nhật một phần trạng thái. Cần bảo đảm một trong các chiến lược:

- Thực hiện thay đổi có thể rollback.
- Chuẩn bị dữ liệu mới trước, sau đó commit trong vùng bảo vệ.
- Dùng transaction có atomic commit.
- Nếu không thể rollback, đánh dấu trạng thái lỗi và ngăn thread khác sử dụng như trạng thái hợp lệ.

## 16. Condition variable: chờ một điều kiện của bất biến

**Condition variable** cho phép thread ngủ cho tới khi một điều kiện trên trạng thái dùng chung có thể đã thay đổi. Nó thường được dùng cùng mutex.

Ví dụ consumer chờ queue không rỗng:

    lock(mutex)
    while queue.is_empty():
        condition.wait(mutex)
    item = queue.pop()
    unlock(mutex)

Producer:

    lock(mutex)
    queue.push(item)
    condition.signal()
    unlock(mutex)

Consumer dùng vòng lặp kiểm tra điều kiện vì:

- Có thể có wakeup giả (spurious wakeup).
- Một thread khác có thể lấy phần tử trước khi consumer vừa thức dậy giành lại lock.
- Tín hiệu chỉ báo điều kiện có thể đã thay đổi, không bảo đảm điều kiện vẫn đúng khi thread chạy tiếp.

Thao tác wait thường nhả mutex khi ngủ và lấy lại mutex trước khi trả quyền điều khiển cho thread. Chi tiết phụ thuộc API.

**Luôn kiểm tra predicate trong khi giữ mutex**, thay vì coi signal là bằng chứng rằng điều kiện chắc chắn đúng.

## 17. Semaphore khác mutex thế nào?

| Cơ chế | Mục đích chính | Cách hiểu |
| --- | --- | --- |
| **Mutex** | Bảo vệ vùng tới hạn bằng quyền sở hữu độc quyền | Một thread giữ lock; thread khác phải chờ |
| **Semaphore** | Điều phối số lượng quyền/slot hoặc báo hiệu | Bộ đếm cho phép một số lượng thao tác/consumer tiếp tục |
| **Condition variable** | Chờ predicate trên trạng thái dùng chung | Thread ngủ cho tới khi được báo hiệu rồi kiểm tra lại điều kiện |
| **Event** | Báo hiệu một sự kiện/trạng thái | Một hoặc nhiều thread chờ tín hiệu theo semantics API |
| **Read-write lock** | Cho phép nhiều reader hoặc một writer | Phù hợp với trạng thái đọc nhiều, ghi ít nếu overhead chấp nhận được |

Semaphore không mặc nhiên có ownership giống mutex. Một thread có thể post/release semaphore theo giao thức ngay cả khi nó không phải thread đã wait trước đó. Dùng sai loại primitive có thể làm invariant khó suy luận.

## 18. Reentrant lock và việc gọi lồng nhau

**Reentrant mutex/lock** cho phép cùng một thread lấy lại lock mà nó đang giữ, thường bằng cách đếm số lần acquire. Điều này có thể hữu ích khi hàm đang giữ lock gọi một hàm khác cũng cần cùng lock.

Tuy nhiên, reentrant lock không tự làm logic an toàn hơn:

- Nó có thể che giấu quan hệ gọi lồng phức tạp.
- Hàm con có thể quan sát trạng thái trung gian do hàm cha chưa hoàn tất cập nhật.
- Việc gọi callback bên ngoài trong lúc giữ reentrant lock vẫn có thể tạo deadlock với lock khác hoặc gây tái nhập không mong muốn.
- Cần release đủ số lần tương ứng với acquire.

Nếu invariant chỉ đúng sau khi hàm ngoài hoàn tất, việc hàm con reenter và đọc trạng thái giữa chừng vẫn có thể sai dù không có thread khác xen vào.

## 19. Reader-writer lock và nguy cơ starvation

Read-write lock cho phép nhiều reader đồng thời khi không có writer đang sở hữu lock. Writer cần quyền độc quyền để thay đổi dữ liệu.

Nó có thể hữu ích khi:

- Đọc thường xuyên hơn ghi.
- Thời gian đọc đủ dài để lợi ích chia sẻ reader bù overhead.
- Reader không giữ lock quá lâu.

Nhưng cần xem chính sách ưu tiên:

- **Reader preference:** reader mới có thể tiếp tục vào, khiến writer chờ lâu nếu reader liên tục đến.
- **Writer preference:** writer được ưu tiên, có thể khiến reader chờ.
- **Fair/fifo policy:** cố gắng phục vụ theo thứ tự, nhưng có thể tăng overhead.

**Starvation (đói tài nguyên)** xảy ra khi một thread liên tục không được cấp quyền dù hệ thống vẫn tiến triển. Chọn primitive cần xét cả tính đúng đắn và liveness.

## 20. Critical section và liveness

Một thiết kế đồng bộ cần quan tâm cả:

- **Safety:** không xảy ra trạng thái sai; invariant được bảo vệ.
- **Liveness:** công việc có thể tiếp tục; thread không bị kẹt vô hạn hoặc bị bỏ đói.

Mutex có thể bảo vệ invariant nhưng chương trình vẫn có liveness kém nếu lock bị giữ quá lâu, deadlock hoặc starvation xảy ra.

Một số khái niệm liên quan:

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Deadlock** | Các bên chờ lẫn nhau và không thể tiếp tục |
| **Starvation** | Một thread liên tục không có cơ hội tiến triển |
| **Livelock** | Các thread vẫn hoạt động nhưng liên tục nhường/đổi trạng thái mà không hoàn tất công việc |
| **Priority inversion** | Thread ưu tiên cao phải chờ lock do thread ưu tiên thấp giữ, trong khi thread trung gian cản trở thread thấp chạy |

Không phải mọi vấn đề liveness đều sửa được bằng cách đổi mutex. Cần phân tích chính sách scheduler, thời gian giữ lock, thứ tự khóa và workload.

## 21. Khi nào không cần lock?

Không phải mọi dữ liệu đều cần vùng tới hạn:

- **Thread-local state:** mỗi thread có bản riêng và không chia sẻ mutable state.
- **Immutable data:** dữ liệu không thay đổi sau khi công bố; nhiều thread có thể đọc chung nếu vòng đời an toàn.
- **Ownership transfer:** chỉ một bên có quyền cập nhật tại một thời điểm.
- **Message passing:** một thành phần sở hữu trạng thái và các bên gửi yêu cầu qua message.
- **Atomic single-variable update:** invariant chỉ liên quan đến một giá trị và primitive atomic đủ bảo đảm.
- **Partitioned state:** mỗi shard/key được một worker sở hữu riêng, giảm chia sẻ trực tiếp.

Giảm chia sẻ mutable state thường giúp đơn giản hóa đồng bộ. Nhưng vẫn phải xem việc công bố dữ liệu, vòng đời object và cách chuyển quyền sở hữu.

## 22. Đồng bộ giữa process

Vùng tới hạn không chỉ xuất hiện giữa thread trong cùng process. Nhiều process có thể ánh xạ cùng shared memory và cùng cập nhật một cấu trúc dữ liệu.

Khi đó cần primitive được thiết kế cho **inter-process synchronization**, chẳng hạn:

- Process-shared mutex.
- Semaphore dùng chung.
- Atomic operation được hỗ trợ cho vùng nhớ chia sẻ theo nền tảng.
- File lock hoặc transaction khi trạng thái nằm trong tệp.
- Giao thức message passing hoặc database transaction.

Không nên giả định mutex thông thường chỉ dùng trong một process có thể đồng bộ đúng giữa nhiều process. Cần kiểm tra thuộc tính và phạm vi hỗ trợ của API hệ điều hành/runtime.

Nếu một process chết khi đang giữ lock hoặc cập nhật shared structure, hệ thống cần quy tắc phục hồi: robust mutex, owner-death detection, journal, version/checksum hoặc khởi tạo lại vùng chia sẻ. Primitive khóa không tự khôi phục invariant bị phá giữa chừng.

## 23. Cách xác định vùng tới hạn từ invariant

Một quy trình thực tế:

1. **Liệt kê trạng thái dùng chung:** biến, object, queue, map, counter, tài nguyên và metadata liên quan.
2. **Viết invariant thành câu kiểm tra được:** ví dụ head/tail/size phải nhất quán; số dư không âm; số slot dùng không vượt capacity.
3. **Liệt kê mọi thao tác có thể làm thay đổi invariant:** create, delete, reserve, release, enqueue, dequeue, transfer.
4. **Tìm các đường đọc cần snapshot nhất quán:** không chỉ writer mà cả reader có thể cần phối hợp.
5. **Xác định ranh giới giao dịch:** những thao tác nào phải được xem là một thay đổi logic không thể chia nhỏ?
6. **Chọn primitive:** mutex, RW lock, atomic, condition variable, semaphore, transaction hoặc message passing.
7. **Đặt phạm vi lock:** bao trọn kiểm tra, thay đổi và công bố trạng thái.
8. **Định nghĩa cleanup/rollback:** xử lý exception, cancellation và process/thread chết.
9. **Kiểm tra lock ordering:** tránh circular wait khi nhiều lock.
10. **Kiểm thử đồng thời:** stress test, race detector, invariant assertions và fault injection khi phù hợp.

### Bảng ví dụ

| Cấu trúc | Invariant | Thao tác cần phối hợp |
| --- | --- | --- |
| Tài khoản | Số dư hợp lệ và giao dịch chuyển tiền bảo toàn tổng | Validate, debit, credit, commit |
| Queue | Không đọc slot rỗng hoặc ghi đè slot chưa tiêu thụ | Check empty/full, đọc/ghi slot, cập nhật index |
| Connection pool | Tổng in-use + idle không vượt max | Check capacity, tạo/nhận/trả connection |
| Linked list | head/tail/size/link nhất quán | Insert, remove, update head/tail/size |
| Job registry | Một job có một trạng thái hợp lệ theo state machine | Claim, start, complete, cancel, retry |

## 24. Chẩn đoán lỗi vùng tới hạn

### Triệu chứng và hướng kiểm tra

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần tìm |
| --- | --- | --- |
| Counter hoặc số lượng bị sai | Read-modify-write không atomic | Trace thao tác, race detector |
| Cấu trúc dữ liệu hỏng | Lock không bao trọn thay đổi nhiều trường | Invariant assertions, crash dump |
| Thread chờ vô hạn | Deadlock hoặc lock không được release | Thread dump, lock ownership, lock order |
| Một thread chờ rất lâu | Starvation hoặc lock contention | Lock wait time, scheduler trace |
| Throughput giảm khi thêm thread | Vùng tới hạn quá rộng hoặc contention | Lock profile, critical-section duration |
| Queue báo rỗng nhưng vẫn có item | Check và pop không được phối hợp | Trace producer/consumer, queue invariant |
| Dữ liệu đọc không nhất quán | Reader không dùng cùng synchronization protocol | Read/write paths, memory ordering |
| Sự cố sau exception | Trạng thái cập nhật dở dang hoặc lock chưa release | Exception path, cleanup, transaction log |

### Công cụ và kỹ thuật

- **Thread dump:** xem thread đang chạy, blocked hoặc waiting.
- **Lock profiling:** đo lock wait, hold time và contention.
- **Race detector:** phát hiện một số truy cập bộ nhớ xung đột không đồng bộ.
- **Invariant assertions:** kiểm tra điều kiện cấu trúc trước/sau thao tác trong môi trường debug/test.
- **Stress testing:** chạy nhiều thread với lịch và dữ liệu đa dạng.
- **Fault injection:** tạo exception, timeout hoặc hủy tác vụ ở các điểm trung gian để kiểm tra cleanup/rollback.

Một stress test không tái hiện lỗi không chứng minh vùng tới hạn đúng. Cần kiểm tra invariant và giao thức đồng bộ ở mọi đường truy cập.

## 25. Ví dụ vận dụng: giới hạn số kết nối trong pool

Giả sử connection pool có giới hạn 20 kết nối. Trạng thái gồm:

- available: số kết nối nhàn rỗi.
- in_use: số kết nối đang được mượn.
- creating: số kết nối đang tạo.

Bất biến:

    available + in_use + creating <= 20

Khi một thread muốn lấy kết nối:

1. Nếu available > 0, lấy một kết nối và cập nhật available/in_use.
2. Nếu không có kết nối nhàn rỗi và tổng dưới giới hạn, đánh dấu một slot đang tạo.
3. Nếu đã đạt giới hạn, chờ hoặc trả lỗi theo chính sách.
4. Khi tạo xong, chuyển creating thành in_use hoặc available tùy bên nhận.
5. Khi trả kết nối, chuyển in_use thành available hoặc đóng nếu kết nối không còn hợp lệ.

Nếu kiểm tra tổng số kết nối và tăng creating không nằm trong cùng vùng bảo vệ, nhiều thread có thể cùng thấy còn slot rồi cùng tạo kết nối vượt giới hạn. Vì vậy, check và reserve slot phải được thực hiện như một thao tác phối hợp.

## 26. Checklist thiết kế vùng tới hạn

- [ ] Đã xác định dữ liệu mutable được chia sẻ giữa những thread/process nào.
- [ ] Đã viết rõ invariant cần duy trì.
- [ ] Đã liệt kê tất cả thao tác có thể phá invariant.
- [ ] Vùng tới hạn bao trọn check-then-act và các cập nhật liên quan.
- [ ] Reader cần snapshot nhất quán cũng tuân theo giao thức đồng bộ.
- [ ] Không có đường truy cập bỏ qua lock/atomic protocol.
- [ ] Lock được nhả trong mọi đường success, error, exception và cancellation.
- [ ] Trạng thái có thể rollback hoặc phục hồi nếu thao tác dừng giữa chừng.
- [ ] Thứ tự lấy nhiều lock được quy định nhất quán.
- [ ] Vùng tới hạn không giữ lock lâu khi chờ I/O hoặc callback bên ngoài.
- [ ] Primitive được chọn phù hợp với phạm vi thread hay process.
- [ ] Có kiểm thử invariant, race, deadlock và contention.

## 27. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Vùng tới hạn chỉ là vài dòng ghi dữ liệu.» | Nó phải bao trọn chuỗi thao tác cần thiết để giữ invariant, có thể gồm cả đọc và kiểm tra. |
| «Chỉ writer cần lock.» | Reader cũng cần phối hợp nếu phải quan sát một snapshot nhất quán. |
| «Khóa từng phép ghi là đủ.» | Nhiều phép ghi có thể tạo invariant nhiều trường; phải bảo vệ cả giao dịch logic. |
| «Atomic từng biến bảo vệ được mọi invariant.» | Atomic riêng lẻ không tự bảo vệ quan hệ giữa nhiều biến. |
| «Có mutex nghĩa là mọi truy cập đều an toàn.» | Mọi đường truy cập liên quan phải tuân thủ cùng protocol. |
| «Giữ lock càng lâu càng an toàn.» | Lock quá lâu làm tăng contention và nguy cơ deadlock; cần giữ đủ lâu để bảo vệ invariant. |
| «Nhả lock là trạng thái tự động hợp lệ.» | Nếu exception làm cập nhật dở dang, phải rollback hoặc đánh dấu trạng thái lỗi trước khi công bố. |
| «Condition signal bảo đảm predicate đúng.» | Thread thức dậy phải lấy lại lock và kiểm tra predicate trong vòng lặp. |
| «Semaphore và mutex giống nhau.» | Mutex bảo vệ quyền sở hữu độc quyền; semaphore điều phối số lượng quyền hoặc tín hiệu. |
| «Reentrant lock loại bỏ mọi deadlock.» | Nó chỉ thay đổi cách cùng thread lấy lại lock; deadlock với lock khác vẫn có thể xảy ra. |
| «Shared memory đã có nghĩa là đồng bộ.» | Ánh xạ chung không tự bảo vệ invariant hoặc ordering. |
| «Stress test chạy qua là chứng minh đúng.» | Lỗi lịch thread có thể hiếm; cần lập luận theo invariant và hợp đồng đồng bộ. |

## 28. Tự kiểm tra

**Câu 1.** Một bất biến là gì? Hãy nêu một bất biến gồm nhiều trường dữ liệu.

**Câu 2.** Vì sao vùng tới hạn của thao tác chuyển tiền phải bao gồm cả trừ tài khoản nguồn và cộng tài khoản đích?

**Câu 3.** Hai thread cùng kiểm tra inventory trước khi trừ tồn. Vì sao chỉ khóa phép trừ không đủ?

**Câu 4.** Một queue có head, tail và size. Vì sao insert cần bảo vệ nhiều cập nhật như một đơn vị logic?

**Câu 5.** Atomic increment có thể thay mutex trong mọi trường hợp cập nhật counter và một trường trạng thái liên quan không?

**Câu 6.** Vì sao condition variable thường được dùng cùng vòng lặp kiểm tra predicate?

**Câu 7.** Hai thread lấy hai lock theo thứ tự ngược nhau có thể tạo lỗi gì? Một cách phòng tránh là gì?

**Câu 8.** Nếu exception xảy ra giữa hai phép ghi trong critical section, chỉ cần nhả lock là đủ không?

**Câu 9.** Một thread đang giữ lock rồi gọi I/O mạng kéo dài. Điều này có thể gây tác động gì?

**Câu 10.** Shared memory giữa hai process có tự được bảo vệ bởi mutex thông thường trong từng process không?

### Gợi ý đáp án

1. Invariant là điều kiện phải đúng tại các ranh giới trạng thái hợp lệ. Ví dụ available + in_use + creating không vượt giới hạn pool.
2. Vì tổng số dư và trạng thái giao dịch phải được chuyển từ một trạng thái hợp lệ sang trạng thái hợp lệ; nhả lock giữa hai phép ghi làm lộ trạng thái trung gian.
3. Hai thread có thể cùng đọc thấy đủ hàng rồi cả hai cùng trừ; check và act phải được phối hợp trong cùng vùng bảo vệ.
4. Vì các trường head, tail, size và liên kết node có quan hệ; cập nhật một phần có thể làm cấu trúc không nhất quán.
5. **Không.** Atomic increment bảo vệ counter nhưng không tự giữ invariant giữa counter và trường trạng thái khác; cần lock hoặc protocol nhiều trường.
6. Vì wakeup có thể giả hoặc predicate có thể đã đổi trước khi thread lấy lại lock; phải kiểm tra lại điều kiện.
7. Có thể gây **deadlock** do circular wait. Quy định thứ tự khóa toàn cục và mọi thread tuân theo thứ tự đó.
8. **Không.** Phải bảo đảm invariant được phục hồi/rollback hoặc đánh dấu trạng thái lỗi trước khi thread khác quan sát; lock vẫn phải được nhả an toàn.
9. Thread khác có thể bị chặn lâu, contention tăng, throughput giảm và deadlock có thể xuất hiện nếu I/O hoặc callback cần lock khác.
10. **Không.** Cần primitive được cấu hình/hỗ trợ cho inter-process synchronization và tuân thủ cùng protocol ở mọi process.

## 29. Ghi nhớ

Khi thiết kế một vùng tới hạn, hãy hỏi:

1. **Trạng thái nào được chia sẻ?** Những thread/process nào có thể truy cập?
2. **Bất biến là gì?** Điều kiện nào phải đúng sau mỗi thao tác logic?
3. **Những bước nào phải đi cùng nhau?** Check, update, publish và cleanup có được bảo vệ như một đơn vị không?
4. **Ai cũng tuân thủ lock protocol chứ?** Reader, writer, callback và đường lỗi có bỏ qua bảo vệ không?
5. **Nếu thao tác thất bại giữa chừng thì sao?** Có rollback, cleanup hoặc trạng thái phục hồi không?
6. **Liveness có được bảo đảm không?** Có deadlock, starvation hoặc lock hold quá lâu không?

Vùng tới hạn là ranh giới đồng bộ để kiểm soát truy cập vào trạng thái dùng chung; invariant là điều kiện mà trạng thái phải giữ tại các ranh giới hợp lệ. Thiết kế tốt bắt đầu bằng việc viết rõ invariant, xác định toàn bộ thao tác có thể phá vỡ nó, rồi chọn lock, atomic, condition variable, transaction hoặc message passing phù hợp. Khóa đúng phạm vi giúp các thread không quan sát trạng thái trung gian sai; khóa quá hẹp làm invariant bị hở, còn khóa quá rộng làm giảm concurrency và tăng thời gian chờ.

Đối với **runtime của chương trình và phần mềm nói chung**, tư duy từ invariant giúp tránh khóa theo cảm tính, bảo vệ đúng cấu trúc dữ liệu và giao dịch, đồng thời cân bằng safety, liveness và hiệu năng trong hệ thống đồng thời.

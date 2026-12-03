# Thuật toán không khóa và phân biệt bảo đảm lock-free với wait-free

## 1. Vì sao cần thuật toán không khóa?

Khi nhiều thread cùng truy cập dữ liệu, cách phổ biến để bảo vệ trạng thái dùng chung là dùng mutex hoặc lock. Một thread lấy lock, thực hiện thao tác trong critical section rồi nhả lock; các thread khác phải chờ. Cách làm này dễ hiểu và phù hợp với nhiều hệ thống, nhưng có thể tạo điểm nghẽn: thread giữ lock bị dừng, bị preempt hoặc gặp lỗi thì những thread cần cùng tài nguyên phải chờ theo.

**Non-blocking algorithm (thuật toán không chặn)** tìm cách phối hợp giữa các thread mà không yêu cầu một thread phải giữ lock độc quyền để những thread khác có thể tiến triển. Các thuật toán này thường dựa trên atomic operations như compare-and-swap (CAS), fetch-and-add hoặc load-linked/store-conditional. Chúng có thể giảm một số dạng deadlock và priority inversion, nhưng thường khó thiết kế, khó kiểm chứng và vẫn có thể tiêu thụ CPU khi cạnh tranh cao.

Bài học thuộc chương **Đồng bộ hóa** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Trọng tâm là các mức bảo đảm tiến triển **obstruction-free, lock-free và wait-free**, cách atomic primitive hỗ trợ thuật toán, và những vấn đề về linearizability, ABA, memory reclamation và memory ordering.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Blocking algorithm** | Thuật toán có thể buộc một thread chờ lock hoặc tài nguyên do thread khác giữ |
| **Non-blocking algorithm** | Thuật toán có bảo đảm tiến triển mà không phụ thuộc một thread giữ lock để cho phép thread khác tiếp tục |
| **Lock-free** | Bảo đảm tiến triển ở cấp toàn hệ thống: khi các thread tiếp tục thực thi, sẽ có thao tác hoàn tất trong một số hữu hạn bước hệ thống, dù một thread riêng lẻ có thể bị trì hoãn |
| **Wait-free** | Mỗi thao tác hoàn tất trong một số bước hữu hạn được chặn trên, bất kể các thread khác cạnh tranh thế nào |
| **Obstruction-free** | Một thao tác hoàn tất nếu được chạy một mình đủ lâu, không bị thao tác đồng thời khác cản trở |
| **Atomic operation** | Thao tác được quan sát như một đơn vị không bị xen giữa theo hợp đồng của nền tảng |
| **Linearizability** | Tính đúng đắn trong đó mỗi thao tác đồng thời có thể được xem như xảy ra tại một thời điểm nguyên tử giữa lúc gọi và lúc trả về |
| **ABA problem** | Giá trị thay đổi từ A sang B rồi trở lại A, khiến CAS không nhận ra trạng thái trung gian |

**Lock-free và wait-free là bảo đảm tiến triển, không phải lời hứa về tốc độ hoặc thời gian đồng hồ.** Một thao tác wait-free có thể vẫn chậm nếu thread không được scheduler cấp CPU; một thuật toán lock-free có thể lặp CAS nhiều lần và tiêu tốn CPU khi contention cao.

## 2. Blocking và non-blocking khác nhau ở đâu?

### 2.1. Critical section dùng lock

Một cấu trúc dữ liệu dùng mutex thường được viết đơn giản:

~~~text
lock(mutex)
    shared_counter = shared_counter + 1
unlock(mutex)
~~~

Nếu Thread A giữ mutex và bị deschedule, Thread B phải chờ cho tới khi A chạy lại và nhả lock. Hệ điều hành có thể chuyển B sang trạng thái blocked để không busy-wait, nhưng tiến triển của B vẫn phụ thuộc vào owner của mutex.

Blocking không đồng nghĩa với sai hoặc chậm. Lock thường giúp code ngắn gọn, dễ chứng minh đúng và hiệu quả khi critical section ngắn, contention thấp. Vấn đề xuất hiện khi thời gian giữ lock không dự đoán được, lock lồng nhau sai thứ tự hoặc thread giữ lock không thể tiếp tục.

### 2.2. Non-blocking không đợi một owner nhả lock

Một thuật toán non-blocking có thể dùng CAS để thử cập nhật trạng thái. Nếu một thread thua cuộc đua, nó đọc trạng thái mới và thử lại hoặc giúp hoàn tất thao tác của thread khác. Không có một mutex owner duy nhất mà mọi thread phải đợi.

~~~text
repeat:
    old = atomic_load(state)
    new = calculate_new_state(old)
until compare_exchange(state, old, new) succeeds
~~~

Đây là mẫu CAS loop đơn giản. Nếu CAS thất bại, thread không bị khóa chờ một owner; nó có thể thử lại. Tuy nhiên, nếu nhiều thread liên tục ghi cùng một vị trí, CAS có thể thất bại nhiều lần và tạo retry storm.

### 2.3. Non-blocking không có nghĩa không bao giờ chờ

Một thread trong thuật toán lock-free có thể bị scheduler tạm dừng, chờ cache line chuyển quyền hoặc lặp CAS. Thuật toán vẫn được gọi là lock-free nếu bảo đảm tiến triển toàn hệ thống theo định nghĩa. Tên gọi không có nghĩa mỗi thread luôn hoàn tất ngay hoặc không có bất kỳ thao tác chờ nào ở các thành phần phụ trợ.

## 3. Ba mức bảo đảm tiến triển

Ba khái niệm obstruction-free, lock-free và wait-free mô tả những mức bảo đảm khác nhau. Có thể hình dung theo thứ tự tăng dần về sức mạnh:

~~~text
Obstruction-free
       |
       v
Lock-free
       |
       v
Wait-free
~~~

Trong mô hình thông dụng, wait-free mạnh hơn lock-free, và lock-free mạnh hơn obstruction-free. Một thuật toán đáp ứng mức mạnh hơn thường đáp ứng các mức yếu hơn, với giả định và mô hình thực thi tương ứng.

### 3.1. Obstruction-free: hoàn tất khi chạy một mình

Thuật toán **obstruction-free** bảo đảm một thao tác sẽ hoàn tất nếu thread đó được chạy liên tục trong một khoảng hữu hạn mà không có thao tác đồng thời khác can thiệp vào cấu trúc liên quan.

Nếu nhiều thread liên tục cạnh tranh, một thread có thể bị thất bại lặp đi lặp lại và không hoàn tất. Bảo đảm chỉ nói rằng khi thread có một khoảng thực thi không bị cản trở, nó có thể tiến triển.

### 3.2. Lock-free: luôn có tiến triển toàn hệ thống

Thuật toán **lock-free** bảo đảm rằng nếu các thread tiếp tục được thực thi, thì trong một số hữu hạn bước hệ thống sẽ có ít nhất một thao tác hoàn tất. Một thread riêng lẻ có thể liên tục thua CAS và không hoàn tất; điều quan trọng là hệ thống vẫn có thao tác khác tiến triển.

Ví dụ, hai thread cùng cập nhật một stack bằng CAS. Thread A có thể thua nhiều lần, nhưng nếu thread B liên tục thành công và push/pop được node, hệ thống vẫn có tiến triển. Lock-free không đảm bảo công bằng giữa A và B.

### 3.3. Wait-free: mọi thao tác đều có giới hạn bước

Thuật toán **wait-free** bảo đảm mỗi thao tác hoàn tất trong một số bước hữu hạn có giới hạn trên, không phụ thuộc số lần thread khác cạnh tranh hoặc làm CAS của nó thất bại. Mỗi thread được bảo đảm tiến triển riêng, theo số bước thực thi của thuật toán.

Đây là bảo đảm mạnh hơn lock-free và khó đạt hơn. Nhiều cấu trúc dữ liệu wait-free cần metadata, descriptor, helping hoặc thiết kế phức tạp để một thread có thể hoàn tất công việc của thread khác.

### 3.4. So sánh trực tiếp

| Bảo đảm | Điều được bảo đảm | Điều không được bảo đảm |
|---|---|---|
| **Obstruction-free** | Một thao tác hoàn tất nếu được chạy một mình đủ lâu | Tiến triển khi nhiều thread liên tục cạnh tranh |
| **Lock-free** | Toàn hệ thống có thao tác hoàn tất liên tục khi các thread tiếp tục chạy | Mỗi thread riêng lẻ đều hoàn tất; công bằng; thời gian chờ cố định |
| **Wait-free** | Mỗi thao tác hoàn tất trong số bước hữu hạn có giới hạn trên | Thời gian đồng hồ cố định nếu thread không được scheduler cấp CPU; hiệu năng luôn cao hơn lock |

### 3.5. Wait-free không đồng nghĩa thời gian thực tuyệt đối

Giới hạn bước của wait-free thường được tính theo số bước của thao tác khi thread thực sự được thực thi. Hệ điều hành vẫn có thể deschedule thread, máy có thể bị ngắt, page fault hoặc cache miss có thể làm thời gian đồng hồ tăng. Vì vậy wait-free là bảo đảm tiến triển của thuật toán, không tự động là bảo đảm deadline real-time.

## 4. Atomic primitives là nền tảng của thuật toán không khóa

### 4.1. Compare-and-swap (CAS)

CAS nhận một vị trí bộ nhớ, giá trị kỳ vọng và giá trị mới. Nó so sánh giá trị hiện tại với giá trị kỳ vọng; nếu bằng nhau, cập nhật sang giá trị mới như một thao tác nguyên tử. Nếu không bằng nhau, cập nhật thất bại và caller có thể nhận giá trị hiện tại để thử lại.

~~~text
compare_exchange(location, expected, desired):
    atomically:
        if *location == expected:
            *location = desired
            return SUCCESS
        else:
            expected = *location
            return FAILURE
~~~

Đây là giả mã mô tả CAS mạnh. API thực tế có thể có biến thể weak CAS cho phép thất bại giả (spurious failure), vì vậy caller thường đặt nó trong vòng lặp. Quy tắc cập nhật biến `expected`, memory ordering và kiểu dữ liệu phụ thuộc API.

### 4.2. Fetch-and-add (FAA)

`fetch_add` tăng một atomic counter và trả về giá trị cũ như một thao tác nguyên tử. Nó hữu ích cho ticket, sequence number hoặc bộ đếm dùng chung. Nhưng một atomic counter duy nhất có thể trở thành điểm contention nếu nhiều core cập nhật với tần suất cao.

### 4.3. Load-linked/store-conditional (LL/SC)

Một số kiến trúc cung cấp cặp thao tác:

- **Load-linked (LL):** đọc giá trị và thiết lập reservation theo cơ chế kiến trúc.
- **Store-conditional (SC):** chỉ ghi nếu reservation vẫn hợp lệ; nếu có can thiệp làm reservation mất hiệu lực, thao tác thất bại.

LL/SC có thể giúp tránh một số dạng ABA ở mức giá trị so với CAS thuần trong những điều kiện kiến trúc nhất định, nhưng không loại bỏ mọi vấn đề lifetime, pointer reuse hoặc giới hạn vùng reservation. Vòng lặp LL/SC vẫn có thể phải thử lại.

### 4.4. Atomic không tự động có nghĩa lock-free

Một API có kiểu atomic có thể được triển khai bằng lệnh phần cứng lock-free, hoặc bằng thư viện dùng lock nội bộ khi kiểu dữ liệu/kích thước/alignment không được phần cứng hỗ trợ. Vì vậy cần phân biệt:

- **Atomicity:** thao tác không bị quan sát ở trạng thái dở dang theo hợp đồng.
- **Lock-free implementation:** thao tác được thực hiện với bảo đảm tiến triển lock-free.
- **Wait-free implementation:** thao tác có giới hạn số bước cho từng caller.

Hãy kiểm tra tài liệu runtime/ABI hoặc thuộc tính lock-free của atomic type trên target thực tế. Không suy luận chỉ từ tên API.

## 5. CAS loop và tranh chấp

### 5.1. Mẫu cập nhật trạng thái

Một thao tác cập nhật có thể đọc trạng thái, tính trạng thái mới rồi CAS:

~~~text
update():
    loop:
        old = atomic_load(state)
        desired = transform(old)
        if CAS(state, old, desired):
            return SUCCESS
~~~

Nếu một thread khác cập nhật `state` sau lần load, CAS thất bại. Thread hiện tại đọc trạng thái mới và tính lại. CAS loop cần bảo đảm `transform(old)` không có side effect không thể lặp lại, vì nó có thể được chạy nhiều lần.

### 5.2. Contention và retry

Khi nhiều thread cùng CAS trên một cache line, chỉ một số thao tác có thể thành công ở mỗi trạng thái. Các thread thất bại phải đọc lại và thử lại. Hệ quả có thể gồm:

- Tăng số lần CAS thất bại.
- Cache line liên tục chuyển quyền giữa các core.
- Tăng coherence traffic và memory bandwidth.
- CPU bị tiêu thụ bởi retry thay vì công việc hữu ích.
- Tail latency tăng dù thuật toán vẫn lock-free.

### 5.3. Backoff

Một số thuật toán dùng **backoff**: sau nhiều lần thất bại, thread chờ một khoảng ngắn hoặc áp dụng delay có biến thiên trước khi thử lại. Backoff có thể giảm contention và đồng bộ hóa các lần retry, nhưng nó không tự nâng bảo đảm lock-free thành wait-free; một thread vẫn có thể phải chờ lâu.

Backoff cần cân nhắc workload và scheduler. Delay quá dài làm tăng latency; delay quá ngắn không giảm được tranh chấp. Một số hệ thống dùng exponential backoff, randomized backoff hoặc pause/yield hint của CPU.

## 6. Tính đúng đắn: linearizability và linearization point

Thuật toán không khóa không chỉ cần tiến triển; nó còn phải trả về kết quả đúng khi các thao tác chồng lấn theo thời gian.

**Linearizability** là một điều kiện đúng đắn mạnh cho object đồng thời. Mỗi thao tác được xem như có một **linearization point** — một thời điểm duy nhất nằm giữa lúc gọi và lúc trả về — tại đó thao tác có hiệu lực như thể các thao tác xảy ra tuần tự theo một thứ tự hợp lệ.

### 6.1. Ví dụ atomic push

Với một stack lock-free đơn giản, thread tạo node mới, đọc head hiện tại, gán `new_node.next = old_head`, rồi CAS head từ `old_head` sang `new_node`. Nếu CAS thành công, đó có thể là linearization point của push: node mới đã trở thành đỉnh stack theo thứ tự nguyên tử.

~~~text
push(value):
    node = allocate_node(value)
    loop:
        old_head = atomic_load(head)
        node.next = old_head
        if CAS(head, old_head, node):
            return
~~~

Đây là phác thảo thuật toán Treiber stack, chưa bao gồm memory ordering, ABA protection và reclamation. Không được xem đoạn giả mã này là triển khai production hoàn chỉnh.

### 6.2. Vì sao linearization point hữu ích?

- Giúp xác định thao tác có hiệu lực tại thời điểm nào.
- Hỗ trợ lập luận về thứ tự giữa các thao tác đồng thời.
- Giúp viết test kiểm tra lịch thực thi cạnh tranh.
- Cho phép phân biệt lỗi correctness với vấn đề performance.

Một thuật toán có thể lock-free nhưng không linearizable nếu các thao tác tạo ra kết quả không phù hợp với semantics công bố. Progress guarantee và correctness guarantee là hai trục cần kiểm tra riêng.

## 7. ABA problem: giá trị giống nhau nhưng lịch sử đã đổi

### 7.1. Tình huống

CAS có thể kiểm tra một pointer hiện tại vẫn bằng địa chỉ A. Nhưng trong lúc thread tạm dừng, địa chỉ đó có thể trải qua chuỗi:

~~~text
Thread 1 đọc head = A

Thread 2:
    thay head A → B
    loại A khỏi cấu trúc
    allocator tái sử dụng địa chỉ A cho node khác
    thay head B → A

Thread 1 tiếp tục:
    CAS(head, A, C) thành công
~~~

Thread 1 chỉ thấy giá trị hiện tại là A, không biết object tại địa chỉ A đã thay đổi hoặc node cũ đã bị loại bỏ. Đây là **ABA problem**. CAS so sánh giá trị hiện tại, không tự so sánh toàn bộ lịch sử.

### 7.2. Tagged pointer/version counter

Một cách giảm ABA là ghép pointer với version counter:

~~~text
state = (pointer, version)

Before: (A, 10)
After:  (A, 12)
~~~

Dù pointer trở lại A, version đã đổi nên CAS so sánh cả cặp sẽ thất bại. Cách này phụ thuộc khả năng atomic của cặp giá trị, kích thước pointer, alignment và khả năng version wraparound. Counter hữu hạn có thể quay vòng; cần đánh giá tốc độ cập nhật và giả định thời gian tồn tại.

### 7.3. Hazard pointers và delayed reclamation

Một cách khác là ngăn node bị thu hồi/tái sử dụng trong khi thread có thể đang giữ tham chiếu. **Hazard pointer** cho phép thread công bố node mà nó đang truy cập. Reclaimer trì hoãn deallocate node cho tới khi không còn hazard pointer nào bảo vệ nó.

Điều này giải quyết một phần vấn đề use-after-free và address reuse, nhưng cần protocol đúng: thread phải công bố hazard, xác minh pointer chưa đổi rồi mới dereference; reclaimer phải quét hazard trước khi thu hồi. Hazard pointer không tự sửa mọi ABA nếu thuật toán có các trạng thái logic khác nhau nhưng cùng pointer vẫn hợp lệ; có thể vẫn cần version/tag.

## 8. Memory reclamation: khi nào được giải phóng node?

Trong cấu trúc dữ liệu lock-free, thread có thể đọc pointer tới node trong lúc thread khác loại node khỏi cấu trúc. **Loại node khỏi cấu trúc (logical removal) không đồng nghĩa có thể giải phóng bộ nhớ ngay (physical reclamation).** Thread khác có thể vẫn đang dereference node.

### 8.1. Hazard pointers

Mỗi thread công bố một hoặc nhiều pointer đang sử dụng. Node bị loại được đưa vào retire list. Khi quét hazard records, node nào không còn được thread nào bảo vệ mới đủ điều kiện deallocate.

Đánh đổi:

- Cần công bố và xác minh hazard đúng thứ tự.
- Có chi phí quét hazard records.
- Thread bị treo khi giữ hazard có thể trì hoãn thu hồi node.
- Số slot hazard có thể giới hạn số pointer bảo vệ đồng thời.

### 8.2. Epoch-based reclamation

Thread tham gia vào một epoch/critical section. Node bị loại được retire trong epoch hiện tại; chỉ khi mọi participant đã rời các epoch cũ hoặc đi qua mốc an toàn, node mới được thu hồi.

Ưu điểm là có thể amortize chi phí theo nhóm node. Hạn chế là một participant bị treo hoặc không báo quiescent state có thể làm việc thu hồi bị trì hoãn, khiến bộ nhớ giữ lại tăng.

### 8.3. Read-copy-update (RCU)

RCU thường phù hợp với workload nhiều reader, ít writer. Writer tạo/công bố phiên bản mới, rồi trì hoãn giải phóng phiên bản cũ cho tới khi mọi reader có thể đang dùng phiên bản cũ đã đi qua **grace period**.

RCU có thể giúp reader rất nhẹ, nhưng yêu cầu tuân thủ read-side critical section, quy tắc cập nhật và grace period. Không thể tự do giữ pointer ra ngoài read-side section nếu lifetime không được bảo đảm.

### 8.4. Garbage collection và memory reclamation

Managed runtime có tracing GC có thể giữ object sống khi còn reachable, nhờ đó giảm nhu cầu tự giải phóng node sau khi unlink. Nhưng collector cần hiểu references; raw pointer trong native code hoặc vùng nhớ không được đăng ký có thể không được theo dõi. Runtime có thể cần handle, pinning hoặc API native-memory riêng.

## 9. Memory ordering và publication

Atomic primitive thường có memory ordering đi kèm. Đúng atomicity chưa đủ nếu thuật toán còn công bố dữ liệu hoặc liên kết node cho thread khác.

### 9.1. Release khi công bố, acquire khi nhận

Một mẫu thường gặp:

~~~text
Producer:
    node.value = 42
    atomic_store_release(shared_pointer, node)

Consumer:
    node = atomic_load_acquire(shared_pointer)
    if node != null:
        read(node.value)
~~~

Release store công bố các thao tác khởi tạo trước đó; acquire load quan sát giá trị được công bố có thể thiết lập quan hệ đồng bộ để consumer thấy nội dung đã khởi tạo theo memory model. Ví dụ giả định API và điều kiện đồng bộ phù hợp.

### 9.2. Relaxed ordering

Relaxed atomic bảo đảm atomicity của chính vị trí atomic theo hợp đồng, nhưng không tự tạo ordering với các trường dữ liệu khác. Nó có thể phù hợp với counter thống kê độc lập; thường không đủ để công bố node đã khởi tạo.

### 9.3. Compare-exchange success và failure ordering

Một số API cho phép chỉ định memory order riêng cho CAS thành công và thất bại. Nhánh thành công có thể thay đổi shared state; nhánh thất bại thường chỉ quan sát giá trị hiện tại và lặp lại. Chọn ordering quá yếu có thể làm lỗi visibility; chọn quá mạnh có thể hạn chế tối ưu. Cần dựa vào proof của thuật toán và quy tắc API, không sao chép tùy tiện ordering từ ví dụ khác.

## 10. Lock-free counter, stack và queue

### 10.1. Atomic counter

Một counter dùng `fetch_add` có thể tránh mutex cho phép tăng đơn giản. Tuy nhiên, nếu nhiều core liên tục cập nhật cùng cache line, nó có thể trở thành điểm contention. Có thể dùng per-thread counters rồi tổng hợp nếu semantics cho phép đọc giá trị gần đúng hoặc chấp nhận độ trễ cập nhật.

### 10.2. Treiber stack

Treiber stack dùng một atomic head pointer. Push tạo node rồi CAS head; pop đọc head và next rồi CAS head sang next. CAS thành công là linearization point thường dùng trong lập luận.

Điểm khó của pop là node có thể bị thread khác thu hồi sau khi thread hiện tại đọc pointer nhưng trước khi nó dereference `next`. Cần memory reclamation như hazard pointer, epoch hoặc cơ chế tương đương. ABA cũng cần được xử lý.

### 10.3. Lock-free queue

Một số queue dùng atomic head/tail và CAS để cho nhiều producer/consumer enqueue/dequeue. Queue có thể dùng dummy node, sequence number hoặc per-slot state. Chi tiết thuật toán quyết định linearization point, khả năng lock-free, giới hạn capacity và cách reclaim node.

Không nên kết luận mọi queue mang tên “concurrent” hoặc “atomic” đều lock-free. Cần xem progress guarantee thực sự của implementation và các thao tác phụ trợ.

### 10.4. Bounded queue và unbounded queue

Bounded queue có capacity cố định có thể dùng array và sequence counter, tránh cấp phát node trong mỗi enqueue. Unbounded linked queue cần quản lý cấp phát và reclamation node. Bounded queue có thể trả “full” ngay cả khi thuật toán wait-free; đó là kết quả hợp lệ theo semantics, không phải thao tác bị treo.

## 11. Lock-free có bảo đảm công bằng không?

Không. **Lock-free bảo đảm tiến triển toàn hệ thống, không bảo đảm mỗi thread đều được phục vụ.** Một thread có thể liên tục thua CAS trong khi thread khác liên tục thành công. Đó là starvation ở cấp thread dù thuật toán vẫn lock-free.

Wait-free mạnh hơn ở điểm mỗi thao tác có giới hạn số bước của riêng nó. Tuy nhiên, wait-free không nhất thiết bảo đảm công bằng về CPU time giữa các thread; scheduler vẫn quyết định thread nào được chạy. Một thread không được scheduler cấp CPU thì chưa thể hoàn tất thao tác dù thuật toán có giới hạn bước.

| Thuộc tính | Lock-free | Wait-free |
|---|---|---|
| Có tiến triển toàn hệ thống | Có | Có |
| Mỗi thread có giới hạn bước hoàn tất | Không | Có |
| Một thread có thể bị starvation do cạnh tranh | Có | Không do số lần retry của thuật toán, nếu thread tiếp tục được chạy |
| Bảo đảm fairness của scheduler | Không | Không |
| Đảm bảo thời gian wall-clock | Không | Không |

## 12. Non-blocking không có nghĩa không dùng CPU khi chờ

Một CAS loop có thể liên tục thử lại khi thất bại. Thread không bị block trên mutex nhưng vẫn tiêu thụ CPU. Nếu contention cao, hệ thống có thể tốn nhiều cycles cho thao tác không thành công.

Các chiến lược giảm chi phí có thể gồm:

- Backoff hoặc randomized delay.
- Giảm số thread cập nhật cùng một vị trí.
- Partition state hoặc dùng per-thread/per-core counters.
- Batch nhiều cập nhật thành một thao tác.
- Chọn cấu trúc dữ liệu phù hợp với tỷ lệ reader/writer.
- Dùng lock khi contention thấp và critical section ngắn, nếu đơn giản hơn và nhanh hơn.

Lock-free là một lựa chọn thiết kế để đạt progress guarantee nhất định; không phải mục tiêu phải áp dụng cho mọi cấu trúc dữ liệu.

## 13. Cancellation, thread failure và helping

Một lợi ích của lock-free là thread bị preempt giữa thao tác thường không giữ một mutex mà mọi thread khác phải chờ. Nhưng điều đó không có nghĩa thread chết ở bất kỳ điểm nào cũng vô hại.

Một số thuật toán dùng **descriptor** để mô tả thao tác đang tiến hành. Thread khác có thể phát hiện descriptor chưa hoàn tất và **help** hoàn thành thao tác đó. Helping giúp tránh một thread bị dừng làm hệ thống kẹt tại một trạng thái trung gian.

Tuy nhiên, cần xử lý:

- Thread bị hủy khi đang giữ hazard pointer hoặc tham gia epoch.
- Descriptor được publish nhưng không được hoàn tất hoặc reclaim.
- Callback/cleanup không chạy khi thread bị terminate bất thường.
- Thread chết trong khi đang sửa metadata phụ trợ.
- Tài nguyên ngoài thuật toán như buffer, file hoặc handle bị bỏ quên.

Không nên dùng cancellation bất đồng bộ tùy tiện trong code lock-free. Thường cần cancellation cooperative, cleanup rõ ràng và quy tắc participant deregistration.

## 14. Khi nào nên dùng lock-free hoặc wait-free?

Lock-free/wait-free có thể hữu ích khi:

- Cần tránh một thread giữ lock làm chặn toàn bộ nhóm.
- Có yêu cầu latency hoặc tiến triển rõ ràng.
- Cấu trúc dữ liệu được truy cập rất thường xuyên và lock contention đã được đo.
- Có đội ngũ đủ khả năng kiểm chứng memory ordering và reclamation.
- Runtime/CPU cung cấp atomic primitive phù hợp trên target.

Lock hoặc mutex thường phù hợp hơn khi:

- Critical section ngắn và contention thấp.
- Dữ liệu cần cập nhật nhiều trường như một invariant phức tạp.
- Tính đúng đắn dễ chứng minh hơn bằng lock.
- Chi phí CAS retry và reclamation cao hơn chi phí lock.
- Cần bảo trì dễ dàng hoặc hỗ trợ nhiều nền tảng.

Wait-free đặc biệt hữu ích trong một số hệ thống cần giới hạn bước xử lý cho từng operation, nhưng thiết kế thường phức tạp và có thể tăng metadata, memory footprint hoặc chi phí bình thường.

## 15. Đo lường và kiểm thử thuật toán không khóa

Đừng chỉ đo throughput tổng. Một thuật toán lock-free có thể đạt throughput cao nhưng một số thread bị starvation hoặc tail latency rất lớn.

| Chỉ số | Ý nghĩa |
|---|---|
| **Throughput** | Số thao tác hoàn tất trong một đơn vị thời gian |
| **Per-thread completion count** | Số thao tác mỗi thread hoàn tất, giúp phát hiện mất công bằng |
| **CAS failure/retry count** | Mức độ cạnh tranh trên atomic state |
| **p95/p99 latency** | Độ trễ ở phần đuôi phân phối |
| **CPU cycles per operation** | Chi phí tính toán và retry cho mỗi thao tác thành công |
| **Memory retained by reclamation** | Bộ nhớ giữ lại do hazard/epoch/RCU chưa tới thời điểm thu hồi |
| **Cache/coherence events** | Chuyển cache line và contention phần cứng nếu công cụ hỗ trợ |
| **Progress under preemption** | Hệ thống có tiếp tục tiến triển khi một participant bị tạm dừng không |

### 15.1. Kiểm thử correctness

- Kiểm thử nhiều thread với lịch chạy cạnh tranh khác nhau.
- Kiểm tra linearizability bằng history của invocation/response nếu có công cụ phù hợp.
- Kiểm thử ABA và pointer reuse.
- Kiểm tra reclamation khi thread bị pause lâu.
- Kiểm thử memory ordering trên nhiều kiến trúc nếu hỗ trợ.
- Kiểm tra capacity/full/empty và đường lỗi.
- Chạy sanitizer hoặc stress test phù hợp, hiểu rằng không công cụ nào chứng minh thuật toán đúng tuyệt đối.

### 15.2. Benchmark công bằng

Khi so sánh với mutex, cần giữ workload, số worker, dữ liệu và môi trường giống nhau. Đo cả low contention lẫn high contention; thử thread bị preempt; báo cáo throughput, latency và CPU consumption. Một microbenchmark chỉ chạy một thread không thể chứng minh lợi ích của thuật toán concurrent.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Lock-free nghĩa là không có lock trong source.” | Đây là progress guarantee của thuật toán/implementation; atomic primitive có thể có fallback nội bộ tùy nền tảng. |
| “Lock-free bảo đảm mọi thread đều hoàn tất.” | Chỉ bảo đảm tiến triển toàn hệ thống; một thread có thể starvation. |
| “Wait-free nghĩa thao tác luôn hoàn tất trong vài microsecond.” | Nó giới hạn số bước thuật toán, không bảo đảm wall-clock time hoặc scheduling. |
| “Atomic operation luôn lock-free.” | Atomicity và lock-free implementation là hai thuộc tính khác nhau. |
| “CAS loop chắc chắn lock-free.” | Cần xem toàn bộ thuật toán, primitive, allocation và reclamation phụ trợ. |
| “CAS thành công chứng minh object chưa từng thay đổi.” | ABA có thể làm giá trị trở lại A dù trạng thái trung gian đã thay đổi. |
| “Unlink node thì có thể free ngay.” | Thread khác có thể vẫn đang dereference node; cần reclamation an toàn. |
| “Lock-free đồng nghĩa không có deadlock ở mọi thành phần.” | Thuật toán chính có thể lock-free nhưng allocator, logging hoặc callback phụ trợ vẫn có thể block. |
| “Wait-free luôn nhanh hơn lock-free.” | Bảo đảm tiến triển mạnh hơn nhưng chi phí thiết kế/thực thi có thể cao hơn. |
| “Không block thì không tiêu thụ CPU khi chờ.” | Retry loop có thể busy-spin và dùng nhiều CPU. |
| “Lock-free bảo đảm fairness.” | Một thread có thể liên tục thua CAS dù hệ thống vẫn tiến triển. |
| “GC tự động giải quyết mọi vấn đề pointer.” | Native pointer, pinning, handle và vùng ngoài heap vẫn cần hợp đồng lifetime. |

## 17. Tổng hợp: chọn mức bảo đảm phù hợp

~~~mermaid
flowchart TD
    A["Cần đồng bộ trạng thái dùng chung"] --> B{"Lock có đáp ứng latency và throughput?"}
    B -->|"Có"| C["Dùng lock đơn giản, dễ kiểm chứng"]
    B -->|"Không / cần progress guarantee"| D{"Yêu cầu tiến triển nào?"}
    D -->|"Hệ thống có tiến triển"| E["Xem xét lock-free"]
    D -->|"Mỗi operation có giới hạn bước"| F["Xem xét wait-free"]
    E --> G["Chứng minh correctness, ABA và reclamation"]
    F --> G
    G --> H["Đo throughput, fairness, latency và CPU cost"]
    H --> I["Kiểm chứng trên target thực tế"]
~~~

Obstruction-free bảo đảm thao tác có thể hoàn tất khi chạy một mình; lock-free bảo đảm có thao tác nào đó trong hệ thống liên tục hoàn tất; wait-free bảo đảm từng thao tác có giới hạn bước. Những bảo đảm này không tự nói lên thuật toán nhanh, công bằng hoặc có deadline wall-clock.

Khi thiết kế thuật toán không khóa, hãy xác định **progress guarantee cần đạt, atomic primitive thực sự được hỗ trợ, linearization point, memory ordering, khả năng ABA, thời điểm reclaim object và hành vi khi thread bị preempt hoặc dừng bất thường**. Sau đó đo trên workload thật và so sánh với phương án dùng lock. Cách tiếp cận này giúp chọn đúng mức bảo đảm cho runtime phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.

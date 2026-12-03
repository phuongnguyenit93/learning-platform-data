# Tài nguyên dùng chung giữa các luồng trong cùng tiến trình

Một tiến trình có thể chạy nhiều luồng thực thi cùng lúc. Các luồng thường cùng làm việc trên một không gian địa chỉ và có thể cùng sử dụng bộ nhớ, tệp, socket, cấu hình, bộ cấp phát và những đối tượng runtime khác. Việc chia sẻ này giúp các luồng trao đổi dữ liệu nhanh, nhưng cũng khiến một thao tác của luồng này có thể ảnh hưởng tới luồng khác. Nếu không xác định rõ quyền sở hữu, thời điểm truy cập và cách đồng bộ, chương trình có thể gặp dữ liệu sai, hỏng trạng thái, deadlock hoặc lỗi chỉ xuất hiện khi tải cao.

Bài học thuộc chương **Luồng thực thi** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Trọng tâm là quan hệ giữa các luồng trong cùng tiến trình, không giới hạn ở mô hình API hay cú pháp của một ngôn ngữ.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt trạng thái riêng của luồng với tài nguyên dùng chung ở cấp tiến trình.
2. Nhận diện những vùng bộ nhớ và đối tượng hệ thống mà nhiều luồng có thể cùng truy cập.
3. Giải thích vì sao chia sẻ tài nguyên tạo ra nhu cầu đồng bộ và quy tắc hiển thị dữ liệu.
4. Chọn cơ chế phù hợp như mutex, read-write lock, condition variable, semaphore hoặc atomic operation.
5. Nhận diện race condition, data race, deadlock, starvation và lỗi vòng đời tài nguyên.
6. Thiết kế quyền sở hữu, thời gian sống và cách đóng tài nguyên dùng chung an toàn.
7. Đọc sơ đồ producer-consumer và phân tích những điểm cần đồng bộ trong runtime.

## 1. Một tiến trình, nhiều luồng

**Luồng thực thi** (*thread*) là một đơn vị thực thi có trạng thái điều khiển riêng, được hệ điều hành hoặc runtime lập lịch. Một tiến trình có thể có một hoặc nhiều luồng. Trên hệ thống đa luồng thông dụng, các luồng trong cùng tiến trình chia sẻ nhiều tài nguyên của tiến trình, đặc biệt là không gian địa chỉ, nhưng mỗi luồng vẫn có trạng thái thực thi riêng.

Mô hình khái niệm:

```mermaid
flowchart TB
    P["Tiến trình"]
    P --> AS["Không gian địa chỉ dùng chung"]
    P --> PR["Tài nguyên cấp tiến trình"]
    P --> T1["Luồng A"]
    P --> T2["Luồng B"]
    P --> T3["Luồng C"]
    AS --> CODE["Mã và thư viện"]
    AS --> DATA["Dữ liệu toàn cục / heap / vùng ánh xạ"]
    PR --> H["Handle / descriptor / socket"]
    T1 --> S1["Thanh ghi, PC, stack, TLS riêng"]
    T2 --> S2["Thanh ghi, PC, stack, TLS riêng"]
    T3 --> S3["Thanh ghi, PC, stack, TLS riêng"]
```

Sơ đồ thể hiện mô hình phổ biến. Chi tiết tài nguyên thuộc tiến trình hay luồng có thể khác giữa hệ điều hành, host và runtime. Một số thuộc tính bảo mật hoặc trạng thái tín hiệu có thể được quản lý theo luồng trên nền tảng này nhưng theo phạm vi khác trên nền tảng khác.

### 1.1. Những gì thường dùng chung

Trong một tiến trình đa luồng, các luồng thường có thể cùng truy cập:

- **Mã chương trình và thư viện đã nạp:** các luồng thực thi những đoạn mã trong cùng ảnh tiến trình.
- **Dữ liệu toàn cục và dữ liệu tĩnh:** các vùng dữ liệu tồn tại trong phạm vi tiến trình.
- **Heap và đối tượng được cấp phát động:** đối tượng có thể được tham chiếu từ nhiều luồng nếu có đường truyền tham chiếu.
- **Vùng nhớ được ánh xạ:** gồm mapping tệp và vùng chia sẻ mà tiến trình đã thiết lập.
- **Bảng tham chiếu tài nguyên của tiến trình:** chẳng hạn file descriptor hoặc handle trên nhiều hệ thống.
- **Các đối tượng runtime cấp tiến trình:** bộ cấp phát, cache, cấu hình, registry callback hoặc bộ quản lý tác vụ.

"Chia sẻ" nghĩa là nhiều luồng có khả năng truy cập cùng trạng thái hoặc cùng đối tượng. Nó không tự động có nghĩa mọi luồng đều có quyền ghi, mọi truy cập đều an toàn, hoặc mọi thay đổi lập tức được luồng khác quan sát.

### 1.2. Những gì thường riêng cho từng luồng

Mỗi luồng thường có:

| Trạng thái riêng | Vai trò |
| --- | --- |
| Bộ đếm lệnh / instruction pointer | Xác định vị trí thực thi của luồng. |
| Tập thanh ghi được lưu khi chuyển ngữ cảnh | Giữ trạng thái tính toán riêng. |
| Stack riêng | Chứa khung gọi hàm và dữ liệu cục bộ gắn với luồng. |
| Thread-local storage (TLS) | Cung cấp dữ liệu có một bản riêng cho mỗi luồng. |
| Trạng thái lập lịch | Trạng thái chạy, sẵn sàng, chờ, ưu tiên hoặc thông tin điều phối. |
| Trạng thái đồng bộ riêng | Ví dụ luồng đang chờ mutex hoặc condition variable nào. |

Một biến cục bộ thường được đặt trong stack của luồng, nhưng không nên suy ra mọi biến cục bộ đều luôn nằm trên stack. Compiler hoặc runtime có thể tối ưu, giữ giá trị trong thanh ghi hoặc đặt dữ liệu ở nơi khác. Điều quan trọng là **ngữ nghĩa quyền sở hữu và thời gian sống**, không phải chỉ vị trí vật lý.

### 1.3. Bảng so sánh cấp tiến trình và cấp luồng

| Khía cạnh | Thường ở cấp tiến trình | Thường ở cấp luồng |
| --- | --- | --- |
| Không gian địa chỉ | Dùng chung giữa các luồng cùng tiến trình. | Không có không gian địa chỉ riêng trong mô hình luồng thông thường. |
| Heap / dữ liệu toàn cục | Có thể được nhiều luồng truy cập. | Không tự động tách bản sao theo luồng. |
| Stack | Tiến trình có các stack của những luồng thuộc nó. | Mỗi luồng có stack riêng. |
| Thanh ghi và PC | Không có một PC duy nhất đại diện mọi luồng. | Mỗi luồng có trạng thái thanh ghi/PC riêng. |
| File descriptor / handle | Bảng tham chiếu thường dùng chung hoặc có ngữ nghĩa chia sẻ tương đương. | Mỗi luồng có thể giữ biến cục bộ chứa số descriptor, nhưng số đó vẫn tham chiếu bảng tiến trình. |
| TLS | Tiến trình chứa cơ chế/quản lý TLS. | Mỗi luồng có giá trị TLS riêng. |
| Vòng đời | Tiến trình kết thúc khi thực thể tiến trình kết thúc theo quy tắc hệ thống. | Luồng có thể kết thúc độc lập trong khi tiến trình và các luồng khác vẫn tiếp tục. |

## 2. Không gian địa chỉ dùng chung

Các luồng trong cùng tiến trình thường nhìn thấy cùng một không gian địa chỉ ảo. Nếu luồng A có một tham chiếu tới đối tượng trong heap và truyền tham chiếu đó cho luồng B, B có thể đọc hoặc sửa cùng đối tượng nếu quyền và quy tắc thực thi cho phép.

```mermaid
flowchart LR
    subgraph T["Cùng một tiến trình"]
        A["Luồng A"] --> P1["Con trỏ p"]
        B["Luồng B"] --> P2["Con trỏ q"]
        P1 --> O["Đối tượng X trong heap"]
        P2 --> O
    end
```

Hai con trỏ có thể mang cùng địa chỉ hoặc các tham chiếu khác nhau tới cùng đối tượng. Nếu cả hai luồng cùng sửa đối tượng mà không có đồng bộ, kết quả phụ thuộc cách các thao tác xen kẽ và quy tắc memory model.

### 2.1. Dữ liệu dùng chung không nhất thiết là dữ liệu toàn cục

Đối tượng chia sẻ có thể đến từ nhiều nguồn:

- Biến toàn cục hoặc biến tĩnh.
- Đối tượng được cấp phát trên heap rồi truyền cho luồng khác.
- Vùng nhớ được ánh xạ từ tệp.
- Vùng shared memory do runtime hoặc host cung cấp.
- Bộ đệm dùng chung, queue, cache hoặc registry.
- Đối tượng hệ thống được tham chiếu thông qua handle.

Ví dụ, một luồng đọc dữ liệu từ socket và đặt các bản ghi vào queue; một luồng khác lấy bản ghi từ queue để xử lý. Queue có thể là đối tượng heap được hai luồng cùng tham chiếu, dù nó không phải biến toàn cục.

### 2.2. Chia sẻ địa chỉ không tự bảo đảm an toàn

Cần tách ba câu hỏi:

1. **Có thể truy cập không?** Địa chỉ và quyền truy cập có hợp lệ trong ngữ cảnh luồng không?
2. **Có thể nhìn thấy thay đổi không?** Quy tắc đồng bộ và memory model có bảo đảm luồng đọc thấy dữ liệu đã công bố không?
3. **Thao tác có thể xen kẽ an toàn không?** Nếu nhiều luồng cùng đọc/ghi, có cơ chế bảo vệ tính nhất quán không?

Việc một con trỏ hợp lệ trả lời câu hỏi thứ nhất, không tự trả lời hai câu hỏi còn lại.

## 3. Các loại tài nguyên dùng chung

### 3.1. Dữ liệu và đối tượng trong bộ nhớ

Các đối tượng trong heap, dữ liệu toàn cục, bảng tra cứu, cache và bộ đệm có thể được chia sẻ giữa các luồng. Chúng có thể là:

- **Bất biến** (*immutable*): sau khi tạo và công bố, không còn bị sửa.
- **Có thể thay đổi nhưng có chủ sở hữu đơn:** một luồng chịu trách nhiệm sửa; luồng khác giao tiếp qua thông điệp hoặc giao thức.
- **Có thể thay đổi và truy cập đồng thời:** nhiều luồng đọc/ghi, cần đồng bộ phù hợp.
- **Được bảo vệ theo vùng:** chỉ được truy cập khi giữ khóa tương ứng.
- **Được quản lý bằng thao tác nguyên tử:** trạng thái được cập nhật bằng atomic operation theo memory order đã định.

Phân loại này giúp chọn chiến lược. Dữ liệu bất biến thường đơn giản hơn vì không có tranh chấp ghi; dữ liệu thay đổi cần quy tắc rõ về quyền sửa và thời điểm quan sát.

### 3.2. Bộ cấp phát và heap dùng chung

Trong một tiến trình, nhiều luồng có thể cùng yêu cầu cấp phát và giải phóng bộ nhớ. Bộ cấp phát cần xử lý truy cập đồng thời tới metadata của heap hoặc các vùng quản lý nội bộ. Một bộ cấp phát đa luồng có thể dùng khóa, vùng cache theo luồng hoặc nhiều arena để giảm tranh chấp.

Điều đó không có nghĩa mọi thao tác cấp phát đều an toàn trong mọi hoàn cảnh. Nếu một luồng giải phóng đối tượng trong khi luồng khác vẫn sử dụng, lỗi có thể xảy ra dù bản thân bộ cấp phát hỗ trợ đa luồng. **Thread-safe allocator không thay thế quyền sở hữu đối tượng.**

Các lỗi vòng đời thường gặp:

- Dùng con trỏ sau khi đối tượng đã bị giải phóng (*use-after-free*).
- Giải phóng cùng đối tượng nhiều lần (*double free*).
- Giữ tham chiếu tới đối tượng đã hết thời gian sống.
- Truy cập metadata của đối tượng trong lúc luồng khác thay đổi cấu trúc.
- Rò rỉ vì không có luồng nào chịu trách nhiệm giải phóng.

### 3.3. Tệp, socket và handle

Nhiều hệ thống cho phép các luồng cùng dùng bảng file descriptor hoặc handle của tiến trình. Hai luồng có thể cùng ghi vào một socket, đọc từ cùng một tệp hoặc đóng một descriptor mà luồng khác đang sử dụng.

Cần phân biệt:

- **Biến descriptor:** số nguyên hoặc giá trị handle mà luồng lưu trong biến cục bộ.
- **Bảng tham chiếu:** cấu trúc cấp tiến trình hoặc host dùng để tra cứu đối tượng.
- **Đối tượng mở bên dưới:** trạng thái tệp/socket do kernel hoặc dịch vụ quản lý.
- **Trạng thái giao thức:** vị trí đọc/ghi, thứ tự thông điệp hoặc trạng thái kết nối.

Hai luồng dùng cùng một descriptor không có nghĩa các chuỗi thao tác của chúng tự động được ghép thành một giao dịch. Nếu thứ tự hoặc ranh giới thông điệp quan trọng, ứng dụng cần khóa, một luồng sở hữu I/O, queue hoặc giao thức khác.

### 3.4. Runtime và thư viện

Runtime có thể duy trì các đối tượng dùng chung như:

- Bộ cấp phát và quản lý heap.
- Bộ lập lịch tác vụ hoặc thread pool.
- Bảng đăng ký callback và bộ xử lý sự kiện.
- Cache metadata, cấu hình hoặc kết quả tính toán.
- Bộ đếm, logger, telemetry và hàng đợi I/O.

Một thư viện được gọi từ nhiều luồng cần có hợp đồng rõ: thread-safe, reentrant, chỉ an toàn nếu caller đồng bộ, hay chỉ cho phép một luồng sử dụng. Việc thư viện được nạp một lần vào tiến trình không có nghĩa mọi hàm trong thư viện đều an toàn khi gọi đồng thời.

## 4. Tranh chấp và lỗi khi chia sẻ

### 4.1. Race condition

**Race condition** xảy ra khi kết quả hoặc hành vi phụ thuộc vào thứ tự/thời điểm xen kẽ của các thao tác đồng thời. Không phải mọi race condition đều là data race; ví dụ hai luồng cùng tranh quyền ghi một tài nguyên nhưng có dùng khóa vẫn có thể tạo ra thứ tự thắng/thua ảnh hưởng nghiệp vụ.

Ví dụ tăng biến đếm:

```text
counter = 10

Luồng A: đọc counter -> 10
Luồng B: đọc counter -> 10
Luồng A: tính 10 + 1 -> 11
Luồng B: tính 10 + 1 -> 11
Luồng A: ghi 11
Luồng B: ghi 11

Kết quả cuối: 11, trong khi kỳ vọng hai lượt tăng là 12.
```

Một thao tác nhìn như một câu lệnh ở mức mã nguồn có thể gồm nhiều bước đọc, tính và ghi. Không nên giả định nó là nguyên tử nếu hợp đồng của nền tảng không bảo đảm.

### 4.2. Data race

**Data race** là trường hợp nhiều luồng truy cập cùng vị trí bộ nhớ, có ít nhất một truy cập ghi, các truy cập không được phối hợp bằng cơ chế đồng bộ được memory model công nhận. Trong một số mô hình ngôn ngữ, data race làm hành vi chương trình không được xác định; trong các nền tảng khác, quy tắc có thể được mô tả khác.

Phân biệt:

| Khái niệm | Trọng tâm |
| --- | --- |
| Race condition | Kết quả phụ thuộc cách các hoạt động đồng thời xen kẽ. |
| Data race | Truy cập bộ nhớ đồng thời vi phạm quy tắc đồng bộ/memory model. |
| Atomicity violation | Một thao tác nghiệp vụ cần được xem như một đơn vị nhưng bị xen giữa bởi thao tác khác. |
| Ordering/visibility bug | Thay đổi hoặc thứ tự công bố dữ liệu không được luồng khác quan sát theo kỳ vọng. |

Có thể có race condition dù mọi truy cập bộ nhớ riêng lẻ đều atomic, nếu chuỗi nghiệp vụ gồm nhiều thao tác không được bảo vệ cùng nhau. Ngược lại, một data race có thể khiến hành vi không còn được bảo đảm ngay cả khi thử nghiệm thường cho kết quả “đúng”.

### 4.3. Visibility và memory ordering

Trong môi trường đa lõi, mỗi lõi có thể dùng cache và cơ chế thực thi riêng. CPU, compiler và runtime có thể thay đổi thứ tự thực hiện nội bộ trong phạm vi được mô hình bộ nhớ cho phép. Vì vậy, không nên dựa vào việc “luồng A ghi trước nên luồng B chắc chắn thấy ngay” nếu không có quan hệ đồng bộ.

Một thao tác đồng bộ có thể thiết lập quan hệ **happens-before** giữa việc công bố dữ liệu và việc đọc dữ liệu. Ví dụ, luồng A ghi dữ liệu rồi thực hiện thao tác release; luồng B thực hiện thao tác acquire tương ứng và sau đó đọc dữ liệu. Nếu quan hệ đồng bộ được thiết lập theo memory model, B có thể dựa vào những ghi trước release được công bố.

```mermaid
sequenceDiagram
    participant A as Luồng A
    participant M as Bộ nhớ dùng chung
    participant B as Luồng B
    A->>M: Ghi payload
    A->>M: Công bố trạng thái (release)
    B->>M: Đọc trạng thái (acquire)
    B->>M: Đọc payload sau khi quan sát trạng thái
```

Sơ đồ minh họa quan hệ đồng bộ ở mức khái niệm. Cú pháp và bảo đảm cụ thể của release/acquire phụ thuộc API và memory model. Chỉ dùng một biến cờ thông thường mà không đồng bộ có thể không đủ để công bố dữ liệu an toàn.

## 5. Cơ chế đồng bộ phổ biến

Đồng bộ (*synchronization*) điều phối quyền truy cập và thứ tự quan sát giữa các luồng. Chọn cơ chế dựa trên loại tài nguyên, kiểu truy cập và thời gian giữ trạng thái.

| Cơ chế | Công dụng | Cần chú ý |
| --- | --- | --- |
| Mutex / lock | Bảo vệ vùng trạng thái dùng chung để một luồng truy cập độc quyền tại một thời điểm. | Khóa phải được giải phóng trên mọi đường đi; tránh gọi code có thể chờ lâu khi đang giữ khóa. |
| Read-write lock | Cho phép nhiều reader đồng thời nhưng writer cần quyền độc quyền theo quy tắc. | Có thể gây starvation cho reader hoặc writer nếu chính sách không cân bằng. |
| Condition variable | Cho phép luồng chờ một điều kiện trên trạng thái dùng chung. | Phải kiểm tra điều kiện trong vòng lặp dưới cùng giao thức khóa; tín hiệu không tự lưu thành sự kiện vĩnh viễn. |
| Semaphore | Quản lý số lượng quyền/slot hoặc báo hiệu theo bộ đếm. | Phân biệt semaphore đếm và binary; xác định ai tăng/giảm và khi nào. |
| Atomic operation | Thực hiện cập nhật nguyên tử trên một biến/trạng thái hỗ trợ. | Chọn memory ordering phù hợp; atomic trên một biến không tự bảo vệ nhiều biến liên quan. |
| Barrier | Đồng bộ nhiều luồng tại một điểm trước khi tiếp tục. | Cần xác định đủ thành viên tham gia; một luồng mất tích có thể làm các luồng khác chờ mãi. |
| Message queue / channel | Chuyển dữ liệu qua thông điệp thay vì chia sẻ mutable state trực tiếp. | Cần quản lý dung lượng, thứ tự, lỗi và quyền sở hữu thông điệp. |

### 5.1. Mutex bảo vệ một bất biến

Một mutex thường bảo vệ một vùng trạng thái mà các trường phải thay đổi cùng nhau để giữ bất biến. Ví dụ, một hàng đợi cần giữ đồng bộ cả con trỏ đầu, con trỏ cuối và số lượng phần tử.

```text
lock(queue_mutex)
    if queue không rỗng:
        item = lấy phần tử đầu
        cập nhật head và count
unlock(queue_mutex)
```

Đoạn mã giả chỉ minh họa giao thức. Trong triển khai, phải bảo đảm khóa được mở trên mọi đường đi, kể cả khi có lỗi hoặc hủy tác vụ. Có thể dùng cơ chế tự giải phóng khóa theo phạm vi hoặc cleanup handler phù hợp với môi trường.

### 5.2. Condition variable và vòng lặp kiểm tra điều kiện

Một condition variable cho phép luồng chờ đến khi trạng thái được thay đổi. Điều kiện thật sự nằm trong biến trạng thái được bảo vệ bởi mutex, không nằm trong tín hiệu đơn lẻ.

```text
lock(mutex)
while queue is empty and not shutting_down:
    wait(condition, mutex)

if queue has item:
    item = dequeue(queue)
unlock(mutex)
```

Vòng lặp cần thiết vì luồng có thể thức dậy mà điều kiện chưa còn đúng, nhiều luồng cùng thức dậy hoặc nền tảng cho phép wake-up không gắn với điều kiện nghiệp vụ. Sau khi được đánh thức, luồng phải kiểm tra lại trạng thái.

### 5.3. Atomic operation

Atomic operation phù hợp cho trạng thái nhỏ có quy tắc cập nhật rõ, như bộ đếm, cờ dừng hoặc thao tác compare-and-swap. Nhưng không nên biến mọi cấu trúc dữ liệu thành nhiều atomic độc lập rồi cho rằng toàn bộ cấu trúc tự an toàn.

Ví dụ:

```text
atomic_increment(active_workers)
if atomic_load(active_workers) == 0:
    publish_idle()
```

Nếu quyết định nghiệp vụ phụ thuộc đồng thời vào nhiều biến, cần bảo vệ quan hệ giữa chúng bằng lock, transaction hoặc thiết kế dữ liệu phù hợp. Atomic đảm bảo tính nguyên tử của thao tác được hỗ trợ, không tự đảm bảo bất biến phức hợp.

### 5.4. Message passing và ownership đơn

Một cách giảm tranh chấp là chỉ cho một luồng sở hữu và thay đổi một cấu trúc dữ liệu; các luồng khác gửi yêu cầu qua queue. Chủ sở hữu xử lý tuần tự, sau đó gửi kết quả về.

Cách này có thể giảm số khóa và làm rõ quyền sửa. Đổi lại, queue có thể trở thành nút nghẽn hoặc điểm lỗi; cần xác định giới hạn hàng đợi, backpressure, thứ tự và xử lý khi consumer dừng.

## 6. Ví dụ: producer-consumer với queue dùng chung

Giả sử một luồng nhận dữ liệu từ nguồn bên ngoài và đưa công việc vào queue; một nhóm luồng khác lấy công việc để xử lý. Queue là tài nguyên dùng chung giữa các luồng.

```mermaid
flowchart LR
    P["Producer"] --> Q["Queue dùng chung"]
    Q --> C1["Consumer A"]
    Q --> C2["Consumer B"]
    Q --> C3["Consumer C"]
    C1 --> R["Kết quả"]
    C2 --> R
    C3 --> R
```

Các điểm cần xác định:

- Ai tạo queue và ai chịu trách nhiệm giải phóng?
- Queue có giới hạn dung lượng không?
- Producer làm gì khi queue đầy: chờ, từ chối, bỏ dữ liệu hay áp dụng backpressure?
- Consumer lấy phần tử theo thứ tự nào?
- Khi shutdown, producer dừng trước hay consumer dừng trước?
- Nếu consumer lỗi giữa xử lý, công việc có được đưa lại queue không?
- Có bảo đảm một công việc chỉ được xử lý một lần, ít nhất một lần hay có thể lặp?

### 6.1. Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Queue
    participant C as Consumer
    P->>Q: enqueue(item)
    Q-->>P: accepted / full
    C->>Q: dequeue()
    Q-->>C: item
    C->>C: process(item)
    C-->>Q: acknowledge / retry theo giao thức
```

Đây là giao thức khái niệm. Một queue trong bộ nhớ có thể không cần ack bền vững, trong khi một broker hoặc hàng đợi lưu trữ có thể cần ack để xác định công việc đã hoàn tất.

### 6.2. Trạng thái queue cần bảo vệ

Một queue dạng vòng có thể có các trường:

```text
buffer[capacity]
head
tail
count
closed
```

Nếu producer và consumer cập nhật các trường này đồng thời mà không có giao thức đồng bộ đúng, queue có thể:
- Ghi đè phần tử chưa được đọc.
- Đọc lại phần tử cũ.
- Tính sai số lượng phần tử.
- Nhầm queue rỗng với queue đầy.
- Tiếp tục nhận việc sau khi đã đóng.
- Làm hỏng con trỏ đầu/cuối.

Dùng mutex đơn giản có thể bảo vệ toàn bộ bất biến. Một queue lock-free cũng có thể đúng, nhưng cần thiết kế thuật toán và memory ordering rất cẩn thận; "không dùng khóa" không có nghĩa là "không cần đồng bộ".

## 7. Deadlock, livelock và starvation

Đồng bộ có thể ngăn dữ liệu bị hỏng nhưng cũng tạo ra các vấn đề tiến triển.

### 7.1. Deadlock

**Deadlock** xảy ra khi các luồng chờ nhau theo một vòng phụ thuộc khiến không luồng nào có thể tiếp tục.

Ví dụ:

```mermaid
flowchart LR
    A["Luồng A giữ Lock 1"] -->|"chờ"| L2["Lock 2"]
    B["Luồng B giữ Lock 2"] -->|"chờ"| L1["Lock 1"]
    L1 --> A
    L2 --> B
```

Bốn điều kiện kinh điển thường dùng để phân tích deadlock:
1. Có tài nguyên độc quyền (*mutual exclusion*).
2. Luồng giữ một tài nguyên trong khi chờ tài nguyên khác (*hold and wait*).
3. Tài nguyên không bị thu hồi cưỡng bức trong điều kiện đang xét (*no preemption*).
4. Có vòng chờ (*circular wait*).

Phá vỡ ít nhất một điều kiện có thể loại bỏ kiểu deadlock tương ứng. Biện pháp thường dùng gồm thứ tự khóa toàn cục, giảm số khóa cần giữ cùng lúc, tránh gọi callback không kiểm soát khi đang giữ khóa và dùng timeout có xử lý phục hồi.

### 7.2. Livelock

**Livelock** xảy ra khi các luồng vẫn hoạt động và liên tục phản ứng với nhau nhưng không đạt tiến triển hữu ích. Ví dụ, hai luồng cùng nhường khóa cho nhau theo một quy tắc lặp lại, khiến cả hai liên tục thử lại nhưng không hoàn tất công việc.

### 7.3. Starvation

**Starvation** xảy ra khi một luồng liên tục không được cấp quyền truy cập hoặc tài nguyên cần thiết, dù hệ thống vẫn có hoạt động. Một writer có thể bị các reader liên tục vượt lên trong read-write lock; một tác vụ ưu tiên thấp có thể bị trì hoãn bởi tác vụ ưu tiên cao.

### 7.4. Bảng so sánh

| Vấn đề | Có hoạt động? | Có tiến triển hữu ích? | Dấu hiệu |
| --- | --- | --- | --- |
| Deadlock | Các luồng liên quan thường đứng chờ. | Không. | Vòng chờ khóa/tài nguyên. |
| Livelock | Có, liên tục thử lại hoặc phản ứng. | Không hoặc rất ít. | CPU hoạt động nhưng công việc không hoàn tất. |
| Starvation | Hệ thống và luồng khác vẫn hoạt động. | Một luồng bị bỏ đói. | Thời gian chờ của một nhóm tăng kéo dài. |
| Contention | Có tranh giành tài nguyên. | Có thể vẫn tiến triển nhưng chậm. | Nhiều luồng chờ cùng khóa hoặc điểm nóng. |

## 8. Thread-safe, reentrant và an toàn khi chia sẻ

Các thuật ngữ này thường bị dùng lẫn lộn nhưng diễn tả những tính chất khác nhau.

- **Thread-safe:** thành phần có thể được gọi từ nhiều luồng theo hợp đồng mà không làm hỏng trạng thái nội bộ hoặc tạo hành vi sai trong phạm vi được bảo đảm.
- **Reentrant:** một thao tác có thể được gọi lại trước khi lần gọi trước hoàn tất mà không làm hỏng trạng thái của lần gọi trước; tính chất này thường quan trọng khi có callback, đệ quy hoặc ngắt.
- **Immutable:** trạng thái không thay đổi sau khi được công bố; nhiều luồng có thể đọc mà không cần khóa ghi.
- **Thread-compatible / caller-synchronized:** thành phần có thể dùng trong chương trình đa luồng nếu caller cung cấp đồng bộ theo hướng dẫn.

Một hàm thread-safe không nhất thiết làm cho cả chuỗi nghiệp vụ của caller atomic. Ví dụ, hai lời gọi riêng lẻ đều thread-safe nhưng chuỗi "đọc số dư → kiểm tra → trừ tiền" vẫn có thể bị xen giữa nếu không có transaction hoặc khóa bảo vệ toàn bộ bất biến.

### 8.1. Kiểm tra hợp đồng của thư viện

Khi dùng thư viện từ nhiều luồng, cần biết:
- Hàm có thể được gọi đồng thời không?
- Đối tượng trả về có được chia sẻ giữa các luồng không?
- Caller có cần giữ lock bên ngoài không?
- Hàm có dùng trạng thái toàn cục hoặc TLS không?
- Callback có thể được gọi từ luồng khác hoặc gọi lồng nhau không?
- Có quy tắc về thứ tự tạo/hủy đối tượng không?

Không nên kết luận một thư viện an toàn đa luồng chỉ vì nó không gây lỗi trong thử nghiệm đơn giản.

## 9. Vòng đời và quyền sở hữu tài nguyên dùng chung

Chia sẻ làm phức tạp câu hỏi **ai có quyền kết thúc thời gian sống của đối tượng**.

### 9.1. Một chủ sở hữu, nhiều người dùng

Một thiết kế dễ hiểu là xác định một chủ sở hữu chịu trách nhiệm tạo và hủy tài nguyên; các luồng khác chỉ mượn hoặc dùng trong khoảng thời gian đã thỏa thuận.

Ví dụ:
- Luồng quản lý tạo queue và đóng queue khi shutdown.
- Worker lấy phần tử nhưng không tự giải phóng cấu trúc queue.
- Các luồng được thông báo dừng và rời khỏi queue trước khi queue bị hủy.

Mô hình này giảm nguy cơ một luồng hủy đối tượng trong khi luồng khác còn tham chiếu.

### 9.2. Tham chiếu và thời gian sống

Nếu nhiều luồng giữ tham chiếu tới cùng đối tượng, phải có quy tắc xác định đối tượng còn sống đến khi nào. Các chiến lược thường gặp:
- Chủ sở hữu quản lý vòng đời và chờ mọi người dùng hoàn tất.
- Reference counting theo cơ chế an toàn đa luồng.
- Phạm vi thời gian sống gắn với nhóm tác vụ hoặc một phase.
- Message passing để chuyển quyền sở hữu thay vì chia sẻ tham chiếu mutable.
- Epoch/hazard-pointer hoặc kỹ thuật chuyên biệt cho cấu trúc dữ liệu đồng thời.

Không có một chiến lược duy nhất phù hợp mọi ứng dụng. Reference count cũng có thể có chu kỳ tham chiếu hoặc chi phí tranh chấp; cơ chế chuyên biệt cần tuân thủ chặt chẽ hợp đồng.

### 9.3. Hủy luồng và dọn dẹp

Khi một luồng kết thúc, trạng thái riêng của luồng có thể được thu hồi. Nhưng các tài nguyên dùng chung do luồng mở hoặc tham chiếu có thể vẫn thuộc tiến trình. Cần phân biệt:
- Tài nguyên chỉ luồng đó sở hữu.
- Tài nguyên tiến trình được nhiều luồng sử dụng.
- Tài nguyên hệ thống có tham chiếu do luồng tạo.
- Tác động bên ngoài đã xảy ra trước khi luồng kết thúc.

Hủy luồng bất đồng bộ có thể làm gián đoạn thao tác khi bất biến đang ở trạng thái dở dang. Nhiều runtime khuyến nghị hủy hợp tác tại các điểm an toàn hoặc gửi tín hiệu dừng để luồng tự hoàn tất cleanup. Không nên giả định bất kỳ loại cancellation nào cũng tự giải phóng mọi khóa và tài nguyên đúng cách.

### 9.4. Đóng tài nguyên dùng chung

Nếu một luồng đóng descriptor hoặc socket mà các luồng khác đang dùng, hành vi có thể phụ thuộc API và thời điểm. Có thể xảy ra lỗi thao tác, descriptor bị tái sử dụng cho đối tượng khác, hoặc kết nối thay đổi trạng thái.

Một giao thức shutdown an toàn thường cần:
1. Công bố trạng thái không nhận công việc mới.
2. Ngăn các luồng bắt đầu thao tác mới trên tài nguyên.
3. Chờ hoặc hủy có kiểm soát những thao tác đang diễn ra.
4. Đóng tài nguyên một lần theo quyền sở hữu đã định.
5. Thông báo kết thúc cho các luồng liên quan.

## 10. Mô hình thiết kế để giảm chia sẻ mutable state

Không phải mọi hệ thống đều cần dùng khóa cho mọi đối tượng. Có những cách tổ chức giảm số trạng thái cần đồng bộ.

| Mô hình | Ý tưởng | Lợi ích | Đánh đổi |
| --- | --- | --- | --- |
| Immutable data | Công bố dữ liệu rồi không sửa. | Đọc đồng thời đơn giản. | Cần tạo phiên bản mới khi cập nhật. |
| Single-writer | Chỉ một luồng sửa một vùng trạng thái. | Dễ xác định quyền sở hữu. | Có thể tạo điểm nghẽn ở writer. |
| Message passing | Luồng trao đổi thông điệp, không sửa trực tiếp trạng thái của nhau. | Ranh giới và quyền sở hữu rõ. | Có chi phí truyền, queue và backpressure. |
| Lock-based sharing | Dùng mutex/RW lock bảo vệ vùng trạng thái. | Dễ biểu đạt bất biến phức hợp. | Có contention, deadlock hoặc starvation nếu thiết kế kém. |
| Atomic data structures | Dùng primitive nguyên tử và thuật toán đồng thời. | Có thể giảm khóa trong trường hợp phù hợp. | Khó thiết kế, kiểm thử và bảo trì. |
| Thread-local state | Mỗi luồng có bản trạng thái riêng. | Giảm tranh chấp ghi. | Cần tổng hợp kết quả và quản lý bộ nhớ theo luồng. |

### 10.1. Khi nào dùng thread-local?

TLS phù hợp cho trạng thái chỉ có ý nghĩa trong từng luồng, chẳng hạn:
- Bộ đệm tạm.
- Ngữ cảnh chẩn đoán.
- Bộ đếm cục bộ trước khi tổng hợp.
- Trạng thái thư viện cần tách theo luồng.

TLS không phù hợp nếu dữ liệu cần được chia sẻ tức thời giữa các luồng hoặc cần một giá trị duy nhất ở cấp tiến trình. Khi luồng kết thúc, dữ liệu TLS của nó thường được dọn theo quy tắc runtime; nếu giá trị TLS giữ tham chiếu tới đối tượng dùng chung, vẫn cần xem xét vòng đời đối tượng đó.

### 10.2. Sharding và giảm điểm nóng

Một bộ đếm toàn cục bị hàng trăm luồng cập nhật có thể trở thành điểm tranh chấp. Có thể chia thành nhiều bộ đếm theo nhóm hoặc theo luồng rồi tổng hợp định kỳ. Đây là một cách **sharding** trạng thái.

Đánh đổi: số liệu tổng hợp có thể không phản ánh tức thời; cần xác định mức chính xác và độ trễ chấp nhận được. Không dùng kỹ thuật này nếu hợp đồng yêu cầu mỗi lần đọc phải có giá trị nhất quán tức thời.

## 11. Đọc sơ đồ và xác định nơi cần đồng bộ

Khi gặp một sơ đồ nhiều luồng, hãy đánh dấu:
- Đối tượng nào có nhiều hơn một luồng đọc?
- Đối tượng nào có nhiều hơn một luồng ghi?
- Ai sở hữu và ai có quyền hủy?
- Có bất biến nào liên quan nhiều trường?
- Cơ chế nào thiết lập visibility và ordering?
- Một luồng có thể kết thúc trong khi luồng khác đang dùng tài nguyên không?

Ví dụ:

```mermaid
flowchart TB
    subgraph P["Một tiến trình"]
        Q["Queue dùng chung"]
        C["Cấu hình bất biến"]
        M["Bộ đếm mutable"]
        A["Luồng nhận dữ liệu"]
        B["Luồng xử lý 1"]
        D["Luồng xử lý 2"]
        A -->|"ghi"| Q
        B -->|"đọc/xóa"| Q
        D -->|"đọc/xóa"| Q
        A -->|"đọc"| C
        B -->|"đọc"| C
        D -->|"đọc"| C
        B -->|"cập nhật"| M
        D -->|"cập nhật"| M
    end
    Q -.-> L1["Cần đồng bộ queue"]
    M -.-> L2["Cần atomic hoặc lock"]
    C -.-> L3["Có thể đọc đồng thời nếu đã công bố bất biến an toàn"]
```

Sơ đồ gợi ý:
- Queue có cả producer và nhiều consumer, nên cấu trúc queue cần giao thức đồng bộ.
- Bộ đếm mutable có nhiều writer, nên cần atomic hoặc khóa theo yêu cầu.
- Cấu hình bất biến có thể đọc đồng thời nếu việc khởi tạo và công bố được đồng bộ đúng.

## 12. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Các luồng cùng tiến trình có stack chung." | Mỗi luồng thường có stack riêng; chúng chia sẻ không gian địa chỉ và có thể truy cập stack của nhau nếu có tham chiếu và quyền phù hợp, nhưng không nên làm vậy tùy tiện. |
| "Mỗi luồng có heap riêng." | Heap thường thuộc phạm vi tiến trình/runtime và có thể được nhiều luồng dùng chung. Bộ cấp phát có thể có cache hoặc arena riêng để tối ưu. |
| "Cùng tiến trình nghĩa là truy cập dữ liệu luôn an toàn." | Cùng địa chỉ không tạo ra đồng bộ, atomicity hoặc memory visibility. |
| "Một câu lệnh tăng biến luôn là thao tác nguyên tử." | Một biểu thức có thể gồm nhiều thao tác máy; phải dựa vào bảo đảm của API/ISA/memory model. |
| "Thread-safe nghĩa là mọi chuỗi gọi đều atomic." | Tính thread-safe của từng hàm không bảo vệ bất biến của chuỗi nghiệp vụ nhiều bước. |
| "Dùng atomic là không cần lock ở bất kỳ đâu." | Atomic phù hợp cho trạng thái nhất định; cấu trúc nhiều trường có thể cần khóa hoặc giao thức khác. |
| "Đóng descriptor ở một luồng chỉ ảnh hưởng luồng đó." | Descriptor có thể tham chiếu bảng tài nguyên cấp tiến trình; đóng có thể ảnh hưởng luồng khác đang dùng. |
| "Luồng kết thúc thì mọi tài nguyên nó từng dùng đều bị xóa." | Tài nguyên tiến trình hoặc đối tượng có tham chiếu khác có thể còn tồn tại. |
| "Không có crash nghĩa là không có race." | Race có thể chỉ làm sai kết quả hiếm gặp hoặc gây lỗi khi tải và timing thay đổi. |
| "Không dùng khóa luôn nhanh hơn." | Cấu trúc lock-free có thể có chi phí retry, cache contention và độ phức tạp cao. |

## 13. Bài tập tự kiểm tra

### Bài 1. Bộ đếm dùng chung

Hai luồng cùng tăng một bộ đếm được lưu trong heap. Hãy giải thích vì sao kết quả có thể thiếu lượt tăng và đề xuất hai cách bảo vệ.

**Gợi ý:** Thao tác đọc-sửa-ghi có thể bị xen kẽ. Có thể dùng mutex để bảo vệ vùng cập nhật hoặc atomic increment nếu chỉ cần cập nhật một bộ đếm và API hỗ trợ.

### Bài 2. Stack và heap

Một luồng tạo đối tượng trong heap rồi gửi tham chiếu cho luồng khác. Luồng tạo kết thúc trước khi luồng nhận dùng xong đối tượng. Có nhất thiết đối tượng mất đi không?

**Gợi ý:** Không nhất thiết. Thời gian sống đối tượng heap không tự kết thúc cùng stack của luồng tạo, nhưng phải có cơ chế sở hữu/quản lý để đối tượng chưa bị giải phóng khi luồng nhận còn dùng.

### Bài 3. Hai luồng cùng đọc socket

Hai luồng cùng đọc một socket để phân tích dữ liệu. Vì sao dữ liệu có thể bị chia cho hai luồng theo cách ứng dụng không mong muốn? Nêu một cách tổ chức khác.

**Gợi ý:** Socket là luồng dữ liệu hoặc có quy tắc nhận riêng; các lần đọc có thể lấy những phần khác nhau. Có thể để một luồng sở hữu socket rồi chuyển thông điệp đã phân tách qua queue cho worker.

### Bài 4. Đóng tài nguyên trong lúc shutdown

Một luồng quản lý đóng socket ngay khi nhận tín hiệu dừng, trong khi worker khác vẫn đang ghi. Hãy chỉ ra rủi ro và thứ tự shutdown an toàn hơn.

**Gợi ý:** Worker có thể thao tác trên descriptor đã đóng hoặc gặp trạng thái kết nối bất ngờ. Cần ngừng nhận việc, công bố trạng thái dừng, chờ/hủy worker theo chính sách rồi đóng socket sau khi không còn người dùng.

### Bài 5. Deadlock hai khóa

Luồng A khóa X rồi chờ Y; luồng B khóa Y rồi chờ X. Hãy mô tả vòng chờ và đưa ra một biện pháp phòng tránh.

**Gợi ý:** Hai luồng tạo circular wait. Có thể áp dụng thứ tự khóa toàn cục và yêu cầu mọi luồng lấy X trước Y, hoặc giảm việc giữ nhiều khóa cùng lúc.

### Bài 6. Công bố dữ liệu

Luồng A điền một cấu trúc rồi đặt cờ "ready"; luồng B thấy cờ và đọc cấu trúc. Vì sao một cờ thông thường có thể không đủ?

**Gợi ý:** Memory model có thể không thiết lập quan hệ đồng bộ và visibility giữa hai luồng. Cần cơ chế release/acquire, mutex hoặc API đồng bộ tương ứng để công bố dữ liệu đúng.

## Ghi nhớ

- Các luồng trong cùng tiến trình thường **chia sẻ không gian địa chỉ và nhiều tài nguyên cấp tiến trình**, nhưng mỗi luồng có trạng thái thực thi, stack và TLS riêng.
- Chia sẻ địa chỉ không tự tạo ra **quyền sở hữu, atomicity, visibility hay ordering**.
- Dữ liệu dùng chung cần được phân loại: bất biến, single-writer, mutable có khóa hoặc được quản lý bằng atomic/message passing.
- Mutex, read-write lock, condition variable, semaphore, atomic, barrier và queue giải quyết những nhu cầu đồng bộ khác nhau.
- Race condition, data race, deadlock, livelock, starvation và contention là những vấn đề khác nhau; phải xác định đúng loại để chọn cách xử lý.
- Tài nguyên dùng chung cần có chủ sở hữu, thời gian sống và giao thức shutdown rõ ràng; kết thúc một luồng không đồng nghĩa hủy mọi tài nguyên tiến trình.
- Thread-safe của một hàm không bảo đảm chuỗi nghiệp vụ nhiều bước là atomic; luôn đọc hợp đồng của thư viện/runtime.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.

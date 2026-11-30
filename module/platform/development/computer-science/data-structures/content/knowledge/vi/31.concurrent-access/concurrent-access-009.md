# Phân biệt blocking, lock-free và wait-free

> **Chương:** Truy cập đồng thời
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Khi nhiều luồng cùng truy cập một cấu trúc dữ liệu, câu hỏi không chỉ là “kết quả có đúng không?” mà còn là “một luồng có thể phải chờ luồng khác bao lâu?”. Một stack được bảo vệ bằng mutex thường đơn giản và dễ kiểm chứng, nhưng luồng lấy khóa có thể bị chặn. Một stack lock-free dùng thao tác nguyên tử như compare-and-swap (CAS) để cho toàn hệ thống tiếp tục tiến triển dù một luồng bị tạm dừng. Một thuật toán wait-free đưa ra bảo đảm mạnh hơn: mỗi thao tác hoàn tất sau một số bước hữu hạn được chặn.

Ba thuật ngữ này mô tả **bảo đảm tiến triển** (*progress guarantees*). Chúng không tự nói thuật toán có đúng thứ tự hay không, có công bằng giữa các luồng hay không, hoặc có chạy nhanh hơn trong mọi workload hay không. Một thuật toán cần đồng thời có hợp đồng dữ liệu đúng, quy tắc đồng bộ phù hợp và bảo đảm tiến triển đáp ứng ứng dụng.

Mô tả học phần: Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán. Bài này xem cách các cấu trúc ấy được chia sẻ giữa nhiều luồng, phân biệt blocking, lock-free và wait-free, rồi chọn cơ chế phù hợp với yêu cầu thực tế.

## 1. Truy cập đồng thời và bảo đảm tiến triển

Một cấu trúc dữ liệu đồng thời (*concurrent data structure*) cho phép nhiều luồng gọi các thao tác trên cùng trạng thái trong những khoảng thời gian chồng lấn. Ví dụ:

- Nhiều worker cùng push/pop một stack dùng chung.
- Nhiều request cùng đọc và cập nhật bảng băm.
- Một producer thêm phần tử vào queue trong khi consumer lấy phần tử.
- Nhiều luồng cập nhật cây chỉ mục hoặc đồ thị trong bộ nhớ.

Một triển khai phải xử lý ít nhất hai vấn đề riêng:

1. **Tính đúng đắn:** các thao tác đồng thời phải tuân theo hợp đồng dữ liệu, chẳng hạn không mất phần tử và không trả cùng một phần tử hai lần.
2. **Tiến triển:** khi có luồng muốn thực hiện thao tác, hệ thống có tiếp tục hoàn tất thao tác hay một luồng có thể phải chờ vô hạn?

Bảo đảm tiến triển trả lời vấn đề thứ hai.

### 1.1. Bước thực thi và thời gian thực

Các định nghĩa lock-free và wait-free thường nói về số bước thực thi của luồng, không phải thời gian đồng hồ treo tường. Một luồng có thể bị hệ điều hành không lập lịch trong một khoảng dài; thuật toán không thể buộc CPU chạy luồng đó.

Vì vậy, “hoàn tất trong số bước hữu hạn” có nghĩa là khi luồng tiếp tục được chạy và thực hiện các bước của thuật toán, nó không cần chờ vô hạn vào tiến triển của một luồng khác. Độ trễ thực tế vẫn chịu ảnh hưởng của scheduler, cache, page fault, cấp phát bộ nhớ và hệ thống I/O.

### 1.2. Blocking và non-blocking

- **Blocking:** một thao tác có thể bị treo hoặc ngủ chờ cho tới khi khóa/tài nguyên sẵn sàng.
- **Non-blocking:** tiến triển của thuật toán không phụ thuộc vào việc một luồng cụ thể phải nhả khóa để luồng khác tiếp tục. Lock-free và wait-free là hai bảo đảm non-blocking thường gặp.

Một API tên `try_pop` chưa chắc là non-blocking: nếu nó phải lấy mutex và chờ mutex, thao tác vẫn có thể bị blocking. Tên hàm chỉ mô tả việc có chờ phần tử hay không; cần xem cả cơ chế đồng bộ bên trong.

## 2. Blocking: dùng khóa để bảo vệ vùng tới hạn

Blocking là cách tổ chức đồng thời quen thuộc. Trước khi đọc hoặc sửa trạng thái dùng chung, luồng lấy khóa (*lock*). Khi giữ khóa, luồng có quyền thực hiện vùng tới hạn (*critical section*). Sau khi hoàn tất, nó nhả khóa để luồng khác có thể tiếp tục.

### 2.1. Ví dụ stack dùng mutex

Stack có hai thao tác cơ bản:

- `push(x)`: đặt x lên đỉnh stack.
- `pop()`: lấy phần tử ở đỉnh nếu stack không rỗng.

Một triển khai đơn giản có thể khóa toàn bộ thao tác:

```cpp
#include <memory>
#include <mutex>
#include <optional>
#include <utility>

template <class T>
class BlockingStack {
    struct Node {
        T value;
        std::unique_ptr<Node> next;

        explicit Node(T item) : value(std::move(item)) {}
    };

    std::mutex mutex_;
    std::unique_ptr<Node> head_;

public:
    void push(T value) {
        auto node = std::make_unique<Node>(std::move(value));

        std::lock_guard<std::mutex> guard(mutex_);
        node->next = std::move(head_);
        head_ = std::move(node);
    }

    std::optional<T> pop() {
        std::lock_guard<std::mutex> guard(mutex_);

        if (!head_) {
            return std::nullopt;
        }

        T result = std::move(head_->value);
        head_ = std::move(head_->next);
        return result;
    }
};
```

`std::lock_guard` giữ mutex trong phạm vi khối lệnh và tự nhả khóa khi rời phạm vi, kể cả khi có exception. Chỉ một luồng được sửa `head_` tại một thời điểm, nên các thao tác push/pop không đan xen làm hỏng liên kết node.

Đây là ví dụ C++17 trở lên vì dùng `std::optional`. Nó minh họa đồng bộ bằng mutex, không nhằm thay thế thư viện stack đã được kiểm thử.

### 2.2. Vì sao blocking có thể bị dừng?

Giả sử luồng A lấy mutex rồi bị tạm dừng trước khi nhả khóa. Luồng B muốn push hoặc pop phải đợi A. Nếu A bị treo vô thời hạn, B không thể tiếp tục dù CPU vẫn đang chạy các luồng khác.

Một số tình huống thường gặp:

- **Deadlock:** hai hoặc nhiều luồng giữ khóa và chờ khóa của nhau.
- **Priority inversion:** luồng ưu tiên cao phải chờ khóa do luồng ưu tiên thấp giữ.
- **Lock convoy:** nhiều luồng nối hàng chờ cùng một khóa; khi khóa được nhả, chúng tranh nhau và tiếp tục tạo hàng chờ.
- **Owner bị dừng:** luồng giữ khóa bị pause, bị lỗi hoặc không được lập lịch.

Mutex có thể được triển khai rất hiệu quả khi tranh chấp thấp. Hệ điều hành có thể cho luồng ngủ thay vì quay vòng tiêu tốn CPU. Vì vậy blocking không đồng nghĩa với chậm; nó chỉ có nghĩa tiến triển của luồng chờ phụ thuộc vào việc khóa được giải phóng.

### 2.3. Ưu và nhược điểm

**Ưu điểm**

- Mô hình dễ hiểu: một vùng tới hạn chỉ có một luồng thực hiện.
- Dễ bảo vệ nhiều trường dữ liệu cần thay đổi cùng nhau.
- Dễ kết hợp với condition variable để chờ điều kiện.
- Thường dễ kiểm thử và bảo trì hơn thuật toán non-blocking phức tạp.

**Nhược điểm**

- Một luồng giữ khóa lâu có thể chặn các luồng khác.
- Có nguy cơ deadlock và priority inversion.
- Khóa lớn có thể làm giảm khả năng song song.
- Khó đáp ứng hệ thống yêu cầu một thao tác không bị phụ thuộc vào owner của khóa.

## 3. Lock-free: toàn hệ thống luôn có tiến triển

Một thuật toán **lock-free** bảo đảm tiến triển ở cấp toàn hệ thống. Nếu nhiều luồng liên tục thực hiện thao tác và có đủ bước CPU để chạy, hệ thống sẽ tiếp tục hoàn tất thao tác: một luồng có thể thất bại và thử lại, nhưng sự tranh chấp không thể khiến tất cả thao tác đứng yên vô hạn.

Điểm cần phân biệt:

- Lock-free **không bảo đảm từng luồng** đều hoàn tất thao tác của chính nó.
- Một luồng có thể liên tục thua cuộc đua CAS và phải thử lại.
- Một luồng bị tạm dừng không giữ khóa khiến mọi luồng khác phải chờ.
- Tiến triển toàn hệ thống không đồng nghĩa với công bằng (*fairness*).

### 3.1. CAS là gì?

Compare-and-swap (CAS) là thao tác nguyên tử có dạng khái niệm:

`CAS(location, expected, desired)`

Nó đọc giá trị tại `location`. Nếu giá trị hiện tại bằng `expected`, CAS thay bằng `desired` và báo thành công. Nếu không bằng, nó giữ nguyên giá trị và báo thất bại.

Việc so sánh và cập nhật diễn ra như một thao tác nguyên tử đối với các luồng khác. CAS thường là nền tảng để cập nhật một con trỏ hoặc một trạng thái dùng chung mà không cần mutex.

### 3.2. Ví dụ: Treiber stack dùng CAS

Treiber stack là stack lock-free cổ điển. Stack có một con trỏ nguyên tử `head`. Mỗi node có `value` và `next`.

**Push:**

```text
push(value):
    node = allocate_node(value)

    repeat:
        old_head = atomic_load(head)
        node.next = old_head
    until CAS(head, old_head, node)

    return
```

**Pop:**

```text
pop():
    repeat:
        old_head = atomic_load(head)

        if old_head == null:
            return EMPTY

        next_node = old_head.next
    until CAS(head, old_head, next_node)

    value = old_head.value
    retire(old_head)
    return value
```

Mỗi luồng chuẩn bị thay đổi head dựa trên giá trị nó đã đọc. Nếu một luồng khác thay head trước, CAS thất bại và luồng hiện tại đọc lại rồi thử lại. Nếu CAS thành công, thay đổi head có hiệu lực nguyên tử.

Pseudocode mô tả ý tưởng thuật toán, chưa phải mã an toàn bộ nhớ hoàn chỉnh. Trước khi đọc `old_head.next`, cài đặt thực tế cần bảo vệ `old_head` bằng hazard pointer hoặc cơ chế lifetime tương đương, rồi xác minh head vẫn là node đã bảo vệ. Nếu node có thể bị thu hồi giữa lúc đọc con trỏ và lúc dereference, chương trình có thể use-after-free. Cài đặt cũng phải xác định memory ordering và chiến lược thu hồi node; không thể lấy pseudocode này rồi giải phóng node ngay lập tức.

### 3.3. Điểm tuyến tính hóa

Một cấu trúc dữ liệu đồng thời thường cần tính **linearizability** (*tính tuyến tính hóa*): mỗi thao tác có thể được xem như xảy ra tại một thời điểm duy nhất nằm giữa lúc gọi và lúc trả về, sao cho thứ tự quan sát được phù hợp với một lịch tuần tự hợp lệ.

Trong Treiber stack, CAS thành công cập nhật `head` là điểm tuyến tính hóa của push hoặc pop. Với pop thấy `head == null`, lần đọc nguyên tử xác nhận stack rỗng đóng vai trò điểm tuyến tính hóa cho kết quả rỗng.

Linearizability và lock-free là hai thuộc tính khác nhau:

- Linearizability nói về tính đúng đắn và thứ tự quan sát.
- Lock-free nói về bảo đảm tiến triển của toàn hệ thống.

Một thuật toán có thể có bảo đảm tiến triển nhưng vẫn sai về thứ tự dữ liệu; cũng có thể tuyến tính hóa đúng nhưng dùng mutex và có blocking.

## 4. Các rủi ro khi viết lock-free

Dùng CAS không tự động tạo ra một cấu trúc dữ liệu đúng, an toàn và lock-free. Một số lỗi tinh vi xuất hiện khi nhiều luồng cùng thay đổi con trỏ.

### 4.1. ABA problem

Giả sử luồng A đọc `head = P` rồi bị tạm dừng. Trong lúc đó:

1. Luồng B pop node P.
2. Luồng B pop node tiếp theo Q.
3. Một node khác được cấp phát lại đúng địa chỉ P, hoặc stack được cập nhật để head trở lại cùng giá trị con trỏ P.
4. Luồng A tiếp tục và CAS thấy head vẫn bằng P nên tưởng trạng thái chưa thay đổi.

Giá trị con trỏ đã trở lại A, nhưng cấu trúc ở giữa đã thay đổi. CAS chỉ so giá trị hiện tại với expected; nó không biết lịch sử đã xảy ra.

Đây là ABA: trạng thái có dạng A → B → A. Một số cách xử lý:

- Dùng con trỏ có gắn version/tag tăng theo mỗi lần cập nhật.
- Dùng hazard pointer để ngăn node đang được đọc bị thu hồi/tái sử dụng.
- Dùng epoch-based reclamation hoặc read-copy-update (RCU) phù hợp với workload.
- Thiết kế cấu trúc và vòng đời node để không tái sử dụng địa chỉ trong khoảng nguy hiểm.

Tagged pointer cần đủ bit version và xử lý wraparound; hazard pointer chủ yếu bảo vệ lifetime/reuse và không thay thế mọi phân tích ABA trong mọi cấu trúc.

### 4.2. Thu hồi bộ nhớ an toàn

Trong pop, sau khi CAS thành công, node cũ không còn là head. Tuy nhiên, một luồng khác có thể đã đọc con trỏ tới node đó và vẫn đang truy cập `next`. Nếu pop lập tức gọi `delete` node, luồng kia có thể đọc vùng nhớ đã được giải phóng (*use-after-free*).

Các kỹ thuật phổ biến:

- **Hazard pointers:** luồng công bố node mà nó đang truy cập; node chỉ được thu hồi khi không còn hazard nào trỏ tới nó.
- **Epoch-based reclamation:** trì hoãn giải phóng cho tới khi mọi luồng đã rời epoch có thể tham chiếu node.
- **RCU:** reader truy cập theo quy tắc read-side critical section; writer trì hoãn thu hồi tới grace period.

Mỗi kỹ thuật có chi phí và điều kiện sử dụng riêng. Quản lý bộ nhớ là một phần của thuật toán lock-free, không phải chi tiết có thể bỏ qua.

### 4.3. CAS retry và starvation

Một luồng có thể đọc head, chuẩn bị node, rồi bị luồng khác thay head trước khi CAS. Nó phải thử lại. Nếu liên tục thua, một luồng khác vẫn có thể thành công và hệ thống vẫn lock-free, nhưng luồng thua có thể không bao giờ hoàn tất.

Do đó:

- Lock-free bảo đảm hệ thống tiếp tục có thao tác hoàn tất.
- Lock-free không bảo đảm mỗi luồng có thời gian chờ hữu hạn.
- Lock-free không đảm bảo fairness hoặc latency tail thấp.

### 4.4. Những thao tác phụ cũng phải phù hợp

Nếu push dùng CAS nhưng gọi allocator có thể chặn, hoặc gọi callback tùy ý có thể lấy mutex, toàn bộ thao tác public không còn chắc chắn lock-free. Cần xem toàn bộ đường thực thi:

- Cấp phát node và thu hồi bộ nhớ.
- Atomic primitive có thật sự lock-free trên nền tảng không.
- Logging, tracing, callback và exception path.
- Khởi tạo lazy hoặc runtime helper.
- Các thao tác trên payload.

Trong C++, `std::atomic<T>` không phải lúc nào cũng lock-free trên mọi nền tảng và mọi kiểu T. Có thể kiểm tra `is_lock_free()` hoặc `is_always_lock_free` khi hợp đồng triển khai yêu cầu. Những kiểm tra này cho biết thuộc tính lock-free, không tự chứng minh atomic operation có cận bước wait-free. Tên API hoặc sự hiện diện của CAS trong source chưa đủ chứng minh toàn bộ thao tác lock-free hay wait-free.

## 5. Wait-free: mỗi thao tác có giới hạn bước

Một thuật toán **wait-free** bảo đảm mạnh hơn lock-free: mỗi thao tác của mỗi luồng hoàn tất sau một số bước hữu hạn được chặn. Giới hạn có thể phụ thuộc số luồng, kích thước cấu trúc hoặc tham số đầu vào, nhưng không phụ thuộc việc một luồng khác có nhả khóa hay thành công trước hay không.

Nói cách khác:

- Lock-free: trong cuộc tranh chấp, ít nhất một thao tác của hệ thống tiếp tục hoàn tất.
- Wait-free: mỗi thao tác được gọi đều có cận trên số bước riêng của nó.

Wait-free không có nghĩa thời gian đồng hồ luôn bị chặn nếu scheduler không chạy luồng. Nó là bảo đảm theo số bước thuật toán khi luồng được cấp CPU.

### 5.1. Ví dụ: bounded SPSC ring queue

Một ví dụ dễ hiểu là queue vòng có dung lượng cố định, một producer và một consumer (*single-producer single-consumer*, SPSC). Queue không cấp phát node khi push/pop. Producer chỉ ghi vào slot còn trống; consumer chỉ đọc slot đã được công bố.

Ta dùng hai bộ đếm nguyên tử tăng đơn điệu:

- `tail`: vị trí tiếp theo producer sẽ ghi.
- `head`: vị trí tiếp theo consumer sẽ đọc.
- `capacity`: số slot cố định trong buffer.

Pseudocode với quy tắc memory ordering:

```text
try_push(item):                 # chỉ một producer gọi
    t = tail.load(relaxed)
    h = head.load(acquire)

    if t - h == capacity:
        return FULL

    buffer[t % capacity] = item
    tail.store(t + 1, release)
    return SUCCESS


try_pop():                      # chỉ một consumer gọi
    h = head.load(relaxed)
    t = tail.load(acquire)

    if h == t:
        return EMPTY

    item = buffer[h % capacity]
    head.store(h + 1, release)
    return item
```

`release` khi công bố `tail` bảo đảm thao tác ghi slot xảy ra trước khi consumer thấy tail mới qua `acquire`. Tương tự, consumer công bố `head` bằng release; producer đọc head bằng acquire trước khi tái sử dụng slot vừa được giải phóng.

### 5.2. Vì sao ví dụ có thể wait-free?

Mỗi lần `try_push` hoặc `try_pop` thực hiện một số cố định thao tác load/store nguyên tử, kiểm tra điều kiện và truy cập một slot. Không có vòng lặp retry, không đợi thread khác nhả khóa, không cấp phát node. Vì thế số bước của mỗi lần gọi bị chặn.

Nhưng bảo đảm này có các điều kiện rõ ràng:

- Chỉ có đúng một producer và một consumer.
- Buffer có dung lượng cố định và được cấp phát trước.
- Atomic load/store dùng trong cài đặt thật có bảo đảm số bước hữu hạn trên nền tảng mục tiêu; chỉ biết chúng lock-free là chưa đủ để suy ra wait-free.
- Thao tác copy/move payload không gọi code có thể block hoặc chạy không giới hạn.
- Bộ đếm dùng kiểu unsigned đủ rộng; capacity nhỏ hơn một nửa miền giá trị của bộ đếm để phép trừ modulo vẫn phân biệt được số phần tử đang chờ khi counter wraparound.
- `try_push` trả `FULL` khi queue đầy; `try_pop` trả `EMPTY` khi queue rỗng.

Đây là wait-free cho thao tác thử có kết quả thành công hoặc thất bại. Nếu đổi `try_push` thành `push` lặp liên tục cho tới khi có chỗ trống, vòng lặp có thể chạy mãi khi consumer không lấy phần tử; API blocking đó không còn wait-free.

### 5.3. Wait-free có luôn nhanh hơn không?

Không. Để đảm bảo mọi luồng hoàn tất trong một cận bước, thuật toán wait-free thường cần thêm metadata, thao tác nguyên tử, bộ nhớ dự phòng hoặc phối hợp giữa các luồng. Chi phí mỗi thao tác có thể cao hơn một thuật toán lock-free đơn giản.

Wait-free có giá trị khi ứng dụng cần giới hạn số bước của từng thao tác, chẳng hạn hệ thống thời gian thực, luồng điều khiển có deadline nghiêm ngặt hoặc thành phần không thể chấp nhận starvation. Với nhiều ứng dụng thông thường, lock-free hoặc mutex có thể đơn giản và nhanh hơn.

## 6. So sánh ba bảo đảm

| Tiêu chí | Blocking | Lock-free | Wait-free |
|---|---|---|---|
| Cơ chế thường gặp | Mutex, lock, condition variable | CAS, atomic read-modify-write | Thuật toán non-blocking có cận bước từng thao tác |
| Bảo đảm tiến triển | Có thể chờ khóa/tài nguyên | Toàn hệ thống tiếp tục hoàn tất thao tác | Mỗi thao tác hoàn tất trong số bước bị chặn |
| Một luồng bị tạm dừng | Có thể chặn mọi luồng chờ khóa đó | Không giữ khóa bắt buộc để luồng khác tiến triển | Không làm mất cận bước của thao tác khác |
| Starvation từng luồng | Có thể | Có thể | Không, xét số bước thuật toán của thao tác được chạy |
| Worst-case một thao tác | Có thể không bị chặn trên | Một luồng có thể retry vô hạn | Có cận bước hữu hạn |
| Độ phức tạp triển khai | Thường thấp hơn | Cao, cần xử lý CAS/reclamation | Thường cao nhất |
| Ví dụ | Stack bảo vệ bằng mutex | Treiber stack | Bounded SPSC queue với thao tác try |
| Dùng khi | Cần đơn giản, vùng tới hạn rõ | Tránh phụ thuộc vào owner khóa | Cần bảo đảm từng thao tác tiến triển |

Có thể ghi nhớ thứ tự sức mạnh của các bảo đảm non-blocking:

```text
Wait-free
    |
    v
Lock-free
    |
    v
Obstruction-free
```

Wait-free kéo theo lock-free theo định nghĩa tiến triển chuẩn; lock-free mạnh hơn obstruction-free. Blocking không nằm trong chuỗi bảo đảm non-blocking này. Một mutex có thể công bằng hoặc có timeout, nhưng các thuộc tính đó là hợp đồng khác.

## 7. Linearizability, memory ordering và tính đúng đắn

Bảo đảm tiến triển chưa đủ để chứng minh cấu trúc dữ liệu đúng. Một triển khai concurrent cần chỉ ra thao tác được quan sát như thế nào và dữ liệu được công bố giữa các luồng ra sao.

### 7.1. Linearizability là thuộc tính riêng

Một queue có thể lock-free nhưng trả phần tử sai thứ tự FIFO nếu thuật toán cập nhật head/tail sai. Ngược lại, một queue dùng mutex có thể tuyến tính hóa hoàn toàn đúng nhưng blocking.

Khi thiết kế, hãy xác định điểm tuyến tính hóa của mỗi thao tác:

- Push: thời điểm phần tử trở thành một phần của cấu trúc.
- Pop: thời điểm phần tử được loại khỏi cấu trúc.
- Empty/full: thời điểm trạng thái được xác nhận.
- Update map: thời điểm cặp key/value mới có hiệu lực.

Với lock-based structure, vùng tới hạn thường tạo ra thứ tự tuần tự giữa các thao tác. Với lock-free structure, điểm tuyến tính hóa thường là một atomic CAS hoặc atomic store/load được xác định trong chứng minh.

### 7.2. Memory ordering

Atomic operation không chỉ quyết định thao tác có nguyên tử hay không; nó còn quy định cách các lần đọc/ghi khác được sắp thứ tự và nhìn thấy giữa các luồng.

Các khái niệm thường gặp:

- `relaxed`: bảo đảm tính nguyên tử của chính atomic object, không tự tạo quan hệ đồng bộ với dữ liệu khác.
- `release`: công bố các thao tác trước nó cho reader đồng bộ phù hợp.
- `acquire`: khi đọc thấy giá trị được công bố bằng release, các thao tác trước release trở nên nhìn thấy sau acquire.
- `seq_cst`: cung cấp thứ tự nhất quán tuần tự toàn cục cho các thao tác seq_cst, thường dễ suy luận hơn nhưng có thể có chi phí.

Chọn memory order yếu hơn mức cần thiết có thể tạo data race hoặc đọc dữ liệu chưa được công bố. Chọn seq_cst cho mọi thứ có thể đơn giản hóa suy luận nhưng chưa chắc tối ưu. Cần bắt đầu từ mô hình đúng, sau đó tối ưu có chứng minh.

### 7.3. Atomic không đồng nghĩa với lock-free

Một thao tác atomic đảm bảo không có trạng thái đọc/ghi dở dang theo hợp đồng atomic. Nhưng implementation của atomic có thể dùng khóa nội bộ nếu phần cứng không hỗ trợ kiểu thao tác đó lock-free.

Do đó:

- Atomic là thuộc tính của thao tác truy cập.
- Lock-free là bảo đảm tiến triển của thuật toán/cài đặt.
- Linearizable là bảo đảm về lịch sử thao tác được quan sát.

Ba khái niệm liên quan nhưng không thể thay thế cho nhau.

## 8. Các mức tiến triển bổ sung

Ngoài ba thuật ngữ chính, một số tài liệu mô tả **obstruction-free**:

Một thuật toán obstruction-free bảo đảm một thao tác hoàn tất nếu luồng đó chạy một mình đủ lâu mà không bị các luồng khác can thiệp. Nếu nhiều luồng liên tục tranh chấp, obstruction-free không nhất thiết bảo đảm toàn hệ thống vẫn tiến triển như lock-free.

Khái niệm này giúp phân biệt:

- Một luồng có thể hoàn tất khi không bị tranh chấp.
- Toàn hệ thống chắc chắn có thao tác hoàn tất dù có tranh chấp.
- Mỗi thao tác có cận bước riêng bất kể tranh chấp.

Đó là các mức bảo đảm khác nhau, không phải ba cách gọi cho cùng một điều.

## 9. Chọn cơ chế theo workload

Không nên chọn lock-free chỉ vì nó nghe có vẻ tiên tiến. Hãy xuất phát từ yêu cầu tiến triển và đặc tính workload.

### 9.1. Khi mutex là lựa chọn tốt

Dùng blocking/mutex khi:

- Vùng tới hạn ngắn và tranh chấp thấp.
- Nhiều trường cần cập nhật cùng nhau.
- Đội phát triển ưu tiên code dễ kiểm chứng.
- Có thể chấp nhận luồng chờ khóa.
- Cần phối hợp với condition variable hoặc thao tác có thể block.

Một mutex tốt thường có fast path rất rẻ khi không tranh chấp; nó cũng tránh vòng lặp CAS liên tục đốt CPU khi contention cao.

### 9.2. Khi lock-free có ích

Cân nhắc lock-free khi:

- Một luồng bị dừng không nên giữ khóa chặn các luồng khác.
- Cần tiến triển toàn hệ thống dưới tranh chấp.
- Thao tác có thể diễn tả bằng một số atomic update rõ ràng.
- Có chiến lược an toàn cho ABA và memory reclamation.
- Có thể kiểm tra atomic primitive và allocator trên nền tảng đích.

Lock-free đặc biệt hữu ích trong queue, stack, free list và một số bảng băm concurrent, nhưng mỗi cấu trúc cần chứng minh riêng.

### 9.3. Khi wait-free đáng đầu tư

Cân nhắc wait-free khi:

- Mỗi thao tác cần cận số bước rõ ràng.
- Starvation của một luồng là không chấp nhận được.
- Hệ thống có deadline hoặc yêu cầu latency tail nghiêm ngặt.
- Kích thước và số luồng có giới hạn đủ rõ để thiết kế thuật toán.
- Có thể chấp nhận chi phí metadata, bộ nhớ và độ phức tạp cao hơn.

Một queue SPSC vòng có dung lượng cố định là trường hợp thuận lợi vì chỉ có một writer cho mỗi bộ đếm. Mở rộng sang MPMC (*multi-producer multi-consumer*) cần thuật toán khác; không thể chỉ bỏ giới hạn số luồng khỏi ví dụ SPSC.

## 10. Kiểm thử và đánh giá

Thuật toán concurrent khó kiểm thử hơn code tuần tự vì lỗi có thể chỉ xuất hiện ở một lịch chạy hiếm.

### 10.1. Kiểm tra tính đúng đắn

- Kiểm tra bất biến cấu trúc sau nhiều thao tác.
- So sánh kết quả với mô hình tuần tự tham chiếu.
- Ghi nhận lịch sử invocation/response để kiểm tra linearizability khi cần.
- Kiểm tra các trường hợp rỗng, đầy, duplicate, wraparound và lỗi cấp phát.
- Dùng stress test với nhiều số luồng và nhiều lịch xen kẽ.

### 10.2. Kiểm tra tiến triển

- Tạm dừng một luồng ngay sau khi nó đọc trạng thái dùng chung.
- Kiểm tra các luồng khác có tiếp tục hoàn tất thao tác không.
- Với lock-free, đo số lần CAS retry và kiểm tra có luồng nào bị starvation kéo dài.
- Với wait-free, kiểm tra cận bước của từng thao tác theo giả định thuật toán.
- Xác minh allocator, atomic primitive và cơ chế thu hồi bộ nhớ không đưa blocking trở lại.

Stress test không chứng minh được wait-free hay lock-free. Bảo đảm tiến triển cần lập luận thuật toán; test chỉ giúp phát hiện lỗi triển khai.

### 10.3. Benchmark đúng cách

Đo riêng:

- Throughput toàn hệ thống.
- Latency p50, p95, p99 và worst observed.
- Số lần retry CAS.
- Mức tranh chấp và phân bố công việc giữa các luồng.
- CPU time, context switch và memory footprint.
- Hiệu năng khi một luồng bị pause hoặc khi tải thay đổi.

Một lock-free stack có throughput cao trong benchmark cân bằng có thể vẫn để một luồng starvation. Wait-free có thể có latency thao tác ổn định hơn nhưng throughput thấp hơn do thêm phối hợp. Cần đánh giá đúng chỉ tiêu ứng dụng.

## 11. Những lỗi thường gặp

| Nhầm lẫn | Điều cần hiểu |
|---|---|
| Lock-free nghĩa là mọi luồng luôn tiến triển | Chỉ bảo đảm tiến triển toàn hệ thống; một luồng có thể starvation |
| Wait-free nghĩa là thao tác luôn tức thời | Chỉ có cận số bước; thời gian thực còn phụ thuộc scheduler và phần cứng |
| Có CAS là lock-free | Atomic primitive, allocator và mọi đường gọi phụ cũng phải đáp ứng tiến triển |
| Atomic đồng nghĩa với linearizable | Atomicity của một biến không chứng minh toàn cấu trúc đúng |
| Non-blocking nghĩa là không bao giờ retry | Lock-free thường dùng retry; wait-free mới có cận bước riêng |
| Không dùng mutex thì không có deadlock hay lỗi bộ nhớ | Có thể gặp ABA, use-after-free, livelock do thiết kế sai và memory-order bug |
| Mutex luôn chậm | Khi ít tranh chấp, mutex có thể nhanh và dễ bảo trì |
| SPSC queue dùng được cho nhiều producer | Mỗi producer/consumer bổ sung làm thay đổi quyền sở hữu index và thuật toán |
| Wait-free bảo đảm deadline wall-clock | Scheduler có thể không chạy luồng; guarantee nói về số bước thuật toán |
| Lock-free tự động công bằng | Không có bảo đảm fairness nếu không nêu rõ thêm |

## 12. Bài tập tự luyện và gợi ý

**Bài 1 — Blocking.** Một luồng giữ mutex rồi bị pause. Điều gì xảy ra với luồng khác cần cùng mutex?

*Gợi ý:* Chúng có thể phải chờ cho tới khi owner chạy lại và nhả khóa.

**Bài 2 — Lock-free.** Vì sao lock-free không bảo đảm mọi luồng hoàn tất?

*Gợi ý:* Một luồng có thể liên tục thua CAS; chỉ cần toàn hệ thống vẫn có thao tác hoàn tất.

**Bài 3 — Wait-free.** Khác biệt quan trọng nhất giữa lock-free và wait-free là gì?

*Gợi ý:* Wait-free có cận số bước cho từng thao tác; lock-free chỉ có bảo đảm tiến triển toàn hệ thống.

**Bài 4 — CAS.** CAS thành công khi nào?

*Gợi ý:* Khi giá trị hiện tại của location bằng expected; khi đó nó nguyên tử thay bằng desired.

**Bài 5 — Treiber push.** Vì sao node mới phải cập nhật next theo head vừa đọc trong mỗi lần thử?

*Gợi ý:* Head có thể đổi sau lần đọc trước; CAS thất bại thì cần dựng lại liên kết theo head mới.

**Bài 6 — Linearization point.** Trong Treiber push, thời điểm nào làm node mới trở thành head?

*Gợi ý:* CAS thành công cập nhật head.

**Bài 7 — ABA.** Tại sao con trỏ có thể bằng giá trị cũ nhưng cấu trúc đã thay đổi?

*Gợi ý:* Node có thể bị gỡ, thay đổi trạng thái rồi địa chỉ được tái sử dụng; CAS chỉ so giá trị hiện tại.

**Bài 8 — Memory reclamation.** Vì sao pop không thể luôn delete node ngay sau CAS?

*Gợi ý:* Luồng khác có thể vẫn đang đọc node đó; giải phóng sớm gây use-after-free.

**Bài 9 — Starvation.** Một thuật toán lock-free có thể để một luồng retry mãi trong khi luồng khác thành công không?

*Gợi ý:* Có; đó là lý do lock-free không đồng nghĩa wait-free hoặc fair.

**Bài 10 — SPSC.** Vì sao queue vòng ví dụ chỉ cho một producer và một consumer?

*Gợi ý:* Chỉ có một luồng ghi tail và một luồng ghi head; thêm writer sẽ tạo tranh chấp trên index và slot.

**Bài 11 — Wait-free try operation.** Vì sao `try_push` trả FULL có thể wait-free, nhưng `push` chờ đến khi có chỗ có thể không?

*Gợi ý:* `try_push` có số bước hữu hạn và trả kết quả; `push` có thể lặp vô hạn khi consumer không lấy dữ liệu.

**Bài 12 — Memory ordering.** Producer ghi slot rồi công bố tail bằng release. Consumer cần dùng acquire ở đâu?

*Gợi ý:* Khi đọc tail để thấy phần tử mới đã được công bố.

**Bài 13 — Atomic.** Một atomic type dùng khóa nội bộ có đủ để chứng minh thuật toán lock-free không?

*Gợi ý:* Không; cần kiểm tra triển khai atomic có thật sự lock-free trên nền tảng mục tiêu.

**Bài 14 — Linearizability.** Một thuật toán lock-free nhưng pop trả sai phần tử có được coi là cấu trúc dữ liệu đúng không?

*Gợi ý:* Không; progress guarantee không thay thế chứng minh tính đúng đắn/linearizability.

**Bài 15 — Chọn cơ chế.** Một queue có một producer, một consumer, capacity cố định và cần thao tác có cận bước. Hướng nào phù hợp để xem xét?

*Gợi ý:* Bounded SPSC ring queue với try_push/try_pop và atomic load/store đã xác minh lock-free.

**Bài 16 — Chọn cơ chế.** Một cấu trúc cập nhật nhiều trường cùng lúc, tranh chấp thấp và không có yêu cầu latency nghiêm ngặt. Vì sao mutex có thể là lựa chọn tốt?

*Gợi ý:* Nó bảo vệ invariant nhiều trường đơn giản, ít overhead khi không tranh chấp và dễ kiểm chứng.

---

**Điểm cần nắm:** Blocking cho phép luồng chờ khóa hoặc tài nguyên; mutex thường đơn giản nhưng owner bị dừng có thể chặn các luồng khác. Lock-free bảo đảm toàn hệ thống tiếp tục hoàn tất thao tác, nhưng một luồng riêng lẻ vẫn có thể starvation và CAS cần xử lý ABA cùng thu hồi bộ nhớ. Wait-free mạnh hơn: mỗi thao tác có cận số bước hữu hạn, như try operation trên bounded SPSC queue với các giả định rõ ràng. Linearizability, memory ordering và progress guarantee là các vấn đề riêng cần được chứng minh. Hãy chọn cơ chế dựa trên yêu cầu tiến triển, workload, fairness, latency, quản lý bộ nhớ và độ phức tạp bảo trì.

# Truy cập đồng thời

## Cấu trúc an toàn luồng và các thao tác có thể xen kẽ

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES (Cấu trúc dữ liệu)**, ta học cách tổ chức dữ liệu bằng mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Mỗi cấu trúc duy trì những bất biến riêng để các thao tác như tìm kiếm, thêm, xóa và duyệt cho kết quả đúng. Khi nhiều luồng cùng truy cập một cấu trúc, các thao tác có thể xen kẽ theo nhiều thứ tự khác nhau. Một thao tác đúng khi chạy riêng lẻ chưa chắc còn đúng khi chạy đồng thời.

**Cấu trúc dữ liệu an toàn luồng** (thread-safe data structure) cho phép nhiều luồng sử dụng đồng thời theo hợp đồng đã xác định mà vẫn giữ được tính đúng đắn. Để thiết kế cấu trúc như vậy, cần hiểu thao tác nào có thể xen kẽ, trạng thái nào được chia sẻ, bất biến nào phải được bảo vệ và thời điểm một thao tác được xem là có hiệu lực.

## 1. Vì sao xen kẽ làm thay đổi kết quả?

Một luồng thực thi các lệnh theo thứ tự của nó, nhưng bộ lập lịch có thể chuyển CPU giữa các luồng ở nhiều thời điểm. Các lệnh của hai luồng vì thế có thể đan xen. Một dòng lệnh trong mã nguồn cũng có thể được biên dịch thành nhiều lệnh máy.

Xét biến đếm dùng chung ban đầu bằng `0`. Hai luồng cùng thực hiện `count = count + 1`:

| Bước | Luồng A | Luồng B | Giá trị trong bộ nhớ |
|---:|---|---|---:|
| 1 | Đọc `count` được `0` | | 0 |
| 2 | | Đọc `count` được `0` | 0 |
| 3 | Tính `0 + 1`, chuẩn bị ghi `1` | | 0 |
| 4 | | Tính `0 + 1`, chuẩn bị ghi `1` | 0 |
| 5 | Ghi `1` | | 1 |
| 6 | | Ghi `1` | 1 |

Kết quả cuối là `1`, trong khi nếu hai phép tăng được thực hiện lần lượt thì kết quả phải là `2`. Đây là **lost update** (mất cập nhật). Nguyên nhân là phép đọc, tính toán và ghi không tạo thành một thao tác nguyên tử duy nhất.

Trong ví dụ này, phép tăng là thao tác đọc-sửa-ghi (read-modify-write). Chỉ bảo đảm từng lần đọc và ghi riêng lẻ không đủ để bảo vệ cả phép tăng. Một thao tác ở mức API có thể bao gồm nhiều bước máy và cần cơ chế đồng bộ để người khác không chen vào giữa các bước làm thay đổi kết quả.

### 1.1. Data race và race condition

Hai khái niệm thường bị nhầm lẫn:

- **Data race** là xung đột giữa các thao tác trên cùng một vị trí bộ nhớ: có ít nhất hai thao tác có thể xảy ra đồng thời, ít nhất một thao tác ghi không nguyên tử, và không có quan hệ *happens-before* sắp thứ tự chúng. Trong C++, data race gây hành vi không xác định (undefined behavior).
- **Race condition** là lỗi logic mà kết quả phụ thuộc vào thứ tự hoặc thời điểm các thao tác xảy ra. Race condition có thể tồn tại ngay cả khi từng biến được truy cập nguyên tử và không có data race ở cấp ngôn ngữ.

Ví dụ kiểm tra rồi mới hành động: một luồng kiểm tra `queue.empty()` và sau đó gọi `pop()`. Nếu luồng khác lấy phần tử cuối cùng sau bước kiểm tra, luồng đầu có thể gọi `pop()` trên hàng đợi rỗng. Mỗi thao tác riêng lẻ có thể được bảo vệ, nhưng chuỗi “kiểm tra rồi lấy” vẫn không an toàn nếu không được thực hiện như một đơn vị đồng bộ.

## 2. Bất biến và hợp đồng của cấu trúc an toàn luồng

Bất biến là điều kiện phải đúng đối với trạng thái hợp lệ của cấu trúc dữ liệu. Một vài ví dụ:

- **Stack:** các phần tử được thêm và lấy theo nguyên tắc vào sau, ra trước (LIFO); thao tác `pop` không được lấy phần tử khi stack rỗng.
- **Queue:** thứ tự lấy phần tử tuân theo thứ tự thêm vào (FIFO); chỉ số đầu và cuối phải nhất quán với số phần tử.
- **Danh sách liên kết:** các liên kết `next` và `prev` phải trỏ đến nút hợp lệ; nút đầu, nút cuối và kích thước phải đồng bộ.
- **Bảng băm:** khóa phải nằm trong bucket phù hợp với hàm băm; số phần tử và trạng thái bucket phải phản ánh cùng một phiên bản bảng.
- **Cây tìm kiếm:** quan hệ thứ tự giữa nút cha và các cây con phải được duy trì; cây cân bằng phải cập nhật chiều cao hoặc hệ số cân bằng đúng sau khi xoay.
- **Heap:** mỗi nút cha phải thỏa quan hệ ưu tiên với các nút con; vị trí phần tử và chỉ số phải được cập nhật đồng bộ.

Khi một thao tác thay đổi nhiều trường, những trường đó thường tạo thành một bất biến chung. Nếu một luồng quan sát trạng thái giữa chừng, nó có thể thấy cấu trúc ở trạng thái không hợp lệ. Cơ chế đồng bộ phải ngăn việc quan sát hoặc sửa đổi không an toàn trong khoảng chuyển trạng thái đó.

Một API an toàn luồng cần mô tả rõ:

1. Những phương thức nào được gọi đồng thời?
2. Nhiều luồng có thể cùng đọc hay cùng sửa đổi không?
3. Thao tác nào được bảo đảm nguyên tử ở mức API?
4. Khi cấu trúc rỗng, đầy hoặc bị đóng, phương thức trả về gì hay chờ như thế nào?
5. Iterator, con trỏ hoặc tham chiếu trả ra có còn hợp lệ khi luồng khác cập nhật không?

Không nên suy luận rằng toàn bộ một cấu trúc là an toàn chỉ vì một phương thức đơn lẻ dùng atomic hoặc mutex. Hợp đồng cần bao phủ các tổ hợp thao tác mà người gọi thực sự sử dụng.

## 3. Nguyên tử, tính hiển thị và thứ tự bộ nhớ

### 3.1. Tính nguyên tử (atomicity)

Một thao tác nguyên tử được quan sát như một đơn vị không bị chia cắt bởi các thao tác cạnh tranh theo hợp đồng của nó. Ví dụ, bộ đếm nguyên tử có thể tăng mà không làm mất cập nhật:

```cpp
#include <atomic>

std::atomic<int> count{0};

void worker() {
    count.fetch_add(1, std::memory_order_relaxed);
}
```

`fetch_add` thực hiện phép tăng như một thao tác nguyên tử. `memory_order_relaxed` vẫn bảo đảm các lần cập nhật lên chính biến `count` là nguyên tử và có một thứ tự nhất quán riêng cho biến đó. Nó không tạo ra quan hệ đồng bộ để công bố các dữ liệu khác.

Nếu bộ đếm chỉ dùng để thống kê số lần thực hiện và không điều khiển việc đọc/ghi dữ liệu khác, relaxed ordering có thể đủ. Nếu một luồng dùng biến nguyên tử để báo rằng dữ liệu khác đã sẵn sàng, cần chọn cơ chế đồng bộ và thứ tự bộ nhớ phù hợp; chỉ tăng hoặc ghi biến nguyên tử không tự động làm mọi dữ liệu liên quan an toàn.

### 3.2. Tính hiển thị (visibility)

Một luồng ghi dữ liệu và luồng khác đọc dữ liệu đó cần có quan hệ đồng bộ phù hợp để bảo đảm luồng đọc nhìn thấy dữ liệu đã công bố theo mô hình bộ nhớ của ngôn ngữ. Mutex thường cung cấp quan hệ này: thao tác mở khóa (unlock) và lần khóa thành công tiếp theo (lock) trên cùng mutex tạo ra quan hệ *happens-before* đối với các thao tác được bảo vệ.

Từ đó, mutex vừa ngăn nhiều luồng cùng sửa vùng trạng thái trong vùng tới hạn, vừa giúp các luồng nhìn thấy cập nhật theo thứ tự được bảo đảm. Không nên cố thay mutex bằng một cờ boolean thông thường; cờ đó có thể không nguyên tử và không tạo ra quan hệ hiển thị cần thiết.

### 3.3. Tính tuần tự hóa và linearizability

Một lịch thực thi đồng thời được xem là **linearizable** nếu có thể coi mỗi thao tác hoàn tất như đã xảy ra tại một thời điểm duy nhất nằm giữa lúc thao tác bắt đầu và lúc nó trả kết quả, đồng thời giữ nguyên thứ tự thời gian của các thao tác không chồng lấp.

Thời điểm trừu tượng đó gọi là **điểm tuyến tính hóa** (linearization point). Ví dụ, với một queue được bảo vệ bằng một mutex, thao tác `push` có thể được xem là có hiệu lực khi phần tử được thêm vào queue bên trong vùng khóa; `pop` có hiệu lực khi phần tử được lấy và loại khỏi queue trong vùng khóa.

Linearizability là cách diễn đạt mạnh và hữu ích cho cấu trúc dữ liệu dùng chung: người gọi có thể suy luận kết quả như thể các thao tác đã xảy ra lần lượt theo một thứ tự hợp lệ. Một cấu trúc chỉ bảo đảm tính an toàn bộ nhớ nhưng không định nghĩa rõ thứ tự quan sát có thể vẫn gây bất ngờ cho ứng dụng.

## 4. Bảo vệ bằng mutex

Mutex (mutual exclusion) cho phép tối đa một luồng giữ khóa tại một thời điểm. Đoạn mã truy cập trạng thái dùng chung nằm trong **vùng tới hạn** (critical section). Khi một luồng giữ mutex, các luồng khác muốn lấy cùng khóa phải chờ.

```cpp
#include <mutex>

class Counter {
public:
    void increment() {
        std::lock_guard<std::mutex> lock(mutex_);
        ++value_;
    }

    int get() const {
        std::lock_guard<std::mutex> lock(mutex_);
        return value_;
    }

private:
    mutable std::mutex mutex_;
    int value_ = 0;
};
```

`std::lock_guard` khóa mutex khi được tạo và tự mở khóa khi đối tượng ra khỏi phạm vi, kể cả khi có ngoại lệ. Đây là kỹ thuật RAII, giúp tránh quên mở khóa. Từ khóa `mutable` cho phép phương thức `get()` hằng về mặt giao diện vẫn khóa mutex để đọc trạng thái an toàn.

Các quy tắc quan trọng khi dùng mutex:

- Mọi truy cập vào cùng trạng thái được bảo vệ phải tuân theo cùng một giao thức khóa. Một luồng đọc bỏ qua mutex vẫn có thể tạo data race.
- Giữ vùng tới hạn ngắn và chỉ làm công việc cần thiết khi đang giữ khóa.
- Không gọi mã bên ngoài, callback không tin cậy hoặc thao tác I/O chậm khi đang giữ khóa nếu có thể tránh, vì chúng kéo dài thời gian chờ và có thể gọi ngược vào cấu trúc.
- Dùng RAII (`lock_guard`, `unique_lock`) thay cho khóa/mở khóa thủ công ở các đường thoát phức tạp.
- Không trả con trỏ hoặc tham chiếu đến dữ liệu nội bộ sau khi đã mở khóa nếu luồng khác có thể xóa hoặc di chuyển dữ liệu đó.

Một mutex duy nhất cho toàn cấu trúc dễ chứng minh đúng, nhưng nó cũng tuần tự hóa các thao tác. Khi số luồng tăng, tranh chấp khóa (lock contention) có thể trở thành nút thắt cổ chai.

## 5. Ví dụ: queue an toàn luồng

Queue là cấu trúc phù hợp để minh họa vì hai thao tác cơ bản `push` và `pop` cùng thay đổi trạng thái. Phiên bản dưới đây dùng một mutex để bảo vệ queue và condition variable để luồng lấy dữ liệu có thể chờ khi queue rỗng.

```cpp
#include <condition_variable>
#include <mutex>
#include <queue>

class ConcurrentQueue {
public:
    void push(int value) {
        {
            std::lock_guard<std::mutex> lock(mutex_);
            queue_.push(value);
        }
        condition_.notify_one();
    }

    int wait_pop() {
        std::unique_lock<std::mutex> lock(mutex_);
        condition_.wait(lock, [this] {
            return !queue_.empty();
        });

        int value = queue_.front();
        queue_.pop();
        return value;
    }

    bool try_pop(int& value) {
        std::lock_guard<std::mutex> lock(mutex_);
        if (queue_.empty()) {
            return false;
        }

        value = queue_.front();
        queue_.pop();
        return true;
    }

private:
    std::mutex mutex_;
    std::condition_variable condition_;
    std::queue<int> queue_;
};
```

Trong ví dụ:

- `push` khóa mutex trước khi thêm phần tử, rồi mở khóa trước khi gọi `notify_one()` để đánh thức một luồng đang chờ.
- `wait_pop` dùng `unique_lock` vì `condition_variable::wait` cần tạm nhả khóa khi chờ và lấy lại khóa trước khi tiếp tục.
- Điều kiện chờ được viết thành predicate `!queue_.empty()`. Predicate được kiểm tra lại sau khi thức dậy, vì luồng có thể thức dậy giả (spurious wakeup) hoặc một luồng khác đã lấy phần tử trước đó.
- `try_pop` không chờ; nó trả về `false` nếu queue đang rỗng tại thời điểm kiểm tra dưới khóa.

Mutex bảo vệ bất biến của queue: thao tác kiểm tra rỗng, đọc phần tử đầu và xóa phần tử được thực hiện trong cùng vùng khóa. Nếu tách `empty()` và `pop()` thành hai lời gọi độc lập, luồng khác có thể thay đổi queue giữa hai lời gọi.

Đây là queue không giới hạn và chưa có giao thức đóng. Trong ứng dụng thực tế, cần xác định thêm điều gì xảy ra khi hệ thống dừng: có cờ `closed`, thông báo tất cả luồng đang chờ bằng `notify_all`, và quy ước `wait_pop` trả về trạng thái kết thúc hay ném ngoại lệ. Không nên để luồng chờ vô hạn khi không còn producer.

## 6. Độ hạt khóa và ảnh hưởng đến hiệu năng

### 6.1. Khóa toàn cấu trúc

Một mutex bảo vệ toàn bộ cấu trúc giúp đơn giản hóa chứng minh đúng. Ví dụ, bảng băm chỉ cần khóa một mutex cho `find`, `insert`, `erase` và `resize`. Cách này phù hợp khi tải không quá cao hoặc thao tác trong vùng khóa rất ngắn.

Nhược điểm là các thao tác độc lập cũng phải chờ nhau. Hai luồng tra cứu hai khóa khác nhau trong bảng băm vẫn có thể bị tuần tự hóa dù về logic chúng không xung đột.

### 6.2. Khóa theo bucket hoặc theo vùng

Có thể chia cấu trúc thành nhiều vùng và dùng khóa riêng cho từng vùng. Ví dụ, bảng băm dùng một mutex cho mỗi nhóm bucket; các thao tác lên bucket khác nhau có thể diễn ra đồng thời. Danh sách liên kết có thể dùng khóa theo nút hoặc theo đoạn (lock coupling/hand-over-hand locking).

Khóa nhỏ hơn tăng khả năng song song, nhưng làm thiết kế phức tạp hơn:

- Một thao tác có thể cần nhiều khóa, dẫn đến nguy cơ deadlock.
- `resize` bảng băm có thể phải phối hợp nhiều bucket và ngăn các thao tác khác trong lúc chuyển dữ liệu.
- Xóa nút trong danh sách có thể làm mất hiệu lực con trỏ mà luồng khác đang đọc.
- Cây cân bằng có thể phải cập nhật nhiều nút khi xoay, nên ranh giới khóa cần bảo vệ cả quan hệ cha-con và bất biến cân bằng.

Độ hạt khóa nên được chọn theo mẫu truy cập đo được. Bắt đầu bằng khóa đơn giản thường giúp kiểm chứng tính đúng đắn, sau đó mới chia nhỏ khi tranh chấp thực sự ảnh hưởng hiệu năng.

### 6.3. Read-write lock

Read-write lock cho phép nhiều luồng đọc đồng thời, nhưng cần khóa độc quyền khi có ghi. Nó hữu ích khi số lần đọc lớn hơn nhiều số lần ghi và thao tác đọc đủ dài để bù chi phí quản lý khóa.

Tuy nhiên, read-write lock không phải lúc nào cũng nhanh hơn mutex. Nếu thao tác rất ngắn, chi phí khóa đọc có thể cao hơn lợi ích song song. Chính sách ưu tiên reader hoặc writer cũng có thể khiến một phía chờ lâu (starvation). Cần kiểm tra bảo đảm công bằng của thư viện đang dùng.

## 7. Những lỗi đồng bộ thường gặp

### 7.1. Deadlock

Deadlock (bế tắc) xảy ra khi các luồng chờ nhau theo một vòng. Ví dụ:

1. Luồng A khóa `mutexA`, sau đó chờ `mutexB`.
2. Luồng B khóa `mutexB`, sau đó chờ `mutexA`.
3. Không luồng nào có thể tiếp tục để nhả khóa.

Một cách phòng tránh là quy định thứ tự khóa toàn cục: mọi luồng luôn lấy `mutexA` trước `mutexB`. Với nhiều mutex, `std::scoped_lock` hoặc `std::lock` có thể giúp lấy nhiều khóa theo cách tránh deadlock trong những tình huống phù hợp.

### 7.2. Starvation và livelock

- **Starvation:** một luồng liên tục không được cấp CPU hoặc không lấy được khóa vì các luồng khác luôn được ưu tiên.
- **Livelock:** các luồng vẫn hoạt động và liên tục phản ứng với nhau, nhưng không hoàn thành công việc hữu ích. Ví dụ, hai luồng liên tục nhả khóa và thử lại theo cùng một nhịp.

Backoff, chính sách lập lịch công bằng hoặc thay đổi giao thức đồng bộ có thể giảm các vấn đề này, nhưng không có một giải pháp duy nhất phù hợp cho mọi hệ thống.

### 7.3. Giữ khóa quá lâu hoặc gọi callback khi đang khóa

Một thao tác chậm trong vùng tới hạn làm tất cả luồng cần cùng khóa phải chờ. Callback có thể gọi lại vào chính cấu trúc hoặc lấy khóa khác, tạo deadlock khó phát hiện. Nếu cần chạy mã bên ngoài, thường nên lấy bản sao dữ liệu cần thiết trong vùng khóa, mở khóa rồi mới gọi callback.

### 7.4. Trả tham chiếu sau khi mở khóa

Giả sử `find(key)` khóa bảng băm, tìm thấy phần tử rồi trả về con trỏ đến giá trị. Sau khi hàm mở khóa, luồng khác có thể xóa phần tử hoặc resize bảng, khiến con trỏ không còn hợp lệ. Các API an toàn hơn có thể trả bản sao, handle có vòng đời được quản lý, hoặc cung cấp callback thực thi trong phạm vi khóa với hợp đồng rõ ràng.

## 8. Cấu trúc dữ liệu không khóa (lock-free)

Một số cấu trúc dùng atomic và phép so sánh-đổi (compare-and-swap, CAS) để cập nhật trạng thái mà không dùng mutex thông thường. CAS kiểm tra giá trị hiện tại; nếu nó vẫn bằng giá trị mong đợi thì thay bằng giá trị mới như một thao tác nguyên tử, nếu không thì báo thất bại để luồng thử lại.

```cpp
#include <atomic>

std::atomic<unsigned> value{0};

void add_one() {
    unsigned expected = value.load();
    while (!value.compare_exchange_weak(expected, expected + 1)) {
        // Khi thất bại, expected được cập nhật bằng giá trị hiện tại.
        // Thử lại với giá trị mới.
    }
}
```

Đoạn mã minh họa vòng lặp CAS cho một bộ đếm. `compare_exchange_weak` có thể thất bại giả, vì vậy vòng lặp phải thử lại. Các overload mặc định dùng thứ tự bộ nhớ tuần tự nhất quán; khi tối ưu, chỉ thay đổi memory order nếu đã chứng minh được yêu cầu đồng bộ.

Việc dùng `std::atomic` không tự bảo đảm thao tác được thực hiện hoàn toàn bằng lệnh phần cứng không khóa trên mọi nền tảng. Nếu ứng dụng phụ thuộc vào thuộc tính đó, cần kiểm tra `is_lock_free()` hoặc đặc tính của kiểu atomic trên nền tảng triển khai.

Không khóa không có nghĩa là không thể bị chậm hoặc không có lỗi. Vòng lặp CAS có thể phải thử lại nhiều lần khi tranh chấp cao. Cần phân biệt:

- **Obstruction-free:** một thao tác có thể hoàn tất nếu chạy một mình trong đủ thời gian.
- **Lock-free:** trong một khoảng thời gian hữu hạn, hệ thống bảo đảm có ít nhất một luồng hoàn tất thao tác; một luồng riêng lẻ vẫn có thể phải thử lại vô hạn.
- **Wait-free:** mọi thao tác đều hoàn tất trong số bước hữu hạn được chặn trên, bất kể luồng khác hoạt động ra sao.

Wait-free thường khó thiết kế hơn lock-free. Không nên gọi một cấu trúc là lock-free chỉ vì nó có dùng CAS; cần chứng minh thuộc tính tiến triển của toàn bộ thuật toán.

### 8.1. Vấn đề ABA

Trong thuật toán dựa trên con trỏ và CAS, một luồng có thể đọc con trỏ `A`, bị tạm dừng, trong khi luồng khác thay đổi cấu trúc từ `A` sang `B` rồi quay lại một địa chỉ có giá trị `A`. Khi luồng đầu tiếp tục, CAS chỉ thấy giá trị con trỏ vẫn là `A` và có thể kết luận sai rằng trạng thái chưa đổi. Đây là vấn đề ABA.

Một số kỹ thuật giảm rủi ro ABA là gắn bộ đếm phiên bản vào con trỏ, dùng tagged pointer, hoặc thiết kế giao thức sở hữu phù hợp. Nhưng còn một vấn đề khác: không được giải phóng nút khi luồng khác vẫn có thể đọc nó. Hazard pointer, epoch-based reclamation và cơ chế quản lý vòng đời tương tự giúp trì hoãn giải phóng đến khi không còn luồng nào có thể truy cập nút.

Do đó, stack hoặc queue lock-free không chỉ cần CAS đúng; nó còn cần xử lý an toàn con trỏ, vòng đời nút, ABA, thứ tự bộ nhớ và tiến triển của thuật toán. Với phần lớn ứng dụng, mutex là lựa chọn dễ kiểm chứng và đủ nhanh.

## 9. Chiến lược đồng thời theo từng cấu trúc

| Cấu trúc | Vùng trạng thái dễ xung đột | Cách bắt đầu an toàn | Điểm cần chú ý khi tối ưu |
|---|---|---|---|
| Mảng / vector động | Kích thước, vùng cấp phát, phần tử khi có cập nhật | Một mutex bảo vệ thay đổi cấu trúc và truy cập có xung đột | Ghi vào phần tử khác nhau có thể độc lập nếu không thay đổi cấu trúc và không dùng biểu diễn đặc biệt; resize/reallocate cần phối hợp |
| Danh sách liên kết | Con trỏ `next`/`prev`, head, tail, size | Khóa toàn danh sách | Khóa theo nút cần bảo vệ vòng đời và thứ tự lấy khóa |
| Stack | Đỉnh và liên kết của nút đầu | Mutex quanh `push` và `pop` | Stack lock-free cần xử lý ABA và thu hồi nút |
| Queue | Head, tail, số phần tử hoặc vùng buffer | Mutex và condition variable | Queue nhiều producer/consumer cần xác định rõ đóng queue và hành vi chờ |
| Bảng băm | Bucket, số phần tử, trạng thái resize | Mutex toàn bảng | Khóa theo bucket và giao thức resize phải nhất quán |
| Cây tìm kiếm | Liên kết cha-con, khóa, chiều cao/cân bằng | Mutex quanh thao tác cây | Xoay cây thay đổi nhiều liên kết; khóa phân cấp cần cẩn thận |
| Heap | Mảng phần tử, vị trí phần tử, quan hệ ưu tiên | Mutex quanh thao tác thêm/lấy | Một thao tác thường sửa nhiều vị trí theo đường đi trong heap |
| Đồ thị | Danh sách kề, tập đỉnh/cạnh và chỉ mục | Khóa theo đồ thị hoặc vùng dữ liệu | Cần xác định thao tác thêm/xóa cạnh có cập nhật cả hai đầu hay không |

Một lựa chọn khác là **bất biến hóa dữ liệu** (immutability): sau khi tạo, cấu trúc không bị sửa đổi. Nhiều luồng có thể đọc cùng một phiên bản mà không cần khóa ghi. Khi cần cập nhật, chương trình tạo phiên bản mới rồi công bố tham chiếu đến phiên bản đó bằng cơ chế đồng bộ thích hợp. Cách này hữu ích cho cấu hình, bảng tra cứu và dữ liệu đọc nhiều, ghi ít; đổi lại có thể tốn bộ nhớ và chi phí sao chép hoặc chia sẻ cấu trúc.

## 10. Kiểm thử cấu trúc an toàn luồng

Kiểm thử tuần tự thông thường không đủ để phát hiện mọi lỗi xen kẽ. Một số cách kiểm tra hữu ích:

1. **Kiểm tra bất biến:** sau mỗi thao tác, xác nhận kích thước, liên kết, thứ tự khóa hoặc tính chất heap vẫn hợp lệ. Trong môi trường thử nghiệm, có thể cung cấp hàm `validate()`.
2. **Stress test:** chạy nhiều luồng producer và consumer với số lượng thao tác lớn, ghi nhận tổng số phần tử đã thêm và lấy, rồi so sánh kết quả.
3. **Điều khiển lịch thực thi:** dùng barrier, latch hoặc hook thử nghiệm để buộc hai luồng dừng ở các điểm cụ thể, tái hiện tình huống kiểm tra-rồi-hành-động hoặc deadlock.
4. **ThreadSanitizer:** công cụ phát hiện nhiều data race trong chương trình C/C++ khi chạy với bản build có hỗ trợ.
5. **Kiểm tra tính tuyến tính hóa:** ghi lại thời điểm bắt đầu/kết thúc và kết quả các thao tác, rồi kiểm tra xem lịch sử có thể giải thích bằng một thứ tự tuần tự hợp lệ hay không.
6. **Đo hiệu năng dưới tải:** đo thông lượng, độ trễ, thời gian chờ khóa và tỷ lệ thử lại CAS với số luồng khác nhau.

Stress test không chứng minh cấu trúc luôn đúng, vì nó chỉ khám phá một phần rất nhỏ các lịch thực thi có thể có. Công cụ phát hiện data race cũng không phát hiện mọi race condition logic. Cần kết hợp kiểm tra bất biến, phân tích giao thức đồng bộ và kiểm thử có điều khiển.

## 11. Độ phức tạp khi có nhiều luồng

Trong mô hình tuần tự, ta thường phân tích thời gian theo số phần tử `n`. Với cấu trúc đồng thời, cần xét thêm số luồng `p`, thời gian giữ khóa, tranh chấp, số lần thử lại và chi phí đồng bộ.

| Cách tổ chức | Tính đúng đắn và đặc điểm hiệu năng |
|---|---|
| Một mutex cho toàn cấu trúc | Dễ bảo vệ bất biến; các thao tác cạnh tranh bị tuần tự hóa; thông lượng có thể bị giới hạn bởi vùng tới hạn |
| Khóa theo bucket/vùng | Cho phép các thao tác không xung đột chạy đồng thời; tăng chi phí quản lý và độ phức tạp khi thao tác cần nhiều vùng |
| Read-write lock | Cho phép nhiều reader; writer cần độc quyền và có thể bị đói tùy chính sách |
| Atomic/CAS | Tránh khóa loại trừ tương hỗ trong thao tác cụ thể; có chi phí retry, cache coherence và yêu cầu chứng minh bộ nhớ/vòng đời |
| Cấu trúc bất biến | Nhiều reader đơn giản và an toàn; cập nhật tạo phiên bản mới, có thể tăng chi phí bộ nhớ |

Không thể suy ra thông lượng bằng cách lấy độ phức tạp tuần tự rồi chia cho số luồng. Nếu mọi luồng phải đi qua cùng một mutex, phần công việc trong vùng tới hạn vẫn được thực hiện lần lượt. Nếu thao tác thường xuyên đụng cùng cache line, cơ chế nhất quán cache cũng có thể làm giảm hiệu năng dù không có mutex.

Một mô hình tư duy hữu ích là tách thời gian thành phần việc có thể song song và phần việc buộc phải tuần tự. Khi phần tuần tự chiếm tỷ lệ lớn, tăng số luồng sẽ đem lại lợi ích giảm dần. Vì vậy, thiết kế tốt cần giảm vùng chia sẻ, giữ vùng tới hạn ngắn và chọn cách phân vùng dữ liệu phù hợp với mẫu truy cập.

## 12. Quy trình thiết kế

Khi biến một cấu trúc dữ liệu tuần tự thành cấu trúc dùng chung, hãy làm theo trình tự:

1. Viết rõ bất biến và các trạng thái hợp lệ của cấu trúc.
2. Liệt kê các thao tác công khai, trạng thái mà mỗi thao tác đọc và sửa.
3. Xác định tổ hợp thao tác nào phải nguyên tử ở mức API, chẳng hạn kiểm tra rỗng và lấy phần tử.
4. Chọn cơ chế đơn giản nhất có thể chứng minh đúng: mutex, read-write lock, atomic hoặc cấu trúc bất biến.
5. Xác định điểm tuyến tính hóa và quy tắc hiển thị dữ liệu giữa các luồng.
6. Định nghĩa vòng đời: iterator, con trỏ, tham chiếu, thao tác đóng và hành vi khi queue rỗng.
7. Kiểm tra deadlock, starvation, livelock, ngoại lệ và đường thoát sớm.
8. Kiểm thử nhiều lịch xen kẽ, kiểm tra bất biến và đo hiệu năng dưới tải đại diện.

Một cấu trúc dữ liệu an toàn luồng cần duy trì bất biến dù thao tác của nhiều luồng xen kẽ. Mutex thường là điểm khởi đầu tốt vì tạo vùng tới hạn và quan hệ đồng bộ rõ ràng. Atomic, khóa phân vùng và thuật toán lock-free có thể tăng khả năng song song, nhưng đòi hỏi hợp đồng và chứng minh cẩn thận hơn. Hãy chọn thiết kế theo thao tác thực tế, mức tranh chấp và yêu cầu tiến triển của ứng dụng.

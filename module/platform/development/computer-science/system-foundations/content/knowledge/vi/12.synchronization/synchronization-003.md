# Khóa mutex, spinlock và lựa chọn chờ bận hay ngủ chờ

Khi nhiều luồng cùng truy cập một biến, hàng đợi hoặc cấu trúc dữ liệu dùng chung, thứ tự thực thi của chúng có thể xen kẽ theo cách khó dự đoán. Nếu hai luồng cùng cập nhật một bộ đếm mà không có đồng bộ, một cập nhật có thể ghi đè kết quả của cập nhật kia. Nếu một luồng đọc cấu trúc dữ liệu trong lúc luồng khác đang sửa cấu trúc đó, nó có thể nhìn thấy trạng thái chưa hoàn chỉnh.

**Khóa** (*lock*) là một cơ chế đồng bộ giúp giới hạn quyền truy cập đồng thời vào vùng dữ liệu hoặc đoạn mã cần bảo vệ. Hai loại khóa thường gặp là **mutex** và **spinlock**. Mutex thường khiến luồng không lấy được khóa phải chờ bằng cách nhường CPU; spinlock thường khiến luồng tiếp tục kiểm tra khóa trong một vòng lặp. Hai cách chờ này có chi phí và phạm vi sử dụng khác nhau.

Chọn đúng loại khóa đòi hỏi hiểu thời gian giữ khóa, mức tranh chấp, số lõi, khả năng bị lập lịch lại và bối cảnh thực thi. Một spinlock có thể phù hợp khi vùng tới hạn cực ngắn và luồng giữ khóa đang chạy trên lõi khác. Một mutex thường phù hợp hơn khi thời gian chờ có thể dài, khi vùng tới hạn có thể bị chặn bởi I/O hoặc khi hệ thống cần để luồng khác sử dụng CPU.

## 1. Vì sao cần khóa?

### Dữ liệu dùng chung và vùng tới hạn

**Dữ liệu dùng chung** (*shared data*) là dữ liệu có thể được nhiều luồng hoặc tiến trình truy cập. Một thao tác cần được thực hiện như một đơn vị không bị xen kẽ theo cách làm sai trạng thái thường được gọi là **vùng tới hạn** (*critical section*).

Ví dụ, giả sử hai luồng cùng tăng biến **counter**:

~~~text
counter = 10

Luồng A: đọc counter -> 10
Luồng B: đọc counter -> 10
Luồng A: tính 10 + 1 -> 11
Luồng B: tính 10 + 1 -> 11
Luồng A: ghi counter = 11
Luồng B: ghi counter = 11
~~~

Kết quả cuối cùng là 11 dù có hai lần tăng. Một lần cập nhật đã bị mất. Đây là **race condition**: kết quả phụ thuộc vào cách các thao tác của nhiều luồng xen kẽ.

Trong mã nguồn, câu lệnh tăng bộ đếm trông như một thao tác đơn giản, nhưng về mặt thực thi nó có thể gồm đọc giá trị, tính giá trị mới và ghi lại. Nếu không có cơ chế đồng bộ phù hợp, nhiều luồng có thể xen kẽ các bước này.

### Bất biến cần được bảo vệ

Một cấu trúc dữ liệu thường có những điều kiện luôn phải đúng, gọi là **bất biến** (*invariant*). Ví dụ:

- Số phần tử trong hàng đợi nằm trong khoảng từ 0 đến sức chứa tối đa.
- Con trỏ đầu và cuối của danh sách liên kết luôn tham chiếu đến cấu trúc hợp lệ.
- Tổng số tiền trong hai tài khoản thay đổi theo một giao dịch phải được cập nhật nhất quán.
- Một mục trong bảng tra cứu chỉ được xem là hoàn chỉnh sau khi mọi trường liên quan đã được cập nhật.

Nếu một luồng quan sát hoặc thay đổi dữ liệu trong khi luồng khác đang cập nhật, bất biến có thể bị vi phạm tạm thời hoặc vĩnh viễn. Khóa giúp tạo ra một khoảng thời gian mà chỉ luồng sở hữu khóa được thực hiện phần thao tác được bảo vệ.

### Mục tiêu của đồng bộ

Một thiết kế đồng bộ tốt thường cần đáp ứng:

1. **Loại trừ tương hỗ (mutual exclusion):** không cho nhiều luồng cùng đi vào vùng tới hạn cần loại trừ.
2. **Tính đúng đắn:** dữ liệu và bất biến vẫn đúng sau mọi thứ tự xen kẽ hợp lệ.
3. **Tiến triển (progress):** nếu khóa rảnh và có luồng cần dùng, hệ thống có thể cho một luồng tiếp tục.
4. **Chờ có giới hạn hợp lý:** tránh để một luồng bị bỏ đói vô thời hạn trong những môi trường cần bảo đảm công bằng.

Không phải mọi loại khóa đều bảo đảm công bằng tuyệt đối. Mutex hoặc spinlock cụ thể có thể dùng chính sách đánh thức và cấp quyền khác nhau; cần đọc hợp đồng của API thay vì giả định luồng chờ lâu nhất luôn được chạy trước.

## 2. Mutex là gì?

**Mutex** (*mutual exclusion lock*) là khóa loại trừ tương hỗ. Tại một thời điểm, một luồng sở hữu mutex; các luồng khác muốn lấy khóa phải chờ cho đến khi mutex được mở. Luồng sở hữu thực hiện vùng tới hạn rồi mở khóa để luồng khác có thể tiếp tục.

Mutex thường có các trạng thái khái niệm:

- **Unlocked:** chưa có luồng sở hữu.
- **Locked:** một luồng đang sở hữu khóa.
- **Contended:** có ít nhất một luồng khác đang chờ khóa.

Một mutex thông thường có quy tắc sở hữu: luồng đã khóa phải là luồng mở khóa. Việc một luồng khác tự ý mở mutex có thể vi phạm hợp đồng API hoặc gây hành vi không xác định, tùy thư viện.

### Trình tự sử dụng

~~~mermaid
flowchart TD
    A["Luồng gọi lock()"] --> B{"Mutex đang rảnh?"}
    B -->|Có| C["Nhận quyền sở hữu"]
    B -->|Không| D["Đưa luồng vào trạng thái chờ"]
    D --> E["Luồng khác unlock()"]
    E --> F["Đánh thức / cho phép một luồng chờ thử lại"]
    F --> C
    C --> G["Thực hiện vùng tới hạn"]
    G --> H["unlock()"]
    H --> I["Mutex trở về trạng thái rảnh hoặc trao cơ hội cho luồng chờ"]
~~~

Luồng không lấy được mutex thường được đưa vào hàng đợi chờ. Hệ điều hành có thể chuyển luồng sang trạng thái ngủ (*blocked*) để bộ lập lịch chạy luồng khác. Khi khóa được mở, một hoặc nhiều luồng chờ có thể được đánh thức để cạnh tranh hoặc nhận khóa theo cơ chế của triển khai.

Việc đánh thức không có nghĩa luồng sẽ chạy ngay lập tức. Luồng cần chờ bộ lập lịch cấp CPU, và khi chạy lại có thể phải kiểm tra khóa lần nữa vì một luồng khác đã lấy khóa trước.

### Ví dụ dùng mutex trong C++

~~~cpp
#include <mutex>

std::mutex counter_mutex;
long counter = 0;

void increment() {
    std::lock_guard<std::mutex> guard(counter_mutex);
    ++counter;
}
~~~

**std::lock_guard** lấy mutex khi được tạo và tự động mở mutex khi đối tượng bị hủy ở cuối phạm vi. Cách quản lý theo phạm vi giúp giảm nguy cơ quên mở khóa khi hàm trả về sớm hoặc phát sinh ngoại lệ.

Nếu cần khóa ở nhiều bước hoặc cần mở khóa trước khi kết thúc phạm vi, có thể dùng **std::unique_lock** hoặc API tương ứng. Dù dùng API nào, mọi đường thoát khỏi vùng tới hạn đều phải bảo đảm khóa được giải phóng đúng cách.

### Đặc điểm của mutex

- Luồng chờ có thể ngủ, nhường CPU cho công việc khác.
- Phù hợp với vùng tới hạn có thời gian giữ khóa không chắc chắn hoặc có thể tương đối dài.
- Có thể dùng trong ứng dụng đa luồng thông thường; API và ngữ cảnh hợp lệ phụ thuộc môi trường.
- Có chi phí lấy/mở khóa và có thể có chi phí chuyển trạng thái luồng, đánh thức và lập lịch khi xảy ra tranh chấp.
- Một số triển khai dùng tối ưu hóa trong user space khi không có tranh chấp; chỉ khi có tranh chấp mới cần gọi vào nhân để chờ. Vì vậy, không phải mọi lần khóa mutex đều dẫn đến system call hoặc chuyển ngữ cảnh.

## 3. Spinlock là gì?

**Spinlock** là khóa mà luồng chờ tiếp tục lặp và kiểm tra trạng thái khóa cho đến khi lấy được khóa hoặc quyết định dừng chờ. Cách chờ này gọi là **chờ bận** (*busy waiting*). Luồng không lấy được khóa vẫn tiêu thụ thời gian CPU trong lúc kiểm tra.

Spinlock thường dựa trên thao tác nguyên tử (*atomic operation*) như test-and-set hoặc compare-and-swap. Thao tác nguyên tử bảo đảm việc kiểm tra và thay đổi trạng thái khóa diễn ra như một thao tác không thể bị luồng khác xen vào ở giữa.

### Cách hoạt động khái quát

~~~mermaid
flowchart TD
    A["Luồng gọi lock()"] --> B["Thử thao tác nguyên tử"]
    B --> C{"Đã lấy được khóa?"}
    C -->|Chưa| D["Lặp kiểm tra / chờ bận"]
    D --> B
    C -->|Rồi| E["Thực hiện vùng tới hạn"]
    E --> F["unlock() bằng thao tác nguyên tử"]
    F --> G["Luồng khác có thể lấy khóa"]
~~~

Một spinlock đơn giản có thể được mô tả bằng giả mã:

~~~text
lock:
    while atomic_test_and_set(lock_word) == BUSY:
        continue

critical_section()

unlock:
    atomic_clear(lock_word)
~~~

**atomic_test_and_set** phải là thao tác nguyên tử. Nếu chỉ dùng một biến boolean bình thường rồi lần lượt đọc và ghi, hai luồng có thể cùng thấy khóa đang rảnh và cùng tự nhận đã lấy khóa.

### Ví dụ spinlock trong C++

~~~cpp
#include <atomic>

class SpinLock {
    std::atomic_flag flag = ATOMIC_FLAG_INIT;

public:
    void lock() noexcept {
        while (flag.test_and_set(std::memory_order_acquire)) {
            // Tiếp tục chờ bận khi khóa đang được giữ.
        }
    }

    void unlock() noexcept {
        flag.clear(std::memory_order_release);
    }
};
~~~

**memory_order_acquire** khi lấy khóa và **memory_order_release** khi mở khóa thiết lập quan hệ đồng bộ cần thiết để các thao tác trong vùng tới hạn được quan sát đúng thứ tự giữa các luồng. Chỉ có một biến cờ nguyên tử mà không có quy tắc đồng bộ bộ nhớ phù hợp thì chưa đủ để bảo vệ dữ liệu thông thường.

Đây là ví dụ tối giản để minh họa cơ chế. Một spinlock dùng trong sản phẩm thực tế còn có thể cần chỉ thị pause/yield của CPU, backoff, phân tích công bằng, công cụ gỡ lỗi và quy tắc về ngữ cảnh được phép sử dụng. Không nên tự xây dựng khóa cho ứng dụng nếu thư viện chuẩn hoặc nền tảng đã cung cấp cơ chế phù hợp.

### Đặc điểm của spinlock

- Luồng chờ không ngủ mà tiếp tục sử dụng CPU để kiểm tra khóa.
- Nếu thời gian giữ khóa rất ngắn và luồng sở hữu đang chạy trên lõi khác, luồng chờ có thể lấy được khóa nhanh mà không phải trả chi phí ngủ và đánh thức.
- Nếu khóa bị giữ lâu, nhiều luồng cùng quay vòng có thể lãng phí CPU và làm tăng lưu lượng đồng bộ bộ nhớ/cache.
- Spinlock không tự bảo đảm công bằng; một luồng có thể liên tục lấy khóa trước các luồng khác.
- Luồng giữ spinlock thường không được ngủ chờ hoặc thực hiện thao tác có thể block trước khi mở khóa, vì việc đó có thể khiến các luồng khác quay vòng vô ích trong thời gian dài.

## 4. Chờ bận và ngủ chờ khác nhau thế nào?

Đây là điểm khác biệt quan trọng nhất khi lựa chọn giữa spinlock và mutex.

### Chờ bận (busy waiting)

Luồng chờ liên tục kiểm tra điều kiện:

~~~text
while (lock_is_busy) {
    // Kiểm tra lại ngay.
}
~~~

Luồng vẫn ở trạng thái có thể được lập lịch chạy và tiêu thụ chu kỳ CPU. Nếu khóa được mở sau vài chục hoặc vài trăm chu kỳ, luồng có thể nhận khóa rất nhanh. Nếu phải chờ hàng mili giây, việc quay vòng có thể tiêu tốn lượng CPU đáng kể mà không hoàn thành công việc hữu ích.

### Ngủ chờ (blocking / sleeping)

Với mutex có tranh chấp, luồng thường đăng ký chờ rồi chuyển sang trạng thái blocked. Bộ lập lịch có thể chạy một luồng khác. Khi khóa được mở, cơ chế đồng bộ đánh thức một luồng chờ hoặc làm cho nó đủ điều kiện chạy lại.

Ngủ chờ giảm việc tiêu thụ CPU trong lúc chờ, nhưng có chi phí:

- Cập nhật trạng thái chờ và cấu trúc hàng đợi.
- Có thể cần chuyển sang nhân hệ điều hành.
- Đánh thức luồng và đưa luồng vào hàng đợi runnable.
- Chờ bộ lập lịch cấp CPU.
- Có thể phát sinh chuyển ngữ cảnh và ảnh hưởng cache.

Ngủ chờ thường phù hợp khi thời gian chờ dài hơn chi phí chuyển trạng thái và đánh thức. Tuy nhiên, một số mutex dùng **adaptive spinning**: luồng thử quay vòng trong thời gian ngắn trước khi ngủ, với giả định luồng sở hữu khóa có thể sắp mở khóa. Đây là tối ưu của triển khai; hành vi cụ thể phụ thuộc hệ điều hành và thư viện.

### So sánh trực tiếp

| Tiêu chí | Chờ bận / spinlock | Ngủ chờ / mutex |
|---|---|---|
| Cách chờ | Lặp kiểm tra trạng thái khóa. | Chuyển luồng sang trạng thái chờ khi có tranh chấp. |
| CPU trong lúc chờ | Tiếp tục tiêu thụ CPU. | Có thể nhường CPU cho luồng khác. |
| Độ trễ lấy lại khóa | Có thể rất thấp nếu khóa sớm được mở. | Có thêm chi phí đánh thức và lập lịch. |
| Thời gian chờ phù hợp | Rất ngắn và có thể dự đoán. | Không chắc chắn hoặc có thể dài. |
| Khi tải cao | Nhiều luồng quay vòng có thể lãng phí CPU và gây tranh chấp cache. | Có chi phí quản lý hàng đợi và đánh thức, nhưng không bắt buộc các luồng chờ phải đốt CPU liên tục. |
| Vùng tới hạn có thể block? | Không nên; thường bị cấm theo hợp đồng của spinlock. | Có thể, nếu API và ngữ cảnh cho phép. |
| Ngữ cảnh điển hình | Đoạn rất ngắn trong nhân hoặc mã cấp thấp trên hệ đa lõi. | Ứng dụng đa luồng, vùng dữ liệu có thời gian bảo vệ không cố định. |

### Ví dụ lựa chọn theo thời gian chờ

Giả sử một luồng giữ khóa trong khoảng 200 nanosecond và luồng khác cần khóa:

- Nếu luồng sở hữu đang chạy trên lõi khác và có thể mở khóa đúng hạn, quay vòng ngắn có thể rẻ hơn ngủ rồi thức dậy.
- Nếu luồng sở hữu bị lập lịch ra ngoài, chờ I/O hoặc giữ khóa trong 2 millisecond, spinlock khiến luồng chờ tiêu thụ CPU trong suốt khoảng đó. Mutex thường phù hợp hơn.

Không có một ngưỡng thời gian cố định áp dụng cho mọi máy. Chi phí chuyển ngữ cảnh, số lõi, tốc độ CPU, mức tranh chấp và cách triển khai khóa đều ảnh hưởng kết quả.

## 5. Khi nào nên dùng mutex?

Mutex thường là lựa chọn mặc định khi cần bảo vệ dữ liệu dùng chung trong ứng dụng. Nó đặc biệt phù hợp khi:

- Vùng tới hạn có thời gian thực thi không cố định.
- Vùng tới hạn có thể gọi hàm khác, cấp phát bộ nhớ hoặc thực hiện thao tác có khả năng chờ.
- Nhiều luồng có thể tranh chấp khóa trong thời gian đáng kể.
- Luồng chờ nên nhường CPU cho công việc khác.
- Cần tích hợp với condition variable để chờ một điều kiện dữ liệu thay đổi.

Ví dụ, một luồng lấy mutex để cập nhật danh sách người dùng dùng chung. Nếu thao tác cập nhật gồm nhiều bước và có thể cần cấp phát bộ nhớ, thời gian giữ khóa không còn là vài lệnh máy cố định. Mutex giúp luồng khác ngủ chờ thay vì quay vòng trong toàn bộ khoảng thời gian đó.

### Mutex không làm cho mọi mã trở nên an toàn

Khóa chỉ bảo vệ những thao tác mà tất cả các luồng liên quan đều tuân thủ cùng quy tắc. Nếu một luồng đọc dữ liệu ngoài mutex trong khi luồng khác sửa dữ liệu bên trong mutex, race condition vẫn có thể xảy ra.

Cần xác định rõ:

- Dữ liệu nào được bảo vệ bởi mutex?
- Những thao tác đọc và ghi nào phải lấy khóa?
- Có thể gọi hàm nào trong khi đang giữ khóa?
- Khóa được lấy và mở ở đâu?
- Có nhiều mutex và thứ tự lấy khóa nào cần tuân thủ không?

Một mutex dùng chung nên có phạm vi và vòng đời rõ ràng. Không được hủy mutex trong khi luồng khác còn có thể sử dụng hoặc đang chờ trên nó.

## 6. Khi nào nên dùng spinlock?

Spinlock phù hợp trong những điều kiện hẹp:

- Vùng tới hạn rất ngắn, số thao tác được giới hạn và thời gian giữ khóa có thể dự đoán.
- Hệ thống có nhiều lõi để luồng giữ khóa có thể tiếp tục chạy trong khi luồng khác quay vòng.
- Chi phí ngủ và đánh thức có thể lớn hơn thời gian chờ dự kiến.
- Ngữ cảnh thực thi không cho phép ngủ chờ, nếu API spinlock cụ thể được thiết kế cho ngữ cảnh đó.

Ví dụ trong nhân hệ điều hành, một đoạn mã ngắn có thể cập nhật cấu trúc dữ liệu dùng chung giữa các CPU. Nếu đoạn mã không được phép ngủ và chỉ gồm vài thao tác đơn giản, spinlock có thể phù hợp.

### Spinlock không phải khóa “nhanh hơn” trong mọi trường hợp

Spinlock tránh chi phí ngủ/đánh thức khi thời gian chờ rất ngắn. Nhưng nếu mức tranh chấp tăng, nhiều CPU có thể liên tục ghi hoặc đọc cùng một cache line chứa biến khóa. Cache coherence phải phối hợp quyền sở hữu cache line giữa các lõi, làm tăng lưu lượng liên kết và giảm hiệu năng.

Khi có nhiều luồng quay vòng, chúng không chỉ tiêu thụ CPU mà còn có thể làm luồng đang giữ khóa chậm hơn do cạnh tranh tài nguyên. Vì thế, spinlock có thể tự làm nặng thêm tình trạng tranh chấp mà nó đang cố giải quyết.

### Lưu ý trên hệ thống một lõi

Trên hệ thống một lõi, nếu luồng giữ spinlock bị preempt và luồng chờ chạy trong một ngữ cảnh không thể bị preempt, luồng chờ có thể quay vòng trong khi luồng sở hữu không có cơ hội chạy để mở khóa. Vì vậy, spinlock của nhân thường phối hợp với cơ chế ngăn preemption trong thời gian giữ khóa hoặc dùng cách đồng bộ phù hợp với cấu hình kernel. Ở chương trình user space, bộ lập lịch có thể chuyển CPU trở lại luồng sở hữu sau khi luồng chờ nhường CPU; tuy nhiên, quay vòng vẫn tiêu tốn thời gian CPU và làm tăng độ trễ.

Trên hệ đa lõi, spinlock vẫn có thể gây vấn đề nếu luồng giữ khóa bị preempt, bị ngắt hoặc không được cấp CPU đủ nhanh. Số lõi lớn không tự động làm mọi spinlock hiệu quả.

## 7. Khóa trong nhân hệ điều hành và ngữ cảnh ngắt

Nhân hệ điều hành có những ngữ cảnh thực thi đặc biệt như tiến trình, softirq, hard interrupt hoặc các đường xử lý nội bộ. Không phải mọi cơ chế đồng bộ đều được phép dùng trong mọi ngữ cảnh.

Một mutex có thể ngủ chờ, nên thông thường không được dùng ở ngữ cảnh không thể ngủ như hard interrupt handler. Nếu ngữ cảnh đó cần bảo vệ dữ liệu ngắn hạn, nhân có thể cung cấp spinlock hoặc cơ chế khác phù hợp.

### Spinlock và preemption

Trong một số kernel, giữ spinlock làm ngăn luồng hiện tại bị preempt cho đến khi mở khóa. Điều này tránh trường hợp luồng giữ khóa bị dừng và một luồng khác trên cùng CPU quay vòng chờ nó. Chi tiết phụ thuộc kernel và API.

### Spinlock và ngắt

Nếu một trình xử lý ngắt trên cùng CPU có thể truy cập dữ liệu đang được bảo vệ bởi spinlock mà mã thường giữ, cần ngăn ngắt phù hợp hoặc dùng biến thể khóa an toàn với ngắt. Nếu không, tình huống có thể xảy ra:

1. Mã thường trên CPU lấy spinlock.
2. Ngắt đến trên cùng CPU.
3. Handler cố lấy cùng spinlock.
4. Handler quay vòng chờ mã thường mở khóa, nhưng mã thường không thể tiếp tục cho đến khi handler kết thúc.

Đây là deadlock do ngữ cảnh ngắt. Các API như spin_lock_irqsave trong một số kernel vừa lưu trạng thái ngắt vừa vô hiệu hóa ngắt cục bộ khi lấy khóa, sau đó khôi phục trạng thái khi mở khóa. Không được tự áp dụng tên API hoặc giả định này cho mọi hệ điều hành.

### Không ngủ khi đang giữ spinlock

Luồng giữ spinlock không nên gọi thao tác có thể ngủ, chờ I/O, đợi mutex hoặc thực hiện công việc kéo dài. Nếu luồng ngủ trong khi giữ khóa, các CPU khác có thể quay vòng chờ cho đến khi luồng được đánh thức; trong một số ngữ cảnh, việc ngủ còn bị cấm và có thể gây lỗi nghiêm trọng.

## 8. Ngữ nghĩa bộ nhớ: acquire và release

Đồng bộ không chỉ quyết định ai được vào vùng tới hạn. Nó còn phải bảo đảm các thao tác đọc/ghi dữ liệu được quan sát theo thứ tự đúng giữa các lõi CPU.

CPU và trình biên dịch có thể sắp xếp lại một số thao tác khi việc đó vẫn giữ nguyên hành vi đơn luồng. Nhưng nếu không có ràng buộc đồng bộ, luồng khác có thể quan sát trạng thái theo thứ tự ngoài mong đợi.

Hai khái niệm thường gặp:

- **Acquire:** thao tác lấy khóa bảo đảm các lần đọc/ghi sau khi lấy khóa không bị đưa lên trước thao tác acquire theo quy tắc memory model.
- **Release:** thao tác mở khóa bảo đảm các lần đọc/ghi trước khi mở khóa được công bố trước thao tác release theo quy tắc memory model.

Khi một luồng mở khóa bằng release và luồng khác lấy cùng khóa bằng acquire, các cập nhật được bảo vệ có thể được nhìn thấy đúng theo quan hệ đồng bộ.

Trong C++, mutex chuẩn cung cấp đồng bộ bộ nhớ theo hợp đồng của thư viện. Với khóa tự xây dựng dựa trên atomic, cần chọn memory order chính xác. Chỉ dùng **volatile** không thay thế được atomic hoặc mutex và không tự bảo đảm loại trừ tương hỗ giữa các luồng.

## 9. Các lỗi thường gặp khi dùng khóa

### Deadlock

**Deadlock** xảy ra khi các luồng chờ nhau theo một chu trình khiến không luồng nào có thể tiếp tục. Ví dụ:

~~~text
Luồng A: khóa M1 -> chờ M2
Luồng B: khóa M2 -> chờ M1
~~~

Nếu A giữ M1 và B giữ M2, cả hai có thể chờ vô hạn. Một cách giảm nguy cơ là quy định thứ tự lấy khóa toàn hệ thống: mọi luồng phải lấy M1 trước M2. Các kỹ thuật khác gồm giảm số khóa cần lấy đồng thời, tránh gọi callback không kiểm soát khi đang giữ khóa và dùng công cụ phát hiện deadlock.

### Quên mở khóa

Nếu một luồng rời vùng tới hạn mà không mở mutex, các luồng khác có thể chờ vô hạn. Dùng RAII trong C++ hoặc cấu trúc cleanup tương ứng giúp mở khóa tự động trên mọi đường thoát hợp lệ.

Với spinlock, quên mở khóa còn khiến các luồng chờ quay vòng liên tục và tiêu thụ CPU.

### Giữ khóa quá lâu

Vùng tới hạn dài làm tăng thời gian chờ của các luồng khác. Nên thực hiện phần tính toán không phụ thuộc dữ liệu dùng chung bên ngoài khóa, rồi chỉ lấy khóa cho đoạn đọc/ghi cần bảo vệ.

Không nên giữ khóa trong khi chờ mạng, đọc tệp chậm hoặc gọi một dịch vụ khác nếu có thể tách các bước đó ra. Một thao tác bên ngoài có thể mất thời gian không giới hạn và khiến mọi luồng cần khóa bị đình trệ.

### Starvation và thiếu công bằng

**Starvation** xảy ra khi một luồng liên tục không được cấp khóa dù hệ thống vẫn tiến triển. Một spinlock đơn giản thường không bảo đảm thứ tự FIFO; luồng vừa chạy có thể lấy lại khóa trước luồng đã chờ lâu.

Một số mutex hoặc khóa có hàng đợi công bằng hơn, nhưng chính sách cụ thể tùy triển khai và có thể làm giảm thông lượng trong một số tải. Cần chọn theo yêu cầu ứng dụng: công bằng, độ trễ thấp hay thông lượng.

### Priority inversion

**Đảo ngược độ ưu tiên** (*priority inversion*) xảy ra khi luồng ưu tiên cao phải chờ khóa do luồng ưu tiên thấp đang giữ. Nếu một luồng ưu tiên trung bình liên tục chiếm CPU, luồng ưu tiên thấp không thể chạy để mở khóa, khiến luồng ưu tiên cao tiếp tục bị chặn.

Một số hệ thống thời gian thực hỗ trợ **priority inheritance**: tạm nâng ưu tiên của luồng đang giữ khóa để nó có thể hoàn tất vùng tới hạn và giải phóng khóa. Cơ chế này phụ thuộc loại mutex và hệ điều hành.

### Khóa đệ quy và khóa lồng nhau

Mutex thông thường không cho cùng một luồng khóa lại chính mutex đó. Nếu làm vậy, luồng có thể tự chờ chính nó. Một số API cung cấp recursive mutex cho trường hợp cần thiết, nhưng khóa đệ quy có thể che giấu thiết kế gọi lồng nhau phức tạp và làm khó kiểm soát thời gian giữ khóa.

Khi cần nhiều khóa, hãy xác định thứ tự và phạm vi rõ ràng. Không nên dùng recursive mutex như cách chữa chung cho deadlock.

## 10. Giảm tranh chấp và thiết kế vùng tới hạn

Chọn đúng loại khóa mới giải quyết một phần vấn đề. Thiết kế dữ liệu và phạm vi đồng bộ cũng ảnh hưởng lớn đến hiệu năng.

- **Thu hẹp vùng tới hạn:** chỉ giữ khóa quanh các thao tác thực sự cần tính nguyên tử.
- **Giảm thời gian giữ khóa:** chuẩn bị dữ liệu trước khi khóa; tránh I/O hoặc gọi hàm chậm khi đang khóa.
- **Giảm chia sẻ:** dùng dữ liệu riêng cho từng luồng rồi tổng hợp kết quả sau nếu bài toán cho phép.
- **Chia nhỏ khóa (lock striping):** dùng nhiều khóa cho các phần độc lập của cấu trúc dữ liệu để giảm tranh chấp.
- **Dùng thao tác nguyên tử:** với bộ đếm hoặc cờ đơn giản, atomic có thể phù hợp hơn mutex nếu memory model và yêu cầu dữ liệu cho phép.
- **Đọc nhiều, ghi ít:** có thể xem xét read-write lock khi nhiều luồng đọc đồng thời và ghi ít, nhưng phải đánh giá chi phí và nguy cơ writer starvation.
- **Tránh false sharing:** dữ liệu của các luồng khác nhau nằm trên cùng cache line có thể gây trao đổi cache không cần thiết dù không dùng chung biến logic.

Không phải lúc nào lock-free hay atomic cũng nhanh hơn mutex. Thuật toán lock-free có thể cần vòng lặp retry, thao tác compare-and-swap liên tục và xử lý cấp phát bộ nhớ phức tạp. Cần đo trên tải đại diện trước khi thay đổi.

## 11. Ví dụ: bảo vệ hàng đợi dùng chung

Giả sử nhiều luồng sản xuất và tiêu thụ phần tử trong một hàng đợi có sức chứa giới hạn. Hàng đợi có hai trạng thái cần bảo vệ: các phần tử và số lượng phần tử hiện có.

### Dùng mutex và condition variable

Một thiết kế phổ biến dùng mutex bảo vệ trạng thái và condition variable để luồng ngủ chờ khi hàng đợi rỗng hoặc đầy:

~~~cpp
#include <cstddef>
#include <condition_variable>
#include <mutex>
#include <queue>

std::mutex m;
std::condition_variable not_empty;
std::condition_variable not_full;
std::queue<int> q;
const std::size_t capacity = 100;

void produce(int value) {
    std::unique_lock<std::mutex> lock(m);
    not_full.wait(lock, [] { return q.size() < capacity; });
    q.push(value);
    lock.unlock();
    not_empty.notify_one();
}

int consume() {
    std::unique_lock<std::mutex> lock(m);
    not_empty.wait(lock, [] { return !q.empty(); });
    int value = q.front();
    q.pop();
    lock.unlock();
    not_full.notify_one();
    return value;
}
~~~

Ví dụ tập trung vào cơ chế đồng bộ; trong chương trình hoàn chỉnh cần bổ sung xử lý lỗi, dừng luồng và vòng đời các đối tượng dùng chung.

Condition variable không phải một khóa. Nó cho phép luồng ngủ cho đến khi có thông báo rằng điều kiện có thể đã thay đổi. Khi gọi wait, luồng nhả mutex và đi vào trạng thái chờ theo thao tác phối hợp của condition variable; trước khi wait trả về, luồng lấy lại mutex. Overload nhận predicate tương đương với việc kiểm tra điều kiện trong vòng lặp: chừng nào điều kiện còn sai thì tiếp tục chờ. Cách này cần thiết vì có thể có **spurious wakeup** (được đánh thức dù điều kiện mong muốn chưa đúng) hoặc một luồng khác đã lấy mất phần tử trước khi luồng vừa thức giành lại mutex. Việc đọc và cập nhật biến trạng thái điều kiện cần được bảo vệ bằng cùng mutex để tránh mất tín hiệu giữa bước kiểm tra và bước chờ; thao tác notify có thể thực hiện sau khi mở mutex như trong ví dụ.

### Vì sao không nên spin khi hàng đợi rỗng lâu?

Nếu consumer quay vòng liên tục để kiểm tra hàng đợi rỗng hay không, nó tiêu thụ CPU ngay cả khi chưa có phần tử mới. Khi producer có thể mất nhiều mili giây mới tạo dữ liệu, ngủ chờ bằng condition variable thường hiệu quả hơn. Spin chỉ có thể hợp lý khi dữ liệu dự kiến xuất hiện gần như ngay lập tức và độ trễ cực thấp là yêu cầu quan trọng, sau khi đã đo và xác nhận.

## 12. Quy trình chọn mutex hay spinlock

Có thể dùng các câu hỏi sau để đưa ra lựa chọn ban đầu:

| Câu hỏi | Nếu câu trả lời là “có” | Hướng xem xét |
|---|---|---|
| Vùng tới hạn có thể thực hiện I/O, ngủ chờ hoặc gọi thao tác block không? | Có | Dùng mutex hoặc cơ chế ngủ chờ phù hợp; không giữ spinlock qua thao tác đó. |
| Thời gian giữ khóa có dài hoặc khó dự đoán không? | Có | Ưu tiên mutex. |
| Luồng chờ cần nhường CPU để chạy công việc khác không? | Có | Mutex thường phù hợp hơn. |
| Vùng tới hạn chỉ vài thao tác, rất ngắn và đo được? | Có | Có thể đánh giá spinlock nếu ngữ cảnh cho phép. |
| Hệ thống có nhiều lõi và luồng giữ khóa có thể chạy song song với luồng chờ? | Có | Spinlock có thể đáng cân nhắc cho trường hợp chờ rất ngắn. |
| Mã chạy trong ngữ cảnh không thể ngủ? | Có | Phải dùng cơ chế đồng bộ được nền tảng cho phép trong ngữ cảnh đó; spinlock có thể là một lựa chọn. |
| Mức tranh chấp cao hoặc có nhiều luồng chờ? | Có | Xem lại thiết kế dữ liệu, giảm vùng tới hạn và đo cả mutex lẫn giải pháp khác. |

Một quy tắc thực hành hữu ích: bắt đầu với mutex hoặc cơ chế cấp cao dễ kiểm chứng. Chỉ chuyển sang spinlock khi có số liệu cho thấy chi phí ngủ/đánh thức là nút thắt và điều kiện sử dụng spinlock được đáp ứng. Không tối ưu bằng spinlock chỉ vì tên gọi nghe có vẻ nhanh.

## 13. Đo lường hiệu quả của khóa

Khi một ứng dụng chậm do đồng bộ, CPU utilization tổng thể có thể không phản ánh đầy đủ vấn đề. Cần quan sát:

- **Lock wait time:** tổng thời gian các luồng chờ khóa.
- **Hold time:** thời gian một luồng giữ khóa.
- **Contention rate:** tần suất có nhiều luồng cùng tranh chấp.
- **Waiter count:** số luồng đang chờ tại một thời điểm.
- **Context switches:** số lần chuyển luồng, đặc biệt khi mutex có tranh chấp.
- **CPU time spent spinning:** thời gian CPU tiêu thụ cho vòng lặp chờ.
- **Throughput và tail latency:** số công việc hoàn thành và thời gian phản hồi ở p95/p99.

Một spinlock có thể giảm latency trung bình ở tải thấp nhưng làm CPU usage tăng mạnh khi tải cao. Một mutex có thể tăng một ít latency ở đường nóng nhưng cải thiện thông lượng tổng thể vì các luồng chờ nhường CPU. Vì vậy, hãy đo nhiều mức tải và nhiều số lượng luồng.

### Thử nghiệm có kiểm soát

Khi so sánh hai loại khóa:

1. Dùng cùng một cấu trúc dữ liệu và cùng khối lượng công việc.
2. Thử với một luồng, vài luồng và số luồng lớn hơn số lõi.
3. Thay đổi thời gian giữ khóa từ rất ngắn đến dài hơn.
4. Đo throughput, p50/p95/p99 latency, CPU usage và thời gian chờ khóa.
5. Lặp lại thử nghiệm để giảm ảnh hưởng của tải nền và trạng thái cache.
6. Kiểm tra tính đúng đắn bằng cách xác minh tổng số cập nhật hoặc bất biến dữ liệu.

Benchmark không đại diện cho mọi ứng dụng. Kết quả phụ thuộc CPU, hệ điều hành, thư viện, kiến trúc cache và mẫu truy cập dữ liệu.

## 14. Những nhầm lẫn thường gặp

- **Cho rằng mutex luôn gọi system call:** nhiều triển khai xử lý đường không tranh chấp hoàn toàn trong user space; chỉ đường tranh chấp mới có thể cần hỗ trợ từ nhân.
- **Cho rằng spinlock luôn nhanh hơn mutex:** spinlock chỉ có lợi khi thời gian chờ rất ngắn; chờ lâu làm lãng phí CPU và tăng tranh chấp cache.
- **Cho rằng luồng ngủ chờ sẽ lập tức chạy khi được đánh thức:** luồng chỉ trở thành runnable; nó còn phải chờ bộ lập lịch cấp CPU.
- **Cho rằng volatile là đủ để đồng bộ:** volatile không cung cấp atomicity hoặc quan hệ đồng bộ giữa các luồng.
- **Cho rằng khóa bảo vệ dữ liệu dù một luồng không lấy khóa:** mọi đường truy cập có thể xung đột phải tuân thủ cùng quy tắc bảo vệ.
- **Cho rằng có thể ngủ khi đang giữ spinlock:** điều này thường bị cấm hoặc gây đình trệ các CPU đang quay vòng chờ.
- **Cho rằng condition variable giữ trạng thái sự kiện:** condition variable không thay thế biến trạng thái; luôn kiểm tra predicate dưới mutex.
- **Cho rằng một khóa công bằng luôn cho hiệu năng tốt nhất:** công bằng có thể giảm starvation nhưng thêm chi phí điều phối và giảm thông lượng.
- **Cho rằng thêm nhiều khóa luôn giảm tranh chấp:** nhiều khóa làm tăng độ phức tạp, nguy cơ deadlock và chi phí quản lý thứ tự lấy khóa.

## 15. Tự kiểm tra mức độ hiểu

Hãy thử giải thích các tình huống sau:

1. Vì sao thao tác tăng một biến đếm có thể gây lost update khi hai luồng chạy đồng thời?
2. Mutex bảo đảm điều gì về quyền sở hữu và luồng chờ?
3. Spinlock dùng thao tác nguyên tử nào để tránh hai luồng cùng nhận khóa?
4. Vì sao spinlock có thể phù hợp khi thời gian giữ khóa chỉ vài trăm nanosecond nhưng không phù hợp khi luồng giữ khóa chờ I/O?
5. Một mutex bị tranh chấp có thể khiến luồng chờ ngủ như thế nào? Vì sao đánh thức không đồng nghĩa với chạy ngay?
6. Vì sao không nên gọi thao tác có thể block khi đang giữ spinlock?
7. Trên một CPU đơn, điều gì có thể xảy ra nếu luồng giữ spinlock bị preempt và luồng chờ quay vòng?
8. Phân biệt deadlock, starvation và priority inversion.
9. Vì sao condition variable cần kiểm tra lại predicate trong vòng lặp?
10. Nếu CPU usage cao nhưng throughput không tăng, những chỉ số khóa nào cần đo?

Nếu có thể giải thích cơ chế lấy/mở khóa, phân biệt chờ bận với ngủ chờ và liên hệ lựa chọn với thời gian giữ khóa, mức tranh chấp cùng ngữ cảnh thực thi, bạn đã nắm được cơ sở để sử dụng mutex và spinlock an toàn hơn.

## Kết luận

Mutex và spinlock đều hỗ trợ loại trừ tương hỗ, nhưng tổ chức thời gian chờ khác nhau. Mutex thường cho luồng tranh chấp ngủ chờ để nhường CPU; spinlock giữ luồng ở vòng lặp kiểm tra trạng thái khóa. Ngủ chờ có chi phí đánh thức và lập lịch, còn chờ bận tiêu thụ CPU trong lúc chờ.

Mutex phù hợp với phần lớn vùng dữ liệu dùng chung có thời gian giữ khóa không chắc chắn hoặc có thể dài. Spinlock chỉ nên được cân nhắc cho vùng tới hạn rất ngắn, trong ngữ cảnh cho phép và khi lợi ích đã được đo. Dù chọn loại khóa nào, thiết kế vẫn cần bảo vệ bất biến dữ liệu, kiểm soát thứ tự lấy khóa, tránh deadlock và đo lường tranh chấp. Hiểu rõ các cơ chế này giúp xây dựng chương trình đa luồng và hệ điều hành đúng đắn, hiệu quả hơn.

# CAS, cập nhật nguyên tử và giới hạn của cách làm không khóa

## 1. Vì sao cần cập nhật nguyên tử?

Trong chương trình đa luồng, nhiều luồng có thể cùng đọc và thay đổi một biến. Một thao tác nhìn đơn giản như tăng bộ đếm thường gồm ba bước:

1. Đọc giá trị hiện tại.
2. Tính giá trị mới.
3. Ghi giá trị mới trở lại.

Nếu hai luồng thực hiện xen kẽ, cả hai có thể đọc cùng một giá trị rồi cùng ghi một kết quả. Một lần tăng bị mất dù mỗi luồng đều đã chạy đủ ba bước. Đây là **race condition**.

Ví dụ, bộ đếm ban đầu bằng 10. Luồng A và B cùng đọc 10, cùng tính 11 rồi cùng ghi 11. Kết quả cuối là 11, trong khi nếu hai lần tăng được thực hiện tuần tự thì kết quả phải là 12.

**Atomic operation (thao tác nguyên tử)** làm cho một thao tác được quan sát như thể xảy ra trọn vẹn tại một điểm trong thứ tự thực thi, không bị các luồng khác nhìn thấy trạng thái trung gian của chính thao tác đó.

Một cách xây dựng thao tác cập nhật nguyên tử tổng quát là **compare-and-swap (CAS)**: so sánh giá trị hiện tại với giá trị kỳ vọng; nếu bằng nhau thì thay bằng giá trị mới trong cùng một thao tác nguyên tử.

CAS là nền tảng của nhiều cấu trúc dữ liệu không khóa, bộ đếm đồng thời, thuật toán đồng bộ và cơ chế quản lý trạng thái trong runtime. Tuy nhiên, CAS không tự giải quyết mọi vấn đề đồng bộ. Cần hiểu thêm memory ordering, vòng lặp thử lại, tranh chấp cache, ABA và vòng đời bộ nhớ.

Trong môn **Computer Science System Foundations**, chủ đề này kết nối luồng, đồng bộ, mô hình bộ nhớ, cache coherence và kiến trúc đa lõi. Nó giúp giải thích vì sao một lệnh atomic có thể đúng về mặt dữ liệu nhưng toàn bộ thuật toán vẫn có thể sai hoặc thiếu tiến triển.

## 2. Atomicity và read-modify-write

Một thao tác **read-modify-write (RMW)** đọc một giá trị, tính toán dựa trên giá trị đó rồi ghi kết quả mới. Nếu chuỗi RMW không nguyên tử, các luồng có thể xen vào giữa bước đọc và ghi.

Ví dụ không an toàn:

~~~cpp
int counter = 0;

// Hai luồng cùng gọi hàm này:
void increment() {
    counter = counter + 1;
}
~~~

Trong C++, nếu nhiều luồng truy cập cùng một biến thường và ít nhất một luồng ghi mà không có đồng bộ phù hợp, chương trình có **data race**. Data race trên đối tượng không atomic dẫn đến undefined behavior, không chỉ là nguy cơ mất một lần tăng.

Một mutex có thể bảo vệ toàn bộ đoạn đọc-cập nhật-ghi. Một atomic RMW có thể thực hiện phép tăng trên một đối tượng atomic mà không cần mutex ở cấp chương trình:

~~~cpp
#include <atomic>
#include <cstdint>

std::atomic<std::uint64_t> counter{0};

void increment() {
    counter.fetch_add(1, std::memory_order_relaxed);
}
~~~

Mỗi lần gọi fetch_add tăng giá trị đúng một đơn vị theo thứ tự nguyên tử của đối tượng. Dùng memory_order_relaxed trong ví dụ này vì bộ đếm chỉ cần atomicity; nó không được dùng để công bố dữ liệu khác.

Atomicity của một biến không tự làm cho một nhóm nhiều biến trở thành một giao dịch nguyên tử. Nếu invariant phụ thuộc đồng thời vào số dư và lịch sử giao dịch, chỉ atomic riêng từng biến có thể vẫn để lộ trạng thái trung gian không hợp lệ.

## 3. Compare-and-swap hoạt động như thế nào?

CAS thường được mô tả bằng ba giá trị:

- **Địa chỉ đối tượng:** vị trí cần cập nhật.
- **Expected:** giá trị mà luồng cho rằng đang có ở vị trí đó.
- **Desired:** giá trị mới muốn ghi nếu expected vẫn đúng.

Ngữ nghĩa khái niệm:

~~~text
CAS(address, expected, desired):
    atomically:
        current = *address
        if current == expected:
            *address = desired
            return success
        else:
            return failure
~~~

Điểm quan trọng là phép so sánh và phép ghi được thực hiện như một thao tác nguyên tử. Không có khoảng trống giữa “kiểm tra giá trị” và “thay đổi giá trị” để luồng khác chen vào.

Ví dụ bộ đếm đang là 10:

- Luồng A gọi CAS(expected=10, desired=11).
- Nếu giá trị vẫn là 10 tại thời điểm CAS, CAS ghi 11 và thành công.
- Nếu luồng B đã thay đổi giá trị thành 12, CAS của A thất bại và không ghi 11.

CAS không có nghĩa là “ghi nếu giá trị có vẻ đúng khi vừa đọc trước đó”. Điều kiện được kiểm tra lại tại chính thời điểm thao tác nguyên tử diễn ra.

### 3.1. Điểm tuyến tính hóa (linearization point)

Một thao tác đồng thời thường được phân tích bằng **linearizability**. Mỗi thao tác phải có thể được xem như xảy ra tại một thời điểm duy nhất nằm giữa lúc gọi và lúc trả kết quả.

Với CAS thành công, thời điểm cập nhật nguyên tử là điểm tuyến tính hóa. Với CAS thất bại, thời điểm kiểm tra và xác nhận giá trị không khớp là điểm mà thao tác thất bại được xác định.

Khái niệm này giúp chứng minh cấu trúc dữ liệu đồng thời hoạt động như một chuỗi thao tác tuần tự hợp lệ, dù các luồng thực tế chạy xen kẽ.

## 4. CAS trong C++

C++ cung cấp CAS qua các hàm thành viên của std::atomic:

- compare_exchange_strong(expected, desired)
- compare_exchange_weak(expected, desired)

Cả hai đều so sánh giá trị atomic với expected. Nếu bằng nhau, đối tượng được cập nhật thành desired và hàm trả về true. Nếu không bằng, hàm trả về false và expected được cập nhật bằng giá trị thực tế đã quan sát.

Ví dụ:

~~~cpp
#include <atomic>
#include <iostream>

int main() {
    std::atomic<int> value{10};

    int expected = 10;
    bool changed = value.compare_exchange_strong(expected, 25);

    std::cout << "changed = " << changed << '\n';
    std::cout << "value = " << value.load() << '\n';
}
~~~

Nếu không có luồng khác thay đổi value trước CAS, kết quả là changed=true và value=25. Nếu giá trị đã khác 10, CAS trả false và expected nhận giá trị hiện tại được quan sát.

### 4.1. Expected là tham số vào và ra

expected không chỉ là giá trị đầu vào. Khi CAS thất bại vì giá trị không khớp, hàm ghi giá trị quan sát được vào expected. Vòng lặp CAS thường tận dụng điều này để tính lại giá trị mới mà không cần load riêng sau mỗi lần thất bại.

~~~cpp
std::atomic<int> value{10};

void add_five() {
    int expected = value.load(std::memory_order_relaxed);

    while (!value.compare_exchange_weak(
        expected,
        expected + 5,
        std::memory_order_relaxed,
        std::memory_order_relaxed
    )) {
        // Khi thất bại do không khớp, expected đã được cập nhật.
        // Vòng lặp thử lại với giá trị vừa quan sát.
    }
}
~~~

Trong ví dụ này, mỗi lần CAS thành công sẽ cộng thêm 5 vào giá trị tại thời điểm thành công. Nếu luồng khác cập nhật trước, CAS thất bại, expected được thay bằng giá trị mới và phép tính được thử lại.

### 4.2. Weak và strong khác nhau thế nào?

- **compare_exchange_strong:** thất bại khi giá trị thực tế không bằng expected.
- **compare_exchange_weak:** ngoài trường hợp không khớp, có thể thất bại giả (spurious failure) dù giá trị vẫn bằng expected.

Weak CAS hữu ích trong vòng lặp thử lại. Trên kiến trúc dùng load-linked/store-conditional, thao tác có thể thất bại vì một sự kiện khác tác động đến vùng nhớ hoặc vì điều kiện store-conditional không còn thỏa mãn. Strong CAS có thể cần tự xử lý một số lần thử lại bên trong.

Không nên dùng weak CAS như một phép kiểm tra một lần rồi kết luận thất bại là giá trị đã đổi. Trong vòng lặp, cần luôn xử lý cả thất bại giả.

## 5. Vòng lặp CAS (CAS loop)

CAS chỉ cập nhật nếu expected còn đúng. Khi có luồng khác cập nhật trước, thao tác thất bại và thuật toán thường phải thử lại. Mẫu này gọi là CAS loop.

~~~mermaid
flowchart TD
    A["Đọc giá trị hiện tại thành expected"]
    B["Tính desired từ expected"]
    C["Thực hiện CAS(expected, desired)"]
    D{"CAS thành công?"}
    E["Hoàn tất cập nhật"]
    F["expected được cập nhật với giá trị quan sát"]
    A --> B --> C --> D
    D -->|"Có"| E
    D -->|"Không"| F --> B
~~~

Ví dụ tăng một biến bằng CAS:

~~~cpp
#include <atomic>

void increment(std::atomic<int>& counter) {
    int old_value = counter.load(std::memory_order_relaxed);

    while (!counter.compare_exchange_weak(
        old_value,
        old_value + 1,
        std::memory_order_relaxed,
        std::memory_order_relaxed
    )) {
        // old_value đã được cập nhật khi CAS không khớp.
    }
}
~~~

CAS loop có một ưu điểm: luồng không cần khóa độc quyền quanh toàn bộ đoạn đọc-cập nhật-ghi. Nhưng nó cũng có chi phí:

- Một lần CAS thất bại vẫn tiêu tốn thời gian và tài nguyên coherence.
- Nhiều luồng có thể liên tục tranh chấp cùng một cache line.
- Một luồng có thể thất bại nhiều lần trong khi luồng khác liên tục thành công.
- Thuật toán có thể tiêu tốn CPU khi lặp lại dưới tải cao.

Vì vậy, “dùng CAS” không đồng nghĩa “nhanh hơn mutex” trong mọi trường hợp.

## 6. Các phép toán nguyên tử có sẵn

Nhiều nhu cầu phổ biến không cần tự viết CAS loop. std::atomic cung cấp các phép RMW:

| Phép toán | Tác dụng |
|---|---|
| fetch_add | Cộng và trả về giá trị cũ |
| fetch_sub | Trừ và trả về giá trị cũ |
| fetch_or | OR bit nguyên tử |
| fetch_and | AND bit nguyên tử |
| fetch_xor | XOR bit nguyên tử |
| exchange | Ghi giá trị mới và trả về giá trị cũ |
| compare_exchange | Cập nhật có điều kiện |

Ví dụ dùng exchange để lấy quyền sở hữu một trạng thái:

~~~cpp
#include <atomic>

std::atomic<bool> initialized{false};

bool claim_initialization() {
    return !initialized.exchange(true, std::memory_order_acq_rel);
}
~~~

Chỉ một luồng đầu tiên quan sát giá trị cũ là false mới nhận true từ hàm claim_initialization. Các luồng sau nhận false. Tuy nhiên, ví dụ này chỉ minh họa cách giành quyền thực hiện một lần; nếu khởi tạo có thể thất bại, cần thiết kế trạng thái riêng như uninitialized, initializing, ready và failed.

Với cờ chỉ cần đặt từ false sang true, có thể dùng compare_exchange hoặc atomic_flag. Hãy chọn phép toán đơn giản nhất thể hiện đúng invariant cần bảo vệ.

## 7. Atomicity không đồng nghĩa với thứ tự bộ nhớ

Một thao tác atomic bảo đảm tính nguyên tử của đối tượng được thao tác. Nó không mặc nhiên buộc mọi lần đọc/ghi các đối tượng khác phải được quan sát theo một thứ tự cụ thể.

Để hiểu điều này, cần phân biệt:

- **Atomicity:** thao tác trên đối tượng atomic không bị quan sát ở trạng thái nửa chừng.
- **Visibility và ordering:** quy tắc xác định khi nào thao tác của một luồng trở nên nhìn thấy được và thứ tự nào được bảo đảm giữa các thao tác trên các đối tượng.
- **Synchronization:** quan hệ đồng bộ giữa các luồng, có thể tạo ra quan hệ happens-before.

C++ memory model cho phép chọn memory order để cân bằng mức bảo đảm và chi phí.

## 8. Các mức memory ordering trong C++

Các giá trị memory_order phổ biến:

| Memory order | Bảo đảm chính | Trường hợp thường dùng |
|---|---|---|
| relaxed | Atomicity và modification order của đối tượng; không tạo đồng bộ với dữ liệu khác | Bộ đếm thống kê độc lập |
| acquire | Các thao tác sau acquire không được vượt qua acquire theo quy tắc mô hình; có thể nhận dữ liệu từ release tương ứng | Đọc cờ công bố dữ liệu |
| release | Các thao tác trước release được công bố cho acquire đọc giá trị phù hợp | Công bố dữ liệu đã chuẩn bị |
| acq_rel | Kết hợp acquire và release trên RMW | Trao đổi trạng thái cần cả hai chiều |
| seq_cst | Các thao tác seq_cst có thứ tự tổng thể nhất quán bổ sung | Khi cần mô hình dễ suy luận hơn |

memory_order_relaxed vẫn bảo đảm mỗi lần đọc/ghi atomic là nguyên tử và các thao tác trên cùng đối tượng có một modification order nhất quán. Nó không bảo đảm các biến thường khác được công bố theo thứ tự mong muốn.

memory_order_seq_cst là mặc định của nhiều thao tác atomic trong C++, nhưng không phải lựa chọn bắt buộc cho mọi trường hợp. Tối ưu xuống relaxed/acquire/release chỉ nên thực hiện khi đã hiểu và chứng minh quan hệ đồng bộ cần thiết.

### 8.1. Acquire và release để công bố dữ liệu

Giả sử một luồng chuẩn bị dữ liệu rồi đặt cờ ready. Luồng khác đợi cờ và sau đó đọc dữ liệu.

~~~cpp
#include <atomic>

int payload = 0;
std::atomic<bool> ready{false};

// Luồng producer:
void produce() {
    payload = 42;
    ready.store(true, std::memory_order_release);
}

// Luồng consumer:
int consume() {
    while (!ready.load(std::memory_order_acquire)) {
        // Chờ producer công bố.
    }

    return payload;
}
~~~

Nếu acquire load đọc giá trị được công bố bởi release store (trong ví dụ này là true), release synchronizes-with acquire. Các thao tác trước release happens-before các thao tác sau acquire. Vì vậy, consumer nhìn thấy payload=42.

Ví dụ giả định một producer ghi payload một lần, sau đó công bố ready; consumer chỉ đọc payload sau khi quan sát ready=true. Nếu có nhiều producer, consumer hoặc có thao tác reset ready, cần thiết kế giao thức trạng thái đầy đủ để tránh data race và tái sử dụng dữ liệu sai thời điểm.

### 8.2. Vì sao relaxed chưa đủ trong ví dụ công bố dữ liệu?

Nếu thay release/acquire bằng relaxed, ready vẫn được đọc và ghi nguyên tử, nhưng không có quan hệ đồng bộ để công bố payload. Consumer không có bảo đảm happens-before đối với thao tác ghi payload. Nếu payload là biến thường được đọc/ghi đồng thời mà không có đồng bộ khác, chương trình có thể có data race.

Atomic flag không tự biến mọi dữ liệu liên quan thành atomic.

## 9. Memory order khi dùng compare_exchange

compare_exchange có thể nhận hai memory order:

- success order: áp dụng khi CAS thành công.
- failure order: áp dụng khi CAS thất bại và chỉ đọc giá trị.

Thao tác thất bại không ghi đối tượng, vì vậy failure order không thể là memory_order_release hoặc memory_order_acq_rel. Nó thường là relaxed hoặc acquire tùy thuật toán.

Ví dụ:

~~~cpp
std::atomic<int> state{0};

bool transition_to_ready() {
    int expected = 0;

    return state.compare_exchange_strong(
        expected,
        1,
        std::memory_order_acq_rel,
        std::memory_order_acquire
    );
}
~~~

Ở đây, thành công có cả acquire và release; thất bại chỉ cần acquire để quan sát trạng thái hiện tại với ordering phù hợp cho phần tiếp theo. Không nên sao chép memory order từ ví dụ mà không phân tích dữ liệu nào cần được công bố hoặc nhận.

## 10. Lock-free, wait-free và obstruction-free

Các thuật toán không khóa (non-blocking) được phân loại theo **tiến triển (progress guarantee)**. Ba thuật ngữ thường gặp:

- **Obstruction-free:** một thao tác sẽ hoàn tất nếu cuối cùng nó được chạy một mình đủ lâu, không bị thao tác khác cản trở.
- **Lock-free:** hệ thống bảo đảm có ít nhất một thao tác trong nhóm thao tác đồng thời hoàn tất trong một số hữu hạn bước tiến triển. Một luồng riêng lẻ vẫn có thể bị đói (starvation).
- **Wait-free:** mọi thao tác riêng lẻ đều hoàn tất trong một số hữu hạn bước, không phụ thuộc vào việc các luồng khác có tiếp tục chạy hay không.

Có thể hình dung mức bảo đảm tăng dần:

~~~text
Obstruction-free
    |
    v
Lock-free
    |
    v
Wait-free
~~~

Mỗi mức mạnh hơn đặt thêm ràng buộc lên tiến triển của từng thao tác. Không phải mọi thuật toán dùng CAS đều lock-free. Một CAS loop có thể lock-free nếu được chứng minh rằng mỗi lần thất bại là do trạng thái đã tiến lên và một thao tác khác hoàn tất; nhưng thuật toán vẫn có thể không wait-free vì một luồng liên tục thua tranh chấp.

Lock-free cũng không có nghĩa độ trễ luôn thấp hoặc được chặn trên theo thời gian thực. Một luồng có thể lặp lại rất nhiều lần trước khi thành công.

## 11. Spinlock không giống thuật toán lock-free

Spinlock là một loại khóa. Luồng chờ liên tục kiểm tra một biến khóa cho đến khi lấy được khóa. Nó có thể được cài đặt bằng atomic exchange hoặc CAS, nhưng vẫn là cơ chế khóa.

Nếu luồng giữ spinlock bị tạm dừng hoặc bị preempt, các luồng khác có thể tiêu tốn CPU trong lúc chờ. Spinlock chỉ có thể phù hợp với đoạn tới hạn rất ngắn trong môi trường kiểm soát tốt, thường ở kernel hoặc nơi không thể ngủ khi giữ khóa.

Một thuật toán lock-free không dựa vào một luồng giữ quyền sở hữu khóa mà cả hệ thống phải chờ. Khi một luồng bị dừng, các luồng khác vẫn có thể tiến triển theo thiết kế của thuật toán.

Dùng atomic để tạo spinlock không biến đoạn mã thành lock-free.

## 12. ABA problem

Một vấn đề nổi tiếng khi dùng CAS với con trỏ là **ABA**.

Giả sử luồng A đọc con trỏ head đang trỏ tới node A. Trước khi A thực hiện CAS:

1. Luồng B lấy node A khỏi cấu trúc.
2. B thay đổi cấu trúc, đưa node A ra ngoài hoặc giải phóng nó.
3. Một node khác được cấp phát và địa chỉ có thể được tái sử dụng.
4. Giá trị head cuối cùng lại bằng địa chỉ A ban đầu.

Khi luồng A CAS, nó thấy head vẫn có cùng giá trị địa chỉ như lúc đọc đầu tiên nên có thể kết luận sai rằng cấu trúc không thay đổi. Thực tế, trạng thái đã đi qua B rồi quay lại A.

~~~mermaid
sequenceDiagram
    participant A as Luồng A
    participant B as Luồng B
    participant H as head
    A->>H: Đọc head = A
    B->>H: Thay A bằng B
    B->>B: Tháo / tái sử dụng node
    B->>H: head lại có giá trị địa chỉ A
    A->>H: CAS(expected=A, desired=C)
    H-->>A: So sánh địa chỉ thấy A nên CAS thành công
~~~

CAS chỉ so sánh giá trị hiện tại với expected. Nếu expected chỉ chứa địa chỉ, nó không biết lịch sử thay đổi ở giữa.

### 12.1. Vì sao ABA gây lỗi?

Trong stack không khóa, luồng A có thể đọc head=A và next=B. Trong lúc đó, luồng B pop A rồi pop B, sau đó push lại A. Khi A CAS head từ A sang B, CAS có thể thành công dù B đã bị lấy khỏi stack. Head sau cập nhật có thể trỏ vào node không còn thuộc cấu trúc hoặc đã được tái sử dụng.

Kết quả là liên kết bị hỏng, node bị bỏ qua hoặc con trỏ trỏ tới vùng nhớ không còn hợp lệ.

ABA đặc biệt nguy hiểm khi cấu trúc dùng con trỏ và node được giải phóng/tái sử dụng đồng thời.

## 13. Cách xử lý ABA và thu hồi bộ nhớ

Một số kỹ thuật thường dùng:

### 13.1. Tagged pointer hoặc version counter

Kết hợp con trỏ với một bộ đếm phiên bản:

~~~text
(expected_pointer, expected_version)
          |
          v
CAS(pointer + version, new_pointer + version + 1)
~~~

Khi địa chỉ quay lại A, version vẫn tăng nên cặp giá trị không còn giống lần đọc trước. Tuy nhiên, bộ đếm hữu hạn có thể tràn và quay lại giá trị cũ; cách này cần xem xét độ rộng version, tốc độ cập nhật và mô hình cấp phát.

Không phải mọi nền tảng đều hỗ trợ CAS nguyên tử cho cặp con trỏ + version bằng một lệnh lock-free. Có thể cần atomic có kích thước lớn hơn, hỗ trợ phần cứng hoặc một giải pháp khác.

### 13.2. Hazard pointers

Hazard pointer cho phép một luồng công bố những node mà nó đang truy cập. Luồng khác chỉ được thu hồi node khi chắc chắn không còn hazard pointer nào tham chiếu tới node đó.

Cơ chế này cần quy trình công bố và kiểm tra có ordering đúng; nếu làm sai, node vẫn có thể bị giải phóng trong khi luồng khác đang đọc.

### 13.3. Epoch-based reclamation và RCU

Epoch-based reclamation trì hoãn thu hồi node cho đến khi mọi luồng có thể còn tham chiếu node đã đi qua một mốc an toàn. Read-Copy-Update (RCU) dùng nguyên tắc tương tự: cập nhật cấu trúc theo cách tạo phiên bản mới, sau đó chỉ thu hồi dữ liệu cũ khi không còn reader thuộc giai đoạn trước.

Các kỹ thuật này giải quyết bài toán vòng đời bộ nhớ. Chỉ dùng CAS để cập nhật head mà không có chiến lược thu hồi node vẫn có thể dẫn đến use-after-free.

## 14. CAS và cache coherence trên CPU đa lõi

Trên CPU đa lõi, một atomic RMW thường cần phối hợp quyền sở hữu cache line chứa biến. Nếu nhiều lõi liên tục cập nhật cùng một biến, cache line có thể di chuyển qua lại giữa các lõi.

Hệ quả có thể gồm:

- Tăng traffic của giao thức cache coherence.
- Các CAS thất bại do giá trị đã đổi trước khi thao tác diễn ra.
- Throughput giảm khi số luồng tăng.
- Tail latency tăng do tranh chấp và retry.
- Các biến độc lập nằm chung cache line có thể gây false sharing.

Do đó, CAS có thể tránh khóa ở cấp phần mềm nhưng vẫn cần đồng bộ ở phần cứng. “Không khóa” không có nghĩa “không tranh chấp”.

### 14.1. False sharing

Nếu hai biến atomic độc lập nằm trên cùng cache line và hai lõi liên tục cập nhật từng biến, cache coherence vẫn phải phối hợp cả cache line. Hai luồng không tranh chấp logic trên cùng biến nhưng vẫn gây traffic do chia sẻ dòng cache.

Có thể giảm false sharing bằng cách bố trí dữ liệu hoặc căn chỉnh phù hợp, nhưng kích thước cache line và hiệu quả thực tế phụ thuộc CPU. Chỉ nên tối ưu sau khi đo.

### 14.2. Backoff

Một CAS loop có thể dùng backoff để giảm tốc độ retry khi tranh chấp cao. Ví dụ, luồng thất bại có thể chờ ngắn hoặc tăng dần khoảng chờ trước khi thử lại.

Backoff có thể giảm traffic và cải thiện throughput tổng thể, nhưng cũng có thể tăng độ trễ của một thao tác. Chính sách backoff cần phù hợp workload và môi trường lập lịch.

## 15. CAS và các primitive phần cứng

CAS ở cấp ngôn ngữ có thể được ánh xạ xuống nhiều cơ chế phần cứng.

- **x86/x86-64:** lệnh như CMPXCHG kết hợp tiền tố LOCK trong các trường hợp cần atomicity giữa các lõi.
- **AArch64:** có thể dùng lệnh CAS của Large System Extensions (LSE) hoặc cặp load-exclusive/store-exclusive như LDXR/STXR tùy CPU và biên dịch.
- **RISC-V:** có các thao tác atomic memory operation (AMO) và cặp LR/SC; khả năng CAS trực tiếp phụ thuộc extension được hỗ trợ.

LL/SC (Load-Linked/Store-Conditional) hoạt động khác CAS: luồng đọc một vị trí bằng load-linked, sau đó store-conditional chỉ thành công nếu vùng nhớ chưa bị sự kiện làm mất reservation theo quy tắc kiến trúc. Nó có thể thất bại dù giá trị đọc và giá trị hiện tại trông giống nhau, vì vậy vòng lặp retry là cần thiết.

Trình biên dịch và thư viện chuẩn chịu trách nhiệm chọn cách triển khai phù hợp với target. Không nên giả định một dòng C++ luôn tương ứng đúng một lệnh máy.

## 16. Atomic không phải lúc nào cũng lock-free ở phần cứng

Chuẩn C++ cho phép một số kiểu atomic được triển khai bằng khóa nội bộ nếu kiến trúc không có thao tác nguyên tử phù hợp cho kích thước hoặc kiểu dữ liệu đó.

Có thể kiểm tra:

~~~cpp
#include <atomic>
#include <iostream>

int main() {
    std::atomic<int> a{0};
    std::atomic<long long> b{0};

    std::cout << a.is_lock_free() << '\n';
    std::cout << b.is_lock_free() << '\n';
}
~~~

Kết quả phụ thuộc nền tảng và kiểu dữ liệu. C++ cũng có thuộc tính compile-time như is_always_lock_free cho một số trường hợp.

Một thuật toán chỉ thật sự đạt lock-free nếu các thao tác atomic mà nó dựa vào và toàn bộ đường đi thuật toán đáp ứng bảo đảm tiến triển đó. Nếu atomic nội bộ dùng mutex, không thể suy luận lock-free chỉ từ việc mã nguồn không gọi std::mutex.

## 17. Khi nào nên dùng CAS và khi nào nên dùng mutex?

CAS phù hợp khi:

- Cần cập nhật một trạng thái đơn giản có thể biểu diễn bằng một thao tác atomic.
- Có cấu trúc dữ liệu không khóa đã được phân tích và kiểm thử.
- Đo đạc cho thấy khóa tạo bottleneck trong workload cụ thể.
- Có thể xử lý retry, ABA, memory reclamation và memory ordering đúng cách.

Mutex thường phù hợp hơn khi:

- Một invariant trải qua nhiều biến hoặc nhiều bước.
- Đoạn tới hạn dài hoặc có logic phức tạp.
- Cần dễ đọc, dễ bảo trì và dễ chứng minh tính đúng.
- Tranh chấp cao khiến CAS loop retry liên tục.
- Luồng chờ có thể ngủ thay vì tiêu tốn CPU.

| Tiêu chí | CAS / atomic | Mutex |
|---|---|---|
| Phạm vi bảo vệ | Thường một đối tượng hoặc trạng thái được thiết kế riêng | Có thể bảo vệ invariant nhiều biến |
| Khi tranh chấp | Có thể retry và tiêu tốn CPU | Luồng chờ có thể bị block |
| Độ phức tạp | Dễ sai do memory order, ABA và reclamation | Thường đơn giản hơn |
| Tiến triển | Có thể lock-free nếu chứng minh được | Thường có thể block |
| Hiệu năng | Tốt với thao tác ngắn và tranh chấp phù hợp | Có thể tốt hơn khi đoạn tới hạn phức tạp hoặc contention cao |

Không nên chọn CAS chỉ vì nghe có vẻ hiện đại hoặc nhanh hơn. Hãy chọn cơ chế thể hiện rõ invariant, sau đó đo trên workload thật.

## 18. Các lỗi thường gặp khi viết thuật toán CAS

- **Không retry khi CAS thất bại:** bỏ qua cập nhật hoặc trả về kết quả sai.
- **Không dùng giá trị expected mới:** tính desired từ một giá trị đã cũ.
- **Dùng weak CAS một lần:** hiểu nhầm spurious failure thành trạng thái không khớp chắc chắn.
- **Chọn memory order quá yếu:** atomic flag thay đổi nhưng dữ liệu liên quan chưa được công bố.
- **Cho rằng atomic một biến bảo vệ nhiều biến:** invariant tổng thể vẫn có thể bị vi phạm.
- **Bỏ qua ABA:** con trỏ có thể quay về cùng địa chỉ sau khi cấu trúc đã thay đổi.
- **Giải phóng node quá sớm:** luồng khác vẫn có thể đang đọc node.
- **Dùng volatile thay atomic:** volatile không tạo đồng bộ giữa các luồng trong C++.
- **Giả định atomic luôn lock-free:** implementation có thể dùng khóa nội bộ.
- **Không đo contention:** CAS thất bại liên tục có thể làm hiệu năng tệ hơn mutex.

## 19. Quy trình thiết kế một cập nhật không khóa

Khi thiết kế thuật toán dựa trên CAS, có thể làm theo các bước:

1. Xác định invariant của cấu trúc dữ liệu và trạng thái cần cập nhật.
2. Chọn biến hoặc con trỏ làm điểm tuyến tính hóa.
3. Xác định giá trị expected, desired và điều kiện retry.
4. Chứng minh mỗi CAS thành công giữ invariant.
5. Chứng minh tiến triển: thất bại của một luồng có đồng nghĩa một luồng khác đã làm tiến triển không?
6. Chọn memory order và xác định quan hệ happens-before cần thiết.
7. Xử lý ABA và vòng đời bộ nhớ nếu có con trỏ.
8. Kiểm tra atomic type có lock-free trên nền tảng mục tiêu hay không nếu đó là yêu cầu.
9. Kiểm thử với nhiều luồng, lịch chạy khác nhau, tải cao và các tình huống cấp phát/thu hồi node.
10. Đo throughput, retry count, CPU time và tail latency; so sánh với mutex.

Các bài kiểm thử đồng thời có thể phát hiện lỗi nhưng không thay thế chứng minh. Một lỗi memory ordering hoặc ABA có thể chỉ xuất hiện trên kiến trúc hoặc lịch chạy hiếm gặp.

## 20. Ghi nhớ

- Atomic RMW kết hợp đọc, tính toán và ghi thành một thao tác nguyên tử.
- CAS chỉ cập nhật khi giá trị hiện tại bằng expected tại thời điểm thao tác.
- Khi CAS thất bại trong C++, expected được cập nhật bằng giá trị quan sát; weak CAS còn có thể thất bại giả.
- CAS loop thử lại khi có cập nhật cạnh tranh, nhưng retry có thể tốn CPU.
- Atomicity không tự cung cấp ordering; acquire/release tạo đồng bộ khi quan hệ đọc-ghi phù hợp.
- Lock-free bảo đảm tiến triển của toàn hệ thống, không bảo đảm mọi luồng đều thắng; wait-free mạnh hơn.
- Spinlock vẫn là khóa dù được cài bằng atomic.
- ABA có thể khiến CAS chấp nhận một trạng thái đã thay đổi rồi quay về cùng giá trị; tagged pointer và memory reclamation giúp xử lý.
- Cache coherence và false sharing có thể làm atomic operation tốn kém trên CPU đa lõi.
- Atomic của ngôn ngữ không nhất thiết lock-free ở phần cứng.
- CAS phù hợp với trạng thái đơn giản và thuật toán đã được chứng minh; mutex thường phù hợp với invariant phức tạp.


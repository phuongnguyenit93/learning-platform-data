# Truy cập đồng thời

## Giới thiệu CAS và yêu cầu về khả năng quan sát thay đổi bộ nhớ

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES (Cấu trúc dữ liệu)**, ta học cách tổ chức dữ liệu bằng mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Khi nhiều luồng cùng cập nhật một cấu trúc, ta cần bảo vệ bất biến và xác định rõ thời điểm thay đổi có hiệu lực. Mutex là một cách phổ biến để làm điều đó. Một cách khác là dùng thao tác nguyên tử như **compare-and-swap (CAS)** để cập nhật trạng thái có điều kiện.

CAS thường xuất hiện trong bộ đếm nguyên tử, cờ trạng thái, stack và queue không khóa. Tuy nhiên, cập nhật nguyên tử một biến chưa đủ để bảo đảm các dữ liệu khác được luồng khác nhìn thấy. Thiết kế đồng thời còn phải xác định **thứ tự bộ nhớ** (memory ordering): thao tác nào được phép quan sát thao tác nào, và khi nào một lần ghi tạo ra quan hệ đồng bộ với lần đọc ở luồng khác.

## 1. CAS là gì?

Compare-and-swap là thao tác nguyên tử có điều kiện. Nó so sánh giá trị hiện tại của một vị trí với giá trị mong đợi:

- Nếu giá trị hiện tại bằng giá trị mong đợi, CAS ghi giá trị mới vào vị trí đó và báo thành công.
- Nếu giá trị hiện tại khác giá trị mong đợi, CAS không ghi giá trị mới và báo thất bại; biến `expected` được cập nhật bằng giá trị đang quan sát được.

Có thể hình dung CAS như một phép cập nhật “chỉ khi trạng thái vẫn còn như ta đã đọc”. Việc so sánh và ghi được thực hiện như một đơn vị nguyên tử, vì vậy hai luồng không thể cùng thành công dựa trên một giá trị cũ giống nhau tại cùng một thời điểm tuyến tính hóa.

```text
CAS(vị_trí, expected, desired)
    nếu vị_trí == expected:
        vị_trí = desired
        trả về THÀNH_CÔNG
    ngược lại:
        expected = vị_trí
        trả về THẤT_BẠI
```

Ví dụ, trạng thái của một tác vụ có thể chuyển từ `PENDING` sang `RUNNING` đúng một lần. Nhiều luồng cùng thử chuyển trạng thái, nhưng chỉ một luồng có thể thay `PENDING` bằng `RUNNING`; các luồng còn lại thấy trạng thái đã đổi và thất bại.

### 1.1. CAS trong C++

`std::atomic` cung cấp hai phương thức CAS chính:

- `compare_exchange_strong(expected, desired)`: không được phép thất bại giả. Nếu trả về `false`, giá trị nguyên tử không bằng `expected` tại phép so sánh.
- `compare_exchange_weak(expected, desired)`: có thể thất bại giả (spurious failure), tức là trả về `false` dù giá trị hiện tại vẫn bằng `expected`. Vì vậy, nó thường được dùng trong vòng lặp thử lại.

Ví dụ chuyển trạng thái một lần:

```cpp
#include <atomic>

enum class State { pending, running, finished };
std::atomic<State> state{State::pending};

bool try_start() {
    State expected = State::pending;
    return state.compare_exchange_strong(
        expected,
        State::running,
        std::memory_order_acq_rel,
        std::memory_order_acquire
    );
}
```

Nếu CAS thành công, trạng thái chuyển từ `pending` sang `running`. Nếu thất bại, `expected` được ghi đè bằng trạng thái mà phép CAS đã quan sát. Ví dụ dùng `acq_rel` khi thành công và `acquire` khi thất bại; phần sau giải thích ý nghĩa của các thứ tự này.

### 1.2. Vòng lặp CAS

Khi cập nhật phụ thuộc vào giá trị hiện tại, luồng thường đọc giá trị, tính giá trị mới rồi thử CAS. Nếu có luồng khác thay đổi trước, CAS thất bại; luồng phải tính lại dựa trên giá trị mới.

```cpp
#include <atomic>

std::atomic<unsigned> counter{0};

void increment() {
    unsigned expected = counter.load(std::memory_order_relaxed);

    while (!counter.compare_exchange_weak(
        expected,
        expected + 1,
        std::memory_order_relaxed,
        std::memory_order_relaxed
    )) {
        // Khi thất bại, expected được cập nhật bằng giá trị hiện tại.
        // Vòng lặp sẽ tính lại expected + 1 rồi thử tiếp.
    }
}
```

Trong ví dụ này, `expected + 1` được tính lại ở mỗi vòng. Nếu một luồng khác đã tăng bộ đếm, CAS thất bại và cập nhật `expected`; lần thử kế tiếp dùng giá trị mới. `memory_order_relaxed` đủ vì bộ đếm chỉ cần cập nhật nguyên tử chính nó, không dùng để công bố dữ liệu khác.

Không được bỏ qua việc cập nhật `expected`. Nếu sau khi CAS thất bại, chương trình tiếp tục thử với giá trị cũ được lưu ở một biến khác, nó có thể lặp vô ích hoặc ghi đè logic dựa trên trạng thái đã lỗi thời.

### 1.3. CAS không phải phép toán miễn phí

CAS là một thao tác nguyên tử ở mức mô hình bộ nhớ, nhưng chi phí phụ thuộc vào kiến trúc, kiểu dữ liệu và mức tranh chấp. Nhiều luồng liên tục cập nhật cùng một biến có thể làm cache line chứa biến đó di chuyển qua lại giữa các lõi. Khi tranh chấp cao, vòng lặp CAS phải thử lại nhiều lần và có thể tốn CPU hơn một mutex.

Không phải mọi kiểu `std::atomic<T>` đều được triển khai lock-free trên mọi nền tảng. Nếu ứng dụng phụ thuộc vào thuộc tính này, hãy kiểm tra `is_lock_free()` hoặc `std::atomic<T>::is_always_lock_free` khi phù hợp. Dùng CAS không tự động có nghĩa toàn bộ thuật toán là lock-free.

## 2. Vì sao atomicity chưa đủ?

Giả sử luồng A ghi một đối tượng rồi đặt cờ `ready = true`; luồng B đợi cờ rồi đọc đối tượng. Ta muốn bảo đảm rằng khi B nhìn thấy `ready == true`, nó cũng nhìn thấy các trường dữ liệu mà A đã ghi trước đó.

Nếu cờ chỉ được cập nhật bằng thao tác nguyên tử relaxed, bản thân cờ không tạo quan hệ đồng bộ để công bố các lần ghi khác. CPU và trình biên dịch được phép sắp xếp lại một số thao tác theo những quy tắc của mô hình bộ nhớ; do đó, tính nguyên tử của cờ không tự bảo đảm khả năng quan sát dữ liệu đi kèm.

Ta cần phân biệt ba thuộc tính:

- **Atomicity (tính nguyên tử):** thao tác trên đối tượng nguyên tử không bị quan sát như một nửa cập nhật. Các luồng không thấy một giá trị được tạo từ việc ghi dở dang của thao tác đó.
- **Visibility (khả năng quan sát):** khi một luồng công bố dữ liệu, luồng khác có thể quan sát các lần ghi đã được công bố theo quan hệ đồng bộ được mô hình bộ nhớ bảo đảm.
- **Ordering (thứ tự):** xác định những thao tác nào phải được quan sát trước hoặc sau những thao tác khác. Thứ tự này giới hạn việc di chuyển thao tác của trình biên dịch và bộ xử lý trong phạm vi mô hình bộ nhớ.

Một biến atomic có thể được cập nhật nguyên tử nhưng không công bố đúng các biến không nguyên tử khác. Muốn dùng atomic làm tín hiệu đồng bộ, cần chọn memory order phù hợp.

## 3. Mô hình bộ nhớ C++ và quan hệ happens-before

C++ mô tả đồng bộ bằng các quan hệ trong mô hình bộ nhớ trừu tượng, thay vì yêu cầu lập trình viên dựa vào chi tiết cache hoặc lệnh máy của một CPU cụ thể.

### 3.1. Sequenced-before và happens-before

Trong một luồng, thứ tự thực thi được mô tả bằng quan hệ **sequenced-before**. Nếu thao tác A được sắp trước thao tác B trong cùng luồng, A sequenced-before B.

Giữa các luồng, một số thao tác nguyên tử hoặc khóa có thể tạo quan hệ **synchronizes-with**. Quan hệ này kết hợp với sequenced-before để tạo **happens-before**. Nếu một lần ghi vào dữ liệu thông thường happens-before lần đọc tương ứng, luồng đọc được bảo đảm quan sát dữ liệu theo quy tắc của mô hình bộ nhớ.

Ví dụ công bố một đối tượng chỉ đọc sau khi khởi tạo:

```cpp
#include <atomic>
#include <string>

struct Payload {
    int id;
    std::string message;
};

Payload payload;
std::atomic<bool> ready{false};

// Luồng A: writer
void publish() {
    payload.id = 42;
    payload.message = "da khoi tao";
    ready.store(true, std::memory_order_release);
}

// Luồng B: reader
void consume() {
    while (!ready.load(std::memory_order_acquire)) {
        // Chờ writer công bố dữ liệu.
    }

    // Đọc payload sau khi acquire quan sát giá trị true được release.
    use(payload.id, payload.message);
}
```

Ví dụ giả định chỉ có một lần công bố: writer hoàn tất mọi lần ghi vào `payload` trước khi lưu `true`, và không sửa `payload` sau đó; reader chỉ đọc sau khi vòng lặp quan sát `true`. Lần `store` release đồng bộ với lần `load` acquire đọc giá trị được công bố. Các lần ghi `payload` sequenced-before store release, nên chúng happens-before các lần đọc `payload` sau load acquire. Vì thế, các trường không nguyên tử có thể được đọc an toàn trong giao thức một lần công bố này.

Nếu writer tiếp tục sửa `payload` trong lúc reader đọc, hoặc có nhiều writer/reader với giao thức khác, ví dụ trên không còn đủ. Khi đó cần thêm khóa, phiên bản bất biến, hoặc một giao thức atomic được thiết kế đầy đủ để bảo vệ vòng đời và các lần cập nhật.

### 3.2. Release và acquire

**Release** thường được dùng ở phía công bố dữ liệu. Những thao tác trước release trong cùng luồng không thể bị quan sát như xảy ra sau thao tác công bố theo quan hệ đồng bộ được bảo đảm.

**Acquire** thường được dùng ở phía nhận dữ liệu. Những thao tác sau acquire không được quan sát như xảy ra trước acquire nếu acquire đồng bộ với release tương ứng.

Khi một thao tác acquire đọc giá trị được ghi bởi thao tác release (hoặc thuộc release sequence thích hợp), hai thao tác tạo quan hệ synchronizes-with. Đây là mắt xích để dữ liệu thông thường được ghi trước release trở nên khả kiến sau acquire.

```mermaid
sequenceDiagram
    participant A as Luồng A (writer)
    participant B as Luồng B (reader)
    A->>A: Ghi payload.id và payload.message
    A->>B: ready.store(true, release)
    B->>B: ready.load(acquire) đọc được true
    Note over A,B: Release synchronizes-with acquire
    B->>B: Đọc payload đã được công bố
```

Release/acquire không phải là “đẩy toàn bộ cache xuống RAM” hay “đọc trực tiếp từ RAM”. Đây là quy tắc đồng bộ của mô hình bộ nhớ; phần cứng có thể thực hiện bằng lệnh phù hợp, hàng rào bộ nhớ hoặc cơ chế khác tùy kiến trúc.

## 4. Các memory order trong C++

Các thao tác trên `std::atomic` có thể chỉ định thứ tự bộ nhớ. Lựa chọn càng yếu thường cho phép tối ưu nhiều hơn, nhưng đòi hỏi người viết hiểu rõ quan hệ cần thiết.

| Memory order | Ý nghĩa chính | Trường hợp thường dùng |
|---|---|---|
| `memory_order_relaxed` | Bảo đảm tính nguyên tử và thứ tự sửa đổi riêng của đối tượng atomic; không tạo đồng bộ với thao tác khác | Bộ đếm thống kê, số thứ tự không dùng để công bố dữ liệu |
| `memory_order_release` | Công bố các thao tác trước đó trong luồng | Store cờ báo dữ liệu đã sẵn sàng |
| `memory_order_acquire` | Nhận dữ liệu đã được công bố bởi release tương ứng | Load cờ rồi đọc dữ liệu được công bố |
| `memory_order_acq_rel` | Kết hợp acquire và release trên một thao tác đọc-sửa-ghi nguyên tử | CAS hoặc `fetch_add` vừa nhận trạng thái trước, vừa công bố trạng thái mới |
| `memory_order_seq_cst` | Có ngữ nghĩa acquire/release phù hợp với thao tác và tham gia một thứ tự tổng thể nhất quán cho các thao tác seq_cst | Lựa chọn mặc định dễ suy luận khi chưa có lý do tối ưu yếu hơn |

`memory_order_consume` có trong tiêu chuẩn nhưng việc triển khai và sử dụng thực tế phức tạp; mã mới thường ưu tiên acquire khi cần quan hệ nhận dữ liệu.

### 4.1. Relaxed vẫn là atomic

Với `memory_order_relaxed`, mọi lần đọc/ghi atomic vẫn tuân theo tính nguyên tử và thứ tự sửa đổi (modification order) riêng của đối tượng đó. Hai luồng không thấy một lần ghi atomic bị xé thành nhiều phần. Tuy nhiên, relaxed không tạo happens-before cho các biến khác.

Ví dụ bộ đếm ở phần CAS dùng relaxed là hợp lệ nếu giá trị đếm chỉ được dùng để thống kê và không làm tín hiệu rằng dữ liệu khác đã sẵn sàng. Nếu một luồng đọc bộ đếm rồi dựa vào đó để truy cập vùng dữ liệu được luồng khác khởi tạo, cần thêm giao thức đồng bộ.

### 4.2. Acquire và release không nhất thiết đi theo cặp trên cùng một lệnh

Một store release thường được kết hợp với load acquire trên cùng đối tượng atomic. Acquire phải đọc giá trị được công bố hoặc giá trị thuộc release sequence tương ứng để hình thành quan hệ đồng bộ. Chỉ đặt một thao tác acquire ở đâu đó trong chương trình mà không có quan hệ đọc/ghi phù hợp thì chưa đủ.

Một thao tác đọc-sửa-ghi như CAS có thể vừa nhận trạng thái cũ bằng acquire, vừa công bố trạng thái mới bằng release. Khi cần cả hai chiều, dùng `memory_order_acq_rel` cho lần CAS thành công. Khi CAS thất bại, nó chỉ thực hiện một lần đọc; memory order của nhánh thất bại không được là release hoặc acq_rel.

### 4.3. Sequential consistency

`memory_order_seq_cst` cung cấp một thứ tự tổng thể duy nhất cho các thao tác seq_cst, bên cạnh các bảo đảm acquire/release thích hợp. Điều này giúp suy luận dễ hơn trong nhiều ví dụ đồng thời. Nó không có nghĩa mọi thao tác trong toàn bộ chương trình tự động được sắp thứ tự tuần tự; các thao tác không atomic và thao tác dùng memory order yếu hơn vẫn cần phân tích theo quy tắc riêng.

Các hàm atomic không chỉ định memory order thường mặc định dùng `memory_order_seq_cst`. Đây là lựa chọn dễ hiểu khi bắt đầu, nhưng nếu cần tối ưu, hãy giảm thứ tự chỉ sau khi xác định rõ dữ liệu nào được công bố và quan hệ happens-before nào cần giữ.

## 5. Memory order của CAS

Các overload của CAS cho phép chỉ định memory order khi thành công và khi thất bại:

```cpp
bool compare_exchange_weak(
    T& expected,
    T desired,
    std::memory_order success_order,
    std::memory_order failure_order
);
```

Hai nhánh có ý nghĩa khác nhau:

- **Thành công:** CAS thực hiện thao tác đọc-sửa-ghi. Có thể dùng relaxed, release, acquire, acq_rel hoặc seq_cst tùy nhu cầu.
- **Thất bại:** không có ghi mới; CAS chỉ trả về giá trị hiện tại vào `expected`. Vì vậy failure order chỉ được là relaxed, acquire hoặc seq_cst; không được là release hay acq_rel và không được mạnh hơn success order theo các giới hạn của tiêu chuẩn.

Một số cặp thường dùng:

| Success order | Failure order hợp lệ, thường gặp |
|---|---|
| relaxed | relaxed |
| release | relaxed |
| acquire | relaxed hoặc acquire |
| acq_rel | relaxed hoặc acquire |
| seq_cst | relaxed, acquire hoặc seq_cst |

Ví dụ cập nhật một trạng thái và nhận dữ liệu được công bố bởi thao tác trước:

```cpp
std::atomic<int> state{0};

bool try_claim() {
    int expected = 0;
    return state.compare_exchange_strong(
        expected,
        1,
        std::memory_order_acq_rel,
        std::memory_order_acquire
    );
}
```

Ở đây success dùng acq_rel để thao tác vừa có thể nhận trạng thái được công bố trước đó, vừa công bố trạng thái mới. Failure dùng acquire vì luồng thất bại có thể cần đọc trạng thái mà luồng khác vừa công bố. Nếu nhánh thất bại chỉ cần biết CAS không thành công mà không đọc dữ liệu đi kèm, relaxed có thể đủ.

## 6. CAS làm điểm tuyến tính hóa

Trong một cấu trúc dữ liệu đồng thời, ta cần xác định **điểm tuyến tính hóa** (linearization point): thời điểm một thao tác được xem là có hiệu lực trong lịch sử trừu tượng của cấu trúc.

Với bộ đếm CAS, điểm tuyến tính hóa là lần CAS thành công. Các lần CAS thất bại chưa thay đổi giá trị và chỉ khiến luồng thử lại. Với thao tác chuyển trạng thái từ `PENDING` sang `RUNNING`, CAS thành công là thời điểm một worker giành quyền xử lý tác vụ.

Điểm tuyến tính hóa giúp chứng minh rằng các thao tác đồng thời có thể được xem như đã xảy ra theo một thứ tự tuần tự hợp lệ. Nhưng nó không tự giải quyết mọi vấn đề về dữ liệu phụ. Nếu CAS thay con trỏ đầu stack, thuật toán còn phải bảo đảm nút được trỏ tới vẫn còn tồn tại và các trường của nút đã được công bố đúng cách.

## 7. ABA và vòng đời dữ liệu

Một lỗi nổi tiếng trong thuật toán CAS dùng con trỏ là **ABA**. Giả sử luồng A đọc con trỏ đầu stack có giá trị địa chỉ `A`. Luồng B lấy nút đó ra, giải phóng nó, rồi một lần cấp phát khác tạo nút mới đúng tại địa chỉ `A`. Khi luồng A tiếp tục, phép so sánh con trỏ chỉ thấy địa chỉ vẫn là `A` và có thể thành công dù đối tượng tại địa chỉ đó đã thay đổi.

Ví dụ chuỗi trạng thái:

```text
Luồng A: đọc head = A, tạm dừng
Luồng B: head A -> B -> A (địa chỉ A được tái sử dụng)
Luồng A: CAS(head, A, next_cũ) thành công
          nhưng next_cũ có thể không còn hợp lệ
```

Một số cách xử lý:

- **Tagged pointer / version counter:** ghép con trỏ với số phiên bản tăng sau mỗi thay đổi; CAS so sánh cả địa chỉ lẫn phiên bản. Cần kiểm tra độ rộng bộ đếm và khả năng tràn.
- **Hazard pointer:** luồng công bố những nút nó đang có thể truy cập; nút chỉ được giải phóng khi không còn hazard pointer nào trỏ tới nó.
- **Epoch-based reclamation:** trì hoãn giải phóng nút cho đến khi các luồng đang ở epoch cũ đã rời vùng truy cập.
- **Reference counting:** quản lý số tham chiếu để trì hoãn hủy đối tượng, nhưng cần xử lý an toàn việc tăng/giảm tham chiếu và các chu trình tham chiếu nếu có.

ABA và use-after-free là hai vấn đề liên quan nhưng khác nhau. Tagged pointer giúp phát hiện một số thay đổi trạng thái; nó không tự bảo đảm vùng nhớ chưa bị giải phóng trong lúc luồng đang đọc. Quản lý vòng đời đối tượng vẫn là phần bắt buộc của cấu trúc lock-free.

## 8. Từ CAS đến cấu trúc dữ liệu lock-free

CAS là một công cụ để xây dựng cấu trúc không dùng khóa, nhưng một vòng lặp CAS chưa đủ để kết luận thuật toán có tiến triển lock-free.

- **Obstruction-free:** một thao tác hoàn tất nếu được chạy một mình đủ lâu.
- **Lock-free:** trong một khoảng hữu hạn, hệ thống bảo đảm ít nhất một luồng hoàn tất thao tác; một luồng cụ thể vẫn có thể phải thử lại nhiều lần.
- **Wait-free:** mọi thao tác của từng luồng đều hoàn tất trong một số bước bị chặn trên, bất kể các luồng khác hoạt động thế nào.

Vòng lặp CAS có thể khiến một luồng đói (starvation) nếu các luồng khác liên tục thắng. Khi tranh chấp cao, có thể cần backoff, chia nhỏ dữ liệu hoặc dùng mutex nếu thông lượng tổng thể tốt hơn. Một số kiểu atomic cũng có thể không lock-free trên nền tảng đích.

### 8.1. Ví dụ cập nhật phần tử trong stack

Một stack đơn giản có thể giữ con trỏ `head`. Khi `push`, luồng tạo nút mới, đặt `next` trỏ đến head đã đọc rồi dùng CAS để thay head. Nếu CAS thất bại, head đã thay đổi; luồng cập nhật `next` và thử lại.

```cpp
struct Node {
    int value;
    Node* next;
};

std::atomic<Node*> head{nullptr};

void push(Node* node) {
    Node* expected = head.load(std::memory_order_relaxed);
    do {
        node->next = expected;
    } while (!head.compare_exchange_weak(
        expected,
        node,
        std::memory_order_release,
        std::memory_order_relaxed
    ));
}
```

CAS thành công là điểm tuyến tính hóa của `push`. Release công bố nội dung `node` và liên kết `next` đã được ghi trước khi node trở thành head. Một luồng đọc head bằng acquire có thể nhìn thấy các trường đã được công bố.

Đây chỉ là minh họa cho thao tác `push`, chưa phải một stack hoàn chỉnh an toàn để dùng trong ứng dụng. `pop` cần xử lý ABA và việc thu hồi nút; không được `delete` một nút khi luồng khác có thể vẫn đang đọc nó. Cũng cần xác định quy tắc sở hữu nút, xử lý ngoại lệ và memory order của toàn bộ thuật toán.

## 9. Chọn CAS, atomic hay mutex?

| Nhu cầu | Lựa chọn có thể phù hợp | Lý do và giới hạn |
|---|---|---|
| Bộ đếm độc lập, không công bố dữ liệu khác | `fetch_add` hoặc CAS với relaxed | Chỉ cần cập nhật nguyên tử biến đếm |
| Công bố dữ liệu đã khởi tạo một lần | Store release và load acquire | Tạo quan hệ đồng bộ để reader nhìn thấy dữ liệu được công bố |
| Chuyển trạng thái nếu trạng thái cũ chưa đổi | CAS strong hoặc weak | So sánh và thay đổi như một thao tác nguyên tử |
| Cập nhật phụ thuộc giá trị hiện tại | Vòng lặp CAS | Đọc lại và tính lại khi có cạnh tranh |
| Bảo vệ nhiều trường phải đổi cùng nhau | Mutex thường dễ kiểm chứng hơn | Một khóa bảo vệ bất biến tổng thể và nhiều trường dữ liệu |
| Cấu trúc con trỏ lock-free | CAS cùng cơ chế quản lý vòng đời | Cần giải quyết ABA, thu hồi nút, memory ordering và tiến triển |

Đừng dùng CAS chỉ vì nó có vẻ nhanh hơn mutex. Nếu thao tác cập nhật nhiều trường hoặc cần gọi hàm có thể ném ngoại lệ, mutex thường đơn giản hơn. Nếu dùng CAS, hãy xác định chính xác đối tượng atomic nào là nguồn trạng thái chuẩn, điểm tuyến tính hóa ở đâu, dữ liệu phụ được công bố như thế nào và ai chịu trách nhiệm giải phóng bộ nhớ.

## 10. Lỗi thường gặp khi dùng CAS và memory order

1. **Nghĩ CAS bảo vệ mọi dữ liệu liên quan:** CAS chỉ nguyên tử đối với đối tượng atomic được thao tác. Các biến khác cần giao thức đồng bộ riêng.
2. **Dùng relaxed để công bố dữ liệu:** relaxed không tạo synchronizes-with với reader; dữ liệu không nguyên tử có thể vẫn bị data race.
3. **Quên `expected` bị cập nhật khi thất bại:** lần thử tiếp theo phải dựa trên giá trị mới, không dựa vào bản sao cũ.
4. **Không xử lý spurious failure của weak CAS:** `compare_exchange_weak` cần được đặt trong vòng lặp khi thất bại không có nghĩa trạng thái chắc chắn đã đổi.
5. **Dùng failure order là release hoặc acq_rel:** nhánh thất bại chỉ đọc, nên các thứ tự này không hợp lệ.
6. **Cho rằng acquire luôn đồng bộ với bất kỳ release nào:** acquire phải đọc giá trị được công bố hoặc release sequence tương ứng trên cùng đối tượng atomic.
7. **Bỏ qua ABA và use-after-free:** CAS con trỏ không tự bảo vệ vòng đời nút.
8. **Cho rằng atomic luôn lock-free:** cần kiểm tra thuộc tính của kiểu và nền tảng nếu đó là yêu cầu thiết kế.
9. **Tối ưu memory order quá sớm:** chọn sai thứ tự có thể tạo lỗi rất khó tái hiện. Bắt đầu bằng seq_cst hoặc giao thức đơn giản, rồi tối ưu sau khi đã chứng minh và đo đạc.
10. **Dùng spin loop vô hạn trong mọi trường hợp:** nếu luồng khác bị tạm dừng hoặc tranh chấp cao, vòng lặp có thể đốt CPU. Cân nhắc backoff hoặc cơ chế chờ có khóa.

## 11. Cách kiểm thử và suy luận

Khi kiểm tra mã CAS, hãy xác minh theo từng lớp:

1. **Giá trị:** CAS thành công trong điều kiện nào? Khi thất bại, `expected` nhận giá trị gì? Có trường hợp tràn hoặc trạng thái không hợp lệ không?
2. **Điểm tuyến tính hóa:** thao tác được xem là có hiệu lực ở lần CAS thành công nào? Có đường thoát nào báo thành công dù CAS không thành công không?
3. **Đồng bộ:** dữ liệu nào được ghi trước release? Reader nào acquire? Acquire có thực sự đọc giá trị thuộc release sequence cần thiết không?
4. **Vòng đời:** đối tượng được cấp phát, công bố, lấy ra và giải phóng ở đâu? Có luồng nào còn giữ con trỏ khi đối tượng bị hủy không?
5. **Tiến triển:** một luồng có thể thử lại vô hạn không? Có deadlock, starvation hoặc spin quá mức không?
6. **Hiệu năng:** đo số lần retry, thông lượng và độ trễ với số luồng khác nhau; so sánh với mutex trên tải thực tế.

ThreadSanitizer có thể phát hiện nhiều data race nhưng không chứng minh memory order đúng hoặc thuật toán lock-free luôn tiến triển. Stress test cũng không bao phủ mọi lịch xen kẽ. Với cấu trúc phức tạp, cần kiểm tra lịch sử thao tác, mô hình hóa các trạng thái và xem xét chứng minh tính tuyến tính hóa.

## 12. Quy trình thiết kế

Khi dùng CAS trong cấu trúc dữ liệu, hãy đi theo trình tự:

1. Xác định biến atomic đại diện cho trạng thái nào và bất biến liên quan.
2. Viết thao tác tuần tự mong muốn trước, rồi xác định điều kiện để một cập nhật được phép xảy ra.
3. Xác định điểm tuyến tính hóa là CAS thành công nào.
4. Quy định rõ cách xử lý CAS thất bại, giá trị `expected` mới và khả năng thất bại giả của weak CAS.
5. Liệt kê dữ liệu phụ cần được công bố; chọn relaxed, release/acquire, acq_rel hoặc seq_cst theo quan hệ happens-before cần có.
6. Kiểm tra vòng đời đối tượng, ABA và cơ chế thu hồi bộ nhớ nếu dùng con trỏ.
7. Đánh giá thuộc tính lock-free và nguy cơ starvation; không suy ra tiến triển chỉ từ việc có CAS.
8. Kiểm thử và đo đạc dưới tải đại diện, so sánh với giải pháp dùng mutex.

CAS giải quyết việc cập nhật có điều kiện trên một đối tượng atomic. Memory ordering giải quyết cách các luồng công bố và quan sát những thay đổi liên quan. Hai phần phải được thiết kế cùng nhau: một CAS đúng về giá trị vẫn có thể nằm trong giao thức công bố dữ liệu sai, và một giao thức release/acquire đúng vẫn không cứu được cấu trúc có lỗi vòng đời hoặc ABA. Khi hiểu rõ bất biến, điểm tuyến tính hóa và quan hệ happens-before, ta mới có thể lựa chọn CAS một cách an toàn cho cấu trúc dữ liệu đồng thời.

# Thứ tự bộ nhớ, hàng rào bộ nhớ và quan hệ với cơ chế đồng bộ

Trong hệ thống nhiều lõi, hai luồng có thể cùng truy cập dữ liệu nhưng không nhất thiết quan sát các thao tác đọc và ghi theo đúng thứ tự xuất hiện trong mã nguồn. Trình biên dịch có thể sắp xếp lại lệnh để tối ưu, còn CPU có thể thực thi ngoài thứ tự và giữ các thao tác ghi trong bộ đệm trước khi chúng được quan sát ở lõi khác. Vì vậy, một luồng đã ghi dữ liệu chưa có nghĩa là luồng khác chắc chắn nhìn thấy dữ liệu đó theo đúng thứ tự mà lập trình viên dự kiến.

Bài học này thuộc module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, nơi người học kết nối cách CPU, bộ nhớ và hệ điều hành vận hành để giải thích các vấn đề về đồng bộ, hiệu năng và độ tin cậy. Ta sẽ tìm hiểu thứ tự bộ nhớ (*memory ordering*), hàng rào bộ nhớ (*memory fence/barrier*) và cách các bảo đảm này phối hợp với mutex, phép toán atomic cùng những cơ chế đồng bộ khác.

Sau bài học, người học có thể:

- Giải thích vì sao thứ tự thao tác trong mã nguồn có thể khác thứ tự mà luồng khác quan sát được.
- Phân biệt tính nhất quán bộ nhớ, tính nhất quán bộ nhớ đệm, tính nguyên tử và thứ tự bộ nhớ.
- Mô tả vai trò của hàng rào bộ nhớ và phân biệt hàng rào trình biên dịch với hàng rào phần cứng.
- Đọc và lựa chọn các mức thứ tự bộ nhớ phổ biến của thao tác atomic.
- Giải thích vì sao mutex và các cơ chế đồng bộ tạo ra cả loại trừ tương hỗ lẫn quan hệ thứ tự cần thiết.

## 1. Vì sao thứ tự bộ nhớ quan trọng?

Trong một chương trình đơn luồng, trình biên dịch và CPU được phép thay đổi cách thực thi nếu kết quả quan sát được vẫn tương đương với chương trình theo mô hình ngôn ngữ. Quy tắc này giúp tận dụng pipeline, thực thi ngoài thứ tự, dự đoán nhánh và các tối ưu hóa khác.

Khi có nhiều luồng, thứ tự quan sát trở thành một phần của tính đúng đắn. Ví dụ, luồng A ghi nội dung vào một vùng dữ liệu rồi bật cờ báo sẵn sàng. Luồng B kiểm tra cờ và đọc vùng dữ liệu. Ý định thường là: nếu B nhìn thấy cờ đã bật, B cũng phải nhìn thấy nội dung mà A đã ghi trước đó. Nếu không có quan hệ đồng bộ thích hợp, giả định này không được bảo đảm.

Một thao tác bộ nhớ có thể đi qua thanh ghi, bộ đệm ghi (*store buffer*), các mức cache và bộ nhớ chính. Những thành phần này giúp CPU giảm độ trễ, nhưng khiến việc quan sát thao tác từ lõi khác phức tạp hơn. Ngoài phần cứng, trình biên dịch cũng có thể đổi thứ tự các thao tác khi điều đó vẫn hợp lệ theo mô hình bộ nhớ của ngôn ngữ.

Ba khái niệm cần tách biệt:

| Khái niệm | Ý nghĩa |
|---|---|
| Thứ tự chương trình (*program order*) | Thứ tự các thao tác trong chương trình theo mô hình trừu tượng của ngôn ngữ. |
| Thứ tự thực thi (*execution order*) | Thứ tự CPU thực sự phát hành hoặc hoàn tất các lệnh bên trong bộ xử lý. |
| Thứ tự quan sát (*observed order*) | Thứ tự mà một luồng hoặc bộ xử lý khác có thể suy ra từ các giá trị nó đọc được. |

Ba thứ tự này không nhất thiết trùng nhau. Mô hình bộ nhớ của ngôn ngữ và kiến trúc xác định những cách quan sát nào được phép, đồng thời xác định các thao tác đồng bộ cần thiết để giới hạn chúng.

## 2. Thứ tự bộ nhớ và mô hình bộ nhớ

**Thứ tự bộ nhớ** là tập hợp các ràng buộc về cách các thao tác đọc và ghi được phép xuất hiện đối với những luồng khác. Nó trả lời câu hỏi: khi một luồng thực hiện nhiều thao tác bộ nhớ, luồng khác được phép quan sát chúng theo những thứ tự nào?

**Mô hình bộ nhớ** (*memory model*) là bộ quy tắc chính thức mô tả hành vi đó. Mô hình bộ nhớ của ngôn ngữ lập trình quy định ý nghĩa của các thao tác đồng thời ở cấp chương trình. Kiến trúc CPU cũng có mô hình bộ nhớ riêng, quy định những thứ tự mà phần cứng bảo đảm. Trình biên dịch phải ánh xạ các bảo đảm của ngôn ngữ xuống những lệnh phù hợp với kiến trúc đang chạy.

Một khái niệm trung tâm là quan hệ **happens-before**. Nếu thao tác A *happens-before* thao tác B, chương trình có một quan hệ thứ tự được mô hình bộ nhớ công nhận từ A đến B. Quan hệ này có thể đến từ thứ tự trong cùng một luồng hoặc từ một thao tác đồng bộ giữa các luồng. Nó giúp lập trình viên suy luận về khả năng nhìn thấy dữ liệu mà không phải dựa vào thời điểm vật lý của từng lần ghi xuống RAM.

Ví dụ, nếu luồng A ghi `payload` rồi thực hiện thao tác phát hành (*release*) trên một biến atomic; luồng B đọc được giá trị đó bằng thao tác tiếp nhận (*acquire*), thì các thao tác ghi trước release có thể được bảo đảm nhìn thấy sau acquire. Quan hệ này được gọi là **synchronizes-with**; kết hợp với thứ tự trong từng luồng, nó tạo ra quan hệ happens-before.

### Nhất quán cache không đồng nghĩa với thứ tự bộ nhớ

Giao thức nhất quán cache (*cache coherence*) giúp các lõi duy trì một quan điểm nhất quán về các lần ghi vào cùng một vị trí bộ nhớ hoặc cùng một dòng cache. Tuy nhiên, điều đó không tự động bảo đảm thứ tự mong muốn giữa các vị trí bộ nhớ khác nhau.

Chẳng hạn, một lõi có thể ghi biến `data` rồi ghi biến `ready`. Việc các lõi cuối cùng thống nhất giá trị của từng biến không tự nó chứng minh rằng một lõi đọc thấy `ready = true` cũng sẽ đọc thấy giá trị mới của `data`. Muốn suy luận về thứ tự giữa hai vị trí, chương trình cần dùng các quy tắc đồng bộ và thứ tự bộ nhớ phù hợp.

## 3. Hàng rào bộ nhớ là gì?

**Hàng rào bộ nhớ** (*memory fence* hoặc *memory barrier*) là thao tác đặt ràng buộc thứ tự lên các thao tác đọc và ghi xung quanh nó. Hàng rào giới hạn việc trình biên dịch hoặc CPU sắp xếp lại các thao tác vượt qua một ranh giới nhất định, theo mức bảo đảm mà hàng rào cung cấp.

Có thể hình dung hàng rào như một mốc trong luồng thao tác:

```text
Các thao tác bộ nhớ phía trước
             |
             v
       [ HÀNG RÀO ]
             |
             v
Các thao tác bộ nhớ phía sau
```

Hình minh họa này chỉ thể hiện ý tưởng về ràng buộc thứ tự. Nó không có nghĩa mọi dữ liệu trước hàng rào đều được ghi ngay xuống RAM, mọi cache đều bị xóa, hay toàn bộ lệnh CPU trước đó nhất thiết đã hoàn tất theo cùng một cơ chế trên mọi kiến trúc.

Một số loại ràng buộc thường gặp:

- **Acquire fence**: ngăn các thao tác đọc/ghi phía sau bị đưa lên trước ranh giới acquire theo những quy tắc của mô hình bộ nhớ.
- **Release fence**: ngăn các thao tác đọc/ghi phía trước bị đưa xuống sau ranh giới release.
- **Full fence**: đặt ràng buộc mạnh hơn theo cả hai phía; chi phí và ý nghĩa chính xác phụ thuộc kiến trúc, API và mô hình bộ nhớ đang dùng.

Tên gọi và cách ánh xạ của từng loại có thể khác nhau giữa ngôn ngữ, thư viện và kiến trúc. Vì vậy, không nên suy ra rằng một lệnh fence cụ thể có cùng hành vi hoặc cùng chi phí trên mọi CPU.

### Hàng rào trình biên dịch và hàng rào phần cứng

Hai lớp thường bị nhầm lẫn:

| Loại | Tác dụng chính | Giới hạn |
|---|---|---|
| Hàng rào trình biên dịch (*compiler barrier*) | Hạn chế trình biên dịch di chuyển các thao tác qua ranh giới khi tối ưu mã. | Tự nó không nhất thiết tạo ra ràng buộc thứ tự giữa các lõi ở cấp CPU. |
| Hàng rào phần cứng (*hardware fence*) | Yêu cầu CPU áp dụng ràng buộc thứ tự theo kiến trúc. | Không tự cung cấp toàn bộ ngữ nghĩa đồng bộ cấp ngôn ngữ, quyền sở hữu dữ liệu hay loại trừ tương hỗ. |

Một API đồng bộ ở cấp ngôn ngữ hoặc thư viện thường phải kết hợp đúng các ràng buộc của trình biên dịch và phần cứng. Trong mã ứng dụng, nên ưu tiên mutex, atomic và API đồng bộ chuẩn của ngôn ngữ thay vì tự phát hành lệnh fence phụ thuộc kiến trúc.

## 4. Các mức thứ tự bộ nhớ của thao tác atomic

Thao tác **atomic** (*nguyên tử*) bảo đảm thao tác trên đối tượng được quan sát như một đơn vị không bị xen vào giữa theo cách trái với quy tắc của mô hình bộ nhớ. Tuy nhiên, tính nguyên tử và thứ tự bộ nhớ là hai vấn đề khác nhau: một thao tác có thể nguyên tử nhưng vẫn không tạo ra thứ tự cần thiết cho những biến khác.

Trong C++, các mức `std::memory_order` thường dùng gồm:

| Mức | Bảo đảm chính | Trường hợp sử dụng điển hình |
|---|---|---|
| `memory_order_relaxed` | Bảo đảm tính nguyên tử và các yêu cầu nhất quán riêng của đối tượng atomic, nhưng không tạo quan hệ đồng bộ cho dữ liệu khác. | Bộ đếm thống kê độc lập, khi không dùng nó để công bố dữ liệu liên quan. |
| `memory_order_acquire` | Với thao tác đọc atomic, tạo phía tiếp nhận của quan hệ đồng bộ khi đọc giá trị được phát hành phù hợp. Các thao tác sau acquire không được quan sát như thể xảy ra trước acquire. | Đọc cờ hoặc trạng thái để tiếp nhận dữ liệu đã được công bố. |
| `memory_order_release` | Với thao tác ghi atomic, tạo phía phát hành. Các thao tác trước release được sắp thứ tự trước thao tác phát hành. | Công bố rằng dữ liệu đã được chuẩn bị xong. |
| `memory_order_acq_rel` | Kết hợp acquire và release trên một thao tác đọc-sửa-ghi atomic. | Cập nhật trạng thái atomic cần vừa tiếp nhận trạng thái cũ vừa phát hành trạng thái mới. |
| `memory_order_seq_cst` | Có ngữ nghĩa acquire/release phù hợp với loại thao tác và thêm một thứ tự toàn phần chung cho các thao tác seq_cst, nhất quán với quan hệ happens-before. | Khi cần mô hình dễ suy luận hơn và chưa có lý do để dùng mức yếu hơn. |

Không phải mọi mức đều hợp lệ cho mọi loại thao tác. Ví dụ, thao tác load không dùng `memory_order_release`; thao tác store không dùng `memory_order_acquire`; `memory_order_acq_rel` dành cho thao tác đọc-sửa-ghi phù hợp. Hãy kiểm tra API của ngôn ngữ khi sử dụng.

### Ví dụ: công bố dữ liệu bằng release/acquire

Giả sử một luồng chuẩn bị dữ liệu rồi bật cờ `ready`; luồng khác chờ cờ để đọc dữ liệu. Trong C++:

```cpp
#include <atomic>

int payload = 0;
std::atomic<bool> ready{false};

void use(int value);

// Luồng A: chuẩn bị dữ liệu rồi công bố
void publish() {
    payload = 42;
    ready.store(true, std::memory_order_release);
}

// Luồng B: tiếp nhận dữ liệu đã công bố
void consume() {
    while (!ready.load(std::memory_order_acquire)) {
        // Chờ đến khi dữ liệu sẵn sàng
    }

    use(payload);
}
```

Trong ví dụ này, giả sử `publish` chỉ chạy một lần, `payload` không bị ghi lại sau khi công bố và `consume` chỉ đọc sau khi acquire nhận được giá trị `true` từ thao tác release. Khi đó:

1. Luồng A ghi `payload = 42` trước thao tác release.
2. Luồng B đọc được giá trị đã phát hành bằng thao tác acquire.
3. Release và acquire tạo quan hệ synchronizes-with.
4. Kết hợp với thứ tự trong từng luồng, lần ghi `payload` happens-before lần đọc `payload`.

Nhờ đó, luồng B có thể đọc dữ liệu đã được công bố mà không cần biến `payload` phải là atomic trong tình huống cụ thể này.

Nếu đổi cả hai thao tác trên `ready` thành `memory_order_relaxed`, cờ vẫn được đọc/ghi nguyên tử, nhưng nó không tạo quan hệ đồng bộ để bảo vệ `payload`. Trong C++, việc đọc và ghi `payload` có thể trở thành data race nếu hai thao tác không được sắp thứ tự happens-before; data race trên dữ liệu không atomic dẫn đến hành vi không xác định (*undefined behavior*). Vì vậy, không thể chỉ dựa vào việc “đã nhìn thấy cờ bật” để kết luận dữ liệu liên quan an toàn.

### Ví dụ: relaxed vẫn hữu ích cho bộ đếm độc lập

```cpp
std::atomic<unsigned long> request_count{0};

void record_request() {
    request_count.fetch_add(1, std::memory_order_relaxed);
}
```

Nếu `request_count` chỉ dùng để đếm số yêu cầu và không được dùng làm tín hiệu công bố các dữ liệu khác, `relaxed` thường đủ: mỗi lần tăng vẫn là một thao tác nguyên tử, tránh mất cập nhật do nhiều luồng cùng tăng. Nếu chương trình dựa vào bộ đếm để suy ra một vùng dữ liệu khác đã sẵn sàng, cần thiết kế quan hệ đồng bộ riêng.

### Ví dụ: thứ tự toàn phần với seq_cst

Xét hai biến atomic ban đầu bằng 0:

```cpp
std::atomic<int> x{0};
std::atomic<int> y{0};
int r0 = 0;
int r1 = 0;

// Luồng 0
x.store(1, std::memory_order_relaxed);
r0 = y.load(std::memory_order_relaxed);

// Luồng 1
y.store(1, std::memory_order_relaxed);
r1 = x.load(std::memory_order_relaxed);
```

Với `relaxed`, kết quả `r0 == 0` và `r1 == 0` đều có thể xảy ra: mỗi luồng đọc biến mà luồng kia chưa quan sát thấy lần ghi tương ứng. Giả sử bốn thao tác chạy đồng thời trên hai luồng và kết quả được đọc sau khi cả hai luồng hoàn tất. Nếu thay bốn thao tác bằng `memory_order_seq_cst`, kết quả cả hai cùng bằng 0 sẽ đòi hỏi thứ tự toàn phần có chu trình: lần ghi `x` đứng trước lần đọc `y`, lần đọc `y` đứng trước lần ghi `y`, lần ghi `y` đứng trước lần đọc `x`, rồi lần đọc `x` lại đứng trước lần ghi `x`. Một thứ tự toàn phần không thể có chu trình như vậy, nên kết quả đó bị cấm. Ví dụ này cho thấy mức thứ tự bộ nhớ có thể làm thay đổi những kết quả đồng thời được phép, dù từng thao tác trên `x` và `y` đều là atomic.

## 5. Mutex tạo thứ tự và bảo vệ vùng dữ liệu như thế nào?

Mutex thường là lựa chọn dễ hiểu khi nhiều luồng cần truy cập một trạng thái dùng chung. Một mutex cung cấp hai bảo đảm có liên hệ với nhau:

1. **Loại trừ tương hỗ**: tại một thời điểm, chỉ một luồng sở hữu mutex để đi vào vùng tới hạn được bảo vệ bởi mutex đó.
2. **Thứ tự và khả năng nhìn thấy dữ liệu**: thao tác mở khóa (*unlock*) của một luồng đồng bộ với lần khóa thành công tiếp theo (*lock*) trên cùng mutex theo quy tắc của thư viện. Các cập nhật trong vùng tới hạn trước unlock vì thế được sắp thứ tự trước những thao tác sau lock tương ứng.

Ví dụ:

```cpp
#include <mutex>

std::mutex balance_mutex;
int balance = 0;

void deposit(int amount) {
    std::lock_guard<std::mutex> lock(balance_mutex);
    balance += amount;
}

int read_balance() {
    std::lock_guard<std::mutex> lock(balance_mutex);
    return balance;
}
```

Cả thao tác cập nhật và đọc `balance` đều giữ cùng mutex. Vì vậy, các luồng không cập nhật đồng thời và luồng đọc có thể quan sát các cập nhật đã hoàn tất trước lần khóa của nó. `std::lock_guard` tự mở khóa khi đối tượng ra khỏi phạm vi, kể cả khi hàm rời phạm vi sớm.

Mutex không chỉ là một cờ báo bận. Nó là một giao thức đồng bộ được thư viện và hệ điều hành hỗ trợ, với ngữ nghĩa thứ tự bộ nhớ đã được xác định. Thông thường, không cần đặt thêm fence thủ công quanh `lock()` hoặc `unlock()`.

Các cơ chế khác cũng có thể thiết lập quan hệ đồng bộ:

- **Semaphore** điều phối số lượng luồng được phép tiếp tục hoặc truy cập một số lượng tài nguyên giới hạn.
- **Condition variable** cho phép luồng ngủ đến khi trạng thái thay đổi; thường được dùng cùng mutex và một điều kiện được kiểm tra trong vòng lặp.
- **Atomic** hỗ trợ cập nhật trạng thái đồng thời mà không cần khóa, nếu thuật toán được thiết kế đúng theo mô hình bộ nhớ.
- **Thread barrier** đồng bộ một nhóm luồng tại các pha thực thi. Nó thường yêu cầu các luồng cùng đến một điểm rendezvous trước khi chuyển pha.

Thread barrier và memory fence có tên gần giống nhau nhưng giải quyết vấn đề khác nhau. Thread barrier điều phối tiến trình của nhiều luồng; memory fence đặt ràng buộc thứ tự lên các thao tác bộ nhớ. Một API thread barrier có thể đồng thời cung cấp bảo đảm về khả năng nhìn thấy dữ liệu theo đặc tả của nó, nhưng không vì thế mà hai khái niệm trở thành một.

## 6. Khi nào cần fence trực tiếp?

Trong phần lớn mã ứng dụng, mutex hoặc các thao tác atomic có ngữ nghĩa acquire/release thể hiện ý định rõ ràng hơn việc tự đặt fence. Fence trực tiếp thường xuất hiện trong thư viện đồng thời, cấu trúc dữ liệu lock-free, mã mức thấp hoặc khi cần phối hợp các thao tác atomic theo một giao thức cụ thể.

Một hàng rào đơn lẻ không tự tạo ra quyền sở hữu dữ liệu, không làm một thao tác thông thường trở thành atomic và cũng không tự giải quyết mọi data race. Ý nghĩa của nó phụ thuộc vào các thao tác xung quanh và quy tắc của mô hình bộ nhớ. Với C++, `std::atomic_thread_fence` có các quy tắc phối hợp cụ thể với thao tác atomic; muốn dùng đúng cần hiểu quan hệ đó, thay vì xem fence như lệnh “làm mới toàn bộ bộ nhớ”.

Không nên dùng fence để vá một thuật toán mà chưa xác định được quan hệ happens-before cần có. Trước tiên, hãy mô tả dữ liệu nào được chia sẻ, luồng nào ghi, luồng nào đọc và thao tác nào công bố dữ liệu. Sau đó chọn mutex, atomic hoặc giao thức đồng bộ phù hợp. Nếu vẫn cần fence, hãy dựa vào đặc tả ngôn ngữ và tài liệu kiến trúc đích.

## 7. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| “Atomic nghĩa là mọi thao tác xung quanh cũng được sắp thứ tự.” | Atomic bảo đảm tính nguyên tử của đối tượng và mức thứ tự được chỉ định. `relaxed` không tự đồng bộ dữ liệu khác. |
| “Cache coherence bảo đảm mọi biến được nhìn thấy theo cùng thứ tự.” | Coherence xử lý tính nhất quán của từng vị trí hoặc dòng cache; thứ tự giữa nhiều vị trí còn phụ thuộc mô hình bộ nhớ. |
| “Fence luôn ghi dữ liệu xuống RAM và xóa cache.” | Fence đặt ràng buộc thứ tự. Cách phần cứng thực hiện phụ thuộc kiến trúc; không thể mặc định nó flush toàn bộ cache. |
| “Thêm một fence là hết data race.” | Fence không biến truy cập không atomic thành atomic và không tự tạo ra một giao thức đồng bộ hoàn chỉnh. |
| “`volatile` thay thế được atomic.” | Trong C++, `volatile` không cung cấp tính nguyên tử hay quan hệ happens-before giữa các luồng. |
| “CPU thực thi ngoài thứ tự thì chương trình luôn sai.” | CPU và trình biên dịch được phép tối ưu trong giới hạn mô hình bộ nhớ. Chương trình sai khi dựa vào thứ tự không được mô hình bảo đảm. |
| “Thread barrier và memory fence là cùng một thứ.” | Một bên điều phối nhiều luồng qua các pha; bên kia ràng buộc thứ tự thao tác bộ nhớ. |

## 8. Cách suy luận và lựa chọn cơ chế

Khi thiết kế một đoạn mã đồng thời, có thể đi theo trình tự sau:

1. **Xác định dữ liệu chia sẻ.** Liệt kê biến nào được nhiều luồng truy cập và luồng nào có thể ghi hoặc đọc chúng.
2. **Tìm các truy cập xung đột.** Nếu nhiều luồng truy cập cùng một vị trí, trong đó có ít nhất một lần ghi, hãy xác định cách đồng bộ hoặc bảo vệ vị trí đó.
3. **Mô tả điều kiện công bố dữ liệu.** Ví dụ: “Luồng đọc chỉ được dùng `payload` sau khi nhận tín hiệu `ready` từ luồng ghi”.
4. **Chọn cơ chế đơn giản nhất đáp ứng điều kiện.** Dùng mutex khi cần bảo vệ một vùng trạng thái; dùng atomic khi cần thao tác nguyên tử trên trạng thái nhỏ; dùng semaphore hoặc condition variable khi cần điều phối luồng.
5. **Chọn mức thứ tự tối thiểu nhưng đủ đúng.** `relaxed` phù hợp với dữ liệu atomic độc lập; release/acquire phù hợp với nhiều giao thức công bố và tiếp nhận; `seq_cst` hữu ích khi cần thứ tự toàn phần dễ suy luận.
6. **Kiểm tra mô hình bộ nhớ và trường hợp biên.** Xem xét khởi tạo, vòng đời đối tượng, nhiều lần công bố, reset cờ, nhiều writer, và việc luồng đọc có thể quan sát giá trị từ thao tác nào.

Không nên tối ưu mức thứ tự quá sớm. Một thuật toán dùng `seq_cst` rõ ràng và đúng thường có giá trị hơn một thuật toán dùng fence phức tạp nhưng không thể chứng minh. Chỉ giảm mức bảo đảm sau khi đã xác định chính xác quan hệ cần giữ và có phép đo cho thấy chi phí thực sự đáng quan tâm.

## 9. Kết nối với phân cấp bộ nhớ và độ tin cậy hệ thống

Phân cấp bộ nhớ giúp giảm độ trễ truy cập bằng cách đặt dữ liệu ở nhiều mức như cache L1/L2/L3 và RAM. Trong hệ thống đa lõi, mỗi lõi có thể có cache riêng, bộ đệm ghi và cơ chế thực thi riêng. Phần cứng cần duy trì tính nhất quán giữa các bản sao dữ liệu; mô hình bộ nhớ xác định thêm thứ tự mà phần mềm được phép quan sát.

Khi đồng bộ đúng, chương trình có thể công bố trạng thái, chuyển giao dữ liệu và phối hợp các luồng một cách đáng tin cậy. Khi đồng bộ sai, lỗi có thể xuất hiện không ổn định: chương trình chạy đúng trên một máy nhưng sai trên máy khác, chỉ lỗi khi tải cao, hoặc biến mất khi thêm log vì thời gian thực thi đã thay đổi. Đây là lý do hiểu thứ tự bộ nhớ là một phần quan trọng khi phân tích hiệu năng và độ tin cậy của hệ thống.

Các kiến trúc CPU có mức bảo đảm khác nhau. Chẳng hạn, x86-64 thường cung cấp mô hình thứ tự mạnh hơn một số kiến trúc như ARM hoặc RISC-V ở nhiều trường hợp, nhưng điều đó không loại bỏ yêu cầu tuân thủ mô hình bộ nhớ của ngôn ngữ. Trình biên dịch vẫn có quyền tối ưu theo quy tắc ngôn ngữ, và chương trình vẫn cần dùng primitive đồng bộ đúng cách. Khi viết mã đa nền tảng, hãy dựa vào ngữ nghĩa chuẩn của ngôn ngữ thay vì giả định dựa trên hành vi quan sát được của một CPU.

## 10. Tự kiểm tra

**Câu 1.** Một luồng ghi `payload`, sau đó ghi `ready = true` bằng atomic relaxed. Luồng khác đọc được `ready == true` bằng atomic relaxed rồi đọc `payload`. Vì sao chưa thể kết luận chương trình an toàn?

**Gợi ý:** Atomic trên `ready` bảo đảm thao tác với chính cờ là nguyên tử, nhưng relaxed không tạo quan hệ synchronizes-with để sắp thứ tự lần ghi `payload` trước lần đọc `payload`. Nếu hai truy cập `payload` xung đột mà không có happens-before, chương trình C++ có data race.

**Câu 2.** Khi nào `memory_order_relaxed` có thể phù hợp?

**Gợi ý:** Khi chỉ cần tính nguyên tử của chính biến atomic, ví dụ bộ đếm độc lập, và không dùng thao tác đó để công bố hoặc tiếp nhận dữ liệu khác.

**Câu 3.** Mutex đóng góp điều gì ngoài việc ngăn hai luồng cùng vào vùng tới hạn?

**Gợi ý:** Unlock và lần lock thành công tiếp theo trên cùng mutex tạo quan hệ đồng bộ, giúp các cập nhật trước unlock được nhìn thấy sau lock theo mô hình bộ nhớ.

**Câu 4.** Memory fence có đồng nghĩa với việc xóa toàn bộ cache không?

**Gợi ý:** Không. Fence đặt ràng buộc thứ tự; cách thực thi phụ thuộc kiến trúc và không mặc định xóa toàn bộ cache hay ghi mọi dữ liệu xuống RAM.

**Câu 5.** Vì sao cache coherence chưa đủ để bảo đảm giao thức “ghi dữ liệu rồi bật cờ” hoạt động đúng?

**Gợi ý:** Coherence giúp thống nhất các lần ghi vào cùng vị trí, nhưng không tự thiết lập thứ tự cần thiết giữa dữ liệu và cờ ở các vị trí khác nhau. Giao thức cần cơ chế đồng bộ phù hợp, chẳng hạn release/acquire hoặc mutex.

## Kết luận

Thứ tự bộ nhớ xác định những cách quan sát thao tác đọc và ghi được phép trong hệ thống đồng thời. Hàng rào bộ nhớ giúp áp đặt ràng buộc thứ tự ở những điểm cần thiết, còn atomic và mutex cung cấp các ngữ nghĩa đồng bộ để các luồng phối hợp an toàn. Khi phân tích một lỗi đồng thời, hãy tìm quan hệ happens-before mà chương trình cần có, rồi chọn primitive có bảo đảm tương ứng. Hiểu rõ mối liên hệ giữa CPU, cache, mô hình bộ nhớ và cơ chế đồng bộ giúp xây dựng chương trình đa luồng đúng đắn trên nhiều kiến trúc.

# Thao tác nguyên tử và điểm tuyến tính hóa

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta xây dựng cấu trúc dữ liệu bằng mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Khi nhiều luồng cùng truy cập một cấu trúc, mỗi thao tác có thể bị xen kẽ với thao tác của luồng khác. Một lệnh đọc, tính toán rồi ghi tưởng như đơn giản có thể tạo ra kết quả sai nếu hai luồng cùng thực hiện trên trạng thái dùng chung.

Để thiết kế cấu trúc dữ liệu đồng thời, ta cần xác định thao tác nào phải được xem như một hành động không thể chia nhỏ và thời điểm nào thao tác đó có hiệu lực trong lịch sử chung. **Tính nguyên tử** mô tả hiệu ứng không thể quan sát như một phần thực hiện dở dang; **điểm tuyến tính hóa** (linearization point) xác định thời điểm logic mà một thao tác đồng thời được xem như đã xảy ra. Hai khái niệm này giúp ta kiểm tra xem một cấu trúc dữ liệu có thể được hiểu như một cấu trúc tuần tự hợp lệ hay không.

## 1. Vấn đề khi nhiều luồng cùng cập nhật dữ liệu

Giả sử một bộ đếm dùng chung có giá trị ban đầu là 0. Hai luồng cùng thực hiện thao tác tăng một đơn vị:

~~~text
Thread A                 Thread B
--------                 --------
đọc count = 0
                         đọc count = 0
tính 0 + 1
                         tính 0 + 1
ghi count = 1
                         ghi count = 1
~~~

Ta mong đợi kết quả cuối là 2, nhưng kết quả thực tế có thể là 1. Một lần tăng thường bao gồm ba bước: đọc giá trị, tính giá trị mới và ghi lại. Khi các bước của hai luồng xen kẽ, một lần cập nhật có thể ghi đè lần cập nhật còn lại. Hiện tượng này gọi là **lost update**.

Một vấn đề khác là luồng có thể quan sát trạng thái trung gian không hợp lệ. Ví dụ, một thao tác chuyển tiền cần giảm số dư tài khoản A và tăng số dư tài khoản B. Nếu hai cập nhật không được bảo vệ như một giao dịch logic, luồng khác có thể đọc được trạng thái sau khi A đã bị trừ nhưng B chưa được cộng.

Các lỗi thường gặp gồm:

- **Race condition:** kết quả phụ thuộc vào thứ tự xen kẽ các thao tác đồng thời.
- **Data race:** hai luồng truy cập cùng vùng nhớ, ít nhất một truy cập là ghi, không có đồng bộ phù hợp; trong C++ đây là hành vi không xác định.
- **Lost update:** một cập nhật ghi đè kết quả của cập nhật khác.
- **Đọc trạng thái không nhất quán:** một luồng nhìn thấy một phần thay đổi của thao tác nhiều bước.

Không phải mọi race condition đều là data race theo định nghĩa của ngôn ngữ. Ví dụ, hai thao tác trên các biến atomic riêng có thể không có data race nhưng vẫn tạo ra một kết quả logic sai nếu bất biến của cấu trúc dữ liệu không được bảo vệ.

## 2. Tính nguyên tử là gì?

Một thao tác là **nguyên tử** khi đối với các luồng quan sát, hiệu ứng của nó xuất hiện như thể thao tác xảy ra tại một thời điểm duy nhất. Không luồng nào được thấy một nửa cập nhật của thao tác đó.

Ví dụ, thao tác tăng bộ đếm nguyên tử có hiệu ứng tương đương với việc lấy giá trị hiện tại, cộng một rồi công bố kết quả trong một bước không thể bị một thao tác tăng khác chen vào giữa.

Cần phân biệt ba mức:

1. **Lệnh máy nguyên tử:** bộ xử lý cung cấp một thao tác không thể bị chia nhỏ đối với một vùng nhớ nhất định.
2. **Thao tác nguyên tử trên biến:** API hoặc ngôn ngữ bảo đảm việc đọc, ghi hoặc read-modify-write trên biến được đồng bộ theo quy tắc xác định.
3. **Thao tác nguyên tử của cấu trúc dữ liệu:** một thao tác ở mức trừu tượng như push, pop, enqueue hoặc remove có một hiệu ứng logic duy nhất đối với mọi luồng.

Một lệnh máy atomic không tự động làm cho toàn bộ thuật toán gồm nhiều lệnh trở thành nguyên tử. Tương tự, dùng một biến atomic làm chỉ số không đủ để bảo đảm mọi bất biến của mảng hoặc queue được giữ đúng.

Ví dụ, nếu một bảng băm lưu khóa trong một mảng và trạng thái ô trong một mảng khác, việc cập nhật riêng từng trường bằng atomic vẫn có thể để luồng đọc thấy trạng thái “đã dùng” nhưng khóa chưa được khởi tạo. Cần thiết kế thứ tự công bố dữ liệu hoặc đồng bộ toàn bộ chuyển trạng thái.

## 3. Điểm tuyến tính hóa

Một thao tác đồng thời thường có khoảng thời gian từ lúc được gọi đến lúc trả kết quả:

- **Invocation:** luồng bắt đầu gọi thao tác.
- **Response:** thao tác kết thúc và trả kết quả.
- **Linearization point:** một thời điểm nằm giữa invocation và response, tại đó ta xem thao tác có hiệu lực trong mô hình tuần tự.

Điểm tuyến tính hóa có thể là một lệnh atomic, một phép cập nhật con trỏ, một lần thay đổi trạng thái dưới mutex hoặc một lần đọc xác nhận điều kiện. Nó không nhất thiết là thời điểm hàm bắt đầu, thời điểm hàm kết thúc hay thời điểm luồng được cấp CPU.

Ví dụ, với thao tác push vào stack dùng CAS, điểm tuyến tính hóa thường là lần compare-and-swap thành công cập nhật con trỏ đỉnh stack. Trước lần CAS đó, node mới chưa thuộc stack; sau lần CAS đó, node đã được công bố và các thao tác khác phải xem nó là một phần của stack.

Điểm tuyến tính hóa giúp biến một lịch sử thực thi phức tạp thành một thứ tự logic. Dù hai thao tác có thể chạy chồng lấp về thời gian, ta có thể sắp chúng theo các điểm tuyến tính hóa để kiểm tra kết quả.

## 4. Tính tuyến tính hóa (linearizability)

Một cấu trúc dữ liệu là **linearizable** nếu mọi lịch sử thực thi đồng thời của nó có thể được giải thích bằng một lịch sử tuần tự hợp lệ, đồng thời giữ đúng quan hệ thời gian thực giữa các thao tác không chồng lấp.

Có hai yêu cầu cốt lõi:

1. **Tuân thủ đặc tả tuần tự:** nếu xếp các thao tác theo điểm tuyến tính hóa, kết quả phải giống một chuỗi thao tác tuần tự hợp lệ của cấu trúc dữ liệu.
2. **Tôn trọng thứ tự thời gian thực:** nếu thao tác A trả kết quả trước khi thao tác B bắt đầu, A phải đứng trước B trong thứ tự tuần tự tương ứng.

Nếu hai thao tác chồng lấp, thứ tự logic giữa chúng có thể được chọn theo các điểm tuyến tính hóa, miễn là kết quả phù hợp với đặc tả.

Ví dụ, stack ban đầu rỗng. Luồng A gọi push(5), trong khi luồng B gọi pop() và nhận 5. Nếu hai thao tác chồng lấp, ta có thể đặt điểm tuyến tính hóa của push trước điểm tuyến tính hóa của pop. Lịch sử khi đó tương đương với:

~~~text
push(5)
pop() -> 5
~~~

Đây là một lịch sử tuần tự hợp lệ.

Ngược lại, nếu push(5) đã trả kết quả xong rồi một luồng khác mới bắt đầu pop(), nhưng pop lại trả về stack rỗng, lịch sử đó không thể tuyến tính hóa theo đặc tả stack thông thường. Không có thứ tự tuần tự nào vừa tôn trọng thời gian thực vừa giải thích được kết quả này.

Tính tuyến tính hóa là một thuộc tính an toàn (safety): nó nói rằng không có kết quả quan sát nào vi phạm đặc tả tuần tự. Nó không tự bảo đảm thao tác sẽ hoàn thành; một thuật toán có thể linearizable nhưng vẫn để một luồng chờ vô hạn.

## 5. Ví dụ: bộ đếm nguyên tử

Trong C++, phép tăng thông thường trên một biến số nguyên dùng chung không tự động nguyên tử. Có thể dùng std::atomic và thao tác read-modify-write:

~~~cpp
#include <atomic>

std::atomic<int> count{0};

int increment() {
    int previous = count.fetch_add(1, std::memory_order_relaxed);
    return previous + 1;
}
~~~

fetch_add thực hiện đọc giá trị cũ, cộng thêm một và cập nhật biến như một thao tác nguyên tử. Nếu hai luồng gọi increment đồng thời, mỗi lần fetch_add nhận một giá trị cũ khác nhau theo thứ tự sửa đổi của biến atomic.

**Điểm tuyến tính hóa** của increment là thao tác fetch_add. Trước điểm đó, lần tăng chưa có hiệu lực; sau điểm đó, giá trị bộ đếm đã tăng đúng một đơn vị.

Ở ví dụ này, memory_order_relaxed bảo đảm thao tác trên count là nguyên tử và các lần sửa đổi của chính count có một thứ tự nhất quán. Nó không tạo ra thứ tự đồng bộ cho những dữ liệu khác. Nếu bộ đếm chỉ dùng để thống kê số lần xảy ra, relaxed thường đủ. Nếu việc tăng bộ đếm đồng thời công bố dữ liệu khác cho luồng đọc, cần phân tích quan hệ đồng bộ riêng.

Một phép tăng nguyên tử cũng không tự bảo vệ một bất biến trải qua nhiều biến. Chẳng hạn, nếu một thao tác cần cập nhật đồng thời count và tổng giá trị, hai fetch_add riêng lẻ vẫn cho phép luồng khác quan sát trạng thái ở giữa hai lần cập nhật. Khi cần tính nguyên tử trên một nhóm trường, ta phải dùng mutex, một biểu diễn gộp có CAS hoặc một giao thức đồng bộ thích hợp.

## 6. Ví dụ: stack dùng mutex

Cách đơn giản để tạo stack tuyến tính hóa được là bảo vệ các thao tác bằng một mutex. Chỉ một luồng được thực hiện vùng tới hạn tại một thời điểm.

~~~cpp
#include <deque>
#include <mutex>
#include <optional>

class ConcurrentStack {
private:
    std::mutex mutex_;
    std::deque<int> items_;

public:
    void push(int value) {
        std::lock_guard<std::mutex> guard(mutex_);
        items_.push_back(value);
    }

    std::optional<int> pop() {
        std::lock_guard<std::mutex> guard(mutex_);

        if (items_.empty()) {
            return std::nullopt;
        }

        int value = items_.back();
        items_.pop_back();
        return value;
    }
};
~~~

Khi push thành công, điểm tuyến tính hóa là lúc phần tử được thêm vào cuối deque trong vùng tới hạn. Khi pop thành công, điểm tuyến tính hóa là lúc phần tử trên cùng được loại bỏ. Nếu pop trả về rỗng, điểm tuyến tính hóa là lúc kiểm tra thấy stack rỗng trong khi vẫn giữ mutex.

Do mutex loại trừ các vùng tới hạn, các thao tác được sắp thành một thứ tự không chồng lấp ở phần cập nhật trạng thái. Thứ tự đó tương ứng với một lịch sử tuần tự hợp lệ của stack.

Ưu điểm của cách này là dễ hiểu và dễ kiểm tra. Chi phí là luồng có thể phải chờ mutex, và một luồng bị dừng khi đang giữ khóa có thể làm các luồng khác bị chặn. Tuy nhiên, với nhiều ứng dụng, thiết kế khóa đơn giản là lựa chọn phù hợp trước khi cần đến thuật toán lock-free.

## 7. Ví dụ: điểm tuyến tính hóa trong stack lock-free

Stack lock-free thường dùng một con trỏ atomic trỏ đến node đầu. Thao tác push tạo node mới, đặt next của node trỏ đến đỉnh hiện tại, rồi dùng compare-and-swap (CAS) để thay đỉnh.

~~~cpp
#include <atomic>

struct Node {
    int value;
    Node* next;
};

std::atomic<Node*> top{nullptr};

void push(int value) {
    Node* node = new Node{value, nullptr};

    node->next = top.load(std::memory_order_relaxed);

    while (!top.compare_exchange_weak(
        node->next,
        node,
        std::memory_order_release,
        std::memory_order_relaxed
    )) {
        // Khi thất bại, node->next được cập nhật thành top hiện tại.
        // Thử lại với đỉnh mới.
    }
}
~~~

Nếu hai luồng cùng push, cả hai có thể đọc cùng một đỉnh cũ. Chỉ một CAS có thể thành công với giá trị kỳ vọng đó. CAS của luồng còn lại thất bại, nhận giá trị top mới và thử lại. Nhờ vậy, node của cả hai luồng cuối cùng được nối vào stack mà không ghi đè mất nhau.

**Điểm tuyến tính hóa của mỗi push là lần CAS thành công.** Lần CAS thất bại không làm thay đổi top và không phải điểm tuyến tính hóa của thao tác push.

Ví dụ này minh họa phần push của stack. Một triển khai stack đầy đủ còn cần pop và cơ chế quản lý vòng đời node an toàn. Không thể tùy tiện giải phóng node ngay sau khi pop nếu một luồng khác vẫn có thể đang đọc node đó. Các kỹ thuật như hazard pointer, epoch-based reclamation hoặc cơ chế tham chiếu phù hợp được dùng để tránh truy cập vùng nhớ đã giải phóng.

## 8. CAS và các trạng thái thành công, thất bại

CAS thường được mô tả bằng ba thành phần:

- Giá trị kỳ vọng (expected): giá trị mà luồng tin rằng biến đang có.
- Giá trị mới (desired): giá trị muốn ghi nếu kỳ vọng vẫn đúng.
- Kết quả: thành công nếu giá trị hiện tại bằng expected; nếu thất bại, thao tác thường cập nhật expected bằng giá trị hiện tại.

CAS hỗ trợ xây dựng thao tác read-modify-write mà không cần khóa độc quyền. Tuy nhiên, một vòng lặp CAS phải được thiết kế để xử lý việc trạng thái thay đổi liên tục:

~~~text
lặp:
    đọc trạng thái hiện tại
    tính trạng thái mới từ trạng thái hiện tại
    nếu CAS(trạng thái hiện tại, trạng thái mới) thành công:
        hoàn tất thao tác
    nếu thất bại:
        cập nhật quan sát và thử lại
~~~

Một lần CAS thành công thường là điểm tuyến tính hóa cho thao tác cập nhật. Nhưng không phải mọi thuật toán CAS đều đúng chỉ vì nó dùng CAS. Cần chứng minh rằng:

1. Giá trị mới được tính từ trạng thái hiện tại hợp lệ.
2. CAS chỉ công bố một chuyển trạng thái được đặc tả cho phép.
3. Khi CAS thất bại, thuật toán tính lại từ trạng thái mới thay vì dùng dữ liệu cũ.
4. Các node hoặc đối tượng được tham chiếu vẫn còn sống trong suốt thời gian sử dụng.

CAS có thể thất bại nhiều lần khi tranh chấp cao. Điều đó không nhất thiết là lỗi logic; nó là một phần của cơ chế thử lại. Tuy nhiên, vòng lặp có thể tiêu tốn CPU và một luồng riêng lẻ có thể bị trì hoãn lâu.

## 9. Vấn đề ABA

Trong cấu trúc lock-free dùng con trỏ, một lỗi khó phát hiện là **ABA**. Giả sử luồng A đọc top có giá trị địa chỉ X và chuẩn bị CAS. Trong lúc đó:

1. Luồng B lấy node tại X ra khỏi stack.
2. Node X được giải phóng hoặc tái sử dụng.
3. Một node khác được cấp phát đúng địa chỉ X.
4. top lại có giá trị địa chỉ X.

Khi luồng A thực hiện CAS, giá trị con trỏ vẫn bằng X nên CAS có thể thành công, dù trạng thái đã thay đổi qua các bước trung gian. Luồng A nhầm rằng trạng thái chưa thay đổi.

Một số cách xử lý:

- **Tagged pointer:** ghép con trỏ với một bộ đếm phiên bản; mỗi lần thay đổi tăng phiên bản để CAS phân biệt X phiên bản cũ và X phiên bản mới.
- **Hazard pointer:** luồng công bố node mà nó đang sử dụng; node chưa được giải phóng khi còn hazard tham chiếu đến nó.
- **Epoch-based reclamation:** trì hoãn giải phóng node cho đến khi không còn luồng nào có thể đang giữ tham chiếu thuộc epoch cũ.
- **Reference counting:** theo dõi số tham chiếu đang sống, nếu mô hình dữ liệu và chi phí cho phép.

Chỉ thêm một bộ đếm phiên bản cũng cần xem xét độ rộng bộ đếm, cách đóng gói con trỏ và hỗ trợ atomic của nền tảng. Quản lý bộ nhớ là một phần của tính đúng đắn của cấu trúc lock-free, không phải chi tiết có thể bỏ qua.

## 10. Điểm tuyến tính hóa của queue

Một queue có hai thao tác cơ bản: enqueue thêm phần tử vào cuối và dequeue lấy phần tử ở đầu. Với queue dùng mutex, điểm tuyến tính hóa có thể xác định rõ:

| Thao tác | Trường hợp | Điểm tuyến tính hóa |
|---|---|---|
| enqueue(x) | Thành công | Lúc x được thêm vào cuối queue trong vùng tới hạn |
| dequeue() | Có phần tử | Lúc phần tử đầu được loại bỏ |
| dequeue() | Queue rỗng | Lúc kiểm tra queue rỗng trong khi giữ mutex |
| peek() | Có phần tử | Lúc đọc phần tử đầu dưới đồng bộ phù hợp |
| peek() | Queue rỗng | Lúc xác nhận queue rỗng dưới đồng bộ phù hợp |

Một queue lock-free có thể có điểm tuyến tính hóa khác với queue dùng mutex. Ví dụ, một thuật toán queue liên kết có thể dùng CAS để nối node vào cuối; CAS nối node thành công là điểm tuyến tính hóa của enqueue. Với dequeue, thuật toán có thể cần CAS để tiến con trỏ đầu; lần CAS thành công loại bỏ node logic khỏi queue.

Không nên suy ra điểm tuyến tính hóa chỉ từ tên thao tác hoặc vị trí một lệnh đọc. Cần xem toàn bộ thuật toán, điều kiện thành công/thất bại và trạng thái mà các luồng khác có thể quan sát.

## 11. Điểm tuyến tính hóa không nhất thiết là lệnh cuối cùng

Một hàm có thể tiếp tục thực hiện công việc sau khi thao tác đã có hiệu lực logic. Ví dụ, một thao tác thêm node có thể CAS thành công, sau đó ghi log, cập nhật bộ đếm thống kê hoặc giải phóng tài nguyên phụ. Nếu các công việc sau đó không thay đổi kết quả trừu tượng của thao tác, điểm tuyến tính hóa vẫn có thể nằm ở CAS trước đó.

Ngược lại, một hàm có thể đọc nhiều trường trước khi quyết định trả về. Nếu không có một thời điểm nào mà kết quả đọc có thể được giải thích như trạng thái hợp lệ duy nhất, hàm đó có thể không linearizable dù từng lần đọc biến atomic.

Với thao tác chỉ đọc, điểm tuyến tính hóa thường là lần đọc hoặc xác nhận trạng thái mà kết quả được dựa trên. Tuy nhiên, nếu thao tác đọc nhiều vị trí có thể thay đổi đồng thời, cần một kỹ thuật snapshot hoặc giao thức xác nhận để chứng minh các giá trị thuộc cùng một trạng thái logic.

Một cách kiểm tra hữu ích là đặt câu hỏi: “Có thể chỉ ra một thời điểm nằm trong khoảng gọi hàm mà nếu xem thao tác xảy ra đúng lúc đó, toàn bộ kết quả quan sát sẽ hợp lệ không?” Nếu không thể, ta chưa có lập luận tuyến tính hóa đầy đủ.

## 12. Linearizability và các khái niệm gần nhau

Một số thuộc tính đồng thời thường bị nhầm lẫn:

| Khái niệm | Điều nó bảo đảm |
|---|---|
| Atomicity | Một thao tác có hiệu ứng không bị quan sát như trạng thái dở dang |
| Linearizability | Mỗi thao tác có thể được đặt tại một điểm trong khoảng gọi và lịch sử tuân thủ đặc tả tuần tự cùng thứ tự thời gian thực |
| Sequential consistency | Có một thứ tự toàn cục phù hợp với thứ tự chương trình của từng luồng; không bắt buộc giữ mọi quan hệ thời gian thực giữa các thao tác không chồng lấp |
| Thread safety | Cấu trúc có quy tắc sử dụng đồng thời an toàn theo hợp đồng của nó; mức bảo đảm cụ thể cần được nêu rõ |
| Lock-free | Hệ thống bảo đảm tiến triển: trong một số hữu hạn bước tổng thể, có thao tác hoàn tất, dù một luồng riêng lẻ có thể bị trì hoãn |
| Wait-free | Mỗi thao tác hoàn tất trong một số bước hữu hạn bị chặn, không phụ thuộc tốc độ của luồng khác |

Linearizability mạnh hơn sequential consistency ở yêu cầu tôn trọng thứ tự thời gian thực. Một cấu trúc có thể tuần tự hóa được theo thứ tự toàn cục nhưng vẫn vi phạm linearizability nếu nó đảo thứ tự của hai thao tác không chồng lấp.

Linearizability cũng độc lập với tính chất tiến triển. Một cấu trúc dùng mutex có thể linearizable nhưng không lock-free. Một thuật toán lock-free vẫn cần được chứng minh là linearizable; lock-free chỉ nói về tiến triển, không tự chứng minh kết quả đúng.

## 13. Cách xác định và chứng minh điểm tuyến tính hóa

Khi phân tích một thao tác đồng thời, hãy bắt đầu từ đặc tả tuần tự của cấu trúc dữ liệu rồi tìm chuyển trạng thái làm thao tác có hiệu lực.

Một quy trình thực tế:

1. **Viết đặc tả tuần tự.** Xác định push, pop, enqueue, dequeue, insert, remove và kết quả khi cấu trúc rỗng hoặc khóa không tồn tại.
2. **Xác định trạng thái trừu tượng.** Chỉ ra dữ liệu nào quyết định nội dung logic của cấu trúc; phân biệt metadata phụ với trạng thái trừu tượng.
3. **Tìm ứng viên điểm tuyến tính hóa.** Với mutex, tìm phép cập nhật hoặc phép kiểm tra trong vùng tới hạn. Với CAS, tìm lần CAS thành công. Với thao tác đọc, tìm lần đọc xác nhận trạng thái.
4. **Kiểm tra điểm nằm trong khoảng thao tác.** Điểm phải xảy ra sau invocation và trước response.
5. **Kiểm tra thứ tự thời gian thực.** Nếu A hoàn tất trước khi B bắt đầu, điểm của A phải đứng trước điểm của B.
6. **Mô phỏng lịch xen kẽ.** Xem xét hai luồng cùng cập nhật, một luồng đọc khi luồng khác ghi, CAS thất bại, thao tác trả về rỗng và các trường hợp tranh chấp.
7. **Kiểm tra vòng đời bộ nhớ.** Với cấu trúc con trỏ, xác nhận node chưa bị giải phóng hoặc tái sử dụng khi còn luồng có thể truy cập.
8. **Kiểm tra tiến triển riêng.** Nếu yêu cầu lock-free hoặc wait-free, chứng minh thuộc tính tiến triển độc lập với lập luận tuyến tính hóa.

Một cách chứng minh thường dùng là gán cho mỗi thao tác một điểm tuyến tính hóa, sắp các thao tác theo thứ tự các điểm đó và chứng minh chuỗi kết quả là một lịch sử tuần tự hợp lệ. Nếu các thao tác chồng lấp, thứ tự của chúng được quyết định bởi thứ tự điểm tuyến tính hóa. Nếu chúng không chồng lấp, thứ tự thời gian thực phải được giữ.

## 14. Kiểm thử cấu trúc dữ liệu đồng thời

Kiểm thử thông thường thường chạy một luồng và xác minh đầu ra. Kiểm thử đồng thời cần tạo nhiều lịch xen kẽ để tìm các lỗi chỉ xuất hiện khi thao tác chồng lấp.

Một số kỹ thuật hữu ích:

- **Stress test:** chạy nhiều luồng thực hiện push/pop hoặc insert/remove với số lần lớn, kiểm tra bất biến sau khi kết thúc.
- **History checking:** ghi lại thời điểm gọi, thời điểm trả kết quả, tham số và kết quả của mỗi thao tác; tìm xem lịch sử có thể được sắp thành một lịch tuần tự hợp lệ hay không.
- **Schedule exploration:** điều khiển điểm tạm dừng hoặc nhường CPU tại các bước nhạy cảm như trước/sau CAS để thử nhiều cách xen kẽ.
- **Sanitizer:** dùng công cụ phát hiện data race và lỗi bộ nhớ khi nền tảng hỗ trợ.
- **Kiểm thử trường hợp biên:** queue rỗng/đầy, stack chỉ có một node, hai luồng cùng lấy phần tử cuối, resize bảng băm và tái sử dụng địa chỉ node.

Stress test không chứng minh được tính tuyến tính hóa. Một lỗi có thể rất hiếm và không xuất hiện trong lần chạy thử. History checker có thể tìm ra lịch sử không hợp lệ, nhưng chỉ có giá trị nếu đặc tả tuần tự và dữ liệu ghi nhận đủ chính xác.

## 15. Những sai lầm thiết kế thường gặp

- **Cho rằng một biến atomic làm cả cấu trúc atomic.** Một cấu trúc có nhiều trường hoặc nhiều bước cập nhật cần bảo vệ bất biến trên toàn bộ trạng thái.
- **Chọn điểm tuyến tính hóa ở thời điểm trả kết quả.** Hiệu ứng logic thường đã xảy ra trước đó; cần xác định đúng chuyển trạng thái.
- **Bỏ qua nhánh thất bại.** pop trên stack rỗng hoặc dequeue trên queue rỗng cũng cần có cách giải thích tuyến tính hóa.
- **Dùng CAS nhưng không xử lý ABA.** So sánh địa chỉ đơn thuần có thể không phát hiện trạng thái đã thay đổi rồi quay lại cùng giá trị.
- **Giải phóng node quá sớm.** Một luồng khác có thể đang đọc node sau khi nó đã bị loại khỏi cấu trúc logic.
- **Nhầm tính đúng đắn với tiến triển.** Linearizable không đồng nghĩa lock-free; lock-free cũng không đồng nghĩa wait-free.
- **Bỏ qua memory ordering.** Atomicity của một biến không tự công bố an toàn các trường dữ liệu khác được ghi trước đó.

## 16. Kết luận

Tính nguyên tử giúp một thao tác có hiệu ứng logic không bị quan sát như trạng thái dở dang. Điểm tuyến tính hóa xác định thời điểm thao tác đó được xem như đã xảy ra trong lịch sử chung. Một cấu trúc dữ liệu linearizable có thể được hiểu như thể các thao tác đồng thời đã diễn ra tuần tự, đồng thời vẫn tôn trọng thứ tự thời gian thực của các thao tác không chồng lấp.

Khi thiết kế mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap hoặc đồ thị có truy cập đồng thời, hãy xác định bất biến trước, sau đó chỉ ra điểm tuyến tính hóa cho từng nhánh thành công và thất bại. Mutex thường tạo ra lập luận dễ kiểm tra; CAS có thể giảm chặn nhưng đòi hỏi xử lý tranh chấp, thứ tự bộ nhớ và vòng đời node cẩn thận. Một thiết kế tốt phải chứng minh cả kết quả logic lẫn cách các luồng cùng quan sát và cập nhật trạng thái.

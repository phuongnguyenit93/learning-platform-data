# Bảo vệ bất biến khi nhiều luồng cùng đọc hoặc cập nhật

Một cấu trúc dữ liệu thường gồm nhiều trường phải cùng thỏa một số quy tắc. Với hàng đợi, con trỏ đầu, con trỏ cuối và số phần tử phải nhất quán. Với bảng băm, các bucket, số phần tử và trạng thái mở rộng bảng phải phù hợp với nhau. Với cây tìm kiếm, quan hệ cha-con và thứ tự khóa phải được duy trì sau mỗi lần chèn hoặc xóa.

Khi chỉ có một luồng, ta có thể hoàn tất một thao tác rồi kiểm tra bất biến. Khi nhiều luồng cùng đọc và cập nhật, một luồng có thể quan sát cấu trúc ở giữa quá trình thay đổi hoặc ghi đè kết quả của luồng khác. Vì vậy, thiết kế cấu trúc dữ liệu đồng thời phải xác định rõ **trạng thái nào được chia sẻ, bất biến nào phải được giữ, và thao tác nào cần được quan sát như một hành động nguyên tử**.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta lựa chọn cấu trúc dựa trên thao tác, bất biến và chi phí thời gian, bộ nhớ. Với truy cập đồng thời, cần bổ sung chi phí đồng bộ hóa, tranh chấp khóa và khả năng nhiều luồng tiến triển cùng lúc.

## 1. Bất biến của cấu trúc dữ liệu là gì?

Bất biến là điều kiện phải đúng đối với trạng thái hợp lệ của cấu trúc dữ liệu. Nó thường liên hệ nhiều trường với nhau, chứ không chỉ kiểm tra một biến riêng lẻ.

| Cấu trúc | Ví dụ bất biến |
|---|---|
| Hàng đợi | Số phần tử bằng số nút; đầu và cuối phù hợp với trạng thái rỗng |
| Danh sách liên kết hai chiều | Nếu nút x trỏ next đến y thì y trỏ prev về x; hai đầu danh sách phản ánh đúng các nút |
| Bảng băm | Mỗi khóa nằm trong bucket phù hợp; bộ đếm phần tử khớp số khóa thực tế |
| Cây tìm kiếm | Mọi khóa ở cây con trái nhỏ hơn khóa nút; mọi khóa ở cây con phải lớn hơn khóa nút |
| Heap | Khóa ở mỗi nút cha không lớn hơn khóa ở các nút con, với min-heap |
| Tập tài nguyên | Số tài nguyên đã cấp phát không vượt quá giới hạn; một tài nguyên không được cấp cho hai chủ thể cùng lúc |

Giả sử một hàng đợi dùng ba trường head, tail và size. Khi thêm phần tử vào hàng đợi rỗng, thao tác có thể phải cập nhật cả ba trường. Nếu luồng A đã đặt head nhưng chưa cập nhật tail và size, luồng B đọc trạng thái ở thời điểm đó có thể thấy một hàng đợi không hợp lệ.

Do đó, cần xác định **ranh giới của bất biến**: những trường nào phải được xem như một đơn vị nhất quán. Nếu nhiều trường cùng tạo nên một trạng thái logic, việc bảo vệ riêng từng trường có thể không đủ.

## 2. Phân biệt đọc đồng thời, ghi đồng thời và data race

### 2.1. Nhiều luồng chỉ đọc

Nhiều luồng thường có thể đọc cùng một cấu trúc nếu cấu trúc không bị thay đổi trong thời gian đó. Ví dụ, nhiều luồng có thể tìm kiếm trên một bảng tra cứu bất biến sau khi bảng đã được xây dựng xong.

Điều kiện “chỉ đọc” phải đúng với toàn bộ đường gọi. Một hàm nhìn bề ngoài là truy vấn vẫn có thể thay đổi bộ đếm thống kê, cache lười, con trỏ truy cập gần đây hoặc trạng thái nội bộ khác. Nếu các thay đổi đó không được đồng bộ, thao tác đọc vẫn có thể gây data race.

### 2.2. Có ít nhất một luồng cập nhật

Khi một luồng ghi trong lúc luồng khác đọc cùng dữ liệu, hoặc hai luồng cùng ghi vào một vị trí, chương trình cần cơ chế đồng bộ hóa phù hợp. Nếu không, thứ tự thực thi có thể làm mất cập nhật hoặc khiến luồng đọc thấy một trạng thái không nhất quán.

Ví dụ, biểu thức tăng biến thường:

~~~cpp
count = count + 1;
~~~

thực chất gồm đọc giá trị, tính giá trị mới và ghi lại. Nếu hai luồng cùng thực hiện, cả hai có thể đọc cùng giá trị cũ rồi cùng ghi một giá trị mới; một lần tăng bị mất.

### 2.3. Data race và race condition

Hai khái niệm này có liên quan nhưng không đồng nghĩa:

- **Data race** xảy ra khi nhiều luồng truy cập cùng một vùng nhớ, ít nhất một truy cập là ghi, các truy cập không được sắp thứ tự bằng cơ chế đồng bộ phù hợp và không phải tất cả đều là thao tác nguyên tử. Trong C++, data race dẫn đến hành vi không xác định (undefined behavior).
- **Race condition** là lỗi logic mà kết quả phụ thuộc vào thứ tự hoặc thời điểm các luồng chạy. Một chương trình có thể không có data race nhưng vẫn có race condition, chẳng hạn kiểm tra một điều kiện rồi thực hiện hành động sau đó trong hai vùng khóa riêng biệt.

Ví dụ, kiểm tra available lớn hơn 0 dưới khóa rồi nhả khóa, sau đó lấy một tài nguyên dưới khóa lần nữa vẫn có thể sai: luồng khác có thể lấy tài nguyên ở giữa hai bước. Toàn bộ thao tác “kiểm tra rồi lấy” phải được bảo vệ như một giao dịch logic.

## 3. Tính nguyên tử và tính tuyến tính hóa

Một thao tác là **nguyên tử** (atomic) theo nghĩa trừu tượng nếu các luồng khác quan sát nó như thể thao tác xảy ra trọn vẹn tại một thời điểm. Với cấu trúc dữ liệu đồng thời, tính chất này thường được mô tả bằng **tính tuyến tính hóa** (linearizability).

Một thao tác tuyến tính hóa được có thể xem như có một điểm hiệu lực duy nhất, nằm giữa lúc lời gọi bắt đầu và lúc trả kết quả. Ví dụ:

- Một lần push của hàng đợi có hiệu lực tại thời điểm nút mới được liên kết vào cấu trúc.
- Một lần pop có hiệu lực tại thời điểm phần tử đầu được lấy ra và trạng thái hàng đợi được cập nhật.
- Một lần đặt chỗ có hiệu lực tại thời điểm số lượng khả dụng được giảm trong cùng vùng bảo vệ.

Tính tuyến tính hóa giúp ta lý luận về cấu trúc dữ liệu như thể các thao tác xảy ra lần lượt theo một thứ tự hợp lệ, dù thực tế nhiều luồng có thể chạy đồng thời.

Không phải mọi API đồng thời đều cam kết tuyến tính hóa. Một API có thể cho phép truy vấn gần đúng hoặc trả về snapshot tại một thời điểm trước đó. Hợp đồng phải nói rõ điều gì được bảo đảm: giá trị mới nhất, một trạng thái nhất quán tại một thời điểm, hay kết quả có thể cũ nhưng an toàn.

## 4. Dùng mutex để bảo vệ một nhóm trạng thái

Mutex (mutual exclusion) cho phép chỉ một luồng đi vào vùng tới hạn tại một thời điểm. Những luồng khác phải chờ cho đến khi khóa được mở.

Một mẫu cơ bản trong C++ là dùng RAII: khóa được lấy khi đối tượng quản lý khóa được tạo và tự động nhả khi đối tượng ra khỏi phạm vi, kể cả khi có ngoại lệ.

Các ví dụ C++ trong bài dùng những tiện ích đồng bộ hóa của C++17 trở lên.

~~~cpp
#include <mutex>

std::mutex mutex;
int count = 0;

void increment() {
    std::lock_guard<std::mutex> lock(mutex);
    ++count;
}

int read_count() {
    std::lock_guard<std::mutex> lock(mutex);
    return count;
}
~~~

Trong ví dụ này, cả đọc lẫn ghi đều dùng cùng mutex. Không luồng nào có thể đọc count trong lúc luồng khác đang cập nhật nó dưới cùng khóa. Việc mở khóa và lấy lại cùng mutex cũng tạo quan hệ đồng bộ hóa cần thiết để luồng sau nhìn thấy các thay đổi đã được công bố bởi luồng trước.

### 4.1. Bảo vệ bất biến gồm nhiều trường

Xét một kho hàng có số lượng cho từng mã sản phẩm và tổng số đơn vị đang lưu. Bất biến là:

\[
\text{total} = \sum_{\text{sku}} \text{stock[sku]}
\quad\text{và}\quad
\text{stock[sku]} \ge 0.
\]

Thao tác đặt chỗ phải kiểm tra số lượng rồi cập nhật cả số lượng của mã hàng lẫn tổng kho. Nếu hai trường được bảo vệ riêng, một luồng đọc có thể thấy một trường đã đổi trong khi trường kia chưa đổi. Ta dùng một mutex chung cho toàn bộ trạng thái liên quan:

~~~cpp
#include <mutex>
#include <shared_mutex>
#include <string>
#include <unordered_map>
#include <utility>

class Inventory {
public:
    // Khởi tạo kho rỗng; các phương thức là cổng truy cập trạng thái.
    bool add(std::string sku, int quantity) {
        if (sku.empty() || quantity <= 0) {
            return false;
        }

        std::unique_lock lock(mutex_);
        stock_[std::move(sku)] += quantity;
        total_ += quantity;
        return true;
    }

    bool reserve(const std::string& sku, int quantity) {
        if (quantity <= 0) {
            return false;
        }

        std::unique_lock lock(mutex_);
        auto it = stock_.find(sku);
        if (it == stock_.end() || it->second < quantity) {
            return false;
        }

        // Kiểm tra và cả hai cập nhật nằm trong cùng vùng tới hạn.
        it->second -= quantity;
        total_ -= quantity;
        return true;
    }

    int available(const std::string& sku) const {
        std::shared_lock lock(mutex_);
        auto it = stock_.find(sku);
        return it == stock_.end() ? 0 : it->second;
    }

    int total() const {
        std::shared_lock lock(mutex_);
        return total_;
    }

private:
    mutable std::shared_mutex mutex_;
    std::unordered_map<std::string, int> stock_;
    int total_ = 0;
};
~~~

Các phương thức cập nhật lấy khóa độc quyền bằng std::unique_lock. Hai truy vấn available và total lấy khóa chia sẻ bằng std::shared_lock, nên nhiều truy vấn có thể chạy cùng lúc. Khi một luồng cập nhật giữ khóa độc quyền, mọi truy vấn và cập nhật khác phải chờ.

Ví dụ giả định số lượng và tổng kho không vượt giới hạn kiểu int; hệ thống thực tế cần kiểm tra tràn số và dùng kiểu số phù hợp. Lớp không trả về tham chiếu hoặc iterator vào stock_, vì chúng có thể bị dùng sau khi khóa đã được nhả. Nếu cần duyệt nhiều phần tử, hãy cung cấp một thao tác tạo bản sao/snapshot dưới khóa hoặc một API duyệt có quy định rõ thời gian giữ khóa.

### 4.2. Vì sao không khóa riêng từng biến?

Nếu stock_ và total_ có hai mutex riêng, một luồng đọc có thể lấy khóa của stock_ sau khi nó đã được cập nhật nhưng lấy khóa total_ trước khi tổng được cập nhật. Kết quả đọc kết hợp không phản ánh bất kỳ trạng thái hợp lệ nào.

Một khóa chung làm giảm mức song song, nhưng nó giữ bất biến đơn giản và dễ chứng minh. Chỉ nên chia nhỏ khóa khi đã xác định được các phần trạng thái độc lập và có cách xử lý các thao tác cần cập nhật nhiều phần cùng lúc.

## 5. Khi nào dùng atomic?

Atomic phù hợp với một biến độc lập hoặc một trạng thái nhỏ có thể cập nhật bằng thao tác nguyên tử đã được thư viện hỗ trợ. Ví dụ bộ đếm số yêu cầu:

~~~cpp
#include <atomic>
#include <cstdint>

std::atomic<std::uint64_t> request_count{0};

void record_request() {
    request_count.fetch_add(1, std::memory_order_relaxed);
}

std::uint64_t requests_seen() {
    return request_count.load(std::memory_order_relaxed);
}
~~~

fetch_add bảo đảm mỗi lần tăng là một read-modify-write nguyên tử, nên các lần tăng không ghi đè lẫn nhau. memory_order_relaxed phù hợp ở đây vì bộ đếm chỉ dùng để thống kê; nó không công bố dữ liệu khác và không dùng để điều phối quyền truy cập.

Atomic không tự động bảo vệ một bất biến trải trên nhiều biến. Giả sử ta có hai biến nguyên tử available và reserved. Mỗi biến được cập nhật an toàn riêng lẻ, nhưng một luồng đọc xen giữa hai lần cập nhật vẫn có thể thấy tổng của chúng không khớp. Nếu cần một snapshot nhất quán của cả cặp, hãy dùng một mutex chung, một biểu diễn trạng thái đóng gói trong một atomic đủ rộng, hoặc một giao thức snapshot được thiết kế và chứng minh riêng.

Không dùng volatile để thay thế atomic hoặc mutex. volatile trong C++ không cung cấp tính nguyên tử, không loại bỏ data race và không tạo quan hệ đồng bộ hóa giữa các luồng.

### 5.1. Thứ tự bộ nhớ ở mức cần thiết

Các thao tác atomic có thể dùng những mức thứ tự bộ nhớ khác nhau:

- relaxed: bảo đảm thao tác trên chính biến atomic là nguyên tử, không tạo thứ tự đồng bộ hóa cho các biến khác.
- release khi ghi và acquire khi đọc giá trị được công bố tương ứng: có thể tạo quan hệ đồng bộ hóa, giúp luồng đọc nhìn thấy các thao tác trước lần ghi release.
- seq_cst: thêm một thứ tự tổng thể nhất quán cho các thao tác tuần tự nhất quán, thường dễ lý luận hơn nhưng có thể có chi phí cao hơn tùy nền tảng.

Không nên chọn relaxed, acquire hay release chỉ để tăng tốc mà chưa xác định dữ liệu nào được công bố và quan hệ happens-before cần có. Với nhiều cấu trúc dữ liệu, mutex là cách đơn giản và ít sai sót hơn.

## 6. Tránh deadlock khi cần nhiều khóa

Deadlock xảy ra khi các luồng chờ nhau theo một chu trình và không luồng nào có thể tiếp tục. Ví dụ:

1. Luồng A giữ khóa mutex_x, sau đó chờ mutex_y.
2. Luồng B giữ mutex_y, sau đó chờ mutex_x.
3. A và B đều không thể lấy khóa còn lại để hoàn tất.

Có hai cách phổ biến để phòng tránh:

- Quy định một thứ tự khóa toàn cục, chẳng hạn luôn lấy khóa có ID nhỏ trước khóa có ID lớn.
- Dùng std::scoped_lock để lấy nhiều mutex cùng lúc bằng cơ chế tránh deadlock của thư viện chuẩn.

Ví dụ:

~~~cpp
#include <mutex>

std::mutex account_a_mutex;
std::mutex account_b_mutex;

void update_both_accounts() {
    std::scoped_lock lock(account_a_mutex, account_b_mutex);
    // Cập nhật hai tài khoản trong cùng vùng tới hạn.
}
~~~

Không gọi hàm callback không rõ hành vi, không thực hiện I/O chậm và không chờ một tác vụ khác trong khi đang giữ khóa nếu có thể tránh. Những hành động này kéo dài thời gian giữ khóa hoặc tạo thêm một thứ tự chờ khó kiểm soát. Nếu phải gọi mã bên ngoài, hãy cân nhắc chụp dữ liệu cần thiết dưới khóa, nhả khóa rồi mới gọi.

## 7. Dùng condition variable cho cấu trúc phải chờ

Một hàng đợi có thể cần cho luồng tiêu thụ chờ khi hàng đợi rỗng, hoặc cho luồng sản xuất chờ khi hàng đợi đạt dung lượng. condition_variable cho phép luồng ngủ cho đến khi điều kiện có khả năng thay đổi.

Điều kiện thực sự nằm trong trạng thái được bảo vệ bởi mutex; condition variable chỉ là cơ chế báo thức. Mẫu chờ phải kiểm tra lại predicate vì có thể có lần đánh thức giả (spurious wakeup) hoặc luồng khác đã lấy phần tử trước khi luồng hiện tại chạy lại:

~~~cpp
#include <condition_variable>
#include <mutex>
#include <optional>
#include <queue>

class BlockingQueue {
public:
    std::optional<int> pop() {
        std::unique_lock lock(mutex_);
        not_empty_.wait(lock, [this] {
            return closed_ || !items_.empty();
        });

        if (items_.empty()) {
            return std::nullopt; // Hàng đợi đã đóng và không còn phần tử.
        }

        int value = items_.front();
        items_.pop();
        return value;
    }

    void push(int value) {
        {
            std::lock_guard lock(mutex_);
            if (closed_) {
                return;
            }
            items_.push(value);
        }
        not_empty_.notify_one();
    }

    void close() {
        {
            std::lock_guard lock(mutex_);
            closed_ = true;
        }
        not_empty_.notify_all();
    }

private:
    std::mutex mutex_;
    std::condition_variable not_empty_;
    std::queue<int> items_;
    bool closed_ = false;
};
~~~

Trong ví dụ, items_ và closed_ luôn được đọc/ghi dưới cùng mutex. wait tạm thời nhả khóa khi ngủ và lấy lại khóa trước khi kiểm tra predicate. push thay đổi trạng thái dưới khóa rồi thông báo sau khi nhả khóa; close đánh thức mọi luồng đang chờ để chúng có thể kết thúc.

Đây là hàng đợi không giới hạn dung lượng. Nếu cần hàng đợi có giới hạn, phải bổ sung điều kiện not_full, chờ khi đầy và đánh thức luồng sản xuất sau khi một phần tử được lấy ra. Không được chỉ kiểm tra kích thước hàng đợi ngoài khóa rồi mới chèn, vì một luồng khác có thể thay đổi kích thước ở giữa hai bước.

## 8. Những chiến lược khác cho dữ liệu đọc nhiều

Khóa độc quyền chung thường dễ triển khai, nhưng có thể giới hạn mức song song. Một số chiến lược khác phù hợp với mẫu truy cập cụ thể:

### 8.1. Read-write lock

std::shared_mutex cho phép nhiều luồng giữ khóa chia sẻ cùng lúc và yêu cầu khóa độc quyền cho cập nhật. Nó hữu ích khi đọc thường xuyên, cập nhật ít và thời gian đọc đủ dài để bù chi phí quản lý khóa. Nếu vùng tới hạn rất ngắn hoặc số luồng ghi cao, read-write lock có thể không nhanh hơn mutex thường. Chính sách ưu tiên reader/writer phụ thuộc triển khai; không nên mặc định rằng writer luôn được phục vụ công bằng.

### 8.2. Dữ liệu bất biến và snapshot

Nếu dữ liệu thay đổi theo từng đợt nhưng được đọc rất nhiều, có thể tạo một phiên bản mới rồi công bố phiên bản đó cho các luồng đọc. Mỗi reader giữ một tham chiếu đến snapshot bất biến; writer chuẩn bị bản sao hoặc cấu trúc mới rồi thay phiên bản hiện hành. Reader không phải khóa từng truy vấn, nhưng writer có thể tốn bộ nhớ và thời gian sao chép.

### 8.3. Sharding và khóa theo vùng

Một bảng băm có thể chia thành nhiều shard, mỗi shard có mutex riêng. Các thao tác trên những shard khác nhau có thể chạy song song. Tuy nhiên, thao tác duyệt toàn bảng, đổi kích thước hoặc cập nhật nhiều shard cần một giao thức phối hợp và thứ tự khóa rõ ràng. Chia khóa chỉ hiệu quả khi các thao tác thực sự phân tán trên nhiều vùng.

### 8.4. Lock-free và wait-free

Thuật toán lock-free dùng atomic và thao tác compare-and-swap để cho phép ít nhất một luồng tiến triển trong một số điều kiện; wait-free đặt giới hạn số bước cho từng luồng. Những thuật toán này có thể giảm chờ khóa nhưng khó thiết kế và kiểm chứng hơn. Với danh sách hoặc cây dùng con trỏ, còn phải xử lý thời điểm giải phóng nút: một luồng không được đọc nút đã bị luồng khác giải phóng. Các kỹ thuật như hazard pointer hoặc epoch-based reclamation giải quyết vấn đề vòng đời bộ nhớ. Chỉ dùng compare-and-swap không tự giải quyết được an toàn bộ nhớ hay vấn đề ABA.

## 9. Chi phí và giới hạn của đồng bộ hóa

Đồng bộ hóa giúp bảo vệ tính đúng đắn nhưng cũng có chi phí:

- **Tranh chấp khóa:** nhiều luồng muốn cùng một mutex khiến một số luồng phải chờ.
- **Vùng tới hạn dài:** càng nhiều công việc nằm trong khóa, thời gian chờ càng lớn.
- **Độ hạt khóa:** một khóa cho toàn cấu trúc dễ chứng minh nhưng hạn chế song song; nhiều khóa tăng song song nhưng làm phức tạp các thao tác liên vùng.
- **Cache coherence:** các luồng ghi cùng một biến hoặc các biến nằm gần nhau có thể làm cache line di chuyển giữa lõi CPU.
- **Công bằng và tiến triển:** một luồng có thể chờ lâu nếu chính sách lập lịch hoặc chính sách khóa không bảo đảm công bằng.

Định luật Amdahl nhắc rằng phần công việc bắt buộc tuần tự giới hạn mức tăng tốc tổng thể. Nếu mọi thao tác đều phải giữ một mutex chung trong phần lớn thời gian, tăng số luồng không làm hệ thống nhanh lên tương ứng; đôi khi còn chậm hơn do tranh chấp.

Độ phức tạp Big-O của thao tác trên cấu trúc dữ liệu vẫn hữu ích, nhưng cần bổ sung chi phí chờ và số luồng tranh chấp. Một thao tác tìm kiếm O(1) trong bảng băm vẫn có thể chậm nếu mọi truy vấn phải chờ một khóa toàn cục. Ngược lại, một thao tác có thêm vài phép tính nhưng dùng dữ liệu bất biến có thể phục vụ nhiều reader hiệu quả hơn.

## 10. Quy trình thiết kế và kiểm tra

Khi làm cho một cấu trúc dữ liệu dùng được từ nhiều luồng, hãy đi theo các bước:

1. **Liệt kê trạng thái chia sẻ:** trường dữ liệu, con trỏ, bộ đếm, cờ trạng thái và bộ nhớ mà nhiều luồng có thể truy cập.
2. **Viết bất biến:** xác định những quan hệ phải đúng sau mỗi thao tác công khai.
3. **Xác định nhóm bảo vệ:** các trường cùng tham gia một bất biến thường cần cùng một khóa hoặc một giao thức nguyên tử đã được chứng minh.
4. **Định nghĩa hợp đồng API:** thao tác nào tuyến tính hóa được, reader có thể thấy snapshot cũ không, iterator hoặc tham chiếu sống bao lâu?
5. **Chọn đồng bộ hóa đơn giản nhất đáp ứng hợp đồng:** mutex trước; read-write lock, atomic, sharding hoặc lock-free chỉ khi mẫu truy cập và phép đo biện minh.
6. **Kiểm soát thứ tự khóa và vòng đời:** quy định thứ tự lấy nhiều khóa, tránh gọi mã bên ngoài trong vùng tới hạn và bảo đảm nút không bị giải phóng khi reader còn dùng.
7. **Kiểm thử lịch chạy khác nhau:** tạo nhiều reader/writer, thử trạng thái rỗng/đầy và cập nhật cạnh tranh, kiểm tra bất biến sau mỗi lượt hoặc sau khi các luồng dừng.

Các công cụ như ThreadSanitizer có thể giúp phát hiện data race trong những đường chạy đã thực thi. Chúng không chứng minh rằng không có race condition, deadlock hoặc lỗi logic trong mọi lịch chạy. Cần kết hợp kiểm thử với lập luận về bất biến và hợp đồng đồng thời.

## 11. Ghi nhớ

Muốn nhiều luồng cùng sử dụng một cấu trúc dữ liệu, trước hết phải xác định bất biến nào cần được giữ và những trường nào cùng tạo nên trạng thái hợp lệ. Mutex bảo vệ một vùng trạng thái gồm nhiều trường; shared mutex cho phép nhiều reader cùng truy cập khi không có writer; atomic phù hợp với biến độc lập và các chuyển trạng thái nhỏ đã được thiết kế rõ ràng.

Một thao tác đồng thời tốt cần có hợp đồng quan sát rõ ràng, chẳng hạn tính tuyến tính hóa hoặc snapshot nhất quán. Condition variable phải chờ trên predicate được bảo vệ bởi mutex. Khi có nhiều khóa, cần thứ tự khóa nhất quán hoặc cơ chế tránh deadlock. Với cấu trúc đọc nhiều, snapshot bất biến và sharding có thể tăng song song, còn lock-free đòi hỏi xử lý kỹ vòng đời bộ nhớ.

Đồng bộ hóa là một phần của thiết kế cấu trúc dữ liệu: nó ảnh hưởng đến tính đúng đắn, độ phức tạp thực tế, bộ nhớ và khả năng mở rộng theo số luồng. Hãy bắt đầu bằng bất biến và cơ chế đơn giản có thể chứng minh, sau đó đo tranh chấp trước khi tối ưu.

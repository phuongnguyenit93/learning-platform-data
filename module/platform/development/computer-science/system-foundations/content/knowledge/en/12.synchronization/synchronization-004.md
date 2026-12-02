# Semaphore, biến điều kiện và cách phối hợp trạng thái chờ

## 1. Vì sao luồng cần cơ chế chờ và đánh thức?

Trong một chương trình đồng thời, nhiều luồng (thread) có thể cần dùng chung tài nguyên hoặc phối hợp thứ tự thực hiện. Một luồng có thể phải chờ đến khi một vị trí trong bộ đệm trống, một công việc xuất hiện trong hàng đợi, một tài nguyên được trả lại hoặc một trạng thái dùng chung chuyển sang điều kiện mong muốn.

Nếu luồng liên tục kiểm tra điều kiện trong một vòng lặp, nó đang **busy waiting** (chờ bận). Cách này tiêu thụ CPU dù chưa có việc để làm. Một cơ chế đồng bộ phù hợp cho phép luồng chuyển sang trạng thái chờ và chỉ tiếp tục khi có sự kiện hoặc trạng thái cần thiết.

Hai cơ chế thường gặp là:

- **Semaphore**: một bộ đếm đồng bộ hóa số lượng giấy phép (permit) hoặc sự kiện đang chờ được tiêu thụ.
- **Biến điều kiện** (condition variable): cho phép luồng ngủ trong khi một điều kiện trên trạng thái dùng chung chưa đúng, rồi được đánh thức để kiểm tra lại điều kiện.

Cả hai đều hỗ trợ phối hợp trạng thái chờ, nhưng lưu giữ thông tin theo cách khác nhau. Semaphore giữ số permit; biến điều kiện không lưu thông báo để dùng về sau. Khi dùng biến điều kiện, trạng thái thực tế phải được lưu ở một biến hoặc cấu trúc dữ liệu dùng chung và được bảo vệ bằng mutex.

Trong Computer Science System Foundations, chủ đề này nối các khái niệm tiến trình, luồng, vùng tới hạn, mutex và lập lịch CPU với cách hệ điều hành đưa luồng vào hàng đợi chờ, đánh thức luồng và quản lý quyền truy cập tài nguyên.

## 2. Ôn lại vùng tới hạn và mutex

Khi nhiều luồng truy cập cùng dữ liệu và ít nhất một luồng có thể sửa dữ liệu đó, chương trình có nguy cơ **race condition**. Kết quả có thể phụ thuộc vào thứ tự xen kẽ giữa các thao tác của luồng.

**Vùng tới hạn** (critical section) là đoạn mã truy cập trạng thái dùng chung cần được bảo vệ. **Mutex** (mutual exclusion lock) bảo đảm tại một thời điểm chỉ một luồng sở hữu khóa và đi vào vùng tới hạn được bảo vệ bởi mutex đó.

Ví dụ, hai luồng cùng tăng biến đếm:

~~~text
counter = counter + 1
~~~

Phép tăng có thể gồm đọc, tính toán và ghi. Nếu hai luồng cùng đọc giá trị 10 trước khi ghi, cả hai có thể ghi 11, khiến một lần tăng bị mất. Dùng mutex quanh thao tác đọc-sửa-ghi giúp tuần tự hóa những lần cập nhật:

~~~text
lock(mutex)
counter = counter + 1
unlock(mutex)
~~~

Mutex giải quyết độc quyền truy cập trong vùng tới hạn. Tuy nhiên, mutex không tự biểu diễn số lượng tài nguyên còn trống hoặc thông báo rằng một điều kiện nghiệp vụ đã trở thành đúng. Semaphore và biến điều kiện bổ sung khả năng phối hợp đó.

## 3. Semaphore là gì?

**Semaphore** là đối tượng đồng bộ có một bộ đếm nguyên không âm và các thao tác nguyên tử để lấy hoặc trả permit. Tên thao tác tùy API, thường gặp:

- `wait`, `P`, `down` hoặc `acquire`: lấy một permit. Nếu bộ đếm lớn hơn 0, giảm bộ đếm và tiếp tục; nếu bằng 0, luồng phải chờ.
- `post`, `V`, `up` hoặc `release`: trả một permit bằng cách tăng bộ đếm hoặc đánh thức một luồng đang chờ.

Điểm quan trọng là kiểm tra bộ đếm và giảm bộ đếm phải diễn ra như một thao tác nguyên tử. Hai luồng không được cùng thấy một permit cuối cùng rồi cùng lấy nó.

~~~text
Semaphore S = 2

acquire(S)  -> S = 1, tiếp tục
acquire(S)  -> S = 0, tiếp tục
acquire(S)  -> S = 0, phải chờ
release(S)  -> trao permit cho luồng chờ hoặc tăng S
~~~

Số đếm biểu diễn lượng permit sẵn có, không nhất thiết là số luồng đang chạy. Khi một luồng lấy permit thành công, nó có quyền sử dụng một đơn vị tài nguyên hoặc đi qua một điểm đồng bộ theo giao thức của chương trình.

### 3.1. Semaphore đếm (counting semaphore)

**Counting semaphore** có thể giữ nhiều permit. Nếu có `N` tài nguyên đồng nhất, có thể khởi tạo semaphore bằng `N`. Mỗi luồng cần một tài nguyên phải acquire trước khi sử dụng và release khi dùng xong.

Ví dụ, một dịch vụ có 5 kết nối cơ sở dữ liệu trong pool:

~~~text
connections = Semaphore(5)

acquire(connections)
try:
    use_one_database_connection()
finally:
    release(connections)
~~~

Tối đa 5 luồng có thể giữ permit cùng lúc. Luồng thứ sáu phải chờ cho đến khi có permit được trả lại. Trong mã thực tế, việc lấy và trả kết nối cần đi cùng vòng đời tài nguyên, xử lý lỗi và hủy tác vụ đúng cách.

Counting semaphore cũng có thể dùng để đếm số mục đang có trong hàng đợi, số vị trí còn trống hoặc số sự kiện đã được phát ra nhưng chưa tiêu thụ.

### 3.2. Semaphore nhị phân (binary semaphore)

**Binary semaphore** chỉ có hai trạng thái đếm 0 hoặc 1. Nó có thể dùng để báo hiệu một sự kiện hoặc giới hạn một luồng đi qua một đoạn xử lý tại một thời điểm.

Binary semaphore có vẻ giống mutex nhưng không hoàn toàn tương đương:

| Đặc điểm | Mutex | Binary semaphore |
|---|---|---|
| Mục tiêu chính | Bảo vệ vùng tới hạn | Đồng bộ permit hoặc báo hiệu |
| Quyền sở hữu | Thường có chủ sở hữu; luồng khóa phải là luồng mở khóa | Thường không gắn quyền sở hữu với luồng gọi release |
| Trạng thái | Khóa/mở | Bộ đếm 0 hoặc 1 |
| Dùng cho bảo vệ dữ liệu | Phù hợp, có quy tắc ownership | Có thể làm được nhưng dễ sai giao thức |
| Báo hiệu giữa hai luồng | Không phải mục đích chính | Một luồng có thể signal để luồng khác tiếp tục |

Nếu cần bảo vệ dữ liệu dùng chung, ưu tiên mutex vì quy tắc sở hữu rõ ràng. Nếu cần truyền một permit hoặc tín hiệu giữa các luồng, semaphore có thể phù hợp hơn.

### 3.3. Semaphore không tự giới hạn số lần release

Một semaphore đếm có thể tăng khi gọi `release`. Nếu chương trình release nhiều hơn số permit đã acquire, bộ đếm có thể lớn hơn giới hạn tài nguyên thực tế. Điều này làm mất tác dụng giới hạn đồng thời. Một số API có giới hạn tối đa và báo lỗi khi vượt; một số API khác cho phép tăng không giới hạn.

Chương trình phải bảo đảm mỗi permit được trả đúng một lần theo giao thức. Cần đặt release trong nhánh cleanup hoặc `finally` để tránh rò rỉ permit khi có ngoại lệ, đồng thời tránh release hai lần khi xử lý lỗi.

## 4. Semaphore phối hợp producer và consumer

Bài toán **producer-consumer** (nhà sản xuất - người tiêu thụ) có một bộ đệm hữu hạn. Producer tạo mục và đưa vào bộ đệm; consumer lấy mục ra để xử lý.

Hai điều kiện cần phối hợp:

- Producer chỉ được thêm mục khi còn vị trí trống.
- Consumer chỉ được lấy mục khi bộ đệm có ít nhất một mục.

Ngoài ra, thao tác thay đổi cấu trúc hàng đợi phải được bảo vệ để hai luồng không làm hỏng trạng thái dùng chung.

### 4.1. Ba semaphore cho bộ đệm hữu hạn

Với bộ đệm có sức chứa `N`, có thể dùng:

- `empty = Semaphore(N)`: số vị trí còn trống.
- `full = Semaphore(0)`: số mục đã có.
- `mutex = Mutex()`: bảo vệ thao tác đọc/ghi cấu trúc bộ đệm.

Producer:

~~~text
produce(item):
    acquire(empty)       # chờ một vị trí trống
    lock(mutex)
    buffer.push(item)
    unlock(mutex)
    release(full)        # báo có thêm một mục
~~~

Consumer:

~~~text
consume():
    acquire(full)        # chờ có ít nhất một mục
    lock(mutex)
    item = buffer.pop()
    unlock(mutex)
    release(empty)       # báo có thêm một vị trí trống
    return item
~~~

`empty` và `full` biểu diễn điều kiện số lượng; `mutex` bảo vệ cấu trúc hàng đợi. Producer không thể thêm khi đầy và consumer không thể lấy khi rỗng. Nhiều producer và consumer có thể cùng tồn tại, nhưng mỗi lần sửa cấu trúc hàng đợi vẫn diễn ra bên trong vùng tới hạn.

### 4.2. Vì sao thứ tự acquire quan trọng?

Producer acquire `empty` trước khi khóa mutex. Consumer acquire `full` trước khi khóa mutex. Nếu một luồng giữ mutex rồi chờ một semaphore mà chỉ luồng khác mới có thể release, hệ thống có thể deadlock.

Ví dụ sai:

~~~text
lock(mutex)
acquire(full)       # có thể chờ trong khi vẫn giữ mutex
item = buffer.pop()
unlock(mutex)
~~~

Nếu buffer rỗng, consumer chờ `full` nhưng vẫn giữ mutex. Producer cần mutex để thêm mục và release `full`, nên producer cũng bị chặn. Không luồng nào có thể tiến triển.

Quy tắc thực hành là không giữ mutex bảo vệ cấu trúc trong lúc chờ một điều kiện có thể chỉ được làm đúng bởi luồng cần chính mutex đó. Hãy thiết kế thứ tự acquire/release sao cho luồng đang chờ không giữ khóa cần thiết cho luồng tạo điều kiện.

### 4.3. Bất biến của bộ đệm

Trong trạng thái ổn định, nếu bộ đệm có sức chứa `N`, số mục hiện có là `count`, ta có:

~~~text
0 <= count <= N
empty_permits = N - count
full_permits  = count
~~~

Khi producer lấy một permit `empty`, nó dành trước một vị trí. Khi consumer lấy một permit `full`, nó dành trước một mục để tiêu thụ. Những permit đã được acquire nhưng thao tác thêm/lấy chưa hoàn tất cần được xem là đang được giữ bởi luồng đó; vì vậy, trong lúc thao tác đang diễn ra, bộ đếm semaphore có thể tạm thời chưa bằng số lượng thực tế nhìn thấy trong buffer. Giao thức vẫn phải bảo đảm tổng trạng thái nhất quán khi các thao tác hoàn tất.

Nếu thao tác push hoặc pop có thể thất bại sau khi acquire permit, chương trình phải hoàn trả permit phù hợp. Ví dụ, nếu producer đã acquire `empty` nhưng không thể tạo mục và thêm vào buffer, nó phải release lại `empty`; nếu không, vị trí trống bị mất khỏi bộ đếm.

## 5. Semaphore dùng để báo hiệu sự kiện

Semaphore có thể lưu một tín hiệu đến trước khi luồng nhận bắt đầu chờ. Ví dụ, một luồng khởi tạo tài nguyên rồi release semaphore; luồng khác acquire sau đó vẫn nhận được permit đã được tích lũy.

~~~text
Semaphore ready = 0

Luồng A: initialize()
         release(ready)

Luồng B: acquire(ready)
         use_initialized_resource()
~~~

Nếu luồng A release trước khi luồng B gọi acquire, bộ đếm trở thành 1. Khi B acquire, nó lấy permit và tiếp tục. Đây là khác biệt quan trọng với biến điều kiện: một notification của condition variable không được lưu lại thành permit nếu chưa có luồng chờ.

Semaphore chỉ cho biết permit hoặc tín hiệu đã có; dữ liệu thực tế và quan hệ đồng bộ bộ nhớ vẫn phải được quản lý đúng. Trong API đồng bộ chuẩn, thao tác release/acquire thường thiết lập quan hệ đồng bộ cần thiết, nhưng chương trình phải dùng đúng primitive và không thay bằng biến đếm thường không nguyên tử.

## 6. Biến điều kiện (condition variable)

**Condition variable** là primitive cho phép một luồng chờ cho đến khi một điều kiện trên trạng thái dùng chung có thể đã thay đổi. Nó thường được dùng cùng mutex:

- Mutex bảo vệ trạng thái và điều kiện cần kiểm tra.
- Condition variable cung cấp thao tác chờ và đánh thức.
- Một biến hoặc cấu trúc dữ liệu lưu trạng thái thật, ví dụ hàng đợi có rỗng hay không.

Condition variable không phải nơi lưu điều kiện và cũng không phải bộ đếm sự kiện. Nó chỉ là cơ chế phối hợp để luồng chờ ngủ trong lúc điều kiện chưa thỏa.

Ví dụ, consumer cần chờ đến khi hàng đợi có phần tử. Điều kiện thật là `!queue.empty()`; hàng đợi và việc kiểm tra điều kiện được bảo vệ bằng mutex.

### 6.1. wait phải phối hợp nguyên tử với mutex

Một thao tác wait chuẩn thực hiện hai việc gắn với nhau:

1. Đưa luồng vào trạng thái chờ trên condition variable.
2. Nhả mutex một cách nguyên tử với việc bắt đầu chờ.

Khi được đánh thức, luồng phải lấy lại mutex trước khi wait trả quyền điều khiển cho mã gọi. Vì vậy, luồng kiểm tra lại trạng thái dưới sự bảo vệ của mutex.

Tính nguyên tử giữa nhả khóa và bắt đầu chờ ngăn tình huống **lost wakeup** (mất tín hiệu đánh thức): nếu consumer đã kiểm tra hàng đợi rỗng và vẫn giữ mutex, producer không thể chen vào thay đổi hàng đợi trước khi consumer đăng ký chờ. Khi consumer gọi wait, nó nhả mutex và đi vào hàng đợi chờ theo thao tác nguyên tử; sau đó producer mới có thể lấy mutex, thêm phần tử và notify.

### 6.2. Mẫu sử dụng đúng: kiểm tra predicate trong vòng lặp

Mẫu phổ biến:

~~~cpp
#include <condition_variable>
#include <mutex>
#include <queue>
#include <utility>

std::mutex m;
std::condition_variable cv;
std::queue<Item> queue;

Item consume() {
    std::unique_lock<std::mutex> lock(m);

    while (queue.empty()) {
        cv.wait(lock);
    }

    Item item = queue.front();
    queue.pop();
    return item;
}

void produce(Item item) {
    {
        std::lock_guard<std::mutex> lock(m);
        queue.push(std::move(item));
    }
    cv.notify_one();
}
~~~

Consumer lấy mutex rồi kiểm tra predicate `queue.empty()`. Nếu hàng đợi rỗng, `wait` nhả mutex và ngủ. Producer lấy mutex, thêm mục, nhả mutex rồi gọi `notify_one`. Consumer được đánh thức, lấy lại mutex và kiểm tra hàng đợi lần nữa trước khi lấy mục.

Có thể dùng overload `wait(lock, predicate)` để thư viện thực hiện vòng lặp:

~~~cpp
cv.wait(lock, [&] { return !queue.empty(); });
~~~

Overload này tương đương về ý tưởng với:

~~~cpp
while (!predicate()) {
    cv.wait(lock);
}
~~~

Predicate phải được kiểm tra khi đang giữ đúng mutex bảo vệ trạng thái. Không nên đọc `queue.empty()` ngoài khóa rồi mới quyết định có wait hay không.

### 6.3. Vì sao phải dùng while thay vì if?

Một luồng được đánh thức không có nghĩa điều kiện chắc chắn còn đúng khi nó lấy lại mutex. Có một số lý do:

- **Spurious wakeup**: API cho phép luồng thức dậy dù không có notification tương ứng.
- Nhiều consumer cùng được đánh thức; luồng khác có thể lấy phần tử trước.
- Một notification có thể đánh thức một luồng, nhưng trạng thái có thể thay đổi trước khi luồng đó giành lại mutex.
- Predicate có thể gồm nhiều điều kiện và chỉ một số điều kiện đã thay đổi.

Vì vậy, luôn kiểm tra lại predicate trong vòng lặp. Nếu điều kiện vẫn sai, luồng tiếp tục wait. Chỉ dùng `if` có thể khiến luồng lấy dữ liệu khi hàng đợi vẫn rỗng hoặc tiến hành công việc khi điều kiện chưa thỏa.

## 7. notify_one và notify_all

Condition variable thường cung cấp hai thao tác đánh thức:

- `notify_one`: đánh thức một luồng đang chờ, nếu có.
- `notify_all`: đánh thức tất cả luồng đang chờ.

Chọn thao tác dựa vào thay đổi trạng thái và số luồng có thể tiếp tục:

| Tình huống | Lựa chọn thường gặp | Lý do |
|---|---|---|
| Producer thêm một mục vào hàng đợi | `notify_one` | Một consumer có thể lấy mục mới |
| Trạng thái thay đổi khiến nhiều waiter cùng đủ điều kiện | `notify_all` | Cần cho tất cả waiter đánh giá lại predicate |
| Một tài nguyên đơn lẻ được trả về | `notify_one` | Thường chỉ một luồng có thể sử dụng tài nguyên đó |
| Hệ thống chuyển sang trạng thái đóng và mọi waiter cần thoát | `notify_all` | Tất cả waiter phải thức dậy để quan sát trạng thái đóng |

`notify_all` có thể tạo **thundering herd** ở phía máy khách: nhiều luồng cùng thức dậy, tranh mutex, nhưng chỉ một số luồng có thể tiếp tục. Vì vậy, hãy dùng `notify_one` khi một thay đổi chỉ giúp một waiter tiến triển và dùng `notify_all` khi mọi waiter cần kiểm tra trạng thái mới.

Notification không trao mutex cho luồng được đánh thức. Luồng đó chỉ trở thành runnable/ready và phải cạnh tranh để lấy lại mutex; nó chỉ tiếp tục sau khi wait hoàn tất và mutex đã được sở hữu lại.

## 8. Lost wakeup và spurious wakeup

Hai hiện tượng này thường bị nhầm lẫn nhưng khác nhau:

- **Lost wakeup**: notification xảy ra trong khoảng thời gian luồng chưa đăng ký chờ, nên luồng bỏ lỡ tín hiệu và có thể ngủ mãi dù điều kiện đã đúng.
- **Spurious wakeup**: luồng đang chờ được đánh thức mà không có notification tương ứng hoặc không có thay đổi predicate mà nó cần.

### 8.1. Ví dụ lost wakeup khi không phối hợp mutex

Giả sử consumer làm theo cách sai:

~~~text
if queue_is_empty():
    wait(cv)
~~~

Nếu consumer kiểm tra hàng đợi rỗng, sau đó producer thêm mục và notify trước khi consumer thực sự đăng ký chờ, notification có thể bị mất. Consumer tiếp tục wait dù hàng đợi đã có dữ liệu.

Để tránh lỗi, producer và consumer phải bảo vệ predicate bằng cùng mutex. Consumer giữ mutex khi kiểm tra điều kiện; wait nhả mutex và bắt đầu chờ nguyên tử; producer chỉ có thể thay đổi predicate sau khi lấy được mutex. Điều này tạo thứ tự rõ ràng giữa kiểm tra và đăng ký chờ.

### 8.2. Spurious wakeup không phải lỗi của chương trình

Một API condition variable có thể cho phép spurious wakeup. Mã gọi phải được viết để chịu được việc đó bằng cách kiểm tra lại predicate trong vòng lặp. Không nên giả định một lần wait trả về đồng nghĩa đã có phần tử, permit hoặc tài nguyên.

### 8.3. Notification không được lưu lại

Nếu không có luồng nào chờ khi `notify_one` được gọi, notification không được giữ lại để trao cho luồng đến sau. Điều đó không gây lỗi nếu chương trình dựa trên predicate được bảo vệ bởi mutex:

- Nếu producer đã thêm phần tử trước khi consumer bắt đầu, consumer lấy mutex và thấy hàng đợi không rỗng nên không cần wait.
- Nếu consumer đã thấy hàng đợi rỗng, nó gọi wait trong lúc còn giữ mutex; producer phải đợi đến khi wait nhả mutex rồi mới thêm phần tử và notify.

Điểm này khác semaphore: `release` có thể tăng bộ đếm, nên permit vẫn tồn tại nếu chưa có luồng acquire.

## 9. Dùng condition variable với nhiều predicate

Một condition variable có thể phục vụ nhiều điều kiện, miễn là chúng được quản lý rõ ràng dưới cùng mutex hoặc theo quy tắc đồng bộ được API hỗ trợ.

Ví dụ, một hàng đợi có thể có hai predicate:

- `!queue.empty()`: có dữ liệu để consumer lấy.
- `closed || !queue.empty()`: consumer có thể tiếp tục vì có dữ liệu hoặc hàng đợi đã đóng.

Consumer cần thoát khi hàng đợi đóng và không còn dữ liệu:

~~~cpp
std::unique_lock<std::mutex> lock(m);
cv.wait(lock, [&] {
    return closed || !queue.empty();
});

if (queue.empty() && closed) {
    return; // không còn việc và hàng đợi đã đóng
}

Item item = queue.front();
queue.pop();
~~~

Luồng đóng hàng đợi phải cập nhật `closed` dưới cùng mutex rồi gọi `notify_all`, để mọi consumer đang chờ có cơ hội kiểm tra predicate và thoát.

Nếu nhiều loại waiter dùng chung một condition variable nhưng có predicate khác nhau, `notify_one` có thể đánh thức một luồng không đủ điều kiện trong khi luồng đủ điều kiện vẫn ngủ. Khi đó, cần cân nhắc `notify_all`, tách condition variable theo loại predicate hoặc thiết kế lại giao thức để notification đánh thức đúng nhóm waiter.

## 10. Chờ có thời hạn và hủy chờ

Một số API cung cấp `wait_for` hoặc `wait_until` để luồng chỉ chờ tối đa một khoảng thời gian hoặc đến deadline. Timeout của wait không có nghĩa predicate đã đúng; luồng vẫn phải kiểm tra lại trạng thái.

Ví dụ khái niệm:

~~~cpp
std::unique_lock<std::mutex> lock(m);
bool ready = cv.wait_for(
    lock,
    std::chrono::milliseconds(500),
    [&] { return !queue.empty() || closed; }
);

if (!ready) {
    // Hết thời gian mà predicate vẫn chưa đúng.
}
~~~

Khi có timeout, chương trình cần quyết định trả lỗi, thử lại theo chính sách khác hay hủy tác vụ. Nếu dùng `wait_until`, nên ưu tiên deadline monotonic khi API cung cấp đồng hồ phù hợp để thay đổi đồng hồ lịch không làm sai thời lượng chờ.

Việc hủy một luồng đang chờ cũng cần được thiết kế rõ. Một cách thường dùng là cập nhật predicate hủy (ví dụ `cancelled = true`) dưới mutex rồi gọi `notify_all`; các waiter thức dậy, kiểm tra cờ hủy và thoát an toàn. Không nên hủy cưỡng bức một luồng khi nó đang giữ mutex hoặc đang thay đổi cấu trúc dữ liệu.

## 11. Semaphore và condition variable khác nhau thế nào?

Hai cơ chế đều có thể làm luồng ngủ và được đánh thức, nhưng mô hình sử dụng khác nhau:

| Tiêu chí | Semaphore | Condition variable |
|---|---|---|
| Thông tin được lưu | Số permit hiện có | Không lưu số notification |
| Signal trước khi có waiter | Permit vẫn được giữ trong bộ đếm | Notification không được lưu lại |
| Điều kiện thực tế | Thường được biểu diễn bằng số permit | Predicate nằm trong trạng thái dùng chung |
| Mutex đi kèm | Có thể cần để bảo vệ cấu trúc dữ liệu; semaphore tự quản lý permit | Thường phải dùng mutex bảo vệ predicate |
| Dạng chờ | Acquire cho đến khi có permit | Wait trong khi predicate chưa đúng |
| Dùng phổ biến | Pool tài nguyên, đếm mục, đồng bộ sự kiện | Hàng đợi, trạng thái sẵn sàng, đóng/hủy, nhiều điều kiện |

Chọn primitive theo ý nghĩa của trạng thái:

- Nếu cần đếm số tài nguyên hoặc số sự kiện chưa được tiêu thụ, semaphore thường diễn đạt trực tiếp hơn.
- Nếu cần chờ một biểu thức logic trên nhiều biến trạng thái, condition variable cùng mutex thường phù hợp hơn.
- Nếu cần bảo vệ dữ liệu trong vùng tới hạn, dùng mutex. Không nên dùng semaphore nhị phân chỉ vì nó có hai trạng thái nếu API đã có mutex với quy tắc sở hữu rõ ràng.

### 11.1. Ví dụ: một tín hiệu hoàn tất

Với semaphore khởi tạo bằng 0:

~~~text
worker:
    perform_task()
    release(done)

main:
    acquire(done)
    continue_after_task()
~~~

Nếu worker hoàn thành trước khi main gọi acquire, permit vẫn được giữ. Main không bỏ lỡ sự kiện.

Với condition variable, trạng thái hoàn tất phải được lưu riêng:

~~~cpp
std::mutex m;
std::condition_variable cv;
bool done = false;

void worker() {
    perform_task();
    {
        std::lock_guard<std::mutex> lock(m);
        done = true;
    }
    cv.notify_one();
}

void main_thread() {
    std::unique_lock<std::mutex> lock(m);
    cv.wait(lock, [&] { return done; });
    lock.unlock();
    continue_after_task();
}
~~~

Nếu worker đặt `done = true` và notify trước khi main chờ, main vẫn thấy predicate đúng và không ngủ. Notification không được lưu, nhưng trạng thái `done` được lưu và kiểm tra dưới mutex.

## 12. Monitor: kết hợp mutex và condition variable

**Monitor** là một mô hình đồng bộ đóng gói trạng thái dùng chung cùng các thao tác truy cập trạng thái đó. Chỉ một luồng được thực hiện bên trong monitor tại một thời điểm; các luồng có thể chờ trên condition variable khi predicate chưa thỏa.

Một monitor thường có:

- Dữ liệu nội bộ được che giấu và bảo vệ.
- Các thao tác công khai để đọc hoặc thay đổi dữ liệu.
- Một hoặc nhiều condition variable để chờ trạng thái.
- Quy tắc rõ ràng về predicate và thời điểm notify.

Ví dụ, một lớp hàng đợi an toàn luồng có thể giữ mutex, queue, cờ `closed` và condition variable. Phương thức `push` thêm phần tử dưới khóa rồi notify; phương thức `pop` chờ đến khi queue có dữ liệu hoặc đã đóng. Người gọi sử dụng API của hàng đợi mà không trực tiếp thao tác mutex hay condition variable.

Đóng gói giao thức đồng bộ giúp tránh trường hợp mỗi nơi trong chương trình tự khóa và notify theo thứ tự khác nhau. Nó cũng giúp kiểm tra bất biến của dữ liệu tại một điểm tập trung.

## 13. Hàng đợi chờ và trạng thái của luồng

Khi một luồng gọi semaphore acquire mà không có permit hoặc condition variable wait khi predicate chưa đúng, nó không cần chiếm CPU để kiểm tra liên tục. Hệ thống đồng bộ đưa luồng vào hàng đợi chờ gắn với primitive.

Một chu trình khái quát:

~~~mermaid
stateDiagram-v2
    [*] --> Running
    Running --> Blocked: acquire không có permit / wait predicate sai
    Blocked --> Ready: release hoặc notify
    Ready --> Running: scheduler cấp CPU
    Running --> Blocked: tiếp tục chờ
    Running --> [*]: hoàn tất
~~~

Được notify hoặc có permit không có nghĩa luồng chạy ngay lập tức. Luồng thường chuyển sang trạng thái sẵn sàng (ready), sau đó bộ lập lịch (scheduler) mới chọn nó chạy. Với condition variable, luồng còn phải giành lại mutex trước khi tiếp tục sau wait.

Hệ điều hành và thư viện có thể dùng hàng đợi trong kernel, futex hoặc cơ chế tối ưu trong user space. Chi tiết triển khai phụ thuộc nền tảng; ở mức lập trình, điều quan trọng là tuân thủ hợp đồng của API và không giả định notify sẽ lập tức chạy luồng được đánh thức.

## 14. Tính công bằng, starvation và priority inversion

Semaphore và condition variable không nhất thiết bảo đảm waiter được phục vụ theo thứ tự FIFO. Khi nhiều luồng chờ cùng một primitive, luồng nào được đánh thức hoặc lấy permit trước phụ thuộc API, triển khai và lịch CPU.

### 14.1. Starvation

**Starvation** (đói tài nguyên) xảy ra khi một luồng liên tục không được cấp permit hoặc không giành được mutex dù các luồng khác vẫn tiến triển. Nếu ứng dụng yêu cầu công bằng, cần chọn primitive hoặc chính sách hàng đợi có cam kết phù hợp, hoặc xây dựng hàng đợi FIFO ở tầng ứng dụng.

Không nên suy luận rằng `notify_one` sẽ đánh thức waiter chờ lâu nhất hoặc `release` sẽ trao permit cho luồng đầu hàng đợi trừ khi tài liệu API bảo đảm điều đó.

### 14.2. Priority inversion

**Priority inversion** xảy ra khi luồng ưu tiên cao phải chờ tài nguyên do luồng ưu tiên thấp đang giữ, trong khi một luồng ưu tiên trung bình liên tục chiếm CPU khiến luồng ưu tiên thấp khó chạy để nhả tài nguyên. Một số hệ điều hành và mutex hỗ trợ **priority inheritance**: tạm nâng ưu tiên của luồng giữ khóa để nó có thể hoàn tất vùng tới hạn và nhả khóa.

Priority inheritance là đặc tính của một số loại mutex hoặc cấu hình hệ thống, không phải bảo đảm chung của mọi semaphore hay condition variable. Hệ thống thời gian thực cần xem rõ chính sách lập lịch và thuộc tính đồng bộ được nền tảng hỗ trợ.

## 15. Các lỗi đồng bộ thường gặp

| Lỗi | Nguyên nhân | Cách phòng tránh |
|---|---|---|
| Race condition | Truy cập trạng thái dùng chung không được bảo vệ | Dùng mutex hoặc thao tác nguyên tử phù hợp |
| Deadlock | Giữ khóa khi chờ điều kiện cần chính khóa đó, hoặc thứ tự khóa vòng | Thiết kế thứ tự khóa nhất quán; không chờ permit trong lúc giữ khóa không cần thiết |
| Lost wakeup | Kiểm tra predicate và đăng ký chờ không được phối hợp nguyên tử | Bảo vệ predicate bằng mutex và dùng wait đúng API |
| Spurious wakeup | Luồng thức dậy dù điều kiện chưa đúng | Kiểm tra predicate trong vòng lặp |
| Permit leak | Acquire nhưng không release khi có lỗi | Dùng cleanup/finally hoặc RAII |
| Double release | Trả cùng permit nhiều lần | Theo dõi quyền sở hữu permit theo giao thức |
| Semaphore count sai | Số release/acquire không khớp với tài nguyên | Xác định bất biến và điểm chuyển trạng thái |
| Starvation | Không có bảo đảm công bằng hoặc luồng liên tục bị vượt | Chọn chính sách công bằng nếu cần |
| Thức dậy hàng loạt | Notify all khi chỉ một waiter có thể tiến triển | Dùng notify one khi phù hợp; chia nhóm waiter |
| Dùng notification thay cho trạng thái | Giả định condition variable lưu tín hiệu | Lưu predicate trong dữ liệu dùng chung và kiểm tra dưới mutex |

### 15.1. Quy tắc về thứ tự khóa

Nếu một thao tác cần nhiều mutex, hãy đặt thứ tự lấy khóa thống nhất trên toàn chương trình. Ví dụ, nếu mọi luồng luôn lấy `account_mutex` trước `audit_mutex`, sẽ tránh được vòng chờ do một luồng lấy theo thứ tự ngược lại.

Không giữ mutex trong lúc gọi thao tác có thể chặn lâu như I/O, chờ semaphore hoặc đợi một luồng khác, trừ khi giao thức chứng minh điều đó an toàn. Vùng tới hạn nên ngắn để giảm thời gian tranh chấp.

## 16. Quan hệ đồng bộ bộ nhớ

Đồng bộ hóa không chỉ điều khiển luồng nào được chạy; nó còn phải bảo đảm luồng nhận nhìn thấy dữ liệu mà luồng gửi đã cập nhật.

Ví dụ, producer ghi một mục vào hàng đợi rồi thông báo consumer. Consumer cần nhìn thấy nội dung mục đã được ghi trước khi nó đọc. Mutex thường cung cấp quan hệ đồng bộ giữa unlock và lần lock tiếp theo trên cùng mutex. Semaphore và atomic có quy tắc memory ordering riêng; cần dùng đúng API để tạo quan hệ release/acquire.

Với condition variable, predicate và dữ liệu liên quan phải được bảo vệ bằng mutex. Producer cập nhật dữ liệu khi giữ mutex, sau đó unlock; consumer wait sẽ lấy lại mutex trước khi đọc dữ liệu. Notification chỉ giúp waiter thức dậy; không nên dựa riêng vào `notify_one` hoặc `notify_all` như một cơ chế thay thế bảo vệ dữ liệu.

Không dùng biến thường được chia sẻ giữa các luồng để thay cho semaphore hoặc predicate có khóa. Nếu dùng atomic, phải chọn memory ordering và giao thức đồng bộ chính xác; atomic chỉ bảo đảm tính nguyên tử của các thao tác trên đối tượng đó, không tự bảo vệ một cấu trúc dữ liệu nhiều trường.

## 17. Hướng dẫn chọn primitive

| Nhu cầu | Primitive phù hợp | Lý do |
|---|---|---|
| Chỉ một luồng sửa dữ liệu dùng chung tại một thời điểm | Mutex | Thể hiện quyền sở hữu và bảo vệ vùng tới hạn |
| Giới hạn tối đa N tác vụ cùng dùng tài nguyên | Counting semaphore | Mỗi permit đại diện một suất tài nguyên |
| Báo một sự kiện có thể xảy ra trước khi waiter bắt đầu chờ | Semaphore khởi tạo 0 | Permit được lưu trong bộ đếm |
| Chờ hàng đợi không rỗng | Condition variable + mutex | Predicate nằm trong trạng thái hàng đợi |
| Chờ một trong nhiều trạng thái hoặc cờ đóng/hủy | Condition variable + mutex | Predicate có thể biểu diễn logic phức tạp |
| Đánh thức mọi luồng khi hệ thống đóng | Condition variable + notify all | Mọi waiter cần quan sát trạng thái đóng |
| Đếm số mục đã sản xuất nhưng chưa tiêu thụ | Counting semaphore | Bộ đếm biểu diễn số permit tương ứng |

Không có primitive nào thay thế mọi primitive khác. Một chương trình có thể dùng mutex để bảo vệ dữ liệu, condition variable để chờ trạng thái, và semaphore để giới hạn tài nguyên độc lập trong cùng một thành phần.

## 18. API thường gặp

Tên thao tác và chi tiết xử lý phụ thuộc ngôn ngữ, thư viện và hệ điều hành. Một số API tiêu biểu:

| Nền tảng | Semaphore | Condition variable |
|---|---|---|
| POSIX threads | `sem_t`, `sem_init`, `sem_wait`, `sem_post` | `pthread_cond_t`, `pthread_cond_wait`, `pthread_cond_signal`, `pthread_cond_broadcast` |
| C++ | `std::counting_semaphore`, `std::binary_semaphore` (C++20) | `std::condition_variable` |
| Python | `threading.Semaphore`, `threading.BoundedSemaphore` | `threading.Condition` |

Trong POSIX, semaphore có thể được cấu hình dùng giữa các luồng trong một tiến trình hoặc giữa các tiến trình chia sẻ vùng nhớ, tùy cách khởi tạo. Một số lời gọi hệ thống có thể bị gián đoạn bởi signal; chương trình phải xử lý mã lỗi theo tài liệu API. Với C++ condition variable, wait thường nhận một `std::unique_lock<std::mutex>` vì thao tác wait cần nhả và lấy lại mutex.

Ví dụ C++20 với counting semaphore:

~~~cpp
#include <semaphore>

std::counting_semaphore<5> permits(5);

void use_resource() {
    permits.acquire();
    try {
        use_one_resource();
    } catch (...) {
        permits.release();
        throw;
    }
    permits.release();
}
~~~

Đoạn mã minh họa việc lấy và trả permit. Trong chương trình thật, RAII hoặc một wrapper quản lý permit sẽ an toàn hơn vì bảo đảm release khi hàm thoát qua nhiều nhánh hoặc ngoại lệ.

## 19. Kiểm tra và gỡ lỗi chương trình đồng bộ

Lỗi đồng bộ thường phụ thuộc vào lịch chạy và có thể không xuất hiện trong một lần thử. Khi kiểm tra:

- Xác định bất biến của dữ liệu, ví dụ số mục trong hàng đợi luôn nằm trong khoảng từ 0 đến sức chứa.
- Ghi rõ mutex nào bảo vệ từng predicate và dữ liệu nào được đọc/ghi dưới khóa.
- Đếm số lần acquire/release hoặc wait/notify trong môi trường thử nghiệm để tìm permit bị rò rỉ hay trả thừa.
- Thử nhiều luồng producer/consumer, tải cao, queue rỗng/đầy và các tình huống đóng/hủy.
- Kiểm tra timeout, ngoại lệ và đường thoát sớm để bảo đảm khóa và permit được trả đúng.
- Dùng công cụ phát hiện data race như ThreadSanitizer khi nền tảng hỗ trợ; công cụ này giúp phát hiện một số race nhưng không chứng minh chương trình không deadlock hay starvation.

Khi chương trình bị treo, chụp stack của các luồng và tìm xem luồng nào đang giữ mutex, luồng nào đang chờ semaphore, condition variable hoặc I/O. Một sơ đồ thứ tự lấy khóa và các điều kiện đánh thức thường giúp tìm vòng chờ nhanh hơn.

Không nên thêm `sleep` để “sửa” race condition. Thời gian ngủ chỉ thay đổi xác suất của một lịch chạy; nó không tạo ra bảo đảm đồng bộ hay quan hệ thứ tự giữa các thao tác.

## 20. Tự kiểm tra

1. Semaphore đếm khác semaphore nhị phân như thế nào?
2. Vì sao semaphore có thể giữ permit nếu `release` xảy ra trước `acquire`?
3. Vì sao mutex và binary semaphore không hoàn toàn tương đương?
4. Trong producer-consumer, vai trò của `empty`, `full` và `mutex` là gì?
5. Vì sao producer-consumer phải acquire semaphore trước khi lấy mutex?
6. Condition variable có lưu notification nếu không có waiter không?
7. Vì sao phải kiểm tra predicate trong vòng lặp khi dùng condition variable?
8. Lost wakeup khác spurious wakeup như thế nào?
9. Khi nào nên dùng `notify_one`, khi nào nên dùng `notify_all`?
10. Vì sao một luồng được notify chưa chắc chạy ngay?
11. Retry hoặc sleep có thể thay thế mutex và condition variable không? Vì sao?
12. Semaphore, mutex và condition variable có vai trò khác nhau thế nào trong một thành phần đồng thời?

**Gợi ý trả lời:** Semaphore đếm giữ nhiều permit còn semaphore nhị phân giới hạn trạng thái 0/1; permit được lưu trong bộ đếm nên signal đến trước vẫn được nhận; mutex có ownership còn semaphore thường không; `empty` đếm chỗ trống, `full` đếm mục có sẵn, `mutex` bảo vệ cấu trúc; acquire semaphore trước mutex để tránh giữ khóa khi chờ điều kiện mà luồng khác cần khóa để tạo ra; condition variable không lưu notification; predicate phải được kiểm tra lại vì spurious wakeup và tranh chấp; lost wakeup là bỏ lỡ notification còn spurious wakeup là thức dậy dù không có notification tương ứng; notify one đánh thức một waiter còn notify all đánh thức mọi waiter; scheduler quyết định thời điểm chạy và waiter phải lấy lại mutex; sleep không tạo đồng bộ; mutex bảo vệ dữ liệu, semaphore đếm permit, condition variable phối hợp chờ predicate.

## 21. Kết luận

Semaphore và condition variable đều giúp luồng chờ mà không phải liên tục chiếm CPU, nhưng chúng biểu diễn trạng thái theo hai cách khác nhau. Semaphore giữ số permit và phù hợp để đếm tài nguyên hoặc tín hiệu. Condition variable phối hợp với mutex để chờ predicate trên trạng thái dùng chung; notification không được lưu, vì vậy luồng phải kiểm tra predicate trong vòng lặp. Producer-consumer cho thấy semaphore có thể quản lý số chỗ trống và số mục có sẵn, trong khi condition variable phù hợp với hàng đợi và các trạng thái logic phức tạp. Dùng đúng primitive, đúng thứ tự khóa và đúng quy tắc đánh thức giúp tránh race condition, deadlock, lost wakeup, permit leak và starvation.

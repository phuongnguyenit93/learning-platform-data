# Thao tác nguyên tử, tính hiển thị và thứ tự quan sát dữ liệu

Trong module **Computer Science System Foundations**, đồng bộ giúp người học hiểu cách các luồng và tiến trình phối hợp khi cùng truy cập tài nguyên. Khi nhiều lõi CPU cùng chạy, một luồng có thể cập nhật dữ liệu trong lúc luồng khác đang đọc. Để chương trình đồng thời đúng, ta cần biết một thao tác có được thực hiện như một đơn vị không thể bị chia cắt hay không, dữ liệu do một luồng ghi có được luồng khác quan sát đúng lúc hay không, và thứ tự các thao tác có được bảo đảm hay không.

Ba ý tưởng này thường được gọi là **tính nguyên tử** (*atomicity*), **tính hiển thị** (*visibility*) và **thứ tự bộ nhớ** (*memory ordering*). Chúng liên quan chặt chẽ nhưng không thay thế cho nhau. Một phép tăng bộ đếm có thể nguyên tử mà không công bố dữ liệu khác; một giá trị có thể được đọc đúng nhưng các thao tác trên nhiều biến vẫn bị quan sát theo thứ tự không mong đợi. Hiểu mô hình bộ nhớ giúp chọn đúng giữa atomic, mutex và các cơ chế đồng bộ khác.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích tính nguyên tử và phân biệt phép ghi đơn lẻ với thao tác đọc-sửa-ghi.
- Trình bày vì sao truy cập đồng thời dữ liệu không được đồng bộ có thể tạo data race.
- Giải thích ý nghĩa thực tế của tính hiển thị và quan hệ `happens-before`.
- Mô tả vì sao trình biên dịch và CPU có thể thay đổi thứ tự thực thi khi vẫn bảo toàn hành vi đơn luồng.
- Phân biệt `relaxed`, `acquire`, `release` và `sequentially consistent` trong C++.
- Chọn atomic hoặc mutex tùy theo bất biến và quan hệ giữa các dữ liệu cần bảo vệ.
- Nhận biết các nhầm lẫn phổ biến về atomic, cache, `volatile` và memory barrier.

## 1. Vì sao cần mô hình bộ nhớ cho chương trình đồng thời?

Trong chương trình đơn luồng, lập trình viên thường suy nghĩ theo thứ tự câu lệnh trong mã nguồn. Với nhiều luồng, mỗi luồng có thể chạy trên một lõi khác nhau, và hệ thống có thể xen kẽ các thao tác của chúng. Ngoài ra, trình biên dịch và bộ xử lý có thể tối ưu hóa hoặc sắp xếp lại thao tác khi điều đó không làm thay đổi kết quả quan sát được trong ngữ cảnh đơn luồng.

Ví dụ, một luồng thực hiện:

```cpp
data = 42;
ready = true;
```

Luồng khác thực hiện:

```cpp
if (ready) {
    use(data);
}
```

Người viết có thể mong đợi rằng nếu luồng thứ hai thấy `ready == true`, nó cũng sẽ thấy `data == 42`. Nhưng nếu hai biến được truy cập đồng thời mà không có cơ chế đồng bộ phù hợp, chương trình không có bảo đảm đó. Trong C++, các truy cập xung đột không được đồng bộ có thể tạo **data race**, và data race dẫn đến hành vi không xác định (*undefined behavior*).

Mô hình bộ nhớ của ngôn ngữ lập trình xác định những bảo đảm nào được tạo ra khi các luồng giao tiếp. Nó giúp lập trình viên không phải dựa vào giả định về một CPU cụ thể, kích thước phép ghi hay cách cache hoạt động ở một máy nhất định.

## 2. Tính nguyên tử là gì?

Một thao tác **nguyên tử** (*atomic operation*) được quan sát như một đơn vị không thể bị chia nhỏ bởi các thao tác xung đột khác trên cùng đối tượng. Đối với các luồng khác, thao tác nguyên tử có hiệu lực như một sự kiện đơn lẻ theo quy tắc của mô hình bộ nhớ.

Điều này đặc biệt quan trọng với thao tác **đọc-sửa-ghi** (*read-modify-write*). Một biểu thức như `counter++` trên biến số nguyên thông thường thường gồm các bước:

1. Đọc giá trị hiện tại của `counter`.
2. Tính giá trị mới bằng giá trị cũ cộng một.
3. Ghi giá trị mới trở lại bộ nhớ.

Nếu hai luồng cùng tăng biến từ giá trị `10`, cả hai có thể đọc `10`, cùng tính `11`, rồi cùng ghi `11`. Kết quả cuối chỉ tăng một đơn vị dù có hai yêu cầu tăng. Đây là lỗi mất cập nhật (*lost update*).

Trong C++, có thể dùng `std::atomic` để thực hiện thao tác nguyên tử trên một đối tượng:

```cpp
#include <atomic>

std::atomic<int> counter{0};

void record_event() {
    counter.fetch_add(1, std::memory_order_relaxed);
}
```

`fetch_add` là thao tác đọc-sửa-ghi nguyên tử. Nếu nhiều luồng cùng gọi hàm, mỗi lần tăng đều được tính vào giá trị của `counter`. Với ví dụ bộ đếm độc lập này, `memory_order_relaxed` đủ để bảo đảm tính nguyên tử của bộ đếm; bài học về thứ tự bộ nhớ sẽ giải thích vì sao.

### Nguyên tử không có nghĩa là luôn chạy bằng một lệnh CPU

Một API atomic bảo đảm ngữ nghĩa theo mô hình bộ nhớ của ngôn ngữ. Tùy loại dữ liệu, kiến trúc và nền tảng, trình biên dịch có thể dùng một lệnh phần cứng chuyên dụng hoặc một cơ chế hỗ trợ khác. Không phải mọi kiểu atomic đều được bảo đảm *lock-free*. Vì vậy, không nên suy luận rằng cứ dùng `std::atomic` là thao tác luôn nhanh hơn mutex.

Tính nguyên tử cũng thường gắn với **một đối tượng atomic cụ thể**. Hai phép ghi nguyên tử trên hai biến riêng không tự động trở thành một giao dịch duy nhất. Nếu một bất biến liên quan đến nhiều trường, cần xem xét cơ chế bảo vệ toàn bộ quan hệ đó.

## 3. Tính hiển thị và data race

Trong giao tiếp giữa các luồng, **tính hiển thị** (*visibility*) nói đến việc một luồng có thể quan sát những cập nhật mà luồng khác đã thực hiện theo đúng quy tắc đồng bộ hay không. Đây không đơn giản là câu chuyện “dữ liệu đã được ghi xuống RAM chưa”. CPU có cache, trình biên dịch có thể giữ giá trị trong thanh ghi, và kiến trúc có các quy tắc riêng về thứ tự quan sát. Mô hình bộ nhớ của ngôn ngữ xác định cách các luồng được phép quan sát các thao tác đó.

Trong C++, hai hành động xung đột trên cùng một vị trí nhớ, thuộc các luồng khác nhau, có ít nhất một hành động không nguyên tử và không được sắp thứ tự bằng quan hệ `happens-before` sẽ tạo data race. Data race khiến hành vi chương trình không xác định. Việc một biến có vẻ được đọc hoặc ghi bằng một thao tác máy đơn lẻ không tự loại bỏ data race.

Ví dụ sau không an toàn:

```cpp
int data = 0;
bool ready = false;

// Luồng A
void producer() {
    data = 42;
    ready = true;
}

// Luồng B
void consumer() {
    if (ready) {
        use(data);
    }
}
```

Hai luồng có thể truy cập `ready` đồng thời, trong đó có thao tác ghi, nên bản thân `ready` có data race. `data` cũng có thể được ghi ở luồng A và đọc ở luồng B mà không có quan hệ đồng bộ, tạo thêm data race. Thứ tự câu lệnh trong từng hàm không tạo ra bảo đảm giữa hai luồng.

Chỉ đổi `ready` thành atomic với memory order relaxed cũng chưa đủ:

```cpp
int data = 0;
std::atomic<bool> ready{false};

// Luồng A
void producer() {
    data = 42;
    ready.store(true, std::memory_order_relaxed);
}

// Luồng B
void consumer() {
    if (ready.load(std::memory_order_relaxed)) {
        use(data); // vẫn không có đồng bộ bảo vệ data
    }
}
```

Biến `ready` giờ được truy cập nguyên tử, nhưng `relaxed` không tạo quan hệ đồng bộ để công bố `data`. Việc đọc và ghi `data` vẫn không được sắp thứ tự bằng `happens-before`; nếu xảy ra đồng thời, chúng vẫn tạo data race.

## 4. Quan hệ happens-before

Trong C++, **sequenced-before** mô tả thứ tự giữa các thao tác trong một luồng theo quy tắc của ngôn ngữ. **Synchronizes-with** mô tả một số quan hệ đồng bộ giữa các luồng, chẳng hạn một thao tác ghi `release` và một thao tác đọc `acquire` đọc được giá trị do thao tác release đó công bố. Từ các quan hệ này, mô hình bộ nhớ hình thành quan hệ **happens-before** (*xảy ra trước*).

Nếu thao tác A *happens-before* thao tác B, các bảo đảm của mô hình bộ nhớ yêu cầu B quan sát A theo quan hệ đó. Có thể hình dung:

```text
Luồng producer                       Luồng consumer
----------------                       ----------------
ghi payload = 42
      |
      | sequenced-before
      v
ready.store(true, release)  ------->  ready.load(acquire) đọc true
                                            |
                                            | sequenced-before
                                            v
                                      đọc payload

       release/acquire tạo synchronizes-with
       từ đó hình thành happens-before cho payload
```

Điểm quan trọng là thao tác acquire phải đọc giá trị được công bố bởi thao tác release (hoặc giá trị thuộc release sequence phù hợp). Chỉ đặt một store release ở đâu đó và một load acquire ở nơi khác không tự động đồng bộ nếu load không đọc giá trị liên quan.

## 5. Release và acquire: công bố dữ liệu an toàn

Mẫu **release/acquire** thường được dùng khi một luồng chuẩn bị dữ liệu rồi thông báo cho luồng khác rằng dữ liệu đã sẵn sàng.

```cpp
#include <atomic>

struct Message {
    int value;
};

Message payload;
std::atomic<bool> ready{false};

// Luồng producer
void producer() {
    payload.value = 42;
    ready.store(true, std::memory_order_release);
}

// Luồng consumer
void consumer() {
    while (!ready.load(std::memory_order_acquire)) {
        // Chờ thông báo dữ liệu sẵn sàng.
    }

    use(payload.value); // đọc được giá trị đã được công bố
}
```

Khi `consumer` đọc được `true` từ store release của `producer`, thao tác acquire đồng bộ với thao tác release. Các thao tác ghi `payload.value` trước store release *happens-before* thao tác đọc `payload.value` sau load acquire. Nhờ vậy, `payload` có thể là dữ liệu thông thường, không cần khai báo atomic, với điều kiện các giả định sau được giữ:

- Chỉ producer ghi `payload` trước khi công bố `ready`.
- Consumer chỉ đọc `payload` sau khi acquire quan sát được thông báo `true`.
- Không có luồng nào tiếp tục sửa `payload` đồng thời với consumer sau khi công bố.
- Vòng đời của `payload` và các luồng được quản lý đúng.

Đây là một cơ chế công bố một lần (*one-time publication*). Nếu cần tái sử dụng bộ đệm cho nhiều thông điệp hoặc có nhiều producer/consumer, phải thiết kế thêm trạng thái, quyền sở hữu và đồng bộ phù hợp; một cờ boolean đơn lẻ có thể không đủ.

### Mutex cũng tạo bảo đảm hiển thị

Mutex không chỉ ngăn hai luồng cùng vào vùng tới hạn. Trong C++, thao tác mở khóa mutex (*unlock*) đồng bộ với thao tác khóa thành công tiếp theo (*lock*) trên cùng mutex. Vì thế, các cập nhật trước khi mở khóa có thể được luồng lấy khóa sau đó quan sát theo quan hệ `happens-before`.

```cpp
#include <mutex>

std::mutex mutex;
int shared_value = 0;

void writer() {
    std::lock_guard<std::mutex> lock(mutex);
    shared_value = 42;
}

void reader() {
    std::lock_guard<std::mutex> lock(mutex);
    use(shared_value);
}
```

Miễn là mọi truy cập xung đột đến `shared_value` đều tuân thủ cùng quy tắc khóa, mutex bảo vệ cả tính loại trừ tương hỗ lẫn khả năng quan sát cập nhật. Với trạng thái gồm nhiều trường hoặc cần duy trì một bất biến chung, mutex thường dễ lập luận và bảo trì hơn việc tự xây dựng giao thức atomic.

## 6. Thứ tự bộ nhớ (memory ordering)

**Thứ tự bộ nhớ** xác định những ràng buộc về thứ tự mà các thao tác atomic tạo ra giữa các luồng. Trong một luồng, trình biên dịch và CPU có thể thay đổi thứ tự nội bộ nếu vẫn bảo toàn hành vi được phép quan sát trong chương trình đơn luồng. Khi có giao tiếp giữa các luồng, lập trình viên phải dùng các thao tác đồng bộ để thiết lập những ràng buộc cần thiết.

Các memory order phổ biến trong C++ gồm:

| Memory order | Bảo đảm chính | Trường hợp thường dùng |
|---|---|---|
| `memory_order_relaxed` | Thao tác trên đối tượng atomic vẫn nguyên tử và tuân theo modification order của chính đối tượng đó; không tạo đồng bộ với luồng khác | Bộ đếm thống kê độc lập, nơi không cần công bố dữ liệu khác |
| `memory_order_release` | Store release công bố các thao tác trước nó trong luồng hiện tại | Producer đánh dấu dữ liệu đã sẵn sàng |
| `memory_order_acquire` | Load acquire ngăn các thao tác sau nó bị quan sát trước; nếu đọc giá trị được release công bố thì tạo đồng bộ | Consumer nhận thông báo và đọc dữ liệu đã công bố |
| `memory_order_acq_rel` | Một thao tác đọc-sửa-ghi atomic vừa có tính acquire vừa có tính release | Cập nhật atomic cần nhận trạng thái trước đó và công bố trạng thái mới |
| `memory_order_seq_cst` | Cung cấp ngữ nghĩa acquire/release thích hợp và đặt các thao tác seq_cst vào một thứ tự tổng thể nhất quán | Khi cần mô hình thứ tự dễ lập luận hơn hoặc mặc định an toàn ban đầu |

### Relaxed: nguyên tử nhưng không công bố dữ liệu khác

`relaxed` vẫn bảo đảm các thao tác trên cùng đối tượng atomic không bị xé nhỏ và có một thứ tự sửa đổi nhất quán riêng cho đối tượng đó. Nhưng nó không tạo quan hệ `synchronizes-with` với thao tác relaxed ở luồng khác và không bảo đảm thứ tự cho dữ liệu thông thường liên quan.

Ví dụ bộ đếm sự kiện ở phần đầu có thể dùng relaxed vì mục tiêu duy nhất là đếm chính xác số lần tăng. Nếu giá trị bộ đếm được dùng để thông báo rằng một cấu trúc dữ liệu khác đã sẵn sàng, cần thêm cơ chế đồng bộ.

### Acquire/release: tạo quan hệ công bố và tiếp nhận

Release thường được dùng ở phía ghi để công bố trạng thái; acquire được dùng ở phía đọc để tiếp nhận trạng thái đó. Khi load acquire đọc giá trị được store release công bố, các thao tác trước release được sắp thứ tự trước những thao tác sau acquire.

Acquire/release không tạo một thứ tự tổng thể cho mọi atomic trong toàn hệ thống. Nó chỉ tạo các quan hệ cần thiết thông qua những thao tác liên kết với nhau. Vì vậy, cần xác định chính xác biến nào đóng vai trò tín hiệu và load nào có thể quan sát store tương ứng.

### Sequentially consistent: thứ tự tổng thể dễ suy luận hơn

`memory_order_seq_cst` thường được gọi là thứ tự nhất quán tuần tự. Các thao tác atomic seq_cst tham gia vào một thứ tự tổng thể duy nhất, phù hợp với các quan hệ happens-before. Mô hình này thường dễ suy luận hơn khi nhiều biến atomic cùng tham gia vào một thuật toán.

Đổi lại, thứ tự mạnh hơn có thể hạn chế một số tối ưu hóa và ảnh hưởng hiệu năng. Không nên chọn memory order yếu hơn chỉ vì nghĩ nó nhanh hơn; trước tiên phải xác định thuật toán đúng với thứ tự đó, sau đó mới đo hiệu năng trên môi trường thực tế.

## 7. Thứ tự quan sát có thể khác thứ tự mã nguồn

Xét hai biến atomic được khởi tạo bằng `0`:

```cpp
#include <atomic>
#include <thread>

std::atomic<int> x{0};
std::atomic<int> y{0};
int r1 = 0;
int r2 = 0;

std::thread first([&] {
    x.store(1, std::memory_order_relaxed);
    r1 = y.load(std::memory_order_relaxed);
});

std::thread second([&] {
    y.store(1, std::memory_order_relaxed);
    r2 = x.load(std::memory_order_relaxed);
});

first.join();
second.join();
```

Một kết quả có thể gây ngạc nhiên là `r1 == 0` và `r2 == 0`. Điều này được phép với relaxed ordering. Luồng thứ nhất có thể đọc `y` trước khi quan sát store của luồng thứ hai; luồng thứ hai cũng có thể đọc `x` trước khi quan sát store của luồng thứ nhất. Mỗi đối tượng atomic vẫn tuân theo modification order riêng, nhưng không có một thứ tự tổng thể bắt buộc giữa các thao tác relaxed trên `x` và `y`.

Nếu cả bốn thao tác atomic trong ví dụ được đổi thành `memory_order_seq_cst`, kết quả cả hai lần đọc đều bằng `0` không được phép. Thứ tự tổng thể seq_cst phải tôn trọng thứ tự trong từng luồng; giả định cả hai lần đọc thấy `0` sẽ tạo ra một vòng thứ tự mâu thuẫn.

Ví dụ này cho thấy tính nguyên tử của từng biến không đồng nghĩa với một thứ tự quan sát thống nhất cho nhiều biến. Khi thuật toán phụ thuộc vào quan hệ giữa nhiều thao tác, phải chọn memory order tạo ra đủ ràng buộc.

## 8. Atomic không thay thế mọi mutex

Atomic phù hợp khi trạng thái có thể biểu diễn bằng các thao tác nguyên tử được xác định rõ, chẳng hạn bộ đếm, cờ trạng thái hoặc một con trỏ được công bố an toàn. Nhưng một bất biến thường liên quan đến nhiều trường.

Ví dụ, một tài khoản có `balance` và `transaction_count`. Nếu hai trường phải được cập nhật cùng nhau, dùng hai atomic riêng không tự bảo đảm người đọc luôn quan sát được một cặp giá trị nhất quán. Người đọc có thể thấy số dư mới nhưng số giao dịch cũ, hoặc ngược lại.

Với trạng thái nhiều trường, mutex thường là lựa chọn đơn giản:

```cpp
#include <mutex>

struct AccountState {
    long long balance;
    unsigned long transaction_count;
};

std::mutex account_mutex;
AccountState account{1000, 0};

void apply_transaction(long long amount) {
    std::lock_guard<std::mutex> lock(account_mutex);
    account.balance += amount;
    ++account.transaction_count;
}
```

Trong ví dụ, cả hai trường được cập nhật dưới cùng một khóa. Mọi luồng đọc cặp trạng thái cũng cần lấy cùng khóa nếu muốn quan sát một snapshot nhất quán. Với cấu trúc dữ liệu lớn hoặc tải cao, có thể cân nhắc thiết kế khác, nhưng phải chứng minh được tính đúng đắn của toàn bộ giao thức.

## 9. `volatile` không phải cơ chế đồng bộ luồng

Trong C++, từ khóa `volatile` chủ yếu dùng cho các truy cập có tác động quan sát được theo yêu cầu của môi trường, chẳng hạn một số vùng thanh ghi thiết bị hoặc bộ nhớ được thay đổi ngoài luồng thực thi thông thường. `volatile` không làm thao tác đọc-sửa-ghi trở thành nguyên tử, không tạo quan hệ `happens-before` và không ngăn data race giữa các luồng.

Do đó, không thể sửa ví dụ cờ `ready` bằng cách chỉ khai báo `volatile bool ready`. Để đồng bộ giữa các luồng C++, hãy dùng atomic, mutex, condition variable hoặc cơ chế đồng bộ phù hợp khác.

Lưu ý: ý nghĩa của `volatile` khác nhau giữa các ngôn ngữ. Trong Java, một trường `volatile` có quy tắc hiển thị và thứ tự bộ nhớ được định nghĩa trong Java Memory Model; một lần ghi volatile có thể tạo quan hệ happens-before với lần đọc volatile tương ứng. Tuy vậy, Java `volatile` cũng không làm cho một chuỗi nhiều thao tác như `count++` trở thành phép tăng nguyên tử. Cần dùng các lớp như `AtomicInteger` hoặc khóa khi cần read-modify-write an toàn.

## 10. Memory barrier và vai trò của compiler/runtime

**Memory barrier** hoặc **fence** là cơ chế đặt ràng buộc thứ tự giữa các thao tác bộ nhớ. Trong lập trình ứng dụng, thường nên dùng các API atomic và primitive đồng bộ của ngôn ngữ để biểu đạt ràng buộc mong muốn. Trình biên dịch sẽ ánh xạ chúng sang các lệnh và cơ chế phù hợp với kiến trúc đích.

Không nên tự thêm một lệnh barrier tùy ý rồi giả định chương trình đã an toàn. Fence chỉ có ý nghĩa khi được kết hợp đúng với các thao tác atomic và quan hệ đồng bộ theo mô hình bộ nhớ. Nó không tự biến một biến thông thường thành atomic, cũng không sửa được một thuật toán có bất biến sai.

Trong C++, các thao tác atomic và mutex được định nghĩa ở mức ngôn ngữ. Trình biên dịch, runtime và phần cứng phải phối hợp để thực hiện đúng các bảo đảm đó. Lập trình viên nên ưu tiên biểu đạt ý định bằng `std::atomic`, `std::mutex` và các primitive chuẩn thay vì dựa vào giả định về cache hoặc lệnh máy cụ thể.

## 11. Cách chọn cơ chế và memory order

Khi thiết kế giao tiếp giữa các luồng, hãy đi theo các bước:

1. **Xác định dữ liệu chia sẻ:** liệt kê biến, cấu trúc và những luồng có thể đọc hoặc ghi.
2. **Phát biểu bất biến:** mô tả điều gì phải luôn đúng sau một thao tác hoàn chỉnh.
3. **Xác định giao tiếp:** luồng nào công bố dữ liệu, luồng nào nhận thông báo, và thông báo nào xác nhận dữ liệu đã sẵn sàng.
4. **Chọn primitive:** dùng mutex cho vùng trạng thái nhiều trường hoặc thao tác phức tạp; dùng atomic cho biến độc lập hoặc giao thức atomic đã được thiết kế rõ.
5. **Chọn memory order:** bắt đầu bằng `seq_cst` khi cần cách suy luận đơn giản; chỉ dùng relaxed hoặc acquire/release khi có thể giải thích rõ các quan hệ cần thiết.
6. **Kiểm tra data race:** mọi truy cập xung đột đến dữ liệu không atomic phải được sắp thứ tự bằng happens-before hoặc được bảo vệ bởi cơ chế đồng bộ.
7. **Kiểm tra vòng đời và tiến triển:** bảo đảm không đọc dữ liệu trước khi công bố, không tái sử dụng bộ đệm quá sớm, và không tạo deadlock hoặc chờ vô hạn.
8. **Đo hiệu năng sau khi đúng:** kiểm tra chi phí khóa, tranh chấp cache line, số lần retry và mức song song trên tải thực tế.

Khi đọc mã đồng thời, đừng chỉ hỏi “biến này có atomic không?”. Hãy hỏi thêm “thao tác nào công bố dữ liệu?”, “thao tác nào nhận dữ liệu?”, “quan hệ happens-before nào được tạo ra?” và “bất biến nào được bảo vệ?”. Những câu hỏi này giúp phát hiện lỗi mà kiểm thử thông thường có thể bỏ sót.

## Ghi nhớ

Tính nguyên tử bảo đảm một thao tác trên đối tượng atomic không bị chia cắt theo mô hình bộ nhớ. Tính hiển thị và thứ tự quan sát phụ thuộc vào các quan hệ đồng bộ như release/acquire, mutex và happens-before. `relaxed` giữ tính nguyên tử nhưng không công bố dữ liệu khác; acquire/release thiết lập quan hệ giữa thao tác công bố và tiếp nhận; `seq_cst` cung cấp thứ tự tổng thể dễ suy luận hơn. Atomic riêng lẻ không bảo vệ bất biến nhiều trường, và `volatile` trong C++ không thay thế primitive đồng bộ. Hãy xác định dữ liệu chia sẻ, bất biến và quan hệ giao tiếp trước khi chọn cơ chế đồng bộ.

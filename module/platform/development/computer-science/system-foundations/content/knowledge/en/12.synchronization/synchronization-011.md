# Mô hình bộ nhớ phần cứng, mô hình ngôn ngữ và hợp đồng của đồng bộ

Khi nhiều luồng cùng truy cập bộ nhớ, việc mỗi luồng thực hiện các lệnh theo thứ tự trong mã nguồn chưa đủ để bảo đảm chúng quan sát dữ liệu theo cùng thứ tự. Trình biên dịch có thể sắp xếp lại lệnh để tối ưu, CPU có thể thực thi ngoài thứ tự, và các lõi xử lý có thể giữ bản sao dữ liệu trong cache riêng. Nếu chương trình không dùng đúng cơ chế đồng bộ, một luồng có thể nhìn thấy trạng thái mà luồng khác chưa dự đoán được.

Để viết chương trình đồng thời đúng, cần hiểu ba lớp hợp tác với nhau: **mô hình bộ nhớ phần cứng** quy định thứ tự truy cập mà kiến trúc CPU bảo đảm; **mô hình bộ nhớ của ngôn ngữ** quy định chương trình được phép quan sát và trình biên dịch được phép tối ưu ra sao; **hợp đồng của cơ chế đồng bộ** quy định một thao tác khóa, mở khóa hoặc truy cập nguyên tử tạo ra quan hệ gì giữa các luồng.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học kết nối kiến thức về CPU, bộ nhớ, tiến trình, luồng và hệ điều hành để giải thích đồng bộ và độ tin cậy. Bài học này tập trung vào cách ba lớp trên phối hợp để bảo vệ dữ liệu dùng chung, tránh race condition và tạo thứ tự quan sát nhất quán giữa các luồng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt tính nhất quán cache (*cache coherence*) với tính nhất quán thứ tự bộ nhớ (*memory consistency*).
- Giải thích vì sao trình biên dịch và CPU có thể thay đổi thứ tự quan sát của các thao tác bộ nhớ.
- Mô tả vai trò của mô hình bộ nhớ phần cứng và mô hình bộ nhớ của ngôn ngữ lập trình.
- Giải thích các quan hệ *sequenced-before*, *synchronizes-with* và *happens-before* trong mô hình C++.
- Phân biệt tính nguyên tử, khả năng hiển thị và thứ tự của thao tác đồng bộ.
- Chọn mức thứ tự bộ nhớ phù hợp cho mutex, atomic và các tình huống công bố dữ liệu.
- Nhận diện các lỗi phổ biến như data race, dùng volatile thay cho atomic và chờ điều kiện mà không kiểm tra lại predicate.

## 1. Vì sao thứ tự truy cập bộ nhớ quan trọng?

Giả sử một luồng chuẩn bị dữ liệu rồi đặt cờ thông báo rằng dữ liệu đã sẵn sàng:

1. Ghi nội dung vào biến dữ liệu.
2. Ghi giá trị 1 vào biến cờ.
3. Luồng khác đọc biến cờ.
4. Nếu cờ bằng 1, luồng đó đọc dữ liệu.

Người viết chương trình thường kỳ vọng rằng nếu luồng thứ hai thấy cờ bằng 1 thì nó cũng phải thấy nội dung dữ liệu mới. Kỳ vọng đó chỉ đúng khi chương trình thiết lập được quan hệ đồng bộ thích hợp.

Nếu thiếu quan hệ này, các thao tác có thể được quan sát theo thứ tự khác. Luồng đọc có thể thấy cờ đã đổi nhưng vẫn đọc giá trị cũ của dữ liệu. Trên một số kiến trúc, bộ xử lý có thể trì hoãn việc làm cho một lần ghi trở nên quan sát được ở các lõi khác. Trình biên dịch cũng có thể di chuyển thao tác nếu việc đó không làm thay đổi hành vi mà mô hình ngôn ngữ bảo đảm cho chương trình đơn luồng.

Vì vậy, cần tách ba câu hỏi:

- **Nguyên tử (atomicity):** một thao tác có được quan sát như một đơn vị không bị xé nhỏ hay không?
- **Hiển thị (visibility):** thao tác ghi của một luồng có được luồng khác quan sát theo quan hệ đồng bộ hay không?
- **Thứ tự (ordering):** các thao tác trước và sau một điểm đồng bộ bị ràng buộc theo thứ tự nào?

Một thao tác có thể nguyên tử nhưng không tạo ra quan hệ thứ tự cần thiết với thao tác khác. Hiểu rõ ba câu hỏi này giúp tránh suy luận sai từ việc một biến đã được khai báo atomic.

## 2. Mô hình bộ nhớ phần cứng

### 2.1. Nhiều lớp lưu trữ cùng tham gia

CPU không nhất thiết đọc và ghi trực tiếp vào RAM sau mỗi lệnh. Dữ liệu có thể đi qua thanh ghi, bộ đệm ghi (*store buffer*) và nhiều cấp cache. Trong hệ thống đa lõi, mỗi lõi có thể có cache riêng, trong khi một số cấp cache được chia sẻ.

Một cách nhìn đơn giản về đường đi của dữ liệu:

~~~text
Luồng thực thi
     |
   Thanh ghi
     |
 Bộ đệm ghi của lõi
     |
  Cache L1/L2
     |
 Cache dùng chung
     |
      RAM
~~~

Đây là sơ đồ khái quát; cấu trúc cụ thể phụ thuộc vi kiến trúc CPU. Các lớp lưu trữ giúp giảm độ trễ và tăng thông lượng, nhưng cũng khiến việc phối hợp truy cập giữa các lõi cần giao thức phần cứng.

### 2.2. Cache coherence không đồng nghĩa với memory consistency

**Cache coherence** (tính nhất quán cache) xử lý việc nhiều lõi giữ bản sao của cùng một vị trí bộ nhớ. Giao thức coherence giúp các lõi không tiếp tục dùng một bản sao cũ theo cách vi phạm quy tắc nhất quán của vị trí đó. Ví dụ, khi một lõi ghi vào một cache line, các bản sao liên quan ở lõi khác có thể bị vô hiệu hóa hoặc cập nhật theo giao thức.

**Memory consistency** (tính nhất quán bộ nhớ) quy định thứ tự mà các thao tác đọc và ghi trên nhiều vị trí bộ nhớ có thể được các luồng quan sát. Đây là câu hỏi rộng hơn: nếu một lõi ghi vào biến A rồi biến B, lõi khác có bắt buộc quan sát lần ghi A trước lần ghi B không?

Coherence chủ yếu nói về thứ tự và giá trị quan sát của từng vị trí bộ nhớ. Consistency nói về cách thứ tự giữa nhiều vị trí kết hợp thành một lịch thực thi có thể quan sát. Một hệ thống có cache coherence vẫn có thể cho phép các thao tác trên hai địa chỉ khác nhau được quan sát theo thứ tự khác với thứ tự trong mã nguồn.

### 2.3. CPU và trình biên dịch có thể thay đổi thứ tự quan sát

Để tăng hiệu năng, CPU có thể thực thi lệnh ngoài thứ tự khi các phụ thuộc dữ liệu cho phép. Kết quả kiến trúc cuối cùng vẫn phải tuân theo mô hình bộ nhớ mà CPU công bố, nhưng mô hình đó có thể cho phép một số thứ tự quan sát khác với thứ tự mã nguồn.

Trình biên dịch cũng thực hiện tối ưu hóa. Trong chương trình đơn luồng, nếu việc di chuyển thao tác không làm thay đổi hành vi được ngôn ngữ bảo đảm, trình biên dịch có thể thực hiện tối ưu đó. Khi có truy cập đồng thời, các quy tắc của mô hình bộ nhớ ngôn ngữ quyết định thao tác nào phải được giữ thứ tự và thao tác nào không được phép dùng để đồng bộ.

Do đó, một chương trình không thể dựa vào giả định rằng mọi lần ghi sẽ lập tức được đẩy xuống RAM hoặc mọi lõi luôn nhìn thấy mọi thao tác theo thứ tự mã nguồn.

### 2.4. Kiến trúc CPU có mô hình bộ nhớ khác nhau

Một số kiến trúc cung cấp thứ tự bộ nhớ tương đối mạnh; một số kiến trúc cho phép nhiều kiểu sắp xếp lại hơn.

- x86 thường được mô tả bằng mô hình TSO (*Total Store Order*), có một số bảo đảm thứ tự mạnh hơn các kiến trúc yếu hơn.
- ARM và một số kiến trúc khác cho phép nhiều cách quan sát lại thứ tự hơn nếu chương trình không dùng các lệnh hoặc cơ chế đồng bộ phù hợp.

Không nên viết chương trình đa luồng dựa trên một hành vi tình cờ của một CPU cụ thể. Chương trình cần dùng các nguyên thủy đồng bộ được ngôn ngữ hoặc nền tảng quy định; trình biên dịch sau đó ánh xạ chúng sang lệnh CPU thích hợp.

### 2.5. Memory barrier không đơn giản là “đẩy dữ liệu xuống RAM”

Memory barrier hoặc fence đặt ràng buộc thứ tự lên các thao tác bộ nhớ. Nó có thể ngăn một số thao tác đọc hoặc ghi bị quan sát vượt qua điểm rào chắn theo cách bị cấm.

Barrier không nhất thiết ghi toàn bộ cache xuống RAM, cũng không phải thao tác làm mới mọi bản sao bộ nhớ. Trong hệ thống cache-coherent, các lõi có thể trao đổi trạng thái qua giao thức cache mà không cần mọi dữ liệu đi qua RAM tại mỗi lần đồng bộ.

Cũng cần phân biệt:

- **Compiler barrier:** ràng buộc việc trình biên dịch di chuyển thao tác.
- **CPU memory barrier:** ràng buộc thứ tự quan sát ở cấp phần cứng.
- **Cache flush hoặc persistence operation:** các thao tác có mục tiêu khác, ví dụ đẩy dữ liệu đến một miền lưu trữ bền vững theo yêu cầu của nền tảng.

Dùng sai loại barrier hoặc đặt barrier mà không có quan hệ đồng bộ đầy đủ vẫn có thể để chương trình sai.

## 3. Mô hình bộ nhớ của ngôn ngữ lập trình

Mô hình bộ nhớ ngôn ngữ định nghĩa hành vi của chương trình có nhiều luồng truy cập cùng bộ nhớ. Nó là hợp đồng giữa người viết chương trình, trình biên dịch và nền tảng chạy.

Mô hình này trả lời các câu hỏi như:

- Khi nào hai thao tác được xem là có thứ tự?
- Khi nào thao tác ghi của một luồng được bảo đảm hiển thị với luồng khác?
- Một thao tác atomic có thể quan sát giá trị nào?
- Khi nào một chương trình có data race và hành vi không còn được ngôn ngữ bảo đảm?

Các ngôn ngữ có mô hình khác nhau. Phần tiếp theo dùng C++ làm ví dụ vì C++ định nghĩa rõ các mức thứ tự bộ nhớ cho atomic. Java cũng có mô hình bộ nhớ riêng với quan hệ happens-before, volatile và monitor; không nên suy diễn ngữ nghĩa của một ngôn ngữ sang ngôn ngữ khác chỉ vì chúng dùng cùng một tên như volatile.

### 3.1. Sequenced-before

Trong một luồng, quan hệ **sequenced-before** mô tả thứ tự giữa các đánh giá hoặc thao tác theo quy tắc của ngôn ngữ.

Ví dụ:

~~~cpp
int x = 10;
int y = x + 5;
~~~

Thao tác ghi vào x được sắp trước thao tác đọc x để tính y trong cùng luồng. Trình biên dịch vẫn có thể tối ưu mã máy, nhưng phải giữ hành vi mà mô hình ngôn ngữ quy định.

### 3.2. Synchronizes-with

Quan hệ **synchronizes-with** nối một thao tác đồng bộ ở luồng này với thao tác tương ứng ở luồng khác. Ví dụ trong C++, một lần ghi atomic với memory order release có thể đồng bộ với lần đọc atomic memory order acquire nếu lần đọc đó lấy giá trị từ lần ghi release hoặc release sequence tương ứng.

Một lần khóa mutex thành công sau lần mở khóa mutex trước đó cũng tạo quan hệ đồng bộ theo hợp đồng của mutex.

### 3.3. Happens-before

Quan hệ **happens-before** kết hợp thứ tự trong một luồng với các quan hệ đồng bộ giữa các luồng. Nó được đóng bắc cầu: nếu A happens-before B và B happens-before C, thì A happens-before C.

Đây là công cụ quan trọng để lập luận về tính đúng đắn. Khi một thao tác ghi dữ liệu happens-before thao tác đọc dữ liệu tương ứng, mô hình ngôn ngữ bảo đảm thứ tự cần thiết cho việc đọc đó.

Có thể hình dung:

~~~text
Luồng A                         Luồng B
  ghi dữ liệu
      |
  sequenced-before
      |
  store release  -------- synchronizes-with -------- load acquire
                                                        |
                                                   sequenced-before
                                                        |
                                                     đọc dữ liệu

  ghi dữ liệu ------------- happens-before ----------> đọc dữ liệu
~~~

Mũi tên happens-before không có nghĩa CPU nhất thiết thực hiện hai lệnh sát nhau theo thời gian thực. Nó biểu diễn một quan hệ thứ tự mà ngôn ngữ bảo đảm để chương trình được phép suy luận.

### 3.4. Data race trong C++

Trong C++, data race xảy ra khi hai luồng có các thao tác truy cập xung đột đến cùng một vùng nhớ, ít nhất một thao tác là ghi, có ít nhất một thao tác không atomic, và các thao tác không được sắp thứ tự happens-before với nhau.

Một data race làm chương trình có **undefined behavior**. Điều này có nghĩa trình biên dịch không phải bảo đảm một kết quả cụ thể; chương trình có thể cho kết quả bất ngờ hoặc bị tối ưu theo cách người viết không dự đoán được.

Ví dụ không an toàn:

~~~cpp
int counter = 0;

// Luồng A
counter = counter + 1;

// Luồng B
counter = counter + 1;
~~~

Cả hai luồng cùng đọc và ghi counter mà không có đồng bộ. Một lần tăng cũng gồm đọc, tính toán và ghi; các thao tác có thể xen kẽ. Trong C++, đây là data race, không chỉ là trường hợp “cập nhật bị mất”.

Có thể sửa bằng mutex:

~~~cpp
std::mutex m;
int counter = 0;

void increment() {
    std::lock_guard<std::mutex> guard(m);
    ++counter;
}
~~~

Mọi truy cập có thể xung đột vào counter phải tuân theo cùng một mutex. Nếu có luồng đọc counter mà không khóa mutex, data race vẫn có thể tồn tại.

## 4. Hợp đồng của một cơ chế đồng bộ

Một cơ chế đồng bộ là một giao diện có những bảo đảm cụ thể. Khi chọn cơ chế, cần biết nó bảo đảm điều gì và điều gì vẫn thuộc trách nhiệm của người viết chương trình.

### 4.1. Mutex: loại trừ tương hỗ và chuyển giao quyền truy cập

Mutex bảo đảm tại một thời điểm chỉ có một luồng sở hữu khóa theo hợp đồng của mutex. Luồng lấy khóa sau khi luồng trước mở khóa cùng mutex sẽ nhận được quan hệ đồng bộ tương ứng.

Ví dụ:

~~~cpp
std::mutex m;
int balance = 0;

void deposit(int amount) {
    std::lock_guard<std::mutex> guard(m);
    balance += amount;
}
~~~

Mutex vừa bảo vệ thao tác cập nhật khỏi xen kẽ, vừa tạo thứ tự cần thiết để các thay đổi được luồng lấy khóa sau quan sát. Phạm vi khóa cần bao trùm mọi truy cập có xung đột vào trạng thái được bảo vệ.

Mutex không tự động bảo vệ dữ liệu nếu một số đường truy cập bỏ qua khóa. Nó cũng không tự bảo đảm chương trình không deadlock; thứ tự lấy nhiều khóa vẫn cần được thiết kế nhất quán.

### 4.2. Atomic: thao tác không bị xé nhỏ

Atomic cung cấp thao tác nguyên tử trên một đối tượng được hỗ trợ. Các thao tác đọc, ghi hoặc read-modify-write của đối tượng đó được mô hình ngôn ngữ điều phối theo quy tắc atomic.

Ví dụ:

~~~cpp
std::atomic<int> counter{0};

void increment() {
    counter.fetch_add(1, std::memory_order_relaxed);
}
~~~

Mỗi lần fetch_add là một cập nhật nguyên tử, vì vậy không có hai lần tăng cùng ghi đè kết quả của nhau. Ở ví dụ này, counter chỉ dùng để đếm; nó không công bố dữ liệu khác nên relaxed có thể đủ.

Atomic không tự động làm cho mọi biến liên quan trở nên an toàn. Nếu một cờ atomic được dùng để báo rằng một biến thường đã sẵn sàng, cần chọn thứ tự bộ nhớ phù hợp để thiết lập quan hệ giữa lần ghi biến thường và lần đọc biến thường.

### 4.3. Condition variable: chờ một điều kiện được bảo vệ

Condition variable cho phép một luồng ngủ khi điều kiện chưa đúng và được đánh thức khi luồng khác có thể đã thay đổi trạng thái. Điều kiện thực tế (*predicate*) thường được bảo vệ bởi mutex.

~~~cpp
std::mutex m;
std::condition_variable cv;
bool ready = false;

void consumer() {
    std::unique_lock<std::mutex> lock(m);
    cv.wait(lock, [] { return ready; });
    // Sử dụng trạng thái sau khi predicate đúng.
}

void producer() {
    {
        std::lock_guard<std::mutex> lock(m);
        ready = true;
    }
    cv.notify_one();
}
~~~

Dạng wait nhận predicate tương đương với việc kiểm tra điều kiện trong vòng lặp. Điều này cần thiết vì condition variable có thể đánh thức giả (*spurious wakeup*), hoặc một luồng khác có thể thay đổi điều kiện trước khi luồng đang chờ lấy lại mutex. Thông báo notify không thay thế mutex và predicate.

### 4.4. Semaphore: điều phối số lượng quyền truy cập

Semaphore duy trì một bộ đếm giấy phép. Thao tác acquire lấy một giấy phép hoặc chờ khi chưa có giấy phép; release trả giấy phép. Semaphore hữu ích để giới hạn số tác vụ đồng thời hoặc báo hiệu số lượng tài nguyên sẵn có.

Semaphore khác mutex ở mục đích: mutex thường bảo vệ một vùng trạng thái độc quyền, còn semaphore điều phối số lượng quyền truy cập. Không nên dùng chúng thay thế tùy tiện cho nhau.

### 4.5. Hợp đồng cần đọc trong tài liệu API

Khi dùng một nguyên thủy đồng bộ, cần xác định:

- Thao tác nào là điểm lấy quyền và điểm nhả quyền?
- Nó tạo quan hệ synchronizes-with hoặc happens-before nào?
- Phạm vi dữ liệu nào được bảo vệ?
- Có thể chờ, đánh thức giả, timeout hoặc thất bại hay không?
- Có bảo đảm công bằng hoặc tiến triển không, hay điều đó phụ thuộc lịch CPU?
- Ai chịu trách nhiệm duy trì predicate và vòng đời của đối tượng?

Đọc hợp đồng API giúp tránh suy luận rằng một thao tác có tên “atomic”, “volatile”, “signal” hoặc “barrier” chắc chắn bảo đảm mọi loại đồng bộ.

## 5. Các mức thứ tự bộ nhớ trong C++

C++ cho phép chỉ định mức thứ tự bộ nhớ cho nhiều thao tác atomic. Các mức này cân bằng giữa ràng buộc thứ tự và hiệu năng.

| Mức thứ tự | Bảo đảm chính | Trường hợp thường gặp |
|---|---|---|
| memory_order_relaxed | Thao tác atomic vẫn nguyên tử và tuân theo thứ tự nhất quán riêng của đối tượng; không tạo đồng bộ để công bố dữ liệu khác | Bộ đếm độc lập, thống kê |
| memory_order_release | Đặt ràng buộc release lên thao tác ghi hoặc read-modify-write; các thao tác trước nó có thể được công bố cho acquire tương ứng | Công bố trạng thái hoặc dữ liệu |
| memory_order_acquire | Đặt ràng buộc acquire lên thao tác đọc hoặc read-modify-write; nếu đọc từ release tương ứng, thao tác trước release được sắp trước thao tác sau acquire | Nhận dữ liệu đã công bố |
| memory_order_acq_rel | Kết hợp acquire và release trên thao tác read-modify-write | Trao đổi trạng thái nguyên tử hai chiều |
| memory_order_seq_cst | Có ngữ nghĩa acquire/release thích hợp và các thao tác seq_cst tham gia một thứ tự tổng thể nhất quán với các ràng buộc của mô hình | Khi cần thứ tự toàn cục dễ lập luận hơn |

### 5.1. Relaxed: nguyên tử nhưng không công bố dữ liệu khác

Với relaxed, các luồng vẫn không quan sát một lần cập nhật atomic như một thao tác bị xé nhỏ. Mỗi đối tượng atomic có thứ tự sửa đổi riêng (*modification order*), nhưng thao tác relaxed không tạo quan hệ synchronizes-with để sắp thứ tự các truy cập đến biến không atomic khác.

Do đó, relaxed thích hợp cho bộ đếm độc lập, số liệu thống kê hoặc trạng thái mà tính nguyên tử là yêu cầu duy nhất. Nó không đủ nếu người viết muốn dùng một atomic làm tín hiệu công bố dữ liệu thường.

### 5.2. Release và acquire: công bố và tiếp nhận dữ liệu

Release thường được dùng ở phía công bố. Acquire được dùng ở phía nhận. Nếu thao tác acquire đọc giá trị từ thao tác release tương ứng hoặc release sequence, thao tác trước release happens-before thao tác sau acquire.

Ví dụ:

~~~cpp
int payload = 0;
std::atomic<bool> ready{false};

// Luồng gửi
void publish() {
    payload = 42;
    ready.store(true, std::memory_order_release);
}

// Luồng nhận
void consume() {
    if (ready.load(std::memory_order_acquire)) {
        // Khi load đọc giá trị true từ lần store release,
        // lần ghi payload đã happens-before lần đọc này.
        assert(payload == 42);
    }
}
~~~

Điều kiện quan trọng là lần load acquire phải đọc giá trị được công bố bởi lần store release (hoặc release sequence thích hợp). Khi đó, lần ghi payload được sắp trước lần đọc payload. Nếu load trả về false, luồng nhận chưa được phép dùng payload theo giả định dữ liệu đã sẵn sàng.

### 5.3. Vì sao relaxed không đủ cho ví dụ công bố?

Nếu đổi cả hai thao tác trên ready thành relaxed, atomic ready vẫn nguyên tử nhưng không tạo quan hệ đồng bộ với payload. Một biến thể an toàn để minh họa vấn đề là cho cả payload và ready đều là atomic:

~~~cpp
std::atomic<int> payload{0};
std::atomic<int> ready{0};

// Luồng gửi
payload.store(42, std::memory_order_relaxed);
ready.store(1, std::memory_order_relaxed);

// Luồng nhận
if (ready.load(std::memory_order_relaxed) == 1) {
    int value = payload.load(std::memory_order_relaxed);
    // value vẫn có thể là 0.
}
~~~

Luồng nhận có thể thấy ready bằng 1 nhưng vẫn đọc payload bằng 0, vì hai thao tác relaxed không thiết lập thứ tự công bố giữa hai đối tượng atomic. Nếu payload là biến thường, việc truy cập không đồng bộ có thể dẫn đến data race và undefined behavior trong C++.

### 5.4. Acquire-release trên thao tác read-modify-write

Một thao tác như compare_exchange, exchange hoặc fetch_add có thể vừa đọc vừa ghi một đối tượng atomic. Với memory_order_acq_rel, thao tác có phần acquire để tiếp nhận những thay đổi được công bố trước đó và phần release để công bố thay đổi của chính nó cho thao tác acquire sau này.

Cần chọn mức thứ tự theo vai trò thực tế của thao tác. Dùng acq_rel cho mọi atomic có thể thêm ràng buộc không cần thiết; dùng relaxed ở nơi cần công bố dữ liệu lại làm mất bảo đảm.

### 5.5. Sequential consistency

memory_order_seq_cst là mức dễ lập luận hơn trong nhiều trường hợp vì các thao tác seq_cst tham gia một thứ tự tổng thể duy nhất, đồng thời vẫn phải tuân theo các quan hệ happens-before và các ràng buộc khác của mô hình C++.

Thứ tự tổng thể này chỉ áp dụng theo phạm vi các thao tác và fence seq_cst được mô hình quy định. Không nên hiểu nó là mọi lệnh trong toàn bộ chương trình đều được thực thi theo một thứ tự thời gian toàn cục duy nhất.

Seq_cst thường là lựa chọn tốt để bắt đầu khi ưu tiên tính dễ hiểu và chưa có bằng chứng rằng thứ tự yếu hơn là nút thắt hiệu năng. Chỉ nên giảm mức thứ tự sau khi đã chứng minh tính đúng đắn và đo được lợi ích.

## 6. Ví dụ: xây dựng hợp đồng công bố dữ liệu

Một mẫu phổ biến là một luồng tạo đối tượng hoặc nội dung, rồi công bố rằng nội dung đã sẵn sàng. Luồng nhận chỉ sử dụng nội dung sau khi quan sát tín hiệu công bố.

~~~cpp
#include <atomic>
#include <cassert>

struct Message {
    int value = 0;
};

Message message;
std::atomic<bool> published{false};

void producer() {
    message.value = 2026;
    published.store(true, std::memory_order_release);
}

void consumer() {
    if (published.load(std::memory_order_acquire)) {
        assert(message.value == 2026);
    }
}
~~~

Hợp đồng của ví dụ:

1. Producer ghi message.value trước thao tác release.
2. Consumer thực hiện acquire trên cùng cờ published.
3. Nếu acquire đọc giá trị true được release công bố, hai thao tác đồng bộ với nhau.
4. Lần ghi message.value happens-before lần đọc message.value.
5. Consumer chỉ đọc message.value sau khi quan sát tín hiệu đã công bố.

Ví dụ giả định chỉ có một lần công bố và message không bị thay đổi sau khi công bố. Nếu có nhiều lần cập nhật hoặc nhiều producer, cần thiết kế thêm quyền sở hữu, vòng đời và giao thức tái sử dụng dữ liệu. Release/acquire không tự giải quyết việc hai producer cùng ghi vào message hoặc producer ghi đè trong lúc consumer đang đọc.

## 7. Khác biệt giữa mô hình phần cứng và mô hình ngôn ngữ

Mô hình phần cứng và mô hình ngôn ngữ liên quan chặt chẽ nhưng không thay thế nhau.

| Khía cạnh | Mô hình bộ nhớ phần cứng | Mô hình bộ nhớ ngôn ngữ |
|---|---|---|
| Định nghĩa bởi | Kiến trúc CPU và nền tảng | Đặc tả ngôn ngữ và thư viện |
| Đối tượng chính | Lệnh máy, lõi CPU, cache và thứ tự quan sát | Thao tác trong chương trình, luồng và quan hệ đồng bộ |
| Ràng buộc | Những thứ tự CPU phải bảo đảm hoặc được phép | Những hành vi chương trình được bảo đảm và tối ưu hóa được phép |
| Cơ chế | Lệnh load/store, atomic instruction, barrier | Mutex, atomic, volatile theo ngôn ngữ, happens-before |
| Người viết chương trình | Thường không nên phụ thuộc trực tiếp vào chi tiết CPU | Cần tuân thủ khi viết chương trình đồng thời |

Trình biên dịch ánh xạ các bảo đảm của mô hình ngôn ngữ sang lệnh và barrier thích hợp trên kiến trúc đích. Một thao tác acquire có thể được ánh xạ khác nhau trên x86 và ARM, nhưng chương trình vẫn dựa vào cùng một hợp đồng ở cấp ngôn ngữ.

Điều này giải thích vì sao chương trình chạy đúng trên một máy không chứng minh rằng nó đúng trên mọi kiến trúc. Có thể một CPU cụ thể vô tình cung cấp thứ tự mạnh hơn mức chương trình yêu cầu; khi chuyển sang CPU khác, lỗi mới xuất hiện.

## 8. Các hiểu lầm và lỗi thường gặp

### 8.1. Cho rằng atomic nghĩa là mọi dữ liệu liên quan đều an toàn

Atomic chỉ bảo vệ thao tác trên đối tượng atomic theo hợp đồng của nó. Các biến thường khác vẫn cần được sắp thứ tự hoặc bảo vệ. Cờ atomic relaxed không tự công bố một cấu trúc dữ liệu thường.

### 8.2. Dùng volatile thay cho atomic hoặc mutex

Trong C++, volatile không làm thao tác trở thành atomic và không thiết lập quan hệ happens-before giữa các luồng. Nó phục vụ một số trường hợp truy cập có tính chất đặc biệt như bộ nhớ ánh xạ thiết bị, theo quy tắc của nền tảng.

Trong Java, volatile có ngữ nghĩa đồng bộ bộ nhớ được đặc tả. Vì vậy, không được áp dụng kết luận về volatile của C++ cho Java hoặc ngược lại. Luôn kiểm tra ngữ nghĩa của đúng ngôn ngữ đang sử dụng.

### 8.3. Nghĩ rằng cache coherence loại bỏ data race

Cache coherence không thay thế quy tắc đồng bộ ở cấp ngôn ngữ. Hai luồng cùng ghi một biến thường mà không có đồng bộ vẫn có thể tạo data race trong C++, kể cả khi CPU dùng giao thức cache coherence rất mạnh.

### 8.4. Chỉ khóa ở phía ghi

Nếu luồng ghi dùng mutex nhưng luồng đọc truy cập cùng dữ liệu mà không dùng mutex hoặc cơ chế đồng bộ tương đương, việc đọc vẫn có thể xung đột với ghi. Tất cả đường truy cập có thể xung đột cần tuân theo cùng một hợp đồng bảo vệ.

### 8.5. Dùng notify như thể nó là dữ liệu điều kiện

Condition variable chỉ báo rằng trạng thái có thể đã thay đổi. Luồng thức dậy phải kiểm tra lại predicate dưới mutex. Không nên xem một lần notify là bằng chứng rằng điều kiện vẫn đúng tại thời điểm luồng tiếp tục.

### 8.6. Nghĩ rằng memory barrier luôn làm mới RAM

Barrier đặt ràng buộc thứ tự. Nó không phải lệnh “xóa cache”, “ghi toàn bộ RAM” hay “làm mới mọi biến”. Chọn barrier phải dựa trên hợp đồng của mô hình bộ nhớ, không dựa trên hình dung vật lý đơn giản hóa.

### 8.7. Tối ưu memory order trước khi có chứng minh

Chuyển seq_cst sang relaxed hoặc tự đặt fence có thể làm chương trình khó lập luận hơn và tạo lỗi hiếm, khó tái hiện. Cần xác định quan hệ happens-before mong muốn trước, sau đó mới chọn mức thứ tự thấp nhất vẫn đáp ứng hợp đồng.

## 9. Quy trình thiết kế đồng bộ có thể kiểm chứng

Khi thiết kế một cấu trúc dữ liệu hoặc giao thức giữa các luồng, có thể làm theo các bước:

1. **Xác định dữ liệu dùng chung:** liệt kê biến, cấu trúc và vùng nhớ mà nhiều luồng có thể đọc hoặc ghi.
2. **Xác định quyền sở hữu:** quyết định luồng nào được ghi, luồng nào được đọc và thời điểm chuyển quyền.
3. **Xác định các xung đột:** tìm cặp thao tác đọc/ghi có thể chạy đồng thời trên cùng dữ liệu.
4. **Chọn cơ chế:** dùng mutex cho vùng trạng thái cần loại trừ tương hỗ; dùng atomic khi cần thao tác nguyên tử và có thể mô tả rõ thứ tự; dùng condition variable hoặc semaphore cho chờ và điều phối.
5. **Viết quan hệ thứ tự:** xác định thao tác nào phải happens-before thao tác nào. Với atomic, chỉ rõ release/acquire hoặc mức thứ tự cần thiết.
6. **Kiểm tra mọi đường truy cập:** bảo đảm không có đường đọc hoặc ghi nào bỏ qua hợp đồng bảo vệ.
7. **Kiểm tra vòng đời và tiến triển:** xem xét deadlock, starvation, timeout, hủy tác vụ và thời điểm giải phóng bộ nhớ.
8. **Kiểm thử và phân tích:** dùng ThreadSanitizer hoặc công cụ phát hiện race phù hợp, kiểm thử nhiều lịch thực thi và cân nhắc model checker cho thuật toán đồng thời phức tạp.

Kiểm thử có thể phát hiện một số lỗi nhưng không chứng minh mọi lịch thực thi đều đúng. Công cụ phát hiện data race cũng không tự chứng minh thuật toán không deadlock hoặc đáp ứng yêu cầu tiến triển. Cần kết hợp lập luận theo hợp đồng với kiểm thử.

## 10. Tình huống áp dụng

### Bộ đếm dùng chung

Nhiều luồng chỉ cần tăng một bộ đếm và không cần công bố dữ liệu khác. Atomic với relaxed thường đáp ứng yêu cầu nguyên tử mà không thêm quan hệ thứ tự không cần thiết.

### Hàng đợi có nhiều trường dữ liệu

Một producer ghi nội dung phần tử rồi công bố phần tử cho consumer. Cần một hợp đồng đồng bộ bảo đảm consumer chỉ đọc sau khi dữ liệu đã được công bố. Có thể dùng mutex và condition variable, hoặc một cấu trúc hàng đợi lock-free có giao thức release/acquire đã được thiết kế và kiểm chứng.

### Cấu hình chỉ đọc sau khi khởi tạo

Một luồng khởi tạo cấu hình rồi công bố con trỏ hoặc cờ sẵn sàng. Các luồng khác chỉ đọc sau khi nhận tín hiệu acquire tương ứng. Ngoài thứ tự bộ nhớ, chương trình phải bảo đảm đối tượng chưa bị giải phóng hoặc thay thế trong lúc còn người đọc.

### Giao tiếp với thiết bị

Bộ nhớ ánh xạ thiết bị có thể có quy tắc truy cập riêng và cần primitive do hệ điều hành hoặc nền tảng cung cấp. Không thể mặc định rằng mutex, atomic thông thường hoặc volatile của ngôn ngữ đều đủ để điều khiển thiết bị đúng cách.

## 11. Tự kiểm tra kiến thức

1. Cache coherence và memory consistency khác nhau ở điểm nào? Vì sao cache coherence không tự loại bỏ data race?
2. Một thao tác atomic relaxed có bảo đảm tính nguyên tử không? Nó có tự công bố các lần ghi vào biến thường trước đó không?
3. Trong C++, khi nào một store release đồng bộ với một load acquire?
4. Vì sao data race trên biến thường có thể dẫn đến undefined behavior thay vì chỉ làm mất một lần cập nhật?
5. Tại sao condition variable thường phải chờ trong vòng lặp kiểm tra predicate?
6. Memory barrier có đồng nghĩa với việc ghi mọi dữ liệu xuống RAM không?
7. Khi nào có thể chọn relaxed cho một bộ đếm atomic? Khi nào cần release/acquire?
8. Vì sao chương trình chạy đúng trên x86 vẫn có thể sai khi chạy trên ARM?

**Gợi ý trả lời:**

1. Coherence xử lý tính nhất quán của bản sao trên cùng vị trí; consistency quy định thứ tự quan sát giữa nhiều thao tác. Data race là vấn đề của mô hình ngôn ngữ và hợp đồng truy cập, không được giải quyết chỉ bằng coherence.
2. Có, thao tác trên đối tượng atomic vẫn nguyên tử; không, relaxed không tạo quan hệ đồng bộ để công bố các biến khác.
3. Khi load acquire đọc giá trị từ store release tương ứng hoặc release sequence thích hợp.
4. Vì mô hình C++ định nghĩa data race là undefined behavior, nên trình biên dịch không phải giữ một kết quả cụ thể.
5. Vì có thể đánh thức giả hoặc predicate đã đổi trước khi luồng lấy lại mutex.
6. Không. Barrier ràng buộc thứ tự quan sát, không nhất thiết đẩy toàn bộ cache xuống RAM.
7. Relaxed phù hợp nếu chỉ cần cập nhật nguyên tử độc lập; release/acquire cần khi thao tác atomic truyền quyền quan sát dữ liệu khác giữa các luồng.
8. Vì ARM có thể cho phép những thứ tự bộ nhớ mà x86 thường không cho phép; chương trình dựa vào hành vi mạnh hơn mức hợp đồng sẽ có thể lộ lỗi.



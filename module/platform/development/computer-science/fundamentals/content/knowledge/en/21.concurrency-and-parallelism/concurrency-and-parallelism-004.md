# Nguyên tử, tính hiển thị và thứ tự bộ nhớ

Khi hai luồng cùng truy cập một biến, việc chương trình có đúng hay không không chỉ phụ thuộc vào **giá trị** được tính. Nó còn phụ thuộc vào **thao tác có thể bị xen vào giữa hay không**, **các luồng có nhìn thấy những thay đổi của nhau hay không**, và **thứ tự thực thi/quan sát nào được ngôn ngữ cùng phần cứng bảo đảm**.

Ba câu hỏi đó lần lượt dẫn tới ba khái niệm trung tâm: **tính nguyên tử (atomicity)**, **tính hiển thị (visibility)** và **thứ tự bộ nhớ (memory ordering)**. Chúng liên quan chặt chẽ nhưng **không đồng nghĩa**. Một phép ghi 32-bit có thể là nguyên tử trên một nền tảng nhưng không đủ để bảo đảm một luồng khác nhìn thấy cả bộ dữ liệu liên quan ở trạng thái nhất quán. Một biến có thể được đọc lại nhiều lần nhưng không có quan hệ đồng bộ để bảo đảm thứ tự với các thao tác khác. Và một đoạn chương trình nhìn có vẻ thực hiện theo thứ tự trong mã nguồn vẫn có thể có những hành vi liên luồng khác với trực giác khi compiler và CPU được phép tối ưu.

Bài thuộc chương **Đồng thời và song song** của **COMPUTER_SCIENCE_FUNDAMENTALS**: xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; liên hệ việc chương trình chạy trên hệ điều hành, CPU, RAM, mạng, cơ sở dữ liệu và các bài toán thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **concurrency** và **parallelism**, đồng thời giải thích vì sao interleaving tạo ra lỗi.
2. Mô tả ba thuộc tính **atomicity – visibility – ordering** bằng ví dụ có nhiều luồng.
3. Nhận diện **data race**, **race condition** và **lost update**, không đánh đồng mọi lỗi logic đồng thời.
4. Hiểu vì sao một biểu thức như **counter += 1** thường là thao tác đọc–tính–ghi, không mặc nhiên nguyên tử.
5. Phân biệt tính nguyên tử của **một thao tác** với tính nguyên tử của **một quy trình nhiều bước**.
6. Hiểu ý tưởng **compiler/CPU reordering**, **store buffer**, cache coherence và giới hạn của mô hình tuần tự.
7. Giải thích khái niệm **happens-before**, **synchronizes-with**, **data-race freedom** và công bố dữ liệu an toàn.
8. So sánh các mức **relaxed, release, acquire, acq_rel, sequentially consistent** ở mức cơ bản theo mô hình C++.
9. Viết ví dụ **mutex** và **atomic counter** có hợp đồng rõ.
10. Phân biệt **volatile**, **atomic**, **memory fence**, **lock**, **condition variable** và thời điểm nên dùng.
11. Hiểu những giới hạn của **GIL trong CPython**, luồng Python, tiến trình và coroutine.
12. Phân tích race ở cache, hàng đợi công việc, hệ thống ghi danh hoặc cập nhật dữ liệu database.
13. Đánh giá chi phí **contention**, false sharing và các đặc điểm lock-free/CAS/ABA.
14. Đưa ra chiến lược kiểm thử, quan sát và thiết kế tránh lỗi đồng thời.

## 2. Đồng thời và song song không phải một khái niệm

**Đồng thời (concurrency)** nói về nhiều công việc cùng đang được quản lý, tiến triển theo những khoảng thời gian có thể xen kẽ nhau.

**Song song (parallelism)** nói về việc nhiều thao tác thực sự được thực hiện ở cùng một thời điểm trên những tài nguyên thực thi khác nhau.

~~~text
Đồng thời trên một lõi:
Thời gian →
Luồng A: [A1][  ][A2][  ][A3]
Luồng B: [  ][B1][  ][B2][  ]

Song song trên hai lõi:
Thời gian →
Lõi 1:   [A1][A2][A3]
Lõi 2:   [B1][B2][B3]
~~~

Mô hình đồng thời có thể có trên một lõi nhờ hệ điều hành chuyển đổi luồng. Song song thường cần nhiều lõi/đơn vị thực thi hoặc nhiều phần cứng có khả năng hoạt động độc lập.

### 2.1. Vì sao cả hai đều có lỗi thứ tự?

Nếu hai công việc truy cập dữ liệu dùng chung, kết quả có thể phụ thuộc vào **thứ tự các thao tác** trong cả trường hợp xen kẽ trên một lõi lẫn thực thi thực sự song song trên nhiều lõi.

### 2.2. Đơn vị thực thi thường gặp

- **Thread:** chia sẻ không gian địa chỉ trong cùng tiến trình theo mô hình OS thông dụng.
- **Process:** thường có không gian địa chỉ cách ly, có thể trao đổi qua IPC/shared memory.
- **Coroutine/task:** có thể nhường điều khiển khi await/yield.
- **Thiết bị và dịch vụ ngoài:** hoạt động bất đồng bộ qua mạng/I/O.

Không thể chỉ nhìn chữ **async** hay **thread** rồi kết luận mã đang chạy trên bao nhiêu lõi.

## 3. Ba thuộc tính cốt lõi

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Atomicity** | Thao tác có được quan sát như một đơn vị không bị xen giữa ở mức hợp đồng đang xét? | Một atomic fetch_add |
| **Visibility** | Khi nào một luồng được bảo đảm nhìn thấy thay đổi của luồng khác? | Thấy dữ liệu sau acquire từ release |
| **Ordering** | Những thao tác nào phải được quan sát theo quan hệ trước–sau? | Ghi payload trước khi công bố ready |

### 3.1. Không suy thuộc tính này ra thuộc tính khác

Giả sử biến **ready** được cập nhật bằng một atomic store. Một luồng có thể đọc được **ready=true** mà vẫn không được bảo đảm nhìn thấy đúng nội dung của một biến **payload không atomic**, nếu không có quan hệ đồng bộ thích hợp giữa hai luồng.

**Atomic ready** mới bảo vệ bản thân thao tác trên ready; để công bố payload an toàn cần thêm **memory ordering** phù hợp, chẳng hạn release/acquire trong C++.

### 3.2. Thao tác khác giao dịch

Một cập nhật atomic cho **counter** không làm đồng thời việc kiểm tra quyền, trừ tiền, ghi đơn hàng và gửi email trở thành một giao dịch nguyên tử.

Tính nguyên tử luôn phải hỏi: **nguyên tử ở phạm vi thao tác nào, trong mô hình hệ thống nào và đối với những người quan sát nào?**

## 4. Race condition: kết quả phụ thuộc lịch thực thi

Một **race condition** xảy ra khi hành vi có ý nghĩa của hệ thống phụ thuộc vào thứ tự/thời điểm những công việc đồng thời diễn ra và có thể cho kết quả không mong muốn.

Ví dụ hai người cùng ghi danh vào khóa học còn một chỗ:

~~~text
Trạng thái ban đầu: còn 1 chỗ

Yêu cầu A đọc: còn 1 chỗ
Yêu cầu B đọc: còn 1 chỗ
A quyết định: được ghi danh
B quyết định: được ghi danh
A ghi kết quả
B ghi kết quả
~~~

Nếu không có bảo vệ ở điểm ghi có thẩm quyền, quy trình có thể vượt sức chứa.

### 4.1. Race condition rộng hơn data race

Trong C++ và một số mô hình ngôn ngữ, **data race** có định nghĩa kỹ thuật liên quan các truy cập xung đột không có quan hệ happens-before cần thiết, trong đó có truy cập không atomic.

Hai giao dịch database có thể **cùng đọc một trạng thái rồi đưa ra quyết định sai** dù không có “data race C++” theo nghĩa mô hình bộ nhớ của ngôn ngữ.

### 4.2. Race không phải lúc nào cũng có kết quả sai

Một lịch chạy có thể vô tình cho kết quả đúng. Đó là lý do lỗi đồng thời thường **không ổn định, khó tái hiện và dễ biến mất khi thêm log hoặc debugger**.

## 5. Lost update: minh họa đọc–tính–ghi

Giả sử biến chung bắt đầu bằng 0 và hai luồng cùng muốn tăng lên 1.

~~~text
Luồng A                  Luồng B
--------                 --------
Đọc counter = 0
                         Đọc counter = 0
Tính 0 + 1 = 1
                         Tính 0 + 1 = 1
Ghi counter = 1
                         Ghi counter = 1

Kết quả cuối: 1
Mong muốn: 2
~~~

Đây là **lost update**: một lần tăng bị mất vì hai lần cập nhật đều tính trên cùng trạng thái cũ.

### 5.1. “Một dòng code” không đồng nghĩa “một thao tác nguyên tử”

~~~python
counter += 1
~~~

Ngôn ngữ không tự bảo đảm cả quy trình đọc giá trị, cộng và ghi lại luôn bất khả phân với các thao tác của luồng khác.

### 5.2. Cần xác định mô hình chạy

Với chương trình C/C++ truy cập biến không atomic từ nhiều luồng và có xung đột không đồng bộ, vấn đề còn nghiêm trọng hơn “đôi khi mất một lần tăng”: chương trình có thể rơi vào **undefined behavior** theo mô hình bộ nhớ C++.

Trong Python, diễn giải phải theo ngôn ngữ/runtime và thao tác cụ thể, không áp dụng nguyên xi quy tắc undefined behavior của C++.

## 6. Ví dụ Python tái hiện lost update bằng Barrier

Để thấy rõ vấn đề mà không dựa vào việc **counter += 1** có bị chuyển luồng đúng ở một bytecode cụ thể hay không, ta chủ động tách đọc và ghi:

~~~python
from threading import Barrier, Thread

counter = 0
both_read = Barrier(2)

def worker():
    global counter
    snapshot = counter        # Hai luồng đọc trước khi ai ghi.
    both_read.wait()
    counter = snapshot + 1    # Cả hai ghi giá trị 1.

a = Thread(target=worker)
b = Thread(target=worker)
a.start()
b.start()
a.join()
b.join()

print(counter)  # 1
~~~

**Barrier** bảo đảm hai luồng đã đến mốc sau khi đọc trước khi cùng đi tiếp. Ở ví dụ này, cả hai **snapshot=0**, vì chưa luồng nào thực hiện câu lệnh ghi trước barrier.

### 6.1. Tại sao đây là một ví dụ tốt?

Nó phơi bày lỗi **quy trình cập nhật** thay vì trông chờ scheduler ngắt đúng chỗ trong một biểu thức đơn. Đây là minh họa về **lost update**, không phải khẳng định từng lần chạy CPython của biểu thức += thường xảy ra y hệt.

### 6.2. Vì sao Barrier chưa sửa lỗi?

Barrier chỉ phối hợp **thời điểm hai luồng được đi tiếp**. Nó không làm cho toàn bộ chuỗi **đọc → cộng → ghi** thành một thao tác loại trừ lẫn nhau.

Muốn bảo vệ counter cần **lock** hoặc **atomic read-modify-write** phù hợp.

## 7. Atomicity ở cấp thao tác máy và ngôn ngữ

**Nguyên tử** nghĩa là thao tác có hiệu ứng như một sự kiện không bị quan sát ở trạng thái trung gian ở phạm vi bảo đảm.

Ví dụ trong C++:

~~~cpp
#include <atomic>

std::atomic<int> counter{0};

// Một atomic read-modify-write:
counter.fetch_add(1, std::memory_order_relaxed);
~~~

**fetch_add** là một phép **read-modify-write atomic** theo hợp đồng của std::atomic. Hai luồng đều dùng fetch_add trên cùng counter sẽ không “đọc cùng giá trị cũ rồi ghi đè mất” theo cách của thao tác không được đồng bộ.

### 7.1. Atomic không nhất thiết miễn phí hay lock-free

Một kiểu atomic có thể được triển khai bằng chỉ thị phần cứng hoặc cơ chế khóa/hỗ trợ runtime, tùy kiểu, kích thước, căn chỉnh và nền tảng.

Hàm **is_lock_free()** trong C++ cho biết đặc điểm triển khai của một đối tượng atomic, chứ không làm phép toán mạnh hơn về tính đúng.

### 7.2. Tính nguyên tử không tự tạo bất biến nhiều trường

~~~text
balance = 100
reserved = 0
~~~

Ngay cả nếu hai biến riêng lẻ đều atomic, việc cập nhật **balance giảm 20** và **reserved tăng 20** không tự là một giao dịch atomic gồm hai trường. Người đọc có thể quan sát trạng thái giữa hai cập nhật nếu không có cơ chế tổng hợp phù hợp.

## 8. Atomic load, store và read-modify-write

Trong C++:

~~~cpp
#include <atomic>

std::atomic<int> value{0};

value.store(3, std::memory_order_relaxed);         // Ghi atomic
int x = value.load(std::memory_order_relaxed);     // Đọc atomic
int old = value.fetch_add(2, std::memory_order_relaxed);
// Nếu không có luồng khác: x=3, old=3, value=5.
~~~

### 8.1. Một atomic store không giống tăng atomic

Nếu làm:

~~~cpp
int snapshot = value.load(std::memory_order_relaxed);
value.store(snapshot + 1, std::memory_order_relaxed);
~~~

thì **hai thao tác riêng** vẫn có thể bị thao tác của luồng khác xen vào giữa; đây không phải phép tăng nguyên tử.

### 8.2. Atomic read-modify-write

**fetch_add**, **exchange** và **compare_exchange** là những phép RMW có hợp đồng atomic đối với đối tượng đang xét.

### 8.3. Không trộn atomic và non-atomic tùy ý

Trong C++, nếu cùng một vị trí bộ nhớ được truy cập xung đột bởi nhiều luồng mà thiếu đồng bộ, việc “đôi khi dùng atomic, đôi khi dùng con trỏ thường để sửa cùng dữ liệu” có thể tạo data race và undefined behavior.

## 9. Tính hiển thị (visibility) là gì?

Một luồng ghi một giá trị; một luồng khác cần nhìn thấy thay đổi ấy. Nhưng **khi nào và trong điều kiện nào** nó được bảo đảm nhìn thấy?

Trong mô hình lập trình đồng thời, tính hiển thị không nên dựa vào những câu như:

- “CPU sẽ cập nhật cache sau vài nanosecond.”
- “Nếu sleep đủ lâu thì chắc chắn đọc được.”
- “RAM chung nên mọi giá trị xuất hiện ngay.”
- “Ghi trước trong mã nguồn thì luồng kia phải thấy trước.”

Thay vào đó, cần dựa vào **cơ chế đồng bộ và mô hình bộ nhớ của ngôn ngữ**.

### 9.1. Công bố một đối tượng

Giả sử luồng A tạo một cấu trúc:

~~~text
payload.name = "Course A"
payload.capacity = 100
ready = true
~~~

Luồng B thấy ready=true và đọc payload. Cần bảo đảm cả:

1. B thấy trạng thái công bố.
2. Các ghi thiết lập payload trước công bố **xảy ra trước** các đọc payload phù hợp ở B.

Trong C++, release/acquire là một cách tạo quan hệ ấy.

### 9.2. Tầm nhìn phụ thuộc quan hệ đồng bộ

Không nên hiểu visibility là “một CPU giữ dữ liệu bí mật trong cache mãi”. Hardware cache coherence và language memory model là hai tầng khác nhau; những tối ưu compiler cùng quy tắc thực thi có thể làm kết quả không phù hợp với trực giác nếu thiếu đồng bộ.

## 10. Thứ tự mã nguồn khác thứ tự quan sát liên luồng

Một thread viết:

~~~text
A: ghi payload = 42
B: ghi ready = true
~~~

Về **sequenced-before** trong thread này, A đứng trước B. Nhưng việc một thread khác đọc ready rồi payload có thấy đúng giá trị không phụ thuộc **quan hệ đồng bộ giữa các luồng**.

### 10.1. Vì sao compiler có thể đổi thứ tự?

Trình biên dịch có thể tối ưu và sắp xếp lại các thao tác nếu vẫn đáp ứng hành vi được mô hình ngôn ngữ cho phép. Không được giả định compiler giữ mọi load/store theo đúng thứ tự dòng mã trên máy.

### 10.2. Vì sao phần cứng có thể có hiệu ứng đổi thứ tự?

CPU hiện đại có pipeline, store buffer, cache và thực thi ngoài thứ tự. Mô hình bộ nhớ của ISA quy định **những kết quả liên luồng nào có thể quan sát**.

### 10.3. Không phải “CPU làm mọi thứ ngẫu nhiên”

Cả compiler và CPU bị ràng buộc bởi quy tắc của ngôn ngữ, ISA và các cơ chế đồng bộ. Vấn đề là **những bảo đảm ấy yếu hơn trực giác tuần tự đơn giản** ở một số trường hợp.

## 11. Cache coherence không đồng nghĩa memory ordering

**Cache coherence** giúp các lõi phối hợp các bản sao của cùng một vị trí bộ nhớ theo giao thức của kiến trúc.

Tuy nhiên, coherence của từng vị trí **không tự bảo đảm thứ tự giữa các thao tác trên những vị trí khác nhau** theo mọi mô hình bộ nhớ.

~~~text
Thread A: ghi data = 42
          ghi ready = true

Thread B: thấy ready = true
          đọc data
~~~

Để B đọc data an toàn, cần xem:

- **data có được truy cập đồng bộ đúng không?**
- **ready có dùng cơ chế công bố phù hợp không?**
- **Có quan hệ happens-before giữa ghi và đọc data không?**

### 11.1. Vì sao “có chung RAM” chưa đủ?

Chia sẻ địa chỉ/đối tượng là điều kiện để trao đổi, nhưng không là giao thức quy định **thời điểm quan sát và thứ tự toàn bộ biến**.

### 11.2. Cache không hiểu quy tắc nghiệp vụ

Một cơ chế coherence có thể bảo đảm trạng thái nhất quán của cache line theo mô hình phần cứng nhưng không biết hai trường **balance** và **reserved** cần thay đổi cùng nhau theo quy tắc kế toán.

## 12. Happens-before: cách mô tả quan hệ cần thiết

**Happens-before** là quan hệ trong mô hình bộ nhớ dùng để xác định những thao tác nào được bảo đảm xảy ra trước những thao tác khác theo nghĩa có liên quan đến tính đúng.

Trong C++ (mô tả cơ bản):

- Các thao tác trong một luồng có quan hệ **sequenced-before** theo quy tắc đánh giá của ngôn ngữ.
- Một số thao tác đồng bộ giữa hai luồng tạo quan hệ **synchronizes-with**.
- Kết hợp các quan hệ thích hợp tạo **happens-before** có tính bắc cầu.

### 12.1. Ví dụ release/acquire

~~~text
Thread A                         Thread B
---------                        --------
data = 42
ready.store(true, release)   ->   ready.load(acquire) thấy true
                                  value = data
~~~

Nếu load acquire thực sự đọc giá trị do store release phù hợp công bố, quan hệ **synchronizes-with** được thiết lập, kéo theo:

~~~text
Ghi data = 42
   happens-before
Đọc data ở Thread B
~~~

Điều này hỗ trợ việc chia sẻ **data không atomic** theo mẫu công bố một lần, với điều kiện không có ghi xung đột khác thiếu đồng bộ.

### 12.2. “Thấy true” là điều kiện quan trọng

Một acquire load không tự tạo quan hệ với **mọi release store ở bất cứ đâu**. Quan hệ phụ thuộc vào đúng đối tượng atomic và giá trị/chuỗi release phù hợp mà load đọc từ đó.

### 12.3. Mô hình cần được nói rõ

Happens-before là thuật ngữ kỹ thuật được xác định cụ thể bởi ngôn ngữ như C++/Java. Không áp dụng từng chi tiết C++ nguyên xi cho Python, SQL hay một hệ thống phân tán.

## 13. Data race trong C++ và hậu quả

Theo mô hình C++, một **data race** xảy ra khi các hành động từ những thread khác nhau truy cập cùng vị trí bộ nhớ có xung đột (ít nhất một thao tác sửa), không phải đều là thao tác atomic theo quy định, và không có quan hệ happens-before/đồng bộ thích hợp.

Một chương trình có data race theo định nghĩa ấy có **undefined behavior**.

### 13.1. Ví dụ nguy hiểm

~~~cpp
int counter = 0;

void increment() {
    ++counter;  // Không an toàn nếu nhiều thread gọi đồng thời không đồng bộ.
}
~~~

Hai thread đồng thời gọi increment có thể có xung đột truy cập không atomic.

### 13.2. Tại sao không chỉ nói “kết quả có thể sai một lần cộng”?

Vì **undefined behavior** cho phép compiler tối ưu dựa trên giả định chương trình tuân thủ quy tắc của ngôn ngữ. Không nên hứa rằng kết quả chỉ là 1 hoặc 2 hay chỉ là đọc giá trị cũ.

### 13.3. Những cách tránh

- Dùng **mutex** bảo vệ mọi truy cập tới biến.
- Dùng **std::atomic<int>** với read-modify-write phù hợp.
- Phân chia dữ liệu để không có truy cập xung đột.
- Truyền thông điệp/ownership thay vì chia sẻ mutable state.

## 14. C++ std::atomic: hợp đồng là gì?

**std::atomic<T>** hỗ trợ những thao tác có ngữ nghĩa atomic theo mô hình C++ cho kiểu được hỗ trợ.

~~~cpp
#include <atomic>

std::atomic<int> counter{0};

void increment_once() {
    counter.fetch_add(1, std::memory_order_relaxed);
}
~~~

Ở đây, các lần **fetch_add** không làm mất cập nhật trên **counter** như mẫu load–store rời rạc, kể cả khi nhiều thread gọi đồng thời.

### 14.1. Atomicity và ordering là hai lựa chọn

- **Loại thao tác:** load, store, fetch_add, exchange, compare_exchange.
- **Memory order:** relaxed, acquire, release, acq_rel, seq_cst tùy thao tác.

Không phải mọi mức order đều hợp lệ cho mọi thao tác. Chẳng hạn một **store** không dùng memory_order_acquire như memory order của phép store thông thường; một **load** không dùng memory_order_release như order của phép load thông thường.

### 14.2. Mặc định là sequential consistency

Nhiều API **std::atomic** khi không truyền memory order mặc định dùng **memory_order_seq_cst**.

Đó là lựa chọn dễ suy luận hơn ở cấp nhập môn, nhưng vẫn phải thiết kế đúng **quy trình**; seq_cst không biến hai thao tác trên hai atomic khác nhau thành một transaction.

## 15. Các mức memory order: bản đồ khái niệm

Trong C++:

| Memory order | Ý chính | Trường hợp điển hình |
| --- | --- | --- |
| **relaxed** | Atomicity và thứ tự sửa đổi của chính atomic, không tạo đồng bộ release/acquire cho dữ liệu khác | Bộ đếm thống kê độc lập |
| **release** | Công bố các thao tác trước đó để bên acquire phù hợp quan sát | Ghi cờ ready |
| **acquire** | Nhận dữ liệu đã được công bố qua release phù hợp | Đọc cờ ready |
| **acq_rel** | Cả nhận và công bố, thường cho RMW | Thao tác chuyển giao trạng thái |
| **seq_cst** | Cung cấp ràng buộc thứ tự toàn cục mạnh hơn cho các thao tác seq_cst | Mẫu đơn giản cần suy luận trực giác |

### 15.1. Thứ tự mạnh hơn không có nghĩa khóa nhiều biến

Seq_cst là một **memory-order guarantee**, không có nghĩa “mọi lệnh trong hàm chạy như một critical section”.

### 15.2. Relaxed không đồng nghĩa thao tác có thể bị xé

Một phép **atomic store relaxed** vẫn là atomic đối với đối tượng atomic ấy. Nó không tự tạo **happens-before** cho dữ liệu thường được viết ở chỗ khác.

### 15.3. Chọn mức order

Mới học nên ưu tiên **mutex** hoặc **seq_cst** nếu không có yêu cầu rõ phải dùng mức yếu hơn. Dùng relaxed/release/acquire cần chứng minh **đường đồng bộ** chứ không chỉ dựa vào cảm giác chương trình chạy đúng khi thử.

## 16. Relaxed atomics: đếm nhưng không công bố dữ liệu khác

Một ví dụ thống kê số lần xử lý:

~~~cpp
#include <atomic>

std::atomic<unsigned long long> completed{0};

void on_job_completed() {
    completed.fetch_add(1, std::memory_order_relaxed);
}
~~~

Nếu completed chỉ là **số đếm** và không dùng để bảo đảm dữ liệu của các job khác đã được công bố tới luồng đọc, relaxed có thể đủ cho thuộc tính **không mất lần tăng**.

### 16.1. Những điều relaxed vẫn bảo đảm

- Các thao tác trên chính atomic có ngữ nghĩa atomic.
- Có thứ tự sửa đổi của từng đối tượng atomic theo mô hình C++.
- Một read-modify-write như fetch_add phối hợp cập nhật trên cùng đối tượng.

### 16.2. Những điều relaxed không bảo đảm

- Không tự công bố giá trị của một **payload non-atomic**.
- Không tự tạo thứ tự giữa nhiều atomic khác nhau theo ý định ứng dụng.
- Không tự làm một **bất biến nhiều trường** nguyên tử.

### 16.3. Ví dụ sai về suy luận

Nếu thread A cập nhật dữ liệu của một job rồi tăng counter relaxed, thread B thấy counter tăng **không đủ** để suy rằng B có thể đọc dữ liệu non-atomic của job đó mà không có cơ chế đồng bộ khác.

## 17. Release và acquire: công bố một trạng thái đã sẵn sàng

Một mẫu phổ biến là một thread chuẩn bị dữ liệu, rồi công bố cờ:

~~~text
Producer:
  ghi payload
  ready.store(true, release)

Consumer:
  đợi ready.load(acquire) == true
  đọc payload
~~~

Nếu consumer đọc được giá trị do release phù hợp ghi, những thao tác trước release trong producer có thể **happens-before** những thao tác sau acquire ở consumer theo mô hình C++.

### 17.1. Thứ tự đơn hướng

- **Release** đặt ranh giới để những thao tác có trước không bị quan sát sai so với công bố theo hợp đồng.
- **Acquire** bảo đảm các thao tác có sau được đặt đúng quan hệ với dữ liệu công bố mà nó nhận.

Không nên mô tả release là “đẩy toàn bộ RAM ra ổ đĩa” hay acquire là “tải lại mọi cache line”. Chúng là **ngữ nghĩa ordering của mô hình bộ nhớ**, được compiler và phần cứng thực hiện theo cách phù hợp.

### 17.2. Khi không có acquire đúng

Một load relaxed đọc ready=true **không tự tạo synchronizes-with** tương ứng để an toàn đọc payload non-atomic.

### 17.3. Khi có thêm người ghi

Mẫu công bố một lần cần hợp đồng rõ rằng **payload không bị sửa đồng thời** sau công bố theo cách gây xung đột. Nếu nhiều producer tiếp tục sửa payload, cần thiết kế đồng bộ phức tạp hơn.

## 18. Ví dụ C++ hoàn chỉnh: safe publication

~~~cpp
#include <atomic>
#include <iostream>
#include <thread>

int main() {
    int payload = 0;
    std::atomic<bool> ready{false};

    std::thread producer([&]() {
        payload = 42;  // Ghi thường trước khi công bố.
        ready.store(true, std::memory_order_release);
    });

    std::thread consumer([&]() {
        while (!ready.load(std::memory_order_acquire)) {
            std::this_thread::yield();
        }

        // Acquire đọc giá trị do release công bố:
        std::cout << payload << '\n';
    });

    producer.join();
    consumer.join();
}
~~~

Kết quả dự kiến:

~~~text
42
~~~

### 18.1. Vì sao đọc payload không tạo data race ở đây?

- Producer ghi payload **trước** release store.
- Consumer nhận **ready=true** qua acquire load.
- Store release và load acquire phù hợp tạo **synchronizes-with**.
- Ghi payload happens-before đọc payload.
- Không có thread nào sửa payload thêm sau khi công bố.

### 18.2. Nếu đổi acquire thành relaxed?

Không còn chính quan hệ đồng bộ vừa dùng để chứng minh truy cập payload non-atomic an toàn. Đoạn mã khi ấy không được coi là an toàn chỉ vì thường in 42 trên một CPU cụ thể.

### 18.3. Vì sao ví dụ vẫn không phải mẫu tối ưu cho mọi ứng dụng?

Vòng **spin/yield** có thể gây sử dụng CPU hoặc độ trễ không cần thiết nếu phải chờ lâu. Trong ứng dụng thật có thể dùng **condition_variable, semaphore, atomic wait/notify hoặc hàng đợi** phù hợp.

Mã tập trung minh họa **ordering**, không phải hướng dẫn xây mọi hệ thống producer–consumer bằng busy waiting.

## 19. Store buffering litmus test

Hai thread truy cập hai atomic ban đầu bằng 0:

~~~cpp
#include <atomic>

std::atomic<int> x{0};
std::atomic<int> y{0};

// Thread A:
x.store(1, std::memory_order_relaxed);
int r1 = y.load(std::memory_order_relaxed);

// Thread B:
y.store(1, std::memory_order_relaxed);
int r2 = x.load(std::memory_order_relaxed);
~~~

Theo mô hình với relaxed, kết quả **r1=0 và r2=0** có thể được cho phép: mỗi thread không thấy ghi của thread kia ở lần đọc ấy theo các quan hệ ordering được bảo đảm.

### 19.1. Vì sao gây ngạc nhiên?

Nếu giả định mọi lệnh của hai thread được xếp vào một **thứ tự xen kẽ duy nhất** tôn trọng thứ tự riêng từng thread, ta không thể có cả hai lần đọc đều 0 sau khi mỗi thread đã ghi 1 theo thứ tự mã nguồn của mình.

Relaxed không áp đặt thứ tự tuần tự toàn cục đủ mạnh như vậy.

### 19.2. Nếu tất cả thao tác đều seq_cst?

Trong phiên bản các store/load tương ứng đều **memory_order_seq_cst**, kết quả r1=0 và r2=0 **không được phép** trong litmus test này, vì các thao tác seq_cst có một thứ tự toàn cục nhất quán với những ràng buộc liên quan.

### 19.3. Không coi mô hình cho phép là bảo đảm sẽ xảy ra

Một kết quả **allowed** không đồng nghĩa nó xảy ra trong mọi lần chạy hay trên mọi phần cứng. Phép thử cần lặp rất nhiều lần cũng **không chứng minh** kết quả không thấy được là bị cấm về mặt mô hình.

## 20. Những sai lầm trong release/acquire

### 20.1. Chỉ đặt release mà thiếu acquire

~~~cpp
// Producer
payload = 42;
ready.store(true, std::memory_order_release);

// Consumer
if (ready.load(std::memory_order_relaxed)) {
    // Không có cặp acquire để chứng minh đọc payload thường an toàn.
}
~~~

**Release một phía không tạo đủ quan hệ công bố/nhận** cho dữ liệu non-atomic trong ví dụ.

### 20.2. Dùng acquire trên biến khác

Nếu producer release trên **readyA** nhưng consumer acquire một **readyB** không liên quan, không có lý do tự động cho rằng đã đồng bộ payload.

### 20.3. Đọc flag trước rồi đọc payload sau với các loại truy cập trộn lẫn

Bảo đảm phải xét đúng **atomic object**, **giá trị mà load đọc**, **quan hệ release sequence khi liên quan**, và những thao tác khác trên payload.

### 20.4. Dùng memory_order_consume

C++ có khái niệm **memory_order_consume** với lịch sử và mức hỗ trợ triển khai phức tạp. Trong bài nhập môn, nên tập trung vào acquire/release/seq_cst thay vì xây logic dựa trên consume.

## 21. Mutex: giữ bất biến nhiều thao tác

Một **mutex** cho phép chỉ một luồng tại một thời điểm sở hữu khóa, qua đó bảo vệ một **critical section**.

~~~cpp
#include <mutex>

int counter = 0;
std::mutex counter_mutex;

void increment() {
    std::lock_guard<std::mutex> guard(counter_mutex);
    ++counter;
}
~~~

Nếu **mọi truy cập** có thể xung đột với counter đều tuân thủ cùng mutex, việc tăng được thực hiện trong một vùng loại trừ lẫn nhau.

### 21.1. Lock giải quyết những gì?

- **Mutual exclusion:** không có hai chủ sở hữu cùng vào vùng bảo vệ bởi mutex.
- **Visibility/ordering:** lock/unlock có ngữ nghĩa đồng bộ phù hợp theo mô hình ngôn ngữ.
- **Giữ bất biến nhiều thao tác:** có thể kiểm tra rồi cập nhật trong cùng critical section.

### 21.2. Bảo vệ nhiều biến cùng một mutex

~~~cpp
#include <mutex>

int capacity = 100;
int enrolled = 0;
std::mutex enrollment_mutex;

bool enroll_one() {
    std::lock_guard<std::mutex> guard(enrollment_mutex);
    if (enrolled >= capacity) {
        return false;
    }
    ++enrolled;
    return true;
}
~~~

Mã chỉ minh họa **trong một tiến trình có các thread cùng dùng những biến này**. Trong hệ thống nhiều tiến trình/máy chủ, mutex trên một process **không bảo vệ dữ liệu database được mọi server chia sẻ**.

### 21.3. Khóa cần bao phủ toàn bộ quyết định

Nếu kiểm tra **enrolled < capacity** ở ngoài lock và chỉ khóa lúc tăng, hai luồng vẫn có thể cùng quyết định được ghi danh trên dữ liệu cũ.

## 22. Ví dụ Python: dùng Lock bảo vệ counter

~~~python
from threading import Lock, Thread

counter = 0
counter_lock = Lock()

def increment_many(times):
    global counter
    for _ in range(times):
        with counter_lock:
            counter += 1

threads = [
    Thread(target=increment_many, args=(10_000,))
    for _ in range(4)
]

for thread in threads:
    thread.start()

for thread in threads:
    thread.join()

print(counter)  # 40000
~~~

### 22.1. Vì sao with lock quan trọng?

Mỗi bước tăng nằm trong vùng được **mutual exclusion**. Việc release lock ở cuối khối giúp thread khác tiếp tục và có ngữ nghĩa đồng bộ theo thư viện/runtime.

### 22.2. Cần bảo vệ mọi đường truy cập

Nếu một thread khác đọc hoặc ghi counter không tuân thủ cùng cơ chế khi cần bảo đảm tính nhất quán, lý luận về critical section không còn đủ.

### 22.3. Lock không làm phép toán nhanh hơn

Khóa gây chi phí và có thể làm các thread phải chờ. Mục đích là **đúng trước**, sau đó mới tối ưu nếu profile cho thấy contention đáng kể.

## 23. Python và GIL: điều được bảo đảm và điều không được bảo đảm

Trong các phiên bản **CPython truyền thống**, **Global Interpreter Lock (GIL)** hạn chế việc nhiều thread cùng thực thi Python bytecode trong một interpreter tại một thời điểm theo mô hình liên quan.

Tuy nhiên, **GIL không đồng nghĩa mọi phép toán ở cấp ứng dụng là nguyên tử hoặc không có race condition**.

### 23.1. Vì sao không thể dựa vào GIL để bảo vệ quy trình?

- Một biểu thức cấp cao có thể gồm nhiều bước.
- Mã có thể gọi thư viện native, I/O hoặc hàm giải phóng GIL trong những điều kiện phù hợp.
- Thread có thể chuyển đổi giữa các điểm thực thi do runtime quy định.
- Ngữ nghĩa của các cấu trúc phức hợp và các bản dựng Python có thể khác nhau.
- Có các cấu hình/runtime **free-threaded** với đặc điểm thực thi khác.

Vì vậy, thiết kế đúng nên dùng **Lock, Queue, Condition** hoặc những cấu trúc đồng bộ có hợp đồng, thay vì dựa vào một chi tiết triển khai của một phiên bản.

### 23.2. GIL khác với lock do ứng dụng giữ

- GIL liên quan cơ chế thực thi của runtime.
- **threading.Lock** là công cụ ứng dụng sử dụng để bảo vệ **dữ liệu và bất biến cụ thể**.

Hai loại khóa phục vụ những mục đích khác nhau.

### 23.3. Tránh suy từ một ví dụ chạy đúng

Nếu phép **counter += 1** cho kết quả đúng sau hàng nghìn lần thử ở một bản CPython, điều đó không chứng minh chương trình đúng cho mọi runtime, mọi thao tác hoặc khi có callback/extension khác.

## 24. Asyncio cũng có race condition

Trong mô hình asyncio thường gặp, nhiều coroutine trên cùng event loop được luân phiên chạy. Chúng có thể tạo race ở những điểm **await** nếu cùng thay đổi trạng thái.

~~~python
import asyncio

counter = 0

async def increment_bad():
    global counter
    snapshot = counter
    await asyncio.sleep(0)  # Nhường điều khiển.
    counter = snapshot + 1

async def main():
    await asyncio.gather(increment_bad(), increment_bad())
    print(counter)  # 1 theo lịch được tạo bởi ví dụ này.

asyncio.run(main())
~~~

Hai coroutine có thể cùng đọc snapshot=0 trước khi cập nhật. Kết quả là một **lost update** dù không cần hai thread Python chạy song song trên hai lõi.

### 24.1. Khắc phục bằng asyncio.Lock

~~~python
import asyncio

counter = 0
counter_lock = asyncio.Lock()

async def increment_safe():
    global counter
    async with counter_lock:
        counter += 1

async def main_safe():
    await asyncio.gather(increment_safe(), increment_safe())
    print(counter)  # 2

asyncio.run(main_safe())
~~~

Ví dụ dùng một event loop và lock được tạo/dùng trong ngữ cảnh phù hợp. **asyncio.Lock không phải lock liên tiến trình hay lock cho tùy ý các OS thread**; cần chọn công cụ theo mô hình thực thi.

### 24.2. Đừng giữ khóa qua I/O lâu khi không cần

Một coroutine dùng **async with lock** rồi await mạng trong vùng khóa có thể chặn những coroutine khác quá lâu. Hãy giữ critical section đủ ngắn nhưng **vẫn bao trọn những thao tác cần bảo vệ**.

## 25. Thread, process và shared memory

Một tiến trình thường có **không gian địa chỉ riêng**, còn thread trong tiến trình thường chia sẻ nhiều đối tượng và vùng nhớ.

### 25.1. Process riêng không tự có chung counter

Hai Python process độc lập có thể có hai biến **counter** cùng tên nhưng không phải cùng đối tượng dữ liệu. Muốn giao tiếp, chúng cần IPC, shared memory, database hoặc một dịch vụ bên ngoài.

### 25.2. Shared memory giữa process cần đồng bộ

Nếu các tiến trình cùng truy cập một vùng được chia sẻ, những thao tác xung đột vẫn cần cơ chế atomic/lock hoặc giao thức phù hợp.

### 25.3. Một lock trong một server không bảo vệ các server khác

Giả sử hai instance của API đang chạy trên hai máy. Mỗi instance có một mutex riêng:

~~~text
Server A có mutex_A
Server B có mutex_B
Cả hai cùng cập nhật bảng enrollment trong database
~~~

Hai mutex **không phối hợp với nhau**. Bất biến dữ liệu chung phải được bảo vệ tại nơi có thẩm quyền chung, như database transaction, ràng buộc duy nhất hoặc cập nhật có điều kiện.

## 26. Condition variable: đợi điều kiện chứ không liên tục quay

**Condition variable** phối hợp một điều kiện dùng chung với một mutex. Luồng đợi thường:

1. Giữ lock và kiểm tra điều kiện.
2. Nếu chưa thỏa, gọi wait để tạm nhường lock và ngủ.
3. Khi được đánh thức, lấy lại lock và **kiểm tra điều kiện lần nữa**.
4. Chỉ tiếp tục khi điều kiện thực sự đúng.

Ví dụ Python:

~~~python
from threading import Condition, Thread

condition = Condition()
items = []

def take_one():
    with condition:
        while not items:
            condition.wait()
        return items.pop(0)

def put_one(value):
    with condition:
        items.append(value)
        condition.notify()

consumer = Thread(target=lambda: print(take_one()))
consumer.start()

put_one("job-1")
consumer.join()
~~~

### 26.1. Vì sao phải dùng while?

- Một luồng có thể được đánh thức dù điều kiện chưa thỏa.
- Nhiều consumer có thể cạnh tranh sau thông báo.
- Trạng thái có thể thay đổi trước khi luồng lấy lại lock.

**Notification không thay thế predicate**. Chỉ khi predicate còn đúng trong critical section, thao tác mới có thể tiếp tục an toàn.

### 26.2. Tránh rơi tín hiệu

Cách kiểm tra điều kiện và chờ phải tuân theo giao thức **check–wait với lock**. Nếu kiểm tra ngoài lock rồi mới bắt đầu chờ, một thông báo có thể xảy ra ở khoảng giữa và người đợi có thể ngủ dù công việc đã sẵn sàng.

### 26.3. Ưu tiên queue có sẵn khi phù hợp

Với producer–consumer thông thường trong Python thread, **queue.Queue** đã gói nhiều cơ chế đồng bộ và quản lý hàng đợi, thường đơn giản hơn việc tự xây Condition.

## 27. Compare-and-swap (CAS): cập nhật có điều kiện

**Compare-and-swap / compare-and-exchange** là một họ thao tác atomic kiểm tra giá trị hiện tại và chỉ cập nhật nếu nó bằng giá trị kỳ vọng.

Mô hình:

~~~text
Đọc giá trị expected
Nếu giá trị hiện tại == expected:
    ghi desired như một thao tác atomic
    báo thành công
Nếu khác:
    báo thất bại và cập nhật expected theo giao diện
~~~

Một ví dụ C++ đơn giản với biến đếm chỗ ghi danh trong **một tiến trình**:

~~~cpp
#include <atomic>

constexpr int capacity = 100;
std::atomic<int> enrolled{0};

bool try_enroll() {
    int current = enrolled.load(std::memory_order_relaxed);

    while (current < capacity) {
        if (enrolled.compare_exchange_weak(
                current,
                current + 1,
                std::memory_order_relaxed)) {
            return true;
        }
        // Khi thất bại, current được cập nhật theo API.
    }

    return false;
}
~~~

### 27.1. Vì sao tránh vượt sức chứa?

Nhiều thread có thể cùng nhìn **current=99**, nhưng chỉ phép CAS có giá trị kỳ vọng khớp sẽ đổi **99→100** thành công. Phép còn lại thất bại, thấy giá trị mới rồi dừng.

### 27.2. Giới hạn của ví dụ

- **capacity** là hằng số không thay đổi.
- **enrolled** là một atomic chung, không bị sửa bên ngoài hợp đồng.
- Mã chỉ giữ **bất biến số lượng** trong một process.
- Không ghi database, không kiểm tra người học trùng, không có thanh toán.
- Relaxed đủ để phối hợp giá trị counter, **không phải công bố payload khác**.

### 27.3. Vì sao compare_exchange_weak nằm trong vòng lặp?

Phiên bản **weak** có thể báo thất bại giả theo hợp đồng của C++. Lặp lại với giá trị kỳ vọng mới là mẫu thường gặp khi dùng CAS.

## 28. Vấn đề ABA khi dùng CAS

Một CAS có thể chỉ so sánh **giá trị hiện tại** với **expected**.

Giả sử một thread đọc giá trị A, bị tạm dừng. Trong thời gian đó, thread khác biến trạng thái:

~~~text
A -> B -> A
~~~

Khi thread đầu tiếp tục, CAS thấy trạng thái lại là A và có thể thành công, dù dữ liệu đã trải qua những thay đổi quan trọng.

### 28.1. Ví dụ khái niệm

Trong cấu trúc stack liên kết lock-free:

1. Thread 1 đọc con trỏ head=A.
2. Thread 2 loại A, loại B rồi đưa A quay lại.
3. Thread 1 thấy head vẫn bằng A nên CAS có thể không phát hiện cấu trúc phía sau đã thay đổi.

### 28.2. Cách xử lý có thể có

- Con trỏ gắn **version/tag counter**.
- Hazard pointers, epoch-based reclamation hoặc cơ chế an toàn vòng đời phù hợp.
- Thiết kế thuật toán giữ ownership và điều kiện tái sử dụng node chặt chẽ.
- Dùng mutex khi cấu trúc lock-free phức tạp không mang lại lợi ích cần thiết.

**CAS nguyên tử không tự giải quyết vòng đời bộ nhớ hay ABA.**

## 29. Lock-free, wait-free và “không dùng mutex”

Một thuật toán **lock-free** có một bảo đảm về tiến triển của toàn hệ thống theo định nghĩa liên quan: khi có cạnh tranh, không phải tất cả luồng đều bị kẹt vĩnh viễn chỉ vì một luồng dừng ở vùng sở hữu lock.

**Wait-free** mạnh hơn: mỗi thao tác có bảo đảm hoàn tất trong số bước hữu hạn theo định nghĩa/giả định của thuật toán.

### 29.1. Không nhầm với “không bao giờ phải chờ”

Lock-free không bảo đảm mỗi thread riêng lẻ luôn tiến triển công bằng. Một thread có thể liên tục thất bại CAS và bị **starvation** dù các thread khác tiếp tục hoàn tất thao tác.

### 29.2. Lock-free không luôn nhanh hơn

Chi phí có thể gồm:

- Nhiều lần CAS thất bại khi contention cao.
- Cache-line bouncing.
- Quản lý reclamation và ABA.
- Logic retry phức tạp.
- Độ khó kiểm thử và chứng minh tính đúng.

Một mutex đơn giản có thể phù hợp hơn với critical section ngắn và contention thấp.

## 30. Contention, false sharing và cache-line bouncing

Ngay cả khi hai thread cập nhật **hai biến khác nhau**, hiệu năng có thể giảm nếu các biến nằm trên cùng cache line được nhiều lõi ghi luân phiên.

**False sharing** là trường hợp dữ liệu về mặt logic không dùng chung nhưng lại chia sẻ **đơn vị coherence phần cứng**, gây trao đổi trạng thái cache không cần thiết.

~~~text
Cache line X:
| counter_A | counter_B | ... |

Core 1 ghi counter_A
Core 2 ghi counter_B
Dù khác biến, cùng cache line cần được phối hợp.
~~~

### 30.1. Atomic counter chung có thể là điểm nóng

Một counter được hàng chục thread cập nhật liên tục có thể khiến tất cả tranh chấp cùng một cache line.

### 30.2. Giải pháp có thể xét

- Đếm cục bộ theo thread rồi gộp định kỳ.
- Sharding counter.
- Căn chỉnh/tách bộ nhớ khi đã đo thấy false sharing.
- Giảm tần suất cập nhật trạng thái toàn cục.
- Batching các thao tác.

### 30.3. Đánh đổi về kết quả

Gộp counter theo kỳ có thể cho giá trị thống kê **không tức thời tuyệt đối**. Nếu cần đếm chính xác ngay tại một thời điểm, phải nêu rõ giao thức snapshot/đồng bộ.

Không nên đổi ngữ nghĩa chỉ để giảm contention mà không thống nhất yêu cầu.

## 31. Deadlock, starvation và thứ tự khóa

**Deadlock** có thể xảy ra khi hai hoặc nhiều luồng chờ lẫn nhau theo một vòng phụ thuộc tài nguyên.

~~~text
Thread A giữ lock_1, chờ lock_2
Thread B giữ lock_2, chờ lock_1
=> Không bên nào tiến triển.
~~~

### 31.1. Đặt thứ tự khóa thống nhất

Nếu mọi luồng luôn lấy lock_1 trước lock_2, giảm được rủi ro hình thành chu trình giữa chính hai khóa đó.

### 31.2. Giữ critical section ngắn

Tránh thực hiện I/O mạng dài hoặc thao tác không cần thiết khi giữ mutex, nếu có thể chuyển ra ngoài mà **vẫn giữ đúng bất biến**.

### 31.3. Starvation và fairness

Một luồng có thể bị trì hoãn lâu dù hệ thống vẫn có tiến triển. Mutex không tự bảo đảm mọi luồng được phục vụ theo FIFO; chính sách fairness tùy implementation.

### 31.4. Priority inversion

Một tác vụ ưu tiên cao cần lock do tác vụ ưu tiên thấp giữ, trong khi tác vụ khác chen vào, có thể tạo **priority inversion**. Hệ thống thời gian thực có thể cần các giao thức như priority inheritance phù hợp.

## 32. Volatile, atomic và memory fence không thay thế nhau

### 32.1. volatile trong C/C++

Từ khóa **volatile** trong C++ có những ý nghĩa liên quan tới truy cập được quan sát theo quy tắc ngôn ngữ, ví dụ một số trường hợp làm việc với thiết bị, nhưng **không biến thao tác thành atomic và không tạo đầy đủ đồng bộ liên luồng**.

~~~cpp
volatile int shared_counter = 0;

// Không phải giải pháp đúng cho nhiều thread cùng tăng:
void unsafe_increment() {
    ++shared_counter;
}
~~~

Dùng volatile như “thuốc chữa race” là một sai lầm phổ biến.

### 32.2. volatile trong Java

**volatile trong Java** có ngữ nghĩa theo **Java Memory Model**, gồm bảo đảm về visibility và ordering/happens-before phù hợp khi ghi–đọc một trường volatile. Điều đó **không đồng nghĩa** biểu thức tăng volatile **x++** là một thao tác read-modify-write atomic.

Vì vậy hai ngôn ngữ cùng dùng chữ **volatile** nhưng không được suy rằng hợp đồng giống nhau.

### 32.3. Memory fence

Một **fence** có thể thiết lập ràng buộc thứ tự bộ nhớ, nhưng dùng fence đúng rất dễ sai: cần xét sự tương tác với các atomic operation và đúng mô hình ngôn ngữ.

**Fence không tự tạo mutual exclusion**. Hai thread cùng ghi một biến thường không atomic mà chỉ thêm fence tùy ý vẫn có thể có data race.

### 32.4. Mức ưu tiên thiết kế

Nếu chỉ cần bảo vệ một bất biến nghiệp vụ, bắt đầu bằng **mutex hoặc cấu trúc đồng bộ thư viện**. Chỉ dùng low-level fences khi đã có mô hình, chứng minh và nhu cầu hiệu năng rõ.

## 33. Immutability, ownership và message passing

Một chiến lược giảm race là **giảm chia sẻ mutable state**.

### 33.1. Dữ liệu bất biến

Nếu một đối tượng được khởi tạo an toàn rồi không còn được sửa, nhiều luồng có thể đọc mà không cần khóa từng lần đọc trong nhiều mô hình ngôn ngữ (vẫn cần **công bố an toàn** ban đầu).

### 33.2. Ownership

Một worker sở hữu độc quyền một cấu trúc và các worker khác chỉ gửi thông điệp yêu cầu thay đổi có thể giảm nhu cầu nhiều bên cùng sửa object.

### 33.3. Message passing

~~~text
Worker A ── message ──> Worker B
                      (sở hữu trạng thái B)
~~~

Có thể triển khai qua queue, channel, actor hoặc service riêng.

Nhưng **message passing không tự làm mọi quy trình nhiều bước atomic**, và một hàng đợi có thể cần retry, idempotency hay xử lý trùng theo hợp đồng.

### 33.4. Ví dụ Python dùng Queue

~~~python
from queue import Queue
from threading import Thread

jobs = Queue()
results = []

def worker():
    while True:
        job = jobs.get()
        try:
            if job is None:
                return
            # Chỉ một worker trong ví dụ sở hữu results.
            results.append(job * 2)
        finally:
            jobs.task_done()

consumer = Thread(target=worker)
consumer.start()

for job in (1, 2, 3):
    jobs.put(job)

jobs.put(None)
jobs.join()
consumer.join()

print(results)  # [2, 4, 6]
~~~

Đây là ví dụ có **một consumer**. Nếu tăng số worker và cho tất cả cùng sửa results, cần xem lại ownership/thứ tự kết quả và hợp đồng an toàn đồng thời. Queue đã đồng bộ cơ chế đưa/lấy công việc, **không tự đồng bộ mọi object mà job xử lý**.

## 34. Safe publication và khởi tạo một lần

Một tình huống thường gặp:

1. Tạo một cấu trúc cấu hình.
2. Ghi mọi trường.
3. Công bố cấu trúc cho thread khác.
4. Từ đó cấu trúc chỉ được đọc.

### 34.1. Vì sao cần công bố an toàn?

Nếu không có quan hệ đồng bộ, một thread khác có thể không được bảo đảm quan sát việc khởi tạo đúng theo ngữ nghĩa bộ nhớ của ngôn ngữ.

### 34.2. Hai mẫu phổ biến

- **Mutex:** thread khởi tạo và công bố trạng thái khi giữ lock, thread khác lấy cùng lock trước khi dùng.
- **Release/acquire:** công bố qua một atomic flag/pointer với vòng đời dữ liệu và order đúng.

### 34.3. Once initialization

Nhiều ngôn ngữ/thư viện có cơ chế **call_once/once flag** hoặc lazy initialization an toàn đồng thời.

Trong C++:

~~~cpp
#include <mutex>

std::once_flag init_flag;

void initialize_resources();

void use_resources() {
    std::call_once(init_flag, initialize_resources);
    // Theo hợp đồng call_once, các lời gọi phù hợp đã được đồng bộ.
}
~~~

Ví dụ là bộ khung; **initialize_resources** phải được định nghĩa. Ưu tiên cơ chế thư viện được đặc tả thay vì tự cài double-checked locking bằng những biến thường không đồng bộ.

### 34.4. Công bố rồi vẫn sửa thì sao?

Safe publication của trạng thái ban đầu **không tự cho phép** các thread đọc/ghi tiếp theo mà không có giao thức đồng bộ. Nếu cấu hình hot-reload, cần thiết kế snapshot immutable, lock hoặc atomic pointer với quản lý lifetime phù hợp.

## 35. Database: tính nguyên tử ở tầng giao dịch khác CPU atomic

Giả sử nhiều máy chủ cùng xử lý ghi danh khóa học. Vấn đề nghiệp vụ là:

\[
0\le enrolled\le capacity.
\]

Một atomic counter trong process A không bảo vệ dữ liệu trong database khi process B chạy trên máy khác.

### 35.1. Mô hình sai: đọc rồi ghi độc lập

~~~text
A: SELECT enrolled, capacity -> 99/100
B: SELECT enrolled, capacity -> 99/100
A: UPDATE enrolled = 100
B: UPDATE enrolled = 100 hoặc tạo hai enrollment
~~~

Tùy mô hình dữ liệu, dữ liệu đếm có thể bị mất cập nhật hoặc số enrollment thực vượt sức chứa.

### 35.2. Cập nhật có điều kiện ở điểm có thẩm quyền

Một dạng câu lệnh PostgreSQL minh họa:

~~~sql
UPDATE courses
SET enrolled = enrolled + 1
WHERE id = $1 AND enrolled < capacity
RETURNING enrolled;
~~~

Cập nhật có điều kiện trong database có thể bảo vệ ranh giới số đếm đối với các thao tác phù hợp, dựa vào xử lý đồng thời của DBMS và transaction.

**Chỉ cập nhật một con số** chưa đủ cho toàn bộ nghiệp vụ nếu cần đồng thời tạo enrollment, ngăn trùng người học, xử lý thanh toán hoặc phát sự kiện.

### 35.3. Transaction và constraint

Một quy trình đúng có thể cần:

- Ràng buộc unique theo (course_id, student_id).
- Transaction cho cập nhật chỗ và tạo enrollment.
- Kiểm tra kết quả affected rows.
- Mức cô lập thích hợp và xử lý retry khi có xung đột.
- Idempotency key nếu client có thể gửi lại yêu cầu.

### 35.4. Atomicity của database không phải một memory_order

ACID atomicity liên quan việc **giao dịch** được thực hiện toàn bộ hoặc không, theo hợp đồng database. C++ atomicity và memory_order liên quan **thao tác bộ nhớ và quan hệ giữa thread**.

Hai tầng có ý tưởng “không bị quan sát ở trạng thái nửa chừng” nhưng **cơ chế, phạm vi và chi phí rất khác nhau**.

## 36. Hệ thống phân tán: visibility và ordering ở tầng mạng

Giữa các máy chủ, thông điệp có thể bị trễ, mất, lặp hoặc đến theo những thứ tự khác nhau do thiết kế giao thức và mạng.

### 36.1. Không có shared-memory happens-before tự động

Một thread A release atomic ở máy 1 và một thread B acquire một atomic khác ở máy 2 **không tạo đồng bộ qua mạng** theo cơ chế C++ thông thường.

Dữ liệu phân tán cần **giao thức truyền thông, thứ tự phiên bản, consensus hoặc transaction phân tán** tùy yêu cầu.

### 36.2. Linearizability và eventual consistency

- **Linearizability:** với một đối tượng/hoạt động được xét, các thao tác có thể được hiểu như xảy ra tại những điểm tức thời tôn trọng thứ tự thời gian thực theo định nghĩa.
- **Eventual consistency:** nếu không còn cập nhật và các giả định hội tụ được đáp ứng, các bản sao có thể tiến về trạng thái thống nhất về lâu dài.

Một hệ thống phân tán có thể ưu tiên những mức nhất quán khác nhau; không nên đánh đồng **atomic machine instruction** với **linearizable distributed register**.

### 36.3. Email và outbox

Gửi email sau khi commit database có thể thất bại. Có thể dùng **transactional outbox** ghi sự kiện vào cùng transaction, rồi worker gửi sau với retry và xử lý trùng/idempotency.

Tính đúng của hệ thống cần xem cả **tính nguyên tử tại database** và **độ tin cậy của việc truyền/nhận thông điệp**.

## 37. Case study: hệ thống xử lý bài nộp song song

Một nền tảng học tập nhận nhiều bài nộp và chạy nhiều worker để chấm điểm.

~~~mermaid
flowchart TD
    API["API nhận bài nộp"] --> DB["DB lưu submission"]
    DB --> Q["Hàng đợi công việc"]
    Q --> W1["Worker chấm A"]
    Q --> W2["Worker chấm B"]
    W1 --> RESULT["Ghi kết quả qua transaction"]
    W2 --> RESULT
    RESULT --> EVENT["Outbox / thông báo"]
~~~

### 37.1. Các cấp độ tính đúng

| Ranh giới | Rủi ro | Cơ chế phù hợp |
| --- | --- | --- |
| Trong một worker nhiều thread | Sửa state dùng chung gây race | Mutex/atomic/ownership |
| Trong hàng đợi | Job trùng hoặc nhận lại | Idempotency, trạng thái job |
| Trong database | Hai worker cập nhật submission cùng lúc | Transaction, version, conditional update |
| Trong mạng | Timeout không rõ tác vụ hoàn tất chưa | Retry có idempotency |
| Khi tạo báo cáo | Đọc state chưa đầy đủ | Snapshot/transaction hoặc trạng thái công bố |
| Khi phát thông báo | DB commit nhưng gửi lỗi | Outbox và worker |

### 37.2. Không dùng một “global lock” cho toàn bộ hệ thống

Một global lock trong process không phủ nhiều server. Một khóa phân tán cũng có chi phí và những vấn đề như lease hết hạn, worker chậm hoặc split-brain tùy thiết kế. Nên ưu tiên ràng buộc tại **nguồn dữ liệu có thẩm quyền**.

### 37.3. Phiên bản hóa kết quả

Nếu worker chấm lại cùng submission:

~~~text
Worker A xử lý version 1
Worker B xử lý version 2
A hoàn thành sau B
~~~

Nếu chỉ ghi kết quả mới nhất theo **thời điểm hoàn thành**, version 1 có thể ghi đè kết quả version 2. Một **conditional update theo version/epoch** giúp tránh điều này.

### 37.4. Atomic và visible ở từng tầng

- Counter atomic: không mất cập nhật **trong một vùng bộ nhớ phù hợp**.
- Lock: các thao tác cùng critical section có thứ tự và loại trừ lẫn nhau.
- DB transaction: các bản ghi được thay đổi theo ranh giới giao dịch.
- Outbox: sự kiện được ghi có thể được xử lý lại theo chính sách.

Không cơ chế nào một mình giải quyết tất cả ranh giới.

## 38. Cách thiết kế critical section đúng

Một critical section tốt nên:

1. Xác định **bất biến** cần giữ.
2. Xác định chính xác **những dữ liệu** thuộc bất biến.
3. Xác định **tất cả đường truy cập** có thể xung đột.
4. Bảo vệ toàn bộ **đọc–kiểm tra–cập nhật** liên quan.
5. Giữ lock trong phạm vi ngắn nhất **mà vẫn bảo toàn tính đúng**.
6. Xử lý ngoại lệ để lock được giải phóng.
7. Có chính sách thứ tự lock nếu cần nhiều khóa.

### 38.1. Sai: kiểm tra ngoài khóa

~~~python
# Mô hình sai nếu nhiều thread có thể cùng chạy:
if enrolled < capacity:
    with lock:
        enrolled += 1
~~~

Một luồng khác có thể thay đổi enrolled giữa bước kiểm tra và bước tăng.

### 38.2. Đúng cho trạng thái cục bộ trong process

~~~python
with lock:
    if enrolled < capacity:
        enrolled += 1
        accepted = True
    else:
        accepted = False
~~~

Đây là đoạn mã minh họa trong phạm vi có **lock, enrolled, capacity** được khai báo và mọi thao tác liên quan tuân thủ cùng lock.

### 38.3. Cần phân biệt đọc không khóa

Nếu caller đọc **enrolled** ở nơi khác để hiển thị số chỗ còn lại, phải quyết định giá trị đó cần **nhất quán mạnh tại thời điểm đọc** hay có thể là thống kê gần đúng.

Đừng cho phép một đường ghi không khóa chỉ vì “đọc thì không sao”.

## 39. Kiểm thử lỗi đồng thời

Lỗi concurrency có thể phụ thuộc lịch chạy hiếm gặp, nên không đủ chỉ chạy một testcase rồi thấy thành công.

### 39.1. Dựng lịch thực thi bằng Barrier

Ví dụ ở Mục 6 ép hai luồng đọc trước khi ghi, tạo **lost update có kiểm soát**. Công cụ đồng bộ còn có thể giúp đưa nhiều tác vụ tới cùng một thời điểm tranh chấp.

### 39.2. Stress testing

- Tăng số luồng và số vòng.
- Thay đổi số core, tải nền và cấu hình runtime.
- Lặp nhiều lần.
- Dùng dữ liệu biên.
- Bắt tất cả lỗi/ngoại lệ thay vì nuốt lỗi.

**Stress test không chứng minh không có race**, vì không thể quan sát mọi lịch thực thi có thể có.

### 39.3. ThreadSanitizer và công cụ phân tích

Với C/C++ và build/hệ điều hành phù hợp, **ThreadSanitizer** có thể phát hiện nhiều kiểu data race trong những lần chạy được quan sát. Nó không tự phát hiện mọi race condition nghiệp vụ và vẫn có giới hạn về loại đồng bộ/hệ thống.

### 39.4. Kiểm tra bất biến

Một ví dụ tốt hơn chỉ kiểm tra “không crash”:

~~~text
số lượng enrollment thực <= capacity
không có hai enrollment active trùng người học/khóa học
counter cuối == tổng số cập nhật hợp lệ
state job không quay từ COMPLETED về PROCESSING
~~~

### 39.5. Lập luận happens-before

Với low-level atomics, cần viết được:

- Ai ghi dữ liệu?
- Atomic nào công bố?
- Load nào nhận giá trị công bố?
- Quan hệ happens-before nào bảo vệ từng truy cập non-atomic?
- Vòng đời dữ liệu có kéo dài đủ lâu?
- Có luồng ghi khác gây xung đột không?

Nếu không thể trả lời, nên dùng **mẫu đồng bộ đơn giản hơn**.

## 40. Đánh đổi hiệu năng khi đồng bộ

Một chương trình dùng lock/atomic có thể đúng nhưng không đạt throughput mong muốn.

### 40.1. Chi phí có thể đến từ

- Chờ lock.
- Context switch hoặc sleep/wakeup.
- Cache-line bouncing và coherence traffic.
- CAS retry khi contention cao.
- Memory-order constraints hạn chế một số tối ưu.
- Tạo thread/task.
- Cấp phát và thu hồi dữ liệu chia sẻ.

### 40.2. Không luôn có lợi khi tăng số thread

Giả sử một công việc có phần tuần tự chiếm tỷ lệ \(s\); với p bộ xử lý lý tưởng, mô hình Amdahl cho giới hạn:

\[
S(p)=\frac{1}{s+(1-s)/p}.
\]

Với \(s=0.25,p=4\), tăng tốc lý tưởng chỉ:

\[
S(4)=\frac{1}{0.25+0.75/4}\approx2.286.
\]

Contended lock có thể làm hiệu năng thực thấp hơn nữa.

### 40.3. Batching và sharding

Nếu nhiều cập nhật thống kê có thể gộp, giảm số lần lấy lock hoặc số lần cập nhật atomic chung có thể giúp. Nhưng cần làm rõ **độ chính xác tức thời**, thời điểm snapshot và khả năng mất dữ liệu khi worker lỗi.

### 40.4. Ưu tiên đo trước khi dùng relaxed

Một phép seq_cst hay mutex có thể đủ nhanh; giảm memory order để “tối ưu” mà không đo và không chứng minh tính đúng dễ tạo lỗi nghiêm trọng khó tái hiện.

## 41. Chọn cơ chế theo loại bài toán

| Nhu cầu | Cơ chế thường phù hợp | Giới hạn cần nhớ |
| --- | --- | --- |
| Bảo vệ nhiều biến trong một process | Mutex/lock | Chỉ hiệu lực với bên cùng dùng lock |
| Counter độc lập, cập nhật thường xuyên | Atomic fetch_add | Không công bố object khác nếu order không phù hợp |
| Công bố dữ liệu một lần | Release/acquire hoặc mutex | Cần đúng cặp đồng bộ và lifetime |
| Đợi có công việc | Condition/Queue/Semaphore | Dùng predicate và tránh missed wakeup |
| Producer–consumer | Queue/channel/message passing | Payload dùng chung vẫn cần hợp đồng |
| Khởi tạo đúng một lần | once flag/call_once | Phải xét lỗi khởi tạo và vòng đời |
| Cập nhật sức chứa trong database | Transaction/conditional update/constraint | Lock trong một process là chưa đủ |
| Cập nhật từ nhiều service | Versioning/idempotency/transaction | Đồng bộ memory không đi qua mạng |
| Dữ liệu chỉ đọc ở nhiều thread | Immutable snapshot + safe publication | Công bố an toàn vẫn quan trọng |
| Kết cấu lock-free | CAS + reclamation đúng | ABA, starvation, kiểm chứng phức tạp |

**Không có một cơ chế tối ưu tuyệt đối.** Chọn mức bảo đảm tối thiểu đủ cho tính đúng, sau đó kiểm tra hiệu năng thực.

## 42. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai? | Hiểu đúng |
| --- | --- | --- |
| “Một dòng code là nguyên tử” | Có thể gồm nhiều bước | Xem hợp đồng thao tác và runtime |
| “Atomic nghĩa mọi trạng thái liên quan đều nhất quán” | Atomic chỉ trên đối tượng/thao tác được bảo vệ | Bất biến nhiều biến cần cơ chế riêng |
| “Cache coherence bảo đảm mọi thứ có thứ tự mã nguồn” | Coherence và ordering khác tầng | Dùng đúng memory model |
| “sleep đủ lâu thì sẽ thấy mọi ghi” | Không tạo quan hệ đồng bộ | Dùng acquire/release hoặc lock |
| “Relaxed nghĩa không atomic” | Relaxed vẫn atomic trên đối tượng | Chỉ giảm bảo đảm ordering |
| “Release một phía là đủ” | Cần đường đồng bộ phù hợp | Acquire phải nhận release tương ứng |
| “Seq_cst biến nhiều thao tác thành transaction” | Các thao tác vẫn là các sự kiện riêng | Cần lock/transaction khi có bất biến nhiều trường |
| “std::atomic luôn lock-free” | Phụ thuộc kiểu và nền tảng | Xem is_lock_free khi cần |
| “volatile C++ sửa race condition” | Không cung cấp đồng bộ thread đầy đủ | Dùng atomic/mutex |
| “GIL làm mọi cập nhật Python an toàn” | Không bảo vệ mọi quy trình/runtime | Dùng lock/queue theo hợp đồng |
| “Async một thread thì không race” | Có interleaving tại await | Bảo vệ shared state |
| “Lock Python trên server A bảo vệ database chung” | Server B không dùng cùng lock | Bảo vệ ở database |
| “Condition.notify nghĩa điều kiện chắc đúng” | Có thể nhiều consumer/spurious wakeup | Kiểm tra predicate trong while |
| “CAS không thể có lỗi” | Có ABA, lifetime và ordering | Thiết kế vòng đời/giao thức |
| “Lock-free luôn nhanh” | Có retry/coherence contention | Benchmark theo workload |
| “Dùng hai atomic là giao dịch hai trường” | Không có atomicity tổng hợp | Mutex hoặc cấu trúc state chung |
| “Có test pass nghĩa không có race” | Lịch lỗi có thể không xuất hiện | Stress, sanitizer, chứng minh |
| “Thêm thread luôn tăng throughput” | Có phần tuần tự và contention | Phân tích Amdahl và đo |

## 43. Bài tập thực hành

### Bài 1 — Phân biệt concurrency và parallelism

Một hệ thống một lõi xử lý luồng A rồi B luân phiên. Đây là đồng thời hay song song? Khi có hai lõi thực thi A và B cùng lúc, kết luận thay đổi thế nào?

### Bài 2 — Lost update

Hai thread cùng đọc counter=10, rồi mỗi thread cộng 1 và ghi. Giá trị cuối nào có thể xuất hiện theo lịch đọc–tính–ghi không đồng bộ? Giá trị đúng theo yêu cầu hai lần tăng là bao nhiêu?

### Bài 3 — Ba thuộc tính

Giải thích atomicity, visibility, ordering trong trường hợp producer ghi **payload=42** rồi công bố **ready=true**, consumer đợi ready rồi đọc payload.

### Bài 4 — Atomic store khác RMW

Vì sao cặp **load + store** trên một atomic counter không tự là phép tăng atomic? Nêu phép atomic phù hợp trong C++.

### Bài 5 — Relaxed

Khi nào **fetch_add(relaxed)** phù hợp? Tại sao consumer thấy số thống kê tăng không tự có quyền đọc dữ liệu non-atomic của job vừa hoàn tất?

### Bài 6 — Release/acquire

Producer ghi payload thường rồi ready.store(true, release). Consumer dùng ready.load(acquire) đọc true trước khi đọc payload. Nêu quan hệ đồng bộ bảo đảm gì và điều kiện nào không được bỏ qua.

### Bài 7 — Store buffering

Hai thread dùng atomic x/y đều bắt đầu 0; mỗi thread store 1 cho biến của mình rồi load biến kia. Theo mô hình relaxed C++, kết quả cả hai lần load bằng 0 có được phép không? Nếu tất cả thao tác là seq_cst?

### Bài 8 — Data race trong C++

Hai thread cùng tăng một biến int thường bằng ++counter mà không khóa. Đây chỉ là vấn đề “có thể mất một lần cộng” hay có vấn đề mô hình ngôn ngữ nghiêm trọng hơn?

### Bài 9 — Python Barrier

Vì sao ví dụ hai thread đều đọc snapshot trước Barrier rồi cùng ghi snapshot+1 cho counter ban đầu 0 tạo kết quả cuối 1?

### Bài 10 — GIL

Có nên dùng GIL làm lý do bỏ mọi lock trong chương trình Python nhiều thread không? Nêu ít nhất hai lý do.

### Bài 11 — Async race

Hai coroutine cùng đọc biến total=0, await sleep(0), rồi ghi total=snapshot+1. Có thể bị lost update không dù chạy trên một event loop?

### Bài 12 — Mutex và bất biến

Có 100 chỗ, enrolled=99. Hai thread cùng thử ghi danh. Vì sao kiểm tra điều kiện ngoài lock rồi chỉ khóa bước tăng vẫn có thể vượt giới hạn? Sửa ranh giới khóa.

### Bài 13 — Condition variable

Tại sao consumer phải dùng **while not queue: condition.wait()** thay vì chỉ if và vì sao việc kiểm tra phải được bảo vệ bởi cùng lock?

### Bài 14 — CAS

Hai thread cùng thấy enrolled=99, capacity=100. Nếu dùng CAS từ 99 sang 100, điều gì xảy ra cho hai thao tác cập nhật? Nêu điểm CAS chưa giải quyết trong database.

### Bài 15 — ABA

Giải thích ngắn gọn trạng thái A→B→A có thể làm CAS hiểu nhầm điều gì. Nêu một hướng xử lý.

### Bài 16 — Deadlock

Thread A giữ lock_1 rồi chờ lock_2; thread B giữ lock_2 rồi chờ lock_1. Đây là lỗi gì? Đề xuất nguyên tắc phòng tránh đơn giản.

### Bài 17 — False sharing

Hai thread cập nhật hai biến riêng nằm cùng cache line. Vì sao vẫn có thể chậm? Nêu một phương án giảm ảnh hưởng.

### Bài 18 — DB cập nhật có điều kiện

Một hệ thống có ba server API cùng cập nhật chỗ trống khóa học. Vì sao dùng mutex trong từng server không đủ? Nêu một mẫu SQL hoặc transaction thích hợp.

### Bài 19 — Hệ thống phân tán

Một worker commit kết quả chấm bài thành công nhưng gửi email thất bại. Memory fence/atomic counter có sửa được tính nhất quán này không? Đề xuất cách xử lý retry.

### Bài 20 — Kiểm thử và bảo đảm

Một chương trình nhiều thread chạy 100.000 lần không thấy sai. Có thể khẳng định không có race không? Nêu ba cách tăng độ tin cậy của kết luận.

## 44. Gợi ý lời giải

**Bài 1.** Một lõi luân phiên xử lý nhiều công việc là **concurrency**, không phải hai thao tác CPU thực thi song song trên hai lõi. Hai lõi thực sự xử lý đồng thời A/B là **parallelism**, đồng thời hệ thống vẫn có concurrency.

**Bài 2.** Khi cả hai đã đọc 10 trước khi ai ghi, mỗi bên ghi 11 nên kết quả cuối **11**, trong khi yêu cầu hai lần tăng cần **12**. Một lịch thực thi nối tiếp hợp lệ có thể cho 12; vấn đề là không có bảo vệ để bảo đảm mọi lịch đều đúng.

**Bài 3.** Atomicity nói về việc cập nhật mỗi atomic được quan sát như một thao tác không xé; visibility nói về việc consumer nhìn thấy trạng thái đã công bố; ordering bảo đảm thao tác chuẩn bị payload có quan hệ trước các đọc sau khi nhận công bố. Chỉ atomic flag mà không có order đúng chưa đủ cho payload thường.

**Bài 4.** Load và store là **hai atomic operation riêng**, thread khác có thể chen vào giữa. Dùng **fetch_add(1)** hoặc CAS loop đúng hợp đồng.

**Bài 5.** Phù hợp khi counter chỉ là thống kê độc lập và không phải tín hiệu để đọc dữ liệu khác. Relaxed không tạo đường release/acquire cho payload non-atomic.

**Bài 6.** Khi acquire load nhận giá trị do release phù hợp công bố, tạo **synchronizes-with** và quan hệ happens-before từ các ghi payload trước release tới các đọc sau acquire. Payload không được có các cập nhật xung đột khác thiếu đồng bộ và phải còn sống.

**Bài 7.** Với relaxed, kết quả **r1=0, r2=0 được phép** theo mô hình C++ trong ví dụ. Với tất cả thao tác seq_cst, cặp kết quả đó **không được phép** trong litmus test nêu.

**Bài 8.** Trong C++, truy cập int non-atomic xung đột từ nhiều thread không đồng bộ có thể tạo **data race và undefined behavior**, không chỉ một tập nhỏ kết quả đếm sai.

**Bài 9.** Barrier làm cả hai thread phải đọc snapshot=0 trước khi có thể ghi. Sau barrier, mỗi bên tính 1 rồi ghi 1, nên mất một lần tăng.

**Bài 10.** Không. GIL không làm mọi quy trình nhiều bước nguyên tử; native extension/I/O có thể thay đổi interleaving; các runtime/bản dựng Python có đặc điểm khác nhau. Dùng lock/queue hay ownership khi dữ liệu cần bảo vệ.

**Bài 11.** Có. Cả hai coroutine có thể đọc snapshot=0 trước await, sau đó cùng ghi 1. Một event loop không ngăn lỗi logic do xen kẽ ở await.

**Bài 12.** Hai thread có thể cùng thấy 99 rồi lần lượt tăng lên 100 và 101. Phải đưa **kiểm tra enrolled<capacity và bước tăng** vào cùng critical section bảo vệ bởi một lock được tất cả bên liên quan dùng.

**Bài 13.** Có thể có spurious wakeup hoặc consumer khác lấy mất công việc trước. Phải kiểm tra lại predicate sau khi được đánh thức và lấy lại lock; nếu kiểm tra ngoài lock, thông báo có thể rơi vào khoảng giữa check và wait.

**Bài 14.** Chỉ một CAS với expected=99 có thể thành công đổi 99→100; bên kia thất bại và thấy giá trị mới. Nhưng atomic CAS trong process không tự tạo enrollment ở database, ngăn trùng hay bảo vệ nhiều server độc lập.

**Bài 15.** CAS thấy lại A dù trạng thái đã bị thay đổi A→B→A, có thể bỏ sót thay đổi về cấu trúc hoặc lifetime. Có thể dùng version/tag, hazard pointers/epoch reclamation hoặc mutex.

**Bài 16.** Đây là **deadlock do vòng chờ khóa**. Dùng thứ tự lấy khóa nhất quán (ví dụ luôn lock_1 rồi lock_2), giảm phạm vi lock hoặc công cụ lấy nhiều khóa an toàn thích hợp.

**Bài 17.** Hai biến khác nhau nhưng chung cache line khiến các lõi tranh chấp trạng thái coherence. Có thể tách/cache-line-align dữ liệu sau khi đo, hoặc dùng counter cục bộ rồi gộp.

**Bài 18.** Mutex ở ba process/server không đồng bộ lẫn nhau. Dùng **transaction database**, **conditional UPDATE** có kiểm tra sức chứa, unique constraint cho enrollment và xử lý xung đột/retry.

**Bài 19.** Không. Atomic/fence trong bộ nhớ không bảo đảm việc gửi email qua mạng sau DB commit. Có thể ghi sự kiện vào **transactional outbox**, worker đọc/gửi với retry và idempotency.

**Bài 20.** Không. Lịch chạy sai có thể chưa được quan sát. Tăng độ tin cậy bằng **test ép interleaving/Barrier**, **stress nhiều cấu hình**, **ThreadSanitizer ở C/C++ khi phù hợp**, và **chứng minh quan hệ happens-before/bất biến**; ba hoặc nhiều cách có thể kết hợp.

## 45. Checklist thiết kế và rà soát

### Yêu cầu và mô hình

- [ ] Đã xác định công việc nào đồng thời, công việc nào thật sự song song?
- [ ] Có dữ liệu mutable được chia sẻ không?
- [ ] Bất biến nghiệp vụ cần giữ là gì?
- [ ] Các luồng/tiến trình/server nào có thể cập nhật cùng dữ liệu?
- [ ] Cần kết quả **đúng tuyệt đối ngay lập tức** hay thống kê gần đúng?

### Tính nguyên tử

- [ ] Các thao tác đọc–kiểm tra–ghi đã được bảo vệ trọn vẹn?
- [ ] Có nhầm atomic load + store với atomic RMW?
- [ ] Có nhiều biến cần cập nhật như một đơn vị?
- [ ] Có dùng mutex đúng cho mọi đường truy cập?
- [ ] Nếu dùng CAS, có xử lý retry, ABA và lifetime?

### Visibility và ordering

- [ ] Có biết luồng nào ghi và luồng nào đọc?
- [ ] Có quan hệ đồng bộ phù hợp giữa ghi và đọc?
- [ ] Nếu dùng release/acquire, load có nhận đúng công bố không?
- [ ] Dữ liệu non-atomic được bảo vệ khỏi mọi truy cập xung đột khác?
- [ ] Có tránh nhầm cache coherence với happens-before?
- [ ] Có tránh dựa vào sleep, volatile C++ hoặc GIL để thay đồng bộ?

### Công cụ đồng bộ

- [ ] Lock có phạm vi vừa đủ và giải phóng khi có ngoại lệ?
- [ ] Nhiều lock có thứ tự nhất quán để tránh deadlock?
- [ ] Condition dùng predicate trong vòng while?
- [ ] Đã xem xét queue/message passing hoặc immutable snapshot?
- [ ] Có đo contention và false sharing trước khi tối ưu memory order?

### Nhiều tầng hệ thống

- [ ] Có phân biệt lock trong process với transaction database?
- [ ] Có unique constraint và conditional update khi dữ liệu chung cần giữ bất biến?
- [ ] Có xử lý request retry, job trùng, version và outbox?
- [ ] Có hiểu memory fence không đồng bộ qua mạng?
- [ ] Có giới hạn số job/luồng và backpressure khi hệ thống quá tải?

### Kiểm thử

- [ ] Có test lost update và những lịch xen kẽ có chủ đích?
- [ ] Có kiểm tra bất biến cuối cùng, không chỉ “chương trình không crash”?
- [ ] Có stress/diagnostic tool phù hợp?
- [ ] Có phân biệt kết quả được mô hình **cho phép** với kết quả **bắt buộc**?
- [ ] Có ghi rõ những bảo đảm cụ thể của ngôn ngữ, runtime và DBMS đang dùng?

## 46. Tổng kết

**Nguyên tử (atomicity)** trả lời một thao tác có thể bị quan sát ở trạng thái giữa chừng hay không; **tính hiển thị (visibility)** trả lời những cập nhật nào được bảo đảm nhìn thấy ở luồng khác; **thứ tự bộ nhớ (memory ordering)** trả lời quan hệ trước–sau nào được bảo đảm giữa những thao tác. Ba thuộc tính này liên quan nhưng không thể thay thế cho nhau.

Trong chương trình nhiều luồng, lỗi **lost update** có thể xuất hiện chỉ vì một quy trình đọc–tính–ghi bị xen giữa. **Mutex** thích hợp khi phải giữ bất biến nhiều bước; **atomic read-modify-write** thích hợp cho một số trạng thái riêng lẻ; **release/acquire** có thể công bố dữ liệu an toàn theo mô hình bộ nhớ C++; còn **seq_cst** cung cấp ordering mạnh hơn nhưng không biến nhiều biến thành một giao dịch duy nhất.

Một hệ thống thực tế còn có các ranh giới khác: **GIL không thay hợp đồng đồng bộ**, coroutine có thể bị race tại await, mutex trong một server không bảo vệ database của nhiều server, và transaction database không tự bảo đảm email được gửi đúng một lần sau commit. Cần chọn công cụ đúng cho **thread, process, database và mạng**.

Câu hỏi quan trọng khi đọc một đoạn mã đồng thời là: **“Ai được phép ghi dữ liệu này, người đọc nhận được bảo đảm gì, thao tác nào là nguyên tử, thứ tự nào là bắt buộc, và bất biến nào vẫn đúng trong mọi lịch thực thi được cho phép?”** Trả lời được những câu hỏi đó là nền tảng để viết chương trình đồng thời chính xác và có thể mở rộng.


# Tái hiện tranh chấp dữ liệu, deadlock và tác động của cách đồng bộ

Một chương trình đa luồng có thể chạy đúng khi thử nghiệm đơn giản nhưng cho kết quả sai khi nhiều luồng cùng truy cập dữ liệu. Một luồng có thể ghi đè cập nhật của luồng khác; hai luồng có thể giữ khóa mà luồng kia cần và chờ nhau mãi mãi; hoặc một khóa được giữ quá lâu có thể làm hệ thống chậm dù không có lỗi dữ liệu rõ ràng.

Bài thực hành này dùng các ví dụ có thể tái hiện để quan sát ba vấn đề:

- **Tranh chấp dữ liệu (data race/race condition):** nhiều luồng cùng truy cập trạng thái dùng chung mà không có phối hợp phù hợp.
- **Deadlock:** một nhóm luồng chờ tài nguyên do chính các luồng trong nhóm đang giữ, tạo thành chu trình chờ.
- **Chi phí đồng bộ:** khóa và cơ chế phối hợp bảo vệ tính đúng đắn nhưng có thể làm giảm thông lượng, tăng độ trễ và gây tranh chấp.

Ta sẽ bắt đầu bằng một bộ đếm dùng chung, sau đó mô phỏng deadlock với hai khóa, sửa lỗi bằng mutex và thứ tự khóa thống nhất, rồi ghép các ý tưởng vào bài toán chuyển tiền giữa hai tài khoản. Cuối cùng, ta đo và phân tích tác động của các lựa chọn đồng bộ.

## 1. Môi trường và quy tắc thực hành

Ví dụ sử dụng Python 3 với module chuẩn threading. Các ví dụ tập trung vào cách phối hợp giữa luồng; chúng không yêu cầu thư viện bên ngoài.

Một số nguyên tắc khi chạy:

- Chạy từng ví dụ độc lập để kết quả của ví dụ trước không ảnh hưởng ví dụ sau.
- Dùng join() để đợi các luồng hoàn thành trước khi đọc kết quả cuối.
- Dùng Barrier hoặc Event để điều khiển thứ tự trong thí nghiệm thay vì dựa vào sleep() và hy vọng scheduler tạo đúng lịch.
- Với ví dụ deadlock, dùng timeout để thí nghiệm tự kết thúc. Nếu bỏ timeout, các luồng có thể chờ vô hạn và cần dừng tiến trình chạy thử.
- Ghi lại kết quả nhiều lần. Một kết quả đúng trong một lần chạy không chứng minh chương trình không có race condition.

Python có Global Interpreter Lock (GIL) trong các bản dựng CPython truyền thống, nhưng GIL không thay thế mutex cho tính đúng đắn của một thao tác nghiệp vụ gồm nhiều bước. Ví dụ bộ đếm bên dưới cố ý tách thao tác đọc và ghi, rồi dùng barrier để buộc cả hai luồng đọc trước khi luồng nào ghi. Cách này tái hiện lost update một cách xác định, không phụ thuộc vào việc một lệnh tăng biến tình cờ bị chia lịch như thế nào.

## 2. Phân biệt data race và race condition

Hai thuật ngữ có liên quan nhưng không hoàn toàn đồng nghĩa:

- **Data race** thường chỉ tình huống nhiều luồng truy cập cùng vị trí nhớ đồng thời, có ít nhất một thao tác ghi, và không có đồng bộ phù hợp theo mô hình bộ nhớ của ngôn ngữ hoặc nền tảng.
- **Race condition** là lỗi logic mà kết quả phụ thuộc vào thứ tự hoặc thời điểm các sự kiện đồng thời. Nó có thể xuất hiện ngay cả khi từng lần truy cập riêng lẻ là hợp lệ.

Ví dụ, hai luồng cùng tăng một biến có thể gây lost update. Một ví dụ khác là luồng A kiểm tra số dư rồi chuẩn bị trừ tiền, trong khi luồng B cũng kiểm tra cùng số dư và thực hiện một giao dịch khác. Nếu thao tác kiểm tra và cập nhật không được bảo vệ như một đơn vị nguyên tử, chương trình có thể vi phạm quy tắc nghiệp vụ.

Một thao tác đọc hoặc ghi riêng lẻ có thể là nguyên tử ở một nền tảng, nhưng chuỗi **đọc → tính toán → ghi** không tự động trở thành nguyên tử. Đồng bộ cần bảo vệ toàn bộ đoạn mã tới hạn (*critical section*) làm thay đổi bất biến dữ liệu.

## 3. Thí nghiệm 1: tái hiện lost update với bộ đếm dùng chung

Giả sử hai luồng cùng tăng counter một lần. Kết quả mong đợi là 2. Nhưng phép tăng có thể được hiểu thành ba bước:

1. Đọc giá trị hiện tại.
2. Cộng thêm 1.
3. Ghi giá trị mới.

Nếu cả hai luồng cùng đọc giá trị 0 trước khi một luồng ghi, cả hai đều tính ra 1. Sau hai lần ghi, giá trị cuối vẫn là 1.

### 3.1. Mã tái hiện có điều khiển lịch

~~~python
import threading

counter = 0
both_have_read = threading.Barrier(2)

def increment_without_lock():
    global counter

    observed = counter       # Bước 1: đọc giá trị dùng chung
    both_have_read.wait()    # Chờ đến khi cả hai luồng đều đã đọc
    counter = observed + 1   # Bước 2 và 3: tính rồi ghi

threads = [
    threading.Thread(target=increment_without_lock),
    threading.Thread(target=increment_without_lock),
]

for thread in threads:
    thread.start()

for thread in threads:
    thread.join()

print("counter =", counter)
~~~

Kết quả mong đợi của chương trình là:

~~~text
counter = 1
~~~

Trong khi đó, nếu hai lần tăng được thực hiện như hai thao tác nguyên tử nối tiếp, kết quả phải là 2.

Thí nghiệm này tái hiện một race condition kiểu lost update bằng Python. Không nên dùng nó để suy ra định nghĩa hình thức của data race trong C/C++: các ngôn ngữ có mô hình bộ nhớ riêng, và một data race trong C/C++ có thể dẫn đến hành vi không xác định.

### 3.2. Vì sao kết quả là 1?

Barrier buộc hai luồng đi qua điểm đồng bộ sau khi đã đọc counter. Trình tự có thể mô tả:

| Thời điểm | Luồng A | Luồng B | counter |
|---|---|---|---:|
| 1 | Đọc 0 | | 0 |
| 2 | Chờ tại barrier | Đọc 0 | 0 |
| 3 | Được giải phóng | Chờ tại barrier rồi được giải phóng | 0 |
| 4 | Ghi 1 | | 1 |
| 5 | | Ghi 1 | 1 |

Cả hai luồng đều dựa trên bản sao cục bộ observed = 0. Lần ghi thứ hai ghi đè kết quả của lần ghi thứ nhất. Đây là **lost update**.

Barrier chỉ điều khiển thời điểm; nó không bảo vệ biến counter khỏi cập nhật cạnh tranh. Một cơ chế đồng bộ phải bảo vệ chính đoạn đọc-tính-ghi.

## 4. Sửa lost update bằng mutex

Mutex (*mutual exclusion lock*) bảo đảm chỉ một luồng tại một thời điểm đi vào đoạn mã được bảo vệ bởi cùng mutex.

~~~python
import threading

counter = 0
counter_lock = threading.Lock()

def increment_safely():
    global counter
    with counter_lock:
        counter += 1

threads = [
    threading.Thread(target=increment_safely)
    for _ in range(2)
]

for thread in threads:
    thread.start()

for thread in threads:
    thread.join()

print("counter =", counter)
assert counter == 2
~~~

Kết quả phải là:

~~~text
counter = 2
~~~

with counter_lock bảo đảm khóa được nhả ngay cả khi khối lệnh thoát do exception. Mọi luồng đọc hoặc ghi counter theo giao thức này phải dùng cùng khóa; nếu một luồng bỏ qua khóa, bảo vệ không còn đầy đủ.

### 4.1. Chọn phạm vi critical section

Khóa cần bao phủ toàn bộ thao tác làm thay đổi bất biến. Với bộ đếm, critical section chỉ gồm một phép tăng nên ngắn. Với giao dịch tài khoản, critical section phải bao phủ cả kiểm tra điều kiện và cập nhật các số dư liên quan.

Không nên giữ khóa trong lúc:

- Chờ nhập liệu hoặc chờ người dùng.
- Thực hiện I/O mạng có thời gian không xác định.
- Gọi callback hoặc hàm bên ngoài mà không biết nó có lấy khóa khác hay không.
- Thực hiện tính toán dài không cần truy cập dữ liệu được bảo vệ.

Giữ khóa càng lâu thì các luồng khác càng phải chờ. Tuy nhiên, rút ngắn critical section bằng cách đưa thao tác cần bảo vệ ra ngoài khóa có thể làm sai tính nguyên tử. Cần xác định rõ dữ liệu nào phải nhất quán trong cùng một giao dịch.

## 5. Các lựa chọn đồng bộ khác

Mutex không phải công cụ duy nhất. Mỗi primitive phù hợp với một kiểu phối hợp:

| Cơ chế | Mục đích chính | Ví dụ |
|---|---|---|
| Mutex/Lock | Bảo vệ critical section, chỉ một luồng giữ khóa | Cập nhật bộ đếm hoặc cấu trúc dữ liệu |
| Semaphore | Giới hạn số luồng được dùng một số lượng tài nguyên hữu hạn | Tối đa 4 tác vụ dùng pool kết nối |
| Condition variable | Cho luồng ngủ đến khi một điều kiện trạng thái có thể đúng | Consumer chờ hàng đợi có dữ liệu |
| Atomic operation | Cập nhật một giá trị đơn lẻ theo thao tác nguyên tử | Tăng bộ đếm thống kê |
| Read-write lock | Cho phép nhiều reader hoặc một writer | Cấu trúc được đọc thường xuyên, ghi ít |
| Barrier | Đồng bộ nhiều luồng tại một điểm | Chỉ bắt đầu bước kế tiếp khi mọi worker hoàn tất bước hiện tại |

Condition variable thường phải được dùng cùng mutex. Luồng chờ cần kiểm tra điều kiện trong vòng lặp vì có thể thức dậy giả (*spurious wakeup*) hoặc điều kiện đã thay đổi trước khi nó lấy lại mutex:

~~~python
with condition:
    while not work_available:
        condition.wait()
    item = queue.pop()
~~~

Không nên gọi wait() rồi mặc định điều kiện đã đúng. Sau khi được đánh thức, luồng phải lấy lại mutex và kiểm tra trạng thái một lần nữa.

Atomic operation hữu ích cho cập nhật đơn giản, nhưng không tự bảo vệ một bất biến gồm nhiều biến. Nếu thao tác cần kiểm tra số dư A rồi cập nhật cả A và B, một atomic counter riêng lẻ không đủ để làm toàn bộ giao dịch nguyên tử.

## 6. Deadlock là gì?

**Deadlock** xảy ra khi một nhóm luồng hoặc tiến trình chờ nhau theo một chu trình, khiến không bên nào có thể tiếp tục.

Ví dụ:

- Luồng A đang giữ khóa L1 và chờ L2.
- Luồng B đang giữ khóa L2 và chờ L1.
- A không thể lấy L2 cho đến khi B nhả L2.
- B không thể lấy L1 cho đến khi A nhả L1.

Không luồng nào có thể đi đến đoạn mã nhả khóa. Hai luồng bị kẹt vô hạn nếu không có timeout, hủy tác vụ hoặc cơ chế phục hồi bên ngoài.

### 6.1. Bốn điều kiện Coffman

Deadlock có thể xảy ra khi đồng thời tồn tại bốn điều kiện:

1. **Mutual exclusion:** ít nhất một tài nguyên chỉ một luồng được dùng tại một thời điểm.
2. **Hold and wait:** luồng đang giữ tài nguyên vẫn tiếp tục chờ tài nguyên khác.
3. **No preemption:** tài nguyên không thể bị lấy khỏi luồng một cách cưỡng bức theo cơ chế thông thường.
4. **Circular wait:** tồn tại chu trình luồng A chờ B, B chờ C, ..., và một luồng trong chu trình lại chờ A.

Nếu thiết kế loại bỏ được ít nhất một điều kiện cần này, deadlock theo mô hình đó sẽ không xảy ra. Trong ứng dụng, cách thường dùng là áp dụng thứ tự khóa thống nhất, tránh giữ khóa khi chờ I/O hoặc dùng giao dịch có timeout và cơ chế rollback phù hợp.

## 7. Thí nghiệm 2: tạo chu trình chờ với hai khóa

Ta tạo hai khóa lock_a và lock_b. Luồng A lấy khóa A trước rồi muốn lấy khóa B. Luồng B lấy khóa B trước rồi muốn lấy khóa A.

Để thí nghiệm không treo chương trình vô hạn, mỗi luồng dùng acquire(timeout=...). Timeout cho phép luồng thoát ra và nhả khóa. Nó giúp quan sát việc cả hai luồng đều không lấy được khóa thứ hai.

~~~python
import threading

lock_a = threading.Lock()
lock_b = threading.Lock()
both_hold_first_lock = threading.Barrier(2)

def worker(name, first_lock, second_lock):
    first_lock.acquire()
    try:
        print(name, "đã lấy khóa thứ nhất")
        both_hold_first_lock.wait()

        acquired = second_lock.acquire(timeout=1.0)
        if not acquired:
            print(name, "không lấy được khóa thứ hai trước timeout")
            return

        try:
            print(name, "đã lấy cả hai khóa")
        finally:
            second_lock.release()
    finally:
        first_lock.release()

thread_a = threading.Thread(
    target=worker, args=("A", lock_a, lock_b)
)
thread_b = threading.Thread(
    target=worker, args=("B", lock_b, lock_a)
)

thread_a.start()
thread_b.start()
thread_a.join()
thread_b.join()
~~~

Barrier bảo đảm A giữ lock_a và B giữ lock_b trước khi cả hai thử lấy khóa còn lại. Mỗi luồng sau đó chờ khóa do luồng kia đang giữ. Timeout phá vỡ việc chờ vô hạn, rồi khối finally nhả khóa thứ nhất.

Đây là một **mô phỏng chu trình chờ có giới hạn thời gian**. Nếu thay hai lần acquire(timeout=1.0) bằng acquire() không giới hạn, hai luồng có thể deadlock thật và join() không trở về. Không chạy biến thể vô hạn trong tiến trình thử nghiệm mà bạn cần tiếp tục sử dụng.

### 7.1. Wait-for graph

Có thể biểu diễn chu trình bằng đồ thị chờ:

    Luồng A ── chờ khóa B ──> Luồng B
       ^                         |
       |                         |
       └──── chờ khóa A ─────────┘

Trong đồ thị chờ, cạnh A → B nghĩa là A đang đợi tài nguyên do B giữ. Chu trình trong đồ thị là dấu hiệu deadlock khi các điều kiện liên quan vẫn tồn tại và không có cơ chế phá vỡ chu trình.

## 8. Sửa deadlock bằng thứ tự khóa thống nhất

Một cách phổ biến để loại bỏ circular wait là quy định mọi luồng phải lấy các khóa theo cùng một thứ tự toàn cục.

Ví dụ, quy ước:

    lock_a luôn được lấy trước lock_b

Khi cả hai luồng đều tuân thủ thứ tự này, không thể có trường hợp A giữ A rồi chờ B trong khi B giữ B rồi chờ A.

~~~python
import threading

lock_a = threading.Lock()
lock_b = threading.Lock()

def worker(name):
    with lock_a:
        with lock_b:
            print(name, "đang dùng cả hai tài nguyên")

threads = [
    threading.Thread(target=worker, args=("A",)),
    threading.Thread(target=worker, args=("B",)),
]

for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
~~~

Hai luồng có thể phải chờ nhau, nhưng luồng lấy được lock_a sẽ có thể lấy tiếp lock_b sau khi luồng khác hoàn tất. Không có chu trình chờ do đảo thứ tự khóa.

### 8.1. Thứ tự khóa theo định danh

Trong chương trình có nhiều đối tượng và số khóa thay đổi, có thể sắp xếp khóa theo một định danh ổn định trước khi lấy:

~~~python
def acquire_in_order(*locks):
    ordered = sorted(locks, key=id)
    acquired = []
    try:
        for lock in ordered:
            lock.acquire()
            acquired.append(lock)
        return acquired
    except BaseException:
        for lock in reversed(acquired):
            lock.release()
        raise

def release_in_reverse_order(locks):
    for lock in reversed(locks):
        lock.release()
~~~

Hàm trên minh họa cách lấy khóa có dọn dẹp nếu phát sinh exception. Mã gọi phải luôn gọi release_in_reverse_order() trong khối finally sau khi hoàn tất vùng được bảo vệ. Trong mã sản phẩm, có thể bọc thao tác này bằng context manager để khó quên bước nhả khóa hơn.

Thứ tự khóa chỉ hiệu quả nếu **mọi đường đi trong chương trình** đều tuân thủ cùng quy tắc. Một hàm phụ lấy khóa ngược thứ tự có thể tái tạo deadlock.

## 9. Các cách phòng tránh và xử lý deadlock

| Cách tiếp cận | Cách thực hiện | Đánh đổi |
|---|---|---|
| Thứ tự khóa toàn cục | Lấy khóa theo thứ tự định danh cố định | Dễ kiểm tra nhưng cần thiết kế thứ tự cho mọi tài nguyên |
| Giảm số khóa cùng lúc | Tách thao tác, tránh lồng khóa khi có thể | Có thể cần thiết kế lại dữ liệu hoặc giao dịch |
| Không giữ khóa khi chờ I/O | Sao chép dữ liệu cần thiết rồi nhả khóa trước khi chờ | Cần bảo đảm dữ liệu vẫn hợp lệ sau khi lấy lại |
| Timeout khi lấy khóa | Nếu không lấy được, nhả các khóa đang giữ và thử lại hoặc báo lỗi | Có thể tăng độ trễ; cần tránh retry đồng loạt |
| Try-lock và rollback | Chỉ tiếp tục khi lấy được toàn bộ khóa; nếu thiếu thì nhả các khóa đã lấy | Logic rollback phức tạp hơn |
| Phát hiện chu trình | Theo dõi wait-for graph hoặc lock ownership | Tốn tài nguyên và cần xử lý phục hồi |

Timeout không tự sửa mọi deadlock. Nếu luồng chỉ báo lỗi nhưng vẫn giữ các khóa khác, chu trình có thể còn nguyên. Khi một lần lấy khóa thất bại, cần nhả toàn bộ khóa đã lấy theo đúng thứ tự và đưa trạng thái nghiệp vụ về trạng thái nhất quán.

## 10. Thí nghiệm 3: chuyển tiền giữa hai tài khoản

Xét hai tài khoản A và B. Mỗi tài khoản có số dư và một khóa bảo vệ. Hai giao dịch có thể chạy đồng thời:

- T1 chuyển tiền từ A sang B.
- T2 chuyển tiền từ B sang A.

Một giao dịch phải giữ bất biến:

    Tổng số dư sau giao dịch = Tổng số dư trước giao dịch

đồng thời không cho phép số dư âm nếu nghiệp vụ không hỗ trợ thấu chi.

### 10.1. Phiên bản sai: cập nhật không có khóa

Nếu hai giao dịch cùng đọc số dư, kiểm tra điều kiện rồi ghi lại mà không đồng bộ, cả hai có thể dựa trên trạng thái cũ. Kết quả có thể mất cập nhật hoặc vi phạm bất biến.

Mã giả:

~~~text
transfer(source, destination, amount):
    if source.balance >= amount:
        source.balance = source.balance - amount
        destination.balance = destination.balance + amount
~~~

Vấn đề không chỉ nằm ở hai phép gán. Cả bước kiểm tra số dư và hai cập nhật phải được xem như một thao tác nguyên tử đối với các giao dịch cạnh tranh.

### 10.2. Phiên bản dễ deadlock: khóa theo thứ tự tham số

Một cách sửa chưa đầy đủ là khóa tài khoản nguồn trước rồi tài khoản đích:

~~~text
transfer(source, destination, amount):
    lock(source)
    lock(destination)
    kiểm tra và cập nhật
    unlock(destination)
    unlock(source)
~~~

Nếu T1 chuyển A → B và T2 chuyển B → A, T1 có thể giữ khóa A chờ B trong khi T2 giữ khóa B chờ A. Đây là chu trình chờ ở thí nghiệm trước.

### 10.3. Phiên bản an toàn hơn: kiểm tra và cập nhật dưới thứ tự khóa thống nhất

Mỗi tài khoản có một định danh duy nhất. Mọi giao dịch lấy hai khóa theo thứ tự định danh, bất kể tài khoản nào là nguồn hay đích.

~~~python
from dataclasses import dataclass, field
import threading

@dataclass
class Account:
    account_id: str
    balance: int
    lock: threading.Lock = field(default_factory=threading.Lock)

def transfer(source, destination, amount):
    if amount <= 0:
        raise ValueError("amount phải lớn hơn 0")
    if source is destination:
        return True

    first, second = sorted(
        (source, destination),
        key=lambda account: account.account_id
    )

    with first.lock:
        with second.lock:
            if source.balance < amount:
                return False

            source.balance -= amount
            destination.balance += amount
            return True
~~~

Với cùng một cặp tài khoản, mọi giao dịch đều lấy khóa theo cùng thứ tự. Phần kiểm tra số dư và cập nhật cả hai tài khoản nằm trong cùng vùng được bảo vệ.

Các điều kiện bổ sung của ví dụ:

- account_id phải duy nhất và không thay đổi trong vòng đời tài khoản.
- Mọi thao tác đọc/ghi số dư có thể ảnh hưởng đến bất biến phải tuân thủ cùng giao thức khóa.
- Khi cần đọc đồng thời hai số dư để kiểm tra tổng, cũng cần lấy cả hai khóa theo cùng thứ tự.
- Ví dụ dùng số nguyên để tránh sai số biểu diễn số thực; hệ thống tiền thật cần quy tắc đơn vị tiền và lưu trữ giao dịch phù hợp.
- Mã minh họa xử lý đồng bộ trong bộ nhớ của một tiến trình; hệ thống ngân hàng thực cần giao dịch bền vững, ghi log, xử lý lỗi tiến trình và bảo đảm nhất quán ở tầng lưu trữ.

## 11. Kiểm tra bất biến sau khi chạy nhiều giao dịch

Sau khi chạy các giao dịch song song, không nên chỉ nhìn một số dư. Hãy kiểm tra các bất biến:

- Tổng số dư không thay đổi nếu không có nạp/rút từ bên ngoài.
- Không tài khoản nào có số dư âm nếu chính sách cấm âm.
- Mỗi giao dịch thành công làm giảm nguồn đúng số tiền và tăng đích cùng số tiền.
- Không có giao dịch nào được áp dụng một phần.

Ví dụ kiểm tra sau khi mọi luồng hoàn tất:

~~~python
first, second = sorted(
    (account_a, account_b),
    key=lambda account: account.account_id
)

# Chụp initial_total trước khi khởi chạy các worker, cũng dưới cùng thứ tự khóa.
with first.lock:
    with second.lock:
        initial_total = account_a.balance + account_b.balance

# Khởi chạy worker, đợi tất cả hoàn tất bằng join(), rồi kiểm tra:
with first.lock:
    with second.lock:
        final_total = account_a.balance + account_b.balance
        assert final_total == initial_total
        assert account_a.balance >= 0
        assert account_b.balance >= 0
~~~

Đoạn kiểm tra giả định không có giao dịch nạp/rút độc lập trong lúc chạy. Việc chụp initial_total và đọc final_total dùng cùng thứ tự khóa với transfer để không tạo ra một đường khóa ngược. Nếu có giao dịch nạp/rút độc lập, cần đưa chúng vào cùng mô hình đồng bộ hoặc điều chỉnh bất biến kiểm tra.

## 12. Tác động hiệu năng của đồng bộ

Đồng bộ bảo vệ tính đúng đắn nhưng có chi phí. Khi một luồng giữ mutex, các luồng khác muốn vào critical section phải chờ. Khi nhiều luồng cùng tranh một khóa, hệ thống có thể mất thời gian cho:

- Chuyển ngữ cảnh giữa luồng đang chạy và luồng chờ.
- Đánh thức luồng sau khi khóa được nhả.
- Tranh chấp cache line chứa trạng thái khóa.
- Thời gian chờ trong hàng đợi khóa.
- Chi phí quản lý và kiểm tra trạng thái đồng bộ.

Một khóa toàn cục quanh mọi thao tác có thể làm chương trình gần như tuần tự hóa dù máy có nhiều lõi. Ngược lại, chia quá nhiều khóa nhỏ làm tăng độ phức tạp, chi phí quản lý và nguy cơ deadlock.

### 12.1. Coarse-grained và fine-grained locking

| Thiết kế | Đặc điểm | Ưu điểm | Hạn chế |
|---|---|---|---|
| Coarse-grained lock | Một khóa bảo vệ vùng dữ liệu lớn | Đơn giản, ít khóa lồng nhau | Nhiều thao tác độc lập phải chờ nhau |
| Fine-grained locks | Nhiều khóa bảo vệ các đối tượng hoặc vùng nhỏ | Tăng khả năng chạy song song | Khó thiết kế thứ tự khóa và kiểm tra bất biến |

Ví dụ, một bảng dữ liệu dùng một mutex duy nhất dễ triển khai. Nếu bảng có nhiều bucket độc lập, có thể dùng khóa theo bucket để hai luồng cập nhật hai bucket khác nhau cùng lúc. Tuy nhiên, thao tác chuyển một phần tử từ bucket này sang bucket khác phải lấy cả hai khóa theo thứ tự thống nhất.

### 12.2. Amdahl và giới hạn tăng tốc

Nếu một phần công việc bắt buộc phải tuần tự hóa, thêm lõi không thể tăng tốc vô hạn. Theo định luật Amdahl, nếu tỷ lệ công việc không thể song song hóa là f và có N lõi, mức tăng tốc lý tưởng bị giới hạn bởi:

\[
S(N) \leq \frac{1}{f + \frac{1-f}{N}}
\]

Khóa có thể làm tăng phần công việc phải tuần tự hóa. Khi số luồng tăng, thời gian chờ khóa có thể tăng nhanh hơn lợi ích từ số lõi mới.

## 13. Đo tác động đồng bộ như thế nào?

Một phép đo hữu ích nên so sánh các thiết kế trên cùng dữ liệu, cùng số lượng công việc và điều kiện chạy gần tương đương.

### Chỉ số nên quan sát

- **Throughput:** số thao tác hoàn tất mỗi giây.
- **Latency:** thời gian hoàn tất một thao tác; nên xem p50, p95 và p99 thay vì chỉ trung bình.
- **Lock wait time:** tổng thời gian hoặc phân bố thời gian chờ khóa.
- **CPU utilization:** mức sử dụng CPU.
- **Context switches:** số lần chuyển ngữ cảnh.
- **Error/invariant violations:** số lỗi dữ liệu hoặc giao dịch thất bại.

### Quy trình đo

1. Chọn workload đại diện, chẳng hạn 100.000 lần cập nhật bộ đếm hoặc giao dịch trên một tập tài khoản.
2. Chạy một luồng để lấy mốc cơ sở.
3. Chạy nhiều luồng với một khóa toàn cục.
4. Chạy nhiều luồng với khóa theo đối tượng hoặc bucket nếu bất biến cho phép.
5. Lặp lại mỗi cấu hình nhiều lần, có giai đoạn warm-up và ghi nhận phân vị độ trễ.
6. Kiểm tra bất biến sau mỗi lượt chạy; không chấp nhận benchmark nhanh hơn nếu dữ liệu sai.
7. Tăng số luồng dần dần để tìm điểm mà throughput không tăng hoặc bắt đầu giảm.

Không so sánh hai lần chạy có workload khác nhau hoặc chỉ lấy một kết quả đơn lẻ. Với Python trên CPython có GIL, workload tính toán CPU-bound có thể không tận dụng nhiều lõi bằng chương trình native; khi đo hiệu năng đa lõi thực, cần xét ngôn ngữ, runtime và cấu hình thực thi.

### Bảng ghi kết quả mẫu

| Số luồng | Kiểu đồng bộ | Throughput (ops/s) | p95 latency | Lock wait | Kiểm tra dữ liệu |
|---:|---|---:|---:|---:|---|
| 1 | Không tranh chấp | Ghi số đo | Ghi số đo | Không đáng kể | PASS/FAIL |
| 2 | Một mutex toàn cục | Ghi số đo | Ghi số đo | Ghi số đo | PASS/FAIL |
| 4 | Một mutex toàn cục | Ghi số đo | Ghi số đo | Ghi số đo | PASS/FAIL |
| 8 | Một mutex toàn cục | Ghi số đo | Ghi số đo | Ghi số đo | PASS/FAIL |
| 8 | Khóa theo đối tượng | Ghi số đo | Ghi số đo | Ghi số đo | PASS/FAIL |

Đây là mẫu bảng để điền số đo thực tế, không phải kết quả benchmark đã chạy. Mục tiêu là quan sát mối quan hệ giữa mức song song, thời gian chờ và tính đúng đắn.

## 14. Các vấn đề liên quan: starvation, livelock và priority inversion

Không phải mọi tình huống luồng không tiến triển đều là deadlock.

- **Starvation:** một luồng liên tục không được cấp tài nguyên hoặc không có cơ hội chạy vì các luồng khác luôn được ưu tiên.
- **Livelock:** các luồng vẫn hoạt động và phản ứng với nhau nhưng liên tục thay đổi trạng thái mà không hoàn thành công việc. Ví dụ hai luồng cùng nhường khóa, thử lại và nhường tiếp theo một mẫu lặp.
- **Priority inversion:** luồng ưu tiên cao phải chờ khóa do luồng ưu tiên thấp giữ, trong khi luồng ưu tiên trung bình có thể chiếm CPU khiến luồng ưu tiên thấp không chạy đủ nhanh để nhả khóa.

Một số cách giảm rủi ro:

- Dùng chính sách khóa hoặc hàng đợi phù hợp nếu cần công bằng.
- Thêm backoff ngẫu nhiên hoặc quy tắc phân xử để tránh livelock.
- Giữ critical section ngắn và tránh I/O khi đang giữ khóa.
- Dùng priority inheritance hoặc priority ceiling nếu hệ điều hành và mutex hỗ trợ, đặc biệt trong hệ thống thời gian thực.
- Giám sát thời gian chờ khóa và các luồng không tiến triển.

Không phải mutex nào cũng bảo đảm FIFO hoặc công bằng tuyệt đối. Cần kiểm tra hợp đồng của primitive và hệ điều hành đang dùng.

## 15. Chẩn đoán khi chương trình bị treo

Khi ứng dụng không phản hồi, cần xác định luồng đang chạy, luồng đang chờ khóa và luồng nào sở hữu khóa.

Quy trình phân tích:

1. Thu thập thread dump hoặc stack trace của tất cả luồng.
2. Tìm các luồng đang chờ mutex, condition variable, semaphore hoặc I/O.
3. Xác định chủ sở hữu của từng khóa nếu công cụ hỗ trợ.
4. Vẽ wait-for graph để tìm chu trình chờ.
5. Kiểm tra thứ tự lấy khóa ở mọi đường gọi có liên quan.
6. Xác định có luồng nào giữ khóa trong khi chờ I/O hoặc gọi callback hay không.
7. Sau khi sửa, chạy lại workload cạnh tranh và kiểm tra cả bất biến lẫn độ trễ.

Thread dump tại một thời điểm có thể chưa đủ để kết luận. Nếu trạng thái thay đổi nhanh, cần nhiều snapshot hoặc trace sự kiện khóa để tái dựng chuỗi xảy ra.

## 16. Bài thực hành tích hợp

Thực hiện các bước sau trên cùng một chương trình quản lý tài khoản hoặc kho hàng:

### Phần A — Tạo race condition

1. Tạo một biến tồn kho ban đầu bằng 100.
2. Khởi chạy hai worker cùng đọc tồn kho, chờ tại barrier rồi ghi số lượng mới dựa trên giá trị đã đọc.
3. Cho cả hai worker cùng trừ 10.
4. So sánh kết quả cuối với kết quả mong đợi 80.
5. Giải thích vì sao hai lần cập nhật có thể chỉ được ghi nhận một lần.

### Phần B — Thêm mutex

1. Bảo vệ thao tác đọc, kiểm tra tồn kho và cập nhật bằng một mutex.
2. Chạy lại nhiều lần với số worker tăng dần.
3. Kiểm tra tồn kho không âm và tổng số lượng xuất kho đúng với số giao dịch thành công.
4. Giải thích vì sao khóa phải bao phủ cả kiểm tra lẫn cập nhật.

### Phần C — Tạo deadlock

1. Tạo hai tài nguyên R1 và R2, mỗi tài nguyên có một khóa.
2. Worker A lấy R1 rồi yêu cầu R2.
3. Worker B lấy R2 rồi yêu cầu R1.
4. Dùng barrier để hai worker cùng giữ khóa thứ nhất trước khi yêu cầu khóa thứ hai.
5. Dùng timeout để quan sát việc chờ và bảo đảm thí nghiệm kết thúc.
6. Vẽ wait-for graph và chỉ ra điều kiện circular wait.

### Phần D — Sửa và so sánh

1. Thống nhất thứ tự lấy khóa R1 trước R2.
2. Chạy lại cùng workload.
3. Ghi throughput, p95 latency và thời gian chờ khóa.
4. So sánh với phương án một khóa toàn cục và phương án khóa riêng từng tài nguyên.
5. Kiểm tra lại mọi bất biến sau mỗi lượt chạy.

### Kết quả cần nộp

- Mã nguồn của phiên bản có race và phiên bản đã sửa.
- Mã hoặc mô tả thí nghiệm deadlock có timeout.
- Wait-for graph của tình huống deadlock.
- Bảng số đo cho các cấu hình đồng bộ.
- Giải thích lựa chọn khóa và những bất biến được bảo vệ.

## 17. Những nhầm lẫn thường gặp

- **GIL không thay thế đồng bộ nghiệp vụ.** Một chuỗi đọc-tính-ghi vẫn cần được bảo vệ nếu nhiều luồng có thể xen kẽ.
- **Một lần chạy đúng không chứng minh không có race.** Lỗi phụ thuộc lịch thực thi và có thể chỉ xuất hiện dưới tải hoặc trên nền tảng khác.
- **Barrier không phải mutex.** Barrier đồng bộ thời điểm các luồng gặp nhau; nó không tự bảo vệ dữ liệu sau điểm đồng bộ.
- **Khóa chỉ bảo vệ những luồng cùng tuân thủ giao thức khóa.** Một luồng truy cập không khóa có thể phá vỡ bảo đảm.
- **Timeout không tự giải quyết deadlock nếu không nhả các khóa đang giữ.** Phục hồi phải đưa tài nguyên và trạng thái nghiệp vụ về trạng thái nhất quán.
- **Thêm nhiều khóa nhỏ không luôn nhanh hơn.** Nó có thể tăng song song nhưng cũng tăng chi phí và nguy cơ deadlock.
- **Atomic counter không thay thế giao dịch nhiều biến.** Bất biến liên quan nhiều đối tượng cần cơ chế đồng bộ ở đúng phạm vi.
- **Throughput cao không đủ để kết luận thiết kế tốt.** Cần kiểm tra độ trễ, lỗi dữ liệu, starvation và khả năng phục hồi.

## 18. Tự kiểm tra

1. Vì sao thao tác tăng counter có thể được phân tích thành đọc, tính toán và ghi?
2. Barrier trong thí nghiệm lost update bảo đảm điều gì và không bảo đảm điều gì?
3. Mutex sửa lost update bằng cách nào?
4. Phân biệt data race và race condition.
5. Bốn điều kiện Coffman của deadlock là gì?
6. Vì sao hai luồng lấy hai khóa theo thứ tự ngược nhau có thể tạo circular wait?
7. Thứ tự khóa thống nhất loại bỏ điều kiện nào của deadlock?
8. Vì sao giao dịch chuyển tiền cần bảo vệ cả bước kiểm tra số dư và cập nhật hai tài khoản?
9. Khi nào semaphore, condition variable hoặc atomic operation phù hợp hơn mutex?
10. Coarse-grained và fine-grained locking đánh đổi điều gì?
11. Vì sao phải đo p95/p99 latency và lock wait bên cạnh throughput?
12. Starvation, livelock và priority inversion khác deadlock như thế nào?

Khi hoàn thành bài thực hành, người học có thể chủ động tạo và giải thích lost update, nhận diện chu trình chờ, sửa lỗi bằng mutex và thứ tự khóa thống nhất, kiểm tra bất biến của giao dịch nhiều tài nguyên và đánh giá chi phí đồng bộ bằng số liệu thay vì chỉ dựa vào cảm giác.

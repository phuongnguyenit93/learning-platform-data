# Vì sao từng phép toán an toàn chưa đủ cho một chuỗi kiểm tra–cập nhật

Một cấu trúc dữ liệu có thể bảo đảm từng thao tác riêng lẻ như đọc, ghi, thêm hoặc xóa đều an toàn khi nhiều luồng cùng truy cập. Nhưng nếu chương trình thực hiện một **chuỗi kiểm tra–cập nhật** gồm nhiều thao tác, trạng thái có thể thay đổi giữa lúc kiểm tra và lúc cập nhật. Hai luồng có thể cùng đọc một điều kiện đúng, rồi cả hai cùng hành động dựa trên kết quả đã lỗi thời. Kết quả là mất cập nhật, tạo dữ liệu trùng, vượt giới hạn hoặc phá vỡ bất biến của cấu trúc.

Ví dụ, một kho hàng có số lượng 1. Hai yêu cầu cùng kiểm tra rằng số lượng lớn hơn 0. Mỗi lần đọc và ghi số lượng đều được bảo vệ an toàn, nhưng nếu cả hai yêu cầu cùng đọc giá trị 1 trước khi một yêu cầu ghi lại, cả hai đều có thể bán một sản phẩm. Không thao tác đơn lẻ nào bị xé đôi, nhưng quy tắc nghiệp vụ “không bán quá số hàng còn lại” đã bị vi phạm.

Bài thuộc chương **Truy cập đồng thời** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời phân tích bất biến, thao tác và độ phức tạp thời gian/bộ nhớ. Bài này giải thích race condition, check-then-act, TOCTOU, lost update, tính nguyên tử của thao tác ghép, linearizability, khóa, compare-and-swap và transaction. Mục tiêu là xác định đúng ranh giới cần đồng bộ: toàn bộ chuỗi thao tác phải bảo vệ bất biến chung, không chỉ từng lệnh riêng lẻ.

## 1. Thao tác an toàn và chuỗi thao tác an toàn là hai bảo đảm khác nhau

Giả sử một map hỗ trợ các thao tác riêng lẻ:
- get(key) đọc giá trị mà không làm hỏng cấu trúc nội bộ.
- put(key, value) cập nhật một entry mà không làm hỏng bucket hoặc bảng băm.
- remove(key) xóa một entry và giữ các liên kết nội bộ hợp lệ.

Điều đó chỉ nói mỗi thao tác riêng lẻ có thể chạy an toàn khi có truy cập đồng thời. Nó không tự tạo ra một giao dịch bao trọn nhiều thao tác.

Xét đoạn logic:

~~~python
if key not in shared_map:
    shared_map[key] = create_value()
~~~

Hai lệnh kiểm tra và ghi có thể được thực thi bởi hai luồng khác nhau. Dù phép kiểm tra membership và phép ghi đều được triển khai an toàn, cả hai luồng vẫn có thể cùng thấy key chưa tồn tại rồi cùng tạo giá trị.

Một API an toàn cho từng thao tác không mặc nhiên cung cấp API nguyên tử cho cả chuỗi. Cần hỏi: điều kiện được kiểm tra có còn đúng tại thời điểm cập nhật không, và các thao tác có được thực hiện như một đơn vị không thể chen ngang hay không?

## 2. Interleaving: cách hai luồng chen các bước vào nhau

Một interleaving là thứ tự xen kẽ các bước của nhiều luồng. Mỗi luồng có thể đúng khi chạy riêng, nhưng thứ tự xen kẽ có thể tạo kết quả không mong muốn.

Ví dụ biến counter ban đầu bằng 10, hai luồng cùng tăng một đơn vị:

~~~text
Luồng A                 Luồng B
-------                 -------
đọc counter = 10
                        đọc counter = 10
tính 10 + 1 = 11
                        tính 10 + 1 = 11
ghi counter = 11
                        ghi counter = 11

Kết quả cuối: 11
Kết quả mong đợi: 12
~~~

Mỗi lần đọc và ghi có thể là thao tác nguyên vẹn, nhưng chuỗi read-modify-write không nguyên tử. Cập nhật của A bị ghi đè bởi B; đây là **lost update**.

Nếu hai luồng chạy tuần tự, kết quả là 12. Vấn đề xuất hiện vì lịch thực thi đồng thời cho phép cả hai đọc cùng một phiên bản cũ.

## 3. Check-then-act và TOCTOU

Mẫu **check-then-act** gồm hai pha:
1. Kiểm tra một điều kiện.
2. Thực hiện hành động dựa trên kết quả kiểm tra.

TOCTOU là viết tắt của **Time Of Check To Time Of Use**: trạng thái có thể thay đổi giữa thời điểm kiểm tra và thời điểm sử dụng kết quả kiểm tra.

Ví dụ:
- Kiểm tra file tồn tại, sau đó mở file.
- Kiểm tra tài khoản còn số dư, sau đó trừ tiền.
- Kiểm tra hàng còn trong kho, sau đó giảm tồn kho.
- Kiểm tra khóa chưa có trong map, sau đó chèn khóa.
- Kiểm tra queue không rỗng, sau đó lấy phần tử.
- Kiểm tra node chưa bị xóa, sau đó cập nhật node.

Khoảng thời gian giữa check và act càng lớn, cơ hội bị luồng khác thay đổi trạng thái càng rõ. Nhưng ngay cả khi hai lệnh nằm sát nhau, scheduler hoặc một lời gọi có thể nhường CPU khiến race vẫn xảy ra.

## 4. Ví dụ: kiểm tra tồn kho rồi giảm số lượng

Giả sử stock = 1 và hai yêu cầu A, B cùng mua một đơn vị. Logic không đồng bộ:

~~~python
def purchase(inventory, item_id):
    if inventory[item_id] > 0:
        inventory[item_id] -= 1
        return True
    return False
~~~

Một lịch thực thi có thể là:

~~~text
A: đọc stock = 1, điều kiện đúng
B: đọc stock = 1, điều kiện đúng
A: ghi stock = 0, trả về thành công
B: ghi stock = 0, trả về thành công

Hai đơn thành công, nhưng chỉ có một đơn vị hàng.
~~~

Giá trị cuối bằng 0 trông có vẻ hợp lệ. Chỉ nhìn trạng thái cuối có thể không phát hiện lỗi; phải kiểm tra cả số lần hành động thành công và bất biến nghiệp vụ.

Bất biến cần giữ là:

\[
0\le stock\le capacity
\]

và tổng số lần bán thành công không được vượt lượng hàng ban đầu cộng lượng nhập thêm. Cả kiểm tra stock > 0 và thao tác giảm stock phải nằm trong cùng một vùng nguyên tử.

## 5. Bất biến liên quan đến nhiều thao tác

Một bất biến là điều kiện phải đúng trước và sau mỗi thao tác logic được công bố cho bên ngoài. Trong hệ thống đồng thời, bất biến thường liên quan nhiều biến hoặc nhiều node.

Ví dụ:
- Số dư tài khoản không được âm.
- Kích thước queue bằng số node có thể lấy ra.
- Một ID chỉ xuất hiện một lần trong index.
- Tổng số ghế đã đặt không vượt sức chứa.
- Với map phụ, mỗi entry trong forward map phải có entry tương ứng trong reverse map.
- Trong heap, mỗi node cha phải thỏa quan hệ thứ tự với node con.

Nếu cập nhật nhiều trường mà luồng khác có thể quan sát trạng thái ở giữa, luồng đó có thể nhìn thấy trạng thái tạm thời vi phạm invariant. Vì vậy, critical section cần bao trọn tất cả đọc/ghi liên quan đến invariant, không chỉ lệnh cuối cùng.

## 6. Atomicity: biến chuỗi thành một đơn vị không thể chen ngang

Một thao tác ghép là **atomic** khi các luồng khác không thể quan sát hoặc chen vào trạng thái dở dang của nó. Với check-then-act, cần một cơ chế khiến check và act cùng thuộc một đơn vị nguyên tử.

~~~text
Không đồng bộ:
check ---- luồng khác có thể chen ---- act

Đồng bộ đúng:
+------------------------------------+
| lock                               |
|   check                            |
|   act                              |
+------------------------------------+
unlock
~~~

Atomicity không có nghĩa CPU chỉ chạy một lệnh máy. Nó là bảo đảm ở mức trừu tượng: thao tác được quan sát như thể xảy ra trọn vẹn tại một thời điểm giữa lúc bắt đầu và kết thúc.

Có thể đạt atomicity bằng mutex/lock, transaction, compare-and-swap hoặc một API cấu trúc dữ liệu cung cấp thao tác ghép nguyên tử.

## 7. Linearizability: mỗi thao tác đồng thời có một điểm hiệu lực

**Linearizability** là điều kiện mạnh cho concurrent object. Mỗi thao tác được xem như có một **linearization point** nằm giữa thời điểm gọi và thời điểm trả về. Tất cả thao tác phải tương đương với một thứ tự tuần tự tôn trọng quan hệ thời gian thực: nếu thao tác A hoàn tất trước khi B bắt đầu, A phải đứng trước B trong thứ tự đó.

Ví dụ một queue linearizable:
- enqueue(x) có một điểm mà x được xem là đã vào queue.
- dequeue() có một điểm mà phần tử đầu được lấy ra.
- Mọi luồng quan sát được một lịch tương đương với một thứ tự FIFO tuần tự hợp lệ.

Linearizability của từng phương thức enqueue/dequeue không tự làm cho chuỗi kiểm tra queue không rỗng rồi lấy phần tử trở thành nguyên tử. Luồng khác có thể lấy phần tử sau khi phép kiểm tra trả false nhưng trước khi dequeue chạy. Nếu API có try_dequeue() vừa kiểm tra vừa lấy, đó là thao tác ghép cần dùng.

## 8. Vì sao thread-safe method không tự ghép thành transaction?

Giả sử một concurrent map bảo đảm get và put riêng lẻ đều thread-safe. Đoạn sau vẫn có race:

~~~python
current = concurrent_map.get(key)
if current is None:
    concurrent_map.put(key, build_value())
~~~

Một luồng khác có thể put key sau get nhưng trước put của luồng hiện tại. Kết quả có thể là tạo trùng đối tượng, ghi đè giá trị hoặc chạy side effect hai lần.

Để giải quyết, cấu trúc dữ liệu cần API có ngữ nghĩa rõ ràng như:
- put_if_absent(key, value).
- compute_if_absent(key, factory).
- compare_and_set(key, expected, replacement).
- update(key, atomic_function).

Các API này đóng gói điều kiện và cập nhật thành một thao tác đồng bộ. Cần đọc hợp đồng của API: factory có thể được gọi nhiều lần hay chỉ một lần, side effect có được phép hay không, và thao tác có linearizable hay chỉ eventual consistency.

## 9. Mutex và critical section

Mutex cho phép một luồng tại một thời điểm sở hữu khóa. Mọi luồng muốn truy cập vùng dữ liệu được bảo vệ phải lấy cùng mutex.

Quy trình:
1. Acquire lock.
2. Đọc các trường cần kiểm tra.
3. Kiểm tra invariant và điều kiện nghiệp vụ.
4. Cập nhật tất cả trường liên quan.
5. Release lock.

~~~python
from threading import Lock


class Inventory:
    def __init__(self, initial_stock):
        self._stock = initial_stock
        self._lock = Lock()

    def purchase_one(self):
        with self._lock:
            if self._stock <= 0:
                return False
            self._stock -= 1
            return True

    def stock(self):
        with self._lock:
            return self._stock
~~~

Khóa phải bao trọn check và decrement. Chỉ khóa lệnh đọc hoặc chỉ khóa lệnh ghi vẫn để lại khoảng chen ngang.

Mọi đường truy cập có thể thay đổi hoặc phụ thuộc invariant của stock phải tuân thủ cùng giao thức khóa. Nếu một phương thức bỏ qua lock, bảo đảm đồng bộ có thể mất.

## 10. Lock granularity và hiệu năng

**Lock granularity** là phạm vi dữ liệu được bảo vệ bởi một khóa.

- Một global lock bảo vệ toàn bộ cấu trúc: đơn giản, dễ giữ invariant nhưng giảm song song.
- Lock theo bucket/shard: cho phép thao tác trên các vùng độc lập chạy đồng thời, nhưng thao tác chạm nhiều vùng cần thứ tự khóa nhất quán.
- Lock theo node: tăng song song nhưng phức tạp khi liên kết, xóa hoặc tái cân bằng cấu trúc.

Khóa quá rộng làm tăng contention. Khóa quá hẹp có thể không bảo vệ đầy đủ invariant xuyên nhiều trường hoặc nhiều node.

Khi chọn granularity, hãy xác định đơn vị invariant trước, rồi chọn khóa bao phủ toàn bộ đơn vị đó. Chỉ tối ưu lock sau khi đã có mô hình đúng và số liệu contention.

## 11. Deadlock và thứ tự lấy khóa

Deadlock xảy ra khi các luồng chờ nhau theo chu trình.

~~~text
Luồng A giữ Lock 1, chờ Lock 2
Luồng B giữ Lock 2, chờ Lock 1

A không thể tiến, B cũng không thể tiến.
~~~

Một cách phổ biến để tránh deadlock là quy định thứ tự toàn cục khi lấy nhiều khóa. Ví dụ luôn lấy Lock 1 trước Lock 2, bất kể luồng đang cập nhật đối tượng nào.

Các nguyên tắc khác:
- Giữ critical section ngắn.
- Không gọi callback không kiểm soát hoặc thực hiện I/O chậm khi đang giữ lock nếu có thể tránh.
- Dùng try-lock/timeout khi phù hợp và xử lý thất bại rõ ràng.
- Luôn release lock bằng context manager hoặc finally.
- Ghi nhận thứ tự khóa trong thiết kế để review.

Không phải mọi chương trình cần nhiều lock; một lock duy nhất thường là lựa chọn tốt để bắt đầu nếu workload cho phép.

## 12. Compare-and-swap và vòng lặp optimistic update

**Compare-and-swap (CAS)** nhận ba giá trị: vị trí, giá trị kỳ vọng và giá trị mới. Nó chỉ ghi giá trị mới nếu giá trị hiện tại vẫn bằng giá trị kỳ vọng; phép so sánh và ghi được thực hiện nguyên tử.

~~~text
CAS(location, expected, new_value)

Nếu location == expected:
    location = new_value
    trả về thành công
Ngược lại:
    không đổi location
    trả về thất bại
~~~

Một vòng lặp tăng counter bằng CAS:

~~~text
repeat:
    old = atomic_load(counter)
    new = old + 1
until compare_and_swap(counter, old, new) succeeds
~~~

Nếu luồng khác cập nhật counter sau atomic_load, CAS thất bại. Luồng phải đọc lại giá trị mới và tính lại. Cách này là optimistic: không khóa độc quyền toàn bộ thời gian, nhưng có thể phải thử lại nhiều lần khi contention cao.

CAS chỉ giải quyết đúng phần trạng thái được so sánh. Nếu invariant liên quan nhiều biến, một CAS trên một biến không đủ trừ khi toàn bộ trạng thái được đóng gói trong một representation có thể thay thế nguyên tử.

## 13. ABA problem và version tags

CAS có thể gặp **ABA problem**:
1. Luồng A đọc giá trị X.
2. Luồng B đổi X thành Y.
3. Luồng B đổi Y trở lại X.
4. Luồng A CAS kỳ vọng X thành Z thành công.

A thấy giá trị bằng X và tưởng trạng thái chưa đổi, nhưng thực tế nó đã trải qua X → Y → X. Điều này quan trọng trong lock-free stack, linked list và cấu trúc có thể thu hồi node.

Một cách giảm rủi ro là gắn version counter/tag với giá trị:
- Đọc cặp (value, version).
- Mỗi lần cập nhật tăng version.
- CAS so sánh cả value và version.

Các kỹ thuật khác gồm hazard pointers, epoch-based reclamation hoặc garbage collection để tránh node bị thu hồi rồi tái sử dụng khi luồng khác vẫn giữ tham chiếu. Version tag không tự giải quyết mọi vấn đề về overflow hoặc reclamation; thiết kế phải xét cả vòng đời bộ nhớ.

## 14. Transaction: gom nhiều thao tác thành một đơn vị

Database transaction gom một chuỗi đọc/ghi thành đơn vị có ngữ nghĩa commit hoặc rollback. Nếu transaction thực hiện kiểm tra số dư và trừ tiền, các thao tác liên quan phải được cô lập với transaction cạnh tranh theo isolation level phù hợp.

Ví dụ SQL có thể dùng một câu lệnh điều kiện:

~~~sql
UPDATE inventory
SET stock = stock - 1
WHERE item_id = ? AND stock > 0;
~~~

Ứng dụng kiểm tra số hàng bị ảnh hưởng:
- Một hàng được cập nhật: mua thành công.
- Không hàng nào được cập nhật: không còn hàng hoặc item không tồn tại.

Một lệnh SQL đơn có thể được thực thi nguyên tử theo semantics của database. Nếu quy trình gồm nhiều câu lệnh, dùng transaction và constraint phù hợp. Chỉ bọc BEGIN/COMMIT chưa đủ nếu isolation level cho phép anomaly mà nghiệp vụ không chấp nhận.

## 15. Isolation level, lost update và optimistic version

Database có nhiều mức cô lập. Tên gọi và bảo đảm cụ thể phụ thuộc hệ quản trị, nhưng các anomaly thường gặp gồm:
- Dirty read: đọc dữ liệu chưa commit.
- Non-repeatable read: cùng một hàng đọc hai lần cho kết quả khác.
- Phantom: truy vấn điều kiện trả thêm/bớt hàng do transaction khác chèn/xóa.
- Lost update: cập nhật của một transaction bị transaction khác ghi đè.
- Write skew: hai transaction đọc cùng snapshot rồi cập nhật các hàng khác nhau, khiến invariant tổng thể bị phá.

Một cách optimistic là thêm cột version:

~~~sql
UPDATE accounts
SET balance = ?, version = version + 1
WHERE account_id = ? AND version = ?;
~~~

Nếu số hàng cập nhật bằng 0, version đã đổi từ lần đọc; ứng dụng phải đọc lại, kiểm tra điều kiện và thử lại hoặc báo conflict.

Version check ngăn ghi đè bản cũ nhưng chỉ đủ khi invariant có thể được bảo vệ bởi các hàng/version đang kiểm tra. Invariant xuyên nhiều hàng có thể cần constraint, row/predicate lock hoặc isolation mạnh hơn.

## 16. Cấu trúc dữ liệu đồng thời cần API theo ngữ nghĩa

Khi chọn concurrent data structure, hãy xem API cung cấp những thao tác nguyên tử nào.

| Nhu cầu | API nên tìm |
| --- | --- |
| Chỉ chèn nếu khóa chưa tồn tại | put_if_absent |
| Lấy và xóa phần tử đầu queue | try_dequeue |
| Tăng counter | fetch_add hoặc atomic increment |
| Thay giá trị nếu chưa đổi | compare_and_set |
| Tạo giá trị một lần theo khóa | compute_if_absent với hợp đồng rõ |
| Đọc snapshot nhất quán | snapshot/version API |
| Cập nhật nhiều trường | transaction hoặc lock bao invariant |

Không nên ghép các method riêng lẻ thành một giao dịch nếu thư viện không cam kết điều đó. Tên method “thread-safe” có thể chỉ bảo vệ tính toàn vẹn nội bộ, không bảo đảm nghiệp vụ của caller.

## 17. Python: GIL không làm chuỗi kiểm tra–cập nhật an toàn

Trong CPython truyền thống, Global Interpreter Lock (GIL) giới hạn việc thực thi bytecode Python của nhiều thread tại cùng một thời điểm trong một interpreter. Tuy nhiên, không nên dựa vào GIL để bảo vệ invariant của ứng dụng:
- Một chuỗi gồm nhiều thao tác có thể bị chuyển lịch giữa các bước.
- Extension hoặc I/O có thể nhả GIL.
- Các phiên bản/runtime Python khác có thể có mô hình thực thi khác, bao gồm build free-threaded.
- Thread-safe nội bộ của một container không biến nhiều lời gọi thành một transaction.

Ví dụ, tăng một thuộc tính bằng phép đọc rồi ghi vẫn nên được bảo vệ bằng Lock nếu nhiều thread cùng cập nhật và tính đúng đắn phụ thuộc vào giá trị không bị thay đổi giữa hai bước.

~~~python
from threading import Lock, Thread


class SafeCounter:
    def __init__(self):
        self._value = 0
        self._lock = Lock()

    def increment(self):
        with self._lock:
            self._value += 1

    def value(self):
        with self._lock:
            return self._value


counter = SafeCounter()


def worker(repetitions):
    for _ in range(repetitions):
        counter.increment()


threads = [Thread(target=worker, args=(10000,)) for _ in range(4)]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()

assert counter.value() == 40000
~~~

Lock bảo vệ read-modify-write của counter. Ví dụ không dựa vào việc một phép gán hoặc bytecode cụ thể tình cờ không bị ngắt.

## 18. Kiểm thử race condition và invariant

Race condition có thể hiếm và phụ thuộc lịch thực thi. Một lần chạy thành công không chứng minh chương trình an toàn.

Các cách kiểm thử:
- Dùng nhiều worker và lặp lại thao tác với contention cao.
- Dùng barrier/event để ép hai luồng dừng tại ranh giới giữa check và act.
- So sánh kết quả với mô hình tuần tự tham chiếu.
- Kiểm tra invariant sau mỗi batch hoặc sau khi mọi luồng kết thúc.
- Dùng stress test, randomized schedule hoặc concurrency testing tool nếu nền tảng hỗ trợ.
- Ghi lại lịch gọi/trả về để kiểm tra có thể sắp xếp thành thứ tự linearizable hay không.

Ví dụ test kho hàng nên xác nhận:
- Số lần purchase thành công không vượt stock ban đầu.
- Stock không âm.
- Stock cuối bằng stock đầu trừ số lần mua thành công.
- Không có hai giao dịch nhận cùng một đơn vị định danh duy nhất.

Test phải quan sát cả kết quả và invariant, không chỉ kiểm tra chương trình không crash.

## 19. Lỗi thường gặp và quy tắc thiết kế

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Cho rằng mỗi method thread-safe thì chuỗi method cũng thread-safe | Check-then-act race | Dùng atomic compound API hoặc lock bao toàn chuỗi |
| Khóa riêng phép đọc và phép ghi | Luồng khác chen giữa check và act | Một critical section bảo vệ invariant |
| Chỉ bảo vệ một đường truy cập | Đường khác sửa dữ liệu ngoài lock | Tất cả access path tuân thủ cùng protocol |
| Kiểm tra queue không rỗng rồi mới pop | Luồng khác lấy mất phần tử | Dùng try_dequeue nguyên tử |
| Nghĩ GIL bảo vệ nghiệp vụ | Lost update hoặc invariant violation | Dùng lock/atomic API rõ ràng |
| CAS một trường nhưng invariant gồm nhiều trường | Trạng thái có thể nửa cũ nửa mới | Dùng transaction, lock hoặc đóng gói state |
| Bỏ qua ABA | CAS thành công trên trạng thái đã thay đổi vòng đời | Version tag và memory reclamation phù hợp |
| Lấy nhiều lock không có thứ tự | Deadlock | Thứ tự khóa toàn cục |
| Dùng lock quá rộng mãi mãi | Contention và throughput thấp | Đo trước, sau đó cân nhắc sharding |
| Test chỉ một lần | Không bắt được lịch hiếm | Stress, barrier và kiểm tra invariant |

Quy tắc cốt lõi: xác định invariant, xác định tất cả thao tác có thể thay đổi invariant, rồi đặt ranh giới đồng bộ bao trọn chúng. Chọn cơ chế đơn giản nhất đáp ứng được semantics cần thiết.

## 20. Quy trình chọn cơ chế và câu hỏi tự kiểm tra

### Quy trình thiết kế

1. **Viết invariant:** điều kiện nào phải đúng sau mỗi thao tác logic?
2. **Xác định chuỗi check–act:** dữ liệu được đọc ở đâu và cập nhật ở đâu?
3. **Liệt kê interleaving nguy hiểm:** luồng khác có thể thay đổi điều gì giữa hai bước?
4. **Tìm API ghép nguyên tử:** put-if-absent, fetch-add, try-pop, compare-and-set hoặc transaction.
5. **Nếu không có API phù hợp, dùng lock:** giữ lock từ trước check đến sau update.
6. **Bảo vệ mọi đường truy cập:** không cho một method bỏ qua cùng giao thức.
7. **Xác định mức bảo đảm:** atomicity, linearizability, isolation hay eventual consistency.
8. **Xử lý nhiều lock:** đặt thứ tự lấy khóa để tránh deadlock.
9. **Kiểm thử cạnh tranh:** dùng barrier/stress test và so sánh với mô hình tuần tự.
10. **Đo hiệu năng:** chỉ tinh chỉnh lock granularity sau khi invariant đã được bảo vệ đúng.

### Câu hỏi tự kiểm tra

1. Vì sao một map có get và put thread-safe vẫn có thể gặp race trong check-then-act?
2. Interleaving là gì? Hãy mô tả lịch tạo lost update.
3. TOCTOU mô tả khoảng thời gian nguy hiểm nào?
4. Vì sao khóa riêng từng lệnh không bảo vệ invariant của cả chuỗi?
5. Atomicity có nghĩa gì ở mức thao tác logic?
6. Linearizability yêu cầu điều gì về linearization point và thứ tự thời gian thực?
7. Vì sao empty rồi dequeue không tương đương một thao tác try_dequeue nguyên tử?
8. Critical section phải bao gồm những bước nào của thao tác mua hàng?
9. Lock granularity ảnh hưởng contention và tính đúng đắn ra sao?
10. Deadlock có thể được tránh bằng quy tắc thứ tự khóa như thế nào?
11. CAS hoạt động ra sao và khi nào vòng lặp optimistic phải thử lại?
12. ABA problem xảy ra thế nào trong cấu trúc lock-free?
13. Vì sao một transaction cần isolation phù hợp ngoài commit/rollback?
14. Version column giúp phát hiện lost update ra sao?
15. Vì sao không nên dựa vào GIL để bảo vệ chuỗi check-update?
16. Những invariant nào nên kiểm tra trong stress test?

**Ghi nhớ:** Từng phép toán an toàn chỉ bảo vệ thao tác riêng lẻ. Một chuỗi kiểm tra–cập nhật vẫn có thể bị luồng khác chen giữa, dẫn đến TOCTOU, lost update hoặc vi phạm invariant. Hãy dùng API ghép nguyên tử, lock bao trọn critical section, CAS cho cập nhật có thể thử lại, hoặc transaction với isolation phù hợp. Bảo đảm phải được chọn theo invariant của bài toán; không suy ra tính nguyên tử của cả chuỗi từ nhãn thread-safe của từng method.


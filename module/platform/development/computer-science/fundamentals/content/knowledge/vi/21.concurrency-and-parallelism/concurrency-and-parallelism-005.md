# Vùng tới hạn, khóa và duy trì bất biến dữ liệu dùng chung

Một hệ thống đăng ký lớp học chỉ còn **một chỗ trống**, nhưng hai học viên nhấn nút đăng ký gần như cùng lúc. Cả hai yêu cầu đều đọc thấy “còn một chỗ”. Nếu mỗi yêu cầu tự kiểm tra rồi ghi kết quả mà không phối hợp, hệ thống có thể xác nhận **hai lượt đăng ký cho cùng một chỗ**. Lỗi này không nằm ở phép trừ `1 - 1`, mà nằm ở **cách các thao tác xen kẽ** giữa những tác vụ cùng sử dụng dữ liệu.

Để ngăn lỗi, ta cần xác định **bất biến dữ liệu** (*data invariant*) phải luôn được duy trì tại những thời điểm có thể quan sát; gom các thao tác phụ thuộc nhau thành một **vùng tới hạn** (*critical section*); và dùng cơ chế như **mutex, transaction, thao tác nguyên tử, message passing** hoặc **quản lý sở hữu** để mọi tác vụ tuân thủ cùng một giao thức.

Chủ đề thuộc chương **Đồng thời và song song** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Các khái niệm liên hệ trực tiếp với logic và đặc tả chương trình, cấu trúc dữ liệu, bộ nhớ, hệ điều hành, giao dịch cơ sở dữ liệu, API mạng và cách kiểm tra tính đúng của hệ thống nhiều tác vụ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **concurrency** (các công việc xen kẽ/tiến triển) với **parallelism** (thực thi đồng thời trên nhiều đơn vị xử lý).
2. Nhận ra **race condition**, **data race**, **lost update**, **check-then-act** và các bất biến bị vi phạm.
3. Mô tả chính xác **vùng tới hạn**, yêu cầu **mutual exclusion**, những gì phải được bảo vệ và điều gì xảy ra khi khóa quá rộng.
4. Viết ví dụ Python dùng `threading.Lock` và `Condition` đúng giao thức.
5. Thiết kế thao tác **chuyển tiền/đặt chỗ/cập nhật nhiều trường** giữ bất biến ngay cả khi có ngoại lệ hoặc nhiều luồng.
6. Phân biệt **atomicity**, **visibility**, **ordering**, **happens-before** và hiểu vì sao một phép tăng không mặc nhiên nguyên tử.
7. Giải thích các đánh đổi giữa **mutex, spinlock, semaphore, reader–writer lock, recursive lock, atomic/CAS**.
8. Nhận biết **deadlock, livelock, starvation, priority inversion** và những cách phòng ngừa.
9. So sánh **khóa trong một tiến trình** với **transaction của DB** và các cơ chế phối hợp **nhiều tiến trình/máy**.
10. Tạo kế hoạch kiểm thử tính đúng, hiệu năng và lỗi cạnh tranh mà không dựa vào một lần chạy “trông có vẻ ổn”.

## 1. Đồng thời và song song tạo ra những thứ tự thực thi khác nhau

Giả sử hai tác vụ A và B phải cập nhật dữ liệu dùng chung. Trên một lõi, hệ điều hành hoặc runtime có thể **xen kẽ** các đoạn lệnh; trên nhiều lõi, chúng có thể thực thi **song song**.

~~~text
Một lõi, xen kẽ:
Thời gian --->  A1  A2  B1  B2  A3  B3

Hai lõi, có thể song song:
Core 0:        A1  A2  A3
Core 1:        B1  B2  B3
~~~

Vấn đề không chỉ xuất hiện trên nhiều lõi. **Một lõi với tác vụ bị ngắt hoặc tự nhường giữa hai thao tác** cũng có thể tạo lỗi tương tự. Ngược lại, hai tác vụ chạy cùng lúc nhưng **không chia sẻ trạng thái có thể sửa đổi** có thể không cần mutex để bảo vệ dữ liệu của nhau.

### 1.1. Đơn vị nào có thể xen kẽ?

| Bối cảnh | Những tác vụ có thể xen kẽ | Ai điều phối? |
| --- | --- | --- |
| Nhiều thread OS | Lệnh của các luồng dùng chung dữ liệu | Hệ điều hành và bộ xử lý |
| Coroutine trong một event loop | Những đoạn thực thi giữa các điểm nhường như `await` | Runtime/event loop |
| Nhiều process | Truy cập shared memory, file, DB hoặc IPC | OS, hệ thống dữ liệu |
| Nhiều server | Yêu cầu tới cùng DB, hàng đợi hoặc dịch vụ | Giao thức phân tán/DB |

**Một cơ chế khóa chỉ bảo vệ được những bên cùng tham gia đúng cơ chế ấy**. `threading.Lock` trong một process Python không tự ngăn tiến trình khác cập nhật cùng hàng DB.

### 1.2. Thứ tự thực thi không được suy từ thứ tự in ra màn hình

Trong chương trình nhiều luồng, log có thể được buffer, ghi qua những đường khác nhau hoặc mang timestamp không cùng đồng hồ. Việc dòng log A xuất hiện trước B **không luôn chứng minh** toàn bộ thao tác dữ liệu của A đã xảy ra trước B. Khi điều tra race, cần bám vào cơ chế đồng bộ và quan hệ nhân quả, không chỉ thứ tự chữ trong log.

## 2. Dữ liệu dùng chung là gì?

Dữ liệu dùng chung là **trạng thái mà hai hoặc nhiều tác vụ có thể cùng truy cập**, đặc biệt khi ít nhất một tác vụ có thể **sửa đổi**.

Ví dụ:

- Một `dict` cache dùng chung giữa các thread.
- Bộ đếm số lượng yêu cầu đã xử lý.
- Danh sách các đơn hàng đang chờ.
- Đối tượng tài khoản chứa `balance` và lịch sử giao dịch.
- Một hàng trong cơ sở dữ liệu được nhiều API instance cập nhật.
- Một tệp chung mà hai tiến trình cùng ghi.

Không nên đồng nhất “dữ liệu dùng chung” với “biến toàn cục”. Một đối tượng được truyền vào **hai thread** dù ban đầu là biến cục bộ của một hàm vẫn là trạng thái dùng chung nếu cả hai cùng tham chiếu tới nó.

### 2.1. Chia sẻ để đọc và chia sẻ để sửa khác nhau

Hai tác vụ cùng đọc một cấu trúc **bất biến** không có xung đột ghi từ hai bên đó. Nhưng nếu tác vụ thứ ba có thể thay cấu trúc, các reader vẫn cần một hợp đồng nhất quán với writer: khóa, snapshot bất biến, version hoặc primitive có ngữ nghĩa thích hợp.

**Không phải mọi lượt đọc đều tự an toàn** chỉ vì nó không sửa dữ liệu.

### 2.2. Xác định ranh giới đối tượng và chủ sở hữu

Một hệ thống tốt nên trả lời được:

1. Những tác vụ nào được **đọc** dữ liệu?
2. Những tác vụ nào được **ghi**?
3. Tác vụ nào có trách nhiệm duy trì **bất biến**?
4. Khi nào dữ liệu được tạo và hết thời gian sống?
5. Cơ chế nào đảm bảo các tác vụ chỉ thấy trạng thái hợp lệ?

Nếu câu trả lời mơ hồ, chỉ thêm một lock vào đoạn bất kỳ thường **chưa đủ sửa lỗi**.

## 3. Race condition: kết quả phụ thuộc vào thứ tự xen kẽ

**Race condition** là tình huống tính đúng hoặc kết quả phụ thuộc vào thứ tự/tương quan thời điểm các thao tác diễn ra, trong khi chương trình không bảo đảm thứ tự cần thiết.

Ví dụ bộ đếm:

~~~text
Giả sử counter = 10

Thread A                 Thread B
read counter = 10
                         read counter = 10
local_A = 10 + 1
                         local_B = 10 + 1
write counter = 11
                         write counter = 11

Kết quả: 11, thay vì 12.
~~~

Đây là **lost update**: hai thao tác cập nhật đều dựa trên **cùng giá trị cũ**, một kết quả ghi đè tác dụng của kết quả kia.

### 3.1. `counter += 1` có thực sự là một thao tác không chia được?

Ở mức mã nguồn, dòng `counter += 1` trông ngắn. Nhưng logic của nó thường là:

1. Đọc giá trị hiện tại.
2. Tính giá trị mới.
3. Ghi lại kết quả.

Hệ thống có thể xen kẽ tác vụ khác **giữa những bước**. Ngay cả nếu CPU có instruction tăng một ô nhớ, instruction đó **không tự đáp ứng** mọi ngữ nghĩa đồng bộ/atomic của ngôn ngữ và giao thức chia sẻ dữ liệu.

### 3.2. Race không chỉ là “cộng sai”

Hai yêu cầu cùng lấy chỗ cuối:

~~~text
stock = 1

A: thấy stock > 0  -> dự định đặt hàng
B: thấy stock > 0  -> dự định đặt hàng
A: ghi stock = 0    -> báo đặt thành công
B: ghi stock = 0    -> báo đặt thành công
~~~

Giá trị `stock` cuối trông **không âm**, nhưng hệ thống đã xác nhận **hai đơn trên một đơn vị hàng**. Nếu chỉ kiểm tra `stock >= 0`, bạn sẽ bỏ sót lỗi quan trọng hơn: **tổng số đơn được xác nhận không khớp hàng đã có**.

## 4. Bất biến dữ liệu: điều đúng phải tiếp tục đúng

**Bất biến** (*invariant*) là mệnh đề về trạng thái phải đúng ở những điểm quan sát được mà thiết kế quy định.

Ví dụ kho hàng không bổ sung trong một phiên giao dịch:

\[
\text{stock}+\text{confirmed\_orders}=\text{initial\_stock}.
\]

Nếu ban đầu có 1 sản phẩm:

\[
\text{stock}=1,\quad \text{confirmed\_orders}=0.
\]

Sau **một** giao dịch đặt thành công:

\[
\text{stock}=0,\quad \text{confirmed\_orders}=1.
\]

Trạng thái \(\text{stock}=0,\;\text{confirmed\_orders}=2\) **vi phạm bất biến**, dù riêng `stock` không âm.

### 4.1. Phân biệt bất biến cục bộ và bất biến xuyên trường

| Loại | Ví dụ | Yêu cầu |
| --- | --- | --- |
| Trường riêng | `balance >= 0` | Không chi quá số dư |
| Giữa hai trường | `sold + stock == initial` | Cập nhật hai trường nhất quán |
| Giữa nhiều đối tượng | Tổng số dư hai tài khoản không đổi khi chuyển tiền nội bộ | Đồng bộ các tài khoản liên quan |
| Theo thứ tự | Mã đặt hàng không được xác nhận hai lần | Ghi nhận duy nhất/atomic |
| Theo vòng đời | Đã đóng giao dịch thì không được dùng handle cũ | Đồng bộ trạng thái tài nguyên |

**Một khóa trên từng trường** có thể không đủ để duy trì bất biến trải trên **nhiều trường** nếu các thao tác vẫn tách rời.

### 4.2. Trước điều kiện, sau điều kiện và bất biến

Với thao tác `reserve_one()`:

- **Tiền điều kiện**: số lượng hàng là số nguyên không âm, các trường nội bộ đang nhất quán.
- **Kết quả thành công**: `stock` giảm 1, `confirmed_orders` tăng 1.
- **Kết quả thất bại vì hết hàng**: trạng thái không đổi.
- **Bất biến**: tổng vẫn bằng số hàng ban đầu; không báo thành công cho hai thao tác khi chỉ có một đơn vị hàng.

Hợp đồng này rõ hơn yêu cầu mơ hồ “có lock là được”.

## 5. Vùng tới hạn là gì?

**Vùng tới hạn (critical section)** là đoạn thao tác với trạng thái dùng chung mà thiết kế yêu cầu các tác vụ khác **không được xen vào theo cách phá vỡ tính đúng**.

Với kho hàng, đoạn logic cần được xem xét như **một đơn vị**:

~~~text
if stock > 0:
    stock = stock - 1
    confirmed_orders = confirmed_orders + 1
    return SUCCESS
else:
    return SOLD_OUT
~~~

Nếu cho phép hai thread xen kẽ ngay giữa **kiểm tra** và **cập nhật**, chính sách “chỉ bán khi còn hàng” không còn được đảm bảo.

### 5.1. Mutual exclusion

**Loại trừ lẫn nhau (mutual exclusion)** nghĩa là tại một thời điểm, tối đa một tác vụ tham gia được phép ở vùng tới hạn được bảo vệ bởi cùng một giao thức mutex.

~~~mermaid
flowchart LR
    A["Thread A"] --> L["Mutex: owner duy nhất"]
    B["Thread B"] --> L
    C["Thread C"] --> L
    L --> CS["Critical section: kiểm tra và cập nhật"]
    CS --> U["Unlock"]
    U --> N["Tác vụ khác có thể lấy lock"]
~~~

Đây là sơ đồ **khái niệm**: thực tế chỉ một owner được vào, những tác vụ khác có thể chờ hoặc nhận kết quả không lấy được khóa.

### 5.2. Mutual exclusion không tự chứng minh mọi bất biến

Nếu code dưới mutex lại tính sai, chẳng hạn cho phép `stock` giảm dưới 0, khóa chỉ giúp **chạy tuần tự một đoạn sai**. Muốn đúng phải đồng thời có:

1. Đặc tả bất biến.
2. Cách cập nhật bảo toàn bất biến.
3. Đồng bộ đúng mọi đường đọc/ghi liên quan.
4. Xử lý lỗi và vòng đời tài nguyên hợp lý.

### 5.3. Khóa đủ phạm vi nhưng không dài không cần thiết

Ví dụ có ba bước:

1. Xử lý payload JSON độc lập (không cần dữ liệu chung).
2. Kiểm tra và cập nhật `stock` (vùng tới hạn).
3. Tạo chuỗi response từ kết quả đã lưu riêng.

Thông thường chỉ **bước 2** cần mutex của `stock`. Nếu giữ lock trong lúc gọi API mạng hoặc đợi DB, mọi thao tác khác có thể bị chặn lâu hơn, làm tăng contention và rủi ro deadlock.

**Nhưng không được “rút ngắn” lock bằng cách đẩy phép kiểm tra ra ngoài**, nếu phép kiểm tra đó là một phần của điều kiện cần bảo vệ.

## 6. Minh họa lỗi đặt chỗ bằng Python có giao điểm xác định

Trong Python, không nên dựa vào `sleep(0.001)` để hy vọng tạo ra race: kết quả không ổn định giữa các lần chạy. Ví dụ sau dùng `threading.Barrier` để buộc cả hai luồng **cùng đọc trạng thái ban đầu** trước khi cập nhật. Đây là một **bài thực hành cố tình sai**.

~~~python
import threading

stock = 1
confirmed = []
barrier = threading.Barrier(2)


def reserve_wrong(name: str) -> None:
    global stock
    observed = stock
    if observed > 0:
        barrier.wait(timeout=5)
        stock = observed - 1
        confirmed.append(name)


threads = [
    threading.Thread(target=reserve_wrong, args=("A",)),
    threading.Thread(target=reserve_wrong, args=("B",)),
]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()

assert stock == 0
assert len(confirmed) == 2
assert stock + len(confirmed) != 1  # Bất biến bị phá vỡ!
~~~

**Diễn giải:**

- Hai thread đọc `stock=1` trước `Barrier`.
- Barrier đảm bảo cả hai đã tới mốc; mỗi thread tiếp tục với **bản sao cũ** `observed=1`.
- Cả hai cùng ghi `stock=0` và báo thành công.
- Chỉ có một sản phẩm nhưng có hai xác nhận.

**Lưu ý:** ví dụ có timeout để không chờ vô hạn nếu một luồng không tới barrier; trên hệ quá tải hoặc gặp lỗi môi trường, `BrokenBarrierError` có thể xảy ra. Đoạn này là minh họa cách ép một interleaving lỗi, **không phải mẫu nghiệp vụ dùng trong sản phẩm**. Không có tuyên bố đã chạy mã này như một bài kiểm thử tự động.

### 6.1. Không dùng GIL làm lý do bỏ qua khóa

CPython truyền thống thường có **Global Interpreter Lock (GIL)** trong cấu hình thông thường, nhưng nó **không biến** một chuỗi bước kiểm tra–cập nhật nghiệp vụ thành transaction nguyên tử. Thread vẫn có thể chuyển lượt ở những điểm cho phép và nhiều thao tác thư viện có thể nhường GIL; ngoài ra còn tồn tại cấu hình/triển khai Python khác.

**Cách viết đúng phải dựa vào giao thức đồng bộ**, không dựa vào suy đoán rằng một dòng Python “trông không thể bị chia nhỏ”.

## 7. Sửa bằng mutex: một lần kiểm tra và cập nhật

~~~python
import threading


class Inventory:
    def __init__(self, initial_stock: int) -> None:
        if type(initial_stock) is not int or initial_stock < 0:
            raise ValueError("stock phải là số nguyên không âm")
        self._initial = initial_stock
        self._stock = initial_stock
        self._confirmed: list[str] = []
        self._lock = threading.Lock()

    def reserve_one(self, order_id: str) -> bool:
        # Vùng tới hạn bao gồm kiểm tra và mọi cập nhật liên quan.
        with self._lock:
            if self._stock == 0:
                return False
            self._stock -= 1
            self._confirmed.append(order_id)
            return True

    def snapshot(self) -> tuple[int, list[str], int]:
        with self._lock:
            return self._stock, list(self._confirmed), self._initial


inventory = Inventory(1)
results = []
result_lock = threading.Lock()


def place_order(order_id: str) -> None:
    accepted = inventory.reserve_one(order_id)
    with result_lock:
        results.append((order_id, accepted))


threads = [
    threading.Thread(target=place_order, args=(name,))
    for name in ("A", "B")
]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()

stock, orders, initial = inventory.snapshot()
assert stock == 0
assert len(orders) == 1
assert stock + len(orders) == initial == 1
assert sum(accepted for _, accepted in results) == 1
~~~

### 7.1. Khóa bảo vệ cả hai trường có liên quan

Trong ví dụ, **cùng một mutex** bảo vệ `_stock` và `_confirmed`. Người đọc dùng `snapshot()` cũng lấy mutex, nên không thấy trạng thái giữa lúc giảm stock và lúc thêm order.

Điều này quan trọng: nếu writer dùng mutex nhưng reader đọc trực tiếp `_stock` và `_confirmed` không khóa, reader có thể thấy **trạng thái nửa cập nhật** hoặc quan sát không nhất quán.

### 7.2. Chỉ expose snapshot, không expose list có thể sửa

`snapshot()` trả `list(self._confirmed)` thay vì trả trực tiếp list nội bộ; caller không thể sửa lịch sử order của inventory chỉ bằng cách `append` vào kết quả snapshot.

Đây là kết hợp giữa **encapsulation**, **copy theo hợp đồng** và **synchronization**. Khóa không bảo vệ được bất biến nếu code bên ngoài vẫn giữ tham chiếu sửa trực tiếp đối tượng nội bộ mà không tuân thủ lock.

### 7.3. Phạm vi giới hạn của ví dụ

Ví dụ dùng **một đối tượng trong một tiến trình**, không có DB, không có retry, không kiểm tra trùng `order_id` và chưa lưu bền vững sau restart. `Inventory` không phải hệ thống thương mại điện tử hoàn chỉnh. Khi dùng nhiều API process, phải dựa thêm vào **DB transaction/constraint** hoặc cơ chế nhất quán xuyên tiến trình.

## 8. Bất biến phải đúng tại ranh giới quan sát

Giả sử một giao dịch chuyển 30 từ tài khoản A sang B:

\[
A+B=100
\]

với trạng thái ban đầu:

\[
A=70,\quad B=30.
\]

Sau chuyển thành công:

\[
A=40,\quad B=60.
\]

Nhưng nếu hai bước cập nhật tách rời và bị quan sát giữa chừng:

~~~text
Trước:  A=70, B=30, tổng=100
Bước 1: A=40, B=30, tổng=70   <- trạng thái trung gian
Bước 2: A=40, B=60, tổng=100
~~~

Nếu ứng dụng **cam kết** tổng tiền luôn là 100 đối với mọi thao tác đọc nhất quán, trạng thái ở bước 1 không được **lộ** ra cho người quan sát bên ngoài giao dịch.

### 8.1. Không phải trạng thái trung gian trong nội bộ đều bị cấm

Một implementation có thể tạm ghi A trước rồi B khi giữ lock bao quanh cả hai bước, miễn:

- Không code nào ngoài vùng bảo vệ được đọc trạng thái trung gian.
- Tất cả đường cập nhật đều tuân thủ cùng hợp đồng.
- Nếu lỗi xảy ra, có cách **rollback hoặc hoàn tất** để bất biến được khôi phục trước khi lộ trạng thái.

Ngược lại, nếu yêu cầu an toàn đòi **bất biến không bao giờ bị vi phạm ngay trong nội bộ**, phải chọn thao tác hoặc cách biểu diễn trạng thái khác. **Bất biến cần nói rõ thời điểm và góc nhìn quan sát**.

### 8.2. Linearization point

Trong nhiều cấu trúc dữ liệu concurrent, ta muốn mỗi thao tác xuất hiện **như thể xảy ra tại một thời điểm duy nhất** giữa lúc nó bắt đầu và lúc nó trả về. Điểm khái niệm đó gọi là **linearization point**, liên quan tính chất **linearizability**.

Với một thao tác kiểm tra–giảm stock nằm trọn trong mutex, có thể coi cập nhật được tuần tự hóa theo thứ tự sở hữu khóa nếu mọi thao tác liên quan tuân thủ cùng giao thức. Nhưng **một phép cập nhật in-memory không tự làm thao tác nhiều service thành giao dịch tuyến tính**.

## 9. Tính nguyên tử, tính hiển thị và thứ tự bộ nhớ

Ba từ thường được trộn lẫn nhưng khác nhau:

| Thuộc tính | Câu hỏi | Ví dụ vấn đề |
| --- | --- | --- |
| **Atomicity** | Thao tác có được quan sát như một bước không thể chia nhỏ theo hợp đồng? | Lost update trong read–modify–write |
| **Visibility** | Một tác vụ có thấy giá trị mới của tác vụ khác không, theo quy tắc nào? | Reader vẫn nhìn thấy trạng thái cũ |
| **Ordering** | Các thao tác có bị sắp xếp/quan sát theo thứ tự khác không, trong phạm vi cho phép? | Đọc cờ sẵn sàng nhưng dữ liệu chưa đúng |

Các compiler, runtime và CPU có thể áp dụng tối ưu hoặc tái sắp xếp trong phạm vi **mô hình bộ nhớ của ngôn ngữ và ISA**. Không thể chứng minh tính đúng chỉ bằng thứ tự dòng mã nguồn.

### 9.1. Happens-before

**Happens-before** là quan hệ trong một **mô hình bộ nhớ cụ thể** giúp diễn đạt những thao tác nào được sắp thứ tự và có tác động về hiển thị theo quy tắc. Một ví dụ thường gặp: **unlock** mutex ở một luồng đồng bộ với một **lock thành công sau đó** trên cùng mutex, theo bảo đảm ngôn ngữ/runtime tương ứng.

Điều này cho phép suy luận rằng khi thread B lấy lock sau khi thread A thả, B có thể nhìn thấy các cập nhật đã thực hiện trong critical section của A theo hợp đồng bộ nhớ.

### 9.2. Mutex không chỉ là “một biến Boolean”

Một mutex thực sự phải đảm bảo đồng thời:

- Quy tắc lấy/trả quyền sở hữu.
- Cơ chế không để hai owner tham gia vùng tới hạn cùng lúc.
- Những quy tắc bộ nhớ cần thiết để chia sẻ trạng thái đúng.
- Hành vi khi có tranh chấp, huỷ, timeout hoặc lỗi theo API.

Thay mutex bằng biến `locked = True` với những lần đọc/ghi không nguyên tử **không tạo ra cùng bảo đảm**.

## 10. Acquire và release: đặt đúng ranh giới

Một API khóa điển hình cung cấp:

~~~text
lock.acquire()
try:
    # Đọc/ghi dữ liệu dùng chung như một giao dịch logic.
finally:
    lock.release()
~~~

Trong Python, `with lock:` thường tiện và rõ hơn:

~~~python
with lock:
    update_shared_state()
~~~

Nếu có exception trong `update_shared_state()`, context manager **thả mutex** theo giao thức. Tuy nhiên đây chỉ là bảo đảm **giải phóng khóa**, không phải tự động **rollback** các thay đổi dữ liệu đã xảy ra trước exception.

### 10.1. Exception safety và bất biến

Giả sử trong critical section:

~~~text
balance_A -= amount
    -> exception xảy ra
balance_B += amount chưa chạy
~~~

Lock được thả đúng cách nhưng dữ liệu đã **mất cân đối**. Để an toàn, cần:

- Kiểm tra đầu vào và điều kiện có thể lỗi **trước** khi thay đổi.
- Chuẩn bị giá trị mới ở biến cục bộ.
- Chỉ **commit** trạng thái sau khi tất cả điều kiện cần thiết thành công.
- Hoặc dùng cơ chế transaction/rollback phù hợp khi cập nhật nhiều tài nguyên.

Khái niệm **exception safety** và **mutual exclusion** bổ trợ nhau nhưng không thay thế nhau.

### 10.2. Lock phải được dùng ở mọi đường truy cập

Nếu `set_balance` lấy mutex nhưng `get_balance` lại đọc nhiều trường mà không lấy mutex, độc giả vẫn có thể thấy trạng thái không nhất quán. Quy ước “mọi truy cập tới trạng thái cần bảo vệ đều theo cùng giao thức” phải được ghi trong **hợp đồng lớp/module**.

## 11. Chuyển tiền an toàn trong một đối tượng dùng chung

Ta thiết kế một ví dụ chỉ có **một tiến trình** và **một đối tượng Ledger**. Một mutex bảo vệ toàn bộ số dư; mỗi lần chuyển phải giữ nguyên tổng tiền.

~~~python
import threading


class Ledger:
    def __init__(self, initial: dict[str, int]) -> None:
        if not initial:
            raise ValueError("Cần ít nhất một tài khoản")
        if any(type(value) is not int or value < 0 for value in initial.values()):
            raise ValueError("Số dư phải là số nguyên không âm")
        self._balances = dict(initial)
        self._initial_total = sum(initial.values())
        self._lock = threading.Lock()

    def transfer(self, source: str, target: str, amount: int) -> bool:
        if type(amount) is not int or amount <= 0:
            raise ValueError("Số tiền chuyển phải là số nguyên dương")
        if source == target:
            raise ValueError("Phải chọn hai tài khoản khác nhau")

        with self._lock:
            if source not in self._balances or target not in self._balances:
                raise KeyError("Tài khoản không tồn tại")
            if self._balances[source] < amount:
                return False

            new_source = self._balances[source] - amount
            new_target = self._balances[target] + amount
            # Mọi kiểm tra ở trên đã hoàn tất. Commit cả hai khi giữ khóa.
            self._balances[source] = new_source
            self._balances[target] = new_target
            return True

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            return dict(self._balances)

    def invariant_holds(self) -> bool:
        with self._lock:
            return (
                all(amount >= 0 for amount in self._balances.values())
                and sum(self._balances.values()) == self._initial_total
            )


ledger = Ledger({"A": 70, "B": 30})
assert ledger.transfer("A", "B", 30) is True
assert ledger.snapshot() == {"A": 40, "B": 60}
assert ledger.transfer("A", "B", 100) is False
assert ledger.invariant_holds()
~~~

### 11.1. Tại sao dùng một lock cho cả hai tài khoản?

Nếu chỉ khóa A khi trừ rồi thả, sau đó khóa B để cộng, một reader có thể thấy tổng tiền giảm ở giữa hai bước. Bởi bất biến **trải qua cả hai tài khoản**, vùng tới hạn phải bảo vệ những phần dữ liệu tham gia bất biến.

### 11.2. Ranh giới của mô hình

Đây là ví dụ học thuật về **số dư nguyên in-memory**, không phải hệ thống ngân hàng. Nó chưa có:

- Lưu bền vững sau crash.
- Giao dịch nhiều tiến trình.
- Nhật ký kiểm toán và quy tắc pháp lý.
- Chống gửi trùng qua mạng.
- Xử lý hạn mức, phí và tiền đa đơn vị.

Muốn bảo toàn số dư qua nhiều API instance và lỗi máy chủ phải dùng **giao dịch lưu trữ phù hợp**, không chỉ mutex trong ứng dụng.

## 12. Điều gì phải được coi là một thao tác?

Một **vùng tới hạn** không bắt buộc tương ứng một hàm, một câu lệnh hoặc một hàng dữ liệu. Nó tương ứng với **ranh giới logic của một thao tác**.

Ví dụ một lần đặt vé gồm:

1. Kiểm tra ghế còn trống.
2. Đánh dấu ghế đã giữ.
3. Ghi mã người giữ ghế.
4. Ghi thời gian hết hạn giữ chỗ.

Nếu hệ thống cho phép tác vụ khác quan sát ở bước 2 nhưng chưa có owner ở bước 3, dữ liệu có thể trở nên khó hiểu hoặc vi phạm bất biến. Cần làm rõ: **một thao tác giữ ghế phải được quan sát như một đơn vị hay có các trạng thái trung gian hợp lệ?**

### 12.1. Trường hợp không cần khóa toàn bộ thuật toán

Tìm đường trong một **snapshot đồ thị bất biến** có thể được nhiều thread thực hiện độc lập. Nếu chỉ có bộ đếm tổng số bài toán đã xử lý cần cập nhật, vùng tới hạn có thể chỉ cần bao quanh bộ đếm.

**Mẹo thiết kế:** xác định rõ phần **đọc dữ liệu bất biến**, phần **tính toán cục bộ**, phần **commit trạng thái dùng chung** để giảm thời gian giữ lock mà vẫn đúng.

## 13. Mutex: đặc điểm, giao thức và giới hạn

**Mutex** (*mutual exclusion lock*) thường đảm bảo chỉ một owner ở vùng được bảo vệ tại một thời điểm. API và cách biểu diễn owner, fairness, timeout hoặc lỗi phụ thuộc ngôn ngữ và hệ điều hành.

### 13.1. Lấy và trả mutex

Một giao thức thông thường:

~~~text
acquire mutex
    đọc trạng thái được bảo vệ
    kiểm tra điều kiện
    cập nhật toàn bộ trạng thái liên quan
release mutex
~~~

Khi nhiều thread cùng cần lock, một thread được vào, thread khác chờ hoặc nhận kết quả lấy khóa thất bại tùy API.

### 13.2. Một mutex có thể bảo vệ nhiều biến

Không nên tự động tạo một mutex cho **mỗi biến**. Hãy nhóm theo **bất biến**:

~~~text
Lock order_state
    bảo vệ: stock, confirmed_orders, next_order_id
    bất biến: stock + confirmed_orders = initial
    bất biến: next_order_id không cấp trùng
~~~

Mặt khác, một khóa toàn cục bảo vệ **mọi dữ liệu không liên quan** có thể làm giảm concurrency. Thiết kế cần tìm độ hạt phù hợp.

### 13.3. Mutex có đảm bảo công bằng FIFO không?

Không phải mọi mutex đều cam kết phục vụ đúng thứ tự chờ. Một luồng có thể phải đợi lâu tùy scheduler và chính sách mutex; vì thế **mutual exclusion không đồng nghĩa starvation-freedom**.

Nếu yêu cầu FIFO hay giới hạn thời gian chờ, phải chọn và kiểm chứng một primitive **có hợp đồng phù hợp**, thay vì mặc định mutex bất kỳ đáp ứng.

### 13.4. Ai được unlock?

Nhiều API mutex có khái niệm **sở hữu bởi luồng** và quy định chỉ owner mới được unlock; một số loại lock hoặc semaphore có ngữ nghĩa khác. Lỗi thả lock không thuộc quyền sở hữu có thể bị báo lỗi hoặc thuộc hành vi không hợp lệ của API.

**Không chuyển một con trỏ tới mutex qua biên API rồi để bên khác unlock nếu hợp đồng không cho phép.**

## 14. Spinlock: chờ bằng cách quay liên tục

**Spinlock** là cơ chế mà bên chờ có thể liên tục thử lấy lock thay vì ngủ/chặn như một mutex có cơ chế block.

~~~text
while lock đang bận:
    thử lại
~~~

Vòng này sử dụng CPU trong lúc chờ. Nó có thể hữu ích khi critical section rất ngắn, đường thực thi không được phép ngủ/block theo môi trường hoặc chi phí ngủ/đánh thức có thể lớn hơn thời gian chờ.

Spin có thể có hại khi owner bị deschedule, lock được giữ qua I/O dài hoặc số luồng tranh chấp rất lớn. **Đoạn trên là pseudo-code:** triển khai spinlock đúng cần primitive atomic và memory ordering phù hợp, không phải vòng đọc một biến thường không đồng bộ.

Một mutex có thể kết hợp quay ngắn rồi ngủ tùy implementation. **Không có quy tắc spinlock luôn nhanh hơn mutex**; phải đo theo số lõi, tải và thời lượng giữ khóa.

## 15. Semaphore không giống mutex

**Semaphore** duy trì một số lượng quyền (*permits*) theo giao thức. **Counting semaphore** có thể cho tối đa k tác vụ đồng thời vượt qua điểm chờ; **binary semaphore** có thể giới hạn một quyền nhưng không nhất thiết có ngữ nghĩa owner giống mutex.

| Primitive | Mục tiêu thường gặp | Điều không tự bảo đảm |
| --- | --- | --- |
| **Mutex** | Bảo vệ critical section độc quyền | Tính đúng logic, fairness tuyệt đối |
| **Semaphore(k)** | Giới hạn số tác vụ dùng tài nguyên đồng thời | Mọi tác vụ trong đó được sửa cùng dữ liệu an toàn |
| **Event/condition** | Thông báo hoặc chờ một điều kiện | Điều kiện vẫn đúng khi tác vụ thức dậy |
| **Atomic variable** | Cập nhật/đọc một giá trị theo memory model | Transaction nhiều biến |

### 15.1. Giới hạn số request đồng thời

~~~python
import threading

limit = threading.BoundedSemaphore(value=3)


def use_connection(work) -> None:
    with limit:
        work()  # Chỉ giới hạn đồng thời, không tự bảo vệ dữ liệu của work.
~~~

Nếu ba luồng cùng sửa **một biến shared** trong `work`, semaphore với ba permit **không tạo mutual exclusion** cho biến đó. Cần giao thức khác, hoặc bỏ chia sẻ dữ liệu.

### 15.2. Semaphore không phải connection pool đầy đủ

Semaphore giới hạn **số quyền sử dụng đồng thời**. Connection pool còn phải quản lý vòng đời, lỗi kết nối, tái sử dụng, timeout và hoàn trả tài nguyên. Không thể coi thêm semaphore là đã xử lý tất cả yêu cầu của pool.

## 16. Condition variable: chờ điều kiện mà không giữ lock

Một **condition variable** hỗ trợ tác vụ chờ một **predicate** trên trạng thái dùng chung thay vì liên tục busy-wait. Điểm cốt lõi là `wait()`:

1. Được gọi khi bên chờ đang **giữ lock liên quan**.
2. **Thả lock và đưa tác vụ vào trạng thái chờ** theo nguyên tử cần thiết của giao thức.
3. Khi được đánh thức, **lấy lại lock trước khi trả về**.
4. Bên chờ phải **kiểm tra lại predicate**.

### 16.1. Vì sao phải dùng vòng `while`?

~~~python
with condition:
    while not predicate():
        condition.wait()
    consume_ready_state()
~~~

Không dùng một lần `if` thay `while` nếu predicate có thể không còn đúng. Có thể có **spurious wakeup** trong những API/môi trường; nhiều consumer có thể cùng được đánh thức nhưng một consumer lấy tài nguyên trước; hoặc trạng thái đã thay đổi trước khi thread chờ giành lại lock.

**Notify nghĩa là “hãy kiểm tra lại điều kiện”**, không phải “điều kiện chắc chắn còn đúng mãi”.

### 16.2. Notify không nhường lock ngay lập tức

Một thread `notify()` khi giữ condition lock; bên được đánh thức có thể phải đợi thread gửi notify **thả lock**. Vì vậy “đã notify” không đồng nghĩa consumer lập tức chạy.

### 16.3. Lost wakeup và giao thức sai

Nếu thread kiểm tra `queue.empty()` **ngoài lock** rồi sau đó mới `wait()`, producer có thể thêm dữ liệu và notify **giữa hai thao tác**. Consumer có nguy cơ bắt đầu đợi **sau tín hiệu**, dù queue đã có dữ liệu.

Giao thức đúng là **kiểm tra predicate và bắt đầu wait dưới cùng condition lock**.

## 17. Ví dụ hàng đợi hữu hạn với Condition

Một hàng đợi có **capacity** giúp tránh dùng vô hạn bộ nhớ. Producer chờ khi queue đầy; consumer chờ khi queue rỗng.

~~~python
from collections import deque
from threading import Condition


class BoundedQueue:
    def __init__(self, capacity: int) -> None:
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacity phải là số nguyên dương")
        self._capacity = capacity
        self._items = deque()
        self._closed = False
        self._cv = Condition()

    def put(self, item) -> None:
        with self._cv:
            while len(self._items) >= self._capacity and not self._closed:
                self._cv.wait()
            if self._closed:
                raise RuntimeError("Queue đã đóng")
            self._items.append(item)
            self._cv.notify_all()

    def get(self):
        with self._cv:
            while not self._items and not self._closed:
                self._cv.wait()
            if not self._items:
                raise EOFError("Queue đã hết dữ liệu")
            item = self._items.popleft()
            self._cv.notify_all()
            return item

    def close(self) -> None:
        with self._cv:
            self._closed = True
            self._cv.notify_all()

    def snapshot(self) -> tuple[int, bool]:
        with self._cv:
            return len(self._items), self._closed
~~~

### 17.1. Các bất biến

\[
0\le \text{len(queue)}\le\text{capacity}.
\]

- `put` chỉ thêm khi còn chỗ và chưa đóng.
- `get` chỉ lấy khi có item.
- Sau `close`, không thêm được item mới.
- Consumer được **lấy hết item còn tồn** sau `close`, rồi `get` báo `EOFError`.
- Mọi thay đổi `_items`/`_closed` được bảo vệ bởi **cùng Condition lock**.

### 17.2. Chọn cách báo EOF rõ ràng

Ví dụ báo EOF bằng exception. Nếu dùng `None` làm sentinel, phải quy định `None` **không thể là dữ liệu hợp lệ**, hoặc dùng một đối tượng sentinel riêng.

### 17.3. Notify-all và notify-one

Ví dụ dùng `notify_all` cho dễ suy luận khi cả producer/consumer có thể đang chờ **trên cùng Condition**. Điều này có thể đánh thức nhiều thread rồi một số phải ngủ lại, tốn chi phí. Thiết kế hiệu năng cao có thể dùng hai Condition hoặc primitive queue đã kiểm chứng.

### 17.4. Ưu tiên primitive thư viện

Python có `queue.Queue(maxsize=...)` với cơ chế đồng bộ giữa các thread. Khi không cần bài tập tự cài đặt, dùng primitive thư viện chuẩn và đọc hợp đồng về close/shutdown theo phiên bản runtime thường an toàn hơn tự viết.

## 18. Reader–writer lock: nhiều reader, một writer

Một số môi trường có **reader–writer lock (RW lock)**:

- Nhiều reader được đọc đồng thời nếu không có writer được phép.
- Writer cần **độc quyền** khi thay đổi dữ liệu.

~~~text
R1 ─┐
R2 ─┼── đọc chung trong pha đọc
R3 ─┘
W  ───── ghi độc quyền trong pha ghi
~~~

### 18.1. Tại sao mutex đơn giản vẫn có thể tốt hơn?

RW lock có chi phí quản lý số reader/writer; nếu vùng tới hạn ngắn hoặc mức tranh chấp thấp, mutex đơn giản có thể nhanh và dễ chứng minh đúng hơn.

### 18.2. Starvation của reader hoặc writer

Chính sách ưu tiên reader có thể khiến writer chờ lâu nếu reader mới liên tục đến. Chính sách ưu tiên writer có thể trì hoãn reader. **Không có fairness chung** cho mọi RW lock; phải kiểm tra API.

### 18.3. Snapshot gồm nhiều trường

Nếu snapshot gồm hai trường liên quan, reader nên giữ **read lock trong toàn bộ phép lấy snapshot**, không phải đọc A rồi thả lock rồi đọc B. Writer có thể thay đổi trạng thái giữa hai lần đọc, khiến snapshot không từng tồn tại ở một thời điểm logic nào.

## 19. Atomic operation và compare-and-swap (CAS)

Một **atomic variable** cung cấp những thao tác có bảo đảm nguyên tử theo ngôn ngữ/runtime, ví dụ **atomic load/store**, **fetch-add** và **compare-and-swap**.

### 19.1. Bộ đếm atomic trong C++

~~~cpp
#include <atomic>

std::atomic<long long> completed_jobs{0};

void job_finished() {
    completed_jobs.fetch_add(1, std::memory_order_relaxed);
}

long long count_jobs() {
    return completed_jobs.load(std::memory_order_relaxed);
}
~~~

`memory_order_relaxed` có thể hợp lý ở đây nếu chỉ cần một **bộ đếm độc lập**, không dùng giá trị bộ đếm làm tín hiệu rằng dữ liệu khác đã sẵn sàng. `fetch_add` đảm bảo tăng nguyên tử trên biến này, nhưng `relaxed` không tạo đồng bộ bổ sung cho các đối tượng khác.

Nếu `completed_jobs == 10` được hiểu là “10 kết quả trong buffer khác đã sẵn sàng để đọc”, đoạn này **không đủ** để đảm bảo công bố bộ nhớ.

### 19.2. CAS kiểm tra và ghi nguyên tử

~~~text
old = atomic_load(state)
new = compute(old)
CAS(state, expected=old, desired=new)
    nếu state vẫn bằng old -> ghi new và báo thành công
    nếu state đã đổi       -> thất bại, đọc lại hoặc xử lý xung đột
~~~

CAS cho phép xây một số thuật toán không dùng mutex truyền thống, nhưng vẫn cần suy luận chặt về **tiến độ, memory ordering và thu hồi bộ nhớ**.

### 19.3. Vấn đề ABA

Thread A đọc trạng thái `A`. Thread B thay `A → B → A`. Khi A thử CAS, giá trị lại bằng `A`, nên CAS có thể thành công dù trạng thái đã thay đổi ở giữa. Đây là **ABA problem**; một số giải pháp dùng **version tag**, hazard pointers hoặc cơ chế epoch reclamation tùy thuật toán.

**Lock-free không có nghĩa miễn nhiễm lỗi lifetime.** Một thuật toán CAS sai có thể tạo use-after-free hoặc lost update khó phát hiện hơn mutex thông thường.

## 20. C++: mutex và tính đúng theo mô hình bộ nhớ

~~~cpp
#include <cstdint>
#include <mutex>

class SafeCounter {
private:
    std::mutex mu_;
    std::int64_t value_ = 0;

public:
    void increment() {
        std::lock_guard<std::mutex> guard(mu_);
        ++value_;
    }

    std::int64_t snapshot() {
        std::lock_guard<std::mutex> guard(mu_);
        return value_;
    }
};
~~~

`std::lock_guard` lấy khóa lúc tạo và thả khi hết scope. Khi stack unwinding vì exception theo ngữ nghĩa C++, guard vẫn thả mutex. **Điều đó không tự rollback** thay đổi dữ liệu đã ghi trước exception.

### 20.1. Data race trong C++ là lỗi ngữ nghĩa

Hai thread truy cập **cùng vị trí nhớ** mà ít nhất một bên ghi, các thao tác không nguyên tử và không có quan hệ đồng bộ phù hợp có thể tạo **data race**, dẫn tới **undefined behavior** theo mô hình bộ nhớ C++.

Không suy rằng kết quả “chỉ sai vài đơn vị” hoặc “CPU x86 có lệnh ghi atomic” nên mã C++ không đồng bộ vẫn hợp lệ.

### 20.2. Atomic không bảo vệ bất biến trải nhiều trường

Nếu A và B là hai `std::atomic<int>` riêng lẻ, mỗi phép load/store là atomic nhưng reader đọc A rồi B có thể thấy hai thời điểm khác nhau. Điều đó không tự đảm bảo bất biến **A + B = constant** dưới một snapshot. Có thể dùng mutex chung, trạng thái bất biến được thay nguyên tử hoặc thuật toán đã chứng minh.

## 21. Reentrant lock và lời gọi lồng nhau

Một **recursive/reentrant lock** cho phép cùng luồng lấy lại cùng khóa theo cơ chế của primitive. Ví dụ `threading.RLock`:

~~~python
import threading


class CheckedCounter:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._value = 0

    def increment(self) -> None:
        with self._lock:
            self._value += 1
            self._validate()

    def _validate(self) -> None:
        with self._lock:
            assert self._value >= 0
~~~

Với `RLock`, lời gọi `increment() → _validate()` có thể lấy cùng lock lần nữa **trong cùng thread** mà không tự deadlock chỉ vì lấy lại lock đó.

### 21.1. Vì sao không luôn dùng RLock?

RLock có ngữ nghĩa phức tạp và overhead tùy runtime; đôi khi nó che giấu thiết kế lớp khó hiểu. Nên cân nhắc tách **hàm public lấy lock** và **hàm private có hợp đồng caller đã giữ lock**, không tự lấy lại. Giao thức như vậy thường dễ chứng minh hơn.

### 21.2. Self-deadlock với mutex không reentrant

~~~text
Thread A: acquire L
    gọi helper cũng acquire L
    helper chờ L do A đang giữ
    A không thể thả L trước khi helper trả về
~~~

Nếu lock không hỗ trợ reentrancy và không có timeout/ngoại lệ phá vòng chờ, đây là **tự deadlock**.

## 22. Deadlock: chờ nhau không thể tiến triển

**Deadlock** là tình huống một tập tác vụ không thể tiến triển vì mỗi tác vụ đang chờ tài nguyên/điều kiện phụ thuộc vào tác vụ khác trong tập.

~~~text
Thread A: giữ Lock X, cần Lock Y
Thread B: giữ Lock Y, cần Lock X
~~~

~~~mermaid
flowchart LR
    A["Thread A giữ X"] -->|"Chờ Y"| B["Thread B giữ Y"]
    B -->|"Chờ X"| A
~~~

### 22.1. Bốn điều kiện Coffman trong mô hình cổ điển

1. **Mutual exclusion**: tồn tại tài nguyên không thể cùng chia sẻ.
2. **Hold and wait**: giữ tài nguyên này trong lúc chờ tài nguyên khác.
3. **No preemption**: không thể tự động thu hồi tài nguyên đã được giữ.
4. **Circular wait**: tồn tại chu trình chờ giữa các tác vụ.

Muốn phòng tránh deadlock trong mô hình, cần thiết kế để **phá ít nhất một điều kiện** phù hợp. Kỹ thuật thực tế thường là quy định **thứ tự lấy khóa thống nhất**.

### 22.2. Thứ tự lấy khóa toàn cục

Nếu mọi đường mã lấy khóa **X trước Y** thì không thể có thread giữ Y rồi đợi X, **miễn là mọi bên thực sự tuân thủ** quy tắc đó.

Các chiến lược khác: dùng một lock cho nhiều trường cùng bất biến; dùng `try_lock` với nhả và retry/backoff; tránh giữ lock khi gọi callback không biết trước; hoặc tận dụng transaction đúng phạm vi.

### 22.3. Timeout không tự giải quyết tính đúng

`acquire(timeout=...)` có thể giúp tránh đợi vô thời hạn, nhưng khi thất bại chương trình phải **rollback, trả lock đang giữ, báo lỗi hoặc retry an toàn**. Nếu cứ thử lại và hai bên liên tục xung đột, chương trình có thể rơi vào **livelock**.

## 23. Chuyển tiền với hai mutex và thứ tự khóa cố định

Nếu mỗi tài khoản có mutex riêng, chuyển tiền phải khóa **cả nguồn và đích**. Nếu A→B lấy A trước B nhưng B→A lấy B trước A, hai thread có thể deadlock.

Một cách minh họa là **xếp theo ID tài khoản bất biến và duy nhất**:

~~~python
import threading


class Account:
    def __init__(self, account_id: str, balance: int) -> None:
        if not account_id:
            raise ValueError("ID phải khác rỗng")
        if type(balance) is not int or balance < 0:
            raise ValueError("balance phải là số nguyên không âm")
        self.id = account_id
        self.balance = balance
        self.lock = threading.Lock()


def transfer_between(
    source: Account, target: Account, amount: int
) -> bool:
    if source is target or source.id == target.id:
        raise ValueError("Cần hai tài khoản với ID khác nhau")
    if type(amount) is not int or amount <= 0:
        raise ValueError("amount phải là số nguyên dương")

    first, second = sorted((source, target), key=lambda a: a.id)
    with first.lock:
        with second.lock:
            if source.balance < amount:
                return False
            source.balance -= amount
            target.balance += amount
            return True
~~~

**Hợp đồng bắt buộc:**

- Các `Account.id` là **duy nhất và bất biến**.
- Mọi đường ghi/đọc nhiều trường `balance` đều tham gia cùng giao thức khóa.
- Không nơi nào giữ khóa rồi gọi hàm khác lấy theo thứ tự ngược.
- Các thao tác số nguyên in-memory ở ví dụ không chứa I/O hoặc lỗi nghiệp vụ phát sinh sau khi bắt đầu ghi.

### 23.1. Snapshot tổng tiền cũng cần đồng bộ

Nếu đọc balance A dưới khóa A rồi thả trước khi đọc B dưới khóa B, chương trình có thể thu về **hai thời điểm khác nhau**. Muốn xác nhận tổng tiền tại **một thời điểm logic**, reader phải lấy các lock liên quan **theo cùng thứ tự**, hoặc dùng snapshot/version/transaction có bảo đảm tương đương.

### 23.2. Không áp dụng trực tiếp qua nhiều process

Nếu tài khoản được cập nhật từ nhiều API instance, mutex của từng object trong Python **không có hiệu lực trên process khác**. Khi đó bất biến phải được bảo vệ ở **lớp lưu trữ/giao thức chia sẻ**.

## 24. Deadlock, livelock, starvation và priority inversion

| Hiện tượng | Bản chất | Ví dụ |
| --- | --- | --- |
| **Deadlock** | Các tác vụ không thể tiến triển vì vòng phụ thuộc/chờ | A giữ X chờ Y, B giữ Y chờ X |
| **Livelock** | Các tác vụ vẫn liên tục thử nhưng không hoàn tất việc hữu ích | Cả hai cùng nhả khóa rồi cùng thử lại mãi |
| **Starvation** | Một tác vụ bị trì hoãn vô hạn hoặc quá lâu | Writer không giành được lock vì reader mới liên tục vào |
| **Priority inversion** | Tác vụ ưu tiên cao bị trì hoãn do tài nguyên bởi tác vụ ưu tiên thấp giữ | H chờ khóa của L, M tranh CPU làm L chậm thả |

### 24.1. Livelock do “nhường nhau” lặp lại

Hai thread gặp xung đột, cùng nhả lock và thử lại **đúng cùng nhịp**, rồi lại xung đột. Cả hai vẫn hoạt động nhưng hệ thống không tạo tiến độ. **Backoff** phù hợp có thể giảm xác suất xung đột lặp lại, song không phải chứng minh tiến độ trong mọi trường hợp.

### 24.2. Priority inheritance

Khi L ưu tiên thấp giữ mutex mà H ưu tiên cao cần, một cơ chế **priority inheritance** có thể tạm nâng ưu tiên hiệu dụng của L để L sớm chạy tiếp và thả khóa. Nó không tự giải quyết deadlock, mọi dạng blocking hoặc tính đúng dữ liệu; còn phụ thuộc scheduler và primitive được hỗ trợ.

### 24.3. Safety khác liveness

- **Safety**: “trạng thái xấu không được xảy ra”, ví dụ không được xác nhận hai vé trên một chỗ.
- **Liveness/progress**: “công việc hữu ích cuối cùng có thể hoàn thành” dưới những giả định về lịch và lỗi.

Một thuật toán giữ bất biến rất chắc nhưng làm một luồng đợi mãi có thể đạt safety nhưng kém liveness. Ngược lại, một thuật toán chạy rất nhanh mà mất đơn hàng **không đạt safety**.

## 25. Async lock và những điểm `await`

Nhiều coroutine trên một event loop có thể chia sẻ `dict`/object và thay lượt khi `await`.

~~~python
import asyncio


class AsyncInventory:
    def __init__(self, stock: int) -> None:
        if type(stock) is not int or stock < 0:
            raise ValueError("stock không hợp lệ")
        self._stock = stock
        self._lock = asyncio.Lock()

    async def reserve_one(self) -> bool:
        async with self._lock:
            if self._stock == 0:
                return False
            self._stock -= 1
            return True


async def demo() -> None:
    inventory = AsyncInventory(1)
    a, b = await asyncio.gather(
        inventory.reserve_one(),
        inventory.reserve_one(),
    )
    assert sorted((a, b)) == [False, True]


# Khi tự chạy ở file Python:
# asyncio.run(demo())
~~~

Vùng cập nhật mẫu **không có `await` bên trong**, nên hai coroutine trong cùng event loop đơn luồng cũng không xen vào ở giữa những lệnh thông thường; lock ở đây làm **giao thức đồng bộ rõ** nếu lớp mở rộng có điểm nhường.

### 25.1. `asyncio.Lock` không bảo vệ thread/process khác

`asyncio.Lock` dành cho tác vụ bất đồng bộ trong event loop, **không phải mutex thread-safe hoặc process-safe** tổng quát. Nếu thread hoặc process khác cũng sửa trạng thái, phải có cơ chế thích hợp ở tầng chia sẻ đó.

### 25.2. Có nên giữ lock qua I/O bất đồng bộ?

~~~python
# Pseudo-code, KHÔNG phải đề xuất để áp dụng máy móc:
# async with lock:
#     await external_api_call()
#     update_local_state()
~~~

Giữ lock qua `await` có thể cần trong một thiết kế nhất định, nhưng cũng có thể tạo **head-of-line blocking**, rủi ro cancel/timeout và khó bảo đảm tiến độ. Và lock nội bộ **không tạo transaction phân tán** đối với API bên ngoài.

Một hướng thiết kế khác là:

1. Tạo trạng thái “đang xử lý” hoặc **version token** trong vùng khóa.
2. Thả khóa rồi thực hiện I/O nếu hợp đồng cho phép.
3. Lấy lại khóa và **kiểm tra version/điều kiện** trước khi commit.

Không được chuyển I/O ra ngoài lock rồi bỏ qua việc dữ liệu có thể thay đổi trong lúc chờ.

## 26. Message passing và dữ liệu bất biến

Một phương án giảm nhu cầu mutex là **không chia sẻ dữ liệu có thể sửa đổi**:

- Dùng **immutable snapshot** cho nhiều tác vụ chỉ đọc.
- **Chuyển quyền sở hữu** để chỉ một worker sửa một object tại một thời điểm.
- Gửi **message** tới một owner giữ trạng thái, thay vì cho mọi thread sửa trực tiếp.

~~~mermaid
flowchart LR
    A["Worker A"] -->|"Reserve"| Q["Queue thông điệp"]
    B["Worker B"] -->|"Reserve"| Q
    Q --> O["Inventory owner xử lý tuần tự"]
    O --> S["Stock và confirmed orders"]
~~~

### 26.1. Queue có đồng bộ giữa thread

~~~python
from queue import Queue
from threading import Thread


events = Queue()
results = []


def worker() -> None:
    while True:
        item = events.get()
        try:
            if item is None:  # Sentinel đóng queue theo hợp đồng.
                return
            results.append(item * 2)
        finally:
            events.task_done()


thread = Thread(target=worker)
thread.start()

for value in (1, 2, 3):
    events.put(value)
events.join()
events.put(None)
thread.join()
assert results == [2, 4, 6]
~~~

Có **một consumer**, nên `results` chỉ có một writer; main thread chỉ đọc kết quả **sau join**. `queue.Queue` đồng bộ **thao tác queue**, không tự bảo vệ mọi dữ liệu mà worker sửa bên ngoài queue.

### 26.2. Channel không tự sao chép object

Channel trong Go/Rust và những runtime khác có thể làm giao thức truyền thông rõ hơn. Nhưng nếu gửi **con trỏ tới cùng đối tượng có thể sửa**, vẫn phải suy luận về ownership và synchronization.

Trong Rust, `Arc<Mutex<T>>` có thể chia sẻ ownership và bảo vệ truy cập T bằng mutex; nó **không ngăn mọi deadlock hoặc lỗi nghiệp vụ**. Trong Go, mutex và channel đều là công cụ hợp lệ; lựa chọn theo cách **trạng thái và thông điệp** được tổ chức.

## 27. Khóa có phạm vi hiệu lực: thread, process, database và cluster

Một câu hỏi bắt buộc trước khi chọn lock: **những bên nào có thể cập nhật dữ liệu, và chúng có cùng nhìn thấy cơ chế khóa này không?**

| Tầng | Ví dụ trạng thái chung | Cơ chế có thể phù hợp |
| --- | --- | --- |
| Nhiều thread trong **một process** | Object, list, dict trong RAM | Mutex/atomic/queue của runtime |
| Nhiều process **cùng máy** | Shared memory, file dùng chung | IPC, process-shared synchronization, khóa file đúng hợp đồng |
| Nhiều API instance | Bản ghi trong DB | DB transaction, điều kiện cập nhật, constraint |
| Nhiều máy qua mạng | Job, lease, tài nguyên phân tán | Giao thức nhất quán, fencing, idempotency, transaction phù hợp |

### 27.1. Mutex Python không phải mutex của cả cluster

Nếu máy chủ A và B đều chạy cùng mã:

~~~python
lock = threading.Lock()
~~~

thì chúng tạo **hai lock khác nhau** trong **hai không gian nhớ khác nhau**. A lấy lock của A **không cấm** B cập nhật cùng hàng DB.

Đây là lỗi thường gặp khi chuyển một ứng dụng chạy một process sang nhiều worker process hoặc autoscaling nhiều máy. Code nghiệp vụ nhìn như không đổi, nhưng **ranh giới đồng bộ đã thay đổi**.

### 27.2. Khóa file cũng có phạm vi và ngữ nghĩa riêng

Một số OS hỗ trợ khóa file hoặc vùng byte; chúng có thể là **advisory locks** (bên khác phải tự tuân thủ) hoặc có các đặc tính đặc biệt tùy hệ. Không được mặc định khóa file hoạt động giống nhau trên Windows, Linux, NFS và mọi filesystem.

Khi tính đúng phụ thuộc vào khóa file, phải kiểm chứng **API, filesystem, phạm vi tiến trình và hành vi khi crash**.

## 28. Ràng buộc dữ liệu phải được thực thi ở nơi mọi writer gặp nhau

Nếu hàng tồn kho được lưu trong DB và có nhiều API instance, kiểm tra `available > 0` bằng một `SELECT` rồi mới `UPDATE` **riêng rẽ, không có giao thức transaction/conditional update**, dễ tạo race.

### 28.1. Cách không an toàn: check rồi act qua hai yêu cầu

~~~sql
-- Pseudocode SAI nếu hai bước không được đồng bộ phù hợp.
SELECT available FROM inventory WHERE sku = :sku;
-- Ứng dụng thấy available=1 và cho rằng còn hàng.
UPDATE inventory SET available = 0 WHERE sku = :sku;
~~~

Hai transaction có thể cùng đọc `1` rồi cùng ghi `0`, báo hai đơn thành công.

### 28.2. Conditional update nguyên tử theo cơ chế DB

Trong một RDBMS có hỗ trợ cú pháp tương ứng như PostgreSQL, có thể dùng:

~~~sql
UPDATE inventory
SET available = available - 1
WHERE sku = :sku
  AND available > 0
RETURNING available;
~~~

Một `UPDATE` có điều kiện trong DB phù hợp cho phép hàng được cập nhật **chỉ khi điều kiện vẫn thỏa dưới cơ chế concurrency control của DB**. Ứng dụng kiểm tra số hàng được trả về hoặc số hàng bị ảnh hưởng:

- **Một hàng**: trừ thành công.
- **Không hàng nào**: không có hàng phù hợp hoặc hết hàng theo điều kiện.

**Lưu ý:** không phải mọi DB hoặc driver có cùng cú pháp `RETURNING`; cú pháp minh họa theo PostgreSQL. Phải dựa vào **isolation, locking và semantics thực của engine**.

### 28.3. Cập nhật kho và tạo đơn phải cùng transaction

Nếu trừ tồn kho thành công nhưng `INSERT orders` thất bại, hệ thống không được làm mất một đơn vị hàng. Có thể dùng transaction:

~~~sql
BEGIN;

UPDATE inventory
SET available = available - 1
WHERE sku = :sku AND available > 0
RETURNING available;

-- Ở tầng ứng dụng: nếu UPDATE không trả hàng, ROLLBACK.
-- Chỉ khi UPDATE thành công:
INSERT INTO reservations(request_id, sku)
VALUES (:request_id, :sku);

COMMIT;
~~~

Đoạn này là **kịch bản SQL và nhánh điều khiển ở tầng ứng dụng**, không phải script SQL tự chạy hoàn chỉnh: ứng dụng phải **ROLLBACK** nếu UPDATE không có hàng hoặc INSERT lỗi; chỉ commit khi mọi bước thành công.

Có thể tăng bảo vệ bằng:

- `CHECK (available >= 0)` trên schema phù hợp.
- `UNIQUE(request_id)` để chống ghi trùng theo khóa idempotency.
- Foreign key và các constraint đúng miền nghiệp vụ.
- Kiểm thử transaction rollback, retry và crash.

### 28.4. Constraint là lớp phòng vệ cuối

Mutex trong API giúp tổ chức mã; constraint ở DB ngăn một số trạng thái không hợp lệ **ngay cả khi có đường cập nhật khác**. Tuy nhiên một `CHECK` chỉ nhìn từng hàng không tự bảo vệ mọi bất biến **xuyên bảng** hoặc hiệu ứng ngoài DB.

**Đặt bất biến tại lớp có khả năng bảo đảm nó trước mọi writer liên quan.**

## 29. Giao dịch DB và tính nhất quán nhiều hàng

Chuyển tiền từ A sang B trong DB là ví dụ cần cập nhật **hai hàng** theo một đơn vị:

~~~text
BEGIN TRANSACTION
    kiểm tra A, B hợp lệ
    kiểm tra A đủ tiền
    trừ A
    cộng B
    ghi ledger
COMMIT
~~~

Nếu lỗi trước commit, transaction phải **rollback** theo bảo đảm DB tương ứng; nếu commit thành công, các thay đổi liên quan phải cùng thuộc kết quả giao dịch theo hợp đồng.

### 29.1. Row locks và thứ tự khóa

Trong DB hỗ trợ row-level locking, có thể khóa các hàng liên quan **theo ID nhất quán** để giảm khả năng deadlock. Ví dụ khái niệm:

~~~sql
BEGIN;
-- Khóa tài khoản có ID nhỏ hơn trước.
SELECT balance FROM accounts WHERE id = :smaller_id FOR UPDATE;
SELECT balance FROM accounts WHERE id = :larger_id  FOR UPDATE;
-- Ứng dụng kiểm tra giá trị và thực hiện UPDATE theo hợp đồng.
-- Nếu lỗi: ROLLBACK. Nếu mọi bước thành công: COMMIT.
~~~

Mã không trình bày đầy đủ quy tắc kiểm tra tiền tệ, kiểu số và rollback; mục tiêu là cho thấy **thứ tự lấy lock DB cần được thống nhất**.

### 29.2. Isolation level có ảnh hưởng gì?

Một số mức cô lập thường gặp trong hệ quan hệ gồm:

- **Read Committed**: thường ngăn đọc dữ liệu chưa commit, nhưng có thể có những hiện tượng khác tùy engine và truy vấn.
- **Repeatable Read**: bổ sung bảo đảm về quan sát lặp lại theo đặc tả engine; không suy rằng mọi DB có cùng định nghĩa hoặc cùng cách chống phantom/serialization anomaly.
- **Serializable**: hướng tới kết quả tương đương một lịch tuần tự theo ngữ nghĩa của DB; engine có thể **từ chối/abort transaction** khi phát hiện xung đột, khiến ứng dụng phải retry hợp lệ.

Không phải cứ viết `BEGIN/COMMIT` là đã loại bỏ tất cả race nghiệp vụ. Phải chọn **isolation, lock, điều kiện cập nhật và constraint** sao cho bảo vệ đúng bất biến.

### 29.3. Lost update và write skew

**Lost update**: hai thao tác ghi đè một kết quả dựa trên giá trị cũ.

**Write skew**: hai transaction đọc một bất biến liên quan nhiều hàng, rồi mỗi transaction cập nhật **hàng khác nhau**, khiến tổng thể vi phạm bất biến dù không cùng ghi một hàng. Ví dụ tối thiểu phải có ít nhất một bác sĩ trực; hai bác sĩ đang trực cùng thấy “người kia vẫn trực”, mỗi người đánh dấu mình nghỉ.

~~~text
Ban đầu: doctor A = on, doctor B = on
T1 đọc A=on, B=on; quyết định cho A nghỉ
T2 đọc A=on, B=on; quyết định cho B nghỉ
T1 ghi A=off
T2 ghi B=off
Kết quả: không ai trực
~~~

Row lock chỉ trên hàng **mỗi transaction sẽ ghi** không nhất thiết bảo vệ bất biến **“ít nhất một hàng đang on”**. Cần cơ chế cô lập hoặc ràng buộc dữ liệu phù hợp với bất biến nhiều hàng.

### 29.4. Crash và durability

Mutex trong RAM không khiến transaction sống qua việc process bị kill. DB có cơ chế commit/log/durability riêng, nhưng **lưu bền vững** và **tính nhất quán ngoài DB** (như gửi email hay publish message) là hai vấn đề khác nhau. Đừng gộp một HTTP call bên ngoài vào transaction rồi kỳ vọng DB tự rollback được dịch vụ ngoài.

## 30. TOCTOU: kiểm tra một lần, dùng sau khi trạng thái đã đổi

**Time of Check to Time of Use (TOCTOU)** là họ lỗi xảy ra khi một điều kiện được kiểm tra, sau đó trạng thái có thể thay đổi **trước khi hành động dựa trên điều kiện**.

Ví dụ:

~~~text
A: Kiểm tra file thuộc đúng chủ sở hữu
B: Thay thế path/symlink hoặc thay tài nguyên đích
A: Mở file dựa vào kết quả kiểm tra cũ
~~~

Đây không chỉ là race ở bộ đếm. Nó có thể trở thành **lỗ hổng bảo mật** nếu đối tượng kiểm tra và đối tượng sử dụng không còn là một thực thể như dự định.

### 30.1. Không phải lúc nào thêm mutex trong app cũng đủ

Nếu thread/process/đối tượng bên ngoài có thể thay filesystem hoặc DB mà **không tham gia mutex của app**, khóa nội bộ không ngăn được TOCTOU.

Giải pháp thường đi theo hướng:

- Dùng API hệ điều hành **thao tác trực tiếp trên handle** có quan hệ với đối tượng đã mở.
- Dùng **conditional update** hoặc transaction của DB thay vì kiểm tra rồi ghi tách rời.
- Dùng **version token/compare-and-swap** ở tài nguyên có hỗ trợ.
- Giới hạn quyền và tránh truy cập path không tin cậy theo cách mơ hồ.

### 30.2. Recheck không luôn đủ

Kiểm tra lại ngay trước khi ghi vẫn có thể để lại **một khoảng** mà trạng thái đổi tiếp. Muốn bảo đảm, thao tác kiểm tra và sử dụng phải được **gộp thành hành động có ngữ nghĩa nguyên tử** hoặc được bảo vệ bằng cơ chế mà **mọi writer liên quan** cùng phải tuân thủ.

## 31. Phân tán: distributed lock, lease và fencing token

Trong hệ nhiều máy, một số dịch vụ sử dụng **distributed lock** hoặc **lease** để chỉ một worker được phép xử lý tài nguyên trong một khoảng thời gian. Nhưng sự cố mạng, tiến trình bị pause và clock tạo ra những trường hợp khó:

~~~text
Worker A được cấp lease, bắt đầu xử lý
A bị pause rất lâu
Lease của A hết hạn
Worker B lấy lease mới và ghi dữ liệu
A thức dậy, tưởng mình còn quyền và ghi dữ liệu cũ
~~~

**Lease hết hạn không tự ngăn worker cũ tiếp tục thực hiện hành động**, nếu tài nguyên đích không kiểm tra quyền còn hợp lệ ở thời điểm ghi.

### 31.1. Fencing token

Một giải pháp trong hệ phù hợp là mỗi lần cấp quyền sở hữu mới có một **token tăng đơn điệu**:

~~~text
A nhận token 41
Lease của A hết hạn
B nhận token 42
Tài nguyên đích chấp nhận token 42
A gửi yêu cầu muộn với token 41
Tài nguyên đích TỪ CHỐI token 41
~~~

Điểm quan trọng: **chính tài nguyên đích phải kiểm tra token** theo giao thức đáng tin; chỉ có một số token trong app mà phía ghi không xác minh thì không bảo vệ được.

### 31.2. Những giới hạn cần ghi rõ

- Distributed lock không tự bảo đảm **durability** hay toàn vẹn của mọi side effect.
- Khi mạng phân vùng, không thể giả định mọi worker đều nhìn thấy cùng trạng thái tức thì.
- Clock và timeout phải được thiết kế theo hợp đồng; không suy “hết 30 giây thì mọi process cũ chắc chắn đã dừng”.
- Một leader hoặc lease có thể giúp điều phối, nhưng giao thức tính đúng còn phụ thuộc **fencing, transaction, idempotency và dữ liệu đích**.

### 31.3. Khi nào không cần distributed lock?

Nếu nhu cầu là giữ một cột stock không âm, một **conditional UPDATE trong DB** có thể trực tiếp bảo vệ bất biến với ít thành phần hơn. Dùng distributed lock cho mọi hành động có thể làm tăng độ phức tạp mà **không bổ sung bảo đảm cần thiết**.

## 32. Retry, idempotency và thông điệp được gửi trùng

Trong mạng, client có thể timeout dù server đã ghi thành công. Nếu client retry, một yêu cầu nghiệp vụ có thể đến **nhiều lần**.

### 32.1. Idempotency key

Một thiết kế đặt hàng có thể nhận `request_id` duy nhất:

~~~text
Request: reserve(sku="BOOK1", request_id="REQ-123")
Server:
    nếu request_id đã có kết quả -> trả lại kết quả trước
    nếu chưa có -> cố tạo reservation trong transaction
    lưu request_id và kết quả cùng giao thức bền vững
~~~

Cơ chế phải chống được trường hợp **hai request cùng ID tới đồng thời**; kiểm tra “ID chưa có” rồi insert ở hai lần riêng biệt **không đủ**. Constraint unique và transaction hoặc primitive lưu trữ có khả năng tương ứng thường là phần quan trọng.

### 32.2. Idempotency khác mutual exclusion

- **Mutual exclusion**: ngăn hai tác vụ cùng thao tác trên vùng trạng thái theo giao thức.
- **Idempotency**: gửi lại cùng yêu cầu **không gây side effect thêm** ngoài một lần thành công logic.
- **Durability**: kết quả đã commit được lưu theo bảo đảm được hứa.
- **Exactly-once effect**: một mục tiêu ứng dụng phức tạp hơn phát thông điệp “exactly once”, cần nói rõ **ranh giới hiệu ứng và điều kiện lỗi**.

Một mutex in-memory không khiến request đã xử lý được nhớ lại sau khi server restart.

### 32.3. Transactional outbox

Nếu một thao tác cần vừa ghi DB vừa gửi message, có thể ghi **event vào bảng outbox trong cùng DB transaction** với dữ liệu nghiệp vụ, sau đó một worker phát event ra broker. Consumer cần xử lý retry/idempotency vì event có thể bị gửi lại.

Outbox giúp thu hẹp vấn đề “DB đã commit nhưng publish chưa thành công”, **không tự đảm bảo** mọi consumer xử lý chính xác một lần.

## 33. Chi phí khóa: contention, thời gian giữ lock và Amdahl

Khóa giúp tính đúng, nhưng có chi phí:

- Nhiều luồng chờ cùng một lock (**contention**).
- Kernel/runtime có thể thực hiện block/wakeup hoặc spin.
- Cache line của trạng thái khóa di chuyển giữa các core.
- Critical section dài tạo **head-of-line blocking**.
- Số lần chuyển ngữ cảnh, cache miss và scheduler delay có thể tăng.

### 33.1. Luật Amdahl

Trong mô hình lý tưởng nếu phần công việc tuần tự chiếm tỷ lệ s và phần còn lại song song hóa hoàn hảo trên N worker:

\[
S(N)\le\frac{1}{s+\frac{1-s}{N}}.
\]

Với \(s=0{,}2\) và \(N=8\):

\[
S(8)\le\frac{1}{0{,}2+0{,}8/8}=\frac{10}{3}\approx3{,}33.
\]

Tám worker không tự tạo tăng tốc 8 lần vì **20% công việc tuần tự** giới hạn khả năng tăng tốc. Lock contention, I/O và overhead còn có thể làm thực tế **thấp hơn giới hạn lý tưởng**.

### 33.2. Critical section ngắn không bảo đảm hết contention

Nếu 100 luồng liên tục lấy cùng một lock để tăng bộ đếm, mỗi lần giữ khóa rất ngắn nhưng **tần suất** cực cao có thể tạo cache contention. Có thể cân nhắc:

- Bộ đếm atomic phù hợp nếu chỉ cần một biến độc lập.
- **Sharded counters** rồi tổng hợp định kỳ.
- Gom nhiều cập nhật thành **batch**.
- Cho mỗi worker giữ trạng thái cục bộ rồi merge có hợp đồng.

Không nên tối ưu bỏ khóa khi chưa đo và chưa chứng minh bất biến còn được bảo vệ.

### 33.3. Granularity của lock

| Thiết kế | Lợi ích | Rủi ro |
| --- | --- | --- |
| Một global lock | Dễ hiểu, dễ bảo vệ bất biến nhiều trường | Tăng contention khi dữ liệu độc lập |
| Lock theo object/shard | Nhiều cập nhật độc lập có thể song song | Thứ tự khóa, snapshot nhiều shard phức tạp |
| RW lock | Nhiều reader có thể chạy cùng lúc | Overhead, starvation, upgrade khó |
| Atomic/copy-on-write | Có thể giảm khóa cho một số workload | Memory ordering, lifetime và chi phí sao chép |

**Chọn độ hạt theo ranh giới bất biến**, không theo sở thích cá nhân với lock to hay nhỏ.

### 33.4. False sharing

Hai biến không liên quan nằm **cùng cache line** có thể tạo tranh chấp cache khi hai core liên tục ghi chúng, dù mỗi thread chỉ sửa biến của mình. Đây là **false sharing**.

Có thể tối ưu bằng bố trí dữ liệu và padding theo nền tảng khi profiling chứng minh cần; không nên thêm padding khắp nơi vì nó tăng RAM và có thể làm locality cho đọc tuần tự kém hơn.

## 34. Kiểm thử tính đúng của chương trình đồng thời

Đặc điểm khó của lỗi cạnh tranh là **không phải mọi lần chạy đều tái hiện cùng interleaving**. Một chương trình chạy đúng 1.000 lần vẫn có thể sai lần thứ 1.001 khi scheduler, tải, CPU hoặc dữ liệu khác đi.

### 34.1. Bắt đầu từ một bất biến đo được

Ví dụ hệ thống đặt chỗ ban đầu có `initial_stock = 100`:

\[
\text{remaining}+\text{unique\_confirmed}=100.
\]

Với mô hình không hủy đơn hoặc bổ sung hàng, những điều kiện cần kiểm tra sau mọi batch yêu cầu gồm:

- `0 <= remaining <= 100`.
- `unique_confirmed <= 100`.
- Không có hai xác nhận cho cùng một `request_id`.
- Tổng tồn kho + xác nhận bằng số hàng ban đầu.
- Mỗi request được gán **một kết quả nghiệp vụ** theo idempotency contract.

Kiểm tra **chỉ remaining không âm** không phát hiện được ví dụ hai đơn cùng thấy chỗ cuối.

### 34.2. Kiểm thử interleaving có chủ đích

Dùng công cụ đồng bộ thử nghiệm như `Barrier`, `Event` hoặc hook có kiểm soát để dừng hai thread ở những điểm:

1. Trước khi đọc trạng thái.
2. Sau khi đọc nhưng trước khi ghi.
3. Trước commit và sau commit.
4. Trước khi thả lock và trước khi lấy lại.

Mục tiêu là tạo **những lịch thực thi bất lợi cụ thể** thay vì dựa vào `sleep` với thời lượng may rủi.

**Không đặt Barrier bất hợp lý bên trong mutex** khi barrier đợi hai thread cùng vào: thread đầu giữ mutex và đợi thread thứ hai, nhưng thread thứ hai không lấy được mutex, gây deadlock của bài test.

### 34.3. Stress test không thay thế chứng minh đúng

Chạy nhiều luồng và lặp nhiều lần rất hữu ích để phát hiện lỗi, nhưng:

- Không bao phủ mọi lịch thực thi.
- Tạo tải quá lớn có thể che giấu một số lịch hiếm.
- Một kết quả PASS không chứng minh absence of races.
- Thay core count, seed, runtime, compiler optimization có thể làm lỗi biểu hiện khác.

Nên kết hợp **lý luận về bất biến**, kiểm thử liên tục, sanitizer và giám sát thực tế.

### 34.4. ThreadSanitizer và các công cụ khác

| Công cụ/phương pháp | Hỗ trợ điều tra | Giới hạn |
| --- | --- | --- |
| **ThreadSanitizer (TSan)** cho môi trường hỗ trợ | Một số data race ở mức bộ nhớ/runtime được instrument | Không chứng minh mọi race nghiệp vụ; có overhead |
| **AddressSanitizer (ASan)** | Một số lỗi truy cập bộ nhớ như use-after-free | Không thay thế phân tích concurrent correctness |
| **Model checking/schedule exploration** | Khám phá nhiều interleaving cho mô hình nhỏ | Giới hạn bởi trạng thái và mô hình |
| **Race detector chuyên biệt của ngôn ngữ** | Phát hiện race theo khả năng công cụ | Không phải mọi ngôn ngữ/runtime giống nhau |
| **DB concurrency tests** | Transaction conflicts, deadlocks, retry | Phải dùng engine/isolation thật |
| **Distributed fault injection** | Network partition, timeout, lease expiry, restart | Cần kiểm soát rủi ro với dữ liệu thử nghiệm |

TSan có thể không phát hiện lỗi **check-then-act** khi mọi thao tác ghi đều được thực hiện dưới mutex khác nhau hoặc khi lỗi chỉ liên quan bất biến nghiệp vụ. Không nên đánh đồng **“không thấy data race”** với **“thuật toán tuyến tính hóa đúng”**.

## 35. Cách tìm nguồn gốc race trong hệ thống vận hành

Khi báo cáo “đơn bị bán vượt” hoặc “counter đôi lúc giảm”, hãy thu thập:

1. **Bất biến bị phá**: số tồn kho, số order, ID trùng, mốc thời gian.
2. **Phạm vi writer**: thread, process, API instance, job nền, admin script.
3. **Nơi lưu trạng thái thật**: RAM, cache, file, DB, message queue.
4. **Giao thức cập nhật** của mọi writer, kể cả tác vụ sửa dữ liệu nền.
5. **Ranh giới transaction/lock**: câu lệnh nào nằm trong critical section?
6. **Isolation/constraint** của DB và khả năng retry.
7. **Timeline request** và ID liên quan, không chỉ thứ tự một dòng log.
8. **Những trạng thái crash/timeout/restart** có thể xảy ra.
9. **Mức tranh chấp và thời gian giữ lock** để tìm contention.
10. **Phép thử tái hiện có kiểm soát** và kiểm tra invariant sau khi sửa.

### 35.1. Metrics phù hợp

| Metric | Gợi ý sử dụng |
| --- | --- |
| Lock acquisition wait time | Bao lâu thread đợi để vào critical section? |
| Lock hold time | Thời gian owner giữ lock dài hay ngắn? |
| Contention count | Bao nhiêu lần lấy lock bị tranh chấp? |
| Ready/run queue delay | Có bị scheduler trì hoãn sau khi có thể chạy? |
| DB lock wait/transaction abort | Có xung đột ở tầng DB không? |
| Queue depth/backpressure | Consumer có xử lý kịp producer không? |
| Retry count/duplicate ID | Có lặp lại cùng yêu cầu qua mạng không? |
| Invariant violation count | Có dữ liệu sai trong những điểm quan sát hợp lệ không? |

**Không suy từ việc CPU% thấp rằng không có lock contention:** thread có thể blocked gần hết thời gian. Ngược lại CPU% cao có thể do spin hoặc tính toán, cần profile để phân biệt.

## 36. Case study A — Hết một chỗ học trực tuyến

Giả sử một khóa học có **1 chỗ còn lại**. Ba API instance cùng nhận request `R1`, `R2`, `R3`.

### 36.1. Thiết kế chưa đủ

~~~text
API 1: SELECT stock=1
API 2: SELECT stock=1
API 3: SELECT stock=1
API 1: INSERT enrollment và SET stock=0
API 2: INSERT enrollment và SET stock=0
API 3: INSERT enrollment và SET stock=0
~~~

Nếu không có transaction/constraint bảo vệ đúng, hệ thống có thể xác nhận **ba học viên** dù stock chỉ có một.

### 36.2. Thiết kế cần kiểm tra

- Tất cả API instance cập nhật qua **DB cùng áp dụng điều kiện**.
- Dùng **atomic conditional UPDATE** trong transaction với ghi enrollment.
- Có **unique request ID** để chống retry cùng yêu cầu.
- Có unique key phù hợp nếu mỗi học viên chỉ được đăng ký một lần.
- Khi update không trả hàng hoặc bị serialization failure, trả kết quả có nghĩa và retry **khi an toàn**.
- Kiểm tra invariant sau khi hoàn tất nhiều request song song.

**Điểm mấu chốt:** một mutex cho từng instance không bảo vệ được hàng chung; **ranh giới tính đúng là transaction của nguồn dữ liệu chung**.

## 37. Case study B — Chuyển tiền và quan sát tổng số dư

Giả sử có A=70, B=30, tổng 100. Yêu cầu:

1. Không tài khoản nào bị âm.
2. Một lần chuyển 30 từ A sang B phải làm tổng không đổi.
3. Reader nhận một snapshot nhất quán.
4. Không xử lý trùng cùng request khi client retry.

### 37.1. Trong một process

Một `Ledger` có mutex chung có thể bảo vệ kiểm tra và commit; mọi reader snapshot phải lấy cùng mutex. Nếu chọn hai mutex theo tài khoản, cần thứ tự lấy khóa cố định và cơ chế snapshot nhiều account phù hợp.

### 37.2. Trong DB

Transaction phải đảm bảo cập nhật cả hai hàng và bản ghi ledger như một đơn vị. Có thể kết hợp row lock, constraint, isolation phù hợp và idempotency key. Khi DB báo deadlock victim hoặc serialization failure, ứng dụng phải **rollback và retry toàn transaction** theo chính sách đã định, không chỉ chạy lại câu `UPDATE` cuối.

### 37.3. Ngoài DB

Nếu sau commit còn gửi email hoặc publish event, phải quyết định cách xử lý khi mạng thất bại: outbox, retry/idempotency của consumer và khả năng hồi phục. **Không có một mutex nào tự rollback được email đã gửi**.

## 38. Case study C — Cache và stale data

Một service giữ cache `user_id -> profile`. Một thread cập nhật profile trong DB; một thread khác đọc từ cache; một thread thứ ba refresh cache.

Những bất biến cần nói rõ:

- Cache được phép **cũ tối đa bao lâu**?
- Có cần đảm bảo **read-your-writes** không?
- Có được phép thấy các trường profile từ **hai version khác nhau** không?
- Khi refresh thất bại, có giữ dữ liệu cũ, xóa cache hay báo lỗi?

### 38.1. Lock bảo vệ object cache, không tự đồng bộ cache với DB

Một mutex có thể bảo vệ `dict` khỏi sửa đồng thời, nhưng không khiến cache **tự cập nhật cùng lúc** với transaction DB. Để đảm bảo tính nhất quán đầu cuối cần chiến lược như **version, invalidation, TTL, transaction/event** theo yêu cầu.

### 38.2. Copy-on-write snapshot

Thay vì sửa từng trường của object cache mà reader thấy được, writer có thể tạo một **snapshot mới hoàn chỉnh**, rồi công bố nó bằng cơ chế đồng bộ phù hợp. Reader dùng một snapshot không đổi để tránh quan sát trạng thái nửa cập nhật.

**Lưu ý:** thao tác “gán tham chiếu mới” chỉ an toàn concurrent theo **memory model/runtime cụ thể**; không tự suy là atomic và visibility đúng trên mọi ngôn ngữ.

## 39. Quy trình thiết kế vùng tới hạn theo bất biến

Để thiết kế một thành phần dùng chung, có thể dùng quy trình:

~~~mermaid
flowchart TD
    A["Đặc tả bất biến và kết quả API"] --> B["Liệt kê mọi reader/writer"]
    B --> C["Xác định phạm vi: thread/process/DB/cluster"]
    C --> D["Chọn điểm commit và cơ chế đồng bộ"]
    D --> E["Gom kiểm tra + cập nhật theo bất biến"]
    E --> F["Xử lý lỗi, rollback, timeout và retry"]
    F --> G["Kiểm tra interleaving, crash và liveness"]
    G --> H{"Bất biến và tiến độ đạt?"}
    H -- "Chưa" --> D
    H -- "Đạt" --> I["Đo contention và tối ưu nếu cần"]
~~~

### 39.1. Bước 1 — Viết bất biến bằng mệnh đề cụ thể

Thay vì “không để mất dữ liệu”, hãy viết:

\[
0\le\text{available},\qquad
\text{available}+\text{confirmed}=\text{initial}.
\]

Hoặc với tài khoản:

\[
\sum_{i=1}^{n}\text{balance}_i=\text{initial\_total}.
\]

Nếu có nghiệp vụ hủy/hoàn tiền/nhập hàng thì **điều chỉnh công thức** theo những nguồn và nguồn ra hợp lệ; đừng áp bất biến của mô hình đơn giản vào hệ thống thật rồi gọi tất cả thay đổi là lỗi.

### 39.2. Bước 2 — Liệt kê mọi đường truy cập

Không quên:

- API handler đồng thời.
- Job nền và lịch batch.
- Công cụ admin.
- Cache refresher.
- Worker retry.
- Consumer message sau khi hệ thống khởi động lại.
- Reader trong dashboard và báo cáo.

Một đường writer bỏ qua cơ chế đồng bộ có thể phá toàn bộ bảo đảm.

### 39.3. Bước 3 — Chọn ranh giới đúng

- Chia sẻ trong process → mutex/atomic/queue phù hợp.
- Chia sẻ trong DB → transaction/constraint/isolation.
- Chia sẻ qua mạng → idempotency, giao thức và kho dữ liệu có thể bảo vệ.

Nếu bất biến trải nhiều thành phần không thuộc cùng transaction, có thể cần **thiết kế trạng thái trung gian và cơ chế bù trừ**, không chỉ “thêm một lock to”.

### 39.4. Bước 4 — Chứng minh điểm commit

Hỏi: “Tại thời điểm nào một thao tác được coi là đã thành công?” Phải quy định:

- Khi nào client được nhận success?
- Nếu tiến trình chết ngay sau đó, kết quả có bền vững không?
- Nếu client retry cùng ID, phản hồi có nhất quán không?
- Reader song song sẽ thấy trạng thái trước hay sau?

Đây là cách liên hệ **critical section** với **linearizability, transaction và hệ thống phân tán**.

### 39.5. Bước 5 — Sau đúng mới tối ưu

Chỉ khi bất biến được bảo vệ trên mọi interleaving cần xét mới nên giảm lock scope, sharding, batch hay dùng CAS. Mọi tối ưu thay đổi ranh giới quan sát phải đi kèm **lý do vì sao tính đúng vẫn được giữ**.

## 40. Các ngộ nhận thường gặp

| Ngộ nhận | Vì sao không đúng? | Cách sửa |
| --- | --- | --- |
| “Chỉ máy nhiều lõi mới có race” | Một lõi vẫn xen kẽ tác vụ | Suy luận mọi interleaving hợp lệ |
| “Một dòng `+= 1` là atomic” | Có thể gồm read–modify–write | Dùng primitive đồng bộ |
| “Có GIL thì không cần mutex” | Không đảm bảo transaction logic nhiều bước | Khóa theo bất biến |
| “Khóa từng biến là đủ” | Bất biến có thể trải nhiều trường | Khóa toàn bộ giao dịch logic |
| “Writer khóa, reader khỏi khóa” | Reader có thể thấy trạng thái trung gian | Reader tham gia cùng giao thức |
| “Mutex sửa được logic cập nhật sai” | Chỉ tuần tự hóa đoạn mã sai | Đặc tả và kiểm tra bất biến |
| “`with lock` tự rollback” | Chỉ đảm bảo thả khóa | Thiết kế exception safety |
| “Nhận notify nghĩa là có item” | Spurious wakeup và tranh chấp | `while predicate not satisfied` |
| “Không bị deadlock nghĩa là đã đúng” | Vẫn có lost update và starvation | Kiểm tra safety + liveness |
| “RLock luôn tốt hơn Lock” | Tăng phức tạp, che giấu boundary | Chọn primitive tối thiểu |
| “Semaphore(3) bảo vệ một counter” | Ba thread vẫn có thể cùng ghi | Dùng mutex/atomic phù hợp |
| “Atomic từng trường bảo toàn invariant nhiều trường” | Reader có thể thấy các version khác nhau | Snapshot/transaction |
| “Lock-free nghĩa là không có rủi ro bộ nhớ” | Có ABA, lifetime, ordering | Chọn cấu trúc được chứng minh |
| “Lấy lock ở hai thứ tự tùy ý không sao” | Có thể circular wait | Thứ tự khóa thống nhất |
| “Timeout là khỏi deadlock” | Có thể livelock/không rollback | Xử lý thất bại có hợp đồng |
| “Async lock bảo vệ cả thread/process” | Phạm vi thường chỉ coroutine/event loop | Chọn đúng phạm vi primitive |
| “Queue thread-safe thì mọi dữ liệu bên ngoài cũng an toàn” | Queue chỉ đồng bộ thao tác của queue | Chỉ một owner hoặc đồng bộ dữ liệu khác |
| “Mutex của API bảo vệ mọi instance” | Mỗi process có mutex riêng | DB transaction/constraint |
| “BEGIN/COMMIT loại mọi race” | Isolation và bất biến có thể phức tạp | Chọn protocol DB phù hợp |
| “Distributed lease ngăn worker cũ ghi” | Worker cũ có thể thức dậy sau hết hạn | Fencing ở tài nguyên đích |
| “Có lock thì mạng không gửi trùng” | Retry/timeout ngoài phạm vi lock | Idempotency key + durability |
| “Thêm worker luôn nhanh hơn” | Contention, queue và phần tuần tự giới hạn | Profile và đo throughput |
| “Pass stress test chứng minh không race” | Không bao phủ mọi interleaving | Bất biến + systematic testing |

## 41. Bài tập tự luyện

### Bài 1 — Xác định dữ liệu chung

Một API xử lý ba request đồng thời; mỗi request có biến cục bộ `user_input`, nhưng cả ba đều cập nhật `inventory`. Đối tượng nào cần suy luận về chia sẻ, đối tượng nào có thể không cần mutex? Nếu `user_input` được truyền cho hai thread, kết luận có thay đổi không?

### Bài 2 — Lost update

Ban đầu `counter=7`. Thread A và B cùng tăng 1, mỗi tăng gồm read–add–write. Hãy liệt kê một lịch dẫn tới `counter=8` thay vì 9.

### Bài 3 — Bất biến kho hàng

`initial_stock=5`, `stock=2`, `confirmed_orders=4`. Có gì sai nếu không có trả hàng hay nhập hàng? Hãy viết bất biến và kết quả đúng tương ứng.

### Bài 4 — Critical section

Một hàm đặt hàng gồm parse JSON, xác minh token, kiểm tra tồn kho, giảm tồn kho, ghi mã order và encode response. Chỉ ra đoạn nào **bắt buộc cùng cơ chế bảo vệ bất biến**; bước nào thường có thể xử lý ngoài lock nếu hợp đồng cho phép?

### Bài 5 — Barrier và lỗi đặt chỗ

Giải thích vì sao code `reserve_wrong` có thể xác nhận hai đơn với một sản phẩm. Nếu bỏ Barrier và chạy 100 lần không thấy lỗi, thuật toán đã đúng chưa?

### Bài 6 — Đọc thiếu khóa

Writer cập nhật `stock` và `orders` trong mutex chung, reader đọc trực tiếp hai trường không khóa. Reader có thể quan sát điều gì? Sửa giao thức `snapshot()` thế nào?

### Bài 7 — Exception safety

Một hàm trong `with lock` trừ tiền nguồn rồi ném exception trước khi cộng tiền đích. Lock có được thả không? Bất biến tổng tiền còn đúng không? Đề xuất cách giảm khả năng commit một phần.

### Bài 8 — Condition variable

Vì sao mẫu `if queue empty: condition.wait()` chưa đủ? Hãy viết lại bằng `while` và nói rõ `wait()` thả/lấy lại lock thế nào.

### Bài 9 — Lost wakeup

Producer gửi notify giữa lúc consumer kiểm tra queue rỗng và lúc consumer bắt đầu wait. Điều gì có thể xảy ra nếu hai bước không thuộc cùng giao thức condition lock?

### Bài 10 — Semaphore

Một semaphore có 4 permit bảo vệ việc xử lý tối đa bốn request đồng thời. Nó có ngăn bốn request cùng sửa một biến số dư không? Nếu không, cần cơ chế nào?

### Bài 11 — RW lock

Một ứng dụng có 100 reader và một writer. Khi nào RW lock có lợi? Nếu reader liên tục đến, writer có thể gặp vấn đề gì?

### Bài 12 — Atomic và nhiều biến

Hai `atomic<int>` riêng lẻ chứa số dư A/B. Mỗi lần chuyển tiền dùng `fetch_sub` trên A và `fetch_add` trên B. Reader muốn snapshot tổng tiền có được đảm bảo đúng tại một thời điểm không? Giải thích.

### Bài 13 — CAS và ABA

Một con trỏ có giá trị A, bị thay A→B→A khi thread khác đợi. Vì sao CAS chỉ so sánh giá trị A có thể bỏ sót thay đổi ở giữa? Nêu một cách bổ sung version.

### Bài 14 — Deadlock

Thread T1 lấy khóa A rồi B, T2 lấy B rồi A. Vẽ wait-for graph khi mỗi bên giữ khóa đầu và đợi khóa sau. Đề xuất quy tắc sửa.

### Bài 15 — Livelock

Hai worker luôn nhả lock khi gặp nhau rồi retry ngay. Giải thích vì sao chúng có thể không bao giờ hoàn thành dù vẫn liên tục chạy CPU.

### Bài 16 — Priority inversion

Luồng L ưu tiên thấp giữ lock, H ưu tiên cao cần lock, M ưu tiên trung bình tranh CPU. Vì sao H bị trì hoãn? Priority inheritance giải quyết trường hợp nào?

### Bài 17 — Async

Hai coroutine cập nhật một object qua `await`. Vì sao `asyncio.Lock` có thể giúp chúng tuân thủ giao thức trong cùng event loop, nhưng không đủ để bảo vệ writer trong process khác?

### Bài 18 — Owner và message passing

Thiết kế inventory với một owner, các worker gửi `reserve(request_id)` qua queue. Owner cần giữ bất biến nào? Nếu queue/process bị mất dữ liệu khi restart, cần bổ sung điều gì?

### Bài 19 — Conditional UPDATE

Viết câu SQL dạng `UPDATE inventory SET available=available-1 WHERE sku=? AND available>0`. Tại sao cần kiểm tra số hàng bị ảnh hưởng trước khi báo success?

### Bài 20 — Transaction

Nếu cập nhật tồn kho thành công nhưng INSERT reservation thất bại, điều gì phải xảy ra với transaction? Khi request bị retry, constraint `UNIQUE(request_id)` giúp ích thế nào?

### Bài 21 — Write skew

Hai bác sĩ đang trực; mỗi người muốn nghỉ khi thấy người kia đang trực. Hãy vẽ interleaving khiến cả hai cùng nghỉ. Vì sao mutex đặt ở hai process độc lập không bảo vệ được bất biến DB?

### Bài 22 — TOCTOU

Một chương trình kiểm tra quyền sở hữu tệp, sau đó mới mở tệp bằng đường dẫn đã kiểm tra. Nếu kẻ khác thay đường dẫn/symlink ở giữa, có thể xảy ra gì? Nêu hướng sử dụng handle hoặc API an toàn hơn.

### Bài 23 — Distributed lease

Worker A nhận lease token 41 rồi bị pause, B nhận token 42 sau khi A hết hạn. Tại sao phải để tài nguyên đích từ chối token 41 dù A vẫn kết nối được?

### Bài 24 — Idempotency

Client gửi một yêu cầu đặt vé, server commit xong nhưng mất kết nối trước khi trả response. Client retry cùng `request_id`. Hệ thống phải hành xử thế nào để không tạo vé thứ hai?

### Bài 25 — Amdahl

Phần tuần tự chiếm 20%, phần còn lại có thể song song lý tưởng. Tính giới hạn tăng tốc với 4 và 8 worker theo công thức Amdahl. Vì sao lock contention có thể làm tăng tốc thực thấp hơn?

*Đáp án đối chiếu:* Với 4 worker, \(1/(0{,}2+0{,}8/4)=2{,}5\). Với 8 worker, khoảng \(3{,}33\).

### Bài 26 — Test interleaving

Hãy thiết kế bài test hai thread tại các mốc “đọc stock”, “kiểm tra stock”, “ghi stock”. Cần đặt Barrier ở đâu để tái hiện lỗi? Vì sao **không được** đặt Barrier đợi hai bên bên trong một mutex chỉ cho một bên vào?

### Bài 27 — Đánh giá báo cáo race

TSan không báo data race; nhưng hai yêu cầu cùng được xác nhận cho một vé. Điều đó có mâu thuẫn không? Phân biệt lỗi ở mức truy cập bộ nhớ và lỗi **check-then-act** ở tầng giao dịch.

### Bài 28 — Thiết kế kết thúc toàn diện

Bạn xây dịch vụ đặt lịch chạy trên ba server, một PostgreSQL DB và một message broker. Hãy viết tài liệu ngắn gồm: bất biến, writer, transaction/constraint, idempotency key, outbox, cách phục hồi khi crash, cách đo tranh chấp và bài kiểm thử song song.

## 42. Checklist thiết kế và review

1. **Bất biến là gì?** Có viết bằng điều kiện có thể kiểm tra không?
2. **Những dữ liệu nào thuộc cùng bất biến?** Một biến hay nhiều trường/hàng?
3. **Có những reader/writer nào?** Thread, process, worker nền, admin, DB?
4. **Ranh giới chia sẻ tới đâu?** Một process, shared memory, DB hay cluster?
5. **Có hành động check-then-act không?** Kiểm tra và ghi đã thuộc cùng giao thức chưa?
6. **Mọi reader/writer có tuân thủ không?** Không có đường truy cập trực tiếp vòng qua lock?
7. **Vùng tới hạn có bảo vệ đủ bước không?** Kiểm tra, commit và các trường liên quan?
8. **Lock được thả khi exception/cancel không?** Bất biến có được khôi phục nếu commit một phần?
9. **Có giữ lock qua mạng/DB/callback lâu không?** Có phương án token/version phù hợp hơn không?
10. **Đang dùng đúng primitive không?** Mutex, Condition, semaphore, RW lock, atomic?
11. **Condition được kiểm tra trong `while` dưới lock chưa?** Có lost wakeup không?
12. **Nếu nhiều lock, thứ tự lấy có nhất quán không?** Có vòng chờ không?
13. **Có rủi ro starvation, livelock, priority inversion không?**
14. **Memory ordering/visibility đã theo hợp đồng chưa?** Không suy từ một dòng code.
15. **Có đang lạm dụng atomic cho bất biến nhiều trường không?**
16. **Có thể tránh chia sẻ dữ liệu mutable không?** Immutable snapshot, single owner, messages?
17. **Có DB constraint và transaction phù hợp không?** Isolation đủ bảo vệ bất biến?
18. **Có retry/idempotency sau timeout/restart không?** Kết quả bền vững ở đâu?
19. **Nếu dùng distributed lease, tài nguyên đích có kiểm tra fencing token không?**
20. **Có xử lý duplicate message/outbox và tác dụng ngoài DB không?**
21. **Có kiểm tra interleaving và fault injection không?** Test với nhiều writer đồng thời?
22. **Có kiểm tra bất biến sau mỗi test/batch không?** Đừng chỉ so output một thread.
23. **Có đo wait time và hold time của lock không?** Có contention không?
24. **Đã tách tối ưu hiệu năng khỏi sửa tính đúng chưa?** Đúng trước, nhanh sau.
25. **Kết luận áp dụng trong mô hình nào?** Ngôn ngữ, runtime, OS, DB, cluster, giả định lỗi?

## Ghi nhớ

- **Race condition** xuất hiện khi tính đúng phụ thuộc vào thứ tự các thao tác không được bảo đảm; **data race** là thuật ngữ cụ thể theo memory model, không đồng nghĩa mọi lỗi nghiệp vụ đồng thời.
- **Vùng tới hạn** phải bảo vệ **toàn bộ thao tác logic giữ bất biến**, không chỉ một phép gán. **Mutual exclusion** không tự sửa logic cập nhật sai.
- **Mutex** cần được tuân thủ bởi cả reader và writer liên quan. **Atomicity, visibility, ordering** phải được hiểu theo ngôn ngữ và primitive, không suy từ cú pháp ngắn hay GIL.
- **Condition variable** phải đi cùng predicate và lock; sau `wait` phải **kiểm tra lại điều kiện**, vì notify không giữ điều kiện đúng mãi.
- **Mutex, semaphore, spinlock, RW lock, atomic/CAS, message passing** phục vụ những mô hình khác nhau. CAS không tự giải quyết mọi bất biến hoặc việc thu hồi bộ nhớ.
- **Deadlock, livelock, starvation, priority inversion** là những vấn đề tiến độ khác nhau; thứ tự lấy khóa thống nhất, thời gian giữ ngắn và giao thức phục hồi là quan trọng.
- **Lock trong process không bảo vệ dữ liệu được nhiều process cập nhật qua DB**. Với dữ liệu chung bền vững cần transaction, isolation, constraint và cách commit phù hợp.
- Trên mạng, **retry, timeout, message trùng, lease hết hạn và crash** tạo những tình huống riêng; idempotency, outbox và fencing token là những công cụ khi hệ thống thực sự cần.
- **Dữ liệu đúng và chương trình có tiến độ** là hai mục tiêu cần kiểm tra. Stress test hoặc một lần chạy không lỗi không phải bằng chứng đầy đủ.
- Khi tối ưu concurrency, hãy đo **lock contention, thời gian giữ, throughput, latency và các bất biến**; tăng số thread không tự bảo đảm tăng tốc.

**Câu hỏi tự kiểm tra:** Một hệ thống có ba API server, một DB chung và một worker gửi email. Hai request cùng tranh chiếc vé cuối, một client có thể retry sau timeout, và worker có thể phát lại message sau khi restart. Bạn sẽ đặt **vùng tới hạn/transaction** ở đâu, định nghĩa **bất biến**, **idempotency key**, **điểm commit** và **điều kiện phát email** thế nào để không xác nhận hai vé và vẫn có thể phục hồi an toàn?





# Thứ tự xen kẽ, điều kiện tranh chấp và tính không xác định

Hai yêu cầu cùng lúc đánh dấu một bài học đã hoàn thành. Mỗi yêu cầu đều chạy đoạn mã quen thuộc: đọc số bài đã học, cộng 1, ghi giá trị mới. Nếu bộ đếm ban đầu bằng 5, sau hai yêu cầu ta mong nó bằng 7. Nhưng đôi khi kết quả lại là **6**. Không có phép cộng nào sai; sai ở chỗ **các bước đọc và ghi của hai tác vụ đã xen kẽ theo một thứ tự mà người viết không tính tới**.

Đó là trọng tâm của bài học này:

- **Thứ tự xen kẽ (*interleaving*)**: các bước của nhiều tác vụ được sắp vào một lịch thực thi chung như thế nào.
- **Điều kiện tranh chấp (*race condition*)**: kết quả hoặc tính đúng phụ thuộc vào tương quan thời điểm/thứ tự giữa những thao tác không được phối hợp đầy đủ.
- **Tính không xác định (*nondeterminism*)**: cùng một đầu vào và mã nguồn có thể dẫn tới nhiều vết thực thi hoặc kết quả quan sát khác nhau vì scheduler, I/O, đồng bộ, độ trễ và các sự kiện ngoài chương trình.

Tính không xác định **không luôn là lỗi**. Hai công việc độc lập có thể hoàn thành theo thứ tự bất kỳ nhưng vẫn cho kết quả đúng. Vấn đề nảy sinh khi chương trình **ngầm đòi một thứ tự** mà không có cơ chế nào bảo đảm thứ tự đó.

Trong chương **Đồng thời và song song** của mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**, chúng ta nối tư duy tính toán và logic chương trình với cấu trúc dữ liệu, thuật toán, hệ điều hành, mạng và cơ sở dữ liệu. Ví dụ dùng Python 3 để diễn đạt hợp đồng đồng bộ; một số khái niệm về data race sẽ được phân biệt với mô hình bộ nhớ của C/C++ và Java để tránh suy rộng không đúng.

Sau bài học, bạn có thể:

1. Lập vết và liệt kê các **lịch xen kẽ hợp lệ** của những tác vụ đơn giản.
2. Giải thích vì sao **một dòng mã nguồn** không đồng nghĩa **một hành động nguyên tử**.
3. Phân biệt race condition, data race, lost update, TOCTOU và các lỗi tiến triển khác.
4. Dùng **happens-before**, bất biến, atomicity và linearizability để đặc tả tính đúng.
5. Chọn lock, queue, atomic operation, transaction hoặc message passing đúng ranh giới.
6. Phân biệt **nondeterministic scheduling** với kết quả nghiệp vụ bắt buộc phải xác định.
7. Kiểm thử những lịch có lỗi thay vì chỉ lặp lại một trường hợp may mắn.

## 1. Vì sao thứ tự thực thi không phải lúc nào cũng cố định?

Một chương trình tuần tự có thể đọc như:

~~~python
x = 2
x = x + 3
y = x * 2

assert y == 10
~~~

Trong một lần chạy bình thường, lệnh sau dùng kết quả của lệnh trước theo ngữ nghĩa Python. Nhưng nếu có hai **dòng điều khiển** cùng xử lý trạng thái dùng chung, ta phải xem cả những bước **xen giữa các thao tác**.

~~~text
Tác vụ A: đọc x ── tính ── ghi x
Tác vụ B: đọc x ── tính ── ghi x
                     |
            Có thể đan xen nhiều cách
~~~

OS có thể chuyển CPU từ thread này sang thread khác. Trên nhiều lõi, hai thread có thể thực thi thật sự song song. Trong event loop, coroutine có thể nhường quyền tại một điểm `await`. Trong dịch vụ mạng, hai yêu cầu có thể đến hai tiến trình khác nhau. Những cơ chế này khác nhau, nhưng đều dẫn tới câu hỏi chung: **phép toán nào xảy ra trước, phép toán nào xảy ra sau và ai quan sát được điều gì?**

### 1.1. Concurrency khác parallelism

**Concurrency** là khả năng nhiều công việc cùng có tiến triển hoặc đang được điều phối trong một khoảng thời gian. **Parallelism** là thực thi các thao tác cùng lúc trên nhiều đơn vị xử lý.

~~~text
Một lõi, xen kẽ:
thời gian →
CPU: [A][B][A][B][A][B]

Hai lõi, song song:
thời gian →
Core 1: [A][A][A][A]
Core 2: [B][B][B][B]
~~~

**Xen kẽ không yêu cầu phần cứng đa lõi**. Ngược lại, chương trình chạy song song thật sự vẫn phải giải quyết quan hệ dữ liệu, đồng bộ và thứ tự quan sát.

### 1.2. Tính không xác định có nhiều nguồn

Các nguồn thường gặp:

- Scheduler chọn tác vụ nào được cấp CPU.
- Hai tác vụ hoàn thành I/O ở những thời điểm khác nhau.
- Hệ điều hành đánh thức thread sau signal, lock hoặc socket.
- Event loop chọn task sẵn sàng.
- Network truyền thông điệp với độ trễ biến thiên.
- Database transaction cạnh tranh khóa và commit.
- Runtime hoặc phần cứng thực hiện tối ưu hóa được phép bởi memory model.

Không thể từ một lần chạy thấy thứ tự A→B mà khẳng định **mọi lần chạy** đều theo A→B.

### 1.3. Điều gì vẫn phải xác định?

Nhiều ứng dụng cho phép thứ tự log hoặc thứ tự hoàn thành request biến thiên, nhưng vẫn yêu cầu:

- Không có hai người cùng nhận **một suất cuối cùng**.
- Không ghi nhận một bài học hoàn thành **hai lần**.
- Không tạo số dư âm khi chuyển tiền theo hợp đồng.
- Không đọc dữ liệu chưa được khởi tạo.
- Không trả kết quả `COMPLETED` trước khi trạng thái cần thiết được commit.

Mục tiêu thường là **bất biến đúng với mọi lịch thực thi được phép**, không phải ép mọi lịch phải giống hệt nhau.

## 2. Ngôn ngữ mô hình: tác vụ, thao tác, sự kiện và lịch

Để tránh mơ hồ, ta sẽ dùng:

- **Tác vụ (task):** một dòng công việc cần thực hiện; có thể là thread, coroutine, process hoặc request theo ngữ cảnh.
- **Thao tác (operation):** hành động mức phù hợp cho bài toán, như đọc biến, ghi biến, nhận message hoặc commit.
- **Sự kiện (event):** một lần xảy ra của thao tác trong vết thực thi.
- **Lịch (schedule):** thứ tự các sự kiện được thực thi/quan sát, thỏa những ràng buộc cần thiết.
- **Trạng thái (state):** thông tin tại một thời điểm đủ để mô tả hành vi bước tiếp theo theo mô hình đã chọn.

### 2.1. Một phép tăng gồm nhiều sự kiện logic

Trong mô hình đọc–sửa–ghi, mỗi tác vụ tăng `counter` được tách thành:

~~~text
R: read counter vào giá trị cục bộ
C: compute local + 1
W: write kết quả vào counter
~~~

Đối với A và B:

~~~text
A: A_R -> A_C -> A_W
B: B_R -> B_C -> B_W
~~~

**Ràng buộc chương trình nội bộ** bắt buộc `A_R` trước `A_C` trước `A_W`, tương tự với B. Nhưng nếu chưa có đồng bộ liên tác vụ, quan hệ giữa một sự kiện A và một sự kiện B có thể không được bảo đảm.

### 2.2. “Thao tác nguyên tử” tùy mức trừu tượng

Một dòng mã có thể được xem như một bước ở tầng thuật toán nếu hợp đồng cho phép; ở tầng máy nó có thể là nhiều lệnh, và ở tầng phần cứng một lệnh có thể có nhiều micro-operation.

**Không được tự ý chia một thao tác đã được bảo đảm atomic thành các hành vi quan sát được**, cũng không được mặc định một lệnh nguồn không có bảo đảm là atomic. Cần chọn **ranh giới nguyên tử** theo ngôn ngữ, runtime, thư viện, cơ sở dữ liệu hoặc giao thức cụ thể.

### 2.3. Mô hình trạng thái chung

Giả sử hai tác vụ dùng bộ đếm chung \(c\) và biến cục bộ \(a,b\). Một trạng thái trừu tượng:

\[
S=(c,a,b,pc_A,pc_B),
\]

trong đó \(pc_A,pc_B\) là **vị trí bước tiếp theo** của mỗi tác vụ trong mô hình. Một sự kiện đổi từ trạng thái \(S\) sang \(S'\):

\[
S\xrightarrow{\text{event}}S'.
\]

Lặp lại những chuyển trạng thái tạo một vết thực thi. Một bài toán đồng thời đòi hỏi ta không chỉ xét **một vết** mà xét **nhiều vết hợp lệ**.

## 3. Ví dụ cốt lõi: lost update khi cùng tăng bộ đếm

Ban đầu:

\[
counter=5.
\]

Hai tác vụ A, B muốn tăng đúng một lần. Mục tiêu:

\[
counter_{\mathrm{final}}=7.
\]

Mỗi tác vụ thực hiện ba bước trong mô hình:

~~~text
local <- counter
local <- local + 1
counter <- local
~~~

### 3.1. Lịch không gây lỗi

~~~text
A_R: đọc 5
A_C: tính 6
A_W: ghi 6
B_R: đọc 6
B_C: tính 7
B_W: ghi 7
~~~

Kết quả cuối = **7**.

### 3.2. Lịch gây mất cập nhật

| Bước | Tác vụ | Sự kiện | Giá trị đọc/tính | `counter` sau bước |
| ---: | --- | --- | --- | ---: |
| 0 | — | Khởi tạo | — | 5 |
| 1 | A | `A_R` | `a = 5` | 5 |
| 2 | B | `B_R` | `b = 5` | 5 |
| 3 | A | `A_C` | `a = 6` | 5 |
| 4 | B | `B_C` | `b = 6` | 5 |
| 5 | A | `A_W` | Ghi 6 | 6 |
| 6 | B | `B_W` | Ghi 6 | 6 |

Kết quả cuối = **6**; một phép tăng bị **ghi đè** bởi giá trị mới được tính từ trạng thái cũ. Đây là **lost update**.

### 3.3. Vì sao gọi là tranh chấp?

Hai tác vụ:

1. **Truy cập cùng trạng thái**.
2. Có ít nhất một **thao tác ghi**.
3. Không có cơ chế bảo đảm phép đọc–sửa–ghi của mỗi tác vụ **trở thành một cập nhật không bị đan xen sai**.
4. Có lịch thực thi tạo kết quả vi phạm yêu cầu.

Đó là race condition: tính đúng phụ thuộc vào việc thao tác nào xảy ra trước.

### 3.4. Một mô phỏng Python chủ động tạo cửa sổ xen kẽ

~~~python
import threading

counter = [5]
both_read = threading.Barrier(2)


def unsafe_increment() -> None:
    old = counter[0]
    both_read.wait()        # Cả hai đọc xong rồi mới được ghi
    counter[0] = old + 1


t1 = threading.Thread(target=unsafe_increment)
t2 = threading.Thread(target=unsafe_increment)
t1.start()
t2.start()
t1.join()
t2.join()

assert counter[0] == 6
~~~

`Barrier(2)` buộc cả hai thread đọc giá trị cũ **trước khi bất kỳ thread nào ghi kết quả**. Vì thế ví dụ minh họa lịch lost update một cách có cấu trúc, thay vì dùng `sleep` và hy vọng scheduler xen đúng lúc.

**Chỉ sử dụng ví dụ để học lỗi:** đừng dùng pattern này cho cập nhật nghiệp vụ. `Barrier` đảm bảo vị trí hai lần đọc trong ví dụ, nhưng **không sửa race condition** của bộ đếm.

### 3.5. Đừng suy luận tính atomic từ `+=`

~~~python
counter += 1
~~~

Một dòng mã Python không phải bằng chứng rằng cập nhật **nguyên tử** dưới mọi interpreter, kiểu đối tượng, extension và cấu hình free-threaded. Ngay cả khi một runtime cụ thể tình cờ bảo vệ một thao tác hẹp, điều đó không bảo vệ **chuỗi nhiều bước** như “kiểm tra rồi cập nhật”.

Muốn bảo đảm tính đúng, dùng cơ chế được **tài liệu hóa rõ ràng** như lock hoặc một thao tác atomic/transaction đúng ngữ cảnh.

## 4. Đếm lịch xen kẽ: vì sao số trường hợp tăng nhanh?

Giả sử A có 2 bước theo thứ tự `A1 -> A2`, B có 2 bước theo thứ tự `B1 -> B2`. Nếu chỉ xét **cách xen hai dãy sự kiện** mà giữ thứ tự nội bộ, có:

\[
\binom{4}{2}=6
\]

lịch:

~~~text
A1 A2 B1 B2
A1 B1 A2 B2
A1 B1 B2 A2
B1 B2 A1 A2
B1 A1 B2 A2
B1 A1 A2 B2
~~~

Nếu A có \(m\) bước, B có \(n\) bước thì số cách xen, trong mô hình mỗi bước xảy ra đúng một lần và chỉ giữ thứ tự nội bộ, là:

\[
N(m,n)=\binom{m+n}{m}
=\frac{(m+n)!}{m!\,n!}.
\]

Với hai chuỗi 10 bước:

\[
\binom{20}{10}=184756.
\]

Đây mới chỉ có **hai tác vụ, không có nhánh điều kiện hay sự kiện môi trường**.

### 4.1. Không phải mọi lịch tạo kết quả khác nhau

Nếu A sửa biến `x` và B sửa biến `y` độc lập, nhiều cách xen có thể dẫn đến **cùng trạng thái cuối**. Do đó:

- **Số lịch thực thi** có thể rất lớn.
- **Số kết quả phân biệt** có thể nhỏ.
- **Số trạng thái trung gian** phụ thuộc dữ liệu và điều kiện.

Các công cụ kiểm chứng mô hình có thể khai thác những thao tác **độc lập/giao hoán** để không phải thử mọi thứ tự tương đương.

### 4.2. Commutativity: hai thao tác có đổi chỗ được không?

Hai thao tác \(f,g\) trên trạng thái \(S\) **giao hoán** theo một quan sát nếu:

\[
f(g(S))\equiv g(f(S))
\]

với \(\equiv\) là quan hệ **không phân biệt được theo hợp đồng**.

Ví dụ, cập nhật hai khóa độc lập của một map có thể giao hoán nếu không có callback/hiệu ứng phụ chung. Nhưng hai thao tác “kiểm tra số chỗ” và “trừ một chỗ” không thể tùy ý đổi thứ tự mà vẫn giữ điều kiện đặt chỗ.

### 4.3. State-space explosion

Số lịch, trạng thái, giá trị dữ liệu và lỗi có thể **bùng nổ tổ hợp**, khiến việc kiểm tra toàn bộ đường đi của hệ thống thực là rất khó. Vì vậy cần kết hợp:

- Bất biến và chứng minh cục bộ.
- Thiết kế nguyên tử và đồng bộ.
- Kiểm thử có điều khiển lịch.
- Stress/fault injection.
- Công cụ model checking khi phạm vi đủ nhỏ.

Việc chạy một test 10.000 lần **không tương đương kiểm tra tất cả 184.756 lịch** vì scheduler có thể luôn tạo những mẫu gần giống nhau.

## 5. Race condition và data race không phải từ đồng nghĩa

Hai khái niệm có quan hệ nhưng không đồng nhất.

### 5.1. Race condition ở cấp hành vi

**Race condition** là tình huống hành vi/tính đúng phụ thuộc vào thứ tự hoặc thời điểm giữa các thao tác đồng thời mà chương trình không kiểm soát đủ. Nó có thể xảy ra trên:

- Bộ nhớ chia sẻ giữa các thread.
- File được nhiều process cập nhật.
- Database có nhiều transaction.
- Hai request cạnh tranh cùng một tài nguyên.
- Message queue và dịch vụ phân tán.

Một race condition có thể tồn tại **mà không có data race ở cấp bộ nhớ C/C++**.

### 5.2. Data race ở cấp mô hình bộ nhớ

Trong những memory model như C/C++, **data race** có định nghĩa hình thức: những truy cập xung đột tới cùng một vị trí bộ nhớ bởi các thread khác nhau mà thiếu quan hệ đồng bộ bắt buộc, trong phạm vi các quy tắc của ngôn ngữ.

Ở C/C++, một data race thuộc loại được chuẩn định nghĩa là **undefined behavior**; không thể suy luận đơn giản rằng kết quả “chỉ là một trong vài thứ tự xen kẽ” theo mô hình sequential consistency. Compiler có thể tối ưu theo những giả thiết mà chương trình có data race đã vi phạm.

**Không áp dụng máy móc kết luận undefined behavior của C/C++ cho tất cả ngôn ngữ.** Java có Java Memory Model riêng; Python có quy tắc runtime/API và những bản build khác nhau. Muốn đánh giá một ví dụ cụ thể phải nêu **ngôn ngữ, memory model, kiểu dữ liệu và primitive đồng bộ**.

### 5.3. Race condition không có data race: kiểm tra rồi hành động

Hai request dùng transaction hoặc các thao tác đọc/ghi riêng lẻ an toàn theo ngôn ngữ vẫn có thể làm:

~~~text
Request A: kiểm tra còn một chỗ
Request B: kiểm tra còn một chỗ
Request A: ghi đăng ký
Request B: ghi đăng ký
~~~

Đây có thể là **race ở mức nghiệp vụ/transaction**, dù từng lệnh đọc/ghi do DBMS thực hiện theo API hợp lệ và không có truy cập bộ nhớ C/C++ sai.

### 5.4. Nondeterminism không nhất thiết là race condition

~~~python
import threading


def say(label: str) -> None:
    print(label)


t1 = threading.Thread(target=say, args=("A",))
t2 = threading.Thread(target=say, args=("B",))
t1.start()
t2.start()
t1.join()
t2.join()
~~~

Thứ tự dòng A/B có thể không được bảo đảm; điều đó **không tự chứng minh lỗi** nếu hợp đồng chỉ yêu cầu cả hai thông điệp được in, không quan trọng thứ tự. Nếu hợp đồng yêu cầu **A luôn trước B** mà không có đồng bộ, lúc ấy vấn đề là ràng buộc thứ tự thiếu.

### 5.5. Một phép phân loại thực tế

| Hiện tượng | Có phụ thuộc lịch? | Có chắc data race? | Điều cần xem |
| --- | --- | --- | --- |
| Hai thread đọc–sửa–ghi chung không khóa | Có | Phụ thuộc ngôn ngữ và kiểu truy cập | Đồng bộ, atomicity |
| Hai request cùng đặt chỗ cuối | Có | Không nhất thiết | Transaction/constraint |
| Hai job độc lập log theo thứ tự khác nhau | Có | Không nhất thiết | Hợp đồng thứ tự |
| Một thread chờ lock mãi do deadlock | Có thể | Không nhất thiết | Quan hệ chờ và tiến triển |
| Kết quả do RNG chọn với seed thay đổi | Có thể khác | Không liên quan trực tiếp | Nguồn ngẫu nhiên và seed |

## 6. Atomicity: một chuỗi bước phải trông như một hành động

**Atomicity** là thuộc tính một thao tác được quan sát như **một đơn vị không bị chia nhỏ theo hợp đồng** đối với những quan sát liên quan.

### 6.1. Phép tăng không nguyên tử

~~~text
read counter
calculate +1
write counter
~~~

Nếu một tác vụ khác được phép chen vào giữa read và write mà cũng dùng kết quả cũ, phép tăng **không còn hành vi nguyên tử** theo nghĩa “mỗi lời gọi tăng được ghi nhận đúng một lần”.

### 6.2. Bảo vệ toàn bộ read–modify–write bằng lock

~~~python
import threading


class AtomicEnoughCounter:
    def __init__(self, initial: int = 0):
        self._value = initial
        self._lock = threading.Lock()

    def increment(self) -> int:
        with self._lock:
            self._value += 1
            return self._value

    def read(self) -> int:
        with self._lock:
            return self._value


counter = AtomicEnoughCounter(5)

threads = [
    threading.Thread(target=counter.increment)
    for _ in range(2)
]
for t in threads:
    t.start()
for t in threads:
    t.join()

assert counter.read() == 7
~~~

Ở đây, những lời gọi `increment` và `read` **cùng tuân thủ cùng lock trên cùng instance** được tuần tự hóa đối với trạng thái `_value`.

Tên lớp `AtomicEnoughCounter` chỉ diễn đạt **atomicity ở phạm vi hợp đồng lớp Python**; nó không khẳng định CPU có một instruction atomic duy nhất. Và lock này **không tự quản lý** những process khác hoặc bản ghi CSDL từ nhiều máy.

### 6.3. Atomic operation không luôn là transaction đa bước

Ngay cả khi một biến `counter` có phép tăng atomic, chuỗi:

~~~text
increment counter
append event to log
~~~

vẫn có thể thất bại sau khi tăng nhưng trước khi ghi event. Muốn ràng buộc **hai cập nhật cùng thành công hoặc cùng thất bại**, cần **cơ chế giao dịch** hoặc thiết kế phục hồi phù hợp với các tài nguyên liên quan.

### 6.4. Tính nguyên tử phụ thuộc vào đối tượng quan sát

Một phép ghi có thể nguyên tử đối với **đọc ở trong cùng tiến trình**, nhưng chưa chắc nguyên tử đối với **tài nguyên mạng**. Một transaction CSDL có thể atomic với các hàng trong cùng DB, nhưng không tự atomic với email gửi từ dịch vụ bên ngoài.

Hãy luôn phát biểu: **thao tác nào atomic, đối với ai, và trên những tài nguyên nào?**

## 7. Thứ tự xảy ra trước (*happens-before*)

Để suy luận nhiều tác vụ, cần quan hệ thứ tự mạnh hơn việc một log tình cờ hiển thị trước log khác.

Ta ký hiệu:

\[
a\prec b
\]

để diễn đạt sự kiện \(a\) **happens-before** sự kiện \(b\) theo mô hình đang dùng. Quan hệ này được xây từ những ràng buộc như:

1. **Program order** trong một tác vụ, ở những phạm vi ngữ nghĩa phù hợp.
2. **Synchronization order** do lock, signal, queue, atomic operation hoặc cơ chế tương ứng tạo ra.
3. **Tính bắc cầu**: nếu \(a\prec b\) và \(b\prec c\), suy ra \(a\prec c\).

Không có quan hệ happens-before giữa hai sự kiện **không đồng nghĩa hai sự kiện xảy ra cùng một thời điểm vật lý**. Nó có nghĩa từ những quan hệ được định nghĩa ta **không suy ra được thứ tự bắt buộc** giữa chúng.

### 7.1. Sơ đồ thứ tự từng tác vụ

~~~text
Thread A:   A1 --------> A2 --------> A3

Thread B:   B1 --------> B2 --------> B3

Nếu không có cạnh đồng bộ A <-> B,
ta chỉ biết các thứ tự nội bộ từng thread.
~~~

Thứ tự liên tác vụ có thể bổ sung khi một thread **release lock**, thread khác **acquire lock** theo hợp đồng; hoặc khi truyền dữ liệu qua một primitive đồng bộ có bảo đảm phù hợp.

### 7.2. Một ràng buộc đồng bộ

~~~text
Thread A                      Thread B
--------                      --------
ghi data = 42
release synchronization
                     ---->
                              acquire synchronization
                              đọc data
~~~

Nếu primitive được sử dụng đúng và memory model quy định **release/acquire synchronization**, thay đổi đối với `data` trước release có thể được công bố cho thread B sau acquire theo những bảo đảm cụ thể.

**Không thể thay release/acquire bằng một biến Boolean thường trong C/C++ mà mặc định có cùng hiệu lực.** Điều cần dùng là primitive atomic/lock/condition theo tài liệu của ngôn ngữ.

### 7.3. Partial order thay vì luôn total order

Hai sự kiện độc lập có thể **không so sánh được bằng happens-before**. Hệ thống vì vậy có một **thứ tự bộ phận (partial order)**, không nhất thiết có một thứ tự tuyệt đối bắt buộc giữa mọi sự kiện.

Một lịch thực thi cụ thể là một **linear extension** của các ràng buộc bộ phận ấy trong mô hình interleaving: nó chọn một thứ tự tổng hợp lệ nhưng vẫn tôn trọng những cạnh bắt buộc.

### 7.4. Lưu ý về tầng ngữ nghĩa

Các chi tiết chính xác của happens-before thuộc **memory model cụ thể**. Trong C++, Java, JavaScript với SharedArrayBuffer hay các runtime Python, primitive và ràng buộc không hoàn toàn giống nhau.

Hãy dùng quan hệ này như **công cụ tư duy**, nhưng khi viết code thật phải tra **hợp đồng của đúng API và ngôn ngữ**, không suy luận theo một sơ đồ tự đặt mà bỏ qua quy định đó.

## 8. Sequential consistency và khi mô hình xen kẽ chưa đủ

**Sequential consistency (SC)** là mô hình trong đó kết quả như thể các thao tác của những tác vụ được xen thành **một thứ tự tổng**, tôn trọng thứ tự thao tác của từng tác vụ.

### 8.1. Mô hình SC dễ học

~~~text
A: store x = 1
A: load y

B: store y = 1
B: load x
~~~

Trong mô hình SC, ta xét mọi cách xen các thao tác mà vẫn giữ **store của A trước load của A**, và **store của B trước load của B**.

Nhưng trong nhiều ngôn ngữ/phần cứng, truy cập không đồng bộ tới bộ nhớ chung **không tự có bảo đảm SC**. CPU, compiler và runtime có thể tổ chức truy cập khác trong phạm vi được phép.

### 8.2. Memory model cho phép hoặc cấm những quan sát nào?

Một **memory model** mô tả các quy tắc về:

- Thứ tự quan sát được của load/store.
- Khi nào cập nhật của một thread trở nên nhìn thấy ở thread khác.
- Những hành động đồng bộ tạo happens-before.
- Các bảo đảm về atomic operations và memory ordering.

Nó là một phần cần thiết để giải thích vì sao **“tôi đã ghi biến A trước biến B trong mã nguồn”** không tự bảo đảm thread khác **thấy A mới ngay khi thấy B mới**, nếu không có đồng bộ.

### 8.3. Không coi volatile là mutex

Trong C/C++, `volatile` không phải công cụ tổng quát để đồng bộ dữ liệu giữa thread. Nó có mục đích khác theo ngữ nghĩa ngôn ngữ, ví dụ những truy cập được xem là quan sát được ở các tình huống phù hợp. Đối với dữ liệu dùng chung giữa thread, cần `std::atomic`, mutex hoặc primitive được chỉ định đúng.

Tương tự, **memory barrier** không sửa một thuật toán sai về tính nguyên tử nếu chương trình vẫn cần gộp “kiểm tra–cập nhật” thành một hành động không bị xen.

### 8.4. Những thứ không nên khẳng định

Không đúng khi nói:

> “Nếu chạy thử 100 lần đều ra cùng kết quả thì chương trình chắc chắn sequentially consistent.”

Kiểm thử một số lịch không định nghĩa memory model. Cũng không đúng khi nói:

> “Thấy một giá trị cũ là bằng chứng RAM bị hỏng.”

Có thể đó là **race, thiếu đồng bộ, cache/stale state hoặc một mô hình nhất quán khác**. Cần xác định vị trí lưu trữ, ngôn ngữ, API và ranh giới quan sát.

## 9. Hợp đồng của lock, critical section và phạm vi bảo vệ

Một **mutex/lock** cho phép chương trình định nghĩa vùng mà **chỉ một tác vụ đang giữ lock** được đi vào cùng lúc theo cơ chế được hỗ trợ.

### 9.1. Vùng bảo vệ phải bao trọn bất biến

Sai:

~~~python
# Phản mẫu: lock chỉ bảo vệ lần đọc, không bảo vệ cập nhật
with lock:
    old = counter[0]

new_value = old + 1

with lock:
    counter[0] = new_value
~~~

Hai thread vẫn có thể đọc cùng `old` rồi ghi cùng `new_value`. Việc “có lock ở đâu đó” chưa đủ.

Đúng hơn khi cần một phép tăng không mất:

~~~python
with lock:
    counter[0] = counter[0] + 1
~~~

Ranh giới lock phải bao trọn **read–modify–write** của cùng trạng thái.

### 9.2. Critical section càng dài càng tốt?

Không. Giữ lock quá lâu làm tăng **contention**, giảm khả năng song song và tạo nguy cơ deadlock nếu gọi I/O hoặc callback phức tạp trong lock.

Quy tắc thực tế:

- Xác định **bất biến cần bảo vệ**.
- Giữ trong lock những bước cần atomic theo bất biến ấy.
- Tránh làm I/O mạng/blocking không cần thiết trong lock.
- Dùng **snapshot/copy** để xử lý nặng ngoài lock khi hợp đồng cho phép.

Không được tối ưu bằng cách **di chuyển nửa phép cập nhật ra ngoài lock** như phản mẫu ở 9.1.

### 9.3. Khóa bảo vệ dữ liệu, không bảo vệ mọi nơi

Lock chỉ có tác dụng nếu **mọi đường truy cập liên quan đều tuân thủ chính sách**. Nếu một thread dùng lock nhưng thread khác đọc/ghi trực tiếp object, bất biến vẫn có thể bị phá.

### 9.4. Thứ tự lấy nhiều lock

~~~text
Thread A: giữ L1 -> chờ L2
Thread B: giữ L2 -> chờ L1
~~~

Có thể gây deadlock. Một cách giảm rủi ro là quy định **thứ tự lấy lock toàn cục**:

~~~text
Mọi đường code cần cả hai:
  acquire L1
  acquire L2
  thao tác
  release L2
  release L1
~~~

Phải giữ thứ tự ở **toàn bộ code path** liên quan, không chỉ ở một hàm.

## 10. Event, condition và queue: tạo quan hệ thứ tự đúng cách

Không phải bài toán nào cũng cần nhiều thread cùng sửa một object. Nhiều khi điều cần thiết là **một thread thông báo và một thread đợi**.

### 10.1. Event báo đã sẵn sàng

~~~python
import threading

ready = threading.Event()
result: list[int] = []


def producer() -> None:
    result.append(42)
    ready.set()


def consumer() -> None:
    if not ready.wait(timeout=2):
        raise TimeoutError("Chưa có kết quả")
    assert result == [42]


t1 = threading.Thread(target=producer)
t2 = threading.Thread(target=consumer)
t2.start()
t1.start()
t1.join()
t2.join()
~~~

Theo hợp đồng `threading.Event`, consumer đợi cờ được đặt trước khi xử lý kết quả. Đây là **đồng bộ có chủ đích** thay vì `while not ready: pass`.

Nếu exception xảy ra trong thread, `join` không tự chuyển exception sang thread gọi; mã production cần cơ chế **truyền lỗi** (ví dụ Future, queue hoặc ô kết quả được bảo vệ).

### 10.2. Condition variable: đợi predicate chứ không đợi “một lần notify”

Khi dùng condition variable, cần kiểm tra **điều kiện dữ liệu** trong vòng `while`:

~~~python
import threading

condition = threading.Condition()
items: list[str] = []


def get_item() -> str:
    with condition:
        while not items:
            condition.wait()
        return items.pop(0)


def put_item(item: str) -> None:
    with condition:
        items.append(item)
        condition.notify()
~~~

**Tại sao `while` thay vì `if`?** Một thread được đánh thức có thể thấy predicate **không còn đúng** vì thread khác đã lấy item, hoặc vì cơ chế wakeup theo API. Cần luôn xem lại điều kiện dưới lock.

Đoạn minh họa không cung cấp shutdown, timeout, giới hạn backlog hoặc nhiều consumer hoàn chỉnh; đó là những yêu cầu cần bổ sung trong hệ thống thật.

### 10.3. Queue chuyển quyền sở hữu item

~~~python
import queue
import threading

jobs: queue.Queue[int | None] = queue.Queue(maxsize=4)
results: list[int] = []


def worker() -> None:
    while True:
        value = jobs.get()
        try:
            if value is None:
                return
            results.append(value * value)
        finally:
            jobs.task_done()


t = threading.Thread(target=worker)
t.start()
for number in (2, 3, 4):
    jobs.put(number)
jobs.put(None)       # Sentinel
jobs.join()
t.join()

assert results == [4, 9, 16]
~~~

Ở ví dụ chỉ có **một worker**, kết quả theo thứ tự nhận item. Nếu có nhiều worker, hoàn thành **có thể khác thứ tự**; nếu thứ tự kết quả quan trọng, phải lưu chỉ số ban đầu hoặc thiết kế ordering.

Queue giúp tách producer và consumer, nhưng **không tự tạo tính bền vững**. Queue nằm trong RAM có thể mất item khi process crash; thông điệp gửi qua broker phân tán có thêm hợp đồng ack, redelivery và thứ tự riêng.

## 11. Bất biến và tính đúng trước mọi lịch

Để kiểm tra tính đúng chương trình đồng thời, thay vì chỉ hỏi “lần này trả bao nhiêu?”, hãy phát biểu **bất biến (invariant)** phải luôn giữ.

### 11.1. Bộ đếm không mất cập nhật

Giả sử ban đầu \(c_0\), mỗi yêu cầu tăng hợp lệ cần tăng 1 đúng một lần. Sau \(k\) cập nhật **thành công theo hợp đồng**:

\[
c=c_0+k.
\]

Nếu hai lời gọi đều được coi thành công nhưng \(c\) chỉ tăng 1, bất biến thất bại.

### 11.2. Đặt chỗ với sức chứa

Với sức chứa \(K\), số chỗ đã cấp \(R\):

\[
0\le R\le K.
\]

Một lịch xen kẽ khiến \(R=K+1\) là lỗi cho dù **mỗi request riêng lẻ** đã kiểm tra “còn chỗ” trước khi ghi.

### 11.3. Dữ liệu liên quan phải nhất quán

Giả sử hệ thống giữ:

- Tập người đã đăng ký \(U\).
- Bộ đếm số người đã đăng ký \(R\).

Bất biến:

\[
R=|U|.
\]

Nếu thread A thêm một người vào tập còn thread B đọc bộ đếm chưa cập nhật, B có thể thấy snapshot **không nhất quán**. Nếu hai trường cần được đọc cùng nhau, giao diện đọc phải có cơ chế tạo **snapshot nhất quán** hoặc khóa/giao dịch phù hợp.

### 11.4. Safety và liveness

Hai loại tính chất quan trọng:

- **Safety:** điều xấu không xảy ra. Ví dụ “không bao giờ có hai suất cho một ghế duy nhất”.
- **Liveness:** điều tốt cuối cùng sẽ xảy ra, trong phạm vi giả thiết tiến triển. Ví dụ “job hợp lệ cuối cùng được xử lý hoặc báo lỗi hữu hạn”.

Lock có thể giúp safety nhưng thiết kế sai có thể gây **deadlock**, vi phạm liveness. Timeout có thể giúp tránh đợi vô hạn nhưng không tự tạo atomicity của cập nhật.

### 11.5. Kết quả xác định mặc dù lịch không xác định

Nếu các thao tác được đồng bộ đúng, bộ đếm cuối **luôn tăng đúng \(k\)**, dù thứ tự thread lấy lock thay đổi mỗi lần.

~~~text
Lịch A trước B -> counter = 7
Lịch B trước A -> counter = 7
~~~

**Lịch thực thi không xác định nhưng kết quả cuối có thể xác định.** Đây là mục tiêu hữu ích của nhiều chương trình song song.

## 12. Linearizability: hành vi như thể từng thao tác xảy ra tại một điểm

Một tiêu chuẩn mạnh cho các đối tượng dùng chung là **linearizability**. Ở mức trực giác, mỗi thao tác đồng thời trông như xảy ra **tức thời tại một điểm nào đó giữa lúc được gọi và lúc trả kết quả**, sao cho:

1. Có một thứ tự tuần tự hợp lệ của các thao tác.
2. Thứ tự đó tôn trọng **real-time order**: nếu thao tác A đã trả xong trước khi B bắt đầu, A phải đứng trước B.
3. Kết quả trả về đúng theo đặc tả đối tượng.

### 12.1. Ví dụ bộ đếm

Giả sử hai lời gọi `increment()` chồng lấn, mỗi lời gọi trả giá trị sau khi tăng:

~~~text
Thread A: call inc ---------------- return 6
Thread B:        call inc -------------- return 7
~~~

Đối với bộ đếm ban đầu 5, kết quả **6 và 7** có thể tương ứng thứ tự tuyến tính A→B. Nếu A trả 7 và B trả 6, thứ tự có thể là B→A **nếu hai lời gọi chồng lấn về thời gian**.

Nhưng nếu A đã trả 6 rồi B **mới bắt đầu**, một implementation trả 6 cho B sẽ vi phạm hợp đồng tăng nguyên tử (và linearizability).

### 12.2. Linearization point

Một implementation có thể có **điểm tuyến tính hóa**:

- Ở phép cập nhật atomic của bộ đếm.
- Ở thao tác thay đổi trạng thái dưới lock.
- Ở một bước commit/compare-and-swap, tùy giao diện.

Điểm này là khái niệm dùng để chứng minh **hành vi quan sát**, không nhất thiết là một dòng mã duy nhất mà debugger có thể chỉ ra trong mọi thuật toán.

### 12.3. Linearizability và serializability khác nhau

- **Linearizability:** thường nói về các thao tác trên đối tượng/dịch vụ dùng chung và quan hệ real-time của các lời gọi.
- **Serializability:** trong CSDL, nói về hiệu ứng của nhiều transaction tương đương một lịch tuần tự nào đó.

Một hệ thống có thể có transaction serializable theo cơ chế DB nhưng **không bảo đảm strict serializability** hoặc real-time order theo nghĩa linearizability ở mọi API phân tán. Không nên dùng hai thuật ngữ thay thế cho nhau.

### 12.4. Đặt yêu cầu vừa đủ

Không phải mọi dashboard hoặc log đều cần linearizability: đôi khi **eventual consistency** được chấp nhận. Nhưng đối với **quyền sở hữu một suất duy nhất, quyết định tài chính và khóa duy nhất**, cần xem kỹ điều kiện bất biến và cơ chế nhất quán ở nguồn có thẩm quyền.

Mục tiêu là chọn **mức bảo đảm đúng theo nghiệp vụ**, không áp dụng mức mạnh nhất một cách không cân nhắc chi phí.

## 13. TOCTOU: kiểm tra đúng lúc này chưa chắc còn đúng lúc sử dụng

**Time-of-check to time-of-use (TOCTOU)** là một loại race condition xảy ra khi chương trình:

1. Kiểm tra một điều kiện về trạng thái.
2. Có khoảng trống thời gian trước khi hành động.
3. Một tác vụ khác thay đổi trạng thái đó.
4. Hành động dựa trên thông tin đã **cũ**.

### 13.1. Một mẫu lỗi phổ biến

~~~python
# GIẢ MÃ minh họa: không an toàn khi có writer đồng thời.
if seats_remaining > 0:
    seats_remaining -= 1
    create_enrollment()
~~~

Ngay cả khi mỗi lệnh Python được thực hiện đúng, hai yêu cầu có thể cùng thấy `seats_remaining == 1` rồi **cùng tin mình có quyền đặt chỗ cuối**.

### 13.2. Kiểm tra tệp trước khi tạo

Một ví dụ khác:

~~~python
from pathlib import Path

path = Path("submission.txt")

# Phản mẫu nếu mục tiêu là tạo tệp duy nhất dưới cạnh tranh:
if not path.exists():
    path.write_text("first writer", encoding="utf-8")
~~~

Giữa `exists()` và `write_text()`, tiến trình khác có thể tạo tệp. Nếu yêu cầu “không được ghi đè file đã tồn tại”, hai bước riêng không có bảo đảm nguyên tử.

Một API có **cơ chế tạo độc quyền** phù hợp sẽ tốt hơn cho trường hợp này:

~~~python
from pathlib import Path

path = Path("submission.txt")

try:
    with path.open("x", encoding="utf-8") as f:
        f.write("first writer")
except FileExistsError:
    print("Tệp đã tồn tại, không ghi đè")
~~~

Chế độ `"x"` yêu cầu **tạo mới độc quyền** theo hợp đồng API trên hệ thống tệp được hỗ trợ. Bảo đảm thực tế còn phụ thuộc filesystem và môi trường; thao tác ghi nội dung **sau khi đã tạo thành công** vẫn có thể thất bại giữa chừng, để lại tệp chưa hoàn chỉnh.

### 13.3. Không chỉ thêm lock sau bước kiểm tra

~~~text
check condition    (ngoài lock)
acquire lock
write state
release lock
~~~

Mẫu này vẫn có thể sai vì điều kiện có thể thay đổi **trước khi lấy lock**. Một cách sửa là **kiểm tra và cập nhật trong cùng critical section** khi toàn bộ người truy cập dùng chung lock:

~~~text
acquire lock
check condition
if allowed:
    update state
release lock
~~~

Nếu điều kiện nằm trong CSDL hoặc dịch vụ khác, **lock RAM của một tiến trình không đủ**; cần atomic conditional update/transaction/constraint ở nguồn dữ liệu có thẩm quyền.

### 13.4. Tên khái niệm không phải giải pháp

Nói “đây là TOCTOU” chỉ là bước chẩn đoán. Cần xác định **khoảng trống kiểm tra–sử dụng ở đâu**, ai có thể chen vào, và primitive nào có thể gộp **điều kiện với hành động** thành một ranh giới đúng.

## 14. Transaction CSDL và lịch xen kẽ giữa nhiều yêu cầu

Một transaction không phải chỉ là những câu SQL được chạy cùng một hàm. Hệ quản trị cơ sở dữ liệu quy định các tính chất **atomicity, consistency, isolation và durability (ACID)** theo hợp đồng; trong đó **isolation** quyết định những dạng xen kẽ và quan sát nào được cho phép.

### 14.1. Lost update ở cấp transaction

Giả sử số chỗ trống ban đầu bằng 1:

~~~text
Transaction A                   Transaction B
-------------                   -------------
SELECT seats -> 1
                                SELECT seats -> 1
tính seats mới = 0
                                tính seats mới = 0
UPDATE seats = 0
COMMIT
                                UPDATE seats = 0
                                COMMIT
~~~

Hai transaction đều tin đã đặt một chỗ, nhưng số chỗ trống chỉ giảm một lần. Tùy isolation level, locking/MVCC và mã SQL, hệ quản trị có thể **ngăn, chặn, abort hoặc cho phép** những lịch cụ thể. Không nên đoán từ một bảng trace chung rằng mọi CSDL sẽ hành xử giống nhau.

### 14.2. Cập nhật có điều kiện tại nguồn có thẩm quyền

Một cách diễn đạt SQL minh họa:

~~~sql
UPDATE courses
SET seats_remaining = seats_remaining - 1
WHERE course_id = :course_id
  AND seats_remaining > 0;
~~~

Ứng dụng phải kiểm tra **số hàng đã cập nhật** để biết có giữ chỗ được hay không. Cần đặt thao tác này cùng **tạo bản ghi đăng ký** trong giao dịch thích hợp và xử lý xung đột/ràng buộc khi nhiều yêu cầu đồng thời.

Không nên làm:

~~~text
SELECT seats_remaining
nếu > 0 thì UPDATE ...      -- cách kiểm tra rồi ghi rời rạc
~~~

mà không có cơ chế bảo vệ, vì đó chính là khoảng trống TOCTOU.

### 14.3. Isolation level không chỉ là một công tắc “an toàn”

Những mức isolation và cơ chế khác nhau có thể cho phép hoặc ngăn:

- **Dirty read:** đọc dữ liệu chưa commit của transaction khác.
- **Non-repeatable read:** đọc cùng dữ liệu hai lần nhận giá trị khác vì transaction khác.
- **Phantom:** tập hàng thỏa predicate thay đổi.
- **Lost update:** kết quả ghi đè làm mất thay đổi của một transaction khác.
- **Write skew:** các transaction sửa các hàng khác nhau dựa trên snapshot có thể cùng phá một bất biến nhiều hàng.

Tên isolation level và **cách hiện thực thực tế** có thể khác nhau giữa DBMS. Ví dụ, một số hệ dùng MVCC, một số dùng khóa hoặc cơ chế kết hợp. Phải xác minh **bảo đảm cụ thể của DBMS đang dùng** với bất biến nghiệp vụ.

### 14.4. Write skew: không chỉ có cùng một hàng bị ghi

Giả sử bệnh viện cần **ít nhất một bác sĩ trực**. Hai bác sĩ A, B đều đang trực:

~~~text
T1: thấy B đang trực -> cho A nghỉ
T2: thấy A đang trực -> cho B nghỉ
~~~

Nếu hai transaction cùng thấy snapshot cũ rồi cập nhật **hai hàng khác nhau**, trạng thái sau cùng có thể **không còn bác sĩ nào trực**, dù không có hai transaction cùng ghi một hàng.

Đây là ví dụ điển hình để thấy rằng **bảo vệ khỏi lost update trên cùng một row chưa đủ để bảo vệ bất biến liên hàng**. Cần isolation và/hoặc khóa/ràng buộc phù hợp để bảo vệ điều kiện “luôn có ít nhất một người trực”.

### 14.5. Serializable và retry

Một hệ quản trị hỗ trợ **serializable transactions** nhằm đảm bảo kết quả tương đương một thứ tự tuần tự của các transaction được commit. Một số transaction xung đột có thể bị **abort** và ứng dụng cần thử lại có kiểm soát.

Khi retry:

- Có thể cần tạo lại transaction từ đầu.
- Không phát email hoặc gọi API có tác dụng phụ không idempotent trong phần có thể retry một cách mù quáng.
- Dùng **idempotency key/outbox** nếu có tác dụng phụ qua nhiều hệ thống.

**Serializable** không đồng nghĩa mọi yêu cầu sẽ hoàn thành ngay hay không bao giờ gặp deadlock/serialization failure.

## 15. Compare-and-swap, optimistic concurrency và vấn đề ABA

Ngoài lock, một kỹ thuật đồng bộ thường gặp là **compare-and-swap (CAS)**. Ở mức khái niệm:

~~~text
CAS(location, expected, replacement):
    nếu location vẫn bằng expected:
        ghi replacement theo cơ chế nguyên tử được bảo đảm
        trả success
    ngược lại:
        không ghi
        trả failure
~~~

### 15.1. Một vòng retry

~~~text
repeat:
    old := atomic_read(counter)
    new := old + 1
until CAS(counter, old, new) succeeds
~~~

Nếu thread khác đã sửa counter giữa lần đọc và CAS, thao tác CAS thất bại; thread thử lại với **giá trị mới**. Khi sử dụng primitive atomic đúng và memory ordering phù hợp, có thể tránh lost update.

Đây là **giả mã**, không phải hàm Python `CAS` có sẵn trên mọi object. Một implementation đúng cần API atomic thật của ngôn ngữ/nền tảng, kiểu dữ liệu phù hợp và lập luận về tiến triển.

### 15.2. Optimistic concurrency với phiên bản

Ở CSDL, một biến thể thường dùng là **version field**:

~~~text
Read:
  balance = 100
  version = 8

Write:
  UPDATE ... SET balance=120, version=9
  WHERE id=... AND version=8
~~~

Nếu một transaction khác đã đổi version từ 8 thành 9, lần cập nhật theo version 8 không thành công. Ứng dụng nhận ra **xung đột** thay vì âm thầm ghi đè.

~~~sql
UPDATE wallets
SET balance = :new_balance,
    version = version + 1
WHERE wallet_id = :wallet_id
  AND version = :expected_version;
~~~

Ứng dụng phải kiểm tra **row count**, xác định có cần retry hay trả conflict, và bảo đảm phép tính số dư/ràng buộc nghiệp vụ thích hợp.

### 15.3. ABA: giá trị quay về giống cũ chưa chắc trạng thái chưa đổi

Giả sử thread T1 đọc giá trị A, rồi tạm dừng. T2 đổi A→B→A. Khi T1 tiếp tục, CAS chỉ so **giá trị hiện tại** và thấy vẫn là A, nên có thể thành công.

~~~text
T1 đọc A
T2 sửa A -> B
T2 sửa B -> A
T1 CAS expected A -> C (có thể thành công)
~~~

Trong một số thuật toán lock-free với con trỏ hoặc cấu trúc động, việc trạng thái đã **đổi đi rồi quay về** có thể làm sai giả thiết về lifetime/đồ thị, dù giá trị so sánh bằng nhau.

Một số cách xử lý gồm **gắn version/tag**, hazard pointers, epoch-based reclamation hoặc chiến lược quản lý bộ nhớ phù hợp. ABA không phải lúc nào cũng là lỗi: nó chỉ gây vấn đề khi thuật toán **cần phát hiện lịch sử thay đổi**, không chỉ quan tâm giá trị hiện tại.

### 15.4. Lock-free không có nghĩa dễ hơn

Thuật toán lock-free có thể giảm một số kiểu blocking nhưng cần chứng minh:

- Atomicity đúng.
- Memory ordering đúng.
- Không dùng vùng nhớ đã hết lifetime.
- Không bị ABA nguy hiểm.
- Thuộc tính **progress** (lock-free/wait-free) theo định nghĩa áp dụng.

Không nên viết một thuật toán lock-free tùy tiện chỉ để “tránh mutex” khi một lock đơn giản đã đáp ứng yêu cầu và tải thực tế.

## 16. Coroutine và điểm `await`: xen kẽ ngay cả trên một thread

Trong `asyncio` của Python, các coroutine trong event loop thường có thể **nhường quyền** tại các điểm `await` phù hợp. Vì vậy ứng dụng async có thể có race condition **dù không có hai OS thread chạy Python song song**.

### 16.1. Một ví dụ lost update trong async

~~~python
import asyncio


async def unsafe_increment(state: dict[str, int]) -> None:
    current = state["count"]
    await asyncio.sleep(0)      # Nhường quyền có chủ đích
    state["count"] = current + 1


async def main() -> int:
    state = {"count": 0}
    await asyncio.gather(
        unsafe_increment(state),
        unsafe_increment(state),
    )
    return state["count"]


assert asyncio.run(main()) == 1
~~~

Hai coroutine đọc `count = 0` trước khi ghi vì chúng đều gặp `await asyncio.sleep(0)` sau khi đọc, cho event loop cơ hội chạy coroutine kia. Với cách tổ chức ví dụ và hành vi yield của `asyncio.sleep(0)` trong runtime được dùng, kết quả minh họa là 1. Không nên coi toàn bộ scheduling của mọi event loop đều có một thứ tự tuyệt đối dựa trên ví dụ này.

Điểm quan trọng là **hai phép đọc có thể xảy ra trước các phép ghi** khi có một điểm nhường quyền.

### 16.2. Dùng `asyncio.Lock` để bảo vệ phép chuyển trạng thái

~~~python
import asyncio


async def safe_increment(
    state: dict[str, int],
    lock: asyncio.Lock,
) -> None:
    async with lock:
        current = state["count"]
        await asyncio.sleep(0)
        state["count"] = current + 1


async def main() -> int:
    state = {"count": 0}
    lock = asyncio.Lock()
    await asyncio.gather(
        safe_increment(state, lock),
        safe_increment(state, lock),
    )
    return state["count"]


assert asyncio.run(main()) == 2
~~~

`asyncio.Lock` bảo vệ vùng quan trọng **giữa các coroutine dùng đúng cùng lock trong event loop theo API đó**. Nó **không phải mutex xuyên tiến trình** và không nhất thiết là primitive để đồng bộ các OS thread khác nhau.

### 16.3. Giữ lock qua `await` có thể là đánh đổi

Trong ví dụ ta cố tình đặt `await` **bên trong lock** để chứng minh tính nguyên tử của toàn bộ đọc–nhường–ghi. Trong mã production, đừng giữ lock qua một **network request dài** nếu có thể thiết kế khác, vì sẽ chặn nhiều coroutine khác cùng muốn trạng thái đó.

Hãy cân nhắc:

- Rút ngắn critical section.
- Lấy snapshot, xử lý I/O ngoài lock, sau đó **kiểm tra lại phiên bản**.
- Sử dụng một task duy nhất làm chủ trạng thái và nhận message.
- Đặt cập nhật ở CSDL nếu trạng thái chung qua nhiều process.

### 16.4. Hủy coroutine không tự hoàn tác I/O

Nếu một coroutine bị cancel sau khi đã gửi request tới server khác, server **có thể vẫn đang xử lý hoặc đã commit**. Cancellation chỉ là một sự kiện trong runtime cục bộ, không tự động là **transaction rollback xuyên mạng**.

## 17. Song song dữ liệu: phép giảm (*reduction*) và thứ tự kết hợp

Một bài toán tổng hợp thường có thể chia dữ liệu thành các phần, tính song song rồi **kết hợp kết quả**.

### 17.1. Tổng số nguyên với phép cộng kết hợp

Giả sử:

\[
X=[1,2,3,4,5,6].
\]

Ta chia:

\[
S_1=1+2+3=6,\qquad S_2=4+5+6=15.
\]

Tổng:

\[
S=S_1+S_2=21.
\]

Với số nguyên toán học không tràn, phép cộng **kết hợp** và **giao hoán**, nên có thể đổi cách nhóm mà vẫn được 21.

### 17.2. Floating-point không kết hợp tuyệt đối

~~~python
a = 1e16
b = -1e16
c = 1.0

left = (a + b) + c
right = a + (b + c)

assert left == 1.0
assert right == 0.0
~~~

Trong phép toán `float` Python theo hành vi IEEE 754 double thông thường, thứ tự cộng ảnh hưởng làm tròn. Vì vậy một phép **parallel reduction** trên số dấu phẩy động có thể cho **kết quả bit khác nhau theo thứ tự gom nhóm**, ngay cả khi không có race condition về bộ nhớ.

### 17.3. Những cách tăng tính tái lập

- Quy định thứ tự reduction cố định.
- Dùng thuật toán tổng bù sai số phù hợp như Kahan cho độ chính xác trong một số điều kiện.
- Dùng `math.fsum` khi thích hợp trong Python.
- So sánh số gần đúng theo dung sai **được thiết kế hợp lệ**, không thay cho tính nhất quán về nghiệp vụ.
- Lưu thông tin **seed, cấu hình và thứ tự gom nhóm** khi cần tái lập.

Không có một phương pháp duy nhất vừa nhanh nhất, vừa chính xác nhất, vừa deterministic bit-for-bit trên mọi kiến trúc.

### 17.4. Không phải thao tác nào cũng giao hoán

~~~text
Append("A"); Append("B") -> ["A", "B"]
Append("B"); Append("A") -> ["B", "A"]
~~~

Thao tác append vào danh sách có **thứ tự quan sát**. Nếu kết quả cần giữ thứ tự ban đầu của đầu vào, phải thêm **chỉ số nguồn** rồi sắp/ghép theo chỉ số, hoặc dùng cấu trúc giao tiếp bảo đảm thứ tự theo hợp đồng.

### 17.5. Parallel map độc lập dễ hơn parallel update chia sẻ

Nếu mỗi worker tính `f(x_i)` và ghi vào **slot riêng của i** mà không có chia sẻ mutable sai, bài toán thường dễ suy luận hơn việc mọi worker cùng cập nhật một bộ đếm/tập/danh sách mà không khóa.

Tách **tính toán cục bộ** khỏi **bước kết hợp có kiểm soát** là một nguyên tắc quan trọng khi thiết kế thuật toán song song.

## 18. Deadlock, livelock, starvation: lỗi tiến triển khác race condition

Mọi lỗi đồng thời không phải lỗi “hai thread cùng ghi một biến”.

### 18.1. Deadlock

~~~text
Thread A giữ Lock X -> đợi Lock Y
Thread B giữ Lock Y -> đợi Lock X
~~~

Nếu hai bên cùng chờ vô thời hạn và không có cơ chế phá vòng, không bên nào tiến triển: **deadlock**.

Các điều kiện kinh điển được thảo luận cho deadlock tài nguyên gồm **mutual exclusion, hold and wait, no preemption, circular wait**. Thứ tự lock toàn cục và cấu trúc sở hữu tài nguyên rõ ràng có thể giảm rủi ro.

### 18.2. Starvation

Một thread có thể liên tục bị bỏ qua vì scheduler/lock ưu tiên các thread khác. Những thread kia vẫn tiến triển, nhưng thread bị bỏ qua **không hoàn thành**.

Đây là **starvation**, không nhất thiết là deadlock.

### 18.3. Livelock

Hai tác vụ liên tục **thay đổi hành vi để tránh nhau** nhưng lại luôn xung đột, không hoàn tất công việc. Chúng có thể tiêu CPU hoặc gửi message liên tục: **livelock**.

Một chính sách retry vô hạn **không backoff** có thể góp phần tạo ra hành vi tương tự trong hệ thống phân tán.

### 18.4. Priority inversion

Thread ưu tiên cao cần lock do thread ưu tiên thấp nắm giữ. Thread ưu tiên trung bình liên tục chạy làm thread thấp khó được cấp CPU để nhả lock. Đây là **priority inversion**; một số hệ dùng priority inheritance/ceiling để giảm vấn đề.

### 18.5. Safety và liveness phải cùng được kiểm tra

Một thiết kế có thể không bao giờ ghi sai bộ đếm (**safety**) vì mọi thread giữ khóa theo giao diện, nhưng nếu vòng chờ không có lối ra, request cũng không hoàn thành (**liveness**).

Ngược lại, bỏ mọi lock có thể tăng throughput trong vài phép thử nhưng làm mất dữ liệu. Không nên tối ưu tiến triển bằng cách **hy sinh bất biến không được phép vi phạm**.

## 19. Hệ thống phân tán: thứ tự nhân quả và thứ tự nhận thông điệp

Trong một process đơn giản, ta còn có thể lập vết từng bước bằng một scheduler. Khi các tác vụ chạy trên **nhiều máy**, không có một **đồng hồ vật lý chung hoàn hảo** cho mọi sự kiện và thông điệp chịu độ trễ, mất kết nối hoặc retry.

### 19.1. Quan hệ happens-before theo Lamport

Trong mô hình hệ thống phân tán, quan hệ nhân quả thường được định nghĩa qua:

1. Sự kiện trước/sau trong cùng một process.
2. **Gửi một message** trước **nhận chính message đó**.
3. Tính bắc cầu.

Nếu không có quan hệ nào suy ra \(a\prec b\) hoặc \(b\prec a\), hai sự kiện được coi là **concurrent theo quan hệ nhân quả**, dù một đồng hồ tường có thể gắn timestamp khác nhau.

### 19.2. Hai thông điệp có thể đến ngược thứ tự

~~~text
Service A             Network                 Service B
---------             -------                 ---------
send M1  -------------(chậm)--------------------\
send M2  ---------(nhanh)-----------------------> receive M2
                                                 receive M1
~~~

Đây là sơ đồ của một kênh **không có bảo đảm FIFO liên thông điệp**. Những giao thức/kênh cụ thể có thể cung cấp bảo đảm thứ tự nhất định, nhưng **không tự suy rộng** từ “A gửi M1 trước M2” sang “mọi consumer ở mọi hệ thống nhận M1 trước M2”.

### 19.3. Đồng hồ Lamport

Một **logical clock** đơn giản gán số cho sự kiện:

- Trước mỗi sự kiện nội bộ/gửi, tăng counter logic theo quy tắc.
- Gửi kèm timestamp logic.
- Khi nhận một message có timestamp \(t\), cập nhật đồng hồ lên lớn hơn cả giá trị hiện tại và \(t\), ví dụ:

\[
L_{\mathrm{new}}=\max(L_{\mathrm{local}},t)+1.
\]

Nếu \(a\prec b\), timestamp Lamport được gán đúng sẽ thỏa:

\[
L(a)<L(b).
\]

**Chiều đảo không đúng tổng quát:** \(L(a)<L(b)\) **không tự chứng minh** \(a\prec b\). Hai sự kiện concurrent cũng có thể có timestamp khác nhau.

### 19.4. Vector clocks ở mức ý tưởng

Một **vector clock** giữ vector bộ đếm theo các participant trong mô hình có tập thành viên xác định. Việc so sánh theo từng thành phần có thể giúp nhận diện:

- \(V(a)<V(b)\) theo thứ tự thành phần phù hợp: có quan hệ nhân quả.
- Hai vector không so sánh được: các sự kiện concurrent.

Trong môi trường dynamic membership, scale lớn hoặc có lỗi, vector clocks có chi phí và quy tắc quản lý phức tạp hơn. Không nên xem chúng là **ID nghiệp vụ** hoặc một cách thay thế toàn bộ consensus.

### 19.5. Total order là một lựa chọn giao thức

Một số hệ thống cần mọi replica áp dụng sự kiện theo **cùng một thứ tự tổng**, ví dụ để sao chép một state machine xác định. Điều đó cần cơ chế **đồng thuận, leader, log có thứ tự hoặc giao thức khác** theo yêu cầu.

Một message queue có bảo đảm “thứ tự theo partition” chưa chắc có **thứ tự tổng trên mọi partition**. Cần đọc hợp đồng của kênh và định nghĩa **phạm vi của ordering**.

## 20. Message delivery, retry và race ở mức tác dụng phụ

Một hệ thống queue có thể giao message lại nếu consumer crash trước khi xác nhận.

~~~text
Consumer A nhận LessonCompleted(L1)
    |
    v
Ghi kết quả vào CSDL
    |
    X crash trước ack

Queue redeliver
    |
    v
Consumer B nhận lại LessonCompleted(L1)
~~~

### 20.1. At-most-once, at-least-once và exactly-once

Các hợp đồng delivery thường được mô tả:

- **At-most-once:** không tự giao lại vượt quá một lần theo phạm vi bảo đảm; có thể mất message.
- **At-least-once:** có cơ chế retry/redelivery để cố không mất message theo điều kiện; consumer có thể nhận trùng.
- **Exactly-once:** bảo đảm “đúng một lần” chỉ có ý nghĩa khi **nêu rõ phạm vi thao tác và ranh giới hệ thống**; không nên coi mọi side effect bên ngoài tự trở thành exactly-once.

Ví dụ một broker bảo đảm xử lý transaction log nội bộ không có nghĩa **gửi email tới nhà cung cấp ngoài** luôn đúng một lần dưới mọi timeout.

### 20.2. Idempotent operation

Một thao tác \(f\) có tính idempotent về **trạng thái nghiệp vụ quan sát được** khi:

\[
f(f(S))=f(S).
\]

Ví dụ đặt `completed=True` thường idempotent theo giá trị:

~~~text
set completed = true
set completed = true
=> completed vẫn true
~~~

Trong khi:

~~~text
completed_count += 1
completed_count += 1
=> tăng hai lần
~~~

không idempotent.

### 20.3. Khóa idempotency

Một hệ thống có thể dùng **event ID/request ID** ổn định, cùng unique constraint/ghi dấu xử lý **trong giao dịch phù hợp** để consumer nhận lại message mà không tạo tác dụng phụ nghiệp vụ lần hai.

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Schema chỉ minh họa. Cần **cùng transaction** giữa ghi dấu xử lý và cập nhật nghiệp vụ khi có thể; nếu ghi dấu trước rồi cập nhật thất bại hoặc ngược lại, thiết kế có thể gây mất việc hoặc xử lý lặp.

### 20.4. Cùng ID nhưng khác payload

Nếu client sử dụng lại một idempotency key cho hai yêu cầu **khác nội dung**, API cần chính sách rõ: từ chối xung đột, trả kết quả cũ có kiểm tra fingerprint, hoặc cách khác được tài liệu hóa. Không nên âm thầm coi hai nghiệp vụ khác nhau là cùng một lệnh chỉ vì key trùng.

### 20.5. Timeout không xác định kết quả

Nếu client timeout sau khi gửi yêu cầu ghi, server có thể:

- Chưa nhận request.
- Đang xử lý.
- Đã commit nhưng mất phản hồi.
- Đã thất bại và sẽ trả lỗi muộn.

Vậy trạng thái client lúc đó là **chưa biết kết quả**, không phải chắc chắn “chưa ghi”. API cần cách **tra cứu, đối soát hoặc retry idempotent**.

## 21. Những nguồn nondeterminism khác race

Không phải mọi kết quả khác nhau giữa hai lần chạy là lỗi đồng bộ.

### 21.1. Randomness

~~~python
import random

rng = random.Random(123)
sequence = [rng.randint(1, 6) for _ in range(4)]
~~~

Với cùng seed và cùng thuật toán RNG/môi trường tương thích, có thể tái lập một dãy. Nếu mỗi thread **cùng dùng một RNG mutable không được phân luồng rõ**, kết quả có thể phụ thuộc thứ tự gọi; lúc đó cần quy định seed/stream riêng hoặc đồng bộ.

### 21.2. Đồng hồ hệ thống

~~~python
import time

timestamp = time.time()
~~~

Kết quả thay đổi theo thời điểm. Wall-clock time còn có thể bị điều chỉnh; để đo **khoảng thời gian**, thường cần đồng hồ monotonic theo API phù hợp.

### 21.3. I/O và môi trường

Thứ tự file được liệt kê, packet mạng tới, external API trả dữ liệu, hoặc kết quả truy vấn SQL **không có ORDER BY** có thể không có thứ tự ổn định theo hợp đồng. Một query thiếu yêu cầu sắp xếp không được coi là deterministic chỉ vì luôn thấy cùng thứ tự trong vài lần thử.

### 21.4. Floating-point

Như phần 17, thứ tự giảm song song trên số dấu phẩy động có thể tạo sai khác do **làm tròn**, ngay cả khi mọi worker chỉ tính dữ liệu riêng và không có lost update.

### 21.5. Nondeterminism có thể được chấp nhận

Trong một nhóm thumbnail được tải song song, kết quả có thể hoàn thành theo thứ tự khác nhau. Nếu UI luôn ghép theo **ID vị trí** và hiển thị đúng hình, hợp đồng được giữ.

Ngược lại, nếu UI append theo thứ tự hoàn thành nhưng nghiệp vụ cần giữ thứ tự gốc, đó là lỗi thiết kế **ordering**.

### 21.6. Nondeterminism và unpredictability khác nhau

**Nondeterminism** trong mô hình tính toán nghĩa là có nhiều kết quả/đường đi hợp lệ theo quan hệ chuyển. **Unpredictability** mang tính thực tiễn: khó dự đoán lịch thực tế trước khi chạy. Một hệ thống có thể deterministic ở cấp trạng thái đầy đủ nhưng **khó dự đoán** nếu ta không kiểm soát scheduler, network và đồng hồ.

Trong chứng minh, điều quan trọng là **định nghĩa rõ các yếu tố được xem là đầu vào/môi trường**.

## 22. Lập vết và tái hiện một lỗi xen kẽ

Lỗi đồng thời thường khó tìm vì chỉ xuất hiện trong **một khoảng thời gian rất nhỏ**. Chỉ in thêm log có thể làm thay đổi timing và khiến lỗi biến mất.

### 22.1. Trace nên ghi gì?

Một vết kiểm thử hữu ích có:

~~~text
event_id
task/thread/process identity
logical operation / resource ID
timestamp hoặc logical sequence khi phù hợp
before/after state cần quan sát
lock acquired/released, message sent/received
transaction begin/commit/abort
request ID / idempotency key
~~~

Không nhất thiết log **mọi byte dữ liệu**. Cần kiểm soát thông tin riêng tư, token và kích thước log.

### 22.2. Một vết lost update có thể tái lập

~~~text
T0 A read count=5
T1 B read count=5
T2 A compute=6
T3 B compute=6
T4 A write count=6
T5 B write count=6
~~~

Đây là một **lịch tối giản** để chứng minh lỗi. Kỹ thuật giảm một trace dài về **chuỗi sự kiện tối thiểu vẫn gây lỗi** thường giúp tìm nguyên nhân nhanh.

### 22.3. Thời gian log không hoàn toàn là thứ tự nhân quả

Trong hệ thống phân tán, đồng hồ của hai máy có thể lệch, log có buffer, và thông điệp có độ trễ. Hai timestamp chỉ gần nhau không tự xác lập **happens-before**.

Nếu cần phân tích nhân quả, hãy sử dụng request/trace ID, message ID và **quan hệ gửi–nhận/transaction** thay vì chỉ sắp tất cả log theo timestamp và tin đó là toàn bộ sự thật.

### 22.4. Deterministic scheduler trong test

Với mô hình nhỏ, ta có thể tự điều khiển:

~~~text
Run A until just after read
Pause A
Run B until just after read
Pause B
Resume A to write
Resume B to write
Check invariant
~~~

Các công cụ kiểm thử có điều khiển scheduler, barrier hoặc fault injection giúp tạo **lịch hiếm gặp một cách chủ động**. Không nên dựa chỉ vào `sleep(0.001)` vì sleep mang tính timing và không bảo đảm lịch cần thử.

## 23. Model checking và partial-order reduction

**Model checking** là cách duyệt/truy xét các trạng thái của một mô hình để kiểm tra một tính chất logic, ví dụ **không bao giờ có hai người cùng chiếm một ghế**.

### 23.1. Một mô hình trừu tượng

~~~text
Shared state:
    seats = 1
    registered = {}

Task A:
    A1: read seats
    A2: if old > 0 then register A

Task B:
    B1: read seats
    B2: if old > 0 then register B

Invariant:
    size(registered) <= 1
~~~

Nếu phép kiểm tra ở A1/B1 tách khỏi cập nhật ở A2/B2, model checker có thể tìm **counterexample trace** nơi cả hai đọc 1 rồi cả hai đăng ký.

### 23.2. Chuyển từ trace sang sửa thiết kế

Sau khi có counterexample:

1. Xác định **các sự kiện xung đột**.
2. Xác định **bất biến bị vi phạm**.
3. Chọn primitive để **gộp/tuần tự hóa** thao tác cần thiết.
4. Cập nhật mô hình.
5. Kiểm tra lại mọi lịch trong **phạm vi mô hình**.

Một lần “model check PASS” chỉ chứng minh tính chất trong **trạng thái, số tác vụ, giới hạn dữ liệu và giả thiết mô hình đã xác định**. Nó không tự chứng minh code production với mọi tài nguyên ngoài đúng hoàn toàn.

### 23.3. Partial-order reduction

Khi hai thao tác độc lập và có thể giao hoán, nhiều lịch chỉ khác thứ tự của chúng nhưng không ảnh hưởng thuộc tính đang kiểm tra. **Partial-order reduction** khai thác điều này để giảm số lịch cần duyệt.

Ví dụ A viết một log hoàn toàn độc lập với dữ liệu B (theo mô hình không có hiệu ứng phụ giao nhau) có thể không cần thử cả hai thứ tự khi xác nhận bất biến **bộ đếm của B**.

### 23.4. Model checking khác kiểm thử ngẫu nhiên

- **Stress test:** chạy nhiều lần dưới tải và scheduling thực tế.
- **Fuzzing:** thay đổi đầu vào, lịch hoặc sự kiện môi trường.
- **Model checking:** duyệt không gian trạng thái/hành vi của một mô hình với phương pháp hệ thống.

Các kỹ thuật bổ trợ nhau. Model checking phát hiện counterexample về logic; stress test và test tích hợp giúp tìm vấn đề ở runtime, DBMS hoặc thiết bị thật.

## 24. Kiểm thử đồng thời có cấu trúc

Một bộ test cần xem **các bất biến sau mọi lần thử**, không chỉ xác nhận hàm trả về.

### 24.1. Unit test có barrier chủ động

Ta đã dùng `threading.Barrier` ở phần 3 để buộc hai thread cùng đọc giá trị cũ, tái hiện lost update. Đây là **kiểm thử dựa trên lịch xác định** cho một loại interleaving.

Sau khi thêm lock, nên kiểm tra lại:

- Hai phép tăng đều được ghi nhận.
- Không bị deadlock.
- Timeout có giới hạn nếu một thread không tiến triển.
- Exception trong worker được thu thập và báo lỗi cho test.

### 24.2. Test không được bỏ qua lỗi của worker

Một thread lỗi có thể ném exception **ở thread đó** mà không khiến lời gọi `join` của thread chính ném lại. Với `concurrent.futures`:

~~~python
from concurrent.futures import ThreadPoolExecutor


def compute_square(value: int) -> int:
    return value * value


with ThreadPoolExecutor(max_workers=2) as pool:
    future_a = pool.submit(compute_square, 3)
    future_b = pool.submit(compute_square, 4)

    assert future_a.result() == 9
    assert future_b.result() == 16
~~~

`Future.result()` giúp **lấy kết quả hoặc tái ném exception của công việc** theo hợp đồng. Test chỉ join thread rồi không kiểm tra trạng thái có thể báo **PASS giả**.

### 24.3. Stress test với nhiều tác vụ

Một ví dụ dùng counter có lock từ phần 6:

~~~python
import threading

counter = AtomicEnoughCounter()
workers = [
    threading.Thread(target=counter.increment)
    for _ in range(100)
]

for worker in workers:
    worker.start()
for worker in workers:
    worker.join()

assert counter.read() == 100
~~~

Test này xác minh một lịch thực thi với 100 công việc, không phải mọi lịch có thể có. Đối với code production, nên kết hợp với **kiểm tra memory model, code review và primitive đồng bộ đúng**.

### 24.4. Fault injection

Ở cấp dịch vụ:

- Làm một worker crash **sau commit nhưng trước ack**.
- Cho hai request cạnh tranh **cùng khóa nghiệp vụ**.
- Trễ phản hồi mạng nhưng server vẫn xử lý.
- Chặn CSDL một lúc rồi phục hồi.
- Đặt deadline ngắn và yêu cầu hủy.

Sau mỗi tình huống, kiểm tra **bất biến**, trạng thái retry và việc dọn tài nguyên.

### 24.5. Test kết quả theo hợp đồng, không theo timing may mắn

Nếu hai worker xử lý hai item độc lập, kiểm tra:

~~~text
set(results) == {result_a, result_b}
~~~

khi **thứ tự không thuộc hợp đồng**, thay vì bắt buộc danh sách đúng thứ tự hoàn thành. Nếu thứ tự **là yêu cầu**, hãy thiết kế cách giữ thứ tự và test đúng thứ tự.

Không nên “sửa test flaky” bằng cách xóa các assert nghiệp vụ quan trọng; cần xác định phần **được phép không xác định** và phần **bắt buộc xác định**.

## 25. Quy trình thiết kế chương trình đồng thời đáng tin cậy

Một cách làm có hệ thống:

### Bước 1 — Liệt kê trạng thái và chủ sở hữu

Ví dụ một hệ thống đăng ký khóa học có:

~~~text
Course.capacity
Course.seats_remaining
Enrollment(learner_id, course_id)
Request.idempotency_key
Queue.message_id
~~~

Với mỗi dữ liệu, hỏi **ai có quyền cập nhật và nguồn dữ liệu có thẩm quyền ở đâu?** Không thể chỉ dựa vào các biến RAM khi nhiều process có thể cùng thực hiện nghiệp vụ.

### Bước 2 — Viết bất biến và hợp đồng thao tác

Ví dụ:

\[
0\le seats\_remaining\le capacity.
\]

Và:

~~~text
register(learner_id, course_id):
  SUCCESS:
    Có đúng một đăng ký hợp lệ.
    Nếu đăng ký mới thì chỗ trống được giảm đúng một lần.
  ALREADY_REGISTERED:
    Không tạo đăng ký thứ hai.
  FULL:
    Không tạo đăng ký mới.
  UNKNOWN_AFTER_TIMEOUT:
    Client cần tra cứu/đối soát theo request ID.
~~~

Một hợp đồng trả kết quả **không mơ hồ** giúp thiết kế kiểm thử và retry.

### Bước 3 — Chỉ ra những thao tác tranh chấp

Vẽ vết:

~~~text
read seat count
check > 0
insert enrollment
decrement seat count
commit
~~~

Nhận diện **nơi hai request có thể cùng đọc trạng thái trước khi ai ghi** và ranh giới nào cần được bảo vệ.

### Bước 4 — Chọn primitive nhỏ nhất đủ bảo đảm

| Ranh giới chia sẻ | Cơ chế thường cân nhắc |
| --- | --- |
| Coroutine cùng event loop | `asyncio.Lock`, queue, state owner task |
| Thread chung một process | Mutex, condition, thread-safe queue, atomic |
| Process khác nhau trên cùng máy | IPC, shared memory + đồng bộ, CSDL |
| Nhiều instance web service | Transaction CSDL, conditional update, constraint |
| Message giữa dịch vụ | ID ổn định, ordering contract, idempotency |

Không chọn lock cục bộ để bảo vệ trạng thái mà **process khác có thể thay đổi trực tiếp**.

### Bước 5 — Chỉ rõ điểm hoàn tất và đường lỗi

“Thành công” có nghĩa:

- Đã tính toán trong RAM?
- Đã ghi một hàng nhưng chưa commit?
- Đã commit?
- Đã publish event?
- Consumer đã ack?
- Client đã nhận phản hồi?

Các mốc khác nhau. Lỗi hoặc timeout giữa các mốc dẫn đến **trạng thái phục hồi khác nhau**.

### Bước 6 — Tách safety khỏi liveness

Safety: không vượt sức chứa. Liveness: yêu cầu hợp lệ không bị chờ vô hạn trong giả thiết hệ thống đang phục vụ.

Một transaction serializable có thể abort do xung đột; **retry có giới hạn và backoff** là phần liveness. Retry không kiểm soát có thể gây overload và livelock.

### Bước 7 — Tối ưu sau khi đúng

Chỉ sau khi có bất biến và primitive đúng mới cân nhắc:

- Giảm thời gian giữ lock.
- Batch I/O.
- Sharding/partitioning trạng thái.
- Tăng worker.
- Chuyển sang optimistic concurrency.
- Thay đổi isolation level với chứng minh rằng bất biến vẫn được bảo vệ.

Tối ưu hóa có thể đổi **khả năng xen kẽ**; do đó cần kiểm thử lại các bất biến sau refactor.

## 26. Case study xuyên suốt: hai người cùng đặt suất cuối cùng

Một nền tảng học tập mở lớp có **sức chứa 10**, hiện còn **1 chỗ**. Hai người học A và B gần như đồng thời gửi yêu cầu đăng ký.

### 26.1. Đặc tả nghiệp vụ

Ta định nghĩa:

- \(K=10\): sức chứa.
- \(E\): tập đăng ký hợp lệ đã commit.
- \(R=K-|E|\): số chỗ trống theo mô hình không có hủy/giữ chỗ tạm.

Bất biến:

\[
0\le |E|\le K,\qquad R=K-|E|.
\]

Đồng thời mỗi cặp `(learner_id, course_id)` được đăng ký **nhiều nhất một lần**.

### 26.2. Cách làm sai: tin vào snapshot RAM

~~~python
# GIẢ MÃ: hai request trên hai worker có thể cùng đọc trạng thái cũ.
course = repository.get_course(course_id)

if course.seats_remaining > 0:
    repository.create_enrollment(learner_id, course_id)
    repository.set_seats(course_id, course.seats_remaining - 1)
~~~

Ngay cả khi mỗi request chạy tuần tự đúng logic, chúng vẫn có thể xen:

~~~text
Time   Worker A                    Worker B
----   -------------------------   -------------------------
t0     đọc seats=1
t1                                 đọc seats=1
t2     check 1 > 0 -> true
t3                                 check 1 > 0 -> true
t4     tạo enrollment A
t5                                 tạo enrollment B
t6     ghi seats=0
t7                                 ghi seats=0
~~~

Kết quả có **hai đăng ký mới nhưng bộ đếm chỉ giảm một**, vi phạm cả sức chứa lẫn sự nhất quán.

### 26.3. Vì sao chỉ khóa Python chưa đủ?

~~~python
# Chỉ minh họa phạm vi: lock này là của MỘT process.
with local_lock:
    update_database()
~~~

Nếu API có 4 worker process, mỗi worker có **local_lock riêng**. Hai request ở hai worker vẫn có thể cùng vào vùng quan trọng. Cần đặt **quyền quyết định** tại CSDL hoặc một coordinator có hợp đồng rõ.

### 26.4. Một thiết kế SQL có điều kiện

Ở mức thiết kế khái niệm, transaction có thể:

~~~sql
BEGIN;

UPDATE courses
SET seats_remaining = seats_remaining - 1
WHERE course_id = :course_id
  AND seats_remaining > 0;

-- Ứng dụng kiểm tra đúng 1 hàng được cập nhật.
-- Nếu 0 hàng: từ chối FULL hoặc phân loại nguyên nhân.
-- Nếu 1 hàng: tạo enrollment trong cùng transaction.

INSERT INTO enrollments (learner_id, course_id)
VALUES (:learner_id, :course_id);

COMMIT;
~~~

Giải pháp thực tế còn cần:

- **Unique constraint** trên `(learner_id, course_id)`.
- Chính sách nếu người học **đã đăng ký từ trước**: không nên trừ thêm một chỗ.
- Transaction đảm bảo nếu `INSERT` thất bại thì phép trừ trong cùng transaction **không được commit một mình**.
- Cách kiểm tra row count và xử lý conflict.
- Foreign key và quyền truy cập.
- Isolation/locking thích hợp trên DBMS cụ thể.

Vì `BEGIN/COMMIT` và cú pháp kiểm tra hàng bị ảnh hưởng khác nhau theo driver/DBMS, đoạn SQL là **quy trình minh họa**, chưa phải một hàm đăng ký production hoàn chỉnh.

### 26.5. Một mô hình xử lý đăng ký trùng

Lược đồ giả định:

~~~sql
CREATE TABLE enrollments (
    learner_id VARCHAR(100) NOT NULL,
    course_id VARCHAR(100) NOT NULL,
    enrolled_at TIMESTAMP NOT NULL,
    PRIMARY KEY (learner_id, course_id)
);
~~~

Ứng dụng có thể dùng transaction với bước kiểm tra/ghi được bảo vệ, hoặc thiết kế insert idempotent theo khóa và cập nhật sức chứa khi **thực sự có đăng ký mới**. Không được tính mọi request retry như một đăng ký mới.

### 26.6. Điểm tuyến tính hóa của “giữ chỗ”

Hợp đồng `register` nên làm cho các lời gọi cạnh tranh **trông như có một thứ tự**:

~~~text
register(A) -> SUCCESS
register(B) -> FULL
~~~

hoặc:

~~~text
register(B) -> SUCCESS
register(A) -> FULL
~~~

Cả hai đều hợp lệ nếu hai request chồng lấn và business rule không ưu tiên A/B. Không hợp lệ:

~~~text
register(A) -> SUCCESS
register(B) -> SUCCESS
với chỉ một chỗ trống
~~~

**Kết quả chọn A hay B có thể nondeterministic**, nhưng bất biến “không cấp quá một chỗ” phải luôn deterministic theo nghĩa **luôn được bảo toàn**.

### 26.7. Nếu client timeout

~~~text
Client A gửi register(request_id=R1)
       |
       v
Server commit enrollment A
       |
       X response bị mất
       |
Client A thấy timeout
~~~

Client A **không thể suy ra mình chưa được đăng ký**. Hệ thống nên cho phép tra cứu theo request/learner ID và hỗ trợ retry idempotent theo hợp đồng. Nếu gửi lại với một request ID mới và server không nhận diện đăng ký đã tồn tại, có thể phát sinh tác dụng phụ trùng.

### 26.8. Nếu gửi sự kiện sau commit

Nếu đăng ký thành công cần gửi `EnrollmentCreated`:

~~~text
commit enrollment
publish event
~~~

Worker có thể crash giữa hai bước, để lại đăng ký **không có event tương ứng**. **Transactional outbox** là một kỹ thuật ghi ý định phát event cùng transaction với dữ liệu, rồi publisher phát ra sau; consumer phải xử lý redelivery/idempotency.

Không có một “lock” xuyên CSDL + broker + email tự động giải quyết mọi hiệu ứng.

### 26.9. Bộ test phải tạo xung đột

Những bài kiểm tra tối thiểu:

1. Đăng ký khi còn đúng một chỗ, hai người cùng gửi.
2. Cùng một người gửi hai request đồng thời.
3. Có một transaction thất bại sau bước update.
4. Client timeout sau commit rồi gửi lại.
5. Worker crash sau commit nhưng trước publish/ack.
6. Nhiều instance server ở hai process/máy.
7. Thay đổi số chỗ/hủy đăng ký đồng thời nếu nghiệp vụ hỗ trợ.

Mỗi test phải kiểm tra **CSDL cuối**, các row duy nhất, bộ đếm và trạng thái phản hồi; không chỉ kiểm tra “không có exception”.

### 26.10. Tính không xác định được phép ở đâu?

| Khía cạnh | Có thể không xác định? | Bất biến bắt buộc |
| --- | --- | --- |
| Người A hay B giành chỗ cuối | Có, nếu không có quy tắc ưu tiên | Không quá một người thành công |
| Thứ tự log của hai request | Có | Log vẫn gắn đúng request ID |
| Worker nào xử lý | Có | Kết quả gắn đúng người học |
| Số lần message được consumer nhận | Có thể trùng theo broker | Tác dụng phụ nghiệp vụ không trùng |
| Giá trị `seats_remaining` cuối | Không tùy tiện | Bằng \(K-|E|\) |
| Quyền đăng ký | Không tùy tiện | Chỉ người đủ điều kiện |

Điều quan trọng nhất là **không cố triệt tiêu toàn bộ bất định về lịch**, mà **giới hạn các trạng thái có thể quan sát về tập trạng thái hợp lệ**.

## 27. Phản mẫu và lỗi tư duy thường gặp

| Phản mẫu | Tại sao nguy hiểm? | Hướng xử lý |
| --- | --- | --- |
| “Chạy lại không lỗi nghĩa là thread-safe.” | Một số lịch hiếm gây lỗi. | Phát biểu bất biến, tạo test lịch xung đột. |
| “Một dòng `+=` chắc chắn atomic.” | Có thể là nhiều bước; phụ thuộc runtime/kiểu. | Dùng primitive atomic/lock có hợp đồng. |
| “Tôi có lock ở bước ghi.” | Kiểm tra/đọc cũ ngoài lock vẫn race. | Đưa toàn bộ read–modify–write vào critical section. |
| “Lock trong từng worker bảo vệ CSDL chung.” | Nhiều process giữ lock khác nhau. | Transaction/constraint tại DB. |
| “Hai thread luôn có thứ tự như log timestamp.” | Log có buffer, scheduler và độ chính xác đồng hồ. | Dùng quan hệ nhân quả và trace ID. |
| “Không data race thì không race condition.” | TOCTOU/transaction race vẫn có thể xảy ra. | Kiểm tra hợp đồng nghiệp vụ. |
| “Nondeterminism luôn là bug.” | Công việc độc lập được phép hoàn tất khác thứ tự. | Chỉ ràng buộc thứ tự cần thiết. |
| “Lock khắc phục mọi vấn đề.” | Deadlock, contention, phạm vi process và I/O ngoài còn tồn tại. | Xác định resource owner và scope. |
| “`volatile` là mutex.” | Không thay thế synchronization giữa thread theo C/C++. | Dùng atomic/lock đúng memory model. |
| “Hai thao tác atomic liên tiếp thành một transaction.” | Có lịch chen giữa hai thao tác. | Gộp bất biến bằng lock/transaction. |
| “Async một thread nên không thể race.” | Coroutine nhường qua `await` giữa đọc và ghi. | Dùng async lock hoặc owner task. |
| “Trước đây SELECT luôn theo cùng thứ tự.” | SQL thiếu ORDER BY không có thứ tự kết quả được bảo đảm. | Quy định ordering nếu cần. |
| “Tổng float song song luôn bit-identical.” | Thứ tự nhóm thay đổi làm tròn. | Deterministic reduction khi cần. |
| “Có timestamp nhỏ hơn thì happens-before.” | Đồng hồ không tự chứng minh nhân quả. | Dựa vào process order và send/receive. |
| “Timeout nghĩa là chưa commit.” | Phản hồi có thể bị mất sau commit. | Tra cứu/idempotency. |
| “Queue exactly-once nên email luôn một lần.” | Bảo đảm queue không tự bao trùm side effect ngoài. | Scope rõ, dedupe/đối soát. |
| “Retry vô hạn sẽ có liveness.” | Có thể tạo overload hoặc livelock. | Backoff, deadline, trạng thái lỗi. |
| “Nếu model checking PASS thì production chắc chắn đúng.” | Mô hình có phạm vi/giả thiết hữu hạn. | Kết hợp test tích hợp và kiểm định thiết kế. |
| “Stress test PASS chứng minh mọi lịch đúng.” | Không bao phủ mọi interleaving. | Dùng phân tích/bất biến và primitive đúng. |
| “Tối ưu bỏ lock trước rồi đo.” | Có thể làm mất bất biến. | Đúng trước, đo sau, refactor có test. |

### 27.1. Một quy tắc chẩn đoán

Nếu một kết quả đôi khi sai, đừng chỉ hỏi **“thread nào chạy trước?”**. Hãy hỏi thêm:

- **Thao tác nào phải được coi như một đơn vị?**
- **Ai còn có quyền thay đổi trạng thái giữa hai bước?**
- **Điều kiện gì cần luôn đúng?**
- **Primitive đồng bộ đang bảo vệ đúng phạm vi chưa?**
- **Điểm hoàn tất nào đã được xác nhận?**

Những câu hỏi ấy giúp chuyển từ “sửa timing cho may mắn” sang **sửa mô hình trạng thái và hợp đồng**.

## 28. Bài tập thực hành có hướng dẫn giải

### Bài 1 — Concurrency hay parallelism?

**Đề:** Một lõi xen kẽ A, B, A, B. Đây là concurrent hay parallel?

**Hướng dẫn:** Có **concurrency** vì hai tác vụ tiến triển xen kẽ. Không có **parallelism vật lý** nếu chỉ một lõi đang thực thi một thao tác tại một thời điểm theo mô hình.

### Bài 2 — Lịch xen kẽ

**Đề:** A có hai bước A1→A2, B có hai bước B1→B2. Có bao nhiêu cách xen giữ thứ tự nội bộ?

**Hướng dẫn:** \(\binom{4}{2}=6\). Liệt kê các lịch ở phần 4 để đối chiếu.

### Bài 3 — Hai chuỗi 3 bước

**Đề:** Với mỗi tác vụ có ba bước và không có ràng buộc liên tác vụ, có bao nhiêu interleaving?

**Hướng dẫn:** \(\binom{6}{3}=20\) cách trong mô hình xen hai chuỗi cố định.

### Bài 4 — Lost update

**Đề:** `counter=10`, hai tác vụ cùng đọc 10, cộng 1 rồi ghi 11. Kết quả cuối và kết quả mong đợi?

**Hướng dẫn:** cuối 11, mong đợi 12 nếu hai yêu cầu tăng đều thành công. Đây là **lost update**.

### Bài 5 — Phân tích critical section

**Đề:** Vì sao chỉ khóa thao tác ghi nhưng đọc `old` trước đó ngoài lock vẫn không an toàn?

**Hướng dẫn:** cả hai tác vụ có thể đọc cùng `old` trước khi bất kỳ ai giữ lock, sau đó lần lượt ghi cùng kết quả. Cần khóa **toàn bộ đọc–sửa–ghi**.

### Bài 6 — Data race và race condition

**Đề:** Hai transaction dùng SQL hợp lệ nhưng cùng đăng ký chỗ cuối. Có thể gọi là race condition không? Có nhất thiết là data race C++ không?

**Hướng dẫn:** Là race condition **nghiệp vụ** nếu bất biến bị phá. Không nhất thiết là data race theo định nghĩa memory model của C++.

### Bài 7 — Thứ tự log

**Đề:** Hai job độc lập ghi A và B theo thứ tự thay đổi giữa lần chạy. Có chắc là bug?

**Hướng dẫn:** Không. Nếu hợp đồng không yêu cầu thứ tự, hai lịch có thể đều hợp lệ. Nếu cần A trước B, thêm đồng bộ hoặc ordering có định nghĩa.

### Bài 8 — Atomicity

**Đề:** Một API cập nhật atomic một biến `count`, sau đó ghi một tệp log. Hai hành động này có tự là một transaction không?

**Hướng dẫn:** Không. Lỗi có thể xảy ra giữa chúng. Cần thiết kế giao dịch/đối soát thích hợp nếu log và count phải cùng thành công.

### Bài 9 — Happens-before

**Đề:** Nếu \(A\prec B\), \(B\prec C\), có thể suy ra gì?

**Hướng dẫn:** \(A\prec C\) theo **tính bắc cầu**. Đây không nhất thiết là thứ tự timestamp trên các máy khác nhau.

### Bài 10 — Không có happens-before

**Đề:** Hai sự kiện không có quan hệ happens-before. Có thể khẳng định chúng diễn ra cùng lúc vật lý không?

**Hướng dẫn:** Không. Chúng chỉ **không có thứ tự bắt buộc theo quan hệ được mô hình hóa**; một lần chạy có thể diễn ra cách nhau theo thời gian.

### Bài 11 — TOCTOU

**Đề:** Vì sao `if not path.exists(): path.write_text(...)` không bảo đảm tạo file duy nhất khi nhiều process?

**Hướng dẫn:** Process khác có thể tạo file giữa kiểm tra và ghi. Sử dụng primitive **exclusive create** với hợp đồng filesystem phù hợp.

### Bài 12 — Bảo vệ số chỗ

**Đề:** Có một chỗ cuối, hai request cùng thấy 1. Nêu cách tránh cấp hai chỗ.

**Hướng dẫn:** Thực hiện **cập nhật có điều kiện/transaction** ở CSDL có thẩm quyền, kiểm tra số hàng cập nhật và bảo vệ cùng việc tạo enrollment; thêm unique constraint khi cần.

### Bài 13 — Write skew

**Đề:** Hai bác sĩ đang trực; mỗi người nhìn thấy người kia trực rồi tự nghỉ. Cả hai kết thúc không ai trực. Vì sao chỉ ngăn hai transaction ghi cùng một row chưa đủ?

**Hướng dẫn:** Mỗi transaction có thể sửa **một row khác nhau** nhưng cùng phá bất biến “ít nhất một bác sĩ trực”. Cần bảo vệ **bất biến liên hàng** bằng isolation/ràng buộc phù hợp.

### Bài 14 — Optimistic concurrency

**Đề:** Transaction A đọc version 5; B commit làm version thành 6. A dùng `WHERE version=5` để cập nhật. Điều gì nên xảy ra?

**Hướng dẫn:** A không cập nhật được hàng đó; ứng dụng phát hiện **xung đột**, tùy hợp đồng retry hoặc báo conflict.

### Bài 15 — ABA

**Đề:** Giá trị của một pointer thay A→B→A trước khi CAS. Vì sao CAS thấy A không đủ chứng minh trạng thái chưa từng thay đổi?

**Hướng dẫn:** CAS so giá trị hiện tại, không ghi lại lịch sử thay đổi. Trong một số thuật toán lock-free cần **tag/version và memory reclamation** an toàn.

### Bài 16 — Async lost update

**Đề:** Hai coroutine cùng đọc `state["count"]` rồi `await` trước khi ghi tăng. Có thể xảy ra mất cập nhật dù event loop chỉ một thread không?

**Hướng dẫn:** Có. Mỗi coroutine giữ giá trị cũ và sau `await` có thể ghi đè kết quả của coroutine kia. Dùng **async lock**, owner task hoặc phép chuyển atomic.

### Bài 17 — Float reduction

**Đề:** So sánh `(1e16 + -1e16) + 1.0` với `1e16 + (-1e16 + 1.0)` theo float double thông thường.

**Hướng dẫn:** thường cho 1.0 và 0.0 do làm tròn khác nhau. Nondeterministic reduction không nhất thiết là data race.

### Bài 18 — Kết quả xác định với lịch bất định

**Đề:** Hai thread lần lượt tăng một counter ban đầu 5 bằng lock đúng. Thứ tự có thể đổi, kết quả cuối có buộc là 7 không?

**Hướng dẫn:** Có, nếu cả hai lời gọi hoàn thành thành công và tất cả truy cập liên quan tuân thủ cùng lock, mỗi tăng đúng một lần.

### Bài 19 — Deadlock

**Đề:** T1 giữ X đợi Y; T2 giữ Y đợi X. Lỗi nào? Giảm rủi ro bằng cách gì?

**Hướng dẫn:** Deadlock chu trình chờ. Quy định **thứ tự lấy lock toàn cục** có thể loại trường hợp đảo thứ tự đó.

### Bài 20 — Starvation khác deadlock

**Đề:** Tác vụ ưu tiên thấp luôn chờ vì các tác vụ ưu tiên cao chạy mãi. Đó là starvation hay deadlock?

**Hướng dẫn:** Starvation nếu các tác vụ khác vẫn tiến triển; không nhất thiết có chu trình đợi tài nguyên như deadlock.

### Bài 21 — Lamport clock

**Đề:** Khi nhận message có timestamp 7, đồng hồ logic cục bộ đang là 4, giá trị mới theo quy tắc `max(local,received)+1`?

**Hướng dẫn:** \(\max(4,7)+1=8\).

### Bài 22 — Chiều đảo của đồng hồ Lamport

**Đề:** Nếu `L(A)=3` và `L(B)=9`, có thể kết luận A happens-before B không?

**Hướng dẫn:** Không tổng quát. Quan hệ nhân quả kéo theo thứ tự Lamport; **chiều đảo không đúng**.

### Bài 23 — Thứ tự message

**Đề:** Service A gửi M1 rồi M2. Consumer nhận M2 trước. Đây có thể hợp lệ không?

**Hướng dẫn:** Có nếu kênh/giao thức **không bảo đảm FIFO** theo phạm vi ấy. Nếu ordering cần thiết, phải chọn/gắn cơ chế thứ tự phù hợp.

### Bài 24 — Delivery và ack

**Đề:** Consumer đã commit dữ liệu nhưng crash trước ack; broker giao lại message. Có nhất thiết là lỗi broker không?

**Hướng dẫn:** Không với mô hình at-least-once. Consumer phải có **idempotency/unique key/transaction** để xử lý lại an toàn.

### Bài 25 — Timeout phía client

**Đề:** Client không nhận phản hồi của API ghi đăng ký. Có thể suy ra transaction chưa commit không?

**Hướng dẫn:** Không. Server có thể đã commit rồi mất phản hồi; cần tra cứu theo request ID và retry idempotent.

### Bài 26 — Test lịch xung đột

**Đề:** Vì sao dùng `sleep(0.01)` rồi chạy 100 lần chưa chắc tái hiện race?

**Hướng dẫn:** Scheduling phụ thuộc runtime/máy và sleep không bảo đảm interleaving mong muốn. Dùng barrier, hook hoặc scheduler kiểm thử chủ động đặt các điểm dừng.

### Bài 27 — Test code của worker

**Đề:** Vì sao `thread.join()` rồi assert một biến toàn cục chưa đủ để nhận biết mọi exception phát sinh trong thread?

**Hướng dẫn:** Exception của worker không nhất thiết được ném lại trong thread chính. Dùng Future/queue/thiết kế truyền kết quả và lỗi có hợp đồng.

### Bài 28 — State-space explosion

**Đề:** Hai task mỗi task 10 bước có bao nhiêu lịch xen giữ thứ tự nội bộ nếu chỉ tính các cách chọn vị trí?

**Hướng dẫn:** \(\binom{20}{10}=184756\). Bùng nổ lịch khiến cần bất biến, giảm thứ tự tương đương và model checking có giới hạn.

### Bài 29 — Safety và liveness

**Đề:** Một hệ thống không bao giờ cấp quá sức chứa nhưng mọi request đều bị chờ lock vô hạn. Safety và liveness thế nào?

**Hướng dẫn:** Bất biến an toàn có thể vẫn đúng, nhưng **liveness** không đạt vì các yêu cầu không tiến triển.

### Bài 30 — Đăng ký chỗ cuối

**Đề:** Hai người A và B cạnh tranh cùng một suất, hợp đồng không ưu tiên ai. Hai kết quả nào là hợp lệ?

**Hướng dẫn:** A thành công/B hết chỗ hoặc B thành công/A hết chỗ. Hai người cùng thành công là sai. Lịch chọn ai thắng **không xác định**, bất biến sức chứa **phải xác định**.

## 29. Checklist phân tích interleaving và race condition

~~~text
[ ] Tôi xác định rõ tác vụ: thread, coroutine, process hay request.
[ ] Tôi phân biệt concurrency với parallelism.
[ ] Tôi biết trạng thái nào được dùng chung và ai sở hữu nó.
[ ] Tôi phân biệt thao tác logic với bước nguyên tử thực tế.
[ ] Tôi có thể tách một read-modify-write thành các sự kiện.
[ ] Tôi có thể lập ít nhất một lịch đúng và một lịch sai.
[ ] Tôi giữ thứ tự nội bộ mỗi tác vụ khi đếm lịch xen kẽ.
[ ] Tôi biết race condition khác data race theo memory model.
[ ] Tôi không tự suy ra một dòng mã nguồn là atomic.
[ ] Tôi không dùng volatile như một mutex trong C/C++.
[ ] Tôi biết thứ tự happens-before nào được primitive bảo đảm.
[ ] Tôi không dùng timestamp thay chứng cứ nhân quả.
[ ] Tôi phân biệt SC với memory model được phép của ngôn ngữ.
[ ] Tôi phát biểu bất biến safety cho trạng thái chung.
[ ] Tôi xem xét liveness, starvation và deadlock.
[ ] Tôi bảo vệ toàn bộ check-update khi chúng cần atomic.
[ ] Tôi biết lock cục bộ chỉ có phạm vi của nó.
[ ] Tôi không giữ lock qua I/O dài khi có thiết kế tốt hơn.
[ ] Tôi kiểm tra predicate trong while với condition variable.
[ ] Tôi hiểu điểm await tạo cơ hội interleaving trong async.
[ ] Tôi biết reduction float có thể đổi bit do thứ tự cộng.
[ ] Tôi xác định điểm tuyến tính hóa của thao tác quan trọng.
[ ] Tôi phân biệt linearizability với serializability.
[ ] Tôi bảo vệ bất biến CSDL bằng transaction/isolation/constraint.
[ ] Tôi có cơ chế xử lý conflict/abort/retry có giới hạn.
[ ] Tôi không bỏ qua ABA/lifetime nếu dùng CAS trên pointer.
[ ] Tôi biết ordering của message chỉ có nghĩa trong phạm vi bảo đảm.
[ ] Tôi có idempotency khi nhận lại message/request.
[ ] Tôi không suy ra "timeout" là "chưa commit".
[ ] Tôi ghi trace ID, event ID và trạng thái cần thiết.
[ ] Tôi có test tạo lịch xung đột, không chỉ test ngẫu nhiên.
[ ] Tôi truyền exception của worker về nơi kiểm tra test.
[ ] Tôi không coi stress test PASS là chứng minh tổng quát.
[ ] Tôi chỉ tối ưu mức song song sau khi đã bảo đảm tính đúng.
~~~

## 30. Tổng kết: thứ tự có thể bất định, tính đúng không được tùy tiện

Lập trình đồng thời không chỉ là **chạy hai hàm cùng lúc**. Nó là bài toán về những **quan hệ giữa sự kiện**: sự kiện nào phải xảy ra trước, sự kiện nào có thể xen, trạng thái nào được chia sẻ và tập kết quả nào được phép xuất hiện.

Một race condition xuất hiện khi chương trình **phụ thuộc vào thứ tự/thời điểm thực thi chưa được bảo đảm** đến mức có thể vi phạm hợp đồng. Ví dụ lost update cho thấy hai phép cộng riêng lẻ đều đúng nhưng **chuỗi đọc–sửa–ghi xen kẽ** làm mất một kết quả. TOCTOU và write skew cho thấy race còn xảy ra ở **file, CSDL và logic nghiệp vụ**, không chỉ khi hai thread cùng ghi một biến RAM.

Để thiết kế đúng, cần thực hiện ba việc song song trong tư duy: **đặc tả bất biến**, **chọn ranh giới nguyên tử/đồng bộ** và **xác định những lịch thực thi được phép**. Các công cụ như lock, condition, queue, CAS, transaction, unique constraint, idempotency và giao thức ordering giải quyết những ranh giới khác nhau; không công cụ nào tự động thay thế tất cả công cụ còn lại.

Cuối cùng, **không cần ép mọi thread hoặc request chạy theo một thứ tự duy nhất**. Hai yêu cầu tranh một suất cuối có thể chọn người thắng khác nhau; hai worker có thể hoàn thành khác thứ tự; log có thể đến lệch thời gian. Miễn là hệ thống bảo toàn đúng **sức chứa, quyền truy cập, tính duy nhất, kết quả đã commit và quy tắc phục hồi**, hành vi không xác định trong giới hạn cho phép vẫn là một thiết kế hợp lệ. Năng lực cốt lõi là **chứng minh điều gì luôn đúng bất kể lịch xen kẽ, và biết phải bổ sung quan hệ thứ tự ở đâu khi điều đó chưa được bảo đảm**.

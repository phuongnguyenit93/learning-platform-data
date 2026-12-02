# Bất biến vòng lặp: khởi tạo, duy trì và kết luận

> **Chương:** Độ đúng chương trình  
> **Phạm vi:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; liên hệ cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Khi nhìn một vòng lặp, chúng ta thường kiểm tra một vài ví dụ rồi kết luận: “Chương trình trả kết quả đúng”. Nhưng một vòng lặp có thể chạy **hàng triệu lần**, dừng sai thời điểm, bỏ qua phần tử cuối, lặp vô hạn hoặc âm thầm làm hỏng một kết quả trung gian. Làm thế nào để giải thích **vì sao thuật toán đúng với mọi đầu vào thỏa giả định**, chứ không chỉ đúng với dữ liệu thử?

Một công cụ then chốt là **bất biến vòng lặp (loop invariant)**: mệnh đề mô tả điều gì luôn đúng ở một **điểm xác định của mỗi vòng lặp**, thường là ngay trước khi kiểm tra điều kiện lặp. Chứng minh tính đúng bằng bất biến gồm ba bước liên kết chặt chẽ: **khởi tạo → duy trì → kết luận**. Bất biến giúp nối điều ta biết trước khi chạy với điều phải bảo đảm sau khi kết thúc. Để chứng minh vòng lặp **chắc chắn kết thúc**, cần thêm lập luận về tiến triển hoặc **hàm biến thiên (loop variant/ranking function)**.

Bài này xây dựng cách suy luận đó từ ví dụ đơn giản đến tìm kiếm nhị phân, sắp xếp và thuật toán Euclid; đồng thời chỉ ra ranh giới giữa chứng minh toán học, kiểm thử mã nguồn và tính đúng khi chạy trong môi trường thực.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **đặc tả**, **tiền điều kiện**, **hậu điều kiện**, **bất biến** và **điều kiện dừng**.
2. Phát biểu chính xác ba nghĩa vụ chứng minh: bất biến đúng trước vòng lặp, được bảo toàn qua thân lặp và cùng điều kiện thoát suy ra kết quả.
3. Phân biệt **tính đúng một phần (partial correctness)** với **tính đúng toàn phần (total correctness)**.
4. Viết và chứng minh bất biến cho tính tổng, tìm giá trị lớn nhất, tìm kiếm tuyến tính, tìm kiếm nhị phân, sắp xếp chọn và thuật toán Euclid.
5. Dùng **hàm biến thiên không âm và giảm nghiêm ngặt** để chứng minh kết thúc của một vòng lặp.
6. Phát hiện lỗi off-by-one, bất biến quá yếu, sai điểm quan sát, thiếu xử lý dữ liệu rỗng và các giả định ngầm về kiểu số.
7. Dùng bất biến để thiết kế thuật toán, kiểm tra code và phân tích rủi ro khi trạng thái thay đổi do I/O hoặc tiến trình đồng thời.

## 2. Bất biến vòng lặp là gì?

### 2.1. Một mệnh đề về trạng thái chương trình

Giả sử chương trình duyệt danh sách `a` có `n` phần tử và dùng biến `i` để đếm bao nhiêu phần tử đã được xử lý. Mệnh đề

\[
0\le i\le n
\]

có thể là một phần của bất biến. Nhưng nếu mục tiêu là tính tổng, chỉ biết phạm vi của `i` **chưa đủ** để kết luận biến kết quả đang chứa tổng chính xác. Một bất biến hữu ích hơn là:

\[
0\le i\le n
\quad\land\quad
\texttt{total}=\sum_{k=0}^{i-1}a_k.
\]

Nó phát biểu: **đã xử lý đúng i phần tử và `total` bằng tổng i phần tử đầu tiên**. Khi i = 0, tổng trên tập chỉ số rỗng bằng 0 theo quy ước; khi i = n, tổng chính là đáp án toàn danh sách.

Một bất biến cần được đánh giá tại **điểm cụ thể**. Trong bài này, trừ khi nói khác, “bất biến đúng ở đầu vòng lặp” có nghĩa là đúng **trước mỗi lần kiểm tra điều kiện**. Bất biến có thể **tạm thời không đúng ở giữa thân lặp** nếu các câu lệnh cần thực hiện theo thứ tự để khôi phục nó trước lần kiểm tra tiếp theo.

### 2.2. Ba bước: khởi tạo, duy trì, kết luận

Cho vòng lặp lý tưởng:

~~~text
precondition P
khởi tạo trạng thái
while B:
    body S
hậu điều kiện Q
~~~

Gọi **I** là bất biến, **B** là điều kiện tiếp tục lặp:

1. **Khởi tạo (initialization):** sau phần khởi tạo, trước lần kiểm tra B đầu tiên, **I đúng**.
2. **Duy trì (maintenance):** giả sử **I đúng và B đúng** trước một lần chạy thân S; sau khi S hoàn thành bình thường, **I vẫn đúng** cho lần kiểm tra tiếp theo.
3. **Kết luận (termination/conclusion):** khi vòng lặp kết thúc bình thường, **I đúng và B sai**; từ hai điều đó phải suy ra **Q**, tức kết quả theo đặc tả.

~~~mermaid
flowchart TD
    A["Đầu vào thỏa P"] --> C["Khởi tạo"]
    C --> D["Chứng minh I đúng"]
    D --> E{"Điều kiện B?"}
    E -->|"Đúng"| F["Thực hiện thân S"]
    F --> G["Chứng minh I được duy trì"]
    G --> E
    E -->|"Sai"| H["I và NOT B"]
    H --> K["Suy ra hậu điều kiện Q"]
~~~

**Quan trọng:** bước 3 nói *nếu vòng lặp kết thúc bình thường* thì điều gì được suy ra. Riêng ba nghĩa vụ trên **chưa chứng minh rằng vòng lặp nhất định dừng**; phần chứng minh dừng cần thêm lập luận độc lập.

### 2.3. Bất biến khác điều kiện lặp

| Khái niệm | Câu hỏi trả lời | Ví dụ khi tính tổng |
| --- | --- | --- |
| Tiền điều kiện **P** | Điều gì được giả định về dữ liệu trước khi chạy? | `a` là danh sách hữu hạn các số nguyên |
| Điều kiện lặp **B** | Khi nào tiếp tục thực hiện thân? | `i < n` |
| Bất biến **I** | Điều gì luôn đúng ở đầu mỗi vòng? | `total == sum(a[:i])`, `0 <= i <= n` |
| Hậu điều kiện **Q** | Cần bảo đảm gì sau khi hoàn thành? | `total == sum(a)` |
| Hàm biến thiên **V** | Vì sao số bước lặp hữu hạn? | `n - i` giảm về 0 |

Điều kiện lặp **không phải** bất biến: trong vòng lặp `while i < n`, mệnh đề `i < n` sẽ **sai khi thoát**; ngược lại, bất biến cần vẫn đúng ở vị trí đầu vòng lặp lúc kiểm tra cuối. Một tính chất chỉ đúng sau khi thoát cũng chưa phải bất biến nếu không đúng trước và trong quá trình lặp.

## 3. Ngôn ngữ chứng minh: Hoare triple và hai mức độ đúng

### 3.1. Diễn đạt bằng logic chương trình

Một **Hoare triple** có dạng:

\[
\{P\}\;C\;\{Q\}.
\]

Ý nghĩa theo cách hiểu **tính đúng một phần**: nếu thực thi lệnh/chương trình C **bắt đầu ở trạng thái thỏa P** và **kết thúc bình thường**, thì trạng thái cuối thỏa Q. Nó không tự hứa C luôn kết thúc.

Với vòng lặp `while B: S`, quy tắc chứng minh thường diễn tả:

\[
\{I\land B\}\;S\;\{I\}
\quad\Longrightarrow\quad
\{I\}\;\texttt{while B do S}\;\{I\land\neg B\}.
\]

Ngoài ra cần chứng minh phần khởi tạo thiết lập I, và:

\[
I\land\neg B\Longrightarrow Q.
\]

Nếu C có `break`, `return`, `throw` hoặc các đường kết thúc bất thường, phải bổ sung điều kiện cho **những lối ra ấy**; không được áp dụng máy móc \(\neg B\) cho một vòng lặp thoát bởi `break`.

### 3.2. Tính đúng một phần và tính đúng toàn phần

Hai kết luận có sức mạnh khác nhau:

- **Partial correctness:** nếu chương trình kết thúc bình thường, kết quả là đúng.
- **Total correctness:** với mọi đầu vào thỏa tiền điều kiện, chương trình **kết thúc** và trả kết quả đúng.

Ví dụ:

~~~python
def wait_forever() -> int:
    while True:
        pass
    return 42
~~~

Không có đường kết thúc bình thường trên đầu vào nào. Một khẳng định dạng “nếu hàm trả về thì giá trị trả là 42” có thể đúng theo nghĩa kéo theo rỗng, nhưng điều đó **không chứng minh hàm hữu ích hoặc kết thúc**. Để có total correctness phải chứng minh **liveness/termination** riêng.

### 3.3. Điều kiện cần để lập luận áp dụng cho chương trình thật

Một chứng minh toán học có thể giả định:

- Các phép cộng số nguyên không tràn và có ngữ nghĩa đúng như đã định.
- Danh sách giữ nguyên trong lúc duyệt; chỉ chương trình đang xét thay đổi trạng thái có liên quan.
- Truy cập chỉ số hợp lệ; các phép toán kết thúc và không ném ngoại lệ bất ngờ.
- Không có lỗi phần cứng, không bị hệ điều hành hủy giữa chừng.

Khi chuyển sang hiện thực, những giả định ấy phải được **đáp ứng hoặc xử lý**. Chẳng hạn Python có số nguyên chính xác tùy độ dài theo khả năng bộ nhớ, còn kiểu số nguyên 32-bit trong một số môi trường có thể tràn. Vòng lặp chứng minh đúng trên số nguyên toán học **không tự bảo đảm** tương đương nếu chương trình chạy với quy tắc tràn khác.

## 4. Ví dụ nền tảng: tính tổng danh sách

### 4.1. Đặc tả và thuật toán

**Đầu vào:** danh sách `a` gồm n số nguyên, n có thể bằng 0.  
**Đầu ra:** tổng các giá trị trong danh sách; tổng danh sách rỗng quy ước bằng 0.

~~~python
def sum_loop(a: list[int]) -> int:
    n = len(a)
    i = 0
    total = 0

    while i < n:
        total += a[i]
        i += 1

    return total


assert sum_loop([]) == 0
assert sum_loop([4]) == 4
assert sum_loop([3, -2, 7]) == 8
~~~

### 4.2. Bất biến cần chứng minh

Chọn:

\[
I:\quad 0\le i\le n
\quad\land\quad
\texttt{total}=\sum_{k=0}^{i-1}a_k.
\]

Bất biến này chứa cả **ranh giới chỉ số** và **ý nghĩa của biến `total`**. Nếu chỉ ghi “`total` là một số nguyên”, bất biến vẫn đúng nhưng **quá yếu** để suy ra tổng cuối cùng.

### 4.3. Khởi tạo

Trước lần kiểm tra `i < n` đầu tiên:

- `i = 0`; với n ≥ 0, có \(0\le i\le n\).
- `total = 0`; tổng của **không phần tử** là 0.

Do đó I đúng. Điều này còn bao phủ trường hợp `a = []` với n = 0: vòng lặp không chạy lần nào nhưng bất biến đã đúng ngay từ đầu.

### 4.4. Duy trì

Giả sử I đúng ở đầu một vòng và điều kiện `i < n` đúng. Khi đó `a[i]` là phần tử hợp lệ. Thân lặp:

~~~python
total += a[i]
i += 1
~~~

Gọi giá trị cũ là \(i_{\mathrm{old}}\), \(\texttt{total}_{\mathrm{old}}\). Sau câu lệnh đầu:

\[
\texttt{total}_{\mathrm{new}}
=\texttt{total}_{\mathrm{old}}+a_{i_{\mathrm{old}}}
=\sum_{k=0}^{i_{\mathrm{old}}} a_k.
\]

Sau tăng i, \(\;i_{\mathrm{new}}=i_{\mathrm{old}}+1\). Vì \(i_{\mathrm{old}}<n\), ta có \(i_{\mathrm{new}}\le n\). Tổng mới đúng bằng tổng **i_new phần tử đầu**, nên I được khôi phục trước vòng tiếp theo.

Thứ tự hai câu lệnh có ý nghĩa: nếu tăng i trước rồi mới đọc `a[i]` mà không sửa công thức, chương trình có thể bỏ qua `a[0]` và truy cập vượt biên ở cuối.

### 4.5. Kết luận

Khi thoát do `i < n` sai, ta có \(i\ge n\). Kết hợp bất biến \(i\le n\) suy ra **i = n**. Thay vào bất biến:

\[
\texttt{total}=\sum_{k=0}^{n-1}a_k,
\]

đúng bằng tổng yêu cầu. Đây là **suy luận từ I và phủ định điều kiện lặp**, không phải đoán từ việc chương trình “đã chạy hết”.

### 4.6. Chứng minh vòng lặp dừng

Đặt \(V=n-i\). Khi điều kiện lặp đúng, \(V\) là số nguyên dương. Mỗi lần chạy thân, i tăng đúng 1 nên \(V\) giảm đúng 1. Dãy số nguyên không âm **không thể giảm nghiêm ngặt vô hạn lần**. Do đó vòng lặp dừng sau đúng n lần thực hiện thân (n = 0 thì 0 lần).

Kết hợp **đúng một phần + dừng**, ta có **đúng toàn phần** theo những giả định đã nêu.

### 4.7. Truy vết một đầu vào

Với `a = [3, -2, 7]`:

| Thời điểm trước khi kiểm tra điều kiện | i | total | `a[:i]` | Tổng tiền tố | `i < 3` |
| --- | ---: | ---: | --- | ---: | --- |
| Ban đầu | 0 | 0 | `[]` | 0 | True |
| Sau vòng 1 | 1 | 3 | `[3]` | 3 | True |
| Sau vòng 2 | 2 | 1 | `[3, -2]` | 1 | True |
| Sau vòng 3 | 3 | 8 | `[3, -2, 7]` | 8 | False |

Mỗi hàng kiểm tra I tại **cùng vị trí trong luồng điều khiển**. Một bảng truy vết giúp phát hiện lỗi triển khai; còn chứng minh ở trên bảo đảm kết quả cho **mọi danh sách hữu hạn số nguyên**, không chỉ ba phần tử đã thử.

## 5. Ví dụ: tìm giá trị lớn nhất mà không bỏ qua dữ liệu rỗng

### 5.1. Đặc tả và lựa chọn tiền điều kiện

Bài toán: cho danh sách hữu hạn **không rỗng** các số nguyên, trả về giá trị lớn nhất. Tập rỗng **không có phần tử lớn nhất**, nên phải chọn chính sách tường minh: từ chối danh sách rỗng bằng `ValueError` hoặc trả một kiểu kết quả khác như `None`. Bản minh họa dưới đây chọn báo lỗi.

~~~python
def maximum_loop(a: list[int]) -> int:
    if not a:
        raise ValueError("Danh sách phải không rỗng")

    n = len(a)
    best = a[0]
    i = 1

    while i < n:
        if a[i] > best:
            best = a[i]
        i += 1

    return best


assert maximum_loop([-8]) == -8
assert maximum_loop([-7, -3, -12]) == -3
assert maximum_loop([5, 2, 5, 1]) == 5
~~~

### 5.2. Bất biến mang ý nghĩa “đã xử lý”

Chọn:

\[
I:\quad 1\le i\le n
\quad\land\quad
\texttt{best}=\max(a_0,\ldots,a_{i-1}).
\]

**Khởi tạo:** khi `i = 1`, `best = a[0]` đúng là lớn nhất của tiền tố dài một phần tử. Tiền điều kiện \(n\ge1\) bảo đảm truy cập `a[0]` hợp lệ.

**Duy trì:** giả sử `best` là lớn nhất trong i phần tử đã xử lý. Phần tử mới `a[i]` hoặc lớn hơn `best` và thay thế, hoặc không lớn hơn nên giữ nguyên; trong cả hai trường hợp, `best` là giá trị lớn nhất của **i + 1 phần tử đầu**. Sau khi tăng i, bất biến được giữ.

**Kết luận:** tại lối ra, `i >= n` và bất biến cho `i <= n`, nên i = n; `best` là lớn nhất của cả danh sách.

**Dừng:** biến thiên \(n-i\) là số nguyên không âm và giảm mỗi vòng. Bài toán dùng phép so sánh thứ tự thông thường trên **số nguyên**. Nếu đầu vào cho phép `NaN`, các suy luận kiểu “mỗi phần tử hoặc lớn hơn hoặc không lớn hơn” vẫn cần xem lại **ý nghĩa tìm max trên miền có NaN**; không nên sao chép đặc tả số nguyên sang float chứa NaN.

### 5.3. Vì sao khởi tạo `best = 0` là sai?

Một lỗi quen thuộc:

~~~python
best = 0
for item in a:
    if item > best:
        best = item
~~~

Với `a = [-7, -3, -12]`, code trả 0, dù **0 không thuộc danh sách** và giá trị lớn nhất phải là -3. Bất biến “best bằng max của những phần tử đã xét” **không đúng ngay từ bước khởi tạo** nếu `best = 0` và chưa có phần tử nào. Khởi tạo bằng `a[0]` sau khi xác nhận n ≥ 1 tránh giả định ẩn rằng mọi dữ liệu đều không âm.

## 6. Ví dụ: tìm kiếm tuyến tính và bất biến loại trừ

### 6.1. Đặc tả

Cho danh sách `a` các số nguyên và giá trị `target`; trả về **chỉ số xuất hiện đầu tiên** của target hoặc `None` nếu không có. Đây là bài toán khác với “trả chỉ số bất kỳ” vì phải chứng minh **không có vị trí sớm hơn**.

~~~python
def first_index_linear(a: list[int], target: int) -> int | None:
    i = 0
    n = len(a)

    while i < n and a[i] != target:
        i += 1

    return i if i < n else None


assert first_index_linear([], 4) is None
assert first_index_linear([2, 5, 2], 2) == 0
assert first_index_linear([2, 5, 2], 5) == 1
assert first_index_linear([2, 5, 2], 9) is None
~~~

### 6.2. Bất biến “mọi vị trí trước i đều không phải đáp án”

\[
I:\quad 0\le i\le n
\quad\land\quad
\forall k\in\{0,\ldots,i-1\},\ a_k\ne\texttt{target}.
\]

**Khởi tạo:** i = 0, chưa có chỉ số nào nhỏ hơn i, nên mệnh đề “mọi phần tử trước i khác target” đúng theo ý nghĩa lượng từ trên tập rỗng.

**Duy trì:** khi vào thân lặp, điều kiện `i < n and a[i] != target` đúng. Do vậy phần tử thứ i **không phải target**; tăng i thêm 1 mở rộng tập vị trí đã loại trừ mà vẫn giữ bất biến.

**Kết luận:** khi thoát, điều kiện tiếp tục lặp sai. Có hai trường hợp:

- **i = n:** mọi chỉ số hợp lệ đã bị loại trừ bởi bất biến, nên không có phần tử bằng target; trả `None`.
- **i < n:** vì i < n nên `a[i] != target` phải sai, tức `a[i] == target`. Bất biến nói không có vị trí k < i bằng target; do đó i là **lần xuất hiện đầu tiên**.

**Dừng:** mỗi lần vào thân, i tăng 1 và không vượt n, nên \(n-i\) giảm. Đây là ví dụ bất biến kiểu **“tập ứng viên trước con trỏ đã bị loại trừ”**. Ý tưởng này còn xuất hiện trong bộ lọc dữ liệu, quét nhật ký và nhiều thuật toán hai con trỏ.

### 6.3. Vai trò của short-circuit

Trong Python, `and` đánh giá từ trái sang phải và **dừng sớm**. Vì thế khi `i == n`, biểu thức `a[i] != target` **không được đánh giá**, tránh truy cập ngoài phạm vi. Nếu đảo thứ tự thành:

~~~python
# Sai với danh sách rỗng hoặc khi i == n.
# while a[i] != target and i < n:
#     i += 1
~~~

chương trình có thể ném `IndexError` trước khi kiểm tra giới hạn. Trong logic mệnh đề hai giá trị, hai toán hạng của phép hội có thể hoán đổi mà không đổi bảng chân trị; trong code có **phép truy cập chỉ có nghĩa khi i < n**, thứ tự đánh giá là một phần của tính đúng.

## 7. Ví dụ trọng tâm: tìm kiếm nhị phân với khoảng nửa mở

### 7.1. Định nghĩa bài toán lower bound

Cho danh sách số nguyên `a` đã được sắp xếp **không giảm**:

\[
a_0\le a_1\le\cdots\le a_{n-1}.
\]

Với một số nguyên `x`, tìm **chỉ số nhỏ nhất p sao cho `a[p] >= x`**. Nếu mọi phần tử đều nhỏ hơn x, trả **n**. Câu trả lời nằm trong đoạn \([0,n]\) và còn gọi là **lower bound**.

Ví dụ:

| a | x | p | Lý do |
| --- | ---: | ---: | --- |
| `[]` | 7 | 0 | Không có phần tử; vị trí chèn là 0 |
| `[1,2,2,4,7]` | 2 | 1 | Phần tử đầu tiên ≥ 2 ở chỉ số 1 |
| `[1,2,2,4,7]` | 3 | 3 | Phần tử đầu tiên ≥ 3 là 4 |
| `[1,2,2,4,7]` | 10 | 5 | Mọi phần tử nhỏ hơn 10 |
| `[1,2,2,4,7]` | -5 | 0 | Phần tử đầu tiên đã ≥ -5 |

### 7.2. Hiện thực với biên [lo, hi)

~~~python
def lower_bound(a: list[int], x: int) -> int:
    # Tiền điều kiện: a đã sắp xếp không giảm.
    lo = 0
    hi = len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo


assert lower_bound([], 7) == 0
assert lower_bound([1, 2, 2, 4, 7], 2) == 1
assert lower_bound([1, 2, 2, 4, 7], 3) == 3
assert lower_bound([1, 2, 2, 4, 7], 10) == 5
assert lower_bound([1, 2, 2, 4, 7], -5) == 0
~~~

Khoảng `[lo, hi)` là **nửa mở**: gồm lo nhưng không gồm hi. `hi = n` là hợp lệ dù `a[n]` không tồn tại; chương trình **không truy cập `a[hi]`**. Khi `lo < hi`, phép lấy trung điểm `mid` bảo đảm `lo <= mid < hi`, nên truy cập `a[mid]` hợp lệ.

### 7.3. Bất biến đủ mạnh để chứng minh câu trả lời

Chọn:

\[
\begin{aligned}
I:\quad &0\le lo\le hi\le n,\\
&\forall k<lo,\quad a_k<x,\\
&\forall k\ge hi\text{ với }k<n,\quad a_k\ge x.
\end{aligned}
\]

Nói bằng lời: **mọi vị trí bên trái lo đều chắc chắn quá nhỏ**, **mọi vị trí từ hi trở đi đều chắc chắn đủ lớn**, và **chỉ các vị trí trong [lo, hi) còn cần xem xét**.

**Khởi tạo:** `lo=0`, `hi=n`, nên hai vùng đã loại trừ đều rỗng; hai mệnh đề lượng từ đúng. Có \(0\le lo\le hi\le n\).

**Duy trì:** giả sử I đúng và `lo < hi`; đặt `mid=lo+(hi-lo)//2`.

- Nếu `a[mid] < x`: vì mảng sắp xếp không giảm, mọi vị trí \(k\le mid\) cũng có `a[k] < x`. Gán `lo = mid + 1` mở rộng vùng bên trái đã biết là nhỏ; vùng bên phải không đổi.
- Nếu `a[mid] >= x`: vì mảng không giảm, mọi vị trí \(k\ge mid\) cũng có `a[k] >= x`. Gán `hi = mid` mở rộng vùng bên phải đã biết là đủ lớn; vùng bên trái không đổi.

Hai nhánh đều giữ \(0\le lo\le hi\le n\) và các điều kiện đã biết. Do đó I được bảo toàn.

**Kết luận:** khi `lo < hi` sai, từ I suy ra **lo = hi = p**. Bất biến nói mọi vị trí `k < p` có `a[k] < x`, và mọi vị trí `k >= p` (nếu tồn tại) có `a[k] >= x`. Như vậy p là **vị trí đầu tiên thỏa `>= x`**, hoặc n nếu không có phần tử nào.

**Dừng:** chọn biến thiên \(V=hi-lo\), là số nguyên không âm. Khi `lo < hi`, ta có `lo <= mid < hi`. Nhánh đầu đưa lo tới `mid+1` (tăng ít nhất 1); nhánh sau đưa hi tới `mid` (giảm ít nhất 1). Bởi vậy V giảm nghiêm ngặt ở mỗi lần lặp; thuật toán dừng. Kích thước khoảng giảm ít nhất khoảng một nửa mỗi vòng, nên thời gian là \(O(\log(n+1))\), bộ nhớ phụ \(O(1)\) theo mô hình thao tác số nguyên hằng số.

### 7.4. Truy vết với phần tử trùng nhau

Với `a=[1,2,2,4,7]`, `x=2`:

| Đầu vòng | lo | hi | mid | a[mid] | Quyết định |
| --- | ---: | ---: | ---: | ---: | --- |
| 1 | 0 | 5 | 2 | 2 | `hi=2` |
| 2 | 0 | 2 | 1 | 2 | `hi=1` |
| 3 | 0 | 1 | 0 | 1 | `lo=1` |
| Thoát | 1 | 1 | — | — | Trả 1 |

Nếu dùng điều kiện `a[mid] <= x` thay cho `a[mid] < x`, thuật toán sẽ tìm vị trí đầu tiên **lớn hơn x** (*upper bound*), không còn là lower bound; với nhiều số 2, hai kết quả khác nhau.

### 7.5. Tiền điều kiện sắp xếp là bắt buộc

Với mảng chưa sắp xếp, lập luận “a[mid] < x thì mọi phần tử bên trái cũng < x” không đúng. Code có thể vẫn dừng và trả một chỉ số, nhưng chỉ số đó **không được bảo đảm** là lower bound.

**Một bất biến chỉ được chứng minh dưới tiền điều kiện của nó.** Khi viết hàm công khai, cần đảm bảo dữ liệu đã được sắp xếp theo đúng quy tắc so sánh, hoặc kiểm tra đầu vào/giải quyết lỗi theo chính sách; không tự coi comment “đã sắp xếp” là bằng chứng dữ liệu thực sự thỏa.

## 8. Vòng lặp lồng nhau: chứng minh sắp xếp chọn (selection sort)

### 8.1. Đặc tả và thuật toán

Cho danh sách số nguyên `a`, hãy tạo một **danh sách mới** chứa cùng các giá trị (tính cả số lần xuất hiện), nhưng được sắp xếp **không giảm**. Ví dụ `[4,1,3,1]` trở thành `[1,1,3,4]`.

~~~python
def selection_sort(values: list[int]) -> list[int]:
    a = values.copy()
    n = len(a)

    for i in range(n):
        min_index = i
        for j in range(i + 1, n):
            if a[j] < a[min_index]:
                min_index = j

        a[i], a[min_index] = a[min_index], a[i]

    return a


assert selection_sort([]) == []
assert selection_sort([9]) == [9]
assert selection_sort([4, 1, 3, 1]) == [1, 1, 3, 4]
assert selection_sort([-1, 3, -1]) == [-1, -1, 3]
~~~

Để chứng minh “đã sắp xếp đúng”, cần hai thuộc tính **độc lập**:

1. **Thứ tự:** \(a_0\le a_1\le\cdots\le a_{n-1}\).
2. **Bảo toàn dữ liệu:** danh sách đầu ra là **một hoán vị theo đa tập (multiset)** của đầu vào: mỗi giá trị xuất hiện đúng số lần như cũ.

Chỉ thấy dãy tăng dần chưa đủ. Thuật toán luôn trả `[0,0,0]` có thể sắp xếp nhưng **không bảo toàn dữ liệu**. Trong selection sort, phép hoán đổi (*swap*) tự động giữ nguyên đa tập giá trị, nên phần còn lại của chứng minh tập trung vào thứ tự.

### 8.2. Bất biến vòng ngoài

Tại đầu vòng ngoài với chỉ số i, chọn:

> **I_outer:** đoạn `a[0:i]` gồm **i phần tử nhỏ nhất của đa tập đầu vào**, đã được sắp xếp không giảm; mọi giá trị trong tiền tố không lớn hơn bất kỳ giá trị nào ở hậu tố `a[i:n]`. Ngoài ra toàn bộ `a` luôn là hoán vị của đầu vào.

Nói ngắn gọn: **tiền tố dài i đã được đặt đúng vị trí cuối cùng**.

**Khởi tạo:** i = 0, tiền tố rỗng; mọi điều kiện về “các phần tử trong tiền tố” đúng hiển nhiên. `a = values.copy()` giữ cùng đa tập đầu vào.

**Duy trì:** giả sử i phần tử đầu đã đúng. Vòng trong tìm **phần tử nhỏ nhất của hậu tố** `a[i:n]` rồi đổi nó với `a[i]`. Vì mọi phần tử đã cố định ở tiền tố không lớn hơn các phần tử trong hậu tố, đặt phần tử nhỏ nhất của hậu tố vào vị trí i mở rộng tiền tố đã sắp xếp lên i+1 phần tử. Hoán đổi không thêm/bớt giá trị. Vậy I_outer giữ cho lần sau.

**Kết luận:** khi vòng ngoài hoàn tất `n` lượt theo dãy `range(n)`, tiền tố `a[0:n]` là toàn bộ dãy, đã được sắp xếp và giữ nguyên đa tập dữ liệu.

Ở đây `for i in range(n)` có số lượt hữu hạn nên kết thúc. Cần để ý **bất biến vòng ngoài được xét tại đầu mỗi lượt và ngay sau lượt cuối**; nó không nhất thiết giữ nguyên ở giữa lúc ta đang hoán đổi giá trị trong thân lặp.

### 8.3. Bất biến vòng trong

Tại đầu vòng trong với chỉ số j (\(i+1\le j\le n\)):

\[
I_{\mathrm{inner}}:
\quad i\le\texttt{min\_index}<j\le n
\]

và `a[min_index]` là **giá trị nhỏ nhất** trong đoạn `a[i:j]`. Nếu có nhiều giá trị bằng nhau, `min_index` chỉ cần trỏ đến **một vị trí** đạt nhỏ nhất.

**Khởi tạo:** trước khi bắt đầu j = i+1 và `min_index = i`. Đoạn `a[i:i+1]` chỉ có một phần tử, nên phần tử ở i là nhỏ nhất.

**Duy trì:** khi xét phần tử mới `a[j]`, nếu nhỏ hơn `a[min_index]` thì cập nhật `min_index=j`, ngược lại giữ nguyên. Trong cả hai trường hợp, chỉ số chọn được trỏ đến giá trị nhỏ nhất trong `a[i:j+1]`.

**Kết luận:** khi j = n, `min_index` trỏ đến phần tử nhỏ nhất của toàn bộ hậu tố `a[i:n]`, đúng điều vòng ngoài cần.

**Kết thúc:** với mỗi i, vòng trong xét đúng n−i−1 phần tử; vòng ngoài có n lượt. Tổng số lần so sánh là:

\[
\sum_{i=0}^{n-1}(n-i-1)
=\frac{n(n-1)}{2}=\Theta(n^2).
\]

Bộ nhớ bổ sung ngoài bản sao đầu vào là \(O(1)\); tính cả bản sao `a=values.copy()` thì bộ nhớ bổ sung so với đầu vào là **\(O(n)\)**. Thuật toán selection sort bản thân có thể làm tại chỗ nếu không sao chép. Với các phần tử có **khóa bằng nhau nhưng dữ liệu phụ khác nhau**, selection sort bằng swap **không nhất thiết ổn định**; tính ổn định là một yêu cầu khác ngoài “đã sắp xếp”.

### 8.4. Cách ghép hai chứng minh

~~~mermaid
flowchart TD
    A["Đầu vòng ngoài: tiền tố a[:i] đã đúng"] --> B["min_index = i"]
    B --> C["Vòng trong tìm min của a[i:n]"]
    C --> D["Hoán đổi a[i] với phần tử nhỏ nhất còn lại"]
    D --> E["Đầu vòng ngoài kế tiếp: a[:i+1] đã đúng"]
    E --> F{"Đã xử lý đủ n vị trí?"}
    F -->|"Chưa"| A
    F -->|"Rồi"| G["Cả danh sách đúng thứ tự và giữ đa tập"]
~~~

Chứng minh **vòng trong** giải thích vì sao phần tử được chọn là nhỏ nhất của hậu tố; chứng minh **vòng ngoài** giải thích vì sao đặt phần tử ấy ở vị trí i khiến một phần nữa của đáp án được cố định. Nếu chỉ chứng minh vòng ngoài mà bỏ qua việc chọn `min_index` có đúng hay không, lập luận còn một khoảng trống.

## 9. Ví dụ: thuật toán Euclid và bất biến bảo toàn đại lượng

### 9.1. Bài toán và mã nguồn

Cho hai số nguyên **không âm** a và b, không đồng thời bằng 0, tìm **ước chung lớn nhất** \(\gcd(a,b)\). Thuật toán Euclid dựa trên đẳng thức:

\[
\gcd(a,b)=\gcd(b,a\bmod b),\quad b>0.
\]

~~~python
def gcd_euclid(a: int, b: int) -> int:
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Yêu cầu số nguyên không âm, không cùng bằng 0")

    while b != 0:
        a, b = b, a % b

    return a


assert gcd_euclid(18, 12) == 6
assert gcd_euclid(0, 7) == 7
assert gcd_euclid(7, 0) == 7
assert gcd_euclid(1071, 462) == 21
~~~

Ký hiệu **A, B** là **giá trị đầu vào ban đầu** của a và b, để phân biệt với hai biến a và b thay đổi trong khi lặp.

### 9.2. Bất biến

\[
I:\quad
\gcd(a,b)=\gcd(A,B)
\quad\land\quad
a\ge0,\ b\ge0.
\]

**Khởi tạo:** a = A, b = B, nên \(\gcd(a,b)=\gcd(A,B)\) hiển nhiên; tiền điều kiện bảo đảm a,b không âm.

**Duy trì:** với `b != 0`, vì b không âm nên b > 0. Sau phép gán đồng thời trong Python, hai giá trị mới là \((b_{\mathrm{old}},a_{\mathrm{old}}\bmod b_{\mathrm{old}})\). Theo tính chất Euclid:

\[
\gcd(a_{\mathrm{new}},b_{\mathrm{new}})
=\gcd(b_{\mathrm{old}},a_{\mathrm{old}}\bmod b_{\mathrm{old}})
=\gcd(a_{\mathrm{old}},b_{\mathrm{old}})
=\gcd(A,B).
\]

Phép chia lấy dư với số bị chia không âm và số chia dương cho kết quả \(\;0\le a\bmod b<b\), nên tính không âm tiếp tục được bảo toàn.

**Kết luận:** khi `b == 0`, bất biến cho:

\[
\gcd(a,0)=a=\gcd(A,B)
\]

với a không âm. Vì vậy trả `a` là đúng.

### 9.3. Chứng minh dừng

Chọn **V = b**. Khi vòng lặp tiếp tục, b > 0; sau thân, \(b_{\mathrm{new}}=a_{\mathrm{old}}\bmod b_{\mathrm{old}}\) nằm trong đoạn \([0,b_{\mathrm{old}})\). Do đó **V là số nguyên không âm và giảm nghiêm ngặt** sau mỗi bước. Vòng lặp phải dừng.

Truy vết với (1071,462):

| Trước vòng | a | b | a mod b | Sau vòng |
| --- | ---: | ---: | ---: | --- |
| 1 | 1071 | 462 | 147 | (462, 147) |
| 2 | 462 | 147 | 21 | (147, 21) |
| 3 | 147 | 21 | 0 | (21, 0) |
| Thoát | 21 | 0 | — | Trả 21 |

Trong ví dụ này bất biến **không nói “một tiền tố đã được xử lý”**, mà nói một **đại lượng toán học được bảo toàn khi trạng thái thay đổi**. Đây là mẫu rất hữu dụng cho thuật toán số học, biến đổi trạng thái, đồ thị và tính toán ký hiệu.

### 9.4. Phạm vi chứng minh

Phiên bản trên dùng đầu vào **số nguyên không âm** và từ chối \((0,0)\) như một quyết định đặc tả. Một số thư viện định nghĩa \(\gcd(0,0)=0\); điều đó **không biến** phiên bản này thành sai, miễn chính sách đầu vào được nêu rõ. Nếu mở rộng sang số nguyên âm hoặc kiểu float, cần định nghĩa lại điều kiện và kiểm tra quy tắc phép chia dư. Không nên chuyển trực tiếp chứng minh cho miền không âm sang mọi miền số học.

## 10. Biến thiên vòng lặp: vì sao đúng chưa chắc đã dừng?

### 10.1. Bất biến không đủ để chứng minh kết thúc

Xét chương trình:

~~~python
def never_finish(n: int) -> None:
    i = 0
    while i < n:
        # Thiếu câu lệnh cập nhật i.
        pass
~~~

Mệnh đề \(0\le i\le n\) có thể đúng ở mọi lần kiểm tra nếu n dương, nhưng chương trình vẫn không dừng. **Duy trì bất biến** chỉ chứng minh rằng nếu chương trình đi đến lần kiểm tra tiếp theo thì I còn đúng; nó không bảo đảm tiến tới lối ra.

### 10.2. Điều kiện của một ranking function

Một cách tiêu chuẩn để chứng minh dừng là tìm một hàm **V** từ trạng thái vòng lặp sang **số nguyên không âm** sao cho:

1. Khi bất biến I và điều kiện lặp B đúng, \(V\ge0\).
2. Sau **mỗi lần hoàn thành thân lặp mà vẫn còn một vòng kiểm tra kế tiếp**, giá trị V **giảm nghiêm ngặt**.
3. Các bước thân lặp tự hoàn thành bình thường trong phạm vi tiền điều kiện.

Vì không có chuỗi số nguyên không âm giảm nghiêm ngặt vô hạn, vòng lặp không thể thực hiện vô hạn lượt. Thông thường ta chọn V như **số phần tử còn lại**, **độ dài khoảng tìm kiếm**, **khoảng cách tới mốc** hoặc **phần tài nguyên hữu hạn chưa tiêu thụ**.

| Thuật toán | Bất biến tiêu biểu | Biến thiên V |
| --- | --- | --- |
| Tính tổng | `total = sum(a[:i])` | `n - i` |
| Tìm kiếm tuyến tính | Mọi `a[:i]` khác target | `n - i` |
| Lower bound | Vùng trái `< x`, vùng phải `>= x` | `hi - lo` |
| Vòng chọn min trong selection sort | `min_index` là min trong `a[i:j]` | `n - j` |
| Euclid | \(\gcd(a,b)=\gcd(A,B)\) | `b` |

Không phải mọi thuật toán đều có ranking function đơn giản vào số tự nhiên. Với những chương trình phức tạp, có thể dùng **bộ biến thiên nhiều thành phần** và thứ tự từ điển (*lexicographic order*), hoặc một quan hệ **well-founded** khác. Ví dụ một tiến trình có hai mức pha có thể không giảm một bộ đếm ở mọi bước, nhưng một cặp **(số pha còn lại, số bước còn lại trong pha)** giảm theo thứ tự từ điển thích hợp.

### 10.3. “Giảm” phải giảm theo một miền không cho chuỗi vô hạn

Không đủ nếu chỉ nói “một số thực giảm mãi”:

\[
1,\frac12,\frac14,\frac18,\ldots
\]

là một dãy giảm nghiêm ngặt vô hạn trên số thực dương. Để suy ra dừng, cần xác định **miền có tính well-founded**, chẳng hạn số nguyên không âm với quan hệ nhỏ hơn, hoặc một khoảng cách giảm theo **mức tối thiểu dương** trong điều kiện phù hợp.

Với số dấu phẩy động, còn phải xét làm tròn: một phép cập nhật như `x = x / 2` có thể dẫn tới 0, nhưng `x = x + tiny_step` có thể **không thay đổi bit biểu diễn** khi bước quá nhỏ so với độ lớn x. Vì vậy một lập luận trên số thực lý tưởng không tự đảm bảo vòng lặp thực thi theo float tiến triển như dự tính.

### 10.4. Bước thực thi có thể không hoàn tất

Nếu thân vòng gọi `read_from_network()` và lời gọi ấy có thể chờ vô hạn, việc đếm `n-i` vẫn không bảo đảm kết thúc: thuật toán có thể **kẹt trong một lần thực thi thân**, chưa tới bước giảm V. Chứng minh toàn phần cần tiền điều kiện hoặc cơ chế timeout/cancellation phù hợp cho các thao tác có thể chặn, và phải nói rõ chính sách khi không nhận được dữ liệu.

## 11. Cách tự tìm bất biến thay vì đoán mò

Một bất biến tốt thường được **thiết kế từ đặc tả hậu điều kiện**, không phải tìm ngẫu nhiên trong code đã viết. Có thể áp dụng một quy trình sáu bước.

### Bước 1 — Viết hậu điều kiện Q thật cụ thể

Ví dụ tính tổng: \(\texttt{total}=\sum_{k=0}^{n-1}a_k\). Tìm kiếm tuyến tính: trả chỉ số đầu tiên có giá trị bằng target, hoặc None nếu không tồn tại. Sắp xếp: dãy **không giảm và giữ đúng đa tập dữ liệu ban đầu**.

Một hậu điều kiện chỉ nói “kết quả đúng” không cung cấp đủ cấu trúc để suy luận.

### Bước 2 — Xác định phần nào của công việc đã hoàn thành

Nhiều vòng lặp làm việc trên **một phần đang tăng lên**:

- Đã tính kết quả trên tiền tố `a[:i]`.
- Đã loại trừ các vị trí `[0,i)`.
- Đã cố định vị trí `[0,i)` trong bài toán sắp xếp.
- Đã thu hẹp không gian ứng viên về đoạn `[lo,hi)`.

Hãy lấy hậu điều kiện trên **toàn bộ dữ liệu** và thay bằng một điều kiện tương tự trên **phần đã xử lý**. Đây là cách “tổng quát hóa hậu điều kiện thành bất biến”.

Ví dụ:

| Q khi hoàn tất | Phát biểu ứng viên cho I trong vòng lặp |
| --- | --- |
| `total = sum(a)` | `total = sum(a[:i])` |
| `best = max(a)` | `best = max(a[:i])` với i ≥ 1 |
| `a` được sắp xếp | `a[:i]` đã đúng vị trí và thứ tự |
| p là lower bound | Các vùng trước lo và từ hi trở đi đã có quan hệ với x |

### Bước 3 — Gắn thêm giới hạn chỉ số và giả định ổn định

Một tính chất nội dung có thể không đủ để bảo đảm các phép truy cập hợp lệ. Thêm điều kiện như:

\[
0\le i\le n,\qquad
0\le lo\le hi\le n.
\]

Nếu logic dựa vào việc dữ liệu **không bị thay đổi**, hãy ghi đó là **giả định của bài toán hoặc frame condition**. Đối với một vòng lặp chỉ đọc, việc danh sách được dùng đồng thời bởi mã khác và thay đổi trong lúc chạy có thể phá bất biến dù bản thân vòng không viết vào nó.

### Bước 4 — Kiểm tra khởi tạo bằng trường hợp nhỏ nhất

Hỏi: trước khi chạy lần đầu, bất biến có đúng không? Thử đầu vào:

- Rỗng nếu miền cho phép.
- Một phần tử.
- Tất cả phần tử âm hoặc bằng 0.
- Tất cả phần tử trùng nhau.

Nếu bất biến đòi \(\max(a[:0])\) nhưng chưa định nghĩa giá trị của max trên tập rỗng, cần đổi cách khởi tạo hoặc đổi phạm vi của i. Không nên che một vấn đề đặc tả bằng giá trị mặc định tự chọn.

### Bước 5 — Duy trì bằng cách thay giá trị cũ/mới

Với một câu lệnh `i += 1`, trong lập luận nên dùng \(i_{\mathrm{old}}\) và \(i_{\mathrm{new}}\) để tránh nhầm. Với phép hoán đổi, nên tách **các vị trí đã cố định** khỏi **các vị trí được phép thay đổi**.

Một kỹ thuật hữu ích là hỏi: “Sau khi thân lặp kết thúc, bất biến muốn nói gì về chỉ số mới?”. Từ đó suy ngược ra thân lặp phải làm gì để bảo đảm điều ấy. Đây là cách **thiết kế code dựa trên bất biến** thay vì chỉ dùng bất biến để giải thích code đã viết.

### Bước 6 — Dùng điều kiện thoát để kiểm tra độ mạnh

Ngay cả khi I luôn đúng, kết luận có thể **không suy được Q**. Ví dụ `0 <= i <= n` được duy trì trong thuật toán tính tổng, nhưng khi thoát i = n nó **không nói gì về `total`**. Phải bổ sung mối quan hệ `total = sum(a[:i])`.

Nếu suy luận \(\;I\land\neg B\Rightarrow Q\;\) chưa làm được, hãy xem bất biến **thiếu thông tin gì**. Bất biến không cần mạnh đến mức kể lại từng dòng code, nhưng phải đủ để đi tới hậu điều kiện.

## 12. Một số mẫu bất biến thường gặp

### 12.1. Mẫu tiền tố đã xử lý

**Dạng:** `answer` đúng với `a[:i]`, phần `a[i:]` chưa xét.

Ví dụ: tính tổng, đếm số phần tử thỏa điều kiện, tìm cực trị. Trong bài toán đếm:

~~~python
def count_positive(a: list[int]) -> int:
    i = 0
    count = 0
    while i < len(a):
        if a[i] > 0:
            count += 1
        i += 1
    return count
~~~

Bất biến:

\[
0\le i\le n,\quad
\texttt{count}
=\left|\{k\mid 0\le k<i\;\land\;a_k>0\}\right|.
\]

Khi thoát i = n, count là số phần tử dương trong toàn bộ danh sách. Biến thiên n−i bảo đảm dừng.

### 12.2. Mẫu bảo toàn đại lượng

**Dạng:** một giá trị toán học không đổi dù biểu diễn/trạng thái đổi.

- Euclid: \(\gcd(a,b)=\gcd(A,B)\).
- Đảo/sắp xếp mảng: **đa tập phần tử** không đổi.
- Bài toán đồ thị: tổng trọng số/đại lượng đã được phân bổ phải được hạch toán nhất quán, nếu thuật toán và đặc tả yêu cầu.

Không nên chỉ chứng minh “số phần tử không đổi” khi cần **đúng từng giá trị và số lần xuất hiện**. Một chương trình biến `[1,2]` thành `[3,4]` vẫn có cùng độ dài nhưng đã làm mất dữ liệu.

### 12.3. Mẫu tập ứng viên còn lại

**Dạng:** mọi đáp án tiềm năng chưa bị loại đều nằm trong một tập/đoạn đang thu hẹp.

Trong binary search lower bound, vùng `[lo,hi)` chưa biết; bên ngoài đã được phân loại. Trong tìm kiếm tuyến tính, các chỉ số trước i đã được chứng minh **không phải** đáp án.

Mẫu này đặc biệt phù hợp cho **chia để trị** và thuật toán thu hẹp khoảng. Chứng minh phải chỉ ra **vì sao mỗi lần loại một phần dữ liệu không loại mất đáp án cần tìm**.

### 12.4. Mẫu quan hệ giữa hai đầu con trỏ

Xét bài toán **đảo ngược danh sách tại chỗ**:

~~~python
def reverse_in_place(a: list[int]) -> list[int]:
    left = 0
    right = len(a) - 1
    while left < right:
        a[left], a[right] = a[right], a[left]
        left += 1
        right -= 1
    return a


assert reverse_in_place([]) == []
assert reverse_in_place([5]) == [5]
assert reverse_in_place([1, 2, 3, 4]) == [4, 3, 2, 1]
assert reverse_in_place([1, 2, 3]) == [3, 2, 1]
~~~

Gọi `original` là ảnh chụp **giá trị danh sách ở đầu hàm** (một “biến ma” phục vụ chứng minh, không cần cấp phát trong code). Bất biến ở đầu vòng:

- Các vị trí `k < left` đã chứa `original[n-1-k]`.
- Các vị trí `k > right` cũng đã chứa `original[n-1-k]`.
- Những vị trí **chưa xử lý** trong `[left, right]` vẫn mang giá trị của `original` tại cùng chỉ số.
- Các biên di chuyển đối xứng: `left` tăng từ 0 và `right` giảm từ n−1 theo cùng số lượt.

**Khởi tạo:** chưa có vị trí nào nằm ngoài `[0,n-1]` khi n > 0, nên các phần đã hoàn tất đều rỗng; đoạn giữa giữ nguyên. Với n = 0, `left=0, right=-1`, vòng không vào và kết quả rỗng đúng đặc tả.

**Duy trì:** khi `left < right`, vị trí `left` đang chứa `original[left]` và vị trí `right` chứa `original[right]`; hoán đổi đưa chúng về đúng vị trí đối xứng cuối cùng. Sau khi dịch hai biên vào một ô, phần đã hoàn tất được mở rộng và phần giữa vẫn chưa đổi.

**Kết luận:** khi `left >= right`, không còn cặp vị trí đối xứng chưa xử lý. Nếu n lẻ thì còn đúng vị trí giữa, trùng chính nó dưới phép đảo; nếu n chẵn thì hai biên đã vượt nhau. Mọi vị trí chứa `original[n-1-k]`. **Dừng:** mỗi lượt làm `right-left` giảm 2; khi điều kiện lặp đúng, khoảng cách là số nguyên dương. Bộ nhớ phụ O(1) và thời gian O(n).

### 12.5. Mẫu quan hệ giữa trạng thái và lịch sử

Trong các thuật toán streaming, dữ liệu đến từng phần, một bất biến có thể liên hệ biến hiện tại với **tất cả sự kiện đã nhận**. Ví dụ `processed_count` bằng số bản ghi đã xử lý thành công, hoặc `running_hash` là giá trị băm của tiền tố byte đã đọc theo quy tắc đã chọn.

Điểm cần làm rõ là “đã xử lý” có nghĩa là **đã đọc**, **đã xác minh**, **đã ghi bền vững** hay **đã gửi xác nhận**. Những mốc đó khác nhau trong hệ thống có lỗi; một bất biến đúng ở bộ nhớ tiến trình không tự bảo đảm dữ liệu đã được ghi an toàn xuống đĩa.

## 13. Những lỗi chứng minh điển hình và phản ví dụ

### 13.1. Bất biến đúng nhưng quá yếu

Chương trình tính tổng có thể duy trì `i >= 0` và `total` là số nguyên, nhưng khi kết thúc các điều ấy **không suy ra `total = sum(a)`**. Lỗi nằm ở **bước kết luận**, không nhất thiết ở bước duy trì.

**Cách sửa:** liên hệ biến tích lũy với **phần dữ liệu đã xử lý**, ví dụ `total=sum(a[:i])`.

### 13.2. Bất biến được chọn chỉ đúng sau vòng đầu tiên

Nếu vòng lặp chưa xử lý phần tử nào thì điều kiện “best là max của tiền tố i phần tử” chưa có nghĩa với i = 0 nếu không định nghĩa trường hợp rỗng. Vòng có thể chạy đúng với nhiều đầu vào nhưng bất biến **không thỏa khởi tạo**.

**Cách sửa:** chọn khởi tạo `best=a[0], i=1` khi n ≥ 1, hoặc chọn kiểu trạng thái “chưa có best” riêng cho trường hợp rỗng.

### 13.3. Thân lặp chỉ khôi phục một phần bất biến

Xét một lỗi trong tính tổng:

~~~python
# Sai: bỏ qua phần tử đầu tiên và sẽ vượt biên.
# i = 0
# total = 0
# while i < n:
#     i += 1
#     total += a[i]
~~~

Giả sử đầu vòng I đúng. Sau tăng i, biến `total` vẫn bằng tổng **i_old phần tử**, không phải tổng **i_new phần tử**. Đến lần truy cập cuối, `a[n]` ngoài phạm vi. Kiểm tra **đúng thời điểm giữa các câu lệnh** giúp phát hiện ngay lỗi.

### 13.4. Không dùng đúng điều kiện thoát

Một chương trình có thể có `while i < n:` và câu lệnh `break` trong thân. Nếu thoát bởi `break`, điều kiện `i < n` có thể **vẫn đúng**. Không thể lập luận rằng mọi lối ra đều thỏa `i >= n`.

Ví dụ:

~~~python
def contains_value(a: list[int], x: int) -> bool:
    for value in a:
        if value == x:
            return True
    return False
~~~

Hàm có **hai đường trả về**: gặp x thì `return True`, duyệt hết không gặp thì `return False`. Mỗi đường cần được chứng minh bằng điều kiện tương ứng. Mẫu bất biến “mọi phần tử đã duyệt khác x” chỉ đủ cho đường thoát cuối; đường `return True` cần thêm điều kiện ngay tại nhánh `value == x`.

### 13.5. Cắt tỉa dựa vào giả định chưa được chứng minh

Trong tìm kiếm tổng tập con, quy tắc “nếu tổng hiện tại lớn hơn target thì bỏ nhánh” chỉ an toàn khi những phần tử chưa xét **không thể làm tổng giảm đủ để đạt target**, chẳng hạn đều không âm trong thuật toán chỉ thêm phần tử. Với `[6,-5]` và target 1, cắt sau khi chọn 6 sẽ loại mất lời giải `6 + (-5) = 1`.

Một bất biến cho phép **loại trừ ứng viên** chỉ đáng tin khi lý do loại trừ được chứng minh trên đúng miền dữ liệu. Không thể dùng dữ liệu thử ngẫu nhiên để thay cho tiền điều kiện đó.

### 13.6. Bất biến không đúng ở điểm quan sát đã chọn

Trong một vòng lặp sắp xếp, biến mảng có thể **tạm thời không được sắp xếp** giữa hai thao tác hoán đổi nhưng được khôi phục khi hoàn tất lượt. Nếu phát biểu rằng “cả mảng luôn được sắp xếp ở **mọi thời điểm**” thì sai. Hãy chỉ rõ bất biến đúng **trước lần kiểm tra điều kiện** hoặc **sau khi hoàn thành thân**; nếu cần tính chất đúng ở mọi câu lệnh, phải chứng minh một bất biến mạnh hơn và có thể khác về nội dung.

## 14. Kiểm thử bất biến bằng mã: hữu ích nhưng không thay chứng minh

### 14.1. Dùng assertion để quan sát một bất biến

Trong quá trình phát triển, có thể chèn điều kiện kiểm tra ngay tại đầu vòng và sau khi thân lặp chạy:

~~~python
def sum_with_debug_checks(a: list[int]) -> int:
    n = len(a)
    total = 0
    i = 0

    while True:
        assert 0 <= i <= n
        assert total == sum(a[:i])

        if not (i < n):
            break

        total += a[i]
        i += 1

    return total
~~~

Các lệnh `assert` diễn đạt trực tiếp bất biến của mục 4. Nếu code vô tình tăng i hai lần, bỏ qua phần tử hoặc tính tổng sai, chúng có thể giúp phát hiện ở lần kiểm tra đầu tiên bị vi phạm.

Nhưng cần hiểu giới hạn:

- **Assertion chỉ chạy trên những đường thực thi được thử.** Một đầu vào chưa được kiểm tra có thể làm bất biến sai.
- **Assertion có thể bị tắt** trong một số chế độ chạy, ví dụ Python với tối ưu hóa `-O`; không dùng assertion làm phương tiện **xác minh an ninh hoặc kiểm tra dữ liệu đầu vào bắt buộc**.
- Việc kiểm tra `sum(a[:i])` lại từ đầu tại mỗi vòng tốn \(O(i)\); toàn bộ hàm kiểm tra có thể mất \(O(n^2)\) thay vì \(O(n)\). Điều này chấp nhận được cho **phiên bản debug cỡ nhỏ**, không nhất thiết phù hợp trong đường chạy hiệu năng cao.
- Nếu bất biến sai nhưng code kiểm tra bất biến cũng sai theo cùng một cách, assertion vẫn có thể bỏ sót lỗi.

**Chứng minh** yêu cầu lập luận cho mọi trạng thái đạt được dưới tiền điều kiện; **runtime assertion** chỉ là phép kiểm tra trạng thái cụ thể vào những thời điểm cụ thể.

### 14.2. So sánh với các hàm tham chiếu

Với đầu vào nhỏ, có thể đối chiếu thuật toán tự viết với những hàm đã được sử dụng rộng rãi:

~~~python
from bisect import bisect_left
from itertools import product
from math import gcd


for n in range(7):
    for values in product((-1, 0, 1), repeat=n):
        a = list(values)
        assert sum_loop(a) == sum(a)
        assert selection_sort(a) == sorted(a)
        if a:
            assert maximum_loop(a) == max(a)

        ordered = sorted(a)
        for target in (-2, -1, 0, 1, 2):
            assert lower_bound(ordered, target) == bisect_left(
                ordered, target
            )
            assert first_index_linear(a, target) == next(
                (i for i, x in enumerate(a) if x == target),
                None,
            )


for a in range(20):
    for b in range(20):
        if a != 0 or b != 0:
            assert gcd_euclid(a, b) == gcd(a, b)
~~~

Đây là một **bộ ca thử đề xuất** để người học có thể chạy; nó chưa phải bằng chứng rằng toàn bộ bài toán được kiểm thử trên mọi số nguyên. Nó chỉ duyệt toàn bộ dãy có độ dài 0–6 trên miền phần tử \(\{-1,0,1\}\), cùng các giá trị target đã liệt kê; đồng thời thử những cặp số Euclid không âm dưới 20.

Đối chiếu với thư viện cũng không thay thế đặc tả: `bisect_left` cần dữ liệu được sắp xếp theo thứ tự phù hợp, còn `max([])` không có giá trị nếu không cung cấp default. Chỉ so sánh đầu ra khi **tiền điều kiện và ngữ nghĩa thống nhất**.

### 14.3. Property-based testing và đầu vào phản ví dụ

Trong kiểm thử dựa trên thuộc tính, ta sinh nhiều đầu vào khác nhau rồi kiểm tra:

- **Tính tổng:** `sum_loop(a + b) == sum_loop(a) + sum_loop(b)` với dãy số nguyên và phép nối danh sách.
- **Đảo ngược:** đảo hai lần trả lại danh sách ban đầu.
- **Sắp xếp:** kết quả không giảm, giữ cùng số lần xuất hiện từng giá trị và sắp xếp lần nữa không đổi.
- **Tìm kiếm:** nếu `first_index_linear(a, x)` trả i, `a[i] == x` và mọi k < i có `a[k] != x`.
- **Lower bound:** trả p trong \([0,n]\), mọi k < p có `a[k] < x` và mọi k ≥ p có `a[k] >= x`, dưới tiền điều kiện mảng đã sắp xếp.
- **Euclid:** kết quả d chia hết cả a và b; kết hợp với một oracle/cận thích hợp để bảo đảm d là **ước chung lớn nhất**, chứ không chỉ là một ước chung.

Các thuộc tính này có thể tạo **oracle từng phần** và giúp phát hiện bug. Nhưng kiểm tra đầu ra có đúng một thuộc tính chưa đồng nghĩa đã kiểm tra toàn bộ hậu điều kiện. Chẳng hạn **1 là ước chung của mọi cặp số nguyên dương**, nhưng không phải lúc nào cũng là **ước chung lớn nhất**.

Khi có lỗi, hãy cố **thu nhỏ phản ví dụ**: bớt phần tử, giảm độ lớn số, xóa các bước không liên quan. Một đầu vào ngắn như `[]` hoặc `[-5,-2]` thường làm lộ sai lầm khởi tạo rõ ràng hơn một dữ liệu ngẫu nhiên dài hàng nghìn phần tử.

### 14.4. Phân biệt review, phân tích tĩnh và chứng minh hình thức

| Kỹ thuật | Có thể đem lại gì? | Hạn chế thường gặp |
| --- | --- | --- |
| **Code review** | Phát hiện logic sai, tiền điều kiện thiếu, code khó đọc | Phụ thuộc người review, khó bao phủ mọi trạng thái |
| **Unit test** | Kiểm tra các ca cụ thể và hồi quy | Không chứng minh mọi đầu vào |
| **Property-based test** | Kiểm tra nhiều trường hợp, giúp tìm phản ví dụ | Phụ thuộc bộ sinh và chất lượng thuộc tính |
| **Assertion** | Giám sát một điều kiện tại thời điểm thực thi | Có thể bị tắt, làm chậm, chỉ thấy trạng thái đã chạy |
| **Static analysis** | Phân tích mã không cần chạy; có thể chứng minh/cảnh báo một số tính chất | Có giới hạn mô hình, có thể báo thiếu hoặc cảnh báo giả |
| **Formal verification** | Chứng minh tính chất trong mô hình và giả định xác định | Mô hình hóa và duy trì chứng minh tốn công; không tự chứng minh giả định phần cứng/I/O |

Một bản chứng minh đầy đủ không chỉ kiểm tra hình dạng của code mà còn phải xác định **ngữ nghĩa phép toán và trạng thái**. Khi code sửa, chứng minh có thể cần được xem lại. Một bài kiểm tra đã PASS với phiên bản cũ không bảo đảm phiên bản mới duy trì cùng bất biến.

## 15. Bất biến trong hệ thống thật: trạng thái, giao dịch và đồng thời

### 15.1. Bất biến của vòng lặp và bất biến nghiệp vụ khác nhau

**Bất biến vòng lặp** là điều được duy trì tại một điểm cụ thể của mỗi lượt. **Bất biến dữ liệu/nghiệp vụ** có thể là quy tắc phải được bảo vệ qua các giao dịch, ví dụ:

\[
\texttt{stock}\ge0,
\]

hoặc tổng tiền ghi nợ và ghi có trong một giao dịch sổ cái phải cân bằng theo mô hình nghiệp vụ.

Hai khái niệm dùng chung ý tưởng **điều kiện được bảo toàn bởi phép biến đổi trạng thái**, nhưng khác phạm vi và thời điểm quan sát. Không nên mặc nhiên chuyển một chứng minh trên vòng lặp **đơn luồng, dữ liệu cố định** thành bảo đảm cho hệ thống **đa tiến trình**.

### 15.2. Kiểm tra rồi cập nhật có thể phá bất biến

Giả sử kho còn đúng 1 sản phẩm. Hai yêu cầu cùng thực hiện:

~~~python
# Pseudocode cố ý không an toàn khi có nhiều tiến trình.
stock = database.read_stock(product_id)
if stock > 0:
    database.write_stock(product_id, stock - 1)
    database.create_order(product_id, customer_id)
~~~

Hai tiến trình có thể cùng đọc `stock=1`, cùng qua điều kiện, cùng tạo đơn, dù chỉ còn một sản phẩm. Ngay cả khi mỗi tiến trình duy trì bất biến cục bộ “không đặt hàng khi kết quả đọc stock <= 0”, toàn hệ thống vẫn có thể **bán quá tồn kho** vì các thao tác đọc/ghi không được phối hợp nguyên tử.

Một cơ chế đáng cân nhắc là **cập nhật có điều kiện trong giao dịch**:

~~~sql
UPDATE inventory
SET stock = stock - 1
WHERE product_id = :product_id
  AND stock > 0;
~~~

Ứng dụng phải kiểm tra **số hàng thực sự được cập nhật** và xử lý việc tạo đơn trong một giao dịch có mức bảo đảm phù hợp, kết hợp các ràng buộc dữ liệu cần thiết. Không thể suy từ một câu SQL đơn lẻ rằng toàn bộ hành vi đã an toàn với mọi mức cô lập; cần xét hệ quản trị và luồng nghiệp vụ cụ thể.

### 15.3. Vòng lặp xử lý sự kiện và các lối ra bất thường

Một tiến trình xử lý hàng đợi có thể dùng vòng lặp:

~~~text
while còn hoạt động:
    nhận bản tin
    xác minh
    cập nhật cơ sở dữ liệu
    gửi xác nhận
~~~

Một bất biến hữu ích có thể là “mỗi bản tin đã xác nhận đều tương ứng với một cập nhật bền vững”, nhưng muốn phát biểu đúng cần:

- Quy tắc **retry** khi cập nhật thành công nhưng gửi xác nhận thất bại.
- Ngữ nghĩa **idempotency** nếu bản tin được giao lại.
- Phân biệt trạng thái **đã nhận**, **đang xử lý**, **đã commit**, **đã ack**.
- Ranh giới giao dịch, thời điểm có thể xảy ra crash và cơ chế phục hồi.

Nếu vòng lặp bị hủy giữa chừng, kết luận “đã xử lý hết mọi bản tin” **không còn đúng**. Cần hậu điều kiện riêng cho **đường thành công, đường lỗi và đường hủy**. Một lập luận trên vòng lặp lý tưởng chỉ trở thành bảo đảm hệ thống khi những giả định về I/O, lỗi, tính nguyên tử và lưu trữ được nêu rõ.

### 15.4. Giới hạn tài nguyên và đảm bảo số học

- **Số nguyên:** phép tính trong chứng minh có thể giả định số nguyên toán học; chương trình thực tế có thể tràn số nếu dùng kiểu có độ rộng cố định.
- **Số dấu phẩy động:** không thỏa mọi đẳng thức đại số của số thực; `NaN`, vô cực và làm tròn có thể phá giả định của điều kiện.
- **Bộ nhớ:** cấp phát có thể thất bại; danh sách tăng không bị chặn có thể làm tiến trình hết RAM.
- **Thời gian:** vòng lặp kết thúc sau hữu hạn bước theo toán học vẫn có thể vượt deadline thực tế.
- **Mạng và đĩa:** thao tác có thể timeout hoặc lỗi; “sẽ ghi” khác “đã ghi bền vững”.

Các yếu tố này không khiến bất biến mất giá trị. Chúng buộc ta phải **xác định chính xác mô hình** mà bất biến được chứng minh, và mở rộng mô hình khi xây hệ thống sản xuất.

## 16. Bài tập thực hành có hướng dẫn

### Bài 1 — Đếm số phần tử chẵn

**Đề:** Viết vòng lặp nhận danh sách số nguyên, trả số phần tử chia hết cho 2. Hãy phát biểu I, chứng minh ba bước và tìm V.

Một cách hiện thực:

~~~python
def count_even(a: list[int]) -> int:
    i = 0
    count = 0
    while i < len(a):
        if a[i] % 2 == 0:
            count += 1
        i += 1
    return count


assert count_even([]) == 0
assert count_even([1, 2, 4, 7, 8]) == 3
~~~

**Gợi ý:**

\[
I:\quad 0\le i\le n
\quad\land\quad
\texttt{count}
=\left|\{k\mid0\le k<i,\ a_k\bmod2=0\}\right|.
\]

Khởi tạo với tiền tố rỗng; duy trì bằng cách tăng count **đúng khi** phần tử mới chẵn; kết luận với i = n; biến thiên n−i.

### Bài 2 — Chứng minh vòng lặp tính giai thừa

**Đề:** Với số nguyên n ≥ 0, tính \(n!=1\cdot2\cdots n\), quy ước \(0!=1\). Chứng minh code sau:

~~~python
def factorial_loop(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")

    i = 0
    result = 1
    while i < n:
        i += 1
        result *= i
    return result


assert factorial_loop(0) == 1
assert factorial_loop(5) == 120
~~~

**Gợi ý:** tại đầu vòng, chọn \(0\le i\le n\) và \(\texttt{result}=i!\). Ban đầu i = 0 và result = 1. Sau khi tăng i lên i+1 rồi nhân result với i mới, có \((i_{\mathrm{old}}+1)!\). Khi thoát i = n, trả n!. V = n−i giảm 1.

**Câu hỏi mở rộng:** nếu đổi thứ tự hai câu lệnh trong thân thành “nhân trước, tăng sau” thì bất biến có còn đúng không? Hãy thử n = 1 và n = 2 để tìm phản ví dụ.

### Bài 3 — Fibonacci với bất biến hai biến

**Đề:** Cho \(F_0=0,\ F_1=1,\ F_{k+2}=F_{k+1}+F_k\). Chứng minh:

~~~python
def fibonacci(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")

    a, b = 0, 1
    i = 0
    while i < n:
        a, b = b, a + b
        i += 1
    return a


assert fibonacci(0) == 0
assert fibonacci(1) == 1
assert fibonacci(7) == 13
~~~

**Gợi ý:** bất biến \(a=F_i\) và \(b=F_{i+1}\) với \(0\le i\le n\). Khởi tạo đúng với i = 0; phép gán đồng thời đưa \((F_i,F_{i+1})\) thành \((F_{i+1},F_{i+2})\); sau tăng i bất biến giữ. Khi i = n, a = F_n. V = n−i.

**Lưu ý:** phép gán đồng thời rất quan trọng. Nếu thay bằng `a=b; b=a+b` trong hai câu lệnh riêng, giá trị a dùng để tính b đã đổi và tính toán không còn giống công thức truy hồi.

### Bài 4 — Tìm lỗi ở vòng lặp tổng tiền tố

**Đề:** Một học viên viết:

~~~python
def incorrect_sum(a: list[int]) -> int:
    i = 0
    total = 0
    while i < len(a):
        i += 1
        total += a[i]
    return total
~~~

Hãy chỉ ra lỗi tại **bước duy trì** của bất biến \(\texttt{total}=\sum_{k=0}^{i-1}a_k\), đưa phản ví dụ và sửa code.

**Gợi ý:** với `a=[7]`, vòng tăng i từ 0 lên 1 rồi truy cập `a[1]`, gây `IndexError`. Phải cộng `a[i]` **trước khi tăng i**, hoặc thiết kế lại chỉ số và bất biến sao cho tương thích. Việc đổi vị trí hai câu lệnh **không chỉ là thay đổi cách viết**.

### Bài 5 — Lower bound và phần tử lặp

**Đề:** Với dãy `[1,2,2,2,4,9]`, hãy tự truy vết `lower_bound(a,2)` và `lower_bound(a,3)`. Tại sao không thể thay `a[mid] < x` bằng `a[mid] <= x` mà vẫn giữ hậu điều kiện cũ?

**Gợi ý:** lower bound của 2 là 1, của 3 là 4. Đổi phép so sánh sẽ tìm vị trí đầu tiên **lớn hơn x**; với x = 2, nó trả 4, không phải 1. Khi thay điều kiện nhánh, phải cập nhật tương ứng **bất biến và đặc tả**.

### Bài 6 — Hai bất biến của selection sort

**Đề:** Cho `a=[5,1,4,1]`. Truy vết mỗi lượt i:

1. Tiền tố `a[:i]` đã được cố định là gì?
2. `min_index` tìm thấy trong hậu tố là vị trí nào?
3. Sau swap, bất biến vòng ngoài có đúng không?
4. Vì sao cần chứng minh mảng cuối giữ nguyên **số lần xuất hiện** của giá trị 1?

**Gợi ý:** sau lượt đầu, phần tử nhỏ nhất 1 được đưa vào vị trí 0. Sau lượt kế, phần tử 1 còn lại được đưa về vị trí 1. Các phép swap không thay đổi đa tập dữ liệu. Không nên chỉ kiểm tra mảng tăng dần rồi bỏ qua điều kiện bảo toàn giá trị.

### Bài 7 — Euclid và một vòng lặp không có tiến triển

**Đề:** Hãy so sánh:

~~~python
# Cách đúng:
# while b != 0:
#     a, b = b, a % b

# Cách sai:
# while b != 0:
#     a = b
#     b = a % b
~~~

**Gợi ý:** trong cách sai, sau `a = b`, phép `a % b` bằng 0 nếu b > 0, nên hàm có thể trả **b ban đầu** thay vì gcd. Với (18,12), nó trả 12 thay vì 6. Lỗi không nhất thiết gây lặp vô hạn: có thể **dừng nhưng sai kết quả**. Bất biến \(\gcd(a,b)=\gcd(A,B)\) bị phá, vì phép cập nhật đã sử dụng giá trị mới của a.

### Bài 8 — Biến thiên trên một vòng lặp cập nhật hai con trỏ

**Đề:** Chứng minh `reverse_in_place` ở mục 12 dừng và đảo đúng danh sách. Hãy làm riêng cho n = 0, 1, 2, 3 và trường hợp n bất kỳ.

**Gợi ý:** các phần ở ngoài `[left,right]` đã chứa giá trị đúng theo phép đảo; hai vị trí đầu/cuối chưa xử lý được hoán đổi để cố định. Khi `left<right`, khoảng cách \(right-left>0\) và giảm 2 sau mỗi lượt. Nếu hai con trỏ gặp nhau, phần tử giữa trong danh sách độ dài lẻ tự đối xứng.

### Bài 9 — Thiết kế bất biến từ hậu điều kiện

**Đề:** Cho danh sách số nguyên, trả về `True` khi **mọi phần tử đều không âm**, ngược lại `False`. Hãy tự viết thuật toán dùng `while`; chọn bất biến về những phần tử đã duyệt và giải thích các đường thoát.

**Gợi ý:** một cách là:

~~~python
def all_nonnegative(a: list[int]) -> bool:
    i = 0
    while i < len(a) and a[i] >= 0:
        i += 1
    return i == len(a)


assert all_nonnegative([]) is True
assert all_nonnegative([0, 4, 2]) is True
assert all_nonnegative([0, -1, 2]) is False
~~~

Bất biến: \(0\le i\le n\) và mọi k < i có \(a_k\ge0\). Khi thoát, hoặc i = n nên toàn bộ phần tử đã thỏa, hoặc i < n và a[i] < 0 nên tồn tại phản ví dụ. Danh sách rỗng trả True theo ý nghĩa **lượng từ “mọi” trên tập rỗng**, không phải lỗi. Nếu nghiệp vụ yêu cầu danh sách phải có dữ liệu, hãy bổ sung tiền điều kiện hoặc quy tắc riêng.

## 17. Câu hỏi tự kiểm tra và đáp án

**1. Ba nghĩa vụ chứng minh bất biến là gì?**  
**Đáp án:** khởi tạo I đúng trước lần lặp đầu; nếu I và điều kiện lặp đúng thì thân lặp duy trì I; khi thoát bình thường, I kết hợp phủ định điều kiện lặp suy ra hậu điều kiện.

**2. Bất biến có phải đúng sau mỗi câu lệnh trong thân lặp không?**  
**Đáp án:** không nhất thiết. Phải xác định rõ điểm quan sát; thông thường là đầu mỗi lần kiểm tra điều kiện. Bất biến có thể tạm thời bị phá giữa thân rồi được khôi phục trước lần tiếp theo.

**3. Chứng minh ba bước đã đủ chứng minh total correctness chưa?**  
**Đáp án:** chưa. Cần chứng minh vòng lặp dừng và các thao tác trong thân không bị kẹt hoặc lỗi ngoài giả định.

**4. Vì sao `0 <= i <= n` chưa đủ để chứng minh hàm tính tổng đúng?**  
**Đáp án:** nó chỉ hạn chế chỉ số, không liên hệ `total` với các phần tử đã cộng. Phải thêm `total = sum(a[:i])`.

**5. Có thể chọn bất biến `i < n` trong vòng `while i < n` không?**  
**Đáp án:** không phải bất biến có ý nghĩa ở mọi lần kiểm tra, vì khi thoát điều kiện này sai. Nên dùng `0 <= i <= n` hoặc một mệnh đề khác vẫn đúng lúc thoát.

**6. Chỉ dựa vào `i < n` sai, có suy ra `i = n` không?**  
**Đáp án:** chưa. Cần kết hợp với bất biến `i <= n` (và miền số/thứ tự phù hợp); khi đó `i >= n` và `i <= n` mới cho i = n.

**7. Tại sao binary search dùng `[lo,hi)` lại cho phép `hi = n`?**  
**Đáp án:** hi là **biên phải không thuộc khoảng**; chỉ truy cập mid khi `lo <= mid < hi <= n`, nên không bao giờ đọc `a[n]`.

**8. Hàm biến thiên cần điều kiện nào?**  
**Đáp án:** trong lúc vòng lặp tiếp tục, nó nằm trong miền well-founded thích hợp (thường là số nguyên không âm) và giảm nghiêm ngặt mỗi lượt; còn phải bảo đảm thân lặp có thể hoàn tất theo giả định.

**9. Vì sao selection sort cần cả chứng minh thứ tự và giữ đa tập?**  
**Đáp án:** một dãy có thể được sắp xếp nhưng mất, nhân bản hoặc thay đổi giá trị đầu vào. Swap giữ đa tập, còn bất biến giúp chứng minh thứ tự.

**10. Trong Euclid, bất biến gì quan trọng hơn việc a hoặc b giảm?**  
**Đáp án:** \(\gcd(a,b)=\gcd(A,B)\) bảo toàn đáp án; còn **b giảm** là cơ sở cho chứng minh kết thúc, không thay thế chứng minh tính đúng.

**11. Vì sao `assert` PASS trên 10.000 lần chạy chưa phải chứng minh?**  
**Đáp án:** đó là tập hữu hạn đường thực thi; còn nhiều đầu vào/nhánh chưa thử, và chính phép kiểm tra có thể sai. Chứng minh cần bao phủ mọi trạng thái thuộc mô hình và tiền điều kiện đã nêu.

**12. Khi vòng lặp thoát bằng `break`, có luôn suy ra điều kiện `while` là False không?**  
**Đáp án:** không. Phải phân tích đường thoát `break` riêng với đường thoát vì điều kiện vòng lặp sai.

**13. Nếu một bất biến luôn đúng trên máy đơn luồng, nó có chắc đúng khi có hai giao dịch cơ sở dữ liệu đồng thời không?**  
**Đáp án:** không tự động. Các tiến trình có thể quan sát và cập nhật trạng thái xen kẽ; cần thiết kế giao dịch, khóa, ràng buộc và mô hình nhất quán phù hợp.

**14. Một vòng lặp luôn dừng thì đã chắc trả đáp án đúng chưa?**  
**Đáp án:** chưa. Tính dừng và tính đúng một phần là hai nghĩa vụ khác nhau; phải có cả hai mới kết luận đúng toàn phần.

## 18. Tổng kết: công thức tư duy khi chứng minh vòng lặp

Khi đọc hoặc viết một thuật toán có vòng lặp, hãy đi theo thứ tự:

1. **Xác định P và Q:** đầu vào nào hợp lệ và đầu ra phải thỏa điều gì?
2. **Chọn điểm quan sát:** bất biến được kiểm tra ở đầu hay cuối mỗi lượt?
3. **Tìm I có ý nghĩa:** biến đang đại diện cho tiền tố đã xử lý, tập ứng viên còn lại, đại lượng được bảo toàn hoặc đoạn kết quả đã cố định?
4. **Chứng minh khởi tạo:** I đúng **trước lần kiểm tra đầu tiên**?
5. **Chứng minh duy trì:** từ \(I\land B\), mọi nhánh thân lặp có đưa trở lại I?
6. **Chứng minh kết luận:** khi \(I\land\neg B\), có suy ra Q? Có `break`/`return` cần phân tích riêng không?
7. **Chứng minh dừng:** có biến thiên giảm trên một miền well-founded, và các thao tác bên trong có hoàn tất không?
8. **Đối chiếu code với mô hình:** chỉ số, kiểu số, dữ liệu rỗng, lỗi I/O, trạng thái dùng chung và tài nguyên có phù hợp giả định không?

Ba bước **khởi tạo — duy trì — kết luận** là cách biến trực giác “vòng lặp có vẻ đúng” thành lập luận có thể kiểm tra. Khi kết hợp thêm chứng minh **kết thúc**, ta có phương pháp chứng minh tính đúng toàn phần cho rất nhiều thuật toán cơ bản. Tư duy này không dừng ở bài tập: nó giúp thiết kế cấu trúc dữ liệu, phân tích thuật toán, xây các phép cập nhật an toàn và nhận diện những giới hạn khi chương trình vận hành trong hệ điều hành, mạng hoặc cơ sở dữ liệu thực tế.

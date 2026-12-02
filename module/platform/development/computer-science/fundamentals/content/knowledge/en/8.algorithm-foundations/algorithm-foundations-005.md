# Đầu vào, đầu ra, trạng thái trung gian và bất biến

> **Chương:** Nền tảng thuật toán  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Một đoạn mã có thể cho ra kết quả đúng ở vài ví dụ nhưng vẫn sai ở dữ liệu rỗng, phần tử trùng nhau hoặc giá trị nằm sát ranh giới. Để hiểu *vì sao* thuật toán đúng, ta cần nhìn sâu hơn đầu vào và kết quả cuối: **sau mỗi bước, chương trình đang giữ những thông tin gì và điều gì vẫn luôn được bảo đảm đúng?**

Bốn khái niệm **đầu vào, đầu ra, trạng thái trung gian và bất biến** tạo thành khung tư duy đó. Đầu vào xác định bài toán cụ thể; đầu ra xác định mục tiêu; trạng thái trung gian ghi nhận tiến trình; bất biến mô tả tính chất luôn được duy trì ở những thời điểm xác định trong quá trình thực hiện. Khi kết hợp với lập luận về **tiến triển và tính dừng**, chúng cho ta cách xây dựng và kiểm tra thuật toán có hệ thống.

Sau bài này, bạn có thể:

1. Viết rõ miền đầu vào, đầu ra, tiền điều kiện và hậu điều kiện của một thuật toán.
2. Xác định các biến tạo nên trạng thái và lần theo trạng thái qua từng vòng lặp.
3. Phát biểu bất biến vòng lặp đủ mạnh, kiểm tra lúc khởi tạo, khi cập nhật và khi kết thúc.
4. Phân biệt **bất biến**, **điều kiện dừng**, **hậu điều kiện** và **đại lượng chứng minh tiến triển**.
5. Chứng minh tính đúng đắn của thuật toán tính tổng và tìm kiếm nhị phân dạng tìm vị trí chèn.
6. Phát hiện lỗi lệch chỉ số, mất dữ liệu, điều kiện nhánh sai và giả định đầu vào bị vi phạm.
7. Liên hệ bất biến với cấu trúc dữ liệu, chương trình đồng thời, cơ sở dữ liệu và các hệ thống xử lý yêu cầu.

## 1. Bốn thành phần của một thuật toán

Xét bài toán tính tổng các số nguyên trong danh sách:

~~~text
Đầu vào:  [4, -1, 7]
Đầu ra:  10
~~~

Chỉ nhìn hai dòng này chưa cho biết chương trình tính toán thế nào. Một thuật toán quét từ trái qua phải có thể duy trì hai biến: **vị trí đang xét** và **tổng của những phần tử đã xử lý**.

~~~text
Đầu vào
  [4, -1, 7]
      │
      ▼
Trạng thái (i=0, total=0)
      │ xét 4
      ▼
Trạng thái (i=1, total=4)
      │ xét -1
      ▼
Trạng thái (i=2, total=3)
      │ xét 7
      ▼
Trạng thái (i=3, total=10)
      │
      ▼
Đầu ra 10
~~~

| Thành phần | Trả lời câu hỏi nào? | Trong ví dụ |
|---|---|---|
| **Đầu vào** (*input*) | Thuật toán nhận dữ liệu gì? | Danh sách số nguyên `items` |
| **Đầu ra** (*output*) | Thuật toán phải trả kết quả nào? | Tổng của mọi phần tử |
| **Trạng thái trung gian** (*intermediate state*) | Tại bước hiện tại ta đã biết hoặc đã xử lý điều gì? | Cặp `(i, total)` |
| **Bất biến** (*invariant*) | Tính chất nào phải đúng ở các mốc xử lý đã chọn? | `total` bằng tổng của `items[0:i]` |

Bất biến là một **khẳng định về trạng thái**, chứ không phải một biến dữ liệu riêng. Biến `total` có thể liên tục thay đổi; điều bất biến là **mối quan hệ** giữa `total` và phần dữ liệu đã được xử lý.

## 2. Đầu vào: dữ liệu và các giả định phải được nói rõ

**Đầu vào** là dữ liệu mà một lần thực hiện thuật toán nhận được. Để thuật toán có nghĩa, thường cần quy định:

- **Số lượng và kiểu dữ liệu:** một số nguyên, hai số thực, mảng số, đồ thị hay chuỗi ký tự?
- **Miền giá trị:** có cho phép số âm, số 0, mảng rỗng, phần tử trùng lặp không?
- **Quan hệ giữa các trường:** dãy đã sắp xếp chưa, ngày bắt đầu có trước ngày kết thúc không?
- **Quy ước biểu diễn:** chỉ số bắt đầu từ 0 hay 1, đơn vị byte hay ký tự, số có dấu hay không?
- **Khả năng thay đổi dữ liệu:** thuật toán chỉ đọc đầu vào hay được phép sửa tại chỗ?

Với bài toán tính tổng, một đặc tả đơn giản có thể là:

> Nhận một danh sách hữu hạn gồm các **số nguyên**; danh sách được phép rỗng và chứa số âm. Trả về tổng toán học của tất cả phần tử, không thay đổi danh sách đầu vào.

Ví dụ này có những hậu quả cụ thể: tổng của danh sách rỗng là **0**; với `[4, -1, 7]`, tổng là **10**, không phải 12; không được dùng tính chất “tổng tăng sau mỗi bước”, vì gặp số âm thì tổng có thể giảm.

### 2.1. Tiền điều kiện (*precondition*)

**Tiền điều kiện** là điều được giả định đúng trước khi thuật toán bắt đầu. Trong logic chương trình, ta thường ký hiệu nó là \(P\).

Ví dụ với tìm kiếm nhị phân, tiền điều kiện có thể là:

\[
P:\quad \text{dãy }a[0..n-1]\text{ đã sắp xếp không giảm}.
\]

Nếu đầu vào là `[8, 1, 5]`, tiền điều kiện không được thỏa. Kết quả sai khi chạy tìm kiếm nhị phân trên dãy này không tự động bác bỏ tính đúng đắn của thuật toán **trên miền đầu vào hợp lệ**.

Một chương trình thực tế có thể **kiểm tra và từ chối** đầu vào không hợp lệ hoặc **yêu cầu bên gọi bảo đảm** tiền điều kiện. Hành vi lỗi phải được xác định trong hợp đồng của chương trình/API; không được tự suy ra rằng mọi thuật toán đều phải tự xác minh tất cả giả định.

### 2.2. Đầu vào không nhất thiết là một đối tượng bất biến

Trong những ví dụ đơn luồng, ta thường giả định đầu vào **không đổi trong lúc tính**. Trong hệ thống thực tế, dữ liệu có thể nằm trong bộ nhớ chia sẻ, tệp đang ghi hoặc bản ghi cơ sở dữ liệu đang được cập nhật. Khi đó, phát biểu bất biến dựa trên “dãy ban đầu” chỉ có ý nghĩa nếu chương trình có:

- Một **bản sao/snapshot nhất quán**;
- Cơ chế **đồng bộ**;
- Hoặc một đặc tả cho phép thay đổi và giải thích rõ trạng thái nào được quan sát.

Đây là lý do phải phân biệt mô hình thuật toán tuần tự với điều kiện vận hành của chương trình đồng thời hoặc phân tán.

## 3. Đầu ra: một kết quả đúng phải được mô tả chính xác

**Đầu ra** là giá trị hoặc trạng thái quan sát được khi công việc hoàn tất. Một thuật toán trả số nguyên, một danh sách đã sắp xếp, vị trí tìm thấy hoặc cập nhật một cấu trúc dữ liệu tại chỗ đều có thể có **hợp đồng đầu ra**.

Trong bài toán tính tổng, hậu điều kiện (*postcondition*) là:

\[
Q:\quad \text{result}=\sum_{k=0}^{n-1}a_k,
\]

trong đó \(n\) là số phần tử của đầu vào, và tổng rỗng được quy ước bằng 0.

Trong bài toán tìm kiếm, câu “trả về chỉ số” chưa đủ. Cần biết:

- Chỉ số đếm từ 0 hay 1?
- Nếu không tìm thấy, trả \(-1\), `None` hay vị trí chèn?
- Nếu có nhiều phần tử bằng nhau, trả vị trí **đầu tiên**, **cuối cùng** hay **bất kỳ**?
- Hàm có được thay đổi thứ tự dữ liệu đầu vào không?

Ví dụ, một hàm tìm kiếm có thể trả đúng **một vị trí bất kỳ** chứa giá trị cần tìm; kiểm thử ép nó phải trả **vị trí đầu tiên** sẽ sai nếu hợp đồng không hứa điều đó.

### 3.1. Hậu điều kiện không phải bất biến vòng lặp

Ở bước đầu của thuật toán tính tổng, `total=0` chưa phải tổng của toàn bộ `[4,-1,7]`. **Hậu điều kiện** chỉ phải đúng **khi thuật toán kết thúc thành công**. Bất biến, ngược lại, là tính chất được duy trì **trong khi thuật toán đang thực hiện**, thường ở điểm bắt đầu/kết thúc từng vòng lặp.

Hai khái niệm kết hợp như sau:

~~~text
Tiền điều kiện P
       │
Khởi tạo trạng thái
       │
       ▼
    Bất biến I  ◄─────┐
       │               │
       ├─ điều kiện lặp đúng
       │               │
       ▼               │
  Cập nhật trạng thái ──┘
       │
       └─ điều kiện lặp sai
               │
               ▼
    I + điều kiện dừng
               │
               ▼
       Hậu điều kiện Q
~~~

Sơ đồ là cách mô tả **vòng lặp**, không phải quy tắc bắt buộc rằng mọi thuật toán đều có một vòng `while` trong mã.

## 4. Trạng thái trung gian: “mình đang ở đâu trong lời giải?”

**Trạng thái** (*state*) là tập hợp thông tin đủ để quyết định bước tiếp theo trong mô hình đang xét. Nó có thể bao gồm biến cục bộ, chỉ số, tập phần tử chưa xử lý, ngăn xếp, bảng kết quả tạm hoặc trạng thái của môi trường.

Một biểu diễn chung:

\[
S_{t+1}=F(S_t,I),
\]

trong đó \(S_t\) là trạng thái ở bước \(t\), \(I\) là đầu vào được giả định cố định và \(F\) là quy tắc chuyển trạng thái. Đầu ra có thể được tính từ trạng thái cuối \(S_T\).

Với thuật toán tính tổng, chỉ cần:

\[
S_i=(i,\text{total}).
\]

Nếu đã biết `items`, `i` và `total`, ta có thể xác định bước tiếp: nếu \(i<n\), cộng `items[i]` rồi tăng `i`; nếu \(i=n\), trả `total`.

### 4.1. Truy vết trạng thái bằng bảng

Với `items = [4, -1, 7]`, ở **đầu mỗi vòng lặp**:

| Bước | `i` | Phần đã xử lý `items[0:i]` | `total` | Phần còn lại |
|---:|---:|---|---:|---|
| Khởi tạo | 0 | `[]` | 0 | `[4, -1, 7]` |
| Sau phần tử 4 | 1 | `[4]` | 4 | `[-1, 7]` |
| Sau phần tử -1 | 2 | `[4, -1]` | 3 | `[7]` |
| Sau phần tử 7 | 3 | `[4, -1, 7]` | 10 | `[]` |

Mỗi hàng biểu diễn một **mốc trạng thái nhất quán**. Không chỉ ghi giá trị các biến: việc thêm cột **đã xử lý** và **còn lại** giúp nhìn thấy ý nghĩa của `i`.

### 4.2. Trạng thái nào cần theo dõi?

Không phải mọi biến đều có vai trò giống nhau:

| Loại thông tin | Ví dụ | Vai trò |
|---|---|---|
| Dữ liệu đầu vào | `items` | Cung cấp bài toán cụ thể |
| Vị trí/tiến độ | `i`, `left`, `right` | Biết phần nào đã xét |
| Kết quả tạm | `total`, `best` | Lưu thông tin tích lũy |
| Dữ liệu chờ xử lý | Stack, queue, tập ứng viên | Biết việc còn lại |
| Trạng thái môi trường | Kết nối mạng, giao dịch, đồng hồ | Ảnh hưởng hành vi chương trình thật |

Chỉ đưa vào mô hình những thành phần cần để **giải thích chuyển trạng thái và chứng minh tính đúng đắn**. Khi cần phân tích hiệu năng hoặc tương tranh, có thể phải mở rộng mô hình.

## 5. Bất biến: tính chất luôn đúng dù trạng thái thay đổi

**Bất biến** là một phát biểu logic về trạng thái, được yêu cầu đúng tại **mỗi mốc xác định** trong quá trình thực hiện. Với vòng lặp, mốc phổ biến nhất là **ngay trước mỗi lần kiểm tra điều kiện lặp**, bao gồm cả lúc vừa khởi tạo và lúc vòng lặp sắp kết thúc.

Trong thuật toán tính tổng:

\[
\boxed{I(i,\text{total}):\
0\le i\le n\quad\land\quad
\text{total}=\sum_{k=0}^{i-1}a_k.}
\]

Phát biểu này gồm hai phần:

1. `i` luôn nằm trong khoảng hợp lệ từ 0 đến n.
2. `total` luôn đúng bằng tổng của **i phần tử đầu tiên**.

Ta không khẳng định `total` **giữ nguyên**. Nó lần lượt là 0, 4, 3, 10. Quan hệ **“bằng tổng đoạn đầu đã xét”** mới là điều bất biến.

### 5.1. Một bất biến phải được phát biểu đủ chính xác

Câu “`total` là một tổng nào đó” quá yếu vì gần như giá trị nào cũng có thể được mô tả như tổng. Câu “`total` luôn bằng tổng toàn bộ dãy” lại quá mạnh và **sai ngay khi khởi tạo** nếu đầu vào có tổng khác 0.

Bất biến hữu ích nằm giữa hai cực:

- **Đúng ở trạng thái khởi tạo**.
- **Được duy trì qua mỗi lần lặp**.
- **Kết hợp với điều kiện dừng đủ để suy ra kết quả cần chứng minh**.

Đây là cách chọn một bất biến thực sự phục vụ lập luận, thay vì chỉ đặt tên cho điều đang quan sát.

### 5.2. “Luôn đúng” tại mốc nào?

Giả sử thân vòng lặp thực hiện:

~~~python
total += items[i]
i += 1
~~~

Sau lệnh thứ nhất nhưng **trước** lệnh thứ hai, `total` đã chứa phần tử `items[i]` mới, còn `i` chưa tăng. Khi đó công thức `total == sum(items[:i])` **có thể tạm thời sai**. Điều này không phá vỡ chứng minh: ta đang phát biểu bất biến tại **đầu và cuối mỗi vòng hoàn chỉnh**, khi cả hai lệnh cập nhật đã thực hiện.

Khi nói đến bất biến ở cấp độ hệ thống (như số dư không âm tại thời điểm giao dịch hoàn tất), phải nêu rõ **ranh giới quan sát**. Những bước trung gian chưa commit có thể không được phép lộ ra cho bên ngoài.

## 6. Chứng minh bất biến vòng lặp qua ba bước

Với một bất biến \(I\), ta chứng minh:

1. **Khởi tạo:** \(I\) đúng trước vòng lặp đầu tiên.
2. **Duy trì:** nếu \(I\) đúng ở đầu một vòng và điều kiện lặp cho phép chạy, thì \(I\) vẫn đúng ở đầu vòng tiếp theo.
3. **Kết thúc:** khi vòng dừng, \(I\) cùng với điều kiện dừng suy ra hậu điều kiện \(Q\).

Ba bước giúp chứng minh **tính đúng đắn một phần** (*partial correctness*): **nếu thuật toán kết thúc** thì kết quả đúng. Muốn chứng minh **tính đúng đắn toàn phần** (*total correctness*), ta cần bổ sung chứng minh **thuật toán thực sự kết thúc** với mọi đầu vào hợp lệ.

### 6.1. Định nghĩa chương trình tính tổng

~~~python
def sum_items(items: list[int]) -> int:
    """Trả về tổng các số nguyên trong items; không sửa items."""
    i = 0
    total = 0
    n = len(items)

    while i < n:
        total += items[i]
        i += 1

    return total


assert sum_items([]) == 0
assert sum_items([4, -1, 7]) == 10
assert sum_items([-5, -2]) == -7
assert sum_items([0, 0, 0]) == 0
~~~

Mã trên giả định `items` là danh sách hữu hạn gồm số nguyên, không bị thay đổi bên ngoài trong lúc gọi hàm. Những lệnh `assert` chỉ **minh họa các ca kiểm tra**; bản thân chúng không phải chứng minh cho mọi đầu vào.

### 6.2. Bước 1 — Khởi tạo

Ban đầu `i=0`, `total=0`. Tổng của **0 phần tử đầu tiên** là tổng rỗng, bằng 0:

\[
\sum_{k=0}^{-1} a_k=0.
\]

Do đó `total` bằng tổng của phần đã xử lý và \(0\le i\le n\). Bất biến đúng.

### 6.3. Bước 2 — Duy trì

Giả sử đầu vòng lặp có:

\[
\text{total}=\sum_{k=0}^{i-1}a_k
\quad\text{và}\quad i<n.
\]

Thân vòng thêm `a[i]` vào `total`, rồi tăng chỉ số thành \(i'=i+1\). Tổng mới là:

\[
\begin{aligned}
\text{total}'
&=\text{total}+a_i\\
&=\sum_{k=0}^{i-1}a_k+a_i\\
&=\sum_{k=0}^{i}a_k
=\sum_{k=0}^{i'-1}a_k.
\end{aligned}
\]

Vì \(i<n\), sau khi tăng có \(0\le i'\le n\). Như vậy cả hai phần của bất biến được duy trì.

### 6.4. Bước 3 — Suy ra kết quả khi dừng

Điều kiện lặp là \(i<n\). Khi vòng dừng, ta có \(i\ge n\). Bất biến đồng thời cho \(i\le n\), nên **\(i=n\)**. Thay vào công thức bất biến:

\[
\text{total}=\sum_{k=0}^{n-1}a_k.
\]

Đây chính là hậu điều kiện. Vì hàm trả về `total`, nó trả đúng tổng yêu cầu.

### 6.5. Chứng minh tính dừng bằng đại lượng giảm

Chọn **đại lượng tiến triển** (*loop variant*, *ranking function*):

\[
V=n-i.
\]

Ở đầu mỗi vòng khi điều kiện lặp đúng, \(V\) là một **số nguyên dương**. Mỗi vòng tăng `i` đúng 1 nên \(V\) giảm đúng 1. Một số nguyên không âm không thể giảm mãi mà vẫn không âm; cuối cùng vòng phải dừng.

Lập luận này cũng chỉ rõ lỗi thường gặp: nếu quên lệnh `i += 1`, đại lượng \(V\) không giảm và thuật toán có thể lặp vô hạn.

## 7. Bất biến khác điều kiện dừng và đại lượng tiến triển

| Khái niệm | Ví dụ trong `sum_items` | Chức năng |
|---|---|---|
| **Tiền điều kiện** | `items` là dãy số nguyên hữu hạn, không đổi | Xác định đầu vào áp dụng |
| **Bất biến** | `total == sum(items[:i])` và \(0\le i\le n\) | Mô tả điều đúng trong suốt vòng lặp |
| **Điều kiện tiếp tục** | `i < n` | Quyết định có chạy thêm một vòng |
| **Điều kiện dừng** | `i >= n` | Cho biết vòng đã hoàn tất |
| **Đại lượng giảm** | \(n-i\) | Chứng minh có tiến triển tới kết thúc |
| **Hậu điều kiện** | Trả tổng của toàn bộ danh sách | Xác định kết quả cuối phải đúng |

**Bất biến không tự chứng minh tính dừng.** Ví dụ, một vòng lặp có thể luôn giữ `total=0` nhưng chạy mãi không tăng `i`. Ngược lại, một vòng lặp chắc chắn dừng không nhất thiết trả kết quả đúng.

### 7.1. Ký pháp Hoare ở mức nhập môn

Một cách viết gọn điều kiện đúng đắn là:

\[
\{P\}\ C\ \{Q\},
\]

trong đó \(P\) là tiền điều kiện, \(C\) là đoạn chương trình, \(Q\) là hậu điều kiện. Theo cách hiểu **tính đúng đắn một phần**, bộ ba này nói: nếu \(P\) đúng trước khi chạy \(C\), thì **nếu \(C\) kết thúc bình thường**, \(Q\) đúng sau đó. Để khẳng định thuật toán **luôn hoàn tất**, cần thêm lập luận về tính dừng.

Với vòng lặp `while B: body`, quy tắc trực giác là:

\[
\{I\land B\}\ \text{body}\ \{I\}
\quad\Longrightarrow\quad
\{I\}\ \text{while }B:\text{ body}\ \{I\land\neg B\}.
\]

Ký pháp này giúp ta thấy vì sao phải giữ bất biến sau mỗi vòng và dùng **phủ định điều kiện lặp** để rút ra kết luận khi kết thúc.

## 8. Ví dụ sâu hơn: tìm vị trí chèn bằng tìm kiếm nhị phân

Thuật toán tính tổng cho bất biến đơn giản. Để thấy bất biến hướng dẫn cách **loại bỏ ứng viên** mà vẫn không bỏ sót đáp án, ta dùng bài toán *lower bound*.

### 8.1. Đặc tả bài toán

**Đầu vào:** một dãy `a` gồm \(n\) số nguyên, đã **sắp xếp không giảm**, và số nguyên `target`.

**Đầu ra:** vị trí \(p\) đầu tiên sao cho `a[p] >= target`. Nếu mọi phần tử đều nhỏ hơn `target`, trả về \(p=n\). Nếu dãy rỗng, trả về 0.

Đặc tả tương đương với hai mệnh đề:

\[
\begin{aligned}
&0\le p\le n,\\
&\forall k<p:\ a_k<\text{target},\\
&\forall k\ge p,\ k<n:\ a_k\ge\text{target}.
\end{aligned}
\]

**Điểm quan trọng:** kết quả là **vị trí chèn giữ thứ tự**, không phải nhất thiết là vị trí của một phần tử bằng `target`. Với dãy `[1,3,3,3,8]` và `target=4`, kết quả phải là **4**, mặc dù số 4 không nằm trong dãy.

### 8.2. Trạng thái và bất biến

Dùng khoảng ứng viên **nửa mở** `[left, right)`:

- `left` là chỉ số đầu còn có thể là vị trí chèn;
- `right` là ranh giới sau chỉ số cuối còn cần xét;
- Độ dài khoảng chưa được xác định là `right-left`.

Bất biến:

\[
\boxed{
\begin{aligned}
&0\le left\le right\le n,\\
&\forall k<left:\ a_k<target,\\
&\forall k\ge right,\ k<n:\ a_k\ge target.
\end{aligned}
}
\]

Diễn giải: **mọi phần tử bên trái đã được chứng minh nhỏ hơn mục tiêu; mọi phần tử ở bên phải đã được chứng minh lớn hơn hoặc bằng mục tiêu**. Vùng `[left,right)` là phần **chưa kết luận**.

~~~text
0              left                right              n
|------ < target ------|--- chưa biết ---|--- >= target ---|
                     [left, right)
~~~

### 8.3. Mã Python dùng khoảng nửa mở

~~~python
def lower_bound(a: list[int], target: int) -> int:
    """Vị trí đầu tiên i có a[i] >= target, hoặc len(a).

    Tiền điều kiện: a đã sắp xếp không giảm và không đổi lúc tìm.
    """
    left, right = 0, len(a)

    while left < right:
        mid = left + (right - left) // 2
        if a[mid] < target:
            left = mid + 1
        else:
            right = mid

    return left


assert lower_bound([], 3) == 0
assert lower_bound([1, 3, 3, 3, 8], 3) == 1
assert lower_bound([1, 3, 3, 3, 8], 4) == 4
assert lower_bound([1, 3, 3, 3, 8], 9) == 5
assert lower_bound([1, 3, 3, 3, 8], -1) == 0
~~~

Việc viết `left + (right-left)//2` tránh nguy cơ tràn khi cộng trực tiếp hai chỉ số trong một số ngôn ngữ dùng số nguyên độ rộng cố định. Với số nguyên Python thông thường, lỗi tràn theo phép cộng chỉ số kiểu đó không phải vấn đề tương tự, nhưng công thức vẫn rõ ràng.

### 8.4. Truy vết trường hợp phần tử trùng nhau

Với `a=[1,3,3,3,8]`, `target=3`:

| Lần | `left` trước | `right` trước | `mid` | `a[mid]` | Nhánh thực hiện | Khoảng còn lại |
|---:|---:|---:|---:|---:|---|---|
| 1 | 0 | 5 | 2 | 3 | `right=mid` | `[0,2)` |
| 2 | 0 | 2 | 1 | 3 | `right=mid` | `[0,1)` |
| 3 | 0 | 1 | 0 | 1 | `left=mid+1` | `[1,1)` |

Hai ranh giới gặp nhau ở **1**, nên kết quả là 1. Nếu chỉ muốn tìm **bất kỳ** vị trí chứa 3, có những thuật toán tìm kiếm nhị phân trả về 2 hoặc 3; nhưng *lower bound* có hợp đồng **vị trí đầu tiên thỏa `>=`**, nên phải trả 1.

### 8.5. Chứng minh bất biến

**Khởi tạo:** `left=0`, `right=n`. Hai vùng ngoài khoảng ứng viên đều rỗng. Mọi phát biểu `forall` trên một tập rỗng là đúng; đồng thời \(0\le0\le n\le n\). Bất biến đúng.

**Duy trì — nhánh `a[mid] < target`:** do dãy đã sắp xếp không giảm, mọi vị trí `k <= mid` đều có `a[k] <= a[mid] < target`. Chúng không thể là vị trí đầu tiên có giá trị `>= target`. Ta đặt `left=mid+1`; phần mới loại ở bên trái thỏa tính chất của bất biến. Ranh giới phải giữ nguyên.

**Duy trì — nhánh `a[mid] >= target`:** do dãy đã sắp xếp không giảm, mọi vị trí `k >= mid` đều có `a[k] >= a[mid] >= target`. Đặt `right=mid`; phần mới loại ở bên phải thỏa tính chất của bất biến. Ranh giới trái giữ nguyên.

**Kết thúc:** vòng dừng khi `left >= right`. Bất biến luôn có `left <= right`, nên khi dừng `left=right=p`. Mọi phần tử trước \(p\) đều nhỏ hơn mục tiêu, mọi phần tử từ \(p\) trở đi đều lớn hơn hoặc bằng mục tiêu. **\(p\) chính là vị trí đầu tiên** cần trả về.

### 8.6. Chứng minh tính dừng và chi phí

Chọn đại lượng giảm:

\[
V=right-left.
\]

Nếu `left < right`, `mid` luôn thuộc `[left,right)`. Trong nhánh thứ nhất, `left` tăng lên ít nhất 1; trong nhánh thứ hai, `right` giảm ít nhất 1. Vì thế \(V\) là số nguyên không âm **giảm nghiêm ngặt mỗi vòng**, và vòng phải dừng.

Kích thước khoảng ứng viên còn nhiều nhất khoảng **một nửa** sau mỗi phép xét. Với đầu vào đủ lớn, số phép xét tăng theo \(\Theta(\log n)\) cho các trường hợp cần tìm ở mức khó nhất; xét như chặn trên thống nhất cho mọi \(n\ge0\), ta có \(O(\log(n+1))\) phép so sánh trong mô hình truy cập mảng, so sánh số nguyên chi phí hằng số. Thuật toán dùng \(O(1)\) **bộ nhớ phụ trợ** nếu không tính dãy đầu vào.

Không được suy rằng hàm sẽ đúng khi dãy **chưa sắp xếp**; chính giả định sắp xếp là căn cứ cho việc loại bỏ cả một nửa khoảng.

## 9. Từ bất biến đến kiểm thử và phát hiện lỗi

Một kiểm thử thường xác nhận kết quả **cuối**, còn bất biến cho phép kiểm tra **các trạng thái trung gian**. Cả hai bổ sung nhau.

### 9.1. Dùng phép khẳng định để quan sát khi phát triển

Ví dụ kiểm tra bất biến của hàm tính tổng sau mỗi vòng:

~~~python
def sum_items_checked(items: list[int]) -> int:
    i = 0
    total = 0
    n = len(items)

    while i < n:
        assert 0 <= i <= n
        assert total == sum(items[:i])

        total += items[i]
        i += 1

        assert 0 <= i <= n
        assert total == sum(items[:i])

    return total
~~~

Những `assert` trên minh họa **vị trí kiểm tra bất biến**. Chúng **không phải phép chứng minh**, vì chỉ chạy cho những đầu vào thực sự thử. Đặc biệt:

- Python có thể bỏ qua `assert` khi chạy với chế độ tối ưu hóa `-O`; vì vậy **không nên dùng `assert` thay cho kiểm tra đầu vào bắt buộc của sản phẩm**.
- `sum(items[:i])` tạo lát cắt và cộng lại đoạn đầu; nếu kiểm tra ở mọi vòng, **độ phức tạp của bản debug tăng** so với hàm tính tổng thông thường.
- Trong chương trình có trạng thái dùng chung, phép kiểm tra có thể cần đồng bộ để tránh đọc những thành phần ở các thời điểm không nhất quán.

### 9.2. Kiểm thử theo đặc tả thay vì thử ngẫu nhiên

Với `sum_items`, nên thử:

| Ca | Đầu vào | Đầu ra kỳ vọng | Mục tiêu |
|---|---|---:|---|
| Rỗng | `[]` | 0 | Quy ước tổng rỗng |
| Một phần tử | `[9]` | 9 | Biên n = 1 |
| Có số âm | `[4,-1,7]` | 10 | Không giả định tổng chỉ tăng |
| Toàn số 0 | `[0,0,0]` | 0 | Bước cộng không làm đổi tổng |
| Triệt tiêu nhau | `[8,-8]` | 0 | Trạng thái trung gian khác đầu ra cuối |

Với `lower_bound`, cần thử dãy rỗng, phần tử đơn, mục tiêu nhỏ hơn tất cả, lớn hơn tất cả, nằm giữa hai giá trị và các phần tử **trùng lặp**.

Một phép kiểm tra **kết quả đúng** trên các ví dụ chỉ là bằng chứng thực nghiệm hữu hạn. Chứng minh bất biến hợp lệ, cộng với tính dừng, cho kết luận tổng quát **trong miền tiền điều kiện**.

### 9.3. Khi phát hiện lỗi, hãy truy vết bước đầu tiên phá bất biến

Giả sử ai đó viết sai:

~~~python
def wrong_sum(items):
    i = 0
    total = 0
    while i < len(items):
        i += 1
        total += items[i]  # Sai: đã tăng i trước khi truy cập.
    return total
~~~

Với `items=[4,-1,7]`, vòng đầu truy cập `items[1]` thay vì `items[0]`, nên bất biến “`total` là tổng i phần tử đầu tiên” **sai ngay sau vòng đầu**. Ở vòng cuối còn có thể truy cập `items[3]` ngoài miền và phát sinh `IndexError`.

Sửa bằng cách **đọc `items[i]` trước, sau đó tăng `i`**, như thuật toán ở mục 6. Bất biến không chỉ nói hàm sai; nó chỉ rõ **bước chuyển trạng thái đầu tiên không còn hợp lệ**.

## 10. Các kiểu bất biến thường gặp khi học thuật toán

Mỗi thuật toán có cách chia dữ liệu thành phần **đã xử lý**, **đang xem xét** và **chưa xử lý** riêng. Hãy tìm một quan hệ đặc trưng thay vì cố dùng một bất biến cho mọi bài toán.

| Dạng thuật toán | Trạng thái cần theo dõi | Một bất biến có ích |
|---|---|---|
| Tính tổng | `i, total` | `total` bằng tổng của `i` phần tử đầu |
| Tìm lớn nhất | `i, best` | `best` là lớn nhất trong `i` phần tử đã xét |
| Tìm kiếm nhị phân | `left, right` | Các ứng viên ngoài khoảng đã được loại bằng lý do hợp lệ |
| Sắp xếp chèn | `i`, đoạn tiền tố | Tiền tố `a[0:i]` đã sắp xếp, giữ đủ các phần tử vốn thuộc tiền tố |
| Duyệt đồ thị | Tập đã thăm, hàng đợi/ngăn xếp | Các đỉnh đã được xử lý theo quy tắc và dữ liệu chờ có ý nghĩa đã định |
| Duyệt hai con trỏ | `left, right` | Vùng bị loại ở hai đầu không chứa đáp án cần tìm |
| Xử lý giao dịch | Trạng thái giao dịch, dữ liệu đã commit | Các ràng buộc toàn vẹn được giữ ở ranh giới commit |

Những phát biểu ở bảng là **mẫu xuất phát**. Để dùng làm chứng minh thật, phải viết điều kiện chính xác cho thuật toán cụ thể.

### 10.1. Ví dụ tìm giá trị lớn nhất

Với **danh sách không rỗng** `a` dài \(n\):

~~~python
def maximum(a: list[int]) -> int:
    if not a:
        raise ValueError("requires a nonempty list")

    best = a[0]
    i = 1
    while i < len(a):
        if a[i] > best:
            best = a[i]
        i += 1
    return best
~~~

Bất biến khi bắt đầu vòng:

\[
1\le i\le n
\quad\land\quad
\text{best}=\max(a_0,\ldots,a_{i-1}).
\]

Khởi tạo `i=1`, `best=a[0]`, nên đúng cho tiền tố một phần tử. Mỗi bước so sánh thêm `a[i]`, giữ giá trị lớn nhất của tiền tố mới. Khi `i=n`, kết quả là lớn nhất của toàn dãy.

**Lưu ý:** bất biến này không phù hợp cho dãy rỗng vì `a[0]` không tồn tại. Ta phải **thay đổi tiền điều kiện hoặc thiết kế một kết quả riêng cho dãy rỗng**, không được tiếp tục chứng minh trên trạng thái không hợp lệ.

### 10.2. Ví dụ sắp xếp chèn

Trong sắp xếp chèn, trước lần chèn phần tử thứ `i`, ta muốn giữ:

> Đoạn tiền tố `a[0:i]` đã được sắp xếp **và chứa đúng các phần tử của tiền tố ban đầu**, kể cả số lần xuất hiện.

Chỉ yêu cầu “tiền tố đã sắp xếp” là **quá yếu**: mã có thể thay tất cả phần tử thành 0 và tiền tố vẫn có thứ tự, nhưng dữ liệu bị mất. Tính đúng đắn của sắp xếp cần **cả thứ tự lẫn tính bảo toàn đa tập phần tử**.

Đây là ví dụ cho thấy một bất biến tốt thường có **nhiều vế**, mỗi vế bảo đảm một phần của hậu điều kiện.

## 11. Trạng thái trong cấu trúc dữ liệu và hệ thống thực

Khái niệm bất biến không chỉ dùng trong vòng `while`. Nó giúp kiểm tra **mọi phép chuyển trạng thái** của cấu trúc dữ liệu, dịch vụ hoặc hệ thống.

### 11.1. Bất biến của cấu trúc dữ liệu

Một số ví dụ:

- **Ngăn xếp:** nếu `size` dùng để đếm số phần tử, phải giữ `size == len(elements)` ở những mốc quan sát phù hợp.
- **Hàng đợi vòng:** các chỉ số đọc/ghi phải nằm trong miền bộ đệm; quy tắc nhận biết **rỗng** và **đầy** phải tương thích với cách quản lý `size`.
- **Cây tìm kiếm nhị phân:** với quy ước cụ thể về khóa trùng, mọi khóa trong cây con trái nhỏ hơn (hoặc nhỏ hơn hay bằng theo quy tắc) khóa nút, và các khóa ở cây con phải lớn hơn (hoặc bằng theo quy tắc).
- **Bảng băm:** mọi khóa đang lưu phải có thể được tìm lại qua chính cơ chế định vị/phân giải va chạm đã dùng khi chèn.

Các cấu trúc ấy có thể có nhiều cách cài đặt. Bất biến phải mô tả **quy ước của cách cài đặt cụ thể**, không áp đặt một điều kiện không phù hợp.

### 11.2. Cơ sở dữ liệu: bất biến ở ranh giới giao dịch

Giả sử một hệ thống chuyển tiền giữa hai tài khoản A và B, trong phạm vi đơn giản **không có phí** và **không có tiền được tạo thêm hoặc biến mất**. Đặt số dư trước giao dịch là `A0, B0`. Một bất biến nghiệp vụ có thể là:

\[
A_{\text{after}}+B_{\text{after}}=A_0+B_0
\]

sau khi giao dịch chuyển tiền **được commit thành công**. Nếu chính sách cấm số dư âm, cần thêm điều kiện mỗi số dư không âm. Trong lúc cập nhật hai bản ghi, một bước tạm thời có thể đã trừ A nhưng chưa cộng B; hệ thống phải sử dụng giao dịch và cách ly thích hợp để **không lộ trạng thái không nhất quán** cho những thao tác cần tính nhất quán.

Chỉ giữ đúng công thức trong một hàm tính tổng **không đủ** để bảo đảm an toàn giao dịch: hai giao dịch đồng thời còn có thể đọc giá trị cũ và ghi đè nhau nếu không có cơ chế phù hợp.

### 11.3. Hệ điều hành và chương trình đồng thời

Trong chương trình đơn luồng, ta có thể xem các trạng thái \(S_0,S_1,\ldots\) theo thứ tự đã xác định. Với nhiều luồng, các thao tác có thể xen kẽ. Một bất biến như `0 <= count <= capacity` của bộ đệm chỉ được bảo đảm nếu các thao tác thêm/lấy phần tử duy trì giới hạn đó **dưới mọi cách xen kẽ được cho phép**.

Nếu hai luồng cùng thấy `count < capacity` rồi cùng thêm một phần tử mà không đồng bộ, `count` có thể vượt giới hạn dù mỗi luồng **đã tự kiểm tra** điều kiện. Để bảo vệ bất biến cần cơ chế như khóa, thao tác nguyên tử hoặc cấu trúc dữ liệu đồng thời được thiết kế đúng.

### 11.4. Mạng và xử lý yêu cầu

Một dịch vụ xử lý yêu cầu có thể chuyển trạng thái:

~~~text
RECEIVED → VALIDATED → COMMITTED → RESPONDED
                │
                └─────────────→ REJECTED
~~~

Ví dụ bất biến nghiệp vụ:

> Nếu một đơn hàng ở trạng thái `COMMITTED`, bản ghi đơn hàng tương ứng đã được ghi bền vững theo hợp đồng giao dịch.

Trạng thái sau timeout không thể xác định chỉ từ việc phía khách **chưa nhận phản hồi**: yêu cầu có thể chưa xử lý, hoặc đã commit nhưng gói trả lời bị mất. Muốn tránh tạo đơn trùng khi gửi lại, hệ thống có thể dùng **khóa idempotency**, kiểm tra trạng thái giao dịch và cơ chế phối hợp phù hợp.

Bất biến giúp thiết kế trạng thái có ý nghĩa, nhưng **không tự giải quyết** các vấn đề phân tán như mạng đứt, yêu cầu trùng, thông tin cũ hoặc cập nhật đồng thời.

## 12. Các lỗi suy luận thường gặp

| Lỗi | Dấu hiệu | Cách khắc phục |
|---|---|---|
| Chỉ ghi kết quả mong muốn | “Kết quả cuối phải đúng” nhưng không giải thích từng bước | Xác định phần đã xử lý và bất biến gắn với nó |
| Bất biến quá yếu | “Chỉ số không âm” nhưng không ràng buộc giá trị kết quả tạm | Thêm mối quan hệ đủ suy ra hậu điều kiện |
| Bất biến quá mạnh | “`total` luôn là tổng toàn bộ dãy” | Dùng tổng của tiền tố đã xử lý |
| Không chứng minh khởi tạo | Phát biểu bất biến không đúng ở bước đầu | Kiểm tra trường hợp rỗng/tiền tố ban đầu |
| Bỏ qua một nhánh | Chỉ chứng minh nhánh `a[mid]<target` | Xét mọi nhánh có thể xảy ra |
| Quên tính dừng | Biến trạng thái có thể đứng yên mãi | Tìm đại lượng nguyên không âm giảm mỗi vòng |
| Lệch chỉ số | Truy cập phần tử sau khi tăng `i` | Truy vết ca \(n=0,1,2\); dùng khoảng nửa mở rõ ràng |
| Nhầm bất biến với giá trị không đổi | Nghĩ `total` phải giữ nguyên | Diễn đạt **quan hệ** luôn đúng |
| Giả định tổng chỉ tăng | Dãy có số âm khiến tổng giảm | Không đưa tính đơn điệu sai vào bất biến |
| Bỏ tiền điều kiện | Chạy tìm kiếm nhị phân trên dãy chưa sắp xếp | Ghi và bảo đảm điều kiện sắp xếp |
| Kiểm tra tại mốc sai | Bất biến tạm sai giữa hai phép gán hợp lệ | Xác định rõ đầu/cuối vòng hoặc ranh giới giao dịch |
| Nhầm kiểm thử với chứng minh | Nhiều ca chạy đúng bị xem là bảo đảm tuyệt đối | Dùng khởi tạo–duy trì–kết thúc và lập luận tiến triển |

### 12.1. Một mẫu tự hỏi khi code không chạy đúng

Thay vì chỉ thêm `print()` cho mọi biến, hãy hỏi theo thứ tự:

1. **Đầu vào có thỏa tiền điều kiện không?**
2. **Trạng thái đầu tiên có thỏa bất biến không?**
3. **Bước nào là bước đầu tiên làm bất biến sai?**
4. **Nhánh nào dùng giả định không được bảo đảm?**
5. **Bất biến và điều kiện dừng có đủ suy ra đầu ra không?**
6. **Có đại lượng nào chứng minh vòng lặp tiến đến kết thúc không?**

Những câu hỏi này chuyển việc gỡ lỗi từ **đoán dòng sai** sang kiểm tra **lập luận chuyển trạng thái**.

## 13. Quy trình thiết kế thuật toán từ đặc tả đến chứng minh

Với một bài toán mới, có thể sử dụng khuôn sau:

| Bước | Câu hỏi | Sản phẩm cần viết |
|---|---|---|
| 1. Đặc tả | Đầu vào nào hợp lệ? Đầu ra nào đúng? | Tiền điều kiện \(P\), hậu điều kiện \(Q\) |
| 2. Phân chia công việc | Phần nào đã xử lý, phần nào chưa? | Chỉ số, khoảng, tập hoặc trạng thái cần theo dõi |
| 3. Bất biến | Tính chất nào đúng từ đầu và có thể giữ qua mỗi bước? | Khẳng định \(I(S)\) rõ ràng |
| 4. Khởi tạo | Làm sao chọn trạng thái ban đầu thỏa \(I\)? | Giá trị khởi tạo và lập luận |
| 5. Cập nhật | Mỗi nhánh có giữ \(I\) và tiến gần đích không? | Quy tắc chuyển trạng thái |
| 6. Tính dừng | Đại lượng nào giảm hay tăng tới ngưỡng hữu hạn? | Variant/ranking function |
| 7. Đầu ra | Khi dừng, \(I\) suy ra \(Q\) thế nào? | Lập luận kết thúc |
| 8. Kiểm tra | Ca rỗng, biên, trùng lặp, số âm, dữ liệu lớn? | Truy vết, bộ kiểm thử, phép đo nếu cần |

Một bất biến có thể cần **sửa trong quá trình thiết kế**. Ví dụ, nếu dự kiến “mọi phần tử ngoài `[left,right)` đều nhỏ hơn target” thì nhánh loại phần bên phải của tìm kiếm nhị phân không thể giữ mệnh đề đó. Cách sửa là phân biệt **bên trái < target** và **bên phải >= target**.

## 14. Bài tập vận dụng

**Bài 1 — Phân loại khái niệm.** Với `sum_items([4,-1,7])`, hãy nêu đầu vào, đầu ra, trạng thái tại `i=2` và bất biến vòng lặp. Vì sao `total=3` ở trạng thái này không phải lỗi?

**Bài 2 — Chứng minh tổng rỗng.** Vì sao khởi tạo `total=0` phù hợp với dãy rỗng? Điều gì xảy ra nếu khởi tạo `total=1` nhưng không đổi thân vòng?

**Bài 3 — Truy vết lỗi.** Đoạn mã `wrong_sum` ở mục 9 bị sai ở bước nào với `[4,-1,7]`? Sửa để không truy cập ngoài mảng và giữ bất biến.

**Bài 4 — Tính dừng.** Với vòng `while i < n:` nhưng thân vòng không tăng `i`, có thể còn giữ một bất biến nào đó không? Vì sao vẫn chưa chứng minh tính đúng đắn toàn phần?

**Bài 5 — Tìm phần tử lớn nhất.** Viết bất biến cho thuật toán `maximum`, xác định tiền điều kiện và số lần so sánh giữa hai phần tử của dãy với \(n\ge1\).

**Bài 6 — Lower bound có trùng lặp.** Với `a=[1,3,3,3,8]`, tính `lower_bound(a,3)`, `lower_bound(a,4)`, `lower_bound(a,9)` và giải thích vì sao kết quả 4 không đồng nghĩa tìm thấy giá trị 4.

**Bài 7 — Chứng minh nhánh tìm kiếm.** Với `a` đã sắp xếp, vì sao `a[mid] < target` cho phép bỏ **mọi** chỉ số `k <= mid`? Điều gì sẽ sai nếu mảng chưa sắp xếp?

**Bài 8 — Bất biến quá yếu.** Một bạn mô tả bất biến sắp xếp là “đoạn đầu mảng đã có thứ tự tăng dần” nhưng đoạn đầu có thể đã thay mọi giá trị bằng 0. Thiếu tính chất nào?

**Bài 9 — Giao dịch và trạng thái.** Với giao dịch chuyển 100 đơn vị từ A sang B, phát biểu một bất biến về tổng số dư khi commit và một điều kiện bổ sung để ngăn số dư âm. Vì sao cần xét thao tác đồng thời?

**Bài 10 — Thiết kế thuật toán mới.** Cho danh sách số nguyên `a`, trả về số lượng phần tử **dương** trong danh sách. Hãy viết đầu vào, hậu điều kiện, trạng thái, bất biến, đại lượng giảm và mã giả hoặc Python.

**Bài 11 — Kết quả và hiệu năng.** Thuật toán tổng duyệt n phần tử có thể đúng và dừng nhưng vẫn chậm nếu dữ liệu nằm trên mạng. Bất biến đã chứng minh được điều gì? Điều gì còn cần đo?

**Bài 12 — Phản ví dụ cho tính đơn điệu.** Một người chọn bất biến “tổng đang tính luôn tăng theo chỉ số `i`”. Hãy đưa một đầu vào hợp lệ bác bỏ khẳng định này và thay bằng bất biến đúng.

### Gợi ý và lời giải

1. Đầu vào `[4,-1,7]`, đầu ra **10**. Tại `i=2`, đã xử lý `[4,-1]` và `total=3`. Bất biến là `total=sum(items[:i])`; 3 đúng bằng tổng đoạn đầu, dù chưa phải tổng toàn dãy.
2. Tổng rỗng bằng **0** theo quy ước phần tử trung hòa của phép cộng; `total=1` làm bất biến sai ngay khi khởi tạo và hàm trả kết quả lớn hơn đúng 1.
3. Ngay vòng đầu, `i` tăng từ 0 lên 1 trước khi đọc, nên cộng `-1` thay vì 4. Sửa thành `total += items[i]` rồi `i += 1`.
4. Có thể một quan hệ về tổng vẫn được giữ nếu không thay đổi biến, nhưng **đại lượng \(n-i\) không giảm**, nên vòng có thể không dừng. Tính đúng đắn một phần không bảo đảm tính dừng.
5. Tiền điều kiện: dãy **không rỗng** và các phần tử so sánh được. Bất biến: `best` là phần tử lớn nhất của đoạn `a[0:i]` với \(1\le i\le n\). Bản `maximum` ở mục 10 so sánh **n−1** lần giữa `a[i]` và `best`.
6. Kết quả lần lượt **1**, **4**, **5**. Với target 4, vị trí 4 chứa giá trị **8**; đó là vị trí chèn 4 để vẫn giữ thứ tự, không phải bằng chứng rằng 4 có sẵn.
7. Vì dãy không giảm, với mọi `k<=mid` ta có `a[k]<=a[mid]<target`, nên không vị trí nào trong vùng ấy thỏa `>=target`. Nếu dãy chưa sắp xếp, không thể suy tính chất này.
8. Thiếu **bảo toàn các phần tử của đoạn tiền tố ban đầu**, kể cả số lần xuất hiện. Sắp xếp phải vừa có thứ tự vừa không mất/thêm phần tử.
9. Bất biến ví dụ: `A_after + B_after == A_before + B_before` khi commit (trong mô hình không phí). Điều kiện ngăn âm: chỉ cho chuyển nếu số dư khả dụng đủ, và thực hiện thao tác kiểm tra/cập nhật với đồng bộ hoặc cách ly giao dịch phù hợp để tránh hai giao dịch đồng thời tiêu cùng một số tiền.
10. Ví dụ:

    ~~~python
    def count_positive(a: list[int]) -> int:
        i = 0
        count = 0
        n = len(a)
        while i < n:
            if a[i] > 0:
                count += 1
            i += 1
        return count
    ~~~

    Đầu vào: dãy số nguyên, được phép rỗng. Đầu ra: số phần tử lớn hơn 0. Bất biến: `0<=i<=n` và `count` bằng số phần tử **dương trong `a[0:i]`**. Đại lượng giảm: \(n-i\).
11. Bất biến và tính dừng chứng minh **giá trị trả về đúng** trong miền hợp lệ. Chúng không cho thời gian phản hồi thực tế: còn cần đo truy cập dữ liệu, độ trễ mạng, I/O, bộ nhớ và điều kiện hệ thống.
12. Chọn `[5,-9]`: tổng tạm 5 rồi thành −4, nên không tăng theo `i`. Bất biến đúng là **`total=sum(a[0:i])`**, không yêu cầu tổng đơn điệu.

## 15. Checklist trước khi tin một thuật toán

- [ ] Tôi đã mô tả **kiểu/miền đầu vào**, trường hợp rỗng và tiền điều kiện.
- [ ] Tôi đã viết chính xác **đầu ra phải đáp ứng điều gì**, kể cả phần tử trùng lặp và giá trị “không tìm thấy”.
- [ ] Tôi xác định được **trạng thái** và vẽ/truy vết được một vài bước.
- [ ] Bất biến phát biểu về **quan hệ đúng** giữa trạng thái và phần dữ liệu đã xử lý.
- [ ] Tôi có thể chứng minh bất biến **đúng lúc khởi tạo**.
- [ ] Tôi kiểm tra **từng nhánh cập nhật** đều duy trì bất biến.
- [ ] Tôi suy ra hậu điều kiện từ **bất biến cộng với điều kiện dừng**.
- [ ] Tôi chỉ ra được **đại lượng tiến triển** khiến thuật toán kết thúc.
- [ ] Tôi đã kiểm tra ca biên, số âm, dữ liệu rỗng hoặc trùng lặp tùy bài toán.
- [ ] Tôi không lẫn **bằng chứng thực nghiệm** với **chứng minh tổng quát**.
- [ ] Khi đưa vào hệ thống thật, tôi xem thêm thay đổi đồng thời, giao dịch, kiểu số, I/O và yêu cầu hiệu năng.

**Điểm cốt lõi:** **đầu vào** xác định phạm vi lời giải, **đầu ra** xác định điều phải đạt, **trạng thái trung gian** cho thấy tiến trình và **bất biến** nối mọi trạng thái bằng một tính chất có thể chứng minh. Với ba bước **khởi tạo–duy trì–kết thúc**, cộng thêm chứng minh **tiến triển**, ta có một phương pháp chặt chẽ để thiết kế và kiểm tra thuật toán. Cách tư duy ấy vẫn hữu ích khi thuật toán được cài đặt thành chương trình, vận hành trên hệ điều hành, làm việc qua mạng hoặc cập nhật cơ sở dữ liệu.

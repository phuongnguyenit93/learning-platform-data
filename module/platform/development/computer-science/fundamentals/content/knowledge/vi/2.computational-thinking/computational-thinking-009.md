# Tư duy bất biến: điều gì phải đúng trước, trong và sau mỗi bước

## 1. Tại sao phải quan tâm đến điều luôn đúng?

Giả sử cần viết chương trình tính tổng điểm của một danh sách. Sau khi chạy, chương trình in ra một con số. Làm sao biết con số đó đúng với **mọi** danh sách hợp lệ, thay vì chỉ đúng với vài dữ liệu đã thử?

Một cách là không chỉ xem kết quả cuối cùng, mà còn xác định **điều gì phải đúng về trạng thái của chương trình tại những thời điểm quan trọng**. Chẳng hạn, sau khi xử lý đúng **i** phần tử đầu tiên, biến **tong** phải bằng tổng của chính **i** phần tử ấy. Nếu điều này đúng ở khởi đầu, vẫn đúng sau mỗi lần xử lý phần tử tiếp theo và vòng lặp cuối cùng đã xử lý hết danh sách, ta có cơ sở chặt chẽ để kết luận kết quả đúng.

Cách suy nghĩ đó gọi là **tư duy bất biến**. Trong chương *Tư duy tính toán* của nền tảng khoa học máy tính, bất biến là công cụ nối việc phân rã vấn đề, lập luận logic, thiết kế thuật toán, chọn cấu trúc dữ liệu và kiểm chứng chương trình. Nó cũng xuất hiện khi bảo vệ trạng thái của cơ sở dữ liệu, lập trình nhiều luồng và thiết kế các dịch vụ mạng.

Một **bất biến (invariant)** là một tính chất được yêu cầu tiếp tục đúng qua những phép biến đổi trạng thái được phép, tại **các thời điểm hoặc ranh giới đã xác định**. Bất biến không có nghĩa mọi biến đều giữ nguyên giá trị: biến đếm có thể tăng, danh sách có thể được sửa và bản ghi có thể chuyển trạng thái, nhưng một quan hệ giữa các giá trị vẫn được duy trì.

Ví dụ:

| Trạng thái có thể thay đổi | Điều phải tiếp tục đúng |
| --- | --- |
| Số phần tử đã duyệt tăng dần | Tổng tích lũy bằng tổng các phần tử đã duyệt |
| Hai ranh giới tìm kiếm tiến gần nhau | Mọi vị trí còn có thể chứa đáp án nằm trong khoảng đang xét |
| Ngăn xếp được thêm hoặc lấy phần tử | Kích thước công bố khớp số phần tử thực có |
| Kho hàng bị trừ khi có đơn | Tồn kho không âm, với điều kiện dữ liệu và thao tác được kiểm soát đúng |
| Giao dịch chuyển tiền thay đổi hai số dư | Tổng tiền trong phạm vi giao dịch không đổi nếu không có phí hay nguồn tiền khác |

Điều quan trọng là nêu rõ **phạm vi, giả định và thời điểm kiểm tra**. Một quan hệ có thể đúng ở đầu và cuối một giao dịch nhưng tạm thời chưa đúng giữa hai câu lệnh nội bộ. Nếu nhiều tác vụ có thể quan sát trạng thái giữa chừng, việc bảo toàn bất biến cần thêm cơ chế đồng bộ hoặc giao dịch.

## 2. Ba loại câu hỏi: trước, trong và sau

Để lý giải một đoạn chương trình, hãy phân biệt ba nhóm phát biểu.

**Điều kiện trước (precondition)** mô tả những gì phải đúng **trước khi** thực hiện thao tác. Ví dụ: danh sách đã được sắp xếp tăng không giảm nếu muốn dùng tìm kiếm nhị phân.

**Bất biến (invariant)** mô tả những gì phải giữ đúng ở những ranh giới lặp lại hoặc qua các chuyển trạng thái hợp lệ. Ví dụ: tất cả phần tử bên trái ranh giới **lo** đã được chứng minh nhỏ hơn giá trị cần tìm.

**Điều kiện sau (postcondition)** mô tả những gì phải đúng **sau khi** thao tác kết thúc thành công. Ví dụ: hàm tìm kiếm trả về vị trí xuất hiện đầu tiên của giá trị cần tìm, hoặc trả về dấu hiệu không tìm thấy.

Một cách hình dung:

~~~text
          Điều kiện trước P
                  |
            Khởi tạo trạng thái
                  |
           +--------------+
           | Bất biến I   | <-----+
           | đang đúng    |       |
           +--------------+       |
                  |                |
           Kiểm tra điều kiện B    |
             /          \          |
         B đúng       B sai        |
            |            |         |
         Thực hiện     I và không B|
         một bước         |         |
            |         Suy ra Q     |
            +-- duy trì I ---------+
~~~

Trong lập luận về vòng lặp, bất biến thường phải đúng trước lần kiểm tra điều kiện đầu tiên và sau khi hoàn tất **mỗi lần thực hiện thân vòng lặp**. Nó không nhất thiết đúng sau *từng câu lệnh riêng lẻ bên trong thân vòng lặp*. Nếu cần điều kiện đúng ở từng bước trung gian, phải chọn phát biểu phù hợp hoặc tổ chức thao tác thành những bước nguyên tử.

### Cách viết hợp đồng theo logic

Ký pháp Hoare viết:

\[
\{P\}\ C\ \{Q\}
\]

Trong đó:

- **P** là điều kiện trước.
- **C** là đoạn chương trình hoặc thao tác.
- **Q** là điều kiện sau.

Phát biểu này thường được hiểu theo nghĩa **đúng đắn từng phần (partial correctness)**: nếu **P** đúng lúc bắt đầu và **C** kết thúc bình thường, thì **Q** phải đúng. Chỉ riêng phát biểu này **chưa bảo đảm chương trình sẽ kết thúc**. Để chứng minh đúng đắn toàn phần, cần chứng minh thêm tính kết thúc và xác định cách xử lý các đường lỗi hay ngoại lệ nếu chúng nằm trong hợp đồng.

Ví dụ với phép tăng biến nguyên:

\[
\{x \ge 0\}\quad x := x+1\quad\{x > 0\}
\]

Trong mô hình số nguyên toán học, phát biểu đúng. Nếu sử dụng kiểu số nguyên có giới hạn và phép cộng có thể tràn số, ta phải bổ sung giả định hoặc chỉ rõ quy tắc tràn số của ngôn ngữ. **Một lập luận đúng về mặt toán học chỉ áp dụng cho chương trình thực khi mô hình toán học khớp với cách chương trình thực thi.**

## 3. Bốn bước chứng minh một bất biến vòng lặp

Với vòng lặp dạng:

~~~text
khởi tạo
while điều_kiện:
    một_bước_cập_nhật
kết_thúc
~~~

Hãy tìm phát biểu **I** đủ mạnh để chứng minh kết quả mong muốn và kiểm tra bốn câu hỏi:

1. **Khởi tạo (initialization):** Vì sao **I** đúng ngay trước lần kiểm tra điều kiện đầu tiên?
2. **Duy trì (maintenance):** Nếu **I** đúng khi bắt đầu một vòng và điều kiện lặp còn đúng, vì sao thực hiện xong thân vòng sẽ khiến **I** vẫn đúng?
3. **Kết thúc và suy ra kết quả (termination/postcondition):** Khi điều kiện lặp sai, **I** kết hợp với thông tin “vòng lặp đã dừng” có đủ suy ra điều kiện sau **Q** không?
4. **Chắc chắn dừng (progress):** Có đại lượng nào không âm, giảm nghiêm ngặt sau mỗi vòng và không thể giảm mãi hay không? Hoặc có lập luận khác bảo đảm số vòng hữu hạn?

Ba bước đầu là trọng tâm của **bảo toàn tính đúng**; bước thứ tư bảo đảm **không mắc kẹt mãi**. Một vòng lặp có thể giữ bất biến hoàn hảo nhưng vẫn chạy vô hạn.

Quy tắc vòng lặp trong logic Hoare, ở mức khái niệm, là:

\[
\frac{\{I \land B\}\ C\ \{I\}}
{\{I\}\ \mathrm{while}\ B\ \mathrm{do}\ C\ \{I\land\neg B\}}
\]

Đọc bằng lời: nếu từ trạng thái thỏa **I** và điều kiện lặp **B**, thân vòng **C** luôn bảo toàn **I**, thì khi vòng lặp kết thúc, ta có **I** và **B** sai. Kết hợp phát biểu đó với tiền điều kiện, hậu điều kiện và chứng minh dừng để đánh giá toàn bộ thuật toán.

## 4. Ví dụ nền tảng: tính tổng một danh sách

Xét hàm Python sau:

~~~python
def tong_day(a: list[int]) -> int:
    i = 0
    tong = 0

    while i < len(a):
        tong += a[i]
        i += 1

    return tong
~~~

**Đặc tả:**

- Đầu vào: danh sách hữu hạn **a** gồm các số nguyên.
- Đầu ra: tổng của tất cả phần tử trong **a**, bằng 0 nếu danh sách rỗng.
- Mô hình: dùng số nguyên Python; các phép cộng có ngữ nghĩa số nguyên chính xác, giả sử không có thay đổi đồng thời lên danh sách trong khi tính.

### 4.1. Đặt bất biến

Gọi **n = len(a)**. Ở đầu mỗi lần kiểm tra điều kiện vòng lặp, yêu cầu:

\[
I:\quad 0 \le i \le n
\quad\land\quad
\text{tong}=\sum_{k=0}^{i-1} a[k]
\]

Quy ước tổng trên tập chỉ số rỗng bằng 0. Bất biến có **hai phần**: giới hạn của chỉ số và quan hệ giữa tổng với đoạn đã xử lý. Nếu chỉ nói “**tong** là một số nguyên” thì quá yếu để chứng minh kết quả.

### 4.2. Kiểm tra bốn bước

**Khởi tạo:** khi **i = 0**, chưa xử lý phần tử nào và **tong = 0**, nên đúng bằng tổng rỗng. Đồng thời **0 ≤ i ≤ n**.

**Duy trì:** giả sử bất biến đúng và **i < n**. Trước cập nhật, **tong** là tổng của các phần tử ở vị trí từ 0 đến **i − 1**. Lệnh cộng thêm **a[i]** tạo tổng của **i + 1** phần tử đầu. Sau khi tăng **i** lên 1, quan hệ trong bất biến vẫn đúng theo chỉ số mới. Giới hạn **i ≤ n** cũng được giữ vì giá trị cũ nhỏ hơn **n**.

**Khi dừng:** điều kiện **i < n** sai, nhưng bất biến vẫn cho **i ≤ n**. Suy ra **i = n**, và:

\[
\text{tong}=\sum_{k=0}^{n-1} a[k]
\]

Đây chính là điều kiện sau.

**Chắc chắn dừng:** đặt đại lượng **V = n − i**. Khi vòng lặp còn chạy, **V** là một số nguyên dương. Mỗi vòng, **i** tăng đúng 1 nên **V** giảm đúng 1; nó không thể giảm mãi trong các số nguyên không âm. Vòng lặp vì thế kết thúc sau tối đa **n** lần thực hiện thân vòng.

### 4.3. Theo dõi trạng thái cụ thể

Với **a = [4, -1, 7]**:

| Thời điểm tại đầu vòng | i | tong | Đoạn đã xử lý | Kiểm tra bất biến |
| --- | ---: | ---: | --- | --- |
| Ban đầu | 0 | 0 | [] | Tổng rỗng bằng 0 |
| Sau vòng 1 | 1 | 4 | [4] | Tổng bằng 4 |
| Sau vòng 2 | 2 | 3 | [4, -1] | Tổng bằng 3 |
| Sau vòng 3 | 3 | 10 | [4, -1, 7] | Tổng bằng 10 |

Khi **i = 3**, điều kiện **i < 3** sai và hàm trả về **10**. Bảng là một ví dụ giúp hiểu cơ chế; **chứng minh bốn bước mới giải thích được vì sao mọi danh sách thỏa giả định đều đúng**.

### 4.4. Thử nghiệm bằng assertion

Có thể thêm một phép kiểm tra trong phiên bản học tập:

~~~python
def tong_day_co_kiem_tra(a: list[int]) -> int:
    i, tong = 0, 0
    while i < len(a):
        assert 0 <= i <= len(a)
        assert tong == sum(a[:i])
        tong += a[i]
        i += 1

    assert i == len(a)
    assert tong == sum(a)
    return tong
~~~

Các assertion giúp **phát hiện vi phạm trong những lần chạy cụ thể**, nhưng không thay thế chứng minh với mọi đầu vào. Việc tính lại tổng trong mỗi vòng còn tạo thêm chi phí; không nên coi phiên bản này là phương án tối ưu cho sản phẩm.

## 5. Ví dụ quan trọng: bất biến của tìm kiếm nhị phân

Tìm kiếm nhị phân cho thấy tư duy bất biến giúp xử lý chính xác **ranh giới** và tránh lỗi lệch một đơn vị.

Giả sử danh sách **a** đã sắp xếp theo thứ tự **không giảm**. Ta muốn tìm **vị trí đầu tiên có giá trị lớn hơn hoặc bằng x**. Nếu mọi phần tử nhỏ hơn **x**, kết quả là **n = len(a)**; kết quả này thường gọi là **lower bound**.

~~~python
def lower_bound(a: list[int], x: int) -> int:
    lo = 0
    hi = len(a)

    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo
~~~

### 5.1. Bất biến về hai vùng đã loại trừ

Dùng khoảng tìm kiếm nửa mở **[lo, hi)**. Ở đầu mỗi vòng, giữ:

\[
0 \le lo \le hi \le n
\]

\[
\forall k<lo:\ a[k]<x
\]

\[
\forall k\ge hi,\ k<n:\ a[k]\ge x
\]

Nghĩa là:

- Mọi phần tử **bên trái lo** chắc chắn nhỏ hơn **x**.
- Mọi phần tử **từ hi đến cuối** chắc chắn lớn hơn hoặc bằng **x**.
- Khoảng **[lo, hi)** là vùng chưa được phân loại.

Đây là một bất biến về **sự phân hoạch**: ta đã chứng minh đặc tính của hai vùng, còn vùng giữa thu hẹp qua từng bước. Việc danh sách có thứ tự không giảm là **điều kiện trước**, giúp suy ra tính chất cả một vùng từ việc kiểm tra phần tử tại **mid**.

### 5.2. Chứng minh mỗi nhánh cập nhật

**Khởi tạo:** **lo = 0**, **hi = n**. Hai vùng bên ngoài đều rỗng nên các mệnh đề “mọi phần tử trong vùng…” đúng một cách hiển nhiên. Giới hạn cũng đúng.

**Nhánh a[mid] < x:** do danh sách không giảm, tất cả phần tử từ **lo** đến **mid** đều nhỏ hơn **x**. Vì vùng trước **lo** cũng đã nhỏ hơn **x**, ta có thể chuyển **lo = mid + 1** mà không loại mất vị trí hợp lệ. Vùng từ **hi** trở đi không thay đổi.

**Nhánh a[mid] ≥ x:** do danh sách không giảm, mọi phần tử từ **mid** đến **hi − 1** đều lớn hơn hoặc bằng **x**. Kết hợp với vùng từ **hi** trở đi, ta có thể chuyển **hi = mid** mà không loại mất vị trí nhỏ hơn **x** nào chưa được phân loại.

**Kết thúc:** khi **lo = hi**, khoảng chưa phân loại rỗng. Mọi phần tử trước **lo** nhỏ hơn **x**, mọi phần tử từ **lo** trở đi lớn hơn hoặc bằng **x**. Vậy **lo** chính là vị trí đầu tiên thỏa điều kiện, hoặc bằng **n** nếu không có phần tử nào thỏa.

**Tính dừng:** với **lo < hi**, chỉ số **mid** thỏa **lo ≤ mid < hi**. Cả hai nhánh đều làm độ dài **hi − lo** giảm ít nhất 1. Độ dài là số nguyên không âm nên vòng lặp kết thúc; thời gian tìm kiếm là **O(log n)** với mô hình truy cập chỉ số mảng hiệu quả.

### 5.3. Đi từng bước với dữ liệu có phần tử trùng

Với **a = [1, 3, 3, 3, 8, 10]**, tìm **x = 3**:

| Bước | lo | hi | mid | a[mid] | Quyết định |
| --- | ---: | ---: | ---: | ---: | --- |
| 1 | 0 | 6 | 3 | 3 | hi = 3 |
| 2 | 0 | 3 | 1 | 3 | hi = 1 |
| 3 | 0 | 1 | 0 | 1 | lo = 1 |
| Kết thúc | 1 | 1 | — | — | Trả về 1 |

Vị trí **1** là nơi giá trị 3 xuất hiện lần đầu. Hàm không nhất thiết trả về một phần tử bất kỳ bằng **x**: bất biến đã xác định rõ ý nghĩa của kết quả.

Nếu cần một hàm tìm phần tử bằng **x**, có thể dùng kết quả **p = lower_bound(a, x)** rồi kiểm tra **p < n** và **a[p] == x**. Nếu đúng, trả về **p**; ngược lại trả về **-1**. Điều kiện **p < n** phải được kiểm tra trước khi đọc **a[p]** để tránh truy cập vượt giới hạn.

### 5.4. Một lỗi rất điển hình

Nếu ở nhánh **a[mid] ≥ x** lại cập nhật **hi = mid − 1** trong thuật toán dùng khoảng **[lo, hi)**, ta có thể loại bỏ chính vị trí **mid** vốn là đáp án đầu tiên. Cách sửa không phải “thử thay các dấu đến khi ví dụ chạy đúng”, mà là **quay lại phát biểu bất biến**: phải giữ tất cả vị trí chưa được loại trừ một cách hợp lệ trong khoảng đang xét.

Vì vậy, trước khi viết tìm kiếm nhị phân, hãy quyết định rõ dùng **[lo, hi)** hay **[lo, hi]**, kết quả muốn tìm là gì và mỗi nhánh có quyền loại trừ vùng nào.

## 6. Ví dụ toán học: thuật toán Euclid tìm ước chung lớn nhất

Bất biến không nhất thiết chỉ mô tả một chỉ số hay một vùng dữ liệu. Nó có thể là một **đại lượng toán học được bảo toàn**.

Với hai số nguyên không âm **a**, **b**, không đồng thời bằng 0, thuật toán Euclid:

~~~python
def ucln(a: int, b: int) -> int:
    assert a >= 0 and b >= 0 and (a != 0 or b != 0)

    while b != 0:
        a, b = b, a % b

    return a
~~~

Gọi **a₀**, **b₀** là các giá trị đầu vào. Bất biến là:

\[
\gcd(a,b)=\gcd(a_0,b_0)
\]

Đi kèm điều kiện **a ≥ 0**, **b ≥ 0**.

Lý do phép biến đổi giữ bất biến là đẳng thức:

\[
\gcd(a,b)=\gcd(b,a\bmod b)\quad\text{khi }b>0
\]

Mỗi ước chung của **a** và **b** cũng chia hết phần dư **a mod b**, và chiều ngược lại cũng đúng. Do đó tập ước chung lớn nhất không đổi.

Khi kết thúc, **b = 0**; theo quy ước với **a > 0**, **gcd(a, 0) = a**. Kết hợp với bất biến suy ra giá trị trả về là **gcd(a₀, b₀)**. Nếu ban đầu **a = 0, b > 0**, thuật toán vẫn xử lý đúng và kết thúc với **a = b₀**.

**Lập luận dừng:** khi **b > 0**, số dư mới luôn thỏa **0 ≤ a mod b < b**. Vì vậy thành phần **b** giảm nghiêm ngặt qua mỗi vòng mà vẫn không âm. Đây là **hàm biến thiên để chứng minh dừng (ranking function/loop variant)**, khác với bất biến: đại lượng chứng minh dừng cần **thay đổi theo hướng tiến tới kết thúc**.

## 7. Bất biến của cấu trúc dữ liệu

Trong một cấu trúc dữ liệu, bất biến giúp bảo đảm các phương thức thao tác không làm hỏng cách biểu diễn nội bộ.

Giả sử xây dựng một **ngăn xếp (stack)** có hai thuộc tính:

- **items**: danh sách chứa các phần tử theo thứ tự đưa vào.
- **size**: số phần tử mà cấu trúc công bố.

Bất biến biểu diễn có thể là:

\[
\text{size}=\operatorname{len}(\text{items})
\quad\land\quad \text{size}\ge0
\]

~~~python
class Stack:
    def __init__(self):
        self._items = []
        self._size = 0

    def push(self, value):
        self._items.append(value)
        self._size += 1

    def pop(self):
        if self._size == 0:
            raise IndexError("stack rong")
        value = self._items.pop()
        self._size -= 1
        return value

    def __len__(self):
        return self._size
~~~

Phân tích:

1. **Khởi tạo:** danh sách rỗng, kích thước bằng 0 nên bất biến đúng.
2. **push:** danh sách dài thêm 1 và **size** tăng 1, bất biến được khôi phục sau khi phương thức hoàn tất.
3. **pop:** điều kiện trước là ngăn xếp không rỗng. Danh sách ngắn đi 1 và **size** giảm 1; bất biến vẫn đúng sau khi phương thức trả về bình thường.
4. **Quan sát từ bên ngoài:** nếu chỉ tương tác qua các phương thức và không sửa trực tiếp thuộc tính nội bộ, người dùng có thể dựa vào bất biến sau mỗi lời gọi thành công.

Ví dụ này còn minh họa một **ranh giới bất biến**. Ngay sau lệnh thêm phần tử nhưng trước khi tăng **size**, quan hệ **size = len(items)** tạm thời chưa đúng. Với đối tượng chỉ được dùng tuần tự, điều này có thể chấp nhận nếu không có mã bên ngoài quan sát trạng thái giữa chừng và không có lỗi khiến hàm dừng ở đó. Nếu các thao tác có thể bị ngắt, ném ngoại lệ hoặc truy cập đồng thời, cần xem lại thiết kế.

Trong Python, các thuộc tính có dấu gạch dưới đầu tên chỉ biểu thị quy ước dùng nội bộ, **không phải cơ chế kiểm soát truy cập tuyệt đối**. Đây là ví dụ giáo dục; nếu cần dùng đồng thời, phải xác định cơ chế đồng bộ và hợp đồng lỗi cụ thể.

Các cấu trúc khác cũng có bất biến riêng:

| Cấu trúc dữ liệu | Bất biến thường gặp | Nếu bị phá vỡ |
| --- | --- | --- |
| Cây tìm kiếm nhị phân | Khóa ở cây con trái nhỏ hơn nút và khóa ở cây con phải lớn hơn nút, theo quy tắc xử lý trùng đã chọn | Tìm kiếm có thể bỏ qua khóa cần tìm |
| Min-heap | Khóa ở mỗi nút cha không lớn hơn khóa các nút con | Lấy phần tử ở gốc không còn bảo đảm nhỏ nhất |
| Hàng đợi vòng | Các chỉ số đầu/cuối nằm trong giới hạn vùng lưu trữ và quy ước đếm phần tử nhất quán | Ghi đè dữ liệu, đọc vị trí rỗng |
| Bảng băm | Mỗi khóa có thể được tìm lại theo quy tắc băm, va chạm và so sánh khóa | Có phần tử tồn tại nhưng truy vấn không tìm thấy |
| Đồ thị | Các cạnh và đỉnh tuân thủ mô hình lựa chọn, ví dụ hai chiều thì quan hệ kề đối xứng | Thuật toán có thể duyệt thiếu hoặc đếm sai cạnh |

**Lưu ý:** từng cấu trúc có nhiều biến thể. Chẳng hạn, cây tìm kiếm có thể cho phép khóa trùng theo một quy ước nhất quán. Bất biến phải khớp **đúng biến thể được triển khai**.

## 8. Bất biến của thuật toán sắp xếp

Một dạng bất biến hữu ích là “**một phần công việc đã đúng**”.

Với insertion sort, sau khi hoàn tất bước xử lý vị trí **i − 1**, đoạn đầu **a[0:i]** phải được sắp xếp không giảm và chứa đúng các phần tử ban đầu thuộc đoạn ấy, chỉ có thứ tự thay đổi.

~~~python
def insertion_sort(a: list[int]) -> None:
    for i in range(1, len(a)):
        key = a[i]
        j = i - 1

        while j >= 0 and a[j] > key:
            a[j + 1] = a[j]
            j -= 1

        a[j + 1] = key
~~~

**Bất biến vòng ngoài:** trước khi xử lý **a[i]**, đoạn **a[0:i]** đã được sắp xếp và là một hoán vị của đoạn đầu tương ứng lúc bắt đầu.

- Khởi tạo: với **i = 1**, đoạn một phần tử luôn được sắp xếp.
- Duy trì: lấy **key**, dời các phần tử lớn hơn sang phải rồi chèn **key** vào đúng vị trí. Đoạn có **i + 1** phần tử trở nên có thứ tự mà không thêm hoặc mất giá trị.
- Kết thúc: khi đã xử lý đến cuối danh sách, toàn bộ danh sách được sắp xếp.

Ở vòng trong, có thể dùng một bất biến tinh hơn: các phần tử đã dịch sang phải đều lớn hơn **key**, giữ nguyên thứ tự tương đối; chúng tạo khoảng trống để chèn **key**. Các phép gán trung gian có thể tạo ra bản sao của phần tử hoặc tạm thời làm mất **key** khỏi mảng; **key** đang được giữ trong biến riêng. Vì vậy bất biến “toàn mảng là một hoán vị tại mọi câu lệnh” không đúng theo nghĩa quan sát chỉ riêng mảng ở mọi thời điểm. Phát biểu đúng phải xét cả biến **key** và ranh giới kiểm tra.

Ví dụ này cho thấy: **bất biến đủ mạnh** cần mô tả cả đặc tính đã hoàn thành và thông tin cần thiết để khôi phục kết quả sau các bước trung gian.

## 9. Khi có nhiều bước cập nhật: giao dịch và tính nguyên tử

Bất biến không chỉ dành cho các vòng lặp. Trong một hệ thống quản lý số dư, giả sử chuyển số tiền **t > 0** từ tài khoản **A** sang tài khoản **B**, không thu phí và không tạo hoặc hủy tiền. Điều kiện trước có thể là:

\[
A\ge t,\quad B\ge0,\quad t>0
\]

Điều kiện sau mong muốn là:

\[
A'=A-t,\qquad B'=B+t
\]

và bất biến bảo toàn tổng:

\[
A'+B'=A+B
\]

Một triển khai ngây thơ:

~~~text
1. Trừ t khỏi A
2. Cộng t vào B
~~~

Nếu hệ thống dừng sau bước 1, tổng số dư được ghi nhận chỉ còn **A + B − t**. Nếu một tác vụ khác đọc dữ liệu giữa hai bước, nó có thể thấy trạng thái trung gian. Điều kiện “bảo toàn tổng” **không đúng sau từng thao tác ghi riêng lẻ**, mặc dù đúng sau khi cả hai bước hoàn tất.

Để bảo vệ bất biến ở ranh giới **giao dịch đã hoàn tất (committed transaction)**, cần đặt các cập nhật liên quan trong một giao dịch có tính nguyên tử và xử lý lỗi bằng rollback khi thích hợp. Đồng thời cần thiết kế kiểm tra số dư, khóa/điều kiện cập nhật và mức cô lập phù hợp để các giao dịch đồng thời không cùng chi tiêu một số tiền.

Không nên hiểu rằng cứ dùng một câu lệnh **COMMIT** là mọi lỗi nghiệp vụ tự được ngăn chặn. Giao dịch cần ràng buộc dữ liệu, điều kiện hợp lệ và cách xử lý cạnh tranh đúng với hệ quản trị cơ sở dữ liệu đang sử dụng.

### Ví dụ tồn kho dưới tải đồng thời

Giả sử tồn kho **stock ≥ 0** là bất biến. Hai yêu cầu mua hàng cùng đọc **stock = 1** rồi đều xác nhận “còn hàng” và cùng trừ 1 có thể dẫn đến kết quả không hợp lệ nếu kiểm tra và cập nhật được tách rời mà thiếu đồng bộ.

Một hướng triển khai trong cơ sở dữ liệu quan hệ là **cập nhật có điều kiện trong một lệnh nguyên tử**:

~~~sql
UPDATE products
SET stock = stock - :quantity
WHERE id = :id
  AND stock >= :quantity;
~~~

Ứng dụng phải bảo đảm **quantity** là số nguyên dương hợp lệ, sau đó kiểm tra **số hàng thực sự được cập nhật**. Nếu cập nhật 0 hàng thì đơn không được coi là đã trừ tồn kho thành công. Khả năng duy trì bất biến phụ thuộc vào ngữ nghĩa nguyên tử của lệnh cập nhật, cơ chế tranh chấp, ràng buộc dữ liệu và các đường ghi khác của hệ thống. Có thể thêm ràng buộc **CHECK (stock >= 0)** để bảo vệ dữ liệu ở tầng CSDL.

Trong hệ thống có nhiều dịch vụ hoặc nhiều cơ sở dữ liệu, một giao dịch cục bộ thường không bao trùm mọi thành phần. Khi đó cần định nghĩa bất biến ở mức nào phải đúng ngay, điều kiện nào có thể đạt được sau khi xử lý bù, và cách theo dõi trạng thái tạm thời.

## 10. Bất biến trong máy trạng thái và ứng dụng mạng

Nhiều chương trình thực tế được hiểu rõ hơn qua **máy trạng thái (state machine)**, tức tập trạng thái được phép và các chuyển tiếp giữa chúng.

Ví dụ một đơn hàng có các trạng thái:

~~~text
CREATED --thanh toán hợp lệ--> PAID
   |                           |
   +----hủy hợp lệ----------> CANCELLED
                              
PAID --bắt đầu xử lý--> PROCESSING
PROCESSING --giao thành công--> COMPLETED
~~~

Đây là sơ đồ rút gọn; trong hệ thống thực phải xác định rõ các trường hợp hủy, hoàn tiền, giao thất bại và thử lại. Một bất biến nghiệp vụ có thể là:

> Nếu trạng thái là COMPLETED thì đơn phải có bằng chứng thanh toán hợp lệ và xác nhận giao thành công.

Có thể biểu diễn:

\[
status=COMPLETED \implies paidAt\ne null\ \land\ deliveredAt\ne null
\]

Để duy trì bất biến, **mọi** thao tác có thể tạo trạng thái **COMPLETED** đều phải kiểm tra hoặc bảo đảm hai điều kiện đi kèm. Việc chỉ kiểm tra ở giao diện người dùng là không đủ nếu còn API, tác vụ nền hay công cụ quản trị có quyền cập nhật trực tiếp.

Trong mạng phân tán, các thông điệp có thể trễ, bị gửi lại hoặc đến không theo thứ tự mong đợi. Tư duy bất biến giúp thiết kế thao tác **idempotent** (lặp lại cùng một yêu cầu không tạo thêm tác dụng nghiệp vụ ngoài tác dụng lần đầu theo hợp đồng), ví dụ ghi nhận mã giao dịch duy nhất để tránh trừ tiền hai lần. Nhưng tính idempotent phải được thiết kế qua dữ liệu bền vững và điều kiện cạnh tranh; chỉ ghi chú “nếu đã xử lý thì bỏ qua” trong mã không đủ bảo vệ trước hai yêu cầu tới cùng lúc.

### Bất biến an toàn và yêu cầu tiến triển

Phân biệt hai kiểu đặc tính:

| Kiểu | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Safety (an toàn)** | Điều xấu có bao giờ xảy ra không? | Không ghi nhận số lượng tồn kho âm |
| **Liveness (tiến triển)** | Điều tốt có cuối cùng xảy ra không, với các giả định phù hợp? | Một yêu cầu hợp lệ cuối cùng nhận được kết quả hoặc phản hồi lỗi |

Bất biến thường dùng để chứng minh **safety**. Để chứng minh **liveness**, cần lập luận về tiến triển, lịch thực thi, điều kiện mạng và khả năng hệ thống phục hồi. Một dịch vụ giữ dữ liệu luôn hợp lệ nhưng không trả lời bất kỳ yêu cầu nào có thể thỏa nhiều bất biến an toàn mà vẫn không đạt mục tiêu vận hành.

## 11. Mô hình hóa trạng thái trước khi viết mã

Muốn tìm bất biến đúng, trước hết cần xác định **trạng thái** và **phép biến đổi**. Một khuôn mẫu hữu ích:

~~~text
Trạng thái S:
    những biến và dữ liệu quyết định bước xử lý tiếp theo

Điều kiện trước P(S):
    giả định của đầu vào và môi trường

Phép chuyển T(S):
    cách mỗi bước cập nhật trạng thái

Bất biến I(S):
    thuộc tính cần đúng ở các ranh giới xác định

Điều kiện sau Q(S):
    thuộc tính cần đúng khi hoàn tất

Đại lượng tiến triển V(S):
    giá trị hỗ trợ chứng minh quá trình kết thúc
~~~

Để chuyển từ yêu cầu tiếng Việt sang phát biểu logic, hãy làm theo trình tự:

1. **Chọn đơn vị bước:** một lần lặp, một lời gọi phương thức, một câu lệnh giao dịch hay một chuyển trạng thái nghiệp vụ?
2. **Viết điều kiện trước:** đầu vào được phép là gì? Có cần sắp xếp, không rỗng, số không âm, quyền truy cập hay sự độc quyền sửa dữ liệu không?
3. **Viết kết quả mong muốn:** sau khi hoàn tất cần trả về giá trị nào, thay đổi phần nào, bảo toàn phần nào?
4. **Nhận diện thông tin đã biết ở một bước bất kỳ:** đã xử lý bao nhiêu phần tử, vùng nào đã được phân loại, phần nào đã được sắp xếp hoặc đại lượng nào được bảo toàn?
5. **Đề xuất bất biến:** phát biểu tính chất đó bằng lời rõ ràng, rồi viết thành quan hệ toán học nếu có ích.
6. **Thử ba phép kiểm tra:** đúng ban đầu, đúng sau mọi nhánh cập nhật, đủ suy ra kết quả khi kết thúc?
7. **Chứng minh tiến triển và xét lỗi:** có thể chạy mãi không? Nếu bước thất bại hoặc bị ngắt, ranh giới nào vẫn cần giữ bất biến?
8. **Dùng ví dụ phản chứng:** tìm đầu vào hoặc trạng thái khiến phát biểu sai; sửa phát biểu hoặc thuật toán cho phù hợp.

### Sáu dạng bất biến thường gặp

| Dạng bất biến | Câu hỏi dẫn đường | Ví dụ |
| --- | --- | --- |
| **Tích lũy** | Kết quả hiện tại đã tính chính xác trên phần nào? | Tổng của tiền tố đã xử lý |
| **Phân hoạch** | Phần nào chắc chắn thỏa hoặc không thỏa điều kiện? | Các vùng bên trái/phải trong tìm kiếm nhị phân |
| **Bảo toàn** | Đại lượng nào không đổi khi chuyển trạng thái? | Ước chung lớn nhất trong thuật toán Euclid |
| **Thứ tự** | Cấu trúc nào luôn có quan hệ sắp xếp? | Tính chất heap hoặc tiền tố có thứ tự |
| **Giới hạn** | Chỉ số, kích thước, số lượng phải nằm trong miền nào? | 0 ≤ i ≤ n, tồn kho không âm |
| **Quan hệ giữa dữ liệu** | Những trường dữ liệu phải nhất quán ra sao? | size = len(items), đơn COMPLETED có thời điểm giao |

Trong một chứng minh hữu ích, các dạng này thường phải **kết hợp**. Ví dụ tìm kiếm nhị phân vừa cần giới hạn chỉ số, vừa cần phân hoạch và điều kiện đầu vào có thứ tự.

## 12. Bất biến mạnh, bất biến yếu và bất biến sai

Không phải phát biểu nào có vẻ đúng cũng đủ sức chứng minh chương trình.

**Bất biến quá yếu:** “**tong ≥ 0**” không thể giúp chứng minh tổng chính xác; thậm chí còn sai nếu danh sách chứa số âm. “**i ≤ n**” tuy hữu ích nhưng không nói biến **tong** đã tính được gì.

**Bất biến quá mạnh hoặc sai:** “**tong** luôn bằng tổng cả danh sách” sai trong các vòng lặp đầu, trừ vài dữ liệu đặc biệt. Một phát biểu hữu ích phải đúng ngay từ đầu và được bảo toàn.

**Điều kiện sau bị dùng nhầm làm bất biến:** “sau vòng lặp, toàn bộ mảng đã sắp xếp” là điều kiện sau của sắp xếp, không phải bất biến đúng trước mọi vòng. Bất biến phù hợp hơn là “tiền tố đã xử lý được sắp xếp”.

**Bất biến chưa đủ tính quy nạp:** một tính chất có thể đúng ở vài trạng thái quan sát được nhưng không tự suy ra nó đúng sau mọi chuyển tiếp. Để là **bất biến quy nạp (inductive invariant)**, nó cần thỏa hai điều kiện: đúng ở trạng thái khởi tạo; nếu đúng trước một bước hợp lệ thì vẫn đúng sau bước đó. Có khi phải bổ sung quan hệ khác để biến một ý tưởng thành bất biến đủ mạnh cho chứng minh.

**Quên giả định:** tìm kiếm nhị phân phụ thuộc mảng được sắp xếp theo đúng quy tắc so sánh. Nếu một tác vụ khác sửa dữ liệu trong lúc tìm, hoặc trình so sánh không nhất quán, lập luận có thể không còn áp dụng.

**Không định rõ thời điểm kiểm tra:** bất biến của đối tượng có thể đúng sau các phương thức công khai nhưng sai trong vài câu lệnh nội bộ. Điều này có thể phù hợp trong chương trình tuần tự, nhưng là nguy cơ nếu có reentrancy, callback, ngoại lệ hoặc truy cập đồng thời.

## 13. Liên hệ với hiệu năng, hệ điều hành và tính đồng thời

Tư duy bất biến chủ yếu phục vụ **tính đúng**, nhưng cũng dẫn đến cách hiểu hiệu năng và tài nguyên:

- **Độ phức tạp thuật toán:** bất biến cho biết sau mỗi bước đã đạt tiến triển gì; đại lượng giảm hoặc tăng thường giúp đếm số vòng, từ đó thiết lập cận thời gian.
- **Bộ nhớ:** giới hạn chỉ số, kích thước hàng đợi và quan hệ giữa các vùng dữ liệu hỗ trợ tránh truy cập sai và chiếm dụng tài nguyên vượt quy định.
- **Đa luồng:** hai bước cập nhật riêng lẻ có thể bị xen kẽ với thao tác của luồng khác. Cần khóa, phép toán nguyên tử, cấu trúc dữ liệu concurrent hoặc cơ chế giao dịch để bảo toàn các bất biến cần quan sát.
- **Hệ điều hành:** các cấu trúc quản lý tiến trình, bộ nhớ và hệ thống tệp đều có quan hệ trạng thái cần bảo toàn; lỗi ở một chuyển trạng thái có thể làm hỏng tài nguyên hoặc cách ly.
- **Mạng:** yêu cầu bị gửi lại, timeout và việc nhận phản hồi muộn tạo thêm các chuyển trạng thái phải được thiết kế. Tính bất biến giúp phát hiện lỗi ghi nhận trùng hoặc chuyển sai trạng thái.
- **Cơ sở dữ liệu:** khóa chính, khóa ngoại, ràng buộc kiểm tra và giao dịch là những công cụ thực thi một phần các bất biến dữ liệu ở phạm vi phù hợp.

Lập trình tuần tự thường xem một bước cập nhật là một chuỗi lệnh được thực hiện theo thứ tự. Với lập trình đồng thời, cần bổ sung **mô hình xen kẽ**: một luồng có thể quan sát trạng thái trước hoặc sau những thao tác nào? Tính nguyên tử, quan hệ *happens-before*, các quy tắc truy cập bộ nhớ và cơ chế khóa quyết định có thể suy ra điều gì.

Ví dụ tăng một biến đếm dùng chung:

~~~text
Giá trị ban đầu: count = 0

Luồng A đọc count: 0
Luồng B đọc count: 0
Luồng A ghi count = 1
Luồng B ghi count = 1

Kết quả: count = 1, dù hai lần tăng đã được yêu cầu.
~~~

Bất biến “**count** bằng tổng số lần tăng đã hoàn tất” bị vi phạm nếu cả hai lần tăng được coi là hoàn tất nhưng một lần cập nhật bị mất. Cần phép tăng nguyên tử hoặc đồng bộ thích hợp. Trong vài ngôn ngữ, truy cập dữ liệu chia sẻ thiếu đồng bộ còn có thể dẫn tới hành vi không xác định theo mô hình bộ nhớ của ngôn ngữ; không nên mặc định mọi cách xen kẽ đều hợp lệ hoặc có thể dự đoán.

## 14. Kiểm thử hỗ trợ kiểm chứng bất biến thế nào?

**Chứng minh** và **kiểm thử** bổ sung cho nhau:

- Chứng minh cho thấy vì sao kết luận đúng với mọi đầu vào thỏa giả định trong một mô hình.
- Kiểm thử tìm những phản ví dụ khi cài đặt thực tế, giả định hoặc mô hình có lỗi.
- Kiểm tra lúc chạy giúp phát hiện sớm trạng thái sai, nhưng chỉ quan sát những đường thực thi đã xảy ra.

Một bộ kiểm thử có ý nghĩa nên xét:

| Nhóm trường hợp | Ví dụ | Điều có thể phát hiện |
| --- | --- | --- |
| Biên rỗng | Danh sách [] | Khởi tạo bất biến, tổng rỗng, phạm vi chỉ số |
| Một phần tử | [5] | Lỗi thiếu hoặc thừa một vòng |
| Giá trị đặc biệt | Số âm, số 0, giá trị lặp | Giả định sai về dấu hoặc tính duy nhất |
| Ở đầu/cuối miền | Phần tử cần tìm ở chỉ số 0 hoặc n − 1 | Lỗi cập nhật lo/hi |
| Không có kết quả | Tìm giá trị không xuất hiện | Hậu điều kiện khi thất bại |
| Dữ liệu lớn | Danh sách dài, nhiều mục trùng | Tiến triển, hiệu năng và giới hạn tài nguyên |
| Lỗi giữa chừng | Thiết bị/DB thất bại, mất kết nối | Khôi phục và bảo toàn bất biến ở ranh giới lỗi |
| Đồng thời | Hai yêu cầu cập nhật cùng bản ghi | Bất biến bị phá do tranh chấp |

### Kiểm thử thuộc tính

Thay vì chỉ so một vài đầu ra cố định, có thể kiểm tra **thuộc tính chung**. Ví dụ:

~~~python
def kiem_tra_lower_bound(a: list[int], x: int) -> None:
    assert a == sorted(a)
    p = lower_bound(a, x)
    assert 0 <= p <= len(a)
    assert all(v < x for v in a[:p])
    assert all(v >= x for v in a[p:])
~~~

Đây chính là **điều kiện sau** của thuật toán. Công cụ kiểm thử dựa trên thuộc tính có thể sinh nhiều danh sách đã sắp xếp và nhiều giá trị **x** để thử. Tuy nhiên, hàng nghìn đầu vào chạy thành công vẫn không có nghĩa chứng minh được mọi trường hợp.

Có thể áp dụng các phép thử **metamorphic** khi khó xác định trực tiếp kết quả: chẳng hạn, thêm một giá trị nhỏ hơn **x** vào đầu danh sách đã sắp xếp sẽ làm chỉ số lower bound tăng 1, nếu thêm phần tử vẫn giữ dữ liệu có thứ tự. Quan hệ giữa các đầu ra cũng giúp phát hiện sai lệch.

### Đặt assertion ở đâu?

Trong lúc phát triển, assertion phù hợp để kiểm tra điều kiện lập trình viên tin chắc phải đúng: giới hạn chỉ số, quan hệ kích thước, trạng thái chỉ có thể chuyển theo quy tắc. Với đầu vào không tin cậy từ bên ngoài, cần **kiểm tra và xử lý lỗi rõ ràng**, không dựa hoàn toàn vào assertion. Một số môi trường có thể tắt assertion khi tối ưu hóa hoặc chạy sản phẩm.

## 15. Bài tập vận dụng có hướng dẫn

### Bài 1. Đếm số phần tử chẵn

Viết hàm duyệt danh sách và trả về số phần tử chẵn. Hãy nêu điều kiện trước, bất biến, điều kiện sau và đại lượng chứng minh dừng.

~~~python
def dem_chan(a: list[int]) -> int:
    i, dem = 0, 0
    while i < len(a):
        if a[i] % 2 == 0:
            dem += 1
        i += 1
    return dem
~~~

**Gợi ý lời giải:** tại đầu mỗi vòng, **0 ≤ i ≤ n** và **dem** bằng số phần tử chẵn trong **a[0:i]**. Hai nhánh đều giữ quan hệ này: nếu phần tử đang xét chẵn thì số đếm tăng 1, nếu lẻ thì giữ nguyên; **i** luôn tăng 1. Khi **i = n**, kết quả chính xác. Đại lượng **n − i** giảm đến 0.

### Bài 2. Tìm giá trị lớn nhất

Hàm dưới đây được thiết kế cho danh sách **không rỗng**:

~~~python
def gia_tri_lon_nhat(a: list[int]) -> int:
    lon_nhat = a[0]
    i = 1
    while i < len(a):
        if a[i] > lon_nhat:
            lon_nhat = a[i]
        i += 1
    return lon_nhat
~~~

**Gợi ý lời giải:** bất biến tại đầu vòng là **1 ≤ i ≤ n** và **lon_nhat = max(a[0:i])**. Điều kiện trước **n ≥ 1** là bắt buộc vì hàm đọc **a[0]**. Khi dừng, **i = n** nên trả về giá trị lớn nhất của toàn bộ danh sách.

### Bài 3. Phát hiện lỗi trong vòng lặp

Xét biến thể sai của bài tính tổng:

~~~python
i = 0
tong = 0
while i < len(a):
    i += 1
    tong += a[i]
~~~

**Câu hỏi:** Bất biến ở ví dụ tính tổng bị phá tại đâu? Đầu vào nhỏ nhất nào khiến lỗi lộ rõ?

**Gợi ý lời giải:** tăng **i** trước khi đọc phần tử khiến **a[0]** bị bỏ qua; với danh sách một phần tử, truy cập **a[1]** vượt giới hạn. Lỗi không được sửa chỉ bằng cách thay dấu ở điều kiện vòng lặp: cần quyết định lại ranh giới “đã xử lý” và đảm bảo phép đọc đúng chỉ số cũ.

### Bài 4. Bất biến ở một ứng dụng bán hàng

Thiết kế quy tắc cho trạng thái “đơn hàng đã hoàn tất”. Đơn hàng có các trường **status**, **paidAt**, **deliveredAt** và **refundedAt**.

Hãy tự xác định:

1. Trạng thái nào được phép chuyển sang **COMPLETED**?
2. Điều kiện nào bắt buộc đúng trước khi chuyển?
3. Nếu hoàn tiền sau khi giao, bất biến “COMPLETED luôn là đã thanh toán và chưa hoàn tiền” có còn phù hợp không?
4. Nên thay đổi bất biến hay mô hình trạng thái như thế nào để phản ánh đúng nghiệp vụ?

**Gợi ý:** “Đã từng thanh toán” khác với “hiện không bị hoàn tiền”. Khi nghiệp vụ có hoàn tiền, cần phân biệt **lịch sử sự kiện** với **trạng thái hiện tại**. Tránh đưa một bất biến tưởng hợp lý nhưng không còn đúng sau các chuyển trạng thái mà nghiệp vụ cho phép.

### Bài 5. Đúng đắn và kết thúc là hai việc khác nhau

~~~python
while True:
    assert 0 <= dem
~~~

Vòng lặp có thể giữ phát biểu **dem ≥ 0** mãi mãi nếu **dem** không đổi. Nhưng nó không đạt mục tiêu tính toán có điểm kết thúc. Hãy giải thích vì sao **bảo toàn bất biến** chưa đủ, rồi đề xuất một đại lượng tiến triển cho vòng lặp đếm từ 0 đến **n**.

**Gợi ý:** với **dem** tăng mỗi vòng đến **n**, đại lượng **n − dem** giảm nghiêm ngặt và bị chặn dưới bởi 0. Phải đồng thời bảo đảm bước cập nhật thực sự xảy ra và điều kiện dừng phù hợp.

## 16. Checklist khi tự chứng minh một thuật toán

Trước khi tin một vòng lặp hoặc quy trình cập nhật trạng thái là đúng, hãy tự trả lời:

1. **Tôi đã nói rõ đầu vào hợp lệ, môi trường và ranh giới kiểm tra chưa?**
2. **Bất biến của tôi có đúng ở thời điểm khởi tạo không?**
3. **Tôi đã xem đủ mọi nhánh, kể cả nhánh lỗi, nhánh bỏ qua và cập nhật đặc biệt chưa?**
4. **Nếu bất biến đúng trước bước, tôi có giải thích được vì sao nó đúng sau bước không?**
5. **Khi dừng, bất biến kết hợp với điều kiện dừng có suy ra đúng kết quả yêu cầu không?**
6. **Tại sao quá trình không lặp mãi?**
7. **Lập luận có còn đúng khi dữ liệu rỗng, chỉ một phần tử, trùng lặp, âm hoặc ở biên không?**
8. **Có rủi ro từ tràn số, số thực, ngoại lệ, dữ liệu bị sửa đồng thời hoặc yêu cầu mạng đến lại không?**
9. **Nếu có nhiều thay đổi liên tiếp, khi nào người khác được phép quan sát trạng thái?**
10. **Tôi đã có phép kiểm thử đủ sức tìm phản ví dụ cho những giả định quan trọng chưa?**

Tư duy bất biến biến câu hỏi mơ hồ “chương trình này có vẻ đúng không?” thành các nghĩa vụ cụ thể: **đúng lúc bắt đầu, được bảo toàn qua mỗi bước hợp lệ, đủ để suy ra kết quả khi dừng và có lý do chắc chắn sẽ dừng**. Từ phép cộng trên một danh sách đến hệ thống giao dịch và dịch vụ nhiều luồng, cách lập luận này giúp biến thuật toán từ một chuỗi lệnh thành một quy trình có thể giải thích, kiểm chứng và bảo trì.

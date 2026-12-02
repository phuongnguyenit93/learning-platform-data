# Đại lượng giảm và cách lập luận rằng vòng lặp sẽ dừng

Một vòng lặp có thể tạo kết quả đúng ở mọi lần kiểm thử nhưng vẫn **không dừng** trên một đầu vào hợp lệ nào đó. Ví dụ, một thuật toán tìm kiếm có thể liên tục xét lại cùng một khoảng; một bộ đếm có thể tăng rồi quay về giá trị cũ; hoặc một chương trình chờ phản hồi mạng mãi mãi. Khi nghiên cứu **độ đúng chương trình**, ta phải trả lời hai câu hỏi riêng:

1. **Nếu chương trình kết thúc, kết quả có đúng không?**
2. **Chương trình có chắc chắn kết thúc với mọi đầu vào thuộc phạm vi đã cam kết không?**

Để trả lời câu hỏi thứ hai cho vòng lặp, một kỹ thuật trung tâm là tìm **đại lượng giảm** (*loop variant*, *ranking function*): một giá trị được tính từ trạng thái chương trình, nằm trong một tập không có chuỗi giảm vô hạn, và **giảm nghiêm ngặt mỗi khi vòng lặp thực hiện thêm một bước mà chưa kết thúc**.

Bài học này giải thích cách chọn và chứng minh đại lượng giảm, vì sao “giảm” đơn thuần chưa đủ, và cách áp dụng vào tìm kiếm nhị phân, thuật toán Euclid, duyệt mảng, vòng lặp lồng nhau, đồ thị và hệ thống thực tế.

## 1. Vòng lặp kết thúc nghĩa là gì?

Xét chương trình:

~~~python
def count_down(n: int) -> None:
    while n > 0:
        n -= 1
~~~

Với số nguyên không âm \(n\), vòng lặp thực hiện đúng \(n\) lần. Mỗi lần, biến `n` giảm 1; cuối cùng nó bằng 0 và điều kiện `n > 0` sai.

Tuy vậy, lập luận “`n` giảm nên dừng” cần được nói chính xác hơn. Nếu một giá trị giảm nhưng **không có giới hạn dưới phù hợp**, nó có thể giảm mãi:

~~~python
while True:
    n -= 1
~~~

Trong mô hình số nguyên không giới hạn, `n` giảm ở mọi bước nhưng vòng lặp vẫn không có điều kiện thoát. Cần chứng minh không chỉ sự giảm mà còn **không thể tồn tại vô hạn bước giảm** khi chương trình vẫn thực hiện vòng lặp.

### 1.1. Trạng thái và phép chuyển

Trạng thái của một vòng lặp gồm các giá trị liên quan đến quyết định thực thi: biến đếm, chỉ số, khoảng tìm kiếm, cấu trúc dữ liệu, cờ trạng thái và các dữ liệu được truy cập.

Một lần lặp biến trạng thái trước vòng \(s\) thành trạng thái sau vòng \(s'\). Muốn chứng minh tính dừng, ta tìm hàm \(V(s)\) sao cho:

- Trước khi thực hiện thêm một vòng, \(V(s)\) thuộc một tập **có thứ tự tốt theo chiều giảm**.
- Nếu vòng lặp chưa thoát và bước chuyển \(s\to s'\) xảy ra, thì \(V(s')<V(s)\) theo thứ tự đã chọn.

Với trường hợp phổ biến nhất, \(V(s)\) là một **số nguyên không âm**. Vì không có dãy vô hạn các số nguyên không âm giảm nghiêm ngặt, chương trình không thể chạy vô hạn các lần lặp mà vẫn thỏa hai điều kiện trên.

### 1.2. Vòng lặp và thuật toán không đồng nhất

Một máy chủ được thiết kế chạy liên tục có thể chứa vòng lặp sự kiện:

~~~text
while service_is_running:
    event = wait_for_next_event()
    process(event)
~~~

Không phải mọi vòng lặp trong một chương trình đều **cần** dừng trong lúc dịch vụ hoạt động. Đối với dịch vụ, mục tiêu có thể là *mỗi yêu cầu hợp lệ được xử lý xong trong điều kiện đã cam kết*, còn vòng lặp điều phối tiếp tục nhận sự kiện.

Vì vậy, trước khi chứng minh tính dừng, phải xác định **phạm vi nghĩa vụ**: dừng toàn bộ thuật toán giải một truy vấn, dừng từng lần xử lý, hay dừng theo tín hiệu hủy.

## 2. Tính đúng một phần và tính đúng toàn phần

Trong phương pháp hình thức, cần phân biệt:

**Tính đúng một phần (partial correctness):** nếu chương trình bắt đầu với đầu vào thỏa tiền điều kiện **và kết thúc**, thì trạng thái cuối thỏa hậu điều kiện.

**Tính đúng toàn phần (total correctness):** với mọi đầu vào thỏa tiền điều kiện, chương trình **kết thúc** và kết quả thỏa hậu điều kiện.

Có thể tóm tắt:

\[
\text{Total correctness}
=\text{Partial correctness}+\text{Termination}.
\]

Đây là cách diễn đạt hai nghĩa vụ lập luận, không phải một phép cộng số học. Một thuật toán không trả sai kết quả trong những lần chạy kết thúc vẫn có thể không đáp ứng tính đúng toàn phần vì **có đầu vào khiến nó chạy mãi**.

### 2.1. Bất biến và đại lượng giảm có vai trò khác nhau

| Khái niệm | Câu hỏi nó giải quyết | Ví dụ trong tìm nhị phân |
| --- | --- | --- |
| **Bất biến vòng lặp** (*loop invariant*) | Điều gì luôn đúng sau mỗi bước để bảo vệ **tính đúng kết quả**? | Phần tử trước `lo` đều nhỏ hơn mục tiêu. |
| **Đại lượng giảm** (*loop variant*) | Vì sao không thể lặp vô hạn? | Độ dài khoảng chưa phân loại `hi - lo`. |
| **Hậu điều kiện** | Khi kết thúc, điều gì phải đúng? | Trả vị trí đầu tiên thỏa tìm kiếm. |
| **Tiền điều kiện** | Những giả thiết nào cho phép lập luận? | Dãy hữu hạn, đã sắp xếp theo thứ tự phù hợp. |

Bất biến thường được chứng minh qua ba bước **khởi tạo – duy trì – kết thúc**. Đại lượng giảm cần chứng minh **không âm / thuộc tập thứ tự tốt – giảm nghiêm ngặt**. Hai loại chứng minh bổ trợ nhau nhưng không thay thế nhau.

Ví dụ:

~~~python
while True:
    total = 0
~~~

Mệnh đề “`total == 0` sau mỗi lần lặp” có thể là một bất biến đúng. Nhưng vòng lặp vẫn không dừng. **Một bất biến đúng không đủ chứng minh tính dừng.**

## 3. Định nghĩa đại lượng giảm: ba điều kiện phải kiểm tra

Xét:

~~~text
while G(state):
    BODY
~~~

Ta chọn một hàm \(V\) từ trạng thái chương trình đến **các số nguyên**, với ba nghĩa vụ:

**(1) Hữu hạn và không âm khi vòng lặp có thể chạy.** Với mọi trạng thái có thể đạt tới và thỏa điều kiện lặp \(G\):

\[
V(s)\in\mathbb Z_{\ge0}.
\]

**(2) Giảm nghiêm ngặt sau một vòng hoàn chỉnh mà không thoát.** Với mỗi bước chuyển hoàn thành thân vòng lặp từ \(s\) đến \(s'\), nếu cần kiểm tra lại điều kiện để lặp tiếp, ta có:

\[
V(s')<V(s).
\]

**(3) Mỗi bước của thân vòng lặp tự nó hoàn tất.** Nếu thân vòng lặp gọi một hàm có thể chạy mãi, chờ I/O vô hạn hoặc thực hiện một vòng lặp con không dừng, lập luận về \(V\) giữa **hai vòng hoàn chỉnh** chưa đủ. Cần chứng minh những thao tác trung gian kết thúc, hoặc ghi rõ giả thiết tiến triển tương ứng.

Với các thao tác cơ bản có thời gian hoàn tất hữu hạn, (1) và (2) là lõi của chứng minh: giả sử tồn tại vô hạn vòng lặp hoàn tất, ta sẽ có một chuỗi:

\[
V(s_0)>V(s_1)>V(s_2)>\cdots\ge0
\]

gồm vô hạn số nguyên không âm giảm nghiêm ngặt. Chuỗi như thế **không thể tồn tại**. Do đó vòng lặp không thể tiếp tục vô hạn theo giả thiết.

### 3.1. Vì sao “không tăng” chưa đủ?

Nếu chỉ chứng minh \(V(s')\le V(s)\), đại lượng có thể giữ nguyên vĩnh viễn:

~~~python
n = 5
while n > 0:
    n = n      # V = n không tăng nhưng cũng không giảm
~~~

Đại lượng **không tăng** (*non-increasing*) có thể hỗ trợ chứng minh một tính chất khác, nhưng **chưa** tạo bảo đảm dừng nếu không có lập luận bổ sung rằng một tiến triển nghiêm ngặt chắc chắn xảy ra.

### 3.2. Vì sao số thực dương giảm vẫn chưa đủ?

Xét phép tính trên **số thực toán học chính xác**:

~~~text
x = 1
while x > 0:
    x = x / 2
~~~

Dãy \(1,\frac12,\frac14,\frac18,\ldots\) giảm nghiêm ngặt và luôn dương nhưng không bao giờ bằng 0 ở một bước hữu hạn. Tập **số thực không âm** không có tính chất “không tồn tại chuỗi giảm vô hạn” như các **số nguyên không âm**.

Trong một chương trình dùng dấu phẩy động hữu hạn, phép chia liên tục có thể về 0 do làm tròn hoặc underflow. Nhưng điều đó là **hành vi biểu diễn của máy**, không chứng minh được vòng lặp của mô hình số thực chính xác sẽ dừng. Cần chọn đúng **miền giá trị và mô hình số học**.

### 3.3. Tập có thứ tự tốt và hàm xếp hạng

Đại lượng giảm không bắt buộc là **một số nguyên**. Nó có thể là cặp số, bộ nhiều thành phần hoặc phần tử của một tập có quan hệ **không có chuỗi giảm vô hạn** (*well-founded relation*).

Ta gọi một hàm ánh xạ trạng thái vào tập như vậy là **hàm xếp hạng** (*ranking function*). Số nguyên không âm là lựa chọn dễ dùng nhất; **thứ tự từ điển trên các bộ số nguyên không âm hữu hạn** cũng là công cụ rất hữu ích cho vòng lặp lồng nhau.

## 4. Một mẫu chứng minh tính dừng ngắn và chặt chẽ

Khi gặp vòng lặp, có thể trình bày theo khung:

~~~text
Tiền điều kiện:
  Những ràng buộc về dữ liệu và số học.

Điều kiện vòng lặp:
  G(state).

Chọn đại lượng giảm:
  V(state) = ...

Không âm:
  Khi G đúng, chứng minh V >= 0 và V là số nguyên.

Giảm nghiêm ngặt:
  Xét TẤT CẢ nhánh có thể quay lại đầu vòng.
  Sau mỗi vòng hoàn chỉnh: V_new < V_old.

Thân vòng hữu hạn:
  Các thao tác/lời gọi/vòng lặp con cũng phải dừng,
  hoặc có giả thiết tiến triển được chỉ rõ.

Kết luận:
  Không có chuỗi vô hạn số nguyên không âm giảm
  nghiêm ngặt, nên vòng lặp phải dừng.
~~~

Đối với một vòng lặp có `break`, nhánh `break` **kết thúc ngay** nên không cần chứng minh đại lượng giảm sau khi nó đã thoát. Tuy nhiên, **mọi nhánh có thể quay lại đầu vòng**, kể cả nhánh có `continue`, đều phải được xử lý.

Một chứng minh tốt chỉ rõ **đại lượng tính tại thời điểm nào** (thường ngay trước mỗi lần kiểm tra điều kiện) để tránh lẫn giá trị trước và sau cập nhật.

## 5. Ví dụ 1 — Vòng lặp đếm lùi và cận số bước

~~~python
def steps_to_zero(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")

    steps = 0
    while n > 0:
        n -= 1
        steps += 1
    return steps


assert steps_to_zero(0) == 0
assert steps_to_zero(1) == 1
assert steps_to_zero(5) == 5
~~~

**Tiền điều kiện:** \(n\) là số nguyên không âm sau bước kiểm tra đầu vào. **Đại lượng giảm:** \(V=n\).

- Khi điều kiện `n > 0` đúng, \(V\ge1\), là số nguyên.
- Sau mỗi lần lặp, `n -= 1` làm \(V_{\text{mới}}=V_{\text{cũ}}-1\).
- Các phép trừ, cộng và gán cơ bản hoàn tất theo mô hình số nguyên áp dụng.

Vòng lặp dừng. Hơn nữa, nếu ban đầu \(n=n_0\), số lần lặp **chính xác bằng** \(n_0\). Đây là kết quả mạnh hơn việc chỉ biết “sẽ dừng”.

### 5.1. Khi đại lượng giảm giúp suy ra cận trên

Nếu \(V\) là số nguyên không âm và **giảm ít nhất 1 ở mỗi lần lặp hoàn chỉnh**, từ giá trị đầu \(V_0\), số vòng hoàn chỉnh không vượt quá một cận tuyến tính theo \(V_0\) (trong mẫu đếm lùi là \(V_0\) vòng).

Tuy nhiên, cận theo **giá trị số của \(V_0\)** không tự động là cận tốt theo **số bit dùng biểu diễn đầu vào**. Ví dụ, đếm từ \(n\) về 0 bằng từng đơn vị có thời gian \(O(n)\), nhưng nếu \(n\) được mã hóa nhị phân thì độ dài biểu diễn là khoảng \(\log_2 n\) bit. Đây là khác biệt quan trọng giữa **tính dừng** và **phân tích độ phức tạp theo kích thước đầu vào**.

### 5.2. Phản ví dụ: quên tăng/giảm ở một nhánh

~~~python
def broken_count(n):
    while n > 0:
        if n % 2 == 0:
            n -= 1
        else:
            pass
~~~

Với \(n=3\), vòng lặp không làm thay đổi `n`. Dù một nhánh có tiến triển, không thể chứng minh \(V=n\) giảm **ở mọi nhánh có thể tiếp tục**. Chạy thử \(n=4\) cũng sẽ đến \(n=3\) rồi mắc kẹt.

## 6. Ví dụ 2 — Tìm kiếm nhị phân: khoảng chưa xử lý phải thu hẹp

Cho mảng số nguyên hữu hạn `a`, đã sắp xếp **không giảm**, và mục tiêu `target`. Ta cần tìm **vị trí đầu tiên** của phần tử lớn hơn hoặc bằng `target`; nếu không có, trả độ dài mảng.

~~~python
def lower_bound(a: list[int], target: int) -> int:
    lo, hi = 0, len(a)       # Khoảng nửa mở [lo, hi)

    while lo < hi:
        mid = lo + (hi - lo) // 2

        if a[mid] < target:
            lo = mid + 1
        else:
            hi = mid

    return lo


assert lower_bound([], 7) == 0
assert lower_bound([1, 3, 3, 8], 3) == 1
assert lower_bound([1, 3, 3, 8], 5) == 3
assert lower_bound([1, 3, 3, 8], 9) == 4
~~~

### 6.1. Chọn đại lượng giảm tự nhiên

Gọi:

\[
V=hi-lo.
\]

Khi điều kiện vòng lặp `lo < hi` đúng, ta có \(V\ge1\). Từ bất biến về chỉ số, \(0\le lo\le hi\le n\), nên \(V\) là số nguyên không âm.

Trong vòng lặp, vì \(lo<hi\), chỉ số:

\[
mid=lo+\left\lfloor\frac{hi-lo}{2}\right\rfloor
\]

thỏa:

\[
lo\le mid<hi.
\]

**Nhánh 1:** nếu `a[mid] < target`, ta gán `lo = mid + 1`. Vì \(mid+1>lo\), đầu trái tăng và \(V\) **giảm**.

**Nhánh 2:** nếu `a[mid] >= target`, ta gán `hi = mid`. Vì \(mid<hi\), đầu phải giảm và \(V\) **giảm**.

Hai nhánh bao phủ tất cả trường hợp so sánh với kiểu số nguyên. Vì khoảng có độ dài nguyên không âm và giảm nghiêm ngặt sau mỗi vòng, vòng lặp phải dừng.

### 6.2. Vết thực thi của đại lượng giảm

Với `a = [1, 3, 3, 8, 10]` và `target = 3`:

| Bước | `lo` | `hi` | `mid` | Giá trị tại `mid` | \(V\) trước bước | Cập nhật |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 0 | 5 | 2 | 3 | 5 | `hi = 2` |
| 2 | 0 | 2 | 1 | 3 | 2 | `hi = 1` |
| 3 | 0 | 1 | 0 | 1 | 1 | `lo = 1` |
| Kết thúc | 1 | 1 | — | — | 0 | Trả 1 |

Dãy đại lượng giảm là \(5,2,1,0\). Mảng chứa phần tử trùng, nhưng không làm vòng lặp mắc kẹt vì ở nhánh bằng nhau, `hi` vẫn được cập nhật thành `mid` và thu hẹp khoảng.

### 6.3. Một lỗi rất phổ biến

Xét cách cập nhật sai trong khoảng nửa mở:

~~~python
# SAI khi tìm theo quy ước khoảng này
if a[mid] < target:
    lo = mid       # Phải là mid + 1
else:
    hi = mid
~~~

Nếu \(lo=0, hi=1\), ta có `mid=0`. Khi `a[0] < target`, gán `lo=mid` khiến `lo` vẫn bằng 0, `hi` vẫn bằng 1. Đại lượng \(V=1\) **không giảm** và vòng lặp có thể chạy vô hạn.

Vì thế, kiểm tra đại lượng giảm không chỉ là bài tập lý thuyết mà còn giúp **phát hiện lỗi off-by-one** trong thuật toán.

### 6.4. Tính dừng không chứng minh luôn đúng kết quả

Một biến thể tìm kiếm có thể thu hẹp khoảng đều đặn và vẫn **trả sai vị trí** nếu dùng sai điều kiện so sánh. Chứng minh tính dừng bằng \(V=hi-lo\) cần đi cùng bất biến về những phần tử đã loại bỏ và hậu điều kiện.

Trong ví dụ này, bất biến hữu ích là: mọi phần tử trước `lo` nhỏ hơn `target`; mọi phần tử từ `hi` trở đi lớn hơn hoặc bằng `target`. Khi `lo==hi`, kết quả là ranh giới cần tìm.

## 7. Ví dụ 3 — Thuật toán Euclid: số dư là đại lượng giảm

Thuật toán Euclid tính **ước chung lớn nhất** (*greatest common divisor*, gcd) của hai số nguyên không âm, không đồng thời bằng 0.

~~~python
def gcd_euclid(a: int, b: int) -> int:
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Cần a,b >= 0 và không đồng thời bằng 0")

    while b > 0:
        a, b = b, a % b

    return a


assert gcd_euclid(48, 18) == 6
assert gcd_euclid(18, 48) == 6
assert gcd_euclid(0, 7) == 7
~~~

### 7.1. Đại lượng giảm

Chọn \(V=b\). Khi điều kiện `b > 0` đúng và \(a,b\) là số nguyên không âm, phép chia lấy dư có:

\[
0\le a\bmod b<b.
\]

Trong phép gán đồng thời `a, b = b, a % b`, giá trị mới của `b` chính là số dư cũ. Vậy:

\[
0\le V_{\text{mới}}<V_{\text{cũ}}.
\]

Đại lượng giảm nghiêm ngặt trong tập số nguyên không âm nên vòng lặp dừng. Đặc biệt, không cần chứng minh rằng **cả hai biến** `a` và `b` đều giảm: `a` có thể tăng trong một số bước. Chỉ cần có **một đại lượng phù hợp của trạng thái** luôn giảm.

### 7.2. Bất biến bảo đảm kết quả đúng

Tính chất số học:

\[
\gcd(a,b)=\gcd(b,a\bmod b)\quad\text{khi }b>0
\]

cho thấy ước chung lớn nhất **không thay đổi** qua mỗi vòng. Khi vòng lặp kết thúc, `b=0` và \(\gcd(a,0)=a\) với \(a>0\). Vì vậy hàm trả gcd ban đầu.

Ta có hai chứng minh độc lập, phối hợp lại thành **tính đúng toàn phần**:

- Bất biến gcd chứng minh **đáp án đúng khi dừng**.
- Đại lượng \(V=b\) chứng minh **chắc chắn dừng**.

### 7.3. Vết thực thi

~~~text
Ban đầu: (a,b) = (48,18), V=18
Lần 1:  (a,b) = (18,12), V=12
Lần 2:  (a,b) = (12, 6), V= 6
Lần 3:  (a,b) = ( 6, 0), V= 0

b = 0 -> kết thúc, trả 6.
~~~

Lưu ý: không nên khẳng định ngay rằng vì \(b\) giảm nên số vòng lặp **chính xác bằng \(b\) ban đầu**. Số dư có thể giảm nhiều hơn một đơn vị; cận thô theo \(b\) chỉ cho biết tính hữu hạn. Phân tích chặt chẽ hơn cho thuật toán Euclid dẫn đến số bước tăng theo **logarit** của kích thước giá trị đầu vào trong mô hình phép chia thích hợp.

## 8. Ví dụ 4 — Hai con trỏ: tổng lượng dữ liệu còn lại

Giả sử cần trộn hai dãy số nguyên đã sắp xếp thành một dãy kết quả. Dùng hai con trỏ:

~~~python
def merge_sorted(left: list[int], right: list[int]) -> list[int]:
    i = j = 0
    result = []

    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            result.append(left[i])
            i += 1
        else:
            result.append(right[j])
            j += 1

    result.extend(left[i:])
    result.extend(right[j:])
    return result


assert merge_sorted([1, 4, 8], [2, 3, 9]) == [1, 2, 3, 4, 8, 9]
assert merge_sorted([], [2]) == [2]
~~~

Ở đây, `i` không tăng trong mọi lần lặp, vì có những lần chỉ `j` tăng. Tương tự, `j` không tăng ở mọi vòng. Nếu cố chọn riêng `len(left)-i` hoặc `len(right)-j` làm đại lượng giảm nghiêm ngặt, ta sẽ thất bại.

Hãy chọn **tổng số phần tử chưa xử lý**:

\[
V=(|left|-i)+(|right|-j).
\]

Trước mỗi vòng, hai con trỏ nằm trong miền hợp lệ, nên \(V\) là số nguyên không âm.

- Nhánh lấy từ `left` tăng `i` đúng 1, `j` giữ nguyên, nên \(V\) giảm 1.
- Nhánh lấy từ `right` tăng `j` đúng 1, `i` giữ nguyên, nên \(V\) giảm 1.

Khi một dãy hết, điều kiện vòng lặp sai. Phần tử còn lại được nối vào kết quả bằng thao tác hữu hạn với dãy hữu hạn.

**Bài học:** đôi khi biến đơn lẻ không tiến triển ở mọi vòng, nhưng **tổng các công việc còn lại** vẫn giảm đều đặn. Đại lượng giảm có thể là một **biểu thức của nhiều biến**.

## 9. Ví dụ 5 — Vòng lặp lồng nhau và thứ tự từ điển

Xét hai vòng lặp theo chỉ số:

~~~python
def coordinate_pairs(n: int, m: int):
    if n < 0 or m < 0:
        raise ValueError("Kích thước phải không âm")

    result = []
    i = 0
    j = 0

    while i < n:
        if j < m:
            result.append((i, j))
            j += 1
        else:
            i += 1
            j = 0

    return result


assert coordinate_pairs(2, 3) == [
    (0, 0), (0, 1), (0, 2),
    (1, 0), (1, 1), (1, 2),
]
assert coordinate_pairs(3, 0) == []
~~~

Nếu chọn \(V=m-j\) thì tại lúc chuyển sang hàng tiếp theo, `j` bị đặt lại 0, làm \(m-j\) **tăng**. Nếu chọn \(V=n-i\), nó **không giảm** ở những vòng xử lý từng cột. Cả hai biến thể đơn lẻ đều không chứng minh được tính dừng ở **mọi lần lặp**.

### 9.1. Đại lượng giảm dạng cặp

Ta dùng một cặp số nguyên không âm:

\[
V=(n-i,\ m-j)
\]

với **thứ tự từ điển** (*lexicographic order*). Một cặp \((a',b')\) nhỏ hơn \((a,b)\) khi:

1. \(a'<a\); **hoặc**
2. \(a'=a\) và \(b'<b\).

Trong thân vòng có hai nhánh:

- Khi `j < m`, `j` tăng 1: thành phần đầu \(n-i\) không đổi, thành phần thứ hai \(m-j\) giảm 1. Cặp giảm theo từ điển.
- Khi `j == m`, `i` tăng 1 và `j` trở về 0: thành phần đầu \(n-i\) giảm 1; thành phần hai có thể tăng từ 0 lên \(m\), nhưng **cặp vẫn giảm theo từ điển** vì thành phần đầu ưu tiên hơn.

Miễn vòng lặp đang chạy, \(0\le i<n\) và \(0\le j\le m\). Vì thế cả hai thành phần thuộc \(\mathbb N\). Thứ tự từ điển trên \(\mathbb N^2\) là **thứ tự có nền tốt đối với chiều giảm**, nên không có chuỗi giảm vô hạn; vòng lặp dừng.

### 9.2. Một đại lượng nguyên đơn cũng có thể dùng

Với \(n,m\) cố định không âm, có thể “làm phẳng” cặp thành:

\[
W=(n-i)(m+1)+(m-j).
\]

Khi `j < m`, \(W\) giảm 1. Khi `j == m`, sau khi `i` tăng và `j` đặt lại 0:

\[
W_{\text{trước}}=(n-i)(m+1),
\]

\[
W_{\text{sau}}=(n-i-1)(m+1)+m
=W_{\text{trước}}-1.
\]

Vậy \(W\) là số nguyên không âm và giảm **đúng 1** sau mỗi vòng hoàn chỉnh. Cách này còn cho cận số bước rõ ràng, với số vòng bằng \(n(m+1)\) trong cấu trúc chương trình trên.

Không nên suy ra mọi thứ tự từ điển đều có một phép mã hóa nguyên đơn giản trong mọi bài toán, nhất là khi giới hạn của các thành phần không cố định. Ở ví dụ này, ta xây được \(W\) vì \(m\) là hằng số trong vòng lặp và miền của `j` đã bị chặn.

### 9.3. Quan hệ với vòng lặp `for` lồng nhau

Hai vòng `for` thông thường:

~~~python
for i in range(n):
    for j in range(m):
        process(i, j)
~~~

đã có bộ đếm với miền hữu hạn khi \(n,m\ge0\). Một lập luận tính dừng có thể dùng hai mức: vòng trong kết thúc sau tối đa \(m\) lần; sau đó vòng ngoài tiến sang chỉ số tiếp theo và kết thúc sau \(n\) lần. Đây là **chứng minh phân cấp** tương đương về ý tưởng với đại lượng dạng cặp.

## 10. Khi một biến có thể tăng nhưng đại lượng tổng thể vẫn giảm

Nhầm lẫn phổ biến là yêu cầu **mọi biến** của vòng lặp phải cùng giảm. Thực tế, điều kiện chỉ áp dụng cho **đại lượng đã chọn**.

Xét quy trình xử lý công việc gồm hai giai đoạn: còn `pending` việc chưa kiểm tra và `ready` việc đã chuẩn bị nhưng chưa hoàn thành.

~~~text
while pending > 0 or ready > 0:
    if ready > 0:
        hoàn thành một việc đã chuẩn bị
        ready -= 1
    else:
        chuyển một việc từ pending sang ready
        pending -= 1
        ready += 1
~~~

Nếu dùng \(V=pending+ready\), ở nhánh chuyển việc, tổng **không đổi**. Không đủ.

Nhưng chọn:

\[
V=2\cdot pending+ready.
\]

- Nhánh hoàn thành việc: `ready` giảm 1, nên \(V\) giảm 1.
- Nhánh chuẩn bị việc: `pending` giảm 1, `ready` tăng 1, nên \(V\) thay đổi \(-2+1=-1\).

Với `pending`, `ready` là số nguyên không âm và mỗi nhánh làm đúng như mô tả, \(V\) giảm nghiêm ngặt đến 0. Vòng lặp dừng.

**Thông điệp:** đại lượng giảm có thể là **tổng có trọng số**, phản ánh mức công việc còn lại ở mỗi giai đoạn. Một việc “chưa chuẩn bị” có thể đòi hai bước, còn một việc “sẵn sàng” chỉ còn một bước, nên hệ số 2 và 1 là có ý nghĩa.

### 10.1. Điều kiện quan trọng của ví dụ

Lập luận trên chỉ đúng nếu:

- Không có nguồn bên ngoài liên tục **tạo thêm việc mới** trong lúc vòng lặp thực thi.
- Mỗi thao tác chuẩn bị/hoàn thành thực sự thực hiện xong.
- Các số đếm được cập nhật nhất quán, không bị race condition hoặc tràn số.

Nếu có một tiến trình khác đưa thêm việc vào `pending` sau mỗi lần xử lý, \(V\) có thể tăng; khi đó ta đang phân tích **hệ thống mở**, không còn một bài toán hữu hạn cố định.

## 11. Vòng lặp xử lý đồ thị: tiến triển không nhất thiết nằm ở kích thước hàng đợi

Trong duyệt đồ thị theo chiều rộng (BFS), hàng đợi có thể **tăng** khi phát hiện nhiều đỉnh kề. Nếu chọn độ dài hàng đợi làm đại lượng giảm, ta không chứng minh được điều gì hữu ích.

Với đồ thị hữu hạn có tập đỉnh \(V\), một cách cài đặt đánh dấu đỉnh **ngay lúc đưa vào hàng đợi**:

~~~python
from collections import deque


def reachable_nodes(graph, start):
    """graph: ánh xạ từ đỉnh đến danh sách các đỉnh kề.

    Tiền điều kiện: graph hữu hạn, start là đỉnh hợp lệ;
    các đỉnh kề đều thuộc tập đỉnh đã mô tả.
    """
    seen = {start}
    queue = deque([start])
    order = []

    while queue:
        vertex = queue.popleft()
        order.append(vertex)

        for neighbor in graph[vertex]:
            if neighbor not in seen:
                seen.add(neighbor)
                queue.append(neighbor)

    return order


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": [],
}
assert reachable_nodes(graph, "A") == ["A", "B", "C", "D"]
~~~

### 11.1. Chứng minh bằng đếm số đỉnh chưa xử lý

Đặt \(N=|V|\), là số đỉnh hữu hạn của đồ thị. Vì mỗi đỉnh chỉ được đưa vào hàng đợi **một lần** (đánh dấu ngay khi thêm), mỗi lần bắt đầu thân vòng `while queue`, đỉnh được lấy ra **chưa từng được xử lý**.

Gọi \(p\) là số đỉnh đã lấy ra và hoàn tất xử lý ở các vòng trước. Chọn:

\[
V_{\text{loop}}=N-p.
\]

Ta có \(0\le p\le N\), nên \(V_{\text{loop}}\) là số nguyên không âm. Sau mỗi lần lặp hoàn chỉnh, \(p\) tăng đúng 1; vì thế \(V_{\text{loop}}\) giảm 1. Việc duyệt danh sách kề cũng hữu hạn do đồ thị hữu hạn và dữ liệu không bị thay đổi theo giả thiết.

Như vậy BFS dừng sau **không quá \(N\) vòng xử lý đỉnh**, dù kích thước hàng đợi tăng giảm thất thường.

### 11.2. Nếu không có `seen` thì sao?

Với một đồ thị có chu trình \(A\to B\to A\), nếu cứ gặp đỉnh kề là đưa vào hàng đợi mà không ghi nhớ đã thăm, ta có thể xử lý \(A,B,A,B,\ldots\) mãi. Số đỉnh của đồ thị vẫn hữu hạn nhưng **số lần xử lý** có thể vô hạn.

Đây là điểm cần kiểm tra: một tập đối tượng hữu hạn **không tự bảo đảm** vòng lặp dừng nếu thuật toán được phép xử lý cùng đối tượng **vô hạn lần**.

### 11.3. Độ phức tạp từ lập luận tiến triển

Với danh sách kề phù hợp, mỗi đỉnh được xử lý một lần, mỗi cạnh kề được duyệt một số lần phụ thuộc biểu diễn đồ thị. Trên đồ thị có hướng, mỗi cạnh trong danh sách kề được xét một lần; trên đồ thị vô hướng lưu hai chiều, mỗi cạnh vật lý thường được xét hai lần. Do đó, thời gian BFS là:

\[
O(|V|+|E|).
\]

Chứng minh tính dừng và phân tích thời gian cùng sử dụng việc **không xử lý lặp vô hạn**; nhưng cần thêm đếm công việc trong mỗi vòng để có độ phức tạp đầy đủ.

## 12. Các nhánh `break`, `continue` và ngoại lệ

Một vòng lặp thực tế có nhiều đường đi khác nhau. Chứng minh phải xét **mọi nhánh có khả năng tiếp tục**.

### 12.1. `break` kết thúc ngay

~~~python
def find_first_positive(values):
    i = 0
    while i < len(values):
        if values[i] > 0:
            break
        i += 1
    return i if i < len(values) else -1
~~~

Chọn \(V=len(values)-i\). Ở nhánh `break`, vòng lặp kết thúc tức thì. Ở nhánh không `break`, `i` tăng 1 nên \(V\) giảm. Cả hai khả năng đều không tạo một vòng lặp vô hạn.

### 12.2. `continue` có thể phá tính dừng

~~~python
def broken_skip(values):
    i = 0
    while i < len(values):
        if values[i] == 0:
            continue          # Lỗi: i không đổi
        i += 1
~~~

Với `values[0]==0`, `continue` trở lại kiểm tra điều kiện **trước khi** tăng `i`, nên \(V=len(values)-i\) không giảm. Vòng lặp không tiến triển.

Cách sửa là tăng chỉ số **trước** khi `continue` hoặc tổ chức cập nhật ở một vị trí mọi nhánh đều đi qua.

### 12.3. Ngoại lệ và phép toán không hoàn tất

Nếu vòng lặp ném ngoại lệ và thoát, xét theo ngữ nghĩa chương trình nó có thể **chấm dứt bằng lỗi**, nhưng không đồng nghĩa đáp ứng hậu điều kiện “trả kết quả thành công”. Cần phân biệt:

- **Dừng bình thường** và trả giá trị.
- **Dừng bất thường** do lỗi/hủy.
- **Không dừng** vì tiếp tục chạy hoặc chờ mãi.

Nếu thân vòng chứa một thao tác có thể **không bao giờ phản hồi**, ví dụ chờ khóa hoặc chờ mạng không có giới hạn và không được bảo đảm tiến triển, thì chỉ chứng minh biến đếm giảm sau mỗi lần chờ thành công là chưa đủ cho tính dừng toàn phần.

## 13. Các bẫy toán học: giảm nhưng không có thứ tự tốt

### 13.1. Giảm trong tập số nguyên không có cận dưới

~~~text
x = 0
while True:
    x = x - 1
~~~

Dãy \(0,-1,-2,\ldots\) giảm nghiêm ngặt nhưng không có điểm dừng. Ta **không** thể dùng \(V=x\) như hàm xếp hạng vào số nguyên không âm vì \(x\) sớm trở thành âm.

### 13.2. Giảm trong các số hữu tỉ dương

~~~text
x = 1
while x > 0:
    x = x / 2
~~~

Trong số hữu tỉ chính xác, \(x>0\) mãi và giảm nghiêm ngặt. Tập số hữu tỉ dương không có tính chất chặn chuỗi giảm vô hạn. Cần tìm một đại lượng **khác**, hoặc thừa nhận vòng lặp theo đặc tả này không dừng.

### 13.3. Dùng phép chia nguyên để tạo tiến triển

~~~python
def number_of_halvings(n: int) -> int:
    if n <= 0:
        raise ValueError("n phải là số nguyên dương")

    steps = 0
    while n > 0:
        n //= 2
        steps += 1
    return steps


assert number_of_halvings(1) == 1
assert number_of_halvings(8) == 4
~~~

Với số nguyên dương \(n\), ta có:

\[
0\le\lfloor n/2\rfloor<n.
\]

Do đó \(V=n\) là đại lượng giảm hợp lệ và vòng lặp dừng. Đặc biệt, với \(n\ge1\), số vòng bằng \(\lfloor\log_2 n\rfloor+1\), nên thời gian là \(O(\log n)\) trong mô hình phép chia nguyên và gán chi phí hằng số.

Đối chiếu hai trường hợp nhấn mạnh sự khác biệt giữa **làm việc với số thực chính xác** và **làm việc với số nguyên có phép làm tròn xuống**.

### 13.4. Tràn số và bộ đếm quay vòng

Trong một hệ thống có kiểu số nguyên không dấu **8 bit**, biến đếm có thể nằm trong \(0,\ldots,255\). Nếu cộng 1 cho giá trị 255 theo ngữ nghĩa **quay vòng modulo 256**, giá trị trở lại 0.

Một vòng lặp kiểu:

~~~text
uint8 i = 0
while i <= 255:
    i = i + 1
~~~

có thể chạy vô hạn trong ngữ nghĩa quay vòng: điều kiện `i <= 255` luôn đúng. Lập luận “`i` tăng mỗi vòng nên sẽ vượt 255” sai vì đã dùng **số nguyên toán học** thay cho **kiểu máy hữu hạn quay vòng**.

Đây là ví dụ giả định về ngữ nghĩa số nguyên không dấu. Ngôn ngữ lập trình khác nhau có quy tắc tràn và kiểu số khác nhau; khi chứng minh, phải bám sát ngữ nghĩa thật của ngôn ngữ.

### 13.5. Dấu phẩy động có thể đứng yên do làm tròn

Với số dấu phẩy động hữu hạn, có những giá trị \(x\) đủ lớn và một bước tăng \(\delta\) đủ nhỏ sao cho giá trị lưu của `x + delta` **bằng đúng `x`** vì làm tròn. Một vòng lặp phụ thuộc vào tiến triển nhỏ như vậy có thể bị mắc kẹt.

Không nên dùng tính đơn điệu của phép toán **trên số thực lý tưởng** để kết luận một phép cập nhật dấu phẩy động của máy **luôn đổi giá trị theo hướng dự kiến**. Nếu thuật toán phụ thuộc ngưỡng chính xác, cần kiểm tra kiểu dữ liệu, phép so sánh và các trường hợp làm tròn.

## 14. Tình huống có nhiều bước mới giảm: phân biệt với giảm sau mỗi vòng

Đôi khi không tìm được đại lượng nguyên giảm ở **mọi bước nhỏ** của chương trình, nhưng có thể chứng minh:

- Một **đại lượng nhiều thành phần** giảm theo thứ tự từ điển.
- Một **tổng có trọng số** giảm dù vài biến tăng.
- Một chuỗi các bước nội bộ hữu hạn chắc chắn dẫn đến **bước giảm nghiêm ngặt**.

Ví dụ, một bộ xử lý tác vụ có các pha `FETCH`, `VALIDATE`, `COMMIT`. Trên từng chuyển pha, số tác vụ còn lại có thể chưa giảm, nhưng có thể cho mỗi tác vụ một **trọng số công việc** tùy pha:

| Pha | Trọng số còn lại của một tác vụ |
| --- | ---: |
| Chưa lấy dữ liệu | 3 |
| Đã lấy, chờ kiểm tra | 2 |
| Đã kiểm tra, chờ ghi | 1 |
| Hoàn tất | 0 |

Nếu mọi bước chuyển pha hợp lệ làm trọng số giảm 1, tổng trọng số của một tập tác vụ hữu hạn là một hàm xếp hạng. Nhưng nếu quy tắc cho phép chuyển `COMMIT` trở lại `FETCH` mãi mãi, trọng số có thể tăng, và chứng minh cũ không áp dụng.

### 14.1. Không được dùng “cuối cùng sẽ giảm” như một lời hứa trống

Phát biểu “sau một số lần lặp, `n` rồi cũng giảm” chưa đủ nếu không biết:

- **Tại sao** bước giảm chắc chắn xảy ra?
- Có giới hạn nào cho số bước chờ không?
- Có vòng con hoặc lịch thực thi nào ngăn bước giảm xảy ra không?
- Giả thiết **công bằng (fairness)** của bộ lập lịch hoặc nguồn sự kiện có được nêu rõ không?

Nếu việc giảm phụ thuộc vào một tiến trình khác “chắc sẽ” chạy, ta cần mô hình hóa **liveness** và giả thiết điều phối. Không thể biến một kỳ vọng vận hành thành một chứng minh toán học chỉ bằng cách đặt tên nó là tiến triển.

## 15. Ngẫu nhiên, mạng và những bảo đảm tính dừng khác nhau

Không phải thuật toán nào cũng có bảo đảm dừng theo một số vòng cố định. Có các mức kết luận:

| Loại kết luận | Ý nghĩa |
| --- | --- |
| **Dừng chắc chắn với mọi đầu vào và mọi lựa chọn hợp lệ** | Không có đường thực thi vô hạn trong phạm vi giả thiết. |
| **Dừng với xác suất 1** (*almost-sure termination*) | Xác suất không dừng bằng 0, nhưng vẫn có thể có những chuỗi lựa chọn vô hạn riêng lẻ. |
| **Thời gian dừng kỳ vọng hữu hạn** | Giá trị kỳ vọng của số bước hữu hạn theo phân phối được nêu; đây là kết luận định lượng mạnh hơn chỉ “xác suất dừng bằng 1” trong những mô hình thích hợp. |
| **Dừng nếu môi trường phản hồi** | Kết luận có điều kiện dựa trên mạng, hệ điều hành, tài nguyên hoặc lịch thực thi. |

### 15.1. Ví dụ: tung đồng xu đến khi xuất hiện mặt ngửa

~~~text
repeat:
    toss = tung một đồng xu công bằng độc lập
until toss == HEADS
~~~

Số lần tung có thể là 1, 2, 3, ... và **không có cận trên cố định** áp dụng cho mọi chuỗi kết quả. Chuỗi toàn mặt sấp kéo dài vô hạn là một đường thực thi **không dừng**, dù nó có xác suất bằng 0 dưới giả thiết các lần tung độc lập và công bằng.

Với xác suất mặt ngửa \(p=\frac12\) ở mỗi lần độc lập:

\[
\Pr(N>k)=(1-p)^k=2^{-k}.
\]

Do giới hạn này tiến về 0, xác suất dừng bằng 1; số lần tung kỳ vọng:

\[
\mathbb E[N]=\frac1p=2.
\]

Không thể áp dụng một đại lượng nguyên không âm **giảm chắc chắn sau mọi lần tung** cho thuật toán này theo đúng mô hình, vì nếu ra sấp liên tục thì trạng thái điều khiển có thể trở lại chính nó. Ta cần **phân tích xác suất**, không phải giả vờ có chứng minh dừng tất định.

### 15.2. Vòng lặp thử lại qua mạng

~~~text
while chưa có phản hồi thành công:
    gửi yêu cầu
    chờ phản hồi
~~~

Nếu mạng hoặc máy chủ **có thể luôn thất bại**, vòng lặp không có bảo đảm dừng. Các lựa chọn thiết kế như số lần thử lại tối đa, timeout cho mỗi lần chờ và hủy theo deadline có thể tạo một **cận hữu hạn** cho quá trình thử lại — với giả thiết thao tác timeout cũng kết thúc đúng như hợp đồng.

Ví dụ:

~~~text
for attempt in 1..MAX_ATTEMPTS:
    result = request_with_finite_timeout()
    if result == SUCCESS:
        return SUCCESS
return FAILURE
~~~

Đại lượng giảm có thể là \(V=MAX\_ATTEMPTS-attempt+1\) trong phạm vi các lần thử còn lại. Nhưng chứng minh tính dừng của toàn thao tác cũng phải xem `request_with_finite_timeout()` thật sự có cận thời gian và có thể bị ngắt theo thiết kế hay không.

### 15.3. Tính dừng không đồng nghĩa tính sẵn sàng

Một thao tác có thể dừng bằng kết quả `FAILURE` sau ba lần thử, nên có bảo đảm dừng nhưng **không bảo đảm thành công**. Ngược lại, một dịch vụ liên tục hoạt động không có điều kiện dừng tổng thể, nhưng vẫn có thể bảo đảm mỗi yêu cầu riêng được xử lý trong một khoảng thời gian hữu hạn theo các điều kiện phù hợp.

Trong hệ thống thực tế, **termination**, **liveness**, **safety**, **availability** và **latency** là những yêu cầu liên quan nhưng cần phân biệt.

## 16. Cách tìm đại lượng giảm khi đọc một vòng lặp mới

Một quy trình phân tích có thể dùng cho nhiều loại thuật toán:

**Bước 1 — Ghi rõ tiền điều kiện.** Miền biến là số nguyên không âm, mảng hữu hạn, đồ thị hữu hạn hay một luồng sự kiện vô hạn? Dữ liệu có thể bị thay đổi đồng thời không?

**Bước 2 — Liệt kê mọi đường đi qua thân vòng.** Đừng bỏ qua `else`, `continue`, xử lý lỗi và các lời gọi con.

**Bước 3 — Tìm khái niệm “công việc còn lại”.** Ví dụ: số phần tử chưa duyệt, độ dài khoảng tìm kiếm, số đỉnh chưa xử lý, độ sâu bài toán con, số tác vụ chưa hoàn thành.

**Bước 4 — Biến trực giác thành biểu thức.** Chẳng hạn:

\[
V=n-i,\qquad V=hi-lo,\qquad
V=2\,pending+ready.
\]

Nếu một đại lượng không giảm trên tất cả các nhánh, thử **tổng có trọng số**, **cặp theo thứ tự từ điển** hoặc một phép đo dựa trên trạng thái giai đoạn.

**Bước 5 — Chứng minh cận dưới và tính rời rạc.** Khi điều kiện vòng lặp đúng, \(V\) phải thuộc \(\mathbb Z_{\ge0}\) hoặc một tập có quan hệ thứ tự không có chuỗi giảm vô hạn. Không được bỏ qua kiểu dữ liệu, phép làm tròn hoặc overflow.

**Bước 6 — Chứng minh giảm nghiêm ngặt.** Viết riêng từng nhánh tiếp tục:

\[
V_{\text{sau}}<V_{\text{trước}}.
\]

Nếu có một nhánh giữ nguyên hoặc tăng, phải sửa thuật toán hoặc chọn một đại lượng khác; không được bỏ qua nhánh đó.

**Bước 7 — Xem thân vòng có chắc hoàn tất không.** Vòng con, đệ quy, thao tác I/O, khóa, đợi sự kiện và xử lý bất đồng bộ đều cần bảo đảm/giả thiết tiến triển.

**Bước 8 — Kết luận và tách phần tính đúng.** Sau khi chứng minh không thể có vô hạn vòng, dùng bất biến và hậu điều kiện để xác định giá trị trả về có đúng không.

**Bước 9 — Nếu cần, suy ra giới hạn số bước.** Một đại lượng giảm 1 mỗi vòng có thể cho cận tuyến tính theo giá trị đầu; biến giảm theo tỷ lệ cố định có thể cho cận logarit. Cần tính cả chi phí từng vòng.

### 16.1. Những ứng viên đại lượng giảm thường hữu ích

| Mẫu thuật toán | Đại lượng gợi ý | Điều cần kiểm tra |
| --- | --- | --- |
| Duyệt mảng từ trái sang phải | \(n-i\) | `i` tăng ở mọi nhánh còn lặp. |
| Duyệt từ hai đầu vào giữa | \(right-left+1\) | Mỗi vòng ít nhất một đầu mút tiến vào trong. |
| Tìm nhị phân | \(hi-lo\) | Khoảng nửa mở hoặc khoảng đóng được cập nhật nhất quán. |
| Thuật toán Euclid | \(b\) trong `while b>0` | Số dư nhỏ hơn số chia dương. |
| Trộn hai danh sách | \((n-i)+(m-j)\) | Mỗi vòng tiêu thụ ít nhất một phần tử. |
| Vòng lặp lồng nhau | \((n-i,m-j)\) theo từ điển | Đúng thứ tự ưu tiên và giới hạn các thành phần. |
| Quy trình nhiều giai đoạn | Tổng công việc có trọng số | Mọi chuyển trạng thái làm tổng giảm. |
| Duyệt đồ thị hữu hạn | Số đỉnh chưa được xử lý duy nhất | Đỉnh không bị đưa vào lại vô hạn lần. |
| Đệ quy trên cây | Số nút/độ cao cây con | Mỗi lời gọi con là cấu trúc hữu hạn nhỏ hơn. |

Các công thức là **gợi ý**, không phải chứng minh tự động. Đại lượng hợp lệ phụ thuộc vào **cách mã thực sự thay đổi trạng thái**.

## 17. Khi tính dừng khó hoặc không thể chứng minh bằng một đại lượng đơn giản

Có những chương trình có tính dừng nhưng không dễ tìm hàm xếp hạng nguyên đơn. Ví dụ:

- Vòng lặp chuyển qua nhiều pha và một số pha chỉ thay đổi cấu trúc dữ liệu.
- Đệ quy tương hỗ giữa nhiều hàm.
- Chương trình có nhánh không xác định hoặc phụ thuộc bộ lập lịch.
- Thuật toán sử dụng bộ nhớ động, trạng thái phân tán hoặc thay đổi đồ thị.

Khi đó có thể cần:

1. **Bất biến tăng cường** để giới hạn miền trạng thái.
2. **Đại lượng từ điển, đa thành phần hoặc thứ tự trên cấu trúc**.
3. **Chia chương trình thành các giai đoạn**, chứng minh từng giai đoạn hữu hạn.
4. **Lập luận theo đồ thị chuyển trạng thái**, loại bỏ các chu trình có thể lặp mãi trong miền hữu hạn.
5. **Công cụ phân tích tĩnh hoặc kiểm chứng hình thức** để tìm và kiểm tra hàm xếp hạng, khi phù hợp.

Nếu không tìm ra chứng minh, điều đó **không tự động chứng minh vòng lặp không dừng**. Có thể thuật toán vẫn dừng nhưng chứng minh của ta chưa đủ mạnh. Ngược lại, việc không phát hiện lỗi trong các ca thử cũng không xác lập tính dừng cho mọi đầu vào.

### 17.1. Khi trạng thái thực sự hữu hạn

Giả sử một vòng lặp là **tất định**, có **hữu hạn trạng thái có thể đạt**, và không có thao tác chờ vô hạn. Nếu trong một lần chạy nó lặp lại **chính xác cùng một trạng thái** trong khi điều kiện vòng lặp còn đúng, từ đó trở đi nó sẽ lặp lại cùng chu kỳ và không dừng.

Đối với hệ thống trạng thái hữu hạn, có thể tìm **chu trình lặp** để bác bỏ tính dừng, hoặc chứng minh đồ thị chuyển của những trạng thái còn lặp **không có chu trình có thể đạt tới** để bảo đảm dừng. Nhưng với đầu vào và bộ nhớ có thể mở rộng, số trạng thái không còn hữu hạn cố định nên lập luận phải được mở rộng.

### 17.2. Không có một phép kiểm thử chung quyết định mọi tính dừng

Trong mô hình tính toán tổng quát, **bài toán dừng (Halting Problem)** cho biết không tồn tại thuật toán tổng quát luôn quyết định chính xác một chương trình tùy ý với đầu vào tùy ý sẽ dừng hay không.

Điều này không ngăn ta chứng minh dừng cho **nhiều lớp chương trình cụ thể** bằng đại lượng giảm, quy nạp, phân tích trạng thái hoặc công cụ chuyên biệt. Nó chỉ nhắc rằng không thể kỳ vọng một công cụ duy nhất giải quyết hoàn hảo tính dừng cho mọi chương trình.

## 18. Kiểm thử để hỗ trợ, không thay thế chứng minh

Kiểm thử có thể phát hiện rất nhanh những vòng lặp không tiến triển:

- Đầu vào rỗng, một phần tử, hai phần tử.
- Khoảng tìm kiếm chỉ còn một vị trí.
- Giá trị trùng và điều kiện so sánh bằng nhau.
- Đầu vào âm, 0, giá trị lớn gần giới hạn kiểu số.
- Hai nhánh thay đổi các biến theo những cách khác nhau.
- Đồ thị có chu trình hoặc nhiều cạnh trùng.
- Lỗi mạng, timeout, retry và hủy.

### 18.1. Ghi vết đại lượng giảm trong lúc chạy

Với thuật toán tìm nhị phân, có thể thêm **assert** để kiểm tra một nghĩa vụ chứng minh trong các ca thử:

~~~python
def lower_bound_with_progress_check(a, target):
    lo, hi = 0, len(a)

    while lo < hi:
        before = hi - lo
        mid = lo + (hi - lo) // 2

        if a[mid] < target:
            lo = mid + 1
        else:
            hi = mid

        after = hi - lo
        assert 0 <= after < before

    return lo
~~~

Nếu lập trình viên vô tình bỏ `+1` ở một nhánh, phép `assert` có thể phát hiện trường hợp không tiến triển ngay khi gặp nó, thay vì để chương trình lặp mãi. Tuy nhiên:

- Assertion có thể bị **tắt trong một số chế độ chạy**; không nên dùng thay quy tắc nghiệp vụ quan trọng.
- Nó chỉ kiểm tra những lần thực thi đã diễn ra, **không thay thế chứng minh cho mọi trạng thái hợp lệ**.
- Nó không chứng minh rằng mọi lời gọi I/O, vòng lặp con hay toàn bộ hệ thống chắc chắn hoàn tất.

### 18.2. Timeout cũng không phải chứng minh toán học

Giới hạn thời gian chạy giúp tránh treo hệ thống, nhưng chương trình bị dừng do timeout **không đồng nghĩa thuật toán đã tự dừng đúng**. Khi thời hạn bị vượt, cần phân biệt kết quả “hết thời gian”, “đã hủy” và “thành công” để không vi phạm hợp đồng đầu ra.

### 18.3. Có nên đo cả hiệu năng?

Có. Lập luận tiến triển đôi khi cung cấp cận số vòng, nhưng chi phí mỗi vòng vẫn có thể lớn:

~~~text
V giảm 1 sau mỗi vòng.
Mỗi vòng quét lại một mảng n phần tử.
V ban đầu bằng n.
=> Tổng chi phí có thể là O(n^2), không phải O(n).
~~~

Để đánh giá thực tế, cần đo bộ nhớ, thời gian, I/O và trường hợp xấu nhất theo giả thiết thích hợp. **Tính dừng** là điều kiện cần cho thuật toán giải một truy vấn, nhưng chưa đủ để đạt mục tiêu hiệu năng.

## 19. Bài tập có hướng dẫn giải

### Bài 1 — Đại lượng giảm đơn giản

**Đề:** Với \(n\) nguyên không âm, xét:

~~~python
i = 0
while i < n:
    i += 2
~~~

Chọn đại lượng giảm và chứng minh dừng.

**Gợi ý giải:** chọn \(V=\max(0,n-i)\) tại đầu mỗi vòng. Khi `i<n`, \(n-i\) là số nguyên dương; `i` tăng 2 nên `max(0,n-i)` giảm nghiêm ngặt (có thể về 0). Vòng lặp dừng. Có thể dùng \(V=\lceil(n-i)/2\rceil\) khi điều kiện đúng để lấy cận số bước chính xác hơn.

### Bài 2 — Tìm lỗi `mid`

**Đề:** Với khoảng tìm kiếm nửa mở \([lo,hi)\), một nhánh gán `lo=mid` thay vì `lo=mid+1`. Cho ví dụ vòng lặp không tiến triển.

**Gợi ý giải:** chọn \(lo=0,hi=1\), `mid=0`. Nếu nhánh này được thực hiện, `lo` không thay đổi, `hi` cũng không đổi, nên đại lượng \(hi-lo=1\) giữ nguyên. Nếu điều kiện so sánh vẫn như cũ, vòng lặp có thể lặp vô hạn.

### Bài 3 — Chọn đại lượng cho hai con trỏ

**Đề:** Hai chỉ số \(i,j\) bắt đầu bằng 0; mỗi lần lặp tăng **đúng một trong hai**, nhưng không vượt quá \(n\) và \(m\). Điều kiện lặp là \(i<n\lor j<m\). Tìm một đại lượng giảm.

**Gợi ý giải:** \(V=(n-i)+(m-j)\). Hai thành phần đều không âm, tổng là số nguyên; mỗi lần lặp tiêu thụ một đơn vị công việc nên \(V\) giảm 1. Nếu một nhánh có thể tăng chỉ số đã đạt giới hạn hoặc không thay đổi gì, cần kiểm tra lại quy tắc cập nhật.

### Bài 4 — Cặp từ điển

**Đề:** Trong `coordinate_pairs(n,m)`, vì sao `m-j` không phải đại lượng giảm hợp lệ cho toàn bộ vòng `while i<n`? Cặp nào phù hợp?

**Gợi ý giải:** khi kết thúc một hàng, `j` đặt lại 0, nên `m-j` tăng. Cặp \((n-i,m-j)\) theo **thứ tự từ điển** giảm: xử lý trong hàng làm thành phần hai giảm; chuyển hàng làm thành phần đầu giảm. Với \(n,m\) hữu hạn không âm, vòng lặp dừng.

### Bài 5 — Giảm trên số thực

**Đề:** Một người chứng minh `while x>0: x=x/2` dừng vì \(x\) dương và giảm. Lỗi ở đâu?

**Gợi ý giải:** tập số thực/hữu tỉ dương **cho phép chuỗi giảm vô hạn**. Với \(x=1\) và số học chính xác, các giá trị \(1,1/2,1/4,\ldots\) đều dương. Không thể suy ra tính dừng từ giảm nghiêm ngặt trong tập không có thứ tự tốt theo chiều giảm.

### Bài 6 — Euclid

**Đề:** Với `a,b` nguyên không âm và không đồng thời bằng 0, thuật toán Euclid dùng `while b>0: a,b=b,a%b`. Đại lượng nào giảm? Có cần `a` giảm không?

**Gợi ý giải:** chọn \(V=b\). Khi \(b>0\), \(0\le a\bmod b<b\); do đó `b` mới nhỏ hơn `b` cũ. Không cần `a` giảm. Tính đúng kết quả còn phải dựa trên bất biến \(\gcd(a,b)=\gcd(b,a\bmod b)\).

### Bài 7 — Hàng đợi BFS

**Đề:** Tại sao độ dài hàng đợi không phù hợp làm đại lượng giảm trong BFS? Hãy đưa ra một lập luận tiến triển khác.

**Gợi ý giải:** một đỉnh có thể sinh nhiều đỉnh kề nên hàng đợi có thể tăng. Nếu đồ thị có \(N\) đỉnh và mỗi đỉnh được **đánh dấu ngay khi đưa vào hàng đợi**, mỗi đỉnh được lấy ra xử lý tối đa một lần. Chọn \(V=N-p\), trong đó \(p\) là số đỉnh đã xử lý; \(V\) giảm đúng 1 mỗi vòng, giúp chứng minh dừng.

### Bài 8 — Hai pha công việc

**Đề:** Có `pending` việc chưa chuẩn bị và `ready` việc sẵn sàng; mỗi bước hoặc chuyển một `pending` thành một `ready`, hoặc hoàn thành một `ready`. Không có việc mới được thêm từ bên ngoài. Tìm hàm xếp hạng.

**Gợi ý giải:** \(V=2\,pending+ready\) giảm 1 trong cả hai nhánh. Tổng `pending+ready` không đủ vì nó giữ nguyên lúc chuyển trạng thái công việc.

### Bài 9 — Tính dừng có điều kiện

**Đề:** Vòng lặp gửi lại yêu cầu mạng đến khi có kết quả thành công có chắc chắn dừng không, nếu máy chủ có thể không phản hồi mãi mãi?

**Gợi ý giải:** không. Muốn bảo đảm dừng trong mô hình cần thêm giới hạn số lần thử, timeout hữu hạn cho từng lần chờ, cơ chế hủy, hoặc một giả thiết môi trường rõ ràng rằng phản hồi cuối cùng sẽ đến. Bảo đảm **dừng bằng thất bại** khác với bảo đảm **thành công**.

### Bài 10 — Tính dừng và kết quả đúng

**Đề:** Một chương trình tìm kiếm giảm khoảng \([lo,hi)\) nghiêm ngặt sau mỗi vòng nhưng cuối cùng luôn trả 0. Có thể kết luận nó đúng toàn phần không?

**Gợi ý giải:** không. Đại lượng \(hi-lo\) có thể chứng minh **tính dừng**, nhưng trả 0 không đáp ứng hậu điều kiện với mọi đầu vào. Muốn có **tính đúng toàn phần**, cần thêm chứng minh bất biến và mối liên hệ giữa trạng thái lúc dừng với kết quả trả.

## 20. Khung rà soát cuối bài

~~~text
[ ] Tôi biết chính xác vòng lặp nào cần dừng, trên miền nào.
[ ] Tôi đã nêu tiền điều kiện và ngữ nghĩa kiểu dữ liệu.
[ ] Tôi xác định trạng thái trước/sau một lần lặp.
[ ] Tôi có đại lượng V(s) biểu diễn công việc còn lại.
[ ] Khi còn lặp, V thuộc tập không có chuỗi giảm vô hạn.
[ ] Tôi đã chứng minh V_new < V_old ở MỌI nhánh còn lặp.
[ ] Tôi đã xét break, continue, lỗi và vòng lặp con.
[ ] Tôi không mặc định thao tác chờ mạng/khóa luôn hoàn tất.
[ ] Nếu biến có thể đặt lại, tôi dùng đại lượng tổng hợp phù hợp.
[ ] Tôi đã xét overflow, underflow và độ chính xác số học.
[ ] Tôi tách chứng minh tính dừng khỏi chứng minh kết quả đúng.
[ ] Nếu cần, tôi đã xác định cận số vòng và chi phí mỗi vòng.
~~~

**Điểm cốt lõi:** Để lập luận một vòng lặp sẽ dừng, không đủ nói “một biến nào đó giảm”. Phải chỉ ra **một đại lượng có ý nghĩa, bị chặn trong một miền không có chuỗi giảm vô hạn và giảm nghiêm ngặt trên mọi nhánh còn tiếp tục**, đồng thời bảo đảm các thao tác trong một vòng cũng hoàn tất theo những giả thiết đã nêu.

Kỹ thuật này nối **logic và quy nạp** với **bất biến, tìm kiếm, duyệt dữ liệu và phân tích độ phức tạp**. Trong chương trình thực tế, còn phải đặt lập luận vào **ngữ nghĩa kiểu số, giới hạn bộ nhớ, lịch thực thi của hệ điều hành, mạng và giao dịch dữ liệu**. Khi chứng minh được cả **tính dừng** lẫn **tính đúng của kết quả**, ta có cơ sở để nói thuật toán đạt **độ đúng toàn phần** trong phạm vi đặc tả.

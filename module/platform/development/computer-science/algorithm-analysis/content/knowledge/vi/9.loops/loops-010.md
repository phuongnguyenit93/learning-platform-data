# Con trỏ không quay lại và cách đếm tổng số lần tiến

Khi phân tích vòng lặp, một vòng while nằm bên trong một vòng for thường khiến ta nghĩ ngay đến độ phức tạp bậc hai. Nhưng kết luận đó không phải lúc nào cũng đúng. Nếu vòng lặp bên trong điều khiển một con trỏ chỉ di chuyển theo một hướng và không bao giờ quay lại vị trí cũ, tổng số lần con trỏ di chuyển trong toàn bộ chương trình có thể chỉ tuyến tính.

Kỹ thuật này xuất hiện trong thuật toán hai con trỏ, cửa sổ trượt, trộn hai dãy đã sắp xếp và nhiều thuật toán xử lý dữ liệu tuần tự. Thay vì nhân số vòng lặp bên ngoài với số lần lặp tối đa của vòng bên trong, ta đếm tổng quãng đường con trỏ đi qua.

Bài học xây dựng lập luận bằng tính đơn điệu và tổng độ dịch chuyển, phân biệt số lần kiểm tra điều kiện với số lần tiến, rồi áp dụng cho các vòng lặp lồng nhau. Ta cũng xác định những trường hợp phép đếm không còn đúng, chẳng hạn con trỏ bị đặt lại hoặc quay ngược.

## 1. Con trỏ đơn điệu là gì?

Trong bài này, **con trỏ** là một biến chỉ vị trí trong một dãy, mảng hoặc miền chỉ số. Con trỏ đơn điệu là con trỏ chỉ di chuyển theo một hướng trong suốt giai đoạn phân tích:

- Không giảm: vị trí mới luôn lớn hơn hoặc bằng vị trí cũ.
- Không tăng: vị trí mới luôn nhỏ hơn hoặc bằng vị trí cũ.

Ví dụ, với mảng có chỉ số từ 0 đến \(n-1\), con trỏ **i** bắt đầu ở 0 và chỉ được tăng:

~~~text
0 -> 1 -> 2 -> 3 -> ... -> n-1
~~~

Con trỏ không quay lại chỉ số đã đi qua. Nó có thể tăng từng đơn vị hoặc nhảy qua nhiều vị trí, nhưng không được giảm.

Một con trỏ đi từ phải sang trái cũng là đơn điệu, chỉ khác hướng:

~~~text
n-1 -> n-2 -> ... -> 2 -> 1 -> 0
~~~

Điều quan trọng là hướng di chuyển không đổi trong phạm vi đang xét.

### 1.1. Tính đơn điệu tạo ra giới hạn tổng

Giả sử con trỏ nguyên \(p\) luôn nằm trong đoạn từ 0 đến \(n\), bắt đầu tại \(p_0\), và qua các lần cập nhật có giá trị:

\[
p_0\leq p_1\leq\cdots\leq p_k\leq n.
\]

Tổng độ dịch chuyển là:

\[
\begin{aligned}
\sum_{t=1}^{k}(p_t-p_{t-1})
&=(p_1-p_0)+(p_2-p_1)+\cdots+(p_k-p_{k-1})\\
&=p_k-p_0\\
&\leq n-p_0\\
&\leq n.
\end{aligned}
\]

Các số hạng ở giữa triệt tiêu nhau. Đây là một tổng dạng telescoping.

Vì thế, nếu mỗi lần tiến một đơn vị có chi phí hằng số, tổng chi phí của mọi lần tiến không vượt quá \(O(n)\), dù các lần tiến được chia ra giữa nhiều vòng lặp khác nhau.

Với con trỏ không tăng, lập luận tương tự:

\[
\sum_{t=1}^{k}(p_{t-1}-p_t)=p_0-p_k\leq n.
\]

### 1.2. Tiến một đơn vị và nhảy nhiều vị trí

Có hai cách cập nhật thường gặp:

~~~text
p = p + 1
~~~

và:

~~~text
p = next_position
~~~

Nếu **p** là chỉ số nguyên và mỗi lần cập nhật thực sự làm nó thay đổi theo hướng tiến, số lần cập nhật nghiêm ngặt cũng không vượt quá \(n\), vì mỗi lần phải đi qua ít nhất một đơn vị chỉ số.

Nếu một lần cập nhật nhảy từ 2 lên 20, đó vẫn chỉ là một lần cập nhật nhưng độ dịch chuyển là 18. Khi phân tích tổng công việc, cần phân biệt:

- Số lần cập nhật biến con trỏ.
- Tổng độ dịch chuyển qua các chỉ số.
- Số phần tử thực sự được đọc hoặc xử lý trong lúc nhảy.

Nếu phép nhảy chỉ thay đổi chỉ số mà không duyệt các phần tử bị bỏ qua, chi phí có thể là \(O(1)\). Nếu thuật toán vẫn xử lý từng phần tử trên đường đi, chi phí phải tính theo tổng số phần tử đó.

## 2. Vì sao vòng lặp lồng nhau chưa chắc là O(n²)?

Xét đoạn mã:

~~~python
j = 0
for i in range(n):
    while j < n and a[j] < a[i]:
        j += 1
~~~

Một cách đếm thô có thể nói:

- Vòng for chạy \(n\) lần.
- Vòng while có thể chạy đến \(n\) lần trong mỗi lượt for.
- Vậy thời gian là \(O(n^2)\).

Nhưng cách đếm này giả định **j** có thể đi từ 0 đến \(n-1\) lại trong mỗi lượt của **i**. Thực tế, **j** được giữ nguyên giữa các lượt. Nó chỉ tăng và không bao giờ quay lại 0.

Trong toàn bộ chương trình:

- **i** tăng đúng \(n\) lần.
- **j** tăng tối đa \(n\) lần.
- Mỗi lượt vòng ngoài có một số phép kiểm tra hằng số.
- Mỗi lần **j** tăng thực hiện một số phép toán hằng số.

Do đó:

\[
T(n)=O(n+n)=\boxed{O(n)}.
\]

Điểm quyết định là trạng thái của **j** được duy trì giữa các lượt vòng ngoài. Nếu đặt **j = 0** ở đầu mỗi lượt, lập luận này không còn đúng.

## 3. Đếm tổng số lần tiến bằng tổng độ dịch chuyển

Giả sử một thuật toán dùng \(r\) con trỏ:

\[
p_1,p_2,\ldots,p_r.
\]

Con trỏ thứ \(j\) chỉ di chuyển theo một hướng trong miền có độ dài \(n_j\). Tổng độ dịch chuyển của nó không vượt quá \(n_j\).

Nếu mỗi đơn vị di chuyển có chi phí \(O(1)\), tổng chi phí di chuyển của tất cả con trỏ là:

\[
\sum_{j=1}^{r}O(n_j)
=
O\left(\sum_{j=1}^{r}n_j\right).
\]

Nếu còn một vòng ngoài chạy \(q\) lần và mỗi lượt có chi phí cố định \(O(1)\), tổng thời gian là:

\[
\boxed{
O\left(q+\sum_{j=1}^{r}n_j\right)
}.
\]

Đây là một cận tổng hợp. Nó không yêu cầu mỗi lượt của vòng ngoài chỉ làm một bước di chuyển; một lượt có thể tiến nhiều vị trí, miễn là tổng độ dịch chuyển trên toàn chương trình vẫn bị chặn.

### 3.1. Một lượt có thể tốn nhiều, nhưng tổng vẫn nhỏ

Ví dụ, con trỏ **j** có thể tăng 100 vị trí trong lượt đầu tiên của vòng ngoài, rồi không tăng ở các lượt tiếp theo. Lượt đầu tiên tốn nhiều hơn các lượt còn lại, nhưng tổng số lần tiến vẫn không vượt quá \(n\).

Phân tích độ phức tạp cần xét tổng chi phí của toàn bộ quá trình, không chỉ chi phí lớn nhất của một lượt riêng lẻ.

### 3.2. Đếm cả lần kiểm tra điều kiện

Một vòng while thường kiểm tra điều kiện thêm một lần khi kết thúc. Nếu thân vòng lặp tăng con trỏ \(k\) lần, số lần kiểm tra điều kiện thường là \(k+1\).

Vì vậy, nếu con trỏ tăng tối đa \(n\) lần, số lần kiểm tra điều kiện cũng là \(O(n)\).

Trong vòng lặp lồng nhau, cần cộng thêm các lần kiểm tra ở mỗi lượt vòng ngoài. Nếu vòng ngoài chạy \(q\) lần, tổng số lần kiểm tra điều kiện trong ví dụ đơn giản có cận \(O(q+n)\), không phải chỉ \(O(n)\).

## 4. Ví dụ 1: Tìm cặp có tổng bằng x trong mảng đã sắp xếp

Cho mảng tăng dần \(a[0\ldots n-1]\). Ta cần tìm hai phần tử khác vị trí có tổng bằng \(x\).

Dùng hai con trỏ:

~~~python
def has_pair_sum(a, x):
    left = 0
    right = len(a) - 1

    while left < right:
        total = a[left] + a[right]

        if total == x:
            return True
        elif total < x:
            left += 1
        else:
            right -= 1

    return False
~~~

### 4.1. Vì sao mỗi bước loại bỏ được một phía?

Vì mảng tăng dần:

- Nếu \(a[left]+a[right]<x\), vì \(a[right]\) là phần tử lớn nhất còn lại, mọi cặp dùng **left** với một phần tử còn lại đều có tổng nhỏ hơn \(x\). Ta tăng **left**.
- Nếu \(a[left]+a[right]>x\), vì \(a[left]\) là phần tử nhỏ nhất còn lại, mọi cặp dùng **right** với một phần tử còn lại đều có tổng lớn hơn \(x\). Ta giảm **right**.
- Nếu bằng \(x\), ta đã tìm được cặp.

Tính đúng đắn dựa trên thứ tự tăng dần của mảng.

### 4.2. Đếm số lần tiến

Con trỏ **left** bắt đầu ở 0 và chỉ tăng. Nó có thể tăng tối đa \(n-1\) đơn vị.

Con trỏ **right** bắt đầu ở \(n-1\) và chỉ giảm. Nó có thể giảm tối đa \(n-1\) đơn vị.

Mỗi vòng lặp không kết thúc sớm đều làm ít nhất một trong hai con trỏ di chuyển. Tổng số lần di chuyển không vượt:

\[
(n-1)+(n-1)=2n-2.
\]

Vì mỗi vòng lặp có số phép toán hằng số:

\[
\boxed{T(n)=O(n)}.
\]

Bộ nhớ phụ chỉ gồm hai con trỏ và một biến tổng:

\[
\boxed{S(n)=O(1)}.
\]

Nếu thuật toán không tìm thấy cặp, nó vẫn kết thúc sau tối đa tuyến tính số bước.

## 5. Ví dụ 2: Cửa sổ trượt với hai con trỏ cùng tiến

Cho mảng các số không âm \(a[0\ldots n-1]\) và \(K\geq0\). Ta cần tìm độ dài lớn nhất của đoạn liên tiếp có tổng không vượt quá \(K\).

Dùng cửa sổ \([left,right]\):

~~~python
def longest_window(a, K):
    left = 0
    current_sum = 0
    best = 0

    for right in range(len(a)):
        current_sum += a[right]

        while current_sum > K:
            current_sum -= a[left]
            left += 1

        best = max(best, right - left + 1)

    return best
~~~

Điều kiện số không âm quan trọng cho tính đúng đắn của chiến lược cửa sổ trượt: khi mở rộng bên phải, tổng không giảm; khi thu hẹp bên trái, tổng không tăng. Nếu có số âm, thuật toán tham lam này không còn bảo đảm tìm được đoạn dài nhất.

### 5.1. Đếm tổng số lần tiến của right

Vòng for làm **right** đi qua mỗi vị trí đúng một lần:

\[
n
\]

lần thêm phần tử vào cửa sổ.

### 5.2. Đếm tổng số lần tiến của left

Vòng while có thể chạy nhiều lần trong một lượt của **right**. Tuy nhiên, mỗi lần chạy đều tăng **left** lên một đơn vị.

**left** bắt đầu ở 0 và không bao giờ giảm. Nó không thể vượt quá \(n\). Vì vậy, tổng số lần thực hiện thân vòng while không vượt quá \(n\).

### 5.3. Tổng thời gian

Tổng số lần thêm phần tử là \(n\). Tổng số lần loại phần tử là tối đa \(n\). Các phép cập nhật **best** và kiểm tra điều kiện đều có chi phí hằng số trên mỗi lượt.

Do đó:

\[
T(n)=O(n+n)=\boxed{O(n)}.
\]

Mặc dù có một vòng while nằm trong vòng for, tổng thời gian là tuyến tính vì mỗi phần tử được thêm vào cửa sổ tối đa một lần và loại ra tối đa một lần.

Bộ nhớ phụ là \(O(1)\).

## 6. Ví dụ 3: Trộn hai dãy đã sắp xếp

Cho hai dãy tăng dần \(A\) và \(B\), có độ dài lần lượt là \(n\) và \(m\). Ta muốn tạo dãy tăng dần chứa tất cả phần tử của hai dãy.

Dùng hai con trỏ **i** và **j**:

~~~python
def merge(A, B):
    i = 0
    j = 0
    result = []

    while i < len(A) and j < len(B):
        if A[i] <= B[j]:
            result.append(A[i])
            i += 1
        else:
            result.append(B[j])
            j += 1

    while i < len(A):
        result.append(A[i])
        i += 1

    while j < len(B):
        result.append(B[j])
        j += 1

    return result
~~~

Con trỏ **i** chỉ tăng trong phạm vi từ 0 đến \(n\). Con trỏ **j** chỉ tăng trong phạm vi từ 0 đến \(m\).

Tổng số lần tiến:

\[
\Delta i\leq n,\qquad
\Delta j\leq m.
\]

Trong vòng lặp chính, mỗi lượt ghi một phần tử và tăng đúng một con trỏ. Hai vòng lặp cuối chỉ ghi phần còn lại; tổng số phần tử được ghi là \(n+m\).

Vì vậy:

\[
\boxed{T(n,m)=\Theta(n+m)}.
\]

Nếu cần tạo mảng kết quả mới, bộ nhớ đầu ra là \(\Theta(n+m)\). Nếu tính bộ nhớ phụ không kể đầu ra, có thể chỉ cần \(O(1)\) biến điều khiển.

## 7. Ví dụ 4: Hai con trỏ trong vòng for

Một vòng for có thể điều khiển con trỏ thứ nhất, còn con trỏ thứ hai được giữ lại giữa các lượt:

~~~python
def count_less_pairs(A, B):
    j = 0
    count = 0

    for x in A:
        while j < len(B) and B[j] < x:
            j += 1
        count += j

    return count
~~~

Giả sử cả hai dãy đều tăng dần. Khi **x** tăng, số phần tử trong **B** nhỏ hơn **x** không giảm. Vì vậy, **j** có thể tiếp tục từ vị trí trước mà không cần quay lại đầu dãy **B**.

Với **A** dài \(n\), **B** dài \(m\):

- Vòng for chạy \(n\) lượt.
- **j** tăng tổng cộng tối đa \(m\) lần.
- Mỗi lượt ngoài có một số phép toán hằng số.

Do đó:

\[
\boxed{T(n,m)=O(n+m)}.
\]

Nếu đặt **j = 0** bên trong vòng for, mỗi lượt lại quét từ đầu dãy **B**, và thời gian có thể tăng lên \(O(nm)\).

## 8. Chứng minh hình thức bằng phương pháp cộng dồn

Một lời giải độ phức tạp nên nêu rõ đại lượng nào bị chặn. Giả sử thuật toán có:

- Một chỉ số ngoài **i** chạy từ 0 đến \(n\).
- Một con trỏ **j** nằm trong đoạn từ 0 đến \(m\).
- **i** tăng đơn điệu.
- **j** không giảm và không bị đặt lại.
- Mỗi lượt ngoài có chi phí hằng số, mỗi lần **j** tiến có chi phí hằng số.

Gọi \(q\) là số lượt của vòng ngoài và \(r\) là số lần con trỏ **j** tiến. Vì **i** chỉ đi qua \(n\) vị trí:

\[
q=O(n).
\]

Vì **j** chỉ tăng trong miền có \(m+1\) vị trí:

\[
r\leq m.
\]

Tổng thời gian có dạng:

\[
T(n,m)\leq c_1q+c_2r+c_3
\]

với các hằng số \(c_1,c_2,c_3\). Suy ra:

\[
T(n,m)=O(n+m).
\]

Đây là lập luận cộng dồn: thay vì lấy số lượt ngoài nhân với số bước tối đa có thể có của vòng trong, ta cộng số lượt ngoài thực tế với tổng số bước tiến của con trỏ.

### 8.1. Lập luận bằng thế năng

Ta cũng có thể dùng một hàm thế năng để diễn giải cùng giới hạn.

Với con trỏ **j** không giảm trong đoạn \([0,m]\), đặt:

\[
\Phi=m-j.
\]

Đây là số vị trí còn có thể tiến trước khi chạm biên phải. Mỗi lần **j** tăng một đơn vị, thế năng giảm một đơn vị. Ban đầu:

\[
\Phi_0\leq m,
\]

và thế năng luôn không âm. Vì thế, tổng số lần tăng **j** không thể vượt quá \(m\).

Nếu một lượt ngoài có chi phí hằng số, tổng chi phí ngoài là \(O(n)\), còn tổng chi phí tiến con trỏ là \(O(m)\). Tổng vẫn là \(O(n+m)\).

Đây là một cách nhìn gần với phân tích khấu hao: một lượt riêng có thể làm nhiều việc, nhưng lượng công việc được tích lũy bị giới hạn bởi ngân sách thế năng ban đầu.

## 9. Nhiều con trỏ và tổng giới hạn di chuyển

Giả sử thuật toán dùng các con trỏ \(p_1,\ldots,p_k\). Mỗi con trỏ \(p_i\) chỉ di chuyển một hướng trong miền có \(n_i+1\) vị trí.

Nếu mỗi lần tiến đơn vị có chi phí hằng số, tổng số bước tiến của con trỏ \(p_i\) không vượt \(n_i\). Cộng trên tất cả con trỏ:

\[
\sum_{i=1}^{k}\text{moves}(p_i)
\leq\sum_{i=1}^{k}n_i.
\]

Nếu mỗi lượt xử lý ngoài có chi phí \(O(1)\) và có \(q\) lượt:

\[
\boxed{
T=O\left(q+\sum_{i=1}^{k}n_i\right)
}.
\]

Ví dụ, thuật toán giao hai danh sách sự kiện đã sắp xếp có thể dùng hai con trỏ, mỗi con trỏ đi qua danh sách của mình tối đa một lần. Tổng thời gian tỷ lệ với tổng độ dài hai danh sách.

Nếu một thao tác di chuyển còn gọi hàm có chi phí \(O(\log n)\), không thể coi toàn bộ là \(O(1)\). Khi đó cần nhân hoặc cộng chi phí của thao tác thực tế. Giới hạn số lần tiến chỉ đếm số lần thao tác được gọi, không tự làm thao tác trở nên hằng số.

## 10. Khi nào lập luận con trỏ đơn điệu không còn đúng?

Điều kiện “không quay lại” phải đúng trên toàn bộ phạm vi được đếm. Có một số trường hợp dễ làm sai lập luận.

### 10.1. Đặt lại con trỏ ở mỗi lượt vòng ngoài

~~~python
for i in range(n):
    j = 0
    while j < n and a[j] < a[i]:
        j += 1
~~~

Mỗi lượt của **i** có thể làm **j** tiến đến gần \(n\), sau đó **j** được đặt lại về 0 ở lượt tiếp theo.

Tổng số lần tiến có thể là:

\[
n+n+\cdots+n=\Theta(n^2).
\]

Con trỏ chỉ đơn điệu bên trong từng lượt, nhưng không đơn điệu trên toàn bộ chương trình.

### 10.2. Con trỏ quay lui

~~~python
for i in range(n):
    j = n - 1
    while j >= 0:
        j -= 1
~~~

**j** đi từ phải sang trái trong từng lượt, nhưng bị đặt lại ở mỗi lượt ngoài. Tổng số bước là \(\Theta(n^2)\).

Nếu thuật toán có lúc tăng **j** trở lại sau khi giảm, con trỏ có thể đi qua cùng một vùng nhiều lần. Khi đó tổng độ dịch chuyển không còn bị chặn bởi độ dài miền chỉ số.

### 10.3. Con trỏ có thể dao động

~~~text
p = 0
while condition:
    if move_right:
        p += 1
    else:
        p -= 1
~~~

Chỉ biết **p** luôn nằm trong \([0,n]\) không đủ để kết luận tổng số bước là \(O(n)\). Con trỏ có thể đi qua lại nhiều lần trong cùng miền.

Muốn dùng tổng độ dịch chuyển telescoping, cần chứng minh các cập nhật không đổi hướng hoặc có một đại lượng khác giảm đơn điệu và bị chặn.

### 10.4. Con trỏ không di chuyển nhưng vòng lặp vẫn tiếp tục

Một vòng lặp có thể thực hiện nhiều lần mà không làm con trỏ tiến:

~~~text
while condition:
    if some_case:
        update_other_state()
    else:
        p += 1
~~~

Nếu **some_case** lặp lại nhiều lần mà không thay đổi điều kiện kết thúc, số lượt vòng lặp không được chặn chỉ bằng số lần tiến của **p**.

Cần chứng minh mọi lượt đều có tiến triển được tính vào một ngân sách hữu hạn, hoặc có một cận riêng cho các lượt không di chuyển con trỏ.

### 10.5. Con trỏ nhảy nhưng xử lý cả đoạn bị bỏ qua

Nếu **p** nhảy từ 10 đến 100 và thuật toán chỉ gán chỉ số, số phép cập nhật có thể là một. Nhưng nếu nó duyệt và xử lý từng phần tử từ 10 đến 99, công việc vẫn là 90 thao tác.

Đếm số lần gán con trỏ không thay thế được việc đếm công việc bên trong thao tác cập nhật.

## 11. Phân biệt số lần tiến, số lần kiểm tra và số phần tử xử lý

Ba đại lượng này có liên quan nhưng không đồng nhất.

| Đại lượng | Câu hỏi cần trả lời |
|---|---|
| Số lần tiến | Con trỏ thay đổi vị trí bao nhiêu lần? |
| Tổng độ dịch chuyển | Con trỏ đi qua tổng cộng bao nhiêu chỉ số? |
| Số lần kiểm tra | Điều kiện while hoặc if được đánh giá bao nhiêu lần? |
| Số phần tử xử lý | Thuật toán đọc, so sánh hoặc ghi bao nhiêu phần tử? |
| Số lần cập nhật khác | Các biến phụ được thay đổi bao nhiêu lần? |

Ví dụ trong merge hai dãy, mỗi lượt vòng lặp chính so sánh hai phần tử và tăng một con trỏ. Tổng số lượt so sánh bị chặn bởi \(n+m\), và tổng số phần tử được ghi cũng là \(n+m\).

Trong một thuật toán khác, con trỏ có thể nhảy qua nhiều phần tử mà không đọc chúng. Khi đó số lần tiến có thể nhỏ hơn số phần tử đã bỏ qua; ngược lại, một lần tiến có thể kích hoạt xử lý một đoạn dài. Cần gắn chi phí với đúng thao tác.

## 12. Một khuôn mẫu chứng minh cho vòng lặp lồng nhau

Khi gặp vòng for chứa while, có thể viết lời giải theo khuôn mẫu sau:

1. Xác định biến điều khiển vòng ngoài và số lượt tối đa của nó.
2. Xác định con trỏ của vòng trong và miền giá trị của con trỏ.
3. Chứng minh con trỏ chỉ đi theo một hướng trong toàn bộ vòng ngoài.
4. Tính tổng độ dịch chuyển tối đa từ vị trí đầu đến biên cuối.
5. Xác định mỗi lần tiến có chi phí bao nhiêu.
6. Đếm số lần kiểm tra điều kiện, kể cả lần kiểm tra cuối.
7. Cộng chi phí vòng ngoài, di chuyển con trỏ và các thao tác phụ.
8. Kiểm tra xem có thao tác đặt lại, quay lui hoặc lặp mà không tiến triển không.

Một đoạn chứng minh ngắn có thể viết:

> Vòng ngoài chạy tối đa \(n\) lần. Con trỏ **j** bắt đầu tại 0, chỉ tăng và luôn nhỏ hơn hoặc bằng \(m\), nên tổng số lần tăng **j** không vượt quá \(m\). Mỗi lượt vòng ngoài và mỗi lần tăng **j** thực hiện \(O(1)\) công việc. Vì vậy tổng thời gian là \(O(n+m)\).

Cách viết này nêu rõ cả giới hạn vòng ngoài lẫn giới hạn tổng số lần tiến của vòng trong.

## 13. Những lỗi thường gặp

- **Nhân số lượt của hai vòng lặp một cách máy móc.** Cần kiểm tra con trỏ trong có được giữ lại giữa các lượt ngoài không.
- **Chỉ xét tính đơn điệu trong một vòng lặp.** Con trỏ phải không quay lại trong toàn bộ phạm vi đang phân tích.
- **Bỏ qua thao tác đặt lại.** Gán con trỏ về đầu dãy ở mỗi lượt có thể làm tổng số lần tiến tăng lên bậc hai.
- **Đồng nhất độ sâu với tổng số lần tiến.** Một vòng ngoài có thể có nhiều lượt nhưng con trỏ trong chỉ tiến một lần; cũng có thể ngược lại.
- **Quên lần kiểm tra điều kiện cuối.** Số lần kiểm tra thường nhiều hơn số lần thân while chạy một đơn vị.
- **Đếm số lần gán mà không đếm phần tử được xử lý.** Một lần nhảy có thể bỏ qua hoặc xử lý cả một đoạn.
- **Cho rằng con trỏ nằm trong miền hữu hạn thì tổng bước là tuyến tính.** Con trỏ có thể dao động hoặc bị đặt lại nhiều lần.
- **Bỏ qua chi phí thao tác bên trong.** Nếu mỗi lần tiến gọi tìm kiếm nhị phân hoặc thao tác cây, cần tính chi phí đó.
- **Dùng lập luận độ phức tạp để kết luận tính đúng đắn.** Tính đơn điệu giúp đếm công việc; điều kiện của bài toán vẫn phải chứng minh riêng.

## 14. Câu hỏi tự kiểm tra

1. Con trỏ đơn điệu là gì? Một con trỏ đi từ phải sang trái có thể đơn điệu không?
2. Vì sao tổng \(\sum_{t=1}^{k}(p_t-p_{t-1})\) rút gọn thành \(p_k-p_0\)?
3. Nếu con trỏ **j** bắt đầu ở 0, chỉ tăng và không vượt \(m\), tổng số lần tiến tối đa là bao nhiêu?
4. Vì sao vòng for chứa while trong ví dụ mục 2 có thể chạy \(O(n)\) thay vì \(O(n^2)\)?
5. Trong thuật toán cửa sổ trượt, vì sao tổng số lần tăng **left** không vượt \(n\)?
6. Với merge hai dãy dài \(n\) và \(m\), tổng số lần tiến của hai con trỏ bị chặn bởi bao nhiêu?
7. Vì sao đặt lại con trỏ về 0 ở đầu mỗi lượt vòng ngoài làm mất lập luận tuyến tính?
8. Nếu một vòng while có nhiều lượt không làm con trỏ tiến, cần chứng minh thêm điều gì?
9. Số lần tiến khác số lần kiểm tra điều kiện như thế nào?
10. Khi một lần cập nhật con trỏ nhảy qua nhiều vị trí, cần đếm thêm loại công việc nào?
11. Vì sao tính đơn điệu không tự chứng minh thuật toán cửa sổ trượt là đúng khi mảng có số âm?
12. Hãy viết một chứng minh \(O(n+m)\) cho vòng ngoài chạy \(n\) lượt và con trỏ trong chỉ tăng tối đa \(m\) đơn vị.

Con trỏ không quay lại giúp ta thay phép nhân cận số vòng lặp bằng phép cộng tổng quãng đường đã đi. Khi chứng minh được mỗi con trỏ chỉ tiến qua miền chỉ số hữu hạn một lần, đồng thời tính đủ các lượt kiểm tra và công việc phụ, ta có thể phân tích chính xác nhiều vòng lặp lồng nhau với thời gian tuyến tính theo tổng kích thước dữ liệu.


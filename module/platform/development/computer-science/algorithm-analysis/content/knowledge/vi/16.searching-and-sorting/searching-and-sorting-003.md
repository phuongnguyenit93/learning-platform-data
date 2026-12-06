# Chèn vào mảng đã sắp xếp và chi phí dịch chuyển

Mảng đã sắp xếp giúp tìm vị trí của một khóa hiệu quả và đọc phần tử theo chỉ số trong thời gian hằng số. Tuy nhiên, khi cần chèn một phần tử vào giữa mảng, các phần tử phía sau vị trí chèn phải dịch sang phải để tạo ô trống. Vì vậy, chi phí chèn không chỉ phụ thuộc vào việc tìm vị trí mà còn phụ thuộc vào số phần tử phải di chuyển.

Nếu dùng tìm kiếm nhị phân, ta có thể tìm vị trí trong \(O(\log n)\) phép so sánh. Nhưng với mảng lưu liên tiếp, việc mở chỗ ở vị trí bất kỳ vẫn có thể cần \(O(n)\) lần dịch chuyển. Đây là ví dụ điển hình cho việc một thao tác có nhiều thành phần chi phí khác nhau: tìm kiếm, di chuyển dữ liệu và cập nhật kích thước hoặc dung lượng lưu trữ.

Bài học này phân tích cách chèn vào mảng tăng dần, cách chọn vị trí khi có khóa trùng, số lần dịch chuyển chính xác, các trường hợp tốt và xấu, tác động của mảng động, và chi phí của nhiều lần chèn. Qua đó, ta có thể đánh giá khi nào mảng đã sắp xếp là lựa chọn phù hợp và khi nào cần cấu trúc dữ liệu khác.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả điều kiện để một mảng tiếp tục được sắp xếp sau khi chèn.
- Xác định vị trí chèn trong mảng tăng dần bằng tìm kiếm tuyến tính hoặc tìm kiếm nhị phân.
- Phân biệt vị trí chèn trước các khóa bằng nhau và sau các khóa bằng nhau.
- Viết thuật toán dịch chuyển phần tử theo thứ tự an toàn để không ghi đè dữ liệu.
- Tính chính xác số phần tử phải dịch khi chèn tại một vị trí cho trước.
- Phân tích riêng số phép so sánh và số lần ghi hoặc di chuyển phần tử.
- Giải thích vì sao tìm kiếm nhị phân không làm cho việc chèn giữa mảng trở thành \(O(\log n)\).
- Đánh giá chi phí tốt nhất, xấu nhất và kỳ vọng theo vị trí chèn.
- Phân tích nhiều lần chèn và liên hệ với insertion sort.
- So sánh chèn trong mảng với các cấu trúc dữ liệu hỗ trợ cập nhật thường xuyên.

## 2. Mảng đã sắp xếp và vị trí chèn

Xét mảng tăng dần:

\[
A=[2,5,8,12,17].
\]

Ta muốn chèn khóa \(10\). Để mảng tiếp tục tăng dần, phần tử mới phải nằm sau 8 và trước 12.

Vị trí chèn theo chỉ số bắt đầu từ 0 là:

\[
p=3.
\]

Trước khi ghi 10 vào vị trí 3, ta phải tạo một ô trống bằng cách dịch các phần tử từ vị trí 3 trở đi sang phải:

\[
[2,5,8,12,17]
\]

\[
\Downarrow
\]

\[
[2,5,8,\_,12,17]
\]

\[
\Downarrow
\]

\[
[2,5,8,10,12,17].
\]

Mảng kết quả vẫn tăng dần.

### 2.1. Định nghĩa vị trí chèn

Với mảng \(A\) có \(n\) phần tử và khóa mới \(x\), ta tìm một vị trí \(p\) thỏa:

\[
0\le p\le n.
\]

Mọi phần tử trước \(p\) phải đứng trước \(x\) theo quy tắc thứ tự; mọi phần tử từ \(p\) trở đi phải đứng sau \(x\).

Có hai quy ước thường dùng khi mảng có phần tử bằng \(x\):

- **lower bound:** vị trí đầu tiên có giá trị lớn hơn hoặc bằng \(x\). Chèn tại đây sẽ đặt phần tử mới trước các phần tử bằng nó.
- **upper bound:** vị trí đầu tiên có giá trị lớn hơn \(x\). Chèn tại đây sẽ đặt phần tử mới sau tất cả phần tử bằng nó.

Nếu các phần tử bằng nhau cần giữ thứ tự đến trước, upper bound thường phù hợp: phần tử mới được đặt sau những phần tử cùng khóa đã có.

### 2.2. Ví dụ với khóa trùng

Cho:

\[
A=[1,3,3,3,7].
\]

Nếu chèn \(3\):

- lower bound trả về \(p=1\), tức chèn trước cả ba số 3.
- upper bound trả về \(p=4\), tức chèn sau cả ba số 3.

Cả hai kết quả đều giữ mảng không giảm. Khác biệt nằm ở thứ tự tương đối của các phần tử có cùng khóa.

Nếu phần tử chứa thêm thông tin như thời điểm đến hoặc mã tác vụ, lựa chọn vị trí trước hay sau các khóa bằng nhau có thể ảnh hưởng đến tính ổn định của ứng dụng.

## 3. Hai phần chi phí của thao tác chèn

Một thao tác chèn vào mảng đã sắp xếp thường gồm hai giai đoạn:

1. Tìm vị trí \(p\) phù hợp.
2. Dịch chuyển phần tử từ cuối mảng về vị trí \(p\), rồi ghi \(x\) vào ô trống.

Gọi:

- \(n\): số phần tử trước khi chèn.
- \(p\): vị trí chèn, với \(0\le p\le n\).
- \(C_{\text{search}}(n)\): chi phí tìm vị trí.
- \(C_{\text{shift}}(n,p)\): chi phí dịch chuyển.

Khi mảng có đủ dung lượng, tổng thời gian có dạng:

\[
T_{\text{insert}}(n,p)
=
C_{\text{search}}(n)
+
C_{\text{shift}}(n,p)
+
O(1).
\]

Số phần tử nằm từ \(p\) đến \(n-1\) là:

\[
n-p.
\]

Tất cả các phần tử đó phải dịch sang phải một vị trí. Do đó:

\[
\boxed{\text{Số phần tử phải dịch}=n-p}
\]

nếu mỗi lần di chuyển một phần tử có chi phí hằng số. Với \(p<n\), thời gian của vòng dịch là \(\Theta(n-p)\); nếu \(p=n\), vòng dịch không thực hiện lần nào.

Số lần ghi do dịch chuyển là \(n-p\), sau đó còn một lần ghi khóa mới vào vị trí \(p\). Tổng số lần ghi phần tử là:

\[
(n-p)+1.
\]

### 3.1. Trường hợp chèn cuối

Nếu \(p=n\), không có phần tử nào đứng sau:

\[
n-p=0.
\]

Ta chỉ cần ghi phần tử mới vào cuối. Chi phí dịch chuyển là \(O(1)\), chưa kể chi phí tìm vị trí và khả năng mở rộng mảng.

### 3.2. Trường hợp chèn đầu

Nếu \(p=0\), tất cả \(n\) phần tử hiện có phải dịch sang phải:

\[
n-p=n.
\]

Chi phí dịch chuyển là:

\[
\Theta(n).
\]

Đây là trường hợp tốn nhiều di chuyển nhất đối với một lần chèn vào mảng có \(n\) phần tử.

### 3.3. Trường hợp chèn giữa

Nếu \(p\approx n/2\), số phần tử phải dịch xấp xỉ:

\[
n-\frac n2=\frac n2.
\]

Vì vậy chi phí vẫn là:

\[
\Theta(n).
\]

Một hằng số nhỏ hơn trước \(n\) không làm thay đổi bậc tiệm cận.

## 4. Tìm vị trí bằng tìm kiếm tuyến tính

Với mảng tăng dần, có thể duyệt từ trái sang phải cho đến khi gặp phần tử không còn nhỏ hơn khóa mới.

Để chèn sau các khóa bằng nhau, ta tìm upper bound:

~~~text
upper_bound_linear(A, x):
    i = 0

    while i < length(A) and A[i] <= x:
        i = i + 1

    return i
~~~

Nếu cần chèn trước các khóa bằng nhau, thay điều kiện \(A[i]\le x\) bằng \(A[i]<x\). Khi đó thuật toán tìm lower bound.

### 4.1. Chi phí tìm kiếm tuyến tính

Nếu vị trí chèn là \(p\), thuật toán thường phải kiểm tra khoảng \(p+1\) phần tử khi \(p<n\), hoặc \(n\) phần tử nếu \(p=n\).

Do đó:

\[
C_{\text{search-linear}}(n,p)=O(p+1)
\]

và cận xấu nhất là:

\[
O(n).
\]

Nếu khóa mới nhỏ hơn phần tử đầu, ta có thể dừng sau lần so sánh đầu tiên. Nếu khóa mới lớn hơn hoặc bằng mọi phần tử, ta phải đi hết mảng.

### 4.2. Tổng chi phí khi dùng tìm kiếm tuyến tính

Khi chèn tại \(p\), phần dịch chuyển cần \(\Theta(n-p)\) lần ghi. Phần tìm kiếm cần tối đa \(O(p+1)\) phép so sánh.

Với cách quét từ trái sang phải:

\[
T(n,p)=O(p+1+n-p+1)=O(n+1).
\]

Trong trường hợp thông thường mà phải tìm vị trí bằng cách quét và dịch chuyển trong mảng, tổng thời gian là \(O(n)\). Ngay cả khi chèn ở đầu và chỉ cần một phép so sánh, ta vẫn phải dịch \(n\) phần tử.

Tìm kiếm tuyến tính đơn giản, không cần giả định về truy cập ngẫu nhiên ngoài việc đọc tuần tự, nhưng có thể dùng nhiều phép so sánh hơn tìm kiếm nhị phân.

## 5. Tìm vị trí bằng tìm kiếm nhị phân

Vì mảng đã sắp xếp, ta có thể dùng tìm kiếm nhị phân để tìm lower bound hoặc upper bound trong:

\[
O(\log n)
\]

phép so sánh.

Phiên bản upper bound:

~~~text
upper_bound(A, n, x):
    lo = 0
    hi = n

    while lo < hi:
        mid = lo + (hi - lo) // 2

        if A[mid] <= x:
            lo = mid + 1
        else:
            hi = mid

    return lo
~~~

Sau vòng lặp, lo là vị trí đầu tiên có giá trị lớn hơn \(x\), hoặc bằng \(n\) nếu mọi phần tử không lớn hơn \(x\).

Phiên bản lower bound chỉ khác điều kiện:

~~~text
lower_bound(A, n, x):
    lo = 0
    hi = n

    while lo < hi:
        mid = lo + (hi - lo) // 2

        if A[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo
~~~

### 5.1. Vì sao tìm kiếm nhị phân không giải quyết chi phí dịch chuyển?

Tìm kiếm nhị phân xác định vị trí \(p\) mà không cần duyệt tuần tự mọi phần tử. Nhưng mảng vẫn lưu phần tử liên tiếp theo chỉ số.

Nếu \(p=2\) và \(n=1000\), các phần tử ở vị trí 2 đến 999 phải chuyển sang vị trí kế tiếp để tạo ô trống. Tìm vị trí nhanh không loại bỏ được yêu cầu bảo toàn thứ tự và tính liên tục của mảng.

Do đó:

\[
T(n,p)=O(\log n+n-p+1).
\]

Trong trường hợp xấu nhất \(p=0\):

\[
T(n,0)=O(\log n)+\Theta(n)=\Theta(n).
\]

Vì vậy, chèn vào vị trí bất kỳ trong mảng đã sắp xếp vẫn có thời gian xấu nhất tuyến tính, ngay cả khi dùng tìm kiếm nhị phân.

### 5.2. Khi tìm kiếm nhị phân có ích

Tìm kiếm nhị phân có ích khi:

- Số phép so sánh là chi phí đáng kể.
- Khóa là đối tượng lớn hoặc phép so sánh tốn nhiều thời gian.
- Phần tử thường được chèn gần cuối nên số dịch chuyển nhỏ.
- Cần tìm nhiều vị trí trong mảng nhưng chưa chắc phải dịch chuyển sau mỗi lần tìm.
- Muốn tách riêng chi phí định vị khỏi chi phí cập nhật.

Nếu chi phí di chuyển dữ liệu chi phối, giảm số phép so sánh từ \(O(n)\) xuống \(O(\log n)\) có thể không thay đổi bậc tổng thể.

## 6. Thuật toán chèn hoàn chỉnh

Giả sử mảng tăng dần, có dung lượng ít nhất \(n+1\), và muốn chèn sau các khóa bằng nhau để giữ thứ tự đến.

~~~text
insert_sorted(A, n, capacity, x):
    if n == capacity:
        report no free capacity

    p = upper_bound(A, n, x)

    for j = n down to p + 1:
        A[j] = A[j - 1]

    A[p] = x
    n = n + 1

    return n
~~~

Trong mã giả, upper_bound(A, n, x) tìm trên đoạn n phần tử đang dùng, tức đoạn nửa mở [0, n); nếu n bằng 0, hàm trả về 0. capacity là số ô có thể lưu. Nếu mảng đã đầy, cần cấp phát mảng lớn hơn hoặc báo không thể chèn theo hợp đồng của cấu trúc.

### 6.1. Vì sao dịch từ phải sang trái?

Giả sử muốn mở chỗ tại vị trí \(p\). Nếu dịch từ trái sang phải, khi ghi \(A[p+1]=A[p]\), phần tử cũ ở \(p+1\) có thể bị ghi đè trước khi được sao chép.

Dịch từ cuối về đầu tránh vấn đề đó:

\[
A[n]\leftarrow A[n-1],
\]

\[
A[n-1]\leftarrow A[n-2],
\]

và tiếp tục cho đến:

\[
A[p+1]\leftarrow A[p].
\]

Sau khi dịch xong, vị trí \(p\) được ghi khóa mới.

Một hàm thư viện như memmove có thể thực hiện dịch chuyển vùng nhớ chồng lấp an toàn. memcpy không được dùng cho hai vùng chồng lấp nếu hợp đồng của nó không cho phép điều đó.

### 6.2. Bất biến của vòng dịch chuyển

Khi dịch từ phải sang trái, trước mỗi bước tại chỉ số \(j\):

- Các phần tử có chỉ số lớn hơn \(j\) đã được chuyển sang phải một vị trí.
- Các phần tử ở chỉ số nhỏ hơn hoặc bằng \(j\) chưa bị ghi đè.
- Phần tử gốc ở \(j-1\) vẫn còn để sao chép sang \(j\).

Khi vòng lặp kết thúc, mọi phần tử cũ trong đoạn \([p,n-1]\) đã được bảo toàn ở đoạn \([p+1,n]\). Vị trí \(p\) trống và có thể nhận \(x\).

## 7. Phân tích số phép so sánh và số lần dịch chuyển

Không nên gộp mọi thao tác thành một con số mà không chỉ rõ loại chi phí. Với tìm kiếm nhị phân và mảng có đủ dung lượng, ta có thể tách:

| Thành phần | Số thao tác theo bậc |
|---|---:|
| Tìm vị trí bằng binary search | \(O(\log n)\) phép so sánh |
| Dịch đoạn hậu tố | \(n-p\) lần di chuyển |
| Ghi phần tử mới | 1 lần ghi |
| Cập nhật kích thước | \(O(1)\) |

Tổng thời gian:

\[
T(n,p)=O(\log n+n-p+1).
\]

Nếu tính riêng số lần ghi dữ liệu phần tử:

\[
W(n,p)=n-p+1.
\]

Nếu dùng tìm kiếm tuyến tính từ đầu, số phép so sánh phụ thuộc vị trí và có cận xấu nhất \(O(n)\). Dù vậy, số lần dịch chuyển vẫn chính xác là \(n-p\).

### 7.1. Ví dụ định lượng

Mảng có \(n=8\) phần tử, chèn vào vị trí \(p=3\).

Các phần tử ở chỉ số 3, 4, 5, 6, 7 phải dịch sang phải:

\[
n-p=8-3=5.
\]

Có 5 lần di chuyển và một lần ghi khóa mới. Nếu tìm vị trí bằng tìm kiếm nhị phân, phần tìm kiếm chỉ cần \(O(\log 8)\) phép so sánh.

### 7.2. Chi phí theo vị trí

| Vị trí chèn | Số phần tử dịch chuyển | Chi phí dịch |
|---|---:|---:|
| Đầu, \(p=0\) | \(n\) | \(\Theta(n)\) |
| Khoảng một phần tư, \(p\approx n/4\) | \(\approx 3n/4\) | \(\Theta(n)\) |
| Giữa, \(p\approx n/2\) | \(\approx n/2\) | \(\Theta(n)\) |
| Cuối, \(p=n\) | 0 | Không có vòng dịch |

Điều quyết định là độ dài hậu tố phải dịch chuyển, không phải chỉ số \(p\) đứng riêng lẻ.

## 8. Trường hợp tốt nhất, xấu nhất và trung bình

### 8.1. Trường hợp tốt nhất

Nếu khóa mới lớn hơn hoặc bằng mọi khóa hiện có và quy ước chèn sau các khóa bằng nhau, vị trí chèn là:

\[
p=n.
\]

Không cần dịch chuyển phần tử nào. Nếu ta chỉ cần kiểm tra phần tử cuối để xác nhận có thể nối thêm, thao tác có thể mất \(O(1)\) thời gian khi mảng có sẵn dung lượng.

Nếu vẫn dùng tìm kiếm nhị phân để tìm upper bound, phần tìm kiếm là \(O(\log n)\), dù số dịch chuyển bằng 0.

### 8.2. Trường hợp xấu nhất

Nếu khóa mới nhỏ hơn mọi phần tử, vị trí chèn là \(p=0\). Ta phải dịch toàn bộ \(n\) phần tử:

\[
T_{\text{shift}}(n)=\Theta(n).
\]

Tìm kiếm nhị phân chỉ mất \(O(\log n)\), nên tổng vẫn là:

\[
T_{\text{worst}}(n)=\Theta(n).
\]

### 8.3. Trường hợp kỳ vọng khi vị trí đều

Giả sử vị trí chèn \(p\) phân bố đều trên các giá trị \(0,1,\ldots,n\). Số phần tử dịch chuyển kỳ vọng là:

\[
\begin{aligned}
\mathbb E[n-p]
&=\frac{1}{n+1}\sum_{p=0}^{n}(n-p)\\
&=\frac{1}{n+1}\sum_{r=0}^{n}r\\
&=\frac{n}{2}.
\end{aligned}
\]

Do đó số lần dịch chuyển kỳ vọng là:

\[
\Theta(n).
\]

Nếu khóa mới có thứ hạng đều trong một tập khóa phân biệt và vị trí chèn có thể ở bất kỳ khoảng nào với xác suất như nhau, kết quả này mô tả chi phí dịch chuyển trung bình theo mô hình đó.

Không nên mặc định mọi ứng dụng có vị trí chèn đều. Nếu dữ liệu thường tăng dần, phần tử mới có thể thường được thêm cuối. Nếu dữ liệu thường giảm dần, vị trí đầu có thể xuất hiện liên tục.

## 9. Nhiều lần chèn vào cùng một mảng

Chi phí một lần chèn có thể nhỏ hoặc lớn tùy vị trí. Khi thực hiện nhiều lần, tổng số dịch chuyển là tổng các độ dài hậu tố.

Giả sử ban đầu có \(n_0\) phần tử. Ở lần chèn thứ \(t\), mảng hiện có \(n_t\) phần tử và vị trí chèn là \(p_t\). Số lần dịch chuyển là:

\[
M_t=n_t-p_t.
\]

Sau \(k\) lần chèn, tổng số lần dịch chuyển:

\[
\boxed{M=\sum_{t=1}^{k}(n_t-p_t)}.
\]

Công thức này cho phép phân tích theo phân bố vị trí thực tế thay vì giả định mỗi lần chèn có cùng chi phí.

### 9.1. Chèn luôn ở cuối

Nếu các khóa mới đến theo thứ tự không giảm và ta chèn sau các khóa bằng nhau, mỗi phần tử mới có thể được nối vào cuối.

Khi đó:

\[
p_t=n_t,\qquad M_t=0.
\]

Tổng số dịch chuyển bằng 0. Nếu kiểm tra phần tử cuối để xác nhận thứ tự, mỗi lần chèn chỉ cần số phép so sánh hằng số. Nếu luôn tìm vị trí bằng binary search, phần tìm kiếm vẫn là \(O(\log n_t)\).

### 9.2. Chèn luôn ở đầu

Nếu mỗi khóa mới nhỏ hơn mọi khóa đang có, lần chèn thứ nhất dịch \(n_0\) phần tử, lần thứ hai dịch \(n_0+1\), và cứ tiếp tục.

Sau \(k\) lần chèn:

\[
\begin{aligned}
M
&=n_0+(n_0+1)+\cdots+(n_0+k-1)\\
&=kn_0+\frac{k(k-1)}2.
\end{aligned}
\]

Nếu \(k=\Theta(n_0)\), tổng dịch chuyển là:

\[
\Theta(n_0^2).
\]

Đây là một trong các tình huống khiến chèn lặp vào đầu mảng trở nên tốn kém.

### 9.3. Chèn ở vị trí ngẫu nhiên

Nếu vị trí chèn mỗi lần phân bố gần đều trong mảng hiện tại, số dịch chuyển kỳ vọng ở lần \(t\) xấp xỉ \(n_t/2\).

Với \(k\) lần chèn:

\[
\mathbb E[M]
\approx
\frac12\sum_{t=0}^{k-1}(n_0+t)
=
\frac{kn_0}{2}+\frac{k(k-1)}4.
\]

Nếu \(k\) cùng bậc với \(n_0\), kỳ vọng tổng dịch chuyển là \(\Theta(n_0^2)\).

Kết quả này phụ thuộc giả định vị trí gần đều. Một ứng dụng có phân bố khóa lệch có thể có chi phí khác đáng kể.

## 10. Liên hệ với insertion sort

Insertion sort duy trì một đoạn đầu mảng đã được sắp xếp. Mỗi vòng lặp lấy phần tử tiếp theo, tìm vị trí của nó trong đoạn đã sắp xếp, dịch các phần tử lớn hơn sang phải rồi chèn phần tử vào ô trống.

Đây chính là thao tác chèn vào mảng đã sắp xếp được lặp lại nhiều lần.

~~~text
insertion_sort(A):
    for i = 1 to length(A) - 1:
        x = A[i]
        j = i - 1

        while j >= 0 and A[j] > x:
            A[j + 1] = A[j]
            j = j - 1

        A[j + 1] = x
~~~

### 10.1. Mảng đã tăng dần

Nếu đầu vào đã tăng dần, vòng lặp while không dịch phần tử nào. Mỗi vòng chỉ cần một phép so sánh để phát hiện phần tử trước không lớn hơn khóa mới.

Tổng thời gian:

\[
\Theta(n).
\]

### 10.2. Mảng giảm dần

Nếu đầu vào giảm dần, mỗi phần tử mới phải đi về đầu đoạn đã sắp xếp. Ở vòng thứ \(i\), có thể dịch \(i\) phần tử.

Tổng số lần dịch chuyển:

\[
1+2+\cdots+(n-1)
=
\frac{n(n-1)}2
=
\Theta(n^2).
\]

Vì vậy insertion sort có thời gian xấu nhất \(\Theta(n^2)\).

### 10.3. Dùng tìm kiếm nhị phân trong insertion sort

Có thể dùng binary search để tìm vị trí chèn trong đoạn đã sắp xếp. Khi đó số phép so sánh giảm xuống:

\[
O(n\log n)
\]

cho toàn bộ quá trình tìm vị trí.

Nhưng các phần tử vẫn phải dịch chuyển. Trong trường hợp xấu, tổng số lần dịch vẫn là:

\[
\Theta(n^2).
\]

Do đó binary insertion sort có thể giảm số phép so sánh nhưng không làm giảm bậc chi phí dịch chuyển của mảng.

## 11. Dung lượng mảng và chi phí cấp phát lại

Mảng đã sắp xếp cần có một ô trống để chèn. Nếu mảng có dung lượng capacity lớn hơn số phần tử hiện tại \(n\), ta có thể dịch chuyển trong vùng nhớ đã cấp phát.

Nếu:

\[
n=\text{capacity},
\]

mảng không còn chỗ. Cần cấp phát vùng nhớ lớn hơn, sao chép các phần tử hiện có rồi thực hiện chèn.

### 11.1. Chi phí một lần mở rộng

Nếu phải cấp phát mảng mới và sao chép \(n\) phần tử, chi phí mở rộng là:

\[
\Theta(n).
\]

Sau đó, nếu chèn tại vị trí \(p\), còn cần dịch chuyển \(n-p\) phần tử trong mảng mới. Tổng vẫn là \(O(n)\).

### 11.2. Mảng động và chi phí khấu hao

Mảng động thường tăng dung lượng theo một hệ số cố định, chẳng hạn nhân đôi, khi hết chỗ. Một lần chèn làm mở rộng có thể tốn \(\Theta(n)\), nhưng số lần mở rộng trong một chuỗi thao tác dài là thưa.

Với chiến lược tăng dung lượng hình học, chi phí thêm vào cuối có thể là \(O(1)\) khấu hao trên mỗi lần thêm.

Tuy nhiên, cần phân biệt hai loại chi phí:

- **Mở rộng dung lượng:** chi phí sao chép do hết chỗ.
- **Dịch chuyển để chèn vào giữa:** chi phí do phải tạo khoảng trống tại vị trí \(p\).

Khấu hao chi phí mở rộng không loại bỏ chi phí dịch chuyển hậu tố. Nếu chèn vào đầu hoặc giữa mảng, số phần tử phải dịch vẫn là \(n-p\).

## 12. Mảng và các cấu trúc dữ liệu khác

Mảng đã sắp xếp có ưu điểm tìm kiếm nhanh và truy cập theo chỉ số \(O(1)\), nhưng chèn ở giữa tốn thời gian tuyến tính.

Việc chọn cấu trúc dữ liệu nên dựa trên tỷ lệ thao tác:

| Cấu trúc | Tìm kiếm | Chèn | Truy cập theo chỉ số |
|---|---:|---:|---:|
| Mảng đã sắp xếp | \(O(\log n)\) | \(O(n)\) do dịch chuyển | \(O(1)\) |
| Danh sách liên kết đã sắp xếp | \(O(n)\) | \(O(1)\) sau khi tìm vị trí | \(O(n)\) |
| Cây tìm kiếm cân bằng | \(O(\log n)\) | \(O(\log n)\) | Thường không phải \(O(1)\) |
| Bảng băm | \(O(1)\) kỳ vọng cho tra cứu khóa | \(O(1)\) kỳ vọng | Không duy trì thứ tự |

Các cận trong bảng là mô hình điển hình và phụ thuộc cách cài đặt.

### 12.1. Khi mảng đã sắp xếp phù hợp

Mảng đã sắp xếp phù hợp khi:

- Số lần tìm kiếm lớn hơn nhiều số lần chèn hoặc xóa.
- Dữ liệu thường được xây dựng một lần rồi đọc nhiều lần.
- Truy cập theo chỉ số và tính liên tục bộ nhớ quan trọng.
- Phần tử mới thường được thêm cuối.
- Có thể gom nhiều thay đổi rồi cập nhật theo lô.

### 12.2. Khi nên dùng cấu trúc khác

Nếu cần chèn và xóa ở vị trí bất kỳ thường xuyên, cây tìm kiếm cân bằng có thể phù hợp hơn vì duy trì thứ tự mà không dịch toàn bộ hậu tố.

Danh sách liên kết có thao tác nối hoặc chèn cục bộ \(O(1)\) khi đã có con trỏ tới vị trí, nhưng tìm vị trí vẫn \(O(n)\), và truy cập theo chỉ số chậm.

Không có cấu trúc nào thắng trên mọi loại thao tác. Hãy phân tích tổng khối lượng tìm kiếm, chèn, xóa, duyệt và yêu cầu bộ nhớ.

## 13. Chèn nhiều phần tử theo lô

Nếu cần thêm nhiều phần tử vào một mảng đã sắp xếp, chèn từng phần tử có thể lặp lại nhiều lần việc dịch chuyển.

Giả sử có mảng đã sắp xếp kích thước \(n\) và một lô mới gồm \(k\) phần tử.

Nếu chèn lần lượt, chi phí dịch chuyển có thể đạt:

\[
O(kn+k^2)
\]

trong trường hợp xấu, tùy thứ tự các khóa mới và vị trí chèn.

Nếu lô mới cũng đã được sắp xếp, ta có thể tạo mảng kết quả bằng cách trộn hai dãy:

~~~text
merge_sorted(A, B):
    i = 0
    j = 0
    C = empty array

    while i < length(A) and j < length(B):
        if A[i] <= B[j]:
            append A[i] to C
            i = i + 1
        else:
            append B[j] to C
            j = j + 1

    append remaining elements of A to C
    append remaining elements of B to C

    return C
~~~

Mỗi phần tử của hai mảng được đưa vào kết quả một lần. Do đó:

\[
T_{\text{merge}}(n,k)=\Theta(n+k).
\]

Cách trộn cần thêm mảng kết quả kích thước \(n+k\), nhưng tránh dịch chuyển lặp đi lặp lại. Nếu lô mới chưa sắp xếp, có thể sắp xếp lô trước rồi trộn; chi phí sắp xếp lô cần được cộng thêm.

## 14. Cận dưới của việc chèn vào mảng liên tiếp

Với biểu diễn mảng liên tiếp, nếu chèn một phần tử vào vị trí \(p\), mọi phần tử cũ từ \(p\) đến \(n-1\) phải xuất hiện ở vị trí mới lớn hơn một đơn vị để giữ nguyên thứ tự và không ghi đè dữ liệu.

Có \(n-p\) phần tử trong đoạn này. Nếu mô hình tính chi phí theo số lần ghi từng phần tử, cần ít nhất:

\[
\Omega(n-p)
\]

lần ghi hoặc di chuyển.

Thuật toán dịch hậu tố thực hiện đúng \(n-p\) lần di chuyển, nên đạt cận chặt:

\[
\boxed{\text{Số lần ghi do dịch}=n-p}.
\]

Với \(p<n\), chi phí dịch chuyển là \(\Theta(n-p)\); ở \(p=n\), không có phần tử nào phải dịch. Ở vị trí đầu, chi phí là \(\Theta(n)\). Tìm kiếm nhị phân chỉ tối ưu thành phần tìm vị trí; nó không thể loại bỏ cận dưới do biểu diễn liên tiếp áp đặt.

Cận dưới này giả định ta phải duy trì mảng liên tiếp theo thứ tự và tính chi phí di chuyển từng phần tử. Nếu thay đổi biểu diễn, dùng vùng trống, cây hoặc cấu trúc phân đoạn, bài toán và mô hình chi phí sẽ khác.

## 15. Quy trình phân tích thao tác chèn

Khi phân tích một thao tác chèn vào mảng đã sắp xếp, hãy thực hiện theo thứ tự:

1. **Xác định thứ tự mảng.** Tăng dần, giảm dần hay có quy tắc so sánh riêng?
2. **Xác định quy ước khóa trùng.** Chèn trước hay sau các phần tử bằng nhau?
3. **Tìm vị trí \(p\).** Dùng tìm kiếm tuyến tính hay tìm kiếm nhị phân?
4. **Tính hậu tố phải dịch.** Số phần tử là \(n-p\).
5. **Xác định cách dịch.** Dịch từ phải sang trái hoặc dùng thao tác sao chép vùng chồng lấp an toàn.
6. **Kiểm tra dung lượng.** Mảng còn ô trống hay cần cấp phát lại?
7. **Tách các loại chi phí.** So sánh, đọc, ghi, cấp phát và sao chép.
8. **Xét vị trí tốt và xấu.** Chèn cuối có thể không dịch; chèn đầu dịch toàn bộ.
9. **Nếu có nhiều lần chèn, cộng chi phí theo từng vị trí.** Không nhân một chi phí trung bình tùy ý nếu phân bố vị trí chưa được nêu.
10. **Đánh giá cấu trúc dữ liệu.** Nếu chèn giữa xảy ra thường xuyên, cân nhắc cấu trúc không cần dịch cả hậu tố.

## 16. Những lỗi thường gặp

- **Chỉ phân tích chi phí tìm vị trí.** Chèn còn phải mở chỗ trong mảng.
- **Cho rằng tìm kiếm nhị phân làm chèn thành \(O(\log n)\).** Dịch chuyển vẫn có thể là \(O(n)\).
- **Không nêu quy ước phần tử bằng nhau.** lower bound và upper bound tạo thứ tự tương đối khác nhau.
- **Dịch từ trái sang phải.** Có thể ghi đè dữ liệu chưa được sao chép.
- **Quên kiểm tra dung lượng.** Mảng đầy không thể nhận thêm phần tử nếu chưa mở rộng.
- **Đồng nhất cấp phát lại với dịch chuyển.** Đây là hai nguồn chi phí khác nhau; khấu hao cấp phát không xóa chi phí dịch.
- **Dùng \(O(n)\) cho mọi vị trí mà không chỉ ra số phần tử dịch.** Công thức chính xác hơn là \(n-p\).
- **Dùng cận tốt nhất để mô tả mọi lần chèn.** Chèn cuối và chèn đầu có chi phí rất khác nhau.
- **Cho rằng danh sách liên kết chèn luôn nhanh.** Chỉ thao tác chèn tại vị trí đã biết mới \(O(1)\); tìm vị trí vẫn có thể \(O(n)\).
- **Bỏ qua tổng chi phí nhiều lần chèn.** Các lần chèn ở đầu có thể tạo tổng dịch chuyển bậc hai.
- **Không tính chi phí ứng viên hoặc so sánh phức tạp.** Nếu khóa dài hoặc phép so sánh đắt, số phép so sánh cần được đánh giá riêng.
- **Chèn từng phần tử trong một lô đã sắp xếp.** Trộn hai dãy có thể giảm tổng công việc xuống tuyến tính theo kích thước đầu vào.

## 17. Bài tập tự kiểm tra

### Bài 1: Số lần dịch chuyển

Một mảng có 12 phần tử. Chèn phần tử mới vào vị trí \(p=5\). Có bao nhiêu phần tử phải dịch?

**Lời giải.**

\[
n-p=12-5=7.
\]

Có 7 phần tử dịch sang phải một vị trí.

### Bài 2: Chèn vào đầu và cuối

Với mảng có \(n\) phần tử, số lần dịch chuyển khi chèn ở đầu và ở cuối là bao nhiêu?

**Lời giải.**

- Đầu: \(p=0\), nên dịch \(n\) phần tử.
- Cuối: \(p=n\), nên dịch 0 phần tử.

### Bài 3: lower bound và upper bound

Cho:

\[
A=[1,3,3,3,6].
\]

Tìm vị trí lower bound và upper bound của khóa 3.

**Lời giải.** lower bound là chỉ số 1, vị trí đầu tiên có giá trị ít nhất 3. upper bound là chỉ số 4, vị trí đầu tiên có giá trị lớn hơn 3.

### Bài 4: Tìm kiếm nhị phân có đủ không?

Một mảng có \(n\) phần tử. Ta dùng binary search để tìm vị trí chèn ở đầu mảng. Độ phức tạp tổng là bao nhiêu?

**Lời giải.** Tìm vị trí tốn \(O(\log n)\), nhưng phải dịch \(n\) phần tử. Tổng:

\[
O(\log n)+\Theta(n)=\Theta(n).
\]

### Bài 5: Tổng dịch chuyển khi chèn đầu liên tiếp

Ban đầu có \(n\) phần tử. Ta chèn thêm \(n\) khóa, mỗi khóa mới nhỏ hơn mọi khóa hiện tại. Tổng số lần dịch chuyển là bao nhiêu theo bậc tiệm cận?

**Lời giải.**

\[
M=n+(n+1)+\cdots+(2n-1).
\]

Đây là tổng cấp số cộng có \(n\) số hạng, nên:

\[
M=\Theta(n^2).
\]

### Bài 6: Kỳ vọng vị trí đều

Một lần chèn có vị trí \(p\) phân bố đều từ 0 đến \(n\). Số phần tử dịch chuyển kỳ vọng là bao nhiêu?

**Lời giải.**

\[
\mathbb E[n-p]
=
\frac{1}{n+1}\sum_{p=0}^{n}(n-p)
=
\frac n2.
\]

Do đó chi phí dịch chuyển kỳ vọng là \(\Theta(n)\).

### Bài 7: Trộn theo lô

Một mảng đã sắp xếp có \(n\) phần tử và một lô mới đã sắp xếp có \(k\) phần tử. Dùng thuật toán trộn, thời gian là bao nhiêu?

**Lời giải.** Mỗi phần tử của hai dãy được đọc và đưa vào kết quả một lần:

\[
T(n,k)=\Theta(n+k).
\]

Cách này tránh việc chèn từng phần tử và dịch chuyển hậu tố nhiều lần.

## 18. Kết luận

Chèn vào mảng đã sắp xếp gồm hai phần chi phí: tìm vị trí và tạo chỗ trống. Tìm kiếm nhị phân có thể giảm số phép so sánh xuống \(O(\log n)\), nhưng nếu chèn tại vị trí \(p\), vẫn phải dịch \(n-p\) phần tử trong mảng liên tiếp. Vì vậy chèn ở đầu hoặc giữa có thể tốn \(\Theta(n)\), còn chèn cuối không cần dịch chuyển.

Khi có khóa trùng, lower bound đặt phần tử mới trước các khóa bằng nhau, còn upper bound đặt sau chúng; lựa chọn này ảnh hưởng đến tính ổn định. Với nhiều lần chèn, tổng chi phí phải được tính bằng tổng độ dài các hậu tố bị dịch chuyển. Nếu dữ liệu mới đã sắp xếp và được thêm theo lô, trộn hai dãy có thể chỉ cần \(\Theta(n+k)\). Khi chèn và xóa ở vị trí bất kỳ xảy ra thường xuyên, cần cân nhắc cấu trúc dữ liệu khác phù hợp hơn với mẫu thao tác.
